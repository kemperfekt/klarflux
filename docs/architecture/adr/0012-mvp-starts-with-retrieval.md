# ADR-0012: MVP starts with retrieval

- **Status:** Accepted
- **Date:** 2026-11-23
- **Amends:** [ADR-0004](0004-separate-retrieval-from-ai-assessment.md) (MVP note)

## Context

The MVP was initially scoped as the assessment core, with retrieval left to the predecessor solution (prompt-based search in a chat assistant). A review of the predecessor's operating sheet showed that retrieval, not assessment, is the current constraint to productive use (D1):

- Scope had to be reduced to e-mail alerts only; other registered sources are no longer queried in daily runs.
- Of the registered source positions, only part is readable; a significant share is partially readable or blocked.
- Almost the entire posting inventory has never been qualified; the review queue holds a growing backlog.
- Daily runs end at a fixed tool-call budget; recent runs produced no new pipeline entries.
- An attempt to add sources caused the run to re-process all known postings and exhaust the budget.
- The predecessor itself records that no complete end-to-end run has been verified.

Assessment of individual postings, by contrast, works acceptably in the predecessor solution.

These are exactly the failure modes ADR-0004 attributes to procedures written as prose instructions.

## Decision

The MVP implements **retrieval**: a source register in the sheet, source connectors for the first source types, incremental collection with deduplication, per-source status, handover to the posting inventory and review queue, run log and drop warning.

Assessment of new postings remains with the predecessor solution for now. The assessment core becomes the next increment; decisions already taken for it are kept in the vision.

## Alternatives considered

- **Assessment core first (original plan)** — does not relieve the current constraint; relevant postings would still be missed.
- **Retrieval and assessment together** — larger first increment, later proof of value.

## Consequences

- The first increment proves value where the risk is highest: missing relevant postings.
- The sheet structure of posting inventory, review queue and source register becomes part of the contract with the predecessor solution.
- Once retrieval delivers more postings, assessment throughput is expected to become the next constraint, which triggers the next increment.
- ADR-0003 (experience inventory) and ADR-0008 (human approval) remain valid and apply from the next increment.
