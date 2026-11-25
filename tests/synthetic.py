"""Loader for the synthetic test candidate (docs/synthetic-candidate.md)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from klarflux.models import Posting, Rule, Source
from klarflux.storage import InMemoryStorage

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "synthetic"


@dataclass(frozen=True)
class Finding:
    """A posting as found in one source, with the text used for rule matching."""

    id: str
    posting: Posting
    text: str


def _load(name: str) -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return data


def sources() -> list[Source]:
    return [Source.model_validate(item) for item in _load("sources.json")]


def rules() -> list[Rule]:
    return [Rule.model_validate(item) for item in _load("rules.json")]


def findings() -> list[Finding]:
    return [
        Finding(item["id"], Posting.model_validate(item["posting"]), item["text"])
        for item in _load("findings.json")
    ]


def expected_postings() -> list[Posting]:
    return [Posting.model_validate(item) for item in _load("postings.json")]


def storage() -> InMemoryStorage:
    """Storage holding the candidate's sources, rules and expected posting inventory."""
    store = InMemoryStorage(sources=sources(), rules=rules())
    store.append_postings(expected_postings())
    return store
