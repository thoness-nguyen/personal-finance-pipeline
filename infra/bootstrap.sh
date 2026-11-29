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

cd "${TF_DIR}"
terraform init -input=false -reconfigure -backend-config=backend.hcl
terraform apply

cat <<MSG

==> Done. Two manual steps:
 1. Share the Google Sheet as *Viewer* with: $(terraform output -raw share_sheet_with)
 2. In GitHub: Settings > Secrets and variables > Actions > Variables, add:
$(terraform output -json github_variables | python3 -c 'import json,sys; [print(f"      {k} = {v}") for k,v in json.load(sys.stdin).items()]')
Then run the "Deploy finpipe" workflow (Actions tab) to build and deploy the image.
MSG
