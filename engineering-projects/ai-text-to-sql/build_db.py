"""Builds data/shop.db, a small deterministic e-commerce database for the demo and the tests."""

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB = Path(__file__).parent / "data" / "shop.db"

SCHEMA = """
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    city        TEXT NOT NULL,
    signup_date TEXT NOT NULL
);
CREATE TABLE products (
    product_id  INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    category    TEXT NOT NULL,
    unit_price  REAL NOT NULL
);
CREATE TABLE orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    order_date  TEXT NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('paid', 'shipped', 'refunded'))
);
CREATE TABLE order_items (
    order_id    INTEGER NOT NULL REFERENCES orders(order_id),
    product_id  INTEGER NOT NULL REFERENCES products(product_id),
    quantity    INTEGER NOT NULL,
    unit_price  REAL NOT NULL,
    PRIMARY KEY (order_id, product_id)
);
"""

CITIES = ["Barranquilla", "Bogotá", "Medellín", "Cali", "Cartagena"]
PRODUCTS = [
    ("Wireless Mouse", "Accessories", 25.0), ("Mechanical Keyboard", "Accessories", 89.0),
    ("27in Monitor", "Displays", 279.0), ("USB-C Hub", "Accessories", 39.0),
    ("Laptop Stand", "Accessories", 45.0), ("Noise-Cancelling Headphones", "Audio", 199.0),
    ("Webcam 1080p", "Video", 59.0), ("Portable SSD 1TB", "Storage", 109.0),
]


def build(path: Path = DB) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    rng = random.Random(42)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.executemany("INSERT INTO customers VALUES (?,?,?,?)", [
        (i, f"Customer {i:03d}", rng.choice(CITIES), (date(2025, 1, 1) + timedelta(days=rng.randint(0, 365))).isoformat())
        for i in range(1, 121)])
    conn.executemany("INSERT INTO products VALUES (?,?,?,?)", [(i, *p) for i, p in enumerate(PRODUCTS, 1)])
    for oid in range(1, 601):
        conn.execute("INSERT INTO orders VALUES (?,?,?,?)", (
            oid, rng.randint(1, 120), (date(2026, 1, 1) + timedelta(days=rng.randint(0, 119))).isoformat(),
            rng.choices(["paid", "shipped", "refunded"], [45, 48, 7])[0]))
        for pid in rng.sample(range(1, len(PRODUCTS) + 1), rng.randint(1, 3)):
            conn.execute("INSERT INTO order_items VALUES (?,?,?,?)",
                         (oid, pid, rng.randint(1, 4), PRODUCTS[pid - 1][2]))
    conn.commit()
    conn.close()
    return path


if __name__ == "__main__":
    print(f"Built {build()}")
