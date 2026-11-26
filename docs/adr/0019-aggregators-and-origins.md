# ADR-0019: Aggregators and origins

- **Status:** Accepted
- **Date:** 2026-11-26

## Context

ADR-0018 requires a complete posting for fine qualification and applications. Job alerts deliver only listings: title, employer, location and link. The posting text is missing.

Job portals such as LinkedIn, Indeed and StepStone do not create postings. They distribute postings that employers publish themselves, often fed from the employer's applicant tracking system. LinkedIn offers no interface through which a candidate may read postings, and automated access to its pages is not permitted. Taking the text from a portal would treat the symptom; the cause is that Klarflux looks at the copy instead of the original.

The employer is also where the interesting information lives beyond a single posting: culture, products, leadership. And the candidate wants to watch chosen employers directly and to hand over single postings found elsewhere.

## Decision

### Sources have a role

| Role | Examples | Delivers |
| --- | --- | --- |
| **Aggregator** | Job alerts and portals: LinkedIn, Indeed, StepStone | Findings: pointers to postings of many employers |
| **Origin** | An employer's career page or public job board of its applicant tracking system | The authoritative posting, published by the employer |
| **Candidate** | A link the candidate hands over in the chat or the sheet | A finding the candidate chose deliberately |

### A posting is identified by its origin

- The **posting** is the employer's own publication. Its identity is the origin's job ID or URL.
- A **finding** is a pointer from one source on one day. Several findings, from one or several aggregators, can point to the same posting; duplicates across portals collapse into one posting.
- A posting is **complete** (ADR-0018) when its origin has been found and read. A finding whose origin cannot be found after searching is kept as **origin not found**, with the link from the source and a note that it can be completed in the chat or by hand. This is the exception, not the normal path.

### The employer is an entity

The **employer** holds what applies to all its postings: name, origin (career page or job board), employer profile with culture, products and leadership, and the employer litmus test (ADR-0014). It is researched once and reused. The *employer* information group of a posting (ADR-0018) refers to this entity instead of copying it.

An employer is either **discovered**, through findings, or **watched**: the candidate adds it, and Klarflux reads its origin daily as a source. Klarflux may propose to watch a discovered employer; it becomes watched only with the candidate's approval (P1).

### Three entry points, one flow

```mermaid
flowchart LR
    agg["Aggregator<br/>finding"] --> coarse["Coarse<br/>qualification"]
    coarse --> resolve["Find origin"]
    cand["Candidate<br/>finding"] --> resolve
    watched["Watched employer<br/>origin"] --> coarse2["Coarse<br/>qualification"]
    resolve --> complete["Complete<br/>posting"]
    resolve -. not found .-> open["Origin not found<br/>link + note"]
    coarse2 --> complete
    complete --> fine["Fine<br/>qualification"]
```

- **Aggregator findings** pass coarse qualification on title and location first, so that the origin is looked up only for postings worth it.
- **Watched employers** deliver complete postings directly; coarse qualification still applies, because large employers publish many unsuitable postings.
- **Candidate findings** skip coarse qualification: a keyword rule does not overrule a deliberate choice.

### Finding the origin

- An employer's origin is determined once and stored with the employer. Klarflux prefers channels intended for machines: public job boards of applicant tracking systems and structured posting data on career pages (schema.org `JobPosting`).
- A finding is matched to an origin posting in code (P4), only if employer, title and location agree unambiguously. Anything ambiguous stays *origin not found*; nothing is guessed.
- Only public pages are read, without login. Terms of use and `robots.txt` are respected; rate limits and access restrictions are never circumvented.

### Out of scope

- The order in which origin channels and applicant tracking systems are supported: decided by a spike that measures how many findings can be resolved.
- The storage layout of findings, postings and employers: decided by the stories that build them.

## Alternatives considered

- **Read the posting text from the portal** — LinkedIn offers no reading interface for candidates and does not permit automated access to its pages; the text would be a copy, not the original.
- **Add portals with full text as further sources**, such as the job search of the German employment agency — more coverage, but still copies, and partly without a documented interface.
- **Candidate completes postings by hand** — reliable, but contradicts the goal of relieving the candidate; kept only for the exception *origin not found*.

## Consequences

- Retrieval keeps working as it is; today's `posting_key`, the canonical LinkedIn URL, becomes the key of a finding once origins are resolved.
- New capabilities, in this order after the coarse qualification rules (#13): a spike measuring how many findings can be resolved, finding the origin, the employer entity with the litmus test (ADR-0014), watched employers, and candidate findings.
- Aggregators become a discovery tool for employers; their weight can shrink as watched employers grow.
- The glossary gains *Aggregator*, *Origin*, *Watched employer* and *Origin not found*; *Finding*, *Source* and *Posting* are sharpened.
- Extends ADR-0018; related: P1, P4, P9; ADR-0013, ADR-0014.
