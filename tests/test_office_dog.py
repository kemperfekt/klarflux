"""Office dog signal in posting texts (#206). Synthetic texts only (ADR-0011)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from klarflux.ai import Prices
from klarflux.models import Posting, RoleFit, RoleFitResult
from klarflux.office_dog import mentions_office_dog
from klarflux.role_fit import classify
from klarflux.sheets import from_row, to_row
from klarflux.shortlist import build
from klarflux.work_model import OFFICE_DOG_NOTE, SYSTEM, assess
from tests.factories import posting
from tests.fake_model import FakeModel

TODAY = date(2026, 12, 4)
PRICES = Prices(input_eur=Decimal("1.0"), output_eur=Decimal("5.0"))
DOG_TEXT = "We offer flexible hours and a dog-friendly office in Musterstadt."


@pytest.mark.parametrize(
    "text",
    [
        "Benefits: Bürohund erlaubt, Obstkorb, Sportangebot.",
        "Dein Hund darf mit: Bürohunde sind bei uns Teil des Teams.",
        "Du darfst deinen Hund mit ins Büro bringen.",
        "Hunde im Büro sind bei uns willkommen.",
        "Hunde sind herzlich willkommen!",
        "Wir sind ein hundefreundliches Unternehmen.",
        "Our office dogs look forward to meeting you.",
        DOG_TEXT,
        "Dogs are welcome in our Berlin office.",
        "Feel free to bring your dog.",
        "BUEROHUND inklusive",
    ],
)
def test_mentions_are_found(text: str) -> None:
    assert mentions_office_dog(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "Hybrid work, two office days a week in Musterstadt.",
        "Wir entwickeln Software für Tierarztpraxen und Hundeschulen.",
        "Keine Hunde im Büro wegen Allergien im Team.",
        "No dogs in the office, sorry.",
        "Hot dog Fridays in the canteen.",
    ],
)
def test_other_texts_are_not_mentions(text: str) -> None:
    assert mentions_office_dog(text) is False


@pytest.mark.parametrize("text", [None, "", "   "])
def test_without_text_nothing_can_be_said(text: str | None) -> None:
    assert mentions_office_dog(text) is None


def key(number: int) -> str:
    return f"https://jobs.example.com/{number}"


def item(number: int) -> Posting:
    return posting(posting_key=key(number), url=key(number), found_on=TODAY)


def test_role_fit_records_the_signal_per_posting() -> None:
    texts = {key(1): DOG_TEXT, key(2): "Remote from Germany.", key(3): None}
    outcome = classify(
        [item(1), item(2), item(3)],
        "Synthetic role profile.",
        "v1",
        FakeModel(),
        TODAY,
        PRICES,
        max_postings=10,
        max_cost_eur=Decimal("1.0"),
        text_for=lambda p: texts[p.posting_key],
    )
    assert [r.office_dog for r in outcome.results] == [True, False, None]


def test_signal_survives_the_sheet_and_reaches_the_shortlist() -> None:
    result = RoleFitResult(
        posting_key=key(1),
        classified_on=TODAY,
        fit=RoleFit.FITS,
        reason="Synthetic reason.",
        model="fake-model",
        profile_version="v1",
        office_dog=True,
    )
    header = list(RoleFitResult.model_fields)
    assert header[-1] == "office_dog"
    stored = from_row(RoleFitResult, header, to_row(result))
    assert stored.office_dog is True
    old_row = from_row(RoleFitResult, header[:-1], to_row(result)[:-1])
    assert old_row.office_dog is None
    [entry] = build([item(1)], [stored], [])
    assert entry.office_dog is True


def test_work_model_prompt_carries_the_note_only_for_mentions() -> None:
    model = FakeModel(reply=lambda _: '[{"id": 1, "level": "good", "reason": "Hybrid."}]')
    texts = {key(1): DOG_TEXT, key(2): "Hybrid, two days a week."}
    assess(
        [item(1), item(2)],
        "Synthetic role profile.",
        "v1",
        model,
        TODAY,
        PRICES,
        max_cost_eur=Decimal("1.0"),
        text_for=lambda p: texts[p.posting_key],
    )
    prompt = model.prompts[0]
    assert prompt.count(OFFICE_DOG_NOTE) == 1
    assert f"1. Product Manager | Example Analytics GmbH | unknown\n   {OFFICE_DOG_NOTE}" in prompt
    assert '"Office dog: allowed"' in SYSTEM
