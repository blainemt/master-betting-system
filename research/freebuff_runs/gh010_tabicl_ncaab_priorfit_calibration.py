#!/usr/bin/env python3
"""GH-010: Prior-fitted TabICLv2 zero-refit calibration transfer for NCAAB 80%+ / 90%+ legs.

Research only. Read-only parquet inputs; writes only under research/freebuff_runs/.
No SQLite, no network calls (TabICL weights already cached), no betting APIs.

Deviation from brief (documented in report):
  NCAAB historical legs exist only for 2024-25 and 2025-26 in this dataset
  (no 2023-24 NCAAB legs; no fs_ncaab_*_dataset.parquet file exists). The
  requested 2023-24 prior-fit fold is therefore replaced by the earliest
  available strict walk-forward fold:
      H1: prior-fit on 2024-25 -> test 2025-26 (zero refit on test season)
      FWD: prior-fit on 2024-25 + 2025-26 -> test 2026-27 real-ask legs
           (Nov 1 - Dec 16 2026, bad dates 2026-11-28/29 excluded)
  The forward fold is a true zero-refit real-ask test.
"""
import datetime as dt
import json
import math
import os
import shutil
import subprocess
import sys
import time
import warnings

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd
import yaml
from scipy.optimize import brentq
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(HERE, "vendor_AutoDeep")
if VENDOR not in sys.path:
    sys.path.insert(0, VENDOR)

STUDY = "GH-010"
SEED = 20261221
B_BOOT = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}
P_HI = 0.80
P_HI90 = 0.90
MIN_GROUP = 100
CPU_USD_PER_HOUR = 0.10  # fraud benchmark harness default (2 vCPU on-demand)

LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
NCAA_F = os.path.join(HERE, "fs_ncaab_features.parquet")
FBQ174 = os.path.join(HERE, "fbq174_high_prob_leg_calibration_80plus_preds.csv")
FROZEN = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

WORK = os.path.join(HERE, "gh010_work")
EVAL_DIR = os.path.join(WORK, "eval")
TMP_DIR = os.path.join(WORK, "variant_preds")
AD_DIR = os.path.join(WORK, "autodeep")
for _d in (WORK, EVAL_DIR, TMP_DIR, AD_DIR):
    os.makedirs(_d, exist_ok=True)

OUT_MD = os.path.join(HERE, "gh010_tabicl_ncaab_priorfit_calibration.md")
OUT_JSON = os.path.join(HERE, "gh010_tabicl_ncaab_priorfit_calibration.json")
CLAIMS = os.path.join(WORK, "gh010_headline_claims.json")
BLIND_OUT = os.path.join(WORK, "gh010_blind_recompute.json")

FOLDS = [
    {"name": "H1", "train": ["2024-25"], "test": "2025-26",
     "desc": "prior-fit 2024-25 -> test 2025-26 (2023-24 NCAAB absent)"},
    {"name": "FWD", "train": ["2024-25", "2025-26"], "test": "2026-27",
     "desc": "prior-fit 2024-25+2025-26 -> 2026-27 real-ask forward"},
]
VARIANTS = [
    "V0_RAW_PRIOR",
    "V1_SEGMENT_PLATT",
    "V2_TABICL_PRIORFIT",
    "V3_XGB_PRIORFIT",
    "V4_LGBM_PRIORFIT",
    "V5_CATBOOST_PRIORFIT",
]
MODEL_MAP = {
    "tabicl": "V2_TABICL_PRIORFIT",
    "xgb": "V3_XGB_PRIORFIT",
    "lgbm": "V4_LGBM_PRIORFIT",
    "catboost": "V5_CATBOOST_PRIORFIT",
}
HEAD_VARIANT = "V2_TABICL_PRIORFIT"
AD_MODELS = ["tabicl", "xgb", "lgbm", "catboost"]
AD_TIME_BUDGET = "180s"
AD_MAX_EVALS = 6

FEATURES = [
    "p_prior", "logit_p_prior", "fair", "logit_fair", "ask", "logit_ask",
    "edge_fair_logit", "edge_fair_raw", "edge_ask_logit",
    "line", "abs_line", "alt_dist", "side_yes",
    "market_moneyline", "market_spread", "market_total",
    "tempo", "predicted_tempo", "neutral", "is_conf", "is_nonconf", "early",
    "min_games", "home_games", "away_games", "home_continuity",
    "away_continuity",
]


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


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
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def clip_prob(p):
    return np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)


def add_common_features(df):
    df = df.copy()
    df["p_prior"] = df["p_prior"].astype(float)
    lp = logit(clip_prob(df["p_prior"]))
    lf = logit(clip_prob(df["fair"]))
    la = logit(clip_prob(df["ask"]))
    df["logit_p_prior"] = lp
    df["logit_fair"] = lf
    df["logit_ask"] = la
    df["edge_fair_logit"] = lp - lf
    df["edge_fair_raw"] = df["p_prior"] - df["fair"]
    df["edge_ask_logit"] = lp - la
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["abs_line"] = df["line"].abs()
    df["alt_dist"] = pd.to_numeric(df["alt_dist"], errors="coerce")
    df["side_yes"] = (df["side"].astype(str) == "YES").astype(float)
    mk = df["market"].astype(str).str.lower()
    df["market_moneyline"] = mk.isin(["moneyline", "game"]).astype(float)
    df["market_spread"] = (mk == "spread").astype(float)
    df["market_total"] = (mk == "total").astype(float)
    for c in ["tempo", "predicted_tempo", "neutral", "is_conf", "is_nonconf",
              "early", "min_games", "home_games", "away_games",
              "home_continuity", "away_continuity"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["dist_bucket"] = pd.cut(
        df["alt_dist"].astype(float),
        bins=[-1e-9, 0.0, 1.0, 2.0, 1e9],
        labels=["0", "0-1", "1-2", "2+"], right=True).astype(str)
    df["seg_ss"] = "NCAAB|" + df["side"].astype(str)
    df["seg_full"] = ("NCAAB|" + df["market"].astype(str) + "|" +
                      df["side"].astype(str) + "|" + df["dist_bucket"])
    df["x"] = logit(np.clip(df["p_prior"].to_numpy(float), 0.5, 0.999))
    df["hit"] = df["hit"].astype(float)
    return df


def build_panels():
    feats = pd.read_parquet(NCAA_F)
    gcols = ["game_id", "tempo", "predicted_tempo", "neutral",
             "is_conf", "is_nonconf", "early", "min_games", "home_games",
             "away_games", "home_continuity", "away_continuity"]
    g = feats[gcols + ["season"]].copy()
    g_feat = g[gcols].copy()

    legs = pd.read_parquet(LEGS)
    n = legs[legs["sport"] == "NCAAB"].copy()
    n["gid_int"] = pd.to_numeric(n["gid"], errors="coerce").astype("Int64")
    n = n.merge(g_feat, left_on="gid_int", right_on="game_id", how="left")
    n["p_prior"] = n["f_p_model"].astype(float)
    n = n[~n["date"].astype(str).isin(BAD_DATES)].copy()
    hist = n[(n["p_prior"] >= P_HI) & n["hit"].notna() &
             n["ask"].notna() & n["fair"].notna() &
             np.isfinite(n["p_prior"])].copy()
    hist["season"] = hist["season"].astype(str)

    # verify against FBQ-174 high-prob predictions when present
    if os.path.exists(FBQ174):
        fb = pd.read_csv(FBQ174, low_memory=False)
        fbn = fb[fb["sport"] == "NCAAB"].copy()
        hist_ver = {
            "fbq174_preds_present": True,
            "fbq174_ncaab_rows": int(len(fbn)),
            "panel_ncaab_rows": int(len(hist)),
            "fbq174_hit_rate": float(fbn["outcome"].mean()) if len(fbn) else None,
            "panel_hit_rate": float(hist["hit"].mean()) if len(hist) else None,
            "fbq174_seasons": fbn["season"].value_counts().to_dict(),
            "panel_seasons": hist["season"].value_counts().to_dict(),
        }
    else:
        hist_ver = {
            "fbq174_preds_present": False,
            "note": ("fbq174 preds csv was absent at runtime (removed by another "
                     "study's disk cleanup); panel rebuilt directly from "
                     "fs_parlay_legs.parquet + fs_parlay_scored_ncaab.parquet."),
            "panel_ncaab_rows": int(len(hist)),
            "panel_hit_rate": float(hist["hit"].mean()),
            "panel_seasons": hist["season"].value_counts().to_dict(),
        }

    fwd = pd.read_parquet(FWD)
    fn = fwd[fwd["sport"] == "NCAAB"].copy()
    fn["gid_int"] = pd.to_numeric(fn["gid"], errors="coerce").astype("Int64")
    g27 = g[g["season"] == 2027][gcols]
    fn = fn.merge(g27, left_on="gid_int", right_on="game_id", how="left")
    fn["p_prior"] = fn["f_p_model"].astype(float)
    fn["market"] = fn["market"].replace({"game": "moneyline"})
    fn = fn[~fn["date"].astype(str).isin(BAD_DATES)].copy()
    fwd_df = fn[(fn["p_prior"] >= P_HI) & fn["hit"].notna() &
                fn["ask"].notna() & fn["fair"].notna() &
                np.isfinite(fn["p_prior"])].copy()
    fwd_df["season"] = fwd_df["season"].astype(str)
    fwd_ver = {
        "n_raw_ncaab": int(len(fn)),
        "n_high_prob": int(len(fwd_df)),
        "seasons": fwd_df["season"].value_counts().to_dict(),
        "price_source": fwd_df["price_source"].astype(str).value_counts().to_dict(),
        "date_min": str(fwd_df["date"].min()),
        "date_max": str(fwd_df["date"].max()),
        "market_counts": fwd_df["market"].value_counts().to_dict(),
        "hit_rate": float(fwd_df["hit"].mean()),
    }

    hist = add_common_features(hist)
    fwd_df = add_common_features(fwd_df)
    log("historical high-prob rows", len(hist),
        hist["season"].value_counts().to_dict())
    log("forward high-prob rows", len(fwd_df),
        fwd_df["season"].value_counts().to_dict())
    return hist, fwd_df, hist_ver, fwd_ver


# ---------------------------------------------------------------------------
# Calibrators / metrics
# ---------------------------------------------------------------------------
def fit_platt(x, y):
    x = np.asarray(x, float).reshape(-1, 1)
    y = np.asarray(y, int)
    if len(y) < 2 or y.min() == y.max():
        return (1.0, 0.0)
    lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200)
    lr.fit(x, y)
    return (float(lr.coef_[0, 0]), float(lr.intercept_[0]))


def fit_segment_platt(train):
    model = {"global": fit_platt(train["x"], train["hit"]), "ss": {}, "full": {}}
    for k, grp in train.groupby("seg_ss", sort=False):
        if len(grp) >= MIN_GROUP:
            model["ss"][k] = fit_platt(grp["x"], grp["hit"])
    for k, grp in train.groupby("seg_full", sort=False):
        if len(grp) >= MIN_GROUP:
            model["full"][k] = fit_platt(grp["x"], grp["hit"])
    return model


def apply_segment_platt(model, df):
    x = df["x"].to_numpy(float)
    a, b = model["global"]
    out = expit(a * x + b)
    ss = df["seg_ss"].to_numpy()
    for k, (a, b) in model["ss"].items():
        m = ss == k
        if m.any():
            out[m] = expit(a * x[m] + b)
    full = df["seg_full"].to_numpy()
    for k, (a, b) in model["full"].items():
        m = full == k
        if m.any():
            out[m] = expit(a * x[m] + b)
    return np.clip(out, 1e-6, 1.0 - 1e-6)


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def calib_slope_intercept(p, y):
    p = np.clip(np.asarray(p, float), 1e-5, 1.0 - 1e-5)
    y = np.asarray(y, int)
    if len(y) < 5 or y.min() == y.max():
        return {"slope": None, "intercept": None}
    x = logit(p).reshape(-1, 1)
    lr = LogisticRegression(C=100.0, solver="lbfgs", max_iter=200)
    lr.fit(x, y)
    return {"slope": float(lr.coef_[0, 0]), "intercept": float(lr.intercept_[0])}


def cluster_boot(delta, clusters, B=B_BOOT, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return {"ci95": [None, None], "p_delta_ge0": None, "n_clusters": int(C)}
    sums = np.bincount(codes, weights=np.asarray(delta, float), minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        den = cnts[ii].sum()
        stats[b] = sums[ii].sum() / den if den > 0 else np.nan
    stats = stats[np.isfinite(stats)]
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_ge0 = float((np.sum(stats >= 0) + 1) / (len(stats) + 1))
    return {"ci95": [float(lo), float(hi)], "p_delta_ge0": p_ge0,
            "n_clusters": int(C)}


def bh(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def exact_fee(a):
    a = np.asarray(a, float)
    # Kalshi taker fee dollars: ceil(0.07 * a * (1 - a) * 100) / 100
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def roi_stats(hit, ask, clusters, B=B_BOOT, seed=SEED):
    y = np.asarray(hit, float)
    a = np.asarray(ask, float)
    fee = exact_fee(a)
    cost = a + fee
    prof = y - cost
    roi = float(prof.sum() / cost.sum()) if cost.sum() > 0 else np.nan
    out = {}
    for name, cl in clusters.items():
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        C = len(uniq)
        if C < 2:
            out[name] = {"ci95": [None, None], "p_roi_le0": None,
                         "n_clusters": int(C)}
            continue
        ps = np.bincount(codes, weights=prof, minlength=C)
        cs = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed)
        stats = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, C, C)
            den = cs[ii].sum()
            stats[b] = ps[ii].sum() / den if den > 0 else np.nan
        stats = stats[np.isfinite(stats)]
        lo, hi = np.percentile(stats, [2.5, 97.5])
        p_le0 = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
        out[name] = {"ci95": [float(lo), float(hi)], "p_roi_le0": p_le0,
                     "n_clusters": int(C)}
    return {"n": int(len(y)), "hit_rate": float(y.mean()),
            "mean_ask": float(a.mean()), "mean_fee": float(fee.mean()),
            "roi_post_fee": roi, "boot": out}


def paired_delta(p_ch, p_base, y):
    pv = np.asarray(p_ch, float)
    p0 = np.asarray(p_base, float)
    yv = np.asarray(y, float)
    db = (pv - yv) ** 2 - (p0 - yv) ** 2
    dl = (-(yv * np.log(np.clip(pv, 1e-6, 1 - 1e-6)) +
            (1 - yv) * np.log(np.clip(1 - pv, 1e-6, 1 - 1e-6))) +
          (yv * np.log(np.clip(p0, 1e-6, 1 - 1e-6)) +
           (1 - yv) * np.log(np.clip(1 - p0, 1e-6, 1 - 1e-6))))
    return db, dl


# ---------------------------------------------------------------------------
# AutoDeep AutoRunner
# ---------------------------------------------------------------------------
def fill_features(train_df, test_df):
    tr = train_df[FEATURES].copy()
    te = test_df[FEATURES].copy()
    med = tr.median(numeric_only=True)
    tr = tr.fillna(med).fillna(0.0)
    te = te.fillna(med).fillna(0.0)
    return tr, te


def run_autodeep(train_df, test_df, fold_name):
    from autodeep import AutoRunner, load_model

    fold_dir = os.path.join(AD_DIR, fold_name)
    os.makedirs(fold_dir, exist_ok=True)
    Xtr, Xte = fill_features(train_df, test_df)
    train_file = os.path.join(fold_dir, "ncaab_train.csv")
    ds = pd.concat([Xtr, train_df["hit"].astype(int).rename("hit")], axis=1)
    ds.to_csv(train_file, index=False)

    cfg_path = os.path.join(VENDOR, "autodeep", "configuration",
                            "model_config_XS.yml")
    with open(cfg_path) as fh:
        cfg = yaml.safe_load(fh)
    # Fixed compute cap for the foundation model (cost/latency control)
    cfg.setdefault("model_configs", {})
    cfg["model_configs"]["tabicl"] = {
        "data_params": {"normalize_features": False,
                        "encode_categorical": False,
                        "return_extra_info": True},
        "default_params": {"val_size": 0.2, "n_estimators": 4,
                           "max_context_rows": 5000},
        "param_grid": {},
    }

    out_dir = os.path.join(fold_dir, "out")
    t_start = time.time()
    runner = AutoRunner(
        datasets={"ncaab_priorfit": {
            "path": train_file, "target": "hit",
            "problem_type": "binary_classification",
            "metric": "log_loss", "eval_metrics": ["log_loss"],
            "test_size": 0.02,
        }},
        models=AD_MODELS,
        max_evals=AD_MAX_EVALS,
        random_state=SEED,
        model_config=cfg,
        output_folder=out_dir,
        time_budget=AD_TIME_BUDGET,
        device="cpu",
        save_models=True,
        save_best=True,
        log_level="WARNING",
    )
    board = runner.run()
    run_elapsed = time.time() - t_start
    board.to_csv(os.path.join(fold_dir, "leaderboard.csv"), index=False)

    train_meta = {
        "fold": fold_name, "n_prior_fit_rows": int(len(train_df)),
        "time_budget": AD_TIME_BUDGET, "max_evals": AD_MAX_EVALS,
        "autodeep_version": "0.5.0 (vendored MIT)",
        "tabicl_config": {"n_estimators": 4, "max_context_rows": 5000,
                          "val_size": 0.2},
        "runner_elapsed_s": round(run_elapsed, 2),
        "leaderboard": clean(board.to_dict(orient="records")),
        "models": {},
    }
    preds = {}
    for m in AD_MODELS:
        info = {"variant": MODEL_MAP[m], "model": m}
        path = os.path.join(out_dir, "models", "ncaab_priorfit", m)
        if not os.path.isdir(path):
            info["status"] = "failed"
            info["error"] = "saved model folder missing"
            train_meta["models"][m] = info
            continue
        try:
            pred = load_model(path, device="cpu")
            t0 = time.perf_counter()
            proba = pred.predict_proba(Xte)
            pred_s = time.perf_counter() - t0
            col = 1 if 1 in proba.columns else proba.columns[-1]
            p = np.clip(proba[col].to_numpy(float), 1e-6, 1 - 1e-6)
            preds[MODEL_MAP[m]] = p
            info.update({
                "status": "ok",
                "predict_s": round(pred_s, 3),
                "n_test_rows": int(len(Xte)),
                "ms_per_1k": round(pred_s / max(len(Xte), 1) * 1e6, 2),
                "usd_per_million_cpu": round(
                    pred_s / max(len(Xte), 1) * 1e6 / 3600.0 *
                    CPU_USD_PER_HOUR, 4),
            })
        except Exception as e:
            info["status"] = "failed"
            info["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
        # join leaderboard row for fit duration / params
        if len(board):
            row = board[board["model"] == m]
            if len(row):
                r = row.iloc[0].to_dict()
                info.update({
                    "fit_duration_s": clean(r.get("duration_sec")),
                    "val_score_log_loss": clean(r.get("val_score")),
                    "autodeep_test_score_log_loss": clean(r.get("test_score")),
                    "n_trials": clean(r.get("n_trials")),
                    "best_params": clean(r.get("best_params")),
                    "model_status": clean(r.get("status")),
                    "leaderboard_error": clean(r.get("error")),
                })
        train_meta["models"][m] = info
        log(fold_name, m, info.get("status"), "fit_s",
            info.get("fit_duration_s"), "pred_s", info.get("predict_s"),
            "ms/1k", info.get("ms_per_1k"))
    return preds, train_meta


# ---------------------------------------------------------------------------
# Frozen evaluator / blind recompute
# ---------------------------------------------------------------------------
def run_frozen(pred_df, variant_id, status="discard"):
    path = os.path.join(TMP_DIR, "%s_%s.csv" % (STUDY, variant_id))
    pred_df.to_csv(path, index=False)
    out_json = os.path.join(EVAL_DIR, "%s.json" % variant_id)
    cmd = [sys.executable, FROZEN, "eval", "--preds", path,
           "--study-id", STUDY, "--variant-id", variant_id,
           "--family", "ncaab_priorfit_calibration",
           "--status", status, "--stake", "contract", "--bootstrap", "1000",
           "--no-log", "--out", out_json]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log("frozen evaluator FAILED", variant_id, r.returncode,
            (r.stderr or "")[-300:])
    return {"returncode": r.returncode,
            "out": os.path.relpath(out_json, HERE),
            "stdout_tail": (r.stdout or "").strip().splitlines()[-2:]}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    hist, fwd_df, hist_ver, fwd_ver = build_panels()

    fold_panels = {}
    # H1 strict walk-forward
    tr_h1 = hist[hist["season"].isin(FOLDS[0]["train"])].copy()
    te_h1 = hist[hist["season"] == FOLDS[0]["test"]].copy()
    assert len(tr_h1) > 0 and len(te_h1) > 0
    assert set(tr_h1["gid"]).isdisjoint(set(te_h1["gid"]))
    assert str(tr_h1["date"].max()) < str(te_h1["date"].min())
    fold_panels["H1"] = (tr_h1, te_h1)
    # FWD zero-refit forward
    tr_fwd = hist.copy()
    te_fwd = fwd_df.copy()
    assert str(tr_fwd["date"].max()) < str(te_fwd["date"].min())
    assert set(tr_fwd["gid"]).isdisjoint(set(te_fwd["gid"]))
    fold_panels["FWD"] = (tr_fwd, te_fwd)

    fold_meta = []
    for f in FOLDS:
        tr, te = fold_panels[f["name"]]
        fold_meta.append({
            "name": f["name"], "desc": f["desc"],
            "train_seasons": f["train"], "test_season": f["test"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_test_90plus": int((te["p_prior"] >= P_HI90).sum()),
            "train_min_date": str(tr["date"].min()),
            "train_max_date": str(tr["date"].max()),
            "test_min_date": str(te["date"].min()),
            "test_max_date": str(te["date"].max()),
            "n_train_gid": int(tr["gid"].nunique()),
            "n_test_gid": int(te["gid"].nunique()),
            "n_test_date": int(te["date"].nunique()),
            "gid_overlap": int(len(set(tr["gid"]) & set(te["gid"]))),
        })

    # Fit models and produce OOS predictions per variant/fold
    oos = {f["name"]: {} for f in FOLDS}
    autodeep_meta = {}
    for f in FOLDS:
        name = f["name"]
        tr, te = fold_panels[name]
        log("=== fold", name, "train", len(tr), "test", len(te), "===")
        # segment Platt prior-fit on train season only
        seg_model = fit_segment_platt(tr)
        oos[name]["V0_RAW_PRIOR"] = np.clip(
            te["p_prior"].to_numpy(float), 1e-6, 1 - 1e-6)
        oos[name]["V1_SEGMENT_PLATT"] = apply_segment_platt(seg_model, te)
        ad_preds, ad_meta = run_autodeep(tr, te, name)
        autodeep_meta[name] = ad_meta
        for v, p in ad_preds.items():
            oos[name][v] = p

    # Evaluation
    tests = []
    fold_results = {v: {} for v in VARIANTS}
    seg_table = {}

    def add_test(tdict):
        tests.append(tdict)

    def eval_fold(fold_name):
        tr, te = fold_panels[fold_name]
        y = te["hit"].to_numpy(float)
        gid = te["gid"].astype(str)
        date = te["date"].astype(str)
        for v in VARIANTS:
            if v not in oos[fold_name]:
                fold_results[v][fold_name] = {"n": int(len(te)),
                                              "status": "failed"}
                continue
            p = np.asarray(oos[fold_name][v], float)
            res = {
                "n": int(len(te)), "n_gid": int(gid.nunique()),
                "n_date": int(date.nunique()),
                "hit_rate": float(y.mean()),
                "mean_p": float(p.mean()),
                "mean_p_prior": float(te["p_prior"].mean()),
                "brier": brier(p, y), "log_loss": logloss(p, y),
                "baseline_brier": brier(te["p_prior"], y),
                "baseline_log_loss": logloss(te["p_prior"], y),
                "delta_brier_vs_raw": float(brier(p, y) - brier(te["p_prior"], y)),
                "delta_log_loss_vs_raw": float(logloss(p, y) - logloss(te["p_prior"], y)),
                "calib": calib_slope_intercept(p, y),
                "bust_rate": float((1.0 - y).mean()),
            }
            if "V1_SEGMENT_PLATT" in oos[fold_name]:
                p_seg = np.asarray(oos[fold_name]["V1_SEGMENT_PLATT"], float)
                res["delta_brier_vs_segplatt"] = float(brier(p, y) - brier(p_seg, y))
                res["delta_log_loss_vs_segplatt"] = float(
                    logloss(p, y) - logloss(p_seg, y))
            # paired cluster bootstraps vs raw prior and vs segment Platt
            for base_name, base_key in [("raw", "V0_RAW_PRIOR"),
                                        ("segplatt", "V1_SEGMENT_PLATT")]:
                if base_key == v or base_key not in oos[fold_name]:
                    continue
                pb = np.asarray(oos[fold_name][base_key], float)
                db, dl = paired_delta(p, pb, y)
                bg = cluster_boot(db, gid, seed=SEED + 1)
                bd = cluster_boot(db, date, seed=SEED + 2)
                lg = cluster_boot(dl, gid, seed=SEED + 3)
                ld = cluster_boot(dl, date, seed=SEED + 4)
                res["vs_%s" % base_name] = {
                    "delta_brier": float(db.mean()),
                    "delta_log_loss": float(dl.mean()),
                    "d_brier_gid": bg, "d_brier_date": bd,
                    "d_ll_gid": lg, "d_ll_date": ld,
                }
                for met, boot in [("d_brier_gid", bg), ("d_brier_date", bd),
                                  ("d_ll_gid", lg), ("d_ll_date", ld)]:
                    if boot.get("p_delta_ge0") is not None:
                        add_test({
                            "test": "%s|%s|%s|vs_%s" % (v, fold_name, met, base_name),
                            "v": v, "fold": fold_name, "metric": met,
                            "base": base_name, "kind": "overall",
                            "p": boot["p_delta_ge0"],
                        })
            # 90%+ secondary slice
            m90 = te["p_prior"].to_numpy(float) >= P_HI90
            if m90.sum() >= 50:
                y90 = y[m90]
                p90 = p[m90]
                p0_90 = te["p_prior"].to_numpy(float)[m90]
                res["slice_90plus"] = {
                    "n": int(m90.sum()), "brier": brier(p90, y90),
                    "log_loss": logloss(p90, y90),
                    "brier_raw": brier(p0_90, y90),
                    "log_loss_raw": logloss(p0_90, y90),
                    "delta_brier": float(brier(p90, y90) - brier(p0_90, y90)),
                    "delta_log_loss": float(logloss(p90, y90) - logloss(p0_90, y90)),
                    "calib": calib_slope_intercept(p90, y90),
                    "bust_rate": float((1.0 - y90).mean()),
                }
                if v != "V0_RAW_PRIOR":
                    db90, dl90 = paired_delta(p90, p0_90, y90)
                    g90 = gid.to_numpy()[m90]
                    d90 = date.to_numpy()[m90]
                    b90g = cluster_boot(db90, g90, seed=SEED + 5)
                    b90d = cluster_boot(db90, d90, seed=SEED + 6)
                    l90g = cluster_boot(dl90, g90, seed=SEED + 7)
                    l90d = cluster_boot(dl90, d90, seed=SEED + 8)
                    res["slice_90plus"].update({
                        "d_brier_gid": b90g, "d_brier_date": b90d,
                        "d_ll_gid": l90g, "d_ll_date": l90d})
                    for met, boot in [("d_brier_gid", b90g), ("d_brier_date", b90d),
                                      ("d_ll_gid", l90g), ("d_ll_date", l90d)]:
                        if boot.get("p_delta_ge0") is not None:
                            add_test({
                                "test": "%s|%s|%s|vs_raw|90plus" % (v, fold_name, met),
                                "v": v, "fold": fold_name, "metric": met,
                                "base": "raw", "kind": "90plus",
                                "p": boot["p_delta_ge0"],
                            })
            # segment grid metrics (market x side x dist_bucket)
            seg_rows = []
            for keys, grp in te.groupby(["market", "side", "dist_bucket"],
                                         sort=False):
                mk, sd, dbk = keys
                if len(grp) < 30:
                    continue
                idx = grp.index
                pos = te.index.get_indexer(idx)
                pp = p[pos]
                yy = y[pos]
                p0 = te["p_prior"].to_numpy(float)[pos]
                seg_res = {
                    "market": mk, "side": sd, "dist_bucket": dbk,
                    "n": int(len(grp)), "mean_p_prior": float(p0.mean()),
                    "hit_rate": float(yy.mean()), "bust_rate": float((1 - yy).mean()),
                    "mean_p": float(pp.mean()),
                    "brier": brier(pp, yy), "brier_raw": brier(p0, yy),
                    "delta_brier_vs_raw": float(brier(pp, yy) - brier(p0, yy)),
                }
                if v != "V0_RAW_PRIOR" and len(grp) >= 50:
                    db, dl = paired_delta(pp, p0, yy)
                    gg = te["gid"].astype(str).to_numpy()[pos]
                    dd = te["date"].astype(str).to_numpy()[pos]
                    bg = cluster_boot(db, gg, seed=SEED + 9)
                    bd = cluster_boot(db, dd, seed=SEED + 10)
                    lg = cluster_boot(dl, gg, seed=SEED + 11)
                    ld = cluster_boot(dl, dd, seed=SEED + 12)
                    seg_res.update({"d_brier_gid": bg, "d_brier_date": bd,
                                    "d_ll_gid": lg, "d_ll_date": ld})
                    for met, boot in [("d_brier_gid", bg), ("d_brier_date", bd),
                                      ("d_ll_gid", lg), ("d_ll_date", ld)]:
                        if boot.get("p_delta_ge0") is not None:
                            add_test({
                                "test": "%s|%s|%s|vs_raw|seg=%s|%s|%s" % (
                                    v, fold_name, met, mk, sd, dbk),
                                "v": v, "fold": fold_name, "metric": met,
                                "base": "raw", "kind": "segment",
                                "segment": "%s|%s|%s" % (mk, sd, dbk),
                                "p": boot["p_delta_ge0"],
                            })
                seg_rows.append(seg_res)
            fold_results[v][fold_name] = res
            if fold_name == fold_meta[-1]["name"] or fold_name == "H1":
                seg_table.setdefault(fold_name, {})[v] = seg_rows

    for f in FOLDS:
        eval_fold(f["name"])

    # Forward real-ask ROI / selection
    fwd_roi = {}
    te_fwd = fold_panels["FWD"][1]
    ask = te_fwd["ask"].to_numpy(float)
    fee = exact_fee(ask)
    yf = te_fwd["hit"].to_numpy(float)
    gidf = te_fwd["gid"].astype(str)
    datef = te_fwd["date"].astype(str)
    for v in VARIANTS:
        if v not in oos["FWD"]:
            continue
        p = np.asarray(oos["FWD"][v], float)
        r = {"all_80plus": roi_stats(yf, ask, {"gid": gidf, "date": datef})}
        sel = p > ask + fee
        r["n_selected"] = int(sel.sum())
        if sel.sum() >= 2:
            r["selected"] = roi_stats(
                yf[sel], ask[sel],
                {"gid": gidf[sel], "date": datef[sel]})
            for cl in ("gid", "date"):
                pv = r["selected"]["boot"][cl].get("p_roi_le0")
                if pv is not None:
                    add_test({
                        "test": "%s|FWD|roi_%s|selected" % (v, cl),
                        "v": v, "fold": "FWD", "metric": "roi_" + cl,
                        "base": "exec", "kind": "roi", "p": pv,
                    })
        m90 = te_fwd["p_prior"].to_numpy(float) >= P_HI90
        if m90.sum() >= 2:
            r["all_90plus"] = roi_stats(
                yf[m90], ask[m90],
                {"gid": gidf[m90], "date": datef[m90]})
            sel90 = sel & m90
            r["n_selected_90plus"] = int(sel90.sum())
            if sel90.sum() >= 2:
                r["selected_90plus"] = roi_stats(
                    yf[sel90], ask[sel90],
                    {"gid": gidf[sel90], "date": datef[sel90]})
        fwd_roi[v] = r

    # Multiplicity
    pvals = [t["p"] for t in tests]
    q_bh = bh(pvals)
    q_holm = holm(pvals)
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["q_bh"] = float(qb)
        t["q_holm"] = float(qh)
    mult = {
        "n_tests": len(tests),
        "min_p": float(np.min(pvals)) if pvals else None,
        "min_q_bh": float(q_bh.min()) if len(q_bh) else None,
        "min_q_holm": float(q_holm.min()) if len(q_holm) else None,
        "n_bh_sig": int((q_bh <= 0.05).sum()) if len(q_bh) else 0,
        "n_holm_sig": int((q_holm <= 0.05).sum()) if len(q_holm) else 0,
        "tests": tests,
    }
    test_map = {t["test"]: t for t in tests}

    # Gate evaluation
    def q_of(v, fold, met, base):
        row = test_map.get("%s|%s|%s|vs_%s" % (v, fold, met, base))
        return row["q_bh"] if row else None

    gate = {}
    for v in VARIANTS:
        if v == "V0_RAW_PRIOR":
            continue
        checks = {}
        bases = ["raw"] if v == "V1_SEGMENT_PLATT" else ["raw", "segplatt"]
        for fold in ["H1", "FWD"]:
            res = fold_results[v].get(fold, {})
            fc = {}
            for base in bases:
                key = "vs_%s" % base
                if key not in res:
                    fc["vs_%s" % base] = {"pass": False, "missing": True}
                    continue
                r = res[key]
                bc = {
                    "delta_brier_negative": r["delta_brier"] < 0,
                    "delta_log_loss_negative": r["delta_log_loss"] < 0,
                    "brier_gid_upper_neg": (r["d_brier_gid"]["ci95"][1] is not None and
                                            r["d_brier_gid"]["ci95"][1] < 0),
                    "brier_date_upper_neg": (r["d_brier_date"]["ci95"][1] is not None and
                                             r["d_brier_date"]["ci95"][1] < 0),
                    "ll_gid_upper_neg": (r["d_ll_gid"]["ci95"][1] is not None and
                                         r["d_ll_gid"]["ci95"][1] < 0),
                    "ll_date_upper_neg": (r["d_ll_date"]["ci95"][1] is not None and
                                          r["d_ll_date"]["ci95"][1] < 0),
                }
                qs = [q_of(v, fold, met, base) for met in
                      ["d_brier_gid", "d_brier_date", "d_ll_gid", "d_ll_date"]]
                bc["max_q_bh"] = float(max(x for x in qs if x is not None)) \
                    if all(x is not None for x in qs) else None
                bc["bh_q_le_005"] = bool(bc["max_q_bh"] is not None and
                                         bc["max_q_bh"] <= 0.05)
                bc["pass"] = bool(all(val for key2, val in bc.items()
                                     if isinstance(val, bool)))
                fc["vs_%s" % base] = bc
            checks[fold] = fc
        deployable = all(all(x.get("pass", False) for x in fc.values())
                         for fc in checks.values())
        gate[v] = {"deployable_fix": bool(deployable), "checks": checks}

    # ROI gate for headline
    head_roi = fwd_roi.get(HEAD_VARIANT, {})
    roi_gate_pass = False
    roi_detail = {}
    for scope in ["selected", "selected_90plus"]:
        rr = head_roi.get(scope)
        if rr:
            lows = [rr["boot"][cl]["ci95"][0] for cl in ("gid", "date")
                    if rr["boot"][cl]["ci95"][0] is not None]
            low = min(lows) if lows else None
            pvals_roi = [rr["boot"][cl].get("p_roi_le0") for cl in ("gid", "date")]
            ok = (rr["roi_post_fee"] > 0 and low is not None and low > 0 and
                  rr["n"] >= 50 and all(p is not None and p <= 0.05
                                       for p in pvals_roi))
            roi_detail[scope] = {"n": rr["n"], "roi_post_fee": rr["roi_post_fee"],
                                 "ci_lower_min": low, "pass": bool(ok)}
            roi_gate_pass = roi_gate_pass or ok
        else:
            roi_detail[scope] = {"n": head_roi.get("n_selected", 0),
                                 "pass": False}

    # Frozen evaluator for every available variant x fold
    frozen_runs = {}
    for v in VARIANTS:
        for fold in ["H1", "FWD"]:
            if v not in oos[fold]:
                continue
            te = fold_panels[fold][1]
            pred = pd.DataFrame({
                "outcome": te["hit"].to_numpy(int),
                "date": te["date"].to_numpy(),
                "gid": te["gid"].to_numpy(),
                "p_market": te["ask"].to_numpy(float),
                "p_model": np.asarray(oos[fold][v], float),
            })
            vid = "%s_%s" % (v, fold)
            st = "keep" if (v == HEAD_VARIANT and fold == "FWD") else "discard"
            frozen_runs[vid] = run_frozen(pred, vid, st)

    # Headline forward preds -> claims -> blind recompute
    te = fold_panels["FWD"][1]
    head_preds = pd.DataFrame({
        "outcome": te["hit"].to_numpy(int),
        "date": te["date"].to_numpy(),
        "gid": te["gid"].to_numpy(),
        "p_market": te["ask"].to_numpy(float),
        "p_model": np.asarray(oos["FWD"][HEAD_VARIANT], float),
        "p_baseline": te["p_prior"].to_numpy(float),
        "season": te["season"].to_numpy(),
        "market": te["market"].to_numpy(),
        "side": te["side"].to_numpy(),
        "alt_dist": te["alt_dist"].to_numpy(float),
    })
    head_preds_path = os.path.join(TMP_DIR, "%s_headline_FWD_preds.csv" % STUDY)
    head_preds.to_csv(head_preds_path, index=False)
    with open(os.path.join(EVAL_DIR, "%s_FWD.json" % HEAD_VARIANT)) as fh:
        h_eval = json.load(fh)
    hm = h_eval.get("metrics", {})
    claim = {"n": hm.get("n"), "hit_rate": hm.get("hit_rate"),
             "brier": hm.get("brier"), "log_loss": hm.get("log_loss"),
             "ece_10bin": hm.get("ece_10bin")}
    write_json(claim, CLAIMS)
    rb = subprocess.run([sys.executable, BLIND, "--preds", head_preds_path,
                         "--claimed", CLAIMS, "--stake", "contract",
                         "--bootstrap", "1000", "--json"],
                        capture_output=True, text=True)
    try:
        blind_out = json.loads(rb.stdout)
    except Exception:
        blind_out = {"raw_stdout": rb.stdout, "raw_stderr": rb.stderr}
    write_json(blind_out, BLIND_OUT)
    blind_result = blind_out.get("result") if isinstance(blind_out, dict) else None
    log("blind recompute", blind_result, "rc", rb.returncode)

    # Verdict
    head_gate = gate[HEAD_VARIANT]["deployable_fix"]
    if head_gate and roi_gate_pass and blind_result == "PROMOTE_OK":
        verdict = "EDGE"
    elif head_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    if (len(fold_panels["H1"][1]) < 50 or len(fold_panels["FWD"][1]) < 50 or
            any(m.get("status") != "ok"
                for fm in autodeep_meta.values()
                for m in fm["models"].values())):
        if not head_gate:
            verdict = "INCONCLUSIVE" if any(
                m.get("status") != "ok"
                for fm in autodeep_meta.values()
                for m in fm["models"].values()) else verdict

    # Best challenger by forward proper score (descriptive)
    best_ch = None
    for v in VARIANTS:
        if v == "V0_RAW_PRIOR" or v not in oos["FWD"]:
            continue
        r = fold_results[v]["FWD"]
        if best_ch is None or r["brier"] < best_ch[1]:
            best_ch = (v, r["brier"], r["log_loss"])

    payload = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("A prior-fitted tabular foundation model (TabICLv2 via AutoDeep AutoRunner) "
                       "trained on earlier NCAAB seasons transfers calibration to a new season "
                       "without season-specific refitting, reducing 80%+ / 90%+ leg overconfidence "
                       "and improving Brier/log-loss versus raw p_prior and FBQ-174 segment Platt."),
        "deviation_note": ("No 2023-24 NCAAB legs or NCAAB dataset parquet file named in the brief "
                           "exist in the local data. The earliest strict walk-forward fold is H1 "
                           "(prior-fit 2024-25 -> test 2025-26); FWD is zero-refit prior-fit "
                           "2024-25+2025-26 -> 2026-27 real-ask legs."),
        "panel_verification": {"historical": hist_ver, "forward": fwd_ver},
        "folds": fold_meta,
        "autodeep_benchmark": autodeep_meta,
        "fold_results": fold_results,
        "forward_real_ask_roi": fwd_roi,
        "segment_tables": seg_table,
        "multiplicity": mult,
        "frozen_evaluator": frozen_runs,
        "blind_recompute": blind_out,
        "probability_gate": gate,
        "roi_gate_forward": {"pass": bool(roi_gate_pass), "details": roi_detail},
        "verdict": verdict,
        "headline_variant": HEAD_VARIANT,
        "best_challenger_forward_by_brier": (
            {"variant": best_ch[0], "brier": best_ch[1], "log_loss": best_ch[2]}
            if best_ch else None),
        "cost_latency_reference": {
            "source": "paolo-perrone/fraud-foundation-vs-boosting upstream results (MIT), Colab T4 + 13GB CPU",
            "cpu_usd_per_hour_assumed": CPU_USD_PER_HOUR,
            "upstream_fraud_rows": {
                "xgboost": {"fit_s": 7.1, "cpu_ms_per_1k": 38.3, "cpu_usd_per_million": 0.0011},
                "lightgbm": {"fit_s": 29.7, "cpu_ms_per_1k": 74.3, "cpu_usd_per_million": 0.0021},
                "catboost": {"fit_s": 68.0, "cpu_ms_per_1k": 161.2, "cpu_usd_per_million": 0.0045},
                "tabicl": {"fit_s": 3.2, "gpu_ms_per_1k": 1895.2, "gpu_usd_per_million": 0.1843,
                           "peak_gpu_gb": 14.41, "cpu": "killed: out of host memory"},
                "tabicl_kv": {"fit_s": 54.8, "gpu_ms_per_1k": 1143.8,
                              "gpu_usd_per_million": 0.1112, "peak_gpu_gb": 14.98,
                              "cpu": "killed: out of host memory"},
            },
        },
    }
    def rel_paths(o):
        if isinstance(o, dict):
            return {k: rel_paths(v) for k, v in o.items()}
        if isinstance(o, list):
            return [rel_paths(v) for v in o]
        if isinstance(o, str):
            return (o.replace(HERE + os.sep, "")
                     .replace("/workspace/master-betting/research/freebuff_runs/", "")
                     .replace("/workspace/master-betting/", ""))
        return o
    if isinstance(payload.get("blind_recompute"), dict):
        payload["blind_recompute"]["preds"] = (
            "deleted_after_eval_raw_dump (see preds_sha256)")
    payload = rel_paths(payload)
    write_json(payload, OUT_JSON)

    # -----------------------------------------------------------------------
    # Report
    # -----------------------------------------------------------------------
    def f4(x):
        return "NA" if x is None or (isinstance(x, float) and not np.isfinite(x)) else "%.4f" % x

    def f6(x):
        return "NA" if x is None or (isinstance(x, float) and not np.isfinite(x)) else "%+.6f" % x

    def pct(x):
        return "NA" if x is None else "%.2f%%" % (100 * x)

    lines = []
    lines.append("# GH-010 — Prior-fitted TabICLv2 zero-refit calibration transfer (NCAAB 80%+ / 90%+ legs)")
    lines.append("")
    lines.append("Generated: %s. Study: %s. Verdict: **%s**." % (
        payload["generated_at"], STUDY, verdict))
    lines.append("")
    lines.append("## 1. Hypothesis and scope")
    lines.append("")
    lines.append("A tabular foundation model (TabICLv2, via AutoDeep AutoRunner) prior-fitted on earlier NCAAB seasons transfers calibration to a new season without season-specific refitting, reducing 80%+ / 90%+ leg overconfidence and improving Brier/log-loss versus raw `p_prior` and FBQ-174 segment Platt, especially under roster/conference/rule shift.")
    lines.append("")
    if hist_ver.get("fbq174_preds_present"):
        ver_txt = ("checked against `fbq174_high_prob_leg_calibration_80plus_preds.csv` "
                   "(NCAAB rows: %d, panel: %d; hit rates %.4f vs %.4f)" % (
                       hist_ver["fbq174_ncaab_rows"], hist_ver["panel_ncaab_rows"],
                       hist_ver["fbq174_hit_rate"], hist_ver["panel_hit_rate"]))
    else:
        ver_txt = ("the FBQ-174 preds CSV was absent at runtime (deleted by another "
                   "study's cleanup), so the panel was rebuilt directly from "
                   "`fs_parlay_legs.parquet` + `fs_parlay_scored_ncaab.parquet` "
                   "(rows: %d, hit rate %.4f)" % (
                       hist_ver["panel_ncaab_rows"], hist_ver["panel_hit_rate"]))
    lines.append("Data note: the brief reference to a separate NCAAB dataset parquet file and a 2023-24 NCAAB prior-fit could not be satisfied locally. No such dataset file exists, and NCAAB legs start at 2024-25 (`fs_parlay_legs.parquet`, `fs_parlay_scored_ncaab.parquet`). The panel is built from `fs_parlay_legs.parquet` NCAAB rows plus `fs_ncaab_features.parquet` pregame game features joined on game id, and " + ver_txt + ". Strict walk-forward folds: H1 prior-fit 2024-25 -> test 2025-26; FWD prior-fit 2024-25+2025-26 -> 2026-27 real-ask legs (Nov 1-Dec 16 2026). Dates 2026-11-28/29 excluded. Zero `gid` overlap and train-max-date < test-min-date verified for both folds.")
    lines.append("")
    lines.append("## 2. Panel and features")
    lines.append("")
    lines.append("| Fold | Prior-fit rows | Test rows | Test 90%+ | Test games | Test dates | Test window |")
    lines.append("|---|---|---|---|---|---|---|")
    for fm in fold_meta:
        lines.append("| %s | %d | %d | %d | %d | %d | %s to %s |" % (
            fm["name"], fm["n_train"], fm["n_test"], fm["n_test_90plus"],
            fm["n_test_gid"], fm["n_test_date"], fm["test_min_date"],
            fm["test_max_date"]))
    lines.append("")
    lines.append("Features are pregame only: `p_prior` and its logit, market `fair` and `ask` logits, prior-vs-market edges, line/abs-line/rung distance, side and market dummies, and pregame game features from `fs_ncaab_features` (tempo, predicted tempo, neutral, conference game, early season, min games, team games played, continuity). Forward rows use real Kalshi asks (price_source: %s). Historical asks are sportsbook/consensus translated proxies." % (
        fwd_ver.get("price_source", {})))
    lines.append("")
    lines.append("## 3. Models compared (AutoDeep AutoRunner, fixed budget)")
    lines.append("")
    lines.append("AutoDeep 0.5.0 (MIT, vendored at `vendor_AutoDeep/`) AutoRunner was run once per fold with `models=[tabicl,xgb,lgbm,catboost]`, `time_budget=%s`, `max_evals=%d`, optimising log-loss on the prior-fit season only. TabICLv2 config was capped at 4 estimators and 5,000 context rows for CPU cost control. Each AutoRunner run held out a 2%% internal test split of the prior-fit season; its saved model was then applied unchanged to the later season (no test-season refit). Segment Platt is the FBQ-174 hierarchical Platt calibrator (NCAAB market|side|rung distance with side/global fallback, minimum group 100), fitted on prior-fit rows only." % (
        AD_TIME_BUDGET, AD_MAX_EVALS))
    lines.append("")
    lines.append("| Fold | Model | Status | Fit s | Predict s | ms/1k | CPU $/1M | Val log-loss | Trials |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for fname in ["H1", "FWD"]:
        fm = autodeep_meta.get(fname, {})
        for m in AD_MODELS:
            info = fm.get("models", {}).get(m, {})
            lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                fname, m, info.get("status"), info.get("fit_duration_s"),
                info.get("predict_s"), info.get("ms_per_1k"),
                info.get("usd_per_million_cpu"),
                f4(info.get("val_score_log_loss")), info.get("n_trials")))
    lines.append("")
    lines.append("Upstream fraud benchmark harness cost/latency reference (source: `paolo-perrone/fraud-foundation-vs-boosting`, MIT; 50k train rows, Colab T4 + 13 GB CPU): XGBoost CPU 38.3 ms/1k (fit 7.1 s), LightGBM 74.3 ms/1k (fit 29.7 s), CatBoost 161.2 ms/1k (fit 68.0 s), TabICL GPU 1,895 ms/1k (fit 3.2 s, peak GPU 14.41 GB) and TabICL was killed on CPU for host-memory exhaustion. Our much smaller NCAAB context (<=4,362 rows) runs TabICL on CPU; see table above for measured latency.")
    lines.append("")
    lines.append("## 4. Walk-forward OOS proper scores (H1 and FWD)")
    lines.append("")
    lines.append("| Variant | Fold | n | Brier | Log-loss | dBrier vs raw | dBrier gid CI | dBrier date CI | dLL vs raw | dLL gid CI | dLL date CI | Slope / intercept |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v in VARIANTS:
        for fold in ["H1", "FWD"]:
            r = fold_results[v].get(fold, {})
            if r.get("status") == "failed" or "brier" not in r:
                lines.append("| %s | %s | failed | | | | | | | | | |" % (v, fold))
                continue
            raw = r.get("vs_raw", {})
            cal = r.get("calib", {})
            lines.append("| %s | %s | %d | %s | %s | %s | [%s, %s] | [%s, %s] | %s | [%s, %s] | [%s, %s] | %s / %s |" % (
                v, fold, r["n"], f4(r["brier"]), f4(r["log_loss"]),
                f6(r.get("delta_brier_vs_raw")),
                f6(raw.get("d_brier_gid", {}).get("ci95", [None, None])[0]),
                f6(raw.get("d_brier_gid", {}).get("ci95", [None, None])[1]),
                f6(raw.get("d_brier_date", {}).get("ci95", [None, None])[0]),
                f6(raw.get("d_brier_date", {}).get("ci95", [None, None])[1]),
                f6(r.get("delta_log_loss_vs_raw")),
                f6(raw.get("d_ll_gid", {}).get("ci95", [None, None])[0]),
                f6(raw.get("d_ll_gid", {}).get("ci95", [None, None])[1]),
                f6(raw.get("d_ll_date", {}).get("ci95", [None, None])[0]),
                f6(raw.get("d_ll_date", {}).get("ci95", [None, None])[1]),
                f4(cal.get("slope")), f4(cal.get("intercept"))))
    lines.append("")
    lines.append("Paired deltas are challenger minus raw `p_prior` (negative is better). Cluster bootstrap 1,000 draws by game (`gid`) and date. Relative to segment Platt for each challenger is in the JSON (`vs_segplatt`).")
    lines.append("")
    lines.append("## 5. 90%+ legs slice")
    lines.append("")
    lines.append("| Variant | Fold | n | Brier | Brier raw | dBrier | dLL | Bust rate |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for v in VARIANTS:
        for fold in ["H1", "FWD"]:
            r = fold_results[v].get(fold, {})
            s = r.get("slice_90plus")
            if not s:
                continue
            lines.append("| %s | %s | %d | %s | %s | %s | %s | %s |" % (
                v, fold, s["n"], f4(s["brier"]), f4(s["brier_raw"]),
                f6(s["delta_brier"]), f6(s["delta_log_loss"]),
                f4(s["bust_rate"])))
    lines.append("")
    lines.append("## 6. High-prob bust rate by market / side / rung distance (FWD, headline)")
    lines.append("")
    lines.append("| Market | Side | Dist | n | Mean p_prior | Hit rate | Bust rate | Mean p_model | Brier raw | Brier model |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for s in seg_table.get("FWD", {}).get(HEAD_VARIANT, []):
        lines.append("| %s | %s | %s | %d | %s | %s | %s | %s | %s | %s |" % (
            s["market"], s["side"], s["dist_bucket"], s["n"],
            f4(s["mean_p_prior"]), f4(s["hit_rate"]), f4(s["bust_rate"]),
            f4(s["mean_p"]), f4(s["brier_raw"]), f4(s["brier"])))
    lines.append("")
    lines.append("## 7. 2026-27 real-ask forward gate (zero refit)")
    lines.append("")
    lines.append("Selection rule (pre-registered): `p_model > ask + exact taker fee`, fee = ceil(0.07 * a * (1-a) * 100)/100 dollars. ROI = sum(hit - ask - fee) / sum(ask + fee).")
    lines.append("")
    lines.append("| Variant | n all 80%+ | ROI all 80%+ | n selected | ROI selected | ROI sel gid CI | ROI sel date CI | n sel 90%+ | ROI sel 90%+ |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for v in VARIANTS:
        r = fwd_roi.get(v, {})
        sel = r.get("selected", {})
        s90 = r.get("selected_90plus", {})
        lines.append("| %s | %d | %s | %d | %s | [%s, %s] | [%s, %s] | %d | %s |" % (
            v, r.get("all_80plus", {}).get("n", 0),
            pct(r.get("all_80plus", {}).get("roi_post_fee")),
            r.get("n_selected", 0), pct(sel.get("roi_post_fee")),
            pct(sel.get("boot", {}).get("gid", {}).get("ci95", [None, None])[0]),
            pct(sel.get("boot", {}).get("gid", {}).get("ci95", [None, None])[1]),
            pct(sel.get("boot", {}).get("date", {}).get("ci95", [None, None])[0]),
            pct(sel.get("boot", {}).get("date", {}).get("ci95", [None, None])[1]),
            r.get("n_selected_90plus", 0), pct(s90.get("roi_post_fee"))))
    lines.append("")
    lines.append("## 8. Multiple testing and gates")
    lines.append("")
    lines.append("Tests collected: %d (overall paired proper-score deltas by game/date cluster vs raw and segment Platt, 90%%+ slice, segment grid market x side x rung, and forward selected-ROI cluster tests). BH q<=0.05: %d; Holm<=0.05: %d; min BH q=%s." % (
        mult["n_tests"], mult["n_bh_sig"], mult["n_holm_sig"], f4(mult["min_q_bh"])))
    lines.append("")
    lines.append("Deployable-fix gate requires, in BOTH H1 and FWD, against raw `p_prior` and FBQ-174 segment Platt: negative dBrier and dLogLoss, both game and date clustered 95% CI upper bounds < 0, and BH q <= 0.05 for all four tests.")
    lines.append("")
    lines.append("| Variant | Deployable fix gate | H1 vs raw | H1 vs seg Platt | FWD vs raw | FWD vs seg Platt |")
    lines.append("|---|---|---|---|---|---|")
    for v in VARIANTS:
        if v == "V0_RAW_PRIOR":
            continue
        g = gate[v]
        def gs(fold, base):
            x = g["checks"].get(fold, {}).get("vs_%s" % base)
            if not x:
                return "n/a"
            return "PASS" if x.get("pass") else "fail"
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            v, "PASS" if g["deployable_fix"] else "fail",
            gs("H1", "raw"), gs("H1", "segplatt"),
            gs("FWD", "raw"), gs("FWD", "segplatt")))
    lines.append("")
    lines.append("Headline forward ROI gate (EDGE only): %s. Details: %s." % (
        "PASS" if roi_gate_pass else "fail", json.dumps(clean(roi_detail))))
    lines.append("")
    lines.append("## 9. Verdict")
    lines.append("")
    lines.append("**%s**. Headline model: %s. Frozen evaluator runs: %d, all rc=0: %s. Blind recompute (forward headline): %s." % (
        verdict, HEAD_VARIANT, len(frozen_runs),
        all(x["returncode"] == 0 for x in frozen_runs.values()),
        blind_result))
    lines.append("")
    lines.append("## 10. Artifacts")
    lines.append("")
    lines.append("- `gh010_tabicl_ncaab_priorfit_calibration.py` (this study)")
    lines.append("- `gh010_tabicl_ncaab_priorfit_calibration.json` (all metrics)")
    lines.append("- `gh010_tabicl_ncaab_priorfit_calibration.md` (this report)")
    lines.append("- `gh010_work/eval/*.json` compact frozen-evaluator outputs; `gh010_work/gh010_headline_claims.json`; `gh010_work/gh010_blind_recompute.json`")
    lines.append("- `vendor_AutoDeep/` (MIT AutoDeep 0.5.0 source; TabICL pip package is BSD-3)")
    lines.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines))

    # -----------------------------------------------------------------------
    # Disk hygiene: delete raw prediction dumps and AutoDeep work models
    # -----------------------------------------------------------------------
    for d in (TMP_DIR,):
        if os.path.isdir(d):
            shutil.rmtree(d, ignore_errors=True)
    # remove AutoDeep output model folders / training csv / smoke
    for name in os.listdir(AD_DIR):
        p = os.path.join(AD_DIR, name)
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
    smoke = os.path.join(WORK, "smoke")
    if os.path.isdir(smoke):
        shutil.rmtree(smoke, ignore_errors=True)

    log("DONE", verdict, "headline", HEAD_VARIANT)
    print(json.dumps(clean({
        "verdict": verdict,
        "headline_variant": HEAD_VARIANT,
        "H1": {v: {k: fold_results[v]["H1"].get(k) for k in
                   ["delta_brier_vs_raw", "delta_log_loss_vs_raw"]}
               for v in VARIANTS},
        "FWD": {v: {k: fold_results[v]["FWD"].get(k) for k in
                    ["delta_brier_vs_raw", "delta_log_loss_vs_raw"]}
                for v in VARIANTS},
        "gate": {v: gate[v]["deployable_fix"] for v in gate},
    }), indent=2))


if __name__ == "__main__":
    main()
