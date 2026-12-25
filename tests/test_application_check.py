"""Tests for the application checklist (#135, ADR-0025) with the synthetic candidate."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from klarflux.application_check import (
    Claim,
    DraftBundle,
    Requirement,
    body_paragraphs,
    check_cv,
    check_draft,
    count_pdf_pages,
    load_config,
    main,
    names_term,
    run_record,
)
from tests.pdf_factory import text_pdf

FIXTURES = Path(__file__).parent / "fixtures/synthetic/application"
TODAY = date(2026, 11, 29)
SENDER = "Mara Beispiel"
INVENTORY = ("MU-01", "MU-02", "FI-01")
REQUIREMENTS = (
    Requirement(
        name="Product discovery", kind="must", terms=("product discovery",), ids=("MU-02",)
    ),
    Requirement(name="People leadership", kind="must", terms=("led", "leadership"), ids=("FI-01",)),
    Requirement(name="Pricing", kind="nice", terms=("pricing",)),
)
CV_LINES = [
    "Mara Beispiel",
    "Hauptstraße 1, 12345 Musterstadt",
    "Professional Experience",
    *(
        "Muster AG: built product discovery into quarterly planning with customers and "
        "engineering, so that rework fell and teams shipped what customers used every week."
        for _ in range(4)
    ),
    *(
        "Fiktiv GmbH: led four product teams through a platform change without losing a "
        "single customer, with weekly reviews and a shared roadmap across all teams."
        for _ in range(4)
    ),
]


def bundle(letter: str, claims: tuple[Claim, ...] | None = None) -> DraftBundle:
    return DraftBundle(
        posting="Head of Product, Beispiel Software GmbH",
        letter=letter,
        claims=claims
        if claims is not None
        else (
            Claim(text="Pilot customer renewed after a missing export was shipped", ids=("MU-01",)),
            Claim(text="Built discovery into planning at Muster AG", ids=("MU-02",)),
            Claim(text="Led four product teams through a platform change", ids=("FI-01",)),
        ),
        inventory_ids=INVENTORY,
        requirements=REQUIREMENTS,
        inputs=("posting", "experience inventory", "core scene from the candidate"),
        new_facts=("Pilot customer renewed for three years",),
    )


def results(letter: str, **kwargs: object) -> dict[str, bool]:
    checks = check_draft(
        bundle(letter, **kwargs),  # type: ignore[arg-type]
        letter_pages=1,
        cv_pages=2,
        sender=SENDER,
        today=TODAY,
    )
    return {c.name: c.passed for c in checks}


def good() -> str:
    return (FIXTURES / "good_letter.txt").read_text(encoding="utf-8")


def test_good_letter_passes_every_check() -> None:
    assert all(results(good()).values())


def test_bad_letter_is_flagged_for_each_rule_it_breaks() -> None:
    outcome = results((FIXTURES / "bad_letter.txt").read_text(encoding="utf-8"))
    assert outcome["structure"] is True  # four body paragraphs are fine
    assert outcome["date"] is False  # not today's date
    assert outcome["numbers-traced"] is False  # "40" has no claim
    assert outcome["no-stock-phrases"] is False  # stock phrases and an em dash
    assert outcome["sender-and-signature"] is True


def test_page_counts_are_checked() -> None:
    checks = check_draft(bundle(good()), letter_pages=2, cv_pages=3, sender=SENDER, today=TODAY)
    failed = {c.name for c in checks if not c.passed}
    assert failed == {"letter-pages", "cv-pages"}


def test_claim_without_id_or_with_unknown_id_is_flagged() -> None:
    claims = (Claim(text="Unsupported claim"), Claim(text="Unknown", ids=("XX-99",)))
    assert results(good(), claims=claims)["claims-traced"] is False


def test_missing_sender_is_flagged() -> None:
    letter = good().replace("Mara Beispiel", "Someone Else")
    assert results(letter)["sender-and-signature"] is False


def test_missing_salutation_breaks_structure() -> None:
    assert body_paragraphs("Text without salutation\nKind regards\nMara") is None
    assert results(good().replace("Dear Beispiel team,", "Hi there"))["structure"] is True
    assert results(good().replace("Dear Beispiel team,", "Greetings"))["structure"] is False


@pytest.mark.parametrize(
    "form", ["29 November 2026", "November 29, 2026", "29. November 2026", "29.11.2026"]
)
def test_date_is_accepted_in_common_forms(form: str) -> None:
    assert results(good().replace("29 November 2026", form))["date"] is True


def test_count_pdf_pages_ignores_the_pages_tree() -> None:
    pdf = b"<< /Type /Pages /Count 2 >> << /Type /Page >> << /Type/Page /Parent 1 0 R >>"
    assert count_pdf_pages(pdf) == 2


def test_run_record_lists_checklist_ids_and_new_facts() -> None:
    draft = bundle(good())
    checks = check_draft(draft, letter_pages=1, cv_pages=2, sender=SENDER, today=TODAY)
    record = run_record(draft, checks, TODAY)
    assert "8 of 8 passed" in record
    assert "FI-01, MU-01, MU-02" in record
    assert "Pilot customer renewed for three years" in record


def test_config_accepts_optional_standard_attachments_folder(tmp_path: Path) -> None:
    config = tmp_path / "application.local.toml"
    base = (
        'candidate_name = "Mara Beispiel"\n'
        'experience_inventory = "inventory"\n'
        'applications_folder = "applications"\n'
        'sent_applications_folder = "sent"\n'
    )
    config.write_text(base, encoding="utf-8")
    assert load_config(config).standard_attachments_folder is None
    config.write_text(base + 'standard_attachments_folder = "attachments"\n', encoding="utf-8")
    assert load_config(config).standard_attachments_folder == "attachments"


def test_main_writes_record_and_fails_on_findings(tmp_path: Path) -> None:
    config = tmp_path / "application.local.toml"
    config.write_text(
        'candidate_name = "Mara Beispiel"\n'
        'experience_inventory = "inventory"\n'
        'applications_folder = "applications"\n'
        'sent_applications_folder = "sent"\n',
        encoding="utf-8",
    )
    assert load_config(config).candidate_name == SENDER
    draft = tmp_path / "draft.json"
    draft.write_text(bundle(good()).model_dump_json(), encoding="utf-8")
    one_page = tmp_path / "letter.pdf"
    one_page.write_bytes(text_pdf([["Mara Beispiel"]]))
    cv = tmp_path / "cv.pdf"
    cv.write_bytes(text_pdf([CV_LINES]))
    record = tmp_path / "record.md"
    code = main(
        [
            "--bundle",
            str(draft),
            "--letter-pdf",
            str(one_page),
            "--cv-pdf",
            str(cv),
            "--config",
            str(config),
            "--record",
            str(record),
        ]
    )
    assert code == 1  # the CV has one page instead of two
    assert "cv-pages: 1 page(s)" in record.read_text(encoding="utf-8")


@pytest.mark.parametrize(("extra", "passed"), [(1, True), (2, False)])
def test_structure_allows_up_to_six_body_paragraphs(extra: int, passed: bool) -> None:
    more = "\n\nAnother paragraph." * extra
    letter = good().replace(
        "I would like to help you", more.strip() + "\n\nI would like to help you"
    )
    assert results(letter)["structure"] is passed


def test_structure_flags_fewer_than_four_body_paragraphs() -> None:
    letter = (
        good()
        .replace(
            "At Fiktiv GmbH I led four product teams through a platform change without losing a "
            "single customer.\n",
            "",
        )
        .replace("From then on, I asked for the problem behind every request.", "")
    )
    letter = "\n".join(line for line in letter.splitlines() if "Muster AG" not in line)
    assert results(letter)["structure"] is False


def test_digits_inside_words_are_not_figures() -> None:
    letter = good().replace(
        "Your role brings both together",
        "At n8n and in B2B2C markets, your role brings both together",
    )
    assert results(letter)["numbers-traced"] is True
    assert results(good().replace("two days", "2 days"))["numbers-traced"] is False


def cv_checks(lines: list[str], pages: int = 1, **kwargs: object) -> dict[str, bool]:
    draft = (
        bundle(good()) if not kwargs else DraftBundle(**{**bundle(good()).model_dump(), **kwargs})
    )
    return {
        c.name: c.passed
        for c in check_cv(draft, cv_text="\n".join(lines), cv_pages=pages, sender=SENDER)
    }


def test_covered_and_readable_cv_passes() -> None:
    outcome = cv_checks(CV_LINES)
    assert outcome == {"cv-readable": True, "must-haves-covered": True, "nice-to-haves": True}


def test_cv_missing_a_must_have_fails() -> None:
    lines = [line.replace("product discovery", "planning") for line in CV_LINES]
    assert cv_checks(lines)["must-haves-covered"] is False


def test_must_have_without_known_inventory_id_fails() -> None:
    requirements = (Requirement(name="X", kind="must", terms=("led",), ids=("XX-99",)),)
    assert cv_checks(CV_LINES, requirements=requirements)["must-haves-covered"] is False


def test_bundle_without_must_haves_fails() -> None:
    assert cv_checks(CV_LINES, requirements=())["must-haves-covered"] is False


def test_unreadable_or_displaced_cv_text_fails() -> None:
    assert cv_checks(CV_LINES[:3])["cv-readable"] is False  # too little text
    assert cv_checks(CV_LINES, pages=2)["cv-readable"] is False  # too little for two pages
    displaced = CV_LINES[3:] + CV_LINES[:3]  # name pushed to the end
    assert cv_checks(displaced)["cv-readable"] is False


def test_terms_match_across_line_breaks_and_hyphenation() -> None:
    lines = [line.replace("product discovery", "product dis-\ncovery") for line in CV_LINES]
    assert cv_checks(lines)["must-haves-covered"] is True


def test_hyphenated_terms_match_when_extraction_splits_them() -> None:
    lines = [*CV_LINES, "Digitised processes with low- code platforms."]
    requirements = (
        *REQUIREMENTS,
        Requirement(name="Low code", kind="must", terms=("low-code",), ids=("MU-01",)),
    )
    assert cv_checks(lines, requirements=requirements)["must-haves-covered"] is True


@pytest.mark.parametrize(
    ("text", "term", "found"),
    [
        ("Scheduled the knowledge transfer", "led", False),
        ("Led four teams", "led", True),
        ("Ran workshops", "workshop", True),
        ("Programmed in C++", "C", False),
        ("Programmed in C++", "C++", True),
        ("Als SAP-Berater tätig", "SAP", True),
        ("Low- code platforms", "low-code", True),
        ("Low code platforms", "low-code", True),
        ("Any text", "-", False),
    ],
)
def test_a_term_is_found_as_whole_words(text: str, term: str, found: bool) -> None:
    assert names_term(text, term) is found


def test_a_number_is_not_traced_to_a_part_of_another_number() -> None:
    letter = good().replace("two days", "4 days")
    claims = (Claim(text="Cut the lead time by 40 percent", ids=("MU-01",)),)
    assert results(letter, claims=claims)["numbers-traced"] is False
    exact = (Claim(text="Cut the lead time to 4 days", ids=("MU-01",)),)
    assert results(letter, claims=exact)["numbers-traced"] is True
