#!/usr/bin/env python3
"""CoS-064 G3 maker adverse-selection check for FBQ-FS-20261229-1942-0156 (research only)."""
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq_fs_20261229_1942_0156_work"

mspec = importlib.util.spec_from_file_location("mfs", HERE / "fbq732_work/maker_fill_simulator.py")
ms = importlib.util.module_from_spec(mspec)
mspec.loader.exec_module(ms)

SHADOW = HERE / "fbq_fs_20261228_0809_0007_v4_work/bundle/shadow_sim.parquet"
if not SHADOW.exists():
    SHADOW = HERE / "gh031_work/input_clean/shadow_sim.parquet"
sdf = ms.standardize_shadow_cache(str(SHADOW))
sdf["series"] = sdf["series"].astype(str)
sdf["sport"] = sdf["sport"].astype(str)

preds = pd.read_csv(HERE / "fbq-fs-20261229-1942-0156_in_game_live_markets_preds.csv",
                    usecols=["ticker", "market"])
target_tickers = set(preds["ticker"].astype(str))
overlap = int(sdf["ticker"].astype(str).isin(target_tickers).sum())
nba = sdf[sdf["sport"].str.upper() == "NBA"].copy()

maker = {
    "source": "research/freebuff_runs/fbq_fs_20261228_0809_0007_v4_work/bundle/shadow_sim.parquet (copy of fbq404_work/shadow_sim.parquet; original offloaded)",
    "simulator": "research/freebuff_runs/fbq732_work/maker_fill_simulator.py",
    "n_rows_total": int(len(sdf)),
    "sport_counts": {str(k): int(v) for k, v in sdf["sport"].value_counts().items()},
    "series_counts": {str(k): int(v) for k, v in sdf["series"].value_counts().items()},
    "n_rows_nba": int(len(nba)),
    "nba_series_counts": {str(k): int(v) for k, v in nba["series"].value_counts().items()},
    "target_panel_markets": sorted(preds["market"].dropna().astype(str).unique().tolist()),
    "target_panel_tickers": int(len(target_tickers)),
    "overlap_rows_with_panel_tickers": overlap,
    "maker_claim_allowed": bool(overlap > 0),
    "note": "shadow_sim.parquet contains no target-panel NBA game SPREAD/TOTAL/ML rows; only player-prop series. Fill-conditional maker ROI/EDGE on the target live panel is disallowed; taker-fee results only.",
}
if overlap == 0 and len(nba) > 0:
    st = ms.cell_stats(nba, "L_bid", "fill_bid", B=200, seed=20261230, include_date=True)
    pt = (st or {}).get("point", {}) or {}
    maker["nba_props_fill_diagnostic_bid"] = {
        k: (float(v) if isinstance(v, (int, float, np.number)) and np.isfinite(v) else None)
        for k, v in pt.items()
        if k in ["n", "n_games", "n_dates", "fill_rate", "y_all", "y_fill", "adverse_vs_all",
                 "adverse_vs_unfilled", "realized_minus_ask", "roi_uncond_ceil", "roi_fill_ceil"]
    }
json.dump(maker, open(WORK / "maker_sim.json", "w"), indent=2, default=str)
print(json.dumps(maker, indent=2, default=str))
