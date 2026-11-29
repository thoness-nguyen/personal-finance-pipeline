"""GCS uploads and BigQuery loads. Load jobs are free in BigQuery."""

from __future__ import annotations

from datetime import date

# Must match ops.pipeline_runs in infra/terraform/bigquery.tf (tests/test_load.py checks it).
RUNS_SCHEMA = [
    ("run_id", "STRING", "REQUIRED"), ("started_at", "TIMESTAMP", "NULLABLE"),
    ("finished_at", "TIMESTAMP", "NULLABLE"), ("snapshot_date", "DATE", "NULLABLE"),
    ("status", "STRING", "NULLABLE"), ("source", "STRING", "NULLABLE"),
    ("rows_extracted", "INT64", "NULLABLE"), ("rows_loaded", "INT64", "NULLABLE"),
    ("rows_rejected", "INT64", "NULLABLE"), ("warnings", "INT64", "NULLABLE"),
    ("error", "STRING", "NULLABLE"), ("git_sha", "STRING", "NULLABLE"),
]


# Must match ops.alert_log in infra/terraform/bigquery.tf.
ALERT_LOG_SCHEMA = [
    ("sent_at", "TIMESTAMP", "REQUIRED"), ("dedup_key", "STRING", "REQUIRED"),
    ("kind", "STRING", "NULLABLE"), ("run_id", "STRING", "NULLABLE"), ("text", "STRING", "NULLABLE"),
]


class Cloud:
    """Thin wrapper so the runner can be tested with a fake."""

    def __init__(self, project: str, bucket: str, location: str):
        from google.cloud import bigquery, storage

        self._bq_mod = bigquery
        self.project = project
        self.location = location
        self.bq = bigquery.Client(project=project, location=location)
        self.bucket = storage.Client(project=project).bucket(bucket)

    def upload(self, name: str, data: bytes) -> str:
        content_type = "application/json" if name.endswith(".json") else "application/octet-stream"
        self.bucket.blob(name).upload_from_string(data, content_type=content_type)
        return f"gs://{self.bucket.name}/{name}"

    def load_partition(self, uri: str, dataset: str, table: str, snapshot_date: date) -> int:
        """Replace one day's partition with the parquet file at `uri`."""
        bq = self._bq_mod
        dest = f"{self.project}.{dataset}.{table}${snapshot_date:%Y%m%d}"
        job = self.bq.load_table_from_uri(uri, dest, job_config=bq.LoadJobConfig(
            source_format=bq.SourceFormat.PARQUET,
            write_disposition=bq.WriteDisposition.WRITE_TRUNCATE,
            time_partitioning=bq.TimePartitioning(type_=bq.TimePartitioningType.DAY, field="snapshot_date"),
            schema_update_options=[bq.SchemaUpdateOption.ALLOW_FIELD_ADDITION],
        ))
        job.result()
        return job.output_rows or 0

    def query(self, sql: str) -> list[dict]:
        return [dict(row.items()) for row in self.bq.query(sql).result()]

    def append_alert_log(self, rows: list[dict]) -> None:
        bq = self._bq_mod
        job = self.bq.load_table_from_json(rows, f"{self.project}.ops.alert_log", job_config=bq.LoadJobConfig(
            schema=[bq.SchemaField(n, t, mode=m) for n, t, m in ALERT_LOG_SCHEMA],
            write_disposition=bq.WriteDisposition.WRITE_APPEND,
        ))
        job.result()

    def append_runs(self, rows: list[dict]) -> None:
        bq = self._bq_mod
        job = self.bq.load_table_from_json(rows, f"{self.project}.ops.pipeline_runs", job_config=bq.LoadJobConfig(
            schema=[bq.SchemaField(n, t, mode=m) for n, t, m in RUNS_SCHEMA],
            write_disposition=bq.WriteDisposition.WRITE_APPEND,
        ))
        job.result()
