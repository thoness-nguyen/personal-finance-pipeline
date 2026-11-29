// What the bot needs from the outside world. Real implementations are in google.ts and
// telegram.ts; tests use fakes.
import { Category } from "./catalog";

export type Cell = string | number | boolean;

export interface SheetRow {
  row: number;
  amount: number;
  category: string;
  sub: string;
  type: string;
  note: string;
  txnId: string;
}

export interface Store {
  appendRow(values: Cell[]): Promise<number>; // returns the sheet row number written
  rowTxnId(row: number): Promise<string>;
  clearRow(row: number): Promise<void>;
  setCell(row: number, column: string, value: Cell): Promise<void>;
  rowsOn(dateIso: string): Promise<SheetRow[]>;
  categories(): Promise<Category>;
}

export interface Warehouse {
  query(sql: string): Promise<Record<string, any>[]>;
}

export interface Jobs {
  runPipeline(): Promise<void>;
}

export type Buttons = { text: string; data: string }[][];

export interface Chat {
  send(chatId: number, text: string, buttons?: Buttons): Promise<void>;
  edit(chatId: number, messageId: number, text: string, buttons?: Buttons): Promise<void>;
  answer(callbackId: string, text?: string): Promise<void>;
}
