#!/usr/bin/env python3
"""Maker adverse-selection simulator check on fbq404_work/shadow_sim.parquet (CoS-064 guardrail)."""
import importlib.util, json, os
import numpy as np, pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fbq_fs_20261229_1749_0127_work")
INP = os.path.join(WORK, "inputs")
OUT = os.path.join(WORK, "out")

mspec = importlib.util.spec_from_file_location("mfs", os.path.join(HERE, "fbq732_work", "maker_fill_simulator.py"))
ms = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(ms)
shadow = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
sdf = ms.standardize_shadow_cache(shadow)
sdf["series"] = sdf["series"].astype(str)
sdf["ticker"] = sdf["ticker"].astype(str)
nhl = sdf[sdf["sport"].astype(str).str.upper() == "NHL"].copy()

f3t = pd.read_parquet(os.path.join(INP, "f3_totals_panel.parquet"))
f3p = pd.read_parquet(os.path.join(INP, "f3_pts_panel.parquet"))
tot_tickers = set(f3t["ticker"].astype(str))
pts_tickers = set(f3p["ticker"].astype(str))
overlap_tot = int(nhl["ticker"].isin(tot_tickers).sum())
overlap_pts = int(nhl["ticker"].isin(pts_tickers).sum())

maker = {
    "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "simulator": "research/freebuff_runs/fbq732_work/maker_fill_simulator.py",
    "n_rows_total": int(len(sdf)),
    "n_rows_nhl": int(len(nhl)),
    "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
    "f3_total_tickers": int(len(tot_tickers)),
    "f3_pts_tickers": int(len(pts_tickers)),
    "overlap_rows_nhl_total_panel": overlap_tot,
    "overlap_rows_nhl_pts_panel": overlap_pts,
    "target_series": ["KXNHLTOTAL"],
    "maker_claim_allowed": bool(overlap_tot > 0),
    "note": "shadow_sim.parquet has zero KXNHLTOTAL rows; fill-conditional maker simulation cannot be run on the target alt-total panel. Diagnostic on available NHL KXNHLPTS shadow legs only; no maker ROI/EDGE claim.",
}
if len(nhl) > 0:
    st = ms.cell_stats(nhl, "L_bid", "fill_bid", B=300, seed=20261229, include_date=True)
    pt = (st or {}).get("point", {}) or {}
    maker["nhl_pts_fill_diagnostic_bid"] = {
        k: (float(v) if isinstance(v, (int, float, np.number)) and np.isfinite(v) else None)
        for k, v in pt.items()
        if k in ["n", "n_games", "n_dates", "fill_rate", "y_all", "y_fill",
                 "adverse_vs_all", "adverse_vs_unfilled", "realized_minus_ask",
                 "roi_uncond_ceil", "roi_fill_ceil"]
    }
for p in [os.path.join(OUT, "maker_sim.json")]:
    json.dump(maker, open(p, "w"), indent=2, default=str)
print(json.dumps(maker, indent=2, default=str))
