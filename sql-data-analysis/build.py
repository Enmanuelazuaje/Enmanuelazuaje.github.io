"""
Builds the warehouse end to end, then refuses to ship it if the tests fail.

    py build.py

What it does, in order:
    1. Drops and recreates warehouse.duckdb  (idempotent: same input, same output)
    2. Runs every file in sql/ in filename order
    3. Runs the data quality tests
    4. Exports the analysis views to outputs/ as CSV
    5. Exits non-zero if any ERROR-severity test failed

Step 5 is the point. A build that produces a broken warehouse and returns
success is worse than a build that crashes, because the broken numbers reach a
dashboard before anyone notices.
"""

import os
import sys
import time
from pathlib import Path

import duckdb

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = Path(__file__).parent
DB_PATH = BASE / "warehouse.duckdb"
SQL_DIR = BASE / "sql"
OUTPUTS = BASE / "outputs"

# The analysis views worth having on disk for people who don't speak SQL
EXPORTS = [
    "analysis_monthly_revenue",
    "analysis_cohort_retention",
    "analysis_customer_rfm",
    "analysis_top_products_by_category",
    "analysis_revenue_pareto",
    "analysis_discount_leakage",
]


def run_sql_files(con):
    """Run each sql/*.sql in filename order. Numbering IS the dependency graph."""
    print("=" * 78)
    print("BUILD")
    print("=" * 78)

    for path in sorted(SQL_DIR.glob("*.sql")):
        started = time.perf_counter()
        try:
            con.execute(path.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"  {path.name:<24} FAILED")
            print(f"\n{type(exc).__name__}: {exc}")
            raise SystemExit(1)
        elapsed = (time.perf_counter() - started) * 1000
        print(f"  {path.name:<24} ok   {elapsed:>7.0f} ms")


def show_model_sizes(con):
    """Row counts per layer. The shape of the funnel is the story."""
    rows = con.execute("""
        SELECT table_name, estimated_size AS rows, comment
        FROM duckdb_tables()
        WHERE schema_name = 'main'
        ORDER BY CASE
                   WHEN table_name LIKE 'raw_%' THEN 1
                   WHEN table_name LIKE 'ref_%' THEN 2
                   WHEN table_name LIKE 'stg_%' THEN 3
                   WHEN table_name LIKE 'dim_%' THEN 4
                   ELSE 5
                 END, table_name
    """).fetchall()

    print("\n" + "=" * 78)
    print("MODELS")
    print("=" * 78)
    for name, n_rows, comment in rows:
        head = (comment or "").split(".")[0]
        print(f"  {name:<24} {n_rows:>8,}  {head}")


def run_tests(con):
    """Run the test view and print a report. Returns the number of ERROR failures."""
    results = con.execute("""
        SELECT test_name, severity, failing_rows, assertion
        FROM test_results
        ORDER BY CASE severity WHEN 'ERROR' THEN 0 ELSE 1 END,
                 failing_rows DESC, test_name
    """).fetchall()

    print("\n" + "=" * 78)
    print("DATA QUALITY")
    print("=" * 78)

    errors = 0
    for name, severity, failing, assertion in results:
        if failing == 0:
            status = "PASS"
        elif severity == "ERROR":
            status = "FAIL"
            errors += 1
        else:
            status = "WARN"
        rows = "" if failing == 0 else f"{failing:>6,} rows"
        print(f"  [{status}] {name:<28} {rows:>12}   {assertion}")

    passed = sum(1 for r in results if r[2] == 0)
    warned = sum(1 for r in results if r[2] > 0 and r[1] == 'WARN')
    print(f"\n  {passed} passed · {warned} warnings · {errors} failures")
    return errors


def export_views(con):
    OUTPUTS.mkdir(exist_ok=True)
    print("\n" + "=" * 78)
    print("EXPORTS")
    print("=" * 78)
    for view in EXPORTS:
        target = (OUTPUTS / f"{view}.csv").as_posix()
        con.execute(f"COPY (SELECT * FROM {view}) TO '{target}' (HEADER, DELIMITER ',')")
        n = con.execute(f"SELECT count(*) FROM {view}").fetchone()[0]
        print(f"  outputs/{view}.csv{'':<8} {n:>6,} rows")


def headline_numbers(con):
    """The three numbers you should be able to quote without looking."""
    revenue, orders, customers = con.execute("""
        SELECT sum(net_revenue), count(DISTINCT order_id), count(DISTINCT customer_sk)
        FROM rev_base
    """).fetchone()
    top_pct = con.execute("""
        SELECT max(cumulative_pct_of_revenue)
        FROM analysis_revenue_pareto WHERE pct_of_customers <= 20
    """).fetchone()[0]

    print("\n" + "=" * 78)
    print("HEADLINE")
    print("=" * 78)
    print(f"  net revenue        ${revenue:,.0f}")
    print(f"  orders             {orders:,}")
    print(f"  customers          {customers:,}")
    print(f"  top 20% of customers drive {top_pct:.0f}% of revenue")


def main():
    # Relative paths inside the SQL ('data/raw_*.csv') resolve against the
    # project root, so the same scripts run from the duckdb CLI unchanged.
    os.chdir(BASE)

    if DB_PATH.exists():
        DB_PATH.unlink()          # full rebuild: no state carried between runs

    con = duckdb.connect(str(DB_PATH))
    try:
        run_sql_files(con)
        show_model_sizes(con)
        errors = run_tests(con)
        export_views(con)
        headline_numbers(con)
    finally:
        con.close()

    print(f"\nwarehouse -> {DB_PATH.name}")
    if errors:
        print(f"\nBUILD FAILED — {errors} ERROR-severity test(s) failed.")
        raise SystemExit(1)
    print("\nBUILD OK")


if __name__ == "__main__":
    main()
