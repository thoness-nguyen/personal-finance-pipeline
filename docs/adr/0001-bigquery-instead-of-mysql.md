# 1. BigQuery instead of MySQL

**Status:** accepted (Nov 2026)

**Context.** v1 loaded MySQL inside GitHub Actions, where the database was thrown away after
each run; the only lasting copy lived on a laptop. A personal project must cost $0.

**Decision.** BigQuery is the warehouse. The Google Sheet stays the place where data is entered.

**Why.** Free tier (10 GB storage, 1 TB queries) covers years of data; native loads from GCS;
native connectors for Looker Studio; mature dbt adapter; BigQuery ML for forecasting. A hosted
MySQL (Cloud SQL) costs money and still needs loader code.

**Consequences.** No enforced foreign or unique keys, so dbt tests enforce them. Queries are
capped (`maximum_bytes_billed`) to rule out surprise costs.
