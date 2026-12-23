"""Ask VOLTERRA - grounded AI Analyst (ADR-008).

Pipeline:  question -> plan -> validated plan -> vetted SQL -> rows -> answer + evidence

* The plan is a small JSON object (intent, metric, dimension, period, ...).
  It comes from Claude (structured output) when ANTHROPIC_API_KEY is set, else
  from a deterministic rule-based parser. Either way it is validated against
  whitelists before use.
* The model never writes SQL and never writes the numbers: SQL is assembled
  from the KPI fragments in kpis.py, and the answer sentence is rendered from
  the returned rows. Every answer carries its evidence (metric, value, source
  table/column, date range) and the exact query executed.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import re
from dataclasses import dataclass, field

from . import kpis
from .config import get_settings
from .db import fetch_all, fetch_one
from .deps import data_range, date_id

log = logging.getLogger("volterra.analyst")

# --------------------------------------------------------------------------- catalog
METRICS = {  # metric key -> (fact table alias, FROM clause)
    "total_revenue": "t", "total_trips": "t", "completed_trips": "t", "total_passengers": "t", "avg_occupancy": "t",
    "delay_rate_pct": "t", "on_time_rate_pct": "t", "avg_delay_minutes": "t", "delayed_trips": "t", "cancelled_trips": "t",
    "total_operating_cost": "t", "contribution": "t", "profitability_pct": "t", "revenue_per_km": "t", "cost_per_km": "t",
    "total_km": "t",
    "avg_energy_per_km": "e", "total_energy_kwh": "e", "total_charging_sessions": "e", "energy_charged_kwh": "e",
    "total_bookings": "b", "cancellation_rate_pct": "b", "avg_booking_value": "b", "cancelled_bookings": "b",
    "maintenance_events": "m", "downtime_hours": "m", "maintenance_cost": "m",
}
FROM = {"t": "fact_trips t", "e": "fact_energy e", "b": "fact_bookings b", "m": "fact_maintenance m"}
DIMENSIONS = {
    # dimension -> {alias: (join clause, label expr, group expr)}
    "route": {
        "t": ("JOIN dim_route r ON r.route_id = t.route_id", "r.route_code || ' ' || r.route_name"),
        "b": ("JOIN dim_route r ON r.route_id = b.route_id", "r.route_code || ' ' || r.route_name"),
        "e": ("JOIN fact_trips tt ON tt.trip_id = e.trip_id JOIN dim_route r ON r.route_id = tt.route_id", "r.route_code || ' ' || r.route_name"),
    },
    "bus": {
        "t": ("JOIN dim_bus bus ON bus.bus_id = t.bus_id", "bus.bus_code"),
        "e": ("JOIN dim_bus bus ON bus.bus_id = e.bus_id", "bus.bus_code"),
        "b": ("JOIN dim_bus bus ON bus.bus_id = b.bus_id", "bus.bus_code"),
        "m": ("JOIN dim_bus bus ON bus.bus_id = m.bus_id", "bus.bus_code"),
    },
    "bus_type": {
        "t": ("JOIN dim_bus bus ON bus.bus_id = t.bus_id", "bus.bus_type"),
        "e": ("JOIN dim_bus bus ON bus.bus_id = e.bus_id", "bus.bus_type"),
        "m": ("JOIN dim_bus bus ON bus.bus_id = m.bus_id", "bus.bus_type"),
    },
    "depot": {
        "t": ("JOIN dim_depot dp ON dp.depot_id = t.depot_id", "dp.depot_name"),
        "b": ("JOIN dim_depot dp ON dp.depot_id = b.depot_id", "dp.depot_name"),
        "e": ("JOIN dim_bus bus ON bus.bus_id = e.bus_id JOIN dim_depot dp ON dp.depot_id = bus.depot_id", "dp.depot_name"),
        "m": ("JOIN dim_bus bus ON bus.bus_id = m.bus_id JOIN dim_depot dp ON dp.depot_id = bus.depot_id", "dp.depot_name"),
    },
    "hour": {a: (f"JOIN dim_time tm ON tm.time_id = {a}.time_id", "LPAD(tm.hour::text, 2, '0') || CHR(58) || '00'") for a in ("t", "e", "b")},
    "day_of_week": {a: (f"JOIN dim_date dd ON dd.date_id = {a}.date_id", "dd.day_of_week") for a in ("t", "e", "b", "m")},
    "month": {a: (f"JOIN dim_date dd ON dd.date_id = {a}.date_id", "to_char(dd.full_date, 'YYYY-MM')") for a in ("t", "e", "b", "m")},
    "payment_method": {"b": ("", "b.payment_method")},
    "issue_type": {"m": ("", "m.issue_type")},
}
INTENTS = ("metric_total", "rank", "trend", "entity_summary", "battery_below", "maintenance_risk", "energy_anomalies", "unsupported")

SUGGESTIONS = [
    "What was the total revenue last week?",
    "Which route has the highest delay rate?",
    "Show me buses with battery health below 80%",
    "Which buses are most likely to need maintenance?",
    "What is the average occupancy by hour?",
    "Which depot has the most trips this month?",
    "How has revenue trended by month?",
    "Which bus type is the most energy efficient?",
    "Show recent energy anomalies",
    "What is the booking cancellation rate last 30 days?",
]


@dataclass
class Plan:
    intent: str
    metric: str | None = None
    dimension: str | None = None
    order: str = "desc"
    limit: int = 5
    start_date: dt.date | None = None
    end_date: dt.date | None = None
    period_label: str = "the full data range"
    threshold: float | None = None
    route_code: str | None = None
    bus_code: str | None = None
    interpreter: str = "rules"
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- rule-based parser
METRIC_WORDS = [
    (r"cancell?ation rate|cancell?ed bookings?", "cancellation_rate_pct"),
    (r"cancell?ed trips?|cancell?ations?", "cancelled_trips"),
    (r"on[- ]time|reliab|punctual", "on_time_rate_pct"),
    (r"delay rate|delayed|delays?|late", "delay_rate_pct"),
    (r"average delay|avg delay|delay minutes", "avg_delay_minutes"),
    (r"profitab|margin", "profitability_pct"),
    (r"contribution|profit", "contribution"),
    (r"revenue per km|revenue/km", "revenue_per_km"),
    (r"cost per km|cost/km", "cost_per_km"),
    (r"maintenance cost|repair cost", "maintenance_cost"),
    (r"downtime", "downtime_hours"),
    (r"maintenance events?|breakdowns?|repairs?", "maintenance_events"),
    (r"operating cost|costs?|expenses?", "total_operating_cost"),
    (r"energy per km|energy/km|efficien|kwh/km|consumption", "avg_energy_per_km"),
    (r"charging sessions?|charges", "total_charging_sessions"),
    (r"energy|kwh|electricity", "total_energy_kwh"),
    (r"booking value|average fare|avg fare|ticket value", "avg_booking_value"),
    (r"bookings?|tickets?", "total_bookings"),
    (r"occupancy|load factor|full", "avg_occupancy"),
    (r"passengers?|riders?|ridership", "total_passengers"),
    (r"kilomet|km|distance|mileage", "total_km"),
    (r"revenue|sales|income|earn", "total_revenue"),
    (r"trips?|journeys?|services", "total_trips"),
]
DIM_WORDS = [
    (r"bus types?|models?|manufacturer", "bus_type"),
    (r"by hour|per hour|hour of (the )?day|hourly|what time|which hour", "hour"),
    (r"day of (the )?week|weekday|which day|by day", "day_of_week"),
    (r"by month|per month|monthly|which month", "month"),
    (r"payment", "payment_method"),
    (r"issue type|type of (issue|fault)|kind of (issue|fault)", "issue_type"),
    (r"depots?|garages?", "depot"),
    (r"routes?|lines?", "route"),
    (r"\bbus(es)?\b|vehicles?", "bus"),
]


def _period(q: str, lo: dt.date, hi: dt.date) -> tuple[dt.date | None, dt.date | None, str]:
    q = q.lower()
    if m := re.search(r"(?:in|during|for) (20\d\d)", q):
        y = int(m.group(1))
        return max(lo, dt.date(y, 1, 1)), min(hi, dt.date(y, 12, 31)), str(y)
    if m := re.search(r"\bq([1-4])(?: (20\d\d))?", q):
        qn, y = int(m.group(1)), int(m.group(2) or hi.year)
        s = dt.date(y, 3 * qn - 2, 1)
        e = (dt.date(y, 3 * qn, 28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
        return max(lo, s), min(hi, e), f"Q{qn} {y}"
    if m := re.search(r"last (\d+) (day|week|month)s?", q):
        n, unit = int(m.group(1)), m.group(2)
        days = n * {"day": 1, "week": 7, "month": 30}[unit]
        return hi - dt.timedelta(days=days - 1), hi, f"the last {n} {unit}s"
    if "yesterday" in q or "last day" in q:
        return hi, hi, "the latest day"
    if "last week" in q or "past week" in q:
        return hi - dt.timedelta(days=6), hi, "the last 7 days of data"
    if "this week" in q:
        return hi - dt.timedelta(days=hi.weekday()), hi, "this week"
    if "last month" in q or "past month" in q:
        first = hi.replace(day=1)
        e = first - dt.timedelta(days=1)
        return e.replace(day=1), e, e.strftime("%B %Y")
    if "this month" in q:
        return hi.replace(day=1), hi, hi.strftime("%B %Y")
    if "last year" in q:
        y = hi.year - 1
        return max(lo, dt.date(y, 1, 1)), dt.date(y, 12, 31), str(y)
    if "this year" in q or "ytd" in q or "year to date" in q:
        return dt.date(hi.year, 1, 1), hi, f"{hi.year} year to date"
    return None, None, "the full data range"


def parse_rules(question: str) -> Plan:
    q = question.lower().strip()
    lo, hi = data_range()
    s, e, label = _period(q, lo, hi)
    bus = re.search(r"\bev-?(\d{1,4})\b", q)
    route = re.search(r"\br-?(\d{1,4})\b", q)
    base = dict(start_date=s, end_date=e, period_label=label,
                bus_code=f"EV-{int(bus.group(1)):03d}" if bus else None,
                route_code=f"R-{int(route.group(1)):03d}" if route else None)

    if "battery" in q and re.search(r"below|under|less than|<|lower than|weak|low", q):
        m = re.search(r"(\d{2,3}(?:\.\d+)?)\s*%?", q)
        return Plan("battery_below", threshold=float(m.group(1)) if m else 80.0, **base)
    if re.search(r"anomal|abnormal|unusual energy|spike", q):
        return Plan("energy_anomalies", limit=10, **base)
    if re.search(r"maintenance risk|at risk|likely to (need|fail|break)|need maintenance|predict.*(maintenance|failure)|health score", q):
        return Plan("maintenance_risk", limit=10, **base)

    metric = next((m for pat, m in METRIC_WORDS if re.search(pat, q)), None)
    dim = next((d for pat, d in DIM_WORDS if re.search(pat, q)), None)
    if metric is None or (re.search(r"how is|how's|perform|doing|overview|summary|summari[sz]e|tell me about", q)
                          and (base["bus_code"] or base["route_code"])):
        if base["bus_code"] or base["route_code"]:
            return Plan("entity_summary", **base)
        return Plan("unsupported", **base)
    if re.search(r"trend|over time|by month|monthly|each month|per month|growth", q) and dim in (None, "month"):
        return Plan("trend", metric=metric, dimension="month", **base)
    ranking = re.search(r"highest|most|top|best|largest|biggest|lowest|least|worst|fewest|smallest|which|rank|compare|by ", q)
    if dim and ranking and not (dim in ("route", "bus") and (base["route_code"] or base["bus_code"])):
        asc = bool(re.search(r"lowest|least|worst|fewest|smallest|bottom", q))
        # "worst" for good-is-high metrics means ascending; for delay/cost it means descending
        if re.search(r"worst", q) and metric in ("delay_rate_pct", "avg_delay_minutes", "cancellation_rate_pct", "cost_per_km",
                                                 "avg_energy_per_km", "downtime_hours", "maintenance_cost", "cancelled_trips"):
            asc = False
        if re.search(r"(most|best|more) (energy[- ])?efficien|least energy|lowest energy", q) and metric == "avg_energy_per_km":
            asc = True
        n = re.search(r"top (\d+)|(\d+) (?:best|worst|highest|lowest)", q)
        limit = int(next(g for g in n.groups() if g)) if n else (24 if dim == "hour" else 7 if dim == "day_of_week" else 5)
        return Plan("rank", metric=metric, dimension=dim, order="asc" if asc else "desc", limit=min(limit, 30), **base)
    return Plan("metric_total", metric=metric, **base)


# --------------------------------------------------------------------------- LLM interpreter
PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": list(INTENTS)},
        "metric": {"type": ["string", "null"], "enum": [*METRICS.keys(), None]},
        "dimension": {"type": ["string", "null"], "enum": [*DIMENSIONS.keys(), None]},
        "order": {"type": "string", "enum": ["asc", "desc"]},
        "limit": {"type": "integer"},
        "start_date": {"type": ["string", "null"], "description": "YYYY-MM-DD or null for the full range"},
        "end_date": {"type": ["string", "null"]},
        "period_label": {"type": "string"},
        "threshold": {"type": ["number", "null"]},
        "route_code": {"type": ["string", "null"], "description": "e.g. R-007"},
        "bus_code": {"type": ["string", "null"], "description": "e.g. EV-042"},
    },
    "required": ["intent", "metric", "dimension", "order", "limit", "start_date", "end_date", "period_label",
                 "threshold", "route_code", "bus_code"],
    "additionalProperties": False,
}


def _system_prompt(lo: dt.date, hi: dt.date) -> str:
    metrics = "\n".join(f"- {k}: {kpis.KPIS[k].label} ({kpis.KPIS[k].unit}) = {kpis.KPIS[k].definition}" for k in METRICS)
    dims = ", ".join(DIMENSIONS)
    return f"""You translate questions about VOLTERRA, an electric-bus operator, into a query plan for an analytics engine.
You never answer the question yourself and never invent numbers: you only fill in the plan.

Data covers {lo.isoformat()} to {hi.isoformat()}. Interpret relative dates ("last week", "this month") against {hi.isoformat()},
the latest date with data, not today's calendar date. Clamp dates to the data range.

Intents:
- metric_total: one KPI over a period (optionally for one route_code or bus_code).
- rank: a KPI broken down by a dimension, ordered (order=desc for highest/most, asc for lowest/least; for "most efficient"
  energy per km use asc). limit = how many rows (default 5; 24 for hours; 7 for days of week).
- trend: a KPI by month over the period (dimension="month").
- battery_below: buses whose battery health is below threshold (percent; default 80).
- maintenance_risk: buses ranked by predicted 30-day maintenance probability.
- energy_anomalies: recent abnormal energy-per-km readings.
- entity_summary: a general "how is X doing" question about one bus_code or route_code (no single metric).
- unsupported: anything the metrics below cannot answer (say so via intent; do not force a metric).

Metrics (key: label = definition):
{metrics}

Dimensions: {dims}. Not every metric works with every dimension: energy metrics cannot use payment_method or issue_type;
maintenance metrics only work with bus, bus_type, depot, day_of_week, month, issue_type; booking metrics cannot use bus_type or issue_type.
Route codes look like R-007, bus codes like EV-042 (zero-padded to 3 digits).
period_label is a short human phrase for the period, e.g. "the last 7 days of data" or "2025"."""


def parse_llm(question: str) -> Plan | None:
    s = get_settings()
    if not s.anthropic_api_key:
        return None
    try:
        import anthropic

        lo, hi = data_range()
        client = anthropic.Anthropic(api_key=s.anthropic_api_key, timeout=30.0, max_retries=1)
        resp = client.beta.messages.create(
            model=s.ai_analyst_model,
            max_tokens=2048,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": PLAN_SCHEMA}},
            system=[{"type": "text", "text": _system_prompt(lo, hi), "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": question}],
        )
        if resp.stop_reason != "end_turn":
            log.warning("analyst LLM stopped with %s; falling back to rules", resp.stop_reason)
            return None
        text = next(b.text for b in reversed(resp.content) if b.type == "text")
        raw = json.loads(text)
        plan = Plan(
            intent=raw["intent"], metric=raw.get("metric"), dimension=raw.get("dimension"), order=raw.get("order", "desc"),
            limit=int(raw.get("limit") or 5), threshold=raw.get("threshold"), route_code=raw.get("route_code"),
            bus_code=raw.get("bus_code"), period_label=raw.get("period_label") or "the selected period", interpreter="claude",
        )
        for k in ("start_date", "end_date"):
            if raw.get(k):
                setattr(plan, k, dt.date.fromisoformat(raw[k]))
        return plan
    except Exception as exc:  # network, auth, schema - never fail the request because of the interpreter
        log.warning("analyst LLM unavailable (%s); falling back to rules", type(exc).__name__)
        return None


# --------------------------------------------------------------------------- validation + execution
def validate(plan: Plan) -> Plan:
    lo, hi = data_range()
    if plan.intent not in INTENTS:
        plan.intent = "unsupported"
    if plan.metric is not None and plan.metric not in METRICS:
        plan.intent, plan.metric = "unsupported", None
    if plan.intent in ("metric_total", "rank", "trend") and not plan.metric:
        plan.intent = "unsupported"
    if plan.dimension is not None and plan.dimension not in DIMENSIONS:
        plan.dimension = None
    if plan.intent == "rank" and (not plan.dimension or METRICS[plan.metric] not in DIMENSIONS[plan.dimension]):
        plan.notes.append(f"{plan.metric} cannot be broken down by {plan.dimension}; showing the total instead")
        plan.intent = "metric_total"
    if plan.intent == "trend":
        plan.dimension = "month"
    plan.order = "asc" if plan.order == "asc" else "desc"
    plan.limit = max(1, min(int(plan.limit or 5), 50))
    s, e = plan.start_date or lo, plan.end_date or hi
    s, e = max(lo, min(s, hi)), max(lo, min(e, hi))
    if s > e:
        s, e = e, s
    plan.start_date, plan.end_date = s, e
    for attr, pat in (("bus_code", r"^EV-\d{3,4}$"), ("route_code", r"^R-\d{3,4}$")):
        v = getattr(plan, attr)
        if v and not re.match(pat, v.upper()):
            setattr(plan, attr, None)
        elif v:
            setattr(plan, attr, v.upper())
    return plan


def _where(alias: str, plan: Plan, params: dict) -> tuple[str, str]:
    """Returns (extra joins, where clause) for period + optional entity filter."""
    params["start_id"], params["end_id"] = date_id(plan.start_date), date_id(plan.end_date)
    joins, cond = [], [f"{alias}.date_id BETWEEN :start_id AND :end_id"]
    if plan.bus_code:
        bus_col = {"t": "t.bus_id", "e": "e.bus_id", "b": "b.bus_id", "m": "m.bus_id"}[alias]
        cond.append(f"{bus_col} = (SELECT bus_id FROM dim_bus WHERE bus_code = :bus_code)")
        params["bus_code"] = plan.bus_code
    if plan.route_code and alias in ("t", "b"):
        cond.append(f"{alias}.route_id = (SELECT route_id FROM dim_route WHERE route_code = :route_code)")
        params["route_code"] = plan.route_code
    elif plan.route_code and alias == "e":
        joins.append("JOIN fact_trips tf ON tf.trip_id = e.trip_id")
        cond.append("tf.route_id = (SELECT route_id FROM dim_route WHERE route_code = :route_code)")
        params["route_code"] = plan.route_code
    return " ".join(joins), " AND ".join(cond)


def _render_sql(sql: str, params: dict) -> str:
    """Human-readable query with literals substituted (display only; execution uses bound params)."""
    out = sql
    for k, v in sorted(params.items(), key=lambda kv: -len(kv[0])):
        lit = str(v) if isinstance(v, (int, float)) else "'" + str(v).replace("'", "''") + "'"
        out = re.sub(rf":{k}\b", lit, out)
    return re.sub(r"\s+", " ", out).strip()


def _fmt(metric: str, v) -> str:
    if v is None:
        return "n/a"
    k = kpis.KPIS[metric]
    if k.unit == "$":
        return f"${v:,.2f}" if abs(v) < 1000 else f"${v:,.0f}"
    if k.unit == "%":
        return f"{v:.1f}%"
    if k.decimals == 0:
        return f"{v:,.0f} {k.unit}".strip()
    return f"{v:,.{min(k.decimals, 3)}f} {k.unit}".strip()


def _evidence(metric: str, value, plan: Plan, label: str | None = None) -> dict:
    k = kpis.KPIS[metric]
    return {"metric": metric, "label": label or k.label, "value": value, "unit": k.unit, "source_table": k.source_table,
            "source_column": k.source_column, "definition": k.definition,
            "date_range": f"{plan.start_date.isoformat()} to {plan.end_date.isoformat()}"}


def _scope(plan: Plan) -> str:
    who = f" for bus {plan.bus_code}" if plan.bus_code else f" on route {plan.route_code}" if plan.route_code else ""
    return f"{who} over {plan.period_label} ({plan.start_date:%d %b %Y} – {plan.end_date:%d %b %Y})"


def execute(plan: Plan) -> dict:
    p: dict = {}
    if plan.intent == "metric_total":
        a = METRICS[plan.metric]
        joins, where = _where(a, plan, p)
        sql = f"SELECT {kpis.select(plan.metric)} FROM {FROM[a]} {joins} WHERE {where}"
        val = kpis.round_row(fetch_one(sql, **p)).get(plan.metric)
        # previous equal-length period for context
        days = (plan.end_date - plan.start_date).days + 1
        prev = Plan(**{**plan.__dict__, "start_date": plan.start_date - dt.timedelta(days=days), "end_date": plan.start_date - dt.timedelta(days=1), "notes": []})
        lo, _ = data_range()
        change = None
        if prev.start_date >= lo and val is not None:
            pp: dict = {}
            pj, pw = _where(a, prev, pp)
            pv = kpis.round_row(fetch_one(f"SELECT {kpis.select(plan.metric)} FROM {FROM[a]} {pj} WHERE {pw}", **pp)).get(plan.metric)
            if pv:
                pct_metric = kpis.KPIS[plan.metric].unit == "%"
                change = round(val - pv, 1) if pct_metric else round((val - pv) / abs(pv) * 100, 1)
        label = kpis.KPIS[plan.metric].label
        answer = f"{label}{_scope(plan)} was {_fmt(plan.metric, val)}."
        if change is not None:
            unit = " percentage points" if kpis.KPIS[plan.metric].unit == "%" else "%"
            answer += f" That is {'up' if change >= 0 else 'down'} {abs(change):.1f}{unit} on the previous {days} days."
        ev = [_evidence(plan.metric, val, plan)]
        if change is not None:
            ev.append({"metric": f"{plan.metric}_change", "label": "Change vs previous period", "value": change,
                       "unit": "pp" if kpis.KPIS[plan.metric].unit == "%" else "%",
                       "source_table": kpis.KPIS[plan.metric].source_table, "source_column": kpis.KPIS[plan.metric].source_column,
                       "definition": "(current - previous) / previous x 100 over an equal-length preceding window",
                       "date_range": f"{prev.start_date.isoformat()} to {prev.end_date.isoformat()}"})
        return {"answer": answer, "evidence": ev, "rows": [{"metric": plan.metric, "value": val}],
                "sql": _render_sql(sql, p), "confidence": 0.95 if val is not None else 0.4}

    if plan.intent in ("rank", "trend"):
        a = METRICS[plan.metric]
        join, label_expr = DIMENSIONS[plan.dimension][a]
        joins, where = _where(a, plan, p)
        order_col = "label" if plan.intent == "trend" else plan.metric
        direction = "ASC" if plan.intent == "trend" or plan.order == "asc" else "DESC"
        limit = 60 if plan.intent == "trend" else plan.limit
        if plan.dimension in ("hour", "day_of_week") and plan.intent == "rank" and plan.limit >= (24 if plan.dimension == "hour" else 7):
            order_col, direction = ("MIN(tm.hour)" if plan.dimension == "hour" else "MIN(dd.day_of_week_num)"), "ASC"
        sql = (f"SELECT {label_expr} AS label, {kpis.select(plan.metric)} FROM {FROM[a]} {join} {joins} WHERE {where} "
               f"GROUP BY {label_expr} HAVING COUNT(*) > 0 ORDER BY {order_col} {direction} NULLS LAST LIMIT {int(limit)}")
        rows = [kpis.round_row(r) for r in fetch_all(sql, **p)]
        if not rows:
            return {"answer": f"No data found{_scope(plan)}.", "evidence": [], "rows": [], "sql": _render_sql(sql, p), "confidence": 0.3}
        lbl = kpis.KPIS[plan.metric].label
        if plan.intent == "trend":
            first, last = rows[0], rows[-1]
            peak = max(rows, key=lambda r: r[plan.metric] or 0)
            answer = (f"{lbl} by month{_scope(plan)}: from {_fmt(plan.metric, first[plan.metric])} in {first['label']} "
                      f"to {_fmt(plan.metric, last[plan.metric])} in {last['label']}; the peak was {peak['label']} "
                      f"at {_fmt(plan.metric, peak[plan.metric])}.")
        elif order_col.startswith("MIN("):
            peak = max(rows, key=lambda r: r[plan.metric] or 0)
            low = min(rows, key=lambda r: r[plan.metric] or 0)
            answer = (f"{lbl} by {plan.dimension.replace('_', ' ')}{_scope(plan)} peaks at {peak['label']} "
                      f"({_fmt(plan.metric, peak[plan.metric])}) and is lowest at {low['label']} ({_fmt(plan.metric, low[plan.metric])}).")
        else:
            top = rows[0]
            word = "lowest" if plan.order == "asc" else "highest"
            answer = f"{top['label']} has the {word} {lbl.lower()}{_scope(plan)}: {_fmt(plan.metric, top[plan.metric])}."
            if len(rows) > 1:
                answer += " Next: " + "; ".join(f"{r['label']} ({_fmt(plan.metric, r[plan.metric])})" for r in rows[1:4]) + "."
        ev = [_evidence(plan.metric, r[plan.metric], plan, f"{lbl} — {r['label']}") for r in rows[:10]]
        return {"answer": answer, "evidence": ev, "rows": rows, "sql": _render_sql(sql, p), "confidence": 0.9}

    if plan.intent == "entity_summary" and (plan.bus_code or plan.route_code):
        keys = (["total_trips", "total_km", "avg_occupancy", "on_time_rate_pct", "total_revenue"] if plan.bus_code
                else ["total_trips", "total_passengers", "avg_occupancy", "on_time_rate_pct", "total_revenue", "profitability_pct"])
        joins, where = _where("t", plan, p)
        sql = f"SELECT {kpis.select(*keys)} FROM fact_trips t {joins} WHERE {where}"
        row = kpis.round_row(fetch_one(sql, **p))
        extra = ""
        ev = [_evidence(k, row.get(k), plan) for k in keys]
        if plan.bus_code:
            ep: dict = {}
            ej, ew = _where("e", plan, ep)
            esql = f"SELECT {kpis.select('avg_energy_per_km')} FROM fact_energy e {ej} WHERE {ew}"
            epk = kpis.round_row(fetch_one(esql, **ep)).get("avg_energy_per_km")
            bus = fetch_one("SELECT bus.battery_health, bus.status, ml.probability, ml.risk_level FROM dim_bus bus "
                            "LEFT JOIN ml_maintenance_risk ml ON ml.bus_id = bus.bus_id WHERE bus.bus_code = :c", c=plan.bus_code)
            if bus is None:
                return {"answer": f"There is no bus {plan.bus_code} in the fleet.", "evidence": [], "rows": [], "sql": None, "confidence": 0.9}
            ev.append(_evidence("avg_energy_per_km", epk, plan))
            ev.append({"metric": "battery_health", "label": "Battery health", "value": bus["battery_health"], "unit": "%",
                       "source_table": "dim_bus", "source_column": "battery_health", "definition": "Current battery state of health",
                       "date_range": "current snapshot"})
            extra = f" Energy use {_fmt('avg_energy_per_km', epk)}, battery health {bus['battery_health']:.1f}%, status {bus['status']}"
            if bus["probability"] is not None:
                extra += f", 30-day maintenance risk {bus['probability'] * 100:.0f}% ({bus['risk_level']})"
                ev.append({"metric": "maintenance_risk_score", "label": "30-day maintenance probability", "value": bus["probability"],
                           "unit": "probability", "source_table": "ml_maintenance_risk", "source_column": "probability",
                           "definition": "Predictive maintenance model output (docs/ML.md, Model 2)", "date_range": "latest scoring"})
            extra += "."
            sql += f"; {esql}"
        if not row.get("total_trips"):
            return {"answer": f"No trips found{_scope(plan)}.", "evidence": ev, "rows": [row], "sql": _render_sql(sql, {**p, **(ep if plan.bus_code else {})}), "confidence": 0.6}
        parts = "; ".join(f"{kpis.KPIS[k].label}: {_fmt(k, row[k])}" for k in keys)
        answer = f"{'Bus ' + plan.bus_code if plan.bus_code else 'Route ' + plan.route_code}{_scope(plan).replace(' for bus ' + str(plan.bus_code), '').replace(' on route ' + str(plan.route_code), '')}: {parts}.{extra}"
        return {"answer": answer, "evidence": ev, "rows": [row], "sql": _render_sql(sql, {**p, **(ep if plan.bus_code else {})}), "confidence": 0.9}

    if plan.intent == "battery_below":
        th = float(plan.threshold if plan.threshold is not None else 80)
        p["th"] = th
        sql = ("SELECT bus.bus_code AS label, bus.bus_type, bus.status, bus.battery_health FROM dim_bus bus "
               "WHERE bus.battery_health < :th ORDER BY bus.battery_health ASC")
        rows = fetch_all(sql, **p)
        total = fetch_one("SELECT COUNT(*) AS n FROM dim_bus")["n"]
        if rows:
            answer = (f"{len(rows)} of {total} buses have battery health below {th:g}%. Lowest: "
                      + ", ".join(f"{r['label']} ({r['battery_health']:.1f}%)" for r in rows[:5]) + ".")
        else:
            answer = f"No bus has battery health below {th:g}% (fleet of {total})."
        ev = [{"metric": "buses_below_threshold", "label": f"Buses with battery health below {th:g}%", "value": len(rows),
               "unit": "buses", "source_table": "dim_bus", "source_column": "battery_health",
               "definition": f"COUNT(*) WHERE battery_health < {th:g} (of {total} buses)", "date_range": "current snapshot"}]
        ev += [{"metric": "battery_health", "label": f"Battery health — {r['label']}", "value": r["battery_health"], "unit": "%",
               "source_table": "dim_bus", "source_column": "battery_health", "definition": "Current battery state of health",
               "date_range": "current snapshot"} for r in rows[:10]]
        return {"answer": answer, "evidence": ev, "rows": rows, "sql": _render_sql(sql, p), "confidence": 0.98}

    if plan.intent == "maintenance_risk":
        p["lim"] = plan.limit
        sql = ("SELECT bus.bus_code AS label, ml.probability, ml.risk_level, ml.health_score, ml.top_factors, ml.as_of_date "
               "FROM ml_maintenance_risk ml JOIN dim_bus bus ON bus.bus_id = ml.bus_id ORDER BY ml.probability DESC LIMIT :lim")
        rows = fetch_all(sql, **p)
        if not rows:
            return {"answer": "Maintenance risk scores are not available yet (train the models with `python -m volterra_ml.train`).",
                    "evidence": [], "rows": [], "sql": _render_sql(sql, p), "confidence": 0.2}
        high = fetch_one("SELECT COUNT(*) AS n FROM ml_maintenance_risk WHERE risk_level = 'HIGH'")["n"]
        top = rows[0]
        factors = top["top_factors"] or []
        answer = (f"{high} buses are HIGH risk for maintenance in the next 30 days (as of {top['as_of_date']}). "
                  f"Highest: {top['label']} at {top['probability'] * 100:.0f}% (health score {top['health_score']})"
                  + (f" — {', '.join(factors[:2])}." if factors else ".")
                  + (" Then " + ", ".join(f"{r['label']} ({r['probability'] * 100:.0f}%)" for r in rows[1:4]) + "." if len(rows) > 1 else ""))
        ev = [{"metric": "maintenance_risk_score", "label": f"30-day maintenance probability — {r['label']}", "value": r["probability"],
               "unit": "probability", "source_table": "ml_maintenance_risk", "source_column": "probability",
               "definition": "Predictive maintenance model output (docs/ML.md, Model 2)", "date_range": f"as of {r['as_of_date']}"} for r in rows]
        return {"answer": answer, "evidence": ev, "rows": rows, "sql": _render_sql(sql, p), "confidence": 0.8}

    if plan.intent == "energy_anomalies":
        p.update(start_id=date_id(plan.start_date), end_id=date_id(plan.end_date), lim=plan.limit)
        bus_cond = ""
        if plan.bus_code:
            bus_cond = " AND bus.bus_code = :bus_code"
            p["bus_code"] = plan.bus_code
        sql = ("SELECT bus.bus_code AS label, d.full_date AS date, a.energy_per_km, a.expected_energy_per_km, a.anomaly_factor, a.severity "
               "FROM ml_energy_anomalies a JOIN dim_bus bus ON bus.bus_id = a.bus_id JOIN dim_date d ON d.date_id = a.date_id "
               f"WHERE a.date_id BETWEEN :start_id AND :end_id{bus_cond} ORDER BY d.full_date DESC, a.anomaly_factor DESC LIMIT :lim")
        rows = fetch_all(sql, **p)
        cnt_sql_p = {k: v for k, v in p.items() if k != "lim"}
        n = fetch_one("SELECT COUNT(*) AS n FROM ml_energy_anomalies a JOIN dim_bus bus ON bus.bus_id = a.bus_id "
                      f"WHERE a.date_id BETWEEN :start_id AND :end_id{bus_cond}", **cnt_sql_p)["n"]
        if not rows:
            return {"answer": f"No energy anomalies were flagged{_scope(plan)}.", "evidence": [], "rows": [], "sql": _render_sql(sql, p), "confidence": 0.7}
        r0 = rows[0]
        answer = (f"{n:,} anomalous energy readings were flagged{_scope(plan)}. Most recent: {r0['label']} on {r0['date']}, "
                  f"{(r0['anomaly_factor'] - 1) * 100:.1f}% above its expected energy/km "
                  f"({r0['energy_per_km']:.2f} vs {r0['expected_energy_per_km']:.2f} kWh/km, severity {r0['severity']}).")
        ev = [{"metric": "anomaly_severity", "label": f"{r['label']} {r['date']}", "value": r["anomaly_factor"], "unit": "x expected",
               "source_table": "ml_energy_anomalies", "source_column": "anomaly_factor",
               "definition": "actual / expected energy per km (docs/ML.md, Model 3)", "date_range": r["date"]} for r in rows]
        return {"answer": answer, "evidence": ev, "rows": rows, "sql": _render_sql(sql, p), "confidence": 0.85}

    return {"answer": "I can only answer questions about VOLTERRA's own data: trips, passengers, occupancy, delays, revenue, "
                      "costs, energy, bookings, customers' bookings, maintenance and the ML predictions. Try one of the suggested questions.",
            "evidence": [], "rows": [], "sql": None, "confidence": 0.0}


def answer(question: str, start: dt.date | None = None, end: dt.date | None = None) -> dict:
    plan = parse_llm(question) or parse_rules(question)
    if start or end:  # explicit context from the UI wins over phrases in the question
        plan.start_date, plan.end_date = start or plan.start_date, end or plan.end_date
        plan.period_label = "the selected period"
    plan = validate(plan)
    result = execute(plan)
    if plan.notes:
        result["answer"] += " (" + "; ".join(plan.notes) + ")"
    return {
        "question": question,
        "answer": result["answer"],
        "evidence": result["evidence"],
        "rows": result["rows"][:50],
        "confidence": result["confidence"],
        "query_executed": result["sql"],
        "interpretation": {
            "intent": plan.intent, "metric": plan.metric, "dimension": plan.dimension, "order": plan.order, "limit": plan.limit,
            "start_date": plan.start_date.isoformat(), "end_date": plan.end_date.isoformat(), "bus_code": plan.bus_code,
            "route_code": plan.route_code, "threshold": plan.threshold, "interpreter": plan.interpreter,
        },
    }
