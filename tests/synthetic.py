"""Loader for the synthetic test candidate (docs/development/synthetic-candidate.md)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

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


ALERTS = FIXTURES / "alerts"


def alert_message(name: str) -> dict[str, Any]:
    """One synthetic alert record, as the export script writes it to the buffer."""
    return cast(dict[str, Any], json.loads((ALERTS / f"{name}.json").read_text(encoding="utf-8")))


def ba_alert_message(name: str) -> dict[str, Any]:
    """One synthetic alert record of the BA job search (#164); kept apart from ``alert_files``."""
    path = FIXTURES / "ba_alerts" / f"{name}.json"
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))


def alert_files() -> list[bytes]:
    """All synthetic alert records as raw buffer files, sorted by name."""
    return [path.read_bytes() for path in sorted(ALERTS.glob("*.json"))]
