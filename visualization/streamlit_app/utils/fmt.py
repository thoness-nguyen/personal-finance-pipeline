"""Number formatting for VND."""

from __future__ import annotations

import math


def money(v) -> str:
    """23_606_400 -> '23.6M', 546_000 -> '546k', None -> '–'."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    n = float(v)
    if abs(n) >= 1_000_000:
        return f"{n / 1_000_000:.1f}M".replace(".0M", "M")
    if abs(n) >= 1_000:
        return f"{n / 1_000:.0f}k"
    return f"{n:.0f}"


def pct(v, digits: int = 0) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    return f"{float(v) * 100:.{digits}f}%"


STATUS_LABEL = {"over": "🔴 over", "warn": "🟠 80%+", "projected_over": "🟡 heading over",
                "ok": "🟢 ok", "no_budget": "⚪ no budget"}
STATUS_COLOR = {"over": "#e5484d", "warn": "#f5a524", "projected_over": "#e2c044", "ok": "#30a46c",
                "no_budget": "#8b8d98"}
