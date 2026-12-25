"""One bad reply costs one item, not the run: outside services answer as they like."""

from __future__ import annotations

import http.client
import io
import json
import sys
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from klarflux import fetching, google_drive
from klarflux.ai import AnthropicClaude, ModelError
from klarflux.alerts import extract
from klarflux.ats_board import collect as collect_boards
from klarflux.career_sitemap import collect as collect_sitemaps
from klarflux.drive_times import Nearby, look_up, presence_limit
from klarflux.fetching import FetchError, UrlFetcher
from klarflux.outcome import compute, publish
from klarflux.route_service import GEOCODE_URL, ROUTE_URL, InvalidAnswer, RouteService
from klarflux.shortlist_step import run_step as rank
from klarflux.storage import InMemoryStorage, StorageError
from klarflux.verdicts import parse_inbox
from tests.factories import source
from tests.test_drive_times import HOME_AT, NEAR_AT, FakeFetcher, presence
from tests.test_outcome import RUN_AT, TEXTS, fit, post, sample, verdict

DAY = date(2026, 12, 25)


def _raise(error: Exception) -> Callable[..., Any]:
    def fail(*_: object, **__: object) -> Any:
        raise error

    return fail


# AI model


@pytest.mark.parametrize(
    "post",
    [
        _raise(OSError("timeout")),
        lambda *_, **__: SimpleNamespace(status_code=200, json=_raise(ValueError("no JSON"))),
        lambda *_, **__: SimpleNamespace(status_code=200, json=lambda: ["unexpected"]),
        lambda *_, **__: SimpleNamespace(status_code=200, json=lambda: {"content": ["text"]}),
    ],
)
def test_a_failed_model_call_is_a_model_error(
    monkeypatch: pytest.MonkeyPatch, post: Callable[..., Any]
) -> None:
    monkeypatch.setitem(sys.modules, "requests", SimpleNamespace(post=post))
    with pytest.raises(ModelError):
        AnthropicClaude("synthetic-key").complete("system", "prompt", 10)


# Web pages


def test_an_address_that_cannot_be_requested_is_a_fetch_error() -> None:
    with pytest.raises(FetchError):
        UrlFetcher(delay_seconds=0).get("https://careers.example.com/a b")


def test_a_reply_cut_off_is_a_fetch_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class Cut(io.BytesIO):
        def read(self, *_: object) -> bytes:
            raise http.client.IncompleteRead(b"")

    monkeypatch.setattr(fetching.OPENER, "open", lambda *_, **__: Cut())
    with pytest.raises(FetchError):
        UrlFetcher(delay_seconds=0).get("https://careers.example.com/")


def test_a_sitemap_address_that_is_none_is_reported_and_the_next_source_is_read() -> None:
    broken = source(
        source_id="broken", type="career_sitemap", name="A", address="https://[broken/s.xml"
    )
    step = collect_sitemaps([broken], set(), UrlFetcher(delay_seconds=0), DAY)
    assert step.failed == {"broken": "sitemap-unreadable"}


def test_a_board_reply_with_an_unexpected_field_type_fails_only_that_board() -> None:
    job = {"hostedUrl": "https://jobs.example.com/1", "text": "Title", "lists": 5}
    fetcher = SimpleNamespace(get=lambda _: json.dumps([job]).encode())
    board = source(source_id="board", type="ats_board", name="A", address="lever:example")
    step = collect_boards([board], set(), fetcher, DAY)
    assert step.failed == {"board": "ats-board-unreadable"}


# Drive times


@pytest.mark.parametrize("answer", [{"features": [{}]}, {"features": 5}, {"features": [5]}])
def test_an_unexpected_answer_for_the_home_place_ends_only_the_lookups(answer: object) -> None:
    limit = presence_limit([presence()])
    assert limit is not None
    service = RouteService(FakeFetcher({GEOCODE_URL: answer}))
    step, new = look_up(service, Nearby(limit, []), ["A"], DAY, 10)
    assert step.errors == {"drive-time-invalid-answer": 1}
    assert new == []


def test_a_route_without_a_duration_is_not_zero_minutes() -> None:
    answer: object = {"features": [{"properties": {"summary": {}}}]}
    service = RouteService(FakeFetcher({ROUTE_URL: answer}))
    with pytest.raises(InvalidAnswer):
        service.minutes(HOME_AT, NEAR_AT)
    assert service.minutes(HOME_AT, HOME_AT) == 0


# Inbox and alert buffer


@pytest.mark.parametrize("blank", ["\u200b", " \u200b\ufeff ", "\x00"])
def test_a_line_of_invisible_characters_is_an_empty_line(blank: str) -> None:
    parsed = parse_inbox(f"{blank}\nnot json\n", set(), DAY)
    assert [(line.line, line.content) for line in parsed.rejected] == [(2, "not json")]


def test_an_unreadable_buffer_file_is_counted_and_the_others_are_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = MagicMock()
    service.files().list().execute.return_value = {"files": [{"id": "1"}, {"id": "2"}]}
    good = MagicMock()
    good.execute.return_value = b"{}"
    bad = MagicMock()
    bad.execute.side_effect = OSError("unavailable")
    service.files().get_media.side_effect = [bad, good]
    monkeypatch.setattr("google.auth.default", lambda **_: (None, None))
    monkeypatch.setattr("googleapiclient.discovery.build", lambda *_, **__: service)
    files = list(google_drive.buffer_files("synthetic-folder"))
    assert files == [b"", b"{}"]
    assert extract([b""]).errors == {"invalid_record": 1}


# Shortlist and public figures


def test_after_a_failed_shortlist_the_run_has_an_error_and_no_recall(tmp_path: Path) -> None:
    class Broken(InMemoryStorage):
        def replace_shortlist(self, items: Any) -> None:
            raise StorageError("unavailable")

    step = rank(Broken())
    assert step.errors == {"shortlist-unwritable": 1}
    assert step.sorted_out_for_good is None
    assert rank(InMemoryStorage()).sorted_out_for_good == 0
    target = tmp_path / "figures.prom"
    publish(InMemoryStorage(), None, str(target), datetime(2026, 12, 25, tzinfo=UTC))
    assert "recall" not in target.read_text(encoding="utf-8")


def test_recall_needs_the_number_sorted_out() -> None:
    def recall(sorted_out: int | None) -> object:
        rows = sample(date(2026, 12, 14), 20, 1)
        kept = [verdict(1, "keep")]
        return compute([post(1)], [fit(1)], kept, [], rows, TEXTS, sorted_out, RUN_AT).recall

    assert recall(20) == Decimal("0.5")
    assert recall(None) is None
