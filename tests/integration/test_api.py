"""API integration tests (docs/TESTING.md §4). Need TEST_DATABASE_URL."""
from __future__ import annotations

import psycopg2
import pytest


@pytest.fixture(scope="module")
def sql(loaded_db):
    conn = psycopg2.connect(loaded_db)

    def q(text, *args):
        with conn.cursor() as cur:
            cur.execute(text, args)
            return cur.fetchone()[0]

    yield q
    conn.close()


@pytest.fixture(scope="module")
def ids(api_client):
    route = api_client.get("/v1/routes?limit=1").json()["data"][0]["route_id"]
    bus = api_client.get("/v1/fleet/buses?limit=1").json()["data"][0]["bus_id"]
    depot = api_client.get("/v1/depots").json()["data"][0]["depot_id"]
    return {"route": route, "bus": bus, "depot": depot}


GET_ENDPOINTS = [
    "/v1/meta", "/v1/meta/filters", "/v1/meta/kpis", "/v1/overview/kpis", "/v1/overview/monthly",
    "/v1/operations/summary", "/v1/operations/daily-trends", "/v1/operations/hourly-profile", "/v1/operations/heatmap",
    "/v1/operations/status-breakdown", "/v1/operations/delay-distribution", "/v1/routes", "/v1/routes/performance",
    "/v1/routes/network", "/v1/routes/{route}/analytics", "/v1/routes/{route}/trends", "/v1/routes/{route}/hourly",
    "/v1/routes/{route}/delays", "/v1/fleet/availability", "/v1/fleet/buses", "/v1/fleet/composition", "/v1/fleet/maintenance",
    "/v1/fleet/maintenance/summary", "/v1/fleet/{bus}/health", "/v1/fleet/{bus}/timeseries", "/v1/fleet/{bus}/trips",
    "/v1/depots", "/v1/depots/{depot}", "/v1/customers/analytics", "/v1/customers/segments", "/v1/customers/rfm",
    "/v1/customers/monthly", "/v1/customers/payment-methods", "/v1/customers/top", "/v1/finance/summary",
    "/v1/finance/revenue-yoy", "/v1/finance/monthly", "/v1/finance/by-segment", "/v1/energy/analytics", "/v1/energy/hourly",
    "/v1/energy/daily", "/v1/energy/by-bus-type", "/v1/energy/stations", "/v1/energy/anomalies",
    "/v1/ml/demand-forecast?date=2025-07-01", "/v1/ml/demand-forecast/daily", "/v1/ml/demand-forecast/backtest",
    "/v1/ml/maintenance-risk?threshold=0", "/v1/ml/models", "/v1/ai-analyst/suggestions",
]


def test_health(api_client):
    r = api_client.get("/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "healthy" and body["database"] == "connected" and body["ml_models"] == "loaded"


@pytest.mark.parametrize("path", GET_ENDPOINTS)
def test_every_endpoint_returns_envelope(api_client, ids, path):
    r = api_client.get(path.format(**ids))
    assert r.status_code == 200, r.text
    body = r.json()
    assert "data" in body and "pagination" in body


def test_pagination(api_client, sql):
    total = sql("SELECT COUNT(DISTINCT date_id) FROM fact_trips")
    p1 = api_client.get("/v1/operations/daily-trends?limit=10&offset=0").json()
    p2 = api_client.get("/v1/operations/daily-trends?limit=10&offset=10").json()
    assert p1["pagination"] == {"limit": 10, "offset": 0, "total": total}
    assert len(p1["data"]) == 10 and p1["data"][0]["date"] < p2["data"][0]["date"]
    assert api_client.get("/v1/operations/daily-trends?limit=0").status_code == 422


def test_kpis_match_data_dictionary_sql(api_client, sql):
    """Evidence anchoring: API values equal the documented SQL definitions."""
    ops = api_client.get("/v1/operations/summary").json()["data"]
    assert ops["total_trips"] == sql("SELECT COUNT(*) FROM fact_trips")
    assert ops["completed_trips"] == sql("SELECT COUNT(*) FROM fact_trips WHERE status='completed'")
    assert ops["total_passengers"] == sql("SELECT SUM(passengers_count) FROM fact_trips")
    assert ops["delayed_trips"] == sql("SELECT COUNT(*) FROM fact_trips WHERE delay_minutes > 0")
    fin = api_client.get("/v1/finance/summary").json()["data"]
    assert fin["total_revenue"] == pytest.approx(float(sql("SELECT SUM(revenue) FROM fact_trips")), abs=0.01)
    assert fin["contribution"] == pytest.approx(float(sql("SELECT SUM(revenue - operating_cost) FROM fact_trips")), abs=0.01)
    epk = float(sql("SELECT AVG(energy_per_km) FROM fact_energy WHERE charging_status='discharging'"))
    assert api_client.get("/v1/energy/analytics").json()["data"]["avg_energy_per_km"] == pytest.approx(epk, abs=0.001)
    cust = api_client.get("/v1/customers/analytics").json()["data"]
    assert cust["total_customers"] == sql("SELECT COUNT(*) FROM dim_customer")
    # same KPI, same value across pages
    ov = api_client.get("/v1/overview/kpis").json()["data"]["kpis"]
    assert ov["total_revenue"]["value"] == fin["total_revenue"]


def test_filters_narrow_results(api_client, ids, sql):
    all_trips = api_client.get("/v1/operations/summary").json()["data"]["total_trips"]
    one = api_client.get(f"/v1/operations/summary?route_id={ids['route']}").json()["data"]["total_trips"]
    assert one == sql("SELECT COUNT(*) FROM fact_trips WHERE route_id = %s", ids["route"])
    assert 0 < one < all_trips
    jan = api_client.get("/v1/operations/summary?start_date=2025-01-01&end_date=2025-01-31").json()
    assert jan["data"]["total_trips"] == sql("SELECT COUNT(*) FROM fact_trips WHERE date_id BETWEEN 20250101 AND 20250131")
    assert jan["meta"]["period"] == "2025-01-01 to 2025-01-31"


def test_validation_errors_are_structured(api_client):
    r = api_client.get("/v1/operations/summary?route_id=not-a-uuid")
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "route_id"
    r = api_client.get("/v1/operations/summary?start_date=2025-03-01&end_date=2025-02-01")
    assert r.status_code == 422
    r = api_client.get("/v1/routes/00000000-0000-4000-8000-000000000000/analytics")
    assert r.status_code == 404 and r.json()["detail"][0]["type"] == "not_found"


def test_sort_parameter_is_whitelisted(api_client):
    r = api_client.get("/v1/routes/performance?sort=total_revenue;DROP TABLE dim_route")
    assert r.status_code == 200  # falls back to the default sort, never interpolated
    assert api_client.get("/v1/routes").status_code == 200
    assert api_client.get("/v1/fleet/buses?sort=bus_id;--").status_code == 422


def test_auth_enforced_when_token_configured(api_client, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("API_TOKEN_SECRET", "s3cret-token")
    get_settings.cache_clear()
    try:
        assert api_client.get("/v1/meta").status_code == 401
        assert api_client.get("/v1/meta", headers={"Authorization": "Bearer wrong"}).status_code == 401
        assert api_client.get("/v1/meta", headers={"Authorization": "Bearer s3cret-token"}).status_code == 200
        assert api_client.get("/v1/health").status_code == 200  # health stays public
    finally:
        monkeypatch.setenv("API_TOKEN_SECRET", "")
        get_settings.cache_clear()


def test_ai_analyst_answers_are_grounded(api_client, sql):
    r = api_client.post("/v1/ai-analyst/query", json={"question": "What was the total revenue last week?"})
    d = r.json()["data"]
    ev = d["evidence"][0]
    assert ev["source_table"] == "fact_trips" and ev["source_column"] == "revenue"
    start, end = ev["date_range"].split(" to ")
    expected = float(sql("SELECT SUM(revenue) FROM fact_trips WHERE date_id BETWEEN %s AND %s",
                         int(start.replace("-", "")), int(end.replace("-", ""))))
    assert ev["value"] == pytest.approx(expected, abs=0.01)
    assert d["query_executed"].startswith("SELECT") and d["confidence"] > 0.5
    assert d["interpretation"]["interpreter"] == "rules"


@pytest.mark.parametrize("question,intent", [
    ("Which route has the highest delay rate?", "rank"),
    ("Show me buses with battery health below 80%", "battery_below"),
    ("Which buses are most likely to need maintenance?", "maintenance_risk"),
    ("How has revenue trended by month?", "trend"),
    ("Show recent energy anomalies", "energy_anomalies"),
    ("How is route R-001 performing?", "entity_summary"),
    ("What's the weather in Paris?", "unsupported"),
])
def test_ai_analyst_intents(api_client, question, intent):
    d = api_client.post("/v1/ai-analyst/query", json={"question": question}).json()["data"]
    assert d["interpretation"]["intent"] == intent
    assert d["answer"]
    if intent != "unsupported":
        assert d["evidence"]


def test_ai_analyst_rejects_bad_input(api_client):
    assert api_client.post("/v1/ai-analyst/query", json={"question": ""}).status_code == 422
    assert api_client.post("/v1/ai-analyst/query", json={"question": "x" * 600}).status_code == 422


def test_metrics_endpoint(api_client):
    api_client.get("/v1/health")
    r = api_client.get("/metrics")
    assert r.status_code == 200 and "volterra_http_requests_total" in r.text
