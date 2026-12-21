"""The run log (#21): one row per run, technical figures only (P8).

The row knows no individual step: every step of a run contributes its errors,
cost and figures as a ``Report`` (#226), so a new step changes the step list
and its own module, not this one.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

from klarflux.models import Run, RunStatus, RunTrigger
from klarflux.retrieval import Retrieval


@dataclass(frozen=True)
class Report:
    """What one step contributes to the run log, the CI log and the summary."""

    fields: Mapping[str, int] = field(default_factory=dict)
    """Figures for the run log row, by column."""
    log: Mapping[str, int] = field(default_factory=dict)
    """Figures for the step's CI log event."""
    notices: Sequence[str] = ()
    errors: Mapping[str, int] = field(default_factory=dict)
    cost_eur: Decimal = Decimal(0)
    summary: Mapping[str, str] = field(default_factory=dict)
    """Status rows for the run summary only, by label; technical text, never content (P8)."""


def identifier(text: str) -> str:
    """Turn an error kind or exception name into an identifier for the run log."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "unknown"


def error_type(failure: BaseException) -> str:
    """Exception name plus HTTP status where the exception carries one."""
    status = getattr(failure, "status_code", None)
    if not isinstance(status, int):
        status = getattr(getattr(failure, "resp", None), "status", None)
    name = type(failure).__name__
    return identifier(f"{name}-{status}" if isinstance(status, int) else name)


def run_id(now: datetime) -> str:
    github_run = os.environ.get("GITHUB_RUN_ID")
    if github_run:
        return identifier(f"gh-{github_run}-{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}")
    return f"local-{now:%Y%m%d-%H%M%S}"


def run_trigger() -> RunTrigger:
    """Scheduled runs are started by the alert export (ADR-0037) or a GitHub schedule."""
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        return RunTrigger.SCHEDULED
    if os.environ.get("KLARFLUX_RUN_TRIGGER") == RunTrigger.SCHEDULED:
        return RunTrigger.SCHEDULED
    return RunTrigger.MANUAL


def now() -> datetime:
    return datetime.now(UTC)


def build_run(
    result: Retrieval | None,
    started_at: datetime,
    finished_at: datetime,
    failure: Exception | None = None,
    reports: Sequence[Report] = (),
    sources_queried: int | None = None,
) -> Run:
    """The run log row: technical figures only (P8).

    A run with ``failure`` is ``failed`` and keeps the figures and cost of the
    steps done before it (#200); without retrieval, its figures stay zero.
    ``sources_queried`` defaults to the sources of the alert postings.
    """
    if failure is None and result is None:
        return failed_run(started_at, finished_at, "unknown")
    kinds: Counter[str] = Counter(result.extraction.errors if result else ())
    for report in reports:
        kinds.update(report.errors)
    if failure is not None:
        kinds[error_type(failure)] += 1
    errors = sum(kinds.values())
    figures: dict[str, int] = {}
    for report in reports:
        figures.update(report.fields)
    retrieval: dict[str, object] = {}
    if result is not None:
        e = result.extraction
        retrieval = {
            "sources_queried": len({p.source_id for p in e.postings}),
            "postings_found": len(e.postings),
            "postings_new": result.new,
            "postings_passed": result.passed,
            "postings_filtered": result.filtered,
            "filtered_by_rule": dict(sorted(result.filtered_by_rule.items())),
            "alert_findings_recorded": result.alert_findings,
        }
    if sources_queried is not None:
        retrieval["sources_queried"] = sources_queried
    if failure is not None:
        status = RunStatus.FAILED
    else:
        status = RunStatus.PARTIAL if errors else RunStatus.SUCCEEDED
    return Run.model_validate(
        {
            "run_id": run_id(started_at),
            "trigger": run_trigger(),
            "started_at": started_at,
            "finished_at": finished_at,
            "status": status,
            "errors": errors,
            "error_types": tuple(identifier(kind) for kind in sorted(kinds)),
            "cost_eur": sum((r.cost_eur for r in reports), Decimal(0)).quantize(Decimal("0.0001")),
            **retrieval,
            **figures,
        }
    )


def failed_run(started_at: datetime, finished_at: datetime, kind: str) -> Run:
    return Run(
        run_id=run_id(started_at),
        trigger=run_trigger(),
        started_at=started_at,
        finished_at=finished_at,
        status=RunStatus.FAILED,
        errors=1,
        error_types=(identifier(kind),),
    )
