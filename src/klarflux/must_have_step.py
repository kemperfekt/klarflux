"""Must-have step of the daily run and its validation against past verdicts (#212).

The step checks new postings and postings with a verdict, within limits, and
never fails the run. Its validation compares the latest check per posting with
the candidate's latest verdict, which is how the check left shadow mode (#257).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from klarflux import settings
from klarflux.ai import Model, ModelError, Prices
from klarflux.batching import text_reader_for
from klarflux.models import (
    CheckResult,
    CoarseOutcome,
    MustHaveCheck,
    Posting,
    PostingVerdict,
    Source,
    Verdict,
    latest_verdicts,
)
from klarflux.must_have import check
from klarflux.storage import Storage

# Validation against past verdicts


@dataclass(frozen=True)
class Validation:
    """How the checks agree with the candidate's latest verdicts (#212)."""

    kept_conflict: int = 0
    dismissed_checked: int = 0
    dismissed_conflict: int = 0


def validate(checks: Sequence[MustHaveCheck], verdicts: Sequence[PostingVerdict]) -> Validation:
    """Latest check per posting against the latest verdict; checks without text do not count."""
    latest_check: dict[str, MustHaveCheck] = {}
    for c in checks:
        latest_check[c.posting_key] = c
    latest = latest_verdicts(verdicts)
    kept_conflict = dismissed_checked = dismissed_conflict = 0
    for key, c in latest_check.items():
        given = latest.get(key)
        if given is None or c.model is None:
            continue
        conflict = c.result is CheckResult.CONFLICT
        if given.verdict is Verdict.KEEP and conflict:
            kept_conflict += 1
        elif given.verdict is Verdict.DISMISS:
            dismissed_checked += 1
            dismissed_conflict += conflict
    return Validation(kept_conflict, dismissed_checked, dismissed_conflict)


# Step of the daily run


@dataclass
class MustHaveStep:
    """Outcome of the must-have step of a run: technical figures and notices only."""

    checked: int = 0
    conflicts: int = 0
    without_text: int = 0
    cost_eur: Decimal = Decimal(0)
    max_output_tokens: int = 0
    """Largest answer of a batch in tokens; shows how close answers come to the limit."""
    validation: Validation = field(default_factory=Validation)
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)
    status: str = "not run: step not part of this run"
    """Whether the check ran, or why not, for the run summary (#249)."""


NOTICE_NOT_STARTED = (
    "Must-have check not started: set KLARFLUX_MUST_HAVE_SINCE to the first day to check."
)
NOTICE_NO_GOS = "Must-have check skipped: the tab no_gos has no active no-gos."
NOTICE_NO_MODEL = "Must-have check: AI model not configured; postings with text follow later."
NOTICE_CAP = "Must-have check limit reached; remaining postings follow in the next runs."
STATUS_RAN = "ran"
STATUS_NOT_STARTED = "skipped: start date KLARFLUX_MUST_HAVE_SINCE not set"
STATUS_NO_GOS = "skipped: no active no-gos in the tab no_gos"
STATUS_NO_MODEL = "skipped: AI model not configured"
STATUS_UNREADABLE = "failed: sheet or posting texts could not be read"
STATUS_UNWRITABLE = "failed: checks could not be written"
NOTICE_KEPT_CONFLICT = (
    "Must-have check marks kept postings as conflict; see validation_kept_conflict."
)


def to_check(
    postings: Sequence[Posting],
    checks: Sequence[MustHaveCheck],
    verdicts: Mapping[str, PostingVerdict],
    since: date,
) -> list[Posting]:
    """New postings found since the start date, newest first, then postings with a verdict.

    Postings filtered by a keyword rule and postings already checked are left out.
    """
    checked = {c.posting_key for c in checks}
    candidates = [
        p
        for p in reversed(postings)
        if p.outcome is not CoarseOutcome.FILTERED and p.posting_key not in checked
    ]
    new = [p for p in candidates if p.found_on >= since]
    taken = {p.posting_key for p in new}
    judged = [p for p in candidates if p.posting_key in verdicts and p.posting_key not in taken]
    return new + judged


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    model_factory: Callable[[], Model],
    text_reader: Callable[[Source, str], str | None] | None = None,
) -> MustHaveStep:
    """Check new postings and postings with a verdict; never fails the run."""
    step = MustHaveStep()
    try:
        since = date.fromisoformat(env.get("KLARFLUX_MUST_HAVE_SINCE", "").strip())
    except ValueError:
        step.notices.append(NOTICE_NOT_STARTED)
        step.status = STATUS_NOT_STARTED
        return step
    try:
        no_gos = storage.active_no_gos()
        verdicts = storage.verdicts()
        checks = storage.must_have_checks()
        todo = to_check(storage.all_postings(), checks, latest_verdicts(verdicts), since)
    except Exception:
        step.errors["must-have-unreadable"] += 1
        step.status = STATUS_UNREADABLE
        return step
    if not no_gos:
        step.notices.append(NOTICE_NO_GOS)
        step.status = STATUS_NO_GOS
        return step

    text_for = text_reader_for(storage, text_reader) if text_reader else None
    if text_reader is not None and text_for is None:
        step.errors["must-have-unreadable"] += 1
        step.status = STATUS_UNREADABLE
        return step

    limit = settings.value(env, settings.MUST_HAVE_MAX_POSTINGS)
    try:
        outcome = check(
            todo[:limit],
            no_gos,
            model_factory,
            today,
            Prices.from_env(),
            max_cost_eur=settings.value(env, settings.MUST_HAVE_MAX_COST_EUR),
            text_for=text_for or (lambda _: None),
            verdicts=latest_verdicts(verdicts),
        )
    except ModelError:
        step.notices.append(NOTICE_NO_MODEL)
        step.status = STATUS_NO_MODEL
        return step
    step.cost_eur = outcome.cost_eur
    step.max_output_tokens = outcome.max_output_tokens
    step.errors.update(outcome.failures)
    try:
        storage.append_must_have_checks(outcome.results)
    except Exception:
        step.errors["must-have-unwritable"] += 1
        step.status = STATUS_UNWRITABLE
        return step
    step.status = STATUS_RAN
    step.checked = len(outcome.results)
    step.conflicts = sum(1 for r in outcome.results if r.result is CheckResult.CONFLICT)
    step.without_text = outcome.without_text
    if outcome.stopped_by_cap or len(todo) > limit:
        step.notices.append(NOTICE_CAP)
    step.validation = validate([*checks, *outcome.results], verdicts)
    if step.validation.kept_conflict:
        step.notices.append(NOTICE_KEPT_CONFLICT)
    return step
