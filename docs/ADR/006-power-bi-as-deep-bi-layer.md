# ADR-006: Power BI as Deep BI Layer

**Status**: Accepted

## Context

Executive and analytical users need advanced BI capabilities (DAX, drill-through, tooltips, slicers) beyond what the web application provides.

## Decision

Power BI will serve as the deep BI layer, complementing rather than replacing the web application.

## Consequences

- Semantic model must align with the star schema
- DAX measures must match API and application metrics
- Power BI data source must connect to PostgreSQL

## Date

2026-09-09
