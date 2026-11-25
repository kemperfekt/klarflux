# Klarflux

An AI-assisted job search system that analyses job postings against a structured experience inventory, explains its assessment, and learns from the candidate's feedback — while every decision stays with the human.

> **Status:** Inception. Vision, principles, architecture decisions and the CI baseline are in place; first increment in progress.

## Why

Searching for the right job is mostly manual, repetitive and opaque: many sources, many postings, and for each one the same questions — *Does this fit? What evidence do I have? Where are the gaps?* Existing chat-based automations help, but their behaviour is hard to verify and they run into usage limits.

Klarflux aims to make this process **transparent, verifiable and cost-efficient**, with AI used where it adds real value: analysis, assessment and suggestions.

## Documentation

| Document | Purpose |
| --- | --- |
| [Vision](docs/vision.md) | Problem, goals, MVP scope and non-goals |
| [Principles](docs/principles.md) | Architecture and product principles every change is measured against |
| [Architecture Decision Records](docs/adr/README.md) | Why the system is built the way it is |
| [Glossary](docs/glossary.md) | Domain terms used throughout the project |
| [Sheet contract](docs/sheet-contract.md) | Tabs, columns and owners of the Klarflux sheet |
| [Synthetic test candidate](docs/synthetic-candidate.md) | Fictional candidate and fixtures used by tests and examples |
| [Google setup](docs/setup-google.md) | One-time setup for reading job alerts without mailbox access |
| [Contributing](CONTRIBUTING.md) | Workflow, Definition of Ready, Definition of Done |

## Development

Python 3.12 with uv (ADR-0015). See [CONTRIBUTING.md](CONTRIBUTING.md#local-development) for local setup and checks.

## How we work

- **Backlog:** GitHub Issues and a GitHub Projects board; epics are tracked as labels/milestones.
- **Decisions:** Every significant architecture decision is recorded as an ADR before or with the change that implements it.
- **Changes:** One story per pull request, linked to its issue.
- **Tools:** Klarflux is developed with AI assistance; implementation is done with Claude Code. The repository owner, kemperfekt, reviews and approves every change.

## License

To be decided before the repository is made public (see [ADR-0006](docs/adr/0006-private-repository-until-public-readiness.md)).
