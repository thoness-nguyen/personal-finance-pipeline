"""Google sign-in gate (Streamlit OIDC). Only emails in ALLOWED_EMAILS get in.

Sign-in settings live in .streamlit/secrets.toml ([auth] section), mounted from Secret
Manager on Cloud Run (infra/setup_dashboard.sh). For local runs and tests,
DASHBOARD_AUTH=off skips sign-in, but never on Cloud Run (K_SERVICE is set there).
"""

from __future__ import annotations

import os

import streamlit as st


def _allowed_emails() -> set[str]:
    return {e.strip().lower() for e in os.environ.get("ALLOWED_EMAILS", "").split(",") if e.strip()}


def _auth_configured() -> bool:
    try:
        return "auth" in st.secrets and bool(st.secrets["auth"].get("client_id"))
    except Exception:
        return False


def require_login() -> None:
    if os.environ.get("DASHBOARD_AUTH") == "off" and not os.environ.get("K_SERVICE"):
        return
    allowed = _allowed_emails()
    if not _auth_configured() or not allowed:
        st.title("💰 Finance dashboard")
        st.warning("Sign-in is not configured yet. Run `bash infra/setup_dashboard.sh` in Cloud Shell.")
        st.stop()
    try:
        logged_in = bool(st.user.is_logged_in)
    except (AttributeError, KeyError):  # no identity in this session yet
        logged_in = False
    if not logged_in:
        st.title("💰 Finance dashboard")
        st.info("This dashboard is private. Sign in with your Google account.")
        st.button("Sign in with Google", on_click=st.login, type="primary")
        st.stop()
    if str(st.user.email).lower() not in allowed:
        st.error("This account has no access.")
        st.button("Sign out", on_click=st.logout)
        st.stop()
    st.sidebar.caption(f"Signed in as {st.user.email}")
    st.sidebar.button("Sign out", on_click=st.logout)
