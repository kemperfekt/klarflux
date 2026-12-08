"""Verdicts on postings from the chat (#94).

The candidate gives a verdict per posting in the chat; Claude appends it to the
verdict inbox, a Google Doc in the candidate's Klarflux folder, one verdict per
line as JSON::

    {"posting_key": "...", "verdict": "keep", "reason": "...", "given_on": "2026-11-27"}

A kept posting may carry a ``decision`` (``apply``, ``apply_with_question``,
``read_first``, ``ask_first``) and, for postings to apply to, a
``role_level`` (``very_good``, ``good``, ``ok``) set by the candidate (#128).

Each run reads the inbox and validates every line in code (P4): the posting
must be stored, the verdict and the date must be valid. A line that names the
posting's link (``url``) instead of its key is taken over under the key when
exactly one stored posting has that link (#191); links of remote job boards
carry tracking parameters that keys do not. Valid verdicts not yet
stored are appended to the tab ``verdicts``; reading the inbox again changes
nothing. Every line not taken over is listed with its reason in the tab
``verdict_rejects``, rewritten whenever the inbox was read (#249); logs only
count them (P8). Empty lines and lines starting with ``#`` are ignored. The
step never fails the run.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from pydantic import ValidationError

from klarflux.google_drive import Document
from klarflux.models import Posting, PostingVerdict, RejectedVerdictLine, RejectReason
from klarflux.storage import Storage

FIELDS = {"posting_key", "verdict", "reason", "given_on", "decision", "role_level"}

NOTICE_NO_INBOX = "Verdict inbox not configured: set the secret KLARFLUX_VERDICT_INBOX_ID."
NOTICE_INBOX_UNREADABLE = (
    "Verdict inbox could not be read: check that it is shared with the service account."
)
NOTICE_INBOX_EMPTY = "Verdict inbox is empty."
NOTICE_INVALID_LINES = (
    "Some lines of the verdict inbox were not taken over; see the tab verdict_rejects."
)


@dataclass
class Parsed:
    verdicts: list[PostingVerdict] = field(default_factory=list)
    rejected: list[RejectedVerdictLine] = field(default_factory=list)

    @property
    def invalid(self) -> int:
        return len(self.rejected)


@dataclass(frozen=True)
class Links:
    """Posting keys by link (#191): links of one posting, and links shared by several."""

    unique: Mapping[str, str] = field(default_factory=dict)
    shared: frozenset[str] = frozenset()


def keys_by_link(postings: Sequence[Posting]) -> Links:
    """Links that differ from the key, by whether they belong to one posting or several."""
    counts = Counter(p.url for p in postings if p.url)
    return Links(
        unique={
            p.url: p.posting_key
            for p in postings
            if p.url and p.url != p.posting_key and counts[p.url] == 1
        },
        shared=frozenset(url for url, n in counts.items() if n > 1),
    )


def _reason(raw: str, known_keys: set[str], today: date, links: Links) -> RejectReason | None:
    try:
        data = json.loads(raw)
    except ValueError:
        return RejectReason.NOT_JSON
    if not isinstance(data, dict) or not set(data) <= FIELDS:
        return RejectReason.UNEXPECTED_FIELDS
    try:
        verdict = PostingVerdict.model_validate(data | {"taken_over_on": today})
    except ValidationError:
        return RejectReason.INVALID_VALUE
    key = verdict.posting_key
    if key not in known_keys and key not in links.unique:
        return RejectReason.AMBIGUOUS_LINK if key in links.shared else RejectReason.UNKNOWN_POSTING
    if verdict.given_on > today:
        return RejectReason.FUTURE_DATE
    return None


def parse_inbox(text: str, known_keys: set[str], today: date, links: Links | None = None) -> Parsed:
    """Validate every line; a line is either taken over whole or rejected with its reason."""
    links = links or Links()
    parsed = Parsed()
    for number, raw in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        reason = _reason(line, known_keys, today, links)
        if reason is not None:
            parsed.rejected.append(
                RejectedVerdictLine(line=number, content=line, reason=reason, checked_on=today)
            )
            continue
        verdict = PostingVerdict.model_validate(json.loads(line) | {"taken_over_on": today})
        if verdict.posting_key not in known_keys:
            verdict = verdict.model_copy(update={"posting_key": links.unique[verdict.posting_key]})
        parsed.verdicts.append(verdict)
    return parsed


@dataclass
class VerdictStep:
    """Outcome of the verdict step of a run: technical figures and notices only."""

    taken_over: int = 0
    invalid: int = 0
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
) -> VerdictStep:
    """Take over new, valid verdicts from the inbox; never fails the run."""
    step = VerdictStep()
    document_id = env.get("KLARFLUX_VERDICT_INBOX_ID", "")
    if not document_id:
        step.notices.append(NOTICE_NO_INBOX)
        return step
    try:
        document = reader(document_id)
    except Exception:
        step.errors["verdict-inbox-unreadable"] += 1
        step.notices.append(NOTICE_INBOX_UNREADABLE)
        return step
    if not document.text.strip():
        step.notices.append(NOTICE_INBOX_EMPTY)
        _replace_rejects(storage, [], step)
        return step
    links = keys_by_link(storage.all_postings())
    parsed = parse_inbox(document.text, storage.known_posting_keys(), today, links)
    stored = {v.identity() for v in storage.verdicts()}
    new: list[PostingVerdict] = []
    for verdict in parsed.verdicts:
        if verdict.identity() not in stored:
            stored.add(verdict.identity())
            new.append(verdict)
    storage.append_verdicts(new)
    _replace_rejects(storage, parsed.rejected, step)
    step.taken_over = len(new)
    step.invalid = parsed.invalid
    if parsed.invalid:
        step.notices.append(NOTICE_INVALID_LINES)
    return step


def _replace_rejects(
    storage: Storage, rejected: Sequence[RejectedVerdictLine], step: VerdictStep
) -> None:
    try:
        storage.replace_verdict_rejects(rejected)
    except Exception:
        step.errors["verdict-rejects-unwritable"] += 1
