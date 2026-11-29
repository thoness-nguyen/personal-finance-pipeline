#!/usr/bin/env bash
# One-time Google sign-in setup for the dashboard, run by the owner in Cloud Shell after
# `bash infra/bootstrap.sh` and the "Deploy dashboard" workflow. Safe to re-run.
set -euo pipefail

PROJECT="${PROJECT:-budget-manage-1}"
REGION="${REGION:-asia-southeast1}"
gcloud config set project "${PROJECT}" >/dev/null

URL="$(gcloud run services describe dashboard --region "${REGION}" --format='value(status.url)')"
REDIRECT="${URL}/oauth2callback"

cat <<MSG

Create a Google sign-in client (about 3 minutes, once):

 1. Open https://console.cloud.google.com/auth/overview?project=${PROJECT}
    If asked, "Get started": App name "Finance dashboard", your email as support
    and contact email, Audience "External", agree, Create.
 2. Audience → Test users → Add users → your Google account email → Save.
    (The app stays in "Testing"; only test users can sign in.)
 3. Clients → Create client → Application type "Web application", name "dashboard".
    Authorized redirect URIs → Add URI:
       ${REDIRECT}
    Create. Keep the dialog with the Client ID and Client secret open.

MSG
read -r -p "Client ID: " CLIENT_ID
read -r -s -p "Client secret (hidden): " CLIENT_SECRET; echo
[[ "${CLIENT_ID}" == *.apps.googleusercontent.com ]] || { echo "That does not look like a Client ID."; exit 1; }

COOKIE_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
python3 - "${REDIRECT}" "${COOKIE_SECRET}" "${CLIENT_ID}" "${CLIENT_SECRET}" <<'PY' \
  | gcloud secrets versions add dashboard-secrets-toml --data-file=- >/dev/null
import json, sys
redirect, cookie, cid, secret = sys.argv[1:5]
q = json.dumps  # TOML basic strings accept JSON string escaping
print("[auth]")
print(f"redirect_uri = {q(redirect)}")
print(f"cookie_secret = {q(cookie)}")
print(f"client_id = {q(cid)}")
print(f"client_secret = {q(secret)}")
print('server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"')
PY
echo "==> Sign-in settings stored in Secret Manager"

gcloud run services update dashboard --region "${REGION}" \
  --update-labels "secrets-updated=$(date +%s)" --quiet >/dev/null
echo "==> Done. Open ${URL} and sign in with your Google account."
