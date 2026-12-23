# TESTING STRATEGY — VOLTERRA

## Overview

This document defines the testing strategy for the VOLTERRA project. Testing covers data quality, schema validation, API correctness, ML model validation, and frontend component behavior.

## Test Structure

```
tests/
├── unit/
│   ├── test_schema.py       # Database schema validation
│   ├── test_data_quality.py # Synthetic data quality checks
│   ├── test_ml_features.py  # ML feature validation
│   └── test_utils.py        # Utility function tests
├── integration/
│   ├── test_api.py          # API endpoint tests
│   ├── test_database.py     # Database integration tests
│   └── test_ml_pipeline.py  # ML pipeline end-to-end tests
├── e2e/
│   ├── test_dashboard.py    # Frontend dashboard flows (Playwright)
│   └── test_maps.py         # Map interaction tests (Playwright)
└── conftest.py              # Shared test fixtures
```

## Testing Tools

| Layer | Framework |
|-------|-----------|
| Backend unit tests | pytest |
| API integration tests | pytest + httpx |
| ML validation tests | pytest + scikit-learn assertions |
| Frontend component tests | Playwright / React Testing Library |
| End-to-end browser tests | Playwright |
| SQL validation | sqlfluff |

## Test Categories

### 1. Schema Validation Tests

Verifies that the PostgreSQL schema matches the documented design in DATABASE_SCHEMA.md.

**What is tested:**
- All tables exist with correct names
- All columns exist with correct data types
- Primary keys are defined
- Foreign key relationships are enforced
- Indexes exist on all foreign key columns
- Materialized views can be refreshed

**Run command:**
```bash
pytest tests/unit/test_schema.py
```

**Key fixtures:**
- `db_connection` — live PostgreSQL connection with test data

### 2. Data Quality Tests

Verifies that synthetic data meets quality standards and matches the documented definitions in DATA_DICTIONARY.md.

**What is tested:**
- Null and range checks on all fact table columns
- Referential integrity (every FK has a matching PK)
- Grain compliance (one row per grain as defined)
- KPI values fall within expected ranges
- Seasonality and peak hour patterns are present
- No negative monetary values
- Date/time dimensions cover expected range

**Run command:**
```bash
pytest tests/unit/test_data_quality.py
```

**Key fixtures:**
- `loaded_data` — database loaded with seed synthetic data

### 3. ML Feature Validation Tests

Verifies that ML features are correctly engineered and labeled.

**What is tested:**
- Temporal features are correctly derived from dim_date and dim_time
- Route features join correctly to dim_route
- Bus features come from dim_bus with current values
- No data leakage in time-series splits
- Baseline model performance meets minimum thresholds
- Candidate models improve upon at least one baseline

**Run command:**
```bash
pytest tests/unit/test_ml_features.py
```

**Key fixtures:**
- `ml_dataset` — feature matrix and labels ready for training

### 4. API Integration Tests

Verifies that API endpoints return correct, well-formed responses.

**What is tested:**
- All endpoints return HTTP 200 (or expected error codes)
- Response JSON matches documented schema
- Pagination works correctly (limit/offset)
- Query parameters filter appropriately
- KPI values in responses match DATA_DICTIONARY.md definitions
- Authentication is enforced
- Error responses are structured correctly

**Run command:**
```bash
pytest tests/integration/test_api.py
```

**Key fixtures:**
- `api_client` — httpx client pointing to test server
- `sample_data` — deterministic dataset with known KPI values

### 5. Database Integration Tests

Verifies database operations and queries work as expected.

**What is tested:**
- Fact-to-dimension joins return expected row counts
- Materialized views produce correct aggregate values
- Index-backed queries are performant
- Soft deletes maintain referential integrity

**Run command:**
```bash
pytest tests/integration/test_database.py
```

### 6. Frontend Component Tests

Verifies UI components render and behave correctly.

**What is tested:**
- KPI cards display correct values
- Charts render with expected data points
- Tables sort and paginate correctly
- Filters update views correctly
- 3D/WebGL components degrade to 2D fallback
- Responsive layout at all breakpoints

**Run command:**
```bash
pytest tests/e2e/test_dashboard.py
```

### 7. End-to-End Flow Tests

Verifies complete user workflows from frontend through API to database.

**What is tested:**
- User navigates to route analytics and sees data
- AI Analyst returns evidence-backed answers
- ML Intelligence page shows forecast with confidence intervals
- Power BI embedded reports load correctly
- Export to CSV/PDF works

**Run command:**
```bash
pytest tests/e2e/
```

## Test Data Strategy

- All tests use deterministic, seeded synthetic data
- No real customer data is used in any environment
- Test fixtures are shared via `conftest.py`
- Integration tests run against a dedicated test PostgreSQL database
- Database is reset between test runs for isolation

## CI Integration

All tests run automatically on every pull request:

```yaml
# Simplified CI workflow
- Run linting (ruff, eslint, sqlfluff)
- Run unit tests (pytest tests/unit/)
- Run schema validation (pytest tests/unit/test_schema.py)
- Run data quality tests (pytest tests/unit/test_data_quality.py)
- Run ML validation tests (pytest tests/unit/test_ml_features.py)
- Run API integration tests (pytest tests/integration/)
- Run frontend tests (pytest tests/e2e/)
```

**Threshold**: All tests must pass. No merge is permitted with failing tests.

## Test Environment

| Environment | Database | API | Frontend | Purpose |
|-------------|----------|-----|----------|---------|
| Local Dev | Docker Compose | localhost:8000 | localhost:3000 | Development, manual QA |
| CI | Ephemeral container | Ephemeral | Ephemeral | Automated testing |
| Staging | Supabase/Aiven | Fly.io | Vercel | Pre-production validation |
| Production | Supabase/Aiven | Fly.io | Vercel | Live application |

## Test Coverage Targets

| Layer | Coverage Target |
|-------|----------------|
| Backend API | 90% line coverage |
| Database (queries, schema) | 100% of documented queries tested |
| ML features | 100% of documented features validated |
| Frontend components | 80% of critical paths tested |

## Continuous Validation

Beyond unit tests, the following are validated continuously:

- **Schema compliance**: Database schema matches DATABASE_SCHEMA.md
- **KPI consistency**: Same definition used in API, Power BI, and frontend
- **ML baseline comparison**: Models must beat at least one baseline
- **Documentation sync**: Any new endpoint or KPI triggers a documentation update requirement

## Running the Tests (v1.0)

```bash
pip install -r requirements-dev.txt
# Unit tests (data quality, generator determinism) run without a database:
pytest tests/unit
# Integration tests (schema, API, ML pipeline) need an empty PostgreSQL database they can reset:
export TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/volterra_test
pytest
```

The session fixtures generate the `test` profile (6 months, 15 buses), load it, train all three models into a temp dir
and start the API in-process with caching and auth disabled. ~30 s end to end; 97 tests.

| Suite | File | Covers |
|---|---|---|
| Data quality | `tests/unit/test_data_quality.py` | 123 validator checks pass, determinism (same seed ⇒ identical files), validator catches broken data |
| Schema | `tests/integration/test_database.py` | documented columns exist, every FK indexed & enforced, MV refresh equals facts, every reference query runs |
| API | `tests/integration/test_api.py` | every endpoint returns the envelope, KPI values equal the Data Dictionary SQL, filters, pagination, 404/422 shapes, sort whitelist, auth, grounded AI analyst, `/metrics` |
| ML | `tests/integration/test_ml_pipeline.py` | no leakage (encodings on train only; maintenance features unchanged when future data is removed), models beat baselines, anomaly recall, health score monotonicity |

Frontend: `npm run lint` and `npm run build` in `src/frontend` (type-check). CI runs everything in `.github/workflows/ci.yml`.

## Last Updated

2026-12-23 — v1.0 implementation
