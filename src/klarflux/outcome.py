"""Public outcome figures for the project page (docs/product/outcome-kpis.md).

Computed after a successful run from what the sheet holds, and written in the
Prometheus text format to the file named by ``KLARFLUX_OUTCOME_FILE``. A
separate job without Google access pushes the file to the platform's
Pushgateway (fruehlux ADR-0034). Counts, shares and durations only: no
employer, title, link or note ever leaves the sheet, also not as a label
(ADR-0011, P8). No model call (P4).

- **Days to application:** average days from a posting's first finding to its
  first event ``applied``, for applications reported in the last ``WINDOW_DAYS``
  days. Internally split into finding to the decision *apply* and that
  decision to ``applied``, and finding to decision again into finding to
  shown (estimate, ``first_shown``) and shown to decision (klarflux#344).
- **Precision:** of the postings Klarflux judged from their text and the
  candidate decided in the last ``WINDOW_DAYS`` days, the share the
  candidate kept. Decisions in the title triage are the candidate's own
  judgement and do not count.
- **Recall (estimate):** kept postings (since the start) against kept postings plus the postings
  Klarflux sorted out wrongly. The wrong ones are estimated from all checked
  weekly samples of ``sorted_out``: their share of wrong exclusions times the
  postings sorted out for good.
- **Without text:** share of the postings found since the title triage
  started that have no role fit judged from a text (internal).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from klarflux.logging import log_event
from klarflux.models import (
    APPLY_DECISIONS,
    ApplicationEvent,
    ApplicationStatus,
    EvaluationRow,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Verdict,
    latest_verdicts,
)
from klarflux.sorted_out_sample import TOUCHPOINT as SAMPLE_TOUCHPOINT
from klarflux.storage import Storage
from klarflux.title_triage import DISMISS_REASON, Texts, in_window

PREFIX = "outcome_klarflux_"
WINDOW_DAYS = 30
"""Owner, 2026-12-21: precision and days to application show the current state."""
NAMES = (
    "days_to_application",
    "days_to_decision",
    "days_decision_to_application",
    "days_to_shown",
    "days_shown_to_decision",
    "precision_ratio",
    "recall_ratio",
    "without_text_ratio",
    "sample_wrong_ratio",
    "sample_week_timestamp_seconds",
    "run_timestamp_seconds",
)
"""Every series the file may hold, without the prefix; none carries a label."""


@dataclass(frozen=True)
class Figures:
    run_at: datetime
    days_to_application: Decimal | None = None
    days_to_decision: Decimal | None = None
    days_decision_to_application: Decimal | None = None
    days_to_shown: Decimal | None = None
    days_shown_to_decision: Decimal | None = None
    precision: Decimal | None = None
    recall: Decimal | None = None
    without_text: Decimal | None = None
    sample_wrong: Decimal | None = None
    sample_week: date | None = None


def _ratio(part: Decimal | int, whole: Decimal | int) -> Decimal | None:
    return Decimal(part) / Decimal(whole) if whole else None


def first_applied(events: Iterable[ApplicationEvent]) -> dict[str, date]:
    """The first day the candidate reported ``applied``, per posting."""
    applied: dict[str, date] = {}
    for event in events:
        if event.status is ApplicationStatus.APPLIED:
            day = applied.get(event.posting_key)
            if day is None or event.given_on < day:
                applied[event.posting_key] = event.given_on
    return applied


def first_apply_decision(verdicts: Iterable[PostingVerdict]) -> dict[str, date]:
    """The first day the candidate decided to apply, per posting."""
    decided: dict[str, date] = {}
    for verdict in verdicts:
        if verdict.decision in APPLY_DECISIONS:
            day = decided.get(verdict.posting_key)
            if day is None or verdict.given_on < day:
                decided[verdict.posting_key] = verdict.given_on
    return decided


def _average_days(pairs: Iterable[tuple[date, date]]) -> Decimal | None:
    days = [(end - start).days for start, end in pairs]
    days = [d for d in days if d >= 0]
    return _ratio(sum(days), len(days))


def days_to_application(
    postings: Iterable[Posting],
    events: Iterable[ApplicationEvent],
    since: date | None = None,
) -> Decimal | None:
    """Average days from first finding to the first ``applied`` event.

    With ``since``, only applications reported on or after that day count.
    """
    found = {p.posting_key: p.found_on for p in postings}
    return _average_days(
        (found[key], day)
        for key, day in first_applied(events).items()
        if key in found and (since is None or day >= since)
    )


def split_days(
    postings: Iterable[Posting],
    verdicts: Iterable[PostingVerdict],
    events: Iterable[ApplicationEvent],
    since: date,
) -> tuple[Decimal | None, Decimal | None]:
    """For applications since ``since``: finding to decision, and decision to applied."""
    found = {p.posting_key: p.found_on for p in postings}
    decided = first_apply_decision(verdicts)
    applied = {
        key: day
        for key, day in first_applied(events).items()
        if day >= since and key in found and key in decided
    }
    return (
        _average_days((found[key], decided[key]) for key in applied),
        _average_days((decided[key], day) for key, day in applied.items()),
    )


def first_shown(postings: Iterable[Posting], role_fits: Iterable[RoleFitResult]) -> dict[str, date]:
    """Estimated first day a posting could be shown to the candidate.

    The first day of a valid role fit *fits* or *unsure*; without one the
    posting went to the title triage on the day it was found. Later checks
    (must-have, waiting for text) are not dated, so the estimate is a lower bound.
    """
    shown = {p.posting_key: p.found_on for p in postings}
    judged: dict[str, date] = {}
    for fit in role_fits:
        if fit.valid and fit.fit is not RoleFit.DOES_NOT_FIT:
            day = judged.get(fit.posting_key)
            if day is None or fit.classified_on < day:
                judged[fit.posting_key] = fit.classified_on
    return {key: max(day, judged.get(key, day)) for key, day in shown.items()}


def shown_days(
    postings: Sequence[Posting],
    role_fits: Iterable[RoleFitResult],
    verdicts: Iterable[PostingVerdict],
    events: Iterable[ApplicationEvent],
    since: date,
) -> tuple[Decimal | None, Decimal | None]:
    """For applications since ``since``: finding to shown, and shown to decision."""
    found = {p.posting_key: p.found_on for p in postings}
    shown = first_shown(postings, role_fits)
    decided = first_apply_decision(verdicts)
    keys = [
        key
        for key, day in first_applied(events).items()
        if day >= since and key in found and key in decided
    ]
    capped = {key: min(shown[key], decided[key]) for key in keys}
    return (
        _average_days((found[key], capped[key]) for key in keys),
        _average_days((capped[key], decided[key]) for key in keys),
    )


def judged_from_text(
    postings: Iterable[Posting], role_fits: Iterable[RoleFitResult], texts: Texts
) -> set[str]:
    """Postings with at least one valid role fit judged from a text."""
    by_key = {p.posting_key: p for p in postings}
    return {
        fit.posting_key
        for fit in role_fits
        if fit.valid
        and fit.posting_key in by_key
        and not texts.from_title(by_key[fit.posting_key], fit)
    }


def kept_and_dismissed(
    verdicts: Sequence[PostingVerdict], judged: set[str], since: date | None = None
) -> tuple[int, int]:
    """Latest verdicts on postings Klarflux judged from text, without title triage.

    With ``since``, only verdicts given on or after that day count.
    """
    kept = dismissed = 0
    for key, verdict in latest_verdicts(verdicts).items():
        if key not in judged or verdict.reason == DISMISS_REASON:
            continue
        if since is not None and verdict.given_on < since:
            continue
        if verdict.verdict is Verdict.KEEP:
            kept += 1
        else:
            dismissed += 1
    return kept, dismissed


def sample_figures(
    rows: Iterable[EvaluationRow],
) -> tuple[Decimal | None, Decimal | None, date | None]:
    """Wrong share of all checked samples, of the latest sample, and its week."""
    checked: dict[date, Decimal] = {}
    wrong: dict[date, Decimal] = {}
    for row in rows:
        if row.touchpoint != SAMPLE_TOUCHPOINT or not row.final:
            continue
        if row.metric == "sample_checked_count":
            checked[row.period_start] = row.value
        elif row.metric == "sample_wrong_count":
            wrong[row.period_start] = row.value
    weeks = sorted(set(checked) & set(wrong))
    if not weeks:
        return None, None, None
    overall = _ratio(sum(wrong[w] for w in weeks), sum(checked[w] for w in weeks))
    latest = weeks[-1]
    return overall, _ratio(wrong[latest], checked[latest]), latest


def compute(
    postings: Sequence[Posting],
    role_fits: Sequence[RoleFitResult],
    verdicts: Sequence[PostingVerdict],
    events: Sequence[ApplicationEvent],
    evaluations: Sequence[EvaluationRow],
    texts: Texts,
    sorted_out_for_good: int,
    run_at: datetime,
) -> Figures:
    judged = judged_from_text(postings, role_fits, texts)
    kept, _ = kept_and_dismissed(verdicts, judged)
    since = run_at.date() - timedelta(days=WINDOW_DAYS - 1)
    recent_kept, recent_dismissed = kept_and_dismissed(verdicts, judged, since)
    to_decision, decision_to_application = split_days(postings, verdicts, events, since)
    to_shown, shown_to_decision = shown_days(postings, role_fits, verdicts, events, since)
    wrong_share, latest_wrong, week = sample_figures(evaluations)
    recall = None
    if wrong_share is not None:
        recall = _ratio(kept, kept + wrong_share * sorted_out_for_good)
    recent = [p for p in postings if in_window(p)]
    return Figures(
        run_at=run_at,
        days_to_application=days_to_application(postings, events, since),
        days_to_decision=to_decision,
        days_decision_to_application=decision_to_application,
        days_to_shown=to_shown,
        days_shown_to_decision=shown_to_decision,
        precision=_ratio(recent_kept, recent_kept + recent_dismissed),
        recall=recall,
        without_text=_ratio(sum(p.posting_key not in judged for p in recent), len(recent)),
        sample_wrong=latest_wrong,
        sample_week=week,
    )


def _values(figures: Figures) -> Mapping[str, Decimal | float | None]:
    week = figures.sample_week
    return {
        "days_to_application": figures.days_to_application,
        "days_to_decision": figures.days_to_decision,
        "days_decision_to_application": figures.days_decision_to_application,
        "days_to_shown": figures.days_to_shown,
        "days_shown_to_decision": figures.days_shown_to_decision,
        "precision_ratio": figures.precision,
        "recall_ratio": figures.recall,
        "without_text_ratio": figures.without_text,
        "sample_wrong_ratio": figures.sample_wrong,
        "sample_week_timestamp_seconds": (
            datetime(week.year, week.month, week.day, tzinfo=UTC).timestamp() if week else None
        ),
        "run_timestamp_seconds": figures.run_at.timestamp(),
    }


def render(figures: Figures) -> str:
    """The figures in the Prometheus text format; missing figures are left out."""
    lines: list[str] = []
    for name, value in _values(figures).items():
        if value is None:
            continue
        number = str(int(value)) if name.endswith("_seconds") else f"{float(value):.4f}"
        lines += [f"# TYPE {PREFIX}{name} gauge", f"{PREFIX}{name} {number}"]
    return "\n".join(lines) + "\n"


def write(path: Path, figures: Figures) -> None:
    path.write_text(render(figures), encoding="utf-8")


def publish(storage: Storage, sorted_out_for_good: int, path: str, run_at: datetime) -> None:
    """Write the figures where ``path`` is set; never fails the run, logs counts only."""
    if not path:
        return
    try:
        figures = compute(
            storage.all_postings(),
            storage.all_role_fits(),
            storage.verdicts(),
            storage.application_events(),
            storage.evaluations(),
            Texts.read(storage),
            sorted_out_for_good,
            run_at,
        )
        write(Path(path), figures)
    except Exception:
        log_event("outcome.failed")
        return
    log_event("outcome.written", series=render(figures).count("# TYPE"))
