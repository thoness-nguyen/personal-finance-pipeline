"""Render every page headless on the synthetic fixture (same data the dbt CI checks use)."""

import pytest
from streamlit.testing.v1 import AppTest

from conftest import APP

PAGES = ["this_month", "budget", "trends", "credit_loans", "goals", "transactions"]


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_without_errors(page):
    at = AppTest.from_file(str(APP / "views" / f"{page}.py"), default_timeout=30).run()
    assert not at.exception, at.exception


def test_app_entry_renders_default_page():
    at = AppTest.from_file(str(APP / "app.py"), default_timeout=30).run()
    assert not at.exception, at.exception
    assert at.title[0].value == "May 2026"


def test_this_month_numbers():
    at = AppTest.from_file(str(APP / "views" / "this_month.py"), default_timeout=30).run()
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Spent"] == "12.4M"
    assert metrics["Envelope budget"] == "14M"
    assert metrics["Projected month-end"] == "12.7M"


def test_transactions_filters():
    at = AppTest.from_file(str(APP / "views" / "transactions.py"), default_timeout=30).run()
    at.text_input[0].input("flatmate").run()
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Entries"] == "1"


def test_login_gate_blocks_when_not_configured(monkeypatch):
    monkeypatch.setenv("K_SERVICE", "dashboard")  # on Cloud Run the bypass is ignored
    at = AppTest.from_file(str(APP / "app.py"), default_timeout=30).run()
    assert any("not configured" in w.value for w in at.warning)
    assert not at.metric


def test_login_gate_asks_to_sign_in_when_configured(monkeypatch):
    monkeypatch.setenv("K_SERVICE", "dashboard")
    monkeypatch.setenv("ALLOWED_EMAILS", "owner@example.com")
    at = AppTest.from_file(str(APP / "app.py"), default_timeout=30)
    at.secrets["auth"] = {"client_id": "x.apps.googleusercontent.com", "client_secret": "s",
                          "redirect_uri": "https://d/oauth2callback", "cookie_secret": "c",
                          "server_metadata_url": "https://accounts.google.com/.well-known/openid-configuration"}
    at.run()
    assert [b.label for b in at.button] == ["Sign in with Google"]
    assert not at.metric
