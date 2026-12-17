"""Job boards of applicant tracking systems as a source (#7). Synthetic boards only (ADR-0011)."""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import date
from pathlib import Path

import pytest

from klarflux.ats_board import (
    NOTICE_FAILED,
    NOTICE_UNSUPPORTED,
    BoardStep,
    BoardTexts,
    board_url,
    collect,
    parse_ashby,
    run_step,
)
from klarflux.fetching import FetchError
from klarflux.models import Source
from klarflux.posting_texts import text_reader
from klarflux.retrieve import main
from klarflux.storage import InMemoryStorage, Storage
from tests import synthetic
from tests.factories import rule, source

TODAY = date(2026, 11, 28)
API = "https://api.ashbyhq.com/posting-api/job-board/example-board"
BOARD = source(
    source_id="example-board",
    type="ats_board",
    address="ashby:example-board",
    name="Example Cloud GmbH",
)


class FakeFetcher:
    def __init__(self, responses: dict[str, bytes | FetchError]) -> None:
        self.responses = responses
        self.requested: list[str] = []

    def get(self, url: str) -> bytes:
        self.requested.append(url)
        response = self.responses.get(url, FetchError("not found", 404))
        if isinstance(response, FetchError):
            raise response
        return response


def job(number: int, title: str, **overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "title": title,
        "location": "Musterstadt, Germany",
        "workplaceType": "OnSite",
        "isRemote": False,
        "descriptionPlain": f"Synthetic posting text {number}.\nShape the product.",
        "publishedAt": "2026-11-20T09:15:00.000+00:00",
        "jobUrl": f"https://jobs.ashbyhq.com/example-board/{number}?utm_source=feed",
        "isListed": True,
    }
    return values | overrides


@pytest.fixture
def step_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(path))
    monkeypatch.setenv("KLARFLUX_BUFFER_FOLDER_ID", "folder")
    monkeypatch.setenv("KLARFLUX_SHEET_ID", "sheet")
    return path


def reply(*jobs: object) -> bytes:
    return json.dumps({"apiVersion": "1", "jobs": list(jobs)}).encode()


def test_board_url_names_provider_and_board() -> None:
    assert board_url("ashby:example-board") is not None
    url, _ = board_url(" ashby:example-board ") or ("", None)
    assert url == API
    assert board_url("workday:example") is None
    assert board_url("ashby:") is None
    assert board_url("https://jobs.ashbyhq.com/example-board") is None
    assert board_url("ashby:../other") is None


def test_ashby_reply_gives_listed_postings() -> None:
    postings = parse_ashby(
        reply(
            job(1, "Product Manager", workplaceType="Hybrid"),
            job(2, "Product Owner", location="", workplaceType="Remote"),
            job(3, "Hidden role", isListed=False),
            job(4, "  "),
            {"title": "No address"},
            "not a job",
        )
    )
    assert [p.title for p in postings] == ["Product Manager", "Product Owner"]
    first, second = postings
    assert first.url == "https://jobs.ashbyhq.com/example-board/1"
    assert first.location == "Musterstadt, Germany (Hybrid)"
    assert second.location == "Remote"
    assert first.published_on == date(2026, 11, 20)
    assert first.text == "Synthetic posting text 1. Shape the product."


@pytest.mark.parametrize("body", [b"{}", b"[]", b'{"jobs": "none"}'])
def test_unexpected_ashby_reply_is_an_error(body: bytes) -> None:
    with pytest.raises(ValueError):
        parse_ashby(body)


def test_collect_keeps_new_postings_and_skips_excluded_titles_early() -> None:
    fetcher = FakeFetcher(
        {API: reply(job(1, "Product Manager"), job(2, "Product Intern"), job(3, "Known"))}
    )
    known = {"https://jobs.ashbyhq.com/example-board/3"}
    step = collect([BOARD], known, fetcher, TODAY, rules=[rule(keywords=("Intern",))])
    assert [p.title for p in step.postings] == ["Product Manager"]
    posting = step.postings[0]
    assert posting.employer == "Example Cloud GmbH"
    assert posting.source_id == "example-board"
    assert posting.found_on == TODAY
    assert step.sources == 1
    assert step.skipped == 1
    assert fetcher.requested == [API]
    assert "https://jobs.ashbyhq.com/example-board/1" in known


def test_collect_reports_failing_and_unknown_boards() -> None:
    unknown = source(
        source_id="other-board", type="ats_board", address="workday:x", name="Other GmbH"
    )
    step = collect(
        [BOARD, unknown, source()], set(), FakeFetcher({API: FetchError("down", 503)}), TODAY
    )
    assert step.postings == []
    assert step.sources == 2
    assert step.errors == {"ats-board-unreadable": 1, "ats-board-unsupported": 1}
    assert step.failed == {
        BOARD.source_id: "ats-board-unreadable",
        "other-board": "ats-board-unsupported",
    }
    assert step.attempted == {BOARD.source_id, "other-board"}
    assert step.notices == [NOTICE_FAILED, NOTICE_UNSUPPORTED]


def test_board_texts_read_each_board_once() -> None:
    fetcher = FakeFetcher({API: reply(job(1, "Product Manager"), job(2, "Owner"))})
    texts = BoardTexts(fetcher)
    assert texts(BOARD, "https://jobs.ashbyhq.com/example-board/1") == (
        "Synthetic posting text 1. Shape the product."
    )
    assert texts(BOARD, "https://jobs.ashbyhq.com/example-board/2?utm_source=x") is not None
    assert texts(BOARD, "https://jobs.ashbyhq.com/example-board/9") is None
    assert fetcher.requested == [API]


def test_text_reader_dispatches_by_source_type() -> None:
    fetcher = FakeFetcher({API: reply(job(1, "Product Manager"))})
    read = text_reader(fetcher)
    assert read(BOARD, "https://jobs.ashbyhq.com/example-board/1") is not None
    assert read(source(), "https://jobs.example.com/1") is None
    assert fetcher.requested == [API]


def test_step_reads_active_boards_with_rules() -> None:
    store = InMemoryStorage(sources=[BOARD], rules=[rule(keywords=("Intern",))])
    fetcher = FakeFetcher({API: reply(job(1, "Product Manager"), job(2, "Intern"))})
    step = run_step(store, TODAY, {}, fetcher)
    assert len(step.postings) == 1
    assert step.skipped == 1


def test_board_postings_join_the_run(step_summary: Path) -> None:
    store = InMemoryStorage()

    def connector(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
        return synthetic.alert_files(), store

    def boards(storage: Storage, today: date) -> BoardStep:
        listed = collect([BOARD], set(), FakeFetcher({API: reply(job(1, "Product Owner"))}), today)
        listed.skipped = 2
        return listed

    assert main(connector, None, None, None, None, boards) == 0
    key = "https://jobs.ashbyhq.com/example-board/1"
    assert key in {p.posting_key for p in store.postings}
    assert any(item.posting_key == key for item in store.review_queue)
    logged = store.runs[-1]
    assert logged.board_postings == 1
    assert logged.board_postings_skipped == 2
    assert logged.sources_queried == 2
    text = step_summary.read_text(encoding="utf-8")
    assert "| Job board postings | 1 |" in text
    assert "| Job board postings skipped early | 2 |" in text
    assert "Example Cloud" not in text


def test_board_sources_need_a_name() -> None:
    with pytest.raises(ValueError):
        Source.model_validate(BOARD.model_dump() | {"name": None})


# Greenhouse and Lever (#120)


def greenhouse_reply(*jobs: dict[str, object]) -> bytes:
    return json.dumps({"jobs": list(jobs), "meta": {"total": len(jobs)}}).encode()


def greenhouse_job(number: int, **overrides: object) -> dict[str, object]:
    return {
        "id": number,
        "title": f"Implementation Manager {number}",
        "absolute_url": f"https://boards.greenhouse.io/example-vendor/jobs/{number}?gh_src=feed",
        "location": {"name": "Remote, Germany"},
        "first_published": "2026-11-27T10:00:00-05:00",
        "updated_at": "2026-11-28T10:00:00-05:00",
        "content": "&lt;p&gt;Lead customer rollouts &amp;amp; onboarding.&lt;/p&gt;",
    } | overrides


def lever_job(number: int, **overrides: object) -> dict[str, object]:
    return {
        "id": f"0000-{number}",
        "text": f"Solutions Consultant {number}",
        "hostedUrl": f"https://jobs.lever.co/example-vendor/0000-{number}",
        "categories": {"location": "Germany", "commitment": "Full-time"},
        "workplaceType": "remote",
        "createdAt": 1795996800000,
        "descriptionPlain": "Guide enterprise customers from kickoff to go-live.",
        "lists": [
            {"text": "What you do", "content": "<li>Run workshops</li><li>Plan rollouts</li>"}
        ],
        "additionalPlain": "",
    } | overrides


def test_greenhouse_and_lever_boards_are_supported() -> None:
    from klarflux.ats_board import GREENHOUSE_API

    gh_url, _ = board_url("greenhouse:example-vendor") or ("", None)
    assert gh_url == GREENHOUSE_API.format(board="example-vendor")
    url, _ = board_url("lever:example-vendor") or ("", None)
    assert url == "https://api.lever.co/v0/postings/example-vendor?mode=json"
    assert board_url("workday:example-vendor") is None


def test_greenhouse_reply_gives_postings_with_plain_text() -> None:
    from klarflux.ats_board import parse_greenhouse

    postings = parse_greenhouse(
        greenhouse_reply(
            greenhouse_job(1),
            greenhouse_job(2, location=None, first_published=None),
            {"title": "No link"},
        )
    )
    assert [p.title for p in postings] == ["Implementation Manager 1", "Implementation Manager 2"]
    first, second = postings
    assert first.url == "https://boards.greenhouse.io/example-vendor/jobs/1"
    assert first.location == "Remote, Germany"
    assert first.published_on == date(2026, 11, 27)
    assert first.text == "Lead customer rollouts & onboarding."
    assert second.location is None
    assert second.published_on == date(2026, 11, 28)


def test_lever_reply_gives_postings_with_workplace_and_lists() -> None:
    from klarflux.ats_board import parse_lever

    postings = parse_lever(
        json.dumps(
            [
                lever_job(1),
                lever_job(2, workplaceType="on-site", categories={}, createdAt="soon"),
                {"text": "No link"},
            ]
        ).encode()
    )
    assert [p.title for p in postings] == ["Solutions Consultant 1", "Solutions Consultant 2"]
    first, second = postings
    assert first.location == "Germany (Remote)"
    assert first.published_on is not None
    assert "Run workshops" in first.text and "kickoff to go-live" in first.text
    assert second.location is None
    assert second.published_on is None


@pytest.mark.parametrize("body", [b"{}", b"[]", b"not json"])
def test_unexpected_greenhouse_replies_are_errors(body: bytes) -> None:
    from klarflux.ats_board import parse_greenhouse

    with pytest.raises(ValueError):
        parse_greenhouse(body)


def test_unexpected_lever_replies_are_errors() -> None:
    from klarflux.ats_board import parse_lever

    with pytest.raises(ValueError):
        parse_lever(b'{"jobs": []}')


def test_greenhouse_and_lever_boards_join_collection() -> None:
    boards = [
        source(
            source_id="example-gh",
            type="ats_board",
            address="greenhouse:example-vendor",
            name="Example Vendor Inc.",
        ),
        source(
            source_id="example-lever",
            type="ats_board",
            address="lever:example-vendor",
            name="Example Platform Inc.",
        ),
    ]
    fetcher = FakeFetcher(
        {
            "https://boards-api.greenhouse.io/v1/boards/example-vendor/jobs?content=true": (
                greenhouse_reply(greenhouse_job(1))
            ),
            "https://api.lever.co/v0/postings/example-vendor?mode=json": json.dumps(
                [lever_job(1)]
            ).encode(),
        }
    )
    step = collect(boards, set(), fetcher, TODAY)
    assert [(p.employer, p.title) for p in step.postings] == [
        ("Example Vendor Inc.", "Implementation Manager 1"),
        ("Example Platform Inc.", "Solutions Consultant 1"),
    ]
    assert step.errors == {}


def test_postings_located_outside_the_region_are_skipped_early() -> None:
    fetcher = FakeFetcher(
        {
            API: reply(
                job(1, "Product Manager", location="Remote, United States", workplaceType="Remote"),
                job(2, "Product Manager", location="Berlin"),
                job(3, "Product Manager", location="Example City"),
            )
        }
    )
    step = collect([BOARD], set(), fetcher, TODAY, location_terms=("germany", "berlin"))
    assert [p.location for p in step.postings] == ["Berlin"]
    assert step.skipped == 2


# Personio and Recruitee (#308): more employers' boards for alert posting texts


PERSONIO_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<workzag-jobs>
  <position>
    <id>4711</id>
    <office>Musterstadt</office>
    <name>Product Manager (m/w/d)</name>
    <jobDescriptions>
      <jobDescription><name>Aufgaben</name>
        <value><![CDATA[<p>Synthetic duties.</p>]]></value></jobDescription>
      <jobDescription><name>Profil</name>
        <value><![CDATA[<ul><li>Synthetic must.</li></ul>]]></value></jobDescription>
    </jobDescriptions>
    <createdAt>2026-12-01T09:00:00+00:00</createdAt>
  </position>
  <position><id>4712</id><name> </name></position>
</workzag-jobs>"""


def test_personio_feed_gives_postings_with_job_page_and_text() -> None:
    from klarflux.ats_board import board_url

    target = board_url("personio:example")
    assert target is not None
    url, parser = target
    assert url == "https://example.jobs.personio.de/xml?language=de"
    (found,) = parser(PERSONIO_FEED)
    assert found.url == "https://example.jobs.personio.de/job/4711"
    assert found.title == "Product Manager (m/w/d)"
    assert found.location == "Musterstadt"
    assert found.published_on == date(2026, 12, 1)
    assert "Synthetic duties." in found.text and "Synthetic must." in found.text


@pytest.mark.parametrize(
    "body",
    [b"<html></html>", b"not xml", b'<!DOCTYPE x [<!ENTITY a "b">]><workzag-jobs/>'],
)
def test_unexpected_personio_replies_are_errors(body: bytes) -> None:
    from klarflux.ats_board import parse_personio

    with pytest.raises(ValueError):
        parse_personio(body)


def test_recruitee_offers_give_postings_with_text() -> None:
    from klarflux.ats_board import board_url, parse_recruitee

    offers = {
        "offers": [
            {
                "title": "Customer Success Manager",
                "careers_url": "https://example.recruitee.com/o/customer-success-manager",
                "location": "Remote",
                "description": "<p>Synthetic duties.</p>",
                "requirements": "<p>Synthetic must.</p>",
                "published_at": "2026-12-02 10:00:00 UTC",
            },
            {"title": "", "careers_url": "https://example.recruitee.com/o/x"},
        ]
    }
    assert board_url("recruitee:example") is not None
    (found,) = parse_recruitee(json.dumps(offers).encode())
    assert found.url == "https://example.recruitee.com/o/customer-success-manager"
    assert found.location == "Remote"
    assert found.published_on == date(2026, 12, 2)
    assert found.text == "Synthetic duties. Synthetic must."
    with pytest.raises(ValueError):
        parse_recruitee(b"[]")
