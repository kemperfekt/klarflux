"""Shared batching and answer parsing for the model steps (#223)."""

from __future__ import annotations

import json

from pydantic import BaseModel

from klarflux.batching import MAX_BATCH_TEXT, batches, is_full, parse_answers
from klarflux.models import Posting
from tests.factories import posting


class Entry(BaseModel):
    id: int
    reason: str


def postings(count: int) -> list[Posting]:
    return [
        posting(posting_key=f"https://jobs.example.com/{n}", url=f"https://jobs.example.com/{n}")
        for n in range(1, count + 1)
    ]


def test_batches_are_cut_by_count_and_by_text_length() -> None:
    long_text = "x" * (MAX_BATCH_TEXT // 2)
    assert [len(b) for b, _ in batches(postings(25), None, 10)] == [10, 10, 5]
    assert [len(b) for b, _ in batches(postings(5), lambda p: long_text, 10)] == [2, 2, 1]


def test_a_single_text_over_the_limit_forms_its_own_batch() -> None:
    huge = "x" * (MAX_BATCH_TEXT + 1)
    assert [len(b) for b, _ in batches(postings(3), lambda p: huge, 10)] == [1, 1, 1]


def test_texts_are_read_only_as_batches_are_formed() -> None:
    read: list[str] = []

    def text_for(p: Posting) -> str:
        read.append(p.url)
        return "text"

    first = next(batches(postings(15), text_for, 10))
    assert len(first[0]) == 10
    assert len(read) == 10


def test_is_full_never_closes_an_empty_batch() -> None:
    assert not is_full(0, 0, MAX_BATCH_TEXT * 2, 10, MAX_BATCH_TEXT)
    assert is_full(10, 0, 0, 10, MAX_BATCH_TEXT)
    assert is_full(1, MAX_BATCH_TEXT, 1, 10, MAX_BATCH_TEXT)


def test_parsing_leaves_out_malformed_out_of_range_repeated_and_rejected_entries() -> None:
    items = [
        {"id": 1, "reason": "Fine."},
        {"id": 1, "reason": "Repeated."},
        {"id": 2},
        {"id": 3, "reason": ""},
        {"id": 9, "reason": "Out of range."},
    ]
    text = "Answer: " + json.dumps(items)
    parsed = parse_answers(text, 3, Entry.model_validate, lambda e: bool(e.reason))
    assert list(parsed) == [1]
    assert parsed[1].reason == "Fine."


def test_answers_without_a_list_give_nothing() -> None:
    assert parse_answers("no list", 1, Entry.model_validate) == {}
    assert parse_answers("[{broken", 1, Entry.model_validate) == {}
    assert parse_answers('["no object"]', 1, Entry.model_validate) == {}
