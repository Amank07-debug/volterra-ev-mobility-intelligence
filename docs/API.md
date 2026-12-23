# API SPECIFICATION — VOLTERRA

## Overview

The VOLTERRA backend is built with FastAPI (Python 3.11+) and provides RESTful endpoints for all analytics, ML, and AI Analyst features. All endpoints return JSON. The API automatically generates OpenAPI (Swagger) documentation at `/docs` and `/redoc`.

## Base URL

```
Production: https://api.volterra.example.com/v1
Staging:    https://staging.api.volterra.example.com/v1
Local:      http://localhost:8000/v1
```

## Authentication

API tokens are passed via Bearer token in the Authorization header:

```
Authorization: Bearer <token>
```

Tokens are rotated quarterly and managed via environment variables.

## CORS

CORS is configured to allow only trusted origins (frontend domains). See DEPLOYMENT.md for details.

## Conventions

- All list endpoints support pagination via `limit` and `offset` query parameters
- Date parameters use ISO 8601 format (`YYYY-MM-DD`)
- Monetary values are returned as numbers with 2 decimal places
- Error responses use standard HTTP status codes with structured JSON

### Standard Error Response

```json
{
  "detail": [
    {
      "loc": ["body", "route_id"],
      "msg": "Invalid UUID format",
      "type": "invalid_uuid"
    }
  ]
}
```

### Standard Paginated Response

```json
{
  "data": [...],
  "pagination": {
    "limit": 100,
    "offset": 0,
    "total": 1250
  }
}
```

## Endpoints

### Operations

#### GET `/v1/operations/summary`

Returns high-level operational summary.

**Query Parameters:**
- `start_date` (string, ISO 8601) - Start date filter
- `end_date` (string, ISO 8601) - End date filter
- `route_id` (string, UUID, optional) - Filter by route
- `depot_id` (string, UUID, optional) - Filter by depot

**Response (200):**
```json
{
  "data": {
    "total_trips": 12543,
    "total_passengers": 892001,
    "avg_occupancy": 78.5,
    "delayed_trips": 312,
    "delay_rate_pct": 2.49
  },
  "pagination": null
}
```

**KPI Source:** `fact_trips` — see DATA_DICTIONARY.md for metric definitions.

#### GET `/v1/operations/daily-trends`

Returns daily operational trends.

**Query Parameters:**
- `start_date` (string, ISO 8601)
- `end_date` (string, ISO 8601)
- `limit` (integer, default: 100)
- `offset` (integer, default: 0)

**Response (200):**
```json
{
  "data": [
    {
      "date": "2026-09-01",
      "total_trips": 450,
      "total_passengers": 32100,
      "avg_occupancy": 76.2,
      "avg_delay_minutes": 3.2
    }
  ],
  "pagination": { "limit": 100, "offset": 0, "total": 90 }
}
```

### Routes

#### GET `/v1/routes`

List all routes.

**Query Parameters:**
- `limit` (integer, default: 50)
- `offset` (integer, default: 0)
- `is_active` (boolean, optional)

**Response (200):**
```json
{
  "data": [
    {
      "route_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "route_code": "R-001",
      "route_name": "Downtown Loop",
      "origin": "Central Station",
      "destination": "Business District",
      "distance_km": 12.5,
      "typical_demand": "high"
    }
  ],
  "pagination": { "limit": 50, "offset": 0, "total": 45 }
}
```

#### GET `/v1/routes/{route_id}/analytics`

Route-level analytics.

**Response (200):**
```json
{
  "data": {
    "route_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "route_name": "Downtown Loop",
    "total_trips": 1200,
    "total_revenue": 45000.00,
    "avg_occupancy": 82.3,
    "revenue_per_km": 3.60,
    "on_time_rate_pct": 94.5,
    "avg_delay_minutes": 2.8
  }
}
```

### Fleet

#### GET `/v1/fleet/availability`

Fleet availability and utilization metrics.

**Query Parameters:**
- `start_date` (string, optional)
- `end_date` (string, optional)

**Response (200):**
```json
{
  "data": {
    "total_buses": 250,
    "active_buses": 238,
    "fleet_availability_pct": 95.2,
    "total_km": 312500,
    "avg_energy_per_km": 1.32,
    "avg_utilization_pct": 78.9
  }
}
```

#### GET `/v1/fleet/buses`

List all buses with current status.

**Query Parameters:**
- `status` (string, optional) - 'active', 'maintenance', 'retired'
- `limit` (integer, default: 100)
- `offset` (integer, default: 0)

**Response (200):**
```json
{
  "data": [
    {
      "bus_id": "b1c2d3e4-f5a6-b789-abcd-ef1234567890",
      "bus_code": "EV-001",
      "bus_type": "BYD K9",
      "status": "active",
      "current_mileage": 89200,
      "battery_health": 94.5
    }
  ],
  "pagination": { "limit": 100, "offset": 0, "total": 250 }
}
```

#### GET `/v1/fleet/{bus_id}/health`

Detailed health report for a specific bus.

**Response (200):**
```json
{
  "data": {
    "bus_id": "b1c2d3e4-f5a6-b789-abcd-ef1234567890",
    "bus_code": "EV-001",
    "health_score": 82,
    "total_trips": 312,
    "total_km": 12500,
    "avg_occupancy": 75.3,
    "energy_per_km": 1.28,
    "battery_health": 94.5,
    "last_maintenance": "2026-08-15",
    "hours_downtime": 48
  }
}
```

### Customers

#### GET `/v1/customers/analytics`

Customer intelligence metrics.

**Query Parameters:**
- `start_date` (string, optional)
- `end_date` (string, optional)

**Response (200):**
```json
{
  "data": {
    "total_customers": 89420,
    "new_customers": 2340,
    "repeat_customers": 67080,
    "repeat_customer_pct": 75.0,
    "avg_booking_value": 4.50,
    "avg_lifetime_value": 127.80,
    "avg_trip_frequency": 14.2
  }
}
```

### Finance

#### GET `/v1/finance/summary`

Financial overview.

**Query Parameters:**
- `start_date` (string, ISO 8601)
- `end_date` (string, ISO 8601)

**Response (200):**
```json
{
  "data": {
    "total_revenue": 4520000.00,
    "total_operating_cost": 2980000.00,
    "total_km": 312500,
    "revenue_per_km": 14.46,
    "cost_per_km": 9.54,
    "contribution": 1540000.00,
    "profitability_pct": 34.1
  }
}
```

#### GET `/v1/finance/revenue-yoy`

Revenue year-over-year comparison.

**Query Parameters:**
- `start_date` (string, optional)
- `end_date` (string, optional)

**Response (200):**
```json
{
  "data": [
    {
      "period": "2026-09",
      "revenue": 452000.00,
      "revenue_yoy_pct": 12.3
    }
  ],
  "pagination": null
}
```

### Energy

#### GET `/v1/energy/analytics`

Energy analytics summary.

**Query Parameters:**
- `start_date` (string, optional)
- `end_date` (string, optional)
- `route_id` (string, optional)

**Response (200):**
```json
{
  "data": {
    "total_energy_kwh": 412000,
    "avg_energy_per_km": 1.32,
    "total_charging_sessions": 5420,
    "avg_charging_duration_min": 45.3,
    "peak_energy_hour": 22
  }
}
```

#### GET `/v1/energy/anomalies`

Energy anomaly detection results.

**Query Parameters:**
- `start_date` (string, optional)
- `end_date` (string, optional)
- `bus_id` (string, optional)
- `limit` (integer, default: 100)

**Response (200):**
```json
{
  "data": [
    {
      "bus_id": "b1c2d3e4-f5a6-b789-abcd-ef1234567890",
      "bus_code": "EV-042",
      "date": "2026-09-01",
      "energy_per_km": 2.45,
      "expected_energy_per_km": 1.89,
      "anomaly_factor": 1.30,
      "severity": "MEDIUM"
    }
  ],
  "pagination": { "limit": 100, "offset": 0, "total": 12 }
}
```

### ML Intelligence

#### GET `/v1/ml/demand-forecast`

Demand forecast predictions.

**Query Parameters:**
- `date` (string, ISO 8601)
- `route_id` (string, UUID, optional)
- `limit` (integer, default: 168)

**Response (200):**
```json
{
  "data": [
    {
      "date": "2026-09-15",
      "route_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "forecasted_demand": 147,
      "lower_bound": 123,
      "upper_bound": 171,
      "model_version": "demand_xgboost_v1.2"
    }
  ],
  "pagination": { "limit": 168, "offset": 0, "total": 3780 }
}
```

#### GET `/v1/ml/maintenance-risk`

Predictive maintenance risk scores.

**Query Parameters:**
- `threshold` (number, optional, default: 0.7) - Probability threshold
- `limit` (integer, default: 100)

**Response (200):**
```json
{
  "data": [
    {
      "bus_id": "b1c2d3e4-f5a6-b789-abcd-ef1234567890",
      "bus_code": "EV-184",
      "health_score": 82,
      "maintenance_risk": "HIGH",
      "probability": 0.78,
      "model_version": "maintenance_xgboost_v1.0",
      "top_factors": [
        "4200 km since last maintenance",
        "Energy/km 15% above baseline",
        "Battery health at 78%"
      ]
    }
  ],
  "pagination": { "limit": 100, "offset": 0, "total": 23 }
}
```

### AI Analyst

#### POST `/v1/ai-analyst/query`

Process a natural-language question using project data.

**Request Body:**
```json
{
  "question": "What was the total revenue last week?",
  "context": {
    "start_date": "2026-09-01",
    "end_date": "2026-09-07"
  }
}
```

**Response (200):**
```json
{
  "data": {
    "question": "What was the total revenue last week?",
    "answer": "Total revenue from September 1–7 was $452,000, an increase of 12.3% from the prior week.",
    "evidence": [
      {
        "metric": "revenue",
        "value": 452000.00,
        "source_table": "fact_trips",
        "source_column": "revenue",
        "date_range": "2026-09-01 to 2026-09-07"
      }
    ],
    "confidence": 0.98,
    "query_executed": "SELECT SUM(revenue) FROM fact_trips WHERE date_id BETWEEN 20260901 AND 20260907"
  }
}
```

## Health Check

#### GET `/v1/health`

Health check endpoint.

**Response (200):**
```json
{
  "status": "healthy",
  "database": "connected",
  "ml_models": "loaded",
  "timestamp": "2026-09-09T22:00:00Z"
}
```

## Metrics & Monitoring

All endpoints emit Prometheus metrics at `/metrics`. Key metrics tracked:

- Request latency by endpoint
- Error rates by HTTP status code
- Database query performance
- ML model inference latency

## Endpoint Index (v1.0, generated from OpenAPI)

Interactive docs: `/docs` (Swagger) and `/redoc`. All endpoints except `/v1/health` require `Authorization: Bearer <API_TOKEN_SECRET>`
when auth is enabled. Most analytics endpoints accept `start_date`, `end_date`, `route_id`, `depot_id`, `bus_id`; responses are
`{"data": ..., "pagination": {limit, offset, total} | null, "meta": {"period": ...}}`. Analytics queries are cached in-process for
`CACHE_TTL_SECONDS`. Request IDs are returned in `x-request-id`; Prometheus metrics at `/metrics`.

| Area | Method | Path | Summary | Query parameters |
|---|---|---|---|---|
| Health | GET | `/v1/health` | Health check (no auth) | — |
| Meta | GET | `/v1/meta` | Data range, entity counts, model versions, feature flags | — |
| Meta | GET | `/v1/meta/filters` | Values for filter dropdowns | — |
| Meta | GET | `/v1/meta/kpis` | KPI catalog: definitions and source columns | — |
| Operations | GET | `/v1/operations/daily-trends` | Daily operational trends (paginated) | start_date, end_date, route_id, depot_id, bus_id, limit, offset |
| Operations | GET | `/v1/operations/delay-distribution` | Histogram of delay minutes for delayed trips | start_date, end_date, route_id, depot_id, bus_id |
| Operations | GET | `/v1/operations/heatmap` | Average occupancy by weekday x hour | start_date, end_date, route_id, depot_id, bus_id |
| Operations | GET | `/v1/operations/hourly-profile` | Trips, occupancy and delays by hour of day | start_date, end_date, route_id, depot_id, bus_id |
| Operations | GET | `/v1/operations/status-breakdown` | Trip count by status | start_date, end_date, route_id, depot_id, bus_id |
| Operations | GET | `/v1/operations/summary` | High-level operational summary | start_date, end_date, route_id, depot_id, bus_id |
| Operations | GET | `/v1/overview/kpis` | Headline KPIs with period-over-period change | start_date, end_date, route_id, depot_id, bus_id |
| Operations | GET | `/v1/overview/monthly` | Monthly revenue, trips and passengers | start_date, end_date, route_id, depot_id, bus_id |
| Routes | GET | `/v1/routes` | List routes | is_active, search, limit, offset |
| Routes | GET | `/v1/routes/network` | Depots and routes with their primary depot, for the network map | start_date, end_date, route_id, depot_id, bus_id |
| Routes | GET | `/v1/routes/performance` | Every route with KPIs (sortable) | sort, order, start_date, end_date, route_id, depot_id, bus_id |
| Routes | GET | `/v1/routes/{route_id}/analytics` | Route-level analytics | start_date, end_date |
| Routes | GET | `/v1/routes/{route_id}/delays` | Most delayed trips on a route | start_date, end_date, limit, offset |
| Routes | GET | `/v1/routes/{route_id}/hourly` | Route occupancy by weekday x hour | start_date, end_date |
| Routes | GET | `/v1/routes/{route_id}/trends` | Route demand and revenue over time | grain, start_date, end_date |
| Fleet | GET | `/v1/fleet/availability` | Fleet availability and utilisation | start_date, end_date, route_id, depot_id, bus_id |
| Fleet | GET | `/v1/fleet/buses` | List buses with status, health and risk | status, search, band, sort, order, start_date, end_date, route_id, depot_id, bus_id, limit, offset |
| Fleet | GET | `/v1/fleet/composition` | Fleet mix by bus type | — |
| Fleet | GET | `/v1/fleet/maintenance` | Maintenance events (paginated) | severity, issue_type, start_date, end_date, route_id, depot_id, bus_id, limit, offset |
| Fleet | GET | `/v1/fleet/maintenance/summary` | Maintenance by issue type and month | start_date, end_date, route_id, depot_id, bus_id |
| Fleet | GET | `/v1/fleet/{bus_id}/health` | Detailed health report for one bus | start_date, end_date |
| Fleet | GET | `/v1/fleet/{bus_id}/timeseries` | Daily km, trips and energy/km for one bus | start_date, end_date |
| Fleet | GET | `/v1/fleet/{bus_id}/trips` | Recent trips for one bus | start_date, end_date, limit, offset |
| Depots | GET | `/v1/depots` | All depots with operational and charging KPIs | start_date, end_date, route_id, depot_id, bus_id |
| Depots | GET | `/v1/depots/{depot_id}` | One depot: KPIs, charging profile, buses | start_date, end_date |
| Customers | GET | `/v1/customers/analytics` | Customer intelligence metrics | start_date, end_date, route_id, depot_id, bus_id |
| Customers | GET | `/v1/customers/monthly` | Active, new and returning customers per month | start_date, end_date, route_id, depot_id, bus_id |
| Customers | GET | `/v1/customers/payment-methods` | Bookings by payment method | start_date, end_date, route_id, depot_id, bus_id |
| Customers | GET | `/v1/customers/rfm` | RFM segmentation (quintile scores) | — |
| Customers | GET | `/v1/customers/segments` | KPIs by customer segment | — |
| Customers | GET | `/v1/customers/top` | Top customers by lifetime value | segment, limit, offset |
| Finance | GET | `/v1/finance/by-segment` | Revenue and profitability by route demand tier and difficulty | start_date, end_date, route_id, depot_id, bus_id |
| Finance | GET | `/v1/finance/monthly` | Monthly revenue, cost and contribution | start_date, end_date, route_id, depot_id, bus_id |
| Finance | GET | `/v1/finance/revenue-yoy` | Monthly revenue with year-over-year change | start_date, end_date, route_id, depot_id, bus_id |
| Finance | GET | `/v1/finance/summary` | Financial overview | start_date, end_date, route_id, depot_id, bus_id |
| Energy | GET | `/v1/energy/analytics` | Energy analytics summary | start_date, end_date, route_id, depot_id, bus_id |
| Energy | GET | `/v1/energy/anomalies` | Energy anomaly detection results | severity, start_date, end_date, route_id, depot_id, bus_id, limit, offset |
| Energy | GET | `/v1/energy/by-bus-type` | Energy efficiency by bus model | start_date, end_date, route_id, depot_id, bus_id |
| Energy | GET | `/v1/energy/daily` | Daily energy consumption and efficiency | start_date, end_date, route_id, depot_id, bus_id |
| Energy | GET | `/v1/energy/hourly` | Charging and consumption by hour of day | start_date, end_date, route_id, depot_id, bus_id |
| Energy | GET | `/v1/energy/stations` | Charging station utilisation | start_date, end_date, route_id, depot_id, bus_id, limit, offset |
| ML Intelligence | GET | `/v1/ml/demand-forecast` | Hourly passenger demand forecast by route | date, route_id, limit, offset |
| ML Intelligence | GET | `/v1/ml/demand-forecast/backtest` | Forecast vs actual on the held-out test period | route_id |
| ML Intelligence | GET | `/v1/ml/demand-forecast/daily` | Network-level daily demand forecast for the next N days | start, days, route_id |
| ML Intelligence | GET | `/v1/ml/maintenance-risk` | Predictive maintenance risk scores | threshold, risk_level, limit, offset |
| ML Intelligence | GET | `/v1/ml/models` | Model cards: metrics vs baselines, features, limitations | — |
| AI Analyst | POST | `/v1/ai-analyst/query` | Answer a natural-language question from project data | — |
| AI Analyst | GET | `/v1/ai-analyst/suggestions` | Example questions | — |

**AI Analyst.** `POST /v1/ai-analyst/query` body `{"question": "...", "context": {"start_date": null, "end_date": null}}` returns
`answer`, `evidence[]` (metric, value, unit, source_table, source_column, definition, date_range), `rows`, `confidence`,
`query_executed` (the exact SQL, parameters inlined for display) and `interpretation` (the validated plan). The question is
interpreted by Claude (`AI_ANALYST_MODEL`, structured output against a fixed plan schema) when `ANTHROPIC_API_KEY` is set, otherwise by a
rule-based parser. Either way the plan is validated against whitelists, SQL is assembled only from vetted KPI fragments
with bound parameters, and the answer text is rendered from returned rows — the model never writes SQL or numbers (ADR-008).
Relative dates ("last week") are anchored to the last date with data.

## Last Updated

2026-12-23 — v1.0 implementation
