"""Health check of a run (spec *Finding postings*, behaviour 10; #308).

A step can finish without an error and still deliver nothing it should have,
as the alert text lookup did for five days (#216, #299). After each run, every
step with a health rule compares what it delivered with what its inputs make
expectable. A failed rule is a *finding*: it counts as an error type
``health-…`` in the run log, so the run is ``partial``, and its notice says in
figures what was expected (P8: counts only, never content).

A rule only fires where the expectation is certain from the run's own inputs;
a step that hit an error, the month's AI budget or the run's time limit has
already said so and is not judged again.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from klarflux.alerts import PARSERS
from klarflux.models import RunTrigger
from klarflux.retrieval import Retrieval

PREFIX = "health-"


@dataclass(frozen=True)
class Finding:
    """A step that delivered nothing it should have; ``kind`` becomes ``health-<kind>``."""

    kind: str
    notice: str

    @property
    def error_type(self) -> str:
        return f"{PREFIX}{self.kind}"


@dataclass(frozen=True)
class Context:
    """What every health rule may compare against: the run's inputs, not a step's own view."""

    retrieval: Retrieval
    trigger: RunTrigger
    ai_capped: bool = False
    """The month's AI budget was used up at the start; AI steps made no call."""
    time_limit: bool = False
    """The run's time limit for fetching was reached."""

    @property
    def scheduled(self) -> bool:
        return self.trigger is RunTrigger.SCHEDULED

    @property
    def alert_postings_found(self) -> int:
        """Postings in today's alert e-mails, counted from the parsers wired in code."""
        sources = {source_id for source_id, _ in PARSERS.values()}
        return sum(1 for p in self.retrieval.extraction.postings if p.source_id in sources)


def retrieval_findings(context: Context) -> list[Finding]:
    """A scheduled run that found no posting at all has lost its inputs."""
    if context.scheduled and not context.retrieval.extraction.postings:
        return [
            Finding(
                "nothing-found",
                "Health check: a scheduled run found no posting at all; "
                "check the alert export and the alert buffer.",
            )
        ]
    return []


def summary_row(findings: Sequence[Finding]) -> Mapping[str, str]:
    """The health row of the run summary."""
    if not findings:
        return {"Health check": "ok: every step delivered what its inputs expected"}
    kinds = ", ".join(f"`{f.error_type}`" for f in findings)
    return {"Health check": f"{len(findings)} finding(s): {kinds}"}
