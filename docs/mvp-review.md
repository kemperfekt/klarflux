# MVP review

Review of the MVP (stage 1 retrieval and stage 2 coarse qualification) against its scope and success criteria in [`vision.md`](vision.md#mvp), as of 30 November 2026 (#146). It defines what is still needed before the MVP is closed and Klarflux reaches its first reference state.

Status: **met**, **partly met**, **open**. Proposals for open items: **build** before the MVP is closed, or **move out** of the MVP with a reason.

## Scope

| In-scope item | Status | Evidence | Proposal |
| --- | --- | --- | --- |
| Source register in the sheet | Met | Source register with source inbox (#104); sources are paused or removed through the `status` column; guided pause and remove stays later (#3). The `interval_days` column is recorded but not applied yet: every active source is queried daily. | — |
| Source connectors: e-mail alerts and ATS boards | Met | LinkedIn alerts from the Gmail label (#6); Ashby job boards (#7); beyond the plan, career sitemaps for any employer (#104, #113). Greenhouse and Personio stay later (#119, #120). | — |
| Incremental collection | Met | Deduplication by posting key (#8); posting keys keep identifying query parameters (#115). | — |
| Per-source status | Open | The run log records errors and error types per run, not per source. | Move out: after the MVP, together with new sources (#9); decided by the candidate on 30 November. |
| Coarse qualification | Met | Hard exclusions and must-have and nice-to-have rules (#12, #13, #15); role fit in shadow mode (#82) on the posting text (#105). Filtered postings stay in the posting inventory with rule and reason. Leaving shadow mode depends on agreement between verdicts and role fit (#99, H1, H5). | — |
| Employer litmus test | Open | Not built; its precondition, the check of the review platform's terms of use (#16), is not done. | Build first. Drafting documents for an employer with a poor work environment is the worst outcome of the whole search, so the check must run for every posting before its application documents are drafted. Running it at the apply decision rather than for every passed posting may change ADR-0014; this is decided with #16 and #17. |
| Handover to the review queue | Met | Review queue (#10); the predecessor solution reads it (#25). | — |
| Run log and drop warning | Partly met | Run log with one row per run, also on failure (#21); daily run (#20), started by the alert export since ADR-0026 (#152), because GitHub's schedule started runs late or not at all. The drop warning was merged into #9 (#22). | Move out with #9 |
| Interface: Google Sheets | Met | Sheet contract ([`sheet-contract.md`](sheet-contract.md)); ADR-0002. | — |

## Success criteria

| Criterion | Status | Evidence | Proposal |
| --- | --- | --- | --- |
| Every registered source is either retrieved completely or reported as failing. | Partly met | A failing run is marked `partial` or `failed` and the workflow fails; which source failed is not shown. All runs since 27 November succeeded; a run that never starts is not reported, which ADR-0026 addresses (#152). | Move out with #9; a failing run is still reported. |
| No posting is processed twice. | Met | Deduplication by posting key (#8, #115), covered by tests. | — |
| The review queue contains mostly plausible postings; spot checks of filtered-out postings reveal no relevant ones. | Open | Verdicts on postings are recorded (#94), but spot checks of filtered postings do not exist. | Build (#18) after 14 days of daily use, on 14 December; it is also the main measurement for H5. |
| A new source of a supported type can be added in the sheet without code changes. | Met | Sources are added through the source inbox (#104); career sitemaps (#113) and Ashby boards (#7) need only a register entry. | — |
| The candidate needs to search manually less often and trusts the coverage of the managed sources. | Open | Judgement of the candidate; not asked yet. | Ask the candidate on 14 December. |
| Monthly cost stays within a budget set after a one-week test run. | Open | Cost per run is estimated in the run log, and each AI step has a cost cap per run (role fit, work model). Daily runs started on 27 November; no monthly budget is set yet. | Set the budget after a week of reliable daily runs (ADR-0026), then build the cap (#23). |

## Beyond the MVP

Built although not part of the MVP, because the constraint moved to choosing and preparing applications: verdicts from the chat (#94), the ranked shortlist (#123, #125), the work model of postings to apply to (#128) and the application skill (#135, #139, ADR-0025).

## To close the MVP

1. Employer litmus test (#16, #17), at the latest before application documents are drafted — next.
2. Monthly budget after a week of reliable daily runs (from about 7 December), then the budget cap (#23).
3. Spot checks of filtered-out postings (#18), on 14 December.
4. The candidate's judgement on manual search and trust in coverage, on 14 December.

Moved out of the MVP on 30 November: per-source status with drop warning (#9), to be built together with new sources.

H1 was confirmed on 30 November (see [`hypotheses.md`](hypotheses.md)).
