#!/usr/bin/env python3
"""FBQ-FS-20261229-0729-0062 (other_research): coverage audit (lightweight).

Reads compact derived inputs, results.jsonl count, and the verified Dec-2026
global F3 gate audit from study 0033 (same data freeze, cutoff 2026-12-26).
No SQLite/DB access; prints summary only; writes coverage_audit.json.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
FR = ROOT + "/research/freebuff_runs"
WORK = FR + "/fbq_fs_20261229_0729_0062_work"
INP = WORK + "/inputs"

f3t = pd.read_parquet(INP + "/f3_tickers.parquet")
f3m = pd.read_parquet(INP + "/f3_main_games.parquet")

# settled outcomes (results.jsonl)
total_res = 0
with open(ROOT + "/research/forward_tracker/results.jsonl") as fh:
    for line in fh:
        try:
            d = json.loads(line)
            if d.get("status") == "finalized" and str(d.get("result", "")).lower() in ("yes", "no"):
                total_res += 1
        except Exception:
            continue

# reuse verified global gate from 0033 (Dec-2026 quote_time_log snapshot scan)
g0033 = json.load(open(FR + "/fbq_fs_20261228_1901_0033_work/coverage_audit.json"))
global_gate = {
    "source": "FBQ-FS-20261228-1901-0033 coverage_audit.json (Dec-2026 quote_time_log snapshot scan; same freeze <=2026-12-26)",
    **g0033.get("f3_global", {}),
}

et_recheck_mismatch = int((pd.to_datetime(f3t["game_start_utc"], utc=True)
                           .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d") != f3t["slate_date"]).sum())

cov = {
    "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "results_total_settled": int(total_res),
    "f3_global": global_gate,
    "f3_game_lines_panel": {
        "source": "research/model_continuous/quote_time_log/log/snap_*.parquet (pregame, side=yes, ask_valid, 5<=minutes_to_tip<=240, spread<=0.05, one snapshot/ticker closest to T-30); matched to results.jsonl outcomes",
        "tickers_total": int(len(f3t)),
        "tickers_settled_results": int(f3t["y_yes"].notna().sum()),
        "main_lines_total": int(f3t["is_main"].sum()),
        "main_lines_settled_results": int(f3t.loc[f3t["is_main"], "y_yes"].notna().sum()),
        "n_et_dates": int(f3t["slate_date"].nunique()),
        "date_min": str(f3t["slate_date"].min()),
        "date_max": str(f3t["slate_date"].max()),
        "n_games": int(f3t["game_key"].nunique()),
        "by_sport": f3t.groupby("sport").agg(
            tickers=("ticker", "size"),
            settled=("y_yes", lambda s: int(s.notna().sum())),
            dates=("slate_date", "nunique"),
            games=("game_key", "nunique"),
        ).to_dict("index"),
        "et_date_source": "game_start_utc converted to America/New_York",
        "et_recheck_mismatch": et_recheck_mismatch,
        "gate_15dates_23klegs": bool(f3t["slate_date"].nunique() >= 15 and len(f3t) >= 23000),
    },
    "f3_main_games": {
        "rows": int(len(f3m)),
        "by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in f3m.groupby(["sport", "market"]).size().items()},
        "n_games": int(f3m["game_key"].nunique()),
        "date_min": str(f3m["slate_date"].min()),
        "date_max": str(f3m["slate_date"].max()),
    },
}
with open(WORK + "/coverage_audit.json", "w") as fh:
    json.dump(cov, fh, indent=2)
print("coverage_audit written:",
      "results_settled=", total_res,
      "game_line_tickers=", len(f3t), "dates=", f3t["slate_date"].nunique(),
      "gate=", cov["f3_game_lines_panel"]["gate_15dates_23klegs"],
      "global_gate=", global_gate.get("f3_global_gate_15dates_23klegs"))
