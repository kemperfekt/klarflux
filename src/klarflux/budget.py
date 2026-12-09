"""The monthly AI budget cap (#23, ADR-0007, P7).

Before a run does anything, it sums the AI cost of all run log rows of the
current calendar month (UTC). At or above the cap, the run runs no step,
leaves one ``failed`` row with error type ``budget-cap-reached`` and the
workflow fails. Below the cap, the AI steps of the run share the remaining
budget on top of their own per-step caps: before every batch the shared
budget is checked, so a run crosses the cap by at most one batch.

Amounts in notices are technical figures, never content (P8).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from klarflux.models import Run

WARN_SHARE = Decimal("0.8")
CAP_REACHED = "budget-cap-reached"


class BudgetCapReached(Exception):
    """The month's AI cost has reached the cap; ``run`` is the run log row left."""

    def __init__(self, run: Run, spent: Decimal, cap: Decimal) -> None:
        super().__init__(CAP_REACHED)
        self.run = run
        self.spent = spent
        self.cap = cap


@dataclass
class SharedBudget:
    """What the AI steps of one run may still spend together; unlimited until started."""

    remaining: Decimal | None = None
    spent: Decimal = Decimal(0)

    def start(self, remaining: Decimal) -> None:
        self.remaining = remaining
        self.spent = Decimal(0)

    def stop(self) -> None:
        self.remaining = None
        self.spent = Decimal(0)

    def add(self, cost: Decimal) -> None:
        self.spent += cost

    def used_up(self) -> bool:
        return self.remaining is not None and self.spent >= self.remaining


BUDGET = SharedBudget()
"""Shared by every AI step of the process; ``klarflux.run`` starts it per run."""


def month_to_date(costs: Iterable[tuple[datetime, Decimal]], now: datetime) -> Decimal:
    """AI cost of the runs started in the calendar month (UTC) of ``now``."""
    month = now.astimezone(UTC)
    return sum(
        (
            cost
            for started, cost in costs
            if (s := started.astimezone(UTC)).year == month.year and s.month == month.month
        ),
        Decimal(0),
    )


def cap_reached_notice(spent: Decimal, cap: Decimal) -> str:
    return (
        f"The monthly AI budget is used up: {spent:.2f} EUR of {cap:.2f} EUR spent this month; "
        "no step ran. Raise KLARFLUX_MONTHLY_BUDGET_EUR or wait for the next month."
    )


def warning(spent: Decimal, cap: Decimal) -> list[str]:
    """A notice once the month's AI cost reaches 80 % of the cap."""
    if cap <= 0 or spent < cap * WARN_SHARE:
        return []
    return [f"AI cost this month: {spent:.2f} EUR of the {cap:.2f} EUR cap (80 % reached)."]
