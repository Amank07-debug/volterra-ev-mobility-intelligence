# ARCHITECTURE — VOLTERRA

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        VOLTERRA SYSTEM                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────┐   ┌─────────────────┐   ┌──────────────┐ │
│  │   PUBLIC SITE   │   │  ANALYTICS APP  │   │  POWER BI    │ │
│  │  (Next.js/TS)   │   │ (Next.js/React) │   │  (Desktop)   │ │
│  └───────▲─────────┘   └───────▲─────────┘   └───────▲──────┘ │
│          │                   │                   │            │
│  ┌───────▼─────────┐  ┌────────▼─────────┐  ┌──────▼───────┐ │
│  │  STATIC CONTENT │  │  API GATEWAY     │  │  EXECUTIVE   │ │
│  │  & WEBSITE      │  │  (FastAPI)       │  │  OVERVIEW    │ │
│  └─────────────────┘  └──────────────────┘  └──────────────┘ │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                    FASTAPI BACKEND                        │ │
│  │  ┌─────────────┐  ┌─────────────────────┐  ┌──────────┐ │ │
│  │  │  API LAYER  │  │  ANALYTICS SERVICE  │  │ ML SERVICE │ │ │
│  │  └─────▲───────┘  └────────▲──────────────┘  └─────▲──────┘ │ │
│  │        │                  │                   │            │ │ │
│  │  ┌─────▼─────┐  ┌──────────▼─────────┐  ┌──────▼───────┐ │ │ │
│  │  │  ROUTING  │  │  OPERATIONS SVC    │  │  ENERGY SVC  │ │ │ │
│  │  └───────────┘  └──────────────────────┘  └──────────────┘ │ │ │
│  │        │                  │                   │            │ │ │
│  └────────▼─────┘  ┌──────────▼─────────┐  ┌──────▼───────┘ │ │
│  │              │  POSTGRESQL        │  │  MODEL ARTIFACTS ││
│  │              │  (star schema)     │  │  (XGBoost/LGBM) ││
│  │              └──────────────────────┘  └──────────────────┘│ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                    DATA PIPELINE                          │ │
│  │  ┌─────────────┐  ┌─────────────────────┐  ┌──────────┐ │ │
│  │  │  GENERATION │  │  VALIDATION & CLEANING│ │ TRANSFORMATION │ │
│  │  │  SCRIPT     │  │  (PostgreSQL/TS)    │  │ (Python) │ │ │
│  │  └─────▲───────┘  └────────▲──────────────┘  └─────▲──────┘ │ │
│  │        │                  │                   │            │ │ │
│  │  ┌─────▼─────┐  ┌──────────▼─────────┐  ┌──────▼───────┐ │ │ │
│  │  │  SEEDING  │  │  AGGREGATIONS       │  │ ML FEATURES  │ │ │ │
│  │  │  UTILITY  │  │  & ANALYTICS        │  │   TABLES     │ │ │ │
│  │  └───────────┘  └──────────────────────┘  └──────────────┘ │ │ │
│  └─────────────────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────────────────┤
│                    DATA MODEL (STAR SCHEMA)                     │
│                                                                 │
│                 ┌─────────┐  ┌─────────┐  ┌──────────┐      │ │
│                 │ dim_date  │  │ dim_bus │  │ dim_route│      │ │
│                 └─────────┘  └─────────┘  └──────────┘      │ │
│                     │            │            │              │ │
│                     │            │            │              │ │
│                 ┌─────────┐  ┌─────────┐  ┌──────────┐      │ │
│                 │ dim_depot │  │ dim_time│  │ dim_customer│     │ │
│                 └─────────┘  └─────────┘  └──────────┘      │ │
│                     │            │            │              │ │
│                     │            │            │              │ │
│                 ┌─────────────────────────────────────┐            │ │
│                 │                FACT TABLES                          │ │
│                 │                                               │ │
│                 │ fact_bookings (grain: one booking per row)      │ │
│                 │ ──────────────────────────────────────────────    │ │
│                 │ booking_id, trip_id, customer_id, bus_id,       │ │
│                 │ route_id, depot_id, date_id, time_id,         │ │
│                 │ booking_value, booking_status, booking_time   │ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │ │
│                 │ fact_trips (grain: one trip per row)          │ │
│                 │ ──────────────────────────────────────────────    │ │
│                 │ trip_id, route_id, bus_id, date_id, time_id,    │ │
│                 │ distance, duration, status, etc.               │ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │ │
│                 │ fact_energy (grain: one energy reading per row)│ │
│                 │ ──────────────────────────────────────────────    │ │
│                 │ energy_id, trip_id, bus_id, charging_session_id,│ │
│                 │ kwh_consumed, energy_per_km, session_time, etc.│ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │ │
│                 │ fact_maintenance (grain: one maintenance record │ │
│                 │  one bus-maintenance event per row)               │ │
│                 │ ──────────────────────────────────────────────    │ │
│                 │ maintenance_id, bus_id, date_id, issue_type,     │ │
│                 │ resolved_at, cost, etc.                           │ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │ │
│                 dim_date (grain: one calendar date)       │ │
│                 │ date_id, date, day_of_week, month, quarter,   │ │
│                 │ year, is_weekend, is_peak_hour                  │ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │ │
│                 dim_time (grain: one time slot)           │ │
│                 │ time_id, hour, minute, period (peak/off-peak) │ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │ │
│                 dim_customer (grain: one customer)        │ │
│                 │ customer_id, customer_segment, registration_date│ │
│                 │ lifetime_value, repeat_customer_flag            │ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │ │
│                 dim_bus (grain: one bus)                  │ │
│                 │ bus_id, bus_type, purchase_date, current_mileage│ │
│                 │ battery_health, status                          │ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │ │
│                 dim_route (grain: one route)              │ │
│                 │ route_id, route_name, distance, difficulty,     │ │
│ │ typical_demand, revenue, etc.                              │ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │ │
│                 dim_depot (grain: one depot)              │ │
│                 │ depot_id, location, capacity, etc.               │ │
│                 └──────────────────────────────────────────────    │ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## Technology Stack

| Layer | Technology |
|-------|-----------|
| **Database** | PostgreSQL 15+ |
| **Backend** | FastAPI (Python 3.11+) |
| **Frontend** | Next.js 14+ with React 18+ |
| **Styling** | Tailwind CSS |
| **3D/WebGL** | Three.js + React Three Fiber |
| **Mapping** | Mapbox / deck.gl |
| **ML/Python** | pandas, scikit-learn, XGBoost, LightGBM |
| **BI** | Power BI (desktop + service) |
| **Container** | Docker + docker-compose |
| **Testing** | pytest, Playwright |
| **Data Pipeline** | Python scripts |

## Data Pipeline Architecture

```
Raw / Generated Data
        ↓
validation           ←─  YAML config / parameters
        ↓
cleaning
        ↓
transformation       ←─  ETL scripts (Python/pandas)
        ↓
PostgreSQL (star schema)
        ↓
Analytics Tables
        ↓
ML Features
        ↓
FastAPI endpoints
        ↓
Power BI data source
        ↓
Frontend charts
        ↓
ML model inference
```

## Deployment Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     CLOUD / DEPLOYMENT                       │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────────┐  ┌────────────────────────┐   │
│  │   FRONTEND (Vercel) │  │   BACKEND (Fly/Railway)│   │
│  │   (Next.js static)  │  │   (FastAPI + uvicorn)  │   │
│  └─────────▲───────────┘  └─────────▲───────────────┘   │
│            │                      │                     │
│  ┌─────────▼───────────┐  ┌───────▼─────────────┐ │ │
│  │  POSTGRESQL         │  │  ML MODEL ARTIFACTS │ │ │
│  │  (Supabase/Aiven)   │  │  (S3/MinIO)         │ │ │
│  └─────────────────────┘  └───────────────────────┘ │ │
│                                                 │ │ │
│  ┌─────────────────────┐  ┌─────────────────────┐ │ │
│  │   POWER BI SERVICE   │  │   DOCKER COMPOSE    │ │ │
│  │  (Power BI Service)  │  │   (local/dev)       │ │ │
│  └─────────────────────┘  └─────────────────────┘ │ │
└─────────────────────────────────────────────────────────────┘
```

## Key Design Principles

1. **Single Source of Truth**: All data flows from generated data → pipeline → PostgreSQL → APIs → frontends
2. **Star Schema**: Fact and dimension tables designed for analytical query performance
3. **Reproducibility**: Synthetic data generator is deterministic and seeded
4. **Safety**: All database access uses parameterized queries; no SQL string interpolation
5. **Performance**: Indexes on all foreign keys, frequently filtered columns, and aggregation keys
6. **Fallback**: 3D/WebGL has graceful degradation; Power BI reports have spreadsheet fallback
7. **Documentation**: Every KPI, metric, and model has documented definition and limitations

## Data Model Conventions

### Fact Table Grain (must be documented)

- **fact_bookings**: One row = one booking transaction
- **fact_trips**: One row = one trip instance
- **fact_energy**: One row = one energy consumption reading (per bus per time slot)
- **fact_maintenance**: One row = one maintenance event per bus

### Dimension Table Grain

- **dim_date**: One row = one calendar date
- **dim_time**: One row = one time slot/hour
- **dim_bus**: One row = one bus in the fleet
- **dim_route**: One row = one route definition
- **dim_depot**: One row = one depot facility
- **dim_customer**: One row = one customer/account

### Indexing Strategy

- All foreign key columns indexed
- `dim_date.date_id`, `fact_trips.date_id` frequently queried
- `fact_bookings.bus_id`, `fact_bookings.route_id` for fleet/route queries
- `fact_energy.bus_id` for per-bus energy queries
- Composite indexes for common aggregation patterns

## Last Updated

2026-09-09