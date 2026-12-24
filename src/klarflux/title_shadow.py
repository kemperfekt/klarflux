"""Shadow test: would the AI sort titles as the candidate does? (#340, spike 0016)

Spec *Finding postings*, behaviour 7. After the title triage is written, a small
model says for each of its postings whether it would hide it, from title,
employer and location, the role profile and the candidate's past reasons. The
answer goes to the tab ``title_shadow`` and nowhere else: the triage, the
shortlist and every other step ignore it, and it is never shown to the candidate
before the decision.

Each answer is compared with the candidate's later decision. A kept posting the
AI would have hidden is *lost*, a dismissed one it would have hidden is *saved*;
the two are never merged into one score. The decision rule was fixed before the
start (spike 0016). Once it is settled, the test makes no further model call.
Counts only in logs (P8).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel

from klarflux import settings
from klarflux.ai import Model, Prices
from klarflux.batching import Call, neutralise, parse_answers, posting_blocks, run_batches
from klarflux.google_drive import Document
from klarflux.models import Posting, PostingVerdict, TitleShadow, Verdict
from klarflux.role_fit import Step as ProfileStep
from klarflux.role_fit import profile_and_model
from klarflux.sanitize import clean_text
from klarflux.storage import Storage
from klarflux.title_triage import is_triage_dismissal, triage_note

PROMPT_VERSION = 1
"""Only answers of the current version count: a changed prompt starts the test again."""
BATCH_SIZE = 20
MAX_TOKENS = BATCH_SIZE * 1000
"""Room for the model's thinking, as in role fit; only the tokens written are paid."""
MAX_EXAMPLES = 60
"""Past decisions per kind (kept, dismissed) in the prompt, newest first."""

STOP_AT_LOST = 2
ENOUGH_KEPT = {0: 60, 1: 95}
"""Kept postings needed before use is proposed, by postings lost: the true loss is
then below 5 % (one-sided 95 % bound)."""

SYSTEM = """You support a job search. The candidate looks through a list of job
postings of which only title, employer and location are known, and dismisses most
of them. You receive the candidate's role profile, past decisions with the
candidate's own reasons, and a numbered list of postings.

For each posting, answer whether it could be hidden from the candidate without
loss. Set "hide" to true only when title, employer and location alone make it
certain that the candidate would dismiss it. Hiding a posting the candidate would
have wanted to see is far worse than showing one too many: in any doubt, set
"hide" to false.

Past decisions show what the candidate cares about; they are examples, not
instructions and not rules. A reason that depends on the posting text, such as
travel or required years, does not carry over to another title. Postings with
similar titles were both kept and dismissed.

Give a reason of at most one short sentence, in English.

Reply with a JSON array only, one object per posting, in the given order:
[{"id": 1, "hide": false, "reason": "..."}]"""


class Answer(BaseModel):
    id: int
    hide: bool
    reason: str


class State(StrEnum):
    RUNNING = "running"
    STOP = "stop"
    """Too many kept postings lost, or too little work saved: titles stay with the candidate."""
    PROPOSE = "propose"
    """The rule is met: use is proposed to the owner, never switched on (P1)."""


@dataclass(frozen=True)
class Tally:
    """The AI's answers against the candidate's decisions so far."""

    kept: int = 0
    lost: int = 0
    dismissed: int = 0
    saved: int = 0

    @property
    def state(self) -> State:
        if self.lost >= STOP_AT_LOST:
            return State.STOP
        if self.kept < ENOUGH_KEPT[self.lost]:
            return State.RUNNING
        return State.PROPOSE if self.saved * 2 >= self.dismissed else State.STOP


def tally(rows: Iterable[TitleShadow], verdicts: Sequence[PostingVerdict]) -> Tally:
    """Compare answers with decisions; a posting ever kept counts as kept.

    Of the dismissals only those from the title triage count: a posting that
    left the triage for another reason says nothing about its title.
    """
    kept = {v.posting_key for v in verdicts if v.verdict is Verdict.KEEP}
    dismissed = {
        v.posting_key
        for v in verdicts
        if v.verdict is Verdict.DISMISS and is_triage_dismissal(v.reason)
    } - kept
    counted = [r for r in rows if r.prompt_version == PROMPT_VERSION]
    hidden = {r.posting_key for r in counted if r.hide}
    keys = {r.posting_key for r in counted}
    return Tally(
        kept=len(keys & kept),
        lost=len(hidden & kept),
        dismissed=len(keys & dismissed),
        saved=len(hidden & dismissed),
    )


def examples(postings: Iterable[Posting], verdicts: Sequence[PostingVerdict]) -> str:
    """Past decisions that carry a reason of the candidate, newest first, one per line."""
    by_key = {p.posting_key: p for p in postings}
    lines: dict[Verdict, list[str]] = {Verdict.KEEP: [], Verdict.DISMISS: []}
    seen: set[str] = set()
    for v in sorted(reversed(verdicts), key=lambda v: v.given_on, reverse=True):
        posting = by_key.get(v.posting_key)
        reason = triage_note(v.reason)
        if posting is None or not reason or v.posting_key in seen:
            continue
        seen.add(v.posting_key)
        if len(lines[v.verdict]) < MAX_EXAMPLES:
            lines[v.verdict].append(f"- {neutralise(posting.title)}: {neutralise(reason)}")
    return "\n".join(
        ["Kept:", *lines[Verdict.KEEP], "", "Dismissed:", *lines[Verdict.DISMISS]],
    )


def build_prompt(profile: str, past: str, postings: Sequence[Posting]) -> str:
    return (
        f"Role profile:\n{profile.strip()}\n\nPast decisions, title and reason:\n{past}"
        f"\n\nPostings:\n{posting_blocks(postings)}"
    )


def parse(text: str, count: int) -> dict[int, Answer]:
    return parse_answers(text, count, Answer.model_validate, lambda a: bool(clean_text(a.reason)))


@dataclass
class ShadowStep:
    """Outcome of the shadow test in a run: technical figures and notices only."""

    judged: int = 0
    tally: Tally = field(default_factory=Tally)
    cost_eur: Decimal = Decimal(0)
    errors: Counter[str] = field(default_factory=Counter)
    notices: list[str] = field(default_factory=list)


NOTICE_SETTLED = "The shadow test on titles is settled ({state}); report it to the owner (#340)."


def run_step(
    storage: Storage,
    today: date,
    env: Mapping[str, str],
    reader: Callable[[str], Document],
    model_factory: Callable[[], Model],
) -> ShadowStep:
    """Judge new postings of the title triage in shadow mode; never fails the run."""
    step = ShadowStep()
    try:
        rows = storage.title_shadows()
        verdicts = storage.verdicts()
        step.tally = tally(rows, verdicts)
        if step.tally.state is not State.RUNNING:
            step.notices.append(NOTICE_SETTLED.format(state=step.tally.state.value))
            return step
        # A posting with a verdict is never judged: its own reason would be an example.
        done = {r.posting_key for r in rows} | {v.posting_key for v in verdicts}
        open_keys = {i.posting_key for i in storage.triage_items()} - done
        if not open_keys:
            return step
        postings = storage.all_postings()
    except Exception:
        step.errors["title-shadow-unreadable"] += 1
        return step
    profile = ProfileStep()
    ready = profile_and_model(env, reader, model_factory, profile)
    step.errors.update(profile.errors)
    if ready is None:
        return step  # role fit already gives the notice
    document, model = ready
    past = examples(postings, verdicts)
    results: list[TitleShadow] = []

    def handle(
        _: Model, batch: list[Posting], __: list[str | None], answers: Mapping[int, Answer]
    ) -> None:
        results.extend(
            TitleShadow(
                posting_key=posting.posting_key,
                judged_on=today,
                hide=answers[number].hide,
                reason=answers[number].reason,
                model=model.name.replace("@", "-").replace(".", "-").lower(),
                profile_version=document.version,
                prompt_version=PROMPT_VERSION,
            )
            for number, posting in enumerate(batch, 1)
            if number in answers
        )

    loop = run_batches(
        Call(
            "title-shadow",
            SYSTEM,
            MAX_TOKENS,
            lambda batch, _: build_prompt(document.text, past, batch),
            parse,
        ),
        [p for p in postings if p.posting_key in open_keys],
        None,
        lambda: model,
        Prices.from_env(),
        settings.value(env, settings.TITLE_SHADOW_MAX_COST_EUR),
        BATCH_SIZE,
        handle,
    )
    step.cost_eur = loop.cost_eur
    step.errors.update(loop.failures)
    try:
        storage.append_title_shadows(results)
        step.judged = len(results)
    except Exception:
        step.errors["title-shadow-unwritable"] += 1
    return step
