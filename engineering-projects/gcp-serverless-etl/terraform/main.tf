terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.12"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

data "google_project" "this" {}

# ------------------------------------------------------------------ storage
resource "google_storage_bucket" "raw" {
  name                        = "${var.project_id}-sales-raw"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  lifecycle_rule {
    condition {
      age            = 90
      matches_prefix = ["quarantine/"]
    }
    action {
      type = "Delete"
    }
  }
}

resource "google_storage_bucket" "source" {
  name                        = "${var.project_id}-function-source"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
}

# ------------------------------------------------------------------ bigquery
resource "google_bigquery_dataset" "analytics" {
  dataset_id = "analytics"
  location   = var.region
}

resource "google_bigquery_table" "sales" {
  dataset_id          = google_bigquery_dataset.analytics.dataset_id
  table_id            = "sales"
  deletion_protection = true

  time_partitioning {
    type  = "DAY"
    field = "sale_date"
  }
  clustering = ["store", "sku"]

  schema = jsonencode([
    { name = "sale_id", type = "STRING", mode = "REQUIRED" },
    { name = "sale_date", type = "DATE", mode = "REQUIRED" },
    { name = "store", type = "STRING", mode = "REQUIRED" },
    { name = "sku", type = "STRING", mode = "REQUIRED" },
    { name = "quantity", type = "INT64", mode = "REQUIRED" },
    { name = "unit_price", type = "NUMERIC", mode = "REQUIRED" },
    { name = "revenue", type = "NUMERIC", mode = "REQUIRED" },
    { name = "source_line", type = "INT64", mode = "NULLABLE" },
  ])
}

# ------------------------------------------------------------------ identity (least privilege)
resource "google_service_account" "etl" {
  account_id   = "sales-etl"
  display_name = "Sales ETL function"
}

resource "google_storage_bucket_iam_member" "etl_raw" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectAdmin" # read uploads, write quarantine files
  member = "serviceAccount:${google_service_account.etl.email}"
}

resource "google_bigquery_dataset_iam_member" "etl_writer" {
  dataset_id = google_bigquery_dataset.analytics.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.etl.email}"
}

resource "google_project_iam_member" "etl_jobs" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.etl.email}"
}

resource "google_project_iam_member" "etl_events" {
  project = var.project_id
  role    = "roles/eventarc.eventReceiver"
  member  = "serviceAccount:${google_service_account.etl.email}"
}

# Cloud Storage publishes the finalize events through Pub/Sub.
resource "google_project_iam_member" "gcs_pubsub" {
  project = var.project_id
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:service-${data.google_project.this.number}@gs-project-accounts.iam.gserviceaccount.com"
}

# ------------------------------------------------------------------ function
data "archive_file" "source" {
  type        = "zip"
  source_dir  = "${path.module}/../function"
  output_path = "${path.module}/build/function.zip"
  excludes    = ["test_main.py", "__pycache__"]
}

resource "google_storage_bucket_object" "source" {
  name   = "function-${data.archive_file.source.output_md5}.zip"
  bucket = google_storage_bucket.source.name
  source = data.archive_file.source.output_path
}

resource "google_cloudfunctions2_function" "etl" {
  name     = "sales-etl"
  location = var.region

  build_config {
    runtime     = "python312"
    entry_point = "on_upload"
    source {
      storage_source {
        bucket = google_storage_bucket.source.name
        object = google_storage_bucket_object.source.name
      }
    }
  }

  service_config {
    available_memory      = "512M"
    timeout_seconds       = 300
    max_instance_count    = 5
    service_account_email = google_service_account.etl.email
    environment_variables = {
      BQ_TABLE = "${var.project_id}.${google_bigquery_dataset.analytics.dataset_id}.${google_bigquery_table.sales.table_id}"
    }
  }

  event_trigger {
    event_type            = "google.cloud.storage.object.v1.finalized"
    retry_policy          = "RETRY_POLICY_RETRY"
    service_account_email = google_service_account.etl.email
    event_filters {
      attribute = "bucket"
      value     = google_storage_bucket.raw.name
    }
  }

  depends_on = [google_project_iam_member.gcs_pubsub, google_project_iam_member.etl_events]
}
