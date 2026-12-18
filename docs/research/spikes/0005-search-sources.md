# Spike 0005: Search sources that query by role name

- **Purpose:** Research record: search sources that query by role name.
- **Issue:** #162
- **Date:** 2026-11-30
- **Status:** Findings complete; recommendation below.

## Question

Can Klarflux search postings itself with the approved role names and locations (#143, H12), instead of reading only what job alerts deliver? A job alert e-mail contains only a selection of new postings, and postings that existed before an alert was created never arrive. First candidate: the job search of the Bundesagentur für Arbeit (BA), the largest collection of postings in Germany.

## Findings

1. **The BA offers no official API for its job search.** The interface used by community projects and commercial scrapers is the one behind the BA's own website and apps, called with the client identifier of the BA's frontend. The community documentation states itself that the BA provides no official API.
2. **The BA's terms of use prohibit this access.** Section 2a (3) of the terms of use of arbeitsagentur.de bans robots, web spiders and similar technologies, setting up or using communication or programming interfaces without authorisation, and reading out portal content for data collection and analysis. Section 6d forbids using the portal for one's own business purposes and building one's own pool of postings. Third parties receive postings only through the HR-BA-XML interface, under an agreement with the BA and with the employer's consent.
3. **The same holds for the large commercial boards** already checked: LinkedIn, StepStone and Indeed prohibit automated access (spike 0004 for review platforms; the project rule for job boards).
4. **Permitted ways to get more postings exist:**
   - **Job alert e-mails** from several boards, read from the candidate's own mailbox, as Klarflux already does for LinkedIn: the BA's job search (search agents with e-mail notification), StepStone, Indeed and XING all send alert e-mails. Reading one's own e-mail is not access to the portal.
   - **Official public job board APIs of applicant tracking systems** for watched employers: Ashby (built, #7), Greenhouse (#119), Lever, Personio (#120). These APIs are published for exactly this purpose.
   - **Narrower alerts:** an alert with fewer matches per day lets its e-mail contain all new postings.

## Recommendation

- Do not query the BA's job search or any job board directly. ADR-0023 and the project rules stay as they are.
- Next story: **job alert e-mails from further boards**, starting with the BA's job search and StepStone, using the same alert inbox and the approved role names as search terms (alert suggestions, #143). Parsing is code (P4); each board gets a parser with synthetic fixtures.
- Then: **Greenhouse and Personio** connectors (#119, #120), so that software vendors with a rollout business can be watched directly.
- H12 keeps its review points; the alert suggestions carry approved role names into every board's alerts.
