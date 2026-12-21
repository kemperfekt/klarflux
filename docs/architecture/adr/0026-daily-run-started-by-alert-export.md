# ADR-0026: Daily run started by the alert export

- **Status:** Superseded by [ADR-0037](0037-three-runs-a-day.md)
- **Date:** 2026-11-30

## Context

ADR-0005 runs retrieval as a scheduled GitHub Actions workflow. GitHub starts scheduled runs late or not at all when it is busy: on 29 November the daily run started about nine hours late, on 30 November it did not start. A missed run is not noticed, because the run log is only written when a run takes place. The candidate needs fresh results when he starts his job search in the morning; one run a day is enough for the MVP.

## Decision

The alert export script (Google Apps Script) starts the retrieval workflow once a day, in the window from 07:00 to 08:00 German time, right after an export, through the GitHub API (`workflow_dispatch`). The workflow keeps its manual trigger and loses its GitHub schedule, so that there is only one daily run. The script uses a fine-grained GitHub token that may only run workflows in this repository; it is stored in the script properties, never in code.

This supersedes ADR-0005 only in how the daily run is triggered; GitHub Actions remains the runtime.

## Alternatives considered

- **Keep the GitHub schedule** — unreliable, see context.
- **Manual start only** — works, but the candidate depends on remembering it.
- **Hourly runs** — more current, but more load on employer sites and needs per-source intervals; not needed for the MVP.
- **Google Cloud Scheduler with Cloud Run** — reliable, but new infrastructure.

## Consequences

The daily run starts reliably and right after the latest alerts are exported. Alerts that arrive later in the day are seen by the next run or a manual start. A second secret location exists (script properties) with the narrowest possible right; the token expires after at most one year and must be renewed. A missed run remains possible if the script fails; its executions are visible in Apps Script. Follow-up: update the export script, the setup guide, the vision and the MVP review.
