# Spike 0012: Employers in the candidate's network as sources

- **Purpose:** Research plan: employers in the candidate's network as sources.
- **Issue:** #296
- **Date:** 2026-12-16
- **Status:** Plan. The merge of this plan is its preregistration; results are added to this document in a later pull request.

## Question

Do employers where the candidate knows someone, and that fit in principle, bring postings into the daily run that Klarflux does not see today, and do these postings lead to applications with a personal contact?

## Hypotheses

- **H18a:** Applications with a personal contact at the employer lead to an interview more often than applications without one. External signal: Huntr's quarterly job search report ([Q3 2026](https://huntr.co/research/job-search-trends-q3-2026)) reports a higher interview rate for referred applications.
- **H18b:** The candidate's network contains enough employers that fit in principle and have a readable source to make this a source channel worth keeping.

Both are added to the [hypotheses register](../../product/hypotheses.md) with the report.

## Data protection

The connections export holds personal data of third parties who did not agree to be part of a system. Therefore (ADR-0011, ADR-0016):

- The export stays in the candidate's private Google Drive. It never enters the repository, the sheet, the daily run, logs or prompts of the daily run.
- Matching runs once per export, in a session. Code reduces the export to employer names and counts before anything else is done; contact names are never printed, stored or written to project files.
- Klarflux stores employers only. A posting shows that a contact exists, never who. The candidate looks the name up in his own export when he applies.
- ADR-0016 stays unchanged. Storing names would need a new ADR with a deletion period.

## Approach

1. **Export.** The candidate requests the LinkedIn data export (connections only) and stores `Connections.csv` in his private Drive folder.
2. **Reduce.** Code reads the export, normalises employer names (case, legal forms, punctuation) and counts connections per employer. Output: employer, number of connections. Nothing else is kept.
3. **Fit in principle.** A session proposes for each employer *fits in principle* or *does not*, with a one-line reason, against fixed rules:
   - the employer builds or deploys software, SaaS, AI or data products, or is a consultancy for them;
   - the employer hires in Germany or remote for Germany;
   - no approved no-go applies (sheet tab `no_gos`), and no employer red flag is known (heavy financial pressure, recent layoffs; job preferences).

   The candidate confirms or corrects the list in one sitting on the review page. His corrections are counted.
4. **Source.** For each confirmed employer the session looks for a readable source: a supported ATS board (Ashby, Greenhouse, Lever) or a career sitemap with posting data. Employers without one are counted by kind (other ATS such as Personio, no public board). Approved sources go to the source inbox with a `source_id` that starts with `network-` (P1, ADR-0024). No code changes during the spike.
5. **Marker.** During the spike the marker is the `network-` prefix of the source. The review page shows *contact exists* for postings from such a source. A column in the shortlist is built only if the report recommends keeping the channel.
6. **Observe** for 14 daily runs after the sources are taken over.
7. **Report** in this document: figures, limits, recommendation.

## Measures

| Measure | How it is counted |
| --- | --- |
| Connections, employers | From the reduced export |
| Employers that fit in principle | Confirmed by the candidate; share of proposals he corrected |
| Employers with a readable source | By kind: supported ATS, sitemap, other ATS, none |
| New postings | Postings from `network-` sources in 14 runs |
| Unique postings | New postings that no other source found (no copy, #182) |
| Shortlist postings | Unique postings that reach the shortlist |
| Applications with contact | Applications sent to a `network-` employer, any source |

## Decision rule

Fixed before the matching:

- **H18b confirmed, keep the channel:** at least 10 employers with a readable source and at least 3 unique postings on the shortlist within 14 runs. Then a story: repeatable matching on a new export and a marker column in the shortlist.
- **Adapted:** fewer than 10 employers with a readable source, but at least 5 fitting employers behind an unsupported ATS. Then a story for the most frequent missing ATS adapter, and the spike is repeated.
- **Refuted:** fewer than 5 fitting employers with a readable source, or no unique posting on the shortlist within 14 runs. Then the network is used by hand when the candidate applies, not as a source.
- **H18a** stays open: it is reviewed after five applications with a contact, against the interview share of applications without one. Five applications give a signal, not a proof.

## Limits

- The marker goes stale when a contact changes employer; a new export means a new matching.
- A LinkedIn connection is not necessarily a contact who would refer the candidate. The spike measures reach, not the strength of a relationship.
- Fourteen runs in late December fall into a quiet hiring season; few new postings are a weak signal against H18b.

## Out of scope

- Widening the search to other role families: separate work.
- Messages to contacts: the system sends nothing (P1, ADR-0008).

## Timebox

This plan, one matching session with about 30 minutes of the candidate's time, 14 runs of observation, one report pull request.

_Spike: the outcome is a spike document and a recommendation, not production code._
