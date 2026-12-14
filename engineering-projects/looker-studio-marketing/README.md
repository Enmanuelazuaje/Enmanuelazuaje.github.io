# Marketing Performance Dashboard — Looker Studio on BigQuery

The data model and metric definitions behind a GA4 marketing dashboard in Looker Studio,
built on Google's public GA4 e-commerce sample, so anyone can reproduce it for free.

```
GA4 BigQuery export (events_*)            ~4M events, nested event_params
        │  sql/01_stg_sessions.sql        unnest params, sessionize, channel grouping
        ▼
marketing.stg_sessions                     one row per session, partitioned + clustered
        │  sql/02_mart_channel_daily.sql  aggregate to day × channel × device × country
        ▼
marketing.mart_channel_daily               the only table Looker Studio reads
        │  calculated_fields.md           ratios built from sums
        ▼
Looker Studio: Overview · Channels · Funnel
```

| File | Purpose |
|---|---|
| `sql/01_stg_sessions.sql` | Turns raw GA4 events into sessions: `UNNEST` of `event_params`, funnel flags, revenue, channel grouping |
| `sql/02_mart_channel_daily.sql` | Small aggregate table for fast, cheap dashboards |
| `sql/03_funnel_check.sql` | Data-quality assertions (funnel never widens, no missing days) |
| `calculated_fields.md` | Every Looker Studio formula, plus the 3-page layout and performance settings |

## Reproduce it

1. Open the BigQuery console in any GCP project (the sandbox is free) and create a dataset named `marketing`.
2. Run the files in `sql/` in order.
3. In Looker Studio: **Create → Data source → BigQuery → marketing.mart_channel_daily**.
4. Add the fields from `calculated_fields.md` and build the pages described there.

The dashboard itself is built in the Looker Studio interface, which cannot be stored as code.
This folder holds everything that can be: the SQL model, the metric definitions and the layout.
