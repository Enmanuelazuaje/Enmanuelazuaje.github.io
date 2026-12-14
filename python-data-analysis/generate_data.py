"""
Generates data/messy_sales.csv: a realistically dirty dataset.

This is not a toy CSV. It carries, on purpose, the eight problems you meet in
real business exports:

  1. Inconsistent column names (spaces, casing, trailing blanks)
  2. Three different date formats mixed in the same column
  3. Numbers stored as text ("$1.250,50", "1,250.50", "  890 ")
  4. Null sentinels in disguise ("N/A", "-", "no data", "")
  5. The same category written 5 different ways ("Electronics", "ELECTRONICS ")
  6. Exact and near-duplicate rows
  7. Outliers: negative quantities, absurd prices
  8. Emails with stray spaces and mixed casing

Run:  py generate_data.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RNG = np.random.default_rng(42)      # fixed seed -> reproducible output
N = 1200
BASE = Path(__file__).parent
OUTPUT = BASE / "data" / "messy_sales.csv"

CATEGORIES = {
    "Electronics": ["Electronics", "electronics", "ELECTRONICS ", " Electronics", "Electronics "],
    "Clothing":    ["Clothing", "clothing ", "CLOTHING", " Clothing"],
    "Home":        ["Home", "home", "HOME ", "Home "],
    "Sports":      ["Sports", "sports", " SPORTS", "Sports "],
    "Books":       ["Books", "books ", "BOOKS", " Books"],
}
BASE_PRICE = {"Electronics": 420, "Clothing": 55, "Home": 90, "Sports": 130, "Books": 22}
# Real Dominican cities: "Bavaro" carries an accent in the source system,
# which is exactly the kind of thing that breaks a naive groupby.
CITIES = ["Santo Domingo", "Santiago", "La Romana", "Bávaro", "Puerto Plata"]
CHANNELS = ["Web", "Store", "App"]


def _messy_date(ts, i):
    """The same date written in 3 different formats, like a real export."""
    if i % 3 == 0:
        return ts.strftime("%d/%m/%Y")      # 05/03/2025
    if i % 3 == 1:
        return ts.strftime("%Y-%m-%d")      # 2025-03-05
    return ts.strftime("%d-%b-%Y")          # 05-Mar-2025


def _messy_price(value, i):
    """The same number written with different thousands/decimal conventions."""
    if i % 4 == 0:
        return f"$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if i % 4 == 1:
        return f"{value:,.2f}"              # 1,250.50
    if i % 4 == 2:
        return f"  {value:.2f}  "           # padded with spaces
    return f"USD {value:.2f}"


def main():
    dates = pd.to_datetime("2024-01-01") + pd.to_timedelta(
        RNG.integers(0, 730, N), unit="D"
    )
    clean_categories = RNG.choice(list(CATEGORIES), N, p=[0.22, 0.28, 0.20, 0.18, 0.12])

    rows = []
    for i in range(N):
        cat = clean_categories[i]
        # Lognormal price around the category's base price
        price = float(np.round(BASE_PRICE[cat] * RNG.lognormal(0, 0.35), 2))
        quantity = int(RNG.integers(1, 6))
        cost = round(price * RNG.uniform(0.45, 0.75), 2)

        rows.append({
            "Order ID": f"P-{10000 + i}",
            "Purchase  Date": _messy_date(dates[i], i),
            "category ": RNG.choice(CATEGORIES[cat]),
            "City": RNG.choice(CITIES),
            "Channel": RNG.choice(CHANNELS, p=[0.5, 0.3, 0.2]),
            "Unit Price": _messy_price(price, i),
            "QUANTITY": quantity,
            "cost_unit": cost,
            "Customer Email": f"  Customer{RNG.integers(1, 300)}@Mail.COM ",
            "Rating": RNG.choice([1, 2, 3, 4, 5], p=[.05, .08, .17, .40, .30]),
        })

    df = pd.DataFrame(rows)

    # --- Targeted dirtying -------------------------------------------------
    # pandas 3 no longer upcasts silently: to write text into a numeric column
    # you must declare it 'object' explicitly.
    df = df.astype(object)

    # 1. Nulls disguised as text
    for col, sentinel, frac in [
        ("City", "N/A", 0.05), ("Channel", "-", 0.04),
        ("Rating", "no data", 0.09), ("cost_unit", "", 0.03),
    ]:
        idx = RNG.choice(df.index, int(N * frac), replace=False)
        df.loc[idx, col] = sentinel

    # 2. Real nulls
    idx = RNG.choice(df.index, int(N * 0.04), replace=False)
    df.loc[idx, "Unit Price"] = np.nan

    # 3. Outliers and data-entry errors
    idx = RNG.choice(df.index, 12, replace=False)
    df.loc[idx, "QUANTITY"] = RNG.integers(-5, 0, 12)          # negative quantities
    idx = RNG.choice(df.index, 8, replace=False)
    df.loc[idx, "Unit Price"] = "999999.00"                    # absurd price
    idx = RNG.choice(df.index, 6, replace=False)
    df.loc[idx, "QUANTITY"] = 5000                             # absurd quantity

    # 4. Duplicates (exact, and with trailing-space noise)
    dup = df.sample(45, random_state=7)
    near_dup = df.sample(20, random_state=11).copy()
    near_dup["City"] = near_dup["City"].astype(str) + " "
    df = pd.concat([df, dup, near_dup], ignore_index=True)
    df = df.sample(frac=1, random_state=3).reset_index(drop=True)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT, index=False, encoding="utf-8")

    print(f"OK  ->  {OUTPUT}")
    print(f"    {len(df):,} rows x {df.shape[1]} columns")
    print(f"    columns: {list(df.columns)}")


if __name__ == "__main__":
    main()
