"""Career sitemaps as a source of postings (ADR-0023, #104).

An employer's career sitemap lists every open posting and is meant for
programs. Each run reads the sitemap of every active ``career_sitemap``
source once; for each posting not yet stored, it fetches the employer's page
once and takes title and location from it. The source's name is the
employer. The posting text is not stored.

Access is fair: requests identify Klarflux, respect robots.txt, stay on the
sitemap's host, are spaced, and are capped per run, so a large first load
spreads over several days. Logs and summary carry counts only (P8). A blocked
or failing source gives a notice and never fails the run.
"""

from __future__ import annotations

import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from typing import Protocol
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

from pydantic import ValidationError

from klarflux.models import Posting, Source, SourceType
from klarflux.storage import Storage

USER_AGENT = "Klarflux/1.0 (personal job search; respects robots.txt)"
MAX_BYTES = 5_000_000
MAX_CHILD_SITEMAPS = 10
DEFAULT_MAX_PAGES = 50
DEFAULT_DELAY_SECONDS = 1.0

NOTICE_CAP = "Not every new posting of the career sitemaps was fetched; the next run continues."
NOTICE_BLOCKED = "A career sitemap is blocked by robots.txt and was skipped."
NOTICE_FAILED = "A career sitemap could not be read; the next run tries again."
NOTICE_PAGES_FAILED = "Some posting pages could not be read; the next run tries again."


class FetchError(Exception):
    """A request failed; ``status`` is the HTTP status where there was one."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class Fetcher(Protocol):
    def get(self, url: str) -> bytes: ...


class UrlFetcher:
    """Plain HTTPS client: identifies Klarflux, limits size and spaces requests."""

    def __init__(
        self,
        delay_seconds: float = DEFAULT_DELAY_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.delay_seconds = delay_seconds
        self.sleep = sleep
        self._used = False

    def get(self, url: str) -> bytes:
        if urlsplit(url).scheme != "https":
            raise FetchError("only https is fetched")
        if self._used:
            self.sleep(self.delay_seconds)
        self._used = True
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                body: bytes = response.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as error:
            raise FetchError("request failed", error.code) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise FetchError("request failed") from None
        if len(body) > MAX_BYTES:
            raise FetchError("response too large")
        return body


def canonical(url: str) -> str:
    """The posting key: the page address without query and fragment."""
    parts = urlsplit(url.strip())
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, "", ""))


def parse_sitemap(xml: bytes) -> tuple[list[str], list[str]]:
    """Return (page addresses, child sitemap addresses); entity declarations are refused."""
    head = xml[:2048].upper()
    if b"<!DOCTYPE" in head or b"<!ENTITY" in xml.upper():
        raise ValueError("sitemaps with declarations are not read")
    root = ElementTree.fromstring(xml)
    locs = [el.text.strip() for el in root.iter() if el.tag.endswith("loc") and el.text]
    if root.tag.endswith("sitemapindex"):
        return [], locs
    return locs, []


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.og_title = ""
        self.description = ""
        self.h1 = ""
        self._in: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k: v or "" for k, v in attrs}
        if tag == "meta":
            key = values.get("property") or values.get("name")
            if key == "og:title":
                self.og_title = values.get("content", "")
            elif key == "description":
                self.description = values.get("content", "")
        elif tag in ("title", "h1") and not getattr(self, tag):
            self._in = tag

    def handle_endtag(self, tag: str) -> None:
        if tag == self._in:
            self._in = None

    def handle_data(self, data: str) -> None:
        if self._in == "title":
            self.title += data
        elif self._in == "h1":
            self.h1 += data


LOCATION = re.compile(r"Standort:\s*([^✓|\n]+)")


def parse_page(html: str) -> tuple[str, str | None]:
    """Title and location of a posting page; raises ValueError without a title."""
    parser = _PageParser()
    parser.feed(html)
    title = " ".join((parser.og_title or parser.h1 or parser.title).split())
    if not title:
        raise ValueError("no title on the page")
    match = LOCATION.search(parser.description)
    location = " ".join(match.group(1).split()) if match else None
    return title, location or None


@dataclass
class SitemapStep:
    """Outcome of the career sitemap step: postings plus counts and notices."""

    postings: list[Posting] = field(default_factory=list)
    sources: int = 0
    pages_fetched: int = 0
    pending: int = 0
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


def _robots(fetcher: Fetcher, url: str) -> RobotFileParser:
    parts = urlsplit(url)
    robots = RobotFileParser()
    try:
        text = fetcher.get(urlunsplit((parts.scheme, parts.netloc, "/robots.txt", "", "")))
    except FetchError as error:
        missing = error.status is not None and 400 <= error.status < 500
        robots.parse(["User-agent: *", "Allow: /" if missing else "Disallow: /"])
        return robots
    robots.parse(text.decode("utf-8", "replace").splitlines())
    return robots


def _page_addresses(fetcher: Fetcher, address: str, robots: RobotFileParser) -> list[str]:
    host = urlsplit(address).netloc.lower()
    pages, children = parse_sitemap(fetcher.get(address))
    for child in children[:MAX_CHILD_SITEMAPS]:
        if urlsplit(child).netloc.lower() == host and robots.can_fetch(USER_AGENT, child):
            more, _ = parse_sitemap(fetcher.get(child))
            pages.extend(more)
    seen: set[str] = set()
    result: list[str] = []
    for page in pages:
        key = canonical(urljoin(address, page))
        if urlsplit(key).netloc == host and key not in seen and robots.can_fetch(USER_AGENT, key):
            seen.add(key)
            result.append(key)
    return result


def collect(
    sources: Iterable[Source],
    known_keys: set[str],
    fetcher: Fetcher,
    today: date,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> SitemapStep:
    """Read every career sitemap and fetch new posting pages up to the cap."""
    step = SitemapStep()
    budget = max_pages
    for source in sources:
        if source.type is not SourceType.CAREER_SITEMAP or source.name is None:
            continue
        step.sources += 1
        robots = _robots(fetcher, source.address)
        if not robots.can_fetch(USER_AGENT, source.address):
            step.errors["sitemap-blocked"] += 1
            step.notices.append(NOTICE_BLOCKED)
            continue
        try:
            addresses = _page_addresses(fetcher, source.address, robots)
        except (FetchError, ValueError, ElementTree.ParseError):
            step.errors["sitemap-unreadable"] += 1
            step.notices.append(NOTICE_FAILED)
            continue
        new = [a for a in addresses if a not in known_keys]
        for address in new:
            if budget <= 0:
                step.pending += 1
                continue
            budget -= 1
            try:
                html = fetcher.get(address).decode("utf-8", "replace")
                step.pages_fetched += 1
                title, location = parse_page(html)
                posting = Posting(
                    posting_key=address,
                    source_id=source.source_id,
                    title=title,
                    employer=source.name,
                    url=address,
                    location=location,
                    found_on=today,
                )
            except (FetchError, ValueError, ValidationError):
                step.errors["posting-page-unreadable"] += 1
                continue
            known_keys.add(address)
            step.postings.append(posting)
    if step.pending:
        step.notices.append(NOTICE_CAP)
    if step.errors["posting-page-unreadable"]:
        step.notices.append(NOTICE_PAGES_FAILED)
    return step


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    fetcher: Fetcher | None = None,
) -> SitemapStep:
    """Collect postings from all active career sitemaps; never fails the run."""
    try:
        max_pages = int(env.get("KLARFLUX_SITEMAP_MAX_PAGES", DEFAULT_MAX_PAGES))
        delay = float(env.get("KLARFLUX_SITEMAP_DELAY_SECONDS", DEFAULT_DELAY_SECONDS))
    except ValueError:
        max_pages, delay = DEFAULT_MAX_PAGES, DEFAULT_DELAY_SECONDS
    try:
        sources = storage.active_sources()
    except Exception:
        step = SitemapStep()
        step.errors["source-register-unreadable"] += 1
        return step
    return collect(
        sources,
        storage.known_posting_keys(),
        fetcher or UrlFetcher(delay_seconds=delay),
        today,
        max_pages=max(0, max_pages),
    )
