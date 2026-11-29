import pandas as pd
import streamlit as st

from utils.charts import category_stack, cumulative_saved, income_vs_spend, savings_rate, spend_forecast
from utils.data import optional_table, table
from utils.fmt import money

trend = table("rpt_monthly_trend")
cat = table("rpt_category_month")
st.title("Trends")

months = st.select_slider("Months", options=[6, 12, 24, 36, 60], value=12)
start = trend["month_start"].max() - pd.DateOffset(months=months - 1)
t = trend[trend["month_start"] >= start]
c = cat[cat["month_start"] >= start]

st.plotly_chart(income_vs_spend(t), use_container_width=True)

fc = optional_table("ml_spend_forecast_monthly")
if not fc.empty:
    st.plotly_chart(spend_forecast(t, fc), use_container_width=True)
    nxt = fc.sort_values("month_start").iloc[min(1, len(fc) - 1)]
    st.caption(f"Next month: about {money(nxt['forecast_spend'])} (likely {money(nxt['lower_spend'])}–"
               f"{money(nxt['upper_spend'])}). BigQuery ML time-series model trained on all complete months; "
               "the range widens further ahead.")
left, right = st.columns(2)
left.plotly_chart(savings_rate(t), use_container_width=True)
right.plotly_chart(cumulative_saved(t), use_container_width=True)
st.plotly_chart(category_stack(c), use_container_width=True)

latest = cat[cat["month_start"] == cat["month_start"].max()]
latest = latest[(latest["spend"] != 0) | (latest["avg_prev_3_months"].fillna(0) != 0)]
st.subheader("This month vs usual")
st.dataframe(latest.sort_values("spend", ascending=False)[["category", "spend", "avg_prev_3_months", "vs_prev_3m_pct",
                                                           "spend_same_month_last_year"]],
             hide_index=True, use_container_width=True,
             column_config={
                 "spend": st.column_config.NumberColumn("This month", format="localized"),
                 "avg_prev_3_months": st.column_config.NumberColumn("Avg last 3 months", format="localized"),
                 "vs_prev_3m_pct": st.column_config.NumberColumn("Difference", format="percent"),
                 "spend_same_month_last_year": st.column_config.NumberColumn("Same month last year", format="localized"),
             })
