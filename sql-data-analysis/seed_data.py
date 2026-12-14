"""
Generates the raw CSV extracts under data/.

These stand in for a nightly dump out of an OLTP system: five files, no
constraints enforced, everything as text, and all the damage that implies.
The cleaning happens in SQL, not here — that is the whole point of the
project. This script only manufactures a realistic mess, deterministically.

What is wrong with the data, on purpose:
  - Mixed date formats in the same column (3 of them)
  - Money as text: "$ 1.234,56", "1,234.56", "  890 ", "USD 420.10"
  - Null sentinels in disguise: "N/A", "-", "unknown", ""
  - Categorical values with casing and whitespace drift
  - Duplicated rows (a re-delivered batch) and duplicated business keys
  - Orphan foreign keys: order lines pointing at orders that don't exist
  - Negative quantities and absurd prices from data entry
  - Order status spelled five different ways

Run:  py seed_data.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RNG = np.random.default_rng(20260810)
BASE = Path(__file__).parent
DATA = BASE / "data"

N_CUSTOMERS = 400
N_PRODUCTS = 40
N_ORDERS = 2600
START = pd.Timestamp("2024-01-01")
END = pd.Timestamp("2025-12-31")

CATEGORIES = ["Electronics", "Clothing", "Home", "Sports", "Books"]
CATEGORY_PRICE = {"Electronics": 420, "Clothing": 55, "Home": 90,
                  "Sports": 130, "Books": 22}
COUNTRIES = ["Dominican Republic", "United States", "Spain", "Mexico", "Colombia"]
CITIES = ["Santo Domingo", "Santiago", "Miami", "Madrid", "Mexico City", "Bogota"]
CHANNELS = ["Web", "Store", "App", "Marketplace"]


def messy_case(value):
    """The same value as it arrives from five different upstream systems."""
    return RNG.choice([value, value.lower(), value.upper(),
                       f" {value}", f"{value} "])


def messy_date(ts):
    """One date, three formats — whichever the source system felt like."""
    return RNG.choice([ts.strftime("%d/%m/%Y"),
                       ts.strftime("%Y-%m-%d"),
                       ts.strftime("%d-%b-%Y")])


def messy_money(value):
    """One number, four conventions."""
    i = RNG.integers(0, 4)
    if i == 0:  # European: dot=thousands, comma=decimal
        return f"$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if i == 1:
        return f"{value:,.2f}"
    if i == 2:
        return f"  {value:.2f}  "
    return f"USD {value:.2f}"


def random_dates(n, start=START, end=END):
    span = (end - start).days
    return start + pd.to_timedelta(RNG.integers(0, span, n), unit="D")


# ---------------------------------------------------------------------------
def build_customers():
    signup = random_dates(N_CUSTOMERS, START, END - pd.Timedelta(days=120))
    df = pd.DataFrame({
        "customer_id": [f"C{1000 + i}" for i in range(N_CUSTOMERS)],
        "full_name": [f"Customer {i:03d}" for i in range(N_CUSTOMERS)],
        "email": [f"  Customer{i:03d}@Mail.COM " for i in range(N_CUSTOMERS)],
        "signup_date": [messy_date(d) for d in signup],
        "country": [messy_case(c) for c in RNG.choice(COUNTRIES, N_CUSTOMERS)],
        "city": [messy_case(c) for c in RNG.choice(CITIES, N_CUSTOMERS)],
        # The classic boolean-as-free-text column
        "is_active": RNG.choice(["Y", "N", "yes", "no", "1", "0", "true", ""],
                                N_CUSTOMERS, p=[.3, .1, .15, .05, .15, .05, .15, .05]),
    })

    # Null sentinels
    for col, sentinel, frac in [("country", "N/A", 0.04), ("city", "-", 0.05)]:
        idx = RNG.choice(df.index, int(N_CUSTOMERS * frac), replace=False)
        df.loc[idx, col] = sentinel

    # A re-delivered batch: 25 rows arrive twice, byte for byte
    df = pd.concat([df, df.sample(25, random_state=1)], ignore_index=True)
    return df.sample(frac=1, random_state=2).reset_index(drop=True), signup


def build_products():
    categories = RNG.choice(CATEGORIES, N_PRODUCTS)
    cost = np.array([CATEGORY_PRICE[c] * RNG.uniform(0.35, 0.6) for c in categories])
    df = pd.DataFrame({
        "product_id": [f"P{200 + i}" for i in range(N_PRODUCTS)],
        "product_name": [f"{c} item {i:02d}" for i, c in enumerate(categories)],
        "category": [messy_case(c) for c in categories],
        "unit_cost": [messy_money(v) for v in cost],
        "launch_date": [messy_date(d) for d in random_dates(N_PRODUCTS, START - pd.Timedelta(days=400), START)],
    })
    return df, categories, cost


def build_price_log(product_ids, categories):
    """Source for the Type 2 dimension: every list-price change ever made.

    One row per (product, effective date). No end date and no 'current' flag —
    those get derived in SQL, which is exactly the point.

    Returns the messy CSV frame AND a clean lookup, because order lines have to
    be priced from the catalogue that was live on the order date. If the seed
    prices lines independently of this log, the discount-leakage metric comes
    out negative — the data would be claiming we sold above list price — and
    the first person to read the report would (correctly) not believe any of it.
    """
    rows = []
    for pid, cat in zip(product_ids, categories):
        price = CATEGORY_PRICE[cat] * RNG.uniform(0.85, 1.3)
        # Every product has an opening price, then 0-3 revisions
        rows.append({"product_id": pid, "valid_from": START - pd.Timedelta(days=200),
                     "list_price": round(price, 2)})
        for change_date in sorted(random_dates(RNG.integers(0, 4))):
            price *= RNG.uniform(0.9, 1.25)
            rows.append({"product_id": pid, "valid_from": change_date,
                         "list_price": round(price, 2)})

    clean = pd.DataFrame(rows).sort_values(["product_id", "valid_from"])
    lookup = {pid: g[["valid_from", "list_price"]].to_numpy()
              for pid, g in clean.groupby("product_id")}

    messy = clean.copy()
    messy["valid_from"] = [messy_date(d) for d in messy["valid_from"]]
    messy["list_price"] = [messy_money(v) for v in messy["list_price"]]
    return messy.sample(frac=1, random_state=5).reset_index(drop=True), lookup


def price_on(lookup, product_id, when):
    """The list price in effect for a product on a given date."""
    versions = lookup[product_id]
    active = versions[versions[:, 0] <= when]
    return float(active[-1, 1]) if len(active) else float(versions[0, 1])


def build_orders(customer_ids, signup_dates):
    """Orders skewed so that cohort retention is a real signal, not noise.

    Each customer gets a repeat propensity; orders land after their signup
    date, with an exponential gap. Without this, every cohort curve is flat
    and the retention analysis has nothing to show.
    """
    rows = []
    order_no = 0
    propensity = RNG.beta(1.6, 3.0, len(customer_ids))   # most churn, some stay

    for cid, signup, p in zip(customer_ids, signup_dates, propensity):
        n_orders = 1 + RNG.poisson(p * 9)
        ts = signup
        for i in range(n_orders):
            # The first order lands soon after signup (mean ~10 days); later
            # ones are spaced much wider. Without this split, month-0 retention
            # comes out lower than month-1 and the cohort curve is not a curve.
            gap = RNG.exponential(10 if i == 0 else 42) + 1
            ts = ts + pd.Timedelta(days=float(gap))
            if ts > END:
                break
            rows.append({
                "order_id": f"O{50000 + order_no}",
                "customer_id": cid,
                "order_date": ts,
                "order_ts": messy_date(ts),
                "channel": messy_case(str(RNG.choice(CHANNELS, p=[.45, .25, .2, .1]))),
                "status": RNG.choice(
                    ["completed", "COMPLETED", "Completed", "cancelled", "refunded"],
                    p=[.55, .15, .17, .08, .05]),
            })
            order_no += 1

    df = pd.DataFrame(rows).head(N_ORDERS)

    # Sentinel nulls in channel
    idx = RNG.choice(df.index, int(len(df) * 0.03), replace=False)
    df.loc[idx, "channel"] = "unknown"

    date_by_order = dict(zip(df["order_id"], df["order_date"]))

    # Duplicated business key: 30 order_ids appear twice with different rows
    dup = df.sample(30, random_state=7).copy()
    dup["channel"] = "Web"
    df = pd.concat([df, dup], ignore_index=True)
    df = df.drop(columns=["order_date"])          # helper column, not in the extract
    return df.sample(frac=1, random_state=9).reset_index(drop=True), date_by_order


def build_order_items(date_by_order, product_ids, price_lookup):
    """Lines are priced from the list price live on the order date.

    unit_price sits at or just below list (0.88-1.00x) and the discount comes
    on top, so leakage is always >= 0 and the metric means what it says.
    """
    rows = []
    for oid, order_date in date_by_order.items():
        for line_no in range(1, 1 + int(RNG.integers(1, 5))):
            pid = str(RNG.choice(product_ids))
            price = price_on(price_lookup, pid, order_date) * RNG.uniform(0.88, 1.00)
            rows.append({
                "order_id": oid,
                "line_no": line_no,
                "product_id": pid,
                "quantity": int(RNG.integers(1, 5)),
                "unit_price": messy_money(round(price, 2)),
                "discount_pct": RNG.choice(["0", "5", "10", "15", "", "-"],
                                           p=[.5, .2, .15, .05, .07, .03]),
            })

    df = pd.DataFrame(rows)

    # Data-entry errors
    idx = RNG.choice(df.index, 18, replace=False)
    df.loc[idx, "quantity"] = RNG.integers(-4, 0, 18)
    idx = RNG.choice(df.index, 9, replace=False)
    df.loc[idx, "unit_price"] = "999999.00"

    # Orphan foreign keys: 15 lines point at orders that never existed
    orphans = df.sample(15, random_state=11).copy()
    orphans["order_id"] = [f"O{99000 + i}" for i in range(15)]
    df = pd.concat([df, orphans], ignore_index=True)

    return df.sample(frac=1, random_state=13).reset_index(drop=True)


def main():
    DATA.mkdir(parents=True, exist_ok=True)

    customers, signup = build_customers()
    products, categories, _ = build_products()
    price_log, price_lookup = build_price_log(products["product_id"], categories)

    # Orders are built from the de-duplicated customer list
    unique_customers = customers.drop_duplicates("customer_id").reset_index(drop=True)
    signup_lookup = dict(zip([f"C{1000 + i}" for i in range(N_CUSTOMERS)], signup))
    orders, date_by_order = build_orders(
        unique_customers["customer_id"].tolist(),
        [signup_lookup[c] for c in unique_customers["customer_id"]],
    )
    items = build_order_items(date_by_order, products["product_id"].tolist(),
                              price_lookup)

    files = {
        "raw_customers.csv": customers,
        "raw_products.csv": products,
        "raw_product_price_log.csv": price_log,
        "raw_orders.csv": orders,
        "raw_order_items.csv": items,
    }
    for name, df in files.items():
        df.to_csv(DATA / name, index=False, encoding="utf-8")
        print(f"  {name:<28} {len(df):>6,} rows x {df.shape[1]} cols")

    print(f"\nOK -> {DATA}")


if __name__ == "__main__":
    main()
