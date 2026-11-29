"""Telegram digest and alerts, sent after the nightly dbt build (design section 8).

Everything that decides *what* to say is a pure function of `Facts`, so it is
unit-tested without BigQuery or Telegram. Each alert has a dedup key; keys already
in ops.alert_log are not sent again (e.g. one "Family over budget" per month).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

ACC_EXPENSE = "expense (ACB)"


@dataclass
class Facts:
    today: date
    envelopes: list[dict] = field(default_factory=list)      # marts.mart_envelope_status_mtd
    month: dict | None = None                                # marts.mart_monthly_summary, this month
    base_salary: int | None = None
    bonus_savings_pct: float = 0.5
    transfers_to_expense_this_month: int = 0
    sinking_funds: list[dict] = field(default_factory=list)  # marts.mart_sinking_funds
    card_outstanding: int | None = None
    issues_today: dict = field(default_factory=dict)         # {"error": n, "warn": n}


@dataclass(frozen=True)
class Alert:
    key: str
    kind: str
    text: str


def money(v) -> str:
    v = int(round(v or 0))
    if abs(v) >= 1_000_000:
        return f"{v / 1_000_000:.1f}M".replace(".0M", "M")
    if abs(v) >= 1_000:
        return f"{v // 1_000}k"
    return str(v)


STATUS_ICON = {"over": "🔴", "warn": "🟠", "projected_over": "🟡", "ok": "🟢", "no_budget": "⚪"}


def digest(f: Facts) -> str:
    lines = [f"📊 {f.today:%d %b} — this month so far"]
    if f.month:
        lines.append(f"Spent {money(f.month.get('spend'))} · income {money(f.month.get('income'))}"
                     f" · extra {money(f.month.get('extra_spend'))}")
    budgeted = [e for e in f.envelopes if e.get("budgeted")]
    for e in sorted(budgeted, key=lambda e: -(e.get("pct_used") or 0)):
        pct = round((e.get("pct_used") or 0) * 100)
        line = f"{STATUS_ICON.get(e['status'], '')} {e['category']} {money(e['spent_mtd'])}/{money(e['budgeted'])} ({pct}%)"
        if e.get("safe_to_spend_per_day") and e["status"] in ("ok", "warn", "projected_over"):
            line += f" · {money(e['safe_to_spend_per_day'])}/day left"
        lines.append(line)
    unbudgeted = [e for e in f.envelopes if not e.get("budgeted") and e.get("spent_mtd")]
    if unbudgeted:
        lines.append("No envelope: " + ", ".join(f"{e['category']} {money(e['spent_mtd'])}"
                                                 for e in sorted(unbudgeted, key=lambda e: -e["spent_mtd"])))
    if f.card_outstanding:
        lines.append(f"💳 Card owed: {money(f.card_outstanding)}")
    errors, warns = f.issues_today.get("error", 0), f.issues_today.get("warn", 0)
    lines.append(f"🧾 Sheet check: {errors} rejected, {warns} warnings")
    return "\n".join(lines)


def alerts(f: Facts) -> list[Alert]:
    out: list[Alert] = []
    ym = f"{f.today:%Y-%m}"
    for e in f.envelopes:
        cat, status = e["category"], e["status"]
        if status == "over":
            out.append(Alert(f"envelope_over:{ym}:{cat}", "envelope",
                             f"🔴 {cat} is over budget: {money(e['spent_mtd'])} of {money(e['budgeted'])}."))
        elif status == "warn":
            out.append(Alert(f"envelope_warn:{ym}:{cat}", "envelope",
                             f"🟠 {cat} has used {round(e['pct_used'] * 100)}% of {money(e['budgeted'])}; "
                             f"{money(e.get('safe_to_spend_per_day'))}/day left."))
        elif status == "projected_over":
            out.append(Alert(f"envelope_projected:{ym}:{cat}", "envelope",
                             f"🟡 At this pace {cat} ends the month at {money(e['projected_eom'])} "
                             f"(budget {money(e['budgeted'])})."))

    income = (f.month or {}).get("income") or 0
    if f.base_salary and income > f.base_salary * 1.1:
        extra = income - f.base_salary
        out.append(Alert(f"bonus:{ym}", "bonus",
                         f"💰 Income this month is {money(income)}, {money(extra)} above base salary. "
                         f"Bonus rule: move at least {money(extra * f.bonus_savings_pct)} to savings."))

    if f.today.day <= 5 and f.transfers_to_expense_this_month == 0:
        out.append(Alert(f"transfer:{ym}", "reminder",
                         "🔁 New month: transfer this month's budget from SC savings to ACB "
                         "and log it as one transfer_out row (TO_ACCOUNT = expense (ACB))."))

    for s in f.sinking_funds:
        due, days = s.get("next_due_date"), s.get("days_to_next_due")
        if s.get("is_active") and due and days is not None and 0 <= days <= 14:
            out.append(Alert(f"sinking:{s['fund']}:{due}", "sinking_fund",
                             f"🎓 {s['fund']}: next payment due {due} (in {days} days), "
                             f"about {money((s.get('payment_amount') or 0) * (s.get('fx_rate_to_vnd') or 1))}."))

    if f.card_outstanding and f.card_outstanding > 0 and f.today.day >= 20:
        out.append(Alert(f"card:{ym}", "card",
                         f"💳 Card balance owed is {money(f.card_outstanding)}; pay it before the statement date."))

    if f.issues_today.get("error"):
        out.append(Alert(f"rejects:{f.today}", "data",
                         f"🧾 {f.issues_today['error']} sheet row(s) were rejected today and not loaded. "
                         "See raw.validation_issues for the rows and reasons."))
    return out


def failure_text(failed: list[tuple[str, str]], run_id: str) -> str:
    lines = [f"❌ Nightly pipeline run {run_id} had problems:"]
    lines += [f"• {name}: {(err or '').splitlines()[0][:200] if err else 'failed'}" for name, err in failed]
    lines.append("Data from earlier days is unchanged. Logs: Cloud Run → Jobs → finpipe.")
    return "\n".join(lines)


def select_new(candidates: list[Alert], already_sent: set[str]) -> list[Alert]:
    return [a for a in candidates if a.key not in already_sent]


class Telegram:
    def __init__(self, token: str, chat_id: str, session=None):
        import requests

        self.url = f"https://api.telegram.org/bot{token}/sendMessage"
        self.chat_id = chat_id
        self.http = session or requests.Session()

    def send(self, text: str) -> None:
        resp = self.http.post(self.url, json={"chat_id": self.chat_id, "text": text[:4000]}, timeout=20)
        resp.raise_for_status()


# ------------------------------------------------------------------ BigQuery side

FACT_QUERIES = {
    "envelopes": "select * from marts.mart_envelope_status_mtd",
    "month": "select * from marts.mart_monthly_summary "
             "where month_start = date_trunc(current_date('Asia/Ho_Chi_Minh'), month)",
    "settings": "select * from staging.stg_settings",
    "transfers": "select count(*) as n from core.fct_transactions where transaction_type = 'transfer_out' "
                 f"and to_account = '{ACC_EXPENSE}' "
                 "and month_start = date_trunc(current_date('Asia/Ho_Chi_Minh'), month)",
    "sinking": "select * from marts.mart_sinking_funds",
    "card": "select running_outstanding from marts.mart_credit_monthly order by month_start desc limit 1",
    "issues": "select severity, count(*) as n from raw.validation_issues "
              "where snapshot_date = current_date('Asia/Ho_Chi_Minh') group by severity",
    "sent": "select dedup_key from ops.alert_log "
            "where sent_at >= timestamp_sub(current_timestamp(), interval 100 day)",
}


def gather(query, today: date) -> tuple[Facts, set[str]]:
    """query(sql) -> list[dict]."""
    r = {k: query(sql) for k, sql in FACT_QUERIES.items()}
    settings = r["settings"][0] if r["settings"] else {}
    facts = Facts(
        today=today,
        envelopes=r["envelopes"],
        month=r["month"][0] if r["month"] else None,
        base_salary=settings.get("base_salary"),
        bonus_savings_pct=settings.get("bonus_savings_pct") or 0.5,
        transfers_to_expense_this_month=r["transfers"][0]["n"] if r["transfers"] else 0,
        sinking_funds=r["sinking"],
        card_outstanding=r["card"][0]["running_outstanding"] if r["card"] else None,
        issues_today={x["severity"]: x["n"] for x in r["issues"]},
    )
    return facts, {x["dedup_key"] for x in r["sent"]}
