# To GitLab MR Comments (`to-mr-comments`)

[![Agent Skills Standard](https://img.shields.io/badge/Agent%20Skills-Standard-0A84FF?style=flat-square)](https://agentskills.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](../../LICENSE)

Turns a review conversation or a branch diff into **focused, evidence-backed GitLab MR comments** — verified against `git diff <base>...HEAD`, previewed with exact payloads, and posted safely via `glab api` after explicit approval.

---

## Architecture (v3.0.0)

`to-mr-comments` separates editorial judgment from GitLab mechanics:

1. **Editorial judgment (`SKILL.md` + LLM):** Decides what is worth commenting on, writes natural senior-engineer prose sized to the complexity of the finding, and iterates directly in chat without arbitrary word caps or metadata banners.
2. **Deterministic GitLab mechanics (`scripts/gitlab_comments.py` + `scripts/verify_anchors.py`):** Stateless, stdlib-only Python CLI with two commands (`verify` and `post [--dry-run]`) that verifies anchors against `git diff <base>...HEAD`, detects renames (`old_path`/`new_path`), deduplicates against live MR discussions, and posts via `glab api`.

---

## Key Features

- **Zero local state files** — no JSON state machines, no temp-file CRUD, no status lifecycles. Revisions happen directly in chat.
- **Anchors verified at `HEAD`** — inline `line..end_line` spans must fall inside one diff hunk and inside the file at `HEAD`; deleted, binary, and pure-rename files use `file` or `mr` anchors.
- **Rename-aware** — detects pre-rename paths from `git diff` and includes `old_path` in GitLab discussion payloads.
- **Resolvable threads** — `inline` and `file` anchors post to `/discussions` (with a Resolve button); `mr` comments post to `/notes`.
- **Safe posting gate** — `post` checks `HEAD`, re-verifies all anchors, enforces the GitLab-only hard stop, skips near-identical live notes (≥0.9 similarity), and handles `204 No Content` without retrying (`--dry-run` inspects payloads without posting).
- **GitLab-only, on purpose** — `glab api` is the sole transport; non-GitLab hosts are rejected before posting.

---

## Quickstart

```bash
npx skills add SMhdAsadi/my-skills@to-mr-comments
```

Inside the repository you are reviewing:

```bash
# 1. Verify candidate anchors locally via stdin (zero network calls)
python3 scripts/gitlab_comments.py verify <<'EOF'
[{"id": "C1", "path": "src/foo.ts", "line": 42, "body": "..."}]
EOF

# 2. Post after explicit user approval (or add --dry-run to inspect payloads)
python3 scripts/gitlab_comments.py post --head <sha> <<'EOF'
[{"id": "C1", "path": "src/foo.ts", "line": 42, "body": "..."}]
EOF
```

---

## Requirements

| Tool | Version | Needed for |
|---|---|---|
| `git` | 2.0+ | Diff parsing and anchor verification |
| Python | 3.10+ | The stateless helper scripts (stdlib only) |
| `glab` | 1.40+ | `post` and live dedupe |

No `glab`? Local `verify` and copy-paste from chat still work with zero network calls.

---

## Limitations

- GitLab only. GitHub, Bitbucket, Gitea, and Azure DevOps are not supported.
- One MR per run.
- Multi-line `line_range` anchors are out of scope; `verify` checks the full `line..end_line` span while the GitLab discussion anchors at `line`.
- It writes comments about code; it does not apply fixes or reply to existing threads (use [`mr-comment-triage`](../mr-comment-triage/) for that).

## Related Skills

| Skill | Relationship |
|---|---|
| [`mr-comment-triage`](../mr-comment-triage/) | The other direction: consume existing review threads and answer them. |
| [`review-walkthrough`](../review-walkthrough/) | Before writing comments: understand your own diff. |
| [`better-persian`](../better-persian/) | Persian register and orthography for RTL comments. |
