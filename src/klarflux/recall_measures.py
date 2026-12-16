"""Measures of the recall probe in the tab ``evaluations`` (ADR-0035, sections 4, 6, 7).

For every probe date with lines taken over in a run, the run appends one row
per measure and subject in long form: touchpoint ``recall``, arm ``champion``,
subject ``all`` and every place ID. The period is the 14 days up to the probe
date. The probe finds few postings, so the measures are counts, not rates
(H16); ``n`` is the number of postings found for the subject.

- ``probe_found_count``, ``probe_shown_count``, ``probe_missed_count``
- ``probe_missed_<cause>_count`` for every cause of a miss; the signal ``miss``
  marks a cause starting with ``sorted_out_`` that counts at least one posting.

When lines of the same probe date are taken over in a later run, the rows are
appended again; the latest ``evaluated_on`` counts, and of the same day the row
appended last. A date with lines still waiting for a result is not ``final``.
Subjects are identifiers only, never content (P8).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date, timedelta
from decimal import Decimal

from klarflux.models import EvaluationRow, RecallPlace, RecallProbe, RecallResult, RuleStatus

TOUCHPOINT = "recall"
ARM = "champion"
ALL = "all"
PERIOD_DAYS = 14
SIGNAL_MISS = "miss"
MISSES = tuple(r for r in RecallResult if r is not RecallResult.SHOWN)


def missed_metric(result: RecallResult) -> str:
    return f"probe_missed_{result.value}_count"


def _rows(
    probes: Sequence[RecallProbe], subject: str, probed_on: date, final: bool, today: date
) -> list[EvaluationRow]:
    counts = Counter(p.result for p in probes)
    found = len(probes)
    measures: list[tuple[str, int, str | None]] = [
        ("probe_found_count", found, None),
        ("probe_shown_count", counts[RecallResult.SHOWN], None),
        ("probe_missed_count", found - counts[RecallResult.SHOWN], None),
    ]
    for cause in MISSES:
        signal = SIGNAL_MISS if cause.value.startswith("sorted_out_") and counts[cause] else None
        measures.append((missed_metric(cause), counts[cause], signal))
    return [
        EvaluationRow(
            evaluated_on=today,
            period_start=probed_on - timedelta(days=PERIOD_DAYS - 1),
            period_end=probed_on,
            final=final,
            touchpoint=TOUCHPOINT,
            arm=ARM,
            subject=subject,
            metric=metric,
            value=Decimal(value),
            n=found,
            signal=signal,
        )
        for metric, value, signal in measures
    ]


def evaluate(
    probes: Sequence[RecallProbe],
    dates: Iterable[date],
    waiting: set[date],
    places: Sequence[RecallPlace],
    today: date,
) -> list[EvaluationRow]:
    """Rows for each given probe date, over every stored line of that date."""
    active = [p.place_id for p in places if p.status is RuleStatus.ACTIVE]
    rows: list[EvaluationRow] = []
    for probed_on in sorted(set(dates)):
        of_day = [p for p in probes if p.probed_on == probed_on]
        final = probed_on not in waiting
        rows += _rows(of_day, ALL, probed_on, final, today)
        for place_id in dict.fromkeys([*active, *(p.place_id for p in of_day)]):
            of_place = [p for p in of_day if p.place_id == place_id]
            rows += _rows(of_place, place_id, probed_on, final, today)
    return rows
