# Outcome KPIs

What Klarflux achieves for the candidate, measured daily and shown on the project page on attentionmatters.dev. The platform (fruehlux ADR-0034) stores and publishes the figures; this repository defines them, computes them and guarantees that no content leaves the sheet.

## Rules

- Counts and durations only. No employer, posting, title, link, contact or note ever leaves the sheet, also not as a label (ADR-0011, P8).
- The daily run computes the figures after it has written the sheet (`klarflux.outcome`) and writes them to a file; on `main`, a separate job without Google access pushes the file to the platform's Pushgateway (tag `tag:metrics`, fruehlux ADR-0034). Series have the prefix `outcome_klarflux_` and no labels.
- A test checks that the pushed payload holds only known series with numbers and no text from the sheet.

## KPIs

| KPI | Definition | Source in the sheet |
| --- | --- | --- |
| Funnel | Found → fits → shortlist → decision to apply → applied → first interview → offer; count per stage since start and conversion between stages | `postings`, `role_fit`, `shortlist`, `verdicts`, `application_events` |
| Time to application (TTA) | Days from a posting's first finding to the event `applied`; average and fastest | `postings`, `application_events` |
| Application record | Days from the decision `apply` to the event `applied`; fastest, longest, average | `verdicts`, `application_events` |
| Time saved | postings assessed × 5 min + applications × 5.5 h; shown with its assumptions | computed |
| Interview rate | applications that led to a first interview, as "x of y" and percent | `application_events` |
| Weekly trend | postings found and applications per week | `postings`, `application_events` |

Dates have day precision only; the sheet stores no times.

## Public selection (owner, 2026-12-21)

The project page shows three figures. The other KPIs stay internal. Replaces the selection of 2026-12-20 (funnel in percent and wrongly sorted out), because precision and recall are the standard measures for this question.

- **Days from finding to application** (headline): average days from a posting's first finding to its first event `applied`, for applications reported in the last 30 days (owner, 2026-12-21). Always from the finding date. Internally split into finding to the decision *apply* and that decision to `applied`. The candidate reports `applied`; a forgotten report lengthens the figure.
- **Precision:** of the postings Klarflux judged from their text and the candidate decided on in the last 30 days, the share the candidate kept (owner, 2026-12-21: the current state, not the whole history). Decisions in the title triage are the candidate's own judgement and do not count.
- **Recall (estimate):** kept postings against kept postings plus the postings Klarflux sorted out wrongly. The wrong ones are estimated from all checked weekly samples of `sorted_out` (quality goal Q6): their share of wrong exclusions times the postings sorted out for good. Postings Klarflux never found are a question of the sources and stay with the recall probe (internal).

Pushed series (`outcome_klarflux_` plus): `days_to_application`, `days_to_decision` and `days_decision_to_application` (internal), `days_to_shown` and `days_shown_to_decision` (internal estimate: shown is the first day of a role fit *fits* or *unsure*, or the finding day for the title triage; #344), `precision_ratio`, `recall_ratio`, `without_text_ratio` (internal: share of postings found since the title triage started without a role fit from text), `sample_wrong_ratio` and `sample_week_timestamp_seconds` (latest checked sample, for the alert above 1 in 20), `run_timestamp_seconds` (for the alert on a missing run). A figure without data is left out.

## Set-up

The job *Push outcome figures* needs two repository variables: `TAILSCALE_METRICS_CLIENT_ID` (a Tailscale trust credential for GitHub Actions of this repository on `main`, tag `tag:metrics`) and `NAS_TAILNET_ADDRESS`. Without them the job skips the push with a notice.

## Assumptions (owner, 2026-12-18)

- Reading and assessing one posting without Klarflux: 5 minutes.
- Cover letter and tailored CV without Klarflux: 6 hours; with Klarflux about 30 minutes (5 to 60 minutes, not measured). Saving: 5.5 hours per application.

These are estimates, stated on the page next to the figure.
