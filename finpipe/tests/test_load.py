import re
from pathlib import Path

from finpipe.load import RUNS_SCHEMA

TF = Path(__file__).resolve().parents[2] / "infra" / "terraform" / "bigquery.tf"


def test_run_log_schema_matches_terraform():
    """A mismatch here made the first Cloud Run execution fail (run_id REQUIRED vs NULLABLE)."""
    block = TF.read_text().split('table_id            = "pipeline_runs"', 1)[1]
    fields = re.findall(r'\{\s*name = "(\w+)", type = "(\w+)"(?:, mode = "(\w+)")?\s*\}', block)
    assert [(n, t, m or "NULLABLE") for n, t, m in fields] == RUNS_SCHEMA
