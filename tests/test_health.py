"""Health check: a step that delivered nothing it should have makes the run partial (#308)."""

from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from klarflux.alert_texts import AlertTextStep
from klarflux.health import Finding, summary_row
from klarflux.models import RunStatus, Source
from klarflux.must_have_step import STATUS_NOT_STARTED, STATUS_RAN, MustHaveStep
from klarflux.role_fit import Step
from klarflux.run import Outcome, run_and_log
from klarflux.storage import InMemoryStorage
from tests import synthetic
from tests.fake_model import FakeModel

START = datetime(2026, 12, 7, 6, 0, tzinfo=UTC)


def clock() -> Callable[[], datetime]:
    times = iter([START, START + timedelta(seconds=42)])
    return lambda: next(times)


def no_text(source: Source, url: str) -> str | None:
    return None


def returning(result: Any) -> Callable[..., Any]:
    def factory(*args: Any) -> Any:
        return result

    return factory


def run(files: list[bytes] | None = None, **steps: Any) -> Outcome:
    files = synthetic.alert_files() if files is None else files
    factories = {name: returning(result) for name, result in steps.items()}
    return run_and_log(files, InMemoryStorage(), clock(), texts=no_text, env={}, **factories)


@pytest.fixture
def scheduled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")


def health_types(outcome: Outcome) -> list[str]:
    return [t for t in outcome.run.error_types if t.startswith("health-")]


def test_a_healthy_run_has_no_finding_and_says_so() -> None:
    outcome = run(role_fit=Step(classified=3, with_text=3))
    assert outcome.health == []
    assert health_types(outcome) == []
    assert outcome.summary_rows["Health check"].startswith("ok")


def test_role_fit_that_classified_nothing_despite_new_postings_is_a_finding() -> None:
    outcome = run(role_fit=Step())
    assert outcome.result.passed > 0
    assert health_types(outcome) == ["health-role-fit-nothing-classified"]
    assert outcome.run.status is RunStatus.PARTIAL
    assert any("role fit classified no posting" in n for n in outcome.notices)


def test_role_fit_with_its_own_error_is_not_judged_again() -> None:
    outcome = run(role_fit=Step(errors=Counter({"role-fit-model-error-529": 1})))
    assert health_types(outcome) == []


def test_role_fit_judging_postings_without_text_is_a_finding() -> None:
    """Spec *Finding postings*, metric: postings without text judged by the AI = 0 (#331)."""
    outcome = run(role_fit=Step(classified=3, with_text=1))
    assert health_types(outcome) == ["health-role-fit-without-text"]
    assert outcome.run.judged_without_text == 2


def test_role_fit_that_left_only_title_postings_to_the_triage_is_no_finding() -> None:
    assert health_types(run(role_fit=Step(without_text=4))) == []


def test_role_fit_without_new_postings_is_no_finding() -> None:
    assert health_types(run([], role_fit=Step())) == []


def test_a_step_that_did_not_run_is_not_judged() -> None:
    assert health_types(run()) == []


def test_alert_lookup_blind_to_alert_postings_is_a_finding() -> None:
    """The silent failure of 2026-12-12 to 2026-12-17 (#299): tried=0, no error."""
    outcome = run(role_fit=Step(classified=3, with_text=3), alert_texts=AlertTextStep())
    assert health_types(outcome) == ["health-alert-texts-sees-no-alert-postings"]


def test_alert_lookup_with_due_postings_and_no_lookup_is_a_finding() -> None:
    step = AlertTextStep(alert_postings=40, due=5)
    outcome = run(role_fit=Step(classified=3, with_text=3), alert_texts=step)
    assert health_types(outcome) == ["health-alert-texts-nothing-looked-up"]


@pytest.mark.parametrize(
    "step",
    [
        AlertTextStep(alert_postings=40, due=5, tried=5),
        AlertTextStep(alert_postings=40, due=5, postponed=5),
        AlertTextStep(alert_postings=40, due=0),
        AlertTextStep(errors=Counter({"alert-lookup-unreadable": 1})),
    ],
)
def test_alert_lookup_that_did_its_work_or_reported_why_not_is_no_finding(
    step: AlertTextStep,
) -> None:
    assert health_types(run(role_fit=Step(classified=3, with_text=3), alert_texts=step)) == []


def test_must_have_with_due_postings_and_no_check_is_a_finding() -> None:
    step = MustHaveStep(status=STATUS_RAN, due=4)
    outcome = run(role_fit=Step(classified=3, with_text=3), must_have=step)
    assert health_types(outcome) == ["health-must-have-nothing-checked"]


@pytest.mark.usefixtures("scheduled")
def test_must_have_skipped_in_a_scheduled_run_is_a_finding() -> None:
    step = MustHaveStep(status=STATUS_NOT_STARTED)
    outcome = run(role_fit=Step(classified=3, with_text=3), must_have=step)
    assert health_types(outcome) == ["health-must-have-skipped"]


def test_must_have_skipped_in_a_manual_run_is_no_finding() -> None:
    step = MustHaveStep(status=STATUS_NOT_STARTED)
    assert health_types(run(role_fit=Step(classified=3, with_text=3), must_have=step)) == []


@pytest.mark.usefixtures("scheduled")
def test_a_scheduled_run_that_found_nothing_is_a_finding() -> None:
    outcome = run([])
    assert health_types(outcome) == ["health-nothing-found"]
    assert outcome.run.status is RunStatus.PARTIAL


def test_a_manual_run_without_files_is_no_finding() -> None:
    assert health_types(run([])) == []


def test_the_summary_row_names_the_findings() -> None:
    finding = Finding("role-fit-nothing-classified", "notice")
    assert summary_row([finding]) == {
        "Health check": "1 finding(s): `health-role-fit-nothing-classified`"
    }


def test_the_real_alert_lookup_reports_what_it_sees() -> None:
    """The figures the rule reads are set by the step itself, not only by tests."""
    from tests import test_alert_texts as t

    storage = t.store(t.alert_posting(1), t.alert_posting(2))
    result = t.step(storage, t.FakeFetcher({}))
    assert (result.alert_postings, result.due, result.tried) == (2, 2, 2)


def test_the_real_must_have_check_reports_what_was_due() -> None:
    from tests import test_must_have as t

    store = t.store_with(t.postings(3, found_on=t.TODAY))
    found = t.step(store, FakeModel(reply=t.reply_with()), t.ENV)
    assert (found.due, found.checked) == (3, 3)
