# Onboarding

- **Purpose:** How a candidate starts using Klarflux, step by step.
- **Status:** Current
- **Date:** 2026-12-08 (last change)

How a candidate starts using Klarflux: four steps in a fixed order, and where everything lives afterwards. The candidate works in the chat; Claude guides each step and checks it before the next one.

## Steps

| # | Step | Who | Result | Guide |
| --- | --- | --- | --- | --- |
| 1 | **Set up Google** | Candidate, guided by Claude, once (about 30 minutes) | Klarflux folder with limited access, sheet, alert buffer, export script, access for GitHub | [Google setup](../operations/setup-google.md), steps 1–11 |
| 2 | **Set up job alerts** | Candidate, guided by Claude | Job alerts arrive in the Gmail label; the next daily run fills the sheet | [Google setup](../operations/setup-google.md), step 6; guidance for further portals in #5 |
| 3 | **Career interview** | Candidate and Claude in the chat (about 30–45 minutes) | Target picture with drivers and role profile, approved by the candidate, as the document *Klarflux – Zielbild* in the Klarflux folder | [ADR-0020](../architecture/adr/0020-role-fit-from-drivers.md) |
| 4 | **Calibration** | Klarflux classifies in shadow mode; candidate and Claude review in the chat | Candidate switches filtering on when classifications fit | #82, [hypotheses](../product/hypotheses.md) H1 and H5 |

The experience inventory (career stations and evidence, ADR-0003) is the starting point of the career interview. If it does not exist yet, it is built from the CV at the beginning of step 3.

## Where everything lives

| Place | Holds |
| --- | --- |
| **Klarflux folder** in the candidate's Google Drive, access limited to the candidate and the service account | Sheet (memory of the system), alert buffer, target picture (drivers and role profile), later the inbox for changes from the chat |
| **Experience inventory** in the candidate's Google Drive | Career stations and evidence (ADR-0003) |
| **Repository** | Code and documentation only, never personal content (ADR-0011) |

The candidate never has to edit the sheet: Klarflux writes it, and changes from the chat reach it through the daily run.

## Knowing what is missing

- At the start of a chat, Claude checks the state — sheet, recent runs, role profile — and names the next open step.
- From #82 on, every run also reports in its summary what is missing, for example a missing role profile or no alerts for several days.
