# Spike 0014: What makes a CV and a cover letter fit one posting

- **Purpose:** Research record: what makes a CV and a cover letter fit one posting.
- **Issue:** #317
- **Date:** 2026-12-18
- **Status:** Report (closed). Its result lives on in [Standard: Application documents](../../standards/application-documents.md).

## Question

What makes a CV and a cover letter fit one posting, and do the candidate's assumptions hold against published evidence, or do they only fit him? The answer becomes the standard the [spec *Application documents*](../../specs/application-documents.md) builds and checks against.

## Trigger

The draft of the spec *Application documents* answered each requirement with exactly one inventory entry. The candidate rejected that: relevance comes from more proofs for more important requirements, and the CV must read as a plausible progression. He asked for research instead of his own assumptions before the next application is built.

## Method

Desk research on 2026-12-18. Each source is rated by quality:

- **A**: peer-reviewed study or field experiment without a commercial interest.
- **B**: large survey or experiment by a professional body or public agency.
- **C**: vendor study or career guide (commercial interest in the result; used only where it agrees with A or B, or marked).

No source was found that tests the effect of *several* proofs per requirement on callbacks; that assumption stays a hypothesis (H22).

## Sources

| # | Source | Quality | What it shows |
| --- | --- | --- | --- |
| S1 | SHRM, *Matching Applicants & Roles* (survey and simulated-application experiment, 2022, published 2023), n > 1,030 recruiters | B | In the first screen recruiters look at years of experience (84 %) and type of experience (83 %) far more than at credentials (37 %) or education (35 %). Applies to the first screen only. |
| S2 | Bundesagentur für Arbeit, *Anschreiben* guide | B | Letter structure: opening 3–5 lines on why this job at this company, no stock opener; main part about 8 lines; about 2 lines on fit; closing with request for interview. "Wo gibt es Schnittmengen zwischen deinen Stärken und den geforderten Qualifikationen" and show "wo du diese Kompetenzen erworben und bereits angewendet hast". |
| S3 | StepStone recruiter survey 2025, n = 700 | C | 55 % require a cover letter, 34 % rate it decisive. |
| S4 | ResumeGo field experiment 2019–2020, 7,287 fictitious applications, plus survey of 236 recruiters | C | Tailored letters: 53 % more callbacks than no letter; generic letters far less effect. 87 % of recruiters read letters, 81 % value tailored ones more. |
| S5 | TheLadders eye-tracking 2012, 30 recruiters | C | About 6 s for the first decision; most attention on current and previous title and employer, dates and education; clearly structured CVs rated more usable (6.2 vs 3.9 of 7). |
| S6 | StepStone eye-tracking 2018 (reported by iqb) | C | About 43 s per CV in Germany. |
| S7 | Gisma survey 2024, 68 German companies | C | 56 of 68 require a cover letter. |
| S8 | Recruiter surveys on ATS 2025 (several outlets, e.g. betanews, IT Brief) | C | ATS rarely reject automatically; recruiters filter and read. The "75 % rejected by the machine" claim is not supported. Keywords help recruiters search, they do not open a gate by themselves. |
| S9 | Career guides (karrierebibel, Hays, Randstad, BA brochures) | C | German conventions: tabular, reverse-chronological CV; 2 pages up to ~10 years of experience, up to 3 pages beyond; stations older than ~10 years compressed to 1–2 lines; must-haves named in the posting's words; achievements with figures for relevant stations. |
| S10 | Burns et al., *Effects of applicant personality on resume evaluations*, J. Bus. Psychol. 29 (2014) | A | Recruiters infer personality (conscientiousness) from CV content, and the inference drives hireability ratings. Supports a clean, consistent CV; says nothing about tailoring. |

## Findings

1. **Relevant experience decides the first screen** (S1, S5, S6). Type and recency of experience are what the reader looks for, within seconds to under a minute. The first lines of each station and the titles carry most of the weight.
2. **Tailoring pays** for the letter (S4) and is the consensus for the CV (S2, S9). Generic documents have little effect.
3. **The posting's words matter** for the human reader's search and for ATS search (S8, S9), but no gatekeeping by keywords was found. Use the posting's terms where they are true; do not stuff.
4. **Structure and brevity are judged as character** (S5, S10): a clean, consistent document reads as conscientious.
5. **The cover letter is still expected in Germany** (S3, S7) and works when it is specific (S4). Its accepted structure (S2) is motivation, evidence, fit, closing. A story is not mentioned by B sources; it is consistent with them (the opening's "why this job at this company").
6. **Length** for experienced candidates: up to 3 pages CV (S9), one page letter (S2 line counts).
7. **No evidence either way** for: several proofs per important requirement (H22); a career story read as plausible progression raising callbacks (H19, see register).

## The candidate's assumptions against the evidence

| Assumption (2026-12-18) | Rating | Basis |
| --- | --- | --- |
| The CV's goal is maximum relevance to the posting. | Supported | S1, S4, S9 |
| Requirements are proven by concrete experiences, not claimed. | Supported | S2 ("wo erworben und angewendet"), S9 |
| More important requirements get more proofs, across stations or within one. | Partly | Consistent with S1 (type and amount of experience counts) and S9 (must-haves named); not tested as such. Hypothesis H22. |
| The CV reads fluently and shows a plausible progression; stations build on each other. | Partly | S5/S10 support clarity and consistency; the effect of progression is open (H19). |
| Only facts from the inventory; gaps are discussed, not covered. | Supported | Standard advice; also P5 and spike 0013. |
| The letter is the bridge between posting and CV: prose, drive, a story, CV highlights stressed up front. | Supported in structure, partly in form | S2 structure matches (motivation, evidence, fit); S4 tailoring. A story is the candidate's choice of form, not proven to beat a plain structure (H23). |
| Him touching up the letter is fine; rewriting both documents is a failure. | Not a research question | It is the spec's success measure. |

Result: the assumptions are not specific to the candidate. Two of them are plausible but untested and are recorded as hypotheses.

## Result

The CV standard, the cover letter standard, the relevance check and the learning loop derived from these findings are kept as a living document: [Standard: Application documents](../../standards/application-documents.md), version 1. This report stays as the record of how version 1 was derived.

## Limits

- Most quantitative sources are vendor studies (C) or US-based; German practice rests on the Bundesagentur and career guides.
- No source tests several proofs per requirement or story-led letters directly.
- Callback effects cannot be measured with three applications; the spec measures usability and rework instead, and callbacks are watched over time.

## Related

Spec *Application documents*; spikes 0011 (#290) and 0013 (#301); hypotheses H19, H22, H23; P1, P5.
