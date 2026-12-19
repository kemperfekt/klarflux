"""Run summary on the workflow run page (#20).

GitHub shows the Markdown written to ``GITHUB_STEP_SUMMARY`` at the top of a
run's page. The summary is built from the run log row and the hand-over count
only, so it holds technical information and never posting content (P8).
Outside GitHub Actions nothing is written.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence

from klarflux.models import Run, RunStatus

TROUBLESHOOTING = "docs/operations/setup-google.md#troubleshooting"


def troubleshooting_link() -> str:
    server = os.environ.get("GITHUB_SERVER_URL", "")
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    if server and repository:
        return f"{server}/{repository}/blob/main/{TROUBLESHOOTING}"
    return TROUBLESHOOTING


def render(
    run: Run,
    handed_over: int | None = None,
    foreign_tabs: int = 0,
    notices: Sequence[str] = (),
    status: Mapping[str, str] | None = None,
) -> str:
    rows = [
        ("Run ID", f"`{run.run_id}`"),
        ("Trigger", run.trigger.value),
    ]
    if run.error_types:
        rows.append(("Error type", ", ".join(f"`{t}`" for t in run.error_types)))
    rows += [
        ("Found", str(run.postings_found)),
        ("New", str(run.postings_new)),
        ("Filtered", str(run.postings_filtered)),
    ]
    if handed_over is not None:
        rows.append(("Handed over", str(handed_over)))
    if foreign_tabs:
        rows.append(("Tabs outside the contract", str(foreign_tabs)))
    rows += [
        ("Role fit classified", str(run.postings_classified)),
        ("Role fit with posting text", str(run.postings_with_text)),
        ("Role fit from title only (must be 0)", str(run.judged_without_text)),
        ("AI cost (EUR, estimate)", f"{run.cost_eur:.4f}"),
        ("Verdicts taken over", str(run.verdicts_taken_over)),
        ("Application events taken over", str(run.application_events_taken_over)),
        ("Sources taken over", str(run.sources_taken_over)),
        ("Recall probe lines taken over", str(run.recall_lines_taken_over)),
        ("Recall probe lines invalid", str(run.recall_lines_invalid)),
        ("Sorted-out samples taken over", str(run.sample_lines_taken_over)),
        ("Pages fetched", str(run.pages_fetched)),
        ("Pages skipped early", str(run.pages_skipped)),
        ("Job board postings", str(run.board_postings)),
        ("Job board postings skipped early", str(run.board_postings_skipped)),
        ("Work models assessed", str(run.work_models_assessed)),
        ("Shortlist entries", str(run.shortlist_entries)),
        ("Title triage (no posting text)", str(run.title_triage)),
        ("Sorted out: role fit does not fit", str(run.role_fit_excluded)),
        ("Sorted out: must-have conflict", str(run.must_have_excluded)),
        ("Sorted out: technical role above entry level", str(run.level_excluded)),
        ("Sorted out: location", str(run.location_excluded)),
        ("Waiting for posting text (forward deployed)", str(run.waiting_for_text)),
        ("In progress (kept)", str(run.in_progress_entries)),
        ("Left out: applied or closed", str(run.postings_dealt_with)),
        ("Open copies merged", str(run.copies_merged)),
        ("Dismissed copies left out: same link", str(run.copies_dismissed_by_link)),
        (
            "Dismissed copies left out: same employer and title",
            str(run.copies_dismissed_by_title),
        ),
        ("Silent sources", str(run.silent_sources)),
        ("Failed sources", str(run.failed_sources)),
        ("Alert findings recorded", str(run.alert_findings_recorded)),
        *((label, value) for label, value in (status or {}).items()),
        ("Must-have checked", str(run.must_have_checked)),
        ("Must-have conflicts", str(run.must_have_conflicts)),
        ("Must-have without posting text", str(run.must_have_without_text)),
        ("Validation: kept postings with conflict (must be 0)", str(run.validation_kept_conflict)),
        (
            "Validation: dismissals taken over",
            f"{run.validation_dismissed_conflict} of {run.validation_dismissed_checked}",
        ),
    ]
    if run.verdict_lines_invalid:
        rows.append(("Verdict lines invalid", str(run.verdict_lines_invalid)))
    lines = [
        f"## Retrieve postings — {run.status.value}",
        "",
        "| | |",
        "| --- | --- |",
        *(f"| {label} | {value} |" for label, value in rows),
    ]
    if notices:
        lines += ["", "**Missing or limited:**", *(f"- {notice}" for notice in notices)]
    if run.status is not RunStatus.SUCCEEDED:
        lines += [
            "",
            f"Next step: look up the error type in [Troubleshooting]({troubleshooting_link()}).",
        ]
    return "\n".join(lines) + "\n"


def write(
    run: Run,
    handed_over: int | None = None,
    foreign_tabs: int = 0,
    notices: Sequence[str] = (),
    status: Mapping[str, str] | None = None,
) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as summary:
        summary.write(render(run, handed_over, foreign_tabs, notices, status))
