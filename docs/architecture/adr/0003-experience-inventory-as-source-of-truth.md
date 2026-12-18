# ADR-0003: Experience inventory sheet as source of truth

- **Status:** Accepted
- **Date:** 2026-11-18

## Context

An experience inventory already exists as a Google Sheet: career stations, individually selectable experience entries (contribution, result, metric, verification status, limitations) and rules for their use. This structure matches what the requirement-to-evidence mapping needs.

## Decision

The existing experience inventory sheet remains the source of truth. The system reads it and does not migrate it.

When a requirement has no matching evidence, the system asks the candidate. The candidate's answer is written directly to the inventory as a new entry, marked with verification status *confirmed by candidate*, date and a reference to the posting. Every write is recorded in a change log.

## Alternatives considered

- **Migrate to structured files in the repository** — duplicates data and conflicts with P8.
- **Only report gaps** — the inventory would not grow with each application.
- **Write proposals for manual transfer** — adds a manual step without added safety, as the content is the candidate's own statement.

## Consequences

Direct writing is consistent with P1, because the system records the candidate's statement rather than making a decision. The inventory sheet structure becomes part of the contract. The change log makes every addition traceable and reversible.
