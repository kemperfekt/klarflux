# Spike 0003: Application documents from the experience inventory

- **Purpose:** Research record: how application documents can be built from the experience inventory.
- **Issue:** #132
- **Date:** 2026-11-29
- **Status:** Findings complete; recommendation below (ADR-0025 proposed). The application itself is finished outside the repository.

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

8. **Mapping is material, not an outline.** Drafts organised along the mapping (one paragraph per requirement or per career station) read like a CV in prose. The first letter the candidate considered ready to send was organised around a narrative instead: one concrete scene with stakes, the action taken and a real result; a turning point; then one sentence naming the attitude the scene taught, with the other career stations as evidence of that attitude; and a closing that returns to the scene and names the outcome of the role.
9. **The candidate's core scene is a small input with a large effect.** Three to five sentences from the candidate (what happened, what was at stake, what changed) were enough to carry the whole letter. Everything else could be drawn from the inventory and the mapping.
10. **A full first draft beats paragraph-by-paragraph alignment.** Agreeing each paragraph separately took long and lost the overview. A complete draft of letter and CV, reviewed as a whole and then refined, was faster and better.
11. **Reference documents set tone and form.** Earlier letters the candidate considers good defined tone, length and structure. Copying a reference document and replacing its content preserved photo, signature and layout; formatting generated from scratch did not meet the standard.
12. **Conventions follow the employer's legal entity.** For an employer registered in Germany, the CV keeps German conventions (photo, no profile text) even when written in English.
13. **Concrete figures yes, estimated averages no.** The candidate rejected averages reconstructed from memory as not defensible in an interview. Figures he had experienced directly, for one customer and one result, were accepted. Describing what was done and with which effect is the default.
14. **Writing surfaces new facts.** Several facts were stated for the first time while drafting (for example a pilot during the sales process, a written playbook, a customer tiering model). Step 9 is needed in every application, not as an exception.
15. **The role's core decides the selection.** Naming what the employer is looking for in one or two sentences before drafting (here: find the lever with the customer, then make it repeatable through a team and a method) decided which evidence went into the letter.

## Recommendation

Implement application drafting as an **agent skill in the repository**, generic for any candidate, that finds its personal inputs at run time: configuration in a git-ignored local file, facts only from the experience inventory, tone and form from reference documents the candidate has marked as good, and the core scene from the candidate. Deterministic steps (secure the posting, create the folder, copy the reference document, export and check page count) are code (P4); judgement and wording are the skill. Quality is secured by a checklist the skill applies to its own draft and by an evaluation set with the synthetic test candidate. See ADR-0025.

## Open questions

Answered by the recommendation and ADR-0025; remaining detail belongs to the implementation story.
