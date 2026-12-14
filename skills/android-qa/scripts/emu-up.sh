#!/usr/bin/env bash
set -euo pipefail

# Fast, non-interactive Android emulator booter.
# Uses a local `emu` wrapper when one is on PATH, otherwise the SDK `emulator`.
# Usage: emu-up.sh [avd_name] [extra_emu_flags...]   (default: $QA_AVD, then Slim_Pixel)

AVD="${1:-${QA_AVD:-Slim_Pixel}}"
if [ $# -ge 1 ]; then
  shift
fi

EXISTING=$(adb devices | awk '/^emulator-[0-9]+\s+device$/ {print $1; exit}')
if [ -n "$EXISTING" ]; then
  echo "$EXISTING"
  exit 0
fi

if command -v emu >/dev/null 2>&1; then
  emu "$AVD" "$@" >/dev/null
else
  nohup emulator -avd "$AVD" -no-snapshot -no-boot-anim -no-audio "$@" >/tmp/android-emu-"$AVD".log 2>&1 &
fi

SECONDS=0
SERIAL=""
while [ $SECONDS -lt 120 ]; do
  SERIAL=$(adb devices | awk '/^emulator-[0-9]+\s+device$/ {print $1; exit}')
  if [ -n "$SERIAL" ]; then
    BOOTED=$(adb -s "$SERIAL" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')
    if [ "$BOOTED" = "1" ]; then
      echo "$SERIAL"
      exit 0
    fi
  fi
  sleep 1
done

echo "ERROR: Emulator $AVD timed out waiting for boot" >&2
exit 1
