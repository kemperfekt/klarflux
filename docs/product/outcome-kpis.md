# Outcome KPIs

What Klarflux achieves for the candidate, measured daily and shown on the project page on attentionmatters.dev. The platform (fruehlux ADR-0034) stores and publishes the figures; this repository defines them, computes them and guarantees that no content leaves the sheet.

## Rules

- Counts and durations only. No employer, posting, title, link, contact or note ever leaves the sheet, also not as a label (ADR-0011, P8).
- The daily run computes the figures after it has written the sheet and pushes them to the platform's Pushgateway with the prefix `outcome_klarflux_` and only the labels `stage` or `kind`.
- A test checks that the pushed payload contains no text field from the sheet.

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

## Public selection (owner, 2026-12-20)

The project page shows three figures, readable without technical knowledge. The other KPIs stay internal.

- **Days from finding to application** (headline): average days from a posting's first finding to the event `applied`. Always from the finding date, also where a source states a publication date.
- **Funnel in percent:** found → fits → applied → first interview, each stage as a share of the stage before. No absolute counts.
- **Wrongly sorted out:** share from the weekly sample of `sorted_out` (quality goal Q6), target at most 5 %.

## Assumptions (owner, 2026-12-18)

- Reading and assessing one posting without Klarflux: 5 minutes.
- Cover letter and tailored CV without Klarflux: 6 hours; with Klarflux about 30 minutes (5 to 60 minutes, not measured). Saving: 5.5 hours per application.

These are estimates, stated on the page next to the figure.
