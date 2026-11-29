"""Generate a realistic *synthetic* finance history and the dashboard's demo dataset.

Nothing here is real data. A seeded generator invents two years of entries for a fictional
person; they go through the real dbt models (on DuckDB, like CI) and the dashboard tables
are written to visualization/streamlit_app/demo/. BigQuery ML outputs are approximated
(moving average with a widening range) because BigQuery ML cannot run locally.

usage (from transformation/dbt, after `dbt compile --no-populate-cache`):
  python ci/make_demo.py
"""

from __future__ import annotations

import json
import random
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).parent))
import duckdb_run as runner  # noqa: E402

TODAY = date(2026, 5, 20)
START = date(2024, 6, 1)
OUT = Path(__file__).resolve().parents[3] / "visualization" / "streamlit_app" / "demo"
ACB, SAV, CC, INV = "expense (ACB)", "savings (SC Bank)", "credit (SC Credit)", "investment (Funds & Stocks)"
TABLES = ["rpt_kpi_month", "mart_envelope_status_mtd", "rpt_budget_vs_actual", "rpt_monthly_trend",
          "rpt_category_month", "mart_credit_monthly", "mart_loans_by_counterparty", "mart_sinking_funds",
          "rpt_transactions", "mart_unusual_transactions"]


def generate(seed: int = 7) -> dict:
    rnd = random.Random(seed)
    rows, n = [], 0

    def tx(d, acct, tt, cat, sub, amt, spend="fixed", pay="bank_transfer", note=None, to=None, cp=None, regret=False):
        nonlocal n
        n += 1
        rows.append(dict(snapshot_date=TODAY.isoformat(), run_id="demo", sheet_row=n + 1, date=d.isoformat(),
                         account=acct, transaction_type=tt, spending_type=spend if tt in ("expense", "credit_purchase") else None,
                         category=cat, sub_category=sub, amount=int(round(amt, -3)), type_payment=pay, note=note,
                         regretted=regret, txn_id=f"D{d:%Y%m%d}{n:05d}", to_account=to, counterparty=cp,
                         entry_source="demo", updated_at=None))

    d = START
    while d <= TODAY:
        if d.day == 1:
            salary = 28_000_000 if d < date(2025, 7, 1) else 32_000_000
            tx(d, SAV, "income", "Income", "Salary", salary)
            if d.month in (1, 4, 10):
                tx(d, SAV, "income", "Income", "Others", rnd.choice([8, 12, 15]) * 1_000_000, note="Bonus")
            tx(d, SAV, "transfer_out", "Savings & Investing", "Monthly Transfer", 12_000_000, to=ACB)
            tx(d, ACB, "expense", "Family", "Mom allowance", 8_000_000)
            tx(d, SAV, "transfer_out", "Savings & Investing", "Stocks", 2_000_000, to=INV)
        if d.day == 5:
            tx(d, ACB, "expense", "Housing & Bills", "Rent", 4_600_000)
            tx(d + timedelta(days=1), ACB, "refund", "Housing & Bills", "Rent", 2_300_000, note="Flatmate share")
            tx(d, ACB, "expense", "Housing & Bills", "Electricity", rnd.randint(350, 700) * 1000)
            tx(d, ACB, "expense", "Housing & Bills", "Internet/Phone", 250_000)
        if rnd.random() < 0.9:
            tx(d, ACB, "expense", "Food & Drinks", "Daily meals", rnd.randint(45, 130) * 1000,
               pay=rnd.choice(["bank_transfer", "cash", "momo"]))
        if rnd.random() < 0.5:
            tx(d, ACB, "expense", "Food & Drinks", "Coffee/Drinks", rnd.randint(25, 65) * 1000)
        if d.weekday() == 5 and rnd.random() < 0.6:
            tx(d, ACB, "expense", "Food & Drinks", "Eating out", rnd.randint(180, 450) * 1000, spend="extra")
        if d.weekday() == 0:
            tx(d, ACB, "expense", "Transportation", "Fuel", rnd.randint(60, 90) * 1000)
        if rnd.random() < 0.08:
            tx(d, ACB, "expense", "Transportation", "Grab/Taxi", rnd.randint(40, 120) * 1000)
        if d.weekday() in (1, 4) and rnd.random() < 0.7:
            tx(d, ACB, "expense", "Entertainment", "Badminton", rnd.choice([60, 80, 100]) * 1000)
        if rnd.random() < 0.04:
            tx(d, ACB, "expense", "Entertainment", "Games", rnd.randint(50, 300) * 1000, spend="extra",
               regret=rnd.random() < 0.4)
        if rnd.random() < 0.03:
            tx(d, CC, "credit_purchase", "Shopping", "Clothes", rnd.randint(200, 900) * 1000, spend="extra",
               pay="credit_card")
        if d.day == 25 and d.month % 3 == 0:
            tx(d, ACB, "expense", "Education", "Courses", rnd.choice([1_500_000, 2_200_000]), spend="extra")
        if d.day == 20:
            tx(d, SAV, "credit_payment", "Debt", "Credit Card Bill", rnd.randint(4, 12) * 100_000)
        d += timedelta(days=1)

    # A few memorable one-offs
    tx(date(2025, 10, 30), CC, "credit_purchase", "Shopping", "Electronics", 18_500_000, spend="extra",
       pay="credit_card", note="New laptop")
    tx(date(2025, 2, 10), ACB, "expense", "Miscellaneous", "Others", 3_200_000, spend="extra", note="Tet gifts")
    tx(date(2026, 5, 16), ACB, "expense", "Food & Drinks", "Eating out", 2_800_000, spend="extra",
       note="Birthday dinner")
    tx(date(2026, 5, 11), ACB, "expense", "Entertainment", "Games", 1_500_000, spend="extra",
       note="Game bundle", regret=True)
    tx(date(2025, 8, 12), ACB, "loan_given", "Debt", "Lend out", 2_000_000, cp="Friend A")
    tx(date(2025, 9, 15), ACB, "loan_repayment_in", "Debt", "Others", 1_200_000, cp="Friend A")
    tx(date(2026, 3, 3), ACB, "loan_given", "Debt", "Lend out", 500_000, cp="Friend B")

    def raw(**kw):
        return dict(snapshot_date=TODAY.isoformat(), run_id="demo", sheet_row=0, **kw)

    cats = {"Food & Drinks": ["Daily meals", "Coffee/Drinks", "Snacks", "Eating out"],
            "Transportation": ["Fuel", "Grab/Taxi"], "Housing & Bills": ["Rent", "Electricity", "Internet/Phone"],
            "Entertainment": ["Badminton", "Games"], "Shopping": ["Clothes", "Electronics"],
            "Education": ["Courses"], "Family": ["Mom allowance"], "Miscellaneous": ["Others"],
            "Income": ["Salary", "Others"], "Savings & Investing": ["Monthly Transfer", "Stocks"],
            "Debt": ["Lend out", "Others", "Credit Card Bill"]}
    plan = [("Food & Drinks", 4_000_000), ("Family", 8_000_000), ("Housing & Bills", 3_200_000),
            ("Transportation", 800_000), ("Entertainment", 1_200_000), ("Shopping", 1_000_000),
            ("Education", 1_000_000), ("Savings & Investing", 2_000_000)]
    return {
        "daily_expense": [r for r in rows if r["date"] >= "2026-01-01"],
        "daily_expense_v11_std": [dict(r, needs_review=False, migration_note=None) for r in rows if r["date"] < "2026-01-01"],
        "masterlist": [raw(category=c, subcategories=s) for c, subs in cats.items() for s in subs],
        "monthly_plans": [raw(year=2025, month=7, fixed_budget=21_200_000, savings_target=6_000_000, note=None)],
        "plan_items": [raw(year=2025, month=7, category=c, budgeted=b, note=None) for c, b in plan],
        "sinking_funds": [raw(fund="Education - Degree", payment_amount=720.0, currency="USD", fx_rate_to_vnd=26000.0,
                              payments_left=3.0, months_between_payments=2.5, total_vnd=56_160_000.0,
                              monthly_contribution_vnd=7_488_000.0, next_due_date="2026-06-02", active=True, note=None),
                          raw(fund="Emergency Fund", payment_amount=60_000_000.0, currency="VND", fx_rate_to_vnd=1.0,
                              payments_left=1.0, months_between_payments=12.0, total_vnd=60_000_000.0,
                              monthly_contribution_vnd=5_000_000.0, next_due_date=None, active=True, note=None)],
        "settings": [raw(key=k, value=v, note=None) for k, v in [("family_monthly_budget", "8000000"),
                     ("base_salary", "32000000"), ("bonus_savings_pct", "0.5"), ("envelope_alert_pcts", "80,100"),
                     ("digest_time_ict", "21:30")]],
    }


def main() -> None:
    fixture = generate()
    con = duckdb.connect()
    for schema in ("raw", "staging", "core", "marts"):
        con.execute(f"create schema {schema}")
    runner.load_raw(con, fixture)
    manifest = json.loads((runner.PROJECT / "target" / "manifest.json").read_text())
    for node in runner.ordered_nodes(manifest):
        if node["resource_type"] == "model" and "bqml" not in node.get("tags", []):
            con.execute(f"create table {node['schema']}.{node['name']} as "
                        f"{runner.to_duckdb(runner.compiled_sql(node), TODAY.isoformat())}")
    OUT.mkdir(parents=True, exist_ok=True)
    for t in TABLES:
        df = con.execute(f"select * from marts.{t}").df()
        (OUT / f"{t}.json").write_text(df.to_json(orient="records", date_format="iso"))

    # Stand-ins for the BigQuery ML outputs (demo only).
    trend = con.execute("select month_start, spend from marts.rpt_monthly_trend order by month_start").fetchall()
    base = statistics.mean(s for _, s in trend[-7:-1])
    months = [date(2026, m, 1) for m in (5, 6, 7, 8)]
    (OUT / "ml_spend_forecast_monthly.json").write_text(json.dumps([
        {"month_start": f"{m.isoformat()}T00:00:00.000", "forecast_spend": round(base, -3),
         "lower_spend": round(base * (0.88 - 0.05 * i), -3), "upper_spend": round(base * (1.12 + 0.05 * i), -3)}
        for i, m in enumerate(months)]))
    kpi = con.execute("select projected_spend from marts.rpt_kpi_month").fetchone()[0]
    (OUT / "mart_month_end_forecast.json").write_text(json.dumps([{
        "month_start": "2026-05-01T00:00:00.000", "today": f"{TODAY.isoformat()}T00:00:00.000",
        "projected_spend_model": round(kpi * 0.97, -3), "projected_low": round(kpi * 0.93, -3),
        "projected_high": round(kpi * 1.02, -3), "projected_spend_linear": kpi}]))
    print(f"demo dataset: {len(fixture['daily_expense']) + len(fixture['daily_expense_v11_std'])} entries -> {OUT}")


if __name__ == "__main__":
    main()
