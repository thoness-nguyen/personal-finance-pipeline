# Personal Finance Pipeline — Technical Design v2

| | |
|---|---|
| **Status** | Draft for review |
| **Date** | 2026-11-28 |
| **Owner** | thoness-nguyen |
| **Scope** | Re-platform from MySQL/laptop to BigQuery/serverless, add budgeting, alerts, forecasting and mobile entry |

---

## 1. Context

Today the pipeline extracts the Google Sheet daily, stages CSVs in GCS, loads MySQL, runs dbt and serves Streamlit / Looker Studio. The review (Nov 2026) found:

1. **No permanent warehouse.** GitHub Actions loads an ephemeral MySQL; dbt CI runs on an empty DB; the only real database is a Windows laptop (`sync_local.ps1`).
2. **Mutable "raw" zone.** `raw/*.csv` is appended + deduplicated in place → edited rows double-count, deleted rows never disappear, identical legitimate spends collapse.
3. **Silent data loss.** Unknown category/account → `NULL`; bad amount → `0` → dropped by `INSERT IGNORE`; `REGRETTED?` column never read; subcategory lookup ignores parent category ("Others" exists 8×).
4. **Duplicated ingestion logic** in Python and Node, alternating by day parity.
5. **Descriptive only.** No budget-vs-actual, burn rate, alerts or forecast, which are the things that actually control spending.

Data analysis of Oct 2023 – Nov 2026 (≈2,500 rows, both sheet versions) showed ≈2% of recorded income was kept over 38 months; bonus months are fully consumed; Family and Education are large and unplanned; 36% of 2026 spend was "extra". The system must therefore move from **reporting** to **controlling**.

## 2. Goals / Non-goals

**Goals**
- G1. Reliable daily pipeline with **no laptop dependency** and **$0/month** run cost.
- G2. Sheet stays the system of record; edits/deletes up to ≥ 2 months back are reflected correctly.
- G3. Envelope budgeting: fixed monthly budget (18–20M VND), category envelopes, sinking funds, bonus rule.
- G4. Proactive control: Telegram alerts (80% / 100% envelope, daily digest, data errors, pipeline failure).
- G5. Faster entry from phone (Telegram quick-entry bot).
- G6. Forecast end-of-month and next months; flag anomalies.
- G7. Portfolio quality: IaC, CI/CD, tests, data contracts, docs.

**Non-goals**
- Bank/e-wallet API integration (no free/legal API for ACB/SC/MoMo personal accounts).
- Multi-user or multi-currency ledger (all VND; USD only for the Education sinking fund).
- Real-time streaming. Daily batch plus on-demand `/sync` is enough.

## 3. Key decisions

| # | Decision | Alternatives considered | Rationale |
|---|---|---|---|
| D1 | **BigQuery** as warehouse | MySQL on Cloud SQL / VM / laptop | Free tier covers this volume; native GCS load; native Looker Studio connector; dbt-bigquery mature; BigQuery ML for forecasting |
| D2 | **Immutable daily full snapshots** of the sheet | Incremental append + dedup | Sheet is tiny (<10k rows). Full snapshot makes edits/deletes correct by construction and keeps history for audit |
| D3 | **`TXN_ID` column** stamped by Apps Script | Hash of row content | Stable identity across edits; hash changes when you fix a typo |
| D4 | **Single Python batch CLI** (`finpipe`) | FastAPI service + HTTP orchestrator | A daily batch doesn't need a web server; removes timeouts, health polling, port juggling |
| D5 | **Node.js/TypeScript = Telegram bot** | Keep Node as duplicate ETL | Keeps Node in the stack with a *distinct* responsibility; no duplicated business rules |
| D6 | **Telegram** for entry + alerts | Messenger, WhatsApp, Teams, Zalo | Messenger needs FB Page + Meta app and only allows bot-initiated messages within 24h of your last message, so scheduled alerts break. WhatsApp Cloud API charges business-initiated messages. Zalo ZNS is paid. Telegram: free, no review, unlimited bot messages |
| D7 | **Cloud Run Job + Cloud Scheduler** for runtime; **GitHub Actions** for CI/CD | GH Actions cron | Scheduler fires on time (GH cron can be delayed/skipped, and auto-disables after 60 days of inactivity), uses keyless service identity, all within free tier |
| D8 | **MASTERLIST tab** is the only category source | `init.sql` seeds | Eliminates drift (e.g. `Gym` vs `Gym Membership`, `Lend out` vs `Lend to Friends`) |
| D9 | Business rules in **dbt SQL**, validation in **plain Python contracts** (`finpipe/contracts.py`) | pandera; rules in loader code | Rules are testable, documented and visible in lineage |
| D10 | **Terraform** for GCP resources | Click-ops | Reproducible, reviewable, portfolio value |

## 4. Architecture

```mermaid
flowchart LR
  subgraph Entry
    U[You] -->|browser| GS[(Google Sheet<br/>system of record)]
    U -->|"35k cf"| TG[Telegram]
    TG -->|webhook| BOT[finbot<br/>Node/TS · Cloud Run service]
    BOT -->|append row| GS
    AS[Apps Script<br/>TXN_ID · UPDATED_AT · dropdowns] --- GS
  end

  subgraph "Daily batch (Cloud Scheduler 22:00 ICT → Cloud Run Job)"
    EX[finpipe extract] --> VA[validate<br/>pandera contracts]
    VA --> SN[(GCS raw/<br/>dt=YYYY-MM-DD snapshots)]
    SN --> LD[load → BigQuery raw]
    LD --> DBT[dbt build<br/>staging → core → marts → ml]
    DBT --> AL[alerts engine]
  end

  GS --> EX
  BOT -->|/sync| EX
  AL -->|Bot API| TG
  DBT --> BQ[(BigQuery<br/>marts)]
  BQ --> LS[Looker Studio v2]
  BQ --> ST[Streamlit]
  BQ --> BOT
```

### 4.1 Run sequence (daily)

```mermaid
sequenceDiagram
  participant S as Cloud Scheduler
  participant J as Cloud Run Job (finpipe)
  participant G as Google Sheets API
  participant C as GCS
  participant B as BigQuery
  participant T as Telegram
  S->>J: 22:00 ICT run-all
  J->>G: batchGet all tabs (UNFORMATTED_VALUE)
  J->>J: validate contracts → good rows + rejects
  J->>C: write raw/<tab>/dt=…/run_id=…/data.parquet + _manifest.json
  J->>B: load job → raw.<tab> (partition snapshot_date)
  J->>B: dbt build (models + tests)
  J->>B: query marts.alert_candidates
  J->>T: digest + threshold alerts + rejects summary
  J->>B: insert ops.pipeline_runs
```

Failure at any step → Telegram "pipeline failed at <step>" with run id; job exits non-zero (Cloud Run retries once).

## 5. Data entry layer

### 5.1 Sheet layout v1.3 (`Daily_Expense`)

Existing columns A–J keep their positions; new columns are appended so nothing breaks during migration.

| Col | Header | Type | Rule |
|---|---|---|---|
| A | DATE | date | Sheet format `yyyy-mm-dd`; pipeline reads serials (no M/D ambiguity) |
| B | ACCOUNT | enum | from MASTERLIST `Accounts` |
| C | TRANSACTION_TYPE | enum | income, expense, refund, transfer_out, credit_purchase, credit_payment, loan_given, loan_received, loan_repayment_in, loan_repayment_out |
| D | SPENDING_TYPE | enum | **required** for expense/credit_purchase; **blank** otherwise |
| E | CATEGORY | enum | MASTERLIST |
| F | SUB_CATEGORY | enum | must belong to CATEGORY |
| G | AMOUNT | int | > 0, VND |
| H | TYPE_PAYMENT | enum | cash, bank_transfer, credit_card, momo |
| I | NOTE | text | required when SUB_CATEGORY = Others |
| J | REGRETTED | bool | renamed from `REGRETTED?` |
| K | TXN_ID | text | Apps Script, `T` + yyyyMMdd + 6-char random; never edited |
| L | TO_ACCOUNT | enum | required for transfer_out; pipeline generates the mirrored `transfer_in` |
| M | COUNTERPARTY | text | required for loan_* types |
| N | ENTRY_SOURCE | enum | sheet / telegram / migration / auto |
| O | UPDATED_AT | timestamp | Apps Script onEdit |

`transfer_in` is no longer entered manually; one `transfer_out` row with `TO_ACCOUNT` produces both legs in dbt.

**Cross-field rules** (enforced in Sheet conditional formatting *and* pipeline contract):

| Type | Account | Payment | Spending type | Category |
|---|---|---|---|---|
| credit_purchase | credit (SC Credit) | credit_card | required | any expense category |
| credit_payment | savings/expense | bank_transfer | blank | Debt › Credit Card Bill |
| transfer_out | savings/expense | bank_transfer | blank | Savings & Investing › Monthly Transfer |
| loan_* | any | any | blank | Debt › Lend out / Borrow / Repay… |
| income | savings/expense | any | blank | Income › * |
| refund | savings/expense | any | blank | the category of the original spend (flatmates' rent share, trip refund, company reimbursement) |

### 5.2 Configuration tabs

| Tab | Purpose | Key columns |
|---|---|---|
| `MASTERLIST` | Categories (one row per category › subcategory), accounts, enums | CATEGORY, SUB_CATEGORY, CATEGORY_TYPE, ACTIVE |
| `Monthly_Plans` | Monthly fixed budget and savings target. **Blank month inherits previous month** | YEAR, MONTH, FIXED_BUDGET, SAVINGS_TARGET |
| `Plan_Items` | Category envelopes. Blank month inherits previous | YEAR, MONTH, CATEGORY, BUDGETED |
| `Sinking_Funds` *(new)* | Lumpy known costs saved monthly | FUND, TARGET_AMOUNT, CURRENCY, FX_RATE, DUE_DATE, MONTHLY_CONTRIBUTION |
| `Settings` *(new)* | Alert thresholds, bonus rule, digest time | KEY, VALUE |

Initial values (from owner answers and spending history; base salary ≈ 38M from Oct 2026):

- **Family (Mom) envelope: 18–20M/month**, planned at 19M. Ad-hoc family spend beyond it is tagged `Family › Family extra` and alerted.
- **Living envelopes** (sum ≈ 10.2M):

  | Food & Drinks | Housing & Bills | Entertainment | Transportation | Personal Care + Shopping | Dating | Misc |
  |---|---|---|---|---|---|---|
  | 3.5 | 2.5 | 1.5 | 0.7 | 1.0 | 0.5 | 0.5 |

- **Monthly_Plans:** FIXED_BUDGET = Family + living ≈ 29.2M; SAVINGS_TARGET = base salary − fixed − sinking contributions.

  | | Until Education fund is complete (~10 months) | After |
  |---|---|---|
  | Base salary | 38.2 | 38.2 |
  | Family | 19.0 | 19.0 |
  | Living | 10.2 | 10.2 |
  | Education sinking | 7.5 | 0 |
  | **Monthly saving** | **≈ 1.5 (4%)** | **≈ 9.0 (24%)** |

  Saving from base salary is thin during the Education period, so the **bonus rule is the main savings engine** and `mart_alert_candidates` warns when any living envelope overruns. Levers: Family at the 18M lower bound (+1M/month); living cap at 9M (+1.2M/month).

- **Sinking_Funds:** `Education – Degree`: 4 payments × 720 USD, one every 2.5 months → 2,880 USD, contribution 288 USD/month (≈ 7.5M VND at 26,000 VND/USD; FX_RATE editable).
- **Settings:** `bonus_rule_pct = 50` (≥50% of any income above base salary goes to savings), `alert_pct = 80,100`, `digest_time = 21:30`.
- **Investment account** `investment (Funds & Stocks)` is added to Accounts. Money moved there is a `transfer_out` with `TO_ACCOUNT = investment`, so it counts as **saving, not spending**. Fund/stock purchases inside it are not tracked (contributions only; market value out of scope for v2).
- **Education account** `education (Sacombank)` holds tuition money set aside. Moving money in or out is a `transfer_out`, which counts against no envelope; the tuition itself counts as Education spending when it is paid, so it is never counted twice.
- **Start-of-month transfer** (SC savings → ACB) is entered as one `transfer_out` row with `TO_ACCOUNT = expense (ACB)`. The bot sends a reminder on the 1st.

### 5.3 Apps Script (`apps_script/`, versioned in repo)

- `onEdit`: stamp `TXN_ID` if empty, set `UPDATED_AT`, set `ENTRY_SOURCE=sheet`.
- **Dependent dropdown without helper tab**: on CATEGORY edit, set data validation of SUB_CATEGORY in that row to the MASTERLIST subset. Replaces the 25k-row `DEPENDENT-DROPDOWN` tab.
- `setupV13()` (Finance menu): idempotent one-off setup: headers, `TXN_ID` backfill (`T` + date + row), account dropdowns with the investment account, `refund` type, `Sinking_Funds` and `Settings` tabs.
- `logSubscriptions()` (monthly trigger, installed by `setupSubscriptions()`): logs the active rows of the `Subscriptions` tab as credit purchases dated the 1st; skips those already logged that month.
- `migrateVer11()` (Finance menu): builds `Daily_Expense_Ver1.1_std` (§10) inside the sheet, so no personal data passes through other systems.

### 5.4 Telegram bot — `finbot` (Node/TS, Cloud Run service, webhook)

| Feature | Example |
|---|---|
| Quick entry | `35k cf` → inline buttons *Food & Drinks › Coffee/Drinks · fixed/extra* → appended row, replies with remaining envelope |
| Grammar | `<amount>[k|tr|m] <alias> [note] [#extra] [#regret] [@acb|@sc|@cc] [d-1]` |
| Aliases | `cf`→Coffee/Drinks, `an`→Daily meals, `grab`, `xang`→Fuel… stored in MASTERLIST `ALIAS` column |
| Commands | `/today`, `/budget`, `/month`, `/undo`, `/sync` (triggers Cloud Run Job), `/fund` |
| Security | Accepts updates only from your `chat_id`; webhook secret token header; bot token in Secret Manager |

The bot writes to the **Sheet**, not to BigQuery, so the Sheet remains the single source of truth. Budget replies read `marts.envelope_status_mtd` plus rows entered since the last run.

## 6. Ingestion — `finpipe` (Python 3.12 CLI, Docker)

```
finpipe run-all          # extract → validate → snapshot → load → dbt → alerts
finpipe extract --tab Daily_Expense
finpipe migrate-v11 --dry-run      # Ver1.1 → v1.3 layout (see §10)
finpipe alerts --digest
```

### 6.1 Extract
- One `spreadsheets.values.batchGet` for all registered tabs with `valueRenderOption=UNFORMATTED_VALUE`, `dateTimeRenderOption=SERIAL_NUMBER`. Amounts arrive as numbers and dates as serials: no comma or M/D parsing.
- Tabs are declared in `pipeline_manifest.yaml` (successor of `pipeline_manifest.json`): tab name, contract, target table.

### 6.2 Validate (data contracts)
- One contract per tab in `finpipe/contracts.py`, implementing §5.1 rules. Severity `error` rejects the row (bad date, amount ≤ 0, unknown account or type, duplicate `TXN_ID`); severity `warn` loads the row and reports it (cross-field rules, category not in MASTERLIST, "Others" without a note).
- Rows that are blank in every key column (template rows) are skipped, not reported.
- Rows failing a rule are **not dropped silently**: they go to `raw.<tab>_rejects` with `rule`, `row_number`, `txn_id`, and are reported in Telegram.
- Hard failures (missing header, >20% rejects) abort the run.

### 6.3 Snapshot to GCS (immutable)
```
gs://<bucket>/raw/daily_expense/dt=2026-11-28/run_id=20261128T150002Z/extract.parquet  # cells as returned by the API
gs://<bucket>/raw/daily_expense/dt=2026-11-28/run_id=…/typed.parquet     # rows that passed the contract
gs://<bucket>/raw/daily_expense/dt=2026-11-28/run_id=…/_manifest.json    # row counts, sha256, schema
gs://<bucket>/raw/_validation_issues/dt=…/run_id=…/issues.parquet
gs://<bucket>/raw/masterlist/dt=…/…
gs://<bucket>/legacy/expenses_raw.csv                                    # old files, read-only
```
- Object versioning on; lifecycle: Nearline after 90 days is unnecessary at this size, so just delete snapshots older than 400 days, keeping the 1st of each month forever.

### 6.4 Load to BigQuery
- Load job (Parquet) into `raw.<source>` partitioned by `snapshot_date`, replacing that day's partition (`table$YYYYMMDD`, `WRITE_TRUNCATE`). Each day keeps its latest run; earlier days are history.
- Issues go to `raw.validation_issues` the same way; the run log is appended to `ops.pipeline_runs`.
- Load jobs are free in BigQuery.

## 7. Warehouse — BigQuery

### 7.1 Datasets

| Dataset | Contents | Written by |
|---|---|---|
| `raw` | one table per tab, partitioned by `snapshot_date`; `*_rejects` | finpipe |
| `staging` | `stg_*` views: latest snapshot, typed, renamed | dbt |
| `core` | dims and facts | dbt |
| `marts` | dashboard and alert tables | dbt |
| `ml` | BQML models, forecasts, anomalies | dbt (+ BQML) |
| `ops` | `pipeline_runs`, `alert_log` | finpipe |
| `dev_*` / `ci_*` | per-developer and CI targets | dbt |

Location: **`asia-southeast1`** for all datasets, matching the existing bucket `expense-data-lake-dev` (load jobs require co-location). The new snapshot layout lives under `raw/<tab>/dt=…/`; existing `raw/`, `processed/` and `archive/` objects move under `legacy/` once Phase 3 is verified.

### 7.2 dbt model graph

```mermaid
flowchart LR
  r1[raw.daily_expense] --> s1[stg_transactions]
  r2[raw.daily_expense_v11_std] --> s1
  r3[raw.masterlist] --> s2[stg_categories] & s3[stg_accounts]
  r4[raw.monthly_plans] --> s4[stg_plans]
  r5[raw.plan_items] --> s5[stg_plan_items]
  r6[raw.sinking_funds] --> s6[stg_sinking_funds]
  s1 --> i1[int_transactions_enriched<br/>mirror transfers · cash/budget effect]
  s2 --> d1[dim_category]
  s3 --> d2[dim_account]
  dd[dim_date] 
  i1 --> f1[fct_transactions]
  s4 & s5 --> i2[int_plans_filled<br/>carry-forward]
  f1 & i2 --> m1[mart_budget_vs_actual_monthly]
  f1 & i2 & dd --> m2[mart_envelope_status_mtd]
  f1 --> m3[mart_account_balance_daily]
  f1 --> m4[mart_credit_outstanding]
  f1 --> m5[mart_loans_by_counterparty]
  f1 & s6 --> m6[mart_sinking_funds]
  f1 --> m7[mart_monthly_summary]
  f1 --> ml1[ml_spend_forecast]
  f1 --> ml2[ml_anomalies]
  m2 & m4 & m6 & ml2 --> a1[mart_alert_candidates]
```

### 7.3 Core semantics: `int_transactions_enriched`

| transaction_type | cash effect on `account` | counts as spend (budget) | notes |
|---|---|---|---|
| income | + | no | `is_bonus` = income above rolling base salary |
| expense | − | **yes** | |
| refund | + | **reduces** spend in its category | flatmates' rent share, refunds, reimbursements |
| credit_purchase | 0 (card liability +) | **yes**, on purchase date | |
| credit_payment | − (card liability −) | no | category ignored. This fixes the double counting |
| transfer_out | − on account, + on TO_ACCOUNT | no | mirrored row generated |
| loan_given / loan_repayment_out | − | no | receivable/payable tracked per counterparty |
| loan_received / loan_repayment_in | + | no | |

`fct_transactions` grain: one row per `txn_id` (plus generated mirror legs `txn_id||'-in'`). Latest snapshot wins, so an edited row simply has new values and a deleted row disappears.

### 7.4 Marts (consumed by Looker Studio, Streamlit, bot, alerts)

| Mart | Grain | Key fields |
|---|---|---|
| `mart_monthly_summary` | month | income, base_income, bonus_income, spend, fixed_spend, extra_spend, regretted_spend, savings, savings_rate |
| `mart_budget_vs_actual_monthly` | month × category | budgeted, actual, remaining, pct_used |
| `mart_envelope_status_mtd` | today × category | budgeted, spent_mtd, pct_used, daily_burn, projected_eom, days_left, safe_to_spend_per_day |
| `mart_account_balance_daily` | day × account | cash_balance |
| `mart_credit_outstanding` | day | purchased, paid, outstanding |
| `mart_loans_by_counterparty` | counterparty | lent, borrowed, repaid, open_balance |
| `mart_sinking_funds` | fund × month | target, contributed, remaining, on_track |
| `mart_category_trends` | month × category × subcategory | spend, 3-mo avg, YoY |
| `mart_alert_candidates` | alert | type, severity, message, dedup_key |

### 7.5 Prediction (`ml` dataset)

| Model | Method | Output |
|---|---|---|
| End-of-month projection | Deterministic: spent_mtd + (avg daily discretionary burn × days_left) + known fixed items not yet paid | `mart_envelope_status_mtd.projected_eom` |
| Monthly spend forecast | BigQuery ML `ARIMA_PLUS` on daily discretionary spend (holiday region VN, so Tết is handled) | `ml.spend_forecast` (next 90 days, 80% interval) |
| Anomalies | `ML.DETECT_ANOMALIES` on daily spend plus z-score per subcategory | `ml.anomalies` |
| Advice rules | SQL rules: bonus rule, extra share >15%, envelope overrun 2 months in a row, regretted spend trend | `mart_alert_candidates` (type=`advice`) |

The deterministic projection is the primary number; ARIMA becomes meaningful once ~24 months of clean data exist (true after the Ver1.1 migration).

### 7.6 Data quality
- dbt tests: `unique`/`not_null` on `txn_id`, `relationships` to dims, `accepted_values` for enums, custom tests for §5.1 cross-field rules, `dbt_utils.expression_is_true` for `amount > 0`.
- Freshness: `raw.daily_expense` snapshot must be < 26h old.
- Reconciliation test: `mart_account_balance_daily` vs manual balances (optional `Balances` tab entered monthly).

## 8. Alerts (Telegram)

| Alert | Trigger | Time |
|---|---|---|
| Daily digest | always | right after the 22:00 run (~22:05 ICT) |
| Envelope warning | category `pct_used` crosses 80% | in digest |
| Envelope over | crosses 100% | immediately after run |
| Projected overrun | `projected_eom > budgeted × 1.05` | digest |
| Bonus received | `is_bonus` income detected | next run: "Move ≥ X to savings" |
| Sinking fund behind | contributed < schedule | weekly (Mon) |
| Credit card | outstanding > 0 on day 20 of month | digest |
| Transfer reminder | 1st of month, no `transfer_out` yet | 09:00 |
| Data rejects | `*_rejects` non-empty | after run, with row numbers |
| Pipeline failure | job non-zero | immediately |

Dedup via `ops.alert_log(dedup_key, sent_at)` so the same 80% alert isn't sent twice in a month.

Example digest:
```
📊 28 Nov — spent 21.7M / 19.0M (114%) · projected 23.1M
🍜 Food 2.4/3.5M · 👪 Family 13.8/8.0M ⚠️ · 🎮 Ent 2.0/1.5M ⚠️
🎓 Education fund: 2/4 paid · next 720 USD due ~15 Jan
💳 Card outstanding 4.8M · ✅ 0 rejected rows
```

## 9. Presentation

### 9.1 Looker Studio v2 (rebuild of the current "Budget Management" report)

Current report findings: built on Ver1.1 Flow-in/Flow-out (inflated by loans, card payments and transfers); top-expense table shows double-counted card spend; one widget still bound to a Universal Analytics source (delete it); "Daily meals 59.7M" header mislabeled over a category donut.

Every page is bound to **one** BigQuery mart (no blending), keeping the dark theme.

| Page | Source | Widgets |
|---|---|---|
| 1. This Month | `mart_envelope_status_mtd`, `mart_monthly_summary` | Gauge: spent vs fixed budget; projected EOM; savings rate; bullet chart per envelope; safe-to-spend/day |
| 2. Budget vs Actual | `mart_budget_vs_actual_monthly` | Heatmap month × category (% used); table with remaining |
| 3. Trends | `mart_monthly_summary`, `mart_category_trends` | Income/spend/savings combo 2023→now; bonus months highlighted; stacked categories; YoY |
| 4. Credit & Loans | `mart_credit_outstanding`, `mart_loans_by_counterparty` | Outstanding line; open loans by person (replaces "Credit Tracking" page) |
| 5. Goals & Funds | `mart_sinking_funds` | Education fund progress; emergency fund (target 3× essentials) |
| 6. Forecast & Anomalies | `ml.spend_forecast`, `ml.anomalies` | Forecast band; flagged transactions |
| 7. Transactions | `fct_transactions` | Explorer with filters (regretted, extra, account) |

`Self_Investment` and `Pivot Expense` pages are retired (data no longer maintained / replaced by page 7).

Cost guard: Looker Studio queries BigQuery on every view. Marts are small tables and data freshness cache is set to 12h.

### 9.2 Streamlit
Kept as the "data science" front-end (forecast exploration, what-if budget simulator). Switches to `google-cloud-bigquery`; deploys to Streamlit Community Cloud with a read-only service account; existing Google OIDC allowlist stays.

## 10. Migration of Ver1.1 (Oct 2023 – Apr 2026)

`finpipe.migrate_v11` (Python, reference) and `apps_script/Migrate.js` (same rules, run from the sheet's Finance menu) produce a reviewable tab `Daily_Expense_Ver1.1_std` in the v1.3 layout with an extra `MIGRATION_NOTE` / `NEEDS_REVIEW` column. Originals are never modified.

| Ver1.1 | → v1.3 |
|---|---|
| INPUT / OUTPUT | AMOUNT (positive) + TRANSACTION_TYPE |
| TYPE_PAYMENT `Extra F Save` | SPENDING_TYPE `extra`, ACCOUNT savings (SC Bank) |
| TYPE_PAYMENT `Monthly Expense` / `Income` | SPENDING_TYPE `fixed`, ACCOUNT expense (ACB) |
| TYPE_PAYMENT `Credit` | `credit_purchase`, ACCOUNT credit (SC Credit), PAYMENT credit_card |
| Food › Daily meals / Drinks | Food & Drinks › Daily meals / Coffee/Drinks |
| Entertainment › Drinks | Food & Drinks › Coffee/Drinks *(NEEDS_REVIEW)* |
| Entertainment › wasteful | Entertainment › Others, REGRETTED=TRUE |
| Household Expenses › Rent/Mortgage | Housing & Bills › Rent |
| Give Mom › * | Family › Mom allowance |
| Extra F Saves › Must utilize / wasteful | Miscellaneous › Others (+ REGRETTED for wasteful) |
| Debt Payments › Paid Back / notes "Pay for Credit card" | `credit_payment`, Debt › Credit Card Bill |
| Debt Payments › Computer Science Degree / Courses | Education › Degree / Courses |
| Lend money › Borrow From (out) | `loan_given`, COUNTERPARTY from note |
| Lend money › Pay For (in) | `loan_repayment_in`, COUNTERPARTY from note |
| Note "Reimbursement From Company" | `refund` › Education › Courses *(NEEDS_REVIEW)* |
| Inflows on Housing (flatmates' rent share), Entertainment (trip refunds) | `refund` on the mapped category |
| Inflows with notes "Me cho", "Mom" | `income` › From Mom |
| Savings & Investing › Stocks | `transfer_out`, TO_ACCOUNT investment *(NEEDS_REVIEW)* |

Known reconciliation items flagged for review: Oct 2025 "LOST (un-logical paysheet)" 11M; Ver1.2 `credit_purchase` rows on ACB/bank_transfer (17 rows); Ver1.2 `credit_payment` rows categorized Education.

## 11. Infrastructure & cost ($0 target)

| Resource | Free tier (monthly) | Expected use |
|---|---|---|
| BigQuery | 10 GB storage, 1 TB query, load jobs free | < 100 MB, < 5 GB query |
| BigQuery ML | 10 GB CREATE MODEL processing | < 0.1 GB |
| Cloud Run (job + bot service) | 180k vCPU-s, 360k GiB-s, 2M requests | ~3k vCPU-s |
| Cloud Scheduler | 3 jobs | 2 (daily run, 1st-of-month reminder) |
| Cloud Storage | 5 GB-month free in US regions only; bucket is in Singapore at ~$0.02/GB-month | < 100 MB → ≈ $0.002/month (rounds to $0.00) |
| Artifact Registry | 0.5 GB | 2 images, cleanup policy keeps last 3 |
| Secret Manager | 6 active versions | 2 (Telegram token, webhook secret) |
| Cloud Logging | 50 GB | negligible |
| GitHub Actions | 2,000 min private / unlimited public | CI only |

Guardrails: BigQuery custom quota 50 GB/day per project; dbt `maximum_bytes_billed`; Cloud Billing budget alert at $1; Artifact Registry cleanup policy.

**Bootstrap (one-time, by the owner in Cloud Shell):** `infra/bootstrap.sh` enables APIs, creates the Terraform state bucket and the Workload Identity Federation pool bound to `thoness-nguyen/personal-finance-pipeline`. After that, all changes go through GitHub Actions. No one (including AI assistants) needs a stored key.

**Terraform** (`infra/terraform`): bucket (versioning + lifecycle), datasets, service accounts + IAM, Artifact Registry, Cloud Run job/service, Scheduler, Secret Manager, Workload Identity Federation pool for GitHub, budget.

### 11.1 Identity & security

| Principal | Roles |
|---|---|
| `sa-finpipe` (Cloud Run Job) | Sheets read (sheet shared to SA), GCS objectAdmin on bucket, BigQuery dataEditor on raw/staging/core/marts/ml/ops, jobUser |
| `sa-finbot` (bot service) | Sheets edit (sheet shared to SA), BigQuery dataViewer on marts, `run.jobs.run` on finpipe, secretAccessor |
| `sa-dashboard` (Streamlit) | BigQuery dataViewer on marts/ml, jobUser |
| GitHub Actions (WIF, repo-scoped) | Artifact Registry writer, Cloud Run developer, BigQuery on `ci_*` |

No JSON keys in GitHub secrets or in the repo. **The repository is public**, so:
- Sheet ID, bucket name, Telegram chat id and project id are GitHub Actions *variables* / Terraform `tfvars` (git-ignored), not hard-coded. `pipeline_manifest.json` now uses `${SHEET_ID}`.
- No exported data, notebook outputs or screenshots with amounts are committed; CI fails if `*.csv`/`*.parquet` are added.
- The sheet is shared only with the two service accounts, never "anyone with the link".
- Public repo means unlimited free GitHub Actions minutes. Bucket uniform access, public access prevention enforced. The bot ignores all chats except the owner's `chat_id`.

## 12. CI/CD (GitHub Actions)

| Workflow | Trigger | Steps |
|---|---|---|
| `ci.yml` | PR, push to main | pytest (finpipe); Apps Script parity test; terraform fmt/validate; image build; no data files committed. Later: finbot tests, `dbt build --target ci` |
| `deploy_finpipe.yml` | push to main (finpipe/**), manual | WIF auth → build & push image → update Cloud Run Job → optional run |
| — | — | Terraform is applied by the owner from Cloud Shell (`infra/bootstrap.sh`); CI only runs `fmt`/`validate`, so the deployer identity never needs IAM-admin rights |

Retired: `etl_pipeline.yml` (cron moves to Cloud Scheduler), `dbt_run.yml` (folded into CI/deploy), `deploy_streamlit.yml` stub, `sync_local.ps1`.

## 13. Observability
- Structured JSON logs (run_id, step, tab, rows) → Cloud Logging.
- `ops.pipeline_runs(run_id, started_at, finished_at, status, rows_extracted, rows_rejected, dbt_status, git_sha)`.
- Looker Studio "Ops" mini page: last run, rejects trend.
- Telegram on any failure.

## 14. Repository layout

```
apps_script/                  In-sheet automation (TXN_ID, dropdowns, Ver1.1 converter) + parity test
finpipe/                      Nightly batch job (Python): extract, contracts, snapshot, load, dbt, alerts
transformation/dbt/           dbt-bigquery: staging/ core/ marts/ reporting/ ml/; ci/ (DuckDB runner, demo data)
finbot/                       Telegram bot (Node/TypeScript)
visualization/streamlit_app/  Dashboard (Streamlit) + demo/ synthetic dataset
infra/                        terraform/, bootstrap.sh, setup_telegram.sh, setup_dashboard.sh
docs/                         technical-design.md, adr/, looker-studio-v2.md, images/
docker-compose.yml            local: dashboard on demo data; finpipe check against the real sheet
```

The v1 code (FastAPI/Node ingestion, MySQL, laptop sync, MySQL dbt project) was removed in
Phase 7 and remains in git history.

## 15. Delivery plan

| Phase | Deliverables | Done when |
|---|---|---|
| **0. Stabilize current stack** ✅ | Fix regret column, subcategory lookup by (category, sub), dbt test yml, align seed names with MASTERLIST | Current pipeline loads correct data |
| **1. Sheet v1.3** ✅ | Apps Script (TXN_ID, UPDATED_AT, dropdown), new columns, config tabs, backfill IDs, `Ver1.1_std` tab | Every row has TXN_ID; you approve the migrated tab |
| **2. Platform** ✅ | Terraform, WIF, finpipe extract → contracts → GCS snapshots → BQ raw (`infra/README.md`) | Daily snapshot partitions land in BQ from Cloud Run |
| **3. Models** ✅ | dbt-bigquery staging/core/marts run by the nightly job; CI runs every model and test on DuckDB with a synthetic fixture (`transformation/dbt/README.md`) | Budget vs actual matches a manual check for Oct + Nov 2026 |
| **4. Control** ✅ | finbot (entry + commands, `finbot/README.md`), alerts engine in finpipe, digest after each nightly run, `infra/setup_telegram.sh` | 1 week of digests received; entry via Telegram works |
| **5. Dashboards** ✅ | `rpt_*` reporting tables (one per page); Streamlit dashboard on Cloud Run with Google sign-in (`visualization/streamlit_app`), tested headless in CI; optional Looker Studio guide `docs/looker-studio-v2.md` | Old report retired |
| **6. Prediction** ✅ | ARIMA_PLUS monthly and daily (VN holidays) forecasts, model month-end projection, daily anomalies, leave-one-out unusual entries; Telegram: digest projection, unusual-entry alerts, monthly advice; dashboard forecast band | Forecast page live; monthly advice message |
| **7. Clean-up** ✅ code | v1 code and workflows removed; portfolio README; ADRs (`docs/adr/`); synthetic demo dataset and screenshots | Repo reflects this design |

Each phase becomes a milestone on the GitHub Project board; table rows map to issues.

## 16. Risks

| Risk | Mitigation |
|---|---|
| Sheets API quota / auth expiry | One batchGet per run; service account (no user OAuth) |
| You edit a row without TXN_ID (e.g. paste) | onEdit stamps it; contract rejects missing IDs and alerts |
| Free-tier changes | Billing budget alert at $1; everything is portable (Parquet + dbt) |
| Telegram outage | Digest also written to `ops.alert_log`; visible on Ops page |
| Category taxonomy changes | MASTERLIST `ACTIVE` flag; history keeps old names through SCD-1 mapping table |

## 17. Resolved questions

| Question | Answer | Impact |
|---|---|---|
| Bucket location | `expense-data-lake-dev`, asia-southeast1 | BigQuery datasets in asia-southeast1 (§7.1); storage ≈ $0.002/month (§11) |
| Repo visibility | Public | Config via variables, data hygiene rules (§11.1) |
| "18–20M fixed" | Monthly amount for Mom (Family envelope) | Budget table (§5.2); saving thin during Education period |
| Investment account | Exists, not tracked | New account; transfers count as saving (§5.2) |
| Notification channel | Telegram (Messenger 24-hour window blocks scheduled alerts) | D6 |
| GCP console access for assistants | Not needed | One-time Cloud Shell bootstrap + keyless CI (§11) |
