#!/usr/bin/env python3
"""Round 604 outcome-free preflight for the fresh never-scored 2026-12-29 PT
NBA + NHL quote-time-log slice (served model_p, ask, eligible pregame pre-tip
rows; tickers not in the prior scored union).

Reads only quote_time_log snapshots, forward_tracker/log.jsonl ticker list,
prior scored ticker sets, and checks grading-file existence/status (no leg
outcomes are read or computed). Writes preflight_604.json.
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
DATE = "2026-12-29"
TAG = "26DEC29"


def build_exclusion_union():
    excl = {}
    for name, path in [("ft_results", FT_RESULTS)]:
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
    n_files = 0
    for p in leg_files:
        if "/round_604/" in p:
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


def load_tracker_tickers():
    s = set()
    n_rows = 0
    with open(FT_LOG) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            if t:
                s.add(str(t))
                n_rows += 1
    return s, n_rows


def load_results_count():
    c = 0
    try:
        with open(FT_RESULTS) as fh:
            for line in fh:
                if '"ticker"' in line and TAG in line:
                    c += 1
    except Exception:
        pass
    return c


def load_chalk_count():
    c = 0
    try:
        with open(CHALK_SETTLED) as fh:
            for line in fh:
                if TAG in line:
                    c += 1
    except Exception:
        pass
    return c


def main():
    cols = ["snapshot_ts_utc", "snapshot_ts_pt", "game_date_pt", "ticker", "sport",
            "market_type", "game_id", "game_key", "event_ticker", "game_start_utc",
            "side", "ask", "bid", "ask_valid", "pregame", "minutes_to_tip", "model_p",
            "model_p_raw", "model_source", "model_version", "line", "player", "team"]
    files = sorted(glob.glob(QUOTE_GLOB))
    parts = []
    n_files = 0
    n_date_rows = 0
    n_eligible_rows = 0
    for f in files:
        n_files += 1
        d = pd.read_parquet(f, columns=cols)
        d = d[(d["game_date_pt"].astype(str) == DATE)
              & (d["sport"].astype(str).str.upper().isin(["NBA", "NHL"]))]
        if not len(d):
            continue
        n_date_rows += len(d)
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
    tracker_tickers, tracker_rows = load_tracker_tickers()
    results_dec29 = load_results_count()
    chalk_dec29 = load_chalk_count()

    q_yes["in_tracker"] = q_yes["ticker"].isin(tracker_tickers)
    q_yes["in_union"] = q_yes["ticker"].isin(union)
    cand = q_yes[~q_yes["in_union"]].copy()

    cand["market_type"] = cand["market_type"].astype(str).str.lower()
    cand["model_p"] = cand["model_p"].astype(float)
    cand["ask"] = cand["ask"].astype(float)
    cand["sport"] = cand["sport"].astype(str).str.upper()

    # Grading-file existence / completion status only (no outcomes).
    grade_meta = {}
    for gid, grp in cand.groupby("game_id"):
        gid_s = str(gid)
        sp = str(grp["sport"].iloc[0]).lower()
        p = ROOT / f"data/raw/grading/espn_{sp}_{gid_s}.json"
        entry = {"sport": sp, "exists": p.exists(), "completed": None,
                 "event_ticker": str(grp["event_ticker"].iloc[0]),
                 "n_tickers": int(grp["ticker"].nunique()),
                 "grading_mtime": None}
        if p.exists():
            d = json.load(open(p))
            comp = d.get("header", {}).get("competitions", [{}])[0]
            st = comp.get("status", {}).get("type", {})
            entry["completed"] = bool(st.get("completed"))
            entry["status_name"] = str(st.get("name"))
            entry["grading_mtime"] = float(p.stat().st_mtime)
        grade_meta[gid_s] = entry

    games_n = int(cand["game_id"].nunique())
    meta = {
        "date_pt": DATE,
        "sports": ["NBA", "NHL"],
        "snapshot_files_scanned": n_files,
        "date_rows_scan": int(n_date_rows),
        "eligible_pregame_pretip_rows_both_sides": int(n_eligible_rows),
        "eligible_tickers_both_sides": int(q["ticker"].nunique()),
        "eligible_yes_side_tickers": int(len(q_yes)),
        "exclusion_union_size": int(len(union)),
        "leg_files_examined": int(n_leg_files),
        "ft_log_26dec29_rows": int(tracker_rows),
        "ft_log_26dec29_distinct_tickers": int(len(tracker_tickers)),
        "ft_results_26dec29_lines": int(results_dec29),
        "chalk_settled_26dec29_lines": int(chalk_dec29),
        "qtl_yes_in_scored_union": int(q_yes["in_union"].sum()),
        "candidates_unscored_yes": int(len(cand)),
        "candidates_in_tracker": int(cand["in_tracker"].sum()),
        "candidates_not_tracker": int((~cand["in_tracker"]).sum()),
        "candidates_by_sport": {k: int(v) for k, v in cand["sport"].value_counts().items()},
        "candidates_by_sport_market": {
            f"{sp}|{mk}": int(v) for (sp, mk), v in cand.groupby(["sport", "market_type"]).size().items()
        },
        "candidates_by_model_source": {str(k): int(v) for k, v in cand["model_source"].value_counts().items()},
        "candidates_by_model_version": {str(k): int(v) for k, v in cand["model_version"].value_counts().items()},
        "candidates_games": games_n,
        "games": grade_meta,
        "ask_min": float(cand["ask"].min()), "ask_max": float(cand["ask"].max()),
        "model_p_min": float(cand["model_p"].min()), "model_p_max": float(cand["model_p"].max()),
        "model_p_bands": {
            "p<=0.50": int((cand["model_p"] <= 0.50).sum()),
            "0.50<p<=0.80": int(((cand["model_p"] > 0.50) & (cand["model_p"] <= 0.80)).sum()),
            "0.80<p<=0.90": int(((cand["model_p"] > 0.80) & (cand["model_p"] <= 0.90)).sum()),
            "p>0.90": int((cand["model_p"] > 0.90).sum()),
            "0.80<=p<=0.99": int(((cand["model_p"] >= 0.80) & (cand["model_p"] <= 0.99)).sum()),
        },
        "lines_by_sport_market": {
            f"{sp}|{mk}": {"n_line_nonnull": int(sub["line"].notna().sum()),
                           "min": float(sub["line"].min()) if sub["line"].notna().any() else None,
                           "max": float(sub["line"].max()) if sub["line"].notna().any() else None}
            for (sp, mk), sub in cand.groupby(["sport", "market_type"])
        },
        "snapshot_ts_range_utc": [str(cand["snapshot_ts_utc"].min()), str(cand["snapshot_ts_utc"].max())],
        "game_start_utc_min": str(cand["game_start_utc"].min()),
        "game_start_utc_max": str(cand["game_start_utc"].max()),
        "max_minutes_to_tip": float(cand["minutes_to_tip"].max()),
        "min_minutes_to_tip": float(cand["minutes_to_tip"].min()),
        "note": "outcome-free preflight; completion flags only; no scores, no y, no fit",
    }
    with open(ROUND / "preflight_604.json", "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
