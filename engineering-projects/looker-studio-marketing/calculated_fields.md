# Looker Studio calculated fields

Create these on the `mart_channel_daily` data source (**Resource → Manage added data sources → Edit → Add a field**).
Ratios are built from sums, never averaged, so they stay correct at any level of filtering.

| Field | Formula | Format |
|---|---|---|
| Conversion rate | `SUM(purchase_sessions) / SUM(sessions)` | Percent |
| Add-to-cart rate | `SUM(cart_sessions) / SUM(sessions)` | Percent |
| Cart abandonment | `1 - SUM(purchase_sessions) / NULLIF(SUM(cart_sessions), 0)` | Percent |
| Revenue per session | `SUM(revenue) / SUM(sessions)` | Currency USD |
| Average order value | `SUM(revenue) / NULLIF(SUM(purchase_sessions), 0)` | Currency USD |
| Pages per session | `SUM(pageviews) / SUM(sessions)` | Number, 2 decimals |
| Channel group (short) | `CASE WHEN channel IN ("Paid Search") THEN "Paid" WHEN channel IN ("Organic Search","Referral","Direct") THEN "Free" ELSE "Other" END` | Text |

## Dashboard layout (3 pages)

1. **Overview** — scorecards (sessions, revenue, conversion rate, AOV) with comparison to the previous period; time series of sessions and revenue; date-range and channel controls.
2. **Channels** — table by channel with conditional formatting on conversion rate; bar chart of revenue per session by channel; device breakdown.
3. **Funnel** — sessions → cart → checkout → purchase as a bar funnel, filterable by channel and country; cart abandonment scorecard.

## Performance

- Connect to `mart_channel_daily` (a few thousand rows), never to the raw GA4 export.
- Turn on **data freshness = 12 hours** and use BigQuery BI Engine for sub-second charts.
- Partitioning by `session_date` means the date control prunes partitions and keeps query cost low.
