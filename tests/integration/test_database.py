"""Schema + database integration tests (docs/TESTING.md §1, §5). Need TEST_DATABASE_URL."""
from __future__ import annotations

import re
from pathlib import Path

import psycopg2
import pytest

ROOT = Path(__file__).resolve().parents[2]
TABLES = ["dim_customer", "dim_bus", "dim_route", "dim_depot", "dim_date", "dim_time",
          "fact_bookings", "fact_trips", "fact_energy", "fact_maintenance"]


@pytest.fixture(scope="module")
def cur(loaded_db):
    conn = psycopg2.connect(loaded_db)
    conn.autocommit = True
    with conn.cursor() as c:
        yield c
    conn.close()


def test_all_tables_exist(cur):
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    names = {r[0] for r in cur.fetchall()}
    assert set(TABLES) <= names


def test_documented_columns_exist(cur):
    doc = (ROOT / "docs" / "DATABASE_SCHEMA.md").read_text(encoding="utf-8")
    for table in TABLES:
        section = re.split(r"\n#{2,3} ", doc.split(f"### {table}")[1])[0]
        documented = set(re.findall(r"^\| (\w+) \| [A-Z]", section, flags=re.M)) - {"Column"}
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name=%s", (table,))
        actual = {r[0] for r in cur.fetchall()}
        assert documented <= actual, f"{table} missing {documented - actual}"


def test_every_foreign_key_is_indexed(cur):
    cur.execute("""
        SELECT tc.table_name, kcu.column_name
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu ON kcu.constraint_name = tc.constraint_name
        WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'
    """)
    fks = cur.fetchall()
    assert len(fks) >= 20
    cur.execute("SELECT tablename, indexdef FROM pg_indexes WHERE schemaname='public'")
    idx = cur.fetchall()
    for table, col in fks:
        assert any(t == table and re.search(rf"\(\s*{col}\b", d) for t, d in idx), f"{table}.{col} not indexed"


def test_foreign_keys_are_enforced(cur):
    with pytest.raises(psycopg2.errors.ForeignKeyViolation):
        cur.execute("""INSERT INTO fact_maintenance (maintenance_id, bus_id, date_id, issue_type, severity,
                       description, cost, hours_downtime, resolution_status)
                       VALUES ('00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002',
                               20250101, 'tire', 'low', 'x', 1, 1, 'pending')""")


def test_materialized_views_refresh_and_match_facts(cur):
    cur.execute("SELECT refresh_materialized_views()")
    cur.execute("SELECT SUM(total_trips), ROUND(SUM(total_revenue), 2) FROM mv_daily_ops")
    mv = cur.fetchone()
    cur.execute("SELECT COUNT(*), ROUND(SUM(revenue), 2) FROM fact_trips")
    assert mv == cur.fetchone()
    cur.execute("SELECT SUM(total_trips) FROM mv_route_performance")
    assert cur.fetchone()[0] == mv[0]


def _queries():
    text = (ROOT / "scripts" / "analytics_queries.sql").read_text(encoding="utf-8")
    for block in text.split("\n-- name: ")[1:]:
        name, sql = block.split("\n", 1)
        yield name.strip(), sql.strip().rstrip(";")


@pytest.mark.parametrize("name,sql", list(_queries()))
def test_reference_analytics_queries_run(cur, name, sql):
    cur.execute(sql)
    rows = cur.fetchall()
    assert rows, f"{name} returned no rows"
