from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from klarflux.models import Run, RunStatus, RunTrigger
from klarflux.summary import render, troubleshooting_link, write

START = datetime(2026, 11, 26, 4, 30, tzinfo=UTC)


def run(**fields: object) -> Run:
    values: dict[str, object] = {
        "run_id": "gh-123-1",
        "trigger": RunTrigger.SCHEDULED,
        "started_at": START,
        "finished_at": START + timedelta(seconds=10),
        "status": RunStatus.SUCCEEDED,
        "postings_found": 12,
        "postings_new": 3,
        "postings_passed": 3,
    }
    values.update(fields)
    return Run.model_validate(values)


def test_successful_run_shows_figures_without_next_step() -> None:
    text = render(run(), handed_over=3)
    assert text.startswith("## Retrieve postings — succeeded\n")
    assert "| Run ID | `gh-123-1` |" in text
    assert "| Trigger | scheduled |" in text
    assert "| Handed over | 3 |" in text
    assert "| Filtered | 0 |" in text
    assert "Error type" not in text
    assert "Troubleshooting" not in text


def test_failed_run_shows_error_type_and_next_step(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    failed = run(
        status=RunStatus.FAILED,
        postings_found=0,
        postings_new=0,
        postings_passed=0,
        errors=1,
        error_types=("httperror-404",),
    )
    text = render(failed)
    assert "## Retrieve postings — failed" in text
    assert "| Error type | `httperror-404` |" in text
    assert "Handed over" not in text
    assert (
        "[Troubleshooting](https://github.com/owner/repo/blob/main/"
        "docs/operations/setup-google.md#troubleshooting)"
    ) in text


def test_tabs_outside_the_contract_are_shown_only_when_present() -> None:
    assert "Tabs outside the contract" not in render(run())
    assert "| Tabs outside the contract | 2 |" in render(run(), foreign_tabs=2)


def test_notices_are_listed() -> None:
    text = render(run(), notices=["Role profile is empty."])
    assert "**Missing or limited:**\n- Role profile is empty." in text
    assert "Missing or limited" not in render(run())


def test_link_falls_back_to_repository_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    assert troubleshooting_link() == "docs/operations/setup-google.md#troubleshooting"


def test_write_appends_to_step_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(path))
    write(run(), handed_over=3)
    assert "succeeded" in path.read_text(encoding="utf-8")


def test_write_does_nothing_outside_github(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    write(run())


def test_step_status_and_dismissed_copies_are_shown() -> None:
    text = render(
        run(copies_dismissed_by_link=1, copies_dismissed_by_title=4),
        status={"Must-have check": "skipped: no active no-gos in the tab no_gos"},
    )
    assert "| Must-have check | skipped: no active no-gos in the tab no_gos |" in text
    assert "| Dismissed copies left out: same link | 1 |" in text
    assert "| Dismissed copies left out: same employer and title | 4 |" in text
