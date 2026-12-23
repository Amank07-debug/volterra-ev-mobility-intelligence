# CHANGELOG

## Version 1.0.0 - 2026-12-23

### Added
- **Data layer**: rewritten deterministic generator (`test`/`dev`/`full` profiles, fault episodes, maintenance downtime,
  injected energy anomalies with ground truth), 123-check validator, COPY-based loader with count verification,
  reference analytics SQL, one-command `scripts/run_pipeline.py`.
- **Schema**: dependency-ordered idempotent `schema.sql`; `fact_trips.operating_cost`, `fact_energy.charging_duration_minutes`;
  ML output tables (`ml_model_registry`, `ml_maintenance_risk`, `ml_energy_anomalies`); indexes on every foreign key;
  `refresh_materialized_views()`.
- **API** (FastAPI, 52 endpoints): overview, operations, routes, fleet, depots, customers, finance, energy, ML, meta, KPI catalog,
  health, Prometheus metrics; bearer auth, CORS, GZip, JSON logs with request IDs, TTL cache, structured errors.
- **ML**: demand forecasting, predictive maintenance with Health Score, energy anomaly detection; model cards, registry, generated `docs/ML_RESULTS.md`.
- **AI Analyst**: grounded question answering with evidence, confidence and executed query; optional Claude interpreter (structured output).
- **Frontend**: Next.js public site and 11-section analytics app with server-side API proxy.
- **Power BI**: DAX measures mirroring the API KPIs, Power Query sources, theme, build guide.
- **Ops**: Docker Compose (dev + prod), API Dockerfile, GitHub Actions CI, `.gitignore`.
- **Tests**: 97 pytest tests (data quality, schema, API, ML leakage/baselines).

### Changed
- Docs updated with v1.0 implementation notes (Data Dictionary resolutions, ML deviations, API index, testing, deployment).

### Fixed
- Generator: stale table names in summary, trips/day off by 365×, no maintenance rows, missing entry point.
- Schema: tables created before their references, `fact_bookings.trip_id` wrongly UNIQUE, per-insert MV refresh trigger.

### Known Issues
- Power BI `.pbix` is not in the repo (binary authored in Power BI Desktop); build steps in `src/powerbi/README.md`.
- Demand model: LightGBM does not beat linear regression by the planned 15%; linear regression is selected and reported honestly.

## Version 0.2.0 - 2026-09-09

### Added
- Complete documentation foundation (10 files):
  - PRD.md (product concept, features, scope)
  - ARCHITECTURE.md (system design, star schema, technology stack)
  - DATABASE_SCHEMA.md (ERD, table definitions, relationships, indexing)
  - DATA_DICTIONARY.md (field definitions, KPI definitions, evidence anchoring)
  - ML.md (ML approach, models, feature engineering, pipeline)
  - POWER_BI.md (semantic model, DAX measures, reports)
  - UI_UX.md (design principles, navigation, responsive behavior)
  - API.md (FastAPI endpoint specifications, health check)
  - DEPLOYMENT.md (deployment strategy, CI/CD, monitoring)
  - TESTING.md (testing strategy, test categories, coverage targets)
  - .env.example (environment variable reference)
  - docs/ADR/ (8 architectural decision records)
  - CHANGELOG.md
  - DECISIONS.md
- PostgreSQL schema initialization plan defined
- Synthetic data generator plan defined

### Changed
- Documentation foundation marked as COMPLETE in PROJECT_STATUS.md
- Current task updated to: Initialize PostgreSQL schema and synthetic data pipeline

### Fixed
- PROJECT_STATUS.md updated to reflect documentation completion

### Known Issues
- None at this time