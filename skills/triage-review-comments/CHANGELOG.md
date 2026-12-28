# Changelog

## [1.0.0] - 2026-12-28

### Added

- Initial public release of `triage-review-comments` (`/triage-review-comments [BRANCH_NAME | PR_OR_MR_LINK]`), replacing the GitLab-only `mr-comment-triage` skill with a lightweight, forge-agnostic Triage Brief workflow.
- Dynamic stack grounding: infers the repository's language, framework, runtime, and exact dependency versions from manifests, configs, and lockfiles before auditing.
- 5-section skeptical **Triage Brief** (Verdict per Comment, Premise & Root-Cause Check, Proposed Changes & Blast Radius, Scope Creep & Hard-to-Reverse Seams, Draft Pushback / Clarifications) with an explicit approval gate before editing code, committing, or replying.
