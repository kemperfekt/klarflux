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
    assert result.failed == {"linkedin-alerts": "empty-body"}


def test_source_with_a_bad_message_and_postings_from_others_has_not_failed() -> None:
    result = extract(synthetic.alert_files())
    assert result.errors["no_postings"] == 1
    assert result.failed == {}


def test_folder_id_validation() -> None:
    import pytest

    from klarflux.google_drive import validate_folder_id

    assert validate_folder_id("1AbCdEfGhIjK_lmn-OPQ") == "1AbCdEfGhIjK_lmn-OPQ"
    for bad in ("", "abc", "1B7E' or 'x'='x"):
        with pytest.raises(ValueError):
            validate_folder_id(bad)


# Alerts and alert findings (#195)


def test_every_message_records_its_alert_and_findings() -> None:
    result = extract(synthetic.alert_files())
    assert sorted(result.alerts) == ["1000000001", "1000000002"]
    first = result.alerts["1000000001"]
    assert (first.source_id, first.first_seen_on.isoformat()) == ("linkedin-alerts", "2026-11-24")
    assert len(result.findings) == 5


def test_a_posting_from_two_alerts_keeps_both_findings() -> None:
    result = extract(synthetic.alert_files())
    platform = "https://www.linkedin.com/jobs/view/4100000002"
    assert sorted(f.alert_id for f in result.findings if f.posting_key == platform) == [
        "1000000001",
        "1000000002",
    ]


def test_a_repeated_message_adds_no_finding_and_keeps_the_earliest_date() -> None:
    record = synthetic.alert_message("linkedin-alert-1")
    later = record | {"message_id": "m-0009", "received_at": "2026-11-28T06:58:46.000Z"}
    result = extract([json.dumps(later).encode(), json.dumps(record).encode()])
    assert len(result.findings) == 3
    assert {f.first_found_on.isoformat() for f in result.findings} == {"2026-11-24"}
    assert result.alerts["1000000001"].first_seen_on.isoformat() == "2026-11-24"


def test_message_without_alert_id_keeps_its_postings_and_is_counted() -> None:
    record = synthetic.alert_message("linkedin-alert-1")
    record["body"] = record["body"].replace("_ssid_1000000001", "")
    result = extract([json.dumps(record).encode()])
    assert len(result.postings) == 3
    assert result.findings == []
    assert dict(result.errors) == {"alert_id_missing": 1}
    assert result.failed == {}


def test_alerts_are_read_for_linkedin_only() -> None:
    record = synthetic.ba_alert_message("ba-jobsuche-alert-1")
    result = extract([json.dumps(record).encode()])
    assert result.postings
    assert result.alerts == {}
    assert "alert_id_missing" not in result.errors
