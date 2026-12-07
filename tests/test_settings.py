"""Numbers from the environment with one default each (#225)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from klarflux import settings
from klarflux.settings import (
    DELAY_SECONDS,
    MUST_HAVE_MAX_COST_EUR,
    ROLE_FIT_MAX_POSTINGS,
    SETTINGS,
    Setting,
    notices,
    value,
)


def test_a_set_number_is_used() -> None:
    env = {
        "KLARFLUX_SITEMAP_DELAY_SECONDS": " 2.5 ",
        "KLARFLUX_ROLE_FIT_MAX_POSTINGS": "30",
        "KLARFLUX_MUST_HAVE_MAX_COST_EUR": "1.20",
    }
    assert value(env, DELAY_SECONDS) == 2.5
    assert value(env, ROLE_FIT_MAX_POSTINGS) == 30
    assert value(env, MUST_HAVE_MAX_COST_EUR) == Decimal("1.20")
    assert notices(env) == []


@pytest.mark.parametrize("raw", ["", "   ", "many", "1.5x", "nan", "inf", "-Infinity", "sNaN"])
def test_empty_or_invalid_numbers_give_the_default(raw: str) -> None:
    for setting in SETTINGS:
        assert setting.parse(raw) is None
    assert value({DELAY_SECONDS.name: raw}, DELAY_SECONDS) == DELAY_SECONDS.default
    assert value({ROLE_FIT_MAX_POSTINGS.name: raw}, ROLE_FIT_MAX_POSTINGS) == 100
    assert value({MUST_HAVE_MAX_COST_EUR.name: raw}, MUST_HAVE_MAX_COST_EUR) == Decimal("0.20")


def test_a_whole_number_setting_rejects_a_fraction() -> None:
    assert value({"KLARFLUX_ROLE_FIT_MAX_POSTINGS": "2.5"}, ROLE_FIT_MAX_POSTINGS) == 100


def test_only_invalid_values_get_a_notice_naming_the_variable() -> None:
    env = {
        "KLARFLUX_SITEMAP_DELAY_SECONDS": "",
        "KLARFLUX_ROLE_FIT_MAX_COST_EUR": "half a euro",
        "KLARFLUX_MUST_HAVE_MAX_POSTINGS": "12",
    }
    assert notices(env) == [
        "KLARFLUX_ROLE_FIT_MAX_COST_EUR is not a valid number; the default 0.50 is used."
    ]
    assert "half a euro" not in notices(env)[0]


def test_every_setting_is_listed_once_and_defined_in_one_place() -> None:
    defined = [v for v in vars(settings).values() if isinstance(v, Setting)]
    assert len(SETTINGS) == len(defined) == len({s.name for s in SETTINGS})
    assert set(SETTINGS) == set(defined)
