"""Tests for tools/public_write_guard.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from tools import public_write_guard as guard

TOOL = Path(__file__).resolve().parent.parent / "tools" / "public_write_guard.py"


def bash(command: str) -> dict[str, Any]:
    return {"tool_name": "Bash", "tool_input": {"command": command}}


def test_issue_with_weakness_asks() -> None:
    event = bash(
        "gh api repos/kemperfekt/fruehlux/issues -f title=x "
        "-f body='the container runs as root and SSH allows a password'"
    )
    result = guard.decide(event)
    assert result is not None
    assert result["hookSpecificOutput"]["permissionDecision"] == "ask"
    assert "root" in result["hookSpecificOutput"]["permissionDecisionReason"]


def test_body_file_is_read(tmp_path: Path) -> None:
    body = tmp_path / "body.md"
    body.write_text("SSH listens on port 1975", encoding="utf-8")
    event = bash(f"gh api -X PATCH repos/kemperfekt/fruehlux/issues/1 -F body=@{body}")
    assert guard.decide(event) is not None


def test_ip_address_asks() -> None:
    event = bash("gh api repos/kemperfekt/dogbot/issues -f body='host 192.168.1.2'")
    assert guard.decide(event) is not None


def test_private_repo_passes() -> None:
    event = bash("gh api repos/kemperfekt/Attention-Matters/issues -f body='runs as root'")
    assert guard.decide(event) is None


def test_harmless_issue_passes() -> None:
    event = bash("gh api repos/kemperfekt/fruehlux/issues -f title='docs: fix a link'")
    assert guard.decide(event) is None


def test_read_call_passes() -> None:
    event = bash("gh api repos/kemperfekt/fruehlux/issues/128 --jq .body")
    assert guard.decide(event) is None


def test_commit_message_asks() -> None:
    event = bash("git commit -m 'fix: disable password login for ssh'")
    assert guard.decide(event) is not None


def test_other_tools_pass() -> None:
    assert guard.decide({"tool_name": "Read", "tool_input": {"file_path": "x"}}) is None


def test_mcp_github_tool() -> None:
    event = {
        "tool_name": "mcp__github__create_issue",
        "tool_input": {"owner": "kemperfekt", "repo": "fruehlux", "body": "exploit"},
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
