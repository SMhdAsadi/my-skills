#!/usr/bin/env bash
set -euo pipefail

# Cleanly shut down running Android emulator(s) without dirtying userdata.
# Usage: emu-down.sh [serial]

TARGET="${1:-}"

if [ -n "$TARGET" ]; then
  adb -s "$TARGET" emu kill >/dev/null 2>&1 || true
  echo "killed:$TARGET"
  exit 0
fi

SERIALS=$(adb devices | awk '/^emulator-[0-9]+\s+device$/ {print $1}')
if [ -z "$SERIALS" ]; then
  echo "none_running"
  exit 0
fi

for s in $SERIALS; do
  adb -s "$s" emu kill >/dev/null 2>&1 || true
  echo "killed:$s"
done
