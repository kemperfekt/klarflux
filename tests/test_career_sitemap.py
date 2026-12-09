"""Career sitemaps as a source (#104). Synthetic sitemaps and pages only (ADR-0011)."""

from __future__ import annotations

import json
from datetime import date

import pytest

from klarflux.career_sitemap import (
    NOTICE_BLOCKED,
    NOTICE_CAP,
    NOTICE_FAILED,
    NOTICE_PAGES_FAILED,
    TextReader,
    canonical,
    collect,
    parse_page,
    parse_sitemap,
    posting_text,
    run_step,
    slug_words,
)
from klarflux.fetching import USER_AGENT, FetchError, UrlFetcher
from klarflux.models import (
    Rule,
    RuleMatch,
    RuleOrigin,
    RuleStatus,
    RuleStrength,
    RuleTarget,
    Source,
    SourceStatus,
    SourceType,
)
from klarflux.storage import InMemoryStorage

TODAY = date(2026, 11, 28)
HOST = "https://careers.example.com"
SITEMAP = f"{HOST}/sitemap/jobs.xml"


class FakeFetcher:
    def __init__(self, responses: dict[str, bytes | FetchError]) -> None:
        self.responses = responses
        self.requested: list[str] = []

    def get(self, url: str) -> bytes:
        self.requested.append(url)
        response = self.responses.get(url, FetchError("not found", 404))
        if isinstance(response, FetchError):
            raise response
        return response


def urlset(*paths: str) -> bytes:
    entries = "".join(
        f"<url><loc>{HOST}{p}</loc><lastmod>2026-11-27</lastmod></url>" for p in paths
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>'
    ).encode()


def page(title: str, location: str | None = "Freiburg") -> bytes:
    description = f"{title} ✓ Standort: {location}" if location else title
    return (
        f'<html><head><title>{title}</title><meta property="og:title" content="{title}">'
        f'<meta name="description" content="{description}"></head>'
        f"<body><h1>{title}</h1><p>Synthetic posting text.</p></body></html>"
    ).encode()


def source(**overrides: object) -> Source:
    values: dict[str, object] = {
        "source_id": "example-careers",
        "type": SourceType.CAREER_SITEMAP,
        "address": SITEMAP,
        "name": "Example Corp",
        "status": SourceStatus.ACTIVE,
        "added_on": TODAY,
        "changed_on": TODAY,
        "full_text": True,
    }
    return Source.model_validate(values | overrides)


def responses(**extra: bytes | FetchError) -> dict[str, bytes | FetchError]:
    base: dict[str, bytes | FetchError] = {
        f"{HOST}/robots.txt": b"User-agent: *\nDisallow: /cps/\n",
        SITEMAP: urlset("/job/a-1", "/job/b-2", "/cps/hidden", "/job/a-1?utm=x"),
        f"{HOST}/job/a-1": page("Product Owner (m/w/d)"),
        f"{HOST}/job/b-2": page("Solutions Engineer", location=None),
    }
    return base | extra


def test_new_postings_are_fetched_once_with_title_location_and_employer() -> None:
    fetcher = FakeFetcher(responses())
    step = collect([source()], set(), fetcher, TODAY)
    assert [p.title for p in step.postings] == ["Product Owner (m/w/d)", "Solutions Engineer"]
    first = step.postings[0]
    assert first.employer == "Example Corp"
    assert first.location == "Freiburg"
    assert first.posting_key == f"{HOST}/job/a-1"
    assert step.postings[1].location is None
    assert step.pages_fetched == 2
    assert f"{HOST}/cps/hidden" not in fetcher.requested
    assert not step.errors


def test_known_postings_are_not_fetched_again() -> None:
    fetcher = FakeFetcher(responses())
    step = collect([source()], {f"{HOST}/job/a-1"}, fetcher, TODAY)
    assert [p.posting_key for p in step.postings] == [f"{HOST}/job/b-2"]
    assert f"{HOST}/job/a-1" not in fetcher.requested


def test_cap_spreads_a_large_first_load() -> None:
    step = collect([source()], set(), FakeFetcher(responses()), TODAY, max_pages=1)
    assert len(step.postings) == 1
    assert step.pending == 1
    assert step.notices == [NOTICE_CAP]


def test_sitemap_blocked_by_robots_is_skipped() -> None:
    blocked = responses(**{f"{HOST}/robots.txt": b"User-agent: *\nDisallow: /\n"})
    fetcher = FakeFetcher(blocked)
    step = collect([source()], set(), fetcher, TODAY)
    assert step.postings == []
    assert step.notices == [NOTICE_BLOCKED]
    assert fetcher.requested == [f"{HOST}/robots.txt"]
    sid = source().source_id
    assert (step.attempted, step.failed) == ({sid}, {sid: "sitemap-blocked"})


def test_missing_robots_allows_and_failing_robots_blocks() -> None:
    missing = responses()
    del missing[f"{HOST}/robots.txt"]
    assert len(collect([source()], set(), FakeFetcher(missing), TODAY).postings) == 2
    failing = responses(**{f"{HOST}/robots.txt": FetchError("down", 503)})
    assert collect([source()], set(), FakeFetcher(failing), TODAY).notices == [NOTICE_BLOCKED]


def test_unreadable_sitemap_and_pages_give_notices() -> None:
    broken = responses(**{SITEMAP: b"<urlset><url>"})
    failed = collect([source()], set(), FakeFetcher(broken), TODAY)
    assert failed.notices == [NOTICE_FAILED]
    assert failed.failed == {source().source_id: "sitemap-unreadable"}
    no_page = responses(**{f"{HOST}/job/b-2": FetchError("gone", 410)})
    step = collect([source()], set(), FakeFetcher(no_page), TODAY)
    assert len(step.postings) == 1
    assert step.errors["posting-page-unreadable"] == 1
    assert step.notices == [NOTICE_PAGES_FAILED]
    assert step.failed == {}


def test_sitemap_index_is_followed_on_the_same_host_only() -> None:
    index = (
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"<sitemap><loc>{HOST}/sitemap/part.xml</loc></sitemap>"
        "<sitemap><loc>https://elsewhere.example.org/sitemap.xml</loc></sitemap>"
        "</sitemapindex>"
    ).encode()
    fetcher = FakeFetcher(
        responses(**{SITEMAP: index, f"{HOST}/sitemap/part.xml": urlset("/job/a-1")})
    )
    step = collect([source()], set(), fetcher, TODAY)
    assert [p.posting_key for p in step.postings] == [f"{HOST}/job/a-1"]
    assert "https://elsewhere.example.org/sitemap.xml" not in fetcher.requested


def test_declarations_in_sitemaps_are_refused() -> None:
    hostile = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "a">]><urlset></urlset>'
    with pytest.raises(ValueError):
        parse_sitemap(hostile)


def test_page_without_title_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_page("<html><body><p>nothing</p></body></html>")


def test_canonical_drops_tracking_and_fragment() -> None:
    assert canonical("https://Careers.Example.com/job/a-1?utm=x#top") == f"{HOST}/job/a-1"
    assert canonical(f"{HOST}/job/a-1?utm_source=x&gclid=1&fbclid=2") == f"{HOST}/job/a-1"


def test_canonical_keeps_parameters_that_identify_a_posting() -> None:
    first = canonical(f"{HOST}/?id=262687")
    second = canonical(f"{HOST}/?id=fefb72")
    assert first == f"{HOST}/?id=262687"
    assert first != second
    assert canonical(f"{HOST}/?lang=de&id=1&utm_medium=mail") == f"{HOST}/?id=1&lang=de"


def test_postings_identified_by_a_parameter_are_all_stored() -> None:
    fetcher = FakeFetcher(
        responses(
            **{
                SITEMAP: urlset("/?id=262687", "/?id=fefb72"),
                f"{HOST}/?id=262687": page("Analyst"),
                f"{HOST}/?id=fefb72": page("Consultant"),
            }
        )
    )
    step = collect([source()], set(), fetcher, TODAY)
    assert [p.title for p in step.postings] == ["Analyst", "Consultant"]


def test_run_step_reads_active_sitemaps_from_the_register() -> None:
    storage = InMemoryStorage(sources=[source(), source(source_id="paused", status="paused")])
    step = run_step(storage, TODAY, {"KLARFLUX_SITEMAP_MAX_PAGES": "5"}, FakeFetcher(responses()))
    assert step.sources == 1
    assert len(step.postings) == 2


def test_url_fetcher_refuses_plain_http_and_spaces_requests() -> None:
    pauses: list[float] = []
    fetcher = UrlFetcher(delay_seconds=0.5, sleep=pauses.append)
    with pytest.raises(FetchError):
        fetcher.get("http://careers.example.com/")
    assert pauses == []
    assert "Klarflux" in USER_AGENT


# Career sitemaps for any employer (#113)


def rule(keywords: tuple[str, ...], **overrides: object) -> Rule:
    values: dict[str, object] = {
        "rule_id": "no-internships",
        "strength": RuleStrength.MUST_HAVE,
        "target": RuleTarget.TITLE,
        "match": RuleMatch.EXCLUDE,
        "keywords": keywords,
        "statement": "Internships never fit.",
        "status": RuleStatus.ACTIVE,
        "origin": RuleOrigin.CHAT,
        "added_on": TODAY,
        "changed_on": TODAY,
    }
    return Rule.model_validate(values | overrides)


def test_path_pattern_selects_postings_among_website_pages() -> None:
    fetcher = FakeFetcher(
        responses(
            **{
                SITEMAP: urlset("/about", "/jobs/analyst-1", "/jobs/", "/news/jobs-fair"),
                f"{HOST}/jobs/analyst-1": page("Analyst"),
            }
        )
    )
    step = collect([source(path_pattern="/jobs/?*")], set(), fetcher, TODAY)
    assert [p.posting_key for p in step.postings] == [f"{HOST}/jobs/analyst-1"]
    assert f"{HOST}/about" not in fetcher.requested
    assert f"{HOST}/news/jobs-fair" not in fetcher.requested


def test_without_path_pattern_every_entry_counts() -> None:
    fetcher = FakeFetcher(
        responses(
            **{
                SITEMAP: urlset("/a", "/b"),
                f"{HOST}/a": page("Analyst"),
                f"{HOST}/b": page("Consultant"),
            }
        )
    )
    assert len(collect([source()], set(), fetcher, TODAY).postings) == 2


def test_excluded_addresses_are_skipped_before_fetching() -> None:
    fetcher = FakeFetcher(
        responses(
            **{
                SITEMAP: urlset("/jobs/praktikum-marketing-7", "/jobs/product-owner-8"),
                f"{HOST}/jobs/product-owner-8": page("Product Owner"),
            }
        )
    )
    step = collect([source()], set(), fetcher, TODAY, rules=[rule(("Praktikum",))])
    assert [p.title for p in step.postings] == ["Product Owner"]
    assert step.pages_skipped == 1
    assert f"{HOST}/jobs/praktikum-marketing-7" not in fetcher.requested


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": RuleStatus.PROPOSED},
        {"strength": RuleStrength.NICE_TO_HAVE},
        {"match": RuleMatch.INCLUDE},
        {"target": RuleTarget.LOCATION},
    ],
)
def test_only_active_must_have_title_exclusions_apply_to_addresses(
    overrides: dict[str, object],
) -> None:
    fetcher = FakeFetcher(
        responses(
            **{
                SITEMAP: urlset("/jobs/praktikum-7"),
                f"{HOST}/jobs/praktikum-7": page("Praktikum"),
            }
        )
    )
    step = collect([source()], set(), fetcher, TODAY, rules=[rule(("Praktikum",), **overrides)])
    assert step.pages_skipped == 0
    assert len(step.postings) == 1


def test_slug_words_split_the_path() -> None:
    assert slug_words(f"{HOST}/stelle/senior-product-owner_cloud/a1b2") == (
        "stelle senior product owner cloud a1b2"
    )
    assert slug_words(f"{HOST}/jobs/werkstudent%20it") == "jobs werkstudent it"


def json_ld_page(document: object, head_title: str = "Careers | Example") -> bytes:
    return (
        f"<html><head><title>{head_title}</title>"
        f'<script type="application/ld+json">{json.dumps(document)}</script>'
        "</head><body><p>Synthetic posting text.</p></body></html>"
    ).encode()


def test_title_and_location_from_job_posting_data() -> None:
    html = json_ld_page(
        {
            "@context": "https://schema.org",
            "@type": "JobPosting",
            "title": "Solutions  Consultant",
            "jobLocation": [
                {"@type": "Place", "address": {"addressLocality": "Freiburg"}},
                {"@type": "Place", "address": {"addressLocality": "Berlin"}},
            ],
        }
    ).decode()
    assert parse_page(html) == ("Solutions Consultant", "Freiburg, Berlin")


def test_job_posting_inside_a_graph_with_single_location() -> None:
    html = json_ld_page(
        {
            "@graph": [
                {"@type": "Organization", "name": "Example Corp"},
                {
                    "@type": ["JobPosting"],
                    "title": "Product Manager",
                    "jobLocation": {"address": {"addressLocality": "Lörrach"}},
                },
            ]
        }
    ).decode()
    assert parse_page(html) == ("Product Manager", "Lörrach")


def test_invalid_or_missing_job_posting_data_falls_back_to_the_head() -> None:
    broken = (
        '<html><head><title>Analyst</title><script type="application/ld+json">{not json'
        "</script></head></html>"
    )
    assert parse_page(broken) == ("Analyst", None)
    other = json_ld_page({"@type": "Organization", "name": "Example"}, head_title="Analyst")
    assert parse_page(other.decode()) == ("Analyst", None)


def test_job_posting_without_location_keeps_the_head_location() -> None:
    html = (
        '<html><head><meta name="description" content="Standort: Freiburg">'
        '<script type="application/ld+json">{"@type": "JobPosting", "title": "Analyst"}</script>'
        "</head></html>"
    )
    assert parse_page(html) == ("Analyst", "Freiburg")


def test_run_step_applies_the_rules_of_the_register() -> None:
    storage = InMemoryStorage()
    storage.append_sources([source()])
    storage.rules.append(rule(("Werkstudent",)))
    fetcher = FakeFetcher(
        responses(
            **{
                SITEMAP: urlset("/jobs/werkstudent-1", "/jobs/analyst-2"),
                f"{HOST}/jobs/analyst-2": page("Analyst"),
            }
        )
    )
    step = run_step(storage, TODAY, {}, fetcher=fetcher)
    assert step.pages_skipped == 1
    assert [p.title for p in step.postings] == ["Analyst"]


def posting_page(description: object) -> str:
    data: dict[str, object] = {"@context": "https://schema.org", "@type": "JobPosting"}
    data["description"] = description
    return (
        f'<html><head><script type="application/ld+json">{json.dumps(data)}</script></head></html>'
    )


def test_posting_text_is_plain_text_from_job_posting_data() -> None:
    html = posting_page(
        "<p>Shape the <b>product</b> roadmap.</p><ul><li>Work with customers</li></ul>"
    )
    assert posting_text(html) == "Shape the product roadmap. Work with customers"


def test_posting_text_unescapes_encoded_html() -> None:
    html = posting_page("&lt;p&gt;Own the backlog&lt;/p&gt;&lt;p&gt;Hybrid&lt;/p&gt;")
    assert posting_text(html) == "Own the backlog Hybrid"


def test_posting_text_is_shortened() -> None:
    text = posting_text(posting_page("word " * 2000))
    assert len(text) == 4000
    assert text.endswith("…")


@pytest.mark.parametrize(
    "html",
    [
        "<html><head><title>No data</title></head></html>",
        posting_page(None),
        posting_page("   "),
        '<script type="application/ld+json">{broken</script>',
    ],
)
def test_posting_text_is_empty_without_description(html: str) -> None:
    assert posting_text(html) == ""


def test_text_reader_respects_robots_and_reads_robots_once() -> None:
    allowed, blocked = f"{HOST}/jobs/1", f"{HOST}/private/2"
    fetcher = FakeFetcher(
        {
            f"{HOST}/robots.txt": b"User-agent: *\nDisallow: /private/",
            allowed: posting_page("Own the roadmap.").encode(),
            f"{HOST}/jobs/3": posting_page("Lead discovery.").encode(),
        }
    )
    reader = TextReader(fetcher)
    assert reader(allowed) == "Own the roadmap."
    assert reader(blocked) is None
    assert reader(f"{HOST}/jobs/3") == "Lead discovery."
    assert fetcher.requested.count(f"{HOST}/robots.txt") == 1
    assert blocked not in fetcher.requested


def test_text_reader_gives_none_on_failure_or_missing_text() -> None:
    fetcher = FakeFetcher(
        {
            f"{HOST}/robots.txt": FetchError("not found", 404),
            f"{HOST}/jobs/2": b"<html><title>Plain page</title></html>",
        }
    )
    reader = TextReader(fetcher)
    assert reader(f"{HOST}/jobs/1") is None
    assert reader(f"{HOST}/jobs/2") is None
