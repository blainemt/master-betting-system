#!/usr/bin/env python3
import glob
import json
import shutil
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_ac1228_4_work"
INP = WORK / "inputs"
INP.mkdir(parents=True, exist_ok=True)

rows = []
for f in sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json"))):
    d = json.load(open(f))
    start = pd.to_datetime(d["startTimeUTC"], utc=True)
    et = start.tz_convert("America/New_York")
    slate = et.date().isoformat()
    if slate > "2026-12-26":
        continue
    a, h = d["awayTeam"], d["homeTeam"]
    rows.append({
        "gid": str(d["id"]),
        "slate_date": slate,
        "start_utc": d["startTimeUTC"],
        "gameDate_et": d["gameDate"],
        "away": a["abbrev"],
        "home": h["abbrev"],
        "away_score": int(a["score"]),
        "home_score": int(h["score"]),
        "total": int(a["score"]) + int(h["score"]),
        "margin_home": int(h["score"]) - int(a["score"]),
    })
box = pd.DataFrame(rows).drop_duplicates(subset=["gid"])
box.to_csv(INP / "nhl_box_finals.csv", index=False)
print("box finals", box.shape, box.slate_date.min(), box.slate_date.max(), box.slate_date.nunique())

src = ROOT / "research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet"
t = pq.read_table(src, filters=[("sport", "=", "NHL")], columns=[
    "snapshot_id", "sport", "series", "ticker", "game_start_utc",
    "minutes_to_tip", "pregame", "side", "bid", "ask", "market_status",
])
snap = t.to_pandas()
snap["game_start_et"] = pd.to_datetime(snap["game_start_utc"], utc=True).dt.tz_convert("America/New_York")
snap["slate_date"] = snap["game_start_et"].dt.date.astype(str)
snap = snap[(snap["slate_date"] <= "2026-12-26") & (snap["series"].isin(["KXNHLTOTAL", "KXNHLSPREAD", "KXNHLGAME"]))]
snap.to_parquet(INP / "f3_nhl_snapshots.parquet", index=False)
print("f3 snapshots", snap.shape, snap.slate_date.min(), snap.slate_date.max(), snap.slate_date.nunique())

daex = ROOT / "research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl"
out = []
for line in open(daex):
    d = json.loads(line)
    if d.get("sport") == "NHL" and d.get("leg_type") == "game_total" and d.get("date", "9999") <= "2026-12-26":
        out.append(d)
with open(INP / "f3_daex_nhl_85_95.jsonl", "w") as fh:
    for d in out:
        fh.write(json.dumps(d) + "\n")
print("daex nhl game_total", len(out))

copies = [
    (ROOT / "data/projection_cache/nhl_situ/team_games.pkl", "team_games.pkl"),
    (ROOT / "research/nhl_factors/games_analysis.pkl", "games_analysis.pkl"),
    (ROOT / "research/freebuff_runs/matchup_rating_work/consensus_nhl.parquet", "consensus_nhl.parquet"),
    (ROOT / "research/freebuff_runs/fbq404_work/shadow_sim.parquet", "shadow_sim.parquet"),
    (ROOT / "research/freebuff_runs/fbq732_work/maker_fill_simulator.py", "maker_fill_simulator.py"),
    (ROOT / "research/model_continuous/quote_time_log/log/manifest.jsonl", "quote_manifest.jsonl"),
    (ROOT / "research/forward_tracker/results.jsonl", "results.jsonl"),
]
for s, name in copies:
    shutil.copy2(s, INP / name)
    print("copied", name, round(s.stat().st_size / 1e6, 2), "MB")
