"""Postings that no tab showed or no run read (spec *Finding postings*, 7 and 9)."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from klarflux.ats_board import collect, parse_lever
from klarflux.career_sitemap import collect as collect_pages
from klarflux.fetching import FetchError
from klarflux.models import (
    CheckResult,
    MustHaveCheck,
    RoleFit,
    RoleFitResult,
    SourceStatus,
)
from klarflux.shortlist_step import run_step as write_shortlist
from klarflux.storage import InMemoryStorage
from tests.factories import TEXT_SOURCE, posting
from tests.test_ats_board import API, BOARD, FakeFetcher, job, lever_job, reply
from tests.test_career_sitemap import HOST, SITEMAP, page, responses, urlset
from tests.test_career_sitemap import source as sitemap

DAY = date(2026, 12, 25)
KEY = "https://jobs.example.com/1"


def text_posting() -> Any:
    return posting(posting_key=KEY, url=KEY, source_id=TEXT_SOURCE.source_id, found_on=DAY)


def check(model: str | None) -> MustHaveCheck:
    return MustHaveCheck(
        posting_key=KEY,
        checked_on=DAY,
        result=CheckResult.UNCLEAR,
        model=model,
        prompt_version=1,
    )


def fits() -> RoleFitResult:
    return RoleFitResult(
        posting_key=KEY,
        classified_on=DAY,
        fit=RoleFit.FITS,
        reason="Synthetic.",
        model="fake-model",
        profile_version="v1",
    )


@pytest.mark.parametrize(("model", "shown"), [(None, 1), ("fake-model", 0)])
def test_a_posting_whose_text_cannot_be_read_is_in_the_triage(
    model: str | None, shown: int
) -> None:
    store = InMemoryStorage(sources=[TEXT_SOURCE], postings=[text_posting()], checks=[check(model)])
    assert write_shortlist(store, DAY).title_triage == shown


def test_it_leaves_the_triage_once_its_text_was_judged() -> None:
    store = InMemoryStorage(
        sources=[TEXT_SOURCE], postings=[text_posting()], checks=[check(None)], role_fits=[fits()]
    )
    step = write_shortlist(store, DAY)
    assert (step.title_triage, step.entries) == (0, 1)


def test_pausing_a_source_keeps_its_role_fits() -> None:
    paused = TEXT_SOURCE.model_copy(update={"status": SourceStatus.PAUSED})
    store = InMemoryStorage(sources=[paused], postings=[text_posting()], role_fits=[fits()])
    step = write_shortlist(store, DAY)
    assert (step.title_triage, step.entries) == (0, 1)


def ashby(location: str, *others: str, **overrides: object) -> dict[str, object]:
    more = [{"location": place} for place in others]
    return job(1, "Product Manager", location=location, secondaryLocations=more, **overrides)


@pytest.mark.parametrize(
    ("listed", "stored"),
    [
        (ashby("London, UK", "Berlin, Germany"), "Berlin, Germany"),
        (ashby("Berlin, Germany", "Remote, Germany"), "Remote, Germany"),
        (ashby("Berlin, Germany", "Hamburg, Germany"), "Berlin, Germany"),
        (ashby("London, UK", "Berlin", workplaceType="Hybrid"), "Berlin (Hybrid)"),
        (ashby("London, UK", "Paris, France"), None),
    ],
)
def test_a_posting_open_for_several_places(listed: dict[str, object], stored: str | None) -> None:
    step = collect([BOARD], set(), FakeFetcher({API: reply(listed)}), DAY)
    assert [p.location for p in step.postings] == ([stored] if stored else [])


def test_lever_lists_all_places_and_the_requirements_before_the_benefits() -> None:
    places = {"location": "London", "allLocations": ["London", "Berlin"]}
    body = lever_job(1, categories=places, workplaceType="on-site", additionalPlain="x" * 5000)
    (found,) = parse_lever(json.dumps([body]).encode())
    assert (found.location, found.other_locations) == ("London", ("Berlin",))
    assert "Run workshops" in found.text


@pytest.mark.parametrize("values", ["Berlin", [None, 3, {}], {"location": "Berlin"}, None])
def test_unexpected_further_places_are_ignored(values: object) -> None:
    listed = job(1, "Product Manager", secondaryLocations=values)
    step = collect([BOARD], set(), FakeFetcher({API: reply(listed)}), DAY)
    assert len(step.postings) == 1


def test_a_failing_page_does_not_use_up_the_limit() -> None:
    pages = responses(**{f"{HOST}/job/a-1": FetchError("gone", 410)})
    pages[SITEMAP] = urlset("/job/a-1", "/job/b-2", "/job/c-3")
    pages[f"{HOST}/job/c-3"] = page("Product Owner")
    step = collect_pages([sitemap()], set(), FakeFetcher(pages), DAY, max_pages=2)
    assert [p.posting_key for p in step.postings] == [f"{HOST}/job/b-2", f"{HOST}/job/c-3"]


def test_failing_pages_have_a_limit_of_their_own() -> None:
    gone = FetchError("gone", 410)
    pages = responses(**{f"{HOST}/job/a-1": gone, f"{HOST}/job/b-2": gone})
    step = collect_pages([sitemap()], set(), FakeFetcher(pages), DAY, max_pages=1)
    assert (step.errors["posting-page-unreadable"], step.pending) == (1, 1)
