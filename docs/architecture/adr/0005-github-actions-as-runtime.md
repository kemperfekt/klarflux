# ADR-0005: GitHub Actions as runtime

- **Status:** Accepted
- **Date:** 2026-11-18

## Context

The system must run on a schedule and on demand, without operating a server, with visible run history.

## Decision

The system runs as GitHub Actions workflows (scheduled and manually triggered). Secrets are stored as GitHub Actions secrets.

## Alternatives considered

- **Own computer or home server** — requires operation and availability.
- **Google Apps Script** — close to the sheet, but limited in runtime and AI integration; weak as a reference.
- **Cloud server** — operation effort and cost.

## Consequences

No server to operate. Run history is visible per workflow run. The free minute quota for private repositories is sufficient for the expected load. Persistent state between runs must live outside the runner (e.g. in the sheet or a committed/stored artefact) — to be decided in a later ADR.
