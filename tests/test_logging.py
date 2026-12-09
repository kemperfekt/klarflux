import pytest

from klarflux.logging import guarded, log_error, log_event


def test_writes_event_with_technical_fields(capsys: pytest.CaptureFixture[str]) -> None:
    log_event("source.fetched", count=12, failed=False)
    assert capsys.readouterr().out == "source.fetched count=12 failed=False\n"


def test_rejects_text_values() -> None:
    with pytest.raises(TypeError):
        log_event("source.fetched", company="Example Ltd")  # type: ignore[arg-type]


def test_rejects_free_text_event_names() -> None:
    with pytest.raises(ValueError):
        log_event("Fetched postings from Example Ltd")


SECRET = "Synthetic posting text that must never reach the log"


def _fails() -> int:
    raise ValueError(SECRET)


def test_an_unhandled_error_is_logged_by_type_and_location_only(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert guarded(_fails, "run.failed") == 1
    captured = capsys.readouterr()
    assert captured.out.startswith("run.failed error_type=ValueError location=tests.")
    assert SECRET not in captured.out + captured.err
    assert "Traceback" not in captured.out + captured.err


def test_a_library_error_is_named_with_its_module(capsys: pytest.CaptureFixture[str]) -> None:
    class StatusError(Exception):
        pass

    log_error("run.failed", StatusError(SECRET))
    out = capsys.readouterr().out
    assert "error_type=tests.test_logging." in out
    assert "location=unknown" in out
    assert SECRET not in out


def test_a_clean_exit_code_is_passed_on() -> None:
    assert guarded(lambda: 0, "run.failed") == 0
