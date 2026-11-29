"""Google Sheets extraction: one batchGet for all tabs, unformatted values.

UNFORMATTED_VALUE returns numbers as numbers and SERIAL_NUMBER returns dates as
day counts, so there is no comma or M/D/Y parsing downstream.
"""

from __future__ import annotations

from typing import Protocol

SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
API = "https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values:batchGet"


class HttpSession(Protocol):
    def get(self, url: str, params: dict, timeout: int): ...


def default_session() -> HttpSession:
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=SCOPES)
    return AuthorizedSession(creds)


def batch_get(session: HttpSession, sheet_id: str, ranges: list[str]) -> dict[str, list[list]]:
    """Return {requested range: rows}. Rows are lists of raw cell values."""
    resp = session.get(
        API.format(sheet_id=sheet_id),
        params={
            "ranges": ranges,
            "valueRenderOption": "UNFORMATTED_VALUE",
            "dateTimeRenderOption": "SERIAL_NUMBER",
            "majorDimension": "ROWS",
        },
        timeout=60,
    )
    resp.raise_for_status()
    value_ranges = resp.json().get("valueRanges", [])
    if len(value_ranges) != len(ranges):
        raise RuntimeError(f"asked for {len(ranges)} ranges, got {len(value_ranges)}")
    # The API returns ranges in request order.
    return {r: vr.get("values", []) for r, vr in zip(ranges, value_ranges)}
