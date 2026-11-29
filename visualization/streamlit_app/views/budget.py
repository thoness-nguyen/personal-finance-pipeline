import pandas as pd
import streamlit as st

from utils.charts import budget_heatmap
from utils.data import table

bva = table("rpt_budget_vs_actual")
st.title("Budget vs Actual")

if not bva["has_budget"].any():
    st.info("No envelopes yet. Add rows to the Plan_Items tab.")
else:
    st.plotly_chart(budget_heatmap(bva), use_container_width=True)

cur = bva[bva["is_current_month"] & bva["has_budget"]].sort_values("pct_used", ascending=False)
st.subheader("This month")
st.dataframe(cur[["category", "budgeted", "actual", "remaining", "pct_used", "is_carried_forward"]],
             hide_index=True, use_container_width=True,
             column_config={
                 "category": "Envelope",
                 "budgeted": st.column_config.NumberColumn("Budget", format="localized"),
                 "actual": st.column_config.NumberColumn("Actual", format="localized"),
                 "remaining": st.column_config.NumberColumn("Remaining", format="localized"),
                 "pct_used": st.column_config.ProgressColumn("Used", format="percent", min_value=0, max_value=1.5),
                 "is_carried_forward": st.column_config.CheckboxColumn(
                     "From earlier plan", help="No Plan_Items rows for this month; the latest plan is used"),
             })

none = bva[~bva["has_budget"] & (bva["actual"] != 0)]
if not none.empty:
    st.subheader("Spending without an envelope")
    last6 = none[none["month_start"] >= none["month_start"].max() - pd.DateOffset(months=5)]
    pivot = last6.pivot_table(index="category", columns=last6["month_start"].dt.strftime("%Y-%m"),
                              values="actual", aggfunc="sum", fill_value=0)
    st.dataframe(pivot.style.format("{:,.0f}"), use_container_width=True)
