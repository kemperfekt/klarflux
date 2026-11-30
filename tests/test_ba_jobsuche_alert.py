"""Alert e-mails of the BA job search (#164). Synthetic data only (ADR-0011)."""

import json
from datetime import date

import pytest

from klarflux.alerts import extract
from klarflux.models import Posting
from klarflux.sources import ba_jobsuche_alert
from tests import synthetic

DAY = date(2026, 11, 30)


def postings_of(name: str) -> list[Posting]:
    text = synthetic.ba_alert_message(name)["body"]
    assert isinstance(text, str)
    return ba_jobsuche_alert.parse(text, source_id="ba-jobsuche-alerts", found_on=DAY)


def test_postings_are_extracted_in_order() -> None:
    postings = postings_of("ba-jobsuche-alert-1")
    assert [(p.title, p.employer, p.location) for p in postings] == [
        ("Rollout Manager Software (m/w/d)", "Beispiel Software GmbH", "Musterstadt"),
        (
            "Implementierungsberater ERP-freie Branchensoftware (w/m/d)",
            "Muster Systems AG & Co. KG",
            "Beispielheim am Rhein",
        ),
        ("Projektleiter Softwareeinführung", "Beispiel Logistik SE", "Musterstadt"),
    ]
    assert {p.source_id for p in postings} == {"ba-jobsuche-alerts"}
    assert {p.found_on for p in postings} == {DAY}


def test_posting_key_is_the_canonical_job_detail_link() -> None:
    first = postings_of("ba-jobsuche-alert-1")[0]
    assert (
        first.posting_key == "https://www.arbeitsagentur.de/jobsuche/jobdetail/10001-1000000001-S"
    )
    assert first.url == first.posting_key


def test_the_button_link_does_not_create_a_second_posting() -> None:
    assert len(postings_of("ba-jobsuche-alert-1")) == 3


def test_message_without_postings_is_rejected() -> None:
    with pytest.raises(ba_jobsuche_alert.AlertParseError):
        postings_of("ba-jobsuche-no-postings")


def test_the_buffer_dispatches_by_sender() -> None:
    files = [
        json.dumps(synthetic.ba_alert_message(name)).encode()
        for name in ("ba-jobsuche-alert-1", "ba-jobsuche-no-postings")
    ] + [json.dumps(synthetic.alert_message("linkedin-alert-1")).encode()]
    result = extract(files)
    sources = {p.source_id for p in result.postings}
    assert sources == {"ba-jobsuche-alerts", "linkedin-alerts"}
    assert result.errors["no_postings"] == 1
    assert result.unsupported == 0
