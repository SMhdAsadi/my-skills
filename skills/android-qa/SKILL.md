---
name: android-qa
description: "Runs Android QA workflows on an emulator or physical device: probes the worktree for its Android package and Metro state, drives the UI through Argent or adb, inspects real screenshots and logcat, debugs React Native/Expo JS state over CDP, and keeps a self-updating per-project playbook. Use when verifying Android UI changes, reproducing an Android-only bug, capturing or comparing Android screenshots, reading logcat, or testing a React Native/Expo app on a device or AVD."
license: MIT
compatibility: "macOS or Linux; bun, adb (Android platform-tools), Android SDK with an emulator or a physical device, optional scrcpy; Argent CLI plus its MCP server to drive the UI."
metadata:
  author: SMhd
  version: 1.0.0
  tags: [android, emulator, adb, qa, testing, react-native, expo, argent, logcat]
---

# Android QA workflow

"Does this actually work on Android?" should cost one probe, one pass through the UI, and one honest look at the screenshot — not a build, a boot, and forty blind taps.

Paths below are relative to this skill's directory (your harness reports it). Scripts run as-is with `bun` or `bash`.

## When this applies

- Verifying a UI change on an emulator or physical device.
- Reproducing and diagnosing an Android-only bug.
- Capturing screenshots; checking layout, RTL, clipping, or typography.
- Reading logcat, Metro state, or React Native / Expo runtime values.
- Creating or refreshing a project playbook.

Not for iOS or web. Use the matching skill for those.

## Step 1 — Load the playbook, then probe

1. Read `playbooks/_global.md` (machine-wide adb/Argent/RN knowledge). If `playbooks/_local.md` exists, read it next: it carries this machine's overrides and is never committed.
2. If `playbooks/<project>/` exists, read `00-build-and-launch.md` and `gotchas.md`. Add `01-auth-and-safety.md`, `02-ui-map.md`, or `flows/<feature>.md` only when the task touches them.
3. Probe the worktree in one call:

```sh
bun scripts/project-env.ts <worktree_dir> --reverse
```

It returns the project name, branch, `recommendedPackage`, installed matching packages, active device serial and `deviceKind`, `scrcpyRunning`, and Metro status.

## Step 2 — Device and build discipline

- **Physical device first.** The probe prefers a connected device (USB before wireless) and reports `deviceKind`. Prefer it over an emulator: no CPU/RAM burn, real GPU, real IME.
- **`scrcpy` is optional and non-blocking.** Launch `scrcpy -s <serial>` in the background if a human wants to watch. `argent` and `adb` work whether it runs or not.
- **Emulator only as fallback.** Boot with `scripts/emu-up.sh [avd]` when no physical device is attached or the user asks for one (`--emulator`). Tear down with `scripts/emu-down.sh [serial]`; never `kill -9` qemu, it dirties userdata and hangs the next cold boot.
- **Package selection.** Use `recommendedPackage`: a branch-specific dev build when installed, otherwise the generic dev build. Never silently target the production package on a personal device.
- **Build only when needed.** Reuse the installed APK plus Metro. Rebuild when the APK is missing or native code and dependencies changed. No unattended multi-APK batch builds.
- **Preserve login state.** Never clear app data unless the task is onboarding, login, or fresh-install behavior.

## Step 3 — Drive the UI and inspect the result

- **Batch in one script.** Chain independent Argent calls in a single `execute` block (list → launch → await idle → describe). Use `argent run <tool>` through the shell only when MCP is unavailable.
- **No redundant `describe`.** Gestures already return the updated screenshot and accessibility tree. Call `describe` again only after launch, URL open, screen-idle await, or a wait.
- **Coordinates come from the tree.** Take the tap point from `frame` or the normalized center. Never guess from pixels unless a playbook documents an unlabeled control.
- **Inspect every screenshot yourself.** Report what is visibly on screen: layout, RTL, clipping, text, error banners. Do not hand inspection back to the caller.
- **Debug instead of guessing.** For RN/Expo, use Argent `debugger-connect`, `debugger-evaluate`, and `debugger-log-registry` (Hermes exposes `globalThis`), plus `scripts/logcat-snap.sh` for native crashes.
- **A repo-local harness wins.** If the project ships its own QA commands (for example `bun scripts/qa …`), prefer them over hand-rolled adb/CDP — they know the app's deep links and routes. Verify the command exists before relying on it. See [references/playbook-template.md](references/playbook-template.md) for wiring one in.
- **Secrets.** Credentials live in `~/.argent/secrets.env` (mode 600) and are typed as `{{secret:NAME}}`. Never print, echo, or commit a value.
- **Teardown discipline.** Shut a device down only when asked. Never call `stop-all-simulator-servers` without scoping `devices: [...]` to what this run booted.

## Step 4 — Maintain the playbook, every run

Before reporting, update the playbooks under `playbooks/` when you learned something durable or found something stale. The full authoring contract is in [references/playbook-template.md](references/playbook-template.md).

1. **Edit in place.** Fix or merge stale bullets instead of appending contradictions. Keep `_global.md` and each project file under ~150 lines.
2. **Route by kind.** Device/adb/Argent/RN tips → `_global.md`. Anything true only of this machine (device model, tuned launcher, AVD names) → `_local.md`. Build, prebuild, Metro, launcher → `<project>/00-build-and-launch.md`. Auth and safety → `01-auth-and-safety.md`. Screens, labels, coordinates → `02-ui-map.md` or `flows/<feature>.md`. Dated quirks → `gotchas.md`.
3. **Persist only durable facts.** Stable test IDs, accessibility labels, confirmed transitions, build quirks, verified workarounds. Never a one-off network flake or an unverified guess.
4. **New project.** Create `playbooks/<project>/00-build-and-launch.md` and `gotchas.md` yourself.
5. **Do not edit `SKILL.md` or restructure `playbooks/_global.md` unless asked.** New reusable helpers go in `scripts/` and get documented in the playbook.

## Optional: delegate to the `android-qa` subagent

OpenCode users can move the whole loop out of the main context. Copy the bundled agent next to the skill:

```sh
cp agents/android-qa.md ~/.config/opencode/agents/
```

Then pass the worktree path, the acceptance criteria, and whether native code changed. The subagent runs this same workflow. Adjust its `model:` line to a provider you actually have. Other harnesses run the skill inline and lose only the context isolation.

## Reporting

Keep it short and factual:

- **Device and package:** serial, AVD or physical, package tested.
- **Outcome:** pass, fail, or blocked, with a one-line reason.
- **Observations:** what you ran, what was visible on screen, what logcat or JS showed.
- **Playbook updates:** one line naming the files you touched, or `None`.