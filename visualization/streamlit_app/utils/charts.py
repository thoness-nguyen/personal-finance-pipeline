"""Plotly figure builders. Pure functions of DataFrames, so they are unit-tested."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from utils.fmt import STATUS_COLOR, money

LAYOUT = dict(margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.15), height=380,
              hovermode="x unified")


def envelope_bars(env: pd.DataFrame) -> go.Figure:
    """Spent vs budget per envelope, colored by status."""
    d = env[env["budgeted"] > 0].sort_values("pct_used")
    fig = go.Figure()
    fig.add_bar(y=d["category"], x=d["budgeted"], orientation="h", name="Budget",
                marker_color="rgba(139,141,152,0.35)", hovertemplate="%{x:,.0f} ₫<extra>Budget</extra>")
    fig.add_bar(y=d["category"], x=d["spent_mtd"], orientation="h", name="Spent",
                marker_color=[STATUS_COLOR.get(s, "#8b8d98") for s in d["status"]],
                text=[f"{money(s)} / {money(b)}" for s, b in zip(d["spent_mtd"], d["budgeted"])],
                textposition="outside", hovertemplate="%{x:,.0f} ₫<extra>Spent</extra>")
    top = float(max(d["budgeted"].max(), d["spent_mtd"].max())) if len(d) else 1.0
    fig.update_layout(barmode="overlay", title="Envelopes this month", xaxis=dict(range=[0, top * 1.25], tickformat="~s"),
                      **{**LAYOUT, "hovermode": "y unified"})
    return fig


def income_vs_spend(trend: pd.DataFrame) -> go.Figure:
    t = trend.sort_values("month_start")
    fig = go.Figure()
    fig.add_bar(x=t["month_start"], y=t["fixed_spend"], name="Fixed", marker_color="#3e63dd")
    fig.add_bar(x=t["month_start"], y=t["extra_spend"], name="Extra", marker_color="#f5a524")
    fig.add_scatter(x=t["month_start"], y=t["income"], name="Income", mode="lines+markers", line_color="#30a46c")
    fig.add_scatter(x=t["month_start"], y=t["spend_3m_avg"], name="Spend (3-mo avg)", mode="lines",
                    line=dict(color="#e5484d", dash="dash"))
    fig.update_layout(barmode="stack", title="Income vs spending", yaxis_tickformat="~s", xaxis_tickformat="%b %Y",
                      **LAYOUT)
    return fig


def spend_forecast(trend: pd.DataFrame, fc: pd.DataFrame) -> go.Figure:
    """Actual monthly spending, then the model's forecast with its 80% range."""
    t = trend.sort_values("month_start")
    f = fc.sort_values("month_start")
    fig = go.Figure()
    fig.add_scatter(x=f["month_start"], y=f["upper_spend"], mode="lines", line=dict(width=0), showlegend=False,
                    hoverinfo="skip")
    fig.add_scatter(x=f["month_start"], y=f["lower_spend"], mode="lines", line=dict(width=0), fill="tonexty",
                    fillcolor="rgba(62,99,221,0.2)", name="Likely range (80%)", hovertemplate="%{y:,.0f} ₫")
    fig.add_scatter(x=t["month_start"], y=t["spend"], mode="lines+markers", name="Actual", line_color="#e5484d",
                    hovertemplate="%{y:,.0f} ₫")
    fig.add_scatter(x=f["month_start"], y=f["forecast_spend"], mode="lines+markers", name="Forecast",
                    line=dict(color="#3e63dd", dash="dash"), hovertemplate="%{y:,.0f} ₫")
    fig.update_layout(title="Spending forecast", yaxis_tickformat="~s", xaxis_tickformat="%b %Y", **LAYOUT)
    return fig


def cumulative_saved(trend: pd.DataFrame) -> go.Figure:
    t = trend.sort_values("month_start")
    fig = go.Figure(go.Scatter(x=t["month_start"], y=t["cumulative_net_saved"], fill="tozeroy",
                               line_color="#30a46c", name="Saved"))
    fig.update_layout(title="Cumulative saved (income − spending)", yaxis_tickformat="~s", **LAYOUT)
    return fig


def savings_rate(trend: pd.DataFrame, target: float = 0.2) -> go.Figure:
    t = trend.sort_values("month_start")
    colors = ["#30a46c" if (r or 0) >= target else "#e5484d" for r in t["savings_rate"].fillna(0)]
    fig = go.Figure(go.Bar(x=t["month_start"], y=t["savings_rate"], marker_color=colors, name="Savings rate"))
    fig.add_hline(y=target, line_dash="dot", annotation_text=f"target {target:.0%}")
    fig.update_layout(title="Savings rate", yaxis_tickformat=".0%", **LAYOUT)
    return fig


def category_stack(cat: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for name, g in cat.sort_values("month_start").groupby("category"):
        fig.add_bar(x=g["month_start"], y=g["spend"], name=name)
    fig.update_layout(barmode="stack", title="Spending by category", yaxis_tickformat="~s", **LAYOUT)
    return fig


def budget_heatmap(bva: pd.DataFrame) -> go.Figure:
    d = bva[bva["has_budget"]].copy()
    d["month"] = d["month_start"].dt.strftime("%Y-%m")
    pivot = d.pivot_table(index="category", columns="month", values="pct_used", aggfunc="max")
    fig = go.Figure(go.Heatmap(
        z=pivot.values, x=pivot.columns, y=pivot.index, zmin=0, zmax=1.2,
        colorscale=[[0, "#30a46c"], [0.66, "#f5a524"], [0.84, "#e5484d"], [1, "#7a1c1f"]],
        text=[[("" if pd.isna(v) else f"{v:.0%}") for v in row] for row in pivot.values],
        texttemplate="%{text}", hovertemplate="%{y} %{x}: %{text}<extra></extra>", colorbar=dict(tickformat=".0%")))
    fig.update_layout(title="Share of envelope used", **{**LAYOUT, "hovermode": "closest"})
    return fig


def card_balance(credit: pd.DataFrame) -> go.Figure:
    c = credit.sort_values("month_start")
    fig = go.Figure()
    fig.add_bar(x=c["month_start"], y=c["purchased"], name="Bought on card", marker_color="#3e63dd")
    fig.add_bar(x=c["month_start"], y=c["paid"], name="Paid", marker_color="#30a46c")
    fig.update_layout(barmode="group", title="Credit card: bought vs paid", yaxis_tickformat="~s", **LAYOUT)
    return fig
