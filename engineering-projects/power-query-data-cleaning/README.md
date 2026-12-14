# Power Query (M) Data Cleaning Toolkit

Reusable Power Query M code for the problems every analyst meets in Excel and Power BI exports:
messy names, mixed date formats, numbers with local separators, re-exported duplicate files.

| File | What it does |
|---|---|
| `queries/fnCleanText.pq` | Trims, collapses double spaces, removes control characters, Proper Case; blank → `null` |
| `queries/fnParseDate.pq` | Parses `yyyy-mm-dd`, `dd/mm/yyyy`, `yyyymmdd` and Excel serials; returns `null` instead of breaking the refresh |
| `queries/Sales_Clean.pq` | Combines every CSV in a folder, keeps the file name for lineage, cleans and types columns, accepts `1.234,50` and `15%`, **flags** data-quality issues instead of silently dropping rows, removes duplicate lines, computes net revenue |
| `queries/DimDate.pq` | Calendar dimension that always covers the data range, with ISO week and fiscal year |
| `sample_data/` | A small CSV containing each kind of problem the queries handle |

## Use it

1. Excel: **Data → Get Data → Launch Power Query Editor**. Power BI: **Transform data**.
2. Create the parameters `SourceFolder` (text) and `FiscalYearStartMonth` (number).
3. For each `.pq` file: **New Source → Blank Query → Advanced Editor**, paste, and name the query after the file.
4. Load `Sales_Clean` and `DimDate`, then relate `Sales_Clean[order_date]` → `DimDate[date]`.

What the sample file should give you:

| Row | Problem | Result |
|---|---|---|
| A-1001 | extra spaces, `45.000,00`, `10%` | `Maria Gomez`, 45000, 0.10, net 81,000 |
| A-1002 ×2 | duplicate export | kept once |
| A-1003 | `20260303`, qty 0 | date parsed, flagged `invalid quantity` |
| (blank id) | missing key | flagged `missing order_id` |
| A-1005 | `31/02/2026` | flagged `invalid date` |

M runs only inside Excel or Power BI, so these queries are not executed in CI. They are written to be pasted in and run as they are.
