"""Model 3 - Energy anomaly detection (docs/ML.md).

Scope: discharge readings (one per running trip).
Expected energy/km = robust per-bus baseline x route factor x month factor
(medians, so anomalies barely move them). From the ratio actual/expected we
derive a robust z-score and a rolling-baseline z-score (previous 30 readings
of the same bus). Three detectors are compared against the generator's ground
truth (data/_truth): statistical threshold, rolling baseline, Isolation Forest.
The best F1 detector is used for production flags.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import f1_score, precision_score, recall_score

SEED = 42


def load_readings(engine) -> pd.DataFrame:
    df = pd.read_sql(
        """SELECT e.energy_id::text AS energy_id, e.trip_id::text AS trip_id, e.bus_id::text AS bus_id,
                  t.route_id::text AS route_id, e.date_id, e.time_id, e.energy_per_km::float AS epk,
                  t.occupancy_rate::float AS occupancy, d.month
           FROM fact_energy e JOIN fact_trips t ON t.trip_id = e.trip_id JOIN dim_date d ON d.date_id = e.date_id
           WHERE e.charging_status = 'discharging' AND e.energy_per_km > 0
           ORDER BY e.bus_id, e.date_id, e.time_id""",
        engine,
    )
    return df


def score(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    bus_med = df.groupby("bus_id")["epk"].transform("median")
    rel = df["epk"] / bus_med
    route_f = rel.groupby(df["route_id"]).transform("median")
    month_f = (rel / route_f).groupby(df["month"]).transform("median")
    occ_adj = 1 + 0.10 * (df["occupancy"] / 100 - (df["occupancy"] / 100).median())
    df["expected"] = bus_med * route_f * month_f * occ_adj
    df["ratio"] = df["epk"] / df["expected"]
    lr = np.log(df["ratio"])
    mad = np.median(np.abs(lr - np.median(lr))) * 1.4826
    df["zscore"] = (lr - np.median(lr)) / max(mad, 1e-6)
    g = df.groupby("bus_id")["ratio"]
    roll_mean = g.transform(lambda s: s.shift(1).rolling(30, min_periods=10).mean())
    roll_std = g.transform(lambda s: s.shift(1).rolling(30, min_periods=10).std())
    df["roll_z"] = ((df["ratio"] - roll_mean) / roll_std.clip(lower=0.02)).fillna(0)
    df["change_pct"] = g.transform(lambda s: s.pct_change()).fillna(0)
    return df


def _metrics(y, flag) -> dict:
    return {
        "precision": round(float(precision_score(y, flag, zero_division=0)), 4),
        "recall": round(float(recall_score(y, flag, zero_division=0)), 4),
        "f1": round(float(f1_score(y, flag, zero_division=0)), 4),
        "flag_rate_pct": round(float(np.mean(flag)) * 100, 2),
    }


def detectors(df: pd.DataFrame) -> dict[str, np.ndarray]:
    iso = IsolationForest(n_estimators=200, contamination=0.04, random_state=SEED)
    feats = np.column_stack([np.log(df["ratio"]), df["zscore"], df["roll_z"], df["change_pct"].clip(-3, 3)])
    iso_flag = iso.fit_predict(feats) == -1
    high_side = df["ratio"] > 1.0
    return {
        "statistical_threshold": ((df["zscore"] >= 3.0) & (df["ratio"] >= 1.15)).to_numpy(),
        "rolling_baseline": ((df["roll_z"] >= 3.0) & (df["ratio"] >= 1.15)).to_numpy(),
        "isolation_forest": (iso_flag & high_side).to_numpy(),
        "hybrid_stat_or_rolling": (((df["zscore"] >= 3.0) | (df["roll_z"] >= 3.5)) & (df["ratio"] >= 1.15)).to_numpy(),
    }


def severity(ratio: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Severity from the size of the excess over the expected baseline (z is reported, not used:
    reading noise is small, so even modest excesses have very large z)."""
    return np.where(ratio >= 1.5, "HIGH", np.where(ratio >= 1.3, "MEDIUM", "LOW"))


def train(engine, truth_dir: Path | None, log=print) -> tuple[dict, dict, pd.DataFrame]:
    df = score(load_readings(engine))
    flags = detectors(df)
    truth_path = (truth_dir / "energy_anomaly_truth.csv") if truth_dir else None
    results: dict[str, dict] = {}
    if truth_path and truth_path.exists():
        truth = pd.read_csv(truth_path)
        y = df["trip_id"].isin(truth.loc[truth.is_spike | truth.in_fault_episode, "trip_id"]).to_numpy()
        y_spike = df["trip_id"].isin(truth.loc[truth.is_spike, "trip_id"]).to_numpy()
        for name, f in flags.items():
            results[name] = {"all_injected": _metrics(y, f), "spikes_only_recall": round(float(f[y_spike].mean()), 4) if y_spike.any() else None}
        best = max(results, key=lambda k: results[k]["all_injected"]["f1"])
        log("  anomaly F1 vs injected truth: " + ", ".join(f"{k}={v['all_injected']['f1']}" for k, v in results.items()))
        truth_note = f"ground truth from generator: {int(y.sum()):,} injected anomalous readings ({y.mean():.1%})"
    else:
        best = "hybrid_stat_or_rolling"
        truth_note = "no ground-truth file found; flag rate only"
        results = {k: {"flag_rate_pct": round(float(np.mean(v)) * 100, 2)} for k, v in flags.items()}
    log(f"  anomaly selected: {best}")
    f = flags[best]
    flagged = df[f].copy()
    flagged["severity"] = severity(flagged["ratio"].to_numpy(), flagged["zscore"].to_numpy())
    version = f"anomaly_{best}_v{dt.date.today():%Y%m%d}"
    out = pd.DataFrame({
        "energy_id": flagged["energy_id"], "bus_id": flagged["bus_id"], "route_id": flagged["route_id"],
        "date_id": flagged["date_id"], "energy_per_km": flagged["epk"].round(2),
        "expected_energy_per_km": flagged["expected"].round(2), "anomaly_factor": flagged["ratio"].round(3),
        "zscore": flagged["zscore"].clip(-999, 999).round(3), "severity": flagged["severity"], "model_version": version,
    })
    metrics = {
        "model": "anomaly", "version": version, "selected": best, "scope": "discharge readings (one per running trip)",
        "readings_scored": len(df), "flagged": len(out), "flag_rate_pct": round(len(out) / len(df) * 100, 2),
        "evaluation": results, "evaluation_note": truth_note,
        "severity_rules": {"HIGH": "actual/expected >= 1.5", "MEDIUM": "actual/expected >= 1.3", "LOW": "flagged, below 1.3"},
        "severity_distribution": out["severity"].value_counts().to_dict(),
        "limitations": [
            "Legitimate high-consumption periods (heat waves, detours) can be flagged.",
            "Baselines are recomputed at each training run; they must be refreshed as the fleet ages.",
            "The detector does not distinguish battery faults from routing inefficiency or sensor error.",
            "Evaluation uses injected synthetic anomalies; real anomalies are less clear-cut.",
        ],
    }
    return {"version": version, "detector": best}, metrics, out
