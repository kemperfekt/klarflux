# Spike 0008: A hosted, multi-user version of Klarflux

- **Purpose:** Research record: what a hosted, multi-user version would take.
- **Issue:** #150
- **Date:** 2026-12-01
- **Status:** Findings complete; decision at the MVP review (14 December).

## Question

Should Klarflux become a hosted web application with users, a database and a simple mobile-friendly interface, so that others can try it and it serves as a reference? What would it take, what would it cost to run, and when is the right time?

## Findings

1. **Storage is a small part.** Code reaches the sheet only through the `Storage` interface (about 20 methods); a database behind it is contained work (#45).
2. **The chat is the interface today.** Verdicts, sources, role names, the employer check and application drafting are done by Claude in the owner's chat, with Drive and web search. A web application needs its own screens and server-side AI calls for each; the drafting dialogue is the largest piece.
3. **Job alerts depend on the owner's Gmail.** Reading other users' mail requires Google's restricted-scope verification, which is costly. A first version would use open sources only (job boards, remote boards).
4. **Delivery pace so far:** 73 merged pull requests, about 5,500 lines of code and 4,600 lines of tests, 28 ADRs in 8 days. Estimates below are in working days at this pace; a web interface is new ground for the project, so they are rough.
5. **Running cost (prices as of December 2026):** a small Hetzner cloud server about 5.50 EUR a month; Supabase Pro (database and login) 25 USD a month, the free tier pauses after 7 days idle; AI cost per active user is capped at about 0.70 EUR a day by the current cost caps and is likely far lower with the model in use.

## Options

| | A: Public demo | B: Multi-user MVP |
| --- | --- | --- |
| Scope | Read-only web page with the synthetic candidate: daily run, shortlist, reasons; no login | Login, per-user data, profile and source forms, shortlist with verdicts, drafting dialogue |
| Effort | about 4–7 days | about 15–30 days |
| Data protection | No real personal data | CVs and profiles: privacy notice, deletion and export, processing agreements with host and AI provider (#37) |
| Running cost per month | about 5–10 EUR | about 30–60 EUR plus AI per active user |

## Recommendation

- **Not before the MVP review.** The constraint is the owner's job search; the review shows which parts prove themselves in use.
- **No fork.** A copy would drift. Deliver the same core differently: a web part in this repository or a second repository that uses the core as a package.
- **A before B.** The public demo gives the reference value at about a quarter of the effort and without personal data risk. B only when there are pilot users (#151).
- **Separate platform project.** A public demo could later run on the owner's separate platform project (fruehlux), which lacks an application with a real purpose. That is decided there, not here.

## Limits

Effort figures extrapolate from eight days of work on a different kind of task; prices change and exclude VAT.
