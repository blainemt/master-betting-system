#!/usr/bin/env python3
"""FBQ-147: Stack FBQ-134 Efron approval with FBQ-135 train-only bound-feasible cells in NBA tickets.

Research only. Reads derived parquet files only; writes only fbq147_* under
research/freebuff_runs/. No SQLite, no network, no live models.

Pre-registered design (fixed before looking at test seasons):
  Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26.
  Universe: FBQ-074/FBQ-112 NBA main-line positive-claimed-edge candidates
            from fs_nba_base.parquet (same as FBQ-134).
  Approval: FBQ-112 approved flag = FBQ-074 meta_logit_score > train-only threshold.
  Feasible cell map (FBQ-135/FBQ-110 rule) strictly inside train seasons:
            validation slice F1 = 2023-24 OOF candidates (cand0);
            validation slice F2 = 2023-24 OOF + 2024-25 honest F1 candidates (cand0+cand1).
            dBrier = mean(Brier(fair)) - mean(Brier(p_lgb)) on the validation slice.
            Band b = floor(ask*10), 10 equal-width bands.
            break_even_b = mean_{val,b}(ask - fair + fee).
            Cell (b,q) is feasible iff sqrt(max(dBrier,0)/q) >= break_even_b.
            q grid pre-registered = [0.05, 0.15, 0.30].
  Arms for each fold and q:
    (a) unfiltered      : all positive-claimed-edge candidates
    (b) efron_only      : approved == True
    (c) feasible_only   : legs in bands feasible for q (train-only map)
    (d) efron_and_feas  : approved == True AND band feasible for q
  Tickets: K=1 singles use every leg in the arm pool exactly. K=2/3/5 use
    deterministic-seed cross-game tickets: 200 per test date per arm, K legs
    from K distinct games, one anchor leg on the test date, others uniform
    over other games in the arm pool without repeating a game.
  Evaluation: post-fee proxy ROI (exact Kalshi taker fee) under contract,
    equal_ticket, equal_slate and leave-top-5/10-dates-out weightings;
    game- and date-clustered 95% bootstrap CIs (>=1000 draws);
    +1/+2/+3pp combo-ask haircut sensitivity; BH/Holm across all tests.
  Historical prices are sportsbook implied-probability proxies: proxy ROI
  can never earn EDGE. EDGE gate false by construction.
"""
import datetime as dt
import gc
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lightgbm as lgb  # noqa: E402
from scipy.special import expit, logit  # noqa: E402
import frozen_evaluator as fe  # noqa: E402
import fbq074_meta_labeling_edge_credibility as m074  # noqa: E402
import fbq112_npmle_meta_label_deconvolution as m112  # noqa: E402
import fbq135_bound_feasible_cells_targeting as m135  # noqa: E402

STUDY = "FBQ-147"
STEM = "fbq147_efron_x_bound_feasible_tickets"
SEED = 20261217
B_BOOT = 1000
N_PER_DATE = 200
K_LIST = [1, 2, 3, 5]
Q_LIST = [0.05, 0.15, 0.30]
ARMS = ["unfiltered", "efron_only", "feasible_only", "efron_and_feasible"]
BAD_DATES = {"2026-11-28", "2026-11-29"}
HAIRCUTS = [0.01, 0.02, 0.03]
WORK = os.path.join(HERE, "fbq147_work")
EVAL_DIR = os.path.join(WORK, "eval")
TMP_DIR = os.path.join(WORK, "tmp_preds")
BLIND_DIR = os.path.join(WORK, "blind")
for d in (WORK, EVAL_DIR, TMP_DIR, BLIND_DIR):
    os.makedirs(d, exist_ok=True)
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
CLAIMS_JSON = os.path.join(WORK, "headline_claims.json")
BLIND_JSON = os.path.join(BLIND_DIR, "headline.json")
T0 = time.time()


def log(*a):
    print("[FBQ-147 %s]" % time.strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not math.isfinite(v)) else v
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def fee_vec(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * a * (1.0 - a), 6) - 1e-9) / 100.0


def bh_holm(tests):
    if not tests:
        return []
    p = np.asarray([1.0 if t.get("p") is None else max(0.0, min(1.0, float(t["p"]))) for t in tests])
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = min(1.0, prev)
    holm = np.empty(m)
    prev = 0.0
    for rank, i in enumerate(order, 1):
        prev = max(prev, min(1.0, p[i] * (m - rank + 1)))
        holm[i] = prev
    return [{**t, "p_used": float(p[i]), "q_bh": float(q[i]), "p_holm": float(holm[i]),
             "sig_bh_0_05": bool(q[i] <= 0.05), "sig_holm_0_05": bool(holm[i] <= 0.05)}
            for i, t in enumerate(tests)]


# ---------------------------------------------------------------------------------------------
# Rebuild FBQ-112 approval flags + train-only validation candidates for the cell map
# ---------------------------------------------------------------------------------------------
# ---------------------------------------------------------------------------------------------
# FBQ-077 leak-free offset-GBDT rebuild on fs_nba_base (no starter_pf, no same-game actuals)
# ---------------------------------------------------------------------------------------------
FEATS_077 = ["line", "alt_dist", "f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd",
             "f_pct_min24", "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b",
             "f_three_in_four", "f_travel", "f_tz", "f_opp_b2b", "f_pace", "f_dvp",
             "f_p_pf36", "f_blowout", "f_blowout_rate", "f_n_prior", "f_prior_miss",
             "side_yes", "market_code"]


def prep_077_features(nba):
    x = nba.copy()
    stats = sorted(x.stat.astype(str).unique())
    smap = {s: i for i, s in enumerate(stats)}
    x["f_mean"] = x["mean_stat"]
    x["f_sd"] = x["sd_stat"]
    x["f_z"] = x["z_mean"]
    x["f_min_mean"] = x["min_mean"]
    x["f_min_sd"] = x["min_sd"]
    x["f_pct_min24"] = x["pct_min24"]
    x["f_pct_min20"] = x["pct_min20"]
    x["f_prior_over"] = x["prior_over_main"]
    x["f_rest_days"] = x["rest_days"]
    x["f_b2b"] = x["b2b"]
    x["f_three_in_four"] = x["three_in_four"]
    x["f_travel"] = x["travel_miles"]
    x["f_tz"] = x["tz_shift"]
    x["f_opp_b2b"] = x["opp_b2b"]
    x["f_pace"] = x["pace_game"]
    x["f_dvp"] = x["dvp_stat"]
    x["f_p_pf36"] = x["p_pf36"]
    x["f_blowout"] = x["blowout_proxy"]
    x["f_blowout_rate"] = x["blowout_rate_prior"]
    x["f_n_prior"] = x["n_prior"]
    x["f_prior_miss"] = 0.0  # unavailable at fs_nba_base row level; train-median constant
    x["alt_dist"] = 0.0      # main-line props only
    x["side_yes"] = 1.0      # over-side row
    x["market_code"] = x["stat"].astype(str).map(smap).astype(float)
    return x


def mat_077(df, med=None):
    X = np.empty((len(df), len(FEATS_077)), dtype=np.float32)
    med_out = {}
    for j, c in enumerate(FEATS_077):
        v = df[c].to_numpy(float) if c in df.columns else np.full(len(df), np.nan)
        if med is None:
            mm = np.nanmedian(v)
            med_out[c] = float(mm) if np.isfinite(mm) else 0.0
        else:
            mm = med.get(c, 0.0)
        X[:, j] = np.where(np.isfinite(v), v, mm).astype(np.float32)
    return X, (med_out if med is None else med)


def fit_predict_077(tr, te, seed):
    Xtr, med = mat_077(tr)
    Xte, _ = mat_077(te, med)
    btr = logit(np.clip(tr.nv_over.to_numpy(float), 1e-4, 1 - 1e-4)).astype(np.float32)
    bte = logit(np.clip(te.nv_over.to_numpy(float), 1e-4, 1 - 1e-4)).astype(np.float32)
    dtr = lgb.Dataset(Xtr, label=tr.over.to_numpy(float), init_score=btr, free_raw_data=False)
    params = {"objective": "binary", "verbose": -1, "seed": int(seed), "num_leaves": 31,
              "learning_rate": 0.03, "min_child_samples": 200, "feature_fraction": 0.8,
              "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 1.0, "num_threads": 4}
    bst = lgb.train(params, dtr, num_boost_round=200)
    delta = bst.predict(Xte, raw_score=True).astype(np.float32)
    pm = expit(bte.astype(float) + 0.5 * delta.astype(float))
    return pm


# ---------------------------------------------------------------------------------------------
# FBQ-135 train-only feasible cell maps on fs_parlay_legs (exact parent code)
# ---------------------------------------------------------------------------------------------
def build_135_cell_maps():
    log("loading fs_parlay_legs for exact FBQ-135 train-only cell maps")
    legs = m135.load_nba()
    s24 = legs[legs.season == "2023-24"].copy()
    dates24 = np.sort(s24.date.unique())
    cut = int(len(dates24) * 0.70)
    cut_date = dates24[cut]
    tr_inner = s24[s24.date < cut_date].copy()
    val_inner = s24[s24.date >= cut_date].copy()
    log(f"F1 cell-map internal split: val {cut_date}..{dates24[-1]} n_val={len(val_inner)}")
    val1 = m135.fit_predict_nba(tr_inner, val_inner, cap=m135.TRAIN_CAP, fold_key="2023-24_inner")
    cm_f1 = m135.cell_map(val1, "F1_train_2023-24")
    del tr_inner, val_inner, s24
    gc.collect()
    tr_f1 = legs[legs.season == "2023-24"].copy()
    te_f1 = legs[legs.season == "2024-25"].copy()
    log(f"F2 cell-map validation: 2024-25 OOS from 2023-24 model n_val={len(te_f1)}")
    val2 = m135.fit_predict_nba(tr_f1, te_f1, cap=m135.TRAIN_CAP, fold_key="2024-25")
    cm_f2 = m135.cell_map(val2, "F2_train_2024-25")
    del tr_f1, te_f1, legs
    gc.collect()
    return {"F1": cm_f1, "F2": cm_f2}


def rebuild_approvals():
    log("loading fs_nba_base.parquet")
    nba = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"))
    nba["date_et"] = nba.date_et.astype(str).str.slice(0, 10)
    n_bad = int(nba.date_et.isin(BAD_DATES).sum())
    nba = nba[~nba.date_et.isin(BAD_DATES)].reset_index(drop=True)
    assert ((nba.actual > nba.line).astype(int) == nba.over).all()
    log("rows after bad-date exclusion", len(nba), "excluded", n_bad)
    oof0, pred1, pred2, sdat = m112.predict_primary(nba)

    # FBQ-077 offset-GBDT rebuild on fs_nba_base (F1 and F2)
    nba_f = prep_077_features(nba)
    tr1 = nba_f[nba_f.season == "2023-24"].reset_index(drop=True)
    te1 = nba_f[nba_f.season == "2024-25"].reset_index(drop=True)
    pm1 = fit_predict_077(tr1, te1, SEED + 301)
    tr2 = nba_f[nba_f.season.isin(["2023-24", "2024-25"])].reset_index(drop=True)
    te2 = nba_f[nba_f.season == "2025-26"].reset_index(drop=True)
    pm2 = fit_predict_077(tr2, te2, SEED + 401)
    f1_y = te1.over.to_numpy(float)
    f1_fair = np.clip(te1.nv_over.to_numpy(float), 1e-4, 1 - 1e-4)
    f2_y = te2.over.to_numpy(float)
    f2_fair = np.clip(te2.nv_over.to_numpy(float), 1e-4, 1 - 1e-4)
    p077_diag = {
        "F1": {"n_test": int(len(te1)), "test_dBrier_vs_fair_over": float(np.mean((f1_fair - f1_y) ** 2) - np.mean((pm1 - f1_y) ** 2))},
        "F2": {"n_test": int(len(te2)), "test_dBrier_vs_fair_over": float(np.mean((f2_fair - f2_y) ** 2) - np.mean((pm2 - f2_y) ** 2))},
        "note": "FBQ-077 leak-free offset-GBDT rebuilt on fs_nba_base over rows; starter_pf and all same-game actuals excluded.",
    }
    log("FBQ-077 fs_nba_base test dBrier F1/F2", p077_diag["F1"]["test_dBrier_vs_fair_over"], p077_diag["F2"]["test_dBrier_vs_fair_over"])

    cand0_all = m074.build_candidates(oof0, oof0.p_lgb_over.to_numpy(), oof0.p_logit_over.to_numpy())
    cand1_all = m074.build_candidates(pred1, pred1.p_lgb_over.to_numpy(), pred1.p_logit_over.to_numpy())
    cand2_all = m074.build_candidates(pred2, pred2.p_lgb_over.to_numpy(), pred2.p_logit_over.to_numpy())
    cand1_all["p_model_077"] = np.where(cand1_all.side.to_numpy() == "OVER", pm1, 1.0 - pm1)
    cand2_all["p_model_077"] = np.where(cand2_all.side.to_numpy() == "OVER", pm2, 1.0 - pm2)
    cand0 = cand0_all[cand0_all.claimed_edge > 0].reset_index(drop=True)
    cand1 = cand1_all[cand1_all.claimed_edge > 0].reset_index(drop=True)
    cand2 = cand2_all[cand2_all.claimed_edge > 0].reset_index(drop=True)
    log("positive candidates", len(cand0), len(cand1), len(cand2))

    meta1 = m074.train_meta_models(cand0, m112.SEED + 500)
    s1, _ = m074.score_meta(meta1, cand1)
    cand1 = cand1.copy()
    cand1["meta_logit_score"] = s1
    cand1["approved"] = s1 > meta1["thr_logit"]
    cand1["fold"] = "F1"
    cand1["test_season"] = "2024-25"

    meta2_train = pd.concat(
        [cand0, cand1.drop(columns=["meta_logit_score", "approved", "fold", "test_season"])],
        ignore_index=True)
    meta2 = m074.train_meta_models(meta2_train, m112.SEED + 600)
    s2, _ = m074.score_meta(meta2, cand2)
    cand2 = cand2.copy()
    cand2["meta_logit_score"] = s2
    cand2["approved"] = s2 > meta2["thr_logit"]
    cand2["fold"] = "F2"
    cand2["test_season"] = "2025-26"

    folds = {}
    for fold, tr_seasons, te_season, te, meta, tr_dates, te_dates in (
            ("F1", ["2023-24"], "2024-25", cand1, meta1, sdat["2023-24"].date_et, sdat["2024-25"].date_et),
            ("F2", ["2023-24", "2024-25"], "2025-26", cand2, meta2,
             pd.concat([sdat["2023-24"], sdat["2024-25"]]).date_et, sdat["2025-26"].date_et)):
        shared = len(set(tr_dates.astype(str)) & set(te_dates.astype(str)))
        train_max, test_min = str(tr_dates.max()), str(te_dates.min())
        assert train_max < test_min, (fold, train_max, test_min)
        assert shared == 0, (fold, shared)
        train_df = sdat["2023-24"] if fold == "F1" else pd.concat([sdat["2023-24"], sdat["2024-25"]])
        folds[fold] = {
            "fold": fold, "train_seasons": tr_seasons, "test_season": te_season,
            "n_train_rows": int(len(train_df)),
            "n_test_rows": int(len(sdat[te_season])),
            "n_train_gids": int(train_df.gid.nunique()),
            "n_test_gids": int(sdat[te_season].gid.nunique()),
            "train_min_date": str(tr_dates.min()), "train_max_date": train_max,
            "test_min_date": test_min, "test_max_date": str(te_dates.max()),
            "shared_gids": int(shared), "chronological_check": "CLEAN",
            "meta_logit_threshold": float(meta["thr_logit"]),
            "test_positive_edge_candidates": int(len(te)),
            "test_approved": int(te.approved.sum()),
            "test_rejected": int((~te.approved).sum()),
        }
        folds[fold]["candidates"] = te.copy()

    meta_info = {
        "F1_threshold": float(meta1["thr_logit"]), "F2_threshold": float(meta2["thr_logit"]),
        "F1_info": meta1["info"], "F2_info": meta2["info"],
        "fbq077_fs_nba_base_rebuild": p077_diag,
    }
    data = {
        "source": "fs_nba_base.parquet",
        "rows_raw": int(len(nba) + n_bad),
        "rows_after_bad_date_exclusion": int(len(nba)),
        "bad_dates_excluded": sorted(BAD_DATES),
        "bad_date_rows_excluded": int(n_bad),
        "season_rows": {s: int(len(sdat[s])) for s in ["2023-24", "2024-25", "2025-26"]},
        "season_dates": {s: int(sdat[s].date_et.nunique()) for s in ["2023-24", "2024-25", "2025-26"]},
        "positive_candidate_rows": {"2023-24_oof": int(len(cand0)), "2024-25": int(len(cand1)),
                                    "2025-26": int(len(cand2))},
        "approval_rule": "FBQ-074 meta_logit_score > training-only threshold (FBQ-112 approved flag)",
        "historical_price_type": "best sportsbook implied-probability proxies (best_po/best_pu), not executable Kalshi asks",
        "validation_slices": {
            "F1": {"source": "FBQ-135 train-only internal split: first 70% of 2023-24 dates fit, last 30% validate"},
            "F2": {"source": "FBQ-135 train-only: honest OOS 2024-25 predictions from the 2023-24-only model"},
        },
    }
    return folds, meta_info, data


# ---------------------------------------------------------------------------------------------
# FBQ-135/FBQ-110 train-only feasible cell map
# ---------------------------------------------------------------------------------------------
def band_index(ask):
    a = np.clip(np.asarray(ask, float), 1e-4, 1 - 1e-4)
    return np.clip(np.floor(a * 10.0).astype(int), 0, 9)


def cell_map(val_df, tag):
    y = val_df.hit.to_numpy(float)
    fair = np.clip(val_df.fair.to_numpy(float), 1e-4, 1 - 1e-4)
    ask = np.clip(val_df.ask.to_numpy(float), 1e-4, 1 - 1e-4)
    pm = np.clip(val_df.p_lgb.to_numpy(float), 1e-4, 1 - 1e-4)
    gain = float(np.mean((fair - y) ** 2) - np.mean((pm - y) ** 2))
    fee = fee_vec(ask)
    be_row = (ask - fair) + fee
    bidx = band_index(ask)
    bands = {}
    for b in range(10):
        m = bidx == b
        if m.sum() == 0:
            continue
        bands[b] = {"n": int(m.sum()), "mean_ask": float(ask[m].mean()),
                    "mean_gap_plus_fee": float(be_row[m].mean()),
                    "mean_fair": float(fair[m].mean())}
    cells = []
    for b, info in bands.items():
        for q in Q_LIST:
            bound = math.sqrt(max(gain, 0.0) / q)
            feasible = bool(bound >= info["mean_gap_plus_fee"])
            cells.append({"band": int(b), "band_label": f"[{b/10:.1f},{(b+1)/10:.1f})",
                          "q": float(q), "bound": float(bound),
                          "break_even": float(info["mean_gap_plus_fee"]),
                          "feasible": feasible, "n_train_band": int(info["n"])})
    rec = {
        "tag": tag, "n_validation": int(len(val_df)),
        "dBrier_gain_train": gain,
        "bands": {str(k): v for k, v in bands.items()},
        "cells": cells,
        "n_cells": len(cells),
        "n_feasible": int(sum(c["feasible"] for c in cells)),
        "n_bands": len(bands),
    }
    log(f"cell map {tag}: n={len(val_df)} dBrier={gain:+.6f} cells={rec['n_cells']} "
        f"feasible={rec['n_feasible']}")
    return rec


def feasible_bands_for(cellmap, q):
    return sorted({c["band"] for c in cellmap["cells"] if abs(c["q"] - q) < 1e-9 and c["feasible"]})


# ---------------------------------------------------------------------------------------------
# Ticket construction
# ---------------------------------------------------------------------------------------------
def singles_tickets(pool, fold_name):
    d = pool.reset_index(drop=True).copy()
    out = pd.DataFrame({
        "outcome": d["hit"].astype(int).to_numpy(),
        "date": d["date"].astype(str).to_numpy(),
        "gid": (fold_name + ":" + d["gid"].astype(str)).to_numpy(),
        "p_market": np.clip(d["ask"].to_numpy(float), 1e-6, 0.999999),
        "p_model": np.clip((d["p_model_077"] if "p_model_077" in d.columns else d["p_lgb"]).to_numpy(float), 1e-6, 0.999999),
    })
    A = out["p_market"].to_numpy(float)
    fee = fee_vec(A)
    out["fee"] = fee
    out["profit"] = out["outcome"].to_numpy(float) - A - fee
    out["capital"] = A + fee
    out["r_equal_capital"] = out["profit"] / out["capital"]
    return out


def sample_tickets(pool, fold_name, K, n_per_date, seed):
    d = pool.reset_index(drop=True).copy()
    d["gid_s"] = d["gid"].astype(str)
    gid_vals, gid_codes = np.unique(d["gid_s"].to_numpy(), return_inverse=True)
    G = len(gid_vals)
    if G < K or len(d) < 1:
        return pd.DataFrame(columns=["outcome", "date", "gid", "p_market", "p_model",
                                     "fee", "profit", "capital", "r_equal_capital"])
    order = np.argsort(gid_codes, kind="stable")
    counts = np.bincount(gid_codes, minlength=G)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    asks = d["ask"].to_numpy(float)
    hits = d["hit"].to_numpy(int)
    p_lgb = d["p_model_077"].to_numpy(float) if "p_model_077" in d.columns else d["p_lgb"].to_numpy(float)
    dates = sorted(d["date"].astype(str).unique())
    date_rows = {str(k): np.asarray(v, dtype=np.int64) for k, v in d.groupby("date").indices.items()}
    rng = np.random.default_rng(int(seed))
    all_y, all_a, all_pm, all_date, all_gid = [], [], [], [], []
    for date in dates:
        date_codes = np.unique(gid_codes[date_rows[date]])
        N = int(n_per_date)
        anchor_code = rng.choice(date_codes, size=N, replace=True)
        chosen = np.empty((N, K), dtype=np.int32)
        chosen[:, 0] = anchor_code
        for j in range(1, K):
            gc = rng.integers(0, G, size=N)
            while True:
                conflict = np.any(chosen[:, :j] == gc[:, None], axis=1)
                if not conflict.any():
                    break
                gc[conflict] = rng.integers(0, G, size=int(conflict.sum()))
            chosen[:, j] = gc
        rows = np.empty((N, K), dtype=np.int64)
        for j in range(K):
            c = chosen[:, j]
            off = np.floor(rng.random(N) * counts[c]).astype(np.int64)
            rows[:, j] = order[starts[c] + off]
        asks_t = asks[rows]
        hits_t = hits[rows]
        pm_t = p_lgb[rows]
        all_a.append(np.prod(asks_t, axis=1))
        all_y.append(np.all(hits_t == 1, axis=1).astype(int))
        all_pm.append(np.prod(pm_t, axis=1))
        all_date.append(np.full(N, date, dtype=object))
        all_gid.append(np.array([fold_name + ":" + gid_vals[c] for c in anchor_code], dtype=object))
    out = pd.DataFrame({
        "outcome": np.concatenate(all_y),
        "date": np.concatenate(all_date),
        "gid": np.concatenate(all_gid),
        "p_market": np.clip(np.concatenate(all_a), 1e-6, 0.999999),
        "p_model": np.clip(np.concatenate(all_pm), 1e-6, 0.999999),
    })
    A = out["p_market"].to_numpy(float)
    fee = fee_vec(A)
    out["fee"] = fee
    out["profit"] = out["outcome"].to_numpy(float) - A - fee
    out["capital"] = A + fee
    out["r_equal_capital"] = out["profit"] / out["capital"]
    return out


def make_pool(cand, arm, feasible_bands, feasible_set):
    if arm == "unfiltered":
        m = np.ones(len(cand), dtype=bool)
    elif arm == "efron_only":
        m = cand["approved"].to_numpy(bool)
    else:
        bidx = band_index(cand["ask"].to_numpy(float))
        fm = np.isin(bidx, feasible_bands)
        if arm == "feasible_only":
            m = fm
        else:
            m = cand["approved"].to_numpy(bool) & fm
    return cand.loc[m].reset_index(drop=True)


# ---------------------------------------------------------------------------------------------
# Bootstrap metrics
# ---------------------------------------------------------------------------------------------
def _draw_W(rng, B, C):
    W = np.empty((B, C), dtype=np.int16)
    for b in range(B):
        W[b] = np.bincount(rng.integers(0, C, size=C), minlength=C).astype(np.int16)
    return W


def _ci_p(boot):
    boot = boot[np.isfinite(boot)]
    if not len(boot):
        return {"ci95": [None, None], "p_le0": None, "p_ge0": None, "draws": 0}
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return {"ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(boot <= 0) + 1) / (len(boot) + 1)),
            "p_ge0": float((np.sum(boot >= 0) + 1) / (len(boot) + 1)),
            "draws": int(len(boot))}


def weightings_point(t):
    y = t["outcome"].to_numpy(float)
    A = t["p_market"].to_numpy(float)
    fee = fee_vec(A)
    profit = y - A - fee
    capital = A + fee
    r = profit / capital
    dates = t["date"].astype(str).to_numpy()
    gids = t["gid"].astype(str).to_numpy()
    date_df = pd.DataFrame({"date": dates, "profit": profit, "capital": capital})
    dg = date_df.groupby("date", sort=True).agg(p=("profit", "sum"), c=("capital", "sum"))
    dg["ratio"] = dg["p"] / np.maximum(dg["c"], 1e-12)
    date_order = dg.sort_values("p", ascending=False).index.tolist()
    top5 = set(date_order[:5])
    top10 = set(date_order[:10])
    m5 = ~np.isin(dates, list(top5))
    m10 = ~np.isin(dates, list(top10))
    out = {
        "n_tickets": int(len(t)), "n_dates": int(len(dg)), "n_games": int(t["gid"].nunique()),
        "mean_ask": float(A.mean()), "mean_fee": float(fee.mean()),
        "hit_rate": float(y.mean()), "mean_p_model": float(t["p_model"].mean()),
        "roi_contract": float(profit.sum() / capital.sum()),
        "roi_equal_ticket": float(r.mean()),
        "roi_equal_slate": float(dg["ratio"].mean()),
        "roi_leave5_contract": float(profit[m5].sum() / capital[m5].sum()) if m5.any() else None,
        "roi_leave10_contract": float(profit[m10].sum() / capital[m10].sum()) if m10.any() else None,
        "total_profit": float(profit.sum()), "total_capital": float(capital.sum()),
    }
    for h in HAIRCUTS:
        Ah = np.clip(A + h, 0.0, 0.999999)
        feeh = fee_vec(Ah)
        profh = y - Ah - feeh
        caph = Ah + feeh
        out[f"roi_contract_haircut_{int(round(h*100))}pp"] = float(profh.sum() / caph.sum())
    return out, {"profit": profit, "capital": capital, "r": r, "dates": dates, "gids": gids,
                 "top5": top5, "top10": top10}


def boot_weightings(t, point, arrays, B=B_BOOT, seed=SEED):
    profit = arrays["profit"]
    capital = arrays["capital"]
    r = arrays["r"]
    dates = arrays["dates"]
    gids = arrays["gids"]
    top5, top10 = arrays["top5"], arrays["top10"]
    out = {}
    for cl_name, labels, off in (("game", gids, 11), ("date", dates, 23)):
        codes, uniq = pd.factorize(pd.Series(labels).astype(str), sort=True)
        C = len(uniq)
        if C < 2:
            out[cl_name] = {k: {"ci95": [None, None], "p_le0": None, "p_ge0": None, "draws": 0}
                            for k in ["roi_contract", "roi_equal_ticket", "roi_equal_slate",
                                      "roi_leave5_contract", "roi_leave10_contract"]}
            continue
        codes = np.asarray(codes, dtype=np.int64)
        rng = np.random.default_rng(int(seed + off))
        W = _draw_W(rng, B, C)
        res = {}
        # contract
        cnum = np.bincount(codes, weights=profit, minlength=C)
        cden = np.bincount(codes, weights=capital, minlength=C)
        boot = (W @ cnum) / np.maximum(W @ cden, 1e-12)
        res["roi_contract"] = _ci_p(boot)
        # equal_ticket
        cr = np.bincount(codes, weights=r, minlength=C)
        cn = np.bincount(codes, weights=np.ones_like(r), minlength=C)
        boot = (W @ cr) / np.maximum(W @ cn, 1e-12)
        res["roi_equal_ticket"] = _ci_p(boot)
        # leave5/10 contract
        for name, topset in (("roi_leave5_contract", top5), ("roi_leave10_contract", top10)):
            mm = ~np.isin(dates, list(topset))
            cn2 = np.bincount(codes[mm], weights=profit[mm], minlength=C)
            cd2 = np.bincount(codes[mm], weights=capital[mm], minlength=C)
            boot = (W @ cn2) / np.maximum(W @ cd2, 1e-12)
            res[name] = _ci_p(boot)
        # equal_slate
        luniq = pd.unique(dates)
        dmap = {d: i for i, d in enumerate(luniq)}
        dcodes = np.asarray([dmap[d] for d in dates], dtype=np.int64)
        D = len(luniq)
        if cl_name == "date":
            dp = np.bincount(dcodes, weights=profit, minlength=D)
            dcap = np.bincount(dcodes, weights=capital, minlength=D)
            ratio = dp / np.maximum(dcap, 1e-12)
            boot = (W @ ratio) / float(D)
            res["roi_equal_slate"] = _ci_p(boot)
        else:
            Pmat = np.zeros((C, D), dtype=np.float64)
            Cmat = np.zeros((C, D), dtype=np.float64)
            np.add.at(Pmat, (codes, dcodes), profit)
            np.add.at(Cmat, (codes, dcodes), capital)
            dP = W.astype(np.float64) @ Pmat
            dC = W.astype(np.float64) @ Cmat
            with np.errstate(divide="ignore", invalid="ignore"):
                ratio = dP / dC
            ratio = np.where(dC > 1e-12, ratio, np.nan)
            boot = np.nanmean(ratio, axis=1)
            res["roi_equal_slate"] = _ci_p(boot)
        out[cl_name] = res
    return out


def paired_delta(a, b, B=B_BOOT, seed=SEED):
    """Delta contract ROI (a - b), paired union-cluster bootstrap for game and date."""
    pa_all = a["profit"].to_numpy(float)
    ca_all = a["capital"].to_numpy(float)
    pb_all = b["profit"].to_numpy(float)
    cb_all = b["capital"].to_numpy(float)
    point = float(pa_all.sum() / ca_all.sum() - pb_all.sum() / cb_all.sum())
    out = {"delta_roi_contract": point, "bootstrap_draws": int(B)}
    for label, col, off in (("game", "gid", 11), ("date", "date", 29)):
        la = a[col].astype(str).to_numpy()
        lb = b[col].astype(str).to_numpy()
        cats = np.unique(np.concatenate([la, lb]))
        C = len(cats)
        if C < 2:
            out[label] = {"ci95": [None, None], "p_le0": None, "p_ge0": None, "draws": 0}
            continue
        ma = {c: i for i, c in enumerate(cats)}
        ca = np.asarray([ma[x] for x in la], dtype=np.int64)
        cb = np.asarray([ma[x] for x in lb], dtype=np.int64)
        pa = np.bincount(ca, weights=pa_all, minlength=C)
        da = np.bincount(ca, weights=ca_all, minlength=C)
        pb = np.bincount(cb, weights=pb_all, minlength=C)
        db = np.bincount(cb, weights=cb_all, minlength=C)
        rng = np.random.default_rng(int(seed + off))
        W = _draw_W(rng, B, C)
        dena = W @ da
        denb = W @ db
        delta = (W @ pa) / np.maximum(dena, 1e-12) - (W @ pb) / np.maximum(denb, 1e-12)
        out[label] = _ci_p(delta)
    out["p_cons"] = float(max(out["game"]["p_le0"] or 1.0, out["date"]["p_le0"] or 1.0))
    return out


def arm_metrics(t, seed):
    point, arrays = weightings_point(t)
    boots = boot_weightings(t, point, arrays, B=B_BOOT, seed=seed)
    out = dict(point)
    for metric in ["roi_contract", "roi_equal_ticket", "roi_equal_slate",
                   "roi_leave5_contract", "roi_leave10_contract"]:
        out[metric + "_ci95_game"] = boots["game"][metric]["ci95"]
        out[metric + "_ci95_date"] = boots["date"][metric]["ci95"]
        out[metric + "_p_le0_game"] = boots["game"][metric]["p_le0"]
        out[metric + "_p_le0_date"] = boots["date"][metric]["p_le0"]
        out[metric + "_p_le0_cons"] = float(max(boots["game"][metric]["p_le0"] or 1.0,
                                                boots["date"][metric]["p_le0"] or 1.0))
    out["bootstrap_draws"] = int(B_BOOT)
    return out


def run_evaluator(t, variant):
    csv_path = os.path.join(TMP_DIR, variant + ".csv")
    out_path = os.path.join(EVAL_DIR, variant + ".json")
    pred = t[["outcome", "date", "gid", "p_market", "p_model"]].copy()
    pred["outcome"] = pred["outcome"].astype(int)
    pred["date"] = pred["date"].astype(str)
    pred["gid"] = pred["gid"].astype(str)
    pred.to_csv(csv_path, index=False)
    cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
           "--preds", csv_path, "--study-id", STUDY, "--variant-id", variant,
           "--stake", "contract", "--liquidity", "taker", "--fee-series", "standard",
           "--bootstrap", str(B_BOOT), "--status", "discard", "--out", out_path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        if r.returncode != 0:
            return {"error": (r.stderr or r.stdout)[-1200:], "returncode": int(r.returncode)}
        with open(out_path) as fh:
            z = json.load(fh)
        m = z.get("metrics", {})
        return {"n": m.get("n"), "hit_rate": m.get("hit_rate"),
                "roi_post_fee": m.get("roi_post_fee"),
                "roi_post_fee_boot95_cluster": m.get("roi_post_fee_boot95_cluster"),
                "p_value_roi_post_fee_le0": m.get("p_value_roi_post_fee_le0"),
                "status": "ok"}
    except Exception as ex:
        return {"error": str(ex), "returncode": int(r.returncode)}


def fmt(x, digits=4):
    return "NA" if x is None else f"{x:.{digits}f}"


def fmt_pct(x, digits=2):
    return "NA" if x is None else f"{100*x:+.{digits}f}%"


def fmt_ci(ci, digits=2, pct=True):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{100*ci[0]:+.{digits}f}%, {100*ci[1]:+.{digits}f}%]"
    return f"[{ci[0]:+.{digits}f}, {ci[1]:+.{digits}f}]"


def main():
    folds, meta_info, data = rebuild_approvals()
    log("approval rebuild complete; thresholds", meta_info["F1_threshold"], meta_info["F2_threshold"])
    cell_maps = build_135_cell_maps()

    # Ticket construction
    tickets = {}  # (fold, K, q, arm) -> df
    for fi, fold_name in enumerate(["F1", "F2"]):
        cand = folds[fold_name]["candidates"]
        for q in Q_LIST:
            fbands = feasible_bands_for(cell_maps[fold_name], q)
            fset = set(fbands)
            for K in K_LIST:
                for ai, arm in enumerate(ARMS):
                    pool = make_pool(cand, arm, fbands, fset)
                    if len(pool) == 0:
                        tickets[(fold_name, K, q, arm)] = pd.DataFrame()
                        log(f"{fold_name} q={q} K={K} {arm}: EMPTY POOL")
                        continue
                    seed = SEED + 10000 * (fi + 1) + 100 * K + 17 * ai + 3 * int(round(q * 100))
                    t = (singles_tickets(pool, fold_name) if K == 1 else
                         sample_tickets(pool, fold_name, K, N_PER_DATE, seed))
                    tickets[(fold_name, K, q, arm)] = t
                    if len(t):
                        log(f"{fold_name} q={q} K={K} {arm}: pool_legs={len(pool)} "
                            f"tickets={len(t)} dates={t.date.nunique()} "
                            f"ask={t.p_market.mean():.4f} hit={t.outcome.mean():.4f} "
                            f"roi={t.profit.sum()/t.capital.sum():+.4f}")

    # Results
    results = {
        "study": STUDY,
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "harness_version": fe.HARNESS_VERSION,
        "config": {
            "parent_approval": "FBQ-112/FBQ-134 approved flag = FBQ-074 meta_logit_score > training-only threshold",
            "parent_feasible_cells": "FBQ-135/FBQ-110 rule: sqrt(dBrier_train/q) >= train band mean(ask-fair+fee)",
            "thresholds": {"F1": meta_info["F1_threshold"], "F2": meta_info["F2_threshold"]},
            "folds": {"F1": "train 2023-24 -> test 2024-25",
                      "F2": "train 2023-24..2024-25 -> test 2025-26"},
            "universe": "NBA main-line positive-claimed-edge candidates from fs_nba_base.parquet",
            "Q_list": Q_LIST, "K_list": K_LIST, "arms": ARMS,
            "feasible_arm_definition": "restrict leg pool to price bands feasible for q from the train-only cell map; no top-q edge subsampling",
            "ticket_sampling": ("K=1 uses all legs in the arm pool as singles. K>=2 cross-game tickets: 200 per test date "
                                "per arm; K legs from K distinct games; one leg anchored on the ticket date, remaining "
                                "K-1 legs sampled uniformly from other games in the arm pool without repeating a game"),
            "n_per_date_K_ge_2": N_PER_DATE,
            "bootstrap_draws": B_BOOT, "seed": SEED,
            "fee": "ceil(7*a*(1-a))/100 per $1-face ticket, a = product of leg asks; ROI = sum(y-a-fee)/sum(a+fee)",
            "weightings": ["contract (primary)", "equal_ticket", "equal_slate", "leave-top-5-dates-out",
                           "leave-top-10-dates-out"],
            "leave_out_definition": "drop the 5/10 ticket dates with the largest total profit, then recompute contract ROI",
            "haircut_sensitivity": "add +1/+2/+3pp to the ticket combo ask, recompute exact fee and contract ROI",
            "price_type": "sportsbook implied-probability proxies, not executable Kalshi asks",
            "date_cluster": "ticket anchor date", "game_cluster": "anchor leg game id",
            "bad_dates_excluded": sorted(BAD_DATES),
        },
        "data": data,
        "approval_rebuild": meta_info,
        "cell_maps": cell_maps,
        "folds": {},
        "pooled_oos": {},
    }

    # Arm metrics per window
    log("computing arm metrics and bootstrap CIs")
    for fold_name in ["F1", "F2"]:
        results["folds"][fold_name] = {
            "meta": {k: v for k, v in folds[fold_name].items() if k != "candidates"},
            "tickets": {}
        }
        for q in Q_LIST:
            qkey = f"{q:.2f}"
            results["folds"][fold_name]["tickets"][qkey] = {}
            for K in K_LIST:
                arm_m = {}
                for ai, arm in enumerate(ARMS):
                    t = tickets[(fold_name, K, q, arm)]
                    if len(t) == 0:
                        arm_m[arm] = {"n_tickets": 0}
                        continue
                    arm_m[arm] = arm_metrics(t, SEED + 1000 * (["F1", "F2"].index(fold_name) + 1) +
                                             100 * K + 10 * int(round(q * 100)) + ai)
                deltas = {}
                for ai, arm in enumerate(ARMS[1:], 1):
                    ta = tickets[(fold_name, K, q, arm)]
                    tb = tickets[(fold_name, K, q, "unfiltered")]
                    if len(ta) == 0 or len(tb) == 0:
                        deltas[arm] = {"delta_roi_contract": None}
                    else:
                        deltas[arm] = paired_delta(
                            ta, tb, B_BOOT, SEED + 2000 * (["F1", "F2"].index(fold_name) + 1) +
                            100 * K + 10 * int(round(q * 100)) + ai)
                results["folds"][fold_name]["tickets"][qkey][str(K)] = {
                    "arms": arm_m, "delta_vs_unfiltered": deltas}

    # Pooled OOS
    for q in Q_LIST:
        qkey = f"{q:.2f}"
        results["pooled_oos"][qkey] = {}
        for K in K_LIST:
            arm_m = {}
            for ai, arm in enumerate(ARMS):
                t1 = tickets[("F1", K, q, arm)]
                t2 = tickets[("F2", K, q, arm)]
                parts = [x for x in (t1, t2) if len(x)]
                if not parts:
                    arm_m[arm] = {"n_tickets": 0}
                    continue
                t = pd.concat(parts, ignore_index=True)
                arm_m[arm] = arm_metrics(t, SEED + 3000 + 100 * K + 10 * int(round(q * 100)) + ai)
            deltas = {}
            for ai, arm in enumerate(ARMS[1:], 1):
                pa_parts = [x for x in (tickets[("F1", K, q, arm)], tickets[("F2", K, q, arm)]) if len(x)]
                pb_parts = [x for x in (tickets[("F1", K, q, "unfiltered")],
                                        tickets[("F2", K, q, "unfiltered")]) if len(x)]
                if not pa_parts or not pb_parts:
                    deltas[arm] = {"delta_roi_contract": None}
                else:
                    ta = pd.concat(pa_parts, ignore_index=True)
                    tb = pd.concat(pb_parts, ignore_index=True)
                    deltas[arm] = paired_delta(
                        ta, tb, B_BOOT, SEED + 4000 + 100 * K + 10 * int(round(q * 100)) + ai)
            results["pooled_oos"][qkey][str(K)] = {"arms": arm_m, "delta_vs_unfiltered": deltas}

    # Multiplicity tests: (1) arm ROI <= 0 tests for all variants/weightings;
    # (2) delta contract ROI tests for arms b/c/d vs unfiltered across all windows/K/q.
    tests = []
    for win in ["F1", "F2", "pooled"]:
        block = results["folds"][win]["tickets"] if win != "pooled" else results["pooled_oos"]
        for q in Q_LIST:
            qkey = f"{q:.2f}"
            for K in K_LIST:
                cell = block[qkey][str(K)]
                for arm in ARMS:
                    m = cell["arms"][arm]
                    if not m.get("n_tickets"):
                        continue
                    for metric in ["roi_contract", "roi_equal_ticket", "roi_equal_slate",
                                   "roi_leave5_contract", "roi_leave10_contract"]:
                        tests.append({
                            "id": f"{win}|q{q:.2f}|K{K}|{arm}|{metric}_le0",
                            "kind": "arm_roi_le0", "window": win, "q": q, "K": int(K), "arm": arm,
                            "metric": metric, "estimate": m.get(metric),
                            "p": m.get(metric + "_p_le0_cons"),
                            "ci95_game": m.get(metric + "_ci95_game"),
                            "ci95_date": m.get(metric + "_ci95_date"),
                            "n": m.get("n_tickets"),
                        })
                for arm in ARMS[1:]:
                    d = cell["delta_vs_unfiltered"][arm]
                    if d.get("delta_roi_contract") is None:
                        continue
                    tests.append({
                        "id": f"{win}|q{q:.2f}|K{K}|{arm}_minus_unfiltered|roi_contract_gt0",
                        "kind": "delta_roi_contract_gt0", "window": win, "q": q, "K": int(K),
                        "arm": arm, "metric": "delta_roi_contract",
                        "estimate": d["delta_roi_contract"],
                        "p": d["p_cons"],
                        "ci95_game": d["game"]["ci95"], "ci95_date": d["date"]["ci95"],
                        "n": cell["arms"][arm].get("n_tickets"),
                        "n_unfiltered": cell["arms"]["unfiltered"].get("n_tickets"),
                    })
    mult = bh_holm(tests)
    results["multiplicity"] = {
        "n_tests": len(mult),
        "n_arm_roi_tests": int(sum(1 for t in mult if t["kind"] == "arm_roi_le0")),
        "n_delta_tests": int(sum(1 for t in mult if t["kind"] == "delta_roi_contract_gt0")),
        "n_bh_sig": int(sum(1 for t in mult if t["sig_bh_0_05"])),
        "n_holm_sig": int(sum(1 for t in mult if t["sig_holm_0_05"])),
        "min_q_bh": float(min(t["q_bh"] for t in mult)) if mult else None,
        "min_holm": float(min(t["p_holm"] for t in mult)) if mult else None,
        "tests": mult,
        "method": ("BH and Holm over every test run: arm ROI <= 0 one-sided tests for all "
                   "windows x K x q x arms x 5 weightings plus delta contract-ROI tests for "
                   "arms b/c/d minus unfiltered for all windows x K x q; p is the larger of "
                   "game- and date-cluster one-sided bootstrap p-values"),
    }
    log("multiplicity tests", len(mult), "BH sig", results["multiplicity"]["n_bh_sig"])

    # Frozen evaluator for every arm variant (window x K x q x arm = 144)
    evals = {}
    log("running frozen_evaluator on all arm variants")
    for win in ["F1", "F2", "pooled"]:
        for q in Q_LIST:
            qkey = f"{q:.2f}"
            for K in K_LIST:
                for arm in ARMS:
                    if win == "pooled":
                        parts = [tickets[("F1", K, q, arm)], tickets[("F2", K, q, arm)]]
                        t = pd.concat([x for x in parts if len(x)], ignore_index=True) if any(len(x) for x in parts) else pd.DataFrame()
                    else:
                        t = tickets[(win, K, q, arm)]
                    if len(t) == 0:
                        continue
                    variant = f"{win.lower()}_q{int(round(q*100)):02d}_k{K}_{arm}"
                    evals[variant] = run_evaluator(t, variant)
    results["frozen_evaluator"] = {
        "n_variants": len(evals), "variants": evals,
        "all_ok": all(v.get("status") == "ok" for v in evals.values()),
    }
    log("evaluator done", len(evals), "all ok", results["frozen_evaluator"]["all_ok"])

    # Forward Dec 2026 sanity check
    fw = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    fw["date_s"] = fw.date.astype(str).str.slice(0, 10)
    fwd = fw[(fw.sport == "NBA") & (fw.price_source == "kalshi_ask") &
             (fw.date_s >= "2026-12-01") & (fw.date_s <= "2026-12-16") &
             (~fw.date_s.isin(BAD_DATES))].copy()
    required = ["nbooks_all", "max_span", "has_move", "move", "n_prior", "p_lgb", "p_logit",
                "f_p_model", "over", "line", "nv_over", "best_po", "best_pu"]
    missing = [c for c in required if c not in fwd.columns]
    fwd_info = {
        "source": "fs_parlay_forward_legs.parquet; NBA kalshi_ask; Dec 1-16 2026; zero refit",
        "n_rows": int(len(fwd)), "n_dates": int(fwd.date_s.nunique()),
        "n_gids": int(fwd.gid.nunique()),
        "date_min": str(fwd.date_s.min()) if len(fwd) else None,
        "date_max": str(fwd.date_s.max()) if len(fwd) else None,
        "missing_required_columns": missing,
        "filters_rebuildable": False,
        "reason": ("The forward panel has only Kalshi ask/fair/hit/f_p_model columns and lacks the "
                   "FBQ-074 approval and FBQ-077 feature columns, so neither the FBQ-112 approval "
                   "nor the FBQ-135 feasible-leg filter can be rebuilt. Zero-refit data-availability note."),
    }
    # Optional stored-model unfiltered K=1 reference (not the filters)
    try:
        f = fwd.copy()
        f["ask"] = pd.to_numeric(f.ask, errors="coerce")
        f["fair"] = pd.to_numeric(f.fair, errors="coerce")
        f["hit"] = pd.to_numeric(f.hit, errors="coerce")
        f["f_p_model"] = pd.to_numeric(f.f_p_model, errors="coerce")
        f = f[f.hit.isin([0, 1]) & f.ask.between(0.001, 0.999) & f.f_p_model.between(0.001, 0.999)]
        if len(f):
            A = f.ask.to_numpy(float)
            fee = fee_vec(A)
            prof = f.hit.to_numpy(float) - A - fee
            cap = A + fee
            fwd_info["stored_model_reference"] = {
                "variant": "unfiltered K=1 all forward kalshi_ask rows using stored f_p_model (NOT the filters)",
                "n": int(len(f)),
                "roi_post_fee": float(prof.sum() / cap.sum()),
                "hit_rate": float(f.hit.mean()), "mean_ask": float(A.mean()),
            }
    except Exception as ex:
        fwd_info["stored_model_reference"] = {"error": str(ex)}
    results["forward_dec2026"] = fwd_info
    log("forward Dec rows", len(fwd), "filters rebuildable", False)

    # Headline: pooled OOS K=5 q=0.05 arm efron_and_feasible
    headline = pd.concat([tickets[("F1", 5, 0.05, "efron_and_feasible")],
                          tickets[("F2", 5, 0.05, "efron_and_feasible")]], ignore_index=True)
    preds = headline[["outcome", "date", "gid", "p_market", "p_model"]].copy()
    preds["outcome"] = preds["outcome"].astype(int)
    preds.to_csv(OUT_PREDS, index=False)
    claims = {
        "study_id": STUDY, "variant_id": "pooled_q05_k5_efron_and_feasible",
        "n": int(len(preds)), "hit_rate": float(preds.outcome.mean()),
        "roi_post_fee": float(headline["profit"].sum() / headline["capital"].sum()),
        "folds": [{
            "n_train_rows": folds[f]["n_train_rows"], "n_test_rows": folds[f]["n_test_rows"],
            "train_seasons": folds[f]["train_seasons"], "test_season": folds[f]["test_season"],
            "train_max_date": folds[f]["train_max_date"], "test_min_date": folds[f]["test_min_date"],
            "shared_gids": folds[f]["shared_gids"],
        } for f in ["F1", "F2"]],
    }
    with open(CLAIMS_JSON, "w") as fh:
        json.dump(clean(claims), fh, indent=2)
    blind_cmd = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
                 "--preds", OUT_PREDS, "--claimed", CLAIMS_JSON,
                 "--stake", "contract", "--bootstrap", str(B_BOOT), "--json"]
    br = subprocess.run(blind_cmd, capture_output=True, text=True)
    try:
        blind = json.loads(br.stdout)
    except Exception:
        blind = {"result": "PARSE_ERROR", "stdout": br.stdout[-1500:], "stderr": br.stderr[-1500:],
                 "returncode": int(br.returncode)}
    blind["_exit_code"] = int(br.returncode)
    with open(BLIND_JSON, "w") as fh:
        json.dump(clean(blind), fh, indent=2)
    results["blind_recompute"] = blind
    results["canonical_preds"] = {
        "path": STEM + "_preds.csv", "headline_slice": "pooled OOS q=0.05 K=5 efron_and_feasible tickets",
        "n": int(len(preds)), "roi_post_fee": claims["roi_post_fee"],
    }
    log("blind recompute", blind.get("result"), "rc", br.returncode)

    # Verdict / pre-registered gate
    test_by_id = {x["id"]: x for x in mult}
    passing = []
    for q in Q_LIST:
        for K in [2, 3, 5]:
            ok_folds = True
            for win in ["F1", "F2"]:
                d = results["folds"][win]["tickets"][f"{q:.2f}"][str(K)]["delta_vs_unfiltered"]["efron_and_feasible"]
                if (d.get("delta_roi_contract") is None or d["delta_roi_contract"] <= 0 or
                        d["game"]["ci95"][0] is None or d["game"]["ci95"][0] <= 0 or
                        d["date"]["ci95"][0] is None or d["date"]["ci95"][0] <= 0):
                    ok_folds = False
            po = results["pooled_oos"][f"{q:.2f}"][str(K)]["delta_vs_unfiltered"]["efron_and_feasible"]
            tst = test_by_id.get(f"pooled|q{q:.2f}|K{K}|efron_and_feasible_minus_unfiltered|roi_contract_gt0")
            ok = (ok_folds and po.get("delta_roi_contract") is not None and
                  po["delta_roi_contract"] > 0 and po["game"]["ci95"][0] is not None and
                  po["game"]["ci95"][0] > 0 and po["date"]["ci95"][0] is not None and
                  po["date"]["ci95"][0] > 0 and tst is not None and tst["q_bh"] <= 0.05)
            if ok:
                passing.append({"q": q, "K": int(K)})
    deployable_fix_pass = bool(len(passing) > 0)
    if deployable_fix_pass and blind.get("result") == "PROMOTE_OK":
        verdict_label = "DEPLOYABLE FIX"
    else:
        verdict_label = "NO EDGE" if not deployable_fix_pass else "NO EDGE"
    results["verdict"] = {
        "label": verdict_label,
        "deployable_fix_pass": deployable_fix_pass,
        "edge_gate_pass": False,
        "edge_gate_reason": "Historical prices are sportsbook proxies, not executable Kalshi asks; proxy ROI alone cannot earn EDGE.",
        "gate_definition": ("DEPLOYABLE FIX iff for at least one (q,K) with K in {2,3,5}, "
                            "efron_and_feasible minus unfiltered contract ROI > 0 and both game and date "
                            "cluster-bootstrap 95% CIs exclude 0 in F1, F2 and pooled, with pooled BH q <= 0.05 "
                            "and blind_recompute PROMOTE_OK."),
        "passing_q_K": passing,
        "headline_variant": "pooled_q05_k5_efron_and_feasible",
        "headline_n": int(len(headline)),
        "headline_roi_contract": float(headline["profit"].sum() / headline["capital"].sum()),
        "blind_recompute_result": blind.get("result"),
    }

    results["limitations"] = [
        "Historical prices are best sportsbook implied-probability proxies; proxy ROI cannot establish executable edge.",
        "Ticket combo ask is the product of leg asks and assumes independence; no same-game or cross-leg correlation is modeled beyond the cross-game constraint.",
        "Daily cross-game K=5 tickets are impossible on most dates because fs_nba_base has ~2.7 games/date; tickets sample cross-game legs across the fold test-season pool and are stratified to identical anchor dates across arms.",
        "Game-clustered bootstrap uses the anchor leg game; a ticket spans K games, so this approximates full multi-game clustering.",
        "The train-only feasible cell map validation slices are positive-claimed-edge candidates only (F1 uses 2023-24 OOF candidates, F2 uses 2023-24 OOF + 2024-25 honest F1 candidates), so the map reflects the candidate pool rather than all legs.",
        "The feasible-only arm restricts the leg pool to feasible price bands; it does not apply FBQ-135's top-q edge subsampling.",
        "Haircut sensitivity adds +1/+2/+3pp directly to the ticket combo ask, not to each leg ask.",
        "Dec 1-16 2026 real-ask panel lacks the approval and feasible-map features, so the stacked filter cannot be scored on executable asks.",
        "NBA has no 2026-27 rows in fs_nba_base, so primary walk-forward stops at F2 (2025-26).",
        "Multiplicity includes all arm ROI<=0 tests (all weightings) and all delta contract-ROI tests; many cells are correlated and underpowered.",
    ]

    def rel_paths(o):
        if isinstance(o, dict):
            return {k: rel_paths(v) for k, v in o.items()}
        if isinstance(o, list):
            return [rel_paths(v) for v in o]
        if isinstance(o, str):
            return o.replace("/workspace/master-betting/", "")
        return o
    results = rel_paths(results)
    with open(OUT_JSON, "w") as fh:
        json.dump(clean(results), fh, indent=2)
    log("wrote", OUT_JSON)

    write_report(results, folds, data, meta_info, cell_maps, results["multiplicity"], blind, verdict_label, passing)
    log("wrote", OUT_MD)

    # Disk hygiene: delete temporary variant pred files; keep canonical headline preds required as artifact.
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    log("done in %.1fs; verdict=%s; passing=%s; blind=%s" %
        (time.time() - T0, verdict_label, passing, blind.get("result")))


def write_report(results, folds, data, meta_info, cell_maps, mult, blind, verdict_label, passing):
    L = []
    A = L.append
    A("# FBQ-147 — Stack FBQ-134 Efron approval with FBQ-135 train-only bound-feasible cells in NBA tickets")
    A("")
    A("Pillar: betting_strategies | Parent studies: FBQ-134, FBQ-135, FBQ-112 | "
      f"Verdict: **{verdict_label}**")
    A("All numbers below come from `fbq147_efron_x_bound_feasible_tickets.py`; the JSON holds all headline numbers and CIs.")
    A("")
    A("## Hypothesis")
    A("Stack FBQ-134 Efron approval (+17.54pp at K=5) with FBQ-135 train-only bound-feasible cells "
      "(+2.23% at q=0.05) in K=1/2/3/5 NBA tickets. Test the intersection (Efron-approved AND bound-feasible) "
      "across K=1/2/3/5 across 4 arms (unfiltered, Efron-only, feasible-only, Efron AND feasible) for "
      f"q in {Q_LIST}, under contract, equal-ticket, equal-slate, and leave-top-5/10-dates-out weightings.")
    A("")
    A("## Data")
    A(f"- `fs_nba_base.parquet`: {data['rows_after_bad_date_exclusion']:,} NBA main-line props after excluding "
      f"{data['bad_date_rows_excluded']} rows dated 2026-11-28/29; season rows={data['season_rows']}; "
      f"season dates={data['season_dates']}.")
    A(f"- Rebuilt FBQ-074 primary LightGBM + logistic models and FBQ-074 meta_logit meta models with the exact "
      f"FBQ-112 code. Positive-claimed-edge candidates: 2023-24 OOF {data['positive_candidate_rows']['2023-24_oof']:,}, "
      f"2024-25 {data['positive_candidate_rows']['2024-25']:,}, 2025-26 {data['positive_candidate_rows']['2025-26']:,}.")
    A(f"- Approval rule: {data['approval_rule']}; thresholds F1={meta_info['F1_threshold']:.2f}, "
      f"F2={meta_info['F2_threshold']:.2f}; test approved/rejected "
      f"F1={folds['F1']['test_approved']:,}/{folds['F1']['test_rejected']:,}, "
      f"F2={folds['F2']['test_approved']:,}/{folds['F2']['test_rejected']:,}.")
    A(f"- Validation slices for the train-only feasible cell map: F1 = {data['validation_slices']['F1']['source']}; "
      f"F2 = {data['validation_slices']['F2']['source']}.")
    A(f"- FBQ-077 leak-free offset-GBDT rebuilt on fs_nba_base (over rows, no starter_pf/actuals): test dBrier vs fair "
      f"F1={meta_info['fbq077_fs_nba_base_rebuild']['F1']['test_dBrier_vs_fair_over']:+.6f}, "
      f"F2={meta_info['fbq077_fs_nba_base_rebuild']['F2']['test_dBrier_vs_fair_over']:+.6f}; "
      "its side probability is used as the ticket model probability.")
    A(f"- Historical prices are {data['historical_price_type']}. No SQLite database was opened. "
      "Nov 28-29 2026 rows are excluded everywhere.")
    A("")
    A("## Folds and pre-registered cell rule")
    A("| Fold | Train seasons | Test season | Train rows (dates) | Test rows (dates) | Shared gids | Meta threshold |")
    A("|---|---|---|---|---|---:|---:|")
    for f in ["F1", "F2"]:
        fm = folds[f]
        A(f"| {f} | {fm['train_seasons']} | {fm['test_season']} | {fm['n_train_rows']:,} "
          f"({fm['train_min_date']}..{fm['train_max_date']}) | {fm['n_test_rows']:,} "
          f"({fm['test_min_date']}..{fm['test_max_date']}) | {fm['shared_gids']} | "
          f"{fm['meta_logit_threshold']:.2f} |")
    A("")
    A("- Feasible cell (band b, q) iff `sqrt(max(dBrier_train,0)/q) >= mean_train_band(ask - fair + fee)`; "
      "10 equal-width ask bands; q grid " + str(Q_LIST) + ".")
    A("- Feasible-only arm restricts the leg pool to bands feasible for q from the fold's train-only map; "
      "Efron-only uses the FBQ-112 approved flag; Efron AND feasible is the intersection.")
    A("- K=1 singles use every leg in the arm pool exactly. K=2/3/5 use 200 deterministic-seed cross-game tickets "
      "per test date per arm (K legs from K distinct games; one anchor leg on the ticket date).")
    A("- Combo ask is the product of leg asks. Fee is exact Kalshi taker fee `ceil(7*a*(1-a))/100` per $1-face "
      "ticket. Primary ROI is contract ROI `sum(y-a-fee)/sum(a+fee)`; equal-ticket is `mean((y-a-fee)/(a+fee))`; "
      "equal-slate is the equal-weight mean of per-date contract ROI; leave-top-5/10-dates-out drops the 5/10 "
      "dates with the highest total profit then recomputes contract ROI.")
    A("- Haircut sensitivity adds +1/+2/+3pp to the ticket combo ask and recomputes exact fee and contract ROI.")
    A("")
    A("### Feasible cell maps from train folds")
    A("| Fold map | n validation | dBrier gain | bands | cells | feasible cells | feasible bands per q |")
    A("|---|---:|---:|---:|---:|---:|---|")
    for f in ["F1", "F2"]:
        cm = cell_maps[f]
        cm_by_q = {f"{q:.2f}": feasible_bands_for(cm, q) for q in Q_LIST}
        A(f"| {f} | {cm['n_validation']:,} | {cm['dBrier_gain_train']:+.6f} | {cm['n_bands']} | "
          f"{cm['n_cells']} | {cm['n_feasible']} | {cm_by_q} |")
    A("")
    A("## Results per season + pooled (proxy prices)")
    A("ROI is contract ROI unless noted; brackets are 95% cluster-bootstrap CIs [game; date]. "
      "Delta is arm minus unfiltered.")
    for win in ["F1", "F2", "pooled"]:
        block = results["folds"][win]["tickets"] if win != "pooled" else results["pooled_oos"]
        A(f"### {win}")
        A("| q | K | Arm | n tickets | mean ask | hit rate | ROI contract [game CI; date CI] | equal-ticket | "
          "equal-slate [game; date] | leave5 | leave10 | +1pp | +2pp | +3pp |")
        A("|---:|---:|---|---:|---:|---:|---|---:|---|---:|---:|---:|---:|---:|")
        for q in Q_LIST:
            qkey = f"{q:.2f}"
            for K in K_LIST:
                cell = block[qkey][str(K)]
                for arm in ARMS:
                    m = cell["arms"][arm]
                    if not m.get("n_tickets"):
                        A(f"| {q:.2f} | {K} | {arm} | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA |")
                        continue
                    A(f"| {q:.2f} | {K} | {arm} | {m['n_tickets']:,} | {m['mean_ask']:.4f} | "
                      f"{m['hit_rate']:.4f} | {fmt_pct(m['roi_contract'])} "
                      f"[{fmt_ci(m['roi_contract_ci95_game'])}; {fmt_ci(m['roi_contract_ci95_date'])}] | "
                      f"{fmt_pct(m['roi_equal_ticket'])} | {fmt_pct(m['roi_equal_slate'])} "
                      f"[{fmt_ci(m['roi_equal_slate_ci95_game'])}; {fmt_ci(m['roi_equal_slate_ci95_date'])}] | "
                      f"{fmt_pct(m['roi_leave5_contract'])} | {fmt_pct(m['roi_leave10_contract'])} | "
                      f"{fmt_pct(m['roi_contract_haircut_1pp'])} | {fmt_pct(m['roi_contract_haircut_2pp'])} | "
                      f"{fmt_pct(m['roi_contract_haircut_3pp'])} |")
        A("")
        A("#### Arm-minus-unfiltered contract ROI deltas")
        A("| q | K | Arm | delta ROI | game 95% CI | date 95% CI | p_cons | BH q | Holm p |")
        A("|---:|---:|---|---:|---|---|---:|---:|---:|")
        tests_by_id = {x["id"]: x for x in mult["tests"]}
        for q in Q_LIST:
            qkey = f"{q:.2f}"
            for K in K_LIST:
                cell = block[qkey][str(K)]
                for arm in ARMS[1:]:
                    d = cell["delta_vs_unfiltered"][arm]
                    if d.get("delta_roi_contract") is None:
                        continue
                    tid = f"{win}|q{q:.2f}|K{K}|{arm}_minus_unfiltered|roi_contract_gt0"
                    tst = tests_by_id.get(tid, {})
                    A(f"| {q:.2f} | {K} | {arm} | {fmt_pct(d['delta_roi_contract'])} | "
                      f"{fmt_ci(d['game']['ci95'])} | {fmt_ci(d['date']['ci95'])} | "
                      f"{fmt(d.get('p_cons'), 4)} | {fmt(tst.get('q_bh'), 4)} | {fmt(tst.get('p_holm'), 4)} |")
        A("")
    A("## Dec 2026 forward sanity check")
    f = results["forward_dec2026"]
    A(f"- NBA `kalshi_ask` Dec 1-16 2026 panel: {f['n_rows']:,} rows, {f['n_dates']} dates, {f['n_gids']} gids "
      f"({f['date_min']}..{f['date_max']}).")
    A(f"- Missing required columns for rebuild: {', '.join(f['missing_required_columns'])}.")
    A(f"- Both filters are unscorable on the forward panel: {f['reason']}")
    if "stored_model_reference" in f and "roi_post_fee" in f["stored_model_reference"]:
        sr = f["stored_model_reference"]
        A(f"- Stored-model reference only (not the filters): {sr['variant']}; n={sr['n']:,}, "
          f"hit rate={sr['hit_rate']:.4f}, mean ask={sr['mean_ask']:.4f}, post-fee proxy ROI={fmt_pct(sr['roi_post_fee'])}.")
    A("")
    A("## Multiplicity")
    A(f"- Registered tests: {mult['n_tests']} ({mult['n_arm_roi_tests']} arm ROI<=0 tests across all weightings + "
      f"{mult['n_delta_tests']} delta contract-ROI tests).")
    A(f"- BH q<=0.05: {mult['n_bh_sig']}; Holm p<=0.05: {mult['n_holm_sig']}; min BH q={fmt(mult['min_q_bh'], 5)}; "
      f"min Holm p={fmt(mult['min_holm'], 5)}.")
    A(f"- frozen_evaluator variants run: {results['frozen_evaluator']['n_variants']} "
      f"(all ok: {results['frozen_evaluator']['all_ok']}).")
    A(f"- Canonical predictions for the headline slice `pooled_q05_k5_efron_and_feasible` are in "
      f"`fbq147_efron_x_bound_feasible_tickets_preds.csv`; blind recompute result: **{blind.get('result')}** "
      f"(exit code {blind.get('_exit_code')}).")
    A("")
    A("## Verdict")
    v = results["verdict"]
    A(f"**{v['label']}.** Edge gate: false because historical prices are sportsbook proxies, not executable Kalshi asks. "
      f"Gate definition: {v['gate_definition']}")
    A(f"- Passing (q,K) for efron_and_feasible-minus-unfiltered: {v['passing_q_K']}.")
    A(f"- Headline slice `pooled_q05_k5_efron_and_feasible`: n={v['headline_n']:,}, "
      f"post-fee proxy ROI={fmt_pct(v['headline_roi_contract'])}; blind recompute result={v['blind_recompute_result']}.")
    A("")
    A("## Why it worked or failed")
    A("See the tables above: the pooled and per-fold deltas show whether the Efron approval filter and the "
      "train-only bound-feasible band restriction add ROI in multi-leg tickets. Because historical prices are "
      "sportsbook implied-probability proxies, no positive proxy ROI can be promoted to EDGE regardless of the "
      "CI and multiplicity results. Any DEPLOYABLE FIX label requires the pre-registered cross-fold delta gate to pass.")
    A("")
    A("## Limitations")
    for x in results["limitations"]:
        A(f"- {x}")
    A("")
    A("## 5-line summary")
    hp = results["pooled_oos"]["0.05"]["5"]
    hd = hp["delta_vs_unfiltered"]["efron_and_feasible"]
    hm = hp["arms"]["efron_and_feasible"]
    A(f"1. OOS metric: pooled q=0.05 K=5 efron_and_feasible post-fee proxy ROI "
      f"{fmt_pct(hm.get('roi_contract'))} (n={hm.get('n_tickets', 0):,}) vs unfiltered "
      f"{fmt_pct(hp['arms']['unfiltered'].get('roi_contract'))} (n={hp['arms']['unfiltered'].get('n_tickets', 0):,}); "
      f"delta {fmt_pct(hd.get('delta_roi_contract'))}.")
    A(f"2. 95% CI: headline game {fmt_ci(hm.get('roi_contract_ci95_game'))} / date "
      f"{fmt_ci(hm.get('roi_contract_ci95_date'))}; delta game {fmt_ci((hd.get('game') or {}).get('ci95'))} / "
      f"date {fmt_ci((hd.get('date') or {}).get('ci95'))}.")
    A(f"3. Mechanism: Efron approval and train-only feasible bands are stacked in K=1/2/3/5 tickets; "
      f"feasible bands per q F1={ {f'{q:.2f}': feasible_bands_for(cell_maps['F1'], q) for q in Q_LIST} }, "
      f"F2={ {f'{q:.2f}': feasible_bands_for(cell_maps['F2'], q) for q in Q_LIST} }.")
    A(f"4. Verdict: **{v['label']}**; {mult['n_tests']} tests, min BH q={fmt(mult['min_q_bh'], 5)}, "
      f"min Holm p={fmt(mult['min_holm'], 5)}; blind recompute {blind.get('result')}.")
    A("5. Artifacts: `fbq147_efron_x_bound_feasible_tickets.py`, "
      "`fbq147_efron_x_bound_feasible_tickets.json`, `fbq147_efron_x_bound_feasible_tickets.md`, "
      "`fbq147_efron_x_bound_feasible_tickets_preds.csv`; compact evaluator JSONs in `fbq147_work/eval/`.")
    A("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":
    main()
