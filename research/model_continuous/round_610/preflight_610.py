#!/usr/bin/env python3
"""Round 610 outcome-free preflight for the fresh never-scored 2026-12-29 PT
leftover-settled real-Kalshi slice (NBA 401910214/15/16 + NHL 401893024-27).

The candidate tickers come from the closed round 604 candidate CSV
(rows excluded for `missing_grading_file` at round 604 extraction, now
gradable because the 7 ESPN grading files exist and report completed status).
Reads only the closed r604 candidate CSV, forward_tracker/log.jsonl ticker
list, prior scored ticker sets, grading-file existence/status (header only),
and the look ledger. No leg outcomes are read or computed.
Writes preflight_610.json.
"""
from __future__ import annotations

import glob
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
R604_CSV = ROOT / "research/model_continuous/round_604/legs_dec29_qtl_nba_nhl_yes.csv"
R607_CSV = ROOT / "research/model_continuous/round_607/legs_dec29_qtl_residual_games_yes.csv"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
GRADING = ROOT / "data/raw/grading"
DATE = "2026-12-29"
TAG = "26DEC29"
SAMPLE_ID = "shadow_fixes_post_dec29_qtl_late_games_yes_2026"
GIDS = {
    "NBA": ["401910214", "401910215", "401910216"],
    "NHL": ["401893024", "401893025", "401893026", "401893027"],
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def grading_status(sport: str, gid: str):
    p = GRADING / f"espn_{sport.lower()}_{gid}.json"
    if not p.exists():
        return {"exists": False, "completed": None, "status": None}
    j = json.load(open(p))
    comp = j.get("header", {}).get("competitions", [{}])[0].get("status", {}).get("type", {})
    return {"exists": True, "completed": bool(comp.get("completed")),
            "status": comp.get("name"), "file": f"data/raw/grading/{p.name}",
            "mtime_utc": pd.Timestamp(p.stat().st_mtime, unit="s", tz="UTC").isoformat()}


def prior_scored_union() -> tuple[set, int]:
    union = set()
    n = 0
    files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    for p in files:
        if "/round_604/" in p or "/round_610/" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        n += 1
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in d.columns:
                union |= set(d[c].dropna().astype(str))
    # include the scored rows of r604 and r607 explicitly
    for path in (R604_CSV, R607_CSV):
        d = pd.read_csv(path)
        if "y" in d.columns:
            union |= set(d.loc[d["y"].notna(), "ticker"].astype(str))
    return union, n


def main():
    fb = R604_CSV
    d = pd.read_csv(fb)
    gid_set = set(GIDS["NBA"]) | set(GIDS["NHL"])
    cand = d[(d["game_id"].astype(str).isin(gid_set)) & (d["y"].isna())].copy()
    cand["sport"] = cand["sport"].astype(str).str.upper()
    cand["game_id"] = cand["game_id"].astype(str)
    cand["market"] = cand["market"].astype(str).str.lower()

    union, n_prior_files = prior_scored_union()
    overlap = sorted(set(cand["ticker"].astype(str)) & union)

    trk = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("ticker"):
                trk.add(str(o["ticker"]))
    in_trk = cand["ticker"].astype(str).isin(trk)

    gstat = {}
    for sp, gids in GIDS.items():
        for g in gids:
            gstat[f"{sp}|{g}"] = grading_status(sp, g)

    sids = set()
    n_ledger = 0
    lp = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"
    with open(lp) as fh:
        for line in fh:
            n_ledger += 1
            try:
                sids.add(json.loads(line).get("sample_id"))
            except Exception:
                pass

    pre = {
        "round": "610",
        "sample_id": SAMPLE_ID,
        "date_pt": DATE,
        "candidate_source": "research/model_continuous/round_604/legs_dec29_qtl_nba_nhl_yes.csv",
        "candidate_source_sha256": sha256_file(fb),
        "candidate_rows_r604_total": int(len(d)),
        "candidate_rows_r604_settled": int(d["y"].notna().sum()),
        "candidate_rows_r604_y_nan": int(d["y"].isna().sum()),
        "candidate_tickers": int(len(cand)),
        "candidate_by_sport": {k: int(v) for k, v in cand["sport"].value_counts().items()},
        "candidate_by_game": {f"{k[0]}|{k[1]}": int(v) for k, v in
                              cand.groupby(["sport", "game_id"]).size().items()},
        "candidate_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in
                                      cand.groupby(["sport", "market"]).size().items()},
        "candidate_games": int(cand["game_id"].nunique()),
        "candidate_side_counts": {str(k): int(v) for k, v in cand["side"].value_counts().items()},
        "candidate_in_tracker": int(in_trk.sum()),
        "candidate_not_tracker": int((~in_trk).sum()),
        "candidate_ask_min": float(cand["ask"].min()),
        "candidate_ask_max": float(cand["ask"].max()),
        "candidate_model_p_min": float(cand["model_p"].min()),
        "candidate_model_p_max": float(cand["model_p"].max()),
        "candidate_line_min": float(cand["line"].min()),
        "candidate_line_max": float(cand["line"].max()),
        "candidate_band_080_099": int(((cand["model_p"] >= 0.80) & (cand["model_p"] <= 0.99)).sum()),
        "candidate_sources": {str(k): int(v) for k, v in cand["model_source"].value_counts().items()},
        "prior_scored_union_files": int(n_prior_files),
        "prior_scored_union_tickers": int(len(union)),
        "overlap_with_prior_scored_union": int(len(overlap)),
        "overlap_examples": overlap[:10],
        "grading_status": gstat,
        "grading_all_exist_completed": all(v["exists"] and v["completed"] for v in gstat.values()),
        "look_ledger_rows": int(n_ledger),
        "look_ledger_sample_present": SAMPLE_ID in sids,
        "look_ledger_look_count_sample": 0 if SAMPLE_ID not in sids else None,
        "outcomes_read": False,
    }
    (ROUND / "preflight_610.json").write_text(json.dumps(pre, indent=2, sort_keys=True) + "\n")
    print(json.dumps(pre, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
