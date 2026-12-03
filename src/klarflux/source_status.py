"""Source status per source: notice a silent source within a day (#9).

After every run, Klarflux rewrites the tab ``source_status`` with one row per
active source, derived from the stored postings: how many postings were new in
this run, on how many of the last seven days the source delivered, and when it
last delivered. A source active on at least three of the last seven days that
delivers nothing new in this run is marked ``silent``. The run summary shows
only the number of silent sources, never their names (P8).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from klarflux.models import Posting, Source, SourceActivity
from klarflux.storage import Storage

WINDOW_DAYS = 7
MIN_ACTIVE_DAYS = 3
SILENT = "silent"


@dataclass
class SourceStatusStep:
    """What the step did, for the run log and the summary."""

    rows: int = 0
    silent: int = 0
    notices: list[str] = field(default_factory=list)


def assess(
    sources: Sequence[Source],
    postings: Sequence[Posting],
    new_keys: set[str],
    today: date,
) -> list[SourceActivity]:
    """One row per source; activity counts the days before today only."""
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
        silent = new[sid] == 0 and active >= MIN_ACTIVE_DAYS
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
                warning=SILENT if silent else None,
            )
        )
    return rows


def run_step(storage: Storage, today: date, known_before: set[str]) -> SourceStatusStep:
    """Rewrite the source status; ``known_before`` are the posting keys before the run."""
    postings = storage.all_postings()
    new_keys = {p.posting_key for p in postings} - known_before
    rows = assess(storage.active_sources(), postings, new_keys, today)
    storage.replace_source_status(rows)
    silent = sum(1 for r in rows if r.warning == SILENT)
    notices = (
        [f"{silent} source(s) silent: no new postings although usually active (tab source_status)"]
        if silent
        else []
    )
    return SourceStatusStep(rows=len(rows), silent=silent, notices=notices)
