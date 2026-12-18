# Story map — MVP (retrieval and coarse qualification)

- **Purpose:** Story map of the MVP: activities, stories and their issues.
- **Status:** Closed record (MVP); current work is planned in the [specs](../specs/README.md) and on the board
- **Date:** 2026-12-11 (last change)

This map is the working basis for the backlog. Accepted stories are transferred to GitHub Issues; this file then links to them.

## Backbone

| # | Activity | Who |
| --- | --- | --- |
| 1 | Manage sources | Candidate names sources in the chat; Claude maintains the source register |
| 2 | Shape the role profile | Career interview with Claude; drivers and role profile approved by the candidate; few hard exclusions as keyword rules (ADR-0020) |
| 3 | Set up e-mail job alerts | Candidate sets up alerts following Claude's guidance; the system reads the Gmail label |
| 4 | Daily run | System, automatic; the candidate asks Claude in the chat for the status |
| 5 | Spot-check filtered-out postings | Claude shows random samples; the candidate confirms or flags them |
| 6 | Hand over to fine qualification | Postings that pass reach the ranked shortlist; the candidate reviews it with Claude in the chat and decides (#123, ADR-0028). The review queue records every handover |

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

## Current state (11 December 2026, release 1.0.0-rc.1)

The MVP (stages 1 and 2) runs daily: LinkedIn and BA job search alerts, employer career sitemaps, ATS boards (Ashby, Greenhouse, Lever) and the remote board Himalayas feed the posting inventory, with a status per source (#9); hard exclusions, the must-have check against the candidate's no-gos (ADR-0032) and role fit on the full posting text (ADR-0033) qualify postings, within a monthly AI budget (#23); verdicts and apply decisions come from the chat; the shortlist ranks postings to apply to. Beyond the MVP, the application skill (ADR-0025, #135, #139) drafts cover letter and CV in a dialogue from the experience inventory, with a writer agent and a recruiter review before the candidate sees the drafts (ADR-0031, #208). The [MVP review](../research/mvp-review.md) (#146) lists what moves past the release: spot checks of filtered-out postings (#18) and the candidate's judgement on coverage, both from 14 December; the employer check runs once per employer while the candidate reviews the shortlist (ADR-0028).

## Order of the next increments

1. **Trial in use:** finish the first application with the skill, then draft a second application from scratch with it, including the mapping of requirements to evidence, to show that the skill works beyond one posting.
2. **Handover:** an apply decision creates the application folder with the archived posting (#50), so that the skill starts from the posting rather than a link.
3. **Application status per posting** (#108): done; postings applied to or closed leave the shortlist. Work model from an employer's answer and time to apply follow in #233.
4. **Budget cap** (#23): done; at the cap, runs continue without AI.
5. **Profile:** inventory interview from CV and references (#144, H13) and discovery of new role names (#143, H12).

Earlier coverage work stays in the backlog: Personio boards (#119), origin of findings (#83, #84), e-mail alerts of further portals (#5).

## Later (not in the MVP)

Captured as coarse backlog items, refined only when an increment that includes them is planned.

- **Fine qualification:** assessment core, decision and feedback in one step, employer profile.
- **Documents:** CV and cover letter composition from the experience inventory: spike #132 done, application skill (ADR-0025, #135), writer agent and recruiter review (ADR-0031, #208); how-to for new users later (#134).
- **Coaching:** interview preparation and process guidance.
- **Compliance:** data protection (GDPR) and AI regulation obligations that apply once others use the system.
