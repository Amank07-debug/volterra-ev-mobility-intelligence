"""Database access: one pooled SQLAlchemy engine, parameterised text() queries only.

Every query goes through fetch_all/fetch_one with bound parameters; no user
input is ever interpolated into SQL text (docs/ARCHITECTURE.md principle 4).
Results are cached for CACHE_TTL_SECONDS because the warehouse only changes on
a batch load (POST-load the cache simply expires).
"""
from __future__ import annotations

import datetime as dt
import decimal
import threading
import time
import uuid
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import get_settings

_engine: Engine | None = None
_lock = threading.Lock()
_cache: dict[tuple, tuple[float, list[dict]]] = {}
_CACHE_MAX = 2048


def sqlalchemy_url(url: str) -> str:
    """Pin the psycopg2 driver (SQLAlchemy 2.1 defaults plain postgresql:// to psycopg 3)."""
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    return url


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        with _lock:
            if _engine is None:
                _engine = create_engine(
                    sqlalchemy_url(get_settings().database_url), pool_size=5, max_overflow=10, pool_pre_ping=True, future=True
                )
    return _engine


def reset_engine() -> None:
    """Dispose the engine and clear the cache (tests / after a reload)."""
    global _engine
    with _lock:
        if _engine is not None:
            _engine.dispose()
        _engine = None
        _cache.clear()


def _clean(v: Any) -> Any:
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, uuid.UUID):
        return str(v)
    return v


def fetch_all(sql: str, **params: Any) -> list[dict]:
    ttl = get_settings().cache_ttl_seconds
    key = (sql, tuple(sorted((k, str(v)) for k, v in params.items())))
    now = time.monotonic()
    if ttl > 0:
        hit = _cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    with get_engine().connect() as conn:
        rows = [{k: _clean(v) for k, v in r._mapping.items()} for r in conn.execute(text(sql), params)]
    if ttl > 0:
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[key] = (now, rows)
    return rows


def fetch_one(sql: str, **params: Any) -> dict | None:
    rows = fetch_all(sql, **params)
    return rows[0] if rows else None


def ping() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
