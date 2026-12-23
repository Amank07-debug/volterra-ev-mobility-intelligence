"""Fleet, bus health and maintenance endpoints."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from volterra_ml.health import health_band, health_score

from .. import kpis
from ..db import fetch_all, fetch_one
from ..deps import Filters, FiltersDep, PeriodDep, Page, date_id, envelope, not_found, paginated, paging

router = APIRouter(prefix="/fleet", tags=["Fleet"])

# Current state of every bus as of :as_of_id (YYYYMMDD) - inputs to the health score.
BUS_STATE_SQL = """
WITH recent_energy AS (
    SELECT e.bus_id, AVG(e.energy_per_km) AS epk
    FROM fact_energy e
    WHERE e.charging_status = 'discharging' AND e.date_id BETWEEN :from30_id AND :as_of_id
    GROUP BY e.bus_id
), type_energy AS (
    SELECT bus.bus_type, AVG(re.epk) AS type_epk
    FROM recent_energy re JOIN dim_bus bus ON bus.bus_id = re.bus_id GROUP BY bus.bus_type
), last_maint AS (
    SELECT m.bus_id, MAX(m.date_id) AS last_id,
           SUM(m.hours_downtime) FILTER (WHERE m.date_id >= :from90_id) AS downtime_90d,
           COUNT(*) AS events
    FROM fact_maintenance m WHERE m.date_id <= :as_of_id GROUP BY m.bus_id
), km_since AS (
    SELECT t.bus_id, SUM(t.distance_km) AS km
    FROM fact_trips t LEFT JOIN last_maint lm ON lm.bus_id = t.bus_id
    WHERE t.date_id > COALESCE(lm.last_id, 0) AND t.date_id <= :as_of_id
    GROUP BY t.bus_id
)
SELECT bus.bus_id, bus.bus_code, bus.bus_type, bus.manufacturer, bus.status, bus.battery_health, bus.current_mileage,
       bus.purchase_date, dp.depot_code, dp.depot_name,
       re.epk AS energy_per_km_30d, re.epk / NULLIF(te.type_epk, 0) AS energy_ratio,
       COALESCE(lm.downtime_90d, 0) AS downtime_hours_90d, COALESCE(lm.events, 0) AS maintenance_events,
       CASE WHEN lm.last_id IS NULL THEN NULL ELSE to_date(lm.last_id::text, 'YYYYMMDD') END AS last_maintenance,
       COALESCE(ks.km, 0) AS km_since_maintenance,
       ml.probability AS maintenance_probability, ml.risk_level AS maintenance_risk, ml.health_score AS ml_health_score
FROM dim_bus bus
JOIN dim_depot dp ON dp.depot_id = bus.depot_id
LEFT JOIN recent_energy re ON re.bus_id = bus.bus_id
LEFT JOIN type_energy te ON te.bus_type = bus.bus_type
LEFT JOIN last_maint lm ON lm.bus_id = bus.bus_id
LEFT JOIN km_since ks ON ks.bus_id = bus.bus_id
LEFT JOIN ml_maintenance_risk ml ON ml.bus_id = bus.bus_id
"""


def _as_of_params(f: Filters) -> dict:
    import datetime as dt

    end = f.end_date
    return {
        "as_of_id": date_id(end),
        "from30_id": date_id(end - dt.timedelta(days=29)),
        "from90_id": date_id(end - dt.timedelta(days=89)),
    }


def _decorate(r: dict) -> dict:
    score = r.get("ml_health_score")
    if score is None:
        score = health_score(r["battery_health"], r.get("energy_ratio"), r["downtime_hours_90d"], r["km_since_maintenance"])
    r["health_score"] = int(score)
    r["health_band"] = health_band(r["health_score"])
    r.pop("ml_health_score", None)
    for k in ("energy_per_km_30d", "energy_ratio", "km_since_maintenance"):
        if isinstance(r.get(k), float):
            r[k] = round(r[k], 3 if k != "km_since_maintenance" else 1)
    return r


def bus_states(f: Filters, extra_where: str = "", **extra) -> list[dict]:
    sql = BUS_STATE_SQL + (f" WHERE {extra_where}" if extra_where else "") + " ORDER BY bus.bus_code"
    return [_decorate(dict(r)) for r in fetch_all(sql, **_as_of_params(f), **extra)]


@router.get("/availability", summary="Fleet availability and utilisation")
def availability(f: Filters = FiltersDep):
    fleet = fetch_one(
        "SELECT COUNT(*) AS total_buses, COUNT(*) FILTER (WHERE status = 'active') AS active_buses, "
        "COUNT(*) FILTER (WHERE status = 'maintenance') AS in_maintenance, COUNT(*) FILTER (WHERE status = 'retired') AS retired "
        "FROM dim_bus"
    )
    t = kpis.round_row(fetch_one(
        f"""SELECT {kpis.select('total_km', 'total_trips')}, COUNT(DISTINCT (t.bus_id, t.date_id)) AS bus_days_operated,
                   COUNT(DISTINCT t.bus_id) AS buses_operated
            FROM fact_trips t WHERE {f.where('t')}""",
        **f.params,
    ))
    e = kpis.round_row(fetch_one(
        f"SELECT {kpis.select('avg_energy_per_km')} FROM fact_energy e WHERE {f.where('e', route=False, depot=False)}", **f.params
    ))
    m = kpis.round_row(fetch_one(
        f"SELECT {kpis.select('maintenance_events', 'downtime_hours', 'maintenance_cost')} FROM fact_maintenance m "
        f"WHERE m.date_id BETWEEN :start_id AND :end_id",
        **f.params,
    ))
    days = (f.end_date - f.start_date).days + 1
    in_service = fleet["total_buses"] - fleet["retired"]
    util = round(100 * (t.get("bus_days_operated") or 0) / (in_service * days), 2) if in_service and days else None
    total = fleet["total_buses"]
    return envelope({
        **fleet,
        "fleet_availability_pct": round(100 * fleet["active_buses"] / total, 2) if total else None,
        "total_km": t.get("total_km"),
        "km_per_bus": round(t["total_km"] / t["buses_operated"], 1) if t.get("buses_operated") else None,
        "avg_energy_per_km": e.get("avg_energy_per_km"),
        "avg_utilization_pct": util,
        "maintenance_events": m.get("maintenance_events"),
        "maintenance_per_100_buses": round(100 * (m.get("maintenance_events") or 0) / total, 1) if total else None,
        "downtime_hours": m.get("downtime_hours"),
        "maintenance_cost": m.get("maintenance_cost"),
    }, None, period=f.describe(), utilization_definition="bus-days with >=1 trip / (non-retired buses x days) x 100")


@router.get("/buses", summary="List buses with status, health and risk")
def list_buses(
    f: Filters = FiltersDep,
    page: Page = Depends(paging(100, 1000)),
    status: str | None = Query(None, pattern="^(active|maintenance|retired)$"),
    search: str | None = Query(None, max_length=50),
    band: str | None = Query(None, pattern="^(healthy|attention|action_required)$"),
    sort: str = Query("bus_code", pattern="^(bus_code|health_score|battery_health|current_mileage|maintenance_probability)$"),
    order: str = Query("asc", pattern="^(asc|desc)$"),
):
    where, params = [], {}
    if status:
        where.append("bus.status = :status")
        params["status"] = status
    if search:
        where.append("(bus.bus_code ILIKE :q OR bus.bus_type ILIKE :q OR dp.depot_name ILIKE :q)")
        params["q"] = f"%{search}%"
    if f.depot_id:
        where.append("bus.depot_id = CAST(:depot_id AS uuid)")
        params["depot_id"] = str(f.depot_id)
    rows = bus_states(f, " AND ".join(where), **params)
    if band:
        rows = [r for r in rows if r["health_band"] == band]
    rows.sort(key=lambda r: (r.get(sort) is None, r.get(sort) or 0) if sort != "bus_code" else r["bus_code"], reverse=(order == "desc"))
    bands = {b: sum(1 for r in rows if r["health_band"] == b) for b in ("healthy", "attention", "action_required")}
    return paginated(rows[page.offset: page.offset + page.limit], page, len(rows), bands=bands)


@router.get("/composition", summary="Fleet mix by bus type")
def composition():
    rows = fetch_all(
        """SELECT bus.bus_type, bus.manufacturer, COUNT(*) AS buses, ROUND(AVG(bus.battery_health), 2) AS avg_battery_health,
                  ROUND(AVG(bus.battery_capacity_kwh), 0) AS battery_capacity_kwh,
                  COUNT(*) FILTER (WHERE bus.status = 'active') AS active
           FROM dim_bus bus GROUP BY bus.bus_type, bus.manufacturer ORDER BY buses DESC"""
    )
    return envelope(rows)


@router.get("/maintenance", summary="Maintenance events (paginated)")
def maintenance_events(
    f: Filters = FiltersDep,
    page: Page = Depends(paging(50, 500)),
    severity: str | None = Query(None, pattern="^(low|medium|high|critical)$"),
    issue_type: str | None = Query(None, pattern="^(brake|battery|motor|tire|electrical|other)$"),
):
    where = ["m.date_id BETWEEN :start_id AND :end_id"]
    params = dict(f.params)
    if f.bus_id:
        where.append("m.bus_id = CAST(:bus_id AS uuid)")
    if severity:
        where.append("m.severity = :severity")
        params["severity"] = severity
    if issue_type:
        where.append("m.issue_type = :issue_type")
        params["issue_type"] = issue_type
    w = " AND ".join(where)
    total = fetch_one(f"SELECT COUNT(*) AS n FROM fact_maintenance m WHERE {w}", **params)["n"]
    rows = fetch_all(
        f"""SELECT m.maintenance_id, d.full_date AS date, bus.bus_code, bus.bus_id, m.issue_type, m.severity, m.description,
                   m.cost, m.hours_downtime, m.resolved_at, m.resolution_status
            FROM fact_maintenance m JOIN dim_date d ON d.date_id = m.date_id JOIN dim_bus bus ON bus.bus_id = m.bus_id
            WHERE {w} ORDER BY d.full_date DESC, bus.bus_code LIMIT :limit OFFSET :offset""",
        **params, limit=page.limit, offset=page.offset,
    )
    return paginated(rows, page, total)


@router.get("/maintenance/summary", summary="Maintenance by issue type and month")
def maintenance_summary(f: Filters = FiltersDep):
    by_type = fetch_all(
        f"""SELECT m.issue_type, {kpis.select('maintenance_events', 'downtime_hours', 'maintenance_cost')},
                   COUNT(*) FILTER (WHERE m.severity IN ('high', 'critical')) AS severe_events
            FROM fact_maintenance m WHERE m.date_id BETWEEN :start_id AND :end_id
            GROUP BY m.issue_type ORDER BY maintenance_events DESC""",
        **f.params,
    )
    by_month = fetch_all(
        f"""SELECT to_char(d.full_date, 'YYYY-MM') AS period, {kpis.select('maintenance_events', 'downtime_hours', 'maintenance_cost')}
            FROM fact_maintenance m JOIN dim_date d ON d.date_id = m.date_id
            WHERE m.date_id BETWEEN :start_id AND :end_id GROUP BY 1 ORDER BY 1""",
        **f.params,
    )
    return envelope({"by_issue_type": [kpis.round_row(r) for r in by_type], "by_month": [kpis.round_row(r) for r in by_month]})


def _bus_or_404(bus_id: UUID) -> None:
    if not fetch_one("SELECT 1 AS ok FROM dim_bus WHERE bus_id = CAST(:b AS uuid)", b=str(bus_id)):
        raise not_found("bus_id", bus_id)


@router.get("/{bus_id}/health", summary="Detailed health report for one bus")
def bus_health(bus_id: UUID, f: Filters = PeriodDep):
    _bus_or_404(bus_id)
    state = bus_states(f, "bus.bus_id = CAST(:bid AS uuid)", bid=str(bus_id))[0]
    f.bus_id = bus_id
    ops = kpis.round_row(fetch_one(
        f"SELECT {kpis.select('total_trips', 'total_km', 'avg_occupancy', 'on_time_rate_pct', 'total_revenue')} FROM fact_trips t WHERE {f.where('t')}",
        **f.params,
    ))
    en = kpis.round_row(fetch_one(
        f"SELECT {kpis.select('avg_energy_per_km', 'total_charging_sessions')} FROM fact_energy e WHERE {f.where('e', route=False, depot=False)}",
        **f.params,
    ))
    mt = kpis.round_row(fetch_one(
        f"SELECT {kpis.select('maintenance_events', 'downtime_hours', 'maintenance_cost')} FROM fact_maintenance m "
        f"WHERE m.bus_id = CAST(:bus_id AS uuid) AND m.date_id BETWEEN :start_id AND :end_id",
        **f.params,
    ))
    risk = fetch_one("SELECT top_factors, as_of_date, model_version FROM ml_maintenance_risk WHERE bus_id = CAST(:b AS uuid)", b=str(bus_id))
    return envelope({
        **state, **ops, "energy_per_km": en.get("avg_energy_per_km"), "charging_sessions": en.get("total_charging_sessions"),
        "maintenance_events_period": mt.get("maintenance_events"), "hours_downtime": mt.get("downtime_hours"),
        "maintenance_cost": mt.get("maintenance_cost"),
        "top_factors": (risk or {}).get("top_factors") or [], "risk_model_version": (risk or {}).get("model_version"),
    }, None, period=f.describe())


@router.get("/{bus_id}/timeseries", summary="Daily km, trips and energy/km for one bus")
def bus_timeseries(bus_id: UUID, f: Filters = PeriodDep):
    _bus_or_404(bus_id)
    f.bus_id = bus_id
    rows = fetch_all(
        f"""SELECT d.full_date AS date, {kpis.select('total_trips', 'total_km', 'avg_occupancy')},
                   (SELECT AVG(e.energy_per_km) FROM fact_energy e
                    WHERE e.bus_id = CAST(:bus_id AS uuid) AND e.date_id = d.date_id AND e.charging_status = 'discharging') AS energy_per_km
            FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id
            WHERE {f.where('t')} GROUP BY d.date_id, d.full_date ORDER BY d.full_date""",
        **f.params,
    )
    return envelope([kpis.round_row(r) | {"energy_per_km": round(r["energy_per_km"], 3) if r["energy_per_km"] else None} for r in rows])


@router.get("/{bus_id}/trips", summary="Recent trips for one bus")
def bus_trips(bus_id: UUID, f: Filters = PeriodDep, page: Page = Depends(paging(25, 200))):
    _bus_or_404(bus_id)
    f.bus_id = bus_id
    total = fetch_one(f"SELECT COUNT(*) AS n FROM fact_trips t WHERE {f.where('t')}", **f.params)["n"]
    rows = fetch_all(
        f"""SELECT t.trip_id, d.full_date AS date, tm.hour, r.route_code, r.route_name, t.status, t.distance_km,
                   t.passengers_count, t.occupancy_rate, t.delay_minutes, t.revenue, t.fuel_energy_kwh
            FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id JOIN dim_time tm ON tm.time_id = t.time_id
            JOIN dim_route r ON r.route_id = t.route_id
            WHERE {f.where('t')} ORDER BY d.full_date DESC, tm.hour DESC LIMIT :limit OFFSET :offset""",
        **f.params, limit=page.limit, offset=page.offset,
    )
    return paginated(rows, page, total)
