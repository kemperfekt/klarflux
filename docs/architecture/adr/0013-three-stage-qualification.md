# ADR-0013: Three-stage qualification

- **Status:** Accepted
- **Date:** 2026-11-23

## Context

Retrieval (ADR-0012) will capture more postings than before. In the predecessor solution, coarse and fine qualification were mixed: every posting was treated as a candidate for detailed review. As a result, almost the entire posting inventory remained unqualified and each run exhausted its budget on detailed checks.

Without a cheap intermediate filter, better retrieval would flood the candidate instead of producing a selection.

## Decision

Klarflux processes postings in three stages:

1. **Retrieval** — automatic, daily, new postings only.
2. **Coarse qualification** — automatic filter for postings that are fundamentally out of question.
3. **Fine qualification** — review with the candidate, in dialogue, leading to the decision whether to apply.

Coarse qualification starts with **keyword rules** maintained by the candidate in the sheet: matching role titles or keywords, exclusion terms, location or remote. It is part of the MVP.

Coarse qualification follows P9:

- Filtered-out postings are never deleted; they stay in the posting inventory with the rule that filtered them.
- When in doubt, a posting passes.
- The run log shows per run how many postings passed or were filtered out, and by which rule.

AI-based refinement and rules derived from the candidate's history, applications and role dialogue follow in later increments.

## Alternatives considered

- **AI-based coarse qualification from the start** — higher cost and less transparency before the simple approach has been tried.
- **No coarse qualification** — floods the review queue; repeats the predecessor's failure mode.

## Consequences

- The MVP is deterministic and incurs almost no AI cost.
- Keyword rules can over-filter or under-filter; spot checks of filtered-out postings are part of the success criteria.
- The rule model must later support AI-based and derived rules without breaking candidate-maintained keyword rules.
- Keyword rules are written by the candidate, so they need no separate approval step (consistent with P1 and ADR-0008).
