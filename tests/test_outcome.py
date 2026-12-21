"""Public outcome figures (docs/product/outcome-kpis.md)."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from klarflux.models import (
    ApplicationEvent,
    ApplicationStatus,
    Decision,
    EvaluationRow,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Verdict,
)
from klarflux.outcome import (
    NAMES,
    PREFIX,
    Figures,
    compute,
    publish,
    render,
)
from klarflux.outcome_times import days_to_application, shown_days, split_days
from klarflux.storage import InMemoryStorage
from klarflux.title_triage import DISMISS_REASON, Texts
from tests.factories import posting

DAY = date(2026, 12, 14)
RUN_AT = datetime(2026, 12, 21, 6, 0, tzinfo=UTC)
TEXT_SOURCE = "example-board"
TEXTS = Texts(sources=frozenset({TEXT_SOURCE}))


def post(number: int, source: str = TEXT_SOURCE, found_on: date = DAY) -> Posting:
    url = f"https://jobs.example.com/{number}"
    return posting(posting_key=url, url=url, source_id=source, found_on=found_on)


def fit(number: int, value: str = "fits") -> RoleFitResult:
    return RoleFitResult(
        posting_key=f"https://jobs.example.com/{number}",
        classified_on=DAY,
        fit=RoleFit(value),
        reason="Synthetic reason.",
        model="synthetic-model",
        profile_version="v1",
    )


def verdict(number: int, value: str, reason: str | None = None) -> PostingVerdict:
    return PostingVerdict(
        posting_key=f"https://jobs.example.com/{number}",
        given_on=DAY,
        verdict=Verdict(value),
        reason=reason,
        taken_over_on=DAY,
    )


def applied(number: int, given_on: date) -> ApplicationEvent:
    return ApplicationEvent(
        posting_key=f"https://jobs.example.com/{number}",
        given_on=given_on,
        status=ApplicationStatus.APPLIED,
        taken_over_on=given_on,
    )


def sample(monday: date, checked: int, wrong: int) -> list[EvaluationRow]:
    return [
        EvaluationRow(
            evaluated_on=monday,
            period_start=monday,
            period_end=monday,
            final=True,
            touchpoint="sorted-out-sample",
            arm="champion",
            subject="all",
            metric=metric,
            value=Decimal(value),
            n=checked,
        )
        for metric, value in (("sample_checked_count", checked), ("sample_wrong_count", wrong))
    ]


def apply_verdict(number: int, given_on: date) -> PostingVerdict:
    return PostingVerdict(
        posting_key=f"https://jobs.example.com/{number}",
        given_on=given_on,
        verdict=Verdict.KEEP,
        decision=Decision.APPLY,
        taken_over_on=given_on,
    )


def test_days_to_application_averages_from_first_finding_to_first_applied() -> None:
    postings = [post(1, found_on=date(2026, 12, 1)), post(2, found_on=date(2026, 12, 10))]
    events = [
        applied(1, date(2026, 12, 5)),
        applied(1, date(2026, 12, 9)),
        applied(2, date(2026, 12, 12)),
    ]
    assert days_to_application(postings, events) == Decimal(3)
    assert days_to_application(postings, []) is None


def test_precision_counts_only_postings_judged_from_text_without_title_triage() -> None:
    postings = [post(1), post(2), post(3), post(4, source="example-alert")]
    figures = compute(
        postings,
        [fit(1), fit(2), fit(3), fit(4)],
        [
            verdict(1, "keep"),
            verdict(2, "keep"),
            verdict(3, "dismiss"),
            verdict(4, "dismiss", DISMISS_REASON),
        ],
        [],
        [],
        TEXTS,
        0,
        RUN_AT,
    )
    assert figures.precision is not None
    assert round(figures.precision, 4) == Decimal("0.6667")


def test_recall_estimates_misses_from_all_checked_samples() -> None:
    postings = [post(n) for n in range(1, 7)]
    rows = sample(date(2026, 12, 7), 20, 1) + sample(date(2026, 12, 14), 20, 1)
    figures = compute(
        postings,
        [fit(n) for n in range(1, 7)],
        [verdict(n, "keep") for n in range(1, 7)],
        [],
        rows,
        TEXTS,
        200,
        RUN_AT,
    )
    # 6 kept; 2 of 40 wrong over 200 sorted out for good = 10 missed; 6 / 16.
    assert figures.recall == Decimal("0.375")
    assert figures.sample_wrong == Decimal("0.05")
    assert figures.sample_week == date(2026, 12, 14)


def test_recall_is_missing_without_a_checked_sample() -> None:
    figures = compute([post(1)], [fit(1)], [verdict(1, "keep")], [], [], TEXTS, 50, RUN_AT)
    assert figures.recall is None


def test_without_text_share_counts_recent_postings_without_a_role_fit_from_text() -> None:
    postings = [post(1), post(2, source="example-alert"), post(3, found_on=date(2026, 11, 1))]
    figures = compute(postings, [fit(1), fit(2)], [], [], [], TEXTS, 0, RUN_AT)
    assert figures.without_text == Decimal("0.5")


def test_payload_holds_only_known_series_with_numbers() -> None:
    payload = render(
        Figures(
            run_at=RUN_AT,
            days_to_application=Decimal("4.5"),
            days_to_decision=Decimal("1.5"),
            days_decision_to_application=Decimal("3"),
            days_to_shown=Decimal("1"),
            days_shown_to_decision=Decimal("0.5"),
            precision=Decimal("0.75"),
            recall=Decimal("0.6"),
            without_text=Decimal("0.4"),
            sample_wrong=Decimal("0.05"),
            sample_week=DAY,
        )
    )
    line = re.compile(rf"^{PREFIX}([a-z_]+) (-?\d+(\.\d+)?)$")
    names = []
    for text in payload.splitlines():
        if text.startswith("# TYPE "):
            continue
        found = line.match(text)
        assert found, text
        names.append(found[1])
    assert sorted(names) == sorted(NAMES)
    assert f"{PREFIX}run_timestamp_seconds {int(RUN_AT.timestamp())}" in payload


def test_payload_carries_no_content_from_the_sheet(tmp_path: Path) -> None:
    storage = InMemoryStorage()
    storage.postings = [post(1)]
    storage.role_fits = [fit(1)]
    target = tmp_path / "figures.prom"
    publish(storage, 0, str(target), RUN_AT)
    payload = target.read_text(encoding="utf-8")
    for text in ("example.com", "Product Manager", "Example Analytics", "Synthetic"):
        assert text not in payload
    assert "{" not in payload


def test_publish_without_path_writes_nothing(tmp_path: Path) -> None:
    publish(InMemoryStorage(), 0, "", RUN_AT)
    assert list(tmp_path.iterdir()) == []


def test_precision_counts_only_verdicts_of_the_last_30_days() -> None:
    old = PostingVerdict(
        posting_key="https://jobs.example.com/2",
        given_on=date(2026, 11, 1),
        verdict=Verdict.DISMISS,
        taken_over_on=date(2026, 11, 1),
    )
    figures = compute(
        [post(1), post(2)], [fit(1), fit(2)], [verdict(1, "keep"), old], [], [], TEXTS, 0, RUN_AT
    )
    assert figures.precision == Decimal(1)


def test_days_to_application_counts_only_applications_of_the_window() -> None:
    postings = [post(1, found_on=date(2026, 10, 1)), post(2, found_on=date(2026, 12, 10))]
    events = [applied(1, date(2026, 11, 1)), applied(2, date(2026, 12, 11))]
    figures = compute(postings, [], [], events, [], TEXTS, 0, RUN_AT)
    assert figures.days_to_application == Decimal(1)


def test_split_days_separates_decision_and_sending() -> None:
    postings = [post(1, found_on=date(2026, 12, 10)), post(2, found_on=date(2026, 12, 12))]
    verdicts = [apply_verdict(1, date(2026, 12, 12)), apply_verdict(2, date(2026, 12, 12))]
    events = [applied(1, date(2026, 12, 15)), applied(2, date(2026, 12, 13))]
    to_decision, to_applied = split_days(postings, verdicts, events, date(2026, 11, 22))
    assert (to_decision, to_applied) == (Decimal(1), Decimal(2))


def test_shown_days_split_the_time_before_the_decision() -> None:
    postings = [post(1, found_on=date(2026, 12, 10)), post(2, found_on=date(2026, 12, 12))]
    fits = [
        fit(1, "does_not_fit").model_copy(update={"classified_on": date(2026, 12, 10)}),
        fit(1).model_copy(update={"classified_on": date(2026, 12, 13)}),
    ]
    # Posting 2 has no role fit: it went to the title triage when found.
    verdicts = [apply_verdict(1, date(2026, 12, 14)), apply_verdict(2, date(2026, 12, 14))]
    events = [applied(1, date(2026, 12, 15)), applied(2, date(2026, 12, 15))]
    to_shown, to_decision = shown_days(postings, fits, verdicts, events, date(2026, 11, 22))
    assert (to_shown, to_decision) == (Decimal("1.5"), Decimal("1.5"))
