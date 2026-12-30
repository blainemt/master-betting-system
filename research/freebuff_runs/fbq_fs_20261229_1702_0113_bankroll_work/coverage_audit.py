#!/usr/bin/env python3
"""Lightweight local F3 coverage audit for FBQ-FS-20261228-1935-0037 (no databases opened).

Streams research/model_continuous/quote_time_log snapshots one file at a time (selected columns),
counts settled results and pregame legs under the standard F3 gate, and reports per-sport/series
coverage of the settled holdout (ET slate dates via America/New_York, dates <= 2026-12-26,
Nov 28-29 excluded). Reads only derived parquet/JSON; writes coverage_audit.json into this work dir.
"""
import glob
import json
import os
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "coverage_audit.json")
ET = ZoneInfo("America/New_York")
CUTOFF = "2026-12-26"


def main():
    res = {}
    with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
        for line in fh:
            try:
                d = json.loads(line)
                tk = str(d.get("ticker", ""))
                r = str(d.get("result", "")).lower()
                if d.get("status") == "finalized" and r in ("yes", "no"):
                    res[tk] = 1 if r == "yes" else 0
            except Exception:
                continue
    out = {"results_total_settled": len(res)}

    snaps = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = ["ticker", "series", "sport", "game_start_utc", "snapshot_ts_utc", "minutes_to_tip",
            "pregame", "ask_valid", "bid", "ask", "game_key"]
    total_legs = 0
    all_dates = set()
    n_snap = 0
    seen = set()
    by_series = {}
    by_sport = {}
    for pth in snaps:
        try:
            s = pd.read_parquet(pth, columns=cols)
        except Exception:
            continue
        n_snap += 1
        s = s[(s["pregame"] == True) & (s["ticker"].isin(res))].copy()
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
        s = s.assign(slate_date=sd)
        s = s[(s["slate_date"] <= CUTOFF) & (~s["slate_date"].str[5:].isin({"11-28", "11-29"}))]
        if len(s) == 0:
            continue
        total_legs += int(len(s))
        all_dates.update(s["slate_date"].unique().tolist())
        # count each ticker/slate_date once for unique coverage stats
        for sp, g in s.groupby("sport", observed=True):
            u = g["ticker"].astype(str) + "|" + g["slate_date"].astype(str)
            by_sport.setdefault(str(sp), set()).update(u.tolist())
        for se, g in s.groupby("series", observed=True):
            u = g["ticker"].astype(str) + "|" + g["slate_date"].astype(str)
            by_series.setdefault(str(se), set()).update(u.tolist())

    out["f3_global"] = {
        "n_snapshots": n_snap,
        "matched_pregame_leg_rows": int(total_legs),
        "n_et_dates": len(all_dates),
        "date_min": min(all_dates) if all_dates else None,
        "date_max": max(all_dates) if all_dates else None,
        "f3_global_gate_15dates_23klegs": bool(len(all_dates) >= 15 and total_legs >= 23000),
    }
    out["f3_unique_legs_by_sport"] = {k: len(v) for k, v in sorted(by_sport.items())}
    out["f3_unique_legs_by_series"] = {k: len(v) for k, v in sorted(by_series.items())}
    # Non-Kalshi synthetic check metadata: this audit only reads quote_time_log real quotes
    out["note"] = ("Counts are pregame ask_valid real Kalshi quote_time_log rows with spread<=0.0501 and "
                   "minutes_to_tip>=5 matched to finalized results.jsonl, ET slate_date<=2026-12-26, Nov 28-29 excluded.")
    with open(OUT, "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
