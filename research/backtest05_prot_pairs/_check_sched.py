#!/usr/bin/env python3
import json, glob, urllib.request, subprocess
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd

root = Path("/workspace/master-betting")

# Check public NBA schedule access via curl
for url in [
    "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json",
    "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261221",
]:
    r = subprocess.run(["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code} %{size_download}", "-A", "Mozilla/5.0", "--max-time", "10", url], capture_output=True, text=True)
    print("curl", url[:60], "->", r.stdout, r.stderr[:80])

# Check quote_time_log game_start_utc coverage for Dec 21-25 NBA games
snaps = sorted(glob.glob(str(root / "research/model_continuous/quote_time_log/log/snap_2026122[1-6]*.parquet")))
print(f"\nsnaps Dec 21-26: {len(snaps)}")
games = {}
for p in snaps:
    df = pd.read_parquet(p, columns=["sport", "event_ticker", "game_key", "game_start_utc", "game_start_pt", "start_source", "kalshi_occurrence_utc"])
    df = df[df["sport"] == "NBA"].drop_duplicates("game_key")
    for _, row in df.iterrows():
        gk = str(row["game_key"])
        if gk not in games:
            games[gk] = {
                "game_key": gk,
                "event_ticker_sample": str(row["event_ticker"]),
                "game_start_utc": str(row["game_start_utc"]),
                "game_start_pt": str(row["game_start_pt"]),
                "start_source": str(row["start_source"]),
                "kalshi_occurrence_utc": str(row["kalshi_occurrence_utc"]),
            }
print(f"unique NBA games in Dec 21-26 snaps: {len(games)}")
for k in sorted(games)[:15]:
    print(" ", games[k]["game_key"], games[k]["game_start_utc"], games[k]["start_source"])

# Check D18_80P_* in data/real_kalshi_combos.jsonl
d18_lines = []
with open(root / "data/real_kalshi_combos.jsonl") as f:
    for i, line in enumerate(f, 1):
        if "D18_80P_" in line:
            o = json.loads(line)
            d18_lines.append((i, o.get("tag"), o.get("event") or o.get("row_type") or "placed", o.get("allin") or o.get("stake"), o.get("contracts"), o.get("fee")))
print(f"\nD18_80P_* lines in real_kalshi_combos.jsonl: {len(d18_lines)}")
for x in d18_lines:
    print(" ", x)
