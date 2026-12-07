"""Remote job boards searched with approved role names (#169). Synthetic replies only (ADR-0011)."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from klarflux import remote_board
from klarflux.career_sitemap import FetchError
from klarflux.models import RoleName, RoleNameOrigin, RoleNameStatus
from klarflux.posting_texts import text_reader
from klarflux.remote_board import (
    NOTICE_FAILED,
    NOTICE_NO_NAMES,
    NOTICE_UNSUPPORTED,
    approved_names,
    collect,
    parse_himalayas,
    run_step,
    search_url,
)
from klarflux.storage import InMemoryStorage
from tests.factories import rule, source

TODAY = date(2026, 11, 30)
NOV_28 = 1795824000  # 2026-11-28 UTC
NEXT_YEAR = 1830000000
LAST_MONTH = 1793000000
PORTAL = source(source_id="himalayas-de", type="portal", address="himalayas:DE", name="Himalayas")


class FakeFetcher:
    def __init__(self, responses: dict[str, bytes | FetchError]) -> None:
        self.responses = responses
        self.requested: list[str] = []

    def get(self, url: str) -> bytes:
        self.requested.append(url)
        response = self.responses.get(url, reply())
        if isinstance(response, FetchError):
            raise response
        return response


def job(
    number: int, title: str = "Implementation Manager", **overrides: object
) -> dict[str, object]:
    slug = f"example-vendor/jobs/role-{number}"
    values: dict[str, Any] = {
        "title": title,
        "companyName": "Example Vendor Inc.",
        "companySlug": "example-vendor",
        "locationRestrictions": ["Germany"],
        "description": "<p>Lead customer rollouts &amp; onboarding.</p>",
        "pubDate": NOV_28,
        "expiryDate": NEXT_YEAR,
        "applicationLink": f"https://himalayas.app/companies/{slug}?utm_source=api",
        "guid": f"https://himalayas.app/companies/{slug}",
    }
    return values | overrides


def reply(*jobs: object) -> bytes:
    return json.dumps(
        {"offset": 0, "limit": 20, "totalCount": len(jobs), "jobs": list(jobs)}
    ).encode()


def name(value: str, status: RoleNameStatus = RoleNameStatus.APPROVED) -> RoleName:
    return RoleName(name=value, origin=RoleNameOrigin.SEED, status=status, added_on=TODAY)


@pytest.fixture(autouse=True)
def fresh_texts() -> None:
    remote_board.TEXTS.clear()


def test_search_url_names_query_country_and_page() -> None:
    url = search_url("DE", "Implementation Manager", 2)
    assert url == (
        "https://himalayas.app/jobs/api/search"
        "?q=Implementation+Manager&country=DE&sort=recent&page=2"
    )


def test_reply_gives_open_postings_with_board_address() -> None:
    found = parse_himalayas(
        reply(
            job(1),
            job(2, locationRestrictions=[]),
            job(3, locationRestrictions=["Austria", "Germany", "Spain", "France"]),
            job(4, expiryDate=LAST_MONTH),
            job(5, companyName=""),
            "not a job",
        ),
        TODAY,
    )
    assert [p.title for p, _ in found] == ["Implementation Manager"] * 3
    first, text = found[0]
    assert first.posting_key == "https://himalayas.app/companies/example-vendor/jobs/role-1"
    assert first.url.endswith("?utm_source=api")
    assert first.employer == "Example Vendor Inc."
    assert first.location == "Remote (Germany)"
    assert first.published_on == date(2026, 11, 28)
    assert text == "Lead customer rollouts & onboarding."
    assert [p.location for p, _ in found[1:]] == ["Remote (worldwide)", "Remote (4 countries)"]


@pytest.mark.parametrize("body", [b"{}", b"[]", b"not json"])
def test_unexpected_replies_are_errors(body: bytes) -> None:
    with pytest.raises(ValueError):
        parse_himalayas(body, TODAY)


def test_only_approved_role_names_are_searched() -> None:
    store = InMemoryStorage(
        stored_role_names=[
            name("Implementation Manager"),
            name("Product Manager", RoleNameStatus.REJECTED),
            name("Customer Experience Lead", RoleNameStatus.PROPOSED),
            name("Deployment Strategist"),
        ]
    )
    assert approved_names(store) == ["Deployment Strategist", "Implementation Manager"]


def test_collect_pages_dedupes_excludes_and_keeps_texts() -> None:
    first = search_url("DE", "Implementation Manager", 1)
    second = search_url("DE", "Implementation Manager", 2)
    other = search_url("DE", "Deployment Strategist", 1)
    fetcher = FakeFetcher(
        {
            first: reply(job(1), job(2, "Implementation Intern")),
            second: reply(job(3)),
            other: reply(job(1), job(4)),
        }
    )
    known = {"https://himalayas.app/companies/example-vendor/jobs/role-4"}
    step = collect(
        [PORTAL, source()],
        ["Implementation Manager", "Deployment Strategist"],
        known,
        fetcher,
        TODAY,
        rules=[rule(keywords=("Intern",))],
        max_pages=2,
    )
    assert [p.posting_key[-6:] for p in step.postings] == ["role-1", "role-3"]
    assert {p.source_id for p in step.postings} == {"himalayas-de"}
    assert step.skipped == 1
    assert step.sources == 1
    assert fetcher.requested == [first, second, other, search_url("DE", "Deployment Strategist", 2)]
    read = text_reader(fetcher)
    assert read(PORTAL, step.postings[0].url) == "Lead customer rollouts & onboarding."
    assert read(PORTAL, "https://himalayas.app/companies/other/jobs/x") is None


def test_unknown_address_and_missing_names_give_notices() -> None:
    odd = source(source_id="odd", type="portal", address="weworkremotely:DE", name="Odd")
    step = collect([odd, PORTAL], [], set(), FakeFetcher({}), TODAY)
    assert step.notices == [NOTICE_UNSUPPORTED, NOTICE_NO_NAMES]
    assert step.errors == {"portal-unsupported": 1}


def test_failing_board_never_fails_the_step() -> None:
    url = search_url("DE", "Implementation Manager", 1)
    step = collect(
        [PORTAL], ["Implementation Manager"], set(), FakeFetcher({url: FetchError("x", 429)}), TODAY
    )
    assert step.postings == []
    assert step.notices == [NOTICE_FAILED]
    assert step.errors == {"portal-unreadable": 1}
    assert step.failed == {PORTAL.source_id: "portal-unreadable"}


def test_run_step_skips_without_portal_and_reads_settings() -> None:
    fetcher = FakeFetcher({})
    assert run_step(InMemoryStorage(sources=[source()]), TODAY, {}, fetcher).sources == 0
    store = InMemoryStorage(sources=[PORTAL], stored_role_names=[name("Implementation Manager")])
    run_step(store, TODAY, {"KLARFLUX_REMOTE_BOARD_MAX_PAGES": "1"}, fetcher)
    assert fetcher.requested == [search_url("DE", "Implementation Manager", 1)]


def test_texts_of_earlier_runs_are_read_once_per_company() -> None:
    from klarflux.remote_board import RemoteTexts, company_url

    page = company_url("DE", "example-vendor", 1)
    fetcher = FakeFetcher({page: reply(job(7), job(8, description=""))})
    read = RemoteTexts(fetcher)
    url = "https://himalayas.app/companies/example-vendor/jobs/role-7?utm_source=api"
    assert read(PORTAL, url) == "Lead customer rollouts & onboarding."
    assert read(PORTAL, "https://himalayas.app/companies/example-vendor/jobs/role-8") is None
    assert read(PORTAL, "https://example.com/jobs/1") is None
    assert fetcher.requested == [page, company_url("DE", "example-vendor", 2)]
    assert remote_board.TEXTS.keys() == {
        "https://himalayas.app/companies/example-vendor/jobs/role-7"
    }


def test_api_key_goes_to_the_board_client_only() -> None:
    from klarflux.remote_board import api_fetcher

    assert api_fetcher({"KLARFLUX_HIMALAYAS_API_KEY": "synthetic"}).headers["Authorization"] == (
        "Bearer synthetic"
    )
    assert "Authorization" not in api_fetcher({}).headers
