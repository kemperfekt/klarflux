import pytest

from klarflux.models import Alert, AlertFinding, ReviewItem
from klarflux.storage import InMemoryStorage, Storage, StorageError
from tests.factories import DAY, posting, rule, run, source


def test_in_memory_storage_satisfies_interface() -> None:
    storage: Storage = InMemoryStorage()
    assert storage.active_sources() == []


def test_only_active_sources_and_rules_are_returned() -> None:
    storage = InMemoryStorage(
        sources=[source(), source(source_id="paused", status="paused")],
        rules=[rule(), rule(rule_id="draft", status="proposed")],
    )
    assert [s.source_id for s in storage.active_sources()] == ["example-alert"]
    assert [r.rule_id for r in storage.active_rules()] == ["no-internship"]


def test_known_keys_include_filtered_postings() -> None:
    storage = InMemoryStorage()
    filtered = posting(outcome="filtered", rule_ids=("no-internship",), reason="Internship")
    storage.append_postings([filtered])
    assert storage.known_posting_keys() == {filtered.posting_key}


def test_known_posting_is_rejected() -> None:
    storage = InMemoryStorage()
    storage.append_postings([posting()])
    with pytest.raises(StorageError):
        storage.append_postings([posting()])


def test_duplicates_in_one_write_are_rejected() -> None:
    storage = InMemoryStorage()
    with pytest.raises(StorageError):
        storage.append_postings([posting(), posting()])
    assert storage.postings == []


def test_hand_over_requires_stored_passed_posting() -> None:
    storage = InMemoryStorage()
    passed = posting(outcome="passed")
    item = ReviewItem.from_posting(passed, DAY)
    with pytest.raises(StorageError):
        storage.hand_over([item])
    storage.append_postings([passed])
    storage.hand_over([item])
    assert storage.review_queue == [item]
    with pytest.raises(StorageError):
        storage.hand_over([item])


def test_run_id_is_unique() -> None:
    storage = InMemoryStorage()
    storage.append_run(run())
    with pytest.raises(StorageError):
        storage.append_run(run())


def test_alerts_and_findings_are_stored_at_most_once() -> None:
    store = InMemoryStorage()
    alert = Alert(alert_id="1000000001", source_id="linkedin-alerts", first_seen_on=DAY)
    finding = AlertFinding(
        posting_key=posting().posting_key, alert_id="1000000001", first_found_on=DAY
    )
    store.append_alerts([alert])
    store.append_alert_findings([finding])
    with pytest.raises(StorageError):
        store.append_alerts([alert])
    with pytest.raises(StorageError):
        store.append_alert_findings([finding])
    assert store.alert_ids() == {"1000000001"}
    assert store.alert_finding_pairs() == {(posting().posting_key, "1000000001")}
