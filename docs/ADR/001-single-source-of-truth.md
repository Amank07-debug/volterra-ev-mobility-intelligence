# ADR-001: Single Source of Truth

**Status**: Accepted

## Context

The VOLTERRA project involves multiple AI agents (Claude Code and Codex) and must avoid divergent implementations. Without a single source of truth, parallel work could create inconsistent code, documentation, and data models.

## Decision

The repository is the single source of truth for the VOLTERRA project. All implementation work, documentation, and decisions must be recorded in the repository.

## Consequences

- All work is tracked in the repository
- Documentation must be updated alongside code changes
- No offline or parallel implementations are permitted

## Date

2026-09-09
