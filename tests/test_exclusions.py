"""No-go exclusions from the shortlist (#257). Synthetic places only (ADR-0011)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from klarflux.exclusions import (
    LOCATION_REASON,
    PLACE_REASON,
    Exclusion,
    excluded,
    listing_place,
    listing_work_mode,
    location_conflict,
    names_place,
)
from klarflux.models import (
    CheckResult,
    MustHaveCheck,
    NoGo,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    SortedOutItem,
    Verdict,
)
from klarflux.must_have_facts import WorkMode
from klarflux.sheets import SheetsStorage, columns
from klarflux.shortlist import build
from klarflux.shortlist_step import NOTICE_SORTED_OUT_FAILED, run_step
from klarflux.storage import InMemoryStorage, StorageError
from tests.factories import TEXT_SOURCE, posting
from tests.fake_sheets import FakeSheetsApi

DAY = date(2026, 12, 9)
HOME = ("Musterstadt", "Musterland")
NEARBY = "Beispielburg"


def presence(**overrides: Any) -> NoGo:
    values: dict[str, Any] = {
        "no_go_id": "presence",
        "type": "presence",
        "values": HOME,
        "exception": NEARBY,
        "limit": 1,
        "statement": "Synthetic no-go.",
        "status": "active",
        "added_on": DAY,
        "changed_on": DAY,
    }
    return NoGo.model_validate(values | overrides)


def key(number: int) -> str:
    return f"https://jobs.example.com/{number}"


def item(number: int, location: str | None = None) -> Any:
    return posting(
        posting_key=key(number),
        url=key(number),
        found_on=DAY,
        title=f"Role {number}",
        source_id=TEXT_SOURCE.source_id,
    ).model_copy(update={"location": location})


def fit(number: int) -> RoleFitResult:
    return RoleFitResult(
        posting_key=key(number),
        classified_on=DAY,
        fit=RoleFit.FITS,
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
    )


def check(number: int, result: CheckResult, on: date = DAY) -> MustHaveCheck:
    conflict = result is CheckResult.CONFLICT
    return MustHaveCheck(
        posting_key=key(number),
        checked_on=on,
        result=result,
        no_go_ids=("sales",) if conflict else (),
        reason="Synthetic conflict." if conflict else None,
        model="fake-model",
        prompt_version=1,
    )


def verdict(number: int, value: Verdict) -> PostingVerdict:
    return PostingVerdict(posting_key=key(number), given_on=DAY, verdict=value, taken_over_on=DAY)


@pytest.mark.parametrize(
    ("location", "mode"),
    [
        ("Fernstadt (Vor Ort)", WorkMode.ON_SITE),
        ("Fernstadt (On-site)", WorkMode.ON_SITE),
        ("Fernstadt, Land (Hybrid)", WorkMode.HYBRID),
        ("Deutschland (Remote)", WorkMode.REMOTE),
        ("Fernstadt, Remote", WorkMode.REMOTE),
        ("Remote (Germany)", WorkMode.REMOTE),
        ("Fernstadt", None),
        ("", None),
        (None, None),
    ],
)
def test_work_mode_from_the_listing(location: str | None, mode: WorkMode | None) -> None:
    assert listing_work_mode(location) is mode


def test_place_without_marker() -> None:
    assert listing_place("Metropolregion Fernstadt (Hybrid)") == "Metropolregion Fernstadt"
    assert listing_place("(Vor Ort)") is None


@pytest.mark.parametrize(
    ("location", "reason"),
    [
        ("Fernstadt (Vor Ort)", LOCATION_REASON),
        ("Fernstadt (Hybrid)", LOCATION_REASON),
        ("Musterstadt (Vor Ort)", None),
        ("Musterstadt und Umgebung (Hybrid)", None),
        (f"{NEARBY} (Vor Ort)", LOCATION_REASON),
        (f"{NEARBY} (Hybrid)", None),
        ("Fernstadt (Remote)", None),
        ("Deutschland (Remote)", None),
        ("Deutschland (Hybrid)", None),
        ("Hybrid", None),
        (None, None),
        # A concrete place without a work model counts as presence (#264).
        ("Fernstadt", PLACE_REASON),
        ("Fernstadt, Baden-Württemberg, Deutschland", PLACE_REASON),
        ("Fernstadt, Donau", PLACE_REASON),
        ("Fernstadt, Fernstadt, Schweiz", PLACE_REASON),
        ("Fernhausen (Aargau), Aargau, Schweiz", PLACE_REASON),
        ("Hamburg, Hamburg, Deutschland", PLACE_REASON),
        ("Musterstadt", None),
        ("Fernstadt, Berlin, Musterstadt", None),
        (NEARBY, None),
        ("Deutschland", None),
        ("Schweiz", None),
        ("Europäische Union", None),
        ("verschiedene Arbeitsorte", None),
        ("Baden-Württemberg, Deutschland", None),
        ("Fernstadt, Remote", None),
    ],
)
def test_location_conflict_follows_the_presence_no_go(
    location: str | None, reason: str | None
) -> None:
    assert location_conflict(item(1, location), [presence()]) == reason


@pytest.mark.parametrize(
    ("location", "place"),
    [
        ("Fernstadt", True),
        ("Reinach (Aargau)", True),
        ("Berlin", True),
        ("Deutschland", False),
        ("Germany (Remote)", False),
        ("Hessen, Deutschland", False),
        ("Verschiedene  Arbeitsorte", False),
        ("", False),
        (None, False),
    ],
)
def test_names_place(location: str | None, place: bool) -> None:
    assert names_place(location) is place


def test_place_without_marker_stays_when_the_text_was_found_clear() -> None:
    posting_ = item(1, "Fernstadt")
    assert location_conflict(posting_, [presence()], text_clear=True) is None
    assert location_conflict(item(1, "Fernstadt (Hybrid)"), [presence()], text_clear=True)
    checks = [check(1, CheckResult.CLEAR)]
    assert excluded([posting_], checks, [presence()]) == {}
    unclear = excluded([posting_], [check(1, CheckResult.UNCLEAR)], [presence()])
    assert unclear[key(1)].reason == PLACE_REASON


def test_no_presence_no_go_means_no_location_conflict() -> None:
    assert location_conflict(item(1, "Fernstadt (Vor Ort)"), []) is None


def test_inactive_presence_no_go_is_left_to_the_caller() -> None:
    store = InMemoryStorage(no_gos=[presence(status="retired")])
    assert store.active_no_gos() == []


def test_latest_must_have_check_counts() -> None:
    postings = [item(1), item(2)]
    checks = [
        check(1, CheckResult.CONFLICT, date(2026, 12, 8)),
        check(1, CheckResult.CLEAR),
        check(2, CheckResult.CONFLICT),
    ]
    found = excluded(postings, checks, [])
    assert list(found) == [key(2)]
    assert found[key(2)].kind is Exclusion.MUST_HAVE
    assert found[key(2)].reason == "Synthetic conflict."


def test_unclear_never_excludes() -> None:
    assert excluded([item(1)], [check(1, CheckResult.UNCLEAR)], [presence()]) == {}


def test_shortlist_leaves_out_conflicts_unless_kept() -> None:
    postings = [item(1), item(2, "Fernstadt (Hybrid)"), item(3), item(4, "Fernstadt (Vor Ort)")]
    checks = [check(1, CheckResult.CONFLICT), check(3, CheckResult.CLEAR)]
    items = build(
        postings,
        [fit(n) for n in range(1, 5)],
        [verdict(4, Verdict.KEEP)],
        checks=checks,
        no_gos=[presence()],
    )
    assert sorted(i.posting_key for i in items) == [key(3), key(4)]


def test_step_writes_sorted_out_and_counts() -> None:
    store = InMemoryStorage(
        sources=[TEXT_SOURCE],
        postings=[item(1), item(2, "Fernstadt (Hybrid)"), item(3)],
        role_fits=[fit(1), fit(2), fit(3)],
        checks=[check(1, CheckResult.CONFLICT)],
        no_gos=[presence()],
    )
    step = run_step(store)
    assert (step.entries, step.must_have_excluded, step.location_excluded) == (1, 1, 1)
    reasons = {s.posting_key: (s.exclusion, s.reason) for s in store.sorted_out}
    assert reasons == {
        key(1): ("must_have", "Synthetic conflict."),
        key(2): ("location", LOCATION_REASON),
    }


def test_dismissed_posting_is_not_listed_as_sorted_out() -> None:
    store = InMemoryStorage(
        postings=[item(1)],
        role_fits=[fit(1)],
        checks=[check(1, CheckResult.CONFLICT)],
        stored_verdicts=[verdict(1, Verdict.DISMISS)],
    )
    step = run_step(store)
    assert (step.entries, step.must_have_excluded, store.sorted_out) == (0, 0, [])


def test_failing_sorted_out_tab_keeps_the_shortlist() -> None:
    class Broken(InMemoryStorage):
        def replace_sorted_out(self, items: Any) -> None:
            raise StorageError("unavailable")

    store = Broken(sources=[TEXT_SOURCE], postings=[item(1)], role_fits=[fit(1)])
    step = run_step(store)
    assert step.entries == 1
    assert step.notices == [NOTICE_SORTED_OUT_FAILED]


def test_sheet_sorted_out_is_rewritten_below_the_header() -> None:
    api = FakeSheetsApi()
    store = SheetsStorage(api)
    store.ensure_structure()
    entry = SortedOutItem(
        title="Role 1",
        employer="Example",
        location="Fernstadt (Hybrid)",
        reason=LOCATION_REASON,
        url=key(1),
        found_on=DAY,
        posting_key=key(1),
        exclusion="location",
    )
    store.replace_sorted_out([entry, entry])
    store.replace_sorted_out([entry])
    rows = api.read("sorted_out")
    assert rows[0] == columns(SortedOutItem)
    assert len(rows) == 2


def test_a_clear_text_without_work_model_does_not_override_the_listing_place() -> None:
    """A text that names no work model is no evidence of remote work (#308)."""
    posting_ = item(1, "Fernstadt")
    silent = check(1, CheckResult.CLEAR).model_copy(update={"work_mode": "not_stated"})
    remote = check(1, CheckResult.CLEAR).model_copy(update={"work_mode": "remote"})
    assert excluded([posting_], [silent], [presence()])[key(1)].reason == PLACE_REASON
    assert excluded([posting_], [remote], [presence()]) == {}
