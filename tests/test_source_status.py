"""Source status per source: silent sources are flagged (#9)."""

from __future__ import annotations

from datetime import date, timedelta

from klarflux.models import Posting, Source, SourceStatus, SourceType
from klarflux.source_status import FAILED, SILENT, assess, run_step
from klarflux.storage import InMemoryStorage

TODAY = date(2026, 12, 3)


def source(source_id: str, added_on: date = date(2026, 11, 1)) -> Source:
    return Source(
        source_id=source_id,
        type=SourceType.EMAIL_ALERT,
        address="label:job-alerts",
        status=SourceStatus.ACTIVE,
        added_on=added_on,
        changed_on=added_on,
    )


def posting(source_id: str, found_on: date, n: int) -> Posting:
    key = f"https://jobs.example.com/{source_id}/{found_on.isoformat()}/{n}"
    return Posting(
        posting_key=key,
        source_id=source_id,
        title="Solutions Engineer",
        employer="Beispiel GmbH",
        url=key,
        found_on=found_on,
    )


def history(source_id: str, days_ago: list[int]) -> list[Posting]:
    return [posting(source_id, TODAY - timedelta(days=d), i) for i, d in enumerate(days_ago)]


def test_active_source_without_new_postings_is_silent() -> None:
    known = history("alerts", [2, 3, 4, 5])
    rows = assess([source("alerts")], known, new_keys=set(), today=TODAY)
    assert rows[0].warning == SILENT
    assert (rows[0].new_this_run, rows[0].active_days, rows[0].days_since_last_new) == (0, 4, 2)


def test_source_that_delivered_today_or_yesterday_is_not_silent() -> None:
    for latest in (0, 1):
        known = history("alerts", [latest, 2, 3, 4])
        rows = assess([source("alerts")], known, new_keys=set(), today=TODAY)
        assert rows[0].warning is None


def test_active_source_with_new_postings_is_not_silent() -> None:
    known = history("alerts", [1, 2, 3])
    new = posting("alerts", TODAY, 9)
    rows = assess([source("alerts")], [*known, new], new_keys={new.posting_key}, today=TODAY)
    assert rows[0].warning is None
    assert (rows[0].new_this_run, rows[0].last_new_on) == (1, TODAY)


def test_source_active_on_fewer_than_three_days_is_not_silent() -> None:
    known = history("board", [1, 6])
    rows = assess([source("board")], known, new_keys=set(), today=TODAY)
    assert rows[0].warning is None
    assert rows[0].active_days == 2


def test_new_source_without_history_is_not_silent() -> None:
    rows = assess([source("fresh", added_on=TODAY)], [], new_keys=set(), today=TODAY)
    assert rows[0].warning is None
    assert (rows[0].last_new_on, rows[0].days_since_last_new) == (None, None)


def test_postings_older_than_seven_days_do_not_count_as_active() -> None:
    known = history("alerts", [8, 9, 10, 11])
    rows = assess([source("alerts")], known, new_keys=set(), today=TODAY)
    assert rows[0].warning is None
    assert rows[0].days_since_last_new == 8


def test_run_step_replaces_the_tab_and_counts_silent_sources() -> None:
    known = history("alerts", [2, 3, 4])
    storage = InMemoryStorage(sources=[source("alerts"), source("board")], postings=known)
    step = run_step(storage, TODAY, known_before={p.posting_key for p in known})
    assert (step.rows, step.silent) == (2, 1)
    assert [r.source_id for r in storage.source_status()] == ["alerts", "board"]
    assert step.notices and "alerts" not in step.notices[0]


def board(source_id: str) -> Source:
    return Source(
        source_id=source_id,
        type=SourceType.ATS_BOARD,
        address="https://boards.example.com/synthetic",
        status=SourceStatus.ACTIVE,
        added_on=date(2026, 11, 1),
        changed_on=date(2026, 11, 1),
        name="Beispiel GmbH",
    )


def test_failed_source_shows_the_error_and_no_success() -> None:
    known = history("board", [1, 2, 3])
    rows = assess(
        [board("board")],
        known,
        new_keys=set(),
        today=TODAY,
        attempted={"board"},
        failed={"board": "ats-board-unreadable"},
    )
    assert (rows[0].warning, rows[0].error_type) == (FAILED, "ats-board-unreadable")
    assert (rows[0].last_attempt_on, rows[0].last_success_on) == (TODAY, None)


def test_last_success_is_kept_from_the_previous_status() -> None:
    previous = assess(
        [board("board")], [], new_keys=set(), today=TODAY - timedelta(days=1), attempted={"board"}
    )
    rows = assess(
        [board("board")],
        [],
        new_keys=set(),
        today=TODAY,
        attempted={"board"},
        failed={"board": "ats-board-unreadable"},
        previous={r.source_id: r for r in previous},
    )
    assert rows[0].last_success_on == TODAY - timedelta(days=1)


def test_source_not_attempted_keeps_its_dates_and_is_not_silent() -> None:
    known = history("board", [1, 2, 3])
    previous = assess(
        [board("board")],
        known,
        new_keys=set(),
        today=TODAY - timedelta(days=1),
        attempted={"board"},
    )
    rows = assess(
        [board("board")],
        known,
        new_keys=set(),
        today=TODAY,
        attempted=set(),
        previous={r.source_id: r for r in previous},
    )
    assert rows[0].warning is None
    assert rows[0].last_attempt_on == TODAY - timedelta(days=1)


def test_email_alerts_count_as_attempted_in_every_run() -> None:
    rows = assess([source("alerts")], [], new_keys=set(), today=TODAY)
    assert (rows[0].last_attempt_on, rows[0].last_success_on) == (TODAY, TODAY)


def test_run_step_counts_failed_sources_without_names() -> None:
    storage = InMemoryStorage(sources=[board("board")])
    step = run_step(
        storage, TODAY, known_before=set(), attempted={"board"}, failed={"board": "x-unreadable"}
    )
    assert (step.silent, step.failed) == (0, 1)
    assert step.notices and "board" not in " ".join(step.notices)
