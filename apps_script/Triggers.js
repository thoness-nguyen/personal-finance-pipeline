/**
 * Simple triggers. onEdit stamps TXN_ID / ENTRY_SOURCE / UPDATED_AT on rows of the
 * expense tab and narrows the SUB_CATEGORY dropdown when CATEGORY changes.
 */

function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Finance')
    .addItem('1. Set up layout v1.3', 'setupV13')
    .addItem('2. Convert Ver1.1 to new layout', 'migrateVer11')
    .addItem('Set up monthly subscriptions', 'setupSubscriptions')
    .addItem('Refresh subcategory dropdowns', 'applySubcategoryDropdowns')
    .addToUi();
}

function onEdit(e) {
  var sheet = e.range.getSheet();
  if (sheet.getName() !== CONFIG.TAB_EXPENSE) return;
  var first = Math.max(e.range.getRow(), 2);
  var last = e.range.getLastRow();
  if (last < first) return;

  var C = CONFIG.COL;
  var n = last - first + 1;
  var rows = sheet.getRange(first, 1, n, C.UPDATED_AT).getValues();
  var now = new Date();
  var stamped = rows.map(function (r) {
    var hasData = r[C.DATE - 1] !== '' || r[C.AMOUNT - 1] !== '';
    if (!hasData) return [r[C.TXN_ID - 1], r[C.ENTRY_SOURCE - 1], r[C.UPDATED_AT - 1]];
    return [
      r[C.TXN_ID - 1] || newTxnId(r[C.DATE - 1] || now),
      r[C.ENTRY_SOURCE - 1] || 'sheet',
      now
    ];
  });
  // TXN_ID (K) and ENTRY_SOURCE/UPDATED_AT (N:O) are written separately so
  // TO_ACCOUNT and COUNTERPARTY (L:M) are never touched.
  sheet.getRange(first, C.TXN_ID, n, 1).setValues(stamped.map(function (s) { return [s[0]]; }));
  sheet.getRange(first, C.ENTRY_SOURCE, n, 2).setValues(stamped.map(function (s) { return [s[1], s[2]]; }));

  if (e.range.getColumn() <= C.CATEGORY && e.range.getLastColumn() >= C.CATEGORY) {
    var map = subcategoryMap_();
    rows.forEach(function (r, i) { setSubcategoryRule_(sheet, first + i, r[C.CATEGORY - 1], map); });
  }
}

/** "T" + yyyyMMdd + 6 random chars. Backfilled rows use a 5-digit row number instead. */
function newTxnId(date) {
  var chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  var s = '';
  for (var i = 0; i < 6; i++) s += chars.charAt(Math.floor(Math.random() * chars.length));
  return 'T' + Utilities.formatDate(new Date(date), CONFIG_TZ_(), 'yyyyMMdd') + s;
}

function CONFIG_TZ_() {
  return SpreadsheetApp.getActive().getSpreadsheetTimeZone();
}
