"""Level and forward deployed rules (spec *Finding postings*, behaviours 4, 5; #308)."""

from __future__ import annotations

import pytest

from klarflux.exclusions import Exclusion, excluded
from klarflux.level import LEVEL_REASON, WAITING_REASON, is_technical, senior_technical
from klarflux.models import CheckResult, MustHaveCheck, Posting, Verdict
from klarflux.shortlist import build
from klarflux.shortlist_step import run_step
from klarflux.storage import InMemoryStorage
from tests.factories import TEXT_SOURCE
from tests.test_exclusions import check, fit, key, presence, verdict
from tests.test_exclusions import item as base_item


def item(number: int, title: str, location: str | None = None) -> Posting:
    found: Posting = base_item(number, location).model_copy(update={"title": title})
    return found


@pytest.mark.parametrize(
    "title",
    [
        "Senior Software Engineer (m/w/d)",
        "Sr. Backend Developer",
        "Lead Developer Python",
        "Staff Engineer, Platform",
        "Principal Architect Cloud",
        "Senior Softwareentwickler (m/w/d)",
        "Senior Softwarearchitekt",
        "Senior Forward Deployed Engineer",
        "Tech Lead - Data Engineers",
        "SENIOR DEVOPS ENGINEER",
    ],
)
def test_technical_roles_with_a_seniority_marker_are_above_entry_level(title: str) -> None:
    assert senior_technical(title)


@pytest.mark.parametrize(
    "title",
    [
        "Senior Solutions Engineer",
        "Senior Sales Engineer DACH",
        "Lead Pre-Sales Engineer",
        "Senior Solution Architect",
        "Principal Solutions Architect",
        "Senior Software Solutions Architect",
        "Senior Customer Success Manager",
        "Senior Deployment Specialist",
        "Lead Product Owner AI",
        "Presales Lead",
        "Forward Deployed Engineer",
        "Software Engineer",
        "Senior Engineering Manager",
        "Leading Developer Relations",
    ],
)
def test_customer_facing_and_non_technical_senior_roles_stay(title: str) -> None:
    assert not senior_technical(title)


def test_a_solutions_role_with_a_separate_engineer_title_is_technical() -> None:
    assert is_technical("Solutions Engineer / Backend Engineer")


def text_check(number: int, result: CheckResult = CheckResult.CLEAR) -> MustHaveCheck:
    return check(number, result)


def no_text_check(number: int) -> MustHaveCheck:
    return check(number, CheckResult.UNCLEAR).model_copy(update={"model": None})


def test_level_rule_sorts_out_with_its_reason() -> None:
    found = excluded([item(1, "Senior Data Engineer")], [], [presence()])
    assert found[key(1)].kind is Exclusion.LEVEL
    assert found[key(1)].reason == LEVEL_REASON


def test_must_have_conflict_wins_over_the_level_rule() -> None:
    found = excluded(
        [item(1, "Senior Data Engineer")], [check(1, CheckResult.CONFLICT)], [presence()]
    )
    assert found[key(1)].kind is Exclusion.MUST_HAVE


@pytest.mark.parametrize("checks", [[], [no_text_check(1)]])
def test_forward_deployed_role_without_text_waits(checks: list[MustHaveCheck]) -> None:
    found = excluded([item(1, "Forward Deployed Engineer")], checks, [presence()])
    assert found[key(1)].kind is Exclusion.WAITING_FOR_TEXT
    assert found[key(1)].reason == WAITING_REASON


def test_forward_deployed_role_with_a_checked_text_is_shown() -> None:
    assert excluded([item(1, "Forward Deployed Engineer")], [text_check(1)], [presence()]) == {}


def test_kept_posting_stays_on_the_shortlist_despite_the_level_rule() -> None:
    postings = [item(1, "Senior Data Engineer"), item(2, "Lead Backend Developer")]
    items = build(postings, [fit(1), fit(2)], [verdict(2, Verdict.KEEP)], no_gos=[presence()])
    assert [i.posting_key for i in items] == [key(2)]


def test_step_counts_level_and_waiting_and_lists_them_in_sorted_out() -> None:
    store = InMemoryStorage(
        sources=[TEXT_SOURCE],
        postings=[
            item(1, "Senior Data Engineer"),
            item(2, "Forward Deployed Engineer"),
            item(3, "Senior Solutions Engineer"),
        ],
        role_fits=[fit(1), fit(2), fit(3)],
        no_gos=[presence()],
    )
    step = run_step(store)
    assert (step.entries, step.level_excluded, step.waiting_for_text) == (1, 1, 1)
    kinds = {s.posting_key: s.exclusion for s in store.sorted_out}
    assert kinds == {key(1): "level", key(2): "waiting_for_text"}


def test_role_fit_does_not_fit_without_verdict_is_listed_in_sorted_out() -> None:
    """Sure means sorted out, with its reason (spec behaviour 3, #308)."""
    from klarflux.models import RoleFit

    unfit = fit(1).model_copy(update={"fit": RoleFit.DOES_NOT_FIT, "reason": "Synthetic gap."})
    dismissed = fit(2).model_copy(update={"fit": RoleFit.DOES_NOT_FIT})
    store = InMemoryStorage(
        sources=[TEXT_SOURCE],
        postings=[item(1, "Role One"), item(2, "Role Two")],
        role_fits=[unfit, dismissed],
        stored_verdicts=[verdict(2, Verdict.DISMISS)],
        no_gos=[presence()],
    )
    step = run_step(store)
    assert (step.entries, step.role_fit_excluded) == (0, 1)
    assert [(s.posting_key, s.exclusion, s.reason) for s in store.sorted_out] == [
        (key(1), "role_fit", "Synthetic gap.")
    ]
