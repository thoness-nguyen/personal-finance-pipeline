import pandas as pd

from utils.charts import budget_heatmap, envelope_bars, income_vs_spend
from utils.fmt import money, pct


def test_money_and_pct():
    assert [money(23_606_400), money(14_000_000), money(546_000), money(None)] == ["23.6M", "14M", "546k", "–"]
    assert pct(0.3947) == "39%" and pct(None) == "–"


def test_envelope_bars_only_budgeted_and_colored_by_status():
    env = pd.DataFrame({"category": ["Food", "Family", "Dating"], "budgeted": [3.5e6, 8e6, 0],
                        "spent_mtd": [2.4e6, 13e6, 1.7e6], "pct_used": [0.69, 1.63, None],
                        "status": ["ok", "over", "no_budget"]})
    fig = envelope_bars(env)
    spent = fig.data[1]
    assert list(spent.y) == ["Food", "Family"] and spent.marker.color[1] == "#e5484d"


def test_heatmap_and_combo():
    bva = pd.DataFrame({"month_start": pd.to_datetime(["2026-05-01", "2026-06-01"]), "category": ["Food", "Food"],
                        "pct_used": [0.5, 1.1], "has_budget": [True, True]})
    assert list(budget_heatmap(bva).data[0].x) == ["2026-05", "2026-06"]
    trend = pd.DataFrame({"month_start": pd.to_datetime(["2026-05-01"]), "fixed_spend": [1], "extra_spend": [2],
                          "income": [5], "spend_3m_avg": [3]})
    assert [t.name for t in income_vs_spend(trend).data] == ["Fixed", "Extra", "Income", "Spend (3-mo avg)"]


def test_sign_in_dependencies_are_installed():
    """st.login imports Authlib's Starlette client, which needs httpx (missing it gave a 500 on /auth/login)."""
    import authlib.integrations.starlette_client  # noqa: F401
