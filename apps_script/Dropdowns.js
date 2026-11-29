/**
 * Dependent dropdown for SUB_CATEGORY driven by MASTERLIST columns A (category)
 * and B (subcategory). Replaces the per-row helper tab DEPENDENT-DROPDOWN.
 */

function subcategoryMap_() {
  var master = SpreadsheetApp.getActive().getSheetByName(CONFIG.TAB_MASTER);
  var values = master.getRange(2, 1, master.getLastRow() - 1, 2).getValues();
  var map = {};
  values.forEach(function (r) {
    if (!r[0] || !r[1]) return;
    (map[r[0]] = map[r[0]] || []).push(r[1]);
  });
  return map;
}

function setSubcategoryRule_(sheet, row, category, map) {
  var cell = sheet.getRange(row, CONFIG.COL.SUB_CATEGORY);
  var list = map[category];
  if (!list) { cell.clearDataValidations(); return; }
  cell.setDataValidation(
    SpreadsheetApp.newDataValidation().requireValueInList(list, true).setAllowInvalid(false).build()
  );
}

/** One-off: set the SUB_CATEGORY dropdown on every existing row. */
function applySubcategoryDropdowns() {
  var sheet = SpreadsheetApp.getActive().getSheetByName(CONFIG.TAB_EXPENSE);
  var last = sheet.getLastRow();
  if (last < 2) return;
  var cats = sheet.getRange(2, CONFIG.COL.CATEGORY, last - 1, 1).getValues();
  var map = subcategoryMap_();
  // Build all rules in memory and write once.
  var rules = cats.map(function (c) {
    var list = map[c[0]];
    return [list ? SpreadsheetApp.newDataValidation().requireValueInList(list, true)
      .setAllowInvalid(false).build() : null];
  });
  sheet.getRange(2, CONFIG.COL.SUB_CATEGORY, rules.length, 1).setDataValidations(rules);
}
