// Quick-entry grammar:  <amount> [words...] [#extra] [#regret] [@cash|@momo|@cc|@sc] [d-1|hqua|dd/mm]
//   35k cf                 -> 35,000  Food & Drinks > Coffee/Drinks
//   1tr5 quan ao #extra    -> 1,500,000 Shopping > Clothes, extra
//   120 an toi voi Lam d-1 -> 120,000 Daily meals, note "voi Lam", yesterday
import { ALIASES, AliasTarget } from "./catalog";

export interface Draft {
  amount: number;
  date: string; // yyyy-mm-dd (ICT)
  target?: AliasTarget;
  words: string; // what was typed after the amount (for the category prompt)
  note: string;
  extra: boolean;
  regret: boolean;
  payment: "bank_transfer" | "cash" | "momo" | "credit_card";
  account?: "savings" | "credit";
}

export function normalise(s: string): string {
  return s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D")
    .toLowerCase()
    .trim();
}

/** "35k" 35000, "1tr5" 1500000, "1.5tr" / "1,5tr" / "1.5m" 1500000, "35" 35000 (bare numbers < 1000 are thousands). */
export function parseAmount(token: string): number | null {
  const t = normalise(token).replace(/^\+/, "");
  let m = t.match(/^(\d+)(tr|m|t)(\d{1,3})$/); // 1tr5 = 1.5M, 2tr25 = 2.25M
  if (m) return Number(m[1]) * 1_000_000 + Number(m[3].padEnd(3, "0")) * 1_000;
  m = t.match(/^(\d+(?:[.,]\d+)?)(k|nghin|tr|trieu|m|t)?$/);
  if (!m) {
    const plain = t.replace(/[.,](?=\d{3}(\D|$))/g, "");
    return /^\d+$/.test(plain) ? Number(plain) : null;
  }
  const n = Number(m[1].replace(",", "."));
  const unit = m[2];
  if (unit === "k" || unit === "nghin") return Math.round(n * 1_000);
  if (unit) return Math.round(n * 1_000_000);
  return n < 1000 ? Math.round(n * 1_000) : Math.round(n);
}

export function ictToday(now = new Date()): string {
  return new Date(now.getTime() + 7 * 3600_000).toISOString().slice(0, 10);
}

function shiftDays(iso: string, days: number): string {
  const d = new Date(iso + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export function parseEntry(text: string, now = new Date()): Draft | null {
  const tokens = text.trim().split(/\s+/);
  if (!tokens.length) return null;
  const amount = parseAmount(tokens[0]);
  if (!amount || amount <= 0) return null;

  const today = ictToday(now);
  const draft: Draft = { amount, date: today, words: "", note: "", extra: false, regret: false, payment: "bank_transfer" };
  const rest: string[] = [];
  for (const tok of tokens.slice(1)) {
    const n = normalise(tok);
    if (n === "#extra") draft.extra = true;
    else if (n === "#regret") draft.regret = true;
    else if (n === "@cash") draft.payment = "cash";
    else if (n === "@momo") draft.payment = "momo";
    else if (n === "@cc") { draft.payment = "credit_card"; draft.account = "credit"; }
    else if (n === "@sc") draft.account = "savings";
    else if (n === "d-1" || n === "hqua" || n === "homqua") draft.date = shiftDays(today, -1);
    else if (/^d-\d$/.test(n)) draft.date = shiftDays(today, -Number(n.slice(2)));
    else if (/^\d{1,2}\/\d{1,2}$/.test(n)) {
      const [d, m] = n.split("/").map(Number); // Vietnamese order: day/month
      const year = Number(today.slice(0, 4));
      const iso = `${year}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      draft.date = iso > today ? `${year - 1}${iso.slice(4)}` : iso;
    } else rest.push(tok);
  }
  draft.words = rest.join(" ");

  // Longest alias match (up to 3 words) at the start of the remaining words.
  for (let len = Math.min(3, rest.length); len >= 1; len--) {
    const key = normalise(rest.slice(0, len).join(" "));
    if (ALIASES[key]) {
      draft.target = ALIASES[key];
      draft.note = rest.slice(len).join(" ");
      return draft;
    }
  }
  draft.note = draft.words;
  return draft;
}
