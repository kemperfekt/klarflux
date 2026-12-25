"""The HTTPS client for every source fetch, with its run-wide time limit (#231).

Every request identifies Klarflux, uses https only, limits the response size
and is spaced from the previous one. Redirects are checked like a direct
request (spike 0009, S4): a redirect to http or to another host is refused,
and headers that carry an API key never go along to a redirected address.

All fetches of one run share one total time limit (spike 0009, S7). Once it is
reached, every further request raises ``TimeLimitReached`` without touching
the network, and the collecting steps skip their remaining sources; the run
reports this as a notice and ends normally.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from http.client import HTTPException, HTTPMessage
from typing import IO, Protocol
from urllib.parse import urlsplit

USER_AGENT = "Klarflux/1.0 (personal job search; respects robots.txt)"
MAX_BYTES = 5_000_000
REQUEST_TIMEOUT_SECONDS = 20
UNREDIRECTED = frozenset({"authorization"})
"""Headers that are sent to the address asked for only, never to a redirect target."""

NOTICE_TIME_LIMIT = (
    "The time limit for fetching was reached; the remaining sources were skipped "
    "and the next run continues."
)


class FetchError(Exception):
    """A request failed; ``status`` is the HTTP status where there was one."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class TimeLimitReached(FetchError):
    """The run's total time for fetching is used up; no request was made."""

    def __init__(self) -> None:
        super().__init__("time limit for fetching reached")


class Fetcher(Protocol):
    def get(self, url: str) -> bytes: ...


class Deadline:
    """The run-wide time limit for fetching; unlimited until ``start`` is called."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self._ends: float | None = None
        self.reached = False

    def start(self, minutes: float, clock: Callable[[], float] | None = None) -> None:
        """Begin a new run's limit; ``minutes`` <= 0 means no fetch is made."""
        if clock is not None:
            self.clock = clock
        self._ends = self.clock() + minutes * 60
        self.reached = False

    def stop(self) -> None:
        self._ends = None
        self.reached = False

    def expired(self) -> bool:
        """True once the limit is reached; remembers it for the run's notice."""
        if self._ends is not None and self.clock() >= self._ends:
            self.reached = True
        return self.reached


DEADLINE = Deadline()
"""Shared by every fetcher of the process; ``klarflux.run`` starts it per run."""


def same_site(first: str, second: str) -> bool:
    """Same host, where a leading ``www.`` does not count (example.com = www.example.com)."""

    def host(url: str) -> str:
        name = (urlsplit(url).hostname or "").lower()
        return name.removeprefix("www.")

    return bool(host(first)) and host(first) == host(second)


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to https on the same site; refuses it otherwise."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        if urlsplit(newurl).scheme != "https" or not same_site(req.full_url, newurl):
            raise FetchError("redirect refused", code)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(_CheckedRedirects())


class UrlFetcher:
    """Plain HTTPS client: identifies Klarflux, limits size and time, spaces requests."""

    def __init__(
        self,
        delay_seconds: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
        headers: Mapping[str, str] | None = None,
        deadline: Deadline = DEADLINE,
    ) -> None:
        self.delay_seconds = delay_seconds
        self.sleep = sleep
        self.headers = {"User-Agent": USER_AGENT, **(headers or {})}
        self.deadline = deadline
        self._used = False

    def request(self, url: str) -> urllib.request.Request:
        """The request for ``url``; API key headers are not carried over to a redirect."""
        request = urllib.request.Request(url)
        for name, value in self.headers.items():
            if name.lower() in UNREDIRECTED:
                request.add_unredirected_header(name, value)
            else:
                request.add_header(name, value)
        return request

    def get(self, url: str) -> bytes:
        if urlsplit(url).scheme != "https":
            raise FetchError("only https is fetched")
        if self.deadline.expired():
            raise TimeLimitReached
        if self._used:
            self.sleep(self.delay_seconds)
        self._used = True
        try:
            with OPENER.open(self.request(url), timeout=REQUEST_TIMEOUT_SECONDS) as response:
                body: bytes = response.read(MAX_BYTES + 1)
        except FetchError:
            raise
        except urllib.error.HTTPError as error:
            raise FetchError("request failed", error.code) from None
        except (OSError, HTTPException, ValueError):  # URLError and TimeoutError are OSErrors
            raise FetchError("request failed") from None
        if len(body) > MAX_BYTES:
            raise FetchError("response too large")
        return body
