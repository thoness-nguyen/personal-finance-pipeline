#!/usr/bin/env bash
# Compile the dbt project offline and run every model and test on DuckDB with the
# synthetic fixture, then check a few known results. Run from transformation/dbt.
set -euo pipefail
export GCP_PROJECT="${GCP_PROJECT:-ci-project}"
dbt parse --profiles-dir .
dbt compile --profiles-dir . --no-populate-cache --quiet
python ci/duckdb_run.py ci/fixture_raw.json --today 2026-05-20 \
  --check "select spend = 12400000 and gross_spend = 12600000 and income = 30000000 and invested = 1000000 and refunds = 200000 and regretted_spend = 500000 from marts.mart_monthly_summary where month_start = date '2026-05-01'" \
  --check "select spend = 200000 and extra_spend = 150000 from marts.mart_monthly_summary where month_start = date '2026-04-01'" \
  --check "select open_receivable = 200000 from marts.mart_loans_by_counterparty where counterparty = 'Hanh'" \
  --check "select running_outstanding = 0 from marts.mart_credit_monthly where month_start = date '2026-05-01'" \
  --check "select status = 'over' and safe_to_spend_per_day = 0 from marts.mart_envelope_status_mtd where category = 'Housing & Bills'" \
  --check "select status = 'ok' and safe_to_spend_per_day = 283333 from marts.mart_envelope_status_mtd where category = 'Food & Drinks'" \
  --check "select actual = 1000000 and pct_used = 1 from marts.mart_budget_vs_actual_monthly where category = 'Savings & Investing' and month_start = date '2026-05-01'" \
  --check "select count(*) = 2 from core.fct_transactions where txn_id like 'T2026050100007%'" \
  --check "select sum(cash_effect) = 30000000 + 20000000 - 100000 - 4000000 + 200000 - 300000 + 100000 - 8000000 - 500000 - 50000 - 150000 from core.fct_transactions where account != 'investment (Funds & Stocks)' and transaction_type != 'transfer_out'"
