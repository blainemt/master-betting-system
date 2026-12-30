#!/usr/bin/env python3
"""Write FBQ-FS-20261228-1733-0022_variant_summary.csv from the multiple-testing ledger."""
from __future__ import annotations

import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFS = {
    "F1_maker_fill_adverse_selection": "Maker fill-conditional adverse selection: E[y|fill_at_L] vs E[y], roi_fill_ceil at maker rate 0.0175 (exact Kalshi ceil fee), by sport x limit (bid / bid+1c) x ask band; clustered bootstrap CIs by game and date (CoS-064 maker sim).",
    "F2_pretip_crossing": "Pretip crossing signature: sim-convention crossing events equal fills by construction (consistency); snapshot-stream future-min-ask crossing = 0 events (stream too coarse); stream near-cross fill/hit contrast by side.",
    "F3_mtt_ask_grid": "minutes_to_tip x ask-band fill/hit grid (shadow): tests whether fill probability varies by time-to-tip within ask bands.",
    "F4_real_ask_walkforward": "Dec-2026 real-Kalshi-ask walk-forward calibration and bet-all ROI by ask band (NBA props, 3 expanding OOS folds, all test dates <= 2026-12-26).",
    "F5_near_miss_inverse": "Near-miss ladder rungs (adjacent to modal line per date-market) and inverse side: hit rates and real-ask ROI, main vs near-miss, yes vs no/inverse.",
    "F6_repeat_quote_sequence": "Repeat-quote sequence position: fill rate and hit among fills, first vs repeat quote within (gid, side), by sport.",
}
ledger = pd.read_csv(ROOT / "FBQ-FS-20261228-1733-0022_multiple_testing_ledger.csv", dtype={"n_games": object})
ledger["n_games"] = pd.to_numeric(ledger["n_games"], errors="coerce")
ledger["formal"] = ledger["formal"].astype(str).str.lower() == "true"
rows = []
for vid, defn in DEFS.items():
    g = ledger[ledger["variant_id"] == vid]
    formal = g[g["formal"]]
    sig_q = formal[formal["q_bh"].notna() & (formal["q_bh"] <= 0.05)]
    # best formal cell by absolute stat where stat is an ROI-like stat, else by |stat|
    cand = formal[formal["stat"].notna()].copy()
    cand["abs_stat"] = cand["stat"].abs()
    best = cand.sort_values("abs_stat", ascending=False).head(1)
    rows.append({
        "variant_id": vid,
        "definition": defn,
        "n_cells_tested": int(len(g)),
        "n_formal_cells": int(len(formal)),
        "n_formal_q_bh_le_05": int(len(sig_q)),
        "certified_edge": False,
        "best_formal_stat": None if best.empty else float(best["stat"].iloc[0]),
        "best_formal_stat_name": None if best.empty else best["stat_name"].iloc[0],
        "best_formal_sport": None if best.empty else best["sport"].iloc[0],
        "best_formal_band": None if best.empty else best["band"].iloc[0],
        "best_formal_n": None if best.empty else int(best["n"].iloc[0]),
    })
out = pd.DataFrame(rows)
out.to_csv(ROOT / "FBQ-FS-20261228-1733-0022_variant_summary.csv", index=False)
print(out.to_string())
