/**
 * One-time, idempotent setup of layout v1.3. Safe to run more than once.
 */
function setupV13() {
  var ss = SpreadsheetApp.getActive();
  var sheet = ss.getSheetByName(CONFIG.TAB_EXPENSE);
  var C = CONFIG.COL;

  // Headers: rename REGRETTED? and add the new columns with the header style of J1.
  sheet.getRange(1, C.REGRETTED).setValue('REGRETTED');
  sheet.getRange(1, C.TXN_ID, 1, CONFIG.NEW_HEADERS.length).setValues([CONFIG.NEW_HEADERS]);
  sheet.getRange(1, C.REGRETTED).copyTo(sheet.getRange(1, C.TXN_ID, 1, CONFIG.NEW_HEADERS.length),
    SpreadsheetApp.CopyPasteType.PASTE_FORMAT, false);

  // Backfill TXN_ID ("T" + date + 5-digit row) and ENTRY_SOURCE on existing rows.
  var last = sheet.getLastRow();
  if (last >= 2) {
    var data = sheet.getRange(2, 1, last - 1, C.UPDATED_AT).getValues();
    var tz = ss.getSpreadsheetTimeZone();
    var ids = [], sources = [];
    data.forEach(function (r, i) {
      var dated = r[C.DATE - 1] instanceof Date;
      ids.push([r[C.TXN_ID - 1] || (dated ? 'T' + Utilities.formatDate(r[C.DATE - 1], tz, 'yyyyMMdd') +
        ('0000' + (i + 2)).slice(-5) : '')]);
      sources.push([r[C.ENTRY_SOURCE - 1] || (dated ? 'sheet' : '')]);
    });
    sheet.getRange(2, C.TXN_ID, ids.length, 1).setValues(ids);
    sheet.getRange(2, C.ENTRY_SOURCE, sources.length, 1).setValues(sources);
  }
  sheet.getRange(2, C.UPDATED_AT, sheet.getMaxRows() - 1, 1).setNumberFormat('yyyy-mm-dd hh:mm');

  // Account dropdowns, now including the investment account.
  var accounts = SpreadsheetApp.newDataValidation().requireValueInList(CONFIG.ACCOUNTS, true)
    .setAllowInvalid(false).build();
  var rows = sheet.getMaxRows() - 1;
  sheet.getRange(2, C.ACCOUNT, rows, 1).setDataValidation(accounts);
  sheet.getRange(2, C.TO_ACCOUNT, rows, 1).setDataValidation(accounts);

  addRefundType_(ss);
  createSinkingFunds_(ss);
  createSettings_(ss);
  applySubcategoryDropdowns();
  SpreadsheetApp.getUi().alert('Layout v1.3 is set up.');
}

/** Puts "refund" into the txn_type_list named range (first empty cell, else extend it). */
function addRefundType_(ss) {
  var range = ss.getRangeByName('txn_type_list');
  var values = range.getValues().map(function (r) { return r[0]; });
  if (values.indexOf('refund') !== -1) return;
  var empty = values.indexOf('');
  if (empty !== -1) {
    range.getCell(empty + 1, 1).setValue('refund');
  } else {
    var sheet = range.getSheet();
    sheet.getRange(range.getLastRow() + 1, range.getColumn()).setValue('refund');
    ss.setNamedRange('txn_type_list',
      sheet.getRange(range.getRow(), range.getColumn(), range.getNumRows() + 1, 1));
  }
}

function styleHeader_(sheet, width) {
  sheet.getRange(1, 1, 1, width).setFontWeight('bold').setBackground('#1F3864').setFontColor('#FFFFFF');
  sheet.setFrozenRows(1);
  sheet.autoResizeColumns(1, width);
}

function createSinkingFunds_(ss) {
  if (ss.getSheetByName(CONFIG.TAB_SINKING)) return;
  var sh = ss.insertSheet(CONFIG.TAB_SINKING);
  var rows = [
    ['FUND', 'PAYMENT_AMOUNT', 'CURRENCY', 'FX_RATE_TO_VND', 'PAYMENTS_LEFT', 'MONTHS_BETWEEN_PAYMENTS',
      'TOTAL_VND', 'MONTHLY_CONTRIBUTION_VND', 'NEXT_DUE_DATE', 'ACTIVE', 'NOTE'],
    ['Education - Degree', 720, 'USD', 26000, 4, 2.5, '=B2*D2*E2', '=IF(F2=0,0,B2*D2/F2)', '', true,
      'Source: owner, 2026-11-28. FX rate is an estimate; update it.'],
    ['Emergency Fund', '', 'VND', 1, 1, 12, '=B3*D3*E3', '=IF(F3=0,0,B3*D3/F3)', '', true,
      'Target to be set by the owner (suggested: 3 months of essential spending).']
  ];
  sh.getRange(1, 1, rows.length, rows[0].length).setValues(rows);
  sh.getRange('B2:B').setNumberFormat('#,##0');
  sh.getRange('D2:D').setNumberFormat('#,##0');
  sh.getRange('G2:H').setNumberFormat('#,##0');
  sh.getRange('I2:I').setNumberFormat('yyyy-mm-dd');
  sh.getRange('J2:J').insertCheckboxes();
  sh.getRange('B2:F3').setFontColor('#0000FF');  // inputs
  sh.getRange('I2:I3').setBackground('#FFFF00'); // owner to fill in
  sh.getRange('B3').setBackground('#FFFF00');
  styleHeader_(sh, rows[0].length);
}

function createSettings_(ss) {
  if (ss.getSheetByName(CONFIG.TAB_SETTINGS)) return;
  var sh = ss.insertSheet(CONFIG.TAB_SETTINGS);
  var rows = [
    ['KEY', 'VALUE', 'NOTE'],
    ['family_monthly_budget', 19000000, 'Monthly amount for Mom (18-20M). Source: owner, 2026-11-28.'],
    ['base_salary', 38200000, 'Income above this in a month counts as bonus. Source: salary row 2026-11-01.'],
    ['bonus_savings_pct', 0.5, 'Share of each bonus to move to savings.'],
    ['envelope_alert_pcts', '80,100', 'Telegram alert when an envelope passes these % of budget.'],
    ['digest_time_ict', '21:30', 'Daily Telegram summary time.'],
    ['pipeline_run_time_ict', '22:00', 'Daily pipeline run time.']
  ];
  sh.getRange('B5:B7').setNumberFormat('@STRING@');  // keep "80,100" and times as text
  sh.getRange(1, 1, rows.length, 3).setValues(rows);
  sh.getRange('B2:B3').setNumberFormat('#,##0');
  sh.getRange('B4').setNumberFormat('0%');
  sh.getRange('B2:B7').setFontColor('#0000FF');
  styleHeader_(sh, 3);
}
