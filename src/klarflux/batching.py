"""Batches and answer parsing shared by the model steps (#223).

Work model, role fit, role names and must-have send postings to the model in
batches and get back a JSON array with one entry per posting. This module holds
the parts that are the same for every step: reading posting texts, cutting
batches by count and text length (#176), and parsing the answer array. What
counts as a valid entry stays with each step.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator, Sequence
from typing import Protocol

from pydantic import ValidationError

from klarflux.models import Posting, Source
from klarflux.storage import Storage

MAX_BATCH_TEXT = 16_000
"""Characters of posting text per batch; long texts make batches smaller (#176)."""

TextFor = Callable[[Posting], str | None]
"""Gives the posting text of a posting, or ``None`` where there is none."""


class Numbered(Protocol):
    """An answer entry that refers to a posting by its number in the batch."""

    @property
    def id(self) -> int: ...


def text_reader_for(
    storage: Storage, reader: Callable[[Source, str], str | None]
) -> TextFor | None:
    """Reads texts for postings of active sources; the reader decides per source type."""
    try:
        sources = {s.source_id: s for s in storage.active_sources()}
    except Exception:
        return None

    def text_for(posting: Posting) -> str | None:
        source = sources.get(posting.source_id)
        return reader(source, posting.url) if source else None

    return text_for


def is_full(count: int, size: int, length: int, max_count: int, max_text: int) -> bool:
    """Whether a batch of ``count`` postings and ``size`` characters of text must be
    closed before a posting with ``length`` characters of text is added."""
    return count > 0 and (count >= max_count or size + length > max_text)


def batches(
    postings: Sequence[Posting],
    text_for: TextFor | None,
    max_count: int,
    max_text: int = MAX_BATCH_TEXT,
) -> Iterator[tuple[list[Posting], list[str | None]]]:
    """Postings with their texts in batches of at most ``max_count`` postings and
    ``max_text`` characters of text; texts are read only as batches are formed."""
    batch: list[Posting] = []
    texts: list[str | None] = []
    size = 0
    for posting in postings:
        if len(batch) >= max_count:
            # Close a full batch before reading the next text, so a cost cap hit
            # after this batch fetches no further page.
            yield batch, texts
            batch, texts, size = [], [], 0
        text = text_for(posting) if text_for else None
        length = len(text or "")
        if is_full(len(batch), size, length, max_count, max_text):
            yield batch, texts
            batch, texts, size = [], [], 0
        batch.append(posting)
        texts.append(text)
        size += length
    if batch:
        yield batch, texts


def parse_answers[Entry: Numbered](
    text: str,
    count: int,
    validate: Callable[[object], Entry],
    valid: Callable[[Entry], bool] = lambda _: True,
) -> dict[int, Entry]:
    """Valid entries of the answer array by posting number; anything malformed,
    out of range, repeated or rejected by ``valid`` is left out."""
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        return {}
    try:
        items = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    entries: dict[int, Entry] = {}
    if not isinstance(items, list):
        return entries
    for item in items:
        try:
            entry = validate(item)
        except ValidationError:
            continue
        if 1 <= entry.id <= count and entry.id not in entries and valid(entry):
            entries[entry.id] = entry
    return entries
