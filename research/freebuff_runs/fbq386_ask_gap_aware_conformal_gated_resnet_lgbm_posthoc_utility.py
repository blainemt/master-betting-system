#!/usr/bin/env python3
"""FBQ-386: Decoupled calibration + ask-gap-aware conformal/utility decision layer
on the clean FBQ-356 residual-over-market-logit 50/50 ResNet+LGBM ensemble.

Research only. Read-only derived parquet/JSON inputs only:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
  - research/freebuff_runs/fs_nba_base.parquet
  - research/freebuff_runs/fs_nfl_contracts_features.parquet
  - research/freebuff_runs/fs_nhl_contracts_features.parquet
  - research/freebuff_runs/fbq315_joint_venn_abers_low_beta_real_ask_adverse_selection_filter.json
No SQLite is opened. No live APIs, no bets, no secrets, no raw prediction dumps.
All writes stay inside /workspace/master-betting/research/freebuff_runs/.
"""
from __future__ import annotations

import gc
import json
import math
import os
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import lightgbm as lgb
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, TensorDataset
from scipy.optimize import minimize, minimize_scalar

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "fbq386_ask_gap_aware_conformal_gated_resnet_lgbm_posthoc_utility"
SMOKE = os.environ.get("FBQ386_SMOKE", "0") == "1"
OUT_SUFFIX = "_smoke" if SMOKE else ""
OUT_JSON = HERE / f"{STEM}{OUT_SUFFIX}.json"
OUT_MD = HERE / f"{STEM}{OUT_SUFFIX}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FBQ315_JSON = HERE / "fbq315_joint_venn_abers_low_beta_real_ask_adverse_selection_filter.json"

STUDY = "FBQ-386"
SEED = 3862026
B = 100 if SMOKE else 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
MIN_N_TRADED = 50
SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SPORTS = ["NBA", "NFL", "NHL"]
GAP_STRESS = {
    "gap_q50": 0.034,
    "gap_q75": 0.038,
    "gap_q90": 0.040,
}
HEAD_NAMES = ["H1_tau0.01", "H1_tau0.02", "H1_tau0.03",
              "H2_a0.10", "H2_a0.20", "H3_venn", "H4_utility"]
HEAD_CFG = {
    "H1_tau0.01": dict(kind="H1", tau=0.01),
    "H1_tau0.02": dict(kind="H1", tau=0.02),
    "H1_tau0.03": dict(kind="H1", tau=0.03),
    "H2_a0.10": dict(kind="H2", alpha=0.10, tau=0.0),
    "H2_a0.20": dict(kind="H2", alpha=0.20, tau=0.0),
    "H3_venn": dict(kind="H3", tau=0.0),
    "H4_utility": dict(kind="H4", tau=0.0),
}
BASELINES = ["raw_bce", "fbq360_spread"]
STRATEGIES = HEAD_NAMES + BASELINES
FEES = ["taker", "maker"]
CLUSTERS = ["date", "gid"]

CAP_FIT = 1200 if SMOKE else 20000
CAP_VAL = 600 if SMOKE else 6000
CAP_CAL = 1000 if SMOKE else 12000
SP_CAP_FIT = 1500 if SMOKE else 25000
SP_CAP_VAL = 700 if SMOKE else 8000
NN_EPOCHS = 2 if SMOKE else 35
NN_WIDTH = 64
NN_BATCH = 1024
NN_PATIENCE = 8
NN_LR = 1.5e-3
NN_WD = 1e-4
NN_DROPOUT = 0.10
LGBM_ROUNDS = 40 if SMOKE else 240
LGBM_LAMBDAS = [10.0, 100.0]
LGBM_LR = 0.025
SP_LGB_ROUNDS = 40 if SMOKE else 200
SP_LGB_LR = 0.05
KELLY_FRAC = 0.5
KELLY_CAP = 0.25
KELLY_TEMP = 0.02

CLEAN_BASE_NAMES = [
    "ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
    "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker",
]
SPREAD_BASE_NAMES = [
    "fair", "logit_fair", "ask_used", "logit_ask_used", "ask_minus_fair",
    "fee_taker_used", "ask_plus_fee", "fair_minus_ask",
    "logit_fair_minus_logit_ask", "line", "alt_dist", "side_yes",
    "sport_code", "market_code",
]

T0 = time.time()
ALL_TESTS = []
ATTACH = []


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, dtype=np.float64)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


FEE_FN = {"taker": fee_taker, "maker": fee_maker}


def cap_indices(idx, cap):
    idx = np.asarray(idx)
    if len(idx) <= cap:
        return idx
    pos = np.linspace(0, len(idx) - 1, cap).astype(int)
    return idx[np.unique(pos)]


def stable_seed(label, off=0):
    return SEED + 50000 + off + (sum(ord(c) for c in str(label)) % 10000)


# ---------------------------------------------------------------------------
# FBQ-315 beta maps (for FBQ-360 spread-weighted training baseline only)
# ---------------------------------------------------------------------------
SPORT_FAMILY_MAP = {
    "NBA": {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PM"},
    "NFL": {},
    "NHL": {"player_points": "Goals/Points", "player_shots_on_goal": "SOG"},
}


def beta_cell_family(sport, market):
    mk = str(market)
    if sport == "NBA":
        return SPORT_FAMILY_MAP["NBA"].get(mk, "PTS")
    if sport == "NFL":
        return "Passing/Rushing/Receiving"
    if sport == "NHL":
        return SPORT_FAMILY_MAP["NHL"].get(mk, "Goals/Points")
    return "Other"


def beta_band(p):
    p = np.asarray(p, float)
    return np.where(p < 0.20, "<0.20",
                    np.where(p < 0.50, "0.20-0.50",
                             np.where(p < 0.80, "0.50-0.80", ">=0.80")))


def load_beta_maps():
    if not FBQ315_JSON.exists():
        return {"F1_train": dict(cells={}, sport_mean={}),
                "F2_train": dict(cells={}, sport_mean={})}
    with open(FBQ315_JSON) as f:
        d = json.load(f)
    maps = d.get("beta_maps", {})
    out = {}
    for key in ["F1_train", "F2_train"]:
        bm = {k: float(v) for k, v in maps.get(key, {}).items()
              if isinstance(v, (int, float))}
        sp_mean = {}
        for sp in SPORTS:
            vals = [v for k, v in bm.items() if k.startswith(sp + "|")]
            sp_mean[sp] = float(np.mean(vals)) if vals else 0.0
        out[key] = dict(cells=bm, sport_mean=sp_mean)
    return out


def compute_beta(sport, market, side, p_prior, bm):
    cells = bm["cells"]
    sp_mean = bm["sport_mean"]
    n = len(sport)
    out = np.empty(n, dtype=np.float64)
    band = beta_band(p_prior)
    for i in range(n):
        sp = str(sport[i])
        fam = beta_cell_family(sp, market[i])
        sd = "YES" if side[i] > 0.5 else "NO"
        key = f"{sp}|{fam}|{sd}|{band[i]}"
        out[i] = cells.get(key, sp_mean.get(sp, 0.0))
    return out


def compute_priors(meta):
    sport = meta["sport"]
    fair = meta["fair"].astype(float)
    fo = meta["f_prior_over"].astype(float)
    side_yes = meta["side_yes"] > 0.5
    p_prior = np.where(side_yes, fo, 1.0 - fo)
    p_prior = np.where(np.isfinite(p_prior), p_prior, fair)
    p_prior = np.where(sport == "NBA", p_prior, fair)
    return p_prior


# ---------------------------------------------------------------------------
# Empirical real-ask gap model gap_hat(sport, nbooks, fair)
# ---------------------------------------------------------------------------
def fit_gap_model(meta, nb, train_seasons, ask):
    fair = meta["fair"].astype(float)
    side_yes = meta["side_yes"].astype(float)
    sport = meta["sport"]
    season_ok = np.isin(meta["season"], train_seasons)
    is_real = np.where(np.isin(sport, ["NFL", "NHL"]),
                       meta["price_source"] == "book_contract",
                       meta["price_source"] == "consensus_main")
    gap = ask.astype(float) - fair
    sel_base = season_ok & is_real & np.isfinite(gap) & (gap > 0) & (ask < 0.995)
    models = {}
    for sp in SPORTS:
        sel = sel_base & (sport == sp)
        if sel.sum() < 50:
            sel = is_real & (sport == sp) & np.isfinite(gap) & (gap > 0)
        g = gap[sel]
        if len(g) == 0:
            models[sp] = dict(coef=[1.0, 0.0, 0.0, 0.0, 0.0], q50_c=3.4,
                              q25_c=3.4, q75_c=3.8, q90_c=4.0,
                              median_nbooks=1.0, n=0, mean_c=3.4,
                              quantiles_c={})
            continue
        q = {f"q{int(100 * qq)}": float(np.quantile(g, qq) * 100.0)
             for qq in [0.25, 0.50, 0.75, 0.90]}
        q50 = max(q["q50"] / 100.0, 1e-4)
        nbs = nb[sel].astype(float)
        med_nb = float(np.median(nbs[np.isfinite(nbs)])) if np.isfinite(nbs).any() else 1.0
        nbs = np.where(np.isfinite(nbs), nbs, med_nb)
        X = np.column_stack([
            np.ones(len(g)), fair[sel], fair[sel] ** 2,
            np.log1p(nbs), side_yes[sel],
        ])
        coef = np.linalg.lstsq(X, g / q50, rcond=None)[0]
        pred = X @ coef
        coef[0] += 1.0 - float(np.median(pred))
        models[sp] = dict(
            coef=[float(x) for x in coef],
            q50_c=float(q["q50"]), q25_c=float(q["q25"]),
            q75_c=float(q["q75"]), q90_c=float(q["q90"]),
            median_nbooks=med_nb, n=int(len(g)),
            mean_c=float(g.mean() * 100.0), quantiles_c=q,
        )
    return models


def gap_hat_for(meta, nb, gap_models):
    sport = meta["sport"]
    fair = meta["fair"].astype(float)
    side_yes = meta["side_yes"].astype(float)
    gh = np.zeros(len(sport), dtype=np.float64)
    for sp, m in gap_models.items():
        sel = sport == sp
        if not sel.any():
            continue
        nbs = nb[sel].astype(float)
        nbs = np.where(np.isfinite(nbs), nbs, m["median_nbooks"])
        c = m["coef"]
        ratio = c[0] + c[1] * fair[sel] + c[2] * fair[sel] ** 2 \
            + c[3] * np.log1p(nbs) + c[4] * side_yes[sel]
        ratio = np.clip(ratio, 0.05, 4.0)
        gh[sel] = (m["q50_c"] / 100.0) * ratio
    return gh


def compute_ask_variants(meta, nb, gap_models, beta_map):
    fair = meta["fair"].astype(float)
    p_prior = compute_priors(meta)
    e_prior = p_prior - fair
    beta = compute_beta(meta["sport"], meta["market"], meta["side_yes"],
                        p_prior, beta_map)
    gh = gap_hat_for(meta, nb, gap_models)
    ask_real = np.clip(fair + gh + beta * np.maximum(e_prior, 0.0),
                       0.01, 0.99).astype(np.float32)
    gap_raw = meta["ask"].astype(float) - fair
    ask_san = np.where(gap_raw <= 0.0, ask_real, meta["ask"]).astype(np.float32)
    ask_san = np.clip(ask_san, 0.01, 0.99).astype(np.float32)
    return dict(ask_san=ask_san, ask_real=ask_real, gap_hat=gh.astype(np.float32))


# ---------------------------------------------------------------------------
# Data loading (read-only derived parquet only)
# ---------------------------------------------------------------------------
def clean_feature_dict(df, sport_map, market_map, fill_unseen=False):
    ask = pd.to_numeric(df["ask"], errors="coerce").astype(float).to_numpy()
    fair = pd.to_numeric(df["fair"], errors="coerce").astype(float).to_numpy()
    line = pd.to_numeric(df["line"], errors="coerce").astype(float).to_numpy()
    alt = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float).to_numpy()
    side_yes = (df["side"].astype(str).to_numpy() == "YES").astype(float)
    sp = df["sport"].astype(str)
    mk = df["market"].astype(str)
    if fill_unseen:
        sport_code = sp.map(sport_map).fillna(len(sport_map)).astype(float).to_numpy()
        market_code = mk.map(market_map).fillna(len(market_map)).astype(float).to_numpy()
    else:
        sport_code = sp.map(sport_map).astype(float).to_numpy()
        market_code = mk.map(market_map).astype(float).to_numpy()
    a_c = np.clip(ask, 1e-4, 1.0 - 1e-4)
    f_c = np.clip(fair, 1e-4, 1.0 - 1e-4)
    return {
        "ask": ask, "fair": fair, "line": line, "alt_dist": alt,
        "side_yes": side_yes, "sport_code": sport_code, "market_code": market_code,
        "logit_ask": np.log(a_c / (1.0 - a_c)),
        "logit_fair": np.log(f_c / (1.0 - f_c)),
        "ask_minus_fair": ask - fair, "fee_taker": fee_taker(ask),
    }


def load_historical():
    path = HERE / "fs_parlay_legs.parquet"
    schema = pq.read_schema(path).names
    fcols_all = [c for c in schema if c.startswith("f_")
                 and c not in ("f_p_model", "f_p_market")]
    use = ["leg_id", "sport", "season", "date", "gid", "market", "side",
           "line", "alt_dist", "ask", "fair", "hit", "price_source"] + fcols_all
    raw = pd.read_parquet(path, columns=use)
    raw["date"] = raw["date"].astype(str).str[:10]
    raw = raw[raw["sport"].isin(SPORTS)]
    raw = raw[raw["season"].isin(SEASONS)]
    raw = raw[raw["hit"].isin([0, 1])]
    raw = raw[raw["ask"].between(0.01, 0.995) & raw["fair"].between(0.005, 0.995)]
    raw = raw[~raw["date"].str[-5:].isin(EXCLUDED_MMDD)]
    raw = raw.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    fcols = [c for c in fcols_all if raw[c].notna().any()]
    sport_map = {s: i for i, s in enumerate(sorted(raw["sport"].astype(str).unique()))}
    market_map = {m: i for i, m in enumerate(sorted(raw["market"].astype(str).unique()))}
    b = clean_feature_dict(raw, sport_map, market_map)
    fmat = raw[fcols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    X_common = np.column_stack([b[k] for k in CLEAN_BASE_NAMES]).astype(np.float32)
    X_full = np.column_stack([X_common, fmat]).astype(np.float32)
    meta = dict(
        y=raw["hit"].astype(np.float32).to_numpy(),
        ask=raw["ask"].astype(np.float32).to_numpy(),
        fair=raw["fair"].astype(np.float32).to_numpy(),
        line=pd.to_numeric(raw["line"], errors="coerce").astype(np.float32).to_numpy(),
        alt=pd.to_numeric(raw["alt_dist"], errors="coerce").astype(np.float32).to_numpy(),
        side_yes=(raw["side"].astype(str).to_numpy() == "YES").astype(np.float32),
        date=raw["date"].astype(str).to_numpy(),
        gid=raw["gid"].astype(str).to_numpy(),
        gid_s=(raw["sport"].astype(str) + ":" + raw["gid"].astype(str)).to_numpy(),
        season=raw["season"].astype(str).to_numpy(),
        sport=raw["sport"].astype(str).to_numpy(),
        market=raw["market"].astype(str).to_numpy(),
        price_source=raw["price_source"].astype(str).to_numpy(),
        gid_raw=raw["gid"].astype(str).to_numpy(),
        f_prior_over=pd.to_numeric(raw["f_prior_over"], errors="coerce").astype(np.float32).to_numpy(),
        sport_code=b["sport_code"].astype(np.float32),
        market_code=b["market_code"].astype(np.float32),
    )
    stats = {
        "historical_rows_used": int(len(raw)),
        "full_features": int(X_full.shape[1]),
        "common_features": int(X_common.shape[1]),
        "valid_f_features": int(len(fcols)),
        "historical_date_min": str(meta["date"].min()),
        "historical_date_max": str(meta["date"].max()),
        "historical_sports": {s: int((meta["sport"] == s).sum()) for s in SPORTS},
        "historical_seasons": {s: int((meta["season"] == s).sum()) for s in SEASONS},
    }
    del raw
    gc.collect()
    log(f"historical rows={len(meta['y'])} full={X_full.shape[1]} common={X_common.shape[1]}")
    return dict(meta=meta, fmat=fmat, fcols=fcols, X_common=X_common, X_full=X_full,
                sport_map=sport_map, market_map=market_map, stats=stats)


def load_forward(sport_map, market_map):
    f = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    f["date"] = f["date"].astype(str).str[:10]
    f = f[f["sport"].isin(["NBA", "NHL"])]
    f = f[f["hit"].isin([0, 1])]
    f = f[f["ask"].between(0.01, 0.995) & f["fair"].between(0.005, 0.995)]
    f = f[f["date"] >= "2026-12-01"]
    f = f[~f["date"].str[-5:].isin(EXCLUDED_MMDD)]
    f = f.sort_values(["date", "gid", "player_key", "market", "side", "line"]).reset_index(drop=True)
    fwd_map = {
        "NBA": {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"},
        "NHL": {"points": "player_points"},
    }
    f["market_m"] = [fwd_map.get(sp, {}).get(mk, mk)
                     for sp, mk in zip(f["sport"].astype(str), f["market"].astype(str))]
    f["market"] = f["market_m"].astype(str)
    b = clean_feature_dict(f, sport_map, market_map, fill_unseen=True)
    X_common = np.column_stack([b[k] for k in CLEAN_BASE_NAMES]).astype(np.float32)
    meta = dict(
        y=f["hit"].astype(np.float32).to_numpy(),
        ask=f["ask"].astype(np.float32).to_numpy(),
        fair=f["fair"].astype(np.float32).to_numpy(),
        line=pd.to_numeric(f["line"], errors="coerce").astype(np.float32).to_numpy(),
        alt=pd.to_numeric(f["alt_dist"], errors="coerce").astype(np.float32).to_numpy(),
        side_yes=(f["side"].astype(str).to_numpy() == "YES").astype(np.float32),
        date=f["date"].astype(str).to_numpy(),
        gid=f["gid"].astype(str).to_numpy(),
        gid_s=(f["sport"].astype(str) + ":" + f["gid"].astype(str)).to_numpy(),
        season=f["season"].astype(str).to_numpy(),
        sport=f["sport"].astype(str).to_numpy(),
        market=f["market_m"].astype(str).to_numpy(),
        price_source=f["price_source"].astype(str).to_numpy(),
        gid_raw=f["gid"].astype(str).to_numpy(),
        f_prior_over=np.full(len(f), np.nan, dtype=np.float32),
        sport_code=b["sport_code"].astype(np.float32),
        market_code=b["market_code"].astype(np.float32),
    )
    stats = {
        "forward_f3_rows": int(len(f)),
        "forward_f3_sports": {s: int((meta["sport"] == s).sum())
                              for s in sorted(set(meta["sport"].tolist()))},
        "forward_f3_dates": {"min": str(meta["date"].min()),
                             "max": str(meta["date"].max()),
                             "n_unique": int(len(np.unique(meta["date"])))},
        "forward_f3_gids": int(len(np.unique(meta["gid"]))),
        "forward_ask_fair_mean_abs_diff": float(np.mean(np.abs(meta["ask"] - meta["fair"]))),
        "forward_ask_eq_fair_frac": float(
            (np.abs(meta["ask"] - meta["fair"]) < 1e-9).mean()),
    }
    log(f"forward rows={len(meta['y'])} sports={stats['forward_f3_sports']}")
    return dict(meta=meta, X_common=X_common, stats=stats)


def build_nbooks():
    nba = pd.read_parquet(HERE / "fs_nba_base.parquet",
                          columns=["gid", "stat", "line", "nbooks_all"]).rename(
        columns={"stat": "market", "nbooks_all": "nbooks"})
    nfl = pd.read_parquet(HERE / "fs_nfl_contracts_features.parquet",
                          columns=["gid", "market", "line", "books"]).rename(
        columns={"books": "nbooks"})
    nhl = pd.read_parquet(HERE / "fs_nhl_contracts_features.parquet",
                          columns=["gid", "market", "line", "books"]).rename(
        columns={"books": "nbooks"})
    out = {}
    for sp, df in [("NBA", nba), ("NFL", nfl), ("NHL", nhl)]:
        df = df[["gid", "market", "line", "nbooks"]].copy()
        df["gid"] = df["gid"].astype(str)
        df["market"] = df["market"].astype(str)
        df["line"] = pd.to_numeric(df["line"], errors="coerce").astype(float).round(3)
        df = df.drop_duplicates(["gid", "market", "line"], keep="first")
        out[sp] = df
    return out


def attach_nbooks(meta, nb_maps):
    n = len(meta["y"])
    nb = np.full(n, np.nan, dtype=np.float32)
    sport = meta["sport"]
    for sp, df in nb_maps.items():
        idx = np.where(sport == sp)[0]
        if len(idx) == 0:
            continue
        tmp = pd.DataFrame({
            "gid": meta["gid_raw"][idx],
            "market": meta["market"][idx],
            "line": np.round(meta["line"][idx].astype(float), 3),
            "idx": idx,
        })
        m = tmp.merge(df, on=["gid", "market", "line"], how="left", sort=False)
        nb[m["idx"].to_numpy()] = m["nbooks"].to_numpy(dtype=np.float32)
    return nb


# ---------------------------------------------------------------------------
# Feature builders
# ---------------------------------------------------------------------------
def make_spread_features(meta, ask_full, row_idx, fmat=None):
    fair = meta["fair"][row_idx].astype(float)
    ask = np.clip(ask_full[row_idx].astype(float), 1e-4, 1.0 - 1e-4)
    fair_c = np.clip(fair, 1e-4, 1.0 - 1e-4)
    line = meta["line"][row_idx].astype(float)
    alt = meta["alt"][row_idx].astype(float)
    side_yes = meta["side_yes"][row_idx].astype(float)
    sp_code = meta["sport_code"][row_idx].astype(float)
    mk_code = meta["market_code"][row_idx].astype(float)
    fee = fee_taker(ask)
    lf = np.log(fair_c / (1.0 - fair_c))
    la = np.log(ask / (1.0 - ask))
    Xb = np.column_stack([
        fair, lf, ask, la, ask - fair, fee, ask + fee, fair - ask,
        lf - la, line, alt, side_yes, sp_code, mk_code,
    ]).astype(np.float32)
    if fmat is not None:
        X = np.column_stack([Xb, fmat[row_idx]]).astype(np.float32)
        names = SPREAD_BASE_NAMES + [f"f{i}" for i in range(fmat.shape[1])]
    else:
        X = Xb
        names = list(SPREAD_BASE_NAMES)
    return X, names


# ---------------------------------------------------------------------------
# Neural residual network (FBQ-356 clean unweighted-BCE head)
# ---------------------------------------------------------------------------
class ResidualBlock(nn.Module):
    def __init__(self, width, dropout=NN_DROPOUT):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(width, width), nn.LayerNorm(width), nn.SiLU(), nn.Dropout(dropout),
            nn.Linear(width, width), nn.LayerNorm(width),
        )
        self.act = nn.SiLU()

    def forward(self, x):
        return self.act(x + 0.5 * self.net(x))


class ResidualLogitNet(nn.Module):
    def __init__(self, n_features, width=NN_WIDTH, dropout=NN_DROPOUT):
        super().__init__()
        self.input = nn.Sequential(nn.Linear(n_features, width), nn.LayerNorm(width), nn.SiLU())
        self.blocks = nn.Sequential(ResidualBlock(width, dropout), ResidualBlock(width, dropout))
        self.head = nn.Linear(width, 1)
        nn.init.zeros_(self.head.weight)
        nn.init.zeros_(self.head.bias)
        self.alpha_raw = nn.Parameter(torch.tensor(-0.54132485))

    def forward(self, x):
        residual = self.head(self.blocks(self.input(x))).squeeze(-1)
        alpha = F.softplus(self.alpha_raw)
        return alpha * residual


def nn_preprocessor(Xfit):
    Xf = np.asarray(Xfit, dtype=np.float64)
    Xf = np.where(np.isfinite(Xf), Xf, np.nan)
    med = np.nanmedian(Xf, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Z = np.where(np.isfinite(Xf), Xf, med)
    mu = Z.mean(axis=0)
    sd = Z.std(axis=0)
    sd = np.where(sd > 1e-6, sd, 1.0)
    return med, mu, sd


def apply_preprocessor(X, med, mu, sd):
    Z = np.asarray(X, dtype=np.float64)
    Z = np.where(np.isfinite(Z), Z, med)
    Z = np.clip((Z - mu) / sd, -8.0, 8.0)
    Z = np.where(np.isfinite(Z), Z, 0.0)
    assert np.all(np.isfinite(Z))
    return Z.astype(np.float32)


def predict_nn(model, Xpre, batch=65536):
    outs = []
    model.eval()
    with torch.no_grad():
        for i in range(0, len(Xpre), batch):
            xb = torch.tensor(Xpre[i:i + batch], dtype=torch.float32)
            outs.append(model(xb).numpy())
    return np.concatenate(outs) if outs else np.zeros(0, dtype=np.float32)


def train_resnet_bce(Xfit, yfit, off_fit, Xval, yval, off_val,
                     Xcal, off_cal, Xtest, off_test, seed):
    med, mu, sd = nn_preprocessor(Xfit)
    Xf = apply_preprocessor(Xfit, med, mu, sd)
    Xv = apply_preprocessor(Xval, med, mu, sd)
    Xc = apply_preprocessor(Xcal, med, mu, sd)
    Xt = apply_preprocessor(Xtest, med, mu, sd)
    torch.manual_seed(seed)
    torch.set_num_threads(4)
    model = ResidualLogitNet(Xf.shape[1]).cpu()
    opt = torch.optim.AdamW(model.parameters(), lr=NN_LR, weight_decay=NN_WD)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=NN_EPOCHS, eta_min=1e-5)
    tx = torch.tensor(Xf, dtype=torch.float32)
    ty = torch.tensor(yfit, dtype=torch.float32)
    to = torch.tensor(off_fit, dtype=torch.float32)
    vx = torch.tensor(Xv, dtype=torch.float32)
    vy = torch.tensor(yval, dtype=torch.float32)
    vo = torch.tensor(off_val, dtype=torch.float32)
    loader = DataLoader(
        TensorDataset(tx, ty, to), batch_size=NN_BATCH, shuffle=True,
        num_workers=0, generator=torch.Generator().manual_seed(seed),
    )
    best_loss = float("inf")
    best_epoch = 1
    best_state = None
    stale = 0
    for epoch in range(1, NN_EPOCHS + 1):
        model.train()
        for xb, yb, ob in loader:
            opt.zero_grad(set_to_none=True)
            loss = F.binary_cross_entropy_with_logits(ob + model(xb), yb)
            if not torch.isfinite(loss):
                raise RuntimeError("non-finite NN train loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        sched.step()
        model.eval()
        with torch.no_grad():
            vl = float(F.binary_cross_entropy_with_logits(vo + model(vx), vy).item())
        if not math.isfinite(vl):
            raise RuntimeError("non-finite NN val loss")
        if vl < best_loss - 1e-6:
            best_loss = vl
            best_epoch = epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
            if stale >= NN_PATIENCE:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    alpha = float(F.softplus(model.alpha_raw).item())
    zv = off_val + predict_nn(model, Xv)
    zc = off_cal + predict_nn(model, Xc)
    zt = off_test + predict_nn(model, Xt)
    pv = np.clip(sigmoid(zv), 1e-6, 1.0 - 1e-6)
    pc = np.clip(sigmoid(zc), 1e-6, 1.0 - 1e-6)
    pt = np.clip(sigmoid(zt), 1e-6, 1.0 - 1e-6)
    info = {
        "family": "residual_over_market_logit_resnet_mlp", "objective": "unweighted_bce",
        "alpha": alpha, "width": NN_WIDTH, "dropout": NN_DROPOUT,
        "weight_decay": NN_WD, "layer_norm": True, "residual_blocks": 2,
        "best_epoch": int(best_epoch), "epochs_max": NN_EPOCHS,
        "val_loss": float(best_loss), "optimizer": "AdamW_cosine",
        "grad_clip_norm": 1.0, "median_impute_standardize_clip8": True,
    }
    assert np.isfinite(best_loss) and np.all(np.isfinite(pv)) and np.all(np.isfinite(pc)) and np.all(np.isfinite(pt))
    return {"val": pv, "cal": pc, "test": pt, "info": info}


def lgbm_bce_grad_hess(z, y):
    p = sigmoid(z)
    return p - y, np.maximum(p * (1.0 - p), 1e-6)


def lgbm_bce_loss(z, y):
    p = np.clip(sigmoid(z), 1e-12, 1.0 - 1e-12)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def train_lgbm_bce(Xfit, yfit, off_fit, Xval, yval, off_val,
                   Xcal, off_cal, Xtest, off_test, seed):
    def fobj(preds, dset):
        yy = dset.get_label().astype(np.float64)
        zz = np.asarray(preds, dtype=np.float64)
        return lgbm_bce_grad_hess(zz, yy)

    def feval(preds, dset):
        yy = dset.get_label().astype(np.float64)
        zz = np.asarray(preds, dtype=np.float64)
        return "bce_val", float(np.mean(lgbm_bce_loss(zz, yy))), False

    best = None
    for lam in LGBM_LAMBDAS:
        params = dict(
            objective=fobj, metric="None", learning_rate=LGBM_LR,
            max_depth=3, num_leaves=7, min_child_samples=50,
            subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
            lambda_l2=lam, seed=seed, verbosity=-1, num_threads=4,
            deterministic=True, force_col_wise=True,
        )
        da = lgb.Dataset(Xfit, label=yfit, init_score=off_fit)
        dv = lgb.Dataset(Xval, label=yval, init_score=off_val, reference=da)
        m = lgb.train(params, da, num_boost_round=LGBM_ROUNDS, valid_sets=[dv],
                      feval=feval, callbacks=[lgb.early_stopping(20, verbose=False)])
        rounds = int(getattr(m, "best_iteration", 0) or 0)
        rounds = rounds if rounds > 0 else int(m.num_trees())
        zval = off_val + m.predict(Xval, raw_score=True, num_iteration=rounds)
        val_loss = float(np.mean(lgbm_bce_loss(zval, yval)))
        if best is None or val_loss < best[0]:
            best = (val_loss, lam, max(1, rounds), m)
    val_loss, lam, rounds, model = best
    zv = off_val + model.predict(Xval, raw_score=True, num_iteration=rounds)
    zc = off_cal + model.predict(Xcal, raw_score=True, num_iteration=rounds)
    zt = off_test + model.predict(Xtest, raw_score=True, num_iteration=rounds)
    pv = np.clip(sigmoid(zv), 1e-6, 1.0 - 1e-6)
    pc = np.clip(sigmoid(zc), 1e-6, 1.0 - 1e-6)
    pt = np.clip(sigmoid(zt), 1e-6, 1.0 - 1e-6)
    info = {
        "family": "residual_over_market_logit_lightgbm_bce", "objective": "unweighted_bce",
        "lambda_l2": float(lam), "rounds": int(rounds), "val_loss": float(val_loss),
        "init_score": "logit(fair)", "max_depth": 3, "num_leaves": 7,
        "learning_rate": LGBM_LR, "early_stopping_rounds": 20,
    }
    assert np.isfinite(val_loss) and np.all(np.isfinite(pv)) and np.all(np.isfinite(pc)) and np.all(np.isfinite(pt))
    return {"val": pv, "cal": pc, "test": pt, "info": info}


# ---------------------------------------------------------------------------
# FBQ-360 spread-weighted GBDT baseline (LightGBM monotone)
# ---------------------------------------------------------------------------
def fit_spread_lgbm(Xfit_san, yfit, Xval_san, yval, mono_idx, seed):
    m = Xfit_san.shape[1]
    mono = [0] * m
    for j in mono_idx:
        if j < m:
            mono[j] = 1

    def fit_one(Xf, w, Xv, sd):
        params = dict(
            objective="binary", metric="binary_logloss", learning_rate=SP_LGB_LR,
            max_depth=3, num_leaves=7, min_child_samples=50,
            subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
            lambda_l2=10.0, seed=sd, verbosity=-1, num_threads=2,
            deterministic=True, force_col_wise=True,
            monotone_constraints=mono,
        )
        da = lgb.Dataset(Xf, label=yfit, weight=w)
        dv = lgb.Dataset(Xv, label=yval, reference=da)
        model = lgb.train(params, da, num_boost_round=SP_LGB_ROUNDS, valid_sets=[dv],
                          callbacks=[lgb.early_stopping(20, verbose=False)])
        rounds = max(1, int(model.best_iteration or model.num_trees()))
        return model, rounds

    ones = np.ones(len(yfit), dtype=np.float32)
    ref_model, ref_rounds = fit_one(Xfit_san, ones, Xval_san, seed + 17)
    p_ref = np.clip(ref_model.predict(Xfit_san), 1e-6, 1.0 - 1e-6).astype(float)
    return dict(ref_model=ref_model, ref_rounds=ref_rounds, p_ref=p_ref,
                fit_one=fit_one, mono_idx=mono_idx)


def predict_spread(model, X):
    return np.clip(model.predict(X), 1e-6, 1.0 - 1e-6).astype(np.float32)


# ---------------------------------------------------------------------------
# Train-only post-hoc calibrators + conformal LCB + Venn-Abers + H4
# ---------------------------------------------------------------------------
def _nll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def calibrate_temperature(raw_fit, y_fit, raw_list):
    z_fit = logit(raw_fit)
    y_fit = np.asarray(y_fit, float)

    def obj(a):
        return _nll(sigmoid(a * z_fit), y_fit)

    res = minimize_scalar(obj, bounds=(0.05, 20.0), method="bounded")
    a = float(res.x)
    outs = [np.clip(sigmoid(a * logit(np.asarray(rt, float))), 1e-6, 1.0 - 1e-6)
            for rt in raw_list]
    return outs, {"a": a, "temperature": 1.0 / max(a, 1e-9)}


def calibrate_beta(raw_fit, y_fit, raw_list):
    p_fit = np.clip(np.asarray(raw_fit, float), 1e-6, 1.0 - 1e-6)
    y_fit = np.asarray(y_fit, float)
    lp = np.log(p_fit)
    lq = np.log(1.0 - p_fit)

    def obj(theta):
        a, b, c = theta
        return _nll(sigmoid(a * lp + b * lq + c), y_fit) + 1e-4 * (a * a + b * b)

    res = minimize(obj, x0=np.array([1.0, 1.0, 0.0]), method="L-BFGS-B",
                   bounds=[(0.0, 30.0), (0.0, 30.0), (-30.0, 30.0)])
    a, b, c = map(float, res.x)
    outs = []
    for rt in raw_list:
        pt = np.clip(np.asarray(rt, float), 1e-6, 1.0 - 1e-6)
        outs.append(np.clip(sigmoid(a * np.log(pt) + b * np.log(1.0 - pt) + c),
                            1e-6, 1.0 - 1e-6))
    return outs, {"a": a, "b": b, "c": c}


def conformal_lcb_q(p_conf, y_conf, alpha):
    r = np.asarray(y_conf, float) - np.asarray(p_conf, float)
    n = len(r)
    if n == 0:
        return 0.0
    k = min(n, max(1, int(math.ceil((n + 1) * (1.0 - alpha)))))
    return float(np.sort(r)[k - 1])


def venn_abers_lower(cal_scores, cal_y, test_scores):
    """Exact inductive Venn-Abers lower bound p0 for binary responses.

    Sort calibration points by score. For a test score with k calibration points
    <= score, insert the test point with hypothetical label 0 at position k and
    refit isotonic regression on the full sequence. The fitted value at the test
    point has the min-max form
      p0(k) = max_{0<=u<=k} min_{v>=k} (S_v - S_u)/(v-u+1),
    where S_m is the cumulative calibration label sum; computed exactly in O(n^2)
    vectorized over calibration rows.
    """
    order = np.argsort(cal_scores, kind="mergesort")
    s = np.asarray(cal_scores, float)[order]
    y = np.asarray(cal_y, float)[order]
    n = len(s)
    S = np.concatenate([[0.0], np.cumsum(y)])
    p0 = np.zeros(n + 1, dtype=float)
    for u in range(n + 1):
        v = np.arange(u, n + 1)
        A = (S[v] - S[u]) / (v - u + 1.0)
        B = np.minimum.accumulate(A[::-1])[::-1]
        p0[u:] = np.maximum(p0[u:], B)
    ks = np.searchsorted(s, np.asarray(test_scores, float), side="right")
    return np.clip(p0[ks], 0.0, 1.0)


def fit_h4(p_base_fit, y_fit, fair_fit, gap_hat_fit, fee_kind="taker"):
    r = logit(p_base_fit) - logit(fair_fit)
    lf = logit(fair_fit)
    y = np.asarray(y_fit, float)
    ask_hat = np.clip(fair_fit + gap_hat_fit, 0.01, 0.99)
    fee = FEE_FN[fee_kind](ask_hat)
    c = np.clip(ask_hat + fee, 0.01, 0.999)
    wwin = 1.0 / c - 1.0

    def loss(theta):
        A, logT = theta
        T = float(np.exp(logT))
        z = (lf + A * r) / T
        p = sigmoid(z)
        k = KELLY_FRAC * (p - c) / (1.0 - c)
        kpos = np.logaddexp(0.0, k / KELLY_TEMP) * KELLY_TEMP
        f = KELLY_CAP * np.tanh(kpos / KELLY_CAP)
        rnet = y * wwin - (1.0 - y)
        lw = -np.mean(np.log(np.clip(1.0 + f * rnet, 1e-6, 1e6)))
        reg = 1e-4 * ((A - 1.0) ** 2 + logT ** 2)
        return float(lw + reg)

    res = minimize(loss, x0=np.array([1.0, 0.0]), method="L-BFGS-B",
                   bounds=[(0.0, 3.0), (math.log(0.1), math.log(10.0))])
    A = float(res.x[0])
    T = float(np.exp(res.x[1]))
    return dict(alpha_res=A, T=T, loss=float(res.fun),
                success=bool(res.success), fee_kind=fee_kind)


def apply_h4(p_base, fair, A, T):
    return np.clip(sigmoid((logit(fair) + A * (logit(p_base) - logit(fair))) / T),
                   1e-6, 1.0 - 1e-6)


def score_metrics(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    edges = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for i in range(10):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p < hi) if i < 9 else (p >= lo) & (p <= hi + 1e-12)
        if np.any(m):
            ece += (m.sum() / len(p)) * abs(float(y[m].mean() - p[m].mean()))
    return brier, ll, float(ece)


# ---------------------------------------------------------------------------
# Clustered bootstrap helpers
# ---------------------------------------------------------------------------
class BootCluster:
    def __init__(self, keys, seed):
        codes, uniq = pd.factorize(pd.Series(keys).astype(str), sort=False)
        self.codes = np.asarray(codes, dtype=np.int64)
        self.C = int(len(uniq))
        rng = np.random.default_rng(seed)
        self.W = rng.multinomial(self.C, np.full(self.C, 1.0 / self.C),
                                 size=B).astype(np.float32)


def summarize_boot_vector(b, positive_edge, min_valid_frac=0.25):
    b = np.asarray(b, float)
    valid = np.isfinite(b)
    if len(b) == 0 or valid.mean() < min_valid_frac:
        return None, None, None
    b = b[valid]
    lo, hi = np.percentile(b, [2.5, 97.5])
    if positive_edge:
        p = float((np.sum(b <= 0.0) + 1) / (len(b) + 1))
    else:
        p = float((np.sum(b >= 0.0) + 1) / (len(b) + 1))
    return [float(lo), float(hi)], p, float(np.mean(b))


def boot_ratio_matrix(W, net_cluster, stake_cluster):
    num = W @ net_cluster
    den = W @ stake_cluster
    return np.divide(num, den, out=np.full(num.shape, np.nan), where=den > 1e-12)


def register_test(holder, meta, pval, cluster):
    td = dict(meta)
    td["cluster"] = cluster
    td["p_raw"] = None if pval is None or not math.isfinite(pval) else float(pval)
    ALL_TESTS.append(td)
    ATTACH.append((len(ALL_TESTS) - 1, holder, cluster))


def bh_holm(rows):
    valid = [i for i, r in enumerate(rows)
             if r.get("p_raw") is not None and math.isfinite(r["p_raw"])]
    if not valid:
        return
    p = np.array([rows[i]["p_raw"] for i in valid], dtype=float)
    n = len(p)
    order = np.argsort(p, kind="mergesort")
    ps = p[order]
    bh = np.minimum.accumulate((ps * n / np.arange(1, n + 1))[::-1])[::-1]
    holm = np.maximum.accumulate(np.minimum(1.0, ps * (n - np.arange(n))))
    for rank, pos in enumerate(order):
        rows[valid[pos]]["bh_q"] = float(min(1.0, bh[rank]))
        rows[valid[pos]]["holm_p"] = float(min(1.0, holm[rank]))


# ---------------------------------------------------------------------------
# Evaluation of one fold's OOS predictions
# ---------------------------------------------------------------------------
def evaluate_fold(fold_name, y_te, date_te, gid_te, sport_te, fair_te, gap_hat_te,
                  ask_by_scen, head_probs, head_taus, p_base_te,
                  baseline_probs, scenarios, primary_scen, seed):
    date_boot = BootCluster(date_te, seed + 1)
    gid_boot = BootCluster(gid_te, seed + 2)
    C_date, C_gid = date_boot.C, gid_boot.C
    n = len(y_te)
    gap_cost = np.clip(fair_te + gap_hat_te, 0.01, 0.99)
    out = {"fold": fold_name, "n_test": int(n), "scenarios": {}}

    for scen in scenarios:
        ask_scen = np.clip(np.asarray(ask_by_scen[scen], float), 0.01, 0.99)
        out["scenarios"][scen] = {}
        for fee in FEES:
            fee_fn = FEE_FN[fee]
            cost_real = ask_scen + fee_fn(ask_scen)
            cost_hat = gap_cost + fee_fn(gap_cost)
            profits = {}
            caps = {}
            trades = {}
            n_traded = {}
            roi_point = {}
            for name in HEAD_NAMES:
                p = head_probs[name]
                tau = head_taus[name]
                tr = (p - cost_hat) >= tau
                pr = np.where(tr, y_te - cost_real, 0.0)
                cp = np.where(tr, cost_real, 0.0)
                trades[name], profits[name], caps[name] = tr, pr, cp
                n_traded[name] = int(tr.sum())
                den = float(cp.sum())
                roi_point[name] = float(pr.sum() / den) if n_traded[name] > 0 and den > 0 else None
            for base in BASELINES:
                p = baseline_probs[base][scen]
                tr = p > cost_real
                pr = np.where(tr, y_te - cost_real, 0.0)
                cp = np.where(tr, cost_real, 0.0)
                trades[base], profits[base], caps[base] = tr, pr, cp
                n_traded[base] = int(tr.sum())
                den = float(cp.sum())
                roi_point[base] = float(pr.sum() / den) if n_traded[base] > 0 and den > 0 else None

            S = len(STRATEGIES)
            NetC_date = np.zeros((C_date, S), dtype=np.float64)
            StkC_date = np.zeros((C_date, S), dtype=np.float64)
            NetC_gid = np.zeros((C_gid, S), dtype=np.float64)
            StkC_gid = np.zeros((C_gid, S), dtype=np.float64)
            for s, name in enumerate(STRATEGIES):
                NetC_date[:, s] = np.bincount(date_boot.codes, weights=profits[name],
                                              minlength=C_date)
                StkC_date[:, s] = np.bincount(date_boot.codes, weights=caps[name],
                                              minlength=C_date)
                NetC_gid[:, s] = np.bincount(gid_boot.codes, weights=profits[name],
                                             minlength=C_gid)
                StkC_gid[:, s] = np.bincount(gid_boot.codes, weights=caps[name],
                                             minlength=C_gid)
            boot_d = boot_ratio_matrix(date_boot.W, NetC_date, StkC_date)
            boot_g = boot_ratio_matrix(gid_boot.W, NetC_gid, StkC_gid)
            sindex = {name: i for i, name in enumerate(STRATEGIES)}

            strat_recs = {}
            for s, name in enumerate(STRATEGIES):
                enough = n_traded[name] >= MIN_N_TRADED
                rec = {"strategy": name, "n_traded": n_traded[name],
                       "roi": roi_point[name],
                       "ci_date": None, "p_date": None,
                       "ci_gid": None, "p_gid": None,
                       "multiplicity_eligible": bool(enough)}
                if enough:
                    ci, pv, _ = summarize_boot_vector(boot_d[:, s], positive_edge=True)
                    rec["ci_date"], rec["p_date"] = ci, pv
                    ci, pv, _ = summarize_boot_vector(boot_g[:, s], positive_edge=True)
                    rec["ci_gid"], rec["p_gid"] = ci, pv
                strat_recs[name] = rec
                if enough:
                    meta = dict(kind="roi_abs", fold=fold_name, scenario=scen,
                                fee=fee, slice="ALL", strategy=name,
                                estimate=roi_point[name])
                    register_test(rec, meta, rec["p_date"], "date")
                    register_test(rec, meta, rec["p_gid"], "gid")

            paired = {}
            for head in HEAD_NAMES:
                paired[head] = {}
                for base in BASELINES:
                    eligible = (n_traded[head] >= MIN_N_TRADED
                                and n_traded[base] >= MIN_N_TRADED
                                and roi_point[head] is not None
                                and roi_point[base] is not None)
                    diff_point = (roi_point[head] - roi_point[base]) if eligible else None
                    prec = {"head": head, "baseline": base, "diff": diff_point,
                            "ci_date": None, "p_date": None,
                            "ci_gid": None, "p_gid": None,
                            "multiplicity_eligible": bool(eligible)}
                    if eligible:
                        sa, sb = sindex[head], sindex[base]
                        dd = boot_d[:, sa] - boot_d[:, sb]
                        ci, pv, _ = summarize_boot_vector(dd, positive_edge=True)
                        prec["ci_date"], prec["p_date"] = ci, pv
                        dg = boot_g[:, sa] - boot_g[:, sb]
                        ci, pv, _ = summarize_boot_vector(dg, positive_edge=True)
                        prec["ci_gid"], prec["p_gid"] = ci, pv
                        meta = dict(kind="roi_diff", fold=fold_name, scenario=scen,
                                    fee=fee, slice="ALL", head=head, baseline=base,
                                    estimate=diff_point)
                        register_test(prec, meta, prec["p_date"], "date")
                        register_test(prec, meta, prec["p_gid"], "gid")
                    paired[head][f"vs_{base}"] = prec

            # descriptive per-sport point ROI for primary scenario / taker fee
            per_sport = None
            if scen == primary_scen and fee == "taker":
                per_sport = {}
                for sl in ["ALL"] + SPORTS:
                    m = np.ones(n, dtype=bool) if sl == "ALL" else (sport_te == sl)
                    per_sport[sl] = {}
                    for name in STRATEGIES:
                        nt = int(trades[name][m].sum())
                        den = float(caps[name][m].sum())
                        r = float(profits[name][m].sum() / den) if nt > 0 and den > 0 else None
                        per_sport[sl][name] = {"n_traded": nt, "roi": r}

            out["scenarios"][scen][fee] = {
                "strategies": strat_recs, "paired": paired,
                "per_sport_point": per_sport,
            }
    return out


# ---------------------------------------------------------------------------
# Fold runner
# ---------------------------------------------------------------------------
def make_split_indices(train_idx, date_arr):
    days = np.unique(date_arr[train_idx])
    days.sort()
    n_days = len(days)
    i70 = max(1, int(math.floor(n_days * 0.70)))
    i85 = min(max(i70 + 1, int(math.floor(n_days * 0.85))), n_days - 1)
    fit_days = set(days[:i70])
    val_days = set(days[i70:i85])
    cal_days = set(days[i85:])
    dtr = date_arr[train_idx]
    fit_idx = cap_indices(train_idx[np.isin(dtr, list(fit_days))], CAP_FIT)
    val_idx = cap_indices(train_idx[np.isin(dtr, list(val_days))], CAP_VAL)
    cal_idx = cap_indices(train_idx[np.isin(dtr, list(cal_days))], CAP_CAL)
    n_cal_fit = max(1, len(cal_idx) // 2)
    if n_cal_fit >= len(cal_idx):
        n_cal_fit = max(1, len(cal_idx) - 1)
    return fit_idx, val_idx, cal_idx, n_cal_fit


def make_spread_fit_val(train_idx, date_arr):
    days = np.unique(date_arr[train_idx])
    days.sort()
    i80 = min(max(1, int(math.floor(len(days) * 0.80))), len(days) - 1)
    fit_days = set(days[:i80])
    val_days = set(days[i80:])
    dtr = date_arr[train_idx]
    fit_idx = cap_indices(train_idx[np.isin(dtr, list(fit_days))], SP_CAP_FIT)
    val_idx = cap_indices(train_idx[np.isin(dtr, list(val_days))], SP_CAP_VAL)
    return fit_idx, val_idx


def run_fold(fold_name, train_seasons, test_season, hist, nb_hist,
             fwd, nb_fwd, beta_maps, full_features):
    log(f"=== {fold_name} train={train_seasons} full_features={full_features} ===")
    meta = hist["meta"]
    Xmat = hist["X_full"] if full_features else hist["X_common"]
    fmat = hist["fmat"] if full_features else None
    is_fwd = fwd is not None
    if is_fwd:
        te_meta = fwd["meta"]
        train_mask = np.isin(meta["season"], SEASONS)
        te_idx = np.arange(len(te_meta["y"]))
        Xtest_clean = fwd["X_common"]
        fmat_test = None
    else:
        te_meta = meta
        train_mask = np.isin(meta["season"], train_seasons)
        te_idx = np.where(meta["season"] == test_season)[0]
        Xtest_clean = Xmat[te_idx]
        fmat_test = fmat
    tr_idx = np.where(train_mask)[0]
    assert len(tr_idx) > 0 and len(te_idx) > 0
    if is_fwd:
        assert max(meta["date"][tr_idx]) < min(te_meta["date"][te_idx]), "F3 date order fail"
        assert len(set(meta["gid_s"][tr_idx]) & set(te_meta["gid_s"][te_idx])) == 0, "F3 gid overlap"
        assert len(set(meta["gid_raw"][tr_idx]) & set(te_meta["gid_raw"][te_idx])) == 0, "F3 raw gid overlap"
        assert len(set(meta["date"][tr_idx]) & set(te_meta["date"][te_idx])) == 0, "F3 date overlap"
    else:
        assert max(meta["date"][tr_idx]) < min(te_meta["date"][te_idx]), f"{fold_name} date order fail"
        assert len(set(meta["gid_s"][tr_idx]) & set(te_meta["gid_s"][te_idx])) == 0, f"{fold_name} gid overlap"
        assert len(set(meta["gid_raw"][tr_idx]) & set(te_meta["gid_raw"][te_idx])) == 0, f"{fold_name} raw gid overlap"
        assert len(set(meta["date"][tr_idx]) & set(te_meta["date"][te_idx])) == 0, f"{fold_name} date overlap"

    fit_idx, val_idx, cal_idx, n_cal_fit = make_split_indices(tr_idx, meta["date"])
    assert len(fit_idx) > 0 and len(val_idx) > 0 and len(cal_idx) >= 2
    log(f"{fold_name} train={len(tr_idx)} fit={len(fit_idx)} val={len(val_idx)} "
        f"cal={len(cal_idx)} test={len(te_idx)}")

    # gap model and gap_hat
    gap_models = fit_gap_model(meta, nb_hist, SEASONS if is_fwd else train_seasons,
                               meta["ask"])
    beta_key = "F1_train" if fold_name == "F1" else "F2_train"
    beta_map = beta_maps[beta_key]
    ask_var = compute_ask_variants(meta, nb_hist, gap_models, beta_map)
    ask_san = ask_var["ask_san"]
    gap_hat_hist = gap_hat_for(meta, nb_hist, gap_models)
    if is_fwd:
        gap_hat_test = gap_hat_for(te_meta, nb_fwd, gap_models)
    else:
        gap_hat_test = gap_hat_hist[te_idx]

    # clean base ensemble (FBQ-356 residual ResNet + residual LGBM, unweighted BCE)
    off = logit(meta["fair"])
    yfit = meta["y"][fit_idx].astype(float)
    yval = meta["y"][val_idx].astype(float)
    ycal = meta["y"][cal_idx].astype(float)
    off_fit, off_val, off_cal = off[fit_idx], off[val_idx], off[cal_idx]
    off_test = logit(te_meta["fair"][te_idx])
    t1 = time.time()
    nn_res = train_resnet_bce(
        Xmat[fit_idx], yfit, off_fit, Xmat[val_idx], yval, off_val,
        Xmat[cal_idx], off_cal, Xtest_clean, off_test,
        stable_seed(f"{fold_name}_nn_bce"))
    log(f"{fold_name} nn_bce val={nn_res['info']['val_loss']:.5f} "
        f"alpha={nn_res['info']['alpha']:.4f} time={time.time()-t1:.1f}s")
    t1 = time.time()
    lgb_res = train_lgbm_bce(
        Xmat[fit_idx], yfit, off_fit, Xmat[val_idx], yval, off_val,
        Xmat[cal_idx], off_cal, Xtest_clean, off_test,
        stable_seed(f"{fold_name}_lgbm_bce"))
    log(f"{fold_name} lgbm_bce val={lgb_res['info']['val_loss']:.5f} "
        f"lam={lgb_res['info']['lambda_l2']:.0f} rounds={lgb_res['info']['rounds']} "
        f"time={time.time()-t1:.1f}s")
    p_base_val = np.clip(0.5 * nn_res["val"] + 0.5 * lgb_res["val"], 1e-6, 1.0 - 1e-6)
    p_base_cal = np.clip(0.5 * nn_res["cal"] + 0.5 * lgb_res["cal"], 1e-6, 1.0 - 1e-6)
    p_base_test = np.clip(0.5 * nn_res["test"] + 0.5 * lgb_res["test"], 1e-6, 1.0 - 1e-6)

    # post-hoc calibrators fit on chronological first half of cal block
    y_cal_fit = ycal[:n_cal_fit]
    y_cal_conf = ycal[n_cal_fit:]
    p_cal_fit = p_base_cal[:n_cal_fit]
    p_cal_conf = p_base_cal[n_cal_fit:]
    (p_temp_conf, p_temp_test), temp_info = calibrate_temperature(
        p_cal_fit, y_cal_fit, [p_cal_conf, p_base_test])
    (p_beta_conf, p_beta_test), beta_info = calibrate_beta(
        p_cal_fit, y_cal_fit, [p_cal_conf, p_base_test])
    lcb_info = {}
    p_lcb_test = {}
    for alpha in [0.10, 0.20]:
        q = conformal_lcb_q(p_beta_conf, y_cal_conf, alpha)
        lcb_info[f"alpha_{alpha}"] = {
            "q_residual": float(q), "n_cal_conf": int(len(y_cal_conf)),
            "alpha": alpha,
            "conformal_coverage": float(np.mean(
                (y_cal_conf - p_beta_conf) <= q + 1e-12)),
        }
        p_lcb_test[alpha] = np.clip(p_beta_test - q, 0.0, 1.0)
    p_low_test = venn_abers_lower(p_cal_fit, y_cal_fit, p_base_test)
    fair_val = meta["fair"][val_idx].astype(float)
    gap_val = gap_hat_hist[val_idx]
    h4_info = fit_h4(p_base_val, yval, fair_val, gap_val, fee_kind="taker")
    p_h4_test = apply_h4(p_base_test, te_meta["fair"][te_idx].astype(float),
                         h4_info["alpha_res"], h4_info["T"])
    log(f"{fold_name} posthoc temp_a={temp_info['a']:.3f} "
        f"beta=({beta_info['a']:.2f},{beta_info['b']:.2f},{beta_info['c']:.2f}) "
        f"h4=({h4_info['alpha_res']:.3f},{h4_info['T']:.3f})")

    head_probs = {
        "H1_tau0.01": p_temp_test,
        "H1_tau0.02": p_temp_test,
        "H1_tau0.03": p_temp_test,
        "H2_a0.10": p_lcb_test[0.10],
        "H2_a0.20": p_lcb_test[0.20],
        "H3_venn": p_low_test,
        "H4_utility": p_h4_test,
    }
    head_taus = {h: HEAD_CFG[h]["tau"] for h in HEAD_NAMES}

    # FBQ-360 spread-weighted GBDT baseline
    sp_fit_idx, sp_val_idx = make_spread_fit_val(tr_idx, meta["date"])
    Xsp_fit, sp_names = make_spread_features(meta, ask_san, sp_fit_idx, fmat)
    Xsp_val, _ = make_spread_features(meta, ask_san, sp_val_idx, fmat)
    y_sp_fit = meta["y"][sp_fit_idx].astype(float)
    y_sp_val = meta["y"][sp_val_idx].astype(float)
    mono_idx = [1, 10]
    if full_features:
        for j, c in enumerate(hist["fcols"]):
            if c == "f_z":
                mono_idx.append(len(SPREAD_BASE_NAMES) + j)
                break
    t1 = time.time()
    sp_seed = stable_seed(f"{fold_name}_spread")
    sp_fit = fit_spread_lgbm(Xsp_fit, y_sp_fit, Xsp_val, y_sp_val, mono_idx, sp_seed)
    ask_san_fit = ask_san[sp_fit_idx].astype(float)
    fair_fit_sp = meta["fair"][sp_fit_idx].astype(float)
    fee_fit_sp = fee_taker(ask_san_fit)
    gap_fit_sp = ask_san_fit - fair_fit_sp
    abs_edge = np.abs(sp_fit["p_ref"] - ask_san_fit)
    clear_spread = abs_edge >= (fee_fit_sp + gap_fit_sp)
    w_spread = (1.0 + 2.0 * clear_spread).astype(np.float32)
    sp_model, sp_rounds = sp_fit["fit_one"](Xsp_fit, w_spread, Xsp_val, sp_seed)
    # FBQ-360 raw unweighted-BCE GBDT baseline (bce_raw_unsanitized): direct
    # residual-over-market-logit monotone LightGBM on raw ask features, unweighted BCE.
    Xsp_fit_raw, _ = make_spread_features(meta, meta["ask"], sp_fit_idx, fmat)
    Xsp_val_raw, _ = make_spread_features(meta, meta["ask"], sp_val_idx, fmat)
    ones_fit = np.ones(len(y_sp_fit), dtype=np.float32)
    raw_model, raw_rounds = sp_fit["fit_one"](
        Xsp_fit_raw, ones_fit, Xsp_val_raw, sp_seed + 31)
    log(f"{fold_name} spread_lgbm ref_rounds={sp_fit['ref_rounds']} "
        f"rounds={sp_rounds} clear_frac={float(clear_spread.mean()):.3f} "
        f"raw_bce_rounds={raw_rounds} time={time.time()-t1:.1f}s")

    # test scenario arrays
    fair_te = te_meta["fair"][te_idx].astype(float)
    if is_fwd:
        scenarios = ["f3_actual", "gap_q50", "gap_q75", "gap_q90"]
        primary_scen = "f3_actual"
        ask_by_scen = {"f3_actual": te_meta["ask"][te_idx].astype(float)}
        for scen, g in GAP_STRESS.items():
            ask_by_scen[scen] = np.clip(fair_te + g, 0.01, 0.99)
        ask_full_by_scen = {"f3_actual": te_meta["ask"].astype(float)}
        for scen, g in GAP_STRESS.items():
            ask_full_by_scen[scen] = np.clip(
                te_meta["fair"].astype(float) + g, 0.01, 0.99)
    else:
        scenarios = ["gap_q50", "gap_q75", "gap_q90"]
        primary_scen = "gap_q50"
        ask_by_scen = {scen: np.clip(fair_te + g, 0.01, 0.99)
                       for scen, g in GAP_STRESS.items()}
        ask_full_by_scen = {scen: np.clip(meta["fair"].astype(float) + g, 0.01, 0.99)
                            for scen, g in GAP_STRESS.items()}

    baseline_probs = {"raw_bce": {}, "fbq360_spread": {}}
    for scen in scenarios:
        Xte_sp, _ = make_spread_features(te_meta, ask_full_by_scen[scen], te_idx, fmat_test)
        baseline_probs["fbq360_spread"][scen] = predict_spread(sp_model, Xte_sp).astype(float)
        baseline_probs["raw_bce"][scen] = predict_spread(raw_model, Xte_sp).astype(float)

    # score diagnostics
    score_diag = {}
    for label, p in [("base_ensemble", p_base_test),
                     ("temp_calibrated", p_temp_test),
                     ("beta_calibrated", p_beta_test),
                     ("venn_lower", p_low_test),
                     ("h4_utility", p_h4_test)]:
        b, ll, ece = score_metrics(te_meta["y"][te_idx].astype(float), p)
        score_diag[label] = {"brier": b, "log_loss": ll, "ece10": ece}

    y_te = te_meta["y"][te_idx].astype(float)
    date_te = te_meta["date"][te_idx]
    gid_te = te_meta["gid_s"][te_idx]
    sport_te = te_meta["sport"][te_idx]
    ev = evaluate_fold(
        fold_name, y_te, date_te, gid_te, sport_te, fair_te, gap_hat_test,
        ask_by_scen, head_probs, head_taus, p_base_test, baseline_probs,
        scenarios, primary_scen,
        stable_seed(f"{fold_name}_boot"))

    res = {
        "fold": fold_name,
        "train_seasons": list(train_seasons),
        "test_season": test_season,
        "n_train": int(len(tr_idx)), "n_fit": int(len(fit_idx)),
        "n_val": int(len(val_idx)), "n_cal": int(len(cal_idx)),
        "n_cal_fit": int(n_cal_fit), "n_cal_conf": int(len(cal_idx) - n_cal_fit),
        "n_test": int(len(te_idx)),
        "gid_overlap": 0, "date_overlap": 0, "date_order_ok": True,
        "train_date_min": str(meta["date"][tr_idx].min()),
        "train_date_max": str(meta["date"][tr_idx].max()),
        "test_date_min": str(te_meta["date"][te_idx].min()),
        "test_date_max": str(te_meta["date"][te_idx].max()),
        "test_by_sport": {s: int((sport_te == s).sum()) for s in SPORTS if (sport_te == s).any()},
        "zero_markup_frac_train": float(
            (meta["ask"][tr_idx].astype(float) - meta["fair"][tr_idx].astype(float) <= 0).mean()),
        "gap_models": gap_models,
        "model_info": {"nn_bce": nn_res["info"], "lgbm_bce": lgb_res["info"],
                       "spread_lgbm": {
                           "ref_rounds": sp_fit["ref_rounds"], "rounds": int(sp_rounds),
                           "clear_spread_frac": float(clear_spread.mean()),
                           "w_spread_mean": float(w_spread.mean()),
                           "monotone_idx": mono_idx},
                       "raw_bce_gbdt_rounds": int(raw_rounds)},
        "calibrator_params": {"temperature": temp_info, "beta": beta_info,
                              "conformal_lcb": lcb_info, "h4_utility": h4_info},
        "score_diagnostics": score_diag,
        "scenarios": ev["scenarios"],
    }
    log(f"{fold_name} done")
    return res


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def get_strat(res, scen, fee, name):
    return res["scenarios"].get(scen, {}).get(fee, {}).get("strategies", {}).get(name)


def get_pair(res, scen, fee, head, base):
    return (res["scenarios"].get(scen, {}).get(fee, {})
            .get("paired", {}).get(head, {}).get(f"vs_{base}"))


def abs_pass(rec):
    if not rec:
        return False
    if rec.get("n_traded", 0) < MIN_N_TRADED or rec.get("roi") is None or rec["roi"] <= 0:
        return False
    for c in CLUSTERS:
        ci = rec.get(f"ci_{c}")
        q = rec.get(f"bh_q_{c}")
        if ci is None or ci[0] <= 0 or q is None or q > 0.05:
            return False
    return True


def pair_pass(rec):
    if not rec:
        return False
    if rec.get("diff") is None or rec["diff"] <= 0:
        return False
    for c in CLUSTERS:
        ci = rec.get(f"ci_{c}")
        q = rec.get(f"bh_q_{c}")
        if ci is None or ci[0] <= 0 or q is None or q > 0.05:
            return False
    return True


def brief_pair(rec):
    if not rec:
        return None
    return {k: rec.get(k) for k in
            ["diff", "ci_date", "ci_gid", "bh_q_date", "bh_q_gid",
             "holm_p_date", "holm_p_gid"]}


def brief_abs(rec):
    if not rec:
        return None
    return {k: rec.get(k) for k in
            ["n_traded", "roi", "ci_date", "ci_gid", "bh_q_date", "bh_q_gid",
             "holm_p_date", "holm_p_gid"]}


def evaluate_gates(results):
    fix_cells = []
    for head in HEAD_NAMES:
        for fee in FEES:
            ok = True
            detail = {}
            for fn in ["F1", "F2"]:
                res = results[fn]
                hs = get_strat(res, "gap_q50", fee, head)
                raw = get_pair(res, "gap_q50", fee, head, "raw_bce")
                spr = get_pair(res, "gap_q50", fee, head, "fbq360_spread")
                if (not hs or hs.get("n_traded", 0) < MIN_N_TRADED
                        or not pair_pass(raw) or not pair_pass(spr)):
                    ok = False
                    break
                detail[fn] = {
                    "head_abs": brief_abs(hs),
                    "vs_raw_bce": brief_pair(raw),
                    "vs_fbq360_spread": brief_pair(spr),
                }
            if ok:
                fix_cells.append({"head": head, "fee": fee, "f1f2_q50": detail})

    edge_cells = []
    for fc in fix_cells:
        head = fc["head"]
        for fee in FEES:
            f1 = get_strat(results["F1"], "gap_q50", fee, head)
            f2 = get_strat(results["F2"], "gap_q50", fee, head)
            f3 = get_strat(results["F3"], "f3_actual", fee, head)
            if not (abs_pass(f1) and abs_pass(f2)):
                continue
            if f3 is None or f3.get("roi") is None or f3["roi"] < 0:
                continue
            edge_cells.append({
                "head": head, "fix_fee": fc["fee"], "abs_fee": fee,
                "F1": brief_abs(f1), "F2": brief_abs(f2),
                "F3_actual": brief_abs(f3),
            })

    deployable_fix = len(fix_cells) > 0
    edge = len(edge_cells) > 0
    verdict = ("EDGE + DEPLOYABLE FIX" if edge and deployable_fix else
               "EDGE" if edge else
               "DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    return {
        "verdict": verdict,
        "edge": bool(edge),
        "deployable_fix": bool(deployable_fix),
        "deployable_fix_cells_count": len(fix_cells),
        "deployable_fix_cells": fix_cells,
        "edge_cells_count": len(edge_cells),
        "edge_cells": edge_cells,
        "definitions": {
            "deployable_fix": (
                "At least one decoupled post-hoc head (H1-H4) x fee beats BOTH raw "
                "unweighted-BCE 50/50 ResNet+LGBM baseline and FBQ-360 spread-weighted "
                "GBDT baseline on OOS post-fee ROI under q50 (+3.4c) real-ask-gap "
                "stress in BOTH F1 and F2, with paired date- and gid-clustered 95% "
                "bootstrap CI lower > 0, BH q <= 0.05 for both clusters, and "
                ">= 50 OOS trades per fold for head and baselines."
            ),
            "edge": (
                "DEPLOYABLE FIX plus strictly positive absolute post-fee taker or "
                "maker ROI under q50 (+3.4c) real-ask-gap stress in BOTH F1 and F2 "
                "(date- and gid-clustered 95% CI lower > 0, BH q <= 0.05) AND "
                "non-negative ROI on F3 Dec-2026 real Kalshi asks."
            ),
        },
    }


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------
def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        return f"{v:.{nd}f}" if math.isfinite(v) else "NA"
    except Exception:
        return "NA"


def pct(x):
    if x is None or not math.isfinite(x):
        return "NA"
    return f"{100.0 * x:+.2f}%"


def ci_str(c, nd=4):
    if not c or c[0] is None or c[1] is None:
        return "NA"
    return f"[{c[0]:+.{nd}f}, {c[1]:+.{nd}f}]"


def q4(x):
    return "NA" if x is None or not math.isfinite(x) else f"{x:.4g}"


def write_report(payload):
    L = []
    A = L.append
    g = payload["gates"]
    mu = payload["multiplicity"]
    da = payload["data_audit"]
    A("# FBQ-386 — Decoupled Calibration + Ask-Gap-Aware Conformal Decision Layer on FBQ-356 ResNet+LGBM Ensemble\n")
    A(f"- **Verdict:** **{payload['verdict']}** (EDGE={g['edge']}, DEPLOYABLE_FIX={g['deployable_fix']})")
    A(f"- **Timestamp:** {payload['timestamp']} | Seed: {SEED} | Bootstrap B={B}")
    A(f"- **Multiplicity:** {mu['n_tests']} registered tests; BH q<=0.05: {mu['bh_q_le_05']}; "
      f"Holm p<=0.05: {mu['holm_le_05']}; min BH q={q4(mu['min_bh_q'])}; min Holm p={q4(mu['min_holm_p'])}")
    A("- **Inputs:** read-only derived parquets only (`fs_parlay_legs.parquet`, "
      "`fs_parlay_forward_legs.parquet`, `fs_nba_base.parquet`, "
      "`fs_nfl_contracts_features.parquet`, `fs_nhl_contracts_features.parquet`, "
      "frozen FBQ-315 beta maps); no SQLite opened; Nov 28-29 excluded; no raw prediction dumps.\n")

    A("## 1. Data audit\n")
    A(f"- Historical rows: {da['historical_rows_used']} ({da['historical_sports']}); seasons "
      f"{da['historical_seasons']}; dates {da['historical_date_min']}..{da['historical_date_max']}.")
    A(f"- Features: {da['full_features']} full ({da['valid_f_features']} valid pregame f_* + "
      f"{da['common_features']} market/price common); {da['common_features']} common features for F3.")
    A(f"- F3 forward rows: {da['forward_f3_rows']} ({da['forward_f3_sports']}), dates "
      f"{da['forward_f3_dates']}, gids={da['forward_f3_gids']}; ask==fair frac="
      f"{da['forward_ask_eq_fair_frac']:.3f}.")
    A(f"- Zero-markup frac by sport: {da['zero_markup_frac_by_sport']}; nbooks coverage: "
      f"{da['nbooks_coverage_by_sport']}; forward nbooks coverage={da['forward_nbooks_coverage']:.3f}.")
    A("")
    A("Empirical real-ask gap model `gap_hat(sport, nbooks, fair)` (fit on train-season real rows):\n")
    A("| Sport | n real | mean c | q25 c | q50 c | q75 c | q90 c | median nbooks |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for sp in SPORTS:
        gm = da["gap_quantiles_all"].get(sp, {})
        A(f"| {sp} | {gm.get('n')} | {fmt(gm.get('mean_c'),2)} | {fmt(gm.get('q25_c'),2)} | "
          f"{fmt(gm.get('q50_c'),2)} | {fmt(gm.get('q75_c'),2)} | {fmt(gm.get('q90_c'),2)} | "
          f"{fmt(gm.get('median_nbooks'),1)} |")
    A("")
    A("- Stress levels used for evaluation: q50=+3.4c, q75=+3.8c, q90=+4.0c (per FBQ-360 prompt); "
      "F3 also evaluated on actual Dec-2026 ask column (ask==fair for all forward rows).\n")

    A("## 2. Method\n")
    A("- **Clean base probability head:** FBQ-356 residual-over-market-logit 50/50 ensemble "
      "`logit(p)=logit(fair)+alpha*f(x)` of Tabular ResNet (2 residual blocks, width 64, "
      "LayerNorm/SiLU/dropout 0.1, AdamW cosine) and residual LightGBM (init_score=logit(fair), "
      "depth 3, leaves 7, lr 0.025, L2 in {10,100}), BOTH trained with **unweighted BCE** "
      "(no spread weighting), pooled across NBA/NFL/NHL.")
    A("- **No probability-model spread weighting:** all real-ask-gap information is moved into "
      "post-hoc calibration/decision layers; base model test features are fixed to raw ask "
      "(FBQ-356 convention).")
    A("- **H1:** train-only Temperature calibration + fixed edge threshold tau in {0.01,0.02,0.03}.")
    A("- **H2:** train-only Beta calibration + split-conformal lower confidence bound "
      "`p_LCB(alpha)=clip(p_beta - q_alpha,0,1)` for alpha in {0.10,0.20} minus empirical "
      "`gap_hat(sport,nbooks,fair)`.")
    A("- **H3:** inductive Venn-Abers lower bound `p_low` (isotonic lower convex hull) minus "
      "`gap_hat(sport,nbooks,fair)`.")
    A("- **H4:** 2-parameter post-hoc `(alpha_res, T)` on `p=sigmoid((logit(fair)+"
      "alpha_res*(logit(p_base)-logit(fair)))/T)` fine-tuned on the chronological val split "
      "(70-85% of train dates) with differentiable fee- and gap-adjusted fractional Kelly "
      "log-wealth (frac=0.5, cap=0.25, taker fee on fair+gap_hat).")
    A("- **Decision gate for H1-H4:** `p_head - (fair+gap_hat) - fee(fair+gap_hat) >= tau`.")
    A("- **Baselines:** (a) `raw_bce`: FBQ-360 unweighted-BCE monotone residual-over-market-logit "
      "LightGBM on raw ask features (`bce_raw_unsanitized`), trade if `p > ask_scen+fee`; "
      "(b) `fbq360_spread`: FBQ-360 residual-over-market-logit LightGBM trained on sanitized "
      "training ask with spread-weighted BCE `1+2*I(|p_ref-ask_san|>=fee+gap)` and monotone "
      "constraints, trade if `p_spread > ask_scen+fee` with scenario ask as feature.")
    A("- **Fees:** exact Kalshi taker `ceil(0.07*p*(1-p)*100)/100`, maker "
      "`ceil(0.0175*p*(1-p)*100)/100`.")
    A("- **Validation:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test "
      "2025-26; F3 zero-refit Dec-2026 forward (NBA/NHL, common features). Strict chronological; "
      "zero gid/date overlap asserted; Nov 28-29 excluded.")
    A(f"- **Bootstrap/multiplicity:** B={B} paired date- and gid-clustered percentile bootstrap; "
      "pre-registered full-family BH and Holm over all registered ROI-absolute and paired "
      "ROI-difference tests (ALL slice, both fees, both clusters).\n")

    A("## 3. Out-of-sample post-fee ROI\n")
    for fn in ["F1", "F2", "F3"]:
        res = payload["fold_results"][fn]
        A(f"### {fn} (train {res['train_seasons']} -> test {res['test_season']}; "
          f"n_test={res['n_test']}, fit={res['n_fit']}, val={res['n_val']}, cal={res['n_cal']}, "
          f"gid_overlap={res['gid_overlap']}, date_overlap={res['date_overlap']})\n")
        scen_list = list(res["scenarios"].keys())
        scen_show = "f3_actual" if fn == "F3" else "gap_q50"
        for scen in [scen_show, "gap_q50"] if fn == "F3" else [scen_show]:
            if scen not in res["scenarios"]:
                continue
            for fee in FEES:
                pack = res["scenarios"][scen][fee]
                A(f"**{fn} | {scen} | {fee}**\n")
                A("| strategy | n_traded | ROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |")
                A("|---|---:|---:|---|---|---|---|")
                for name in STRATEGIES:
                    rec = pack["strategies"][name]
                    A(f"| {name} | {rec['n_traded']} | {pct(rec['roi'])} | "
                      f"{ci_str(rec['ci_date'])} | {ci_str(rec['ci_gid'])} | "
                      f"{q4(rec.get('bh_q_date'))}/{q4(rec.get('bh_q_gid'))} | "
                      f"{q4(rec.get('holm_p_date'))}/{q4(rec.get('holm_p_gid'))} |")
                A("")
                A("| head | baseline | dROI | date CI95 | gid CI95 | BH q date/gid | Holm p date/gid |")
                A("|---|---|---:|---|---|---|---|")
                for head in HEAD_NAMES:
                    for base in BASELINES:
                        pr = pack["paired"][head][f"vs_{base}"]
                        A(f"| {head} | {base} | {pct(pr['diff'])} | {ci_str(pr['ci_date'])} | "
                          f"{ci_str(pr['ci_gid'])} | {q4(pr.get('bh_q_date'))}/{q4(pr.get('bh_q_gid'))} | "
                          f"{q4(pr.get('holm_p_date'))}/{q4(pr.get('holm_p_gid'))} |")
                A("")
        # all scenarios summary table (taker ONLY, point ROI/n)
        A("All-scenario taker summary (point ROI):\n")
        A("| scenario | strategy | n_traded | ROI | date CI95 | gid CI95 |")
        A("|---|---|---:|---:|---|---|")
        for scen in scen_list:
            pack = res["scenarios"][scen]["taker"]
            for name in STRATEGIES:
                rec = pack["strategies"][name]
                A(f"| {scen} | {name} | {rec['n_traded']} | {pct(rec['roi'])} | "
                  f"{ci_str(rec['ci_date'])} | {ci_str(rec['ci_gid'])} |")
        A("")
        # per-sport descriptive on primary scenario
        ps = res["scenarios"][scen_show]["taker"].get("per_sport_point")
        if ps:
            A(f"Per-sport descriptive point ROI ({scen_show}, taker):\n")
            A("| slice | strategy | n_traded | ROI |")
            A("|---|---|---:|---:|")
            for sl in ["ALL"] + SPORTS:
                if sl not in ps:
                    continue
                for name in STRATEGIES:
                    r = ps[sl][name]
                    A(f"| {sl} | {name} | {r['n_traded']} | {pct(r['roi'])} |")
            A("")

    A("## 4. Multiplicity and gates\n")
    A(f"- Full-family tests={mu['n_tests']}; BH q<=0.05={mu['bh_q_le_05']}; "
      f"Holm p<=0.05={mu['holm_le_05']}; min BH q={q4(mu['min_bh_q'])}; "
      f"min Holm p={q4(mu['min_holm_p'])}; min raw p={q4(mu['min_raw_p'])}.")
    A(f"- **DEPLOYABLE FIX gate:** {g['deployable_fix']} "
      f"(cells={g['deployable_fix_cells_count']})")
    for c in g["deployable_fix_cells"]:
        A(f"  - {c['head']} | {c['fee']}")
    A(f"- **EDGE gate:** {g['edge']} (cells={g['edge_cells_count']})")
    for c in g["edge_cells"]:
        A(f"  - {c['head']} | fix_fee={c['fix_fee']} | abs_fee={c['abs_fee']} | "
          f"F1 ROI={pct(c['F1']['roi'])} n={c['F1']['n_traded']} | "
          f"F2 ROI={pct(c['F2']['roi'])} n={c['F2']['n_traded']} | "
          f"F3 actual ROI={pct(c['F3_actual']['roi'])} n={c['F3_actual']['n_traded']}")
    A("")

    A("## 5. Limitations and hygiene\n")
    for lim in payload["limitations"]:
        A(f"- {lim}")
    A("")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L))


def append_master(payload):
    if SMOKE:
        return
    g = payload["gates"]
    mu = payload["multiplicity"]
    res = payload["fold_results"]
    # choose headline: first edge cell else first fix cell else best H2/H4 q50 taker
    headline = None
    if g["edge_cells"]:
        headline = g["edge_cells"][0]
        hname = headline["head"]
        hfee = headline["abs_fee"]
        src = "edge"
    elif g["deployable_fix_cells"]:
        fc = g["deployable_fix_cells"][0]
        hname = fc["head"]
        hfee = fc["fee"]
        src = "fix"
    else:
        best = None
        fallback = None
        for head in HEAD_NAMES:
            for fee in FEES:
                try:
                    f1 = get_strat(res["F1"], "gap_q50", fee, head)
                    f2 = get_strat(res["F2"], "gap_q50", fee, head)
                    if f1["roi"] is None or f2["roi"] is None:
                        continue
                    score = min(f1["roi"], f2["roi"])
                    if fallback is None or score > fallback[0]:
                        fallback = (score, head, fee)
                    if (f1.get("n_traded", 0) >= MIN_N_TRADED
                            and f2.get("n_traded", 0) >= MIN_N_TRADED):
                        if best is None or score > best[0]:
                            best = (score, head, fee)
                except Exception:
                    continue
        pick = best if best is not None else fallback
        if pick is None:
            hname, hfee = "H4_utility", "taker"
            src = "fallback"
        else:
            _, hname, hfee = pick
            src = "only_head_ge50_both_folds" if best is not None else "best"
    f1 = get_strat(res["F1"], "gap_q50", hfee, hname)
    f2 = get_strat(res["F2"], "gap_q50", hfee, hname)
    p1r = get_pair(res["F1"], "gap_q50", hfee, hname, "raw_bce")
    p2r = get_pair(res["F2"], "gap_q50", hfee, hname, "raw_bce")
    p1s = get_pair(res["F1"], "gap_q50", hfee, hname, "fbq360_spread")
    p2s = get_pair(res["F2"], "gap_q50", hfee, hname, "fbq360_spread")
    f3 = get_strat(res["F3"], "f3_actual", hfee, hname)

    def sm(rec):
        return (f"n={rec['n_traded']} ROI={pct(rec['roi'])} "
                f"gidCI={ci_str(rec['ci_gid'])} dateCI={ci_str(rec['ci_date'])} "
                f"BHq={q4(rec.get('bh_q_date'))}/{q4(rec.get('bh_q_gid'))} "
                f"Holmp={q4(rec.get('holm_p_date'))}/{q4(rec.get('holm_p_gid'))}") if rec else "NA"

    def smp(rec):
        return (f"dROI={pct(rec['diff'])} gidCI={ci_str(rec['ci_gid'])} "
                f"dateCI={ci_str(rec['ci_date'])} "
                f"BHq={q4(rec.get('bh_q_date'))}/{q4(rec.get('bh_q_gid'))} "
                f"Holmp={q4(rec.get('holm_p_date'))}/{q4(rec.get('holm_p_gid'))}") if rec else "NA"

    lines = [
        f"1. **Verdict:** **{payload['verdict']}** (EDGE={g['edge']}, DEPLOYABLE_FIX={g['deployable_fix']}); "
        f"decoupled post-hoc heads H1-H4 (Temperature/Beta/Venn-Abers/conformal LCB + 2-param utility) "
        f"on clean FBQ-356 residual ResNet+LGBM 50/50 unweighted-BCE ensemble vs raw-BCE and FBQ-360 "
        f"spread-weighted GBDT baselines; F1/F2 strict walk-forward, F3 Dec-2026 zero-refit; "
        f"Nov 28-29 excluded, zero gid/date overlap; B={B} gid+date clustered bootstrap, BH+Holm "
        f"over {mu['n_tests']} tests (BH<=0.05={mu['bh_q_le_05']}, Holm<=0.05={mu['holm_le_05']}, "
        f"min BH q={q4(mu['min_bh_q'])}, min Holm p={q4(mu['min_holm_p'])}).",
        f"2. **Headline ({src}) {hname}/{hfee} under q50 +3.4c stress:** F1 {sm(f1)}; F2 {sm(f2)}; "
        f"(H4_utility/taker F1/F2 trades="
        f"{(get_strat(res['F1'], 'gap_q50', 'taker', 'H4_utility') or {}).get('n_traded')}/"
        f"{(get_strat(res['F2'], 'gap_q50', 'taker', 'H4_utility') or {}).get('n_traded')}; "
        f"H1_tau0.01 taker F1/F2 trades="
        f"{(get_strat(res['F1'], 'gap_q50', 'taker', 'H1_tau0.01') or {}).get('n_traded')}/"
        f"{(get_strat(res['F2'], 'gap_q50', 'taker', 'H1_tau0.01') or {}).get('n_traded')}).",
        f"3. **Paired beats vs baselines (q50 +3.4c):** vs raw_bce F1 {smp(p1r)}; F2 {smp(p2r)}; "
        f"vs fbq360_spread F1 {smp(p1s)}; F2 {smp(p2s)}.",
        f"4. **F3 Dec-2026 actual asks:** {sm(f3)}; fix cells={g['deployable_fix_cells_count']}, "
        f"edge cells={g['edge_cells_count']}.",
        f"5. **Artifacts:** `{STEM}.py/.json/.md`; read-only derived inputs only (no SQLite opened), "
        f"no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.",
    ]
    heading = f"## FBQ-386 verified summary (2026-12-23)"
    with open(MASTER) as f:
        existing = f.read()
    if "## FBQ-386 verified summary" in existing:
        return
    with open(MASTER, "a") as f:
        f.write("\n" + heading + "\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS.md")


def main():
    log(f"FBQ-386 start smoke={SMOKE} B={B} CAP_FIT={CAP_FIT} CAP_VAL={CAP_VAL} CAP_CAL={CAP_CAL}")
    nb_maps = build_nbooks()
    hist = load_historical()
    nb_hist = attach_nbooks(hist["meta"], nb_maps)
    fwd = load_forward(hist["sport_map"], hist["market_map"])
    nb_fwd = attach_nbooks(fwd["meta"], nb_maps)
    beta_maps = load_beta_maps()

    # data audit
    zero_frac, nbooks_cov = {}, {}
    for sp in SPORTS:
        sel = hist["meta"]["sport"] == sp
        zero_frac[sp] = float((hist["meta"]["ask"][sel].astype(float)
                               - hist["meta"]["fair"][sel].astype(float) <= 0).mean())
        nbooks_cov[sp] = float(np.isfinite(nb_hist[sel]).mean())
    gm_all = fit_gap_model(hist["meta"], nb_hist, SEASONS, hist["meta"]["ask"])
    gap_quant_all = {
        sp: dict(n=m["n"], mean_c=m["mean_c"], q25_c=m["q25_c"], q50_c=m["q50_c"],
                 q75_c=m["q75_c"], q90_c=m["q90_c"],
                 median_nbooks=m["median_nbooks"], quantiles_c=m["quantiles_c"])
        for sp, m in gm_all.items()
    }
    data_audit = {
        **hist["stats"], **fwd["stats"],
        "zero_markup_frac_by_sport": zero_frac,
        "nbooks_coverage_by_sport": nbooks_cov,
        "forward_nbooks_coverage": float(np.isfinite(nb_fwd).mean()),
        "gap_quantiles_all": gap_quant_all,
        "gap_stress_levels_c": {k: 100.0 * v for k, v in GAP_STRESS.items()},
        "beta_sport_means": {k: v["sport_mean"] for k, v in beta_maps.items()},
        "sqlite_opened": False,
        "raw_prediction_dumps_written": False,
    }

    fold_results = {}
    for fold in FOLDS:
        res = run_fold(fold["name"], fold["train"], fold["test"], hist, nb_hist,
                       None, None, beta_maps, full_features=True)
        fold_results[fold["name"]] = res
        gc.collect()
    res_f3 = run_fold("F3", SEASONS, "2026-27-Dec", hist, nb_hist,
                      fwd, nb_fwd, beta_maps, full_features=False)
    fold_results["F3"] = res_f3
    gc.collect()

    bh_holm(ALL_TESTS)
    for idx, holder, cluster in ATTACH:
        td = ALL_TESTS[idx]
        holder[f"bh_q_{cluster}"] = td.get("bh_q")
        holder[f"holm_p_{cluster}"] = td.get("holm_p")
    tests_compact = []
    for td in ALL_TESTS:
        tests_compact.append({k: td.get(k) for k in
                              ["kind", "fold", "scenario", "fee", "slice", "strategy",
                               "head", "baseline", "cluster", "estimate", "p_raw",
                               "bh_q", "holm_p"]})
    qvals = [t["bh_q"] for t in tests_compact if t.get("bh_q") is not None]
    hvals = [t["holm_p"] for t in tests_compact if t.get("holm_p") is not None]
    pvals = [t["p_raw"] for t in tests_compact if t.get("p_raw") is not None]
    multiplicity = {
        "n_tests": len(tests_compact),
        "n_abs_tests": int(sum(1 for t in tests_compact if t["kind"] == "roi_abs")),
        "n_pair_tests": int(sum(1 for t in tests_compact if t["kind"] == "roi_diff")),
        "n_valid_p": int(len(pvals)),
        "bh_q_le_05": int(sum(1 for v in qvals if v <= 0.05)),
        "holm_le_05": int(sum(1 for v in hvals if v <= 0.05)),
        "min_bh_q": float(min(qvals)) if qvals else None,
        "min_holm_p": float(min(hvals)) if hvals else None,
        "min_raw_p": float(min(pvals)) if pvals else None,
    }
    gates = evaluate_gates(fold_results)

    payload = {
        "study": STUDY,
        "title": "FBQ-386 Decoupled Calibration + Ask-Gap-Aware Conformal Decision Layer on FBQ-356 ResNet+LGBM Ensemble",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "bootstrap_B": B,
        "verdict": gates["verdict"],
        "edge": gates["edge"],
        "deployable_fix": gates["deployable_fix"],
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "libraries": {
            "torch": torch.__version__, "lightgbm": lgb.__version__,
            "sklearn": __import__("sklearn").__version__,
            "numpy": np.__version__, "pandas": pd.__version__,
            "scipy": __import__("scipy").__version__,
        },
        "data_audit": data_audit,
        "method": {
            "base_head": "FBQ-356 residual-over-market-logit 50/50 ResNet+LGBM unweighted BCE",
            "clean_base_names": CLEAN_BASE_NAMES,
            "spread_base_names": SPREAD_BASE_NAMES,
            "heads": HEAD_CFG,
            "baselines": BASELINES,
            "scenarios": ["gap_q50", "gap_q75", "gap_q90", "f3_actual"],
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                     "maker": "ceil(0.0175*p*(1-p)*100)/100"},
            "decision_gate": "p_head - (fair + gap_hat(sport,nbooks,fair)) - fee(fair+gap_hat) >= tau",
            "training_caps": {"fit": CAP_FIT, "val": CAP_VAL, "cal": CAP_CAL,
                              "spread_fit": SP_CAP_FIT, "spread_val": SP_CAP_VAL},
            "nn": {"width": NN_WIDTH, "blocks": 2, "dropout": NN_DROPOUT,
                   "lr": NN_LR, "wd": NN_WD, "epochs": NN_EPOCHS, "batch": NN_BATCH},
            "lgbm_bce": {"rounds_max": LGBM_ROUNDS, "lr": LGBM_LR,
                         "lambdas": LGBM_LAMBDAS},
            "spread_lgbm": {"rounds_max": SP_LGB_ROUNDS, "lr": SP_LGB_LR,
                            "weight": "1+2*I(|p_ref-ask_san|>=fee+gap)"},
            "h4_kelly": {"frac": KELLY_FRAC, "cap": KELLY_CAP, "temp": KELLY_TEMP},
        },
        "fold_results": fold_results,
        "multiplicity": multiplicity,
        "gates": gates,
        "tests": tests_compact,
        "limitations": [
            "Historical fs_parlay_legs.parquet asks are proxy/book asks; NBA translated_main_fair rows have zero markup (~81%), so historical q50/q75/q90 ROI is evaluated under explicit +3.4c/+3.8c/+4.0c ask-gap stress, not observed asks.",
            "F3 Dec-2026 forward parquet has ask == fair (zero markup) for all rows and price_source=kalshi_ask, so F3 'actual ask' ROI is optimistic; q50/q75/q90 stress rows are reported alongside.",
            "F3 covers NBA and NHL only (no NFL forward rows); forward nbooks join coverage is 0.0, so gap_hat uses the sport-median nbooks imputation.",
            "Models are trained pooled across NBA/NFL/NHL with sport/market codes; per-sport ROI slices are descriptive only (point estimates, not in the gated multiplicity family).",
            "Base probability head uses raw proxy ask features fixed at prediction time; all ask-gap awareness is placed in the post-hoc calibrator/gate layer as hypothesized.",
            "Training caps are chronological even subsamples for speed; calibration/conformal calibrators use the last 15% of train dates split chronologically 50/50.",
            "BH and Holm are applied over the full registered family of all head/baseline absolute and paired ROI tests on the ALL slice, both fees, both clusters.",
            "The binary-outcome split-conformal lower confidence bound p_LCB = clip(p_beta - q_{1-alpha}(y-p_beta),0,1) subtracts a full residual quantile driven by Bernoulli noise and is therefore very conservative; H2 trades very few or zero rows.",
        ],
        "hygiene": {
            "sqlite_opened": False, "raw_prediction_dumps_written": False,
            "betting_api_called": False, "git_push": False,
            "inputs": "read-only derived parquets and frozen FBQ-315 JSON only",
        },
    }
    with open(OUT_JSON, "w") as f:
        json.dump(sanitize(payload), f, indent=1)
    log(f"wrote {OUT_JSON}")
    write_report(payload)
    log(f"wrote {OUT_MD}")
    append_master(payload)
    log(f"DONE verdict={gates['verdict']} edge={gates['edge']} fix={gates['deployable_fix']}")


if __name__ == "__main__":
    main()
