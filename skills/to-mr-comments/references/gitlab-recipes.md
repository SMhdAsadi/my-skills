# GitLab recipes

Every network call goes through `glab api`. No direct HTTP, no `gh`. `scripts/gitlab_comments.py` builds these commands; this page exists so a human can debug or run them by hand.

---

## Resolve the target

```bash
git remote get-url origin                       # host + group/project
git rev-parse --abbrev-ref HEAD                 # source branch
git rev-parse HEAD                              # head SHA for verification
```

Platform check, hardest first:

```bash
glab auth status --hostname gitlab.example.com
glab api --hostname gitlab.example.com version
```

If neither confirms GitLab, stop. A host that merely *looks* self-hosted is not evidence.

Discover the MR from the current branch:

```bash
glab api --hostname gitlab.example.com \
  "projects/team%2Fapi/merge_requests?source_branch=feat%2Fslider&state=opened&per_page=1"
```

The project path is URL-encoded (`team/api` → `team%2Fapi`). Keep the IID, not the global id: every endpoint below uses `/merge_requests/<iid>`.

Read the MR metadata:

```bash
glab api --hostname gitlab.example.com "projects/team%2Fapi/merge_requests/2340"
```

Use `diff_refs.base_sha`, `diff_refs.start_sha`, `diff_refs.head_sha`, `web_url`, and `target_branch`. Those SHAs are what GitLab uses to place a diff note; a local `HEAD` that differs from `head_sha` means the branch moved and the position may be rejected.

---

## Payloads

`glab api --input -` sends `application/json`. Bracketed form fields (`position[new_line]=118`) are not parsed for POST bodies, so always pass nested JSON.

### Inline discussion note

```json
{
  "body": "Blocking: `panGesture.onChange` dispatches `scheduleOnRN` on every pan tick…",
  "position": {
    "base_sha": "1111111",
    "start_sha": "2222222",
    "head_sha": "abc1234",
    "position_type": "text",
    "old_path": "src/components/VSlider/VSlider.tsx",
    "new_path": "src/components/VSlider/VSlider.tsx",
    "new_line": 118
  }
}
```

```bash
glab api --hostname gitlab.example.com --method POST \
  "projects/team%2Fapi/merge_requests/2340/discussions" \
  --input - < payload.json
```

The discussions endpoint takes the note text under `body` (not `note`).

Inline and file notes are GitLab **discussions** and carry a Resolve button. MR-level notes are not resolvable threads; when a Resolve button is required, use an `inline` or `file` anchor instead of `mr`.

Rules:

- `old_path` and `new_path` are both required. They are equal unless the diff renames or copies the file; for a rename, `gitlab_comments.py` detects the pre-rename path from `git diff` and sends it as `old_path`.
- An added or context line uses `new_line` only. Deleted lines are anchored with a `file` note instead.
- `line_range` / `line_code` are deliberately not used (see below).

### File note

```json
{
  "body": "No caller imports `legacyHelper` anymore; safe to drop.",
  "position": {
    "base_sha": "1111111",
    "start_sha": "2222222",
    "head_sha": "abc1234",
    "position_type": "file",
    "new_path": "src/legacy/helpers.ts"
  }
}
```

The file must appear in the MR diff. A binary file, a deleted file, or a pure rename is a valid `file` anchor and never an `inline` one — that is why the verifier checks the changed-file set rather than the file at `HEAD`. When the diff renamed the file, the payload also carries `"old_path": "<pre-rename path>"`; an unrenamed file keeps the minimal two-field shape.

A file note also goes to `/discussions`; only the position differs.

### MR-level note

MR-level comments have no position, so they use the notes endpoint:

```bash
glab api --hostname gitlab.example.com --method POST \
  "projects/team%2Fapi/merge_requests/2340/notes" \
  --input - < note.json
```

```json
{ "body": "Question: Should the new feature flag stay public in this release?" }
```

MR-level notes go through the same dedupe check as discussions.

---

## Posting

One gate: explicit approval in chat, then `post`.

```bash
# Optional dry-run: prints the exact endpoint and payload per comment.
python3 scripts/gitlab_comments.py post --dry-run --head abc1234 <<'EOF'
[...]
EOF

# Post every approved comment via stdin.
python3 scripts/gitlab_comments.py post --head abc1234 <<'EOF'
[...]
EOF

# Retry a single comment after a partial failure.
python3 scripts/gitlab_comments.py post --head abc1234 --one C2 <<'EOF'
[...]
EOF
```

`post` refuses unless `HEAD` matches `--head` (if provided) and every anchor verifies at `HEAD`. A comment whose near-identical discussion is already live is skipped, not repeated.

**A 204 is success.** GitLab answers `204 No Content` for a write that returns no body. `glab_json` returns `{}` for that case so it is treated as success rather than a parse error that invites a duplicate retry.

The response tells you where the note landed:

- `/discussions` → `{ "id": "<discussion-id>", "notes": [{ "id": <note-id>, … }] }`
- `/notes` → `{ "id": <note-id>, … }`

Print `#note_<note-id>` against the MR's `web_url`.

---

## Dedupe

Fetch existing discussion notes, paginated:

```bash
glab api --hostname gitlab.example.com \
  "projects/team%2Fapi/merge_requests/2340/discussions?per_page=100&page=1"
```

Flatten every `discussions[].notes[]`, skipping notes where `system` is true: system notes are join/rename events, not review comments.

A note is comparable when `position.new_path` / `position.new_line` match the comment's anchor (or both are `None` for MR-level notes). Normalize before comparing:

1. Lowercase.
2. Strip Markdown punctuation: `#`, `*`, backticks, `>`, brackets, `_`, `~`.
3. Replace remaining punctuation with spaces.
4. Collapse whitespace.

A `difflib.SequenceMatcher` ratio of **0.9 or higher** is treated as the same finding and skipped.

---

## Native suggestion syntax

A suggestion is a fenced block with the `suggestion` language tag:

````markdown
```suggestion:-0+0
if (max > min) {
  apply(value);
}
```
````

- `-0` is the number of lines above the anchor to replace.
- `+0` is the number of lines below the anchor to replace.
- Keep replacement blocks readable; larger refactors belong in prose.

---

## Error table

| Status / symptom | Meaning | Action |
|---|---|---|
| `400 Bad Request` on create | The position is not in the diff, or a SHA or `old_path` is stale/wrong. | Re-run `gitlab_comments.py verify`, re-anchor, or demote to `file`/`mr`. Never retry unchanged. |
| `401` / `403` | Missing or under-scoped token. | Report the exact command. The token needs `api` scope for the target host. Do not retry. |
| `404` | Wrong project path, IID, or host. | Pass `--host`, `--project`, or `--iid` explicitly; check the URL-encoded project path. |
| `409` / `422` | Duplicate note, locked MR, or invalid body. | Report the comment id and the response body. Do not loop. |
| `204 No Content` on a write | The write succeeded with no body. | Treat as success; never retry. |
| `glab: command not found` | CLI unavailable. | Copy-paste the verified comments directly from chat. |
| Non-JSON output | A proxy or auth page answered instead of the API. | Treat as an error; print the first 200 characters. |

---

## Why not `line_range`

GitLab supports `position[line_range]` for multi-line notes, but the payload needs both start and end line codes tied to a specific diff version. Those codes break on rebase, rename, and whitespace-only changes. `gitlab_comments.py` sends `new_line` for the start line while `verify` checks the full `line..end_line` span against the diff hunk.
