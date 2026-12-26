# Spike 0013: Application documents built from the previous application instead of the inventory

- **Purpose:** Research plan: why application documents were built from the previous application instead of the inventory.
- **Issue:** #301
- **Date:** 2026-12-17
- **Status:** Plan. The merge of this plan is its preregistration; results are added to this document in a later pull request.

## Question

Why did the application skill build a CV largely from the previously sent application instead of from the posting's requirements and the experience inventory, why do inventory entries read as stories and chat excerpts rather than context → output → outcome, and what has to change so that the first draft is usable as a base?

## Trigger

In the application of 2026-12-17 the candidate rewrote the CV completely. Most lines carried the wording of the previously sent application; three bullets were new, and those copied narrative inventory entries nearly verbatim. A first look at the inventory: 40 of 84 entries come from AI chats, several carry notes tied to one application, many are stories. The rule against storing posting texts holds.

## Hypotheses

- **H19a (process):** The previous application is the content source by design, and nothing catches it.
- **H19b (inventory):** A substantial share of inventory entries is not in context → output → outcome form or is bound to one application, and the writer copies such entries nearly verbatim.
- **H0 (control):** With a blank layout template and clean entries the first draft is still not usable as a base; the cause then lies in writing (model, voice), which [spike 0011](https://github.com/attentionmatters-dev/klarflux/issues/290) covers.

Both hypotheses are added to the [hypotheses register](../../product/hypotheses.md) with the report.

## Suspected causal chain (to be confirmed in step 1)

A first reading of the repository, before any analysis:

1. `draft-application`, step 5.1, copies the most recently sent cover letter and CV "so that photo, signature and layout carry over" and replaces their content with the reviewed text. Layout carrier and content source are the same document.
2. The writer returns "CV content", but no rule says it must be complete. Lines the writer did not touch stay as they were; the only guard is "check for leftovers", done by eye.
3. `application_check` checks that each requirement has evidence in the CV, not that each CV line comes from this draft. Carried-over lines pass.
4. Working notes kept outside the repository told sessions to copy a base CV and tailor a few bullets, and to use earlier sent letters as models. They were never reviewed against the skill.
5. The briefing takes tone from the last sent letters, which pulls their content along.
6. The inventory has no format contract. ADR-0003 lets answers given during an application become entries directly, so entries are written in the language of that application. `writer.md` asks for "the candidate's own wording", which makes copying a story look correct.
7. Signals existed: the baseline of spike 0011 (2026-12-16) found that none of four first letters was usable as a base. The CV was not measured.

## Approach

1. **Root cause.** Timeline of skill versions (#209, #252, #260, #281, #288), working notes and applications since 2026-11-29. For each link of the chain above: confirmed, refuted or unclear, with the evidence. No blame.
2. **Inventory audit.** Every entry is classified by a fixed rubric:

   | Dimension | Classes |
   | --- | --- |
   | Form | context → output → outcome complete; outcome missing; story; chat excerpt; note |
   | Bound to an application | yes (names an application, a document or a posting) or no |
   | Source | self-report, AI chat, verified document |
   | Duplicate | duplicate of another entry or not |
   | Length | words |

   A session classifies all entries; the candidate classifies a random sample of 15 without seeing the session's classes. Agreement on *form* is counted.
3. **Provenance of past CVs.** For each application with a kept draft, each CV bullet is classified: from this draft's mapping, carried over unchanged from the previous CV, or carried over and edited. Counted per application.
4. **Rebuild test.** Three past postings, chosen before the test (the latest one and two with a clean draft-final pair). For each, a draft from a blank layout template where every line comes from the mapping, using context → output → outcome versions of exactly the entries the mapping names (rewritten in the session, confirmed by the candidate). The candidate rates the new draft and the original first draft blind, in random order: *usable as a base, yes or no*, and one reason.
5. **Report** in this document: findings, figures, limits, recommendation.

## Measures

| Measure | How it is counted |
| --- | --- |
| Carried-over share | CV bullets carried over from the previous CV ÷ all bullets, per application |
| Entries not in form | Entries whose form is not *complete* ÷ all entries |
| Application-bound entries | Count and share |
| Rubric agreement | Share of the 15 sample entries where candidate and session agree on form |
| Usable as a base | Per draft, yes or no with reason; new versus original |
| Candidate time | Minutes for sample and rating |

## Decision rule

Fixed before the analysis:

- **H19a confirmed** if the carried-over share is at least 30 % in at least two applications. Then a story: the CV is assembled from the mapping into a blank layout template; a code check in `application_check` fails any CV bullet that is not in the writer's output; step 5.1 and the working notes are corrected.
- **H19b confirmed** if at least 25 % of the entries are not in form or application-bound, and rubric agreement is at least 80 %. Then an inventory format contract (columns for context, output, outcome; no application references) with a validation in code, and a cleanup story worked through one career station at a time with the candidate's approval. Because the inventory structure is part of the contract (ADR-0003), the format and how answers from an application become entries go into an ADR that supersedes the affected part of ADR-0003.
- **Rebuild works** if the new draft is usable as a base in at least two of three postings and the original in at most one. Then the stories above go first, and spike 0011 tests on the corrected pipeline.
- **H0 holds** if the new draft is usable in fewer than two of three postings. Then the content fixes still apply, and the writing question goes to spike 0011.
- Rubric agreement below 80 %: the rubric is revised with the candidate before any cleanup story.

## Limits

- Three postings and one rater give a signal, not a proof.
- The candidate knows which applications he rewrote; blind rating reduces, but does not remove, that bias.
- Clean entries for the rebuild are written in the session, so the test also measures how well a session rewrites entries; the candidate's confirmation limits that.
- Old drafts exist only where they were frozen as separate files (spike 0011, baseline); applications without a kept draft are left out of step 3.

## Data protection

CVs, letters, inventory entries and employer names stay in the candidate's private Drive and sheet (ADR-0011). The repository records method, counts, categories and the causal chain only. No inventory entry is changed during the spike; the cleanup is a separate story with the candidate's approval.

## Relation to spike 0011

Spike 0011 compares models for writing. This spike fixes the content pipeline. Its rebuild test runs before the test of spike 0011, so that scenario A there does not measure a broken baseline. Both use the same measure, *usable as a base*.

## Out of scope

- Which model writes: spike 0011.
- Layout and attachments: settled in #288.

## Timebox

This plan, one audit session, about one hour of the candidate's time (sample of 15 and blind rating of six drafts), one report pull request.

_Spike: the outcome is a spike document and a recommendation, not production code._
