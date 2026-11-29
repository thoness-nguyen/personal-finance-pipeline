variable "project_id" {
  type        = string
  description = "GCP project id"
}

variable "region" {
  type        = string
  description = "Region for Cloud Run, Scheduler, Artifact Registry and BigQuery (must match the bucket)"
  default     = "asia-southeast1"
}

variable "bucket_name" {
  type        = string
  description = "Existing data-lake bucket (not managed here; only granted access)"
}

variable "sheet_id" {
  type        = string
  description = "Google Sheet id (kept in terraform.tfvars, which is git-ignored)"
  sensitive   = true
}

variable "github_repo" {
  type        = string
  description = "owner/name of the repo allowed to deploy via Workload Identity Federation"
  default     = "thoness-nguyen/personal-finance-pipeline"
}

variable "github_deploy_ref" {
  type        = string
  description = "Only this git ref may deploy"
  default     = "refs/heads/main"
}

variable "schedule" {
  type        = string
  description = "Cron for the daily run, in var.time_zone"
  default     = "0 22 * * *"
}

variable "time_zone" {
  type    = string
  default = "Asia/Ho_Chi_Minh"
}

variable "bootstrap_image" {
  type        = string
  description = "Image used only until CI pushes finpipe (Google's public sample job image)"
  default     = "us-docker.pkg.dev/cloudrun/container/job:latest"
}

variable "billing_account_id" {
  type        = string
  description = "Optional. When set, creates a budget alert at budget_amount_usd"
  default     = ""
}

variable "budget_amount_usd" {
  type    = number
  default = 1
}

variable "owner_email" {
  type        = string
  description = "Google account allowed to sign in to the dashboard (kept in terraform.tfvars)"
}
