"""Source status per source: silent sources are flagged (#9)."""

from __future__ import annotations

from datetime import date, timedelta

from klarflux.models import Posting, Source, SourceStatus, SourceType
from klarflux.source_status import SILENT, assess, run_step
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
    known = history("alerts", [1, 2, 3, 5])
    rows = assess([source("alerts")], known, new_keys=set(), today=TODAY)
    assert rows[0].warning == SILENT
    assert (rows[0].new_this_run, rows[0].active_days, rows[0].days_since_last_new) == (0, 4, 1)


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
    known = history("alerts", [1, 2, 3])
    storage = InMemoryStorage(sources=[source("alerts"), source("board")], postings=known)
    step = run_step(storage, TODAY, known_before={p.posting_key for p in known})
    assert (step.rows, step.silent) == (2, 1)
    assert [r.source_id for r in storage.source_status] == ["alerts", "board"]
    assert step.notices and "alerts" not in step.notices[0]
