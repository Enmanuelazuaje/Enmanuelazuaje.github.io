-- Data-quality checks. Each query must return zero rows; schedule them and alert on any result.

-- 1) Funnel can never widen: checkout <= cart <= sessions, purchases <= checkouts
SELECT session_date, channel, device, country
FROM marketing.mart_channel_daily
WHERE checkout_sessions > cart_sessions
   OR cart_sessions > sessions
   OR purchase_sessions > checkout_sessions;

-- 2) No day missing from the range (gaps usually mean a failed export)
SELECT d AS missing_date
FROM UNNEST(GENERATE_DATE_ARRAY(
       (SELECT MIN(session_date) FROM marketing.mart_channel_daily),
       (SELECT MAX(session_date) FROM marketing.mart_channel_daily))) AS d
WHERE d NOT IN (SELECT DISTINCT session_date FROM marketing.mart_channel_daily);
