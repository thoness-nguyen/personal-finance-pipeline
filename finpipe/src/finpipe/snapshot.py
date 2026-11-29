"""Immutable snapshots in GCS (docs/technical-design.md section 6.3).

gs://<bucket>/raw/<source>/dt=YYYY-MM-DD/run_id=<id>/extract.parquet   cells as extracted (strings)
gs://<bucket>/raw/<source>/dt=YYYY-MM-DD/run_id=<id>/typed.parquet     rows that passed the contract
gs://<bucket>/raw/<source>/dt=YYYY-MM-DD/run_id=<id>/_manifest.json    counts, sha256, schema
"""

from __future__ import annotations

import hashlib
import io
import json
from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq

from finpipe.contracts import Contract, Issue

ARROW_TYPES = {"str": pa.string(), "int": pa.int64(), "float": pa.float64(), "date": pa.date32(),
               "timestamp": pa.timestamp("us", tz="UTC"), "bool": pa.bool_()}


def _to_bytes(table: pa.Table) -> bytes:
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="snappy")
    return buf.getvalue()


def extract_table(values: list[list]) -> pa.Table:
    """Everything the API returned, as strings, plus the sheet row number."""
    if not values:
        return pa.table({"sheet_row": pa.array([], pa.int64())})
    header = [str(h) or f"col_{i}" for i, h in enumerate(values[0])]
    width = max(len(header), *(len(r) for r in values[1:])) if len(values) > 1 else len(header)
    header += [f"col_{i}" for i in range(len(header), width)]
    cols = {"sheet_row": pa.array(range(2, len(values) + 1), pa.int64())}
    for i, name in enumerate(header):
        cols[f"c{i:02d}_{name}"] = pa.array(
            [None if i >= len(r) or r[i] == "" else str(r[i]) for r in values[1:]], pa.string())
    return pa.table(cols)


def typed_table(contract: Contract, rows: list[dict], snapshot_date: date, run_id: str) -> pa.Table:
    fields = [("snapshot_date", pa.date32()), ("run_id", pa.string()), ("sheet_row", pa.int64())]
    fields += [(name, ARROW_TYPES[t]) for name, t in contract.schema()]
    data = {name: [] for name, _ in fields}
    for r in rows:
        data["snapshot_date"].append(snapshot_date)
        data["run_id"].append(run_id)
        for name, _ in fields[2:]:
            data[name].append(r.get(name))
    return pa.table({n: pa.array(data[n], t) for n, t in fields})


def issues_table(source: str, issues: list[Issue], snapshot_date: date, run_id: str) -> pa.Table:
    return pa.table({
        "snapshot_date": pa.array([snapshot_date] * len(issues), pa.date32()),
        "run_id": pa.array([run_id] * len(issues), pa.string()),
        "source": pa.array([source] * len(issues), pa.string()),
        "sheet_row": pa.array([i.sheet_row for i in issues], pa.int64()),
        "txn_id": pa.array([i.txn_id or None for i in issues], pa.string()),
        "severity": pa.array([i.severity for i in issues], pa.string()),
        "rule": pa.array([i.rule for i in issues], pa.string()),
        "message": pa.array([i.message for i in issues], pa.string()),
    })


def prefix(source: str, snapshot_date: date, run_id: str) -> str:
    return f"raw/{source}/dt={snapshot_date.isoformat()}/run_id={run_id}"


def build_files(source: str, values: list[list], typed: pa.Table, stats: dict,
                snapshot_date: date, run_id: str) -> dict[str, bytes]:
    """Return {object name: bytes} for one source's snapshot."""
    base = prefix(source, snapshot_date, run_id)
    extract_bytes = _to_bytes(extract_table(values))
    typed_bytes = _to_bytes(typed)
    manifest = {
        "source": source, "snapshot_date": snapshot_date.isoformat(), "run_id": run_id,
        "extract_sha256": hashlib.sha256(extract_bytes).hexdigest(),
        "typed_sha256": hashlib.sha256(typed_bytes).hexdigest(),
        "schema": [f"{f.name}:{f.type}" for f in typed.schema], **stats,
    }
    return {
        f"{base}/extract.parquet": extract_bytes,
        f"{base}/typed.parquet": typed_bytes,
        f"{base}/_manifest.json": json.dumps(manifest, indent=2).encode(),
    }
