---
name: triage-review-comments
description: "Audit unresolved PR/MR review comments against the real codebase and produce a concise Triage Brief before editing code or replying. Use when triaging code review feedback or deciding which comments to fix, push back on, or defer."
license: MIT
metadata:
  author: SMhd
  version: "1.0.0"
  tags:
    - git
    - code-review
    - triage
---

# Triage Review Comments

Usage: `/triage-review-comments [BRANCH_NAME | PR_OR_MR_LINK]`

First identify this repository's actual stack, runtime, architecture, and exact dependency versions from its manifests, configs, and lockfiles, then act as a senior engineer specialized in that exact stack.

I am addressing review comments on this branch/PR/MR (target from the provided `BRANCH_NAME` or `PR_OR_MR_LINK`, or inferred from the current branch if omitted). Do NOT blindly accept review comments as correct or rush to implement them.

Audit each unresolved comment against the actual codebase, callers, and installed dependencies, and give me a concise **Triage Brief** (group trivial/related comments; do not repeat the full thread):

1. **Verdict per Comment**: `Fix` / `Fix differently` / `Push back` / `Clarify` / `Defer to follow-up` (one-line reason).
2. **Premise & Root-Cause Check**: Is the reviewer right about the symptom, or did they miss a constraint in our stack/codebase? If valid, does it expose a deeper bug or a simpler native/existing fix than what they suggested?
3. **Proposed Changes & Blast Radius**: For accepted fixes, the exact `file:line` and concrete change — plus any callers, edge cases, or runtime risks the fix could affect.
4. **Scope Creep & Hard-to-Reverse Seams**: Flag any comment that would alter shared primitives, schemas, public contracts, or expand scope beyond the change's goal (and whether to push back or split into a follow-up).
5. **Draft Pushback / Clarifications**: For `Push back` or `Clarify` items, give me the short, evidence-backed reasoning (`file:line`, installed dependency source, or runtime behavior) I can reply with.

Wait for my approval on each item before editing any code, committing, or drafting/posting review replies.
