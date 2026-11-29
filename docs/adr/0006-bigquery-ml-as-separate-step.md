# 6. BigQuery ML forecasts as a separate, non-blocking step

**Status:** accepted

**Context.** Forecasts (ARIMA_PLUS) and anomaly detection only run inside BigQuery and are
the newest, least proven part of the pipeline.

**Decision.** dbt models tagged `bqml` run after the core build (`--select tag:bqml`). Their
model objects are retrained nightly in pre-hooks; outputs are ordinary tables in `marts`.

**Consequences.** If the ML step fails, the core marts, dashboard and Telegram digest still
update and the failure is reported. CI runs every other model on DuckDB and skips `bqml`
models; dashboard pages work without the ML tables.
