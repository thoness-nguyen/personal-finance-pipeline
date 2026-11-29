/**
 * Ver1.1 -> layout v1.3 conversion. Port of finpipe/src/finpipe/migrate_v11.py;
 * both must give identical output (checked by test/parity.test.mjs).
 *
 * migrateVer11() reads the Ver1.1 tab's displayed values and writes the
 * Daily_Expense_Ver1.1_std tab. The Ver1.1 tab itself is never modified.
 */

var MIGRATION_COLUMNS = ['DATE', 'ACCOUNT', 'TRANSACTION_TYPE', 'SPENDING_TYPE', 'CATEGORY',
  'SUB_CATEGORY', 'AMOUNT', 'TYPE_PAYMENT', 'NOTE', 'REGRETTED', 'TXN_ID', 'TO_ACCOUNT',
  'COUNTERPARTY', 'ENTRY_SOURCE', 'UPDATED_AT', 'NEEDS_REVIEW', 'MIGRATION_NOTE'];

var MIG = (function () {
  var ACC_SAVINGS = 'savings (SC Bank)', ACC_EXPENSE = 'expense (ACB)',
    ACC_CREDIT = 'credit (SC Credit)', ACC_INVEST = 'investment (Funds & Stocks)';
  var SPEND_TYPES = { expense: 1, credit_purchase: 1 };

  var SPEND_MAP = {
    'Food|Daily meals': ['Food & Drinks', 'Daily meals'],
    'Food|Drinks': ['Food & Drinks', 'Coffee/Drinks'],
    'Food|Others': ['Food & Drinks', 'Eating out'],
    'Entertainment|Drinks': ['Food & Drinks', 'Coffee/Drinks'],
    'Entertainment|Daily meals': ['Food & Drinks', 'Daily meals'],
    'Entertainment|Water': ['Food & Drinks', 'Coffee/Drinks'],
    'Entertainment|Movies/Entertainment': ['Entertainment', 'Movies'],
    'Entertainment|Personal Hobbies': ['Entertainment', 'Hobbies'],
    'Entertainment|Travelling/Trekking': ['Entertainment', 'Hobbies'],
    'Entertainment|Shopping': ['Shopping', 'Others'],
    'Entertainment|*': ['Entertainment', 'Others'],
    'Household Expenses|Rent/Mortgage': ['Housing & Bills', 'Rent'],
    'Household Expenses|Electricity': ['Housing & Bills', 'Electricity'],
    'Household Expenses|Water': ['Housing & Bills', 'Water'],
    'Household Expenses|Drinks': ['Food & Drinks', 'Coffee/Drinks'],
    'Household Expenses|Personal Hobbies': ['Entertainment', 'Hobbies'],
    'Household Expenses|*': ['Housing & Bills', 'Others'],
    'Transportation|Fuel': ['Transportation', 'Fuel'],
    'Transportation|Drinks': ['Food & Drinks', 'Coffee/Drinks'],
    'Transportation|*': ['Transportation', 'Others'],
    'Personal Care|Gym Membership': ['Personal Care', 'Gym'],
    'Personal Care|*': ['Personal Care', 'Others'],
    'Education|Computer Science Degree': ['Education', 'Degree'],
    'Education|Courses/Workshops': ['Education', 'Courses'],
    'Education|Tuition': ['Education', 'Tuition'],
    'Education|*': ['Education', 'Courses'],
    'Dating|Movies/Entertainment': ['Dating', 'Activities'],
    'Dating|*': ['Dating', 'Others'],
    'Give Mom|Must utilize': ['Family', 'Family extra'],
    'Give Mom|*': ['Family', 'Mom allowance'],
    'Extra F Saves|Rent/Mortgage': ['Housing & Bills', 'Rent'],
    'Extra F Saves|*': ['Miscellaneous', 'Others'],
    'Miscellaneous|Shopping': ['Shopping', 'Others'],
    'Miscellaneous|Personal Hobbies': ['Entertainment', 'Hobbies'],
    'Miscellaneous|Courses/Workshops': ['Education', 'Courses'],
    'Miscellaneous|Drinks': ['Food & Drinks', 'Coffee/Drinks'],
    'Miscellaneous|Movies/Entertainment': ['Entertainment', 'Movies'],
    'Miscellaneous|Rent/Mortgage': ['Housing & Bills', 'Rent'],
    'Miscellaneous|*': ['Miscellaneous', 'Others'],
    'Savings & Investing|Personal Hobbies': ['Entertainment', 'Badminton'],
    'Savings & Investing|Gym Membership': ['Personal Care', 'Gym'],
    'Savings & Investing|Computer Science Degree': ['Education', 'Degree'],
    'Debt Payments|Computer Science Degree': ['Education', 'Degree'],
    'Debt Payments|Courses/Workshops': ['Education', 'Courses']
  };

  // Unicode-aware word boundaries, matching Python's re module.
  var W = '[\\p{L}\\p{N}_]';
  function word(alts) { return new RegExp('(?<!' + W + ')(' + alts + ')(?!' + W + ')', 'iu'); }
  var FROM_MOM = word('me|mẹ|mom|mon|mama' + W + '*');
  var CARD = /credit/i, CAKE = /cake/i, MOMO = /momo/i, TRIP = /trek|tour/i;
  var FUNDS = new RegExp('m' + W + '*t' + W + '*al\\s*(fund|acc)', 'iu');
  var LOAN_WORDS = new RegExp('(?<!' + W + ')(cho|mu[oơ]n|tr[aả]|n[oợ]|tien)(?!' + W + ')', 'giu');
  var PREFIX = /^[^:]*:\s*/;
  var SC_CREDIT_START = '2024-06-01';

  function pad(n, w) { n = String(n); while (n.length < w) n = '0' + n; return n; }

  function parseAmount(text) {
    text = String(text || '').trim().replace(/,/g, '');
    if (!text) return null;
    text = text.replace(/^\((.*)\)$/, '-$1');
    return Math.abs(Math.round(parseFloat(text)));
  }

  function titleCase(s) {
    return s.replace(/\p{L}+/gu, function (w) { return w.charAt(0).toUpperCase() + w.slice(1).toLowerCase(); });
  }

  function counterpartyFromNote(note) {
    var name = note.replace(PREFIX, '').replace(LOAN_WORDS, ' ');
    name = name.replace(/\s+/g, ' ').replace(/^[ :\-]+|[ :\-]+$/g, '');
    return name ? titleCase(name) : '';
  }

  function spendTarget(cat, sub) { return SPEND_MAP[cat + '|' + sub] || SPEND_MAP[cat + '|*'] || null; }

  function parseRow(sheetRow, header, cells) {
    var rec = {};
    header.forEach(function (h, i) { rec[String(h).trim().toUpperCase()] = i < cells.length ? String(cells[i]).trim() : ''; });
    if (!rec.DATE) return null;
    var p = rec.DATE.split('/');
    return {
      sheetRow: sheetRow,
      date: p[2] + '-' + pad(p[0], 2) + '-' + pad(p[1], 2),
      category: rec.CATEGORY || '', sub: rec.SUB_CATEGORY || '', typePayment: rec.TYPE_PAYMENT || '',
      amountIn: parseAmount(rec.INPUT), amountOut: parseAmount(rec.OUTPUT), note: rec.NOTE || ''
    };
  }

  function convert(r) {
    var v = {}, review = [];
    var inflow = r.amountIn !== null && r.amountOut === null;
    var amount = inflow ? r.amountIn : r.amountOut;
    var fundedExtra = r.typePayment === 'Extra F Save';
    var baseAccount = fundedExtra ? ACC_SAVINGS : ACC_EXPENSE;
    var note = r.note, cat = r.category, sub = r.sub;

    function put(tx, c, s, account, extra) {
      v.TRANSACTION_TYPE = tx; v.CATEGORY = c; v.SUB_CATEGORY = s; v.ACCOUNT = account || baseAccount;
      for (var k in (extra || {})) v[k] = extra[k];
    }
    if (amount === null) { review.push('no amount'); amount = 0; }
    var lower = note.toLowerCase();

    if (cat === 'Income') {
      put('income', 'Income', sub === 'Salary' ? 'Salary' : 'Others', ACC_SAVINGS);
      if (!inflow) review.push('Income row recorded as outflow');
    } else if (cat === 'Lend money') {
      var cp = counterpartyFromNote(note);
      if (inflow) {
        var tx = sub === 'Pay For' ? 'loan_repayment_in' : 'loan_received';
        put(tx, 'Debt', tx === 'loan_repayment_in' ? 'Others' : 'Borrow', null, { COUNTERPARTY: cp });
      } else {
        put('loan_given', 'Debt', 'Lend out', null, { COUNTERPARTY: cp });
      }
      if (!cp) review.push('counterparty unknown');
    } else if (cat === 'Debt Payments' && spendTarget(cat, sub) && !CARD.test(note) && lower.indexOf('reimbursement') === -1) {
      var t = spendTarget(cat, sub); put('expense', t[0], t[1]);
    } else if (cat === 'Debt Payments') {
      if (lower.indexOf('reimbursement') !== -1) {
        put('refund', 'Education', 'Courses'); review.push('recorded as outflow; note says company reimbursement');
      } else if (CARD.test(note)) {
        put('credit_payment', 'Debt', 'Credit Card Bill', null, { COUNTERPARTY: 'SC Credit' });
      } else if (inflow) {
        put('loan_received', 'Debt', 'Borrow', null, { COUNTERPARTY: 'Cake' }); review.push('assumed Cake loan');
      } else if (CAKE.test(note) || (sub === 'Personal Loans' && r.typePayment !== 'Payback Momo')) {
        put('loan_repayment_out', 'Debt', 'Repay (Bank)', null, { COUNTERPARTY: 'Cake' });
        if (!CAKE.test(note)) review.push('assumed Cake loan repayment');
      } else if (MOMO.test(note) || r.typePayment === 'Payback Momo' || sub === 'Paid Back (Momo, Bank)') {
        put('loan_repayment_out', 'Debt', 'Repay (Momo)', null, { COUNTERPARTY: 'Momo PayLater', TYPE_PAYMENT: 'momo' });
        if (!MOMO.test(note) && r.typePayment !== 'Payback Momo') review.push('assumed Momo pay-later repayment');
      } else {
        put('loan_given', 'Debt', 'Lend out'); review.push('unclear debt row');
      }
    } else if (cat === 'Miscellaneous' && sub === 'Personal Loans' && inflow) {
      put('loan_received', 'Debt', 'Borrow', null, { COUNTERPARTY: 'Cake' }); review.push('Cake credit line used for laptop');
    } else if (cat === 'Savings & Investing' && (sub === 'Stocks' || FUNDS.test(note))) {
      put('transfer_out', 'Savings & Investing', 'Stocks', null, { TO_ACCOUNT: ACC_INVEST });
    } else if (cat === 'Savings & Investing' && sub === 'Others' && !note) {
      put('transfer_out', 'Savings & Investing', 'Monthly Transfer', null, { TO_ACCOUNT: ACC_INVEST });
      review.push('assumed monthly investment transfer');
    } else if (cat === 'Savings & Investing' && sub === 'Others') {
      if (TRIP.test(note)) put('expense', 'Entertainment', 'Hobbies'); else put('expense', 'Miscellaneous', 'Others');
      review.push('was under Savings & Investing');
    } else if (inflow) {
      if (FROM_MOM.test(note)) {
        put('income', 'Income', 'From Mom', ACC_SAVINGS);
      } else if (lower === 'prize' || lower === 'movies ticket') {
        put('income', 'Income', 'Others', ACC_SAVINGS);
      } else {
        var tg = spendTarget(cat, sub) || ['Miscellaneous', 'Others'];
        put('refund', tg[0], tg[1]);
        if (cat !== 'Household Expenses' && cat !== 'Entertainment') review.push('inflow on a spending category');
      }
    } else {
      var tt = spendTarget(cat, sub);
      if (!tt) { tt = ['Miscellaneous', 'Others']; review.push('no mapping for ' + cat + ' > ' + sub); }
      put('expense', tt[0], tt[1]);
      if ((cat === 'Food' && sub === 'Others') || (cat === 'Education' && sub === 'Others')) review.push('subcategory guessed');
    }

    if (r.typePayment === 'Credit' && v.TRANSACTION_TYPE === 'expense') {
      v.TRANSACTION_TYPE = 'credit_purchase'; v.ACCOUNT = ACC_CREDIT; v.TYPE_PAYMENT = 'credit_card';
      if (r.date < SC_CREDIT_START) review.push('before SC card: likely Cake credit');
    }
    if (r.typePayment === 'Payback Momo' && v.TRANSACTION_TYPE === 'expense') v.TYPE_PAYMENT = 'momo';
    if (r.typePayment === 'Others' && review.join(' ').indexOf('unclear') === -1) review.push("TYPE_PAYMENT was 'Others'");
    if (SPEND_TYPES[v.TRANSACTION_TYPE]) v.SPENDING_TYPE = fundedExtra ? 'extra' : 'fixed';

    v.DATE = r.date; v.AMOUNT = amount; v.NOTE = note; v.REGRETTED = sub === 'wasteful';
    v.TXN_ID = 'M' + r.date.replace(/-/g, '') + pad(r.sheetRow, 5);
    v.ENTRY_SOURCE = 'migration'; v.NEEDS_REVIEW = review.length > 0;
    v.MIGRATION_NOTE = 'Ver1.1 row ' + r.sheetRow + ': ' + cat + ' > ' + sub + ' | ' + r.typePayment + ' | ' +
      (inflow ? 'in' : 'out') + (review.length ? ' | ' + review.join('; ') : '');
    return v;
  }

  /** Rows whose only amount is 0 carry no money movement and are dropped. */
  function isZeroAmount(r) {
    var amounts = [r.amountIn, r.amountOut].filter(function (a) { return a !== null; });
    return amounts.length > 0 && amounts.every(function (a) { return a === 0; });
  }

  function migrateRows(values) {
    var header = values[0], out = [];
    for (var i = 1; i < values.length; i++) {
      var r = parseRow(i + 1, header, values[i] || []);
      if (r && !isZeroAmount(r)) out.push(convert(r));
    }
    return out;
  }

  return { migrateRows: migrateRows, counterpartyFromNote: counterpartyFromNote };
})();

/** Menu action: build the Daily_Expense_Ver1.1_std tab from Daily_Expense_Ver1.1. */
function migrateVer11() {
  var ss = SpreadsheetApp.getActive();
  var src = ss.getSheetByName(CONFIG.TAB_V11);
  var rows = MIG.migrateRows(src.getDataRange().getDisplayValues());
  var grid = [MIGRATION_COLUMNS].concat(rows.map(function (v) {
    return MIGRATION_COLUMNS.map(function (c) { return v[c] === undefined ? '' : v[c]; });
  }));

  var out = ss.getSheetByName(CONFIG.TAB_V11_STD) || ss.insertSheet(CONFIG.TAB_V11_STD);
  out.clear();
  if (out.getMaxRows() < grid.length) out.insertRowsAfter(out.getMaxRows(), grid.length - out.getMaxRows());
  if (out.getMaxColumns() < grid[0].length) out.insertColumnsAfter(out.getMaxColumns(), grid[0].length - out.getMaxColumns());
  // Text columns are formatted as plain text first so notes like "1/2" or "-" stay text.
  out.getRange(2, 1, grid.length - 1, 1).setNumberFormat('@');
  out.getRange(2, 9, grid.length - 1, 1).setNumberFormat('@');
  out.getRange(2, 11, grid.length - 1, 3).setNumberFormat('@');
  out.getRange(2, 17, grid.length - 1, 1).setNumberFormat('@');
  out.getRange(1, 1, grid.length, grid[0].length).setValues(grid);
  out.getRange(2, 7, grid.length - 1, 1).setNumberFormat('#,##0');
  out.getRange(1, 1, 1, grid[0].length).setFontWeight('bold').setBackground('#1F3864').setFontColor('#FFFFFF');
  out.setFrozenRows(1);
  var review = rows.filter(function (v) { return v.NEEDS_REVIEW; }).length;
  SpreadsheetApp.getUi().alert((grid.length - 1) + ' rows written to ' + CONFIG.TAB_V11_STD + '. ' +
    review + ' marked NEEDS_REVIEW = TRUE.');
}

if (typeof module !== 'undefined') module.exports = { MIG: MIG, MIGRATION_COLUMNS: MIGRATION_COLUMNS };
