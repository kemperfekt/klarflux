"""Remote job boards searched with the approved role names (spike 0006, #169).

A ``portal`` source names a board and a country, such as ``himalayas:DE``. Each
run searches the board's official public API once per approved role name
(#143) for remote postings open to that country, page by page up to a cap.
The employer is the company the posting names. The posting key is the board's
own address of the posting, so the shortlist links back to the board as its
terms require; expired postings are not taken.

Early selection, privacy and robustness follow the job boards of applicant
tracking systems (ADR-0024): exclusion rules on the title apply before
storing, the posting text is kept in memory for this run's role fit only and
never stored, logs carry counts only (P8), and a failing board never fails
the run.

Supported boards: Himalayas.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime
from urllib.parse import urlencode

from pydantic import ValidationError

from klarflux import settings
from klarflux.ats_board import BoardStep, _excluded, _plain
from klarflux.career_sitemap import (
    DEFAULT_DELAY_SECONDS,
    canonical,
    exclusion_rules,
)
from klarflux.fetching import DEADLINE, Fetcher, FetchError, TimeLimitReached, UrlFetcher
from klarflux.models import (
    Posting,
    RoleNameStatus,
    Rule,
    Source,
    SourceType,
    latest_role_names,
)
from klarflux.sanitize import clean_text
from klarflux.storage import Storage

HIMALAYAS_SEARCH = "https://himalayas.app/jobs/api/search"
ADDRESS = re.compile(r"^himalayas:(?P<country>[A-Z]{2})$")
DEFAULT_MAX_PAGES = settings.REMOTE_BOARD_MAX_PAGES.default

NOTICE_FAILED = "A remote job board could not be read; the next run tries again."
NOTICE_UNSUPPORTED = "A job portal names an unknown board or country and was skipped."
NOTICE_NO_NAMES = "No approved role names yet: remote job boards are searched with them."

# Posting texts of this run, by posting key, for role fit (#105). Never stored.
TEXTS: dict[str, str] = {}


def search_url(country: str, query: str, page: int) -> str:
    parameters = {"q": query, "country": country, "sort": "recent", "page": page}
    return f"{HIMALAYAS_SEARCH}?{urlencode(parameters)}"


def _location(restrictions: object) -> str:
    if not isinstance(restrictions, list) or not restrictions:
        return "Remote (worldwide)"
    countries = [str(c) for c in restrictions if isinstance(c, str)]
    if 0 < len(countries) <= 3:
        return f"Remote ({', '.join(countries)})"
    return f"Remote ({len(countries)} countries)"


def _day(value: object) -> date | None:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return None
    try:
        return datetime.fromtimestamp(value, UTC).date()
    except (OverflowError, OSError, ValueError):
        return None


def parse_himalayas(body: bytes, today: date) -> list[tuple[Posting, str]]:
    """Open postings of one search page with their text; raises ValueError on an unexpected reply.

    ``source_id`` and ``found_on`` are filled in by the caller.
    """
    document = json.loads(body)
    jobs = document.get("jobs") if isinstance(document, dict) else None
    if not isinstance(jobs, list):
        raise ValueError("no job list in the reply")
    found: list[tuple[Posting, str]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        guid, link = job.get("guid"), job.get("applicationLink")
        title, company = job.get("title"), job.get("companyName")
        if not all(isinstance(v, str) and v.strip() for v in (guid, link, title, company)):
            continue
        expires = _day(job.get("expiryDate"))
        if expires is not None and expires < today:
            continue
        description = job.get("description")
        try:
            posting = Posting(
                posting_key=canonical(str(guid)),
                source_id="pending",
                title=clean_text(str(title)),
                employer=clean_text(str(company)),
                url=str(link).strip(),
                location=_location(job.get("locationRestrictions")),
                found_on=today,
                published_on=_day(job.get("pubDate")),
            )
        except ValidationError:
            continue
        text = _plain(description) if isinstance(description, str) else ""
        found.append((posting, text))
    return found


def approved_names(storage: Storage) -> list[str]:
    try:
        entries = storage.role_names()
    except Exception:
        return []
    latest = latest_role_names(entries).values()
    return sorted(e.name for e in latest if e.status is RoleNameStatus.APPROVED)


def collect(
    sources: Iterable[Source],
    names: Iterable[str],
    known_keys: set[str],
    fetcher: Fetcher,
    today: date,
    rules: Iterable[Rule] = (),
    max_pages: int = DEFAULT_MAX_PAGES,
) -> BoardStep:
    """Search every active remote job board with every approved role name."""
    step = BoardStep()
    exclusions = exclusion_rules(rules)
    queries = list(names)
    for source in sources:
        if source.type is not SourceType.PORTAL or DEADLINE.expired():
            continue
        step.attempted.add(source.source_id)
        match = ADDRESS.match(source.address.strip())
        if match is None:
            step.errors["portal-unsupported"] += 1
            step.failed[source.source_id] = "portal-unsupported"
            step.notices.append(NOTICE_UNSUPPORTED)
            continue
        step.sources += 1
        if not queries:
            step.notices.append(NOTICE_NO_NAMES)
            continue
        try:
            for query in queries:
                for page in range(1, max_pages + 1):
                    found = parse_himalayas(
                        fetcher.get(search_url(match["country"], query, page)), today
                    )
                    if not found:
                        break
                    for posting, text in found:
                        key = posting.posting_key
                        if key in known_keys:
                            continue
                        known_keys.add(key)
                        if _excluded(posting.title, exclusions):
                            step.skipped += 1
                            continue
                        step.postings.append(
                            posting.model_copy(update={"source_id": source.source_id})
                        )
                        if text:
                            TEXTS[key] = text
        except TimeLimitReached:
            step.attempted.discard(source.source_id)
        except (FetchError, ValueError):
            step.errors["portal-unreadable"] += 1
            step.failed[source.source_id] = "portal-unreadable"
            step.notices.append(NOTICE_FAILED)
    return step


COMPANY = re.compile(r"^https://himalayas\.app/companies/(?P<company>[^/]+)/jobs/")


def company_url(country: str, company: str, page: int) -> str:
    parameters = {"company": company, "country": country, "page": page}
    return f"{HIMALAYAS_SEARCH}?{urlencode(parameters)}"


class RemoteTexts:
    """Posting texts of remote job board postings for role fit (#105, #174).

    A text read in this run is used directly; otherwise the company's open
    postings are searched once, so later runs still classify with text.
    Texts are kept in memory only.
    """

    def __init__(self, fetcher: Fetcher, max_pages: int = DEFAULT_MAX_PAGES + 1) -> None:
        self.fetcher = fetcher
        self.max_pages = max_pages
        self._searched: set[tuple[str, str]] = set()

    def __call__(self, source: Source, url: str) -> str | None:
        return self._text(source, url, strict=False)

    def read(self, source: Source, url: str) -> str | None:
        """Like calling the reader, but a failed company search raises and is not kept (#219)."""
        return self._text(source, url, strict=True)

    def _text(self, source: Source, url: str, strict: bool) -> str | None:
        key = canonical(url)
        if key in TEXTS:
            return TEXTS[key]
        board, company = ADDRESS.match(source.address.strip()), COMPANY.match(key)
        if board is None or company is None:
            return None
        wanted = (board["country"], company["company"])
        if wanted not in self._searched:
            self._searched.add(wanted)
            try:
                self._read_company(*wanted)
            except (FetchError, ValueError):
                if strict and key not in TEXTS:
                    self._searched.discard(wanted)
                    raise
        return TEXTS.get(key)

    def _read_company(self, country: str, company: str) -> None:
        today = datetime.now(UTC).date()
        for page in range(1, self.max_pages + 1):
            found = parse_himalayas(self.fetcher.get(company_url(country, company, page)), today)
            if not found:
                return
            for posting, text in found:
                if text:
                    TEXTS.setdefault(posting.posting_key, text)


def api_fetcher(env: Mapping[str, str], delay: float = DEFAULT_DELAY_SECONDS) -> UrlFetcher:
    """A client for the Himalayas API; the API key, when set, goes to Himalayas only."""
    key = env.get("KLARFLUX_HIMALAYAS_API_KEY", "")
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    return UrlFetcher(delay_seconds=delay, headers=headers)


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    fetcher: Fetcher | None = None,
) -> BoardStep:
    """Search all active remote job boards; never fails the run."""
    delay = settings.value(env, settings.DELAY_SECONDS)
    max_pages = max(1, settings.value(env, settings.REMOTE_BOARD_MAX_PAGES))
    try:
        sources = storage.active_sources()
    except Exception:
        step = BoardStep()
        step.errors["source-register-unreadable"] += 1
        return step
    if not any(s.type is SourceType.PORTAL for s in sources):
        return BoardStep()
    try:
        rules = storage.active_rules()
    except Exception:
        rules = []
    return collect(
        sources,
        approved_names(storage),
        storage.known_posting_keys(),
        fetcher or api_fetcher(env, delay),
        today,
        rules=rules,
        max_pages=max_pages,
    )
