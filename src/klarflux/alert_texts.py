"""Step of the daily run: posting texts for LinkedIn and BA alert postings (#216, H15).

Runs after role fit. Alert postings whose latest role fit is *fits* or *unsure*,
or that have none since the title triage (#331), are looked up once on their
employer's public job board (``alert_lookup``), open postings first, newest
first, at most ``KLARFLUX_ALERT_LOOKUP_MAX_POSTINGS`` per run; every result goes
to the tab ``alert_lookups``. Lookups make no model call.

A found text is used like a board text: the posting gets one role fit recheck
and a must-have check with it. To keep the cost bound, at most
``KLARFLUX_ALERT_TEXTS_MAX_JUDGED`` found texts per run are judged; the rest
wait. A found posting is waiting while it is open and has no must-have check
with text since its lookup. A posting classified or checked with its text today
waits for the next day, since each posting gets at most one such result per day.
A check without text, which the must-have step writes for every new alert posting,
does not make it wait: the found text is judged in the same run, before the title
triage shows the posting (#352). Texts are passed to the model only, never stored
or logged (P8).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from klarflux import settings
from klarflux.ai import Model, ModelError, Prices
from klarflux.alert_lookup import Boards, Unreachable, look_up, text_of
from klarflux.alerts import PARSERS
from klarflux.drive_times import stored_nearby
from klarflux.fetching import DEADLINE, Fetcher, TimeLimitReached, UrlFetcher
from klarflux.google_drive import Document
from klarflux.level import senior_technical
from klarflux.models import (
    LOOK_UP_AGAIN_BEFORE,
    AlertLookup,
    CoarseOutcome,
    LookupResult,
    Posting,
    RoleFit,
    Verdict,
    latest_verdicts,
)
from klarflux.must_have import check
from klarflux.role_fit import Step as RoleFitStep
from klarflux.role_fit import classify, profile_and_model
from klarflux.shortlist import is_open, latest_role_fits
from klarflux.storage import Storage
from klarflux.title_triage import Texts, found_texts, from_text, in_window

NOTICE_POSTPONED = "Some job boards did not answer; those alert postings are looked up later."
NOTICE_WAITING = "More alert posting texts found than judged; the rest follow in the next runs."


@dataclass
class AlertTextStep:
    """Outcome of the step: technical figures and notices only."""

    tried: int = 0
    found: int = 0
    alert_postings: int = 0
    """Alert postings the step sees in the sheet, for the health check (#308)."""
    due: int = 0
    """Postings due for a lookup in this run, within its cap (#308)."""
    postponed: int = 0
    judged: int = 0
    cost_eur: Decimal = Decimal(0)
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class State:
    postings: list[Posting]
    alert_sources: set[str]
    lookups: list[AlertLookup]
    open_keys: set[str]
    candidates: set[str]
    """Postings whose latest role fit is *fits* or *unsure*, or without one since the triage."""
    busy_today: set[str]
    """Postings with a valid role fit or a must-have check with text from today."""


def read_state(storage: Storage, today: date) -> State:
    # The alert sources are wired in code, not listed in the source register (#216 fix).
    sources = {source_id for source_id, _ in PARSERS.values()}
    postings = [p for p in reversed(storage.all_postings()) if p.source_id in sources]
    postings = [p for p in postings if p.outcome is not CoarseOutcome.FILTERED]
    results = storage.all_role_fits()
    lookups = storage.alert_lookups()
    fits = latest_role_fits(from_text(postings, results, Texts(found=found_texts(lookups))))
    checks = storage.must_have_checks()
    verdicts = latest_verdicts(storage.verdicts())

    def verdict(key: str) -> Verdict | None:
        return verdicts[key].verdict if key in verdicts else None

    def in_triage(p: Posting) -> bool:
        """No role fit from text yet: the title triage shows it until a text is found (#331)."""
        return p.posting_key not in fits and in_window(p) and verdict(p.posting_key) is None

    return State(
        postings=postings,
        alert_sources=sources,
        lookups=lookups,
        open_keys={
            p.posting_key
            for p in postings
            if is_open(fits.get(p.posting_key), verdict(p.posting_key)) or in_triage(p)
        },
        candidates={k for k, r in fits.items() if r.fit in (RoleFit.FITS, RoleFit.UNSURE)}
        | {
            p.posting_key
            for p in postings
            if p.posting_key not in fits
            and in_window(p)
            and verdict(p.posting_key) is not Verdict.DISMISS
            and not senior_technical(p.title)
        },
        busy_today={r.posting_key for r in results if r.classified_on == today and r.valid}
        | {c.posting_key for c in checks if c.checked_on == today and c.model is not None},
    )


def to_look_up(state: State) -> list[Posting]:
    """Alert postings not yet looked up whose role fit is *fits* or *unsure*, open first."""
    done = {
        lookup.posting_key
        for lookup in state.lookups
        if lookup.result is not LookupResult.NO_BOARD or lookup.looked_up_on >= LOOK_UP_AGAIN_BEFORE
    }
    todo = [
        p for p in state.postings if p.posting_key in state.candidates and p.posting_key not in done
    ]
    return sorted(todo, key=lambda p: p.posting_key not in state.open_keys)


def waiting(
    state: State, lookups: Sequence[AlertLookup], checked: Mapping[str, date]
) -> list[AlertLookup]:
    """Found lookups of open postings without a must-have check with text since, newest first."""
    return [
        lookup
        for lookup in reversed(lookups)
        if lookup.result is LookupResult.FOUND
        and lookup.posting_key in state.open_keys
        and lookup.posting_key not in state.busy_today
        and checked.get(lookup.posting_key, date.min) < lookup.looked_up_on
    ]


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
    model_factory: Callable[[], Model],
    fetcher: Fetcher | None = None,
) -> AlertTextStep:
    """Look up alert postings, then judge found texts within the cap; never fails the run."""
    step = AlertTextStep()
    try:
        state = read_state(storage, today)
        checks = storage.must_have_checks()
    except Exception:
        step.errors["alert-lookup-unreadable"] += 1
        return step
    delay = settings.value(env, settings.DELAY_SECONDS)
    boards = Boards(fetcher or UrlFetcher(delay_seconds=delay))
    new: list[AlertLookup] = []
    texts: dict[str, str] = {}
    due = to_look_up(state)
    limit = settings.value(env, settings.ALERT_LOOKUP_MAX_POSTINGS)
    step.alert_postings = len(state.postings)
    step.due = len(due[:limit])
    for posting in due:
        # Postponed look-ups have their own limit: boards that stay unreachable
        # must not keep the others waiting.
        if DEADLINE.expired() or len(new) >= limit or step.postponed >= limit:
            break
        try:
            lookup, text = look_up(boards, posting, today)
        except TimeLimitReached:
            break
        except Unreachable:
            step.postponed += 1
            continue
        new.append(lookup)
        if text:
            texts[posting.posting_key] = text
    if step.postponed:
        step.notices.append(NOTICE_POSTPONED)
    try:
        storage.append_alert_lookups(new)
    except Exception:
        step.errors["alert-lookup-unwritable"] += 1
        return step
    step.tried = len(new)
    step.found = sum(1 for lookup in new if lookup.result is LookupResult.FOUND)
    with_text = {c.posting_key: c.checked_on for c in checks if c.model is not None}
    _judge(storage, today, env, reader, model_factory, step, state, boards, texts, with_text)
    return step


def _judge(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
    model_factory: Callable[[], Model],
    step: AlertTextStep,
    state: State,
    boards: Boards,
    texts: dict[str, str],
    checked: Mapping[str, date],
) -> None:
    """One role fit recheck and one must-have check for at most the cap of found texts."""
    limit = settings.value(env, settings.ALERT_TEXTS_MAX_JUDGED)
    if limit <= 0 or not env.get("KLARFLUX_MUST_HAVE_SINCE", "").strip():
        return
    try:
        no_gos = storage.active_no_gos()
        verdicts = latest_verdicts(storage.verdicts())
        pending = waiting(state, storage.alert_lookups(), checked)
    except Exception:
        step.errors["alert-lookup-unreadable"] += 1
        return
    if not no_gos or not pending:
        return
    by_key = {p.posting_key: p for p in state.postings}
    chosen: list[Posting] = []
    for lookup in pending:
        if len(chosen) == limit:
            step.notices.append(NOTICE_WAITING)
            break
        text = texts.get(lookup.posting_key) or text_of(boards, lookup)
        if text and lookup.posting_key in by_key:
            texts[lookup.posting_key] = text
            chosen.append(by_key[lookup.posting_key])
    if not chosen:
        return
    role_fit = RoleFitStep()
    ready = profile_and_model(env, reader, model_factory, role_fit)
    step.notices += role_fit.notices
    step.errors.update(role_fit.errors)
    if ready is None:
        return
    document, model = ready
    prices = Prices.from_env()
    rechecked = classify(
        chosen,
        document.text,
        document.version,
        model,
        today,
        prices,
        max_postings=limit,
        max_cost_eur=settings.value(env, settings.ROLE_FIT_MAX_COST_EUR),
        text_for=lambda p: texts.get(p.posting_key),
    )
    step.cost_eur += rechecked.cost_eur
    step.errors.update(rechecked.failures)
    if rechecked.invalid:
        step.errors["role-fit-invalid-answer"] += rechecked.invalid
    try:
        storage.append_role_fits(rechecked.results)
    except Exception:
        step.errors["role-fit-unwritable"] += 1
        return

    def still_open(posting: Posting) -> bool:
        fit = next((r for r in rechecked.results if r.posting_key == posting.posting_key), None)
        given = verdicts.get(posting.posting_key)
        return fit is None or is_open(fit, given.verdict if given else None)

    try:
        outcome = check(
            [p for p in chosen if still_open(p)],
            no_gos,
            model_factory,
            today,
            prices,
            max_cost_eur=settings.value(env, settings.MUST_HAVE_MAX_COST_EUR),
            text_for=lambda p: texts.get(p.posting_key),
            verdicts=verdicts,
            nearby=stored_nearby(storage, no_gos),
        )
    except ModelError:
        return
    step.cost_eur += outcome.cost_eur
    step.errors.update(outcome.failures)
    try:
        storage.append_must_have_checks(outcome.results)
    except Exception:
        step.errors["must-have-unwritable"] += 1
        return
    step.judged = len(chosen)
