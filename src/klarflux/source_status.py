"""Source status per source: notice a silent source within two days (#9).

After every run, Klarflux rewrites the tab ``source_status`` with one row per
active source, derived from the stored postings: how many postings were new in
this run, on how many of the last seven days the source delivered, and when it
last delivered. A source active on at least three of the last seven days that
delivers nothing new in this run and delivered nothing today or yesterday is
marked ``silent``; with several runs a day (ADR-0037), one run without new
postings is normal. The run summary shows
only the number of silent sources, never their names (P8).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from klarflux.models import Posting, Source, SourceActivity, SourceType
from klarflux.storage import Storage

WINDOW_DAYS = 7
MIN_ACTIVE_DAYS = 3
SILENT = "silent"
FAILED = "failed"


@dataclass
class SourceStatusStep:
    """What the step did, for the run log and the summary."""

    rows: int = 0
    silent: int = 0
    failed: int = 0
    notices: list[str] = field(default_factory=list)


def assess(
    sources: Sequence[Source],
    postings: Sequence[Posting],
    new_keys: set[str],
    today: date,
    attempted: set[str] | None = None,
    failed: Mapping[str, str] | None = None,
    previous: Mapping[str, SourceActivity] | None = None,
) -> list[SourceActivity]:
    """One row per source; activity counts the days before today only."""
    attempted = attempted or set()
    failed = failed or {}
    previous = previous or {}
    window = {today - timedelta(days=d) for d in range(1, WINDOW_DAYS + 1)}
    days: dict[str, set[date]] = defaultdict(set)
    last: dict[str, date] = {}
    new: dict[str, int] = defaultdict(int)
    for posting in postings:
        sid = posting.source_id
        if posting.posting_key in new_keys:
            new[sid] += 1
        elif posting.found_on in window:
            days[sid].add(posting.found_on)
        if sid not in last or posting.found_on > last[sid]:
            last[sid] = posting.found_on
    rows = []
    for source in sources:
        sid = source.source_id
        active = len(days[sid])
        latest = last.get(sid)
        recent = latest is not None and latest >= today - timedelta(days=1)
        before = previous.get(sid)
        tried = sid in attempted or source.type is SourceType.EMAIL_ALERT
        error = failed.get(sid)
        if error:
            warning: str | None = FAILED
        elif tried and not recent and new[sid] == 0 and active >= MIN_ACTIVE_DAYS:
            warning = SILENT
        else:
            warning = None
        rows.append(
            SourceActivity(
                source_id=sid,
                name=source.name,
                type=source.type,
                checked_on=today,
                new_this_run=new[sid],
                active_days=active,
                last_new_on=latest,
                days_since_last_new=(today - latest).days if latest else None,
                warning=warning,
                last_attempt_on=today if tried else (before.last_attempt_on if before else None),
                last_success_on=(
                    today if tried and not error else (before.last_success_on if before else None)
                ),
                error_type=error,
            )
        )
    return rows


def run_step(
    storage: Storage,
    today: date,
    known_before: set[str],
    attempted: set[str] | None = None,
    failed: Mapping[str, str] | None = None,
) -> SourceStatusStep:
    """Rewrite the source status; ``known_before`` are the posting keys before the run."""
    postings = storage.all_postings()
    new_keys = {p.posting_key for p in postings} - known_before
    previous = {r.source_id: r for r in storage.source_status()}
    rows = assess(storage.active_sources(), postings, new_keys, today, attempted, failed, previous)
    storage.replace_source_status(rows)
    silent = sum(1 for r in rows if r.warning == SILENT)
    broken = sum(1 for r in rows if r.warning == FAILED)
    notices = []
    if broken:
        notices.append(f"{broken} source(s) failed in this run (tab source_status)")
    if silent:
        notices.append(
            f"{silent} source(s) silent: no new postings although usually active "
            "(tab source_status)"
        )
    return SourceStatusStep(rows=len(rows), silent=silent, failed=broken, notices=notices)
