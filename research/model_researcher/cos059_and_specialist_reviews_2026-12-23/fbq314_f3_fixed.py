#!/usr/bin/env python3
"""FBQ-314 F3 rerun with the X_fwd bug fixed (Xte = X_fwd[idx_te]) and forward market names mapped
to the historical vocabulary. Writes only fbq314_f3_fixed_preds.parquet in this folder."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
FB = Path("/workspace/master-betting/research/freebuff_runs")
sys.path.insert(0, str(FB))
import fbq314_focal_asymmetric_residual_market_logit_conformal_abstain as M

HERE = Path(__file__).resolve().parent
src = (FB / "fbq314_focal_asymmetric_residual_market_logit_conformal_abstain.py").read_text()
old = "    Xfit, Xval, Xcal, Xte = Xmat[fit_idx], Xmat[val_idx], Xmat[cal_idx], Xmat[idx_te]"
assert src.count(old) == 1
src = src.replace(old, "    Xfit, Xval, Xcal = Xmat[fit_idx], Xmat[val_idx], Xmat[cal_idx]\n"
                       "    Xte = (X_FWD_FIXED[idx_te] if forward_test is not None else Xmat[idx_te])")
anchor = "    strategies = []"
assert src.count(anchor) == 1
src = src.replace(anchor, "    PRED_STORE.append(dict(group=group, fold=fold['name'], idx_te=np.asarray(idx_te), yte=yte, fair_te=fair_te,\n"
                          "        ask_te=ask_te, date_te=date_te, gid_te=gid_te,\n"
                          "        raw={k: models[k]['test'] for k in VARIANTS}, va={k: va[k]['p_test'] for k in VARIANTS},\n"
                          "        conf={k: conf_ok[k] for k in VARIANTS}, g70={k: va[k]['gate_q70'] for k in VARIANTS},\n"
                          "        g80={k: va[k]['gate_q80'] for k in VARIANTS}))\n" + anchor)
ns = dict(M.__dict__)
ns["PRED_STORE"] = []
exec(compile(src, "fbq314_patched", "exec"), ns)

X_full, X_common, meta, fcols, sm, mm = ns["load_historical"]()
X_fwd, mf = ns["load_forward"](sm, mm)

f = pd.read_parquet(FB / "fs_parlay_forward_legs.parquet")
f["date"] = f["date"].astype(str).str[:10]
f = f[f["sport"].isin(["NBA", "NHL"])]
f = f[f["hit"].isin([0, 1])]
f = f[f["ask"].between(0.01, 0.995) & f["fair"].between(0.005, 0.995)]
f = f[f["date"] >= "2026-12-01"]
f = f[~f["date"].str[-5:].isin(ns["EXCLUDED_MMDD"])]
f = f.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
assert len(f) == len(mf["y"]) and np.allclose(f["ask"].to_numpy(float), mf["ask"])
MAP = {"NBA": {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"},
       "NHL": {"points": "player_points"}}
fm = [MAP.get(s, {}).get(k, k) for s, k in zip(f["sport"].astype(str), f["market"].astype(str))]
f_mapped = f.copy(); f_mapped["market"] = fm
b = ns["base_features"](f_mapped, sm, mm, fill_unseen=True)
X_mapped = np.column_stack([b[k] for k in ns["BASE_NAMES"]]).astype(np.float32)
print("mapped market codes", np.unique(X_mapped[:, 6], return_counts=True), "unmapped frac", float(np.mean(X_mapped[:, 6] == len(mm))))

out = []
for variant_name, Xf in [("published_bug_hist_rows", None), ("xfwd_as_loaded", X_fwd), ("xfwd_market_mapped", X_mapped)]:
    ns["PRED_STORE"].clear()
    ns["X_FWD_FIXED"] = X_common if Xf is None else Xf
    for group, sl in [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("POOLED", ["NBA", "NHL", "NFL"])]:
        t = time.time()
        ns["run_group_fold"](X_common if Xf is None else X_common, meta, group, sl, dict(name="F3", train=["2023-24", "2024-25", "2025-26"], test="2026-27-Dec"),
                             list(ns["BASE_NAMES"]), reduced=True, forward_test=mf)
        print(variant_name, group, round(time.time() - t, 1), "s", flush=True)
    for P in ns["PRED_STORE"]:
        idx = P["idx_te"]
        df = pd.DataFrame(dict(variant_run=variant_name, group=P["group"], date=P["date_te"], gid=P["gid_te"],
                               y=P["yte"], fair=P["fair_te"], ask=P["ask_te"],
                               sport=mf["sport"][idx], market=f["market"].to_numpy()[idx], side=f["side"].to_numpy()[idx]))
        for k in ns["VARIANTS"]:
            df["raw_" + k] = P["raw"][k]; df["va_" + k] = P["va"][k]
            df["conf_" + k] = P["conf"][k]; df["g70_" + k] = P["g70"][k]; df["g80_" + k] = P["g80"][k]
        out.append(df)
    if Xf is None:
        pass
pd.concat(out, ignore_index=True).to_parquet(HERE / "fbq314_f3_fixed_preds.parquet", index=False)
print("done")
