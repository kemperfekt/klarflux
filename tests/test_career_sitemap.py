"""Career sitemaps as a source (#104). Synthetic sitemaps and pages only (ADR-0011)."""

from __future__ import annotations

from datetime import date

import pytest

from klarflux.career_sitemap import (
    NOTICE_BLOCKED,
    NOTICE_CAP,
    NOTICE_FAILED,
    NOTICE_PAGES_FAILED,
    USER_AGENT,
    FetchError,
    UrlFetcher,
    canonical,
    collect,
    parse_page,
    parse_sitemap,
    run_step,
)
from klarflux.models import Source, SourceStatus, SourceType
from klarflux.storage import InMemoryStorage

TODAY = date(2026, 11, 28)
HOST = "https://careers.example.com"
SITEMAP = f"{HOST}/sitemap/jobs.xml"


class FakeFetcher:
    def __init__(self, responses: dict[str, bytes | FetchError]) -> None:
        self.responses = responses
        self.requested: list[str] = []

    def get(self, url: str) -> bytes:
        self.requested.append(url)
        response = self.responses.get(url, FetchError("not found", 404))
        if isinstance(response, FetchError):
            raise response
        return response


def urlset(*paths: str) -> bytes:
    entries = "".join(
        f"<url><loc>{HOST}{p}</loc><lastmod>2026-11-27</lastmod></url>" for p in paths
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>'
    ).encode()


def page(title: str, location: str | None = "Freiburg") -> bytes:
    description = f"{title} ✓ Standort: {location}" if location else title
    return (
        f'<html><head><title>{title}</title><meta property="og:title" content="{title}">'
        f'<meta name="description" content="{description}"></head>'
        f"<body><h1>{title}</h1><p>Synthetic posting text.</p></body></html>"
    ).encode()


def source(**overrides: object) -> Source:
    values: dict[str, object] = {
        "source_id": "example-careers",
        "type": SourceType.CAREER_SITEMAP,
        "address": SITEMAP,
        "name": "Example Corp",
        "status": SourceStatus.ACTIVE,
        "added_on": TODAY,
        "changed_on": TODAY,
        "full_text": True,
    }
    return Source.model_validate(values | overrides)


def responses(**extra: bytes | FetchError) -> dict[str, bytes | FetchError]:
    base: dict[str, bytes | FetchError] = {
        f"{HOST}/robots.txt": b"User-agent: *\nDisallow: /cps/\n",
        SITEMAP: urlset("/job/a-1", "/job/b-2", "/cps/hidden", "/job/a-1?utm=x"),
        f"{HOST}/job/a-1": page("Product Owner (m/w/d)"),
        f"{HOST}/job/b-2": page("Solutions Engineer", location=None),
    }
    return base | extra


def test_new_postings_are_fetched_once_with_title_location_and_employer() -> None:
    fetcher = FakeFetcher(responses())
    step = collect([source()], set(), fetcher, TODAY)
    assert [p.title for p in step.postings] == ["Product Owner (m/w/d)", "Solutions Engineer"]
    first = step.postings[0]
    assert first.employer == "Example Corp"
    assert first.location == "Freiburg"
    assert first.posting_key == f"{HOST}/job/a-1"
    assert step.postings[1].location is None
    assert step.pages_fetched == 2
    assert f"{HOST}/cps/hidden" not in fetcher.requested
    assert not step.errors


def test_known_postings_are_not_fetched_again() -> None:
    fetcher = FakeFetcher(responses())
    step = collect([source()], {f"{HOST}/job/a-1"}, fetcher, TODAY)
    assert [p.posting_key for p in step.postings] == [f"{HOST}/job/b-2"]
    assert f"{HOST}/job/a-1" not in fetcher.requested


def test_cap_spreads_a_large_first_load() -> None:
    step = collect([source()], set(), FakeFetcher(responses()), TODAY, max_pages=1)
    assert len(step.postings) == 1
    assert step.pending == 1
    assert step.notices == [NOTICE_CAP]


def test_sitemap_blocked_by_robots_is_skipped() -> None:
    blocked = responses(**{f"{HOST}/robots.txt": b"User-agent: *\nDisallow: /\n"})
    fetcher = FakeFetcher(blocked)
    step = collect([source()], set(), fetcher, TODAY)
    assert step.postings == []
    assert step.notices == [NOTICE_BLOCKED]
    assert fetcher.requested == [f"{HOST}/robots.txt"]


def test_missing_robots_allows_and_failing_robots_blocks() -> None:
    missing = responses()
    del missing[f"{HOST}/robots.txt"]
    assert len(collect([source()], set(), FakeFetcher(missing), TODAY).postings) == 2
    failing = responses(**{f"{HOST}/robots.txt": FetchError("down", 503)})
    assert collect([source()], set(), FakeFetcher(failing), TODAY).notices == [NOTICE_BLOCKED]


def test_unreadable_sitemap_and_pages_give_notices() -> None:
    broken = responses(**{SITEMAP: b"<urlset><url>"})
    assert collect([source()], set(), FakeFetcher(broken), TODAY).notices == [NOTICE_FAILED]
    no_page = responses(**{f"{HOST}/job/b-2": FetchError("gone", 410)})
    step = collect([source()], set(), FakeFetcher(no_page), TODAY)
    assert len(step.postings) == 1
    assert step.errors["posting-page-unreadable"] == 1
    assert step.notices == [NOTICE_PAGES_FAILED]


def test_sitemap_index_is_followed_on_the_same_host_only() -> None:
    index = (
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"<sitemap><loc>{HOST}/sitemap/part.xml</loc></sitemap>"
        "<sitemap><loc>https://elsewhere.example.org/sitemap.xml</loc></sitemap>"
        "</sitemapindex>"
    ).encode()
    fetcher = FakeFetcher(
        responses(**{SITEMAP: index, f"{HOST}/sitemap/part.xml": urlset("/job/a-1")})
    )
    step = collect([source()], set(), fetcher, TODAY)
    assert [p.posting_key for p in step.postings] == [f"{HOST}/job/a-1"]
    assert "https://elsewhere.example.org/sitemap.xml" not in fetcher.requested


def test_declarations_in_sitemaps_are_refused() -> None:
    hostile = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "a">]><urlset></urlset>'
    with pytest.raises(ValueError):
        parse_sitemap(hostile)


def test_page_without_title_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_page("<html><body><p>nothing</p></body></html>")


def test_canonical_drops_query_and_fragment() -> None:
    assert canonical("https://Careers.Example.com/job/a-1?utm=x#top") == f"{HOST}/job/a-1"


def test_run_step_reads_active_sitemaps_from_the_register() -> None:
    storage = InMemoryStorage(sources=[source(), source(source_id="paused", status="paused")])
    step = run_step(storage, TODAY, {"KLARFLUX_SITEMAP_MAX_PAGES": "5"}, FakeFetcher(responses()))
    assert step.sources == 1
    assert len(step.postings) == 2


def test_url_fetcher_refuses_plain_http_and_spaces_requests() -> None:
    pauses: list[float] = []
    fetcher = UrlFetcher(delay_seconds=0.5, sleep=pauses.append)
    with pytest.raises(FetchError):
        fetcher.get("http://careers.example.com/")
    assert pauses == []
    assert "Klarflux" in USER_AGENT
