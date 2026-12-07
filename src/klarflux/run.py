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
from typing import Any

from klarflux import settings
from klarflux.models import Run
from klarflux.posting_texts import Reader, run_texts
from klarflux.retrieval import Retrieval, retrieve
from klarflux.run_log import Report, build_run, now
from klarflux.run_steps import STEPS, Phase
from klarflux.storage import Storage

Factory = Callable[..., Any]


def reports(
    steps: Mapping[str, Any], phases: Sequence[Phase] = tuple(Phase)
) -> list[tuple[str, Report]]:
    """CI log event and report of each step in the given phases, in running order."""
    return [
        (entry.event, entry.report(steps[entry.name])) for entry in STEPS if entry.phase in phases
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

    def reports(self, phases: Sequence[Phase] = tuple(Phase)) -> list[tuple[str, Report]]:
        return reports(self.steps, phases)

    @property
    def notices(self) -> list[str]:
        return [*self.settings, *(n for _, r in self.reports() for n in r.notices)]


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
    from klarflux.shortlist import run_step as rank
    from klarflux.source_status import run_step as status

    attempted: set[str] = set().union(*(c.attempted for c in collectors))
    failed = dict(result.extraction.failed)
    for c in collectors:
        failed.update(c.failed)
    return {
        "shortlist": rank(storage),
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

    ``factories`` holds one factory per step name of the step list; a step
    without a factory does not run. The steps that read posting texts share
    one reader (#219), built from the environment unless ``texts`` is given.
    ``env`` defaults to the process environment; every invalid number in it is
    named once in the notices (#225).
    """
    unknown = set(factories) - {e.name for e in STEPS if e.phase is not Phase.FINAL}
    if unknown:
        raise TypeError(f"unknown steps: {', '.join(sorted(unknown))}")
    env = os.environ if env is None else env
    started_at = clock()
    today = started_at.date()
    known_before = storage.known_posting_keys()
    steps: dict[str, Any] = {}
    _run_phase(Phase.INTAKE, factories, steps, storage, today)
    _run_phase(Phase.COLLECT, factories, steps, storage, today)
    collectors = [steps[e.name] for e in STEPS if e.phase is Phase.COLLECT]
    collected = [p for c in collectors for p in c.postings]
    try:
        result = retrieve(files, storage, today=today, extra=collected)
    except Exception as failure:
        storage.append_run(build_run(None, started_at, clock(), failure))
        raise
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
    collected_ids = {p.source_id for p in collected}
    alert_sources = {p.source_id for p in result.extraction.postings} - collected_ids
    run = build_run(
        result,
        started_at,
        clock(),
        reports=[r for _, r in reports(steps)],
        sources_queried=len(alert_sources) + sum(c.sources for c in collectors),
    )
    storage.append_run(run)
    return Outcome(result, run, steps, settings.notices(env))
