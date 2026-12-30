#!/usr/bin/env python3
"""Lightweight local F3 coverage audit for FBQ-FS-20261229-1749-0129 near_m (no databases opened).

Streams research/model_continuous/quote_time_log snapshots one file at a time (selected columns),
counts settled results and pregame legs under the standard F3 gate, and reports NBA prop series
coverage (ET slate dates via America/New_York, dates <= 2026-12-26, Nov 28-29 excluded).
Reads only derived parquet/JSON; writes coverage_audit.json into this work directory.
"""
import glob
import json
import os
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(
    ROOT,
    "research/freebuff_runs/fbq_fs_20261229_1749_0129_near_m_work/coverage_audit.json",
)
ET = ZoneInfo("America/New_York")
CUTOFF = "2026-12-26"

NBA_PROP_SERIES = {"KXNBAPTS", "KXNBAAPTSPROT", "KXNBAREB", "KXNBAREBPROT",
                   "KXNBAAST", "KXNBAASTPROT", "KXNBA3PT", "KXNBA3PTPROT"}
NBA_MAIN_SERIES = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"}


def main():
    out = {}
    res = {}
    res_nba = {}
    with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
        for line in fh:
            try:
                d = json.loads(line)
                tk = str(d.get("ticker", ""))
                r = str(d.get("result", "")).lower()
                if d.get("status") == "finalized" and r in ("yes", "no"):
                    res[tk] = 1 if r == "yes" else 0
                    if any(tk.startswith(s) for s in NBA_PROP_SERIES):
                        res_nba[tk] = 1 if r == "yes" else 0
            except Exception:
                continue
    out["results_total_settled"] = len(res)
    out["results_nba_prop_settled"] = len(res_nba)

    snaps = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = ["ticker", "series", "sport", "game_start_utc", "snapshot_ts_utc", "minutes_to_tip",
            "pregame", "ask_valid", "line", "side", "bid", "ask", "game_key"]
    total_legs = 0
    nba_legs = 0
    nba_tickers = set()
    nba_dates = set()
    nba_games = set()
    all_dates = set()
    n_snap = 0
    nba_rows_seen = 0
    for pth in snaps:
        try:
            s = pd.read_parquet(pth, columns=cols)
        except Exception:
            continue
        n_snap += 1
        s = s[s["series"].isin(NBA_PROP_SERIES) & (s["pregame"] == True)].copy()
        if len(s) == 0:
            continue
        nba_rows_seen += int(len(s))
        s = s[s["ticker"].isin(res)].copy()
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
        s = s[(s["slate_date"] <= CUTOFF) & (~s["slate_date"].str[5:].isin({"11-28", "11-29"}))]
        if len(s):
            total_legs += int(len(s))
            all_dates.update(s["slate_date"].unique().tolist())
            is_main = s["series"].isin(NBA_MAIN_SERIES)
            sm = s[is_main]
            if len(sm):
                nba_legs += int(len(sm))
                nba_tickers.update(sm["ticker"].astype(str).unique().tolist())
                nba_dates.update(sm["slate_date"].unique().tolist())
                if "game_key" in sm.columns:
                    nba_games.update(sm["game_key"].astype(str).dropna().unique().tolist())
    out["f3_global"] = {
        "n_snapshots": n_snap,
        "matched_pregame_legs_rows": int(total_legs),
        "n_et_dates": len(all_dates),
        "date_min": min(all_dates) if all_dates else None,
        "date_max": max(all_dates) if all_dates else None,
        "f3_global_gate_15dates_23klegs": bool(len(all_dates) >= 15 and total_legs >= 23000),
    }
    out["f3_nba_main_props"] = {
        "nba_prop_rows_pregame_seen": int(nba_rows_seen),
        "matched_pregame_leg_rows": int(nba_legs),
        "unique_tickers": int(len(nba_tickers)),
        "n_et_dates": int(len(nba_dates)),
        "date_min": min(nba_dates) if nba_dates else None,
        "date_max": max(nba_dates) if nba_dates else None,
        "n_games": int(len(nba_games)),
        "note": "NBA main prop series KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT only; ET slate_date",
    }
    with open(OUT, "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
