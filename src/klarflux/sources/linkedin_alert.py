"""Parser for LinkedIn job alert e-mails.

Each posting in an alert is a block of links to ``/jobs/view/<id>``: the
first text inside such a link is the job title, the next text is
"employer · location" (the location may be missing). Other lines in the block (for example
names of contacts in the candidate's network) are ignored on purpose: no
third-party contact data is extracted (ADR-0016).

Every job link also carries the ID of the saved search (the alert) that sent
the message, as ``savedSearchId=<id>`` or ``ssid_<id>``; ``alert_of`` reads it
together with the alert's label as stated in the message (#195).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser

from klarflux.models import ALERT_LABEL_MAX, Posting
from klarflux.sanitize import clean_text

SENDER = "jobalerts-noreply@linkedin.com"
JOB_LINK = re.compile(r"/jobs/view/(\d+)")
META_SEPARATOR = " · "
ALERT_ID = re.compile(r"(?:[?&]savedSearchId=|_ssid_)(\d+)")
# Headings that introduce the alert's search text: confirmation and digest
HEADINGS = ("Ihre Jobbenachrichtigung wurde erstellt:", "Ihre Jobbenachrichtigung für")
DIGEST_PLACE = re.compile(r"\bin (.+?) passen zu Ihren Einstellungen")
INVISIBLE = "͏"  # padding character in LinkedIn's preheader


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


class _AlertRefHTMLParser(HTMLParser):
    """Collects the alert IDs in job links and every visible text, in order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.alert_ids: set[str] = set()
        self.texts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get("href") or ""
        if tag == "a" and JOB_LINK.search(href):
            self.alert_ids.update(ALERT_ID.findall(href))

    def handle_data(self, data: str) -> None:
        text = " ".join(data.replace(INVISIBLE, " ").split())
        if text:
            self.texts.append(text)


def alert_of(html: str) -> tuple[str | None, str | None]:
    """The alert's ID and its label as stated in the message (#195).

    The ID is ``None`` unless the job links carry exactly one alert ID. The
    label is the search text followed by "in <place>" where the message names
    the place, at most ``ALERT_LABEL_MAX`` characters with the place kept and
    the search text shortened; ``None`` when the message has no recognisable
    heading.
    """
    parser = _AlertRefHTMLParser()
    parser.feed(html)
    parser.close()
    alert_id = next(iter(parser.alert_ids)) if len(parser.alert_ids) == 1 else None
    return alert_id, _label(parser.texts)


def _label(texts: list[str]) -> str | None:
    start = next((i for i, text in enumerate(texts) if text in HEADINGS), None)
    if start is None or start + 1 >= len(texts):
        return None
    search = texts[start + 1]
    rest = texts[start + 2 : start + 4]
    place = None
    if len(rest) == 2 and rest[0] == "in":
        place = rest[1]  # confirmation: "<search>" "in" "<place>"
    elif rest and (match := DIGEST_PLACE.search(rest[0])):
        place = match.group(1)  # digest: "10 neue Stellenangebote in <place> passen …"
    if place is None:
        return clean_text(search, ALERT_LABEL_MAX)
    suffix = f" in {clean_text(place, ALERT_LABEL_MAX // 2)}"
    return clean_text(search, ALERT_LABEL_MAX - len(suffix)) + suffix
