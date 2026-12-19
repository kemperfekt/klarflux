"""A new step is one entry in the step list; run and run log take it in unchanged (#226)."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from klarflux import run
from klarflux.models import RunStatus, Source
from klarflux.posting_texts import Reader
from klarflux.run import Factory, run_and_log
from klarflux.run_log import Report
from klarflux.run_steps import STEPS, Phase, StepEntry
from klarflux.storage import InMemoryStorage, Storage
from tests import synthetic
from tests.fake_model import FakeModel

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


# A failing step still leaves one run log row with figures and cost (#200).


def failing_write(store: InMemoryStorage, method: str) -> InMemoryStorage:
    def fail(*args: object, **kwargs: object) -> None:
        raise TimeoutError("sheet did not answer")

    setattr(store, method, fail)
    return store


def no_text(source: Source, url: str) -> str | None:
    return None


def role_fit_case() -> tuple[InMemoryStorage, Factory]:
    from klarflux.role_fit import run_step
    from tests import test_role_fit as t

    def factory(storage: Storage, today: date, texts: Reader) -> Any:
        return run_step(storage, today, t.ENV, lambda _: t.document(), FakeModel, t.text)

    return InMemoryStorage(sources=[t.SITEMAP_SOURCE], postings=t.postings(3)), factory


def work_model_case() -> tuple[InMemoryStorage, Factory]:
    from klarflux.models import Decision
    from klarflux.work_model import run_step
    from tests import test_work_model as t

    def factory(storage: Storage, today: date, texts: Reader) -> Any:
        model = FakeModel(reply=t.levels("good"))
        return run_step(storage, today, t.ENV, lambda _: t.document(), lambda: model)

    store = InMemoryStorage(postings=[t.item(1)], stored_verdicts=[t.verdict(1, Decision.APPLY)])
    return store, factory


def role_names_case() -> tuple[InMemoryStorage, Factory]:
    from klarflux.role_names import run_step
    from tests import test_role_names as t

    def factory(storage: Storage, today: date, texts: Reader) -> Any:
        model = t.replies({"id": 1, "same_as": "Solutions Engineer", "reason": "Same."})
        inbox = t.reader(t.line(name="Solutions Engineer"))
        return run_step(storage, t.TODAY, t.env(), inbox, lambda: model)

    return InMemoryStorage(postings=[t.item(1)], stored_verdicts=[t.apply(1)]), factory


def must_have_case() -> tuple[InMemoryStorage, Factory]:
    from klarflux.must_have_step import run_step
    from tests import test_must_have as t

    def factory(storage: Storage, today: date, texts: Reader) -> Any:
        model = FakeModel(reply=t.reply_with())
        return run_step(storage, today, t.ENV, lambda: model, lambda s, url: "Synthetic text.")

    return t.store_with(t.postings(1, found_on=START.date())), factory


AI_STEPS = {
    "role_fit": (role_fit_case, "append_role_fits", "role-fit-unwritable"),
    "work_models": (work_model_case, "append_work_models", "work-model-unwritable"),
    "role_names": (role_names_case, "append_role_name_matches", "role-names-unwritable"),
    "must_have": (must_have_case, "append_must_have_checks", "must-have-unwritable"),
}


@pytest.mark.parametrize("name", sorted(AI_STEPS))
def test_an_ai_step_keeps_its_cost_when_its_write_fails(name: str) -> None:
    case, method, kind = AI_STEPS[name]
    store, factory = case()
    failing_write(store, method)
    run_and_log([], store, ticking_clock(), texts=no_text, env={}, **{name: factory})
    (logged,) = store.runs
    assert logged.status is RunStatus.PARTIAL
    assert kind in logged.error_types
    assert logged.cost_eur > 0


@pytest.mark.parametrize("name", [e.name for e in STEPS if e.phase is not Phase.FINAL], ids=str)
def test_any_failing_step_leaves_a_failed_row_and_raises(name: str) -> None:
    def broken(*args: object) -> None:
        raise TimeoutError("sheet did not answer")

    store = InMemoryStorage()
    with pytest.raises(TimeoutError):
        run_and_log(
            synthetic.alert_files(), store, ticking_clock(), texts=no_text, env={}, **{name: broken}
        )
    (logged,) = store.runs
    assert logged.status is RunStatus.FAILED
    assert "timeouterror" in logged.error_types
    assert logged.finished_at == START + timedelta(seconds=42)
    entry = next(e for e in STEPS if e.name == name)
    if entry.phase in (Phase.ASSESS, Phase.TEXTS):
        assert logged.postings_found > 0


def test_a_failing_final_step_keeps_the_cost_of_earlier_steps() -> None:
    store, factory = role_fit_case()
    failing_write(store, "replace_source_status")
    with pytest.raises(TimeoutError):
        run_and_log(
            synthetic.alert_files(), store, ticking_clock(), texts=no_text, role_fit=factory
        )
    (logged,) = store.runs
    assert logged.status is RunStatus.FAILED
    assert "timeouterror" in logged.error_types
    assert logged.postings_classified > 0
    assert logged.postings_found > 0
    assert logged.cost_eur > 0


def test_a_failure_reading_the_known_postings_leaves_a_failed_row() -> None:
    store = InMemoryStorage()
    failing_write(store, "known_posting_keys")
    with pytest.raises(TimeoutError):
        run_and_log(synthetic.alert_files(), store, ticking_clock())
    (logged,) = store.runs
    assert logged.status is RunStatus.FAILED


def test_summary_says_whether_the_must_have_check_ran() -> None:
    outcome = run_and_log(synthetic.alert_files(), InMemoryStorage(), ticking_clock())
    assert outcome.summary_rows["Must-have check"] == "not run: step not part of this run"
    store, factory = must_have_case()
    outcome = run_and_log([], store, ticking_clock(), texts=no_text, env={}, must_have=factory)
    assert outcome.summary_rows["Must-have check"] == "ran"


def test_fetches_beyond_the_time_limit_are_skipped_with_a_notice() -> None:
    from klarflux import career_sitemap
    from klarflux.fetching import DEADLINE, NOTICE_TIME_LIMIT
    from tests.test_career_sitemap import FakeFetcher, responses, source

    fetcher = FakeFetcher(responses())
    env = {"KLARFLUX_FETCH_MAX_MINUTES": "0"}

    def sitemaps(storage: Storage, today: date) -> Any:
        return career_sitemap.run_step(storage, today, env, fetcher)

    try:
        outcome = run_and_log(
            synthetic.alert_files(),
            InMemoryStorage(sources=[source()]),
            clock=ticking_clock(),
            env=env,
            sitemaps=sitemaps,
        )
    finally:
        DEADLINE.stop()
    assert fetcher.requested == []
    assert outcome.run.status is not RunStatus.FAILED
    assert NOTICE_TIME_LIMIT in outcome.notices


def test_a_run_within_the_time_limit_has_no_notice() -> None:
    from klarflux.fetching import NOTICE_TIME_LIMIT

    outcome = run_and_log(synthetic.alert_files(), InMemoryStorage(), clock=ticking_clock(), env={})
    assert NOTICE_TIME_LIMIT not in outcome.notices
