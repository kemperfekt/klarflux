import pytest

from tools.check_action_pins import violations

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"


def test_accepts_sha_with_version_comment() -> None:
    assert violations(f"      - uses: actions/checkout@{SHA} # v7.0.1\n") == []


def test_ignores_local_and_docker_actions() -> None:
    text = "    - uses: ./.github/actions/setup\n    - uses: docker://alpine:3\n"
    assert violations(text) == []


def test_rejects_tag_reference() -> None:
    assert violations("      - uses: actions/checkout@v7\n") == [
        "line 1: actions/checkout@v7 is not pinned to a full commit SHA"
    ]


def test_rejects_short_sha() -> None:
    assert violations("    uses: actions/checkout@3d3c42e # v7.0.1\n")


def test_rejects_sha_without_version_comment() -> None:
    assert violations(f"      - uses: actions/checkout@{SHA}\n") == [
        f"line 1: actions/checkout@{SHA} has no version comment"
    ]


@pytest.mark.parametrize(
    "line",
    [
        '- "uses": actions/checkout@v7',
        "- 'uses': actions/checkout@v7",
        "- uses : actions/checkout@v7",
        '"uses" : actions/checkout@v7',
        "-   uses: actions/checkout@v7",
        "- {uses: actions/checkout@v7}",
        '- {name: Check out, "uses" : actions/checkout@v7}',
        "- uses: >-",
        "- uses:",
        "- uses: actions/checkout@v7 trailing",
    ],
)
def test_rejects_every_way_to_write_an_unpinned_action(line: str) -> None:
    assert violations(f"      {line}\n")


def test_accepts_a_pinned_action_with_quoted_key() -> None:
    assert violations(f'  - "uses" : actions/checkout@{SHA} # v7.0.1\n') == []


def test_ignores_other_text_with_the_word() -> None:
    text = "  # uses: actions/checkout@v7\n  run: echo uses: nothing\n  uses_cache: no\n"
    assert violations(text) == []
