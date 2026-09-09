# ADR-004: FastAPI Backend

**Status**: Accepted

## Context

The backend needs a modern Python framework that provides automatic API documentation, strong type validation, and high performance for data-intensive applications.

## Decision

The backend will use FastAPI for all API endpoints.

## Consequences

- Pydantic models for request/response validation
- SQLAlchemy or async database access for PostgreSQL
- OpenAPI documentation generated automatically

## Date

2026-09-09
