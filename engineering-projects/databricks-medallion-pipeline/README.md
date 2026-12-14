# Orders Medallion Pipeline (Databricks · PySpark · Delta Lake)

A bronze → silver → gold pipeline for e-commerce orders, built the way Databricks teams ship it:
business logic in plain, tested Python modules and a thin notebook that does the I/O.

| Layer | Table | What happens |
|---|---|---|
| **Bronze** | `orders_bronze` | Auto Loader ingests raw CSV incrementally; every value kept as a string, plus lineage columns |
| **Silver** | `orders_silver` | Types cast, country codes normalized (`"Colombia"`, `"co"` → `CO`), invalid rows dropped, duplicates resolved so the latest update wins, upserted with Delta `MERGE` |
| **Gold** | `gold_daily_revenue`, `gold_customer_value` | Daily revenue / orders / AOV by country (cancelled and returned orders excluded) and customer lifetime value with CRM tiers |

```
src/pipeline/transforms.py   pure DataFrame -> DataFrame functions
notebooks/medallion_job.py   Databricks notebook: Auto Loader, MERGE, OPTIMIZE ZORDER
databricks.yml               Asset Bundle: deploys the notebook as a daily job (dev / prod targets)
tests/                       PySpark unit tests on a local Spark session
```

## Run the tests (no Databricks account needed)

```bash
pip install -r requirements-dev.txt     # pyspark + pytest, needs Java 17
pytest -v
```

The tests feed deliberately dirty data (duplicates, late updates, bad dates, zero quantities, unknown statuses)
and check that exactly the right rows survive and the gold numbers add up.

## Deploy to Databricks

```bash
databricks bundle validate
databricks bundle deploy -t dev
databricks bundle run orders_medallion -t dev
```

The unit tests run in CI on every push. The notebook and bundle need a Databricks workspace, so they are not executed in CI.
