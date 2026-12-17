"""Take over the recall probe and assign each miss its cause (ADR-0035, #285).

Every 14 days a session runs the skill ``recall-probe``: it searches the fixed
places of the tab ``recall_places`` for open postings that fit the role profile
and the no-gos (judgement), and appends one JSON line per posting to the recall
inbox, a Google Doc in the candidate's Klarflux folder::

    {"probed_on": "2026-12-16", "place_id": "example-board",
     "url": "https://jobs.example.com/1", "title": "...", "employer": "...",
     "location": "...", "why_fit": "..."}

Each run validates every line in code (P4), like the source inbox (#104), and
stores new lines in the tab ``recall_probes`` with the result that
``recall_causes`` assigns; a line whose matched posting has no role fit yet
waits in the inbox until it has one.

A line with the field ``sample_week`` is the result of the weekly sample of
``sorted_out`` instead (``sorted_out_sample``, #308).

Invalid lines are counted, never stored or logged (P8). Empty lines and lines
starting with ``#`` are ignored. A line is taken over once. The step never
fails the run; the measures per probe date follow in ``recall_measures``.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date

from pydantic import ValidationError

from klarflux.google_drive import Document
from klarflux.models import RecallProbe, RecallResult
from klarflux.recall_causes import Line, assign, build_context
from klarflux.recall_measures import evaluate
from klarflux.sorted_out_sample import SampleResult, is_sample_line, new_rows
from klarflux.sorted_out_sample import parse as parse_sample
from klarflux.storage import Storage, probe_identity

FIELDS = frozenset({"probed_on", "place_id", "url", "title", "employer", "location", "why_fit"})
INBOX_SECRET = "KLARFLUX_RECALL_INBOX_ID"

NOTICE_NO_INBOX = f"Recall inbox not configured: set the secret {INBOX_SECRET}."
NOTICE_INBOX_UNREADABLE = (
    "Recall inbox could not be read: check that it is shared with the service account."
)
NOTICE_INVALID_LINES = "Some lines of the recall inbox are invalid and were not taken over."
NOTICE_FAILED = "The recall probe could not be taken over; the next run tries again."


@dataclass
class Parsed:
    lines: list[Line] = field(default_factory=list)
    samples: list[SampleResult] = field(default_factory=list)
    invalid: int = 0


def _is_line(raw: str) -> bool:
    stripped = raw.strip()
    return bool(stripped) and not stripped.startswith("#")


def parse_inbox(text: str, today: date, place_ids: set[str]) -> Parsed:
    """Validate every line; a line is either kept whole or counted as invalid."""
    parsed = Parsed()
    for raw in text.lstrip("﻿").splitlines():
        if not _is_line(raw):
            continue
        try:
            data = json.loads(raw.strip())
            if is_sample_line(data):
                parsed.samples.append(parse_sample(data, today))
                continue
            if not isinstance(data, dict) or set(data) != FIELDS:
                raise ValueError("unexpected shape")
            probe = RecallProbe.model_validate(
                data | {"taken_over_on": today, "result": RecallResult.NOT_COLLECTED}
            )
        except (ValueError, ValidationError):
            parsed.invalid += 1
            continue
        if probe.probed_on > today or probe.place_id not in place_ids:
            parsed.invalid += 1
            continue
        parsed.lines.append(
            Line(
                probe.probed_on,
                probe.place_id,
                probe.url,
                probe.title,
                probe.employer,
                probe.location,
                probe.why_fit,
            )
        )
    return parsed


@dataclass
class RecallStep:
    """Outcome of the recall step: technical figures and notices only (P8)."""

    taken_over: int = 0
    samples_taken_over: int = 0
    invalid: int = 0
    waiting: int = 0
    evaluation_rows: int = 0
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


def to_probe(line: Line, today: date, result: RecallResult, key: str | None) -> RecallProbe:
    return RecallProbe(
        probed_on=line.probed_on,
        place_id=line.place_id,
        url=line.url,
        title=line.title,
        employer=line.employer,
        location=line.location,
        why_fit=line.why_fit,
        taken_over_on=today,
        result=result,
        posting_key=key,
    )


def take_over(storage: Storage, lines: Iterable[Line], today: date) -> RecallStep:
    """Store new lines with their result, then the measures of their probe dates."""
    step = RecallStep()
    stored = storage.recall_probes()
    seen = {probe_identity(p) for p in stored}
    context = build_context(storage)
    new: list[RecallProbe] = []
    waiting_dates: set[date] = set()
    for line in lines:
        identity = (line.probed_on, line.place_id, line.url)
        if identity in seen:
            continue
        seen.add(identity)
        assigned = assign(context, line)
        if assigned is None:
            step.waiting += 1
            waiting_dates.add(line.probed_on)
            continue
        new.append(to_probe(line, today, *assigned))
    storage.append_recall_probes(new)
    step.taken_over = len(new)
    dates = {p.probed_on for p in new}
    rows = evaluate([*stored, *new], dates, waiting_dates, storage.recall_places(), today)
    storage.append_evaluations(rows)
    step.evaluation_rows = len(rows)
    return step


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
) -> RecallStep:
    """Take over new, valid recall probe lines; never fails the run.

    An inbox without lines reads no tab, so that most runs spend nothing of the
    sheet's read quota on the probe (#285).
    """
    document_id = env.get(INBOX_SECRET, "")
    if not document_id:
        return RecallStep(notices=[NOTICE_NO_INBOX])
    try:
        document = reader(document_id)
    except Exception:
        return RecallStep(
            errors=Counter({"recall-inbox-unreadable": 1}), notices=[NOTICE_INBOX_UNREADABLE]
        )
    if not any(_is_line(raw) for raw in document.text.lstrip("\ufeff").splitlines()):
        return RecallStep()
    try:
        places = {p.place_id for p in storage.recall_places()}
        parsed = parse_inbox(document.text, today, places)
        step = take_over(storage, parsed.lines, today) if parsed.lines else RecallStep()
        if parsed.samples:
            rows = new_rows(parsed.samples, storage.evaluations(), today)
            storage.append_evaluations(rows)
            step.samples_taken_over = len({r.period_end for r in rows})
            step.evaluation_rows += len(rows)
    except Exception:
        return RecallStep(errors=Counter({"recall-probe-failed": 1}), notices=[NOTICE_FAILED])
    step.invalid = parsed.invalid
    if parsed.invalid:
        step.notices.append(NOTICE_INVALID_LINES)
    return step
