"""Unit tests for the Snowflake loader, using a fake cursor so no account is needed."""

from __future__ import annotations

import gzip
import hashlib
from pathlib import Path
from typing import Any

import pytest

from pricepilot.config import load_warehouse_config
from pricepilot.warehouse import load_snowflake
from pricepilot.warehouse.load_raw import LoadError

MOVEMENT = (
    "UPC,STORE,WEEK,MOVE,QTY,PRICE,SALE,PROFIT,OK,PRICE_HEX,PROFIT_HEX\n"
    "100,1,5,2,1,3.50,,10.5,1,aa,bb\n"
    "100,1,6,0,1,0,B,0,1,aa,bb\n"
)


class FakeCursor:
    """Records statements and answers every count query with a fixed number."""

    def __init__(self, count: int) -> None:
        """Remember the row count to report."""
        self.count = count
        self.statements: list[str] = []

    def execute(self, statement: str, params: Any = None) -> None:
        """Record one statement."""
        self.statements.append(statement)

    def fetchone(self) -> tuple[int]:
        """Return the fixed count."""
        return (self.count,)


def _movement_file(tmp_path: Path) -> tuple[Path, str]:
    """Write a small gzipped movement file and return it with its checksum."""
    path = tmp_path / "wcer.csv.gz"
    path.write_bytes(gzip.compress(MOVEMENT.encode()))
    return path, hashlib.sha256(MOVEMENT.encode()).hexdigest()


def _load(cursor: FakeCursor, path: Path, sha: str) -> dict[str, Any]:
    """Run load_file for the movement file against the fake cursor."""
    cfg = load_warehouse_config()
    return load_snowflake.load_file(cursor, cfg, path, "wcer", "movement", sha)  # type: ignore[arg-type]


def test_prices_keep_their_decimals() -> None:
    """Numeric columns get an explicit scale, and reserved words are quoted."""
    sql = load_snowflake.create_table_sql("upccer", {"PRICE": "numeric", "CASE": "integer"})
    assert sql == 'create or replace table upccer ("PRICE" number(38, 10), "CASE" integer)'


def test_copy_reads_fields_by_header_position(tmp_path: Path) -> None:
    """A UPC-first file still fills the columns in the configured order."""
    path, sha = _movement_file(tmp_path)
    cursor = FakeCursor(count=2)
    assert _load(cursor, path, sha)["rows"] == 2
    copy = next(s for s in cursor.statements if s.startswith("copy into"))
    assert "select $2, $1, $3, $4, $5, $6, $7, $8, $9 " in copy
    assert "from @dominicks_stage/wcer/wcer.csv.gz" in copy
    assert "alter table wcer swap with wcer__loading" in cursor.statements


def test_row_count_mismatch_keeps_the_old_table(tmp_path: Path) -> None:
    """A short load raises, never swaps, and still cleans up the scratch table and stage."""
    path, sha = _movement_file(tmp_path)
    cursor = FakeCursor(count=1)
    with pytest.raises(LoadError, match="read 2 rows, table has 1"):
        _load(cursor, path, sha)
    assert not any("swap" in s for s in cursor.statements)
    assert cursor.statements[-2:] == [
        "drop table if exists wcer__loading",
        "remove @dominicks_stage/wcer",
    ]


def test_bad_checksum_uploads_nothing(tmp_path: Path) -> None:
    """A file that differs from its recorded hash fails before any statement runs."""
    path, _ = _movement_file(tmp_path)
    cursor = FakeCursor(count=2)
    with pytest.raises(LoadError, match="checksum"):
        _load(cursor, path, "0" * 64)
    assert cursor.statements == []


def test_connect_names_the_missing_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without credentials the error says which variables to set."""
    names = ("ACCOUNT", "USER", "PASSWORD", "PRIVATE_KEY_PATH")
    for name in (f"SNOWFLAKE_{suffix}" for suffix in names):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(LoadError, match="SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, SNOWFLAKE_PASSWORD"):
        load_snowflake.connect()


def test_connect_uses_the_key_instead_of_a_password(monkeypatch: pytest.MonkeyPatch) -> None:
    """With a key path set, no password is required or sent."""
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "org-account")
    monkeypatch.setenv("SNOWFLAKE_USER", "someone")
    monkeypatch.setenv("SNOWFLAKE_PRIVATE_KEY_PATH", "/keys/key.p8")
    monkeypatch.delenv("SNOWFLAKE_PASSWORD", raising=False)
    sent: dict[str, Any] = {}
    monkeypatch.setattr(load_snowflake.snowflake.connector, "connect", lambda **kw: sent.update(kw))
    load_snowflake.connect()
    assert sent["private_key_file"] == "/keys/key.p8"
    assert "password" not in sent
