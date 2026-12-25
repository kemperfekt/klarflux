# Documentation map

- **Purpose:** What is documented where, and for whom. Start here.
- **Status:** Current
- **Date:** 2026-12-18 (last change)

The documentation follows three standards: [Diátaxis](https://diataxis.fr/) (each document serves one need: explanation, reference, how-to or tutorial), [arc42](https://arc42.org/) in a light form for the architecture, and Architecture Decision Records for decisions. Each document starts with its purpose, status and date. Each fact lives in one document; others link to it.

| Folder | Answers | Main readers |
| --- | --- | --- |
| [`product/`](#product) | Why Klarflux exists and what it is meant to do | Owner, anyone new |
| [`specs/`](#specs) | What each stage must do, measured how | Owner, development session |
| [`standards/`](#standards) | Binding working standards | Development session, skills |
| [`architecture/`](#architecture) | How the system is built and why | Development session |
| [`operations/`](#operations) | How the system is set up, run and repaired | Owner, operating session |
| [`development/`](#development) | How to contribute and test | Development session |
| [`research/`](#research) | What was investigated; closed records | Anyone tracing a decision |

## Product

| Document | Type | Content |
| --- | --- | --- |
| [Vision](product/vision.md) | Explanation | Problem, goals, scope and non-goals |
| [Principles](product/principles.md) | Explanation | Principles every change is measured against |
| [Glossary](product/glossary.md) | Reference | Domain terms used in code, docs and the sheets |
| [Hypotheses](product/hypotheses.md) | Reference | Unproven ideas behind features and how they are tested |
| [Outcome KPIs](product/outcome-kpis.md) | Reference | What Klarflux achieves, as daily figures for the project page |
| [Story map](product/story-map.md) | Reference | Story map of the MVP (closed record) |

## Specs

| Document | Type | Content |
| --- | --- | --- |
| [Specs](specs/README.md) | Reference | How specs work; index of the specs per stage and their status |

## Standards

| Document | Type | Content |
| --- | --- | --- |
| [Application documents](standards/application-documents.md) | Reference | How a CV and a cover letter for one posting are built and checked |

## Architecture

| Document | Type | Content |
| --- | --- | --- |
| [Architecture overview](architecture/overview.md) | Explanation | arc42 overview: context, building blocks, daily run, deployment, concepts |
| [Architecture Decision Records](architecture/adr/README.md) | Reference | Index of all decisions and how to write one |
| [Sheet contract](architecture/sheet-contract.md) | Reference | Tabs, columns and owners of the Klarflux sheet |
| [Threat model](architecture/threat-model.md) | Reference | Threats, their risk and mitigations (STRIDE) |

## Operations

| Document | Type | Content |
| --- | --- | --- |
| [Runbook](operations/runbook.md) | How-to | Daily check of the run, health findings, fixes and weekly report |
| [Google setup](operations/setup-google.md) | How-to | One-time setup, daily run start and troubleshooting by error type |
| [Post-mortem 0001](operations/postmortems/0001-local-checks-not-running.md) | Record | Local checks did not run in agent sessions |
| [Post-mortem 0002](operations/postmortems/0002-must-have-check-effort-and-overview.md) | Record | Must-have check took far more effort than expected |

## Development

| Document | Type | Content |
| --- | --- | --- |
| [Shared building blocks](factory.md) | Reference | What Klarflux shares with the other Attention Matters projects and where it differs |
| [Contributing](../CONTRIBUTING.md) | How-to | Workflow, Definition of Ready and Definition of Done |
| [Onboarding](development/onboarding.md) | Tutorial | How a candidate starts using Klarflux |
| [Quality goals](development/quality.md) | Reference | Quality goals with measure, threshold and check |
| [Synthetic test candidate](development/synthetic-candidate.md) | Reference | The fictional candidate used by tests and examples |

## Research

Closed records. Living results move to specs, standards or architecture; the record stays as it was.

| Document | Content |
| --- | --- |
| [MVP review](research/mvp-review.md) | The MVP against its scope and success criteria |
| [Spike 0001](research/spikes/0001-first-full-text-source.md) | First source with full posting text |
| [Spike 0002](research/spikes/0002-source-coverage.md) | Source coverage in breadth |
| [Spike 0003](research/spikes/0003-application-documents.md) | Application documents from the experience inventory |
| [Spike 0004](research/spikes/0004-employer-reviews.md) | Employer review platforms and automated access |
| [Spike 0005](research/spikes/0005-search-sources.md) | Search sources that query by role name |
| [Spike 0006](research/spikes/0006-remote-boards.md) | Remote job boards with official feeds |
| [Spike 0007](research/spikes/0007-seeing-that-checks-ran.md) | Seeing that agreed checks actually ran |
| [Spike 0008](research/spikes/0008-hosted-multi-user-version.md) | A hosted, multi-user version of Klarflux |
| [Spike 0009](research/spikes/0009-code-review.md) | Architecture, code, security and workflow review |
| [Spike 0010](research/spikes/0010-owner-interface.md) | The owner's interface to agent sessions |
| [Spike 0012](research/spikes/0012-network-employers-as-sources.md) | Employers in the candidate's network as sources (plan) |
| [Spike 0013](research/spikes/0013-application-documents-from-inventory.md) | Application documents built from the previous application (plan) |
| [Spike 0014](research/spikes/0014-cv-and-cover-letter-standards.md) | What makes a CV and a cover letter fit one posting |
| [Spike 0015](research/spikes/0015-posting-texts-by-web-search.md) | Posting texts by web search |
| [Spike 0016](research/spikes/0016-learning-from-dismissal-reasons.md) | Learning from the candidate's dismissals: work saved against postings lost |

Spike 0011 (#290, which model does which step of the application documents) is open and has no record yet.
