"""
build_workbook.py — assembles Retail_Analytics_Workbook.xlsx.

Fifteen sheets arranged as a pipeline: raw extract -> staging (clean + reject)
-> conformed star schema -> analysis -> dashboard, with a QA sheet that ties
every layer back to the one below it.

Design rules held throughout:

  * Nothing is hardcoded that could be a formula. The only literals in the
    workbook are the raw extract, the dimension masters, and eight parameters
    on 00_README. Change a parameter and all fifteen sheets move.
  * No function newer than Excel 2007. The workbook opens and calculates
    identically in Excel 2010+, Microsoft 365, LibreOffice and Google Sheets.
    Everything "advanced" here is technique, not version.
  * Named ranges over A1 soup, so SUMIFS(Fact_NetRevenue, Fact_Month, $A6,
    Fact_Status, "PASS") reads like the sentence it represents.

Run:  py build_workbook.py
"""

from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.formatting.rule import (CellIsRule, ColorScaleRule, DataBarRule,
                                      FormulaRule, IconSetRule)
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as CL
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

import style as S

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "output" / "Retail_Analytics_Workbook.xlsx"

# Sheet names. Numbered so the tab strip reads as the pipeline itself.
README = "00_README"
DICT = "01_Data_Dictionary"
RAW = "02_Raw_Import"
STG = "03_Staging_Clean"
DPROD = "04_Dim_Product"
DCUST = "05_Dim_Customer"
DCAL = "06_Dim_Calendar"
FACT = "07_Fact_Sales"
TREND = "08_Trend_Analysis"
PROD = "09_Product_Analysis"
CUST = "10_Customer_Analysis"
DASH = "11_Dashboard"
ENTRY = "12_New_Records"
QA = "13_QA_Controls"
APPX = "14_Appendix_SQL_M"

HDR = 3          # header row on every data sheet
R0 = 4           # first data row on every data sheet

CATEGORIES = ["Laptops", "Monitors", "Audio", "Accessories", "Networking"]
CHANNELS = ["Online", "In-Store", "Partner", "Marketplace"]

CHANNEL_MAP = [
    ("ONLINE", "Online"), ("WEB", "Online"), ("E-COMMERCE", "Online"),
    ("IN-STORE", "In-Store"), ("IN STORE", "In-Store"), ("INSTORE", "In-Store"),
    ("RETAIL", "In-Store"), ("STORE", "In-Store"),
    ("PARTNER", "Partner"), ("RESELLER", "Partner"),
    ("MARKETPLACE", "Marketplace"), ("MARKET PLACE", "Marketplace"),
]
STATUS_MAP = [
    ("COMPLETED", "Completed"), ("COMPLETE", "Completed"), ("SHIPPED", "Completed"),
    ("CANCELLED", "Cancelled"), ("CANCELED", "Cancelled"),
    ("RETURNED", "Returned"), ("REFUNDED", "Returned"),
]

REJECT_REASONS = [
    ("Unparseable order date", "Data quality"),
    ("Unknown SKU", "Referential integrity"),
    ("Unknown customer", "Referential integrity"),
    ("Quantity zero or negative", "Data quality"),
    ("No price available", "Data quality"),
    ("Duplicate order line", "Data quality"),
    ("Discount above policy ceiling", "Policy"),
    ("Cancelled order (business rule)", "Business rule"),
]


# --------------------------------------------------------------------------
# source data
# --------------------------------------------------------------------------
def read_csv(name):
    with open(DATA / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def as_number(text: str):
    """Return a real number only when the source string is unambiguously clean.

    A trailing space or a currency symbol keeps the value as text on purpose:
    that is exactly how the export arrives, and 03_Staging_Clean is the sheet
    responsible for fixing it -- not this loader.
    """
    if text != text.strip() or text == "":
        return text
    try:
        value = float(text)
    except ValueError:
        return text
    return int(value) if value.is_integer() else value


def iso(text: str) -> date:
    return datetime.strptime(text, "%Y-%m-%d").date()


# --------------------------------------------------------------------------
# 00_README
# --------------------------------------------------------------------------
PARAMS = [
    ("AsOfDate", "As-of date", date(2025, 7, 1), S.DATE_FMT,
     "Reference date for recency and tenure. Fixed, not TODAY() - a report must return the same number tomorrow."),
    ("MonthlyRevTarget", "Monthly net revenue target", 40000, S.MONEY0,
     "Drives the target column and the traffic lights on 08_Trend_Analysis. "
     "Set just under the 18-month run rate, so the column separates good months from bad ones."),
    ("TargetGM", "Target gross margin", 0.35, S.PCT1,
     "Any product below this is flagged on 09_Product_Analysis."),
    ("MaxDiscount", "Discount policy ceiling", 0.40, S.PCT1,
     "A line above this is rejected by the staging layer as a policy breach."),
    ("HighValueThreshold", "High-value order line", 2000, S.MONEY0,
     "Boundary for the order-size band on 07_Fact_Sales."),
    ("ABC_A_Cutoff", "ABC - class A cumulative cut", 0.80, S.PCT0,
     "Pareto boundary: products inside this share of revenue are class A."),
    ("ABC_B_Cutoff", "ABC - class B cumulative cut", 0.95, S.PCT0,
     "Products between A and this cut are class B; the tail is class C."),
    ("MaxRejectRate", "Max acceptable reject rate", 0.06, S.PCT1,
     "13_QA_Controls fails the load if the staging reject rate exceeds this."),
]

SHEET_GUIDE = [
    (README, "Control", "Parameters, conventions and the map you are reading."),
    (DICT, "Control", "Every field: type, source, transformation rule, owner."),
    (RAW, "Bronze", "The export exactly as received. Never edited, never sorted."),
    (STG, "Silver", "18 columns of cleaning, typing, crosswalks and rejection rules."),
    (DPROD, "Silver", "Product master: cost, list price, lifecycle, derived margin."),
    (DCUST, "Silver", "Customer master: segment, region, tenure, loyalty tier."),
    (DCAL, "Silver", "Date spine, 2024-01-01 to 2025-06-30, fully formula-driven."),
    (FACT, "Gold", "Conformed fact table: 30 columns, dimensions joined, measures derived."),
    (TREND, "Gold", "Monthly P&L, MoM, YoY, moving average, target variance, cohort counts."),
    (PROD, "Gold", "Product ranking, Pareto/ABC classification, discount leakage."),
    (CUST, "Gold", "RFM scoring by quintile, segment matrix, customer lifetime value."),
    (DASH, "Output", "Ten KPI tiles and four charts. Nothing is typed here."),
    (ENTRY, "Input", "Validated entry form for new order lines, with live pre-checks."),
    (QA, "Control", "Reconciliation, referential integrity and completeness tests."),
    (APPX, "Control", "The same logic expressed in SQL and Power Query M, plus a technique index."),
]

TECHNIQUES = [
    ("Text parsing", "TRIM / UPPER / PROPER / SUBSTITUTE / VALUE / LEFT / MID", STG,
     "Turns '  $1,299.00 ' and ' lap-1001 ' into typed, joinable values."),
    ("Round-trip date parsing", 'TEXT(DATE(...),"yyyy-mm-dd") = TRIM(source)', STG,
     "DATE() rolls month 13 into next January without complaining. Formatting the result back and "
     "demanding it match the input is the only cheap way to catch that."),
    ("Crosswalk mapping", "INDEX + MATCH against a lookup table", STG,
     "Twelve spellings of four channels collapse to four - and new spellings are one row, not a new IF."),
    ("Fallback imputation", "IF + INDEX/MATCH on the price list", STG,
     "A missing price is filled from the master and labelled 'Imputed', never silently."),
    ("Expanding-range dedup", "COUNTIFS($B$4:B4, B4, $F$4:F4, F4) > 1", STG,
     "Flags the second occurrence only, so the first copy of a line survives."),
    ("Rule cascade", "Nested IF returning the first failed rule", STG,
     "One reason per row, evaluated in a documented order - auditable, not a boolean soup."),
    ("Star schema join", "INDEX + MATCH on the dimension keys", FACT,
     "Denormalises segment, region, category and cost onto the fact grain."),
    ("Distinct counting", "First-line flag + SUMIFS on the flag", FACT,
     "Counts orders, not order lines, without a pivot or a helper sheet."),
    ("Multi-criteria aggregation", "SUMIFS with 3 criteria over named ranges", TREND,
     "The month x category matrix: 90 cells, one formula, zero pivot caches."),
    ("Period-over-period", "IFERROR + INDEX/MATCH on EDATE(month,-12)", TREND,
     "YoY that survives a missing month instead of silently comparing the wrong row."),
    ("Running total", "SUM($F$6:F6) with a mixed anchor", TREND,
     "Cumulative revenue that extends correctly when the range grows."),
    ("Moving average", "AVERAGE over a rolling 3-cell window", TREND,
     "Smooths the seasonal spike without hiding it."),
    ("Array-criteria COUNTIFS", "SUMPRODUCT((COUNTIFS(range, list, ...)>0)*1)", TREND,
     "Distinct active customers per month - the hardest count in Excel, in one cell."),
    ("Tie-broken ranking", "RANK + COUNTIF($H$6:H6, H6) - 1", PROD,
     "Makes rank unique so INDEX/MATCH can retrieve a top-N list without collisions."),
    ("Pareto / ABC", "SUMIFS over the rank column + cumulative share", PROD,
     "Classifies the catalogue by contribution against two editable cut-offs."),
    ("Array min/max without CSE", "SUMPRODUCT(MAX((a=x)*(b=y)*dates))", CUST,
     "First and last order date per customer, no helper column, no Ctrl+Shift+Enter."),
    ("Quintile scoring", "PERCENTILE + nested IF", CUST,
     "RFM scores that re-baseline themselves when the data changes."),
    ("Two-way matrix", "SUMIFS with row and column anchors ($A6 / B$5)", CUST,
     "Segment x region built from one formula filled in both directions."),
    ("Parameter-driven model", "Named ranges wired to eight input cells", README,
     "Every threshold in the workbook is a cell, not a number buried in a formula."),
    ("Input validation", "Data validation lists + live rule pre-check", ENTRY,
     "Catches a bad row before it ever reaches the raw layer."),
    ("Reconciliation testing", "Variance checks between every layer", QA,
     "Bronze ties to silver, silver ties to gold, gold ties to the dashboard."),
    ("Conditional formatting", "Data bars, colour scales, icon sets, formula rules", DASH,
     "Encoding applied to the numbers that carry a decision, not to every cell."),
]


def build_readme(wb, n_rows):
    ws = wb.create_sheet(README)
    S.sheet_chrome(ws, S.NAVY, gridlines=False, zoom=100)
    S.widths(ws, {"A": 3, "B": 30, "C": 17, "D": 68, "E": 30, "F": 30})

    S.title(ws, "B2", "Retail Analytics — Excel Data Engineering & Analysis")
    S.subtitle(ws, "B3", "A raw POS export turned into a governed star schema, an analysis layer and a dashboard — "
                         "with a test sheet that proves the numbers tie out.")

    S.section(ws, "B5", "The question this workbook answers")
    S.label(ws, "B6", "Where does net revenue actually come from, which products and customers carry it, "
                      "and how much of it is lost to discount — with every number traceable back to a source row.",
            size=10, wrap=True)
    ws.merge_cells("B6:D7")
    ws.row_dimensions[6].height = 15

    S.section(ws, "B9", "Control panel — edit the shaded cells, the whole workbook follows")
    S.sub_header_row(ws, 10, ["Parameter", "Value", "What it controls"], start_col=2)
    for i, (name, caption, value, fmt, desc) in enumerate(PARAMS):
        r = 11 + i
        S.body(ws.cell(row=r, column=2, value=caption), size=10)
        S.input_cell(ws, f"C{r}", value, fmt)
        S.body(ws.cell(row=r, column=4, value=desc), size=9, ink=S.GREY_TEXT, wrap=True)
        ws.row_dimensions[r].height = 24

    S.section(ws, "B21", "Pipeline")
    flow = [
        f"02_Raw_Import        bronze   the export, untouched — {n_rows} lines, 8 classes of defect",
        "        |",
        "03_Staging_Clean     silver   parse · standardise · crosswalk · impute · dedupe · reject",
        "        |            +--> 04/05/06 dimension masters feed the joins",
        "07_Fact_Sales        gold     one row per order line, 30 columns, dimensions joined",
        "        |",
        "08 / 09 / 10         gold     trend · product Pareto · customer RFM",
        "        |",
        "11_Dashboard         output   10 KPIs, 4 charts — and 13_QA_Controls tests every hop",
    ]
    for i, line in enumerate(flow):
        S.label(ws, f"B{22 + i}", line, size=9)
        ws[f"B{22 + i}"].font = Font(name="Consolas", size=9, color=S.NAVY_MID)
    ws.merge_cells(start_row=22, start_column=2, end_row=22, end_column=4)

    S.section(ws, "B32", "Sheet guide")
    S.sub_header_row(ws, 33, ["Sheet", "Layer", "What it does"], start_col=2)
    for i, (sheet, layer, what) in enumerate(SHEET_GUIDE):
        r = 34 + i
        S.body(ws.cell(row=r, column=2, value=sheet), size=9, bold=True)
        S.body(ws.cell(row=r, column=3, value=layer), size=9, align="center")
        S.body(ws.cell(row=r, column=4, value=what), size=9, ink=S.GREY_TEXT)

    S.section(ws, "B51", "Reading a cell without opening it")
    conventions = [
        ("Blue text on a shaded fill", "A hardcoded input. The only cells anyone should type in."),
        ("Black text", "A formula computed on this sheet."),
        ("Green text", "A link to another sheet — the value is owned somewhere else."),
        ("Grey italic", "A note, an assumption or a source citation."),
        ("Red fill", "A failed test or a rejected row. Nothing red should ship."),
    ]
    for i, (what, means) in enumerate(conventions):
        r = 52 + i
        S.body(ws.cell(row=r, column=2, value=what), size=9, bold=True, border=False)
        S.body(ws.cell(row=r, column=4, value=means), size=9, ink=S.GREY_TEXT, border=False)
    ws["B52"].font = Font(name=S.FONT, size=9, bold=True, color=S.INK_INPUT)
    ws["B54"].font = Font(name=S.FONT, size=9, bold=True, color=S.INK_LINK)

    S.section(ws, "B59", "Techniques demonstrated, and where to find them")
    S.sub_header_row(ws, 60, ["Technique", "Excel mechanism", "Sheet", "Why it is the right tool"], start_col=2)
    ws.column_dimensions["E"].width = 62
    for i, (tech, mech, sheet, why) in enumerate(TECHNIQUES):
        r = 61 + i
        S.body(ws.cell(row=r, column=2, value=tech), size=9, bold=True)
        S.body(ws.cell(row=r, column=3, value=mech), size=8, wrap=True)
        S.body(ws.cell(row=r, column=4, value=sheet), size=8, align="center")
        S.body(ws.cell(row=r, column=5, value=why), size=9, ink=S.GREY_TEXT, wrap=True)
        ws.row_dimensions[r].height = 24
    ws.column_dimensions["D"].width = 22

    last = 61 + len(TECHNIQUES) + 1
    S.section(ws, f"B{last}", "Compatibility note")
    S.note(ws, f"B{last + 1}",
           "No function used here postdates Excel 2007 — no XLOOKUP, no FILTER, no LET, no dynamic arrays. "
           "That is deliberate: the workbook has to calculate identically on a locked-down corporate build, "
           "in LibreOffice and in Google Sheets. INDEX/MATCH and SUMPRODUCT do everything the newer functions do "
           "here, and they do it everywhere.")
    ws.merge_cells(start_row=last + 1, start_column=2, end_row=last + 3, end_column=5)
    return ws


# --------------------------------------------------------------------------
# 01_Data_Dictionary
# --------------------------------------------------------------------------
DICT_ROWS = [
    (RAW, "order_id", "Text", "POS export", "As received — casing is unreliable", "so-10041"),
    (RAW, "order_date", "Text (ISO)", "POS export", "Kept as text on purpose; typing happens in staging", "2024-03-05 "),
    (RAW, "customer_name", "Text", "POS export", "Free text, unreliable casing and padding", "  CARLOS RIVAS "),
    (RAW, "sku", "Text", "POS export", "Natural key to the product master", " lap-1001 "),
    (RAW, "quantity", "Mixed", "POS export", "Sometimes a number, sometimes text with a trailing space", "3 "),
    (RAW, "unit_price", "Mixed", "POS export", "Currency-formatted text or blank", "$1,299.00"),
    (RAW, "discount", "Text", "POS export", "Percentage as text, blank means zero", "15%"),
    (RAW, "channel", "Text", "POS export", "Twelve observed spellings of four channels", "IN-STORE"),
    (RAW, "order_status", "Text", "POS export", "Casing unreliable", " cancelled "),
    (RAW, "sales_rep", "Text", "CRM", "Owner of the order, not used in the measures", "A. Molina"),
    (RAW, "source_file", "Text", "Loader", "Lineage — which extract the row arrived in", "pos_export_2024Q1.csv"),

    (STG, "Order Date", "Date", "Derived", "Parsed, then round-tripped: TEXT(result,\"yyyy-mm-dd\") must equal the source. 0 if it does not", "05-Mar-2024"),
    (STG, "Customer ID", "Text", "Derived", "INDEX/MATCH on the cleaned name; 'UNKNOWN' if absent", "CU-1023"),
    (STG, "Unit Price (final)", "Currency", "Derived", "Reported price, else list price from the master", "1299.00"),
    (STG, "Price Source", "Text", "Derived", "'As reported' / 'Imputed - price list' / 'Missing'", "Imputed - price list"),
    (STG, "Channel", "Text", "Derived", "INDEX/MATCH against the channel crosswalk in T4:U16", "In-Store"),
    (STG, "Duplicate Check", "Text", "Derived", "Expanding COUNTIFS on order + SKU; flags the 2nd occurrence", "Duplicate"),
    (STG, "Reject Reason", "Text", "Derived", "First rule that fails, in the documented order", "Unknown SKU"),
    (STG, "Load Status", "Text", "Derived", "PASS / REJECT (data quality) / EXCLUDED (business rule)", "PASS"),

    (FACT, "Month", "Date", "Derived", "DATE(YEAR,MONTH,1) — the join key for every monthly aggregation", "Mar-24"),
    (FACT, "Gross Revenue", "Currency", "Derived", "Quantity x Unit Price (final)", "3897.00"),
    (FACT, "Discount Amount", "Currency", "Derived", "Gross Revenue x Discount Rate", "584.55"),
    (FACT, "Net Revenue", "Currency", "Derived", "Gross Revenue - Discount Amount", "3312.45"),
    (FACT, "COGS", "Currency", "Derived", "Quantity x Unit Cost from the product master", "2160.00"),
    (FACT, "Gross Profit", "Currency", "Derived", "Net Revenue - COGS", "1152.45"),
    (FACT, "Margin %", "Percent", "Derived", "Gross Profit / Net Revenue, guarded against a zero divisor", "34.8%"),
    (FACT, "Order Size Band", "Text", "Derived", "Banded against HighValueThreshold", "High value"),
    (FACT, "First Line Flag", "0/1", "Derived", "1 on the first PASS line of an order — the distinct-order counter", "1"),

    (CUST, "Recency", "Days", "Derived", "AsOfDate - last PASS order date", "42"),
    (CUST, "R / F / M Score", "1-5", "Derived", "Quintile rank via PERCENTILE over the population", "5"),
    (CUST, "RFM Segment", "Text", "Derived", "Rule set over the three scores", "Champion"),
    (CUST, "Cohort Month", "Date", "Derived", "Month of the customer's first PASS order", "Feb-24"),
]

GRAIN_NOTES = [
    (RAW, "One physical line of the export, including duplicates.", "{n} rows"),
    (STG, "One raw row. Same grain as bronze — staging never adds or drops a row, it only classifies.", "{n} rows"),
    (FACT, "One order line that survived staging, carrying its Load Status so exclusions stay visible.", "{n} rows"),
    (DPROD, "One SKU.", "24 rows"),
    (DCUST, "One customer.", "60 rows"),
    (DCAL, "One calendar day, 2024-01-01 to 2025-06-30.", "547 rows"),
    (TREND, "One month.", "18 rows"),
    (PROD, "One SKU.", "24 rows"),
    (CUST, "One customer.", "60 rows"),
]


def build_dictionary(wb, n_rows):
    ws = wb.create_sheet(DICT)
    S.sheet_chrome(ws, S.NAVY_MID, gridlines=False)
    S.widths(ws, {"A": 3, "B": 19, "C": 22, "D": 12, "E": 14, "F": 62, "G": 22})

    S.title(ws, "B2", "Data dictionary")
    S.subtitle(ws, "B3", "If a column is not described here, it does not belong in the workbook.")

    S.section(ws, "B5", "Declared grain — the most useful sentence on any table")
    S.sub_header_row(ws, 6, ["Table", "One row is...", "Size"], start_col=2)
    for i, (table, grain, size) in enumerate(GRAIN_NOTES):
        r = 7 + i
        S.body(ws.cell(row=r, column=2, value=table), size=9, bold=True)
        ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=6)
        S.body(ws.cell(row=r, column=3, value=grain), size=9, ink=S.GREY_TEXT)
        S.body(ws.cell(row=r, column=7, value=size.format(n=n_rows)), size=9, align="center")

    start = 7 + len(GRAIN_NOTES) + 2
    S.section(ws, f"B{start}", "Field definitions")
    S.header_row(ws, start + 1, ["Sheet", "Field", "Type", "Source", "Transformation rule", "Example"],
                 start_col=2, height=26)
    for i, row in enumerate(DICT_ROWS):
        r = start + 2 + i
        for j, value in enumerate(row):
            cell = ws.cell(row=r, column=2 + j, value=value)
            S.body(cell, size=9, ink=S.GREY_TEXT if j >= 4 else S.INK_FORMULA,
                   bold=(j == 1), wrap=(j == 4))
        ws.row_dimensions[r].height = 15
    ws.freeze_panes = f"B{start + 2}"

    tail = start + 2 + len(DICT_ROWS) + 1
    S.section(ws, f"B{tail}", "Rejection rules, in evaluation order")
    S.sub_header_row(ws, tail + 1, ["#", "Rule", "Class", "Outcome"], start_col=2)
    for i, (reason, kind) in enumerate(REJECT_REASONS):
        r = tail + 2 + i
        S.body(ws.cell(row=r, column=2, value=i + 1), size=9, align="center")
        S.body(ws.cell(row=r, column=3, value=reason), size=9)
        S.body(ws.cell(row=r, column=4, value=kind), size=9, align="center")
        S.body(ws.cell(row=r, column=5, value="EXCLUDED" if kind == "Business rule" else "REJECT"),
               size=9, align="center", ink=S.GREY_TEXT)
    S.note(ws, f"B{tail + 2 + len(REJECT_REASONS) + 1}",
           "Order matters: the cascade returns the first rule that fails, so a row with both a bad date and an "
           "unknown SKU is reported as a date problem. A cancelled order is not a data defect — it is separated "
           "into EXCLUDED so the reject rate measures the loader, not the business.")
    ws.merge_cells(start_row=tail + 2 + len(REJECT_REASONS) + 1, start_column=2,
                   end_row=tail + 2 + len(REJECT_REASONS) + 3, end_column=7)
    return ws


# --------------------------------------------------------------------------
# 02_Raw_Import
# --------------------------------------------------------------------------
RAW_HEADERS = ["Row ID", "Order ID", "Order Date", "Customer Name", "SKU", "Quantity",
               "Unit Price", "Discount", "Channel", "Order Status", "Sales Rep", "Source File"]
RAW_KEYS = ["row_id", "order_id", "order_date", "customer_name", "sku", "quantity",
            "unit_price", "discount", "channel", "order_status", "sales_rep", "source_file"]


def build_raw(wb, lines):
    ws = wb.create_sheet(RAW)
    S.sheet_chrome(ws, "A6A6A6")
    S.widths(ws, {"A": 8, "B": 12, "C": 14, "D": 22, "E": 14, "F": 10,
                  "G": 13, "H": 10, "I": 14, "J": 14, "K": 13, "L": 24})

    S.title(ws, "A1", "02 — Raw import (bronze layer)", size=13)
    S.subtitle(ws, "A2", f"{len(lines)} lines exactly as exported. This sheet is read-only by convention: "
                         "every fix lives one layer up, so any number can be traced back to what was received.")
    S.header_row(ws, HDR, RAW_HEADERS)

    for i, line in enumerate(lines):
        r = R0 + i
        for j, key in enumerate(RAW_KEYS):
            value = line[key]
            if key == "row_id":
                value = int(value)
            elif key in ("quantity", "unit_price"):
                value = as_number(value)
            cell = ws.cell(row=r, column=1 + j, value=value)
            S.body(cell, size=9, ink=S.INK_INPUT,
                   align="center" if key in ("row_id", "quantity") else None)
            if isinstance(value, str) and key in ("quantity", "unit_price", "order_date"):
                cell.alignment = Alignment(horizontal="left", vertical="center")

    last = R0 + len(lines) - 1
    ws.freeze_panes = f"B{R0}"
    ws.auto_filter.ref = f"A{HDR}:L{last}"

    # Text-typed numerics are the point of this sheet, so make them visible.
    ws.conditional_formatting.add(
        f"F{R0}:G{last}",
        FormulaRule(formula=[f"ISTEXT(F{R0})"],
                    fill=PatternFill("solid", fgColor=S.AMBER_FILL),
                    font=Font(name=S.FONT, size=9, color=S.AMBER_TEXT)))
    S.note(ws, f"N{HDR}", "Amber = numeric value stored as text in the source. "
                          "Left alone here on purpose; 03_Staging_Clean is what types it.")
    ws.merge_cells(f"N{HDR}:R{HDR + 2}")
    return ws


# --------------------------------------------------------------------------
# 04 / 05 / 06 dimensions
# --------------------------------------------------------------------------
def build_dim_product(wb, products):
    ws = wb.create_sheet(DPROD)
    S.sheet_chrome(ws, S.STEEL)
    S.widths(ws, {"A": 12, "B": 22, "C": 14, "D": 15, "E": 12, "F": 12,
                  "G": 14, "H": 14, "I": 12, "J": 13, "K": 14})

    S.title(ws, "A1", "04 — Product master (dimension)", size=13)
    S.subtitle(ws, "A2", "Cost and list price are the source of truth for imputation and COGS. "
                         "Columns I–K are computed here so nothing downstream re-derives them.")
    S.header_row(ws, HDR, ["SKU", "Product Name", "Category", "Sub-Category", "Unit Cost",
                           "List Price", "Launch Date", "Lifecycle", "List Margin %",
                           "Price Band", "Age (months)"])

    for i, p in enumerate(products):
        r = R0 + i
        S.body(ws.cell(row=r, column=1, value=p["sku"]), size=9, bold=True, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=2, value=p["product_name"]), size=9, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=3, value=p["category"]), size=9, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=4, value=p["sub_category"]), size=9, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=5, value=float(p["unit_cost"])), S.MONEY2, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=6, value=float(p["list_price"])), S.MONEY2, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=7, value=iso(p["launch_date"])), S.DATE_FMT, ink=S.INK_INPUT, align="center")
        S.body(ws.cell(row=r, column=8, value=p["lifecycle_status"]), size=9, ink=S.INK_INPUT, align="center")
        S.body(ws.cell(row=r, column=9, value=f"=IFERROR((F{r}-E{r})/F{r},0)"), S.PCT1)
        S.body(ws.cell(row=r, column=10,
                       value=f'=IF(F{r}>=800,"Premium",IF(F{r}>=200,"Mid-range",IF(F{r}>=70,"Value","Entry")))'),
               size=9, align="center")
        S.body(ws.cell(row=r, column=11, value=f"=ROUND((AsOfDate-G{r})/30.4375,0)"), S.INT, align="center")

    last = R0 + len(products) - 1
    ws.freeze_panes = f"B{R0}"
    ws.auto_filter.ref = f"A{HDR}:K{last}"
    ws.conditional_formatting.add(
        f"I{R0}:I{last}",
        ColorScaleRule(start_type="min", start_color=S.RED_FILL,
                       mid_type="percentile", mid_value=50, mid_color="FFFFFF",
                       end_type="max", end_color=S.GREEN_FILL))
    ws.conditional_formatting.add(
        f"H{R0}:H{last}",
        CellIsRule(operator="equal", formula=['"Discontinued"'],
                   fill=PatternFill("solid", fgColor=S.AMBER_FILL),
                   font=Font(name=S.FONT, size=9, color=S.AMBER_TEXT)))
    S.note(ws, f"M{HDR}", "Blue = master data owned outside the workbook. Black = derived here. "
                          "Age uses the AsOfDate parameter, never TODAY(), so the sheet is reproducible.")
    ws.merge_cells(f"M{HDR}:Q{HDR + 2}")
    return ws, last


def build_dim_customer(wb, customers):
    ws = wb.create_sheet(DCUST)
    S.sheet_chrome(ws, S.STEEL)
    S.widths(ws, {"A": 12, "B": 22, "C": 13, "D": 10, "E": 16, "F": 14, "G": 14, "H": 14})

    S.title(ws, "A1", "05 — Customer master (dimension)", size=13)
    S.subtitle(ws, "A2", "Cleaned name is the natural key the staging layer joins on. Tenure and tier are derived "
                         "from the AsOfDate parameter.")
    S.header_row(ws, HDR, ["Customer ID", "Customer Name", "Segment", "Region", "Country",
                           "Signup Date", "Tenure (months)", "Loyalty Tier"])

    for i, c in enumerate(customers):
        r = R0 + i
        S.body(ws.cell(row=r, column=1, value=c["customer_id"]), size=9, bold=True, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=2, value=c["customer_name"]), size=9, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=3, value=c["segment"]), size=9, ink=S.INK_INPUT, align="center")
        S.body(ws.cell(row=r, column=4, value=c["region"]), size=9, ink=S.INK_INPUT, align="center")
        S.body(ws.cell(row=r, column=5, value=c["country"]), size=9, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=6, value=iso(c["signup_date"])), S.DATE_FMT, ink=S.INK_INPUT, align="center")
        S.body(ws.cell(row=r, column=7, value=f"=ROUND((AsOfDate-F{r})/30.4375,0)"), S.INT, align="center")
        S.body(ws.cell(row=r, column=8,
                       value=f'=IF(G{r}>=36,"Platinum",IF(G{r}>=24,"Gold",IF(G{r}>=12,"Silver","Bronze")))'),
               size=9, align="center")

    last = R0 + len(customers) - 1
    ws.freeze_panes = f"B{R0}"
    ws.auto_filter.ref = f"A{HDR}:H{last}"
    return ws, last


def build_calendar(wb, start: date, end: date):
    ws = wb.create_sheet(DCAL)
    S.sheet_chrome(ws, S.STEEL)
    S.widths(ws, {"A": 14, "B": 8, "C": 8, "D": 9, "E": 11, "F": 11, "G": 9,
                  "H": 11, "I": 11, "J": 13, "K": 12, "L": 12})

    S.title(ws, "A1", "06 — Calendar (date spine)", size=13)
    S.subtitle(ws, "A2", "One row per day. Only the first date is typed; every other cell — including the next "
                         "date — is a formula, so extending the spine is one drag.")
    S.header_row(ws, HDR, ["Date", "Year", "Quarter", "Month No", "Month Name", "Month Key",
                           "ISO Week", "Weekday", "Day Type", "Month End", "Days in Month", "Day of Year"])

    n_days = (end - start).days + 1
    for i in range(n_days):
        r = R0 + i
        if i == 0:
            S.body(ws.cell(row=r, column=1, value=start), S.DATE_FMT, ink=S.INK_INPUT, align="center")
        else:
            S.body(ws.cell(row=r, column=1, value=f"=A{r - 1}+1"), S.DATE_FMT, align="center")
        S.body(ws.cell(row=r, column=2, value=f"=YEAR(A{r})"), '0', align="center")
        S.body(ws.cell(row=r, column=3, value=f'="Q"&ROUNDUP(MONTH(A{r})/3,0)'), align="center")
        S.body(ws.cell(row=r, column=4, value=f"=MONTH(A{r})"), S.INT, align="center")
        S.body(ws.cell(row=r, column=5, value=f'=TEXT(A{r},"mmmm")'), align="center")
        S.body(ws.cell(row=r, column=6, value=f"=DATE(YEAR(A{r}),MONTH(A{r}),1)"), S.MONTH_FMT, align="center")
        S.body(ws.cell(row=r, column=7, value=f"=WEEKNUM(A{r},2)"), S.INT, align="center")
        S.body(ws.cell(row=r, column=8, value=f'=TEXT(A{r},"dddd")'), align="center")
        S.body(ws.cell(row=r, column=9, value=f'=IF(WEEKDAY(A{r},2)>5,"Weekend","Weekday")'), align="center")
        S.body(ws.cell(row=r, column=10, value=f"=EOMONTH(A{r},0)"), S.DATE_FMT, align="center")
        S.body(ws.cell(row=r, column=11, value=f"=DAY(EOMONTH(A{r},0))"), S.INT, align="center")
        S.body(ws.cell(row=r, column=12, value=f"=A{r}-DATE(YEAR(A{r}),1,1)+1"), S.INT, align="center")

    last = R0 + n_days - 1
    ws.freeze_panes = f"B{R0}"
    ws.auto_filter.ref = f"A{HDR}:L{last}"
    ws.conditional_formatting.add(
        f"A{R0}:L{last}",
        FormulaRule(formula=[f"$I{R0}=\"Weekend\""],
                    fill=PatternFill("solid", fgColor=S.BAND_SOFT)))
    return ws, last


# --------------------------------------------------------------------------
# 03_Staging_Clean — the sheet that does the actual work
# --------------------------------------------------------------------------
STG_HEADERS = [
    "Row ID", "Order ID", "Order Date", "Customer Name", "Customer ID", "SKU",
    "Quantity", "Unit Price (reported)", "Unit Price (final)", "Price Source",
    "Discount Rate", "Channel", "Order Status", "Duplicate Check", "SKU Check",
    "Customer Check", "Reject Reason", "Load Status",
]


def build_staging(wb, n_rows):
    ws = wb.create_sheet(STG)
    S.sheet_chrome(ws, S.NAVY_MID, zoom=85)
    S.widths(ws, {"A": 7, "B": 11, "C": 13, "D": 20, "E": 12, "F": 12, "G": 9,
                  "H": 14, "I": 14, "J": 17, "K": 10, "L": 13, "M": 12, "N": 13,
                  "O": 14, "P": 14, "Q": 28, "R": 12, "S": 3,
                  "T": 24, "U": 16, "V": 3, "W": 20, "X": 16})
    last = R0 + n_rows - 1

    S.title(ws, "A1", "03 — Staging (silver layer): parse, standardise, impute, reject", size=13)
    S.subtitle(ws, "A2", f"Same grain as bronze — {n_rows} rows in, {n_rows} rows out. Staging never deletes "
                         "a row; it classifies one. That is what makes the reject rate measurable.")

    # crosswalk tables, referenced by the standardisation columns
    S.sub_header_row(ws, HDR, ["Channel — source spelling", "Standardised"], start_col=20)
    for i, (src, std) in enumerate(CHANNEL_MAP):
        r = R0 + i
        S.body(ws.cell(row=r, column=20, value=src), size=9, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=21, value=std), size=9, ink=S.INK_INPUT, align="center")
    S.sub_header_row(ws, HDR, ["Status — source spelling", "Standardised"], start_col=23)
    for i, (src, std) in enumerate(STATUS_MAP):
        r = R0 + i
        S.body(ws.cell(row=r, column=23, value=src), size=9, ink=S.INK_INPUT)
        S.body(ws.cell(row=r, column=24, value=std), size=9, ink=S.INK_INPUT, align="center")
    ch_last, st_last = R0 + len(CHANNEL_MAP) - 1, R0 + len(STATUS_MAP) - 1
    S.note(ws, f"T{ch_last + 2}",
           "A crosswalk beats a nested IF: a thirteenth spelling is a new row, reviewable by someone "
           "who does not write formulas. Unmapped values fall through to 'Unclassified' and are counted "
           "on 13_QA_Controls rather than silently folded into an existing bucket.")
    ws.merge_cells(start_row=ch_last + 2, start_column=20, end_row=ch_last + 5, end_column=24)

    S.header_row(ws, HDR, STG_HEADERS, height=34)

    for i in range(n_rows):
        r = R0 + i
        raw = f"'{RAW}'!"
        c = lambda col: ws.cell(row=r, column=col)

        S.body(c(1), align="center").value = f"={raw}A{r}"
        c(1).font = Font(name=S.FONT, size=9, color=S.INK_LINK)

        S.body(c(2)).value = f"=UPPER(TRIM({raw}B{r}))"
        # Round-trip validation, not a length guard. DATE() silently rolls a
        # month of 13 into the next January, so "2024/13/02" would otherwise
        # become a plausible 02-Jan-2025 and never be questioned again.
        # Formatting the result back to yyyy-mm-dd and demanding it equal the
        # input catches the rollover, the wrong separator and the short string
        # in one comparison.
        parse = (f"DATE(VALUE(LEFT(TRIM({raw}C{r}),4)),VALUE(MID(TRIM({raw}C{r}),6,2)),"
                 f"VALUE(MID(TRIM({raw}C{r}),9,2)))")
        S.body(c(3), S.DATE_FMT, align="center").value = (
            f'=IFERROR(IF(TEXT({parse},"yyyy-mm-dd")=TRIM({raw}C{r}),{parse},0),0)')
        S.body(c(4)).value = f"=PROPER(TRIM({raw}D{r}))"
        S.body(c(5), align="center").value = f'=IFERROR(INDEX(Cust_ID,MATCH(D{r},Cust_Name,0)),"UNKNOWN")'
        S.body(c(6), align="center").value = f"=UPPER(TRIM({raw}E{r}))"
        S.body(c(7), S.INT, align="center").value = f"=IFERROR(VALUE(TRIM({raw}F{r})),0)"
        S.body(c(8), S.MONEY2).value = (
            f'=IFERROR(VALUE(SUBSTITUTE(SUBSTITUTE(TRIM({raw}G{r}),"$",""),",","")),0)')
        S.body(c(9), S.MONEY2).value = (
            f"=IF(H{r}>0,H{r},IFERROR(INDEX(Dim_ListPrice,MATCH(F{r},Dim_SKU,0)),0))")
        S.body(c(10), size=8).value = (
            f'=IF(H{r}>0,"As reported",IF(I{r}>0,"Imputed - price list","Missing"))')
        S.body(c(11), S.PCT0, align="center").value = (
            f'=IFERROR(VALUE(SUBSTITUTE(TRIM({raw}H{r}),"%",""))/100,0)')
        S.body(c(12), align="center").value = (
            f"=IFERROR(INDEX($U${R0}:$U${ch_last},"
            f'MATCH(UPPER(TRIM({raw}I{r})),$T${R0}:$T${ch_last},0)),"Unclassified")')
        S.body(c(13), align="center").value = (
            f"=IFERROR(INDEX($X${R0}:$X${st_last},"
            f'MATCH(UPPER(TRIM({raw}J{r})),$W${R0}:$W${st_last},0)),"Unclassified")')
        S.body(c(14), align="center").value = (
            f'=IF(COUNTIFS($B${R0}:B{r},B{r},$F${R0}:F{r},F{r})>1,"Duplicate","Unique")')
        S.body(c(15), align="center").value = (
            f'=IF(ISNUMBER(MATCH(F{r},Dim_SKU,0)),"Valid","Not in master")')
        S.body(c(16), align="center").value = f'=IF(E{r}="UNKNOWN","Not in master","Valid")'
        # The cascade. Order is documented on 01_Data_Dictionary and is part of the contract.
        S.body(c(17), size=8).value = (
            f'=IF(C{r}=0,"Unparseable order date",'
            f'IF(O{r}<>"Valid","Unknown SKU",'
            f'IF(P{r}<>"Valid","Unknown customer",'
            f'IF(G{r}<=0,"Quantity zero or negative",'
            f'IF(I{r}<=0,"No price available",'
            f'IF(N{r}="Duplicate","Duplicate order line",'
            f'IF(K{r}>MaxDiscount,"Discount above policy ceiling",'
            f'IF(M{r}="Cancelled","Cancelled order (business rule)",""))))))))')
        S.body(c(18), align="center", bold=True).value = (
            f'=IF(Q{r}="","PASS",IF(Q{r}="Cancelled order (business rule)","EXCLUDED","REJECT"))')

    ws.freeze_panes = f"C{R0}"
    ws.auto_filter.ref = f"A{HDR}:R{last}"

    red = PatternFill("solid", fgColor=S.RED_FILL)
    amber = PatternFill("solid", fgColor=S.AMBER_FILL)
    green = PatternFill("solid", fgColor=S.GREEN_FILL)
    ws.conditional_formatting.add(f"R{R0}:R{last}", CellIsRule(
        operator="equal", formula=['"REJECT"'], fill=red,
        font=Font(name=S.FONT, size=9, bold=True, color=S.RED_TEXT)))
    ws.conditional_formatting.add(f"R{R0}:R{last}", CellIsRule(
        operator="equal", formula=['"EXCLUDED"'], fill=amber,
        font=Font(name=S.FONT, size=9, bold=True, color=S.AMBER_TEXT)))
    ws.conditional_formatting.add(f"R{R0}:R{last}", CellIsRule(
        operator="equal", formula=['"PASS"'], fill=green,
        font=Font(name=S.FONT, size=9, bold=True, color=S.GREEN_TEXT)))
    ws.conditional_formatting.add(f"A{R0}:Q{last}", FormulaRule(
        formula=[f'$R{R0}="REJECT"'], fill=PatternFill("solid", fgColor="FCE4E4")))
    ws.conditional_formatting.add(f"J{R0}:J{last}", CellIsRule(
        operator="equal", formula=['"Imputed - price list"'], fill=amber,
        font=Font(name=S.FONT, size=8, color=S.AMBER_TEXT)))
    ws.conditional_formatting.add(f"N{R0}:N{last}", CellIsRule(
        operator="equal", formula=['"Duplicate"'], fill=amber,
        font=Font(name=S.FONT, size=9, color=S.AMBER_TEXT)))
    return ws, last


# --------------------------------------------------------------------------
# 07_Fact_Sales
# --------------------------------------------------------------------------
FACT_HEADERS = [
    "Row ID", "Order ID", "Order Date", "Month", "Year", "Quarter", "Weekday",
    "Customer ID", "Customer Name", "Segment", "Region", "SKU", "Product Name",
    "Category", "Sub-Category", "Channel", "Order Status", "Quantity", "Unit Price",
    "Discount Rate", "Gross Revenue", "Discount Amount", "Net Revenue", "Unit Cost",
    "COGS", "Gross Profit", "Margin %", "Order Size Band", "Load Status", "First Line Flag",
]


def build_fact(wb, n_rows):
    ws = wb.create_sheet(FACT)
    S.sheet_chrome(ws, "C00000", zoom=80)
    S.widths(ws, {"A": 7, "B": 11, "C": 12, "D": 10, "E": 7, "F": 8, "G": 8, "H": 11,
                  "I": 19, "J": 11, "K": 9, "L": 11, "M": 19, "N": 12, "O": 13, "P": 12,
                  "Q": 11, "R": 8, "S": 11, "T": 9, "U": 13, "V": 13, "W": 13, "X": 11,
                  "Y": 12, "Z": 12, "AA": 10, "AB": 12, "AC": 12, "AD": 9})
    last = R0 + n_rows - 1

    S.title(ws, "A1", "07 — Fact table (gold layer): one row per order line", size=13)
    S.subtitle(ws, "A2", "Dimensions joined by INDEX/MATCH, measures derived here and only here. "
                         "Rejected rows are kept with their status so nothing disappears between layers.")
    S.header_row(ws, HDR, FACT_HEADERS, height=34)

    for i in range(n_rows):
        r = R0 + i
        s = f"'{STG}'!"
        c = lambda col: ws.cell(row=r, column=col)
        link = dict(ink=S.INK_LINK)

        S.body(c(1), align="center", **link).value = f"={s}A{r}"
        S.body(c(2), **link).value = f"={s}B{r}"
        S.body(c(3), S.DATE_FMT, align="center", **link).value = f"={s}C{r}"
        S.body(c(4), S.MONTH_FMT, align="center").value = f"=IF($C{r}=0,0,DATE(YEAR($C{r}),MONTH($C{r}),1))"
        S.body(c(5), '0', align="center").value = f'=IF($C{r}=0,0,YEAR($C{r}))'
        S.body(c(6), align="center").value = f'=IF($C{r}=0,"n/a","Q"&ROUNDUP(MONTH($C{r})/3,0))'
        S.body(c(7), align="center").value = f'=IF($C{r}=0,"n/a",TEXT($C{r},"ddd"))'
        S.body(c(8), align="center", **link).value = f"={s}E{r}"
        S.body(c(9), **link).value = f"={s}D{r}"
        S.body(c(10), align="center").value = f'=IFERROR(INDEX(Cust_Segment,MATCH($H{r},Cust_ID,0)),"n/a")'
        S.body(c(11), align="center").value = f'=IFERROR(INDEX(Cust_Region,MATCH($H{r},Cust_ID,0)),"n/a")'
        S.body(c(12), align="center", **link).value = f"={s}F{r}"
        S.body(c(13)).value = f'=IFERROR(INDEX(Dim_ProductName,MATCH($L{r},Dim_SKU,0)),"n/a")'
        S.body(c(14), align="center").value = f'=IFERROR(INDEX(Dim_Category,MATCH($L{r},Dim_SKU,0)),"n/a")'
        S.body(c(15), align="center").value = f'=IFERROR(INDEX(Dim_SubCategory,MATCH($L{r},Dim_SKU,0)),"n/a")'
        S.body(c(16), align="center", **link).value = f"={s}L{r}"
        S.body(c(17), align="center", **link).value = f"={s}M{r}"
        S.body(c(18), S.INT, align="center", **link).value = f"={s}G{r}"
        S.body(c(19), S.MONEY2, **link).value = f"={s}I{r}"
        S.body(c(20), S.PCT0, align="center", **link).value = f"={s}K{r}"
        S.body(c(21), S.MONEY2).value = f"=$R{r}*$S{r}"
        S.body(c(22), S.MONEY2).value = f"=$U{r}*$T{r}"
        S.body(c(23), S.MONEY2, bold=True).value = f"=$U{r}-$V{r}"
        S.body(c(24), S.MONEY2).value = f"=IFERROR(INDEX(Dim_UnitCost,MATCH($L{r},Dim_SKU,0)),0)"
        S.body(c(25), S.MONEY2).value = f"=$R{r}*$X{r}"
        S.body(c(26), S.MONEY2).value = f"=$W{r}-$Y{r}"
        S.body(c(27), S.PCT1, align="center").value = f"=IF($W{r}=0,0,$Z{r}/$W{r})"
        S.body(c(28), align="center", size=8).value = (
            f'=IF($W{r}>=HighValueThreshold,"High value",'
            f'IF($W{r}>=HighValueThreshold/4,"Mid","Small"))')
        S.body(c(29), align="center", bold=True, **link).value = f"={s}R{r}"
        # Distinct-order counter: 1 on the first surviving line of each order, 0 elsewhere.
        S.body(c(30), S.INT, align="center").value = (
            f'=IF(AND($AC{r}="PASS",COUNTIFS($B${R0}:$B{r},$B{r},$AC${R0}:$AC{r},"PASS")=1),1,0)')

    ws.freeze_panes = f"C{R0}"
    ws.auto_filter.ref = f"A{HDR}:AD{last}"
    ws.conditional_formatting.add(f"AC{R0}:AC{last}", CellIsRule(
        operator="notEqual", formula=['"PASS"'],
        fill=PatternFill("solid", fgColor=S.RED_FILL),
        font=Font(name=S.FONT, size=9, bold=True, color=S.RED_TEXT)))
    ws.conditional_formatting.add(f"W{R0}:W{last}", DataBarRule(
        start_type="num", start_value=0, end_type="max", color=S.STEEL, showValue=True))
    ws.conditional_formatting.add(f"AA{R0}:AA{last}", IconSetRule(
        "3TrafficLights1", "percent", [0, 33, 67], showValue=True))
    return ws, last


# --------------------------------------------------------------------------
# 08_Trend_Analysis
# --------------------------------------------------------------------------
TREND_HEADERS = [
    "Month", "Orders", "Units", "Gross Revenue", "Discount", "Net Revenue", "COGS",
    "Gross Profit", "Margin %", "AOV", "MoM %", "3-Mo Moving Avg", "Cumulative Net Rev",
    "vs Target", "Target Status", "YoY %", "New Customers", "Active Customers", "Returning",
]
T_HDR, T0, T_MONTHS = 5, 6, 18
T_END = T0 + T_MONTHS - 1      # 23
T_TOT = T_END + 1              # 24
CAT_HDR, CAT0 = 30, 31
CAT_END = CAT0 + len(CATEGORIES) - 1
CAT_TOT = CAT_END + 1
CH_HDR, CH0 = 40, 41
CH_END = CH0 + len(CHANNELS) - 1
CH_TOT = CH_END + 1


def build_trend(wb, first_month: date):
    ws = wb.create_sheet(TREND)
    S.sheet_chrome(ws, S.NAVY_MID, gridlines=False, zoom=85)
    S.widths(ws, {"A": 12})
    for col in range(2, 21):
        ws.column_dimensions[CL(col)].width = 12.5

    S.title(ws, "A1", "08 — Trend analysis: monthly P&L, momentum and cohort counts", size=13)
    S.subtitle(ws, "A2", "Only cell A6 is typed. Every other month is =EDATE(previous,1), and every measure is "
                         "a SUMIFS over the fact table filtered to Load Status = PASS.")

    S.section(ws, "A4", "Monthly performance")
    S.header_row(ws, T_HDR, TREND_HEADERS, height=34)

    for i in range(T_MONTHS):
        r = T0 + i
        c = lambda col: ws.cell(row=r, column=col)
        if i == 0:
            S.body(c(1), S.MONTH_FMT, ink=S.INK_INPUT, align="center", bold=True).value = first_month
        else:
            S.body(c(1), S.MONTH_FMT, align="center", bold=True).value = f"=EDATE(A{r - 1},1)"
        S.body(c(2), S.INT, align="center").value = f'=SUMIFS(Fact_OrderFlag,Fact_Month,$A{r},Fact_Status,"PASS")'
        S.body(c(3), S.INT, align="center").value = f'=SUMIFS(Fact_Qty,Fact_Month,$A{r},Fact_Status,"PASS")'
        S.body(c(4), S.MONEY0).value = f'=SUMIFS(Fact_Gross,Fact_Month,$A{r},Fact_Status,"PASS")'
        S.body(c(5), S.MONEY0).value = f'=SUMIFS(Fact_DiscountAmt,Fact_Month,$A{r},Fact_Status,"PASS")'
        S.body(c(6), S.MONEY0, bold=True).value = f'=SUMIFS(Fact_NetRevenue,Fact_Month,$A{r},Fact_Status,"PASS")'
        S.body(c(7), S.MONEY0).value = f'=SUMIFS(Fact_COGS,Fact_Month,$A{r},Fact_Status,"PASS")'
        S.body(c(8), S.MONEY0).value = f"=F{r}-G{r}"
        S.body(c(9), S.PCT1, align="center").value = f"=IFERROR(H{r}/F{r},0)"
        S.body(c(10), S.MONEY0).value = f"=IFERROR(F{r}/B{r},0)"
        S.body(c(11), S.PCT1, align="center").value = (
            '=""' if i == 0 else f'=IFERROR(F{r}/F{r - 1}-1,"")')
        S.body(c(12), S.MONEY0).value = (
            '=""' if i < 2 else f"=AVERAGE(F{r - 2}:F{r})")
        S.body(c(13), S.MONEY0).value = f"=SUM($F${T0}:F{r})"
        S.body(c(14), S.MONEY0).value = f"=F{r}-MonthlyRevTarget"
        S.body(c(15), align="center", size=8).value = (
            f'=IF(F{r}>=MonthlyRevTarget,"On target",'
            f'IF(F{r}>=MonthlyRevTarget*0.9,"Watch","Below"))')
        S.body(c(16), S.PCT1, align="center").value = (
            f'=IFERROR(F{r}/INDEX($F${T0}:$F${T_END},MATCH(EDATE($A{r},-12),$A${T0}:$A${T_END},0))-1,"")')
        S.body(c(17), S.INT, align="center").value = f"=COUNTIFS(Cust_CohortMonth,$A{r})"
        # Distinct customers active in the month: COUNTIFS fed an array of criteria.
        S.body(c(18), S.INT, align="center").value = (
            f'=SUMPRODUCT((COUNTIFS(Fact_CustomerID,Cust_ID,Fact_Month,$A{r},Fact_Status,"PASS")>0)*1)')
        S.body(c(19), S.INT, align="center").value = f"=R{r}-Q{r}"

    # totals
    tot = T_TOT
    S.body(ws.cell(row=tot, column=1, value="Total / weighted"), bold=True, fill=S.BAND)
    for col in range(2, 9):
        letter = CL(col)
        fmt = S.INT if col <= 3 else S.MONEY0
        S.body(ws.cell(row=tot, column=col, value=f"=SUM({letter}{T0}:{letter}{T_END})"),
               fmt, bold=True, fill=S.BAND, align="center" if col <= 3 else None)
    S.body(ws.cell(row=tot, column=9, value=f"=IFERROR(H{tot}/F{tot},0)"), S.PCT1, bold=True,
           fill=S.BAND, align="center")
    S.body(ws.cell(row=tot, column=10, value=f"=IFERROR(F{tot}/B{tot},0)"), S.MONEY0, bold=True, fill=S.BAND)
    for col in (11, 12, 16):
        S.body(ws.cell(row=tot, column=col, value='=""'), bold=True, fill=S.BAND)
    S.body(ws.cell(row=tot, column=13, value=f"=M{T_END}"), S.MONEY0, bold=True, fill=S.BAND)
    S.body(ws.cell(row=tot, column=14,
                   value=f"=F{tot}-MonthlyRevTarget*COUNT($A${T0}:$A${T_END})"), S.MONEY0, bold=True, fill=S.BAND)
    S.body(ws.cell(row=tot, column=15,
                   value=f'=IF(F{tot}>=MonthlyRevTarget*COUNT($A${T0}:$A${T_END}),"On target","Below")'),
           bold=True, fill=S.BAND, align="center", size=8)
    S.body(ws.cell(row=tot, column=17, value=f"=SUM(Q{T0}:Q{T_END})"), S.INT, bold=True, fill=S.BAND, align="center")
    S.body(ws.cell(row=tot, column=18,
                   value='=SUMPRODUCT((COUNTIFS(Fact_CustomerID,Cust_ID,Fact_Status,"PASS")>0)*1)'),
           S.INT, bold=True, fill=S.BAND, align="center")
    S.body(ws.cell(row=tot, column=19, value=f"=R{tot}-Q{tot}"), S.INT, bold=True, fill=S.BAND, align="center")

    ws.conditional_formatting.add(f"F{T0}:F{T_END}", DataBarRule(
        start_type="num", start_value=0, end_type="max", color=S.NAVY_MID, showValue=True))
    ws.conditional_formatting.add(f"K{T0}:K{T_END}", CellIsRule(
        operator="lessThan", formula=["0"], font=Font(name=S.FONT, size=9, color=S.RED_TEXT)))
    ws.conditional_formatting.add(f"O{T0}:O{T_END}", CellIsRule(
        operator="equal", formula=['"On target"'], fill=PatternFill("solid", fgColor=S.GREEN_FILL),
        font=Font(name=S.FONT, size=8, color=S.GREEN_TEXT)))
    ws.conditional_formatting.add(f"O{T0}:O{T_END}", CellIsRule(
        operator="equal", formula=['"Below"'], fill=PatternFill("solid", fgColor=S.RED_FILL),
        font=Font(name=S.FONT, size=8, color=S.RED_TEXT)))
    ws.conditional_formatting.add(f"O{T0}:O{T_END}", CellIsRule(
        operator="equal", formula=['"Watch"'], fill=PatternFill("solid", fgColor=S.AMBER_FILL),
        font=Font(name=S.FONT, size=8, color=S.AMBER_TEXT)))

    S.note(ws, f"A{T_TOT + 2}",
           "MoM and the moving average are blank for the first months rather than zero. A zero would be a claim "
           "about a period that has no prior — blank is the honest answer, and it keeps the chart from dipping "
           "to the axis. YoY appears from month 13, where a comparable exists.")
    ws.merge_cells(start_row=T_TOT + 2, start_column=1, end_row=T_TOT + 3, end_column=8)

    # --- category matrix ---------------------------------------------------
    S.section(ws, f"A{CAT_HDR - 1}", "Net revenue by category and month  ·  one SUMIFS filled two directions")
    S.body(ws.cell(row=CAT_HDR, column=1, value="Category"), bold=True, fill=S.NAVY)
    ws.cell(row=CAT_HDR, column=1).font = Font(name=S.FONT, size=9, bold=True, color="FFFFFF")
    for i in range(T_MONTHS):
        cell = ws.cell(row=CAT_HDR, column=2 + i, value=f"=$A${T0 + i}")
        S.body(cell, S.MONTH_FMT, bold=True, align="center", fill=S.NAVY)
        cell.font = Font(name=S.FONT, size=9, bold=True, color="FFFFFF")
    tot_col = 2 + T_MONTHS
    S.body(ws.cell(row=CAT_HDR, column=tot_col, value="Total"), bold=True, align="center", fill=S.NAVY)
    ws.cell(row=CAT_HDR, column=tot_col).font = Font(name=S.FONT, size=9, bold=True, color="FFFFFF")

    for i, cat in enumerate(CATEGORIES):
        r = CAT0 + i
        S.body(ws.cell(row=r, column=1, value=cat), bold=True)
        for j in range(T_MONTHS):
            col = 2 + j
            S.body(ws.cell(row=r, column=col,
                           value=f'=SUMIFS(Fact_NetRevenue,Fact_Category,$A{r},'
                                 f'Fact_Month,{CL(col)}${CAT_HDR},Fact_Status,"PASS")'), S.MONEY0)
        S.body(ws.cell(row=r, column=tot_col,
                       value=f"=SUM(B{r}:{CL(tot_col - 1)}{r})"), S.MONEY0, bold=True, fill=S.BAND_SOFT)
    S.body(ws.cell(row=CAT_TOT, column=1, value="Total"), bold=True, fill=S.BAND)
    for col in range(2, tot_col + 1):
        S.body(ws.cell(row=CAT_TOT, column=col,
                       value=f"=SUM({CL(col)}{CAT0}:{CL(col)}{CAT_END})"), S.MONEY0, bold=True, fill=S.BAND)
    ws.conditional_formatting.add(
        f"B{CAT0}:{CL(tot_col - 1)}{CAT_END}",
        ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color=S.STEEL))

    # --- channel mix -------------------------------------------------------
    S.section(ws, f"A{CH_HDR - 1}", "Channel mix")
    S.header_row(ws, CH_HDR, ["Channel", "Net Revenue", "Share", "Orders", "AOV",
                              "Margin %", "Avg Discount %"], height=26)
    for i, ch in enumerate(CHANNELS):
        r = CH0 + i
        S.body(ws.cell(row=r, column=1, value=ch), bold=True)
        S.body(ws.cell(row=r, column=2,
                       value=f'=SUMIFS(Fact_NetRevenue,Fact_Channel,$A{r},Fact_Status,"PASS")'), S.MONEY0)
        S.body(ws.cell(row=r, column=3, value=f"=IFERROR(B{r}/$B${CH_TOT},0)"), S.PCT1, align="center")
        S.body(ws.cell(row=r, column=4,
                       value=f'=SUMIFS(Fact_OrderFlag,Fact_Channel,$A{r},Fact_Status,"PASS")'), S.INT, align="center")
        S.body(ws.cell(row=r, column=5, value=f"=IFERROR(B{r}/D{r},0)"), S.MONEY0)
        S.body(ws.cell(row=r, column=6,
                       value=f'=IFERROR(SUMIFS(Fact_GrossProfit,Fact_Channel,$A{r},Fact_Status,"PASS")/B{r},0)'),
               S.PCT1, align="center")
        S.body(ws.cell(row=r, column=7,
                       value=f'=IFERROR(SUMIFS(Fact_DiscountAmt,Fact_Channel,$A{r},Fact_Status,"PASS")'
                             f'/SUMIFS(Fact_Gross,Fact_Channel,$A{r},Fact_Status,"PASS"),0)'),
               S.PCT1, align="center")
    S.body(ws.cell(row=CH_TOT, column=1, value="Total"), bold=True, fill=S.BAND)
    S.body(ws.cell(row=CH_TOT, column=2, value=f"=SUM(B{CH0}:B{CH_END})"), S.MONEY0, bold=True, fill=S.BAND)
    S.body(ws.cell(row=CH_TOT, column=3, value=f"=SUM(C{CH0}:C{CH_END})"), S.PCT1, bold=True,
           fill=S.BAND, align="center")
    S.body(ws.cell(row=CH_TOT, column=4, value=f"=SUM(D{CH0}:D{CH_END})"), S.INT, bold=True,
           fill=S.BAND, align="center")
    S.body(ws.cell(row=CH_TOT, column=5, value=f"=IFERROR(B{CH_TOT}/D{CH_TOT},0)"), S.MONEY0, bold=True, fill=S.BAND)
    S.body(ws.cell(row=CH_TOT, column=6,
                   value=f'=IFERROR(SUMIFS(Fact_GrossProfit,Fact_Status,"PASS")/B{CH_TOT},0)'),
           S.PCT1, bold=True, fill=S.BAND, align="center")
    S.body(ws.cell(row=CH_TOT, column=7,
                   value=f'=IFERROR(SUMIFS(Fact_DiscountAmt,Fact_Status,"PASS")'
                         f'/SUMIFS(Fact_Gross,Fact_Status,"PASS"),0)'),
           S.PCT1, bold=True, fill=S.BAND, align="center")
    S.note(ws, f"A{CH_TOT + 2}",
           "An 'Unclassified' row appearing here would mean the crosswalk on 03_Staging_Clean has fallen behind "
           "the source. 13_QA_Controls tests for exactly that.")
    ws.merge_cells(start_row=CH_TOT + 2, start_column=1, end_row=CH_TOT + 3, end_column=7)
    ws.freeze_panes = f"B{T0}"
    return ws


# --------------------------------------------------------------------------
# 09_Product_Analysis
# --------------------------------------------------------------------------
P_HDR, P0 = 5, 6
P_TOP_HDR, P_TOP0, TOP_N = 34, 35, 10
P_CAT_HDR, P_CAT0 = 48, 49


def build_product(wb, n_products, dp_last):
    ws = wb.create_sheet(PROD)
    S.sheet_chrome(ws, S.NAVY_MID, gridlines=False, zoom=85)
    S.widths(ws, {"A": 12, "B": 22, "C": 13, "D": 9, "E": 9, "F": 13, "G": 12, "H": 13,
                  "I": 13, "J": 10, "K": 12, "L": 11, "M": 8, "N": 15, "O": 12, "P": 9,
                  "Q": 12, "R": 20})
    p_end = P0 + n_products - 1
    p_tot = p_end + 1

    S.title(ws, "A1", "09 — Product analysis: contribution, Pareto and discount leakage", size=13)
    S.subtitle(ws, "A2", "Rank is made unique with a COUNTIF tie-break so a top-N list can be retrieved by "
                         "INDEX/MATCH without two products at the same rank colliding.")

    S.section(ws, "A4", "Per-SKU performance")
    S.header_row(ws, P_HDR, ["SKU", "Product", "Category", "Units", "Lines", "Gross Revenue",
                             "Discount", "Net Revenue", "Gross Profit", "Margin %",
                             "Avg Discount %", "Rev Share", "Rank", "Cumulative Rev",
                             "Cumulative %", "ABC", "vs Target GM", "Flag"], height=34)

    for i in range(n_products):
        r = P0 + i
        c = lambda col: ws.cell(row=r, column=col)
        S.body(c(1), bold=True, ink=S.INK_LINK).value = f"='{DPROD}'!A{R0 + i}"
        S.body(c(2)).value = f'=IFERROR(INDEX(Dim_ProductName,MATCH($A{r},Dim_SKU,0)),"n/a")'
        S.body(c(3), align="center").value = f'=IFERROR(INDEX(Dim_Category,MATCH($A{r},Dim_SKU,0)),"n/a")'
        S.body(c(4), S.INT, align="center").value = f'=SUMIFS(Fact_Qty,Fact_SKU,$A{r},Fact_Status,"PASS")'
        S.body(c(5), S.INT, align="center").value = f'=COUNTIFS(Fact_SKU,$A{r},Fact_Status,"PASS")'
        S.body(c(6), S.MONEY0).value = f'=SUMIFS(Fact_Gross,Fact_SKU,$A{r},Fact_Status,"PASS")'
        S.body(c(7), S.MONEY0).value = f'=SUMIFS(Fact_DiscountAmt,Fact_SKU,$A{r},Fact_Status,"PASS")'
        S.body(c(8), S.MONEY0, bold=True).value = f'=SUMIFS(Fact_NetRevenue,Fact_SKU,$A{r},Fact_Status,"PASS")'
        S.body(c(9), S.MONEY0).value = f'=SUMIFS(Fact_GrossProfit,Fact_SKU,$A{r},Fact_Status,"PASS")'
        S.body(c(10), S.PCT1, align="center").value = f"=IFERROR(I{r}/H{r},0)"
        S.body(c(11), S.PCT1, align="center").value = f"=IFERROR(G{r}/F{r},0)"
        S.body(c(12), S.PCT1, align="center").value = f"=IFERROR(H{r}/$H${p_tot},0)"
        S.body(c(13), S.INT, align="center", bold=True).value = (
            f"=RANK(H{r},$H${P0}:$H${p_end})+COUNTIF($H${P0}:H{r},H{r})-1")
        S.body(c(14), S.MONEY0).value = (
            f'=SUMIFS($H${P0}:$H${p_end},$M${P0}:$M${p_end},"<="&M{r})')
        S.body(c(15), S.PCT1, align="center").value = f"=IFERROR(N{r}/$H${p_tot},0)"
        S.body(c(16), align="center", bold=True).value = (
            f'=IF(O{r}<=ABC_A_Cutoff,"A",IF(O{r}<=ABC_B_Cutoff,"B","C"))')
        S.body(c(17), S.PCT1, align="center").value = f"=J{r}-TargetGM"
        S.body(c(18), size=8).value = (
            f'=IF(H{r}=0,"No sales in period",'
            f'IF(J{r}<TargetGM,"Below target margin",'
            f'IF(K{r}>0.15,"Heavy discounting","OK")))')

    S.body(ws.cell(row=p_tot, column=1, value="Total"), bold=True, fill=S.BAND)
    for col in (4, 5):
        S.body(ws.cell(row=p_tot, column=col, value=f"=SUM({CL(col)}{P0}:{CL(col)}{p_end})"),
               S.INT, bold=True, fill=S.BAND, align="center")
    for col in (6, 7, 8, 9):
        S.body(ws.cell(row=p_tot, column=col, value=f"=SUM({CL(col)}{P0}:{CL(col)}{p_end})"),
               S.MONEY0, bold=True, fill=S.BAND)
    S.body(ws.cell(row=p_tot, column=10, value=f"=IFERROR(I{p_tot}/H{p_tot},0)"), S.PCT1,
           bold=True, fill=S.BAND, align="center")
    S.body(ws.cell(row=p_tot, column=11, value=f"=IFERROR(G{p_tot}/F{p_tot},0)"), S.PCT1,
           bold=True, fill=S.BAND, align="center")
    S.body(ws.cell(row=p_tot, column=12, value=f"=SUM(L{P0}:L{p_end})"), S.PCT1,
           bold=True, fill=S.BAND, align="center")

    ws.conditional_formatting.add(f"H{P0}:H{p_end}", DataBarRule(
        start_type="num", start_value=0, end_type="max", color=S.NAVY_MID, showValue=True))
    ws.conditional_formatting.add(f"P{P0}:P{p_end}", CellIsRule(
        operator="equal", formula=['"A"'], fill=PatternFill("solid", fgColor=S.GREEN_FILL),
        font=Font(name=S.FONT, size=9, bold=True, color=S.GREEN_TEXT)))
    ws.conditional_formatting.add(f"P{P0}:P{p_end}", CellIsRule(
        operator="equal", formula=['"C"'], fill=PatternFill("solid", fgColor=S.RED_FILL),
        font=Font(name=S.FONT, size=9, bold=True, color=S.RED_TEXT)))
    ws.conditional_formatting.add(f"Q{P0}:Q{p_end}", CellIsRule(
        operator="lessThan", formula=["0"], font=Font(name=S.FONT, size=9, color=S.RED_TEXT)))
    ws.conditional_formatting.add(f"R{P0}:R{p_end}", CellIsRule(
        operator="notEqual", formula=['"OK"'],
        font=Font(name=S.FONT, size=8, color=S.AMBER_TEXT)))

    # --- top N -------------------------------------------------------------
    S.section(ws, f"A{P_TOP_HDR - 1}", f"Top {TOP_N} by net revenue  ·  retrieved by INDEX/MATCH on the unique rank")
    S.header_row(ws, P_TOP_HDR, ["Rank", "SKU", "Product", "Net Revenue", "Gross Profit",
                                 "Margin %", "Rev Share", "Cumulative %", "ABC"], height=26)
    for n in range(1, TOP_N + 1):
        r = P_TOP0 + n - 1
        S.body(ws.cell(row=r, column=1, value=n), S.INT, bold=True, align="center", ink=S.INK_INPUT)
        src = f"MATCH($A{r},$M${P0}:$M${p_end},0)"
        for col, srccol, fmt in ((2, "A", None), (3, "B", None), (4, "H", S.MONEY0),
                                 (5, "I", S.MONEY0), (6, "J", S.PCT1), (7, "L", S.PCT1),
                                 (8, "O", S.PCT1), (9, "P", None)):
            S.body(ws.cell(row=r, column=col,
                           value=f'=IFERROR(INDEX(${srccol}${P0}:${srccol}${p_end},{src}),"n/a")'),
                   fmt, align="center" if col in (2, 6, 7, 8, 9) else None,
                   bold=(col == 4))
    S.note(ws, f"K{P_TOP_HDR}",
           "RANK alone repeats a value on a tie, and MATCH would then return the same product twice. "
           "Adding COUNTIF over the expanding range above each row breaks the tie by position, which makes "
           "the rank a usable key.")
    ws.merge_cells(start_row=P_TOP_HDR, start_column=11, end_row=P_TOP_HDR + 4, end_column=16)

    # --- category rollup ---------------------------------------------------
    p_cat_end = P_CAT0 + len(CATEGORIES) - 1
    S.section(ws, f"A{P_CAT_HDR - 1}", "Category rollup")
    S.header_row(ws, P_CAT_HDR, ["Category", "SKUs", "Units", "Net Revenue", "Gross Profit",
                                 "Margin %", "Rev Share", "Class A SKUs"], height=26)
    for i, cat in enumerate(CATEGORIES):
        r = P_CAT0 + i
        S.body(ws.cell(row=r, column=1, value=cat), bold=True)
        S.body(ws.cell(row=r, column=2, value=f"=COUNTIF(Dim_Category,$A{r})"), S.INT, align="center")
        S.body(ws.cell(row=r, column=3,
                       value=f'=SUMIFS(Fact_Qty,Fact_Category,$A{r},Fact_Status,"PASS")'), S.INT, align="center")
        S.body(ws.cell(row=r, column=4,
                       value=f'=SUMIFS(Fact_NetRevenue,Fact_Category,$A{r},Fact_Status,"PASS")'),
               S.MONEY0, bold=True)
        S.body(ws.cell(row=r, column=5,
                       value=f'=SUMIFS(Fact_GrossProfit,Fact_Category,$A{r},Fact_Status,"PASS")'), S.MONEY0)
        S.body(ws.cell(row=r, column=6, value=f"=IFERROR(E{r}/D{r},0)"), S.PCT1, align="center")
        S.body(ws.cell(row=r, column=7, value=f"=IFERROR(D{r}/$H${p_tot},0)"), S.PCT1, align="center")
        S.body(ws.cell(row=r, column=8,
                       value=f'=COUNTIFS($C${P0}:$C${p_end},$A{r},$P${P0}:$P${p_end},"A")'),
               S.INT, align="center")
    r = p_cat_end + 1
    S.body(ws.cell(row=r, column=1, value="Total"), bold=True, fill=S.BAND)
    for col, fmt in ((2, S.INT), (3, S.INT), (4, S.MONEY0), (5, S.MONEY0), (8, S.INT)):
        S.body(ws.cell(row=r, column=col, value=f"=SUM({CL(col)}{P_CAT0}:{CL(col)}{p_cat_end})"),
               fmt, bold=True, fill=S.BAND, align="center" if fmt is S.INT else None)
    S.body(ws.cell(row=r, column=6, value=f"=IFERROR(E{r}/D{r},0)"), S.PCT1, bold=True, fill=S.BAND, align="center")
    S.body(ws.cell(row=r, column=7, value=f"=SUM(G{P_CAT0}:G{p_cat_end})"), S.PCT1, bold=True,
           fill=S.BAND, align="center")

    ws.freeze_panes = f"C{P0}"
    return ws, p_end, p_tot


# --------------------------------------------------------------------------
# 10_Customer_Analysis
# --------------------------------------------------------------------------
C_HDR, C0 = 5, 6
RFM_SEGMENTS = ["Champion", "Big spender", "New / Promising", "Developing", "At risk", "Dormant"]
SEG_NAMES = ["Retail", "SMB", "Enterprise"]
REG_NAMES = ["North", "South", "East", "West"]


def build_customer(wb, n_customers):
    ws = wb.create_sheet(CUST)
    S.sheet_chrome(ws, S.NAVY_MID, gridlines=False, zoom=85)
    S.widths(ws, {"A": 12, "B": 21, "C": 12, "D": 9, "E": 9, "F": 8, "G": 14, "H": 13,
                  "I": 11, "J": 13, "K": 13, "L": 12, "M": 11, "N": 6, "O": 6, "P": 6,
                  "Q": 8, "R": 17, "S": 11, "T": 13})
    c_end = C0 + n_customers - 1
    c_tot = c_end + 1
    mx_hdr, mx0 = c_tot + 4, c_tot + 5
    mx_end = mx0 + len(SEG_NAMES) - 1
    rfm_hdr, rfm0 = mx_end + 5, mx_end + 6
    rfm_end = rfm0 + len(RFM_SEGMENTS) - 1

    S.title(ws, "A1", "10 — Customer analysis: RFM, cohorts and lifetime value", size=13)
    S.subtitle(ws, "A2", "First and last order dates come from SUMPRODUCT array logic — no helper columns on the "
                         "fact table, and no Ctrl+Shift+Enter required.")

    S.section(ws, "A4", "Per-customer scorecard")
    S.header_row(ws, C_HDR, ["Customer ID", "Customer", "Segment", "Region", "Orders", "Lines",
                             "Net Revenue", "Gross Profit", "AOV", "First Order", "Last Order",
                             "Cohort Month", "Recency (d)", "R", "F", "M", "RFM", "RFM Segment",
                             "Tenure (mo)", "Value / Month"], height=34)

    for i in range(n_customers):
        r = C0 + i
        c = lambda col: ws.cell(row=r, column=col)
        S.body(c(1), bold=True, ink=S.INK_LINK).value = f"='{DCUST}'!A{R0 + i}"
        S.body(c(2)).value = f'=IFERROR(INDEX(Cust_Name,MATCH($A{r},Cust_ID,0)),"n/a")'
        S.body(c(3), align="center").value = f'=IFERROR(INDEX(Cust_Segment,MATCH($A{r},Cust_ID,0)),"n/a")'
        S.body(c(4), align="center").value = f'=IFERROR(INDEX(Cust_Region,MATCH($A{r},Cust_ID,0)),"n/a")'
        S.body(c(5), S.INT, align="center").value = (
            f'=SUMIFS(Fact_OrderFlag,Fact_CustomerID,$A{r},Fact_Status,"PASS")')
        S.body(c(6), S.INT, align="center").value = f'=COUNTIFS(Fact_CustomerID,$A{r},Fact_Status,"PASS")'
        S.body(c(7), S.MONEY0, bold=True).value = (
            f'=SUMIFS(Fact_NetRevenue,Fact_CustomerID,$A{r},Fact_Status,"PASS")')
        S.body(c(8), S.MONEY0).value = f'=SUMIFS(Fact_GrossProfit,Fact_CustomerID,$A{r},Fact_Status,"PASS")'
        S.body(c(9), S.MONEY0).value = f"=IFERROR(G{r}/E{r},0)"
        # MIN over a filtered range without CSE: push non-matching rows far into the future, then take the MIN.
        S.body(c(10), S.DATE_FMT, align="center").value = (
            f"=IF($E{r}=0,0,SUMPRODUCT(MIN(Fact_Date+"
            f'((Fact_CustomerID<>$A{r})+(Fact_Status<>"PASS")>0)*1000000)))')
        S.body(c(11), S.DATE_FMT, align="center").value = (
            f"=IF($E{r}=0,0,SUMPRODUCT(MAX((Fact_CustomerID=$A{r})*"
            f'(Fact_Status="PASS")*Fact_Date)))')
        S.body(c(12), S.MONTH_FMT, align="center").value = (
            f"=IF($J{r}=0,0,DATE(YEAR($J{r}),MONTH($J{r}),1))")
        S.body(c(13), S.INT, align="center").value = f"=IF($E{r}=0,9999,AsOfDate-$K{r})"
        S.body(c(14), S.INT, align="center", bold=True).value = (
            f"=IF($M{r}<=PERCENTILE($M${C0}:$M${c_end},0.2),5,"
            f"IF($M{r}<=PERCENTILE($M${C0}:$M${c_end},0.4),4,"
            f"IF($M{r}<=PERCENTILE($M${C0}:$M${c_end},0.6),3,"
            f"IF($M{r}<=PERCENTILE($M${C0}:$M${c_end},0.8),2,1))))")
        S.body(c(15), S.INT, align="center", bold=True).value = (
            f"=IF($E{r}>=PERCENTILE($E${C0}:$E${c_end},0.8),5,"
            f"IF($E{r}>=PERCENTILE($E${C0}:$E${c_end},0.6),4,"
            f"IF($E{r}>=PERCENTILE($E${C0}:$E${c_end},0.4),3,"
            f"IF($E{r}>=PERCENTILE($E${C0}:$E${c_end},0.2),2,1))))")
        S.body(c(16), S.INT, align="center", bold=True).value = (
            f"=IF($G{r}>=PERCENTILE($G${C0}:$G${c_end},0.8),5,"
            f"IF($G{r}>=PERCENTILE($G${C0}:$G${c_end},0.6),4,"
            f"IF($G{r}>=PERCENTILE($G${C0}:$G${c_end},0.4),3,"
            f"IF($G{r}>=PERCENTILE($G${C0}:$G${c_end},0.2),2,1))))")
        S.body(c(17), align="center").value = f"=$N{r}&$O{r}&$P{r}"
        S.body(c(18), size=8, align="center").value = (
            f'=IF(AND($N{r}>=4,$O{r}>=4,$P{r}>=4),"Champion",'
            f'IF(AND($N{r}>=4,$O{r}<=2),"New / Promising",'
            f'IF(AND($N{r}<=2,$O{r}>=4),"At risk",'
            f'IF(AND($N{r}<=2,$O{r}<=2),"Dormant",'
            f'IF($P{r}>=4,"Big spender","Developing")))))')
        S.body(c(19), S.DEC1, align="center").value = (
            f"=IF($J{r}=0,0,ROUND((AsOfDate-$J{r})/30.4375,1))")
        S.body(c(20), S.MONEY0).value = f"=IFERROR($G{r}/MAX($S{r},1),0)"

    S.body(ws.cell(row=c_tot, column=1, value="Total"), bold=True, fill=S.BAND)
    for col, fmt in ((5, S.INT), (6, S.INT), (7, S.MONEY0), (8, S.MONEY0)):
        S.body(ws.cell(row=c_tot, column=col, value=f"=SUM({CL(col)}{C0}:{CL(col)}{c_end})"),
               fmt, bold=True, fill=S.BAND, align="center" if fmt is S.INT else None)
    S.body(ws.cell(row=c_tot, column=9, value=f"=IFERROR(G{c_tot}/E{c_tot},0)"), S.MONEY0,
           bold=True, fill=S.BAND)
    S.body(ws.cell(row=c_tot, column=13, value=f"=ROUND(AVERAGE(M{C0}:M{c_end}),0)"), S.INT,
           bold=True, fill=S.BAND, align="center")

    ws.conditional_formatting.add(f"G{C0}:G{c_end}", DataBarRule(
        start_type="num", start_value=0, end_type="max", color=S.NAVY_MID, showValue=True))
    ws.conditional_formatting.add(f"N{C0}:P{c_end}", ColorScaleRule(
        start_type="num", start_value=1, start_color=S.RED_FILL,
        mid_type="num", mid_value=3, mid_color="FFFFFF",
        end_type="num", end_value=5, end_color=S.GREEN_FILL))
    ws.conditional_formatting.add(f"R{C0}:R{c_end}", CellIsRule(
        operator="equal", formula=['"Champion"'], fill=PatternFill("solid", fgColor=S.GREEN_FILL),
        font=Font(name=S.FONT, size=8, bold=True, color=S.GREEN_TEXT)))
    ws.conditional_formatting.add(f"R{C0}:R{c_end}", CellIsRule(
        operator="equal", formula=['"At risk"'], fill=PatternFill("solid", fgColor=S.AMBER_FILL),
        font=Font(name=S.FONT, size=8, bold=True, color=S.AMBER_TEXT)))
    ws.conditional_formatting.add(f"R{C0}:R{c_end}", CellIsRule(
        operator="equal", formula=['"Dormant"'], fill=PatternFill("solid", fgColor=S.RED_FILL),
        font=Font(name=S.FONT, size=8, bold=True, color=S.RED_TEXT)))

    # --- segment x region --------------------------------------------------
    S.section(ws, f"A{mx_hdr - 1}", "Net revenue by segment and region")
    S.header_row(ws, mx_hdr, ["Segment"] + REG_NAMES + ["Total", "Share"], height=26)
    for i, seg in enumerate(SEG_NAMES):
        r = mx0 + i
        S.body(ws.cell(row=r, column=1, value=seg), bold=True)
        for j, reg in enumerate(REG_NAMES):
            col = 2 + j
            S.body(ws.cell(row=r, column=col,
                           value=f'=SUMIFS(Fact_NetRevenue,Fact_Segment,$A{r},'
                                 f'Fact_Region,{CL(col)}${mx_hdr},Fact_Status,"PASS")'), S.MONEY0)
        S.body(ws.cell(row=r, column=6, value=f"=SUM(B{r}:E{r})"), S.MONEY0, bold=True, fill=S.BAND_SOFT)
        S.body(ws.cell(row=r, column=7, value=f"=IFERROR(F{r}/$F${mx_end + 1},0)"), S.PCT1, align="center")
    r = mx_end + 1
    S.body(ws.cell(row=r, column=1, value="Total"), bold=True, fill=S.BAND)
    for col in range(2, 7):
        S.body(ws.cell(row=r, column=col, value=f"=SUM({CL(col)}{mx0}:{CL(col)}{mx_end})"),
               S.MONEY0, bold=True, fill=S.BAND)
    S.body(ws.cell(row=r, column=7, value=f"=SUM(G{mx0}:G{mx_end})"), S.PCT1, bold=True,
           fill=S.BAND, align="center")
    ws.conditional_formatting.add(f"B{mx0}:E{mx_end}", ColorScaleRule(
        start_type="min", start_color="FFFFFF", end_type="max", end_color=S.STEEL))

    # --- RFM summary -------------------------------------------------------
    S.section(ws, f"A{rfm_hdr - 1}", "RFM segment summary  ·  who to call on Monday")
    S.header_row(ws, rfm_hdr, ["RFM Segment", "Customers", "Share of base", "Net Revenue",
                               "Share of revenue", "Avg Orders", "Avg Recency (d)", "Action"], height=26)
    actions = {
        "Champion": "Protect. Early access, no discount needed.",
        "Big spender": "Grow basket. Bundle the attach categories.",
        "New / Promising": "Onboard. Second-order incentive.",
        "Developing": "Nurture. Category cross-sell.",
        "At risk": "Win back before the next cycle closes.",
        "Dormant": "Low-cost reactivation only.",
    }
    for i, seg in enumerate(RFM_SEGMENTS):
        r = rfm0 + i
        S.body(ws.cell(row=r, column=1, value=seg), bold=True)
        S.body(ws.cell(row=r, column=2, value=f"=COUNTIF($R${C0}:$R${c_end},$A{r})"), S.INT, align="center")
        S.body(ws.cell(row=r, column=3, value=f"=IFERROR(B{r}/$B${rfm_end + 1},0)"), S.PCT1, align="center")
        S.body(ws.cell(row=r, column=4,
                       value=f"=SUMIF($R${C0}:$R${c_end},$A{r},$G${C0}:$G${c_end})"), S.MONEY0, bold=True)
        S.body(ws.cell(row=r, column=5, value=f"=IFERROR(D{r}/$D${rfm_end + 1},0)"), S.PCT1, align="center")
        S.body(ws.cell(row=r, column=6,
                       value=f"=IFERROR(SUMIF($R${C0}:$R${c_end},$A{r},$E${C0}:$E${c_end})/B{r},0)"),
               S.DEC1, align="center")
        S.body(ws.cell(row=r, column=7,
                       value=f"=IFERROR(SUMIF($R${C0}:$R${c_end},$A{r},$M${C0}:$M${c_end})/B{r},0)"),
               S.INT, align="center")
        S.body(ws.cell(row=r, column=8, value=actions[seg]), size=8, ink=S.GREY_TEXT)
    r = rfm_end + 1
    S.body(ws.cell(row=r, column=1, value="Total"), bold=True, fill=S.BAND)
    S.body(ws.cell(row=r, column=2, value=f"=SUM(B{rfm0}:B{rfm_end})"), S.INT, bold=True,
           fill=S.BAND, align="center")
    S.body(ws.cell(row=r, column=3, value=f"=SUM(C{rfm0}:C{rfm_end})"), S.PCT1, bold=True,
           fill=S.BAND, align="center")
    S.body(ws.cell(row=r, column=4, value=f"=SUM(D{rfm0}:D{rfm_end})"), S.MONEY0, bold=True, fill=S.BAND)
    S.body(ws.cell(row=r, column=5, value=f"=SUM(E{rfm0}:E{rfm_end})"), S.PCT1, bold=True,
           fill=S.BAND, align="center")
    S.note(ws, f"A{r + 2}",
           "The scores are quintiles of this population, not fixed thresholds — so the segmentation "
           "re-baselines itself when the data changes instead of quietly emptying out.")
    ws.merge_cells(start_row=r + 2, start_column=1, end_row=r + 3, end_column=8)

    ws.freeze_panes = f"C{C0}"
    return ws, c_end, c_tot


# --------------------------------------------------------------------------
# 13_QA_Controls  (built before the dashboard, which reports its verdict)
# --------------------------------------------------------------------------
QA_HDR, QA0 = 6, 7
RAW_FIELDS = [("Order ID", "B"), ("Order Date", "C"), ("Customer Name", "D"), ("SKU", "E"),
              ("Quantity", "F"), ("Unit Price", "G"), ("Discount", "H"),
              ("Channel", "I"), ("Order Status", "J")]


def build_qa(wb, raw_last, stg_last, fact_last, p_tot, c_tot, n_dupes):
    ws = wb.create_sheet(QA)
    S.sheet_chrome(ws, "C55A11", gridlines=False)
    S.widths(ws, {"A": 4, "B": 44, "C": 16, "D": 16, "E": 14, "F": 10, "G": 58})

    S.title(ws, "A1", "13 — QA controls: does every layer still tie out?", size=13)
    S.subtitle(ws, "A2", "A workbook that produces a wrong number and looks confident is worse than one that "
                         "breaks. These tests are the reason anyone should trust the dashboard.")

    pass_net = 'SUMIFS(Fact_NetRevenue,Fact_Status,"PASS")'
    checks = [
        ("Bronze to silver: no row gained or lost", "equal",
         f"=COUNT('{RAW}'!$A${R0}:$A${raw_last})", f"=COUNT('{STG}'!$A${R0}:$A${stg_last})", S.INT,
         "Staging classifies rows, it never filters them. Grain is preserved by design."),
        ("Silver to gold: no row gained or lost", "equal",
         f"=COUNT('{STG}'!$A${R0}:$A${stg_last})", f"=COUNT('{FACT}'!$A${R0}:$A${fact_last})", S.INT,
         "Rejected rows travel to the fact table carrying their status."),
        ("Gross revenue recomputes from staging inputs", "equal",
         f"=SUMPRODUCT('{STG}'!$G${R0}:$G${stg_last},'{STG}'!$I${R0}:$I${stg_last})",
         "=SUM(Fact_Gross)", S.MONEY0,
         "Quantity x price, recalculated independently of the fact table's own arithmetic."),
        ("Net = gross - discount on every single row", "equal", "=0",
         "=SUMPRODUCT(ABS(Fact_NetRevenue-(Fact_Gross-Fact_DiscountAmt)))", S.MONEY2,
         "Row-level identity, not a total. A total can net two errors to zero; this cannot."),
        ("Gross profit ties to net revenue less COGS", "equal",
         "=SUM(Fact_NetRevenue)-SUM(Fact_COGS)", "=SUM(Fact_GrossProfit)", S.MONEY0, ""),
        ("08_Trend total ties to the fact table", "equal", f"={pass_net}",
         f"='{TREND}'!$F${T_TOT}", S.MONEY0, "The dashboard headline number, traced back one layer."),
        ("09_Product total ties to the fact table", "equal", f"={pass_net}",
         f"='{PROD}'!$H${p_tot}", S.MONEY0, "Catches a SKU present in sales but missing from the master."),
        ("10_Customer total ties to the fact table", "equal", f"={pass_net}",
         f"='{CUST}'!$G${c_tot}", S.MONEY0, "Catches a customer whose orders never got attributed."),
        ("Channel mix ties to the fact table", "equal", f"={pass_net}",
         f"='{TREND}'!$B${CH_TOT}", S.MONEY0,
         "If the crosswalk misses a spelling, revenue lands outside the four buckets and this fails."),
        ("No surviving row has a non-positive quantity", "equal", "=0",
         '=COUNTIFS(Fact_Status,"PASS",Fact_Qty,"<=0")', S.INT, ""),
        ("No surviving row has an unmatched product", "equal", "=0",
         '=COUNTIFS(Fact_Status,"PASS",Fact_Category,"n/a")', S.INT, "Referential integrity, product side."),
        ("No surviving row has an unmatched customer", "equal", "=0",
         '=COUNTIFS(Fact_Status,"PASS",Fact_Segment,"n/a")', S.INT, "Referential integrity, customer side."),
        ("No unmapped channel reaches the fact table", "equal", "=0",
         '=COUNTIFS(Fact_Status,"PASS",Fact_Channel,"Unclassified")', S.INT, ""),
        ("Every surviving line carries positive net revenue", "equal", "=0",
         '=COUNTIFS(Fact_Status,"PASS",Fact_NetRevenue,"<=0")', S.INT, ""),
        ("Duplicates found = duplicates injected", "equal", None,
         '=COUNTIF(Stg_Duplicate,"Duplicate")', S.INT,
         "Expected value is an input, not a formula. Source: generate_data.py appends this many re-run lines."),
        ("Reject rate within tolerance", "max", "=MaxRejectRate",
         '=COUNTIF(Stg_LoadStatus,"REJECT")/ROWS(Stg_LoadStatus)', S.PCT1,
         "The only check with a threshold rather than an identity — and the threshold is a parameter."),
    ]
    qa_end = QA0 + len(checks) - 1

    S.section(ws, "A4", "Reconciliation and integrity tests")
    S.header_row(ws, QA_HDR, ["#", "Check", "Expected", "Actual", "Variance", "Status", "Why it matters"],
                 height=26)
    for i, (name, rule, expected, actual, fmt, why) in enumerate(checks):
        r = QA0 + i
        S.body(ws.cell(row=r, column=1, value=i + 1), S.INT, align="center", size=8)
        S.body(ws.cell(row=r, column=2, value=name), size=9)
        if expected is None:
            S.input_cell(ws, f"C{r}", n_dupes, fmt)
        else:
            S.body(ws.cell(row=r, column=3, value=expected), fmt, align="center")
        S.body(ws.cell(row=r, column=4, value=actual), fmt, align="center")
        S.body(ws.cell(row=r, column=5, value=f"=D{r}-C{r}"), fmt, align="center")
        status = (f'=IF(ABS(E{r})<=0.01,"PASS","FAIL")' if rule == "equal"
                  else f'=IF(D{r}<=C{r},"PASS","FAIL")')
        S.body(ws.cell(row=r, column=6, value=status), bold=True, align="center")
        S.body(ws.cell(row=r, column=7, value=why), size=8, ink=S.GREY_TEXT, wrap=True)

    verdict = qa_end + 1
    S.body(ws.cell(row=verdict, column=2, value="Overall verdict"), bold=True, fill=S.BAND)
    for col in (1, 3, 4, 5, 7):
        S.body(ws.cell(row=verdict, column=col), fill=S.BAND)
    S.body(ws.cell(row=verdict, column=6,
                   value=f'=IF(COUNTIF(F{QA0}:F{qa_end},"FAIL")=0,"PASS","FAIL")'),
           bold=True, align="center", fill=S.BAND)
    ws.conditional_formatting.add(f"F{QA0}:F{verdict}", CellIsRule(
        operator="equal", formula=['"PASS"'], fill=PatternFill("solid", fgColor=S.GREEN_FILL),
        font=Font(name=S.FONT, size=9, bold=True, color=S.GREEN_TEXT)))
    ws.conditional_formatting.add(f"F{QA0}:F{verdict}", CellIsRule(
        operator="equal", formula=['"FAIL"'], fill=PatternFill("solid", fgColor=S.RED_FILL),
        font=Font(name=S.FONT, size=9, bold=True, color=S.RED_TEXT)))

    # --- load outcome breakdown -------------------------------------------
    b_hdr = verdict + 3
    b0 = b_hdr + 1
    S.section(ws, f"A{b_hdr - 1}", f"Where the {raw_last - R0 + 1} source rows went")
    S.header_row(ws, b_hdr, ["#", "Outcome", "Class", "Rows", "% of load", "Gross revenue withheld", ""],
                 height=26)
    rows_spec = [("PASS — loaded", "Loaded", '=COUNTIF(Stg_LoadStatus,"PASS")',
                  '=SUMPRODUCT((Stg_LoadStatus="PASS")*Fact_Gross)')]
    for reason, kind in REJECT_REASONS:
        rows_spec.append((reason, kind, f'=COUNTIF(Stg_RejectReason,"{reason}")',
                          f'=SUMPRODUCT((Stg_RejectReason="{reason}")*Fact_Gross)'))
    for i, (outcome, kind, count_f, rev_f) in enumerate(rows_spec):
        r = b0 + i
        S.body(ws.cell(row=r, column=1, value=i + 1), S.INT, align="center", size=8)
        S.body(ws.cell(row=r, column=2, value=outcome), size=9, bold=(i == 0))
        S.body(ws.cell(row=r, column=3, value=kind), size=8, align="center")
        S.body(ws.cell(row=r, column=4, value=count_f), S.INT, align="center")
        S.body(ws.cell(row=r, column=5, value=f"=IFERROR(D{r}/ROWS(Stg_LoadStatus),0)"), S.PCT1, align="center")
        S.body(ws.cell(row=r, column=6, value=rev_f), S.MONEY0)
    b_end = b0 + len(rows_spec) - 1
    r = b_end + 1
    S.body(ws.cell(row=r, column=2, value="Total"), bold=True, fill=S.BAND)
    for col, fmt in ((4, S.INT), (5, S.PCT1), (6, S.MONEY0)):
        S.body(ws.cell(row=r, column=col, value=f"=SUM({CL(col)}{b0}:{CL(col)}{b_end})"),
               fmt, bold=True, fill=S.BAND, align="center" if fmt is not S.MONEY0 else None)
    for col in (1, 3):
        S.body(ws.cell(row=r, column=col), fill=S.BAND)
    ws.conditional_formatting.add(f"D{b0}:D{b_end}", DataBarRule(
        start_type="num", start_value=0, end_type="max", color=S.STEEL, showValue=True))
    S.note(ws, f"G{b0}", "'Gross revenue withheld' is what each rule kept out of the reported figures. "
                         "It is the number a business owner actually wants when you say a load had errors — "
                         "not the row count.")
    ws.merge_cells(start_row=b0, start_column=7, end_row=b0 + 3, end_column=7)

    # --- completeness ------------------------------------------------------
    c_hdr = b_end + 4
    c_start = c_hdr + 1
    S.section(ws, f"A{c_hdr - 1}", "Source completeness, field by field")
    S.header_row(ws, c_hdr, ["#", "Raw field", "Populated", "Rows", "% populated", "Verdict", "Comment"],
                 height=26)
    comments = {
        "Discount": "Blank is meaningful here: no discount. Parsed to 0, not to an error.",
        "Unit Price": "The gap is real. Staging imputes from the price list and labels the row.",
    }
    for i, (field, col_letter) in enumerate(RAW_FIELDS):
        r = c_start + i
        S.body(ws.cell(row=r, column=1, value=i + 1), S.INT, align="center", size=8)
        S.body(ws.cell(row=r, column=2, value=field), size=9)
        S.body(ws.cell(row=r, column=3,
                       value=f"=SUMPRODUCT((TRIM('{RAW}'!${col_letter}${R0}:${col_letter}${raw_last})<>\"\")*1)"),
               S.INT, align="center")
        S.body(ws.cell(row=r, column=4, value=f"=ROWS('{RAW}'!${col_letter}${R0}:${col_letter}${raw_last})"),
               S.INT, align="center")
        S.body(ws.cell(row=r, column=5, value=f"=IFERROR(C{r}/D{r},0)"), S.PCT1, align="center")
        S.body(ws.cell(row=r, column=6,
                       value=f'=IF(E{r}=1,"Complete",IF(E{r}>=0.95,"Acceptable","Investigate"))'),
               size=8, align="center")
        S.body(ws.cell(row=r, column=7, value=comments.get(field, "")), size=8, ink=S.GREY_TEXT, wrap=True)
    c_last = c_start + len(RAW_FIELDS) - 1
    ws.conditional_formatting.add(f"E{c_start}:E{c_last}", DataBarRule(
        start_type="num", start_value=0, end_type="num", end_value=1, color=S.STEEL, showValue=True))
    ws.conditional_formatting.add(f"F{c_start}:F{c_last}", CellIsRule(
        operator="equal", formula=['"Investigate"'], fill=PatternFill("solid", fgColor=S.AMBER_FILL),
        font=Font(name=S.FONT, size=8, color=S.AMBER_TEXT)))

    # --- price provenance --------------------------------------------------
    p_hdr = c_last + 4
    S.section(ws, f"A{p_hdr - 1}", "Price provenance — how much of the revenue is imputed?")
    S.header_row(ws, p_hdr, ["#", "Price source", "Rows", "% of rows", "Gross revenue", "% of revenue", ""],
                 height=26)
    for i, src in enumerate(["As reported", "Imputed - price list", "Missing"]):
        r = p_hdr + 1 + i
        S.body(ws.cell(row=r, column=1, value=i + 1), S.INT, align="center", size=8)
        S.body(ws.cell(row=r, column=2, value=src), size=9)
        S.body(ws.cell(row=r, column=3, value=f'=COUNTIF(Stg_PriceSource,"{src}")'), S.INT, align="center")
        S.body(ws.cell(row=r, column=4, value=f"=IFERROR(C{r}/ROWS(Stg_PriceSource),0)"), S.PCT1, align="center")
        S.body(ws.cell(row=r, column=5,
                       value=f'=SUMPRODUCT((Stg_PriceSource="{src}")*(Stg_LoadStatus="PASS")*Fact_Gross)'),
               S.MONEY0)
        S.body(ws.cell(row=r, column=6, value=f"=IFERROR(E{r}/SUM($E${p_hdr + 1}:$E${p_hdr + 3}),0)"),
               S.PCT1, align="center")
    S.note(ws, f"A{p_hdr + 5}",
           "An analyst who does not publish this table is publishing imputed numbers as if they were measured. "
           "The share is small here, but the reader gets to decide whether it is small enough.")
    ws.merge_cells(start_row=p_hdr + 5, start_column=1, end_row=p_hdr + 6, end_column=7)
    return ws, QA0, verdict


# --------------------------------------------------------------------------
# 11_Dashboard
# --------------------------------------------------------------------------
def build_dashboard(wb, trend_ws, prod_ws, c_end, qa_first, qa_verdict, stg_last, p_tot):
    ws = wb.create_sheet(DASH)
    S.sheet_chrome(ws, S.NAVY, gridlines=False, zoom=90)
    for col in range(1, 16):
        ws.column_dimensions[CL(col)].width = 11.5

    S.title(ws, "A1", "11 — Executive dashboard")
    S.subtitle(ws, "A2", "Nothing on this sheet is typed. Every tile and every chart resolves to the fact table, "
                         "and the banner below resolves to the test sheet.")

    t = f"'{TREND}'!"
    cards = [
        ("Net revenue", f"={t}$F${T_TOT}", S.MONEY0, "18 months, surviving rows only"),
        ("Gross profit", f"={t}$H${T_TOT}", S.MONEY0, "after COGS from the product master"),
        ("Gross margin", f"={t}$I${T_TOT}", S.PCT1, "target set on 00_README"),
        ("Orders", f"={t}$B${T_TOT}", S.INT, "distinct orders, not order lines"),
        ("Units sold", f"={t}$C${T_TOT}", S.INT, "quantity across all categories"),
        ("Average order value", f"={t}$J${T_TOT}", S.MONEY0, "net revenue / distinct orders"),
        ("Active customers", f"=COUNTIF('{CUST}'!$E${C0}:$E${c_end},\">0\")", S.INT,
         "of 60 in the customer master"),
        ("Discount leakage", f"=IFERROR({t}$E${T_TOT}/{t}$D${T_TOT},0)", S.PCT1,
         "share of gross revenue given away"),
        ("Rows rejected at load", '=IFERROR(COUNTIF(Stg_LoadStatus,"REJECT")/ROWS(Stg_LoadStatus),0)',
         S.PCT1, "data-quality failures, not cancellations"),
        ("Best month", f"=IFERROR(INDEX({t}$A${T0}:$A${T_END},"
                       f"MATCH(MAX({t}$F${T0}:$F${T_END}),{t}$F${T0}:$F${T_END},0)),0)",
         S.MONTH_FMT, "peak net revenue in the window"),
    ]
    for i, (caption, formula, fmt, sub) in enumerate(cards):
        row = 4 if i < 5 else 9
        col = 1 + (i % 5) * 3
        S.kpi_card(ws, row, col, caption, formula, fmt, sub)

    banner = 13
    ws.merge_cells(start_row=banner, start_column=1, end_row=banner, end_column=15)
    cell = ws.cell(row=banner, column=1)
    cell.value = (f'=IF(\'{QA}\'!$F${qa_verdict}="PASS",'
                  f'"DATA QUALITY: all reconciliation tests pass  ·  "'
                  f'&TEXT(COUNTIF(Stg_LoadStatus,"PASS"),"#,##0")&" of "'
                  f'&TEXT(ROWS(Stg_LoadStatus),"#,##0")&" source rows loaded",'
                  f'"DATA QUALITY: "&COUNTIF(\'{QA}\'!$F${qa_first}:$F${qa_verdict - 1},"FAIL")'
                  f'&" reconciliation test(s) FAILING — see 13_QA_Controls")')
    cell.font = Font(name=S.FONT, size=10, bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor=S.NAVY_MID)
    cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[banner].height = 22
    ws.conditional_formatting.add(f"A{banner}", FormulaRule(
        formula=[f'\'{QA}\'!$F${qa_verdict}<>"PASS"'],
        fill=PatternFill("solid", fgColor="C00000"),
        font=Font(name=S.FONT, size=10, bold=True, color="FFFFFF")))

    # --- charts ------------------------------------------------------------
    line = LineChart()
    line.title = "Net revenue by month, with 3-month moving average"
    line.style = 2
    line.y_axis.title = "Net revenue"
    line.y_axis.numFmt = '"$"#,##0'
    line.height, line.width = 8.5, 16.5
    line.add_data(Reference(trend_ws, min_col=6, min_row=T_HDR, max_row=T_END), titles_from_data=True)
    line.add_data(Reference(trend_ws, min_col=12, min_row=T_HDR, max_row=T_END), titles_from_data=True)
    line.set_categories(Reference(trend_ws, min_col=1, min_row=T0, max_row=T_END))
    line.series[0].smooth = False
    line.series[1].smooth = True
    ws.add_chart(line, "A15")

    bar = BarChart()
    bar.type = "bar"
    bar.title = f"Top {TOP_N} products by net revenue"
    bar.style = 10
    bar.height, bar.width = 8.5, 16.5
    bar.add_data(Reference(prod_ws, min_col=4, min_row=P_TOP_HDR, max_row=P_TOP0 + TOP_N - 1),
                 titles_from_data=True)
    bar.set_categories(Reference(prod_ws, min_col=3, min_row=P_TOP0, max_row=P_TOP0 + TOP_N - 1))
    bar.legend = None
    bar.x_axis.numFmt = '"$"#,##0'
    ws.add_chart(bar, "I15")

    col_chart = BarChart()
    col_chart.type = "col"
    col_chart.title = "Net revenue by category"
    col_chart.style = 12
    col_chart.height, col_chart.width = 8.5, 16.5
    col_chart.add_data(Reference(prod_ws, min_col=4, min_row=P_CAT_HDR,
                                 max_row=P_CAT0 + len(CATEGORIES) - 1), titles_from_data=True)
    col_chart.set_categories(Reference(prod_ws, min_col=1, min_row=P_CAT0,
                                       max_row=P_CAT0 + len(CATEGORIES) - 1))
    col_chart.legend = None
    col_chart.y_axis.numFmt = '"$"#,##0'
    ws.add_chart(col_chart, "A37")

    pie = PieChart()
    pie.title = "Channel mix by net revenue"
    pie.height, pie.width = 8.5, 16.5
    pie.add_data(Reference(trend_ws, min_col=2, min_row=CH_HDR, max_row=CH_END), titles_from_data=True)
    pie.set_categories(Reference(trend_ws, min_col=1, min_row=CH0, max_row=CH_END))
    pie.dataLabels = DataLabelList()
    pie.dataLabels.showPercent = True
    ws.add_chart(pie, "I37")

    S.note(ws, "A59", "Charts point at the analysis sheets, not at copies of their numbers. Change a parameter "
                      "on 00_README and every tile, every series and the banner move together — which is the "
                      "whole reason the model is built in layers.")
    ws.merge_cells("A59:N60")
    return ws


# --------------------------------------------------------------------------
# 12_New_Records
# --------------------------------------------------------------------------
E_HDR, E_EXAMPLE, E_ROWS = 12, 13, 15
ENTRY_HEADERS = ["Order ID", "Order Date", "Customer Name", "SKU", "Quantity", "Unit Price",
                 "Discount %", "Channel", "Order Status", "Product Name", "Category",
                 "List Price", "Price Used", "Price Var %", "Gross Revenue", "Net Revenue",
                 "Est. Gross Profit", "Pre-flight Check"]


def build_entry(wb, dc_last, dp_last, example_customer):
    ws = wb.create_sheet(ENTRY)
    S.sheet_chrome(ws, "7F6000", gridlines=False)
    S.widths(ws, {"A": 12, "B": 13, "C": 20, "D": 12, "E": 9, "F": 12, "G": 10, "H": 13,
                  "I": 13, "J": 20, "K": 13, "L": 11, "M": 11, "N": 10, "O": 13, "P": 13,
                  "Q": 14, "R": 30, "S": 3, "T": 14, "U": 14})
    e_last = E_EXAMPLE + E_ROWS

    S.title(ws, "A1", "12 — Data entry: insert new order lines safely", size=13)
    S.subtitle(ws, "A2", "Validation lists stop the two defects that cause most of the mess upstream: a SKU that "
                         "does not exist and a channel spelled a new way.")

    S.section(ws, "A4", "How to use this sheet")
    steps = [
        "1.  Fill only the blue columns A–I. Everything from J onward is computed and locked to the masters.",
        "2.  Columns C, D, H and I are dropdowns sourced from the dimension tables — a value that is not in the "
        "master cannot be typed.",
        "3.  Watch column R. It runs the same rule cascade as 03_Staging_Clean, so a row that would be rejected "
        "at load is rejected here, before it costs anyone a reconciliation.",
        "4.  When every row reads 'Ready to append', copy A:I into the bottom of 02_Raw_Import, then extend the "
        "staging and fact formulas down by the same number of rows.",
        "5.  Row 13 is a worked example. Delete it before handing the sheet to anyone.",
    ]
    for i, text in enumerate(steps):
        S.label(ws, f"A{5 + i}", text, size=9, ink=S.GREY_TEXT, wrap=True)
        ws.merge_cells(start_row=5 + i, start_column=1, end_row=5 + i, end_column=12)

    # pick lists that the validations point at
    S.sub_header_row(ws, E_HDR, ["Channel list", "Status list"], start_col=20)
    for i, ch in enumerate(CHANNELS):
        S.body(ws.cell(row=E_HDR + 1 + i, column=20, value=ch), size=9, ink=S.INK_INPUT, align="center")
    for i, st in enumerate(["Completed", "Cancelled", "Returned"]):
        S.body(ws.cell(row=E_HDR + 1 + i, column=21, value=st), size=9, ink=S.INK_INPUT, align="center")

    S.header_row(ws, E_HDR, ENTRY_HEADERS, height=34)
    example = ["SO-19001", date(2025, 6, 18), example_customer, "MON-2002", 2, 299.00,
               0.10, "Online", "Completed"]

    for r in range(E_EXAMPLE, e_last + 1):
        is_example = r == E_EXAMPLE
        fill = S.INPUT_FILL if not is_example else "FFF7E0"
        inputs = [(1, None, None), (2, S.DATE_FMT, None), (3, None, None), (4, None, None),
                  (5, S.INT, None), (6, S.MONEY2, None), (7, S.PCT0, None), (8, None, None), (9, None, None)]
        for idx, (col, fmt, _) in enumerate(inputs):
            cell = ws.cell(row=r, column=col)
            if is_example:
                cell.value = example[idx]
            S.body(cell, fmt, ink=S.INK_INPUT, fill=fill, align="center", bold=is_example)
        S.body(ws.cell(row=r, column=10,
                       value=f'=IF($D{r}="","",IFERROR(INDEX(Dim_ProductName,MATCH($D{r},Dim_SKU,0)),"unknown SKU"))'))
        S.body(ws.cell(row=r, column=11,
                       value=f'=IF($D{r}="","",IFERROR(INDEX(Dim_Category,MATCH($D{r},Dim_SKU,0)),"unknown SKU"))'),
               align="center")
        S.body(ws.cell(row=r, column=12,
                       value=f'=IF($D{r}="","",IFERROR(INDEX(Dim_ListPrice,MATCH($D{r},Dim_SKU,0)),0))'), S.MONEY2)
        S.body(ws.cell(row=r, column=13,
                       value=f'=IF($D{r}="","",IF(N($F{r})>0,$F{r},$L{r}))'), S.MONEY2, bold=True)
        S.body(ws.cell(row=r, column=14,
                       value=f'=IF(OR($D{r}="",$L{r}=""),"",IFERROR($M{r}/$L{r}-1,0))'), S.PCT1, align="center")
        S.body(ws.cell(row=r, column=15,
                       value=f'=IF($D{r}="","",N($E{r})*N($M{r}))'), S.MONEY2)
        S.body(ws.cell(row=r, column=16,
                       value=f'=IF($D{r}="","",$O{r}*(1-N($G{r})))'), S.MONEY2, bold=True)
        S.body(ws.cell(row=r, column=17,
                       value=f'=IF($D{r}="","",$P{r}-N($E{r})*IFERROR(INDEX(Dim_UnitCost,MATCH($D{r},Dim_SKU,0)),0))'),
               S.MONEY2)
        # Same cascade as staging, evaluated before the row ever reaches the raw layer.
        S.body(ws.cell(row=r, column=18, value=(
            f'=IF(COUNTA($A{r}:$I{r})=0,"",'
            f'IF($A{r}="","Order ID missing",'
            f'IF(NOT(ISNUMBER($B{r})),"Order date is not a real date",'
            f'IF(ISNA(MATCH($C{r},Cust_Name,0)),"Customer not in master",'
            f'IF(ISNA(MATCH($D{r},Dim_SKU,0)),"SKU not in master",'
            f'IF(NOT(ISNUMBER($E{r})),"Quantity is not numeric",'
            f'IF($E{r}<=0,"Quantity must be greater than zero",'
            f'IF($M{r}<=0,"No price available",'
            f'IF(N($G{r})>MaxDiscount,"Discount above policy ceiling",'
            f'IF(COUNTIFS($A${E_EXAMPLE}:$A${e_last},$A{r},$D${E_EXAMPLE}:$D${e_last},$D{r})>1,'
            f'"Duplicate line in this form",'
            f'IF(COUNTIFS(Fact_OrderID,$A{r},Fact_SKU,$D{r})>0,"Order line already loaded",'
            f'"Ready to append")))))))))))')), size=8)

    S.label(ws, f"S{E_EXAMPLE}", "<", bold=True, size=9)
    ws[f"S{E_EXAMPLE}"].font = Font(name=S.FONT, size=9, bold=True, color=S.AMBER_TEXT)

    validations = [
        ("list", "Cust_Name", None, "C", "Pick a customer that exists in 05_Dim_Customer."),
        ("list", "Dim_SKU", None, "D", "Pick a SKU that exists in 04_Dim_Product."),
        ("list", "Channel_List", None, "H", "Four canonical channels. Anything else is unmappable."),
        ("list", "Status_List", None, "I", "Completed, Cancelled or Returned."),
        ("whole", "1", "100000", "E", "Quantity must be a positive whole number."),
        ("decimal", "0", "MaxDiscount", "G", "Discount cannot exceed the policy ceiling on 00_README."),
        ("date", "DATE(2024,1,1)", "DATE(2030,12,31)", "B", "Order date must fall inside the reporting era."),
    ]
    for dv_type, f1, f2, col, prompt in validations:
        dv = DataValidation(type=dv_type, formula1=f1, formula2=f2, allow_blank=True,
                            showErrorMessage=True, showInputMessage=True,
                            operator="between" if f2 else None)
        dv.promptTitle, dv.prompt = "Input rule", prompt
        dv.errorTitle, dv.error = "Rejected", prompt
        ws.add_data_validation(dv)
        dv.add(f"{col}{E_EXAMPLE}:{col}{e_last}")

    ws.conditional_formatting.add(f"R{E_EXAMPLE}:R{e_last}", CellIsRule(
        operator="equal", formula=['"Ready to append"'],
        fill=PatternFill("solid", fgColor=S.GREEN_FILL),
        font=Font(name=S.FONT, size=8, bold=True, color=S.GREEN_TEXT)))
    ws.conditional_formatting.add(f"R{E_EXAMPLE}:R{e_last}", FormulaRule(
        formula=[f'AND($R{E_EXAMPLE}<>"",$R{E_EXAMPLE}<>"Ready to append")'],
        fill=PatternFill("solid", fgColor=S.RED_FILL),
        font=Font(name=S.FONT, size=8, bold=True, color=S.RED_TEXT)))
    ws.conditional_formatting.add(f"N{E_EXAMPLE}:N{e_last}", CellIsRule(
        operator="lessThan", formula=["-0.1"],
        font=Font(name=S.FONT, size=9, color=S.RED_TEXT)))

    S.note(ws, f"A{e_last + 2}",
           "The last two rules are the ones a form usually forgets: a line duplicated inside the form itself, "
           "and a line that already exists in the loaded fact table. Both are cheap to check here and expensive "
           "to discover in a monthly report.")
    ws.merge_cells(start_row=e_last + 2, start_column=1, end_row=e_last + 3, end_column=12)
    ws.freeze_panes = f"B{E_EXAMPLE}"
    return ws


# --------------------------------------------------------------------------
# 14_Appendix_SQL_M
# --------------------------------------------------------------------------
SQL_BLOCKS = [
    ("The staging layer, as SQL", """-- 03_Staging_Clean expressed as a single CTE chain.
-- The Excel version is the same logic; only the syntax pays rent.
WITH typed AS (
    SELECT
        row_id,
        UPPER(TRIM(order_id))                                    AS order_id,
        TRY_CAST(TRIM(order_date) AS DATE)                       AS order_date,
        INITCAP(TRIM(customer_name))                             AS customer_name,
        UPPER(TRIM(sku))                                         AS sku,
        TRY_CAST(TRIM(quantity) AS INTEGER)                      AS quantity,
        TRY_CAST(REPLACE(REPLACE(TRIM(unit_price),'$',''),',','') AS DECIMAL(12,2)) AS unit_price,
        COALESCE(TRY_CAST(REPLACE(TRIM(discount),'%','') AS DECIMAL(5,2)),0)/100    AS discount_rate,
        UPPER(TRIM(channel))                                     AS channel_raw,
        UPPER(TRIM(order_status))                                AS status_raw
    FROM raw_sales
),
mapped AS (
    SELECT t.*,
           COALESCE(cm.channel_std,'Unclassified') AS channel,
           COALESCE(sm.status_std ,'Unclassified') AS order_status,
           c.customer_id,
           COALESCE(t.unit_price, p.list_price)    AS unit_price_final,
           CASE WHEN t.unit_price IS NULL THEN 'Imputed - price list'
                ELSE 'As reported' END             AS price_source,
           ROW_NUMBER() OVER (PARTITION BY t.order_id, t.sku ORDER BY t.row_id) AS dup_seq
    FROM typed t
    LEFT JOIN channel_map  cm ON cm.channel_src = t.channel_raw
    LEFT JOIN status_map   sm ON sm.status_src  = t.status_raw
    LEFT JOIN dim_customer c  ON c.customer_name = t.customer_name
    LEFT JOIN dim_product  p  ON p.sku           = t.sku
)
SELECT *,
       CASE WHEN order_date IS NULL              THEN 'Unparseable order date'
            WHEN sku NOT IN (SELECT sku FROM dim_product) THEN 'Unknown SKU'
            WHEN customer_id IS NULL             THEN 'Unknown customer'
            WHEN quantity <= 0                   THEN 'Quantity zero or negative'
            WHEN unit_price_final <= 0           THEN 'No price available'
            WHEN dup_seq > 1                     THEN 'Duplicate order line'
            WHEN discount_rate > 0.40            THEN 'Discount above policy ceiling'
            WHEN order_status = 'Cancelled'      THEN 'Cancelled order (business rule)'
       END AS reject_reason
FROM mapped;"""),
    ("The measures, as SQL", """-- 08_Trend_Analysis. SUMIFS is a GROUP BY with the filter written per column.
SELECT DATE_TRUNC('month', order_date)                   AS month,
       COUNT(DISTINCT order_id)                          AS orders,
       SUM(quantity)                                     AS units,
       SUM(quantity * unit_price)                        AS gross_revenue,
       SUM(quantity * unit_price * discount_rate)        AS discount,
       SUM(quantity * unit_price * (1 - discount_rate))  AS net_revenue,
       SUM(quantity * unit_cost)                         AS cogs
FROM fact_sales
WHERE load_status = 'PASS'
GROUP BY 1 ORDER BY 1;

-- 09_Product_Analysis. The ABC classification, which Excel does with
-- RANK + a cumulative SUMIFS, is one window function here.
WITH ranked AS (
    SELECT sku, SUM(net_revenue) AS net_revenue,
           SUM(SUM(net_revenue)) OVER (ORDER BY SUM(net_revenue) DESC)
             / SUM(SUM(net_revenue)) OVER () AS cumulative_share
    FROM fact_sales WHERE load_status = 'PASS' GROUP BY sku
)
SELECT *, CASE WHEN cumulative_share <= 0.80 THEN 'A'
               WHEN cumulative_share <= 0.95 THEN 'B' ELSE 'C' END AS abc_class
FROM ranked ORDER BY net_revenue DESC;

-- 10_Customer_Analysis. NTILE is the quintile that PERCENTILE + nested IF builds.
SELECT customer_id,
       DATE '2025-07-01' - MAX(order_date)                        AS recency_days,
       COUNT(DISTINCT order_id)                                   AS frequency,
       SUM(net_revenue)                                           AS monetary,
       6 - NTILE(5) OVER (ORDER BY MAX(order_date))               AS r_score,
       NTILE(5) OVER (ORDER BY COUNT(DISTINCT order_id))          AS f_score,
       NTILE(5) OVER (ORDER BY SUM(net_revenue))                  AS m_score
FROM fact_sales WHERE load_status = 'PASS' GROUP BY customer_id;"""),
    ("The same pipeline, as Power Query M", """// If this workbook grew past ~100k rows, the staging sheet would move here
// unchanged in meaning: same crosswalk, same imputation, same reject reason.
let
    Source     = Csv.Document(File.Contents("data\\raw_sales.csv"),
                              [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted   = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),

    Trimmed    = Table.TransformColumns(Promoted, {
                    {"order_id",      each Text.Upper(Text.Trim(_)),   type text},
                    {"customer_name", each Text.Proper(Text.Trim(_)),  type text},
                    {"sku",           each Text.Upper(Text.Trim(_)),   type text}
                 }),

    Typed      = Table.TransformColumns(Trimmed, {
                    {"order_date", each try Date.FromText(Text.Trim(_)) otherwise null, type nullable date},
                    {"quantity",   each try Number.FromText(Text.Trim(_)) otherwise 0,  Int64.Type},
                    {"unit_price", each try Number.FromText(Text.Remove(Text.Trim(_), {"$", ","}))
                                        otherwise null, type nullable number},
                    {"discount",   each try Number.FromText(Text.Remove(Text.Trim(_), {"%"}))/100
                                        otherwise 0, type number}
                 }),

    Channels   = Table.NestedJoin(Typed, {"channel"}, ChannelMap, {"channel_src"}, "cm", JoinKind.LeftOuter),
    Standard   = Table.AddColumn(Channels, "channel_std",
                    each try [cm]{0}[channel_std] otherwise "Unclassified", type text),

    Prices     = Table.NestedJoin(Standard, {"sku"}, DimProduct, {"sku"}, "p", JoinKind.LeftOuter),
    Imputed    = Table.AddColumn(Prices, "unit_price_final",
                    each if [unit_price] <> null then [unit_price]
                         else try [p]{0}[list_price] otherwise 0, type number),

    Deduped    = Table.Distinct(Imputed, {"order_id", "sku"}),

    Rejected   = Table.AddColumn(Deduped, "reject_reason", each
                    if [order_date] = null            then "Unparseable order date"
                    else if [p] = null                then "Unknown SKU"
                    else if [quantity] <= 0           then "Quantity zero or negative"
                    else if [unit_price_final] <= 0   then "No price available"
                    else if [discount] > 0.40         then "Discount above policy ceiling"
                    else null, type nullable text)
in
    Rejected"""),
    ("When to leave Excel", """Excel is the right tool here and the wrong tool eventually. The honest boundary:

  Stay in Excel while ...                      Move to Power Query / SQL when ...
  ------------------------------------------   ------------------------------------------
  the grain is under ~100k rows                the extract no longer opens in seconds
  the reader needs to see the arithmetic       the reader only needs the result
  the rules change faster than a release       the rules are stable and shared
  one analyst owns the file                    several people load it on a schedule
  the audit story is "click the cell"          the audit story is a git history

Nothing in this workbook would have to be rethought to make that move: the layers,
the crosswalks, the reject cascade and the reconciliation tests all survive the
translation, which is the point of building it this way in the first place.

The one thing that does not survive is the formula-per-cell transparency — and that
is exactly what makes Excel worth defending for the first hundred thousand rows."""),
]


def build_appendix(wb):
    ws = wb.create_sheet(APPX)
    S.sheet_chrome(ws, "808080", gridlines=False)
    S.widths(ws, {"A": 3, "B": 110})

    S.title(ws, "B2", "14 — The same logic, in the languages it would move to")
    S.subtitle(ws, "B3", "A workbook is a prototype of a pipeline. If you cannot say what it would look like in "
                         "SQL, you have not finished thinking about it.")

    row = 5
    for heading, code in SQL_BLOCKS:
        S.section(ws, f"B{row}", heading)
        row += 1
        lines = code.split("\n")
        for line in lines:
            cell = ws.cell(row=row, column=2, value=line)
            cell.font = Font(name="Consolas", size=8.5,
                             color=S.GREY_TEXT if line.strip().startswith(("--", "//")) else "000000")
            cell.alignment = Alignment(vertical="center")
            ws.row_dimensions[row].height = 11.5
            row += 1
        row += 2
    return ws


# --------------------------------------------------------------------------
# names, assembly
# --------------------------------------------------------------------------
def add_names(wb, stg_last, fact_last, dp_last, dc_last, c_end, entry_ws):
    def rng(sheet, col, first, last):
        return f"'{sheet}'!${col}${first}:${col}${last}"

    names = {}
    for i, (name, _caption, _v, _f, _d) in enumerate(PARAMS):
        names[name] = f"'{README}'!$C${11 + i}"

    names.update({
        "Dim_SKU": rng(DPROD, "A", R0, dp_last),
        "Dim_ProductName": rng(DPROD, "B", R0, dp_last),
        "Dim_Category": rng(DPROD, "C", R0, dp_last),
        "Dim_SubCategory": rng(DPROD, "D", R0, dp_last),
        "Dim_UnitCost": rng(DPROD, "E", R0, dp_last),
        "Dim_ListPrice": rng(DPROD, "F", R0, dp_last),

        "Cust_ID": rng(DCUST, "A", R0, dc_last),
        "Cust_Name": rng(DCUST, "B", R0, dc_last),
        "Cust_Segment": rng(DCUST, "C", R0, dc_last),
        "Cust_Region": rng(DCUST, "D", R0, dc_last),

        "Stg_PriceSource": rng(STG, "J", R0, stg_last),
        "Stg_Duplicate": rng(STG, "N", R0, stg_last),
        "Stg_RejectReason": rng(STG, "Q", R0, stg_last),
        "Stg_LoadStatus": rng(STG, "R", R0, stg_last),

        "Fact_OrderID": rng(FACT, "B", R0, fact_last),
        "Fact_Date": rng(FACT, "C", R0, fact_last),
        "Fact_Month": rng(FACT, "D", R0, fact_last),
        "Fact_CustomerID": rng(FACT, "H", R0, fact_last),
        "Fact_Segment": rng(FACT, "J", R0, fact_last),
        "Fact_Region": rng(FACT, "K", R0, fact_last),
        "Fact_SKU": rng(FACT, "L", R0, fact_last),
        "Fact_Category": rng(FACT, "N", R0, fact_last),
        "Fact_Channel": rng(FACT, "P", R0, fact_last),
        "Fact_Qty": rng(FACT, "R", R0, fact_last),
        "Fact_Gross": rng(FACT, "U", R0, fact_last),
        "Fact_DiscountAmt": rng(FACT, "V", R0, fact_last),
        "Fact_NetRevenue": rng(FACT, "W", R0, fact_last),
        "Fact_COGS": rng(FACT, "Y", R0, fact_last),
        "Fact_GrossProfit": rng(FACT, "Z", R0, fact_last),
        "Fact_Status": rng(FACT, "AC", R0, fact_last),
        "Fact_OrderFlag": rng(FACT, "AD", R0, fact_last),

        "Cust_CohortMonth": rng(CUST, "L", C0, c_end),

        "Channel_List": f"'{ENTRY}'!$T${E_HDR + 1}:$T${E_HDR + len(CHANNELS)}",
        "Status_List": f"'{ENTRY}'!$U${E_HDR + 1}:$U${E_HDR + 3}",
    })
    for name, ref in names.items():
        wb.defined_names.add(DefinedName(name, attr_text=ref))
    return names


def main():
    products = read_csv("dim_product.csv")
    customers = read_csv("dim_customer.csv")
    lines = read_csv("raw_sales.csv")
    n_rows = len(lines)
    n_dupes = n_rows - len({(l["order_id"].strip().upper(), l["sku"].strip().upper()) for l in lines})

    wb = Workbook()
    wb.remove(wb.active)

    build_readme(wb, n_rows)
    build_dictionary(wb, n_rows)
    build_raw(wb, lines)
    stg_ws, stg_last = build_staging(wb, n_rows)
    _, dp_last = build_dim_product(wb, products)
    _, dc_last = build_dim_customer(wb, customers)
    build_calendar(wb, date(2024, 1, 1), date(2025, 6, 30))
    _, fact_last = build_fact(wb, n_rows)
    trend_ws = build_trend(wb, date(2024, 1, 1))
    prod_ws, p_end, p_tot = build_product(wb, len(products), dp_last)
    cust_ws, c_end, c_tot = build_customer(wb, len(customers))
    qa_ws, qa_first, qa_verdict = build_qa(wb, R0 + n_rows - 1, stg_last, fact_last, p_tot, c_tot, n_dupes)
    build_dashboard(wb, trend_ws, prod_ws, c_end, qa_first, qa_verdict, stg_last, p_tot)
    entry_ws = build_entry(wb, dc_last, dp_last, customers[0]["customer_name"])

    # tab order: pipeline order, with the two output sheets pulled forward
    order = [README, DICT, RAW, STG, DPROD, DCUST, DCAL, FACT, TREND, PROD, CUST, DASH, ENTRY, QA, APPX]
    build_appendix(wb)
    wb._sheets = [wb[name] for name in order]

    add_names(wb, stg_last, fact_last, dp_last, dc_last, c_end, entry_ws)
    wb.active = order.index(DASH)

    wb.properties.title = "Retail Analytics — Excel Data Engineering & Analysis"
    wb.properties.creator = "Enmanuel Azuaje"
    wb.properties.description = ("Raw POS export to governed star schema to dashboard, with a reconciliation "
                                 "test sheet. Built with openpyxl; no function newer than Excel 2007.")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)

    print(f"written  : {OUT}")
    print(f"sheets   : {len(order)}")
    print(f"raw rows : {n_rows}  (duplicate order+SKU pairs: {n_dupes})")
    print(f"defined  : {len(wb.defined_names)} named ranges")


if __name__ == "__main__":
    main()

