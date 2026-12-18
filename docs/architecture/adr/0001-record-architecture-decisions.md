# ADR-0001: Record architecture decisions

- **Status:** Accepted
- **Date:** 2026-11-18

## Context

The project is intended as a reference for professional, AI-assisted software development. Without recorded reasoning, decisions made in conversations are lost and the result is indistinguishable from an ad-hoc prototype.

## Decision

We record significant architecture decisions as ADRs in `docs/architecture/adr/`, using a short MADR format, from the first commit onwards.

## Alternatives considered

- **Wiki pages** — separated from the code and its history.
- **No formal records** — reasoning gets lost; not acceptable for a reference project.

## Consequences

Each significant change includes an ADR or references an existing one. Accepted ADRs are not edited; changes are made through superseding records.
