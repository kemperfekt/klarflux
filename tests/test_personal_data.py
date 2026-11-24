from tools.check_personal_data import build_pattern, find_matches


def test_finds_term_case_insensitively() -> None:
    pattern = build_pattern(["Jane Example"])
    assert find_matches("first line\nwritten by jane example\n", pattern) == [2]


def test_ignores_term_inside_a_longer_word() -> None:
    pattern = build_pattern(["Example"])
    assert find_matches("see examples and counterexample", pattern) == []


def test_matches_multiple_terms() -> None:
    pattern = build_pattern(["Acme", "Jane"])
    assert find_matches("Acme\nnothing\nJane", pattern) == [1, 3]
