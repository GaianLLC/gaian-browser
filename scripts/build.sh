#!/bin/bash
# Build Gaian and record how long it took and its peak memory.
# Usage: scripts/build.sh 153.8.0esr
set -euo pipefail
V="$1"; DIR="firefox-${V%esr}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$HERE/logs"
LOG="$HERE/logs/build-$V-$(date +%Y%m%d-%H%M).log"
cd "$HERE/build/$DIR"
export MOZCONFIG="${GAIAN_MOZCONFIG:-$HERE/mozconfig}"   # mozconfig.updater: the self-updating build, in its own folder
export MOZBUILD_STATE_PATH="$HOME/.mozbuild"
export PATH="$HOME/.cargo/bin:$PATH"   # Rust 1.94.1 (rustup, home folder only), as Mozilla uses for ESR 153
/usr/bin/time -v ./mach --no-interactive build > "$LOG" 2>&1 || { echo "Build failed; see $LOG"; tail -30 "$LOG"; exit 1; }
grep -E "Elapsed \(wall clock\)|Maximum resident" "$LOG"
echo "Log: $LOG"
