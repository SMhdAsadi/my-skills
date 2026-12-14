# Android QA

Turn "does it work on Android?" into a loop you can run twice.

One probe tells you which device is attached, which package is installed, and whether Metro is up. Then you drive the real UI — Argent or plain adb — and read the actual screenshot and logcat instead of trusting a diff. Every run writes what it learned back into a per-project playbook, so the second time costs a fraction of the first.

Physical device first, emulator as a fallback.

```bash
npx skills add SMhdAsadi/my-skills -s android-qa
```

## What's in here

```
android-qa/
├── SKILL.md                        # the workflow contract
├── references/
│   ├── setup.md                    # one-time machine setup (adb, AVD, Argent, secrets)
│   └── playbook-template.md        # how project playbooks are structured and maintained
├── agents/android-qa.md            # optional OpenCode subagent (keeps UI loops out of main context)
├── playbooks/
│   ├── _global.md                  # machine-wide adb / Argent / RN knowledge
│   └── _local.md                   # optional: this machine's overrides (gitignored)
└── scripts/
    ├── project-env.ts              # worktree + package + device + Metro probe
    ├── emu-up.sh                   # non-interactive emulator boot
    ├── emu-down.sh                 # clean emulator shutdown
    └── logcat-snap.sh              # instant logcat snapshot, filtered for RN crashes
```

## Prerequisites

See [references/setup.md](references/setup.md). Short version: `bun`, `adb`, an Android SDK with an AVD or a physical device, and the Argent CLI plus its MCP server. `scrcpy` is optional and lets you watch the device.

Without Argent you can still run the skill — the workflow falls back to `adb shell input` and `screencap`, just slower and without the accessibility tree.

## Playbooks

`playbooks/_global.md` ships with the skill and holds machine-wide knowledge. Project playbooks are **created locally at runtime** under `playbooks/<project>/` and are not part of this repository: they fill up with package names, internal routes, test IDs, and branch quirks that belong to the repo you tested, not here.

`playbooks/_local.md` is the machine-specific seam: your device model, your AVD names, the path to a tuned launcher. It is gitignored, read after `_global.md`, and never leaves the machine.

[references/playbook-template.md](references/playbook-template.md) documents the file roles, the ~150-line budget, and the dated-`gotchas` convention.

## Working from a checkout

If you keep this repository on disk, symlink the skill in instead of copying it. Edits and `git pull` take effect immediately, and the playbooks the agent writes stay outside git because `playbooks/.gitignore` ignores everything but `_global.md`.

```bash
ln -sfn "$PWD/skills/android-qa" ~/.config/opencode/skills/android-qa
```

Use whichever skills directory your harness reads (`~/.claude/skills`, `~/.agents/skills`, …).

## Safety

- Credentials never live in playbooks. Use `{{secret:NAME}}` placeholders backed by `~/.argent/secrets.env`.
- The workflow never clears app data unless the task is login or onboarding.
- It will not point you at a release build when a dev build is what you meant to test.