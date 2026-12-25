import subprocess
from pathlib import Path

import pytest

from tools.check_personal_data import build_pattern, find_matches, main


def test_finds_term_case_insensitively() -> None:
    pattern = build_pattern(["Jane Example"])
    assert find_matches("first line\nwritten by jane example\n", pattern) == [2]


def test_ignores_term_inside_a_longer_word() -> None:
    pattern = build_pattern(["Example"])
    assert find_matches("see examples and counterexample", pattern) == []


def test_matches_multiple_terms() -> None:
    pattern = build_pattern(["Acme", "Jane"])
    assert find_matches("Acme\nnothing\nJane", pattern) == [1, 3]


def run_in(repository: Path, monkeypatch: pytest.MonkeyPatch, **files: bytes) -> int:
    monkeypatch.chdir(repository)
    monkeypatch.setenv("KLARFLUX_DENYLIST", "Jane Example\nBäispiel")
    subprocess.run(["git", "init", "-q"], check=True)
    for name, content in files.items():
        Path(name).write_bytes(content)
    subprocess.run(["git", "add", "-A"], check=True)
    return main(["check"])


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("notes.txt", b"Jane Example"),
        ("Übersicht mit Umlaut.txt", b"Jane Example"),
        ("latin.txt", "Frau Bäispiel".encode("latin-1")),
        ("wide.txt", "Jane Example".encode("utf-16")),
        ("binary.bin", b"\xff\x00\x81 Jane Example \x00"),
        ("Jane Example.txt", b"nothing"),
    ],
)
def test_every_tracked_file_is_checked(
    name: str,
    content: bytes,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert run_in(tmp_path, monkeypatch, **{name: content}) == 1
    assert "Jane" not in capsys.readouterr().out


def test_files_without_a_term_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert run_in(tmp_path, monkeypatch, **{"clean.txt": b"nothing", "image.png": b"\x89PNG"}) == 0
