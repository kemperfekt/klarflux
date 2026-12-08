"""Copies of a dismissed posting (#249). Synthetic data only (ADR-0011)."""

from __future__ import annotations

from datetime import date

import pytest

from klarflux.copies import CopyMatch, dismissed, normalised_employer, normalised_title
from klarflux.models import PostingVerdict, Verdict
from tests.factories import posting

DAY = date(2026, 12, 8)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Solutions Engineer (m/w/d)", "solutions engineer"),
        ("Solutions-Engineer (w/m/d) ", "solutions engineer"),
        ("SOLUTIONS ENGINEER (all genders)", "solutions engineer"),
        ("Solutions Engineer (f/m/x)", "solutions engineer"),
        ("Solutions Engineer: Cloud", "solutions engineer cloud"),
    ],
)
def test_title_ignores_case_punctuation_and_gender_markers(raw: str, expected: str) -> None:
    assert normalised_title(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "Example Analytics GmbH",
        "example analytics",
        "Example Analytics SE",
        "Example Analytics, Inc.",
    ],
)
def test_employer_ignores_legal_forms(raw: str) -> None:
    assert normalised_employer(raw) == "example analytics"


def dismiss(key: str) -> dict[str, PostingVerdict]:
    return {
        key: PostingVerdict(
            posting_key=key, given_on=DAY, verdict=Verdict.DISMISS, taken_over_on=DAY
        )
    }


def test_copy_matches_by_link_or_by_employer_and_title() -> None:
    original = posting(
        posting_key="https://jobs.example.com/1",
        url="https://jobs.example.com/1",
        title="Solutions Engineer (m/w/d)",
        employer="Example Analytics GmbH",
    )
    gone = dismissed([original], dismiss(original.posting_key))
    same_link = posting(posting_key="ats:example:9", url=original.url, title="Other")
    same_title = posting(
        posting_key="https://alerts.example.com/7",
        url="https://alerts.example.com/7",
        title="Solutions Engineer",
        employer="Example Analytics",
    )
    other = same_title.model_copy(update={"title": "Solutions Architect"})
    other_employer = same_title.model_copy(update={"employer": "Synthetic Systems AG"})
    assert gone.match(same_link) is CopyMatch.LINK
    assert gone.match(same_title) is CopyMatch.TITLE
    assert gone.match(other) is None
    assert gone.match(other_employer) is None


def test_kept_postings_have_no_copies() -> None:
    original = posting()
    kept = {
        original.posting_key: PostingVerdict(
            posting_key=original.posting_key, given_on=DAY, verdict=Verdict.KEEP, taken_over_on=DAY
        )
    }
    assert dismissed([original], kept).match(posting(posting_key="other")) is None
