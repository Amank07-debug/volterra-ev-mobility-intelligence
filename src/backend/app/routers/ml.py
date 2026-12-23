"""ML Intelligence endpoints: demand forecast, maintenance risk, model cards."""
from __future__ import annotations

import datetime as dt
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import ml_service
from ..db import fetch_all, fetch_one
from ..deps import Page, envelope, not_found, paginated, paging

router = APIRouter(prefix="/ml", tags=["ML Intelligence"])


def _no_model():
    return HTTPException(
        status_code=503,
        detail=[{"loc": ["model"], "msg": "Model artifacts not found. Run: python -m volterra_ml.train", "type": "model_unavailable"}],
    )


def _routes(route_id: UUID | None) -> list[dict]:
    if route_id:
        r = fetch_all("SELECT route_id, route_code, route_name, distance_km, typical_demand, difficulty_level FROM dim_route "
                      "WHERE route_id = CAST(:r AS uuid)", r=str(route_id))
        if not r:
            raise not_found("route_id", route_id)
        return r
    return fetch_all("SELECT route_id, route_code, route_name, distance_km, typical_demand, difficulty_level FROM dim_route "
                     "WHERE is_active ORDER BY route_code")


@router.get("/demand-forecast", summary="Hourly passenger demand forecast by route")
def demand_forecast(
    date: dt.date = Query(..., description="Date to forecast (ISO 8601)"),
    route_id: UUID | None = None,
    page: Page = Depends(paging(168, 5000)),
):
    from volterra_ml.demand import forecast_frame

    bundle = ml_service.demand_bundle()
    if bundle is None:
        raise _no_model()
    routes = _routes(route_id)
    df = forecast_frame(bundle, routes, [date])
    df = df.sort_values(["route_code", "hour"])
    total = len(df)
    rows = df.iloc[page.offset: page.offset + page.limit].to_dict("records")
    return paginated(rows, page, total, model_version=bundle["version"], interval="95% (quantile models)")


def _daily_interval(df, point: str, extra: list[str]):
    """Aggregate rows to days. Point values add; interval half-widths add in quadrature
    (summing 5%/95% bounds would give a far-too-wide band). Backtest: 99% of network days fall inside."""
    import numpy as np

    d = df.assign(_lw=(df[point] - df["lower_bound"]).clip(lower=0) ** 2, _uw=(df["upper_bound"] - df[point]).clip(lower=0) ** 2)
    g = d.groupby("date", as_index=False)[[*extra, point, "_lw", "_uw"]].sum().sort_values("date")
    g["lower_bound"] = (g[point] - np.sqrt(g["_lw"])).clip(lower=0).round(0)
    g["upper_bound"] = (g[point] + np.sqrt(g["_uw"])).round(0)
    return g.drop(columns=["_lw", "_uw"])


@router.get("/demand-forecast/daily", summary="Network-level daily demand forecast for the next N days")
def demand_forecast_daily(
    start: dt.date | None = Query(None, description="First day; defaults to the day after the last date with data"),
    days: int = Query(14, ge=1, le=90),
    route_id: UUID | None = None,
):
    from volterra_ml.demand import forecast_frame

    bundle = ml_service.demand_bundle()
    if bundle is None:
        raise _no_model()
    if start is None:
        last = fetch_one("SELECT MAX(d.full_date) AS hi FROM dim_date d JOIN mv_daily_ops m ON m.date_id = d.date_id")
        start = dt.date.fromisoformat(last["hi"]) + dt.timedelta(days=1) if last and last["hi"] else dt.date.today()
    dates = [start + dt.timedelta(days=i) for i in range(days)]
    df = forecast_frame(bundle, _routes(route_id), dates)
    daily = _daily_interval(df, "forecasted_demand", [])
    return envelope(daily.to_dict("records"), None, model_version=bundle["version"],
                    interval="95% band; hourly half-widths combined in quadrature")


@router.get("/demand-forecast/backtest", summary="Forecast vs actual on the held-out test period")
def demand_backtest(route_id: UUID | None = None):
    bt = ml_service.backtest()
    if bt is None:
        raise _no_model()
    df = bt if route_id is None else bt[bt["route_id"] == str(route_id)]
    daily = _daily_interval(df, "forecast", ["actual", "baseline"])
    return envelope(daily.round(1).to_dict("records"), None, note="Test split (last 20% of dates), never seen in training")


@router.get("/maintenance-risk", summary="Predictive maintenance risk scores")
def maintenance_risk(
    threshold: float = Query(0.7, ge=0, le=1, description="Minimum 30-day maintenance probability"),
    page: Page = Depends(paging(100, 1000)),
    risk_level: str | None = Query(None, pattern="^(LOW|MEDIUM|HIGH)$"),
):
    where = ["ml.probability >= :th"]
    params: dict = {"th": threshold}
    if risk_level:
        where.append("ml.risk_level = :lvl")
        params["lvl"] = risk_level
    w = " AND ".join(where)
    total = fetch_one(f"SELECT COUNT(*) AS n FROM ml_maintenance_risk ml WHERE {w}", **params)["n"]
    rows = fetch_all(
        f"""SELECT ml.bus_id, bus.bus_code, bus.bus_type, bus.status, ml.health_score, ml.risk_level AS maintenance_risk,
                   ROUND(ml.probability, 4) AS probability, ml.model_version, ml.top_factors, ml.as_of_date
            FROM ml_maintenance_risk ml JOIN dim_bus bus ON bus.bus_id = ml.bus_id
            WHERE {w} ORDER BY ml.probability DESC LIMIT :limit OFFSET :offset""",
        **params, limit=page.limit, offset=page.offset,
    )
    dist = fetch_all("SELECT risk_level, COUNT(*) AS buses FROM ml_maintenance_risk GROUP BY risk_level")
    return paginated(rows, page, total, distribution={r["risk_level"]: r["buses"] for r in dist})


@router.get("/models", summary="Model cards: metrics vs baselines, features, limitations")
def models():
    reg = fetch_all(
        "SELECT model_name, model_version, trained_at, metrics FROM ml_model_registry WHERE is_current ORDER BY model_name"
    )
    cards = {}
    for name in ("demand", "maintenance", "anomaly"):
        m = ml_service.metrics(name)
        if m:
            cards[name] = m
    if not reg and not cards:
        raise _no_model()
    return envelope({"registry": reg, "cards": cards})
