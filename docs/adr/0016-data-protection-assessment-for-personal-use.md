# ADR-0016: Data protection assessment for personal use

- **Status:** Accepted
- **Date:** 2026-11-25

## Context

Klarflux is used by the candidate alone, for his own job search. Besides the candidate's own data, it handles data of third parties contained in postings, job alerts and employer reviews, such as names, e-mail addresses and phone numbers of contact persons.

The GDPR does not apply to processing by a natural person in the course of a purely personal or household activity (Art. 2(2)(c)). The CJEU interprets this exemption narrowly, and its scope is currently open again: on 17 September 2026 the German Federal Court of Justice referred questions on it to the CJEU (I ZR 256/25, I ZR 289/25).

This is an assessment by the project, not legal advice.

## Decision

1. **Assumption:** personal use falls under the household exemption. This is recorded as an assumption, not as a certainty.
2. **Built as if the GDPR applied:** data minimisation, purpose limitation and storage limitation are followed regardless of the assumption, so that a narrower interpretation does not require rework.
3. **No third-party contact data is stored.** Postings are stored only with the columns of the [sheet contract](../sheet-contract.md) (title, employer, location, link, dates, outcome). Names, e-mail addresses and phone numbers of contact persons are not extracted.
4. **Source content is processed transiently.** Posting texts and alert e-mails are read for extraction and matching and are not stored or forwarded by Klarflux; alert e-mails stay in the candidate's mailbox under his control. Employer review summaries (ADR-0014) contain no reviewer identities.
5. **AI provider:** only data needed for a task is sent (ADR-0011). The provider's terms on retention and training are recorded in the ADR that selects the provider; only commercial API terms that exclude training on inputs are acceptable.
6. **Reassessment** takes place when the CJEU rules on the referred questions, when anyone other than the candidate uses the system, or before the system is offered to others (ADR-0011).

## Alternatives considered

- **Rely on the exemption without further measures:** risk of rework and of unlawful processing if the exemption is interpreted narrowly.
- **Full GDPR compliance programme** (records of processing, impact assessment): overhead without benefit while the system is private and single-user.
- **Store contact data with a deletion period:** little benefit now; contacts remain available in the posting itself.

## Consequences

Contact details stay available through the link to the posting. Postings can go offline, however; therefore the original posting is saved once the candidate decides to apply (#50). That changes what is stored and requires a new ADR. Adding any other third-party personal data to the sheet contract also requires a new ADR. Supports P8 and ADR-0011.
