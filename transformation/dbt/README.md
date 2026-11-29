# dbt models (BigQuery)

Runs inside the nightly `finpipe` Cloud Run Job right after the sheet snapshots load
(`dbt build`: models + tests). If any tab failed to load, dbt is skipped so the marts
keep the previous day's numbers. Results are logged in `ops.pipeline_runs` (source `dbt`).

| Layer | Dataset | Models |
|---|---|---|
| staging (views) | `staging` | `stg_transactions` (both sheet versions), `stg_categories`, `stg_plan_items`, `stg_monthly_plans`, `stg_sinking_funds`, `stg_settings` |
| core (tables) | `core` | `fct_transactions`, `dim_date`, `dim_category`, `int_plan_items_filled` |
| marts (tables) | `marts` | `mart_monthly_summary`, `mart_budget_vs_actual_monthly`, `mart_envelope_status_mtd`, `mart_credit_monthly`, `mart_loans_by_counterparty`, `mart_sinking_funds`, `mart_category_trends` |
| ml (tables, tag `bqml`) | `marts` | `ml_spend_forecast_monthly`, `ml_daily_spend_forecast`, `ml_daily_anomalies`, `mart_month_end_forecast`: BigQuery ML `ARIMA_PLUS` models (objects in dataset `ml`) retrained nightly in a pre-hook |
| reporting (tables) | `marts` | `rpt_kpi_month`, `rpt_monthly_trend`, `rpt_budget_vs_actual`, `rpt_transactions`, `rpt_category_month`: one per dashboard page, see `docs/looker-studio-v2.md` |

Key rules (in `fct_transactions`):

- **Spending** = expenses + credit-card purchases − refunds. Card bill payments are not spending.
- **Refunds** (flatmates' rent share, trip refunds, reimbursements) reduce their category.
- A `transfer_out` with `TO_ACCOUNT` also creates the matching `transfer_in` row.
- **Plans carry forward**: a month without its own Plan_Items uses the latest earlier plan.
- **Month-end projection**: day-to-day categories are projected linearly; lumpy ones
  (rent, family, fees) use the larger of spent and budgeted.

`mart_unusual_transactions` flags entries ≥ 3 standard deviations above their subcategory's
usual amount (log scale, leave-one-out, ≥ 8 other entries, ≥ 300k).

The nightly job runs `dbt build --exclude tag:bqml`, then `dbt build --select tag:bqml`: if the
ML step fails, the core marts and the digest are still produced and the failure is reported.

## Tests in CI (no BigQuery needed)

`ci/run_ci.sh` compiles the project offline, transpiles the SQL to DuckDB and runs all
models and tests (BigQuery ML models are skipped; they only run in BigQuery) on a synthetic fixture (`ci/fixture_raw.json`), then checks known
results (spend, refunds, envelope status, loans, card balance).

```bash
cd transformation/dbt
pip install "dbt-core==1.8.9" "dbt-bigquery==1.8.3" "duckdb==1.1.3" "sqlglot==25.32.1"
bash ci/run_ci.sh
```

## Against BigQuery

```bash
gcloud auth application-default login
GCP_PROJECT=budget-manage-1 dbt build --profiles-dir .
```
`maximum_bytes_billed` in `profiles.yml` caps every query at 1 GB.
