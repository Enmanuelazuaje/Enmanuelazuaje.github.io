# Databricks notebook source
# MAGIC %md
# MAGIC # Orders medallion pipeline
# MAGIC
# MAGIC **Bronze** — Auto Loader streams raw CSV files from cloud storage into a Delta table, untouched.
# MAGIC **Silver** — typed, validated, de-duplicated orders, upserted with `MERGE` (late updates win).
# MAGIC **Gold** — business tables for BI: daily revenue by country and customer lifetime value.
# MAGIC
# MAGIC Business logic lives in `src/pipeline/transforms.py` and is unit-tested outside Databricks.

# COMMAND ----------

dbutils.widgets.text("catalog", "main")
dbutils.widgets.text("schema", "retail")
dbutils.widgets.text("landing_path", "/Volumes/main/retail/landing/orders/")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
landing = dbutils.widgets.get("landing_path")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}")

import sys, os
sys.path.append(os.path.abspath("../src"))
from pipeline import transforms as t

# COMMAND ----------

# MAGIC %md ## Bronze — incremental ingestion with Auto Loader

# COMMAND ----------

bronze_table = f"{catalog}.{schema}.orders_bronze"
checkpoint = f"/Volumes/{catalog}/{schema}/checkpoints/orders_bronze"

(
    spark.readStream.format("cloudFiles")
    .option("cloudFiles.format", "csv")
    .option("cloudFiles.inferColumnTypes", "false")      # bronze keeps raw strings
    .option("cloudFiles.schemaLocation", checkpoint)
    .option("header", "true")
    .load(landing)
    .transform(lambda df: t.to_bronze(df))
    .writeStream.option("checkpointLocation", checkpoint)
    .trigger(availableNow=True)                           # batch-style run, ideal for scheduled jobs
    .toTable(bronze_table)
    .awaitTermination()
)

# COMMAND ----------

# MAGIC %md ## Silver — validate, de-duplicate and MERGE

# COMMAND ----------

from delta.tables import DeltaTable

silver_table = f"{catalog}.{schema}.orders_silver"
bronze_df = spark.table(bronze_table)
silver_df = t.to_silver(bronze_df)

if spark.catalog.tableExists(silver_table):
    (
        DeltaTable.forName(spark, silver_table).alias("s")
        .merge(silver_df.alias("u"), "s.order_id = u.order_id")
        .whenMatchedUpdateAll(condition="u.updated_at > s.updated_at")
        .whenNotMatchedInsertAll()
        .execute()
    )
else:
    silver_df.write.format("delta").partitionBy("order_date").saveAsTable(silver_table)

print(f"Rows rejected by data-quality rules: {t.rejected_rows(bronze_df, silver_df)}")

# COMMAND ----------

# MAGIC %md ## Gold — BI-ready tables

# COMMAND ----------

silver = spark.table(silver_table)
t.gold_daily_revenue(silver).write.format("delta").mode("overwrite").saveAsTable(f"{catalog}.{schema}.gold_daily_revenue")
t.gold_customer_value(silver).write.format("delta").mode("overwrite").saveAsTable(f"{catalog}.{schema}.gold_customer_value")

spark.sql(f"OPTIMIZE {catalog}.{schema}.orders_silver ZORDER BY (customer_id)")
display(spark.table(f"{catalog}.{schema}.gold_daily_revenue").limit(20))
