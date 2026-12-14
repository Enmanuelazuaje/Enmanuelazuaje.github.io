-- Mart: the single table Looker Studio connects to. One row per day x channel x device.
-- Store counts and sums only; ratios are calculated fields in Looker Studio so they
-- re-aggregate correctly when the user filters or changes the date range.
CREATE OR REPLACE TABLE marketing.mart_channel_daily
PARTITION BY session_date AS
SELECT
  session_date,
  channel,
  device,
  country,
  COUNT(*)                          AS sessions,
  COUNT(DISTINCT user_pseudo_id)    AS users,
  SUM(pageviews)                    AS pageviews,
  COUNTIF(added_to_cart)            AS cart_sessions,
  COUNTIF(began_checkout)           AS checkout_sessions,
  COUNTIF(purchased)                AS purchase_sessions,
  ROUND(SUM(revenue), 2)            AS revenue
FROM marketing.stg_sessions
GROUP BY 1, 2, 3, 4;
