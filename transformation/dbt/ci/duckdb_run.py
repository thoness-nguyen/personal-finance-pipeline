"""Run the compiled dbt models and tests on DuckDB, for CI without BigQuery access.

The BigQuery SQL from `dbt compile` is transpiled to DuckDB with sqlglot and run in
dependency order on a synthetic fixture (fixture_raw.json, no real data).

usage (from transformation/dbt):
  GCP_PROJECT=ci dbt compile --profiles-dir . --no-populate-cache
  python ci/duckdb_run.py ci/fixture_raw.json --today 2026-05-20
Exit code 1 if any model errors or any error-severity test returns rows.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import duckdb
import sqlglot

PROJECT = Path(__file__).resolve().parents[1]
DATE_COLS = {"snapshot_date", "date", "next_due_date"}


def to_duckdb(sql: str, today: str | None) -> str:
    sql = re.sub(r"`[^`]+`\.`(\w+)`\.`(\w+)`", r"\1.\2", sql)  # `project`.`ds`.`t` -> ds.t
    out = sqlglot.transpile(sql, read="bigquery", write="duckdb")[0]
    if today:  # freeze "today" so month-to-date results are reproducible
        out = re.sub(r"CURRENT_DATE\b(\s*\([^)]*\))?", f"DATE '{today}'", out, flags=re.I)
    return out


def load_raw(con, fixture: dict) -> None:
    for table, rows in fixture.items():
        cols = sorted({c for r in rows for c in r})
        types = {c: "DATE" if c in DATE_COLS else None for c in cols}
        con.execute(f"create table raw.{table} as select * from (values {', '.join(['(' + ', '.join(['?'] * len(cols)) + ')'] * len(rows))}) t({', '.join(cols)})",
                    [r.get(c) for r in rows for c in cols])
        for c, t in types.items():
            if t:
                con.execute(f"alter table raw.{table} alter {c} type {t}")


def ordered_nodes(manifest: dict) -> list[dict]:
    nodes = {k: v for k, v in manifest["nodes"].items() if v["resource_type"] in ("model", "test")}
    order, seen = [], set()

    def visit(k):
        if k in seen or k not in nodes:
            return
        seen.add(k)
        for dep in nodes[k]["depends_on"]["nodes"]:
            visit(dep)
        order.append(nodes[k])

    for k in sorted(nodes):
        visit(k)
    return order


def compiled_sql(node: dict) -> str:
    base = PROJECT / "target" / "compiled" / node["package_name"]
    for cand in (base / node["original_file_path"] / node["path"], base / node["original_file_path"]):
        if cand.is_file():
            return cand.read_text()
    raise FileNotFoundError(f"compiled SQL for {node['name']} not found; run dbt compile first")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fixture")
    ap.add_argument("--today")
    ap.add_argument("--check", action="append", default=[], help="SQL that must return a single TRUE")
    args = ap.parse_args(argv)

    con = duckdb.connect()
    for schema in ("raw", "staging", "core", "marts"):
        con.execute(f"create schema {schema}")
    load_raw(con, json.loads(Path(args.fixture).read_text()))

    manifest = json.loads((PROJECT / "target" / "manifest.json").read_text())
    failures, models, tests = 0, 0, 0
    skipped: set[str] = set()
    for node in ordered_nodes(manifest):
        # BigQuery ML models (tag bqml) cannot run on DuckDB; skip them and anything built on them.
        if "bqml" in node.get("tags", []) or any(d in skipped for d in node["depends_on"]["nodes"]):
            skipped.add(node["unique_id"])
            continue
        sql = to_duckdb(compiled_sql(node), args.today)
        if node["resource_type"] == "model":
            try:
                con.execute(f"create table {node['schema']}.{node['name']} as {sql}")
                models += 1
            except Exception as exc:
                print(f"MODEL ERROR {node['name']}: {exc}")
                failures += 1
            continue
        tests += 1
        try:
            n = con.execute(f"select count(*) from ({sql})").fetchone()[0]
        except Exception as exc:
            print(f"TEST ERROR {node['name']}: {exc}")
            failures += 1
            continue
        if n:
            severe = node["config"].get("severity", "error").lower() == "error"
            print(f"TEST {'FAIL' if severe else 'WARN'} {node['name']}: {n} rows")
            failures += severe

    for check in args.check:
        try:
            ok = con.execute(check).fetchone()[0]
        except Exception as exc:
            print(f"CHECK ERROR {check}: {exc}")
            failures += 1
            continue
        print(f"CHECK {'ok  ' if ok else 'FAIL'} {check}")
        failures += not ok
    print(f"models: {models}, tests: {tests}, skipped (BigQuery ML): {len(skipped)}, failures: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
