"""Convert Daily_Expense_Ver1.1 rows to the v1.3 layout.

Ver1.1 columns: DATE, CATEGORY, SUB_CATEGORY, TYPE_PAYMENT, INPUT, OUTPUT, NOTE.
TYPE_PAYMENT mixes the funding source (Monthly Expense, Extra F Save, Income)
with the method (Credit) and loans (Loan, Payback Momo), and the direction of
money comes from whether INPUT or OUTPUT is filled.

Every output row carries NEEDS_REVIEW and MIGRATION_NOTE so the owner can check
the guesses. The mapping is deterministic: re-running gives the same TXN_IDs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from finpipe.layout import (
    ACC_CREDIT, ACC_EXPENSE, ACC_INVEST, ACC_SAVINGS, COLUMNS, SPEND_TYPES,
)

OUTPUT_COLUMNS = COLUMNS + ["NEEDS_REVIEW", "MIGRATION_NOTE"]

# (Ver1.1 category, Ver1.1 subcategory) -> (category, subcategory) for spend rows.
# "*" matches any subcategory of that category.
SPEND_MAP: dict[tuple[str, str], tuple[str, str]] = {
    ("Food", "Daily meals"): ("Food & Drinks", "Daily meals"),
    ("Food", "Drinks"): ("Food & Drinks", "Coffee/Drinks"),
    ("Food", "Others"): ("Food & Drinks", "Eating out"),
    ("Entertainment", "Drinks"): ("Food & Drinks", "Coffee/Drinks"),
    ("Entertainment", "Daily meals"): ("Food & Drinks", "Daily meals"),
    ("Entertainment", "Water"): ("Food & Drinks", "Coffee/Drinks"),
    ("Entertainment", "Movies/Entertainment"): ("Entertainment", "Movies"),
    ("Entertainment", "Personal Hobbies"): ("Entertainment", "Hobbies"),
    ("Entertainment", "Travelling/Trekking"): ("Entertainment", "Hobbies"),
    ("Entertainment", "Shopping"): ("Shopping", "Others"),
    ("Entertainment", "*"): ("Entertainment", "Others"),
    ("Household Expenses", "Rent/Mortgage"): ("Housing & Bills", "Rent"),
    ("Household Expenses", "Electricity"): ("Housing & Bills", "Electricity"),
    ("Household Expenses", "Water"): ("Housing & Bills", "Water"),
    ("Household Expenses", "Drinks"): ("Food & Drinks", "Coffee/Drinks"),
    ("Household Expenses", "Personal Hobbies"): ("Entertainment", "Hobbies"),
    ("Household Expenses", "*"): ("Housing & Bills", "Others"),
    ("Transportation", "Fuel"): ("Transportation", "Fuel"),
    ("Transportation", "Drinks"): ("Food & Drinks", "Coffee/Drinks"),
    ("Transportation", "*"): ("Transportation", "Others"),
    ("Personal Care", "Gym Membership"): ("Personal Care", "Gym"),
    ("Personal Care", "*"): ("Personal Care", "Others"),
    ("Education", "Computer Science Degree"): ("Education", "Degree"),
    ("Education", "Courses/Workshops"): ("Education", "Courses"),
    ("Education", "Tuition"): ("Education", "Tuition"),
    ("Education", "*"): ("Education", "Courses"),
    ("Dating", "Movies/Entertainment"): ("Dating", "Activities"),
    ("Dating", "*"): ("Dating", "Others"),
    ("Give Mom", "Must utilize"): ("Family", "Family extra"),
    ("Give Mom", "*"): ("Family", "Mom allowance"),
    ("Extra F Saves", "Rent/Mortgage"): ("Housing & Bills", "Rent"),
    ("Extra F Saves", "*"): ("Miscellaneous", "Others"),
    ("Miscellaneous", "Shopping"): ("Shopping", "Others"),
    ("Miscellaneous", "Personal Hobbies"): ("Entertainment", "Hobbies"),
    ("Miscellaneous", "Courses/Workshops"): ("Education", "Courses"),
    ("Miscellaneous", "Drinks"): ("Food & Drinks", "Coffee/Drinks"),
    ("Miscellaneous", "Movies/Entertainment"): ("Entertainment", "Movies"),
    ("Miscellaneous", "Rent/Mortgage"): ("Housing & Bills", "Rent"),
    ("Miscellaneous", "*"): ("Miscellaneous", "Others"),
    # Savings & Investing rows that were really purchases.
    ("Savings & Investing", "Personal Hobbies"): ("Entertainment", "Badminton"),
    ("Savings & Investing", "Gym Membership"): ("Personal Care", "Gym"),
    ("Savings & Investing", "Computer Science Degree"): ("Education", "Degree"),
    ("Debt Payments", "Computer Science Degree"): ("Education", "Degree"),
    ("Debt Payments", "Courses/Workshops"): ("Education", "Courses"),
}

# Ver1.1 used a Cake credit line before the SC credit card; those "Credit"
# rows are flagged for review.
SC_CREDIT_START = date(2024, 6, 1)

_FROM_MOM = re.compile(r"\b(me|mẹ|mom|mon|mama\w*)\b", re.I)
_CARD = re.compile(r"credit", re.I)
_CAKE = re.compile(r"cake", re.I)
_MOMO = re.compile(r"momo", re.I)
_FUNDS = re.compile(r"m\w*t\w*al\s*(fund|acc)", re.I)  # "Mutual/Mutal/Muatal funds"
_TRIP = re.compile(r"trek|tour", re.I)
_LOAN_WORDS = re.compile(r"\b(cho|mu[oơ]n|tr[aả]|n[oợ]|tien)\b", re.I)
_PREFIX = re.compile(r"^[^:]*:\s*")  # e.g. "Tour PT: cho GHUY muon"


@dataclass
class Row:
    sheet_row: int
    date: date
    category: str
    sub: str
    type_payment: str
    amount_in: int | None
    amount_out: int | None
    note: str


@dataclass
class Out:
    values: dict = field(default_factory=dict)
    review: list[str] = field(default_factory=list)


def parse_amount(text: str) -> int | None:
    text = (text or "").strip().replace(",", "")
    if not text:
        return None
    text = re.sub(r"^\((.*)\)$", r"-\1", text)
    return abs(int(round(float(text))))


def parse_row(sheet_row: int, header: list[str], cells: list[str]) -> Row | None:
    rec = {h.strip().upper(): (cells[i].strip() if i < len(cells) else "") for i, h in enumerate(header)}
    if not rec.get("DATE"):
        return None
    return Row(
        sheet_row=sheet_row,
        date=datetime.strptime(rec["DATE"], "%m/%d/%Y").date(),
        category=rec.get("CATEGORY", ""),
        sub=rec.get("SUB_CATEGORY", ""),
        type_payment=rec.get("TYPE_PAYMENT", ""),
        amount_in=parse_amount(rec.get("INPUT", "")),
        amount_out=parse_amount(rec.get("OUTPUT", "")),
        note=rec.get("NOTE", ""),
    )


def counterparty_from_note(note: str) -> str:
    name = _LOAN_WORDS.sub(" ", _PREFIX.sub("", note))
    name = re.sub(r"\s+", " ", name).strip(" :-")
    return name.title() if name else ""


def _spend_target(cat: str, sub: str) -> tuple[str, str] | None:
    return SPEND_MAP.get((cat, sub)) or SPEND_MAP.get((cat, "*"))


def convert(r: Row) -> Out:
    o = Out()
    v = o.values
    inflow = r.amount_in is not None and r.amount_out is None
    amount = r.amount_in if inflow else r.amount_out
    funded_extra = r.type_payment == "Extra F Save"
    base_account = ACC_SAVINGS if funded_extra else ACC_EXPENSE
    note = r.note

    def put(tx, cat, sub, account=base_account, **extra):
        v.update(TRANSACTION_TYPE=tx, CATEGORY=cat, SUB_CATEGORY=sub, ACCOUNT=account)
        v.update(extra)

    if amount is None:
        o.review.append("no amount")
        amount = 0

    cat, sub = r.category, r.sub

    # Income ---------------------------------------------------------------
    if cat == "Income":
        put("income", "Income", "Salary" if sub == "Salary" else "Others", ACC_SAVINGS)
        if not inflow:
            o.review.append("Income row recorded as outflow")

    # Loans, credit and repayments ----------------------------------------------
    elif cat == "Lend money":
        cp = counterparty_from_note(note)
        if inflow:
            tx = "loan_repayment_in" if sub == "Pay For" else "loan_received"
            put(tx, "Debt", "Others" if tx == "loan_repayment_in" else "Borrow", COUNTERPARTY=cp)
        else:
            put("loan_given", "Debt", "Lend out", COUNTERPARTY=cp)
        if not cp:
            o.review.append("counterparty unknown")

    elif cat == "Debt Payments" and _spend_target(cat, sub) and not _CARD.search(note) \
            and "reimbursement" not in note.lower():
        tgt = _spend_target(cat, sub)
        put("expense", *tgt)

    elif cat == "Debt Payments":
        if "reimbursement" in note.lower():
            put("refund", "Education", "Courses")
            o.review.append("recorded as outflow; note says company reimbursement")
        elif _CARD.search(note):
            put("credit_payment", "Debt", "Credit Card Bill", COUNTERPARTY="SC Credit")
        elif inflow:
            put("loan_received", "Debt", "Borrow", COUNTERPARTY="Cake")
            o.review.append("assumed Cake loan")
        elif _CAKE.search(note) or sub == "Personal Loans" and r.type_payment != "Payback Momo":
            put("loan_repayment_out", "Debt", "Repay (Bank)", COUNTERPARTY="Cake")
            if not _CAKE.search(note):
                o.review.append("assumed Cake loan repayment")
        elif _MOMO.search(note) or r.type_payment == "Payback Momo" or sub == "Paid Back (Momo, Bank)":
            put("loan_repayment_out", "Debt", "Repay (Momo)", COUNTERPARTY="Momo PayLater",
                TYPE_PAYMENT="momo")
            if not _MOMO.search(note) and r.type_payment != "Payback Momo":
                o.review.append("assumed Momo pay-later repayment")
        else:
            put("loan_given", "Debt", "Lend out")
            o.review.append("unclear debt row")

    elif cat == "Miscellaneous" and sub == "Personal Loans" and inflow:
        put("loan_received", "Debt", "Borrow", COUNTERPARTY="Cake")
        o.review.append("Cake credit line used for laptop")

    # Savings & investing -----------------------------------------------------------
    elif cat == "Savings & Investing" and (sub == "Stocks" or _FUNDS.search(note)):
        put("transfer_out", "Savings & Investing", "Stocks", TO_ACCOUNT=ACC_INVEST)
    elif cat == "Savings & Investing" and sub == "Others" and not note:
        put("transfer_out", "Savings & Investing", "Monthly Transfer", TO_ACCOUNT=ACC_INVEST)
        o.review.append("assumed monthly investment transfer")
    elif cat == "Savings & Investing" and sub == "Others":
        if _TRIP.search(note):
            put("expense", "Entertainment", "Hobbies")
        else:
            put("expense", "Miscellaneous", "Others")
        o.review.append("was under Savings & Investing")

    # Money coming back on a spending category -----------------------------
    elif inflow:
        if _FROM_MOM.search(note):
            put("income", "Income", "From Mom", ACC_SAVINGS)
        elif note.lower() in ("prize", "movies ticket"):
            put("income", "Income", "Others", ACC_SAVINGS)
        else:
            tgt = _spend_target(cat, sub) or ("Miscellaneous", "Others")
            put("refund", *tgt)
            if cat not in ("Household Expenses", "Entertainment"):
                o.review.append("inflow on a spending category")

    # Plain spending --------------------------------------------------------------------
    else:
        tgt = _spend_target(cat, sub)
        if tgt is None:
            tgt = ("Miscellaneous", "Others")
            o.review.append(f"no mapping for {cat} > {sub}")
        put("expense", *tgt)
        if (cat, sub) in {("Food", "Others"), ("Education", "Others")}:
            o.review.append("subcategory guessed")

    # Card purchases and payment methods ------------------------------------------
    if r.type_payment == "Credit" and v["TRANSACTION_TYPE"] == "expense":
        v.update(TRANSACTION_TYPE="credit_purchase", ACCOUNT=ACC_CREDIT, TYPE_PAYMENT="credit_card")
        if r.date < SC_CREDIT_START:
            o.review.append("before SC card: likely Cake credit")
    if r.type_payment == "Payback Momo" and v["TRANSACTION_TYPE"] == "expense":
        v["TYPE_PAYMENT"] = "momo"
    if r.type_payment == "Others" and "unclear" not in " ".join(o.review):
        o.review.append("TYPE_PAYMENT was 'Others'")

    if v["TRANSACTION_TYPE"] in SPEND_TYPES:
        v["SPENDING_TYPE"] = "extra" if funded_extra else "fixed"

    v.update(
        DATE=r.date.isoformat(),
        AMOUNT=amount,
        NOTE=note,
        REGRETTED=sub == "wasteful",
        TXN_ID=f"M{r.date:%Y%m%d}{r.sheet_row:05d}",
        ENTRY_SOURCE="migration",
        NEEDS_REVIEW=bool(o.review),
        MIGRATION_NOTE=(
            f"Ver1.1 row {r.sheet_row}: {cat} > {sub} | {r.type_payment} | "
            f"{'in' if inflow else 'out'}" + (f" | {'; '.join(o.review)}" if o.review else "")
        ),
    )
    return o


def is_zero_amount(r: Row) -> bool:
    """Rows whose only amount is 0 carry no money movement and are dropped."""
    amounts = [a for a in (r.amount_in, r.amount_out) if a is not None]
    return bool(amounts) and all(a == 0 for a in amounts)


def migrate(values: list[list[str]]) -> list[dict]:
    """values: the Ver1.1 tab as returned by the Sheets API (header first)."""
    header, *rows = values
    out = []
    for i, cells in enumerate(rows, start=2):
        r = parse_row(i, header, cells)
        if r is not None and not is_zero_amount(r):
            out.append(convert(r).values)
    return out
