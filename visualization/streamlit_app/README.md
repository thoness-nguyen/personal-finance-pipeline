# Finance dashboard (Streamlit on Cloud Run)

Six pages read the BigQuery tables built nightly by dbt (`marts.rpt_*`, `marts.mart_*`):
This Month, Budget vs Actual, Trends, Credit & Loans, Goals & Funds, Transactions.
Sign-in is Google (Streamlit OIDC) and only `ALLOWED_EMAILS` get in.

| Path | Purpose |
|---|---|
| `app.py` | Navigation, sign-in gate, "data as of" |
| `views/` | One file per page |
| `utils/data.py` | BigQuery reads (cached 1 h); `FINDASH_FIXTURES=<dir>` reads JSON instead |
| `utils/charts.py`, `utils/fmt.py` | Chart builders and VND formatting (unit-tested) |
| `tests/` | Every page rendered headless on a synthetic fixture, plus number checks |

## Run locally

```bash
pip install -r requirements.txt pytest
python -m pytest -q tests
FINDASH_FIXTURES=tests/fixtures DASHBOARD_AUTH=off streamlit run app.py   # synthetic data
```

Against BigQuery: `gcloud auth application-default login`, then
`GCP_PROJECT=budget-manage-1 DASHBOARD_AUTH=off streamlit run app.py`.
`DASHBOARD_AUTH=off` is ignored on Cloud Run.

## Deploy

`infra/README.md` → "Dashboard". The image deploys automatically from `main`
(`.github/workflows/deploy_dashboard.yml`).
