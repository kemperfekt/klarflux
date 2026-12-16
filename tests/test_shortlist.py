"""Ranked application backlog (#123). Synthetic postings only (ADR-0011)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from klarflux.models import (
    INVALID_REASON,
    CoarseOutcome,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Verdict,
)
from klarflux.sheets import SheetsStorage, columns
from klarflux.shortlist import build, latest_role_fits
from klarflux.shortlist_step import NOTICE_FAILED, NOTICE_IN_PROGRESS_FAILED, run_step
from klarflux.storage import InMemoryStorage, StorageError
from tests.factories import posting
from tests.fake_sheets import FakeSheetsApi

DAY = date(2026, 11, 29)


def key(number: int) -> str:
    return f"https://jobs.example.com/{number}"


def item(number: int, found_on: date = DAY) -> Any:
    return posting(
        posting_key=key(number), url=key(number), found_on=found_on, title=f"Role {number}"
    )


def fit(
    number: int, value: str, priority: int | None, on: date = DAY, reason: str = "Synthetic reason."
) -> RoleFitResult:
    return RoleFitResult(
        posting_key=key(number),
        classified_on=on,
        fit=RoleFit(value),
        reason=reason,
        model="fake-model",
        profile_version="v1",
        priority=priority,
    )


def verdict(number: int, value: Verdict, on: date = DAY) -> PostingVerdict:
    return PostingVerdict(posting_key=key(number), given_on=on, verdict=value, taken_over_on=DAY)


def test_posting_filtered_by_a_rule_is_never_listed() -> None:
    filtered = item(1).model_copy(
        update={
            "outcome": CoarseOutcome.FILTERED,
            "rule_ids": ("no-entry-level",),
            "reason": "Synthetic rule statement.",
        }
    )
    items = build([filtered, item(2)], [fit(1, "unsure", None), fit(2, "unsure", None)], [])
    assert [i.posting_key for i in items] == [key(2)]


def test_order_is_fit_then_kept_then_newest() -> None:
    postings = [
        item(1),
        item(2, date(2026, 11, 20)),
        item(3, date(2026, 11, 25)),
        item(4, date(2026, 11, 10)),
        item(5),
    ]
    fits = [
        fit(1, "unsure", None),
        fit(2, "fits", None),
        fit(3, "fits", None),
        fit(4, "fits", 10),
        fit(5, "does_not_fit", None),
    ]
    ranked = build(postings, fits, [verdict(4, Verdict.KEEP)])
    assert [e.posting_key for e in ranked] == [key(4), key(3), key(2), key(1)]
    assert [e.rank for e in ranked] == [1, 2, 3, 4]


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


def test_invalid_answer_never_replaces_a_valid_one() -> None:
    valid = fit(1, "fits", None, date(2026, 11, 28))
    invalid = fit(1, "unsure", None, reason=INVALID_REASON)
    assert not invalid.valid
    assert latest_role_fits([valid, invalid])[key(1)] == valid
    assert latest_role_fits([invalid])[key(1)] == invalid
    later = fit(1, "does_not_fit", None, date(2026, 11, 30))
    assert latest_role_fits([valid, invalid, later])[key(1)] == later


def test_step_replaces_the_shortlist() -> None:
    store = InMemoryStorage(
        postings=[item(1, date(2026, 11, 20)), item(2)], role_fits=[fit(1, "fits", None)]
    )
    assert run_step(store).entries == 1
    store.role_fits.append(fit(2, "fits", None))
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
    assert rows[1][0] == 1


def test_role_fits_are_kept_as_history_once_per_day() -> None:
    store = InMemoryStorage()
    store.append_role_fits([fit(1, "unsure", None, date(2026, 11, 28))])
    store.append_role_fits([fit(1, "fits", 80)])
    assert len(store.all_role_fits()) == 2
    with pytest.raises(StorageError):
        store.append_role_fits([fit(1, "fits", 85)])
    with pytest.raises(StorageError):
        store.append_role_fits([fit(2, "fits", 85), fit(2, "fits", 80)])


# A dismissal applies to every copy (#249, #182)


def copy_of(number: int, **overrides: Any) -> Any:
    """A posting of employer ``Example Analytics GmbH`` titled ``Product Manager``."""
    return posting(posting_key=key(number), url=key(number), **overrides)


def test_dismissed_copy_from_another_source_is_left_out() -> None:
    original = copy_of(1, title="Product Manager (m/w/d)")
    elsewhere = copy_of(2, title="Product manager", employer="Example Analytics", source_id="b")
    other = copy_of(3, title="Data Engineer")
    items = build(
        [original, elsewhere, other],
        [fit(1, "fits", None), fit(2, "fits", None), fit(3, "fits", None)],
        [verdict(1, Verdict.DISMISS)],
    )
    assert [i.posting_key for i in items] == [key(3)]


def test_dismissed_copy_under_the_same_link_is_left_out() -> None:
    original = copy_of(1, title="Data Engineer")
    relinked = posting(posting_key="ats:example:2", url=key(1), title="Platform Engineer")
    fits = [
        fit(1, "fits", None),
        RoleFitResult.model_validate(
            fit(2, "fits", None).model_dump() | {"posting_key": "ats:example:2"}
        ),
    ]
    assert build([original, relinked], fits, [verdict(1, Verdict.DISMISS)]) == []


def test_own_verdict_counts_before_a_dismissed_copy() -> None:
    items = build(
        [copy_of(1), copy_of(2)],
        [fit(1, "fits", None), fit(2, "fits", None)],
        [verdict(1, Verdict.DISMISS), verdict(2, Verdict.KEEP)],
    )
    assert [i.posting_key for i in items] == [key(2)]


def test_step_counts_copies_left_out_by_how_they_match() -> None:
    store = InMemoryStorage(
        postings=[
            copy_of(1),
            copy_of(2),
            copy_of(3),
            posting(posting_key="ats:example:4", url=key(4), title="Data Engineer"),
            copy_of(4, title="Data Engineer", employer="Synthetic Systems AG"),
        ],
        role_fits=[fit(n, "fits", None) for n in (1, 2, 3)]
        + [
            RoleFitResult.model_validate(
                fit(4, "unsure", None).model_dump() | {"posting_key": "ats:example:4"}
            ),
            fit(4, "fits", None),
        ],
        stored_verdicts=[verdict(1, Verdict.DISMISS), verdict(4, Verdict.DISMISS)],
    )
    step = run_step(store)
    assert (step.entries, step.copies_by_link, step.copies_by_title) == (0, 1, 2)


# Open copies are listed once (#182)


def test_open_copies_are_listed_once_under_the_copy_found_first() -> None:
    items = build(
        [copy_of(2, found_on=DAY), copy_of(1, found_on=date(2026, 11, 20)), item(3)],
        [fit(1, "fits", None), fit(2, "fits", None), fit(3, "unsure", None)],
        [],
    )
    assert [(i.posting_key, i.copies) for i in items] == [(key(1), 1), (key(3), None)]


def test_copy_with_full_text_is_preferred() -> None:
    alert = copy_of(1, found_on=date(2026, 11, 20))
    board = copy_of(2, source_id="example-board")
    fits = [fit(1, "fits", None), fit(2, "fits", None)]
    items = build([alert, board], fits, [], full_text_sources=frozenset({"example-board"}))
    assert [i.posting_key for i in items] == [key(2)]


def test_copy_with_the_latest_verdict_is_preferred_over_full_text() -> None:
    items = build(
        [copy_of(1), copy_of(2, source_id="example-board"), copy_of(3)],
        [fit(n, "fits", None) for n in (1, 2, 3)],
        [verdict(1, Verdict.KEEP, date(2026, 11, 20)), verdict(3, Verdict.KEEP)],
        full_text_sources=frozenset({"example-board"}),
    )
    assert [(i.posting_key, i.verdict, i.copies) for i in items] == [(key(3), Verdict.KEEP, 2)]


def test_copies_join_through_a_third_copy() -> None:
    by_title = copy_of(1)
    relinked = posting(posting_key="ats:example:2", url=key(1), title="Other role")
    third = posting(posting_key="ats:example:3", url=key(3), title="Other role")
    fits = [fit(1, "fits", None)] + [
        RoleFitResult.model_validate(fit(1, "fits", None).model_dump() | {"posting_key": k})
        for k in ("ats:example:2", "ats:example:3")
    ]
    items = build([by_title, relinked, third], fits, [])
    assert [(i.posting_key, i.copies) for i in items] == [("ats:example:2", 2)]


def test_step_counts_copies_merged() -> None:
    store = InMemoryStorage(
        postings=[copy_of(1), copy_of(2), copy_of(3), item(4)],
        role_fits=[fit(n, "fits", None) for n in (1, 2, 3, 4)],
    )
    step = run_step(store)
    assert (step.entries, step.copies_merged) == (2, 2)


def test_entries_show_their_latest_must_have_check_or_none() -> None:
    from klarflux.models import CheckResult
    from tests.test_exclusions import check

    ranked = build(
        [item(1), item(2)],
        [fit(1, "fits", None), fit(2, "fits", None)],
        [],
        checks=[check(1, CheckResult.UNCLEAR)],
    )
    shown = {e.posting_key: e.must_have for e in ranked}
    assert shown == {key(1): CheckResult.UNCLEAR, key(2): None}


def test_kept_postings_go_to_in_progress_and_both_tabs_rank_from_one() -> None:
    store = InMemoryStorage(
        postings=[item(1), item(2), item(3)],
        role_fits=[fit(1, "fits", None), fit(2, "fits", None), fit(3, "unsure", None)],
        stored_verdicts=[verdict(2, Verdict.KEEP)],
    )
    step = run_step(store)
    assert [(e.rank, e.posting_key) for e in store.shortlist] == [(1, key(1)), (2, key(3))]
    assert [(e.rank, e.posting_key) for e in store.in_progress] == [(1, key(2))]
    assert (step.entries, step.in_progress) == (2, 1)


def test_dismissed_postings_are_in_neither_tab() -> None:
    store = InMemoryStorage(
        postings=[item(1)],
        role_fits=[fit(1, "fits", None)],
        stored_verdicts=[verdict(1, Verdict.DISMISS)],
    )
    run_step(store)
    assert store.shortlist == [] and store.in_progress == []


def test_in_progress_failure_keeps_the_shortlist() -> None:
    class Broken(InMemoryStorage):
        def replace_in_progress(self, items: Any) -> None:
            raise StorageError("unavailable")

    store = Broken(postings=[item(1)], role_fits=[fit(1, "fits", 70)])
    step = run_step(store)
    assert step.entries == 1
    assert step.notices == [NOTICE_IN_PROGRESS_FAILED]
