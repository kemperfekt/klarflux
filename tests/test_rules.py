import pytest

from klarflux.models import CoarseOutcome
from klarflux.rules import contains, qualify
from tests.factories import posting, rule


@pytest.mark.parametrize(
    ("text", "keyword", "expected"),
    [
        ("Team Lead Product", "Lead", True),
        ("Leadership Program", "Lead", False),
        ("Werkstudent/in Produkt", "werkstudent", True),
        ("Head  of Product", "Head of", True),
        ("Headless CMS Officer", "Head of", False),
        ("Mitarbeiter Büro", "büro", True),
        ("Bürokaufmann", "Büro", False),
        ("Senior-Manager", "Senior", True),
        ("C++ Developer", "C++", True),
        ("Product Manager", "  ", False),
    ],
)
def test_keywords_match_whole_words_case_insensitively(
    text: str, keyword: str, expected: bool
) -> None:
    assert contains(text, keyword) is expected


def test_exclude_rule_filters_with_reason() -> None:
    result = qualify(posting(title="Internship Product"), [rule()])
    assert result.outcome is CoarseOutcome.FILTERED
    assert result.rule_ids == ("no-internship",)
    assert result.reason == "No internships"


def test_exclude_rule_passes_when_keyword_is_absent() -> None:
    result = qualify(posting(title="Product Manager"), [rule()])
    assert result.outcome is CoarseOutcome.PASSED
    assert result.rule_ids == ()


def test_include_rule_filters_when_known_value_misses_all_keywords() -> None:
    remote_or_city = rule(
        rule_id="location-fit",
        target="location",
        match="include",
        keywords=("Remote", "Musterstadt"),
        statement="Remote or Musterstadt only",
    )
    assert qualify(posting(location="Beispielburg"), [remote_or_city]).outcome is (
        CoarseOutcome.FILTERED
    )
    assert qualify(posting(location="Musterstadt (Hybrid)"), [remote_or_city]).outcome is (
        CoarseOutcome.PASSED
    )


def test_unknown_values_never_filter() -> None:
    location_rule = rule(target="location", match="include", keywords=("Remote",))
    text_rule = rule(rule_id="no-sales", target="text", keywords=("Product",))
    result = qualify(posting(location=None), [location_rule, text_rule])
    assert result.outcome is CoarseOutcome.PASSED


def test_nice_to_have_rules_never_filter_but_are_recorded() -> None:
    preference = rule(
        rule_id="likes-data",
        strength="nice_to_have",
        match="include",
        keywords=("Data",),
        statement="Data topics preferred",
    )
    unmatched = rule(rule_id="likes-ai", strength="nice_to_have", keywords=("AI",))
    result = qualify(posting(title="Product Manager Data"), [preference, unmatched])
    assert result.outcome is CoarseOutcome.PASSED
    assert result.rule_ids == ("likes-data",)


def test_all_filtering_rules_are_named() -> None:
    junior = rule(rule_id="no-junior", keywords=("Junior",), statement="No junior roles")
    result = qualify(posting(title="Junior Internship"), [rule(), junior])
    assert result.rule_ids == ("no-internship", "no-junior")
    assert result.reason == "No internships; No junior roles"
