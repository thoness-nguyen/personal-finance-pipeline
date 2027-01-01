// Run: node --test apps_script/test/subscriptions.test.mjs
// Runs the real Apps Script files against a small in-memory spreadsheet.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const load = (f) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
const SUBS = [['ChatGPT GO', 132000, 'Housing & Bills', 'Others', true],
  ['Icloud Storage', 89000, 'Housing & Bills', 'Others', true]];
const pad = (r) => [...r, ...Array(15 - r.length).fill('')];

function sheet(rows) {
  return {
    rows,
    getMaxRows: () => rows.length,
    getLastRow: () => rows.length,
    insertRowAfter: (n) => rows.splice(n, 0, pad([])),
    getRange: (r, c, n = 1, w = 1) => ({
      getValues: () => rows.slice(r - 1, r - 1 + n).map((x) => x.slice(c - 1, c - 1 + w)),
      setValues: (v) => v.forEach((x, i) => {
        assert.ok(rows[r - 1 + i], 'write outside the grid');
        rows[r - 1 + i].splice(c - 1, w, ...x);
      }),
      setDataValidation() {}, clearDataValidations() {},
    }),
  };
}

function run(expenseRows, { now = '2027-02-01T06:10:00+07:00', subs = SUBS } = {}) {
  const expense = sheet([pad(['DATE']), ...expenseRows.map(pad)]);
  const tabs = {
    'Daily_Expense_Ver1.2': expense,
    Subscriptions: sheet([['NAME'], ...subs.map((s) => [...s])]),
    MASTERLIST: sheet([['CATEGORY', 'SUB_CATEGORY'], ['Housing & Bills', 'Others']]),
  };
  const RealDate = Date;
  class FakeDate extends RealDate {
    constructor(...a) { a.length ? super(...a) : super(now); }
  }
  const rule = { requireValueInList: () => rule, setAllowInvalid: () => rule, build: () => rule };
  const ctx = vm.createContext({
    Date: FakeDate,
    LockService: { getDocumentLock: () => ({ waitLock() {}, releaseLock() {} }) },
    SpreadsheetApp: {
      getActive: () => ({ getSheetByName: (n) => tabs[n], getSpreadsheetTimeZone: () => 'Asia/Bangkok' }),
      newDataValidation: () => rule, flush() {},
    },
    Utilities: {
      formatDate: (d, tz, f) => {
        const iso = new RealDate(d.getTime() + 7 * 3600e3).toISOString();
        return f === 'yyyy-MM' ? iso.slice(0, 7) : iso.slice(0, 10).replace(/-/g, '');
      },
    },
  });
  for (const f of ['Config.js', 'Triggers.js', 'Dropdowns.js', 'Subscriptions.js']) vm.runInContext(load(f), ctx);
  const added = () => [...ctx.logSubscriptions()];
  // Sheets turns the ISO text into a date; do the same so a second run sees it.
  const settle = () => expense.rows.forEach((r) => {
    if (/^\d{4}-\d\d-\d\d$/.test(r[0])) r[0] = new RealDate(`${r[0]}T00:00:00+07:00`);
  });
  return { added, settle, rows: expense.rows };
}
const bought = (day, note, type = 'credit_purchase') =>
  [new Date(`${day}T00:00:00+07:00`), 'credit (SC Credit)', type, 'fixed', 'Housing & Bills', 'Others', 1, 'credit_card', note];
const blank = () => ['', '', '', '', '', '', '', '', '', false];

test('logs both on the 1st, in the next free rows, and only once', () => {
  const s = run([bought('2027-01-01', 'ChatGPT GO'), blank(), blank(), blank()]);
  assert.deepEqual(s.added(), ['ChatGPT GO', 'Icloud Storage']);
  const [a, b] = [s.rows[2], s.rows[3]];
  assert.deepEqual(a.slice(0, 10), ['2027-02-01', 'credit (SC Credit)', 'credit_purchase', 'fixed',
    'Housing & Bills', 'Others', 132000, 'credit_card', 'ChatGPT GO', false]);
  assert.equal(b[6], 89000);
  assert.match(a[10], /^T20270201[A-Z2-9]{6}$/);
  assert.notEqual(a[10], b[10]);
  assert.equal(a[13], 'auto');
  s.settle();
  assert.deepEqual(s.added(), []);
});

test('a late run still dates rows and IDs on the 1st', () => {
  const s = run([blank(), blank()], { now: '2027-01-02T09:00:00+07:00' });
  s.added();
  assert.equal(s.rows[1][0], '2027-01-01');
  assert.match(s.rows[1][10], /^T20270101/);
});

test('skips one entered by hand, ignoring case, and inactive ones', () => {
  const s = run([bought('2027-02-01', 'chatgpt go '), blank(), blank()]);
  assert.deepEqual(s.added(), ['Icloud Storage']);
  const off = run([blank()], { subs: [[...SUBS[0].slice(0, 4), false]] });
  assert.deepEqual(off.added(), []);
});

test('does not overwrite a half-typed row, and grows a full sheet', () => {
  const s = run([bought('2027-01-31', 'x'), ['', '', '', '', 'Shopping', '', 5]]);
  s.added();
  assert.equal(s.rows[2][4], 'Shopping');
  assert.equal(s.rows[3][8], 'ChatGPT GO');
  assert.equal(s.rows[4][8], 'Icloud Storage');
});
