"""Parser for alert e-mails of the job search of the Bundesagentur für Arbeit (#164).

A saved search ("Stellensuche") sends new matches as one HTML message. Each
posting is a card: a heading with a link to ``/jobsuche/jobdetail/<reference>``
whose text is a running number and the job title, then a paragraph with the
employer, then a row of facts where the location follows a pin symbol, for
example ``Musterstadt (16 km)``. The distance to the search location is
dropped. Only the e-mail is read; no page of the job search is fetched
(spike 0005).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser

from klarflux.models import Posting

SENDER = "jobsuche@arbeitsagentur.de"
JOB_LINK = re.compile(r"/jobsuche/jobdetail/([A-Za-z0-9-]+)")
NUMBER = re.compile(r"^\d+\.$")
DISTANCE = re.compile(r"\s*\(\d+(?:[.,]\d+)?\s*km\)\s*$")
PIN = "\U0001f4cd"


class AlertParseError(Exception):
    """The message is not a job search alert this parser understands."""


def canonical_url(reference: str) -> str:
    """The posting key: the job detail link without parameters."""
    return f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{reference}"


@dataclass
class _Job:
    reference: str
    title: str | None = None
    employer: str | None = None
    location: str | None = None


class _AlertHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.jobs: list[_Job] = []
        self._in_heading = False
        self._heading_link: str | None = None
        self._title_parts: list[str] = []
        self._in_paragraph = False
        self._after_pin = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "h2":
            self._in_heading = True
        elif tag == "a" and self._in_heading:
            match = JOB_LINK.search(dict(attrs).get("href") or "")
            self._heading_link = match.group(1) if match else None
            self._title_parts = []
        elif tag == "p":
            self._in_paragraph = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._in_heading and self._heading_link:
            title = " ".join(self._title_parts).strip()
            if title and all(j.reference != self._heading_link for j in self.jobs):
                self.jobs.append(_Job(reference=self._heading_link, title=title))
            self._heading_link = None
        elif tag == "h2":
            self._in_heading = False
        elif tag == "p":
            self._in_paragraph = False

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if not text:
            return
        if self._in_heading and self._heading_link:
            if not NUMBER.match(text):
                self._title_parts.append(text)
            return
        if not self.jobs:
            return
        job = self.jobs[-1]
        if self._in_paragraph and job.employer is None:
            job.employer = text
        elif text == PIN:
            self._after_pin = True
        elif self._after_pin:
            self._after_pin = False
            if job.location is None:
                job.location = DISTANCE.sub("", text) or None


def parse(html: str, *, source_id: str, found_on: date) -> list[Posting]:
    """Return the postings in one alert, in the order they appear."""
    parser = _AlertHTMLParser()
    parser.feed(html)
    parser.close()
    postings = []
    for job in parser.jobs:
        if job.title is None or job.employer is None:
            continue
        url = canonical_url(job.reference)
        postings.append(
            Posting(
                posting_key=url,
                source_id=source_id,
                title=job.title,
                employer=job.employer,
                url=url,
                location=job.location,
                found_on=found_on,
            )
        )
    if not postings:
        raise AlertParseError("no postings found")
    return postings
