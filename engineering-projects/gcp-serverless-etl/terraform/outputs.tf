output "upload_path" {
  description = "Drop sales CSV files here to trigger the pipeline"
  value       = "gs://${google_storage_bucket.raw.name}/sales/"
}

output "bigquery_table" {
  value = "${var.project_id}.${google_bigquery_dataset.analytics.dataset_id}.${google_bigquery_table.sales.table_id}"
}

output "function_name" {
  value = google_cloudfunctions2_function.etl.name
}
