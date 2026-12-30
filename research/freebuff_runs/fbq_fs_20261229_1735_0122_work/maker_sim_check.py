#!/usr/bin/env python3
"""Maker adverse-selection simulator check on fbq404_work/shadow_sim.parquet (CoS-064 guardrail)."""
import importlib.util, json, os
import numpy as np, pandas as pd
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
OUT = os.path.join(HERE, "fbq_fs_20261229_1735_0122_work")
INP = os.path.join(OUT, "inputs")
mspec = importlib.util.spec_from_file_location("mfs", os.path.join(HERE, "fbq732_work", "maker_fill_simulator.py"))
ms = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(ms)
shadow = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
sdf = ms.standardize_shadow_cache(shadow)
sdf["series"] = sdf["series"].astype(str); sdf["ticker"] = sdf["ticker"].astype(str)
nhl = sdf[sdf["sport"].astype(str).str.upper() == "NHL"].copy()
f3 = pd.read_parquet(os.path.join(INP, "f3_panel_merged.parquet"))
f3_tot_tickers = set(f3["ticker"].astype(str))
overlap = int(nhl["ticker"].isin(f3_tot_tickers).sum())
maker = {
    "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "simulator": "research/freebuff_runs/fbq732_work/maker_fill_simulator.py",
    "n_rows_total": int(len(sdf)),
    "n_rows_nhl": int(len(nhl)),
    "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
    "f3_total_tickers": int(len(f3_tot_tickers)),
    "overlap_rows_nhl_total_panel": overlap,
    "target_series": ["KXNHLTOTAL"],
    "maker_claim_allowed": bool(overlap > 0),
    "note": "shadow_sim.parquet has zero KXNHLTOTAL rows; fill-conditional maker simulation cannot be run on the target alt-total panel. Diagnostic on available NHL KXNHLPTS shadow legs only; no maker ROI/EDGE claim.",
}
if len(nhl) > 0:
    st = ms.cell_stats(nhl, "L_bid", "fill_bid", B=300, seed=20261229, include_date=True)
    pt = (st or {}).get("point", {}) or {}
    maker["nhl_pts_fill_diagnostic_bid"] = {k: (float(v) if isinstance(v, (int, float, np.number)) and np.isfinite(v) else None)
      for k, v in pt.items() if k in ["n", "n_games", "n_dates", "fill_rate", "y_all", "y_fill", "adverse_vs_all", "adverse_vs_unfilled", "realized_minus_ask", "roi_uncond_ceil", "roi_fill_ceil"]}
json.dump(maker, open(os.path.join(OUT, "maker_sim.json"), "w"), indent=2, default=str)
json.dump(maker, open(os.path.join(INP, "maker_sim.json"), "w"), indent=2, default=str)
print(json.dumps(maker, indent=2, default=str))
