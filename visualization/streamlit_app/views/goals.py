import pandas as pd
import streamlit as st

from utils.data import table
from utils.fmt import money

funds = table("mart_sinking_funds")
st.title("Goals & Funds")

active = funds[funds["is_active"].fillna(False)]
if active.empty:
    st.info("No active funds. Add them in the sheet's Sinking_Funds tab.")
for _, f in active.iterrows():
    with st.container(border=True):
        st.subheader(f["fund"])
        c = st.columns(4)
        c[0].metric("Total", money(f["total_vnd"]))
        c[1].metric("Save per month", money(f["monthly_contribution_vnd"]))
        c[2].metric("Payments left", "–" if pd.isna(f["payments_left"]) else f"{f['payments_left']:.0f}")
        due = f["next_due_date"]
        c[3].metric("Next payment", "not set" if pd.isna(due) else due.strftime("%d %b %Y"),
                    delta=None if pd.isna(f["days_to_next_due"]) else f"in {int(f['days_to_next_due'])} days",
                    delta_color="off")
        if pd.isna(due):
            st.caption("Set NEXT_DUE_DATE in the Sinking_Funds tab to get a reminder 14 days before.")
        if f.get("note"):
            st.caption(f["note"])
