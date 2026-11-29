"""Finance dashboard (Cloud Run). Pages live in views/; data comes from BigQuery marts.rpt_*."""

import streamlit as st

from utils.auth import require_login
from utils.data import last_refresh

st.set_page_config(page_title="Finance dashboard", page_icon="💰", layout="wide")
require_login()

pages = [
    st.Page("views/this_month.py", title="This Month", icon="📅", default=True),
    st.Page("views/budget.py", title="Budget vs Actual", icon="🎯"),
    st.Page("views/trends.py", title="Trends", icon="📈"),
    st.Page("views/credit_loans.py", title="Credit & Loans", icon="💳"),
    st.Page("views/goals.py", title="Goals & Funds", icon="🎓"),
    st.Page("views/transactions.py", title="Transactions", icon="🧾"),
]
nav = st.navigation(pages)
try:
    refreshed = last_refresh()
except Exception:  # the page still works if the run log can't be read
    refreshed = None
if refreshed and refreshed.startswith("sample"):
    st.sidebar.caption("Showing sample data (not real)")
else:
    st.sidebar.caption(f"Data as of {refreshed}" if refreshed else "Data refreshes nightly at 22:00")
nav.run()
