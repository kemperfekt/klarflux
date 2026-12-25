"""Retrieval run: extract postings from the alert buffer, keep new ones, store them.

Hands over every passed posting that is not yet in the review queue, so an
interrupted run heals itself in the next one.

Every run that reaches the sheet leaves one row in the run log (#21), also
when it fails after it has started. Every run, including one that fails
before it reaches the sheet, writes a summary on its workflow run page (#20).

Usage: ``python -m klarflux.retrieve`` with ``KLARFLUX_BUFFER_FOLDER_ID`` and
``KLARFLUX_SHEET_ID`` set. Logs counts only (P8).

New postings pass coarse qualification with the active keyword rules (#13);
only passed postings are handed over to the review queue. Afterwards, postings
without role fit are classified in shadow mode (#82), and new verdicts from
the verdict inbox are taken over (#94); these steps never fail the run and
report what is missing. Before retrieval, approved sources are taken over
from the source inbox, active career sitemaps (#104) and job boards of
applicant tracking systems (#7) are read; their postings go through the same
qualification as alert postings. The work model of postings the candidate
decided to apply to is assessed in its own step (#128), and the same postings
are matched to known role names or proposed as new ones (#143); at the end of
every run, the shortlist of open postings is rewritten, strictly ranked (#123).
For alert messages that name their alert, the alert and which postings it
delivered are recorded with the postings (#195).

This module is the entry point only (#226): retrieval is in
``klarflux.retrieval``, the run in ``klarflux.run``, the step list in
``klarflux.run_steps``, the run log in ``klarflux.run_log`` and the shared
posting text reader in ``klarflux.posting_texts``.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterable
from datetime import date

from klarflux.ats_board import BoardStep
from klarflux.career_sitemap import SitemapStep
from klarflux.logging import guarded, log_event
from klarflux.must_have_step import MustHaveStep
from klarflux.outcome import publish as publish_outcome
from klarflux.posting_texts import Reader
from klarflux.retrieval import report
from klarflux.role_fit import Step
from klarflux.role_names import RoleNameStep
from klarflux.run import Factory, run_and_log
from klarflux.run_log import build_run, failed_run, now
from klarflux.run_steps import STEPS, Phase
from klarflux.source_inbox import SourceStep
from klarflux.storage import Storage
from klarflux.summary import write as write_summary
from klarflux.verdicts import VerdictStep
from klarflux.work_model import WorkModelStep

DEFAULTS = {entry.name: entry.default for entry in STEPS if entry.default}
BEFORE_RETRIEVAL = (Phase.INTAKE, Phase.COLLECT)
AFTER_RETRIEVAL = tuple(phase for phase in Phase if phase not in BEFORE_RETRIEVAL)


def connect(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
    from klarflux.google_drive import buffer_files
    from klarflux.sheets import GoogleSheetsApi, SheetsStorage

    storage = SheetsStorage(GoogleSheetsApi(sheet_id))
    storage.ensure_structure()
    return buffer_files(folder_id), storage


def invalid_tabs_notice(tabs: Iterable[str]) -> list[str]:
    """Names the tabs with rows the run had to leave out, such as a mistyped rule."""
    names = ", ".join(sorted(tabs))
    return [f"Rows with invalid values were left out in the tabs: {names}."] if names else []


def main(
    connector: Callable[[str, str], tuple[Iterable[bytes], Storage]] = connect,
    role_fit: Callable[[Storage, date, Reader], Step] | None = DEFAULTS["role_fit"],
    verdicts: Callable[[Storage, date], VerdictStep] | None = DEFAULTS["verdicts"],
    sources: Callable[[Storage, date], SourceStep] | None = DEFAULTS["sources"],
    sitemaps: Callable[[Storage, date], SitemapStep] | None = DEFAULTS["sitemaps"],
    boards: Callable[[Storage, date], BoardStep] | None = DEFAULTS["boards"],
    work_models: Callable[[Storage, date, Reader], WorkModelStep] | None = DEFAULTS["work_models"],
    role_names: Callable[[Storage, date, Reader], RoleNameStep] | None = DEFAULTS["role_names"],
    must_have: Callable[[Storage, date, Reader], MustHaveStep] | None = DEFAULTS["must_have"],
) -> int:
    """Run once with every step of the step list; the parameters replace steps in tests."""
    started_at = now()
    folder_id = os.environ.get("KLARFLUX_BUFFER_FOLDER_ID", "")
    sheet_id = os.environ.get("KLARFLUX_SHEET_ID", "")
    if not folder_id or not sheet_id:
        log_event("postings.retrieve.config_missing")
        write_summary(failed_run(started_at, now(), "config-missing"))
        return 1
    factories: dict[str, Factory | None] = {
        **DEFAULTS,
        "role_fit": role_fit,
        "verdicts": verdicts,
        "sources": sources,
        "sitemaps": sitemaps,
        "boards": boards,
        "work_models": work_models,
        "role_names": role_names,
        "must_have": must_have,
    }
    try:
        files, storage = connector(folder_id, sheet_id)
        outcome = run_and_log(files, storage, now, None, None, **factories)
    except Exception as failure:
        write_summary(build_run(None, started_at, now(), failure))
        raise
    foreign_tabs = getattr(storage, "foreign_tabs", 0)
    log_event("postings.settings", invalid=len(outcome.settings))
    for event, step_report in outcome.reports(BEFORE_RETRIEVAL):
        log_event(event, **step_report.log)
    invalid_rows = getattr(storage, "invalid_rows", 0)
    report(outcome.result, invalid_rows=invalid_rows, foreign_tabs=foreign_tabs)
    for event, step_report in outcome.reports(AFTER_RETRIEVAL):
        log_event(event, **step_report.log)
    log_event("postings.health", findings=len(outcome.health))
    write_summary(
        outcome.run,
        handed_over=outcome.result.handed_over,
        foreign_tabs=foreign_tabs,
        notices=[*outcome.notices, *invalid_tabs_notice(getattr(storage, "invalid_tabs", ()))],
        status=outcome.summary_rows,
    )
    shortlist = outcome.steps.get("shortlist")
    sorted_out = sum(
        getattr(shortlist, name, 0)
        for name in (
            "must_have_excluded",
            "location_excluded",
            "level_excluded",
            "role_fit_excluded",
        )
    )
    publish_outcome(storage, sorted_out, os.environ.get("KLARFLUX_OUTCOME_FILE", ""), now())
    return 0


if __name__ == "__main__":
    sys.exit(guarded(main, "postings.retrieve.failed"))
