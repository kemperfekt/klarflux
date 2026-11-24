from datetime import date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from klarflux.models import CoarseOutcome, ReviewItem, SourceStatus
from tests.factories import DAY, posting, rule, run, source


def test_valid_records_round_trip_as_iso() -> None:
    dumped = posting(published_on=date(2026, 11, 20)).model_dump(mode="json")
    assert dumped["found_on"] == "2026-11-24"
    assert dumped["published_on"] == "2026-11-20"
    assert dumped["outcome"] == "pending"


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        source(salary=1)


def test_unknown_enum_value_is_rejected() -> None:
    with pytest.raises(ValidationError):
        source(status="archived")


def test_records_are_immutable() -> None:
    record = source()
    with pytest.raises(ValidationError):
        record.status = SourceStatus.PAUSED


def test_identifiers_are_restricted() -> None:
    with pytest.raises(ValidationError):
        source(source_id="Example Alert")


def test_not_supported_source_needs_reason() -> None:
    with pytest.raises(ValidationError):
        source(status="not_supported")
    assert source(status="not_supported", status_reason="No connector yet").status_reason


def test_change_date_not_before_added_date() -> None:
    with pytest.raises(ValidationError):
        rule(changed_on=date(2026, 11, 1))


def test_rule_needs_keywords() -> None:
    with pytest.raises(ValidationError):
        rule(keywords=())


def test_filtered_posting_needs_reason_and_rule() -> None:
    with pytest.raises(ValidationError):
        posting(outcome="filtered")
    with pytest.raises(ValidationError):
        posting(outcome="filtered", reason="Internship")
    filtered = posting(outcome="filtered", rule_ids=("no-internship",), reason="Internship")
    assert filtered.outcome is CoarseOutcome.FILTERED


def test_posting_url_must_be_http() -> None:
    with pytest.raises(ValidationError):
        posting(url="mailto:jobs@example.com")


def test_review_item_only_from_passed_posting() -> None:
    with pytest.raises(ValueError, match="passed"):
        ReviewItem.from_posting(posting(), DAY)
    item = ReviewItem.from_posting(posting(outcome="passed", rule_ids=("remote",)), DAY)
    assert item.handed_over_on == DAY
    assert item.rule_ids == ("remote",)


def test_run_timestamps_must_be_aware_and_ordered() -> None:
    with pytest.raises(ValidationError):
        run(started_at=datetime(2026, 11, 24, 6, 0))
    with pytest.raises(ValidationError):
        run(finished_at=datetime(2026, 11, 24, 5, 0).astimezone())


def test_run_counts_must_be_consistent() -> None:
    with pytest.raises(ValidationError):
        run(postings_found=1, postings_new=2)
    with pytest.raises(ValidationError):
        run(postings_found=3, postings_new=3, postings_passed=2, postings_filtered=2)
    with pytest.raises(ValidationError):
        run(postings_found=1, postings_new=1, postings_filtered=1)
    ok = run(
        postings_found=3,
        postings_new=2,
        postings_passed=1,
        postings_filtered=1,
        filtered_by_rule={"no-internship": 1},
        cost_eur=Decimal("0.0125"),
    )
    assert ok.model_dump(mode="json")["cost_eur"] == "0.0125"


def test_run_rejects_negative_cost() -> None:
    with pytest.raises(ValidationError):
        run(cost_eur=Decimal("-0.01"))
