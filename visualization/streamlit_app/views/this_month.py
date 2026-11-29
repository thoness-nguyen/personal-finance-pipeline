import streamlit as st

from utils.charts import envelope_bars
from utils.data import optional_table, table
from utils.fmt import STATUS_LABEL, money, pct

kpi = table("rpt_kpi_month")
env = table("mart_envelope_status_mtd")

if kpi.empty:
    st.info("No data for this month yet.")
    st.stop()
k = kpi.iloc[0]
st.title(f"{k['month_label']}")
st.caption(f"Day {int(k['days_elapsed'])} of {int(k['days_in_month'])}")

c = st.columns(5)
c[0].metric("Spent", money(k["spend"]),
            help="Expenses + card purchases − refunds, this month so far")
c[1].metric("Envelope budget", money(k["spend_budget"]),
            delta=f"{pct(k['budget_used_pct'])} used", delta_color="off",
            help="Spending in categories that have an envelope, against those envelopes")
c[2].metric("Projected month-end", money(k["projected_spend"]),
            delta=f"{pct(k['projected_vs_prev_3m'])} vs last 3 months",
            delta_color="inverse",
            help="Day-to-day categories projected at today's pace; rent, family and fees as the larger of spent and budgeted")
c[3].metric("Saved", pct(k["savings_rate"]), delta=money(k["income"] - k["spend"]) + " so far", delta_color="off")
c[4].metric("Extra (unplanned)", pct(k["extra_share"]), delta="target under 15%", delta_color="off")

me = optional_table("mart_month_end_forecast")
if not me.empty and me.iloc[0]["projected_spend_model"]:
    m = me.iloc[0]
    st.info(f"🔮 Model projection for month-end: **{money(m['projected_spend_model'])}** "
            f"(likely {money(m['projected_low'])}–{money(m['projected_high'])}). "
            f"It forecasts the remaining days from your daily pattern, weekdays and holidays; "
            f"the simple pace projection above says {money(m['projected_spend_linear'])}.")

used = float(k["budget_used_pct"] or 0)
st.progress(min(used, 1.0), text=f"Envelope budget used: {pct(used)} · "
            f"{int(k['envelopes_over'])} over, {int(k['envelopes_at_risk'])} at risk")

st.plotly_chart(envelope_bars(env), use_container_width=True)

view = env.sort_values("pct_used", ascending=False, na_position="last").assign(
    status=lambda d: d["status"].map(STATUS_LABEL))
st.dataframe(
    view[["category", "status", "budgeted", "spent_mtd", "pct_used", "projected_eom", "safe_to_spend_per_day"]],
    hide_index=True, use_container_width=True,
    column_config={
        "category": "Envelope", "status": "Status",
        "budgeted": st.column_config.NumberColumn("Budget", format="localized"),
        "spent_mtd": st.column_config.NumberColumn("Spent", format="localized"),
        "pct_used": st.column_config.ProgressColumn("Used", format="percent", min_value=0, max_value=1.5),
        "projected_eom": st.column_config.NumberColumn("Projected", format="localized"),
        "safe_to_spend_per_day": st.column_config.NumberColumn("Safe / day", format="localized"),
    })
