# ADR-0023: Employer career sitemaps as the first full-text source

- **Status:** Accepted
- **Date:** 2026-11-28

## Context

Klarflux so far reads LinkedIn job alerts. They carry title, employer and location only, so role fit judges titles, and the posting text needs origin resolution first (ADR-0019, #83, #84). The AI cannot use its main strength, understanding the posting.

The spike #101 compared sources by coverage, full text, permitted access, effort and operating risk (`docs/research/spikes/0001-first-full-text-source.md`):

- Job search of the Bundesagentur für Arbeit: full text, but its terms of use forbid robots and reading content for data collection.
- StepStone (and, unverified, Indeed): e-mail alerts are permitted, reading posting pages is not; the same limits as LinkedIn.
- Employer career sites: some publish a sitemap of all open postings, which is meant for programs, and their robots.txt allows the posting pages; the pages hold the full text.
- Personio career feeds: officially documented and with full text, but coverage of the candidate's target employers is still unknown.

## Decision

- The first full-text source is the **career sitemap** of an employer: a run reads the sitemap once, and each posting not known yet is fetched once from the employer's own page with its full text.
- It is a generic source type; which employers are watched is configuration in the tab `sources`, never in the repository (ADR-0011).
- Access respects the employer's robots.txt and terms of use, identifies itself, and stays at a few requests per run.
- The order of increments changes: full-text sources come before origin resolution (#83, #84) and further aggregators (#5). Personio career feeds are the next candidate, once checked against the candidate's target employers.

## Alternatives considered

- **Job search of the Bundesagentur für Arbeit** — terms of use forbid automated reading.
- **StepStone or Indeed alerts** — titles only, like LinkedIn; no gain in content.
- **Origin resolution for LinkedIn first** — more effort and risk before any full text is available.

## Consequences

- Role fit and later fine qualification can judge the posting content.
- A new kind of access: Klarflux fetches public web pages. Fetched text is third-party content and is cleaned and stored as plain text (P8, sheet contract).
- Each employer site can change its structure; a parser per site layout may be needed.
- LinkedIn alerts stay as a source; its postings remain title-only until origin resolution.
- Related: ADR-0011, ADR-0018, ADR-0019; hypotheses H2, H5.
