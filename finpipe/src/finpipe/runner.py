"""run-all: extract -> validate -> snapshot -> load, one source at a time.

MASTERLIST runs first because the expense contracts check category pairs against it.
A source that fails is recorded and the others still run; the exit code is non-zero.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from finpipe import contracts, snapshot
from finpipe.config import Settings, Source

ICT = timezone(timedelta(hours=7))
MAX_REJECT_RATIO = 0.2


def log(event: str, **kw) -> None:
    """One JSON line per event; Cloud Logging parses these as structured logs."""
    print(json.dumps({"severity": kw.pop("severity", "INFO"), "message": event, **kw}, default=str), flush=True)


@dataclass
class SourceOutcome:
    source: str
    status: str = "ok"
    rows_extracted: int = 0
    rows_loaded: int = 0
    rows_rejected: int = 0
    warnings: int = 0
    error: str = ""
    issues: list = field(default_factory=list)


def new_run_id(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")


def run(settings: Settings, fetch, cloud, *, only: list[str] | None = None,
        now: datetime | None = None, dbt=None, dbt_ml=None, telegram=None) -> list[SourceOutcome]:
    """fetch(sheet_id, ranges) -> {range: rows}; cloud: finpipe.load.Cloud or a fake.
    dbt: optional callable() -> (ok, output_tail), run after all sources loaded.
    telegram: optional object with send(text); digest/alerts after dbt, failures always."""
    started = now or datetime.now(timezone.utc)
    run_id = new_run_id(started)
    snap_date = started.astimezone(ICT).date()
    sources = [s for s in settings.sources if not only or s.id in only]
    if only and "masterlist" not in only:
        sources = [s for s in settings.sources if s.id == "masterlist"] + sources  # needed for context
    log("run_started", run_id=run_id, snapshot_date=snap_date, sources=[s.id for s in sources])

    data = fetch(settings.sheet_id, [s.a1 for s in sources])
    context: dict = {}
    outcomes: list[SourceOutcome] = []
    all_issues = []

    for src in sources:
        out = SourceOutcome(src.id)
        try:
            values = data[src.a1]
            out.rows_extracted = max(len(values) - 1, 0)
            contract = contracts.CONTRACTS[src.contract]
            res = contracts.apply(contract, values, context)
            out.rows_rejected = res.rejected
            out.warnings = sum(1 for i in res.issues if i.severity == "warn")
            out.issues = res.issues
            all_issues += [(src.id, i) for i in res.issues]
            checked = len(res.rows) + res.rejected
            if checked and res.rejected / checked > MAX_REJECT_RATIO:
                raise RuntimeError(f"{res.rejected} of {checked} rows rejected (limit {MAX_REJECT_RATIO:.0%})")
            if src.id == "masterlist":
                context["category_pairs"] = {(r["category"], r["subcategories"]) for r in res.rows}

            typed = snapshot.typed_table(contract, res.rows, snap_date, run_id)
            stats = {"rows_extracted": out.rows_extracted, "rows_typed": len(res.rows),
                     "rows_rejected": res.rejected, "warnings": out.warnings, "skipped_blank": res.skipped_blank}
            files = snapshot.build_files(src.id, values, typed, stats, snap_date, run_id)
            uris = {name: cloud.upload(name, blob) for name, blob in files.items()}
            typed_uri = next(u for n, u in uris.items() if n.endswith("typed.parquet"))
            out.rows_loaded = cloud.load_partition(typed_uri, "raw", src.id, snap_date)
            log("source_done", run_id=run_id, **{k: v for k, v in vars(out).items() if k != "issues"})
        except Exception as exc:  # isolate failures per source
            out.status, out.error = "failed", f"{type(exc).__name__}: {exc}"
            log("source_failed", severity="ERROR", run_id=run_id, source=src.id, error=out.error)
        outcomes.append(out)

    _write_issues(cloud, all_issues, snap_date, run_id)

    if dbt is not None:
        dbt_out = SourceOutcome("dbt")
        if any(o.status != "ok" for o in outcomes):
            dbt_out.status, dbt_out.error = "skipped", "a source failed; models keep yesterday's data"
            log("dbt_skipped", severity="WARNING", run_id=run_id)
        else:
            log("dbt_started", run_id=run_id)
            ok, tail = dbt()
            if not ok:
                dbt_out.status, dbt_out.error = "failed", tail[-2000:]
            log("dbt_done" if ok else "dbt_failed", severity="INFO" if ok else "ERROR", run_id=run_id, output=tail)
        outcomes.append(dbt_out)

        # Forecasts and anomaly models (BigQuery ML). Separate, so a failure here leaves the
        # core marts and the digest intact; it is still reported and fails the run.
        if dbt_ml is not None and dbt_out.status == "ok":
            ml_out = SourceOutcome("dbt_ml")
            ok, tail = dbt_ml()
            if not ok:
                ml_out.status, ml_out.error = "failed", tail[-2000:]
            log("dbt_ml_done" if ok else "dbt_ml_failed", severity="INFO" if ok else "ERROR", run_id=run_id,
                output=tail)
            outcomes.append(ml_out)

    if telegram is not None:
        outcomes.append(_notify(telegram, cloud, outcomes, run_id, snap_date, dbt_ran=dbt is not None))
    finished = datetime.now(timezone.utc)
    git_sha = os.environ.get("GIT_SHA", "")
    run_rows = [{
        "run_id": run_id, "started_at": started.isoformat(), "finished_at": finished.isoformat(),
        "snapshot_date": snap_date.isoformat(), "status": o.status, "source": o.source,
        "rows_extracted": o.rows_extracted, "rows_loaded": o.rows_loaded, "rows_rejected": o.rows_rejected,
        "warnings": o.warnings, "error": o.error or None, "git_sha": git_sha or None,
    } for o in outcomes]
    try:
        cloud.append_runs(run_rows)
    except Exception as exc:  # data is already loaded; report and fail the run
        log("run_log_failed", severity="ERROR", run_id=run_id, error=f"{type(exc).__name__}: {exc}")
        outcomes.append(SourceOutcome("ops.pipeline_runs", status="failed", error=str(exc)))
    log("run_finished", run_id=run_id, failed=[o.source for o in outcomes if o.status != "ok"])
    return outcomes


def _write_issues(cloud, all_issues, snap_date: date, run_id: str) -> None:
    by_source: dict[str, list] = {}
    for sid, issue in all_issues:
        by_source.setdefault(sid, []).append(issue)
    # One table for all sources; the partition is replaced each run, so it always
    # reflects the latest snapshot of the day (an empty table clears old issues).
    tables = [snapshot.issues_table(sid, issues, snap_date, run_id) for sid, issues in by_source.items()]
    import pyarrow as pa

    table = pa.concat_tables(tables) if tables else snapshot.issues_table("", [], snap_date, run_id)
    name = f"raw/_validation_issues/dt={snap_date.isoformat()}/run_id={run_id}/issues.parquet"
    uri = cloud.upload(name, snapshot._to_bytes(table))
    cloud.load_partition(uri, "raw", "validation_issues", snap_date)


def _notify(telegram, cloud, outcomes, run_id: str, snap_date: date, dbt_ran: bool) -> SourceOutcome:
    from finpipe import alerts

    out = SourceOutcome("alerts")
    failed = [(o.source, o.error) for o in outcomes if o.status != "ok"]
    try:
        if failed:
            telegram.send(alerts.failure_text(failed, run_id))
        core_ok = dbt_ran and all(o.status == "ok" for o in outcomes if o.source != "dbt_ml")
        if core_ok:
            facts, sent = alerts.gather(cloud.query, snap_date)
            telegram.send(alerts.digest(facts))
            new = alerts.select_new(alerts.alerts(facts), sent)
            for a in new:
                telegram.send(a.text)
            if new:
                now = datetime.now(timezone.utc).isoformat()
                cloud.append_alert_log([{"sent_at": now, "dedup_key": a.key, "kind": a.kind,
                                         "run_id": run_id, "text": a.text} for a in new])
            out.rows_loaded = len(new)
        log("alerts_sent", run_id=run_id, failures_reported=len(failed), alerts=out.rows_loaded)
    except Exception as exc:
        out.status, out.error = "failed", f"{type(exc).__name__}: {exc}"
        log("alerts_failed", severity="ERROR", run_id=run_id, error=out.error)
    return out


def exit_code(outcomes: list[SourceOutcome]) -> int:
    return 0 if all(o.status == "ok" for o in outcomes) else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit("use: python -m finpipe")
