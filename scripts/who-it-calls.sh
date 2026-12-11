#!/bin/bash
# Start Gaian with a brand-new profile, out of sight, for a while, and list every
# web address it looks up (DNS) without anyone using it.
# Usage: scripts/who-it-calls.sh [seconds] [label]
set -uo pipefail
SECS="${1:-90}"; LABEL="${2:-run}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$HERE/build/obj-gaian/dist/bin/gaian"
OUT="$HERE/logs/calls-$LABEL"
P="$(mktemp -d)"; rm -f "$OUT".*
MOZ_LOG="nsHostResolver:5" MOZ_LOG_FILE="$OUT" timeout "$SECS" "$BIN" --headless --no-remote --profile "$P" about:home >/dev/null 2>&1
cat "$OUT"* 2>/dev/null | grep -oE "Resolving host \[[^]]+\]|host \[[a-z0-9.-]+\.[a-z]{2,}\]" | grep -oE "\[[a-z0-9.-]+\]" | tr -d '[]' | sort | uniq -c | sort -rn
