from datetime import date
from decimal import Decimal

import pytest

from klarflux.ai import ModelError, Prices
from klarflux.google_drive import Document
from klarflux.models import (
    INVALID_REASON,
    CheckResult,
    CoarseOutcome,
    MustHaveCheck,
    Posting,
    PostingVerdict,
    RoleFit,
    Source,
    SourceType,
    Verdict,
)
from klarflux.role_fit import (
    BATCH_SIZE,
    MAX_TOKENS,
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
SITEMAP_SOURCE = source(
    source_id="example-careers",
    type="career_sitemap",
    address="https://careers.example.com/sitemap.xml",
    name="Example Careers GmbH",
)


def postings(count: int) -> list[Posting]:
    """Postings of a source with texts: the daily run judges no posting without text (#331)."""
    return [
        posting(
            posting_key=f"https://jobs.example.com/{i}",
            url=f"https://jobs.example.com/{i}",
            source_id="example-careers",
        )
        for i in range(count)
    ]


def text(_: Source, url: str) -> str:
    return "Synthetic posting text for " + url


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


def test_prompt_puts_each_posting_in_a_numbered_block_and_marks_unknown_location() -> None:
    prompt = build_prompt(PROFILE, [posting(location=None), posting(location="Musterstadt")])
    assert (
        '<posting id="1">\nProduct Manager | Example Analytics GmbH | unknown\n</posting>' in prompt
    )
    assert '<posting id="2">\nProduct Manager | Example Analytics GmbH | Musterstadt\n' in prompt
    assert prompt.startswith("Role profile:\n" + PROFILE)


def test_prompt_carries_posting_text_where_given() -> None:
    items = [posting(title="Consultant"), posting(title="Product Owner")]
    prompt = build_prompt(PROFILE, items, ["Own the product roadmap.", None])
    assert (
        '<posting id="1">\nConsultant | Example Analytics GmbH | unknown\n'
        "Text: Own the product roadmap.\n</posting>"
    ) in prompt
    assert '<posting id="2">\nProduct Owner | Example Analytics GmbH | unknown\n' in prompt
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
      {"id": 1, "fit": "does_not_fit", "reason": "Duplicate."},
      {"id": 4, "fit": "fits", "reason": "Good."}
    ]"""
    answers = parse_answers(text, 4)
    assert list(answers) == [4]
    assert answers[4].fit is RoleFit.FITS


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
    model = FakeModel(reply=lambda prompt: '[{"id": 1, "fit": "does_not_fit", "reason": "No."}]')
    outcome = run_classify(postings(3), model)
    fits = [r.fit for r in outcome.results]
    assert fits == [RoleFit.DOES_NOT_FIT, RoleFit.UNSURE, RoleFit.UNSURE]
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
    store = InMemoryStorage(sources=[SITEMAP_SOURCE], postings=postings(3))
    model = FakeModel()
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: model, text)
    assert step.classified == 3
    assert store.role_fits[0].posting_key == "https://jobs.example.com/2"
    again = run_step(store, TODAY, ENV, lambda _: document(), lambda: model, text)
    assert again.classified == 0


def test_step_never_classifies_postings_filtered_by_a_rule() -> None:
    kept, filtered = postings(2)
    filtered = filtered.model_copy(
        update={
            "outcome": CoarseOutcome.FILTERED,
            "rule_ids": ("no-entry-level",),
            "reason": "Synthetic rule statement.",
        }
    )
    store = InMemoryStorage(sources=[SITEMAP_SOURCE], postings=[kept, filtered])
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel(), text)
    assert step.classified == 1
    assert [r.posting_key for r in store.role_fits] == [kept.posting_key]


def test_step_reports_what_is_missing() -> None:
    store = InMemoryStorage(sources=[SITEMAP_SOURCE], postings=postings(1))
    model = FakeModel()

    def unreadable(_: str) -> Document:
        raise OSError("no access")

    def no_model() -> FakeModel:
        raise ModelError("no project")

    assert run_step(store, TODAY, {}, lambda _: document(), lambda: model, text).notices == [
        NOTICE_NO_PROFILE
    ]
    step = run_step(store, TODAY, ENV, unreadable, lambda: model, text)
    assert step.notices == [NOTICE_PROFILE_UNREADABLE]
    assert step.errors["role-profile-unreadable"] == 1
    assert run_step(store, TODAY, ENV, lambda _: document(" "), lambda: model, text).notices == [
        NOTICE_PROFILE_EMPTY
    ]
    assert run_step(store, TODAY, ENV, lambda _: document(), no_model, text).notices == [
        NOTICE_NO_MODEL
    ]
    assert store.role_fits == []


def test_step_counts_errors_and_cap() -> None:
    store = InMemoryStorage(sources=[SITEMAP_SOURCE], postings=postings(5))
    env = ENV | {"KLARFLUX_ROLE_FIT_MAX_POSTINGS": "2"}
    step = run_step(store, TODAY, env, lambda _: document(), lambda: FakeModel(fail=True), text)
    assert step.errors["role-fit-model-error"] == 1
    assert NOTICE_CAP in step.notices


def test_failed_calls_record_the_http_status() -> None:
    store = InMemoryStorage(sources=[SITEMAP_SOURCE], postings=postings(2))
    model = FakeModel(fail=True, fail_status=403)
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: model, text)
    assert step.errors == {"role-fit-model-error-403": 1}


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
    assert step.classified == 1  # a posting without text is never judged (#331)
    assert step.with_text == 1
    assert step.without_text == 2
    assert store.role_fit_keys() == {from_sitemap.posting_key}
    assert sorted(read) == [from_sitemap.url, missing_text.url]
    assert model.prompts[0].count("Text: Own the product roadmap.") == 1


def test_step_without_reader_judges_nothing_from_titles() -> None:
    store = InMemoryStorage(sources=[SITEMAP_SOURCE], postings=postings(2))
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel())
    assert step.classified == 0
    assert step.without_text == 2
    assert store.role_fits == []


def test_job_board_postings_outside_the_region_are_not_classified() -> None:
    board = source(source_id="example-board", type="ats_board", address="ashby:x", name="Example")
    abroad = posting(
        posting_key="https://jobs.example.com/abroad",
        source_id="example-board",
        location="Remote, United States",
    )
    at_home = posting(
        posting_key="https://jobs.example.com/home", source_id="example-board", location="Germany"
    )
    from_alert = posting(posting_key="https://jobs.example.com/alert", location="Example City")
    store = InMemoryStorage(sources=[board, source()], postings=[abroad, at_home, from_alert])
    step = run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel(), text)
    assert step.classified == 1  # the alert posting has no text and goes to the triage
    assert store.role_fit_keys() == {at_home.posting_key}


def test_unsure_remote_board_results_are_rechecked_once_before_the_date() -> None:
    from klarflux.models import RoleFitResult

    portal = source(source_id="himalayas-de", type="portal", address="himalayas:DE", name="H")

    def remote(n: int) -> Posting:
        key = f"https://himalayas.app/companies/example/jobs/role-{n}"
        return posting(posting_key=key, url=key, source_id="himalayas-de")

    def result(p: Posting, fit: RoleFit, day: date) -> RoleFitResult:
        return RoleFitResult(
            posting_key=p.posting_key,
            classified_on=day,
            fit=fit,
            reason="Synthetic reason.",
            model="example-model",
            profile_version=document().version,
        )

    early, late = date(2026, 11, 20), TODAY
    unsure, fitting, recent, alert, new = (
        remote(1),
        remote(2),
        remote(3),
        posting(posting_key="https://jobs.example.com/alert"),
        remote(4),
    )
    store = InMemoryStorage(
        sources=[portal, source()],
        postings=[unsure, fitting, recent, alert, new],
        role_fits=[
            result(unsure, RoleFit.UNSURE, early),
            result(fitting, RoleFit.FITS, early),
            result(recent, RoleFit.UNSURE, late),
            result(alert, RoleFit.UNSURE, early),
        ],
    )
    future = ENV | {"KLARFLUX_ROLE_FIT_RECHECK_BEFORE": "2026-12-01"}
    first = run_step(store, TODAY, future, lambda _: document(), lambda: FakeModel(), text)
    assert first.rechecked == 0
    store.role_fits = store.role_fits[:4]
    env = ENV | {"KLARFLUX_ROLE_FIT_RECHECK_BEFORE": TODAY.isoformat()}
    step = run_step(store, TODAY, env, lambda _: document(), lambda: FakeModel(), text)
    assert step.classified == 2
    assert step.rechecked == 1
    assert [r.posting_key for r in store.role_fits[4:]] == [unsure.posting_key, new.posting_key]
    again = run_step(store, TODAY, env, lambda _: document(), lambda: FakeModel(), text)
    assert again.classified == 0
    assert (
        run_step(
            store,
            TODAY,
            ENV | {"KLARFLUX_ROLE_FIT_RECHECK_BEFORE": "soon"},
            lambda _: document(),
            lambda: FakeModel(),
            text,
        ).classified
        == 0
    )


def test_long_texts_make_batches_smaller() -> None:
    from klarflux.batching import MAX_BATCH_TEXT
    from klarflux.role_fit import batches

    items = postings(7)
    long_text = "x" * (MAX_BATCH_TEXT // 3)
    sizes = [len(b) for b, _ in batches(items, lambda p: long_text)]
    assert sizes == [3, 3, 1]
    assert [len(b) for b, _ in batches(postings(45), None)] == [20, 20, 5]


@pytest.mark.parametrize(
    ("reply", "stop_reason", "kind"),
    [
        (
            '[{"id": 1, "fit": "fits", "new_for_you": false, "reason": "Synthetic',
            "max_tokens",
            "truncated",
        ),
        ("I cannot judge these postings.", "end_turn", "no-list"),
        ('[{"id": 1, "fit": "fits",]', "end_turn", "json"),
        (
            '[{"id": 1, "fit": "fits", "new_for_you": false, "reason": "Synthetic."}]',
            "end_turn",
            "partial",
        ),
    ],
)
def test_invalid_batches_are_counted_by_kind(reply: str, stop_reason: str, kind: str) -> None:
    from klarflux.ai import Completion

    class Scripted(FakeModel):
        def complete(self, system: str, prompt: str, max_tokens: int) -> Completion:
            return Completion(reply, 1000, 200, stop_reason)

    outcome = run_classify(postings(2), Scripted())
    assert outcome.failures == {f"role-fit-invalid-{kind}": 1}
    assert outcome.invalid >= 1


def test_a_title_alone_is_never_fits() -> None:
    reply = '[{"id": 1, "fit": "fits", "reason": "Ok."}, {"id": 2, "fit": "fits", "reason": "Ok."}]'
    items = postings(2)
    texts = {items[1].posting_key: "Synthetic posting text."}
    outcome = classify(
        items,
        PROFILE,
        "v1",
        FakeModel(reply=lambda prompt: reply),
        TODAY,
        PRICES,
        max_postings=100,
        max_cost_eur=Decimal("1.0"),
        text_for=lambda p: texts.get(p.posting_key),
    )
    assert [r.fit for r in outcome.results] == [RoleFit.UNSURE, RoleFit.FITS]


def test_prompt_judges_ability_and_never_fits_from_a_title() -> None:
    assert "abilities section" in SYSTEM
    assert 'A posting without text is never "fits"' in SYSTEM


def test_a_changed_profile_judges_open_postings_once_more() -> None:
    from klarflux.models import RoleFitResult

    def result(p: Posting, fit: RoleFit, version: str) -> RoleFitResult:
        return RoleFitResult(
            posting_key=p.posting_key,
            classified_on=date(2026, 11, 20),
            fit=fit,
            reason="Synthetic reason.",
            model="example-model",
            profile_version=version,
        )

    current = document().version
    old_open, old_unfit, old_dismissed, current_open = postings(4)
    store = InMemoryStorage(
        sources=[SITEMAP_SOURCE],
        postings=[old_open, old_unfit, old_dismissed, current_open],
        role_fits=[
            result(old_open, RoleFit.FITS, "earlier"),
            result(old_unfit, RoleFit.DOES_NOT_FIT, "earlier"),
            result(old_dismissed, RoleFit.UNSURE, "earlier"),
            result(current_open, RoleFit.UNSURE, current),
        ],
        stored_verdicts=[
            PostingVerdict(
                posting_key=old_dismissed.posting_key,
                given_on=TODAY,
                verdict=Verdict.DISMISS,
                taken_over_on=TODAY,
            )
        ],
    )
    first = run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel(), text)
    assert first.rechecked == 1
    assert store.role_fits[-1].posting_key == old_open.posting_key
    again = run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel(), text)
    assert again.rechecked == 0
    newer = Document(text=PROFILE, version="2026-12-10T08:00:00Z")
    changed = run_step(store, TODAY, ENV, lambda _: newer, lambda: FakeModel(), text)
    assert changed.rechecked == 1  # current_open; old_open was classified today


def test_open_postings_are_judged_once_more_before_new_ones_within_the_cap() -> None:
    from klarflux.models import RoleFitResult

    old_open, *new = postings(3)
    store = InMemoryStorage(
        sources=[SITEMAP_SOURCE],
        postings=[old_open, *new],
        role_fits=[
            RoleFitResult(
                posting_key=old_open.posting_key,
                classified_on=date(2026, 11, 20),
                fit=RoleFit.FITS,
                reason="Synthetic reason.",
                model="example-model",
                profile_version="earlier",
            )
        ],
    )
    capped = ENV | {"KLARFLUX_ROLE_FIT_MAX_POSTINGS": "1"}
    step = run_step(store, TODAY, capped, lambda _: document(), lambda: FakeModel(), text)
    assert step.rechecked == 1
    assert [r.posting_key for r in store.role_fits[1:]] == [old_open.posting_key]


def test_a_cut_off_batch_keeps_the_answers_before_the_cut() -> None:
    from klarflux.ai import Completion

    class CutOff(FakeModel):
        def complete(self, system: str, prompt: str, max_tokens: int) -> Completion:
            whole = answer_all("does_not_fit")(prompt)
            return Completion(whole[: whole.rindex("{") + 12], 1000, max_tokens, "max_tokens")

    outcome = run_classify(postings(3), CutOff())
    fits = [r.fit for r in outcome.results]
    assert fits == [RoleFit.DOES_NOT_FIT, RoleFit.DOES_NOT_FIT, RoleFit.UNSURE]
    assert outcome.invalid == 1
    assert outcome.failures == {"role-fit-invalid-truncated": 1}
    assert outcome.max_output_tokens == MAX_TOKENS


def test_every_answer_of_a_full_batch_has_room() -> None:
    assert MAX_TOKENS >= BATCH_SIZE * 1000  # thinking counts against the limit


def test_postings_without_a_valid_answer_are_judged_again_the_same_day() -> None:
    from klarflux.models import RoleFitResult

    failed, judged = postings(2)
    store = InMemoryStorage(
        sources=[SITEMAP_SOURCE],
        postings=[failed, judged],
        role_fits=[
            RoleFitResult(
                posting_key=p.posting_key,
                classified_on=TODAY,
                fit=RoleFit.UNSURE,
                reason=reason,
                model="example-model",
                profile_version=document().version,
            )
            for p, reason in ((failed, INVALID_REASON), (judged, "Synthetic reason."))
        ],
    )
    same_day = run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel(), text)
    assert same_day.rechecked == 1
    assert store.role_fits[-1].posting_key == failed.posting_key
    assert store.role_fits[-1].valid
    again = run_step(store, TODAY, ENV, lambda _: document(), lambda: FakeModel(), text)
    assert again.classified == 0


def test_a_failed_recheck_is_rechecked_again_the_same_day() -> None:
    from klarflux.models import RoleFitResult

    board = source(source_id="board", type=SourceType.PORTAL)
    item = posting(posting_key="https://board.example.com/1", source_id="board")

    def result(day: date, reason: str) -> RoleFitResult:
        return RoleFitResult(
            posting_key=item.posting_key,
            classified_on=day,
            fit=RoleFit.UNSURE,
            reason=reason,
            model="example-model",
            profile_version=document().version,
        )

    store = InMemoryStorage(
        sources=[board],
        postings=[item],
        role_fits=[result(date(2026, 11, 20), "Synthetic reason."), result(TODAY, INVALID_REASON)],
    )
    env = ENV | {"KLARFLUX_ROLE_FIT_RECHECK_BEFORE": "2026-11-25"}
    step = run_step(store, TODAY, env, lambda _: document(), lambda: FakeModel(), text)
    assert step.rechecked == 1
    assert store.role_fits[-1].valid
    assert (
        run_step(store, TODAY, env, lambda _: document(), lambda: FakeModel(), text).classified == 0
    )


# Wildcard (spec Finding postings, behaviour 6; #308)


def test_prompt_takes_the_wildcard_from_the_role_profile() -> None:
    assert "The role profile may define a wildcard" in SYSTEM
    assert '"wildcard": false' in SYSTEM


def test_a_wildcard_answer_is_stored_and_a_missing_one_is_false() -> None:
    def reply(prompt: str) -> str:
        return (
            '[{"id": 1, "fit": "unsure", "wildcard": true, "reason": "Synthetic."},'
            ' {"id": 2, "fit": "unsure", "reason": "Synthetic."}]'
        )

    outcome = run_classify(postings(2), FakeModel(reply=reply))
    assert [r.wildcard for r in outcome.results] == [True, False]


def test_the_shortlist_labels_a_wildcard() -> None:
    from klarflux.models import RoleFitResult
    from klarflux.shortlist import build

    items = [p.model_copy(update={"title": f"Role {n}"}) for n, p in enumerate(postings(2))]
    fits = [
        RoleFitResult(
            posting_key=p.posting_key,
            classified_on=TODAY,
            fit=RoleFit.UNSURE,
            reason="Synthetic.",
            model="fake-model",
            profile_version="v1",
            wildcard=number == 0,
        )
        for number, p in enumerate(items)
    ]
    shown = {i.posting_key: i.wildcard for i in build(items, fits, [])}
    assert shown == {items[0].posting_key: True, items[1].posting_key: False}


def test_unreadable_texts_do_not_use_up_the_cap() -> None:
    items = postings(2)
    newest = items[-1].posting_key
    tried = MustHaveCheck(
        posting_key=newest,
        checked_on=TODAY,
        result=CheckResult.UNCLEAR,
        prompt_version=1,
    )
    store = InMemoryStorage(sources=[SITEMAP_SOURCE], postings=items, checks=[tried])

    def reader(source: Source, url: str) -> str | None:
        return None if url == items[-1].url else "Synthetic posting text."

    env = ENV | {"KLARFLUX_ROLE_FIT_MAX_POSTINGS": "1"}
    run_step(store, TODAY, env, lambda _: document(), lambda: FakeModel(), reader)
    assert store.role_fit_keys() == {items[0].posting_key}
