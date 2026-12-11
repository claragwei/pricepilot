# PricePilot

**Which categories and promotions drive gross profit, not just sales?**

A business-impact analysis of 175 million rows of Dominick's Finer Foods grocery scanner data (28 categories, 93 stores, 1989–1997), built with SQL, dbt, and Postgres. The deliverable is a KPI framework, an analysis log that breaks one business question into ten, and a short decision memo for a category manager.

> **Status:** the data foundation is built and tested. The analysis is in progress, so there are no findings yet; they will be added to [docs/ANALYSIS_LOG.md](docs/ANALYSIS_LOG.md) as each question is answered.

## The business question
Should a grocery retailer keep, cut, or retest its discounts? The audience is a category manager. The analysis follows a standard path: overall trends, growth and seasonality, which categories and stores earn the money, how much sales depend on promotions, and whether promotion weeks make a profit. The ten questions are in [docs/ANALYSIS_LOG.md](docs/ANALYSIS_LOG.md).

## Business KPIs

| KPI (industry term) | Formula | Plain English | Team | Decision it supports |
|---|---|---|---|---|
| Sales $ (GMV) | Σ units × unit price | Total dollars sold | Finance | Where is volume coming from? |
| Gross profit $ | Σ sales $ × margin % | Dollars left after cost of goods | Finance, Merchandising | Which categories earn the money? |
| Gross margin % | Σ gross profit ÷ Σ sales (dollar-weighted) | Cents of profit per dollar sold | Merchandising | Is growth profitable? |
| Sales growth YoY | (sales this year ÷ sales last year) − 1 | Are we growing, and where? | Finance | Which categories to invest in |
| Promo share of sales | promo sales ÷ total sales | How much we rely on deals | Marketing | Are we over-discounting? |
| Promo lift | avg weekly units in promo weeks ÷ avg in normal weeks (same item and store) | Extra units a deal brings | Marketing, Pricing | Which deals move product? |
| Promo net profit | gross profit in promo weeks − expected gross profit at normal pricing | Did the deal make money? | Pricing, Finance | Keep, cut, or retest a promotion |
| Profit concentration | share of gross profit from the top 20% of categories | Do a few categories carry us? | Merchandising | Where is the business exposed? |
| Sales per customer (RPV) | store sales ÷ store customer count | Dollars per store visit | Marketing, Operations | Are stores monetizing traffic? |

## What is built
```
Dominick's CSV files → Postgres (raw) → dbt staging (clean + rejects) → mart (category, store, week) → analysis, dashboard, memo
```

| Layer | What it does | Size |
|---|---|---|
| Raw loader | Copies every source file into Postgres, and rolls a file back if its checksum or row count does not match | 175,521,485 sales rows, 28 categories |
| dbt staging | Tags every row as kept or rejected with a reason, and keeps the rejects in their own table | 96,717,530 kept, 78,803,955 rejected |
| Tests | Uniqueness, not-null, valid values, and a check that kept plus rejected rows equal all rows, per category | Run with `dbt build` |
| Week lookup | Maps week numbers to dates and holidays so trends and seasonality can be shown | 400 weeks |

Tools: SQL, dbt, PostgreSQL, Docker, Python with `uv`, `pytest`, `ruff`, and `mypy`.

## SQL exploration
[docs/eda/cereal_eda.md](docs/eda/cereal_eda.md) shows the queries and results. It is a first look at the raw cereal data on Snowflake: table size, data quality, weekly sales and gross profit, top products, and promotion against other rows. These are exploratory queries on raw data; tested cleaning is in the dbt models.

## Explore the project
- [docs/ANALYSIS_LOG.md](docs/ANALYSIS_LOG.md): the questions, definitions, and findings.
- [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md): every table, the cleaning rules with row counts, and known data problems.
- [docs/DECISIONS.md](docs/DECISIONS.md): each design choice and why.
- [docs/stages/](docs/stages/): a one-page diagram for each finished build stage.
- [docs/archive/FULL_VERSION.md](docs/archive/FULL_VERSION.md): the larger plan (forecasting, pricing simulation, MLOps, API, RAG) that is set aside for now.

## Run it yourself
Requires [uv](https://docs.astral.sh/uv/), Python 3.12, and Docker. The raw files are not in the repository; download them from the Kilts Center's Dominick's data page and place them under `data/raw/` (see the data dictionary for the layout).

```bash
uv sync                                                 # install pinned dependencies
docker compose up -d                                    # start Postgres on localhost:5433
uv run python -m pricepilot.warehouse.load_raw          # load the raw files (all 28 categories by default)
uv run dbt deps --project-dir dbt --profiles-dir dbt    # install dbt packages (once)
uv run dbt build --project-dir dbt --profiles-dir dbt   # load the week table, build the models, run the tests
```

`stg_dominicks__movement` is a table, so the first `dbt build` copies the 96.7 million clean rows once (several minutes and several GB of disk); after that, tests and marts read the table instead of the raw data. The classified and rejects models stay views. Postgres memory settings are in `docker-compose.yml`, sized for a Docker VM with 3 GB of RAM; after changing them, run `docker compose up -d` to recreate the container (the data volume is kept). Results land in the `analytics` schema, and failing test rows are stored in `analytics_dbt_test__audit`.

### On Snowflake
All 28 categories are loaded on Snowflake, and `dbt build` has run there (31 steps: 29 passed, 2 warnings, 0 errors; 96,717,530 clean movement rows). Set `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER` and either `SNOWFLAKE_PRIVATE_KEY_PATH` (key-pair sign-in, needed if you signed up with Google) or `SNOWFLAKE_PASSWORD` in your shell, then:

```bash
uv run python -m pricepilot.warehouse.load_snowflake --categories cer   # one category first
uv run python -m pricepilot.warehouse.load_snowflake                    # all 28; loaded files are skipped
uv run dbt build --target snowflake --project-dir dbt --profiles-dir dbt
```

Code checks:

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```

## Roadmap
1. Data foundation: done on Postgres (raw load, staging models, tests); the week lookup's tests pass on Snowflake. Snowflake: all 28 categories loaded and staged.
2. Load customer counts and store demographics (for sales per customer and store tiers).
3. Mart (`mart_category_store_week`: sales, profit and coded-promotion totals): built on Snowflake (817,256 rows; all 10 build steps passed).
4. Answer the ten questions and record each finding.
5. Dashboard and a two-page memo to the category manager.

## About the data
Dominick's Finer Foods scanner data, James M. Kilts Center for Marketing, University of Chicago Booth School of Business. Provided for academic research use. The data is historical (1989–1997) and observational, so findings are associations and a demonstration of method, not causal claims or current pricing advice.
