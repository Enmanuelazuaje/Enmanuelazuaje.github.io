import json
from types import SimpleNamespace

import pytest

import main

CSV = """sale_id,sale_date,store,sku,quantity,unit_price
S1,2026-03-01,bog-01,sku-9,2,10.50
S2,2026-03-01,MED-02,SKU-1,1,99.99
S2,2026-03-01,MED-02,SKU-1,1,99.99
S3,2026-02-30,BOG-01,SKU-2,1,5
S4,2026-03-01,BOG-01,SKU-2,0,5
S5,2026-03-01,,SKU-3,1,5
S6,2026-03-01,BAQ-03,SKU-4,three,5
"""


def test_valid_rows_are_cleaned():
    r = main.process_csv(CSV)
    assert [x["sale_id"] for x in r.rows] == ["S1", "S2"]
    s1 = r.rows[0]
    assert s1["store"] == "BOG-01" and s1["sku"] == "SKU-9" and s1["revenue"] == "21.00"


def test_every_reject_has_a_reason():
    reasons = {x["line"]: x["reason"] for x in main.process_csv(CSV).rejects}
    assert "duplicate" in reasons[4]
    assert "bad date" in reasons[5]
    assert "quantity must be" in reasons[6]
    assert "missing store" in reasons[7]
    assert "not numeric" in reasons[8]


def test_missing_columns_fail_fast():
    with pytest.raises(ValueError, match="missing columns"):
        main.process_csv("sale_id,store\n1,X\n")


# ---------- fakes for GCS and BigQuery ----------
class FakeBlob:
    def __init__(self, store, name):
        self.store, self.name = store, name

    def download_as_text(self):
        return self.store[self.name]

    def upload_from_string(self, text, content_type=None):
        self.store[self.name] = text


class FakeStorage:
    def __init__(self, files):
        self.files = files

    def bucket(self, _name):
        return SimpleNamespace(blob=lambda n: FakeBlob(self.files, n))


class FakeBigQuery:
    def __init__(self):
        self.loaded = []

    def load_table_from_json(self, rows, table):
        self.loaded.append((table, rows))
        return SimpleNamespace(result=lambda: None)


def test_load_end_to_end_with_fakes():
    files = {"sales/2026-03-01.csv": CSV}
    bq = FakeBigQuery()
    summary = main.load("raw-bucket", "sales/2026-03-01.csv", FakeStorage(files), bq)

    assert summary == {"file": "gs://raw-bucket/sales/2026-03-01.csv", "loaded": 2, "rejected": 5}
    assert bq.loaded[0][0] == main.TABLE and len(bq.loaded[0][1]) == 2
    rejects = json.loads(files["quarantine/2026-03-01.csv.rejects.json"])
    assert len(rejects) == 5


def test_event_filter_skips_other_files():
    event = SimpleNamespace(data={"bucket": "b", "name": "images/logo.png"})
    assert main.on_upload(event) is None
