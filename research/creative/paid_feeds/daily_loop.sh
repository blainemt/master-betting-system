#!/bin/bash
# Free daily loop: re-ingest paid-feed snapshots into lake bronze/silver/gold,
# and record whether a new raw snapshot landed. Does not log in to vendor sites.
cd /workspace/master-betting || exit 1
DIR=research/creative/paid_feeds
echo $$ > "$DIR/daily_loop.pid"
while true; do
  python3 "$DIR/ingest_paid_feeds.py" >> "$DIR/daily_loop.log" 2>&1
  python3 - << 'PY' >> "$DIR/daily_loop.log" 2>&1
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
PT = timezone(timedelta(hours=-8))
p = Path("data/lake/layer=gold/paid_feeds/freshness.json")
rep = json.loads(p.read_text()) if p.exists() else {}
today = datetime.now(PT).date().isoformat()
status = {"checked_at_pt": datetime.now(PT).isoformat(timespec="seconds"), "sources": {}}
for src, info in rep.get("sources", {}).items():
    newest = info.get("newest_snapshot")
    status["sources"][src] = {
        "newest_snapshot": newest,
        "has_today": newest == today,
        "age_days": info.get("age_days"),
    }
status["note"] = "Raw vendor download is the signed-in 6:15 AM paid-feed snapshot routine. This loop ingests whatever snapshots exist and flags staleness."
Path("research/creative/paid_feeds/refresh_status.json").write_text(json.dumps(status, indent=1))
print(json.dumps(status))
PY
  sleep 3600
done
