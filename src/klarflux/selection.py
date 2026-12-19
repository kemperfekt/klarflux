"""Which open postings the shortlist lists, and what it leaves out (#123, #249, #257, #331).

Split from ``klarflux.shortlist``, which ranks the listed postings. A posting is
open while its role fit that counts is *fits* or *unsure*, or the candidate kept
it; a posting without a role fit from text goes to the title triage instead
(``klarflux.title_triage``). No model call (P4).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from klarflux.copies import CopyMatch, Dismissed, copies_of, dismissed
from klarflux.exclusions import Excluded, Exclusion
from klarflux.models import (
    PENDING_STATUSES,
    ApplicationStatus,
    CoarseOutcome,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Verdict,
)
from klarflux.title_triage import Texts, candidates, from_text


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


@dataclass
class Selection:
    """Open postings, and how many were left out because of a copy or a status."""

    listed: list[Posting] = field(default_factory=list)
    copies: Counter[CopyMatch] = field(default_factory=Counter)
    dealt_with: int = 0
    excluded: Counter[Exclusion] = field(default_factory=Counter)
    sorted_out: list[tuple[Posting, Excluded]] = field(default_factory=list)
    triage: list[Posting] = field(default_factory=list)
    """Open postings without a role fit from text, for the title triage (#331)."""


def _dealt_with(status: ApplicationStatus | None) -> bool:
    return status is not None and status not in PENDING_STATUSES


def open_postings(
    postings: Sequence[Posting],
    fits: Mapping[str, RoleFitResult],
    latest: Mapping[str, PostingVerdict],
    statuses: Mapping[str, ApplicationStatus],
    exclusions: Mapping[str, Excluded],
    triage: frozenset[str] = frozenset(),
) -> Selection:
    """Open postings; postings dealt with and their copies are left out (#108).

    A posting with a no-go exclusion is left out unless its latest verdict is
    *keep* (#257). A posting in ``triage`` without a role fit goes to the title
    triage unless a deterministic rule sorts it out (#331).
    """
    gone = dismissed(postings, latest)
    done = copies_of([p for p in postings if _dealt_with(statuses.get(p.posting_key))])
    selection = Selection()
    for posting in postings:
        key = posting.posting_key
        verdict = latest[key].verdict if key in latest else None
        if posting.outcome is CoarseOutcome.FILTERED:
            continue
        if key not in fits:
            if key in triage:
                _triage(selection, posting, verdict, exclusions.get(key), gone, done, statuses)
            continue
        if not is_open(fits[key], verdict):
            if verdict is None:
                why = Excluded(Exclusion.ROLE_FIT, fits[key].reason)
                selection.excluded[why.kind] += 1
                selection.sorted_out.append((posting, why))
            continue
        if key in exclusions and verdict is not Verdict.KEEP:
            selection.excluded[exclusions[key].kind] += 1
            selection.sorted_out.append((posting, exclusions[key]))
            continue
        status = statuses.get(key)
        if _dealt_with(status) or (status is None and done.match(posting) is not None):
            selection.dealt_with += 1
            continue
        match = gone.match(posting) if verdict is None else None
        if match is not None:
            selection.copies[match] += 1
            continue
        selection.listed.append(posting)
    return selection


def _triage(
    selection: Selection,
    posting: Posting,
    verdict: Verdict | None,
    why: Excluded | None,
    gone: Dismissed,
    done: Dismissed,
    statuses: Mapping[str, ApplicationStatus],
) -> None:
    """Sort a posting without a role fit from text into the title triage (#331).

    A dismissed posting is left out; a deterministic exclusion sorts it out, except
    waiting for text, which is what the triage is for; a kept posting is listed.
    """
    if verdict is Verdict.DISMISS:
        return
    if why is not None and why.kind is not Exclusion.WAITING_FOR_TEXT and verdict is None:
        selection.excluded[why.kind] += 1
        selection.sorted_out.append((posting, why))
        return
    status = statuses.get(posting.posting_key)
    if _dealt_with(status) or (status is None and done.match(posting) is not None):
        selection.dealt_with += 1
        return
    match = gone.match(posting) if verdict is None else None
    if match is not None:
        selection.copies[match] += 1
        return
    (selection.listed if verdict is Verdict.KEEP else selection.triage).append(posting)


def counting_fits(
    postings: Sequence[Posting], role_fits: Iterable[RoleFitResult], texts: Texts | None
) -> tuple[dict[str, RoleFitResult], frozenset[str]]:
    """The role fits that count and the postings for the triage; no triage without ``texts``."""
    if texts is None:
        return latest_role_fits(role_fits), frozenset()
    return latest_role_fits(from_text(postings, role_fits, texts)), candidates(postings, texts)
