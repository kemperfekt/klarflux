"""Early selection by location for job boards (#172).

A job board of an applicant tracking system lists all of an employer's
postings, worldwide. A posting is kept when its location is empty or only
generic ("Remote", "Hybrid"), or names a place the candidate can work from:
by default Germany, the DACH region, Europe, EMEA, worldwide, or a major German
city. Further terms come from ``KLARFLUX_BOARD_LOCATION_TERMS``. Everything
else, such as "Remote, United States" or "Bangalore, India", is outside.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

DEFAULT_TERMS = (
    "germany",
    "deutschland",
    "dach",
    "europe",
    "european union",
    "eu",
    "emea",
    "worldwide",
    "global",
    "anywhere",
    "berlin",
    "hamburg",
    "munich",
    "münchen",
    "muenchen",
    "cologne",
    "köln",
    "koeln",
    "frankfurt",
    "stuttgart",
    "düsseldorf",
    "dusseldorf",
    "duesseldorf",
    "leipzig",
    "dresden",
    "hanover",
    "hannover",
    "nuremberg",
    "nürnberg",
    "nuernberg",
    "karlsruhe",
    "mannheim",
    "bonn",
)
GENERIC = frozenset(
    {"remote", "hybrid", "onsite", "on", "site", "office", "home", "flexible", "or", "and", "of"}
)
WORD = re.compile(r"[^\W\d_]+")


def _words(text: str) -> list[str]:
    return WORD.findall(text.casefold())


def terms_from_env(env: Mapping[str, str]) -> tuple[str, ...]:
    """Default terms plus those in ``KLARFLUX_BOARD_LOCATION_TERMS``."""
    extra = env.get("KLARFLUX_BOARD_LOCATION_TERMS", "")
    added = tuple(t.strip().casefold() for t in extra.split(",") if t.strip())
    return DEFAULT_TERMS + added


def open_to(location: str | None, terms: Iterable[str] = DEFAULT_TERMS) -> bool:
    """Whether a posting's location lies in the candidate's region or is unknown."""
    words = _words(location or "")
    if not words or all(w in GENERIC for w in words):
        return True
    padded = f" {' '.join(words)} "
    return any(f" {' '.join(_words(term))} " in padded for term in terms if _words(term))
