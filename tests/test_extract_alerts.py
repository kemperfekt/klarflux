from collections import Counter

import pytest

from klarflux.alerts import Extraction
from klarflux.extract_alerts import main, report
from klarflux.google_drive import validate_folder_id


def test_report_logs_counts_only(capsys: pytest.CaptureFixture[str]) -> None:
    report(Extraction(files=3, duplicates=1, unsupported=1, errors=Counter({"no_postings": 1})))
    line = capsys.readouterr().out.strip()
    assert line == (
        "alerts.extract files=3 postings=0 duplicates=1 unsupported=1 errors=1 error_no_postings=1"
    )


def test_missing_configuration_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("KLARFLUX_BUFFER_FOLDER_ID", raising=False)
    assert main() == 1
    assert "config_missing" in capsys.readouterr().out


@pytest.mark.parametrize("bad", ["", "abc", "1B7E' or 'x'='x", "a b c d e f g h i j"])
def test_folder_id_rejects_unsafe_values(bad: str) -> None:
    with pytest.raises(ValueError):
        validate_folder_id(bad)


def test_folder_id_accepts_drive_ids() -> None:
    assert validate_folder_id("1AbCdEfGhIjK_lmn-OPQ") == "1AbCdEfGhIjK_lmn-OPQ"
