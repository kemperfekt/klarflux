"""Supply chain and time limit rules for the GitHub workflows (#253, #202, #231)."""

import re
from pathlib import Path

import pytest

from tools.check_action_pins import violations

WORKFLOWS = sorted((Path(__file__).parent.parent / ".github" / "workflows").glob("*.yml"))


def test_workflows_exist() -> None:
    assert WORKFLOWS


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_actions_are_pinned_to_commit_sha_with_version(path: Path) -> None:
    assert violations(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_workflow_declares_permissions(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert re.search(r"^permissions:", text, re.MULTILINE), f"{path.name} lacks permissions"


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_checkout_states_credential_handling(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if "actions/checkout@" in line:
            block = "\n".join(lines[index + 1 : index + 5])
            assert "persist-credentials:" in block, f"{path.name}: checkout keeps credentials"


def _jobs(path: Path) -> dict[str, str]:
    """Each job's block of lines, by job name."""
    text = path.read_text(encoding="utf-8")
    body = text.split("\njobs:\n", 1)[1]
    parts = re.split(r"^  ([a-z0-9_-]+):\s*$", body, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_every_job_has_a_time_limit(path: Path) -> None:
    for job, block in _jobs(path).items():
        assert re.search(r"^    timeout-minutes: \d+$", block, re.MULTILINE), (
            f"{path.name}: job {job} lacks timeout-minutes"
        )


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_setup_uv_installs_a_fixed_uv_version(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if "astral-sh/setup-uv@" in line:
            block = "\n".join(lines[index + 1 : index + 4])
            assert re.search(r'version: "\d+\.\d+\.\d+"', block), f"{path.name}: uv not pinned"
