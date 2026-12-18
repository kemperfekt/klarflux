"""Hold a public GitHub write that may describe a security weakness.

Claude Code runs this script as a PreToolUse hook (see .claude/settings.json).
It reads the planned tool call from stdin. When the call writes text to a
public place (an issue, pull request, comment, review or commit message) and
the text contains words that often describe a weakness with an attack path,
the hook asks the owner before the call runs. Writes to the private
repositories listed in PRIVATE_REPOS pass.

Open risks with a concrete attack path are kept private (Attention-Matters,
docs/security/threat-modeling.md). The hook does not judge the text; it forces
a pause and a human decision. It never prints the text it checked.
"""

from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path
from typing import Any

PRIVATE_REPOS = {"kemperfekt/attention-matters"}

SENSITIVE = re.compile(
    r"\b(root|sudo|passwor[dt]|passphrase|private key|ssh|port \d+"
    r"|vulnerab\w*|exploit\w*|cve-\d+|weakness\w*|schwachstelle\w*"
    r"|unauthenticated|exposed|attack path|angriffsweg"
    r"|(?:\d{1,3}\.){3}\d{1,3})\b",
    re.IGNORECASE,
)
WRITE_METHOD = re.compile(r"(-X|--method)\s*(POST|PATCH|PUT)\b", re.IGNORECASE)
FIELD_FLAG = re.compile(r"(^|\s)(-f|-F|--field|--raw-field|--input)\s")
TEXT_ENDPOINT = re.compile(r"/(issues|pulls|comments|reviews)\b")
REPO_IN_PATH = re.compile(r"repos/([\w.-]+/[\w.-]+)", re.IGNORECASE)
GH_PORCELAIN = re.compile(r"\bgh\s+(issue|pr)\s+(create|comment|edit|review)\b")
GIT_COMMIT = re.compile(r"\bgit\b[^|;&]*\bcommit\b")
MCP_TEXT_KEYS = ("title", "body", "message", "comment")


def _file_texts(command: str) -> list[str]:
    """Read files the command sends as text (-F body=@file, --input file, -F file)."""
    texts: list[str] = []
    try:
        words = shlex.split(command)
    except ValueError:
        return texts
    for i, word in enumerate(words):
        path = ""
        if "=@" in word:
            path = word.split("=@", 1)[1]
        elif word in ("--input", "--body-file", "-F", "--file") and i + 1 < len(words):
            nxt = words[i + 1]
            path = nxt if "=" not in nxt else ""
        if path and path != "-":
            try:
                texts.append(Path(path).read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                continue
    return texts


def _targets_private_repo(command: str) -> bool:
    repos = {m.lower() for m in REPO_IN_PATH.findall(command)}
    return bool(repos) and repos <= PRIVATE_REPOS


def public_text(tool_name: str, tool_input: dict[str, Any]) -> list[str] | None:
    """Return the texts a call would publish, or None if it publishes nothing."""
    if tool_name == "Bash":
        command = str(tool_input.get("command", ""))
        is_api_write = (
            "gh api" in command
            and TEXT_ENDPOINT.search(command) is not None
            and (WRITE_METHOD.search(command) or FIELD_FLAG.search(command))
        )
        is_write = is_api_write or GH_PORCELAIN.search(command) or GIT_COMMIT.search(command)
        if not is_write or _targets_private_repo(command):
            return None
        return [command, *_file_texts(command)]
    if tool_name.startswith("mcp__github__"):
        owner = str(tool_input.get("owner", ""))
        repo = str(tool_input.get("repo", ""))
        if f"{owner}/{repo}".lower() in PRIVATE_REPOS:
            return None
        texts = [str(tool_input[k]) for k in MCP_TEXT_KEYS if k in tool_input]
        return texts or None
    return None


def decide(event: dict[str, Any]) -> dict[str, Any] | None:
    texts = public_text(str(event.get("tool_name", "")), event.get("tool_input") or {})
    if not texts:
        return None
    hits = sorted({m.group(0).lower() for t in texts for m in SENSITIVE.finditer(t)})
    if not hits:
        return None
    reason = (
        "Public write with security terms (" + ", ".join(hits[:8]) + "). "
        "Open risks with a concrete attack path belong in Attention-Matters (private); "
        "the public text only refers to them. Approve only if the text names no weakness."
    )
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    result = decide(event)
    if result:
        sys.stdout.write(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
