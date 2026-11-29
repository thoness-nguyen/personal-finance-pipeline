// Cloud Run entry point. Telegram POSTs updates to /telegram with our secret token header.
import { createServer } from "node:http";
import { Bot } from "./bot";
import { BigQuery, CloudRunJobs, SheetStore } from "./google";
import { TelegramChat } from "./telegram";

function env(name: string): string {
  const v = process.env[name];
  if (!v || v === "unset") throw new Error(`${name} is not configured`);
  return v;
}

const log = (message: string, extra: Record<string, unknown> = {}) =>
  console.log(JSON.stringify({ severity: extra.severity ?? "INFO", message, ...extra }));

function notConfigured(reason: string): void {
  // Secrets are added after the first deploy (infra/setup_telegram.sh). Stay up so the
  // deploy succeeds, answer 503 until configured.
  log("finbot_not_configured", { severity: "WARNING", reason });
  createServer((req, res) => res.writeHead(req.url === "/healthz" ? 200 : 503).end())
    .listen(Number(process.env.PORT ?? 8080));
}

function main(): void {
  let webhookSecret: string;
  try {
    for (const name of ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "SHEET_ID", "GCP_PROJECT"]) env(name);
    webhookSecret = env("TELEGRAM_WEBHOOK_SECRET");
  } catch (err) {
    notConfigured(String(err));
    return;
  }
  const bot = new Bot({
    store: new SheetStore(env("SHEET_ID")),
    warehouse: new BigQuery(env("GCP_PROJECT"), process.env.BQ_LOCATION ?? "asia-southeast1"),
    jobs: new CloudRunJobs(env("GCP_PROJECT"), process.env.GCP_REGION ?? "asia-southeast1"),
    chat: new TelegramChat(env("TELEGRAM_BOT_TOKEN")),
    ownerId: Number(env("TELEGRAM_CHAT_ID")),
  });
  void bot.refreshCategories();

  const server = createServer((req, res) => {
    if (req.method === "GET" && req.url === "/healthz") {
      res.writeHead(200).end("ok");
      return;
    }
    if (req.method !== "POST" || req.url !== "/telegram"
        || req.headers["x-telegram-bot-api-secret-token"] !== webhookSecret) {
      res.writeHead(404).end();
      return;
    }
    let body = "";
    req.on("data", (chunk) => (body += chunk));
    req.on("end", async () => {
      try {
        await bot.handle(JSON.parse(body));
      } catch (err) {
        log("update_failed", { severity: "ERROR", error: String(err) });
      }
      // Always 200: a failing update must not be retried by Telegram forever.
      res.writeHead(200).end();
    });
  });
  const port = Number(process.env.PORT ?? 8080);
  server.listen(port, () => log("finbot_listening", { port }));
}

main();
