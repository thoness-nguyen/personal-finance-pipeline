from datetime import timedelta

import pandas as pd
import streamlit as st

from utils.data import optional_table, table
from utils.fmt import money

tx = table("rpt_transactions").assign(note=lambda d: d["note"].fillna(""))
st.title("Transactions")

end = tx["txn_date"].max().date()
c = st.columns([2, 2, 2, 1, 1])
dates = c[0].date_input("Dates", value=(end - timedelta(days=30), end))
cats = c[1].multiselect("Category", sorted(tx["category"].dropna().unique()))
accounts = c[2].multiselect("Account", sorted(tx["account"].dropna().unique()))
only_extra = c[3].toggle("Extra only")
only_regret = c[4].toggle("Regretted")
search = st.text_input("Search notes", placeholder="e.g. Lam, shopee")

f = tx
if isinstance(dates, (list, tuple)) and len(dates) == 2:
    f = f[(f["txn_date"].dt.date >= dates[0]) & (f["txn_date"].dt.date <= dates[1])]
if cats:
    f = f[f["category"].isin(cats)]
if accounts:
    f = f[f["account"].isin(accounts)]
if only_extra:
    f = f[f["spending_type"] == "extra"]
if only_regret:
    f = f[f["is_regretted"].fillna(False)]
if search:
    f = f[f["note"].fillna("").str.contains(search, case=False, regex=False)]

m = st.columns(3)
m[0].metric("Entries", f"{len(f):,}")
m[1].metric("Spending", money(f["spend_amount"].sum()))
m[2].metric("Income", money(f.loc[f["transaction_type"] == "income", "amount"].sum()))

unusual = optional_table("mart_unusual_transactions")
if not unusual.empty:
    with st.expander(f"🔍 Unusual entries ({len(unusual)}): far above what you normally pay in that subcategory"):
        st.dataframe(
            unusual.sort_values("txn_date", ascending=False)[
                ["txn_date", "category", "sub_category", "amount", "typical_amount", "times_typical", "note"]],
            hide_index=True, use_container_width=True,
            column_config={
                "txn_date": st.column_config.DateColumn("Date", format="DD/MM/YYYY"),
                "category": "Category", "sub_category": "Subcategory", "note": "Note",
                "amount": st.column_config.NumberColumn("Amount", format="localized"),
                "typical_amount": st.column_config.NumberColumn("Usual", format="localized"),
                "times_typical": st.column_config.NumberColumn("× usual", format="%.1f×"),
            })

st.dataframe(
    f.sort_values("txn_date", ascending=False)[
        ["txn_date", "category", "sub_category", "amount", "transaction_type", "spending_type", "account", "note",
         "is_regretted", "needs_review"]],
    hide_index=True, use_container_width=True, height=560,
    column_config={
        "txn_date": st.column_config.DateColumn("Date", format="DD/MM/YYYY"),
        "amount": st.column_config.NumberColumn("Amount", format="localized"),
        "transaction_type": "Type", "spending_type": "Fixed/extra", "sub_category": "Subcategory",
        "category": "Category", "account": "Account", "note": "Note",
        "is_regretted": st.column_config.CheckboxColumn("Regret"),
        "needs_review": st.column_config.CheckboxColumn("Review"),
    })
