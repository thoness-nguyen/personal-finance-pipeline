import { ACC_CREDIT, ACC_EXPENSE, ACC_SAVINGS, CATEGORIES, Category } from "./catalog";
import { Draft, ictToday, parseEntry } from "./parse";
import { Buttons, Cell, Chat, Jobs, Store, Warehouse } from "./ports";

export interface Deps {
  store: Store;
  warehouse: Warehouse;
  jobs: Jobs;
  chat: Chat;
  ownerId: number;
  now?: () => Date;
  random?: () => string;
}

export function money(v: number): string {
  const n = Math.round(v || 0);
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
  if (Math.abs(n) >= 1_000) return `${Math.floor(n / 1_000)}k`;
  return String(n);
}

const ICON: Record<string, string> = { over: "🔴", warn: "🟠", projected_over: "🟡", ok: "🟢", no_budget: "⚪" };

export const HELP = [
  "Send an expense like:",
  "  35k cf            coffee",
  "  120 an toi d-1    dinner yesterday",
  "  1tr5 quan ao #extra",
  "  300k shopee @cc   on the credit card",
  "  38.2tr luong      salary",
  "Unknown words: I'll ask for the category.",
  "Flags: #extra #regret @cash @momo @cc @sc, dates d-1 / hqua / 15/11",
  "",
  "/today  what you logged today",
  "/budget envelopes this month (as of last night)",
  "/month  this month's totals",
  "/sync   refresh the numbers now (~3 min)",
].join("\n");

interface Pending {
  draft: Draft;
  category?: string;
  created: number;
}

export class Bot {
  private pending = new Map<string, Pending>();
  private seen = new Set<number>(); // update_ids already taken (Telegram re-delivers slow ones)
  private queue: Promise<void> = Promise.resolve();
  private catalog: Category = CATEGORIES;
  private now: () => Date;
  private random: () => string;

  constructor(private d: Deps) {
    this.now = d.now ?? (() => new Date());
    this.random = d.random ?? (() => Math.random().toString(36).slice(2, 8).toUpperCase());
  }

  async refreshCategories(): Promise<void> {
    try {
      const cats = await this.d.store.categories();
      const expenseOnly = Object.fromEntries(
        Object.entries(cats).filter(([c]) => !["Income", "Debt", "Savings & Investing"].includes(c)),
      );
      if (Object.keys(expenseOnly).length) this.catalog = expenseOnly;
    } catch {
      /* keep defaults */
    }
  }

  /**
   * Handle one Telegram update. Messages from anyone but the owner are ignored.
   * Updates run one at a time: two saves in parallel would both pick the same "next empty
   * row" and overwrite each other. A re-delivered update_id is dropped, so a slow reply that
   * makes Telegram retry does not save or answer twice.
   */
  handle(update: any): Promise<void> {
    const id = update?.update_id;
    if (typeof id === "number") {
      if (this.seen.has(id)) return Promise.resolve();
      this.seen.add(id);
      if (this.seen.size > 1000) this.seen.delete(this.seen.values().next().value!);
    }
    const run = this.queue.then(() => this.process(update));
    this.queue = run.catch(() => undefined);
    return run;
  }

  private async process(update: any): Promise<void> {
    const msg = update.message;
    const cb = update.callback_query;
    const fromId = msg?.from?.id ?? cb?.from?.id;
    if (fromId !== this.d.ownerId) return;
    if (msg?.text) return this.onText(msg.chat.id, msg.text);
    if (cb) return this.onButton(cb);
  }

  private async onText(chatId: number, text: string): Promise<void> {
    const cmd = text.trim().split(/\s+/)[0].toLowerCase().replace(/@.*$/, "");
    if (cmd === "/start" || cmd === "/help") return this.d.chat.send(chatId, HELP);
    if (cmd === "/today") return this.today(chatId);
    if (cmd === "/budget") return this.budget(chatId);
    if (cmd === "/month") return this.month(chatId);
    if (cmd === "/sync") {
      await this.d.jobs.runPipeline();
      return this.d.chat.send(chatId, "🔄 Refresh started. Numbers and the digest update in about 3 minutes.");
    }

    const draft = parseEntry(text, this.now());
    if (!draft) return this.d.chat.send(chatId, "I didn't understand that.\n\n" + HELP);
    if (draft.target) return this.save(chatId, draft, draft.target.category, draft.target.sub);

    const id = this.random();
    this.pending.set(id, { draft, created: Date.now() });
    this.gc();
    const cats = Object.keys(this.catalog);
    return this.d.chat.send(chatId, `${money(draft.amount)} "${draft.words}": which category?`,
      grid(cats.map((c, i) => ({ text: c, data: `c|${id}|${i}` })), 2, id));
  }

  private async onButton(cb: any): Promise<void> {
    const chatId: number = cb.message.chat.id;
    const msgId: number = cb.message.message_id;
    const [kind, a, b, c] = String(cb.data).split("|");

    if (kind === "x") { // cancel a pending entry
      this.pending.delete(a);
      await this.d.chat.answer(cb.id);
      return this.d.chat.edit(chatId, msgId, "Cancelled.");
    }
    if (kind === "c" || kind === "s") {
      const p = this.pending.get(a);
      if (!p) {
        await this.d.chat.answer(cb.id, "This entry expired, please send it again.");
        return;
      }
      await this.d.chat.answer(cb.id);
      if (kind === "c") {
        p.category = Object.keys(this.catalog)[Number(b)];
        const subs = this.catalog[p.category] ?? ["Others"];
        return this.d.chat.edit(chatId, msgId, `${money(p.draft.amount)} › ${p.category}: which one?`,
          grid(subs.map((s, i) => ({ text: s, data: `s|${a}|${i}` })), 2, a));
      }
      const sub = (this.catalog[p.category!] ?? ["Others"])[Number(b)];
      this.pending.delete(a);
      await this.d.chat.edit(chatId, msgId, `${money(p.draft.amount)} › ${p.category} › ${sub}`);
      return this.save(chatId, p.draft, p.category!, sub);
    }
    if (kind === "u") { // undo: a=row, b=txn
      const ok = (await this.d.store.rowTxnId(Number(a))) === b;
      if (ok) await this.d.store.clearRow(Number(a));
      await this.d.chat.answer(cb.id, ok ? "Removed" : "Row changed in the sheet; not removed");
      if (ok) return this.d.chat.edit(chatId, msgId, `↩️ Removed (${b}).`);
      return;
    }
    if (kind === "t") { // toggle fixed/extra: a=row, b=txn, c=new value
      const ok = (await this.d.store.rowTxnId(Number(a))) === b;
      if (ok) {
        await this.d.store.setCell(Number(a), "D", c);
        await this.d.store.setCell(Number(a), "O", stamp(this.now()));
      }
      await this.d.chat.answer(cb.id, ok ? `Now ${c}` : "Row changed in the sheet; not updated");
      if (ok) {
        const next = c === "extra" ? "fixed" : "extra";
        return this.d.chat.edit(chatId, msgId, `${cb.message.text.replace(/· (fixed|extra) ·/, `· ${c} ·`)}`,
          [[{ text: "↩️ Undo", data: `u|${a}|${b}` }, { text: `Make ${next}`, data: `t|${a}|${b}|${next}` }]]);
      }
    }
  }

  async save(chatId: number, d: Draft, category: string, sub: string): Promise<void> {
    const income = category === "Income";
    const credit = d.account === "credit";
    const type = income ? "income" : credit ? "credit_purchase" : "expense";
    const account = income || d.account === "savings" ? ACC_SAVINGS : credit ? ACC_CREDIT : ACC_EXPENSE;
    const spending = income ? "" : d.extra ? "extra" : "fixed";
    const txnId = `T${d.date.replace(/-/g, "")}${this.random()}`;
    const note = /^[=+\-@]/.test(d.note) ? `'${d.note}` : d.note;
    const row: Cell[] = [d.date, account, type, spending, category, sub, d.amount, d.payment, note,
      d.regret, txnId, "", "", "telegram", stamp(this.now())];
    let sheetRow: number;
    try {
      sheetRow = await this.d.store.appendRow(row);
    } catch (err) {
      await this.d.chat.send(chatId, `❌ Not saved: ${money(d.amount)} ${category} › ${sub}. Please send it again.`);
      throw err;
    }

    const [, m, day] = d.date.split("-");
    let text = `✅ ${money(d.amount)} · ${category} › ${sub} · ${spending || "income"} · ${day}/${m}` +
      (d.note ? `\n📝 ${d.note}` : "");
    const env = await this.envelope(category);
    if (env) text += `\n${env} (as of last night, before this entry)`;
    const buttons: Buttons = [[{ text: "↩️ Undo", data: `u|${sheetRow}|${txnId}` }]];
    if (!income) buttons[0].push({ text: `Make ${spending === "extra" ? "fixed" : "extra"}`,
      data: `t|${sheetRow}|${txnId}|${spending === "extra" ? "fixed" : "extra"}` });
    return this.d.chat.send(chatId, text, buttons);
  }

  private async envelope(category: string): Promise<string | null> {
    try {
      const rows = await this.d.warehouse.query(
        `select category, budgeted, spent_mtd, pct_used, status from marts.mart_envelope_status_mtd ` +
        `where category = '${category.replace(/'/g, "\\'")}'`);
      const e = rows[0];
      if (!e || !Number(e.budgeted)) return null;
      return `${ICON[e.status] ?? ""} ${category}: ${money(Number(e.spent_mtd))}/${money(Number(e.budgeted))} ` +
        `(${Math.round(Number(e.pct_used) * 100)}%)`;
    } catch {
      return null;
    }
  }

  private async today(chatId: number): Promise<void> {
    const date = ictToday(this.now());
    const rows = (await this.d.store.rowsOn(date)).filter((r) => r.type !== "income");
    if (!rows.length) return this.d.chat.send(chatId, "Nothing logged today yet.");
    const total = rows.reduce((s, r) => s + (r.type === "refund" ? -r.amount : r.amount), 0);
    const lines = rows.map((r) => `• ${money(r.amount)} ${r.sub || r.category}${r.note ? ` (${r.note})` : ""}`);
    return this.d.chat.send(chatId, `Today (${date.slice(8)}/${date.slice(5, 7)}): ${money(total)}\n${lines.join("\n")}`);
  }

  private async budget(chatId: number): Promise<void> {
    const rows = await this.d.warehouse.query(
      "select category, budgeted, spent_mtd, pct_used, safe_to_spend_per_day, status " +
      "from marts.mart_envelope_status_mtd order by pct_used desc");
    const lines = rows.filter((e) => Number(e.budgeted)).map((e) =>
      `${ICON[e.status] ?? ""} ${e.category} ${money(Number(e.spent_mtd))}/${money(Number(e.budgeted))} ` +
      `(${Math.round(Number(e.pct_used) * 100)}%)` +
      (Number(e.safe_to_spend_per_day) > 0 ? ` · ${money(Number(e.safe_to_spend_per_day))}/day` : ""));
    const none = rows.filter((e) => !Number(e.budgeted) && Number(e.spent_mtd));
    if (none.length) lines.push("No envelope: " + none.map((e) => `${e.category} ${money(Number(e.spent_mtd))}`).join(", "));
    return this.d.chat.send(chatId, `Envelopes (as of last night)\n${lines.join("\n") || "No budget data yet."}`);
  }

  private async month(chatId: number): Promise<void> {
    const [m] = await this.d.warehouse.query(
      "select * from marts.mart_monthly_summary " +
      "where month_start = date_trunc(current_date('Asia/Ho_Chi_Minh'), month)");
    if (!m) return this.d.chat.send(chatId, "No data for this month yet.");
    const rate = m.savings_rate === null || m.savings_rate === undefined ? "–" : `${Math.round(Number(m.savings_rate) * 100)}%`;
    return this.d.chat.send(chatId, [
      "This month (as of last night)",
      `Income ${money(Number(m.income))}`,
      `Spent ${money(Number(m.spend))} (fixed ${money(Number(m.fixed_spend))}, extra ${money(Number(m.extra_spend))})`,
      `Family ${money(Number(m.family_spend))} · invested ${money(Number(m.invested))}`,
      `Saved ${money(Number(m.net_saved))} (${rate})`,
    ].join("\n"));
  }

  private gc(): void {
    const cutoff = Date.now() - 30 * 60_000;
    for (const [k, v] of this.pending) if (v.created < cutoff) this.pending.delete(k);
  }
}

function grid(items: { text: string; data: string }[], perRow: number, pendingId: string): Buttons {
  const rows: Buttons = [];
  for (let i = 0; i < items.length; i += perRow) rows.push(items.slice(i, i + perRow));
  rows.push([{ text: "✖ Cancel", data: `x|${pendingId}` }]);
  return rows;
}

/** "yyyy-mm-dd hh:mm:ss" in ICT, which the sheet parses as a date-time. */
export function stamp(now: Date): string {
  return new Date(now.getTime() + 7 * 3600_000).toISOString().slice(0, 19).replace("T", " ");
}
