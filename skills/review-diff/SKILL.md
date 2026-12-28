---
name: review-diff
description: "Audit a branch, diff, or PR/MR against the real codebase and produce a concise Decision Brief before drafting review comments. Use when reviewing changes for bugs, design flaws, and hard-to-reverse seams."
license: MIT
metadata:
  author: SMhd
  version: "1.0.0"
  tags:
    - git
    - code-review
    - review
---

# Review Diff

Usage: `/review-diff [BRANCH_NAME | PR_OR_MR_LINK]`

First identify this repository's actual stack, runtime, architecture, and exact dependency versions from its manifests, configs, and lockfiles, then act as a senior engineer specialized in that exact stack.

I am reviewing these changes against the provided `BRANCH_NAME` or `PR_OR_MR_LINK` (or the branch's default target if omitted). Do NOT trust the PR/MR description, spec, or author's framing as source of truth.

Audit the changes against the actual codebase and installed dependencies, and give me a concise **Decision Brief** (do not walk me through every file):

1. **Verdict**: Approve / Needs minor fixes / Needs changes / Rethink approach.
2. **Premise & Design Check**: Is this solving the right problem? Is anything over-engineered, treating a symptom, or ignoring a simpler native/existing solution?
3. **Concrete Bugs & Runtime Risks**: Only evidence-backed issues verified against real files, callers, and installed dependencies (cite exact `file:line`). Skip linter/formatter/nitpicks.
4. **Hard-to-Reverse Seams**: List the 0–3 specific lines/files (if any) that *I* should personally read because they change architecture, schemas, shared primitives, or critical flows.
5. **Questions for the Author**: Unverified assumptions, missing measurements, or trade-offs I should ask about.

Wait for my decisions before drafting any review comments.
