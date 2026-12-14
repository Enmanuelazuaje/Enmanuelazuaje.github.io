"""
Step-by-step data cleaning pipeline, with pandas + numpy.

Every step is a standalone function that takes a DataFrame and returns
another one. That way you can run, inspect and test them one at a time in the
notebook, instead of owning one giant block nobody can audit.

Quick use:
    from cleaning import load_raw, clean
    raw = load_raw()
    tidy, log = clean(raw)

Run as a script:  py cleaning.py
"""

import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = Path(__file__).parent
RAW_CSV = BASE / "data" / "messy_sales.csv"
CLEAN_CSV = BASE / "data" / "clean_sales.csv"

# Text that actually means "no data"
SENTINELS = ["N/A", "n/a", "NA", "-", "--", "no data", "NO DATA", "null",
             "NULL", "None", "?", "", " "]


# ---------------------------------------------------------------------------
# 0. Load
# ---------------------------------------------------------------------------
def load_raw(path=RAW_CSV):
    """Read the CSV interpreting NOTHING: everything as text.

    Key point: dtype=str stops pandas from guessing types and hiding the mess
    from us (for instance turning "1,250.50" into NaN silently). We would
    rather see the whole disaster and decide ourselves.
    """
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Column names
# ---------------------------------------------------------------------------
def _strip_accents(text):
    return "".join(c for c in unicodedata.normalize("NFKD", str(text))
                   if not unicodedata.combining(c))


def normalize_columns(df):
    """'Purchase  Date' -> 'purchase_date'. snake_case, no accents, no double spaces."""
    df = df.copy()
    df.columns = [
        re.sub(r"_+", "_", re.sub(r"[^\w]+", "_", _strip_accents(c).strip().lower())).strip("_")
        for c in df.columns
    ]
    return df


# ---------------------------------------------------------------------------
# 2. Sentinels -> real NaN
# ---------------------------------------------------------------------------
def sentinels_to_null(df):
    """Turn "N/A", "-", "no data", "" into a real NaN.

    While they are still text, pandas counts them as valid data and every
    downstream calculation (means, counts, percentages) comes out wrong.
    """
    df = df.copy()
    text_cols = df.select_dtypes(include=["object", "string"]).columns
    for c in text_cols:
        df[c] = df[c].astype("string").str.strip()
        df[c] = df[c].replace(SENTINELS, pd.NA)
    return df


# ---------------------------------------------------------------------------
# 3. Text -> number (the step most people get wrong)
# ---------------------------------------------------------------------------
def to_numeric(series):
    """Convert money-ish text to float, detecting each value's convention.

    Handles the four formats living in the same column:
        "$ 1.250,50"   -> 1250.50   (European: dot=thousands, comma=decimal)
        "1,250.50"     -> 1250.50   (Anglo: comma=thousands, dot=decimal)
        "  890.00  "   ->  890.00
        "USD 420.10"   ->  420.10

    The rule: if both separators appear, the LAST one is the decimal.
    If only one appears, a thousands pattern (groups of 3) decides.
    """
    s = series.astype("string").str.strip()
    s = s.str.replace(r"[^\d,.\-]", "", regex=True)   # drop $, USD, spaces

    has_comma = s.str.contains(",", na=False)
    has_dot = s.str.contains(r"\.", na=False)
    # "Thousands" patterns: 1.234.567 / 1,234,567
    thousands_dot = s.str.match(r"^-?\d{1,3}(\.\d{3})+$", na=False)
    thousands_comma = s.str.match(r"^-?\d{1,3}(,\d{3})+$", na=False)

    both = has_comma & has_dot
    comma_last = both & (s.str.rfind(",") > s.str.rfind("."))

    cleaned = np.select(
        [
            comma_last,                        # 1.250,50 -> drop '.', comma->'.'
            both & ~comma_last,                # 1,250.50 -> drop ','
            thousands_comma,                   # 1,250    -> drop ','
            thousands_dot,                     # 1.250    -> drop '.'
            has_comma,                         # 250,50   -> comma is the decimal
        ],
        [
            s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False),
            s.str.replace(",", "", regex=False),
            s.str.replace(",", "", regex=False),
            s.str.replace(".", "", regex=False),
            s.str.replace(",", ".", regex=False),
        ],
        default=s,
    )
    return pd.to_numeric(pd.Series(cleaned, index=series.index), errors="coerce")


def convert_types(df):
    """Dates and numbers to their real type. Anything unparseable -> NaT/NaN."""
    df = df.copy()

    # Dates in 3 mixed formats: 05/03/2025, 2025-03-05, 05-Mar-2025
    df["purchase_date"] = pd.to_datetime(
        df["purchase_date"], format="mixed", dayfirst=True, errors="coerce"
    )

    for col in ["unit_price", "cost_unit", "quantity", "rating"]:
        df[col] = to_numeric(df[col])

    df["quantity"] = df["quantity"].astype("Float64").astype("Int64")
    df["rating"] = df["rating"].astype("Float64").astype("Int64")
    return df


# ---------------------------------------------------------------------------
# 4. Categorical text: one idea = one value
# ---------------------------------------------------------------------------
def normalize_text(df):
    """'ELECTRONICS ', ' electronics', 'Electronics ' -> 'Electronics'."""
    df = df.copy()

    for col in ["category", "city", "channel"]:
        df[col] = (df[col].astype("string").str.strip()
                          .map(_strip_accents, na_action="ignore")
                          .str.title())

    # Emails: lowercase and trimmed (otherwise one customer counts as three)
    df["customer_email"] = df["customer_email"].astype("string").str.strip().str.lower()
    return df


# ---------------------------------------------------------------------------
# 5. Duplicates
# ---------------------------------------------------------------------------
def drop_duplicates(df):
    """Removed AFTER text normalization.

    Before normalizing, 'Santiago' and 'Santiago ' look like different rows and
    the duplicate survives. Step order matters.
    """
    df = df.copy()
    df = df.drop_duplicates()                                 # exact duplicates
    df = df.drop_duplicates(subset="order_id", keep="first")  # same business key
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# 6. Missing values: one strategy per column, never one global rule
# ---------------------------------------------------------------------------
def handle_missing(df):
    """Each column is imputed according to what its emptiness means.

      - date / price: the core fact of the record -> drop the row.
      - cost: median WITHIN its category (a book doesn't cost like a TV).
      - city / channel: mode -> 'Unknown' if there is no mode either.
      - rating: left as NaN. Inventing a score falsifies satisfaction.
    """
    df = df.copy()

    df = df.dropna(subset=["purchase_date", "unit_price", "quantity"])

    df["cost_unit"] = df["cost_unit"].fillna(
        df.groupby("category")["cost_unit"].transform("median")
    )

    for col in ["city", "channel"]:
        mode = df[col].mode()
        df[col] = df[col].fillna(mode.iloc[0] if not mode.empty else "Unknown")

    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# 7. Outliers: business rules first, statistics second
# ---------------------------------------------------------------------------
def handle_outliers(df, k=3.0):
    """Two different filters, in this order:

    a) Business rules (non-negotiable): a sale cannot have quantity <= 0.
       That is not an outlier, it is a data-entry error -> drop it.

    b) IQR with numpy: values outside [Q1 - k*IQR, Q3 + k*IQR] are extreme.
       They are flagged in 'is_outlier' and winsorized rather than deleted:
       deleting genuinely large customers biases the analysis downwards.

    k=3.0 (not 1.5) because prices are lognormal: with 1.5 we would flag ~8%
    of legitimate electronics sales as anomalous.
    """
    df = df.copy()

    # a) business rules
    df = df[(df["quantity"] > 0) & (df["quantity"] <= 100)]
    df = df[df["unit_price"] > 0]

    # b) IQR per category, computed with numpy
    def _bounds(x):
        q1, q3 = np.nanpercentile(x.astype(float), [25, 75])
        iqr = q3 - q1
        return pd.Series({"low": q1 - k * iqr, "high": q3 + k * iqr})

    lim = df.groupby("category")["unit_price"].apply(_bounds).unstack()
    df = df.join(lim, on="category")

    df["is_outlier"] = (df["unit_price"] < df["low"]) | (df["unit_price"] > df["high"])
    df["unit_price"] = np.clip(df["unit_price"], df["low"], df["high"])

    return df.drop(columns=["low", "high"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 8. Derived variables (feature engineering)
# ---------------------------------------------------------------------------
def add_features(df):
    """Columns the analysis needs and the CSV did not carry."""
    df = df.copy()
    df["revenue"] = df["unit_price"] * df["quantity"]
    df["total_cost"] = df["cost_unit"] * df["quantity"]
    df["margin"] = df["revenue"] - df["total_cost"]
    df["margin_pct"] = np.where(df["revenue"] > 0, df["margin"] / df["revenue"] * 100, np.nan)

    df["year"] = df["purchase_date"].dt.year
    df["month"] = df["purchase_date"].dt.to_period("M").dt.to_timestamp()

    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
            "Saturday", "Sunday"]
    df["weekday"] = pd.Categorical(
        df["purchase_date"].dt.day_name(),
        categories=days, ordered=True,     # ordered -> charts come out Mon..Sun
    )
    df["is_weekend"] = df["purchase_date"].dt.dayofweek >= 5
    return df


# ---------------------------------------------------------------------------
# Orchestrator + report
# ---------------------------------------------------------------------------
STEPS = [
    ("1. Normalize column names", normalize_columns),
    ("2. Sentinels to real null", sentinels_to_null),
    ("3. Convert types (date / number)", convert_types),
    ("4. Normalize text and categories", normalize_text),
    ("5. Drop duplicates", drop_duplicates),
    ("6. Handle missing values", handle_missing),
    ("7. Handle outliers", handle_outliers),
    ("8. Add derived features", add_features),
]


def clean(df, verbose=False):
    """Run the 8 steps in order and return (clean_df, log)."""
    log = [{"step": "0. Raw data", "rows": len(df), "cols": df.shape[1],
            "nulls": int(df.isna().sum().sum()), "dropped": 0}]

    for name, fn in STEPS:
        before = len(df)
        df = fn(df)
        log.append({
            "step": name,
            "rows": len(df),
            "cols": df.shape[1],
            "nulls": int(df.isna().sum().sum()),
            "dropped": before - len(df),
        })
        if verbose:
            print(f"{name:<40} rows={len(df):>6,}  (-{before - len(df)})")

    return df, pd.DataFrame(log)


def quality_report(df):
    """Diagnostic table: dtype, nulls, % nulls and unique values per column."""
    return pd.DataFrame({
        "dtype": df.dtypes.astype(str),
        "nulls": df.isna().sum(),
        "null_pct": (df.isna().mean() * 100).round(1),
        "unique": df.nunique(dropna=True),
        "sample": [df[c].dropna().iloc[0] if df[c].notna().any() else "-" for c in df.columns],
    })


def main():
    raw = load_raw()
    print("=" * 68)
    print("BEFORE  ->  quality report on the raw data")
    print("=" * 68)
    print(quality_report(raw).to_string())

    tidy, log = clean(raw, verbose=True)

    print("\n" + "=" * 68)
    print("CLEANING LOG")
    print("=" * 68)
    print(log.to_string(index=False))

    print("\n" + "=" * 68)
    print("AFTER  ->  quality report on the clean data")
    print("=" * 68)
    print(quality_report(tidy).to_string())

    tidy.to_csv(CLEAN_CSV, index=False, encoding="utf-8")
    loss = (1 - len(tidy) / len(raw)) * 100
    print(f"\nOK -> {CLEAN_CSV}")
    print(f"   {len(raw):,} raw rows -> {len(tidy):,} clean ({loss:.1f}% dropped)")


if __name__ == "__main__":
    main()
