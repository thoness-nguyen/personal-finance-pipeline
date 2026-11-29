"""GCS uploads and BigQuery loads. Load jobs are free in BigQuery."""

from __future__ import annotations

from datetime import date

RUNS_SCHEMA = [
    ("run_id", "STRING"), ("started_at", "TIMESTAMP"), ("finished_at", "TIMESTAMP"),
    ("snapshot_date", "DATE"), ("status", "STRING"), ("source", "STRING"),
    ("rows_extracted", "INT64"), ("rows_loaded", "INT64"), ("rows_rejected", "INT64"),
    ("warnings", "INT64"), ("error", "STRING"), ("git_sha", "STRING"),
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

    def append_runs(self, rows: list[dict]) -> None:
        bq = self._bq_mod
        job = self.bq.load_table_from_json(rows, f"{self.project}.ops.pipeline_runs", job_config=bq.LoadJobConfig(
            schema=[bq.SchemaField(n, t) for n, t in RUNS_SCHEMA],
            write_disposition=bq.WriteDisposition.WRITE_APPEND,
        ))
        job.result()
