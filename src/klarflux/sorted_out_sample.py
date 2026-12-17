"""Weekly sample of the tab ``sorted_out`` (spec Finden, behaviour 9, #308).

The run marks a fixed sample of the postings that are sorted out for good, so
that a session can check whether any of them was sorted out wrongly. Drawing the
sample is code (P4); judging it is the session's (skill ``check-sorted-out``).

- **Draw.** Every run marks up to ``SAMPLE_SIZE`` rows with the ISO week of the
  run in the column ``sample_week``. The rows are the ones with the smallest
  hash of week and posting key, so the sample stays the same within a week and
  changes from week to week. Postings waiting for their text are not sorted out
  for good and never drawn.
- **Record.** After checking, the session appends one JSON line per week to the
  recall inbox::

      {"sample_week": "2026-W51", "checked": 20, "wrong_exclusions": ["level"]}

  ``wrong_exclusions`` holds the exclusion of every posting the candidate
  confirmed as wrongly sorted out, so a miss is traced to its rule. The run
  appends the measures to the tab ``evaluations``: touchpoint
  ``sorted-out-sample``, the period is the ISO week.

Lines hold identifiers and counts only, never content (P8).
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from klarflux.exclusions import Exclusion
from klarflux.models import EvaluationRow, SortedOutItem

SAMPLE_SIZE = 20
MAX_WRONG = 1
"""Spec Finden: at most 1 in 20 wrongly sorted out."""
FIELDS = frozenset({"sample_week", "checked", "wrong_exclusions"})
TOUCHPOINT = "sorted-out-sample"
ARM = "champion"
SUBJECT = "all"
SIGNAL_MISS = "miss"
FOR_GOOD = tuple(e for e in Exclusion if e is not Exclusion.WAITING_FOR_TEXT)
_WEEK = re.compile(r"^(\d{4})-W(\d{2})$")


def week_label(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def _rank(week: str, posting_key: str) -> str:
    return hashlib.sha256(f"{week}:{posting_key}".encode()).hexdigest()


def mark(items: Sequence[SortedOutItem], today: date) -> list[SortedOutItem]:
    """The rows with this week's sample marked; their order is kept."""
    week = week_label(today)
    eligible = [i for i in items if i.exclusion in FOR_GOOD]
    ranked = sorted(eligible, key=lambda i: _rank(week, i.posting_key))
    drawn = {i.posting_key for i in ranked[:SAMPLE_SIZE]}
    return [
        i.model_copy(update={"sample_week": week}) if i.posting_key in drawn else i for i in items
    ]


@dataclass(frozen=True)
class SampleResult:
    week: str
    checked: int
    wrong: tuple[Exclusion, ...]

    @property
    def monday(self) -> date:
        found = _WEEK.match(self.week)
        assert found is not None
        return date.fromisocalendar(int(found[1]), int(found[2]), 1)


def is_sample_line(data: object) -> bool:
    return isinstance(data, dict) and "sample_week" in data


def parse(data: Mapping[str, object], today: date) -> SampleResult:
    """One validated sample line; raises ``ValueError`` otherwise."""
    if set(data) != FIELDS:
        raise ValueError("unexpected shape")
    week, checked, wrong = data["sample_week"], data["checked"], data["wrong_exclusions"]
    if not isinstance(week, str) or not (found := _WEEK.match(week)):
        raise ValueError("invalid week")
    monday = date.fromisocalendar(int(found[1]), int(found[2]), 1)
    if monday > today:
        raise ValueError("week in the future")
    if not isinstance(checked, int) or isinstance(checked, bool) or not 1 <= checked <= SAMPLE_SIZE:
        raise ValueError("invalid count")
    if not isinstance(wrong, list) or len(wrong) > checked:
        raise ValueError("invalid exclusions")
    kinds = tuple(Exclusion(kind) for kind in wrong if isinstance(kind, str))
    if len(kinds) != len(wrong) or any(k not in FOR_GOOD for k in kinds):
        raise ValueError("invalid exclusions")
    return SampleResult(week, checked, kinds)


def metric(kind: Exclusion) -> str:
    return f"sample_wrong_{kind.value}_count"


def rows(sample: SampleResult, today: date) -> list[EvaluationRow]:
    """The measures of one checked sample."""
    counts = Counter(sample.wrong)
    wrong = len(sample.wrong)
    measures: list[tuple[str, int, str | None]] = [
        ("sample_checked_count", sample.checked, None),
        ("sample_wrong_count", wrong, SIGNAL_MISS if wrong > MAX_WRONG else None),
    ]
    measures += [(metric(kind), counts[kind], None) for kind in FOR_GOOD]
    return [
        EvaluationRow(
            evaluated_on=today,
            period_start=sample.monday,
            period_end=sample.monday + timedelta(days=6),
            final=True,
            touchpoint=TOUCHPOINT,
            arm=ARM,
            subject=SUBJECT,
            metric=name,
            value=Decimal(value),
            n=sample.checked,
            signal=signal,
        )
        for name, value, signal in measures
    ]


def _key(row: EvaluationRow) -> tuple[date, str, Decimal, int]:
    return (row.period_end, row.metric, row.value, row.n)


def new_rows(
    samples: Iterable[SampleResult], stored: Iterable[EvaluationRow], today: date
) -> list[EvaluationRow]:
    """Rows of samples not yet recorded with the same figures; the last line of a week counts."""
    latest = {s.week: s for s in samples}
    recorded = {_key(r) for r in stored if r.touchpoint == TOUCHPOINT}
    result: list[EvaluationRow] = []
    for sample in latest.values():
        candidate = rows(sample, today)
        if not all(_key(r) in recorded for r in candidate):
            result += candidate
    return result
