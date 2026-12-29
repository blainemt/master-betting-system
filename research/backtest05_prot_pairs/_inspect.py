#!/usr/bin/env python3
import json, glob, os
from pathlib import Path
import pandas as pd

root = Path("/workspace/master-betting")

with open(root / "research/freebuff_runs/fbq742_podcast_alpha_4_early_injury_exits_protected_vs_standard_settlement.json") as f:
    j = json.load(f)
print("=== FBQ-742 keys ===", list(j.keys()))
for k in j:
    if any(w in k.lower() for w in ("pair", "prot", "quote", "audit", "basis", "lag")):
        v = j[k]
        print(f"--- {k} ---", json.dumps(v)[:1000])

snaps = sorted(glob.glob(str(root / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
print(f"\n=== quote_time_log snaps: count={len(snaps)} ===")
if snaps:
    print("first:", os.path.basename(snaps[0]), "last:", os.path.basename(snaps[-1]))
    df = pd.read_parquet(snaps[-1])
    print("cols:", list(df.columns))
    if "series" in df.columns:
        print("series:", df["series"].value_counts().to_dict())
        prot_rows = df[df["series"].astype(str).str.contains("PROT", na=False)]
        print("PROT rows in latest snap:", len(prot_rows))

sums = sorted(glob.glob(str(root / "data/raw/nba_v2/summary/*.json")))
boxes = sorted(glob.glob(str(root / "data/raw/nba_box/*.json")))
print(f"\n=== raw nba files: summary={len(sums)}, box={len(boxes)} ===")
dec_games = []
for p in sums[-40:]:
    try:
        with open(p) as f:
            s = json.load(f)
        comp = s.get("header", {}).get("competitions", [{}])[0]
        d = comp.get("date", "")
        if d >= "2026-12-20":
            dec_games.append((d, s.get("header", {}).get("shortName", ""), os.path.basename(p)))
    except Exception:
        pass
print(f"recent summary games >= Dec 20: {len(dec_games)}")
for g in sorted(dec_games)[-15:]:
    print(" ", g)
if boxes:
    with open(boxes[-1]) as f:
        b = json.load(f)
    print("sample box:", os.path.basename(boxes[-1]), "keys:", list(b.keys())[:10])
    comp = b.get("header", {}).get("competitions", [{}])[0]
    print("  box header date:", comp.get("date"), "shortName:", b.get("header", {}).get("shortName"))
