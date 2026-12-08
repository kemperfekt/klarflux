"""The ranked application backlog (#123).

Every run rewrites the tab ``shortlist`` with the open postings, strictly
ranked, so that the candidate spends limited capacity for applications on the
best-fitting postings first. The ranking is a proposal; the decision stays with
the candidate (P1).

A posting filtered by a keyword rule is never listed (#213). Otherwise, open
means: the role fit that counts is *fits* or *unsure*, or the latest
verdict is *keep*; a latest verdict *dismiss* always leaves the posting out.
A posting without a verdict of its own is left out when a copy of it was
dismissed: same link, or same employer and normalised title (#249).
Postings the candidate decided to apply to come first, ranked by the role
level the candidate set, then the work model (*unknown* between *good* and
*ok*, P9), then the newest found first (#128). All other open postings follow,
ordered by fit (*fits*, *unsure*, *does not fit*), then postings the candidate
kept before the others, then the newest found first (#125).
Deterministic code, no model call (P4); counts only in logs (P8).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from klarflux.copies import CopyMatch, dismissed
from klarflux.models import (
    APPLY_DECISIONS,
    CoarseOutcome,
    Level,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    RoleNameMatch,
    ShortlistItem,
    Verdict,
    WorkModelAssessment,
    WorkModelLevel,
    latest_verdicts,
)
from klarflux.storage import Storage

FIT_ORDER = {RoleFit.FITS: 0, RoleFit.UNSURE: 1, RoleFit.DOES_NOT_FIT: 2}
ROLE_ORDER = {Level.VERY_GOOD: 0, Level.GOOD: 1, Level.OK: 2}
WORK_ORDER = {
    WorkModelLevel.VERY_GOOD: 0,
    WorkModelLevel.GOOD: 1,
    WorkModelLevel.UNKNOWN: 2,
    WorkModelLevel.OK: 3,
}
NOTICE_FAILED = "The shortlist could not be written; the next run tries again."


def latest_role_fits(results: Iterable[RoleFitResult]) -> dict[str, RoleFitResult]:
    """The role fit that counts per posting: the latest valid one, later rows win ties.

    A result without a valid answer counts only while there is no valid one, so
    an invalid answer never replaces a valid classification (#125).
    """
    latest: dict[str, RoleFitResult] = {}
    for result in results:
        current = latest.get(result.posting_key)
        if (
            current is None
            or (result.valid and not current.valid)
            or (result.valid == current.valid and result.classified_on >= current.classified_on)
        ):
            latest[result.posting_key] = result
    return latest


def is_open(fit: RoleFitResult | None, verdict: Verdict | None) -> bool:
    if verdict is Verdict.DISMISS:
        return False
    if verdict is Verdict.KEEP:
        return True
    return fit is not None and fit.fit is not RoleFit.DOES_NOT_FIT


def _open(
    postings: Sequence[Posting],
    fits: Mapping[str, RoleFitResult],
    latest: Mapping[str, PostingVerdict],
) -> tuple[list[Posting], Counter[CopyMatch]]:
    """Open postings, and how many were left out only because a copy was dismissed."""
    gone = dismissed(postings, latest)
    listed: list[Posting] = []
    copies: Counter[CopyMatch] = Counter()
    for posting in postings:
        key = posting.posting_key
        verdict = latest[key].verdict if key in latest else None
        if (
            posting.outcome is CoarseOutcome.FILTERED
            or key not in fits
            or not is_open(fits[key], verdict)
        ):
            continue
        match = gone.match(posting) if verdict is None else None
        if match is not None:
            copies[match] += 1
            continue
        listed.append(posting)
    return listed, copies


def copies_left_out(
    postings: Sequence[Posting],
    role_fits: Iterable[RoleFitResult],
    verdicts: Sequence[PostingVerdict],
) -> Counter[CopyMatch]:
    """Postings that would be listed but for a dismissed copy, by how they match (#249)."""
    return _open(postings, latest_role_fits(role_fits), latest_verdicts(verdicts))[1]


def build(
    postings: Sequence[Posting],
    role_fits: Iterable[RoleFitResult],
    verdicts: Sequence[PostingVerdict],
    work_models: Iterable[WorkModelAssessment] = (),
    role_name_matches: Iterable[RoleNameMatch] = (),
) -> list[ShortlistItem]:
    """Open postings with a role fit, strictly ranked from 1."""
    fits = latest_role_fits(role_fits)
    latest = latest_verdicts(verdicts)
    work = {a.posting_key: a.level for a in work_models}
    role_names = {m.posting_key: m.role_name for m in role_name_matches}
    entries = [
        (posting, fits[posting.posting_key], latest.get(posting.posting_key))
        for posting in _open(postings, fits, latest)[0]
    ]

    def order(entry: tuple[Posting, RoleFitResult, PostingVerdict | None]) -> tuple[object, ...]:
        posting, fit, verdict = entry
        newest = -posting.found_on.toordinal()
        if verdict is not None and verdict.decision in APPLY_DECISIONS:
            role = ROLE_ORDER[verdict.role_level] if verdict.role_level else len(ROLE_ORDER)
            level = work.get(posting.posting_key, WorkModelLevel.UNKNOWN)
            return (0, role, WORK_ORDER[level], newest, posting.posting_key)
        kept = verdict is not None and verdict.verdict is Verdict.KEEP
        return (1, FIT_ORDER[fit.fit], not kept, newest, posting.posting_key)

    entries.sort(key=order)
    return [
        ShortlistItem(
            rank=rank,
            fit=fit.fit,
            title=posting.title,
            employer=posting.employer,
            location=posting.location,
            verdict=verdict.verdict if verdict else None,
            reason=fit.reason,
            url=posting.url,
            found_on=posting.found_on,
            posting_key=posting.posting_key,
            decision=verdict.decision if verdict else None,
            role_level=verdict.role_level if verdict else None,
            work_model=work.get(posting.posting_key),
            role_name=role_names.get(posting.posting_key),
        )
        for rank, (posting, fit, verdict) in enumerate(entries, 1)
    ]


@dataclass
class ShortlistStep:
    """Outcome of the shortlist step: the number of entries written, copies left out."""

    entries: int = 0
    copies_by_link: int = 0
    copies_by_title: int = 0
    notices: list[str] = field(default_factory=list)


def run_step(storage: Storage) -> ShortlistStep:
    """Rewrite the shortlist; never fails the run."""
    step = ShortlistStep()
    try:
        postings = storage.all_postings()
        role_fits = storage.all_role_fits()
        verdicts = storage.verdicts()
        items = build(
            postings,
            role_fits,
            verdicts,
            storage.all_work_models(),
            storage.role_name_matches(),
        )
        storage.replace_shortlist(items)
    except Exception:
        step.notices.append(NOTICE_FAILED)
        return step
    step.entries = len(items)
    copies = copies_left_out(postings, role_fits, verdicts)
    step.copies_by_link = copies[CopyMatch.LINK]
    step.copies_by_title = copies[CopyMatch.TITLE]
    return step
