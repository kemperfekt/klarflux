"""The one posting text reader of a run (#105, #219), shared by the steps that read texts."""

from __future__ import annotations

from collections.abc import Callable, Mapping

from klarflux import settings
from klarflux.fetching import Fetcher
from klarflux.models import Source, SourceType

Reader = Callable[[Source, str], str | None]


def run_texts(env: Mapping[str, str]) -> Reader:
    """The one posting text reader of a run (#219).

    Its delay is the setting ``KLARFLUX_SITEMAP_DELAY_SECONDS``, which the
    collecting steps read for their own fetchers too; the default is defined in
    ``klarflux.settings`` only.
    """
    from klarflux.fetching import UrlFetcher
    from klarflux.remote_board import api_fetcher

    delay = settings.value(env, settings.DELAY_SECONDS)
    return text_reader(UrlFetcher(delay_seconds=delay), api_fetcher(env, delay))


def text_reader(fetcher: Fetcher, remote_fetcher: Fetcher | None = None) -> Reader:
    """Posting texts for the steps of a run (#105, #219): read per source type.

    Each source and address is read at most once per run. A text or a clean
    "no text" is kept in memory for the run; a failed read gives ``None`` and
    is not kept, so a later step tries again. ``remote_fetcher`` reads remote
    job boards only; it may carry their API key, which must never reach
    other sites.
    """
    from klarflux.ats_board import BoardTexts
    from klarflux.career_sitemap import TextReader
    from klarflux.fetching import FetchError
    from klarflux.remote_board import RemoteTexts

    pages, boards = TextReader(fetcher), BoardTexts(fetcher)
    remote_text = RemoteTexts(remote_fetcher or fetcher)
    kept: dict[tuple[str, str], str | None] = {}

    def fetch(source: Source, url: str) -> str | None:
        if source.type is SourceType.CAREER_SITEMAP:
            return pages.read(url)
        if source.type is SourceType.ATS_BOARD:
            return boards.read(source, url)
        if source.type is SourceType.PORTAL:
            return remote_text.read(source, url)
        return None

    def read(source: Source, url: str) -> str | None:
        key = (source.source_id, url)
        if key not in kept:
            try:
                kept[key] = fetch(source, url)
            except (LookupError, FetchError, ValueError):
                return None
        return kept[key]

    return read
