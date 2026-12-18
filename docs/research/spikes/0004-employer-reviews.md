# Spike 0004: Employer review platforms and automated access

- **Purpose:** Research record: employer review platforms and whether they can be accessed automatically.
- **Issue:** #16
- **Date:** 2026-11-30
- **Status:** Findings complete; recommendation below (ADR proposed, not yet written).

## Question

Which employer review platforms matter for employers in Germany and the USA, how well do they cover the employers Klarflux finds, which figures are visible without login, and may Klarflux query them automatically? This is the precondition of the employer litmus test (ADR-0014, #17).

## Approach

Desk research on the terms of use and on official APIs of the platforms, and a coverage sample of six employers from the candidate's shortlist, checked through a web search engine only. No platform page was fetched automatically. Employers are described by type, not by name (ADR-0011).

## Findings

### Terms of use and APIs

| Platform | Market | Automated access | Official API |
| --- | --- | --- | --- |
| kununu | DACH | Prohibited: § 4.1(a) of the terms bans bots, spiders and scrapers to view, retrieve or collect information | None; the terms mention no API, feed or developer programme |
| Glassdoor (Indeed, Inc.) | USA, worldwide | Prohibited without prior written consent | Closed to new partners since 2021 |
| Indeed company reviews | USA, worldwide | Prohibited; the terms also bind access through an API | Only for employers and integration partners |
| Comparably | USA | Data largely behind login; automated collection is blocked | None public |

1. **No platform permits automated retrieval** by a tool like Klarflux, and none offers an API a candidate can use. ADR-0014's precondition is therefore not met.
2. **Third-party scraping services exist for all platforms.** Using them would breach the platforms' terms by proxy and circumvent their access controls (kununu sits behind a web application firewall). Out of the question (ADR-0014: access restrictions are never circumvented).
3. **Search engines show the key figures.** For the larger platforms, a web search result often carries the overall rating, the number of reviews and the recommendation rate, sometimes the date of the latest review. Reading search results is not access to the platform.

### Coverage sample (six employers, search engine only)

| Employer type | Result |
| --- | --- |
| Software vendor, Berlin, about 260 staff (applied) | Glassdoor rating, number of reviews, recommendation rate and CEO approval; Indeed rating with very few reviews; no kununu profile found |
| Large German IT division of a retail group | Indeed rating; kununu award mentioned on a third-party page; no kununu figures in the results |
| German energy software start-up, about 40 staff | No rating on any platform; one interview report on Glassdoor |
| German industrial supplier, mid-size | Several unrelated companies with similar names on every platform; no reliable match |
| AI start-up, USA and UK | Glassdoor rating, number of reviews, recommendation rate, CEO approval, sub-ratings and recent critical themes |
| Large German IT employer (second division) | Indeed rating for the group, not for the division |

4. **US and international vendors are well covered** on Glassdoor; figures appear directly in search results.
5. **kununu figures rarely appear in search results,** although kununu is the main platform for German employers. A person opening the profile sees them at once.
6. **Small German employers often have no reviews.** *Unknown* is a frequent and legitimate result.
7. **Names are ambiguous.** Short or common names match several companies; a group's rating is not a division's rating. Matching needs judgement and the candidate's confirmation.

## Recommendation

- **No automated retrieval in the daily run.** Coarse qualification keeps no litmus test; ADR-0014 is superseded.
- **Employer check at the apply decision, in the application skill, before any document is drafted** (MVP review, #146). On the candidate's request, the agent:
  1. searches the web for the employer on kununu, Glassdoor and Indeed;
  2. matches the employer carefully (legal name, location, division) and says when it is unsure;
  3. reports per platform: overall rating, number of reviews, recommendation rate and date of the latest review where visible, recurring critical themes, or *no data*;
  4. gives the profile links, so that the candidate opens them himself, especially kununu;
  5. classifies the result as *unremarkable*, *critical voices present*, *predominantly critical* or *unknown*, as in ADR-0014;
  6. leaves the decision to the candidate (P1): go, no go, or ask in the interview.
- The result is recorded with the application, outside the repository.
- This needs a new ADR that supersedes ADR-0014, and then #17 is refined into a story for the skill step.

## Limits

- Search results may be stale or show one review out of context; the candidate's own look at the profile is part of the check.
- Ratings say little for employers with few reviews; the number of reviews is always reported next to the rating.
