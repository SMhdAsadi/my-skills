# Playbook template

The playbook is the only part of this skill that gets better on its own. It is also the only part that goes stale.

## Layout

```
playbooks/
├── _global.md                     # machine-wide: adb, Argent, RN, Expo. Ships with the skill.
├── _local.md                      # this machine's overrides: device model, launcher, AVDs. Never committed.
└── <project>/
    ├── 00-build-and-launch.md      # variants, prebuild, Metro, dev launcher, package names
    ├── 01-auth-and-safety.md       # login flow, secrets, rules about real accounts
    ├── 02-ui-map.md                # screens, labels, coordinates, repo QA helpers
    ├── flows/<feature>.md          # optional deep notes for one large flow
    └── gotchas.md                  # dated, prunable quirks
```

`<project>` is the repository name, lowercased, with worktrees of the same repo sharing one folder. Project folders are created at runtime and live only on the machine that tested the app — they accumulate package names, internal routes, and test IDs that do not belong in a public repository.

`_local.md` is the seam between a shared skill and a specific laptop. `_global.md` ships in the repository and is the same for everyone; `_local.md` is gitignored and only exists where someone runs the tests. Put your device model, your AVD names, the absolute path of a tuned launcher, and any other fact that would be wrong on someone else's machine there. The agent reads it after `_global.md`, so a local entry quietly overrides a general one.

## File roles

| File | Holds | Does not hold |
| --- | --- | --- |
| `00-build-and-launch.md` | build variants, prebuild steps, Metro port and start command, which package maps to which variant | screen details |
| `01-auth-and-safety.md` | how to reach a signed-in state, which secret names exist, what must never be tapped on a real account | passwords |
| `02-ui-map.md` | navigation graph, stable labels and test IDs, RTL coordinates, the repo's own QA command surface | prose about the feature |
| `gotchas.md` | dated quirks with a workaround, `[YYYY-MM-DD]` prefixed | anything you have not verified |
| `flows/<feature>.md` | a long multi-screen flow that would otherwise bloat `02-ui-map.md` | one-off observations |

## Rules

1. **Edit in place.** Merge a duplicate instead of appending its contradiction two bullets down. Stale notes cost more than missing ones: they make the agent confidently wrong.
2. **Stay under ~150 lines per file.** Over that, split into `flows/<feature>.md`.
3. **Dated quirks.** `gotchas.md` entries start with `[YYYY-MM-DD]` so a reader can judge age at a glance. Prune entries whose behavior is gone.
4. **Durable facts only.** A stable test ID, a confirmed transition, a build flag, a verified workaround. Not a network flake, not a guess.
5. **Never a credential.** Secret names are fine, values are not. `{{secret:NAME}}` in the instruction, `~/.argent/secrets.env` on disk.
6. **Coordinates are last resort.** Prefer a label or test ID. When a control has no identifier, record the coordinate *and* the screenshot state it applies to.

## Writing the first entry for a new project

After the first successful run you should be able to answer:

- Which package did I install, and which one does the branch build?
- What starts Metro, on which port, and does the device need `adb reverse`?
- How do I get to a signed-in state without a human?
- What are the five screens this project actually uses?
- What broke, and what fixed it?

If your repo ships its own QA harness (a `scripts/qa`-style command with `open`, `nav`, `eval-state`), document its verbs in `02-ui-map.md` and prefer them in the workflow — they already encode the deep links and route names that would otherwise have to be rediscovered. When a project has no such harness and you keep writing the same adb/CDP incantation, that is the signal to add one to the project, not to grow the playbook.