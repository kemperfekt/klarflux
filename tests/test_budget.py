"""The monthly AI budget cap (#23). Synthetic run log rows only (ADR-0011)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from klarflux.budget import BUDGET, BudgetCapReached, month_to_date, warning
from klarflux.models import Run, RunStatus, RunTrigger
from klarflux.run import run_and_log
from klarflux.sheets import SheetsStorage
from klarflux.storage import InMemoryStorage, Storage
from tests import synthetic
from tests.fake_model import FakeModel
from tests.fake_sheets import FakeSheetsApi
from tests.test_batching import CALL, PRICES, answer_every, postings
from tests.test_run import START, ticking_clock

NOTICE_80 = "80 % reached"


@pytest.fixture
def step_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(path))
    monkeypatch.setenv("KLARFLUX_BUFFER_FOLDER_ID", "folder")
    monkeypatch.setenv("KLARFLUX_SHEET_ID", "sheet")
    return path


def batches_run(count: int) -> Any:
    from klarflux.batching import run_batches

    model = FakeModel(reply=answer_every)
    return run_batches(CALL, postings(count), None, lambda: model, PRICES, Decimal(1), 2, _ignore)


def _ignore(*_: object) -> None:
    return None


def past_run(day: datetime, cost: str, run_id: str = "") -> Run:
    return Run(
        run_id=run_id or f"local-{day:%Y%m%d-%H%M%S}",
        trigger=RunTrigger.SCHEDULED,
        started_at=day,
        finished_at=day + timedelta(minutes=5),
        status=RunStatus.SUCCEEDED,
        cost_eur=Decimal(cost),
    )


def store_spent(*costs: str) -> InMemoryStorage:
    return InMemoryStorage(
        runs=[past_run(START - timedelta(days=n + 1), cost) for n, cost in enumerate(costs)]
    )


def test_month_to_date_counts_the_calendar_month_in_utc() -> None:
    december = datetime(2026, 12, 1, 0, 30, tzinfo=UTC)
    late_november_utc = datetime(2026, 11, 30, 23, 59, tzinfo=UTC)
    december_by_offset = datetime(2026, 11, 30, 23, 30, tzinfo=timezone(timedelta(hours=-1)))
    costs = [
        (december, Decimal("1.00")),
        (late_november_utc, Decimal("5.00")),
        (december_by_offset, Decimal("0.25")),
        (datetime(2025, 12, 5, tzinfo=UTC), Decimal("7.00")),
    ]
    assert month_to_date(costs, START) == Decimal("1.25")


def test_a_run_at_the_cap_runs_no_step_and_leaves_a_failed_row() -> None:
    store = store_spent("10.00", "5.00")
    called: list[str] = []

    def sources(storage: Storage, today: Any) -> Any:
        called.append("sources")
        raise AssertionError("no step may run")

    with pytest.raises(BudgetCapReached) as blocked:
        run_and_log(synthetic.alert_files(), store, ticking_clock(), env={}, sources=sources)
    assert called == []
    assert store.postings == []
    logged = store.runs[-1]
    assert len(store.runs) == 3
    assert logged.status is RunStatus.FAILED
    assert logged.error_types == ("budget-cap-reached",)
    assert blocked.value.spent == Decimal("15.00")


def test_the_cap_is_a_setting() -> None:
    store = store_spent("2.00")
    with pytest.raises(BudgetCapReached):
        run_and_log([], store, ticking_clock(), env={"KLARFLUX_MONTHLY_BUDGET_EUR": "2"})


def test_an_invalid_cap_uses_the_default_and_names_the_setting() -> None:
    outcome = run_and_log(
        [], store_spent("2.00"), ticking_clock(), env={"KLARFLUX_MONTHLY_BUDGET_EUR": "lots"}
    )
    assert outcome.run.status is not RunStatus.FAILED
    assert any("KLARFLUX_MONTHLY_BUDGET_EUR" in n for n in outcome.notices)


def test_below_the_cap_the_run_starts_with_the_remaining_budget() -> None:
    run_and_log([], store_spent("10.00"), ticking_clock(), env={})
    assert BUDGET.remaining == Decimal("5.00")


def test_the_shared_budget_stops_the_ai_steps_after_one_more_batch() -> None:
    from klarflux.batching import run_batches

    model = FakeModel(reply=answer_every)
    BUDGET.start(Decimal("0.0001"))
    loop = run_batches(
        CALL, postings(6), None, lambda: model, PRICES, Decimal(1), 2, lambda *_: None
    )
    assert loop.calls == 1
    assert loop.stopped_by_cap
    assert BUDGET.spent == loop.cost_eur

    BUDGET.start(Decimal("0"))
    later = run_batches(
        CALL, postings(2), None, lambda: model, PRICES, Decimal(1), 2, lambda *_: None
    )
    assert later.calls == 0


def test_without_a_run_the_ai_steps_have_no_shared_budget() -> None:
    from klarflux.batching import run_batches

    model = FakeModel(reply=answer_every)
    loop = run_batches(
        CALL, postings(6), None, lambda: model, PRICES, Decimal(1), 2, lambda *_: None
    )
    assert loop.calls == 3


def test_a_notice_shows_once_the_month_reaches_80_percent() -> None:
    assert not any(
        NOTICE_80 in n
        for n in run_and_log([], store_spent("11.99"), ticking_clock(), env={}).notices
    )
    notices = run_and_log([], store_spent("12.00"), ticking_clock(), env={}).notices
    (notice,) = [n for n in notices if NOTICE_80 in n]
    assert "12.00 EUR of the 15.00 EUR cap" in notice


def test_warning_without_a_positive_cap_stays_silent() -> None:
    assert warning(Decimal(5), Decimal(0)) == []


def test_main_fails_the_workflow_with_a_summary(
    step_summary: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from klarflux.retrieve import main

    store = store_spent("15.00")
    assert main(lambda folder, sheet: ([], store)) == 1
    text = step_summary.read_text(encoding="utf-8")
    assert "`budget-cap-reached`" in text
    assert "monthly AI budget is used up" in text
    assert store.runs[-1].error_types == ("budget-cap-reached",)


def test_sheet_run_costs_read_start_and_cost_and_skip_broken_rows() -> None:
    api = FakeSheetsApi()
    store = SheetsStorage(api)
    store.ensure_structure()
    store.append_run(past_run(START, "1.5000", "a"))
    api.data["runs"].append(["broken"] * len(api.data["runs"][0]))
    assert store.run_costs() == [(START, Decimal("1.5000"))]
