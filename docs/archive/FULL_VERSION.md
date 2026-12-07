# Full version (archived plan)

The original, larger scope of PricePilot: a demand forecaster, a pricing simulator, MLOps, an API and app, and an LLM explanation layer, all on top of the Dominick's warehouse. It was set aside on 2026-12-06 in favor of the analytics MVP described in the [README](../../README.md). Nothing here was deleted, and everything in it can be resumed.

## Where the full version lives
| What | Where |
|---|---|
| Product requirements and milestones | [docs/PRD.md](../PRD.md) |
| System design, build sequence, and diagrams | [docs/ARCHITECTURE.md](../ARCHITECTURE.md) |
| Why each choice was made | [docs/DECISIONS.md](../DECISIONS.md) |
| Interview notes for the built stages | [docs/INTERVIEW_PREP.md](../INTERVIEW_PREP.md) |
| One-page overview of the full design | [docs/PROJECT_OVERVIEW.pdf](../PROJECT_OVERVIEW.pdf) |
| The README as it stood for the full version | `git show 8694e34:README.md` |
| Code | `src/pricepilot/forecast/` (forecaster), `src/pricepilot/data/` (the older cereal-only ingest), `configs/forecast.yaml`, `configs/data.yaml` |

The git tag `full-version-plan` is meant to mark the last commit of `main` before the MVP work began (commit `8694e34`). If the tag is missing, create it with `git tag full-version-plan 8694e34`.

## Milestones and where each stands
| # | Milestone | Status |
|---|---|---|
| 0 | Repository and environment | Done |
| 1 | Data foundation: all 28 categories in Postgres, dbt staging models, tests | Done, and shared with the MVP |
| 2 | Forecaster: baselines, Poisson regression, LightGBM, a small neural net, MLflow, rolling-origin backtest, final test run once | Code and tests exist for cereal only. The neural net and MLflow are not built. No results have been saved. |
| 3 | Simulator, pricing policies (fixed price, rolling refit, Thompson sampling, DDPG), and evaluation | Planned |
| 4 | MLOps: Airflow, model registry with champion/challenger, drift monitoring, rollback | Planned |
| 5 | API and app: FastAPI and Streamlit in Docker | Planned |
| 6 | RAG explanations with a local open model | Planned |
| 7 | Dashboard and delivery | Planned. The MVP includes its own dashboard. |

The simulator and everything built on it was always to be labeled **simulated**, and observational price estimates were never to be called causal.

## The forecaster, as designed
- **Task:** predict each store's weekly units for an item, 1 and 4 weeks ahead.
- **Models:** baselines (same week last year, last week, 4-week average), a Poisson regression, and LightGBM.
- **Validation:** a rolling-origin backtest with four folds, then a final test on weeks 348 to 399 that can be run only once. Training rows are limited to labels known at the forecast origin, so nothing leaks from the future. The folds are in `configs/forecast.yaml`.
- **Accuracy:** WAPE (total absolute error divided by total actual units), plus MAE, RMSE, bias, and lift over the best baseline. Results are also split by promoted vs. not promoted and by sales volume.
- **Success target:** a WAPE at least 10% lower than the best baseline's on the final test.

### Commands from the full version
Run the older cereal-only ingest, which reads `data/raw/cereal/` and writes `data/processed/cereal/`:

```bash
uv run python -m pricepilot.data.pipeline --sample   # small, fast subset
uv run python -m pricepilot.data.pipeline            # full run
```

Run the forecaster, which writes metrics to `data/processed/forecast/`:

```bash
uv run python -m pricepilot.forecast.run             # validation folds
uv run python -m pricepilot.forecast.run --final     # final test window; run once
```

Snowflake credentials are read from `SNOWFLAKE_*` environment variables (see `.env.example`); the dbt profile has a Snowflake target next to the Postgres one.

## To resume
1. Start from the data foundation on `main` or any later branch, and rebuild the staging models with `dbt build`.
2. Point the forecaster at the warehouse, since today it reads the older cereal files.
3. Continue with the milestones above in order, and check the decision log before changing any earlier choice.
