"""Weekly sample of ``sorted_out`` (#308, spec Finden behaviour 9)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from klarflux.google_drive import Document
from klarflux.models import Run, SortedOutItem
from klarflux.recall_probe import run_step
from klarflux.sorted_out_sample import (
    SAMPLE_SIZE,
    TOUCHPOINT,
    SampleResult,
    mark,
    new_rows,
    parse,
    rows,
    week_label,
)
from klarflux.storage import InMemoryStorage

TODAY = date(2026, 12, 17)
WEEK = "2026-W51"
ENV = {"KLARFLUX_RECALL_INBOX_ID": "synthetic-recall-inbox"}


def item(number: int, exclusion: str = "role_fit") -> SortedOutItem:
    return SortedOutItem(
        title="Synthetic Role",
        employer="Example GmbH",
        reason="Synthetic reason.",
        url=f"https://jobs.example.com/{number}",
        found_on=TODAY,
        posting_key=f"https://jobs.example.com/{number}",
        exclusion=exclusion,
    )


def line(**overrides: Any) -> str:
    values: dict[str, Any] = {"sample_week": WEEK, "checked": 20, "wrong_exclusions": []}
    return json.dumps(values | overrides)


def inbox(*lines: str) -> Any:
    return lambda _id: Document(text="\n".join(lines), version="v1")


def measures(storage: InMemoryStorage) -> dict[str, Decimal]:
    return {r.metric: r.value for r in storage.evaluation_rows}


# Draw


def test_week_label_is_iso_week() -> None:
    assert week_label(TODAY) == WEEK
    assert week_label(date(2027, 1, 1)) == "2026-W53"


def test_marks_twenty_rows_and_keeps_order() -> None:
    items = [item(n) for n in range(50)]
    marked = mark(items, TODAY)
    assert [i.posting_key for i in marked] == [i.posting_key for i in items]
    assert sum(i.sample_week == WEEK for i in marked) == SAMPLE_SIZE


def test_sample_is_stable_within_a_week_and_changes_between_weeks() -> None:
    items = [item(n) for n in range(50)]

    def drawn(day: date) -> set[str]:
        return {i.posting_key for i in mark(items, day) if i.sample_week}

    assert drawn(TODAY) == drawn(date(2026, 12, 20))
    assert drawn(TODAY) != drawn(date(2026, 12, 21))


def test_sample_keeps_drawn_rows_when_others_leave() -> None:
    items = [item(n) for n in range(50)]
    drawn = [i for i in mark(items, TODAY) if i.sample_week]
    assert {i.posting_key for i in mark(drawn, TODAY) if i.sample_week} == {
        i.posting_key for i in drawn
    }


def test_postings_waiting_for_text_are_never_drawn() -> None:
    items = [item(1, "waiting_for_text"), item(2, "level")]
    assert [i.sample_week for i in mark(items, TODAY)] == [None, WEEK]


# Record


def test_line_validation() -> None:
    assert parse(json.loads(line(wrong_exclusions=["level"])), TODAY).wrong == ("level",)
    for bad in (
        line(sample_week="2026-51"),
        line(sample_week="2027-W02"),
        line(checked=0),
        line(checked=21),
        line(checked=True),
        line(checked=1, wrong_exclusions=["level", "role_fit"]),
        line(wrong_exclusions=["waiting_for_text"]),
        line(wrong_exclusions=["unknown"]),
        line(wrong_exclusions="level"),
        line(extra=1),
    ):
        with pytest.raises(ValueError):
            parse(json.loads(bad), TODAY)


def test_rows_count_wrong_postings_per_exclusion_and_signal_above_target() -> None:
    sample = SampleResult(WEEK, 20, ("level", "level"))  # type: ignore[arg-type]
    result = {r.metric: r for r in rows(sample, TODAY)}
    assert result["sample_checked_count"].value == 20
    assert result["sample_wrong_count"].signal == "miss"
    assert result["sample_wrong_level_count"].value == 2
    assert result["sample_wrong_role_fit_count"].value == 0
    assert "sample_wrong_waiting_for_text_count" not in result
    first = result["sample_checked_count"]
    assert (first.period_start, first.period_end) == (date(2026, 12, 14), date(2026, 12, 20))
    assert (first.touchpoint, first.subject, first.n, first.final) == (TOUCHPOINT, "all", 20, True)


def test_one_wrong_posting_is_within_target() -> None:
    sample = SampleResult(WEEK, 20, ("role_fit",))  # type: ignore[arg-type]
    wrong = next(r for r in rows(sample, TODAY) if r.metric == "sample_wrong_count")
    assert wrong.signal is None


def test_run_takes_a_sample_line_over_once() -> None:
    storage = InMemoryStorage()
    step = run_step(storage, TODAY, ENV, inbox(line(wrong_exclusions=["must_have"])))
    assert (step.samples_taken_over, step.invalid, step.taken_over) == (1, 0, 0)
    assert measures(storage)["sample_wrong_must_have_count"] == 1
    again = run_step(storage, TODAY, ENV, inbox(line(wrong_exclusions=["must_have"])))
    assert again.samples_taken_over == 0
    assert len(storage.evaluation_rows) == step.evaluation_rows


def test_a_corrected_line_of_the_same_week_is_appended_and_the_last_counts() -> None:
    storage = InMemoryStorage()
    run_step(storage, TODAY, ENV, inbox(line()))
    first = len(storage.evaluation_rows)
    step = run_step(storage, TODAY, ENV, inbox(line(), line(wrong_exclusions=["level"])))
    assert step.samples_taken_over == 1
    assert len(storage.evaluation_rows) == 2 * first
    assert measures(storage)["sample_wrong_count"] == 1
    assert new_rows([parse(json.loads(line()), TODAY)], storage.evaluations(), TODAY) == []


def test_invalid_sample_line_is_counted() -> None:
    step = run_step(InMemoryStorage(), TODAY, ENV, inbox(line(checked=99)))
    assert (step.invalid, step.samples_taken_over) == (1, 0)


def test_run_log_column_is_appended_last() -> None:
    fields = list(Run.model_fields)
    # Later columns are appended after it (#331).
    assert fields[-3:] == ["sample_lines_taken_over", "title_triage", "judged_without_text"]
