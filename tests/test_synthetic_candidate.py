"""The synthetic candidate's fixtures are valid, consistent and cover the agreed cases."""

from klarflux.models import CoarseOutcome, Posting, RuleMatch, RuleStatus, RuleStrength, RuleTarget
from klarflux.models import SourceStatus as Status
from tests import synthetic


def test_all_fixtures_validate() -> None:
    assert len(synthetic.sources()) >= 3
    assert synthetic.rules()
    assert len(synthetic.expected_postings()) == 10
    assert synthetic.findings()


def test_fixtures_load_into_storage() -> None:
    store = synthetic.storage()
    assert len(store.active_sources()) == 3
    assert "fintech" not in {r.rule_id for r in store.active_rules()}
    assert len(store.known_posting_keys()) == 10


def test_sources_cover_types_and_unsupported() -> None:
    sources = synthetic.sources()
    assert len({s.type for s in sources}) >= 3
    assert any(s.status is Status.NOT_SUPPORTED and s.status_reason for s in sources)


def test_rules_cover_agreed_kinds() -> None:
    kinds = {(r.strength, r.match, r.status) for r in synthetic.rules()}
    assert (RuleStrength.MUST_HAVE, RuleMatch.INCLUDE, RuleStatus.ACTIVE) in kinds
    assert (RuleStrength.MUST_HAVE, RuleMatch.EXCLUDE, RuleStatus.ACTIVE) in kinds
    assert any(s is RuleStrength.NICE_TO_HAVE and st is RuleStatus.ACTIVE for s, _, st in kinds)
    assert any(st is RuleStatus.PROPOSED for _, _, st in kinds)


def test_findings_reference_active_sources() -> None:
    active = {s.source_id for s in synthetic.sources() if s.status is Status.ACTIVE}
    assert {f.posting.source_id for f in synthetic.findings()} <= active


def test_deduplication_case() -> None:
    findings = synthetic.findings()
    keys = [f.posting.posting_key for f in findings]
    duplicates = {k for k in keys if keys.count(k) > 1}
    assert len(duplicates) == 1
    first: dict[str, Posting] = {}
    for f in sorted(findings, key=lambda f: f.posting.found_on):
        first.setdefault(f.posting.posting_key, f.posting)
    expected = {p.posting_key: p for p in synthetic.expected_postings()}
    assert set(expected) == set(keys)
    for key, posting in expected.items():
        assert posting.source_id == first[key].source_id
        assert posting.found_on == first[key].found_on


def test_expected_outcomes_cover_agreed_cases() -> None:
    nice = {r.rule_id for r in synthetic.rules() if r.strength is RuleStrength.NICE_TO_HAVE}
    postings = synthetic.expected_postings()
    passed = [p for p in postings if p.outcome is CoarseOutcome.PASSED]
    assert any(p.outcome is CoarseOutcome.FILTERED for p in postings)
    assert any(set(p.rule_ids) & nice for p in passed)
    assert any(p.location is None for p in passed)
    assert all(p.outcome is not CoarseOutcome.PENDING for p in postings)


def test_expected_outcomes_are_consistent_with_rules() -> None:
    """Sanity check of the fixtures with naive substring matching.

    This is not the coarse qualification logic; it only guards the fixtures
    against contradictions. The fixtures avoid borderline matches.
    """
    rules = [r for r in synthetic.rules() if r.status is RuleStatus.ACTIVE]
    texts = {f.posting.posting_key: f.text for f in synthetic.findings()}
    for posting in synthetic.expected_postings():
        fields = {
            RuleTarget.TITLE: posting.title,
            RuleTarget.TEXT: texts[posting.posting_key],
            RuleTarget.LOCATION: posting.location,
        }
        matched: set[str] = set()
        violated: set[str] = set()
        for rule in rules:
            value = fields[rule.target]
            if value is None:
                continue
            hit = any(k.lower() in value.lower() for k in rule.keywords)
            if rule.strength is RuleStrength.NICE_TO_HAVE:
                if hit == (rule.match is RuleMatch.INCLUDE):
                    matched.add(rule.rule_id)
            elif hit != (rule.match is RuleMatch.INCLUDE):
                violated.add(rule.rule_id)
        if violated:
            assert posting.outcome is CoarseOutcome.FILTERED, posting.posting_key
            assert set(posting.rule_ids) == violated, posting.posting_key
        else:
            assert posting.outcome is CoarseOutcome.PASSED, posting.posting_key
            assert set(posting.rule_ids) == matched, posting.posting_key
