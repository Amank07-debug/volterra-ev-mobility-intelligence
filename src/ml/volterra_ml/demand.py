"""Model 1 - Demand forecasting (docs/ML.md).

Target: passengers carried per route x date x service hour (05-23), zero-filled
for route-hours with no trip. Features are calendar + route attributes + route
demand profiles target-encoded on the TRAINING split only (no leakage). No lag
features are used so the model can forecast any future date directly; the
profiles carry the history instead (documented trade-off).

Candidates: persistence (same hour yesterday), seasonal naive (same hour last
week), linear regression, random forest, LightGBM. Split 60/20/20 by time.
"""
from __future__ import annotations

import datetime as dt

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import OneHotEncoder

SERVICE_HOURS = list(range(5, 24))
SEASON = {12: 0, 1: 0, 2: 0, 3: 1, 4: 1, 5: 1, 6: 2, 7: 2, 8: 2, 9: 3, 10: 3, 11: 3}
DEMAND_ORD = {"low": 0, "medium": 1, "high": 2, "very_high": 3}
DIFF_ORD = {"easy": 0, "moderate": 1, "hard": 2}
FEATURES = [
    "hour", "dow", "is_weekend", "month", "season", "is_holiday", "is_rush", "day_of_year",
    "route_idx", "distance_km", "typical_demand", "difficulty",
    "te_route_hour", "te_route_dow_hour", "te_route", "days_to_holiday",
]
SEED = 42


def holiday_set(years) -> set[dt.date]:
    """Must match scripts/generate_data.holidays_for_year (fictional calendar)."""
    out: set[dt.date] = set()
    for y in years:
        for m, d in [(1, 1), (1, 26), (5, 1), (8, 15), (10, 2), (12, 25), (12, 31)]:
            out.add(dt.date(y, m, d))
        start = dt.date(y, 10, 20) + dt.timedelta(days=(y * 7) % 12)
        out |= {start + dt.timedelta(days=i) for i in range(5)}
    return out


# ----------------------------------------------------------------------------- data
def load_hourly(engine) -> tuple[pd.DataFrame, pd.DataFrame]:
    routes = pd.read_sql(
        "SELECT route_id::text AS route_id, route_code, route_name, distance_km::float AS distance_km, typical_demand, difficulty_level "
        "FROM dim_route ORDER BY route_code", engine,
    )
    agg = pd.read_sql(
        """SELECT t.route_id::text AS route_id, d.full_date AS date, tm.hour, SUM(t.passengers_count) AS demand
           FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id JOIN dim_time tm ON tm.time_id = t.time_id
           GROUP BY 1, 2, 3""",
        engine,
    )
    agg["date"] = pd.to_datetime(agg["date"])
    dates = pd.date_range(agg["date"].min(), agg["date"].max(), freq="D")
    grid = pd.MultiIndex.from_product([routes["route_id"], dates, SERVICE_HOURS], names=["route_id", "date", "hour"]).to_frame(index=False)
    df = grid.merge(agg, on=["route_id", "date", "hour"], how="left").fillna({"demand": 0})
    df["demand"] = df["demand"].astype(float)
    return df, routes


def calendar_features(df: pd.DataFrame, holidays: set[dt.date]) -> pd.DataFrame:
    d = df["date"].dt
    df["dow"] = d.dayofweek
    df["is_weekend"] = (df["dow"] >= 5).astype(int)
    df["month"] = d.month
    df["season"] = df["month"].map(SEASON)
    df["day_of_year"] = d.dayofyear
    dates = df["date"].dt.date
    df["is_holiday"] = dates.isin(holidays).astype(int)
    hol_sorted = np.array(sorted(holidays), dtype="datetime64[D]")
    dd = df["date"].values.astype("datetime64[D]")
    idx = np.searchsorted(hol_sorted, dd)
    idx = np.clip(idx, 0, len(hol_sorted) - 1)
    df["days_to_holiday"] = np.clip((hol_sorted[idx] - dd).astype(int), 0, 60)
    df["is_rush"] = df["hour"].isin([7, 8, 9, 16, 17, 18, 19]).astype(int)
    return df


def route_features(df: pd.DataFrame, routes: pd.DataFrame) -> pd.DataFrame:
    r = routes.assign(
        route_idx=np.arange(len(routes)),
        typical_demand=routes["typical_demand"].map(DEMAND_ORD),
        difficulty=routes["difficulty_level"].map(DIFF_ORD),
    )[["route_id", "route_idx", "distance_km", "typical_demand", "difficulty"]]
    return df.merge(r, on="route_id", how="left")


def fit_encodings(train: pd.DataFrame) -> dict:
    return {
        "route_hour": train.groupby(["route_id", "hour"])["demand"].mean(),
        "route_dow_hour": train.groupby(["route_id", "dow", "hour"])["demand"].mean(),
        "route": train.groupby("route_id")["demand"].mean(),
        "global": float(train["demand"].mean()),
    }


def apply_encodings(df: pd.DataFrame, enc: dict) -> pd.DataFrame:
    g = enc["global"]
    df["te_route_hour"] = pd.MultiIndex.from_frame(df[["route_id", "hour"]]).map(enc["route_hour"].to_dict()).astype(float)
    df["te_route_dow_hour"] = pd.MultiIndex.from_frame(df[["route_id", "dow", "hour"]]).map(enc["route_dow_hour"].to_dict()).astype(float)
    df["te_route"] = df["route_id"].map(enc["route"]).astype(float)
    for c in ("te_route_hour", "te_route_dow_hour", "te_route"):
        df[c] = df[c].fillna(g)
    return df


# ----------------------------------------------------------------------------- metrics
def regression_metrics(y: np.ndarray, p: np.ndarray) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    nz = y > 0
    return {
        "mae": round(float(np.mean(np.abs(y - p))), 3),
        "rmse": round(float(np.sqrt(np.mean((y - p) ** 2))), 3),
        "mape_nonzero_pct": round(float(np.mean(np.abs(y[nz] - p[nz]) / y[nz]) * 100), 2) if nz.any() else None,
        "wape_pct": round(float(np.sum(np.abs(y - p)) / max(np.sum(y), 1e-9) * 100), 2),
    }


def _lag(df: pd.DataFrame, days: int) -> np.ndarray:
    key = df[["route_id", "date", "hour"]].copy()
    src = df[["route_id", "date", "hour", "demand"]].copy()
    src["date"] = src["date"] + pd.Timedelta(days=days)
    return key.merge(src, on=["route_id", "date", "hour"], how="left")["demand"].to_numpy()


# ----------------------------------------------------------------------------- training
def train(engine, log=print) -> tuple[dict, dict, pd.DataFrame]:
    df, routes = load_hourly(engine)
    years = range(df["date"].dt.year.min() - 1, df["date"].dt.year.max() + 3)
    holidays = holiday_set(years)
    df = route_features(calendar_features(df, holidays), routes)
    df["lag_1d"] = _lag(df, 1)
    df["lag_7d"] = _lag(df, 7)

    dates = np.sort(df["date"].unique())
    n = len(dates)
    t_end, v_end = dates[int(n * 0.6) - 1], dates[int(n * 0.8) - 1]
    tr, va, te = df[df.date <= t_end].copy(), df[(df.date > t_end) & (df.date <= v_end)].copy(), df[df.date > v_end].copy()
    log(f"  demand: {len(df):,} route-hours | train {len(tr):,} / val {len(va):,} / test {len(te):,}")

    enc = fit_encodings(tr)
    for part in (tr, va, te):
        apply_encodings(part, enc)

    results: dict[str, dict] = {}
    # baselines (persistence needs history; drop rows without a lag)
    for name, col in (("baseline_persistence_1d", "lag_1d"), ("baseline_seasonal_naive_7d", "lag_7d")):
        m = va[col].notna()
        results[name] = {"validation": regression_metrics(va.loc[m, "demand"], va.loc[m, col])}

    X_tr, y_tr = tr[FEATURES], tr["demand"]
    X_va, y_va = va[FEATURES], va["demand"]

    # linear regression on one-hot calendar/route + numeric encodings
    cat_cols = ["hour", "dow", "month", "route_idx"]
    num_cols = [c for c in FEATURES if c not in cat_cols]
    ohe = OneHotEncoder(handle_unknown="ignore", sparse_output=True)
    from scipy import sparse

    def lin_X(X):
        return sparse.hstack([ohe.transform(X[cat_cols]), sparse.csr_matrix(X[num_cols].to_numpy(float))]).tocsr()

    ohe.fit(X_tr[cat_cols])
    lin = Ridge(alpha=1.0, random_state=SEED).fit(lin_X(X_tr), y_tr)
    results["linear_regression"] = {"validation": regression_metrics(y_va, np.clip(lin.predict(lin_X(X_va)), 0, None))}

    # random forest on a subsample for tractability
    rng = np.random.default_rng(SEED)
    sub = rng.choice(len(X_tr), size=min(len(X_tr), 150_000), replace=False)
    rf = RandomForestRegressor(n_estimators=120, max_depth=16, min_samples_leaf=5, n_jobs=-1, random_state=SEED)
    rf.fit(X_tr.iloc[sub], y_tr.iloc[sub])
    results["random_forest"] = {"validation": regression_metrics(y_va, rf.predict(X_va))}

    lgb_params = dict(n_estimators=600, learning_rate=0.05, num_leaves=63, min_child_samples=40, subsample=0.8,
                      subsample_freq=1, colsample_bytree=0.9, random_state=SEED, verbose=-1)
    gbm = lgb.LGBMRegressor(objective="poisson", **lgb_params)
    gbm.fit(X_tr, y_tr, eval_X=(X_va,), eval_y=(y_va,), categorical_feature=["route_idx"],
            callbacks=[lgb.early_stopping(50, verbose=False)])
    results["lightgbm"] = {"validation": regression_metrics(y_va, gbm.predict(X_va))}
    best_iter = gbm.best_iteration_ or lgb_params["n_estimators"]

    candidates = ["linear_regression", "random_forest", "lightgbm"]
    best = min(candidates, key=lambda k: results[k]["validation"]["mae"])
    log("  demand validation MAE: " + ", ".join(f"{k}={v['validation']['mae']}" for k, v in results.items()))
    log(f"  demand selected: {best}")

    # --- refit the selected family on train+val, evaluate once on test
    trva = pd.concat([tr, va])
    enc_final = fit_encodings(trva)
    for part in (trva, te):
        apply_encodings(part, enc_final)
    if best == "lightgbm":
        final = lgb.LGBMRegressor(objective="poisson", **{**lgb_params, "n_estimators": best_iter})
        final.fit(trva[FEATURES], trva["demand"], categorical_feature=["route_idx"])
    elif best == "random_forest":
        sub = rng.choice(len(trva), size=min(len(trva), 150_000), replace=False)
        final = RandomForestRegressor(n_estimators=120, max_depth=16, min_samples_leaf=5, n_jobs=-1, random_state=SEED)
        final.fit(trva[FEATURES].iloc[sub], trva["demand"].iloc[sub])
    else:
        ohe.fit(trva[cat_cols])
        final = Ridge(alpha=1.0, random_state=SEED).fit(lin_X(trva[FEATURES]), trva["demand"])
    q_lo = lgb.LGBMRegressor(objective="quantile", alpha=0.025, **{**lgb_params, "n_estimators": 300})
    q_hi = lgb.LGBMRegressor(objective="quantile", alpha=0.975, **{**lgb_params, "n_estimators": 300})
    q_lo.fit(trva[FEATURES], trva["demand"], categorical_feature=["route_idx"])
    q_hi.fit(trva[FEATURES], trva["demand"], categorical_feature=["route_idx"])

    pred_te = np.clip(_predict(final, te[FEATURES], ohe, cat_cols, num_cols, best), 0, None)
    lo_te, hi_te = np.clip(q_lo.predict(te[FEATURES]), 0, None), np.clip(q_hi.predict(te[FEATURES]), 0, None)
    lo_te, hi_te = np.minimum(lo_te, pred_te), np.maximum(hi_te, pred_te)
    test_m = regression_metrics(te["demand"], pred_te)
    m7 = te["lag_7d"].notna()
    m1 = te["lag_1d"].notna()
    base7 = regression_metrics(te.loc[m7, "demand"], te.loc[m7, "lag_7d"])
    base1 = regression_metrics(te.loc[m1, "demand"], te.loc[m1, "lag_1d"])
    coverage = float(np.mean((te["demand"] >= lo_te) & (te["demand"] <= hi_te)))
    # daily network-level accuracy (DATA_DICTIONARY demand_forecast_accuracy = 1 - |f - a| / a)
    daily = te.assign(f=pred_te).groupby("date")[["demand", "f"]].sum()
    daily_acc = float(np.mean(1 - np.abs(daily.f - daily.demand) / daily.demand.clip(lower=1)))

    importance = _importance(final, best)
    version = f"demand_{best}_v{dt.date.today():%Y%m%d}"
    metrics = {
        "model": "demand",
        "version": version,
        "selected": best,
        "target": "passengers per route x date x hour (05-23), zero-filled",
        "split": {"train_end": str(pd.Timestamp(t_end).date()), "validation_end": str(pd.Timestamp(v_end).date()),
                  "test_start": str((pd.Timestamp(v_end) + pd.Timedelta(days=1)).date()), "rows": {"train": len(tr), "validation": len(va), "test": len(te)}},
        "validation": results,
        "test": {
            "selected_model": test_m,
            "baseline_persistence_1d": base1,
            "baseline_seasonal_naive_7d": base7,
            "mae_improvement_vs_persistence_pct": round((1 - test_m["mae"] / base1["mae"]) * 100, 1),
            "mae_improvement_vs_seasonal_naive_pct": round((1 - test_m["mae"] / base7["mae"]) * 100, 1),
            "interval_95_coverage_pct": round(coverage * 100, 1),
            "daily_network_forecast_accuracy_pct": round(daily_acc * 100, 2),
        },
        "targets": {"mae_improvement_vs_persistence_pct": "> 20", "mae_improvement_vs_linear_pct": "> 15"},
        "feature_importance": importance,
        "features": FEATURES,
        "limitations": [
            "No lag features: the model forecasts any horizon from calendar + learned route profiles, so it reacts to sudden shifts only after retraining.",
            "Cannot anticipate events absent from history (strikes, closures, extreme weather).",
            "Route-hours with no scheduled trip count as zero demand, so the target mixes demand with supply.",
            "Synthetic data: patterns are cleaner than real operations; real-world error will be higher.",
        ],
    }
    lin_mae = results["linear_regression"]["validation"]["mae"]
    metrics["validation_improvement_vs_linear_pct"] = round((1 - results[best]["validation"]["mae"] / lin_mae) * 100, 1)

    bundle = {
        "version": version, "kind": best, "model": final, "q_lo": q_lo, "q_hi": q_hi, "encodings": enc_final,
        "routes": routes, "features": FEATURES, "ohe": ohe if best == "linear_regression" else None,
        "cat_cols": cat_cols, "num_cols": num_cols,
    }
    backtest = te[["route_id", "date", "hour", "demand", "lag_7d"]].assign(forecast=pred_te, lower_bound=lo_te, upper_bound=hi_te)
    backtest = (
        backtest.groupby(["route_id", "date"], as_index=False)
        .agg(actual=("demand", "sum"), forecast=("forecast", "sum"), baseline=("lag_7d", "sum"),
             lower_bound=("lower_bound", "sum"), upper_bound=("upper_bound", "sum"))
    )
    backtest["date"] = backtest["date"].dt.strftime("%Y-%m-%d")
    return bundle, metrics, backtest.round(2)


def _predict(model, X, ohe, cat_cols, num_cols, kind):
    if kind == "linear_regression":
        from scipy import sparse

        Z = sparse.hstack([ohe.transform(X[cat_cols]), sparse.csr_matrix(X[num_cols].to_numpy(float))]).tocsr()
        return model.predict(Z)
    return model.predict(X)


def _importance(model, kind) -> list[dict]:
    if kind == "lightgbm":
        imp = model.booster_.feature_importance(importance_type="gain")
    elif kind == "random_forest":
        imp = model.feature_importances_
    else:
        return []
    imp = np.asarray(imp, float)
    imp = imp / imp.sum() if imp.sum() else imp
    order = np.argsort(-imp)
    return [{"feature": FEATURES[i], "importance": round(float(imp[i]), 4)} for i in order]


# ----------------------------------------------------------------------------- inference
def forecast_frame(bundle: dict, routes: list[dict], dates: list[dt.date]) -> pd.DataFrame:
    """Forecast every service hour for the given routes and dates."""
    rt = bundle["routes"]
    wanted = {str(r["route_id"]) for r in routes}
    rt = rt[rt["route_id"].isin(wanted)]
    if rt.empty:
        return pd.DataFrame(columns=["date", "route_id", "route_code", "hour", "forecasted_demand", "lower_bound", "upper_bound", "model_version"])
    grid = pd.MultiIndex.from_product(
        [rt["route_id"], pd.to_datetime(dates), SERVICE_HOURS], names=["route_id", "date", "hour"]
    ).to_frame(index=False)
    years = range(min(d.year for d in dates) - 1, max(d.year for d in dates) + 2)
    df = calendar_features(grid, holiday_set(years))
    df = route_features(df, bundle["routes"])
    df = apply_encodings(df, bundle["encodings"])
    X = df[bundle["features"]]
    pred = np.clip(_predict(bundle["model"], X, bundle["ohe"], bundle["cat_cols"], bundle["num_cols"], bundle["kind"]), 0, None)
    lo = np.minimum(np.clip(bundle["q_lo"].predict(X), 0, None), pred)
    hi = np.maximum(np.clip(bundle["q_hi"].predict(X), 0, None), pred)
    code = dict(zip(bundle["routes"]["route_id"], bundle["routes"]["route_code"]))
    return pd.DataFrame({
        "date": df["date"].dt.strftime("%Y-%m-%d"),
        "route_id": df["route_id"],
        "route_code": df["route_id"].map(code),
        "hour": df["hour"],
        "forecasted_demand": np.round(pred).astype(int),
        "lower_bound": np.floor(lo).astype(int),
        "upper_bound": np.ceil(hi).astype(int),
        "model_version": bundle["version"],
    })
