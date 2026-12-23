"""Model 2 - Predictive maintenance (docs/ML.md).

Unit of prediction: one bus on one snapshot date (weekly snapshots).
Target: maintenance_due_within_30d = any fact_maintenance event in (s, s+30].
Features are computed strictly from data on or before the snapshot date.
Candidates: time-since-last-maintenance baseline, logistic regression, LightGBM.
Split 60/20/20 by snapshot date.
"""
from __future__ import annotations

import datetime as dt

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .health import health_score

SEED = 42
HORIZON = 30
FEATURES = [
    "bus_age_days", "km_to_date", "maintenance_history_count", "km_since_last_maintenance", "days_since_last_maintenance",
    "km_30d", "total_downtime_hours", "breakdown_count", "avg_downtime_per_event", "energy_per_km_30d",
    "recent_energy_trend", "energy_ratio_type", "battery_health", "charging_cycles_30d", "charge_time_hours_30d",
    "charging_cycles_total",
]
HIGH, MEDIUM = 0.70, 0.40


def _panel(engine):
    buses = pd.read_sql(
        "SELECT bus_id::text AS bus_id, bus_code, bus_type, purchase_date, battery_health::float AS battery_health, "
        "current_mileage::float AS current_mileage FROM dim_bus ORDER BY bus_code", engine)
    dates = pd.read_sql("SELECT date_id, full_date FROM dim_date ORDER BY date_id", engine)
    trips = pd.read_sql("SELECT bus_id::text AS bus_id, date_id, SUM(distance_km)::float AS km FROM fact_trips GROUP BY 1, 2", engine)
    energy = pd.read_sql(
        """SELECT bus_id::text AS bus_id, date_id,
                  SUM(kwh_consumed) FILTER (WHERE charging_status = 'discharging')::float AS kwh,
                  COUNT(*) FILTER (WHERE charging_status = 'charging') AS charges,
                  COALESCE(SUM(charging_duration_minutes) FILTER (WHERE charging_status = 'charging'), 0)::float AS charge_min
           FROM fact_energy GROUP BY 1, 2""", engine)
    maint = pd.read_sql(
        "SELECT bus_id::text AS bus_id, date_id, COUNT(*) AS events, SUM(hours_downtime)::float AS downtime, "
        "COUNT(*) FILTER (WHERE severity IN ('high', 'critical')) AS severe FROM fact_maintenance GROUP BY 1, 2", engine)
    bi = {b: i for i, b in enumerate(buses.bus_id)}
    di = {d: i for i, d in enumerate(dates.date_id)}
    nd, nb = len(dates), len(buses)

    def mat(df, col):
        m = np.zeros((nd, nb))
        if len(df):
            m[df.date_id.map(di).to_numpy(), df.bus_id.map(bi).to_numpy()] = df[col].fillna(0).to_numpy()
        return m

    P = {
        "km": mat(trips, "km"), "kwh": mat(energy, "kwh"), "charges": mat(energy, "charges"),
        "charge_min": mat(energy, "charge_min"), "events": mat(maint, "events"), "downtime": mat(maint, "downtime"),
        "severe": mat(maint, "severe"),
    }
    return buses, pd.to_datetime(dates.full_date), P


def build_snapshots(buses, dates, P, snapshot_idx) -> pd.DataFrame:
    C = {k: np.vstack([np.zeros((1, v.shape[1])), np.cumsum(v, axis=0)]) for k, v in P.items()}  # C[k][i] = sum of days < i
    nd, nb = P["km"].shape
    # last maintenance day index on/before each day
    last_evt = np.full((nd, nb), -1)
    cur = np.full(nb, -1)
    for d in range(nd):
        cur = np.where(P["events"][d] > 0, d, cur)
        last_evt[d] = cur
    purchase = pd.to_datetime(buses.purchase_date).to_numpy()
    total_km_window = C["km"][-1]
    rows = []
    for s in snapshot_idx:
        e = s + 1  # inclusive of snapshot day
        km30 = C["km"][e] - C["km"][max(0, e - 30)]
        kwh30 = C["kwh"][e] - C["kwh"][max(0, e - 30)]
        km60 = C["km"][max(0, e - 30)] - C["km"][max(0, e - 60)]
        kwh60 = C["kwh"][max(0, e - 30)] - C["kwh"][max(0, e - 60)]
        epk30 = np.where(km30 > 0, kwh30 / np.maximum(km30, 1e-9), np.nan)
        epk60 = np.where(km60 > 0, kwh60 / np.maximum(km60, 1e-9), np.nan)
        le = last_evt[s]
        km_at_last = C["km"][np.maximum(le, 0) + 1, np.arange(nb)]
        km_since = np.where(le >= 0, C["km"][e] - km_at_last, C["km"][e] + 3000)
        days_since = np.where(le >= 0, s - le, s + 90)
        hist = C["events"][e]
        down = C["downtime"][e]
        future = C["events"][min(nd, e + HORIZON)] - C["events"][e]
        snap_date = dates.iloc[s]
        rows.append(pd.DataFrame({
            "bus_id": buses.bus_id.to_numpy(), "bus_type": buses.bus_type.to_numpy(), "snapshot_idx": s,
            "snapshot_date": snap_date,
            "bus_age_days": (snap_date.to_datetime64() - purchase).astype("timedelta64[D]").astype(int),
            "km_to_date": buses.current_mileage.to_numpy() - (total_km_window - C["km"][e]),
            "maintenance_history_count": hist, "km_since_last_maintenance": km_since, "days_since_last_maintenance": days_since,
            "km_30d": km30, "total_downtime_hours": down, "breakdown_count": C["severe"][e],
            "avg_downtime_per_event": np.where(hist > 0, down / np.maximum(hist, 1), 0),
            "energy_per_km_30d": epk30, "recent_energy_trend": epk30 / epk60,
            "battery_health": buses.battery_health.to_numpy(),
            "charging_cycles_30d": C["charges"][e] - C["charges"][max(0, e - 30)],
            "charge_time_hours_30d": (C["charge_min"][e] - C["charge_min"][max(0, e - 30)]) / 60,
            "charging_cycles_total": C["charges"][e],
            "downtime_90d": C["downtime"][e] - C["downtime"][max(0, e - 90)],
            "label": (future > 0).astype(int),
            "in_service": (snap_date.to_datetime64() >= purchase),
        }))
    df = pd.concat(rows, ignore_index=True)
    type_mean = df.groupby(["snapshot_idx", "bus_type"])["energy_per_km_30d"].transform("mean")
    df["energy_ratio_type"] = df["energy_per_km_30d"] / type_mean
    return df[df["in_service"]].drop(columns="in_service")


def _clf_metrics(y, p, threshold=0.5) -> dict:
    yhat = (p >= threshold).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        "f1": round(float(f1_score(y, yhat, zero_division=0)), 4),
        "precision": round(float(precision_score(y, yhat, zero_division=0)), 4),
        "recall": round(float(recall_score(y, yhat, zero_division=0)), 4),
        "brier": round(float(brier_score_loss(y, np.clip(p, 0, 1))), 4),
        "threshold": threshold,
        "positive_rate": round(float(np.mean(y)), 4),
    }


FACTOR_TEXT = {
    "km_since_last_maintenance": lambda v, med: f"{v:,.0f} km since last maintenance (fleet median {med:,.0f})",
    "days_since_last_maintenance": lambda v, med: f"{v:,.0f} days since last maintenance",
    "energy_ratio_type": lambda v, med: f"Energy/km {abs(v - 1) * 100:.0f}% {'above' if v >= 1 else 'below'} bus-type baseline",
    "recent_energy_trend": lambda v, med: f"Energy/km {'up' if v >= 1 else 'down'} {abs(v - 1) * 100:.0f}% vs previous 30 days",
    "energy_per_km_30d": lambda v, med: f"Energy/km {v:.2f} kWh/km over the last 30 days",
    "battery_health": lambda v, med: f"Battery health at {v:.0f}%",
    "bus_age_days": lambda v, med: f"Bus age {v / 365.25:.1f} years",
    "km_to_date": lambda v, med: f"{v:,.0f} km lifetime mileage",
    "maintenance_history_count": lambda v, med: f"{v:.0f} maintenance events in history",
    "breakdown_count": lambda v, med: f"{v:.0f} high/critical breakdowns in history",
    "total_downtime_hours": lambda v, med: f"{v:,.0f} h cumulative downtime",
    "avg_downtime_per_event": lambda v, med: f"{v:.0f} h average downtime per event",
    "km_30d": lambda v, med: f"{v:,.0f} km driven in the last 30 days",
    "charging_cycles_30d": lambda v, med: f"{v:.0f} charging cycles in the last 30 days",
    "charge_time_hours_30d": lambda v, med: f"{v:.0f} h charging in the last 30 days",
    "charging_cycles_total": lambda v, med: f"{v:,.0f} charging cycles in total",
}


def train(engine, log=print) -> tuple[dict, dict, pd.DataFrame]:
    buses, dates, P = _panel(engine)
    nd = len(dates)
    snaps = list(range(60, nd - HORIZON, 7))
    df = build_snapshots(buses, dates, P, snaps)
    df[FEATURES] = df[FEATURES].astype(float)
    snap_sorted = sorted(df.snapshot_idx.unique())
    n = len(snap_sorted)
    t_end, v_end = snap_sorted[int(n * 0.6) - 1], snap_sorted[int(n * 0.8) - 1]
    tr, va, te = df[df.snapshot_idx <= t_end], df[(df.snapshot_idx > t_end) & (df.snapshot_idx <= v_end)], df[df.snapshot_idx > v_end]
    log(f"  maintenance: {len(df):,} bus-snapshots ({df.label.mean():.1%} positive) | train {len(tr):,} / val {len(va):,} / test {len(te):,}")

    def X(d):
        return d[FEATURES].fillna(d[FEATURES].median(numeric_only=True))

    med = tr[FEATURES].median()

    def Xf(d):
        return d[FEATURES].fillna(med)

    results = {}
    # baseline: rank by km since last maintenance (no training)
    km_max = max(df.km_since_last_maintenance.max(), 1)
    results["baseline_km_since_maintenance"] = {"validation": _clf_metrics(va.label, va.km_since_last_maintenance / km_max)}
    logreg = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED))
    logreg.fit(Xf(tr), tr.label)
    results["logistic_regression"] = {"validation": _clf_metrics(va.label, logreg.predict_proba(Xf(va))[:, 1])}
    params = dict(n_estimators=500, learning_rate=0.03, num_leaves=15, min_child_samples=40, subsample=0.8, subsample_freq=1,
                  colsample_bytree=0.8, reg_lambda=1.0, random_state=SEED, verbose=-1)
    gbm = lgb.LGBMClassifier(**params)
    gbm.fit(Xf(tr), tr.label, eval_X=(Xf(va),), eval_y=(va.label,), callbacks=[lgb.early_stopping(50, verbose=False)])
    results["lightgbm"] = {"validation": _clf_metrics(va.label, gbm.predict_proba(Xf(va))[:, 1])}
    best_iter = gbm.best_iteration_ or params["n_estimators"]
    best = max(["logistic_regression", "lightgbm"], key=lambda k: results[k]["validation"]["pr_auc"])
    log("  maintenance validation PR-AUC: " + ", ".join(f"{k}={v['validation']['pr_auc']}" for k, v in results.items()))
    log(f"  maintenance selected: {best}")

    trva = pd.concat([tr, va])
    med = trva[FEATURES].median()
    if best == "lightgbm":
        final = lgb.LGBMClassifier(**{**params, "n_estimators": best_iter}).fit(Xf(trva), trva.label)
    else:
        final = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)).fit(Xf(trva), trva.label)
    p_te = final.predict_proba(Xf(te))[:, 1]
    test = {
        "selected_model": _clf_metrics(te.label, p_te),
        "selected_model_at_business_threshold": _clf_metrics(te.label, p_te, HIGH),
        "baseline_km_since_maintenance": _clf_metrics(te.label, te.km_since_last_maintenance / km_max),
    }
    test["roc_auc_lift_vs_baseline"] = round(test["selected_model"]["roc_auc"] - test["baseline_km_since_maintenance"]["roc_auc"], 4)

    if best == "lightgbm":
        imp = final.booster_.feature_importance(importance_type="gain").astype(float)
    else:
        imp = np.abs(final[-1].coef_[0])
    imp = imp / imp.sum()
    importance = [{"feature": FEATURES[i], "importance": round(float(imp[i]), 4)} for i in np.argsort(-imp)]

    # ---- score the current state (last date) for every in-service bus
    current = build_snapshots(buses, dates, P, [nd - 1])
    current[FEATURES] = current[FEATURES].astype(float)
    Xc = Xf(current)
    prob = final.predict_proba(Xc)[:, 1]
    if best == "lightgbm":
        contrib = final.predict(Xc, pred_contrib=True)[:, : len(FEATURES)]
    else:
        sc, lr = final[0], final[-1]
        contrib = sc.transform(Xc) * lr.coef_[0]
    fleet_median = Xc.median()
    version = f"maintenance_{best}_v{dt.date.today():%Y%m%d}"
    out_rows = []
    for i, r in enumerate(current.itertuples(index=False)):
        order = np.argsort(-contrib[i])
        factors = []
        for j in order[:3]:
            if contrib[i, j] <= 0:
                break
            f = FEATURES[j]
            v = Xc.iloc[i][f]
            factors.append(FACTOR_TEXT[f](float(v), float(fleet_median[f])))
        hs = health_score(r.battery_health, None if np.isnan(r.energy_ratio_type) else r.energy_ratio_type,
                          r.downtime_90d, r.km_since_last_maintenance)
        p = float(prob[i])
        out_rows.append({
            "bus_id": r.bus_id, "as_of_date": dates.iloc[nd - 1].date(), "probability": round(p, 4),
            "risk_level": "HIGH" if p >= HIGH else "MEDIUM" if p >= MEDIUM else "LOW",
            "health_score": hs, "top_factors": factors, "model_version": version,
        })
    risk = pd.DataFrame(out_rows)
    metrics = {
        "model": "maintenance", "version": version, "selected": best,
        "target": f"maintenance event within the next {HORIZON} days (bus x weekly snapshot)",
        "split": {"train_end": str(dates.iloc[t_end].date()), "validation_end": str(dates.iloc[v_end].date()),
                  "rows": {"train": len(tr), "validation": len(va), "test": len(te)}},
        "validation": results, "test": test, "feature_importance": importance, "features": FEATURES,
        "risk_thresholds": {"HIGH": f">= {HIGH}", "MEDIUM": f">= {MEDIUM}", "LOW": f"< {MEDIUM}"},
        "current_distribution": risk.risk_level.value_counts().to_dict(),
        "imbalance_handling": "positive rate ~{:.0%}; logistic regression uses class_weight='balanced', LightGBM is unweighted to keep probabilities calibrated (Brier score reported)".format(df.label.mean()),
        "limitations": [
            "Maintenance events are relatively rare, so recall at the 70% alert threshold is limited; the ranking (ROC/PR-AUC) is the stronger signal.",
            "battery_health is the current dim_bus value (no history), applied to every snapshot.",
            "Health Score is a transparent composite (volterra_ml.health), not a causal assessment.",
            "Failure modes absent from history cannot be predicted.",
        ],
    }
    bundle = {"version": version, "kind": best, "model": final, "features": FEATURES, "medians": med.to_dict()}
    return bundle, metrics, risk
