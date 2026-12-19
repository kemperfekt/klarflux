"""The cause of a recall probe line: matching and stage, in code (ADR-0035, #285, P4).

A line is matched to stored postings by its normalised link, otherwise by the
normalised employer and title of ``alert_lookups`` (#216). A matched posting
counts as ``shown`` when it has a verdict or application status, or when the
shortlist lists it or leaves it out only as a copy of a posting the candidate
already judged. Otherwise the stage that kept it away names the cause: the
title rule, role fit, the must-have check or the location filter. Of several
matched postings, the one that got furthest counts. A matched posting without
a role fit yet gives no result, so the line waits. An unmatched line is
``source_not_delivered`` when its employer is an active ``ats_board`` or
``career_sitemap`` source, else ``not_collected``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlsplit, urlunsplit

from klarflux.alert_lookup import employer_and_title, employer_words, normalised_title, slugs
from klarflux.career_sitemap import canonical
from klarflux.drive_times import stored_nearby
from klarflux.exclusions import Exclusion
from klarflux.models import (
    CoarseOutcome,
    Posting,
    RecallResult,
    RoleFit,
    Source,
    SourceType,
    latest_statuses,
    latest_verdicts,
)
from klarflux.shortlist import latest_role_fits, select
from klarflux.storage import Storage
from klarflux.title_triage import Texts, from_text

RANK = {
    RecallResult.SORTED_OUT_TITLE_RULE: 1,
    RecallResult.SORTED_OUT_ROLE_FIT: 2,
    RecallResult.SORTED_OUT_MUST_HAVE: 3,
    RecallResult.SORTED_OUT_LOCATION: 3,
    RecallResult.SORTED_OUT_LEVEL: 3,
    RecallResult.SORTED_OUT_WAITING_FOR_TEXT: 3,
    RecallResult.SHOWN: 4,
}
"""How far a matched posting got: the stage order of a run, shown last."""
EXCLUSION_RESULT = {
    Exclusion.MUST_HAVE: RecallResult.SORTED_OUT_MUST_HAVE,
    Exclusion.LOCATION: RecallResult.SORTED_OUT_LOCATION,
    Exclusion.LEVEL: RecallResult.SORTED_OUT_LEVEL,
    Exclusion.ROLE_FIT: RecallResult.SORTED_OUT_ROLE_FIT,
    Exclusion.WAITING_FOR_TEXT: RecallResult.SORTED_OUT_WAITING_FOR_TEXT,
}
BOARD_TYPES = (SourceType.ATS_BOARD, SourceType.CAREER_SITEMAP)


@dataclass(frozen=True)
class Line:
    """A valid inbox line before its result is assigned."""

    probed_on: date
    place_id: str
    url: str
    title: str
    employer: str
    location: str | None
    why_fit: str


def normalised_link(url: str) -> str:
    """A link for comparison: without tracking, fragment, ``www.`` and trailing slash."""
    parts = urlsplit(canonical(url))
    host = parts.netloc.removeprefix("www.")
    return urlunsplit(("https", host, parts.path.rstrip("/"), parts.query, ""))


def title_key(employer: str, title: str) -> tuple[str, str]:
    return " ".join(employer_words(employer)), normalised_title(title)


@dataclass(frozen=True)
class Context:
    """What the run knows about stored postings, to assign a result to a line."""

    by_link: Mapping[str, list[Posting]]
    by_title: Mapping[tuple[str, str], list[Posting]]
    results: Mapping[str, RecallResult | None]
    """Per stored posting: how far it got; ``None`` while it has no role fit."""
    board_employers: frozenset[str]
    board_slugs: frozenset[str]


def posting_results(
    storage: Storage, postings: Sequence[Posting]
) -> dict[str, RecallResult | None]:
    """How far each stored posting got, with the shortlist's own selection (#257)."""
    role_fits = storage.all_role_fits()
    verdicts = storage.verdicts()
    events = storage.application_events()
    checks = storage.must_have_checks()
    no_gos = storage.active_no_gos()
    texts = Texts.read(storage)
    nearby = stored_nearby(storage, no_gos)
    selection = select(postings, role_fits, verdicts, events, checks, no_gos, nearby, texts)
    fits = latest_role_fits(from_text(postings, role_fits, texts))
    triage = {p.posting_key for p in selection.triage}
    judged = set(latest_verdicts(verdicts)) | set(latest_statuses(events))
    excluded = {p.posting_key: EXCLUSION_RESULT[e.kind] for p, e in selection.sorted_out}
    results: dict[str, RecallResult | None] = {}
    for posting in postings:
        key = posting.posting_key
        if key in judged:
            results[key] = RecallResult.SHOWN
        elif posting.outcome is CoarseOutcome.FILTERED:
            results[key] = RecallResult.SORTED_OUT_TITLE_RULE
        elif key in excluded:
            results[key] = excluded[key]
        elif key in triage:
            results[key] = RecallResult.SHOWN
        elif key not in fits:
            results[key] = None
        elif fits[key].fit is RoleFit.DOES_NOT_FIT:
            results[key] = RecallResult.SORTED_OUT_ROLE_FIT
        else:
            results[key] = RecallResult.SHOWN
    return results


def build_context(storage: Storage) -> Context:
    by_link: dict[str, list[Posting]] = {}
    by_title: dict[tuple[str, str], list[Posting]] = {}
    postings = storage.all_postings()
    for posting in postings:
        by_link.setdefault(normalised_link(posting.url), []).append(posting)
        key = title_key(*employer_and_title(posting))
        if all(key):
            by_title.setdefault(key, []).append(posting)
    sources = [s for s in storage.active_sources() if s.type in BOARD_TYPES]
    return Context(
        by_link,
        by_title,
        posting_results(storage, postings),
        frozenset(_employer(s) for s in sources if _employer(s)),
        frozenset(_slug(s) for s in sources if s.type is SourceType.ATS_BOARD),
    )


def _employer(source: Source) -> str:
    return " ".join(employer_words(source.name or ""))


def _slug(source: Source) -> str:
    return source.address.partition(":")[2].strip().lower()


def matched(context: Context, line: Line) -> list[Posting]:
    """Stored postings with the line's link, otherwise with its employer and title."""
    same_link = context.by_link.get(normalised_link(line.url), [])
    if same_link:
        return same_link
    key = title_key(line.employer, line.title)
    return context.by_title.get(key, []) if all(key) else []


def assign(context: Context, line: Line) -> tuple[RecallResult, str | None] | None:
    """The line's result and matched posting; ``None`` while it has to wait."""
    postings = matched(context, line)
    if not postings:
        employer = " ".join(employer_words(line.employer))
        is_source = employer in context.board_employers or bool(
            context.board_slugs.intersection(slugs(line.employer))
        )
        if is_source and employer:
            return RecallResult.SOURCE_NOT_DELIVERED, None
        return RecallResult.NOT_COLLECTED, None
    known = [(context.results.get(p.posting_key), p.posting_key) for p in postings]
    best = max(
        ((r, k) for r, k in known if r is not None), key=lambda rk: RANK[rk[0]], default=None
    )
    waiting = any(r is None for r, _ in known)
    if best is None or (waiting and best[0] is not RecallResult.SHOWN):
        return None
    return best
