# Spike 0001: First source with full posting text

- **Purpose:** Research record: which source delivers full posting texts first.
- **Issue:** #101
- **Date:** 2026-11-28
- **Result:** ADR-0023
- **Status:** Closed record

## Question

Which source gives Klarflux many relevant postings with their full text through permitted access, so that role fit and later fine qualification can judge the posting content instead of the title?

## Criteria

Coverage of relevant postings in the candidate's region, full text available, access permitted by terms of use and robots.txt, technical effort, operating risk.

## Findings

| Source | Full text | Access permitted | Effort |
| --- | --- | --- | --- |
| Employer career sitemap (one large regional employer checked) | Yes, in the page HTML | Yes: the sitemap lists all open postings for programs; robots.txt allows the posting pages | Low |
| Personio career feeds | Yes | Yes: the XML feed is documented by Personio for integration | Low; coverage of target employers unknown |
| StepStone | Only through e-mail alerts (title level) | Alerts yes; terms of use forbid scraping and bots on the platform | As LinkedIn |
| Indeed | Not checked in detail | Expected as StepStone (unverified) | — |
| Job search of the Bundesagentur für Arbeit | Yes | No: terms of use forbid robots and reading content for data collection; no official API | — |

The employer checked publishes a sitemap of about 230 postings with a stable identifier per posting; a posting page holds introduction, tasks, profile (must have, nice to have), location, workload, level and reference number. Its own job-alert option and feeds were not available. The employer's name is not recorded here (ADR-0011).

## Recommendation

Use employer career sitemaps as the first full-text source, as a generic source type configured in the tab `sources`. Check Personio feeds against the candidate's target employers next. StepStone and Indeed bring no content gain over LinkedIn.
