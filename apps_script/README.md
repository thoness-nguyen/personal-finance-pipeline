# Apps Script for the budget sheet

Bound script for the Google Sheet. It sets up layout v1.3, keeps `TXN_ID` /
`UPDATED_AT` filled, drives the subcategory dropdown, and converts the Ver1.1 tab.
See `docs/technical-design.md` section 5.

| File | Purpose |
|---|---|
| `Config.js` | Tab names, column positions, account list |
| `Triggers.js` | `onOpen` (Finance menu), `onEdit` (stamps TXN_ID, ENTRY_SOURCE, UPDATED_AT; narrows SUB_CATEGORY) |
| `Dropdowns.js` | Dependent SUB_CATEGORY dropdown from MASTERLIST A:B |
| `Setup.js` | `setupV13()`: headers, TXN_ID backfill, account dropdowns, `refund` type, Sinking_Funds and Settings tabs |
| `Migrate.js` | `migrateVer11()`: Ver1.1 -> `Daily_Expense_Ver1.1_std`. Port of `finpipe/src/finpipe/migrate_v11.py` |

## Install (about 5 minutes)

1. Open the sheet, then **Extensions > Apps Script**.
2. For each `.js` file here, add a script file with the same name (without `.js`;
   the editor shows them as `.gs`) and paste its content. Order does not matter.
3. **Project Settings > Show "appsscript.json"**, then paste `appsscript.json`.
4. Save, reload the sheet. A **Finance** menu appears.
5. **Finance > 1. Set up layout v1.3**. Google asks for permission the first time
   (the script only touches this spreadsheet).
6. **Finance > 2. Convert Ver1.1 to new layout**. Review rows where
   `NEEDS_REVIEW = TRUE` in `Daily_Expense_Ver1.1_std`.

Both menu actions are safe to run again: setup skips what exists, and the
conversion rebuilds the `_std` tab from scratch. The original tabs are not changed.

Alternatively, with [clasp](https://github.com/google/clasp): `clasp clone <scriptId>` into
this folder and `clasp push`.

## IDs

| Prefix | Source | Format |
|---|---|---|
| `T…` existing row | `setupV13` backfill | `T` + yyyymmdd + 5-digit row number |
| `T…` new row | `onEdit` | `T` + yyyymmdd + 6 random characters |
| `M…` | Ver1.1 conversion | `M` + yyyymmdd + 5-digit Ver1.1 row number |

Never edit a `TXN_ID`: the pipeline uses it to apply edits and deletions.

## Tests

`node --test apps_script/test/parity.test.mjs` checks `Migrate.js` against the
Python reference output for a synthetic sample.
