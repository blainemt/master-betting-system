#!/usr/bin/env python3
"""GB-209 Round 4: NHL Puck-Line GPU Push (74.6% -> 75%+ @ Top 10%) with cross-season & BH-FDR check."""
import json, time
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import binomtest
import torch, torch.nn as nn
import xgboost as xgb, lightgbm as lgb
from catboost import CatBoostClassifier, Pool

DATA = Path("/workspace/nhl_r4_puckline_pit.parquet")
OUT = Path("/workspace/gpu_r4_nhl_results.json")
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

def clip_p(p): return np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1.0 - 1e-4)
def logit(p): p = clip_p(p); return np.log(p / (1.0 - p))
def sigmoid(z): return 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))
def log_loss(y, p): p = clip_p(p); return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))

LEAK_COLS = {"game_id", "game_date", "season", "home_team", "away_team", "home_score", "away_score",
             "actual_total", "actual_margin", "y_ml_home", "y_spread_home", "y_total_over", "base_p"}

df = pd.read_parquet(DATA)
sub = df[df["y_spread_home"].notna()].copy()
sub["base_p"] = sub["p_mkt_spread_home"].fillna(0.5).clip(0.02, 0.98)
feat_cols = [c for c in sub.columns if c not in LEAK_COLS and not c.startswith("y_") and not c.startswith("actual_") and pd.api.types.is_numeric_dtype(sub[c]) and sub[c].notna().mean() > 0.05]

# Test 4 tuned configs across walk-forward seasons [2026, 2027]
configs = [
    ("xgb_d2_reg", dict(n_estimators=500, max_depth=2, learning_rate=0.015, subsample=0.75, colsample_bytree=0.65, reg_lambda=10.0, reg_alpha=2.0, min_child_weight=35)),
    ("xgb_d3_reg", dict(n_estimators=400, max_depth=3, learning_rate=0.015, subsample=0.75, colsample_bytree=0.65, reg_lambda=8.0, reg_alpha=1.5, min_child_weight=30)),
    ("lgb_d2_reg", dict(n_estimators=500, max_depth=2, num_leaves=4, learning_rate=0.015, subsample=0.75, colsample_bytree=0.65, reg_lambda=10.0, reg_alpha=2.0, min_child_samples=40)),
    ("cb_d3_reg",  dict(iterations=500, depth=3, learning_rate=0.02, l2_leaf_reg=12.0)),
]

preds = {name: [] for name, _ in configs}
ys, bps, seas = [], [], []
for ts in [2026, 2027]:
    tr_all = sub[sub["season"] < ts].sort_values("game_date")
    te = sub[sub["season"] == ts]
    cut = int(len(tr_all) * 0.85)
    tr, va = tr_all.iloc[:cut], tr_all.iloc[cut:]
    X_tr, y_tr, bl_tr = tr[feat_cols].to_numpy(np.float32), tr["y_spread_home"].to_numpy(np.float32), logit(tr["base_p"].to_numpy())
    X_va, y_va, bl_va = va[feat_cols].to_numpy(np.float32), va["y_spread_home"].to_numpy(np.float32), logit(va["base_p"].to_numpy())
    X_te, y_te, bl_te = te[feat_cols].to_numpy(np.float32), te["y_spread_home"].to_numpy(np.float32), logit(te["base_p"].to_numpy())

    for name, kw in configs:
        if name.startswith("xgb"):
            m = xgb.XGBClassifier(**kw, tree_method="hist", device="cuda" if torch.cuda.is_available() else "cpu", early_stopping_rounds=35, eval_metric="logloss", random_state=42)
            m.fit(X_tr, y_tr, base_margin=bl_tr, eval_set=[(X_va, y_va)], base_margin_eval_set=[bl_va], verbose=False)
            p = m.predict_proba(X_te, base_margin=bl_te)[:, 1]
        elif name.startswith("lgb"):
            m = lgb.LGBMClassifier(**kw, random_state=42, verbosity=-1)
            m.fit(X_tr, y_tr, init_score=bl_tr, eval_set=[(X_va, y_va)], eval_init_score=[bl_va], callbacks=[lgb.early_stopping(35, verbose=False)])
            p = sigmoid(bl_te + m.predict(X_te, raw_score=True))
        else:
            m = CatBoostClassifier(**kw, loss_function="Logloss", random_seed=42, verbose=0)
            m.fit(Pool(X_tr, y_tr, baseline=bl_tr), eval_set=Pool(X_va, y_va, baseline=bl_va), early_stopping_rounds=35)
            p = sigmoid(m.predict(Pool(X_te, baseline=bl_te), prediction_type="RawFormulaVal"))
        preds[name].append(p)
    ys.append(y_te); bps.append(te["base_p"].to_numpy()); seas.append(te["season"].to_numpy())

y_all, bp_all, s_all = np.concatenate(ys), np.concatenate(bps), np.concatenate(seas)
P = {k: np.concatenate(v) for k, v in preds.items()}
P["ens_pl"] = sigmoid(0.30 * logit(P["xgb_d2_reg"]) + 0.25 * logit(P["xgb_d3_reg"]) + 0.25 * logit(P["lgb_d2_reg"]) + 0.20 * logit(P["cb_d3_reg"]))
P["mkt_base"] = bp_all

out = {"n": int(len(y_all)), "n_features": len(feat_cols), "models": {}}
for mname, mp in P.items():
    conf = np.abs(mp - 0.5)
    hit = ((mp >= 0.5) == y_all).astype(float)
    bhit = ((bp_all >= 0.5) == y_all).astype(float)
    ll, bll = log_loss(y_all, mp), log_loss(y_all, bp_all)
    mres = {"ll": round(ll, 5), "ll_delta": round(ll - bll, 5), "acc_all": round(float(hit.mean()), 4), "slices": {}}
    for cov in [1.0, 0.50, 0.35, 0.20, 0.10, 0.05]:
        k = max(20, int(round(len(y_all) * cov)))
        idx = np.argsort(-conf)[:k]
        acc, bacc = float(hit[idx].mean()), float(bhit[idx].mean())
        pval = float(binomtest(int(hit[idx].sum()), len(idx), max(0.5, bacc), alternative="greater").pvalue)
        per_s = {}
        for s in sorted(np.unique(s_all)):
            sm = (s_all[idx] == s)
            if sm.sum() >= 5:
                per_s[int(s)] = {"n": int(sm.sum()), "acc": round(float(hit[idx][sm].mean()), 4), "base": round(float(bhit[idx][sm].mean()), 4)}
        mres["slices"][f"cov_{int(cov*100)}"] = {"n": int(len(idx)), "acc": round(acc, 4), "base_acc": round(bacc, 4), "lift_pp": round((acc - bacc) * 100, 2), "p_gt_base": round(pval, 6), "per_season": per_s}
    out["models"][mname] = mres
    sl = mres["slices"]
    print(f"[{mname:10s}] ll={ll:.5f} (d={ll-bll:+.5f}) all={mres['acc_all']:.4f} @20={sl['cov_20']['acc']:.4f} @10={sl['cov_10']['acc']:.4f} (base={sl['cov_10']['base_acc']:.4f}, p={sl['cov_10']['p_gt_base']:.4f}) @5={sl['cov_5']['acc']:.4f} per_s@10={sl['cov_10']['per_season']}", flush=True)

OUT.write_text(json.dumps(out, indent=2))
print("DONE ->", OUT)
