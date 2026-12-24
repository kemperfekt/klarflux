"""Numbers read from the environment, each with its one default (#225).

A limit or cost cap must never depend on a correct environment value (P7). An
empty value means "not set" and gives the default; a value that is not a finite
number gives the default too, and the run shows a notice naming the variable.
Only names and defaults appear in a notice, never the value given.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from math import isfinite


@dataclass(frozen=True)
class Setting[T: (int, float, Decimal)]:
    """A number from the environment with its default."""

    name: str
    default: T

    def parse(self, raw: str) -> T | None:
        """The number given, or ``None`` where it is not a finite number."""
        try:
            number = type(self.default)(raw.strip())
            return number if isfinite(number) else None
        except (ValueError, InvalidOperation):
            return None


DELAY_SECONDS = Setting("KLARFLUX_SITEMAP_DELAY_SECONDS", 1.0)
SITEMAP_MAX_PAGES = Setting("KLARFLUX_SITEMAP_MAX_PAGES", 50)
REMOTE_BOARD_MAX_PAGES = Setting("KLARFLUX_REMOTE_BOARD_MAX_PAGES", 2)
ROLE_FIT_MAX_POSTINGS = Setting("KLARFLUX_ROLE_FIT_MAX_POSTINGS", 100)
ROLE_FIT_MAX_COST_EUR = Setting("KLARFLUX_ROLE_FIT_MAX_COST_EUR", Decimal("0.50"))
WORK_MODEL_MAX_COST_EUR = Setting("KLARFLUX_WORK_MODEL_MAX_COST_EUR", Decimal("0.10"))
ROLE_NAME_MAX_COST_EUR = Setting("KLARFLUX_ROLE_NAME_MAX_COST_EUR", Decimal("0.10"))
MUST_HAVE_MAX_POSTINGS = Setting("KLARFLUX_MUST_HAVE_MAX_POSTINGS", 100)
MUST_HAVE_MAX_COST_EUR = Setting("KLARFLUX_MUST_HAVE_MAX_COST_EUR", Decimal("0.20"))
TITLE_SHADOW_MAX_COST_EUR = Setting("KLARFLUX_TITLE_SHADOW_MAX_COST_EUR", Decimal("0.05"))
FETCH_MAX_MINUTES = Setting("KLARFLUX_FETCH_MAX_MINUTES", 15.0)
MONTHLY_BUDGET_EUR = Setting("KLARFLUX_MONTHLY_BUDGET_EUR", Decimal("15"))
ALERT_LOOKUP_MAX_POSTINGS = Setting("KLARFLUX_ALERT_LOOKUP_MAX_POSTINGS", 50)
ALERT_TEXTS_MAX_JUDGED = Setting("KLARFLUX_ALERT_TEXTS_MAX_JUDGED", 5)
DRIVE_TIME_MAX_LOOKUPS = Setting("KLARFLUX_DRIVE_TIME_MAX_LOOKUPS", 100)

SETTINGS: tuple[Setting[int] | Setting[float] | Setting[Decimal], ...] = (
    DELAY_SECONDS,
    SITEMAP_MAX_PAGES,
    REMOTE_BOARD_MAX_PAGES,
    ROLE_FIT_MAX_POSTINGS,
    ROLE_FIT_MAX_COST_EUR,
    WORK_MODEL_MAX_COST_EUR,
    ROLE_NAME_MAX_COST_EUR,
    MUST_HAVE_MAX_POSTINGS,
    MUST_HAVE_MAX_COST_EUR,
    TITLE_SHADOW_MAX_COST_EUR,
    FETCH_MAX_MINUTES,
    MONTHLY_BUDGET_EUR,
    ALERT_LOOKUP_MAX_POSTINGS,
    ALERT_TEXTS_MAX_JUDGED,
    DRIVE_TIME_MAX_LOOKUPS,
)


def value[T: (int, float, Decimal)](env: Mapping[str, str], setting: Setting[T]) -> T:
    """The number set in ``env``; the default where it is empty or invalid."""
    raw = env.get(setting.name, "")
    if not raw.strip():
        return setting.default
    number = setting.parse(raw)
    return setting.default if number is None else number


def notices(env: Mapping[str, str]) -> list[str]:
    """One notice per setting whose value in ``env`` is set but invalid."""
    return [
        f"{s.name} is not a valid number; the default {s.default} is used."
        for s in SETTINGS
        if env.get(s.name, "").strip() and s.parse(env[s.name]) is None
    ]
