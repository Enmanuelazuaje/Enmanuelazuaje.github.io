"""
Medallion-architecture transforms (bronze -> silver -> gold) for e-commerce orders.

Every function takes and returns a Spark DataFrame and has no I/O, so the same code
runs in a Databricks notebook (reading/writing Delta tables) and in local unit tests.
"""

from __future__ import annotations

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

COUNTRY_ALIASES = {
    "co": "CO", "col": "CO", "colombia": "CO",
    "mx": "MX", "mex": "MX", "mexico": "MX", "méxico": "MX",
    "us": "US", "usa": "US", "united states": "US",
    "es": "ES", "esp": "ES", "spain": "ES", "españa": "ES",
}
VALID_STATUSES = ["placed", "shipped", "delivered", "cancelled", "returned"]


# ---------------------------------------------------------------- bronze
def to_bronze(raw: DataFrame, source_file: str | None = None) -> DataFrame:
    """Keeps raw data untouched as strings and adds lineage columns."""
    df = raw.withColumn("_ingested_at", F.current_timestamp())
    return df.withColumn("_source_file", F.lit(source_file) if source_file else F.input_file_name())


# ---------------------------------------------------------------- silver
def _normalize_country(col: F.Column) -> F.Column:
    key = F.lower(F.trim(col))
    mapping = F.create_map(*[F.lit(x) for pair in COUNTRY_ALIASES.items() for x in pair])
    return F.coalesce(mapping[key], F.upper(F.trim(col)))


def to_silver(bronze: DataFrame) -> DataFrame:
    """
    Typed, validated, de-duplicated orders.

    - casts types, normalizes country codes and status values
    - drops rows that fail business rules (missing id, non-positive quantity, negative price,
      unknown status, unparseable date)
    - keeps only the latest version of each order_id (late-arriving updates win)
    """
    typed = (
        bronze.select(
            F.trim("order_id").alias("order_id"),
            F.trim("customer_id").alias("customer_id"),
            F.to_timestamp("order_ts").alias("order_ts"),
            F.to_timestamp("updated_at").alias("updated_at"),
            _normalize_country(F.col("country")).alias("country"),
            F.lower(F.trim("status")).alias("status"),
            F.col("quantity").cast("int").alias("quantity"),
            F.col("unit_price").cast("decimal(12,2)").alias("unit_price"),
        )
        .withColumn("revenue", (F.col("quantity") * F.col("unit_price")).cast("decimal(14,2)"))
    )

    valid = typed.where(
        F.col("order_id").isNotNull() & (F.col("order_id") != "")
        & F.col("customer_id").isNotNull()
        & F.col("order_ts").isNotNull()
        & (F.col("quantity") > 0)
        & (F.col("unit_price") >= 0)
        & F.col("status").isin(VALID_STATUSES)
    )

    latest = Window.partitionBy("order_id").orderBy(F.col("updated_at").desc_nulls_last())
    return (
        valid.withColumn("_rn", F.row_number().over(latest))
        .where("_rn = 1")
        .drop("_rn")
        .withColumn("order_date", F.to_date("order_ts"))
    )


def rejected_rows(bronze: DataFrame, silver: DataFrame) -> int:
    """Count of bronze rows that did not survive validation or de-duplication (data-quality KPI)."""
    return bronze.count() - silver.count()


# ---------------------------------------------------------------- gold
def gold_daily_revenue(silver: DataFrame) -> DataFrame:
    """Daily KPIs by country; cancelled and returned orders do not count as revenue."""
    billable = silver.where(F.col("status").isin("placed", "shipped", "delivered"))
    return (
        billable.groupBy("order_date", "country")
        .agg(
            F.countDistinct("order_id").alias("orders"),
            F.countDistinct("customer_id").alias("customers"),
            F.sum("revenue").alias("revenue"),
        )
        .withColumn("avg_order_value", F.round(F.col("revenue") / F.col("orders"), 2))
        .orderBy("order_date", "country")
    )


def gold_customer_value(silver: DataFrame) -> DataFrame:
    """Customer-level lifetime value with a simple tier for CRM targeting."""
    billable = silver.where(F.col("status").isin("placed", "shipped", "delivered"))
    agg = billable.groupBy("customer_id").agg(
        F.countDistinct("order_id").alias("orders"),
        F.sum("revenue").alias("lifetime_value"),
        F.min("order_date").alias("first_order"),
        F.max("order_date").alias("last_order"),
    )
    return agg.withColumn(
        "tier",
        F.when(F.col("lifetime_value") >= 1000, "gold")
        .when(F.col("lifetime_value") >= 300, "silver")
        .otherwise("bronze"),
    )
