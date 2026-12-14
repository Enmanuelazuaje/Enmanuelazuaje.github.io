from decimal import Decimal

import pytest
from pyspark.sql import SparkSession

from pipeline import transforms as t

COLUMNS = ["order_id", "customer_id", "order_ts", "updated_at", "country", "status", "quantity", "unit_price"]

ROWS = [
    # order_id, customer, order_ts, updated_at, country, status, qty, price
    ("O1", "C1", "2026-03-01 10:00:00", "2026-03-01 10:00:00", "Colombia", "placed", "2", "100.00"),
    ("O1", "C1", "2026-03-01 10:00:00", "2026-03-02 08:00:00", "co", "Delivered", "2", "100.00"),  # later update wins
    ("O2", "C2", "2026-03-01 12:30:00", "2026-03-01 12:30:00", "MEX", "shipped", "1", "450.50"),
    ("O3", "C1", "2026-03-02 09:00:00", "2026-03-02 09:00:00", "CO", "cancelled", "5", "20.00"),  # not billable
    ("O4", "C3", "2026-03-02 11:00:00", "2026-03-02 11:00:00", "usa", "placed", "3", "400.00"),
    ("O5", "C4", "not-a-date", "2026-03-02 11:00:00", "CO", "placed", "1", "10.00"),  # bad date
    ("O6", "C4", "2026-03-02 13:00:00", "2026-03-02 13:00:00", "CO", "placed", "0", "10.00"),  # qty 0
    ("", "C5", "2026-03-02 14:00:00", "2026-03-02 14:00:00", "CO", "placed", "1", "10.00"),  # no id
    ("O7", "C5", "2026-03-02 15:00:00", "2026-03-02 15:00:00", "CO", "lost", "1", "10.00"),  # unknown status
]


@pytest.fixture(scope="session")
def spark():
    s = (
        SparkSession.builder.master("local[2]")
        .appName("medallion-tests")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    yield s
    s.stop()


@pytest.fixture
def bronze(spark):
    return t.to_bronze(spark.createDataFrame(ROWS, COLUMNS), source_file="orders_raw.csv")


def test_bronze_adds_lineage(bronze):
    assert {"_ingested_at", "_source_file"} <= set(bronze.columns)
    assert bronze.count() == len(ROWS)


def test_silver_validates_and_deduplicates(bronze):
    silver = t.to_silver(bronze)
    ids = sorted(r.order_id for r in silver.collect())
    assert ids == ["O1", "O2", "O3", "O4"]
    assert t.rejected_rows(bronze, silver) == 5


def test_silver_keeps_latest_version_and_normalizes(bronze):
    o1 = t.to_silver(bronze).where("order_id = 'O1'").first()
    assert o1.status == "delivered"
    assert o1.country == "CO"
    assert o1.revenue == Decimal("200.00")


def test_country_aliases(bronze):
    countries = {r.order_id: r.country for r in t.to_silver(bronze).collect()}
    assert countries["O2"] == "MX" and countries["O4"] == "US"


def test_gold_daily_revenue_excludes_cancelled(bronze):
    gold = t.gold_daily_revenue(t.to_silver(bronze))
    rows = {(str(r.order_date), r.country): r for r in gold.collect()}
    assert rows[("2026-03-01", "CO")].revenue == Decimal("200.00")
    assert rows[("2026-03-01", "MX")].revenue == Decimal("450.50")
    assert rows[("2026-03-02", "US")].orders == 1
    assert ("2026-03-02", "CO") not in rows  # only a cancelled order that day


def test_gold_customer_tiers(bronze):
    tiers = {r.customer_id: r.tier for r in t.gold_customer_value(t.to_silver(bronze)).collect()}
    assert tiers == {"C1": "bronze", "C2": "silver", "C3": "gold"}
