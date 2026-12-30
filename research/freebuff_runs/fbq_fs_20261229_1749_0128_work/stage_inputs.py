#!/usr/bin/env python3
"""Stage exported research inputs for Agent37 run (<=100MB upload cap).

Reads only research exports and data/raw/cfb JSON/parquet (no SQLite).
Writes only inside research/freebuff_runs/fbq_fs_20261229_1749_0128_work/input.
"""
import glob
import json
import os
import shutil
import tarfile
from pathlib import Path

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_fs_20261229_1749_0128_work"
INP = WORK / "input"

def cpy(src, rel):
    dst = INP / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

# 1) games / players
cpy(ROOT / "data/raw/cfb/games.jsonl", "data/raw/cfb/games.jsonl")
cpy(ROOT / "data/raw/cfb/players.jsonl", "data/raw/cfb/players.jsonl")

# 2) summary JSON bundle (non-receipt only) -> tar.gz (compressed, <100MB cap)
bundle = INP / "data/raw/cfb/summary_bundle.tar.gz"
bundle.parent.mkdir(parents=True, exist_ok=True)
n = 0
with tarfile.open(bundle, "w:gz") as tf:
    for p in sorted((ROOT / "data/raw/cfb/summary").glob("*.json")):
        if "receipt" in p.name:
            continue
        tf.add(p, arcname=p.name)
        n += 1
print("summary bundle files", n, "MB", round(bundle.stat().st_size / 1e6, 2))

# 3) events / event_odds
cpy(ROOT / "data/odds_api_historical/events/sport=ncaaf/events.parquet",
    "data/odds_api_historical/events/sport=ncaaf/events.parquet")
for f in sorted(glob.glob(str(ROOT / "data/odds_api_historical/event_odds/sport=ncaaf/kind=close/*.parquet"))):
    cpy(f, "data/odds_api_historical/event_odds/sport=ncaaf/kind=close/" + os.path.basename(f))

# 4) Kalshi ladder logs (skip .tmp)
for f in sorted(glob.glob(str(ROOT / "research/ncaaf_specialist/ladder_log/ladders_*.csv.gz"))):
    cpy(f, "research/ncaaf_specialist/ladder_log/" + os.path.basename(f))

# 5) frozen evaluator / blind recompute / shadow_sim
cpy(ROOT / "research/freebuff_runs/frozen_evaluator.py", "research/freebuff_runs/frozen_evaluator.py")
cpy(ROOT / "research/freebuff_runs/blind_recompute.py", "research/freebuff_runs/blind_recompute.py")
cpy(ROOT / "research/freebuff_runs/label_sanity.py", "research/freebuff_runs/label_sanity.py")
cpy(ROOT / "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "research/freebuff_runs/fbq404_work/shadow_sim.parquet")

# 6) local audit (lightweight, already computed from read-only exports)
audit = {
    "quote_time_log": {"rows": 3432646, "ncaaf_rows": 0},
    "results_jsonl": {"rows": 35508, "ncaaf_rows": 0},
    "shadow_sim": {"NBA": 5536, "NCAAB": 3889, "NHL": 564},
    "fs_parlay_legs": {
        "status": "present_research_export_symlink",
        "ncaaf_rows": 0,
        "sports": {"NBA": 779307, "NFL": 82076, "NCAAB": 68286, "NHL": 20302},
        "note": "no NCAAF rows; translated_main_fair rows used=0",
    },
    "translated_main_fair_used": 0,
    "maker_roi_claim": False,
}
(INP / "audit_local.json").write_text(json.dumps(audit, indent=2))

# size check
total = sum(p.stat().st_size for p in INP.rglob("*") if p.is_file())
print("total input bytes", total, "MB", round(total / 1e6, 2))
big = sorted(((p.stat().st_size, str(p.relative_to(INP))) for p in INP.rglob("*") if p.is_file()), reverse=True)[:8]
for s, name in big:
    print(round(s / 1e6, 2), "MB", name)
