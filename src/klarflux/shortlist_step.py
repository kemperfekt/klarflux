"""The shortlist step of the daily run: rewrites shortlist, in_progress, sorted_out and
title_triage (#123, #280, #331).

The ranking itself lives in ``klarflux.shortlist``; this step reads its inputs,
including the stored drive times for the ``presence`` no-go (#276), and never
fails the run.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from klarflux.copies import CopyMatch, groups
from klarflux.drive_times import stored_nearby
from klarflux.exclusions import Exclusion, sorted_out
from klarflux.shortlist import build, select, split
from klarflux.sorted_out_sample import mark
from klarflux.storage import Storage
from klarflux.title_triage import Texts
from klarflux.title_triage import items as triage_items

SHORTLIST_ERROR = "shortlist-unwritable"
NOTICE_FAILED = "The shortlist could not be written; the next run tries again."
NOTICE_IN_PROGRESS_FAILED = "The tab in_progress could not be written; the next run tries again."
NOTICE_SORTED_OUT_FAILED = "The tab sorted_out could not be written; the next run tries again."
NOTICE_TRIAGE_FAILED = "The tab title_triage could not be written; the next run tries again."


@dataclass
class ShortlistStep:
    """Outcome of the shortlist step: the number of entries written, copies left out."""

    entries: int = 0
    in_progress: int = 0
    copies_by_link: int = 0
    copies_by_title: int = 0
    dealt_with: int = 0
    copies_merged: int = 0
    must_have_excluded: int = 0
    location_excluded: int = 0
    level_excluded: int = 0
    waiting_for_text: int = 0
    role_fit_excluded: int = 0
    title_triage: int = 0
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)

    @property
    def sorted_out_for_good(self) -> int | None:
        """Postings no later run brings back; None if this run could not tell."""
        if self.errors[SHORTLIST_ERROR]:
            return None
        return (
            self.must_have_excluded
            + self.location_excluded
            + self.level_excluded
            + self.role_fit_excluded
        )


def run_step(storage: Storage, today: date | None = None) -> ShortlistStep:
    """Rewrite the shortlist; never fails the run.

    With ``today``, the rows of this week's sample of ``sorted_out`` are marked (#308).
    """
    step = ShortlistStep()
    try:
        postings = storage.all_postings()
        role_fits = storage.all_role_fits()
        verdicts = storage.verdicts()
        events = storage.application_events()
        checks = storage.must_have_checks()
        no_gos = storage.active_no_gos()
        nearby = stored_nearby(storage, no_gos)
        texts = Texts.read(storage)
        items = build(
            postings,
            role_fits,
            verdicts,
            storage.all_work_models(),
            storage.role_name_matches(),
            events,
            frozenset(s.source_id for s in storage.active_sources() if s.full_text),
            checks,
            no_gos,
            nearby,
            texts,
        )
        undecided, kept = split(items)
        storage.replace_shortlist(undecided)
    except Exception:
        step.errors[SHORTLIST_ERROR] += 1
        step.notices.append(NOTICE_FAILED)
        return step
    step.entries = len(undecided)
    try:
        storage.replace_in_progress(kept)
        step.in_progress = len(kept)
    except Exception:
        step.errors["in-progress-unwritable"] += 1
        step.notices.append(NOTICE_IN_PROGRESS_FAILED)
    selection = select(postings, role_fits, verdicts, events, checks, no_gos, nearby, texts)
    step.copies_by_link = selection.copies[CopyMatch.LINK]
    step.copies_by_title = selection.copies[CopyMatch.TITLE]
    step.dealt_with = selection.dealt_with
    step.copies_merged = sum(item.copies or 0 for item in items)
    try:
        rows = sorted_out(selection.sorted_out)
        storage.replace_sorted_out(mark(rows, today) if today else rows)
    except Exception:
        step.errors["sorted-out-unwritable"] += 1
        step.notices.append(NOTICE_SORTED_OUT_FAILED)
    step.must_have_excluded = selection.excluded[Exclusion.MUST_HAVE]
    step.location_excluded = selection.excluded[Exclusion.LOCATION]
    step.level_excluded = selection.excluded[Exclusion.LEVEL]
    step.waiting_for_text = selection.excluded[Exclusion.WAITING_FOR_TEXT]
    step.role_fit_excluded = selection.excluded[Exclusion.ROLE_FIT]
    try:
        triage = triage_items(groups(selection.triage, lambda p: (p.found_on, p.posting_key)))
        storage.replace_title_triage(triage)
        step.title_triage = len(triage)
    except Exception:
        step.errors["title-triage-unwritable"] += 1
        step.notices.append(NOTICE_TRIAGE_FAILED)
    return step
