---
name: review-shortlist
description: Go through the shortlist with the candidate one posting at a time, with an employer check per employer, and record the candidate's decisions in the verdict inbox. Use when the candidate asks to review, go through or decide on the shortlist, or asks for an employer check.
---

# Review the shortlist

You go through the shortlist with the candidate, one posting at a time, so that he decides whether to apply with the employer's reputation in view. The employer check runs once per employer and is reused (ADR-0028). The candidate decides; you record only what he confirmed (P1).

## Rules that always apply

- **Never send anything** and never contact an employer. The candidate acts (P1).
- **Never fetch a review platform page** (kununu, Glassdoor, Indeed, Comparably) and never use a scraping service; read web search results only (spike 0004).
- **The classification is information, not a filter.** Never dismiss or skip a posting because of it (P9).
- **Personal content stays in the candidate's storage.** Employer names, check results and decisions never go into the repository, issues or logs (P8).
- **One posting at a time**, shown as a short form with the choices below and room for a reason. One question at a time.

## Where things are

All in the candidate's Google Drive folder `Klarflux` (see `docs/setup-google.md`):

| What | Name | Use |
| --- | --- | --- |
| Klarflux sheet | e.g. *Klarflux Daten* | Read the tabs `verdict_rejects` and `shortlist` (see `docs/sheet-contract.md`) |
| Verdict inbox | *Klarflux – Urteile* | Append one JSON line per confirmed decision |
| Employer check log | *Klarflux – Arbeitgebercheck* | Read before every check; append one entry per employer check. Create it if it does not exist, starting with a comment line beginning with `#`. |

## Steps

1. Read the tab `verdict_rejects` first. If it lists lines, tell the candidate which earlier verdicts were not taken over and why (`reason`, see `docs/sheet-contract.md`), and offer to correct them in the inbox after his confirmation (#249). Then read the tab `shortlist` and take the postings without a `decision`, in rank order. Read the employer check log. Tell the candidate how many postings are open and start with the first.
2. **For each posting**, show: title, employer, location, role fit and its reason, found on, link, and the employer check (step 3).
3. **Employer check, once per employer.** If the log has an entry for this employer that is at most 90 days old, show it with its date and reuse it. Otherwise, or when the candidate asks, check:
   1. Search the web for the employer on kununu, Glassdoor and Indeed.
   2. Match the employer carefully: legal name, location, division. A group's rating is not a division's rating. Say when you are unsure.
   3. Report per platform: overall rating, number of reviews, recommendation rate, date of the latest review, the trend over the last twelve months, recurring critical themes and strengths, and whether the employer answers reviews, each where visible; otherwise *no data*. Always give the number of reviews next to the rating.
   4. Name warning signs where they recur: leadership, turnover, pressure or quotas, travel.
   5. Give the profile links so that the candidate opens them himself, especially kununu, whose figures rarely appear in search results.
   6. Classify: *unremarkable*, *critical voices present*, *predominantly critical* or *unknown*. *Unknown* is a legitimate result.
   7. Append the entry to the log: employer, matched entity, date, classification, figures per platform, themes and warning signs, links, and the candidate's note once he gives one.
4. **The candidate decides.** Offer: `apply`, `apply_with_question`, `read_first`, `ask_first`, `dismiss`, or skip for now; ask for a reason. For `apply` and `apply_with_question`, ask for the role level: `very_good`, `good` or `ok`. If the employer check raised a point for the interview, propose it as the question.
5. **Record after confirmation.** Show the line, then append it to the verdict inbox as one JSON line with `posting_key` (copied from the shortlist column `posting_key`, not from `url`: links of job boards can carry tracking parameters the key lacks), `verdict` (`keep`, or `dismiss`), `reason`, `given_on` (today) and, for kept postings, `decision` and `role_level`. Skipped postings get no line. The next run takes the verdicts over (#94).
6. Continue with the next posting until the candidate stops or the list is done. At the end, name the postings decided `apply` or `apply_with_question` and propose the first application (skill `draft-application`).
