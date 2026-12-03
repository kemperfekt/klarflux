# ADR-0006: Private repository until public-readiness review

- **Status:** Superseded by ADR-0029
- **Date:** 2026-11-18

## Context

The repository is meant to become a public reference project. In public repositories, GitHub Actions run logs are publicly visible. The system processes personal data (experience, constraints, assessments).

## Decision

The repository starts private. It is made public only after a review confirms that no personal data is contained in code, history, configuration or logs.

From the start, CI logs contain technical information only; content-related logs are written to the candidate's sheet (P8). A license is chosen before going public.

## Alternatives considered

- **Public from the start** — risk of leaking personal data through logs or mistakes.
- **Two repositories (public code, private runner)** — more complexity than needed now.

## Consequences

Going public later is a configuration change, not a refactoring. The public-readiness review becomes a checklist item before publication.
