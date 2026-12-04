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


# Alert ID and label (#195)

JOB = "https://www.linkedin.com/comm/jobs/view/{job}/?trackingId=dGVzdA%3D%3D{tail}"


def message(*parts: str, links: tuple[str, ...] = ()) -> str:
    texts = "".join(f"<p>{part}</p>" for part in parts)
    anchors = "".join(f'<a href="{link}">Job title</a><p>Firma · Ort</p>' for link in links)
    return f"<html><body>{texts}{anchors}</body></html>"


def test_digest_names_its_alert_with_the_ssid_form() -> None:
    alert_id, label = linkedin_alert.alert_of(synthetic.alert_message("linkedin-alert-1")["body"])
    assert alert_id == "1000000001"
    assert label == "Product Manager in Musterstadt und Umgebung"


def test_digest_names_its_alert_with_the_saved_search_form() -> None:
    alert_id, label = linkedin_alert.alert_of(synthetic.alert_message("linkedin-alert-2")["body"])
    assert alert_id == "1000000002"
    assert label == "Product Owner in Musterstadt und Umgebung"


def test_confirmation_names_its_alert_and_place() -> None:
    html = message(
        "Ihre Jobbenachrichtigung wurde erstellt:",
        "Senior Roles In Testing",
        "in",
        "Musterstadt, Musterland",
        ".",
        links=(JOB.format(job="4100000009", tail="&amp;savedSearchId=1000000003"),),
    )
    assert linkedin_alert.alert_of(html) == (
        "1000000003",
        "Senior Roles In Testing in Musterstadt, Musterland",
    )


def test_long_label_keeps_the_place() -> None:
    html = message(
        "Ihre Jobbenachrichtigung wurde erstellt:",
        "Very long search text " * 20,
        "in",
        "Musterstadt",
        links=(JOB.format(job="4100000009", tail="&amp;savedSearchId=1000000003"),),
    )
    _, label = linkedin_alert.alert_of(html)
    assert label is not None
    assert len(label) <= 200
    assert label.endswith("… in Musterstadt")


def test_links_without_an_alert_id_name_no_alert() -> None:
    html = message("Ihre Jobbenachrichtigung für", "Tester", links=(JOB.format(job="1", tail=""),))
    assert linkedin_alert.alert_of(html) == (None, "Tester")


def test_links_with_several_alert_ids_name_no_alert() -> None:
    links = (
        JOB.format(job="1", tail="&amp;savedSearchId=1000000003"),
        JOB.format(job="2", tail="&amp;savedSearchId=1000000004"),
    )
    assert linkedin_alert.alert_of(message(links=links)) == (None, None)


def test_alert_ids_outside_job_links_are_ignored() -> None:
    html = message(
        links=(
            JOB.format(job="1", tail="&amp;savedSearchId=1000000003"),
            "https://www.linkedin.com/comm/jobs/alerts?savedSearchId=1000000099",
        )
    )
    assert linkedin_alert.alert_of(html)[0] == "1000000003"
