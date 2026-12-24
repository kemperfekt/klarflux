# Runbook: daily run and health check

- **Purpose:** How the session checks the daily run, reads its health findings and reports deviations; the routine behind CLAUDE.md, *Operation*.
- **Status:** Current
- **Date:** 2026-12-24 (last change)

This runbook says what to do and in which order. It does not repeat reference content: error types and their causes are in [Google setup, *Troubleshooting*](setup-google.md#troubleshooting), the columns of the run log in the [sheet contract](../architecture/sheet-contract.md#runs), and the metrics in the [specs](../specs/README.md).

## Schedule

| When | What | Who |
| --- | --- | --- |
| Every day, after the morning run (starts 06:00–07:00 German time) | [Daily check](#daily-check) | Session |
| Every day, after the daily check | [Title triage](#title-triage) on the review page | Session prepares, candidate decides |
| Once a week | [Weekly report](#weekly-report) and the skill `check-sorted-out` | Session |
| Once a month, with the weekly report | [Triage pattern report](#triage-pattern-report) | Session |
| Every 14 days | Skill `recall-probe` | Session |
| When a finding needs it | [Fix a failed or partial run](#fix-a-failed-or-partial-run) | Session |

How the run is started, paused and resumed is in [Google setup, step 11](setup-google.md#11-daily-run).

## Daily check

1. **Did a run start today?** *Actions → Retrieve postings* shows a run with trigger `scheduled`. Three runs a day are expected, within the hour after 06:00, 12:00 and 18:00 German time (ADR-0037). If the morning run is missing by 08:00, the start failed: check the export script's *Executions* ([Google setup, step 11](setup-google.md#11-daily-run)) and start the run by hand, because today's postings are time-critical.
2. **What is its status?** Read the run's status, not only the workflow colour: a green workflow can be `partial`. The status and error types are in the run summary on the run page and in the last row of the tab `runs`.
   - `succeeded`: go to step 4.
   - `partial`: go to step 3.
   - `failed`: [fix the run](#fix-a-failed-or-partial-run) the same day.
3. **Read the error types.** Look up each error type in [Troubleshooting](setup-google.md#troubleshooting). Error types beginning with `health-` are findings of the health check (spec [*Finding postings*](../specs/finding-postings.md), behaviour 10): a step finished without an error but delivered less than its inputs make expectable. A health finding is always a deviation to report.
4. **Check the counts.** Compare the counts of the summary with the previous runs in `runs`: new postings, passed postings, classified postings, title triage, AI cost. A count that drops to zero without an error type is reported as a deviation and traced to its step. *Role fit from title only* (`judged_without_text`) must be 0 (spec [*Finding postings*](../specs/finding-postings.md), behaviour 7); anything else is the health finding `health-role-fit-without-text`.
5. **Report the same day.** Report to the owner in German: run status, deviations found and what is being done about them. A run without deviations needs one line only.

## Fix a failed or partial run

Fixes for a failed or partial run are built at once, also during a freeze (CLAUDE.md, *Idea intake* and *Freeze*).

1. Establish the cause with a test before changing code (CLAUDE.md, *Verify before recommending*).
2. Fix it in its own branch and pull request, referencing the run ID (`gh-<run>-<attempt>`).
3. After the merge, start the run by hand if today's postings are still missing, and check its status again with the [daily check](#daily-check).
4. If the failure revealed a gap in the process rather than in the code, write a post-mortem in [`postmortems/`](postmortems/).

## Title triage

The same day, the session puts the rows of the tab `title_triage` on the review page, before the review cards (skill `review-shortlist`, step 0). Only postings that are not yet on the page get an entry. When the candidate is done, the session writes one verdict line per *dismiss* to the verdict inbox, with the reason `title triage` (`title triage: <note>` where the candidate wrote one), and, for every *ask first* or *apply*, a *keep* verdict line and an application entry; it runs the employer and must check before any document work and reports a red finding first (#333). The run takes the verdicts over; dismissed postings leave the tab.

**Shadow test (#340).** The CI log event `postings.title_shadow` and the run summary show how many kept postings the AI would have lost and how many dismissals it would have saved. The weekly report names both, never as one score. When a notice says the test is settled, report the result to the owner with the rule of [spike 0016](../research/spikes/0016-learning-from-dismissal-reasons.md); nothing is switched on. Never tell the candidate the AI's answer on a posting still in the triage.

## Triage pattern report

Once a month, the session reads the verdicts with the reason `title triage`, with or without a note, of the last month from the tab `verdicts`, with title and employer from `postings`. It lists title words and employers the candidate dismissed at least three times and never kept, and proposes each as a keyword rule or a change to the search profile, with the number of dismissals. It also reads the candidate's reasons: the notes in these verdicts (since 2026-12-24) and the reasons on the review cards. Each proposal names the dismissed postings it would have saved and the kept ones it would have lost over the whole history, because the threshold alone would lose fitting postings ([spike 0016](../research/spikes/0016-learning-from-dismissal-reasons.md)). Nothing applies before the candidate's approval (spec [*Finding postings*](../specs/finding-postings.md), behaviour 9; ADR-0008). Titles and employers stay in the chat and the candidate's storage, never in the repository or logs (P8).

## Weekly report

Once a week, the session reports the metrics of each approved spec against their targets (CLAUDE.md, *Operation*), with the measured value, the target and the trend. The metrics and their targets are defined in the specs only; this runbook does not repeat them.
