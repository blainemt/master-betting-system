#!/usr/bin/env python3
"""Round 603 outcome-free preflight for the fresh never-scored settled
2026-12-29 PT NCAAB quote-time-log slice.

Reads only quote_time_log snapshots, forward_tracker/log.jsonl ticker list,
prior scored ticker sets, and outcome-FREE completion/team metadata from
data/cbb/scoreboard_20261229.json (status.completed + team abbreviations only,
NO scores). Does NOT compute y, hit, Brier, log loss or ROI.

Writes preflight_603.json. Light local read (one parquet file at a time).
"""
from __future__ import annotations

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
SCOREBOARD = ROOT / "data/cbb/scoreboard_20261229.json"
DATE = "2026-12-29"
TAG = "-26DEC29"


def load_scoreboard_meta():
    """Outcome-free: completed flag + team abbreviations per event (no scores)."""
    d = json.load(open(SCOREBOARD))
    comp_events = {}
    n_events = 0
    n_completed = 0
    for e in d.get("events", []):
        n_events += 1
        comp = e["competitions"][0]
        st = comp.get("status", {}).get("type", {})
        done = bool(st.get("completed"))
        abbrs = []
        for c in comp.get("competitors", []):
            ab = (c.get("team") or {}).get("abbreviation")
            if ab is not None:
                abbrs.append(str(ab))
        if done:
            n_completed += 1
            comp_events[str(e["id"])] = {"abbrs": sorted(abbrs)}
    return comp_events, n_events, n_completed


def load_jsonl_tickers(path, tag_only=None):
    s = set()
    n_rows = 0
    try:
        with open(path) as fh:
            for line in fh:
                if '"ticker"' not in line:
                    continue
                if tag_only is not None and tag_only not in line:
                    continue
                try:
                    t = json.loads(line).get("ticker")
                except Exception:
                    continue
                if t:
                    s.add(str(t))
                    n_rows += 1
    except Exception:
        pass
    return s, n_rows


def build_exclusion_union():
    """Prior scored/settled ticker sets (round 589/591 union rule)."""
    excl = {}
    ft_res, _ = load_jsonl_tickers(FT_RESULTS)
    excl["ft_results"] = ft_res
    chalk, _ = load_jsonl_tickers(CHALK_SETTLED)
    excl["chalk"] = chalk
    leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    n_files = 0
    for p in leg_files:
        if "/round_603/" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        n_files += 1
        s = set()
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in d.columns:
                s |= set(d[c].dropna().astype(str))
        if s:
            excl[p.split("/round_")[-1]] = s
    union = set().union(*excl.values())
    return union, {k: len(v) for k, v in excl.items()}, n_files


def main():
    cols = ["snapshot_ts_utc", "snapshot_ts_pt", "game_date_pt", "ticker", "sport",
            "market_type", "game_id", "game_key", "game_start_utc", "side", "ask", "bid",
            "ask_valid", "pregame", "minutes_to_tip", "model_p", "model_p_raw",
            "model_source", "model_version", "line", "player", "kalshi_title"]
    files = sorted(glob.glob(QUOTE_GLOB))
    parts = []
    n_files = 0
    n_dec29_ncaab_rows = 0
    n_eligible_rows = 0
    for f in files:
        n_files += 1
        d = pd.read_parquet(f, columns=cols)
        d = d[(d["game_date_pt"].astype(str) == DATE) & (d["sport"].astype(str).str.upper() == "NCAAB")]
        if not len(d):
            continue
        n_dec29_ncaab_rows += len(d)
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
    tracker_tickers, tracker_rows = load_jsonl_tickers(FT_LOG, tag_only=TAG)
    ft_res_dec29, ft_res_rows = load_jsonl_tickers(FT_RESULTS, tag_only=TAG)
    chalk_dec29, _ = load_jsonl_tickers(CHALK_SETTLED, tag_only=TAG)
    comp_events, n_sb_events, n_sb_completed = load_scoreboard_meta()

    q_yes["in_tracker"] = q_yes["ticker"].isin(tracker_tickers)
    q_yes["in_union"] = q_yes["ticker"].isin(union)
    q_yes["game_id_s"] = q_yes["game_id"].astype(str)
    q_yes["in_completed_scoreboard"] = q_yes["game_id_s"].isin(comp_events)

    # Tracker slice: tickers in forward_tracker/log.jsonl (26DEC29) not in scored union.
    cand_tracker = q_yes[q_yes["in_tracker"] & ~q_yes["in_union"]].copy()
    # Residual slice: QTL tickers NOT in tracker and not in scored union (round 589 style).
    cand_resid = q_yes[~q_yes["in_tracker"] & ~q_yes["in_union"]].copy()

    def describe(cand):
        if not len(cand):
            return {"n": 0}
        cand = cand.copy()
        cand["market_type"] = cand["market_type"].astype(str).str.lower()
        cand["model_p"] = cand["model_p"].astype(float)
        cand["ask"] = cand["ask"].astype(float)
        return {
            "n": int(len(cand)),
            "games": int(cand["game_id"].nunique()),
            "game_keys": int(cand["game_key"].nunique()),
            "in_completed_scoreboard_events": int(cand["game_id_s"].isin(comp_events).sum()),
            "games_in_completed_scoreboard": int(cand.loc[cand["game_id_s"].isin(comp_events), "game_id"].nunique()),
            "by_market": {k: int(v) for k, v in cand["market_type"].value_counts().items()},
            "by_game": {str(k): int(v) for k, v in cand.groupby("game_key").size().items()},
            "by_model_source": {str(k): int(v) for k, v in cand["model_source"].value_counts().items()},
            "ask_min": float(cand["ask"].min()),
            "ask_max": float(cand["ask"].max()),
            "model_p_min": float(cand["model_p"].min()),
            "model_p_max": float(cand["model_p"].max()),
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
            "min_minutes_to_tip": float(cand["minutes_to_tip"].min()),
            "max_minutes_to_tip": float(cand["minutes_to_tip"].max()),
        }

    meta = {
        "date_pt": DATE,
        "sport": "NCAAB",
        "snapshot_files_scanned": n_files,
        "dec29_ncaab_rows_all": int(n_dec29_ncaab_rows),
        "eligible_pregame_pretip_rows_both_sides": int(n_eligible_rows),
        "eligible_tickers_both_sides": int(q["ticker"].nunique()),
        "eligible_yes_side_tickers": int(len(q_yes)),
        "exclusion_union_size": int(len(union)),
        "leg_files_examined": int(n_leg_files),
        "ft_log_26dec29_rows": int(tracker_rows),
        "ft_log_26dec29_distinct_tickers": int(len(tracker_tickers)),
        "ft_results_26dec29_tickers": int(len(ft_res_dec29)),
        "chalk_settled_26dec29_tickers": int(len(chalk_dec29)),
        "qtl_yes_in_tracker": int(q_yes["in_tracker"].sum()),
        "qtl_yes_in_scored_union": int(q_yes["in_union"].sum()),
        "qtl_yes_in_tracker_and_union": int((q_yes["in_tracker"] & q_yes["in_union"]).sum()),
        "scoreboard_events": int(n_sb_events),
        "scoreboard_completed_events": int(n_sb_completed),
        "tracker_slice": describe(cand_tracker),
        "residual_slice": describe(cand_resid),
        "note": "outcome-free preflight; completion flags and team abbreviations only; no scores, no y, no fit",
    }
    with open(ROUND / "preflight_603.json", "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True, default=str)
    print(json.dumps(meta, indent=2, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
