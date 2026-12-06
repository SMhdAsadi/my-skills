# Changelog — review-walkthrough

All notable changes to the `review-walkthrough` skill are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this skill adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Each release is tagged `review-walkthrough-v<version>` and published on the [Releases page](https://github.com/SMhdAsadi/my-skills/releases).

---

## [4.7.0] - 2026-12-06

### Added

- **Antigravity HTML Artifact Output (`SKILL.md`):** Added an Antigravity-only step (`4e`) instructing the agent to also publish the generated `review-walkthrough.html` as a user-facing Artifact (`write_file` with `ArtifactMetadata: { UserFacing: true, RequestFeedback: false }`) and link it in the Chat Briefing (`Section 5`) and staleness regeneration (`Section 6`), so Antigravity renders the interactive walkthrough in its Artifacts preview pane instead of opening workspace `.html` files in code mode. Other harnesses (OpenCode, Codex, Cursor) are unaffected and continue using `<storage-dir>/review-walkthrough.html` directly.

## [4.6.1] - 2026-12-01

### Changed

- **Sticky Global Progress Strip (`.gl-strip`)**: Moved the global `Core Files` review counter (`.gl-prog`, styled as a compact `inline-end` badge) and `2px` progress track out of `.hdr` onto a dedicated `.wrap`-width sticky strip (`.gl-strip`, `position: sticky; top: 0; z-index: 3; background: var(--bg)`) placed between `<header class="hdr">` and `<main>`, keeping `.hdr` non-sticky without duplicating `.gl-prog`.
- **Stacked Sticky Offsets & Print Cleanup**: Synced `--gl-h` from `.gl-strip.offsetHeight` onto `#app`, stacked `.sl-h` at `top: var(--gl-h, 0px)` and `.df-bar` at `top: calc(var(--gl-h, 0px) + var(--sl-h, 66px))`, and reset `.gl-strip` to `position: static` in `@media print`.

## [4.6.0] - 2026-12-01

### Added
- **Tri-State Slice Header Checkbox (`walkthrough-template.html`):** Added `<input type="checkbox" class="sl-chk">` at the `inline-start` of every `Vertical Slice` header (`.sl-h`, sibling before `.sl-tog`) synced exclusively with that slice's `Core Files` checkboxes (`rw-files:<headSha>`). Supports unchecked (`0/N`), indeterminate (`1..N-1`), and checked (`N/N`) states, bulk-toggles all `Core Files` in the slice (without affecting `QA Check` checkboxes or collapsing/expanding the card), and stays disabled on `0`-core slices.
- **Progress Pill Inset Fill & Completion Highlight (`walkthrough-template.html`):** Enhanced `.sl-prog` badges on both `Vertical Slices` (`Core Files`) and `Cross-Cutting` (`QA Check`) with a directional `inline-start` inset progress fill (`--p` via `::before`, respecting RTL/LTR) and a `--add` green completion highlight (`.sl-prog.done`) when `100%` checked.
- **Global Header Review Progress Indicator (`walkthrough-template.html`):** Added a localized `Core Files` aggregate counter (`Reviewed: X/Y` / `بررسی‌شده: X/Y` with `tabular-nums` in `.gl-prog`) to the top `<header class="hdr">` metadata line and a `2px` progress track along the header's bottom divider (`.hdr::after`, filling from `inline-start` in `--accent` and shifting both track and counter to `--add` green via `.hdr.done` at `100%`), updated live from individual and slice-header checkboxes.
- **Docs & Localization Sync (`references/html-walkthrough.md`, `SKILL.md`, `README.md`, `AGENTS.md`):** Documented `.sl-chk`, `.sl-prog` fill/completion states, `.gl-prog`/`.hdr::after`, and the `sliceChk`/`rev` localization keys (`en`/`fa`).

## [4.5.0] - 2026-12-01

### Added
- **Tiered Slice Files (`tier` & `testSummary`) and `Heads Up`-First Order (`walkthrough_schema.py`, `walkthrough_generator.py`, `walkthrough-template.html`):** Added optional `tier` (`"core"` default | `"supporting"` | `"test"`) on `slices[*].files[*]` and optional `testSummary` on `slices[*]`. Both Markdown and HTML now render `summary` → `Heads Up` → `Core Files` (`[ ]` checkboxes driving `0/N core`) → collapsed `<details>` `Supporting & Tests` drawer (with `testSummary` first, followed by non-checkbox `supporting`/`test` entries) → `What to Test`. Collapsed slice headers in HTML display `done/coreCount core` alongside `supportingCount supporting` and `headsUpCount heads up` counts when non-zero.
- **Code-Only Headline Stats (`meta.rawStats`) Excluding `Skim List`:** `compile_walkthrough()` now runs `git diff --numstat -M -z` (when a Git repo is available) to subtract `overview.skim` files from headline `meta.stats` and record full totals in optional `meta.rawStats`, rendering `· N skim` and a localized `Total incl. skim` hover tooltip in the HTML header (falling back gracefully to caller stats without Git).
- **`Skim List` `Open in IDE` & `Copy Path` Actions:** Added `.ed-btn` (`Open in IDE`, hidden in `Copy Only` mode) and `.cp-btn` (`Copy Path`) icon buttons to every `overview.skim` row in HTML, updated live by `updLinks()` with zero `Inline Diff` payload.

### Changed
- **Inline-First `.ref-pill` Control Flip (`walkthrough-template.html`):** Flipped `.ref-pill` so clicking the primary pill (`<button type="button" class="rf-trig">`) toggles `Inline Diff` ON/OFF directly, demoting `Open in IDE` (`.ed-btn`, hidden in `Copy Only` mode or for `deleted` files) and `Copy Path` (`.cp-btn`) to trailing secondary icon buttons.
- **Authoring Guidance, Rubric & Docs (`SKILL.md`, `references/review-rubric.md`, `references/html-walkthrough.md`, `README.md`, `AGENTS.md`):** Documented dynamic three-bucket triage (`overview.skim` vs `supporting`/`test` vs `core`), the soft ~5–6 `core`-file slice heuristic decoupled from `overview.split.boundaries`, multi-paragraph flow-oriented `slices[*].summary` requirements for non-trivial slices, optional `testSummary` authoring, and the `< 48 KB` HTML template guard.

### Removed
- **Broken Header Open-in-Browser Button:** Removed `browserCtl()`, `browserUrl()`, the header `.icon-btn`, and unused `browser`/`open` localization strings from `walkthrough-template.html`.

## [4.4.0] - 2026-11-29

### Added
- **Sticky `Inline Diff` Header & Direct Header Collapse (`walkthrough-template.html`):** Switched `.df-body` from `overflow: hidden` to `overflow-x: clip` so `.df-bar` sticks cleanly at `top: var(--sl-h)` directly beneath `.sl-h` (with `--sl-h` synced from `.sl-h.offsetHeight` on build, section toggle, diff open, layout switch, and window resize). Turned the left side of `.df-bar` into a `<button type="button" class="df-col">` that collapses the diff from any scroll position, restores scroll back below `.sl-h` if the anchor row scrolled out above `.sl-h`, and returns focus to the triggering toggle.
- **Auto-Unified Layout for Single-Sided (`added` / `deleted`) Files:** Files with resolved status `added` or `deleted` now automatically render in `Unified` layout even when `localStorage["rw-diff-view"] === "split"` and `html.dv-split` are active (without mutating `rw-diff-view`, so `modified`/`renamed` files stay in `Split` and single-sided diffs use the wide desktop container). `.df-bar` displays an `Added`/`Deleted` badge, keeps `Unified` pressed, and disables `Split` with a localized explanation tooltip.

### Changed
- **Icon-Only `Inline Diff` Toggle Inside `.ref-pill` (`walkthrough-template.html`):** Integrated `.df-tog` directly inside every `Files` and `Heads Up` `.ref-pill` as a compact icon-only button beside `.cp-btn`, highlighting the whole `.ref-pill` (`.ref-pill.open`) while its diff is open and preserving toggle state across editor switches (`updLinks()`).
- **Template Size Budget & Docs (`SKILL.md`, `references/html-walkthrough.md`, `README.md`, `AGENTS.md`):** Raised the static template ceiling to `< 46 KB` (with `@media print` hiding `.df-col`), added `collapseDiff` and `singleSideTip` localization keys, and documented the `4.4.0` UX updates.

## [4.3.0] - 2026-11-29

### Added
- **HTML `Inline Diff` Previews (HTML-only, Collapsed by Default):** `compile_walkthrough()` in `walkthrough_generator.py` now extracts a deduplicated `diffs` map from `git diff -U3 -M --no-color --no-ext-diff -c core.quotePath=false <base>...HEAD` (with `<base>` fallback) and injects it only into `review-walkthrough.html` (keeping `review-walkthrough.json` and `review-walkthrough.md` diff-free, skipping `overview.skim` and binary contents, and enforcing 400-line / 32 KB per-file and 300 KB total caps with IDE fallback notices).
- **Slice `Files` & `Heads Up` Reference Toggles:** Every `Files` item and every `Heads Up` `.ref-pill` (in `Vertical Slices` and `Cross-Cutting`) includes a localized (`en` / `fa`), collapsed-by-default `Inline Diff` toggle that lazy-renders hunks scoped to `[startLine, endLine]` (old lines for `deleted` files) with `"Show full file diff"` / `"Show slice range"` / `"Show file diff"` controls and ephemeral open state.
- **Modified-Line Pairing & Lightweight Syntax Highlighting (`walkthrough-template.html`):** Adjacent `-` and `+` lines in a hunk pair by similarity into modified lines (`~` gutter and `.df-hd` / `.df-ha` intra-line highlights), while unpaired lines remain `-` / `+`. A lightweight extension-aware lexical tokenizer highlights comments, strings/template literals, numbers, keywords, types, function calls, and markup tags using One Light and One Dark Pro `--sy-*` CSS variables via safe DOM text nodes (`< 42 KB` static template budget).
- **Synced `Unified` / `Split` Diff View & Wide Desktop Layout:** Added a synced `Unified` / `Split` segmented control in the global `<header class="hdr">` and every `.df-bar` persisted in `localStorage["rw-diff-view"]` (defaulting to Unified, applied pre-paint in `<head>`). `Split` mode aligns `hk`, `ctx`, `del`, `add`, and `mod` rows across two side-by-side non-wrapping `dir="ltr"` panes and widens `.wrap` up to `min(1280px, calc(100vw - 32px))` on viewports `> 960px` while keeping prose paragraphs capped at `max-width: 70ch`.

### Changed
- **Documentation & Print Rules (`SKILL.md`, `references/html-walkthrough.md`, `references/review-rubric.md`, `README.md`):** Lifted the blanket HTML diff-hunk restriction while keeping `review-walkthrough.json`, `review-walkthrough.md`, and chat prose diff-free; updated `@media print` rules to hide diff controls and collapsed diffs while printing opened diffs cleanly and resetting `html.dv-split .wrap` to `780px`.

## [4.2.0] - 2026-11-26

### Added
- **Open-in-Browser Header Button (`walkthrough-template.html`):** Added an accessible `.icon-btn` link in the top `<header class="hdr">` `.actions` bar (cohesive with the editor selector and theme toggle) that opens the walkthrough HTML in the user's default browser (`target="_blank"` with `rel="noopener noreferrer"`, using `location.href` or a `file://` fallback derived from `meta.markdownPath`, plus a `googlechrome:` fallback for `http:`/`https:` if `window.open` cannot open the target), localized in English (`Open in browser`) and Persian (`باز کردن در مرورگر`), and hidden in `@media print`.

### Changed
- **Direct Main-Agent Execution (No Subagents):** Removed all subagent delegation (`Tier S` / `Tier C` split, Author Subagent, Investigator Subagent, and Discretion Filter) from `SKILL.md`, `references/review-rubric.md`, and `README.md`. Diff inspection, vertical slice authoring, walkthrough compilation, and emergent Q&A investigation now run directly in the main agent using targeted line reads and progressive graph/grep tooling while preserving the neutral both-hypotheses investigation checklist.

## [4.1.0] - 2026-11-25

### Changed
- **Default-Collapsed `Vertical Slices` & Full-Header Collapsible Sections (`walkthrough-template.html`):** All `Vertical Slices` now start collapsed by default on initial load (acting as their own compact scannable index) with manual expansion persisted in `localStorage["rw-expanded:<headSha>"]` (never auto-expanding or auto-collapsing on checkbox clicks). `Overview` and `Cross-Cutting` now share the same collapsible header pattern, starting expanded by default with manual collapse persisted in `localStorage["rw-collapsed:<headSha>"]` under `'overview'` and `'cross-cutting'`. When `Cross-Cutting` includes `qa` items, its header renders a live `.sl-prog` completion pill.
- **Full-Row Header Toggle & Sticky Section Headers:** Moved the section toggle into `<h2 class="sl-h"><button type="button" class="sl-tog" aria-expanded="..." aria-controls="...">` so the entire header bar (title, `.sl-prog`, and chevron) is a keyboard-accessible tap target. Made `.sl-h` sticky (`position: sticky; top: 0; z-index: 2; background: var(--surface)`) inside each card (`overflow-x: clip` instead of `overflow: hidden`, with a bottom divider when open) while keeping the global `<header class="hdr">` non-sticky and resetting `.sl-h` to `position: static` (with `.sl-tog svg` hidden and all `.sl-body[hidden]` / `<details class="skim">` expanded) in `@media print`.
- **Progress Pill Font (`var(--font)`):** Switched `.sl-prog` from `var(--mono)` to `var(--font)` with `font-variant-numeric: tabular-nums` so Persian digits (`۰/۳`) render in `Vazirmatn` instead of a system fallback font.

### Removed
- **Quick-Jump Pill Bar (`.qj` / `.qj-pill`):** Removed the redundant `<nav class="qj">` pill bar and its CSS/print rules now that default-collapsed slice headers serve directly as the index.

### Fixed
- **RTL Bidi Isolation & Branch Arrows:** Isolated contiguous multi-word Latin/ASCII phrases (identifiers, versions, `HTML/Markdown`, `Ctrl+F`) inside single `<bdi dir="ltr">` elements in `rich()` while keeping trailing punctuation outside; enforced RTL `←` branch arrows in both Markdown and HTML (`fix_rtl_arrows()`).
- **Deleted File Pills, Editor Aliases & Print Pagination:** Kept `status: "deleted"` file pills as non-link `<span class="rl">` across IDE switches, honored all Schema v3 editor aliases (`webstorm`, `pycharm`, `vscode-insiders`, `vscodium`, `studio` → `android-studio`), localized `.ed-sel` `aria-label` and `.std` status titles, and allowed `.card` containers to flow naturally across printed pages while keeping atomic items unbroken.

## [4.0.0] - 2026-11-25

### Changed (Breaking)
- **Schema v3 (`Vertical Slice` Architecture):** Replaced the serial `steps` array (`scope`, `split`, `gotcha`, `reading`, `test`) with three composable sections: `overview`, `slices` (`1..N`), and optional `crossCutting` (`0..1`). Dropped Schema v1 and v2 support cleanly.
- **Zero Numeric Caps & Removed `category` Badges:** Removed hard item/sentence/character limits (`1..4`, `2..5`, `1..3`, `160`-char titles, phone-viewport card height) and `headsUp` `category` badges from both `walkthrough_schema.py` and the HTML runtime validator `check(d)`.
- **Scrollable, Zero-Sticky HTML Companion (`walkthrough-template.html`):** Replaced the single-card `Previous / Next` carousel and sticky bottom navigation with a single-column scrollable layout (`max-width: 780px`), consolidating all metadata (branches, diff stats, `headSha`, `.md` filename, IDE switcher, theme toggle) into a non-sticky top `<header>` with no bottom `<footer>`.
- **Vertical Markdown Rendering (`walkthrough_generator.py`):** Renders `Overview` (with optional `summary`, optional `Split Recommendation`, and collapsed `<details>` `Skim List`), each `Vertical Slice` (`summary`, `Files` checklist, optional `Heads Up`, optional `What to Test`), and optional `Cross-Cutting` closing section.
- **Unified Conversational Voice & Section 5 Chat Briefing:** Unified Persian prose to natural conversational developer register across JSON, Markdown, and HTML; updated Section 5 Chat Briefing to report deliverable paths, a 1-line recap, optional split advice, and the `Vertical Slice` list with `Heads Up` counts.

### Added
- **Multi-Slice File Ranges & `Cross-Cutting` Section:** Allowed the same file to appear in multiple `Vertical Slices` with distinct `startLine`–`endLine` ranges, and added an optional `Cross-Cutting` closing section for multi-slice `Heads Up` risks (where `refs` may be empty) and end-to-end `QA Check` scenarios.
- **Collapsible Slices & Quick-Jump Strip:** All `Vertical Slices` render expanded by default for `Ctrl+F` search with manual collapse toggles persisted in `localStorage["rw-collapsed:<headSha>"]` (never auto-collapsing on checkbox toggle), slice-scoped checkbox keys (`rw-files:<headSha>`, `rw-qa:<headSha>`), a non-sticky quick-jump bar when `slices.length > 2`, and automatic full expansion on print.
- **Review Concerns `sliceId` Link:** Updated `review-concerns.json` documentation to support optional `sliceId` alongside `headsUpId`.

## [3.4.1] - 2026-11-04

### Fixed
- **Build-time rejection of malformed `extra` fields:** `walkthrough_schema.py` now enforces the Schema v2 contract for a gotcha's optional `extra` (exactly one non-empty string in an array), matching the runtime `check(d)` in the HTML template. A string or a multi-item array now fails the build with the offending JSON path instead of silently rendering "Invalid walkthrough data".
- **Split boundary bound:** `boundaries` is now limited to 1–8 entries, matching the runtime validator.
- **File context in validation errors:** schema failures now name the input JSON file alongside the offending path (for example `…/review-walkthrough.json: steps[1].extra …`), and fail before either deliverable is written.

## [3.4.0] - 2026-10-19

### Added
- **Subagent Context Preservation (Tier S):**
  - **Author Subagent:** In multi-agent harnesses, offloads initial diff inspection, structural graph analysis, JSON authoring, and compiler execution to an isolated child subagent. Preserves >95% of context headroom for the primary agent before standby Q&A begins.
  - **Discretionary Investigator Subagents:** Deep multi-file execution paths, concurrency/race-condition verifications, caller blast-radius inquiries, and git-history excavations are dispatched to an isolated `Code Review Investigator` subagent under the neutral both-hypotheses protocol. Subagents communicate naturally and thoroughly with the primary agent without artificial brevity caps.
- **Persistent Review Concerns (`review-concerns.json`):**
  - Externalized state store saved alongside `review-walkthrough.json` in the ephemeral scratch directory.
  - Tracks review findings, open questions, and verified edge cases across a 4-state lifecycle (`open`, `action-needed`, `resolved`, `accepted-risk`), remaining immune to long-session memory degradation and context compactions.
  - Feeds Section 7 on-demand PR review comment formatting deterministically.
- **Two-Tier Capability Architecture:**
  - Standardized Tier S (multi-agent harness) and Tier C (single-agent fallback with targeted line reads) protocol for seamless portability across all AI harnesses.

## [3.3.1] - 2026-10-19

### Fixed
- **Reading order card rendering in HTML companion:** Fixed a missing return statement in the `reading` step builder inside `walkthrough-template.html`, which caused the Suggested Reading Order card to fail to render its header, file checklist, and skim recommendation.
- **Card visibility styling:** Added `.card[hidden]{display:none!important}` and `.card:not([hidden]){display:block}` rules to ensure inactive cards remain strictly hidden across all browser environments.
- **DOM mounting fallback:** Added a cross-environment `mount` helper falling back to `removeChild`/`append` when `replaceChildren` is unsupported or unavailable.

## [3.3.0] - 2026-10-13

### Changed
- **Deep Walkthrough Compiler module:** Consolidated the end-to-end compilation lifecycle into `compile_walkthrough()` inside `walkthrough_generator.py`. Encapsulates input loading, Git context enrichment, diff path resolution, schema validation, Markdown compilation, HTML companion template injection, and atomic file emission behind a single clean in-process seam.
- **Refactored CLI adapter & legacy shim:** Reduced `build-walkthrough.py` to a thin CLI adapter and simplified `build-html.py` to invoke the compiler directly in-process, eliminating child process spawning.
- **In-process unit test suite:** Added comprehensive in-memory compiler tests in `test_generator.py`.

## [3.2.0] - 2026-10-13

### Changed
- **Interactive checklist for test step:** Upgraded "What to test" verification scenarios to interactive checkboxes in both Markdown and HTML companion:
  - In Markdown (`review-walkthrough.md`), test items are now rendered as GitHub/GitLab task list checkboxes (`- [ ] <scenario>`) instead of plain unordered bullets (`- <scenario>`).
  - In HTML companion (`review-walkthrough.html`), test items now render with native `<input type="checkbox">` elements, clickable labels, and persistent state saved to `localStorage` under key `review-walkthrough-test:<headSha>`.

## [3.1.0] - 2026-10-12

### Added
- **Android Studio & GoLand support:** Added dedicated choices to the top-bar IDE switcher in the HTML companion:
  - **Android Studio** (`android-studio`): Opens files via `idea://open?file=...&line=...` (the native URL scheme registered by Android Studio for stack traces and deep linking).
  - **GoLand** (`goland`): Opens files via `goland://open?file=...&line=...`.
- **Expanded schema validation & CLI flags:** Added `android-studio`, `studio`, and `goland` to `VALID_EDITORS` in `walkthrough_schema.py` and CLI choices in `build-walkthrough.py`.

### Fixed
- **RTL arrow directions (Persian/Arabic):** Fixed progression arrow direction issues across RTL deliverables:
  - In `walkthrough-template.html`, the branch header arrow now renders direction-aware (`R ? '←' : '→'`), pointing inline-end from feature branch (right) toward base branch (left) instead of pointing backwards to the right.
  - In `walkthrough-template.html` (`rich()`, `document.title`, and progress step labels), textual progression arrows (`→`, `➔`, `➜`, `->`) outside code spans are automatically normalized to leftwards arrows (`←` / `U+2190`) under `dir="rtl"`.
  - In `walkthrough_generator.py`, added `fix_rtl_arrows()` to normalize rightwards progression arrows outside backticks to leftwards arrows (`←`) in Markdown for RTL languages.
  - In `SKILL.md` and reference rubrics, updated Persian reading order examples to use leftwards arrows (`←`) and documented the RTL directional progression rule.

---

## [3.0.0] - 2026-10-11

### Added
- **JSON-first architecture:** `review-walkthrough.json` (Schema v2) is now the single source of truth for all walkthrough deliverables. Both the Markdown walkthrough and the companion HTML file are compiled deterministically in forward generation.
- **Forward generator script (`scripts/build-walkthrough.py`):** Compiles `review-walkthrough.json` into both `.md` and `.html` in milliseconds, with strict schema validation and diff-aware path resolution (`git diff --name-only`).
- **Multi-IDE support:** Top-bar editor switcher supporting **VS Code**, **Cursor**, **Windsurf**, **Zed** (`zed://file/...`), and **JetBrains** (`idea://open?...`), plus a **Copy Only** mode. Active editor is persisted in `localStorage["rw-editor"]`.
- **1-Click Copy Path (`.cp-btn`):** Dedicated copy button on every reference pill that copies repo-relative `path:line` to the clipboard with visual confirmation feedback.
- **Dedicated reference pills:** Gotcha file references are displayed in dedicated `.ref-pill` rows, keeping body prose 100% human and conversational without sentence-flipping parenthesized path prefixes.
- **Scrollable reading checklist:** Reading orders with more than 6 files render inside a scrollable checklist container (`.chk-list`) with styled scrollbars to maintain viewport budget.

### Changed
- **Ultra-lean offline footprint:** Removed the 78 KB base64 embedded font blob from `assets/walkthrough-template.html`. Asset size reduced from ~90.6 KB to ~23.7 KB (~74% reduction). Persian font uses `local("Vazirmatn")` and native Arabic/Persian system UI stacks, strictly scoped to `[lang="fa"]`.
- **Pure conversational prose:** Gotcha bodies and reading summaries are validated to ensure they contain pure prose without parenthesized file:line mentions.
- **Unblocked checkbox interaction:** Native checklist checkboxes are excluded from card keyboard navigation traps, allowing reviewers to toggle checks with the Spacebar without triggering step navigation.
- **Universal generation:** Both Markdown and HTML companions are generated simultaneously on every run without fast-path skips.

### Fixed
- **Basename path ambiguity:** File references are resolved against `git diff --name-only` rather than full repository walk, avoiding false matches and directory ambiguity.
- **Backwards compatibility:** `scripts/build-html.py` delegates seamlessly to `build-walkthrough.py` when invoked directly.

---

## [2.4.2] - 2026-10-11

### Changed
- **Generic test card title:** the test step now uses a short count-based line ("Run these 3 checks on a device.", localized) instead of keyword extraction, which echoed the items and wrapped like a truncated fourth bullet.

## [2.4.1] - 2026-10-11

### Fixed
- **Broken editor links:** the builder now expands `~` in the repo root (editors cannot resolve a literal `~` in `file://` URLs) and resolves basename-only refs to full repo-relative paths via `git ls-files` (single match wins; ambiguous names stay short and render as plain spans instead of dead links).
- **Inline filenames open the real file:** bare `basename:line` mentions in prose resolve against the walkthrough's known paths, so the inline link target is always the full path.
- **Footnotes gone when inline covers them:** a ref already linked inline in the same card no longer gets a duplicate footnote below. Each file appears exactly once per card — inline when mentioned, footnote otherwise.
- **Full paths shortened, not deleted:** parenthesized `(src/a/Bar.tsx:35):` mentions become `(Bar.tsx:35):` in the prose, which renders as the inline link.

## [2.4.0] - 2026-10-11

### Changed
- **One Light / One Dark Pro theme:** the HTML companion now follows the One editor palettes — One Light in light mode, One Dark Pro in dark mode — with green (`--add`) / red (`--del`) diff stats and yellow (`--warn`) gotcha markers.
- **Two-line header:** source/target branches render as separate tags on their own line; file counts and green `+added` / red `−removed` stats move to a second line.
- **Short file links:** refs display as `basename:line` (full path in the tooltip), with automatic `…/parent/basename` disambiguation when two files share a name. The copy-path button is gone — links need no backup.
- **No more truncation:** the builder keeps full body/summary/test text; title cap raised 120 → 160 chars and cards grow instead of cutting mid-word.
- **Synthesized card titles:** scope shows the diff shape (small/medium/large), reading shows `Read in order: role1 → role2 …`, tests show `Verify: keyword1 · keyword2 …` — no card repeats its first item anymore.
- **Quieter chrome:** icon-only System/Light/Dark toggle (monitor/sun/moon), single-chevron Previous/Next with no `<kbd>` duplicates, auto-height cards, 24px progress touch targets, footer shows only the markdown basename.
- **Status dots:** `added`/`deleted` refs get a small green/red dot; inline `path:line` mentions in prose are linkified instead of repeated as raw text.

### Fixed
- **Prose path duplication:** parenthesized `(path:line)` mentions (including markdown-link form) are stripped from card prose since the structured ref below already links them.
- **Affects misparsing:** the builder now matches the localized Affects label instead of grabbing the first bold line (which was the scope bar).
- **Skim detection:** Persian (`بررسی گذرا`), German, and Spanish skim labels are recognized again.

## [2.3.0] - 2026-10-11

### Changed
- **HTML fast-path:** small diffs (≤5 files and ≤200 changed lines) are now markdown-only by default. The HTML companion builds automatically only for larger diffs, or whenever the user explicitly asks for it.
- **Scripted HTML build:** new `scripts/build-html.py` parses the finished markdown into the template's JSON block and validates the contract. Agents never open the ~90 KB template in context and never hand-write JSON — one script call replaces the read/copy/escape/validate loop.
- **Verification checklist removed:** the light/dark screenshot pass, font proof, and editor-link click-throughs are gone (they cost minutes and were always skipped in practice). The only check is the builder's exit code: JSON parses and step order/counts match the markdown.
- **Slimmer mandatory reads:** markdown-only runs never open the HTML spec. HTML runs need only its Sections 2–3 (data contract, editor links); the template's standby investigation template lives in the rubric and is read only during Q&A.
- **Bounded investigation:** small diffs use `git diff` plus at most ~3 targeted file reads with no graph-tool calls. Graph tools are reserved for larger or architecturally unclear diffs, capped at ~3 calls. Split assessment is one sentence unless the diff is massive.
- **Storage order flipped for openability:** repo gitignored temp dir first (preferred home for HTML, opened manually in a browser), harness artifact dir second and only when the artifact type renders there (markdown previews inline, HTML does not), system temp last. Markdown and HTML may live in different directories — each goes where it opens fastest.
- **Chat briefing** drops the "checks I could not run" line; the HTML line now only says where it is or why it was skipped.

## [2.2.0] - 2026-10-11

### Added
- **HTML companion:** After writing the markdown walkthrough, the skill now generates a self-contained, card-based HTML version of the same content (one card per step: scope, optional split recommendation, one card per gotcha, a checkable reading list, tests). Generated by default; skipped when the user asks for markdown only.
- **Editor links:** Every `file:line` reference in the HTML opens the file at that line in the user's editor (`vscode://file/...`, plus Cursor, Windsurf, VSCodium, Insiders, and remote/WSL variants), with a copy-path button as fallback. The repo root comes from `git rev-parse --show-toplevel`.
- **Theming:** The HTML follows the OS light/dark setting with a System / Light / Dark override, a neutral token-based palette, and a print stylesheet.
- **Static template shipped:** `assets/walkthrough-template.html` is a single self-contained file (about 90 KB, Vazirmatn subset embedded) with a built-in renderer and validator. It follows the data contract exactly and shows an error card on invalid data.
- **Language rule:** the HTML uses the language of the user's first prompt, the same as the markdown. The template has built-in English and Persian strings and accepts a `ui` object for any other language; direction, digits, and font follow `lang`.
- **Full RTL and Persian support:** Embedded Vazirmatn (base64, works offline), logical-property layout, direction-aware chevrons and keyboard shortcuts, bidi isolation for Latin identifiers and paths, Persian digits and orthography rules, and a fixed Persian UI string table aligned with the markdown labels.
- **Data/template separation:** The skill writes only a validated JSON block; the template (markup, CSS, JS, fonts) is static, so output cannot drift between runs. The JSON is rendered with `textContent` and `<` is escaped, so review text can never inject markup.
- **New reference `references/html-walkthrough.md`:** The full HTML spec (design tokens, wording and register, font embedding, RTL rules, JSON schema with validation rules, editor-link construction, verification checklist).
- **New rubric section (Section 4):** Content-shaping rules for the HTML: same facts as the markdown, card budgets, gotcha category mapping, and an explicit ban on inventing severity, fixes, snippets, or evidence the walkthrough does not contain.

### Changed
- **Chat briefing** now also reports the HTML path (or why it was skipped) and any verification checks that could not be run; limit raised from 3–5 to 3–6 lines.
- **Staleness handling** regenerates the markdown and the HTML together, and notes that editor links open the working tree.
- **Fail-safe behavior:** If the HTML cannot be produced correctly (validation failure, or a missing template), the skill skips it and keeps the markdown as the deliverable instead of shipping a half-built or fallback-font file.

### Notes
- The markdown walkthrough keeps its spoken developer voice. The Persian HTML uses a formal-but-readable register defined in `references/html-walkthrough.md` (Section 4); facts, anchors, and order are identical.

## [2.1.3] - 2026-09-28

### Fixed
- **RTL Scope bar and Reading Order formatting:** Added `**Branch Label**` (`**برنچ:**` in Persian) to the Scope bar and defined an explicit role-first format for Suggested Reading Order checklist items (`- [ ] **<Role>** ([file:line](#)): <Summary>`). This ensures the first strong character on every line is native, preventing markdown renderers from resolving list items or the branch summary into LTR.
- **Technical terms and developer vocabulary:** Clarified that technical terms, protocols, and acronyms (WebRTC, ICE, REST, API) must stay in Latin script without phonetic transliteration (avoiding awkward transliterations like وب‌آرتی‌سی or استیل), while clarifying that backticks are optional for acronyms in prose. Standardized everyday developer vocabulary (e.g. preferring برنچ over unfamiliar translations like شاخه).

## [2.1.2] - 2026-09-28

### Fixed
- **Heading and label localization:** Eliminated hardcoded English section headings (`Review Walkthrough`, `Affects:`, `The Gist`, `Heads Up`, `Suggested Reading Order`, `Skim:`, `What to Test`) and bilingual parenthetical hybrids in non-English walkthroughs. Added a multilingual reference table for standard titles and labels across languages.
- **RTL layout integrity:** Guaranteed that headings and metadata labels in RTL languages (Persian, Arabic, Hebrew) begin with native RTL terms to prevent markdown renderers from forcing LTR paragraph direction and breaking text alignment or punctuation.
- **Technical term clarity:** Explicitly preserved English formatting for code symbols, identifiers, branch names, and native framework terms while fully localizing structural chrome.

## [2.1.1] - 2026-09-28

Unified skill terminology strictly around **"review walkthrough"**:
- Replaced lingering references to *"Architectural Reading Plan"*, legacy *"plan"*, and *"review guide"* across `SKILL.md`, `README.md`, Mermaid lifecycle diagrams, and repository documentation with **"review walkthrough"**.
- Aligned trigger keywords and catalog descriptions across `AGENTS.md`, `README.md`, and `CLAUDE.md`.

## [2.1.0] - 2026-09-28

Anti-fatigue and pragmatic redesign to streamline human review speed and eliminate reading exhaustion.

### Changed
- **Anti-fatigue guide format:** Replaced bloated academic reports with a lean, compact (~40–60 line) review guide. Removed formal disclaimer banners, 40-character commit hash tables, and ASCII box trees.
- **Conversational tone:** Swapped stiff enterprise jargon (*"Executive Context & Invariant Delta"*, *"Topological Itinerary"*, *"Tier-1 Grounded Blast Radius"*) for natural, everyday spoken developer phrasing.
- **Language-agnostic adaptation:** The review guide automatically adapts to the user's conversation language (German, Persian, Spanish, etc.) with zero hardcoded language constraints.
- **Gotchas prioritized up front:** Surfaced 2–4 line-anchored gotchas and edge cases immediately below the 2-sentence summary so reviewers spot traps before diving into the diff.
- **File-grouped reading order:** Consolidated fragmented per-line checklist bullets into single-file entries with clickable links. Merged skimmable files into a single footer line rather than a separate markdown table.

## [2.0.0] - 2026-09-13

A ground-up redesign: the skill no longer walks the reviewer through a diff turn by turn in chat. It now generates a one-shot **Architectural Reading Plan** as a markdown artifact, then stays on standby as an on-demand review co-pilot while the human reads real code in their own IDE.

### Changed (breaking)
- **Interaction model replaced.** Turn-by-turn conversational gating (`next` / `skip` / `jump` pacing signals) is gone. The agent generates the full plan in one shot, posts a short briefing, and waits for the reviewer to drive.
- **No more in-chat hunk reveals.** The plan orients; the reviewer reads complete, untrimmed code in their native editor or diff viewer. This removes the selection bias of agent-trimmed hunks.
- **Sign-off recap is no longer automatic.** Concerns raised during the review are logged silently and compiled into a PR-ready comment block only on explicit request.

### Added
- **Split recommendation**: oversized diffs (>15 files or >800 lines) open with an explicit recommendation to split the PR, with a suggested boundary — the plan still covers diffs that cannot be split.
- **Progressive tooling tiers**: uses graph/structural MCP tools (`search_graph`, `trace_path`, ...) when available; degrades to git/grep heuristics otherwise, with heuristic claims labeled as such.
- **Ephemeral plan storage**: harness artifact dir → git-ignored repo temp dir (verified with `git check-ignore`) → system temp. The plan is never committed.
- **Epistemic guardrails**: advisory header on every plan, risk items phrased as open questions, and an anchoring rule requiring a verifiable `file:line` for every substantive claim.
- **Verification & testing blind spots** section: what automated tests cover vs. what requires manual verification.
- **Lower-risk skimmable files** section: generated/boilerplate files, each with a rationale and a verification pointer.
- **Both-hypotheses investigation protocol** for emergent Q&A, with an optional neutral research-subagent dispatch template and a no-subagent fallback.
- **Plan scaling rules**: small diffs get compact plans; ceremony is never generated beyond what the diff warrants.

## [1.0.0] - 2026-09-08

### Added
- Initial release: interactive, step-by-step code review companion.
- Diff inspection with base-ref resolution and pinned `HEAD` staleness detection.
- Mental-model briefing (executive summary, system footprint, risk radar).
- Topological reading roadmap, foundation to leaf (schemas → domain logic → I/O → UI → tests).
- Turn-by-turn walkthrough with trimmed key hunks and line-anchored reviewer spotlight questions.
- Sign-off recap aggregating concerns logged during the walkthrough.

---

[2.4.2]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.4.2
[2.4.1]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.4.1
[2.4.0]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.4.0
[2.3.0]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.3.0
[2.2.0]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.2.0
[2.1.3]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.1.3
[2.1.2]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.1.2
[2.1.1]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.1.1
[2.1.0]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.1.0
[2.0.0]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v2.0.0
[1.0.0]: https://github.com/SMhdAsadi/my-skills/releases/tag/review-walkthrough-v1.0.0