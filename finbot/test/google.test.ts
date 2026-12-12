import { test } from "node:test";
import assert from "node:assert/strict";
import { firstFreeRow, nextEmptyRow } from "../src/google";

test("next row follows the last dated row, ignoring blanks below", () => {
  // header, 3 data rows, then rows that only have other columns filled (returned as [] for A:A)
  assert.equal(nextEmptyRow([["DATE"], ["11/27/2026"], ["11/28/2026"], ["11/28/2026"], [], [""], []]), 5);
  assert.equal(nextEmptyRow([["DATE"]]), 2);
  assert.equal(nextEmptyRow([]), 1);
});

test("a row with only a leftover TXN_ID is reused; a half-typed row is skipped", () => {
  // values.get A:I drops trailing blanks: a stub row (ID only in K) comes back as [] here.
  assert.equal(firstFreeRow(534, []), 534);
  assert.equal(firstFreeRow(534, [[]]), 534);
  assert.equal(firstFreeRow(534, [["", "", "", "", "Food & Drinks", "", "50000"], []]), 535);
  assert.throws(() => firstFreeRow(10, Array(20).fill(["x"])));
});
