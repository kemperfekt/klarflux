# Hypotheses

- **Purpose:** Register of unproven ideas behind features, with signals and review points.
- **Status:** Current
- **Date:** 2026-12-24 (last change)

Some features rest on ideas that are plausible but not proven. They are recorded here, marked where they are used, and tested deliberately in the candidate's own use, like a proof of concept.

## How it works

- Every unproven idea that shapes a decision gets an entry with a stable ID (`H1`, `H2`, …).
- ADRs, stories and pull requests that rest on a hypothesis name its ID. Issues that test one carry the label `hypothesis`.
- Signals are observed in everyday use: run log, the candidate's feedback, applications and their outcomes.
- Review points are counted in use — applications, decisions, weeks of daily runs — not in calendar dates, and set as low as a meaningful result allows: when the search succeeds, use ends. They are checked after every application that is sent (application skill, #148).
- At the review point, the result is recorded below with the date and source of the evidence, and the status updated. A refuted hypothesis leads to a new ADR where a decision depends on it. A hypothesis that holds only in part stays open or is replaced by a new one.

Status: **open** (being tested), **confirmed**, **refuted**, **withdrawn** (could not be tested, or no longer relevant). The same four statuses are used in every project.

## Register

### H1 — Understanding what a person strives for reveals fitting perspectives

| | |
| --- | --- |
| **Statement** | Eliciting the candidate's drivers — purpose, enjoyment, effectiveness and development — makes it possible to recognise fitting roles, including role types the candidate has not done before or does not know yet. |
| **Origin** | The candidate's idea, developed during the work on Klarflux. |
| **Used in** | ADR-0020 (role fit from the candidate's drivers); tested by #81 and #82 |
| **Signals for** | In calibration, the candidate agrees with most role-fit classifications; postings marked *new for you* are regularly worth a look; applications arise from postings that keyword rules would have missed. |
| **Signals against** | The candidate often overrules classifications; *new for you* produces noise; the career interview yields no drivers that discriminate between postings. |
| **Review points** | After calibration of role fit; after the first applications. |
| **Status** | Confirmed |
| **Result** | Confirmed (30 November 2026): a posting surfaced by Klarflux made the candidate aware of a role type he had not known — deployment roles at software vendors that want their product to work at large customers in Germany. He now sees it as his sweet spot and sent his first application for such a role. |
| **Note** | First strong signal (30 November 2026): a posting made the candidate aware of a role type he had not known, which he now sees as his sweet spot — deployment roles at software vendors that want their product to work at large customers in Germany. |

### H2 — The origin of a finding can usually be found unambiguously

| | |
| --- | --- |
| **Statement** | For most findings from aggregators, the employer's own posting can be found automatically and matched unambiguously, without breaching terms of use. |
| **Origin** | Derived during the work on ADR-0019. |
| **Used in** | ADR-0019 (aggregators and origins); tested by #83 |
| **Signals for** | The spike resolves a clear majority of current findings; matched postings agree with the listing on employer, title and location. |
| **Signals against** | Many findings stay *origin not found*, for example postings by recruitment agencies or employers without machine-readable career pages; matches turn out to be wrong. |
| **Review points** | After the spike on resolution coverage; after the first weeks of resolving in daily runs. |
| **Status** | Open |
| **Result** | — |

### H3 — Employee reviews show the work environment more reliably than the employer's self-description

| | |
| --- | --- |
| **Statement** | Publicly visible figures from employer review platforms indicate a poor work environment more reliably than the employer's own description. |
| **Origin** | The candidate's assessment, recorded in ADR-0014. |
| **Used in** | ADR-0028 (employer check while reviewing the shortlist; formerly ADR-0027 and ADR-0014); tested by #17, #181 |
| **Signals for** | Employers marked *predominantly critical* are confirmed as unsuitable in fine qualification or in contact with the employer. |
| **Signals against** | The employer check contradicts what fine qualification or contact reveals; review counts are too low to be meaningful for most employers. |
| **Review points** | After the first five employer checks. |
| **Status** | Open |
| **Result** | — |

### H4 — Explicit learnings improve judgement from application to application

| | |
| --- | --- |
| **Statement** | The candidate's feedback can be turned into explicit, approved learnings that generalise beyond single postings and improve later assessments. |
| **Origin** | Derived during the work on ADR-0018. |
| **Used in** | ADR-0018 (domain model, learnings), ADR-0020 (refinement of the role profile) |
| **Signals for** | Approved learnings apply to later postings; the candidate overrules assessments less often over time. |
| **Signals against** | Learnings stay single-case rules; the number of learnings grows without visible effect; learnings narrow the search (P9). |
| **Review points** | After the first ten approved learnings. |
| **Status** | Open |
| **Result** | — |

### H5 — Coarse qualification of listings separates relevant from irrelevant postings

| | |
| --- | --- |
| **Statement** | From the little a job alert delivers — title, employer and location — coarse qualification keeps the postings relevant to the candidate and sorts out the irrelevant ones: it misses few relevant postings and passes few irrelevant ones. |
| **Origin** | The candidate's concern: this is the crux of Klarflux — if the right postings are not found and proposed, the application has little value. |
| **Used in** | ADR-0013 (three-stage qualification), ADR-0020 (role fit), #13 (keyword rules); tested by #82 and #18 |
| **Signals for** | Spot checks of filtered postings find hardly any the candidate would have wanted; few passed postings are dismissed at first glance. |
| **Signals against** | Spot checks find relevant postings among the filtered ones; the review queue fills with postings the candidate dismisses immediately; listings carry too little information to judge. |
| **Review points** | During calibration of role fit; monthly in daily use. |
| **Status** | Open |
| **Result** | Interim, 2026-12-24: methods that learn from past decisions using title and source lose kept postings as soon as they save noticeable work; the AI with the current role profile is not yet measured on titles ([spike 0016](../research/spikes/0016-learning-from-dismissal-reasons.md)). |
| **Note** | Critical: the value of Klarflux depends on it. Measuring it needs the candidate's verdict per posting (keep or dismiss) and spot checks of filtered postings; both are prerequisites of calibration. |

### H6 — Models differ by task: Claude for matching, ChatGPT for writing

| | |
| --- | --- |
| **Statement** | Claude is stronger at matching requirements to experience; ChatGPT is stronger at stylistically appealing writing. |
| **Origin** | The candidate's experience with both, for example in an application prepared with both models. |
| **Used in** | ADR-0021 (AI model access), ADR-0022 (Anthropic API for role fit), ADR-0036 (candidate-run editor step) |
| **Signals for** | In a blind comparison on the evaluation set, the candidate prefers Claude's requirement mappings and ChatGPT's texts. |
| **Signals against** | One model is preferred for both, or differences are too small to justify two providers. |
| **Review points** | When fine qualification and application documents are built. |
| **Status** | Open |
| **Result** | — |
| **Note** | Field signal 2026-12-18: the candidate preferred the ChatGPT-edited version in the applications so far (not blind, ADR-0036). |

### H7 — AI discovery finds fitting postings beyond the candidate's own search

| | |
| --- | --- |
| **Statement** | A free AI search from the candidate's profile and drivers finds fitting postings, employers and sources that the candidate's own searches and alerts do not reach, for example regional employers not on the candidate's radar. |
| **Origin** | The candidate's idea, developed during the work on Klarflux. |
| **Used in** | Experiment: free AI search compared with the job alerts (spike #101 follow-up). If confirmed, AI discovery runs alongside the configured sources; later, discovered sources are proposed for monitoring and added only with the candidate's approval (P1), while code monitors approved sources (P4). |
| **Signals for** | The search finds postings worth a look that were in no alert; it names sources or employers the candidate did not know; approved sources keep yielding relevant postings. |
| **Signals against** | Results repeat the alerts or are outdated; the search misses relevant postings the alerts had; discovered sources yield little. |
| **Review points** | After the first experiment; after four weeks of discovery alongside the sources. |
| **Status** | Open |
| **Result** | — |

### H8 — A few source types cover most relevant postings

| | |
| --- | --- |
| **Statement** | A small set of source types — ATS feeds, career sitemaps with structured posting data, an aggregator query and e-mail alerts — covers at least 80 % of the postings relevant to the candidate. |
| **Origin** | The candidate's target, set during the spike on source coverage (#111). |
| **Used in** | ADR-0024 (source types, AI discovery and early selection) |
| **Signals for** | Most relevant findings of the daily open AI search are already known to Klarflux; new sources found by discovery fit an existing source type. |
| **Signals against** | The open search keeps finding relevant postings that no configured source delivers; many employers need a new source type or cannot be read at all. |
| **Review points** | After four weeks of the daily coverage check; before adding a new source type. |
| **Status** | Open |
| **Result** | — |

### H9 — Full-text role fit stays in the cent range

| | |
| --- | --- |
| **Statement** | Classifying postings with their posting text costs below 1.50 EUR per month, so every posting with a text can be read and no rule is needed for when to trust the title. |
| **Origin** | Estimate when planning #105: about 0.2 cents per posting with text, 5 to 20 new postings per day from career sitemaps. |
| **Used in** | #105 (role fit on the posting text) |
| **Signals for** | Run summaries show role fit cost of a few cents per day with most sitemap postings classified with text. |
| **Signals against** | Monthly role fit cost exceeds 1.50 EUR, or the cost cap per run regularly defers postings to later runs. |
| **Review points** | After four weeks of daily runs with full-text role fit; before adding text for e-mail alert postings (#84). |
| **Status** | Open |
| **Result** | — |

### H10 — The small model's priority orders well enough to choose applications

| | |
| --- | --- |
| **Statement** | A priority from 1 to 100, given by the small role fit model in fixed bands, orders open postings well enough that the candidate finds the postings worth applying to near the top of the shortlist; a posting one or two places too low does no harm. |
| **Origin** | The candidate's limited capacity for applications (#123); weighted criteria per posting are planned later as part of fine qualification. |
| **Used in** | #123 (ranked application backlog) |
| **Signals for** | The postings the candidate decides to apply to are mostly among the first entries of the shortlist. |
| **Signals against** | Postings the candidate applies to often sit far down the shortlist, or the order changes noticeably when the same posting is classified again. |
| **Review points** | After the candidate's first ten application decisions taken from the shortlist. |
| **Status** | Withdrawn |
| **Result** | Withdrawn on 2026-11-29 before it could be tested: asking role fit for a priority turned whole batches invalid (#125). Ranking moves to a separate step for postings the candidate decided to apply to, with the role fit set by the candidate. |

### H11 — Coarse levels are enough to rank postings to apply to

| | |
| --- | --- |
| **Statement** | Ranking postings to apply to by three role levels set by the candidate, then four work model levels, then recency, gives an order good enough to choose the next application; postings sharing a group in an arbitrary order do no harm. |
| **Origin** | The candidate's limited capacity for applications (#128), after a priority asked of role fit failed (#125). |
| **Used in** | #128 (ranking of postings to apply to) |
| **Signals for** | The candidate mostly takes the next application from the top entries of the shortlist without reordering. |
| **Signals against** | The candidate often wants a posting in a different place within the same group, or groups regularly hold more than three postings. |
| **Review points** | After the candidate's first ten applications taken from the shortlist. |
| **Status** | Open |
| **Result** | — |

### H12 — Discovering role names widens the search

| | |
| --- | --- |
| **Statement** | Recognising, at the apply decision, roles the candidate did not know before, and using the confirmed role names in job alerts, finds fitting postings the candidate would not have searched for. |
| **Origin** | The candidate, after a fitting role appeared under a title he had never searched for. |
| **Used in** | Role names (#143): names with origin `discovered` and status `approved` count the discoveries; alert suggestions carry them into retrieval. |
| **Signals for** | Approved role names yield postings that pass role fit or lead to apply decisions; the candidate recognises roles he did not know. |
| **Signals against** | Proposed names are synonyms of known ones or yield mostly postings that do not fit. |
| **Review points** | After the first three proposals; after four weeks of alerts built from the suggestions. |
| **Status** | Open |
| **Result** | — |

### H13 — An interview surfaces more evidence than CV and references

| | |
| --- | --- |
| **Statement** | Interviewing the candidate station by station about CV and references yields considerably more usable experience inventory entries, including figures the candidate experienced, than the documents alone. |
| **Origin** | The first application with the application skill surfaced more than ten new, confirmed entries during drafting. |
| **Used in** | Inventory interview from CV and references (#144). |
| **Signals for** | New entries per station, entries used in later applications, figures confirmed by the candidate. |
| **Signals against** | Few new entries; entries that repeat the CV; figures that cannot be defended. |
| **Review points** | After the interview of the first two stations; after the next three applications. |
| **Status** | Open |
| **Result** | — |

### H14 — A separate review before the candidate sees the drafts reduces rework

| | |
| --- | --- |
| **Statement** | When a writer agent drafts from a briefing with confirmed core requirements and a recruiter agent reviews the drafts before the candidate sees them, the candidate's rework per application falls clearly below the one to two hours observed with single-session drafting. |
| **Origin** | The candidate's experience with the application skill: most rework concerned the letter's structure and opening and its relevance to the posting. |
| **Used in** | ADR-0031; #208 |
| **Signals for** | Rework time stated after sending falls to under 30 minutes; fewer drafts that miss the point; the candidate's changes shift from structure to wording. |
| **Signals against** | Rework time stays above an hour; the recruiter's findings do not match the candidate's changes; the questions before the drafts add more time than they save. |
| **Review points** | After the next five applications drafted with the skill. |
| **Status** | Open |
| **Result** | — |

### H15 — An alert posting can be found on the employer's public job board

| | |
| --- | --- |
| **Statement** | The same posting that a LinkedIn or BA alert e-mail delivers can be found on the employer's public job board (Ashby, Greenhouse, Lever) from the employer name and title alone, often enough to give it a posting text for role fit and the must-have check. |
| **Origin** | Recall audit on 2026-12-12: most LinkedIn alert postings passed role fit without text, and the candidate dismissed 25 of 26 shortlist cards mostly for reasons that are only in the posting text. |
| **Used in** | #216 (tab `alert_lookups`) |
| **Signals for** | Many employers publish through an applicant tracking system with a public board API (ADR-0024); the share of `found` in `alert_lookups` is high; fewer obvious misfits reach the review. |
| **Signals against** | Recruiters hide the employer; large employers use systems without a public board API; titles differ between the alert and the board, so lookups end `not_found` or `ambiguous`. |
| **Review points** | After 50 alert postings looked up: the share of `found` rows. Below 25 %: stop and reconsider (more providers or a different approach). |
| **Status** | Refuted |
| **Result** | Refuted on 2026-12-22 by its own review point: in the runs from 2026-12-17 to 2026-12-20, 38 of 363 alert postings looked up were found on a public job board (10.5 %, threshold 25 %). Source: run log counts of the step `postings.alert_texts`. Only Ashby, Greenhouse and Lever are looked up. Whether the lookup stays, changes or stops is decided separately. |

### H16 — Fourteen days give enough verdicts to judge each AI touchpoint

| | |
| --- | --- |
| **Statement** | Within 14 days, the candidate judges enough postings per AI touchpoint (at least 20, at least 30 per alert) for the field evaluation to compute rates instead of reporting *too few*. |
| **Origin** | The comparison of LinkedIn alerts on 2026-12-14: about 20 alert postings a day, of which the candidate judged most within a week. |
| **Used in** | ADR-0035 |
| **Signals for** | Most rows of a final period carry a rate; signals are stable from one period to the next. |
| **Signals against** | Many rows stay *too few*, especially per alert; rates swing between periods without any change to the setup. |
| **Review points** | After the first three final periods. If more than half of the rows are *too few*, lengthen the period or pool alerts with the same text. |
| **Status** | Open |
| **Result** | — |

### H17 — Natural-language alerts find relevant postings at least as well as keyword alerts

| | |
| --- | --- |
| **Statement** | A LinkedIn alert described in natural language delivers at least as large a share of relevant postings as a keyword alert for the same roles, and more postings that fit the role profile. |
| **Origin** | The candidate's worry after replacing keyword alerts with natural-language alerts in early December 2026; first comparison on 2026-12-14: 7 % against 8 % relevant of judged postings, with a far higher share of AI and remote roles in the natural-language alerts. LinkedIn ignored location and remote constraints written into the text. |
| **Used in** | ADR-0035 (challenger for T1) |
| **Signals for** | In a parallel run, the natural-language alert's share relevant is not lower than the keyword alert's, and its unique share is higher. |
| **Signals against** | The keyword alert's share relevant is clearly higher at comparable volume, or the natural-language alert's postings mostly duplicate other alerts. |
| **Review points** | After one final period with a keyword alert running next to the natural-language alerts. |
| **Status** | Open |
| **Result** | — |

### H19 — A non-linear CV causes early rejections despite meeting the requirements

| | |
| --- | --- |
| **Statement** | Applications are rejected in the first CV screen mainly because the candidate's career changes roles along one thread instead of climbing within one role, not because requirements are missing. |
| **Origin** | The candidate's assessment on 2026-12-17, after early rejections without a reason. |
| **Used in** | Spec *Approaching companies* (kept private) |
| **Signals for** | Early rejections for postings whose requirements the inventory covers; interviews where a stated problem, not a title, matched. |
| **Signals against** | Rejections explained by other causes (missing must, gap in the CV, location, pay); the same share of rejections for postings that match his last titles. |
| **Review points** | After 10 further rejections: share of rejections with a covered must and a title unlike his last stations. |
| **Status** | Open |
| **Result** | — |

### H20 — Approaching the problem owner leads to conversations more often than applying to postings

| | |
| --- | --- |
| **Statement** | A short message to the person who owns a problem the candidate solves, at a company with a dated signal of that problem, leads to a call more often than an application to a posting leads to an interview. |
| **Origin** | Spec *Approaching companies*, 2026-12-17. |
| **Used in** | Spec *Approaching companies* (kept private) |
| **Signals for** | Replies and calls from approached companies; calls that lead to a role cut for the candidate. |
| **Signals against** | Few replies; replies that point back to the posting process. |
| **Review points** | After 20 approached companies. |
| **Status** | Open |
| **Result** | — |

### H22 — Several proofs for important requirements make a CV more convincing

| | |
| --- | --- |
| **Statement** | A CV that proves each must and core requirement with at least two concrete experiences is judged a better fit than one that proves each requirement once. |
| **Origin** | The candidate's assumption on 2026-12-18; [spike 0014](../research/spikes/0014-cv-and-cover-letter-standards.md) found it consistent with recruiter surveys but not tested. |
| **Used in** | [Spec: Application documents](../specs/application-documents.md), [Standard: Application documents](../standards/application-documents.md), CV rule 2 |
| **Signals for** | Drafts that meet the relevance check's coverage are used as a base; the candidate's edits rarely add proofs; interviews refer to proven requirements. |
| **Signals against** | The candidate cuts proofs as redundant; the CV grows past 3 pages to meet coverage; no difference in responses. |
| **Review points** | After the spec's three applications; again after 10 applications. |
| **Status** | Open |
| **Result** | — |

### H23 — A story-led cover letter in the candidate's voice works better than a plain structured letter

| | |
| --- | --- |
| **Statement** | A letter that tells two or three CV highlights as short stories in the candidate's voice needs less rework and gets more responses than a plainly structured letter with the same facts. |
| **Origin** | The candidate's assumption on 2026-12-18; spike 0014: structure supported by the Bundesagentur guide, story form not tested. |
| **Used in** | [Spec: Application documents](../specs/application-documents.md), [Standard: Application documents](../standards/application-documents.md), cover letter |
| **Signals for** | Letter rework stays a personal note, not a rewrite; recruiters mention the letter. |
| **Signals against** | The candidate rewrites the letter's middle part; responses do not differ. |
| **Review points** | After the spec's three applications. |
| **Status** | Open |
| **Result** | — |

### H24 — Klarflux reduces the time spent per application

| | |
| --- | --- |
| **Statement** | With Klarflux, an application takes clearly less of the candidate's time than a manual application of comparable quality (assumed 6 hours). |
| **Origin** | The candidate's experience, recorded on 2026-12-22. It concerns the effect of Klarflux as a whole, which no other hypothesis covers. |
| **Used in** | Vision, outcome *during the search*; outcome KPI time saved |
| **Signals for** | Measured time per application, including rework, stays well below the manual assumption. |
| **Signals against** | Measured time approaches the manual assumption, or quality drops so that more rework is needed. |
| **Review points** | After five applications with measured time. |
| **Status** | Open |
| **Result** | — |
| **Note** | The candidate reports that this has already happened; a measured figure is missing (so far assumptions and the one to two hours of rework observed for H14). |

### H25 — An early application raises the chance of an interview

| | |
| --- | --- |
| **Statement** | The sooner after publication the candidate applies, the more often an application leads to an interview invitation. |
| **Origin** | The candidate's goal on 2026-12-21 to apply as soon as possible after a posting appears (#344), recorded on 2026-12-22. |
| **Used in** | #344, ADR-0037 (three runs a day) |
| **Signals for** | The invitation rate falls with the days between publication and application, for comparable postings. |
| **Signals against** | No difference in invitation rate between early and late applications. |
| **Review points** | After 20 applications with a publication date. |
| **Status** | Open |
| **Result** | — |
| **Note** | An observation shows a relation, not a cause. |
