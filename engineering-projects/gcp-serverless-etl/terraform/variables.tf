variable "project_id" {
  description = "GCP project to deploy into"
  type        = string
}

variable "region" {
  description = "Region for the bucket, dataset and function"
  type        = string
  default     = "us-central1"
}
