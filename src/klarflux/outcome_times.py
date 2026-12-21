"""Durations behind the outcome figures (docs/product/outcome-kpis.md, #343, #344).

Day precision only, because the sheet stores days. No model call (P4).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date
from decimal import Decimal

from klarflux.models import (
    APPLY_DECISIONS,
    ApplicationEvent,
    ApplicationStatus,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
)


def ratio(part: Decimal | int, whole: Decimal | int) -> Decimal | None:
    return Decimal(part) / Decimal(whole) if whole else None


def first_applied(events: Iterable[ApplicationEvent]) -> dict[str, date]:
    """The first day the candidate reported ``applied``, per posting."""
    applied: dict[str, date] = {}
    for event in events:
        if event.status is ApplicationStatus.APPLIED:
            day = applied.get(event.posting_key)
            if day is None or event.given_on < day:
                applied[event.posting_key] = event.given_on
    return applied


def first_apply_decision(verdicts: Iterable[PostingVerdict]) -> dict[str, date]:
    """The first day the candidate decided to apply, per posting."""
    decided: dict[str, date] = {}
    for verdict in verdicts:
        if verdict.decision in APPLY_DECISIONS:
            day = decided.get(verdict.posting_key)
            if day is None or verdict.given_on < day:
                decided[verdict.posting_key] = verdict.given_on
    return decided


def _average_days(pairs: Iterable[tuple[date, date]]) -> Decimal | None:
    days = [(end - start).days for start, end in pairs]
    days = [d for d in days if d >= 0]
    return ratio(sum(days), len(days))


def days_to_application(
    postings: Iterable[Posting],
    events: Iterable[ApplicationEvent],
    since: date | None = None,
) -> Decimal | None:
    """Average days from first finding to the first ``applied`` event.

    With ``since``, only applications reported on or after that day count.
    """
    found = {p.posting_key: p.found_on for p in postings}
    return _average_days(
        (found[key], day)
        for key, day in first_applied(events).items()
        if key in found and (since is None or day >= since)
    )


def split_days(
    postings: Iterable[Posting],
    verdicts: Iterable[PostingVerdict],
    events: Iterable[ApplicationEvent],
    since: date,
) -> tuple[Decimal | None, Decimal | None]:
    """For applications since ``since``: finding to decision, and decision to applied."""
    found = {p.posting_key: p.found_on for p in postings}
    decided = first_apply_decision(verdicts)
    applied = {
        key: day
        for key, day in first_applied(events).items()
        if day >= since and key in found and key in decided
    }
    return (
        _average_days((found[key], decided[key]) for key in applied),
        _average_days((decided[key], day) for key, day in applied.items()),
    )


def first_shown(postings: Iterable[Posting], role_fits: Iterable[RoleFitResult]) -> dict[str, date]:
    """Estimated first day a posting could be shown to the candidate.

    The first day of a valid role fit *fits* or *unsure*; without one the
    posting went to the title triage on the day it was found. Later checks
    (must-have, waiting for text) are not dated, so the estimate is a lower bound.
    """
    shown = {p.posting_key: p.found_on for p in postings}
    judged: dict[str, date] = {}
    for fit in role_fits:
        if fit.valid and fit.fit is not RoleFit.DOES_NOT_FIT:
            day = judged.get(fit.posting_key)
            if day is None or fit.classified_on < day:
                judged[fit.posting_key] = fit.classified_on
    return {key: max(day, judged.get(key, day)) for key, day in shown.items()}


def shown_days(
    postings: Sequence[Posting],
    role_fits: Iterable[RoleFitResult],
    verdicts: Iterable[PostingVerdict],
    events: Iterable[ApplicationEvent],
    since: date,
) -> tuple[Decimal | None, Decimal | None]:
    """For applications since ``since``: finding to shown, and shown to decision."""
    found = {p.posting_key: p.found_on for p in postings}
    shown = first_shown(postings, role_fits)
    decided = first_apply_decision(verdicts)
    keys = [
        key
        for key, day in first_applied(events).items()
        if day >= since and key in found and key in decided
    ]
    capped = {key: min(shown[key], decided[key]) for key in keys}
    return (
        _average_days((found[key], capped[key]) for key in keys),
        _average_days((capped[key], decided[key]) for key in keys),
    )
