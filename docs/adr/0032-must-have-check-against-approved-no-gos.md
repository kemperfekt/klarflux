# ADR-0032: Must-have check against approved no-gos

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

Coarse qualification (ADR-0013) filters by keyword rules on title and location; role fit (ADR-0020) judges whether the kind of role fits and is lenient by design. Neither checks the posting's must-haves. In the shortlist review of 2026-12-06, 20 of 21 employers rated *fits* were dismissed, mostly for must-haves the candidate rules out (technical depth, travel, mandatory platform or domain). A manual pre-filter on 2026-12-07 dismissed 117 of 236 open postings from title, location and role fit reason alone. Reviewing such postings is the current constraint (D1).

## Decision

Qualification gets a must-have check between keyword rules and role fit:

1. **Facts by AI, judgement by code.** A small model extracts stated facts from the posting text only (technical depth, mandatory platform or domain, language, travel share with destination and overnight stays, place of presence, contract type, seniority, salary range). Code compares them with the candidate's no-gos and gives `conflict` with the no-go and a reason, `unclear` or `clear` (P4).
2. **No-gos are approved by the candidate.** They live in the tab `no_gos` of the Klarflux sheet; only rows with status `active` count (P1, ADR-0008). Their values never enter the repository or the prompt.
3. **Unknown never conflicts.** A missing text, missing fact or invalid answer gives `unclear` (P9). Learnable technology, platforms or domains are a growth area, not a conflict.
4. **Shadow mode first.** Results are stored but have no effect until a validation against the candidate's past verdicts shows no kept posting with `conflict` and the candidate approves.
5. **Hiding stays reversible.** Once enabled, postings with `conflict` leave the shortlist and role fit and are listed with their reason; the candidate checks samples weekly. Postings are never deleted.

## Alternatives considered

- **Stricter role fit prompt** — mixes facts and judgement in one answer, is hard to test and cannot explain which no-go applies.
- **More keyword rules only** — titles rarely state must-haves; the posting text is needed.
- **AI decides the conflict itself** — less transparent and not testable against fixed values; personal values would enter the prompt.
- **Show the result as information only** — keeps the review load the check is meant to remove.

## Consequences

- Fewer postings to review and fewer role fit calls; one extra small model call per posting with text.
- Postings without text (alert postings) stay `unclear` until their text can be obtained (H15, #216).
- Wrongly hidden postings are possible; the validation gate and the weekly sample are the safeguards, P9's "hard exclusions are rare and explicit" is met by the approved list of ten no-gos.
- Extends ADR-0013 (does not supersede it). Implemented in #212 and #215; #156 is closed by #215.
