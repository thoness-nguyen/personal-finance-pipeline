import { test } from "node:test";
import assert from "node:assert/strict";
import { nextEmptyRow } from "../src/google";

test("next row follows the last dated row, ignoring blanks below", () => {
  // header, 3 data rows, then rows that only have other columns filled (returned as [] for A:A)
  assert.equal(nextEmptyRow([["DATE"], ["11/27/2026"], ["11/28/2026"], ["11/28/2026"], [], [""], []]), 5);
  assert.equal(nextEmptyRow([["DATE"]]), 2);
  assert.equal(nextEmptyRow([]), 1);
});
