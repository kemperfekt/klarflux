# Spike 0003: Application documents from the experience inventory

- **Issue:** #132
- **Date:** 2026-11-29
- **Status:** In progress — findings from steps 4 to 9 follow after the application; then the recommendation for the first story.

## Question

How should Klarflux support creating application documents (CV and cover letter) from the experience inventory, and which parts belong to AI, which to code and which stay with the candidate?

## Approach

One real application is prepared end to end with an explicit procedure. Each step is recorded: what worked, which data was missing, what the candidate wrote himself and how many review rounds were needed. The application itself and all personal content stay outside the repository (ADR-0011); this document records findings only.

## Procedure

Steps marked **(decision)** are decided by the candidate (P1).

| Step | What | Decision |
| --- | --- | --- |
| 1 | Secure the posting: store the full text, since postings disappear | |
| 2 | Decompose: must-haves, nice-to-haves, implicit expectations (work model, travel, leadership, language), keywords | |
| 3 | Knock-out check: must-haves against the experience inventory and the role profile | **(decision)** apply or not |
| 4 | Mapping: best evidence per requirement (inventory ID, strength); name the gaps | **(decision)** per gap: address in the letter, keep for the interview, close, or accept |
| 5 | Narrative: perspective for the opening paragraph, three bridging career stations, closing | **(decision)** the candidate supplies the perspective for postings rated *very good* |
| 6 | CV tailored from the selected inventory IDs, following the rules | |
| 7 | Cover letter drafted following the structure rule | |
| 8 | Review from the perspective of recruiting and of the hiring manager; rule check: keywords, no verbatim repetition between letter and CV, no claim beyond an entry's limits | |
| 9 | Feedback loop: new facts from the process become new inventory entries | **(decision)** confirmed by the candidate |

## Findings so far

1. **Full posting text is required and not stored.** Klarflux reads posting texts for role fit but does not store them (P8). For documents, the text had to be supplied again; for job boards rendered with JavaScript, the candidate had to paste it.
2. **Must-haves come before role fit.** A posting rated *very good* on role fit failed on two engineering must-haves once the full text was read. The knock-out check (step 3) belongs before the candidate spends rating time on a posting.
3. **The experience inventory existed, but in three places.** An inventory sheet (stations, single evidence entries with own contribution, result, figures, source, verification status and limits, plus rules), a second, newer set of entries with a different schema, and facts confirmed only in chat. Each application had to gather knowledge anew — the main source of effort. They were merged into one inventory with one schema, stable IDs per station (such as `FR-06`), an entry type (experience, result, context, limitation, attitude) and one set of rules, each with its origin.
4. **Limits are as important as evidence.** Each entry carries what must not be claimed (for example: contract value is not ARR; co-led, not led). This is what keeps generated text honest.
5. **Personal decisions surface during mapping, not before.** A posting required people leadership, which the candidate had earlier said he did not want for now; the decision came up only when the must-haves were mapped.
6. **The opening perspective is the candidate's.** For postings rated *very good*, the candidate supplies the perspective for the opening paragraph from his own reading of the posting; it is not in any text source. For postings rated *good*, a fully drafted application could propose one from the inventory — a later option.
7. **Document structure is stable, text is not.** The cover letter keeps the same structure across applications (opening perspective, two to three bridges to career stations at outcome level, closing with motivation and intended outcome); its text is written anew each time. The CV is always a selection of the inventory for one posting.

## Open questions

- Where does the experience inventory live for Klarflux, and how does the system read it without storing personal content in the repository?
- Which steps are code (selection, keyword coverage, rule checks) and which are judgement (mapping strength, wording)?
- How is the quality of drafted documents evaluated?
