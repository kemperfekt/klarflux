"""Skill prompts carry a version so each application can name the prompts it used."""

import re
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "draft-application"


@pytest.mark.parametrize("name", ["SKILL.md", "writer.md", "recruiter.md"])
def test_prompt_file_has_version(name: str) -> None:
    text = (SKILL_DIR / name).read_text(encoding="utf-8")
    assert re.search(r"^\*\*Version:\*\* \d+ \(\d{4}-\d{2}-\d{2}\)", text, re.MULTILINE)


def test_run_record_names_versions() -> None:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    assert "Versions: skill <n>, writer <n>, recruiter <n>, standard <n>" in text
