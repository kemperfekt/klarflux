"""Tests for tools/public_write_guard.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

TOOL = Path(__file__).resolve().parent.parent / "tools" / "public_write_guard.py"
spec = importlib.util.spec_from_file_location("public_write_guard", TOOL)
assert spec and spec.loader
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def bash(command: str) -> dict[str, Any]:
    return {"tool_name": "Bash", "tool_input": {"command": command}}


def test_issue_with_weakness_asks() -> None:
    event = bash(
        "gh api repos/attentionmatters-dev/fruehlux/issues -f title=x "
        "-f body='the container runs as root and SSH allows a password'"
    )
    result = guard.decide(event)
    assert result["hookSpecificOutput"]["permissionDecision"] == "ask"
    assert "root" in result["hookSpecificOutput"]["permissionDecisionReason"]


def test_body_file_is_read(tmp_path: Path) -> None:
    body = tmp_path / "body.md"
    body.write_text("SSH listens on port 1975", encoding="utf-8")
    event = bash(f"gh api -X PATCH repos/attentionmatters-dev/fruehlux/issues/1 -F body=@{body}")
    assert guard.decide(event) is not None


def test_ip_address_asks() -> None:
    event = bash("gh api repos/attentionmatters-dev/dogbot/issues -f body='host 192.168.1.2'")
    assert guard.decide(event) is not None


def test_private_repo_passes() -> None:
    event = bash(
        "gh api repos/attentionmatters-dev/Attention-Matters/issues -f body='runs as root'"
    )
    assert guard.decide(event) is None


def test_harmless_issue_passes() -> None:
    event = bash("gh api repos/attentionmatters-dev/fruehlux/issues -f title='docs: fix a link'")
    assert guard.decide(event) is None


def test_read_call_passes() -> None:
    event = bash("gh api repos/attentionmatters-dev/fruehlux/issues/128 --jq .body")
    assert guard.decide(event) is None


def test_commit_message_asks() -> None:
    event = bash("git commit -m 'fix: disable password login for ssh'")
    assert guard.decide(event) is not None


def test_other_tools_pass() -> None:
    assert guard.decide({"tool_name": "Read", "tool_input": {"file_path": "x"}}) is None


def test_mcp_github_tool() -> None:
    event = {
        "tool_name": "mcp__github__create_issue",
        "tool_input": {"owner": "attentionmatters-dev", "repo": "fruehlux", "body": "exploit"},
    }
    assert guard.decide(event) is not None


def test_main_prints_nothing_without_match() -> None:
    run = subprocess.run(
        [sys.executable, str(TOOL)],
        input=json.dumps(bash("ls")),
        capture_output=True,
        text=True,
        check=True,
    )
    assert run.stdout == ""


SECRET = "root SSH password"
PUBLIC = "attentionmatters-dev/fruehlux"
PRIVATE = "attentionmatters-dev/Attention-Matters"


@pytest.fixture
def folder() -> Iterator[Path]:
    """A folder whose path holds none of the terms the guard looks for."""
    with tempfile.TemporaryDirectory(prefix="guard-") as name:
        yield Path(name)


@pytest.mark.parametrize(
    "command",
    [
        f"gh api --method=POST repos/{PUBLIC}/issues/1/comments --raw-field=body='{SECRET}'",
        f"gh api -XPATCH repos/{PUBLIC}/issues/1 -fbody='{SECRET}'",
        f"gh api repos/{PUBLIC}/issues --field=body='{SECRET}'",
        f"gh api graphql -f query='mutation {{ createIssue(input: {{body: \"{SECRET}\"}}) }}'",
        f"gh api -X PUT repos/{PUBLIC}/contents/a.md -f message='{SECRET}'",
        f"gh api \\\n  repos/{PUBLIC}/issues \\\n  -f body='{SECRET}'",
        f"gh -R {PUBLIC} issue create --title x --body '{SECRET}'",
        f"gh pr merge 1 -R {PUBLIC} --squash --body '{SECRET}'",
        f"URL=$(gh api repos/{PUBLIC}/issues -f body='{SECRET}' -q .html_url)",
        f"echo \"$(gh api repos/{PUBLIC}/issues -f body='{SECRET}')\"",
        f"bash -c \"gh issue create -R {PUBLIC} --body '{SECRET}'\"",
        f"bash <<'E'\ngh issue create -R {PUBLIC} --body '{SECRET}'\nE",
        f"git -C /tmp commit -m '{SECRET}'",
        f"gh pr new -R {PUBLIC} --body '{SECRET}'",
        f"gh api repos/{PRIVATE}/../fruehlux/issues -f body='{SECRET}'",
        f"gh api x -f body='{'$(gh ' * 5000}{SECRET}'",
        f"gh api repos/{PRIVATE}/issues/1 --jq .body; gh pr create -R {PUBLIC} --body '{SECRET}'",
        f"gh pr create -R {PUBLIC} --body 'see repos/{PRIVATE}/issues/1: {SECRET}'",
        f"gh api repos/{PUBLIC}/issues -f body='see repos/{PRIVATE}/issues/1: {SECRET}'",
        f"gh api repos/{PRIVATE}/issues -f body=\"$(gh pr create -R {PUBLIC} -b '{SECRET}')\"",
    ],
)
def test_every_form_of_a_public_write_asks(command: str) -> None:
    assert guard.decide(bash(command)) is not None


@pytest.mark.parametrize(
    "command",
    [
        f"gh issue create -R {PRIVATE} --body '{SECRET}'",
        f"gh pr comment 1 --repo={PRIVATE} --body '{SECRET}'",
        f"gh api https://api.github.com/repos/{PRIVATE}/issues -f body='{SECRET}'",
        f"gh api repos/{PRIVATE}/issues -f body='use gh pr create; {SECRET}'",
        f"gh api -X GET search/code -f q='{SECRET}'",
        f"gh pr view 1 -R {PUBLIC}; echo '{SECRET}'",
        f"git log --grep commit; echo '{SECRET}'",
        f"cat > /tmp/x.md <<'E'\nIt's text: gh pr create, {SECRET}\nE",
    ],
)
def test_private_writes_and_reads_pass(command: str) -> None:
    assert guard.decide(bash(command)) is None


@pytest.mark.parametrize(
    "send",
    [
        "gh pr create -R attentionmatters-dev/fruehlux --body-file=body.md",
        "gh pr create -R attentionmatters-dev/fruehlux --body-file body.md",
        "gh api repos/attentionmatters-dev/fruehlux/issues --field=body=@body.md",
        "gh api repos/attentionmatters-dev/fruehlux/issues --input=body.md",
        'gh issue create -R attentionmatters-dev/fruehlux --body "$(cat body.md)"',
        "cat body.md | gh issue create -R attentionmatters-dev/fruehlux --body-file -",
        "gh issue create -R attentionmatters-dev/fruehlux --body-file - < body.md",
        "git commit -F body.md",
    ],
)
def test_relative_file_is_read(folder: Path, send: str) -> None:
    body = folder / "body.md"
    body.write_text(SECRET, encoding="utf-8")
    after_cd = bash(f"cd {folder} && {send}")
    in_cwd = {**bash(send), "cwd": str(folder)}
    assert guard.decide(after_cd) is not None
    assert guard.decide(in_cwd) is not None
    body.write_text("docs: fix a link", encoding="utf-8")
    assert guard.decide(after_cd) is None
    assert guard.decide(in_cwd) is None


def test_unreadable_file_asks(folder: Path) -> None:
    event = bash(f"gh pr create -R {PUBLIC} --body-file {folder}/missing.md")
    result = guard.decide(event)
    assert guard.UNREADABLE in result["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.parametrize(("text", "asks"), [(f"It's {SECRET}", True), ("It's a link", False)])
def test_file_written_by_the_same_command(folder: Path, text: str, asks: bool) -> None:
    file = folder / "new.md"
    command = f"cat > {file} <<'E'\n{text}\nE\ngh pr create -R {PUBLIC} --body-file {file}"
    assert (guard.decide(bash(command)) is not None) is asks


def test_mcp_merge_message_asks() -> None:
    event = {
        "tool_name": "mcp__github__merge_pull_request",
        "tool_input": {
            "owner": "attentionmatters-dev",
            "repo": "fruehlux",
            "commit_message": SECRET,
        },
    }
    assert guard.decide(event) is not None
