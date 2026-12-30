#!/usr/bin/env python3
"""Round 605 metadata-only scan: all dates in quote_time_log snapshots with
eligible pregame pre-tip canonical-YES tickers NOT in the prior scored union."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"


def build_union():
    s = set()
    with open(FT_RESULTS) as fh:
        for line in fh:
            if '"ticker"' in line:
                try:
                    s.add(str(json.loads(line)["ticker"]))
                except Exception:
                    pass
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            try:
                s.add(str(json.loads(line)["ticker"]))
            except Exception:
                pass
    leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    for p in leg_files:
        if "/round_605/" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in d.columns:
                s |= set(d[c].dropna().astype(str))
    return s


def main():
    cols = ["snapshot_ts_utc", "game_date_pt", "ticker", "sport", "market_type",
            "game_id", "side", "ask", "ask_valid", "pregame", "minutes_to_tip", "model_p"]
    files = sorted(glob.glob(QUOTE_GLOB))
    parts = []
    for f in files:
        try:
            d = pd.read_parquet(f, columns=cols)
        except Exception:
            continue
        if len(d):
            parts.append(d)
    q = pd.concat(parts, ignore_index=True)
    for c in ("ask", "model_p", "minutes_to_tip"):
        q[c] = pd.to_numeric(q[c], errors="coerce")
    q["side"] = q["side"].astype(str).str.lower()
    q["sport"] = q["sport"].astype(str).str.upper()
    q["game_date_pt"] = q["game_date_pt"].astype(str)
    e = q[(q["pregame"] == True) & (q["ask_valid"] == True) & (q["minutes_to_tip"] > 0)
          & (q["ask"] > 0) & (q["ask"] < 1) & (q["model_p"] > 0) & (q["model_p"] < 1)
          & (q["side"].isin(["yes", "no"]))]
    e = e.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    qy = e[e["side"] == "yes"].copy()
    union = build_union()
    qy["in_union"] = qy["ticker"].astype(str).isin(union)
    cand = qy[~qy["in_union"]].copy()
    out = {
        "all_snapshot_rows": int(len(q)),
        "all_eligible_yes": int(len(qy)),
        "union_size": int(len(union)),
        "unscored_yes_total": int(len(cand)),
        "unscored_by_date_sport": {
            f"{d}|{sp}": {"tickers": int(len(sub)), "games": int(sub["game_id"].nunique())}
            for (d, sp), sub in cand.groupby(["game_date_pt", "sport"])
        },
        "unscored_date_range": [str(cand["game_date_pt"].min()), str(cand["game_date_pt"].max())] if len(cand) else None,
    }
    with open(ROUND / "scan_all_dates_605.json", "w") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
