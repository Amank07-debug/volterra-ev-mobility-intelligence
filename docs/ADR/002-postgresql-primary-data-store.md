# ADR-002: PostgreSQL as Primary Data Store

**Status**: Accepted

## Context

The project requires an analytical data store capable of handling operational, financial, and energy data for an EV mobility operator. The store must support both transactional and analytical workloads with strong relational integrity.

## Decision

PostgreSQL will be the primary analytical data store for all operational, financial, and energy data.

## Consequences

- Star schema design required for analytics
- Materialized views may be needed for high-performance aggregations
- Data pipeline must handle schema evolution

## Date

2026-09-09
