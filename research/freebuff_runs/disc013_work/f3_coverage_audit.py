#!/usr/bin/env python3
"""DISC-013 F3 coverage audit (local, lightweight streaming).

Reads research/model_continuous/quote_time_log/log/snap_*.parquet and
research/forward_tracker/results.jsonl. One selected real Kalshi pregame quote per
(ticker, side) nearest to 60 minutes before tip. ET slate_date derived from UTC
game_start_utc via America/New_York. Writes only a compact coverage JSON.
"""
import glob, json, os, time
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
OUT = f"{ROOT}/research/freebuff_runs/disc013_work"
QUOTE_GLOB = f"{ROOT}/research/model_continuous/quote_time_log/log/snap_*.parquet"
RESULTS_JL = f"{ROOT}/research/forward_tracker/results.jsonl"
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
TARGET = 60.0
NOV_EXCL = {"2026-11-28", "2026-11-29"}

res = {}
with open(RESULTS_JL) as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        rr = str(o.get("result", "")).lower()
        if o.get("status") == "finalized" and rr in ("yes", "no"):
            res[str(o["ticker"])] = 1 if rr == "yes" else 0
print("finalized results tickers", len(res), flush=True)

cols_want = ["ticker", "side", "series", "sport", "market_type", "game_start_utc",
             "minutes_to_tip", "bid", "ask", "ask_valid", "pregame"]
best = {}
files = sorted(glob.glob(QUOTE_GLOB))
n_scanned = 0
t0 = time.time()
for i, fp in enumerate(files):
    s = pq.read_schema(fp)
    cols = [c for c in cols_want if c in s.names]
    df = pd.read_parquet(fp, columns=cols)
    n_scanned += len(df)
    d = df[df["ticker"].astype(str).isin(res)].copy()
    if len(d) == 0:
        continue
    d = d[d["side"].isin(["yes", "no"]) & d["pregame"].astype(bool) & d["ask_valid"].astype(bool)]
    for c in ["bid", "ask", "minutes_to_tip"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[(d["bid"] > 0) & (d["ask"] > 0) & (d["ask"] < 1) & (d["minutes_to_tip"] > 0)]
    d["spread"] = d["ask"] - d["bid"]
    d = d[(d["spread"] >= 0) & (d["spread"] <= SPREAD_MAX)]
    if len(d) == 0:
        continue
    gt = pd.to_datetime(d["game_start_utc"], utc=True)
    d["slate_date"] = gt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    d = d[~d["slate_date"].isin(NOV_EXCL)]
    if len(d) == 0:
        continue
    d["dist"] = (d["minutes_to_tip"] - TARGET).abs()
    for r in d.itertuples(index=False):
        key = (str(r.ticker), str(r.side))
        old = best.get(key)
        if old is None or r.dist < old[0]:
            best[key] = (float(r.dist), str(r.slate_date), str(r.sport), str(r.ticker),
                         str(r.side), float(r.ask), int(res[str(r.ticker)]))
    if (i + 1) % 100 == 0:
        print(f"scanned {i+1}/{len(files)} rows={n_scanned} kept={len(best)} {time.time()-t0:.0f}s", flush=True)

df = pd.DataFrame([v[1:] for v in best.values()], columns=["slate_date", "sport", "ticker", "side", "ask", "y"])
df["hit"] = np.where(df["side"].eq("yes"), df["y"], 1 - df["y"])
cov = {
    "n_files": len(files),
    "raw_rows_scanned": int(n_scanned),
    "selected_rows": int(len(df)),
    "unique_tickers": int(df["ticker"].nunique()),
    "n_dates": int(df["slate_date"].nunique()),
    "date_min": str(df["slate_date"].min()),
    "date_max": str(df["slate_date"].max()),
    "rows_by_sport": {k: int(v) for k, v in df["sport"].value_counts().items()},
    "dates_by_sport": {k: int(v) for k, v in df.groupby("sport")["slate_date"].nunique().items()},
    "date_counts": {k: int(v) for k, v in df["slate_date"].value_counts().sort_index().items()},
    "mean_ask": float(df["ask"].mean()),
    "mean_hit": float(df["hit"].mean()),
}
with open(f"{OUT}/f3_coverage.json", "w") as fh:
    json.dump(cov, fh, indent=2)
print(json.dumps(cov, indent=2))
