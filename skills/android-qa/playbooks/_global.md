# Global Android + Argent Playbook

Keep this file concise (under 150 lines). Edit in place and prune stale notes instead of appending duplicates.

## Devices and emulators
- **Prefer a physical device.** `project-env.ts` selects one first (USB before wireless, then emulator) and reports `deviceKind` and `scrcpyRunning`. `scrcpy -s <serial>` mirrors the screen to the laptop without adding load to the device; nothing depends on it running.
- **OEM install prompts.** On some devices (Xiaomi/POCO and other OEMs), `adb install` of an unsigned or debug APK pauses on a Google Play Protect "Send app for a security check?" dialog. Inspect with `argent run describe` and dismiss it before assuming the install failed.
- **AVD naming.** `emu-up.sh` boots `$QA_AVD`, then `Slim_Pixel`, then the first AVD `emulator -list-avds` reports. Create a small, high-DPI image once (for example `Pixel` API 34, `arm64-v8a`) and reuse it; a 720-1560-ish viewport keeps screenshots cheap to read.
- **Boot fast.** `scripts/emu-up.sh [avd] [extra flags]` waits for `sys.boot_completed` instead of guessing. Do not add `-no-window` unless the run is fully scripted; you will need screenshots.
- **Teardown clean.** `scripts/emu-down.sh [serial]` (emulators only). Never `kill -9` / `pkill -9` qemu: it dirties userdata and hangs the next cold boot.

## Argent and its tool server
- **The server must reach `adb` on `tcp:5037`.** Prefer the `tools.argent.*` MCP tools. If `list-devices` misses a booted emulator, a stale or sandboxed tool server is the usual cause: run `argent server stop` and retry. Under OpenCode, `pool: true` on the server entry shares one instance across directories instead of one per window.
- **CLI flags differ from MCP.** `argent run` device tools take `--udid <serial>`; `debugger-*` tools take `--device_id <serial>`.
- **No `gesture-long-press`.** Use `gesture-tap --clickCount 2` to select a word, or `adb -s <serial> shell input touchscreen swipe x y x y 800` for a long-press.
- **`describe` is not free.** MCP gestures return the updated screenshot and accessibility tree already. CLI `argent run gesture-*` returns only `{ tapped: true }`, so call `describe` after a CLI tap that moves coordinates.
- **Idle waits stall on animation.** Reanimated, Lottie, and blinking cursors can hang `await-screen-idle`. Pass a short `timeoutMs` (around 2000) or await a specific label with `await-ui-element`.
- **Secrets.** `{{secret:NAME}}` placeholders resolve from `~/.argent/secrets.env` (mode 600). Never print or commit a value.

## Android, React Native and Expo
- **ASCII-only text input.** `argent` keyboard and `adb shell input text` are ASCII-only and silently drop characters past roughly 250. Chunk ASCII input to about 60 characters. For Unicode, Persian, or long strings, put the text on the clipboard from JS/CDP and paste with `adb shell input keyevent 279` (`KEYCODE_PASTE`).
- **Caret placement.** `keyevent 123` (`MOVE_END`) and `122` (`MOVE_HOME`) are reliable in RTL and multiline inputs. Chain several `67` (`KEYCODE_DEL`) in one `input keyevent` call to delete quickly.
- **Full-resolution pixels.** `argent run screenshot --out <path>` downscales (a 1080x2400 screen comes back around 242x538). For glyph clipping or sub-pixel checks, and for fast burst capture, use `adb -s <serial> exec-out screencap -p > <path>.png`.
- **Metro module IDs over CDP.** Try `globalThis.__r.getModules()` inside `argent run debugger-evaluate` — Hermes exposes `globalThis`, not `global`. If `Object.keys()` comes back empty on newer Metro/Hermes, `curl -s "http://localhost:8081/index.bundle?platform=android&dev=true&minify=false"` plus `grep` resolves module IDs reliably.
- **Sub-second overlays.** A toast can vanish between two Argent calls (1–3 s each). Use a tight `adb exec-out screencap -p` loop (about 0.35 s per frame) or trigger the overlay deterministically from CDP.
- **Keyboard covers bottom CTAs.** Send hardware `back` to dismiss the IME before tapping a bottom-anchored button.
- **Expo dev menu.** Prefer `adb shell input keyevent 82` (`KEYCODE_MENU`) or Argent `button` over tapping a floating dev-menu FAB.