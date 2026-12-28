# Agent Skills Collection

[![Agent Skills Standard](https://img.shields.io/badge/Agent%20Skills-Standard-0A84FF?style=flat-square)](https://agentskills.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](LICENSE)

Skills are instruction packs your AI agent reads when a task matches. No server, no shared credentials, no configuration — install once and they work in Claude Code, Cursor, Codex, OpenCode, Antigravity, and anything else that reads the [Agent Skills standard](https://agentskills.io). The Figma skill uses a read-only token you create yourself.

---

## Install

```bash
npx skills add SMhdAsadi/my-skills
```

That installs every skill and wires them into whichever agents you already have.

```bash
npx skills add SMhdAsadi/my-skills --global              # available in every project
npx skills add SMhdAsadi/my-skills -s triage-review-comments  # just one skill
```

Prefer to manage files yourself? Each folder under `skills/` is self-contained — copy it into your agent's skills directory and you're done.

---

## The skills

### [Review walkthrough](skills/review-walkthrough/)

You're staring at a branch with fourteen changed files and no obvious place to start. This reads the diff once and hands you a short walkthrough: what actually changed, the two or three spots most likely to bite, and the order to read the files in. Every reference links straight into your editor at the right line. After that it goes quiet and waits for your questions.

> *"Walk me through the changes on this branch."*

### [Review diff](skills/review-diff/)

A skeptical, evidence-backed Decision Brief for reviewing a branch, diff, or PR/MR without walking through every file. It infers the repo's real stack and dependency versions, checks whether the change solves the right problem, surfaces only verified bugs and runtime risks (`file:line`), points out the 0–3 hard-to-reverse seams worth reading yourself, and waits for your decisions before drafting comments.

> *"/review-diff main"*

### [Triage review comments](skills/triage-review-comments/)

A skeptical Triage Brief for addressing unresolved PR/MR review comments without blindly obeying every suggestion. It audits each comment against the real codebase, callers, and installed dependencies, assigns a verdict (`Fix`, `Fix differently`, `Push back`, `Clarify`, `Defer to follow-up`), flags scope creep and hard-to-reverse seams, drafts evidence-backed pushback, and waits for your approval before touching code or replying.

> *"/triage-review-comments main"*

### [To MR comments](skills/to-mr-comments/)

The opposite direction: you have findings, not threads. This turns what you actually agreed on — or what you found in the branch diff — into a small set of GitLab comments that cite the code, sit on a line that still exists, and fit in a thread. It re-checks every anchor at the current commit, collapses duplicates, enforces a budget, and records what it rejected so "no comment" stays auditable. With `glab`, you can stage them as draft notes only you can see, then publish when you're ready.

> *"Turn these findings into MR comments — keep it to five."*

### [Figma snapshot](skills/figma-snapshot/)

The Figma tab is open, the ticket says "match the design," and your seat allows twenty API reads a month. This turns a frame link into a cached snapshot — one request for the node, none for every follow-up — and keeps the design JSON on disk where the agent can query it. Read-only, no desktop app, no MCP.

> *"Implement the empty state from this Figma link."*

### [Better Persian](skills/better-persian/)

Persian that reads like a person wrote it, not a translation engine. It picks the right register for the job — formal proposal, UI microcopy, casual message — fixes half-spaces, glyphs, and quotation marks, and removes the bureaucratic tells that make machine-written Farsi obvious.

> *"این متن را به فارسی روان بازنویسی کن."*

### [Android QA](skills/android-qa/)

"Does it work on Android?" usually costs a build, a boot, and forty blind taps. This makes it a loop you can run twice: one probe reports the device, the package, and whether Metro is up; the agent drives the real UI and reads the actual screenshot and logcat instead of trusting a diff; and every run writes what it learned into a per-project playbook. Physical device first, emulator as the fallback.

> *"Check the new composer toolbar on Android — RTL, keyboard open."*
---

## License

MIT — see [LICENSE](LICENSE).
