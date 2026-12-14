# Setup

One-time machine setup. Nothing here is Android-specific magic, but each piece is a different failure mode when missing.

## Required

| Tool | Why | Check |
| --- | --- | --- |
| `bun` | runs `scripts/project-env.ts` | `bun --version` |
| `adb` | devices, install, logcat, screencap | `adb devices` |
| Android SDK + AVD, or a device | something to drive | `emulator -list-avds` |
| Argent CLI + MCP server | accessibility tree, gestures, CDP | `argent --version` |

`adb` and `emulator` must be on `PATH`. On macOS they live under `~/Library/Android/sdk/platform-tools` and `~/Library/Android/sdk/emulator`; on Linux, wherever your distribution or Android Studio put them.

## Optional

- **`scrcpy`** mirrors the device screen so a human can watch. `brew install scrcpy` on macOS, the distro package elsewhere.
- **`glab` / `gh`** only if your project playbook drives a review flow.

## Argent

The CLI does the work; the MCP server is what lets an agent call it without shelling out per step.

```sh
argent --version          # 0.34 or newer is what this skill was written against
argent server stop        # recover from a stale tool server
```

Register the MCP server in your harness config. For OpenCode, in `~/.config/opencode/opencode.jsonc`:

```jsonc
{
  "mcp": {
    "servers": {
      "argent": {
        "type": "local",
        "command": ["argent", "mcp"],
        "pool": true
      }
    }
  }
}
```

`pool: true` keeps one server shared across open directories. Without it, every window spawns its own copy and memory use multiplies.

Add a permission entry if your harness requires one:

```jsonc
{ "permissions": [{ "action": "argent_*", "resource": "*", "effect": "allow" }] }
```

## Secrets

Create the file once, keep it out of every repo:

```sh
install -m 600 /dev/null ~/.argent/secrets.env
```

Then reference values as `{{secret:NAME}}` in prompts and playbooks. The placeholder is resolved at input time, so the plaintext never enters a log or a commit.

Note that `adb`, `scrcpy`, and `emulator` all need the *device* to be authorized: accept the RSA fingerprint prompt on screen, and unlock the device before the first gesture or the accessibility tree comes back empty.

## An AVD worth keeping

```sh
sdkmanager "system-images;android-34;google_apis;arm64-v8a"
avdmanager create avd -n Slim_Pixel -k "system-images;android-34;google_apis;arm64-v8a" -d pixel_6
scripts/emu-up.sh Slim_Pixel
```

Use `x86_64` instead of `arm64-v8a` on an Intel host. A modest resolution boots faster and produces screenshots that are cheaper to read; you rarely need a 1440p panel to spot a clipped label.