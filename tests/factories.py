"""Synthetic records for tests. No real personal data (ADR-0011)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from klarflux.models import Posting, Rule, Run, Source

DAY = date(2026, 11, 24)


def source(**overrides: Any) -> Source:
    values: dict[str, Any] = {
        "source_id": "example-alert",
        "type": "email_alert",
        "address": "klarflux/example-alert",
        "status": "active",
        "added_on": DAY,
        "changed_on": DAY,
    }
    return Source.model_validate(values | overrides)


def rule(**overrides: Any) -> Rule:
    values: dict[str, Any] = {
        "rule_id": "no-internship",
        "strength": "must_have",
        "target": "title",
        "match": "exclude",
        "keywords": ("Internship",),
        "statement": "No internships",
        "status": "active",
        "origin": "chat",
        "added_on": DAY,
        "changed_on": DAY,
    }
    return Rule.model_validate(values | overrides)


def posting(**overrides: Any) -> Posting:
    values: dict[str, Any] = {
        "posting_key": "https://jobs.example.com/acme/123",
        "source_id": "example-alert",
        "title": "Product Manager",
        "employer": "Example Analytics GmbH",
        "url": "https://jobs.example.com/acme/123",
        "found_on": DAY,
    }
    return Posting.model_validate(values | overrides)


def run(**overrides: Any) -> Run:
    values: dict[str, Any] = {
        "run_id": "run-2026-11-24-0600",
        "trigger": "scheduled",
        "started_at": datetime(2026, 11, 24, 6, 0, tzinfo=UTC),
        "finished_at": datetime(2026, 11, 24, 6, 2, tzinfo=UTC),
        "status": "succeeded",
    }
    return Run.model_validate(values | overrides)


TEXT_SOURCE = Source.model_validate(
    {
        "source_id": "example-careers",
        "type": "career_sitemap",
        "address": "https://careers.example.com/sitemap.xml",
        "name": "Example Careers GmbH",
        "status": "active",
        "added_on": DAY,
        "changed_on": DAY,
    }
)
"""A source the run reads texts for: its postings get a role fit from text (#331)."""
