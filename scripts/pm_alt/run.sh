#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)"
export MB_DATA_DIR="${MB_DATA_DIR:-/workspace/master-betting/data}"
log_dir="$MB_DATA_DIR/raw/pm_alt"
# A sandbox may deny shared-data writes; keep launch diagnostics available for relaunch.
if ! mkdir -p "$log_dir" 2>/dev/null; then
  log_dir=/tmp/mb-kalt-pm-alt
  mkdir -p "$log_dir"
fi
nohup python3 -u scripts/pm_alt/collect_alt.py --data-dir "$MB_DATA_DIR" >> "$log_dir/collect.log" 2>&1 < /dev/null &
printf 'pid=%s log=%s/collect.log\n' "$!" "$log_dir"
