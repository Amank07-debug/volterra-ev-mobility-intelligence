# ADR-007: ML with Baseline Comparison

**Status**: Accepted

## Context

ML model complexity must be justified by measurable performance improvements. Without baselines, there is no way to validate whether more complex models add value.

## Decision

All ML models must be compared against a simple baseline before considering more complex models.

## Consequences

- Demand forecasting requires baseline comparison
- Predictive maintenance requires baseline comparison
- Model selection is based on documented metrics

## Date

2026-09-09
