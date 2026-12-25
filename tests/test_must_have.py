"""Must-have check against no-gos (ADR-0032, #212). Synthetic data only (ADR-0011)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from klarflux.ai import Completion, Model, ModelError, Prices
from klarflux.exclusions import latest_checks
from klarflux.models import (
    CheckResult,
    CoarseOutcome,
    MustHaveCheck,
    NoGo,
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Source,
    SourceType,
    Verdict,
)
from klarflux.must_have import BATCH_SIZE, MAX_TOKENS, NO_TEXT_REASON, check, parse_facts
from klarflux.must_have_facts import Facts, compare
from klarflux.must_have_step import (
    MAX_TEXT_TRIES,
    NOTICE_CAP,
    NOTICE_KEPT_CONFLICT,
    NOTICE_NO_GOS,
    NOTICE_NOT_STARTED,
    STATUS_NO_GOS,
    STATUS_NOT_STARTED,
    STATUS_RAN,
    MustHaveStep,
    run_step,
    to_check,
    validate,
)
from klarflux.storage import InMemoryStorage, StorageError
from klarflux.title_triage import Texts
from tests.factories import posting, source
from tests.fake_model import FakeModel

TODAY = date(2026, 12, 7)
PRICES = Prices(input_eur=Decimal("1.0"), output_eur=Decimal("5.0"))


def synthetic_text(p: Posting) -> str:
    return "Synthetic posting text."


HOME = ("Musterstadt", "Musterland")
NEARBY = "Beispielburg"


def no_go(no_go_id: str, type_: str, **overrides: Any) -> NoGo:
    values: dict[str, Any] = {
        "no_go_id": no_go_id,
        "type": type_,
        "statement": "Synthetic no-go.",
        "status": "active",
        "added_on": TODAY,
        "changed_on": TODAY,
    }
    return NoGo.model_validate(values | overrides)


NO_GOS = [
    no_go("tech", "technical_depth"),
    no_go("platform", "platform_or_domain"),
    no_go("travel", "travel", values=HOME, limit=20),
    no_go("presence", "presence", values=HOME, exception=NEARBY, limit=1),
    no_go("region", "region", values=("Fernland",)),
    no_go("sales", "sales"),
    no_go("language", "language", values=("English", "German")),
    no_go("contract", "contract", values=("freelance", "part_time", "working_student", "junior")),
    no_go("method", "method"),
    no_go("salary", "salary", limit=70000),
]


def facts(**values: Any) -> Facts:
    return Facts.model_validate({"id": 1} | values)


def judge(location: str | None = "Musterstadt", **values: Any) -> tuple[str, tuple[str, ...]]:
    found = compare(facts(**values), NO_GOS, posting(location=location))
    return found.result.value, found.no_go_ids


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({}, ("clear", ())),
        ({"technical_core": True, "technical_experience_must": True}, ("conflict", ("tech",))),
        ({"technical_core": True, "technical_experience_must": None}, ("clear", ())),
        ({"platform_core_must": True}, ("conflict", ("platform",))),
        ({"travel_share": 20, "travel_overnight": True}, ("clear", ())),
        ({"travel_share": 40, "travel_overnight": True}, ("conflict", ("travel",))),
        ({"travel_share": 40, "travel_scope": "national"}, ("conflict", ("travel",))),
        (
            {"travel_share": 40, "travel_overnight": False, "travel_area": "around Musterstadt"},
            ("clear", ()),
        ),
        ({"travel_share": 40}, ("unclear", ("travel",))),
        ({"work_mode": "hybrid", "workplace": "Musterstadt"}, ("clear", ())),
        ({"work_mode": "hybrid", "workplace": "Weitweg"}, ("conflict", ("presence",))),
        ({"work_mode": "on_site", "workplace": NEARBY}, ("conflict", ("presence",))),
        ({"work_mode": "hybrid", "workplace": NEARBY, "office_days": 1}, ("clear", ())),
        (
            {"work_mode": "hybrid", "workplace": NEARBY, "office_days": 3},
            ("conflict", ("presence",)),
        ),
        ({"work_mode": "hybrid", "workplace": NEARBY}, ("unclear", ("presence",))),
        ({"work_mode": "remote", "workplace": "Weitweg"}, ("clear", ())),
        ({"work_mode": "remote", "residence_abroad_required": True}, ("conflict", ("presence",))),
        ({"workplace": "Fernland"}, ("conflict", ("region",))),
        ({"sales_core": True}, ("conflict", ("sales",))),
        ({"languages_required": ["German", "english"]}, ("clear", ())),
        ({"languages_required": ["French"]}, ("conflict", ("language",))),
        ({"contract": "freelance"}, ("conflict", ("contract",))),
        ({"part_time": True}, ("conflict", ("contract",))),
        ({"seniority": "junior"}, ("conflict", ("contract",))),
        ({"seniority": "senior"}, ("clear", ())),
        ({"method_core": "classic_project_management"}, ("conflict", ("method",))),
        ({"method_core": "process_modelling"}, ("conflict", ("method",))),
        ({"salary_max": 60000}, ("conflict", ("salary",))),
        ({"salary_max": 90000}, ("clear", ())),
    ],
)
def test_each_no_go_type(values: dict[str, Any], expected: tuple[str, tuple[str, ...]]) -> None:
    assert judge(**values) == expected


def test_hybrid_without_any_place_is_unclear() -> None:
    assert judge(location=None, work_mode="hybrid") == ("unclear", ("presence",))
    assert judge(location="Musterstadt", work_mode="hybrid") == ("clear", ())


def test_unstated_facts_never_conflict() -> None:
    assert judge(location=None) == ("clear", ())


def test_conflict_wins_over_unclear_and_names_every_no_go() -> None:
    found = compare(
        facts(travel_share=40, sales_core=True, salary_max=1),
        NO_GOS,
        posting(location="Musterstadt"),
    )
    assert found.result is CheckResult.CONFLICT
    assert found.no_go_ids == ("sales", "salary")
    assert found.reason and "quota" in found.reason


def test_learnable_requirements_are_a_growth_area() -> None:
    found = compare(
        facts(technical_core=False, technologies=["Terraform", "Kubernetes"], platforms=["SAP"]),
        NO_GOS,
        posting(),
    )
    assert found.result is CheckResult.CLEAR
    assert found.growth_area == "Terraform; Kubernetes; SAP"
    deep = compare(
        facts(technical_core=True, technical_experience_must=True, technologies=["Go"]),
        NO_GOS,
        posting(),
    )
    assert deep.growth_area is None


def test_retired_or_absent_no_go_types_are_not_applied() -> None:
    found = compare(facts(sales_core=True), [no_go("salary", "salary", limit=1)], posting())
    assert found.result is CheckResult.CLEAR


def test_no_go_needs_its_values_and_limit() -> None:
    with pytest.raises(ValidationError):
        no_go("travel", "travel", values=HOME)
    with pytest.raises(ValidationError):
        no_go("region", "region")
    with pytest.raises(ValidationError):
        no_go("contract", "contract", values=("permanent",))
    with pytest.raises(ValidationError):
        no_go("sales", "sales", exception=NEARBY)


def test_parse_facts_drops_malformed_entries() -> None:
    text = json.dumps(
        [
            {"id": 1, "travel_share": 30},
            {"id": 1, "sales_core": True},
            {"id": 9},
            {"id": "first"},
            "not an entry",
            {"id": 3, "travel_share": 30},
        ]
    )
    parsed = parse_facts("Here you go: " + text, 3)
    assert list(parsed) == [3]  # a number answered twice gets no answer (#201)
    assert parsed[3].travel_share == 30
    assert parse_facts("no list", 1) == {}
    assert parse_facts("[{broken", 1) == {}


def test_an_invalid_field_counts_as_not_stated_and_keeps_the_other_facts() -> None:
    text = json.dumps(
        [
            {"id": 1, "travel_share": 300, "sales_core": True},
            {"id": 2, "work_mode": "on-site", "seniority": "principal", "part_time": True},
            {"id": 3, "unknown_field": True, "technologies": ["", "Python"], "office_days": 2},
        ]
    )
    parsed = parse_facts(text, 3)
    assert list(parsed) == [1, 2, 3]
    assert (parsed[1].travel_share, parsed[1].sales_core) == (None, True)
    assert (parsed[2].work_mode, parsed[2].seniority, parsed[2].part_time) == (None, None, True)
    assert (parsed[3].technologies, parsed[3].office_days) == ([], 2)


FULL_FACTS: dict[str, Any] = {
    "technical_core": False,
    "technical_experience_must": False,
    "technologies": ["Microsoft Power BI", "Atlassian Jira", "Python", "SQL", "Azure DevOps"],
    "platform_core_must": False,
    "platforms": ["SAP S/4HANA", "Salesforce", "ServiceNow", "Microsoft Azure", "Workday"],
    "languages_required": ["German", "English", "French"],
    "travel_share": 20,
    "travel_overnight": True,
    "travel_scope": "international",
    "travel_area": "customer sites in Germany, Austria and Switzerland",
    "work_mode": "hybrid",
    "office_days": 2,
    "workplace": "head office or one of the regional offices",
    "residence_abroad_required": False,
    "contract": "employment",
    "part_time": False,
    "seniority": "senior",
    "sales_core": False,
    "method_core": "process_modelling",
    "salary_max": 95000,
}

CHARS_PER_TOKEN = 2
"""Conservative for indented JSON: field names, quotes and spaces cost many tokens."""


@dataclass
class LimitedModel:
    """Answers every posting with all facts as indented JSON, cut off at ``max_tokens``
    like a real model; tokens are estimated from characters."""

    name: str = "limited-model"
    limits: list[int] = field(default_factory=list)

    def complete(self, system: str, prompt: str, max_tokens: int) -> Completion:
        self.limits.append(max_tokens)
        count = prompt.count("\nText: ")
        answer = json.dumps([{"id": i} | FULL_FACTS for i in range(1, count + 1)], indent=2)
        tokens = len(answer) // CHARS_PER_TOKEN
        if tokens > max_tokens:
            cut = answer[: max_tokens * CHARS_PER_TOKEN]
            return Completion(cut, 1000, max_tokens, stop_reason="max_tokens")
        return Completion(answer, 1000, tokens, stop_reason="end_turn")


def test_a_full_batch_of_complete_answers_is_not_cut_off() -> None:
    model = LimitedModel()
    outcome = check(
        postings(BATCH_SIZE), NO_GOS, lambda: model, TODAY, PRICES, Decimal(1), synthetic_text
    )
    assert model.limits == [MAX_TOKENS]
    assert not outcome.failures
    assert len(outcome.results) == BATCH_SIZE
    assert 0 < outcome.max_output_tokens <= MAX_TOKENS


def test_a_cut_off_answer_keeps_only_the_entries_before_the_cut() -> None:
    model = LimitedModel()

    def small_limit() -> Model:
        class Small:
            name = model.name

            def complete(self, system: str, prompt: str, max_tokens: int) -> Completion:
                return model.complete(system, prompt, max_tokens // 4)

        return Small()

    outcome = check(
        postings(BATCH_SIZE), NO_GOS, small_limit, TODAY, PRICES, Decimal(1), synthetic_text
    )
    kept = len(outcome.results)
    assert 0 < kept < BATCH_SIZE
    assert [r.posting_key for r in outcome.results] == [
        p.posting_key for p in postings(BATCH_SIZE)[:kept]
    ]
    assert outcome.failures["must-have-invalid-truncated"] == 1
    assert outcome.failures["must-have-invalid-answer"] == BATCH_SIZE - kept


def postings(count: int, **overrides: Any) -> list[Posting]:
    return [
        posting(
            posting_key=f"https://jobs.example.com/{i}",
            url=f"https://jobs.example.com/{i}",
            **overrides,
        )
        for i in range(count)
    ]


def reply_with(**values: Any) -> Any:
    def reply(prompt: str) -> str:
        count = prompt.count("\nText: ")
        return json.dumps([{"id": i} | values for i in range(1, count + 1)])

    return reply


def run_check(items: list[Posting], model: FakeModel, **kwargs: Any) -> Any:
    options: dict[str, Any] = {
        "max_cost_eur": Decimal("1.0"),
        "text_for": lambda p: "Synthetic posting text.",
    } | kwargs
    return check(items, NO_GOS, lambda: model, TODAY, PRICES, **options)


def test_check_stores_conflicts_with_reason_and_model() -> None:
    model = FakeModel(reply=reply_with(sales_core=True))
    outcome = run_check(postings(3), model)
    assert outcome.calls == 1
    assert [r.result for r in outcome.results] == [CheckResult.CONFLICT] * 3
    assert outcome.results[0].no_go_ids == ("sales",)
    assert outcome.results[0].model == "fake-model"


def test_prompt_holds_no_personal_values() -> None:
    model = FakeModel(reply=reply_with())
    run_check(postings(2), model)
    for value in (*HOME, NEARBY, "Fernland", "70000"):
        assert value not in model.prompts[0]


def test_posting_without_text_is_unclear_without_a_model_call() -> None:
    model = FakeModel(reply=reply_with())
    outcome = run_check(postings(2), model, text_for=lambda p: None)
    assert model.prompts == []
    assert outcome.without_text == 2
    assert {(r.result, r.reason, r.model) for r in outcome.results} == {
        (CheckResult.UNCLEAR, NO_TEXT_REASON, None)
    }


def test_invalid_answer_stores_nothing_so_the_posting_is_tried_again() -> None:
    outcome = run_check(postings(2), FakeModel(reply=lambda prompt: "[]"))
    assert outcome.results == []
    assert outcome.failures["must-have-invalid-answer"] == 2
    assert outcome.failures["must-have-invalid-partial"] == 1


def test_the_model_is_created_only_for_postings_with_text() -> None:
    def no_model() -> FakeModel:
        raise ModelError("not configured")

    items = postings(2)
    text = {items[1].posting_key: "Synthetic posting text."}

    def text_for(p: Posting) -> str | None:
        return text.get(p.posting_key)

    outcome = check(items, NO_GOS, no_model, TODAY, PRICES, Decimal(1), lambda p: None)
    assert outcome.without_text == 2
    with pytest.raises(ModelError):
        check(items, NO_GOS, no_model, TODAY, PRICES, Decimal(1), text_for)


def test_step_treats_a_failing_reader_as_without_text() -> None:
    store = store_with(postings(1, found_on=TODAY))

    def failing(s: Source, url: str) -> str:
        raise RuntimeError("page gone")

    found = run_step(store, TODAY, ENV, lambda: FakeModel(), failing)
    assert (found.checked, found.without_text) == (1, 1)


def test_invalid_limits_fall_back_to_defaults() -> None:
    store = store_with(postings(1, found_on=TODAY))
    env = ENV | {"KLARFLUX_MUST_HAVE_MAX_POSTINGS": "many", "KLARFLUX_MUST_HAVE_MAX_COST_EUR": "x"}
    assert step(store, FakeModel(reply=reply_with()), env).checked == 1


def test_check_respects_the_cost_cap_and_batch_size() -> None:
    model = FakeModel(reply=reply_with())
    outcome = run_check(postings(25), model, max_cost_eur=Decimal("0.001"))
    assert outcome.calls == 1
    assert len(outcome.results) == 10
    assert outcome.stopped_by_cap


def test_model_errors_are_counted() -> None:
    outcome = run_check(postings(2), FakeModel(fail=True))
    assert outcome.results == []
    assert sum(outcome.failures.values()) == 1


def verdict(key: str, value: Verdict) -> PostingVerdict:
    return PostingVerdict(posting_key=key, given_on=TODAY, verdict=value, taken_over_on=TODAY)


def result(key: str, value: CheckResult, model: str | None = "fake-model") -> MustHaveCheck:
    return MustHaveCheck(
        posting_key=key,
        checked_on=TODAY,
        result=value,
        no_go_ids=("sales",) if value is CheckResult.CONFLICT else (),
        reason="Synthetic." if value is CheckResult.CONFLICT else None,
        model=model,
        prompt_version=1,
    )


def test_new_postings_first_then_postings_with_a_verdict() -> None:
    old = posting(posting_key="https://jobs.example.com/old", found_on=date(2026, 11, 1))
    judged = posting(posting_key="https://jobs.example.com/judged", found_on=date(2026, 11, 2))
    done = posting(posting_key="https://jobs.example.com/done", found_on=date(2026, 11, 3))
    filtered = posting(
        posting_key="https://jobs.example.com/filtered",
        found_on=TODAY,
        outcome=CoarseOutcome.FILTERED,
        rule_ids=("no-internship",),
        reason="Synthetic.",
    )
    new = posting(posting_key="https://jobs.example.com/new", found_on=TODAY)
    latest = {
        p.posting_key: verdict(p.posting_key, Verdict.DISMISS) for p in (judged, done, filtered)
    }
    checks = [result(done.posting_key, CheckResult.CLEAR)]
    todo = to_check([old, judged, done, filtered, new], checks, latest, date(2026, 12, 1))
    assert [p.posting_key for p in todo] == [new.posting_key, judged.posting_key]


def fit(key: str, value: RoleFit) -> RoleFitResult:
    return RoleFitResult(
        posting_key=key,
        classified_on=TODAY,
        fit=value,
        reason="Synthetic.",
        model="fake-model",
        profile_version="v1",
    )


def test_postings_that_can_reach_the_shortlist_come_first() -> None:
    since = date(2026, 12, 1)
    old_open = posting(posting_key="https://jobs.example.com/old-open", found_on=date(2026, 11, 2))
    old_unsure = posting(
        posting_key="https://jobs.example.com/old-unsure", found_on=date(2026, 11, 3)
    )
    old_closed = posting(
        posting_key="https://jobs.example.com/old-closed", found_on=date(2026, 11, 4)
    )
    kept = posting(posting_key="https://jobs.example.com/kept", found_on=date(2026, 12, 2))
    unfit = posting(posting_key="https://jobs.example.com/unfit", found_on=date(2026, 12, 3))
    dismissed = posting(
        posting_key="https://jobs.example.com/dismissed", found_on=date(2026, 12, 4)
    )
    fresh = posting(posting_key="https://jobs.example.com/fresh", found_on=TODAY)
    fits = {
        old_open.posting_key: fit(old_open.posting_key, RoleFit.FITS),
        old_unsure.posting_key: fit(old_unsure.posting_key, RoleFit.UNSURE),
        old_closed.posting_key: fit(old_closed.posting_key, RoleFit.DOES_NOT_FIT),
        kept.posting_key: fit(kept.posting_key, RoleFit.DOES_NOT_FIT),
        unfit.posting_key: fit(unfit.posting_key, RoleFit.DOES_NOT_FIT),
        dismissed.posting_key: fit(dismissed.posting_key, RoleFit.FITS),
    }
    latest = {
        kept.posting_key: verdict(kept.posting_key, Verdict.KEEP),
        dismissed.posting_key: verdict(dismissed.posting_key, Verdict.DISMISS),
    }
    every = [old_open, old_unsure, old_closed, kept, unfit, dismissed, fresh]
    todo = to_check(every, [], latest, since, fits)
    assert [p.posting_key for p in todo] == [
        fresh.posting_key,
        kept.posting_key,
        old_unsure.posting_key,
        old_open.posting_key,
        dismissed.posting_key,
    ]


def test_step_checks_open_postings_before_unfitting_ones() -> None:
    fitting = posting(posting_key="https://jobs.example.com/fitting", found_on=date(2026, 12, 2))
    unfit = posting(posting_key="https://jobs.example.com/unfit", found_on=TODAY)
    store = store_with([fitting, unfit])
    store.append_role_fits(
        [fit(unfit.posting_key, RoleFit.DOES_NOT_FIT), fit(fitting.posting_key, RoleFit.UNSURE)]
    )
    env = ENV | {"KLARFLUX_MUST_HAVE_MAX_POSTINGS": "1"}
    found = run_step(store, TODAY, env, lambda: FakeModel(), lambda s, url: None)
    assert found.checked == 1
    assert [c.posting_key for c in store.must_have_checks()] == [fitting.posting_key]
    assert NOTICE_CAP not in found.notices


def test_validation_counts_against_latest_verdicts() -> None:
    checks = [
        result("k1", CheckResult.CLEAR),
        result("k2", CheckResult.CONFLICT),
        result("d1", CheckResult.CONFLICT),
        result("d2", CheckResult.UNCLEAR),
        result("d3", CheckResult.UNCLEAR, model=None),
        result("x", CheckResult.CONFLICT),
    ]
    verdicts = [
        verdict("k1", Verdict.KEEP),
        verdict("k2", Verdict.KEEP),
        verdict("d1", Verdict.DISMISS),
        verdict("d2", Verdict.DISMISS),
        verdict("d3", Verdict.DISMISS),
    ]
    found = validate(checks, verdicts)
    assert (found.kept_conflict, found.dismissed_checked, found.dismissed_conflict) == (1, 2, 1)


ENV = {"KLARFLUX_MUST_HAVE_SINCE": "2026-12-01"}


def store_with(items: list[Posting], **kwargs: Any) -> InMemoryStorage:
    return InMemoryStorage(sources=[source()], postings=items, no_gos=list(NO_GOS), **kwargs)


def step(store: InMemoryStorage, model: FakeModel, env: dict[str, str] = ENV) -> Any:
    return run_step(store, TODAY, env, lambda: model, lambda s, url: "Synthetic posting text.")


def test_step_needs_a_start_date_and_active_no_gos() -> None:
    model = FakeModel(reply=reply_with())
    store = store_with(postings(1, found_on=TODAY))
    not_started = step(store, model, {})
    assert not_started.notices == [NOTICE_NOT_STARTED]
    assert not_started.status == STATUS_NOT_STARTED
    store.no_gos = [no_go("sales", "sales", status="proposed")]
    no_gos = step(store, model)
    assert no_gos.notices == [NOTICE_NO_GOS]
    assert no_gos.status == STATUS_NO_GOS
    assert store.checks == [] and model.prompts == []


def test_step_checks_once_and_reports_the_validation() -> None:
    items = postings(2, found_on=TODAY)
    kept = items[0].posting_key
    store = store_with(items, stored_verdicts=[verdict(kept, Verdict.KEEP)])
    model = FakeModel(reply=reply_with(sales_core=True))
    first = step(store, model)
    assert first.status == STATUS_RAN
    assert (first.checked, first.conflicts, first.without_text) == (2, 2, 0)
    assert first.validation.kept_conflict == 1
    assert NOTICE_KEPT_CONFLICT in first.notices
    assert {c.posting_key: c.verdict for c in store.checks}[kept] is Verdict.KEEP
    again = step(store, model)
    assert again.checked == 0
    assert again.validation.kept_conflict == 1


def test_step_announces_postings_beyond_the_limit() -> None:
    store = store_with(postings(3, found_on=TODAY))
    env = ENV | {"KLARFLUX_MUST_HAVE_MAX_POSTINGS": "2"}
    found = step(store, FakeModel(reply=reply_with()), env)
    assert found.checked == 2
    assert NOTICE_CAP in found.notices


def test_step_counts_postings_without_text() -> None:
    store = store_with(postings(1, found_on=TODAY))
    found = run_step(store, TODAY, ENV, lambda: FakeModel(), lambda s, url: None)
    assert (found.checked, found.without_text) == (1, 1)


def test_a_posting_is_checked_at_most_once_per_day() -> None:
    store = InMemoryStorage()
    store.append_must_have_checks([result("k", CheckResult.CLEAR)])
    with pytest.raises(StorageError):
        store.append_must_have_checks([result("k", CheckResult.CONFLICT)])


def test_a_check_with_text_may_follow_one_without_text_on_the_same_day() -> None:
    store = InMemoryStorage()
    with_text = result("k", CheckResult.CLEAR).model_copy(update={"model": "fake-model"})
    without_text = with_text.model_copy(update={"model": None})
    store.append_must_have_checks([without_text])
    store.append_must_have_checks([with_text])
    for again in (with_text, without_text):
        with pytest.raises(StorageError):
            store.append_must_have_checks([again])
    assert latest_checks(store.checks)["k"] == with_text


def test_empty_limits_fall_back_to_defaults() -> None:
    store = store_with(postings(1, found_on=TODAY))
    env = ENV | {"KLARFLUX_MUST_HAVE_MAX_POSTINGS": "", "KLARFLUX_MUST_HAVE_MAX_COST_EUR": ""}
    assert step(store, FakeModel(reply=reply_with()), env).checked == 1


def test_evaluation_set_covers_every_no_go_type() -> None:
    from klarflux.models import NoGoType
    from tools.eval_steps import load_must_have as load

    no_gos, postings_, cases = load()
    assert len(postings_) == len(cases)
    assert {n.type for n in no_gos} == set(NoGoType)
    expected = {c["expected"] for c in cases.values()}
    assert expected >= {"conflict", "clear"}
    covered = {i for c in cases.values() for i in c["expected_no_gos"]}
    assert covered == {n.no_go_id for n in no_gos}


def test_step_that_does_not_run_says_so() -> None:
    assert MustHaveStep().status.startswith("not run")


def test_check_stores_the_work_mode_the_text_names() -> None:
    """The listing filter trusts a clear text only when it names a work model (#308)."""
    stated = run_check(postings(1), FakeModel(reply=reply_with(work_mode="remote")))
    unstated = run_check(postings(1), FakeModel(reply=reply_with()))
    without_text = run_check(postings(1), FakeModel(reply=reply_with()), text_for=lambda p: None)
    assert stated.results[0].work_mode == "remote"
    assert unstated.results[0].work_mode == "not_stated"
    assert without_text.results[0].work_mode is None


def career_page() -> Source:
    return source(
        type=SourceType.CAREER_SITEMAP,
        address="https://jobs.example.com/sitemap.xml",
        name="Example GmbH",
    )


def test_a_text_that_could_not_be_read_is_tried_again_on_later_days() -> None:
    store = store_with(postings(1, found_on=TODAY))
    store.sources = [career_page()]

    def run(day: int, text: str | None) -> Any:
        model = FakeModel(reply=reply_with())
        today = TODAY + timedelta(days=day)
        return run_step(store, today, ENV, lambda: model, lambda s, url: text)

    assert run(0, None).without_text == 1
    assert run(0, "Synthetic posting text.").checked == 0  # once per day
    assert run(1, "Synthetic posting text.").checked == 1
    assert latest_checks(store.checks)[store.all_postings()[0].posting_key].model is not None
    assert run(2, "Synthetic posting text.").checked == 0


def test_a_posting_without_text_is_not_tried_forever() -> None:
    store = store_with(postings(1, found_on=TODAY))
    store.sources = [career_page()]
    for day in range(MAX_TEXT_TRIES + 2):
        run_step(store, TODAY + timedelta(days=day), ENV, lambda: FakeModel(), lambda s, url: None)
    assert len(store.checks) == MAX_TEXT_TRIES


def test_postings_tried_before_come_after_new_ones() -> None:
    tried, new = postings(2, found_on=TODAY)
    checks = [result(tried.posting_key, CheckResult.UNCLEAR, None)]
    texts = Texts(sources=frozenset({tried.source_id}))
    for items in ([tried, new], [new, tried]):
        assert to_check(items, checks, {}, TODAY, texts=texts) == [new, tried]
    assert to_check([tried, new], checks, {}, TODAY, texts=Texts()) == [new]
