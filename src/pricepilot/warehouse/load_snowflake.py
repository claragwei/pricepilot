"""Load the gzipped Dominick's category files into Snowflake raw tables, verifying each file."""

from __future__ import annotations

import argparse
import os
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import snowflake.connector
from snowflake.connector import SnowflakeConnection
from snowflake.connector.cursor import SnowflakeCursor

from pricepilot.config import WarehouseConfig, data_dir, load_warehouse_config
from pricepilot.warehouse.load_raw import LOG_TABLE, LoadError, read_checksums
from pricepilot.warehouse.stream import CHUNK_BYTES, column_plan, open_stream

STAGE = "dominicks_stage"


def connect() -> SnowflakeConnection:
    """Sign In / Open a Snowflake connection with a private key if one is set, otherwise a password."""
    key_path = os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH")
    required = ["SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER"]
    if not key_path:
        required.append("SNOWFLAKE_PASSWORD")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise LoadError(f"set these environment variables first: {', '.join(missing)}")
    login = (
        {"private_key_file": key_path}
        if key_path
        else {"password": os.environ["SNOWFLAKE_PASSWORD"]}
    )
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        **login,
    )


def snowflake_type(kind: str) -> str:
    """Translate a configured column type; bare NUMERIC in Snowflake would drop all decimals."""
    return "number(38, 10)" if kind == "numeric" else kind


def inspect_file(path: Path) -> tuple[list[str], int, str]:
    """Read a whole file locally and return its header, row count and SHA-256."""
    stream = open_stream(path)
    try:
        while stream.read(CHUNK_BYTES):
            pass
        return stream.header, stream.rows, stream.sha256
    finally:
        stream.close()


def table_columns(
    cfg: WarehouseConfig, kind: str, header: Sequence[str]
) -> tuple[dict[str, str], list[int]]:
    """Return the table's columns and the position of each one in the file."""
    if kind == "movement":
        keep = list(cfg.movement.keep)
        positions = column_plan(header, keep, cfg.movement.drop)
        return {name: cfg.movement.keep[name] for name in keep}, positions
    unknown = set(header) - set(cfg.upc)
    if unknown:
        raise LoadError(f"unexpected columns {sorted(unknown)}")
    return {name: cfg.upc[name] for name in header}, list(range(len(header)))


def create_table_sql(table: str, columns: dict[str, str]) -> str:
    """Build the CREATE TABLE statement; quoted upper-case names allow reserved words."""
    cols = ", ".join(f'"{name.upper()}" {snowflake_type(kind)}' for name, kind in columns.items())
    return f"create or replace table {table} ({cols})"


def copy_sql(table: str, staged_file: str, positions: Sequence[int]) -> str:
    """Build the COPY INTO statement that picks file fields by position."""
    fields = ", ".join(f"${position + 1}" for position in positions)
    return (
        f"copy into {table} from (select {fields} from {staged_file}) "
        "file_format = (type = csv compression = gzip skip_header = 1 "
        "field_optionally_enclosed_by = '\"' encoding = 'iso-8859-1' empty_field_as_null = true) "
        "on_error = abort_statement"
    )


def prepare(cur: SnowflakeCursor, database: str, schema: str) -> None:
    """Create the database, schema, file stage and load log if they do not exist."""
    cur.execute(f"create database if not exists {database}")
    cur.execute(f"create schema if not exists {database}.{schema}")
    cur.execute(f"use schema {database}.{schema}")
    cur.execute(f"create stage if not exists {STAGE}")
    cur.execute(
        f"create table if not exists {LOG_TABLE} (table_name varchar, source_file varchar, "
        "rows_loaded integer, sha256 varchar, seconds number(12, 1), loaded_at timestamp_ltz)"
    )


def already_loaded(cur: SnowflakeCursor, table: str, sha: str) -> bool:
    """Whether the log shows this exact file already loaded into the table."""
    cur.execute(f"select 1 from {LOG_TABLE} where table_name = %s and sha256 = %s", (table, sha))
    return cur.fetchone() is not None


def load_file(
    cur: SnowflakeCursor,
    cfg: WarehouseConfig,
    path: Path,
    table: str,
    kind: str,
    expected_sha: str,
) -> dict[str, Any]:
    """Check one file, upload it, copy it into a scratch table and swap that in if counts match."""
    started = time.monotonic()
    # Check files locally, so bad files arent uploaded to snowflake 
    header, rows, sha = inspect_file(path)
    if sha != expected_sha:
        raise LoadError(f"{path.name}: checksum differs from the recorded value")
    # Get the table's columns and the position of each one in the file
    columns, positions = table_columns(cfg, kind, header)
    # Create a temporary table and stage the file, then copy it into the table
    staged_folder = f"@{STAGE}/{table}"
    scratch = f"{table}__loading"
    # Upload it to the stage (holding area)
    cur.execute(f"put 'file://{path}' {staged_folder} auto_compress = false overwrite = true")
    try:
        # Copy it into a temporary table
        cur.execute(create_table_sql(scratch, columns))
        cur.execute(copy_sql(scratch, f"{staged_folder}/{path.name}", positions))
        # Count the rows and compare with step 1
        cur.execute(f"select count(*) from {scratch}")
        row = cur.fetchone()
        loaded = int(row[0]) if row else 0
        # Swap the temporary table into place if the counts match
        if loaded != rows:
            raise LoadError(f"{path.name}: read {rows} rows, table has {loaded}")
        cur.execute(f"create table if not exists {table} like {scratch}")
        # Swap the temporary table into place
        cur.execute(f"alter table {table} swap with {scratch}")
    finally:
        cur.execute(f"drop table if exists {scratch}")
        cur.execute(f"remove {staged_folder}")
    seconds = round(time.monotonic() - started, 1)
    cur.execute(f"delete from {LOG_TABLE} where table_name = %s", (table,))
    cur.execute(
        f"insert into {LOG_TABLE} select %s, %s, %s, %s, %s, current_timestamp()",
        (table, path.name, loaded, sha, seconds),
    )
    return {"table": table, "rows": loaded, "seconds": seconds}


def load_categories(
    cfg: WarehouseConfig,
    categories: Sequence[str],
    root: Path | None = None,
    reload: bool = False,
) -> list[dict[str, Any]]:
    """Load each category's UPC and movement files, skipping ones already loaded."""
    base = root or data_dir()
    checksums = read_checksums(base / cfg.checksum_file)
    files = [
        (stem, kind, f"{code}/{stem}.csv")
        for code in categories
        for kind, stem in (("upc", f"upc{code}"), ("movement", f"w{code}"))
    ]
    for _, _, relative in files:
        if relative not in checksums:
            raise LoadError(f"no recorded checksum for {relative}")
        if not (base / cfg.raw_dir / f"{relative}.gz").is_file():
            raise LoadError(f"missing file {base / cfg.raw_dir / relative}.gz")
    database = os.environ.get("SNOWFLAKE_DATABASE", "PRICEPILOT")
    results: list[dict[str, Any]] = []
    con = connect()
    try:
        cur = con.cursor()
        prepare(cur, database, cfg.raw_schema)
        for table, kind, relative in files:
            if not reload and already_loaded(cur, table, checksums[relative]):
                print(f"{table}: already loaded, skipped")
                continue
            path = base / cfg.raw_dir / f"{relative}.gz"
            result = load_file(cur, cfg, path, table, kind, checksums[relative])
            print(f"{result['table']}: {result['rows']:,} rows in {result['seconds']}s")
            results.append(result)
    finally:
        con.close()
    return results


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    cfg = load_warehouse_config()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--categories", nargs="*", default=cfg.categories, help="category codes")
    parser.add_argument("--reload", action="store_true", help="load files already in the log")
    args = parser.parse_args(argv)
    unknown = set(args.categories) - set(cfg.categories)
    if unknown:
        parser.error(f"unknown categories: {sorted(unknown)}")
    load_categories(cfg, args.categories, reload=args.reload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
