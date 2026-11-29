"""Data access: BigQuery `marts` tables, or JSON fixtures for tests and local runs.

FINDASH_FIXTURES=<dir> reads <dir>/<table>.json (list of records) instead of BigQuery.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

TABLES = {
    "rpt_kpi_month", "mart_envelope_status_mtd", "rpt_budget_vs_actual", "rpt_monthly_trend",
    "rpt_category_month", "mart_credit_monthly", "mart_loans_by_counterparty", "mart_sinking_funds",
    "rpt_transactions", "mart_unusual_transactions",
    # BigQuery ML outputs (may be missing if the nightly ML step failed)
    "ml_spend_forecast_monthly", "mart_month_end_forecast",
}
DATE_COLUMNS = {"month_start", "txn_date", "next_due_date", "first_date", "last_date", "today"}


def _fixture_dir() -> Path | None:
    d = os.environ.get("FINDASH_FIXTURES")
    return Path(d) if d else None


@st.cache_resource
def _client():
    from google.cloud import bigquery

    return bigquery.Client(project=os.environ.get("GCP_PROJECT"),
                           location=os.environ.get("BQ_LOCATION", "asia-southeast1"))


@st.cache_data(ttl=3600, show_spinner=False)
def table(name: str) -> pd.DataFrame:
    """A whole marts table. The tables are small; they change once a night."""
    if name not in TABLES:
        raise ValueError(f"unknown table {name}")
    fixtures = _fixture_dir()
    if fixtures:
        df = pd.DataFrame(json.loads((fixtures / f"{name}.json").read_text()))
    else:
        from google.cloud import bigquery

        job = _client().query(f"select * from marts.{name}",
                              job_config=bigquery.QueryJobConfig(maximum_bytes_billed=200_000_000))
        df = job.to_dataframe()
    for col in DATE_COLUMNS & set(df.columns):
        df[col] = pd.to_datetime(df[col])
    return df


def optional_table(name: str) -> pd.DataFrame:
    """Like table(), but an empty frame if the table is missing (e.g. the ML step failed)."""
    try:
        return table(name)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=600, show_spinner=False)
def last_refresh() -> str | None:
    """When the nightly pipeline last finished successfully (ICT)."""
    if _fixture_dir():
        return "sample data (not real)"
    rows = list(_client().query(
        "select max(finished_at) as t from ops.pipeline_runs where status = 'ok'").result())
    t = rows[0]["t"] if rows else None
    return pd.Timestamp(t).tz_convert("Asia/Ho_Chi_Minh").strftime("%d %b %H:%M") if t is not None else None
