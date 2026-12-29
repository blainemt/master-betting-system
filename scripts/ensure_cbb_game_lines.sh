#!/usr/bin/env bash
# Launch a CBB-only game-line capture loop. Uses its own DB and lock so the
# running NBA/NHL/NFL capture_game_lines process is not restarted or locked.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p data/logs data/raw/gap_capture data/raw/cbb_game_lines_capture
SRC="data/raw/gap_capture/game_lines.sqlite3"
DST="data/raw/gap_capture/cbb_game_lines.sqlite3"
if [[ ! -f $DST ]]; then
  if [[ ! -f $SRC ]]; then
    echo "missing source schema $SRC" >&2
    exit 1
  fi
  python3 - <<'PY'
import sqlite3
from pathlib import Path
root = Path("/workspace/master-betting")
src = root / "data/raw/gap_capture/game_lines.sqlite3"
dst = root / "data/raw/gap_capture/cbb_game_lines.sqlite3"
if dst.exists():
    raise SystemExit(0)
source = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
dest = sqlite3.connect(dst)
try:
    for sql, in source.execute(
        "SELECT sql FROM sqlite_master WHERE type IN ('table','index','trigger') "
        "AND sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY CASE type WHEN 'table' THEN 0 ELSE 1 END, name"
    ):
        dest.execute(sql)
    dest.commit()
finally:
    dest.close()
    source.close()
print("created", dst, "schema-only")
PY
fi
PIDFILE=data/logs/cbb_game_lines.pid
if [[ -f $PIDFILE ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  echo "cbb game-lines capture already running pid=$(cat "$PIDFILE")"
  exit 0
fi
nohup python3 -u scripts/capture_game_lines.py \
  --db data/raw/gap_capture/cbb_game_lines.sqlite3 \
  --cache-dir data/raw/cbb_game_lines_capture \
  --sports CBB --loop --interval 300 \
  >>data/logs/cbb_game_lines.log 2>&1 &
echo $! > "$PIDFILE"
echo "started cbb game-lines capture pid=$(cat "$PIDFILE")"
