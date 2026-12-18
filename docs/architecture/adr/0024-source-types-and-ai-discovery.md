# ADR-0024: Source types, AI discovery and early selection

- **Status:** Accepted
- **Date:** 2026-11-28

## Context

Klarflux reads LinkedIn alerts and one employer career sitemap (ADR-0023). Relevant postings that reach neither stay invisible, and a posting that is never found cannot lead to an application. Coverage in breadth matters more than depth in single sources.

The spike #111 (`docs/research/spikes/0002-source-coverage.md`) found:

- Most employers publish through an applicant tracking system (ATS) with a public interface; employers without one often publish structured posting data (schema.org `JobPosting`).
- Aggregators such as Adzuna and Arbeitnow offer interfaces whose terms permit personal job search.
- LinkedIn, StepStone, Indeed, the job search of the Bundesagentur für Arbeit and tech newsletters can be used through e-mail alerts only; their formats differ per sender.
- Many sources can select relevant postings before or while fetching.

The candidate wants to add sources without writing and maintaining code per source, and to fetch and keep only what can be relevant.

## Decision

### Sources are added by type

- Code exists once per **source type**; a source is one line in the register (tab `sources`) with type and address. Adding an employer or a portal of a known type needs no code.
- Source types: **ATS feed** (one small adapter per ATS, starting with Personio), **career sitemap** with structured posting data as the generic page parser, **aggregator query** (keywords and location), **e-mail alert** (any sender).
- Which employers and portals are watched stays configuration outside the repository (ADR-0011).

### AI searches and reads unstructured text; code runs procedures

- **AI discovery:** AI finds employers and their sources on the open web, including employers named in alert findings that have no source yet. Proposed sources go to the source inbox and become active only with the candidate's approval (P1).
- **Alert extraction:** AI extracts title, employer, location and link from alert e-mails of any sender. Code validates every result against a fixed schema and drops what fails. This refines P4: extracting listings from free-form e-mails is treated as reading unstructured text, not as a procedure, because a parser per sender is the per-source code this decision avoids. Existing parsers stay.
- **Coverage check:** a daily open AI search reports relevant postings that Klarflux does not know yet; the share already known is the coverage measure (H8, H7).
- **Code** fetches, paginates, parses structured formats, matches findings to origins (ADR-0019), deduplicates, stores and respects robots.txt and terms of use.

### Select early, store what can be relevant

- Query-based sources are queried only with the candidate's search terms and region.
- Employer-based sources drop irrelevant postings by title, and department where available, before detail pages are fetched.
- Postings dropped at this stage are counted in the run log, not stored. Postings that pass keep today's flow: role fit, verdicts, fine qualification.

### Out of scope

- The concrete search terms and the selection rules: configuration, refined per story.
- Reading portals that allow e-mail alerts only: stays excluded.

## Alternatives considered

- **A parser per source** — exact, but every new portal or employer layout needs new code and maintenance.
- **Fetch everything, filter afterwards** — simpler selection, but more requests to third-party sites and much irrelevant data in the sheet.
- **Read portal pages for full text** — not permitted by the portals' terms (ADR-0019, ADR-0023).
- **Rely on AI search alone** — broad, but neither complete nor reproducible; kept as discovery and coverage check.

## Consequences

- Coverage grows by configuration; new code is needed only for a new source type or ATS.
- Alert e-mails from StepStone, Indeed, the Bundesagentur für Arbeit and newsletters become usable with one shared extractor; model costs per run rise slightly and are logged.
- Alert findings feed employer discovery; the origin then delivers the full text (ADR-0019).
- The run log gains counts for postings dropped by early selection.
- Order of increments: structured posting data and ATS adapters, an aggregator query, AI discovery of employers, the daily coverage check, the shared alert extractor for further portals.
- Refines P4; extends ADR-0019 and ADR-0023; hypotheses H2, H7, H8.
