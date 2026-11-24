import pytest

from tools.check_pr_title import is_valid


@pytest.mark.parametrize(
    "title",
    ["feat: read job alerts", "fix(sources): handle pagination", "ci!: require new check"],
)
def test_accepts_conventional_titles(title: str) -> None:
    assert is_valid(title)


@pytest.mark.parametrize("title", ["Add feature", "feat:missing space", "Feat: capitalised type"])
def test_rejects_other_titles(title: str) -> None:
    assert not is_valid(title)
