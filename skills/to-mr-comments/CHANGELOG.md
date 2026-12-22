# Changelog — to-mr-comments

All notable changes to the `to-mr-comments` skill are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this skill adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Each release is tagged `to-mr-comments-v<version>` and published on the [Releases page](https://github.com/SMhdAsadi/my-skills/releases).

---

## [3.2.0] - 2026-12-22

### Added

- **Tags as cues.** `blocker`, `question`, `suggestion`, `follow-up`, `test-gap`, `bug`, `spec-mismatch`, and `refactor` are free-form tags that may be put at the top of a comment whenever they fit, combining freely and omitting the rest. They help a reviewer scanning comments triage quickly; they are not fields, a classification matrix, or a taxonomy to maintain.

---

## [3.1.0] - 2026-12-17

### Changed

- **Two-command CLI (`scripts/gitlab_comments.py`).** Collapsed `target`, `verify`, `preview`, and `post` into `verify` (pure local `git`, auto-detects `--base`, zero network calls) and `post [--dry-run]` (resolves MR metadata via `glab`, enforces the GitLab-only hard stop, verifies `HEAD` and anchors, deduplicates, and posts via stdin).
- **Zero-chore daily workflow (`SKILL.md`).** Removed the `target` pre-flight, mandatory `preview` turn, and `review-concerns.json` handoff; drafting takes one local `verify` call via stdin and posting takes one `post` call after chat approval.

### Removed

- **`cmd_target`, `cmd_preview`, and dead v2 `tests/fixtures/`.**
- **Fence fix in `references/examples.md`.** Example 4 now uses a four-backtick outer fence so the inner `suggestion:-0+0` block renders cleanly.

---

## [3.0.0] - 2026-12-17

### Changed

- **Guideline-driven editorial workflow (`SKILL.md`).** Replaced rigid per-type templates, Jira-style metadata banners (`Type · Kind · Severity · Affects users`), and arbitrary word/title/suggestion-line caps with senior-engineer editorial guidelines that size each comment to the complexity of the finding.
- **Stateless GitLab CLI (`scripts/gitlab_comments.py`).** Replaced `post_comments.py` with a single stateless CLI providing `target`, `verify`, `preview`, and `post` over stdin/file JSON arrays while preserving `HEAD` freshness checks, rename `old_path` detection, `0.9` live-note deduplication, `204 No Content` handling, and `--one` partial retries.
- **Slimmed `_common.py` and `verify_anchors.py`.** Removed state-file, schema, and `verifiedHash` machinery while keeping deterministic hunk/bounds verification and `file`/`mr` anchor support.

### Removed

- **`scripts/comments.py` and `references/comment-model.md`.** Removed the local JSON state machine (`mr-comments-<project>-<iid>.json`), `events[]` audit log, `dropped[]` CLI recording, `pending → approved → posted` state transitions, and hard editorial validators (`60`-char title cap, `120`/`250`-word body cap, `5`-line suggestion cap, `looks_like_evidence()`, `budget.max = 10`, and the `decision × type × confidence` matrix).

---

## [2.3.0] - 2026-11-17

### Added

- **Finding metadata.** Two optional fields describe a finding beyond its workflow type: `kind` (`bug`, `spec-mismatch`, `refactor`) and `affectsUsers` (`true`, `false`, or `null` when unknown). `type` remains the workflow gate (`blocker`, `question`, `suggestion`, `follow-up`, `test-gap`) and `severity` remains the technical scale and render order. When `kind` is non-null, `affectsUsers` is `true` or `false`, or `repro` is non-empty, one compact line renders `type`, `kind`, `severity`, and `affectsUsers`; a 2.2.0 state has none of those opt-in fields, so it renders unchanged. `add` and `update` take `--finding-kind`, `--affects-users` / `--no-affects-users`; `update` also takes `--no-finding-kind`.
- **Reproduction steps.** `--repro-file` stores plain-text steps; the renderer emits a localised `Steps to Reproduce` section only for `kind = bug` or `affectsUsers = true`. `add` rejects a repro without either trigger; `update --no-repro` clears it. No fenced code block wraps the section; only a native `suggestion` block renders as code in GitLab.
- **Resolvable threads.** Posting guidance now states that inline and file anchors become GitLab discussions with a Resolve button, while MR-level notes are not threads.

### Changed

- **Language follows the state.** `post_comments.py` passes `lang` into `body_for`, so the posted text matches the rendered copy. Dedupe compares both the full rendering and a prose-only variant, so a pre-2.3.0 body still matches the same comment without weakening detection of a new note.
- **Clear flags.** `--no-finding-kind` and `--no-repro` clear the opt-in fields; `affectsUsers = null` is accepted as "unknown" rather than failing validation.

### Fixed

- **Persian metadata labels.** The labels use correct ZWNJ, `test-gap` is `کمبود تست` rather than a calque, and `type = blocker` / `severity = blocking` no longer collapse to the same word: `مسدودکننده` and `بحرانی`.

### Removed

- **`priority`.** It duplicated `type = blocker`, which remains the merge gate. The field was never released.

---

## [2.2.0] - 2026-11-05

### Added

- **Pre-certification drops.** `comments.py drop --claim "..." --reason "..." [--source conversation|diff]` records a candidate rejected during harvest or selection directly into `dropped[]`, so "no comment" stays auditable without hand-editing the state file. `drop <id> --reason "..."` still retires an existing comment; passing both an id and `--claim`, or neither, is an error.
- **Rename tracking.** The diff parser maps each renamed or copied destination path to its source, and anchors store `oldPath`. Inline payloads send `old_path` from `oldPath` (falling back to `path`), and file payloads add `old_path` only when the file was renamed. Preview stays free of git subprocesses.
- **`update` field and anchor control.** `--decision`, `--confidence`, `--source`, and mutually exclusive `--long` / `--no-long`, plus `--kind` and MR-level demotion with `--reanchor --kind mr` (or `--reanchor` with no `--path`) when a rebase removes the file from the diff. The comment keeps its id.

### Changed

- **Strict decision and confidence matrix.** `add` and `update` reject `rejected` and `hypothesis` decisions, reject `low` confidence on every comment type, require `agreed` for `blocker`, `suggestion`, `follow-up`, and `test-gap`, and allow `open` only on `question`. The error for a rejected candidate points at `drop --claim`.
- **Verification covers the whole span.** An inline anchor's `line..endLine` must fit inside the file at HEAD and inside a single diff hunk; the hash covers that same span. An empty range list now means "changed, no anchorable new lines" — deleted, binary, or pure-rename — and `file` anchors succeed there without reading the file at HEAD.
- **MR-level note deduplication.** Live notes are compared against inline, summary (`### <title>`), and raw renderings, so a previously posted MR-level note is detected instead of repeated.

### Fixed

- **Deleted-file file anchors** were rejected as `missing` because the verifier required the file at HEAD before checking the anchor kind.
- **Renamed files** sent identical `old_path` and `new_path`, which GitLab rejects for renamed diffs.
- **Out-of-bounds `endLine`** was silently accepted and sliced from the file.
- **HEAD drift.** `add` and `update` stamped the new HEAD while `mr.headSha` stayed old, rendering `0/N anchors verified`; they now refuse until `verify` runs. A clean `verify` updates both `mr.headSha` and `mr.diffRefs.head_sha`.
- **Deduplication gaps.** Dropped comments blocked a replacement at the same anchor and body; edits skipped duplicate detection entirely. Both are now checked against live comments only.
- **Outdated docs.** `AGENTS.md`, `SKILL.md`, and the references still described the removed v1 `--create` / `--publish` draft-note gates.

---

## [2.1.0] - 2026-11-04

### Changed

- **State location:** `tmp/` is now the highest-priority repo scratch directory when git already ignores it, and artifacts live in a skill-owned subdirectory (`tmp/to-mr-comments/`) instead of directly in the scratch directory. This keeps state out of a shared `tmp/` and prevents collisions with project files or other skills. The `.tmp/`, `scratch/`, and `.scratch/` candidates follow the same subdirectory rule; a tracked or unignored `tmp/` is still skipped.

---

## [2.0.0] - 2026-11-04

### Removed

- **GitLab draft notes are gone.** `--create`, `--publish`, `bulk_publish`, `posted.draftNoteId`, and the author-only staging stage no longer exist. Posting is one gate: preview with no flags, explicit `comments.py approve`, then `post_comments.py --post`. Inline and file anchors now create real discussions (`POST .../discussions` with `body` and `position`); MR-level comments keep `POST .../notes` with `body`. The pre-approval status is renamed `draft` → `pending` (legacy values are accepted on read and written back as `pending`), and `update` on an approved comment resets it to `pending`.

### Fixed

- **`glab_json` treats an empty successful write as success.** GitLab answers `204 No Content`; the old parser raised "returned non-JSON output: ''" *after* the note was created, which looked like a failure and invited a duplicate retry. Non-GET responses with an empty body now return `{}`, and a test pins the no-retry behavior.
- **Payload key correctness is enforced by shape.** The removed draft-note builder sent `body` where GitLab required `note`; with the endpoint gone, `/discussions` and `/notes` both take `body`, and the payload tests assert the exact key set.

---

## [1.0.0] - 2026-11-04

### Added

- **Six-phase workflow:** harvest, select, certify, emit, and two independent publish gates. A comment is a claim with evidence, not a thought that survived the conversation.
- **Selection policy:** keep only findings that prevent a reachable defect, break a contract, leave changed behavior untested, create unbounded cost, or were explicitly requested. Everything else is written to `dropped[]` with a reason.
- **`scripts/comments.py`:** the state CLI.
  - `init` (explicit or `--from-mr`), resolving the host, project, IID, base, and `diff_refs`; non-GitLab hosts stop before any comment is generated.
  - `add` validates type, severity, title length, body budget, evidence shape, agreement/confidence rules, suggestion size, duplicates, and the comment budget, then verifies the anchor against `git diff -U3 <base>...HEAD` before writing.
  - `update`, `list` (table and JSON), `verify`, `approve`, `drop`, and `render`.
  - `approve` reuses the triage grammar (`all`, `1, 3`, `skip 2`, `2=APPROVE`) and resets comments that fall out of the new plan.
- **`scripts/verify_anchors.py`:** deterministic diff parsing and anchor verification.
  - Handles omitted hunk counts, multi-hunk diffs, new files, deleted files, renames (including pure renames), and binary diffs.
  - Records a `sha256` of the anchored range; a mismatch is `moved`, never silently accepted.
  - Three anchor kinds: `inline`, `file`, `mr`.
- **`scripts/post_comments.py`:** GitLab transport through `glab api` only.
  - Preview makes zero network calls.
  - `--create` produces author-only draft notes; `--publish` publishes them.
  - Refuses unapproved comments, stale verification, and a HEAD that no longer matches the state, all before the first request.
  - Deduplicates against existing discussions at `path:line` with a 0.9 similarity threshold.
  - Partial batch failures report created draft ids and publish nothing.
- **`mr-comments.md` renderer:** inline and summary modes, severity ordering with MR-level anchors last, collision-safe outer fences, native suggestion blocks, a deterministic footer, and an explicit empty state.
- **Persistent state (`mr-comments-<project>-<iid>.json`):** schema v1 with append-only events, a comment budget, dropped candidates, and per-anchor verification metadata. Never written to a tracked path.
- **`references/comment-model.md`:** schema, anchor kinds, status lifecycle, validation rules, selection policy, privacy rules, and budget semantics.
- **`references/gitlab-recipes.md`:** exact `glab api --input -` payloads for inline, file, and MR-level notes; draft-note lifecycle; dedupe; error table.
- **`references/examples.md`:** four certified comments (`blocker`, `question`, `suggestion`, `test-gap`) and the old LTR comment as a rejected anti-example.
- **Test suite:** 102 stdlib `unittest` cases plus golden fixtures for English, Persian, suggestions, and the empty state. No network or credentials required.

### Design notes

- **JSON first.** The state file, not chat scrollback, is what makes revisions and dedupe possible three turns later.
- **Draft notes are the default staging area.** They are visible only to the author, so a wrong comment can be deleted without notifying the team.
- **`endLine` is display-only.** GitLab's `line_range` payload breaks on rebase and rename; v1 anchors one line and shows the range in prose.
- **Bulk publish is not always safe.** GitLab's bulk endpoint publishes every pending draft, so the script falls back to per-note publishing when the state knows about an unapproved draft.
- **A run with no comments is a valid run.** The dropped table is the evidence that the review happened.
