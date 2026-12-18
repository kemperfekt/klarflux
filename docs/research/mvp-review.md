# MVP review

- **Purpose:** Review of the MVP against its scope and success criteria.
- **Status:** Closed record (release 1.0.0-rc.1)
- **Date:** 2026-12-11 (last change)

Review of the MVP (stage 1 retrieval and stage 2 coarse qualification) against its scope and success criteria in [`vision.md`](../product/vision.md#mvp), as of 30 November 2026 (#146), updated for release 1.0.0-rc.1 on 11 December 2026 (#232). It records what is closed and what moves past the release.

Status: **met**, **partly met**, **open**. Proposals for open items: **build** before the MVP is closed, or **move out** of the MVP with a reason.

## Scope

| In-scope item | Status | Evidence | Proposal |
| --- | --- | --- | --- |
| Source register in the sheet | Met | Source register with source inbox (#104); sources are paused or removed through the `status` column; guided pause and remove stays later (#3). The `interval_days` column is recorded but not applied yet: every active source is queried daily. | — |
| Source connectors: e-mail alerts and ATS boards | Met | LinkedIn alerts from the Gmail label (#6) and BA job search alerts (#164); Ashby, Greenhouse and Lever job boards (#7, #120); beyond the plan, career sitemaps for any employer (#104, #113) and the remote board Himalayas (#169). Personio stays later (#119). | — |
| Incremental collection | Met | Deduplication by posting key (#8); posting keys keep identifying query parameters (#115). | — |
| Per-source status | Met | Tab `source_status`, rewritten in every run: new postings, activity over seven days and a warning for a silent source (#9). | — |
| Coarse qualification | Met | Hard exclusions and must-have and nice-to-have rules (#12, #13, #15); role fit (#82) on the posting text (#105), judging ability since ADR-0033; *does not fit* leaves a posting out of the shortlist (#123). Beyond the plan, the must-have check against the candidate's no-gos (ADR-0032, #212, #257). Filtered postings stay in the posting inventory with rule and reason. | — |
| Employer check (formerly employer litmus test) | Met | No review platform permits automated retrieval (spike 0004, #16); the check runs once per employer while reviewing the shortlist, before the apply decision (ADR-0028, #17, #181). | — |
| Handover to the review queue | Met | Review queue (#10); since #123 the ranked shortlist is the working list, reviewed in the chat (ADR-0028). | — |
| Run log and drop warning | Met | Run log with one row per run, also on failure (#21); daily run (#20), started by the alert export since ADR-0026 (#152), because GitHub's schedule started runs late or not at all. The drop warning is the silent-source warning of #9 (#22). | — |
| Interface: Google Sheets | Met | Sheet contract ([`sheet-contract.md`](../architecture/sheet-contract.md)); ADR-0002. | — |

## Success criteria

| Criterion | Status | Evidence | Proposal |
| --- | --- | --- | --- |
| Every registered source is either retrieved completely or reported as failing. | Met | A failing run is marked `partial` or `failed`; `source_status` names the failed or silent source (#9). A run that never starts is addressed by ADR-0026 (#152). | — |
| No posting is processed twice. | Met | Deduplication by posting key (#8, #115), covered by tests. | — |
| The review queue contains mostly plausible postings; spot checks of filtered-out postings reveal no relevant ones. | Open | Verdicts on postings are recorded (#94); postings left out by a no-go are listed with the reason in `sorted_out` (#257). Spot checks of filtered postings do not exist yet. | Move past the release: build (#18) from 14 December; it is also the main measurement for H5. |
| A new source of a supported type can be added in the sheet without code changes. | Met | Sources are added through the source inbox (#104); career sitemaps (#113) and Ashby boards (#7) need only a register entry. | — |
| The candidate needs to search manually less often and trusts the coverage of the managed sources. | Open | Judgement of the candidate; not asked yet. | Move past the release: ask the candidate on 14 December. |
| Monthly cost stays within a budget set after a one-week test run. | Met | Monthly budget cap of 15 EUR (`KLARFLUX_MONTHLY_BUDGET_EUR`, #23); at the cap, runs continue without AI and the run log shows `budget-cap-reached`. | — |

## Beyond the MVP

Built although not part of the MVP, because the constraint moved to choosing and preparing applications: verdicts from the chat (#94), the ranked shortlist (#123, #125) with application status and copies (#108, #182), the work model of postings to apply to (#128), the application skill (#135, #139, ADR-0025) with writer agent and recruiter review (#208, ADR-0031), and the evaluation as a gate (#244).

## After the release

The MVP closes with release 1.0.0-rc.1. Two items move past it, because they need daily use first:

1. Spot checks of filtered-out postings (#18), from 14 December.
2. The candidate's judgement on manual search and trust in coverage, on 14 December.

H1 was confirmed on 30 November (see [`hypotheses.md`](../product/hypotheses.md)).
