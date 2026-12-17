"""Find an alert posting on its employer's public job board (#216, H15).

LinkedIn and BA alert e-mails carry no posting text, and their pages are never
read (vision non-goal; BA terms of use). Many employers publish the same posting
through an applicant tracking system with a public board API (ADR-0024). This
module looks for it there, deterministically and without a model call (P4):

- Board candidates come from the employer name only: lower case, legal forms
  such as GmbH, AG, SE or Inc. removed, words joined with nothing or a hyphen,
  tried against the Ashby, Greenhouse, Lever, Personio and Recruitee board APIs.
  A board that answers with at least one posting is the employer's board for the
  rest of the run.
- A posting matches when exactly one board posting has the same normalised
  title: lower case, gender markers such as "(m/w/d)" and punctuation removed.

Nothing of the content is logged (P8).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from klarflux.ats_board import BoardPosting, read_board
from klarflux.fetching import Fetcher, FetchError, TimeLimitReached
from klarflux.models import AlertLookup, LookupResult, Posting

PROVIDERS = ("greenhouse", "ashby", "lever", "personio", "recruitee")
LEGAL_FORMS = frozenset(
    {
        *("gmbh", "ggmbh", "mbh", "ag", "se", "kg", "kgaa", "ug", "haftungsbeschraenkt"),
        *("co", "ohg", "gbr", "ev", "inc", "ltd", "llc", "llp", "corp", "corporation"),
        *("limited", "plc", "bv", "nv", "sa", "sas", "sarl", "srl", "spa", "ab", "oy"),
        *("as", "aps"),
    }
)
"""Words dropped from the end of an employer name; ``co`` covers "GmbH & Co. KG"."""
GENDER = re.compile(
    r"\(\s*(?:[mwfdxi*]|div|divers)(?:\s*[/|,]\s*(?:[mwfdxi*]|div|divers))+\s*\)"
    r"|\b[mwfd](?:\s*/\s*[mwfdx])+\b"
    r"|\(\s*(?:all genders?|alle geschlechter|gn\*?|\*)\s*\)",
)
WORD = re.compile(r"[a-z0-9]+")
RETRY_LATER = frozenset({401, 403, 408, 429})
"""Client errors that say nothing about whether the board exists."""
BA_SOURCE = "ba-jobsuche-alerts"


class Unreachable(Exception):
    """A board API did not answer clearly; the posting is looked up in a later run."""


def _ascii(text: str) -> str:
    text = text.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    text = text.replace("ß", "ss")
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def employer_words(employer: str) -> list[str]:
    """The employer name as words without legal forms; empty when nothing is left."""
    text = re.sub(r"\([^)]*\)", " ", _ascii(employer)).replace(".", "")
    words = WORD.findall(text)
    while len(words) > 1 and words[-1] in LEGAL_FORMS:
        words.pop()
    return [] if words and words[0] in LEGAL_FORMS else words


def slugs(employer: str) -> list[str]:
    """Board names to try for an employer: words joined with nothing, then with hyphens."""
    words = employer_words(employer)
    if not words:
        return []
    return list(dict.fromkeys(["".join(words), "-".join(words)]))


def normalised_title(title: str) -> str:
    """A title for comparison: lower case, without gender markers and punctuation."""
    return " ".join(WORD.findall(GENDER.sub(" ", _ascii(title))))


def employer_and_title(posting: Posting) -> tuple[str, str]:
    """Employer and title to look up; a BA title "Employer: Title" names its employer."""
    if posting.source_id == BA_SOURCE:
        employer, separator, title = posting.title.partition(": ")
        if separator and employer.strip() and title.strip():
            return employer.strip(), title.strip()
    return posting.employer or "", posting.title


@dataclass(frozen=True)
class Board:
    address: str
    postings: tuple[BoardPosting, ...]


class Boards:
    """Board API reads of one run: each address and each employer is resolved once."""

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher
        self._addresses: dict[str, tuple[BoardPosting, ...] | None] = {}
        self._employers: dict[str, Board | Unreachable | None] = {}

    def read(self, address: str) -> tuple[BoardPosting, ...] | None:
        """A board's postings; ``None`` when there is no board with postings at the address.

        Raises ``Unreachable`` when the API gives no clear answer, and
        ``TimeLimitReached`` when the run's time for fetching is used up.
        """
        if address not in self._addresses:
            try:
                listed: tuple[BoardPosting, ...] | None = tuple(read_board(self.fetcher, address))
            except TimeLimitReached:
                raise
            except FetchError as failure:
                if failure.status is None or failure.status >= 500 or failure.status in RETRY_LATER:
                    raise Unreachable from None
                listed = None
            except (ValueError, LookupError):
                listed = None
            self._addresses[address] = listed or None
        return self._addresses[address]

    def for_employer(self, employer: str) -> Board | None:
        """The first board that answers for one of the employer's names, or ``None``."""
        key = " ".join(employer_words(employer))
        if key not in self._employers:
            self._employers[key] = self._find(employer)
        found = self._employers[key]
        if isinstance(found, Unreachable):
            raise found
        return found

    def _find(self, employer: str) -> Board | Unreachable | None:
        unclear: Unreachable | None = None
        for slug in slugs(employer):
            for provider in PROVIDERS:
                address = f"{provider}:{slug}"
                try:
                    listed = self.read(address)
                except Unreachable as failure:
                    unclear = failure
                    continue
                if listed:
                    return Board(address, listed)
        return unclear


def match(board: Board, title: str) -> tuple[LookupResult, BoardPosting | None]:
    """The one board posting with the same normalised title, if there is exactly one."""
    wanted = normalised_title(title)
    same = [p for p in board.postings if wanted and normalised_title(p.title) == wanted]
    if len(same) == 1:
        return LookupResult.FOUND, same[0]
    return (LookupResult.AMBIGUOUS if same else LookupResult.NOT_FOUND), None


def look_up(boards: Boards, posting: Posting, today: date) -> tuple[AlertLookup, str]:
    """The lookup result of an alert posting and the text found (empty if none).

    Raises ``Unreachable`` or ``TimeLimitReached``; nothing is recorded then.
    """
    employer, title = employer_and_title(posting)
    board = boards.for_employer(employer)
    if board is None:
        lookup = AlertLookup(
            posting_key=posting.posting_key, looked_up_on=today, result=LookupResult.NO_BOARD
        )
        return lookup, ""
    result, found = match(board, title)
    lookup = AlertLookup(
        posting_key=posting.posting_key,
        looked_up_on=today,
        result=result,
        board=board.address,
        url=found.url if found else None,
    )
    return lookup, found.text if found else ""


def text_of(boards: Boards, lookup: AlertLookup) -> str | None:
    """The text of a found board posting, read again; ``None`` when it is gone or unreadable."""
    if lookup.board is None or lookup.url is None:
        return None
    try:
        listed = boards.read(lookup.board)
    except (Unreachable, TimeLimitReached):
        return None
    texts = {p.url: p.text for p in listed or ()}
    return texts.get(lookup.url) or None
