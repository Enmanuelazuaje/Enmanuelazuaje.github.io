# KPI Toolkit (TypeScript)

Strictly typed, dependency-free functions that a dashboard needs behind its KPI cards.

| Function | What it does |
|---|---|
| `growthRate`, `cagr` | Period-over-period and compound annual growth |
| `marginPct` | Gross margin |
| `movingAverage` | Trailing moving average with warm-up `null`s |
| `percentile` | Same result as Excel `PERCENTILE.INC` |
| `groupBy` | SQL-style `GROUP BY` with sum / avg / min / max / count |
| `summarize` | One call → totals, margin, revenue by region and month, month-over-month growth |

```bash
npm ci
npm test        # compiles with tsc (strict) and runs 8 tests with node:test
```
