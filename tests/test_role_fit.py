from datetime import date
from decimal import Decimal

import pytest

from klarflux.ai import ModelError, Prices
from klarflux.google_drive import Document
from klarflux.models import (
    Posting,
    PostingVerdict,
    RoleFit,
    RoleFitResult,
    Source,
    SourceType,
    Verdict,
)
from klarflux.role_fit import (
    INVALID_REASON,
    NOTICE_CAP,
    NOTICE_NO_MODEL,
    NOTICE_NO_PROFILE,
    NOTICE_PROFILE_EMPTY,
    NOTICE_PROFILE_UNREADABLE,
    SYSTEM,
    Classification,
    build_prompt,
    classify,
    parse_answers,
    run_step,
)
from klarflux.storage import InMemoryStorage
from tests.factories import posting, source
from tests.fake_model import FakeModel, answer_all

TODAY = date(2026, 11, 27)
PRICES = Prices(input_eur=Decimal("1.0"), output_eur=Decimal("5.0"))
PROFILE = "Synthetic role profile: interface of people, process and software."


def postings(count: int) -> list[Posting]:
    return [
        posting(posting_key=f"https://jobs.example.com/{i}", url=f"https://jobs.example.com/{i}")
        for i in range(count)
    ]


def run_classify(
    items: list[Posting],
    model: FakeModel,
    max_postings: int = 100,
    max_cost_eur: str = "1.0",
) -> Classification:
    return classify(
        items,
        PROFILE,
        "2026-11-26T18:38:53Z",
        model,
        TODAY,
        PRICES,
        max_postings=max_postings,
        max_cost_eur=Decimal(max_cost_eur),
    )


def test_prompt_numbers_postings_and_marks_unknown_location() -> None:
    prompt = build_prompt(PROFILE, [posting(location=None), posting(location="Musterstadt")])
    assert "1. Product Manager | Example Analytics GmbH | unknown" in prompt
    assert "2. Product Manager | Example Analytics GmbH | Musterstadt" in prompt
    assert prompt.startswith("Role profile:\n" + PROFILE)


def test_prompt_carries_posting_text_where_given() -> None:
    items = [posting(title="Consultant"), posting(title="Product Owner")]
    prompt = build_prompt(PROFILE, items, ["Own the product roadmap.", None])
    assert (
        "1. Consultant | Example Analytics GmbH | unknown\n   Text: Own the product roadmap."
        in (prompt)
    )
    assert "2. Product Owner | Example Analytics GmbH | unknown" in prompt
    assert prompt.count("Text:") == 1


def test_classify_reads_texts_per_batch_and_counts_them() -> None:
    items = postings(25)
    asked: list[str] = []

    def text_for(p: Posting) -> str | None:
        asked.append(p.posting_key)
        return "Synthetic posting text." if p.posting_key.endswith(("0", "2")) else None

    model = FakeModel()
    outcome = classify(
        items,
        PROFILE,
        "v1",
        model,
        TODAY,
        PRICES,
        max_postings=100,
        max_cost_eur=Decimal("0.001"),
        text_for=text_for,
    )
    assert len(outcome.results) == 20
    assert len(asked) == 20
    assert outcome.with_text == 4
    assert model.prompts[0].count("Text: Synthetic posting text.") == 4


def test_answers_are_validated_strictly() -> None:
    text = """Here you go: [
      {"id": 1, "fit": "fits", "reason": "Good."},
      {"id": 2, "fit": "maybe", "reason": "Invalid fit."},
      {"id": 3, "fit": "unsure", "reason": "   "},
      {"id": 9, "fit": "fits", "reason": "Out of range."},
      {"id": 1, "fit": "does_not_fit", "reason": "Duplicate."}
    ]"""
    answers = parse_answers(text, 3)
    assert list(answers) == [1]
    assert answers[1].fit is RoleFit.FITS


@pytest.mark.parametrize("text", ["", "no json", "[not json]", '{"id": 1}'])
def test_unusable_replies_give_no_answers(text: str) -> None:
    assert parse_answers(text, 2) == {}


def test_classify_stores_every_posting_and_estimates_cost() -> None:
    model = FakeModel(reply=answer_all("does_not_fit", new_for_you=True))
    outcome = run_classify(postings(25), model)
    assert len(outcome.results) == 25
    assert outcome.calls == 2
    assert {r.fit for r in outcome.results} == {RoleFit.DOES_NOT_FIT}
    assert all(r.new_for_you for r in outcome.results)
    assert outcome.cost_eur == Decimal("0.004")


def test_missing_answers_become_unsure() -> None:
    model = FakeModel(reply=lambda prompt: '[{"id": 1, "fit": "fits", "reason": "Ok."}]')
    outcome = run_classify(postings(3), model)
    fits = [r.fit for r in outcome.results]
    assert fits == [RoleFit.FITS, RoleFit.UNSURE, RoleFit.UNSURE]
    assert outcome.results[1].reason == INVALID_REASON
    assert outcome.invalid == 2


def test_failed_calls_leave_postings_unclassified() -> None:
    outcome = run_classify(postings(3), FakeModel(fail=True))
    assert outcome.results == []
    assert outcome.failed_calls == 1


def test_limits_stop_classification() -> None:
    by_count = run_classify(postings(30), FakeModel(), max_postings=10)
    assert len(by_count.results) == 10
    assert by_count.stopped_by_cap
    by_cost = run_classify(postings(60), FakeModel(), max_cost_eur="0.001")
    assert len(by_cost.results) == 20
    assert by_cost.stopped_by_cap


def document(text: str = PROFILE) -> Document:
    return Document(text=text, version="2026-11-26T18:38:53Z")


ENV = {"KLARFLUX_ROLE_PROFILE_ID": "synthetic-document-id"}


def test_step_classifies_unclassified_postings_newest_first() -> None:
    store = InMemoryStorage(postings=postings(3))
    model = FakeModel()
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: model)
    assert step.classified == 3
    assert store.role_fits[0].posting_key == "https://jobs.example.com/2"
    again = run_step(store, TODAY, ENV, lambda _: document(), lambda: model)
    assert again.classified == 0


def test_step_reports_what_is_missing() -> None:
    store = InMemoryStorage(postings=postings(1))
    model = FakeModel()

    def unreadable(_: str) -> Document:
        raise OSError("no access")

    def no_model() -> FakeModel:
        raise ModelError("no project")

    assert run_step(store, TODAY, {}, lambda _: document(), lambda: model).notices == [
        NOTICE_NO_PROFILE
    ]
    step = run_step(store, TODAY, ENV, unreadable, lambda: model)
    assert step.notices == [NOTICE_PROFILE_UNREADABLE]
    assert step.errors["role-profile-unreadable"] == 1
    assert run_step(store, TODAY, ENV, lambda _: document(" "), lambda: model).notices == [
        NOTICE_PROFILE_EMPTY
    ]
    assert run_step(store, TODAY, ENV, lambda _: document(), no_model).notices == [NOTICE_NO_MODEL]
    assert store.role_fits == []


def test_step_counts_errors_and_cap() -> None:
    store = InMemoryStorage(postings=postings(5))
    env = ENV | {"KLARFLUX_ROLE_FIT_MAX_POSTINGS": "2"}
    step = run_step(store, TODAY, env, lambda _: document(), lambda: FakeModel(fail=True))
    assert step.errors["role-fit-model-error"] == 1
    assert NOTICE_CAP in step.notices


def test_failed_calls_record_the_http_status() -> None:
    store = InMemoryStorage(postings=postings(2))
    model = FakeModel(fail=True, fail_status=403)
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: model)
    assert step.errors == {"role-fit-model-error-403": 1}


SITEMAP_SOURCE = source(
    source_id="example-careers",
    type="career_sitemap",
    address="https://careers.example.com/sitemap.xml",
    name="Example Careers GmbH",
)


def test_step_reads_texts_only_for_career_sitemap_postings() -> None:
    from_sitemap = posting(
        posting_key="https://careers.example.com/jobs/1",
        url="https://careers.example.com/jobs/1",
        source_id="example-careers",
    )
    from_alert = posting()
    missing_text = posting(
        posting_key="https://careers.example.com/jobs/2",
        url="https://careers.example.com/jobs/2",
        source_id="example-careers",
    )
    store = InMemoryStorage(
        sources=[SITEMAP_SOURCE, source()], postings=[from_alert, from_sitemap, missing_text]
    )
    read: list[str] = []

    def reader(source: Source, url: str) -> str | None:
        if source.type is not SourceType.CAREER_SITEMAP:
            return None
        read.append(url)
        return "Own the product roadmap." if url.endswith("/1") else None

    model = FakeModel()
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: model, reader)
    assert step.classified == 3
    assert step.with_text == 1
    assert sorted(read) == [from_sitemap.url, missing_text.url]
    assert model.prompts[0].count("Text: Own the product roadmap.") == 1


def test_step_without_reader_classifies_from_titles() -> None:
    store = InMemoryStorage(sources=[SITEMAP_SOURCE], postings=postings(2))
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel())
    assert step.classified == 2
    assert step.with_text == 0


@pytest.mark.parametrize(
    ("priority", "stored"),
    [
        (85, 85),
        (1, 1),
        (100, 100),
        (0, None),
        (101, None),
        (True, None),
        ("80", None),
        (None, None),
    ],
)
def test_priority_is_kept_only_when_valid(priority: object, stored: int | None) -> None:
    outcome = classify(
        postings(1),
        PROFILE,
        "v1",
        FakeModel(reply=answer_all(priority=priority)),
        TODAY,
        PRICES,
        max_postings=10,
        max_cost_eur=Decimal(1),
    )
    assert outcome.results[0].fit is RoleFit.FITS
    assert outcome.results[0].priority == stored
    assert outcome.invalid == 0


def test_prompt_asks_for_a_priority_in_bands() -> None:
    assert '"priority"' in SYSTEM
    assert "80 to 100" in SYSTEM
    assert "work model" in SYSTEM


def earlier(number: int, fit: str = "fits", priority: int | None = None) -> RoleFitResult:
    return RoleFitResult(
        posting_key=f"https://jobs.example.com/{number}",
        classified_on=date(2026, 11, 26),
        fit=RoleFit(fit),
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v0",
        priority=priority,
    )


def test_open_postings_without_priority_are_ranked_once() -> None:
    items = postings(6)
    store = InMemoryStorage(
        postings=items,
        role_fits=[
            earlier(0),
            earlier(1, "unsure"),
            earlier(2, "does_not_fit"),
            earlier(3),
            earlier(4, priority=70),
        ],
        stored_verdicts=[
            PostingVerdict(
                posting_key="https://jobs.example.com/3",
                given_on=date(2026, 11, 26),
                verdict=Verdict.DISMISS,
                taken_over_on=date(2026, 11, 26),
            )
        ],
    )
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel())
    again = [r.posting_key for r in store.role_fits[5:]]
    assert again == [
        "https://jobs.example.com/5",
        "https://jobs.example.com/1",
        "https://jobs.example.com/0",
    ]
    assert step.classified == 3
    later = run_step(store, date(2026, 11, 28), ENV, lambda _: document(), lambda: FakeModel())
    assert later.classified == 0
