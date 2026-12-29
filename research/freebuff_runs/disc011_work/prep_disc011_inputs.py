#!/usr/bin/env python3
"""DISC-011 input prep (lightweight, local control plane).

Builds two compact, read-only-derived panels under research/freebuff_runs/disc011_work/:
  1. f3_selected.parquet  - Dec-2026 real Kalshi asks from quote_time_log logs,
     ET slate_date (from game_start_utc via America/New_York), joined to
     research/forward_tracker/results.jsonl finalized yes/no results, with
     one selected pre-tip snapshot per (ticker, side, TTE bucket).
  2. multi_selected.parquet - multi-season real-vig consensus prop prices from
     fbq137_book_time_to_tip_calibration_consensus_export.csv, one selected
     snapshot per prop-line/bucket, season walk-forward ready.

No SQLite. No writes outside research/freebuff_runs/disc011_work/.
"""
from __future__ import annotations

import glob
import json
import os
import time
from collections import defaultdict
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
HERE = f"{ROOT}/research/freebuff_runs/disc011_work"
IN_DIR = f"{HERE}/agent37_in"
os.makedirs(IN_DIR, exist_ok=True)

RESULTS_JL = f"{ROOT}/research/forward_tracker/results.jsonl"
QUOTE_GLOB = f"{ROOT}/research/model_continuous/quote_time_log/log/snap_*.parquet"
COMBOS_JL = f"{ROOT}/data/real_kalshi_combos.jsonl"
MULTI_CSV = f"{ROOT}/research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05

# Primary buckets: (label, lo, hi, target)
BUCKETS = [
    ("early", 180.0, 1e9, 360.0),
    ("mid", 60.0, 180.0, 120.0),
    ("late", 0.0, 60.0, 30.0),
]
# Secondary split of late window
LATE15 = ("late15", 0.0, 15.0, 7.0)


def log(msg):
    print(f"[prep {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_results():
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
    log(f"finalized results: {len(res)} tickers")
    return res


def load_leg_counts():
    """ticker -> ticket leg count from real_kalshi_combos.jsonl legs lists."""
    counts = defaultdict(list)
    with open(COMBOS_JL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            legs = o.get("legs")
            if not isinstance(legs, list) or not legs:
                continue
            n = o.get("n_legs")
            try:
                n = int(n) if n is not None else len(legs)
            except Exception:
                n = len(legs)
            for lg in legs:
                if isinstance(lg, dict):
                    t = lg.get("ticker") or lg.get("kalshi_ticker")
                    if t:
                        counts[str(t)].append(n)
    out = {}
    for t, vals in counts.items():
        out[t] = {
            "legs_med": float(np.median(vals)),
            "legs_max": int(max(vals)),
            "legs_min": int(min(vals)),
            "n_tickets": int(len(vals)),
        }
    log(f"leg-count map: {len(out)} tickers")
    return out


def bucket_of(mtt):
    for lab, lo, hi, tgt in BUCKETS:
        if mtt >= lo and mtt < hi:
            return lab, tgt
    return None, None


def build_f3(res_map, legmap):
    files = sorted(glob.glob(QUOTE_GLOB))
    log(f"quote_time_log files: {len(files)}")
    cols_want = [
        "ticker", "side", "series", "sport", "market_type", "game_key",
        "game_start_utc", "snapshot_ts_utc", "minutes_to_tip",
        "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
        "ask_valid", "pregame",
    ]
    settled = set(res_map.keys())
    # key -> (dist, record tuple)
    best = {}
    n_scanned = 0
    t0 = time.time()
    for i, fp in enumerate(files):
        schema = pq.read_schema(fp)
        cols = [c for c in cols_want if c in schema.names]
        df = pd.read_parquet(fp, columns=cols)
        n_scanned += len(df)
        if "ticker" not in df.columns:
            continue
        m = (
            df["ticker"].astype(str).isin(settled)
            & df["side"].isin(["yes", "no"])
            & df["pregame"].astype(bool)
            & df["ask_valid"].astype(bool)
            & (df["minutes_to_tip"] > 0)
            & (df["bid"] > 0) & (df["ask"] > 0) & (df["ask"] < 1)
        )
        d = df.loc[m].copy()
        if len(d) == 0:
            continue
        for c in ["bid", "ask", "minutes_to_tip", "yes_bid", "yes_ask", "no_bid", "no_ask"]:
            if c in d.columns:
                d[c] = pd.to_numeric(d[c], errors="coerce")
        d["spread"] = d["ask"] - d["bid"]
        d = d[(d["spread"] >= 0) & (d["spread"] <= SPREAD_MAX)]
        if len(d) == 0:
            continue
        d = d[d["minutes_to_tip"].notna()]
        if len(d) == 0:
            continue
        # ET slate date from UTC game_start_utc (not raw UTC slicing)
        gt = pd.to_datetime(d["game_start_utc"], utc=True)
        d["slate_date"] = gt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        d = d[~d["slate_date"].isin(NOV_EXCL)]
        if len(d) == 0:
            continue
        st = pd.to_datetime(d["snapshot_ts_utc"], utc=True)
        # primary bucket + late<15 bucket
        mtt = d["minutes_to_tip"].to_numpy(float)
        b = np.full(len(d), "", dtype=object)
        tgt = np.full(len(d), np.nan)
        for lab, lo, hi, tg in BUCKETS:
            mm = (mtt >= lo) & (mtt < hi)
            b[mm] = lab
            tgt[mm] = tg
        d["bucket"] = b
        d["target_min"] = tgt
        d = d[d["bucket"] != ""].copy()
        # late15 marker
        d["is_late15"] = d["bucket"].eq("late") & (d["minutes_to_tip"] < 15.0)
        for row in d.itertuples(index=False):
            rec = (
                row.ticker, row.side, row.series, row.sport, row.market_type,
                row.game_key, str(row.game_start_utc), str(row.snapshot_ts_utc),
                float(row.minutes_to_tip), float(row.bid), float(row.ask),
                float(row.spread), row.slate_date,
                float(row.yes_bid) if pd.notna(row.yes_bid) else np.nan,
                float(row.yes_ask) if pd.notna(row.yes_ask) else np.nan,
                float(row.no_bid) if pd.notna(row.no_bid) else np.nan,
                float(row.no_ask) if pd.notna(row.no_ask) else np.nan,
            )
            lab = row.bucket
            key = (row.ticker, row.side, lab)
            dist = abs(float(row.minutes_to_tip) - float(row.target_min))
            old = best.get(key)
            if old is None or dist < old[0]:
                best[key] = (dist, rec, lab)
            if row.is_late15:
                rec2 = rec
                key2 = (row.ticker, row.side, "late15")
                dist2 = abs(float(row.minutes_to_tip) - 7.0)
                old2 = best.get(key2)
                if old2 is None or dist2 < old2[0]:
                    best[key2] = (dist2, rec2, "late15")
        if (i + 1) % 100 == 0:
            log(f"scanned {i+1}/{len(files)} files, raw_rows={n_scanned}, kept_sel={len(best)}, {time.time()-t0:.0f}s")
    rows = [v[1] for v in best.values()]
    labs = [v[2] for v in best.values()]
    out = pd.DataFrame(rows, columns=[
        "ticker", "side", "series", "sport", "market_type", "game_key",
        "game_start_utc", "snapshot_ts_utc", "minutes_to_tip", "bid", "ask",
        "spread", "slate_date", "yes_bid", "yes_ask", "no_bid", "no_ask",
    ])
    out["bucket"] = labs
    out["y"] = out["ticker"].map(res_map).astype(float)
    out["hit"] = np.where(out["side"].eq("yes"), out["y"], 1.0 - out["y"])
    out["mid"] = (out["bid"] + out["ask"]) / 2.0
    # leg count join
    out["legs_med"] = out["ticker"].map(lambda t: legmap.get(t, {}).get("legs_med", np.nan))
    out["legs_max"] = out["ticker"].map(lambda t: legmap.get(t, {}).get("legs_max", np.nan))
    out["n_tickets"] = out["ticker"].map(lambda t: legmap.get(t, {}).get("n_tickets", np.nan))
    log(f"F3 selected rows={len(out)}, tickers={out['ticker'].nunique()}, dates={out['slate_date'].nunique()}")
    out.to_parquet(f"{IN_DIR}/f3_selected.parquet", index=False)
    cov = {
        "n_files": len(files),
        "raw_rows_scanned": int(n_scanned),
        "selected_rows": int(len(out)),
        "unique_tickers": int(out["ticker"].nunique()),
        "n_dates": int(out["slate_date"].nunique()),
        "date_min": str(out["slate_date"].min()),
        "date_max": str(out["slate_date"].max()),
        "rows_by_bucket": {k: int(v) for k, v in out["bucket"].value_counts().items()},
        "tickers_by_bucket": {k: int(v) for k, v in out.groupby("bucket")["ticker"].nunique().items()},
        "dates_by_bucket": {k: int(v) for k, v in out.groupby("bucket")["slate_date"].nunique().items()},
        "rows_by_sport": {k: int(v) for k, v in out["sport"].value_counts().items()},
        "rows_by_series": {k: int(v) for k, v in out["series"].value_counts().items()},
        "leg_count_covered_tickers": int(out.loc[out["legs_med"].notna(), "ticker"].nunique()),
        "leg_count_covered_rows": int(out["legs_med"].notna().sum()),
        "date_counts": {k: int(v) for k, v in out["slate_date"].value_counts().sort_index().items()},
        "mtt_by_bucket": {
            k: {q: float(v) for q, v in g["minutes_to_tip"].quantile([0, .25, .5, .75, 1]).items()}
            for k, g in out.groupby("bucket")
        },
    }
    return out, cov


def build_multi():
    log("loading multi-season consensus export ...")
    cols = ["sport", "season", "event_id", "gid", "date", "market", "player",
            "pkey", "line_r", "bucket", "snapshot_ts", "mtt", "n_books",
            "p", "p_impl", "p_under", "outcome", "actual", "eligible_min_books_2"]
    df = pd.read_csv(MULTI_CSV, usecols=cols)
    log(f"multi raw rows={len(df)}")
    df = df[df["eligible_min_books_2"].astype(bool)].copy()
    df = df[~df["date"].astype(str).isin(NOV_EXCL)].copy()
    df["mtt"] = pd.to_numeric(df["mtt"], errors="coerce")
    df = df[df["mtt"].notna() & (df["mtt"] > 0)].copy()
    mtt = df["mtt"].to_numpy(float)
    b = np.full(len(df), "", dtype=object)
    tgt = np.full(len(df), np.nan)
    for lab, lo, hi, tg in BUCKETS:
        mm = (mtt >= lo) & (mtt < hi)
        b[mm] = lab
        tgt[mm] = tg
    df["bucket"] = b
    df["target_min"] = tgt
    df = df[df["bucket"] != ""].copy()
    df["dist"] = (df["mtt"] - df["target_min"]).abs()
    # one selected snapshot per prop-line x bucket (nearest target)
    key = ["sport", "season", "event_id", "pkey", "market", "line_r", "bucket"]
    df = df.sort_values(key + ["dist", "snapshot_ts"]).drop_duplicates(key, keep="first")
    out = df[[
        "sport", "season", "event_id", "date", "market", "pkey", "line_r",
        "bucket", "snapshot_ts", "mtt", "n_books", "p", "outcome",
    ]].copy()
    out["y"] = pd.to_numeric(out["outcome"], errors="coerce")
    out = out[out["y"].notna()].copy()
    # fixed seeds/reproducibility: keep price p clipped away from 0/1 handled in analysis
    log(f"multi selected rows={len(out)}, dates={out['date'].nunique()}, seasons={out['season'].value_counts().to_dict()}")
    out.to_parquet(f"{IN_DIR}/multi_selected.parquet", index=False)
    cov = {
        "selected_rows": int(len(out)),
        "n_dates": int(out["date"].nunique()),
        "date_min": str(out["date"].min()),
        "date_max": str(out["date"].max()),
        "rows_by_season_bucket": {
            f"{s}|{b}": int(n)
            for (s, b), n in out.groupby(["season", "bucket"]).size().items()
        },
        "dates_by_season_bucket": {
            f"{s}|{b}": int(n)
            for (s, b), n in out.groupby(["season", "bucket"])["date"].nunique().items()
        },
        "rows_by_sport_season": {
            f"{s}|{sn}": int(n)
            for (s, sn), n in out.groupby(["sport", "season"]).size().items()
        },
    }
    return out, cov


def main():
    res = load_results()
    legmap = load_leg_counts()
    f3, f3cov = build_f3(res, legmap)
    multi, mcov = build_multi()
    # copy production calibration map into agent37 input (no secrets)
    calib = json.load(open(f"{ROOT}/data/parlay_calib_v1.json"))
    with open(f"{IN_DIR}/parlay_calib_v1.json", "w") as fh:
        json.dump(calib, fh)
    cov = {"f3": f3cov, "multi": mcov}
    with open(f"{HERE}/coverage_disc011.json", "w") as fh:
        json.dump(cov, fh, indent=2)
    log("coverage saved; input files:")
    for fn in sorted(os.listdir(IN_DIR)):
        p = f"{IN_DIR}/{fn}"
        log(f"  {fn}: {os.path.getsize(p)/1e6:.2f} MB")


if __name__ == "__main__":
    main()
