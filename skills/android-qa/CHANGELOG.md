# Changelog

## [1.0.0] - 2026-12-14

### Added

- Initial public release, generalized from a private OpenCode skill and subagent pair.
- `scripts/project-env.ts`: one-shot worktree, branch, package, device, and Metro probe.
- `scripts/emu-up.sh` / `scripts/emu-down.sh`: non-interactive emulator boot and clean shutdown.
- `scripts/logcat-snap.sh`: non-blocking logcat snapshot filtered for React Native crashes.
- `playbooks/_global.md`: machine-wide adb, Argent, and React Native knowledge.
- `playbooks/_local.md`: gitignored machine-specific overlay, read after `_global.md`.
- `agents/android-qa.md`: optional OpenCode subagent wrapper for context isolation.

### Changed

- All script paths are now skill-relative, so the workflow works from any harness directory.
- Project playbooks are local-only; the repository ships the global playbook and the template.
- The project-specific CDP helper was dropped in favor of repo-provided QA harnesses.