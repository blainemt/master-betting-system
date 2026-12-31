#!/usr/bin/env python3
"""DISC-016 v3 prep fix: consensus dedup (one snapshot per prop-line x TTE bin,
nearest target 360/30/5 min), mirroring DISC-011 multi-season prep. Local, lightweight.
F3 panel (f3_selected.parquet, built by prep_disc016.py from quotes_compact.parquet)
is reused unchanged; only consensus_selected is rebuilt."""
from __future__ import annotations
import json, time
import numpy as np, pandas as pd

ROOT = "/workspace/master-betting"
HERE = f"{ROOT}/research/freebuff_runs/disc016_work"
CONSENSUS = f"{ROOT}/research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
BINS = [("gt60", 60.0, 1e9, 360.0), ("m10_60", 10.0, 60.0, 30.0), ("lt10", 0.0, 10.0, 5.0)]

def log(m): print(f"[prep3 {time.strftime('%H:%M:%S')}] {m}", flush=True)

cols = ["sport","season","event_id","gid","date","market","player","pkey","line_r",
        "bucket","snapshot_ts","mtt","n_books","p","p_impl","p_under","outcome","actual",
        "eligible_min_books_2"]
d = pd.read_csv(CONSENSUS, usecols=cols)
log(f"raw {len(d):,}")
d = d[d["eligible_min_books_2"].astype(str).str.lower().eq("true")].copy()
d["slate_date"] = d["date"].astype(str)
d = d[~d["slate_date"].isin(NOV_EXCL)].copy()
d["mtt"] = pd.to_numeric(d["mtt"], errors="coerce")
d = d[d["mtt"].notna() & (d["mtt"] > 0)].copy()
mtt = d["mtt"].to_numpy(float)
bi = np.full(len(d), -1, dtype=int); tgt = np.full(len(d), np.nan)
for i,(lab,lo,hi,tg) in enumerate(BINS):
    mm = (mtt >= lo) & (mtt < hi); bi[mm]=i; tgt[mm]=tg
d = d.loc[bi>=0].copy(); d["bin_idx"]=bi[bi>=0]; d["target_min"]=tgt[bi>=0]
d["bin"] = [BINS[i][0] for i in d["bin_idx"]]
d["hit"] = pd.to_numeric(d["outcome"], errors="coerce").astype(float)
d["p"] = pd.to_numeric(d["p"], errors="coerce")
d = d[(d["hit"].isin([0.0,1.0])) & (d["p"]>0) & (d["p"]<1)].copy()
d["dist"] = (d["mtt"]-d["target_min"]).abs()
key = ["sport","season","event_id","pkey","market","line_r","bin"]
before = len(d)
d = d.sort_values(key+["dist","snapshot_ts"]).drop_duplicates(key, keep="first")
log(f"dedup {before:,} -> {len(d):,}")
d.to_parquet(f"{HERE}/consensus_selected_v3.parquet", index=False)
d.to_csv(f"{HERE}/consensus_selected_v3.csv.gz", index=False, compression="gzip")
summ = {"rows": int(len(d)),
        "seasons_bins": {f"{s}|{b}": int(v) for (s,b),v in d.groupby(["season","bin"]).size().items()},
        "dates": int(d.slate_date.nunique()),
        "sports": {k:int(v) for k,v in d.sport.value_counts().items()},
        "markets": {k:int(v) for k,v in d.market.value_counts().items()}}
print(json.dumps(summ, indent=2))
with open(f"{HERE}/coverage_v3_consensus.json","w") as fh: json.dump(summ, fh, indent=2)
