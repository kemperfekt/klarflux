"""Hold a public GitHub write that may describe a security weakness.

Claude Code runs this script as a PreToolUse hook (see .claude/settings.json).
It reads the planned tool call from stdin. When the call writes text to a
public place (an issue, pull request, comment, review or commit message) and
the text contains words that often describe a weakness with an attack path,
the hook asks the owner before the call runs. Writes to the private
repositories listed in PRIVATE_REPOS pass.

Open risks with a concrete attack path are kept private (Attention-Matters,
docs/security/threat-modeling.md). The hook does not judge the text; it forces
a pause and a human decision. It never prints the text it checked. It asks as
well when a file with the text cannot be read. It sees the text of the call
only, not what a script or a shell variable from elsewhere adds.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

PRIVATE_REPOS = {"attentionmatters-dev/attention-matters"}

SENSITIVE = re.compile(
    r"\b(root|sudo|passwor[dt]|passphrase|private key|ssh|port \d+"
    r"|vulnerab\w*|exploit\w*|cve-\d+|weakness\w*|schwachstelle\w*"
    r"|unauthenticated|exposed|attack path|angriffsweg|age-secret-key-\w+"
    r"|(?:\d{1,3}\.){3}\d{1,3})\b",
    re.IGNORECASE,
)
UNREADABLE = "a file that cannot be checked"
PROGRAM = re.compile(r"(?<![\w.-])(?:gh|git)(?=\s)")
HEREDOC = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*\n)(.*?)(^\s*\3\s*$)", re.DOTALL | re.MULTILINE)
CHANGE_DIR = re.compile(r"(?:^|[\s;&|(])cd\s+(\"[^\"]*\"|'[^']*'|[^\s;&|)]+)")
PRINTED_FILE = re.compile(r"(?:\bcat\s+|(?<!<)<\s*)([^\s<>;&|()\"']+)")
REPO_IN_PATH = re.compile(
    r"(?:https://api\.github\.com)?/?repos/([\w.-]+/[\w.-]+)(?!.*\.\.)", re.IGNORECASE
)
MAX_COMMANDS = 200
GH_TEXT_COMMANDS = {
    "issue": {"create", "new", "comment", "edit", "close", "reopen"},
    "pr": {"create", "new", "comment", "edit", "review", "close", "reopen", "merge"},
    "release": {"create", "new", "edit"},
    "gist": {"create", "new", "edit"},
}
API_FIELDS = ("-f", "-F", "--field", "--raw-field", "--input")
FILE_OPTIONS = ("-F", "--file", "--body-file", "--notes-file")
VALUE_OPTIONS = {"-R", "--repo", "-C", "-c"}
MCP_TEXT_KEYS = (
    "title", "body", "message", "comment", "commit_title", "commit_message", "description",
)  # fmt: skip


def _invocation(text: str, start: int) -> tuple[list[str], int]:
    """Split one command of a shell line into words; return them and its end.

    Knows quotes, escapes and $(...). A quote left open runs to the end of the
    text, so in doubt more is read, not less.
    """
    words: list[str] = []
    word, quote, depth, i = "", "", 0, start
    started = False
    while i < len(text):
        char = text[i]
        if char == "\\" and quote != "'":
            if text[i + 1 : i + 2] != "\n":
                word, started = word + text[i + 1 : i + 2], True
            i += 2
            continue
        if text.startswith("$(", i) and quote != "'":
            depth, word, started, i = depth + 1, word + "$(", True, i + 2
            continue
        if depth and char == ")" and quote != "'":
            depth, word, i = depth - 1, word + char, i + 1
            continue
        if quote:
            if char == quote:
                quote = ""
            else:
                word += char
        elif char in "'\"":
            quote, started = char, True
        elif not depth and char in ";|&\n)":
            break
        elif not depth and char.isspace():
            if started:
                words.append(word)
            word, started = "", False
        else:
            word, started = word + char, True
        i += 1
    if started:
        words.append(word)
    return words, i


def _positionals(words: list[str]) -> list[str]:
    """Return the words after the program that are neither options nor their values."""
    found: list[str] = []
    skip = False
    for word in words[1:]:
        if skip:
            skip = False
        elif word.startswith("-"):
            skip = word in VALUE_OPTIONS
        else:
            found.append(word)
    return found


def _values(words: list[str], options: tuple[str, ...]) -> list[str]:
    """Return the values of options written as `-X v`, `-Xv`, `--opt v` or `--opt=v`."""
    found: list[str] = []
    for i, word in enumerate(words):
        for option in options:
            if word == option:
                found += words[i + 1 : i + 2]
            elif option.startswith("--") and word.startswith(option + "="):
                found.append(word[len(option) + 1 :])
            elif not option.startswith("--") and word.startswith(option):
                found.append(word[len(option) :].removeprefix("="))
    return found


def _is_write(words: list[str]) -> bool:
    names = _positionals(words)
    if words[0] == "git":
        return names[:1] == ["commit"]
    if names[:1] == ["api"]:
        methods = _values(words, ("-X", "--method"))
        if methods:
            return methods[-1].upper() != "GET"
        return bool(_values(words, API_FIELDS))
    return len(names) > 1 and names[1] in GH_TEXT_COMMANDS.get(names[0], set())


def _is_private(words: list[str]) -> bool:
    """Tell whether the command itself names a private repository as its target."""
    if words[0] != "gh":
        return False
    names = _positionals(words)
    if names[:1] == ["api"]:
        targets = [m.group(1) for w in names[1:] if (m := REPO_IN_PATH.match(w))]
    else:
        targets = _values(words, ("-R", "--repo"))
    return bool(targets) and all(t.lower() in PRIVATE_REPOS for t in targets)


def _writes(command: str) -> list[tuple[list[str], int]]:
    """Return every public write in a shell command with its position."""
    found: list[tuple[list[str], int]] = []
    position = count = 0
    while match := PROGRAM.search(command, position):
        count += 1
        if count > MAX_COMMANDS:  # too much to take apart: treat the rest as a write
            return [*found, (["git", "commit"], match.start())]
        words, end = _invocation(command, match.start())
        nested = command.find("$(", match.end(), end)
        position = nested + 2 if nested >= 0 else max(end, match.end())
        if _is_write(words) and not _is_private(words):
            found.append((words, match.start()))
    return found


def _sent_files(words: list[str]) -> list[str]:
    """Return the files a write sends as text."""
    paths = []
    if words[0] == "gh" and _positionals(words)[:1] == ["api"]:
        fields = _values(words, ("-F", "--field"))
        paths += [f.split("=@", 1)[1] for f in fields if "=@" in f]
        paths += _values(words, ("--input",))
    else:
        paths += _values(words, FILE_OPTIONS)
    return [p for p in paths if p and p != "-"]


def _read(path: str, command: str, before: str, cwd: str) -> str:
    """Read a file as the shell would find it after the `cd` commands before it."""
    folder = Path(cwd)
    for target in CHANGE_DIR.findall(before):
        folder /= Path(target.strip("'\"")).expanduser()
    try:
        return (folder / Path(path).expanduser()).read_text(encoding="utf-8", errors="ignore")
    except (OSError, RuntimeError):
        # A file the same command creates is not there yet; its text is in the command.
        return "" if command.count(path) > 1 else UNREADABLE


def _bash_texts(command: str, cwd: str) -> list[str] | None:
    # The text of a heredoc is not a command, unless a shell reads it.
    def drop(match: re.Match[str]) -> str:
        line = command[command.rfind("\n", 0, match.start()) + 1 : match.start()]
        keep = re.search(r"\b(?:ba|z|da)?sh\b[^|;&]*$", line)
        return match.group(0) if keep else match.group(1) + match.group(5)

    commands = HEREDOC.sub(drop, command)
    writes = _writes(commands)
    if not writes:
        return None
    texts = [command]
    for words, start in writes:
        paths = _sent_files(words)
        texts += [_read(p, command, commands[:start], cwd) for p in paths]
    for match in PRINTED_FILE.finditer(commands):
        text = _read(match.group(1), command, commands[: match.start()], cwd)
        texts.append("" if text == UNREADABLE else text)
    return texts


def public_text(tool_name: str, tool_input: dict[str, Any], cwd: str = ".") -> list[str] | None:
    """Return the texts a call would publish, or None if it publishes nothing."""
    if tool_name == "Bash":
        return _bash_texts(str(tool_input.get("command", "")), cwd)
    if tool_name.startswith("mcp__github__"):
        owner = str(tool_input.get("owner", ""))
        repo = str(tool_input.get("repo", ""))
        if f"{owner}/{repo}".lower() in PRIVATE_REPOS:
            return None
        texts = [str(tool_input[k]) for k in MCP_TEXT_KEYS if k in tool_input]
        return texts or None
    return None


def decide(event: dict[str, Any]) -> dict[str, Any] | None:
    cwd = str(event.get("cwd") or ".")
    texts = public_text(str(event.get("tool_name", "")), event.get("tool_input") or {}, cwd)
    if not texts:
        return None
    hits = sorted({m.group(0).lower() for t in texts for m in SENSITIVE.finditer(t)})
    if UNREADABLE in texts:
        hits.insert(0, UNREADABLE)
    if not hits:
        return None
    reason = (
        "Public write with security terms or unchecked text (" + ", ".join(hits[:8]) + "). "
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
