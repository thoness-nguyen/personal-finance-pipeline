"""Runtime configuration from environment variables and sources.json."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_SOURCES = Path(__file__).resolve().parents[2] / "sources.json"


@dataclass(frozen=True)
class Source:
    id: str
    tab: str
    range: str
    contract: str

    @property
    def a1(self) -> str:
        return f"'{self.tab}'!{self.range}"


@dataclass(frozen=True)
class Settings:
    sheet_id: str
    project: str
    bucket: str
    bq_location: str
    sources: tuple[Source, ...]


def _expand(value: str) -> str:
    def repl(m: re.Match) -> str:
        name = m.group(1)
        if not os.environ.get(name):
            raise ValueError(f"environment variable {name} is required")
        return os.environ[name]

    return re.sub(r"\$\{(\w+)\}", repl, value)


def load_settings(path: Path | None = None, require_cloud: bool = True) -> Settings:
    doc = json.loads(Path(path or os.environ.get("FINPIPE_SOURCES", DEFAULT_SOURCES)).read_text())
    env = os.environ.get
    if require_cloud:
        for name in ("GCP_PROJECT", "GCS_BUCKET"):
            if not env(name):
                raise ValueError(f"environment variable {name} is required")
    return Settings(
        sheet_id=_expand(doc["sheet_id"]),
        project=env("GCP_PROJECT", ""),
        bucket=env("GCS_BUCKET", ""),
        bq_location=env("BQ_LOCATION", "asia-southeast1"),
        sources=tuple(Source(**{k: s[k] for k in ("id", "tab", "range", "contract")}) for s in doc["sources"]),
    )
