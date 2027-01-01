# Personal Finance Pipeline

A personal finance system that turns a Google Sheet into a budget you can actually control:
nightly data pipeline, BigQuery warehouse modelled with dbt, forecasts with BigQuery ML,
a Telegram bot for logging expenses and alerts, and a private dashboard. It runs on Google
Cloud for about $0 a month, deploys from GitHub without stored keys, and is tested end to end in CI.

![Dashboard, This Month page (synthetic demo data)](docs/images/dashboard-this_month.png)

<sub>All screenshots use the synthetic demo dataset (`transformation/dbt/ci/make_demo.py`), not real finances.</sub>

## What it does

| | |
|---|---|
| **Log an expense in two seconds** | Send `35k cf` to the Telegram bot → a row lands in the sheet as Food & Drinks › Coffee/Drinks. Understands Vietnamese shorthand (`1tr5`, `an toi`, `xang`), dates (`d-1`, `15/11`) and flags (`#extra`, `@cc`). Undo and fixed/extra buttons on every entry. |
| **Envelope budgeting** | Monthly envelopes per category (plans carry forward), spent vs budget, projected month-end, safe-to-spend per day. |
| **Nightly digest and alerts** | After each run: a digest, plus one-time alerts when an envelope reaches 80% / goes over / is heading over, a bonus arrives (save ≥ 50%), a fee is due, an entry is unusually large, or the pipeline fails. |
| **Monthly review** | On the 1st: last month vs plan, biggest overruns, savings rate, forecast for the new month and one concrete suggestion. |
| **Forecasts** | BigQuery ML `ARIMA_PLUS`: monthly spending with an 80% range, and a daily model (weekdays, Vietnamese holidays) for a better month-end projection. |
| **Dashboard** | Six pages: This Month, Budget vs Actual, Trends (with forecast), Credit & Loans, Goals & Funds, Transactions (filters, note search, unusual entries). Google sign-in for one account. |

## Architecture

```mermaid
flowchart LR
  subgraph Entry
    U[Owner] -->|browser| GS[(Google Sheet)]
    U -->|"35k cf"| TG[Telegram]
    TG -->|webhook| BOT[finbot · Node/TS<br/>Cloud Run service]
    BOT -->|writes row| GS
    AS[Apps Script<br/>TXN_ID, dropdowns] --- GS
  end

  subgraph "Nightly · Cloud Scheduler 22:00 → Cloud Run Job (finpipe)"
    EX[extract<br/>Sheets API] --> VA[validate<br/>data contracts]
    VA --> SN[(GCS<br/>daily snapshots)]
    SN --> LD[load<br/>BigQuery raw]
    LD --> DBT[dbt build<br/>staging → core → marts]
    DBT --> ML[dbt · BigQuery ML<br/>forecasts, anomalies]
    ML --> AL[alerts]
  end

  GS --> EX
  AL -->|digest, alerts, advice| TG
  DBT --> BQ[(BigQuery marts)]
  ML --> BQ
  BQ --> DASH[dashboard · Streamlit<br/>Cloud Run service]
  BQ --> BOT
```

## Engineering highlights

- **Correct by construction.** Every run stores an immutable full snapshot of each tab and
  replaces that day's partition; each row carries a stable `TXN_ID`. Edits and deletions in the
  sheet are reflected without merge logic ([ADR 2](docs/adr/0002-daily-snapshots-and-txn-id.md)).
- **Data contracts.** Each tab has a contract: errors reject a row (bad date, amount ≤ 0, unknown
  account, duplicate ID), warnings load it and report it. Nothing is dropped silently; issues go
  to `raw.validation_issues` and Telegram.
- **Business rules in dbt.** Card bill payments are not spending; refunds (a flatmate's share of
  rent) reduce their category; transfers between own accounts never touch an envelope; one
  `transfer_out` row produces both legs.
- **dbt tested without a warehouse.** CI compiles the project, transpiles the BigQuery SQL to
  DuckDB with sqlglot, runs all models and data tests on a synthetic fixture, and checks
  15 known results. BigQuery ML models are isolated behind a tag
  ([ADR 6](docs/adr/0006-bigquery-ml-as-separate-step.md)).
- **No keys anywhere.** GitHub Actions deploys through Workload Identity Federation, limited to
  `main`; secrets live in Secret Manager and are typed into hidden prompts, never into files
  or chat ([ADR 5](docs/adr/0005-keyless-deploys-and-terraform.md)).
- **Infrastructure as code.** Terraform defines datasets, least-privilege service accounts,
  Cloud Run job and services, Scheduler, secrets and the Workload Identity pool.
- **About $0 a month.** BigQuery, Cloud Run, Scheduler and Secret Manager free tiers; per-query
  byte caps; a few cents for container storage.
- **Data hygiene for a public repo.** No sheet ID, personal data or exports in git; CI fails if
  data files are committed; screenshots and demos use generated data.

## Tests

| Part | What runs in CI |
|---|---|
| `finpipe` (Python) | 43 tests: contracts, snapshots, runner with fake cloud, alerts, schema parity with Terraform |
| `transformation/dbt` | All models and data tests on DuckDB + 15 known-value checks |
| `finbot` (TypeScript) | 19 tests: parser and every conversation flow with fake Sheets/BigQuery/Telegram |
| `visualization/streamlit_app` | 17 tests: every page rendered headless, numbers, sign-in gate, missing-ML resilience |
| `apps_script` | Parity: the in-sheet converter matches the Python reference; monthly subscription logging on a fake sheet |
| Infra | `terraform fmt` + `validate`, all images built |

## Repository layout

```
apps_script/              In-sheet automation: TXN_ID, dependent dropdowns, Ver1.1 converter
finpipe/                  Nightly batch job (Python): extract, validate, snapshot, load, dbt, alerts
transformation/dbt/       dbt project (BigQuery): staging, core, marts, reporting, ml; DuckDB CI runner
finbot/                   Telegram bot (Node/TypeScript)
visualization/streamlit_app/  Dashboard (Streamlit) + demo dataset
infra/                    Terraform, bootstrap and one-time setup scripts
docs/                     Technical design, architecture decisions, Looker Studio guide
```

## Try it locally (no cloud account needed)

```bash
docker compose up dashboard          # http://localhost:8501, synthetic demo data
```

Or run the test suites:

```bash
cd finpipe && pip install -e ".[dev]" && python -m pytest -q
```
```bash
cd transformation/dbt && pip install "dbt-core==1.8.9" "dbt-bigquery==1.8.3" "duckdb==1.1.3" "sqlglot==25.32.1" && bash ci/run_ci.sh
```
```bash
cd finbot && npm ci && npm test
```

## Deploy your own

1. Google Cloud project + Google Sheet in the layout of `apps_script/` and `docs/technical-design.md` §5.
2. In Cloud Shell: `bash infra/bootstrap.sh` (Terraform creates everything), then add the
   printed GitHub repository variables.
3. Merge to `main`: images build and deploy. Then `bash infra/setup_telegram.sh` and
   `bash infra/setup_dashboard.sh`.

Full runbook: [`infra/README.md`](infra/README.md).

## Docs

- [Technical design](docs/technical-design.md): goals, architecture, data model, rules, phases
- [Architecture decisions](docs/adr/README.md)
- [dbt models](transformation/dbt/README.md) · [Telegram bot](finbot/README.md) ·
  [Dashboard](visualization/streamlit_app/README.md) · [Apps Script](apps_script/README.md)

## History

v1 (2025–2026) used FastAPI and Node ingestion services, MySQL in an ephemeral CI container, a
laptop sync script and a Looker Studio report on the raw sheet. v2 replaced it with the design
above; the v1 code remains in git history.
