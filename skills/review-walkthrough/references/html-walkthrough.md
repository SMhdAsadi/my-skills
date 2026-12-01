# HTML Walkthrough Companion — Spec

Authoritative spec for the HTML companion that `review-walkthrough` generates next to the markdown walkthrough (`SKILL.md`, Section 4d). Read it fully before generating. Content-shaping rules live in `review-rubric.md`, Section 4.

**What it is:** a scrollable, single-column walkthrough of the same Vertical Slice content as the markdown. It feels like a calm developer tool (GitHub / Linear / Vercel docs), not a marketing page or a cramped wizard. Reading and comprehension come first.

---

## 1. Output Contract

- One self-contained `.html` file: inline CSS and JS, no external requests, no CDN, no remote fonts (< 48 KB template size).
- The content is a JSON data block at the top of the file. The template (markup, CSS, JS) is static and is never rewritten per run. The authoring agent writes `review-walkthrough.json` as the single source of truth, and `scripts/build-walkthrough.py` deterministically compiles both `review-walkthrough.md` and `review-walkthrough.html`.
- Language is the language of the user's first prompt, the same as the markdown, and is declared once in the JSON `lang` field. The template sets `<html lang>` and `dir` from it (RTL for `fa`, `ar`, `he`, `ur`, `ps`, `ku`, `yi`, `dv`). All layout uses logical properties, so flipping `dir` works automatically.
- Without JavaScript the template shows a bilingual (English and Persian) `<noscript>` note pointing to the markdown file next to it (same basename, `.md`).
- The template ships as `assets/walkthrough-template.html` with a lean font stack (`local("Vazirmatn")` + system fonts) and an empty `{}` data block. The builder script copies it and replaces only the contents of the JSON block; markup, CSS, JS, and fonts are never touched per run. Both `walkthrough_schema.py` (`validate_walkthrough()`) and the embedded runtime validator `check(d)` enforce the exact same Schema v3 contract and show an error card instead of a half-built walkthrough.

---

## 2. Data Contract (Schema v3)

### Placement and safety
- The data lives in `<script type="application/json" id="walkthrough-data">`.
- When serializing, escape `<` as `\u003c`, and escape U+2028 and U+2029, so author text can never close the script tag.
- The renderer builds the DOM with `textContent`. It never assigns author text to `innerHTML`. The only inline markup allowed inside strings is `` `code` `` and `**bold**`, converted by the renderer. Authors never write raw HTML or bidi control characters.
- If `JSON.parse` or `check(d)` fails, the page shows a single error card in the document language (Persian: «داده‌های راهنما نامعتبر است») listing the first problem. It never renders a half-built walkthrough.

### Top level
```json
{
  "schemaVersion": 3,
  "lang": "fa",
  "meta": {
    "title":        "string, one line: the feature or branch name (page header)",
    "branch":       "branch being reviewed (Latin, verbatim)",
    "base":         "base branch or commit (Latin, verbatim)",
    "headSha":      "short hash of the pinned HEAD",
    "stats":        { "files": 4, "added": 120, "removed": 30 },
    "rawStats":     { "files": 6, "added": 450, "removed": 90 },
    "markdownPath": "optional, absolute path of the markdown walkthrough"
  },
  "repo": {
    "root":          "optional absolute path of the working tree on this machine",
    "defaultEditor": "vscode (default) | vscode-insiders | cursor | windsurf | vscodium | zed | android-studio | studio | goland | idea | webstorm | pycharm | copy"
  },
  "overview": { ... },
  "slices": [ ... ],
  "crossCutting": { ... }
}
```
Numbers are plain numbers. The renderer formats counts in Persian digits for `fa` and shows diff stats as Latin digits inside one LTR isolate (`<bdi dir="ltr">`). When `overview.skim` is non-empty and a Git repository is available at compile time, `Walkthrough Compiler` runs `git diff --numstat -M -z <base>...HEAD` to subtract `overview.skim` files from headline `meta.stats` and records the full branch totals in optional `meta.rawStats` (falling back gracefully to caller-provided `meta.stats` when no Git repo is accessible).

### Compiler-Injected HTML Diffs (HTML-only)
- `review-walkthrough.json` stays diff-free. During compilation (`compile_walkthrough()`), `walkthrough_generator.py` extracts a deduplicated `diffs` map keyed by repo-relative `path` (for `slices[*].files` across all tiers — `core`, `supporting`, and `test` — plus `slices[*].headsUp[*].refs` and `crossCutting.headsUp[*].refs`, strictly skipping `overview.skim`) and injects it **only** into the HTML `#walkthrough-data` payload.
- Extraction runs `git diff -U3 -M --no-color --no-ext-diff -c core.quotePath=false <base>...HEAD` (falling back to `<base>`), covering `added`, `deleted`, `modified`, and renamed files (`renamedFrom`), plus `binary: true` markers.
- Size caps keep the standalone HTML fast: **400 lines / 32 KB per file** and **300 KB total** across all embedded diffs (oversized entries are marked `truncated: true, reason: "too_large"` with an IDE fallback notice).

### `overview` (required)
```
"title":   non-empty string framing the change
"affects": non-empty string listing affected subsystems
"summary": optional array of 0..N non-empty strings (omit on single-slice trivial diffs to avoid duplication)
"split":   optional { "recommendation": non-empty string, "boundaries"?: non-empty string[] }
"skim":    optional array of safe repo-relative paths (renders collapsed by default inside <details>)
```

### `slices` (required, 1..N)
Each `Vertical Slice` object contains:
```
"id":          unique kebab-case slug (^[a-z0-9]+(-[a-z0-9]+)*$), used for #slice-<id> anchors and localStorage keys
"title":       non-empty string (no numeric character cap)
"summary":     non-empty array of 1..N prose paragraphs explaining this slice (multi-paragraph for non-trivial slices)
"testSummary": optional non-empty pure-prose string summarizing slice test coverage (rendered inside Supporting & Tests)
"files":       non-empty array of 1..N reading items, each:
               { "role":      non-empty short noun phrase,
                 "path":      safe repo-relative path (forward slashes, no "./", "/", or ".."),
                 "startLine": int >= 1,
                 "endLine":   optional int >= startLine,
                 "status":    optional "modified" (default) | "added" | "deleted",
                 "tier":      optional "core" (default) | "supporting" | "test",
                 "summary":   non-empty pure prose (never starts with parenthesized path) }
"headsUp":     optional array of 0..N items, each:
               { "title":   non-empty string,
                 "body":    non-empty pure prose (never starts with parenthesized path),
                 "refs":    non-empty array (1..N) of { path, startLine, endLine?, status? },
                 "extra":   optional array of non-empty strings,
                 "lookFor": optional non-empty string }
"qa":          optional array of 0..N non-empty strings (manual QA Check scenarios)
```
Note:
- The same `path` may appear in multiple slices with distinct `startLine`–`endLine` ranges when it serves distinct workflows.
- Schema v3 has no `category` field on `headsUp` and imposes no numeric caps on `slices`, `files`, `headsUp`, `qa`, or title lengths.

### `crossCutting` (optional, 0..1)
When present, must contain at least one item in `headsUp` or `qa`:
```
"title":   optional non-empty localized section title (defaults to localized "Cross-Cutting")
"headsUp": optional array of 0..N items (same shape as slice headsUp, except "refs" may be empty [])
"qa":      optional array of 0..N non-empty strings
```

### Example (shortened)
```json
{
  "schemaVersion": 3,
  "lang": "fa",
  "meta": {
    "title": "هدر نویسندهٔ ریشهٔ کلاستر در TopBar",
    "branch": "feat/5258-cluster-root-author-header",
    "base": "feat/redesign-post-details-header",
    "headSha": "55c6dcfc9",
    "stats": { "files": 2, "added": 48, "removed": 12 },
    "markdownPath": "/tmp/review-walkthrough.md"
  },
  "repo": { "root": "/Users/me/projects/messenger", "defaultEditor": "vscode" },
  "overview": {
    "title": "انتقال هدر نویسندهٔ کلاستر به TopBar",
    "summary": [
      "این تغییر هدر نویسندهٔ ریشهٔ کلاستر را به TopBar صفحهٔ جزئیات پست می‌آورد و اسلات وسط را حذف می‌کنه."
    ],
    "affects": "TopBar صفحهٔ جزئیات پست و دکمهٔ دنبال‌کردن",
    "skim": ["src/i18n/fa.json"]
  },
  "slices": [
    {
      "id": "follow-button-visibility",
      "title": "شرط نمایش دکمهٔ دنبال‌کردن روی پست شخصی",
      "summary": [
        "والد و فرزند هر دو وضعیت دنبال‌کردن را چک می‌کنند، اما والد پست شخصی را فیلتر نمی‌کنه."
      ],
      "files": [
        {
          "role": "منطق پرچم",
          "path": "src/components/UserActionButton.tsx",
          "startLine": 30,
          "endLine": 80,
          "status": "modified",
          "summary": "شرط نمایش دکمه و رندر Unblock را کنترل می‌کنه."
        },
        {
          "role": "هدر صفحهٔ جزئیات",
          "path": "src/screens/PostDetails/PostDetailsTopBar.tsx",
          "startLine": 32,
          "endLine": 48,
          "status": "modified",
          "summary": "پرچم نمایش دکمه را به کامپوننت فرزند پاس می‌ده."
        }
      ],
      "headsUp": [
        {
          "title": "منطق نمایش دکمهٔ دنبال‌کردن در والد ناقصه",
          "body": "کامپوننت والد فقط چک می‌کنه کاربر دنبال نشده باشه و پست شخصی را در نظر نمی‌گیره. خطا دیده نمی‌شه، چون دکمهٔ فرزند خودش را روی پست شخصی پنهان می‌کنه.",
          "refs": [
            { "path": "src/screens/PostDetails/PostDetailsTopBar.tsx", "startLine": 37, "endLine": 38 },
            { "path": "src/components/UserActionButton.tsx", "startLine": 40, "endLine": 41 }
          ],
          "lookFor": "ببین پرچم والد `!isMyPostModel(root)` و `!isBlocked` را هم در نظر می‌گیره یا نه."
        }
      ],
      "qa": [
        "پست شخصی با `isMyPostModel` درست و کاربر مسدودشده را بررسی کن."
      ]
    }
  ]
}
```

---

## 3. Editor Links & Multi-IDE Support

### Rendering & Reference Pills
- **Dedicated Reference Pills (Inline-First `.ref-pill`):** References in `Heads Up` items are rendered in a clean row of pills (`.ref-pill`) under the item header. Reading `Files` items (`Core Files` and `Supporting & Tests`) render their reference pill directly beside their role inside `.role-row`.
- **Primary `Inline Diff` Toggle (`.rf-trig`):** Clicking the primary pill (`<button type="button" class="rf-trig">`, showing optional status dot + filename + line range) toggles the sibling `Inline Diff` panel ON/OFF (`aria-expanded`, `.ref-pill.open`).
- **Secondary `Open in IDE` (`.ed-btn`) & `Copy Path` (`.cp-btn`):** Trailing icon buttons inside `.ref-pill` open the file in the active IDE or copy the repo-relative `path:startLine` (or `path:startLine-endLine`) to the clipboard. When `editor === "copy"` or `status === "deleted"`, `.ed-btn` stays hidden while `.rf-trig` and `.cp-btn` continue to work.
- **`Skim List` Actions:** Each `overview.skim` row renders the repo-relative path (`dir="ltr"`) alongside `.ed-btn` (`Open in IDE`, hidden in `Copy Only` mode) and `.cp-btn` (`Copy Path`), with zero `Inline Diff` toggles and zero diff payload.
- **Pure Prose Guarantee:** `files[*].summary`, `slices[*].testSummary`, and `headsUp[*].body` are 100% natural conversational prose. They never include leading parenthesized path mentions (e.g. no `(Bar.tsx:35): ...`).
- **Display Label:** `.rf-trig` displays the file's base name plus lines (`Bar.tsx:35-40`, or `Bar.tsx:35` when there is no `endLine`), with `direction:ltr; unicode-bidi:isolate`. The full `path:lines` text goes in the button/link `title` and `aria-label`. The `.ed-btn` `href` always targets the full repo-relative path.
- **Disambiguation:** When two refs across `slices` or `crossCutting` share a base name, the renderer displays the parent directory too (`…/topBar/TopBar.tsx:76`) to keep them immediately distinct.
- **Status Dots:** A small status dot precedes the label for `added` (green, `--add`) and `deleted` (red, `--del`) files; `modified` shows no dot.

### Multi-IDE Header Selector
The top header includes an editor selector dropdown allowing reviewers to choose their active IDE at any time:
- **VS Code** (`vscode`)
- **Cursor** (`cursor`)
- **Windsurf** (`windsurf`)
- **Zed** (`zed`)
- **Android Studio** (`android-studio`)
- **GoLand** (`goland`)
- **JetBrains / IntelliJ** (`idea`)
- **Copy Only** (`copy`)

The selected editor is saved across sessions in `localStorage["rw-editor"]`. Initial default is loaded from `repo.defaultEditor` (or falls back to `vscode`). Schema-accepted aliases (`vscode-insiders`, `vscodium`, `webstorm`, `pycharm`, and `studio` normalized to `android-studio`) are also honored when set via `repo.defaultEditor` or `localStorage["rw-editor"]` and included in the dropdown when active.

### URL Construction (by Editor)
- **VS Code / Cursor / Windsurf / VSCodium / VS Code Insiders:** `{editor}://file/{root}/{path}:{startLine}`
- **Zed:** `zed://file/{root}/{path}:{startLine}`
- **GoLand / WebStorm / PyCharm:** `{editor}://open?file={root}/{path}&line={startLine}`
- **Android Studio / JetBrains (IntelliJ):** `idea://open?file={root}/{path}&line={startLine}`
- **Copy Only:** No link is rendered; clicking `.cp-btn` copies the relative path to clipboard.
- **Normalization:** Root path backslashes convert to forward slashes; trailing slashes are stripped. Each path segment is percent-encoded via `encodeURIComponent` and rejoined with `/`. Only `startLine` is included in the URL.

### Fallbacks & Staleness
- If `repo.root` is missing, `editor === "copy"`, or the ref's `status` is `deleted`, `.ed-btn` (`Open in IDE`) stays hidden; `deleted` pills also display a muted label («حذف‌شده» / «Deleted»).
- The top header displays the pinned `headSha` with a tooltip (`shaHint`) reminding the reviewer that line numbers refer to commit `headSha` while editor links open the current working tree. There is no bottom `<footer>`.

---

## 4. Language & Wording (Persian)

### Register (Unified Conversational Voice)
- Both `review-walkthrough.md` and `review-walkthrough.html` use the same **natural conversational Persian developer voice**: everyday spoken verb forms (`می‌کنه`, `ببین`, `چک کن`, `رد می‌شه`), direct peer-to-peer phrasing, no stiff academic filler («در واقع»، «لازم به ذکر است»).
- Keep UI chrome labels concise and consistent with the template's built-in strings (`I.fa`).
- Short sentences, active voice, one idea each. Write original Persian, not literal translations from English. No emoji or exclamation marks in prose.

### Orthography
- Persian letters ی and ک only, never Arabic ي and ك.
- ZWNJ (U+200C) in می‌ and نمی‌, and before ها، ای، تر، ترین، تان، شان («فایل‌ها»، «می‌شه»، «بزرگ‌تر»).
- Persian punctuation: ، ؛ ؟ and «guillemets» for quotes when quoting. No tatweel (ـ).
- Digits: Persian digits (۰۱۲۳۴۵۶۷۸۹) in prose, counts, and slice numbers. Latin digits inside code, paths, line numbers, hashes, and diff stats (`+N / −N`).

### Terms
- Never translate or transliterate identifiers, file names, paths, branch names, flags, or API names. Keep them in Latin script verbatim.
- Keep developer words in Latin script when natural in speech (props, state, hook, provider, flag, diff, commit, render, API, REST, WebRTC).
- Use «برنچ» for branch (never «شاخه»), matching the markdown walkthrough.
- Built-in UI strings (`I.fa`):

| English | Persian |
| :--- | :--- |
| Branch | برنچ |
| Split recommendation | پیشنهاد تفکیک برنچ |
| Overview | خلاصه تغییرات |
| Affects | بخش‌های تحت‌تأثیر |
| Heads up | نکات حساس و ریسک‌ها |
| Check | بررسی کنید |
| Core Files | فایل‌های اصلی |
| Supporting & Tests | فایل‌های پشتیبان و تست‌ها |
| core / supporting / heads up / skim | اصلی / پشتیبان / نکته حساس / گذرا |
| Total incl. skim | مجموع با فایل‌های گذرا |
| Skim | بررسی گذرا |
| What to test | مواردی که باید تست شوند |
| Cross-cutting | نکات مشترک بین بخش‌ها |
| Theme: System / Light / Dark | پوسته: خودکار / روشن / تیره |
| Editor | ویرایشگر |
| Copy path / Copied! | کپی مسیر / کپی شد! |
| Added / Deleted | اضافه‌شده / حذف‌شده |
| Invalid walkthrough data | داده‌های راهنما نامعتبر است |
| Inline Diff | نمایش تغییرات |
| Show full file diff / Show slice range / Show file diff | نمایش کل تغییرات فایل / نمایش محدودهٔ فعلی / نمایش تغییرات فایل |
| No changed lines in this range | تغییری در این محدوده نیست |
| Too large for inline preview — open in IDE | حجم تغییرات برای نمایش اینجا زیاد است — در IDE باز کنید |
| Binary file — open in IDE | فایل باینری — در IDE باز کنید |
| Diff unavailable — open in IDE | تغییرات در دسترس نیست — در IDE باز کنید |
| No changed lines / Renamed from / Open in IDE | بدون تغییر محتوا / تغییر نام از / باز کردن در IDE |
| Diff layout: Unified / Split | حالت نمایش: یکپارچه / کنار هم |
| Collapse diff | بستن تغییرات |
| Single-sided diff — added or deleted files always use Unified | تغییرات یک‌طرفه — فایل‌های اضافه‌شده یا حذف‌شده همیشه یکپارچه نمایش داده می‌شوند |
| Mark slice files reviewed | علامت‌گذاری فایل‌های این بخش |
| Reviewed | بررسی‌شده |

---

## 5. Font (Vazirmatn & System UI Stack)

The template delivers a lean footprint (< 48 KB total file size) with zero remote CDN dependencies and zero embedded base64 font blobs.

- **Persian (`html:lang(fa)`):** Uses `@font-face` referencing local installations of Vazirmatn (`400` and `600`), with seamless fallback to native Arabic/Persian system fonts (`"Vazirmatn", system-ui, -apple-system, "Segoe UI", Tahoma, sans-serif`).
- **Strict Language Scoping:** The Vazirmatn declaration is scoped strictly to `html:lang(fa)`.
- **English & LTR Languages:** `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`.
- **Code Stack:** `ui-monospace, "SF Mono", Menlo, Consolas, monospace`.

---

## 6. RTL Layout Rules

### Direction
- Logical properties only: `margin-inline`, `padding-inline`, `inset-inline-start`, `border-inline-start`. No hardcoded `left` or `right` in layout rules.
- The collapse chevron rotates direction-aware when collapsed (`-90deg` in LTR, `90deg` in RTL).
- Directional flow in RTL: Any textual progression arrow (`→`, `➔`, `➜`, `->`) outside code spans is automatically normalized to `←` (`U+2190`) when `dir="rtl"`. The branch header arrow renders direction-aware (`←` in RTL, `→` in LTR).

### Bidi (mixed Persian and Latin)
- Contiguous Latin/ASCII phrases (identifiers, multi-word terms, paths, flags, branches, hashes, versions) are wrapped by the renderer in a single `<bdi dir="ltr">` (or `<code dir="ltr">` for backticked code) with `unicode-bidi: isolate`, keeping trailing punctuation outside `<bdi>` so word order and punctuation never scramble.
- Diff stats (`+120 / −30`) render as `<bdi dir="ltr">` isolates with Latin digits.

### Typography
- No `text-transform: uppercase` and no `letter-spacing` anywhere (it breaks letter joining). No italics.
- Persian body: `17px` with `line-height: 1.9` (`h1`: `28px`, `h2`: `23px`). Max paragraph width: `70ch`.
- Callout and `Heads Up` borders use `border-inline-start: 3px solid ...`.

---

## 7. Color & Theming

- Default: follow the OS via `prefers-color-scheme`, no flash of the wrong theme or layout (inline script in `<head>` reads `localStorage["rw-theme"]` and `localStorage["rw-diff-view"]` before first paint). A three-state icon control in the top header (System / Light / Dark) lets the reviewer override and persist in `localStorage["rw-theme"]`.
- Every color is a CSS variable. Light theme follows One Light; dark theme follows One Dark Pro:

| Token | Light (One Light) | Dark (One Dark Pro) | Use |
| :--- | :--- | :--- | :--- |
| `--bg` | `#fafafa` | `#282c34` | page background |
| `--surface` | `#fff` | `#2c313c` | cards and sticky section headers |
| `--border` | `#e4e4e7` | `#3e4451` | 1px borders and dividers |
| `--text` | `#383a42` | `#dcdfe4` | titles and body |
| `--text-2` | `#696c77` | `#abb2bf` | secondary body text |
| `--text-muted` | `#6e7177` | `#939cb0` | labels, hints, badges |
| `--accent` | `#4078f2` | `#61afef` | links, checkboxes, focus ring |
| `--accent-contrast` | `#fff` | `#282c34` | text selection contrast |
| `--warn` | `#c18401` | `#e5c07b` | `Heads Up` marker/border, split callout border |
| `--code-bg` | `#f0f0f1` | `#21252b` | inline code, tags, badges |
| `--add` | `#50a14f` | `#98c379` | added-lines stats, added dot, copied state |
| `--del` | `#e45649` | `#e06c75` | removed-lines stats, deleted dot |
| `--mod` | `#c18401` | `#e5c07b` | modified-line (`~`) indicator and intra-line highlights |
| `--sy-c` .. `--sy-g` | One Light syntax | One Dark Pro syntax | comments, strings, keywords, types, numbers, functions, tags |

- No gradients, glows, or box-shadows beyond 1px borders. Focus ring: `2px solid var(--accent)` with `2px` offset (or `-2px` inset on full-width `.sl-tog` header toggles).

---

## 8. Layout & Components

- **Single-Column Scrollable Layout:** Centered container (`.wrap`, `max-width: 780px` by default; when `Split` diff view is active on viewports `> 960px`, `@media(min-width:961px)` widens `html.dv-split .wrap` up to `min(1280px, calc(100vw - 32px))` while keeping prose paragraphs capped at `max-width: 70ch`), **non-sticky global `<header class="hdr">`**, **zero `position: fixed` elements anywhere**, and **no bottom `<footer>`**. Cards use `padding: 0` and `overflow-x: clip` (never `overflow: hidden`) so sticky section headers work cleanly.
- **Consolidated Top Header (`.hdr`):** Contains `meta.title`, IDE selector (`.ed-sel`), synced `Unified` / `Split` diff layout toggle (`.dv-btn`), theme toggle (`.seg`), branch tags (`branch ←/→ base`), code-only diff stats (with `· N skim` badge when `overview.skim` is non-empty and a hover tooltip showing `meta.rawStats` when totals differ), pinned `headSha` (with staleness tooltip), and `markdownPath` basename. Scrolls off-screen naturally as the reviewer reads. (No open-in-browser button and no duplicate progress counter.)
- **Sticky Global Progress Strip (`.gl-strip`):** Placed directly between `<header class="hdr">` and `<main>` inside `.wrap` (`position: sticky; top: 0; z-index: 3; background: var(--bg)` — never `position: fixed`). Displays a compact `inline-end`-aligned global `Core Files` review badge (`.gl-prog`, `Reviewed: X/Y` / `بررسی‌شده: X/Y` with `tabular-nums`) and a `2px` progress track along its bottom border (`.gl-strip::after`) filling from `inline-start` (`--accent` while in progress, shifting both track and badge to `--add` green via `.gl-strip.done` at `100%`). `#app` syncs `--gl-h` from `.gl-strip.offsetHeight` on build, section toggle, diff open, layout switch, and resize.
- **Collapsible Sticky Section Headers (`.sl-h` + `.sl-tog`):** `Overview`, every `Vertical Slice`, and `Cross-Cutting` share the same collapsible header pattern: `<h2 class="sl-h">[<input type="checkbox" class="sl-chk">]<button type="button" class="sl-tog" aria-expanded="..." aria-controls="...">`. On `Vertical Slice` cards only, `.sl-chk` sits at `inline-start` as a direct sibling before `.sl-tog` (never nested inside `<button>`), aligning vertically with `Core Files` checkboxes below it. `.sl-tog` fills the remaining width (`flex: 1; min-width: 0`) so the title, `.sl-prog`, and direction-aware chevron remain a single keyboard-accessible tap target. `.sl-h` sticks cleanly beneath `.gl-strip` (`position: sticky; top: var(--gl-h, 0px); z-index: 2; background: var(--surface)`) while scrolling through an open card, and renders a bottom divider (`border-bottom: 1px solid var(--border)`) when expanded.
- **Progress Pill (`.sl-prog`):** Uses `var(--font)` with `font-variant-numeric: tabular-nums` (not `var(--mono)`) so Persian digits (`۰/۳`) render in `Vazirmatn`. Renders an inset directional fill (`.sl-prog::before` driven by `--p` from `inline-start` using a `color-mix` tint of `--accent`) and switches to a soft green completion highlight (`.sl-prog.done` with `--add` tint, border, and text) at `100%` (`done === total && total > 0`).
- **Overview Card (`.card.ov`):** Starts **expanded** on initial load (`body.hidden === false`, `aria-expanded="true"`), with manual collapse persisted in `localStorage["rw-collapsed:" + headSha]` under `'overview'`. Renders `overview.title`, optional `overview.summary` paragraphs, `affects`, optional `--warn`-bordered `split` callout (plus optional `boundaries` list), and a collapsed-by-default `<details class="skim">` for `overview.skim` (each row showing the path plus `Open in IDE` `.ed-btn` and `Copy Path` `.cp-btn` actions, with zero `Inline Diff`).
- **Collapsible Vertical Slices (`.card.slice`):** Every slice starts **collapsed** by default on initial load (`body.hidden === true`, `aria-expanded="false"`) so the collapsed slice headers themselves act as a compact scannable index (no `.qj` quick-jump strip). Each slice header `.sl-prog` shows `done/coreCount core` alongside `supportingCount supporting` and `headsUpCount heads up` counts when non-zero, and `.sl-chk` mirrors and toggles **only `Core Files`** (`rw-files:<headSha>`): unchecked at 0, `indeterminate` at `1..N-1`, checked at `N`; clicking when unchecked or indeterminate checks all `Core Files` in that slice, and clicking when fully checked unchecks all `Core Files` in that slice, without expanding or collapsing the slice.
  - Manual expansion state persists in `localStorage["rw-expanded:" + headSha]` as an array of expanded slice IDs. Checking off files or QA items **never** auto-expands or auto-collapses a slice.
  - Inside each slice (`.sl-body`): prose `summary` → optional `Heads Up` list (`.hu-item` with `--warn` inline-start border, dot, title, `.ref-row` pills with `.rf-trig` diff toggles + `.ed-btn` + `.cp-btn`, prose `body`, optional `extra`, optional `lookFor` callout — no `category` label) → `Core Files` checklist (`tier === "core"` or omitted, `localStorage["rw-files:" + headSha]` keyed by `"<sliceId>:<idx>"`, each `.ref-pill` exposing `.rf-trig`, `.ed-btn`, and `.cp-btn`) → collapsed-by-default `<details class="sup">` `Supporting & Tests` drawer (rendered when at least one `supporting`/`test` file or `testSummary` exists, showing `testSummary` first followed by non-checkbox reference items with `.rf-trig`, `.ed-btn`, and `.cp-btn`) → optional `QA Check` checklist (`localStorage["rw-qa:" + headSha]` keyed by `"<sliceId>:<idx>"`).
- **Inline Diff Previews (`.rf-trig`, `.df-body`):**
  - Attached to every slice `Files` item (`Core Files` and `Supporting & Tests`) and every `Heads Up` `.ref-pill` (in both `Vertical Slices` and `Cross-Cutting`), skipped on `Skim List`. Clicking the primary `.rf-trig` pill toggles the diff panel ON/OFF and highlights `.ref-pill.open`, while `.ed-btn` and `.cp-btn` sit as trailing secondary icon buttons. Collapsed by default with ephemeral open state (resets on reload) and lazy DOM rendering on first open.
  - `.df-body` uses `overflow-x: clip` so `.df-bar` sticks cleanly at `top: calc(var(--gl-h, 0px) + var(--sl-h, 66px))` directly beneath `.sl-h` (with `--gl-h` and `--sl-h` synced from `.gl-strip.offsetHeight` and `.sl-h.offsetHeight` on build, section open, diff open, layout switch, and resize). The left side of `.df-bar` is a `<button type="button" class="df-col">` that collapses the diff from any scroll position, restores scroll back below the sticky header edge if the anchor row scrolled above it, and returns focus to the triggering `.rf-trig`.
  - Scoped to `[startLine, endLine]` (against old line numbers when `status === "deleted"`) with `"Show full file diff"` / `"Show slice range"` / `"Show file diff"` controls when other hunks exist or the range has no changed lines. Oversized, binary, and unavailable diffs render a notice with an IDE fallback link (`.df-ide`, hidden in `Copy Only` mode).
  - Adjacent `-`/`+` lines pair by similarity into modified lines (`~` gutter + `.df-hd`/`.df-ha` intra-line highlights), leaving unpaired lines as pure `-`/`+`. A ~2.5–3 KB extension-aware lexical tokenizer highlights code using One Light and One Dark Pro `--sy-*` tokens built via DOM text nodes (no `innerHTML`).
  - Renders inside `dir="ltr"` containers (`unicode-bidi: isolate`) with `white-space: pre` and horizontal scroll (`overflow-x: auto`, zero soft wrapping). Synced `Unified` / `Split` view controls in `.hdr` and `.df-bar` persist in `localStorage["rw-diff-view"]` (default `'unified'`), and `Split` mode aligns `hk`, `ctx`, `del`, `add`, and `mod` rows across two side-by-side `.df-pane` panes. Completely `added` and `deleted` files auto-force `Unified` rendering (preserving `localStorage["rw-diff-view"]` and `html.dv-split`), keep `Unified` pressed, disable `Split` in `.df-bar` with a localized tooltip, and display an `Added` / `Deleted` badge.
- **Cross-Cutting Card (`.card.cc`):** Rendered at the bottom only when `crossCutting` is present, starting **expanded** by default with manual collapse persisted in `localStorage["rw-collapsed:" + headSha]` under `'cross-cutting'`. Contains its `Heads Up` items and/or `QA Check` checklist (persisted in `localStorage["rw-qa:" + headSha]` keyed by `"cross-cutting:<idx>"`), and renders a live `.sl-prog` badge in its header whenever `qa` is non-empty.
- **Print Stylesheet (`@media print`):** Forces light tokens, resets `.gl-strip` and `.sl-h` to `position: static` and `html.dv-split .wrap` to `max-width: 780px`, hides interactive chrome (`.seg`, `.ed-sel`, `.cp-btn`, `.ed-btn`, `.sl-tog svg`, `.df-bar`, `.df-btn`, `.df-col`) while keeping section headings, `.sl-prog`, and explicitly opened diffs visible (and keeping `.df-body[hidden]` hidden), forces all collapsed section bodies (`.sl-body[hidden]`) and `<details class="skim">` open, lets `.card` sections flow naturally across pages, keeps small atomic items (`.hu-item`, `.co`, `ul.chk li`) unbroken, and avoids orphaned headings (`break-after: avoid`).

---

## 9. Accessibility

- Visible focus rings (`:focus-visible`), full-header `<h2 class="sl-h"><button type="button" class="sl-tog" aria-expanded="..." aria-controls="...">` toggles (using the visible title + progress text as the accessible name rather than overriding `aria-label`), `aria-pressed` on theme and diff layout buttons, `aria-expanded`/`aria-controls` on `.rf-trig` and `aria-expanded` on `.df-col` (which returns focus to `.rf-trig` on collapse), `disabled`/`aria-disabled` with explanation tooltip on `Split` for single-sided diffs, semantic `<header>` / `<main>` / `<section>` landmarks, `lang` and `dir` on `<html>`, and localized `aria-label`s on icon-only buttons and controls.

---

## 10. Don't

No `position: fixed`, no sticky global `<header class="hdr">` or bottom `<footer>`, no `.qj` quick-jump pill strip, no `overflow: hidden` on `.card`, no `category` badges, no auto-collapse/auto-expand on checkbox toggle, no more than 2 font weights (`400` and `600`), no emoji, no shadows beyond a 1px border, no hardcoded left/right, no uppercase or letter-spacing, no diff hunks in `review-walkthrough.json`, `review-walkthrough.md`, or chat prose (HTML `Inline Diff` previews stay collapsed by default, scoped, and capped), no severity labels.

---

## 11. Verification (Deterministic Generator)

- `scripts/build-walkthrough.py` exits 0: the input JSON parses and strictly validates against Schema v3 (`walkthrough_schema.py`), all referenced paths are resolved against `git diff --name-only`, and both `review-walkthrough.md` and `review-walkthrough.html` are compiled cleanly.

---

## 12. Other Languages

The template has built-in UI strings for English (`en`) and Persian (`fa`). Direction, Persian digits (`fa`), and the Vazirmatn font follow `lang`. Other languages fall back to `en` UI labels unless extended in the template (`I` object in `walkthrough-template.html`); built-in keys are `branch`, `split`, `overview`, `affects`, `headsUp`, `check`, `filesSec`, `supTests`, `coreUnit`, `supUnit`, `huUnit`, `skim`, `skimUnit`, `rawTip`, `test`, `crossCutting`, `theme`, `sys`, `light`, `dark`, `editor`, `copy`, `copied`, `added`, `deleted`, `invalid`, `files`, `file`, `shaHint`, `diff`, `fullDiff`, `scopedDiff`, `showFileDiff`, `noRangeDiff`, `tooLarge`, `binDiff`, `noDiff`, `noChanges`, `renamedFrom`, `openIde`, `diffView`, `unified`, `splitView`, `collapseDiff`, `singleSideTip`, `sliceChk`, and `rev`.
