#!/usr/bin/env python3
"""FBQ-547: NFL Two-High / Cover-2 Shell Defense Funnel ->
Underneath Slot-WR & TE Receptions/Yards YES Hidden Locks (35-70c).

Research only. Zero live wiring, zero bets/orders/APIs/secrets, zero SQLite
opened (all inputs are derived parquet/csv/jsonl already on disk).
Reads only existing derived files under the project:
  - research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
  - data/raw/nfl_week_2020..2026.csv
  - research/nfl_specialist/ns9_cos028/raw/play_by_play_2023..2026.csv.gz
  - research/nfl_specialist/ns9_cos028/raw/pbp_participation_2023..2025.parquet
  - research/model_continuous/quote_time_log/log/*.parquet (DuckDB read-only)
  - research/forward_tracker/results.jsonl
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py
Writes only inside research/freebuff_runs/.

Hypothesis: defenses that play heavy two-high shells (Cover 2 / Cover 4 /
Cover 6) cap deep perimeter explosives and concede underneath volume to
slot WRs and TEs. We build strictly prior causal opponent shell-rate,
depth-of-target-allowed and slot/TE target-funnel features from local
nflverse weekly 2020-2026 + PBP/participation 2023-2026, then test whether
anchored residual models over logit(B1_market_close) beat the real-vig
closing consensus line on F1/F2 OOS and on Dec-2026 real Kalshi asks.

CoS-064 guardrails:
  1. No synthetic-ask / translated_main_fair rows. Historical B1 =
     real-vig consensus_main `market_p`; historical ask = real book offer
     `1/over_decimal`. F3 uses real Kalshi yes_ask, spread<=0.05, exact
     ceil taker fee, ET slate date, DNP excluded.
  2. ET slate_date joins + full Dec-2026 quote_time_log/results.jsonl audit
     (15+ ET dates, 23k+ legs); Nov 28-29 excluded.
  3. Any maker claim must run maker_fill_simulator.py on shadow_sim.parquet;
     shadow_sim has 0 NFL rows (10 dates <15), so no maker claim is made.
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
STUDY = "FBQ-547"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq547_nfl_slot_wr_te_middle_field_open_cover2_shell_receptions"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq547_work"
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

SEED = 5472026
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

# ------------------------------------------------------------------ feature sets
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
    "is_te", "is_wr", "is_slot_proxy", "under_role",
    "home_flag",
]
SHELL_COV = [
    "pbp_def_two_high_rate_prior5", "pbp_def_two_high_incl_rate_prior5",
    "pbp_def_cover2_rate_prior5", "pbp_def_cover4_rate_prior5",
    "pbp_def_cover6_rate_prior5", "pbp_def_cover1_rate_prior5",
    "pbp_def_cover3_rate_prior5", "pbp_def_two_man_rate_prior5",
    "pbp_def_man_rate_prior5", "pbp_def_zone_rate_prior5",
    "pbp_def_light_box_rate_prior5", "pbp_def_stacked_box_rate_prior5",
    "pbp_def_avg_box_prior5", "pbp_def_avg_rushers_prior5",
]
SHELL_DEPTH = [
    "pbp_def_allowed_adot_prior5", "pbp_def_short_tgt_rate_allowed_prior5",
    "pbp_def_middle_tgt_rate_allowed_prior5", "pbp_def_short_middle_rate_allowed_prior5",
    "pbp_def_deep_rate_allowed_prior5", "pbp_def_comp_rate_allowed_prior5",
    "pbp_def_yac_per_comp_allowed_prior5", "pbp_def_epa_per_pass_allowed_prior5",
    "pbp_def_te_tgt_rate_allowed_prior5", "pbp_def_under_tgt_rate_allowed_prior5",
    "pbp_def_wr_under_tgt_rate_allowed_prior5",
]
SHELL_WK = [
    "wk_def_te_target_share_prior5", "wk_def_te_rec_rate_prior5",
    "wk_def_te_yds_per_tgt_prior5", "wk_def_te_adot_prior5",
    "wk_def_wr_adot_prior5", "wk_def_wr_yds_per_tgt_prior5",
    "wk_def_allowed_adot_prior5", "wk_def_under_tgt_share_prior5",
]
SHELL_FEATS = SHELL_COV + SHELL_DEPTH + SHELL_WK
PBP_PLAYER = [
    "pbp_p_targets_pg_prior5", "pbp_p_short_tgt_share_prior5",
    "pbp_p_middle_tgt_share_prior5", "pbp_p_short_middle_tgt_share_prior5",
    "pbp_p_deep_tgt_share_prior5", "pbp_p_adot_prior5",
    "pbp_p_yac_per_rec_prior5", "pbp_p_target_share_prior5",
]
INTER_FEATS = [
    "ix_shell_under", "ix_shell_short", "ix_shell_te", "ix_shell_adot",
    "ix_twohigh_under_allowed", "ix_cover2_slot", "ix_middle_slot",
    "ix_te_allowed_te", "ix_under_allowed_under", "ix_wk_te_te",
    "ix_wk_under_under", "ix_shell_depth", "ix_lightbox_short",
]
VARIANTS = ["PLATT", "UNDER", "SHELL", "T2735U", "FULL", "FULL_T2735U"]
VARIANT_FEATS = {
    "PLATT": BASE_FEATS,
    "UNDER": BASE_FEATS + CLEAN_ROLE,
    "SHELL": BASE_FEATS + SHELL_FEATS,
    "T2735U": BASE_FEATS + PBP_PLAYER + INTER_FEATS,
    "FULL": BASE_FEATS + CLEAN_ROLE + SHELL_FEATS + PBP_PLAYER,
    "FULL_T2735U": BASE_FEATS + CLEAN_ROLE + SHELL_FEATS + PBP_PLAYER + INTER_FEATS,
}
for _k in VARIANT_FEATS:
    VARIANT_FEATS[_k] = list(dict.fromkeys(VARIANT_FEATS[_k]))

CREATIVE_FEATS = [
    "pbp_def_two_high_rate_prior5", "pbp_def_cover2_rate_prior5",
    "pbp_def_cover4_rate_prior5", "pbp_def_cover6_rate_prior5",
    "pbp_def_light_box_rate_prior5", "pbp_def_allowed_adot_prior5",
    "pbp_def_short_tgt_rate_allowed_prior5", "pbp_def_middle_tgt_rate_allowed_prior5",
    "pbp_def_deep_rate_allowed_prior5", "pbp_def_under_tgt_rate_allowed_prior5",
    "pbp_def_te_tgt_rate_allowed_prior5", "wk_def_te_target_share_prior5",
    "wk_def_under_tgt_share_prior5", "wk_def_te_adot_prior5",
    "pbp_p_short_tgt_share_prior5", "pbp_p_middle_tgt_share_prior5",
    "ix_shell_under", "ix_shell_depth", "ix_middle_slot", "ix_te_allowed_te",
    "ix_twohigh_under_allowed", "ix_shell_short", "ix_cover2_slot",
]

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
    """Model - market delta loss cluster bootstrap (negative = model better)."""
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
            "point": point,
            "ci": [float(lo), float(hi)],
            "p": float(p_ge0),
            "n_clusters": int(C),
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
    """Choose L2 by train-only chronological last-20%-date validation log-loss."""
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


# ------------------------------------------------------------------ rolling helpers
def _roll_prior(df, group_col, cols, window=5):
    df = df.sort_values(["season", "week", "game_id"]).copy()
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
        df[c] = df.groupby(group_col, sort=False)[c].transform(
            lambda s: s.shift(1).rolling(window, min_periods=1).mean())
    return df


def _latest_season(df, group_col, cols, season=2026, window=5, max_week=None):
    rows = []
    gcol = "game_id" if "game_id" in df.columns else "gid"
    d = df[df["season"] == season].copy()
    if max_week is not None:
        d = d[pd.to_numeric(d["week"], errors="coerce") < max_week]
    d = d.sort_values(["week", gcol])
    for key, g in d.groupby(group_col, sort=False):
        g = g.tail(window)
        rec = {group_col: key}
        for c in cols:
            v = pd.to_numeric(g[c], errors="coerce")
            rec[c] = float(v.mean()) if v.notna().any() else np.nan
        rows.append(rec)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ weekly stats
WEEK_COLS = [
    "game_id", "season", "week", "season_type", "player_id", "player_display_name",
    "position", "team", "opponent_team", "targets", "carries", "receptions",
    "receiving_yards", "rushing_yards", "receiving_air_yards", "target_share",
    "air_yards_share", "wopr", "passing_epa", "rushing_epa", "receiving_epa",
    "passing_cpoe", "attempts", "completions", "passing_yards", "passing_tds",
    "rushing_tds", "receiving_tds", "receiving_yards_after_catch",
    "passing_interceptions",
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
              "receiving_air_yards", "target_share", "air_yards_share", "wopr",
              "attempts", "completions", "passing_yards", "passing_tds", "rushing_tds",
              "receiving_tds", "receiving_yards_after_catch"]:
        if c in w.columns:
            w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    w["nn"] = w["player_display_name"].astype(str).str.lower().str.replace(r"[^a-z]", "", regex=True)
    return w


def build_weekly_def_funnel(weekly):
    """Defense allowed slot/TE target funnel from weekly 2020-2026 (strictly prior)."""
    log("building weekly 2020-2026 defense slot/TE target funnel (prior-5 rolling) ...")
    w = weekly.copy()
    w["position"] = w["position"].astype(str).str.upper()
    w["is_te"] = (w["position"] == "TE").astype(float)
    w["is_wr"] = (w["position"] == "WR").astype(float)
    tgt = pd.to_numeric(w["targets"], errors="coerce").fillna(0.0)
    rec = pd.to_numeric(w["receptions"], errors="coerce").fillna(0.0)
    yds = pd.to_numeric(w["receiving_yards"], errors="coerce").fillna(0.0)
    air = pd.to_numeric(w["receiving_air_yards"], errors="coerce").fillna(0.0)
    adot_p = np.where(tgt > 0, air / np.maximum(tgt, 1.0), np.nan)
    under_p = ((tgt > 0) & (adot_p <= 10.0)).astype(float)
    w["_tgt"] = tgt
    w["_te_tgt"] = tgt * w["is_te"]
    w["_te_rec"] = rec * w["is_te"]
    w["_te_yds"] = yds * w["is_te"]
    w["_te_air"] = air * w["is_te"]
    w["_wr_tgt"] = tgt * w["is_wr"]
    w["_wr_rec"] = rec * w["is_wr"]
    w["_wr_yds"] = yds * w["is_wr"]
    w["_wr_air"] = air * w["is_wr"]
    w["_under_tgt"] = tgt * under_p
    w["_all_air"] = air
    off = w.groupby(["game_id", "season", "week", "team", "opponent_team"],
                    as_index=False).agg(
        total_targets=("_tgt", "sum"),
        te_tgt=("_te_tgt", "sum"), te_rec=("_te_rec", "sum"),
        te_yds=("_te_yds", "sum"), te_air=("_te_air", "sum"),
        wr_tgt=("_wr_tgt", "sum"), wr_rec=("_wr_rec", "sum"),
        wr_yds=("_wr_yds", "sum"), wr_air=("_wr_air", "sum"),
        under_tgt=("_under_tgt", "sum"), all_air=("_all_air", "sum"))
    off = off.rename(columns={"opponent_team": "defteam"})
    den_t = np.maximum(off["total_targets"].to_numpy(float), 1.0)
    den_te = np.maximum(off["te_tgt"].to_numpy(float), 1.0)
    den_wr = np.maximum(off["wr_tgt"].to_numpy(float), 1.0)
    off["def_te_target_share"] = off["te_tgt"] / den_t
    off["def_te_rec_rate"] = off["te_rec"] / den_te
    off["def_te_yds_per_tgt"] = off["te_yds"] / den_te
    off["def_te_adot"] = off["te_air"] / den_te
    off["def_wr_adot"] = off["wr_air"] / den_wr
    off["def_wr_yds_per_tgt"] = off["wr_yds"] / den_wr
    off["def_allowed_adot"] = off["all_air"] / den_t
    off["def_under_tgt_share"] = off["under_tgt"] / den_t
    cols_in = ["def_te_target_share", "def_te_rec_rate", "def_te_yds_per_tgt",
               "def_te_adot", "def_wr_adot", "def_wr_yds_per_tgt",
               "def_allowed_adot", "def_under_tgt_share"]
    raw = off[["game_id", "season", "week", "defteam"] + cols_in].copy()
    latest_2026 = _latest_season(raw, "defteam", cols_in, season=2026, window=5, max_week=16)
    latest_2026 = latest_2026.rename(columns={"defteam": "opponent"})
    latest_2026 = latest_2026.rename(columns={c: f"wk_def_{c}_prior5" for c in cols_in})
    roll = _roll_prior(raw, "defteam", cols_in, window=5)
    roll = roll.rename(columns={"game_id": "gid", "defteam": "opponent"})
    roll = roll.rename(columns={c: f"wk_def_{c}_prior5" for c in cols_in})
    keep = ["gid", "opponent"] + [f"wk_def_{c}_prior5" for c in cols_in]
    log(f"weekly def funnel rows={len(roll)}")
    return roll[keep].copy(), latest_2026


# ------------------------------------------------------------------ PBP features
def build_pbp_features(pid_pos):
    log("loading PBP play-by-play 2023-2026 + participation 2023-2025 ...")
    usecols = ["game_id", "play_id", "season", "week", "season_type", "posteam",
               "defteam", "pass_attempt", "qb_dropback", "air_yards", "pass_location",
               "pass_length", "complete_pass", "yards_gained", "yards_after_catch",
               "receiver_player_id", "sack", "epa"]
    frames = []
    for yr in [2023, 2024, 2025, 2026]:
        p = pd.read_csv(PBP_RAW / f"play_by_play_{yr}.csv.gz", usecols=usecols,
                        low_memory=False)
        p = p[p["season_type"].astype(str) == "REG"].copy()
        p["season"] = int(yr)
        frames.append(p)
    B = pd.concat(frames, ignore_index=True)
    B["play_id"] = pd.to_numeric(B["play_id"], errors="coerce")
    B["week"] = pd.to_numeric(B["week"], errors="coerce")
    B["is_pass"] = (pd.to_numeric(B["pass_attempt"], errors="coerce") == 1).astype(float)
    B["air_yards"] = pd.to_numeric(B["air_yards"], errors="coerce")
    B["complete_pass"] = pd.to_numeric(B["complete_pass"], errors="coerce").fillna(0.0)
    B["yards_after_catch"] = pd.to_numeric(B["yards_after_catch"], errors="coerce").fillna(0.0)
    B["epa"] = pd.to_numeric(B["epa"], errors="coerce")
    B["pass_location"] = B["pass_location"].astype(str).str.lower()
    B["rec_pos"] = B["receiver_player_id"].map(
        lambda x: pid_pos.get(str(x), "") if pd.notna(x) and str(x) not in ("", "nan") else "")
    B["rec_id"] = np.where(B["receiver_player_id"].notna(),
                           B["receiver_player_id"].astype(str), "")
    B["short"] = (B["air_yards"] <= 10).astype(float)
    B["middle"] = (B["pass_location"] == "middle").astype(float)
    B["short_middle"] = ((B["short"] == 1) & (B["middle"] == 1)).astype(float)
    B["deep"] = (B["air_yards"] >= 20).astype(float)
    B["te_tgt"] = (B["rec_pos"] == "TE").astype(float)
    B["wr_under"] = ((B["rec_pos"] == "WR") & (B["short"] == 1)).astype(float)
    B["yac_comp"] = np.where(B["complete_pass"] == 1, B["yards_after_catch"], np.nan)

    pa = B[B["is_pass"] == 1].copy()
    pa["under_any"] = pa["short"]

    # ---- defense game depth-of-target-allowed + slot/TE target funnel
    dg_raw = pa.groupby(["game_id", "season", "week", "defteam"], as_index=False).agg(
        n_pass=("is_pass", "size"),
        allowed_adot=("air_yards", "mean"),
        short_tgt_rate_allowed=("short", "mean"),
        middle_tgt_rate_allowed=("middle", "mean"),
        short_middle_rate_allowed=("short_middle", "mean"),
        deep_rate_allowed=("deep", "mean"),
        comp_rate_allowed=("complete_pass", "mean"),
        yac_per_comp_allowed=("yac_comp", "mean"),
        epa_per_pass_allowed=("epa", "mean"),
        te_tgt_rate_allowed=("te_tgt", "mean"),
        under_tgt_rate_allowed=("under_any", "mean"),
        wr_under_tgt_rate_allowed=("wr_under", "mean"),
    )
    depth_in = ["allowed_adot", "short_tgt_rate_allowed", "middle_tgt_rate_allowed",
                "short_middle_rate_allowed", "deep_rate_allowed", "comp_rate_allowed",
                "yac_per_comp_allowed", "epa_per_pass_allowed", "te_tgt_rate_allowed",
                "under_tgt_rate_allowed", "wr_under_tgt_rate_allowed"]
    pbp_def_latest_2026 = _latest_season(dg_raw, "defteam", depth_in, season=2026,
                                         window=5, max_week=16)
    pbp_def_latest_2026 = pbp_def_latest_2026.rename(columns={"defteam": "opponent"})
    pbp_def_latest_2026 = pbp_def_latest_2026.rename(
        columns={c: f"pbp_def_{c}_prior5" for c in depth_in})
    dg = _roll_prior(dg_raw, "defteam", depth_in, window=5)
    dg = dg.rename(columns={"game_id": "gid", "defteam": "opponent"})
    dg = dg.rename(columns={c: f"pbp_def_{c}_prior5" for c in depth_in})
    pbp_def_hist = dg[["gid", "opponent"] + [f"pbp_def_{c}_prior5" for c in depth_in]].copy()

    # ---- participation 2023-2025 coverage shell rates
    parts = []
    for yr in [2023, 2024, 2025]:
        pp = PBP_RAW / f"pbp_participation_{yr}.parquet"
        if pp.exists():
            d = pd.read_parquet(pp, columns=[
                "nflverse_game_id", "play_id", "defense_man_zone_type",
                "defense_coverage_type", "defenders_in_box", "number_of_pass_rushers"])
            parts.append(d)
    part = pd.concat(parts, ignore_index=True)
    part = part.rename(columns={"nflverse_game_id": "game_id"})
    part["play_id"] = pd.to_numeric(part["play_id"], errors="coerce")
    bkey = B[["game_id", "play_id", "season", "week", "defteam"]].copy()
    bkey = bkey.drop_duplicates(["game_id", "play_id"])
    part = part.merge(bkey, on=["game_id", "play_id"], how="inner")
    part["man"] = (part["defense_man_zone_type"].astype(str) == "MAN_COVERAGE")
    part["zone"] = (part["defense_man_zone_type"].astype(str) == "ZONE_COVERAGE")
    part["cov"] = part["man"] | part["zone"]
    cov = part[part["cov"]].copy()
    ct = cov["defense_coverage_type"].astype(str)
    cov["cover1"] = (ct == "COVER_1")
    cov["cover2"] = (ct == "COVER_2")
    cov["cover3"] = (ct == "COVER_3")
    cov["cover4"] = (ct == "COVER_4")
    cov["cover6"] = (ct == "COVER_6")
    cov["two_man"] = (ct == "2_MAN")
    cov["two_high"] = cov["cover2"] | cov["cover4"] | cov["cover6"]
    cov["two_high_incl"] = cov["two_high"] | cov["two_man"]
    box = pd.to_numeric(part["defenders_in_box"], errors="coerce")
    part["light_box"] = (box <= 6).astype(float)
    part["stacked_box"] = (box >= 8).astype(float)
    part["avg_box"] = box
    part["avg_rushers"] = pd.to_numeric(part["number_of_pass_rushers"], errors="coerce")
    cg = cov.groupby(["game_id", "season", "week", "defteam"], as_index=False).agg(
        n_cov=("cov", "sum"), n_man=("man", "sum"), n_zone=("zone", "sum"),
        n_c1=("cover1", "sum"), n_c2=("cover2", "sum"), n_c3=("cover3", "sum"),
        n_c4=("cover4", "sum"), n_c6=("cover6", "sum"), n_c2m=("two_man", "sum"),
        n_th=("two_high", "sum"), n_thi=("two_high_incl", "sum"))
    bg = part.groupby(["game_id", "defteam"], as_index=False).agg(
        light_box=("light_box", "mean"), stacked_box=("stacked_box", "mean"),
        avg_box=("avg_box", "mean"), avg_rushers=("avg_rushers", "mean"))
    cg = cg.merge(bg, on=["game_id", "defteam"], how="left")
    den_c = np.maximum(cg["n_cov"].to_numpy(float), 1.0)
    cg["cover1_rate"] = cg["n_c1"] / den_c
    cg["cover2_rate"] = cg["n_c2"] / den_c
    cg["cover3_rate"] = cg["n_c3"] / den_c
    cg["cover4_rate"] = cg["n_c4"] / den_c
    cg["cover6_rate"] = cg["n_c6"] / den_c
    cg["two_man_rate"] = cg["n_c2m"] / den_c
    cg["two_high_rate"] = cg["n_th"] / den_c
    cg["two_high_incl_rate"] = cg["n_thi"] / den_c
    cg["man_rate"] = cg["n_man"] / den_c
    cg["zone_rate"] = cg["n_zone"] / den_c
    cov_in = ["two_high_rate", "two_high_incl_rate", "cover2_rate", "cover4_rate",
              "cover6_rate", "cover1_rate", "cover3_rate", "two_man_rate",
              "man_rate", "zone_rate", "light_box", "stacked_box", "avg_box",
              "avg_rushers"]
    cov_raw = cg[["game_id", "season", "week", "defteam"] + cov_in].copy()
    pbp_cov_latest_2025 = _latest_season(cov_raw, "defteam", cov_in, season=2025, window=5)
    pbp_cov_latest_2025 = pbp_cov_latest_2025.rename(columns={"defteam": "opponent"})
    pbp_cov_latest_2025 = pbp_cov_latest_2025.rename(
        columns={c: f"pbp_def_{c}_prior5" for c in cov_in})
    cg = _roll_prior(cov_raw, "defteam", cov_in, window=5)
    cg = cg.rename(columns={"game_id": "gid", "defteam": "opponent"})
    cg = cg.rename(columns={c: f"pbp_def_{c}_prior5" for c in cov_in})
    pbp_cov_hist = cg[["gid", "opponent"] + [f"pbp_def_{c}_prior5" for c in cov_in]].copy()

    # ---- player PBP priors (2023-2026)
    pr = pa[pa["rec_id"] != ""].copy()
    pg_raw = pr.groupby(["game_id", "season", "week", "rec_id"], as_index=False).agg(
        targets=("is_pass", "size"),
        short_tgt=("short", "sum"), middle_tgt=("middle", "sum"),
        short_middle_tgt=("short_middle", "sum"), deep_tgt=("deep", "sum"),
        air_sum=("air_yards", "sum"), comp=("complete_pass", "sum"),
        yac_sum=("yac_comp", "sum"))
    tg_raw = pr.groupby(["game_id", "posteam"], as_index=False).size().rename(
        columns={"size": "team_pass_att"})
    pg_raw = pg_raw.merge(tg_raw, on="game_id", how="left")
    pg_raw = pg_raw.rename(columns={"rec_id": "pid"})
    pg_raw["pbp_p_targets_pg"] = pg_raw["targets"]
    pg_raw["pbp_p_short_tgt_share"] = pg_raw["short_tgt"] / pg_raw["targets"].clip(lower=1)
    pg_raw["pbp_p_middle_tgt_share"] = pg_raw["middle_tgt"] / pg_raw["targets"].clip(lower=1)
    pg_raw["pbp_p_short_middle_tgt_share"] = (
        pg_raw["short_middle_tgt"] / pg_raw["targets"].clip(lower=1))
    pg_raw["pbp_p_deep_tgt_share"] = pg_raw["deep_tgt"] / pg_raw["targets"].clip(lower=1)
    pg_raw["pbp_p_adot"] = pg_raw["air_sum"] / pg_raw["targets"].clip(lower=1)
    pg_raw["pbp_p_yac_per_rec"] = pg_raw["yac_sum"] / pg_raw["comp"].clip(lower=1)
    pg_raw["pbp_p_target_share"] = (
        pg_raw["targets"] / pd.to_numeric(pg_raw["team_pass_att"], errors="coerce").clip(lower=1))
    pg_in = ["pbp_p_targets_pg", "pbp_p_short_tgt_share", "pbp_p_middle_tgt_share",
             "pbp_p_short_middle_tgt_share", "pbp_p_deep_tgt_share", "pbp_p_adot",
             "pbp_p_yac_per_rec", "pbp_p_target_share"]
    pbp_p_latest_2026 = _latest_season(pg_raw, "pid", pg_in, season=2026, window=5, max_week=16)
    pbp_p_latest_2026 = pbp_p_latest_2026.rename(
        columns={c: f"{c}_prior5" for c in pg_in})
    pg = _roll_prior(pg_raw, "pid", pg_in, window=5)
    pg = pg.rename(columns={"game_id": "gid"})
    pg = pg.rename(columns={c: f"{c}_prior5" for c in pg_in})
    pbp_p_hist = pg[["gid", "pid"] + [f"{c}_prior5" for c in pg_in]].copy()
    log(f"PBP features: def={len(pbp_def_hist)} cov={len(pbp_cov_hist)} "
        f"player={len(pbp_p_hist)}")
    return dict(
        def_hist=pbp_def_hist, def_wk_hist=None,
        cov_hist=pbp_cov_hist, cov_latest_2025=pbp_cov_latest_2025,
        def_latest_2026=pbp_def_latest_2026,
        player_hist=pbp_p_hist, player_latest_2026=pbp_p_latest_2026,
    )


# ------------------------------------------------------------------ derived interactions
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

    two = col("pbp_def_two_high_rate_prior5")
    c2 = col("pbp_def_cover2_rate_prior5")
    c4 = col("pbp_def_cover4_rate_prior5")
    c6 = col("pbp_def_cover6_rate_prior5")
    light = col("pbp_def_light_box_rate_prior5")
    adot_all = col("pbp_def_allowed_adot_prior5")
    under_all = col("pbp_def_under_tgt_rate_allowed_prior5")
    mid_all = col("pbp_def_middle_tgt_rate_allowed_prior5")
    te_all = col("pbp_def_te_tgt_rate_allowed_prior5")
    wk_te = col("wk_def_te_target_share_prior5")
    wk_under = col("wk_def_under_tgt_share_prior5")
    under_role = col("under_role")
    is_te = col("is_te")
    is_slot = col("is_slot_proxy")
    short_tgt = col("tb_nfl_p_short_tgt_share")
    if not np.isfinite(short_tgt).any():
        short_tgt = col("pbp_p_short_tgt_share_prior5")
    adot_p = col("adot_ewm5")
    if not np.isfinite(adot_p).any():
        adot_p = col("pbp_p_adot_prior5")
    d["ix_shell_under"] = two * under_role
    d["ix_shell_short"] = two * short_tgt
    d["ix_shell_te"] = two * is_te
    d["ix_shell_adot"] = two * adot_p
    d["ix_twohigh_under_allowed"] = two * under_all
    d["ix_cover2_slot"] = c2 * is_slot
    d["ix_middle_slot"] = mid_all * is_slot
    d["ix_te_allowed_te"] = te_all * is_te
    d["ix_under_allowed_under"] = under_all * under_role
    d["ix_wk_te_te"] = wk_te * is_te
    d["ix_wk_under_under"] = wk_under * under_role
    d["ix_shell_depth"] = two * adot_all
    d["ix_lightbox_short"] = light * short_tgt
    return d


def attach_hist(r, pbp_f, wk_def_hist):
    r = r.merge(pbp_f["def_hist"].drop_duplicates(["gid", "opponent"]),
                on=["gid", "opponent"], how="left")
    r = r.merge(pbp_f["cov_hist"].drop_duplicates(["gid", "opponent"]),
                on=["gid", "opponent"], how="left")
    r = r.merge(wk_def_hist.drop_duplicates(["gid", "opponent"]),
                on=["gid", "opponent"], how="left")
    ph = pbp_f["player_hist"].drop_duplicates(["gid", "pid"])
    r = r.merge(ph, on=["gid", "pid"], how="left")
    return add_derived(r)


def attach_2026(r, pbp_f, wk_def_latest):
    r = r.merge(pbp_f["def_latest_2026"].drop_duplicates(["opponent"]),
                on="opponent", how="left")
    r = r.merge(pbp_f["cov_latest_2025"].drop_duplicates(["opponent"]),
                on="opponent", how="left")
    r = r.merge(wk_def_latest.drop_duplicates(["opponent"]),
                on="opponent", how="left")
    r = r.merge(pbp_f["player_latest_2026"].drop_duplicates(["pid"]),
                on="pid", how="left")
    return add_derived(r)


# ------------------------------------------------------------------ panels
def build_hist_panel(df, pbp_f, wk_def_hist):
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
    # sold under_role / slot proxy from strictly prior features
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
        "by_market_under_band": {
            str(k): int(v) for k, v in r_band[r_band["under_role"] == 1].groupby("market").size().items()},
        "games_band": int(r_band["gid"].nunique()),
        "dates_band": int(r_band["date"].nunique()),
        "players_band": int(r_band["pid"].nunique()),
        "dropped_filter": int(n0 - len(r)),
        "dropped_out_of_band": int(len(r) - len(r_band)),
        "slot_proxy_wr_band": int(r_band["is_slot_proxy"].sum()),
        "te_band": int((r_band["position"] == "TE").sum()),
    }
    r_band = attach_hist(r_band, pbp_f, wk_def_hist)
    return r_band, summary


def build_f3_panel(df, pbp_f, wk_def_latest):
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
    # outcomes from week-16 weekly (settled games only; currently HOU_PHI)
    w = pd.read_csv(WEEK_2026, usecols=[
        "game_id", "season", "week", "season_type", "player_id", "position",
        "team", "receptions", "receiving_yards", "targets"], low_memory=False)
    w = w[(w["season_type"].astype(str) == "REG")
          & (pd.to_numeric(w["week"], errors="coerce") == 16)].copy()
    w["player_id"] = w["player_id"].astype(str)
    w["game_id"] = w["game_id"].astype(str)
    w["receiving_yards"] = pd.to_numeric(w["receiving_yards"], errors="coerce")
    w["receptions"] = pd.to_numeric(w["receptions"], errors="coerce")
    w["actual_w16"] = np.where(w["position"].astype(str).str.upper() == "WR",
                               w["receiving_yards"], w["receiving_yards"])
    w16 = w[["game_id", "player_id", "receiving_yards", "receptions"]].drop_duplicates(
        ["game_id", "player_id"])
    d = d.merge(w16, left_on=["gid", "pid"], right_on=["game_id", "player_id"], how="left")
    d["actual_w16"] = np.where(d["market"] == "player_receptions",
                               d["receptions"], d["receiving_yards"])
    d["y"] = np.where(pd.to_numeric(d["actual_w16"], errors="coerce").notna()
                      & (pd.to_numeric(d["actual_w16"], errors="coerce") > d["line"]), 1.0, 0.0)
    settled = pd.to_numeric(d["actual_w16"], errors="coerce").notna()
    summary = {
        "rows_raw_2026": int(n0),
        "rows_spread_ok": int(len(d[ok]) if False else len(d)),
        "rows_band_35_70": int(len(d)),
        "under_role_band": int(d["under_role"].sum()),
        "games": int(d["gid"].nunique()),
        "et_dates": int(d["date"].nunique()),
        "date_min": str(d["date"].min()) if len(d) else None,
        "date_max": str(d["date"].max()) if len(d) else None,
        "players": int(d["pid"].nunique()),
        "settled_rows": int(settled.sum()),
        "settled_games": int(d.loc[settled, "gid"].nunique()),
        "settled_et_dates": int(d.loc[settled, "date"].nunique()),
        "settled_games_list": sorted(d.loc[settled, "gid"].unique().tolist()),
        "by_market": {str(k): int(v) for k, v in d.groupby("market").size().items()},
    }
    d = attach_2026(d, pbp_f, wk_def_latest)
    return d, summary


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
               COUNT(DISTINCT CASE WHEN series IN ('KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS','KXNFLREC') THEN ticker END) AS nfl_prop_legs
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


def run_shadow_maker():
    out = {"ok": False}
    try:
        ms = load_module("fbq547_ms", MAKER_SIM)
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
                   "--family", "fbq547_nfl_slot_te_shell_funnel",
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


# ------------------------------------------------------------------ main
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
    # no-overwrite guard: target reports must not be git-tracked
    for target in (OUT_JSON, OUT_MD):
        if target.exists():
            rr = subprocess.run(["git", "ls-files", "--error-unmatch", str(target)],
                                cwd=str(ROOT), capture_output=True, text=True)
            if rr.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: {target} is git-tracked; stop.")

    df = pd.read_parquet(CLEAN)
    weekly = load_weekly()
    # pid -> position map from weekly 2020-2026
    pos_tab = weekly.dropna(subset=["player_id", "position"]).copy()
    pid_pos = (pos_tab.assign(position=pos_tab["position"].astype(str).str.upper())
               .groupby("player_id")["position"].agg(lambda s: s.mode().iloc[0]).to_dict())
    wk_def_hist, wk_def_latest = build_weekly_def_funnel(weekly)
    pbp_f = build_pbp_features(pid_pos)
    hist, hist_cov = build_hist_panel(df, pbp_f, wk_def_hist)
    f3, f3_cov_panel = build_f3_panel(df, pbp_f, wk_def_latest)
    coverage = audit_f3_coverage()
    log(f"hist n={len(hist)} games={hist.gid.nunique()} seasons={hist_cov['seasons_band']}; "
        f"F3 panel n={len(f3)} games={f3_cov_panel['games']} settled={f3_cov_panel['settled_rows']}")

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
        for panel in ["all", "under_role"]:
            if panel == "under_role":
                variants = ["FULL_T2735U"]
                tr_p = tr_all[tr_all["under_role"] == 1].copy()
                te_p = te_all[te_all["under_role"] == 1].copy()
            else:
                variants = VARIANTS
                tr_p = tr_all
                te_p = te_all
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
                    feats_all = [c for c in VARIANT_FEATS[v] if c in tr_m.columns and c in te_m.columns]
                    # drop columns with no finite train values
                    feats = []
                    for c in feats_all:
                        vv = pd.to_numeric(tr_m[c], errors="coerce").to_numpy(float)
                        if np.isfinite(vv).sum() >= 20:
                            feats.append(c)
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
                            "family": f"hist_score_{panel}", "test_id": f"HIST|{panel}|{fname}|{mkt}|{v}|{BAND[0]}|brier",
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

        # creative t2735u univariate WF tests (pooled markets, 35-70 band, residual vs close)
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
                "pass_ci": bool(boot["ci"][0] > 0 and boot_d["ci"][0] > 0
                                and boot["point"] > 0),
            }
            creative_results.append(crec)
            TESTS.append(crec)

    # ---------------- F3 model (all 2023-2025 history)
    log("full-history model -> Dec-2026 week-16 real Kalshi ask panel ...")
    f3_price = {}
    f3_settled = {"n": int(f3["y"].notna().sum()) if len(f3) else 0}
    if len(f3):
        for mkt in MARKETS:
            hm = hist[hist["market"] == mkt].copy()
            fm = f3[f3["market"] == mkt].copy()
            if len(hm) < MIN_CELL_N or len(fm) == 0:
                continue
            feats = [c for c in VARIANT_FEATS["FULL_T2735U"]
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
            model_tuning[f"F3|{mkt}|FULL_T2735U"] = {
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
                "mean_model_p": float(x["p_model"].mean()),
                "mean_edge": float(x["edge"].mean()),
                "mean_ev_post_fee": float(x["ev_post"].mean()),
                "n_ev_positive": int(len(evp)),
                "n_games_ev_positive": int(evp["gid"].nunique()) if len(evp) else 0,
                "n_dates_ev_positive": int(evp["date"].nunique()) if len(evp) else 0,
            }
        settled = f3[pd.to_numeric(f3["actual_w16"], errors="coerce").notna()].copy()
        f3_settled = {"n": int(len(settled)), "games": int(settled["gid"].nunique()),
                      "et_dates": int(settled["date"].nunique())}
        if len(settled) > 0:
            ys = settled["y"].to_numpy(float)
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
            if (settled["ev_post"] > 0).any():
                es = settled[settled["ev_post"] > 0]
                ye = es["y"].to_numpy(float)
                ce = es["ask"].to_numpy(float) + es["fee_taker"].to_numpy(float)
                f3_settled["n_selected_ev_positive"] = int(len(es))
                f3_settled["roi_post_fee_selected"] = float(
                    np.mean((ye - ce) / np.maximum(ce, 1e-6)))
    f3_taker_pass = False
    f3_taker_reason = ("quote_time_log and results.jsonl contain zero settled KXNFL player-prop "
                       "legs over 15+ ET dates; derived week-16 real-ask panel has only 5 ET dates "
                       "(Dec 24-28) and 1 settled game (HOU_PHI), below the 15-date gate")
    log(f"F3 pricing: {f3_price}; settled n={f3_settled.get('n')}")

    # ---------------- maker diagnostic
    shadow_maker = run_shadow_maker()

    # ---------------- multiplicity over all formal tests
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

    # hist score pass: both F1 & F2, both metrics, both cluster CI<0, BH q<=0.05
    hist_checks = {}
    panels = ["all", "under_role"]
    for panel in panels:
        for mkt in MARKETS:
            for v in VARIANTS:
                if panel == "under_role" and v != "FULL_T2735U":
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
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    log(f"verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} "
        f"hist_pass={hist_score_pass} tests={len(TESTS)} BH={n_bh_pass} Holm={n_holm_pass}")

    # best cells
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

    # ---------------- frozen evaluator + blind recompute (F2 primary variant)
    log("frozen_evaluator + blind_recompute on F2 FULL_T2735U primary 35-70 OOS ...")
    te2 = fold_preds.get("F2", pd.DataFrame())
    frozen_sum = {"ok": False}
    blind_result = "NOT_RUN"
    if len(te2) and "p_FULL_T2735U" in te2.columns:
        prim = te2.copy()
        prim["p_model"] = prim["p_FULL_T2735U"]
        frozen_sum = run_frozen_eval(prim, "F2_FULL_T2735U_PRIMARY_35_70")
        blind_result = frozen_sum.get("blind_result", "NOT_RUN")

    # ---------------- assemble result JSON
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
                "rec-yards real Kalshi asks come from derived week-16 rows (16 games, 5 ET dates, "
                "1 settled game HOU_PHI)."),
            "weekly_history": "weekly nflverse stats 2020-2026 for defense slot/TE target funnel priors",
            "pbp_history": "PBP 2023-2026 + FTN participation 2023-2025 (coverage shell rates); no local PBP 2020-2022",
        },
        "features": {
            "variants": {k: v for k, v in VARIANT_FEATS.items()},
            "shell_cov_features": SHELL_COV,
            "shell_depth_features": SHELL_DEPTH,
            "weekly_funnel_features": SHELL_WK,
            "pbp_player_features": PBP_PLAYER,
            "interaction_features": INTER_FEATS,
            "creative_t2735u": CREATIVE_FEATS,
            "slot_proxy_rule": "WR with strictly prior adot_ewm5 <= 10.5 OR tb_nfl_p_short_tgt_share >= 0.40; under_role = slot-WR proxy OR TE",
            "pbp_shell_source": "participation 2023-2025 defense_coverage_type (two_high = COVER_2|COVER_4|COVER_6; incl 2_MAN) / defenders_in_box, strictly prior-5 team games",
            "pbp_depth_source": "PBP 2023-2026 pass_attempt==1 air_yards/pass_location/complete_pass/yards_after_catch, strictly prior-5 team games",
            "weekly_funnel_source": "nfl_week_2020..2026 opponent_team TE/WR targets/receptions/yards/air_yards/adot, strictly prior-5 team games across 2020-2026",
        },
        "hist_results": hist_results,
        "creative_t2735u_results": creative_results,
        "model_tuning": model_tuning,
        "f3_pricing_diagnostic": f3_price,
        "f3_settled_diagnostic": f3_settled,
        "f3_taker_pass": f3_taker_pass,
        "f3_taker_reason": f3_taker_reason,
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

    # ---------------- markdown report
    L = []
    A = L.append
    A("# FBQ-547: NFL Two-High / Cover-2 Shell Defense Funnel -> Underneath Slot-WR & TE Receptions/Yards YES Hidden Locks (35-70c)")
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
      f"in 35-70c band={hist_cov['rows_band_35_70']:,} (under_role slot-WR proxy + TE={hist_cov['rows_under_role_band']:,}); "
      f"games={hist_cov['games_band']}; ET dates={hist_cov['dates_band']}; players={hist_cov['players_band']}.")
    A(f"- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; "
      f"spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0; DNP excluded.")
    A(f"- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
      f"zero gid overlap; strict chronological date order asserted.")
    A(f"- Historical band by market (35-70c): {hist_cov['by_market_band']}; under_role by market: {hist_cov['by_market_under_band']}.")
    A(f"- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): "
      f"quote_time_log rows={coverage['quote_time_log']['rows']:,}, unique legs={coverage['quote_time_log']['unique_legs']:,}, "
      f"ET dates={coverage['quote_time_log']['et_dates']} ({coverage['quote_time_log']['date_min']}..{coverage['quote_time_log']['date_max']}); "
      f"results.jsonl settled binary={coverage['results_jsonl']['n_settled_binary']:,}; "
      f"Nov 28-29 excluded rows={coverage['quote_time_log']['nov28_29_rows']}; full coverage gate={coverage['full_f3_coverage_gate']}.")
    A(f"- NFL prop limitation (honest): quote_time_log has {coverage['quote_time_log']['nfl_player_prop_legs']} "
      f"NFL player-prop legs (series: {coverage['quote_time_log']['nfl_series_breakdown']}); "
      f"results.jsonl has {coverage['results_jsonl']['kxnfl_settled_rows']} settled KXNFL rows. "
      f"Dec-2026 NFL receptions/rec-yards real Kalshi asks are therefore taken from the derived 2026 week-16 rows "
      f"(16 games, {f3_cov_panel['et_dates']} ET dates, {f3_cov_panel['rows_band_35_70']} rows in 35-70c band after spread<=0.05; "
      f"settled rows={f3_cov_panel['settled_rows']} in {f3_cov_panel['settled_games']} game(s)).")
    A("")
    A("## 2. Causal two-high shell / depth-allowed / slot-TE funnel features (t2735u)")
    A("- Clean strictly-lagged role features: ADOT, short/deep target share, target share, targets, WOPR, "
      "route participation, snap share, receiving yards/receptions, prior contested/YAC rates, "
      "slot-WR proxy (prior ADOT<=10.5 or short-target-share>=0.40) and TE role, spread line context.")
    A("- New opponent two-high shell features from FTN participation 2023-2025 (strictly prior-5 team games): "
      "COVER_2, COVER_4, COVER_6, two-high rate (C2+C4+C6), two-high incl 2-Man, COVER_1, COVER_3, man/zone rate, "
      "light-box (<=6) and stacked-box (>=8) rates, avg box, avg pass rushers.")
    A("- New opponent depth-of-target-allowed and slot/TE target-funnel features: PBP 2023-2026 strictly prior-5 team games "
      "(allowed ADOT, short<=10 target rate, middle target rate, short-middle rate, deep>=20 allowed rate, completion rate, "
      "YAC per completion, EPA/pass, TE target rate, underneath and WR-underneath target rate); "
      "weekly nflverse 2020-2026 strictly prior-5 team games (TE target share, TE rec rate, TE/WR ADOT and yards/target, "
      "underneath target share allowed).")
    A("- Creative player PBP priors (2023-2026, strictly prior-5 own games): targets per game, short/middle/short-middle/deep "
      "target share, ADOT, YAC per reception, target share; plus shell x underneath interactions.")
    A(f"- Variants: {', '.join(VARIANTS)}. All use logit(B1_market_close) offset + L2 logistic; "
      f"L2 selected by train-only chronological last-20%-date validation log-loss; fit fold-train only.")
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
    A("## 4. F3 Dec-2026 real Kalshi ask diagnostics")
    for bname, v in f3_price.items():
        A(f"- Band 35-70c ({bname}): n={v['n']} games={v['games']} ET dates={v['et_dates']} "
          f"mean_ask={fmt(v['mean_ask'],4)} mean_model_p={fmt(v['mean_model_p'],4)} "
          f"mean_edge={fmt(v['mean_edge'],4)} mean_ev_post_fee={fmt(v['mean_ev_post_fee'],4)} "
          f"ev_positive_rows={v['n_ev_positive']} games={v['n_games_ev_positive']} dates={v['n_dates_ev_positive']}.")
    if f3_settled.get("n", 0) > 0:
        A(f"- Settled subset diagnostic (n={f3_settled['n']}, {f3_settled['games']} game, {f3_settled['et_dates']} ET date): "
          f"Brier model={fmt(f3_settled.get('brier_model'),5)} vs real ask={fmt(f3_settled.get('brier_market_ask'),5)}, "
          f"log-loss model={fmt(f3_settled.get('log_loss_model'),5)} vs ask={fmt(f3_settled.get('log_loss_market_ask'),5)}, "
          f"hit rate={fmt(f3_settled.get('hit_rate'),4)}, taker ROI post fee (all YES)={fmt(f3_settled.get('roi_post_fee_all_yes'),4,pct=True)}.")
    A(f"- F3 real-ask taker ROI gate on 15+ ET dates: pass={f3_roi_pass} ({f3_taker_reason}).")
    A("")
    A("## 5. Maker fill-conditional simulation (CoS-064 Guardrail 3)")
    A(f"- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: ok={shadow_maker.get('ok')}, "
      f"shadow rows={shadow_maker.get('shadow_rows')}, ET dates={shadow_maker.get('shadow_dates')} (<15 => diagnostic only), "
      f"sports={shadow_maker.get('shadow_sports')}, NFL rows={shadow_maker.get('shadow_nfl_rows')} => no maker claim made.")
    A(f"- Diagnostic cells: {json.dumps(shadow_maker.get('cells_diagnostic', {}))}")
    A("")
    A("## 6. Frozen evaluator & blind recompute (F2 FULL_T2735U primary 35-70c OOS)")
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
        A("- Why it missed: the real-vig closing/consensus_main line already prices the defensive shell, "
          "depth-of-target allowed and slot/TE target funnel; the causal two-high shell / funnel features did not "
          "deliver a clustered out-of-sample Brier/log-loss improvement that survives BH q<=0.05 on both folds. "
          "The Dec-2026 NFL prop real-ask panel has only 5 ET dates (not 15+) and 1 settled game (HOU_PHI), so "
          "the F3 real-ask ROI gate is structurally untestable here.")
        A("- Next hypothesis: build a pregame alignment/slot-formation feed (true slot snap share from player tracking) "
          "and test only on settled multi-date real Kalshi NFL prop asks once 15+ ET dates accumulate; test alt-ladder "
          "relative pricing vs Kalshi main line rather than beating consensus closing main lines.")
    else:
        A("- The winning cells and their exact CIs/q-values are in the JSON; replicate on new dates before live use.")
    A("")
    A("## Guardrails & artifacts")
    A("- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.")
    A("- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, "
      "spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; temp prediction dumps deleted.")
    md_text = "\n".join(L).rstrip() + "\n"

    # ---------------- write artifacts + verify + append master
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
            "## FBQ-547 verified summary (2026-12-25)",
            f"1. **FBQ-547 NFL two-high / cover-2 shell defense funnel -> underneath slot-WR & TE receptions/yards YES (35-70c): verdict={verdict}** "
            f"(EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(TESTS)}, BH q<=0.05={n_bh_pass}, Holm q<=0.05={n_holm_pass}; "
            f"B={B_BOOT} gid/ET-date cluster bootstrap; F3 full quote_time_log+results coverage gate={coverage['full_f3_coverage_gate']}).",
            f"2. **Coverage/guardrails:** historical real-vig book 2023-2025 WR/TE rec+rec-yds rows={hist_cov['rows_after_realvig_spread_filter']:,} "
            f"(35-70c band={hist_cov['rows_band_35_70']:,}, under_role={hist_cov['rows_under_role_band']:,}), games={hist_cov['games_band']}; "
            f"F1 2023->2024 and F2 2023-24->2025 zero gid overlap; translated_main_fair used=0; ET slate_date joins, Nov 28-29 excluded; "
            f"quote_time_log legs={coverage['quote_time_log']['unique_legs']:,} over {coverage['quote_time_log']['et_dates']} ET dates, "
            f"results.jsonl settled={coverage['results_jsonl']['n_settled_binary']:,}; quote_time_log has {coverage['quote_time_log']['nfl_player_prop_legs']} "
            f"NFL player-prop legs and results.jsonl {coverage['results_jsonl']['kxnfl_settled_rows']} settled KXNFL rows.",
            f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main):** hist_score_pass={hist_score_pass}; "
            f"best cell={best_hist.get('test_id') if best_hist else '-'} n={best_hist.get('n') if best_hist else '-'} "
            f"delta={fmt(best_hist.get('delta') if best_hist else None,5)} q_BH={fmt(best_hist.get('q_bh') if best_hist else None,3)}; "
            f"creative t2735u causal PBP/participation/weekly features (two-high shell, depth-allowed, slot/TE target funnel) gave {len(creative_results)} WF univariate cells.",
            f"4. **F3 Dec-2026 real Kalshi asks & maker:** derived week-16 panel rows={f3_cov_panel['rows_band_35_70']} / {f3_cov_panel['games']} games / {f3_cov_panel['et_dates']} ET dates "
            f"(settled rows={f3_cov_panel['settled_rows']}, {f3_cov_panel['settled_games']} game); f3_roi_pass={f3_roi_pass}; "
            f"shadow maker diagnostic ok={shadow_maker.get('ok')} ET dates={shadow_maker.get('shadow_dates')} (<15) NFL prop rows={shadow_maker.get('shadow_nfl_rows')} => no maker claim.",
            f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator+blind_recompute={blind_result} "
            f"(n={frozen_sum.get('metrics', {}).get('n')}) with temp prediction dumps deleted; read-only derived parquet/csv only (zero SQLite opened); "
            f"no live wiring/API/secrets/bets/git commit/push.",
        ]
        text = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        pat = re.compile(r"\n?## FBQ-547 verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
        text = pat.sub("", text).rstrip() + "\n"
        tmp = str(MASTER) + ".fbq547.tmp"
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
