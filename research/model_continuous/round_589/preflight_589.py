#!/usr/bin/env python3
"""Round 589 outcome-free preflight for the fresh never-scored settled
2026-12-28 PT NCAAB quote-time-log slice.

Reads only quote_time_log snapshots and prior scored ticker sets.
Does NOT read scores/outcomes/scoreboards or join settlement.
Writes preflight_589.json.
"""
from __future__ import annotations

import collections
import glob
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
DATE = "2026-12-28"


def build_exclusion_union():
    excl = {}
    for name, path in [("ft_log", FT_LOG), ("ft_results", FT_RESULTS)]:
        s = set()
        with open(path) as fh:
            for line in fh:
                if '"ticker"' in line:
                    try:
                        s.add(str(json.loads(line)["ticker"]))
                    except Exception:
                        pass
        excl[name] = s
    chalk = set()
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            try:
                chalk.add(str(json.loads(line)["ticker"]))
            except Exception:
                pass
    excl["chalk"] = chalk
    leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    for p in leg_files:
        if "/round_589/" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        s = set()
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in d.columns:
                s |= set(d[c].dropna().astype(str))
        if s:
            excl[p.split("/round_")[-1]] = s
    union = set().union(*excl.values())
    return union, {k: len(v) for k, v in excl.items()}, len(leg_files)


def main():
    cols = ["snapshot_ts_utc", "snapshot_ts_pt", "game_date_pt", "ticker", "sport",
            "market_type", "game_id", "game_key", "game_start_utc", "side", "ask", "bid",
            "ask_valid", "pregame", "minutes_to_tip", "model_p", "model_p_raw",
            "model_source", "model_version", "line", "player"]
    files = sorted(glob.glob(QUOTE_GLOB))
    parts = []
    n_files = 0
    n_dec28_ncaab_rows = 0
    n_eligible_rows = 0
    for f in files:
        n_files += 1
        d = pd.read_parquet(f, columns=cols)
        d = d[(d["game_date_pt"].astype(str) == DATE) & (d["sport"].astype(str).str.upper() == "NCAAB")]
        if not len(d):
            continue
        n_dec28_ncaab_rows += len(d)
        for c in ("ask", "bid", "model_p", "model_p_raw", "minutes_to_tip", "line"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
        d["side"] = d["side"].astype(str).str.lower()
        d = d[(d["pregame"] == True) & (d["ask_valid"] == True) & (d["minutes_to_tip"] > 0)
              & (d["ask"] > 0) & (d["ask"] < 1) & (d["model_p"] > 0) & (d["model_p"] < 1)
              & (d["side"].isin(["yes", "no"]))]
        n_eligible_rows += len(d)
        if len(d):
            parts.append(d)
    q = pd.concat(parts, ignore_index=True)
    q = q.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    q["ticker"] = q["ticker"].astype(str)
    q_yes = q[q["side"] == "yes"].copy()
    union, excl_sizes, n_leg_files = build_exclusion_union()
    overlap_yes = q_yes[q_yes["ticker"].isin(union)]
    cand = q_yes[~q_yes["ticker"].isin(union)].copy()
    cand["market_type"] = cand["market_type"].astype(str).str.lower()
    cand["model_p"] = cand["model_p"].astype(float)
    cand["ask"] = cand["ask"].astype(float)

    meta = {
        "date_pt": DATE,
        "sport": "NCAAB",
        "snapshot_files_scanned": n_files,
        "dec28_ncaab_rows_all": int(n_dec28_ncaab_rows),
        "eligible_pregame_pretip_rows_both_sides": int(n_eligible_rows),
        "eligible_tickers_both_sides": int(q["ticker"].nunique()),
        "eligible_yes_side_tickers": int(len(q_yes)),
        "exclusion_union_size": int(len(union)),
        "leg_files_examined": int(n_leg_files),
        "overlap_yes_side_with_scored_union": int(len(overlap_yes)),
        "candidates_unscored_yes": int(len(cand)),
        "candidates_by_market": {k: int(v) for k, v in cand["market_type"].value_counts().items()},
        "candidates_by_game": {k: int(v) for k, v in cand.groupby("game_key").size().items()},
        "candidates_games": int(cand["game_key"].nunique()),
        "candidates_game_ids": int(cand["game_id"].nunique()),
        "candidates_by_model_source": {str(k): int(v) for k, v in cand["model_source"].value_counts().items()},
        "candidates_by_model_version": {str(k): int(v) for k, v in cand["model_version"].value_counts().items()},
        "candidates_start_times_pt_utc": {k: str(v) for k, v in cand.groupby("game_key")["game_start_utc"].first().items()},
        "ask_min": float(cand["ask"].min()), "ask_max": float(cand["ask"].max()),
        "model_p_min": float(cand["model_p"].min()), "model_p_max": float(cand["model_p"].max()),
        "model_p_bands": {
            "p<=0.50": int((cand["model_p"] <= 0.50).sum()),
            "0.50<p<=0.80": int(((cand["model_p"] > 0.50) & (cand["model_p"] <= 0.80)).sum()),
            "0.80<p<=0.90": int(((cand["model_p"] > 0.80) & (cand["model_p"] <= 0.90)).sum()),
            "p>0.90": int((cand["model_p"] > 0.90).sum()),
            "0.80<=p<=0.99": int(((cand["model_p"] >= 0.80) & (cand["model_p"] <= 0.99)).sum()),
        },
        "lines_by_market": {
            mk: {"n_line_nonnull": int(sub["line"].notna().sum()),
                 "min": float(sub["line"].min()) if sub["line"].notna().any() else None,
                 "max": float(sub["line"].max()) if sub["line"].notna().any() else None}
            for mk, sub in cand.groupby("market_type")
        },
        "snapshot_ts_range_utc": [str(cand["snapshot_ts_utc"].min()), str(cand["snapshot_ts_utc"].max())],
        "max_minutes_to_tip": float(cand["minutes_to_tip"].max()),
        "min_minutes_to_tip": float(cand["minutes_to_tip"].min()),
    }
    with open(ROUND / "preflight_589.json", "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
