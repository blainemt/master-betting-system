#!/usr/bin/env python3
"""Round 611 outcome-free preflight for the fresh never-scored 2026-12-27 PT
leftover-settled real-Kalshi slice (NHL 401893008-011 player points + NFL
401873154 JAX@DAL game lines).

Candidate tickers come from the closed round 577 candidate CSV (rows excluded
for `no_final_boxscore:no_grading_file` / `missing_score` at round 577
extraction, now gradable because the 4 ESPN grading files exist and report
completed status and nfl_games.csv has a non-null final score row).
Reads only the closed r577 CSV, forward_tracker/log.jsonl ticker list, prior
scored union, grading-file existence/status (header only), nfl_games score
presence only, and the look ledger. No leg outcomes are read or computed.
Writes preflight_611.json.
"""
from __future__ import annotations

import glob
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
R577_CSV = ROOT / "research/model_continuous/round_577/legs_dec27_qtl_residual.csv"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
GRADING = ROOT / "data/raw/grading"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
DATE = "2026-12-27"
TAG = "26DEC27"
SAMPLE_ID = "shadow_fixes_post_dec27_qtl_residual_late_games_yes_2026"
NHL_GIDS = ["401893008", "401893009", "401893010", "401893011"]
NFL_ESPN_GID = "401873154"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def grading_status(gid: str):
    p = GRADING / f"espn_nhl_{gid}.json"
    if not p.exists():
        return {"exists": False, "completed": None, "status": None}
    j = json.load(open(p))
    comp = j.get("header", {}).get("competitions", [{}])[0].get("status", {}).get("type", {})
    return {"exists": True, "completed": bool(comp.get("completed")),
            "status": comp.get("name"), "file": f"data/raw/grading/{p.name}",
            "mtime_utc": pd.Timestamp(p.stat().st_mtime, unit="s", tz="UTC").isoformat()}


def nfl_status():
    d = pd.read_csv(NFL_GAMES)
    r = d[d["espn"].astype(str) == NFL_ESPN_GID]
    if not len(r):
        return {"exists": False}
    x = r.iloc[0]
    return {"exists": True, "game_id": str(x["game_id"]), "gameday": str(x["gameday"])[:10],
            "score_present": bool(pd.notna(x["away_score"]) and pd.notna(x["home_score"])),
            "file": "data/raw/nfl_games.csv",
            "mtime_utc": pd.Timestamp(NFL_GAMES.stat().st_mtime, unit="s", tz="UTC").isoformat()}


def prior_scored_union():
    union = set()
    files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    for p in files:
        if "/round_577/" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        if "y" in d.columns:
            d = d[d["y"].notna()]
        for c in ("ticker", "ticker_yes", "yes_ticker"):
            if c in d.columns:
                union |= set(d[c].dropna().astype(str))
    return union, len(files)


def tracker_tickers():
    tr = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                tr.add(str(json.loads(line).get("ticker")))
            except Exception:
                pass
    return tr


def main():
    sys.path.insert(0, str(ROOT / "research/model_continuous"))
    import look_ledger

    d = pd.read_csv(R577_CSV)
    cand = d[d["exclude_reason"].isin(["no_final_boxscore:no_grading_file", "missing_score"])].copy()
    cand["ticker"] = cand["ticker"].astype(str)
    tick = set(cand["ticker"])
    union, n_files = prior_scored_union()
    tr = tracker_tickers()
    nhl_files = {g: grading_status(g) for g in NHL_GIDS}
    nfl = nfl_status()

    meta = {
        "date_pt": DATE,
        "tag": TAG,
        "sample_id": SAMPLE_ID,
        "r577_csv": "research/model_continuous/round_577/legs_dec27_qtl_residual.csv",
        "r577_csv_sha256": sha256_file(R577_CSV),
        "candidates": int(len(cand)),
        "unique_tickers": int(len(tick)),
        "by_sport": cand["sport"].value_counts().to_dict(),
        "by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in cand.groupby(["sport", "market"]).size().items()},
        "games_by_sport": {str(k): int(v) for k, v in cand.groupby("sport")["game_id"].nunique().items()},
        "ask_min": round(float(cand["ask"].min()), 4), "ask_max": round(float(cand["ask"].max()), 4),
        "model_p_min": round(float(cand["model_p"].min()), 4), "model_p_max": round(float(cand["model_p"].max()), 4),
        "model_p_band_080_099": int(((cand["model_p"] >= 0.80) & (cand["model_p"] <= 0.99)).sum()),
        "model_p_ge_090": int((cand["model_p"] >= 0.90).sum()),
        "side_counts": cand["side"].astype(str).str.lower().value_counts().to_dict(),
        "model_source_counts": cand["model_source"].value_counts().to_dict(),
        "prior_scored_union_size": len(union),
        "prior_leg_event_files": n_files,
        "overlap_with_prior_scored_union": len(tick & union),
        "in_tracker_log_26DEC27": len(tick & tr),
        "not_in_tracker_log": len(tick - tr),
        "nhl_grading_files": nhl_files,
        "nfl_score_status": nfl,
        "look_ledger_existing_for_sample": int(look_ledger.look_count(SAMPLE_ID)),
        "note": "outcome-free preflight: metadata and completion flags only; no model-vs-outcome arithmetic",
    }
    (ROUND / "preflight_611.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
