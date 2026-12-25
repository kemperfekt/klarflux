"""Public job boards of applicant tracking systems as a source (ADR-0024, #7).

An ``ats_board`` source names a provider and a board, such as ``ashby:example``.
Each run reads the complete posting list of every active board once through
the provider's official public job posting API, which is meant for programs.
The source's name is the employer.

Postings whose title contains a keyword of an active must-have exclusion rule
on the title are dropped before they are stored and only counted (ADR-0024,
early selection). Unlisted postings are ignored. The posting text that the
API delivers is not stored; role fit reads it again at classification time
(#105). Logs and summary carry counts only (P8). A failing board gives a
notice and never fails the run.

Supported providers: Ashby, Greenhouse and Lever (#120), Personio and Recruitee
(#308). Further providers are added as one parser each.
"""

from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ElementTree
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import quote

from pydantic import ValidationError

from klarflux import settings
from klarflux.career_sitemap import (
    MAX_POSTING_TEXT,
    canonical,
    exclusion_rules,
)
from klarflux.fetching import DEADLINE, Fetcher, FetchError, TimeLimitReached, UrlFetcher
from klarflux.locations import DEFAULT_TERMS, open_to, terms_from_env
from klarflux.models import Posting, Rule, Source, SourceType
from klarflux.rules import contains
from klarflux.sanitize import clean_text
from klarflux.storage import Storage

ASHBY_API = "https://api.ashbyhq.com/posting-api/job-board/{board}"
GREENHOUSE_API = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
LEVER_API = "https://api.lever.co/v0/postings/{board}?mode=json"
PERSONIO_API = "https://{board}.jobs.personio.de/xml?language=de"
RECRUITEE_API = "https://{board}.recruitee.com/api/offers/"
TAG = re.compile(r"<[^>]+>")
BOARD = re.compile(r"^(?P<provider>[a-z]+):(?P<board>[A-Za-z0-9._-]+)$")

NOTICE_FAILED = "A job board could not be read; the next run tries again."
NOTICE_UNSUPPORTED = "A job board names an unknown provider or board and was skipped."


@dataclass(frozen=True)
class BoardPosting:
    """One posting as a board lists it; ``text`` is used for role fit only."""

    url: str
    title: str
    location: str | None
    published_on: date | None
    text: str
    other_locations: tuple[str, ...] = ()
    """Further places the posting is open for, as Ashby and Lever list them."""


def _date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _located(value: object, workplace: str | None) -> str | None:
    """A place with the work model the board names, or ``None`` without either."""
    location = clean_text(value) if isinstance(value, str) else ""
    if workplace and workplace not in location:
        location = f"{location} ({workplace})" if location else workplace
    return location or None


def _others(values: object, workplace: str | None, first: str | None) -> tuple[str, ...]:
    """The further places of a posting, each once and without the first one."""
    found = [
        place
        for value in (values if isinstance(values, list) else [])
        if isinstance(value, str) and value.strip() and (place := _located(value, workplace))
    ]
    return tuple(place for place in dict.fromkeys(found) if place != first)


def _ashby_locations(job: Mapping[str, object]) -> tuple[str | None, tuple[str, ...]]:
    kind = job.get("workplaceType")
    workplace = str(kind) if kind in ("Remote", "Hybrid") else None
    first = _located(job.get("location"), workplace)
    listed = job.get("secondaryLocations")
    others = [
        entry.get("location")
        for entry in (listed if isinstance(listed, list) else [])
        if isinstance(entry, dict)
    ]
    return first, _others(others, workplace, first)


def parse_ashby(body: bytes) -> list[BoardPosting]:
    """Listed postings of an Ashby job board; raises ValueError on an unexpected reply."""
    document = json.loads(body)
    jobs = document.get("jobs") if isinstance(document, dict) else None
    if not isinstance(jobs, list):
        raise ValueError("no job list in the reply")
    postings: list[BoardPosting] = []
    for job in jobs:
        if not isinstance(job, dict) or job.get("isListed") is False:
            continue
        url, title = job.get("jobUrl"), job.get("title")
        if not isinstance(url, str) or not isinstance(title, str) or not title.strip():
            continue
        text = job.get("descriptionPlain")
        location, others = _ashby_locations(job)
        postings.append(
            BoardPosting(
                url=canonical(url),
                title=clean_text(title),
                location=location,
                published_on=_date(job.get("publishedAt")),
                text=clean_text(text, MAX_POSTING_TEXT) if isinstance(text, str) else "",
                other_locations=others,
            )
        )
    return postings


def _plain(markup: str) -> str:
    """Plain text of an HTML fragment, also when the fragment itself is entity-encoded."""
    text = TAG.sub(" ", html.unescape(markup))
    return clean_text(html.unescape(text), MAX_POSTING_TEXT)


def parse_greenhouse(body: bytes) -> list[BoardPosting]:
    """Postings of a Greenhouse job board; raises ValueError on an unexpected reply."""
    document = json.loads(body)
    jobs = document.get("jobs") if isinstance(document, dict) else None
    if not isinstance(jobs, list):
        raise ValueError("no job list in the reply")
    postings: list[BoardPosting] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        url, title = job.get("absolute_url"), job.get("title")
        if not isinstance(url, str) or not isinstance(title, str) or not title.strip():
            continue
        place = job.get("location")
        name = place.get("name") if isinstance(place, dict) else None
        content = job.get("content")
        postings.append(
            BoardPosting(
                url=canonical(url),
                title=clean_text(title),
                location=clean_text(name) or None if isinstance(name, str) else None,
                published_on=_date(job.get("first_published") or job.get("updated_at")),
                text=_plain(content) if isinstance(content, str) else "",
            )
        )
    return postings


def _lever_locations(job: Mapping[str, object]) -> tuple[str | None, tuple[str, ...]]:
    listed = job.get("categories")
    categories = listed if isinstance(listed, dict) else {}
    workplace = {"remote": "Remote", "hybrid": "Hybrid"}.get(str(job.get("workplaceType")))
    first = _located(categories.get("location"), workplace)
    return first, _others(categories.get("allLocations"), workplace, first)


def _lever_date(value: object) -> date | None:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return None
    try:
        return date.fromtimestamp(value / 1000)
    except (OverflowError, OSError, ValueError):
        return None


def parse_lever(body: bytes) -> list[BoardPosting]:
    """Postings of a Lever job board; raises ValueError on an unexpected reply."""
    jobs = json.loads(body)
    if not isinstance(jobs, list):
        raise ValueError("no job list in the reply")
    postings: list[BoardPosting] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        url, title = job.get("hostedUrl"), job.get("text")
        if not isinstance(url, str) or not isinstance(title, str) or not title.strip():
            continue
        parts = [job.get("descriptionPlain")]
        for entry in job.get("lists") or []:
            if isinstance(entry, dict):
                parts += [entry.get("text"), _plain(str(entry.get("content") or ""))]
        # Last, since the text is cut: benefits and legal notes, not requirements.
        parts.append(job.get("additionalPlain"))
        text = " ".join(p for p in parts if isinstance(p, str) and p.strip())
        location, others = _lever_locations(job)
        postings.append(
            BoardPosting(
                url=canonical(url),
                title=clean_text(title),
                location=location,
                published_on=_lever_date(job.get("createdAt")),
                text=clean_text(text, MAX_POSTING_TEXT),
                other_locations=others,
            )
        )
    return postings


def parse_personio(body: bytes, jobs_url: str = "") -> list[BoardPosting]:
    """Postings of a Personio XML feed; raises ValueError on an unexpected reply.

    The feed carries job IDs only; ``jobs_url`` is the board's job page address.
    """
    if b"<!DOCTYPE" in body[:2048].upper() or b"<!ENTITY" in body.upper():
        raise ValueError("document type declarations are not accepted")
    try:
        root = ElementTree.fromstring(body)
    except ElementTree.ParseError as error:
        raise ValueError("no XML feed") from error
    if root.tag != "workzag-jobs":
        raise ValueError("no Personio feed")
    postings: list[BoardPosting] = []
    for job in root.iter("position"):
        number, title = job.findtext("id"), job.findtext("name")
        if not number or not title or not title.strip():
            continue
        parts = [_plain(d.findtext("value") or "") for d in job.iter("jobDescription")]
        office = clean_text(job.findtext("office") or "") or None
        postings.append(
            BoardPosting(
                url=f"{jobs_url}{number.strip()}",
                title=clean_text(title),
                location=office,
                published_on=_date(job.findtext("createdAt")),
                text=clean_text(" ".join(p for p in parts if p), MAX_POSTING_TEXT),
            )
        )
    return postings


def parse_recruitee(body: bytes) -> list[BoardPosting]:
    """Postings of a Recruitee careers site; raises ValueError on an unexpected reply."""
    document = json.loads(body)
    offers = document.get("offers") if isinstance(document, dict) else None
    if not isinstance(offers, list):
        raise ValueError("no offer list in the reply")
    postings: list[BoardPosting] = []
    for offer in offers:
        if not isinstance(offer, dict):
            continue
        url, title = offer.get("careers_url"), offer.get("title")
        if not isinstance(url, str) or not isinstance(title, str) or not title.strip():
            continue
        parts = [offer.get("description"), offer.get("requirements")]
        text = " ".join(_plain(p) for p in parts if isinstance(p, str))
        place = offer.get("location")
        postings.append(
            BoardPosting(
                url=canonical(url),
                title=clean_text(title),
                location=clean_text(place) or None if isinstance(place, str) else None,
                published_on=_date(offer.get("published_at")),
                text=clean_text(text, MAX_POSTING_TEXT),
            )
        )
    return postings


PROVIDERS: dict[str, tuple[str, Callable[[bytes], list[BoardPosting]]]] = {
    "ashby": (ASHBY_API, parse_ashby),
    "greenhouse": (GREENHOUSE_API, parse_greenhouse),
    "lever": (LEVER_API, parse_lever),
    "personio": (PERSONIO_API, parse_personio),
    "recruitee": (RECRUITEE_API, parse_recruitee),
}


def board_url(address: str) -> tuple[str, Callable[[bytes], list[BoardPosting]]] | None:
    """API address and parser for a board address such as ``ashby:example``."""
    match = BOARD.match(address.strip())
    if not match or match["provider"] not in PROVIDERS:
        return None
    template, parser = PROVIDERS[match["provider"]]
    board = quote(match["board"])
    if match["provider"] == "personio":
        jobs = f"https://{board}.jobs.personio.de/job/"
        return template.format(board=board), lambda body: parse_personio(body, jobs)
    return template.format(board=board), parser


def read_board(fetcher: Fetcher, address: str) -> list[BoardPosting]:
    """All listed postings of a board; raises ValueError or FetchError."""
    target = board_url(address)
    if target is None:
        raise LookupError("unsupported board")
    url, parser = target
    body = fetcher.get(url)
    try:
        return parser(body)
    except (AttributeError, KeyError, TypeError) as error:
        raise ValueError("unexpected reply format") from error


@dataclass
class BoardStep:
    """Outcome of the job board step: postings plus counts and notices."""

    postings: list[Posting] = field(default_factory=list)
    sources: int = 0
    skipped: int = 0
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)
    attempted: set[str] = field(default_factory=set)
    failed: dict[str, str] = field(default_factory=dict)


def _excluded(title: str, rules: Iterable[Rule]) -> bool:
    return any(contains(title, keyword) for rule in rules for keyword in rule.keywords)


def _place(item: BoardPosting, terms: tuple[str, ...]) -> tuple[bool, str | None]:
    """Whether any place of a posting is in the candidate's region, and which one to store.

    A remote place comes first, then the order of the board.
    """
    places = [p for p in (item.location, *item.other_locations) if open_to(p, terms)]
    remote = [p for p in places if p and "remote" in p.casefold()]
    return bool(places), next(iter(remote or places), None)


def collect(
    sources: Iterable[Source],
    known_keys: set[str],
    fetcher: Fetcher,
    today: date,
    rules: Iterable[Rule] = (),
    location_terms: Iterable[str] = DEFAULT_TERMS,
) -> BoardStep:
    """Read every active job board once and keep new postings that pass early selection."""
    places = tuple(location_terms)
    step = BoardStep()
    exclusions = exclusion_rules(rules)
    for source in sources:
        if source.type is not SourceType.ATS_BOARD or source.name is None:
            continue
        if DEADLINE.expired():
            continue
        step.sources += 1
        step.attempted.add(source.source_id)
        try:
            listed = read_board(fetcher, source.address)
        except TimeLimitReached:
            step.sources -= 1
            step.attempted.discard(source.source_id)
            continue
        except LookupError:
            step.errors["ats-board-unsupported"] += 1
            step.failed[source.source_id] = "ats-board-unsupported"
            step.notices.append(NOTICE_UNSUPPORTED)
            continue
        except (FetchError, ValueError):
            step.errors["ats-board-unreadable"] += 1
            step.failed[source.source_id] = "ats-board-unreadable"
            step.notices.append(NOTICE_FAILED)
            continue
        for item in listed:
            if item.url in known_keys:
                continue
            within, location = _place(item, places)
            if _excluded(item.title, exclusions) or not within:
                step.skipped += 1
                continue
            try:
                posting = Posting(
                    posting_key=item.url,
                    source_id=source.source_id,
                    title=item.title,
                    employer=source.name,
                    url=item.url,
                    location=location,
                    found_on=today,
                    published_on=item.published_on,
                )
            except ValidationError:
                step.errors["ats-board-invalid-posting"] += 1
                continue
            known_keys.add(item.url)
            step.postings.append(posting)
    return step


class BoardTexts:
    """Posting texts of job board postings for role fit (#105); one request per board."""

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher
        self._boards: dict[str, dict[str, str]] = {}

    def __call__(self, source: Source, url: str) -> str | None:
        try:
            return self.read(source, url)
        except (LookupError, FetchError, ValueError):
            self._boards[source.address] = {}
            return None

    def read(self, source: Source, url: str) -> str | None:
        """Like calling the reader, but a failed board read raises and is not kept (#219)."""
        if source.address not in self._boards:
            listed = read_board(self.fetcher, source.address)
            self._boards[source.address] = {p.url: p.text for p in listed if p.text}
        return self._boards[source.address].get(canonical(url))


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    fetcher: Fetcher | None = None,
) -> BoardStep:
    """Collect postings from all active job boards; never fails the run."""
    delay = settings.value(env, settings.DELAY_SECONDS)
    try:
        sources = storage.active_sources()
    except Exception:
        step = BoardStep()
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
        rules=rules,
        location_terms=terms_from_env(env),
    )
