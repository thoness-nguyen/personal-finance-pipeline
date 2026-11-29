"""CLI entry point: python -m finpipe <command>."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

from finpipe import contracts, extract, runner
from finpipe.config import load_settings


def run_dbt(project_dir: str, *selection: str) -> tuple[bool, str]:
    """`dbt build` (models + tests). target/ and logs/ go to /tmp: the image is read-only for the app user."""
    env = {**os.environ, "DBT_TARGET_PATH": "/tmp/dbt/target", "DBT_LOG_PATH": "/tmp/dbt/logs"}
    proc = subprocess.run(
        ["dbt", "build", "--project-dir", project_dir, "--profiles-dir", project_dir, "--target", "prod", *selection],
        capture_output=True, text=True, env=env, timeout=900,
    )
    lines = (proc.stdout + proc.stderr).strip().splitlines()
    return proc.returncode == 0, "\n".join(lines[-25:])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="finpipe")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="extract -> validate -> snapshot -> load to BigQuery")
    r.add_argument("--source", action="append", help="limit to these source ids (repeatable)")
    c = sub.add_parser("check", help="extract and validate only; print issues, write nothing")
    c.add_argument("--source", action="append")
    args = p.parse_args(argv)

    if args.cmd == "check":
        settings = load_settings(require_cloud=False)
        sources = [s for s in settings.sources if not args.source or s.id in args.source or s.id == "masterlist"]
        data = extract.batch_get(extract.default_session(), settings.sheet_id, [s.a1 for s in sources])
        context: dict = {}
        for s in sources:
            res = contracts.apply(contracts.CONTRACTS[s.contract], data[s.a1], context)
            if s.id == "masterlist":
                context["category_pairs"] = {(x["category"], x["subcategories"]) for x in res.rows}
            print(json.dumps({"source": s.id, "rows": len(res.rows), "rejected": res.rejected,
                              "warnings": sum(i.severity == "warn" for i in res.issues),
                              "skipped_blank": res.skipped_blank}))
            for i in res.issues:
                print(f"  {i.severity:5} row {i.sheet_row:>5} {i.rule}: {i.message}")
        return 0

    from finpipe.load import Cloud

    settings = load_settings()
    cloud = Cloud(settings.project, settings.bucket, settings.bq_location)
    session = extract.default_session()
    dbt_dir = os.environ.get("FINPIPE_DBT_DIR")
    telegram = None
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("TELEGRAM_CHAT_ID", "")
    if token not in ("", "unset") and chat not in ("", "unset"):  # "unset" = placeholder secret
        from finpipe.alerts import Telegram

        telegram = Telegram(os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"])
    outcomes = runner.run(settings, lambda sid, ranges: extract.batch_get(session, sid, ranges), cloud,
                          only=args.source,
                          dbt=(lambda: run_dbt(dbt_dir, "--exclude", "tag:bqml")) if dbt_dir and not args.source else None,
                          dbt_ml=(lambda: run_dbt(dbt_dir, "--select", "tag:bqml")) if dbt_dir and not args.source else None,
                          telegram=telegram)
    return runner.exit_code(outcomes)


if __name__ == "__main__":
    sys.exit(main())
