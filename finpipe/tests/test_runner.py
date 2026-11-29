import io
from datetime import datetime, timezone

import pyarrow.parquet as pq

from finpipe.config import Settings, Source
from finpipe.runner import exit_code, run

H = ["DATE", "ACCOUNT", "TRANSACTION_TYPE", "SPENDING_TYPE", "CATEGORY", "SUB_CATEGORY", "AMOUNT",
     "TYPE_PAYMENT", "NOTE", "REGRETTED", "TXN_ID", "TO_ACCOUNT", "COUNTERPARTY", "ENTRY_SOURCE", "UPDATED_AT"]
GOOD = [46143, "expense (ACB)", "expense", "fixed", "Food & Drinks", "Daily meals", 61000, "bank_transfer",
        "", False, "T1"]


class FakeCloud:
    def __init__(self):
        self.files, self.loads, self.runs = {}, [], []

    def upload(self, name, data):
        self.files[name] = data
        return f"gs://bucket/{name}"

    def load_partition(self, uri, dataset, table, snapshot_date):
        self.loads.append((dataset, table, snapshot_date))
        data = self.files[uri.removeprefix("gs://bucket/")]
        return pq.read_table(io.BytesIO(data)).num_rows

    def append_runs(self, rows):
        self.runs += rows


SETTINGS = Settings("sheet", "proj", "bucket", "asia-southeast1", (
    Source("masterlist", "MASTERLIST", "A:B", "masterlist"),
    Source("daily_expense", "Daily_Expense_Ver1.2", "A:O", "expense"),
    Source("settings", "Settings", "A:C", "settings"),
))
NOW = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)  # 22:00 ICT


def fetch_with(expense_rows, settings_rows=None):
    def fetch(sheet_id, ranges):
        return {
            "'MASTERLIST'!A:B": [["Category", "Subcategories"], ["Food & Drinks", "Daily meals"]],
            "'Daily_Expense_Ver1.2'!A:O": [H, *expense_rows],
            "'Settings'!A:C": settings_rows if settings_rows is not None else [["KEY", "VALUE", "NOTE"], ["a", 1, ""]],
        }
    return fetch


def test_happy_path_writes_snapshots_partitions_and_run_log():
    cloud = FakeCloud()
    out = run(SETTINGS, fetch_with([GOOD, [""] * 4 + ["Food & Drinks"]]), cloud, now=NOW)
    assert exit_code(out) == 0
    names = sorted(cloud.files)
    assert "raw/daily_expense/dt=2026-11-29/run_id=20261129T150000Z/typed.parquet" in names
    assert "raw/daily_expense/dt=2026-11-29/run_id=20261129T150000Z/_manifest.json" in names
    assert ("raw", "daily_expense", NOW.date()) in cloud.loads
    assert ("raw", "validation_issues", NOW.date()) in cloud.loads
    exp = next(o for o in out if o.source == "daily_expense")
    assert (exp.rows_extracted, exp.rows_loaded, exp.rows_rejected) == (2, 1, 0)
    assert {r["source"] for r in cloud.runs} == {"masterlist", "daily_expense", "settings"}
    typed = pq.read_table(io.BytesIO(cloud.files[
        "raw/daily_expense/dt=2026-11-29/run_id=20261129T150000Z/typed.parquet"]))
    assert typed.column("amount").to_pylist() == [61000]
    assert str(typed.schema.field("date").type) == "date32[day]"


def test_one_failing_source_does_not_stop_the_others():
    cloud = FakeCloud()
    out = run(SETTINGS, fetch_with([GOOD], settings_rows=[["WRONG"]]), cloud, now=NOW)
    status = {o.source: o.status for o in out}
    assert status == {"masterlist": "ok", "daily_expense": "ok", "settings": "failed"}
    assert exit_code(out) == 1


def test_too_many_rejects_fails_the_source():
    bad = [GOOD[:6] + [0] + GOOD[7:10] + [f"T{i}"] for i in range(5)]
    out = run(SETTINGS, fetch_with([GOOD] + bad), FakeCloud(), now=NOW)
    exp = next(o for o in out if o.source == "daily_expense")
    assert exp.status == "failed" and "rejected" in exp.error


def test_run_log_failure_is_reported_not_raised():
    class BrokenLog(FakeCloud):
        def append_runs(self, rows):
            raise RuntimeError("schema mismatch")

    out = run(SETTINGS, fetch_with([GOOD]), BrokenLog(), now=NOW)
    assert exit_code(out) == 1
    assert out[-1].source == "ops.pipeline_runs" and "schema mismatch" in out[-1].error
    assert all(o.status == "ok" for o in out[:-1])


def test_dbt_runs_after_successful_loads():
    calls = []
    out = run(SETTINGS, fetch_with([GOOD]), FakeCloud(), now=NOW, dbt=lambda: calls.append(1) or (True, "ok"))
    assert calls == [1] and out[-1].source == "dbt" and out[-1].status == "ok" and exit_code(out) == 0


def test_dbt_failure_fails_the_run():
    out = run(SETTINGS, fetch_with([GOOD]), FakeCloud(), now=NOW, dbt=lambda: (False, "1 of 25 tests failed"))
    assert out[-1].status == "failed" and "tests failed" in out[-1].error and exit_code(out) == 1


def test_dbt_is_skipped_when_a_source_failed():
    calls = []
    out = run(SETTINGS, fetch_with([GOOD], settings_rows=[["WRONG"]]), FakeCloud(), now=NOW,
              dbt=lambda: calls.append(1) or (True, ""))
    assert calls == [] and out[-1].status == "skipped" and exit_code(out) == 1


class FakeTelegram:
    def __init__(self):
        self.sent = []

    def send(self, text):
        self.sent.append(text)


class AlertCloud(FakeCloud):
    def __init__(self, sent_keys=()):
        super().__init__()
        self.logged, self.sent_keys = [], set(sent_keys)

    def query(self, sql):
        if "mart_envelope_status_mtd" in sql:
            return [{"category": "Family", "budgeted": 8_000_000, "spent_mtd": 13_000_000, "pct_used": 1.6,
                     "projected_eom": 13_000_000, "safe_to_spend_per_day": 0, "status": "over"}]
        if "validation_issues" in sql:
            return [{"severity": "warn", "n": 3}]
        if "ops.alert_log" in sql:
            return [{"dedup_key": k} for k in self.sent_keys]
        if "count(*) as n" in sql:
            return [{"n": 1}]
        return []

    def append_alert_log(self, rows):
        self.logged += rows


def test_digest_and_new_alerts_are_sent_once():
    tg, cloud = FakeTelegram(), AlertCloud()
    out = run(SETTINGS, fetch_with([GOOD]), cloud, now=NOW, dbt=lambda: (True, ""), telegram=tg)
    assert tg.sent[0].startswith("📊") and "Family is over budget" in tg.sent[1]
    assert [r["dedup_key"] for r in cloud.logged] == ["envelope_over:2026-11:Family"]
    assert out[-1].source == "alerts" and exit_code(out) == 0

    tg2 = FakeTelegram()
    run(SETTINGS, fetch_with([GOOD]), AlertCloud({"envelope_over:2026-11:Family"}), now=NOW,
        dbt=lambda: (True, ""), telegram=tg2)
    assert len(tg2.sent) == 1  # digest only


def test_failures_are_reported_and_no_digest_sent():
    tg = FakeTelegram()
    out = run(SETTINGS, fetch_with([GOOD]), AlertCloud(), now=NOW, dbt=lambda: (False, "dbt test failed"), telegram=tg)
    assert len(tg.sent) == 1 and tg.sent[0].startswith("❌") and "dbt: dbt test failed" in tg.sent[0]
    assert exit_code(out) == 1


def test_ml_failure_keeps_digest_but_fails_run():
    tg = FakeTelegram()
    out = run(SETTINGS, fetch_with([GOOD]), AlertCloud(), now=NOW, dbt=lambda: (True, ""),
              dbt_ml=lambda: (False, "ML.FORECAST error"), telegram=tg)
    assert {o.source: o.status for o in out}["dbt_ml"] == "failed"
    assert tg.sent[0].startswith("❌") and "dbt_ml: ML.FORECAST error" in tg.sent[0]
    assert any(t.startswith("📊") for t in tg.sent)  # digest still sent
    assert exit_code(out) == 1
