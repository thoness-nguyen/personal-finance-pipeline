"""CLI entry point: python -m finpipe <command>."""

from __future__ import annotations

import argparse
import json
import sys

from finpipe import contracts, extract, runner
from finpipe.config import load_settings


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
    outcomes = runner.run(settings, lambda sid, ranges: extract.batch_get(session, sid, ranges), cloud,
                          only=args.source)
    return runner.exit_code(outcomes)


if __name__ == "__main__":
    sys.exit(main())
