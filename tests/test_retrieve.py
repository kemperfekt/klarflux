import json
import os
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from klarflux import remote_board
from klarflux.career_sitemap import SitemapStep
from klarflux.fetching import FetchError, UrlFetcher
from klarflux.google_drive import Document
from klarflux.models import (
    CoarseOutcome,
    Posting,
    RunStatus,
    RunTrigger,
    Source,
    SourceStatus,
    SourceType,
)
from klarflux.must_have_step import MustHaveStep
from klarflux.posting_texts import Reader, run_texts, text_reader
from klarflux.retrieval import Retrieval, report, retrieve
from klarflux.retrieve import main
from klarflux.role_fit import Step, run_step
from klarflux.role_names import RoleNameStep
from klarflux.run import run_and_log
from klarflux.run_log import build_run, error_type, identifier, run_trigger
from klarflux.sheets import SheetsStorage
from klarflux.storage import InMemoryStorage, Storage
from klarflux.verdicts import VerdictStep
from klarflux.verdicts import run_step as verdict_run_step
from klarflux.work_model import WorkModelStep
from tests import factories, synthetic
from tests.factories import rule
from tests.fake_model import FakeModel
from tests.fake_sheets import FakeSheetsApi


def test_new_postings_are_stored_as_passed() -> None:
    store = InMemoryStorage()
    result = retrieve(synthetic.alert_files(), store)
    assert result.new == 4
    assert result.known == 0
    assert all(p.outcome is CoarseOutcome.PASSED for p in store.postings)


def test_second_run_adds_nothing() -> None:
    store = InMemoryStorage()
    retrieve(synthetic.alert_files(), store)
    second = retrieve(synthetic.alert_files(), store)
    assert (second.new, second.known) == (0, 4)
    assert len(store.postings) == 4


def test_retrieve_with_sheets_storage() -> None:
    api = FakeSheetsApi()
    store = SheetsStorage(api)
    store.ensure_structure()
    retrieve(synthetic.alert_files(), store)
    retrieve(synthetic.alert_files(), store)
    assert len(api.data["postings"]) == 1 + 4
    assert api.data["postings"][1][8] == "passed"
    assert len(api.data["review_queue"]) == 1 + 4


def test_passed_postings_are_handed_over_once() -> None:
    store = InMemoryStorage()
    first = retrieve(synthetic.alert_files(), store, today=date(2026, 11, 26))
    second = retrieve(synthetic.alert_files(), store, today=date(2026, 11, 27))
    assert (first.handed_over, second.handed_over) == (4, 0)
    assert {i.handed_over_on for i in store.review_queue} == {date(2026, 11, 26)}
    assert store.review_queue[0].location == "Musterstadt (Hybrid)"


def test_interrupted_run_is_healed_in_the_next_run() -> None:
    store = InMemoryStorage()
    retrieve(synthetic.alert_files(), store)
    store.review_queue.clear()
    healed = retrieve(synthetic.alert_files(), store)
    assert (healed.new, healed.handed_over) == (0, 4)


def test_filtered_postings_are_stored_but_not_handed_over() -> None:
    no_owner = rule(rule_id="no-owner", keywords=("Product Owner",), statement="No owner roles")
    store = InMemoryStorage(rules=[no_owner])
    result = retrieve(synthetic.alert_files(), store)
    assert (result.new, result.filtered, result.passed, result.handed_over) == (4, 1, 3, 3)
    assert result.filtered_by_rule == {"no-owner": 1}
    filtered = [p for p in store.postings if p.outcome is CoarseOutcome.FILTERED]
    assert [p.rule_ids for p in filtered] == [("no-owner",)]
    assert filtered[0].posting_key not in {i.posting_key for i in store.review_queue}


def test_run_log_counts_filtered_postings() -> None:
    no_owner = rule(rule_id="no-owner", keywords=("Product Owner",), statement="No owner roles")
    store = InMemoryStorage(rules=[no_owner])
    result = retrieve(synthetic.alert_files(), store)
    started = datetime(2026, 11, 26, 4, 30, tzinfo=UTC)
    logged = build_run(result, started, started + timedelta(seconds=5))
    assert (logged.postings_passed, logged.postings_filtered) == (3, 1)
    assert logged.filtered_by_rule == {"no-owner": 1}


def test_proposed_rules_are_not_applied() -> None:
    store = InMemoryStorage(rules=[rule(keywords=("Product",), status="proposed")])
    assert retrieve(synthetic.alert_files(), store).filtered == 0


def test_report_logs_counts_only(capsys: pytest.CaptureFixture[str]) -> None:
    store = InMemoryStorage()
    report(retrieve(synthetic.alert_files(), store))
    line = capsys.readouterr().out.strip()
    assert line == (
        "postings.retrieve files=4 postings=4 duplicates=1 known=0 new=4 filtered=0 handed_over=4 "
        "alerts_new=2 alert_findings=5 unsupported=1 "
        "errors=1 invalid_rows=0 foreign_tabs=0 error_no_postings=1"
    )


def test_missing_configuration_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("KLARFLUX_SHEET_ID", raising=False)
    monkeypatch.setenv("KLARFLUX_BUFFER_FOLDER_ID", "1AbCdEfGhIjK_lmn-OPQ")
    assert main() == 1
    assert "config_missing" in capsys.readouterr().out


def test_retrieval_defaults() -> None:
    assert Retrieval(extraction=retrieve([], InMemoryStorage()).extraction).new == 0


START = datetime(2026, 11, 26, 6, 0, tzinfo=UTC)


def ticking_clock() -> Callable[[], datetime]:
    times = iter([START, START + timedelta(seconds=42)])
    return lambda: next(times)


def test_successful_run_leaves_one_row(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    store = InMemoryStorage()
    run_and_log(synthetic.alert_files(), store, clock=ticking_clock())
    (run,) = store.runs
    assert run.run_id == "gh-123-2"
    assert run.trigger is RunTrigger.SCHEDULED
    assert run.status is RunStatus.PARTIAL
    assert (run.postings_found, run.postings_new, run.postings_passed) == (4, 4, 4)
    assert run.error_types == ("no-postings",)
    assert run.finished_at - run.started_at == timedelta(seconds=42)
    assert run.cost_eur == 0


def test_run_started_by_the_alert_export_counts_as_scheduled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("KLARFLUX_RUN_TRIGGER", "scheduled")
    assert run_trigger() is RunTrigger.SCHEDULED
    monkeypatch.setenv("KLARFLUX_RUN_TRIGGER", "manual")
    assert run_trigger() is RunTrigger.MANUAL


def test_manual_run_without_errors_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    store = InMemoryStorage()
    files = [f for f in synthetic.alert_files() if b'"m-0004"' not in f]
    run_and_log(files, store, clock=ticking_clock())
    (run,) = store.runs
    assert run.status is RunStatus.SUCCEEDED
    assert run.trigger is RunTrigger.MANUAL
    assert run.run_id == "local-20261126-060000"


class FailingStorage(InMemoryStorage):
    def append_postings(self, postings: Sequence[Posting]) -> None:
        raise TimeoutError("sheet did not answer")


def test_failed_run_still_logs_its_row() -> None:
    store = FailingStorage()
    with pytest.raises(TimeoutError):
        run_and_log(synthetic.alert_files(), store, clock=ticking_clock())
    (run,) = store.runs
    assert run.status is RunStatus.FAILED
    assert run.error_types == ("timeouterror",)


def test_run_log_row_holds_no_content() -> None:
    from klarflux.sheets import to_row

    store = InMemoryStorage()
    run_and_log(synthetic.alert_files(), store, clock=ticking_clock())
    row = " ".join(str(cell) for cell in to_row(store.runs[0]))
    for content in ("Product", "Beispiel", "Muster", "linkedin"):
        assert content not in row


def test_identifier_is_safe() -> None:
    assert identifier("no_postings") == "no-postings"
    assert identifier("HttpError") == "httperror"
    assert identifier("???") == "unknown"


class StatusError(Exception):
    def __init__(self, status: int) -> None:
        self.status_code = status


class Response:
    status = 403


class ResponseError(Exception):
    resp = Response()


def test_error_type_adds_http_status() -> None:
    assert error_type(StatusError(404)) == "statuserror-404"
    assert error_type(ResponseError()) == "responseerror-403"
    assert error_type(TimeoutError()) == "timeouterror"


@pytest.fixture
def step_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(path))
    monkeypatch.setenv("KLARFLUX_BUFFER_FOLDER_ID", "folder")
    monkeypatch.setenv("KLARFLUX_SHEET_ID", "sheet")
    return path


def test_main_writes_summary_of_successful_run(step_summary: Path) -> None:
    store = InMemoryStorage()

    def connector(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
        return synthetic.alert_files(), store

    assert main(connector) == 0
    text = step_summary.read_text(encoding="utf-8")
    assert "Retrieve postings — partial" in text
    assert "| Handed over | 4 |" in text
    assert "Role profile not configured" in text
    for content in ("Product", "Beispiel", "Muster", "linkedin"):
        assert content not in text


def test_alert_postings_without_text_go_to_the_title_triage_not_the_ai(
    step_summary: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec *Finding postings*, behaviour 7 (#331): alert postings have no text."""
    monkeypatch.setattr("klarflux.title_triage.TRIAGE_SINCE", date(2026, 11, 1))
    monkeypatch.setenv("KLARFLUX_SITEMAP_DELAY_SECONDS", "0")
    store = InMemoryStorage()
    model = FakeModel()

    def connector(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
        return synthetic.alert_files(), store

    def role_fit(storage: Storage, today: date, texts: Reader) -> Step:
        return run_step(
            storage,
            today,
            {"KLARFLUX_ROLE_PROFILE_ID": "synthetic-document-id"},
            lambda _: Document(text="Synthetic role profile.", version="v1"),
            lambda: model,
        )

    assert main(connector, role_fit) == 0
    assert store.role_fits == []
    logged = store.runs[-1]
    assert (logged.postings_classified, logged.judged_without_text) == (0, 0)
    assert logged.cost_eur == Decimal("0")
    assert (logged.shortlist_entries, logged.title_triage) == (0, 4)
    assert len(store.title_triage) == 4
    text = step_summary.read_text(encoding="utf-8")
    assert "| Role fit classified | 0 |" in text
    assert "| Role fit from title only (must be 0) | 0 |" in text
    assert "| Title triage (no posting text) | 4 |" in text
    assert "| Shortlist entries | 0 |" in text
    assert store.shortlist == []
    assert not any(i.title in text for i in store.title_triage)  # no content in logs (P8)


def test_verdict_step_is_recorded_in_run_and_summary(step_summary: Path) -> None:
    store = InMemoryStorage()

    def connector(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
        return synthetic.alert_files(), store

    def verdicts(storage: Storage, today: date) -> VerdictStep:
        key = storage.all_postings()[0].posting_key
        line = json.dumps(
            {
                "posting_key": key,
                "verdict": "keep",
                "reason": "Synthetic reason",
                "given_on": "2026-11-27",
            }
        )
        return verdict_run_step(
            storage,
            date(2026, 11, 28),
            {"KLARFLUX_VERDICT_INBOX_ID": "synthetic-inbox-id"},
            lambda _: Document(text=f"{line}\nbroken", version="v1"),
        )

    assert main(connector, None, verdicts) == 0
    logged = store.runs[-1]
    assert logged.verdicts_taken_over == 1
    assert logged.verdict_lines_invalid == 1
    assert "verdict" not in " ".join(logged.error_types)
    text = step_summary.read_text(encoding="utf-8")
    assert "| Verdicts taken over | 1 |" in text
    assert "| Verdict lines invalid | 1 |" in text
    assert "Synthetic reason" not in text


def test_sitemap_postings_join_the_run(step_summary: Path) -> None:
    store = InMemoryStorage()

    def connector(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
        return synthetic.alert_files(), store

    def sitemaps(storage: Storage, today: date) -> SitemapStep:
        posting = Posting(
            posting_key="https://careers.example.com/job/a-1",
            source_id="example-careers",
            title="Product Owner (m/w/d)",
            employer="Example Corp",
            url="https://careers.example.com/job/a-1",
            found_on=today,
        )
        return SitemapStep(postings=[posting], sources=1, pages_fetched=1)

    assert main(connector, None, None, None, sitemaps) == 0
    keys = {p.posting_key for p in store.postings}
    assert "https://careers.example.com/job/a-1" in keys
    assert any(i.posting_key == "https://careers.example.com/job/a-1" for i in store.review_queue)
    logged = store.runs[-1]
    assert logged.pages_fetched == 1
    assert logged.sources_queried == 2
    assert "| Pages fetched | 1 |" in step_summary.read_text(encoding="utf-8")


def test_role_fit_errors_make_the_run_partial() -> None:
    store = InMemoryStorage()

    def failing(storage: Storage, today: date, texts: Reader) -> Step:
        return Step(errors=Counter({"role-fit-model-error": 1}))

    logged = run_and_log(
        synthetic.alert_files(), store, clock=ticking_clock(), role_fit=failing
    ).run
    assert logged.status is RunStatus.PARTIAL
    assert "role-fit-model-error" in logged.error_types


def test_main_writes_summary_when_sheet_is_unreachable(step_summary: Path) -> None:
    def connector(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
        raise StatusError(404)

    with pytest.raises(StatusError):
        main(connector)
    text = step_summary.read_text(encoding="utf-8")
    assert "Retrieve postings — failed" in text
    assert "`statuserror-404`" in text
    assert "Troubleshooting" in text


def test_main_writes_summary_when_configuration_is_missing(
    step_summary: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("KLARFLUX_SHEET_ID")
    assert main() == 1
    assert "`config-missing`" in step_summary.read_text(encoding="utf-8")


def test_run_writes_the_source_status_with_postings_new_in_this_run() -> None:
    first = InMemoryStorage()
    run_and_log(synthetic.alert_files(), first, clock=ticking_clock())
    ids = sorted({p.source_id for p in first.postings})
    sources = [
        Source(
            source_id=sid,
            type=SourceType.EMAIL_ALERT,
            address="label:job-alerts",
            status=SourceStatus.ACTIVE,
            added_on=START.date(),
            changed_on=START.date(),
        )
        for sid in ids
    ]
    store = InMemoryStorage(sources=sources)
    run_and_log(synthetic.alert_files(), store, clock=ticking_clock())
    assert [r.source_id for r in store.source_status()] == ids
    assert sum(r.new_this_run for r in store.source_status()) == store.runs[0].postings_new
    assert store.runs[0].silent_sources == 0


# Alerts and alert findings (#195)


def test_alerts_and_findings_are_stored_once() -> None:
    store = InMemoryStorage()
    first = retrieve(synthetic.alert_files(), store)
    second = retrieve(synthetic.alert_files(), store)
    assert (first.alerts_new, first.alert_findings) == (2, 5)
    assert (second.alerts_new, second.alert_findings) == (0, 0)
    assert len(store.alerts) == 2
    assert len(store.alert_findings) == 5


def test_findings_of_known_postings_are_recorded() -> None:
    store = InMemoryStorage()
    retrieve([synthetic.alert_files()[0]], store)
    later = retrieve(synthetic.alert_files(), store)
    assert later.alert_findings == 2
    assert {f.alert_id for f in store.alert_findings} == {"1000000001", "1000000002"}


def test_run_log_counts_alert_findings() -> None:
    store = InMemoryStorage()
    run_and_log(synthetic.alert_files(), store, clock=ticking_clock())
    assert store.runs[0].alert_findings_recorded == 5


def test_alert_findings_with_sheets_storage() -> None:
    api = FakeSheetsApi()
    store = SheetsStorage(api)
    store.ensure_structure()
    retrieve(synthetic.alert_files(), store)
    retrieve(synthetic.alert_files(), store)
    assert len(api.data["alerts"]) == 3
    assert len(api.data["alert_findings"]) == 6


def test_must_have_step_is_recorded_in_run_and_summary(step_summary: Path) -> None:
    from klarflux.models import NoGo
    from klarflux.must_have_step import MustHaveStep
    from klarflux.must_have_step import run_step as check_step

    store = InMemoryStorage(
        no_gos=[
            NoGo.model_validate(
                {
                    "no_go_id": "sales",
                    "type": "sales",
                    "statement": "Synthetic no-go.",
                    "status": "active",
                    "added_on": "2026-12-01",
                    "changed_on": "2026-12-01",
                }
            )
        ]
    )

    def connector(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
        return synthetic.alert_files(), store

    def must_have(storage: Storage, today: date, texts: Reader) -> MustHaveStep:
        env = {"KLARFLUX_MUST_HAVE_SINCE": "2000-01-01"}
        return check_step(storage, today, env, lambda: FakeModel(), lambda s, url: None)

    assert main(connector, None, None, None, None, None, None, None, must_have) == 0
    logged = store.runs[-1]
    assert logged.must_have_checked == 4
    assert logged.must_have_without_text == 4
    assert logged.must_have_conflicts == 0
    text = step_summary.read_text(encoding="utf-8")
    assert "| Must-have checked | 4 |" in text
    assert "| Validation: dismissals taken over | 0 of 0 |" in text
    assert "No posting text" not in text


# One posting text reader per run (#219). Synthetic sites only (ADR-0011).

PAGE = "https://careers.example.com/jobs/1"
PAGE_ROBOTS = "https://careers.example.com/robots.txt"
REMOTE_URL = "https://himalayas.app/companies/example-vendor/jobs/role-7"
ROBOTS_OPEN = b"User-agent: *\nAllow: /"


class AnsweringFetcher:
    """Answers from a list of replies per address; counts every request."""

    def __init__(self, replies: dict[str, list[bytes | FetchError]]) -> None:
        self.replies = replies
        self.requested: list[str] = []

    def get(self, url: str) -> bytes:
        self.requested.append(url)
        queue = self.replies.get(url, [FetchError("not found", 404)])
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(answer, FetchError):
            raise answer
        return answer


def sitemap_source() -> Source:
    return factories.source(
        source_id="example-careers",
        type="career_sitemap",
        address="https://careers.example.com/sitemap.xml",
        name="Example Careers",
    )


def page(text: str) -> bytes:
    data = {"@context": "https://schema.org", "@type": "JobPosting", "description": text}
    return f'<script type="application/ld+json">{json.dumps(data)}</script>'.encode()


def test_must_have_and_role_fit_read_a_shared_posting_once() -> None:
    fetcher = AnsweringFetcher({PAGE_ROBOTS: [ROBOTS_OPEN], PAGE: [page("Own the rollout.")]})
    careers = sitemap_source()
    read: dict[str, str | None] = {}

    def must_have(storage: Storage, today: date, texts: Reader) -> MustHaveStep:
        read["must_have"] = texts(careers, PAGE)
        return MustHaveStep()

    def role_fit(storage: Storage, today: date, texts: Reader) -> Step:
        read["role_fit"] = texts(careers, PAGE)
        return Step()

    run_and_log(
        synthetic.alert_files(),
        InMemoryStorage(),
        clock=ticking_clock(),
        role_fit=role_fit,
        must_have=must_have,
        texts=text_reader(fetcher),
    )
    assert read == {"must_have": "Own the rollout.", "role_fit": "Own the rollout."}
    assert fetcher.requested == [PAGE_ROBOTS, PAGE]


def test_steps_share_the_reader_built_for_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KLARFLUX_SITEMAP_DELAY_SECONDS", "0")
    seen: list[Reader] = []

    def work_models(storage: Storage, today: date, texts: Reader) -> WorkModelStep:
        seen.append(texts)
        return WorkModelStep()

    def role_names(storage: Storage, today: date, texts: Reader) -> RoleNameStep:
        seen.append(texts)
        return RoleNameStep()

    run_and_log(
        synthetic.alert_files(),
        InMemoryStorage(),
        clock=ticking_clock(),
        work_models=work_models,
        role_names=role_names,
    )
    assert len(seen) == 2
    assert seen[0] is seen[1]


def route(
    monkeypatch: pytest.MonkeyPatch, replies: dict[str, bytes], key_required: bool = False
) -> list[tuple[str, bool]]:
    """Answers ``UrlFetcher`` requests by address prefix; records whether a key went along."""
    sent: list[tuple[str, bool]] = []

    def get(self: UrlFetcher, url: str) -> bytes:
        authorised = "Authorization" in self.headers
        sent.append((url, authorised))
        if key_required and url.startswith("https://himalayas.app/") and not authorised:
            raise FetchError("request failed", 401)
        for prefix, answer in replies.items():
            if url.startswith(prefix):
                return answer
        raise FetchError("not found", 404)

    monkeypatch.setattr(UrlFetcher, "get", get)
    monkeypatch.setenv("KLARFLUX_HIMALAYAS_API_KEY", "synthetic")
    monkeypatch.setenv("KLARFLUX_SITEMAP_DELAY_SECONDS", "0")
    remote_board.TEXTS.clear()
    return sent


def test_work_model_and_role_names_read_portal_texts_with_the_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.test_remote_board import PORTAL, job, reply

    route(monkeypatch, {"https://himalayas.app/": reply(job(7))}, key_required=True)
    read: dict[str, str | None] = {}

    def work_models(storage: Storage, today: date, texts: Reader) -> WorkModelStep:
        read["work_model"] = texts(PORTAL, REMOTE_URL)
        return WorkModelStep()

    def role_names(storage: Storage, today: date, texts: Reader) -> RoleNameStep:
        read["role_names"] = texts(PORTAL, REMOTE_URL)
        return RoleNameStep()

    run_and_log(
        synthetic.alert_files(),
        InMemoryStorage(),
        clock=ticking_clock(),
        work_models=work_models,
        role_names=role_names,
    )
    expected = "Lead customer rollouts & onboarding."
    assert read == {"work_model": expected, "role_names": expected}


def test_api_key_goes_to_portal_sources_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.test_ats_board import BOARD
    from tests.test_ats_board import job as board_job
    from tests.test_ats_board import reply as board_reply
    from tests.test_remote_board import PORTAL, job, reply

    sent = route(
        monkeypatch,
        {
            "https://himalayas.app/": reply(job(7)),
            "https://api.ashbyhq.com/": board_reply(board_job(1, "Product Owner")),
            PAGE_ROBOTS: ROBOTS_OPEN,
            PAGE: page("Own the rollout."),
        },
    )
    texts = run_texts(os.environ)
    assert texts(sitemap_source(), PAGE) == "Own the rollout."
    assert texts(BOARD, "https://jobs.ashbyhq.com/example-board/1") is not None
    assert texts(PORTAL, REMOTE_URL) is not None
    with_key = {url.split("/")[2] for url, authorised in sent if authorised}
    without_key = {url.split("/")[2] for url, authorised in sent if not authorised}
    assert with_key == {"himalayas.app"}
    assert without_key == {"careers.example.com", "api.ashbyhq.com"}


def test_clean_no_text_is_kept_but_a_failure_is_read_again() -> None:
    blocked = "https://careers.example.com/private/2"
    fetcher = AnsweringFetcher(
        {
            PAGE_ROBOTS: [b"User-agent: *\nDisallow: /private/"],
            PAGE: [FetchError("request failed", 503), page("Own the rollout.")],
        }
    )
    texts = text_reader(fetcher)
    careers = sitemap_source()
    assert texts(careers, blocked) is None
    assert texts(careers, blocked) is None
    assert texts(careers, PAGE) is None
    assert texts(careers, PAGE) == "Own the rollout."
    assert texts(careers, PAGE) == "Own the rollout."
    assert fetcher.requested == [PAGE_ROBOTS, PAGE, PAGE]


def test_failed_board_and_company_search_are_read_again(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.test_ats_board import API, BOARD
    from tests.test_ats_board import job as board_job
    from tests.test_ats_board import reply as board_reply
    from tests.test_remote_board import PORTAL, job, reply

    remote_board.TEXTS.clear()
    company = remote_board.company_url("DE", "example-vendor", 1)
    fetcher = AnsweringFetcher(
        {
            API: [FetchError("request failed", 503), board_reply(board_job(1, "Product Owner"))],
            company: [FetchError("request failed", 429), reply(job(7))],
        }
    )
    texts = text_reader(fetcher)
    board_url = "https://jobs.ashbyhq.com/example-board/1"
    assert texts(BOARD, board_url) is None
    assert texts(BOARD, board_url) is not None
    assert texts(PORTAL, REMOTE_URL) is None
    assert texts(PORTAL, REMOTE_URL) == "Lead customer rollouts & onboarding."
    assert fetcher.requested.count(API) == 2
    assert fetcher.requested.count(company) == 2


def test_invalid_environment_numbers_are_named_once_in_the_notices() -> None:
    env = {"KLARFLUX_SITEMAP_DELAY_SECONDS": "soon", "KLARFLUX_ROLE_FIT_MAX_COST_EUR": ""}
    outcome = run_and_log(synthetic.alert_files(), InMemoryStorage(), ticking_clock(), env=env)
    assert outcome.notices[:1] == [
        "KLARFLUX_SITEMAP_DELAY_SECONDS is not a valid number; the default 1.0 is used."
    ]
    assert sum("KLARFLUX_" in n and "not a valid number" in n for n in outcome.notices) == 1


def test_an_unhandled_error_reaches_the_log_without_its_message(
    step_summary: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from klarflux.logging import guarded

    secret = "Synthetic posting text in an error message"

    def connector(folder_id: str, sheet_id: str) -> tuple[Iterable[bytes], Storage]:
        raise ValueError(secret)

    assert guarded(lambda: main(connector), "postings.retrieve.failed") == 1
    captured = capsys.readouterr()
    assert "postings.retrieve.failed error_type=ValueError" in captured.out
    assert secret not in captured.out + captured.err
    assert secret not in step_summary.read_text(encoding="utf-8")


def test_summary_names_the_tabs_with_invalid_rows(step_summary: Path) -> None:
    store = InMemoryStorage()
    store.invalid_tabs = {"rules", "no_gos"}  # type: ignore[attr-defined]

    assert main(lambda folder_id, sheet_id: (synthetic.alert_files(), store)) == 0
    text = step_summary.read_text(encoding="utf-8")
    assert "left out in the tabs: no_gos, rules." in text
