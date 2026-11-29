# Telegram bot: public HTTPS endpoint for Telegram's webhook. Requests are accepted only
# with the webhook secret header, and only the owner's chat id is served.
resource "google_service_account" "finbot" {
  account_id   = "finbot"
  display_name = "Telegram bot"
  description  = "Appends rows to the sheet, reads marts, starts the finpipe job"
}

resource "google_bigquery_dataset_iam_member" "finbot_read" {
  for_each   = toset(["marts"])
  dataset_id = google_bigquery_dataset.ds[each.key].dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = google_service_account.finbot.member
}

resource "google_project_iam_member" "finbot_jobs" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = google_service_account.finbot.member
}

resource "google_cloud_run_v2_job_iam_member" "finbot_run_job" {
  name     = google_cloud_run_v2_job.finpipe.name
  location = var.region
  role     = "roles/run.invoker"
  member   = google_service_account.finbot.member
}

resource "google_cloud_run_v2_service" "finbot" {
  name                = "finbot"
  location            = var.region
  deletion_protection = false
  ingress             = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.finbot.email
    scaling {
      min_instance_count = 0
      max_instance_count = 1 # pending category choices live in memory
    }
    containers {
      image = "us-docker.pkg.dev/cloudrun/container/hello"
      resources {
        limits   = { cpu = "1", memory = "512Mi" }
        cpu_idle = true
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
        name  = "GCP_REGION"
        value = var.region
      }
      env {
        name  = "BQ_LOCATION"
        value = var.region
      }
      dynamic "env" {
        for_each = {
          TELEGRAM_BOT_TOKEN      = "telegram-bot-token"
          TELEGRAM_CHAT_ID        = "telegram-chat-id"
          TELEGRAM_WEBHOOK_SECRET = "telegram-webhook-secret"
        }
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

  lifecycle {
    ignore_changes = [template[0].containers[0].image, template[0].labels, client, client_version]
  }
  depends_on = [google_secret_manager_secret_iam_member.finbot_secrets, google_secret_manager_secret_version.placeholder]
}

resource "google_cloud_run_v2_service_iam_member" "finbot_public" {
  name     = google_cloud_run_v2_service.finbot.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "deployer_finbot" {
  name     = google_cloud_run_v2_service.finbot.name
  location = var.region
  role     = "roles/run.developer"
  member   = google_service_account.deployer.member
}

resource "google_service_account_iam_member" "deployer_actas_finbot" {
  service_account_id = google_service_account.finbot.name
  role               = "roles/iam.serviceAccountUser"
  member             = google_service_account.deployer.member
}
