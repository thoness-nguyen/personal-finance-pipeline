import { test } from "node:test";
import assert from "node:assert/strict";
import { parseAmount, parseEntry, normalise } from "../src/parse";

const NOW = new Date("2026-11-29T15:00:00Z"); // 22:00 ICT, 29 Nov

test("amounts", () => {
  assert.equal(parseAmount("35k"), 35_000);
  assert.equal(parseAmount("35"), 35_000);
  assert.equal(parseAmount("35000"), 35_000);
  assert.equal(parseAmount("1tr5"), 1_500_000);
  assert.equal(parseAmount("2tr25"), 2_250_000);
  assert.equal(parseAmount("1.5tr"), 1_500_000);
  assert.equal(parseAmount("1,5m"), 1_500_000);
  assert.equal(parseAmount("38.2tr"), 38_200_000);
  assert.equal(parseAmount("1.200.000"), 1_200_000);
  assert.equal(parseAmount("abc"), null);
});

test("normalise strips Vietnamese accents", () => {
  assert.equal(normalise("Cà phê"), "ca phe");
  assert.equal(normalise("Đi chợ"), "di cho");
});

test("alias with note and flags", () => {
  const d = parseEntry("120 ăn tối với Lam #extra @cash d-1", NOW)!;
  assert.equal(d.amount, 120_000);
  assert.deepEqual(d.target, { category: "Food & Drinks", sub: "Daily meals", type: undefined });
  assert.equal(d.note, "với Lam");
  assert.equal(d.extra, true);
  assert.equal(d.payment, "cash");
  assert.equal(d.date, "2026-11-28");
});

test("longest alias wins and income alias", () => {
  assert.equal(parseEntry("2tr tien nha", NOW)!.target!.sub, "Rent");
  assert.equal(parseEntry("38.2tr luong", NOW)!.target!.type, "income");
});

test("unknown words keep the text for the category prompt", () => {
  const d = parseEntry("500k sua xe", NOW)!;
  assert.equal(d.target, undefined);
  assert.equal(d.note, "sua xe");
});

test("day/month date, credit card flag, bad input", () => {
  const d = parseEntry("300k quan ao 15/11 @cc", NOW)!;
  assert.equal(d.date, "2026-11-15");
  assert.equal(d.account, "credit");
  assert.equal(parseEntry("hello", NOW), null);
});
