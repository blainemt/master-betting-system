#!/usr/bin/env python3
"""FBQ-251: FBQ-220 G_BOTH_Q80 epistemic+conformal gate on staggered C(N,2)/C(N,3)
round-robins, 2-stage rollovers (25%/50% profit banking) and taker singles under
Kalshi real-ask surcharge stress.

Research only. Read-only derived parquet inputs; no SQLite opened, no bets or
trading APIs, no credential files. Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logit
from scipy.stats import poisson, norm
from sklearn.neural_network import MLPClassifier
import lightgbm as lgb
import xgboost as xgb
import catboost as cb

warnings.filterwarnings("ignore")

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
STUDY = "FBQ-251"
SEED = 20261222
B_CI = 1000
B_PATHS = 5000
P_LO, P_HI = 0.80, 0.99
K_OOF = 3

LEGS = HERE / "fs_parlay_legs.parquet"
FWD = HERE / "fs_parlay_forward_legs.parquet"
NBA2324 = HERE / "fs_parlay_part_nba_2023-24_scored.parquet"
NFLSC = HERE / "fs_parlay_scored_nfl.parquet"
NHLSC = HERE / "fs_parlay_scored_nhl.parquet"
FBQ215 = HERE / "fbq215_real_ask_calibration_bridge.json"
FBQ233 = HERE / "fbq233_round_robin_vs_rollover_portfolios.json"
OUT_JSON = HERE / "fbq251_epistemic_gated_rr_vs_rollover_askgap_stress.json"
OUT_MD = HERE / "fbq251_epistemic_gated_rr_vs_rollover_askgap_stress.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq251_work"
GATED = WORK / "gated_legs.parquet"
GATE_META = WORK / "gate_meta.json"

PORT_P_MIN = 0.90           # FBQ-220 high-confidence boundary (F3 p_prior max <0.95)
PORT_P_ENS_MIN = 0.90
STAKE_FRACTION = 0.10
MIN_BET = 1.0
RUIN_LEVEL = 1.0
START_W = 10.0
FEE_RATE_TAKER = 0.07
ROLL_STAGE_BAND = (5.0, 15.0)
ROLL_BANK_VARIANTS = [0.0, 0.25, 0.50]
THRESHOLDS = [2, 3, 4]
N_ENUM_LEGS = 20
PREFIX_CAP = 1200
DELTA_GRID_POINTS = [0.0, 0.005, 0.010, 0.015, 0.020]
DELTA_NAMES = {0.0: "d0", 0.005: "d0p5c", 0.010: "d1p0c", 0.015: "d1p5c",
               0.020: "d2p0c"}

FAMILIES = ["xgb", "lgbm", "cat", "mlp"]
MARKETS = ["pts", "reb", "ast", "tpm", "player_receptions",
           "player_rush_yds", "player_reception_yds",
           "player_points", "player_shots_on_goal"]
FCOLS = [
    "f_mean", "f_sd", "f_z", "f_ewm5_stat", "f_ewm5_usage", "f_toi",
    "f_rate_prior", "f_rate_prior3", "f_pp_toi", "f_pp_share", "f_shifts",
    "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
    "f_spread", "f_total", "f_implied", "f_abs_spread", "f_wind", "f_temp",
    "f_rest_days", "f_b2b", "f_travel", "f_n_prior", "f_alt_line",
    "f_prior_over", "f_target_share", "f_wopr", "f_snap", "f_route",
    "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_backup",
    "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_early",
    "f_min_games", "f_home_games", "f_away_games", "f_home_cont", "f_away_cont",
    "f_team_gf10", "f_team_ga10", "f_close_ml", "f_close_tot",
]
BASE = [
    "p_prior", "logit_p_prior", "fair", "logit_fair", "ask", "logit_ask",
    "edge_fair_logit", "edge_fair_raw", "edge_ask_logit",
    "line", "abs_line", "alt_dist", "side_yes",
    "sport_NBA", "sport_NHL", "sport_NFL",
] + ["mkt_" + m for m in MARKETS]
FEATURES = BASE + FCOLS


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=1, allow_nan=False)


def clip_prob(p, lo=1e-4):
    return np.clip(np.asarray(p, float), lo, 1.0 - lo)


def fee_taker(p):
    p = np.asarray(p, float)
    return np.ceil(FEE_RATE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker(p):
    p = np.asarray(p, float)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def is_bad_date(s):
    s = str(s)
    return s in ("2026-11-28", "2026-11-29") or s[5:] in ("11-28", "11-29")


# ---------------- FBQ-220 panel / models ----------------
def tail_prob(kind, mu, line, sigma=None, alpha=0.0):
    k = np.floor(line + 1.0).astype(int)
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    if kind == "poisson":
        p = poisson.sf(k - 1, mu)
    elif kind == "nb2" and alpha and alpha > 1e-4:
        n = 1.0 / alpha
        p = nbinom.sf(k - 1, n, 1.0 / (1.0 + alpha * mu))
    else:
        sig = np.clip(np.asarray(sigma, float), 1e-3, None)
        p = 1.0 - norm.cdf((line - mu) / sig)
    return np.clip(p, 1e-6, 1 - 1e-6)


def prior_over(sport, market, line, df):
    if sport == "NBA":
        mu = df["f_mean"].to_numpy(float)
        sd = df["f_sd"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, line)
        sd = np.where(np.isfinite(sd) & (sd > 0.2), sd,
                      np.maximum(1.0, 0.45 * np.maximum(mu, 1.0)))
        if market in ("tpm", "player_threes"):
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line, sigma=sd)
    if sport == "NFL":
        mu = df["f_ewm5_stat"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, np.maximum(line, 1.0))
        if market == "player_receptions":
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line,
                         sigma=np.maximum(0.65 * np.maximum(mu, 1.0), 6.0))
    if sport == "NHL":
        toi = df["f_toi"].to_numpy(float)
        toi = np.where(np.isfinite(toi), toi, 15.0)
        rate = df["f_rate_prior"].to_numpy(float)
        rate = np.where(np.isfinite(rate), rate, 1.0)
        mu = np.maximum(rate * np.clip(toi, 1.0, 40.0) / 60.0, 0.03)
        return tail_prob("poisson", mu, line)
    return np.full(len(df), np.nan)


def add_features(df):
    df = df.copy()
    for c in FCOLS:
        if c not in df.columns:
            df[c] = np.nan
    df["p_prior"] = pd.to_numeric(df["p_prior"], errors="coerce").astype(float)
    lp = logit(clip_prob(df["p_prior"]))
    lf = logit(clip_prob(pd.to_numeric(df["fair"], errors="coerce").fillna(0.5)))
    la = logit(clip_prob(pd.to_numeric(df["ask"], errors="coerce").fillna(0.5)))
    df["logit_p_prior"] = lp
    df["logit_fair"] = lf
    df["logit_ask"] = la
    df["edge_fair_logit"] = lp - lf
    df["edge_fair_raw"] = df["p_prior"] - pd.to_numeric(df["fair"], errors="coerce")
    df["edge_ask_logit"] = lp - la
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["abs_line"] = df["line"].abs()
    df["alt_dist"] = pd.to_numeric(df["alt_dist"], errors="coerce")
    df["side_yes"] = (df["side"].astype(str) == "YES").astype(float)
    for sp in ["NBA", "NHL", "NFL"]:
        df["sport_" + sp] = (df["sport"].astype(str) == sp).astype(float)
    for m in MARKETS:
        df["mkt_" + m] = (df["market"].astype(str) == m).astype(float)
    df["x"] = logit(np.clip(df["p_prior"].to_numpy(float), 0.5, 0.999))
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    for c in ("season", "date", "gid", "sport", "market"):
        df[c] = df[c].astype(str)
    return df


def build_panels():
    cols = ["leg_id", "sport", "season", "date", "gid", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source"] + FCOLS
    legs = pd.read_parquet(LEGS, columns=list(dict.fromkeys(cols)))
    legs = legs[legs["sport"].isin(["NBA", "NHL", "NFL"])].copy()
    legs = legs[~legs["date"].astype(str).map(is_bad_date)].copy()
    parts = []
    for f in (NBA2324, NFLSC, NHLSC):
        d = pd.read_parquet(f, columns=["leg_id", "p_prior"]).dropna(
            subset=["p_prior"]).drop_duplicates("leg_id")
        parts.append(d)
    sc = pd.concat(parts).drop_duplicates("leg_id")
    legs = legs.merge(sc, on="leg_id", how="left")
    legs["p_prior"] = pd.to_numeric(legs["p_prior"], errors="coerce").astype(float)
    miss = legs["p_prior"].isna()
    if miss.any():
        for sp in ["NBA", "NFL", "NHL"]:
            m = miss & (legs["sport"] == sp)
            if not m.any():
                continue
            d = legs.loc[m]
            p_over = np.full(len(d), np.nan)
            for mk in d["market"].unique():
                mm = (d["market"] == mk).to_numpy()
                p_over[mm] = prior_over(sp, mk, d["line"].to_numpy(float)[mm],
                                        d.iloc[mm])
            p_side = np.where(d["side"].to_numpy() == "YES", p_over, 1.0 - p_over)
            legs.loc[m, "p_prior"] = p_side
    panel = legs[(legs["p_prior"] >= P_LO) & (legs["p_prior"] <= P_HI) &
                 legs["hit"].notna() & np.isfinite(legs["p_prior"])].copy()
    panel = add_features(panel)
    for c in ("season", "date", "gid", "sport", "market"):
        panel[c] = panel[c].astype(str)

    fmap = {"NBA": {"points": "pts", "rebounds": "reb", "assists": "ast",
                    "threes": "tpm"},
            "NHL": {"points": "player_points",
                    "shots_on_goal": "player_shots_on_goal"}}
    fwd = pd.read_parquet(FWD)
    fwd = fwd[~fwd["date"].astype(str).map(is_bad_date)].copy()
    fwd = fwd[fwd["sport"].isin(["NBA", "NHL"])].copy()
    fwd["market"] = [fmap.get(s, {}).get(m, m)
                     for s, m in zip(fwd["sport"], fwd["market"])]
    fwd["p_prior"] = pd.to_numeric(fwd["f_p_model"], errors="coerce").astype(float)
    fwd = fwd[(fwd["p_prior"] >= P_LO) & (fwd["p_prior"] <= P_HI) &
              fwd["hit"].notna() & fwd["ask"].notna() & fwd["fair"].notna()].copy()
    fwd = fwd[(fwd["date"].astype(str) >= "2026-12-01") &
              (fwd["date"].astype(str) <= "2026-12-16")].copy()
    for c in FCOLS:
        if c not in fwd.columns:
            fwd[c] = np.nan
    fwd = add_features(fwd)
    if "leg_id" not in fwd.columns:
        fwd["leg_id"] = [f"fwd_{i}" for i in range(len(fwd))]
    log("panel hist", len(panel), "fwd Dec NBA/NHL", len(fwd))
    return panel, fwd


def make_matrices(fit_df, pred_df):
    tr = fit_df[FEATURES].apply(pd.to_numeric, errors="coerce")
    te = pred_df[FEATURES].apply(pd.to_numeric, errors="coerce")
    med = tr.median(numeric_only=True)
    tr = tr.fillna(med).fillna(0.0)
    te = te.fillna(med).fillna(0.0)
    return tr.to_numpy(float), te.to_numpy(float)


def fit_families(fit_df, pred_df, seed=SEED):
    Xtr, Xte = make_matrices(fit_df, pred_df)
    ytr = fit_df["hit"].to_numpy(int)
    preds = {}
    specs = {
        "xgb": lambda: xgb.XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
            tree_method="hist", eval_metric="logloss",
            n_jobs=4, random_state=seed),
        "lgbm": lambda: lgb.LGBMClassifier(
            n_estimators=300, num_leaves=31, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, min_child_samples=50,
            reg_lambda=1.0, n_jobs=4, random_state=seed, verbose=-1),
        "cat": lambda: cb.CatBoostClassifier(
            iterations=400, depth=5, learning_rate=0.05, l2_leaf_reg=3.0,
            loss_function="Logloss", verbose=0, allow_writing_files=False,
            random_seed=seed, thread_count=4),
    }
    for name, maker in specs.items():
        t0 = time.perf_counter()
        clf = maker()
        clf.fit(Xtr, ytr)
        preds[name] = clip_prob(clf.predict_proba(Xte)[:, 1])
        log("    family", name, round(time.perf_counter() - t0, 2))
    t0 = time.perf_counter()
    mu = Xtr.mean(axis=0); sd = Xtr.std(axis=0)
    sd = np.where(sd > 1e-6, sd, 1.0)
    Ztr = (Xtr - mu) / sd; Zte = (Xte - mu) / sd
    mlp = MLPClassifier(hidden_layer_sizes=(64, 32), activation="relu",
                        solver="adam", alpha=1e-3, batch_size=1024,
                        learning_rate_init=1e-3, max_iter=50,
                        early_stopping=True, validation_fraction=0.1,
                        n_iter_no_change=5, random_state=seed)
    mlp.fit(Ztr, ytr)
    preds["mlp"] = clip_prob(mlp.predict_proba(Zte)[:, 1])
    log("    family mlp", round(time.perf_counter() - t0, 2))
    return preds


def fit_simplex_weights(P_cols, y, loss="ll"):
    P = np.clip(np.asarray(P_cols, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    K = P.shape[1]
    def obj(w):
        p = P @ w
        if loss == "brier":
            return float(np.mean((p - y) ** 2))
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    cons = [{"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)}]
    res = minimize(obj, np.full(K, 1.0 / K), method="SLSQP",
                   bounds=[(0, 1)] * K, constraints=cons,
                   options={"maxiter": 300, "ftol": 1e-10})
    cand = np.clip(res.x, 0, 1)
    return cand / cand.sum() if cand.sum() > 0 else np.full(K, 1.0 / K)


def date_blocks(dates, K=K_OOF):
    d = np.asarray(dates, dtype=str)
    u = np.sort(np.unique(d))
    edges = np.linspace(0, len(u), K + 1).astype(int)
    out = np.zeros(len(d), int)
    for k in range(K):
        if edges[k] < edges[k + 1]:
            sel = (d >= u[edges[k]]) & (d < u[edges[k + 1]]) if k < K - 1 \
                else (d >= u[edges[k]])
            out[sel] = k
    return out


def pava_blocks(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    order = np.argsort(p, kind="mergesort")
    p, y = p[order], y[order]
    ux, inv = np.unique(p, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(ux)).astype(float)
    sm = np.bincount(inv, weights=y, minlength=len(ux))
    lo, hi, csum, ccnt = [], [], [], []
    for i in range(len(ux)):
        sy, ct = sm[i], cnt[i]
        while csum and csum[-1] / ccnt[-1] > sy / ct + 1e-15:
            lo.pop(); hi.pop()
            sy += csum.pop(); ct += ccnt.pop()
        lo.append(i); hi.append(i); csum.append(sy); ccnt.append(ct)
    lo = np.asarray(lo, int); hi = np.asarray(hi, int)
    csum = np.asarray(csum, float); ccnt = np.asarray(ccnt, float)
    return {"ux": ux, "mins": ux[lo], "maxs": ux[hi],
            "csum": csum, "ccnt": ccnt, "means": csum / ccnt}


def venn_predict_one(blocks, xv, y_new):
    mins, maxs = blocks["mins"], blocks["maxs"]
    csum, ccnt, means = blocks["csum"], blocks["ccnt"], blocks["means"]
    nb = len(means)
    b = int(np.searchsorted(maxs, xv, side="left"))
    if b < nb and xv >= mins[b]:
        sy = csum[b] + y_new; ct = ccnt[b] + 1.0
        left, right = b - 1, b + 1
    else:
        sy = float(y_new); ct = 1.0
        left, right = b - 1, b
    while True:
        m = sy / ct
        if left >= 0 and means[left] > m + 1e-14:
            sy += csum[left]; ct += ccnt[left]; left -= 1; continue
        if right < nb and m > means[right] - 1e-14:
            sy += csum[right]; ct += ccnt[right]; right += 1; continue
        break
    return sy / ct


def venn_width(blocks, x):
    xr = np.round(np.asarray(x, float), 4)
    ux = np.unique(xr)
    p0u = np.array([venn_predict_one(blocks, v, 0.0) for v in ux])
    p1u = np.array([venn_predict_one(blocks, v, 1.0) for v in ux])
    idx = np.searchsorted(ux, xr)
    p0 = p0u[idx]; p1 = p1u[idx]
    return np.maximum(p0, p1) - np.minimum(p0, p1)


def fit_gate_fold(fold_name, tr, te):
    log(f"{fold_name}: train={len(tr)} test={len(te)}")
    blocks = date_blocks(tr["date"].to_numpy())
    P_oof = np.full((len(tr), len(FAMILIES)), np.nan)
    for k in range(K_OOF):
        m = blocks == k
        if m.sum() == 0:
            continue
        Pk = fit_families(tr.loc[~m], tr.loc[m], seed=SEED + 10 + k)
        for j, fam in enumerate(FAMILIES):
            P_oof[m, j] = Pk[fam]
    ok = np.isfinite(P_oof).all(axis=1)
    y_oof = tr["hit"].to_numpy(float)[ok]
    P_ok = P_oof[ok]
    lam_ll = fit_simplex_weights(P_ok, y_oof, "ll")
    log(f"{fold_name}: OOF weights ll", np.round(lam_ll, 3))
    preds = fit_families(tr, te, seed=SEED)
    pmat = np.column_stack([preds[f] for f in FAMILIES])
    p_prim = clip_prob(pmat @ lam_ll)
    sig_oof = P_ok.std(axis=1, ddof=0)
    p_oof_ens = clip_prob(P_ok @ lam_ll)
    vb = pava_blocks(p_oof_ens, y_oof)
    va_oof = venn_width(vb, p_oof_ens)
    sig_test = pmat.std(axis=1, ddof=0)
    va_test = venn_width(vb, p_prim)
    q = 0.80
    sig_q = float(np.quantile(sig_oof, q))
    va_q = float(np.quantile(va_oof, q))
    keep = (sig_test <= sig_q) & (va_test <= va_q)
    out = te.copy()
    out["p_ens"] = p_prim
    out["sigma_ens"] = sig_test
    out["va_width"] = va_test
    out["gate_keep"] = keep
    ask = pd.to_numeric(out["ask"], errors="coerce").to_numpy(float)
    out["fee_taker"] = fee_taker(np.clip(ask, 0, 1))
    out["accepted"] = keep & np.isfinite(ask) & (
        p_prim > ask + out["fee_taker"].to_numpy(float))
    meta = {
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "train_date_min": str(tr.date.min()), "train_date_max": str(tr.date.max()),
        "test_date_min": str(te.date.min()), "test_date_max": str(te.date.max()),
        "stack_weights_ll": dict(zip(FAMILIES, [float(x) for x in lam_ll])),
        "sigma_q80": sig_q, "va_width_q80": va_q,
        "n_kept": int(keep.sum()),
        "n_accepted": int(out["accepted"].sum()),
        "n_dates_with_accepted": int(out.loc[out["accepted"], "date"].nunique()),
    }
    return out, meta


def run_gate_stage():
    WORK.mkdir(exist_ok=True)
    panel, fwd = build_panels()
    folds = {}
    metas = {}
    for f in [("F1_2024-25", ["2023-24"], "2024-25"),
              ("F2_2025-26", ["2023-24", "2024-25"], "2025-26")]:
        name, train_s, test_s = f
        tr = panel[panel.season.isin(train_s)].copy()
        te = panel[panel.season == test_s].copy()
        assert set(tr.gid).isdisjoint(set(te.gid)), "gid overlap " + name
        assert str(tr.date.max()) < str(te.date.min()), "chronology " + name
        te_g, meta = fit_gate_fold(name, tr, te)
        te_g["fold"] = name
        folds[name] = te_g
        metas[name] = meta
    # F3 zero-refit: train all historical seasons, predict Dec 2026 real asks
    te_g, meta = fit_gate_fold("F3_Dec2026", panel.copy(), fwd.copy())
    te_g["fold"] = "F3_Dec2026"
    folds["F3_Dec2026"] = te_g
    metas["F3_Dec2026"] = meta
    keep_cols = ["fold", "leg_id", "sport", "season", "date", "gid", "market",
                 "side", "line", "ask", "fair", "hit", "p_prior", "p_ens",
                 "sigma_ens", "va_width", "fee_taker", "gate_keep", "accepted"]
    allg = pd.concat([folds[k][keep_cols] for k in folds], ignore_index=True)
    allg["leg_id"] = allg["leg_id"].astype(str)
    allg.to_parquet(GATED, index=False)
    write_json({"folds": metas, "universe_rule": f"p_prior >= {PORT_P_MIN} and p_ens >= {PORT_P_ENS_MIN}"}, GATE_META)
    log("wrote", GATED)
    for fn in folds:
        g = allg[allg.fold == fn]
        acc = g[g.accepted]
        hi = acc[(acc.p_prior >= PORT_P_MIN) & (acc.p_ens >= PORT_P_ENS_MIN)]
        cnt = hi.groupby("date").size()
        log(fn, "accepted", len(acc), "accepted p>=.95", len(hi),
            "dates", len(cnt), "N>=2", int((cnt >= 2).sum()),
            "N>=3", int((cnt >= 3).sum()), "N>=4", int((cnt >= 4).sum()),
            "N>=5", int((cnt >= 5).sum()), "maxN", int(cnt.max()) if len(cnt) else 0,
            "medianN", float(cnt.median()) if len(cnt) else 0)
    return allg, metas


# ---------------- Portfolio construction ----------------
def get_deltas():
    d215 = json.load(open(FBQ215))
    fa = d215["data_audit"]["fs_parlay_forward_legs"]
    gap = fa["overall_gap"]
    q50, q75, q90 = float(gap["p50"]), float(gap["p75"]), float(gap["p90"])
    names = {
        0.0: "d0", 0.005: "d0p5c", 0.010: "d1p0c", 0.015: "d1p5c",
        0.020: "d2p0c", q50: "FBQ215_Q50", q75: "FBQ215_Q75",
        q90: "FBQ215_Q90",
    }
    deltas = [0.0, 0.005, 0.010, 0.015, 0.020, q50, q75, q90]
    # unique preserving order
    uniq = []
    for d in deltas:
        if not any(abs(d - u) < 1e-12 for u in uniq):
            uniq.append(d)
    nmap = {}
    for d in uniq:
        for k, v in names.items():
            if abs(d - k) < 1e-12:
                nmap[d] = v; break
    nba_row = next(r for r in d215["data_audit"]["gap_by_sport"]
                   if r.get("sport") == "NBA")
    return uniq, nmap, {"q50": q50, "q75": q75, "q90": q90,
                        "nba": nba_row}


ARCH_NAMES = ["taker_singles", "rr_c2_stagger", "rr_c3_stagger",
              "rollover_2stage", "rollover_2stage_bank25",
              "rollover_2stage_bank50"]


def stage_ticket(day, delta):
    """Best prefix of score-ranked legs whose nominal multiple is in 5-15x."""
    if len(day) == 0:
        return None
    ranked = day.sort_values(["score", "p_ens", "ask"],
                             ascending=[False, False, True])
    ask = np.clip(ranked.ask.to_numpy(float) + delta, 0.001, 0.999)
    hit = ranked.hit.to_numpy(float)
    score = ranked.score.to_numpy(float)
    gid = ranked.gid.astype(str).to_numpy()
    lo, hi = ROLL_STAGE_BAND
    target = math.sqrt(lo * hi)
    log_mult = 0.0
    best = None
    idx = []
    for i in range(len(ranked)):
        a = ask[i]
        if not (0 < a < 1):
            continue
        idx.append(i)
        log_mult += -math.log(a)
        mult = math.exp(log_mult)
        if lo <= mult <= hi:
            err = abs(math.log(mult / target))
            if best is None or err < best["err"]:
                best = {"idx": list(idx), "mult": mult, "err": err}
        if mult > hi:
            break
    if best is None:
        return None
    ii = best["idx"]
    c = ask[ii] + fee_taker(ask[ii])
    cost = float(np.prod(c))
    payout = 1.0 / cost  # per $1 staked, all legs hit
    return {"hit": bool(hit[ii].min() > 0.5), "payout": payout,
            "nominal": best["mult"], "score": float(score[ii].min()),
            "gids": sorted(set(gid[ii].tolist())), "n_legs": int(len(ii))}


def rr_mean_roi(hit, cost, k):
    n = len(hit)
    if n < k:
        return None, 0
    x = hit / cost
    if k == 2:
        S1 = x.sum(); S2 = (x * x).sum()
        e = 0.5 * (S1 * S1 - S2)
        comb = n * (n - 1) / 2
    elif k == 3:
        S1 = x.sum(); S2 = (x * x).sum(); S3 = (x ** 3).sum()
        e = (S1 ** 3 - 3 * S1 * S2 + 2 * S3) / 6.0
        comb = n * (n - 1) * (n - 2) / 6
    else:
        raise ValueError
    return float(e / comb - 1.0), int(round(comb))


def build_units(frame, threshold, arch, delta, need_prefix=True):
    """Return list of unit dicts for one fold x threshold x arch x delta."""
    df = frame.copy()
    df = df.sort_values(["date", "score", "p_ens", "ask"],
                        ascending=[True, False, False, True])
    df["ask_eff"] = np.clip(df.ask.to_numpy(float) + delta, 0.001, 0.999)
    df["fee"] = fee_taker(df.ask_eff.to_numpy(float))
    df["cost"] = df.ask_eff.to_numpy(float) + df.fee.to_numpy(float)
    df["score"] = df.p_ens.to_numpy(float) - df.cost.to_numpy(float)

    if arch.startswith("taker_singles") or arch.startswith("rr_"):
        k = 1 if arch == "taker_singles" else (2 if arch == "rr_c2_stagger" else 3)
        units = []
        for d, day in df.groupby("date", sort=True):
            n = len(day)
            if n < max(threshold, k):
                continue
            ask_e = day.cost.to_numpy(float)
            hit = day.hit.to_numpy(float)
            p_ens = day.p_ens.to_numpy(float)
            gids = sorted(day.gid.astype(str).unique().tolist())
            sc = day.score.to_numpy(float)
            if k == 1:
                tr = hit / ask_e - 1.0
                slate_roi = float(np.mean(tr))
                T_all = n
                order = np.argsort(-sc, kind="stable")
                tr_sorted = tr[order]
                prefix = np.concatenate([[0.0], np.cumsum(tr_sorted[:PREFIX_CAP])])
                sum_all = float(tr.sum())
            else:
                slate_roi, T_all = rr_mean_roi(hit, ask_e, k)
                prefix = np.array([0.0])
                if need_prefix:
                    # enumerate top tickets among top min(n, N_ENUM_LEGS) legs
                    order_legs = np.argsort(-sc, kind="stable")[:min(n, N_ENUM_LEGS)]
                    combos = list(itertools.combinations(order_legs, k))
                    if combos:
                        ci = np.asarray(combos, dtype=int)
                        cost_c = np.prod(ask_e[ci], axis=1)
                        hit_c = hit[ci].min(axis=1)
                        prob_c = np.prod(p_ens[ci], axis=1)
                        tr = hit_c / cost_c - 1.0
                        ts = prob_c - cost_c
                        order = np.argsort(-ts, kind="stable")
                        tr_sorted = tr[order]
                        cap = min(len(tr_sorted), PREFIX_CAP)
                        prefix = np.concatenate([[0.0], np.cumsum(tr_sorted[:cap])])
                sum_all = slate_roi * T_all
            units.append({
                "date": str(d), "gids": gids, "N": int(n),
                "slate_roi": float(slate_roi), "T_all": int(T_all),
                "sum_all": float(sum_all), "prefix": prefix,
            })
        return units

    # rollover
    stage = {}
    for d, day in df.groupby("date", sort=True):
        if len(day) < threshold:
            continue
        stage[str(d)] = stage_ticket(day, delta)
    dates = sorted(stage.keys())
    pairs = [(dates[i], dates[i + 1]) for i in range(0, len(dates) - 1, 2)]
    bank = 0.0
    if arch == "rollover_2stage_bank25":
        bank = 0.25
    elif arch == "rollover_2stage_bank50":
        bank = 0.50
    units = []
    for d1, d2 in pairs:
        a, b = stage[d1], stage[d2]
        if a is None or b is None:
            continue
        M1, M2 = a["payout"], b["payout"]
        if not a["hit"]:
            roi = -1.0
        else:
            if bank == 0.0:
                roi = M1 * M2 - 1.0 if b["hit"] else -1.0
            else:
                bank_amt = bank * (M1 - 1.0)
                roll = M1 - bank_amt
                roi = (bank_amt + roll * M2 - 1.0) if b["hit"] else (bank_amt - 1.0)
        gids = sorted(set(a["gids"]) | set(b["gids"]))
        r = float(roi)
        units.append({
            "date": f"{d1}|{d2}", "gids": gids,
            "N": int(a["n_legs"] + b["n_legs"]),
            "slate_roi": r, "T_all": 1, "sum_all": r,
            "prefix": np.array([0.0, r]),
        })
    return units


def roi_point_only(frame, threshold, arch, delta):
    units = build_units(frame, threshold, arch, delta, need_prefix=False)
    if not units:
        return None, 0, None
    r = np.array([u["slate_roi"] for u in units], float)
    return float(r.mean()), len(r), (float(r.mean() / r.std(ddof=1) * math.sqrt(len(r)))
                                    if len(r) > 1 and r.std(ddof=1) > 0 else None)


# ---------------- inference / simulation ----------------
def clustered_bootstrap(unit_rois, unit_dates, unit_gids, seed, B=B_CI):
    roi = np.asarray(unit_rois, dtype=float)
    point = float(np.mean(roi))
    dates = sorted(set(unit_dates))
    date_ix = {d: i for i, d in enumerate(dates)}
    u_date = np.asarray([date_ix[d] for d in unit_dates], dtype=int)
    games = sorted({g for gs in unit_gids for g in gs})
    game_ix = {g: i for i, g in enumerate(games)}
    u_games = [[game_ix[g] for g in gs] for gs in unit_gids]
    rng = np.random.default_rng(seed)
    db = np.empty(B); gb = np.empty(B)
    for b in range(B):
        wd = rng.multinomial(len(dates), np.full(len(dates), 1.0 / len(dates)))
        dw = wd[u_date].astype(float)
        db[b] = float(np.dot(dw, roi) / dw.sum()) if dw.sum() else point
        wg = rng.multinomial(len(games), np.full(len(games), 1.0 / len(games)))
        gw = np.asarray([float(np.mean(wg[ix])) if ix else 1.0 for ix in u_games])
        gb[b] = float(np.dot(gw, roi) / gw.sum()) if gw.sum() else point
    return {
        "n_units": int(len(roi)), "n_dates": int(len(dates)),
        "n_games": int(len(games)), "roi": point,
        "ci_date": [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))],
        "ci_game": [float(np.percentile(gb, 2.5)), float(np.percentile(gb, 97.5))],
        "p_date_gt0": float((np.count_nonzero(db <= 0) + 1) / (B + 1)),
        "p_game_gt0": float((np.count_nonzero(gb <= 0) + 1) / (B + 1)),
        "db": db, "gb": gb,
    }


def simulate_paths(units, W0, seed, B=B_PATHS):
    D = len(units)
    if D == 0:
        return None
    T_all = np.array([u["T_all"] for u in units], int)
    sums = np.array([u["sum_all"] for u in units], float)
    slate_roi = np.array([u["slate_roi"] for u in units], float)
    prefix_list = [u["prefix"] for u in units]
    max_len = max(len(p) for p in prefix_list)
    Kmax = max_len - 1
    prefix = np.zeros((D, Kmax + 1), dtype=float)
    for i, p in enumerate(prefix_list):
        prefix[i, :len(p)] = p
        if len(p) < Kmax + 1:
            # beyond enumerated exact tickets, extend with linear all-ticket mean
            kk = np.arange(len(p), Kmax + 1)
            prefix[i, len(p):] = p[-1] + (kk - (len(p) - 1)) * slate_roi[i]
    rng = np.random.default_rng(seed)
    W = np.full(B, float(W0))
    peak = W.copy(); maxdd = np.zeros(B)
    ruin = np.zeros(B, dtype=bool)
    sampled = np.empty((D, B), dtype=float)
    for t in range(D):
        idx = rng.integers(0, D, size=B)
        sampled[t] = slate_roi[idx]
        active = W >= RUIN_LEVEL
        budget = np.where(active, np.minimum(W, np.maximum(STAKE_FRACTION * W, MIN_BET)), 0.0)
        Td = T_all[idx].astype(float)
        per = np.where(Td > 0, budget / np.maximum(Td, 1.0), 0.0)
        use_all = per >= 1.0
        k = np.floor(budget).astype(int)
        k = np.clip(k, 1, max(Kmax, 1))
        k = np.minimum(k, T_all[idx])
        k = np.minimum(k, Kmax)
        pnl_all = per * sums[idx]
        pnl_sub = prefix[idx, k]
        pnl = np.where(active, np.where(use_all, pnl_all, pnl_sub), 0.0)
        W = W + pnl
        peak = np.maximum(peak, W)
        dd = np.where(peak > 0, 1.0 - W / peak, 1.0)
        maxdd = np.maximum(maxdd, dd)
        ruin |= (W < RUIN_LEVEL)
    mean_r = sampled.mean(axis=0)
    sd_r = sampled.std(axis=0, ddof=1) if D > 1 else np.zeros(B)
    with np.errstate(divide="ignore", invalid="ignore"):
        path_sharpe = np.where(sd_r > 0, mean_r / sd_r * math.sqrt(D), 0.0)
    logW = np.log(np.maximum(W, 1e-12))
    n_ruin = int(ruin.sum())
    return {
        "start_bankroll": float(W0), "paths": int(B),
        "season_units": int(D),
        "terminal_median": float(np.median(W)),
        "terminal_p10": float(np.percentile(W, 10)),
        "terminal_p90": float(np.percentile(W, 90)),
        "terminal_ci95": [float(np.percentile(W, 2.5)), float(np.percentile(W, 97.5))],
        "median_log_wealth": float(np.median(logW)),
        "log_wealth_ci95": [float(np.percentile(logW, 2.5)),
                            float(np.percentile(logW, 97.5))],
        "ruin_prob": float(n_ruin / B),
        "p_logwealth_gt0": float((np.count_nonzero(logW <= 0) + 1) / (B + 1)),
        "maxdd_median": float(np.median(maxdd)),
        "maxdd_ci95": [float(np.percentile(maxdd, 2.5)),
                       float(np.percentile(maxdd, 97.5))],
        "path_sharpe_median": float(np.median(path_sharpe)),
        "path_sharpe_ci95": [float(np.percentile(path_sharpe, 2.5)),
                             float(np.percentile(path_sharpe, 97.5))],
        "path_sharpe_p_gt0": float((np.count_nonzero(path_sharpe <= 0) + 1) / (B + 1)),
        "W": W, "ruin_flags": ruin,
    }


def point_sharpe(slate_roi):
    r = np.asarray(slate_roi, float)
    if len(r) < 2:
        return None
    sd = float(np.std(r, ddof=1))
    return float(np.mean(r) / sd * math.sqrt(len(r))) if sd > 0 else None


def bh_adjust(p):
    p = np.asarray(p, float); n = len(p)
    out = np.empty(n)
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out[order] = np.minimum(ranked, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float); n = len(p)
    out = np.empty(n)
    order = np.argsort(p)
    ranked = np.maximum.accumulate((n - np.arange(n)) * p[order])
    out[order] = np.minimum(ranked, 1.0)
    return out


def paired_or_indep_diff_roi(units_a, units_b, seed, B=B_CI):
    ra = np.array([u["slate_roi"] for u in units_a], float)
    rb = np.array([u["slate_roi"] for u in units_b], float)
    if len(ra) == 0 or len(rb) == 0:
        return None
    da = [u["date"] for u in units_a]; db = [u["date"] for u in units_b]
    ua = sorted(set(da)); ub = sorted(set(db))
    ia = {d: i for i, d in enumerate(ua)}; ib = {d: i for i, d in enumerate(ub)}
    xa = np.array([ia[d] for d in da]); xb = np.array([ib[d] for d in db])
    rng = np.random.default_rng(seed)
    diffs = np.empty(B)
    for b in range(B):
        wa = rng.multinomial(len(ua), np.full(len(ua), 1 / len(ua)))
        wb = rng.multinomial(len(ub), np.full(len(ub), 1 / len(ub)))
        ma = np.dot(wa[xa], ra) / wa[xa].sum() if wa[xa].sum() else ra.mean()
        mb = np.dot(wb[xb], rb) / wb[xb].sum() if wb[xb].sum() else rb.mean()
        diffs[b] = ma - mb
    point = float(ra.mean() - rb.mean())
    return {"diff": point,
            "ci95": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))],
            "p_diff_gt0": float((np.count_nonzero(diffs <= 0) + 1) / (B + 1))}


def find_breakeven(frame, threshold, arch, dens=0.005, max_delta=0.30):
    grid = np.arange(0.0, max_delta + 1e-9, dens)
    vals = []
    for d in grid:
        r, n, _ = roi_point_only(frame, threshold, arch, float(d))
        vals.append(r)
    if vals[0] is None:
        return {"delta_star": None, "note": "no units"}
    if vals[0] <= 0:
        return {"delta_star": 0.0, "roi_at_0": vals[0],
                "note": "ROI<=0 at delta=0"}
    prev_d, prev_v = 0.0, vals[0]
    for d, v in zip(grid[1:], vals[1:]):
        if v is None:
            continue
        if v <= 0:
            # linear interpolation
            frac = prev_v / (prev_v - v) if prev_v != v else 0.0
            star = prev_d + frac * (d - prev_d)
            return {"delta_star": float(star), "roi_at_0": vals[0],
                    "bracket": [float(prev_d), float(d)],
                    "roi_at_bracket": [float(prev_v), float(v)]}
        prev_d, prev_v = d, v
    return {"delta_star": None, "roi_at_0": vals[0],
            "note": f"ROI>0 through delta={max_delta}"}


def main():
    t0 = time.time()
    WORK.mkdir(exist_ok=True)
    force = os.environ.get("FORCE_REFIT", "0") == "1"
    gate_only = os.environ.get("GATE_ONLY", "0") == "1"
    if force or not GATED.exists():
        allg, metas = run_gate_stage()
        if gate_only:
            log("GATE_ONLY done, runtime", round(time.time() - t0, 1))
            return
    else:
        allg = pd.read_parquet(GATED)
        metas = json.load(open(GATE_META))["folds"]
        log("loaded cached gate", GATED)
        if gate_only:
            for fn in allg.fold.unique():
                g = allg[allg.fold == fn]
                acc = g[g.accepted & (g.p_prior >= PORT_P_MIN) & (g.p_ens >= PORT_P_ENS_MIN)]
                cnt = acc.groupby("date").size()
                log(fn, "accepted p>=.95", len(acc), "dates", len(cnt),
                    "N>=2", int((cnt >= 2).sum()), "N>=3", int((cnt >= 3).sum()),
                    "N>=4", int((cnt >= 4).sum()), "maxN",
                    int(cnt.max()) if len(cnt) else 0)
            return

    deltas, delta_names, gap_info = get_deltas()
    log("deltas", [(delta_names[d], round(d, 6)) for d in deltas])
    frames = {}
    for fn in ["F1_2024-25", "F2_2025-26", "F3_Dec2026"]:
        g = allg[(allg.fold == fn) & allg.accepted &
                 (allg.p_prior >= PORT_P_MIN) &
                 (allg.p_ens >= PORT_P_ENS_MIN)].copy()
        g["score"] = g.p_ens.astype(float) - (
            g.ask.astype(float) + fee_taker(np.clip(g.ask.astype(float), 0, 1)))
        frames[fn] = g.reset_index(drop=True)
        cnt = g.groupby("date").size()
        log(fn, "portfolio universe rows", len(g), "dates", len(cnt),
            "N>=2", int((cnt >= 2).sum()), "N>=3", int((cnt >= 3).sum()),
            "N>=4", int((cnt >= 4).sum()),
            "medianN", float(cnt.median()) if len(cnt) else 0,
            "maxN", int(cnt.max()) if len(cnt) else 0)

    cells = {}
    tests = []
    sim_store = {}
    dominance_rows = []
    cell_idx = 0
    for fn in ["F1_2024-25", "F2_2025-26", "F3_Dec2026"]:
        frame = frames[fn]
        for thr in THRESHOLDS:
            for arch in ARCH_NAMES:
                for di, delta in enumerate(deltas):
                    dname = delta_names[delta]
                    key = f"{fn}|N>={thr}|{arch}|{dname}"
                    units = build_units(frame, thr, arch, delta, need_prefix=True)
                    if not units:
                        cells[key] = {"fold": fn, "threshold": thr, "arch": arch,
                                      "delta": float(delta), "delta_name": dname,
                                      "n_units": 0,
                                      "note": "no eligible units"}
                        continue
                    rois = [u["slate_roi"] for u in units]
                    udates = [u["date"] for u in units]
                    ugids = [u["gids"] for u in units]
                    seed = SEED + cell_idx * 17
                    boot = clustered_bootstrap(rois, udates, ugids, seed)
                    ps = point_sharpe(rois)
                    sim = simulate_paths(units, START_W, seed + 5)
                    sim_store[key] = sim
                    cell = {
                        "fold": fn, "threshold": thr, "arch": arch,
                        "delta": float(delta), "delta_name": dname,
                        "n_units": boot["n_units"], "n_dates": boot["n_dates"],
                        "n_games": boot["n_games"],
                        "total_legs": int(sum(u["N"] for u in units)),
                        "roi": boot["roi"],
                        "ci_date": boot["ci_date"], "ci_game": boot["ci_game"],
                        "p_date_gt0": boot["p_date_gt0"],
                        "p_game_gt0": boot["p_game_gt0"],
                        "point_sharpe": ps,
                        "median_log_wealth": sim["median_log_wealth"],
                        "log_wealth_ci95": sim["log_wealth_ci95"],
                        "p_logwealth_gt0": sim["p_logwealth_gt0"],
                        "terminal_median": sim["terminal_median"],
                        "terminal_p10": sim["terminal_p10"],
                        "terminal_p90": sim["terminal_p90"],
                        "ruin_prob": sim["ruin_prob"],
                        "maxdd_median": sim["maxdd_median"],
                        "maxdd_ci95": sim["maxdd_ci95"],
                        "path_sharpe_median": sim["path_sharpe_median"],
                        "path_sharpe_ci95": sim["path_sharpe_ci95"],
                        "path_sharpe_p_gt0": sim["path_sharpe_p_gt0"],
                    }
                    cells[key] = cell
                    tid = f"roi|{fn}|N{thr}|{arch}|{dname}"
                    tests.append({"id": tid + "|date", "type": "roi_gt0",
                                  "fold": fn, "threshold": thr, "arch": arch,
                                  "delta_name": dname, "cluster": "date",
                                  "effect": boot["roi"], "ci_low": boot["ci_date"][0],
                                  "ci_high": boot["ci_date"][1],
                                  "p": boot["p_date_gt0"]})
                    tests.append({"id": tid + "|game", "type": "roi_gt0",
                                  "fold": fn, "threshold": thr, "arch": arch,
                                  "delta_name": dname, "cluster": "game",
                                  "effect": boot["roi"], "ci_low": boot["ci_game"][0],
                                  "ci_high": boot["ci_game"][1],
                                  "p": boot["p_game_gt0"]})
                    tests.append({"id": f"sharpe|{fn}|N{thr}|{arch}|{dname}",
                                  "type": "sharpe_gt0", "fold": fn, "threshold": thr,
                                  "arch": arch, "delta_name": dname,
                                  "cluster": "date_blocks",
                                  "effect": ps, "ci_low": sim["path_sharpe_ci95"][0],
                                  "ci_high": sim["path_sharpe_ci95"][1],
                                  "p": sim["path_sharpe_p_gt0"]})
                    tests.append({"id": f"logw|{fn}|N{thr}|{arch}|{dname}",
                                  "type": "median_log_wealth_gt0", "fold": fn,
                                  "threshold": thr, "arch": arch,
                                  "delta_name": dname, "cluster": "date_blocks",
                                  "effect": sim["median_log_wealth"],
                                  "ci_low": sim["log_wealth_ci95"][0],
                                  "ci_high": sim["log_wealth_ci95"][1],
                                  "p": sim["p_logwealth_gt0"]})
                    cell_idx += 1
                    if cell_idx % 30 == 0:
                        log("cells", cell_idx, "last", key, f"roi={boot['roi']:+.4f}")

    # break-even delta* for every fold x threshold x arch
    breakeven = {}
    for fn in ["F1_2024-25", "F2_2025-26", "F3_Dec2026"]:
        frame = frames[fn]
        for thr in THRESHOLDS:
            for arch in ARCH_NAMES:
                k = f"{fn}|N>={thr}|{arch}"
                breakeven[k] = find_breakeven(frame, thr, arch)

    # dominance comparisons rr_c2 vs singles and rollover (base), all thresholds/deltas
    for fn in ["F1_2024-25", "F2_2025-26", "F3_Dec2026"]:
        frame = frames[fn]
        for thr in THRESHOLDS:
            for di, delta in enumerate(deltas):
                dname = delta_names[delta]
                u_rr = build_units(frame, thr, "rr_c2_stagger", delta, need_prefix=False)
                u_si = build_units(frame, thr, "taker_singles", delta, need_prefix=False)
                u_ro = build_units(frame, thr, "rollover_2stage", delta, need_prefix=False)
                row = {"fold": fn, "threshold": thr, "delta_name": dname,
                       "delta": float(delta)}
                for comp_name, comp_units in [("taker_singles", u_si),
                                              ("rollover_2stage", u_ro)]:
                    if not u_rr or not comp_units:
                        row[f"vs_{comp_name}"] = None
                        continue
                    d = paired_or_indep_diff_roi(
                        u_rr, comp_units,
                        SEED + 900000 + cell_idx + di + (0 if comp_name == "taker_singles" else 7))
                    row[f"vs_{comp_name}"] = d
                    tests.append({
                        "id": f"roi_diff|{fn}|N{thr}|rr_c2_stagger|{comp_name}|{dname}",
                        "type": "roi_diff_gt0", "fold": fn, "threshold": thr,
                        "arch": "rr_c2_stagger", "comparator": comp_name,
                        "delta_name": dname, "cluster": "date",
                        "effect": d["diff"], "ci_low": d["ci95"][0],
                        "ci_high": d["ci95"][1], "p": d["p_diff_gt0"]})
                dominance_rows.append(row)

    # multiplicity
    pvals = [t["p"] for t in tests]
    bh = bh_adjust(pvals); holm = holm_adjust(pvals)
    for t, q, h in zip(tests, bh, holm):
        t["bh_q"] = float(q); t["holm_p"] = float(h)
    by_id = {t["id"]: t for t in tests}
    for key, cell in cells.items():
        if cell.get("n_units", 0) == 0:
            continue
        fn, thr_s, arch, dname = key.split("|")
        thr = int(thr_s.replace("N>=", ""))
        tid = f"roi|{fn}|N{thr}|{arch}|{dname}"
        cell["bh_q_roi_date"] = by_id[tid + "|date"]["bh_q"]
        cell["bh_q_roi_game"] = by_id[tid + "|game"]["bh_q"]
        cell["holm_p_roi_date"] = by_id[tid + "|date"]["holm_p"]
        cell["holm_p_roi_game"] = by_id[tid + "|game"]["holm_p"]
        cell["bh_q_sharpe"] = by_id[f"sharpe|{fn}|N{thr}|{arch}|{dname}"]["bh_q"]
        cell["bh_q_logwealth"] = by_id[f"logw|{fn}|N{thr}|{arch}|{dname}"]["bh_q"]

    # EDGE gate: at delta >= Q50 (Q50/Q75/Q90) in BOTH F1 and F2, ROI>0 date CI>0
    # BH q<=0.05, median log-wealth>0 with CI lower>0; and F3 delta=0 ROI>=0.
    q50_val = gap_info["q50"]
    gate_deltas = [d for d in deltas if d >= q50_val - 1e-12]
    edge_candidates = []
    for thr in THRESHOLDS:
        for arch in ARCH_NAMES:
            for delta in gate_deltas:
                dname = delta_names[delta]
                checks = {}
                ok = True
                for fn in ["F1_2024-25", "F2_2025-26"]:
                    k = f"{fn}|N>={thr}|{arch}|{dname}"
                    c = cells.get(k, {})
                    passed = bool(
                        c.get("n_units", 0) > 0 and c.get("roi", -1) > 0
                        and c.get("ci_date", [-1, -1])[0] > 0
                        and c.get("bh_q_roi_date", 1) <= 0.05
                        and c.get("median_log_wealth", -1) > 0
                        and c.get("log_wealth_ci95", [-1, -1])[0] > 0
                        and c.get("bh_q_logwealth", 1) <= 0.05)
                    checks[fn] = {"pass": passed, "roi": c.get("roi"),
                                  "ci_date": c.get("ci_date"),
                                  "bh_q_roi_date": c.get("bh_q_roi_date"),
                                  "median_log_wealth": c.get("median_log_wealth"),
                                  "log_wealth_ci95": c.get("log_wealth_ci95"),
                                  "bh_q_logwealth": c.get("bh_q_logwealth")}
                    ok = ok and passed
                f3key = f"F3_Dec2026|N>={thr}|{arch}|d0"
                f3c = cells.get(f3key, {})
                f3_ok = bool(f3c.get("n_units", 0) > 0 and f3c.get("roi", -1) >= 0)
                checks["F3_real_ask"] = {"pass": f3_ok, "roi": f3c.get("roi"),
                                         "n_units": f3c.get("n_units", 0)}
                ok = ok and f3_ok
                edge_candidates.append({"threshold": thr, "arch": arch,
                                        "delta_name": dname,
                                        "delta": float(delta),
                                        "pass": bool(ok), "checks": checks})
    edge = any(c["pass"] for c in edge_candidates)

    # break-even delta at which date-CI lower crosses 0 (point bisection grid)
    ci_breakeven = {}
    for fn in ["F1_2024-25", "F2_2025-26"]:
        frame = frames[fn]
        for thr in THRESHOLDS:
            for arch in ["rr_c2_stagger", "rr_c3_stagger",
                         "rollover_2stage", "taker_singles"]:
                grid = [0.0, 0.0025, 0.005, 0.0075, 0.010, 0.0125, 0.015,
                        0.020, 0.030, 0.050, 0.075, 0.100]
                lo_ok = None
                for d in grid:
                    units = build_units(frame, thr, arch, d, need_prefix=False)
                    if not units:
                        continue
                    rois = [u["slate_roi"] for u in units]
                    boot = clustered_bootstrap(rois, [u["date"] for u in units],
                                               [u["gids"] for u in units],
                                               SEED + 810000 + thr * 10 + len(grid))
                    if boot["ci_date"][0] <= 0:
                        lo_ok = {"delta_star_ci_lower": float(d),
                                 "bracket_delta": float(d),
                                 "roi": boot["roi"],
                                 "ci_low": boot["ci_date"][0]}
                        break
                ci_breakeven[f"{fn}|N>={thr}|{arch}"] = lo_ok or {
                    "delta_star_ci_lower": None,
                    "note": "CI lower >0 through delta=0.10"}

    # DEPLOYABLE FIX: verified break-even thresholds and dominance map
    deployable_fix = bool(any(
        (v.get("delta_star") is not None and v["delta_star"] > 0)
        for v in breakeven.values()))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    # summary by architecture at Q50 and at 0
    q50_name = delta_names[min(deltas, key=lambda d: abs(d - q50_val))]
    focus = {}
    for fn in ["F1_2024-25", "F2_2025-26", "F3_Dec2026"]:
        for thr in THRESHOLDS:
            for arch in ARCH_NAMES:
                for dn in ["d0", q50_name, "FBQ215_Q75"]:
                    k = f"{fn}|N>={thr}|{arch}|{dn}"
                    if k in cells:
                        focus[k] = {kk: cells[k].get(kk) for kk in
                                    ["n_units", "roi", "ci_date", "ci_game",
                                     "bh_q_roi_date", "point_sharpe",
                                     "median_log_wealth", "log_wealth_ci95",
                                     "ruin_prob", "terminal_median",
                                     "terminal_p10", "terminal_p90",
                                     "bh_q_logwealth"]}

    payload = {
        "study_id": STUDY,
        "title": "FBQ-220 Epistemic-Gated Staggered Round-Robin C(N,2)/C(N,3) vs 2-Stage Rollover Under Real Kalshi Ask-Gap Stress",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "verdict": verdict,
        "hypothesis": "Coupling FBQ-220 G_BOTH_Q80 epistemic+conformal gate with FBQ-233 staggered C(N,2)/C(N,3) round-robins and 2-stage rollovers under empirical Kalshi ask-gap surcharges identifies the break-even ask-gap ceiling.",
        "data": {
            "sources": ["fs_parlay_legs.parquet", "fs_parlay_forward_legs.parquet",
                        "fs_parlay_part_nba_2023-24_scored.parquet (p_prior)",
                        "fs_parlay_scored_nfl.parquet (p_prior)",
                        "fs_parlay_scored_nhl.parquet (p_prior)",
                        "fbq215_real_ask_calibration_bridge.json",
                        "fbq233_round_robin_vs_rollover_portfolios.json"],
            "sqlite_opened": False,
            "nov28_29_excluded": True,
            "portfolio_universe_rule": f"accepted by G_BOTH_Q80 and p_prior>={PORT_P_MIN} and p_ens>={PORT_P_ENS_MIN}",
            "portfolio_leg_counts": {
                fn: int(len(frames[fn])) for fn in frames
            },
            "ask_gap_quantiles_empirical_FBQ215": gap_info,
            "delta_grid": [{"name": delta_names[d], "delta": float(d)}
                           for d in deltas],
            "fees": "taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100 (maker reported only as sensitivity)",
            "staggered_execution": "per-leg effective ask (ask+delta) + taker fee; ticket cost=prod(ask_eff+fee); no RFQ combo haircut",
            "rollover_rule": "non-overlapping consecutive qualifying daily slates; score-ranked prefix legs until nominal 5-15x band closest to sqrt(75); base and 25%/50% profit-banking variants",
            "staking": "10% of current bankroll per slate/pair, $1 minimum per ticket; ruin bankroll<$1; starting bankroll <redacted>; 5000 date-block bootstrap paths",
            "bootstrap": {"clustered_roi_B": B_CI, "paths_B": B_PATHS,
                          "clusters": ["date", "game(gid)", "date_blocks"]},
        },
        "gate_metadata": metas,
        "cells": cells,
        "focus_cells": focus,
        "breakeven_delta_star": breakeven,
        "breakeven_ci_lower": ci_breakeven,
        "dominance_map": dominance_rows,
        "edge_gate": {"EDGE": edge, "candidates": edge_candidates,
                      "rule": "F1 and F2: ROI>0, date CI>0, BH q<=0.05, median log-wealth>0, log-wealth CI lower>0, BH q<=0.05 at delta>=FBQ215_Q50; F3 delta=0 real ask ROI>=0"},
        "multiplicity": {
            "n_tests": len(tests),
            "n_bh_le_0.05": int(sum(1 for t in tests if t["bh_q"] <= 0.05)),
            "n_holm_le_0.05": int(sum(1 for t in tests if t["holm_p"] <= 0.05)),
            "min_q_bh": float(min(t["bh_q"] for t in tests)) if tests else None,
            "min_p_holm": float(min(t["holm_p"] for t in tests)) if tests else None,
            "adjustment": "Benjamini-Hochberg and Holm across all ROI/Sharpe/log-wealth/dominance tests",
        },
        "runtime_sec": round(time.time() - t0, 1),
    }
    write_json(payload, OUT_JSON)
    log("json written", OUT_JSON)
    build_report(payload, cells, breakeven, dominance_rows, delta_names,
                 deltas, gap_info, ci_breakeven, frames, metas)
    append_master(payload, cells, breakeven, gap_info, delta_names, deltas)
    log("DONE runtime", round(time.time() - t0, 1))


def f4(x):
    return "NA" if x is None else f"{x:+.4f}"


def build_report(payload, cells, breakeven, dominance_rows, delta_names,
                 deltas, gap_info, ci_breakeven, frames, metas):
    L = []
    L.append("# FBQ-251 — Epistemic-Gated Staggered Round-Robin C(N,2)/C(N,3) vs 2-Stage Rollover Under Real Kalshi Ask-Gap Stress")
    L.append("")
    L.append(f"**Verdict: {payload['verdict']}**")
    L.append("")
    L.append("## Scope and fixed protocol")
    L.append("- Read-only derived inputs only; no SQLite opened, no bets/Trading APIs, Nov 28-29 excluded, zero gid overlap in F1/F2.")
    L.append(f"- Gate: exact FBQ-220 `G_BOTH_Q80` (sigma_ens <= train-OOF q80 AND Venn-Abers IVAP width <= train-OOF q80; select when p_ens > ask + exact taker fee). F3 uses zero-refit Dec 2026 real-ask forward legs.")
    L.append(f"- Portfolio universe: accepted legs with `p_prior >= {PORT_P_MIN}` and `p_ens >= {PORT_P_ENS_MIN}` (FBQ-220 high-confidence boundary; includes F3 Dec 2026 where forward p_prior max is <0.95). Daily slate thresholds N>=2, N>=3, N>=4.")
    L.append(f"- Ask surcharges delta: {', '.join(f'{delta_names[d]}={d:.5f}' for d in deltas)}. Empirical FBQ-215 overall real-ask gap Q50={gap_info['q50']:.5f}, Q75={gap_info['q75']:.5f}, Q90={gap_info['q90']:.5f}.")
    L.append(f"- Taker fee exact `ceil(0.07*p*(1-p)*100)/100`; maker sensitivity `ceil(0.0175*p*(1-p)*100)/100`. Execution is staggered per leg; no RFQ combo haircut. Staking 10%/slate, $1/ticket minimum, $10 start, 5,000 date-block bootstrap paths. Clustered ROI bootstrap B={B_CI} (date + game).")
    L.append("")
    L.append("## Gate fit summary (exact FBQ-220 lineage)")
    L.append("| Fold | Train rows | Test rows | Gate sigma q80 | Gate VA q80 | Kept | Accepted (p>ask+fee) | Dates accepted |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for fn, m in metas.items():
        L.append(f"| {fn} | {m['n_train']} | {m['n_test']} | {m['sigma_q80']:.5f} | {m['va_width_q80']:.5f} | {m['n_kept']} | {m['n_accepted']} | {m['n_dates_with_accepted']} |")
    L.append("")
    L.append("## Break-even ask surcharge `delta_ask*` (point ROI = 0)")
    L.append("| Fold | Threshold | Architecture | delta_ask* | ROI at 0 | Note |")
    L.append("|---|---:|---|---:|---:|---|")
    for k, v in breakeven.items():
        fn, thr, arch = k.split("|")
        ds = v.get("delta_star")
        if ds is None:
            dstr = f">{0.30:.2f}"
            note = v.get("note", "")
        else:
            dstr = f"{ds:.5f}"
            note = v.get("note", "")
        L.append(f"| {fn} | {thr} | {arch} | {dstr} | {f4(v.get('roi_at_0'))} | {note} |")
    L.append("")
    L.append("## Date-clustered CI-lower break-even (delta where 2.5% date CI lower <= 0)")
    L.append("| Fold | Threshold | Architecture | First delta with CI lower<=0 | ROI at that delta |")
    L.append("|---|---:|---|---:|---:|")
    for k, v in ci_breakeven.items():
        fn, thr, arch = k.split("|")
        ds = v.get("delta_star_ci_lower")
        dstr = ">0.10" if ds is None else f"{ds:.5f}"
        L.append(f"| {fn} | {thr} | {arch} | {dstr} | {f4(v.get('roi'))} |")
    L.append("")
    L.append("## OOS ROI, Sharpe, ruin and wealth at delta=0 and empirical FBQ-215 Q50")
    q50 = gap_info["q50"]
    q50_name = delta_names[min(deltas, key=lambda d: abs(d - q50))]
    L.append("| Fold | N>= | Architecture | Delta | Units | ROI | Date 95% CI | BH q date | Point Sharpe | Median logW | logW 95% CI | Ruin P | Med terminal | p10 | p90 |")
    L.append("|---|---:|---|---|---:|---:|---|---:|---:|---:|---|---:|---:|---:|---:|")
    for fn in ["F1_2024-25", "F2_2025-26", "F3_Dec2026"]:
        for thr in THRESHOLDS:
            for arch in ARCH_NAMES:
                for dn in ["d0", q50_name]:
                    k = f"{fn}|N>={thr}|{arch}|{dn}"
                    c = cells.get(k)
                    if not c or c.get("n_units", 0) == 0:
                        continue
                    ci = c["ci_date"]; lci = c["log_wealth_ci95"]
                    L.append(f"| {fn} | {thr} | {arch} | {dn} | {c['n_units']} | {c['roi']:+.4f} | [{ci[0]:+.4f}, {ci[1]:+.4f}] | {c.get('bh_q_roi_date', float('nan')):.3g} | {f4(c.get('point_sharpe'))} | {c['median_log_wealth']:+.4f} | [{lci[0]:+.3f}, {lci[1]:+.3f}] | {c['ruin_prob']:.4f} | ${c['terminal_median']:,.2f} | ${c['terminal_p10']:,.2f} | ${c['terminal_p90']:,.2f} |")
    L.append("")
    L.append("## Full stress grid ROI table (F1/F2, all architectures x thresholds x deltas)")
    L.append("| Fold | N>= | Architecture | " + " | ".join(delta_names[d] for d in deltas) + " |")
    L.append("|---|---:|---|" + "---:|" * len(deltas))
    for fn in ["F1_2024-25", "F2_2025-26"]:
        for thr in THRESHOLDS:
            for arch in ARCH_NAMES:
                vals = []
                for d in deltas:
                    c = cells.get(f"{fn}|N>={thr}|{arch}|{delta_names[d]}")
                    vals.append("NA" if not c or c.get("n_units", 0) == 0 else f"{c['roi']:+.4f}")
                L.append(f"| {fn} | {thr} | {arch} | " + " | ".join(vals) + " |")
    L.append("")
    L.append("## Dominance map: rr_c2_stagger vs taker_singles and rollover_2stage")
    L.append("| Fold | N>= | Delta | rr_c2 ROI | vs singles diff | 95% CI | p | vs rollover diff | 95% CI | p |")
    L.append("|---|---:|---|---:|---:|---|---:|---:|---|---:|")
    for r in dominance_rows:
        fn, thr, dn = r["fold"], r["threshold"], r["delta_name"]
        rr = cells.get(f"{fn}|N>={thr}|rr_c2_stagger|{dn}", {})
        rr_roi = rr.get("roi")
        vs = r.get("vs_taker_singles")
        vo = r.get("vs_rollover_2stage")
        def fmt(x):
            if x is None:
                return "NA", "NA", "NA"
            return f"{x['diff']:+.4f}", f"[{x['ci95'][0]:+.3f}, {x['ci95'][1]:+.3f}]", f"{x['p_diff_gt0']:.4f}"
        d1, c1, p1 = fmt(vs)
        d2, c2, p2 = fmt(vo)
        L.append(f"| {fn} | {thr} | {dn} | {f4(rr_roi)} | {d1} | {c1} | {p1} | {d2} | {c2} | {p2} |")
    L.append("")
    L.append("## Pass/Fail gate")
    L.append(f"- **EDGE: {payload['edge_gate']['EDGE']}**. Rule: {payload['edge_gate']['rule']}.")
    passing = [c for c in payload["edge_gate"]["candidates"] if c["pass"]]
    L.append(f"- EDGE candidates passing all checks: {len(passing)}.")
    for c in passing[:10]:
        L.append(f"  - N>={c['threshold']} `{c['arch']}` at {c['delta_name']} (delta={c['delta']:.5f}).")
    L.append(f"- **DEPLOYABLE FIX: {payload['multiplicity'] is not None and any((v.get('delta_star') is not None and v['delta_star'] > 0) for v in breakeven.values())}**. Verified break-even delta_ask* table above gives exact executable ask-gap ceilings; dominance map gives conditions where rr_c2_stagger beats singles and 2-stage rollover.")
    L.append(f"- Multiplicity: {payload['multiplicity']['n_tests']} tests; BH q<=0.05={payload['multiplicity']['n_bh_le_0.05']}; Holm p<=0.05={payload['multiplicity']['n_holm_le_0.05']}; min BH q={payload['multiplicity']['min_q_bh']:.4g}; min Holm p={payload['multiplicity']['min_p_holm']:.4g}.")
    L.append("")
    L.append("## F3 Dec 2026 real-ask forward check")
    f3cells = {k: v for k, v in cells.items() if k.startswith("F3_Dec2026")}
    n3 = sum(1 for v in f3cells.values() if v.get("n_units", 0) > 0)
    L.append(f"- Portfolio universe F3 rows={len(frames['F3_Dec2026'])}, non-empty cells={n3}. F3 gate metadata: n_accepted={metas['F3_Dec2026']['n_accepted']}, dates={metas['F3_Dec2026']['n_dates_with_accepted']}. F3 is a zero-refit secondary execution sanity check.")
    for fn in ["F3_Dec2026"]:
        for thr in THRESHOLDS:
            for arch in ARCH_NAMES:
                c = cells.get(f"{fn}|N>={thr}|{arch}|d0")
                if c and c.get("n_units", 0) > 0:
                    L.append(f"  - N>={thr} `{arch}`: units={c['n_units']}, ROI={c['roi']:+.4f}, date CI [{c['ci_date'][0]:+.3f}, {c['ci_date'][1]:+.3f}], ruin={c['ruin_prob']:.3f}, median terminal=${c['terminal_median']:,.2f}.")
    L.append("")
    L.append("## Caveats")
    L.append("- Historical asks are sportsbook/consensus proxies, not executable Kalshi asks; the stress grid adds explicit surcharges to those proxies. F3 uses observed real Kalshi asks.")
    L.append("- FBQ-215 overall gap quantiles are dominated by high-gap NCAAB spread/total rows; NBA-specific Q50/Q75/Q90 are much smaller (0.0035/0.0081/0.0148). Both views are reported in the JSON.")
    L.append("- Profit-banking rollover formula: bank b of stage-1 profit, roll the rest; stage-1 loss is -100% of stake.")
    L.append("- Round-robin equal-$ slate ROI uses exact elementary-symmetric-poly means over all C(N,k) tickets; small-bankroll path selection uses top-ranked tickets from the top 20 score-ranked legs when N>20.")
    L.append("")
    L.append("## Artifacts")
    L.append("- `fbq251_epistemic_gated_rr_vs_rollover_askgap_stress.py`")
    L.append("- `fbq251_epistemic_gated_rr_vs_rollover_askgap_stress.json`")
    L.append("- `fbq251_epistemic_gated_rr_vs_rollover_askgap_stress.md`")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))
    log("md written", OUT_MD)


def append_master(payload, cells, breakeven, gap_info, delta_names, deltas):
    try:
        existing = open(MASTER).read()
    except OSError:
        existing = ""
    if "## FBQ-251" in existing:
        return
    q50 = gap_info["q50"]
    q50_name = delta_names[min(deltas, key=lambda d: abs(d - q50))]
    # concise verified 5 lines
    def cell(fn, thr, arch, dn):
        c = cells.get(f"{fn}|N>={thr}|{arch}|{dn}", {})
        if not c or c.get("n_units", 0) == 0:
            return "NA"
        return f"ROI {c['roi']:+.4f} (n={c['n_units']}, ruin {c['ruin_prob']:.3f})"
    lines = [
        "",
        "## FBQ-251 — FBQ-220 G_BOTH_Q80 gate + staggered C(N,2)/C(N,3) RR vs 2-stage rollover under real ask-gap stress",
        f"1. **Verdict {payload['verdict']}**; FBQ-220 G_BOTH_Q80 rebuilt exactly (F1 kept {payload['gate_metadata']['F1_2024-25']['n_kept']}, F2 kept {payload['gate_metadata']['F2_2025-26']['n_kept']}); portfolio universe p_prior>={PORT_P_MIN} & p_ens>={PORT_P_ENS_MIN}; 0 SQLite, Nov 28-29 excluded.",
        f"2. **At empirical FBQ-215 Q50 surcharge ({q50:.5f})**: rr_c2_stagger N>=4 F1 {cell('F1_2024-25',4,'rr_c2_stagger',q50_name)}; F2 {cell('F2_2025-26',4,'rr_c2_stagger',q50_name)}; rollover_2stage N>=4 F1 {cell('F1_2024-25',4,'rollover_2stage',q50_name)}; F2 {cell('F2_2025-26',4,'rollover_2stage',q50_name)}; taker_singles N>=4 F1 {cell('F1_2024-25',4,'taker_singles',q50_name)}; F2 {cell('F2_2025-26',4,'taker_singles',q50_name)}.",
        f"3. **Break-even delta_ask***: rr_c2_stagger N>=4 F1={breakeven.get('F1_2024-25|N>=4|rr_c2_stagger',{}).get('delta_star')}, F2={breakeven.get('F2_2025-26|N>=4|rr_c2_stagger',{}).get('delta_star')}; rollover_2stage N>=4 F1={breakeven.get('F1_2024-25|N>=4|rollover_2stage',{}).get('delta_star')}, F2={breakeven.get('F2_2025-26|N>=4|rollover_2stage',{}).get('delta_star')}; taker_singles N>=4 F1={breakeven.get('F1_2024-25|N>=4|taker_singles',{}).get('delta_star')}, F2={breakeven.get('F2_2025-26|N>=4|taker_singles',{}).get('delta_star')}.",
        f"4. **Multiplicity/CI**: {payload['multiplicity']['n_tests']} tests, BH q<=0.05={payload['multiplicity']['n_bh_le_0.05']}, Holm p<=0.05={payload['multiplicity']['n_holm_le_0.05']}; B={B_CI} date+game clustered CIs, {B_PATHS:,} date-block paths; EDGE={payload['edge_gate']['EDGE']}.",
        f"5. **Artifacts**: `fbq251_epistemic_gated_rr_vs_rollover_askgap_stress.py/.json/.md`; F3 Dec 2026 real-ask forward check is zero-refit secondary; historical asks are book proxies with explicit surcharge stress.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    log("MASTER_FINDINGS appended")


if __name__ == "__main__":
    main()
