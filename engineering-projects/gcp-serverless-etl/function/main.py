"""
Cloud Function (2nd gen): when a CSV lands in the raw bucket, validate it and load it into BigQuery.

    gs://<raw-bucket>/sales/2026-03-01.csv
        -> valid rows   -> BigQuery  analytics.sales
        -> invalid rows -> gs://<raw-bucket>/quarantine/2026-03-01.csv.rejects.json

Parsing and validation are pure functions (unit-tested without GCP); the cloud clients are
created lazily and can be injected, so tests use fakes.
"""

from __future__ import annotations

import csv
import io
import json
import os
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

try:  # the decorator is only needed when deployed
    import functions_framework
    cloud_event = functions_framework.cloud_event
except ImportError:  # pragma: no cover - local tests without the framework
    def cloud_event(fn):
        return fn

REQUIRED = ["sale_id", "sale_date", "store", "sku", "quantity", "unit_price"]
TABLE = os.environ.get("BQ_TABLE", "analytics.sales")


@dataclass
class Result:
    rows: list[dict]
    rejects: list[dict]


def validate_row(raw: dict, line: int) -> tuple[dict | None, str | None]:
    """Returns (clean_row, None) or (None, reason)."""
    missing = [c for c in REQUIRED if not (raw.get(c) or "").strip()]
    if missing:
        return None, f"missing {', '.join(missing)}"
    try:
        sale_date = date.fromisoformat(raw["sale_date"].strip())
    except ValueError:
        return None, f"bad date {raw['sale_date']!r}"
    try:
        qty = int(raw["quantity"])
        price = Decimal(raw["unit_price"])
    except (ValueError, InvalidOperation):
        return None, "quantity/unit_price not numeric"
    if qty <= 0 or price < 0:
        return None, "quantity must be > 0 and unit_price >= 0"
    return {
        "sale_id": raw["sale_id"].strip(),
        "sale_date": sale_date.isoformat(),
        "store": raw["store"].strip().upper(),
        "sku": raw["sku"].strip().upper(),
        "quantity": qty,
        "unit_price": str(price),
        "revenue": str((price * qty).quantize(Decimal("0.01"))),
        "source_line": line,
    }, None


def process_csv(text: str) -> Result:
    reader = csv.DictReader(io.StringIO(text))
    missing_cols = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing_cols:
        raise ValueError(f"file is missing columns: {missing_cols}")
    rows, rejects, seen = [], [], set()
    for line, raw in enumerate(reader, start=2):  # line 1 is the header
        clean, reason = validate_row(raw, line)
        if clean and clean["sale_id"] in seen:
            clean, reason = None, f"duplicate sale_id {raw['sale_id']}"
        if clean:
            seen.add(clean["sale_id"])
            rows.append(clean)
        else:
            rejects.append({"line": line, "reason": reason, "raw": raw})
    return Result(rows, rejects)


def load(bucket: str, name: str, storage_client=None, bq_client=None) -> dict:
    """Reads gs://bucket/name, loads valid rows to BigQuery, writes rejects to quarantine."""
    if storage_client is None:
        from google.cloud import storage
        storage_client = storage.Client()
    if bq_client is None:
        from google.cloud import bigquery
        bq_client = bigquery.Client()

    text = storage_client.bucket(bucket).blob(name).download_as_text()
    result = process_csv(text)

    if result.rows:
        job = bq_client.load_table_from_json(result.rows, TABLE)
        job.result()  # wait; raises on load errors
    if result.rejects:
        q = storage_client.bucket(bucket).blob(f"quarantine/{os.path.basename(name)}.rejects.json")
        q.upload_from_string(json.dumps(result.rejects, indent=2), content_type="application/json")

    summary = {"file": f"gs://{bucket}/{name}", "loaded": len(result.rows), "rejected": len(result.rejects)}
    print(json.dumps(summary))  # structured log line -> Cloud Logging
    return summary


@cloud_event
def on_upload(event):
    data = event.data
    name = data["name"]
    if not name.startswith("sales/") or not name.endswith(".csv"):
        print(json.dumps({"skipped": name}))
        return None
    return load(data["bucket"], name)
