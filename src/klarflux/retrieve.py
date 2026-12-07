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
report what is missing. Before retrieval, approved sources are taken over
from the source inbox, active career sitemaps (#104) and job boards of
applicant tracking systems (#7) are read; their postings go through the same
qualification as alert postings. The work model of postings the candidate
decided to apply to is assessed in its own step (#128), and the same postings
are matched to known role names or proposed as new ones (#143); at the end of
every run, the shortlist of open postings is rewritten, strictly ranked (#123).
For alert messages that name their alert, the alert and which postings it
delivered are recorded with the postings (#195).
"""

from __future__ import annotations

import os
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal

from klarflux import settings
from klarflux.alerts import Extraction, extract
from klarflux.ats_board import BoardStep
from klarflux.career_sitemap import Fetcher, SitemapStep
from klarflux.logging import log_event
from klarflux.models import (
    CoarseOutcome,
    Posting,
    ReviewItem,
    Run,
    RunStatus,
    RunTrigger,
    Source,
    SourceType,
)
from klarflux.must_have import MustHaveStep
from klarflux.role_fit import Step
from klarflux.role_names import RoleNameStep
from klarflux.rules import qualify
from klarflux.shortlist import ShortlistStep
from klarflux.source_inbox import SourceStep
from klarflux.source_status import SourceStatusStep
from klarflux.storage import Storage
from klarflux.summary import write as write_summary
from klarflux.verdicts import VerdictStep
from klarflux.work_model import WorkModelStep

Reader = Callable[[Source, str], str | None]


@dataclass
class Retrieval:
    extraction: Extraction
    known: int = 0
    new: int = 0
    handed_over: int = 0
    filtered: int = 0
    filtered_by_rule: Counter[str] = field(default_factory=Counter)
    alerts_new: int = 0
    alert_findings: int = 0

    @property
    def passed(self) -> int:
        return self.new - self.filtered


def retrieve(
    files: Iterable[bytes],
    storage: Storage,
    today: date | None = None,
    extra: Sequence[Posting] = (),
) -> Retrieval:
    """Store new postings from the alert buffer and from ``extra`` (career sitemaps)."""
    extraction = extract(files)
    seen = {p.posting_key for p in extraction.postings}
    for posting in extra:
        if posting.posting_key in seen:
            extraction.duplicates += 1
            continue
        seen.add(posting.posting_key)
        extraction.postings.append(posting)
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
    known_alerts = storage.alert_ids()
    new_alerts = [a for a in extraction.alerts.values() if a.alert_id not in known_alerts]
    storage.append_alerts(new_alerts)
    recorded = storage.alert_finding_pairs()
    findings = [f for f in extraction.findings if f.pair() not in recorded]
    storage.append_alert_findings(findings)
    return Retrieval(
        extraction=extraction,
        known=len(extraction.postings) - len(new),
        new=len(new),
        handed_over=len(items),
        filtered=len(filtered),
        filtered_by_rule=Counter(rule_id for p in filtered for rule_id in p.rule_ids),
        alerts_new=len(new_alerts),
        alert_findings=len(findings),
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
        alerts_new=result.alerts_new,
        alert_findings=result.alert_findings,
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
    """Daily runs are started by the alert export (ADR-0026) or a GitHub schedule."""
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        return RunTrigger.SCHEDULED
    if os.environ.get("KLARFLUX_RUN_TRIGGER") == RunTrigger.SCHEDULED:
        return RunTrigger.SCHEDULED
    return RunTrigger.MANUAL


def build_run(
    result: Retrieval | None,
    started_at: datetime,
    finished_at: datetime,
    failure: Exception | None = None,
    step: Step | None = None,
    verdicts: VerdictStep | None = None,
    sources: SourceStep | None = None,
    sitemaps: SitemapStep | None = None,
    boards: BoardStep | None = None,
    shortlist: ShortlistStep | None = None,
    work: WorkModelStep | None = None,
    names: RoleNameStep | None = None,
    status: SourceStatusStep | None = None,
    must: MustHaveStep | None = None,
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
    if sources is not None:
        kinds.update(sources.errors)
    if sitemaps is not None:
        kinds.update(sitemaps.errors)
    if boards is not None:
        kinds.update(boards.errors)
    if work is not None:
        kinds.update(work.errors)
    if names is not None:
        kinds.update(names.errors)
    if must is not None:
        kinds.update(must.errors)
    sitemap_ids = {p.source_id for p in sitemaps.postings} if sitemaps else set()
    sitemap_ids |= {p.source_id for p in boards.postings} if boards else set()
    errors = sum(kinds.values())
    return Run(
        run_id=run_id(started_at),
        trigger=run_trigger(),
        started_at=started_at,
        finished_at=finished_at,
        status=RunStatus.PARTIAL if errors else RunStatus.SUCCEEDED,
        sources_queried=len({p.source_id for p in e.postings} - sitemap_ids)
        + (sitemaps.sources if sitemaps else 0)
        + (boards.sources if boards else 0),
        postings_found=len(e.postings),
        postings_new=result.new,
        postings_passed=result.passed,
        postings_filtered=result.filtered,
        filtered_by_rule=dict(sorted(result.filtered_by_rule.items())),
        errors=errors,
        error_types=tuple(identifier(kind) for kind in sorted(kinds)),
        cost_eur=(
            (step.cost_eur if step else Decimal(0))
            + (work.cost_eur if work else Decimal(0))
            + (names.cost_eur if names else Decimal(0))
            + (must.cost_eur if must else Decimal(0))
        ).quantize(Decimal("0.0001")),
        postings_classified=step.classified if step else 0,
        postings_with_text=step.with_text if step else 0,
        verdicts_taken_over=verdicts.taken_over if verdicts else 0,
        verdict_lines_invalid=verdicts.invalid if verdicts else 0,
        sources_taken_over=sources.taken_over if sources else 0,
        pages_fetched=sitemaps.pages_fetched if sitemaps else 0,
        pages_skipped=sitemaps.pages_skipped if sitemaps else 0,
        board_postings=len(boards.postings) if boards else 0,
        board_postings_skipped=boards.skipped if boards else 0,
        shortlist_entries=shortlist.entries if shortlist else 0,
        work_models_assessed=work.assessed if work else 0,
        role_names_taken_over=names.taken_over if names else 0,
        role_names_judged=names.judged if names else 0,
        role_names_proposed=names.proposed if names else 0,
        silent_sources=status.silent if status else 0,
        failed_sources=status.failed if status else 0,
        alert_findings_recorded=result.alert_findings,
        must_have_checked=must.checked if must else 0,
        must_have_conflicts=must.conflicts if must else 0,
        must_have_without_text=must.without_text if must else 0,
        validation_kept_conflict=must.validation.kept_conflict if must else 0,
        validation_dismissed_checked=must.validation.dismissed_checked if must else 0,
        validation_dismissed_conflict=must.validation.dismissed_conflict if must else 0,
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


@dataclass
class Outcome:
    """Everything one run produced, for logging and the summary."""

    result: Retrieval
    run: Run
    step: Step
    verdicts: VerdictStep
    sources: SourceStep
    sitemaps: SitemapStep
    boards: BoardStep = field(default_factory=BoardStep)
    shortlist: ShortlistStep = field(default_factory=ShortlistStep)
    work: WorkModelStep = field(default_factory=WorkModelStep)
    names: RoleNameStep = field(default_factory=RoleNameStep)
    status: SourceStatusStep = field(default_factory=SourceStatusStep)
    must: MustHaveStep = field(default_factory=MustHaveStep)
    settings: list[str] = field(default_factory=list)
    """Notices on environment numbers that are invalid and replaced by their default."""

    @property
    def notices(self) -> list[str]:
        return [
            *self.settings,
            *self.sources.notices,
            *self.sitemaps.notices,
            *self.boards.notices,
            *self.must.notices,
            *self.step.notices,
            *self.verdicts.notices,
            *self.work.notices,
            *self.names.notices,
            *self.shortlist.notices,
            *self.status.notices,
        ]


def run_and_log(
    files: Iterable[bytes],
    storage: Storage,
    clock: Callable[[], datetime] = now,
    role_fit: Callable[[Storage, date, Reader], Step] | None = None,
    verdicts: Callable[[Storage, date], VerdictStep] | None = None,
    sources: Callable[[Storage, date], SourceStep] | None = None,
    sitemaps: Callable[[Storage, date], SitemapStep] | None = None,
    boards: Callable[[Storage, date], BoardStep] | None = None,
    work_models: Callable[[Storage, date, Reader], WorkModelStep] | None = None,
    role_names: Callable[[Storage, date, Reader], RoleNameStep] | None = None,
    must_have: Callable[[Storage, date, Reader], MustHaveStep] | None = None,
    texts: Reader | None = None,
    env: Mapping[str, str] | None = None,
) -> Outcome:
    """Run all steps of a run; append one row to the run log, also on failure.

    The steps that read posting texts share one reader (#219), built from the
    environment unless ``texts`` is given. ``env`` defaults to the process
    environment; every invalid number in it is named once in the notices (#225).
    """
    env = os.environ if env is None else env
    started_at = clock()
    today = started_at.date()
    known_before = storage.known_posting_keys()
    taken_sources = sources(storage, today) if sources else SourceStep()
    collected = sitemaps(storage, today) if sitemaps else SitemapStep()
    listed = boards(storage, today) if boards else BoardStep()
    try:
        result = retrieve(
            files, storage, today=today, extra=[*collected.postings, *listed.postings]
        )
    except Exception as failure:
        storage.append_run(build_run(None, started_at, clock(), failure))
        raise
    if texts is None and (must_have or role_fit or work_models or role_names):
        texts = run_texts(env)
    must = must_have(storage, today, texts) if must_have and texts else MustHaveStep()
    step = role_fit(storage, today, texts) if role_fit and texts else Step()
    taken = verdicts(storage, today) if verdicts else VerdictStep()
    work = work_models(storage, today, texts) if work_models and texts else WorkModelStep()
    names = role_names(storage, today, texts) if role_names and texts else RoleNameStep()
    ranked = shortlist_step(storage)
    status = source_status_step(
        storage,
        today,
        known_before,
        attempted=collected.attempted | listed.attempted,
        failed={**result.extraction.failed, **collected.failed, **listed.failed},
    )
    run = build_run(
        result,
        started_at,
        clock(),
        step=step,
        verdicts=taken,
        sources=taken_sources,
        sitemaps=collected,
        boards=listed,
        shortlist=ranked,
        work=work,
        names=names,
        status=status,
        must=must,
    )
    storage.append_run(run)
    return Outcome(
        result,
        run,
        step,
        taken,
        taken_sources,
        collected,
        listed,
        ranked,
        work,
        names,
        status,
        must,
        settings.notices(env),
    )


def work_model_step(storage: Storage, today: date, texts: Reader) -> WorkModelStep:
    from klarflux.ai import model_from_env
    from klarflux.google_drive import read_document
    from klarflux.work_model import run_step

    return run_step(storage, today, os.environ, read_document, model_from_env, texts)


def must_have_step(storage: Storage, today: date, texts: Reader) -> MustHaveStep:
    """Must-have check in shadow mode (ADR-0032, #212), with the texts role fit reads."""
    from klarflux.ai import model_from_env
    from klarflux.must_have import run_step

    return run_step(storage, today, os.environ, model_from_env, texts)


def role_name_step(storage: Storage, today: date, texts: Reader) -> RoleNameStep:
    from klarflux.ai import model_from_env
    from klarflux.google_drive import read_document
    from klarflux.role_names import run_step

    return run_step(storage, today, os.environ, read_document, model_from_env, texts)


def source_status_step(
    storage: Storage,
    today: date,
    known_before: set[str],
    attempted: set[str],
    failed: Mapping[str, str],
) -> SourceStatusStep:
    from klarflux.source_status import run_step

    return run_step(storage, today, known_before, attempted, failed)


def shortlist_step(storage: Storage) -> ShortlistStep:
    from klarflux.shortlist import run_step

    return run_step(storage)


def role_fit_step(storage: Storage, today: date, texts: Reader) -> Step:
    from klarflux.ai import model_from_env
    from klarflux.google_drive import read_document
    from klarflux.role_fit import run_step

    return run_step(storage, today, os.environ, read_document, model_from_env, texts)


def run_texts(env: Mapping[str, str]) -> Reader:
    """The one posting text reader of a run (#219).

    Its delay is the setting ``KLARFLUX_SITEMAP_DELAY_SECONDS``, which the
    collecting steps read for their own fetchers too; the default is defined in
    ``klarflux.settings`` only.
    """
    from klarflux.career_sitemap import UrlFetcher
    from klarflux.remote_board import api_fetcher

    delay = settings.value(env, settings.DELAY_SECONDS)
    return text_reader(UrlFetcher(delay_seconds=delay), api_fetcher(env, delay))


def text_reader(fetcher: Fetcher, remote_fetcher: Fetcher | None = None) -> Reader:
    """Posting texts for the steps of a run (#105, #219): read per source type.

    Each source and address is read at most once per run. A text or a clean
    "no text" is kept in memory for the run; a failed read gives ``None`` and
    is not kept, so a later step tries again. ``remote_fetcher`` reads remote
    job boards only; it may carry their API key, which must never reach
    other sites.
    """
    from klarflux.ats_board import BoardTexts
    from klarflux.career_sitemap import FetchError, TextReader
    from klarflux.remote_board import RemoteTexts

    pages, boards = TextReader(fetcher), BoardTexts(fetcher)
    remote_text = RemoteTexts(remote_fetcher or fetcher)
    kept: dict[tuple[str, str], str | None] = {}

    def fetch(source: Source, url: str) -> str | None:
        if source.type is SourceType.CAREER_SITEMAP:
            return pages.read(url)
        if source.type is SourceType.ATS_BOARD:
            return boards.read(source, url)
        if source.type is SourceType.PORTAL:
            return remote_text.read(source, url)
        return None

    def read(source: Source, url: str) -> str | None:
        key = (source.source_id, url)
        if key not in kept:
            try:
                kept[key] = fetch(source, url)
            except (LookupError, FetchError, ValueError):
                return None
        return kept[key]

    return read


def verdict_step(storage: Storage, today: date) -> VerdictStep:
    from klarflux.google_drive import read_document
    from klarflux.verdicts import run_step

    return run_step(storage, today, os.environ, read_document)


def source_step(storage: Storage, today: date) -> SourceStep:
    from klarflux.google_drive import read_document
    from klarflux.source_inbox import run_step

    return run_step(storage, today, os.environ, read_document)


def sitemap_step(storage: Storage, today: date) -> SitemapStep:
    from klarflux.career_sitemap import run_step

    return run_step(storage, today, os.environ)


def board_step(storage: Storage, today: date) -> BoardStep:
    """Job boards of applicant tracking systems (#7) and remote job boards (#169)."""
    from klarflux.ats_board import run_step
    from klarflux.remote_board import run_step as search_remote

    step = run_step(storage, today, os.environ)
    remote = search_remote(storage, today, os.environ)
    step.postings += remote.postings
    step.sources += remote.sources
    step.skipped += remote.skipped
    step.errors.update(remote.errors)
    step.notices += remote.notices
    step.attempted |= remote.attempted
    step.failed.update(remote.failed)
    return step


def connect(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
    from klarflux.google_drive import buffer_files
    from klarflux.sheets import GoogleSheetsApi, SheetsStorage

    storage = SheetsStorage(GoogleSheetsApi(sheet_id))
    storage.ensure_structure()
    return buffer_files(folder_id), storage


def main(
    connector: Callable[[str, str], tuple[Iterable[bytes], Storage]] = connect,
    role_fit: Callable[[Storage, date, Reader], Step] | None = role_fit_step,
    verdicts: Callable[[Storage, date], VerdictStep] | None = verdict_step,
    sources: Callable[[Storage, date], SourceStep] | None = source_step,
    sitemaps: Callable[[Storage, date], SitemapStep] | None = sitemap_step,
    boards: Callable[[Storage, date], BoardStep] | None = board_step,
    work_models: Callable[[Storage, date, Reader], WorkModelStep] | None = work_model_step,
    role_names: Callable[[Storage, date, Reader], RoleNameStep] | None = role_name_step,
    must_have: Callable[[Storage, date, Reader], MustHaveStep] | None = must_have_step,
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
        outcome = run_and_log(
            files,
            storage,
            role_fit=role_fit,
            verdicts=verdicts,
            sources=sources,
            sitemaps=sitemaps,
            boards=boards,
            work_models=work_models,
            role_names=role_names,
            must_have=must_have,
        )
    except Exception as failure:
        write_summary(build_run(None, started_at, now(), failure))
        raise
    foreign_tabs = getattr(storage, "foreign_tabs", 0)
    result, step, taken = outcome.result, outcome.step, outcome.verdicts
    log_event("postings.settings", invalid=len(outcome.settings))
    log_event(
        "postings.sources",
        taken_over=outcome.sources.taken_over,
        invalid=outcome.sources.invalid,
        notices=len(outcome.sources.notices),
    )
    log_event(
        "postings.sitemaps",
        sources=outcome.sitemaps.sources,
        pages_fetched=outcome.sitemaps.pages_fetched,
        pages_skipped=outcome.sitemaps.pages_skipped,
        postings=len(outcome.sitemaps.postings),
        pending=outcome.sitemaps.pending,
        notices=len(outcome.sitemaps.notices),
    )
    log_event(
        "postings.ats_boards",
        sources=outcome.boards.sources,
        postings=len(outcome.boards.postings),
        skipped=outcome.boards.skipped,
        notices=len(outcome.boards.notices),
    )
    report(result, invalid_rows=getattr(storage, "invalid_rows", 0), foreign_tabs=foreign_tabs)
    log_event(
        "postings.must_have",
        checked=outcome.must.checked,
        conflicts=outcome.must.conflicts,
        without_text=outcome.must.without_text,
        validation_kept_conflict=outcome.must.validation.kept_conflict,
        validation_dismissed_checked=outcome.must.validation.dismissed_checked,
        validation_dismissed_conflict=outcome.must.validation.dismissed_conflict,
        notices=len(outcome.must.notices),
    )
    log_event(
        "postings.role_fit",
        classified=step.classified,
        rechecked=step.rechecked,
        with_text=step.with_text,
        title_only=step.classified - step.with_text,
        notices=len(step.notices),
    )
    log_event(
        "postings.verdicts",
        taken_over=taken.taken_over,
        invalid=taken.invalid,
        notices=len(taken.notices),
    )
    log_event(
        "postings.work_model",
        assessed=outcome.work.assessed,
        notices=len(outcome.work.notices),
    )
    log_event(
        "postings.role_names",
        taken_over=outcome.names.taken_over,
        invalid=outcome.names.invalid,
        judged=outcome.names.judged,
        proposed=outcome.names.proposed,
        suggestions=outcome.names.suggestions,
        notices=len(outcome.names.notices),
    )
    log_event(
        "postings.shortlist",
        entries=outcome.shortlist.entries,
        notices=len(outcome.shortlist.notices),
    )
    log_event(
        "postings.source_status",
        sources=outcome.status.rows,
        silent=outcome.status.silent,
        failed=outcome.status.failed,
    )
    write_summary(
        outcome.run,
        handed_over=result.handed_over,
        foreign_tabs=foreign_tabs,
        notices=outcome.notices,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
