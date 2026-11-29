# Story map — MVP (retrieval and coarse qualification)

This map is the working basis for the backlog. Accepted stories are transferred to GitHub Issues; this file then links to them.

## Backbone

| # | Activity | Who |
| --- | --- | --- |
| 1 | Manage sources | Candidate names sources in the chat; Claude maintains the source register |
| 2 | Shape the role profile | Career interview with Claude; drivers and role profile approved by the candidate; few hard exclusions as keyword rules (ADR-0020) |
| 3 | Set up e-mail job alerts | Candidate sets up alerts following Claude's guidance; the system reads the Gmail label |
| 4 | Daily run | System, automatic; the candidate asks Claude in the chat for the status |
| 5 | Spot-check filtered-out postings | Claude shows random samples; the candidate confirms or flags them |
| 6 | Hand over to fine qualification | Postings that pass go to the review queue; the predecessor solution assesses them |

Interaction principle: the candidate works in dialogue with Claude; the sheet is the data store and can always be inspected, but never has to be edited by hand.

## 1 — Manage sources

### 1.1 Add a source

*As a candidate, I want to name a new source in the chat and have it added to the source register, so that it is included in the next daily run.*

- Given I name a source (e.g. an employer's career page), when Claude checks it, then Claude identifies the source type (e.g. Greenhouse, Ashby) and shows me the planned entry.
- Given I approve the entry, when it is saved, then the source is written to the register with status *active*.
- Given the source type is not supported yet, when it is saved, then the source is recorded as *not supported yet* with the reason, and not silently ignored.
- Given the source already exists in the register, when I name it again, then no duplicate is created.

### 1.2 Pause or remove a source

*As a candidate, I want to pause or remove a source in the chat, so that it is no longer queried without losing its history.*

- Given I ask to pause a source, when the next run starts, then the source is not queried.
- Given a source is paused or removed, then its postings and log entries remain unchanged.
- Given a source is paused, when I ask to reactivate it, then it is queried again from the next run.
- Every change is recorded with its date in the register.

### 1.3 Take over existing sources

*As a candidate, I want my existing sources from the predecessor solution's sheet to be taken over into the new source register, so that I do not start from scratch.*

- Given the existing source list, when it is migrated, then every source is classified as *supported*, *not supported yet*, *e-mail alert only* or *aggregator / duplicate*.
- Given the classification, when it is complete, then I receive an overview and approve it before any source is activated.
- The existing tabs remain unchanged; nothing is deleted or overwritten.
- Given postings already in the existing posting inventory, when they are found again, then they are treated as known and not reported as new.

## 2 — Role profile and coarse qualification

Revised by ADR-0020: coarse qualification judges role fit against a role profile derived from the candidate's drivers; keyword rules remain for a few hard exclusions.

- **Career interview** (#81): Claude elicits purpose, enjoyment, effectiveness and development from the experience inventory and a dialogue; drivers and role profile take effect after approval (H1).
- **Role fit in shadow mode** (#82): each posting is classified as fits, does not fit or unsure, with a reason and a new-for-you mark, without filtering; the candidate's verdict per posting is recorded through chat in #94 (H1, H5).
- **Hard exclusions** (#12): keyword rules (#13) for what never fits, such as internships.
- **Spot checks** (#18): samples of filtered-out postings; flagged cases become proposed learnings (H5).
- Unknown information never filters; changes take effect after approval and remain in the history.

## Order of the next increments

1. Career interview (#81), then role fit in shadow mode (#82) with spot checks (#18) — the crux of Klarflux (H5).
2. A first source with full posting text (ADR-0023, spike #101): employer career sitemaps; role fit then judges the posting content.
3. Coverage in breadth (ADR-0024, spike #111, H8): structured posting data and ATS adapters (Personio first, after a sample of the candidate's target employers), an aggregator query, AI discovery of employers including employers seen in alerts and a daily coverage check.
4. Spike on origin resolution (#83, H2); depending on the result, finding the origin (#84), employer as entity (#85) with litmus test (#17, H3), watched employers (#86) and single postings handed over by the candidate (#87) (ADR-0019).
5. Further aggregators such as StepStone, Indeed and the job search of the Bundesagentur für Arbeit (#5) through e-mail alerts and the shared extractor (ADR-0024): they add findings, not full text; the full text comes from the employer's origin.

## Later (not in the MVP)

Captured as coarse backlog items, refined only when an increment that includes them is planned.

- **Fine qualification:** assessment core, decision and feedback in one step, employer profile.
- **Documents:** CV and cover letter composition from the experience inventory: spike #132 done, application skill (ADR-0025, #135); how-to for new users later (#134).
- **Coaching:** interview preparation and process guidance.
- **Compliance:** data protection (GDPR) and AI regulation obligations that apply once others use the system.
