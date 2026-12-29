"""SLQ-064 step 0: reuse SLQ-063's verified panel builders (read-only inputs) and cache small parquet panels."""
import importlib.util, json, time, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path("/workspace/master-betting/research/freebuff_runs")
spec = importlib.util.spec_from_file_location("p063", HERE / "slq063_xres035_epistemic_disagreement_kelly_kalshi_combos_dabble_hedge_10_to_1m.py")
P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
W = HERE / "slq064_work"
t0 = time.time()
oos, hist_audit, n_excl_hist = P.build_historical()
f3_pre, f3_sigma_pre, f3_cov, n_excl_f3 = P.build_f3()
f3 = P.pair_f3(f3_pre, f3_pre)
f3_sigma = P.pair_f3(f3_pre, f3_sigma_pre)
f3_sigma = f3_sigma[np.isfinite(f3_sigma["sigma_model"].astype(float))].copy()
cut_info = P.derive_h29_cut()
pay = json.loads((P.ROOT / "data/dabble_payouts.json").read_text())
keep = ["date","season","sport","fold","gid","price_source","ask_y","fair_y","ask_n","p_meta","sigma_model","hit_y","market"]
def sl(d):
    cols = [c for c in keep if c in d.columns]
    return d[cols].copy()
oos_s = sl(oos); oos_s.to_parquet(W/"hist_oos.parquet", index=False)
print("oos cols", list(oos.columns)[:60])
print("oos rows", len(oos), "dates", oos["date"].nunique(), "n_excl_hist", n_excl_hist)
print("price_source", oos["price_source"].value_counts().to_dict())
print("season", oos["season"].value_counts().to_dict() if "season" in oos else "no season col")
print("fold", oos["fold"].value_counts().to_dict() if "fold" in oos else "no fold col")
print("f3 cov", {k: f3_cov.get(k) for k in ["et_dates","date_min","date_max","n_legs_final","n_legs_sigma_panel","sigma_panel_dates","n_excl_nov2829"]})
print("f3 rows", len(f3), "f3_sigma rows", len(f3_sigma), "f3 dates", f3["slate_date"].nunique(), "sigma dates", f3_sigma["slate_date"].nunique())
print("f3 cols", list(f3.columns))
print("cut", {k: v for k, v in cut_info.items() if k != "crosscheck"})
print("gate thr", {k: v for k, v in hist_audit.items()} if False else {s: a.get("train_sigma_q25") for s, a in hist_audit.items()})
print("elapsed", round(time.time()-t0,1))
