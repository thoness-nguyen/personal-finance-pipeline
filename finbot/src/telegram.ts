import { Buttons, Chat } from "./ports";

export class TelegramChat implements Chat {
  constructor(private token: string) {}

  private async api(method: string, body: unknown): Promise<any> {
    const res = await fetch(`https://api.telegram.org/bot${this.token}/${method}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
    const json: any = await res.json();
    if (!json.ok) throw new Error(`telegram ${method}: ${json.description}`);
    return json.result;
  }

  private markup(buttons?: Buttons) {
    return buttons
      ? { inline_keyboard: buttons.map((row) => row.map((b) => ({ text: b.text, callback_data: b.data }))) }
      : undefined;
  }

  async send(chatId: number, text: string, buttons?: Buttons): Promise<void> {
    await this.api("sendMessage", { chat_id: chatId, text, reply_markup: this.markup(buttons) });
  }

  async edit(chatId: number, messageId: number, text: string, buttons?: Buttons): Promise<void> {
    await this.api("editMessageText", { chat_id: chatId, message_id: messageId, text, reply_markup: this.markup(buttons) });
  }

  async answer(callbackId: string, text?: string): Promise<void> {
    await this.api("answerCallbackQuery", { callback_query_id: callbackId, text });
  }
}
