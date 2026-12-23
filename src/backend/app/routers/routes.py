"""Route analytics endpoints."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from .. import kpis
from ..db import fetch_all, fetch_one
from ..deps import Filters, FiltersDep, PeriodDep, Page, envelope, not_found, paginated, paging

router = APIRouter(prefix="/routes", tags=["Routes"])

ROUTE_KPIS = ("total_trips", "total_passengers", "total_revenue", "total_operating_cost", "contribution", "profitability_pct",
              "avg_occupancy", "revenue_per_km", "cost_per_km", "on_time_rate_pct", "avg_delay_minutes", "delay_rate_pct", "total_km")
SORTABLE = {"total_revenue", "total_trips", "contribution", "profitability_pct", "avg_occupancy", "revenue_per_km",
            "on_time_rate_pct", "route_code", "delay_rate_pct", "cost_per_km"}


@router.get("", summary="List routes")
def list_routes(
    page: Page = Depends(paging(50, 500)),
    is_active: bool | None = None,
    search: str | None = Query(None, max_length=100),
):
    where, params = ["1=1"], {}
    if is_active is not None:
        where.append("r.is_active = :is_active")
        params["is_active"] = is_active
    if search:
        where.append("(r.route_name ILIKE :q OR r.route_code ILIKE :q)")
        params["q"] = f"%{search}%"
    w = " AND ".join(where)
    total = fetch_one(f"SELECT COUNT(*) AS n FROM dim_route r WHERE {w}", **params)["n"]
    rows = fetch_all(
        f"""SELECT r.route_id, r.route_code, r.route_name, r.origin, r.destination, r.distance_km,
                   r.difficulty_level, r.typical_demand, r.is_active
            FROM dim_route r WHERE {w} ORDER BY r.route_code LIMIT :limit OFFSET :offset""",
        **params, limit=page.limit, offset=page.offset,
    )
    return paginated(rows, page, total)


@router.get("/performance", summary="Every route with KPIs (sortable)")
def route_performance(
    f: Filters = FiltersDep,
    sort: str = Query("total_revenue", description=f"one of {sorted(SORTABLE)}"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
):
    sort_col = sort if sort in SORTABLE else "total_revenue"  # whitelist: never interpolate raw input
    direction = "ASC" if order == "asc" else "DESC"
    rows = fetch_all(
        f"""SELECT r.route_id, r.route_code, r.route_name, r.origin, r.destination, r.distance_km, r.difficulty_level,
                   r.typical_demand, {kpis.select(*ROUTE_KPIS)}
            FROM dim_route r JOIN fact_trips t ON t.route_id = r.route_id AND {f.where('t', route=False)}
            GROUP BY r.route_id ORDER BY {sort_col} {direction} NULLS LAST""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows], None, period=f.describe())


@router.get("/network", summary="Depots and routes with their primary depot, for the network map")
def network(f: Filters = FiltersDep):
    depots = fetch_all(
        "SELECT depot_id, depot_code, depot_name, location_lat AS lat, location_lng AS lng, capacity, current_bus_count, has_charging "
        "FROM dim_depot ORDER BY depot_code"
    )
    routes = fetch_all(
        f"""WITH r AS (
                SELECT t.route_id, t.depot_id, COUNT(*) AS n,
                       ROW_NUMBER() OVER (PARTITION BY t.route_id ORDER BY COUNT(*) DESC) AS rk
                FROM fact_trips t WHERE {f.where('t', route=False, depot=False)} GROUP BY t.route_id, t.depot_id)
            SELECT dr.route_id, dr.route_code, dr.route_name, dr.origin, dr.destination, dr.distance_km, dr.typical_demand,
                   r.depot_id AS primary_depot_id, perf.total_trips, perf.avg_occupancy, perf.on_time_rate_pct, perf.total_revenue
            FROM dim_route dr
            LEFT JOIN r ON r.route_id = dr.route_id AND r.rk = 1
            LEFT JOIN (SELECT t.route_id, {kpis.select('total_trips', 'avg_occupancy', 'on_time_rate_pct', 'total_revenue')}
                       FROM fact_trips t WHERE {f.where('t', route=False, depot=False)} GROUP BY t.route_id) perf
                   ON perf.route_id = dr.route_id
            ORDER BY dr.route_code""",
        **f.params,
    )
    return envelope({"depots": depots, "routes": [kpis.round_row(r) for r in routes]})


def _route_or_404(route_id: UUID) -> dict:
    r = fetch_one("SELECT * FROM dim_route WHERE route_id = CAST(:rid AS uuid)", rid=str(route_id))
    if not r:
        raise not_found("route_id", route_id)
    return r


@router.get("/{route_id}/analytics", summary="Route-level analytics")
def route_analytics(route_id: UUID, f: Filters = PeriodDep):
    r = _route_or_404(route_id)
    f.route_id = route_id
    row = kpis.round_row(fetch_one(f"SELECT {kpis.select(*ROUTE_KPIS)} FROM fact_trips t WHERE {f.where('t')}", **f.params))
    bk = kpis.round_row(fetch_one(
        f"SELECT {kpis.select('total_bookings', 'cancellation_rate_pct', 'avg_booking_value')} FROM fact_bookings b WHERE {f.where('b')}",
        **f.params,
    ))
    return envelope({"route_id": str(route_id), "route_code": r["route_code"], "route_name": r["route_name"],
                     "origin": r["origin"], "destination": r["destination"], "distance_km": r["distance_km"],
                     "difficulty_level": r["difficulty_level"], "typical_demand": r["typical_demand"], **row, **bk},
                    None, period=f.describe())


@router.get("/{route_id}/trends", summary="Route demand and revenue over time")
def route_trends(route_id: UUID, f: Filters = PeriodDep, grain: str = Query("month", pattern="^(day|week|month)$")):
    _route_or_404(route_id)
    f.route_id = route_id
    fmt = {"day": "YYYY-MM-DD", "week": "IYYY-\"W\"IW", "month": "YYYY-MM"}[grain]
    rows = fetch_all(
        f"""SELECT to_char(d.full_date, '{fmt}') AS period,
                   {kpis.select('total_trips', 'total_passengers', 'total_revenue', 'avg_occupancy', 'on_time_rate_pct')}
            FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id
            WHERE {f.where('t')} GROUP BY 1 ORDER BY 1""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])


@router.get("/{route_id}/hourly", summary="Route occupancy by weekday x hour")
def route_hourly(route_id: UUID, f: Filters = PeriodDep):
    _route_or_404(route_id)
    f.route_id = route_id
    rows = fetch_all(
        f"""SELECT d.day_of_week_num AS dow, tm.hour, {kpis.select('avg_occupancy', 'total_trips', 'delay_rate_pct')}
            FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id JOIN dim_time tm ON tm.time_id = t.time_id
            WHERE {f.where('t')} AND t.status <> 'cancelled'
            GROUP BY 1, 2 ORDER BY 1, 2""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])


@router.get("/{route_id}/delays", summary="Most delayed trips on a route")
def route_delays(route_id: UUID, f: Filters = PeriodDep, page: Page = Depends(paging(25, 200))):
    _route_or_404(route_id)
    f.route_id = route_id
    where = f.where("t") + " AND t.delay_minutes > 0"
    total = fetch_one(f"SELECT COUNT(*) AS n FROM fact_trips t WHERE {where}", **f.params)["n"]
    rows = fetch_all(
        f"""SELECT t.trip_id, d.full_date AS date, tm.hour, bus.bus_code, t.delay_minutes, t.status, t.occupancy_rate
            FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id JOIN dim_time tm ON tm.time_id = t.time_id
            JOIN dim_bus bus ON bus.bus_id = t.bus_id
            WHERE {where} ORDER BY t.delay_minutes DESC, d.full_date DESC LIMIT :limit OFFSET :offset""",
        **f.params, limit=page.limit, offset=page.offset,
    )
    return paginated(rows, page, total)
