import streamlit as st

from utils.charts import card_balance
from utils.data import table
from utils.fmt import money

credit = table("mart_credit_monthly")
loans = table("mart_loans_by_counterparty")
st.title("Credit & Loans")

if not credit.empty:
    st.plotly_chart(card_balance(credit), use_container_width=True)
    st.caption("No running balance yet: older card history mixes the Cake credit line and payments logged "
               "under other types. It can be added once a starting balance is entered.")

# Pay-later purchases (Momo, Cake) were logged as expenses, so their loan balances are meaningless.
people = loans[~loans["counterparty"].isin(["Momo PayLater", "Cake"])]
st.subheader("Money lent and borrowed")
c = st.columns(2)
c[0].metric("Others owe me", money(people["open_receivable"].clip(lower=0).sum()))
c[1].metric("I owe others", money(people["open_payable"].clip(lower=0).sum()))
st.dataframe(people.sort_values("open_receivable", ascending=False)[
    ["counterparty", "lent", "repaid_to_me", "open_receivable", "borrowed", "repaid_by_me", "open_payable", "last_date"]],
    hide_index=True, use_container_width=True,
    column_config={"counterparty": "Person"} | {k: st.column_config.NumberColumn(k.replace("_", " ").capitalize(), format="localized")
                   for k in ["lent", "repaid_to_me", "open_receivable", "borrowed", "repaid_by_me", "open_payable"]}
    | {"last_date": st.column_config.DateColumn("Last activity")})
st.caption("Momo PayLater and Cake are hidden: those purchases were logged as expenses. "
           "Names spelled two ways (e.g. Ha / Hanh) appear twice until the sheet uses one spelling.")
