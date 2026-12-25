"""The step list of a run (#226): which steps run, in which order, and what they report.

A new step is one entry in ``STEPS`` plus its own module; the run and the run
log go through the list and never name a step. Intake and collecting steps run
before retrieval, and collecting steps hand their postings to it; assessing
steps run after it, and those that read posting texts share the run's one text
reader (#219). The shortlist and the source status always run last, with inputs
only the run has.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any

from klarflux.alert_texts import AlertTextStep
from klarflux.ats_board import BoardStep
from klarflux.career_sitemap import SitemapStep
from klarflux.drive_times import DriveTimeStep
from klarflux.health import Context, Finding
from klarflux.must_have_step import (
    STATUS_NO_GOS,
    STATUS_NO_MODEL,
    STATUS_NOT_STARTED,
    MustHaveStep,
)
from klarflux.posting_texts import Reader
from klarflux.recall_probe import RecallStep
from klarflux.role_fit import Step
from klarflux.role_names import RoleNameStep
from klarflux.run_log import Report
from klarflux.shortlist_step import ShortlistStep
from klarflux.source_inbox import SourceStep
from klarflux.source_status import SourceStatusStep
from klarflux.storage import Storage
from klarflux.title_shadow import ShadowStep
from klarflux.verdicts import VerdictStep
from klarflux.work_model import WorkModelStep


class Phase(StrEnum):
    INTAKE = "intake"
    """Before retrieval; called with storage and day."""
    COLLECT = "collect"
    """Before retrieval, called with storage and day; the result carries ``postings``,
    ``sources``, ``attempted`` and ``failed`` for retrieval and the source status."""
    ASSESS = "assess"
    """After retrieval; called with storage and day."""
    TEXTS = "texts"
    """After retrieval; called with storage, day and the run's text reader."""
    FINAL = "final"
    """Runs last of the steps with an effect, called by the run itself."""
    SHADOW = "shadow"
    """After the final steps, called with storage and day; measures and changes nothing."""


@dataclass(frozen=True)
class StepEntry:
    name: str
    """Key of the step: its factory parameter and its place in the outcome."""
    event_name: str
    """Its CI log event, below ``postings.``."""
    phase: Phase
    empty: Callable[[], Any]
    """The result of a step that does not run."""
    report: Callable[[Any], Report]
    default: Callable[..., Any] | None = None
    """The factory a scheduled run uses."""
    health: Callable[[Any, Context], Sequence[Finding]] | None = None
    """The step's health rule (#308): what it should have delivered, given the run's inputs."""

    @property
    def event(self) -> str:
        return f"postings.{self.event_name}"


def work_model_step(storage: Storage, today: date, texts: Reader) -> WorkModelStep:
    from klarflux.ai import model_from_env
    from klarflux.google_drive import read_document
    from klarflux.work_model import run_step

    return run_step(storage, today, os.environ, read_document, model_from_env, texts)


def must_have_step(storage: Storage, today: date, texts: Reader) -> MustHaveStep:
    """Must-have check (ADR-0032, #212), with the texts role fit reads."""
    from klarflux.ai import model_from_env
    from klarflux.must_have_step import run_step

    return run_step(storage, today, os.environ, model_from_env, texts)


def role_name_step(storage: Storage, today: date, texts: Reader) -> RoleNameStep:
    from klarflux.ai import model_from_env
    from klarflux.google_drive import read_document
    from klarflux.role_names import run_step

    return run_step(storage, today, os.environ, read_document, model_from_env, texts)


def role_fit_step(storage: Storage, today: date, texts: Reader) -> Step:
    from klarflux.ai import model_from_env
    from klarflux.google_drive import read_document
    from klarflux.role_fit import run_step

    return run_step(storage, today, os.environ, read_document, model_from_env, texts)


def alert_text_step(storage: Storage, today: date) -> AlertTextStep:
    """Posting texts for alert postings from the employer's public job board (#216)."""
    from klarflux.ai import model_from_env
    from klarflux.alert_texts import run_step
    from klarflux.google_drive import read_document

    return run_step(storage, today, os.environ, read_document, model_from_env)


def title_shadow_step(storage: Storage, today: date) -> ShadowStep:
    """Shadow test of the AI on the titles of the triage (#340); without effect."""
    from klarflux.ai import model_from_env
    from klarflux.google_drive import read_document
    from klarflux.title_shadow import run_step

    return run_step(storage, today, os.environ, read_document, model_from_env)


def verdict_step(storage: Storage, today: date) -> VerdictStep:
    from klarflux.google_drive import read_document
    from klarflux.verdicts import run_step

    return run_step(storage, today, os.environ, read_document)


def source_step(storage: Storage, today: date) -> SourceStep:
    from klarflux.google_drive import read_document
    from klarflux.source_inbox import run_step

    return run_step(storage, today, os.environ, read_document)


def recall_step(storage: Storage, today: date) -> RecallStep:
    """Recall probe lines from the recall inbox, with their cause (ADR-0035, #285)."""
    from klarflux.google_drive import read_document
    from klarflux.recall_probe import run_step

    return run_step(storage, today, os.environ, read_document)


def sitemap_step(storage: Storage, today: date) -> SitemapStep:
    from klarflux.career_sitemap import run_step

    return run_step(storage, today, os.environ)


def drive_time_step(storage: Storage, today: date) -> DriveTimeStep:
    """Drive times from the home place to new workplaces (#276, ADR-0034)."""
    from klarflux.drive_times import run_step

    return run_step(storage, today, os.environ)


def board_step(storage: Storage, today: date) -> BoardStep:
    """Job boards of applicant tracking systems (#7) and remote job boards (#169)."""
    from klarflux.ats_board import run_step
    from klarflux.remote_board import run_step as search_remote

    step = run_step(storage, today, os.environ)
    remote = search_remote(storage, today, os.environ)
    step.postings += remote.postings
    step.sources += remote.sources
    step.skipped += remote.skipped
    step.errors.update(remote.errors)
    step.notices += remote.notices
    step.attempted |= remote.attempted
    step.failed.update(remote.failed)
    return step


def _sources(s: SourceStep) -> Report:
    return Report(
        fields={"sources_taken_over": s.taken_over},
        log={"taken_over": s.taken_over, "invalid": s.invalid, "notices": len(s.notices)},
        notices=s.notices,
        errors=s.errors,
    )


def _recall(s: RecallStep) -> Report:
    return Report(
        fields={
            "recall_lines_taken_over": s.taken_over,
            "recall_lines_invalid": s.invalid,
            "sample_lines_taken_over": s.samples_taken_over,
        },
        log={
            "taken_over": s.taken_over,
            "samples_taken_over": s.samples_taken_over,
            "invalid": s.invalid,
            "waiting": s.waiting,
            "evaluation_rows": s.evaluation_rows,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
    )


def _sitemaps(s: SitemapStep) -> Report:
    return Report(
        fields={"pages_fetched": s.pages_fetched, "pages_skipped": s.pages_skipped},
        log={
            "sources": s.sources,
            "pages_fetched": s.pages_fetched,
            "pages_skipped": s.pages_skipped,
            "postings": len(s.postings),
            "pending": s.pending,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
    )


def _boards(s: BoardStep) -> Report:
    return Report(
        fields={"board_postings": len(s.postings), "board_postings_skipped": s.skipped},
        log={
            "sources": s.sources,
            "postings": len(s.postings),
            "skipped": s.skipped,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
    )


def _must_have(s: MustHaveStep) -> Report:
    validation = {
        "validation_kept_conflict": s.validation.kept_conflict,
        "validation_dismissed_checked": s.validation.dismissed_checked,
        "validation_dismissed_conflict": s.validation.dismissed_conflict,
    }
    return Report(
        fields={
            "must_have_checked": s.checked,
            "must_have_conflicts": s.conflicts,
            "must_have_without_text": s.without_text,
            **validation,
        },
        log={
            "checked": s.checked,
            "conflicts": s.conflicts,
            "without_text": s.without_text,
            **validation,
            "max_output_tokens": s.max_output_tokens,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
        cost_eur=s.cost_eur,
        summary={"Must-have check": s.status},
    )


def _role_fit(s: Step) -> Report:
    return Report(
        fields={
            "postings_classified": s.classified,
            "postings_with_text": s.with_text,
            "judged_without_text": s.classified - s.with_text,
        },
        log={
            "classified": s.classified,
            "rechecked": s.rechecked,
            "with_text": s.with_text,
            "title_only": s.classified - s.with_text,
            "left_without_text": s.without_text,
            "max_output_tokens": s.max_output_tokens,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
        cost_eur=s.cost_eur,
    )


def _alert_texts(s: AlertTextStep) -> Report:
    return Report(
        fields={"alert_lookups_tried": s.tried, "alert_lookups_found": s.found},
        log={
            "tried": s.tried,
            "found": s.found,
            "postponed": s.postponed,
            "judged": s.judged,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
        cost_eur=s.cost_eur,
    )


def _verdicts(s: VerdictStep) -> Report:
    return Report(
        fields={
            "verdicts_taken_over": s.taken_over,
            "application_events_taken_over": s.events_taken_over,
            "verdict_lines_invalid": s.invalid,
        },
        log={
            "taken_over": s.taken_over,
            "application_events_taken_over": s.events_taken_over,
            "invalid": s.invalid,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
    )


def _work_model(s: WorkModelStep) -> Report:
    return Report(
        fields={"work_models_assessed": s.assessed},
        log={"assessed": s.assessed, "notices": len(s.notices)},
        notices=s.notices,
        errors=s.errors,
        cost_eur=s.cost_eur,
    )


def _role_names(s: RoleNameStep) -> Report:
    return Report(
        fields={
            "role_names_taken_over": s.taken_over,
            "role_names_judged": s.judged,
            "role_names_proposed": s.proposed,
        },
        log={
            "taken_over": s.taken_over,
            "invalid": s.invalid,
            "judged": s.judged,
            "proposed": s.proposed,
            "suggestions": s.suggestions,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
        cost_eur=s.cost_eur,
    )


def _shortlist(s: ShortlistStep) -> Report:
    return Report(
        fields={
            "shortlist_entries": s.entries,
            "copies_dismissed_by_link": s.copies_by_link,
            "copies_dismissed_by_title": s.copies_by_title,
            "postings_dealt_with": s.dealt_with,
            "copies_merged": s.copies_merged,
            "must_have_excluded": s.must_have_excluded,
            "location_excluded": s.location_excluded,
            "level_excluded": s.level_excluded,
            "waiting_for_text": s.waiting_for_text,
            "role_fit_excluded": s.role_fit_excluded,
            "in_progress_entries": s.in_progress,
            "title_triage": s.title_triage,
        },
        log={
            "entries": s.entries,
            "in_progress": s.in_progress,
            "copies_by_link": s.copies_by_link,
            "copies_by_title": s.copies_by_title,
            "dealt_with": s.dealt_with,
            "copies_merged": s.copies_merged,
            "must_have_excluded": s.must_have_excluded,
            "location_excluded": s.location_excluded,
            "level_excluded": s.level_excluded,
            "waiting_for_text": s.waiting_for_text,
            "role_fit_excluded": s.role_fit_excluded,
            "title_triage": s.title_triage,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
    )


def _drive_times(s: DriveTimeStep) -> Report:
    return Report(
        log={
            "looked_up": s.looked_up,
            "routed": s.routed,
            "not_found": s.not_found,
            "waiting": s.waiting,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
    )


def _title_shadow(s: ShadowStep) -> Report:
    t = s.tally
    return Report(
        log={
            "judged": s.judged,
            "kept": t.kept,
            "lost": t.lost,
            "dismissed": t.dismissed,
            "saved": t.saved,
            "notices": len(s.notices),
        },
        notices=s.notices,
        errors=s.errors,
        cost_eur=s.cost_eur,
        summary={
            "Shadow test on titles: kept postings lost": f"{t.lost} of {t.kept}",
            "Shadow test on titles: dismissals saved": f"{t.saved} of {t.dismissed}",
        },
    )


def _source_status(s: SourceStatusStep) -> Report:
    return Report(
        fields={"silent_sources": s.silent, "failed_sources": s.failed},
        log={"sources": s.rows, "silent": s.silent, "failed": s.failed},
        notices=s.notices,
    )


def _role_fit_health(s: Step, c: Context) -> list[Finding]:
    found: list[Finding] = []
    if s.classified > s.with_text:
        found.append(
            Finding(
                "role-fit-without-text",
                f"Health check: role fit judged {s.classified - s.with_text} postings without "
                "text; such postings belong in the title triage (#331).",
            )
        )
    quiet = not s.classified and not s.without_text
    if c.retrieval.passed and quiet and not s.errors and not c.ai_capped:
        found.append(
            Finding(
                "role-fit-nothing-classified",
                f"Health check: role fit classified no posting although {c.retrieval.passed} "
                "new postings passed the filters.",
            )
        )
    return found


def _must_have_health(s: MustHaveStep, c: Context) -> list[Finding]:
    if s.errors or c.ai_capped:
        return []
    if c.scheduled and s.status in (STATUS_NOT_STARTED, STATUS_NO_GOS, STATUS_NO_MODEL):
        return [
            Finding(
                "must-have-skipped",
                "Health check: the must-have check was skipped in a scheduled run, "
                "so postings with a no-go can reach the shortlist.",
            )
        ]
    if s.due and not s.checked:
        return [
            Finding(
                "must-have-nothing-checked",
                f"Health check: the must-have check checked no posting although {s.due} were due.",
            )
        ]
    return []


def _alert_text_health(s: AlertTextStep, c: Context) -> list[Finding]:
    if s.errors:
        return []
    if c.alert_postings_found and not s.alert_postings:
        return [
            Finding(
                "alert-texts-sees-no-alert-postings",
                f"Health check: the alert text lookup sees no alert posting although today's "
                f"alerts held {c.alert_postings_found}.",
            )
        ]
    if s.due and not s.tried and not s.postponed and not c.time_limit:
        return [
            Finding(
                "alert-texts-nothing-looked-up",
                f"Health check: the alert text lookup looked up no posting although {s.due} "
                "were due.",
            )
        ]
    return []


def findings(steps: Mapping[str, Any], ran: set[str], context: Context) -> list[Finding]:
    """Health findings of every step that ran and has a rule, in running order."""
    return [
        finding
        for entry in STEPS
        if entry.health is not None and entry.name in ran and entry.name in steps
        for finding in entry.health(steps[entry.name], context)
    ]


STEPS: tuple[StepEntry, ...] = (
    StepEntry("sources", "sources", Phase.INTAKE, SourceStep, _sources, source_step),
    StepEntry("sitemaps", "sitemaps", Phase.COLLECT, SitemapStep, _sitemaps, sitemap_step),
    StepEntry("boards", "ats_boards", Phase.COLLECT, BoardStep, _boards, board_step),
    StepEntry(
        "drive_times", "drive_times", Phase.ASSESS, DriveTimeStep, _drive_times, drive_time_step
    ),
    StepEntry(
        "must_have",
        "must_have",
        Phase.TEXTS,
        MustHaveStep,
        _must_have,
        must_have_step,
        _must_have_health,
    ),
    StepEntry(
        "role_fit", "role_fit", Phase.TEXTS, Step, _role_fit, role_fit_step, _role_fit_health
    ),
    StepEntry(
        "alert_texts",
        "alert_texts",
        Phase.ASSESS,
        AlertTextStep,
        _alert_texts,
        alert_text_step,
        _alert_text_health,
    ),
    StepEntry("verdicts", "verdicts", Phase.ASSESS, VerdictStep, _verdicts, verdict_step),
    StepEntry(
        "work_models", "work_model", Phase.TEXTS, WorkModelStep, _work_model, work_model_step
    ),
    StepEntry("role_names", "role_names", Phase.TEXTS, RoleNameStep, _role_names, role_name_step),
    StepEntry("recall", "recall_probe", Phase.ASSESS, RecallStep, _recall, recall_step),
    StepEntry("shortlist", "shortlist", Phase.FINAL, ShortlistStep, _shortlist),
    StepEntry("source_status", "source_status", Phase.FINAL, SourceStatusStep, _source_status),
    StepEntry(
        "title_shadow",
        "title_shadow",
        Phase.SHADOW,
        ShadowStep,
        _title_shadow,
        title_shadow_step,
    ),
)
"""Every step of a run in running order; reports, notices and CI log events follow it."""
