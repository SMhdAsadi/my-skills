#!/usr/bin/env bash
set -euo pipefail

# Non-blocking Android logcat snapshot filtered for RN / Expo / crashes.
# Usage: logcat-snap.sh [--serial <id>] [--lines 200] [--pkg <package>] [--grep <pattern>] [--clear]

SERIAL=""
LINES=200
PKG=""
PATTERN="ReactNativeJS|AndroidRuntime|FATAL|ReactNative|Expo|Error|Exception"
CLEAR=0

while [ $# -gt 0 ]; do
  case "$1" in
    --serial) SERIAL="$2"; shift 2 ;;
    --lines) LINES="$2"; shift 2 ;;
    --pkg) PKG="$2"; shift 2 ;;
    --grep) PATTERN="$2"; shift 2 ;;
    --clear) CLEAR=1; shift ;;
    *) shift ;;
  esac
done

ADB="adb"
[ -n "$SERIAL" ] && ADB="adb -s $SERIAL"

if [ "$CLEAR" -eq 1 ]; then
  $ADB logcat -c
  echo "logcat_cleared"
  exit 0
fi

if [ -n "$PKG" ]; then
  PID=$($ADB shell pidof -s "$PKG" 2>/dev/null | tr -d '\r' || true)
  if [ -n "$PID" ]; then
    $ADB logcat -d --pid="$PID" -t "$LINES" | grep -E "$PATTERN" || true
    exit 0
  fi
fi

$ADB logcat -d -t "$LINES" | grep -E "$PATTERN" || true
