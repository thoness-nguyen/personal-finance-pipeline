# Streamlit dashboard. Public URL; the app itself requires Google sign-in and only lets
# var.owner_email in. Sign-in settings come from a Secret Manager file (setup_dashboard.sh).
resource "google_service_account" "dashboard" {
  account_id   = "dashboard"
  display_name = "Finance dashboard"
  description  = "Reads marts and the pipeline run log"
}

resource "google_bigquery_dataset_iam_member" "dashboard_read" {
  for_each   = toset(["marts", "ops"])
  dataset_id = google_bigquery_dataset.ds[each.key].dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = google_service_account.dashboard.member
}

resource "google_project_iam_member" "dashboard_jobs" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = google_service_account.dashboard.member
}

resource "google_secret_manager_secret" "dashboard_secrets" {
  secret_id = "dashboard-secrets-toml"
  replication {
    auto {}
  }
  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret_version" "dashboard_placeholder" {
  secret      = google_secret_manager_secret.dashboard_secrets.id
  secret_data = "# sign-in not configured yet: run infra/setup_dashboard.sh\n"
  lifecycle {
    ignore_changes = [secret_data, enabled]
  }
}

resource "google_secret_manager_secret_iam_member" "dashboard_secrets" {
  secret_id = google_secret_manager_secret.dashboard_secrets.id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.dashboard.member
}

resource "google_cloud_run_v2_service" "dashboard" {
  name                = "dashboard"
  location            = var.region
  deletion_protection = false
  ingress             = "INGRESS_TRAFFIC_ALL"

  template {
    service_account                  = google_service_account.dashboard.email
    session_affinity                 = true # Streamlit keeps a websocket per browser session
    timeout                          = "3600s"
    max_instance_request_concurrency = 20
    scaling {
      min_instance_count = 0
      max_instance_count = 1
    }
    volumes {
      name = "streamlit-secrets"
      secret {
        secret = google_secret_manager_secret.dashboard_secrets.secret_id
        items {
          version = "latest"
          path    = "secrets.toml"
        }
      }
    }
    containers {
      image = "us-docker.pkg.dev/cloudrun/container/hello"
      resources {
        limits   = { cpu = "1", memory = "1Gi" }
        cpu_idle = true
      }
      env {
        name  = "GCP_PROJECT"
        value = var.project_id
      }
      env {
        name  = "BQ_LOCATION"
        value = var.region
      }
      env {
        name  = "ALLOWED_EMAILS"
        value = var.owner_email
      }
      volume_mounts {
        name       = "streamlit-secrets"
        mount_path = "/app/.streamlit"
      }
    }
  }

  lifecycle {
    ignore_changes = [template[0].containers[0].image, template[0].labels, client, client_version]
  }
  depends_on = [google_secret_manager_secret_iam_member.dashboard_secrets,
  google_secret_manager_secret_version.dashboard_placeholder]
}

resource "google_cloud_run_v2_service_iam_member" "dashboard_public" {
  name     = google_cloud_run_v2_service.dashboard.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "deployer_dashboard" {
  name     = google_cloud_run_v2_service.dashboard.name
  location = var.region
  role     = "roles/run.developer"
  member   = google_service_account.deployer.member
}

resource "google_service_account_iam_member" "deployer_actas_dashboard" {
  service_account_id = google_service_account.dashboard.name
  role               = "roles/iam.serviceAccountUser"
  member             = google_service_account.deployer.member
}
