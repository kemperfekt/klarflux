# ADR-0007: Pay-per-use LLM API with budget cap

- **Status:** Accepted
- **Date:** 2026-11-18

## Context

The predecessor solution runs within a chat subscription whose usage limits are quickly exhausted. Higher subscription tiers cost many times the expected actual usage.

## Decision

AI is accessed via provider APIs billed per use. Provider and model are configuration (P6). A budget cap is enforced at the provider and within the system; when reached, the system stops and notifies the candidate.

The cap is set after a one-week test run based on measured consumption. During the test week, a low safety limit applies.

## Alternatives considered

- **Higher subscription tier** — disproportionate fixed cost.
- **No cap** — risk of runaway cost through errors or loops.

## Consequences

Cost per run is recorded in the run log. Model choice per task (e.g. a cheaper model for pre-screening, a stronger one for detailed assessment) is decided in a later ADR based on test results.
