"""The ranked application backlog (#123).

Every run rewrites the tab ``shortlist`` with the open postings, strictly
ranked, so that the candidate spends limited capacity for applications on the
best-fitting postings first. The ranking is a proposal; the decision stays with
the candidate (P1).

A posting filtered by a keyword rule is never listed (#213), nor is a posting
with a must-have conflict or an on-site or hybrid workplace outside the home
region in its listing, unless its latest verdict is *keep* (#257). Otherwise, open
means: the role fit that counts is *fits* or *unsure*, or the latest
verdict is *keep*; a latest verdict *dismiss* always leaves the posting out.
A posting without a verdict of its own is left out when a copy of it was
dismissed: same link, or same employer and normalised title (#249).
Postings the candidate decided to apply to come first, ranked by the role
level the candidate set, then the work model (*unknown* between *good* and
*ok*, P9), then the newest found first (#128). All other open postings follow,
ordered by fit (*fits*, *unsure*, *does not fit*), then postings the candidate
kept before the others, then the newest found first (#125).

The latest application event is the posting's status (ADR-0030, #108). A
posting dealt with (*applied*, *interview*, *offer*, *rejected*, *withdrawn*)
is never listed, nor is a copy of it without a status of its own. A posting
waiting for an answer (*question_sent*, *answer_received*) stays, shows its
status, and is ranked after every posting without status.

The run writes the entries in two tabs (#280): postings without a verdict go
to ``shortlist``, the candidate's working list; kept postings go to
``in_progress``. Both keep the order above and are ranked from 1.

Open copies are listed once (#182): the entry is the copy with the latest
application status or verdict, else the copy from a source with full text,
else the copy found first; ``copies`` counts the others, ``must_have`` shows
the latest must-have check. No model call (P4); counts only in logs (P8).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from klarflux.copies import CopyMatch, copies_of, dismissed, groups
from klarflux.exclusions import Excluded, Exclusion, excluded, latest_checks
from klarflux.models import (
    APPLY_DECISIONS,
    PENDING_STATUSES,
    ApplicationEvent,
    ApplicationStatus,
    CoarseOutcome,
    Level,
    MustHaveCheck,
    NoGo,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    RoleNameMatch,
    ShortlistItem,
    Verdict,
    WorkModelAssessment,
    WorkModelLevel,
    latest_statuses,
    latest_verdicts,
)
from klarflux.must_have_facts import Nearby

FIT_ORDER = {RoleFit.FITS: 0, RoleFit.UNSURE: 1, RoleFit.DOES_NOT_FIT: 2}
ROLE_ORDER = {Level.VERY_GOOD: 0, Level.GOOD: 1, Level.OK: 2}
WORK_ORDER = {
    WorkModelLevel.VERY_GOOD: 0,
    WorkModelLevel.GOOD: 1,
    WorkModelLevel.UNKNOWN: 2,
    WorkModelLevel.OK: 3,
}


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


def _dealt_with(status: ApplicationStatus | None) -> bool:
    return status is not None and status not in PENDING_STATUSES


def _open(
    postings: Sequence[Posting],
    fits: Mapping[str, RoleFitResult],
    latest: Mapping[str, PostingVerdict],
    statuses: Mapping[str, ApplicationStatus],
    exclusions: Mapping[str, Excluded],
) -> Selection:
    """Open postings; postings dealt with and their copies are left out (#108).

    A posting with a no-go exclusion is left out unless its latest verdict is
    *keep* (#257).
    """
    gone = dismissed(postings, latest)
    done = copies_of([p for p in postings if _dealt_with(statuses.get(p.posting_key))])
    selection = Selection()
    for posting in postings:
        key = posting.posting_key
        verdict = latest[key].verdict if key in latest else None
        if posting.outcome is CoarseOutcome.FILTERED or key not in fits:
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


def select(
    postings: Sequence[Posting],
    role_fits: Iterable[RoleFitResult],
    verdicts: Sequence[PostingVerdict],
    events: Sequence[ApplicationEvent] = (),
    checks: Sequence[MustHaveCheck] = (),
    no_gos: Sequence[NoGo] = (),
    nearby: Nearby | None = None,
) -> Selection:
    """Which postings the shortlist lists, and what it leaves out (#249, #108, #257)."""
    return _open(
        postings,
        latest_role_fits(role_fits),
        latest_verdicts(verdicts),
        latest_statuses(events),
        excluded(postings, checks, no_gos, nearby),
    )


def build(
    postings: Sequence[Posting],
    role_fits: Iterable[RoleFitResult],
    verdicts: Sequence[PostingVerdict],
    work_models: Iterable[WorkModelAssessment] = (),
    role_name_matches: Iterable[RoleNameMatch] = (),
    events: Sequence[ApplicationEvent] = (),
    full_text_sources: frozenset[str] = frozenset(),
    checks: Sequence[MustHaveCheck] = (),
    no_gos: Sequence[NoGo] = (),
    nearby: Nearby | None = None,
) -> list[ShortlistItem]:
    """Open postings with a role fit, copies once, strictly ranked from 1."""
    fits = latest_role_fits(role_fits)
    latest = latest_verdicts(verdicts)
    statuses = latest_statuses(events)

    def preferred(posting: Posting) -> tuple[object, ...]:
        key = posting.posting_key
        given = -latest[key].given_on.toordinal() if key in latest else 0
        return (
            key not in statuses,
            key not in latest,
            given,
            posting.source_id not in full_text_sources,
            posting.found_on,
            key,
        )

    exclusions, checked = excluded(postings, checks, no_gos, nearby), latest_checks(checks)
    merged = groups(_open(postings, fits, latest, statuses, exclusions).listed, preferred)
    copies = {posting.posting_key: n for posting, n in merged}
    work = {a.posting_key: a.level for a in work_models}
    role_names = {m.posting_key: m.role_name for m in role_name_matches}
    entries = [
        (posting, fits[posting.posting_key], latest.get(posting.posting_key))
        for posting, _ in merged
    ]

    def order(entry: tuple[Posting, RoleFitResult, PostingVerdict | None]) -> tuple[object, ...]:
        posting, fit, verdict = entry
        newest = -posting.found_on.toordinal()
        waiting = posting.posting_key in statuses
        if verdict is not None and verdict.decision in APPLY_DECISIONS:
            role = ROLE_ORDER[verdict.role_level] if verdict.role_level else len(ROLE_ORDER)
            level = work.get(posting.posting_key, WorkModelLevel.UNKNOWN)
            return (waiting, 0, role, WORK_ORDER[level], newest, posting.posting_key)
        kept = verdict is not None and verdict.verdict is Verdict.KEEP
        return (waiting, 1, FIT_ORDER[fit.fit], not kept, newest, posting.posting_key)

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
            status=statuses.get(posting.posting_key),
            copies=copies[posting.posting_key] or None,
            must_have=getattr(checked.get(posting.posting_key), "result", None),
            wildcard=fit.wildcard,
        )
        for rank, (posting, fit, verdict) in enumerate(entries, 1)
    ]


def split(items: Sequence[ShortlistItem]) -> tuple[list[ShortlistItem], list[ShortlistItem]]:
    """Entries without a verdict, and kept entries, each in order and ranked from 1 (#280)."""
    undecided = [item for item in items if item.verdict is None]
    kept = [item for item in items if item.verdict is not None]
    return (
        [item.model_copy(update={"rank": rank}) for rank, item in enumerate(undecided, 1)],
        [item.model_copy(update={"rank": rank}) for rank, item in enumerate(kept, 1)],
    )
