-- ===========================================================================
-- LAYER 2 — MARTS  (dimensional model)
-- ---------------------------------------------------------------------------
-- Purpose : the tables an analyst actually queries. Conformed dimensions,
--           one fact table, surrogate keys, declared grain.
-- Shape   : star schema. Every measure lives in the fact; every attribute you
--           slice by lives in a dimension.
--
-- Naming convention used throughout:
--   dim_*    dimension           _sk  surrogate key (ours, meaningless, stable)
--   fct_*    fact                _id  natural / business key (theirs)
-- ===========================================================================


-- ---------------------------------------------------------------------------
-- dim_customer
-- Grain: one row per customer.  (Type 1 — attributes are overwritten.)
-- ---------------------------------------------------------------------------
-- Type 1 is the right call here: nobody asks "what was this customer's city at
-- the time of the order?". Compare with dim_product_version below, where the
-- historical value is the entire point.
CREATE OR REPLACE TABLE dim_customer AS
SELECT
    row_number() OVER (ORDER BY customer_id)    AS customer_sk,
    customer_id,
    full_name,
    email,
    signup_date,
    date_trunc('month', signup_date)::DATE      AS signup_month,
    coalesce(country, 'Unknown')                AS country,
    coalesce(city, 'Unknown')                   AS city,
    is_active
FROM stg_customers;


-- ---------------------------------------------------------------------------
-- dim_product
-- Grain: one row per product.  (Type 1.)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_product AS
SELECT
    row_number() OVER (ORDER BY product_id)     AS product_sk,
    product_id,
    product_name,
    coalesce(category, 'Uncategorised')         AS category,
    unit_cost,
    launch_date
FROM stg_products;


-- ---------------------------------------------------------------------------
-- dim_product_version   —   SLOWLY CHANGING DIMENSION, TYPE 2
-- Grain: one row per (product_id, version).  Validity is a closed interval.
-- ---------------------------------------------------------------------------
-- The problem this solves: an order placed in March 2024 must be valued at the
-- list price that was live in March 2024, not at today's price. Join a fact to
-- a Type 1 dimension and every historical margin silently rewrites itself the
-- next time someone changes a price.
--
-- Two details that separate a working SCD2 from a broken one:
--   1. No version is created when the value did not actually change. A price
--      log often re-states the same number; without the LAG filter you get
--      phantom versions and the "how many price changes did we make" answer
--      is wrong.
--   2. valid_to is the day BEFORE the next version starts, so the intervals
--      are closed and non-overlapping. BETWEEN then works, and the overlap
--      test in 04_tests.sql can prove it.
CREATE OR REPLACE TABLE dim_product_version AS
WITH changes_only AS (
    SELECT
        product_id,
        valid_from,
        list_price,
        lag(list_price) OVER (PARTITION BY product_id ORDER BY valid_from) AS prev_price
    FROM stg_product_price_log
),
versioned AS (
    SELECT
        product_id,
        valid_from,
        list_price,
        row_number() OVER (PARTITION BY product_id ORDER BY valid_from) AS version_no,
        lead(valid_from) OVER (PARTITION BY product_id ORDER BY valid_from) AS next_valid_from
    FROM changes_only
    WHERE prev_price IS NULL OR list_price <> prev_price      -- rule 1
)
SELECT
    row_number() OVER (ORDER BY product_id, version_no)         AS product_version_sk,
    product_id,
    version_no,
    list_price,
    valid_from,
    coalesce(next_valid_from - INTERVAL 1 DAY, DATE '9999-12-31')::DATE AS valid_to,  -- rule 2
    next_valid_from IS NULL                                     AS is_current
FROM versioned;


-- ---------------------------------------------------------------------------
-- dim_date
-- Grain: one row per calendar day covering the fact's full range.
-- ---------------------------------------------------------------------------
-- Generated, not derived from the fact. A date dimension built with
-- SELECT DISTINCT order_date has holes on the days nothing sold, and every
-- time series built on it silently skips them.
CREATE OR REPLACE TABLE dim_date AS
SELECT
    d::DATE                                     AS date_day,
    date_trunc('month', d)::DATE                AS month_start,
    year(d)                                     AS year,
    quarter(d)                                  AS quarter,
    month(d)                                    AS month,
    dayofweek(d)                                AS day_of_week,
    strftime(d, '%A')                           AS day_name,
    dayofweek(d) IN (0, 6)                      AS is_weekend
FROM generate_series(
        (SELECT min(order_date) FROM stg_orders),
        (SELECT max(order_date) FROM stg_orders),
        INTERVAL 1 DAY) AS t(d);


-- ---------------------------------------------------------------------------
-- fct_order_item
-- Grain: ONE ROW PER ORDER LINE.  (order_id, line_no)
-- ---------------------------------------------------------------------------
-- Declaring the grain in one sentence is the single most useful comment in a
-- warehouse. Every question about this table — can I sum this? will this join
-- fan out? — is answered by that line.
--
-- Measures are additive at this grain: gross_amount, discount_amount,
-- net_revenue, cost_amount, gross_margin. Ratios (margin %) are deliberately
-- NOT stored: averaging a stored percentage across rows gives the wrong
-- answer. Ratios get computed at query time from summed numerators and
-- denominators.
CREATE OR REPLACE TABLE fct_order_item AS
SELECT
    row_number() OVER (ORDER BY i.order_id, i.line_no)  AS order_item_sk,

    -- Degenerate dimensions: business keys kept on the fact for traceability
    i.order_id,
    i.line_no,

    -- Foreign keys
    c.customer_sk,
    p.product_sk,
    pv.product_version_sk,
    o.order_date,

    -- Context carried for convenience (denormalised on purpose: these are
    -- filtered on constantly and the fact is small enough that the join saved
    -- is worth more than the bytes spent)
    o.channel,
    o.order_status,
    o.counts_as_revenue,

    -- Additive measures
    i.quantity,
    i.unit_price,
    (i.quantity * i.unit_price)::DECIMAL(14, 2)                          AS gross_amount,
    (i.quantity * i.unit_price * i.discount_rate)::DECIMAL(14, 2)        AS discount_amount,
    (i.quantity * i.unit_price * (1 - i.discount_rate))::DECIMAL(14, 2)  AS net_revenue,
    (i.quantity * p.unit_cost)::DECIMAL(14, 2)                           AS cost_amount,
    (i.quantity * i.unit_price * (1 - i.discount_rate)
        - i.quantity * p.unit_cost)::DECIMAL(14, 2)                      AS gross_margin,

    -- What the catalogue said the price should have been, on the day of the
    -- order. The gap between this and unit_price is discount leakage.
    pv.list_price                                                        AS list_price_at_order

FROM stg_order_items i
-- INNER JOIN, and this is the load-bearing decision in the whole model: an
-- order line whose order does not exist cannot be attributed to a customer or
-- a date, so it cannot be in the fact. It is not dropped silently — the
-- orphan count is a test, and the test reports it every run.
JOIN stg_orders  o  ON o.order_id   = i.order_id
JOIN dim_customer c ON c.customer_id = o.customer_id
JOIN dim_product  p ON p.product_id  = i.product_id
-- Type 2 join: pick the version that was live on the order date.
LEFT JOIN dim_product_version pv
       ON pv.product_id = i.product_id
      AND o.order_date BETWEEN pv.valid_from AND pv.valid_to;


COMMENT ON TABLE dim_customer        IS 'Dimension (Type 1). Grain: one row per customer.';
COMMENT ON TABLE dim_product         IS 'Dimension (Type 1). Grain: one row per product.';
COMMENT ON TABLE dim_product_version IS 'Dimension (Type 2). Grain: one row per product version. Closed, non-overlapping validity intervals.';
COMMENT ON TABLE dim_date            IS 'Dimension. Grain: one row per calendar day. Generated, gapless.';
COMMENT ON TABLE fct_order_item      IS 'Fact. Grain: one row per order line (order_id, line_no). Measures additive at this grain; ratios computed at query time.';
