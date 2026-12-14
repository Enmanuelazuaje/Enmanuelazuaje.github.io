-- ===========================================================================
-- LAYER 0 — RAW / LANDING
-- ---------------------------------------------------------------------------
-- Purpose : land the upstream extracts exactly as delivered. No casting, no
--           renaming, no filtering. If a value is garbage, it stays garbage
--           here.
-- Grain   : identical to the source file, one row per delivered line.
-- Why     : the raw layer is the audit trail. When a number is questioned six
--           months from now, you need to prove what the source actually sent,
--           not what your pipeline decided it meant. Cleaning that happens
--           before landing is cleaning nobody can reproduce.
--
-- all_varchar = true is deliberate: it stops DuckDB from sniffing types and
-- silently turning "1,250.50" into NULL. We want the mess visible so the
-- staging layer can make an explicit decision about every column.
-- ===========================================================================

CREATE OR REPLACE TABLE raw_customers AS
SELECT * FROM read_csv('data/raw_customers.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE raw_products AS
SELECT * FROM read_csv('data/raw_products.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE raw_product_price_log AS
SELECT * FROM read_csv('data/raw_product_price_log.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('data/raw_orders.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE raw_order_items AS
SELECT * FROM read_csv('data/raw_order_items.csv', all_varchar = true, header = true);

COMMENT ON TABLE raw_customers         IS 'Landing: customer extract as delivered. One row per delivered line.';
COMMENT ON TABLE raw_products          IS 'Landing: product catalogue as delivered.';
COMMENT ON TABLE raw_product_price_log IS 'Landing: every list-price change. One row per (product, effective date).';
COMMENT ON TABLE raw_orders            IS 'Landing: order headers as delivered. Business key is NOT unique here.';
COMMENT ON TABLE raw_order_items       IS 'Landing: order lines as delivered. Contains orphan order_ids.';
