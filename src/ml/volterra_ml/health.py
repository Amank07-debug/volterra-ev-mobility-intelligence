"""Composite bus health score (0-100), shared by the API and the ML pipeline.

It is a transparent, rule-based summary for operators, not a causal model
(docs/ML.md, "Health Score is a composite metric"). Higher = healthier.
"""
from __future__ import annotations


def health_score(
    battery_health: float,
    energy_ratio: float | None,
    downtime_hours_90d: float,
    km_since_maintenance: float,
) -> int:
    """
    battery_health        dim_bus.battery_health (0-100)
    energy_ratio          bus energy/km over the last 30 days / fleet average for the same bus type
    downtime_hours_90d    SUM(hours_downtime) of maintenance events in the last 90 days
    km_since_maintenance  km driven since the most recent maintenance event
    """
    score = 100.0
    score -= max(0.0, 100.0 - float(battery_health)) * 0.8
    if energy_ratio is not None:
        score -= min(20.0, max(0.0, float(energy_ratio) - 1.0) * 100 * 0.6)
    score -= min(15.0, float(downtime_hours_90d) / 10.0)
    score -= min(10.0, float(km_since_maintenance) / 1000.0)
    return int(round(max(0.0, min(100.0, score))))


def health_band(score: int) -> str:
    """green / yellow / red as used by the Fleet UI (docs/UI_UX.md)."""
    if score >= 75:
        return "healthy"
    if score >= 55:
        return "attention"
    return "action_required"
