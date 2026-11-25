from datetime import date

import pytest

from klarflux.models import Posting
from klarflux.sources import linkedin_alert
from tests import synthetic

DAY = date(2026, 11, 24)


def postings_of(name: str) -> list[Posting]:
    text = synthetic.alert_message(name)["body"]
    assert isinstance(text, str)
    return linkedin_alert.parse(text, source_id="linkedin-alerts", found_on=DAY)


def test_postings_are_extracted_in_order() -> None:
    postings = postings_of("linkedin-alert-1")
    assert [p.title for p in postings] == [
        "Senior Product Manager (w/m/d)",
        "Product Owner Platform",
        "Product Manager & Data (m/w/d)",
    ]
    first = postings[0]
    assert first.employer == "Beispiel Analytics GmbH"
    assert first.location == "Musterstadt (Hybrid)"
    assert first.found_on == DAY
    assert first.source_id == "linkedin-alerts"


def test_posting_key_is_the_canonical_link_without_tracking() -> None:
    first = postings_of("linkedin-alert-1")[0]
    assert first.posting_key == "https://www.linkedin.com/jobs/view/4100000001"
    assert first.url == first.posting_key


def test_missing_location_stays_unknown() -> None:
    third = postings_of("linkedin-alert-1")[2]
    assert third.employer == "Muster Media GmbH"
    assert third.location is None


def test_contact_names_are_not_extracted() -> None:
    dumped = " ".join(str(p.model_dump()) for p in postings_of("linkedin-alert-1"))
    assert "Erika" not in dumped
    assert "Kontakte" not in dumped


def test_message_without_postings_is_rejected() -> None:
    with pytest.raises(linkedin_alert.AlertParseError):
        postings_of("linkedin-no-postings")
