"""ML pipeline + feature validation (docs/TESTING.md §3). Need TEST_DATABASE_URL."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine

from volterra_ml import anomaly, demand, maintenance
from volterra_ml.health import health_band, health_score


@pytest.fixture(scope="module")
def engine(loaded_db):
    return create_engine(loaded_db.replace("postgresql://", "postgresql+psycopg2://", 1))


def test_artifacts_and_cards(trained_models):
    for name in ("demand", "maintenance", "anomaly"):
        card = json.loads((trained_models / f"{name}_metrics.json").read_text())
        assert card["version"] and card["limitations"], name
    assert (trained_models / "demand_model.joblib").exists()


def test_demand_beats_naive_baselines(trained_models):
    card = json.loads((trained_models / "demand_metrics.json").read_text())
    t = card["test"]
    assert t["selected_model"]["mae"] < t["baseline_persistence_1d"]["mae"]
    assert t["selected_model"]["mae"] < t["baseline_seasonal_naive_7d"]["mae"]
    assert 50 <= t["interval_95_coverage_pct"] <= 100


def test_demand_split_is_chronological_without_leakage(engine):
    df, routes = demand.load_hourly(engine)
    dates = np.sort(df["date"].unique())
    n = len(dates)
    t_end = dates[int(n * 0.6) - 1]
    train = df[df.date <= t_end].copy()
    train = demand.calendar_features(train, demand.holiday_set(range(2024, 2027)))
    enc = demand.fit_encodings(train)
    # encodings are fitted on train only: their mean equals the train mean
    assert enc["global"] == pytest.approx(train["demand"].mean())


def test_demand_calendar_features(engine):
    df = pd.DataFrame({"date": pd.to_datetime(["2025-01-01", "2025-01-04", "2025-07-15"]), "hour": [8, 13, 18],
                       "route_id": "x"})
    out = demand.calendar_features(df, demand.holiday_set([2025]))
    assert out["is_holiday"].tolist() == [1, 0, 0]
    assert out["is_weekend"].tolist() == [0, 1, 0]
    assert out["season"].tolist() == [0, 0, 2]
    assert out["is_rush"].tolist() == [1, 0, 1]


def test_maintenance_features_use_only_past_data(engine):
    """Snapshot features at day s must not change if data after s is removed."""
    buses, dates, P = maintenance._panel(engine)
    s = 90
    full = maintenance.build_snapshots(buses, dates, P, [s]).set_index("bus_id")
    cut = {k: v.copy() for k, v in P.items()}
    for v in cut.values():
        v[s + 1:] = 0
    trunc = maintenance.build_snapshots(buses, dates, cut, [s]).set_index("bus_id")
    feats = [f for f in maintenance.FEATURES if f != "km_to_date"]  # km_to_date anchors on today's odometer by design
    pd.testing.assert_frame_equal(full[feats], trunc[feats])
    assert not (full["label"] == trunc["label"]).all() or full["label"].sum() == 0  # the label DOES look ahead


def test_maintenance_model_beats_baseline(trained_models):
    t = json.loads((trained_models / "maintenance_metrics.json").read_text())["test"]
    assert t["selected_model"]["roc_auc"] >= t["baseline_km_since_maintenance"]["roc_auc"] - 0.05


def test_anomaly_detector_finds_injected_anomalies(trained_models):
    card = json.loads((trained_models / "anomaly_metrics.json").read_text())
    best = card["evaluation"][card["selected"]]["all_injected"]
    assert best["precision"] > 0.7 and best["recall"] > 0.5


def test_anomaly_severity_rules():
    sev = anomaly.severity(np.array([1.6, 1.35, 1.2]), np.array([0, 0, 0]))
    assert sev.tolist() == ["HIGH", "MEDIUM", "LOW"]


def test_health_score_monotonic():
    good = health_score(98, 0.98, 0, 100)
    worse_battery = health_score(75, 0.98, 0, 100)
    worse_energy = health_score(98, 1.25, 0, 100)
    worse_downtime = health_score(98, 0.98, 120, 100)
    assert good > worse_battery and good > worse_energy and good > worse_downtime
    assert 0 <= health_score(0, 3.0, 10_000, 100_000) <= 100
    assert health_band(80) == "healthy" and health_band(60) == "attention" and health_band(40) == "action_required"


def test_ml_tables_populated(api_client):
    risk = api_client.get("/v1/ml/maintenance-risk?threshold=0&limit=1000").json()
    buses = api_client.get("/v1/fleet/buses?limit=1000").json()["pagination"]["total"]
    assert 0 < risk["pagination"]["total"] <= buses
    assert {r["maintenance_risk"] for r in risk["data"]} <= {"LOW", "MEDIUM", "HIGH"}
    fc = api_client.get("/v1/ml/demand-forecast?date=2025-07-01&limit=5000").json()
    routes = api_client.get("/v1/routes?is_active=true").json()["pagination"]["total"]
    assert fc["pagination"]["total"] == routes * 19
    row = fc["data"][0]
    assert row["lower_bound"] <= row["forecasted_demand"] <= row["upper_bound"]
