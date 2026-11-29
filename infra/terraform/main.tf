locals {
  apis = [
    "artifactregistry.googleapis.com",
    "bigquery.googleapis.com",
    "cloudscheduler.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "sheets.googleapis.com",
    "storage.googleapis.com",
    "sts.googleapis.com",
  ]
  datasets = {
    raw     = "Daily sheet snapshots (one partition per day) and validation issues"
    staging = "dbt staging views"
    core    = "dbt dims and facts"
    marts   = "dbt marts for dashboards, bot and alerts"
    ml      = "BigQuery ML models, forecasts, anomalies"
    ops     = "Pipeline run log and alert log"
  }
}

resource "google_project_service" "apis" {
  for_each           = toset(local.apis)
  service            = each.value
  disable_on_destroy = false
}

# The bucket already exists and holds history; Terraform only reads it.
data "google_storage_bucket" "lake" {
  name = var.bucket_name
}

resource "google_artifact_registry_repository" "images" {
  repository_id = "finpipe"
  location      = var.region
  format        = "DOCKER"
  description   = "finpipe and finbot images"

  cleanup_policy_dry_run = false
  cleanup_policies {
    id     = "keep-latest-2"
    action = "KEEP"
    most_recent_versions {
      keep_count = 2
    }
  }
  cleanup_policies {
    id     = "delete-old"
    action = "DELETE"
    condition {
      older_than = "2592000s" # 30 days
    }
  }
  depends_on = [google_project_service.apis]
}
