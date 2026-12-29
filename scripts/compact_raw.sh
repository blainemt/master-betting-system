#!/usr/bin/env bash
# Daily-safe lossless compact of cold raw captures.
# Suggested cadence: once daily, mid-morning America/Los_Angeles (after the
# overnight research window), or any time free space is under 40 GiB.
#
#   cd /workspace/master-betting && bash scripts/compact_raw.sh
#   cd /workspace/master-betting && bash scripts/compact_raw.sh --days 2 --dry-run
#
# Uses the tools venv (zstandard). Leaves data/raw/cfb and data/raw/nba_v2
# untouched: live models still read those JSON trees. Never touches live DBs
# or box-store snaps. Does not start or stop the recorder / capture loops.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY=/workspace/backups/tools/venv/bin/python
if [[ ! -x "$PY" ]]; then
  echo "missing $PY (zstandard venv)" >&2
  exit 1
fi
cd "$ROOT"
# Default to 2-day cutoff on the unattended path; callers can override.
if [[ $# -eq 0 ]]; then
  exec "$PY" "$ROOT/scripts/compact_raw.py" --days 2 --targets pm gap_raw gap_normalized gap_game_lines_raw research_finished
else
  exec "$PY" "$ROOT/scripts/compact_raw.py" "$@"
fi
