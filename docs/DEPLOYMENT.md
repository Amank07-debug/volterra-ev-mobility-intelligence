# DEPLOYMENT — VOLTERRA

## Overview

This document defines the deployment strategy for the VOLTERRA system. The project supports both local development (Docker Compose) and cloud deployment (hybrid approach).

## Environment Variables

All secrets and configuration values are stored in environment variables. A `.env.example` file is provided at the repository root for reference. Never commit `.env` files with real secrets to version control.

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://postgres:postgres@db:5432/volterra` | Yes |
| `DATABASE_HOST` | PostgreSQL host | `db` | Yes |
| `DATABASE_PORT` | PostgreSQL port | `5432` | Yes |
| `DATABASE_NAME` | PostgreSQL database name | `volterra` | Yes |
| `DATABASE_USER` | PostgreSQL user | `postgres` | Yes |
| `DATABASE_PASSWORD` | PostgreSQL password | - | Yes |
| `API_HOST` | FastAPI bind host | `0.0.0.0` | No |
| `API_PORT` | FastAPI bind port | `8000` | No |
| `API_WORKERS` | Number of Uvicorn workers | `4` | No |
| `FRONTEND_URL` | Allowed CORS origin (frontend) | `http://localhost:3000` | Yes |
| `ML_MODEL_DIR` | Path to ML model artifacts | `/app/models` | Yes |
| `POWERBI_REPORT_URL` | Power BI embed URL template | - | No |
| `LOG_LEVEL` | Logging level | `INFO` | No |

## Technology Stack Deployment Mapping

| Layer | Local (Docker Compose) | Cloud |
|-------|------------------------|-------|
| Database | PostgreSQL 15 in container | Supabase / Aiven |
| Backend | FastAPI + Uvicorn in container | Fly.io / Railway |
| Frontend (Next.js) | Next.js in container | Vercel |
| ML Models | Local files in /app/models | S3 / MinIO |
| Power BI | Power BI Desktop (local) | Power BI Service |

## Docker Configuration

The project uses Docker Compose for local development and reproducible environments.

### Local Development

```bash
docker-compose up --build
```

Services:
- `db` — PostgreSQL 15 with persistent volume
- `api` — FastAPI backend with auto-reload
- `web` — Next.js frontend with hot reload
- `admin` — pgAdmin for database management

### Production (Docker Compose)

```bash
docker-compose -f docker-compose.prod.yml up --build -d
```

Production compose includes:
- Multi-stage builds for smaller images
- Production environment variables
- External volumes for Postgres data
- Health checks on all services

## CI/CD Pipeline (Planned)

### Source Control

- `main` branch — production-ready, deployed automatically
- `develop` branch — staging environment
- Feature branches — PRs required for merge

### Pipeline Stages

```
1. Linting
   ├── Python (ruff/flake8)
   ├── TypeScript (eslint/prettier)
   └── SQL (sqlfluff)

2. Testing
   ├── Unit tests (pytest)
   ├── Schema validation tests
   ├── API integration tests
   └── Frontend component tests (Playwright)

3. Security Scanning
   ├── SAST (bandit, semgrep)
   ├── Dependency scanning (pip-audit, npm audit)
   └── Container scanning (trivy)

4. Build
   ├── Backend Docker image
   ├── Frontend production build
   └── ML model artifact packaging

5. Deployment
   ├── Staging (on develop branch)
   └── Production (on main branch)
```

## Cloud Deployment Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     CLOUD / DEPLOYMENT                       │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────────┐  ┌────────────────────────┐   │
│  │   FRONTEND (Vercel) │  │   BACKEND (Fly.io)      │   │
│  │   (Next.js static)  │  │   (FastAPI + Uvicorn)   │   │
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
└─────────────────────────────────────────────────────────────────┘
```

## Data Pipeline Deployment

The synthetic data generator, validation, and ETL pipeline run as:

- **Local dev**: Python scripts run manually or via Docker
- **CI**: Runs on every push to validate data quality
- **Production**: Scheduled via cron or CI runner nightly at 03:00 UTC

Pipeline steps:
1. `scripts/generate_data.py` — Generate synthetic data
2. `scripts/validate_data.py` — Validate schema and data quality
3. `scripts/load_to_db.py` — Load into PostgreSQL
4. `scripts/train_ml_models.py` — Train/retrain ML models
5. Materialized views refreshed at 03:00 UTC

## Monitoring & Observability

### Health Checks
- Backend: `/v1/health` endpoint (checks DB and ML model load status)
- Database: Connection pool health
- Frontend: `/api/health` (proxied to backend)

### Logging
- Structured JSON logs with correlation IDs
- Logs written to stdout/stderr for container capture
- Retention: 30 days local, 90 days in cloud

### Metrics
- Prometheus + Grafana (self-hosted) or cloud-native equivalent
- Key dashboards: API latency, DB performance, ML inference, business KPIs

## Security

- All API traffic over HTTPS (TLS termination at load balancer)
- CORS configured for trusted origins only
- Database credentials never in code — always via secrets/env vars
- Input validation on all API endpoints (Pydantic models)
- Parameterized SQL queries (no string interpolation)

## Backup & Recovery

| Data | Backup Frequency | Retention | Method |
|------|------------------|-----------|--------|
| PostgreSQL | Daily | 30 days | `pg_dump` to cloud storage |
| ML Model Artifacts | On retrain | 10 versions | Versioned in S3/MinIO |
| Power BI Reports | On export | 10 versions | Exported .pbix to storage |

## Rollback Strategy

- Database: Point-in-time recovery from backups
- Backend: Rollback to previous Docker image tag
- Frontend: Rollback previous deployment on Vercel
- ML Models: Rollback to previous artifact version

## Last Updated

2026-09-09
