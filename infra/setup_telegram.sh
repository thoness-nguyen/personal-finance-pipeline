#!/usr/bin/env bash
# One-time Telegram setup, run by the owner in Cloud Shell after `bash infra/bootstrap.sh`
# and after the finbot image is deployed. Safe to re-run (e.g. to rotate the token).
#
# 1. Create a bot: in Telegram talk to @BotFather, send /newbot, copy the token.
# 2. bash infra/setup_telegram.sh
#
# The token is read with a hidden prompt and goes straight into Secret Manager.
set -euo pipefail

PROJECT="${PROJECT:-budget-manage-1}"
REGION="${REGION:-asia-southeast1}"
gcloud config set project "${PROJECT}" >/dev/null

read -r -s -p "Paste the bot token from @BotFather (hidden): " TOKEN; echo
API="https://api.telegram.org/bot${TOKEN}"
BOT_NAME="$(curl -fsS "${API}/getMe" | python3 -c 'import json,sys; print(json.load(sys.stdin)["result"]["username"])')" \
  || { echo "That token was rejected by Telegram."; exit 1; }
echo "==> Bot: @${BOT_NAME}"

# getUpdates only works while no webhook is set.
curl -fsS "${API}/deleteWebhook" >/dev/null
echo "Open https://t.me/${BOT_NAME} in Telegram, press Start (or send 'hi'), then press Enter here."
read -r _
CHAT_ID="$(curl -fsS "${API}/getUpdates" | python3 -c '
import json, sys
ids = [u["message"]["chat"]["id"] for u in json.load(sys.stdin)["result"]
       if "message" in u and u["message"]["chat"]["type"] == "private"]
print(ids[-1] if ids else "")')"
[[ -n "${CHAT_ID}" ]] || { echo "No message found. Send the bot a message and re-run."; exit 1; }
echo "==> Your chat id: ${CHAT_ID}"

WEBHOOK_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
add_version() { printf '%s' "$2" | gcloud secrets versions add "$1" --data-file=- >/dev/null; }
add_version telegram-bot-token "${TOKEN}"
add_version telegram-chat-id "${CHAT_ID}"
add_version telegram-webhook-secret "${WEBHOOK_SECRET}"
echo "==> Secrets stored in Secret Manager"

# New revision so the service reads the new secret versions.
gcloud run services update finbot --region "${REGION}" \
  --update-labels "secrets-updated=$(date +%s)" --quiet >/dev/null
URL="$(gcloud run services describe finbot --region "${REGION}" --format='value(status.url)')"
IMAGE="$(gcloud run services describe finbot --region "${REGION}" \
  --format='value(spec.template.spec.containers[0].image)')"
if [[ "${IMAGE}" == *"cloudrun/container/hello"* ]]; then
  echo "NOTE: finbot still runs the placeholder image. Run the 'Deploy finbot' workflow, then re-run this script."
fi

curl -fsS "${API}/setWebhook" \
  --data-urlencode "url=${URL}/telegram" \
  --data-urlencode "secret_token=${WEBHOOK_SECRET}" \
  --data-urlencode 'allowed_updates=["message","callback_query"]' >/dev/null
curl -fsS "${API}/setMyCommands" -H 'content-type: application/json' -d '{"commands":[
  {"command":"today","description":"What I logged today"},
  {"command":"budget","description":"Envelopes this month"},
  {"command":"month","description":"This month totals"},
  {"command":"sync","description":"Refresh numbers now"},
  {"command":"help","description":"How to log an expense"}]}' >/dev/null
curl -fsS "${API}/sendMessage" --data-urlencode "chat_id=${CHAT_ID}" \
  --data-urlencode "text=✅ Connected. Try: 35k cf   (or /help)" >/dev/null
echo "==> Webhook set to ${URL}/telegram. Check Telegram for a test message."
