"""Retrieval run: extract postings from the alert buffer, keep new ones, store them.

Hands over every passed posting that is not yet in the review queue, so an
interrupted run heals itself in the next one.

Every run that reaches the sheet leaves one row in the run log (#21), also
when it fails after it has started. Every run, including one that fails
before it reaches the sheet, writes a summary on its workflow run page (#20).

Usage: ``python -m klarflux.retrieve`` with ``KLARFLUX_BUFFER_FOLDER_ID`` and
``KLARFLUX_SHEET_ID`` set. Logs counts only (P8).

New postings pass coarse qualification with the active keyword rules (#13);
only passed postings are handed over to the review queue. Afterwards, postings
without role fit are classified in shadow mode (#82), and new verdicts from
the verdict inbox are taken over (#94); these steps never fail the run and
report what is missing.
"""

from __future__ import annotations

import os
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal

from klarflux.alerts import Extraction, extract
from klarflux.logging import log_event
from klarflux.models import CoarseOutcome, ReviewItem, Run, RunStatus, RunTrigger
from klarflux.role_fit import Step
from klarflux.rules import qualify
from klarflux.storage import Storage
from klarflux.summary import write as write_summary
from klarflux.verdicts import VerdictStep


@dataclass
class Retrieval:
    extraction: Extraction
    known: int = 0
    new: int = 0
    handed_over: int = 0
    filtered: int = 0
    filtered_by_rule: Counter[str] = field(default_factory=Counter)

    @property
    def passed(self) -> int:
        return self.new - self.filtered


def retrieve(files: Iterable[bytes], storage: Storage, today: date | None = None) -> Retrieval:
    extraction = extract(files)
    known_keys = storage.known_posting_keys()
    rules = storage.active_rules()
    new = [
        qualify(posting, rules)
        for posting in extraction.postings
        if posting.posting_key not in known_keys
    ]
    filtered = [p for p in new if p.outcome is CoarseOutcome.FILTERED]
    storage.append_postings(new)
    handed_over_on = today or datetime.now(UTC).date()
    items = [ReviewItem.from_posting(p, handed_over_on) for p in storage.awaiting_hand_over()]
    storage.hand_over(items)
    return Retrieval(
        extraction=extraction,
        known=len(extraction.postings) - len(new),
        new=len(new),
        handed_over=len(items),
        filtered=len(filtered),
        filtered_by_rule=Counter(rule_id for p in filtered for rule_id in p.rule_ids),
    )


def report(result: Retrieval, invalid_rows: int = 0, foreign_tabs: int = 0) -> None:
    e = result.extraction
    log_event(
        "postings.retrieve",
        files=e.files,
        postings=len(e.postings),
        duplicates=e.duplicates,
        known=result.known,
        new=result.new,
        filtered=result.filtered,
        handed_over=result.handed_over,
        unsupported=e.unsupported,
        errors=sum(e.errors.values()),
        invalid_rows=invalid_rows,
        foreign_tabs=foreign_tabs,
        **{f"error_{kind}": count for kind, count in sorted(e.errors.items())},
    )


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
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        return RunTrigger.SCHEDULED
    return RunTrigger.MANUAL


def build_run(
    result: Retrieval | None,
    started_at: datetime,
    finished_at: datetime,
    failure: Exception | None = None,
    step: Step | None = None,
    verdicts: VerdictStep | None = None,
) -> Run:
    """The run log row: technical figures only (P8)."""
    if failure is not None or result is None:
        kind = error_type(failure) if failure is not None else "unknown"
        return failed_run(started_at, finished_at, kind)
    e = result.extraction
    kinds = Counter(e.errors)
    if step is not None:
        kinds.update(step.errors)
    if verdicts is not None:
        kinds.update(verdicts.errors)
    errors = sum(kinds.values())
    return Run(
        run_id=run_id(started_at),
        trigger=run_trigger(),
        started_at=started_at,
        finished_at=finished_at,
        status=RunStatus.PARTIAL if errors else RunStatus.SUCCEEDED,
        sources_queried=len({p.source_id for p in e.postings}),
        postings_found=len(e.postings),
        postings_new=result.new,
        postings_passed=result.passed,
        postings_filtered=result.filtered,
        filtered_by_rule=dict(sorted(result.filtered_by_rule.items())),
        errors=errors,
        error_types=tuple(identifier(kind) for kind in sorted(kinds)),
        cost_eur=(step.cost_eur if step else Decimal(0)).quantize(Decimal("0.0001")),
        postings_classified=step.classified if step else 0,
        verdicts_taken_over=verdicts.taken_over if verdicts else 0,
        verdict_lines_invalid=verdicts.invalid if verdicts else 0,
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


def now() -> datetime:
    return datetime.now(UTC)


def run_and_log(
    files: Iterable[bytes],
    storage: Storage,
    clock: Callable[[], datetime] = now,
    role_fit: Callable[[Storage, date], Step] | None = None,
    verdicts: Callable[[Storage, date], VerdictStep] | None = None,
) -> tuple[Retrieval, Run, Step, VerdictStep]:
    """Run retrieval, role fit and verdicts; append one row to the run log, also on failure."""
    started_at = clock()
    try:
        result = retrieve(files, storage, today=started_at.date())
    except Exception as failure:
        storage.append_run(build_run(None, started_at, clock(), failure))
        raise
    step = role_fit(storage, started_at.date()) if role_fit else Step()
    taken = verdicts(storage, started_at.date()) if verdicts else VerdictStep()
    run = build_run(result, started_at, clock(), step=step, verdicts=taken)
    storage.append_run(run)
    return result, run, step, taken


def role_fit_step(storage: Storage, today: date) -> Step:
    from klarflux.ai import model_from_env
    from klarflux.google_drive import read_document
    from klarflux.role_fit import run_step

    return run_step(storage, today, os.environ, read_document, model_from_env)


def verdict_step(storage: Storage, today: date) -> VerdictStep:
    from klarflux.google_drive import read_document
    from klarflux.verdicts import run_step

    return run_step(storage, today, os.environ, read_document)


def connect(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
    from klarflux.google_drive import buffer_files
    from klarflux.sheets import GoogleSheetsApi, SheetsStorage

    storage = SheetsStorage(GoogleSheetsApi(sheet_id))
    storage.ensure_structure()
    return buffer_files(folder_id), storage


def main(
    connector: Callable[[str, str], tuple[Iterable[bytes], Storage]] = connect,
    role_fit: Callable[[Storage, date], Step] | None = role_fit_step,
    verdicts: Callable[[Storage, date], VerdictStep] | None = verdict_step,
) -> int:
    started_at = now()
    folder_id = os.environ.get("KLARFLUX_BUFFER_FOLDER_ID", "")
    sheet_id = os.environ.get("KLARFLUX_SHEET_ID", "")
    if not folder_id or not sheet_id:
        log_event("postings.retrieve.config_missing")
        write_summary(failed_run(started_at, now(), "config-missing"))
        return 1
    try:
        files, storage = connector(folder_id, sheet_id)
        result, run, step, taken = run_and_log(files, storage, role_fit=role_fit, verdicts=verdicts)
    except Exception as failure:
        write_summary(build_run(None, started_at, now(), failure))
        raise
    foreign_tabs = getattr(storage, "foreign_tabs", 0)
    report(result, invalid_rows=getattr(storage, "invalid_rows", 0), foreign_tabs=foreign_tabs)
    log_event("postings.role_fit", classified=step.classified, notices=len(step.notices))
    log_event(
        "postings.verdicts",
        taken_over=taken.taken_over,
        invalid=taken.invalid,
        notices=len(taken.notices),
    )
    write_summary(
        run,
        handed_over=result.handed_over,
        foreign_tabs=foreign_tabs,
        notices=[*step.notices, *taken.notices],
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
