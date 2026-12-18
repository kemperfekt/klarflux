# Spec: Application documents

- **Status:** Proposed (awaiting the owner's approval)
- **Date:** 2026-12-18
- **Stage:** Application documents, from a kept posting to the CV and cover letter the candidate sends

## Goal

For one posting, the system produces a CV and a cover letter that the candidate takes as the base and only polishes, instead of rewriting them. At most two rounds between candidate and system.

## Baseline (2026-12-18)

- 0 of 5 first drafts were usable as a base (applications of 2026-12-04 to 2026-12-17); the word edit rate from draft to final was close to 100 %, so drafts were replaced, not edited (spike 0011 baseline, #290).
- Causes found (spike 0013, #301): the CV was copied from the previously sent application and only partly replaced; inventory entries read as stories and were copied nearly verbatim; no check traces a line to its source; no check of coherence across stations; style rules were scattered instead of binding (form of address, opening, structure).

## Behaviour

1. **Requirements first.** From the full posting text: each requirement weighted as must, core or nice, and the core of the role in one sentence. The application form (fields, uploads, whether a letter fits) is known before anything is drafted.
2. **Proofs by weight.** Each must and core requirement is proven by at least two concrete inventory entries, across stations or within one; a nice requirement by at most one. The more important a requirement, the more visible its proofs. Gaps are named and asked, not covered up. ([CV standard](../spikes/0014-cv-and-cover-letter-standards.md#standard-cv-version-1), rule 2; hypothesis H22)
3. **Craft draft.** The CV follows the CV standard: relevance order within each station, the posting's terms where true, a plausible progression, up to 3 pages. Every CV line comes from an inventory entry or a fact of the posting, and its source is recorded. A previous application supplies the layout only, never content. The cover letter follows the [cover letter standard](../spikes/0014-cv-and-cover-letter-standards.md#standard-cover-letter-version-1): a bridge between posting and CV, in prose and the candidate's voice; motivation for this task, two or three CV highlights as short stories tied to must or core requirements, perspective, closing in his words; one page; no fact that is not in the CV or the posting.
4. **Relevance and coherence check.** Before the candidate sees the draft, the [relevance rubric](../spikes/0014-cv-and-cover-letter-standards.md#relevance-rubric-checked-before-the-candidate-sees-a-draft) is applied (coverage, weight, order, progression, sources, letter, form). Within a station and across stations the chosen experiences form a thread toward the posting's core. Findings are resolved or named in the handover.
5. **Style.** Text is checked against one binding style guide: the owner's tone-of-voice guide (by reference, CLAUDE.md *Tone of voice*) plus the application rules in the writer instructions (form of address as in the posting, no paraphrasing opening, one line = context → output → outcome, no dictation remnants). A second model for this step (spike 0011, #290) is added only if measurement shows style is still the main reason for rework.
6. **Frozen draft, then the candidate.** The draft is saved as its own file before the candidate edits, so that his changes can be measured.
7. **Inventory in standard form.** Each entry describes one experience as context → output → outcome, without reference to a specific application, freely combinable. Entries are brought into this form per application, as needed, and confirmed by the candidate with the draft. New facts enter the inventory only in this form and only after his confirmation.

## Metrics

Measured over the next three applications:

| Metric | Target | Baseline |
| --- | --- | --- |
| First draft usable as a base (yes/no with reason, candidate's judgement) | at least 2 of 3 | 0 of 5 |
| CV lines without a recorded source in the inventory or the posting | 0 | not traced |
| Lines carried over from an earlier application | 0 | most lines (2026-12-17) |
| Rounds between candidate and system | at most 2 | not recorded |
| Candidate's rework per application | under 30 minutes | 65–86 minutes (two measured cases) |

## Acceptance criteria

- **Given** a kept posting, **when** the draft is handed over, **then** every CV line names its source (inventory entry or posting) and none comes from an earlier application.
- **Given** an inventory entry used in a draft that is not in standard form, **when** the draft is prepared, **then** the entry is rewritten in standard form and shown to the candidate for confirmation with the draft.
- **Given** a draft, **when** it is handed over, **then** the relevance rubric and the style check have run and their results are handed over with the draft.
- **Given** a must or core requirement with fewer than two proofs in the inventory, **when** the draft is prepared, **then** the candidate is asked about the gap before the draft is handed over.
- **Given** three applications, **when** the candidate has sent them, **then** his edits are sorted by kind and any kind found in two of three becomes an `intake` proposal to the standard (learning loop).
- **Given** a draft, **when** the candidate starts editing, **then** the frozen draft exists as its own file.
- **Given** three applications, **when** the metrics are measured, **then** they meet the targets, or the deviation and its cause are reported to the owner, including whether style is the main reason for rework (decision on spike 0011).

## Relation to spikes

- Spike 0014 (#317): research basis; holds the CV standard, the cover letter standard, the relevance rubric and the learning loop this spec refers to.
- Spike 0013 (#301): its audit rubric is used for the per-application rewrite; the planned rebuild on three past postings is replaced by the next three real applications.
- Spike 0011 (#290): decides on a second model for step 5 after the three applications, with *usable as a base* as primary metric.

## Out of scope

- Finding postings (own spec) and approaching companies (own spec; its positioning profile may reuse the standard-form entries).
- Sending: the candidate sends every application himself (P1).

## Related

P1, P4, P8; ADR-0003, ADR-0016, ADR-0025, ADR-0031, ADR-0035; #290, #301, #317; H19, H22, H23.
