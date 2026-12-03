"""Extract postings from the alert buffer (ADR-0017).

Each buffer file is one alert message. Messages are dispatched to a parser by
sender; unknown senders are counted, not guessed. Postings found more than
once in a run are merged by posting key.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date
from email.utils import parseaddr

from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError

from klarflux.models import Posting
from klarflux.sources import ba_jobsuche_alert, linkedin_alert

Parser = Callable[..., list[Posting]]

# Sender address -> (source id in the source register, parser)
PARSERS: dict[str, tuple[str, Parser]] = {
    linkedin_alert.SENDER: ("linkedin-alerts", linkedin_alert.parse),
    ba_jobsuche_alert.SENDER: ("ba-jobsuche-alerts", ba_jobsuche_alert.parse),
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
        for posting in postings:
            if posting.posting_key in seen:
                result.duplicates += 1
                continue
            seen.add(posting.posting_key)
            result.postings.append(posting)
    result.failed = {sid: kind for sid, kind in trouble.items() if sid not in delivered}
    return result
