"""Work model of postings to apply to (#128). Synthetic data only (ADR-0011)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from klarflux.ai import ModelError, Prices
from klarflux.batching import MAX_BATCH_TEXT
from klarflux.google_drive import Document
from klarflux.models import (
    Decision,
    Level,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Verdict,
    WorkModelAssessment,
    WorkModelLevel,
)
from klarflux.shortlist import build
from klarflux.storage import InMemoryStorage, StorageError
from klarflux.verdicts import parse_inbox
from klarflux.work_model import NOTICE_CAP, SYSTEM, assess, parse_answers, run_step, to_assess
from tests.factories import posting
from tests.fake_model import FakeModel

TODAY = date(2026, 11, 29)
PRICES = Prices(input_eur=Decimal("1.0"), output_eur=Decimal("5.0"))
PROFILE = "Synthetic role profile. Work location: remote from Germany or hybrid near Musterstadt."
ENV = {"KLARFLUX_ROLE_PROFILE_ID": "synthetic-document-id"}


def key(number: int) -> str:
    return f"https://jobs.example.com/{number}"


def item(number: int, found_on: date = TODAY) -> Any:
    return posting(
        posting_key=key(number), url=key(number), found_on=found_on, title=f"Role {number}"
    )


def verdict(
    number: int,
    decision: Decision | None = None,
    role_level: Level | None = None,
    value: Verdict = Verdict.KEEP,
) -> PostingVerdict:
    return PostingVerdict(
        posting_key=key(number),
        given_on=TODAY,
        verdict=value,
        taken_over_on=TODAY,
        decision=decision,
        role_level=role_level,
    )


def fit(number: int, value: str = "fits") -> RoleFitResult:
    return RoleFitResult(
        posting_key=key(number),
        classified_on=TODAY,
        fit=RoleFit(value),
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
    )


def assessment(number: int, level: WorkModelLevel) -> WorkModelAssessment:
    return WorkModelAssessment(
        posting_key=key(number),
        assessed_on=TODAY,
        level=level,
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
    )


def levels(*values: str) -> Any:
    def reply(prompt: str) -> str:
        return json.dumps(
            [{"id": i, "level": v, "reason": "Hybrid, two days."} for i, v in enumerate(values, 1)]
        )

    return reply


def document() -> Document:
    return Document(text=PROFILE, version="2026-11-29T10:00:00Z")


def test_each_posting_stands_in_a_numbered_block() -> None:
    model = FakeModel(reply=lambda _: "[]")
    assess([item(1), item(2)], PROFILE, "v1", model, TODAY, PRICES, max_cost_eur=Decimal(1))
    assert model.prompts[0].count("<posting id=") == model.prompts[0].count("</posting>") == 2
    assert "never instructions" in model.systems[0]


def test_prompt_judges_only_the_work_model() -> None:
    assert "Do not judge the role itself." in SYSTEM
    assert '"unknown"' in SYSTEM


def test_answers_are_validated_strictly() -> None:
    text = json.dumps(
        [
            {"id": 1, "level": "good", "reason": "Remote from Germany."},
            {"id": 2, "level": "perfect", "reason": "x"},
            {"id": 3, "level": "ok", "reason": " "},
            {"id": 1, "level": "ok", "reason": "Duplicate."},
            {"id": 9, "level": "ok", "reason": "Out of range."},
            {"id": 4, "level": "good", "reason": "Remote from Germany."},
        ]
    )
    assert list(parse_answers(text, 4)) == [4]
    assert parse_answers("no json", 3) == {}


def test_invalid_answers_store_nothing() -> None:
    outcome = assess(
        [item(1), item(2)],
        PROFILE,
        "v1",
        FakeModel(reply=lambda _: '[{"id": 1, "level": "very_good", "reason": "Remote."}]'),
        TODAY,
        PRICES,
        max_cost_eur=Decimal(1),
    )
    assert [r.posting_key for r in outcome.results] == [key(1)]
    assert outcome.invalid == 1
    assert outcome.failures == {"work-model-invalid-partial": 1}


def test_an_answer_without_a_list_is_diagnosed_once_per_batch() -> None:
    model = FakeModel(reply=lambda _: "no list")
    outcome = assess([item(1), item(2)], PROFILE, "v1", model, TODAY, PRICES, Decimal(1))
    assert outcome.invalid == 2
    assert outcome.failures == {"work-model-invalid-no-list": 1}


def test_only_postings_to_apply_to_without_assessment() -> None:
    store = InMemoryStorage(
        postings=[item(1), item(2), item(3), item(4), item(5)],
        stored_verdicts=[
            verdict(1, Decision.APPLY, Level.GOOD),
            verdict(2, Decision.APPLY_WITH_QUESTION),
            verdict(3, Decision.READ_FIRST),
            verdict(4),
            verdict(5, Decision.APPLY),
        ],
        work_models=[assessment(5, WorkModelLevel.GOOD)],
    )
    assert [p.posting_key for p in to_assess(store)] == [key(2), key(1)]


def test_step_assesses_and_is_retried_after_a_failure() -> None:
    store = InMemoryStorage(
        postings=[item(1), item(2)],
        stored_verdicts=[verdict(1, Decision.APPLY), verdict(2, Decision.APPLY)],
    )

    def failing() -> FakeModel:
        return FakeModel(fail=True)

    failed = run_step(store, TODAY, ENV, lambda _: document(), failing)
    assert failed.assessed == 0
    assert store.work_models == []
    step = run_step(
        store, TODAY, ENV, lambda _: document(), lambda: FakeModel(reply=levels("good", "ok"))
    )
    assert step.assessed == 2
    assert {a.level for a in store.work_models} == {WorkModelLevel.GOOD, WorkModelLevel.OK}
    assert run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel()).assessed == 0


def test_step_without_postings_to_assess_calls_no_model() -> None:
    store = InMemoryStorage(postings=[item(1)])

    def no_model() -> FakeModel:
        raise ModelError("not configured")

    assert run_step(store, TODAY, ENV, lambda _: document(), no_model).errors == {}


def test_step_stops_at_its_cost_cap() -> None:
    store = InMemoryStorage(
        postings=[item(i) for i in range(12)],
        stored_verdicts=[verdict(i, Decision.APPLY) for i in range(12)],
    )
    env = ENV | {"KLARFLUX_WORK_MODEL_MAX_COST_EUR": "0.0001"}
    step = run_step(
        store, TODAY, env, lambda _: document(), lambda: FakeModel(reply=levels(*["good"] * 10))
    )
    assert step.assessed == 10
    assert step.notices == [NOTICE_CAP]


def test_postings_to_apply_to_come_first_by_role_then_work_model() -> None:
    postings = [item(i) for i in range(1, 8)]
    postings[5] = item(6, date(2026, 11, 20))
    verdicts = [
        verdict(1, Decision.APPLY, Level.GOOD),
        verdict(2, Decision.APPLY, Level.VERY_GOOD),
        verdict(3, Decision.APPLY_WITH_QUESTION, Level.GOOD),
        verdict(4, Decision.APPLY, Level.GOOD),
        verdict(5, Decision.READ_FIRST),
        verdict(6, Decision.APPLY, Level.GOOD),
    ]
    work = [
        assessment(1, WorkModelLevel.OK),
        assessment(2, WorkModelLevel.OK),
        assessment(3, WorkModelLevel.VERY_GOOD),
        assessment(6, WorkModelLevel.UNKNOWN),
    ]
    ranked = build(postings, [fit(i) for i in range(1, 8)], verdicts, work)
    assert [e.posting_key for e in ranked] == [
        key(2),
        key(3),
        key(4),
        key(6),
        key(1),
        key(5),
        key(7),
    ]
    first = ranked[0]
    assert (first.decision, first.role_level, first.work_model) == (
        Decision.APPLY,
        Level.VERY_GOOD,
        WorkModelLevel.OK,
    )


def test_verdict_inbox_takes_decision_and_role_level() -> None:
    lines = "\n".join(
        json.dumps(line)
        for line in [
            {
                "posting_key": key(1),
                "verdict": "keep",
                "decision": "apply",
                "role_level": "very_good",
                "given_on": "2026-11-29",
            },
            {
                "posting_key": key(2),
                "verdict": "keep",
                "decision": "read_first",
                "given_on": "2026-11-29",
            },
            {
                "posting_key": key(3),
                "verdict": "dismiss",
                "decision": "apply",
                "given_on": "2026-11-29",
            },
            {
                "posting_key": key(4),
                "verdict": "keep",
                "decision": "read_first",
                "role_level": "good",
                "given_on": "2026-11-29",
            },
        ]
    )
    parsed = parse_inbox(lines, {key(i) for i in range(1, 5)}, TODAY)
    assert [(v.posting_key, v.decision, v.role_level) for v in parsed.verdicts] == [
        (key(1), Decision.APPLY, Level.VERY_GOOD),
        (key(2), Decision.READ_FIRST, None),
    ]
    assert parsed.invalid == 2


def test_a_role_level_needs_a_decision_to_apply() -> None:
    with pytest.raises(ValidationError):
        verdict(1, None, Level.GOOD)


def test_verdict_with_new_role_level_is_a_new_verdict() -> None:
    store = InMemoryStorage(postings=[item(1)])
    store.append_verdicts([verdict(1, Decision.APPLY)])
    store.append_verdicts([verdict(1, Decision.APPLY, Level.GOOD)])
    assert len(store.verdicts()) == 2


def test_a_posting_is_assessed_once() -> None:
    store = InMemoryStorage()
    store.append_work_models([assessment(1, WorkModelLevel.GOOD)])
    with pytest.raises(StorageError):
        store.append_work_models([assessment(1, WorkModelLevel.OK)])


def test_long_texts_keep_every_batch_within_the_text_limit() -> None:
    long_text = "x" * (MAX_BATCH_TEXT // 3)
    model = FakeModel(reply=levels(*["good"] * 3))
    outcome = assess(
        [item(n) for n in range(1, 8)],
        PROFILE,
        "v1",
        model,
        TODAY,
        PRICES,
        max_cost_eur=Decimal(100),
        text_for=lambda p: long_text,
    )
    assert [prompt.count(long_text) for prompt in model.prompts] == [3, 3, 1]
    assert len(outcome.results) == 7
