#!/usr/bin/env python3
"""Strict gate add-on: literal gate (beat B1 close AND Kalshi mid, clustered CI, BH) PLUS
absolute OOS (F2+F3) net EV CI>0 and positive in BOTH F2 and F3 folds (sign stability).
Reads panel_entries + candidate_gate_oos.csv; writes strict_gate.csv + compact JSON."""
import importlib.util, json
import numpy as np, pandas as pd
from pathlib import Path
spec = importlib.util.spec_from_file_location("mfs", "/workspace/master-betting/research/freebuff_runs/maker_fill_simulator.py")
mfs = importlib.util.module_from_spec(spec); spec.loader.exec_module(mfs)
W = Path("/workspace/master-betting/research/freebuff_runs/xres037_work")
E = pd.read_parquet(W / "panel_entries.parquet")
E["fold"] = np.where(E.slate_et <= "2026-12-10", "F1", np.where(E.slate_et <= "2026-12-17", "F2", "F3"))
fee = lambda p: mfs.kalshi_fee_ceil(p, mfs.FEE_MAKER_RATE)
E["fill_B"] = E.fut_min_ask <= E.bid + 1e-9
E["fill_C"] = E.fut_min_ask <= E.bid - 0.01 + 1e-9
E["pnl_B"] = (E.hit - E.bid - fee(E.bid)) * E.fill_B
E["pnl_C"] = (E.hit - E.bid - fee(E.bid)) * E.fill_C
cand = E.model_p.notna() & ((E.model_p - E.mid) >= 0.05)
rng = np.random.default_rng(20261225)
def ci_mean(d, g, B=2000):
    cs, codes = np.unique(g, return_inverse=True)
    S = np.bincount(codes, weights=d, minlength=len(cs)); N = np.bincount(codes, minlength=len(cs)).astype(float)
    idx = rng.integers(0, len(cs), size=(B, len(cs)))
    m = S[idx].sum(1) / np.maximum(N[idx].sum(1), 1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]
g = pd.read_csv(W / "candidate_gate_oos.csv")
rows = []
for _, r in g.iterrows():
    sub = E[(E.sport == r.sport) & (E.market_type == r.market_type) & cand]
    fm = "fill_B" if r.model.startswith("B_") else "fill_C"
    pc = "pnl_B" if r.model.startswith("B_") else "pnl_C"
    s = sub[sub[fm]]
    oos = s[s.fold.isin(["F2", "F3"])]
    ev = {f: (100 * s.loc[s.fold == f, pc].mean() if (s.fold == f).any() else None) for f in ["F1", "F2", "F3"]}
    d = oos[pc].to_numpy(float)
    ci_g = ci_mean(d, oos.gid.astype(str).to_numpy())
    ci_d = ci_mean(d, oos.slate_et.astype(str).to_numpy())
    abs_ok = (100 * d.mean() > 0) and ci_g[0] > 0 and ci_d[0] > 0
    stable = (ev["F2"] or 0) > 0 and (ev["F3"] or 0) > 0
    rows.append(dict(sport=r.sport, market_type=r.market_type, model=r.model, n_oos=int(len(oos)),
                     oos_EV_c=round(100 * d.mean(), 2), oos_ci_gid=[round(100 * x, 2) for x in ci_g],
                     oos_ci_date=[round(100 * x, 2) for x in ci_d], EV_F1_c=ev["F1"], EV_F2_c=ev["F2"], EV_F3_c=ev["F3"],
                     literal_pass=bool(r.passes_both_gate), abs_EV_ci_pos=bool(abs_ok), sign_stable_F2_F3=bool(stable),
                     strict_pass=bool(r.passes_both_gate and abs_ok and stable)))
out = pd.DataFrame(rows)
out.to_csv(W / "strict_gate.csv", index=False)
print(out.round(2).to_string())
print("literal_pass", int(out.literal_pass.sum()), "strict_pass", int(out.strict_pass.sum()), "of", len(out))
