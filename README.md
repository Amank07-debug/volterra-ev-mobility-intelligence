# VOLTERRA — EV Mobility Intelligence Platform

> **Every Trip. Every Bus. One Intelligent View.**

VOLTERRA is an end-to-end analytics platform for a fictional electric-bus operator: a PostgreSQL star schema fed by a
deterministic synthetic-data generator, a FastAPI analytics API, three ML models evaluated against baselines, a grounded
AI analyst, a Next.js analytics app with a cinematic public site, and a Power BI semantic layer — all reporting the
**same KPI definitions** ([Data Dictionary](docs/DATA_DICTIONARY.md)).

All data is synthetic (seed 42). No real company, person or record is represented.

## What's inside

| Layer | Tech | Where |
|---|---|---|
| Data | PostgreSQL 16 star schema (6 dims, 4 facts, 3 materialized views, ML output tables), numpy generator, 123-check validator | `scripts/` |
| API | FastAPI, SQLAlchemy Core (parameterised SQL only), TTL cache, bearer auth, JSON logs, Prometheus | `src/backend/` |
| ML | Demand forecasting (linear / RF / LightGBM + quantile intervals), predictive maintenance (logistic / LightGBM), energy anomalies (statistical / rolling / Isolation Forest) | `src/ml/` |
| AI Analyst | Question → validated plan (Claude structured output or rule parser) → vetted SQL → answer with evidence | `src/backend/app/analyst.py` |
| Web | Next.js + Tailwind + Recharts + Three.js: public site at `/`, analytics app at `/app` (11 sections) | `src/frontend/` |
| BI | DAX measures, Power Query, theme, build guide | `src/powerbi/` |
| Ops | Docker Compose (db, seed, api, web, pgadmin), prod override, GitHub Actions CI | `docker-compose*.yml`, `infra/`, `.github/` |

**Dev dataset** (2025–2026): 120 buses · 30 routes · 12 depots · 20,000 customers · 271,608 trips · 681,892 bookings ·
361,294 energy readings · 1,288 maintenance events.

**ML results** (held-out test split, details in [ML_RESULTS](docs/ML_RESULTS.md)): demand MAE 21% below persistence with
97% interval coverage; maintenance ROC-AUC 0.645 vs 0.589 baseline; energy anomalies F1 0.98 against injected ground truth.

## Quick start — Docker

```bash
docker compose up --build
```

First start generates the dev dataset, validates it, loads PostgreSQL and trains the models (~3–4 minutes), then serves:

- Web app: http://localhost:3000 (analytics app at `/app`)
- API docs: http://localhost:8000/docs · health: `/v1/health` · metrics: `/metrics`
- pgAdmin (optional): `docker compose --profile admin up pgadmin` → http://localhost:5050

## Quick start — local

Requires Python 3.11+, PostgreSQL 15+, Node 22.

```bash
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# 1. data + models (profiles: test | dev | full)
python scripts/run_pipeline.py --profile dev --database-url postgresql://postgres:postgres@localhost:5432/volterra

# 2. API
cd src/backend && DATABASE_URL=postgresql://postgres:postgres@localhost:5432/volterra uvicorn app.main:app --reload

# 3. web (new terminal)
cd src/frontend && npm install && npm run dev            # BACKEND_URL defaults to http://localhost:8000
```

Individual steps: `scripts/generate_data.py`, `scripts/validate_data.py`, `scripts/load_to_db.py --reset`,
`python -m volterra_ml.train` (with `PYTHONPATH=src/ml`).

### AI Analyst with Claude (optional)

The analyst works without any key (rule-based interpreter). To let Claude interpret free-form questions, set
`ANTHROPIC_API_KEY` for the API (default model `claude-opus-5-6`, override with `AI_ANALYST_MODEL`):

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Claude only fills a fixed JSON plan (intent, metric, dimension, period); the API validates it, runs vetted parameterised SQL
and writes the answer from the returned rows, so every number is traceable to `evidence` and `query_executed`.

## Tests

```bash
pytest tests/unit                                                          # no database needed
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/volterra_test pytest   # full suite (97 tests, ~30 s)
```

See [TESTING](docs/TESTING.md). CI runs lint, the full suite against PostgreSQL, the frontend build and the Docker build.

## Project structure

```
VOLTERRA/
├── scripts/            generate_data.py · validate_data.py · load_to_db.py · run_pipeline.py · schema.sql · analytics_queries.sql
├── src/
│   ├── backend/app/    main.py · config.py · db.py · kpis.py (KPI source of truth) · deps.py · analyst.py · ml_service.py · routers/
│   ├── ml/volterra_ml/ demand.py · maintenance.py · anomaly.py · health.py · train.py
│   ├── frontend/       Next.js app (public site + /app analytics)
│   └── powerbi/        measures.dax · queries.pq · volterra-theme.json · README.md
├── tests/              unit/ · integration/ (schema, API, ML)
├── infra/              api.Dockerfile
├── docs/               PRD, architecture, schema, data dictionary, API, ML (+ generated ML_RESULTS), Power BI, UI/UX, testing, deployment, ADRs
└── docker-compose.yml · docker-compose.prod.yml · .env.example
```

`data/` and `models/` are generated and git-ignored.

## Documentation

[PRD](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Database schema](docs/DATABASE_SCHEMA.md) ·
[Data dictionary](docs/DATA_DICTIONARY.md) · [API](docs/API.md) · [ML](docs/ML.md) · [ML results](docs/ML_RESULTS.md) ·
[Power BI](docs/POWER_BI.md) · [UI/UX](docs/UI_UX.md) · [Testing](docs/TESTING.md) · [Deployment](docs/DEPLOYMENT.md) ·
[Decisions](docs/DECISIONS.md) · [Status](docs/PROJECT_STATUS.md) · [Changelog](CHANGELOG.md)
