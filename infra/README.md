# Infrastructure (Phase 2)

Everything runs in project `budget-manage-1`, region `asia-southeast1` (same as the
`expense-data-lake-dev` bucket). See `docs/technical-design.md` sections 6, 7.1 and 11.

| Resource | Purpose |
|---|---|
| Cloud Run Job `finpipe` | Daily batch: sheet → GCS snapshots → BigQuery `raw` → `dbt build` (staging, core, marts) |
| Cloud Scheduler `finpipe-daily` | Starts the job at 22:00 Asia/Ho_Chi_Minh |
| Cloud Run service `finbot` | Telegram bot (webhook), see `finbot/README.md` |
| Cloud Run service `dashboard` | Streamlit dashboard, Google sign-in for one account, see `visualization/streamlit_app/README.md` |
| Secret Manager `telegram-*` | Bot token, chat id, webhook secret (values added by `setup_telegram.sh`) |
| BigQuery datasets `raw`, `staging`, `core`, `marts`, `ml`, `ops` | Warehouse |
| Artifact Registry `finpipe` | Container images (keeps the latest 2 of each) |
| Service accounts `finpipe-job`, `finpipe-scheduler`, `github-deployer` | Least-privilege identities |
| Workload Identity pool `github` | Keyless deploys, only from `main` of this repo |

No service-account keys are created anywhere.

## One-time setup (about 10 minutes)

1. Open [Cloud Shell](https://shell.cloud.google.com) in project `budget-manage-1`.
2. Clone and run the bootstrap:
   ```bash
   git clone https://github.com/thoness-nguyen/personal-finance-pipeline.git
   cd personal-finance-pipeline
   bash infra/bootstrap.sh
   ```
   It asks for the Google Sheet id once, shows the Terraform plan and asks you to type `yes`.
3. Share the Google Sheet as **Viewer** with the `finpipe-job@…` account it prints.
4. In GitHub: **Settings → Secrets and variables → Actions → Variables**, add the five
   `GCP_*` variables it prints. They are identifiers, not secrets.
5. GitHub **Actions → Deploy finpipe → Run workflow** (on `main`). It builds the image,
   deploys it and runs the job once.

Until step 5, the job uses Google's sample image, so a scheduled run does nothing harmful.

## Telegram bot and alerts (Phase 4, about 10 minutes)

1. In Telegram, open **@BotFather**, send `/newbot`, choose a name and a username ending in
   `bot`. Keep the token it gives you (do not paste it in chats or files).
2. In Cloud Shell: `cd personal-finance-pipeline && git pull && bash infra/bootstrap.sh`
   (adds the bot service, secrets and alert log; type `yes`).
3. Share the Google Sheet as **Editor** with `finbot@budget-manage-1.iam.gserviceaccount.com`.
4. GitHub **Actions → Deploy finbot → Run workflow** (and **Deploy finpipe**, for alerts).
5. In Cloud Shell: `bash infra/setup_telegram.sh`. Paste the token at the hidden prompt,
   press Start in your bot when asked. You get "✅ Connected" in Telegram.

From then on: send expenses to the bot; after each nightly run (~22:05) you get the digest
and any new alerts (each alert once per month, logged in `ops.alert_log`).

## Dashboard (about 10 minutes)

1. Cloud Shell: `cd personal-finance-pipeline && git pull && bash infra/bootstrap.sh`.
   It asks once for your Google account email (the only account allowed in), then `yes`.
2. GitHub **Actions → Deploy dashboard → Run workflow**.
3. Cloud Shell: `bash infra/setup_dashboard.sh`. It prints the exact steps to create a Google
   sign-in client (consent screen in "Testing" with you as test user, a "Web application"
   client with the redirect URI it shows), then asks for the Client ID and, hidden, the secret.
4. Open the dashboard URL that bootstrap printed and sign in.

## Checking a run

```sql
-- latest run, one row per tab
SELECT source, status, rows_extracted, rows_loaded, rows_rejected, warnings, error
FROM ops.pipeline_runs
WHERE run_id = (SELECT MAX(run_id) FROM ops.pipeline_runs);

-- what the validation flagged in today's snapshot
SELECT source, sheet_row, txn_id, severity, rule, message
FROM raw.validation_issues
WHERE snapshot_date = CURRENT_DATE('Asia/Ho_Chi_Minh')
ORDER BY severity, source, sheet_row;
```

Run on demand: `gcloud run jobs execute finpipe --region asia-southeast1 --wait`.
Logs: Cloud Run → Jobs → finpipe → Logs (structured JSON, one line per step).

## Local runs

```bash
cd finpipe && pip install -e ".[dev]" && python -m pytest -q
SHEET_ID=<id> python -m finpipe check      # validate the sheet, writes nothing (uses your gcloud login)
```
`gcloud auth application-default login --scopes=https://www.googleapis.com/auth/spreadsheets.readonly,https://www.googleapis.com/auth/cloud-platform`
gives the local credentials `check` needs.

## Cost

All within free tiers except Singapore storage (~$0.002/month for < 100 MB) and
container images above Artifact Registry's 0.5 GB free storage (a few cents a month). Load jobs
are free; queries in Phase 2 touch only the run log. Set `billing_account_id` in
`terraform.tfvars` to add a $1 budget alert.
