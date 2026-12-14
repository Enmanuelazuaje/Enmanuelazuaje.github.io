"""
generate_data.py — deterministic source data for the Excel analytics workbook.

Produces the three "extracts" the workbook consumes:

    data/dim_product.csv      product master (clean)
    data/dim_customer.csv     customer master (clean)
    data/raw_sales.csv        transactional export (deliberately dirty)

The dirt is not decoration. Every defect injected here is caught by a named
rule in 03_Staging_Clean and counted in 13_QA_Controls, so the workbook can be
audited end to end: N defects injected == N defects reported.

Seeded with SEED, so the workbook is byte-reproducible.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 20260812
DATA = Path(__file__).resolve().parent / "data"

START = date(2024, 1, 1)
END = date(2025, 6, 30)
N_LINES = 900
GROWTH = 0.55          # end-of-window volume uplift vs the start, applied linearly

# --------------------------------------------------------------------------
# Product master
# --------------------------------------------------------------------------
# sku, name, category, sub_category, unit_cost, list_price, launch, status
PRODUCTS = [
    ("LAP-1001", "UltraBook 14 Pro",    "Laptops",     "Ultraportable", 720.00, 1299.00, date(2023, 3, 14), "Active"),
    ("LAP-1002", "UltraBook 16 Max",    "Laptops",     "Ultraportable", 980.00, 1799.00, date(2023, 9,  5), "Active"),
    ("LAP-1003", "WorkMate 15",         "Laptops",     "Business",      540.00,  949.00, date(2022, 6, 21), "Active"),
    ("LAP-1004", "GameForce 17",        "Laptops",     "Gaming",       1150.00, 1999.00, date(2024, 1, 18), "Active"),
    ("LAP-1005", "EduBook 11",          "Laptops",     "Entry",         260.00,  499.00, date(2022, 2,  9), "Discontinued"),
    ("MON-2001", "ClearView 24 FHD",    "Monitors",    "Office",         95.00,  179.00, date(2022, 4, 12), "Active"),
    ("MON-2002", "ClearView 27 QHD",    "Monitors",    "Office",        165.00,  299.00, date(2023, 1, 30), "Active"),
    ("MON-2003", "ClearView 32 4K",     "Monitors",    "Creator",       290.00,  529.00, date(2023, 11, 7), "Active"),
    ("MON-2004", "UltraWide 34",        "Monitors",    "Creator",       380.00,  699.00, date(2024, 4, 22), "Active"),
    ("AUD-3001", "SoundPod Wireless",   "Audio",       "Headsets",       38.00,   89.00, date(2022, 8, 15), "Active"),
    ("AUD-3002", "SoundPod Pro ANC",    "Audio",       "Headsets",       92.00,  199.00, date(2023, 5, 26), "Active"),
    ("AUD-3003", "DeskMic Studio",      "Audio",       "Recording",      61.00,  129.00, date(2023, 7, 11), "Active"),
    ("AUD-3004", "BoomBar 2.1",         "Audio",       "Speakers",       74.00,  149.00, date(2022, 10, 3), "Active"),
    ("ACC-4001", "MechType K87",        "Accessories", "Input",          42.00,   99.00, date(2023, 2, 17), "Active"),
    ("ACC-4002", "GlideMouse Ergo",     "Accessories", "Input",          21.00,   49.00, date(2022, 5,  9), "Active"),
    ("ACC-4003", "DockHub 11-in-1",     "Accessories", "Connectivity",   55.00,  119.00, date(2023, 8, 28), "Active"),
    ("ACC-4004", "Laptop Stand Alu",    "Accessories", "Ergonomics",     18.00,   45.00, date(2022, 9, 19), "Active"),
    ("ACC-4005", "USB-C Cable 2m",      "Accessories", "Connectivity",    4.00,   15.00, date(2022, 1, 25), "Active"),
    ("ACC-4006", "Webcam 1080p",        "Accessories", "Video",          26.00,   69.00, date(2023, 4,  6), "Active"),
    ("NET-5001", "MeshRouter AX3000",   "Networking",  "Routers",        88.00,  179.00, date(2023, 6, 13), "Active"),
    ("NET-5002", "MeshNode Add-on",     "Networking",  "Routers",        47.00,   99.00, date(2023, 6, 13), "Active"),
    ("NET-5003", "Switch 8-Port GbE",   "Networking",  "Switching",      29.00,   69.00, date(2022, 11, 2), "Active"),
    ("NET-5004", "PowerLine Kit",       "Networking",  "Extenders",      34.00,   79.00, date(2022, 7, 30), "Active"),
    ("NET-5005", "WiFi6 USB Adapter",   "Networking",  "Adapters",       12.00,   35.00, date(2024, 2, 14), "Active"),
]

# Pulled from the published price list. It still sells from remaining stock at a
# negotiated price, so transactions carry a price -- but the master has nothing
# left to impute from. This is what makes the "No price available" rejection
# rule reachable instead of dead code.
WITHDRAWN = {"LAP-1005"}

FIRST_NAMES = [
    "Adrian", "Beatriz", "Carlos", "Daniela", "Eduardo", "Fabiola", "Gabriel", "Helena",
    "Ignacio", "Julia", "Kevin", "Lorena", "Marcos", "Natalia", "Oscar", "Patricia",
    "Quentin", "Rebeca", "Samuel", "Tatiana", "Ulises", "Valeria", "William", "Ximena",
    "Yolanda", "Zacarias", "Andrea", "Bruno", "Camila", "Diego",
]
LAST_NAMES = [
    "Alvarez", "Bermudez", "Castillo", "Delgado", "Escobar", "Fuentes", "Guerrero", "Herrera",
    "Ibarra", "Jimenez", "Kaufman", "Lozano", "Medina", "Navarro", "Ortega", "Pineda",
    "Quintero", "Rivas", "Salazar", "Trujillo", "Urbina", "Vargas", "Waldron", "Ybarra",
    "Zambrano", "Acosta", "Benitez", "Cordero", "Duarte", "Esquivel",
]

SEGMENTS = [("Retail", 0.50), ("SMB", 0.33), ("Enterprise", 0.17)]
REGIONS = [("North", 0.28), ("South", 0.24), ("East", 0.27), ("West", 0.21)]
COUNTRY_BY_REGION = {
    "North": "United States", "South": "Mexico", "East": "Spain", "West": "Colombia",
}
CHANNELS = [("Online", 0.46), ("In-Store", 0.29), ("Partner", 0.15), ("Marketplace", 0.10)]
STATUSES = [("Completed", 0.92), ("Cancelled", 0.05), ("Returned", 0.03)]
REPS = ["A. Molina", "R. Perdomo", "S. Guerra", "L. Bastidas", "J. Contreras", "M. Rangel"]

# Seasonality multiplier by month number (Nov/Dec push, February trough).
SEASON = {1: 0.86, 2: 0.78, 3: 0.95, 4: 1.00, 5: 1.04, 6: 1.10,
          7: 0.97, 8: 0.92, 9: 1.06, 10: 1.12, 11: 1.34, 12: 1.41}


def weighted(rng: random.Random, pairs):
    r = rng.random()
    acc = 0.0
    for value, weight in pairs:
        acc += weight
        if r <= acc:
            return value
    return pairs[-1][0]


def build_customers(rng: random.Random):
    used, customers = set(), []
    while len(customers) < 60:
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        if name in used:
            continue
        used.add(name)
        region = weighted(rng, REGIONS)
        customers.append({
            "customer_id": f"CU-{1000 + len(customers) + 1}",
            "customer_name": name,
            "segment": weighted(rng, SEGMENTS),
            "region": region,
            "country": COUNTRY_BY_REGION[region],
            "signup_date": START - timedelta(days=rng.randint(30, 1100)),
        })
    return customers


def weighted_date(rng: random.Random) -> date:
    """Pick a date in [START, END] with monthly seasonality and a growth trend.

    Rejection sampling against the maximum of season x trend, so the resulting
    volume curve has both a repeating shape and a direction -- which is what
    makes the YoY and moving-average columns say something.
    """
    span = (END - START).days
    ceiling = max(SEASON.values()) * (1 + GROWTH)
    while True:
        candidate = START + timedelta(days=rng.randint(0, span))
        trend = 1 + GROWTH * ((candidate - START).days / span)
        if rng.random() <= SEASON[candidate.month] * trend / ceiling:
            return candidate


def build_lines(rng: random.Random, customers):
    """Emit exactly N_LINES clean order lines grouped into multi-line orders."""
    lines, order_no = [], 10001
    while len(lines) < N_LINES:
        customer = rng.choice(customers)
        order_date = weighted_date(rng)
        channel = weighted(rng, CHANNELS)
        status = weighted(rng, STATUSES)
        rep = rng.choice(REPS)
        n_items = min(weighted(rng, [(1, 0.55), (2, 0.28), (3, 0.17)]), N_LINES - len(lines))
        for sku in rng.sample([p[0] for p in PRODUCTS], n_items):
            product = next(p for p in PRODUCTS if p[0] == sku)
            qty = weighted(rng, [(1, 0.42), (2, 0.24), (3, 0.14), (4, 0.08),
                                 (5, 0.05), (6, 0.04), (8, 0.03)])
            # Street price wanders a little around the list price.
            price = round(product[5] * rng.uniform(0.97, 1.03), 2)
            discount = weighted(rng, [(0, 0.44), (5, 0.19), (10, 0.16),
                                      (15, 0.11), (20, 0.06), (25, 0.04)])
            lines.append({
                "row_id": len(lines) + 1,
                "order_id": f"SO-{order_no}",
                "order_date": order_date.isoformat(),
                "customer_name": customer["customer_name"],
                "sku": sku,
                "quantity": qty,
                "unit_price": f"{price:.2f}",
                "discount": f"{discount}%" if discount else "",
                "channel": channel,
                "order_status": status,
                "sales_rep": rep,
                "source_file": f"pos_export_{order_date.year}Q{(order_date.month - 1) // 3 + 1}.csv",
            })
        order_no += 1
    return lines


def inject_defects(rng: random.Random, lines, customers):
    """Dirty the extract the way a real POS export is dirty. Returns a tally."""
    tally = {}
    n = len(lines)

    def pick(count, exclude=()):
        pool = [i for i in range(n) if i not in exclude]
        return rng.sample(pool, count)

    reserved: set[int] = set()

    # --- hard defects: rows the pipeline must reject -----------------------
    bad_sku_rows = pick(6, reserved); reserved.update(bad_sku_rows)
    for i, fake in zip(bad_sku_rows, ["LAP-1009", "MON-2099", "ZZZ-0001",
                                      "ACC-4999", "NET-5009", "AUD-3099"]):
        lines[i]["sku"] = fake
    tally["Unknown SKU (not in product master)"] = len(bad_sku_rows)

    ghost_rows = pick(5, reserved); reserved.update(ghost_rows)
    for i, ghost in zip(ghost_rows, ["Nolan Fitzgerald", "Priya Raghunathan", "Ingrid Solberg",
                                     "Hyun-Woo Park", "Amara Okonkwo"]):
        lines[i]["customer_name"] = ghost
    tally["Unknown customer (not in customer master)"] = len(ghost_rows)

    bad_date_rows = pick(4, reserved); reserved.update(bad_date_rows)
    for i, junk in zip(bad_date_rows, ["N/A", "31/02/2024", "", "2024/13/02"]):
        lines[i]["order_date"] = junk
    tally["Unparseable order date"] = len(bad_date_rows)

    bad_qty_rows = pick(5, reserved); reserved.update(bad_qty_rows)
    for i, qty in zip(bad_qty_rows, [0, -2, 0, -1, 0]):
        lines[i]["quantity"] = qty
    tally["Quantity zero or negative"] = len(bad_qty_rows)

    over_disc_rows = pick(6, reserved); reserved.update(over_disc_rows)
    for i, disc in zip(over_disc_rows, ["55%", "65%", "48%", "70%", "45%", "52%"]):
        lines[i]["discount"] = disc
    tally["Discount above policy ceiling"] = len(over_disc_rows)

    # A withdrawn SKU with no reported price cannot be imputed either.
    withdrawn_rows = [i for i in range(n)
                      if lines[i]["sku"] in WITHDRAWN and i not in reserved][:4]
    reserved.update(withdrawn_rows)
    for i in withdrawn_rows:
        lines[i]["unit_price"] = ""
    tally["No price available (withdrawn SKU, blank price)"] = len(withdrawn_rows)

    # --- soft defects: rows that survive, but only after cleaning ----------
    blank_price_rows = [i for i in pick(22, reserved)
                        if lines[i]["sku"] not in WITHDRAWN]
    reserved.update(blank_price_rows)
    for i in blank_price_rows:
        lines[i]["unit_price"] = ""
    tally["Missing unit price (imputed from price list)"] = len(blank_price_rows)

    # --- cosmetic defects: formatting only --------------------------------
    for i in pick(76):
        lines[i]["order_id"] = lines[i]["order_id"].lower()
    for i in pick(58):
        lines[i]["order_date"] = lines[i]["order_date"] + " "
    for i in pick(47):
        lines[i]["sku"] = f" {lines[i]['sku'].lower()} "
    for i in pick(67):
        style = rng.choice(["upper", "lower", "pad"])
        name = lines[i]["customer_name"]
        lines[i]["customer_name"] = (
            name.upper() if style == "upper"
            else name.lower() if style == "lower"
            else f"  {name}   "
        )
    for i in pick(85):
        lines[i]["quantity"] = f"{lines[i]['quantity']} "          # numeric stored as text
    for i in pick(103):
        if lines[i]["unit_price"]:
            lines[i]["unit_price"] = f"${float(lines[i]['unit_price']):,.2f}"
    for i in pick(160):
        lines[i]["channel"] = rng.choice({
            "Online": ["online", "ONLINE", "Web", " online"],
            "In-Store": ["in store", "IN-STORE", "instore", "Retail"],
            "Partner": ["partner", "PARTNER", " Partner "],
            "Marketplace": ["marketplace", "MARKETPLACE", "market place"],
        }[lines[i]["channel"]])
    for i in pick(90):
        lines[i]["order_status"] = rng.choice([
            lines[i]["order_status"].lower(), lines[i]["order_status"].upper(),
            f" {lines[i]['order_status']} ",
        ])

    # --- exact duplicates, appended the way a re-run appends them ---------
    dup_sources = rng.sample(sorted(set(range(n)) - reserved), 12)
    for i in dup_sources:
        clone = dict(lines[i])
        clone["source_file"] = clone["source_file"].replace(".csv", "_rerun.csv")
        lines.append(clone)
    tally["Duplicate order line (same order + SKU)"] = len(dup_sources)

    # Renumber after the append so row_id stays the physical row order.
    for idx, line in enumerate(lines, start=1):
        line["row_id"] = idx
    return tally


def main():
    rng = random.Random(SEED)
    DATA.mkdir(exist_ok=True)

    customers = build_customers(rng)
    lines = build_lines(rng, customers)
    tally = inject_defects(rng, lines, customers)

    with open(DATA / "dim_product.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["sku", "product_name", "category", "sub_category",
                    "unit_cost", "list_price", "launch_date", "lifecycle_status"])
        for p in PRODUCTS:
            list_price = 0.0 if p[0] in WITHDRAWN else p[5]
            w.writerow([p[0], p[1], p[2], p[3], f"{p[4]:.2f}", f"{list_price:.2f}",
                        p[6].isoformat(), p[7]])

    with open(DATA / "dim_customer.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(customers[0].keys()))
        w.writeheader()
        for c in customers:
            row = dict(c)
            row["signup_date"] = c["signup_date"].isoformat()
            w.writerow(row)

    with open(DATA / "raw_sales.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(lines[0].keys()))
        w.writeheader()
        w.writerows(lines)

    print(f"products  : {len(PRODUCTS)}")
    print(f"customers : {len(customers)}")
    print(f"raw lines : {len(lines)}")
    print("defects injected:")
    for name, count in tally.items():
        print(f"  {count:>3}  {name}")


if __name__ == "__main__":
    main()
