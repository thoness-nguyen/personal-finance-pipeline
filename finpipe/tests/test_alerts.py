from datetime import date

from finpipe.alerts import Facts, alerts, digest, failure_text, money, select_new

ENV = [
    {"category": "Family", "budgeted": 8_000_000, "spent_mtd": 13_000_000, "pct_used": 1.625,
     "projected_eom": 13_000_000, "safe_to_spend_per_day": 0, "status": "over"},
    {"category": "Food & Drinks", "budgeted": 3_500_000, "spent_mtd": 2_900_000, "pct_used": 0.83,
     "projected_eom": 3_100_000, "safe_to_spend_per_day": 50_000, "status": "warn"},
    {"category": "Housing & Bills", "budgeted": 2_400_000, "spent_mtd": 616_000, "pct_used": 0.26,
     "projected_eom": 2_400_000, "safe_to_spend_per_day": 892_000, "status": "ok"},
    {"category": "Dating", "budgeted": 0, "spent_mtd": 1_710_000, "pct_used": None,
     "projected_eom": 1_770_000, "safe_to_spend_per_day": None, "status": "no_budget"},
]


def facts(**kw):
    base = dict(today=date(2026, 11, 29), envelopes=ENV,
                month={"spend": 23_610_000, "income": 39_000_000, "extra_spend": 4_500_000},
                base_salary=38_200_000, transfers_to_expense_this_month=1, card_outstanding=0,
                issues_today={"warn": 71})
    base.update(kw)
    return Facts(**base)


def test_money():
    assert (money(13_000_000), money(2_408_000), money(546_000), money(500)) == ("13M", "2.4M", "546k", "500")


def test_digest_lists_envelopes_by_use_and_unbudgeted_spend():
    text = digest(facts())
    lines = text.splitlines()
    assert lines[0] == "📊 29 Nov — this month so far"
    assert lines[2].startswith("🔴 Family 13M/8M (162%)")
    assert "🟠 Food & Drinks 2.9M/3.5M (83%) · 50k/day left" in text
    assert "No envelope: Dating 1.7M" in text
    assert "0 rejected, 71 warnings" in text


def test_alert_rules():
    keys = {a.key for a in alerts(facts())}
    # card owed is 0 here and no bonus (39M is within 10% of base salary 38.2M)
    assert keys == {"envelope_over:2026-11:Family", "envelope_warn:2026-11:Food & Drinks"}


def test_bonus_transfer_sinking_card_and_rejects():
    f = facts(today=date(2026, 12, 2), envelopes=[], month={"income": 60_000_000},
              transfers_to_expense_this_month=0, card_outstanding=4_800_000, issues_today={"error": 2},
              sinking_funds=[{"fund": "Education - Degree", "is_active": True, "next_due_date": date(2026, 12, 10),
                              "days_to_next_due": 8, "payment_amount": 720.0, "fx_rate_to_vnd": 26000.0}])
    got = {a.kind: a for a in alerts(f)}
    assert "21.8M above base salary" in got["bonus"].text and "at least 10.9M" in got["bonus"].text
    assert got["reminder"].key == "transfer:2026-12"
    assert "18.7M" in got["sinking_fund"].text
    assert got["data"].key == "rejects:2026-12-02"
    assert "card" not in got  # only from day 20


def test_dedup():
    a = alerts(facts())
    assert select_new(a, {a[0].key}) == a[1:]


def test_failure_text():
    t = failure_text([("dbt", "1 of 25 tests failed\nmore"), ("settings", "")], "R1")
    assert "• dbt: 1 of 25 tests failed" in t and "• settings: failed" in t


def test_model_projection_in_digest_and_unusual_alert():
    f = facts(month_end={"projected_spend_model": 24_100_000, "projected_low": 23_800_000, "projected_high": 24_900_000},
              unusual=[{"txn_id": "T1", "txn_date": date(2026, 11, 27), "amount": 1_710_000,
                        "category": "Entertainment", "sub_category": "Others", "note": "PalSol Trip",
                        "times_typical": 23.0, "typical_amount": 74_348}])
    assert "🔮 Month-end (model): 24.1M (range 23.8M–24.9M)" in digest(f)
    u = [a for a in alerts(f) if a.kind == "unusual"][0]
    assert u.key == "unusual:T1"
    assert u.text == ("🔍 Unusual entry on 27/11: 1.7M Entertainment › Others (PalSol Trip), "
                      "23× your usual 74k.")


def test_monthly_advice_on_first_days_only():
    prev = {"month_start": date(2026, 11, 1), "spend": 23_600_000, "spend_budget": 15_100_000,
            "income": 39_000_000, "net_saved": 15_400_000, "savings_rate": 0.39, "extra_share": 0.19}
    over = [{"category": "Family", "budgeted": 8_000_000, "actual": 13_000_000}]
    fc = {"forecast_spend": 25_000_000, "lower_spend": 20_000_000, "upper_spend": 30_000_000}
    f = facts(today=date(2026, 12, 1), envelopes=[], prev_month=prev, prev_overruns=over, month_forecast=fc)
    advice = [a for a in alerts(f) if a.kind == "advice"]
    assert len(advice) == 1 and advice[0].key == "advice:2026-11"
    text = advice[0].text
    assert text.startswith("🗓 November review")
    assert "Saved 15.4M (39% of income)" in text and "Family +5M" in text
    assert "This month (model): 25M (range 20M–30M)" in text
    assert "💡 Family went 62% over" in text
    assert not [a for a in alerts(facts(today=date(2026, 12, 4), prev_month=prev)) if a.kind == "advice"]


def test_optional_ml_sources_may_fail():
    from finpipe.alerts import gather

    def query(sql):
        if "mart_month_end_forecast" in sql or "ml_spend_forecast" in sql or "unusual" in sql:
            raise RuntimeError("table not found")
        if "stg_settings" in sql:
            return [{"base_salary": 38_200_000, "bonus_savings_pct": 0.5}]
        if "count(*) as n" in sql and "fct_transactions" in sql:
            return [{"n": 1}]
        return []

    f, sent = gather(query, date(2026, 11, 29))
    assert f.month_end is None and f.unusual == [] and sent == set()
