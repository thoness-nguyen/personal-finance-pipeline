/**
 * Logs monthly subscriptions paid by credit card, dated the 1st of the month.
 * What to log is listed in the Subscriptions tab (NAME, AMOUNT, ..., ACTIVE).
 */

/** Finance menu: create the tab and the monthly trigger, then log this month. Safe to run again. */
function setupSubscriptions() {
  createSubscriptions_(SpreadsheetApp.getActive());
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'logSubscriptions') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('logSubscriptions').timeBased().onMonthDay(1).atHour(6).create();
  var added = logSubscriptions();
  SpreadsheetApp.getUi().alert('Subscriptions will be logged on the 1st of each month. ' +
    (added.length ? 'Added for this month: ' + added.join(', ') + '.' : 'Nothing to add for this month.'));
}

/** Runs from the monthly trigger. Skips a subscription already logged this month. Returns names added. */
function logSubscriptions() {
  var lock = LockService.getDocumentLock();
  lock.waitLock(30000);
  try {
    var ss = SpreadsheetApp.getActive();
    var tab = ss.getSheetByName(CONFIG.TAB_SUBSCRIPTIONS);
    if (!tab) throw new Error('Missing tab ' + CONFIG.TAB_SUBSCRIPTIONS + ': run Finance > Set up monthly subscriptions');
    if (tab.getLastRow() < 2) return [];
    var sheet = ss.getSheetByName(CONFIG.TAB_EXPENSE);
    var C = CONFIG.COL;
    var now = new Date();
    var tz = CONFIG_TZ_();
    var month = Utilities.formatDate(now, tz, 'yyyy-MM');
    var data = sheet.getRange(1, 1, sheet.getMaxRows(), C.NOTE).getValues();
    var subs = tab.getRange(2, 1, tab.getLastRow() - 1, 5).getValues();
    var due = dueSubscriptions_(subs, data, function (d) { return Utilities.formatDate(d, tz, 'yyyy-MM'); }, month);
    var map = subcategoryMap_();

    due.forEach(function (s) {
      var row = nextFreeRow_(data);
      if (row > data.length) {
        sheet.insertRowAfter(data.length);
      }
      // The date is ISO text, which Sheets parses itself, so time zones cannot shift the day.
      var values = [month + '-01', 'credit (SC Credit)', 'credit_purchase', 'fixed', s.category, s.sub,
        s.amount, 'credit_card', s.name, false, newTxnId(now).replace(/^T\d{8}/, 'T' + month.replace('-', '') + '01'),
        '', '', 'auto', now];
      setSubcategoryRule_(sheet, row, s.category, map);
      sheet.getRange(row, 1, 1, values.length).setValues([values]);
      data[row - 1] = values.slice(0, C.NOTE);
    });
    return due.map(function (s) { return s.name; });
  } finally {
    SpreadsheetApp.flush();
    lock.releaseLock();
  }
}

/** Active subscriptions with no credit purchase of the same name (NOTE) in `month` (yyyy-MM). */
function dueSubscriptions_(subs, data, monthOf, month) {
  var key = function (v) { return String(v).trim().toLowerCase().replace(/\s+/g, ' '); };
  var C = CONFIG.COL;
  var logged = {};
  data.forEach(function (r) {
    var d = r[C.DATE - 1];
    if (Object.prototype.toString.call(d) !== '[object Date]' || monthOf(d) !== month) return;
    if (r[C.TRANSACTION_TYPE - 1] === 'credit_purchase') logged[key(r[C.NOTE - 1])] = true;
  });
  return subs.filter(function (s) {
    if (!key(s[0]) || s[4] !== true || !(Number(s[1]) > 0) || logged[key(s[0])]) return false;
    logged[key(s[0])] = true;
    return true;
  }).map(function (s) {
    return { name: String(s[0]).trim(), amount: Number(s[1]), category: s[2], sub: s[3] };
  });
}

/** 1-based first row after the last dated row whose A:I cells are blank (same rule as finbot). */
function nextFreeRow_(data) {
  var row = data.length;
  while (row > 0 && data[row - 1][0] === '') row--;
  while (row < data.length && data[row].some(function (v) { return v !== ''; })) row++;
  return row + 1;
}

function createSubscriptions_(ss) {
  if (ss.getSheetByName(CONFIG.TAB_SUBSCRIPTIONS)) return;
  var sh = ss.insertSheet(CONFIG.TAB_SUBSCRIPTIONS);
  var rows = [
    ['NAME', 'AMOUNT', 'CATEGORY', 'SUB_CATEGORY', 'ACTIVE'],
    ['ChatGPT GO', 132000, 'Housing & Bills', 'Others', true],
    ['Icloud Storage', 89000, 'Housing & Bills', 'Others', true]
  ];
  sh.getRange('E2:E20').insertCheckboxes();
  sh.getRange(1, 1, rows.length, 5).setValues(rows);
  sh.getRange('B2:B').setNumberFormat('#,##0');
  sh.getRange('B2:B3').setFontColor('#0000FF');
  styleHeader_(sh, 5);
}
