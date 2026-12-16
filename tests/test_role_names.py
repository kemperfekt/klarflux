"""Role names learned at the apply decision (#143). Synthetic data only (ADR-0011)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from klarflux.ai import Prices
from klarflux.batching import MAX_BATCH_TEXT
from klarflux.google_drive import Document
from klarflux.models import (
    Decision,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    RoleName,
    RoleNameMatch,
    RoleNameOrigin,
    RoleNameStatus,
    Verdict,
    latest_role_names,
)
from klarflux.role_names import (
    NOTICE_CAP,
    NOTICE_NO_SEED,
    NOTICE_PROPOSED,
    alert_suggestions,
    build_prompt,
    judge,
    parse_answers,
    parse_inbox,
    run_step,
    to_judge,
)
from klarflux.shortlist import build
from klarflux.storage import InMemoryStorage, StorageError
from tests.factories import posting
from tests.fake_model import FakeModel

TODAY = date(2026, 11, 30)
PRICES = Prices(input_eur=Decimal("1.0"), output_eur=Decimal("5.0"))
INBOX = "synthetic-inbox-id"
SAME_FOR_TEN = [{"id": i, "same_as": "Solutions Engineer", "reason": "Same."} for i in range(1, 11)]


def key(number: int) -> str:
    return f"https://jobs.example.com/{number}"


def item(number: int, title: str = "Synthetic Role") -> Any:
    return posting(posting_key=key(number), url=key(number), title=title, found_on=TODAY)


def name(
    value: str,
    status: RoleNameStatus = RoleNameStatus.APPROVED,
    origin: RoleNameOrigin = RoleNameOrigin.SEED,
    added_on: date = TODAY,
) -> RoleName:
    return RoleName(name=value, origin=origin, status=status, added_on=added_on)


def apply(number: int, decision: Decision = Decision.APPLY) -> PostingVerdict:
    return PostingVerdict(
        posting_key=key(number),
        given_on=TODAY,
        verdict=Verdict.KEEP,
        taken_over_on=TODAY,
        decision=decision,
    )


def replies(*answers: dict[str, Any]) -> FakeModel:
    return FakeModel(reply=lambda prompt: json.dumps(list(answers)))


def reader(text: str) -> Any:
    return lambda document_id: Document(text=text, version="v1")


def line(**fields: Any) -> str:
    return json.dumps({"origin": "seed", "status": "approved", "added_on": "2026-11-30"} | fields)


# Model


def test_names_are_compared_case_and_space_insensitively() -> None:
    entries = [name("Solutions  Engineer"), name("solutions engineer", RoleNameStatus.REJECTED)]
    latest = latest_role_names(entries)
    assert list(latest) == ["solutions engineer"]
    assert latest["solutions engineer"].status is RoleNameStatus.REJECTED


def test_storage_rejects_the_same_entry_twice() -> None:
    storage = InMemoryStorage()
    storage.append_role_names([name("Solutions Engineer")])
    with pytest.raises(StorageError):
        storage.append_role_names([name("solutions engineer")])
    storage.append_role_names([name("Solutions Engineer", RoleNameStatus.REJECTED)])


def test_a_posting_is_matched_at_most_once() -> None:
    match = RoleNameMatch(
        posting_key=key(1),
        judged_on=TODAY,
        role_name="Solutions Engineer",
        new=False,
        reason="Same core task.",
        model="fake-model",
    )
    storage = InMemoryStorage()
    storage.append_role_name_matches([match])
    with pytest.raises(StorageError):
        storage.append_role_name_matches([match])


# Inbox


def test_inbox_lines_are_validated_one_by_one() -> None:
    text = "\n".join(
        [
            "# comment",
            line(name="Solutions Engineer"),
            line(name="Product Manager", status="rejected"),
            line(name="Deployment Lead", origin="discovered", example_posting_key=key(1)),
            line(name="Unknown example", example_posting_key=key(99)),
            line(name="From the future", added_on="2026-12-24"),
            line(name="Bad status", status="maybe"),
            json.dumps({"name": "Extra field", "colour": "red"}),
            "not json",
        ]
    )
    entries, invalid = parse_inbox(text, {key(1)}, TODAY)
    assert [e.name for e in entries] == ["Solutions Engineer", "Product Manager", "Deployment Lead"]
    assert invalid == 5


# Judgement


def test_the_prompt_lists_every_known_name_with_its_code_and_status() -> None:
    prompt = build_prompt(
        [name("Solutions Engineer"), name("Product Manager", RoleNameStatus.REJECTED)],
        [item(1, "Lösungsingenieurin")],
    )
    assert "- R1: Solutions Engineer [approved]" in prompt
    assert "- R2: Product Manager [rejected]" in prompt
    assert '<posting id="1">\nLösungsingenieurin |' in prompt


def test_a_variant_is_matched_to_the_listed_name() -> None:
    model = replies({"id": 1, "same_as": "solutions engineer", "reason": "Same core task."})
    outcome = judge([item(1)], [name("Solutions Engineer")], model, TODAY, PRICES, Decimal("1"))
    assert [(m.role_name, m.new) for m in outcome.matches] == [("Solutions Engineer", False)]
    assert outcome.proposed == []


QUALIFIED = [
    name("Solutions Engineer / Pre-Sales Engineer"),
    name("Implementation Manager (SaaS)"),
    name("Product Manager", RoleNameStatus.REJECTED),
]


@pytest.mark.parametrize(
    ("same_as", "expected"),
    [
        ("R1", "Solutions Engineer / Pre-Sales Engineer"),
        ("r2", "Implementation Manager (SaaS)"),
        (" R3 ", "Product Manager"),
        ("implementation manager (saas)", "Implementation Manager (SaaS)"),
        ("Implementation Manager (SaaS) [approved]", "Implementation Manager (SaaS)"),
        ("Product Manager (rejected)", "Product Manager"),
    ],
)
def test_a_same_as_answer_by_code_or_listed_name_is_matched(same_as: str, expected: str) -> None:
    model = replies({"id": 1, "same_as": same_as, "reason": "Same core task."})
    outcome = judge([item(1)], QUALIFIED, model, TODAY, PRICES, Decimal("1"))
    assert [(m.role_name, m.new) for m in outcome.matches] == [(expected, False)]
    assert outcome.invalid == 0
    assert outcome.proposed == []


@pytest.mark.parametrize("same_as", ["R4", "R0", "Implementation Manager", "Solutions Engineer"])
def test_a_same_as_answer_without_a_listed_code_or_name_is_invalid(same_as: str) -> None:
    # A shortened name is not guessed: "Solutions Engineer" could be another role (#291).
    model = replies({"id": 1, "same_as": same_as, "reason": "Close."})
    outcome = judge([item(1)], QUALIFIED, model, TODAY, PRICES, Decimal("1"))
    assert outcome.matches == []
    assert outcome.invalid == 1


def test_a_new_role_is_proposed_with_the_posting_as_example() -> None:
    model = replies(
        {"id": 1, "new_name": "Deployment Strategist", "reason": "Leads deployments."},
        {"id": 2, "new_name": "deployment strategist", "reason": "Leads deployments too."},
    )
    outcome = judge(
        [item(1), item(2)], [name("Solutions Engineer")], model, TODAY, PRICES, Decimal("1")
    )
    assert [(m.role_name, m.new) for m in outcome.matches] == [
        ("Deployment Strategist", True),
        ("Deployment Strategist", False),
    ]
    assert [(p.name, p.origin, p.status, p.example_posting_key) for p in outcome.proposed] == [
        ("Deployment Strategist", RoleNameOrigin.DISCOVERED, RoleNameStatus.PROPOSED, key(1))
    ]


def test_a_new_name_equal_to_a_rejected_name_is_a_match_not_a_proposal() -> None:
    model = replies({"id": 1, "new_name": "Product Manager", "reason": "Owns a product."})
    known = [name("Product Manager", RoleNameStatus.REJECTED)]
    outcome = judge([item(1)], known, model, TODAY, PRICES, Decimal("1"))
    assert [(m.role_name, m.new) for m in outcome.matches] == [("Product Manager", False)]
    assert outcome.proposed == []


def test_a_same_as_answer_naming_an_unknown_role_is_invalid() -> None:
    model = replies({"id": 1, "same_as": "Astronaut", "reason": "Invented."})
    outcome = judge([item(1)], [name("Solutions Engineer")], model, TODAY, PRICES, Decimal("1"))
    assert outcome.matches == []
    assert outcome.invalid == 1
    assert not outcome.failures


def test_an_answer_without_a_list_is_diagnosed_once_per_batch() -> None:
    model = FakeModel(reply=lambda _: "no list")
    outcome = judge([item(1), item(2)], [name("Product Manager")], model, TODAY, PRICES, Decimal(1))
    assert outcome.invalid == 2
    assert outcome.failures == {"role-names-invalid-no-list": 1}


@pytest.mark.parametrize(
    "answer",
    [
        {"id": 1, "same_as": "A", "new_name": "B", "reason": "Both."},
        {"id": 1, "reason": "Neither."},
        {"id": 1, "same_as": "A", "reason": " "},
        {"id": 2, "same_as": "A", "reason": "Out of range."},
    ],
)
def test_malformed_answers_are_left_out(answer: dict[str, Any]) -> None:
    assert parse_answers(json.dumps([answer]), 1) == {}


def test_judging_stops_at_the_cost_cap() -> None:
    postings = [item(n) for n in range(1, 13)]
    model = replies(
        *({"id": i, "same_as": "Solutions Engineer", "reason": "Same."} for i in range(1, 11))
    )
    outcome = judge(postings, [name("Solutions Engineer")], model, TODAY, PRICES, Decimal("0.001"))
    assert outcome.calls == 1
    assert outcome.stopped_by_cap


def test_only_apply_decisions_without_a_match_are_judged() -> None:
    storage = InMemoryStorage(postings=[item(1), item(2), item(3), item(4)])
    storage.stored_verdicts = [
        apply(1),
        apply(2, Decision.APPLY_WITH_QUESTION),
        apply(3, Decision.READ_FIRST),
    ]
    storage.matches = [
        RoleNameMatch(
            posting_key=key(2),
            judged_on=TODAY,
            role_name="Solutions Engineer",
            new=False,
            reason="Same.",
            model="fake-model",
        )
    ]
    assert [p.posting_key for p in to_judge(storage)] == [key(1)]


# Alert suggestions


def test_alert_suggestions_combine_approved_names_and_locations() -> None:
    names = [
        name("Solutions Engineer"),
        name("Product Manager", RoleNameStatus.REJECTED),
        name("Deployment Strategist", RoleNameStatus.PROPOSED, RoleNameOrigin.DISCOVERED),
        name("Deployment Strategist", RoleNameStatus.APPROVED, RoleNameOrigin.DISCOVERED),
    ]
    suggestions = alert_suggestions(names, "Germany; Musterstadt ; ")
    assert [(s.role_name, s.location) for s in suggestions] == [
        ("Solutions Engineer", "Germany"),
        ("Solutions Engineer", "Musterstadt"),
        ("Deployment Strategist", "Germany"),
        ("Deployment Strategist", "Musterstadt"),
    ]


# Step


def env(**extra: str) -> dict[str, str]:
    return {"KLARFLUX_ROLE_NAME_INBOX_ID": INBOX, "KLARFLUX_ALERT_LOCATIONS": "Germany"} | extra


def test_the_step_takes_over_judges_and_suggests() -> None:
    storage = InMemoryStorage(postings=[item(1)], stored_verdicts=[apply(1)])
    inbox = line(name="Solutions Engineer")
    model = replies({"id": 1, "new_name": "Deployment Strategist", "reason": "Leads deployments."})
    step = run_step(storage, TODAY, env(), reader(inbox), lambda: model)
    assert (step.taken_over, step.judged, step.proposed, step.suggestions) == (1, 1, 1, 1)
    assert step.notices == [NOTICE_PROPOSED]
    assert [n.name for n in storage.role_names()] == ["Solutions Engineer", "Deployment Strategist"]
    assert [(s.role_name, s.location) for s in storage.alert_suggestions] == [
        ("Solutions Engineer", "Germany")
    ]
    again = run_step(storage, TODAY, env(), reader(inbox), lambda: model)
    assert (again.taken_over, again.judged, again.proposed) == (0, 0, 0)


def test_nothing_is_judged_without_known_names() -> None:
    storage = InMemoryStorage(postings=[item(1)], stored_verdicts=[apply(1)])
    model = FakeModel()
    step = run_step(storage, TODAY, env(), reader(""), lambda: model)
    assert step.notices == [NOTICE_NO_SEED]
    assert model.prompts == []
    assert storage.role_name_matches() == []


def test_a_model_failure_never_fails_the_run() -> None:
    storage = InMemoryStorage(
        postings=[item(1)],
        stored_verdicts=[apply(1)],
        stored_role_names=[name("Solutions Engineer")],
    )
    step = run_step(storage, TODAY, env(), reader(""), lambda: FakeModel(fail=True))
    assert step.judged == 0
    assert sum(step.errors.values()) == 1


def test_an_unreadable_inbox_is_counted_and_judging_goes_on() -> None:
    storage = InMemoryStorage(
        postings=[item(1)],
        stored_verdicts=[apply(1)],
        stored_role_names=[name("Solutions Engineer")],
    )

    def broken(document_id: str) -> Document:
        raise OSError("unreachable")

    model = replies({"id": 1, "same_as": "Solutions Engineer", "reason": "Same."})
    step = run_step(storage, TODAY, env(), broken, lambda: model)
    assert step.errors["role-name-inbox-unreadable"] == 1
    assert step.judged == 1


def test_the_cap_notice_is_given() -> None:
    postings = [item(n) for n in range(1, 13)]
    storage = InMemoryStorage(
        postings=postings,
        stored_verdicts=[apply(n) for n in range(1, 13)],
        stored_role_names=[name("Solutions Engineer")],
    )
    model = replies(
        *({"id": i, "same_as": "Solutions Engineer", "reason": "Same."} for i in range(1, 11))
    )
    step = run_step(
        storage, TODAY, env(KLARFLUX_ROLE_NAME_MAX_COST_EUR="0.001"), reader(""), lambda: model
    )
    assert NOTICE_CAP in step.notices


# Shortlist


def test_the_shortlist_shows_the_matched_role_name() -> None:
    fit = RoleFitResult(
        posting_key=key(1),
        classified_on=TODAY,
        fit=RoleFit.FITS,
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
    )
    match = RoleNameMatch(
        posting_key=key(1),
        judged_on=TODAY,
        role_name="Deployment Strategist",
        new=True,
        reason="Leads deployments.",
        model="fake-model",
    )
    items = build([item(1)], [fit], [apply(1)], role_name_matches=[match])
    assert items[0].role_name == "Deployment Strategist"


def test_long_texts_keep_every_batch_within_the_text_limit() -> None:
    long_text = "x" * (MAX_BATCH_TEXT // 3)
    model = replies(*SAME_FOR_TEN[:3])
    outcome = judge(
        [item(n) for n in range(1, 8)],
        [name("Solutions Engineer")],
        model,
        TODAY,
        PRICES,
        Decimal(100),
        text_for=lambda p: long_text,
    )
    assert [prompt.count(long_text) for prompt in model.prompts] == [3, 3, 1]
    assert len(outcome.matches) == 7
