"""Career sitemaps as a source of postings (ADR-0023, #104).

An employer's career sitemap lists every open posting and is meant for
programs. Each run reads the sitemap of every active ``career_sitemap``
source once; for each posting not yet stored, it fetches the employer's page
once and takes title and location from it. The source's name is the
employer. The posting text is not stored.

A source may carry a path pattern (#113): only sitemap entries whose path
matches it count as postings, so sitemaps of whole websites can be used.
Entries whose address contains a keyword of an active must-have exclusion
rule on the title are dropped before their page is fetched (ADR-0024, early
selection) and only counted. Title and location come from schema.org
``JobPosting`` data where a page carries it, otherwise from the page head.

Role fit reads the posting text of these pages at classification time (#105):
``TextReader`` fetches a page again, takes the ``description`` of its
``JobPosting`` data and shortens it. The text is passed to the model only;
it is neither stored nor logged.

Access is fair: requests identify Klarflux, respect robots.txt, stay on the
sitemap's host, are spaced, and are capped per run, so a large first load
spreads over several days. Logs and summary carry counts only (P8). A blocked
or failing source gives a notice and never fails the run.
"""

from __future__ import annotations

import html as html_lib
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from fnmatch import fnmatchcase
from html.parser import HTMLParser
from typing import Protocol
from urllib.parse import parse_qsl, unquote, urlencode, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

from pydantic import ValidationError

from klarflux.models import (
    Posting,
    Rule,
    RuleMatch,
    RuleStatus,
    RuleStrength,
    RuleTarget,
    Source,
    SourceType,
)
from klarflux.rules import contains
from klarflux.sanitize import clean_text
from klarflux.storage import Storage

USER_AGENT = "Klarflux/1.0 (personal job search; respects robots.txt)"
MAX_BYTES = 5_000_000
MAX_CHILD_SITEMAPS = 10
DEFAULT_MAX_PAGES = 50
DEFAULT_DELAY_SECONDS = 1.0
MAX_POSTING_TEXT = 4000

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
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.delay_seconds = delay_seconds
        self.sleep = sleep
        self.headers = {"User-Agent": USER_AGENT, **(headers or {})}
        self._used = False

    def get(self, url: str) -> bytes:
        if urlsplit(url).scheme != "https":
            raise FetchError("only https is fetched")
        if self._used:
            self.sleep(self.delay_seconds)
        self._used = True
        request = urllib.request.Request(url, headers=self.headers)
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


TRACKING = re.compile(
    r"^(utm(_.*)?|gclid|fbclid|mc_cid|mc_eid|gh_src|lever-source|lever-origin)$", re.IGNORECASE
)


def canonical(url: str) -> str:
    """The posting key: the page address without fragment and tracking parameters.

    Other query parameters stay, sorted, because some sites identify a posting
    only by a parameter (#115).
    """
    parts = urlsplit(url.strip())
    query = sorted(
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not TRACKING.match(key)
    )
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, urlencode(query), ""))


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
        self.json_ld: list[str] = []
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
        elif tag == "script" and (values.get("type") or "").lower() == "application/ld+json":
            self._in = "script"
            self.json_ld.append("")

    def handle_endtag(self, tag: str) -> None:
        if tag == self._in:
            self._in = None

    def handle_data(self, data: str) -> None:
        if self._in == "title":
            self.title += data
        elif self._in == "h1":
            self.h1 += data
        elif self._in == "script":
            self.json_ld[-1] += data


LOCATION = re.compile(r"Standort:\s*([^✓|\n]+)")


def _clean(value: object) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def _job_postings(node: object) -> Iterable[dict[str, object]]:
    """Every object of type JobPosting in a JSON-LD document, also inside @graph."""
    if isinstance(node, list):
        for item in node:
            yield from _job_postings(item)
    elif isinstance(node, dict):
        kind = node.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        if "JobPosting" in kinds:
            yield node
        yield from _job_postings(node.get("@graph"))


def _locality(job: dict[str, object]) -> str:
    places = job.get("jobLocation")
    localities: list[str] = []
    for place in places if isinstance(places, list) else [places]:
        address = place.get("address") if isinstance(place, dict) else None
        name = _clean(address.get("addressLocality")) if isinstance(address, dict) else ""
        if name and name not in localities:
            localities.append(name)
    return ", ".join(localities)


def _structured(blocks: Iterable[str]) -> tuple[str, str]:
    """Title and location from the first JobPosting in the page's JSON-LD, if any."""
    for block in blocks:
        try:
            document = json.loads(block)
        except ValueError:
            continue
        for job in _job_postings(document):
            title = _clean(job.get("title"))
            if title:
                return title, _locality(job)
    return "", ""


class _TextParser(HTMLParser):
    """Collects the visible text of an HTML fragment, one space between elements."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def _plain(fragment: str) -> str:
    parser = _TextParser()
    parser.feed(html_lib.unescape(fragment))
    parser.close()
    return "".join(parser.parts)


def posting_text(html: str) -> str:
    """The posting text from the page's JobPosting data, plain and shortened; '' if none."""
    parser = _PageParser()
    parser.feed(html)
    for block in parser.json_ld:
        try:
            document = json.loads(block)
        except ValueError:
            continue
        for job in _job_postings(document):
            description = job.get("description")
            if isinstance(description, str):
                text = clean_text(_plain(description), MAX_POSTING_TEXT)
                if text:
                    return text
    return ""


def parse_page(html: str) -> tuple[str, str | None]:
    """Title and location of a posting page; raises ValueError without a title."""
    parser = _PageParser()
    parser.feed(html)
    title, location = _structured(parser.json_ld)
    if not title:
        title = " ".join((parser.og_title or parser.h1 or parser.title).split())
    if not title:
        raise ValueError("no title on the page")
    if not location:
        match = LOCATION.search(parser.description)
        location = " ".join(match.group(1).split()) if match else ""
    return title, location or None


def slug_words(address: str) -> str:
    """The words of a page address, for early selection before the page is fetched."""
    path = unquote(urlsplit(address).path)
    return " ".join(re.split(r"[/\-_.]+", path)).strip()


def exclusion_rules(rules: Iterable[Rule]) -> list[Rule]:
    """Active must-have exclusion rules on the title: the only rules applied to addresses."""
    return [
        rule
        for rule in rules
        if rule.status is RuleStatus.ACTIVE
        and rule.strength is RuleStrength.MUST_HAVE
        and rule.match is RuleMatch.EXCLUDE
        and rule.target is RuleTarget.TITLE
    ]


def excluded(address: str, rules: Iterable[Rule]) -> bool:
    words = slug_words(address)
    return any(contains(words, keyword) for rule in rules for keyword in rule.keywords)


@dataclass
class SitemapStep:
    """Outcome of the career sitemap step: postings plus counts and notices."""

    postings: list[Posting] = field(default_factory=list)
    sources: int = 0
    pages_fetched: int = 0
    pages_skipped: int = 0
    pending: int = 0
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)
    attempted: set[str] = field(default_factory=set)
    failed: dict[str, str] = field(default_factory=dict)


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


class TextReader:
    """Reads posting texts of career sitemap pages for role fit (#105).

    Respects robots.txt per host and returns ``None`` when a page is blocked,
    fails or carries no posting text. Nothing is kept beyond the call.
    """

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher
        self._robots: dict[str, RobotFileParser] = {}

    def __call__(self, url: str) -> str | None:
        try:
            return self.read(url)
        except FetchError:
            return None

    def read(self, url: str) -> str | None:
        """Like calling the reader, but a failed request raises ``FetchError`` (#219)."""
        host = urlsplit(url).netloc.lower()
        if host not in self._robots:
            self._robots[host] = _robots(self.fetcher, url)
        if not self._robots[host].can_fetch(USER_AGENT, url):
            return None
        page = self.fetcher.get(url).decode("utf-8", "replace")
        return posting_text(page) or None


def _page_addresses(
    fetcher: Fetcher, address: str, robots: RobotFileParser, pattern: str | None = None
) -> list[str]:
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
        parts = urlsplit(key)
        if pattern and not fnmatchcase(parts.path, pattern):
            continue
        if parts.netloc == host and key not in seen and robots.can_fetch(USER_AGENT, key):
            seen.add(key)
            result.append(key)
    return result


def collect(
    sources: Iterable[Source],
    known_keys: set[str],
    fetcher: Fetcher,
    today: date,
    max_pages: int = DEFAULT_MAX_PAGES,
    rules: Iterable[Rule] = (),
) -> SitemapStep:
    """Read every career sitemap and fetch new posting pages up to the cap."""
    step = SitemapStep()
    budget = max_pages
    exclusions = exclusion_rules(rules)
    for source in sources:
        if source.type is not SourceType.CAREER_SITEMAP or source.name is None:
            continue
        step.sources += 1
        step.attempted.add(source.source_id)
        robots = _robots(fetcher, source.address)
        if not robots.can_fetch(USER_AGENT, source.address):
            step.errors["sitemap-blocked"] += 1
            step.failed[source.source_id] = "sitemap-blocked"
            step.notices.append(NOTICE_BLOCKED)
            continue
        try:
            addresses = _page_addresses(fetcher, source.address, robots, source.path_pattern)
        except (FetchError, ValueError, ElementTree.ParseError):
            step.errors["sitemap-unreadable"] += 1
            step.failed[source.source_id] = "sitemap-unreadable"
            step.notices.append(NOTICE_FAILED)
            continue
        new = [a for a in addresses if a not in known_keys]
        kept = [a for a in new if not excluded(a, exclusions)]
        step.pages_skipped += len(new) - len(kept)
        for address in kept:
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
    try:
        rules = storage.active_rules()
    except Exception:
        rules = []
    return collect(
        sources,
        storage.known_posting_keys(),
        fetcher or UrlFetcher(delay_seconds=delay),
        today,
        max_pages=max(0, max_pages),
        rules=rules,
    )
