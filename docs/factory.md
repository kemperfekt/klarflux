# Shared building blocks

- **Purpose:** What Klarflux shares with the other Attention Matters projects, where each building block comes from and whether it still matches its origin
- **Status:** Current
- **Date:** 2026-12-25

The scripts have their reference implementation and tests in [fruehlux](https://github.com/attentionmatters-dev/fruehlux/blob/main/docs/factory.md). Check this list before changing a building block listed here, and update it in the same pull request.

**Status:** *same* (identical to the reference), *adapted* (same principle, project-specific content), *diverging* (deliberately different).

| Building block | Files | Reference | Status | Reason for deviation |
| --- | --- | --- | --- | --- |
| Hard rules and working agreement | `CLAUDE.md` | Klarflux | adapted | Spec-driven roles, idea intake, freeze and the rules on personal data and logs are specific to Klarflux. |
| No tool attribution, commit identity | `CLAUDE.md`, `.claude/settings.json` | Klarflux | same | – |
| Public write guard (no open weaknesses in public places) | `CLAUDE.md` (hard rule 7), `SECURITY.md`, `tools/public_write_guard.py`, `tests/test_public_write_guard.py`, `.claude/settings.json` (hook) | fruehlux | same | – |
| Commit hygiene check | `tools/check_commit_hygiene.py`, `tests/test_commit_hygiene.py` | fruehlux | adapted | The docstring refers to principle P8. |
| Commit hygiene CI job | `.github/workflows/ci.yml`, job *Commit hygiene* | fruehlux | adapted | Runs on pull requests and on pushes to `main` only; passes the commit range as an argument instead of an environment variable. |
| Pull request title check | `tools/check_pr_title.py`, `tests/test_pr_title.py` | fruehlux | same | – |
| Removal of tool attribution | `tools/strip_attribution.py`, `tests/test_strip_attribution.py`, `.github/workflows/strip-attribution.yml` | fruehlux | adapted | Script same. The workflow has a time limit and does not skip pull requests from forks. |
| Actions pinned to commit SHAs, minimal workflow permissions | `.github/workflows/*.yml`, `tools/check_action_pins.py`, `tests/test_action_pins.py`, `tests/test_workflows.py` | fruehlux | adapted | Script same; pytest runs it. `tests/test_workflows.py` also checks permissions, time limits, checkout credentials and the `uv` version. |
| Workflow, Definition of Ready and Definition of Done | `CONTRIBUTING.md`, `.github/pull_request_template.md` | Klarflux | adapted | Asks for accepted specs, the evaluation set and deviations from acceptance criteria. |
| Single check entry point | – | fruehlux | diverging | No `tools/check.sh`; the commands are listed in `CLAUDE.md` and run as single steps in CI. |
| Local hooks | `.pre-commit-config.yaml` | Klarflux | adapted | Single tools instead of `tools/check.sh`, plus the personal data scan. |
| File size | `tests/test_module_size.py` | fruehlux | adapted | A test with a list of exceptions instead of `tools/check_file_size.py`. |
| Secret scan | `.github/workflows/ci.yml`, job *Secret and data scan* | sites, DogBot | adapted | gitleaks plus the scan for personal data. |
| Dependency scan, pinned check tools | `tools/install_tools.sh`, CI job *Secret and data scan* | fruehlux | adapted | Trivy only; version and checksum are kept in the script. |
| Dependency updates | `.github/dependabot.yml`, `.github/workflows/dependabot-auto-merge.yml` | Klarflux | adapted | Grouped by update type; patch and minor updates merge automatically on green checks. |
| Branch protection | GitHub settings, ruleset *protect main* | Klarflux | adapted | No file in the repository; required checks carry the Klarflux job names. |
| Quality goals | `docs/development/quality.md` | fruehlux ADR-0016 | adapted | The goals are project-specific. |
| Threat model | `docs/architecture/threat-model.md` | Attention-Matters | adapted | Content is project-specific. |
| Documentation structure | `docs/README.md`, `tools/check_doc_links.py`, `tests/test_doc_links.py` | Klarflux | adapted | Adds the check for links and the documentation map. |
