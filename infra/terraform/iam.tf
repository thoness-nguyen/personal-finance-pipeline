# ---- finpipe job identity ------------------------------------------------------
resource "google_service_account" "finpipe" {
  account_id   = "finpipe-job"
  display_name = "finpipe daily job"
  description  = "Reads the sheet, writes GCS snapshots and BigQuery raw/ops"
}

resource "google_storage_bucket_iam_member" "finpipe_lake" {
  bucket = data.google_storage_bucket.lake.name
  role   = "roles/storage.objectAdmin"
  member = google_service_account.finpipe.member
}

resource "google_bigquery_dataset_iam_member" "finpipe_write" {
  for_each   = toset(["raw", "staging", "core", "marts", "ml", "ops"])
  dataset_id = google_bigquery_dataset.ds[each.key].dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = google_service_account.finpipe.member
}

resource "google_project_iam_member" "finpipe_jobs" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = google_service_account.finpipe.member
}

# ---- scheduler identity (only allowed to start the job) ---------------------------
resource "google_service_account" "scheduler" {
  account_id   = "finpipe-scheduler"
  display_name = "Starts the finpipe job on schedule"
}

resource "google_cloud_run_v2_job_iam_member" "scheduler_invoke" {
  name     = google_cloud_run_v2_job.finpipe.name
  location = var.region
  role     = "roles/run.invoker"
  member   = google_service_account.scheduler.member
}
