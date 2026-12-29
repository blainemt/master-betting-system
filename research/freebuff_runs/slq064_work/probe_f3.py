import importlib.util, numpy as np, pandas as pd
from pathlib import Path
HERE = Path("/workspace/master-betting/research/freebuff_runs")
spec = importlib.util.spec_from_file_location("p063", HERE / "slq063_xres035_epistemic_disagreement_kelly_kalshi_combos_dabble_hedge_10_to_1m.py")
P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
f3_pre, f3_sigma_pre, f3_cov, n_excl_f3 = P.build_f3()
f3 = P.pair_f3(f3_pre, f3_pre)
g = f3.groupby("slate_date").agg(n=("ticker","size"), hit_nan=("hit_y", lambda s: int(s.isna().sum())), sig=("sigma_model", lambda s: int(s.notna().sum())), ps=("price_source","first"))
print(g.to_string())
print("hit values", f3["hit_y"].value_counts(dropna=False).to_dict())
print("ask_y==bid? ", float((f3["ask_y"]<=f3["bid_y"]).mean()))
