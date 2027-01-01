"""Data contracts for each sheet tab (docs/technical-design.md sections 5.1 and 6.2).

A contract turns raw cell values into typed rows and reports issues:
  - severity "error": the row is rejected (not loaded)
  - severity "warn":  the row is loaded and the issue is reported
Rows that are blank in every key column are skipped silently (template rows).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from finpipe.layout import ACC_CREDIT, ACC_EDUCATION, ACC_EXPENSE, ACC_INVEST, ACC_SAVINGS, SPEND_TYPES, TRANSACTION_TYPES

SHEETS_EPOCH = datetime(1899, 12, 30)
ACCOUNTS = {ACC_SAVINGS, ACC_EXPENSE, ACC_CREDIT, ACC_INVEST, ACC_EDUCATION}
SPENDING_TYPES = {"fixed", "extra"}
PAYMENT_TYPES = {"cash", "bank_transfer", "credit_card", "momo"}
LOAN_TYPES = {"loan_given", "loan_received", "loan_repayment_in", "loan_repayment_out"}


class ContractError(Exception):
    """The tab cannot be processed at all (e.g. a required header is missing)."""


@dataclass
class Issue:
    sheet_row: int
    severity: str
    rule: str
    message: str
    txn_id: str = ""


@dataclass
class Result:
    rows: list[dict] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    skipped_blank: int = 0

    @property
    def rejected(self) -> int:
        return len({i.sheet_row for i in self.issues if i.severity == "error"})


# ---------------------------------------------------------------- cell parsers


class CellError(ValueError):
    pass


def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def parse_str(v):
    if _blank(v):
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def parse_int(v):
    if _blank(v):
        return None
    if isinstance(v, bool):
        raise CellError(f"expected a number, got {v!r}")
    if isinstance(v, (int, float)):
        if float(v) != int(v):
            raise CellError(f"expected a whole number, got {v!r}")
        return int(v)
    s = str(v).replace(",", "").strip()
    if not re.fullmatch(r"-?\d+(\.0+)?", s):
        raise CellError(f"expected a whole number, got {v!r}")
    return int(float(s))


def parse_float(v):
    if _blank(v):
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    try:
        return float(str(v).replace(",", ""))
    except ValueError as exc:
        raise CellError(f"expected a number, got {v!r}") from exc


def parse_date(v):
    if _blank(v):
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return (SHEETS_EPOCH + timedelta(days=int(v))).date()
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise CellError(f"expected a date, got {v!r}")


def parse_timestamp(v, tz_offset_hours: int = 7):
    """Sheet serial date-time in the sheet's time zone (ICT) -> UTC datetime."""
    if _blank(v):
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        local = SHEETS_EPOCH + timedelta(days=float(v))
        return (local - timedelta(hours=tz_offset_hours)).replace(tzinfo=timezone.utc)
    raise CellError(f"expected a date-time, got {v!r}")


def parse_bool(v):
    if _blank(v):
        return False
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    raise CellError(f"expected TRUE/FALSE, got {v!r}")


PARSERS = {"str": parse_str, "int": parse_int, "float": parse_float, "date": parse_date,
           "timestamp": parse_timestamp, "bool": parse_bool}


@dataclass(frozen=True)
class Col:
    name: str
    type: str = "str"
    required: bool = False


@dataclass(frozen=True)
class Contract:
    name: str
    columns: tuple[Col, ...]
    key_columns: tuple[str, ...]          # all blank -> skip the row
    optional_headers: tuple[str, ...] = ()  # may be absent from the sheet

    def schema(self) -> list[tuple[str, str]]:
        return [(c.name.lower(), c.type) for c in self.columns]


# ---------------------------------------------------------------- contracts

_EXPENSE_COLS = (
    Col("DATE", "date", True), Col("ACCOUNT", "str", True), Col("TRANSACTION_TYPE", "str", True),
    Col("SPENDING_TYPE"), Col("CATEGORY"), Col("SUB_CATEGORY"), Col("AMOUNT", "int", True),
    Col("TYPE_PAYMENT"), Col("NOTE"), Col("REGRETTED", "bool"), Col("TXN_ID", "str", True),
    Col("TO_ACCOUNT"), Col("COUNTERPARTY"), Col("ENTRY_SOURCE"), Col("UPDATED_AT", "timestamp"),
)

CONTRACTS = {
    "expense": Contract("expense", _EXPENSE_COLS, ("DATE", "AMOUNT")),
    "expense_migrated": Contract(
        "expense_migrated",
        _EXPENSE_COLS + (Col("NEEDS_REVIEW", "bool"), Col("MIGRATION_NOTE")),
        ("DATE", "AMOUNT"),
    ),
    "masterlist": Contract("masterlist", (Col("CATEGORY", "str", True), Col("SUBCATEGORIES", "str", True)),
                           ("CATEGORY", "SUBCATEGORIES")),
    "monthly_plans": Contract("monthly_plans", (Col("YEAR", "int", True), Col("MONTH", "int", True),
                              Col("FIXED_BUDGET", "int"), Col("SAVINGS_TARGET", "int"), Col("NOTE")),
                              ("YEAR", "MONTH")),
    "plan_items": Contract("plan_items", (Col("YEAR", "int", True), Col("MONTH", "int", True),
                           Col("CATEGORY", "str", True), Col("BUDGETED", "int"), Col("NOTE")),
                           ("YEAR", "MONTH", "CATEGORY")),
    "sinking_funds": Contract("sinking_funds", (
        Col("FUND", "str", True), Col("PAYMENT_AMOUNT", "float"), Col("CURRENCY"), Col("FX_RATE_TO_VND", "float"),
        Col("PAYMENTS_LEFT", "float"), Col("MONTHS_BETWEEN_PAYMENTS", "float"), Col("TOTAL_VND", "float"),
        Col("MONTHLY_CONTRIBUTION_VND", "float"), Col("NEXT_DUE_DATE", "date"), Col("ACTIVE", "bool"),
        Col("NOTE")), ("FUND",)),
    "settings": Contract("settings", (Col("KEY", "str", True), Col("VALUE", "str"), Col("NOTE")), ("KEY",)),
}


def _header_map(header: list, contract: Contract) -> dict[str, int]:
    norm = {}
    for i, h in enumerate(header):
        key = re.sub(r"[^A-Z0-9_]", "", str(h).strip().upper().replace(" ", "_"))
        norm.setdefault(key, i)
    # Ver1.2 history: the regret column used to be called "REGRETTED?" (normalized above).
    missing = [c.name for c in contract.columns if c.name not in norm and c.name not in contract.optional_headers]
    if missing:
        raise ContractError(f"{contract.name}: missing header(s) {missing}")
    return norm


def apply(contract: Contract, values: list[list], context: dict | None = None) -> Result:
    """Validate raw rows (header first) and return typed rows plus issues."""
    if not values:
        raise ContractError(f"{contract.name}: tab is empty")
    header, *rows = values
    hmap = _header_map(header, contract)
    res = Result()

    for offset, cells in enumerate(rows):
        sheet_row = offset + 2
        cell = lambda name: cells[hmap[name]] if name in hmap and hmap[name] < len(cells) else None  # noqa: E731
        if all(_blank(cell(k)) for k in contract.key_columns):
            res.skipped_blank += 1
            continue

        row, issues = {"sheet_row": sheet_row}, []
        for col in contract.columns:
            raw = cell(col.name)
            try:
                value = PARSERS[col.type](raw)
            except CellError as exc:
                issues.append(Issue(sheet_row, "error", f"type_{col.name.lower()}", str(exc)))
                value = None
            if value is None and col.required and not any(i.rule == f"type_{col.name.lower()}" for i in issues):
                issues.append(Issue(sheet_row, "error", f"required_{col.name.lower()}", f"{col.name} is empty"))
            row[col.name.lower()] = value

        if contract.name.startswith("expense"):
            issues += _expense_rules(row, context or {})
        txn = row.get("txn_id") or ""
        for i in issues:
            i.txn_id = txn
        res.issues += issues
        if not any(i.severity == "error" for i in issues):
            res.rows.append(row)

    if contract.name.startswith("expense"):
        _duplicate_ids(res)
    return res


def _expense_rules(r: dict, context: dict) -> list[Issue]:
    out: list[Issue] = []
    n = r["sheet_row"]

    def err(rule, msg):
        out.append(Issue(n, "error", rule, msg))

    def warn(rule, msg):
        out.append(Issue(n, "warn", rule, msg))

    tx, acc, pay, spend = r.get("transaction_type"), r.get("account"), r.get("type_payment"), r.get("spending_type")
    if tx and tx not in TRANSACTION_TYPES:
        err("enum_transaction_type", f"unknown TRANSACTION_TYPE {tx!r}")
    if acc and acc not in ACCOUNTS:
        err("enum_account", f"unknown ACCOUNT {acc!r}")
    if r.get("amount") is not None and r["amount"] <= 0:
        err("amount_positive", "AMOUNT must be greater than 0")
    if pay and pay not in PAYMENT_TYPES:
        warn("enum_type_payment", f"unknown TYPE_PAYMENT {pay!r}")
    if spend and spend not in SPENDING_TYPES:
        warn("enum_spending_type", f"unknown SPENDING_TYPE {spend!r}")

    if tx in SPEND_TYPES and not spend:
        warn("spending_type_required", "SPENDING_TYPE (fixed/extra) is required for spending")
    if tx and tx not in SPEND_TYPES and spend:
        warn("spending_type_not_applicable", f"SPENDING_TYPE should be blank for {tx}")
    if tx == "credit_purchase" and (acc != ACC_CREDIT or pay not in (None, "credit_card")):
        warn("credit_purchase_account", "credit_purchase should use the credit account and credit_card")
    if tx == "transfer_out" and not r.get("to_account"):
        warn("transfer_to_account", "transfer_out needs TO_ACCOUNT")
    if tx in LOAN_TYPES and not r.get("counterparty"):
        warn("loan_counterparty", f"{tx} needs COUNTERPARTY")
    if r.get("sub_category") == "Others" and not r.get("note"):
        warn("others_needs_note", "SUB_CATEGORY 'Others' needs a NOTE")

    pairs = context.get("category_pairs")
    if pairs and r.get("category") and tx not in ("transfer_out", "transfer_in"):
        if (r["category"], r.get("sub_category")) not in pairs:
            warn("category_pair", f"{r['category']} > {r.get('sub_category')} is not in MASTERLIST")
    return out


def _duplicate_ids(res: Result) -> None:
    seen: dict[str, int] = {}
    dup_rows = set()
    for row in res.rows:
        t = row.get("txn_id")
        if t in seen:
            dup_rows |= {seen[t], row["sheet_row"]}
        else:
            seen[t] = row["sheet_row"]
    if not dup_rows:
        return
    for row in res.rows:
        if row["sheet_row"] in dup_rows:
            res.issues.append(Issue(row["sheet_row"], "error", "unique_txn_id",
                                    f"TXN_ID {row['txn_id']} appears more than once", row["txn_id"]))
    res.rows = [r for r in res.rows if r["sheet_row"] not in dup_rows]
