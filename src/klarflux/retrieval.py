"""Retrieval: extract postings from the alert buffer, keep new ones, store them.

Hands over every passed posting that is not yet in the review queue, so an
interrupted run heals itself in the next one. New postings pass coarse
qualification with the active keyword rules (#13); only passed postings are
handed over to the review queue. Postings from career sitemaps and job boards
go through the same qualification as alert postings. For alert messages that
name their alert, the alert and which postings it delivered are recorded with
the postings (#195).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from klarflux.alerts import Extraction, extract
from klarflux.logging import log_event
from klarflux.models import CoarseOutcome, Posting, ReviewItem
from klarflux.rules import qualify
from klarflux.storage import Storage


@dataclass
class Retrieval:
    extraction: Extraction
    known: int = 0
    new: int = 0
    handed_over: int = 0
    filtered: int = 0
    filtered_by_rule: Counter[str] = field(default_factory=Counter)
    alerts_new: int = 0
    alert_findings: int = 0

    @property
    def passed(self) -> int:
        return self.new - self.filtered


def retrieve(
    files: Iterable[bytes],
    storage: Storage,
    today: date | None = None,
    extra: Sequence[Posting] = (),
) -> Retrieval:
    """Store new postings from the alert buffer and from ``extra`` (career sitemaps)."""
    extraction = extract(files)
    seen = {p.posting_key for p in extraction.postings}
    for posting in extra:
        if posting.posting_key in seen:
            extraction.duplicates += 1
            continue
        seen.add(posting.posting_key)
        extraction.postings.append(posting)
    known_keys = storage.known_posting_keys()
    rules = storage.active_rules()
    new = [
        qualify(posting, rules)
        for posting in extraction.postings
        if posting.posting_key not in known_keys
    ]
    filtered = [p for p in new if p.outcome is CoarseOutcome.FILTERED]
    storage.append_postings(new)
    handed_over_on = today or datetime.now(UTC).date()
    items = [ReviewItem.from_posting(p, handed_over_on) for p in storage.awaiting_hand_over()]
    storage.hand_over(items)
    known_alerts = storage.alert_ids()
    new_alerts = [a for a in extraction.alerts.values() if a.alert_id not in known_alerts]
    storage.append_alerts(new_alerts)
    recorded = storage.alert_finding_pairs()
    findings = [f for f in extraction.findings if f.pair() not in recorded]
    storage.append_alert_findings(findings)
    return Retrieval(
        extraction=extraction,
        known=len(extraction.postings) - len(new),
        new=len(new),
        handed_over=len(items),
        filtered=len(filtered),
        filtered_by_rule=Counter(rule_id for p in filtered for rule_id in p.rule_ids),
        alerts_new=len(new_alerts),
        alert_findings=len(findings),
    )


def report(result: Retrieval, invalid_rows: int = 0, foreign_tabs: int = 0) -> None:
    e = result.extraction
    log_event(
        "postings.retrieve",
        files=e.files,
        postings=len(e.postings),
        duplicates=e.duplicates,
        known=result.known,
        new=result.new,
        filtered=result.filtered,
        handed_over=result.handed_over,
        alerts_new=result.alerts_new,
        alert_findings=result.alert_findings,
        unsupported=e.unsupported,
        errors=sum(e.errors.values()),
        invalid_rows=invalid_rows,
        foreign_tabs=foreign_tabs,
        **{f"error_{kind}": count for kind, count in sorted(e.errors.items())},
    )
