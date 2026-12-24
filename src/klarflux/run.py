"""One run: collect, retrieve, assess, rank; one row in the run log, also on failure.

Every run that reaches the sheet leaves one row in the run log (#21), also
when it fails after it has started. The steps come from the step list in
``klarflux.run_steps`` (#226); this module names none of them.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from klarflux import settings
from klarflux.budget import BUDGET, CAP_REACHED, cap_reached_notice, month_to_date, warning
from klarflux.fetching import DEADLINE, NOTICE_TIME_LIMIT
from klarflux.health import Context, Finding, retrieval_findings, summary_row
from klarflux.models import Run
from klarflux.posting_texts import Reader, run_texts
from klarflux.retrieval import Retrieval, retrieve
from klarflux.run_log import Report, build_run, now, run_trigger
from klarflux.run_steps import STEPS, Phase, findings
from klarflux.storage import Storage

Factory = Callable[..., Any]


def reports(
    steps: Mapping[str, Any], phases: Sequence[Phase] = tuple(Phase)
) -> list[tuple[str, Report]]:
    """CI log event and report of each step in the given phases that ran, in running order."""
    return [
        (entry.event, entry.report(steps[entry.name]))
        for entry in STEPS
        if entry.phase in phases and entry.name in steps
    ]


@dataclass
class Outcome:
    """Everything one run produced, for logging and the summary."""

    result: Retrieval
    run: Run
    steps: dict[str, Any]
    """The result of every step, by step name."""
    settings: list[str] = field(default_factory=list)
    """Notices on environment numbers that are invalid and replaced by their default."""
    fetch_time_limit_reached: bool = False
    """True where the run's time limit for fetching skipped remaining fetches (#231)."""
    budget: list[str] = field(default_factory=list)
    """The notice on the month's AI cost from 80 % of the cap on, or that it is used up (#23)."""
    health: list[Finding] = field(default_factory=list)
    """Steps that delivered nothing they should have (#308)."""

    def reports(self, phases: Sequence[Phase] = tuple(Phase)) -> list[tuple[str, Report]]:
        return reports(self.steps, phases)

    @property
    def summary_rows(self) -> dict[str, str]:
        """Status rows of the steps for the run summary (#249)."""
        rows = {label: v for _, r in self.reports() for label, v in r.summary.items()}
        return {**summary_row(self.health), **rows}

    @property
    def notices(self) -> list[str]:
        limit = [NOTICE_TIME_LIMIT] if self.fetch_time_limit_reached else []
        steps = (n for _, r in self.reports() for n in r.notices)
        health = (f.notice for f in self.health)
        return [*health, *self.settings, *self.budget, *limit, *steps]


def _run_phase(
    phase: Phase,
    factories: Mapping[str, Factory | None],
    steps: dict[str, Any],
    *args: Any,
) -> None:
    """Run the steps of one phase; a step without a factory gives its empty result."""
    for entry in STEPS:
        if entry.phase is phase:
            factory = factories.get(entry.name)
            steps[entry.name] = factory(*args) if factory else entry.empty()


def _final_steps(
    storage: Storage,
    today: date,
    known_before: set[str],
    result: Retrieval,
    collectors: Sequence[Any],
) -> dict[str, Any]:
    from klarflux.shortlist_step import run_step as rank
    from klarflux.source_status import run_step as status

    attempted: set[str] = set().union(*(c.attempted for c in collectors))
    failed = dict(result.extraction.failed)
    for c in collectors:
        failed.update(c.failed)
    return {
        "shortlist": rank(storage, today),
        "source_status": status(storage, today, known_before, attempted, failed),
    }


def run_and_log(
    files: Iterable[bytes],
    storage: Storage,
    clock: Callable[[], datetime] = now,
    texts: Reader | None = None,
    env: Mapping[str, str] | None = None,
    **factories: Factory | None,
) -> Outcome:
    """Run all steps of a run; append one row to the run log, also on failure.

    If any step raises, the row is ``failed`` and holds the figures and AI cost
    of the steps that finished before; then the error is raised again (#200).

    ``factories`` holds one factory per step name of the step list; a step
    without a factory does not run. The steps that read posting texts share
    one reader (#219), built from the environment unless ``texts`` is given.
    ``env`` defaults to the process environment; every invalid number in it is
    named once in the notices (#225). All fetches of the run share the time
    limit ``KLARFLUX_FETCH_MAX_MINUTES`` (#231). The AI steps of the run share
    what is left of the month's AI budget ``KLARFLUX_MONTHLY_BUDGET_EUR``; when
    nothing is left at the start, they make no model call, every other step
    runs, and the row counts ``budget-cap-reached`` (#23).
    """
    unknown = set(factories) - {e.name for e in STEPS if e.phase is not Phase.FINAL}
    if unknown:
        raise TypeError(f"unknown steps: {', '.join(sorted(unknown))}")
    env = os.environ if env is None else env
    started_at = clock()
    steps: dict[str, Any] = {}
    done: list[Retrieval] = []
    cap = settings.value(env, settings.MONTHLY_BUDGET_EUR)
    try:
        spent = month_to_date(storage.run_costs(), started_at)
    except Exception as failure:
        storage.append_run(build_run(None, started_at, clock(), failure))
        raise
    capped = [Report(errors={CAP_REACHED: 1})] if spent >= cap else []
    BUDGET.start(max(cap - spent, Decimal(0)))
    DEADLINE.start(settings.value(env, settings.FETCH_MAX_MINUTES))
    try:
        result = _run_steps(files, storage, started_at.date(), texts, env, factories, steps, done)
    except Exception as failure:
        reported = [*capped, *(r for _, r in reports(steps))]
        retrieved = done[0] if done else None
        queried = _sources_queried(retrieved, steps)
        run = build_run(retrieved, started_at, clock(), failure, reported, queried)
        storage.append_run(run)
        raise
    context = Context(result, run_trigger(), bool(capped), DEADLINE.reached)
    ran = {name for name, factory in factories.items() if factory}
    health = [*retrieval_findings(context), *findings(steps, ran, context)]
    run = build_run(
        result,
        started_at,
        clock(),
        reports=[*capped, *(r for _, r in reports(steps)), _health_report(health)],
        sources_queried=_sources_queried(result, steps),
    )
    storage.append_run(run)
    budget = [cap_reached_notice(spent, cap)] if capped else warning(spent + run.cost_eur, cap)
    return Outcome(result, run, steps, settings.notices(env), DEADLINE.reached, budget, health)


def _health_report(health: Sequence[Finding]) -> Report:
    """Each finding is an error type of the run, so the run is ``partial`` (#308)."""
    return Report(errors={f.error_type: 1 for f in health})


def _collectors(steps: Mapping[str, Any]) -> list[Any]:
    return [steps[e.name] for e in STEPS if e.phase is Phase.COLLECT and e.name in steps]


def _sources_queried(result: Retrieval | None, steps: Mapping[str, Any]) -> int:
    collectors = _collectors(steps)
    collected_ids = {p.source_id for c in collectors for p in c.postings}
    alerts = {p.source_id for p in result.extraction.postings} if result else set()
    return len(alerts - collected_ids) + sum(int(c.sources) for c in collectors)


def _run_steps(
    files: Iterable[bytes],
    storage: Storage,
    today: date,
    texts: Reader | None,
    env: Mapping[str, str],
    factories: Mapping[str, Factory | None],
    steps: dict[str, Any],
    done: list[Retrieval],
) -> Retrieval:
    """Run every step in order; ``steps`` and ``done`` hold what finished, also on failure."""
    known_before = storage.known_posting_keys()
    _run_phase(Phase.INTAKE, factories, steps, storage, today)
    _run_phase(Phase.COLLECT, factories, steps, storage, today)
    collectors = _collectors(steps)
    collected = [p for c in collectors for p in c.postings]
    result = retrieve(files, storage, today=today, extra=collected)
    done.append(result)
    reading = {e.name for e in STEPS if e.phase is Phase.TEXTS}
    if texts is None and any(factories.get(name) for name in reading):
        texts = run_texts(env)
    for entry in STEPS:
        factory = factories.get(entry.name)
        if entry.phase is Phase.ASSESS:
            steps[entry.name] = factory(storage, today) if factory else entry.empty()
        elif entry.phase is Phase.TEXTS:
            if factory is None or texts is None:
                steps[entry.name] = entry.empty()
            else:
                steps[entry.name] = factory(storage, today, texts)
    steps.update(_final_steps(storage, today, known_before, result, collectors))
    _run_phase(Phase.SHADOW, factories, steps, storage, today)
    return result
