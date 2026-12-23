"""Single source of truth for KPI formulas (docs/DATA_DICTIONARY.md).

Every endpoint, the AI Analyst and the evidence it cites build their SQL from
these fragments, so one KPI can never be computed two different ways. The
Power BI measures in src/powerbi/measures.dax mirror the same definitions.

Fragments assume these aliases: t = fact_trips, e = fact_energy,
b = fact_bookings, c = dim_customer, m = fact_maintenance, bus = dim_bus.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KPI:
    key: str
    label: str
    sql: str
    source_table: str
    source_column: str
    unit: str = ""
    definition: str = ""
    decimals: int = 2


_K = [
    # ---- operations (fact_trips)
    KPI("total_trips", "Total trips", "COUNT(*)", "fact_trips", "trip_id", "trips", "All trip instances in the period", 0),
    KPI("completed_trips", "Completed trips", "COUNT(*) FILTER (WHERE t.status = 'completed')", "fact_trips", "status", "trips",
        "Trips with status 'completed' (DATA_DICTIONARY 'trips')", 0),
    KPI("cancelled_trips", "Cancelled trips", "COUNT(*) FILTER (WHERE t.status = 'cancelled')", "fact_trips", "status", "trips", "Trips with status 'cancelled'", 0),
    KPI("total_passengers", "Passengers", "COALESCE(SUM(t.passengers_count), 0)", "fact_trips", "passengers_count", "passengers", "SUM(passengers_count)", 0),
    KPI("avg_occupancy", "Average occupancy", "AVG(t.occupancy_rate)", "fact_trips", "occupancy_rate", "%", "AVG(occupancy_rate)"),
    KPI("delayed_trips", "Delayed trips", "COUNT(*) FILTER (WHERE t.delay_minutes > 0)", "fact_trips", "delay_minutes", "trips", "COUNT(*) WHERE delay_minutes > 0", 0),
    KPI("delay_rate_pct", "Delay rate", "100.0 * COUNT(*) FILTER (WHERE t.delay_minutes > 0) / NULLIF(COUNT(*), 0)", "fact_trips", "delay_minutes", "%",
        "Delayed trips / all trips x 100"),
    KPI("on_time_rate_pct", "On-time rate (reliability)", "100.0 * COUNT(*) FILTER (WHERE t.delay_minutes = 0) / NULLIF(COUNT(*), 0)", "fact_trips",
        "delay_minutes", "%", "Trips with delay_minutes = 0 / all trips x 100"),
    KPI("avg_delay_minutes", "Average delay", "AVG(t.delay_minutes)", "fact_trips", "delay_minutes", "min", "AVG(delay_minutes)"),
    # ---- finance (fact_trips)
    KPI("total_revenue", "Revenue", "COALESCE(SUM(t.revenue), 0)", "fact_trips", "revenue", "$", "SUM(revenue)"),
    KPI("total_operating_cost", "Operating cost", "COALESCE(SUM(t.operating_cost), 0)", "fact_trips", "operating_cost", "$", "SUM(operating_cost)"),
    KPI("contribution", "Contribution", "COALESCE(SUM(t.revenue - t.operating_cost), 0)", "fact_trips", "revenue, operating_cost", "$", "SUM(revenue - operating_cost)"),
    KPI("profitability_pct", "Profitability", "100.0 * SUM(t.revenue - t.operating_cost) / NULLIF(SUM(t.revenue), 0)", "fact_trips",
        "revenue, operating_cost", "%", "Contribution / revenue x 100"),
    KPI("total_km", "Kilometres operated", "COALESCE(SUM(t.distance_km), 0)", "fact_trips", "distance_km", "km", "SUM(distance_km)", 0),
    KPI("revenue_per_km", "Revenue per km", "SUM(t.revenue) / NULLIF(SUM(t.distance_km), 0)", "fact_trips", "revenue, distance_km", "$/km", "SUM(revenue) / SUM(distance_km)"),
    KPI("cost_per_km", "Cost per km", "SUM(t.operating_cost) / NULLIF(SUM(t.distance_km), 0)", "fact_trips", "operating_cost, distance_km", "$/km",
        "SUM(operating_cost) / SUM(distance_km)"),
    # ---- energy (fact_energy; per-km metrics use discharge readings only)
    KPI("total_energy_kwh", "Energy consumed", "COALESCE(SUM(e.kwh_consumed) FILTER (WHERE e.charging_status = 'discharging'), 0)", "fact_energy",
        "kwh_consumed", "kWh", "SUM(kwh_consumed) of discharge readings", 0),
    KPI("avg_energy_per_km", "Energy per km", "AVG(e.energy_per_km) FILTER (WHERE e.charging_status = 'discharging')", "fact_energy", "energy_per_km",
        "kWh/km", "AVG(energy_per_km) of discharge readings", 3),
    KPI("total_charging_sessions", "Charging sessions", "COUNT(*) FILTER (WHERE e.charging_status = 'charging')", "fact_energy", "charging_status",
        "sessions", "Readings with charging_status = 'charging'", 0),
    KPI("energy_charged_kwh", "Energy charged", "COALESCE(SUM(e.kwh_consumed) FILTER (WHERE e.charging_status = 'charging'), 0)", "fact_energy",
        "kwh_consumed", "kWh", "SUM(kwh_consumed) of charging sessions (grid draw)", 0),
    KPI("avg_charging_duration_min", "Avg charging duration", "AVG(e.charging_duration_minutes) FILTER (WHERE e.charging_status = 'charging')",
        "fact_energy", "charging_duration_minutes", "min", "AVG(charging_duration_minutes)", 1),
    # ---- bookings (fact_bookings)
    KPI("total_bookings", "Bookings", "COUNT(*)", "fact_bookings", "booking_id", "bookings", "All booking transactions", 0),
    KPI("cancelled_bookings", "Cancelled bookings", "COUNT(*) FILTER (WHERE b.booking_status = 'cancelled')", "fact_bookings", "booking_status", "bookings",
        "COUNT(*) WHERE booking_status = 'cancelled' (DATA_DICTIONARY 'cancellations')", 0),
    KPI("cancellation_rate_pct", "Booking cancellation rate", "100.0 * COUNT(*) FILTER (WHERE b.booking_status = 'cancelled') / NULLIF(COUNT(*), 0)",
        "fact_bookings", "booking_status", "%", "Cancelled bookings / all bookings x 100"),
    KPI("avg_booking_value", "Average booking value", "AVG(b.booking_value)", "fact_bookings", "booking_value", "$", "AVG(booking_value)"),
    KPI("booking_revenue", "Booking value", "COALESCE(SUM(b.booking_value) FILTER (WHERE b.booking_status <> 'cancelled'), 0)", "fact_bookings",
        "booking_value", "$", "SUM(booking_value) of non-cancelled bookings"),
    # ---- maintenance
    KPI("maintenance_events", "Maintenance events", "COUNT(*)", "fact_maintenance", "maintenance_id", "events", "COUNT(*) FROM fact_maintenance", 0),
    KPI("downtime_hours", "Downtime", "COALESCE(SUM(m.hours_downtime), 0)", "fact_maintenance", "hours_downtime", "h", "SUM(hours_downtime)", 0),
    KPI("maintenance_cost", "Maintenance cost", "COALESCE(SUM(m.cost), 0)", "fact_maintenance", "cost", "$", "SUM(cost)"),
]
KPIS: dict[str, KPI] = {k.key: k for k in _K}


def select(*keys: str) -> str:
    """'expr AS key, ...' for the given KPI keys."""
    return ", ".join(f"{KPIS[k].sql} AS {k}" for k in keys)


def round_row(row: dict | None) -> dict:
    """Round KPI values to their documented precision; None stays None."""
    if not row:
        return {}
    out = {}
    for k, v in row.items():
        if isinstance(v, float) and k in KPIS:
            d = KPIS[k].decimals
            out[k] = int(round(v)) if d == 0 else round(v, d)
        elif isinstance(v, float):
            out[k] = round(v, 4)
        else:
            out[k] = v
    return out


def catalog() -> list[dict]:
    return [
        {"key": k.key, "label": k.label, "unit": k.unit, "definition": k.definition,
         "source_table": k.source_table, "source_column": k.source_column}
        for k in _K
    ]
