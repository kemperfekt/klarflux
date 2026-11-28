"""Approved sources from the chat (#104). Synthetic data only (ADR-0011)."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from klarflux.google_drive import Document
from klarflux.models import Source, SourceOrigin, SourceStatus, SourceType
from klarflux.source_inbox import (
    NOTICE_INBOX_UNREADABLE,
    NOTICE_INVALID_LINES,
    NOTICE_NO_INBOX,
    parse_inbox,
    run_step,
)
from klarflux.storage import InMemoryStorage, StorageError

TODAY = date(2026, 11, 28)
ENV = {"KLARFLUX_SOURCE_INBOX_ID": "synthetic-inbox-id"}


def line(**overrides: Any) -> str:
    values: dict[str, Any] = {
        "source_id": "example-careers",
        "type": "career_sitemap",
        "address": "https://careers.example.com/sitemap.xml",
        "name": "Example Corp",
        "origin": "discovery",
        "full_text": True,
        "added_on": "2026-11-28",
    }
    return json.dumps(values | overrides)


def inbox(*lines: str) -> Document:
    return Document(text="\n".join(lines), version="v1")


def test_valid_line_becomes_an_active_source() -> None:
    parsed = parse_inbox("﻿# Klarflux source inbox\n\n" + line(), TODAY)
    assert parsed.invalid == 0
    source = parsed.sources[0]
    assert source.type is SourceType.CAREER_SITEMAP
    assert source.status is SourceStatus.ACTIVE
    assert source.origin is SourceOrigin.DISCOVERY
    assert source.full_text is True
    assert source.changed_on == source.added_on


@pytest.mark.parametrize(
    "bad",
    [
        "not json",
        line(type="newspaper"),
        line(name=None),
        line(added_on="2026-11-29"),
        line(source_id="Not An Id"),
        line(extra="field"),
        line(status="paused"),
        json.dumps({"source_id": "x", "type": "portal", "address": "https://x.example"}),
    ],
)
def test_invalid_lines_are_counted(bad: str) -> None:
    parsed = parse_inbox(bad, TODAY)
    assert parsed.sources == []
    assert parsed.invalid == 1


def test_step_takes_over_new_sources_once() -> None:
    storage = InMemoryStorage()
    document = inbox(line(), line(source_id="other-careers"), "broken")
    step = run_step(storage, TODAY, ENV, lambda _: document)
    assert step.taken_over == 2
    assert step.invalid == 1
    assert step.notices == [NOTICE_INVALID_LINES]
    again = run_step(storage, TODAY, ENV, lambda _: document)
    assert again.taken_over == 0
    assert storage.source_ids() == {"example-careers", "other-careers"}
    assert [s.source_id for s in storage.active_sources()] == ["example-careers", "other-careers"]


def test_step_reports_what_is_missing() -> None:
    storage = InMemoryStorage()

    def unreadable(_: str) -> Document:
        raise OSError("no access")

    assert run_step(storage, TODAY, {}, lambda _: inbox(line())).notices == [NOTICE_NO_INBOX]
    step = run_step(storage, TODAY, ENV, unreadable)
    assert step.notices == [NOTICE_INBOX_UNREADABLE]
    assert step.errors["source-inbox-unreadable"] == 1


def test_storage_rejects_a_known_source() -> None:
    storage = InMemoryStorage()
    source = Source.model_validate(json.loads(line()) | {"status": "active", "changed_on": TODAY})
    storage.append_sources([source])
    with pytest.raises(StorageError):
        storage.append_sources([source])


def test_path_pattern_is_taken_over() -> None:
    line = (
        '{"source_id": "example-careers", "type": "career_sitemap",'
        ' "address": "https://careers.example.com/sitemap.xml", "name": "Example Corp",'
        ' "added_on": "2026-11-28", "path_pattern": "/jobs/*"}'
    )
    parsed = parse_inbox(line, date(2026, 11, 28))
    assert parsed.invalid == 0
    assert parsed.sources[0].path_pattern == "/jobs/*"
