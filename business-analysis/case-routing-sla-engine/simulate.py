"""Run one simulated month of cases through the engine and print the SLA report.

Use it during design workshops: change a routing rule or an SLA target in
config/case_management.json, run it again, and show stakeholders the impact
before anything is configured in Dynamics 365.

    py simulate.py              # 400 cases, seed 7
    py simulate.py --cases 1000 --seed 1 --csv out.csv
"""
from __future__ import annotations

import argparse
import csv
import random
from datetime import datetime, timedelta

from case_engine import CaseEngine, RuleError, kpi_report

ACCOUNTS = [("ACME Corp", "Premier"), ("Globex", "Standard"), ("Initech", "Standard"),
            ("Umbrella", "Standard"), ("Stark Retail", "Standard"), ("Wayne Logistics", "Premier")]
TITLES = {
    "Billing": ["Invoice amount is wrong", "Duplicate charge on card", "Queja por cobro doble"],
    "Technical": ["Internet outage at main office", "Slow connection", "Router keeps restarting"],
    "General Inquiry": ["How do I change my plan?", "Update contact details", "Complaint about agent"],
}
CHANNELS = ["Email", "Phone", "Web", "Chat"]


def simulate(n: int, seed: int):
    rng = random.Random(seed)
    engine = CaseEngine.from_file()
    start = datetime(2026, 11, 2, 7, 0)
    cases, blocked = [], 0
    for i in range(n):
        at = start + timedelta(minutes=rng.randint(0, 60 * 24 * 28))
        account, tier = rng.choice(ACCOUNTS)
        category = rng.choices(list(TITLES), weights=[3, 4, 3])[0]
        payload = {"title": rng.choice(TITLES[category]), "account": account, "customer_tier": tier,
                   "category": category, "channel": rng.choice(CHANNELS),
                   "priority": rng.choices(["", "Low", "Normal", "High", "Critical"], weights=[4, 2, 3, 2, 1])[0]}
        try:
            case = engine.create_case(payload, at)
        except RuleError:
            blocked += 1
            continue
        t = engine.calendar.add_minutes(at, rng.expovariate(1 / 90))
        engine.respond(case, t)
        if rng.random() < 0.25:                                  # wait for the customer
            engine.set_status(case, "Waiting for Details", t)
            t = t + timedelta(hours=rng.uniform(2, 72))
            engine.set_status(case, "In Progress", t)
        if rng.random() < 0.9:
            t = engine.calendar.add_minutes(t, rng.expovariate(1 / 900))
            engine.set_status(case, rng.choice(["Problem Solved", "Information Provided"]), t)
        cases.append(case)
    return engine, cases, blocked, start + timedelta(days=30)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=int, default=400)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--csv", help="also write the report to this CSV file")
    args = ap.parse_args()

    engine, cases, blocked, now = simulate(args.cases, args.seed)
    report = kpi_report(engine, cases, now)
    print(f"{len(cases)} cases created, {blocked} blocked by entitlements\n")
    cols = list(report[0])
    print(" | ".join(cols))
    for row in report:
        print(" | ".join("-" if row[c] is None else str(row[c]) for c in cols))
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(report)


if __name__ == "__main__":
    main()
