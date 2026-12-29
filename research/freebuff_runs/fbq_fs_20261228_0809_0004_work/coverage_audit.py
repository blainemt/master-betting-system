#!/usr/bin/env python3
"""Lightweight local F3 coverage audit for FBQ-FS-20261228-0809-0004 (no databases opened).

Streams research/model_continuous/quote_time_log snapshots one file at a time (selected columns),
counts settled results and pregame legs under the standard F3 gate, and reports NFL series coverage.
Reads only derived parquet/JSON; writes coverage_audit.json into this work directory.
"""
import glob
import json
import os
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261228_0809_0004_work/coverage_audit.json")
ET = ZoneInfo("America/New_York")

SER = {"KXNBAPTS", "KXNBAAPTSPROT", "KXNBAREB", "KXNBAREBPROT", "KXNBAAST", "KXNBAASTPROT",
       "KXNBA3PT", "KXNBA3PTPROT"}
NFL_PROP_SERIES = {"KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLPASSYDS", "KXNFLANYTD",
                   "KXNFLTD", "KXNFLPASSTD", "KXNFLPASSTDS", "KXNFLRUSHATT", "KXNFLPASSCOMP",
                   "KXNFLPASSINT", "KXNFLRECPROT", "KXNFLRECYDSPROT", "KXNFLRSHYDSPROT",
                   "KXNFLPASSYDSPROT", "KXNFLTDSPROT", "KXNFLPASSTDPROT"}


def main():
    out = {}
    res = {}
    n_kxnfl_res = 0
    with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
        for line in fh:
            try:
                d = json.loads(line)
                tk = str(d.get("ticker", ""))
                r = str(d.get("result", "")).lower()
                if r in ("yes", "no"):
                    res[tk] = 1 if r == "yes" else 0
                if tk.startswith("KXNFL"):
                    n_kxnfl_res += 1
            except Exception:
                continue
    out["results_total_settled"] = len(res)
    out["results_kxnfl_settled"] = n_kxnfl_res

    snaps = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = ["ticker", "series", "sport", "game_start_utc", "snapshot_ts_utc", "minutes_to_tip",
            "pregame", "ask_valid", "player", "line", "side", "bid", "ask", "game_key"]
    nfl_series_seen = {}
    nfl_prop_rows = 0
    total_legs = 0
    dates = set()
    n_snap = 0
    nfl_prices = 0
    nfl_price_tickers = set()
    for pth in snaps:
        try:
            s = pd.read_parquet(pth, columns=cols)
        except Exception:
            continue
        n_snap += 1
        nfl = s[s["sport"] == "NFL"]
        if len(nfl):
            for ser, cnt in nfl["series"].value_counts().items():
                nfl_series_seen[ser] = nfl_series_seen.get(ser, 0) + int(cnt)
            if nfl["series"].isin(NFL_PROP_SERIES).any():
                nfl_prop_rows += int(nfl["series"].isin(NFL_PROP_SERIES).sum())
            nfl_prices += int(len(nfl))
            nfl_price_tickers.update(nfl["ticker"].head(0).tolist())
        s = s[(s["series"].isin(SER)) & (s["pregame"] == True) & (s["ticker"].isin(res))].copy()
        if len(s) == 0:
            continue
        s = s[(s["ask_valid"] == True) & (pd.to_numeric(s["minutes_to_tip"], errors="coerce") >= 5.0)]
        if len(s) == 0:
            continue
        bid = pd.to_numeric(s["bid"], errors="coerce")
        ask = pd.to_numeric(s["ask"], errors="coerce")
        ok = (bid >= 0.01) & (bid <= 0.99) & (ask >= 0.01) & (ask <= 0.99) & ((ask - bid) <= 0.0501)
        s = s[ok]
        if len(s) == 0:
            continue
        gs = pd.to_datetime(s["game_start_utc"], utc=True)
        sd = gs.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        s["slate_date"] = sd
        s = s[(s["slate_date"] <= "2026-12-26") & (~s["slate_date"].str[5:].isin({"11-28", "11-29"}))]
        if len(s):
            total_legs += int(len(s))
            dates.update(s["slate_date"].unique().tolist())
    out["f3_global"] = {
        "n_snapshots": n_snap,
        "matched_pregame_legs_rows": int(total_legs),
        "n_et_dates": len(dates),
        "date_min": min(dates) if dates else None,
        "date_max": max(dates) if dates else None,
        "nfl_series_seen": nfl_series_seen,
        "nfl_rows_total": int(nfl_prices),
        "nfl_prop_rows_in_quote_time_log": int(nfl_prop_rows),
        "f3_global_gate_15dates_23klegs": bool(len(dates) >= 15 and total_legs >= 23000),
        "note": "F3 gate is for the global favored-series panel; NFL prop series rows are counted separately",
    }
    out["kalshi_nfl_props"] = {
        "note": "snapshots.db was NOT opened by this study (task rule). Prior derived audit "
                "research/freebuff_runs/fbq_ac1228_5_work/inputs/coverage_audit.json reports "
                "Kalshi NFL prop ladder snapshot covering 2026 W16 only (slate Dec 24-28), 0 settled KXNFL outcomes.",
        "quote_time_log_nfl_prop_rows": int(nfl_prop_rows),
    }
    with open(OUT, "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
