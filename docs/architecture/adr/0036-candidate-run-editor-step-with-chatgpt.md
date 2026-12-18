# ADR-0036: Candidate-run editor step with ChatGPT for application documents

- **Status:** Accepted (2026-12-18)
- **Date:** 2026-12-18

## Context

The spec *Application documents* (behaviour 5) planned a second model only if measurement showed that style was still the main reason for rework (spike 0011, #290). In the first two applications under the spec (2026-12-18) the candidate gave the frozen Claude draft to ChatGPT with his own editor prompt. The editor rewrote wording, order and transitions in the letter and smoothed the CV; it also checked content consistency against the posting and the candidate's own profile. The candidate judged the result clearly better and decided that ChatGPT revises every draft from now on. He also found that style and content consistency cannot be separated into two steps.

Checked facts from the two cases:

- Both drafts were usable as a base; the editor revised them, it did not replace them.
- The editor added or sharpened three statements that were not in the inventory entries the draft used. The candidate confirmed all three; one was already in another inventory entry, two led to inventory updates.
- The editor introduced one typo; page limits held.

Forces: P1 (the candidate decides and sends; the system takes no external action), P3 and P8 (data minimisation, no personal data in the repository), ADR-0016 (data protection assessment; point 5 accepts only API terms that exclude training on inputs), ADR-0035 §5 (a second provider needs the owner's approval and an entry in the data protection assessment).

## Decision

1. **The editor step is run by the candidate, not by the system.** After the frozen Claude draft exists, the candidate gives CV, letter and posting to ChatGPT in his own account, with his editor prompt. Klarflux does not call the OpenAI API and holds no OpenAI key. This keeps P1: the system sends nothing to a third service.
2. **Data that leaves:** the candidate's own CV and letter, the posting text or its summary, and his own profile. No third-party contact data. The candidate decides on his own data; he keeps the ChatGPT setting that allows training on his content turned off (Data Controls, "Improve the model for everyone").
3. **The editor prompt is versioned.** It lives in the private pipeline repository (`prompts/chatgpt-editor/vN.md`), because it contains personal details of the candidate. A change is a new version; a used version is never edited. Every run record names the version used.
4. **Claude checks the edited version before sending.** The session compares the edited documents with the inventory and the posting, names every statement without a source and asks the candidate one at a time. A confirmed statement enters the inventory in standard form; an unconfirmed one is reverted. Page limits are checked on the exported PDF.
5. **Measurement stays.** The frozen Claude draft, the edited version and the sent version are kept per application, so that the learning loop can sort changes by kind and by who made them.

## Alternatives considered

- **ChatGPT through the OpenAI API inside the skill:** would automate the step, but adds a second processor, a secret and an API cost line, and the system would send the candidate's documents to a third service itself. Not needed while the candidate runs a few applications a week; reconsider if the manual step becomes the bottleneck.
- **Keep Claude only and improve the style guide (scenario A+ of spike 0011):** the candidate has judged the editor result better in real use; the spike's comparison is still possible later from the kept versions.
- **Style-only editor prompt:** rejected by the candidate after the first test; content consistency and style belong together.

## Consequences

- The spec *Application documents* changes in behaviour 5 and gains one acceptance criterion (Claude check of the edited version).
- Spike 0011 (#290) becomes a field record instead of a pre-registered test: its question (which model for which step) is answered for now by the candidate's decision; the kept versions allow a later comparison.
- ADR-0016 stays as it is; this ADR records the candidate-run step as his own processing of his own data. If the step is automated through the API, a new ADR is needed under ADR-0016 point 5.
- Related: P1, P3, P8; ADR-0016, ADR-0025, ADR-0031, ADR-0035; hypothesis H6.
