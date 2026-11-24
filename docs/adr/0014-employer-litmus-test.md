# ADR-0014: Employer litmus test in coarse qualification

- **Status:** Accepted
- **Date:** 2026-11-23

## Context

A posting can fit perfectly and still lead to an unsuitable job if the working environment is poor. The candidate considers employee reviews a more reliable indicator than an employer's self-description. Employer review platforms such as kununu are the main source for this in the DACH region.

A full employer profile (reviews, finances, strategy, culture) requires AI-based research and is therefore planned for fine qualification. A quick indication, however, helps already in coarse qualification to sort out employers with predominantly critical reviews.

No official public API for kununu was found. Third-party scraping services exist; full review lists are restricted to logged-in users. Whether occasional automated access to public employer pages is permitted by the platform's terms has not yet been verified.

## Decision

Coarse qualification includes an **employer litmus test**:

- It runs only for employers of postings that passed the keyword rules, **once per employer**; the result is reused.
- It uses only **publicly visible figures**: overall rating, recommendation rate, number of reviews. No AI is required.
- Result: *unremarkable*, *critical voices present*, *predominantly critical* or *unknown*, together with a link to the profile.
- A posting is filtered out only if the employer is *predominantly critical* **and** has at least a minimum number of reviews. Thresholds are maintained by the candidate in the sheet. Filtered postings remain visible with the reason (P9).
- *Unknown* (no profile found, access failed) never filters; the posting passes.

**Precondition:** before implementation, a check verifies that automated access to public employer pages is permitted by the platform's terms. If it is not, the system provides only the link, and the litmus test is postponed until a permitted way is available. Logins, rate limits and access restrictions are never circumvented.

## Alternatives considered

- **Link only** — no automatic indication; the candidate checks every employer manually.
- **AI-based review analysis in coarse qualification** — richer, but costly and premature; belongs to the employer profile in fine qualification.
- **Third-party scraping services** — unclear legal basis, additional cost and dependency.

## Consequences

- The first backlog item for this feature is a terms-of-use check (spike).
- Employer data is cached per employer; the employer becomes an entity in the data model.
- The litmus test is a coarse signal; nuanced judgement happens in fine qualification with the employer profile.
