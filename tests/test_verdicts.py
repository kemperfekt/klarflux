"""Verdicts from the chat (#94). Synthetic data only (ADR-0011)."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from klarflux.google_drive import Document
from klarflux.models import PostingVerdict, RejectReason, Verdict, latest_verdicts
from klarflux.storage import InMemoryStorage, StorageError
from klarflux.verdicts import (
    NOTICE_INBOX_EMPTY,
    NOTICE_INBOX_UNREADABLE,
    NOTICE_INVALID_LINES,
    NOTICE_NO_INBOX,
    parse_inbox,
    run_step,
)
from tests.factories import posting

TODAY = date(2026, 11, 28)
KEY_A = "https://jobs.example.com/a"
KEY_B = "https://jobs.example.com/b"
ENV = {"KLARFLUX_VERDICT_INBOX_ID": "synthetic-inbox-id"}


def line(**overrides: Any) -> str:
    values: dict[str, Any] = {
        "posting_key": KEY_A,
        "verdict": "keep",
        "reason": "Synthetic reason",
        "given_on": "2026-11-27",
    }
    return json.dumps(values | overrides)


def store() -> InMemoryStorage:
    return InMemoryStorage(
        postings=[posting(posting_key=KEY_A, url=KEY_A), posting(posting_key=KEY_B, url=KEY_B)]
    )


def inbox(*lines: str) -> Document:
    return Document(text="\n".join(lines), version="v1")


def test_valid_lines_are_parsed() -> None:
    text = "﻿# Klarflux verdict inbox\n\n" + "\n".join(
        [line(), line(posting_key=KEY_B, verdict="dismiss", reason=None)]
    )
    parsed = parse_inbox(text, {KEY_A, KEY_B}, TODAY)
    assert parsed.invalid == 0
    assert [v.verdict for v in parsed.verdicts] == [Verdict.KEEP, Verdict.DISMISS]
    assert parsed.verdicts[1].reason is None
    assert parsed.verdicts[0].taken_over_on == TODAY


@pytest.mark.parametrize(
    "bad",
    [
        "not json",
        "[1, 2]",
        line(verdict="maybe"),
        line(given_on="27.11.2026"),
        line(given_on="2026-11-29"),
        line(posting_key="https://jobs.example.com/unknown"),
        line(extra="field"),
        line(taken_over_on="2026-11-27"),
        json.dumps({"verdict": "keep", "given_on": "2026-11-27"}),
    ],
)
def test_invalid_lines_are_counted_not_taken_over(bad: str) -> None:
    parsed = parse_inbox(bad, {KEY_A, KEY_B}, TODAY)
    assert parsed.verdicts == []
    assert parsed.invalid == 1


def test_step_takes_over_new_verdicts_once() -> None:
    storage = store()
    document = inbox(line(), line(posting_key=KEY_B, verdict="dismiss"))
    step = run_step(storage, TODAY, ENV, lambda _: document)
    assert step.taken_over == 2
    again = run_step(storage, TODAY, ENV, lambda _: document)
    assert again.taken_over == 0
    assert len(storage.verdicts()) == 2


def test_step_skips_duplicate_lines_in_the_inbox() -> None:
    storage = store()
    step = run_step(storage, TODAY, ENV, lambda _: inbox(line(), line()))
    assert step.taken_over == 1


def test_step_counts_invalid_lines_and_keeps_valid_ones() -> None:
    storage = store()
    step = run_step(storage, TODAY, ENV, lambda _: inbox(line(), "broken"))
    assert step.taken_over == 1
    assert step.invalid == 1
    assert step.notices == [NOTICE_INVALID_LINES]
    assert not step.errors


def test_step_reports_what_is_missing() -> None:
    storage = store()

    def unreadable(_: str) -> Document:
        raise OSError("no access")

    assert run_step(storage, TODAY, {}, lambda _: inbox(line())).notices == [NOTICE_NO_INBOX]
    step = run_step(storage, TODAY, ENV, unreadable)
    assert step.notices == [NOTICE_INBOX_UNREADABLE]
    assert step.errors["verdict-inbox-unreadable"] == 1
    assert run_step(storage, TODAY, ENV, lambda _: inbox(" ")).notices == [NOTICE_INBOX_EMPTY]
    assert storage.verdicts() == []


def verdict(given_on: date, value: Verdict, key: str = KEY_A) -> PostingVerdict:
    return PostingVerdict(posting_key=key, given_on=given_on, verdict=value, taken_over_on=TODAY)


def test_latest_verdict_counts() -> None:
    verdicts = [
        verdict(date(2026, 11, 27), Verdict.KEEP),
        verdict(date(2026, 11, 26), Verdict.DISMISS),
        verdict(date(2026, 11, 27), Verdict.DISMISS, KEY_B),
        verdict(date(2026, 11, 27), Verdict.KEEP, KEY_B),
    ]
    latest = latest_verdicts(verdicts)
    assert latest[KEY_A].verdict is Verdict.KEEP
    assert latest[KEY_B].verdict is Verdict.KEEP


def test_storage_rejects_the_same_verdict_twice() -> None:
    storage = store()
    storage.append_verdicts([verdict(date(2026, 11, 27), Verdict.KEEP)])
    with pytest.raises(StorageError):
        storage.append_verdicts([verdict(date(2026, 11, 27), Verdict.KEEP)])
    storage.append_verdicts([verdict(date(2026, 11, 28), Verdict.DISMISS)])
    assert len(storage.verdicts()) == 2


BOARD_KEY = "https://board.example.com/companies/synthetic/jobs/solutions-engineer"
BOARD_URL = BOARD_KEY + "?utm_source=api"


def test_line_with_the_posting_link_is_taken_over_under_its_key() -> None:
    storage = InMemoryStorage(postings=[posting(posting_key=BOARD_KEY, url=BOARD_URL)])
    step = run_step(storage, TODAY, ENV, lambda _: inbox(line(posting_key=BOARD_URL)))
    assert (step.taken_over, step.invalid) == (1, 0)
    assert [v.posting_key for v in storage.verdicts()] == [BOARD_KEY]


def test_line_matching_neither_key_nor_link_stays_invalid() -> None:
    storage = InMemoryStorage(postings=[posting(posting_key=BOARD_KEY, url=BOARD_URL)])
    unknown = BOARD_KEY + "?utm_source=other"
    step = run_step(storage, TODAY, ENV, lambda _: inbox(line(posting_key=unknown)))
    assert (step.taken_over, step.invalid) == (0, 1)


def test_link_shared_by_several_postings_is_not_resolved() -> None:
    storage = InMemoryStorage(
        postings=[
            posting(posting_key=BOARD_KEY, url=BOARD_URL),
            posting(posting_key=BOARD_KEY + "-2", url=BOARD_URL),
        ]
    )
    step = run_step(storage, TODAY, ENV, lambda _: inbox(line(posting_key=BOARD_URL)))
    assert (step.taken_over, step.invalid) == (0, 1)


# Lines not taken over are listed with their reason (#249)


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        ("not json", RejectReason.NOT_JSON),
        ("[1, 2]", RejectReason.UNEXPECTED_FIELDS),
        (line(extra="field"), RejectReason.UNEXPECTED_FIELDS),
        (line(verdict="maybe"), RejectReason.INVALID_VALUE),
        (line(given_on="27.11.2026"), RejectReason.INVALID_VALUE),
        (line(posting_key="https://jobs.example.com/unknown"), RejectReason.UNKNOWN_POSTING),
        (line(given_on="2026-11-29"), RejectReason.FUTURE_DATE),
    ],
)
def test_rejected_line_names_its_reason(bad: str, reason: RejectReason) -> None:
    parsed = parse_inbox(bad, {KEY_A, KEY_B}, TODAY)
    assert [(r.line, r.reason, r.checked_on) for r in parsed.rejected] == [(1, reason, TODAY)]
    assert parsed.rejected[0].content == bad


def test_step_lists_rejected_lines_with_line_number_and_reason() -> None:
    storage = store()
    text = inbox("# header", line(), "broken", line(posting_key="https://jobs.example.com/x"))
    step = run_step(storage, TODAY, ENV, lambda _: text)
    assert (step.taken_over, step.invalid) == (1, 2)
    assert [(r.line, r.reason) for r in storage.verdict_rejects] == [
        (3, RejectReason.NOT_JSON),
        (4, RejectReason.UNKNOWN_POSTING),
    ]
    assert NOTICE_INVALID_LINES in step.notices


def test_corrected_inbox_clears_the_rejected_lines() -> None:
    storage = store()
    run_step(storage, TODAY, ENV, lambda _: inbox("broken"))
    assert len(storage.verdict_rejects) == 1
    run_step(storage, TODAY, ENV, lambda _: inbox(line()))
    assert storage.verdict_rejects == []
    run_step(storage, TODAY, ENV, lambda _: inbox("broken"))
    run_step(storage, TODAY, ENV, lambda _: inbox(""))
    assert storage.verdict_rejects == []


def test_link_shared_by_several_postings_is_listed_as_ambiguous() -> None:
    storage = InMemoryStorage(
        postings=[
            posting(posting_key=BOARD_KEY, url=BOARD_URL),
            posting(posting_key=BOARD_KEY + "-2", url=BOARD_URL),
        ]
    )
    run_step(storage, TODAY, ENV, lambda _: inbox(line(posting_key=BOARD_URL)))
    assert [r.reason for r in storage.verdict_rejects] == [RejectReason.AMBIGUOUS_LINK]


def test_unwritable_rejects_tab_does_not_fail_the_step() -> None:
    class Broken(InMemoryStorage):
        def replace_verdict_rejects(self, lines: Any) -> None:
            raise StorageError("unavailable")

    storage = Broken(postings=store().postings)
    step = run_step(storage, TODAY, ENV, lambda _: inbox(line(), "broken"))
    assert step.taken_over == 1
    assert step.errors["verdict-rejects-unwritable"] == 1


def test_a_verdict_changed_back_on_the_same_day_counts() -> None:
    storage = store()
    document = inbox(line(), line(verdict="dismiss"), line())
    assert run_step(storage, TODAY, ENV, lambda _: document).taken_over == 3
    assert latest_verdicts(storage.verdicts())[KEY_A].verdict is Verdict.KEEP
    assert run_step(storage, TODAY, ENV, lambda _: document).taken_over == 0


def test_a_verdict_changed_back_between_two_runs_counts() -> None:
    storage = store()
    lines = [line(), line(verdict="dismiss")]
    run_step(storage, TODAY, ENV, lambda _: inbox(*lines))
    lines.append(line())
    assert run_step(storage, TODAY, ENV, lambda _: inbox(*lines)).taken_over == 1
    assert latest_verdicts(storage.verdicts())[KEY_A].verdict is Verdict.KEEP
    assert run_step(storage, TODAY, ENV, lambda _: inbox(*lines)).taken_over == 0
