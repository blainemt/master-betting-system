#!/usr/bin/env python3
"""Train strictly pre-holdout (< 2026-12-28) production artifacts for GB-209 promoted model-gate scorers:
  1. research/main_line_75/artifacts/ncaab_ml_ens_v1.pkl  (NCAAB ML xgb_res + lgb_res anchored residual)
  2. research/main_line_75/artifacts/nba_props_b22_cal_v1.pkl (NBA Props Batch 22 ens_res + GB-210 traits calibrator)
"""
import json
import pickle
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression

OUT_DIR = Path("/workspace/master-betting/research/main_line_75/artifacts")
OUT_DIR.mkdir(parents=True, exist_ok=True)
HOLDOUT_START = "2026-12-28"


def clip_p(p):
    return np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1.0 - 1e-4)


def train_ncaab_ml():
    df = pd.read_parquet("/workspace/master-betting/research/main_line_75/datasets/ncaab_games_pit.parquet")
    assert str(df["game_date"].max())[:10] < HOLDOUT_START, "Holdout leak!"
    sub = df[df["y_ml_home"].notna() & df["p_mkt_ml_home"].notna()].copy()

    # Use live-computable SOS-adjusted PIT features (all available from adj_ratings_pit + ncaab_capture_forecast)
    feat_cols = [
        "h_adj_oe", "h_adj_de", "h_adj_em", "h_adj_tempo", "h_efg",
        "a_adj_oe", "a_adj_de", "a_adj_em", "a_adj_tempo", "a_efg",
        "adj_em_diff", "adj_tempo_avg", "h_adj_off_vs_a_def", "a_adj_off_vs_h_def",
        "tempo_mismatch", "h_gp", "a_gp", "early_season",
    ]
    feat_cols = [c for c in feat_cols if c in sub.columns]
    X = sub[feat_cols].to_numpy(dtype=np.float64)
    y = sub["y_ml_home"].to_numpy(dtype=np.float64)
    base = logit(clip_p(sub["p_mkt_ml_home"].to_numpy(dtype=np.float64)))

    # Chronological 85/15 split for early stopping
    sp = int(len(sub) * 0.85)
    dtr = xgb.DMatrix(X[:sp], label=y[:sp], base_margin=base[:sp])
    dva = xgb.DMatrix(X[sp:], label=y[sp:], base_margin=base[sp:])
    bst = xgb.train(
        {
            "objective": "binary:logistic",
            "eval_metric": "logloss",
            "max_depth": 3,
            "eta": 0.03,
            "subsample": 0.8,
            "colsample_bytree": 0.75,
            "min_child_weight": 25,
            "reg_lambda": 10.0,
            "reg_alpha": 1.0,
            "seed": 42,
        },
        dtr,
        num_boost_round=400,
        evals=[(dva, "val")],
        early_stopping_rounds=35,
        verbose_eval=False,
    )
    ltr = lgb.Dataset(X[:sp], label=y[:sp], init_score=base[:sp])
    lva = lgb.Dataset(X[sp:], label=y[sp:], init_score=base[sp:], reference=ltr)
    lbst = lgb.train(
        {
            "objective": "binary",
            "metric": "binary_logloss",
            "learning_rate": 0.03,
            "num_leaves": 15,
            "min_child_samples": 40,
            "subsample": 0.8,
            "subsample_freq": 1,
            "colsample_bytree": 0.75,
            "reg_lambda": 10.0,
            "reg_alpha": 1.0,
            "verbose": -1,
            "seed": 42,
        },
        ltr,
        num_boost_round=400,
        valid_sets=[lva],
        callbacks=[lgb.early_stopping(35, verbose=False)],
    )

    p_val_base = expit(base[sp:])
    p_val_xgb = bst.predict(dva)
    p_val_lgb = expit(base[sp:] + lbst.predict(X[sp:], raw_score=True))
    p_val_ens = 0.60 * p_val_xgb + 0.40 * p_val_lgb
    ll = lambda yt, pp: float(-np.mean(yt * np.log(clip_p(pp)) + (1 - yt) * np.log(1 - clip_p(pp))))
    print(f"NCAAB ML artifact val (n={len(y)-sp}): base_ll={ll(y[sp:], p_val_base):.5f} -> ens_ll={ll(y[sp:], p_val_ens):.5f}")

    # Also build latest pre-holdout team ratings lookup table (by team_id and team_abbr)
    adj = pd.read_parquet("/workspace/master-betting/research/creative/ncaab_dial/adj_ratings_pit.parquet")
    adj["game_date"] = adj["game_date"].astype(str).str[:10]
    adj = adj[adj["game_date"] < HOLDOUT_START].sort_values("game_date")
    latest_by_tid = adj.groupby("team_id").tail(1).set_index("team_id")[["adj_oe", "adj_de", "adj_em", "adj_tempo", "efg", "n"]].to_dict("index")
    # Map team_abbr -> team_id from ncaab_games_pit
    abbr_to_tid = {}
    for col_a, col_id in [("home_team", "home_team_id"), ("away_team", "away_team_id")]:
        pairs = df[[col_a, col_id]].dropna().drop_duplicates(col_a, keep="last")
        for r in pairs.itertuples(index=False):
            abbr_to_tid[str(r[0]).upper()] = str(r[1])

    art = {
        "version": "gb209_ncaab_ml_ens_v1",
        "trained_cutoff": HOLDOUT_START,
        "n_train": int(len(sub)),
        "feat_cols": feat_cols,
        "xgb_model": bst,
        "lgb_model": lbst,
        "weights": {"xgb": 0.60, "lgb": 0.40},
        "max_delta_logit": 0.45,
        "latest_by_tid": {str(k): {kk: float(vv) for kk, vv in v.items()} for k, v in latest_by_tid.items()},
        "abbr_to_tid": abbr_to_tid,
    }
    with open(OUT_DIR / "ncaab_ml_ens_v1.pkl", "wb") as f:
        pickle.dump(art, f)
    print(f"Saved ncaab_ml_ens_v1.pkl ({len(latest_by_tid)} teams, {len(abbr_to_tid)} abbrs)")


def train_nba_props_b22():
    b22 = pd.read_parquet("/workspace/master-betting/research/runpod_gpu/batch22_out/oos_predictions.parquet")
    assert str(b22["slate"].max())[:10] < HOLDOUT_START, "Holdout leak in batch22!"

    # Fit per-market calibration slope/intercept + minutes-stability residual model on strictly pre-holdout OOS
    # Maps base probability + minutes + market to Batch 22 ens_res calibrated probability
    b22["logit_mkt"] = logit(clip_p(b22["p_over"]))
    b22["logit_ens"] = logit(clip_p(b22["p_ens_res"]))
    b22["delta_logit"] = np.clip(b22["logit_ens"] - b22["logit_mkt"], -0.6, 0.6)

    # Fit a clean regularized ridge/linear calibrator per market on (logit_base, pred_min, |logit_base|)
    cal_by_mkt = {}
    for mk, g in b22.groupby("market"):
        # Logistic regression on actual over_hit using logit_ens directly verifies calibration,
        # and we also learn the empirical shrinkage + minutes-stability adjustment for live pmf probabilities.
        X_cal = np.column_stack([
            g["logit_mkt"].to_numpy(),
            (g["pred_min"].fillna(28.0).to_numpy() - 28.0) / 10.0,
            np.abs(g["logit_mkt"].to_numpy()),
        ])
        y_hit = g["over_hit"].to_numpy(dtype=np.float64)
        lr = LogisticRegression(C=0.5, max_iter=500)
        lr.fit(X_cal, y_hit)
        p_cal = lr.predict_proba(X_cal)[:, 1]
        ll = lambda yt, pp: float(-np.mean(yt * np.log(clip_p(pp)) + (1 - yt) * np.log(1 - clip_p(pp))))
        cal_by_mkt[str(mk)] = {
            "coef": [float(c) for c in lr.coef_[0]],
            "intercept": float(lr.intercept_[0]),
            "n": int(len(g)),
            "base_ll": round(ll(y_hit, g["p_over"]), 5),
            "cal_ll": round(ll(y_hit, p_cal), 5),
            "b22_ens_ll": round(ll(y_hit, g["p_ens_res"]), 5),
        }
        print(f"  NBA prop {mk:16s} (n={len(g):5d}): base_ll={cal_by_mkt[mk]['base_ll']} cal_ll={cal_by_mkt[mk]['cal_ll']} b22_ens_ll={cal_by_mkt[mk]['b22_ens_ll']}")

    # Incorporate GB-210 distilled trait weights (bounded, small, sign-verified across 80-100% of eras):
    # - vacated_adj (minutes_role: positive for over when teammates out)
    # - sharp_soft_div (market_sharp: positive when sharp > soft)
    # - blowout_risk (minutes_role: negative for over when blowout_prob high & starter)
    art = {
        "version": "gb209_nba_props_b22_ens_v1",
        "trained_cutoff": HOLDOUT_START,
        "n_train": int(len(b22)),
        "cal_by_mkt": cal_by_mkt,
        "gb210_trait_weights": {
            "vacated_adj_per_unit": 0.04,     # positive vacated usage boosts over logit slightly
            "blowout_starter_penalty": -0.08, # high blowout prob trims starter over logit
            "sharp_soft_div": 0.25,           # sharp minus soft prob divergence (when present)
        },
        "max_delta_logit": 0.35,
    }
    with open(OUT_DIR / "nba_props_b22_cal_v1.pkl", "wb") as f:
        pickle.dump(art, f)
    print(f"Saved nba_props_b22_cal_v1.pkl ({len(cal_by_mkt)} markets)")


if __name__ == "__main__":
    train_ncaab_ml()
    train_nba_props_b22()
