output "share_sheet_with" {
  description = "Share the Google Sheet with this account as Viewer"
  value       = google_service_account.finpipe.email
}

output "share_sheet_with_bot" {
  description = "Share the Google Sheet with this account as Editor (the bot appends rows)"
  value       = google_service_account.finbot.email
}

output "finbot_url" {
  value = google_cloud_run_v2_service.finbot.uri
}

output "dashboard_url" {
  value = google_cloud_run_v2_service.dashboard.uri
}

output "github_variables" {
  description = "Set these as GitHub repository variables (Settings > Secrets and variables > Actions > Variables)"
  value = {
    GCP_PROJECT_ID   = var.project_id
    GCP_REGION       = var.region
    GCP_WIF_PROVIDER = google_iam_workload_identity_pool_provider.github.name
    GCP_DEPLOYER_SA  = google_service_account.deployer.email
    GCP_IMAGE_REPO   = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"
  }
}
