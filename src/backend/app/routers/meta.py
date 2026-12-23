"""Health, metadata, KPI catalog, Power BI config and the AI Analyst endpoint."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .. import analyst, kpis, ml_service
from ..config import get_settings
from ..db import fetch_all, fetch_one, ping
from ..deps import data_range, envelope

public = APIRouter(tags=["Health"])
router = APIRouter()


@public.get("/health", summary="Health check (no auth)")
def health():
    db_ok = ping()
    models = ml_service.models_loaded()
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "unavailable",
        "ml_models": "loaded" if models else "not_trained",
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    }


@router.get("/meta", tags=["Meta"], summary="Data range, entity counts, model versions, feature flags")
def meta():
    lo, hi = data_range()
    counts = fetch_one(
        """SELECT (SELECT COUNT(*) FROM dim_bus) AS buses, (SELECT COUNT(*) FROM dim_route) AS routes,
                  (SELECT COUNT(*) FROM dim_depot) AS depots, (SELECT COUNT(*) FROM dim_customer) AS customers,
                  (SELECT COUNT(*) FROM fact_trips) AS trips, (SELECT COUNT(*) FROM fact_bookings) AS bookings,
                  (SELECT COUNT(*) FROM fact_energy) AS energy_readings, (SELECT COUNT(*) FROM fact_maintenance) AS maintenance_events"""
    )
    models = fetch_all("SELECT model_name, model_version, trained_at FROM ml_model_registry WHERE is_current ORDER BY model_name")
    s = get_settings()
    return envelope({
        "data_start": lo.isoformat(), "data_end": hi.isoformat(), "counts": counts, "models": models,
        "ai_analyst_mode": "claude" if s.anthropic_api_key else "rules",
        "powerbi_report_url": s.powerbi_report_url or None,
    })


@router.get("/meta/filters", tags=["Meta"], summary="Values for filter dropdowns")
def filter_values():
    return envelope({
        "routes": fetch_all("SELECT route_id, route_code, route_name FROM dim_route ORDER BY route_code"),
        "depots": fetch_all("SELECT depot_id, depot_code, depot_name FROM dim_depot ORDER BY depot_code"),
        "bus_types": [r["bus_type"] for r in fetch_all("SELECT DISTINCT bus_type FROM dim_bus ORDER BY 1")],
    })


@router.get("/meta/kpis", tags=["Meta"], summary="KPI catalog: definitions and source columns")
def kpi_catalog():
    return envelope(kpis.catalog())


class AnalystContext(BaseModel):
    start_date: dt.date | None = None
    end_date: dt.date | None = None


class AnalystQuery(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)
    context: AnalystContext | None = None


@router.post("/ai-analyst/query", tags=["AI Analyst"], summary="Answer a natural-language question from project data")
def ai_query(body: AnalystQuery):
    ctx = body.context or AnalystContext()
    return envelope(analyst.answer(body.question.strip(), ctx.start_date, ctx.end_date))


@router.get("/ai-analyst/suggestions", tags=["AI Analyst"], summary="Example questions")
def ai_suggestions():
    return envelope(analyst.SUGGESTIONS)
