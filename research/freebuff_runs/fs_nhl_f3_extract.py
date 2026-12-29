#!/usr/bin/env python3
"""FS-NHL helper: extract compact Dec-2026 Kalshi NHL prop forward rows and F3 coverage.

Read-only inputs:
  research/model_continuous/quote_time_log/log/*.parquet
  research/forward_tracker/results.jsonl
  data/leg_prob_sidecar.jsonl
Outputs only inside research/freebuff_runs/fs_nhl_work/.
ET slate dates are derived from UTC timestamps with America/New_York (no UTC [:10] slicing).
"""
from __future__ import annotations

import glob
import json
import os
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fs_nhl_work")
os.makedirs(WORK, exist_ok=True)
ET = ZoneInfo("America/New_York")
QLOG = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SIDECAR = os.path.join(ROOT, "data", "leg_prob_sidecar.jsonl")


def to_et_date(series):
    s = pd.to_datetime(series, utc=True, errors="coerce")
    return s.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def main():
    results = {}
    for line in open(RESULTS):
        try:
            d = json.loads(line)
        except Exception:
            continue
        results[d.get("ticker")] = d

    files = sorted(glob.glob(QLOG))
    cols = [
        "snapshot_id", "snapshot_ts_utc", "sport", "series", "market_type",
        "event_ticker", "game_key", "ticker", "line", "strike_type", "game_id",
        "game_start_utc", "game_date_pt", "minutes_to_tip", "pregame",
        "yes_bid", "yes_ask", "no_bid", "no_ask", "side", "ask", "bid",
        "ask_valid", "mid", "player", "team", "kalshi_title", "yes_sub_title",
        "model_p", "model_p_raw", "model_status", "injury_status",
    ]
    nhl_parts = []
    g_rows = 0
    g_ts = set()
    g_dates = set()
    g_join_rows = 0
    g_join_ts = set()
    g_join_dates = set()
    series_nhl = {}
    file_missing = 0
    for i, f in enumerate(files):
        try:
            t = pq.read_table(f, columns=cols)
            d = t.to_pandas()
        except Exception:
            # retry with available subset
            try:
                schema = set(pq.read_schema(f).names)
                cc = [c for c in cols if c in schema]
                d = pq.read_table(f, columns=cc).to_pandas()
                file_missing += 1
            except Exception:
                continue
        if "game_start_utc" not in d.columns:
            continue
        d = d[d["sport"].astype(str).str.upper().isin(["NHL", "NBA", "NFL", "NCAAB", "MLB", "CBB", "NHL"])].copy()
        if len(d) == 0:
            continue
        # keep Dec 2026 ET slate date only
        d["slate_date_et"] = to_et_date(d["game_start_utc"])
        d = d[d["slate_date_et"].astype(str).str.startswith("2026-12")]
        if len(d) == 0:
            continue
        # global coverage (all sports) Dec 2026
        g_rows += len(d)
        g_ts.update(zip(d["ticker"].astype(str), d["side"].astype(str)))
        g_dates.update(d["slate_date_et"].dropna().unique().tolist())
        tick = d["ticker"].astype(str)
        has_res = tick.isin(results.keys())
        if has_res.any():
            dj = d[has_res]
            g_join_rows += len(dj)
            g_join_ts.update(zip(dj["ticker"].astype(str), dj["side"].astype(str)))
            g_join_dates.update(dj["slate_date_et"].dropna().unique().tolist())
        # NHL series inventory
        nd = d[d["sport"].astype(str).str.upper() == "NHL"]
        if len(nd):
            for sname, cnt in nd["series"].astype(str).value_counts().items():
                series_nhl[sname] = series_nhl.get(sname, 0) + int(cnt)
            nd_prop = nd[nd["series"].astype(str) == "KXNHLPTS"]
            if len(nd_prop):
                nhl_parts.append(nd_prop)

    # results Dec rows (settled->ET)
    res_rows = 0
    res_tickers = set()
    res_dates = set()
    for line in open(RESULTS):
        try:
            d = json.loads(line)
        except Exception:
            continue
        st = d.get("settled")
        if not st:
            continue
        try:
            dt = pd.Timestamp(st).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        if dt.startswith("2026-12"):
            res_rows += 1
            res_tickers.add(d.get("ticker"))
            res_dates.add(dt)

    cov = {
        "quote_time_log_files": len(files),
        "files_with_missing_cols": int(file_missing),
        "global_dec": {
            "rows": int(g_rows),
            "ticker_sides": int(len(g_ts)),
            "et_dates": int(len(g_dates)),
            "et_min": min(g_dates) if g_dates else None,
            "et_max": max(g_dates) if g_dates else None,
            "joined_rows": int(g_join_rows),
            "joined_ticker_sides": int(len(g_join_ts)),
            "joined_et_dates": int(len(g_join_dates)),
            "joined_et_min": min(g_join_dates) if g_join_dates else None,
            "joined_et_max": max(g_join_dates) if g_join_dates else None,
        },
        "results_dec": {
            "rows": int(res_rows),
            "tickers": int(len(res_tickers)),
            "et_dates": int(len(res_dates)),
            "et_min": min(res_dates) if res_dates else None,
            "et_max": max(res_dates) if res_dates else None,
        },
        "nhl_series_rows": series_nhl,
    }
    cov["global_f3_gate"] = bool(
        cov["global_dec"]["joined_et_dates"] >= 15 and cov["global_dec"]["joined_ticker_sides"] >= 23000
    )

    # Build KXNHLPTS node table: last pregame snapshot per ticker-side with valid ask and spreads <=0.05
    if nhl_parts:
        q = pd.concat(nhl_parts, ignore_index=True)
        for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "line", "minutes_to_tip", "mid", "model_p", "ask", "bid"]:
            if c in q.columns:
                q[c] = pd.to_numeric(q[c], errors="coerce")
        q["pregame"] = q["pregame"].astype(str).str.lower().isin(["true", "1"])
        q["ask_valid"] = q["ask_valid"].astype(str).str.lower().isin(["true", "1"])
        q["spread_yes"] = q["yes_ask"] - q["yes_bid"]
        q["spread_no"] = q["no_ask"] - q["no_bid"]
        q = q[q["pregame"] & q["ask_valid"] & (q["minutes_to_tip"] > 0)]
        q = q[(q["spread_yes"] <= 0.0501) & (q["spread_no"] <= 0.0501)]
        q["ask_side"] = np.where(q["side"].astype(str).str.lower() == "yes", q["yes_ask"], q["no_ask"])
        q["bid_side"] = np.where(q["side"].astype(str).str.lower() == "yes", q["yes_bid"], q["no_bid"])
        q["mid_side"] = np.where(q["side"].astype(str).str.lower() == "yes", q["mid"], 1.0 - q["mid"])
        q["snapshot_ts_utc"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, errors="coerce")
        q = q.sort_values(["ticker", "side", "minutes_to_tip"])
        nodes = q.groupby(["ticker", "side"], as_index=False).first()
        nodes["result"] = nodes["ticker"].map({k: v.get("result") for k, v in results.items()})
        nodes["settled"] = nodes["ticker"].map({k: v.get("settled") for k, v in results.items()})
        nodes["hit"] = np.where(
            nodes["side"].astype(str).str.lower() == "yes",
            nodes["result"].astype(str).str.lower() == "yes",
            nodes["result"].astype(str).str.lower() == "no",
        ).astype(float)
        nodes["ask"] = nodes["ask_side"]
        nodes["bid"] = nodes["bid_side"]
        nodes["mid_p"] = nodes["mid_side"]
        keep = [
            "ticker", "side", "player", "team", "line", "line" if False else "line",
            "ask", "bid", "mid_p", "yes_bid", "yes_ask", "no_bid", "no_ask",
            "snapshot_ts_utc", "game_start_utc", "slate_date_et", "minutes_to_tip",
            "game_id", "event_ticker", "kalshi_title", "yes_sub_title", "side",
            "result", "settled", "hit",
        ]
        keep = [c for c in dict.fromkeys(keep) if c in nodes.columns]
        nodes = nodes[keep]
        nodes.to_parquet(os.path.join(WORK, "f3_nhl.parquet"), index=False)
        cov["nhl_kxnhlpts"] = {
            "nodes": int(len(nodes)),
            "tickers": int(nodes["ticker"].nunique()),
            "et_dates": int(nodes["slate_date_et"].nunique()),
            "et_min": str(nodes["slate_date_et"].min()),
            "et_max": str(nodes["slate_date_et"].max()),
            "with_result": int(nodes["result"].notna().sum()),
            "settled_et_dates": int(nodes.loc[nodes["result"].notna(), "slate_date_et"].nunique()),
            "by_side": {str(k): int(v) for k, v in nodes["side"].value_counts().items()},
            "lines": {str(k): int(v) for k, v in nodes["line"].value_counts().sort_index().items()},
        }
    else:
        cov["nhl_kxnhlpts"] = None

    # sidecar NHL extract (secondary forward model snapshot)
    side_rows = {}
    for line in open(SIDECAR):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("sport") != "nhl":
            continue
        key = str(d.get("key", ""))
        base = key.split("@")[0]
        if ":" in base:
            tick, side = base.rsplit(":", 1)
        else:
            tick, side = base, d.get("side")
        d["ticker"] = tick
        d["side"] = side
        d["snapshot_id"] = key.split("@")[-1] if "@" in key else d.get("snapshot_id")
        ts = pd.to_datetime(d.get("computed_at"), utc=True, errors="coerce")
        prev = side_rows.get((tick, side))
        if prev is None or (pd.notna(ts) and ts > prev[0]):
            side_rows[(tick, side)] = (ts if pd.notna(ts) else pd.Timestamp(0, tz="UTC"), d)
    if side_rows:
        sl = []
        for (tick, side), (_, d) in side_rows.items():
            d = dict(d)
            d["result"] = results.get(tick, {}).get("result")
            d["settled"] = results.get(tick, {}).get("settled")
            sl.append(d)
        sd = pd.DataFrame(sl)
        for c in ["ask", "bid", "model_p", "cal_p"]:
            if c in sd.columns:
                sd[c] = pd.to_numeric(sd[c], errors="coerce")
        sd["hit"] = np.where(
            sd["side"].astype(str).str.lower() == "yes",
            sd["result"].astype(str).str.lower() == "yes",
            sd["result"].astype(str).str.lower() == "no",
        ).astype(float)
        sd["tip_et"] = to_et_date(sd["tip"])
        sd.to_parquet(os.path.join(WORK, "sidecar_nhl.parquet"), index=False)
        cov["sidecar_nhl"] = {
            "nodes": int(len(sd)),
            "tickers": int(sd["ticker"].nunique()),
            "et_dates": int(sd["tip_et"].nunique()),
            "et_min": str(sd["tip_et"].min()),
            "et_max": str(sd["tip_et"].max()),
            "with_result": int(sd["result"].notna().sum()),
        }

    with open(os.path.join(WORK, "f3_coverage.json"), "w") as fh:
        json.dump(cov, fh, indent=2)
    print(json.dumps(cov, indent=2))


if __name__ == "__main__":
    main()
