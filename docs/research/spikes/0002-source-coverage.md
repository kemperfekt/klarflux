# Spike 0002: Source coverage in breadth

- **Purpose:** Research record: which source types cover relevant postings in breadth.
- **Issue:** #111
- **Date:** 2026-11-28
- **Result:** ADR-0024, hypothesis H8
- **Status:** Closed record

## Question

Which sources give Klarflux broad coverage of the postings relevant to the candidate, through permitted access, so that a new employer or portal is added as configuration instead of new code? Which work belongs to AI and which to code?

## Criteria

Coverage of relevant postings (region and remote), full text, access permitted by terms of use and robots.txt, whether relevant postings can be selected before or while fetching, effort to add one more source of the same kind, operating risk.

## Findings

### Applicant tracking systems of employers

Most employers publish their postings through an applicant tracking system (ATS), and most ATS offer a public interface meant for career pages and job boards.

| ATS | Public interface | Notes |
| --- | --- | --- |
| Personio | XML feed of the career page, documented by the vendor | Most widespread ATS on German websites according to one technology survey (about half of the sites measured) |
| Recruitee | Careers Site API and XML offer feed | The Careers Site API requires a token from 10 February 2027; the XML feed is not covered by the token |
| SAP SuccessFactors | Standard XML job feed per company instance; Career Site Builder sitemaps | Feed URL pattern documented in the vendor's knowledge base |
| Greenhouse, Lever, Ashby | Public job board APIs without authentication | Common with international tech employers and remote roles |
| SmartRecruiters | Public Posting API without authentication, with search parameters | Supports filtering by keyword and location |
| Other (softgarden, d.vinci and similar) | Career pages, often with structured posting data | No uniform public feed found; covered by the generic fallback |

Employers without a known ATS interface often still publish **structured posting data** (schema.org `JobPosting`), because Google's job search reads only pages that carry it. One parser for this format covers many career pages and complements the career sitemap source (ADR-0023).

### Aggregators with an interface

| Source | Access | Notes |
| --- | --- | --- |
| Adzuna | API with a free key; terms permit personal job search | Aggregates major German job boards; query by keyword and location; short description and link |
| Arbeitnow | Free API without a key; attribution requested | Mostly postings from ATS; strong on tech and remote roles |
| Remotive | Free API | Postings delayed by 24 hours; second choice |

### Portals that allow e-mail alerts only

| Source | Access | Notes |
| --- | --- | --- |
| LinkedIn | E-mail alerts | Active source; pages are never fetched |
| StepStone | E-mail alerts; terms forbid scraping and bots | Titles and links only |
| Indeed | E-mail alerts; terms allow personal, non-commercial job search; no exception for scraping found | Titles and links only |
| Job search of the Bundesagentur für Arbeit | E-mail alerts for saved searches are available; reading the portal stays excluded (terms of use, no official API) | The largest database of postings in Germany; alerts reach it without reading the portal |
| Tech job newsletters | E-mail; posting pages block AI crawlers | Titles and links only |

Alert e-mails differ in format from sender to sender. A parser per sender is the kind of per-source code the candidate wants to avoid. Extracting title, employer, location and link is a small, cheap task for a language model if code validates the result against a fixed schema.

### Selecting relevant postings

- Query-based sources (Adzuna, SmartRecruiters, Arbeitnow) accept keywords and location, so only relevant postings are fetched.
- Employer-based sources (ATS feeds, sitemaps) list all postings of one employer, usually a short list. Code can drop irrelevant postings by title and, where the feed carries it, by department before any detail page is fetched.
- Postings dropped this way do not need to be stored; counting them in the run log is enough.

### From alerts to employers

A finding from an alert names title and employer. If the employer has an ATS interface or a sitemap, the posting can be read there with its full text; the alert portal itself is never read. Determining an employer's source is a search over the open web, a task for AI; reading the source afterwards is a procedure, a task for code.

## Recommendation

- Add sources by **source type**: one adapter per type in code, one line per source in the register. Types: ATS feed (one small adapter per ATS), career sitemap with structured posting data, aggregator query, e-mail alert.
- Let AI do the work that is search or reading of unstructured text: finding employers and their sources, extracting listings from alert e-mails of any sender, and a daily open search that reports postings Klarflux does not know yet. Code does everything with a defined procedure.
- Select relevant postings as early as each source allows; do not store what is dropped there.
- Order: structured posting data and ATS adapters (Personio first, after a sample of the candidate's target employers), an aggregator query for breadth, AI discovery of employers including employers seen in alerts, the daily coverage check, further e-mail alerts.
- Measure coverage with the daily open search: the share of its relevant findings that Klarflux already knows (H8).
