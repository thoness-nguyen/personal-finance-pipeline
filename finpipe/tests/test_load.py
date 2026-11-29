import re
from pathlib import Path

from finpipe.load import ALERT_LOG_SCHEMA, RUNS_SCHEMA

TF = Path(__file__).resolve().parents[2] / "infra" / "terraform" / "bigquery.tf"


def terraform_schema(table_id: str) -> list[tuple[str, str, str]]:
    """Columns of one google_bigquery_table block in bigquery.tf."""
    block = TF.read_text().split(f'table_id            = "{table_id}"', 1)[1].split("\nresource ", 1)[0]
    fields = re.findall(r'\{\s*name = "(\w+)", type = "(\w+)"(?:, mode = "(\w+)")?\s*\}', block)
    return [(n, t, m or "NULLABLE") for n, t, m in fields]


def test_run_log_schema_matches_terraform():
    """A mismatch here made the first Cloud Run execution fail (run_id REQUIRED vs NULLABLE)."""
    assert terraform_schema("pipeline_runs") == RUNS_SCHEMA


def test_alert_log_schema_matches_terraform():
    assert terraform_schema("alert_log") == ALERT_LOG_SCHEMA
