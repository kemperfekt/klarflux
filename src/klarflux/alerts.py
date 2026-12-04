"""Extract postings from the alert buffer (ADR-0017).

Each buffer file is one alert message. Messages are dispatched to a parser by
sender; unknown senders are counted, not guessed. Postings found more than
once in a run are merged by posting key.

For senders whose messages name the alert that sent them (LinkedIn, #195),
every message also yields the alert and one alert finding per posting, before
postings are merged, so a posting several alerts delivered keeps every alert.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date
from email.utils import parseaddr

from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError

from klarflux.models import Alert, AlertFinding, Posting
from klarflux.sources import ba_jobsuche_alert, linkedin_alert

Parser = Callable[..., list[Posting]]
AlertReader = Callable[[str], tuple[str | None, str | None]]

# Sender address -> (source id in the source register, parser)
PARSERS: dict[str, tuple[str, Parser]] = {
    linkedin_alert.SENDER: ("linkedin-alerts", linkedin_alert.parse),
    ba_jobsuche_alert.SENDER: ("ba-jobsuche-alerts", ba_jobsuche_alert.parse),
}

# Sender address -> reader of the alert ID and label in a message (#195)
ALERT_READERS: dict[str, AlertReader] = {
    linkedin_alert.SENDER: linkedin_alert.alert_of,
}


class AlertMessage(BaseModel):
    """One file in the alert buffer, as written by the export script."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    message_id: str
    received_at: AwareDatetime
    sender: str | None
    subject: str | None
    body_type: str | None
    body: str | None


@dataclass
class Extraction:
    """Result of one extraction run. Counts only, plus the postings."""

    postings: list[Posting] = field(default_factory=list)
    files: int = 0
    duplicates: int = 0
    unsupported: int = 0
    errors: Counter[str] = field(default_factory=Counter)
    failed: dict[str, str] = field(default_factory=dict)
    alerts: dict[str, Alert] = field(default_factory=dict)
    findings: list[AlertFinding] = field(default_factory=list)


def sender_address(sender: str | None) -> str:
    return parseaddr(sender or "")[1].lower()


def extract(files: Iterable[bytes]) -> Extraction:
    """Parse every buffer file; earliest message wins for duplicate postings."""
    result = Extraction()
    messages: list[AlertMessage] = []
    for raw in files:
        result.files += 1
        try:
            messages.append(AlertMessage.model_validate(json.loads(raw)))
        except (ValueError, ValidationError):
            result.errors["invalid_record"] += 1

    seen: set[str] = set()
    trouble: dict[str, str] = {}
    delivered: set[str] = set()
    for message in sorted(messages, key=lambda m: m.received_at):
        entry = PARSERS.get(sender_address(message.sender))
        if entry is None:
            result.unsupported += 1
            continue
        source_id, parse = entry
        if not message.body:
            result.errors["empty_body"] += 1
            trouble[source_id] = "empty-body"
            continue
        found_on: date = message.received_at.date()
        try:
            postings = parse(message.body, source_id=source_id, found_on=found_on)
        except (linkedin_alert.AlertParseError, ba_jobsuche_alert.AlertParseError):
            result.errors["no_postings"] += 1
            trouble[source_id] = "no-postings"
            continue
        except ValidationError:
            result.errors["invalid_posting"] += 1
            trouble[source_id] = "invalid-posting"
            continue
        delivered.add(source_id)
        reader = ALERT_READERS.get(sender_address(message.sender))
        if reader is not None:
            record_alert(result, reader(message.body), source_id, found_on, postings)
        for posting in postings:
            if posting.posting_key in seen:
                result.duplicates += 1
                continue
            seen.add(posting.posting_key)
            result.postings.append(posting)
    result.failed = {sid: kind for sid, kind in trouble.items() if sid not in delivered}
    return result


def record_alert(
    result: Extraction,
    alert: tuple[str | None, str | None],
    source_id: str,
    found_on: date,
    postings: Iterable[Posting],
) -> None:
    """Add the message's alert and its findings; the earliest message wins (#195)."""
    alert_id, label = alert
    if alert_id is None:
        result.errors["alert_id_missing"] += 1
        return
    known = result.alerts.get(alert_id)
    if known is None or (known.label is None and label is not None):
        try:
            result.alerts[alert_id] = Alert(
                alert_id=alert_id,
                source_id=source_id,
                label=label,
                first_seen_on=known.first_seen_on if known else found_on,
            )
        except ValidationError:  # an ID longer than the contract allows
            result.errors["alert_id_missing"] += 1
            return
    pairs = {f.pair() for f in result.findings}
    for posting in postings:
        if (posting.posting_key, alert_id) not in pairs:
            pairs.add((posting.posting_key, alert_id))
            result.findings.append(
                AlertFinding(
                    posting_key=posting.posting_key, alert_id=alert_id, first_found_on=found_on
                )
            )
