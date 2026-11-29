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


def test_forecast_and_unusual_sections():
    trends = AppTest.from_file(str(APP / "views" / "trends.py"), default_timeout=30).run()
    assert any("Next month: about 12.5M" in c.value for c in trends.caption)
    month = AppTest.from_file(str(APP / "views" / "this_month.py"), default_timeout=30).run()
    assert any("12.9M" in i.value and "12.7M" in i.value for i in month.info)
    tx = AppTest.from_file(str(APP / "views" / "transactions.py"), default_timeout=30).run()
    assert any("Unusual entries (1)" in e.label for e in tx.expander)


def test_pages_work_without_ml_tables(monkeypatch, tmp_path):
    import shutil

    for f in (APP / "tests" / "fixtures").glob("*.json"):
        if not f.name.startswith(("ml_", "mart_month_end", "mart_unusual")):
            shutil.copy(f, tmp_path / f.name)
    monkeypatch.setenv("FINDASH_FIXTURES", str(tmp_path))
    for page in ("this_month", "trends", "transactions"):
        at = AppTest.from_file(str(APP / "views" / f"{page}.py"), default_timeout=30).run()
        assert not at.exception, (page, at.exception)
