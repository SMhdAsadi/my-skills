# Review Walkthrough (`review-walkthrough`)

[![Agent Skills Standard](https://img.shields.io/badge/Agent%20Skills-Standard-0A84FF?style=flat-square)](https://agentskills.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](../../LICENSE)

An **Anti-Fatigue Review Walkthrough Generator and On-Demand Review Co-Pilot** for AI agents, designed to maximize the depth, clarity, and speed of **human** code reviews.

---

## The Problem

Most AI code review tools dump static lints, nitpicks, or an overwhelming wall of academic text and pass/fail badges across an entire diff. When reviewing pull requests, human reviewers experience:

1. **Reading Fatigue**: Verbose formal reports with academic jargon, disclaimer banners, ASCII diagrams, and multi-row tables that stretch the scrollbar.
2. **Reviewer Blindness**: Glossing over subtle bugs or `Heads Up` risks buried in pages of fluff or dumped upfront before any code has been read.
3. **Loss of Flow**: Trying to parse 20+ files across disconnected horizontal layers or cramped wizard cards instead of cohesive workflows.

Interactive chat walkthroughs introduce problems of their own: turn-by-turn gating that fights asynchronous review habits, and trimmed code hunks trapped in a chat window — a far worse reading surface than the reviewer's own IDE, where surrounding context is one keystroke away.

## The Solution

`review-walkthrough` acts as a **lean, practical review co-pilot**. It analyzes the branch diff once, writes a structured JSON document (`review-walkthrough.json`, Schema v3) as the single source of truth, and deterministically generates both a vertical **Review Walkthrough** markdown file (`review-walkthrough.md`) and a scrollable, single-column **HTML companion** (`review-walkthrough.html`) via `scripts/build-walkthrough.py`. The reviewer reads at their own pace side-by-side with their native IDE or diff viewer, jumps straight into real code via multi-IDE deep links or 1-click Copy Path buttons, and calls on the agent only for emergent questions — answered through neutral, both-hypotheses code investigation.

---

## Key Features

- **Vertical Slice Architecture**: Organizes changes by workflow or sub-change (`Vertical Slices`, ~5–6 `core` files per slice) rather than horizontal technical layers. Each slice pairs a flow-oriented explanation, line-anchored `Heads Up` notes up front, tiered `Core Files` vs. collapsed `Supporting & Tests` (including optional `testSummary`), and practical `QA Check` scenarios right where they apply.
- **Scrollable HTML Companion**: A self-contained, single-column scrollable HTML document (< 48 KB) with a non-sticky top header (displaying code-only headline stats excluding `Skim List`, with `· N skim` and a `rawStats` hover tooltip), a `.wrap`-width sticky global progress strip (`.gl-strip`, `position: sticky; top: 0`) carrying a compact `Reviewed: X/Y` `Core Files` badge and `2px` bottom progress track, and zero `position: fixed` bars or bottom footer. `Overview` and `Cross-Cutting` start expanded (manual collapse persisted in `rw-collapsed:<headSha>`), while `Vertical Slices` start collapsed as a compact scannable index with a tri-state header checkbox (`Core Files` bulk toggle) and inset-filled progress pills showing `core`, `supporting`, and `heads up` counts with `--add` green completion highlights (manual expansion persisted in `rw-expanded:<headSha>`). Full-header tap targets stick cleanly beneath `.gl-strip` while scrolling an open card, One Light / One Dark Pro themes adapt automatically, and printing resets sticky headers and the progress strip to static and expands all sections.
- **Collapsed-by-Default `Inline Diff` Previews**: Clicking any `Files` or `Heads Up` `.ref-pill` directly toggles its range-scoped `Inline Diff` in place (with secondary `Open in IDE` and `Copy Path` icon buttons beside it, highlighting `.ref-pill.open` when expanded)—featuring a sticky collapsible diff header (`.df-bar` stacked under `.sl-h`), similarity-paired modified lines (`~` and intra-line highlights), lightweight extension-aware syntax highlighting, non-wrapping `dir="ltr"` scrolling, and a synced **Unified / Split** toggle (`rw-diff-view`) that widens the container up to `1280px` on desktop while keeping prose at `70ch` and auto-forcing `Unified` for completely `added`/`deleted` files. Oversized (> 400 lines / 32 KB per file or 300 KB total) and binary files fall back cleanly to IDE deep links, while `review-walkthrough.json` and `review-walkthrough.md` stay diff-free.
- **Multi-IDE & 1-Click Copy**: Deep links for **VS Code**, **Cursor**, **Windsurf**, **Zed**, **Android Studio**, **GoLand**, and **JetBrains** (`idea://`), selectable in the top header and remembered across sessions. Dedicated 1-click `Open in IDE` and `Copy Path` (`path:line`) icon buttons sit next to every reference pill and every `Skim List` row for terminal or custom editors.
- **Full RTL & Persian Support**: Offline-first, lightweight font stack (`local("Vazirmatn")` + system UI fonts) scoped strictly to Persian (`lang="fa"`), direction-aware arrows (`←`), unified conversational prose across Markdown and HTML, and isolated Latin identifiers so paths and flags never scramble.
- **Qualitative Anti-Fatigue Scaling**: No rigid numeric caps or filler items. Single-slice trivial diffs omit duplicate `Overview` prose; clean refactors omit empty `Heads Up` and `QA Check` sections; complex changes scale naturally.
- **Collapsed `Skim List` & `Cross-Cutting` Section**: Lockfiles, docs, and generated artifacts tuck into a collapsed `<details>` `Skim List` inside `Overview`. Multi-slice `Heads Up` risks and end-to-end `QA Check` flows live cleanly in an optional `Cross-Cutting` closing section.
- **Split Recommendation**: For oversized diffs, suggests splitting the PR inside `Overview` before generating the full walkthrough.
- **Base Ref Pinning & Staleness Detection**: Pins `HEAD` at walkthrough generation time and re-checks it during review, offering to regenerate both files after a rebase or amend.
- **Persistent Review Concerns**: Tracks review findings, open questions, and agreed resolutions in `<storage-dir>/review-concerns.json`, providing a deterministic single source of truth across long sessions and compactions.
- **Progressive Tooling**: Uses graph/structural MCP tools when available; degrades gracefully to git and grep when not.
- **Anti-Bias Q&A**: Emergent questions are investigated directly in-context under a both-hypotheses mandate, never by confirming a predetermined answer.
- **Zero Unsolicited Output**: No automatic sign-off recaps or PR comments — logged findings in `review-concerns.json` are compiled into a ready-to-post markdown block only on explicit request.
- **Antigravity Artifact Preview**: When used in Antigravity, also publishes `review-walkthrough.html` as a user-facing Artifact so it renders interactively in the Artifacts pane instead of opening in code mode (while keeping OpenCode and other harnesses unchanged).

---

## How to Trigger

In any compatible AI assistant (Claude Code, Cursor, OpenCode, Codex, Antigravity), use natural phrases like:

- *"Walk me through the changes on this branch"*
- *"Can you give me a guided code review?"*
- *"Review this PR against main"*
- *"Generate a review walkthrough for this diff"*

---

## The HTML Companion

Structured JSON (`review-walkthrough.json`, Schema v3) is the single source of truth; both Markdown and HTML are compiled in lockstep via `scripts/build-walkthrough.py`:

| Walkthrough section | HTML component |
| :--- | :--- |
| Header (title, IDE/diff-view/theme toggles, branches, code-only stats, `headSha`, `.md` file) + Sticky Global Progress Strip (`.gl-strip`) | Non-sticky top `<header>` (`· N skim` + `rawStats` tooltip) followed by a `.wrap`-width sticky `.gl-strip` (`Reviewed: X/Y` badge + `2px` bottom progress track) |
| `Overview` (optional summary, `affects`, optional `split`, collapsed `Skim List`) | Collapsible `.card.ov` (open by default, sticky `.sl-h` header, `rw-collapsed:<headSha>` persistence, `<details class="skim">` with IDE/Copy actions) |
| Each `Vertical Slice` (summary, `Heads Up`, `Core Files` checklist, `Supporting & Tests` drawer, `QA Check`) | Collapsible `.card.slice` (collapsed by default, sticky `.sl-h` header with tri-state `.sl-chk` bulk toggle and inset-filled `.sl-prog` pill for `core`/`supporting`/`heads up` counts, `rw-expanded:<headSha>` persistence) |
| `Cross-Cutting` (multi-slice `Heads Up` and end-to-end `QA Check`) | Optional closing `.card.cc` (open by default, sticky `.sl-h` header, inset-filled `.sl-prog` badge when `qa` is non-empty, `rw-collapsed:<headSha>` persistence) |

How it works:

- The skill authors `review-walkthrough.json` and invokes `scripts/build-walkthrough.py`, which validates the JSON against Schema v3, enriches git metadata and resolves paths against `git diff --name-only`, computes code-only headline stats excluding `Skim List`, and compiles both `review-walkthrough.md` and `review-walkthrough.html`.
- Editor links support VS Code, Cursor, Windsurf, Zed, Android Studio, GoLand, and JetBrains (`idea://`), constructed from `git rev-parse --show-toplevel`. Reviewers can switch editors using the header dropdown or click Copy Path for terminal workflows.
- The template (`assets/walkthrough-template.html`) is lean (< 48 KB) and completely self-contained. Base64 font bloat has been replaced with `local("Vazirmatn")` and native system font stacks.
- The full spec (design tokens, wording and RTL rules, JSON Schema v3, editor links, verification) is in [`references/html-walkthrough.md`](references/html-walkthrough.md).

---

## Lifecycle

```mermaid
flowchart TD
    A[Inspect Git Diff & Pin HEAD] --> B[Diff & Vertical Slice Analysis]
    B --> C[Author review-walkthrough.json & review-concerns.json]
    C --> C2[Execute build-walkthrough.py: Render MD & HTML]
    C2 --> D[Chat Briefing: Deliverable Paths + Vertical Slices]
    D --> E[Standby: Reviewer Reads Real Code in Their IDE]
    E --> F{Reviewer Input}
    F -- "simple clarification" --> G1[Direct Answer in Context]
    G1 --> E
    F -- "deep code question" --> G2[Direct Both-Hypotheses Investigation]
    G2 --> G3[Update review-concerns.json]
    G3 --> E
    F -- "push / amend / rebase" --> H[Staleness Check: Regenerate Walkthrough + HTML]
    H --> C
    F -- "explicit request" --> I[Compile review-concerns.json into PR Comment]
    I --> E
```

---

## Installation

### Via Vercel Skills CLI
```bash
# Install directly from GitHub
npx skills add SMhdAsadi/my-skills@review-walkthrough

# Or install globally
npx skills add SMhdAsadi/my-skills@review-walkthrough --global
```

### Manual Installation
Copy or symlink `skills/review-walkthrough` into your agent harness's designated skills folder:

- **Claude Code**: `~/.claude/skills/` or project `.claude/skills/`
- **OpenCode**: `~/.opencode/skills/` or `.opencode/skills/`
- **Antigravity / Gemini CLI**: `~/.gemini/config/skills/`
- **Codex / Generic Agents**: `~/.agents/skills/`

---

## Versioning & Releases

This skill follows [Semantic Versioning](https://semver.org). Every release is:

- tagged in git as `review-walkthrough-v<version>`,
- published with notes on the [GitHub Releases page](https://github.com/SMhdAsadi/my-skills/releases),
- and recorded in [CHANGELOG.md](CHANGELOG.md).

The skills CLI installs the default branch (latest) by default. To pin a specific version, install from the tag URL:

```bash
# Latest (tracks main)
npx skills add SMhdAsadi/my-skills@review-walkthrough

# Pinned to v4.6.1
npx skills add https://github.com/SMhdAsadi/my-skills/tree/review-walkthrough-v4.6.1
```

Note: in `owner/repo@review-walkthrough`, the `@` suffix selects the *skill*, not a version — version pinning is done via the tag URL above. The current version is also recorded in `SKILL.md` under `metadata.version` (informational, per the Agent Skills spec).

---

## File Structure

```
skills/review-walkthrough/
├── SKILL.md                      # Agent instructions (Agent Skills format)
├── README.md                     # Human-facing documentation (this file)
├── CHANGELOG.md                  # Version history (Keep a Changelog)
├── assets/
│   └── walkthrough-template.html # Lean static scrollable HTML companion template (< 48 KB)
├── scripts/
│   ├── build-walkthrough.py      # Forward generator: compiles JSON -> MD & HTML
│   ├── build-html.py             # Backwards-compatible delegation shim
│   ├── walkthrough_schema.py     # Schema v3 validator and path safety checks
│   └── walkthrough_generator.py  # Vertical Markdown and HTML compilation logic
└── references/
    ├── review-rubric.md          # Vertical slicing heuristics, Heads Up formulation, investigation templates
    └── html-walkthrough.md       # HTML companion spec: layout, wording, RTL, Schema v3, editor links
```

---

## License

This skill is distributed under the [MIT License](../../LICENSE).
