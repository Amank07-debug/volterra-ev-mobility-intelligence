# MACHINE LEARNING — VOLTERRA

## Overview

Machine Learning is integrated into VOLTERRA to solve meaningful business problems. All models are documented with assumptions, target definitions, feature engineering, validation strategies, and limitations. Every model is compared against a baseline.

## ML Strategy

1. **Baseline required**: Every model must be compared against a simple baseline before considering more complex models
2. **Documented assumptions**: All assumptions are explicitly stated
3. **Reproducible preprocessing**: Feature engineering steps are deterministic and versioned
4. **Model explainability**: Feature importance is shown for interpretability (not as causal proof)
5. **Evidence-backed predictions**: Model outputs are always anchored to actual data

## Model 1: Demand Forecasting

### Problem Statement

Predict passenger demand by route, date, and hour to enable optimal fleet deployment and resource allocation.

### Target Variable

- **demand**: Number of passenger bookings expected in a given route × hour × date window

### Candidate Models

| Model | Strengths | Weaknesses | Baseline Comparison |
|-------|-----------|------------|---------------------|
| **XGBoost** | Handles non-linear relationships well, built-in regularization, fast training | Requires feature engineering for time dependencies, not inherently temporal | Mean Absolute Error (MAE) vs. naive persistence model |
| **LightGBM** | Faster than XGBoost, handles categorical features natively, good for tabular data | Same time-dependency considerations as XGBoost | MAE comparison |
| **Random Forest** | Robust to overfitting, provides feature importance, easy to tune | Not specifically designed for temporal data, may miss seasonality patterns | MAE comparison |
| **Baseline: Persistence** | Predict tomorrow = today (no training required) | Cannot capture trends or seasonality | **Target: MAE improvement > 20%** over persistence |
| **Baseline: Linear Regression** | Simple, interpretable, good for strong linear relationships | Cannot capture complex non-linear patterns | **Target: MAE improvement > 15%** over linear regression |

### Feature Engineering

**Temporal Features**:
- `hour_of_day` (0-23)
- `day_of_week` (Monday-Sunday)
- `is_weekend` (boolean)
- `month` (1-12)
- `is_holiday` (boolean)
- `season` ('spring', 'summer', 'autumn', 'winter')

**Route Features**:
- `route_id` (categorical)
- `route_typical_demand` ('low', 'medium', 'high', 'very_high')
- `route_distance_km`

**Bus Features**:
- `bus_id` (categorical)
- `bus_type`
- `battery_health`
- `current_mileage`

**Operational Features**:
- `is_peak_hour` (boolean)
- `previous_hour_demand`
- `rolling_mean_demand_24h`
- `rolling_std_demand_24h`

**Calendar Features**:
- `is_school_day` (boolean)
- `is_festival_season` (boolean)
- `days_until_holiday`

### Validation Strategy

- **Train/Validation/Test split**: 60/20/20 by time (earliest data = train, middle = validation, latest = test)
- **Time-series CV**: Rolling-origin evaluation (expand training window forward)
- **Metrics**: MAE, RMSE, MAPE (Mean Absolute Percentage Error)
- **Minimum threshold**: MAE improvement of >20% over persistence baseline

### Model Outputs

```text
Route R-001, 2026-09-15, 08:00
Forecasted Demand: 147 passengers
Confidence Interval: [123, 171] (95%)
```

### Limitations

- Cannot predict extraordinary events (major accidents, strikes, severe weather beyond training data range)
- Performance degrades for routes with very few historical bookings (< 50 trips)
- Seasonal patterns from training period may not apply to completely new time ranges

---

## Model 2: Predictive Maintenance

### Problem Statement

Predict probability of a bus requiring maintenance within a defined future window (e.g., next 30 days).

### Target Variable

- **maintenance_due_within_30d**: boolean flag indicating whether maintenance is required in the next 30 days

### Output Format

```text
Bus 184
Health Score: 82
Maintenance Risk: HIGH
Probability: 78%
```

### Candidate Models

| Model | Strengths | Weaknesses |
|-------|-----------|------------|
| **Isolation Forest** | Unsupervised, detects anomalies in multivariate data, good for rare events | Does not directly output probability without post-processing |
| **XGBoost / LightGBM** | Handles mixed data types, provides feature importance, state-of-the-art performance | Requires labeled positive examples (may be rare for maintenance events) |
| **Logistic Regression** | Interpretable, simple, good baseline | May not capture complex interactions in maintenance data |
| **Baseline: Time-since-last-maintenance** | Simple, no training required | Cannot predict imminent maintenance, only historical patterns |

### Features

**Bus Age & Usage**:
- `bus_age_days` (days since purchase_date)
- `total_km` (current_mileage from dim_bus)
- `maintenance_history_count` (count of past maintenance events)
- `km_since_last_maintenance`
- `utilization_rate` (km per period)

**Downtime & Breakdowns**:
- `total_downtime_hours` (sum from fact_maintenance)
- `breakdown_count` (number of unscheduled maintenance events)
- `avg_downtime_per_event`

**Energy & Efficiency**:
- `energy_per_km` (from fact_energy)
- `recent_energy_trend` (3-period rolling change)
- `battery_health` (from dim_bus)

**Charging & Cycles**:
- `charging_cycles_total` (count of charging sessions)
- `charge_time_total_hours`

### Validation Strategy

- **Imbalanced data handling**: Use SMOTE or class weighting (maintenance events are rare)
- **Train/Validation/Test split**: 60/20/20 chronologically
- **Metrics**: ROC-AUC, Precision-Recall AUC, F1-score
- **Business threshold**: Probability > 70% triggers maintenance alert

### Model Outputs

```text
Bus 184
Health Score: 82
Maintenance Risk: HIGH
Probability (30-day): 78%
Top Factors:
  • 4,200 km since last maintenance
  • Energy/km 15% above seasonal baseline
  • Battery health at 78%
```

### Limitations

- Maintenance events are inherently rare → model may have low recall
- "Health Score" is a composite metric, not a causal assessment
- Battery degradation is non-linear and may not be fully captured
- Unexpected failure modes not represented in historical data

---

## Model 3: Energy Anomaly Detection

### Problem Statement

Identify abnormal energy consumption behavior for individual buses to detect potential issues (e.g., battery degradation, inefficient routing, electrical faults).

### Target Variable

- **is_anomaly**: boolean flag indicating whether energy/km reading is abnormal

### Approach

| Approach | Description |
|----------|-------------|
| **Isolation Forest** | Unsupervised algorithm that isolates anomalies instead of estimating probability. Good for high-dimensional multivariate data. |
| **Statistical Thresholds** | Define upper/lower bounds using mean ± 3×stddev or percentiles from historical data. Simple and interpretable. |
| **Rolling Baselines** | Compare current reading to rolling mean/stddev over recent period (e.g., 30-day window). Captures changing baselines. |

### Output Format

```text
ANOMALY DETECTED

Bus 217
29.8% above expected energy/km baseline
```

### Feature Set

- `energy_per_km` (primary feature)
- `bus_id` (to track per-bus baselines)
- `date_id` / `time_id` (for temporal patterns)
- `route_id` (for route-specific energy patterns)
- `seasonal_adjustment` (expected variance by season/month)
- `previous_reading_energy_per_km`
- `reading_change_percent` (vs. last reading)

### Validation Strategy

- **Visual inspection**: Time-series plots of flagged anomalies
- **Domain expert review**: Verify anomalies make operational sense
- **Holdout set**: Compare flagged rate against expected anomaly rate (~5%)
- **Metrics**: Precision, Recall, F1 (but domain validation is primary)

### Model Outputs

```text
ANOMALY DETECTED

Bus 217
29.8% above expected energy/km baseline
Expected: 22.4 kWh/km
Actual: 29.1 kWh/km
Days since last anomaly: 14
Severity: MEDIUM (rolling 30-day z-score: 2.1)
```

### Limitations

- Statistical thresholds may flag legitimate high-consumption periods (e.g., extreme weather)
- Isolation Forest performance varies with dimensionality and scale
- "Expected baseline" must be continuously refreshed as fleet ages
- Does not distinguish between types of anomalies (battery fault vs. routing inefficiency vs. sensor error)

---

## Model Training & Inference Pipeline

```
┌─────────────────────────────────────────────────────────────┐
│                    ML PIPELINE                              │
├─────────────────────────────────────────────────────────────┤
│  1. Data Extraction                                        │
│     PostgreSQL query → pandas DataFrame                     │
│  2. Feature Engineering                                     │
│     Deterministic, versioned using pandas + numpy          │
│  3. Model Training                                          │
│     Python (scikit-learn, XGBoost, LightGBM)               │
│  4. Model Evaluation                                        │
│     Baseline comparison + holdout metrics                  │
│  5. Model Artifact Saving                                   │
│     joblib / ONNX format                                    │
│  6. Model Registration                                      │
│     MLflow or simple artifact naming                        │
│  7. Inference API                                           │
│     FastAPI endpoint: /api/forecast, /api/maintenance-risk │
│  8. Monitoring                                              │
│     Drift detection, re-training triggers                  │
│ └───────────────────────────────────────────────────────────┘
```

## Reproducibility

- **Seeds**: All random operations use `random_state=42`
- **Feature versions**: Feature engineering code is in version control
- **Model artifacts**: Saved with timestamp and metric snapshot
- **Data snapshots**: Training data exported with model for audit

## Implementation Notes (v1.0)

Code: `src/ml/volterra_ml/` (`demand.py`, `maintenance.py`, `anomaly.py`, `health.py`, `train.py`).
Run: `python -m volterra_ml.train` (or `scripts/run_pipeline.py`). Results with numbers: `docs/ML_RESULTS.md` (generated).

Deviations from the plan above, and why:

- **Demand target** is passengers per route × date × service hour (05–23), zero-filled, rather than bookings — passengers
  include walk-ons and are what capacity planning needs.
- **No lag features in the demand model.** The API forecasts arbitrary future dates; lag features would need recursive
  forecasting. Instead the model uses calendar features + target-encoded route/hour/weekday profiles fitted on the training
  split only. Naive lag baselines (persistence, seasonal-naive 7d) are still evaluated. Linear regression was selected
  because LightGBM did not beat it on validation MAE — the ">15% vs linear regression" target is therefore not met and is reported as such.
- **Prediction intervals** come from LightGBM quantile models (5% / 95%) regardless of which point model wins.
- **Maintenance** is trained on weekly bus snapshots with a 30-day label horizon; features only use data up to the snapshot
  (tested in `tests/integration/test_ml_pipeline.py`). `battery_health` has no history in the schema, so the current value is used.
- **Health Score** (0–100) is a transparent composite of battery health, energy ratio vs bus-type median, 90-day downtime and
  km since maintenance (`volterra_ml/health.py`), shared by the API and ML. Bands: ≥ 75 healthy, ≥ 55 attention, else action required.
- **Anomaly detection** is evaluated against anomalies injected by the generator (`data/_truth/`). The statistical threshold
  (bus-type × route baseline) beat Isolation Forest and a rolling baseline on F1 and was selected.
- **Outputs** are written to `ml_model_registry`, `ml_maintenance_risk`, `ml_energy_anomalies`; demand forecasts are computed on request
  from `models/demand_model.joblib`.

## Last Updated

2026-12-23 — v1.0 implementation
