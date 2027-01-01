/**
 * Sheet layout v1.3 (docs/technical-design.md, section 5).
 * Keep in sync with finpipe/src/finpipe/layout.py.
 */
var CONFIG = {
  TAB_EXPENSE: 'Daily_Expense_Ver1.2',
  TAB_V11: 'Daily_Expense_Ver1.1',
  TAB_V11_STD: 'Daily_Expense_Ver1.1_std',
  TAB_MASTER: 'MASTERLIST',
  TAB_SINKING: 'Sinking_Funds',
  TAB_SETTINGS: 'Settings',
  TAB_SUBSCRIPTIONS: 'Subscriptions',

  // 1-based column numbers in the expense tab.
  COL: {
    DATE: 1, ACCOUNT: 2, TRANSACTION_TYPE: 3, SPENDING_TYPE: 4, CATEGORY: 5, SUB_CATEGORY: 6,
    AMOUNT: 7, TYPE_PAYMENT: 8, NOTE: 9, REGRETTED: 10, TXN_ID: 11, TO_ACCOUNT: 12,
    COUNTERPARTY: 13, ENTRY_SOURCE: 14, UPDATED_AT: 15
  },
  NEW_HEADERS: ['TXN_ID', 'TO_ACCOUNT', 'COUNTERPARTY', 'ENTRY_SOURCE', 'UPDATED_AT'],

  ACCOUNTS: ['savings (SC Bank)', 'expense (ACB)', 'credit (SC Credit)', 'investment (Funds & Stocks)',
    'education (Sacombank)']
};
