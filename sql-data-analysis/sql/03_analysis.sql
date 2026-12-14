-- ===========================================================================
-- LAYER 3 — ANALYSIS
-- ---------------------------------------------------------------------------
-- Purpose : the questions the business actually asks, each one a named view.
-- Why views: an analysis that lives in someone's SQL client is an analysis
--           that will be re-derived slightly differently next quarter. Naming
--           it makes the definition of "revenue" a thing the team agrees on
--           once, in code review, instead of every time it is reported.
--
-- Style: CTEs named after what they mean, never t1/t2/a/b. A query you have to
-- decode is a query nobody will maintain.
-- ===========================================================================


-- ---------------------------------------------------------------------------
-- Revenue base — the single definition of "a sale that counts"
-- ---------------------------------------------------------------------------
-- Every view below builds on this one. If the business changes its mind about
-- whether refunds count, it changes here and nowhere else.
CREATE OR REPLACE VIEW rev_base AS
SELECT *
FROM fct_order_item
WHERE counts_as_revenue;


-- ---------------------------------------------------------------------------
-- 1. Monthly revenue, month-over-month growth, running total, moving average
-- Grain: one row per month.
-- ---------------------------------------------------------------------------
-- Note the LEFT JOIN from a generated month spine. Grouping the fact directly
-- would drop any month with zero sales, and a month-over-month calculation
-- that silently skips a month is worse than no calculation at all.
CREATE OR REPLACE VIEW analysis_monthly_revenue AS
WITH month_spine AS (
    SELECT DISTINCT month_start FROM dim_date
),
monthly AS (
    SELECT
        s.month_start                                          AS month,
        coalesce(sum(r.net_revenue), 0)::DECIMAL(14, 2)        AS net_revenue,
        coalesce(sum(r.gross_margin), 0)::DECIMAL(14, 2)       AS gross_margin,
        count(DISTINCT r.order_id)                             AS orders,
        count(DISTINCT r.customer_sk)                          AS active_customers
    FROM month_spine s
    LEFT JOIN rev_base r ON r.order_date >= s.month_start
                        AND r.order_date <  s.month_start + INTERVAL 1 MONTH
    GROUP BY s.month_start
)
SELECT
    month,
    net_revenue,
    gross_margin,
    orders,
    active_customers,
    -- Ratio computed from summed components, never averaged from stored ratios
    round(100.0 * gross_margin / nullif(net_revenue, 0), 1)     AS margin_pct,
    round(net_revenue / nullif(orders, 0), 2)                   AS avg_order_value,

    lag(net_revenue) OVER w                                     AS prev_month_revenue,
    round(100.0 * (net_revenue - lag(net_revenue) OVER w)
          / nullif(lag(net_revenue) OVER w, 0), 1)              AS mom_growth_pct,

    sum(net_revenue) OVER (ORDER BY month
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)       AS running_total,
    round(avg(net_revenue) OVER (ORDER BY month
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2)           AS rolling_3m_avg
FROM monthly
WINDOW w AS (ORDER BY month)
ORDER BY month;


-- ---------------------------------------------------------------------------
-- 2. Cohort retention
-- Grain: one row per (cohort_month, months_since_signup).
-- ---------------------------------------------------------------------------
-- The classic. Two things people get wrong:
--   - Cohorting on first ORDER date instead of signup date, which hides the
--     customers who signed up and never bought — usually the interesting ones.
--   - Letting the matrix be sparse. A cohort with no activity in month 3 must
--     show 0, not vanish; otherwise the curve looks better than it is. Hence
--     the CROSS JOIN against a dense offset spine.
CREATE OR REPLACE VIEW analysis_cohort_retention AS
WITH cohorts AS (
    SELECT customer_sk, signup_month AS cohort_month
    FROM dim_customer
    WHERE signup_month IS NOT NULL
),
cohort_size AS (
    SELECT cohort_month, count(*) AS cohort_customers
    FROM cohorts
    GROUP BY cohort_month
),
activity AS (
    SELECT DISTINCT
        c.cohort_month,
        c.customer_sk,
        date_diff('month', c.cohort_month, date_trunc('month', r.order_date)) AS months_since
    FROM rev_base r
    JOIN cohorts c USING (customer_sk)
    WHERE r.order_date >= c.cohort_month
),
last_observed_month AS (
    SELECT max(date_trunc('month', order_date))::DATE AS month FROM rev_base
),
offset_spine AS (
    SELECT cs.cohort_month, o.months_since
    FROM cohort_size cs
    CROSS JOIN (SELECT unnest(generate_series(0, 12)) AS months_since) o
    -- Only offsets that have actually elapsed. A dense spine is right, but
    -- densifying past the end of the data reports "0% retention" for months
    -- that have not happened yet — which reads as churn and is not. This is
    -- the difference between a zero and a NULL, and cohort charts live or die
    -- on it.
    WHERE cs.cohort_month + to_months(o.months_since::INTEGER)
          <= (SELECT month FROM last_observed_month)
)
SELECT
    s.cohort_month,
    s.months_since,
    z.cohort_customers,
    count(a.customer_sk)                                             AS retained_customers,
    round(100.0 * count(a.customer_sk) / z.cohort_customers, 1)      AS retention_pct
FROM offset_spine s
JOIN cohort_size z USING (cohort_month)
LEFT JOIN activity a
       ON a.cohort_month = s.cohort_month
      AND a.months_since = s.months_since
GROUP BY s.cohort_month, s.months_since, z.cohort_customers
ORDER BY s.cohort_month, s.months_since;


-- ---------------------------------------------------------------------------
-- 3. RFM segmentation
-- Grain: one row per customer.
-- ---------------------------------------------------------------------------
-- Recency / Frequency / Monetary, scored 1-5 by quintile. NTILE is used
-- instead of hard-coded thresholds so the segmentation re-scales itself as the
-- business grows — a threshold of "spent > $5,000" rots within two quarters.
-- Recency is scored DESC because a smaller number of days is better.
CREATE OR REPLACE VIEW analysis_customer_rfm AS
WITH as_of AS (
    SELECT max(order_date) AS snapshot_date FROM rev_base
),
per_customer AS (
    SELECT
        r.customer_sk,
        date_diff('day', max(r.order_date), (SELECT snapshot_date FROM as_of)) AS recency_days,
        count(DISTINCT r.order_id)                       AS frequency_orders,
        sum(r.net_revenue)::DECIMAL(14, 2)               AS monetary_value
    FROM rev_base r
    GROUP BY r.customer_sk
),
scored AS (
    SELECT
        *,
        ntile(5) OVER (ORDER BY recency_days DESC)       AS r_score,
        ntile(5) OVER (ORDER BY frequency_orders)        AS f_score,
        ntile(5) OVER (ORDER BY monetary_value)          AS m_score
    FROM per_customer
)
SELECT
    d.customer_id,
    d.country,
    s.recency_days,
    s.frequency_orders,
    s.monetary_value,
    s.r_score, s.f_score, s.m_score,
    s.r_score + s.f_score + s.m_score                    AS rfm_total,
    CASE
        WHEN s.r_score >= 4 AND s.f_score >= 4 THEN 'Champion'
        WHEN s.r_score >= 4 AND s.f_score <= 2 THEN 'New / promising'
        WHEN s.r_score <= 2 AND s.f_score >= 4 THEN 'At risk — was valuable'
        WHEN s.r_score <= 2 AND s.f_score <= 2 THEN 'Lapsed'
        ELSE 'Steady'
    END                                                  AS segment
FROM scored s
JOIN dim_customer d USING (customer_sk)
ORDER BY s.monetary_value DESC;


-- ---------------------------------------------------------------------------
-- 4. Top 3 products per category
-- Grain: one row per (category, rank).
-- ---------------------------------------------------------------------------
-- Top-N-per-group. QUALIFY filters on the window function directly — the same
-- result as wrapping the whole thing in a subquery and adding WHERE rn <= 3,
-- with one less level of nesting to read.
CREATE OR REPLACE VIEW analysis_top_products_by_category AS
SELECT
    p.category,
    p.product_id,
    p.product_name,
    sum(r.net_revenue)::DECIMAL(14, 2)                   AS net_revenue,
    sum(r.quantity)::BIGINT                              AS units_sold,
    row_number() OVER (PARTITION BY p.category
                       ORDER BY sum(r.net_revenue) DESC) AS rank_in_category,
    round(100.0 * sum(r.net_revenue)
          / sum(sum(r.net_revenue)) OVER (PARTITION BY p.category), 1) AS pct_of_category
FROM rev_base r
JOIN dim_product p USING (product_sk)
GROUP BY p.category, p.product_id, p.product_name
QUALIFY rank_in_category <= 3
ORDER BY p.category, rank_in_category;


-- ---------------------------------------------------------------------------
-- 5. Revenue concentration (Pareto)
-- Grain: one row per customer, ordered by revenue descending.
-- ---------------------------------------------------------------------------
-- Answers "how much of our revenue depends on how few customers" — the
-- question behind most retention budgets.
CREATE OR REPLACE VIEW analysis_revenue_pareto AS
WITH per_customer AS (
    SELECT customer_sk, sum(net_revenue)::DECIMAL(14, 2) AS net_revenue
    FROM rev_base
    GROUP BY customer_sk
)
SELECT
    d.customer_id,
    c.net_revenue,
    row_number() OVER (ORDER BY c.net_revenue DESC)      AS revenue_rank,
    round(100.0 * row_number() OVER (ORDER BY c.net_revenue DESC)
          / count(*) OVER (), 1)                         AS pct_of_customers,
    round(100.0 * sum(c.net_revenue) OVER (ORDER BY c.net_revenue DESC
              ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
          / sum(c.net_revenue) OVER (), 1)               AS cumulative_pct_of_revenue
FROM per_customer c
JOIN dim_customer d USING (customer_sk)
ORDER BY revenue_rank;


-- ---------------------------------------------------------------------------
-- 6. Repeat purchase interval
-- Grain: one row per (customer, consecutive order pair).
-- ---------------------------------------------------------------------------
-- LEAD over each customer's order dates. Feeds the answer to "when should the
-- win-back email go out?" — which is a percentile of this distribution, not a
-- round number somebody liked.
CREATE OR REPLACE VIEW analysis_repeat_purchase_gap AS
WITH customer_orders AS (
    SELECT DISTINCT customer_sk, order_id, order_date
    FROM rev_base
),
gaps AS (
    SELECT
        customer_sk,
        order_date,
        lead(order_date) OVER (PARTITION BY customer_sk ORDER BY order_date) AS next_order_date,
        row_number() OVER (PARTITION BY customer_sk ORDER BY order_date)     AS order_seq
    FROM customer_orders
)
SELECT
    d.customer_id,
    g.order_seq,
    g.order_date,
    g.next_order_date,
    date_diff('day', g.order_date, g.next_order_date)    AS days_to_next_order
FROM gaps g
JOIN dim_customer d USING (customer_sk)
WHERE g.next_order_date IS NOT NULL
ORDER BY d.customer_id, g.order_seq;


-- ---------------------------------------------------------------------------
-- 7. Discount leakage  (the payoff of the Type 2 dimension)
-- Grain: one row per month.
-- ---------------------------------------------------------------------------
-- Compares what was charged against the list price that was live ON THE DAY
-- OF THE ORDER. Against a Type 1 dimension this number is meaningless: last
-- week's price change would rewrite every historical discount in the report.
CREATE OR REPLACE VIEW analysis_discount_leakage AS
SELECT
    date_trunc('month', order_date)::DATE                AS month,
    sum(quantity * list_price_at_order)::DECIMAL(14, 2)  AS revenue_at_list_price,
    sum(net_revenue)::DECIMAL(14, 2)                     AS actual_net_revenue,
    (sum(quantity * list_price_at_order) - sum(net_revenue))::DECIMAL(14, 2) AS leakage_amount,
    round(100.0 * (sum(quantity * list_price_at_order) - sum(net_revenue))
          / nullif(sum(quantity * list_price_at_order), 0), 1)               AS leakage_pct
FROM rev_base
WHERE list_price_at_order IS NOT NULL
GROUP BY 1
ORDER BY 1;
