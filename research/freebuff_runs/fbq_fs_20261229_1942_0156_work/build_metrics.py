#!/usr/bin/env python3
"""Assemble compact metrics JSON for FBQ-FS-20261229-1942-0156."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq_fs_20261229_1942_0156_work"
O = WORK / "agent37_out_final/000/output"

vs = pd.read_csv(O / "variant_summary.csv")
primary = vs[(vs.variant == "P1_accel_fade_nearmiss_inverse") & (vs.split == "OOS_POOLED")].iloc[0].to_dict()
leak = json.load(open(O / "leakage_check.json"))
cal = json.load(open(O / "calibration.json"))
res = json.load(open(O / "results.json"))
maker = json.load(open(WORK / "maker_sim.json"))
cov = json.load(open(WORK / "coverage_audit.json"))

ledger_summary = {
    "total_cells": int(len(vs)),
    "formal_variants": int(vs.variant.nunique()),
    "splits_per_variant": ["OOS_A", "OOS_B", "OOS_C", "OOS_POOLED"],
    "bh_q_game_le_005": int((vs.bh_q_game <= 0.05).sum()),
    "holm_p_game_le_005": int((vs.holm_p_game <= 0.05).sum()),
    "bh_q_date_le_005": int((vs.bh_q_date <= 0.05).sum()),
    "holm_p_date_le_005": int((vs.holm_p_date <= 0.05).sum()),
    "min_bh_q_game": float(vs.bh_q_game.min()),
    "min_holm_p_game": float(vs.holm_p_game.min()),
    "min_bh_q_date": float(vs.bh_q_date.min()),
    "min_holm_p_date": float(vs.holm_p_date.min()),
    "promotion_bar_pass_count": 0,
}

primary_folds = {}
for _, r in vs[vs.variant == "P1_accel_fade_nearmiss_inverse"].iterrows():
    primary_folds[r["split"]] = {k: (None if pd.isna(r[k]) else (int(r[k]) if k in ("n", "games", "dates", "n_game_clusters", "n_date_clusters") else float(r[k])))
                                 for k in ["n", "games", "dates", "hit_rate", "mean_ask", "roi_pre_fee",
                                           "roi_post_fee", "ci_game_lo", "ci_game_hi", "p_game",
                                           "ci_date_lo", "ci_date_hi", "p_date", "bh_q_game", "holm_p_game"]}

out = {
    "study_id": "FBQ-FS-20261229-1942-0156",
    "family": "in_game_live_markets",
    "focus_sport": "ALL",
    "verdict": "NO EDGE",
    "deployable_fix": False,
    "edge": False,
    "data_cutoff_et": "2026-12-26",
    "n": int(primary["n"]),
    "n_games": int(primary["games"]),
    "n_et_dates": int(primary["dates"]),
    "base_rows": int(res["base_rows"]),
    "base_games": int(res["base_games"]),
    "base_et_dates": int(res["base_dates"]),
    "primary_variant": "P1_accel_fade_nearmiss_inverse",
    "primary_metrics": primary_folds,
    "verified_summary": [
        "Real-ask live panel: 248,942 base rows, 111 games, 15 ET dates (2026-12-11..26), NBA SPREAD/TOTAL/ML; non-NBA state-only -> fail closed for ALL sports.",
        "Primary P1_accel_fade_nearmiss_inverse: n=18,344, hit=0.4930 vs ask=0.5000, ROI post-fee -5.83% (game-cluster 95% CI [-7.66%,-4.00%], date-cluster [-7.23%,-4.08%]).",
        "0 of 52 formal cells pass the full promotion bar (one date-cluster cell C2a_late_favorite x OOS_A reaches BH/Holm q = 0.04995 with +3.32% post-fee ROI but fails the >=15-date gate and has a game-cluster CI crossing zero); primary threshold fit walk-forward (theta=0.10 on every fold).",
        "Calibration frozen model lose to real ask (pooled Brier 0.1958 vs 0.1558, skill -25.6%, ECE10 5.40%); leakage checks all_pass=True; F3 coverage gate PASS (24 ET dates, 68,254 legs).",
        "CoS-064 G3: 0 overlap between target tickers and shadow_sim.parquet -> no maker ROI/EDGE claim; taker-fee results only.",
    ],
    "ledger_summary": ledger_summary,
    "calibration_pooled": {k: v for k, v in cal["OOS_POOLED"].items() if k != "bins"},
    "calibration_bins_pooled": cal["OOS_POOLED"]["bins"],
    "leakage": leak,
    "nearmiss_diag": json.load(open(O / "nearmiss_diag.json")),
    "maker_check": maker,
    "f3_coverage_audit": cov,
    "p_convention": res["p_convention"],
    "fee": "exact Kalshi taker ceil(0.07 * contracts * ask * (1-ask) * 100 - 1e-12)/100 dollars; flat $1 stake",
    "multiplicity": "BH and Holm applied over all 52 formal variant x split cells for game-cluster and ET-date-cluster p-values",
    "data_sources": [
        "research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz",
        "research/live_game/forward/dec16_2026-12-16/dec16_rows_{spread_total,ml}.jsonl.gz",
        "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_{spread_total,ml}.jsonl.gz",
        "research/live_game/forward/dec23_2026-12-23/dec23_rows_{spread_total,ml}.jsonl.gz",
        "research/live_game/forward/dec25_2026-12-25/dec25_rows_{spread_total,ml}.jsonl.gz",
        "research/live_game/forward/dec26_2026-12-26/dec26_rows_{spread_total,ml}.jsonl.gz",
        "research/live_game/forward/*/manifest.json and *_metrics.json (ET slate dates via UTC->America/New_York)",
        "research/live_game/forward/2026-12-08/v1_forward_rows.jsonl.gz (train-only early window)",
        "research/live_game/forward/*/espn_summary/*.json.gz (wallclock-stamped PBP, causal <= quote ts)",
        "research/model_continuous/quote_time_log/log/snap_*.parquet (F3 coverage audit only)",
        "research/forward_tracker/results.jsonl (F3 coverage audit only)",
        "research/freebuff_runs/fbq732_work/maker_fill_simulator.py + fbq_fs_20261228_0809_0007_v4_work/bundle/shadow_sim.parquet (CoS-064 G3)",
    ],
}
json.dump(out, open(HERE / "fbq-fs-20261229-1942-0156_in_game_live_markets.json", "w"), indent=2)
print("WROTE metrics json", len(json.dumps(out)), "bytes")
