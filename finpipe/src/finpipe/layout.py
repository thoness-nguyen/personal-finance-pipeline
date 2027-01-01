"""Sheet layout v1.3 for the Daily_Expense tab (docs/technical-design.md section 5.1)."""

COLUMNS = [
    "DATE", "ACCOUNT", "TRANSACTION_TYPE", "SPENDING_TYPE", "CATEGORY", "SUB_CATEGORY",
    "AMOUNT", "TYPE_PAYMENT", "NOTE", "REGRETTED", "TXN_ID", "TO_ACCOUNT",
    "COUNTERPARTY", "ENTRY_SOURCE", "UPDATED_AT",
]

ACC_SAVINGS = "savings (SC Bank)"
ACC_EXPENSE = "expense (ACB)"
ACC_CREDIT = "credit (SC Credit)"
ACC_INVEST = "investment (Funds & Stocks)"
ACC_EDUCATION = "education (Sacombank)"  # tuition money set aside

# Transaction types that count toward category spend, and the ones that need
# SPENDING_TYPE (fixed/extra). `refund` reduces spend in its category.
SPEND_TYPES = {"expense", "credit_purchase"}
TRANSACTION_TYPES = {
    "income", "expense", "refund", "transfer_out", "transfer_in", "credit_purchase",
    "credit_payment", "loan_given", "loan_received", "loan_repayment_in",
    "loan_repayment_out",
}
