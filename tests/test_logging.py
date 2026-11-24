import pytest

from klarflux.logging import log_event


def test_writes_event_with_technical_fields(capsys: pytest.CaptureFixture[str]) -> None:
    log_event("source.fetched", count=12, failed=False)
    assert capsys.readouterr().out == "source.fetched count=12 failed=False\n"


def test_rejects_text_values() -> None:
    with pytest.raises(TypeError):
        log_event("source.fetched", company="Example Ltd")  # type: ignore[arg-type]


def test_rejects_free_text_event_names() -> None:
    with pytest.raises(ValueError):
        log_event("Fetched postings from Example Ltd")
