# ARCHITECTURAL DECISIONS

## Decision Record Format

Each decision follows the ADR (Architectural Decision Record) format. See the ADR directory for individual records.

## Current Decisions

### ADR-001: Single Source of Truth

**Status**: Accepted

The repository is the single source of truth for the VOLTERRA project. All implementation work, documentation, and decisions must be recorded in the repository.

**Rationale**: Ensures all AI agents (Claude Code and Codex) work from the same codebase and documentation, preventing parallel or divergent implementations.

**Consequences**:
- All work is tracked in the repository
- Documentation must be updated alongside code changes
- No offline or parallel implementations are permitted

### ADR-002: PostgreSQL as Primary Data Store

**Status**: Accepted

PostgreSQL will be the primary analytical data store for all operational, financial, and energy data.

**Rationale**: PostgreSQL provides strong relational integrity, analytical query performance, and is suitable for both transactional and analytical workloads.

**Consequences**:
- Star schema design required for analytics
- Materialized views may be needed for high-performance aggregations
- Data pipeline must handle schema evolution

### ADR-003: Synthetic Data Generation

**Status**: Accepted

All data will be generated using a reproducible synthetic data generator.

**Rationale**: Ensures reproducibility, avoids confidential data, and allows for consistent testing and demo scenarios.

**Consequences**:
- Generator must be deterministic (seeded)
- Data relationships must be realistic (seasonality, peak hours, repeat customers)
- Validation tests must verify data quality

### ADR-004: FastAPI Backend

**Status**: Accepted

The backend will use FastAPI for all API endpoints.

**Rationale**: FastAPI provides automatic API documentation, strong type validation, and high performance for data-intensive applications.

**Consequences**:
- Pydantic models for request/response validation
- SQLAlchemy or async database access for PostgreSQL
- OpenAPI documentation generated automatically

### ADR-005: Next.js Frontend

**Status**: Accepted

The frontend will use Next.js with React for both the public website and analytics application.

**Rationale**: Provides strong performance, SEO, and developer experience, with a single framework for both layers.

**Consequences**:
- App Router structure
- Server-side rendering where appropriate
- Client-side interactivity for dashboards and maps

### ADR-006: Power BI as Deep BI Layer

**Status**: Accepted

Power BI will serve as the deep BI layer, complementing rather than replacing the web application.

**Rationale**: Power BI provides advanced BI capabilities (DAX, drill-through, tooltips, slicers) that are valuable for executive and analytical users.

**Consequences**:
- Semantic model must align with the star schema
- DAX measures must match API and application metrics
- Power BI data source must connect to PostgreSQL

### ADR-007: ML with Baseline Comparison

**Status**: Accepted

All ML models must be compared against a baseline.

**Rationale**: Ensures model complexity is justified by measurable performance improvements.

**Consequences**:
- Demand forecasting requires baseline comparison
- Predictive maintenance requires baseline comparison
- Model selection is based on documented metrics

### ADR-008: AI Analyst with Grounded Answers

**Status**: Accepted

The AI Analyst must answer questions using actual project data.

**Rationale**: Prevents hallucination and ensures answers are grounded in real data.

**Consequences**:
- Query interpretation layer required
- Evidence must be provided with answers
- Metrics must be documented and consistent

## Future Decisions

- Decision records for future architectural decisions will be added to the ADR directory
- Each decision will include status, rationale, consequences, and date

## Last Updated

2026-09-09