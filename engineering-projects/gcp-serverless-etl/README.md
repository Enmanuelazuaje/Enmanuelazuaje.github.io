# Serverless Sales ETL on Google Cloud (Cloud Functions · BigQuery · Terraform)

Drop a CSV into a bucket and it shows up, validated, in a partitioned BigQuery table seconds later.
No servers, no schedulers — the upload event is the trigger.

```
 gs://<project>-sales-raw/sales/*.csv
        │  object.finalized (Eventarc)
        ▼
 Cloud Function gen2  (Python 3.12, dedicated service account)
        ├── valid rows   ──► BigQuery analytics.sales  (partitioned by sale_date, clustered by store, sku)
        └── invalid rows ──► gs://.../quarantine/<file>.rejects.json  (auto-deleted after 90 days)
```

| Piece | Detail |
|---|---|
| `function/main.py` | Validates required fields, dates, numeric types, business rules and duplicate IDs; every rejected row gets a reason |
| `terraform/` | Buckets with public access blocked, dataset + table schema, least-privilege IAM, function and trigger — all as code |
| Tests | `pytest` with fake GCS and BigQuery clients, so the full load path is tested without a GCP account |

## Run the tests

```bash
cd function
pip install pytest
pytest -v
```

## Deploy

```bash
cd terraform
terraform init
terraform apply -var project_id=<your-project>
gsutil cp sample.csv gs://<your-project>-sales-raw/sales/
```

CI runs the unit tests plus `terraform fmt -check` and `terraform validate` on every push. Deployment needs a GCP project, so it is not run in CI.
