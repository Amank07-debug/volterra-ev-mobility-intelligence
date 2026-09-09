# ADR-003: Synthetic Data Generation

**Status**: Accepted

## Context

The project must avoid using confidential or proprietary data while ensuring reproducible, consistent test and demo scenarios with realistic relationships.

## Decision

All data will be generated using a reproducible synthetic data generator.

## Consequences

- Generator must be deterministic (seeded)
- Data relationships must be realistic (seasonality, peak hours, repeat customers)
- Validation tests must verify data quality

## Date

2026-09-09
