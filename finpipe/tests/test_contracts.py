from datetime import date, datetime, timezone

import pytest

from finpipe.contracts import CONTRACTS, ContractError, apply, parse_date, parse_int, parse_timestamp

H = ["DATE", "ACCOUNT", "TRANSACTION_TYPE", "SPENDING_TYPE", "CATEGORY", "SUB_CATEGORY", "AMOUNT",
     "TYPE_PAYMENT", "NOTE", "REGRETTED", "TXN_ID", "TO_ACCOUNT", "COUNTERPARTY", "ENTRY_SOURCE", "UPDATED_AT"]
PAIRS = {("Food & Drinks", "Daily meals"), ("Debt", "Lend out"), ("Income", "Salary")}


def row(**kw):
    base = {"DATE": 46143, "ACCOUNT": "expense (ACB)", "TRANSACTION_TYPE": "expense", "SPENDING_TYPE": "fixed",
            "CATEGORY": "Food & Drinks", "SUB_CATEGORY": "Daily meals", "AMOUNT": 61000,
            "TYPE_PAYMENT": "bank_transfer", "REGRETTED": False, "TXN_ID": "T2026050100002"}
    base.update(kw)
    return [base.get(h, "") for h in H]


def run(*rows):
    return apply(CONTRACTS["expense"], [H, *rows], {"category_pairs": PAIRS})


def test_parsers():
    assert parse_date(46143) == date(2026, 5, 1)
    assert parse_date("2023-10-01") == parse_date("10/1/2023") == date(2023, 10, 1)
    assert parse_int("22,467,358") == 22467358 and parse_int(61000.0) == 61000
    with pytest.raises(ValueError):
        parse_int(10.5)
    # 2026-05-01 12:00 ICT == 05:00 UTC
    assert parse_timestamp(46143.5) == datetime(2026, 5, 1, 5, 0, tzinfo=timezone.utc)


def test_clean_row_is_typed():
    res = run(row())
    assert res.issues == [] and len(res.rows) == 1
    r = res.rows[0]
    assert r["date"] == date(2026, 5, 1) and r["amount"] == 61000 and r["regretted"] is False
    assert r["sheet_row"] == 2


def test_blank_template_rows_are_skipped():
    blank = [""] * 4 + ["Food & Drinks"]
    res = run(row(), blank)
    assert res.skipped_blank == 1 and len(res.rows) == 1


def test_errors_reject_and_warnings_keep():
    res = run(row(AMOUNT=0), row(TXN_ID="T2"), row(TXN_ID="T3", SPENDING_TYPE="", ACCOUNT="bank X"))
    rules = {(i.sheet_row, i.rule, i.severity) for i in res.issues}
    assert (2, "amount_positive", "error") in rules
    assert (4, "enum_account", "error") in rules and (4, "spending_type_required", "warn") in rules
    assert [r["txn_id"] for r in res.rows] == ["T2"]


def test_cross_field_warnings():
    res = run(
        row(TRANSACTION_TYPE="credit_purchase", TXN_ID="A"),                       # wrong account
        row(TRANSACTION_TYPE="income", CATEGORY="Income", SUB_CATEGORY="Salary", TXN_ID="B"),  # spending type set
        row(TRANSACTION_TYPE="loan_given", SPENDING_TYPE="", CATEGORY="Debt", SUB_CATEGORY="Lend out", TXN_ID="C"),
        row(SUB_CATEGORY="Coffee", TXN_ID="D"),                                     # not in MASTERLIST
    )
    warns = {(i.txn_id, i.rule) for i in res.issues if i.severity == "warn"}
    assert warns == {("A", "credit_purchase_account"), ("B", "spending_type_not_applicable"),
                     ("C", "loan_counterparty"), ("D", "category_pair")}
    assert len(res.rows) == 4


def test_duplicate_txn_ids_are_rejected():
    res = run(row(), row(), row(TXN_ID="OTHER"))
    assert [r["txn_id"] for r in res.rows] == ["OTHER"]
    assert sum(i.rule == "unique_txn_id" for i in res.issues) == 2


def test_old_regretted_question_mark_header_still_works():
    header = [h if h != "REGRETTED" else "REGRETTED?" for h in H]
    res = apply(CONTRACTS["expense"], [header, row(REGRETTED=True)])
    assert res.rows[0]["regretted"] is True


def test_missing_header_is_fatal():
    with pytest.raises(ContractError):
        apply(CONTRACTS["expense"], [H[:-5], row()[:-5]])


def test_migrated_tab_with_text_dates():
    h = H + ["NEEDS_REVIEW", "MIGRATION_NOTE"]
    r = row(DATE="2023-10-01", TXN_ID="M2023100100002") + [True, "Ver1.1 row 2"]
    res = apply(CONTRACTS["expense_migrated"], [h, r], {"category_pairs": PAIRS})
    assert res.rows[0]["date"] == date(2023, 10, 1) and res.rows[0]["needs_review"] is True


def test_education_account_accepts_transfers_both_ways():
    res = run(
        row(TRANSACTION_TYPE="transfer_out", SPENDING_TYPE="", ACCOUNT="savings (SC Bank)",
            TO_ACCOUNT="education (Sacombank)", CATEGORY="Savings & Investing",
            SUB_CATEGORY="Monthly Transfer", TXN_ID="A"),
        row(TRANSACTION_TYPE="transfer_out", SPENDING_TYPE="", ACCOUNT="education (Sacombank)",
            TO_ACCOUNT="savings (SC Bank)", CATEGORY="Savings & Investing",
            SUB_CATEGORY="Monthly Transfer", TXN_ID="B"),
    )
    assert res.issues == [] and len(res.rows) == 2
