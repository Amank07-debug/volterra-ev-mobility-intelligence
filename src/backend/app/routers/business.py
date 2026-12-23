"""Depots, Customers, Finance and Energy endpoints."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from .. import kpis
from ..db import fetch_all, fetch_one
from ..deps import Filters, FiltersDep, PeriodDep, Page, envelope, not_found, paginated, paging

router = APIRouter()

# =============================================================== depots
DEPOT_SQL = """
SELECT dp.depot_id, dp.depot_code, dp.depot_name, dp.location_lat AS lat, dp.location_lng AS lng, dp.capacity,
       dp.current_bus_count, dp.has_charging, dp.charging_ports, dp.operational,
       ROUND(100.0 * dp.current_bus_count / NULLIF(dp.capacity, 0), 1) AS capacity_used_pct,
       tr.total_trips, tr.total_passengers, tr.total_revenue, tr.total_operating_cost, tr.contribution,
       tr.avg_occupancy, tr.on_time_rate_pct, tr.total_km,
       en.total_charging_sessions, en.energy_charged_kwh, en.avg_charging_duration_min
FROM dim_depot dp
LEFT JOIN (SELECT t.depot_id, {trip_kpis} FROM fact_trips t WHERE {trip_where} GROUP BY t.depot_id) tr ON tr.depot_id = dp.depot_id
LEFT JOIN (SELECT bus.depot_id, {energy_kpis}
           FROM fact_energy e JOIN dim_bus bus ON bus.bus_id = e.bus_id
           WHERE e.date_id BETWEEN :start_id AND :end_id GROUP BY bus.depot_id) en ON en.depot_id = dp.depot_id
"""


def _depot_sql(f: Filters) -> str:
    return DEPOT_SQL.format(
        trip_kpis=kpis.select("total_trips", "total_passengers", "total_revenue", "total_operating_cost", "contribution",
                              "avg_occupancy", "on_time_rate_pct", "total_km"),
        trip_where=f.where("t", depot=False),
        energy_kpis=kpis.select("total_charging_sessions", "energy_charged_kwh", "avg_charging_duration_min"),
    )


@router.get("/depots", tags=["Depots"], summary="All depots with operational and charging KPIs")
def depots(f: Filters = FiltersDep):
    rows = fetch_all(_depot_sql(f) + " ORDER BY dp.depot_code", **f.params)
    return envelope([kpis.round_row(r) for r in rows], None, period=f.describe())


@router.get("/depots/{depot_id}", tags=["Depots"], summary="One depot: KPIs, charging profile, buses")
def depot_detail(depot_id: UUID, f: Filters = PeriodDep):
    row = fetch_one(_depot_sql(f) + " WHERE dp.depot_id = CAST(:did AS uuid)", **f.params, did=str(depot_id))
    if not row:
        raise not_found("depot_id", depot_id)
    charging = fetch_all(
        """SELECT tm.hour, COUNT(*) AS sessions, ROUND(SUM(e.kwh_consumed), 1) AS kwh
           FROM fact_energy e JOIN dim_bus bus ON bus.bus_id = e.bus_id JOIN dim_time tm ON tm.time_id = e.time_id
           WHERE bus.depot_id = CAST(:did AS uuid) AND e.charging_status = 'charging' AND e.date_id BETWEEN :start_id AND :end_id
           GROUP BY tm.hour ORDER BY tm.hour""",
        **f.params, did=str(depot_id),
    )
    buses = fetch_all(
        "SELECT bus_id, bus_code, bus_type, status, battery_health FROM dim_bus WHERE depot_id = CAST(:did AS uuid) ORDER BY bus_code",
        did=str(depot_id),
    )
    routes = fetch_all(
        f"""SELECT r.route_id, r.route_code, r.route_name, {kpis.select('total_trips', 'total_revenue', 'avg_occupancy')}
            FROM fact_trips t JOIN dim_route r ON r.route_id = t.route_id
            WHERE t.depot_id = CAST(:did AS uuid) AND t.date_id BETWEEN :start_id AND :end_id
            GROUP BY r.route_id ORDER BY total_trips DESC""",
        **f.params, did=str(depot_id),
    )
    return envelope({**kpis.round_row(row), "charging_by_hour": charging, "buses": buses,
                     "routes": [kpis.round_row(r) for r in routes]}, None, period=f.describe())


# =============================================================== customers
@router.get("/customers/analytics", tags=["Customers"], summary="Customer intelligence metrics")
def customer_analytics(f: Filters = FiltersDep):
    c = fetch_one(
        """SELECT COUNT(*) AS total_customers,
                  COUNT(*) FILTER (WHERE customer_segment = 'new') AS new_customers,
                  COUNT(*) FILTER (WHERE repeat_customer) AS repeat_customers,
                  100.0 * COUNT(*) FILTER (WHERE repeat_customer) / NULLIF(COUNT(*), 0) AS repeat_customer_pct,
                  AVG(lifetime_value) AS avg_lifetime_value,
                  AVG(total_bookings) AS avg_trip_frequency,
                  AVG(total_spent) AS revenue_per_customer,
                  COUNT(*) FILTER (WHERE churn_risk = 'high') AS high_churn_risk
           FROM dim_customer"""
    )
    b = fetch_one(
        f"""SELECT {kpis.select('total_bookings', 'avg_booking_value', 'cancellation_rate_pct', 'booking_revenue')},
                   COUNT(DISTINCT b.customer_id) AS active_customers
            FROM fact_bookings b WHERE {f.where('b')}""",
        **f.params,
    )
    reg = fetch_one(
        "SELECT COUNT(*) AS registered_in_period FROM dim_customer WHERE registration_date BETWEEN :s AND :e",
        s=f.start_date, e=f.end_date,
    )
    out = kpis.round_row({**c, **b, **reg})
    for k in ("repeat_customer_pct", "avg_lifetime_value", "avg_trip_frequency", "revenue_per_customer"):
        out[k] = round(out[k], 2) if out.get(k) is not None else None
    return envelope(out, None, period=f.describe(),
                    note="Customer-level KPIs (CLV, frequency, retention) are lifetime values from dim_customer; booking KPIs use the period.")


@router.get("/customers/segments", tags=["Customers"], summary="KPIs by customer segment")
def customer_segments():
    rows = fetch_all(
        """SELECT customer_segment AS segment, COUNT(*) AS customers, ROUND(AVG(total_bookings), 2) AS avg_bookings,
                  ROUND(AVG(total_spent), 2) AS avg_spent, ROUND(AVG(lifetime_value), 2) AS avg_clv,
                  ROUND(SUM(total_spent), 2) AS total_spent,
                  ROUND(100.0 * COUNT(*) FILTER (WHERE repeat_customer) / COUNT(*), 2) AS repeat_pct,
                  COUNT(*) FILTER (WHERE churn_risk = 'high') AS high_churn
           FROM dim_customer GROUP BY customer_segment ORDER BY total_spent DESC"""
    )
    churn = fetch_all("SELECT churn_risk, COUNT(*) AS customers FROM dim_customer GROUP BY churn_risk ORDER BY churn_risk")
    return envelope({"segments": rows, "churn_risk": churn})


@router.get("/customers/rfm", tags=["Customers"], summary="RFM segmentation (quintile scores)")
def customer_rfm():
    rows = fetch_all(
        """WITH last_booking AS (
               SELECT b.customer_id, MAX(b.date_id) AS last_id
               FROM fact_bookings b WHERE b.booking_status <> 'cancelled' GROUP BY b.customer_id
           ), scored AS (
               SELECT c.customer_id, c.total_spent,
                      NTILE(5) OVER (ORDER BY lb.last_id) AS r, NTILE(5) OVER (ORDER BY c.total_bookings) AS f,
                      NTILE(5) OVER (ORDER BY c.total_spent) AS m
               FROM dim_customer c JOIN last_booking lb ON lb.customer_id = c.customer_id
           ), labelled AS (
               SELECT *, CASE
                   WHEN r >= 4 AND f >= 4 AND m >= 4 THEN 'Champions'
                   WHEN r >= 3 AND f >= 4 THEN 'Loyal'
                   WHEN r >= 4 AND f <= 2 THEN 'Recent'
                   WHEN r <= 2 AND f >= 4 THEN 'At risk'
                   WHEN r <= 2 AND f <= 2 THEN 'Hibernating'
                   ELSE 'Needs attention' END AS rfm_segment
               FROM scored)
           SELECT rfm_segment, COUNT(*) AS customers, ROUND(AVG(total_spent), 2) AS avg_spent,
                  ROUND(AVG(r), 2) AS avg_r, ROUND(AVG(f), 2) AS avg_f, ROUND(AVG(m), 2) AS avg_m
           FROM labelled GROUP BY rfm_segment ORDER BY customers DESC"""
    )
    grid = fetch_all(
        """WITH last_booking AS (
               SELECT b.customer_id, MAX(b.date_id) AS last_id FROM fact_bookings b
               WHERE b.booking_status <> 'cancelled' GROUP BY b.customer_id)
           SELECT r, f, COUNT(*) AS customers FROM (
               SELECT NTILE(5) OVER (ORDER BY lb.last_id) AS r, NTILE(5) OVER (ORDER BY c.total_bookings) AS f
               FROM dim_customer c JOIN last_booking lb ON lb.customer_id = c.customer_id) s
           GROUP BY r, f ORDER BY r, f"""
    )
    return envelope({"segments": rows, "grid": grid},
                    None, definition="Quintiles (1-5) of recency of last booking, booking count and total spend")


@router.get("/customers/monthly", tags=["Customers"], summary="Active, new and returning customers per month")
def customers_monthly(f: Filters = FiltersDep):
    rows = fetch_all(
        f"""WITH firsts AS (
                SELECT customer_id, MIN(date_id) AS first_id FROM fact_bookings
                WHERE booking_status <> 'cancelled' GROUP BY customer_id)
            SELECT to_char(d.full_date, 'YYYY-MM') AS period,
                   COUNT(DISTINCT b.customer_id) AS active_customers,
                   COUNT(DISTINCT b.customer_id) FILTER (WHERE fi.first_id / 100 = b.date_id / 100) AS first_time_customers,
                   COUNT(*) AS bookings, ROUND(SUM(b.booking_value) FILTER (WHERE b.booking_status <> 'cancelled'), 2) AS booking_value
            FROM fact_bookings b JOIN dim_date d ON d.date_id = b.date_id JOIN firsts fi ON fi.customer_id = b.customer_id
            WHERE {f.where('b')} AND b.booking_status <> 'cancelled'
            GROUP BY 1 ORDER BY 1""",
        **f.params,
    )
    for r in rows:
        r["returning_customers"] = r["active_customers"] - r["first_time_customers"]
    return envelope(rows)


@router.get("/customers/payment-methods", tags=["Customers"], summary="Bookings by payment method")
def payment_methods(f: Filters = FiltersDep):
    rows = fetch_all(
        f"""SELECT b.payment_method, {kpis.select('total_bookings', 'booking_revenue', 'avg_booking_value')}
            FROM fact_bookings b WHERE {f.where('b')} GROUP BY b.payment_method ORDER BY total_bookings DESC""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])


@router.get("/customers/top", tags=["Customers"], summary="Top customers by lifetime value")
def top_customers(page: Page = Depends(paging(20, 200)), segment: str | None = Query(None, pattern="^(frequent|occasional|new|corporate)$")):
    where = "WHERE customer_segment = :seg" if segment else ""
    params = {"seg": segment} if segment else {}
    total = fetch_one(f"SELECT COUNT(*) AS n FROM dim_customer {where}", **params)["n"]
    rows = fetch_all(
        f"""SELECT customer_id, first_name || ' ' || LEFT(last_name, 1) || '.' AS name, customer_segment, registration_date,
                   total_bookings, total_spent, lifetime_value, churn_risk
            FROM dim_customer {where} ORDER BY lifetime_value DESC LIMIT :limit OFFSET :offset""",
        **params, limit=page.limit, offset=page.offset,
    )
    return paginated(rows, page, total)


# =============================================================== finance
FIN_KPIS = ("total_revenue", "total_operating_cost", "total_km", "revenue_per_km", "cost_per_km", "contribution", "profitability_pct")


@router.get("/finance/summary", tags=["Finance"], summary="Financial overview")
def finance_summary(f: Filters = FiltersDep):
    row = kpis.round_row(fetch_one(f"SELECT {kpis.select(*FIN_KPIS)} FROM fact_trips t WHERE {f.where('t')}", **f.params))
    m = kpis.round_row(fetch_one(
        f"SELECT {kpis.select('maintenance_cost')} FROM fact_maintenance m WHERE m.date_id BETWEEN :start_id AND :end_id", **f.params
    ))
    e = kpis.round_row(fetch_one(
        f"SELECT {kpis.select('energy_charged_kwh')} FROM fact_energy e WHERE {f.where('e', route=False, depot=False)}", **f.params
    ))
    rate = 0.14
    return envelope({**row, "maintenance_cost": m.get("maintenance_cost"),
                     "energy_cost": round((e.get("energy_charged_kwh") or 0) * rate, 2)},
                    None, period=f.describe(), energy_rate_per_kwh=rate,
                    note="operating_cost (per trip) already includes energy, crew and upkeep; maintenance_cost is shown separately")


@router.get("/finance/revenue-yoy", tags=["Finance"], summary="Monthly revenue with year-over-year change")
def revenue_yoy(f: Filters = FiltersDep):
    rows = fetch_all(
        """WITH m AS (
               SELECT d.year, d.month, SUM(t.revenue) AS revenue
               FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id GROUP BY d.year, d.month)
           SELECT to_char(make_date(cur.year, cur.month, 1), 'YYYY-MM') AS period, ROUND(cur.revenue, 2) AS revenue,
                  ROUND(prev.revenue, 2) AS revenue_prev_year,
                  ROUND(100.0 * (cur.revenue - prev.revenue) / NULLIF(prev.revenue, 0), 2) AS revenue_yoy_pct
           FROM m cur LEFT JOIN m prev ON prev.year = cur.year - 1 AND prev.month = cur.month
           WHERE make_date(cur.year, cur.month, 1) BETWEEN date_trunc('month', CAST(:s AS date)) AND CAST(:e AS date)
           ORDER BY 1""",
        s=f.start_date, e=f.end_date,
    )
    return envelope(rows)


@router.get("/finance/monthly", tags=["Finance"], summary="Monthly revenue, cost and contribution")
def finance_monthly(f: Filters = FiltersDep):
    rows = fetch_all(
        f"""SELECT to_char(d.full_date, 'YYYY-MM') AS period, {kpis.select(*FIN_KPIS)}
            FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id WHERE {f.where('t')} GROUP BY 1 ORDER BY 1""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])


@router.get("/finance/by-segment", tags=["Finance"], summary="Revenue and profitability by route demand tier and difficulty")
def finance_by_segment(f: Filters = FiltersDep):
    rows = fetch_all(
        f"""SELECT r.typical_demand, r.difficulty_level, {kpis.select('total_revenue', 'total_operating_cost', 'contribution', 'profitability_pct', 'revenue_per_km', 'cost_per_km')}
            FROM fact_trips t JOIN dim_route r ON r.route_id = t.route_id WHERE {f.where('t')}
            GROUP BY r.typical_demand, r.difficulty_level ORDER BY contribution DESC""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])


# =============================================================== energy
def _energy_from(f: Filters) -> tuple[str, str]:
    """fact_energy has no route/depot columns: join fact_trips when those filters are used."""
    if f.route_id or f.depot_id:
        return ("fact_energy e JOIN fact_trips t ON t.trip_id = e.trip_id",
                f.where("e", route=False, depot=False) + (" AND t.route_id = CAST(:route_id AS uuid)" if f.route_id else "")
                + (" AND t.depot_id = CAST(:depot_id AS uuid)" if f.depot_id else ""))
    return "fact_energy e", f.where("e", route=False, depot=False)


@router.get("/energy/analytics", tags=["Energy"], summary="Energy analytics summary")
def energy_analytics(f: Filters = FiltersDep):
    src, where = _energy_from(f)
    row = kpis.round_row(fetch_one(
        f"SELECT {kpis.select('total_energy_kwh', 'avg_energy_per_km', 'total_charging_sessions', 'energy_charged_kwh', 'avg_charging_duration_min')} "
        f"FROM {src} WHERE {where}", **f.params,
    ))
    peak = fetch_one(
        f"""SELECT tm.hour FROM {src} JOIN dim_time tm ON tm.time_id = e.time_id
            WHERE {where} AND e.charging_status = 'charging' GROUP BY tm.hour ORDER BY SUM(e.kwh_consumed) DESC LIMIT 1""",
        **f.params,
    )
    rate = 0.14
    return envelope({**row, "peak_energy_hour": (peak or {}).get("hour"),
                     "energy_cost": round((row.get("energy_charged_kwh") or 0) * rate, 2),
}, None, period=f.describe(), energy_rate_per_kwh=rate)


@router.get("/energy/hourly", tags=["Energy"], summary="Charging and consumption by hour of day")
def energy_hourly(f: Filters = FiltersDep):
    src, where = _energy_from(f)
    rows = fetch_all(
        f"""SELECT tm.hour,
                   ROUND(SUM(e.kwh_consumed) FILTER (WHERE e.charging_status = 'charging'), 1) AS charged_kwh,
                   ROUND(SUM(e.kwh_consumed) FILTER (WHERE e.charging_status = 'discharging'), 1) AS consumed_kwh,
                   COUNT(*) FILTER (WHERE e.charging_status = 'charging') AS charging_sessions
            FROM {src} JOIN dim_time tm ON tm.time_id = e.time_id WHERE {where} GROUP BY tm.hour ORDER BY tm.hour""",
        **f.params,
    )
    return envelope(rows)


@router.get("/energy/daily", tags=["Energy"], summary="Daily energy consumption and efficiency")
def energy_daily(f: Filters = FiltersDep):
    src, where = _energy_from(f)
    rows = fetch_all(
        f"""SELECT d.full_date AS date, {kpis.select('total_energy_kwh', 'avg_energy_per_km', 'energy_charged_kwh', 'total_charging_sessions')}
            FROM {src} JOIN dim_date d ON d.date_id = e.date_id WHERE {where} GROUP BY d.full_date ORDER BY d.full_date""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])


@router.get("/energy/by-bus-type", tags=["Energy"], summary="Energy efficiency by bus model")
def energy_by_type(f: Filters = FiltersDep):
    rows = fetch_all(
        f"""SELECT bus.bus_type, COUNT(DISTINCT bus.bus_id) AS buses, {kpis.select('avg_energy_per_km', 'total_energy_kwh')}
            FROM fact_energy e JOIN dim_bus bus ON bus.bus_id = e.bus_id
            WHERE {f.where('e', route=False, depot=False)} GROUP BY bus.bus_type ORDER BY avg_energy_per_km""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])


@router.get("/energy/stations", tags=["Energy"], summary="Charging station utilisation")
def energy_stations(f: Filters = FiltersDep, page: Page = Depends(paging(50, 500))):
    where = f.where("e", route=False, depot=False) + " AND e.charging_status = 'charging'"
    total = fetch_one(f"SELECT COUNT(DISTINCT e.station_id) AS n FROM fact_energy e WHERE {where}", **f.params)["n"]
    rows = fetch_all(
        f"""SELECT e.station_id, COUNT(*) AS sessions, ROUND(SUM(e.kwh_consumed), 1) AS kwh,
                   ROUND(AVG(e.charging_duration_minutes), 1) AS avg_duration_min,
                   ROUND(SUM(e.charging_duration_minutes) / 60.0, 1) AS busy_hours
            FROM fact_energy e WHERE {where} GROUP BY e.station_id ORDER BY kwh DESC LIMIT :limit OFFSET :offset""",
        **f.params, limit=page.limit, offset=page.offset,
    )
    return paginated(rows, page, total)


@router.get("/energy/anomalies", tags=["Energy"], summary="Energy anomaly detection results")
def energy_anomalies(
    f: Filters = FiltersDep,
    page: Page = Depends(paging(100, 1000)),
    severity: str | None = Query(None, pattern="^(LOW|MEDIUM|HIGH)$"),
):
    where = ["a.date_id BETWEEN :start_id AND :end_id"]
    params = dict(f.params)
    if f.bus_id:
        where.append("a.bus_id = CAST(:bus_id AS uuid)")
    if f.route_id:
        where.append("a.route_id = CAST(:route_id AS uuid)")
    if severity:
        where.append("a.severity = :sev")
        params["sev"] = severity
    w = " AND ".join(where)
    total = fetch_one(f"SELECT COUNT(*) AS n FROM ml_energy_anomalies a WHERE {w}", **params)["n"]
    rows = fetch_all(
        f"""SELECT a.anomaly_id, a.bus_id, bus.bus_code, r.route_code, d.full_date AS date, a.energy_per_km,
                   a.expected_energy_per_km, a.anomaly_factor, a.zscore, a.severity, a.model_version
            FROM ml_energy_anomalies a JOIN dim_bus bus ON bus.bus_id = a.bus_id JOIN dim_route r ON r.route_id = a.route_id
            JOIN dim_date d ON d.date_id = a.date_id
            WHERE {w} ORDER BY d.full_date DESC, a.anomaly_factor DESC LIMIT :limit OFFSET :offset""",
        **params, limit=page.limit, offset=page.offset,
    )
    by_sev = fetch_all(f"SELECT a.severity, COUNT(*) AS n FROM ml_energy_anomalies a WHERE {w} GROUP BY a.severity", **params)
    return paginated(rows, page, total, by_severity={r["severity"]: r["n"] for r in by_sev})
