"""Ranked application backlog (#123). Synthetic postings only (ADR-0011)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from klarflux.models import PostingVerdict, RoleFit, RoleFitResult, Verdict
from klarflux.sheets import SheetsStorage, columns
from klarflux.shortlist import NOTICE_FAILED, build, latest_role_fits, run_step
from klarflux.storage import InMemoryStorage, StorageError
from tests.factories import posting
from tests.fake_sheets import FakeSheetsApi

DAY = date(2026, 11, 29)


def key(number: int) -> str:
    return f"https://jobs.example.com/{number}"


def item(number: int, found_on: date = DAY) -> Any:
    return posting(posting_key=key(number), url=key(number), found_on=found_on)


def fit(number: int, value: str, priority: int | None, on: date = DAY) -> RoleFitResult:
    return RoleFitResult(
        posting_key=key(number),
        classified_on=on,
        fit=RoleFit(value),
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
        priority=priority,
    )


def verdict(number: int, value: Verdict, on: date = DAY) -> PostingVerdict:
    return PostingVerdict(posting_key=key(number), given_on=on, verdict=value, taken_over_on=DAY)


def test_order_is_fit_then_priority_then_newest() -> None:
    postings = [
        item(1),
        item(2),
        item(3, date(2026, 11, 20)),
        item(4),
        item(5),
        item(6),
    ]
    fits = [
        fit(1, "unsure", 95),
        fit(2, "fits", 60),
        fit(3, "fits", 80),
        fit(4, "fits", 80),
        fit(5, "fits", None),
        fit(6, "does_not_fit", 10),
    ]
    ranked = build(postings, fits, [])
    assert [e.posting_key for e in ranked] == [key(4), key(3), key(2), key(5), key(1)]
    assert [e.rank for e in ranked] == [1, 2, 3, 4, 5]


def test_verdicts_decide_what_is_open() -> None:
    postings = [item(1), item(2), item(3)]
    fits = [fit(1, "fits", 90), fit(2, "does_not_fit", 15), fit(3, "fits", 70)]
    verdicts = [
        verdict(1, Verdict.DISMISS),
        verdict(2, Verdict.KEEP),
        verdict(3, Verdict.DISMISS, date(2026, 11, 28)),
        verdict(3, Verdict.KEEP),
    ]
    ranked = build(postings, fits, verdicts)
    assert [(e.posting_key, e.verdict) for e in ranked] == [
        (key(3), Verdict.KEEP),
        (key(2), Verdict.KEEP),
    ]


def test_postings_without_role_fit_are_left_out() -> None:
    assert build([item(1)], [], [verdict(1, Verdict.KEEP)]) == []


def test_latest_role_fit_counts() -> None:
    older, newer = fit(1, "unsure", None, date(2026, 11, 28)), fit(1, "fits", 85)
    assert latest_role_fits([older, newer])[key(1)] == newer
    assert latest_role_fits([newer, older])[key(1)] == newer


def test_step_replaces_the_shortlist() -> None:
    store = InMemoryStorage(postings=[item(1), item(2)], role_fits=[fit(1, "fits", 70)])
    assert run_step(store).entries == 1
    store.role_fits.append(fit(2, "fits", 90))
    step = run_step(store)
    assert step.entries == 2
    assert [e.posting_key for e in store.shortlist] == [key(2), key(1)]


def test_step_never_fails_the_run() -> None:
    class Broken(InMemoryStorage):
        def replace_shortlist(self, items: Any) -> None:
            raise StorageError("unavailable")

    step = run_step(Broken(postings=[item(1)], role_fits=[fit(1, "fits", 70)]))
    assert step.entries == 0
    assert step.notices == [NOTICE_FAILED]


def test_sheet_shortlist_is_rewritten_below_the_header() -> None:
    api = FakeSheetsApi()
    store = SheetsStorage(api)
    store.ensure_structure()
    store.replace_shortlist(build([item(1), item(2)], [fit(1, "fits", 70), fit(2, "fits", 60)], []))
    store.replace_shortlist(build([item(1)], [fit(1, "fits", 70)], []))
    rows = api.data["shortlist"]
    assert rows[0] == columns(type(build([item(1)], [fit(1, "fits", 70)], [])[0]))
    assert len(rows) == 2
    assert rows[1][0] == "1"


def test_role_fits_are_kept_as_history_once_per_day() -> None:
    store = InMemoryStorage()
    store.append_role_fits([fit(1, "unsure", None, date(2026, 11, 28))])
    store.append_role_fits([fit(1, "fits", 80)])
    assert len(store.all_role_fits()) == 2
    with pytest.raises(StorageError):
        store.append_role_fits([fit(1, "fits", 85)])
    with pytest.raises(StorageError):
        store.append_role_fits([fit(2, "fits", 85), fit(2, "fits", 80)])
