"""A new step is one entry in the step list; run and run log take it in unchanged (#226)."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from klarflux import run
from klarflux.run import run_and_log
from klarflux.run_log import Report
from klarflux.run_steps import STEPS, Phase, StepEntry
from klarflux.storage import InMemoryStorage, Storage
from tests import synthetic

START = datetime(2026, 12, 7, 6, 0, tzinfo=UTC)


def ticking_clock() -> Callable[[], datetime]:
    times = iter([START, START + timedelta(seconds=42)])
    return lambda: next(times)


@dataclass
class ProbeStep:
    """A step that does not exist yet."""

    probed: int = 0
    cost_eur: Decimal = Decimal(0)
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


def probe_report(step: ProbeStep) -> Report:
    return Report(
        log={"probed": step.probed},
        notices=step.notices,
        errors=step.errors,
        cost_eur=step.cost_eur,
    )


def probe(storage: Storage, today: date) -> ProbeStep:
    return ProbeStep(
        probed=1,
        cost_eur=Decimal("0.0123"),
        errors=Counter({"probe-error": 1}),
        notices=["Probe notice."],
    )


@pytest.fixture
def with_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    entry = StepEntry("probe", "probe", Phase.ASSESS, ProbeStep, probe_report)
    # The last entries are the final steps; the probe goes before them.
    monkeypatch.setattr(run, "STEPS", (*STEPS[:-2], entry, *STEPS[-2:]))


@pytest.mark.usefixtures("with_probe")
def test_a_new_step_reaches_run_log_and_notices_through_the_step_list() -> None:
    store = InMemoryStorage()
    outcome = run_and_log(synthetic.alert_files(), store, ticking_clock(), probe=probe)
    (logged,) = store.runs
    assert "probe-error" in logged.error_types
    assert logged.cost_eur == Decimal("0.0123")
    assert "Probe notice." in outcome.notices
    assert ("postings.probe", probe_report(outcome.steps["probe"])) in outcome.reports()


@pytest.mark.usefixtures("with_probe")
def test_a_new_step_without_factory_gives_its_empty_result() -> None:
    outcome = run_and_log(synthetic.alert_files(), InMemoryStorage(), ticking_clock())
    assert outcome.steps["probe"] == ProbeStep()


def test_an_unknown_step_is_refused() -> None:
    with pytest.raises(TypeError, match="unknown steps: probe"):
        run_and_log(synthetic.alert_files(), InMemoryStorage(), ticking_clock(), probe=probe)
