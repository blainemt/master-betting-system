#!/usr/bin/env python3
"""GB-209 Round 2 Gap-Attack GPU Walk-Forward Trainer (Runpod)."""
import json, os, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest
import torch
import torch.nn as nn
import xgboost as xgb
import lightgbm as lgb
from catboost import CatBoostClassifier, Pool

DATA_DIR = Path(os.environ.get("GB209_R2_DATA_DIR", "/workspace/datasets_r2"))
OUT_PATH = Path(os.environ.get("GB209_R2_OUT", "/workspace/gpu_r2_results.json"))
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Device: {DEVICE}, CUDA={torch.cuda.is_available()}", flush=True)


def clip_p(p):
    return np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1.0 - 1e-4)

def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))

def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))

def log_loss(y, p):
    p = clip_p(p)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))

def eval_slice(y, p, base_p, seasons):
    y = np.asarray(y, dtype=np.float64)
    p = clip_p(p)
    base_p = clip_p(base_p)
    conf = np.abs(p - 0.5)
    pred = (p >= 0.5).astype(np.float64)
    hit = (pred == y).astype(np.float64)
    ll = log_loss(y, p)
    base_ll = log_loss(y, base_p)
    out = {
        "n": int(len(y)),
        "ll": round(ll, 5),
        "base_ll": round(base_ll, 5),
        "ll_delta": round(ll - base_ll, 5),
        "acc_all": round(float(hit.mean()), 4),
        "base_acc": round(float(((base_p >= 0.5) == y).mean()), 4),
        "slices": {},
    }
    for cov in [1.0, 0.50, 0.35, 0.20, 0.10, 0.05]:
        k = max(20, int(round(len(y) * cov)))
        if k > len(y):
            continue
        idx = np.argsort(-conf)[:k]
        acc = float(hit[idx].mean())
        b_acc = float(((base_p[idx] >= 0.5) == y[idx]).mean())
        pval = float(binomtest(int(hit[idx].sum()), len(idx), max(0.5, b_acc), alternative="greater").pvalue)
        s_arr = np.asarray(seasons)[idx]
        s_pos, s_tot = 0, 0
        for s in np.unique(s_arr):
            m = (s_arr == s)
            if m.sum() >= 10:
                s_tot += 1
                if hit[idx][m].mean() > ((base_p[idx][m] >= 0.5) == y[idx][m]).mean():
                    s_pos += 1
        out["slices"][f"cov_{int(cov*100)}"] = {
            "n": int(len(idx)),
            "acc": round(acc, 4),
            "base_acc": round(b_acc, 4),
            "lift_pp": round((acc - b_acc) * 100, 2),
            "p_gt_base": round(pval, 6),
            "seasons_beat": f"{s_pos}/{s_tot}",
        }
    return out


class ResMLP(nn.Module):
    def __init__(self, d_in):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d_in, 128), nn.LayerNorm(128), nn.SiLU(), nn.Dropout(0.30),
            nn.Linear(128, 64), nn.LayerNorm(64), nn.SiLU(), nn.Dropout(0.25),
            nn.Linear(64, 1),
        )
        nn.init.zeros_(self.net[-1].weight)
        nn.init.zeros_(self.net[-1].bias)
    def forward(self, x, base_l):
        return base_l + 0.5 * torch.tanh(self.net(x).squeeze(-1))


def fit_mlp_res(X_tr, y_tr, bl_tr, X_va, y_va, bl_va, X_te, bl_te):
    med = np.nanmedian(X_tr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    X_tr_f = np.where(np.isfinite(X_tr), X_tr, med)
    mu = X_tr_f.mean(axis=0)
    sd = np.where(X_tr_f.std(axis=0) > 1e-6, X_tr_f.std(axis=0), 1.0)
    def norm(A):
        return np.clip((np.where(np.isfinite(A), A, med) - mu) / sd, -6.0, 6.0).astype(np.float32)
    Xtr = torch.tensor(norm(X_tr), device=DEVICE)
    ytr = torch.tensor(y_tr.astype(np.float32), device=DEVICE)
    btr = torch.tensor(bl_tr.astype(np.float32), device=DEVICE)
    Xva = torch.tensor(norm(X_va), device=DEVICE)
    yva = torch.tensor(y_va.astype(np.float32), device=DEVICE)
    bva = torch.tensor(bl_va.astype(np.float32), device=DEVICE)
    Xte = torch.tensor(norm(X_te), device=DEVICE)
    bte = torch.tensor(bl_te.astype(np.float32), device=DEVICE)

    torch.manual_seed(42)
    model = ResMLP(Xtr.shape[1]).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=1.5e-3, weight_decay=2e-2)
    loss_fn = nn.BCEWithLogitsLoss()
    best_loss, best_state = 1e9, None
    bs = 256
    for ep in range(40):
        model.train()
        perm = torch.randperm(len(Xtr), device=DEVICE)
        for i in range(0, len(Xtr), bs):
            j = perm[i:i+bs]
            opt.zero_grad()
            loss = loss_fn(model(Xtr[j], btr[j]), ytr[j])
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            vl = float(loss_fn(model(Xva, bva), yva).item())
            if vl < best_loss:
                best_loss = vl
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    if best_state:
        model.load_state_dict({k: v.to(DEVICE) for k, v in best_state.items()})
    model.eval()
    with torch.no_grad():
        return sigmoid(model(Xte, bte).cpu().numpy())


LEAK_COLS = {
    "game_id", "game_date", "season", "home_team", "away_team", "home_team_id", "away_team_id",
    "home_score", "away_score", "actual_total", "actual_margin", "margin", "home_margin",
    "total_pts", "total_runs", "home_win", "home_cover", "over_hit", "result", "total",
    "y_ml_home", "y_spread_home", "y_total_over", "y_ml", "y_spread", "y_total",
    "base_p", "commence_time", "event_id", "home_display_name", "away_display_name",
}


def run_market(df, sport, market, target_col, base_p_col, test_seasons):
    sub = df[df[target_col].notna()].copy()
    if base_p_col in sub.columns:
        sub["base_p"] = sub[base_p_col].fillna(0.5).clip(0.02, 0.98)
    else:
        sub["base_p"] = 0.5
    feat_cols = [
        c for c in sub.columns
        if c not in LEAK_COLS
        and not c.startswith("y_")
        and not c.startswith("actual_")
        and pd.api.types.is_numeric_dtype(sub[c])
    ]
    feat_cols = [c for c in feat_cols if sub[c].notna().mean() > 0.05]

    preds = {"xgb_res": [], "cb_res": [], "lgb_res": [], "mlp_res": []}
    ys, bps, seas = [], [], []
    for ts in test_seasons:
        tr_all = sub[sub["season"] < ts]
        te = sub[sub["season"] == ts]
        if len(tr_all) < 200 or len(te) < 30:
            continue
        tr_all = tr_all.sort_values("game_date")
        cut = int(len(tr_all) * 0.85)
        tr, va = tr_all.iloc[:cut], tr_all.iloc[cut:]
        X_tr, y_tr, bl_tr = tr[feat_cols].to_numpy(dtype=np.float32), tr[target_col].to_numpy(dtype=np.float32), logit(tr["base_p"].to_numpy())
        X_va, y_va, bl_va = va[feat_cols].to_numpy(dtype=np.float32), va[target_col].to_numpy(dtype=np.float32), logit(va["base_p"].to_numpy())
        X_te, y_te, bl_te = te[feat_cols].to_numpy(dtype=np.float32), te[target_col].to_numpy(dtype=np.float32), logit(te["base_p"].to_numpy())

        xm = xgb.XGBClassifier(
            n_estimators=400, max_depth=3, learning_rate=0.02, subsample=0.75, colsample_bytree=0.7,
            reg_lambda=5.0, reg_alpha=1.0, min_child_weight=25, tree_method="hist",
            device="cuda" if torch.cuda.is_available() else "cpu", early_stopping_rounds=30,
            eval_metric="logloss", random_state=42
        )
        xm.fit(X_tr, y_tr, base_margin=bl_tr, eval_set=[(X_va, y_va)], base_margin_eval_set=[bl_va], verbose=False)
        px = xm.predict_proba(X_te, base_margin=bl_te)[:, 1]

        lm = lgb.LGBMClassifier(
            n_estimators=400, max_depth=3, num_leaves=7, learning_rate=0.02, subsample=0.75,
            colsample_bytree=0.7, reg_lambda=5.0, reg_alpha=1.0, min_child_samples=35,
            random_state=42, verbosity=-1
        )
        lm.fit(X_tr, y_tr, init_score=bl_tr, eval_set=[(X_va, y_va)], eval_init_score=[bl_va],
               callbacks=[lgb.early_stopping(30, verbose=False)])
        pl = sigmoid(bl_te + lm.predict(X_te, raw_score=True))

        cm = CatBoostClassifier(
            iterations=400, depth=4, learning_rate=0.025, l2_leaf_reg=8.0,
            loss_function="Logloss", random_seed=42, verbose=0, task_type="CPU"
        )
        cm.fit(Pool(X_tr, y_tr, baseline=bl_tr), eval_set=Pool(X_va, y_va, baseline=bl_va), early_stopping_rounds=30)
        pc = sigmoid(cm.predict(Pool(X_te, baseline=bl_te), prediction_type="RawFormulaVal"))

        pm = fit_mlp_res(X_tr, y_tr, bl_tr, X_va, y_va, bl_va, X_te, bl_te)

        preds["xgb_res"].append(px)
        preds["lgb_res"].append(pl)
        preds["cb_res"].append(pc)
        preds["mlp_res"].append(pm)
        ys.append(y_te)
        bps.append(te["base_p"].to_numpy())
        seas.append(te["season"].to_numpy())

    if not ys:
        return None
    y_all = np.concatenate(ys)
    bp_all = np.concatenate(bps)
    s_all = np.concatenate(seas)
    P = {k: np.concatenate(v) for k, v in preds.items()}
    P["ens_res"] = sigmoid(0.30 * logit(P["xgb_res"]) + 0.30 * logit(P["lgb_res"]) + 0.25 * logit(P["cb_res"]) + 0.15 * logit(P["mlp_res"]))

    res = {"sport": sport, "market": market, "n_features": len(feat_cols), "test_seasons": test_seasons, "models": {}}
    for mname, mp in P.items():
        res["models"][mname] = eval_slice(y_all, mp, bp_all, s_all)

    sides = np.vstack([(P[k] >= 0.5).astype(int) for k in ["xgb_res", "lgb_res", "cb_res", "mlp_res"]])
    agree = (sides.sum(axis=0) == 0) | (sides.sum(axis=0) == 4)
    if agree.sum() >= 30:
        res["models"]["ens_agree"] = eval_slice(y_all[agree], P["ens_res"][agree], bp_all[agree], s_all[agree])
        res["models"]["ens_agree"]["agree_rate"] = round(float(agree.mean()), 4)
    return res


results = []
t0 = time.time()

# 1. MLB R2 (SP-populated 2024-2025 AND full 2024-2026)
mlb = pd.read_parquet(DATA_DIR / "mlb_r2_pit.parquet")
for label, seasons in [("mlb_sp24_25", [2024, 2025]), ("mlb_24_26", [2024, 2025, 2026])]:
    for mkt, tgt, bp in [("ml", "y_ml_home", "p_mkt_ml_home"), ("runline", "y_spread_home", "p_mkt_spread_home"), ("total", "y_total_over", "p_mkt_total_over")]:
        if tgt in mlb.columns:
            r = run_market(mlb, label, mkt, tgt, bp, seasons)
            if r:
                results.append(r)
                em = r["models"]["ens_res"]
                print(f"[{label} {mkt}] n={em['n']} ll={em['ll']} (d={em['ll_delta']:+.5f}) all={em['acc_all']:.3f} @20={em['slices'].get('cov_20',{}).get('acc')} @10={em['slices'].get('cov_10',{}).get('acc')}", flush=True)

# 2. NFL R2 (Extended 8 seasons 2019-2026 + recent 2023-2026)
nfl = pd.read_parquet(DATA_DIR / "nfl_r2_pit.parquet")
for label, seasons in [("nfl_8yr", [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]), ("nfl_4yr", [2023, 2024, 2025, 2026])]:
    for mkt, tgt, bp in [("ml", "y_ml_home", "p_mkt_ml_home"), ("spread", "y_spread_home", "p_mkt_spread_home"), ("total", "y_total_over", "p_mkt_total_over")]:
        if tgt in nfl.columns:
            r = run_market(nfl, label, mkt, tgt, bp, seasons)
            if r:
                results.append(r)
                em = r["models"]["ens_res"]
                ag = r["models"].get("ens_agree", {})
                print(f"[{label} {mkt}] n={em['n']} ll={em['ll']} (d={em['ll_delta']:+.5f}) all={em['acc_all']:.3f} @10={em['slices'].get('cov_10',{}).get('acc')} agree={ag.get('acc_all')} (n={ag.get('n')})", flush=True)

# 3. NBA R2 (Vacated rotation minutes + steam x sharp)
nba = pd.read_parquet(DATA_DIR / "nba_r2_pit.parquet")
for mkt, tgt, bp in [("ml", "y_ml_home", "p_mkt_ml_home"), ("spread", "y_spread_home", "p_mkt_spread_home"), ("total", "y_total_over", "p_mkt_total_over")]:
    if tgt in nba.columns:
        r = run_market(nba, "nba_r2", mkt, tgt, bp, [2024, 2025, 2026, 2027])
        if r:
            results.append(r)
            em = r["models"]["ens_res"]
            print(f"[nba_r2 {mkt}] n={em['n']} ll={em['ll']} (d={em['ll_delta']:+.5f}) all={em['acc_all']:.3f} @20={em['slices'].get('cov_20',{}).get('acc')} @10={em['slices'].get('cov_10',{}).get('acc')}", flush=True)

# 4. NCAAB R2 (Pregame steam + sharp-vs-soft)
ncaab = pd.read_parquet(DATA_DIR / "ncaab_r2_pit.parquet")
for mkt, tgt, bp in [("ml", "y_ml_home", "p_mkt_ml_home"), ("spread", "y_spread_home", "p_mkt_spread_home"), ("total", "y_total_over", "p_mkt_total_over")]:
    if tgt in ncaab.columns:
        r = run_market(ncaab, "ncaab_r2", mkt, tgt, bp, [2025, 2026, 2027])
        if r:
            results.append(r)
            em = r["models"]["ens_res"]
            print(f"[ncaab_r2 {mkt}] n={em['n']} ll={em['ll']} (d={em['ll_delta']:+.5f}) all={em['acc_all']:.3f} @20={em['slices'].get('cov_20',{}).get('acc')} @10={em['slices'].get('cov_10',{}).get('acc')}", flush=True)

OUT_PATH.write_text(json.dumps({"elapsed_s": round(time.time() - t0, 1), "results": results}, indent=2))
print(f"DONE in {time.time() - t0:.1f}s -> {OUT_PATH}", flush=True)
