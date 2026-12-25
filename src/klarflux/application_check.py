"""Checklist and run record for drafted applications (ADR-0025, #135).

The application skill drafts a cover letter and a CV in a dialogue with the
candidate. Everything with logic runs here, as code: page counts, the letter's
structure, the date, claims traced to the experience inventory, numbers
without a claim and stock phrases. The result is a run record the skill stores
in the application folder, never in the repository (P8).

Usage::

    python -m klarflux.application_check --bundle draft.json \
        --letter-pdf letter.pdf --cv-pdf cv.pdf --record record.md

The bundle is written by the skill; see ``DraftBundle``.
"""

from __future__ import annotations

import argparse
import re
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader

from klarflux.logging import log_event

LETTER_PAGES = 1
CV_PAGES = 2
# Opening, bridges into the CV and closing: usually four to five paragraphs; six is fine.
BODY_PARAGRAPHS = range(4, 7)
# A full CV page carries far more words; fewer means the text cannot be read by machines.
MIN_CV_WORDS_PER_PAGE = 150
NAME_WITHIN_CHARS = 300

SALUTATIONS = re.compile(r"^(dear|hello|hi|liebe|lieber|hallo|sehr geehrte)\b", re.IGNORECASE)
SIGN_OFFS = (
    "kind regards",
    "best regards",
    "warm regards",
    "sincerely",
    "yours sincerely",
    "viele grüße",
    "beste grüße",
    "herzliche grüße",
    "mit freundlichen grüßen",
)

# Phrases that make a letter read as generated or generic. Extend as we learn.
STOCK_PHRASES = (
    "i am excited to apply",
    "i am thrilled",
    "i am writing to express my interest",
    "passionate about",
    "proven track record",
    "results-driven",
    "dynamic environment",
    "fast-paced environment",
    "in today's fast-paced",
    "leverage my",
    "synergy",
    "team player",
    "think outside the box",
    "hit the ground running",
    "i believe i would be a great fit",
    "perfect fit",
    "hiermit bewerbe ich mich",
    "mit großem interesse habe ich",
    "teamfähigkeit",
    "belastbarkeit",
    "über den tellerrand",
)
EM_DASH = "—"

MONTHS_EN = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
MONTHS_DE = [
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
]

# Standalone numbers only: digits inside words such as "n8n" or "B2B" are names, not figures.
NUMBER = re.compile(r"(?<!\w)\d(?:[\d.,]*\d)?(?!\w)")


class Config(BaseModel):
    """The candidate's local configuration (git-ignored, ``*.local.toml``)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate_name: str = Field(min_length=1)
    experience_inventory: str = Field(min_length=1, description="Inventory sheet (link or ID)")
    applications_folder: str = Field(min_length=1, description="Folder for new applications")
    sent_applications_folder: str = Field(
        min_length=1, description="Folder of applications that were actually sent"
    )
    standard_attachments_folder: str | None = Field(
        default=None,
        min_length=1,
        description="Reference letters and certificates, already normalised to A4",
    )


class Claim(BaseModel):
    """A statement in the letter or CV with the inventory entries it rests on."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str = Field(min_length=1)
    ids: tuple[str, ...] = ()


class Requirement(BaseModel):
    """A requirement of the posting with the terms that express it and its evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    kind: Literal["must", "nice"]
    terms: tuple[str, ...] = Field(min_length=1, description="Wording of the posting")
    ids: tuple[str, ...] = Field(default=(), description="Inventory IDs that back it")


class DraftBundle(BaseModel):
    """What the skill hands to the checklist for one draft."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    posting: str = Field(min_length=1, description="Title and employer, for the record")
    letter: str = Field(min_length=1, description="Cover letter as plain text")
    claims: tuple[Claim, ...]
    inventory_ids: tuple[str, ...] = Field(description="All IDs present in the inventory")
    requirements: tuple[Requirement, ...] = Field(
        default=(), description="Must-haves and nice-to-haves of the posting"
    )
    inputs: tuple[str, ...] = Field(default=(), description="Documents read, for the record")
    new_facts: tuple[str, ...] = Field(
        default=(), description="Facts proposed for the inventory, pending confirmation"
    )


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str = ""


def load_config(path: Path) -> Config:
    with path.open("rb") as handle:
        return Config.model_validate(tomllib.load(handle))


def count_pdf_pages(data: bytes) -> int:
    """Count pages of a PDF without extra dependencies.

    Counts page objects (``/Type /Page``, not ``/Pages``); sufficient for the
    simple documents exported from a document editor.
    """
    return len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", data))


def paragraphs(letter: str) -> list[str]:
    return [line.strip() for line in letter.splitlines() if line.strip()]


def body_paragraphs(letter: str) -> list[str] | None:
    """Paragraphs between salutation and sign-off; None if either is missing."""
    lines = paragraphs(letter)
    start = next((i for i, line in enumerate(lines) if SALUTATIONS.match(line)), None)
    end = next(
        (i for i, line in enumerate(lines) if line.lower().rstrip(",").strip() in SIGN_OFFS),
        None,
    )
    if start is None or end is None or end <= start:
        return None
    return lines[start + 1 : end]


def date_forms(day: date) -> tuple[str, ...]:
    en = MONTHS_EN[day.month - 1]
    de = MONTHS_DE[day.month - 1]
    return (
        f"{day.day} {en} {day.year}",
        f"{en} {day.day}, {day.year}",
        f"{day.day}. {de} {day.year}",
        f"{day.day:02d}.{day.month:02d}.{day.year}",
        f"{day.day}.{day.month}.{day.year}",
        day.isoformat(),
    )


def extract_pdf_text(path: Path) -> str:
    """Text of a PDF as a machine reads it, pages in order."""
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def normalised(text: str) -> str:
    """Lower case, hyphens between letters dropped, whitespace collapsed.

    PDF text extraction splits hyphenated words ("low- code", "dis-\\ncovery");
    dropping the hyphen on both sides of a comparison makes them match.
    """
    return re.sub(r"\s+", " ", re.sub(r"(?<=\w)-\s*(?=\w)", "", text)).lower()


def names_term(text: str, term: str) -> bool:
    """Whether a text names a term as whole words, also in the plural.

    "led" is not in "scheduled", and "C" is not in "C++". A hyphen counts as part of
    the word and as a gap, so "SAP" is in "SAP-Berater" and "low-code" in "low- code".
    """

    def forms(value: str) -> tuple[str, str]:
        return normalised(value), normalised(value.replace("-", " "))

    return any(
        re.search(rf"(?<!\w){re.escape(wanted.strip())}(?:s|es|e|n|en)?(?![\w+#])", there)
        for there in forms(text)
        for wanted in forms(term)
        if wanted.strip()
    )


def check_cv(bundle: DraftBundle, *, cv_text: str, cv_pages: int, sender: str) -> list[Check]:
    """Machine readability and evidence for the posting's requirements (#139)."""
    words = len(cv_text.split())
    readable = (
        words >= MIN_CV_WORDS_PER_PAGE * max(cv_pages, 1)
        and sender.lower() in (normalised(cv_text)[:NAME_WITHIN_CHARS])
    )
    checks = [Check("cv-readable", readable, f"{words} words extracted")]

    known = set(bundle.inventory_ids)
    musts = [r for r in bundle.requirements if r.kind == "must"]
    gaps = [
        r.name
        for r in musts
        if not any(names_term(cv_text, t) for t in r.terms) or not (set(r.ids) & known)
    ]
    nice_gaps = [
        r.name
        for r in bundle.requirements
        if r.kind == "nice" and not any(names_term(cv_text, t) for t in r.terms)
    ]
    if not musts:
        checks.append(Check("must-haves-covered", False, "no must-haves in the bundle"))
    else:
        checks.append(
            Check(
                "must-haves-covered",
                not gaps,
                f"not covered: {', '.join(gaps)}" if gaps else f"{len(musts)} covered",
            )
        )
    checks.append(
        Check(
            "nice-to-haves",
            True,
            f"not mentioned: {', '.join(nice_gaps)}" if nice_gaps else "all mentioned",
        )
    )
    return checks


def check_draft(
    bundle: DraftBundle, *, letter_pages: int, cv_pages: int, sender: str, today: date
) -> list[Check]:
    checks: list[Check] = [
        Check("letter-pages", letter_pages == LETTER_PAGES, f"{letter_pages} page(s)"),
        Check("cv-pages", cv_pages == CV_PAGES, f"{cv_pages} page(s)"),
    ]

    body = body_paragraphs(bundle.letter)
    if body is None:
        checks.append(Check("structure", False, "salutation or sign-off not found"))
    else:
        checks.append(
            Check(
                "structure",
                len(body) in BODY_PARAGRAPHS,
                f"{len(body)} body paragraph(s), expected 4 to 6",
            )
        )

    dates = date_forms(today)
    checks.append(Check("date", any(form in bundle.letter for form in dates), today.isoformat()))

    lines = paragraphs(bundle.letter)
    sign_off = next(
        (i for i, line in enumerate(lines) if line.lower().rstrip(",").strip() in SIGN_OFFS),
        None,
    )
    has_sender = any(sender in line for line in lines[:4])
    has_signature = sign_off is not None and any(sender in line for line in lines[sign_off:])
    checks.append(
        Check(
            "sender-and-signature",
            has_sender and has_signature,
            "sender in letterhead" if has_sender else "sender missing in letterhead",
        )
    )

    known = set(bundle.inventory_ids)
    unsupported = [c.text for c in bundle.claims if not c.ids]
    unknown = sorted({i for c in bundle.claims for i in c.ids if i not in known})
    checks.append(
        Check(
            "claims-traced",
            not unsupported and not unknown,
            "; ".join(
                part
                for part in (
                    f"{len(unsupported)} claim(s) without inventory ID" if unsupported else "",
                    f"unknown IDs: {', '.join(unknown)}" if unknown else "",
                )
                if part
            ),
        )
    )

    claimed = {n for c in bundle.claims for n in NUMBER.findall(c.text)}
    body_text = " ".join(body or [])
    for form in dates:
        body_text = body_text.replace(form, "")
    loose = sorted({n for n in NUMBER.findall(body_text) if n not in claimed})
    checks.append(
        Check(
            "numbers-traced",
            not loose,
            f"numbers without a claim: {', '.join(loose)}" if loose else "",
        )
    )

    lowered = bundle.letter.lower()
    found = [phrase for phrase in STOCK_PHRASES if phrase in lowered]
    if EM_DASH in bundle.letter:
        found.append("em dash")
    checks.append(Check("no-stock-phrases", not found, ", ".join(found)))
    return checks


def run_record(bundle: DraftBundle, checks: list[Check], today: date) -> str:
    """The run record the skill stores in the application folder (P5)."""
    ids = sorted({i for c in bundle.claims for i in c.ids})
    lines = [
        f"# Run record: {bundle.posting}",
        "",
        f"- Date: {today.isoformat()}",
        f"- Checklist: {sum(c.passed for c in checks)} of {len(checks)} passed",
        "",
        "## Checklist",
        "",
    ]
    lines += [
        f"- [{'x' if c.passed else ' '}] {c.name}" + (f": {c.detail}" if c.detail else "")
        for c in checks
    ]
    lines += ["", "## Inputs", ""] + [f"- {i}" for i in bundle.inputs or ("(none recorded)",)]
    lines += ["", "## Inventory IDs used", "", ", ".join(ids) or "(none)"]
    lines += ["", "## New facts proposed (pending confirmation)", ""]
    lines += [f"- {fact}" for fact in bundle.new_facts] or ["(none)"]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--letter-pdf", type=Path, required=True)
    parser.add_argument("--cv-pdf", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=Path("application.local.toml"))
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args(argv)

    config = load_config(args.config)
    bundle = DraftBundle.model_validate_json(args.bundle.read_text(encoding="utf-8"))
    today = date.today()
    cv_pages = count_pdf_pages(args.cv_pdf.read_bytes())
    checks = check_draft(
        bundle,
        letter_pages=count_pdf_pages(args.letter_pdf.read_bytes()),
        cv_pages=cv_pages,
        sender=config.candidate_name,
        today=today,
    ) + check_cv(
        bundle,
        cv_text=extract_pdf_text(args.cv_pdf),
        cv_pages=cv_pages,
        sender=config.candidate_name,
    )
    args.record.write_text(run_record(bundle, checks, today), encoding="utf-8")
    failed = [c for c in checks if not c.passed]
    log_event("application.checklist", checks=len(checks), failed=len(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
