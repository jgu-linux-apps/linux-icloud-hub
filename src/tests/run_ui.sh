#!/bin/bash
# Isolated UI screenshots: own D-Bus session, memory capped at 2 GB, no swap.
# Usage: tests/run_ui.sh OUT_DIR light|dark today|apps|search [query]
cd "$(dirname "$0")/.."
exec systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0 \
  dbus-run-session -- env GTK_A11Y=none timeout 60 python3 tests/shots.py "$@"
