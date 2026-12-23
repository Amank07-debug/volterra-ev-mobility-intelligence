"""Operations + Overview endpoints (fact_trips, fact_bookings)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from .. import kpis
from ..db import fetch_all, fetch_one
from ..deps import Filters, FiltersDep, Page, envelope, paginated, paging

router = APIRouter(tags=["Operations"])

OPS_KPIS = ("total_trips", "completed_trips", "total_passengers", "avg_occupancy", "delayed_trips", "delay_rate_pct",
            "on_time_rate_pct", "avg_delay_minutes", "cancelled_trips")


def ops_summary(f: Filters) -> dict:
    row = fetch_one(f"SELECT {kpis.select(*OPS_KPIS)} FROM fact_trips t WHERE {f.where('t')}", **f.params)
    bk = fetch_one(
        f"SELECT {kpis.select('total_bookings', 'cancelled_bookings', 'cancellation_rate_pct')} FROM fact_bookings b WHERE {f.where('b')}",
        **f.params,
    )
    return kpis.round_row({**(row or {}), **(bk or {})})


@router.get("/operations/summary", summary="High-level operational summary")
def operations_summary(f: Filters = FiltersDep):
    return envelope(ops_summary(f), None, period=f.describe(), source="fact_trips, fact_bookings")


@router.get("/operations/daily-trends", summary="Daily operational trends (paginated)")
def daily_trends(f: Filters = FiltersDep, page: Page = Depends(paging(100, 2000))):
    where = f.where("t")
    total = fetch_one(f"SELECT COUNT(DISTINCT t.date_id) AS n FROM fact_trips t WHERE {where}", **f.params)["n"]
    rows = fetch_all(
        f"""SELECT d.full_date AS date, {kpis.select('total_trips', 'total_passengers', 'avg_occupancy', 'avg_delay_minutes',
                                                       'delay_rate_pct', 'total_revenue')}
            FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id
            WHERE {where}
            GROUP BY d.full_date ORDER BY d.full_date
            LIMIT :limit OFFSET :offset""",
        **f.params, limit=page.limit, offset=page.offset,
    )
    return paginated([kpis.round_row(r) for r in rows], page, total)


@router.get("/operations/hourly-profile", summary="Trips, occupancy and delays by hour of day")
def hourly_profile(f: Filters = FiltersDep):
    rows = fetch_all(
        f"""SELECT tm.hour, tm.period, {kpis.select('total_trips', 'total_passengers', 'avg_occupancy', 'delay_rate_pct')}
            FROM fact_trips t JOIN dim_time tm ON tm.time_id = t.time_id
            WHERE {f.where('t')} GROUP BY tm.hour, tm.period ORDER BY tm.hour""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])


@router.get("/operations/heatmap", summary="Average occupancy by weekday x hour")
def occupancy_heatmap(f: Filters = FiltersDep):
    rows = fetch_all(
        f"""SELECT d.day_of_week_num AS dow, d.day_of_week AS day, tm.hour,
                   {kpis.select('avg_occupancy', 'total_trips')}
            FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id JOIN dim_time tm ON tm.time_id = t.time_id
            WHERE {f.where('t')} AND t.status <> 'cancelled'
            GROUP BY d.day_of_week_num, d.day_of_week, tm.hour ORDER BY dow, tm.hour""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])


@router.get("/operations/status-breakdown", summary="Trip count by status")
def status_breakdown(f: Filters = FiltersDep):
    rows = fetch_all(
        f"SELECT t.status, COUNT(*) AS trips FROM fact_trips t WHERE {f.where('t')} GROUP BY t.status ORDER BY trips DESC",
        **f.params,
    )
    return envelope(rows)


@router.get("/operations/delay-distribution", summary="Histogram of delay minutes for delayed trips")
def delay_distribution(f: Filters = FiltersDep):
    rows = fetch_all(
        f"""SELECT CASE WHEN t.delay_minutes <= 5 THEN '1-5'
                        WHEN t.delay_minutes <= 10 THEN '6-10'
                        WHEN t.delay_minutes <= 20 THEN '11-20'
                        WHEN t.delay_minutes <= 40 THEN '21-40' ELSE '40+' END AS bucket,
                   MIN(t.delay_minutes) AS sort_key, COUNT(*) AS trips
            FROM fact_trips t WHERE {f.where('t')} AND t.delay_minutes > 0
            GROUP BY 1 ORDER BY sort_key""",
        **f.params,
    )
    return envelope([{"bucket": r["bucket"], "trips": r["trips"]} for r in rows])


# ---------------------------------------------------------------- overview
def _delta(cur, prev):
    if cur is None or prev in (None, 0):
        return None
    return round((cur - prev) / abs(prev) * 100, 2)


@router.get("/overview/kpis", tags=["Overview"], summary="Headline KPIs with period-over-period change")
def overview_kpis(f: Filters = FiltersDep):
    keys = ("total_revenue", "total_trips", "total_passengers", "avg_occupancy", "on_time_rate_pct", "profitability_pct",
            "revenue_per_km", "total_km", "contribution")

    def compute(flt: Filters) -> dict:
        r = kpis.round_row(fetch_one(f"SELECT {kpis.select(*keys)} FROM fact_trips t WHERE {flt.where('t')}", **flt.params))
        e = kpis.round_row(fetch_one(
            f"SELECT {kpis.select('avg_energy_per_km', 'energy_charged_kwh')} FROM fact_energy e WHERE {flt.where('e', route=False, depot=False)}",
            **flt.params,
        ))
        b = kpis.round_row(fetch_one(
            f"SELECT {kpis.select('total_bookings', 'cancellation_rate_pct')} FROM fact_bookings b WHERE {flt.where('b')}", **flt.params
        ))
        return {**r, **e, **b}

    cur = compute(f)
    prev_f = f.previous()
    prev = compute(prev_f)
    fleet = fetch_one(
        "SELECT COUNT(*) AS total_buses, COUNT(*) FILTER (WHERE status = 'active') AS active_buses FROM dim_bus"
    )
    fleet["fleet_availability_pct"] = round(100 * fleet["active_buses"] / fleet["total_buses"], 2) if fleet["total_buses"] else None
    has_prev = (prev.get("total_trips") or 0) > 0
    out = {
        k: {"value": v, "previous": prev.get(k) if has_prev else None, "change_pct": _delta(v, prev.get(k)) if has_prev else None}
        for k, v in cur.items()
    }
    return envelope(
        {"kpis": out, "fleet": fleet},
        None,
        period=f.describe(),
        previous_period=prev_f.describe() if has_prev else None,
    )


@router.get("/overview/monthly", tags=["Overview"], summary="Monthly revenue, trips and passengers")
def overview_monthly(f: Filters = FiltersDep):
    rows = fetch_all(
        f"""SELECT to_char(d.full_date, 'YYYY-MM') AS period,
                   {kpis.select('total_revenue', 'total_operating_cost', 'total_trips', 'total_passengers', 'avg_occupancy', 'on_time_rate_pct')}
            FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id
            WHERE {f.where('t')} GROUP BY 1 ORDER BY 1""",
        **f.params,
    )
    return envelope([kpis.round_row(r) for r in rows])
