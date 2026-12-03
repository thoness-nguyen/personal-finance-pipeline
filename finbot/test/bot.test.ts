import { test } from "node:test";
import assert from "node:assert/strict";
import { Bot, money, stamp } from "../src/bot";
import { Buttons, Cell, SheetRow } from "../src/ports";

const OWNER = 42;
const NOW = new Date("2026-11-29T15:00:00Z"); // 22:00 ICT

function setup() {
  const sheet = new Map<number, Cell[]>();
  const sent: { text: string; buttons?: Buttons }[] = [];
  const edits: string[] = [];
  const answers: (string | undefined)[] = [];
  const jobs: string[] = [];
  let next = 500;
  const bot = new Bot({
    ownerId: OWNER,
    now: () => NOW,
    random: () => "ABC123",
    store: {
      appendRow: async (v) => { sheet.set(next, v); return next++; },
      rowTxnId: async (r) => String(sheet.get(r)?.[10] ?? ""),
      clearRow: async (r) => { sheet.delete(r); },
      setCell: async (r, col, v) => { const row = sheet.get(r)!; row["ABCDEFGHIJKLMNO".indexOf(col)] = v; },
      rowsOn: async (): Promise<SheetRow[]> => [...sheet.entries()].map(([row, v]) => ({
        row, type: String(v[2]), category: String(v[4]), sub: String(v[5]), amount: Number(v[6]),
        note: String(v[8]), txnId: String(v[10]) })),
      categories: async () => ({ "Food & Drinks": ["Daily meals", "Coffee/Drinks"], Transportation: ["Fuel", "Others"],
        Income: ["Salary"] }),
    },
    warehouse: {
      query: async (sql) => sql.includes("mart_envelope_status_mtd")
        ? [{ category: "Food & Drinks", budgeted: "3500000", spent_mtd: "2408000", pct_used: "0.688",
             safe_to_spend_per_day: "546000", status: "ok" }]
        : [{ income: "39000000", spend: "23610000", fixed_spend: "20000000", extra_spend: "4500000",
             family_spend: "13000000", invested: "0", net_saved: "15390000", savings_rate: "0.39" }],
    },
    jobs: { runPipeline: async () => { jobs.push("run"); } },
    chat: {
      send: async (_c, text, buttons) => { sent.push({ text, buttons }); },
      edit: async (_c, _m, text) => { edits.push(text); },
      answer: async (_id, text) => { answers.push(text); },
    },
  });
  const msg = (text: string, from = OWNER) => bot.handle({ message: { text, chat: { id: from }, from: { id: from } } });
  const press = (data: string, text = sent.at(-1)?.text ?? "") =>
    bot.handle({ callback_query: { id: "cb", data, from: { id: OWNER }, message: { chat: { id: OWNER }, message_id: 7, text } } });
  return { bot, sheet, sent, edits, answers, jobs, msg, press };
}

test("alias entry is saved with one message and shows the envelope", async () => {
  const t = setup();
  await t.msg("35k cf voi Lam");
  assert.deepEqual(t.sheet.get(500), ["2026-11-29", "expense (ACB)", "expense", "fixed", "Food & Drinks",
    "Coffee/Drinks", 35000, "bank_transfer", "voi Lam", false, "T20261129ABC123", "", "", "telegram",
    "2026-11-29 22:00:00"]);
  const reply = t.sent[0];
  assert.match(reply.text, /^✅ 35k · Food & Drinks › Coffee\/Drinks · fixed · 29\/11/);
  assert.match(reply.text, /🟢 Food & Drinks: 2.4M\/3.5M \(69%\)/);
  assert.deepEqual(reply.buttons![0].map((b) => b.data), ["u|500|T20261129ABC123", "t|500|T20261129ABC123|extra"]);
});

test("unknown words ask for category then subcategory", async () => {
  const t = setup();
  await t.bot.refreshCategories();
  await t.msg("500k sua xe @cash");
  assert.match(t.sent[0].text, /which category/);
  const cats = t.sent[0].buttons!.flat().map((b) => b.text);
  assert.deepEqual(cats, ["Food & Drinks", "Transportation", "✖ Cancel"]); // Income not offered
  await t.press("c|ABC123|1");
  assert.match(t.edits[0], /Transportation: which one/);
  await t.press("s|ABC123|1");
  const row = t.sheet.get(500)!;
  assert.deepEqual([row[4], row[5], row[6], row[7], row[8]], ["Transportation", "Others", 500000, "cash", "sua xe"]);
});

test("undo removes only the row it wrote", async () => {
  const t = setup();
  await t.msg("35k cf");
  await t.press("u|500|T20261129ABC123");
  assert.equal(t.sheet.has(500), false);
  assert.equal(t.answers.at(-1), "Removed");

  await t.msg("40k cf");
  t.sheet.get(501)![10] = "SOMETHING_ELSE"; // row edited in the sheet meanwhile
  await t.press("u|501|T20261129ABC123");
  assert.equal(t.sheet.has(501), true);
});

test("toggle fixed/extra updates column D", async () => {
  const t = setup();
  await t.msg("35k cf");
  await t.press("t|500|T20261129ABC123|extra");
  assert.equal(t.sheet.get(500)![3], "extra");
  assert.match(t.edits[0], /· extra ·/);
});

test("income and credit card rows", async () => {
  const t = setup();
  await t.msg("38.2tr luong");
  const inc = t.sheet.get(500)!;
  assert.deepEqual([inc[1], inc[2], inc[3], inc[6]], ["savings (SC Bank)", "income", "", 38200000]);
  await t.msg("300k quan ao @cc #extra");
  const cc = t.sheet.get(501)!;
  assert.deepEqual([cc[1], cc[2], cc[3], cc[7]], ["credit (SC Credit)", "credit_purchase", "extra", "credit_card"]);
});

test("strangers are ignored", async () => {
  const t = setup();
  await t.msg("35k cf", 999);
  assert.equal(t.sheet.size, 0);
  assert.equal(t.sent.length, 0);
});

test("commands", async () => {
  const t = setup();
  await t.msg("35k cf");
  await t.msg("/today");
  assert.match(t.sent.at(-1)!.text, /^Today \(29\/11\): 35k\n• 35k Coffee\/Drinks/);
  await t.msg("/budget");
  assert.match(t.sent.at(-1)!.text, /🟢 Food & Drinks 2.4M\/3.5M \(69%\) · 546k\/day/);
  await t.msg("/month");
  assert.match(t.sent.at(-1)!.text, /Saved 15.4M \(39%\)/);
  await t.msg("/sync");
  assert.deepEqual(t.jobs, ["run"]);
  await t.msg("hello");
  assert.match(t.sent.at(-1)!.text, /didn't understand/);
});

test("helpers", () => {
  assert.equal(money(2_408_000), "2.4M");
  assert.equal(money(13_000_000), "13M");
  assert.equal(stamp(NOW), "2026-11-29 22:00:00");
});

test("a re-delivered update (Telegram retry) is saved and answered once", async () => {
  const t = setup();
  const update = { update_id: 900, message: { text: "40k cafe", chat: { id: OWNER }, from: { id: OWNER } } };
  await Promise.all([t.bot.handle(update), t.bot.handle(update), t.bot.handle(update)]);
  assert.equal(t.sheet.size, 1);
  assert.equal(t.sent.length, 1);
});

test("entries arriving together get separate rows", async () => {
  // A store like the real one: find the next empty row, then write it after a network pause.
  const sheet = new Map<number, Cell[]>();
  let ids = 0;
  const bot = new Bot({
    ownerId: OWNER, now: () => NOW, random: () => `R${ids++}`,
    store: {
      appendRow: async (v) => {
        const row = 500 + sheet.size;
        await new Promise((r) => setTimeout(r, 5));
        if (sheet.has(row)) throw new Error("row taken");
        sheet.set(row, v);
        return row;
      },
      rowTxnId: async () => "", clearRow: async () => {}, setCell: async () => {},
      rowsOn: async () => [], categories: async () => ({}),
    },
    warehouse: { query: async () => [] }, jobs: { runPipeline: async () => {} },
    chat: { send: async () => {}, edit: async () => {}, answer: async () => {} },
  });
  const m = (id: number, text: string) => bot.handle({ update_id: id, message: { text, chat: { id: OWNER }, from: { id: OWNER } } });
  await Promise.all([m(1, "108k an trua"), m(2, "40k cf")]);
  assert.deepEqual([...sheet.values()].map((r) => r[6]).sort(), [108000, 40000].sort());
});

test("a failed save tells the user instead of staying silent", async () => {
  const t = setup();
  const sent: string[] = [];
  const bot = new Bot({
    ownerId: OWNER, now: () => NOW,
    store: { appendRow: async () => { throw new Error("sheets down"); }, rowTxnId: async () => "",
      clearRow: async () => {}, setCell: async () => {}, rowsOn: async () => [], categories: async () => ({}) },
    warehouse: { query: async () => [] }, jobs: { runPipeline: async () => {} },
    chat: { send: async (_c, text) => { sent.push(text); }, edit: async () => {}, answer: async () => {} },
  });
  await assert.rejects(bot.handle({ update_id: 5, message: { text: "35k cf", chat: { id: OWNER }, from: { id: OWNER } } }));
  assert.match(sent[0], /^❌ Not saved: 35k Food & Drinks › Coffee\/Drinks/);
  void t;
});
