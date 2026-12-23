"""VOLTERRA API — FastAPI application (docs/API.md)."""
from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from pathlib import Path

# volterra_ml (shared health score + demand inference) lives in src/ml
_ML = Path(__file__).resolve().parents[2] / "ml"
if _ML.exists() and str(_ML) not in sys.path:
    sys.path.insert(0, str(_ML))

from fastapi import Depends, FastAPI, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.middleware.gzip import GZipMiddleware  # noqa: E402
from fastapi.responses import JSONResponse, Response  # noqa: E402
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from .config import get_settings  # noqa: E402
from .deps import require_token  # noqa: E402
from .routers import business, fleet, meta, ml, operations, routes  # noqa: E402

settings = get_settings()


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {"ts": self.formatTime(record), "level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        for k in ("request_id", "path", "status", "duration_ms", "method"):
            if hasattr(record, k):
                payload[k] = getattr(record, k)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload)


_handler = logging.StreamHandler()
_handler.setFormatter(JsonFormatter())
logging.basicConfig(level=settings.log_level.upper(), handlers=[_handler], force=True)
log = logging.getLogger("volterra.api")

REQUESTS = Counter("volterra_http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("volterra_http_request_seconds", "Request latency", ["method", "route"])

app = FastAPI(
    title="VOLTERRA API",
    version="1.0.0",
    description="EV Mobility Intelligence Platform — analytics, ML and grounded AI analyst over a PostgreSQL star schema. "
    "Every KPI follows docs/DATA_DICTIONARY.md (see GET /v1/meta/kpis).",
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"], allow_credentials=False,
)


@app.middleware("http")
async def observe(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error", extra={"request_id": rid, "path": request.url.path})
        response = JSONResponse({"detail": [{"loc": [], "msg": "Internal server error", "type": "server_error"}]}, status_code=500)
    dur = time.perf_counter() - start
    route = request.scope.get("route")
    route_path = getattr(route, "path", "unmatched")
    REQUESTS.labels(request.method, route_path, str(response.status_code)).inc()
    LATENCY.labels(request.method, route_path).observe(dur)
    response.headers["x-request-id"] = rid
    if request.url.path != "/metrics":
        log.info("request", extra={"request_id": rid, "method": request.method, "path": request.url.path,
                                   "status": response.status_code, "duration_ms": round(dur * 1000, 1)})
    return response


@app.exception_handler(OperationalError)
async def db_unavailable(_: Request, exc: OperationalError):
    log.error("database unavailable: %s", exc.orig)
    return JSONResponse({"detail": [{"loc": ["database"], "msg": "Database unavailable", "type": "db_unavailable"}]}, status_code=503)


app.include_router(meta.public, prefix="/v1")
for r in (operations.router, routes.router, fleet.router, business.router, ml.router, meta.router):
    app.include_router(r, prefix="/v1", dependencies=[Depends(require_token)])


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/", include_in_schema=False)
def root():
    return {"name": "VOLTERRA API", "docs": "/docs", "health": "/v1/health"}
