#!/usr/bin/env python3
"""Round 593 outcome-free preflight for the fresh never-scored 2026-12-28 PT
NFL quote-time-log slice (served model_p, ask, eligible pregame pre-tip rows;
tickers not in the prior scored union).

Reads only quote_time_log snapshots (NFL rows only via manifest), the
forward_tracker ticker list, prior scored ticker sets, and checks final-row
existence (no leg outcomes are computed). Writes preflight_593.json.
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
LOG_DIR = ROOT / "research/model_continuous/quote_time_log/log"
MANIFEST = LOG_DIR / "manifest.jsonl"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
DATE = "2026-12-28"
SAMPLE_ID = "shadow_fixes_post_dec28_qtl_nfl_yes_2026"


def nfl_snapshot_files():
    files = []
    with open(MANIFEST) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            rbs = o.get("rows_by_sport", {}) or {}
            if int(rbs.get("NFL", 0)) > 0:
                files.append(str(LOG_DIR / o["file"]))
    return sorted(files)


def build_exclusion_union():
    excl = {}
    s = set()
    with open(FT_RESULTS) as fh:
        for line in fh:
            if '"ticker"' in line:
                try:
                    s.add(str(json.loads(line)["ticker"]))
                except Exception:
                    pass
    excl["ft_results"] = s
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
        if "/round_593/" in p:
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


def load_tracker_dec28_tickers():
    s = set()
    n_rows = 0
    with open(FT_LOG) as fh:
        for line in fh:
            if "26DEC28" not in line:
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


def load_results_dec28_count():
    c = 0
    with open(FT_RESULTS) as fh:
        for line in fh:
            if '"ticker"' in line and "26DEC28" in line:
                c += 1
    return c


def main():
    cols = ["snapshot_ts_utc", "snapshot_ts_pt", "game_date_pt", "ticker", "sport",
            "market_type", "game_id", "game_key", "event_ticker", "game_start_utc",
            "side", "ask", "bid", "ask_valid", "pregame", "minutes_to_tip", "model_p",
            "model_p_raw", "model_source", "model_version", "line", "player", "team"]
    files = nfl_snapshot_files()
    parts = []
    n_dec28_rows = 0
    n_eligible_rows = 0
    for f in files:
        d = pd.read_parquet(f, columns=cols)
        d = d[(d["game_date_pt"].astype(str) == DATE)
              & (d["sport"].astype(str).str.upper() == "NFL")]
        if not len(d):
            continue
        n_dec28_rows += len(d)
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
    tracker_tickers, tracker_rows = load_tracker_dec28_tickers()
    results_dec28 = load_results_dec28_count()

    q_yes["in_tracker"] = q_yes["ticker"].isin(tracker_tickers)
    q_yes["in_union"] = q_yes["ticker"].isin(union)
    cand = q_yes[~q_yes["in_union"]].copy()

    cand["market_type"] = cand["market_type"].astype(str).str.lower()
    cand["model_p"] = cand["model_p"].astype(float)
    cand["ask"] = cand["ask"].astype(float)
    cand["sport"] = cand["sport"].astype(str).str.upper()

    # Final-row existence only (no outcomes computed).
    g = pd.read_csv(NFL_GAMES)
    g = g[g["season"] == 2026]
    finals = {}
    for x in g.itertuples(index=False):
        gd = str(x.gameday)[:10]
        finals[(gd, str(x.away_team) + str(x.home_team))] = {
            "away": str(x.away_team), "home": str(x.home_team),
            "away_score": None if pd.isna(x.away_score) else float(x.away_score),
            "home_score": None if pd.isna(x.home_score) else float(x.home_score),
            "game_id": str(x.game_id),
        }
    row = finals.get((DATE, "NYGDET"))
    grade_meta = {
        "nfl_games_row_found": row is not None,
        "nfl_games_game_id": row["game_id"] if row else None,
        "has_scores": bool(row and row["away_score"] is not None and row["home_score"] is not None),
        "qtl_game_ids": sorted({str(x) for x in cand["game_id"].unique()}),
        "event_tickers": sorted({str(x) for x in cand["event_ticker"].unique()}),
        "n_contracts": int(cand["ticker"].nunique()),
    }

    meta = {
        "date_pt": DATE,
        "sports": ["NFL"],
        "sample_id": SAMPLE_ID,
        "nfl_snapshot_files_scanned": len(files),
        "snapshot_files_with_nfl": [Path(f).name for f in files],
        "dec28_nfl_rows_scan": int(n_dec28_rows),
        "eligible_pregame_pretip_rows_both_sides": int(n_eligible_rows),
        "eligible_tickers_both_sides": int(q["ticker"].nunique()),
        "eligible_yes_side_tickers": int(len(q_yes)),
        "exclusion_union_size": int(len(union)),
        "exclusion_union_sizes": excl_sizes,
        "leg_files_examined": int(n_leg_files),
        "ft_log_26dec28_rows": int(tracker_rows),
        "ft_log_26dec28_distinct_tickers": int(len(tracker_tickers)),
        "ft_results_26dec28_lines": int(results_dec28),
        "qtl_yes_in_scored_union": int(q_yes["in_union"].sum()),
        "candidates_unscored_yes": int(len(cand)),
        "candidates_in_tracker": int(cand["in_tracker"].sum()),
        "candidates_not_tracker": int((~cand["in_tracker"]).sum()),
        "candidates_by_market": {str(k): int(v) for k, v in cand["market_type"].value_counts().items()},
        "candidates_by_model_source": {str(k): int(v) for k, v in cand["model_source"].value_counts().items()},
        "candidates_by_model_version": {str(k): int(v) for k, v in cand["model_version"].value_counts().items()},
        "candidates_games": int(cand["game_id"].nunique()),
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
            str(mk): {"n_line_nonnull": int(sub["line"].notna().sum()),
                      "min": float(sub["line"].min()) if sub["line"].notna().any() else None,
                      "max": float(sub["line"].max()) if sub["line"].notna().any() else None}
            for mk, sub in cand.groupby("market_type")
        },
        "snapshot_ts_range_utc": [str(cand["snapshot_ts_utc"].min()), str(cand["snapshot_ts_utc"].max())],
        "game_start_utc_min": str(cand["game_start_utc"].min()),
        "game_start_utc_max": str(cand["game_start_utc"].max()),
        "max_minutes_to_tip": float(cand["minutes_to_tip"].max()),
        "min_minutes_to_tip": float(cand["minutes_to_tip"].min()),
        "grading_meta": grade_meta,
    }
    with open(ROUND / "preflight_593.json", "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
