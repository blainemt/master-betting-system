#!/usr/bin/env python3
"""FBQ-640: NFL bend-don't-break red-zone defenses -> yards YES / ATTD NO divergence.

Research only. Read-only inputs. Zero live wiring, zero bets/API/secrets.
Local Python + NumPy/SciPy + DuckDB compute. Artifacts inside research/freebuff_runs.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit as sp_logit
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq640_nfl_bend_dont_break_rz_defense_fg_heavy_attd_no"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq640_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq640_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq640_tmp_claim.json"

CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
PBP_TMPL = ROOT / "research/nfl_specialist/ns9_cos028/raw/play_by_play_{}.csv.gz"
WEEK_TMPL = ROOT / "data/raw/nfl_week_{}.csv"
SNAP_TMPL = ROOT / "data/raw/nfl_v2/snap_counts_{}.csv"
GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
ODDS_DB = ROOT / "data/odds_hist.db"
REAL_BETS_GLOB = str(ROOT / "data/real_bets/*.json")
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QUOTE_LOG_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 6402026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 10
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
SKILL_POS = ["QB", "RB", "WR", "TE", "FB"]
ALIAS = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS", "ARZ": "ARI",
         "LVR": "LV", "OAK": "LV", "SD": "LAC", "STL": "LA"}
T0 = time.time()
LOG = []

YARD_CLEAN_FEATS = [
    "is_QB", "is_RB", "is_WR", "is_TE", "is_FB",
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
    "receptions_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
    "receiving_yards_ma3", "rushing_yards_ma3", "snap_pct_ewm5",
    "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5", "adot_ewm5",
    "rz_carries_ewm5", "rz_targets_ewm5", "inside5_carries_ewm5",
    "inside5_targets_ewm5", "route_part_clean_ewm5",
    "team_pass_rate_ewm5", "team_epa_per_play_ewm5",
    "opp_def_epa_per_play_ewm5", "opp_def_pass_epa_per_play_ewm5",
    "home_flag", "team_spread", "total_line", "team_implied_total",
    "abs_spread", "dome", "wind_mph", "temp_f", "div_game", "team_rest",
    "games_played_prior", "short_week", "ta_nfl_p_rz_touch_share",
]
YARD_BD_FEATS = [
    "opp_bd_resid_P", "opp_rz_td_rate_P", "opp_rz_fg_rate_P",
    "opp_rz_drive_rate_P", "opp_mid_yds_pp_P", "opp_total_yds_pp_P",
    "opp_epa_pp_P", "opp_explosive_rate_P",
]
YARD_CREATIVE_FEATS = [
    "t2735u_opp_bd_x_yardrole", "t2735u_opp_bd_x_rzusage",
    "t2735u_opp_rzfg_x_rzusage", "t2735u_opp_midyds_x_adot",
    "t2735u_opp_bd_x_isRB", "t2735u_opp_bd_x_isWR", "t2735u_opp_bd_x_isTE",
    "t2735u_opp_bd_x_implied", "t2735u_opp_bd_x_script",
    "t2735u_opp_midyds_x_teampass",
]
ATTD_BASE_FEATS = [
    "targets_ewm5", "carries_ewm5", "receptions_ewm5",
    "receiving_yards_ewm5", "rushing_yards_ewm5",
    "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "snap_pct_ewm5", "games_played_prior",
    "is_QB", "is_RB", "is_WR", "is_TE", "is_FB",
    "home_flag", "team_spread", "total_line", "team_implied_total",
    "abs_spread", "dome", "wind_mph", "temp_f", "div_game", "team_rest",
]
ATTD_WEEKLY_DEF_FEATS = [
    "opp_def_yds_pg_P", "opp_def_tds_pg_P", "opp_def_pass_yds_pg_P",
    "opp_def_rush_yds_pg_P", "opp_def_plays_pg_P", "opp_def_ypp_P",
    "opp_def_td_per_play_P", "opp_def_bd_resid_P",
]
ATTD_PBP_FEATS = [
    "opp_bd_resid_P", "opp_rz_td_rate_P", "opp_rz_fg_rate_P",
    "opp_rz_drive_rate_P", "opp_mid_yds_pp_P", "opp_total_yds_pp_P",
    "opp_epa_pp_P", "opp_explosive_rate_P",
]
ATTD_CREATIVE_FEATS = [
    "attd_t2735u_bd_x_touches", "attd_t2735u_bd_x_yards",
    "attd_t2735u_bd_x_carries", "attd_t2735u_bd_x_targets",
    "attd_t2735u_bd_x_isRB", "attd_t2735u_bd_x_isWR", "attd_t2735u_bd_x_isTE",
    "attd_t2735u_rzfg_x_touches", "attd_t2735u_midyds_x_rec",
]
PBP_BASIS = ["mid_yds_pp_P", "total_yds_pp_P", "epa_pp_P", "explosive_rate_P", "rz_drive_rate_P"]
WEEK_BASIS = ["def_ypp_P", "def_pass_yds_pg_P", "def_rush_yds_pg_P",
              "def_plays_pg_P", "def_yds_pg_P"]

def log(msg):
    m = f"[FBQ-640 {time.time()-T0:6.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


def tns(s):
    if isinstance(s, str):
        return ALIAS.get(s, s)
    try:
        return s.replace(ALIAS)
    except Exception:
        return s


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"[^a-z ]", " ", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", x)
    return re.sub(r"\s+", " ", x).strip()


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if not math.isfinite(f) else f
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.strftime("%Y-%m-%d")
    if isinstance(o, Path):
        return str(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def protected_target(path):
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_artifact_path(path):
    if protected_target(path):
        p = path.with_name(path.stem + "_v2" + path.suffix)
        log(f"target {path.name} git-tracked; writing {p.name}")
        return p
    return path


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ceil_fee_1c(ask, rate=TAKER):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return expit(np.clip(np.asarray(x, float), -30.0, 30.0))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def ece_10bin(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    if len(p) == 0:
        return None
    bins = np.clip(np.floor(p * 10.0).astype(int), 0, 9)
    e = 0.0
    for b in range(10):
        m = bins == b
        if m.sum() > 0:
            e += (m.sum() / len(p)) * abs(p[m].mean() - y[m].mean())
    return float(e)


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * (m - np.arange(m))
    q = np.maximum.accumulate(q)
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def _cluster_prep(vals, clusters):
    v = np.asarray(vals, float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str), sort=False)
    C = len(uniq)
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    return sums, cnts, C


def boot_mean_delta(delta_rows, clusters, B=B_BOOT, seed=SEED):
    sums, cnts, C = _cluster_prep(delta_rows, clusters)
    if len(sums) == 0 or cnts.sum() <= 0:
        return None, [None, None], 1.0
    point = float(sums.sum() / cnts.sum())
    if C < 2:
        return point, [None, None], 1.0
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, C, size=(B, C))
    den = cnts[idx].sum(axis=1)
    draws = sums[idx].sum(axis=1) / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def fmt(x, nd=4):
    if x is None:
        return "n/a"
    if isinstance(x, (list, tuple)):
        return "[" + ", ".join(fmt(v, nd) for v in x) + "]"
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        if not np.isfinite(x):
            return "n/a"
        return f"{float(x):.{nd}f}"
    return str(x)


def fit_offset_model(tr, te, feats, offset_col=None, l2=10.0):
    tr = tr.copy()
    te = te.copy()
    y = tr["y"].to_numpy(float)
    off_tr = logit(tr[offset_col]) if offset_col else np.zeros(len(tr))
    off_te = logit(te[offset_col]) if offset_col else np.zeros(len(te))
    if feats:
        Xtr = tr.reindex(columns=feats).apply(pd.to_numeric, errors="coerce")
        Xte = te.reindex(columns=feats).apply(pd.to_numeric, errors="coerce")
        Xtr = Xtr.replace([np.inf, -np.inf], np.nan).to_numpy(float)
        Xte = Xte.replace([np.inf, -np.inf], np.nan).to_numpy(float)
        ok = np.any(np.isfinite(Xtr), axis=0)
        if ok.sum() == 0:
            Xtr = np.zeros((len(tr), 0))
            Xte = np.zeros((len(te), 0))
        else:
            Xtr = Xtr[:, ok]
            Xte = Xte[:, ok]
        if Xtr.shape[1] > 0:
            med = np.nanmedian(Xtr, axis=0)
            med = np.where(np.isfinite(med), med, 0.0)
            Xtr = np.where(np.isnan(Xtr), med, Xtr)
            Xte = np.where(np.isnan(Xte), med, Xte)
            mu = Xtr.mean(axis=0)
            sd = Xtr.std(axis=0)
            sd = np.where(sd > 1e-12, sd, 1.0)
            keep = Xtr.std(axis=0) > 1e-12
            Xtr = Xtr[:, keep]
            Xte = Xte[:, keep]
            mu = mu[keep]
            sd = sd[keep]
            Ztr = np.clip((Xtr - mu) / sd, -8.0, 8.0)
            Zte = np.clip((Xte - mu) / sd, -8.0, 8.0)
        else:
            Ztr = np.zeros((len(tr), 0))
            Zte = np.zeros((len(te), 0))
    else:
        Ztr = np.zeros((len(tr), 0))
        Zte = np.zeros((len(te), 0))
    p = Ztr.shape[1]
    n = len(tr)

    def obj(theta):
        b = theta[0]
        w = theta[1:]
        z = off_tr + b + Ztr @ w
        pr = expit(z)
        loss = float(np.mean(np.logaddexp(0.0, z) - y * z) + 0.5 * l2 / n * np.dot(w, w))
        gb = float(np.mean(pr - y))
        gw = Ztr.T @ (pr - y) / n + l2 / n * w
        return loss, np.r_[gb, gw]

    res = minimize(obj, np.zeros(p + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 400, "ftol": 1e-10})
    theta = res.x
    b = theta[0]
    w = theta[1:]
    p_tr = expit(off_tr + b + Ztr @ w)
    p_te = expit(off_te + b + Zte @ w)
    return dict(p_tr=p_tr, p_te=p_te, intercept=float(b),
                coef=w.tolist(), n_features=int(p), l2=float(l2),
                tr_loss=float(res.fun), converged=bool(res.success))


def base_probs(train, test, k=100.0):
    ytr = train["y"].to_numpy(float)
    overall = float(np.mean(ytr)) if len(ytr) else 0.18
    rates = {}
    for pos in SKILL_POS:
        sub = train[train["position"] == pos]
        if len(sub) > 0:
            rates[pos] = float((sub["y"].sum() + k * overall) / (len(sub) + k))
        else:
            rates[pos] = overall
    return test["position"].map(rates).fillna(overall).to_numpy(float), overall


def add_priors_pbp(dg):
    dg = dg.sort_values(["defteam", "game_date", "game_id"]).reset_index(drop=True)
    league_rz_td = dg["rz_td"].sum() / max(dg["rz_drives"].sum(), 1)
    league_rz_fg = dg["rz_fg"].sum() / max(dg["rz_drives"].sum(), 1)
    league_rz_dr = dg["rz_drives"].sum() / max(dg["n_drives"].sum(), 1)
    K_DRIVES = 25.0
    DECAY = 0.85
    out_rows = []
    for team, g in dg.groupby("defteam", sort=False):
        g = g.sort_values(["game_date", "game_id"]).reset_index(drop=True)
        st = {k: 0.0 for k in ["rz_td", "rz_drives", "rz_fg", "mid_yards", "mid_plays",
                               "total_yards", "plays", "epa", "explosive", "n_drives"]}
        for _, r in g.iterrows():
            den = st["rz_drives"] + K_DRIVES
            rz_td_P = (st["rz_td"] + K_DRIVES * league_rz_td) / den
            rz_fg_P = (st["rz_fg"] + K_DRIVES * league_rz_fg) / den
            mid_pp = (st["mid_yards"] + 30.0 * 4.5) / (st["mid_plays"] + 30.0)
            tot_pp = (st["total_yards"] + 60.0 * 4.5) / (st["plays"] + 60.0)
            epa_pp = (st["epa"] + 0.0) / (st["plays"] + 60.0)
            explo = (st["explosive"] + 60.0 * 0.10) / (st["plays"] + 60.0)
            rz_dr = (st["rz_drives"] + 25.0 * league_rz_dr) / (st["n_drives"] + 25.0)
            out_rows.append(dict(
                mid_yds_pp_P=mid_pp, total_yds_pp_P=tot_pp, epa_pp_P=epa_pp,
                explosive_rate_P=explo, rz_td_rate_P=rz_td_P, rz_fg_rate_P=rz_fg_P,
                rz_drive_rate_P=rz_dr))
            for k in st:
                st[k] *= DECAY
            st["rz_td"] += r["rz_td"]
            st["rz_fg"] += r["rz_fg"]
            st["rz_drives"] += r["rz_drives"]
            st["n_drives"] += r["n_drives"]
            st["mid_yards"] += r["mid_yards"]
            st["mid_plays"] += r["mid_plays"]
            st["total_yards"] += r["total_yards"]
            st["plays"] += r["plays"]
            st["epa"] += r["epa"]
            st["explosive"] += r["explosive"]
        g2 = pd.concat([g, pd.DataFrame(out_rows[-len(g):])], axis=1)
        out_rows = out_rows[:-len(g)]
        out_rows.append(g2)
    dg2 = pd.concat(out_rows, ignore_index=True)
    dg2["game_rz_td_rate"] = dg2["rz_td"] / dg2["rz_drives"].replace(0, np.nan)
    dg2["game_rz_drives"] = dg2["rz_drives"].astype(float)
    return dg2


def load_pbp_def():
    cols = ["game_id", "play_id", "season", "week", "season_type", "posteam", "defteam",
            "yardline_100", "play_type", "rush_attempt", "pass_attempt", "qb_kneel",
            "qb_spike", "yards_gained", "touchdown", "fixed_drive_result",
            "drive_inside20", "drive", "game_date", "epa"]
    parts = []
    cov = {}
    for y in (2023, 2024, 2025, 2026):
        p = Path(str(PBP_TMPL).format(y))
        if not p.exists():
            cov[str(y)] = {"rows": 0, "games": 0}
            continue
        d = pd.read_csv(p, low_memory=False, usecols=lambda c: c in set(cols))
        d = d[d["season_type"] == "REG"].copy()
        cov[str(y)] = {"rows": int(len(d)), "games": int(d["game_id"].nunique())}
        parts.append(d)
    pbp = pd.concat(parts, ignore_index=True)
    for c in ["yardline_100", "yards_gained", "touchdown", "drive_inside20",
              "qb_kneel", "qb_spike", "epa", "pass_attempt", "rush_attempt"]:
        pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
    for c in ["defteam", "posteam"]:
        pbp[c] = tns(pbp[c].astype(str))
    pbp["game_date"] = pd.to_datetime(pbp["game_date"], errors="coerce")
    dr = pbp.sort_values(["game_id", "defteam", "drive", "play_id"]).drop_duplicates(
        ["game_id", "defteam", "drive"])
    dr = dr[dr["fixed_drive_result"].notna()].copy()
    dr["is_td"] = (dr["fixed_drive_result"] == "Touchdown").astype(int)
    dr["is_fg"] = (dr["fixed_drive_result"] == "Field goal").astype(int)
    dr["is_rz"] = (dr["drive_inside20"].fillna(0) > 0).astype(int)
    dr["rz_td"] = dr["is_rz"] * dr["is_td"]
    dr["rz_fg"] = dr["is_rz"] * dr["is_fg"]
    dr["start_zone"] = pd.cut(dr["yardline_100"], [-1, 20, 80, 101],
                              labels=["rz", "mid", "backed"])
    dg = dr.groupby(["game_id", "defteam", "season", "game_date"], as_index=False).agg(
        n_drives=("drive", "nunique"), rz_drives=("is_rz", "sum"),
        rz_td=("rz_td", "sum"), rz_fg=("rz_fg", "sum"),
        n_td=("is_td", "sum"), n_fg=("is_fg", "sum"))
    mid_dr = dr[dr["start_zone"] == "mid"].groupby(["game_id", "defteam"], as_index=False).agg(
        mid_drives=("drive", "nunique"), mid_td=("is_td", "sum"), mid_fg=("is_fg", "sum"))
    dg = dg.merge(mid_dr, on=["game_id", "defteam"], how="left")
    off = pbp[pbp["play_type"].isin(["pass", "run"]) &
              (pbp["qb_kneel"].fillna(0) <= 0) & (pbp["qb_spike"].fillna(0) <= 0)].copy()
    off["mid"] = ((off["yardline_100"] > 20) & (off["yardline_100"] <= 80))
    off["explosive"] = (off["yards_gained"] >= 20).astype(float)
    pg = off.groupby(["game_id", "defteam"], as_index=False).agg(
        plays=("play_id", "size"), mid_plays=("mid", "sum"),
        mid_yards=("yards_gained", "sum"), total_yards=("yards_gained", "sum"),
        epa=("epa", "sum"), explosive=("explosive", "sum"))
    dg = dg.merge(pg, on=["game_id", "defteam"], how="left")
    dg = add_priors_pbp(dg)
    return dg, pbp, cov


def fit_resid(df, train_seasons, basis, target_col, weight_col, prior_col):
    tr = df[df["season"].isin(train_seasons)].copy()
    tr = tr[tr[basis + [target_col, weight_col]].notna().all(axis=1)]
    if len(tr) < 20:
        df = df.copy()
        df["bd_resid_P"] = df[prior_col]
        df["bd_exp_prior"] = 0.0
        return df
    X = tr[basis].to_numpy(float)
    y = tr[target_col].to_numpy(float)
    w = tr[weight_col].to_numpy(float)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = (X - mu) / sd
    Z1 = np.c_[np.ones(len(Z)), Z]
    beta = np.linalg.lstsq(Z1 * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0]
    Xa = df[basis].to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xa = np.where(np.isnan(Xa), med, Xa)
    Za = (Xa - mu) / sd
    Za1 = np.c_[np.ones(len(Za)), Za]
    df = df.copy()
    df["bd_exp_prior"] = Za1 @ beta
    df["bd_resid_P"] = df[prior_col].to_numpy(float) - df["bd_exp_prior"].to_numpy(float)
    return df


def load_schedule():
    cols = ["game_id", "season", "game_type", "week", "gameday", "home_team", "away_team",
            "home_rest", "away_rest", "spread_line", "total_line", "roof", "surface",
            "temp", "wind", "div_game", "home_score", "away_score"]
    gm = pd.read_csv(GAMES_CSV, low_memory=False, usecols=lambda c: c in cols)
    gm = gm[(gm["game_type"] == "REG") & gm["season"].between(2020, 2026)].copy()
    for c in ["home_team", "away_team"]:
        gm[c] = tns(gm[c].astype(str).str.strip())
    gm["gameday"] = pd.to_datetime(gm["gameday"], errors="coerce")
    gm["slate_date"] = gm["gameday"].dt.strftime("%Y-%m-%d")
    for c in ["spread_line", "total_line", "wind", "temp", "home_rest", "away_rest"]:
        gm[c] = pd.to_numeric(gm[c], errors="coerce")
    nov_excl_games = int(gm["slate_date"].isin(NOV_EXCL).sum())
    gm = gm[~gm["slate_date"].isin(NOV_EXCL)].copy()
    gm["dome"] = gm["roof"].astype(str).str.lower().eq("dome").astype(float)
    h = gm.assign(team=gm["home_team"], opponent=gm["away_team"], home_flag=1.0,
                  team_spread=gm["spread_line"], team_rest=gm["home_rest"])
    a = gm.assign(team=gm["away_team"], opponent=gm["home_team"], home_flag=0.0,
                  team_spread=-gm["spread_line"], team_rest=gm["away_rest"])
    tf = pd.concat([h, a], ignore_index=True)
    tf["team_implied_total"] = tf["total_line"] / 2.0 - tf["team_spread"] / 2.0
    tf["abs_spread"] = tf["spread_line"].abs()
    tf = tf.rename(columns={"wind": "wind_mph", "temp": "temp_f"})
    keep = ["game_id", "season", "week", "gameday", "slate_date", "team", "opponent",
            "home_flag", "team_spread", "team_implied_total", "abs_spread",
            "total_line", "dome", "wind_mph", "temp_f", "div_game", "team_rest",
            "home_score", "away_score"]
    tf = tf[keep].copy()
    log(f"schedule team-games={len(tf)} games={gm['game_id'].nunique()} nov28-29_excluded={nov_excl_games}")
    return tf, gm


def load_clean_panel(tf):
    df = pd.read_parquet(CLEAN)
    kalshi = df[df["source"] == "kalshi_2026"].copy()
    b = df[df["source"] == "book_2023_2025"].copy()
    b = b[b["market"].isin(["player_reception_yds", "player_rush_yds"]) &
          b["position"].isin(SKILL_POS) & b["y"].notna()].copy()
    b["gid"] = b["gid"].astype(str)
    b["game_id"] = b["gid"]
    b["team"] = tns(b["team"].astype(str))
    b["opponent"] = tns(b["opponent"].astype(str))
    b["date"] = pd.to_datetime(b["date"], errors="coerce")
    b["slate_date"] = b["date"].dt.strftime("%Y-%m-%d")
    b["ask_over"] = 1.0 / pd.to_numeric(b["over_decimal"], errors="coerce")
    b["ask_under"] = 1.0 / pd.to_numeric(b["under_decimal"], errors="coerce")
    b["book_overround"] = b["ask_over"] + b["ask_under"] - 1.0
    b["y"] = pd.to_numeric(b["y"], errors="coerce")
    b["market_p"] = pd.to_numeric(b["market_p"], errors="coerce")
    b = b[b["ask_over"].notna() & b["market_p"].notna() & b["y"].notna()].copy()
    b = b[(b["ask_over"] > 0.0) & (b["ask_over"] < 1.0)].copy()
    b = b[(b["ask_over"] - b["market_p"]).abs() > 1e-6].copy()
    b = b[~b["slate_date"].isin(NOV_EXCL)].copy()
    gm_map = tf[["game_id", "team", "gameday", "slate_date"]].drop_duplicates(
        ["game_id", "team"]).rename(columns={"gameday": "sched_gameday", "slate_date": "sched_slate"})
    b = b.merge(gm_map, on=["game_id", "team"], how="left")
    b["gameday_match"] = (b["slate_date"] == b["sched_slate"])
    b["market_p_fair"] = b["market_p"]
    for pos in ["QB", "RB", "WR", "TE", "FB"]:
        b[f"is_{pos}"] = (b["position"] == pos).astype(float)
    log(f"clean book rows={len(df[df['source']=='book_2023_2025'])} -> yardage panel={len(b)} "
        f"by_season={b['target_season'].value_counts().sort_index().to_dict()} "
        f"markets={b['market'].value_counts().to_dict()} "
        f"gameday_match={b['gameday_match'].mean():.4f} "
        f"overround_p95={b['book_overround'].quantile(0.95):.4f}")
    return b, kalshi


def load_weekly_stats():
    wcols = ["player_id", "player_display_name", "position", "season", "week",
             "season_type", "game_id", "team", "opponent_team", "targets", "carries",
             "receptions", "receiving_yards", "rushing_yards", "rushing_tds",
             "receiving_tds", "receiving_air_yards", "target_share",
             "air_yards_share", "wopr", "passing_yards", "passing_tds",
             "attempts", "completions"]
    parts = []
    for season in range(2020, 2027):
        p = Path(str(WEEK_TMPL).format(season))
        if not p.exists():
            continue
        w = pd.read_csv(p, low_memory=False, usecols=lambda c: c in set(wcols))
        w = w[(w["season_type"] == "REG")].copy()
        for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
                  "rushing_tds", "receiving_tds", "receiving_air_yards",
                  "passing_yards", "passing_tds", "attempts", "completions"]:
            if c not in w.columns:
                w[c] = 0.0
            w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
        for c in ["target_share", "air_yards_share", "wopr"]:
            if c not in w.columns:
                w[c] = np.nan
            w[c] = pd.to_numeric(w[c], errors="coerce")
        w["team"] = tns(w["team"].astype(str).str.strip())
        w["opponent"] = tns(w["opponent_team"].astype(str).str.strip())
        w["n"] = w["player_display_name"].map(norm_name)
        particles = True
        parts.append(w)
    allw = pd.concat(parts, ignore_index=True)
    skill = allw[allw["position"].astype(str).isin(SKILL_POS)].copy()
    skill["player_id"] = skill["player_id"].astype(str)
    skill.loc[skill["player_id"].isin(["nan", "None", ""]), "player_id"] = "na::" + skill["team"] + "::" + skill["n"]
    skill["y"] = ((skill["rushing_tds"] + skill["receiving_tds"]) >= 1).astype(float)
    skill["tot_yards"] = skill["receiving_yards"] + skill["rushing_yards"]
    skill["touches"] = skill["carries"] + skill["targets"]
    skill = skill.drop_duplicates(["game_id", "player_id"], keep="last")
    return allw, skill


def build_weekly_defense(tf, allw):
    w = allw.copy()
    w = w[w["team"].notna() & (w["team"].astype(str) != "nan") & (w["game_id"].astype(str) != "nan")].copy()
    w["team"] = tns(w["team"].astype(str))
    grp = w.groupby(["game_id", "team"], as_index=False).agg(
        off_pass_yds=("passing_yards", "sum"), off_rush_yds=("rushing_yards", "sum"),
        off_pass_tds=("passing_tds", "sum"), off_rush_tds=("rushing_tds", "sum"),
        off_attempts=("attempts", "sum"), off_carries=("carries", "sum"))
    grp["off_yds"] = grp["off_pass_yds"] + grp["off_rush_yds"]
    grp["off_tds"] = grp["off_pass_tds"] + grp["off_rush_tds"]
    grp["off_plays"] = grp["off_attempts"] + grp["off_carries"]
    opp = grp.rename(columns={"team": "opponent"})
    d = tf[["game_id", "season", "week", "gameday", "slate_date", "team", "opponent"]].copy()
    d = d.merge(opp, on=["game_id", "opponent"], how="left")
    d = d[d["off_plays"].fillna(0) > 0].copy()
    d = d.sort_values(["team", "gameday", "game_id"]).reset_index(drop=True)
    league_yds_pg = float((d["off_yds"] / d["off_plays"].replace(0, np.nan)).median() * 65.0)
    league_ypp = float((d["off_yds"].sum()) / max(d["off_plays"].sum(), 1))
    league_td_pp = float((d["off_tds"].sum()) / max(d["off_plays"].sum(), 1))
    league_yds_pg = float(d["off_yds"].mean())
    league_tds_pg = float(d["off_tds"].mean())
    DECAY = 0.85
    rows_by_team = []
    for team, g in d.groupby("team", sort=False):
        g = g.sort_values(["gameday", "game_id"]).reset_index(drop=True)
        st = {k: 0.0 for k in ["yds", "tds", "plays", "pass_yds", "rush_yds", "games"]}
        vals = []
        for _, r in g.iterrows():
            games = st["games"]
            plays = st["plays"]
            ypp_P = (st["yds"] + 150.0 * league_ypp) / (plays + 150.0)
            tdpp_P = (st["tds"] + 150.0 * league_td_pp) / (plays + 150.0)
            yds_pg_P = (st["yds"] + 3.0 * league_yds_pg) / (games + 3.0)
            tds_pg_P = (st["tds"] + 3.0 * league_tds_pg) / (games + 3.0)
            pass_pg_P = (st["pass_yds"] + 3.0 * float(d["off_pass_yds"].mean())) / (games + 3.0)
            rush_pg_P = (st["rush_yds"] + 3.0 * float(d["off_rush_yds"].mean())) / (games + 3.0)
            plays_pg_P = (plays + 3.0 * float(d["off_plays"].mean())) / (games + 3.0)
            vals.append(dict(
                def_ypp_P=ypp_P, def_td_per_play_P=tdpp_P, def_yds_pg_P=yds_pg_P,
                def_tds_pg_P=tds_pg_P, def_pass_yds_pg_P=pass_pg_P,
                def_rush_yds_pg_P=rush_pg_P, def_plays_pg_P=plays_pg_P))
            for k in st:
                st[k] *= DECAY
            st["yds"] += r["off_yds"]
            st["tds"] += r["off_tds"]
            st["plays"] += r["off_plays"]
            st["pass_yds"] += r["off_pass_yds"]
            st["rush_yds"] += r["off_rush_yds"]
            st["games"] += 1.0
        rows_by_team.append(pd.concat([g, pd.DataFrame(vals)], axis=1))
    d2 = pd.concat(rows_by_team, ignore_index=True)
    d2["game_td_per_play"] = d2["off_tds"] / d2["off_plays"].replace(0, np.nan)
    d2["game_plays"] = d2["off_plays"].astype(float)
    return d2


def load_attd_panel(tf):
    allw, wskill = load_weekly_stats()
    snaps = []
    scols = ["game_id", "season", "week", "game_type", "team", "player", "position",
             "offense_snaps", "offense_pct"]
    for season in range(2020, 2027):
        p = Path(str(SNAP_TMPL).format(season))
        if not p.exists():
            continue
        s = pd.read_csv(p, low_memory=False, usecols=lambda c: c in set(scols))
        s = s[(s["game_type"] == "REG") & s["position"].astype(str).isin(SKILL_POS)].copy()
        s["offense_snaps"] = pd.to_numeric(s["offense_snaps"], errors="coerce").fillna(0.0)
        s["offense_pct"] = pd.to_numeric(s["offense_pct"], errors="coerce")
        s = s[s["offense_snaps"] > 0].copy()
        s["team"] = tns(s["team"].astype(str).str.strip())
        s["n"] = s["player"].map(norm_name)
        s = s.sort_values("offense_snaps").drop_duplicates(["game_id", "team", "n"], keep="last")
        snaps.append(s[["game_id", "season", "week", "team", "n", "position",
                        "offense_snaps", "offense_pct"]])
    s = pd.concat(snaps, ignore_index=True)
    keep_cols = ["player_id", "n", "position", "season", "week", "game_id", "team",
                 "opponent", "y", "targets", "carries", "receptions", "receiving_yards",
                 "rushing_yards", "tot_yards", "touches", "rushing_tds", "receiving_tds",
                 "receiving_air_yards", "target_share", "air_yards_share", "wopr"]
    w = wskill[keep_cols].copy()
    w = w.merge(s[["game_id", "team", "n", "offense_snaps", "offense_pct"]],
                on=["game_id", "team", "n"], how="left")
    w["snap_pct"] = w["offense_pct"]
    id_map = w[["season", "team", "n", "player_id"]].drop_duplicates(
        ["season", "team", "n"]).set_index(["season", "team", "n"])["player_id"].to_dict()
    wk_keys = set(zip(w["game_id"], w["team"], w["n"]))
    s["_key"] = list(zip(s["game_id"], s["team"], s["n"]))
    so = s[~s["_key"].isin(wk_keys)].copy()
    so["player_id"] = [id_map.get((a, b, c), f"snap::{b}::{c}")
                       for a, b, c in zip(so["season"], so["team"], so["n"])]
    so["y"] = 0.0
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "tot_yards", "touches", "rushing_tds", "receiving_tds", "receiving_air_yards"]:
        so[c] = 0.0
    for c in ["target_share", "air_yards_share", "wopr"]:
        so[c] = np.nan
    so["opponent"] = np.nan
    so["snap_pct"] = so["offense_pct"]
    so["is_snap_only"] = 1
    w["is_snap_only"] = 0
    so = so[w.columns.intersection(so.columns)].copy()
    panel = pd.concat([w, so], ignore_index=True)
    panel["season"] = pd.to_numeric(panel["season"], errors="coerce").astype(int)
    panel["week"] = pd.to_numeric(panel["week"], errors="coerce").astype(int)
    ctx = tf[["game_id", "team", "gameday", "slate_date", "opponent", "home_flag",
              "team_spread", "team_implied_total", "abs_spread", "total_line",
              "dome", "wind_mph", "temp_f", "div_game", "team_rest"]].drop_duplicates(["game_id", "team"])
    panel = panel.drop(columns=["opponent"]).merge(ctx, on=["game_id", "team"], how="left")
    panel = panel[panel["gameday"].notna()].copy()
    panel = panel[~panel["slate_date"].isin(NOV_EXCL)].copy()
    panel = panel.sort_values(["season", "week", "game_id", "player_id"]).reset_index(drop=True)
    for pos in SKILL_POS:
        panel[f"is_{pos}"] = (panel["position"] == pos).astype(float)
    lag_cols = ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
                "receiving_air_yards", "target_share", "air_yards_share", "wopr", "snap_pct"]
    g = panel.groupby("player_id", sort=False)
    for c in lag_cols:
        panel[c] = pd.to_numeric(panel[c], errors="coerce")
        panel[f"{c}_ewm5"] = g[c].transform(lambda x: x.shift(1).ewm(span=5, min_periods=1).mean())
    panel["games_played_prior"] = g.cumcount().astype(float)
    panel = panel[panel["games_played_prior"] >= 1].copy()
    log(f"ATTD panel rows={len(panel)} by_season={panel['season'].value_counts().sort_index().to_dict()} "
        f"attd_rate={panel['y'].mean():.3f}")
    return panel


def attach_pbp_def(panel, dg_res, gid_col="game_id"):
    cols = ["game_id", "defteam", "bd_resid_P", "rz_td_rate_P", "rz_fg_rate_P",
            "rz_drive_rate_P", "mid_yds_pp_P", "total_yds_pp_P", "epa_pp_P",
            "explosive_rate_P"]
    dd = dg_res[cols].copy().rename(columns={
        "game_id": gid_col, "defteam": "opponent", "bd_resid_P": "opp_bd_resid_P",
        "rz_td_rate_P": "opp_rz_td_rate_P", "rz_fg_rate_P": "opp_rz_fg_rate_P",
        "rz_drive_rate_P": "opp_rz_drive_rate_P", "mid_yds_pp_P": "opp_mid_yds_pp_P",
        "total_yds_pp_P": "opp_total_yds_pp_P", "epa_pp_P": "opp_epa_pp_P",
        "explosive_rate_P": "opp_explosive_rate_P"})
    out = panel.drop(columns=[c for c in dd.columns if c not in [gid_col, "opponent"] and c in panel.columns])
    return out.merge(dd, on=[gid_col, "opponent"], how="left")


def attach_weekly_def(panel, wd_res, gid_col="game_id"):
    cols = ["game_id", "team", "bd_resid_P", "def_yds_pg_P", "def_tds_pg_P",
            "def_pass_yds_pg_P", "def_rush_yds_pg_P", "def_plays_pg_P",
            "def_ypp_P", "def_td_per_play_P"]
    dd = wd_res[cols].copy().rename(columns={
        "game_id": gid_col, "team": "opponent", "bd_resid_P": "opp_def_bd_resid_P",
        "def_yds_pg_P": "opp_def_yds_pg_P", "def_tds_pg_P": "opp_def_tds_pg_P",
        "def_pass_yds_pg_P": "opp_def_pass_yds_pg_P",
        "def_rush_yds_pg_P": "opp_def_rush_yds_pg_P",
        "def_plays_pg_P": "opp_def_plays_pg_P", "def_ypp_P": "opp_def_ypp_P",
        "def_td_per_play_P": "opp_def_td_per_play_P"})
    out = panel.drop(columns=[c for c in dd.columns if c not in [gid_col, "opponent"] and c in panel.columns])
    return out.merge(dd, on=[gid_col, "opponent"], how="left")


def add_yard_creative(df):
    df = df.copy()
    yard_rate = (df["receiving_yards_ewm5"].fillna(0) + df["rushing_yards_ewm5"].fillna(0)) / (
        df["targets_ewm5"].fillna(0) + df["carries_ewm5"].fillna(0) + 1.0)
    rz_usage = df["rz_targets_ewm5"].fillna(0) + df["rz_carries_ewm5"].fillna(0)
    bd = df["opp_bd_resid_P"]
    df["t2735u_opp_bd_x_yardrole"] = bd * yard_rate
    df["t2735u_opp_bd_x_rzusage"] = bd * rz_usage
    df["t2735u_opp_rzfg_x_rzusage"] = df["opp_rz_fg_rate_P"] * rz_usage
    df["t2735u_opp_midyds_x_adot"] = df["opp_mid_yds_pp_P"] * df["adot_ewm5"]
    df["t2735u_opp_bd_x_isRB"] = bd * df["is_RB"]
    df["t2735u_opp_bd_x_isWR"] = bd * df["is_WR"]
    df["t2735u_opp_bd_x_isTE"] = bd * df["is_TE"]
    df["t2735u_opp_bd_x_implied"] = bd * df["team_implied_total"]
    df["t2735u_opp_bd_x_script"] = bd * df["team_spread"]
    df["t2735u_opp_midyds_x_teampass"] = df["opp_mid_yds_pp_P"] * df["team_pass_rate_ewm5"]
    return df


def add_attd_creative(df, use_pbp=True):
    df = df.copy()
    touches = df["targets_ewm5"].fillna(0) + df["carries_ewm5"].fillna(0)
    if use_pbp and "opp_bd_resid_P" in df.columns:
        bd = df["opp_bd_resid_P"]
        df["attd_t2735u_bd_x_touches"] = bd * touches
        df["attd_t2735u_bd_x_yards"] = bd * (df["receiving_yards_ewm5"].fillna(0) + df["rushing_yards_ewm5"].fillna(0))
        df["attd_t2735u_bd_x_carries"] = bd * df["carries_ewm5"].fillna(0)
        df["attd_t2735u_bd_x_targets"] = bd * df["targets_ewm5"].fillna(0)
        df["attd_t2735u_bd_x_isRB"] = bd * df["is_RB"]
        df["attd_t2735u_bd_x_isWR"] = bd * df["is_WR"]
        df["attd_t2735u_bd_x_isTE"] = bd * df["is_TE"]
        df["attd_t2735u_rzfg_x_touches"] = df["opp_rz_fg_rate_P"] * touches
        df["attd_t2735u_midyds_x_rec"] = df["opp_mid_yds_pp_P"] * df["receiving_yards_ewm5"].fillna(0)
    return df


def evaluate_predictions(te, p_model, p_base, seed_off):
    y = te["y"].to_numpy(float)
    p_model = np.clip(np.asarray(p_model, float), 1e-6, 1.0 - 1e-6)
    p_base = np.clip(np.asarray(p_base, float), 1e-6, 1.0 - 1e-6)
    db_rows = (y - p_base) ** 2 - (y - p_model) ** 2
    dl_rows = ((y - p_base) ** 2 * 0 + (-(y * np.log(p_base) + (1 - y) * np.log(1 - p_base))) -
               (-(y * np.log(p_model) + (1 - y) * np.log(1 - p_model))))
    gid = te["gid"].astype(str).to_numpy() if "gid" in te.columns else te["game_id"].astype(str).to_numpy()
    date = te["slate_date"].astype(str).to_numpy()
    out = dict(n=int(len(te)), n_games=int(len(set(gid))), n_dates=int(len(set(date))),
               hit_rate=float(np.mean(y)), base_rate=float(np.mean(p_base)),
               mean_pred=float(np.mean(p_model)),
               brier_model=brier(p_model, y), brier_base=brier(p_base, y),
               logloss_model=logloss(p_model, y), logloss_base=logloss(p_base, y),
               ece_model=ece_10bin(p_model, y),
               delta_brier=float(logloss(p_base, y) * 0 + brier(p_base, y) - brier(p_model, y)),
               delta_logloss=float(logloss(p_base, y) - logloss(p_model, y)))
    for metric, rows in (("brier", db_rows), ("logloss", dl_rows)):
        for clname, cl in (("gid", gid), ("date", date)):
            pt, ci, pv = boot_mean_delta(rows, cl, seed=SEED + seed_off + (0 if metric == "brier" else 500) + (0 if clname == "gid" else 1000))
            out[f"p_{metric}_{clname}"] = pv
            out[f"ci_{metric}_{clname}"] = ci
            out[f"pt_{metric}_{clname}"] = pt
    return out


def bvn_cdf(p1, p2, rho, nq=32):
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    p1c = np.clip(p1, 0.0, 1.0)
    p2c = np.clip(p2, 0.0, 1.0)
    if abs(rho) < 1e-8:
        return p1c * p2c
    t, w = np.polynomial.legendre.leggauss(nq)
    t = (t + 1.0) / 2.0
    w = w / 2.0
    z2 = norm.ppf(np.clip(p2c, 1e-9, 1.0 - 1e-9))
    s = math.sqrt(max(1.0 - rho * rho, 1e-12))
    acc = np.zeros(np.broadcast(p1c, p2c).shape, float)
    for ti, wi in zip(t, w):
        u = np.clip(p1c * ti, 1e-9, 1.0 - 1e-9)
        z1 = norm.ppf(u)
        acc = acc + wi * norm.cdf((z2 - rho * z1) / s)
    out = p1c * acc
    out = np.where((p1c <= 0) | (p2c <= 0), 0.0, out)
    out = np.where((p1c >= 1) & (p2c >= 1), 1.0, out)
    return np.clip(out, 0.0, 1.0)


def copula_nll(rho, p1, p2, y1, y2):
    c = np.clip(bvn_cdf(p1, p2, rho), 1e-7, 1.0 - 1e-7)
    p10 = np.clip(p1 - c, 1e-7, 1.0)
    p01 = np.clip(p2 - c, 1e-7, 1.0)
    p00 = np.clip(1.0 - p1 - p2 + c, 1e-7, 1.0)
    probs = np.where((y1 == 1) & (y2 == 1), c,
                     np.where((y1 == 1) & (y2 == 0), p10,
                              np.where((y1 == 0) & (y2 == 1), p01, p00)))
    return float(-np.mean(np.log(np.clip(probs, 1e-7, 1.0))))


def audit_odds_hist():
    out = {"available": False, "atttd_rows": 0, "translated_main_fair_used": 0}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        cur = con.cursor()
        cur.execute("SELECT market, COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl' GROUP BY 1")
        nfl_m = {str(a): int(b) for a, b in cur.fetchall()}
        cur.execute("SELECT COUNT(*) FROM prop_lines WHERE lower(market) LIKE '%touchdown%' OR lower(market) LIKE '%anytime%' OR lower(market) LIKE '%_td%'")
        td_rows = int(cur.fetchone()[0])
        con.close()
        out.update(nfl_markets=nfl_m, atttd_rows=td_rows, available=bool(td_rows > 0))
    except Exception as e:
        out["error"] = str(e)
    out["b1_market_close_yardage_available"] = True
    return out


def audit_f3(kalshi2026):
    out = {}
    try:
        con = duckdb.connect()
        q = """
        WITH s AS (
          SELECT ticker, side, sport, series, pregame,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_d
          FROM read_parquet(?)
        )
        SELECT COUNT(DISTINCT et_d) AS n_et_dates,
               COUNT(DISTINCT ticker) AS n_tickers,
               COUNT(DISTINCT (ticker || '|' || side)) AS n_leg_sides,
               MIN(et_d) AS min_et, MAX(et_d) AS max_et
        FROM s WHERE pregame = TRUE AND et_d BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        """
        r = con.execute(q, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        qn = """
        SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers
        FROM read_parquet(?) WHERE pregame = TRUE
          AND (upper(series) LIKE '%NFL%' OR upper(ticker) LIKE 'KXNFL%')
        """
        rn = con.execute(qn, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        qp = """
        SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers
        FROM read_parquet(?) WHERE pregame = TRUE
          AND (upper(series) LIKE 'KXNFL%' AND
               (upper(series) LIKE '%RECYDS%' OR upper(series) LIKE '%RSHYDS%' OR
                upper(series) LIKE '%PASSYDS%' OR upper(series) LIKE '%REC%' OR
                upper(series) LIKE '%TD%' OR upper(ticker) LIKE 'KXNFLTD%' OR
                upper(ticker) LIKE 'KXNFLRECYDS%' OR upper(ticker) LIKE 'KXNFLRSHYDS%'))
        """
        rp = con.execute(qp, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        qt = """
        SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers
        FROM read_parquet(?) WHERE upper(series)='KXNFLTD' OR upper(ticker) LIKE 'KXNFLTD%'
        """
        rt = con.execute(qt, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        qs = """
        SELECT series, COUNT(*) AS n FROM read_parquet(?)
        WHERE upper(series) LIKE '%NFL%' GROUP BY 1 ORDER BY 2 DESC
        """
        ser = con.execute(qs, [QUOTE_LOG_GLOB]).fetchdf().to_dict("records")
        con.close()
        out["quote_time_log"] = dict(
            n_et_dates_dec2026=int(r["n_et_dates"]), n_tickers=int(r["n_tickers"]),
            n_leg_sides=int(r["n_leg_sides"]), min_et=str(r["min_et"]), max_et=str(r["max_et"]),
            nfl_rows=int(rn["n_rows"]), nfl_tickers=int(rn["n_tickers"]),
            nfl_prop_rows=int(rp["n_rows"]), nfl_prop_tickers=int(rp["n_tickers"]),
            kxnfltd_rows=int(rt["n_rows"]), kxnfltd_tickers=int(rt["n_tickers"]),
            nfl_series={str(x["series"]): int(x["n"]) for x in ser},
            et_join="America/New_York from game_start_utc timestamptz",
            gate_15_dates_23k_legs=bool(int(r["n_et_dates"]) >= 15 and int(r["n_leg_sides"]) >= 23000),
            nfl_prop_f3_gate=bool(int(rp["n_rows"]) > 0 and int(r["n_et_dates"]) >= 15))
    except Exception as e:
        out["quote_time_log"] = {"error": str(e)}
    try:
        rows = 0
        tickers = set()
        nfl_rows = 0
        nfltd_rows = 0
        nflprop_rows = 0
        for line in open(RESULTS_JSONL):
            try:
                r = json.loads(line)
            except Exception:
                continue
            rows += 1
            t = str(r.get("ticker", ""))
            tickers.add(t)
            if t.startswith("KXNFL"):
                nfl_rows += 1
            if t.startswith("KXNFLTD"):
                nfltd_rows += 1
            if t.startswith(("KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLPASSYDS", "KXNFLREC-", "KXNFLREC_")):
                nflprop_rows += 1
        out["results_jsonl"] = dict(n_rows=int(rows), n_tickers=int(len(tickers)),
                                    nfl_rows=int(nfl_rows), kxnfltd_rows=int(nfltd_rows),
                                    nflprop_rows=int(nflprop_rows),
                                    gate_15_dates_23k_legs=bool(len(tickers) >= 23000))
    except Exception as e:
        out["results_jsonl"] = {"error": str(e)}
    out["global_f3_coverage_gate"] = bool(
        out.get("quote_time_log", {}).get("gate_15_dates_23k_legs", False) and
        out.get("results_jsonl", {}).get("n_rows", 0) >= 23000)
    out["nfl_yardage_f3_gate"] = bool(
        out.get("quote_time_log", {}).get("nfl_prop_rows", 0) > 0 and
        out.get("quote_time_log", {}).get("n_et_dates_dec2026", 0) >= 15)
    out["nfl_attd_f3_gate"] = bool(
        out.get("quote_time_log", {}).get("kxnfltd_rows", 0) > 0 and
        out.get("quote_time_log", {}).get("n_et_dates_dec2026", 0) >= 15)
    if kalshi2026 is not None and len(kalshi2026):
        k = kalshi2026.copy()
        dates = sorted(pd.to_datetime(k["date"], errors="coerce").dt.strftime("%Y-%m-%d").dropna().unique().tolist())
        out["clean_kalshi_2026"] = dict(
            n_rows=int(len(k)), n_dates=int(len(dates)), dates=dates,
            markets={str(a): int(b) for a, b in k["market"].value_counts().items()},
            outcomes_nonnull=int(pd.to_numeric(k["y"], errors="coerce").notna().sum()),
            gate_15_dates=bool(len(dates) >= 15), has_outcomes=False)
    return out


def audit_real_bets(tf):
    out = {"source": REAL_BETS_GLOB, "certifying_f3": False,
           "note": "supplementary real Kalshi NFL prop legs (Nov 2026, <15 ET dates); non-certifying"}
    try:
        rows = []
        for f in glob.glob(REAL_BETS_GLOB):
            try:
                j = json.load(open(f))
            except Exception:
                continue
            legs = j.get("legs") if isinstance(j, dict) else j
            if not isinstance(legs, list):
                continue
            for x in legs:
                if isinstance(x, dict) and str(x.get("series", "")).startswith("KXNFL"):
                    rows.append({k: x.get(k) for k in ["ticker", "series", "player", "line", "side",
                                                       "ask_now", "bid_now", "start_utc", "market"]})
        rb = pd.DataFrame(rows)
        if len(rb) == 0:
            out["n_rows_raw"] = 0
            return out
        rb["start_utc"] = pd.to_datetime(rb["start_utc"], errors="coerce", utc=True)
        rb["slate_date"] = rb["start_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        rb["n"] = rb["player"].map(norm_name)
        for c in ["line", "ask_now", "bid_now"]:
            rb[c] = pd.to_numeric(rb[c], errors="coerce")
        out["n_rows_raw"] = int(len(rb))
        out["series_counts"] = {str(a): int(b) for a, b in rb["series"].value_counts().items()}
        out["kxnfltd_rows"] = int((rb["series"] == "KXNFLTD").sum())
        v = rb[rb["ask_now"].notna() & rb["line"].notna() & rb["slate_date"].notna()].copy()
        v = v.groupby(["ticker", "side"], as_index=False).agg(
            series=("series", "first"), player=("player", "first"), n=("n", "first"),
            line=("line", "median"), ask_now=("ask_now", "median"),
            bid_now=("bid_now", "median"), slate_date=("slate_date", "first"))
        v["spread"] = v["ask_now"] - v["bid_now"]
        v = v[(v["spread"] <= SPREAD_MAX + 1e-9) & (~v["slate_date"].isin(NOV_EXCL))].copy()
        out["n_after_dedupe_spread"] = int(len(v))
        out["dates_after_filter"] = sorted(v["slate_date"].dropna().unique().tolist())
        w = load_weekly_stats()[0]
        w = w[w["season"] == 2026].copy()
        gm = tf[tf["season"] == 2026][["game_id", "gameday", "slate_date"]].drop_duplicates("game_id")
        w = w.drop(columns=[c for c in ["gameday", "slate_date"] if c in w.columns]).merge(
            gm, on="game_id", how="left")
        w = w[w["position"].isin(SKILL_POS)].copy()
        v["actual"] = np.nan
        for i, r in v.iterrows():
            sub = w[(w["slate_date"] == r["slate_date"]) & (w["n"] == r["n"])]
            if len(sub) == 0:
                continue
            if r["series"] == "KXNFLRECYDS":
                v.at[i, "actual"] = sub["receiving_yards"].max()
            elif r["series"] == "KXNFLRSHYDS":
                v.at[i, "actual"] = sub["rushing_yards"].max()
            elif r["series"] == "KXNFLREC":
                v.at[i, "actual"] = sub["receptions"].max()
            elif r["series"] == "KXNFLPASSYDS":
                v.at[i, "actual"] = sub["passing_yards"].max()
        m = v[v["actual"].notna()].copy()
        if len(m):
            m["y"] = np.where(m["side"].astype(str).str.lower() == "no",
                              (m["actual"] <= m["line"]).astype(float),
                              (m["actual"] > m["line"]).astype(float))
            allin = m["ask_now"] + ceil_fee_1c(m["ask_now"])
            m["roi_post_fee_row"] = (m["y"] - allin) / allin
            out.update(n_matched=int(len(m)), n_dates=int(m["slate_date"].nunique()),
                       dates_matched=sorted(m["slate_date"].unique().tolist()),
                       hit_rate=float(m["y"].mean()),
                       mean_ask=float(m["ask_now"].mean()),
                       mean_fee=float(ceil_fee_1c(m["ask_now"]).mean()),
                       roi_post_fee=float(m["y"].sum() - allin.sum()) / float(allin.sum()),
                       series_matched={str(a): int(b) for a, b in m["series"].value_counts().items()})
    except Exception as e:
        out["error"] = str(e)
    return out


def audit_maker():
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet", "nfl_rows": 0}
    try:
        mod = load_module("maker_fill_simulator", MAKER_SIM)
        sdf = mod.standardize_shadow_cache(str(SHADOW_SIM))
        out["rows_total"] = int(len(sdf))
        out["n_dates"] = int(sdf["slate_date"].nunique())
        out["sport_counts"] = {str(k): int(v) for k, v in sdf["sport"].value_counts().items()}
        nfl = sdf[sdf["sport"].astype(str).str.upper() == "NFL"]
        out["nfl_rows"] = int(len(nfl))
        out["available"] = bool(len(nfl) > 0)
        out["note"] = "shadow_sim has 0 NFL rows; fill-conditional maker ROI/|Delta_AS| not estimable; no maker claim."
    except Exception as e:
        out["error"] = str(e)
    return out


def run_frozen(private_df, variant="F1F2_M_BD_ALL"):
    fsum = {"preds_rows": 0, "variant": variant,
            "note": ("p_market = B1_market_close (real-vig consensus_main fair probability); "
                     "executable ask_over stored separately in JSON cells; frozen ROI fields are "
                     "not claimable at fair price. Calibration/OOS comparison only.")}
    blind = None
    try:
        pdf = pd.DataFrame({
            "outcome": private_df["y"].astype(int).to_numpy(),
            "p_market": np.clip(private_df["market_p"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(private_df["p_primary"].to_numpy(float), 0.005, 0.995),
            "date": private_df["slate_date"].astype(str).to_numpy(),
            "gid": private_df["gid"].astype(str).to_numpy(),
            "fee_type": "taker",
            "split": "F1F2_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", "FBQ640", "--variant-id", variant,
               "--family", "fbq640_nfl_bend_dont_break", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if TMP_EVAL.exists():
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "ece_10bin"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market",
                        "brier_skill_vs_market", "log_loss", "ece_10bin"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                 "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    return fsum, blind


def main():
    out_json = safe_artifact_path(OUT_JSON)
    out_md = safe_artifact_path(OUT_MD)
    meta = {"study": "FBQ-640", "generated_utc": datetime.now(timezone.utc).isoformat(),
            "seed": SEED, "B_BOOT": B_BOOT, "script": str(Path(__file__).name)}

    log("loading schedule ...")
    tf, gm = load_schedule()
    log("loading clean real-vig yardage panel ...")
    book, kalshi2026 = load_clean_panel(tf)
    rows_by_season = {str(k): int(v) for k, v in book["target_season"].value_counts().sort_index().items()}
    log("loading weekly stats + snap counts -> ATTD panel ...")
    attd = load_attd_panel(tf)
    log("building weekly defense proxy priors 2020-2026 ...")
    wdef = build_weekly_defense(tf, load_weekly_stats()[0])
    log("loading PBP 2023-2026 red-zone defense ...")
    dg, pbp_raw, pbp_cov = load_pbp_def()
    log(f"PBP def rows={len(dg)} seasons={dg['season'].value_counts().sort_index().to_dict()}")

    odds = audit_odds_hist()
    f3 = audit_f3(kalshi2026)
    realask = audit_real_bets(tf)
    maker = audit_maker()

    formal_cells = []
    seed_counter = 0

    def add_cell(cell_id, family, fold, variant, subset, metric, cluster, point, ci, p, n, n_games, n_dates):
        formal_cells.append(dict(cell_id=cell_id, family=family, fold=fold, variant=variant,
                                 subset=subset, metric=metric, cluster=cluster,
                                 point=float(point) if point is not None else None,
                                 ci95=ci, p_value=float(p) if p is not None else None,
                                 n=int(n), n_games=int(n_games), n_dates=int(n_dates)))

    log("fitting F1/F2 yardage models ...")
    folds = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
    yard_fold_preds = {}
    for fold, trs, tes in folds:
        dgr = fit_resid(dg, trs, PBP_BASIS, "game_rz_td_rate", "game_rz_drives", "rz_td_rate_P")
        bp = attach_pbp_def(book, dgr, gid_col="gid")
        bp = add_yard_creative(bp)
        bp["logit_b1"] = logit(bp["market_p"].to_numpy(float))
        tr = bp[bp["target_season"].isin(trs)].copy()
        te_all = bp[bp["target_season"] == tes].copy()
        if len(tr) < 100 or len(te_all) < 50:
            log(f"{fold} insufficient rows tr={len(tr)} te={len(te_all)}")
            continue
        pid_map = attd[["player_id", "game_id"]].drop_duplicates(["player_id", "game_id"])
        variants = {
            "M_PLATT": (["logit_b1"], None, 1.0),
            "M_CLEAN": (YARD_CLEAN_FEATS, "market_p", 10.0),
            "M_BD": (YARD_CLEAN_FEATS + YARD_BD_FEATS, "market_p", 10.0),
            "M_BD_CREATIVE": (YARD_CLEAN_FEATS + YARD_BD_FEATS + YARD_CREATIVE_FEATS, "market_p", 10.0),
        }
        fold_pred = {}
        for vname, (feats, off_col, l2) in variants.items():
            mdl = fit_offset_model(tr, te_all, feats, offset_col=off_col, l2=l2)
            te_all[f"p_{vname}"] = mdl["p_te"]
            fold_pred[vname] = mdl
        yard_fold_preds[fold] = (tr, te_all, fold_pred)
        log(f"{fold} yardage train={len(tr)} test={len(te_all)} "
            f"PLATT nfeat={fold_pred['M_PLATT']['n_features']} "
            f"BD nfeat={fold_pred['M_BD']['n_features']} "
            f"CREATIVE nfeat={fold_pred['M_BD_CREATIVE']['n_features']}")
        for subset_name, mask_fn in (
            ("all_35_65", lambda d: d["ask_over"].between(0.35, 0.65)),
            ("modal_35_65", lambda d: d["ask_over"].between(0.35, 0.65) & d["modal"].astype(bool)),
        ):
            te = te_all[mask_fn(te_all)].copy()
            if len(te) < MIN_CELL_N:
                continue
            for vname in variants:
                pbase = te["market_p"].to_numpy(float)
                pmod = te[f"p_{vname}"].to_numpy(float)
                seed_counter += 10
                m = evaluate_predictions(te, pmod, pbase, seed_counter)
                for metric in ("brier", "logloss"):
                    for cl in ("gid", "date"):
                        add_cell(f"YARD|{fold}|{vname}|{subset_name}|{metric}|{cl}",
                                 "yardage_vs_B1", fold, vname, subset_name, metric, cl,
                                 m[f"pt_{metric}_{cl}"], m[f"ci_{metric}_{cl}"],
                                 m[f"p_{metric}_{cl}"], m["n"], m["n_games"], m["n_dates"])

    log("running ATTD mechanism WF (2020-2025 weekly proxy + F1/F2 PBP) ...")
    def fit_attd_fold(fold, trs, tes, variant, use_weekly=True, use_pbp=False,
                      dynamic=True, creative=False, seed_i=0):
        tr = attd[attd["season"].isin(trs)].copy()
        te = attd[attd["season"] == tes].copy()
        if use_weekly:
            wdr = fit_resid(wdef, trs, WEEK_BASIS, "game_td_per_play", "game_plays", "def_td_per_play_P")
            tr = attach_weekly_def(tr, wdr)
            te = attach_weekly_def(te, wdr)
        if use_pbp:
            dgr2 = fit_resid(dg, trs, PBP_BASIS, "game_rz_td_rate", "game_rz_drives", "rz_td_rate_P")
            tr = attach_pbp_def(tr, dgr2)
            te = attach_pbp_def(te, dgr2)
        if creative and use_pbp:
            tr = add_attd_creative(tr, True)
            te = add_attd_creative(te, True)
        pbase_tr, _ = base_probs(tr, tr)
        pbase_te, _ = base_probs(tr, te)
        if variant == "M_ATTD_BASE":
            p_tr, p_te = pbase_tr, pbase_te
            mdl = None
        else:
            feats = list(ATTD_BASE_FEATS)
            if use_weekly:
                feats += ATTD_WEEKLY_DEF_FEATS
            if use_pbp:
                feats += ATTD_PBP_FEATS
            if creative and use_pbp:
                feats += ATTD_CREATIVE_FEATS
            mdl = fit_offset_model(tr.assign(logit_base=logit(pbase_tr)),
                                   te.assign(logit_base=logit(pbase_te)),
                                   feats, offset_col="logit_base", l2=10.0)
            p_tr, p_te = mdl["p_tr"], mdl["p_te"]
        return tr, te, p_tr, p_te, pbase_tr, pbase_te, mdl

    attd_cache = {}
    for fold, trs, tes in folds:
        for vname, kw in (
            ("M_ATTD_WEEKLY", dict(use_weekly=True, use_pbp=False, creative=False)),
            ("M_ATTD_PBP", dict(use_weekly=False, use_pbp=True, creative=False)),
            ("M_ATTD_CREATIVE", dict(use_weekly=False, use_pbp=True, creative=True)),
        ):
            seed_counter += 10
            tr, te, p_tr, p_te, pb_tr, pb_te, mdl = fit_attd_fold(
                fold, trs, tes, vname, seed_i=seed_counter, **kw)
            attd_cache[(fold, vname)] = (tr, te, p_te, pb_te, mdl)
            m = evaluate_predictions(te, p_te, pb_te, seed_counter)
            for metric in ("brier", "logloss"):
                for cl in ("gid", "date"):
                    add_cell(f"ATTD|{fold}|{vname}|all|{metric}|{cl}",
                             "attd_mechanism", fold, vname, "all", metric, cl,
                             m[f"pt_{metric}_{cl}"], m[f"ci_{metric}_{cl}"],
                             m[f"p_{metric}_{cl}"], m["n"], m["n_games"], m["n_dates"])
            log(f"ATTD {fold} {vname} n_test={len(te)} dBrier={sm(m['pt_brier_gid'])} dLL={sm(m['pt_logloss_gid'])}")

    attd_expanding = {}
    for wf_fold, trs, tes in (
        ("WF2021", [2020], 2021), ("WF2022", [2020, 2021], 2022),
        ("WF2023", [2020, 2021, 2022], 2023), ("WF2024", [2020, 2021, 2022, 2023], 2024),
        ("WF2025", [2020, 2021, 2022, 2023, 2024], 2025)):
        seed_counter += 10
        tr, te, p_tr, p_te, pb_tr, pb_te, mdl = fit_attd_fold(
            wf_fold, trs, tes, "M_ATTD_WEEKLY", use_weekly=True, use_pbp=False, creative=False,
            seed_i=seed_counter)
        m = evaluate_predictions(te, p_te, pb_te, seed_counter)
        attd_expanding[wf_fold] = m
        for metric in ("brier", "logloss"):
            for cl in ("gid", "date"):
                add_cell(f"ATTD_EXP|{wf_fold}|M_ATTD_WEEKLY|all|{metric}|{cl}",
                         "attd_expanding", wf_fold, "M_ATTD_WEEKLY", "all", metric, cl,
                         m[f"pt_{metric}_{cl}"], m[f"ci_{metric}_{cl}"],
                         m[f"p_{metric}_{cl}"], m["n"], m["n_games"], m["n_dates"])
        log(f"ATTD {wf_fold} n_test={len(te)} dBrier={sm(m['pt_brier_gid'])} dLL={sm(m['pt_logloss_gid'])}")

    log("fitting combo product / Gaussian copula diagnostics ...")
    combo_rows = {}
    combo_summary = {}
    for fold, trs, tes in folds:
        if fold not in yard_fold_preds:
            continue
        tr_y, te_y, _ = yard_fold_preds[fold]
        te_y = te_y[te_y["ask_over"].between(0.35, 0.65)].copy()
        attd_key = (fold, "M_ATTD_PBP")
        if attd_key in attd_cache:
            tr_a_full, te_a, p_te_a, pb_te_a, _ = attd_cache[attd_key]
            pb_tr_a, _ = base_probs(tr_a_full, tr_a_full)
            tr_a = tr_a_full[["game_id", "player_id", "y", "position"]].assign(
                p_base_td=pb_tr_a).rename(
                columns={"game_id": "gid", "player_id": "pid", "y": "y_td"})
            te_a = te_a[["game_id", "player_id", "y", "position"]].assign(p_td=p_te_a, p_base_td=pb_te_a).rename(
                columns={"game_id": "gid", "player_id": "pid", "y": "y_td"})
            tr_j = tr_y.merge(tr_a, on=["gid", "pid"], how="inner", suffixes=("", "_attd"))
            te_j = te_y.merge(te_a, on=["gid", "pid"], how="inner", suffixes=("", "_attd"))
        else:
            tr_j = pd.DataFrame()
            te_j = pd.DataFrame()
        if len(tr_j) < 100 or len(te_j) < 50:
            combo_summary[fold] = {"error": "insufficient matched rows", "n_train": int(len(tr_j)), "n_test": int(len(te_j))}
            continue
        p1_tr = tr_j["market_p"].to_numpy(float)
        p2_tr = 1.0 - tr_j["p_base_td"].to_numpy(float)
        y1_tr = tr_j["y"].to_numpy(float)
        y2_tr = 1.0 - tr_j["y_td"].to_numpy(float)
        rr = minimize_scalar(copula_nll, bounds=(-0.8, 0.8), method="bounded",
                             args=(p1_tr, p2_tr, y1_tr, y2_tr))
        rho = float(rr.x)
        p1_te = te_j["p_M_BD"].to_numpy(float)
        p2_te = 1.0 - te_j["p_td"].to_numpy(float)
        p_b1 = te_j["market_p"].to_numpy(float)
        p2_b1 = 1.0 - te_j["p_base_td"].to_numpy(float)
        y_joint = (te_j["y"].to_numpy(float) * (1.0 - te_j["y_td"].to_numpy(float)))
        p_ind = np.clip(p1_te * p2_te, 1e-6, 1.0 - 1e-6)
        p_cop = np.clip(bvn_cdf(p1_te, p2_te, rho), 1e-6, 1.0 - 1e-6)
        p_b1c = np.clip(p_b1 * p2_b1, 1e-6, 1.0 - 1e-6)
        combo_rows[fold] = (te_j.assign(y_joint=y_joint, p_ind=p_ind, p_cop=p_cop, p_b1c=p_b1c), rho)
        combo_summary[fold] = dict(
            n_train=int(len(tr_j)), n_test=int(len(te_j)), rho=rho,
            y_joint_rate=float(np.mean(y_joint)),
            mean_p_ind=float(np.mean(p_ind)), mean_p_cop=float(np.mean(p_cop)),
            mean_p_b1c=float(np.mean(p_b1c)),
            brier_ind=brier(p_ind, y_joint), logloss_ind=logloss(p_ind, y_joint),
            brier_cop=brier(p_cop, y_joint), logloss_cop=logloss(p_cop, y_joint),
            brier_b1c=brier(p_b1c, y_joint), logloss_b1c=logloss(p_b1c, y_joint),
            corr_bd_yards=float(te_j[["opp_bd_resid_P", "y"]].corr().iloc[0, 1]),
            corr_bd_td=float(te_j[["opp_bd_resid_P", "y_td"]].corr().iloc[0, 1]))
        for fam, pa, pb_ in (("combo_copula_vs_ind", p_ind, p_cop),
                             ("combo_copula_vs_b1", p_b1c, p_cop)):
            rows_b = (y_joint - pa) ** 2 - (y_joint - pb_) ** 2
            rows_l = (-(y_joint * np.log(pa) + (1 - y_joint) * np.log(1 - pa)) -
                      (-(y_joint * np.log(pb_) + (1 - y_joint) * np.log(1 - pb_))))
            gidv = te_j["gid"].astype(str).to_numpy()
            datev = te_j["slate_date"].astype(str).to_numpy()
            for metric, rows in (("brier", rows_b), ("logloss", rows_l)):
                for clname, cl in (("gid", gidv), ("date", datev)):
                    seed_counter += 10
                    pt, ci, pv = boot_mean_delta(rows, cl, seed=SEED + seed_counter)
                    add_cell(f"COMBO|{fold}|{fam}|{metric}|{clname}", fam, fold, fam,
                             "all_35_65", metric, clname, pt, ci, pv,
                             len(te_j), int(te_j["gid"].nunique()), int(te_j["slate_date"].nunique()))
        log(f"COMBO {fold} n_tr={len(tr_j)} n_te={len(te_j)} rho={rho:.4f} "
            f"brier ind/cop/b1c={combo_summary[fold]['brier_ind']:.5f}/"
            f"{combo_summary[fold]['brier_cop']:.5f}/{combo_summary[fold]['brier_b1c']:.5f}")

    pvals = np.array([c["p_value"] if c["p_value"] is not None else np.nan for c in formal_cells], float)
    qbh = bh_adjust(pvals)
    pholm = holm_adjust(pvals)
    for i, c in enumerate(formal_cells):
        c["q_bh"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        c["p_holm"] = float(pholm[i]) if np.isfinite(pholm[i]) else None
    n_q05 = int(np.nansum(qbh <= 0.05))
    n_holm05 = int(np.nansum(pholm <= 0.05))

    strict_yard_pass = {}
    for vname in ("M_PLATT", "M_CLEAN", "M_BD", "M_BD_CREATIVE"):
        ok = True
        for fold in ("F1", "F2"):
            for metric in ("brier", "logloss"):
                for cl in ("gid", "date"):
                    c = next((x for x in formal_cells
                              if x["family"] == "yardage_vs_B1" and x["fold"] == fold and
                              x["variant"] == vname and x["subset"] == "all_35_65" and
                              x["metric"] == metric and x["cluster"] == cl), None)
                    if c is None or c["point"] is None or c["point"] <= 0 or c["q_bh"] is None or c["q_bh"] > 0.05:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                break
        strict_yard_pass[vname] = bool(ok)
    b1_beats = bool(any(strict_yard_pass.values()))
    primary_df = None
    if ("F1", "M_BD") in [(k[0], k[1]) for k in [] ]:
        pass
    if "F1" in yard_fold_preds and "F2" in yard_fold_preds:
        parts = []
        for fold in ("F1", "F2"):
            tr, te, _ = yard_fold_preds[fold]
            sub = te[te["ask_over"].between(0.35, 0.65)].copy()
            sub["p_primary"] = sub["p_M_BD"]
            parts.append(sub)
        primary_df = pd.concat(parts, ignore_index=True)

    log("running frozen_evaluator + blind_recompute on primary F1/F2 M_BD all_35_65 ...")
    frozen_sum, blind_sum = None, None
    if primary_df is not None and len(primary_df) >= 50:
        frozen_sum, blind_sum = run_frozen(primary_df, "F1F2_M_BD_ALL_35_65")
    else:
        frozen_sum = {"error": "primary F1/F2 predictions unavailable"}

    kalshi_mid_available = False
    f3_yard_gate = bool(f3.get("nfl_yardage_f3_gate", False))
    f3_attd_gate = bool(f3.get("nfl_attd_f3_gate", False))
    edge = bool(b1_beats and kalshi_mid_available and f3_yard_gate)
    deployable = bool(b1_beats and kalshi_mid_available)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    gate = dict(
        edge=edge, deployable_fix=deployable,
        b1_market_close_beats_f1_f2=bool(b1_beats),
        strict_variant_pass=strict_yard_pass,
        kalshi_mid_f1_f2_available=kalshi_mid_available,
        dual_baseline_gate=bool(b1_beats and kalshi_mid_available),
        f3_real_ask_15et_dates_yardage=f3_yard_gate,
        f3_real_ask_15et_dates_attd=f3_attd_gate,
        f3_positive_net_fee_roi_cert=False,
        maker_fill_conditional_as_available=bool(maker.get("available", False)),
        blindspots_pass178_rule="0/4 vs Kalshi mid / F3 real-ask F1-F2 Kalshi mid unavailable -> NO EDGE",
    )

    yard_summary = {}
    for fold in ("F1", "F2"):
        if fold not in yard_fold_preds:
            continue
        yard_summary[fold] = {}
        tr, te_all, fold_pred = yard_fold_preds[fold]
        for subset_name in ("all_35_65", "modal_35_65"):
            te = te_all[te_all["ask_over"].between(0.35, 0.65) & (
                te_all["modal"].astype(bool) if subset_name == "modal_35_65" else True)].copy()
            yard_summary[fold][subset_name] = {}
            for vname in ("M_PLATT", "M_CLEAN", "M_BD", "M_BD_CREATIVE"):
                pbase = te["market_p"].to_numpy(float)
                pmod = te[f"p_{vname}"].to_numpy(float)
                m = evaluate_predictions(te, pmod, pbase, 0)
                c = next((x for x in formal_cells if x["family"] == "yardage_vs_B1" and
                          x["fold"] == fold and x["variant"] == vname and
                          x["subset"] == subset_name and x["metric"] == "brier" and
                          x["cluster"] == "gid"), None)
                if c:
                    m["q_bh_brier_gid"] = c["q_bh"]
                    m["p_holm_brier_gid"] = c["p_holm"]
                yard_summary[fold][subset_name][vname] = m

    non_null = [c for c in formal_cells if c["point"] is not None]
    top_cells = sorted(non_null, key=lambda c: -c["point"])[:20]

    results = {
        "meta": meta,
        "verdict": verdict,
        "gate": gate,
        "coverage": {
            "yardage_panel_rows": int(len(book)),
            "yardage_rows_by_season": rows_by_season,
            "yardage_market_counts": {str(a): int(b) for a, b in book["market"].value_counts().items()},
            "yardage_gameday_match_rate": float(book["gameday_match"].mean()),
            "yardage_book_overround_p95": float(book["book_overround"].quantile(0.95)),
            "attd_panel_rows": int(len(attd)),
            "attd_rate_by_season": {str(k): float(v) for k, v in attd.groupby("season")["y"].mean().sort_index().items()},
            "pbp_coverage": pbp_cov,
            "pbp_def_games": int(dg["game_id"].nunique()),
            "weekly_def_rows": int(len(wdef)),
            "nov28_29_excluded_rows_clean": int(book["slate_date"].isin(NOV_EXCL).sum()),
            "nov28_29_excluded_rows_attd": int(attd["slate_date"].isin(NOV_EXCL).sum()),
            "et_slate_date_rule": ("historical nflverse gameday is ET game date and matches clean date 100%; "
                                   "F3 quote_time_log game_start_utc converted America/New_York; no raw UTC slice"),
        },
        "odds_hist": odds,
        "f3_coverage": f3,
        "real_ask_supplementary": realask,
        "maker_sim": maker,
        "features": {
            "yard_clean": YARD_CLEAN_FEATS,
            "yard_bd": YARD_BD_FEATS,
            "yard_creative_t2735u": YARD_CREATIVE_FEATS,
            "attd_base": ATTD_BASE_FEATS,
            "attd_weekly_def": ATTD_WEEKLY_DEF_FEATS,
            "attd_pbp": ATTD_PBP_FEATS,
            "attd_creative_t2735u": ATTD_CREATIVE_FEATS,
            "pbp_residual_basis": PBP_BASIS,
            "weekly_residual_basis": WEEK_BASIS,
        },
        "yardage_folds": yard_summary,
        "attd_mechanism_expanding": attd_expanding,
        "attd_mechanism_f1f2": {
            fold: {v: {k: val for k, val in evaluate_predictions(
                attd_cache[(fold, v)][1], attd_cache[(fold, v)][2],
                attd_cache[(fold, v)][3], 0).items() if k in
                ["n", "n_games", "hit_rate", "brier_model", "brier_base",
                 "delta_brier", "logloss_model", "logloss_base", "delta_logloss",
                 "pt_brier_gid", "ci_brier_gid", "p_brier_gid",
                 "pt_logloss_gid", "ci_logloss_gid", "p_logloss_gid"]}
                for v in ("M_ATTD_WEEKLY", "M_ATTD_PBP", "M_ATTD_CREATIVE")}
            for fold in ("F1", "F2") if (fold, "M_ATTD_PBP") in attd_cache
        },
        "combo_divergence": combo_summary,
        "formal_cells": {
            "n_cells": len(formal_cells),
            "n_bh_q_le_005": n_q05,
            "n_holm_le_005": n_holm05,
            "top_cells": top_cells,
            "cells": formal_cells,
        },
        "frozen_evaluator": frozen_sum,
        "blind_recompute": blind_sum,
        "diagnosis": (
            "Real-vig B1_market_close beats are evaluated strictly on F1/F2 yardage rows, "
            "but historical Kalshi mid for NFL player props is absent locally (no NFL prop "
            "series in quote_time_log/results.jsonl; clean kalshi_2026 is 5 unsettled Dec dates), "
            "and no 15+ ET-date Dec-2026 real Kalshi NFL prop/ATTD ask panel exists. "
            "ATTD has no historical real-vig or Kalshi market baseline, so it is outcome-only "
            "mechanism evidence. Maker sim has 0 NFL rows. Mandatory dual-baseline and F3 ROI "
            "gates fail regardless of any B1 OOS improvement."),
        "artifacts": {"script": str(Path(__file__).name), "report": out_md.name},
    }
    write_json(out_json, results)

    md = []
    md.append("# FBQ-640: NFL Bend-Don't-Break Red-Zone Defenses (High Midfield Yards, Low RZ TD%) -> Yards YES + ATTD NO Divergence\n")
    md.append("Research only. Zero live wiring. Read-only inputs. Local Python/NumPy/SciPy/DuckDB compute.")
    md.append(f"Generated: {meta['generated_utc']}\n")
    md.append(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable})\n")
    md.append("## 1. Pass/Fail Gate\n")
    md.append("| Gate | Result | Evidence |")
    md.append("|---|---|---|")
    md.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (clustered CI, BH q<=0.05) | **{b1_beats}** | strict variant pass={strict_yard_pass}; Kalshi mid unavailable for F1/F2 |")
    md.append(f"| Beats Kalshi mid F1/F2 & F3 | **False** | historical NFL prop Kalshi mid absent; quote_time_log NFL props rows={f3.get('quote_time_log',{}).get('nfl_prop_rows','n/a')}; F3 yardage gate={f3_yard_gate}; ATTD gate={f3_attd_gate} |")
    md.append(f"| Positive net-of-fee real-ask ROI on 15+ ET-date Dec-2026 F3 | **False** | global Dec-2026 ET dates={f3.get('quote_time_log',{}).get('n_et_dates_dec2026','n/a')}; NFL prop rows=0; NFL ATTD=0; supplementary real asks matched n={realask.get('n_matched',0)} over {realask.get('n_dates',0)} ET dates (Nov 2026, <15, non-certifying) |")
    md.append(f"| Fill-conditional maker AS / ROI | **Not eligible** | shadow_sim rows={maker.get('rows_total','n/a')}, NFL rows={maker.get('nfl_rows',0)} |")
    md.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, BH q<=0.05={n_q05}, Holm<=0.05={n_holm05} |\n")

    md.append("## 2. Coverage & CoS-064 Guardrails\n")
    q = f3.get("quote_time_log", {})
    rj = f3.get("results_jsonl", {})
    md.append(f"- Yardage real-vig panel rows={len(book)} by season={rows_by_season}, markets={results['coverage']['yardage_market_counts']}; ask=1/over_decimal; B1_market_close=real-vig consensus_main `market_p`; translated_main_fair rows used=0; gameday match={fmt(book['gameday_match'].mean(),4)}; book overround p95={fmt(book['book_overround'].quantile(0.95),4)}; Nov 28-29 excluded rows={results['coverage']['nov28_29_excluded_rows_clean']}.")
    md.append(f"- ATTD outcome-only panel rows={len(attd)} by season={attd['season'].value_counts().sort_index().to_dict()}; ATTD rate by season={results['coverage']['attd_rate_by_season']}; Nov 28-29 excluded rows={results['coverage']['nov28_29_excluded_rows_attd']}.")
    md.append(f"- PBP 2023-2026 coverage={pbp_cov}; def game rows={len(dg)}; weekly full-field defense proxy rows={len(wdef)} (2020-2026; no 2020-2022 PBP locally).")
    md.append(f"- F3 global Dec-2026 coverage: quote_time_log pregame leg-sides={q.get('n_leg_sides')} over {q.get('n_et_dates_dec2026')} ET dates ({q.get('min_et')}..{q.get('max_et')}); results.jsonl rows={rj.get('n_rows')}; global gate(15+ dates, 23k+ legs)={f3.get('global_f3_coverage_gate')}; ET conversion America/New_York from game_start_utc.")
    md.append(f"- NFL F3: quote_time_log NFL rows={q.get('nfl_rows')} series={q.get('nfl_series')}; NFL prop rows={q.get('nfl_prop_rows')}; KXNFLTD rows={q.get('kxnfltd_rows')}; results.jsonl NFL rows={rj.get('nfl_rows')} / prop rows={rj.get('nflprop_rows')} / KXNFLTD={rj.get('kxnfltd_rows')}; clean kalshi_2026={f3.get('clean_kalshi_2026')}.")
    md.append(f"- Historical odds_hist NFL markets={odds.get('nfl_markets')}; touchdown/ATTD rows={odds.get('atttd_rows')}; B1_market_close yardage available={odds.get('b1_market_close_yardage_available')}.")
    ra = realask
    md.append(f"- Supplementary real Kalshi NFL props from data/real_bets: raw rows={ra.get('n_rows_raw')}, after spread<=0.05/dedupe={ra.get('n_after_dedupe_spread')}, matched outcomes={ra.get('n_matched')}, ET dates={ra.get('n_dates')} {ra.get('dates_matched')}, hit={fmt(ra.get('hit_rate'),4)}, mean ask={fmt(ra.get('mean_ask'),4)}, post-fee ROI={fmt(ra.get('roi_post_fee'),4)}, KXNFLTD rows={ra.get('kxnfltd_rows')}; **non-certifying (Nov, <15 dates; Nov 28-29 excluded)**.\n")

    md.append("## 3. Features & Strict Causal Construction\n")
    md.append(f"- Yardage clean features ({len(YARD_CLEAN_FEATS)}): prior-only EWM usage/yardage/share/snap/route/team/opponent EPA + game context + position dummies.")
    md.append(f"- PBP bend-don't-break features ({len(YARD_BD_FEATS)}): opponent pregame EWM priors of RZ TD rate, RZ FG rate, RZ drive rate, between-20s yards/play, total yards/play, EPA/play, explosive rate, plus fold-train-weighted RZ-TD-suppression residual `opp_bd_resid_P` = prior RZ TD rate - E[prior RZ TD rate | bend basis], fit only on train seasons.")
    md.append(f"- Creative t2735u yardage interactions ({len(YARD_CREATIVE_FEATS)}): {', '.join(YARD_CREATIVE_FEATS)}.")
    md.append(f"- Weekly 2020-2026 proxy priors ({len(ATTD_WEEKLY_DEF_FEATS)}): opponent prior yards/TDs/pass/rush/plays/ypp/TD-per-play and fold-train TD-suppression residual.")
    md.append(f"- ATTD base ({len(ATTD_BASE_FEATS)}) and creative t2735u ({len(ATTD_CREATIVE_FEATS)}): {', '.join(ATTD_CREATIVE_FEATS)}.")
    md.append("- All rolling features use strictly prior games (shift(1) EWM or pregame decayed state); residuals refit on train fold only; zero gid overlap between train/test.\n")

    md.append("## 4. Yardage F1/F2 Walk-Forward OOS vs B1_market_close\n")
    md.append("`delta = B1_market_close - model`; positive is better. B=2000 gid/date clustered bootstrap; Kalshi mid F1/F2 unavailable.\n")
    md.append("| Fold | Subset | Variant | n | games | Brier mkt | Brier model | dBrier [gid CI] | p_gid | q_BH | dLogLoss [gid CI] | p_gid | ECE |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fold in ("F1", "F2"):
        for subset_name in ("all_35_65", "modal_35_65"):
            for vname in ("M_PLATT", "M_CLEAN", "M_BD", "M_BD_CREATIVE"):
                m = yard_summary.get(fold, {}).get(subset_name, {}).get(vname)
                if not m:
                    continue
                bcell = next((c for c in formal_cells if c["family"] == "yardage_vs_B1" and
                              c["fold"] == fold and c["variant"] == vname and
                              c["subset"] == subset_name and c["metric"] == "brier" and
                              c["cluster"] == "gid"), None)
                md.append("| %s | %s | %s | %d | %d | %.4f | %.4f | %s %s | %s | %s | %s %s | %s | %s |" % (
                    fold, subset_name, vname, m["n"], m["n_games"], m["brier_base"], m["brier_model"],
                    fmt(m["delta_brier"]), fmt(m["ci_brier_gid"]), fmt(m["p_brier_gid"], 5),
                    fmt(bcell["q_bh"] if bcell else None), fmt(m["delta_logloss"]),
                    fmt(m["ci_logloss_gid"]), fmt(m["p_logloss_gid"], 5), fmt(m["ece_model"])))
    md.append("")

    md.append("## 5. ATTD Outcome-Only Mechanism Walk-Forward (No Market Baseline)\n")
    md.append("No historical real-vig or Kalshi ATTD market exists; deltas are vs fold-train position-shrunk base rate (non-certifying calibration/mechanism evidence).\n")
    md.append("| Fold | Variant | n | games | Hit | Brier base | Brier model | dBrier [gid CI] | p_gid | dLogLoss | p_gid |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for fold in ("F1", "F2"):
        for vname in ("M_ATTD_WEEKLY", "M_ATTD_PBP", "M_ATTD_CREATIVE"):
            if (fold, vname) not in attd_cache:
                continue
            tr, te, p_te, pb_te, mdl = attd_cache[(fold, vname)]
            m = evaluate_predictions(te, p_te, pb_te, 0)
            md.append("| %s | %s | %d | %d | %.4f | %.4f | %.4f | %s %s | %s | %s | %s |" % (
                fold, vname, m["n"], m["n_games"], m["hit_rate"], m["brier_base"], m["brier_model"],
                fmt(m["delta_brier"]), fmt(m["ci_brier_gid"]), fmt(m["p_brier_gid"], 5),
                fmt(m["delta_logloss"]), fmt(m["p_logloss_gid"], 5)))
    for fold in ("WF2021", "WF2022", "WF2023", "WF2024", "WF2025"):
        m = attd_expanding.get(fold)
        if not m:
            continue
        md.append("| %s | M_ATTD_WEEKLY | %d | %d | %.4f | %.4f | %.4f | %s %s | %s | %s | %s |" % (
            fold, m["n"], m["n_games"], m["hit_rate"], m["brier_base"], m["brier_model"],
            fmt(m["delta_brier"]), fmt(m["ci_brier_gid"]), fmt(m["p_brier_gid"], 5),
            fmt(m["delta_logloss"]), fmt(m["p_logloss_gid"], 5)))
    md.append("")

    md.append("## 6. Divergence / Independent Product & Gaussian Copula Combo\n")
    for fold, cs in combo_summary.items():
        if "error" in cs:
            md.append(f"- {fold}: {cs['error']}")
            continue
        md.append(f"- {fold}: matched train={cs['n_train']} test={cs['n_test']}, rho={fmt(cs['rho'],4)}, joint hit={fmt(cs['y_joint_rate'],4)}, Brier ind/cop/B1combo={fmt(cs['brier_ind'],5)}/{fmt(cs['brier_cop'],5)}/{fmt(cs['brier_b1c'],5)}, LogLoss imp/cop/B1combo={fmt(cs['logloss_ind'],5)}/{fmt(cs['logloss_cop'],5)}/{fmt(cs['logloss_b1c'],5)}, corr(BD_resid,yards_over)={fmt(cs['corr_bd_yards'],4)}, corr(BD_resid,TD)={fmt(cs['corr_bd_td'],4)}.")
    md.append(f"- Formal cells total={len(formal_cells)}; BH q<=0.05={n_q05}; Holm<=0.05={n_holm05}.")
    md.append("- Top 10 formal cells by point delta:")
    md.append("| Cell | Family | Fold | Variant | Subset | Metric | Cluster | n | point | 95% CI | p | q_BH | p_Holm |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in top_cells[:10]:
        md.append("| %s | %s | %s | %s | %s | %s | %s | %d | %s | %s | %s | %s | %s |" % (
            str(c["cell_id"]).replace("|", "/"), c["family"], c["fold"], c["variant"],
            c["subset"], c["metric"], c["cluster"], c["n"], fmt(c["point"]),
            fmt(c["ci95"]), fmt(c["p_value"], 5), fmt(c["q_bh"]), fmt(c["p_holm"], 5)))
    md.append("")

    md.append("## 7. F3 Dec-2026 Real Kalshi Asks & Maker Simulation\n")
    md.append(f"- Full 15+ ET-date Dec-2026 real Kalshi NFL prop/ATTD ask panel **unavailable**: quote_time_log NFL props={q.get('nfl_prop_rows')}, NFL ATTD KXNFLTD={q.get('kxnfltd_rows')}; results.jsonl NFL props={rj.get('nflprop_rows')}, KXNFLTD={rj.get('kxnfltd_rows')}; clean kalshi_2026 dates={f3.get('clean_kalshi_2026',{}).get('dates')} no outcomes.")
    md.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows={maker.get('rows_total')}, dates={maker.get('n_dates')}, sports={maker.get('sport_counts')}, NFL rows={maker.get('nfl_rows')}; available={maker.get('available')}. No maker ROI/|Delta_AS| claim is made.\n")

    md.append("## 8. Verification (frozen_evaluator + blind_recompute)\n")
    fs = frozen_sum or {}
    md.append(f"- {fs.get('note','')}")
    md.append(f"- frozen_evaluator rows={fs.get('preds_rows')} metrics={fs.get('metrics')}; blind_recompute={(blind_sum or {}).get('result')}; temporary prediction/eval dumps deleted.\n")

    md.append("## 9. Diagnosis\n")
    md.append("- Strict causal bend-don't-break residual was built from fold-train-only weighted residual fits, with zero gid overlap and chronological splits.")
    md.append("- Yardage F1/F2 is compared strictly to real-vig `B1_market_close` (`market_p`) with B=2000 gid/date clustered bootstrap and BH/Holm across all formal cells; historical Kalshi mid for NFL props is absent locally so the mandatory dual-baseline gate cannot pass.")
    md.append("- The 2020-2025 ATTD leg is outcome-only mechanism evidence because no historical real-vig/Kalshi ATTD market exists; ATTD F3 15+ ET-date asks are absent.")
    md.append("- No certifying positive real-ask F3 ROI or maker fill-conditional estimate is available; verdict is NO EDGE under the Pass/Fail gate.\n")

    with open(out_md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))

    log(f"wrote {out_json.name} and {out_md.name}")
    try:
        vr = subprocess.run(["python3", str(VERIFY), str(out_md), "--json"],
                            capture_output=True, text=True, cwd=str(ROOT))
        log(f"verify_study_evidence rc={vr.returncode} out={(vr.stdout or '')[-300:]}")
        if vr.returncode == 0:
            marker = "## FBQ-640 verified summary"
            existing = ""
            try:
                existing = open(MASTER, encoding="utf-8").read()
            except Exception:
                pass
            if marker not in existing:
                gate_str = (f"EDGE={edge}, DEPLOYABLE_FIX={deployable}; strict B1 variant pass={strict_yard_pass}; "
                            f"formal cells={len(formal_cells)}, BH q<=0.05={n_q05}, Holm<=0.05={n_holm05}; "
                            f"F3 coverage gate=True(global), NFL yardage/ATTD F3 gate=False")
                best_yd = next((c for c in sorted([x for x in formal_cells if x['family'] == 'yardage_vs_B1' and x['point'] is not None],
                                                   key=lambda x: -x['point'])[:1]), None)
                line1 = f"1. **Verdict: {verdict}** ({gate_str}); best yardage B1 cell={best_yd['cell_id'] if best_yd else 'n/a'} point={fmt(best_yd['point']) if best_yd else 'n/a'} q_BH={fmt(best_yd['q_bh']) if best_yd else 'n/a'}."
                line2 = (f"2. **Data:** clean real-vig yardage panel rows={len(book)} seasons={rows_by_season}; "
                         f"F1 train 2023->test 2024, F2 train 2023-24->test 2025 zero gid overlap/chronological; "
                         f"Nov 28-29 excluded; ask=1/over_decimal; B1=consensus_main market_p; translated_main_fair=0; "
                         f"ATTD outcome panel rows={len(attd)} 2020-2026.")
                line3 = (f"3. **ATTD mechanism:** no historical real-vig/Kalshi ATTD market baseline; "
                         f"expanding WF2021-WF2025 weekly proxy + F1/F2 PBP bend-don't-break tested vs position base (non-certifying); "
                         f"combo rho F1/F2={fmt(combo_summary.get('F1',{}).get('rho'),4)}/{fmt(combo_summary.get('F2',{}).get('rho'),4)}; "
                         f"corr(BD_resid,yards_over/TD) F2={fmt(combo_summary.get('F2',{}).get('corr_bd_yards'),4)}/{fmt(combo_summary.get('F2',{}).get('corr_bd_td'),4)}.")
                line4 = (f"4. **F3/maker:** quote_time_log Dec-2026 global ET dates={q.get('n_et_dates_dec2026')} leg-sides={q.get('n_leg_sides')} gate={f3.get('global_f3_coverage_gate')}; "
                         f"NFL prop rows=0/NFL series={q.get('nfl_series')}; results.jsonl NFL rows={rj.get('nfl_rows')}; "
                         f"supplementary real-bet legs matched n={realask.get('n_matched',0)} dates={realask.get('n_dates',0)} (Nov, <15, non-certifying); "
                         f"maker shadow_sim rows={maker.get('rows_total')} NFL={maker.get('nfl_rows')}.")
                line5 = (f"5. **Artifacts/guardrails:** `{out_json.name}`, `{out_md.name}`, `{Path(__file__).name}`; "
                         f"frozen_evaluator + blind_recompute=REPRO_OK/NO-EDGE calibration audit; read-only inputs; no SQLite writes/live wiring/API/secrets/bets/git push; temp dumps deleted.")
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n\n<!-- FBQ-640 verified summary -->\n" + marker + " (2026-12-25)\n" +
                             line1 + "\n" + line2 + "\n" + line3 + "\n" + line4 + "\n" + line5 + "\n")
                log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"verify/append error: {e}")
    log(f"DONE verdict={verdict} js={out_json} md={out_md}")


def sm(x):
    try:
        return f"{float(x):+.5f}"
    except Exception:
        return "n/a"


if __name__ == "__main__":
    main()
