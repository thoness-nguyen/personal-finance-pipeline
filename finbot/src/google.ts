// Google APIs over REST with Application Default Credentials (the service's identity on Cloud Run).
import { GoogleAuth } from "google-auth-library";
import { Category } from "./catalog";
import { Cell, Jobs, SheetRow, Store, Warehouse } from "./ports";

const auth = new GoogleAuth({
  scopes: ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/cloud-platform"],
});

async function call<T = any>(url: string, method = "GET", data?: unknown): Promise<T> {
  const client = await auth.getClient();
  const res = await client.request<T>({ url, method: method as any, data });
  return res.data;
}

const SHEETS = "https://sheets.googleapis.com/v4/spreadsheets";

/** 1-based row after the last non-empty cell of column A (values from a values.get of A:A). */
export function nextEmptyRow(columnA: unknown[][]): number {
  let last = 0;
  columnA.forEach((r, i) => {
    if (r && r.length && String(r[0]).trim() !== "") last = i + 1;
  });
  return last + 1;
}
/** First row from `start` whose A:I cells are all blank (`block` = values.get of A{start}:I{start+n}). */
export function firstFreeRow(start: number, block: unknown[][]): number {
  for (let i = 0; i < 20; i++) {
    const r = block[i] ?? [];
    if (r.every((v) => String(v ?? "").trim() === "")) return start + i;
  }
  throw new Error(`no free row between ${start} and ${start + 19}`);
}
const SHEETS_EPOCH_MS = Date.UTC(1899, 11, 30);

export class SheetStore implements Store {
  constructor(private sheetId: string, private tab = "Daily_Expense_Ver1.2") {}

  private range(a1: string): string {
    return encodeURIComponent(`'${this.tab}'!${a1}`);
  }

  // Not values.append: Sheets guesses the "table" from any filled cells, and stray cells
  // far below the data (e.g. a category left in column E) made it write to the wrong row
  // and columns. We find the last dated row ourselves and write A:O of the next row.
  async appendRow(values: Cell[]): Promise<number> {
    const col = await call(`${SHEETS}/${this.sheetId}/values/${this.range("A:A")}`);
    const start = nextEmptyRow(col.values ?? []);
    // Skip rows someone is filling in (amount/category typed, date not yet). A row whose only
    // content is a leftover TXN_ID/timestamp (Apps Script stamps a row as soon as you type
    // in it, and keeps the stamp if you delete what you typed) is free to use.
    const block = await call(`${SHEETS}/${this.sheetId}/values/${this.range(`A${start}:I${start + 19}`)}`);
    const row = firstFreeRow(start, block.values ?? []);
    await call(`${SHEETS}/${this.sheetId}/values/${this.range(`A${row}:O${row}`)}?valueInputOption=USER_ENTERED`,
      "PUT", { values: [values] });
    // Read back: if anything else wrote this row at the same moment, fail loudly instead of
    // reporting a save that was overwritten.
    const written = await this.rowTxnId(row);
    if (written !== String(values[10])) throw new Error(`row ${row} now has TXN_ID ${written}, expected ${values[10]}`);
    return row;
  }

  async rowTxnId(row: number): Promise<string> {
    const res = await call(`${SHEETS}/${this.sheetId}/values/${this.range(`K${row}`)}`);
    return String(res.values?.[0]?.[0] ?? "");
  }

  async clearRow(row: number): Promise<void> {
    await call(`${SHEETS}/${this.sheetId}/values/${this.range(`A${row}:O${row}`)}:clear`, "POST", {});
  }

  async setCell(row: number, column: string, value: Cell): Promise<void> {
    await call(`${SHEETS}/${this.sheetId}/values/${this.range(`${column}${row}`)}?valueInputOption=USER_ENTERED`,
      "PUT", { values: [[value]] });
  }

  async rowsOn(dateIso: string): Promise<SheetRow[]> {
    const serial = Math.round((Date.parse(dateIso + "T00:00:00Z") - SHEETS_EPOCH_MS) / 86_400_000);
    const res = await call(`${SHEETS}/${this.sheetId}/values/${this.range("A2:O")}` +
      "?valueRenderOption=UNFORMATTED_VALUE&dateTimeRenderOption=SERIAL_NUMBER");
    const rows: any[][] = res.values ?? [];
    return rows
      .map((r, i) => ({ r, row: i + 2 }))
      .filter(({ r }) => Math.floor(Number(r[0])) === serial && r[6] !== "" && r[6] !== undefined)
      .map(({ r, row }) => ({ row, type: String(r[2] ?? ""), category: String(r[4] ?? ""), sub: String(r[5] ?? ""),
        amount: Number(r[6]), note: String(r[8] ?? ""), txnId: String(r[10] ?? "") }));
  }

  async categories(): Promise<Category> {
    const res = await call(`${SHEETS}/${this.sheetId}/values/${encodeURIComponent("'MASTERLIST'!A2:B")}`);
    const out: Category = {};
    for (const [c, s] of (res.values ?? []) as string[][]) if (c && s) (out[c] ??= []).push(s);
    return out;
  }
}

export class BigQuery implements Warehouse {
  constructor(private project: string, private location: string) {}

  async query(sql: string): Promise<Record<string, any>[]> {
    const res = await call(`https://bigquery.googleapis.com/bigquery/v2/projects/${this.project}/queries`, "POST", {
      query: sql, useLegacySql: false, location: this.location, timeoutMs: 20_000, maximumBytesBilled: "100000000",
    });
    const names: string[] = (res.schema?.fields ?? []).map((f: any) => f.name);
    return (res.rows ?? []).map((r: any) => Object.fromEntries(r.f.map((c: any, i: number) => [names[i], c.v])));
  }
}

export class CloudRunJobs implements Jobs {
  constructor(private project: string, private region: string, private job = "finpipe") {}

  async runPipeline(): Promise<void> {
    await call(`https://run.googleapis.com/v2/projects/${this.project}/locations/${this.region}/jobs/${this.job}:run`,
      "POST", {});
  }
}
