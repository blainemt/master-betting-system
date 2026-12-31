#!/usr/bin/env python3
"""DISC-016 lightweight local panel prep (no DB writes, <512 MB local RAM)."""
from __future__ import annotations

import json
import os
import time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
HERE = f"{ROOT}/research/freebuff_runs/disc016_work"
QUOTES = f"{ROOT}/research/freebuff_runs/fbq950_work/bundle/quotes_compact.parquet"
RESULTS = f"{ROOT}/research/forward_tracker/results.jsonl"
CONSENSUS = f"{ROOT}/research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
BINS = [("gt60", 60.0, 1e9, 360.0), ("m10_60", 10.0, 60.0, 30.0), ("lt10", 0.0, 10.0, 5.0)]


def log(msg):
    print(f"[prep {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_results():
    res = {}
    with open(RESULTS) as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("status") == "finalized" and str(o.get("result", "")).lower() in ("yes", "no"):
                res[str(o["ticker"])] = 1 if str(o["result"]).lower() == "yes" else 0
    log(f"finalized results: {len(res)}")
    return res


def build_f3(res):
    pf = pq.ParquetFile(QUOTES)
    cols = [c for c in ["ticker", "side", "sport", "series", "market_type", "game_key",
                        "game_start_utc", "ts", "minutes_to_tip", "bid", "ask", "line", "et_date"]
            if c in pf.schema_arrow.names]
    settled = set(res.keys())
    best = {}
    scanned = 0
    for batch in pf.iter_batches(batch_size=250000, columns=cols):
        d = batch.to_pandas()
        scanned += len(d)
        m = (
            d["ticker"].astype(str).isin(settled)
            & d["side"].isin(["yes", "no"])
            & (d["minutes_to_tip"] > 0)
            & (d["bid"] > 0) & (d["ask"] > 0) & (d["ask"] < 1)
        )
        d = d.loc[m]
        if len(d) == 0:
            continue
        d["spread"] = d["ask"] - d["bid"]
        d = d[(d["spread"] >= 0) & (d["spread"] <= SPREAD_MAX)]
        if len(d) == 0:
            continue
        gt = pd.to_datetime(d["game_start_utc"], utc=True)
        d["slate_date"] = gt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        d = d[~d["slate_date"].isin(NOV_EXCL)]
        if len(d) == 0:
            continue
        mtt = d["minutes_to_tip"].to_numpy(float)
        bidx = np.full(len(d), -1, dtype=int)
        tgt = np.full(len(d), np.nan)
        for bi, (lab, lo, hi, tg) in enumerate(BINS):
            mm = (mtt >= lo) & (mtt < hi)
            bidx[mm] = bi
            tgt[mm] = tg
        ok = bidx >= 0
        if not ok.any():
            continue
        d = d.loc[ok].copy()
        d["bin_idx"] = bidx[ok]
        d["target_min"] = tgt[ok]
        d["dist"] = np.abs(d["minutes_to_tip"] - d["target_min"])
        d = d.sort_values("dist", kind="mergesort").drop_duplicates(
            subset=["ticker", "side", "bin_idx"], keep="first")
        for row in d.itertuples(index=False):
            key = (row.ticker, row.side, int(row.bin_idx))
            old = best.get(key)
            if old is None or row.dist < old[0]:
                best[key] = (float(row.dist), row)
        del d
    rows = []
    for (ticker, side, bi), (dist, row) in best.items():
        rows.append({
            "ticker": ticker, "side": side, "bin": BINS[bi][0], "bin_idx": bi,
            "sport": row.sport, "series": row.series, "market_type": row.market_type,
            "game_key": row.game_key, "game_start_utc": str(row.game_start_utc),
            "snapshot_ts_utc": str(row.ts), "minutes_to_tip": float(row.minutes_to_tip),
            "bid": float(row.bid), "ask": float(row.ask), "spread": float(row.spread),
            "line": float(row.line) if pd.notna(row.line) else np.nan,
            "slate_date": row.slate_date, "et_date_check": str(row.et_date),
            "y_yes": res[ticker],
        })
    out = pd.DataFrame(rows)
    out["hit"] = np.where(out["side"].eq("yes"), out["y_yes"], 1.0 - out["y_yes"])
    out["mid"] = (out["bid"] + out["ask"]) / 2.0
    out["fee"] = np.ceil(0.07 * out["ask"] * (1.0 - out["ask"]) * 100.0) / 100.0
    out.to_parquet(f"{HERE}/f3_selected.parquet", index=False)
    log(f"scanned {scanned:,} -> selected {len(out):,} rows, tickers {out.ticker.nunique():,}, "
        f"dates {out.slate_date.nunique()}, bins {out['bin'].value_counts().to_dict()}")
    return out


def build_consensus():
    d = pd.read_csv(CONSENSUS)
    d = d[d["eligible_min_books_2"].astype(str).str.lower().eq("true")].copy()
    d["slate_date"] = d["date"].astype(str)
    d = d[~d["slate_date"].isin(NOV_EXCL)].copy()
    d["mtt"] = pd.to_numeric(d["mtt"], errors="coerce")
    d = d[d["mtt"].notna() & (d["mtt"] > 0)]
    mtt = d["mtt"].to_numpy(float)
    bi = np.full(len(d), -1, dtype=int)
    for i, (lab, lo, hi, tg) in enumerate(BINS):
        bi[(mtt >= lo) & (mtt < hi)] = i
    d = d.loc[bi >= 0].copy()
    d["bin_idx"] = bi[bi >= 0]
    d["bin"] = [BINS[i][0] for i in d["bin_idx"]]
    d["hit"] = pd.to_numeric(d["outcome"], errors="coerce").astype(float)
    d["p"] = pd.to_numeric(d["p"], errors="coerce")
    d = d[(d["hit"].isin([0.0, 1.0])) & (d["p"] > 0) & (d["p"] < 1)]
    d.to_parquet(f"{HERE}/consensus_selected.parquet", index=False)
    log(f"consensus {len(d):,} rows, seasons {d.season.value_counts().to_dict()}, "
        f"bins {d['bin'].value_counts().to_dict()}, dates {d.slate_date.nunique()}")
    return d


if __name__ == "__main__":
    res = load_results()
    f3 = build_f3(res)
    cons = build_consensus()
    summary = {
        "f3_rows": int(len(f3)), "f3_tickers": int(f3.ticker.nunique()),
        "f3_dates": int(f3.slate_date.nunique()),
        "f3_bins": {k: int(v) for k, v in f3["bin"].value_counts().items()},
        "f3_markets": {k: int(v) for k, v in f3["market_type"].value_counts().items()},
        "f3_prop_rows": int(f3["market_type"].astype(str).str.startswith("prop_").sum()),
        "f3_prop_tickers": int(f3.loc[f3["market_type"].astype(str).str.startswith("prop_"), "ticker"].nunique()),
        "f3_prop_dates": int(f3.loc[f3["market_type"].astype(str).str.startswith("prop_"), "slate_date"].nunique()),
        "consensus_rows": int(len(cons)),
        "consensus_seasons": {k: int(v) for k, v in cons["season"].value_counts().items()},
        "consensus_bins": {k: int(v) for k, v in cons["bin"].value_counts().items()},
    }
    with open(f"{HERE}/coverage.json", "w") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))
