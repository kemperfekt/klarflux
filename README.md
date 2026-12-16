<img src="docs/assets/klarflux-mark.svg" alt="Klarflux logo" width="88">

# Klarflux

An AI-assisted job search system that analyses job postings against a structured experience inventory, explains its assessment, and learns from the candidate's feedback — while every decision stays with the human.

> **Status:** release candidate 1.0.0-rc.2: retrieval and coarse qualification run daily, the shortlist is reviewed and applications are drafted in the chat. The [MVP review](docs/mvp-review.md) lists what follows after the release.

## Why

Searching for the right job is mostly manual, repetitive and opaque: many sources, many postings, and for each one the same questions — *Does this fit? What evidence do I have? Where are the gaps?* Existing chat-based automations help, but their behaviour is hard to verify and they run into usage limits.

Klarflux aims to make this process **transparent, verifiable and cost-efficient**, with AI used where it adds real value: analysis, assessment and suggestions.

## How it works

Job postings go through three stages: **retrieval** finds new postings, **coarse qualification** sorts out what does not fit — a few transparent keyword rules for hard exclusions, and role fit judged against a role profile derived from the candidate's drivers — and **fine qualification** assesses the remaining ones in dialogue with the candidate (ADR-0013, ADR-0020). The first increment covers retrieval and coarse qualification. Fine qualification starts from the ranked shortlist: the candidate reviews it with Claude in the chat and drafts applications with the application skill; the assessment core follows later (see [vision](docs/vision.md#next-increment-fine-qualification-assessment-core)).

```mermaid
flowchart LR
  subgraph google["Candidate's Google Workspace"]
    gmail["Gmail label<br/>job alerts, read-only"]
    script["Apps Script<br/>hourly export"]
    buffer["Alert buffer in Drive<br/>deleted after 3 days"]
    sheet["Klarflux sheet<br/>sources, rules, postings,<br/>shortlist, run log"]
  end
  subgraph github["GitHub Actions"]
    run["Daily run, Python<br/>extract, deduplicate,<br/>coarse qualification"]
  end
  chat["Candidate and Claude<br/>in the chat"]
  gmail --> script --> buffer
  buffer -- "read via Workload Identity Federation" --> run
  run --> sheet
  chat -- "sources, rules and verdicts, after approval" --> sheet
  sheet -- "shortlist" --> chat
```

Each run rewrites the `shortlist` tab: the open postings without a verdict, strictly ranked, without those left out by a no-go (listed in `sorted_out`). Postings the candidate kept are listed in the tab `in_progress` (#280). The candidate's verdicts and application status reach the sheet through the verdict inbox with the next run. The `review_queue` tab still records every posting that passed.

The mailbox never leaves Google: the daily run can read only the alert buffer, authenticates without a stored key, and writes its results to the sheet (ADR-0017).

## Current state

| Part | State |
| --- | --- |
| Sheet contract, data models, storage interface | Done |
| Synthetic test candidate | Done |
| Alert export and keyless Google access | Done |
| Extract postings from LinkedIn alerts (#6) | Done |
| Job boards of Greenhouse and Lever (#120) | Done |
| Remote job board Himalayas searched with approved role names (#169) | Done |
| Early selection by location for job boards (#172) | Done |
| Role fit reads remote board texts later and rechecks unsure results once (#174) | Done |
| Extract postings from alerts of the BA job search (#164) | Done |
| New postings only (#8) | Done |
| Review queue (#10) | Done |
| Run log (#21) | Done |
| Daily run (#20) | Done |
| Keyword rules for hard exclusions (#13) | Done |
| Career interview (#81) | Done |
| Role fit (#82), judging ability as well (ADR-0033) | Done; *does not fit* leaves the shortlist (#123) |
| Verdicts from chat (#94) | Done |
| Source register with career sitemaps (#104) | Done |
| Career sitemaps for any employer (#113) | Done |
| Role fit on the posting text (#105) | Done |
| Job boards of applicant tracking systems, starting with Ashby (#7) | Done |
| Ranked application backlog (#123, #125) | Done; ranking of postings to apply to follows |
| Ranking of postings to apply to (#128) | Done |
| Role names learned at the apply decision, alert suggestions (#143) | Done |
| Application skill: cover letter and CV in a dialogue (#135) | Done |
| Writer agent and recruiter review for application documents (#208) | Done |
| Source status per source with silent warning (#9) | Done |
| Application status and copies on the shortlist (#108, #182) | Done |
| Evaluation as a gate against a measured baseline (#244) | Done |
| Monthly AI budget cap (#23) | Done; at the cap, runs continue without AI |
| Must-have check against approved no-gos (#212) | Done; conflicts and on-site or hybrid work outside the home region are left out of the shortlist and listed in `sorted_out` (#257); the stricter pre-sort follows (#215) |

Retrieval runs every morning between 07:00 and 08:00 German time, started by the alert export (ADR-0026), and can be started by hand; the [setup guide](docs/setup-google.md#11-daily-run) explains how to pause it and how to troubleshoot a failed run.

Application documents are drafted with the agent skill `draft-application` in three roles (ADR-0031). From the candidate's side:

1. Ask for the documents for one posting.
2. Preparation: posting version, employer check, application form and open points, one question at a time.
3. Confirm the three or four core requirements of the role.
4. A writer agent drafts; a recruiter agent reviews. The candidate sees no draft yet.
5. Answer the recruiter's questions, if facts or decisions are missing, one at a time.
6. Receive links to cover letter and CV, a short recruiter verdict and only the points that remain weak.
7. Give feedback; documents change only after the wording is agreed.
8. After sending: confirm or reject the learnings the skill proposes and state the rework time (H14).

Several features rest on hypotheses that are tested in use; see the [hypothesis register](docs/hypotheses.md).

The [board](https://github.com/users/kemperfekt/projects/6) shows the current work; the [story map](docs/story-map.md) shows the plan.

## Privacy and safety by design

- **No personal data in the repository:** tests use a fictional candidate; a denylist scan and a secret scan (gitleaks) in CI flag every pull request that contains personal terms or secrets (ADR-0011).
- **Content-free logs:** workflow logs and run summaries contain counts and status only (P8).
- **Least privilege:** the export script can only read mail and touch files it created; GitHub sees only the alert buffer and holds no Google key (ADR-0017).
- **The human decides:** Klarflux sends nothing and changes rules only after approval (ADR-0008).

## Repository structure

```
src/klarflux/   Python package: models, storage interface, logging
apps-script/    Alert export script (Google Apps Script) and its tests
tests/          Tests and synthetic fixtures
tools/          CI guardrails: commit hygiene, personal data scan, PR titles
docs/           Vision, principles, ADRs, glossary, contracts, setup guide
.github/        CI workflows, Dependabot, issue and PR templates
```

## Documentation

| Document | Purpose |
| --- | --- |
| [Vision](docs/vision.md) | Problem, goals, MVP scope and non-goals |
| [Principles](docs/principles.md) | Architecture and product principles every change is measured against |
| [Quality goals](docs/quality.md) | Prioritised quality goals with measure, threshold and check |
| [Architecture Decision Records](docs/adr/README.md) | Why the system is built the way it is |
| [Hypotheses](docs/hypotheses.md) | Unproven ideas behind features and how they are tested in use |
| [Glossary](docs/glossary.md) | Domain terms used throughout the project |
| [Sheet contract](docs/sheet-contract.md) | Tabs, columns and owners of the Klarflux sheet |
| [Synthetic test candidate](docs/synthetic-candidate.md) | Fictional candidate and fixtures used by tests and examples |
| [Onboarding](docs/onboarding.md) | Steps to start using Klarflux and where everything lives |
| [Google setup](docs/setup-google.md) | One-time setup for reading job alerts without mailbox access |
| [Security](docs/security.md) | Main threats and how Klarflux mitigates them |
| [Contributing](CONTRIBUTING.md) | Workflow, Definition of Ready, Definition of Done |

## Development

Python 3.12 with uv (ADR-0015). See [CONTRIBUTING.md](CONTRIBUTING.md#local-development) for local setup and checks.

## How we work

- **Backlog:** GitHub Issues and a GitHub Projects board; epics are tracked as labels/milestones.
- **Decisions:** Every significant architecture decision is recorded as an ADR before or with the change that implements it.
- **Changes:** One story per pull request, linked to its issue.
- **Tools:** Klarflux is developed with AI assistance; implementation is done with Claude Code. The repository owner, kemperfekt, reviews and approves every change.

## License

Klarflux is licensed under the MIT License; see [`LICENSE`](LICENSE) and [ADR-0029](docs/adr/0029-repository-made-public-after-readiness-review.md).
