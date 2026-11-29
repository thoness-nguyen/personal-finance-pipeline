# Infrastructure (Phase 2)

Everything runs in project `budget-manage-1`, region `asia-southeast1` (same as the
`expense-data-lake-dev` bucket). See `docs/technical-design.md` sections 6, 7.1 and 11.

| Resource | Purpose |
|---|---|
| Cloud Run Job `finpipe` | Daily batch: sheet → GCS snapshots → BigQuery `raw` → `dbt build` (staging, core, marts) |
| Cloud Scheduler `finpipe-daily` | Starts the job at 22:00 Asia/Ho_Chi_Minh |
| BigQuery datasets `raw`, `staging`, `core`, `marts`, `ml`, `ops` | Warehouse |
| Artifact Registry `finpipe` | Container images (keeps the latest 3) |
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

All within free tiers except Singapore storage (~$0.002/month for < 100 MB). Load jobs
are free; queries in Phase 2 touch only the run log. Set `billing_account_id` in
`terraform.tfvars` to add a $1 budget alert.
