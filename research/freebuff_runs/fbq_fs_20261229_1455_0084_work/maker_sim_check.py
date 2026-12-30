#!/usr/bin/env python3
"""Maker adverse-selection simulator check on fbq404_work/shadow_sim.parquet (CoS-064 guardrail)."""
import importlib.util, json, os
import numpy as np, pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
OUT = os.path.join(HERE, "fbq_fs_20261229_1455_0084_work")
mspec = importlib.util.spec_from_file_location("mfs", os.path.join(HERE, "fbq732_work", "maker_fill_simulator.py"))
ms = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(ms)
shadow = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
sdf = ms.standardize_shadow_cache(shadow)
sdf["series"] = sdf["series"].astype(str)
sdf["sport"] = sdf["sport"].astype(str)
panel = pd.read_parquet(os.path.join(OUT, "inputs", "panel_live.parquet"))
target_tickers = set(panel["ticker"].astype(str))
overlap = int(sdf["ticker"].astype(str).isin(target_tickers).sum())
target_series = sorted(panel["market"].dropna().astype(str).unique().tolist())
nba = sdf[sdf["sport"].str.upper() == "NBA"].copy()
maker = {
    "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "simulator": "research/freebuff_runs/fbq732_work/maker_fill_simulator.py",
    "n_rows_total": int(len(sdf)),
    "sport_counts": {str(k): int(v) for k, v in sdf["sport"].value_counts().items()},
    "series_counts": {str(k): int(v) for k, v in sdf["series"].value_counts().items()},
    "n_rows_nba": int(len(nba)),
    "nba_series_counts": {str(k): int(v) for k, v in nba["series"].value_counts().items()},
    "target_panel_markets": target_series,
    "target_panel_tickers": int(len(target_tickers)),
    "overlap_rows_with_panel_tickers": overlap,
    "maker_claim_allowed": bool(overlap > 0),
    "note": "shadow_sim.parquet has zero NBA game-line/spread/total/ML (target panel) rows; only NBA player-prop series exist. Fill-conditional maker simulation cannot be run on the target live game-line panel; no maker ROI or EDGE claim is made. Taker fee results only.",
}
if overlap == 0 and len(nba) > 0:
    # diagnostic only on available NBA prop series, not the target panel
    st = ms.cell_stats(nba, "L_bid", "fill_bid", B=200, seed=20261229, include_date=True)
    pt = (st or {}).get("point", {}) or {}
    maker["nba_props_fill_diagnostic_bid"] = {
        k: (float(v) if isinstance(v, (int, float, np.number)) and np.isfinite(v) else None)
        for k, v in pt.items()
        if k in ["n", "n_games", "n_dates", "fill_rate", "y_all", "y_fill", "adverse_vs_all",
                 "adverse_vs_unfilled", "realized_minus_ask", "roi_uncond_ceil", "roi_fill_ceil"]
    }
json.dump(maker, open(os.path.join(OUT, "maker_sim.json"), "w"), indent=2, default=str)
print(json.dumps(maker, indent=2, default=str))
