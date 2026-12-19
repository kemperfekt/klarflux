"""Application status per posting (ADR-0030, #108). Synthetic data only (ADR-0011)."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from klarflux.google_drive import Document
from klarflux.models import (
    ApplicationEvent,
    ApplicationStatus,
    Decision,
    Level,
    PostingVerdict,
    RejectReason,
    RoleFit,
    RoleFitResult,
    Verdict,
    latest_statuses,
)
from klarflux.sheets import SheetsStorage
from klarflux.shortlist import build
from klarflux.shortlist_step import run_step as rank
from klarflux.storage import InMemoryStorage, StorageError
from klarflux.verdicts import parse_inbox, run_step
from tests.factories import TEXT_SOURCE, posting
from tests.fake_sheets import FakeSheetsApi

TODAY = date(2026, 12, 8)
ENV = {"KLARFLUX_VERDICT_INBOX_ID": "synthetic-inbox-id"}


def key(number: int) -> str:
    return f"https://jobs.example.com/{number}"


def event_line(number: int = 1, **overrides: Any) -> str:
    values: dict[str, Any] = {
        "posting_key": key(number),
        "given_on": "2026-12-07",
        "status": "applied",
        "note": "Synthetic note",
    }
    return json.dumps({k: v for k, v in (values | overrides).items() if v is not None})


def event(number: int, status: str, on: date = TODAY) -> ApplicationEvent:
    return ApplicationEvent(
        posting_key=key(number),
        given_on=on,
        status=ApplicationStatus(status),
        taken_over_on=TODAY,
    )


def fit(number: int, value: str = "fits") -> RoleFitResult:
    return RoleFitResult(
        posting_key=key(number),
        classified_on=TODAY,
        fit=RoleFit(value),
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
    )


def item(number: int, **overrides: Any) -> Any:
    values: dict[str, Any] = {"url": key(number), "title": f"Synthetic role {number}"}
    values["source_id"] = TEXT_SOURCE.source_id
    return posting(posting_key=key(number), found_on=TODAY, **(values | overrides))


def store(*numbers: int) -> InMemoryStorage:
    return InMemoryStorage(postings=[item(n) for n in numbers])


# Taking events over from the inbox


def test_event_lines_are_parsed_next_to_verdicts() -> None:
    verdict = json.dumps({"posting_key": key(2), "verdict": "keep", "given_on": "2026-12-07"})
    parsed = parse_inbox(
        "\n".join([event_line(), verdict, event_line(2, note=None)]), {key(1), key(2)}, TODAY
    )
    assert parsed.invalid == 0
    assert [v.posting_key for v in parsed.verdicts] == [key(2)]
    assert [(e.posting_key, e.status, e.note) for e in parsed.events] == [
        (key(1), ApplicationStatus.APPLIED, "Synthetic note"),
        (key(2), ApplicationStatus.APPLIED, None),
    ]
    assert parsed.events[0].taken_over_on == TODAY


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        (event_line(status="hired"), RejectReason.INVALID_VALUE),
        (event_line(given_on="08.12.2026"), RejectReason.INVALID_VALUE),
        (event_line(given_on="2026-12-09"), RejectReason.FUTURE_DATE),
        (event_line(9), RejectReason.UNKNOWN_POSTING),
        (event_line(verdict="keep"), RejectReason.UNEXPECTED_FIELDS),
        (event_line(reason="Synthetic"), RejectReason.UNEXPECTED_FIELDS),
        (event_line(posting_key=None), RejectReason.INVALID_VALUE),
    ],
)
def test_invalid_event_lines_are_rejected_with_their_reason(bad: str, reason: RejectReason) -> None:
    parsed = parse_inbox(bad, {key(1)}, TODAY)
    assert parsed.events == []
    assert [r.reason for r in parsed.rejected] == [reason]


def test_step_takes_over_events_once_and_clears_the_rejects() -> None:
    storage = store(1, 2)
    document = Document(
        text="\n".join([event_line(), event_line(2, status="rejected")]), version="v"
    )
    step = run_step(storage, TODAY, ENV, lambda _: document)
    assert (step.events_taken_over, step.taken_over, step.invalid) == (2, 0, 0)
    assert storage.verdict_rejects == []
    again = run_step(storage, TODAY, ENV, lambda _: document)
    assert again.events_taken_over == 0
    assert len(storage.application_events()) == 2


def test_event_given_by_link_is_taken_over_under_the_key() -> None:
    storage = InMemoryStorage(
        postings=[posting(posting_key="ats:example:1", url=key(1), found_on=TODAY)]
    )
    document = Document(text=event_line(), version="v")
    run_step(storage, TODAY, ENV, lambda _: document)
    assert [e.posting_key for e in storage.application_events()] == ["ats:example:1"]


def test_storage_rejects_the_same_event_twice() -> None:
    storage = store(1)
    storage.append_application_events([event(1, "applied")])
    with pytest.raises(StorageError):
        storage.append_application_events([event(1, "applied")])


def test_sheets_storage_round_trips_events() -> None:
    storage = SheetsStorage(FakeSheetsApi())
    storage.ensure_structure()
    storage.append_application_events([event(1, "question_sent")])
    assert storage.application_events() == [event(1, "question_sent")]
    with pytest.raises(StorageError):
        storage.append_application_events([event(1, "question_sent")])


def test_latest_event_is_the_status() -> None:
    events = [
        event(1, "question_sent", date(2026, 12, 1)),
        event(1, "applied", date(2026, 12, 5)),
        event(1, "answer_received", date(2026, 12, 3)),
        event(2, "applied", TODAY),
        event(2, "withdrawn", TODAY),
    ]
    assert latest_statuses(events) == {
        key(1): ApplicationStatus.APPLIED,
        key(2): ApplicationStatus.WITHDRAWN,
    }


# Shortlist


@pytest.mark.parametrize("status", ["applied", "interview", "offer", "rejected", "withdrawn"])
def test_posting_dealt_with_leaves_the_shortlist(status: str) -> None:
    items = build([item(1), item(2)], [fit(1), fit(2)], [], events=[event(1, status)])
    assert [i.posting_key for i in items] == [key(2)]


@pytest.mark.parametrize("status", ["question_sent", "answer_received"])
def test_posting_waiting_for_an_answer_stays_after_postings_without_status(status: str) -> None:
    kept = PostingVerdict(
        posting_key=key(1),
        given_on=TODAY,
        verdict=Verdict.KEEP,
        decision=Decision.APPLY_WITH_QUESTION,
        role_level=Level.VERY_GOOD,
        taken_over_on=TODAY,
    )
    items = build([item(1), item(2)], [fit(1), fit(2, "unsure")], [kept], events=[event(1, status)])
    assert [(i.rank, i.posting_key, i.status) for i in items] == [
        (1, key(2), None),
        (2, key(1), ApplicationStatus(status)),
    ]


def test_answer_after_a_rejection_lists_the_posting_again() -> None:
    events = [event(1, "rejected", date(2026, 12, 1)), event(1, "answer_received")]
    assert [i.status for i in build([item(1)], [fit(1)], [], events=events)] == [
        ApplicationStatus.ANSWER_RECEIVED
    ]


def test_copy_of_a_posting_dealt_with_leaves_the_shortlist() -> None:
    original = item(1, title="Synthetic Engineer (m/w/d)")
    copy = item(2, title="Synthetic Engineer")
    own = item(3, title="Synthetic Engineer", employer="Other Synthetic GmbH")
    items = build([original, copy, own], [fit(1), fit(2), fit(3)], [], events=[event(1, "applied")])
    assert [i.posting_key for i in items] == [key(3)]


def test_copy_with_a_status_of_its_own_keeps_it() -> None:
    items = build(
        [item(1), item(2)],
        [fit(1), fit(2)],
        [],
        events=[event(1, "applied"), event(2, "question_sent")],
    )
    assert [(i.posting_key, i.status) for i in items] == [(key(2), ApplicationStatus.QUESTION_SENT)]


def test_step_counts_postings_dealt_with() -> None:
    storage = InMemoryStorage(
        sources=[TEXT_SOURCE],
        postings=[item(1), item(2, title="Other synthetic role"), item(3, url=key(1))],
        role_fits=[fit(1), fit(2), fit(3)],
        events=[event(1, "applied")],
    )
    step = rank(storage)
    assert (step.entries, step.dealt_with) == (1, 2)
    assert [i.posting_key for i in storage.shortlist] == [key(2)]
