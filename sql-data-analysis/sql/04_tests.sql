-- ===========================================================================
-- LAYER 4 — DATA QUALITY TESTS
-- ---------------------------------------------------------------------------
-- Every test is a query that returns the NUMBER OF FAILING ROWS. Zero is a
-- pass. There is no assertion framework here on purpose: a test that is just
-- SQL can be run by anyone, in any client, against production, without
-- installing anything.
--
-- Severity is the useful part:
--   ERROR — the model is wrong. The build fails and nothing downstream runs.
--   WARN  — the model is fine but the source is degrading. Someone should look
--           at it before it becomes an ERROR.
--
-- Tests that only ever pass are decoration. Three of these are wired to fail
-- on this dataset by design — orphan lines, unmapped values, missing dates —
-- because the point of the layer is to prove it can still see them.
-- ===========================================================================

CREATE OR REPLACE VIEW test_results AS

-- --- Grain: the business key must be unique, or every downstream sum lies ---
SELECT 'unique_customer_id'            AS test_name, 'ERROR' AS severity,
       count(*)                        AS failing_rows,
       'dim_customer has one row per customer_id' AS assertion
FROM (SELECT customer_id FROM dim_customer GROUP BY 1 HAVING count(*) > 1)

UNION ALL SELECT 'unique_order_id', 'ERROR', count(*),
       'stg_orders has one row per order_id after de-duplication'
FROM (SELECT order_id FROM stg_orders GROUP BY 1 HAVING count(*) > 1)

UNION ALL SELECT 'unique_fact_grain', 'ERROR', count(*),
       'fct_order_item has one row per (order_id, line_no) — the declared grain'
FROM (SELECT order_id, line_no FROM fct_order_item GROUP BY 1, 2 HAVING count(*) > 1)

-- --- Referential integrity: a fact row with a broken key is unattributable --
UNION ALL SELECT 'fact_customer_fk', 'ERROR', count(*),
       'every fct_order_item.customer_sk resolves in dim_customer'
FROM fct_order_item f
LEFT JOIN dim_customer d USING (customer_sk)
WHERE d.customer_sk IS NULL

UNION ALL SELECT 'fact_product_fk', 'ERROR', count(*),
       'every fct_order_item.product_sk resolves in dim_product'
FROM fct_order_item f
LEFT JOIN dim_product p USING (product_sk)
WHERE p.product_sk IS NULL

-- --- Not-null on the columns the model cannot work without -----------------
UNION ALL SELECT 'order_date_not_null', 'ERROR', count(*),
       'every fact row has an order date'
FROM fct_order_item WHERE order_date IS NULL

UNION ALL SELECT 'revenue_not_negative', 'ERROR', count(*),
       'net_revenue is never negative — negatives mean a parsing or sign bug'
FROM fct_order_item WHERE net_revenue < 0

-- --- SCD Type 2 integrity: the two invariants that make BETWEEN safe -------
UNION ALL SELECT 'scd2_one_current_version', 'ERROR', count(*),
       'each product has exactly one current version'
FROM (SELECT product_id FROM dim_product_version WHERE is_current
      GROUP BY 1 HAVING count(*) <> 1)

UNION ALL SELECT 'scd2_no_overlap', 'ERROR', count(*),
       'no product has two versions valid on the same day'
FROM dim_product_version a
JOIN dim_product_version b
  ON a.product_id = b.product_id
 AND a.product_version_sk < b.product_version_sk
 AND a.valid_from <= b.valid_to
 AND b.valid_from <= a.valid_to

-- --- Reconciliation: the mart must agree with its own source ---------------
-- The test that catches the mistakes the others miss. A join that fans out, a
-- filter that quietly drops rows, a duplicate that survived — all of them show
-- up here as a number that does not match, even when every other test passes.
UNION ALL SELECT 'reconcile_line_count', 'ERROR', count(*),
       'fact line count equals staged lines that have a matching order'
FROM (
    SELECT 1
    FROM (SELECT count(*) AS fact_lines FROM fct_order_item) f,
         (SELECT count(*) AS staged_lines
          FROM stg_order_items i JOIN stg_orders o USING (order_id)) s
    WHERE f.fact_lines <> s.staged_lines
)

-- --- Source degradation: real, expected, and worth watching ----------------
UNION ALL SELECT 'orphan_order_lines', 'WARN', count(*),
       'order lines referencing an order that does not exist (dropped by the fact join)'
FROM stg_order_items i
LEFT JOIN stg_orders o USING (order_id)
WHERE o.order_id IS NULL

UNION ALL SELECT 'unmapped_channel', 'WARN', count(*),
       'orders whose channel did not match ref_channel'
FROM stg_orders WHERE channel IS NULL

UNION ALL SELECT 'unmapped_category', 'WARN', count(*),
       'products whose category did not match ref_category'
FROM stg_products WHERE category IS NULL

UNION ALL SELECT 'unparseable_signup_date', 'WARN', count(*),
       'customers whose signup_date matched none of the three known formats'
FROM stg_customers WHERE signup_date IS NULL

UNION ALL SELECT 'missing_list_price', 'WARN', count(*),
       'fact rows with no price-log version covering the order date'
FROM fct_order_item WHERE list_price_at_order IS NULL

UNION ALL SELECT 'customer_missing_country', 'WARN', count(*),
       'customers landing in the Unknown country bucket'
FROM dim_customer WHERE country = 'Unknown';
