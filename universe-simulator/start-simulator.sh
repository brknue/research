#!/bin/sh
# Opens the simulator launcher in Firefox. Keep this terminal open while you use it.
# Rule TOOL-LAUNCH-01 (research/evidence.toml).
cd "$(dirname "$0")" || exit 1
exec python3 tools/launcher.py "$@"
