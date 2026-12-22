---
name: to-mr-comments
description: "Turns a review conversation or branch diff into a small set of verified, copy-pasteable GitLab merge request comments. Verifies anchors at HEAD, avoids duplicates, and posts safely via glab after explicit approval. Use when the user wants to write MR comments, turn review findings into comments, or post a review."
license: MIT
compatibility: "git >= 2.0; glab >= 1.40 (only for posting)"
metadata:
  author: SMhd
  version: "3.2.0"
  tags: [git, gitlab, code-review, merge-requests, developer-tools]
---

# To GitLab MR Comments

Turn a review conversation or branch diff into focused, well-argued GitLab MR comments grounded in `HEAD`, verified against the diff, and safe to post.

## Core Invariants

1. **Evidence first.** Every comment is a claim backed by concrete facts read at `HEAD` (file/line, call path, measurement, or reproduction). Never emit unverified guesses.
2. **Verify anchors at `HEAD`.** Inline lines (`line..end_line`) must fall inside a single hunk of `git diff <base>...HEAD`. Never guess moved lines; re-anchor or demote to `file` or `mr`.
3. **Explicit approval before posting.** Wait for explicit approval in chat before running `post`.
4. **User-owned decisions.** Reflect what the user agreed on. Open questions become genuine questions; rejected ideas and low-confidence hunches are never emitted.
5. **No leaks.** Never copy credentials, tokens, customer data, internal URLs, or private chat quotes into a comment.

---

## Workflow

### 1. Harvest & Select

Read sources in order: **the conversation first, then `git diff <base>...HEAD`** if anything was missed.

Keep a finding only if it passes at least one bar:
- Prevents a reachable defect (crash, data loss, race, wrong output).
- Breaks a stated contract or invariant.
- Leaves changed behavior meaningfully untested.
- Introduces unbounded cost (per-frame work, N+1, leak, retry storm).
- Was explicitly requested by the user.

Skip linter/formatter style nits, preferences with no stated consequence, unbounded repo-wide audits, already-resolved threads, and hunches without evidence. Dedupe by root cause, merge minor nits, and aim for a focused set (typically ≤5–8). Mention skipped items briefly in chat (2–4 bullets) only when useful.

### 2. Draft & Verify

1. Re-read the target lines in the working tree at `HEAD` (never rely only on a diff summary).
2. Draft each comment following the **Editorial Guidelines** below.
3. Pipe the candidate JSON array via stdin to `verify` (zero network calls, auto-detects base unless `--base` is passed):

```bash
python3 scripts/gitlab_comments.py verify <<'EOF'
[
  {"id": "C1", "path": "src/foo.ts", "line": 42, "end_line": 48, "body": "..."}
]
EOF
```

(`kind` defaults to `inline` if `path` + `line` are set, `file` if only `path`, `mr` if neither. Deleted files, binary files, and pure renames require `file` or `mr`. Re-anchor or demote any `out-of-diff` / `missing` result.)

### 3. Present & Revise

Present each comment directly in chat as a clean, copy-pasteable block with its verified `path:line` anchor, followed by a short footer (count, verified `HEAD` short SHA, language). Iterate directly in chat ("expand C2", "drop C3", "make C1 a question", "rewrite in Persian").

### 4. Post (only when asked)

Once the user explicitly approves in chat ("post all", "post C1 and C3", etc.), pipe the approved comments via stdin to `post`:

```bash
python3 scripts/gitlab_comments.py post --head <head_sha> <<'EOF'
[...]
EOF
```

`post` enforces the GitLab-only hard stop (stopping on GitHub, Bitbucket, Gitea, Azure, or unconfirmed hosts), resolves the MR via `glab`, verifies `HEAD` and anchors, skips near-identical live notes (≥0.9 similarity), and prints `#note_<id>` links. Pass `--dry-run` only if the user asks to inspect raw API payloads first, or `--one C2` to post/retry a single comment.

---

## Editorial Guidelines

- **Size to the problem, not a word count.** A mechanical fix can be two lines; a race condition, architectural trade-off, or subtle bug should include enough context (call path, failure mode, or repro) that the author does not have to guess.
- **Sound like a senior teammate, not a form or linter.** No multi-field metadata banners. Lead with the issue or question, weave in concrete code or measurements naturally, and state the consequence or ask what is intended.
- **Tags as cues (optional, at the top of the comment).** Treat these as free-form tags, not fields or a classification to fill in: `blocker`, `question`, `suggestion`, `follow-up`, `test-gap`, `bug`, `spec-mismatch`, `refactor`. Put any that fit at the start of the comment — combine freely (e.g. `blocker · bug:`, `question · spec-mismatch:`), omit the rest, and add none when no tag helps. They are glanceable cues so a reviewer scanning the comments can triage quickly, not a taxonomy to maintain.
- **One concern per thread.** Split unrelated issues.
- **Suggestions & repro steps:** Use GitLab ` ```suggestion:-0+0 ` blocks when clearer than prose; include brief numbered repro steps + `Expected:` / `Actual:` for non-obvious or user-visible bugs.
- **Confidence → tone:** High confidence → direct recommendation; open/uncertain → genuine question without an embedded lecture; low confidence → do not comment.

---

## Language

Match the user's prompt language. For Persian, load `better-persian` if available; otherwise apply ZWNJ (`نیم‌فاصله`), Persian glyphs (`ی`, `ک`), backticked Latin identifiers/paths/commands, a native Persian word at the start of every RTL line, and no redundant English translations in parentheses.

---

## References

- [`references/examples.md`](references/examples.md) — four natural comment examples and one rejected anti-example.
- [`references/gitlab-recipes.md`](references/gitlab-recipes.md) — `glab api` payloads, discussions vs. notes, renames, dedupe, and error handling.
