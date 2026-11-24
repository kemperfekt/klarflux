from tools.check_commit_hygiene import (
    FIELD_SEPARATOR,
    RECORD_SEPARATOR,
    Commit,
    parse_log,
    violations,
)

NOREPLY = "1+example@users.noreply.github.com"


def make_commit(message: str, author: str = NOREPLY, committer: str = NOREPLY) -> Commit:
    return Commit("abc123", author, committer, message)


def test_clean_commit_has_no_violations() -> None:
    assert violations(make_commit("feat: add source register\n\nRefs #2")) == []


def test_web_merge_committer_is_allowed() -> None:
    assert violations(make_commit("ci: baseline (#37)", committer="noreply@github.com")) == []


def test_co_author_trailer_is_rejected() -> None:
    commit = make_commit("fix: x\n\nCo-authored-by: Someone <someone@example.com>")
    assert "co-author trailer" in violations(commit)


def test_bot_co_author_is_allowed() -> None:
    bot = "dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>"
    message = f"chore: bump uv\n\nCo-authored-by: {bot}"
    assert violations(make_commit(message)) == []


def test_generated_with_footer_is_rejected() -> None:
    assert "generated-with footer" in violations(make_commit("docs: y\n\nGenerated with Tool"))


def test_generated_with_inside_a_sentence_is_allowed() -> None:
    assert violations(make_commit("docs: describe files generated with uv")) == []


def test_session_link_is_rejected() -> None:
    commit = make_commit("docs: z\n\nClaude-Session: https://claude.ai/code/session_1")
    assert "session link" in violations(commit)


def test_personal_author_email_is_rejected() -> None:
    commit = make_commit("docs: z", author="person@example.com")
    assert violations(commit) == ["non-anonymous author e-mail"]


def test_parse_log_reads_multiple_records() -> None:
    record = FIELD_SEPARATOR.join(["sha1", NOREPLY, NOREPLY, "msg one\n\nbody"])
    other = FIELD_SEPARATOR.join(["sha2", NOREPLY, NOREPLY, "msg two"])
    output = f"{record}{RECORD_SEPARATOR}\n{other}{RECORD_SEPARATOR}\n"
    commits = parse_log(output)
    assert [c.sha for c in commits] == ["sha1", "sha2"]
    assert commits[0].message == "msg one\n\nbody"
