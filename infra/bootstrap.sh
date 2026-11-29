#!/usr/bin/env bash
# One-time setup, run by the project owner in Google Cloud Shell from the repo root:
#   git clone https://github.com/thoness-nguyen/personal-finance-pipeline.git
#   cd personal-finance-pipeline && git checkout <branch>
#   bash infra/bootstrap.sh
# Safe to re-run.
set -euo pipefail

PROJECT="${PROJECT:-budget-manage-1}"
REGION="${REGION:-asia-southeast1}"
STATE_BUCKET="${PROJECT}-tfstate"
TF_DIR="$(cd "$(dirname "$0")/terraform" && pwd)"

echo "==> Project ${PROJECT}, region ${REGION}"
gcloud config set project "${PROJECT}" >/dev/null

echo "==> Enabling APIs Terraform needs to start"
gcloud services enable cloudresourcemanager.googleapis.com serviceusage.googleapis.com \
  iam.googleapis.com storage.googleapis.com cloudbilling.googleapis.com billingbudgets.googleapis.com

if ! gcloud storage buckets describe "gs://${STATE_BUCKET}" >/dev/null 2>&1; then
  echo "==> Creating Terraform state bucket gs://${STATE_BUCKET}"
  gcloud storage buckets create "gs://${STATE_BUCKET}" --location="${REGION}" \
    --uniform-bucket-level-access --public-access-prevention
  gcloud storage buckets update "gs://${STATE_BUCKET}" --versioning
fi
printf 'bucket = "%s"\nprefix = "terraform/state"\n' "${STATE_BUCKET}" > "${TF_DIR}/backend.hcl"

if [[ ! -f "${TF_DIR}/terraform.tfvars" ]]; then
  read -r -p "Google Sheet id: " SHEET_ID
  sed "s|<your sheet id>|${SHEET_ID}|" "${TF_DIR}/terraform.tfvars.example" > "${TF_DIR}/terraform.tfvars"
  sed -i "s|^project_id .*|project_id  = \"${PROJECT}\"|; s|^region .*|region      = \"${REGION}\"|" "${TF_DIR}/terraform.tfvars"
fi

if ! grep -q '^owner_email' "${TF_DIR}/terraform.tfvars"; then
  read -r -p "Your Google account email (the only account allowed into the dashboard): " OWNER_EMAIL
  printf 'owner_email = "%s"\n' "${OWNER_EMAIL}" >> "${TF_DIR}/terraform.tfvars"
fi

# Cloud Shell's `terraform` is only a placeholder, so use a pinned binary in $HOME.
TF_VERSION="1.9.8"
TF_BIN="${HOME}/.local/bin/terraform-${TF_VERSION}"
if [[ ! -x "${TF_BIN}" ]]; then
  echo "==> Downloading Terraform ${TF_VERSION}"
  mkdir -p "$(dirname "${TF_BIN}")"
  TMP_ZIP="${HOME}/.local/bin/terraform-${TF_VERSION}.zip"
  curl -fsSL -o "${TMP_ZIP}" \
    "https://releases.hashicorp.com/terraform/${TF_VERSION}/terraform_${TF_VERSION}_linux_amd64.zip"
  python3 -c 'import sys, zipfile; open(sys.argv[2], "wb").write(zipfile.ZipFile(sys.argv[1]).read("terraform"))' \
    "${TMP_ZIP}" "${TF_BIN}"
  chmod +x "${TF_BIN}"
fi
"${TF_BIN}" version | head -1

cd "${TF_DIR}"
"${TF_BIN}" init -input=false -reconfigure -backend-config=backend.hcl
"${TF_BIN}" apply

SHARE_WITH="$("${TF_BIN}" output -raw share_sheet_with)"
SHARE_WITH_BOT="$("${TF_BIN}" output -raw share_sheet_with_bot)"
GH_VARS="$("${TF_BIN}" output -json github_variables \
  | python3 -c 'import json,sys; [print(f"      {k} = {v}") for k,v in json.load(sys.stdin).items()]')"

cat <<MSG

==> Done. Two manual steps:
 1. Share the Google Sheet as *Viewer* with: ${SHARE_WITH}
    and as *Editor* with (Telegram bot):      ${SHARE_WITH_BOT}
 2. In GitHub: Settings > Secrets and variables > Actions > Variables, add:
${GH_VARS}
Then run the "Deploy finpipe", "Deploy finbot" and "Deploy dashboard" workflows (Actions tab),
and finally: bash infra/setup_telegram.sh  and  bash infra/setup_dashboard.sh
Dashboard: $("${TF_BIN}" output -raw dashboard_url)
MSG
