"""Approved sources from the chat (#104).

The candidate approves a source in the chat; Claude appends it to the source
inbox, a Google Doc in the candidate's Klarflux folder, one source per line as
JSON::

    {"source_id": "...", "type": "career_sitemap", "address": "https://...",
     "name": "...", "origin": "candidate", "full_text": true, "added_on": "2026-11-28",
     "path_pattern": "/jobs/*"}

``path_pattern`` is optional (#113).

Each run validates every line in code (P4) and appends sources whose
identifier is not yet in the register to the tab ``sources``, as active
sources; reading the inbox again changes nothing. Invalid lines are counted,
never stored or logged (P8). Empty lines and lines starting with ``#`` are
ignored. The step never fails the run.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date

from pydantic import ValidationError

from klarflux.google_drive import Document
from klarflux.models import Source, SourceStatus
from klarflux.storage import Storage

FIELDS = {
    "source_id",
    "type",
    "address",
    "name",
    "origin",
    "full_text",
    "interval_days",
    "added_on",
    "path_pattern",
}

NOTICE_NO_INBOX = "Source inbox not configured: set the secret KLARFLUX_SOURCE_INBOX_ID."
NOTICE_INBOX_UNREADABLE = (
    "Source inbox could not be read: check that it is shared with the service account."
)
NOTICE_INVALID_LINES = "Some lines of the source inbox are invalid and were not taken over."


@dataclass
class Parsed:
    sources: list[Source] = field(default_factory=list)
    invalid: int = 0


def parse_inbox(text: str, today: date) -> Parsed:
    """Validate every line; a line is either taken over whole or counted as invalid."""
    parsed = Parsed()
    for raw in text.lstrip("﻿").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            data = json.loads(line)
            if not isinstance(data, dict) or not set(data) <= FIELDS or "added_on" not in data:
                raise ValueError("unexpected shape")
            source = Source.model_validate(
                data
                | {
                    "status": SourceStatus.ACTIVE,
                    "changed_on": data["added_on"],
                }
            )
        except (ValueError, ValidationError):
            parsed.invalid += 1
            continue
        if source.added_on > today:
            parsed.invalid += 1
            continue
        parsed.sources.append(source)
    return parsed


@dataclass
class SourceStep:
    """Outcome of the source inbox step: technical figures and notices only."""

    taken_over: int = 0
    invalid: int = 0
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
) -> SourceStep:
    """Take over new, valid sources from the inbox; never fails the run."""
    step = SourceStep()
    document_id = env.get("KLARFLUX_SOURCE_INBOX_ID", "")
    if not document_id:
        step.notices.append(NOTICE_NO_INBOX)
        return step
    try:
        document = reader(document_id)
    except Exception:
        step.errors["source-inbox-unreadable"] += 1
        step.notices.append(NOTICE_INBOX_UNREADABLE)
        return step
    parsed = parse_inbox(document.text, today)
    known = storage.source_ids()
    new: list[Source] = []
    for source in parsed.sources:
        if source.source_id not in known:
            known.add(source.source_id)
            new.append(source)
    storage.append_sources(new)
    step.taken_over = len(new)
    step.invalid = parsed.invalid
    if parsed.invalid:
        step.notices.append(NOTICE_INVALID_LINES)
    return step
