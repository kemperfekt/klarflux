"""Title triage: a posting without text is never judged by the AI (#331).

Spec *Finding postings*, behaviour 7. A title alone does not allow a final
judgement, so the role fit step judges only postings whose source delivers a
text. Alert postings (LinkedIn, BA) have no text unless the alert text lookup
found the posting on the employer's job board (#216); their role fit then comes
from that text.

A posting of a source that delivers texts goes there as well while its text could
not be read: the must-have check of the run has recorded that. It leaves the
triage as soon as a later run reads the text.

A posting without a role fit judged from text that no deterministic rule sorts
out goes to the tab ``title_triage``. The candidate dismisses it there or moves
it to the review; a dismissal comes back as a verdict with the reason
``title triage``, a move as a review card.

Role fits judged from a title alone before this change are ignored for postings
found since ``TRIAGE_SINCE``, so the title-only postings of the 14 days before
the change move to the triage once. Older postings keep their role fit.
No model call (P4); counts only in logs (P8).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from klarflux.models import (
    AlertLookup,
    LookupResult,
    MustHaveCheck,
    Posting,
    RoleFit,
    RoleFitResult,
    Source,
    SourceType,
    TriageItem,
)
from klarflux.storage import Storage

TRIAGE_SINCE = date(2026, 12, 5)
"""Postings found since this day have no role fit judged from a title alone (#331):
14 days before the change, so recent title-only postings move to the triage once."""

TEXT_SOURCE_TYPES = frozenset({SourceType.CAREER_SITEMAP, SourceType.ATS_BOARD, SourceType.PORTAL})
"""Source types whose posting texts the run reads (``klarflux.posting_texts``)."""

DISMISS_REASON = "title triage"
"""Reason of a verdict given in the title triage (spec behaviour 7); the candidate's
own note may follow after a colon (#340)."""

KEPT_REASON = "No posting text: moved to the review from the title triage."
"""Shown as role fit reason of a kept posting that has no role fit from text."""


def is_triage_dismissal(reason: str | None) -> bool:
    """Whether a verdict's reason marks a dismissal in the title triage, with or without a note."""
    return reason is not None and (
        reason == DISMISS_REASON or reason.startswith(f"{DISMISS_REASON}:")
    )


def triage_note(reason: str | None) -> str:
    """The candidate's own words in a verdict's reason, without the triage marker."""
    if reason is None:
        return ""
    return (
        reason.removeprefix(DISMISS_REASON).lstrip(": ") if is_triage_dismissal(reason) else reason
    )


def text_sources(sources: Iterable[Source]) -> frozenset[str]:
    """Source ids whose postings the run reads a text for."""
    return frozenset(s.source_id for s in sources if s.type in TEXT_SOURCE_TYPES)


def found_texts(lookups: Iterable[AlertLookup]) -> dict[str, date]:
    """The first day a text was found on a job board, per alert posting (#216)."""
    found: dict[str, date] = {}
    for lookup in lookups:
        if lookup.result is LookupResult.FOUND:
            day = found.get(lookup.posting_key)
            if day is None or lookup.looked_up_on < day:
                found[lookup.posting_key] = lookup.looked_up_on
    return found


def without_text(checks: Iterable[MustHaveCheck]) -> frozenset[str]:
    """Postings whose text no must-have check could read so far."""
    tried: set[str] = set()
    read: set[str] = set()
    for check in checks:
        (tried if check.model is None else read).add(check.posting_key)
    return frozenset(tried - read)


@dataclass(frozen=True)
class Texts:
    """Where postings get a text from: text sources and found alert texts."""

    sources: frozenset[str] = frozenset()
    found: Mapping[str, date] = field(default_factory=dict)
    unreadable: frozenset[str] = frozenset()
    """Postings checked only without text so far."""

    @classmethod
    def read(cls, storage: Storage) -> Texts:
        """A paused source counts too: its postings were judged from their text."""
        return cls(
            text_sources(storage.all_sources()),
            found_texts(storage.alert_lookups()),
            without_text(storage.must_have_checks()),
        )

    def delivers_text(self, posting: Posting) -> bool:
        """Whether the run reads a text for the posting's source."""
        return posting.source_id in self.sources

    def from_title(self, posting: Posting, fit: RoleFitResult) -> bool:
        """Whether the role fit was judged from the title alone."""
        if self.delivers_text(posting):
            return False
        found = self.found.get(posting.posting_key)
        return found is None or fit.classified_on < found


def in_window(posting: Posting) -> bool:
    return posting.found_on >= TRIAGE_SINCE


def from_text(
    postings: Sequence[Posting], role_fits: Iterable[RoleFitResult], texts: Texts
) -> list[RoleFitResult]:
    """Role fits without those judged from a title alone for postings since ``TRIAGE_SINCE``."""
    by_key = {p.posting_key: p for p in postings}

    def counts(fit: RoleFitResult) -> bool:
        posting = by_key.get(fit.posting_key)
        return posting is None or not in_window(posting) or not texts.from_title(posting, fit)

    return [fit for fit in role_fits if counts(fit)]


def candidates(postings: Iterable[Posting], texts: Texts) -> frozenset[str]:
    """Postings that go to the triage while they have no role fit from text."""
    return frozenset(
        p.posting_key
        for p in postings
        if in_window(p) and (not texts.delivers_text(p) or p.posting_key in texts.unreadable)
    )


def kept_fit(posting: Posting) -> RoleFitResult:
    """Stand-in role fit for a kept posting without one from text (P1: keep wins)."""
    return RoleFitResult(
        posting_key=posting.posting_key,
        classified_on=posting.found_on,
        fit=RoleFit.UNSURE,
        reason=KEPT_REASON,
        model="none",
        profile_version="none",
    )


def items(postings: Iterable[tuple[Posting, int]]) -> list[TriageItem]:
    """Rows of the tab ``title_triage``, newest found first."""
    rows = [
        TriageItem(
            title=posting.title,
            employer=posting.employer,
            location=posting.location,
            url=posting.url,
            found_on=posting.found_on,
            posting_key=posting.posting_key,
            copies=copies or None,
        )
        for posting, copies in postings
    ]
    return sorted(rows, key=lambda i: (-i.found_on.toordinal(), i.posting_key))
