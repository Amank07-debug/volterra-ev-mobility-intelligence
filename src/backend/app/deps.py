"""Shared request dependencies: auth, filters, pagination, response envelopes."""
from __future__ import annotations

import datetime as dt
import hmac
from dataclasses import dataclass, field
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Query, status

from .config import get_settings
from .db import fetch_one


# --------------------------------------------------------------------------- auth
def require_token(authorization: str | None = Header(default=None)) -> None:
    s = get_settings()
    if not s.auth_enabled:
        return
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(token, s.api_token_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=[{"loc": ["header", "authorization"], "msg": "Missing or invalid bearer token", "type": "auth"}],
            headers={"WWW-Authenticate": "Bearer"},
        )


# --------------------------------------------------------------------------- data range
def data_range() -> tuple[dt.date, dt.date]:
    r = fetch_one(
        "SELECT MIN(d.full_date) AS lo, MAX(d.full_date) AS hi FROM dim_date d "
        "WHERE EXISTS (SELECT 1 FROM fact_trips t WHERE t.date_id = d.date_id)"
    )
    if not r or r["lo"] is None:
        today = dt.date.today()
        return today, today
    return dt.date.fromisoformat(r["lo"]), dt.date.fromisoformat(r["hi"])


def date_id(d: dt.date) -> int:
    return d.year * 10000 + d.month * 100 + d.day


# --------------------------------------------------------------------------- filters
@dataclass
class Filters:
    start_date: dt.date
    end_date: dt.date
    route_id: UUID | None = None
    depot_id: UUID | None = None
    bus_id: UUID | None = None
    explicit_dates: bool = False
    _extra: dict = field(default_factory=dict)

    @property
    def params(self) -> dict:
        p = {"start_id": date_id(self.start_date), "end_id": date_id(self.end_date)}
        for k in ("route_id", "depot_id", "bus_id"):
            v = getattr(self, k)
            if v is not None:
                p[k] = str(v)
        return p

    def where(self, alias: str, *, route: bool = True, depot: bool = True, bus: bool = True) -> str:
        """WHERE fragment for a fact table alias (bound parameters only)."""
        parts = [f"{alias}.date_id BETWEEN :start_id AND :end_id"]
        if route and self.route_id is not None:
            parts.append(f"{alias}.route_id = CAST(:route_id AS uuid)")
        if depot and self.depot_id is not None:
            parts.append(f"{alias}.depot_id = CAST(:depot_id AS uuid)")
        if bus and self.bus_id is not None:
            parts.append(f"{alias}.bus_id = CAST(:bus_id AS uuid)")
        return " AND ".join(parts)

    def previous(self) -> "Filters":
        """Same-length window immediately before this one (for period-over-period deltas)."""
        days = (self.end_date - self.start_date).days + 1
        end = self.start_date - dt.timedelta(days=1)
        return Filters(end - dt.timedelta(days=days - 1), end, self.route_id, self.depot_id, self.bus_id, True)

    def describe(self) -> str:
        return f"{self.start_date.isoformat()} to {self.end_date.isoformat()}"


def get_filters(
    start_date: dt.date | None = Query(None, description="ISO date, inclusive. Defaults to first date with data."),
    end_date: dt.date | None = Query(None, description="ISO date, inclusive. Defaults to last date with data."),
    route_id: UUID | None = Query(None),
    depot_id: UUID | None = Query(None),
    bus_id: UUID | None = Query(None),
) -> Filters:
    lo, hi = data_range()
    s, e = start_date or lo, end_date or hi
    if s > e:
        raise HTTPException(
            status_code=422,
            detail=[{"loc": ["query", "start_date"], "msg": "start_date must be on or before end_date", "type": "value_error"}],
        )
    return Filters(s, e, route_id, depot_id, bus_id, explicit_dates=bool(start_date or end_date))


@dataclass
class Page:
    limit: int
    offset: int


def paging(default_limit: int = 100, max_limit: int = 1000):
    def dep(
        limit: int = Query(default_limit, ge=1, le=max_limit),
        offset: int = Query(0, ge=0),
    ) -> Page:
        return Page(limit, offset)

    return dep


# --------------------------------------------------------------------------- envelopes
def envelope(data, pagination: dict | None = None, **meta) -> dict:
    out = {"data": data, "pagination": pagination}
    if meta:
        out["meta"] = meta
    return out


def paginated(rows: list[dict], page: Page, total: int, **meta) -> dict:
    return envelope(rows, {"limit": page.limit, "offset": page.offset, "total": total}, **meta)


def not_found(what: str, ident) -> HTTPException:
    return HTTPException(status_code=404, detail=[{"loc": ["path", what], "msg": f"{what} {ident} not found", "type": "not_found"}])


FiltersDep = Depends(get_filters)


def get_period(
    start_date: dt.date | None = Query(None, description="ISO date, inclusive"),
    end_date: dt.date | None = Query(None, description="ISO date, inclusive"),
) -> Filters:
    """Dates-only filters for detail endpoints whose path already names the entity."""
    return get_filters(start_date, end_date, None, None, None)


PeriodDep = Depends(get_period)
