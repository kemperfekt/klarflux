"""The HTTPS client: redirects, API key headers and the run-wide time limit (#231)."""

from __future__ import annotations

import io
from datetime import date
from http.client import HTTPMessage

import pytest

from klarflux.career_sitemap import collect
from klarflux.fetching import (
    DEADLINE,
    Deadline,
    FetchError,
    TimeLimitReached,
    UrlFetcher,
    _CheckedRedirects,
    same_site,
)
from klarflux.models import Source
from tests.test_career_sitemap import source

KEY = {"Authorization": "Bearer synthetic"}


def follow(fetcher: UrlFetcher, start: str, target: str) -> object:
    request = fetcher.request(start)
    return _CheckedRedirects().redirect_request(
        request, io.BytesIO(b""), 302, "Found", HTTPMessage(), target
    )


@pytest.mark.parametrize(
    "target",
    [
        "http://jobs.example.com/next",
        "https://elsewhere.example.org/next",
        "https://jobs.example.com.evil.example/next",
    ],
)
def test_a_redirect_to_http_or_another_host_is_refused(target: str) -> None:
    with pytest.raises(FetchError) as refused:
        follow(UrlFetcher(headers=KEY), "https://jobs.example.com/list", target)
    assert refused.value.status == 302


def test_a_redirect_on_the_same_site_is_followed_without_the_api_key() -> None:
    fetcher = UrlFetcher(headers=KEY)
    redirected = follow(fetcher, "https://example.com/jobs", "https://www.example.com/jobs")
    assert redirected is not None
    headers = {k.lower() for k, _ in redirected.header_items()}  # type: ignore[attr-defined]
    assert "authorization" not in headers
    assert "user-agent" in headers


def test_the_api_key_goes_to_the_address_asked_for() -> None:
    request = UrlFetcher(headers=KEY).request("https://jobs.example.com/list")
    assert request.unredirected_hdrs == {"Authorization": "Bearer synthetic"}
    assert "Authorization" not in request.headers


def test_same_site_ignores_www_only() -> None:
    assert same_site("https://example.com/a", "https://WWW.example.com/b")
    assert not same_site("https://example.com/a", "https://jobs.example.com/b")
    assert not same_site("https:///a", "https:///b")


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_the_deadline_is_unlimited_until_started_and_remembers_it_was_reached() -> None:
    clock = Clock()
    deadline = Deadline(clock)
    clock.now = 10_000
    assert not deadline.expired()
    deadline.start(1)
    clock.now += 59
    assert not deadline.expired()
    clock.now += 1
    assert deadline.expired()
    assert deadline.reached
    deadline.start(1)
    assert not deadline.reached


def test_no_request_is_made_once_the_time_limit_is_reached() -> None:
    clock = Clock()
    deadline = Deadline(clock)
    deadline.start(0)
    pauses: list[float] = []
    fetcher = UrlFetcher(sleep=pauses.append, deadline=deadline)
    with pytest.raises(TimeLimitReached):
        fetcher.get("https://jobs.example.com/list")
    assert pauses == []


def sitemap_source(source_id: str) -> Source:
    return source(source_id=source_id, address=f"https://{source_id}.example.com/sitemap.xml")


class LimitedFetcher:
    """Answers the first source; the time limit is reached during the second."""

    def __init__(self) -> None:
        self.requested: list[str] = []

    def get(self, url: str) -> bytes:
        self.requested.append(url)
        if url.startswith("https://second."):
            DEADLINE.start(0)
            raise TimeLimitReached
        if url.endswith("robots.txt"):
            raise FetchError("not found", 404)
        return b"<urlset><url><loc>https://first.example.com/job/1</loc></url></urlset>"


def test_sources_after_the_time_limit_are_skipped_and_not_failed() -> None:
    fetcher = LimitedFetcher()
    try:
        step = collect(
            [sitemap_source("first"), sitemap_source("second"), sitemap_source("third")],
            set(),
            fetcher,
            date(2026, 11, 28),
        )
    finally:
        DEADLINE.stop()
    assert step.attempted == {"first"}
    assert step.failed == {}
    assert step.sources == 1
    assert not any(url.startswith("https://third.") for url in fetcher.requested)
