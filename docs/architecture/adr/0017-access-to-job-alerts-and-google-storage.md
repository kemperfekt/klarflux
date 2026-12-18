# ADR-0017: Access to job alerts and Google storage

- **Status:** Accepted
- **Date:** 2026-11-25

## Context

Job alerts arrive in a label of the candidate's private Gmail account. The daily run on GitHub Actions (ADR-0005) must read them and write to the Klarflux sheet (ADR-0002). A private Gmail account can only be read through a user OAuth grant; Gmail offers no scope limited to one label, so such a grant would allow reading the whole mailbox, and the token would be stored in GitHub. Refresh tokens of unverified apps may also expire after seven days.

## Decision

1. **Export inside Google.** A small Apps Script in the candidate's account copies new messages from the alert label into a buffer folder in his Google Drive, once each. It never changes messages (labels, read status). Per message it writes one JSON file with message ID, received time, sender, subject and HTML body only.
2. **The buffer is transient.** The script permanently deletes buffer files older than three days. Each run reads the whole buffer; postings read twice are removed by deduplication (#8). Alert content is therefore not stored permanently (ADR-0016).
3. **The run has no mailbox access.** It uses a service account that can see only the buffer folder and the Klarflux sheet, shared with it by the candidate.
4. **No stored key.** GitHub Actions authenticates as the service account via Workload Identity Federation; no service account key exists.
5. **Logic stays in Python.** The Apps Script only copies. Extracting postings from alerts is Python code with tests (P4, ADR-0015). The script is kept in the repository and deployed by the candidate, in the Apps Script editor or with `clasp`. Label name and folder ID are script properties, not part of the repository.

## Alternatives considered

- **OAuth access from GitHub (`gmail.readonly`):** simplest, but a token in GitHub could read the entire mailbox; possible weekly re-authorisation.
- **IMAP with an app password:** the password grants access to the whole account.
- **Service account key instead of Workload Identity Federation:** simpler setup, but a long-lived secret.

## Consequences

A second, small code base in JavaScript, deployed by the candidate. One-time setup in Google Cloud (project, service account, workload identity pool) and in Apps Script, documented step by step in [setup-google.md](../../operations/setup-google.md). If the run fails for more than three days, alerts from that period are lost; the run log makes such gaps visible.
