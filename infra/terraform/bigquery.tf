resource "google_bigquery_dataset" "ds" {
  for_each    = local.datasets
  dataset_id  = each.key
  location    = var.region
  description = each.value
  depends_on  = [google_project_service.apis]
}

resource "google_bigquery_table" "pipeline_runs" {
  dataset_id          = google_bigquery_dataset.ds["ops"].dataset_id
  table_id            = "pipeline_runs"
  deletion_protection = true
  time_partitioning {
    type  = "DAY"
    field = "snapshot_date"
  }
  schema = jsonencode([
    { name = "run_id", type = "STRING", mode = "REQUIRED" },
    { name = "started_at", type = "TIMESTAMP" },
    { name = "finished_at", type = "TIMESTAMP" },
    { name = "snapshot_date", type = "DATE" },
    { name = "status", type = "STRING" },
    { name = "source", type = "STRING" },
    { name = "rows_extracted", type = "INT64" },
    { name = "rows_loaded", type = "INT64" },
    { name = "rows_rejected", type = "INT64" },
    { name = "warnings", type = "INT64" },
    { name = "error", type = "STRING" },
    { name = "git_sha", type = "STRING" },
  ])
}

resource "google_bigquery_table" "alert_log" {
  dataset_id          = google_bigquery_dataset.ds["ops"].dataset_id
  table_id            = "alert_log"
  deletion_protection = true
  time_partitioning {
    type  = "DAY"
    field = "sent_at"
  }
  schema = jsonencode([
    { name = "sent_at", type = "TIMESTAMP", mode = "REQUIRED" },
    { name = "dedup_key", type = "STRING", mode = "REQUIRED" },
    { name = "kind", type = "STRING" },
    { name = "run_id", type = "STRING" },
    { name = "text", type = "STRING" },
  ])
}
