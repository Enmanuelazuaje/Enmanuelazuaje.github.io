# Excel for Analytics — a model, not a spreadsheet

A dirty POS export becomes a governed star schema, an analysis layer and a
dashboard — inside one `.xlsx`, with a test sheet that proves every layer ties
back to the one below it.

**15 sheets · 53,182 formulas · 42 named ranges · 0 functions newer than Excel 2007.**

---

## Run it

```bash
py -m pip install -r requirements.txt
```

```bash
py generate_data.py
```

```bash
py build_workbook.py
```

```bash
py verify.py
```

The workbook lands in `output/Retail_Analytics_Workbook.xlsx`. Open it and press
**Ctrl+Alt+F9** once — openpyxl writes formulas without cached results, so the
first full recalculation happens on your machine.

`verify.py` exits non-zero if any formula references a name that does not
exist, a sheet that does not exist, or a function that postdates Excel 2007.
That last rule is not decoration; see *Compatibility* below.

---

## The pipeline

```
   data/raw_sales.csv                 912 lines, 8 classes of defect, on purpose
        │
   02_Raw_Import          bronze      the export, untouched — never sorted, never fixed
        │
   03_Staging_Clean       silver      parse · standardise · crosswalk · impute · dedupe · reject
        │                             ├── 04_Dim_Product    cost, list price, lifecycle
        │                             ├── 05_Dim_Customer   segment, region, tenure
        │                             └── 06_Dim_Calendar   547-day date spine
   07_Fact_Sales          gold        one row per order line · 30 columns · dimensions joined
        │
   08_Trend  09_Product  10_Customer  monthly P&L · Pareto/ABC · RFM
        │
   11_Dashboard           output      10 KPI tiles, 4 charts, a data-quality banner
        │
   13_QA_Controls         control     16 reconciliation tests across every hop
```

Staging has the **same grain as bronze**: 912 rows in, 912 rows out. It never
deletes a row, it classifies one. That single decision is what makes the reject
rate a measurable number instead of a rumour, and it is why check #1 on
`13_QA_Controls` can assert row counts are preserved end to end.

---

## What is in each sheet

| Sheet | Layer | What it does |
|---|---|---|
| `00_README` | control | Eight parameters wired to named ranges. Edit one cell, the workbook moves. |
| `01_Data_Dictionary` | control | Declared grain per table, field definitions, rejection rules in evaluation order. |
| `02_Raw_Import` | bronze | The export as received. Numeric-stored-as-text is highlighted, not fixed. |
| `03_Staging_Clean` | silver | 18 columns of cleaning and two crosswalk tables. |
| `04_Dim_Product` | silver | 24 SKUs. Cost and list price are the source of truth for COGS and imputation. |
| `05_Dim_Customer` | silver | 60 customers. Tenure and tier derived from the as-of parameter. |
| `06_Dim_Calendar` | silver | 547 days. Only the first date is typed; everything else is a formula. |
| `07_Fact_Sales` | gold | 30 columns. Rejected rows travel here too, carrying their status. |
| `08_Trend_Analysis` | gold | Monthly P&L, MoM, YoY, 3-month moving average, target variance, cohort counts. |
| `09_Product_Analysis` | gold | Contribution, tie-broken ranking, Pareto/ABC, discount leakage. |
| `10_Customer_Analysis` | gold | RFM by quintile, segment × region matrix, value per month. |
| `11_Dashboard` | output | Nothing is typed. Every tile resolves to the fact table. |
| `12_New_Records` | input | Validated entry form running the same reject cascade as staging. |
| `13_QA_Controls` | control | 16 tests, a load-outcome breakdown, completeness, price provenance. |
| `14_Appendix_SQL_M` | control | The same logic in SQL and Power Query M, and where Excel stops being right. |

---

## The techniques, basic to advanced

Everything on the left is the sort of thing a beginner writes. Everything on the
right is the same idea under load.

| Basic | Where it grows up |
|---|---|
| `TRIM` / `UPPER` / `PROPER` | A **round-trip** date parse: build the date, format it back to `yyyy-mm-dd`, and reject it unless it equals the source. `DATE(2024,13,2)` returns 2 Jan 2025 without complaining — this is what catches it |
| `VLOOKUP` | `INDEX`/`MATCH` against a **crosswalk table** — twelve source spellings of four channels collapse to four, and a thirteenth is a new row, not a new `IF` |
| `SUMIF` | `SUMIFS` with three criteria over named ranges, filled in two directions to build an 18 × 5 matrix from one formula |
| `COUNTIF` | `COUNTIFS($B$4:B4, B4, $F$4:F4, F4) > 1` — an **expanding range** that flags the second occurrence of a duplicate and spares the first |
| `IF` | An eight-deep **rule cascade** returning the first rule that failed, in an order that is documented and therefore auditable |
| `RANK` | `RANK + COUNTIF($H$6:H6, H6) - 1` — a **tie-broken rank** that is unique, so `INDEX`/`MATCH` can retrieve a top-10 list without collisions |
| `MAX` | `SUMPRODUCT(MAX((cust = id) * (status = "PASS") * dates))` — array logic with no helper column and no Ctrl+Shift+Enter |
| `COUNTA` | `SUMPRODUCT((COUNTIFS(Fact_Customer, Cust_ID, Fact_Month, $A6, …) > 0) * 1)` — **distinct active customers per month**, in one cell |
| A hardcoded 0.35 | `TargetGM`, a named range pointing at one blue cell on `00_README` |
| A pivot table | A formula grid you can click into, that does not need refreshing and cannot go stale |

Plus, on the presentation side: data bars, three-colour scales, icon sets,
formula-driven conditional formats, dropdown validation sourced from the
dimension tables, and four native charts pointed at the analysis sheets rather
than at copies of their numbers.

---

## Five decisions worth defending

**No function newer than Excel 2007.** No `XLOOKUP`, no `FILTER`, no `LET`, no
dynamic arrays. `INDEX`/`MATCH` and `SUMPRODUCT` do everything those functions do
here, and they do it on a locked-down corporate build, in LibreOffice and in
Google Sheets. "Advanced" is the technique, not the release notes.

**`AsOfDate` is a parameter, not `TODAY()`.** A report that returns a different
number tomorrow because nobody touched it is not a report. Recency, tenure and
product age all anchor to one editable cell.

**Rejects are separated from exclusions.** A cancelled order is not a data
defect. It leaves the measures as `EXCLUDED`; only genuine defects count as
`REJECT`, so the reject rate measures the loader and not the business.

**Imputed prices are labelled.** 21 rows arrive with no unit price. Staging
fills them from the price list and stamps `Imputed - price list`, and
`13_QA_Controls` publishes what share of revenue that represents. An analyst who
does not publish that table is publishing imputed numbers as if they were
measured. Four more rows carry a withdrawn SKU with nothing left to impute
from — those are rejected, because a guess with no basis is not a fallback.

**Row-level identities, not just totals.** Check #4 is
`SUMPRODUCT(ABS(Net - (Gross - Discount)))= 0`. A total can net two errors to
zero; a row-level identity cannot.

---

## The data

Synthetic, seeded (`SEED = 20260812` in `generate_data.py`), and reproducible
byte for byte. 24 products, 60 customers, 912 order lines across 18 months with
seasonality (November and December run ~1.35× the April baseline) and a growth
trend, so the YoY and moving-average columns have something to say.

The defects are injected deliberately and counted, so the workbook can be
audited against its own source: *N* injected must equal *N* reported. It does —
every row below was confirmed against a full evaluation of the built file.

| Injected | Rows | Reported | Caught by |
|---|---|---|---|
| Unknown SKU | 6 | 6 | referential integrity, product side |
| Unknown customer | 5 | 5 | referential integrity, customer side |
| Unparseable order date | 4 | 4 | round-trip date validation |
| Quantity zero or negative | 5 | 5 | rule cascade |
| Discount above policy ceiling | 6 | 6 | `MaxDiscount` parameter |
| Withdrawn SKU, no price to impute | 4 | 4 | imputation fails → reject |
| Duplicate order line | 12 | 12 | expanding-range `COUNTIFS` |
| Missing unit price (recoverable) | 21 | 21 | imputed from the price list, then labelled |
| Cosmetic (casing, padding, `$1,299.00`, `3 ` as text, 12 channel spellings) | ~630 | — | parsing and crosswalks |

A note on the reject-reason breakdown: the cascade reports the **first** rule a
row fails, so a duplicate that also has an unknown customer is attributed to the
customer. That is why QA check #15 compares against the *Duplicate Check* column
rather than the reason — the reason is an attribution, the flag is a fact.

---

## Files

```
excel-data-analysis/
├── generate_data.py     seeded source extracts + deliberate defects
├── build_workbook.py    the 15 sheets, formulas, formats, charts, names
├── style.py             one visual language: palette, number formats, components
├── verify.py            static audit — names, sheet refs, function vintage
├── data/                dim_product.csv · dim_customer.csv · raw_sales.csv
└── output/              Retail_Analytics_Workbook.xlsx
```

---

## A note on verification

The build machine has neither Excel nor LibreOffice, so "it opened fine" was not
available as evidence. Two things were done instead.

`verify.py` walks all 53,182 formulas and asserts every name, every sheet
reference and every function is real — the failure mode that actually happens
when a workbook is generated by a script. It is part of the repo and it fails
the build.

The workbook was then evaluated end to end with the
[`formulas`](https://pypi.org/project/formulas/) engine — 69,783 cells solved,
**zero** `#VALUE!`, `#REF!`, `#NAME?`, `#N/A`, `#DIV/0!` or `#NUM!` — and the
results checked against expectation:

| | |
|---|---|
| Net revenue | **$741,140** — identical on `08_Trend`, `09_Product`, `10_Customer`, the channel mix and the dashboard tile |
| All 16 QA tests | PASS |
| Rows loaded | 822 of 912 · reject rate 4.6%, inside the 6% tolerance |
| Injected vs reported defects | equal on all 7 hard rules |

That last check is the one that caught a real bug: `2024/13/02` was passing a
length guard, and `DATE()` was quietly turning it into 2 January 2025. The
round-trip parse now in `03_Staging_Clean!C` is the fix.

The workbook ships **without cached values** — openpyxl does not compute — so
the first full recalculation happens when you open it.
