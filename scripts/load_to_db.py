#!/usr/bin/env python
"""
Load VOLTERRA CSVs (from scripts/generate_data.py) into PostgreSQL.

Uses COPY for bulk speed (millions of rows in seconds), loads tables in
foreign-key order inside one transaction, refreshes the materialized views,
runs ANALYZE and finally verifies row counts against the CSVs.

Connection: --database-url, else $DATABASE_URL, else the individual flags.

    python scripts/load_to_db.py --reset                 # recreate schema + load ./data
    python scripts/load_to_db.py --data-dir data_test --database-url postgresql://...
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import psycopg2

SCRIPT_DIR = Path(__file__).resolve().parent
LOAD_ORDER = [
    "dim_depot", "dim_bus", "dim_route", "dim_customer", "dim_date", "dim_time",
    "fact_trips", "fact_energy", "fact_maintenance", "fact_bookings",
]


def connect(url: str):
    conn = psycopg2.connect(url)
    conn.autocommit = False
    return conn


def build_url(a: argparse.Namespace) -> str:
    if a.database_url:
        return a.database_url
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    return f"postgresql://{a.user}:{a.password}@{a.host}:{a.port}/{a.database}"


def run_schema(conn, schema_file: Path) -> None:
    with conn.cursor() as cur:
        cur.execute(schema_file.read_text(encoding="utf-8"))
    conn.commit()


def copy_table(cur, table: str, csv_path: Path) -> int:
    with open(csv_path, "r", encoding="utf-8", newline="") as fh:
        header = next(csv.reader(fh))
        cols = ", ".join(f'"{c}"' for c in header)  # names come from our own generator header
        fh.seek(0)
        cur.copy_expert(f"COPY {table} ({cols}) FROM STDIN WITH (FORMAT csv, HEADER true)", fh)
    return cur.rowcount


def load(url: str, data_dir: Path, reset: bool, schema_file: Path, verbose: bool = True) -> dict:
    missing = [t for t in LOAD_ORDER if not (data_dir / f"{t}.csv").exists()]
    if missing:
        raise SystemExit(f"Missing CSVs in {data_dir}: {', '.join(missing)}. Run scripts/generate_data.py first.")
    t0 = time.time()
    conn = connect(url)
    try:
        if reset:
            if verbose:
                print(f"Recreating schema from {schema_file} ...")
            run_schema(conn, schema_file)
        with conn.cursor() as cur:
            # clear ML outputs and facts/dims in reverse dependency order
            cur.execute(
                "TRUNCATE ml_energy_anomalies, ml_maintenance_risk, ml_model_registry, "
                + ", ".join(reversed(LOAD_ORDER))
                + " CASCADE"
            )
            counts = {}
            for table in LOAD_ORDER:
                t1 = time.time()
                n = copy_table(cur, table, data_dir / f"{table}.csv")
                counts[table] = n
                if verbose:
                    print(f"  {table:<18} {n:>12,} rows  ({time.time() - t1:.1f}s)")
        conn.commit()

        if verbose:
            print("Refreshing materialized views + ANALYZE ...")
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("SELECT refresh_materialized_views()")
            cur.execute("ANALYZE")
        result = verify(conn, data_dir, counts, verbose)
        result["elapsed_seconds"] = round(time.time() - t0, 1)
        if verbose:
            print(f"Load complete in {result['elapsed_seconds']}s")
        return result
    finally:
        conn.close()


def verify(conn, data_dir: Path, counts: dict, verbose: bool) -> dict:
    expected = {}
    summary_path = data_dir / "generation_summary.json"
    if summary_path.exists():
        expected = json.loads(summary_path.read_text(encoding="utf-8")).get("record_counts", {})
    problems = []
    with conn.cursor() as cur:
        for table in LOAD_ORDER:
            cur.execute(f"SELECT COUNT(*) FROM {table}")  # table names are constants above
            n = cur.fetchone()[0]
            if expected and expected.get(table) != n:
                problems.append(f"{table}: db={n} csv={expected.get(table)}")
        cur.execute("SELECT COUNT(*) FROM mv_daily_ops")
        mv_days = cur.fetchone()[0]
    if verbose:
        print(f"Verification: {'OK' if not problems else 'MISMATCH'} (mv_daily_ops days={mv_days})")
        for p in problems:
            print("  !", p)
    if problems:
        raise SystemExit("Row-count verification failed")
    return {"counts": counts, "mv_daily_ops_days": mv_days}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load VOLTERRA synthetic data into PostgreSQL")
    p.add_argument("--database-url", help="postgresql://user:pass@host:port/db (overrides other flags)")
    p.add_argument("--host", default=os.getenv("DATABASE_HOST", "localhost"))
    p.add_argument("--port", type=int, default=int(os.getenv("DATABASE_PORT", "5432")))
    p.add_argument("--database", default=os.getenv("DATABASE_NAME", "volterra"))
    p.add_argument("--user", default=os.getenv("DATABASE_USER", "postgres"))
    p.add_argument("--password", default=os.getenv("DATABASE_PASSWORD", "postgres"))
    p.add_argument("--data-dir", default="data")
    p.add_argument("--schema-file", default=str(SCRIPT_DIR / "schema.sql"))
    p.add_argument("--reset", action="store_true", help="drop and recreate the schema first (DELETES DATA)")
    a = p.parse_args(argv)
    load(build_url(a), Path(a.data_dir), a.reset, Path(a.schema_file))
    return 0


if __name__ == "__main__":
    sys.exit(main())
