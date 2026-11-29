from finpipe.migrate_v11 import counterparty_from_note, migrate

H = ["DATE", "CATEGORY", "SUB_CATEGORY", "TYPE_PAYMENT", "INPUT", "OUTPUT", "BALANCE",
     "AMOUNT_BALANCE", "NOTE"]


def one(cat, sub, tp, inp="", out="", note="", d="5/3/2025"):
    return migrate([H, [d, cat, sub, tp, inp, out, "", "", note]])[0]


def test_daily_meal_fixed():
    r = one("Food", "Daily meals", "Monthly Expense", out="61,000")
    assert (r["TRANSACTION_TYPE"], r["CATEGORY"], r["SUB_CATEGORY"]) == ("expense", "Food & Drinks", "Daily meals")
    assert r["AMOUNT"] == 61000 and r["SPENDING_TYPE"] == "fixed" and r["ACCOUNT"] == "expense (ACB)"
    assert r["DATE"] == "2025-05-03" and not r["NEEDS_REVIEW"]


def test_extra_from_savings_and_wasteful():
    r = one("Entertainment", "wasteful", "Extra F Save", out="(100,000)")
    assert r["SPENDING_TYPE"] == "extra" and r["ACCOUNT"] == "savings (SC Bank)"
    assert r["REGRETTED"] is True and r["AMOUNT"] == 100000


def test_card_payment_is_not_education_spend():
    r = one("Debt Payments", "Computer Science Degree", "Extra F Save", out="4,000,000",
            note="Pay for Credit card --> balanced")
    assert r["TRANSACTION_TYPE"] == "credit_payment" and r["SUB_CATEGORY"] == "Credit Card Bill"
    assert "SPENDING_TYPE" not in r


def test_card_purchase():
    r = one("Education", "Computer Science Degree", "Credit", out="12,932,926")
    assert (r["TRANSACTION_TYPE"], r["ACCOUNT"], r["TYPE_PAYMENT"]) == (
        "credit_purchase", "credit (SC Credit)", "credit_card")


def test_flatmate_share_is_refund():
    r = one("Household Expenses", "Rent/Mortgage", "Income", inp="2,200,000", note="share rent")
    assert (r["TRANSACTION_TYPE"], r["SUB_CATEGORY"]) == ("refund", "Rent") and not r["NEEDS_REVIEW"]


def test_lending_and_repayment():
    lent = one("Lend money", "Borrow From", "Income", out="700,000", note="Cho a3 muon")
    back = one("Lend money", "Pay For", "Income", inp="500,000", note="A3 tra no")
    assert lent["TRANSACTION_TYPE"] == "loan_given" and lent["COUNTERPARTY"] == "A3"
    assert back["TRANSACTION_TYPE"] == "loan_repayment_in" and back["COUNTERPARTY"] == "A3"


def test_funds_go_to_investment_account():
    r = one("Savings & Investing", "Others", "Income", out="1,000,000", note="Mutal Funds")
    assert r["TRANSACTION_TYPE"] == "transfer_out" and r["TO_ACCOUNT"] == "investment (Funds & Stocks)"


def test_money_from_mom_is_income():
    r = one("Miscellaneous", "Others", "Income", inp="35,000", note="Me cho")
    assert (r["TRANSACTION_TYPE"], r["SUB_CATEGORY"]) == ("income", "From Mom")


def test_ids_are_stable_and_blank_rows_skipped():
    rows = migrate([H, ["10/1/2023", "Food", "Daily meals", "Income", "", "61,000"], [], ["", "Food"]])
    assert len(rows) == 1 and rows[0]["TXN_ID"] == "M2023100100002"


def test_counterparty_parsing():
    assert counterparty_from_note("Tour PT: cho GHUY muon") == "Ghuy"
    assert counterparty_from_note("Hanh Tra") == "Hanh"


def test_sample_matches_expected():
    """The same fixture drives apps_script/test/parity.test.mjs."""
    import json
    from pathlib import Path

    d = Path(__file__).resolve().parents[2] / "apps_script" / "test"
    sample = json.loads((d / "v11_sample.json").read_text(encoding="utf-8"))
    expected = json.loads((d / "v11_expected.json").read_text(encoding="utf-8"))
    assert migrate(sample) == expected


def test_zero_amount_rows_are_dropped():
    assert migrate([H, ["10/6/2023", "Miscellaneous", "Others", "Income", "", "0"]]) == []
