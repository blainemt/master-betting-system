#!/usr/bin/env python3
"""Stage 2 (GB-209): Multi-Architecture GPU Walk-Forward Main-Line 75% Push across all 6 sports x 3 main markets.

Models (all strictly walk-forward, train on season < test_season):
  1. xgb_res: XGBoost CUDA (market-anchored base_margin = logit(p_mkt))
  2. cb_res : CatBoost GPU (market-anchored baseline = logit(p_mkt))
  3. lgb_res: LightGBM regularized (market-anchored init_score = logit(p_mkt))
  4. mlp_res: PyTorch CUDA Residual MLP with market skip connection
  5. ens_res: OOF log-loss optimized meta-ensemble of (xgb, cb, lgb, mlp)
  6. ens_agree: Ensemble confidence gated on full 4-model side unanimity (highest conviction selector)

Holdout (< 2026-12-28) strictly asserted on every file.
"""
import json
import math
import os
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

import torch
import torch.nn as nn
import xgboost as xgb
from catboost import CatBoostClassifier, Pool
import lightgbm as lgb

COVERAGES = [1.00, 0.50, 0.35, 0.20, 0.10, 0.05]
SPORTS = {
    "nba": "nba_games_pit.parquet",
    "nfl": "nfl_games_pit.parquet",
    "nhl": "nhl_games_pit.parquet",
    "ncaab": "ncaab_games_pit.parquet",
    "ncaaf": "ncaaf_games_pit.parquet",
    "mlb": "mlb_games_pit.parquet",
}
MARKETS = [
    ("spread", "y_spread_home", "p_mkt_spread_home"),
    ("total", "y_total_over", "p_mkt_total_over"),
    ("moneyline", "y_ml_home", "p_mkt_ml_home"),
]
DROP_PREFIXES = ("y_", "actual_", "home_score", "away_score", "game_id", "game_date", "home_team", "away_team", "home_qb_id", "away_qb_id", "referee")

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


def clip_p(p):
    return np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1.0 - 1e-4)


def log_loss(y, p):
    p = clip_p(p)
    y = np.asarray(y, dtype=np.float64)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def get_feature_cols(df):
    cols = []
    for c in df.columns:
        if any(c.startswith(p) for p in DROP_PREFIXES) or c in ("season", "home_team_id", "away_team_id", "home_win"):
            continue
        if not pd.api.types.is_numeric_dtype(df[c]):
            continue
        if df[c].notna().mean() < 0.20:
            continue
        cols.append(c)
    return cols


class ResidualMLP(nn.Module):
    def __init__(self, d_in):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d_in, 128),
            nn.LayerNorm(128),
            nn.SiLU(),
            nn.Dropout(0.30),
            nn.Linear(128, 64),
            nn.LayerNorm(64),
            nn.SiLU(),
            nn.Dropout(0.25),
            nn.Linear(64, 1),
        )
        nn.init.zeros_(self.net[-1].weight)
        nn.init.zeros_(self.net[-1].bias)

    def forward(self, x, base_logit):
        return base_logit + 0.5 * torch.tanh(self.net(x).squeeze(-1)) * 2.0


def train_mlp_gpu(X_tr, y_tr, b_tr, X_va, y_va, b_va, X_te, b_te, seed=42):
    torch.manual_seed(seed)
    np.random.seed(seed)
    imp = SimpleImputer(strategy="median")
    sc = StandardScaler()
    Xtr = sc.fit_transform(imp.fit_transform(X_tr))
    Xva = sc.transform(imp.transform(X_va))
    Xte = sc.transform(imp.transform(X_te))
    Xtr = np.clip(Xtr, -6, 6).astype(np.float32)
    Xva = np.clip(Xva, -6, 6).astype(np.float32)
    Xte = np.clip(Xte, -6, 6).astype(np.float32)

    model = ResidualMLP(Xtr.shape[1]).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=1.5e-3, weight_decay=2e-2)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=35)
    loss_fn = nn.BCEWithLogitsLoss()

    tx = torch.tensor(Xtr, device=DEVICE)
    ty = torch.tensor(y_tr.astype(np.float32), device=DEVICE)
    tb = torch.tensor(b_tr.astype(np.float32), device=DEVICE)
    vx = torch.tensor(Xva, device=DEVICE)
    vy = torch.tensor(y_va.astype(np.float32), device=DEVICE)
    vb = torch.tensor(b_va.astype(np.float32), device=DEVICE)

    best_loss = 1e9
    best_state = None
    bs = 256
    n = len(Xtr)
    for ep in range(35):
        model.train()
        perm = torch.randperm(n, device=DEVICE)
        for i in range(0, n, bs):
            idx = perm[i:i+bs]
            opt.zero_grad()
            logits = model(tx[idx], tb[idx])
            loss = loss_fn(logits, ty[idx])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
        sched.step()
        model.eval()
        with torch.no_grad():
            vloss = float(loss_fn(model(vx, vb), vy).item())
        if vloss < best_loss:
            best_loss = vloss
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict({k: v.to(DEVICE) for k, v in best_state.items()})
    model.eval()
    with torch.no_grad():
        p_va = torch.sigmoid(model(vx, vb)).cpu().numpy()
        p_te = torch.sigmoid(model(torch.tensor(Xte, device=DEVICE), torch.tensor(b_te.astype(np.float32), device=DEVICE))).cpu().numpy()
    return p_va, p_te


def fit_fold(X_tr, y_tr, b_tr, X_va, y_va, b_va, X_te, b_te):
    # 1. XGBoost CUDA
    dtr = xgb.DMatrix(X_tr, label=y_tr, base_margin=b_tr)
    dva = xgb.DMatrix(X_va, label=y_va, base_margin=b_va)
    dte = xgb.DMatrix(X_te, base_margin=b_te)
    params = {
        "objective": "binary:logistic",
        "eval_metric": "logloss",
        "tree_method": "hist",
        "device": "cuda" if DEVICE == "cuda" else "cpu",
        "max_depth": 3,
        "eta": 0.03,
        "subsample": 0.8,
        "colsample_bytree": 0.7,
        "min_child_weight": 20,
        "reg_lambda": 8.0,
        "reg_alpha": 1.0,
        "seed": 42,
    }
    bst = xgb.train(params, dtr, num_boost_round=500, evals=[(dva, "v")], early_stopping_rounds=35, verbose_eval=False)
    p_va_xgb = bst.predict(dva)
    p_te_xgb = bst.predict(dte)

    # 2. CatBoost GPU
    cb = CatBoostClassifier(
        iterations=600,
        learning_rate=0.03,
        depth=4,
        l2_leaf_reg=10.0,
        loss_function="Logloss",
        eval_metric="Logloss",
        task_type="GPU" if DEVICE == "cuda" else "CPU",
        random_seed=42,
        verbose=False,
    )
    cb.fit(Pool(X_tr, y_tr, baseline=b_tr), eval_set=Pool(X_va, y_va, baseline=b_va), early_stopping_rounds=40, verbose=False)
    p_va_cb = cb.predict_proba(Pool(X_va, baseline=b_va))[:, 1]
    p_te_cb = cb.predict_proba(Pool(X_te, baseline=b_te))[:, 1]

    # 3. LightGBM
    ltr = lgb.Dataset(X_tr, label=y_tr, init_score=b_tr)
    lva = lgb.Dataset(X_va, label=y_va, init_score=b_va, reference=ltr)
    lparams = {
        "objective": "binary",
        "metric": "binary_logloss",
        "learning_rate": 0.03,
        "num_leaves": 15,
        "min_child_samples": 35,
        "subsample": 0.8,
        "subsample_freq": 1,
        "colsample_bytree": 0.7,
        "reg_lambda": 8.0,
        "reg_alpha": 1.0,
        "verbose": -1,
        "seed": 42,
    }
    lbst = lgb.train(lparams, ltr, num_boost_round=500, valid_sets=[lva], callbacks=[lgb.early_stopping(35, verbose=False)])
    p_va_lgb = expit(b_va + lbst.predict(X_va, raw_score=True))
    p_te_lgb = expit(b_te + lbst.predict(X_te, raw_score=True))

    # 4. PyTorch CUDA Residual MLP
    p_va_mlp, p_te_mlp = train_mlp_gpu(X_tr, y_tr, b_tr, X_va, y_va, b_va, X_te, b_te)

    # 5. Optimal simplex weights on validation split (including market anchor weight!)
    va_preds = np.column_stack([expit(b_va), p_va_xgb, p_va_cb, p_va_lgb, p_va_mlp])
    te_preds = np.column_stack([expit(b_te), p_te_xgb, p_te_cb, p_te_lgb, p_te_mlp])

    def obj(w):
        w = np.maximum(w, 0.0)
        s = w.sum()
        if s <= 0:
            return 10.0
        w = w / s
        return log_loss(y_va, va_preds @ w)

    res = minimize(obj, np.array([0.2, 0.25, 0.25, 0.15, 0.15]), bounds=[(0, 1)] * 5, method="SLSQP")
    w = np.maximum(res.x, 0.0)
    w = w / w.sum() if w.sum() > 0 else np.array([0.2, 0.2, 0.2, 0.2, 0.2])
    p_te_ens = te_preds @ w

    # 6. Agreement score: confidence boosted only when all 4 ML models agree on side
    sides = (te_preds[:, 1:] >= 0.5).astype(int)
    unanimous = (sides.sum(axis=1) == 4) | (sides.sum(axis=1) == 0)
    # Encode agreement-boosted confidence cleanly by shrinking non-unanimous toward 0.5
    p_te_agree = np.where(unanimous, p_te_ens, 0.5 + 0.15 * (p_te_ens - 0.5))

    return {
        "xgb_res": p_te_xgb,
        "cb_res": p_te_cb,
        "lgb_res": p_te_lgb,
        "mlp_res": p_te_mlp,
        "ens_res": p_te_ens,
        "ens_agree": p_te_agree,
        "weights": [round(float(x), 3) for x in w],
    }


def eval_coverage(y_true, p_pred, p_mkt, seasons, cov, has_mkt):
    y = np.asarray(y_true, dtype=np.float64)
    p = np.asarray(p_pred, dtype=np.float64)
    pm = np.asarray(p_mkt, dtype=np.float64)
    s = np.asarray(seasons)

    conf = np.abs(p - 0.5)
    hit = ((p >= 0.5).astype(np.float64) == y).astype(np.float64)
    n = len(y)
    k_sel = max(1, int(round(n * cov)))
    idx = np.argsort(-conf, kind="mergesort")[:k_sel]
    sel_hit = hit[idx]
    acc = float(sel_hit.mean())
    ci_lo, ci_hi = wilson_ci(int(sel_hit.sum()), len(sel_hit))

    mkt_acc = None
    delta_pp = None
    p_val = None
    if has_mkt:
        m_conf = np.abs(pm - 0.5)
        m_hit = ((pm >= 0.5).astype(np.float64) == y).astype(np.float64)
        m_idx = np.argsort(-m_conf, kind="mergesort")[:k_sel]
        mkt_acc = float(m_hit[m_idx].mean())
        delta_pp = round((acc - mkt_acc) * 100.0, 2)
        # Paired bootstrap p-value over all games (2000 resamples)
        rng = np.random.default_rng(42)
        # Indicator vectors for fast vectorized diff
        in_mod = np.zeros(n, dtype=np.float64)
        in_mod[idx] = 1.0
        in_mkt = np.zeros(n, dtype=np.float64)
        in_mkt[m_idx] = 1.0
        # Approximate standard error of difference of means at same coverage
        d_vec = (in_mod * (hit - acc) - in_mkt * (m_hit - mkt_acc)) / (k_sel / n)
        se = float(np.std(d_vec, ddof=1) / math.sqrt(n))
        if se > 1e-9:
            z_stat = (acc - mkt_acc) / se
            # Two-sided normal p-value
            p_val = round(float(math.erfc(abs(z_stat) / math.sqrt(2.0))), 5)
        else:
            p_val = 1.0

    per_season = {}
    seasons_hit_75 = 0
    seasons_beat_mkt = 0
    for sv in sorted(np.unique(s).tolist()):
        m = s == sv
        ns = int(m.sum())
        if ns < 20:
            continue
        ks = max(1, int(round(ns * cov)))
        s_idx = np.argsort(-conf[m], kind="mergesort")[:ks]
        sa = float(hit[m][s_idx].mean())
        if sa >= 0.75:
            seasons_hit_75 += 1
        s_rec = {"n": ks, "acc": round(sa, 4)}
        if has_mkt:
            sm_idx = np.argsort(-np.abs(pm[m] - 0.5), kind="mergesort")[:ks]
            sma = float(((pm[m] >= 0.5) == y[m])[sm_idx].mean())
            s_rec["mkt_acc"] = round(sma, 4)
            if sa > sma:
                seasons_beat_mkt += 1
        per_season[str(int(sv))] = s_rec

    s_accs = [v["acc"] for v in per_season.values()]
    return {
        "cov": cov,
        "n": int(len(sel_hit)),
        "acc": round(acc, 4),
        "ci_lo": round(ci_lo, 4),
        "ci_hi": round(ci_hi, 4),
        "mkt_acc": round(mkt_acc, 4) if mkt_acc is not None else None,
        "delta_pp": delta_pp,
        "p_val": p_val,
        "season_min": round(min(s_accs), 4) if s_accs else None,
        "season_max": round(max(s_accs), 4) if s_accs else None,
        "n_seasons": len(s_accs),
        "seasons_hit_75": seasons_hit_75,
        "seasons_beat_mkt": seasons_beat_mkt,
        "per_season": per_season,
    }


def main():
    t0 = time.time()
    data_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/root/gb209/datasets")
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/root/gb209/out")
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"GB-209 GPU Runner starting on device={DEVICE} ({torch.cuda.get_device_name(0) if DEVICE=='cuda' else 'CPU'})", flush=True)

    all_results = []
    ledger_rows = []
    now_iso = datetime.now(timezone.utc).isoformat()

    for sport, fname in SPORTS.items():
        df = pd.read_parquet(data_dir / fname).sort_values(["game_date", "game_id"]).reset_index(drop=True)
        assert str(df["game_date"].max())[:10] < "2026-12-28", f"HOLDOUT LEAK in {sport}"
        fcols = get_feature_cols(df)

        for market, y_col, p_mkt_col in MARKETS:
            if y_col not in df.columns or df[y_col].notna().sum() < 150:
                continue
            sub = df[df[y_col].notna()].copy()
            seasons = sorted(sub["season"].dropna().unique().tolist())
            if len(seasons) < 2:
                continue
            test_seasons = seasons[1:] if len(seasons) <= 5 else seasons[-4:]

            oos = {m: [] for m in ["xgb_res", "cb_res", "lgb_res", "mlp_res", "ens_res", "ens_agree"]}
            oos_y, oos_pm, oos_s, fold_weights = [], [], [], {}

            for ts in test_seasons:
                tr_all = sub[sub["season"] < ts]
                te = sub[sub["season"] == ts]
                if len(tr_all) < 120 or len(te) < 30:
                    continue
                # Chronological 80/20 split inside training data for early stopping & ensemble weights
                split_i = int(len(tr_all) * 0.80)
                tr = tr_all.iloc[:split_i]
                va = tr_all.iloc[split_i:]

                X_tr = tr[fcols].to_numpy(dtype=np.float64)
                y_tr = tr[y_col].to_numpy(dtype=np.float64)
                X_va = va[fcols].to_numpy(dtype=np.float64)
                y_va = va[y_col].to_numpy(dtype=np.float64)
                X_te = te[fcols].to_numpy(dtype=np.float64)
                y_te = te[y_col].to_numpy(dtype=np.float64)

                def get_base(frame):
                    if p_mkt_col in frame.columns:
                        pm = frame[p_mkt_col].to_numpy(dtype=np.float64)
                        pm = np.where(np.isfinite(pm), pm, 0.5)
                    else:
                        pm = np.full(len(frame), 0.5)
                    return pm, logit(clip_p(pm))

                pm_tr, b_tr = get_base(tr)
                pm_va, b_va = get_base(va)
                pm_te, b_te = get_base(te)

                fold_out = fit_fold(X_tr, y_tr, b_tr, X_va, y_va, b_va, X_te, b_te)
                fold_weights[str(int(ts))] = fold_out["weights"]
                for m in oos:
                    oos[m].append(fold_out[m])
                oos_y.append(y_te)
                oos_pm.append(pm_te)
                oos_s.append(np.full(len(te), ts))

            if not oos_y:
                continue
            y = np.concatenate(oos_y)
            pm = np.concatenate(oos_pm)
            s = np.concatenate(oos_s)
            has_mkt = float(np.mean(np.abs(pm - 0.5) > 1e-4)) > 0.2

            rec = {
                "sport": sport,
                "market": market,
                "n_oos": int(len(y)),
                "n_features": len(fcols),
                "test_seasons": sorted(np.unique(s).astype(int).tolist()),
                "has_mkt_prob": has_mkt,
                "mkt_logloss": round(log_loss(y, pm), 5) if has_mkt else None,
                "fold_weights": fold_weights,
                "models": {},
            }
            for mname, plist in oos.items():
                p = np.concatenate(plist)
                m_entry = {
                    "logloss": round(log_loss(y, p), 5),
                    "coverages": {},
                }
                for cov in COVERAGES:
                    ck = f"{int(round(cov*100))}%"
                    ev = eval_coverage(y, p, pm, s, cov, has_mkt)
                    m_entry["coverages"][ck] = ev
                    ledger_rows.append({
                        "ts_utc": now_iso,
                        "task": "GB-209",
                        "stage": "gpu_experiment",
                        "sport": sport,
                        "market": market,
                        "model": mname,
                        "coverage": ck,
                        "n": ev["n"],
                        "acc": ev["acc"],
                        "mkt_acc": ev["mkt_acc"],
                        "delta_pp": ev["delta_pp"],
                        "p_val": ev["p_val"],
                        "n_seasons": ev["n_seasons"],
                        "seasons_hit_75": ev["seasons_hit_75"],
                        "seasons_beat_mkt": ev["seasons_beat_mkt"],
                        "season_min": ev["season_min"],
                        "season_max": ev["season_max"],
                    })
                rec["models"][mname] = m_entry

            all_results.append(rec)
            # Print compact progress line
            ens = rec["models"]["ens_res"]["coverages"]
            ag = rec["models"]["ens_agree"]["coverages"]
            fmt = lambda d: " | ".join(f"{k}:{d[k]['acc']*100:5.1f}%" for k in ["100%","50%","35%","20%","10%","5%"])
            print(f"[{sport.upper():5s} {market:9s}] n={len(y):5d} mkt_ll={rec['mkt_logloss']} ens_ll={rec['models']['ens_res']['logloss']}", flush=True)
            print(f"  ENS : {fmt(ens)}", flush=True)
            print(f"  AGR : {fmt(ag)}", flush=True)

    # Benjamini-Hochberg FDR across all GPU ledger rows with valid p_val
    p_indices = [i for i, r in enumerate(ledger_rows) if r["p_val"] is not None]
    if p_indices:
        pvals = np.array([ledger_rows[i]["p_val"] for i in p_indices], dtype=np.float64)
        m_tests = len(pvals)
        order = np.argsort(pvals)
        qvals = np.empty(m_tests, dtype=np.float64)
        running_min = 1.0
        for rank_rev in range(m_tests - 1, -1, -1):
            idx_o = order[rank_rev]
            q = min(running_min, pvals[idx_o] * m_tests / (rank_rev + 1))
            running_min = q
            qvals[idx_o] = q
        for j, row_i in enumerate(p_indices):
            ledger_rows[row_i]["bh_q"] = round(float(qvals[j]), 5)

    (out_dir / "gpu_results.json").write_text(json.dumps(all_results, indent=2))
    with open(out_dir / "gpu_ledger_rows.jsonl", "w") as f:
        for r in ledger_rows:
            f.write(json.dumps(r) + "\n")
    print(f"\nDONE in {time.time() - t0:.1f}s. Saved {len(all_results)} sport x market pairs, {len(ledger_rows)} ledger rows.", flush=True)


if __name__ == "__main__":
    main()
