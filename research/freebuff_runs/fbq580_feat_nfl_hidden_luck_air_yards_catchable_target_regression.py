#!/usr/bin/env python3
"""FBQ-580: NFL Hidden Box-Score Luck (Unrealized Air-Yards, Drop/Catch-Rate
Over-Expected Mean Reversion, RZ-TD Conversion Regression) on WR/TE
Receiving-Yards + Receptions over Market Logit.

Branch of FBQ-547 (Cover-2 shell already priced). Tests whether strictly
causal empirical-Bayes shrunk hidden box-score luck features beat the
real-vig consensus closing line (B1_market_close) on F1/F2 expanding
walk-forward and Dec-2026 F3 real Kalshi asks.

Research only. Zero live wiring, zero bets/orders/APIs/secrets. Inputs are
read-only derived parquet/csv only; zero SQLite opened.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-580"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq580_feat_nfl_hidden_luck_air_yards_catchable_target_regression"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq580_work"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
WEEK_2026 = ROOT / "data/raw/nfl_week_2026.csv"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5802026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 50
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": [2023], "test": [2024]},
    {"name": "F2", "train": [2023, 2024], "test": [2025]},
]
BAND = ("35_70", 0.35, 0.70)
MARKETS = ["player_reception_yds", "player_receptions"]

BASE_FEATS = ["line", "line_minus_expected", "log_line"]
CLEAN_ROLE = [
    "adot_ewm5", "adot_ewm10", "adot_ma3",
    "tb_nfl_p_short_tgt_share", "tb_nfl_p_deep_tgt_share", "tb_nfl_p_adot_prior",
    "tb_nfl_p_contested_rate", "tb_nfl_p_yac_per_rec_prior",
    "target_share_ewm5", "target_share_ewm10", "targets_ewm5", "targets_ewm10",
    "air_yards_share_ewm5", "wopr_ewm5",
    "route_part_clean_ewm5", "route_part_clean_ewm10",
    "snap_pct_ewm5", "receiving_yards_ewm5", "receiving_yards_ewm10",
    "receptions_ewm5", "receiving_air_yards_ewm5",
    "is_te", "is_wr", "is_slot_proxy", "under_role", "home_flag",
]

# Empirical-Bayes shrunk hidden-luck features (strictly prior PBP player-games).
EB_FEATS = [
    "eb_unrealized_air_pg", "eb_unrealized_air_pt", "eb_unrealized_over_rec",
    "eb_catch_rate_oe", "eb_yac_oe_per_comp", "eb_rec_yards_oe_per_tgt",
    "eb_rz_td_oe_per_rz", "eb_rz_targets_pg", "eb_rz_target_share",
]
MR_FEATS = ["mr_catch_oe_diff", "mr_unrealized_air_diff"]
PBP5_LEVEL = [
    "pbp5_air_yards_pt", "pbp5_deep_tgt_share", "pbp5_short_tgt_share",
    "pbp5_targets_pg", "pbp5_catch_rate", "pbp5_yac_per_comp", "pbp5_rz_targets_pg",
]
LUCK_FEATS = EB_FEATS + MR_FEATS + PBP5_LEVEL
INTER_LUCK = [
    "ix_unreal_te", "ix_unreal_wr", "ix_catchoe_line",
    "ix_rzoe_line", "ix_unreal_adot", "ix_catchoe_adot",
]

VARIANTS = ["PLATT", "ROLE", "LUCK", "LUCK_X", "FULL"]
VARIANT_FEATS = {
    "PLATT": BASE_FEATS,
    "ROLE": BASE_FEATS + CLEAN_ROLE,
    "LUCK": BASE_FEATS + LUCK_FEATS,
    "LUCK_X": BASE_FEATS + LUCK_FEATS + INTER_LUCK,
    "FULL": BASE_FEATS + CLEAN_ROLE + LUCK_FEATS + INTER_LUCK,
}
for _k in VARIANT_FEATS:
    VARIANT_FEATS[_k] = list(dict.fromkeys(VARIANT_FEATS[_k]))

CREATIVE_FEATS = LUCK_FEATS + INTER_LUCK

TESTS = []
SEED_STATE = [0]


def next_seed():
    SEED_STATE[0] += 1
    return SEED + SEED_STATE[0]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(x, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    running = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, (m - i) * pv[idx])
        running = max(running, val)
        adj[idx] = running
    out[ok] = adj
    return out


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ bootstrap
def _cluster_sums(vals, codes, C):
    return np.bincount(codes, weights=vals, minlength=C).astype(float)


def cluster_boot_loss(y, p_model, p_market, clusters, B=B_BOOT, seed=0):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_market, float), 1e-6, 1 - 1e-6)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(y) < 2:
        return {"brier": None, "logloss": None}
    eps = 1e-9
    br = (pm - y) ** 2 - (pk - y) ** 2
    ll = (-(y * np.log(pm + eps) + (1 - y) * np.log(1 - pm + eps))
          + (y * np.log(pk + eps) + (1 - y) * np.log(1 - pk + eps)))
    cnt = np.bincount(codes, minlength=C).astype(float)
    out = {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    den = np.maximum(cnt[idx].sum(1), 1.0)
    for name, dr in [("brier", br), ("logloss", ll)]:
        sm = _cluster_sums(dr, codes, C)
        draws = sm[idx].sum(1) / den
        point = float(dr.mean())
        lo, hi = np.percentile(draws, [2.5, 97.5])
        p_ge0 = (1.0 + float(np.sum(draws >= 0.0))) / (B + 1.0)
        out[name] = {
            "point": point, "ci": [float(lo), float(hi)],
            "p": float(p_ge0), "n_clusters": int(C),
        }
    return out


def cluster_boot_mean_resid(resid, clusters, B=B_BOOT, seed=0):
    r = np.asarray(resid, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(r) < 2:
        return None
    cnt = np.bincount(codes, minlength=C).astype(float)
    sm = _cluster_sums(r, codes, C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    den = np.maximum(cnt[idx].sum(1), 1.0)
    draws = sm[idx].sum(1) / den
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = (1.0 + float(np.sum(draws <= 0.0))) / (B + 1.0)
    p_ge0 = (1.0 + float(np.sum(draws >= 0.0))) / (B + 1.0)
    return {"point": float(r.mean()), "ci": [float(lo), float(hi)],
            "p_le0": p_le0, "p_ge0": p_ge0}


# ------------------------------------------------------------------ logistic
def fit_logit_offset(Xtr, ytr, off_tr, Xte, off_te, l2=2.0):
    Xtr = np.asarray(Xtr, dtype=float)
    Xte = np.asarray(Xte, dtype=float)
    ytr = np.asarray(ytr, dtype=float)
    off_tr = np.asarray(off_tr, dtype=float)
    off_te = np.asarray(off_te, dtype=float)
    if Xtr.ndim == 1:
        Xtr = Xtr.reshape(-1, 1)
    if Xte.ndim == 1:
        Xte = Xte.reshape(-1, 1)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr_f = np.where(np.isfinite(Xtr), Xtr, med)
    Xte_f = np.where(np.isfinite(Xte), Xte, med)
    mu = Xtr_f.mean(axis=0)
    sd = Xtr_f.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Ztr = np.clip((Xtr_f - mu) / sd, -6.0, 6.0)
    Zte = np.clip((Xte_f - mu) / sd, -6.0, 6.0)
    d = Ztr.shape[1]
    eps = 1e-9

    def nll(theta):
        b = theta[0]
        w = theta[1:]
        eta = off_tr + b + Ztr @ w
        p = sigmoid(eta)
        ll = -(ytr * np.log(p + eps) + (1.0 - ytr) * np.log(1.0 - p + eps)).sum()
        reg = 0.5 * l2 * float(w @ w)
        g_eta = p - ytr
        gb = float(g_eta.sum())
        gw = Ztr.T @ g_eta + l2 * w
        return ll + reg, np.r_[gb, gw]

    res = minimize(nll, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-10})
    theta = res.x if np.all(np.isfinite(res.x)) else np.zeros(d + 1)
    p_te = sigmoid(off_te + theta[0] + Zte @ theta[1:])
    return np.clip(p_te, 0.005, 0.995), int(res.success)


def fit_logit_offset_cv(Xtr, ytr, off_tr, dates, Xte, off_te,
                        grid=(1.0, 5.0, 20.0, 100.0, 500.0, 2000.0)):
    Xtr = np.asarray(Xtr, dtype=float)
    Xte = np.asarray(Xte, dtype=float)
    ytr = np.asarray(ytr, dtype=float)
    off_tr = np.asarray(off_tr, dtype=float)
    off_te = np.asarray(off_te, dtype=float)
    dt = pd.to_datetime(pd.Series(dates), errors="coerce")
    uniq = np.sort(dt.dropna().unique())
    best_l2 = 200.0
    best_ll = None
    if len(uniq) >= 5:
        cut = uniq[max(1, int(len(uniq) * 0.8) - 1)]
        va = (dt > cut).to_numpy() & np.isfinite(off_tr)
        tr = (~va) & np.isfinite(off_tr)
        if va.sum() >= 100 and tr.sum() >= 100:
            for l2 in grid:
                p_va, _ = fit_logit_offset(Xtr[tr], ytr[tr], off_tr[tr],
                                           Xtr[va], off_tr[va], l2=l2)
                pv = np.clip(p_va, 1e-6, 1 - 1e-6)
                ll = float(-np.mean(ytr[va] * np.log(pv) + (1 - ytr[va]) * np.log(1 - pv)))
                if best_ll is None or ll < best_ll:
                    best_ll = ll
                    best_l2 = float(l2)
    p_te, ok = fit_logit_offset(Xtr, ytr, off_tr, Xte, off_te, l2=best_l2)
    return p_te, ok, best_l2, best_ll


# ------------------------------------------------------------------ weekly stats
WEEK_COLS = [
    "game_id", "season", "week", "season_type", "player_id", "player_display_name",
    "position", "team", "opponent_team", "targets", "carries", "receptions",
    "receiving_yards", "rushing_yards", "receiving_air_yards", "receiving_tds",
    "target_share", "air_yards_share", "wopr",
]


def load_weekly():
    frames = []
    for yr in range(2020, 2027):
        p = ROOT / f"data/raw/nfl_week_{yr}.csv"
        if not p.exists():
            continue
        hdr = pd.read_csv(p, nrows=0).columns.tolist()
        use = [c for c in WEEK_COLS if c in hdr]
        d = pd.read_csv(p, usecols=use, low_memory=False)
        d = d[d["season_type"].astype(str) == "REG"].copy()
        d["season"] = yr
        frames.append(d)
    w = pd.concat(frames, ignore_index=True)
    w["game_id"] = w["game_id"].astype(str)
    w["player_id"] = w["player_id"].astype(str)
    w["week"] = pd.to_numeric(w["week"], errors="coerce").astype(int)
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "receiving_air_yards", "receiving_tds", "target_share", "air_yards_share",
              "wopr"]:
        if c in w.columns:
            w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    w["position"] = w["position"].astype(str).str.upper()
    return w


# ------------------------------------------------------------------ PBP hidden luck
DEPTH_EDGES = [-99.0, 0.0, 5.0, 10.0, 15.0, 20.0, 30.0, 99.0]
DEFAULT_CATCH = np.array([0.78, 0.70, 0.64, 0.56, 0.48, 0.38, 0.30])
DEFAULT_YAC = np.array([5.5, 5.0, 4.5, 3.8, 3.0, 2.2, 1.5])
DEF_RZ_TD_RATE = 0.18
EB_K = 4.0

RAW_COLS = [
    "raw_unrealized_air_pg", "raw_unrealized_air_pt", "raw_unrealized_over_rec",
    "raw_catch_oe", "raw_yac_oe_per_comp", "raw_rec_yards_oe_per_tgt",
    "raw_rz_td_oe_per_rz", "raw_rz_targets_pg", "raw_rz_target_share",
    "raw_air_yards_pt", "raw_deep_tgt_share", "raw_short_tgt_share",
    "raw_targets_pg", "raw_catch_rate", "raw_yac_per_comp",
]
EB_RAW = [
    "raw_unrealized_air_pg", "raw_unrealized_air_pt", "raw_unrealized_over_rec",
    "raw_catch_oe", "raw_yac_oe_per_comp", "raw_rec_yards_oe_per_tgt",
    "raw_rz_td_oe_per_rz",
]
ROLL_MAP = {
    "raw_unrealized_air_pg": "eb_unrealized_air_pg",
    "raw_unrealized_air_pt": "eb_unrealized_air_pt",
    "raw_unrealized_over_rec": "eb_unrealized_over_rec",
    "raw_catch_oe": "eb_catch_rate_oe",
    "raw_yac_oe_per_comp": "eb_yac_oe_per_comp",
    "raw_rec_yards_oe_per_tgt": "eb_rec_yards_oe_per_tgt",
    "raw_rz_td_oe_per_rz": "eb_rz_td_oe_per_rz",
    "raw_rz_targets_pg": "eb_rz_targets_pg",
    "raw_rz_target_share": "eb_rz_target_share",
    "raw_air_yards_pt": "pbp5_air_yards_pt",
    "raw_deep_tgt_share": "pbp5_deep_tgt_share",
    "raw_short_tgt_share": "pbp5_short_tgt_share",
    "raw_targets_pg": "pbp5_targets_pg",
    "raw_catch_rate": "pbp5_catch_rate",
    "raw_yac_per_comp": "pbp5_yac_per_comp",
    "raw_rz_targets_pg2": "pbp5_rz_targets_pg",
}
PBP_FEATURE_OUT = LUCK_FEATS


def _depth_bins(air):
    return pd.cut(air, bins=DEPTH_EDGES, labels=False, include_lowest=True).fillna(0).astype(int)


def build_pbp_luck_features(pid_pos):
    log("loading PBP 2023-2026 pass plays for hidden-luck features ...")
    usecols = [
        "game_id", "play_id", "season", "week", "season_type", "posteam",
        "defteam", "pass_attempt", "air_yards", "complete_pass", "yards_gained",
        "yards_after_catch", "receiver_player_id", "yardline_100",
        "touchdown", "pass_touchdown",
    ]
    frames = []
    for yr in [2023, 2024, 2025, 2026]:
        p = pd.read_csv(PBP_RAW / f"play_by_play_{yr}.csv.gz", usecols=usecols,
                        low_memory=False)
        p = p[p["season_type"].astype(str) == "REG"].copy()
        p["season"] = int(yr)
        frames.append(p)
    B = pd.concat(frames, ignore_index=True)
    B["week"] = pd.to_numeric(B["week"], errors="coerce")
    B["play_id"] = pd.to_numeric(B["play_id"], errors="coerce")
    B["pass_attempt"] = pd.to_numeric(B["pass_attempt"], errors="coerce")
    B["air_yards"] = pd.to_numeric(B["air_yards"], errors="coerce")
    B["complete_pass"] = pd.to_numeric(B["complete_pass"], errors="coerce").fillna(0.0)
    B["yards_gained"] = pd.to_numeric(B["yards_gained"], errors="coerce").fillna(0.0)
    B["yards_after_catch"] = pd.to_numeric(B["yards_after_catch"], errors="coerce").fillna(0.0)
    B["yardline_100"] = pd.to_numeric(B["yardline_100"], errors="coerce")
    B["touchdown"] = pd.to_numeric(B["touchdown"], errors="coerce").fillna(0.0)
    B["pass_touchdown"] = pd.to_numeric(B["pass_touchdown"], errors="coerce").fillna(0.0)

    pa = B[(B["pass_attempt"] == 1) & B["receiver_player_id"].notna()].copy()
    pa["rec_id"] = pa["receiver_player_id"].astype(str)
    pa = pa[pa["rec_id"] != ""].copy()
    pa["depth_bin"] = _depth_bins(pa["air_yards"].fillna(0.0))
    pa["yac_comp"] = np.where(pa["complete_pass"] == 1, pa["yards_after_catch"], np.nan)
    pa["rz_target"] = (pa["yardline_100"] <= 20).astype(float)
    pa["rz_td"] = (pa["rz_target"] * (
        (pa["complete_pass"] == 1) & ((pa["pass_touchdown"] == 1) | (pa["touchdown"] == 1))
    ).astype(float))

    # prior-season league depth-bin completion / YAC rates (causal; static fallback for 2023)
    pa["exp_catch"] = 0.0
    pa["exp_yac"] = 0.0
    pa["exp_rz_td_rate"] = DEF_RZ_TD_RATE
    for s in [2023, 2024, 2025, 2026]:
        prior = pa[pa["season"] < s]
        if len(prior) > 0:
            rc = prior.groupby("depth_bin")["complete_pass"].mean().reindex(range(len(DEFAULT_CATCH)))
            rc = rc.fillna(pd.Series(DEFAULT_CATCH)).to_numpy(float)
            yc = prior[prior["complete_pass"] == 1].groupby("depth_bin")["yac_comp"].mean().reindex(
                range(len(DEFAULT_YAC)))
            yc = yc.fillna(pd.Series(DEFAULT_YAC)).to_numpy(float)
            rzt = prior[prior["rz_target"] == 1]
            rz_rate = float(rzt["rz_td"].mean()) if len(rzt) > 20 else DEF_RZ_TD_RATE
        else:
            rc = DEFAULT_CATCH.copy()
            yc = DEFAULT_YAC.copy()
            rz_rate = DEF_RZ_TD_RATE
        m = (pa["season"] == s).to_numpy()
        bins = pa.loc[m, "depth_bin"].to_numpy()
        pa.loc[m, "exp_catch"] = rc[bins]
        pa.loc[m, "exp_yac"] = yc[bins]
        pa.loc[m, "exp_rz_td_rate"] = rz_rate

    pa["rec_yards"] = np.where(pa["complete_pass"] == 1, pa["yards_gained"], 0.0)
    pa["air_yards_f"] = pa["air_yards"].fillna(0.0)
    pa["unrealized_air"] = pa["air_yards_f"] - pa["rec_yards"]
    pa["catch_oe"] = pa["complete_pass"] - pa["exp_catch"]
    pa["yac_oe"] = np.where(pa["complete_pass"] == 1, pa["yards_after_catch"] - pa["exp_yac"], 0.0)
    pa["rec_yards_oe"] = pa["rec_yards"] - pa["exp_catch"] * (
        pa["air_yards_f"].clip(lower=0.0) + pa["exp_yac"])
    pa["rz_td_oe"] = pa["rz_td"] - pa["exp_rz_td_rate"] * pa["rz_target"]
    pa["deep_tgt"] = (pa["air_yards_f"] >= 20).astype(float)
    pa["short_tgt"] = (pa["air_yards_f"] <= 10).astype(float)

    pg = pa.groupby(["game_id", "season", "week", "rec_id"], as_index=False).agg(
        targets=("rec_id", "size"),
        air_sum=("air_yards_f", "sum"),
        rec_yards=("rec_yards", "sum"),
        unrealized_air=("unrealized_air", "sum"),
        catch_oe=("catch_oe", "sum"),
        yac_oe=("yac_oe", "sum"),
        rec_yards_oe=("rec_yards_oe", "sum"),
        rz_targets=("rz_target", "sum"),
        rz_tds=("rz_td", "sum"),
        rz_td_oe=("rz_td_oe", "sum"),
        deep_tgt=("deep_tgt", "sum"),
        short_tgt=("short_tgt", "sum"),
        comp=("complete_pass", "sum"),
        yac_sum=("yac_comp", "sum"),
    )
    tg = pg["targets"].clip(lower=1).to_numpy(float)
    pg["raw_targets_pg"] = pg["targets"].astype(float)
    pg["raw_unrealized_air_pg"] = pg["unrealized_air"]
    pg["raw_unrealized_air_pt"] = pg["unrealized_air"] / tg
    pg["raw_unrealized_over_rec"] = pg["unrealized_air"] / (pg["rec_yards"] + 20.0)
    pg["raw_catch_oe"] = pg["catch_oe"] / tg
    pg["raw_catch_rate"] = pg["comp"] / tg
    pg["raw_yac_oe_per_comp"] = np.where(pg["comp"] > 0, pg["yac_oe"] / pg["comp"].clip(lower=1), np.nan)
    pg["raw_yac_per_comp"] = np.where(pg["comp"] > 0, pg["yac_sum"] / pg["comp"].clip(lower=1), np.nan)
    pg["raw_rec_yards_oe_per_tgt"] = pg["rec_yards_oe"] / tg
    pg["raw_air_yards_pt"] = pg["air_sum"] / tg
    pg["raw_deep_tgt_share"] = pg["deep_tgt"] / tg
    pg["raw_short_tgt_share"] = pg["short_tgt"] / tg
    pg["raw_rz_targets_pg"] = pg["rz_targets"].astype(float)
    pg["raw_rz_target_share"] = pg["rz_targets"] / tg
    pg["raw_rz_targets_pg2"] = pg["rz_targets"].astype(float)
    pg["raw_rz_td_oe_per_rz"] = np.where(
        pg["rz_targets"] > 0, pg["rz_td_oe"] / pg["rz_targets"].clip(lower=1), np.nan)
    for c in ["raw_yac_oe_per_comp", "raw_yac_per_comp"]:
        pg[c] = pg[c].replace([np.inf, -np.inf], np.nan)

    pg["pid"] = pg["rec_id"].astype(str)
    pg["pos"] = pg["pid"].map(lambda x: pid_pos.get(str(x), "UNK"))
    pg = pg.sort_values(["season", "week", "game_id"]).reset_index(drop=True)

    # position-season prior means of EB residuals from strictly earlier seasons
    prior_mean_tables = {}
    for c in EB_RAW:
        rows = []
        for s in [2023, 2024, 2025, 2026]:
            pr = pg[pg["season"] < s]
            if len(pr) == 0:
                gm = 0.0
                d = {"WR": 0.0, "TE": 0.0, "RB": 0.0}
            else:
                gm = float(pd.to_numeric(pr[c], errors="coerce").mean())
                if not np.isfinite(gm):
                    gm = 0.0
                d = {}
                for pos in ["WR", "TE", "RB"]:
                    v = pd.to_numeric(pr.loc[pr["pos"] == pos, c], errors="coerce")
                    d[pos] = float(v.mean()) if v.notna().sum() >= 20 else gm
            for pos in list(d.keys()) + ["UNK", "FB", "QB"]:
                rows.append({"season": s, "pos": pos, "prior_mean": d.get(pos, gm)})
        pt = pd.DataFrame(rows)
        prior_mean_tables[c] = pt

    # rolling prior windows per player (strictly shift(1))
    g = pg.groupby("pid", sort=False)
    for c in RAW_COLS + ["raw_rz_targets_pg2", "raw_catch_oe", "raw_unrealized_air_pg"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce")
    out = pg[["game_id", "season", "week", "pid", "pos"]].copy()
    n_prior = g.cumcount().clip(upper=5).to_numpy(float)
    out["n_prior5"] = n_prior
    for c in RAW_COLS + ["raw_rz_targets_pg2"]:
        out[f"_m5_{c}"] = g[c].transform(
            lambda s: s.shift(1).rolling(5, min_periods=1).mean()).to_numpy(float)
    for c in ["raw_catch_oe", "raw_unrealized_air_pg"]:
        out[f"_m3_{c}"] = g[c].transform(
            lambda s: s.shift(1).rolling(3, min_periods=1).mean()).to_numpy(float)
        out[f"_m8_{c}"] = g[c].transform(
            lambda s: s.shift(1).rolling(8, min_periods=1).mean()).to_numpy(float)

    # merge position-season prior mean and empirical-Bayes shrink
    for c in EB_RAW:
        pt = prior_mean_tables[c]
        out = out.merge(pt, on=["season", "pos"], how="left")
        pm = out["prior_mean"].fillna(0.0).to_numpy(float)
        m5 = out[f"_m5_{c}"].to_numpy(float)
        w = n_prior
        eb = np.where(np.isfinite(m5), (w * np.nan_to_num(m5) + EB_K * pm) / (w + EB_K), pm)
        out[ROLL_MAP[c]] = eb
        out = out.drop(columns=["prior_mean"])
    for c in RAW_COLS:
        if c in EB_RAW:
            continue
        out[ROLL_MAP[c]] = out[f"_m5_{c}"].to_numpy(float)
    out["pbp5_rz_targets_pg"] = out["_m5_raw_rz_targets_pg2"].to_numpy(float)
    out["mr_catch_oe_diff"] = out["_m3_raw_catch_oe"].to_numpy(float) - out["_m8_raw_catch_oe"].to_numpy(float)
    out["mr_unrealized_air_diff"] = (
        out["_m3_raw_unrealized_air_pg"].to_numpy(float)
        - out["_m8_raw_unrealized_air_pg"].to_numpy(float))

    keep_cols = ["game_id", "pid"] + PBP_FEATURE_OUT
    hist = out[keep_cols].copy()
    hist = hist.rename(columns={"game_id": "gid"})

    # latest 2026 (week<16) last-5 player window for F3
    d26 = pg[(pg["season"] == 2026) & (pg["week"] < 16)].sort_values(["week", "game_id"])
    rows = []
    for pid, gg in d26.groupby("pid", sort=False):
        tail = gg.tail(5)
        n = len(tail)
        rec = {"pid": pid, "pos": gg["pos"].iloc[-1], "n_prior5": float(min(n, 5))}
        for c in RAW_COLS + ["raw_rz_targets_pg2"]:
            v = pd.to_numeric(tail[c], errors="coerce")
            rec[f"_m5_{c}"] = float(v.mean()) if v.notna().any() else np.nan
        for c in ["raw_catch_oe", "raw_unrealized_air_pg"]:
            v3 = pd.to_numeric(gg.tail(3)[c], errors="coerce")
            v8 = pd.to_numeric(gg.tail(8)[c], errors="coerce")
            rec[f"_m3_{c}"] = float(v3.mean()) if v3.notna().any() else np.nan
            rec[f"_m8_{c}"] = float(v8.mean()) if v8.notna().any() else np.nan
        rows.append(rec)
    latest = pd.DataFrame(rows)
    if len(latest):
        for c in EB_RAW:
            pr = pg[pg["season"] < 2026]
            gm = float(pd.to_numeric(pr[c], errors="coerce").mean())
            if not np.isfinite(gm):
                gm = 0.0
            pmap = {}
            for pos in ["WR", "TE", "RB"]:
                v = pd.to_numeric(pr.loc[pr["pos"] == pos, c], errors="coerce")
                pmap[pos] = float(v.mean()) if v.notna().sum() >= 20 else gm
            pm = latest["pos"].map(pmap).fillna(gm).to_numpy(float)
            m5 = latest[f"_m5_{c}"].to_numpy(float)
            w = latest["n_prior5"].to_numpy(float)
            latest[ROLL_MAP[c]] = np.where(
                np.isfinite(m5), (w * np.nan_to_num(m5) + EB_K * pm) / (w + EB_K), pm)
        for c in RAW_COLS:
            if c in EB_RAW:
                continue
            latest[ROLL_MAP[c]] = latest[f"_m5_{c}"].to_numpy(float)
        latest["pbp5_rz_targets_pg"] = latest["_m5_raw_rz_targets_pg2"].to_numpy(float)
        latest["mr_catch_oe_diff"] = latest["_m3_raw_catch_oe"] - latest["_m8_raw_catch_oe"]
        latest["mr_unrealized_air_diff"] = (
            latest["_m3_raw_unrealized_air_pg"] - latest["_m8_raw_unrealized_air_pg"])
        latest = latest[["pid"] + PBP_FEATURE_OUT].copy()

    raw_pg = pg[["game_id", "season", "week", "pid", "pos"] + RAW_COLS].copy()
    log(f"PBP luck: pass plays={len(pa)} player-games={len(pg)} latest2026 players={len(latest)}")
    return {"hist": hist, "latest": latest, "raw_pg": raw_pg}


# ------------------------------------------------------------------ derived
def add_derived(d):
    d = d.copy()
    line = pd.to_numeric(d.get("line"), errors="coerce")
    exp_rec = pd.to_numeric(d.get("receptions_ewm5"), errors="coerce")
    exp_yds = pd.to_numeric(d.get("receiving_yards_ewm5"), errors="coerce")
    mk = d.get("market", pd.Series("", index=d.index)).astype(str)
    expected = np.where(mk == "player_receptions", exp_rec, exp_yds)
    d["line_minus_expected"] = line.to_numpy(float) - np.asarray(expected, float)
    d["log_line"] = np.log1p(np.maximum(line.to_numpy(float), 0.0))

    def col(c):
        if c in d.columns:
            return pd.to_numeric(d[c], errors="coerce").to_numpy(float)
        return np.full(len(d), np.nan)

    unreal = col("eb_unrealized_air_pt")
    catchoe = col("eb_catch_rate_oe")
    rzoe = col("eb_rz_td_oe_per_rz")
    adot = col("adot_ewm5")
    if not np.isfinite(adot).any():
        adot = col("pbp5_air_yards_pt")
    is_te = col("is_te")
    is_wr = col("is_wr")
    lm = col("line_minus_expected")
    if not np.isfinite(lm).any():
        lm = col("line")
    d["ix_unreal_te"] = unreal * is_te
    d["ix_unreal_wr"] = unreal * is_wr
    d["ix_catchoe_line"] = catchoe * lm
    d["ix_rzoe_line"] = rzoe * lm
    d["ix_unreal_adot"] = unreal * adot
    d["ix_catchoe_adot"] = catchoe * adot
    return d


# ------------------------------------------------------------------ panels
def build_hist_panel(df, luck):
    log("building historical 2023-2025 WR/TE receptions + rec-yards book panel ...")
    r = df[(df["source"] == "book_2023_2025")
           & (df["market"].isin(MARKETS))
           & (df["nfl_season"].isin([2023, 2024, 2025]))].copy()
    r = r[r["position"].isin(["WR", "TE"])].copy()
    r["ask"] = 1.0 / pd.to_numeric(r["over_decimal"], errors="coerce")
    r["fair"] = pd.to_numeric(r["market_p"], errors="coerce")
    r["actual"] = pd.to_numeric(r["actual"], errors="coerce")
    r["line"] = pd.to_numeric(r["line"], errors="coerce")
    r["y"] = (r["actual"] > r["line"]).astype(float)
    r["spread_proxy"] = r["ask"] - r["fair"]
    n0 = len(r)
    ok = (r["actual"].notna() & r["y"].isin([0.0, 1.0])
          & r["ask"].notna() & (r["ask"] > 0) & (r["ask"] < 1)
          & r["fair"].notna() & (r["fair"] > 0) & (r["fair"] < 1)
          & (r["line"] > 0)
          & r["spread_proxy"].between(-1e-9, SPREAD_MAX + 1e-9))
    r = r[ok].copy()
    r["date"] = pd.to_datetime(r["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    r = r[r["date"].notna()].copy()
    for c in ["gid", "pid", "team", "opponent"]:
        r[c] = r[c].astype(str)
    r["nfl_season"] = pd.to_numeric(r["nfl_season"], errors="coerce").astype(int)
    adot = pd.to_numeric(r["adot_ewm5"], errors="coerce")
    sts = pd.to_numeric(r["tb_nfl_p_short_tgt_share"], errors="coerce")
    r["is_slot_proxy"] = ((r["position"] == "WR")
                          & ((adot <= 10.5) | (sts >= 0.40))).astype(float)
    r["under_role"] = ((r["is_slot_proxy"] == 1)
                       | (r["position"] == "TE")).astype(float)
    band = (r["ask"] >= BAND[1]) & (r["ask"] <= BAND[2])
    r_band = r[band].copy()
    summary = {
        "rows_loaded": int(n0),
        "rows_after_realvig_spread_filter": int(len(r)),
        "rows_band_35_70": int(len(r_band)),
        "rows_under_role_band": int(r_band["under_role"].sum()),
        "seasons_all": {str(k): int(v) for k, v in r.groupby("nfl_season").size().items()},
        "seasons_band": {str(k): int(v) for k, v in r_band.groupby("nfl_season").size().items()},
        "by_market_band": {str(k): int(v) for k, v in r_band.groupby("market").size().items()},
        "by_position_band": {str(k): int(v) for k, v in r_band.groupby("position").size().items()},
        "games_band": int(r_band["gid"].nunique()),
        "dates_band": int(r_band["date"].nunique()),
        "players_band": int(r_band["pid"].nunique()),
        "dropped_filter": int(n0 - len(r)),
        "dropped_out_of_band": int(len(r) - len(r_band)),
    }
    r_band = attach_hist(r_band, luck)
    return r_band, summary


def build_f3_panel(df, luck):
    log("building Dec-2026 week-16 real Kalshi receptions + rec-yards panel ...")
    d = df[(df["source"] == "kalshi_2026")
           & (df["market"].isin(MARKETS))
           & (df["nfl_season"] == 2026)
           & (df["position"].isin(["WR", "TE"]))].copy()
    d["ask"] = pd.to_numeric(d["yes_ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["yes_bid"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["spread"] = d["ask"] - d["bid"]
    d["fair"] = (d["ask"] + d["bid"]) / 2.0
    n0 = len(d)
    ok = (d["ask"].notna() & (d["ask"] > 0) & (d["ask"] < 1)
          & d["bid"].notna() & (d["bid"] > 0)
          & (d["spread"] >= -1e-9) & (d["spread"] <= SPREAD_MAX + 1e-9))
    d = d[ok].copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["gid", "pid", "team", "opponent"]:
        d[c] = d[c].astype(str)
    adot = pd.to_numeric(d["adot_ewm5"], errors="coerce")
    sts = pd.to_numeric(d["tb_nfl_p_short_tgt_share"], errors="coerce")
    d["is_slot_proxy"] = ((d["position"] == "WR")
                          & ((adot <= 10.5) | (sts >= 0.40))).astype(float)
    d["under_role"] = ((d["is_slot_proxy"] == 1)
                       | (d["position"] == "TE")).astype(float)
    d = d[(d["ask"] >= BAND[1]) & (d["ask"] <= BAND[2])].copy()
    summary = {
        "rows_raw_2026": int(n0),
        "rows_band_35_70": int(len(d)),
        "under_role_band": int(d["under_role"].sum()),
        "games": int(d["gid"].nunique()),
        "et_dates": int(d["date"].nunique()),
        "date_min": str(d["date"].min()) if len(d) else None,
        "date_max": str(d["date"].max()) if len(d) else None,
        "players": int(d["pid"].nunique()),
        "settled_rows": int(pd.to_numeric(d["actual"], errors="coerce").notna().sum()) if "actual" in d else 0,
        "by_market": {str(k): int(v) for k, v in d.groupby("market").size().items()},
        "by_position": {str(k): int(v) for k, v in d.groupby("position").size().items()},
    }
    d = attach_f3(d, luck)
    return d, summary


def attach_hist(r, luck):
    h = luck["hist"].drop_duplicates(["gid", "pid"])
    r = r.merge(h, on=["gid", "pid"], how="left")
    return add_derived(r)


def attach_f3(d, luck):
    lat = luck["latest"].drop_duplicates(["pid"])
    d = d.merge(lat, on="pid", how="left")
    return add_derived(d)


# ------------------------------------------------------------------ coverage audit
def audit_f3_coverage():
    log("auditing full Dec-2026 quote_time_log + results.jsonl coverage ...")
    con = duckdb.connect()
    con.execute("SET threads=4")
    rows = con.execute(f"""
        SELECT COUNT(*) AS rows,
               COUNT(DISTINCT ticker) AS unique_legs,
               COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
               MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_min,
               MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_max,
               SUM(CASE WHEN CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) IN (DATE '2026-11-28', DATE '2026-11-29') THEN 1 ELSE 0 END) AS nov28_29_rows,
               COUNT(DISTINCT CASE WHEN sport='NFL' THEN ticker END) AS nfl_legs,
               COUNT(DISTINCT CASE WHEN series IN ('KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS','KXNFLREC','KXNFLANYTD','KXNFLTD') THEN ticker END) AS nfl_prop_legs
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
    """).fetchdf()
    nfl_series = con.execute(f"""
        SELECT series, COUNT(*) AS rows, COUNT(DISTINCT ticker) AS legs
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE sport='NFL' GROUP BY 1 ORDER BY 2 DESC
    """).fetchdf()
    con.close()
    n_rows = 0
    n_settled = 0
    tickers = set()
    nfl_settled = 0
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                n_settled += 1
                tk = str(o.get("ticker"))
                tickers.add(tk)
                if "KXNFL" in tk:
                    nfl_settled += 1
    r0 = rows.iloc[0].to_dict() if len(rows) else {}
    et_dates = int(r0.get("et_dates") or 0)
    unique_legs = int(r0.get("unique_legs") or 0)
    gate = bool(et_dates >= 15 and unique_legs >= 23000 and n_settled >= 20000)
    return {
        "quote_time_log": {
            "rows": int(r0.get("rows") or 0),
            "unique_legs": unique_legs,
            "et_dates": et_dates,
            "date_min": str(r0.get("date_min")),
            "date_max": str(r0.get("date_max")),
            "nov28_29_rows": int(r0.get("nov28_29_rows") or 0),
            "nfl_legs": int(r0.get("nfl_legs") or 0),
            "nfl_player_prop_legs": int(r0.get("nfl_prop_legs") or 0),
            "nfl_series_breakdown": nfl_series.to_dict(orient="records"),
        },
        "results_jsonl": {
            "n_rows": int(n_rows),
            "n_settled_binary": int(n_settled),
            "unique_settled_tickers": int(len(tickers)),
            "kxnfl_settled_rows": int(nfl_settled),
        },
        "full_f3_coverage_gate": gate,
        "nov28_29_excluded": True,
        "et_slate_date_join": "game_start_utc -> America/New_York ET date",
        "nfl_prop_quote_time_log_available": bool(int(r0.get("nfl_prop_legs") or 0) > 0),
    }


# ------------------------------------------------------------------ ATTD diagnostic
def run_attd_diagnostic(weekly, luck):
    """ATTD has no real market prices in local allowed inputs; evaluate a
    calibration-only WF model (base rate vs luck logistic) on weekly labels."""
    log("building ATTD calibration diagnostic (no market prices => not gate-eligible) ...")
    w = weekly[(weekly["season"].isin([2023, 2024, 2025]))
               & (weekly["position"].isin(["WR", "TE"]))
               & (weekly["targets"] > 0)].copy()
    w["gid"] = w["game_id"].astype(str)
    w["pid"] = w["player_id"].astype(str)
    w["y_td"] = (pd.to_numeric(w["receiving_tds"], errors="coerce").fillna(0.0) > 0).astype(float)
    h = luck["hist"].drop_duplicates(["gid", "pid"])
    w = w.merge(h, on=["gid", "pid"], how="left")
    w = w.dropna(subset=["y_td"])
    out = {"available": True, "gate_eligible": False,
           "note": "No real ATTD/anytime-TD market prices exist in local allowed inputs "
                   "(clean parquet/odds_hist only rec yds/receptions/rush yds; quote_time_log "
                   "NFL series only game/spread/total; results.jsonl 0 KXNFL). Diagnostic vs "
                   "train base rate only; never a B1_market_close claim.",
           "rows": int(len(w)), "seasons": {str(k): int(v) for k, v in w.groupby("season").size().items()}}
    if len(w) < MIN_CELL_N:
        out["status"] = "not_estimable"
        return out
    feats = [c for c in LUCK_FEATS if c in w.columns]
    feats = [c for c in feats
             if np.isfinite(pd.to_numeric(w[c], errors="coerce").to_numpy(float)).sum() >= 50]
    folds = {}
    for fold in FOLDS:
        tr = w[w["season"].isin(fold["train"])].copy()
        te = w[w["season"].isin(fold["test"])].copy()
        if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
            continue
        base = float(np.clip(tr["y_td"].mean(), 1e-4, 1 - 1e-4))
        Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        Xte = te[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        ytr = tr["y_td"].to_numpy(float)
        yte = te["y_td"].to_numpy(float)
        p_te, ok = fit_logit_offset(Xtr, ytr, np.zeros(len(tr)), Xte, np.zeros(len(te)), l2=200.0)
        eps = 1e-9
        b_model = float(np.mean((p_te - yte) ** 2))
        b_base = float(np.mean((base - yte) ** 2))
        l_model = float(np.mean(-(yte * np.log(p_te + eps) + (1 - yte) * np.log(1 - p_te + eps))))
        l_base = float(np.mean(-(yte * np.log(base + eps) + (1 - yte) * np.log(1 - base + eps))))
        folds[fold["name"]] = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "hit_rate": float(yte.mean()), "base_rate": base,
            "brier_model": b_model, "brier_base": b_base,
            "brier_skill_vs_base": float(b_base - b_model),
            "log_loss_model": l_model, "log_loss_base": l_base,
            "log_loss_skill_vs_base": float(l_base - l_model),
            "fit_ok": int(ok), "n_features": len(feats),
        }
    out["folds"] = folds
    return out


# ------------------------------------------------------------------ shadow maker
def run_shadow_maker():
    out = {"ok": False}
    try:
        ms = load_module("fbq580_ms", MAKER_SIM)
        s = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_rows"] = int(len(s))
        out["shadow_dates"] = int(s["slate_date"].nunique())
        out["shadow_sports"] = {str(k): int(v) for k, v in s["sport"].value_counts().items()}
        out["shadow_nfl_rows"] = int((s["sport"].astype(str) == "NFL").sum())
        cells = {}
        base = s[(s["ask"] >= 0.35) & (s["ask"] <= 0.70)]
        for pol, Lc, Fc in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(base, Lc, Fc, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is not None:
                pt = st["point"]
                cells[f"ALL_35_70_{pol}"] = {
                    "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                    "fill_rate": pt.get("fill_rate"),
                    "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "n_dates": pt.get("n_dates"),
                    "ci_gid_roi": (st.get("ci_gid") or {}).get("roi_fill_ceil") if st else None,
                    "ci_date_roi": (st.get("ci_date") or {}).get("roi_fill_ceil") if st else None,
                }
        out["cells_diagnostic"] = cells
        out["diagnostic_only"] = bool(out["shadow_dates"] < 15 or out["shadow_nfl_rows"] == 0)
        out["maker_roi_pass"] = False
        out["maker_as_pass"] = False
        out["ok"] = True
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


# ------------------------------------------------------------------ frozen eval
def run_frozen_eval(pred_df, variant_id):
    out = {"ok": False}
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        tmp_csv = WORK / "tmp_preds_F2.csv"
        outj = WORK / "tmp_frozen_F2.json"
        cpath = WORK / "tmp_claims_F2.json"
        tmp = pd.DataFrame({
            "date": pred_df["date"].astype(str).to_numpy(),
            "gid": pred_df["gid"].astype(str).to_numpy(),
            "outcome": pred_df["y"].astype(int).to_numpy(),
            "p_market": pd.to_numeric(pred_df["fair"], errors="coerce").to_numpy(float),
            "p_model": np.asarray(pred_df["p_model"], dtype=float),
            "fee_type": "taker",
            "split": "test",
            "fold": "F2",
        })
        tmp = tmp[np.isfinite(tmp["p_market"]) & np.isfinite(tmp["p_model"])].reset_index(drop=True)
        tmp.to_csv(tmp_csv, index=False)
        out["n_rows"] = int(len(tmp))
        try:
            cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", variant_id,
                   "--family", "fbq580_nfl_hidden_luck",
                   "--status", "discard", "--liquidity", "taker",
                   "--fee-series", "standard", "--bootstrap", str(B_BOOT),
                   "--out", str(outj), "--no-log"]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0 and outj.exists():
                raw = json.load(open(outj))
                met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
                keep = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                        "brier_skill_vs_market", "log_loss", "log_loss_market",
                        "ece_10bin", "roi_pre_fee", "roi_post_fee",
                        "p_value_roi_post_fee_le0"]
                out["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
                out["raw_rc"] = 0
            else:
                out["raw_rc"] = int(r.returncode)
                out["raw_err"] = (r.stderr or r.stdout)[-500:]
            claimed = {k: out.get("metrics", {}).get(k) for k in
                       ["n", "brier_model", "brier_market", "brier_skill_vs_market",
                        "log_loss", "roi_post_fee", "roi_pre_fee", "hit_rate", "ece_10bin"]
                       if out.get("metrics", {}).get(k) is not None}
            json.dump({"frozen_eval_claim": claimed}, open(cpath, "w"))
            bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--claims-path", "frozen_eval_claim",
                    "--tol", "0.01", "--min-n", "40", "--liquidity", "taker", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            out["blind_rc"] = int(br.returncode)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {}
            except Exception:
                bj = {}
            out["blind_result"] = bj.get("result", (br.stdout or br.stderr)[-300:])
            if isinstance(bj, dict):
                out["blind_n_recomputed"] = bj.get("n_recomputed")
                out["blind_comparisons"] = bj.get("comparisons")
        except Exception as e:
            out["error"] = f"{type(e).__name__}: {e}"
    finally:
        for p in [WORK / "tmp_preds_F2.csv", WORK / "tmp_frozen_F2.json",
                  WORK / "tmp_claims_F2.json"]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    log(f"frozen_eval rc={out.get('raw_rc')} brier={out.get('metrics', {}).get('brier_model')} "
        f"blind={out.get('blind_result')}")
    return out


def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{v*100:.2f}%"
    return f"{v:.{nd}f}"


def main():
    log(f"{STUDY} start")
    WORK.mkdir(parents=True, exist_ok=True)
    for target in (OUT_JSON, OUT_MD):
        if target.exists():
            rr = subprocess.run(["git", "ls-files", "--error-unmatch", str(target)],
                                cwd=str(ROOT), capture_output=True, text=True)
            if rr.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: {target} is git-tracked; stop.")

    df = pd.read_parquet(CLEAN)
    weekly = load_weekly()
    pos_tab = weekly.dropna(subset=["player_id", "position"]).copy()
    pid_pos = (pos_tab.assign(position=pos_tab["position"].astype(str).str.upper())
               .groupby("player_id")["position"].agg(lambda s: s.mode().iloc[0]).to_dict())
    luck = build_pbp_luck_features(pid_pos)
    hist, hist_cov = build_hist_panel(df, luck)
    f3, f3_cov_panel = build_f3_panel(df, luck)
    coverage = audit_f3_coverage()
    log(f"hist n={len(hist)} games={hist.gid.nunique()} seasons={hist_cov['seasons_band']}; "
        f"F3 panel n={len(f3)} games={f3_cov_panel['games']} et_dates={f3_cov_panel['et_dates']}")

    # ---------------- F1/F2 walk-forward
    log("F1/F2 expanding walk-forward model fits + clustered bootstrap ...")
    hist_results = []
    creative_results = []
    fold_preds = {}
    model_tuning = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_all = hist[hist["nfl_season"].isin(fold["train"])].copy()
        te_all = hist[hist["nfl_season"].isin(fold["test"])].copy()
        assert set(tr_all["gid"]).isdisjoint(set(te_all["gid"])), "gid overlap train/test"
        assert pd.to_datetime(tr_all["date"]).max() < pd.to_datetime(te_all["date"]).min(), \
            "date order"
        log(f"  {fname}: train={len(tr_all)} ({fold['train']}) test={len(te_all)} ({fold['test']})")
        fold_te_parts = []
        for panel in ["all", "WR", "TE"]:
            if panel == "all":
                variants = VARIANTS
                tr_p = tr_all
                te_p = te_all
            else:
                variants = ["FULL"]
                tr_p = tr_all[tr_all["position"] == panel].copy()
                te_p = te_all[te_all["position"] == panel].copy()
            for mkt in MARKETS:
                tr_m = tr_p[tr_p["market"] == mkt].copy()
                te_m = te_p[te_p["market"] == mkt].copy()
                if len(tr_m) < MIN_CELL_N or len(te_m) < MIN_CELL_N:
                    continue
                off_tr = logit(tr_m["fair"].to_numpy(float))
                off_te = logit(te_m["fair"].to_numpy(float))
                ytr = tr_m["y"].to_numpy(float)
                yte = te_m["y"].to_numpy(float)
                for v in variants:
                    feats_all = [c for c in VARIANT_FEATS[v]
                                 if c in tr_m.columns and c in te_m.columns]
                    feats = []
                    for c in feats_all:
                        vv = pd.to_numeric(tr_m[c], errors="coerce").to_numpy(float)
                        if np.isfinite(vv).sum() >= 20:
                            feats.append(c)
                    if not feats:
                        continue
                    Xtr = tr_m[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                    Xte = te_m[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                    p_te, ok, l2_sel, ll_va = fit_logit_offset_cv(
                        Xtr, ytr, off_tr, tr_m["date"].to_numpy(), Xte, off_te)
                    te_m[f"p_{v}"] = p_te
                    model_tuning[f"{fname}|{panel}|{mkt}|{v}"] = {
                        "l2_selected": l2_sel, "val_logloss": ll_va,
                        "n_features": len(feats), "fit_ok": int(ok)}
                    m = ((te_m["ask"] >= BAND[1]) & (te_m["ask"] <= BAND[2])).to_numpy()
                    n = int(m.sum())
                    if n < MIN_CELL_N:
                        hist_results.append({
                            "family": f"hist_score_{panel}",
                            "test_id": f"HIST|{panel}|{fname}|{mkt}|{v}|{BAND[0]}|brier",
                            "panel": panel, "fold": fname, "market": mkt, "variant": v,
                            "band": BAND[0], "metric": "brier", "n": n,
                            "status": "not_estimable_n_lt_50"})
                        continue
                    ys = yte[m]
                    pm = te_m[f"p_{v}"].to_numpy(float)[m]
                    pk = te_m["fair"].to_numpy(float)[m]
                    bg = cluster_boot_loss(ys, pm, pk, te_m["gid"].to_numpy()[m],
                                           B=B_BOOT, seed=next_seed())
                    bd = cluster_boot_loss(ys, pm, pk, te_m["date"].to_numpy()[m],
                                           B=B_BOOT, seed=next_seed())
                    for metric in ["brier", "logloss"]:
                        cg = (bg or {}).get(metric)
                        cd = (bd or {}).get(metric)
                        if cg is None or cd is None:
                            continue
                        delta = cg["point"]
                        p_cons = max(cg["p"], cd["p"])
                        rec = {
                            "family": f"hist_score_{panel}",
                            "test_id": f"HIST|{panel}|{fname}|{mkt}|{v}|{BAND[0]}|{metric}",
                            "panel": panel, "fold": fname, "market": mkt, "variant": v,
                            "band": BAND[0], "metric": metric, "n": n,
                            "n_games": int(pd.Series(te_m["gid"].to_numpy()[m].astype(str)).nunique()),
                            "n_gid": int(cg["n_clusters"]), "n_date": int(cd["n_clusters"]),
                            "delta": delta,
                            "ci_gid": cg["ci"], "p_gid": cg["p"],
                            "ci_date": cd["ci"], "p_date": cd["p"],
                            "p_cons": p_cons,
                            "pass_ci": bool(cg["ci"][1] < 0 and cd["ci"][1] < 0),
                        }
                        hist_results.append(rec)
                        TESTS.append(rec)
                if panel == "all":
                    te_m["fold"] = fname
                    fold_te_parts.append(te_m)
        fold_preds[fname] = pd.concat(fold_te_parts, ignore_index=True) if fold_te_parts else pd.DataFrame()

        # creative t2735u univariate WF tests
        tr_b = tr_all.copy()
        te_b = te_all.copy()
        for feat in CREATIVE_FEATS:
            if feat not in tr_b.columns or feat not in te_b.columns:
                continue
            tv = pd.to_numeric(tr_b[feat], errors="coerce").to_numpy(float)
            fin = np.isfinite(tv)
            if fin.sum() < 100:
                continue
            cut = float(np.nanmedian(tv[fin]))
            res_tr = tr_b["y"].to_numpy(float) - tr_b["fair"].to_numpy(float)
            hi_tr = (tv > cut) & fin
            lo_tr = (tv <= cut) & fin
            if hi_tr.sum() < 50 or lo_tr.sum() < 50:
                continue
            direction = 1.0 if (res_tr[hi_tr].mean() - res_tr[lo_tr].mean()) > 0 else -1.0
            ev = pd.to_numeric(te_b[feat], errors="coerce").to_numpy(float)
            fin_e = np.isfinite(ev)
            sel = (((ev > cut) if direction > 0 else (ev <= cut)) & fin_e)
            if sel.sum() < MIN_CELL_N:
                continue
            resid = (te_b["y"].to_numpy(float) - te_b["fair"].to_numpy(float))[sel]
            boot = cluster_boot_mean_resid(resid, te_b["gid"].to_numpy()[sel],
                                           B=B_BOOT, seed=next_seed())
            boot_d = cluster_boot_mean_resid(resid, te_b["date"].to_numpy()[sel],
                                             B=B_BOOT, seed=next_seed())
            if boot is None or boot_d is None:
                continue
            p_cons = max(boot["p_ge0"], boot_d["p_ge0"])
            crec = {
                "family": "creative_t2735u", "test_id": f"CRE|{fname}|{feat}",
                "fold": fname, "variant": "T2735U_UNIVARIATE", "band": BAND[0],
                "feature": feat, "metric": "mean_resid_selected",
                "direction": direction, "cut_train": cut,
                "n": int(sel.sum()),
                "n_games": int(pd.Series(te_b["gid"].to_numpy()[sel]).nunique()),
                "delta": boot["point"],
                "ci_gid": boot["ci"], "p_gid": boot["p_ge0"],
                "ci_date": boot_d["ci"], "p_date": boot_d["p_ge0"],
                "p_cons": p_cons,
                "pass_ci": bool(boot["ci"][0] > 0 and boot_d["ci"][0] > 0 and boot["point"] > 0),
            }
            creative_results.append(crec)
            TESTS.append(crec)

    # ---------------- F3 model (all 2023-2025 history)
    log("full-history model -> Dec-2026 week-16 real Kalshi ask panel ...")
    f3_price = {}
    f3_settled = {"n": int(f3["y"].notna().sum()) if len(f3) else 0}
    if len(f3):
        f3["p_model"] = np.nan
        for mkt in MARKETS:
            hm = hist[hist["market"] == mkt].copy()
            fm = f3[f3["market"] == mkt].copy()
            if len(hm) < MIN_CELL_N or len(fm) == 0:
                continue
            feats = [c for c in VARIANT_FEATS["FULL"]
                     if c in hm.columns and c in fm.columns]
            feats = [c for c in feats
                     if np.isfinite(pd.to_numeric(hm[c], errors="coerce").to_numpy(float)).sum() >= 20]
            Xh = hm[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            Xf = fm[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            yh = hm["y"].to_numpy(float)
            off_h = logit(hm["fair"].to_numpy(float))
            off_f = logit(np.clip(fm["ask"].to_numpy(float), 0.02, 0.98))
            p_f, _, l2_f3, ll_f3 = fit_logit_offset_cv(
                Xh, yh, off_h, hm["date"].to_numpy(), Xf, off_f)
            model_tuning[f"F3|{mkt}|FULL"] = {
                "l2_selected": l2_f3, "val_logloss": ll_f3, "n_features": len(feats)}
            f3.loc[fm.index, "p_model"] = p_f
        f3["fee_taker"] = kalshi_fee(f3["ask"].to_numpy(float), TAKER)
        f3["ev_post"] = f3["p_model"] - f3["ask"] - f3["fee_taker"]
        f3["edge"] = f3["p_model"] - f3["ask"]
        for mname in MARKETS + ["ALL"]:
            x = f3 if mname == "ALL" else f3[f3["market"] == mname]
            if len(x) == 0:
                continue
            evp = x[x["ev_post"] > 0]
            f3_price[mname] = {
                "n": int(len(x)), "games": int(x["gid"].nunique()),
                "et_dates": int(x["date"].nunique()),
                "mean_ask": float(x["ask"].mean()),
                "mean_model_p": float(np.nanmean(x["p_model"])),
                "mean_edge": float(np.nanmean(x["edge"])),
                "mean_ev_post_fee": float(np.nanmean(x["ev_post"])),
                "n_ev_positive": int(len(evp)),
                "n_games_ev_positive": int(evp["gid"].nunique()) if len(evp) else 0,
                "n_dates_ev_positive": int(evp["date"].nunique()) if len(evp) else 0,
            }
        settled = f3[pd.to_numeric(f3["actual"], errors="coerce").notna()].copy() if "actual" in f3 else f3.iloc[0:0]
        f3_settled = {"n": int(len(settled)),
                      "games": int(settled["gid"].nunique()) if len(settled) else 0,
                      "et_dates": int(settled["date"].nunique()) if len(settled) else 0}
        if len(settled) > 0:
            ys = (pd.to_numeric(settled["actual"], errors="coerce") > settled["line"]).astype(float).to_numpy()
            pa = np.clip(settled["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
            pm = np.clip(settled["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
            eps = 1e-9
            cost = settled["ask"].to_numpy(float) + settled["fee_taker"].to_numpy(float)
            f3_settled.update({
                "brier_model": float(np.mean((pm - ys) ** 2)),
                "brier_market_ask": float(np.mean((pa - ys) ** 2)),
                "log_loss_model": float(np.mean(-(ys * np.log(pm + eps) + (1 - ys) * np.log(1 - pm + eps)))),
                "log_loss_market_ask": float(np.mean(-(ys * np.log(pa + eps) + (1 - ys) * np.log(1 - pa + eps)))),
                "hit_rate": float(ys.mean()),
                "roi_post_fee_all_yes": float(np.mean((ys - cost) / np.maximum(cost, 1e-6))),
                "n_ev_positive": int((settled["ev_post"] > 0).sum()),
            })
    f3_taker_pass = False
    f3_taker_reason = (
        "Dec-2026 derived Kalshi NFL prop panel (5 ET dates, Dec 24-28) contains 0 settled "
        "outcomes (week-16 games not final in local weekly file); quote_time_log has 0 NFL "
        "player-prop legs and results.jsonl has 0 settled KXNFL rows, so the 15+ ET-date "
        "real-ask taker ROI gate is structurally untestable here")
    log(f"F3 pricing: {f3_price}; settled n={f3_settled.get('n')}")

    # ---------------- ATTD diagnostic
    attd_diag = run_attd_diagnostic(weekly, luck)

    # ---------------- maker diagnostic
    shadow_maker = run_shadow_maker()

    # ---------------- multiplicity
    log("applying BH/Holm multiplicity over all formal tests ...")
    pvals = np.array([t.get("p_cons") if t.get("p_cons") is not None else np.nan
                      for t in TESTS], dtype=float)
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for i, t in enumerate(TESTS):
        t["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        t["q_holm"] = float(q_holm[i]) if np.isfinite(q_holm[i]) else None
    n_bh_pass = int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05))
    n_holm_pass = int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05))

    hist_checks = {}
    for panel in ["all", "WR", "TE"]:
        for mkt in MARKETS:
            for v in VARIANTS:
                if panel != "all" and v != "FULL":
                    continue
                checks = {}
                all_pass = True
                any_cell = False
                for fname in ["F1", "F2"]:
                    for metric in ["brier", "logloss"]:
                        rec = next((t for t in hist_results
                                    if t.get("family") == f"hist_score_{panel}"
                                    and t.get("fold") == fname
                                    and t.get("market") == mkt
                                    and t.get("variant") == v
                                    and t.get("metric") == metric), None)
                        if rec is None or rec.get("n", 0) < MIN_CELL_N:
                            checks[f"{fname}_{metric}"] = {"pass": False, "reason": "not_estimable"}
                            all_pass = False
                            continue
                        any_cell = True
                        ok = bool(rec.get("pass_ci") and rec.get("q_bh") is not None
                                  and rec["q_bh"] <= 0.05 and rec["delta"] < 0)
                        checks[f"{fname}_{metric}"] = {
                            "n": rec["n"], "delta": rec["delta"],
                            "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                            "q_bh": rec["q_bh"], "pass": ok}
                        if not ok:
                            all_pass = False
                matched = bool(all_pass and any_cell)
                hist_checks[f"{panel}|{mkt}|{v}"] = {"matched": matched, "checks": checks}

    hist_score_pass = any(v["matched"] for v in hist_checks.values())
    maker_as_pass = False
    maker_roi_pass = False
    f3_roi_pass = bool(f3_taker_pass)
    edge = bool(hist_score_pass and (f3_roi_pass or maker_roi_pass))
    deployable_fix = bool(hist_score_pass or maker_as_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    log(f"verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} "
        f"hist_pass={hist_score_pass} tests={len(TESTS)} BH={n_bh_pass} Holm={n_holm_pass}")

    estimable = [t for t in hist_results if t.get("delta") is not None
                 and t.get("n", 0) >= MIN_CELL_N]
    best_hist = None
    for t in estimable:
        if best_hist is None or t["delta"] < best_hist["delta"]:
            best_hist = t
    best_by_var_band = {}
    for t in estimable:
        key = f"{t.get('panel')}|{t.get('market')}|{t.get('variant')}|{t.get('fold')}"
        if key not in best_by_var_band:
            best_by_var_band[key] = t

    # ---------------- frozen evaluator + blind recompute (F2 FULL primary)
    log("frozen_evaluator + blind_recompute on F2 FULL primary 35-70 OOS ...")
    te2 = fold_preds.get("F2", pd.DataFrame())
    frozen_sum = {"ok": False}
    blind_result = "NOT_RUN"
    if len(te2) and "p_FULL" in te2.columns:
        prim = te2.copy()
        prim["p_model"] = prim["p_FULL"]
        frozen_sum = run_frozen_eval(prim, "F2_FULL_PRIMARY_35_70")
        blind_result = frozen_sum.get("blind_result", "NOT_RUN")

    result = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": f"{STEM}.py",
        "bootstrap_B": B_BOOT,
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_only": True,
            "fs_parlay_legs_rows_used": 0,
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "f3_full_quote_time_log_results_gate": coverage["full_f3_coverage_gate"],
            "f3_nfl_prop_series_in_quote_time_log": coverage["quote_time_log"]["nfl_player_prop_legs"],
            "maker_claim_requires_fill_sim": True,
            "maker_fill_sim_run": True,
            "live_wiring": False,
            "band": [BAND[1], BAND[2]],
        },
        "coverage": {
            "historical": hist_cov,
            "f3_panel": f3_cov_panel,
            "f3_quote_time_log_results": coverage,
            "f3_nfl_player_prop_real_ask_limit": (
                "quote_time_log has KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL only (0 NFL player-prop "
                "legs); results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL receptions/"
                "rec-yards real Kalshi asks come from derived week-16 rows."),
            "history_range_note": (
                "Local prop odds/clean panel coverage is 2023-2025 (odds_hist NFL prop starts "
                "2023-09-08; clean parquet 2023-2025). No 2018-2022 prop market odds exist "
                "locally, so WF folds are F1 2023->2024 and F2 2023-24->2025."),
            "weekly_history": "weekly nflverse stats 2020-2026; PBP 2023-2026",
        },
        "features": {
            "variants": {k: v for k, v in VARIANT_FEATS.items()},
            "eb_luck_features": EB_FEATS,
            "mean_reversion_features": MR_FEATS,
            "pbp_level_features": PBP5_LEVEL,
            "interaction_features": INTER_LUCK,
            "creative_t2735u": CREATIVE_FEATS,
            "feature_source": (
                "PBP 2023-2026 pass plays (air_yards, complete_pass, yards_gained, "
                "yards_after_catch, yardline_100, pass_touchdown), strictly prior-5 "
                "player games; expected catch/YAC from prior-season depth-bin rates; "
                "empirical-Bayes shrink k=4 toward position-season prior mean."),
        },
        "hist_results": hist_results,
        "creative_t2735u_results": creative_results,
        "model_tuning": model_tuning,
        "f3_pricing_diagnostic": f3_price,
        "f3_settled_diagnostic": f3_settled,
        "f3_taker_pass": f3_taker_pass,
        "f3_taker_reason": f3_taker_reason,
        "attd_diagnostic": attd_diag,
        "shadow_maker": shadow_maker,
        "frozen_eval": frozen_sum,
        "frozen_eval_claim": {k: frozen_sum.get("metrics", {}).get(k) for k in
                              ["n", "brier_model", "brier_market", "brier_skill_vs_market",
                               "log_loss", "log_loss_market", "roi_post_fee", "roi_pre_fee",
                               "hit_rate", "ece_10bin"]
                              if frozen_sum.get("metrics", {}).get(k) is not None},
        "blind_recompute": {"result": blind_result,
                            "n_recomputed": frozen_sum.get("blind_n_recomputed")},
        "multiplicity": {
            "n_formal_tests": len(TESTS),
            "n_bh_q_le_05": n_bh_pass,
            "n_holm_q_le_05": n_holm_pass,
            "families": {f: int(sum(1 for t in TESTS if t.get("family") == f))
                         for f in sorted(set(t.get("family") for t in TESTS))},
        },
        "gates": {
            "hist_score_pass": hist_score_pass,
            "hist_checks": hist_checks,
            "f3_roi_pass": f3_roi_pass,
            "maker_roi_pass": maker_roi_pass,
            "maker_as_pass": maker_as_pass,
            "EDGE": edge,
            "DEPLOYABLE_FIX": deployable_fix,
            "best_hist_cell": best_hist,
        },
        "verdict": verdict,
    }

    L = []
    A = L.append
    A("# FBQ-580: NFL Hidden Box-Score Luck (Unrealized Air-Yards, Drop/Catch-Rate Over-Expected Regression, RZ-TD Conversion Luck) on WR/TE Receiving Yards & Receptions")
    A("")
    A(f"Generated: {result['generated_utc']} (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.")
    A("")
    A("## Bottom line")
    A(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}).")
    A(f"- F1/F2 OOS beat B1_market_close pass: {hist_score_pass}. F3 real-ask taker ROI pass: {f3_roi_pass}. "
      f"Maker ROI pass: {maker_roi_pass}; maker |Delta_AS| pass: {maker_as_pass}.")
    A(f"- Formal tests={len(TESTS)} (BH q<=0.05: {n_bh_pass}; Holm q<=0.05: {n_holm_pass}); "
      f"B={B_BOOT} game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.")
    A("")
    A("## 1. Data, fixed split, and guardrails")
    A(f"- Historical panel: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, "
      f"markets=player_receptions + player_reception_yds, WR/TE, real-vig book rows 2023-2025. "
      f"Rows loaded={hist_cov['rows_loaded']:,}; after real-vig/spread filter={hist_cov['rows_after_realvig_spread_filter']:,}; "
      f"in 35-70c band={hist_cov['rows_band_35_70']:,}; games={hist_cov['games_band']}; "
      f"dates={hist_cov['dates_band']}; players={hist_cov['players_band']}.")
    A(f"- Historical band by market: {hist_cov['by_market_band']}; by position: {hist_cov['by_position_band']}; "
      f"seasons: {hist_cov['seasons_band']}.")
    A("- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; "
      "spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0; DNP excluded.")
    A("- Expanding walk-forward: F1 train 2023->test 2024; F2 train 2023-24->test 2025; zero gid overlap; "
      "strict chronological date order asserted. Local prop odds only cover 2023-2025; no 2018-2022 NFL prop "
      "market prices exist locally.")
    A(f"- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): "
      f"quote_time_log rows={coverage['quote_time_log']['rows']:,}, unique legs={coverage['quote_time_log']['unique_legs']:,}, "
      f"ET dates={coverage['quote_time_log']['et_dates']} ({coverage['quote_time_log']['date_min']}..{coverage['quote_time_log']['date_max']}); "
      f"results.jsonl settled binary={coverage['results_jsonl']['n_settled_binary']:,}; "
      f"Nov 28-29 excluded rows={coverage['quote_time_log']['nov28_29_rows']}; full coverage gate={coverage['full_f3_coverage_gate']}.")
    A(f"- NFL prop limitation: quote_time_log has {coverage['quote_time_log']['nfl_player_prop_legs']} NFL player-prop legs "
      f"(series: {coverage['quote_time_log']['nfl_series_breakdown']}); results.jsonl has "
      f"{coverage['results_jsonl']['kxnfl_settled_rows']} settled KXNFL rows. Dec-2026 NFL prop real Kalshi asks are "
      f"taken from derived 2026 week-16 rows ({f3_cov_panel['games']} games, {f3_cov_panel['et_dates']} ET dates, "
      f"{f3_cov_panel['rows_band_35_70']} rows in 35-70c band after spread<=0.05, settled rows={f3_cov_panel['settled_rows']}).")
    A("")
    A("## 2. Causal hidden box-score luck features (t2735u)")
    A("- Unrealized air-yards: PBP air_yards summed minus receiving yards on pass targets, per game and per target, "
      "empirical-Bayes shrunk (k=4) toward position-season prior mean; ratio over rec yards.")
    A("- Catch-rate over expected: complete_pass minus prior-season depth-bin expected completion rate per target, "
      "shrunk; recent-3 minus prior-8 difference captures mean reversion.")
    A("- YAC over expected and receiving-yards over expected per target from prior-season depth-bin YAC rates.")
    A("- RZ-target-to-TD luck: red-zone (yardline_100<=20) targets, TD over expected RZ TD rate, RZ TD residual per RZ target, "
      "shrunk; RZ target share.")
    A("- All PBP windows are strictly prior-5 player games (shift 1, chronological by season/week/game). "
      f"Variants: {', '.join(VARIANTS)} anchored on logit(B1_market_close) with train-only chronological L2 selection.")
    A("")
    A("## 3. F1/F2 OOS vs B1_market_close (real-vig consensus_main)")
    A("| panel | market | fold | variant | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |")
    A("|---|---|---|---|---|---:|---:|---|---|---:|---|")
    for key in sorted(best_by_var_band.keys()):
        t = best_by_var_band[key]
        A(f"| {t.get('panel')} | {t['market']} | {t['fold']} | {t['variant']} | {t['metric']} | {t['n']} | "
          f"{fmt(t['delta'],5)} | [{fmt(t['ci_gid'][0],5)}, {fmt(t['ci_gid'][1],5)}] | "
          f"[{fmt(t['ci_date'][0],5)}, {fmt(t['ci_date'][1],5)}] | {fmt(t.get('q_bh'),3)} | {t.get('pass_ci')} |")
    A("")
    A(f"- Best estimable hist cell: {best_hist.get('test_id') if best_hist else '-'} "
      f"n={best_hist.get('n') if best_hist else '-'} "
      f"delta={fmt(best_hist.get('delta') if best_hist else None,5)} "
      f"q_BH={fmt(best_hist.get('q_bh') if best_hist else None,3)}.")
    A(f"- Creative t2735u univariate WF cells: {len(creative_results)}; "
      f"BH q<=0.05 among all formal tests={n_bh_pass}, Holm={n_holm_pass}.")
    A("")
    A("## 4. F3 Dec-2026 real Kalshi ask diagnostics + ATTD diagnostic")
    for bname, v in f3_price.items():
        A(f"- Band 35-70c ({bname}): n={v['n']} games={v['games']} ET dates={v['et_dates']} "
          f"mean_ask={fmt(v['mean_ask'],4)} mean_model_p={fmt(v['mean_model_p'],4)} "
          f"mean_edge={fmt(v['mean_edge'],4)} mean_ev_post_fee={fmt(v['mean_ev_post_fee'],4)} "
          f"ev_positive_rows={v['n_ev_positive']} games={v['n_games_ev_positive']} dates={v['n_dates_ev_positive']}.")
    A(f"- F3 real-ask taker ROI gate on 15+ ET dates: pass={f3_roi_pass} ({f3_taker_reason}).")
    if attd_diag.get("folds"):
        for fn, fv in attd_diag["folds"].items():
            A(f"- ATTD calibration diagnostic ({fn}, no market prices, not gate-eligible): n_test={fv['n_test']}, "
              f"hit={fmt(fv['hit_rate'],4)}, base={fmt(fv['base_rate'],4)}, "
              f"Brier model={fmt(fv['brier_model'],5)} vs base={fmt(fv['brier_base'],5)} (skill={fmt(fv['brier_skill_vs_base'],5)}), "
              f"log-loss model={fmt(fv['log_loss_model'],5)} vs base={fmt(fv['log_loss_base'],5)} (skill={fmt(fv['log_loss_skill_vs_base'],5)}).")
    else:
        A(f"- ATTD diagnostic: {attd_diag.get('status', attd_diag.get('note'))}")
    A("- ATTD market prices do not exist in local allowed inputs: clean parquet and odds_hist NFL props are only "
      "receptions/receiving yards/rush yards; quote_time_log NFL series are only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL; "
      "results.jsonl has 0 KXNFL rows. ATTD is calibration diagnostic only, never a B1_market_close claim.")
    A("")
    A("## 5. Maker fill-conditional simulation (CoS-064 Guardrail 3)")
    A(f"- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: ok={shadow_maker.get('ok')}, "
      f"shadow rows={shadow_maker.get('shadow_rows')}, ET dates={shadow_maker.get('shadow_dates')} (<15 => diagnostic only), "
      f"sports={shadow_maker.get('shadow_sports')}, NFL rows={shadow_maker.get('shadow_nfl_rows')} => no maker claim made.")
    A(f"- Diagnostic cells: {json.dumps(shadow_maker.get('cells_diagnostic', {}))}")
    A("")
    A("## 6. Frozen evaluator & blind recompute (F2 FULL primary 35-70c OOS)")
    fm = frozen_sum.get("metrics", {})
    A(f"- frozen_evaluator: n={fm.get('n')}, brier_model={fmt(fm.get('brier_model'),5)}, "
      f"brier_market={fmt(fm.get('brier_market'),5)}, brier_skill_vs_market={fmt(fm.get('brier_skill_vs_market'),5)}, "
      f"log_loss={fmt(fm.get('log_loss'),5)}, ece_10bin={fmt(fm.get('ece_10bin'),5)}, "
      f"roi_post_fee={fmt(fm.get('roi_post_fee'),5)}.")
    A(f"- blind_recompute result={blind_result} (n_recomputed={frozen_sum.get('blind_n_recomputed', '-')}); "
      f"temp prediction dumps deleted.")
    A("")
    A("## 7. Why it missed / Next hypothesis")
    if verdict == "NO EDGE":
        A("- Why it missed: the real-vig closing/consensus_main line already prices air-yards volume, catch-rate "
          "and RZ usage; empirical-Bayes shrunk hidden-luck residuals did not deliver a clustered out-of-sample "
          "Brier/log-loss improvement that survives BH q<=0.05 on both F1 and F2. The Dec-2026 NFL prop real-ask "
          "panel has only 5 ET dates and 0 settled outcomes, and no ATTD market prices exist, so F3 ROI gates are "
          "structurally untestable here.")
        A("- Next hypothesis: test hidden-luck residuals only on settled multi-date real Kalshi NFL prop asks once "
          "15+ ET dates accumulate, and compare alternative prop ladders or ATTD once real ATTD asks exist.")
    else:
        A("- The winning cells and their exact CIs/q-values are in the JSON; replicate on new dates before live use.")
    A("")
    A("## Guardrails & artifacts")
    A("- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.")
    A("- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, "
      "spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; temp prediction dumps deleted.")
    md_text = "\n".join(L).rstrip() + "\n"

    write_json(OUT_JSON, result)
    OUT_MD.write_text(md_text, encoding="utf-8")
    log("running verify_study_evidence.py ...")
    vr = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--json"],
                        capture_output=True, text=True)
    try:
        vj = json.loads(vr.stdout)
    except Exception:
        vj = {"result": "UNPARSED", "stdout": vr.stdout[-500:], "stderr": vr.stderr[-500:]}
    log(f"verify rc={vr.returncode} result={vj.get('result')} fails={vj.get('failures')}")

    if vr.returncode == 0 and blind_result == "PROMOTE_OK":
        lines = [
            "## FBQ-580 verified summary (2026-12-25)",
            f"1. **FBQ-580 NFL hidden box-score luck (unrealized air-yards, catch-rate-over-expected mean reversion, RZ-TD conversion regression) WR/TE rec-yds + receptions vs B1_market_close: verdict={verdict}** "
            f"(EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(TESTS)}, BH q<=0.05={n_bh_pass}, Holm q<=0.05={n_holm_pass}; "
            f"B={B_BOOT} gid/ET-date cluster bootstrap; F3 full quote_time_log+results coverage gate={coverage['full_f3_coverage_gate']}).",
            f"2. **Coverage/guardrails:** historical real-vig book 2023-2025 WR/TE rec+rec-yds rows={hist_cov['rows_after_realvig_spread_filter']:,} "
            f"(35-70c band={hist_cov['rows_band_35_70']:,}, games={hist_cov['games_band']}), F1 2023->2024 and F2 2023-24->2025 zero gid overlap; "
            f"translated_main_fair used=0; ET slate_date joins, Nov 28-29 excluded; quote_time_log legs={coverage['quote_time_log']['unique_legs']:,} over "
            f"{coverage['quote_time_log']['et_dates']} ET dates, results.jsonl settled={coverage['results_jsonl']['n_settled_binary']:,}; "
            f"quote_time_log NFL player-prop legs={coverage['quote_time_log']['nfl_player_prop_legs']}, settled KXNFL rows={coverage['results_jsonl']['kxnfl_settled_rows']}.",
            f"3. **F1/F2 OOS vs B1_market_close:** hist_score_pass={hist_score_pass}; best cell={best_hist.get('test_id') if best_hist else '-'} "
            f"n={best_hist.get('n') if best_hist else '-'} delta={fmt(best_hist.get('delta') if best_hist else None,5)} "
            f"q_BH={fmt(best_hist.get('q_bh') if best_hist else None,3)}; causal PBP hidden-luck features={len(CREATIVE_FEATS)} with {len(creative_results)} WF univariate cells.",
            f"4. **F3 Dec-2026 real Kalshi asks / ATTD / maker:** derived week-16 panel rows={f3_cov_panel['rows_band_35_70']} / {f3_cov_panel['games']} games / "
            f"{f3_cov_panel['et_dates']} ET dates (settled={f3_cov_panel['settled_rows']}); f3_roi_pass={f3_roi_pass}; "
            f"ATTD market prices absent locally (diagnostic only); shadow maker ok={shadow_maker.get('ok')} ET dates={shadow_maker.get('shadow_dates')} (<15) "
            f"NFL rows={shadow_maker.get('shadow_nfl_rows')} => no maker claim.",
            f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator+blind_recompute={blind_result} "
            f"(n={frozen_sum.get('metrics', {}).get('n')}) with temp prediction dumps deleted; read-only derived parquet/csv only (zero SQLite opened); "
            f"no live wiring/API/secrets/bets/git commit/push.",
        ]
        text = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        pat = re.compile(r"\n?## FBQ-580 verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
        text = pat.sub("", text).rstrip() + "\n"
        tmp = str(MASTER) + ".fbq580.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text + "\n" + "\n".join(lines) + "\n")
        os.replace(tmp, MASTER)
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS append skipped (verify or blind_recompute did not pass)")

    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("done")


if __name__ == "__main__":
    main()
