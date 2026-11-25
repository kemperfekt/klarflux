"""Parser for LinkedIn job alert e-mails.

Each posting in an alert is a block of links to ``/jobs/view/<id>``: the
first text inside such a link is the job title, the next text is
"employer · location" (the location may be missing). Other lines in the block (for example
names of contacts in the candidate's network) are ignored on purpose: no
third-party contact data is extracted (ADR-0016).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser

from klarflux.models import Posting

SENDER = "jobalerts-noreply@linkedin.com"
JOB_LINK = re.compile(r"/jobs/view/(\d+)")
META_SEPARATOR = " · "


class AlertParseError(Exception):
    """The message is not a LinkedIn job alert this parser understands."""


def canonical_url(job_id: str) -> str:
    """The posting key: the job's link without tracking parameters."""
    return f"https://www.linkedin.com/jobs/view/{job_id}"


@dataclass
class _Job:
    title: str | None = None
    meta: str | None = None


class _AlertHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.jobs: dict[str, _Job] = {}
        self._anchors: list[str | None] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        match = JOB_LINK.search(dict(attrs).get("href") or "")
        self._anchors.append(match.group(1) if match else None)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._anchors:
            self._anchors.pop()

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        job_id = next((a for a in reversed(self._anchors) if a is not None), None)
        if not text or job_id is None:
            return
        job = self.jobs.setdefault(job_id, _Job())
        if job.title is None:
            job.title = text
        elif job.meta is None:
            job.meta = text


def parse(html: str, *, source_id: str, found_on: date) -> list[Posting]:
    """Return the postings in one alert, in the order they appear."""
    parser = _AlertHTMLParser()
    parser.feed(html)
    parser.close()
    postings = []
    for job_id, job in parser.jobs.items():
        if job.title is None or job.meta is None:
            continue
        employer, _, location = job.meta.partition(META_SEPARATOR)
        url = canonical_url(job_id)
        postings.append(
            Posting(
                posting_key=url,
                source_id=source_id,
                title=job.title,
                employer=employer.strip(),
                url=url,
                location=location.strip() or None,
                found_on=found_on,
            )
        )
    if not postings:
        raise AlertParseError("no postings found")
    return postings
