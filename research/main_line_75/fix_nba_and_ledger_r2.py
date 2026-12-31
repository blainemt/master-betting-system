#!/usr/bin/env python3
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest
import xgboost as xgb
import lightgbm as lgb
from catboost import CatBoostClassifier, Pool

R2_DIR = Path("/workspace/master-betting/research/main_line_75/datasets_r2")
RES_PATH = Path("/workspace/master-betting/research/main_line_75/gpu_r2_results.json")
LEDGER_PATH = Path("/workspace/master-betting/research/main_line_75/multiple_testing_ledger_gb209.jsonl")

def clip_p(p): return np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1.0 - 1e-4)
def logit(p): p = clip_p(p); return np.log(p / (1.0 - p))
def sigmoid(z): return 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))
def log_loss(y, p): p = clip_p(p); return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))

def eval_slice(y, p, base_p, seasons):
    y, p, base_p = np.asarray(y, dtype=np.float64), clip_p(p), clip_p(base_p)
    conf, pred = np.abs(p - 0.5), (p >= 0.5).astype(np.float64)
    hit = (pred == y).astype(np.float64)
    ll, base_ll = log_loss(y, p), log_loss(y, base_p)
    out = {"n": int(len(y)), "ll": round(ll, 5), "base_ll": round(base_ll, 5), "ll_delta": round(ll - base_ll, 5),
           "acc_all": round(float(hit.mean()), 4), "base_acc": round(float(((base_p >= 0.5) == y).mean()), 4), "slices": {}}
    for cov in [1.0, 0.50, 0.35, 0.20, 0.10, 0.05]:
        k = max(20, int(round(len(y) * cov)))
        if k > len(y): continue
        idx = np.argsort(-conf)[:k]
        acc, b_acc = float(hit[idx].mean()), float(((base_p[idx] >= 0.5) == y[idx]).mean())
        pval = float(binomtest(int(hit[idx].sum()), len(idx), max(0.5, b_acc), alternative="greater").pvalue)
        s_arr = np.asarray(seasons)[idx]
        s_pos, s_tot = 0, 0
        for s in np.unique(s_arr):
            m = (s_arr == s)
            if m.sum() >= 10:
                s_tot += 1
                if hit[idx][m].mean() > ((base_p[idx][m] >= 0.5) == y[idx][m]).mean(): s_pos += 1
        out["slices"][f"cov_{int(cov*100)}"] = {"n": int(len(idx)), "acc": round(acc, 4), "base_acc": round(b_acc, 4),
            "lift_pp": round((acc - b_acc) * 100, 2), "p_gt_base": round(pval, 6), "seasons_beat": f"{s_pos}/{s_tot}"}
    return out

LEAK_COLS = {"game_id", "game_date", "season", "home_team", "away_team", "home_team_id", "away_team_id",
    "home_score", "away_score", "actual_total", "actual_margin", "margin", "home_margin",
    "total_pts", "total_runs", "home_win", "home_cover", "over_hit", "result", "total",
    "y_ml_home", "y_spread_home", "y_total_over", "y_ml", "y_spread", "y_total",
    "base_p", "commence_time", "event_id", "home_display_name", "away_display_name"}

def run_market(df, sport, market, target_col, base_p_col, test_seasons):
    sub = df[df[target_col].notna()].copy()
    sub["base_p"] = sub[base_p_col].fillna(0.5).clip(0.02, 0.98) if base_p_col in sub.columns else 0.5
    feat_cols = [c for c in sub.columns if c not in LEAK_COLS and not c.startswith("y_") and not c.startswith("actual_") and pd.api.types.is_numeric_dtype(sub[c]) and sub[c].notna().mean() > 0.05]
    preds = {"xgb_res": [], "cb_res": [], "lgb_res": []}
    ys, bps, seas = [], [], []
    for ts in test_seasons:
        tr_all, te = sub[sub["season"] < ts].sort_values("game_date"), sub[sub["season"] == ts]
        if len(tr_all) < 200 or len(te) < 30: continue
        cut = int(len(tr_all) * 0.85)
        tr, va = tr_all.iloc[:cut], tr_all.iloc[cut:]
        X_tr, y_tr, bl_tr = tr[feat_cols].to_numpy(np.float32), tr[target_col].to_numpy(np.float32), logit(tr["base_p"].to_numpy())
        X_va, y_va, bl_va = va[feat_cols].to_numpy(np.float32), va[target_col].to_numpy(np.float32), logit(va["base_p"].to_numpy())
        X_te, y_te, bl_te = te[feat_cols].to_numpy(np.float32), te[target_col].to_numpy(np.float32), logit(te["base_p"].to_numpy())

        xm = xgb.XGBClassifier(n_estimators=250, max_depth=3, learning_rate=0.025, subsample=0.75, colsample_bytree=0.7,
            reg_lambda=5.0, reg_alpha=1.0, min_child_weight=25, tree_method="hist", n_jobs=2, early_stopping_rounds=25, eval_metric="logloss", random_state=42)
        xm.fit(X_tr, y_tr, base_margin=bl_tr, eval_set=[(X_va, y_va)], base_margin_eval_set=[bl_va], verbose=False)
        px = xm.predict_proba(X_te, base_margin=bl_te)[:, 1]

        lm = lgb.LGBMClassifier(n_estimators=250, max_depth=3, num_leaves=7, learning_rate=0.025, subsample=0.75,
            colsample_bytree=0.7, reg_lambda=5.0, reg_alpha=1.0, min_child_samples=35, n_jobs=2, random_state=42, verbosity=-1)
        lm.fit(X_tr, y_tr, init_score=bl_tr, eval_set=[(X_va, y_va)], eval_init_score=[bl_va], callbacks=[lgb.early_stopping(25, verbose=False)])
        pl = sigmoid(bl_te + lm.predict(X_te, raw_score=True))

        cm = CatBoostClassifier(iterations=250, depth=4, learning_rate=0.03, l2_leaf_reg=8.0, thread_count=2, loss_function="Logloss", random_seed=42, verbose=0)
        cm.fit(Pool(X_tr, y_tr, baseline=bl_tr), eval_set=Pool(X_va, y_va, baseline=bl_va), early_stopping_rounds=25)
        pc = sigmoid(cm.predict(Pool(X_te, baseline=bl_te), prediction_type="RawFormulaVal"))

        preds["xgb_res"].append(px); preds["lgb_res"].append(pl); preds["cb_res"].append(pc)
        ys.append(y_te); bps.append(te["base_p"].to_numpy()); seas.append(te["season"].to_numpy())
    y_all, bp_all, s_all = np.concatenate(ys), np.concatenate(bps), np.concatenate(seas)
    P = {k: np.concatenate(v) for k, v in preds.items()}
    P["ens_res"] = sigmoid(0.35 * logit(P["xgb_res"]) + 0.35 * logit(P["lgb_res"]) + 0.30 * logit(P["cb_res"]))
    res = {"sport": sport, "market": market, "n_features": len(feat_cols), "test_seasons": test_seasons, "models": {}}
    for mname, mp in P.items(): res["models"][mname] = eval_slice(y_all, mp, bp_all, s_all)
    sides = np.vstack([(P[k] >= 0.5).astype(int) for k in ["xgb_res", "lgb_res", "cb_res"]])
    agree = (sides.sum(axis=0) == 0) | (sides.sum(axis=0) == 3)
    if agree.sum() >= 30:
        res["models"]["ens_agree"] = eval_slice(y_all[agree], P["ens_res"][agree], bp_all[agree], s_all[agree])
        res["models"]["ens_agree"]["agree_rate"] = round(float(agree.mean()), 4)
    return res

nba = pd.read_parquet(R2_DIR / "nba_r2_pit.parquet")
leaked_cols = [c for c in ["h_vacated_min", "a_vacated_min", "h_active_exp_min", "a_active_exp_min", "vacated_min_diff", "vacated_min_sum"] if c in nba.columns]
if leaked_cols:
    nba = nba.drop(columns=leaked_cols)
    nba.to_parquet(R2_DIR / "nba_r2_pit.parquet", index=False)

clean_nba_results = []
for mkt, tgt, bp in [("ml", "y_ml_home", "p_mkt_ml_home"), ("spread", "y_spread_home", "p_mkt_spread_home"), ("total", "y_total_over", "p_mkt_total_over")]:
    r = run_market(nba, "nba_r2", mkt, tgt, bp, [2024, 2025, 2026, 2027])
    clean_nba_results.append(r)
    em = r["models"]["ens_res"]
    print(f"[nba_r2 CLEAN {mkt}] n={em['n']} ll={em['ll']} (d={em['ll_delta']:+.5f}) all={em['acc_all']:.3f} @20={em['slices'].get('cov_20',{}).get('acc')} @10={em['slices'].get('cov_10',{}).get('acc')}", flush=True)

data = json.loads(RES_PATH.read_text())
data["results"] = [r for r in data["results"] if r["sport"] != "nba_r2"] + clean_nba_results
RES_PATH.write_text(json.dumps(data, indent=2))

new_rows = []
for r in data["results"]:
    for mname, md in r["models"].items():
        for sk, sd in md.get("slices", {}).items():
            new_rows.append({
                "round": "r2_gap_attack", "sport": r["sport"], "market": r["market"], "model": mname,
                "slice": sk, "n": sd["n"], "acc": sd["acc"], "base_acc": sd["base_acc"],
                "lift_pp": sd["lift_pp"], "ll": md["ll"], "ll_delta": md["ll_delta"],
                "p_value": sd["p_gt_base"], "seasons_beat": sd["seasons_beat"],
            })

pvals = np.array([row["p_value"] for row in new_rows], dtype=float)
m = len(pvals)
order = np.argsort(pvals)
ranked = pvals[order]
q_ranked = np.clip(np.minimum.accumulate((ranked * m / np.arange(1, m + 1))[::-1])[::-1], 0.0, 1.0)
qvals = np.empty(m); qvals[order] = q_ranked
for row, q in zip(new_rows, qvals): row["bh_q"] = round(float(q), 6)

with LEDGER_PATH.open("a") as f:
    for row in new_rows: f.write(json.dumps(row) + "\n")

total_lines = sum(1 for _ in LEDGER_PATH.open())
sig = [r for r in new_rows if r["bh_q"] < 0.05 and r["lift_pp"] > 0]
print(f"Appended {len(new_rows)} R2 rows to ledger (total={total_lines}). BH-FDR q<0.05 positive-lift rows: {len(sig)}")
for s in sorted(sig, key=lambda x: -x["acc"])[:12]:
    print(f"  {s['sport']} {s['market']} {s['model']} {s['slice']}: acc={s['acc']:.4f} (lift={s['lift_pp']:+.2f}pp, n={s['n']}, q={s['bh_q']:.5f}, seasons={s['seasons_beat']})")
