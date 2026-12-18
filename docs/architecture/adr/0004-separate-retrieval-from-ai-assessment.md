# ADR-0004: Separate deterministic retrieval from AI assessment

- **Status:** Accepted; MVP note amended by [ADR-0012](0012-mvp-starts-with-retrieval.md)
- **Date:** 2026-11-18

## Context

In the predecessor solution, a chat assistant performed both retrieval and assessment based on long prose instructions, including detailed fetching procedures (API calls, pagination, embedded JSON extraction). Whether these procedures were followed in a scheduled run could not be verified, and every run consumed model capacity on routine work.

## Decision

Retrieval, pagination, deduplication and storage are implemented as deterministic code. The AI model receives only new or changed postings and performs the assessment.

For the MVP, input comes from the existing pipeline sheets and manual entries; source connectors follow later as pluggable modules.

## Alternatives considered

- **Agent with web tools does everything** — opaque, non-reproducible, expensive; conflicts with P4 and P5.

## Consequences

Runs become reproducible and verifiable. AI cost scales with new postings, not with the size of the inventory. Each new source requires a connector module.
