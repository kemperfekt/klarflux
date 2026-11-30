"""Early selection by location for job boards (#172). Synthetic data only (ADR-0011)."""

from __future__ import annotations

import pytest

from klarflux.locations import DEFAULT_TERMS, open_to, terms_from_env


@pytest.mark.parametrize(
    "location",
    [
        None,
        "",
        "Remote",
        "Hybrid / Remote",
        "Remote, Germany",
        "Germany (Remote)",
        "Berlin, Remote",
        "München",
        "Remote, EMEA",
        "Europe",
        "Remote, EU",
        "DACH",
        "Worldwide",
        "Remote (worldwide)",
        "Remote, Canada; Remote, Germany",
    ],
)
def test_locations_in_the_region_or_unknown_are_kept(location: str | None) -> None:
    assert open_to(location)


@pytest.mark.parametrize(
    "location",
    [
        "Remote, United States",
        "Remote, Canada; Remote, United States",
        "Bangalore, India",
        "Paris, Remote",
        "Israel - Tel Aviv",
        "Remote, United Kingdom",
        "New Berlinia",
    ],
)
def test_locations_only_outside_the_region_are_dropped(location: str) -> None:
    assert not open_to(location)


def test_further_terms_come_from_the_environment() -> None:
    terms = terms_from_env({"KLARFLUX_BOARD_LOCATION_TERMS": " Example City , Zürich,"})
    assert terms[: len(DEFAULT_TERMS)] == DEFAULT_TERMS
    assert open_to("Example City, Remote", terms)
    assert open_to("Zürich", terms)
    assert not open_to("Example City, Remote")
    assert terms_from_env({}) == DEFAULT_TERMS
