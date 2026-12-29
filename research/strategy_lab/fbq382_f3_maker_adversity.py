#!/usr/bin/env python3
"""FBQ-382 Full-Dec-2026 F3 Audit & Multi-Snapshot Resting-Bid Maker Fill Adversity.

Preregistered spec: research/strategy_lab/fbq382_f3_maker_adversity_spec.md
Read-only offline research; 0 live wiring; strictly no live DBs touched.
"""
from __future__ import annotations

import gc
import glob
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
import time
import warnings
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import expit
import lightgbm as lgb
from catboost import CatBoostClassifier, Pool
import torch
import torch.nn as nn
import torch.nn.functional as F

warnings.filterwarnings("ignore")

REPO = Path("/workspace/master-betting")
FB_DIR = REPO / "research/freebuff_runs"
SL_DIR = REPO / "research/strategy_lab"
if str(FB_DIR) not in sys.path:
    sys.path.insert(0, str(FB_DIR))

import fbq363_trackA_coach_stint_blowout_mixture as f363
import fbq382_market_anchored_residual_coach_blowout_mixture_4ml_families as f382
import fbq356_tabular_resnet_residual_market_logit_kelly_asymmetric_loss as f356

SPEC_PATH = SL_DIR / "fbq382_f3_maker_adversity_spec.md"
OUT_JSON = SL_DIR / "fbq382_f3_maker_adversity.json"
OUT_MD = SL_DIR / "fbq382_f3_maker_adversity.md"

SHADOW_DB = REPO / "research/line_movement/shadow_logger/shadow_quotes.db"
QTL_DIR = REPO / "research/model_continuous/quote_time_log/log"
RESULTS_JSONL = REPO / "research/forward_tracker/results.jsonl"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"

ET = ZoneInfo("America/New_York")
SEED = 20261223
B_BOOT = 2000
SPREAD_MAX = 0.05
T0 = time.time()

SERIES_TO_STAT = {
    "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
    "KXNBAREB": "reb", "KXNBAREBPROT": "reb",
    "KXNBAAST": "ast", "KXNBAASTPROT": "ast",
    "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm",
    "KXNHLPTS": "pts",
}
NBA_SERIES = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"}
PROP_SERIES = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"}
STAT_TO_MARKET = {
    ("NBA", "pts"): "points", ("NBA", "reb"): "rebounds",
    ("NBA", "ast"): "assists", ("NBA", "tpm"): "threes",
    ("NHL", "pts"): "points",
}


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def fee_taker_exact(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 0.0, 1.0)
    return 0.07 * p * (1.0 - p)


def fee_taker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(fee_taker_exact(p) * 100.0 - 1e-12) / 100.0


def fee_maker_exact(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 0.0, 1.0)
    return 0.0175 * p * (1.0 - p)


def fee_maker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(fee_maker_exact(p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals: list[float]) -> list[float]:
    n = len(pvals)
    if n == 0:
        return []
    arr = np.array([1.0 if (p is None or not np.isfinite(p)) else float(p) for p in pvals], dtype=float)
    order = np.argsort(arr)
    ranked = arr[order]
    q = np.empty(n, dtype=float)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        val = min(prev, ranked[i] * n / (i + 1))
        q[i] = val
        prev = val
    out = np.empty(n, dtype=float)
    out[order] = np.clip(q, 0.0, 1.0)
    return [float(x) for x in out]


def holm_adjust(pvals: list[float]) -> list[float]:
    n = len(pvals)
    if n == 0:
        return []
    arr = np.array([1.0 if (p is None or not np.isfinite(p)) else float(p) for p in pvals], dtype=float)
    order = np.argsort(arr)
    ranked = arr[order]
    h = np.empty(n, dtype=float)
    prev = 0.0
    for i in range(n):
        val = max(prev, ranked[i] * (n - i))
        h[i] = min(1.0, val)
        prev = h[i]
    out = np.empty(n, dtype=float)
    out[order] = np.clip(h, 0.0, 1.0)
    return [float(x) for x in out]


def cluster_boot_ratio(num: np.ndarray, den: np.ndarray, clusters: np.ndarray,
                       direction: str = "gt0", B: int = B_BOOT, seed: int = SEED) -> dict:
    """Cluster bootstrap for ratio sum(num)/sum(den)."""
    n = len(num)
    if n == 0 or float(np.sum(den)) <= 0:
        return {"est": None, "ci95": [None, None], "p_raw": 1.0, "n": int(n), "n_clusters": 0}
    est = float(np.sum(num) / np.sum(den))
    uniq, inv = np.unique(clusters.astype(str), return_inverse=True)
    k = len(uniq)
    c_num = np.bincount(inv, weights=num, minlength=k)
    c_den = np.bincount(inv, weights=den, minlength=k)
    if k < 2:
        p_raw = 1.0 if ((direction == "gt0" and est <= 0) or (direction == "lt0" and est >= 0)) else 1.0 / (B + 1)
        return {"est": est, "ci95": [est, est], "p_raw": float(p_raw), "n": int(n), "n_clusters": int(k)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    b_num = c_num[idx].sum(axis=1)
    b_den = c_den[idx].sum(axis=1)
    valid = b_den > 1e-12
    draws = np.where(valid, b_num / np.where(valid, b_den, 1.0), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"est": est, "ci95": [None, None], "p_raw": 1.0, "n": int(n), "n_clusters": int(k)}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p_raw = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    else:
        p_raw = float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))
    return {"est": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw, "n": int(n), "n_clusters": int(k)}


def cluster_boot_delta_as(y: np.ndarray, filled: np.ndarray, clusters: np.ndarray,
                          B: int = B_BOOT, seed: int = SEED) -> dict:
    """Cluster bootstrap for Delta_AS = E[y | filled] - E[y | all] (one-sided < 0)."""
    n_all = len(y)
    n_fill = int(np.sum(filled))
    if n_all == 0 or n_fill == 0:
        return {"est": None, "ci95": [None, None], "p_raw": 1.0, "n_all": int(n_all), "n_filled": int(n_fill), "n_clusters": 0}
    est = float(np.mean(y[filled]) - np.mean(y))
    uniq, inv = np.unique(clusters.astype(str), return_inverse=True)
    k = len(uniq)
    c_y_all = np.bincount(inv, weights=y, minlength=k)
    c_n_all = np.bincount(inv, minlength=k).astype(float)
    c_y_f = np.bincount(inv, weights=y * filled, minlength=k)
    c_n_f = np.bincount(inv, weights=filled.astype(float), minlength=k)
    if k < 2:
        p_raw = 1.0 if est >= 0 else 1.0 / (B + 1)
        return {"est": est, "ci95": [est, est], "p_raw": float(p_raw), "n_all": int(n_all), "n_filled": int(n_fill), "n_clusters": int(k)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    ba_y = c_y_all[idx].sum(axis=1)
    ba_n = c_n_all[idx].sum(axis=1)
    bf_y = c_y_f[idx].sum(axis=1)
    bf_n = c_n_f[idx].sum(axis=1)
    valid = (ba_n > 0) & (bf_n > 0)
    draws = np.where(valid, bf_y / np.where(valid, bf_n, 1.0) - ba_y / np.where(valid, ba_n, 1.0), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"est": est, "ci95": [None, None], "p_raw": 1.0, "n_all": int(n_all), "n_filled": int(n_fill), "n_clusters": int(k)}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_raw = float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))
    return {"est": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw, "n_all": int(n_all), "n_filled": int(n_fill), "n_clusters": int(k)}


def load_results() -> dict[str, str]:
    res = {}
    with open(RESULTS_JSONL) as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            t = r.get("ticker")
            if t:
                res[t] = str(r.get("result", "")).lower()
    return res


def parse_player_from_title(title: str) -> str:
    s = str(title or "")
    if "|" in s:
        s = s.split("|")[0]
    if ":" in s:
        return s.split(":")[0].strip()
    return s.strip()


def parse_line_from_title_or_strike(title: str, strike) -> float | None:
    if strike is not None and str(strike).strip() != "":
        try:
            v = float(strike)
            return v - 0.5 if abs(v - round(v)) < 1e-6 else v
        except Exception:
            pass
    m = re.search(r":\s*(\d+(?:\.\d+)?)\+", str(title or ""))
    if m:
        v = float(m.group(1))
        return v - 0.5 if abs(v - round(v)) < 1e-6 else v
    return None


def parse_event_game_key(event_ticker: str) -> str:
    s = str(event_ticker or "")
    return s.split("-", 1)[1] if "-" in s else s


# ---------------------------------------------------------------------------
# 1. Fit zero-refit FBQ-382, FBQ-356, and SLQ-024 historical parameters/models
# ---------------------------------------------------------------------------
def train_fbq382_and_priors():
    log("Loading structural inputs & fitting FBQ-382 zero-refit models (lean RAM mode)...")
    base, pf, tg = f363.load_structural_inputs()
    params_all = f363.fit_structure(["2023-24", "2024-25", "2025-26"], base, pf, tg)

    # Compute SLQ-024 causal 3PM-share tercile cutoff strictly on 2023-24..2025-26
    pf_s = pf[pf["season"].isin(["2023-24", "2024-25", "2025-26"])].sort_values(["pid", "date", "gid"]).copy()
    pf_s["c_pts"] = pf_s.groupby("pid")["pts"].cumsum() - pf_s["pts"]
    pf_s["c_tpm"] = pf_s.groupby("pid")["tpm"].cumsum() - pf_s["tpm"]
    pf_s["c_n"] = pf_s.groupby("pid").cumcount()
    valid_sh = pf_s[pf_s["c_n"] >= 5]
    share = 3.0 * valid_sh["c_tpm"] / valid_sh["c_pts"].clip(lower=1.0)
    t3_cut = float(np.quantile(share.dropna().to_numpy(float), 2.0 / 3.0))
    log(f"SLQ-024 historical T3_high 3PM-share cutoff (66.7th pct): {t3_cut:.4f}")
    del pf_s, valid_sh

    # Build 2026-27 box & causal prior tables (ET dates)
    box, box_team, name_to_pid = f363.parse_box_all()
    prior_table, _, _ = f363.build_f3_prior_table(pf, box, box_team, tg, base)
    prior_table = f382.add_stat_priors(prior_table)
    team_prior_table = f363.build_f3_team_prior(tg, box_team)

    # Prepare lean lookup tables from base/pf/tg
    pf = f382.add_stat_priors(pf)
    base_k = base[["gid", "player", "stat", "pid", "team", "spread_proxy_home"]].copy()
    base_k["gid"] = base_k["gid"].astype(str)
    base_k["pid"] = base_k["pid"].astype(str)
    base_k["name_norm"] = base_k["player"].map(f363.norm_name)
    base_map = base_k.drop_duplicates(["gid", "name_norm", "stat"]).rename(columns={"stat": "market"})[
        ["gid", "name_norm", "market", "pid", "team", "spread_proxy_home"]]
    del base, base_k

    prior_cols = [
        "gid", "pid", "prior_n", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
        "prior_min_normal_mean", "prior_normal_count", "prior_sum_min",
    ] + [f"prior_sum_{s}" for s in f382.STATS] + [f"prior_rate_{s}" for s in f382.STATS]       + [f"prior_stat_mean_{s}" for s in f382.STATS] + [f"prior_stat_sd_{s}" for s in f382.STATS]
    pcol = pf[prior_cols].drop_duplicates(["gid", "pid"]).copy()
    pcol["gid"] = pcol["gid"].astype(str); pcol["pid"] = pcol["pid"].astype(str)
    del pf

    tcol = tg[["gid", "team", "prior_ot_rate", "prior_blow_rate", "prior_starter_min",
               "prior_rating", "team_prior_n"]].drop_duplicates(["gid", "team"]).copy()
    tcol["gid"] = tcol["gid"].astype(str)
    del tg
    gc.collect()

    # Load ONLY NBA rows from fs_parlay_legs.parquet and subsample BEFORE wide merges!
    raw = pd.read_parquet(
        FB_DIR / "fs_parlay_legs.parquet",
        columns=["leg_id", "sport", "season", "date", "gid", "entity",
                 "market", "side", "line", "alt_dist", "ask", "fair", "hit", "f_mean", "f_sd"],
        filters=[("sport", "==", "NBA")],
    )
    raw["date"] = raw["date"].astype(str).str[:10]
    raw["gid"] = raw["gid"].astype(str)
    raw = raw[raw["season"].isin(["2023-24", "2024-25", "2025-26"]) & raw["hit"].isin([0, 1]) &
              raw["fair"].between(0.005, 0.995) & raw["ask"].between(0.01, 0.995) &
              (~raw["date"].str.slice(5, 10).isin(f382.BAD_MMDD)) &
              raw["market"].astype(str).isin(f382.STATS)].copy()
    raw["name_norm"] = raw["entity"].map(f363.norm_name)
    raw = raw.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    d = raw.merge(base_map, on=["gid", "name_norm", "market"], how="left", sort=False)
    del raw, base_map
    d = d[d["pid"].notna() & np.isfinite(pd.to_numeric(d["line"], errors="coerce")) &
          np.isfinite(pd.to_numeric(d["spread_proxy_home"], errors="coerce"))].reset_index(drop=True)

    # Subsample 92k rows BEFORE merging pcol/tcol & structural features (8x less RAM!)
    i_fit, i_val, i_cal, _ = f382.make_train_splits(d, f382.SEED + 9000)
    n_fit, n_val, n_cal = len(i_fit), len(i_val), len(i_cal)
    d_sub = pd.concat([d.iloc[i_fit], d.iloc[i_val], d.iloc[i_cal]], ignore_index=True)
    del d
    gc.collect()

    d_sub["stat"] = d_sub["market"].astype(str)
    d_sub = d_sub.merge(pcol, on=["gid", "pid"], how="left", sort=False)
    d_sub = d_sub.merge(tcol, on=["gid", "team"], how="left", sort=False)
    del pcol, tcol
    pmean = np.full(len(d_sub), np.nan, dtype=float)
    psd = np.full(len(d_sub), np.nan, dtype=float)
    for s in f382.STATS:
        m = (d_sub["market"].astype(str).to_numpy() == s)
        if m.any():
            pmean[m] = d_sub.loc[m, f"prior_stat_mean_{s}"].to_numpy(float)
            psd[m] = d_sub.loc[m, f"prior_stat_sd_{s}"].to_numpy(float)
    fmean = pd.to_numeric(d_sub["f_mean"], errors="coerce").to_numpy(float)
    fsd = pd.to_numeric(d_sub["f_sd"], errors="coerce").to_numpy(float)
    d_sub["prior_stat_mean"] = np.where(np.isfinite(pmean), pmean, fmean)
    d_sub["prior_stat_sd"] = np.where(np.isfinite(psd) & (psd > 1e-6), psd, np.where(np.isfinite(fsd) & (fsd > 1e-6), fsd, 1.0))
    d_sub["side_yes"] = (d_sub["side"].astype(str).to_numpy() == "YES").astype(int)
    d_sub["y"] = d_sub["hit"].astype(int)
    d_sub["line"] = pd.to_numeric(d_sub["line"], errors="coerce").astype(float)
    d_sub["spread_proxy_home"] = pd.to_numeric(d_sub["spread_proxy_home"], errors="coerce").astype(float)
    d_sub["abs_spread"] = d_sub["spread_proxy_home"].abs()
    hist_feats = f382.add_structural_features(d_sub, params_all)
    del d_sub
    gc.collect()
    Xtr = f382.feature_matrix(hist_feats)
    ytr = hist_feats["y"].to_numpy(float)
    off_tr = f382.logit(hist_feats["fair"].to_numpy(float))
    ask_tr = np.clip(hist_feats["ask"].to_numpy(float), 0.01, 0.995)
    c_tr = ask_tr + f382.fee_taker(ask_tr)
    anchor_tr = np.clip(hist_feats["fair"].to_numpy(float), 1e-6, 1.0 - 1e-6)
    del hist_feats
    gc.collect()

    s1, s2 = n_fit, n_fit + n_val
    Xfit, yfit, off_fit, c_fit = Xtr[:s1], ytr[:s1], off_tr[:s1], c_tr[:s1]
    Xval, yval, off_val, c_val = Xtr[s1:s2], ytr[s1:s2], off_tr[s1:s2], c_tr[s1:s2]
    Xcal, ycal, off_cal = Xtr[s2:], ytr[s2:], off_tr[s2:]
    ask_fit, ask_val, anchor_fit, anchor_val = ask_tr[:s1], ask_tr[s1:s2], anchor_tr[:s1], anchor_tr[s1:s2]

    cb_model, _ = f382.fit_model(
        "catboost_oblivious", "bce", Xfit, yfit, off_fit, c_fit, Xval, yval, off_val, c_val,
        ask_fit, anchor_fit, ask_val, anchor_val, f382.stable_seed("F3_catboost_oblivious|bce", 9000))
    log_model, _ = f382.fit_model(
        "logistic_l2", "asym_ev", Xfit, yfit, off_fit, c_fit, Xval, yval, off_val, c_val,
        ask_fit, anchor_fit, ask_val, anchor_val, f382.stable_seed("F3_logistic_l2|asym_ev", 9000))
    p_cal_log = f382.predict_model("logistic_l2", log_model, Xcal, off_cal)
    cals_log = f382.fit_calibrators(p_cal_log, ycal)

    bundle = {
        "params_all": params_all,
        "cb_model": cb_model, "log_model": log_model, "cals_log": cals_log,
        "box": box, "box_team": box_team,
        "prior_table": prior_table, "team_prior_table": team_prior_table,
        "t3_cut": t3_cut,
    }
    del Xtr
    gc.collect()
    log("FBQ-382 zero-refit models ready.")
    return bundle


def attach_fbq382_features_and_score(df: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    """Attach strictly causal priors + structural features and score FBQ-382 & SLQ-024 T3."""
    if len(df) == 0:
        return df.copy()
    d = df.copy()
    d["date"] = d["date"].astype(str).str[:10]
    d["name_norm"] = d["player"].map(f363.norm_name)

    # Match box row for team/opp/home & DNP cross-check (NBA only)
    box = bundle["box"]
    box_attach = box[["date", "name_norm", "gid", "pid", "team", "opp", "home", "dnp", "min"]].copy()
    box_attach["date"] = box_attach["date"].astype(str).str[:10]
    box_attach = box_attach.drop_duplicates(["date", "name_norm"])
    d = d.merge(box_attach, on=["date", "name_norm"], how="left", suffixes=("", "_box"))
    if "gid_box" in d.columns:
        d["gid"] = d["gid_box"].fillna(d["gid"]).astype(str)
    if "pid_box" in d.columns:
        d["pid"] = d["pid_box"].fillna("u:" + d["name_norm"]).astype(str)
    if "team_box" in d.columns:
        d["team"] = d["team_box"].fillna(d.get("team", "")).astype(str)

    # Player causal priors: exact (date, name_norm) if in box, else latest prior strictly < date!
    pt = bundle["prior_table"]
    pcols = [
        "date", "name_norm", "prior_n", "prior_min_mean", "prior_min_sd",
        "prior_starter_rate", "prior_min_normal_mean", "prior_normal_count",
        "prior_sum_min",
    ] + [f"prior_sum_{s}" for s in f382.STATS] + [f"prior_rate_{s}" for s in f382.STATS]       + [f"prior_stat_mean_{s}" for s in f382.STATS] + [f"prior_stat_sd_{s}" for s in f382.STATS]
    pk = pt[pcols].copy()
    pk["date"] = pk["date"].astype(str).str[:10]
    pk = pk.drop_duplicates(["date", "name_norm"])
    d = d.merge(pk, on=["date", "name_norm"], how="left", sort=False)

    # Team causal priors
    tpt = bundle["team_prior_table"]
    tk = tpt[["date", "team", "prior_ot_rate", "prior_blow_rate", "prior_starter_min",
              "prior_rating", "team_prior_n", "margin", "periods"]].copy()
    tk["date"] = tk["date"].astype(str).str[:10]
    tk = tk.drop_duplicates(["date", "team"])
    d = d.merge(tk, on=["date", "team"], how="left", sort=False)

    to = tpt[["date", "team", "prior_rating"]].copy()
    to["date"] = to["date"].astype(str).str[:10]
    to = to.drop_duplicates(["date", "team"]).rename(columns={"team": "opp", "prior_rating": "opp_prior_rating"})
    d = d.merge(to, on=["date", "opp"], how="left", sort=False)

    home = pd.to_numeric(d.get("home", 0), errors="coerce").fillna(0).to_numpy(float)
    pr = pd.to_numeric(d["prior_rating"], errors="coerce").to_numpy(float)
    opr = pd.to_numeric(d["opp_prior_rating"], errors="coerce").to_numpy(float)
    home_rating = np.where(home == 1, pr, opr)
    away_rating = np.where(home == 1, opr, pr)
    spread_home = (home_rating - away_rating) + 2.5
    spread = np.where(home == 1, spread_home, -spread_home)
    d["spread_proxy_home"] = np.nan_to_num(spread, nan=2.5).astype(float)
    d["abs_spread"] = np.abs(d["spread_proxy_home"])

    pmean = np.full(len(d), np.nan, dtype=float)
    psd = np.full(len(d), np.nan, dtype=float)
    for s in f382.STATS:
        m = (d["stat"].astype(str).to_numpy() == s)
        if m.any():
            pmean[m] = pd.to_numeric(d.loc[m, f"prior_stat_mean_{s}"], errors="coerce").to_numpy(float)
            psd[m] = pd.to_numeric(d.loc[m, f"prior_stat_sd_{s}"], errors="coerce").to_numpy(float)
    d["prior_stat_mean"] = pmean
    d["prior_stat_sd"] = np.where(np.isfinite(psd) & (psd > 1e-6), psd, 1.0)
    d["alt_dist"] = 0.0
    d["fair"] = np.clip((d["ask"].to_numpy(float) + d["bid"].to_numpy(float)) / 2.0, 0.005, 0.995)

    # Causal 3PM-share for SLQ-024 T3_high
    c_pts = pd.to_numeric(d["prior_sum_pts"], errors="coerce").to_numpy(float)
    c_tpm = pd.to_numeric(d["prior_sum_tpm"], errors="coerce").to_numpy(float)
    c_n = pd.to_numeric(d["prior_n"], errors="coerce").fillna(0).to_numpy(float)
    share_3pm = np.where((c_n >= 5) & np.isfinite(c_pts) & np.isfinite(c_tpm),
                         3.0 * c_tpm / np.maximum(c_pts, 1.0), np.nan)
    d["share_3pm"] = share_3pm
    d["is_t3_high"] = (np.isfinite(share_3pm) & (share_3pm >= bundle["t3_cut"])).astype(int)

    # Score FBQ-382 only on NBA single-stat rows
    nba_mask = (d["sport"].astype(str).str.upper() == "NBA") & (d["stat"].isin(f382.STATS))
    p_cb = np.full(len(d), np.nan, dtype=float)
    p_log = np.full(len(d), np.nan, dtype=float)
    if nba_mask.any():
        sub = d.loc[nba_mask].reset_index(drop=True)
        sub_f = f382.add_structural_features(sub, bundle["params_all"])
        X = f382.feature_matrix(sub_f)
        off = f382.logit(sub_f["fair"].to_numpy(float))
        p_cb[nba_mask.to_numpy()] = f382.predict_model("catboost_oblivious", bundle["cb_model"], X, off)
        p_log_raw = f382.predict_model("logistic_l2", bundle["log_model"], X, off)
        p_log[nba_mask.to_numpy()] = f382.apply_calibrators(bundle["cals_log"], p_log_raw)["beta"]
    d["p_fbq382_cb"] = p_cb
    d["p_fbq382_log"] = p_log
    return d


def train_fbq356_common():
    """Train FBQ-356 zero-refit common-feature lgbm_bce + nn_bce ensemble on 2023-24..2025-26 NBA+NHL."""
    log("Training FBQ-356 zero-refit F3 common-feature lgbm_bce + nn_bce (NBA+NHL 2023-26)...")
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "alt_dist", "fair", "ask", "hit"]
    raw = pd.read_parquet(FB_DIR / "fs_parlay_legs.parquet", columns=cols, filters=[("sport", "in", ["NBA", "NHL"])])
    raw = raw[raw["season"].isin(["2023-24", "2024-25", "2025-26"])]
    raw = raw[raw["hit"].isin([0, 1]) & raw["ask"].between(0.01, 0.995) & raw["fair"].between(0.005, 0.995)]
    raw["date"] = raw["date"].astype(str).str[:10]
    raw = raw[~raw["date"].str[-5:].isin(["11-28", "11-29"])].sort_values(["date", "gid"]).reset_index(drop=True)

    sport_map = {s: i for i, s in enumerate(sorted(raw["sport"].astype(str).unique()))}
    market_map = {m: i for i, m in enumerate(sorted(raw["market"].astype(str).unique()))}
    b = f356.base_features(raw, sport_map, market_map)
    X_all = np.column_stack([b[k] for k in f356.BASE_NAMES]).astype(np.float32)
    y_all = raw["hit"].astype(np.float32).to_numpy()
    fair_all = np.clip(raw["fair"].to_numpy(float), 1e-4, 1.0 - 1e-4)
    z0_all = np.log(fair_all / (1.0 - fair_all)).astype(np.float32)

    n = len(raw)
    i_cal = int(n * 0.85)
    i_val = int(i_cal * 0.85)
    fit_idx = f356.cap_indices(np.arange(0, i_val), 40000)
    val_idx = f356.cap_indices(np.arange(i_val, i_cal), 15000)
    cal_idx = f356.cap_indices(np.arange(i_cal, n), 25000)

    # 1. LightGBM residual BCE
    dtr = lgb.Dataset(X_all[fit_idx], label=y_all[fit_idx], init_score=z0_all[fit_idx], free_raw_data=False)
    dva = lgb.Dataset(X_all[val_idx], label=y_all[val_idx], init_score=z0_all[val_idx], reference=dtr, free_raw_data=False)
    lgb_model = lgb.train(
        {"objective": "binary", "learning_rate": 0.05, "num_leaves": 31, "min_child_samples": 100,
         "subsample": 0.8, "colsample_bytree": 0.8, "reg_lambda": 5.0, "seed": SEED, "verbose": -1, "num_threads": 4},
        dtr, num_boost_round=300, valid_sets=[dva],
        callbacks=[lgb.early_stopping(30, verbose=False)],
    )
    z_cal_lgb = z0_all[cal_idx] + lgb_model.predict(X_all[cal_idx], raw_score=True)

    # 2. Residual MLP/ResNet BCE (lightweight 2-block residual MLP)
    mu = np.nanmean(X_all[fit_idx], axis=0)
    sd = np.nanstd(X_all[fit_idx], axis=0)
    sd = np.where((~np.isfinite(sd)) | (sd < 1e-6), 1.0, sd)

    def stdize(X):
        return np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)

    torch.set_num_threads(2)
    torch.manual_seed(SEED)
    class ResMLP(nn.Module):
        def __init__(self, d_in):
            super().__init__()
            self.inp = nn.Linear(d_in, 64)
            self.b1 = nn.Sequential(nn.LayerNorm(64), nn.SiLU(), nn.Dropout(0.15), nn.Linear(64, 64))
            self.b2 = nn.Sequential(nn.LayerNorm(64), nn.SiLU(), nn.Dropout(0.15), nn.Linear(64, 64))
            self.out = nn.Linear(64, 1)
            nn.init.zeros_(self.out.weight); nn.init.zeros_(self.out.bias)
        def forward(self, x):
            h = self.inp(x)
            h = h + self.b1(h)
            h = h + self.b2(h)
            return self.out(h).squeeze(-1)

    net = ResMLP(X_all.shape[1])
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-3)
    Xtr_t = torch.from_numpy(stdize(X_all[fit_idx]))
    ytr_t = torch.from_numpy(y_all[fit_idx])
    ztr_t = torch.from_numpy(z0_all[fit_idx])
    Xva_t = torch.from_numpy(stdize(X_all[val_idx]))
    yva_t = torch.from_numpy(y_all[val_idx])
    zva_t = torch.from_numpy(z0_all[val_idx])

    best_loss = 1e9
    best_state = None
    bs = 2048
    for ep in range(10):
        net.train()
        perm = torch.randperm(len(Xtr_t))
        for i in range(0, len(Xtr_t), bs):
            j = perm[i:i + bs]
            opt.zero_grad()
            z = ztr_t[j] + net(Xtr_t[j])
            loss = F.binary_cross_entropy_with_logits(z, ytr_t[j])
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            vl = float(F.binary_cross_entropy_with_logits(zva_t + net(Xva_t), yva_t))
        if vl < best_loss:
            best_loss = vl
            best_state = {k: v.clone() for k, v in net.state_dict().items()}
    net.load_state_dict(best_state)
    net.eval()
    with torch.no_grad():
        z_cal_nn = z0_all[cal_idx] + net(torch.from_numpy(stdize(X_all[cal_idx]))).numpy()

    # Ensemble logit + temperature calibration on cal_idx
    z_cal_ens = 0.5 * z_cal_lgb + 0.5 * z_cal_nn
    from scipy.optimize import minimize
    def nll_temp(t_arr):
        T = float(np.exp(t_arr[0]))
        p = np.clip(expit(z_cal_ens / T), 1e-7, 1.0 - 1e-7)
        return -float(np.mean(y_all[cal_idx] * np.log(p) + (1.0 - y_all[cal_idx]) * np.log(1.0 - p)))
    opt_t = minimize(nll_temp, [0.0], method="BFGS")
    temp = float(np.exp(opt_t.x[0]))
    log(f"FBQ-356 zero-refit ready (ens temp={temp:.4f}, val_bce={best_loss:.5f}).")
    del raw, X_all, y_all, fair_all, z0_all
    gc.collect()
    return {"lgb": lgb_model, "net": net, "mu": mu, "sd": sd, "temp": temp,
            "sport_map": sport_map, "market_map": market_map}


def score_fbq356(df: pd.DataFrame, m356: dict) -> np.ndarray:
    if len(df) == 0:
        return np.array([], dtype=float)
    tmp = pd.DataFrame({
        "ask": df["ask"].to_numpy(float),
        "fair": np.clip((df["ask"].to_numpy(float) + df["bid"].to_numpy(float)) / 2.0, 0.005, 0.995),
        "line": df["line"].to_numpy(float),
        "alt_dist": np.zeros(len(df), dtype=float),
        "side": np.where(df["side_yes"].to_numpy(int) == 1, "YES", "NO"),
        "sport": df["sport"].astype(str).str.upper().to_numpy(),
        "market": [STAT_TO_MARKET.get((sp.upper(), st), "points")
                   for sp, st in zip(df["sport"].astype(str), df["stat"].astype(str))],
    })
    b = f356.base_features(tmp, m356["sport_map"], m356["market_map"], fill_unseen=True)
    X = np.column_stack([b[k] for k in f356.BASE_NAMES]).astype(np.float32)
    z0 = np.log(tmp["fair"].to_numpy(float) / (1.0 - tmp["fair"].to_numpy(float))).astype(np.float32)
    z_lgb = z0 + m356["lgb"].predict(X, raw_score=True)
    Xs = np.nan_to_num((X - m356["mu"]) / m356["sd"], nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    with torch.no_grad():
        z_nn = z0 + m356["net"](torch.from_numpy(Xs)).numpy()
    z_ens = (0.5 * z_lgb + 0.5 * z_nn) / m356["temp"]
    return np.clip(expit(z_ens), 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# 2. Build Panels: F3_COMBO_FIXED, F3_QTL (multi-snap), and SHADOW_DB (multi-snap)
# ---------------------------------------------------------------------------
def build_combo_forensics(box: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """Compare Bug-1 (UTC), Bug-2 (placed_at), and fixed real_kalshi_combos.jsonl."""
    box_key = {(str(r.date)[:10], r.name_norm): r for r in box.itertuples(index=False)}
    counts = Counter()
    recs = []
    with open(COMBO_JSONL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            sd = str(d.get("slate_date", ""))[:10]
            pa = str(d.get("placed_at", ""))[:10]
            if not sd.startswith("2026-12"):
                continue
            has_pa = pa.startswith("2026-12")
            for lg in d.get("legs", []) or []:
                if not isinstance(lg, dict) or str(lg.get("sport", "")).lower() != "nba":
                    continue
                counts["total_dec_nba_legs"] += 1
                if not has_pa:
                    counts["dropped_by_placed_at_bug"] += 1
                st = SERIES_TO_STAT.get(str(lg.get("series", "")))
                if st is None:
                    counts["dropped_non_single_stat_series"] += 1
                    continue
                line_val = parse_line_from_title_or_strike(lg.get("title", ""), lg.get("line"))
                if line_val is None:
                    counts["dropped_no_line"] += 1
                    continue
                nk = f363.norm_name(lg.get("player", ""))
                br = box_key.get((sd, nk))
                if br is None:
                    counts["dropped_no_box_match_et"] += 1
                    continue
                if int(br.dnp) == 1 or not np.isfinite(br.min) or br.min <= 0:
                    counts["dropped_dnp"] += 1
                    continue
                actual = getattr(br, st)
                if not np.isfinite(actual):
                    continue
                side = str(lg.get("side", "")).lower()
                if side not in ("yes", "no"):
                    continue
                ask = lg.get("ask")
                bid = lg.get("bid")
                if ask is None or bid is None:
                    counts["dropped_no_bid"] += 1
                    continue
                ask, bid = float(ask), float(bid)
                if ask - bid > SPREAD_MAX + 1e-9 or bool(lg.get("live")):
                    counts["dropped_spread_or_live"] += 1
                    continue
                T = int(math.ceil(line_val - 1e-9))
                y = (1 if actual >= T else 0) if side == "yes" else (1 if actual < T else 0)
                recs.append({
                    "date": sd, "gid": str(br.gid), "pid": str(br.pid),
                    "sport": "NBA", "player": lg.get("player"), "team": br.team,
                    "stat": st, "line": float(line_val), "side_yes": int(side == "yes"),
                    "ask": ask, "bid": bid, "y": int(y), "has_placed_at": int(has_pa),
                })
    df = pd.DataFrame(recs)
    info = {
        "fbq382_original_91f723ab8": {"n": 202, "n_dates": 1, "dates": ["2026-12-21"], "n_games": 3},
        "after_et_fix_only_ffa72e230": {
            "n": int((df["has_placed_at"] == 1).sum()) if len(df) else 0,
            "n_dates": int(df.loc[df["has_placed_at"] == 1, "date"].nunique()) if len(df) else 0,
            "dates": sorted(df.loc[df["has_placed_at"] == 1, "date"].unique().tolist()) if len(df) else [],
            "n_games": int(df.loc[df["has_placed_at"] == 1, "gid"].nunique()) if len(df) else 0,
        },
        "after_et_and_placed_at_fix": {
            "n": int(len(df)),
            "n_dates": int(df["date"].nunique()) if len(df) else 0,
            "dates": sorted(df["date"].unique().tolist()) if len(df) else [],
            "n_games": int(df["gid"].nunique()) if len(df) else 0,
        },
        "drop_counts": dict(counts),
    }
    return info, df


def build_qtl_panel(results: dict[str, str]) -> pd.DataFrame:
    """Stream quote_time_log/log/*.parquet chronologically (lean RAM) for full Dec-2026 F3 + maker paths."""
    log("Streaming quote_time_log/log/*.parquet (NBA+NHL single-stat props)...")
    pqs = sorted(glob.glob(str(QTL_DIR / "*.parquet")))
    use_cols = ["snapshot_ts_utc", "sport", "series", "event_ticker", "ticker", "kalshi_title",
                "line", "game_start_utc", "minutes_to_tip", "pregame", "side", "bid", "ask", "player", "team"]
    state = {}  # (ticker, side_l) -> dict
    for p in pqs:
        try:
            df = pd.read_parquet(p, columns=use_cols)
        except Exception:
            continue
        df = df[(df["series"].isin(PROP_SERIES)) & (df["pregame"] == True)]
        if not len(df):
            continue
        df["res"] = df["ticker"].map(results)
        df = df[df["res"].isin(["yes", "no"])]
        if not len(df):
            continue
        df["bid"] = pd.to_numeric(df["bid"], errors="coerce")
        df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
        df = df[df["bid"].between(0.01, 0.98) & df["ask"].between(0.02, 0.99) & (df["ask"] > df["bid"])]
        if not len(df):
            continue
        dt_et = pd.to_datetime(df["game_start_utc"], utc=True).dt.tz_convert(ET)
        df["date"] = dt_et.dt.strftime("%Y-%m-%d")
        df = df[(df["date"] >= "2026-12-01") & (df["date"] <= "2026-12-22")]
        if not len(df):
            continue
        df["ts"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True).astype("int64") // 10**9
        df["side_l"] = df["side"].astype(str).str.lower()
        df = df[df["side_l"].isin(["yes", "no"])]
        for r in df.itertuples(index=False):
            key = (r.ticker, r.side_l)
            bid = float(r.bid); ask = float(r.ask); sp = ask - bid; mid = 0.5 * (ask + bid)
            ts = int(r.ts)
            st = state.get(key)
            if st is None:
                if sp <= SPREAD_MAX + 1e-9:
                    player = str(r.player) if pd.notna(r.player) and str(r.player).strip() else parse_player_from_title(r.kalshi_title)
                    line_val = float(r.line) if pd.notna(r.line) else parse_line_from_title_or_strike(r.kalshi_title, None)
                    if line_val is None:
                        continue
                    y = 1 if ((r.side_l == "yes" and r.res == "yes") or (r.side_l == "no" and r.res == "no")) else 0
                    state[key] = {
                        "ticker": r.ticker, "event_ticker": str(r.event_ticker),
                        "gid": parse_event_game_key(r.event_ticker),
                        "date": str(r.date), "sport": str(r.sport).upper(),
                        "series": str(r.series), "stat": SERIES_TO_STAT[str(r.series)],
                        "player": player, "team": str(r.team) if pd.notna(r.team) else "",
                        "line": line_val, "side_yes": 1 if r.side_l == "yes" else 0,
                        "bid": bid, "ask": ask, "spread": sp, "t0": ts,
                        "min_to_tip": float(r.minutes_to_tip) if pd.notna(r.minutes_to_tip) else np.nan,
                        "n_snaps_total": 1, "n_snaps_after": 0,
                        "min_ask_after": np.inf, "min_mid_after": np.inf, "y": int(y),
                    }
            else:
                st["n_snaps_total"] += 1
                if ts > st["t0"]:
                    st["n_snaps_after"] += 1
                    if ask < st["min_ask_after"]:
                        st["min_ask_after"] = ask
                    if mid < st["min_mid_after"]:
                        st["min_mid_after"] = mid
    recs = []
    for st in state.values():
        if st["n_snaps_after"] == 0:
            st["min_ask_after"] = np.nan
            st["min_mid_after"] = np.nan
        recs.append(st)
    df = pd.DataFrame(recs)
    log(f"QTL panel built: {len(df)} liquid settled legs, dates={df['date'].nunique()}, "
        f"multi-snap={int((df['n_snaps_after'] >= 1).sum())}")
    return df


def build_shadow_panel(results: dict[str, str]) -> pd.DataFrame:
    """Build high-frequency multi-snapshot panel from shadow_quotes.db?mode=ro."""
    log("Loading high-frequency pre-tip paths from shadow_quotes.db?mode=ro...")
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    meta = pd.read_sql_query(
        "SELECT tid, ticker, series, sport, event_ticker, tip_ts, night, title, strike "
        "FROM meta_ticker WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')",
        con,
    )
    meta["res"] = meta["ticker"].map(results)
    meta = meta[meta["res"].isin(["yes", "no"])].copy()
    tids = meta["tid"].tolist()
    if not tids:
        con.close()
        return pd.DataFrame()
    meta_map = {int(r.tid): r for r in meta.itertuples(index=False)}
    recs = []
    batch_sz = 400
    for bi in range(0, len(tids), batch_sz):
        btids = tids[bi:bi + batch_sz]
        placeholders = ",".join("?" for _ in btids)
        quotes = pd.read_sql_query(
            f"SELECT kq.tid, kq.ts, kq.yes_bid, kq.yes_ask, kq.no_bid, kq.no_ask "
            f"FROM kalshi_quotes kq "
            f"JOIN meta_ticker mt ON kq.tid = mt.tid "
            f"WHERE kq.tid IN ({placeholders}) AND kq.ts < mt.tip_ts "
            f"ORDER BY kq.tid, kq.ts",
            con, params=btids,
        )
        for tid, g in quotes.groupby("tid", sort=False):
            if len(g) < 2:
                continue
            m = meta_map[int(tid)]
            ts_arr = g["ts"].to_numpy(np.int64)
            player = parse_player_from_title(m.title)
            line_val = parse_line_from_title_or_strike(m.title, m.strike)
            if line_val is None:
                continue
            for side_yes, bcol, acol in [(1, "yes_bid", "yes_ask"), (0, "no_bid", "no_ask")]:
                bid_arr = pd.to_numeric(g[bcol], errors="coerce").to_numpy(float)
                ask_arr = pd.to_numeric(g[acol], errors="coerce").to_numpy(float)
                valid = np.isfinite(bid_arr) & np.isfinite(ask_arr) & (bid_arr >= 0.01) & (ask_arr <= 0.99) & (ask_arr > bid_arr)
                if np.sum(valid) < 2:
                    continue
                bid_v = bid_arr[valid]
                ask_v = ask_arr[valid]
                ts_v = ts_arr[valid]
                sp_v = ask_v - bid_v
                liq_idx = np.where(sp_v <= SPREAD_MAX + 1e-9)[0]
                if len(liq_idx) == 0:
                    continue
                i0 = int(liq_idx[0])
                if i0 >= len(ts_v) - 1:
                    continue
                after_ask = ask_v[i0 + 1:]
                after_bid = bid_v[i0 + 1:]
                min_ask_after = float(np.min(after_ask))
                min_mid_after = float(np.min((after_ask + after_bid) / 2.0))
                res = str(m.res)
                y = 1 if ((side_yes == 1 and res == "yes") or (side_yes == 0 and res == "no")) else 0
                recs.append({
                    "ticker": str(m.ticker), "event_ticker": str(m.event_ticker),
                    "gid": parse_event_game_key(m.event_ticker),
                    "date": str(m.night)[:10], "sport": str(m.sport).upper(),
                    "series": str(m.series), "stat": SERIES_TO_STAT[str(m.series)],
                    "player": player, "team": "",
                    "line": float(line_val), "side_yes": int(side_yes),
                    "bid": float(bid_v[i0]), "ask": float(ask_v[i0]), "spread": float(sp_v[i0]),
                    "min_to_tip": float((int(m.tip_ts) - int(ts_v[i0])) / 60.0),
                    "n_snaps_total": int(len(ts_v)), "n_snaps_after": int(len(after_ask)),
                    "min_ask_after": min_ask_after, "min_mid_after": min_mid_after,
                    "y": int(y),
                })
        del quotes
    con.close()
    df = pd.DataFrame(recs)
    log(f"SHADOW panel built: {len(df)} multi-snap liquid legs, dates={df['date'].nunique()}, "
        f"median_snaps_after={df['n_snaps_after'].median() if len(df) else 0:.0f}")
    return df


# ---------------------------------------------------------------------------
# 3. Evaluation helpers
# ---------------------------------------------------------------------------
def eval_f3_panel(df: pd.DataFrame, model_col: str, label: str, formal_tests: list, register_formal: bool) -> dict:
    sub = df[(df["sport"] == "NBA") & df[model_col].notna()].copy()
    # Exclude DNP from box if matched
    if "dnp" in sub.columns:
        sub = sub[~((sub["dnp"] == 1) | (sub["min"].notna() & (sub["min"] <= 0)))].copy()
    y = sub["y"].to_numpy(float)
    p = sub[model_col].to_numpy(float)
    fair = sub["fair"].to_numpy(float)
    ask = sub["ask"].to_numpy(float)
    bid = sub["bid"].to_numpy(float)
    gids = sub["gid"].astype(str).to_numpy()
    dates = sub["date"].astype(str).to_numpy()

    db = (p - y) ** 2 - (fair - y) ** 2
    db_g = cluster_boot_ratio(db, np.ones(len(y)), gids, direction="lt0", seed=SEED + 11)
    db_d = cluster_boot_ratio(db, np.ones(len(y)), dates, direction="lt0", seed=SEED + 12)
    if register_formal:
        formal_tests.append({
            "id": f"A|{label}|dBrier", "family": "A_F3_AUDIT", "metric": "dBrier",
            "est": db_g["est"], "ci_gid": db_g["ci95"], "ci_date": db_d["ci95"],
            "p_raw": max(db_g["p_raw"], db_d["p_raw"]), "n": int(len(y)),
            "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["date"].nunique()),
        })

    modes = {}
    maker_p = np.minimum(bid + 0.01, np.maximum(0.01, ask - 0.01))
    mode_specs = [
        ("taker_exact", ask + fee_taker_exact(ask)),
        ("taker_ceil", ask + fee_taker_ceil(ask)),
        ("maker_naive_exact", maker_p + fee_maker_exact(maker_p)),
        ("maker_naive_ceil", maker_p + fee_maker_ceil(maker_p)),
    ]
    for m_idx, (mname, cost) in enumerate(mode_specs):
        sel = p > cost
        if sel.any():
            prof = y[sel] - cost[sel]
            rg = cluster_boot_ratio(prof, cost[sel], gids[sel], direction="gt0", seed=SEED + 20 + m_idx * 2)
            rd = cluster_boot_ratio(prof, cost[sel], dates[sel], direction="gt0", seed=SEED + 21 + m_idx * 2)
        else:
            rg = {"est": None, "ci95": [None, None], "p_raw": 1.0, "n": 0, "n_clusters": 0}
            rd = {"est": None, "ci95": [None, None], "p_raw": 1.0, "n": 0, "n_clusters": 0}
        modes[mname] = {
            "n_traded": int(sel.sum()),
            "n_games": int(sub.loc[sel, "gid"].nunique()) if sel.any() else 0,
            "n_dates": int(sub.loc[sel, "date"].nunique()) if sel.any() else 0,
            "hit_rate": float(y[sel].mean()) if sel.any() else None,
            "mean_cost": float(cost[sel].mean()) if sel.any() else None,
            "roi": rg["est"], "ci_gid": rg["ci95"], "ci_date": rd["ci95"],
            "p_raw_gid": rg["p_raw"], "p_raw_date": rd["p_raw"],
        }
        if register_formal:
            formal_tests.append({
                "id": f"A|{label}|{mname}", "family": "A_F3_AUDIT", "metric": "ROI",
                "est": rg["est"], "ci_gid": rg["ci95"], "ci_date": rd["ci95"],
                "p_raw": max(rg["p_raw"], rd["p_raw"]), "n": int(sel.sum()),
                "n_games": modes[mname]["n_games"], "n_dates": modes[mname]["n_dates"],
            })

    return {
        "n_legs": int(len(sub)), "n_games": int(sub["gid"].nunique()),
        "n_dates": int(sub["date"].nunique()),
        "date_min": str(sub["date"].min()) if len(sub) else None,
        "date_max": str(sub["date"].max()) if len(sub) else None,
        "too_short": bool(sub["date"].nunique() < 14),
        "brier_model": float(np.mean((p - y) ** 2)),
        "brier_market": float(np.mean((fair - y) ** 2)),
        "dBrier": db_g["est"], "dBrier_ci_gid": db_g["ci95"], "dBrier_ci_date": db_d["ci95"],
        "modes": modes,
    }


def eval_maker_adversity(df: pd.DataFrame, panel_name: str, formal_tests: list) -> dict:
    """Run Family B resting-bid maker fill & adverse-selection simulation across 5 strategies x 3 bid levels."""
    sub = df[df["n_snaps_after"] >= 1].copy()
    if "dnp" in sub.columns:
        sub = sub[~((sub["dnp"] == 1) | (sub["min"].notna() & (sub["min"] <= 0)))].copy()
    sub = sub.reset_index(drop=True)

    bid0 = sub["bid"].to_numpy(float)
    ask0 = sub["ask"].to_numpy(float)
    min_ask = sub["min_ask_after"].to_numpy(float)
    min_mid = sub["min_mid_after"].to_numpy(float)
    y = sub["y"].to_numpy(float)
    gids = sub["gid"].astype(str).to_numpy()
    dates = sub["date"].astype(str).to_numpy()
    is_nba = (sub["sport"].astype(str).str.upper() == "NBA").to_numpy()
    is_no = (sub["side_yes"].to_numpy(int) == 0)
    stat_arr = sub["stat"].astype(str).to_numpy()
    t3_arr = sub["is_t3_high"].to_numpy(int) == 1
    p382 = sub["p_fbq382_cb"].to_numpy(float)
    p356 = sub["p_fbq356"].to_numpy(float)

    bid_levels = [
        ("L1_bid0", bid0),
        ("L2_bid_plus1", np.minimum(bid0 + 0.01, np.maximum(0.01, ask0 - 0.01))),
        ("L3_ask_minus1", np.maximum(bid0, ask0 - 0.01)),
    ]

    strategies = [
        ("FBQ382_CB_RAW", lambda p_rest: is_nba & np.isfinite(p382) & (p382 > p_rest + fee_maker_ceil(p_rest))),
        ("FBQ356_LGBM_ENS", lambda p_rest: np.isfinite(p356) & (p356 > p_rest + fee_maker_ceil(p_rest))),
        ("SLQ024_MID_NO_T3", lambda p_rest: is_nba & is_no & (ask0 >= 0.45) & (ask0 <= 0.65) & t3_arr),
        ("SLQ024_MID_NO_ALL", lambda p_rest: is_nba & is_no & np.isin(stat_arr, ["pts", "tpm"]) & (ask0 >= 0.45) & (ask0 <= 0.65)),
        ("MARKET_BENCH_HIGH80", lambda p_rest: (ask0 >= 0.80)),
    ]

    out = {
        "n_multi_snap_legs": int(len(sub)),
        "n_games": int(sub["gid"].nunique()),
        "n_dates": int(sub["date"].nunique()),
        "date_min": str(sub["date"].min()) if len(sub) else None,
        "date_max": str(sub["date"].max()) if len(sub) else None,
        "too_short": bool(sub["date"].nunique() < 14),
        "median_snaps_after": float(sub["n_snaps_after"].median()) if len(sub) else 0.0,
        "cells": {},
    }

    seed_c = 1000 if panel_name == "SHADOW" else 2000
    for s_name, sel_fn in strategies:
        for l_name, p_rest in bid_levels:
            seed_c += 10
            sel = sel_fn(p_rest)
            n_elig = int(sel.sum())
            if n_elig == 0:
                cell = {"n_eligible": 0, "n_filled": 0, "fill_rate": None}
                out["cells"][f"{s_name}|{l_name}"] = cell
                formal_tests.append({"id": f"B_{panel_name}|{s_name}|{l_name}|maker_roi_ceil", "family": f"B_{panel_name}", "metric": "maker_roi_ceil", "est": None, "ci_gid": [None, None], "ci_date": [None, None], "p_raw": 1.0, "n": 0, "n_games": 0, "n_dates": 0})
                formal_tests.append({"id": f"B_{panel_name}|{s_name}|{l_name}|delta_as", "family": f"B_{panel_name}", "metric": "delta_as", "est": None, "ci_gid": [None, None], "ci_date": [None, None], "p_raw": 1.0, "n": 0, "n_games": 0, "n_dates": 0})
                continue

            ys = y[sel]
            pr = p_rest[sel]
            a0 = ask0[sel]
            ma = min_ask[sel]
            mm = min_mid[sel]
            gs = gids[sel]
            ds = dates[sel]

            filled = ma <= pr + 1e-9
            filled_1c = ma <= pr + 0.01 + 1e-9
            filled_mid = mm <= pr + 1e-9

            n_fill = int(filled.sum())
            fill_rate = float(n_fill / n_elig)
            ey_all = float(np.mean(ys))
            ey_fill = float(np.mean(ys[filled])) if n_fill > 0 else None
            ey_unfill = float(np.mean(ys[~filled])) if n_fill < n_elig else None

            # Adverse selection haircut
            as_g = cluster_boot_delta_as(ys, filled, gs, seed=seed_c + 1)
            as_d = cluster_boot_delta_as(ys, filled, ds, seed=seed_c + 2)

            # Costs & ROIs
            c_m_ex = pr + fee_maker_exact(pr)
            c_m_cl = pr + fee_maker_ceil(pr)
            c_t_ex = a0 + fee_taker_exact(a0)
            c_t_cl = a0 + fee_taker_ceil(a0)

            naive_ex = float(np.sum(ys - c_m_ex) / np.sum(c_m_ex))
            naive_cl = float(np.sum(ys - c_m_cl) / np.sum(c_m_cl))
            taker_ex = float(np.sum(ys - c_t_ex) / np.sum(c_t_ex))
            taker_cl = float(np.sum(ys - c_t_cl) / np.sum(c_t_cl))

            if n_fill > 0:
                fc_ex = float(np.sum(ys[filled] - c_m_ex[filled]) / np.sum(c_m_ex[filled]))
                fc_cl_g = cluster_boot_ratio(ys[filled] - c_m_cl[filled], c_m_cl[filled], gs[filled], direction="gt0", seed=seed_c + 3)
                fc_cl_d = cluster_boot_ratio(ys[filled] - c_m_cl[filled], c_m_cl[filled], ds[filled], direction="gt0", seed=seed_c + 4)
            else:
                fc_ex = None
                fc_cl_g = {"est": None, "ci95": [None, None], "p_raw": 1.0, "n": 0, "n_clusters": 0}
                fc_cl_d = {"est": None, "ci95": [None, None], "p_raw": 1.0, "n": 0, "n_clusters": 0}

            # Sensitivity fill rules (ceil maker ROI)
            sens_1c_roi = float(np.sum(ys[filled_1c] - c_m_cl[filled_1c]) / np.sum(c_m_cl[filled_1c])) if filled_1c.any() else None
            sens_mid_roi = float(np.sum(ys[filled_mid] - c_m_cl[filled_mid]) / np.sum(c_m_cl[filled_mid])) if filled_mid.any() else None
            surv = (fc_cl_g["est"] / naive_cl) if (fc_cl_g["est"] is not None and naive_cl > 1e-6) else None

            cell = {
                "n_eligible": n_elig, "n_filled": n_fill,
                "n_games_elig": int(len(np.unique(gs))), "n_dates_elig": int(len(np.unique(ds))),
                "n_games_filled": int(len(np.unique(gs[filled]))) if n_fill > 0 else 0,
                "n_dates_filled": int(len(np.unique(ds[filled]))) if n_fill > 0 else 0,
                "fill_rate": fill_rate,
                "mean_bid0": float(np.mean(bid0[sel])), "mean_ask0": float(np.mean(a0)),
                "mean_p_rest": float(np.mean(pr)),
                "ey_all": ey_all, "ey_filled": ey_fill, "ey_unfilled": ey_unfill,
                "delta_as": as_g["est"], "delta_as_ci_gid": as_g["ci95"], "delta_as_ci_date": as_d["ci95"],
                "delta_as_p_raw": max(as_g["p_raw"], as_d["p_raw"]),
                "naive_maker_roi_exact": naive_ex, "naive_maker_roi_ceil": naive_cl,
                "fill_cond_maker_roi_exact": fc_ex, "fill_cond_maker_roi_ceil": fc_cl_g["est"],
                "fill_cond_maker_ci_gid": fc_cl_g["ci95"], "fill_cond_maker_ci_date": fc_cl_d["ci95"],
                "fill_cond_maker_p_raw": max(fc_cl_g["p_raw"], fc_cl_d["p_raw"]),
                "taker_roi_exact": taker_ex, "taker_roi_ceil": taker_cl,
                "edge_survival_ratio": float(surv) if surv is not None else None,
                "sens_1c_touch": {"fill_rate": float(filled_1c.mean()), "delta_as": float(ys[filled_1c].mean() - ey_all) if filled_1c.any() else None, "maker_roi_ceil": sens_1c_roi},
                "sens_mid_cross": {"fill_rate": float(filled_mid.mean()), "delta_as": float(ys[filled_mid].mean() - ey_all) if filled_mid.any() else None, "maker_roi_ceil": sens_mid_roi},
            }
            out["cells"][f"{s_name}|{l_name}"] = cell
            formal_tests.append({
                "id": f"B_{panel_name}|{s_name}|{l_name}|maker_roi_ceil", "family": f"B_{panel_name}",
                "metric": "maker_roi_ceil", "est": fc_cl_g["est"],
                "ci_gid": fc_cl_g["ci95"], "ci_date": fc_cl_d["ci95"],
                "p_raw": max(fc_cl_g["p_raw"], fc_cl_d["p_raw"]),
                "n": n_fill, "n_games": cell["n_games_filled"], "n_dates": cell["n_dates_filled"],
            })
            formal_tests.append({
                "id": f"B_{panel_name}|{s_name}|{l_name}|delta_as", "family": f"B_{panel_name}",
                "metric": "delta_as", "est": as_g["est"],
                "ci_gid": as_g["ci95"], "ci_date": as_d["ci95"],
                "p_raw": max(as_g["p_raw"], as_d["p_raw"]),
                "n": n_fill, "n_games": cell["n_games_filled"], "n_dates": cell["n_dates_filled"],
            })
    return out


def fmt_pct(x, dp=2):
    return "N/A" if x is None or not np.isfinite(x) else f"{x * 100:+.{dp}f}%"


def fmt_ci(ci, dp=2):
    if not ci or ci[0] is None:
        return "[N/A, N/A]"
    return f"[{ci[0] * 100:+.{dp}f}%, {ci[1] * 100:+.{dp}f}%]"


def main():
    spec_sha = hashlib.sha256(SPEC_PATH.read_bytes()).hexdigest()
    log(f"Starting audit | spec_sha256={spec_sha}")

    results = load_results()
    bundle = train_fbq382_and_priors()
    m356 = train_fbq356_common()

    # Build all 3 panels
    combo_forensics, combo_df = build_combo_forensics(bundle["box"])
    qtl_df = build_qtl_panel(results)
    shadow_df = build_shadow_panel(results)

    log("Scoring FBQ-382, FBQ-356, and SLQ-024 on all panels...")
    combo_scored = attach_fbq382_features_and_score(combo_df, bundle)
    qtl_scored = attach_fbq382_features_and_score(qtl_df, bundle)
    qtl_scored["p_fbq356"] = score_fbq356(qtl_scored, m356)
    shadow_scored = attach_fbq382_features_and_score(shadow_df, bundle)
    shadow_scored["p_fbq356"] = score_fbq356(shadow_scored, m356)

    formal_tests = []
    # Family A: FBQ-382 Full Multi-Date Dec-2026 F3 Audit
    log("Evaluating Family A (F3_QTL primary + F3_COMBO_FIXED diagnostic)...")
    f3_qtl_cb = eval_f3_panel(qtl_scored, "p_fbq382_cb", "FBQ382_CB_RAW", formal_tests, register_formal=True)
    f3_qtl_log = eval_f3_panel(qtl_scored, "p_fbq382_log", "FBQ382_LOG_BETA", formal_tests, register_formal=True)
    f3_combo_cb = eval_f3_panel(combo_scored, "p_fbq382_cb", "COMBO_CB_RAW", formal_tests, register_formal=False)

    # Family B: Multi-Snapshot Resting-Bid Maker Fill Adversity
    log("Evaluating Family B1 (shadow_quotes.db) and Family B2 (quote_time_log)...")
    b1_shadow = eval_maker_adversity(shadow_scored, "SHADOW", formal_tests)
    b2_qtl = eval_maker_adversity(qtl_scored, "QTL", formal_tests)

    # Multiplicity adjustment across all N_cells formal tests
    pvals = [t["p_raw"] for t in formal_tests]
    qvals = bh_adjust(pvals)
    hvals = holm_adjust(pvals)
    test_map = {}
    for t, q, h in zip(formal_tests, qvals, hvals):
        t["bh_q"] = q
        t["p_holm"] = h
        test_map[t["id"]] = t

    # Attach bh_q and p_holm back to B1/B2 cells
    for pname, bobj in [("SHADOW", b1_shadow), ("QTL", b2_qtl)]:
        for cname, cdict in bobj["cells"].items():
            t_roi = test_map.get(f"B_{pname}|{cname}|maker_roi_ceil", {})
            t_as = test_map.get(f"B_{pname}|{cname}|delta_as", {})
            cdict["fill_cond_maker_bh_q"] = t_roi.get("bh_q")
            cdict["fill_cond_maker_p_holm"] = t_roi.get("p_holm")
            cdict["delta_as_bh_q"] = t_as.get("bh_q")
            cdict["delta_as_p_holm"] = t_as.get("p_holm")

    # Promotion check: any maker_roi_ceil cell with n_dates>=14, n_filled>=100, est>0, both CIs>0, BH q<=0.05
    promoted_cells = []
    for t in formal_tests:
        if t["metric"] == "maker_roi_ceil" and t["est"] is not None and t["est"] > 0:
            if t["n_dates"] >= 14 and t["n"] >= 100 and t["ci_gid"][0] > 0 and t["ci_date"][0] > 0 and t["bh_q"] <= 0.05:
                promoted_cells.append(t["id"])

    verdict = "PROMOTE_SPEC" if promoted_cells else "DO_NOT_PROMOTE"

    payload = {
        "spec_path": str(SPEC_PATH.relative_to(REPO)),
        "spec_sha256": spec_sha,
        "n_formal_cells": len(formal_tests),
        "bootstrap_B": B_BOOT,
        "verdict": verdict,
        "promoted_cells": promoted_cells,
        "combo_forensics": combo_forensics,
        "family_a_f3_qtl": {
            "catboost_oblivious|bce|raw": f3_qtl_cb,
            "logistic_l2|asym_ev|beta": f3_qtl_log,
        },
        "family_a_f3_combo_fixed_diag": {
            "catboost_oblivious|bce|raw": f3_combo_cb,
        },
        "family_b1_shadow_maker_adversity": b1_shadow,
        "family_b2_qtl_maker_adversity": b2_qtl,
        "formal_tests": formal_tests,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2))
    log(f"Wrote {OUT_JSON} ({OUT_JSON.stat().st_size / 1024:.1f} KB)")

    # Write concise Markdown report
    lines = [
        f"# FBQ-382 Full-Dec-2026 F3 Audit & Multi-Snapshot Resting-Bid Maker Fill Adversity",
        f"",
        f"- **Spec SHA-256:** `{spec_sha}` (`N_cells = {len(formal_tests)}`, `B = {B_BOOT}` game/date cluster bootstrap)",
        f"- **Promotion Recommendation:** **`{verdict}`** (promoted cells: {len(promoted_cells)})",
        f"",
        f"## 1. Root Cause of FBQ-382 1-Date F3 Bug (`91f723ab8`)",
        f"1. **UTC-vs-ET date join bug** in `f363.parse_box_all` at `91f723ab8`: `str(d['date'])[:10]` truncated UTC ESPN timestamps instead of converting to `America/New_York`, shifting all evening games to `slate_date + 1` (only 3 early-tip games on `2026-12-21`, `n=202`, survived; patched later in `ffa72e230` -> `n={combo_forensics['after_et_fix_only_ffa72e230']['n']}`, `{combo_forensics['after_et_fix_only_ffa72e230']['n_dates']}` dates).",
        f"2. **`placed_at` filter bug** (still unfixed in `ffa72e230`): `placed_at.startswith('2026-12')` dropped `{combo_forensics['drop_counts'].get('dropped_by_placed_at_bug', 0)}` Dec 3–16 combo legs with empty `placed_at`. Fixing both yields `n={combo_forensics['after_et_and_placed_at_fix']['n']}`, `{combo_forensics['after_et_and_placed_at_fix']['n_dates']}` dates, `{combo_forensics['after_et_and_placed_at_fix']['n_games']}` games.",
        f"3. **Narrow source:** `FBQ-382` only read placed combos instead of `quote_time_log` × `results.jsonl` (`n={f3_qtl_cb['n_legs']}` settled binary NBA single-stat legs across `{f3_qtl_cb['n_dates']}` ET dates `{f3_qtl_cb['date_min']}..{f3_qtl_cb['date_max']}`, `{f3_qtl_cb['n_games']}` games).",
        f"",
        f"## 2. Family A — Full Multi-Date Dec-2026 F3 Audit (`F3_QTL`, `n_days={f3_qtl_cb['n_dates']}`)",
        f"| Model | n | dBrier | Mode | n_traded | ROI | Game 95% CI | Date 95% CI | BH q | Holm p |",
        f"|---|---:|---:|---|---:|---:|---|---|---:|---:|",
    ]
    for mlabel, mkey, mres in [("catboost|bce|raw", "FBQ382_CB_RAW", f3_qtl_cb),
                               ("logistic|asym_ev|beta", "FBQ382_LOG_BETA", f3_qtl_log)]:
        for mname, md in mres["modes"].items():
            ft = test_map[f"A|{mkey}|{mname}"]
            lines.append(
                f"| {mlabel} | {mres['n_legs']} | {mres['dBrier']:+.6f} | {mname} | {md['n_traded']} | "
                f"{fmt_pct(md['roi'])} | {fmt_ci(md['ci_gid'])} | {fmt_ci(md['ci_date'])} | "
                f"{ft['bh_q']:.4f} | {ft['p_holm']:.4f} |"
            )

    for pname, title, bobj in [
        ("SHADOW", f"3. Family B1 — High-Frequency Resting-Bid Maker Adversity (`shadow_quotes.db`, {b1_shadow['date_min']}..{b1_shadow['date_max']}, n_days={b1_shadow['n_dates']}{' TOO SHORT' if b1_shadow['too_short'] else ''}, median {b1_shadow['median_snaps_after']:.0f} snaps/ticker)", b1_shadow),
        ("QTL", f"4. Family B2 — 15-Date Resting-Bid Maker Adversity (`quote_time_log`, {b2_qtl['date_min']}..{b2_qtl['date_max']}, n_days={b2_qtl['n_dates']}, median {b2_qtl['median_snaps_after']:.0f} snaps/ticker)", b2_qtl),
    ]:
        lines.extend([
            f"",
            f"## {title}",
            f"| Strategy | Bid Level | n_elig | Fill % | E[y|all] | E[y|fill] | Delta_AS (pp) | AS Game CI | AS BH q | Naive Maker (ceil) | Fill-Cond Maker (exact) | Fill-Cond Maker (ceil) | Maker Game CI | Maker Date CI | Maker BH q | Taker (ceil) |",
            f"|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|---:|---:|",
        ])
        for cname, c in bobj["cells"].items():
            if c.get("n_eligible", 0) == 0:
                continue
            s_name, l_name = cname.split("|")
            lines.append(
                f"| {s_name} | {l_name} | {c['n_eligible']} | {c['fill_rate']*100:.1f}% | "
                f"{c['ey_all']*100:.2f}% | {c['ey_filled']*100:.2f}% | {fmt_pct(c['delta_as'])} | "
                f"{fmt_ci(c['delta_as_ci_gid'])} | {c['delta_as_bh_q']:.4f} | "
                f"{fmt_pct(c['naive_maker_roi_ceil'])} | {fmt_pct(c['fill_cond_maker_roi_exact'])} | "
                f"{fmt_pct(c['fill_cond_maker_roi_ceil'])} | {fmt_ci(c['fill_cond_maker_ci_gid'])} | "
                f"{fmt_ci(c['fill_cond_maker_ci_date'])} | {c['fill_cond_maker_bh_q']:.4f} | {fmt_pct(c['taker_roi_ceil'])} |"
            )

    OUT_MD.write_text("\n".join(lines) + "\n")
    log(f"Wrote {OUT_MD} | VERDICT={verdict} | N_cells={len(formal_tests)}")


if __name__ == "__main__":
    main()
