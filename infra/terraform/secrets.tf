# Telegram secrets. Terraform creates them with a placeholder "unset" version; the real
# values are added by infra/setup_telegram.sh so they never pass through Terraform state.
locals {
  telegram_secrets = ["telegram-bot-token", "telegram-chat-id", "telegram-webhook-secret"]
}

resource "google_secret_manager_secret" "telegram" {
  for_each  = toset(local.telegram_secrets)
  secret_id = each.value
  replication {
    auto {}
  }
  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret_version" "placeholder" {
  for_each    = google_secret_manager_secret.telegram
  secret      = each.value.id
  secret_data = "unset"
  lifecycle {
    ignore_changes = [secret_data, enabled]
  }
}

resource "google_secret_manager_secret_iam_member" "finpipe_secrets" {
  for_each  = toset(["telegram-bot-token", "telegram-chat-id"])
  secret_id = google_secret_manager_secret.telegram[each.value].id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.finpipe.member
}

resource "google_secret_manager_secret_iam_member" "finbot_secrets" {
  for_each  = google_secret_manager_secret.telegram
  secret_id = each.value.id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.finbot.member
}
