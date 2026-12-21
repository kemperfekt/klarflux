# ADR-0037: Three runs a day

- **Status:** Accepted
- **Date:** 2026-12-21

Supersedes [ADR-0026](0026-daily-run-started-by-alert-export.md).

## Context

The candidate wants to apply as soon as possible after a posting appears (#344). ADR-0026 starts one retrieval run a day, in the morning. Job alerts and new postings that arrive after it are seen only the next morning, although the alert export copies new alerts every hour. ADR-0026 rejected more frequent runs because they were not needed for the MVP; now they are.

## Decision

The alert export script starts the retrieval workflow three times a day, at its first hourly export from 06:00, 12:00 and 18:00 German time. If a start fails, the next hourly export tries again, until it succeeds or the next start hour comes. A missed start hour is not made up separately, because every run processes everything new since the last one.

Everything else of ADR-0026 stays: the start through the GitHub API with a token that may only run workflows in this repository, the manual trigger, and no GitHub schedule.

## Alternatives considered

- **One run a day** — postings wait up to a day.
- **Hourly runs** — little gain over three runs, because the candidate does not review every hour, and more load on employer sites.
- **GitHub schedule for the additional runs** — starts late or not at all (ADR-0026).

## Consequences

- A posting reaches the shortlist or the title triage at most about seven hours after its alert during the day, and the next morning when it arrives in the evening.
- AI cost rises only slightly: each posting is judged once, whichever run finds it. The caps per run now apply three times a day; the monthly budget (P7) stays the upper limit.
- Job sources are read three times a day instead of once.
- A source that delivers nothing in one run is no longer remarkable. The warning *silent* therefore needs a day without postings and comes up to one day later.
