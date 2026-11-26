# ADR-0020: Role fit from the candidate's drivers

- **Status:** Accepted
- **Date:** 2026-11-26
- **Supersedes:** the keyword-only method of coarse qualification in ADR-0013; the three stages of ADR-0013 remain.

## Context

ADR-0013 starts coarse qualification with keyword rules. Keyword rules recognise only what is known in advance. New role types, such as *Forward Deployed Engineer*, appear faster than anyone maintains a list, and role titles vary widely. A keyword list also says nothing about why a role fits.

A CV shows what a person has done and partly what was achieved. It does not show what drives the person: what they want to achieve, what they enjoy, where they were successful and under which conditions, and how they want to develop. These drivers decide whether an activity fits, including activities the candidate has never done and roles that did not exist before. They also reveal which further criteria matter, such as mandate, backing or work environment.

### This is a hypothesis

The approach rests on a hypothesis the candidate developed during the work on Klarflux: that understanding what a person strives for makes it possible to find perspectives that fit, including ones the person does not know yet. Whether it holds is not known. Klarflux treats it as an experiment:

- **Signals that it works:** in calibration, the candidate agrees with most classifications; postings marked *new for you* are regularly found worth a look; applications arise from postings that keyword rules would have missed.
- **Signals that it does not:** the candidate often overrules the classification, *new for you* produces noise, or the interview does not yield drivers that discriminate between postings.
- The hypothesis is reviewed after calibration and again after the first applications; the result is recorded, and a changed approach gets a new ADR.

## Decision

### The drivers are the foundation

The **drivers** describe what moves the candidate:

- **Purpose:** what the candidate wants to achieve with the work.
- **Enjoyment:** what the candidate likes doing: activities, problems, people, share of technology.
- **Effectiveness:** where the candidate was self-effective, and under which conditions — checked against each career station of the experience inventory, including where it did not work and why.
- **Development:** how the candidate wants to grow and what should be new.

The drivers are elicited in a **career interview**: a dialogue between the candidate and Claude in the chat, starting from the experience inventory and earlier statements, asking only where something is open or contradictory. The result is written in plain words and takes effect only after the candidate's approval (ADR-0008).

### The role profile is derived from the drivers

The **role profile** describes in plain words which roles fit and which do not, and why, derived from the drivers. Example roles illustrate it; they are not a list to match against. Drivers and role profile are part of the target picture.

### Coarse qualification judges role fit

Coarse qualification asks one question per posting: does the advertised role roughly fit the role profile?

1. **Hard exclusions first:** the keyword rules of #13 remain for the few explicit, transparent exclusions, such as internships. They are cheap and deterministic.
2. **Role fit:** a small AI model classifies each remaining posting from title, employer and location against the role profile as *fits*, *does not fit* or *unsure*, with a one-line reason.
3. Only *does not fit* filters. *Unsure* always passes (P9). A filtered posting keeps its reason in the sheet.
4. **New for you:** the model marks role types the role profile does not mention but that plausibly fit the drivers. They pass and are shown as such, so that the search discovers what the candidate does not know yet.

### Calibration before filtering

Role fit first runs in **shadow mode**: postings are classified, but nothing is filtered. The candidate and Claude review the classifications together and sharpen the role profile until the candidate switches filtering on.

### Refinement through learnings

The candidate's feedback on single postings is turned into proposed learnings (ADR-0018), for example "forward deployed roles fit when coding is a small share". A learning changes the role profile only after approval. Filtered postings are reviewed in spot checks, as ADR-0013 requires.

### Boundaries

- The prompt is code in the repository and contains no personal content; drivers and role profile live in the candidate's sheet (P8, ADR-0011).
- Prompt changes must pass an evaluation set built on the synthetic test candidate.
- Cost per posting is recorded in the run log and limited by the budget cap (ADR-0007, P7).

### Out of scope

- Where exactly drivers and role profile are stored, and the interview format: decided by the stories that build them.
- Fine qualification, which uses the same drivers in more depth.

## Alternatives considered

- **Keyword rules only** — cannot recognise unknown role types and cannot explain fit; P9 would be violated by a growing list of include terms.
- **Rules derived from the CV alone** — reproduces the past and misses what the candidate wants next.
- **Role fit without calibration** — the first runs would filter on an untested profile; the candidate could not judge what is lost.

## Consequences

- The career interview becomes the next step, as the first test of the hypothesis; the keyword rules of #13 stay, but only for hard exclusions.
- Coarse qualification incurs a small AI cost per posting and needs an evaluation set.
- The experience inventory gains effectiveness per career station; the target picture gains drivers and role profile.
- The glossary gains *Drivers*, *Career interview*, *Role profile*, *Role fit* and *New for you*.
- Related principles: P1, P4, P5, P7, P9; ADR-0003, ADR-0007, ADR-0008, ADR-0013, ADR-0018.
