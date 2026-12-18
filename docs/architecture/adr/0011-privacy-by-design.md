# ADR-0011: Privacy by design

- **Status:** Accepted
- **Date:** 2026-11-18

## Context

Applications contain highly personal data: CVs, cover letters, career history, salary expectations, personal constraints, names of employers and contacts. None of this may ever become publicly visible. The repository is to be made public later (ADR-0006).

Data that once enters the Git history is hard to remove reliably; once a repository is public, it may already have been cloned or cached. Prevention is therefore cheap now and expensive later.

## Decision

Privacy safeguards are built in **from the first commit**. The formal public-readiness review takes place **only before publication**.

From the first commit:

1. **No real personal data in the repository** — not in code, configuration, test data, fixtures, prompts, examples, issues or commit messages. Real data lives exclusively in the candidate's Google Sheets.
2. **Synthetic test data only** — tests and examples use a fictional candidate with fictional employers.
3. **Configuration outside the repository** — sheet IDs, API keys and personal settings are provided via GitHub Actions secrets or local, git-ignored files.
4. **Technical CI logs only** — no posting texts, assessments, experience entries, company names or personal details in workflow logs (P8). Content-related logs go to the candidate's sheet.
5. **Automated secret and data scanning** — a scanner (e.g. gitleaks) runs as a pre-commit hook and in CI; findings block the change.
6. **Minimal data to third parties** — only the data needed for a task is sent to the AI provider. The provider's data processing terms (retention, use for training) are documented when the provider is chosen.

Before publication:

- Full scan of the entire Git history.
- Manual review of documentation, issues and pull requests.
- Decision on licence.
- If the system is to be used by others: separate assessment of data protection obligations (e.g. GDPR roles, privacy notice, data processing agreements).

## Alternatives considered

- **Address privacy only before publication** — risk of personal data in the history, costly clean-up.
- **Full privacy programme from the start** — overhead without benefit while the system is private and single-user.

## Consequences

Slightly more effort when writing tests (synthetic data) and logging. Going public stays a controlled step instead of a clean-up project. Supports principles P1, P2 and P8.
