# ADR-0002: Google Sheets as user interface

- **Status:** Accepted
- **Date:** 2026-11-18

## Context

The MVP must prove the value of the core analysis, not of a user interface. The candidate already works with Google Sheets for the job pipeline and the experience inventory.

## Decision

Google Sheets is the user interface for the MVP, optionally extended with Google Forms for structured input. The system reads from and writes to defined tabs. Internal processing state may be held separately; the sheet shows pipeline, assessments, feedback, rule proposals and run log.

## Alternatives considered

- **Daily e-mail report** — passive; feedback would need another channel.
- **Custom web or mobile UI** — effort without proving the core; conflicts with P3.

## Consequences

No UI code in the MVP. The interface remains replaceable (P6), so sheet access is encapsulated behind an adapter. Sheet structure becomes part of the contract and must be documented.
