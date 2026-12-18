# Spike 0006: Remote job boards with official feeds

- **Purpose:** Research record: remote job boards with official feeds.
- **Issue:** #167
- **Date:** 2026-11-30
- **Status:** Findings complete; recommendation below.

## Question

Which remote job boards offer an official feed or API whose terms allow a personal job search to read it automatically? And which of them help to find software vendors from abroad that hire remotely in Germany, so that the candidate can approve them as watched employers (H7, #103)? Watching employers one by one through their applicant tracking system (#7, #120) works, but finding them by hand is slow: about half of the candidates checked on 2026-11-30 had no posting open to Germany.

## Findings

| Board | Access | Filter for Germany | Terms for automated use | Fit |
|---|---|---|---|---|
| Himalayas | JSON API, free key (60 requests per minute, 10,000 per day); cached for an hour or more | yes: `country` filter on the search endpoint; company slug per posting | Personal and commercial integrations allowed without asking; show Himalayas as source with a visible link; apply only through the `applicationLink` it supplies; show jobs only in your own apps, never pass them on; remove expired jobs; the general terms name a personal AI agent acting for one person as permitted use of the public API | good |
| Arbeitnow | JSON API, no key | `remote` flag; postings are in Germany, mostly taken from applicant tracking systems | Free for side projects and experiments; commercial use only by agreement; no stated rate limit or attribution rule | good for German postings; vendors from abroad are rarer |
| Remotive | JSON API and RSS, no key | no country filter; field `candidate_required_location` | Link back to Remotive and name it as source; never submit jobs to other boards; no lead collection; at most about four reads a day, more than two requests a minute are blocked; postings appear 24 hours late | usable |
| Remote OK | JSON API, no key | no country filter; tags and location field | Followed link back to the posting on Remote OK and Remote OK named as source; logo not to be used | usable, mostly developer roles |
| We Work Remotely | RSS feeds per category | no | The RSS page invites anyone to use the feed with attribution, but the API terms forbid copying, saving or storing its data | not now: Klarflux stores postings |

1. **Every board above publishes its feed for programs and sets conditions on attribution.** Klarflux keeps the posting address on the board in the sheet and shows it in the shortlist; the candidate applies through that link. That meets the link-back conditions, as long as the posting key is the board's own address, not the employer's.
2. **Himalayas fits best:** it can be asked for remote postings open to Germany, names the employer, and its terms cover a personal agent. It needs a free API key, stored as a secret.
3. **The boards are also a way to discover employers.** A posting names its company; a company with a fitting posting can be proposed to the candidate as a watched employer (an `ats_board` source) once its applicant tracking system is known. Proposing stays a suggestion; only the candidate approves a source (P1).
4. **Postings from a board and from the employer's own job board can be the same posting** under different addresses. Deduplication across sources (by employer and title) is not in place yet; it matters once both are read.

## Recommendation

- Next story: **Himalayas as a source**: the search endpoint with `country=DE`, titles checked against the early exclusion rules, posting key is the Himalayas address, role fit reads the description from the reply, attribution through the stored link. One parser with synthetic fixtures (P4).
- Then **Arbeitnow** for remote postings in Germany, under the same rules.
- Remotive and Remote OK stay candidates; We Work Remotely stays out while its API terms forbid storing.
- Later: propose employers seen on these boards as watched employers (#103), and deduplicate a posting found on a board and on the employer's own job board.
