"""Must-have step of the daily run and its validation against past verdicts (#212).

The step checks the postings that can reach the shortlist first, then postings
with a verdict, within limits, and never fails the run. Its validation compares
the latest check per posting with the candidate's latest verdict, which is how
the check left shadow mode (#257).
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
from klarflux.drive_times import stored_nearby
from klarflux.models import (
    CheckResult,
    CoarseOutcome,
    MustHaveCheck,
    Posting,
    PostingVerdict,
    RoleFitResult,
    Source,
    Verdict,
    latest_verdicts,
)
from klarflux.must_have import check
from klarflux.shortlist import is_open, latest_role_fits
from klarflux.storage import Storage
from klarflux.title_triage import Texts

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

MAX_TEXT_TRIES = 3
"""Days on which the text of a posting is tried before it counts as having none."""


@dataclass
class MustHaveStep:
    """Outcome of the must-have step of a run: technical figures and notices only."""

    checked: int = 0
    conflicts: int = 0
    without_text: int = 0
    due: int = 0
    """Postings due for a check in this run, within its cap (#308)."""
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
    fits: Mapping[str, RoleFitResult] | None = None,
    texts: Texts | None = None,
    today: date | None = None,
) -> list[Posting]:
    """Postings to check, the ones that can reach the shortlist first (#215).

    First new postings found since the start date that are open or not yet
    classified, newest first; then older open postings, once each (#215, AC 9);
    then the remaining postings with a verdict, for the validation. A posting whose
    role fit is *does not fit* without a *keep*, or that was dismissed, never reaches
    the shortlist, so it is checked only for the validation, if at all. Postings
    filtered by a keyword rule and postings already checked are left out.

    A check without text does not settle a posting whose source delivers texts
    (``texts``): its page may only have failed once. Such postings come last, once
    per day, on up to ``MAX_TEXT_TRIES`` days.
    """
    fits = fits or {}
    settled = {c.posting_key for c in checks if c.model is not None or c.checked_on == today}
    tries = Counter(c.posting_key for c in checks)

    def due(p: Posting) -> bool:
        if p.outcome is CoarseOutcome.FILTERED or p.posting_key in settled:
            return False
        tried = tries[p.posting_key]
        return not tried or (
            texts is not None and texts.delivers_text(p) and tried < MAX_TEXT_TRIES
        )

    candidates = [p for p in reversed(postings) if due(p)]

    def verdict_of(p: Posting) -> Verdict | None:
        latest = verdicts.get(p.posting_key)
        return latest.verdict if latest else None

    def unclassified(p: Posting) -> bool:
        return p.posting_key not in fits and verdict_of(p) is not Verdict.DISMISS

    def open_(p: Posting) -> bool:
        return is_open(fits.get(p.posting_key), verdict_of(p))

    new = [p for p in candidates if p.found_on >= since and (open_(p) or unclassified(p))]
    older = [p for p in candidates if p.found_on < since and open_(p)]
    taken = {p.posting_key for p in (*new, *older)}
    judged = [p for p in candidates if p.posting_key in verdicts and p.posting_key not in taken]
    return sorted(new + older + judged, key=lambda p: tries[p.posting_key] > 0)


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    model_factory: Callable[[], Model],
    text_reader: Callable[[Source, str], str | None] | None = None,
) -> MustHaveStep:
    """Check postings that can reach the shortlist, then postings with a verdict; never fails."""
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
        fits = latest_role_fits(storage.all_role_fits())
        todo = to_check(
            storage.all_postings(),
            checks,
            latest_verdicts(verdicts),
            since,
            fits,
            Texts.read(storage),
            today,
        )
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
    step.due = len(todo[:limit])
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
            nearby=stored_nearby(storage, no_gos),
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
