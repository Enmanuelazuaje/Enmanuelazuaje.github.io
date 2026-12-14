-- Staging: one row per session from the GA4 BigQuery export, with its traffic source.
-- Source: the public GA4 sample  bigquery-public-data.ga4_obfuscated_sample_ecommerce
CREATE OR REPLACE TABLE marketing.stg_sessions
PARTITION BY session_date
CLUSTER BY channel AS
WITH events AS (
  SELECT
    PARSE_DATE('%Y%m%d', event_date)                                         AS session_date,
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id,
    event_name,
    traffic_source.source                                                    AS source,
    traffic_source.medium                                                    AS medium,
    traffic_source.name                                                      AS campaign,
    device.category                                                          AS device,
    geo.country                                                              AS country,
    ecommerce.purchase_revenue_in_usd                                        AS revenue
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
)
SELECT
  session_date,
  CONCAT(user_pseudo_id, '-', CAST(session_id AS STRING))                     AS session_key,
  user_pseudo_id,
  ANY_VALUE(source)   AS source,
  ANY_VALUE(medium)   AS medium,
  ANY_VALUE(campaign) AS campaign,
  ANY_VALUE(device)   AS device,
  ANY_VALUE(country)  AS country,
  -- Default channel grouping, simplified
  CASE
    WHEN ANY_VALUE(medium) = 'organic'                           THEN 'Organic Search'
    WHEN ANY_VALUE(medium) IN ('cpc', 'ppc', 'paidsearch')       THEN 'Paid Search'
    WHEN ANY_VALUE(medium) = 'referral'                          THEN 'Referral'
    WHEN ANY_VALUE(medium) = 'email'                             THEN 'Email'
    WHEN ANY_VALUE(source) = '(direct)'                          THEN 'Direct'
    ELSE 'Other'
  END                                                                         AS channel,
  COUNTIF(event_name = 'page_view')                                           AS pageviews,
  COUNTIF(event_name = 'add_to_cart') > 0                                     AS added_to_cart,
  COUNTIF(event_name = 'begin_checkout') > 0                                  AS began_checkout,
  COUNTIF(event_name = 'purchase') > 0                                        AS purchased,
  IFNULL(SUM(revenue), 0)                                                     AS revenue
FROM events
WHERE session_id IS NOT NULL
GROUP BY session_date, session_key, user_pseudo_id;
