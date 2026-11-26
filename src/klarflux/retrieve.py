"""Retrieval run: extract postings from the alert buffer, keep new ones, store them.

Hands over every passed posting that is not yet in the review queue, so an
interrupted run heals itself in the next one.

Every run that reaches the sheet leaves one row in the run log (#21), also
when it fails after it has started.

Usage: ``python -m klarflux.retrieve`` with ``KLARFLUX_BUFFER_FOLDER_ID`` and
``KLARFLUX_SHEET_ID`` set. Logs counts only (P8).

Coarse qualification rules are not implemented yet (#11): every new posting
passes (P9). Active rules are counted as not applied so that the gap is
visible in the log.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime

from klarflux.alerts import Extraction, extract
from klarflux.logging import log_event
from klarflux.models import CoarseOutcome, ReviewItem, Run, RunStatus, RunTrigger
from klarflux.storage import Storage


@dataclass
class Retrieval:
    extraction: Extraction
    known: int = 0
    new: int = 0
    handed_over: int = 0
    rules_not_applied: int = 0


def retrieve(files: Iterable[bytes], storage: Storage, today: date | None = None) -> Retrieval:
    extraction = extract(files)
    known_keys = storage.known_posting_keys()
    new = [
        posting.model_copy(update={"outcome": CoarseOutcome.PASSED})
        for posting in extraction.postings
        if posting.posting_key not in known_keys
    ]
    storage.append_postings(new)
    handed_over_on = today or datetime.now(UTC).date()
    items = [ReviewItem.from_posting(p, handed_over_on) for p in storage.awaiting_hand_over()]
    storage.hand_over(items)
    return Retrieval(
        extraction=extraction,
        known=len(extraction.postings) - len(new),
        new=len(new),
        handed_over=len(items),
        rules_not_applied=len(storage.active_rules()),
    )


def report(result: Retrieval, invalid_rows: int = 0) -> None:
    e = result.extraction
    log_event(
        "postings.retrieve",
        files=e.files,
        postings=len(e.postings),
        duplicates=e.duplicates,
        known=result.known,
        new=result.new,
        handed_over=result.handed_over,
        unsupported=e.unsupported,
        errors=sum(e.errors.values()),
        invalid_rows=invalid_rows,
        rules_not_applied=result.rules_not_applied,
        **{f"error_{kind}": count for kind, count in sorted(e.errors.items())},
    )


def identifier(text: str) -> str:
    """Turn an error kind or exception name into an identifier for the run log."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "unknown"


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
) -> Run:
    """The run log row: technical figures only (P8)."""
    if failure is not None or result is None:
        name = type(failure).__name__ if failure is not None else "unknown"
        return Run(
            run_id=run_id(started_at),
            trigger=run_trigger(),
            started_at=started_at,
            finished_at=finished_at,
            status=RunStatus.FAILED,
            errors=1,
            error_types=(identifier(name),),
        )
    e = result.extraction
    errors = sum(e.errors.values())
    return Run(
        run_id=run_id(started_at),
        trigger=run_trigger(),
        started_at=started_at,
        finished_at=finished_at,
        status=RunStatus.PARTIAL if errors else RunStatus.SUCCEEDED,
        sources_queried=len({p.source_id for p in e.postings}),
        postings_found=len(e.postings),
        postings_new=result.new,
        postings_passed=result.new,
        postings_filtered=0,
        errors=errors,
        error_types=tuple(identifier(kind) for kind in sorted(e.errors)),
    )


def run_and_log(
    files: Iterable[bytes],
    storage: Storage,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> Retrieval:
    """Run retrieval and append one row to the run log, also when it fails."""
    started_at = clock()
    try:
        result = retrieve(files, storage, today=started_at.date())
    except Exception as failure:
        storage.append_run(build_run(None, started_at, clock(), failure))
        raise
    storage.append_run(build_run(result, started_at, clock()))
    return result


def main() -> int:
    folder_id = os.environ.get("KLARFLUX_BUFFER_FOLDER_ID", "")
    sheet_id = os.environ.get("KLARFLUX_SHEET_ID", "")
    if not folder_id or not sheet_id:
        log_event("postings.retrieve.config_missing")
        return 1

    from klarflux.google_drive import buffer_files
    from klarflux.sheets import GoogleSheetsApi, SheetsStorage

    storage = SheetsStorage(GoogleSheetsApi(sheet_id))
    storage.ensure_structure()
    result = run_and_log(buffer_files(folder_id), storage)
    report(result, invalid_rows=storage.invalid_rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
