
import glob, json
from pathlib import Path
import pyarrow.parquet as pq
import pandas as pd
import numpy as np

log_dir = Path("/workspace/master-betting/research/model_continuous/quote_time_log/log")
files = sorted(glob.glob(str(log_dir / "snap_*.parquet")))
want = ["snapshot_id","snapshot_ts_utc","sport","series","market_type","event_ticker","game_key","ticker","game_date_pt","start_source","minutes_to_tip","pregame","side","bid","ask","strike_type","player"]
df = pd.concat([pq.read_table(f, columns=want).to_pandas() for f in files], ignore_index=True)

# Check dedup cascade strictly following v3
d = df[(df["pregame"] == True) & (df["minutes_to_tip"] >= 45.0) & (df["minutes_to_tip"] <= 75.0) & (df["game_date_pt"] <= "2026-12-26") & (df["sport"].isin(["NBA","NHL","NCAAB"])) & (~df["series"].str.contains("PROT", na=False))].copy()
d["bid_v"] = pd.to_numeric(d["bid"], errors="coerce")
d["ask_v"] = pd.to_numeric(d["ask"], errors="coerce")
d = d[(d["bid_v"] > 0) & (d["ask_v"] < 1) & (d["bid_v"] <= d["ask_v"]) & d["bid_v"].notna() & d["ask_v"].notna()].copy()
d = d[(d["ask_v"] - d["bid_v"]) <= 0.10 + 1e-9].copy()
d["_dist"] = (d["minutes_to_tip"] - 60.0).abs()
d = d.sort_values(["ticker", "side", "_dist", "snapshot_ts_utc"], ascending=[True, True, True, True]).drop_duplicates(["ticker", "side"], keep="first").drop(columns="_dist")

d["v3_type"] = np.where(d["market_type"].str.startswith("prop_"), "prop", d["market_type"])
d["mid"] = (d["bid_v"] + d["ask_v"]) / 2.0
bins = [-np.inf, 0.10, 0.30, 0.50, 0.70, 0.90, np.inf]
labels = ["<10", "10-30", "30-50", "50-70", "70-90", "90+"]
d["band"] = pd.cut(d["mid"], bins=bins, labels=labels, right=False).astype(str)

out = {"totals": {"rows": len(d), "tickers": int(d["ticker"].nunique()), "games": int(d["game_key"].nunique()), "dates": int(d["game_date_pt"].nunique())}, "by_sport_type": [], "cells": []}
print("=== BY SPORT x V3_TYPE ===")
for (sp, vt), g in d.groupby(["sport", "v3_type"]):
    rec = dict(sport=sp, type=vt, rows=len(g), tickers=int(g["ticker"].nunique()), games=int(g["game_key"].nunique()), dates=int(g["game_date_pt"].nunique()))
    out["by_sport_type"].append(rec)
    print(f"{sp:5s} {vt:9s}: rows={rec['rows']:6d} m={rec['tickers']:5d} g={rec['games']:3d} d={rec['dates']:2d}")

# Exact 66-cell table (side-mid, where each side sits in its own midpoint band; YES and NO of same ticker appear in mirror bands)
# Also report total cell-sides clearing >=60g and >=12d
print("\n=== 66 CELLS (side-mid band; mirror YES/NO sides counted in their own side-mid band) ===")
clears = 0
for sp in ["NBA", "NCAAB", "NHL"]:
    types = ["moneyline", "spread", "total"] if sp == "NCAAB" else ["moneyline", "prop", "spread", "total"]
    for vt in types:
        for b in labels:
            g = d[(d["sport"]==sp) & (d["v3_type"]==vt) & (d["band"]==b)]
            nt, ng, nd = int(g["ticker"].nunique()), int(g["game_key"].nunique()), int(g["game_date_pt"].nunique())
            ny = int((g["side"]=="yes").sum())
            nn = int((g["side"]=="no").sum())
            ok = (ng >= 60 and nd >= 12)
            clears += int(ok)
            out["cells"].append(dict(sport=sp, type=vt, band=b, rows=len(g), yes_rows=ny, no_rows=nn, tickers=nt, games=ng, dates=nd, clears=ok))
            print(f"{sp:5s} {vt:9s} {b:5s} | rows={len(g):5d} (Y={ny:4d}, N={nn:4d}) | m={nt:5d} g={ng:3d} d={nd:2d} | {'YES' if ok else 'NO '}")
print(f"CLEARS_60g_12d: {clears}/66")

# Also check if any series-level rows in manifest on Dec 24-27 mention NCAAB errors
manifest_path = log_dir / "manifest.jsonl"
ncaab_recent_errs = []
last_ncaab_snap = None
with open(manifest_path) as fh:
    for line in fh:
        r = json.loads(line)
        if r.get("rows_by_sport", {}).get("NCAAB", 0) > 0:
            last_ncaab_snap = (r["snapshot_id"], r["rows_by_sport"]["NCAAB"])
        for e in r.get("notes", {}).get("errors", []):
            if "NCAA" in e:
                ncaab_recent_errs.append((r["snapshot_id"], e))
print("LAST_NCAAB_SNAP_IN_MANIFEST:", last_ncaab_snap)
print("NCAAB_MANIFEST_ERRORS:", len(ncaab_recent_errs), ncaab_recent_errs[-5:])

# Check raw dates for all sports in Dec 20-27
rec_dates = df[df["game_date_pt"] >= "2026-12-20"].groupby(["game_date_pt", "sport"])["ticker"].nunique().unstack(fill_value=0)
print("RECENT_DATES_UNIQUE_TICKERS:\n" + rec_dates.to_string())

# Also check 15m and 120m sensitivity windows
for lbl, lo, hi in [("T-15 [5,25]", 5, 25), ("T-120 [105,135]", 105, 135)]:
    w = df[(df["pregame"]==True) & (df["minutes_to_tip"]>=lo) & (df["minutes_to_tip"]<=hi) & (df["game_date_pt"]<="2026-12-26") & (df["sport"].isin(["NBA","NHL","NCAAB"])) & (~df["series"].str.contains("PROT", na=False))].copy()
    w["bid_v"] = pd.to_numeric(w["bid"], errors="coerce"); w["ask_v"] = pd.to_numeric(w["ask"], errors="coerce")
    w = w[(w["bid_v"]>0) & (w["ask_v"]<1) & (w["bid_v"]<=w["ask_v"]) & ((w["ask_v"]-w["bid_v"])<=0.10+1e-9)]
    print(f"SENS {lbl}: m={w['ticker'].nunique()} g={w['game_key'].nunique()} d={w['game_date_pt'].nunique()}")

# Save clean filtered counts json
Path("/workspace/master-betting/research/claude_architect/c5_v3_counts_only.json").write_text(json.dumps(out, indent=2))
print("SAVED c5_v3_counts_only.json")
