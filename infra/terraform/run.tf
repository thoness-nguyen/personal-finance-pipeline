resource "google_cloud_run_v2_job" "finpipe" {
  name                = "finpipe"
  location            = var.region
  deletion_protection = false

  template {
    task_count = 1
    template {
      service_account = google_service_account.finpipe.email
      max_retries     = 1
      timeout         = "900s"
      containers {
        image = var.bootstrap_image
        args  = ["run"]
        resources {
          limits = { cpu = "1", memory = "1Gi" }
        }
        env {
          name  = "SHEET_ID"
          value = var.sheet_id
        }
        env {
          name  = "GCP_PROJECT"
          value = var.project_id
        }
        env {
          name  = "GCS_BUCKET"
          value = var.bucket_name
        }
        env {
          name  = "BQ_LOCATION"
          value = var.region
        }
        dynamic "env" {
          for_each = { TELEGRAM_BOT_TOKEN = "telegram-bot-token", TELEGRAM_CHAT_ID = "telegram-chat-id" }
          content {
            name = env.key
            value_source {
              secret_key_ref {
                secret  = google_secret_manager_secret.telegram[env.value].secret_id
                version = "latest"
              }
            }
          }
        }
      }
    }
  }

  # CI deploys new images; Terraform must not roll them back.
  lifecycle {
    ignore_changes = [template[0].template[0].containers[0].image, client, client_version]
  }
  depends_on = [google_project_service.apis, google_secret_manager_secret_iam_member.finpipe_secrets]
}

resource "google_cloud_scheduler_job" "daily" {
  name             = "finpipe-daily"
  region           = var.region
  description      = "Daily sheet snapshot and load"
  schedule         = var.schedule
  time_zone        = var.time_zone
  attempt_deadline = "60s"

  http_target {
    http_method = "POST"
    uri         = "https://run.googleapis.com/v2/projects/${var.project_id}/locations/${var.region}/jobs/${google_cloud_run_v2_job.finpipe.name}:run"
    oauth_token {
      service_account_email = google_service_account.scheduler.email
      scope                 = "https://www.googleapis.com/auth/cloud-platform"
    }
  }
  depends_on = [google_project_service.apis]
}
