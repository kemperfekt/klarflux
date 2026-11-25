import json

from klarflux.alerts import extract, sender_address
from tests import synthetic


def test_sender_address_is_normalised() -> None:
    assert (
        sender_address("LinkedIn <JobAlerts-NoReply@LinkedIn.com>")
        == "jobalerts-noreply@linkedin.com"
    )
    assert sender_address(None) == ""


def test_extraction_counts_and_merges_duplicates() -> None:
    result = extract(synthetic.alert_files())
    assert result.files == 4
    assert len(result.postings) == 4
    assert result.duplicates == 1
    assert result.unsupported == 1
    assert dict(result.errors) == {"no_postings": 1}


def test_duplicate_keeps_the_earliest_finding() -> None:
    result = extract(reversed(synthetic.alert_files()))
    platform = next(p for p in result.postings if p.title == "Product Owner Platform")
    assert platform.found_on.isoformat() == "2026-11-24"


def test_invalid_records_are_counted_not_fatal() -> None:
    files = [b"not json", json.dumps({"message_id": "x"}).encode(), *synthetic.alert_files()]
    result = extract(files)
    assert result.errors["invalid_record"] == 2
    assert len(result.postings) == 4


def test_message_without_body_is_an_error() -> None:
    record = synthetic.alert_message("linkedin-alert-1") | {"body": None}
    result = extract([json.dumps(record).encode()])
    assert dict(result.errors) == {"empty_body": 1}
