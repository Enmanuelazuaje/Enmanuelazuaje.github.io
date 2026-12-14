# SQL for Analytics — a warehouse, not a pile of queries

Five messy CSV extracts → a tested star schema → the questions the business
actually asks. Runs on **DuckDB**, so `git clone` and one command is the whole
setup.

---

## Run it

```bash
py -m pip install -r requirements.txt
```

```bash
py seed_data.py
```

```bash
py build.py
```

```bash
py viz.py
```

Or open **`presentation.ipynb`** in VS Code and hit **Run All**.

`build.py` **exits non-zero if any ERROR-severity test fails.** That is the
point of the whole thing: a build that produces a broken warehouse and reports
success is worse than one that crashes, because the broken numbers reach a
dashboard before anyone notices.

---

## Architecture

```
   data/*.csv
       │
       ▼
┌──────────────────┐  00_raw_load.sql
│  raw_*           │  Land it untouched. all_varchar. This is the audit trail.
└────────┬─────────┘
         ▼
┌──────────────────┐  01_staging.sql
│  stg_*  ref_*    │  Cast, canonicalise, de-duplicate. 1:1 with the source.
└────────┬─────────┘
         ▼
┌──────────────────┐  02_marts.sql
│  dim_* / fct_*   │  Star schema. Surrogate keys. Declared grain. SCD Type 2.
└────────┬─────────┘
         ▼
┌──────────────────┐  03_analysis.sql
│  analysis_*      │  Named views. One agreed definition of "revenue".
└────────┬─────────┘
         ▼
┌──────────────────┐  04_tests.sql
│  test_results    │  ERROR fails the build. WARN says the source is drifting.
└──────────────────┘
```

Filename order **is** the dependency graph. No orchestrator needed at this
size, and no ambiguity about what runs when.

| File | What it holds |
|---|---|
| `seed_data.py` | Builds the raw extracts with 8 controlled defects, fixed seed |
| `sql/00_raw_load.sql` | Landing zone, `all_varchar` |
| `sql/01_staging.sql` | Parsing macros, reference data, `stg_*` models |
| `sql/02_marts.sql` | `dim_*`, `fct_order_item`, SCD Type 2 |
| `sql/03_analysis.sql` | Seven analysis views |
| `sql/04_tests.sql` | 16 assertions |
| `build.py` | Orchestration, test gate, CSV exports |
| `viz.py` | Three charts, all series computed in SQL |
| `presentation.ipynb` | The walkthrough, outputs already executed |
| `SCRIPT.md` | Speaker notes + the questions this invites |

---

## What the raw data does to you

| # | Defect | Where it is handled |
|---|---|---|
| 1 | Three date formats in one column | `to_date_any` macro |
| 2 | Money as `"$ 1.250,50"`, `"1,250.50"`, `"USD 420.10"` | `to_amount` macro |
| 3 | Nulls disguised as `"N/A"`, `"-"`, `"unknown"`, `""` | `tidy_text` macro |
| 4 | One category spelled five ways | `ref_*` lookup tables |
| 5 | `order_id` delivered twice with different values | `QUALIFY row_number()` with a documented tie-break |
| 6 | Order lines pointing at orders that don't exist | fact `INNER JOIN` + `orphan_order_lines` test |
| 7 | Negative quantities, price `999999` | business rules in `stg_order_items` |
| 8 | Boolean stored as `Y/N/yes/1/true/""` | `to_bool` macro, unknown stays `NULL` |

**Parsing rules are macros, defined once.** Writing the same 12-line `CASE` in
five models is how pipelines drift: someone fixes the bug in four of them.

---

## The model

`fct_order_item` — **grain: one row per order line.** That sentence answers
every question about the table: can I sum this, will this join fan out, what
does `count(*)` mean.

Measures stored are additive at that grain (`net_revenue`, `cost_amount`,
`gross_margin`). Ratios are **not** stored: averaging a stored percentage
across rows gives the wrong answer, so `margin_pct` is computed at query time
from summed components.

### Slowly Changing Dimension, Type 2

`dim_product_version` gives every product a version history with closed,
non-overlapping validity intervals. The fact joins to the version that was live
**on the order date**, so an order from March 2024 is valued at March 2024's
list price.

Two details separate a working SCD2 from a broken one, and both are asserted in
the tests:

1. **No version is created when the value didn't change** — a price log
   re-states the same number constantly; without the `LAG` filter you get
   phantom versions.
2. **`valid_to` is the day before the next version starts** — closed intervals,
   so `BETWEEN` is safe and the overlap test can prove it.

This is what makes `analysis_discount_leakage` meaningful. Against a Type 1
dimension, last week's price change would silently rewrite every historical
discount in the report.

---

## The analysis views

| View | Technique |
|---|---|
| `analysis_monthly_revenue` | `LAG`, running total, rolling mean, off a gapless month spine |
| `analysis_cohort_retention` | cohort matrix, dense spine, truncated at the last observed month |
| `analysis_customer_rfm` | `NTILE(5)` quintiles → segment labels |
| `analysis_top_products_by_category` | top-N per group via `QUALIFY` |
| `analysis_revenue_pareto` | cumulative share of revenue by customer rank |
| `analysis_repeat_purchase_gap` | `LEAD` over each customer's order dates |
| `analysis_discount_leakage` | list price at order date vs actual — the SCD2 payoff |

Two judgment calls worth naming, because they are where cohort charts usually
go wrong:

- **Cohorting on signup date, not first order date.** Cohorting on first order
  hides everyone who signed up and never bought — usually the interesting group.
- **The matrix is dense, but only up to the last observed month.** Filling
  future months with `0` reports churn for a period that hasn't happened yet.
  A zero and a `NULL` are not the same thing.

---

## Tests

16 assertions, each a query returning the number of failing rows. Zero is a
pass. No framework, on purpose: a test that is just SQL can be run by anyone,
in any client, against production, without installing anything.

- **ERROR** — grain uniqueness, referential integrity, not-null, non-negative
  revenue, both SCD2 invariants, and **reconciliation** (fact line count vs
  staged lines with a matching order).
- **WARN** — orphan lines, unmapped channels, unparseable dates. Real and
  expected on this feed. Tests that only ever pass are decoration.

If I could keep only one test it would be reconciliation: it catches the join
that fans out, the filter that quietly drops rows, and the duplicate that
survived — even when every uniqueness and not-null test passes.
