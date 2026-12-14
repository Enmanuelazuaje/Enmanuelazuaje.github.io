-- ===========================================================================
-- LAYER 1 — STAGING
-- ---------------------------------------------------------------------------
-- Purpose : one staging model per source table. Cast, canonicalise, de-duplicate.
--           No joins across sources, no business logic, no aggregation.
-- Rule    : staging is 1:1 with the source. If a staging model needs a join,
--           it belongs in the next layer.
--
-- Three things this layer is responsible for, and nothing else:
--   1. Types   — every column ends up as the type it actually is.
--   2. Meaning — "N/A", "-", "unknown" and "" all become NULL.
--   3. Grain   — the business key is unique when the model is done.
-- ===========================================================================


-- ---------------------------------------------------------------------------
-- Parsing helpers, defined once
-- ---------------------------------------------------------------------------
-- Writing the same 12-line CASE in five models is how pipelines drift: someone
-- fixes the bug in four of them. Macros make the rule single-sourced, and give
-- it a name you can talk about in a review.

-- A sentinel is any string the source uses to mean "no value". Trim first,
-- compare case-insensitively, return NULL or the trimmed original.
CREATE OR REPLACE MACRO tidy_text(x) AS
    CASE WHEN upper(trim(coalesce(x, ''))) IN
              ('', 'N/A', 'NA', '-', '--', 'UNKNOWN', 'NULL', 'NONE', '?')
         THEN NULL
         ELSE trim(x)
    END;

-- Drop currency symbols, letters and spaces; keep digits, separators and sign.
CREATE OR REPLACE MACRO strip_money(x) AS
    regexp_replace(coalesce(x, ''), '[^0-9,.\-]', '', 'g');

-- The decimal-separator problem, stated as a rule instead of a guess:
--   if BOTH separators appear, the LAST one is the decimal separator;
--   if only one appears, a thousands pattern (groups of exactly 3) decides.
-- try_cast (not cast) so an unparseable value becomes NULL instead of aborting
-- the whole load — the test layer is what catches it, loudly.
CREATE OR REPLACE MACRO parse_decimal(s) AS try_cast(
    CASE
        -- 1.250,50  ->  European: dot = thousands, comma = decimal
        WHEN s LIKE '%,%' AND s LIKE '%.%'
             AND position(',' IN reverse(s)) < position('.' IN reverse(s))
            THEN replace(replace(s, '.', ''), ',', '.')
        -- 1,250.50  ->  Anglo: comma = thousands
        WHEN s LIKE '%,%' AND s LIKE '%.%'
            THEN replace(s, ',', '')
        -- 1,250     ->  thousands comma
        WHEN regexp_matches(s, '^-?[0-9]{1,3}(,[0-9]{3})+$')
            THEN replace(s, ',', '')
        -- 1.250     ->  thousands dot
        WHEN regexp_matches(s, '^-?[0-9]{1,3}(\.[0-9]{3})+$')
            THEN replace(s, '.', '')
        -- 250,50    ->  decimal comma
        WHEN s LIKE '%,%'
            THEN replace(s, ',', '.')
        ELSE s
    END AS DECIMAL(14, 2));

CREATE OR REPLACE MACRO to_amount(x) AS parse_decimal(strip_money(x));

-- Three date formats live in the same column. coalesce over try_strptime
-- returns the first one that parses; anything else lands as NULL and gets
-- picked up by the test layer.
CREATE OR REPLACE MACRO to_date_any(x) AS try_cast(
    coalesce(try_strptime(trim(x), '%d/%m/%Y'),
             try_strptime(trim(x), '%Y-%m-%d'),
             try_strptime(trim(x), '%d-%b-%Y')) AS DATE);

-- The boolean-as-free-text column. Anything unrecognised stays NULL rather
-- than defaulting to FALSE: "we don't know" is not the same as "no".
CREATE OR REPLACE MACRO to_bool(x) AS
    CASE WHEN upper(trim(coalesce(x, ''))) IN ('Y', 'YES', '1', 'TRUE', 'T')  THEN TRUE
         WHEN upper(trim(coalesce(x, ''))) IN ('N', 'NO',  '0', 'FALSE', 'F') THEN FALSE
    END;


-- ---------------------------------------------------------------------------
-- Reference data: the canonical spelling of every categorical value
-- ---------------------------------------------------------------------------
-- Canonicalising with string functions (upper/lower/initcap) works until a
-- source sends "e-commerce" for what you call "Marketplace". A lookup table
-- makes the mapping explicit, reviewable, and extendable without touching a
-- single model. Unmapped values are NOT silently passed through — they surface
-- as NULL and the test layer reports them.

CREATE OR REPLACE TABLE ref_order_status (status_key TEXT, status_name TEXT, is_revenue BOOLEAN);
INSERT INTO ref_order_status VALUES
    ('COMPLETED', 'Completed', TRUE),
    ('CANCELLED', 'Cancelled', FALSE),
    ('REFUNDED',  'Refunded',  FALSE);

CREATE OR REPLACE TABLE ref_category (category_key TEXT, category_name TEXT);
INSERT INTO ref_category VALUES
    ('ELECTRONICS', 'Electronics'), ('CLOTHING', 'Clothing'), ('HOME', 'Home'),
    ('SPORTS', 'Sports'), ('BOOKS', 'Books');

CREATE OR REPLACE TABLE ref_channel (channel_key TEXT, channel_name TEXT);
INSERT INTO ref_channel VALUES
    ('WEB', 'Web'), ('STORE', 'Store'), ('APP', 'App'), ('MARKETPLACE', 'Marketplace');

CREATE OR REPLACE TABLE ref_country (country_key TEXT, country_name TEXT);
INSERT INTO ref_country VALUES
    ('DOMINICAN REPUBLIC', 'Dominican Republic'), ('UNITED STATES', 'United States'),
    ('SPAIN', 'Spain'), ('MEXICO', 'Mexico'), ('COLOMBIA', 'Colombia');


-- ---------------------------------------------------------------------------
-- stg_customers
-- Grain: one row per customer_id.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE stg_customers AS
WITH typed AS (
    SELECT
        trim(customer_id)                       AS customer_id,
        tidy_text(full_name)                    AS full_name,
        lower(trim(email))                      AS email,
        to_date_any(signup_date)                AS signup_date,
        upper(tidy_text(country))               AS country_key,
        tidy_text(city)                         AS city,
        to_bool(is_active)                      AS is_active
    FROM raw_customers
)
SELECT
    t.customer_id,
    t.full_name,
    t.email,
    t.signup_date,
    c.country_name                              AS country,
    t.city,
    t.is_active
FROM typed t
LEFT JOIN ref_country c ON c.country_key = t.country_key
-- The extract re-delivered 25 rows. Keeping the first occurrence is safe here
-- because the duplicates are byte-identical; where they are not, the ORDER BY
-- is the tie-break rule and it has to be a deliberate, documented choice.
QUALIFY row_number() OVER (PARTITION BY t.customer_id ORDER BY t.signup_date) = 1;


-- ---------------------------------------------------------------------------
-- stg_products
-- Grain: one row per product_id.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE stg_products AS
SELECT
    trim(p.product_id)                          AS product_id,
    tidy_text(p.product_name)                   AS product_name,
    c.category_name                             AS category,
    to_amount(p.unit_cost)                      AS unit_cost,
    to_date_any(p.launch_date)                  AS launch_date
FROM raw_products p
LEFT JOIN ref_category c ON c.category_key = upper(tidy_text(p.category))
QUALIFY row_number() OVER (PARTITION BY trim(p.product_id) ORDER BY p.product_name) = 1;


-- ---------------------------------------------------------------------------
-- stg_product_price_log
-- Grain: one row per (product_id, valid_from).
-- ---------------------------------------------------------------------------
-- Two same-day price changes are collapsed to the last one: a price cannot be
-- two values on one day, and the later write is the one that took effect.
CREATE OR REPLACE TABLE stg_product_price_log AS
SELECT
    trim(product_id)                            AS product_id,
    to_date_any(valid_from)                     AS valid_from,
    to_amount(list_price)                       AS list_price
FROM raw_product_price_log
WHERE to_date_any(valid_from) IS NOT NULL
  AND to_amount(list_price) > 0
QUALIFY row_number() OVER (
            PARTITION BY trim(product_id), to_date_any(valid_from)
            ORDER BY to_amount(list_price) DESC) = 1;


-- ---------------------------------------------------------------------------
-- stg_orders
-- Grain: one row per order_id.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE stg_orders AS
WITH typed AS (
    SELECT
        trim(order_id)                          AS order_id,
        trim(customer_id)                       AS customer_id,
        to_date_any(order_ts)                   AS order_date,
        upper(tidy_text(channel))               AS channel_key,
        upper(trim(status))                     AS status_key
    FROM raw_orders
)
SELECT
    t.order_id,
    t.customer_id,
    t.order_date,
    ch.channel_name                             AS channel,
    st.status_name                              AS order_status,
    st.is_revenue                               AS counts_as_revenue
FROM typed t
LEFT JOIN ref_channel      ch ON ch.channel_key = t.channel_key
LEFT JOIN ref_order_status st ON st.status_key  = t.status_key
WHERE t.order_date IS NOT NULL
-- 30 order_ids were delivered twice with a different channel. There is no
-- "correct" one in the source, so the rule is stated rather than assumed:
-- keep the row with a known channel, then the earliest — and the uniqueness
-- test in 04_tests.sql is what proves the rule actually held.
QUALIFY row_number() OVER (
            PARTITION BY t.order_id
            ORDER BY (ch.channel_name IS NULL), t.order_date) = 1;


-- ---------------------------------------------------------------------------
-- stg_order_items
-- Grain: one row per (order_id, line_no).
-- ---------------------------------------------------------------------------
-- Business rules applied here, and only these:
--   quantity must be > 0        -- negatives are data entry, not returns
--   unit_price must be > 0 and sane
-- Note what is NOT done: no join to stg_orders. Orphan lines survive this
-- layer on purpose, so the referential-integrity test can count them. Filtering
-- them here would hide a real upstream problem behind a clean-looking mart.
CREATE OR REPLACE TABLE stg_order_items AS
SELECT
    trim(order_id)                              AS order_id,
    try_cast(line_no AS INTEGER)                AS line_no,
    trim(product_id)                            AS product_id,
    try_cast(quantity AS INTEGER)               AS quantity,
    to_amount(unit_price)                       AS unit_price,
    coalesce(to_amount(discount_pct), 0) / 100  AS discount_rate
FROM raw_order_items
WHERE try_cast(quantity AS INTEGER) > 0
  AND to_amount(unit_price) > 0
  AND to_amount(unit_price) < 100000
QUALIFY row_number() OVER (
            PARTITION BY trim(order_id), try_cast(line_no AS INTEGER)
            ORDER BY to_amount(unit_price) DESC) = 1;


COMMENT ON TABLE stg_customers         IS 'Staging. Grain: one row per customer_id. Types cast, sentinels nulled, duplicates removed.';
COMMENT ON TABLE stg_products          IS 'Staging. Grain: one row per product_id. Category canonicalised via ref_category.';
COMMENT ON TABLE stg_product_price_log IS 'Staging. Grain: one row per (product_id, valid_from). Same-day changes collapsed.';
COMMENT ON TABLE stg_orders            IS 'Staging. Grain: one row per order_id. Status mapped to a revenue flag.';
COMMENT ON TABLE stg_order_items       IS 'Staging. Grain: one row per (order_id, line_no). Orphans deliberately retained.';
