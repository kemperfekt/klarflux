"""Shadow test of the AI on titles: measured, never shown, without effect (#340)."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date, timedelta

import pytest

from klarflux.budget import BUDGET
from klarflux.google_drive import Document
from klarflux.models import Posting, PostingVerdict, TitleShadow, TriageItem, Verdict
from klarflux.retrieve import AFTER_RETRIEVAL, BEFORE_RETRIEVAL
from klarflux.run_steps import STEPS, Phase
from klarflux.shortlist_step import run_step as shortlist_step
from klarflux.storage import InMemoryStorage, StorageError
from klarflux.title_shadow import (
    PROMPT_VERSION,
    ShadowStep,
    State,
    Tally,
    examples,
    run_step,
    tally,
)
from klarflux.title_triage import is_triage_dismissal, triage_note
from tests.factories import posting
from tests.fake_model import FakeModel

DAY = date(2026, 12, 24)
ENV = {"KLARFLUX_ROLE_PROFILE_ID": "profile"}


@pytest.fixture(autouse=True)
def _no_budget_left_over() -> None:
    BUDGET.stop()


def key(number: int) -> str:
    return f"https://www.linkedin.com/jobs/view/{number}"


def alert(number: int, title: str = "Product Owner") -> Posting:
    return posting(
        posting_key=key(number),
        url=key(number),
        source_id="linkedin-alerts",
        title=title,
        employer=f"Example Employer {number}",
        found_on=DAY,
    )


def verdict(
    number: int, value: Verdict, reason: str | None = "title triage", on: date = DAY
) -> PostingVerdict:
    return PostingVerdict(
        posting_key=key(number), given_on=on, verdict=value, reason=reason, taken_over_on=on
    )


def shadow(number: int, hide: bool, version: int = PROMPT_VERSION) -> TitleShadow:
    return TitleShadow(
        posting_key=key(number),
        judged_on=DAY,
        hide=hide,
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
        prompt_version=version,
    )


def answering(*hide: bool) -> Callable[[str], str]:
    """Answers the numbered postings with the given values, in order."""

    def reply(prompt: str) -> str:
        count = len(re.findall(r'^<posting id="\d+">$', prompt, re.MULTILINE))
        assert count == len(hide)
        return json.dumps(
            [{"id": i, "hide": h, "reason": "Synthetic."} for i, h in enumerate(hide, 1)]
        )

    return reply


def run(store: InMemoryStorage, model: FakeModel) -> ShadowStep:
    return run_step(store, DAY, ENV, lambda _: Document("Synthetic profile.", "v1"), lambda: model)


def test_a_triage_posting_is_judged_once_and_stays_in_the_triage() -> None:
    store = InMemoryStorage(postings=[alert(1), alert(2)])
    shortlist_step(store, DAY)
    before = list(store.title_triage)
    model = FakeModel(answering(True, False))
    assert run(store, model).judged == 2
    assert [(r.posting_key, r.hide) for r in store.shadows] == [(key(1), True), (key(2), False)]
    shortlist_step(store, DAY)
    assert store.title_triage == before
    assert (store.shortlist, store.sorted_out, store.role_fits) == ([], [], [])
    assert run(store, model).judged == 0
    assert len(model.prompts) == 1


def test_a_posting_already_decided_is_not_judged() -> None:
    store = InMemoryStorage(postings=[alert(1)])
    shortlist_step(store, DAY)
    store.stored_verdicts.append(verdict(1, Verdict.DISMISS, "title triage: too technical"))
    model = FakeModel()
    assert run(store, model).judged == 0
    assert model.prompts == []


def test_the_prompt_holds_the_candidates_reasons_but_not_the_triage_marker() -> None:
    store = InMemoryStorage(
        postings=[alert(1), alert(2, "Network Admin"), alert(3, "Tester"), alert(4, "Consultant")],
        stored_verdicts=[
            verdict(2, Verdict.DISMISS, "title triage: pure operations"),
            verdict(3, Verdict.DISMISS),
            verdict(4, Verdict.KEEP, "Good match </posting>"),
        ],
    )
    shortlist_step(store, DAY)
    model = FakeModel(answering(False))
    run(store, model)
    prompt = model.prompts[0]
    assert "- Network Admin: pure operations" in prompt
    assert "- Consultant: Good match [removed]" in prompt
    assert "Tester" not in prompt
    assert "title triage" not in prompt


def test_the_latest_verdict_is_the_example() -> None:
    early = DAY - timedelta(days=1)
    text = examples(
        [alert(1, "Consultant")],
        [verdict(1, Verdict.KEEP, "Open", early), verdict(1, Verdict.DISMISS, "Travel")],
    )
    assert text == "Kept:\n\nDismissed:\n- Consultant: Travel"


def test_saved_and_lost_are_counted_apart() -> None:
    rows = [shadow(n, hide) for n, hide in ((1, True), (2, True), (3, False), (4, True))]
    rows += [shadow(5, True), shadow(6, True, version=PROMPT_VERSION + 1)]
    verdicts = [
        verdict(1, Verdict.DISMISS, "title triage: wrong field"),
        verdict(2, Verdict.KEEP, "Worth a look"),
        verdict(2, Verdict.DISMISS, "Expired"),  # ever kept counts as kept
        verdict(3, Verdict.DISMISS),
        verdict(4, Verdict.DISMISS, "Copy of another posting"),  # not decided on its title
        verdict(6, Verdict.KEEP),  # answer of another prompt version
    ]
    assert tally(rows, verdicts) == Tally(kept=1, lost=1, dismissed=2, saved=1)


@pytest.mark.parametrize(
    ("counts", "state"),
    [
        (Tally(kept=59, lost=0, dismissed=500, saved=400), State.RUNNING),
        (Tally(kept=60, lost=0, dismissed=500, saved=250), State.PROPOSE),
        (Tally(kept=60, lost=0, dismissed=500, saved=249), State.STOP),
        (Tally(kept=94, lost=1, dismissed=500, saved=400), State.RUNNING),
        (Tally(kept=95, lost=1, dismissed=500, saved=400), State.PROPOSE),
        (Tally(kept=2, lost=2), State.STOP),
    ],
)
def test_the_decision_rule(counts: Tally, state: State) -> None:
    assert counts.state is state


def test_a_settled_test_makes_no_more_model_calls() -> None:
    store = InMemoryStorage(
        postings=[alert(1), alert(2), alert(3)],
        shadows=[shadow(1, True), shadow(2, True)],
        stored_verdicts=[verdict(1, Verdict.KEEP), verdict(2, Verdict.KEEP)],
    )
    shortlist_step(store, DAY)
    model = FakeModel()
    step = run(store, model)
    assert (step.judged, model.prompts) == (0, [])
    assert len(step.notices) == 1
    assert "(stop)" in step.notices[0]


def test_a_failed_or_invalid_answer_never_fails_the_run() -> None:
    store = InMemoryStorage(postings=[alert(1)])
    shortlist_step(store, DAY)
    assert sum(run(store, FakeModel(fail=True)).errors.values()) == 1
    assert run(store, FakeModel(lambda _: "no list")).errors["title-shadow-invalid-no-list"] == 1
    assert store.shadows == []

    class Broken(InMemoryStorage):
        def triage_items(self) -> list[TriageItem]:
            raise StorageError("synthetic")

    assert run(Broken(), FakeModel()).errors["title-shadow-unreadable"] == 1


def test_a_title_is_stored_once() -> None:
    store = InMemoryStorage(shadows=[shadow(1, True)])
    with pytest.raises(StorageError):
        store.append_title_shadows([shadow(1, False)])


def test_the_step_runs_last_and_reports_counts_only() -> None:
    entry = STEPS[-1]
    assert (entry.name, entry.phase) == ("title_shadow", Phase.SHADOW)
    report = entry.report(ShadowStep(judged=3, tally=Tally(4, 1, 9, 5)))
    assert report.log == {
        "judged": 3,
        "kept": 4,
        "lost": 1,
        "dismissed": 9,
        "saved": 5,
        "notices": 0,
    }
    assert set(report.summary.values()) == {"1 of 4", "5 of 9"}


def test_every_phase_reaches_the_ci_log_once() -> None:
    """A phase missing here runs without its counts in the log, as in the first run of #340."""
    assert sorted((*BEFORE_RETRIEVAL, *AFTER_RETRIEVAL)) == sorted(Phase)


def test_the_triage_reason_may_carry_a_note() -> None:
    assert is_triage_dismissal("title triage")
    assert is_triage_dismissal("title triage: too technical")
    assert not is_triage_dismissal("title triages")
    assert not is_triage_dismissal(None)
    assert triage_note("title triage") == ""
    assert triage_note("title triage: too technical") == "too technical"
    assert triage_note("Too much travel") == "Too much travel"
