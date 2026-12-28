# Changelog

## [1.0.0] - 2026-12-28

### Added

- Initial public release of `review-diff` (`/review-diff [BRANCH_NAME | PR_OR_MR_LINK]`).
- Dynamic stack grounding: infers the repository's language, framework, runtime, and exact dependency versions from manifests, configs, and lockfiles before auditing.
- 5-section skeptical **Decision Brief** (Verdict, Premise & Design Check, Concrete Bugs & Runtime Risks, Hard-to-Reverse Seams, Questions for the Author) with a human decision gate before drafting review comments.
