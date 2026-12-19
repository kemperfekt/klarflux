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

Which postings are open, and which go to the title triage instead, is decided
in ``klarflux.selection`` (#331).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from klarflux.copies import groups
from klarflux.exclusions import excluded, latest_checks
from klarflux.models import (
    APPLY_DECISIONS,
    ApplicationEvent,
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
from klarflux.selection import Selection as Selection
from klarflux.selection import counting_fits, open_postings
from klarflux.selection import is_open as is_open
from klarflux.selection import latest_role_fits as latest_role_fits
from klarflux.title_triage import Texts, kept_fit

FIT_ORDER = {RoleFit.FITS: 0, RoleFit.UNSURE: 1, RoleFit.DOES_NOT_FIT: 2}
ROLE_ORDER = {Level.VERY_GOOD: 0, Level.GOOD: 1, Level.OK: 2}
WORK_ORDER = {
    WorkModelLevel.VERY_GOOD: 0,
    WorkModelLevel.GOOD: 1,
    WorkModelLevel.UNKNOWN: 2,
    WorkModelLevel.OK: 3,
}


def select(
    postings: Sequence[Posting],
    role_fits: Iterable[RoleFitResult],
    verdicts: Sequence[PostingVerdict],
    events: Sequence[ApplicationEvent] = (),
    checks: Sequence[MustHaveCheck] = (),
    no_gos: Sequence[NoGo] = (),
    nearby: Nearby | None = None,
    texts: Texts | None = None,
) -> Selection:
    """Which postings the shortlist lists, and what it leaves out (#249, #108, #257).

    With ``texts``, postings without a role fit from text go to the title triage (#331).
    """
    fits, triage = counting_fits(postings, role_fits, texts)
    return open_postings(
        postings,
        fits,
        latest_verdicts(verdicts),
        latest_statuses(events),
        excluded(postings, checks, no_gos, nearby),
        triage,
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
    texts: Texts | None = None,
) -> list[ShortlistItem]:
    """Open postings with a role fit, copies once, strictly ranked from 1."""
    fits, triage = counting_fits(postings, role_fits, texts)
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
    merged = groups(
        open_postings(postings, fits, latest, statuses, exclusions, triage).listed, preferred
    )
    for posting, _ in merged:
        fits.setdefault(posting.posting_key, kept_fit(posting))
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
