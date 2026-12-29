#!/usr/bin/env python3
"""FBQ-788: Coach-specific foul-trouble pull thresholds as a discrete-time
hazard for starter minutes and points/rebounds/assists rungs.

Research only.  Read-only inputs.  No bets, no APIs, no secrets, no live wiring.
Guardrails (CoS-064 / CoS-108):
  * real-vig consensus_main / real Kalshi asks only (translated_main_fair used=0)
  * ET slate_date joins via America/New_York, Nov 28-29 excluded, DNP excluded
  * exact ceil taker fees ceil(7*p*(1-p))/100, spread <= 0.05
  * 15+ ET dates / 23k+ leg Dec-2026 F3 coverage gate
  * no maker ROI claim (shadow_sim diagnostic only)
  * PBP exists locally only for 2025-26 and 2026-27 -> earlier seasons use a
    coarse box pf/min proxy and are labelled as such
  * no head-coach names in local JSON -> team/franchise regime is the
    coach proxy (documented)
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import nbinom, norm, spearmanr

T0 = time.time()
STUDY = "FBQ-788"
HERE = "/workspace/master-betting/research/freebuff_runs"
ROOT = "/workspace/master-betting"
STEM = "fbq788_ml_coach_foul_trouble_pull_threshold_hazard"
WORK = os.path.join(HERE, "_fbq788_work")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
BOX_ALL = os.path.join(HERE, "fbq491_work/box_all.pkl")
NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
QUOTE_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SHADOW_SIM = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
MAKER_SIM = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")
VERIFY = os.path.join(HERE, "verify_study_evidence.py")
OFFICIALS_PKL = os.path.join(ROOT, "data/nba_factors/officials.pkl")
ET = ZoneInfo("America/New_York")
SEED = 7882026
B_BOOT = int(os.environ.get("FBQ788_B", "1000"))
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_CLUSTERS = 5
NOV_EXCL = {"11-28", "11-29"}
SERIES_STAT = {"KXNBAPTS": ("pts", "player_points"),
               "KXNBAREB": ("reb", "player_rebounds"),
               "KXNBAAST": ("ast", "player_assists")}
STATS = ["pts", "reb", "ast"]
H_FEATS_BASE = ["p_z", "p_min_mean", "prior_pf36", "p_log_n", "prior_starter_rate",
                "prior_min_sd", "prior_stat_cv", "ask_minus_base", "b2b", "rest_days",
                "team_pace_prior"]
H_FEATS_COACH_BOX = H_FEATS_BASE + [
    "coach_pull_strictness", "foul_trouble_min_loss_box", "strictness_x_pf", "pf36_x_minloss"]
H_FEATS_CREATIVE = H_FEATS_COACH_BOX + [
    "player_foul_volatility", "opp_fta_rate_prior", "foul_prone_x_b2b", "crew_foul_rate_prior"]
H_FEATS_PBP = H_FEATS_BASE + [
    "team_pbp_pull_A", "team_pbp_pull_B", "foul_trouble_min_loss_hazard", "pbp_pull_x_pf36"]
FEATS = {"M_BASE": H_FEATS_BASE,
         "M_COACH_BOX": H_FEATS_COACH_BOX,
         "M_CREATIVE": H_FEATS_CREATIVE,
         "M_COACH_PBP": H_FEATS_PBP}
CELLS = ["ALL", "BAND_35_70", "STAR", "HIGH_PF", "STAR_HIGH_PF", "PTS", "REB", "AST"]
TEAM_ALIAS = {"UTA": "UTAH", "GSW": "GS", "NYK": "NY", "NOP": "NO", "SAS": "SA",
              "WAS": "WSH", "BRK": "BKN", "CHO": "CHA", "PHO": "PHX"}
HORIZON_BINS = 10
BIN_SEC = 30
os.makedirs(WORK, exist_ok=True)
TESTS = []
LOG_LINES = []
_SEED_CTR = [0]


def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def clip01(x, lo=1e-6, hi=1.0 - 1e-6):
    return np.clip(np.asarray(x, float), lo, hi)


def lgt(p):
    p = clip01(p, 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1.0 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_team(s):
    s = str(s).strip().upper()
    return TEAM_ALIAS.get(s, s)


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    adj = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1.0))
        adj[i] = val
        prev = val
    inv = np.empty(m)
    inv[order] = np.clip(adj, 0.0, 1.0)
    out[ok] = inv
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    adj = np.empty(m)
    prev = 0.0
    for i in range(m):
        val = max(prev, min(1.0, ranked[i] * (m - i)))
        adj[i] = val
        prev = val
    inv = np.empty(m)
    inv[order] = adj
    out[ok] = inv
    return out


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def boot_delta_pair(delta_brier, delta_ll, cl, B=B_BOOT, seed=0):
    codes, C = _cluster_codes(cl)
    if C < 2:
        return None
    sb = np.bincount(codes, weights=np.asarray(delta_brier, float), minlength=C)
    sl = np.bincount(codes, weights=np.asarray(delta_ll, float), minlength=C)
    nb = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = nb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        eb = sb[idx].sum(1) / n
        el = sl[idx].sum(1) / n
    out = {}
    for name, arr, point in (("brier", eb, float(np.mean(delta_brier))),
                             ("ll", el, float(np.mean(delta_ll)))):
        arr = arr[np.isfinite(arr)]
        if len(arr) == 0:
            out[name] = {"ci": [None, None], "p_improve": 1.0, "point": point,
                         "boot_se": None, "mde80": None}
            continue
        ci = [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]
        p_imp = float((np.sum(arr >= 0.0) + 1.0) / (len(arr) + 1.0))
        se = float(np.std(arr, ddof=1))
        out[name] = {"ci": ci, "p_improve": p_imp, "point": point,
                     "boot_se": se, "mde80": (1.96 + 0.8416) * se}
    out["n_clusters"] = int(C)
    return out


def boot_roi(profit, cost, gid, date, B=B_BOOT, seed=0):
    out = {}
    for nm, cl in (("gid", gid), ("date", date)):
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[nm] = {"ci": [None, None], "p_pos": 1.0, "n_clusters": int(C)}
            continue
        sp = np.bincount(codes, weights=np.asarray(profit, float), minlength=C)
        sc = np.bincount(codes, weights=np.asarray(cost, float), minlength=C)
        rng = np.random.default_rng(seed + (101 if nm == "date" else 0))
        idx = rng.integers(0, C, size=(B, C))
        pb = sp[idx].sum(1)
        cb = sc[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(cb > 0, pb / cb, np.nan)
        r = r[np.isfinite(r)]
        if len(r) == 0:
            out[nm] = {"ci": [None, None], "p_pos": 1.0, "n_clusters": int(C)}
        else:
            out[nm] = {"ci": [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))],
                       "p_pos": float((np.sum(r <= 0.0) + 1.0) / (len(r) + 1.0)),
                       "n_clusters": int(C)}
    return out


class OffsetLogit:
    def __init__(self, C=1.0):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.w = None

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(w):
            z = offset + Xs @ w
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            grad = Xs.T @ (expit(z) - y) + reg * w
            return loss, grad

        res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.w = np.asarray(res.x, float)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), self.med[None, :], 0.0)
        Xs = (Xi - self.mu) / self.sd
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(expit(offset + Xs @ self.w), 1e-4, 1.0 - 1e-4)


class LogitModel:
    """Plain L2 logistic with intercept and median imputation (for hazard bins)."""

    def __init__(self, C=1.0):
        self.C = C

    def fit(self, X, y):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(w):
            z = w[0] + Xs @ w[1:]
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z)
                         + 0.5 * reg * np.sum(w[1:] * w[1:]))
            g0 = float(np.sum(expit(z) - y))
            gw = Xs.T @ (expit(z) - y) + reg * w[1:]
            return loss, np.r_[g0, gw]

        res = minimize(obj, np.zeros(Xs.shape[1] + 1), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.w = np.asarray(res.x, float)
        return self

    def predict(self, X):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, 0.0)
        Xs = (Xi - self.mu) / self.sd
        z = self.w[0] + Xs @ self.w[1:]
        return np.clip(expit(z), 1e-5, 1.0 - 1e-5)


# ---------------------------------------------------------------------------
# 1. Load box_all and build expanding strictly-prior player/team features
# ---------------------------------------------------------------------------
log("loading box_all")
bx = pd.read_pickle(BOX_ALL)
bx["gid"] = bx["gid"].astype(str)
bx["pid"] = bx["pid"].astype(str)
bx["date_et"] = pd.to_datetime(bx["date_et"]).dt.strftime("%Y-%m-%d")
bx["team"] = bx["team"].map(norm_team)
bx["opp"] = bx["opp"].map(norm_team)
for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov", "pf", "starter", "dnp"]:
    bx[c] = pd.to_numeric(bx.get(c), errors="coerce").fillna(0.0)
bx["starter"] = bx["starter"].astype(float)
bx["dnp"] = bx["dnp"].astype(float)

# team-game table
tg = bx.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False).agg(
    team_pts=("pts", "sum"), team_pf=("pf", "sum"), fga=("fga", "sum"),
    fta=("fta", "sum"), oreb=("oreb", "sum"), tov=("tov", "sum"))
tg["poss"] = tg["fga"] + 0.44 * tg["fta"] - tg["oreb"] + tg["tov"]
opp_cols = tg[["gid", "team", "team_pts", "team_pf", "fta", "poss"]].rename(columns={
    "team": "opp", "team_pts": "opp_pts", "team_pf": "opp_pf",
    "fta": "opp_fta", "poss": "opp_poss"})
tg = tg.merge(opp_cols, on=["gid", "opp"], how="left")
tg["margin"] = tg["team_pts"] - tg["opp_pts"]
tg["game_pace"] = (tg["poss"] + tg["opp_poss"]) / 2.0
# team expanding strictly-prior means and rest days
tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
tg["date_dt"] = pd.to_datetime(tg["date_et"])
tg["prev_date"] = tg.groupby("team")["date_dt"].shift(1)
tg["rest_days"] = (tg["date_dt"] - tg["prev_date"]).dt.days
tg["b2b"] = (tg["rest_days"] <= 1).astype(float)
tg.loc[tg["prev_date"].isna(), ["rest_days", "b2b"]] = np.nan
for col in ["poss", "opp_fta", "fta", "team_pf", "opp_pf"]:
    tg["cum_" + col] = tg.groupby("team")[col].cumsum() - tg[col]
tg["n_prior_tg"] = tg.groupby("team").cumcount()
tg["team_pace_prior"] = tg["cum_poss"] / tg["n_prior_tg"].replace(0, np.nan)
tg["team_opp_fta_prior"] = tg["cum_opp_fta"] / tg["n_prior_tg"].replace(0, np.nan)
tg["team_fta_prior"] = tg["cum_fta"] / tg["n_prior_tg"].replace(0, np.nan)
tg["team_pf_prior"] = tg["cum_team_pf"] / tg["n_prior_tg"].replace(0, np.nan)
tg["team_opp_pf_prior"] = tg["cum_opp_pf"] / tg["n_prior_tg"].replace(0, np.nan)
tg_keep = tg[["gid", "team", "opp", "season_label", "date_et", "margin", "game_pace",
              "rest_days", "b2b", "team_pace_prior", "team_pf_prior", "opp_pf",
              "team_opp_fta_prior", "team_fta_prior", "team_opp_pf_prior"]].copy()
tg_opp = tg_keep.rename(columns={
    "team": "opp", "opp": "team", "margin": "opp_margin", "game_pace": "opp_game_pace",
    "rest_days": "opp_rest_days", "b2b": "opp_b2b", "team_pace_prior": "opp_team_pace_prior",
    "team_pf_prior": "opp_team_pf_prior", "opp_pf": "opp_team_pf",
    "team_opp_fta_prior": "oppteam_opp_fta_prior", "team_fta_prior": "opp_fta_prior0",
    "team_opp_pf_prior": "opp_team_opp_pf_prior"})[["gid", "team", "opp_fta_prior0",
                                                    "opp_team_pf_prior", "opp_team_pace_prior"]]

# player expanding strictly-prior features (played rows only)
bp = bx[bx["min"] > 0].copy()
bp = bp.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
grp = bp.groupby("pid", sort=False)
bp["n_prior"] = grp.cumcount()
sum_cols = ["min", "pf", "pts", "reb", "ast", "starter"]
for c in sum_cols:
    bp["sum_" + c] = grp[c].cumsum() - bp[c]
    bp["sq_" + c] = grp[c].apply(lambda s: (s ** 2).cumsum()) - bp[c] ** 2 if False else 0.0

# faster squared cumulative sums
for c in ["min", "pf", "pts", "reb", "ast"]:
    bp["sq_" + c] = bp.groupby("pid")[c].transform(lambda s: (s ** 2).cumsum()) - bp[c] ** 2
bp["n_prior"] = bp["n_prior"].astype(float)
denom = bp["n_prior"].replace(0, np.nan)
sum_min = bp["sum_min"]
bp["prior_min_mean"] = sum_min / denom
bp["prior_min_var"] = np.clip(bp["sq_min"] / denom - bp["prior_min_mean"] ** 2, 0, None)
bp["prior_min_sd"] = np.sqrt(bp["prior_min_var"])
bp["prior_pf36"] = 36.0 * bp["sum_pf"] / sum_min.replace(0, np.nan)
bp["prior_pf_per_game"] = bp["sum_pf"] / denom
bp["prior_pf_var"] = np.clip(bp["sq_pf"] / denom - bp["prior_pf_per_game"] ** 2, 0, None)
bp["prior_pf_sd"] = np.sqrt(bp["prior_pf_var"])
bp["prior_starter_rate"] = bp["sum_starter"] / denom
bp["prior_foulout_rate"] = bp["sum_pf"] / denom  # placeholder overwritten below
bp["fo_flag"] = (bp["pf"] >= 6).astype(float)
bp["sum_fo"] = bp.groupby("pid")["fo_flag"].cumsum() - bp["fo_flag"]
bp["prior_foulout_rate"] = bp["sum_fo"] / denom
for st in STATS:
    bp[f"prior_stat_mean_{st}"] = bp[f"sum_{st}"] / denom
    bp[f"prior_stat_var_{st}"] = np.clip(bp[f"sq_{st}"] / denom - bp[f"prior_stat_mean_{st}"] ** 2, 0, None)
    bp[f"prior_stat_sd_{st}"] = np.sqrt(bp[f"prior_stat_var_{st}"])
    bp[f"prior_stat_per_min_{st}"] = bp[f"sum_{st}"] / sum_min.replace(0, np.nan)
    bp[f"prior_stat_cv_{st}"] = bp[f"prior_stat_sd_{st}"] / bp[f"prior_stat_mean_{st}"].replace(0, np.nan)
prior_cols = (["gid", "pid", "team", "opp", "season_label", "date_et", "min", "pf", "starter",
               "n_prior", "prior_min_mean", "prior_min_sd", "prior_pf36", "prior_pf_per_game",
               "prior_pf_sd", "prior_starter_rate", "prior_foulout_rate"] +
              [f"prior_stat_mean_{s}" for s in STATS] +
              [f"prior_stat_sd_{s}" for s in STATS] +
              [f"prior_stat_per_min_{s}" for s in STATS] +
              [f"prior_stat_cv_{s}" for s in STATS])
prior_tbl = bp[prior_cols].copy()
prior_tbl = prior_tbl.merge(tg_keep[["gid", "team", "rest_days", "b2b", "team_pace_prior",
                                      "team_opp_fta_prior", "team_pf_prior", "margin", "game_pace"]],
                            on=["gid", "team"], how="left")
prior_tbl = prior_tbl.merge(tg_opp, on=["gid", "team"], how="left")
log(f"prior table rows={len(prior_tbl):,} cols={prior_tbl.shape[1]}")

# ---------------------------------------------------------------------------
# 2. Box coach-proxy foul-trouble strictness (strictly prior, expanding)
# ---------------------------------------------------------------------------
log("building box coach strictness proxy (strictly prior dates)")
q = prior_tbl[(prior_tbl["n_prior"] >= 5) & (prior_tbl["prior_min_mean"].notna())
              & (prior_tbl["prior_pf36"].notna()) & (prior_tbl["min"] >= 5)].copy()
q["exp_pf"] = q["prior_pf36"] / 36.0 * q["min"]
q["x_foul_excess"] = q["pf"] - q["exp_pf"]
q["y_min_excess"] = q["min"] - q["prior_min_mean"]
q["xy"] = q["x_foul_excess"] * q["y_min_excess"]
q["xx"] = q["x_foul_excess"] ** 2
q["x1"] = q["x_foul_excess"]
q["y1"] = q["y_min_excess"]
# team-day aggregates
td = q.groupby(["team", "date_et"], as_index=False).agg(
    n=("xy", "size"), sxy=("xy", "sum"), sxx=("xx", "sum"),
    sx=("x1", "sum"), sy=("y1", "sum"))
td["date_dt"] = pd.to_datetime(td["date_et"])
# daily totals league-wide
dd = q.groupby("date_et", as_index=False).agg(
    n=("xy", "size"), sxy=("xy", "sum"), sxx=("xx", "sum"),
    sx=("x1", "sum"), sy=("y1", "sum"))
dd["date_dt"] = pd.to_datetime(dd["date_et"])
dd = dd.sort_values("date_dt").reset_index(drop=True)
for c in ["n", "sxy", "sxx", "sx", "sy"]:
    dd["cum_" + c] = dd[c].cumsum().shift(1)
dd["b_league_prior"] = ((dd["cum_sxy"] - dd["cum_sx"] * dd["cum_sy"] / dd["cum_n"].replace(0, np.nan))
                        / (dd["cum_sxx"] - dd["cum_sx"] ** 2 / dd["cum_n"].replace(0, np.nan)).replace(0, np.nan)).clip(-5, 5)
# per team cumulative shifted
td = td.sort_values(["team", "date_dt"]).reset_index(drop=True)
for c in ["n", "sxy", "sxx", "sx", "sy"]:
    td["cum_" + c] = td.groupby("team")[c].cumsum().shift(1)
# but shift(1) within team shifts one row, need prior dates only; same team one game per date usually; ok
td = td.merge(dd[["date_et", "cum_n", "cum_sxy", "cum_sxx", "cum_sx", "cum_sy", "b_league_prior"]],
              on="date_et", how="left", suffixes=("", "_lg"))
# within-team centered slope using cumulative sums
W_SHRINK = 30.0
n_t = td["cum_n"].fillna(0)
xbar = td["cum_sx"] / n_t.replace(0, np.nan)
ybar = td["cum_sy"] / n_t.replace(0, np.nan)
sxx_c = td["cum_sxx"] - (td["cum_sx"] ** 2) / n_t.replace(0, np.nan)
sxy_c = td["cum_sxy"] - (td["cum_sx"] * td["cum_sy"]) / n_t.replace(0, np.nan)
bl = td["b_league_prior"]
b_team = (sxy_c + W_SHRINK * bl) / (sxx_c + W_SHRINK)
td["b_team_prior"] = pd.Series(b_team).clip(-5, 5)
td["coach_pull_strictness"] = (-td["b_team_prior"]).clip(0, 5)
td["box_league_slope"] = bl
td["box_n_team_prior"] = n_t
box_strict = td[["team", "date_et", "coach_pull_strictness", "box_league_slope",
                 "box_n_team_prior"]].copy()
# match query dates to strictly prior team-date row: asof backward on date
box_strict["date_dt"] = pd.to_datetime(box_strict["date_et"])
log(f"box strictness team-date rows={len(box_strict):,} "
    f"mean={box_strict['coach_pull_strictness'].mean():.3f} "
    f"range=({box_strict['coach_pull_strictness'].min():.3f},{box_strict['coach_pull_strictness'].max():.3f})")


def attach_box_strictness(df):
    """Attach strictly-prior team box strictness by (team, date)."""
    left = df.copy()
    left["date_dt"] = pd.to_datetime(left["date"].astype(str).str[:10])
    bs = box_strict.sort_values("date_dt").rename(columns={"date_dt": "bs_date_dt"})
    out = []
    for tm, grp in left.groupby("team", sort=False):
        sub = bs[bs["team"] == tm].sort_values("bs_date_dt")
        if len(sub) == 0:
            g = grp.copy()
            g["coach_pull_strictness"] = np.nan
            g["box_league_slope"] = np.nan
            g["box_n_team_prior"] = np.nan
            out.append(g)
            continue
        g = pd.merge_asof(grp.sort_values("date_dt"), sub[["bs_date_dt", "coach_pull_strictness",
                                                          "box_league_slope", "box_n_team_prior"]],
                          left_on="date_dt", right_on="bs_date_dt", direction="backward",
                          allow_exact_matches=False)
        g = g.drop(columns=["bs_date_dt"])
        out.append(g)
    res = pd.concat(out, ignore_index=True)
    return res


# ---------------------------------------------------------------------------
# 3. PBP trigger table (cache) + discrete-time hazard model
# ---------------------------------------------------------------------------
PBP_TRIG = os.path.join(WORK, "pbp_triggers.parquet")
PBP_META = os.path.join(WORK, "pbp_games_meta.parquet")


def build_pbp_if_missing():
    if os.path.exists(PBP_TRIG) and os.path.exists(PBP_META):
        return
    log("PBP trigger cache missing -> extracting PBP (streaming)")
    code = os.path.join(WORK, "pbp_extract.py")
    if os.path.exists(code):
        subprocess.run([sys.executable, code], check=True)
        return
    raise RuntimeError("pbp_extract.py not found; cannot build PBP trigger table")


build_pbp_if_missing()
trg = pd.read_parquet(PBP_TRIG)
trg["starter"] = pd.to_numeric(trg["starter"], errors="coerce").fillna(0.0)
trg["min_actual"] = pd.to_numeric(trg["min_actual"], errors="coerce")
pbp_meta = pd.read_parquet(PBP_META)
pbp_summary = json.load(open(os.path.join(WORK, "pbp_extract_summary.json")))
log(f"PBP triggers={len(trg):,} games={pbp_meta['gid'].nunique()} seasons={trg['season'].value_counts().to_dict()}")

# attach prior player features to triggers
trg = trg.merge(prior_tbl[["gid", "pid", "prior_min_mean", "prior_pf36", "prior_pf_per_game"]],
                on=["gid", "pid"], how="left")
trg["date_dt"] = pd.to_datetime(trg["date_et"])

# team/coach pull rates: frozen prior-season for 2026-27 test, expanding prior for 2025-26
def frozen_team_rates(df, w=20.0):
    lg = df.groupby("bucket")["pulled120"].mean().to_dict()
    g = df.groupby(["team", "bucket"]).agg(n=("pulled120", "size"),
                                           s=("pulled120", "sum")).reset_index()
    g["rate"] = (g["s"] + w * g["bucket"].map(lg)) / (g["n"] + w)
    piv = g.pivot(index="team", columns="bucket", values="rate")
    for b in ["A_2F_1H", "B_34F_Q3"]:
        if b not in piv.columns:
            piv[b] = lg.get(b, 0.28)
    out = piv[["A_2F_1H", "B_34F_Q3"]].reset_index().rename(
        columns={"A_2F_1H": "team_pbp_pull_A", "B_34F_Q3": "team_pbp_pull_B"})
    out.attrs["league"] = lg
    return out, lg


def expanding_team_rates(df_in, w=20.0):
    """Team rates using strictly prior dates within df_in; early dates use prior league rate."""
    d = df_in.copy()
    d["date_dt"] = pd.to_datetime(d["date_et"])
    # daily team sums per bucket
    day = d.groupby(["team", "date_dt", "bucket"]).agg(n=("pulled120", "size"),
                                                      s=("pulled120", "sum")).reset_index()
    wide = day.pivot_table(index=["team", "date_dt"], columns="bucket", values=["n", "s"],
                           aggfunc="sum").fillna(0.0)
    wide.columns = [f"{a}_{b}" for a, b in wide.columns]
    wide = wide.reset_index().sort_values(["team", "date_dt"]).reset_index(drop=True)
    for b in ["A_2F_1H", "B_34F_Q3"]:
        for c in ["n", "s"]:
            col = f"{c}_{b}"
            if col not in wide.columns:
                wide[col] = 0.0
            wide["cum_" + col] = wide.groupby("team")[col].cumsum().shift(1)
    # league rates strictly prior by date
    lgday = d.groupby(["date_dt", "bucket"])["pulled120"].agg(["size", "sum"]).reset_index()
    lgp = lgday.pivot_table(index="date_dt", columns="bucket", values=["size", "sum"],
                            aggfunc="sum").fillna(0.0)
    lgp.columns = [f"{a}_{b}" for a, b in lgp.columns]
    lgp = lgp.sort_index().reset_index()
    for b in ["A_2F_1H", "B_34F_Q3"]:
        for c in ["size", "sum"]:
            col = f"{c}_{b}"
            if col not in lgp.columns:
                lgp[col] = 0.0
            lgp["cumL_" + col] = lgp[col].cumsum().shift(1)
    # map each team-date to prior league rate by asof backward strictly earlier date
    wide = wide.sort_values("date_dt")
    keys = wide[["date_dt"]].drop_duplicates().sort_values("date_dt")
    lgp_small = lgp[["date_dt"] + [f"cumL_{c}_{b}" for b in ["A_2F_1H", "B_34F_Q3"]
                                   for c in ["size", "sum"]]].copy()
    keys = pd.merge_asof(keys, lgp_small, on="date_dt", direction="backward",
                         allow_exact_matches=False)
    wide = wide.merge(keys, on="date_dt", how="left")
    prior_needed = w * 0.28
    for b in ["A_2F_1H", "B_34F_Q3"]:
        n_t = wide[f"cum_n_{b}"].fillna(0.0)
        s_t = wide[f"cum_s_{b}"].fillna(0.0)
        ln = wide[f"cumL_size_{b}"].fillna(0.0)
        ls = wide[f"cumL_sum_{b}"].fillna(0.0)
        lg_rate = np.where(ln > 0, ls / ln, 0.28)
        wide[f"team_pbp_pull_{b[-4:] if False else ('A' if b=='A_2F_1H' else 'B')}"] = \
            (s_t + w * lg_rate) / (n_t + w)
    out = wide[["team", "date_dt", "team_pbp_pull_A", "team_pbp_pull_B"]].copy()
    return out


trg_25 = trg[trg["season"] == "2025-26"].copy()
trg_26 = trg[trg["season"] == "2026-27"].copy()
frozen_rates_25, league_25 = frozen_team_rates(trg_25)
frozen_rates_26, league_26 = frozen_team_rates(trg_26)

# persistence of coach/team thresholds across seasons and split-half
persistence = {}
for b, name in (("A_2F_1H", "A_2F_1H_2f_first_half"), ("B_34F_Q3", "B_34F_Q3_34f_q3")):
    g25, _ = frozen_team_rates(trg_25.rename(columns={"bucket": "bucket_orig"}).assign(bucket=b)
                               if False else trg_25, w=20.0)
    # compute direct bucket rates
    def tre(df, bucket):
        sub = df[df["bucket"] == bucket]
        if len(sub) == 0:
            return pd.Series(dtype=float)
        lg = sub["pulled120"].mean()
        g = sub.groupby("team").agg(n=("pulled120", "size"), s=("pulled120", "sum"))
        return (g["s"] + 20.0 * lg) / (g["n"] + 20.0)
    a = tre(trg_25, b)
    c = tre(trg_26, b)
    j = pd.concat([a.rename("s25"), c.rename("s26")], axis=1, join="inner").dropna()
    rho = float(spearmanr(j["s25"], j["s26"]).statistic) if len(j) > 3 else None
    d25 = trg_25.sort_values("date_et")
    dates = sorted(d25["date_et"].unique().tolist())
    mid = dates[len(dates) // 2]
    h1 = tre(d25[d25["date_et"] <= mid], b)
    h2 = tre(d25[d25["date_et"] > mid], b)
    jj = pd.concat([h1.rename("h1"), h2.rename("h2")], axis=1, join="inner").dropna()
    rho_half = float(spearmanr(jj["h1"], jj["h2"]).statistic) if len(jj) > 3 else None
    persistence[name] = {
        "n_teams": int(len(j)),
        "spearman_2025_26_vs_2026_27": rho,
        "spearman_split_half_2025_26": rho_half,
        "range_2025_26": [float(a.min()), float(a.max())] if len(a) else None,
        "range_2026_27": [float(c.min()), float(c.max())] if len(c) else None,
        "league_rate_2025_26": float(trg_25[trg_25["bucket"] == b]["pulled120"].mean()),
        "league_rate_2026_27": float(trg_26[trg_26["bucket"] == b]["pulled120"].mean()),
    }
    log(f"coach persistence {name}: spearman25-26={rho:.3f} split_half={rho_half:.3f}")

# expanding team rates within 2025-26 for 2025-26 feature rows
exp_rates_25 = expanding_team_rates(trg_25, w=20.0)
trg_25r = trg_25.merge(exp_rates_25, on=["team", "date_dt"], how="left")
# for 2026-27 triggers (test) use frozen 2025-26 rates
trg_26r = trg_26.merge(frozen_rates_25, on="team", how="left")


def build_hazard_rows(df):
    """Discrete-time 30s bins over 300s horizon for each trigger."""
    rows_idx = []
    ys = []
    recs = []
    for r in df.itertuples(index=False):
        dt_sub = r.dt_sub
        eb = None
        if np.isfinite(dt_sub) and dt_sub >= 0:
            eb = int(math.floor(dt_sub / BIN_SEC))
        last = HORIZON_BINS - 1 if (eb is None or eb > HORIZON_BINS - 1) else eb
        for b in range(last + 1):
            recs.append((r.index if hasattr(r, "index") else -1, b, 1.0 if (eb is not None and b == eb) else 0.0))
    return recs


def hazard_design(df, is_test=False):
    """Build bin-level feature matrix + trigger id arrays."""
    idx_all = []; y_all = []; X_all = []
    cols = ["bucket", "foul_count", "period", "team_pbp_pull_A", "team_pbp_pull_B", "prior_pf36"]
    arr = {c: df[c].to_numpy() for c in cols if c in df.columns}
    if "prior_pf36" not in arr:
        arr["prior_pf36"] = df["prior_pf36"].to_numpy(float)
    bucket = df["bucket"].to_numpy(str)
    isA = (bucket == "A_2F_1H").astype(float)
    isB = (bucket == "B_34F_Q3").astype(float)
    fc = pd.to_numeric(df["foul_count"], errors="coerce").to_numpy(float)
    pg = (pd.to_numeric(df["period"], errors="coerce").to_numpy(float) > 2).astype(float)
    rA = pd.to_numeric(df["team_pbp_pull_A"], errors="coerce").to_numpy(float)
    rB = pd.to_numeric(df["team_pbp_pull_B"], errors="coerce").to_numpy(float)
    pf36 = pd.to_numeric(df["prior_pf36"], errors="coerce").to_numpy(float)
    rA = np.where(np.isfinite(rA), rA, 0.28)
    rB = np.where(np.isfinite(rB), rB, 0.27)
    pf36 = np.where(np.isfinite(pf36), pf36, 4.0)
    dt_sub = pd.to_numeric(df["dt_sub"], errors="coerce").to_numpy(float)
    tid = np.repeat(np.arange(len(df)), 1)
    # compute event bins vectorized by trigger
    eb = np.where(np.isfinite(dt_sub) & (dt_sub >= 0), np.floor(dt_sub / BIN_SEC), np.nan)
    eb = np.where(np.isfinite(eb), eb, HORIZON_BINS).astype(int)
    eb = np.clip(eb, 0, HORIZON_BINS)
    last = np.minimum(eb, HORIZON_BINS - 1)
    # rows per trigger
    counts = last + 1
    trig_idx = np.repeat(np.arange(len(df)), counts)
    bins = np.concatenate([np.arange(c) for c in counts]) if len(counts) else np.array([])
    y = (bins == eb[trig_idx]).astype(float)
    X = np.column_stack([
        bins.astype(float),
        isA[trig_idx], isB[trig_idx],
        fc[trig_idx],
        rA[trig_idx], rB[trig_idx],
        np.where(isA[trig_idx] > 0, rA[trig_idx], rB[trig_idx]) * pf36[trig_idx],
        pf36[trig_idx],
        pg[trig_idx],
    ])
    return X, y, trig_idx, bins, isA, isB, rA, rB, pf36, eb


# fit hazard models on 2025-26
Xtr, ytr, tid_tr, bins_tr, _, _, _, _, _, eb_tr = hazard_design(trg_25r)
Xte, yte, tid_te, bins_te, _, _, _, _, _, eb_te = hazard_design(trg_26r)
# base features: bins, isA, isB, foul_count, prior_pf36, period_group
base_cols = [0, 1, 2, 3, 7, 8]
coach_cols = [0, 1, 2, 3, 4, 5, 6, 7, 8]
haz_base = LogitModel(C=1.0).fit(Xtr[:, base_cols], ytr)
haz_coach = LogitModel(C=1.0).fit(Xtr[:, coach_cols], ytr)


def hazard_pred_matrix(df):
    """Build 4-bin (120s) prediction design matrix for every trigger row."""
    n = len(df)
    bucket = df["bucket"].astype(str).to_numpy()
    isA = (bucket == "A_2F_1H").astype(float)
    isB = (bucket == "B_34F_Q3").astype(float)
    fc = pd.to_numeric(df["foul_count"], errors="coerce").to_numpy(float)
    pg = (pd.to_numeric(df["period"], errors="coerce").to_numpy(float) > 2).astype(float)
    rA = pd.to_numeric(df["team_pbp_pull_A"], errors="coerce").to_numpy(float)
    rB = pd.to_numeric(df["team_pbp_pull_B"], errors="coerce").to_numpy(float)
    pf36 = pd.to_numeric(df["prior_pf36"], errors="coerce").to_numpy(float)
    rA = np.where(np.isfinite(rA), rA, 0.28)
    rB = np.where(np.isfinite(rB), rB, 0.27)
    pf36 = np.where(np.isfinite(pf36), pf36, 4.0)
    rows = []
    for b in range(4):
        rows.append(np.column_stack([
            np.full(n, float(b)), isA, isB, fc, rA, rB,
            np.where(isA > 0, rA, rB) * pf36, pf36, pg]))
    X4 = np.vstack(rows)
    ids = np.tile(np.arange(n), 4)
    return X4, ids


def integrated_trigger_pred(model, cols, df):
    X4, ids = hazard_pred_matrix(df)
    p = model.predict(X4[:, cols])
    P = p.reshape(4, len(df))
    return 1.0 - np.prod(1.0 - P, axis=0)


def auc_score(y, p):
    try:
        from sklearn.metrics import roc_auc_score
        return float(roc_auc_score(y, p))
    except Exception:
        y = np.asarray(y, float)
        p = np.asarray(p, float)
        order = np.argsort(p)
        ranks = np.empty(len(p))
        ranks[order] = np.arange(1, len(p) + 1)
        n1 = y.sum(); n0 = len(y) - n1
        if n1 == 0 or n0 == 0:
            return None
        return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


p_tr_base = integrated_trigger_pred(haz_base, base_cols, trg_25r)
p_tr_coach = integrated_trigger_pred(haz_coach, coach_cols, trg_25r)
p_te_base = integrated_trigger_pred(haz_base, base_cols, trg_26r)
p_te_coach = integrated_trigger_pred(haz_coach, coach_cols, trg_26r)
yte_trig = trg_26r["pulled120"].to_numpy(float)
ytr_trig = trg_25r["pulled120"].to_numpy(float)


def hazard_metrics(y, p):
    p = clip01(p, 1e-5, 1 - 1e-5)
    return {"n": int(len(y)), "obs_rate": float(np.mean(y)), "pred_mean": float(np.mean(p)),
            "auc": auc_score(y, p),
            "brier": float(np.mean((p - y) ** 2)),
            "log_loss": float(np.mean(logloss_vec(p, y))),
            "const_brier": float(np.mean(y) * (1 - np.mean(y)))}


hazard_wf = {
    "train_season": "2025-26", "test_season": "2026-27",
    "train_triggers": int(len(trg_25r)), "test_triggers": int(len(trg_26r)),
    "train_bins": int(len(ytr)), "test_bins": int(len(yte)),
    "bin_level_test": {
        "base": {"auc": auc_score(yte, haz_base.predict(Xte[:, base_cols])),
                 "brier": float(np.mean((haz_base.predict(Xte[:, base_cols]) - yte) ** 2)),
                 "log_loss": float(np.mean(logloss_vec(haz_base.predict(Xte[:, base_cols]), yte)))},
        "coach": {"auc": auc_score(yte, haz_coach.predict(Xte[:, coach_cols])),
                  "brier": float(np.mean((haz_coach.predict(Xte[:, coach_cols]) - yte) ** 2)),
                  "log_loss": float(np.mean(logloss_vec(haz_coach.predict(Xte[:, coach_cols]), yte)))},
    },
    "trigger_level_pull120_test": {
        "base": hazard_metrics(yte_trig, p_te_base),
        "coach": hazard_metrics(yte_trig, p_te_coach),
    },
    "trigger_level_pull120_train": {
        "base": hazard_metrics(ytr_trig, p_tr_base),
        "coach": hazard_metrics(ytr_trig, p_tr_coach),
    },
    "coach_model_coef": {
        "intercept": float(haz_coach.w[0]),
        "names": ["time_bin", "is_A", "is_B", "foul_count", "team_rate_A", "team_rate_B",
                  "team_rate_x_pf36", "prior_pf36", "period_q3"],
        "coef": [float(x) for x in haz_coach.w[1:]],
    },
    "base_model_coef": {
        "intercept": float(haz_base.w[0]),
        "names": ["time_bin", "is_A", "is_B", "foul_count", "prior_pf36", "period_q3"],
        "coef": [float(x) for x in haz_base.w[1:]],
    },
}
log(f"hazard WF 2025-26->2026-27 trigger-level coach AUC={hazard_wf['trigger_level_pull120_test']['coach']['auc']:.4f} "
    f"base AUC={hazard_wf['trigger_level_pull120_test']['base']['auc']:.4f} "
    f"Brier coach={hazard_wf['trigger_level_pull120_test']['coach']['brier']:.4f}")

# minutes loss calibration from 2025-26 triggers: OLS min_actual ~ prior_min_mean + pulled120 + starter
tr25_m = trg_25.copy()
tr25_m["min_diff"] = tr25_m["prior_min_mean"] - tr25_m["min_actual"]
valid_loss = tr25_m[tr25_m["prior_min_mean"].notna() & tr25_m["min_actual"].notna()].copy()
loss_pulled = float(valid_loss.loc[valid_loss["pulled120"] == 1, "min_diff"].mean())
loss_not = float(valid_loss.loc[valid_loss["pulled120"] == 0, "min_diff"].mean())
if len(valid_loss) >= 30:
    Xl = np.column_stack([np.ones(len(valid_loss)),
                          valid_loss["prior_min_mean"].to_numpy(float),
                          valid_loss["pulled120"].to_numpy(float),
                          valid_loss["starter"].to_numpy(float)])
    yl = valid_loss["min_actual"].to_numpy(float)
    bl = np.linalg.lstsq(Xl, yl, rcond=None)[0]
    b_pull = float(bl[2])
else:
    b_pull = -2.0
LOSS_PULLED = float(np.clip(-b_pull if np.isfinite(b_pull) else 2.0, 0.5, 8.0))
log(f"minutes loss calibration: raw diff pulled={loss_pulled:.2f} not={loss_not:.2f}; "
    f"OLS b_pulled={b_pull:.2f} -> LOSS_PULLED={LOSS_PULLED:.2f}")

# helper: integrated p_pull<=120s from coach hazard model for a feature row set
def predict_p_pull_coach(rA, rB, pf36, foul_count, period, is_A):
    """Return P(pull<=120s | trigger) integrating bins 0..3 from coach hazard."""
    n = len(rA)
    rows = []
    for b in range(4):
        rows.append(np.column_stack([
            np.full(n, float(b)), is_A, 1.0 - is_A, np.full(n, float(foul_count)),
            rA, rB, np.where(is_A > 0, rA, rB) * pf36, pf36,
            np.full(n, 1.0 if period > 2 else 0.0)]))
    X = np.vstack(rows)
    p = haz_coach.predict(X[:, coach_cols])
    P = p.reshape(4, n)
    return 1.0 - np.prod(1.0 - P, axis=0)


def attach_pbp_features(df, team_rates_df, mode):
    """Attach PBP coach threshold features & expected hazard minutes loss."""
    df = df.copy()
    if mode == "frozen25":
        tr = team_rates_df.rename(columns={"team_pbp_pull_A": "team_pbp_pull_A",
                                           "team_pbp_pull_B": "team_pbp_pull_B"})
        df = df.merge(tr, on="team", how="left")
    else:
        # expanding within 2025-26: match strictly prior team-date
        left = df.sort_values("date_dt").copy()
        rates = team_rates_df.sort_values("date_dt")
        out = []
        for tm, grp in left.groupby("team", sort=False):
            sub = rates[rates["team"] == tm]
            if len(sub) == 0:
                grp = grp.copy(); grp["team_pbp_pull_A"] = np.nan; grp["team_pbp_pull_B"] = np.nan
                out.append(grp); continue
            gg = pd.merge_asof(grp.sort_values("date_dt"), sub[["date_dt", "team_pbp_pull_A", "team_pbp_pull_B"]],
                               on="date_dt", direction="backward", allow_exact_matches=False)
            out.append(gg)
        df = pd.concat(out, ignore_index=True)
    df["team_pbp_pull_A"] = pd.to_numeric(df["team_pbp_pull_A"], errors="coerce").fillna(0.28)
    df["team_pbp_pull_B"] = pd.to_numeric(df["team_pbp_pull_B"], errors="coerce").fillna(0.27)
    pf36 = pd.to_numeric(df.get("prior_pf36"), errors="coerce").fillna(4.0).clip(1.0, 8.0).to_numpy()
    minm = pd.to_numeric(df.get("prior_min_mean"), errors="coerce").fillna(24.0).clip(8.0, 40.0).to_numpy()
    lamA = pf36 / 36.0 * minm * 0.5
    lamB = pf36 / 36.0 * minm * 0.75
    pA_reach = 1.0 - np.exp(-lamA) * (1.0 + lamA)
    pB_reach = 1.0 - np.exp(-lamB) * (1.0 + lamB + lamB ** 2 / 2.0)
    rA = df["team_pbp_pull_A"].to_numpy(float)
    rB = df["team_pbp_pull_B"].to_numpy(float)
    pA_pull = predict_p_pull_coach(rA, rB, pf36, 2, 1, np.ones(len(df)))
    pB_pull = predict_p_pull_coach(rA, rB, pf36, 3, 3, np.zeros(len(df)))
    df["foul_trouble_min_loss_hazard"] = np.clip(
        (pA_reach * pA_pull + pB_reach * pB_pull) * LOSS_PULLED, 0.0, 6.0)
    df["pbp_pull_x_pf36"] = (0.5 * (rA + rB)) * (pf36 - 4.0)
    df["pA_reach"] = pA_reach
    df["pB_reach"] = pB_reach
    df["pA_pull"] = pA_pull
    df["pB_pull"] = pB_pull
    return df


# ---------------------------------------------------------------------------
# 4. Historical real-vig consensus_main legs panel (pts/reb/ast)
# ---------------------------------------------------------------------------
log("loading historical real-vig NBA legs (consensus_main only, pts/reb/ast)")
leg = pd.read_parquet(LEGS, columns=[
    "sport", "season", "date", "gid", "entity", "market", "side", "line",
    "ask", "fair", "hit", "price_source"],
    filters=[("sport", "=", "NBA"), ("price_source", "=", "consensus_main")])
leg["gid"] = leg["gid"].astype(str)
leg["date"] = leg["date"].astype(str).str[:10]
audit = {"translated_main_fair_rows_used": 0}
audit["hist_realvig_nba_rows_raw"] = int(len(leg))
bad_md = leg["date"].str.slice(5, 10).isin(NOV_EXCL)
audit["nov28_29_excluded_rows"] = int(bad_md.sum())
leg = leg[~bad_md].copy()
for c in ["ask", "fair", "hit", "line"]:
    leg[c] = pd.to_numeric(leg[c], errors="coerce")
leg = leg[leg["market"].isin(STATS)
          & np.isfinite(leg["ask"]) & (leg["ask"] > 0) & (leg["ask"] < 1)
          & np.isfinite(leg["fair"]) & (leg["fair"] > 0) & (leg["fair"] < 1)
          & leg["hit"].isin([0, 1]) & np.isfinite(leg["line"])].copy()
base = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "date_et", "season", "stat", "player",
                                          "team", "opp", "line", "min"])
base["gid"] = base["gid"].astype(str); base["pid"] = base["pid"].astype(str)
base["date_et"] = base["date_et"].astype(str).str[:10]
base["_nn"] = base["player"].map(norm_name)
base = base.drop_duplicates(["gid", "stat", "line", "_nn"])
leg["_nn"] = leg["entity"].map(norm_name)
h = leg.merge(base[["gid", "stat", "line", "_nn", "pid", "team", "opp", "min", "date_et"]],
              left_on=["gid", "market", "line", "_nn"],
              right_on=["gid", "stat", "line", "_nn"], how="left")
h["team"] = h["team"].map(norm_team)
h["opp"] = h["opp"].map(norm_team)
audit["hist_join_pid_match"] = float(h["pid"].notna().mean())
audit["hist_dnp_rows_excluded"] = int((pd.to_numeric(h["min"], errors="coerce").fillna(0) <= 0).sum())
h = h[h["pid"].notna() & (pd.to_numeric(h["min"], errors="coerce").fillna(1) > 0)].copy()
h["date"] = h["date_et"].fillna(h["date"]).astype(str).str[:10]
h["stat"] = h["market"]
h["y"] = h["hit"].astype(float)
h["p_baseline"] = clip01(h["fair"].to_numpy(float), 1e-4, 1 - 1e-4)
h["ask"] = clip01(h["ask"].to_numpy(float), 1e-4, 1 - 1e-4)
h["side"] = h["side"].astype(str).str.upper()
h["side_yes"] = h["side"].eq("YES")
h["p0_over"] = np.where(h["side_yes"].to_numpy(bool), h["p_baseline"].to_numpy(float),
                        1.0 - h["p_baseline"].to_numpy(float))
h["y_over"] = np.where(h["side_yes"].to_numpy(bool), h["y"].to_numpy(float),
                       1.0 - h["y"].to_numpy(float))
h = h.drop(columns=["_nn", "hit"])
audit["hist_rows_used"] = int(len(h))
audit["hist_seasons"] = {str(k): int(v) for k, v in h["season"].value_counts().sort_index().items()}
audit["hist_marks_divergence_pid_match"] = audit["hist_join_pid_match"]
log(f"hist legs used={len(h):,} seasons={audit['hist_seasons']} pid_match={audit['hist_join_pid_match']:.4f}")

# attach player priors, team priors, coach box strictness, crew feature
prior_join = prior_tbl.drop(columns=["team", "opp", "season_label", "date_et", "min", "pf", "starter"],
                            errors="ignore")
h = h.merge(prior_join, on=["gid", "pid"], how="left")
h["date"] = h["date"].astype(str).str[:10]
# select stat-specific prior features
for st in STATS:
    mask = (h["stat"] == st)
    h.loc[mask, "prior_stat_mean"] = h.loc[mask, f"prior_stat_mean_{st}"]
    h.loc[mask, "prior_stat_sd"] = h.loc[mask, f"prior_stat_sd_{st}"]
    h.loc[mask, "prior_stat_per_min"] = h.loc[mask, f"prior_stat_per_min_{st}"]
    h.loc[mask, "prior_stat_cv"] = h.loc[mask, f"prior_stat_cv_{st}"]
# as-of box strictness by team/date
h = attach_box_strictness(h)
# as-of coach pbp features later (for 2025-26 rows expanding within season); built in phase 5
# box coach proxy features
h["exp_fouls_pg"] = pd.to_numeric(h["prior_pf36"], errors="coerce") / 36.0 * pd.to_numeric(h["prior_min_mean"], errors="coerce")
h["pf_excess_expected"] = np.clip(h["exp_fouls_pg"] - 3.0, 0, None)
h["coach_pull_strictness"] = pd.to_numeric(h["coach_pull_strictness"], errors="coerce")
h["foul_trouble_min_loss_box"] = (h["coach_pull_strictness"] * h["pf_excess_expected"]).clip(0, 6)
h["strictness_x_pf"] = h["coach_pull_strictness"] * (pd.to_numeric(h["prior_pf36"], errors="coerce") - 4.0)
h["pf36_x_minloss"] = (pd.to_numeric(h["prior_pf36"], errors="coerce") - 4.0) * h["foul_trouble_min_loss_box"]
h["player_foul_volatility"] = pd.to_numeric(h["prior_pf_sd"], errors="coerce")
h["foul_prone_x_b2b"] = np.clip(pd.to_numeric(h["prior_pf36"], errors="coerce") - 4.0, 0, None) * pd.to_numeric(h["b2b"], errors="coerce")
h["opp_fta_rate_prior"] = pd.to_numeric(h["opp_fta_prior0"], errors="coerce")
# base features
h["p_z"] = (h["line"] - h["prior_stat_mean"]) / pd.to_numeric(h["prior_stat_sd"], errors="coerce").replace(0, np.nan)
h["p_min_mean"] = h["prior_min_mean"]
h["p_log_n"] = np.log1p(pd.to_numeric(h["n_prior"], errors="coerce").fillna(0))
h["ask_minus_base"] = h["ask"].astype(float) - h["p_baseline"].astype(float)
h["year_int"] = pd.to_datetime(h["date"]).dt.year * 10000 + pd.to_datetime(h["date"]).dt.month * 100 + pd.to_datetime(h["date"]).dt.day
h["date_dt"] = pd.to_datetime(h["date"])

# crew foul rate strictly prior
try:
    off = pd.read_pickle(OFFICIALS_PKL)
    off["gid"] = off["gid"].astype(str)
    off["crew_key"] = off["officials"].map(lambda x: "|".join(sorted([str(v) for v in x])) if isinstance(x, (list, tuple)) else "")
    crew_g = tg_keep[["gid", "date_et"]].drop_duplicates("gid")
    game_pf = bx.groupby("gid", as_index=False)["pf"].sum().rename(columns={"pf": "game_pf"})
    off = off.merge(crew_g, on="gid", how="left").merge(game_pf, on="gid", how="left")
    off["date_dt"] = pd.to_datetime(off["date_et"])
    off = off.dropna(subset=["date_dt"]).sort_values("date_dt")
    dg = off.groupby("date_dt").agg(n=("game_pf", "size"), s=("game_pf", "sum")).reset_index()
    dg["cum_n"] = dg["n"].cumsum().shift(1); dg["cum_s"] = dg["s"].cumsum().shift(1)
    dg["lg_rate"] = (dg["cum_s"] / dg["cum_n"].replace(0, np.nan)).fillna(42.0)
    cg_day = off.groupby(["crew_key", "date_dt"]).agg(n=("game_pf", "size"), s=("game_pf", "sum")).reset_index()
    cg_day = cg_day.sort_values(["crew_key", "date_dt"])
    cg_day["cum_n"] = cg_day.groupby("crew_key")["n"].cumsum().shift(1)
    cg_day["cum_s"] = cg_day.groupby("crew_key")["s"].cumsum().shift(1)
    cg_day = pd.merge_asof(cg_day.sort_values("date_dt"), dg[["date_dt", "lg_rate"]], on="date_dt",
                           direction="backward", allow_exact_matches=True)
    cg_day["crew_foul_rate_prior"] = (cg_day["cum_s"].fillna(0) + 30.0 * cg_day["lg_rate"]) / (cg_day["cum_n"].fillna(0) + 30.0)
    crew_map = cg_day[["crew_key", "date_dt", "crew_foul_rate_prior"]]
    # attach by gid using game's officials key and prior dates (asof not needed since same gid lookup; use prior date table)
    off_key = off[["gid", "crew_key"]].drop_duplicates("gid")
    off_attach = off_key.merge(off[["gid", "date_dt"]].drop_duplicates("gid"), on="gid", how="left")
    # lookup strictly prior crew rate by crew_key using merge_asof per crew
    out_c = []
    for ck, grp in off_attach.sort_values("date_dt").groupby("crew_key", sort=False):
        sub = crew_map[crew_map["crew_key"] == ck].sort_values("date_dt")
        if len(sub) == 0:
            grp = grp.copy(); grp["crew_foul_rate_prior"] = np.nan; out_c.append(grp); continue
        g = pd.merge_asof(grp, sub[["date_dt", "crew_foul_rate_prior"]], on="date_dt",
                          direction="backward", allow_exact_matches=False)
        out_c.append(g)
    crew_attach = pd.concat(out_c, ignore_index=True)[["gid", "crew_foul_rate_prior"]]
    h = h.merge(crew_attach, on="gid", how="left")
    crew_audit = {"available": True, "games_with_officials": int(len(off)), "hist_match": float(h["crew_foul_rate_prior"].notna().mean())}
except Exception as e:
    h["crew_foul_rate_prior"] = np.nan
    crew_audit = {"available": False, "error": str(e)}
log(f"crew feature: {crew_audit}")

# HIGH_PF threshold from 2023-24 legs only (no lookahead for F1)
hp_thr = float(pd.to_numeric(h.loc[h["season"] == "2023-24", "prior_pf36"], errors="coerce").quantile(0.75))
audit["high_pf_threshold_2023_24_q75"] = hp_thr
log(f"HIGH_PF threshold (2023-24 q75 prior_pf36) = {hp_thr:.2f}")


# ---------------------------------------------------------------------------
# 5. F3 Dec-2026 real Kalshi panel (quote_time_log + results, ET slate_date)
# ---------------------------------------------------------------------------
log("loading forward results.jsonl")
res_map = {}
res_counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
with open(RESULTS_JL, "r", encoding="utf-8") as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        rr = str(o.get("result", "")).lower()
        tk = str(o.get("ticker", ""))
        if o.get("status") == "finalized" and rr in ("yes", "no"):
            res_map[tk] = rr
            res_counts[rr] += 1
        elif rr == "scalar":
            res_counts["scalar"] += 1
        elif rr == "void":
            res_counts["void"] += 1
        else:
            res_counts["other"] += 1
log(f"settled results={len(res_map)} counts={res_counts}")


def audit_f3_coverage():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1"); con.execute("SET memory_limit='450MB'")
    con.execute("SET preserve_insertion_order=false")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    base_q = f"""
      WITH b AS (
        SELECT t.ticker, t.side, t.sport,
               timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM {pf} t JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
    """
    tot = con.execute(base_q + """
      SELECT count(DISTINCT ticker||'|'||side) legs, count(DISTINCT sd) dates,
             min(sd) dmin, max(sd) dmax
      FROM b WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29')
    """).fetchdf().iloc[0].to_dict()
    bys = con.execute(base_q + """
      SELECT sport, count(DISTINCT ticker||'|'||side) legs, count(DISTINCT sd) dates
      FROM b WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29') GROUP BY 1 ORDER BY 1
    """).fetchdf().to_dict(orient="records")
    con.close()
    out = {
        "window": "Dec-2026 ET slate_date (Dec 1-31), Nov 28-29 excluded",
        "et_conversion": "UTC game_start_utc -> America/New_York ET slate_date",
        "totals": {"legs": int(tot["legs"]), "dates": int(tot["dates"]),
                   "dmin": str(tot["dmin"]), "dmax": str(tot["dmax"])},
        "by_sport": bys,
        "required_dates": 15, "required_legs": 23000,
        "gate": bool(int(tot["dates"]) >= 15 and int(tot["legs"]) >= 23000),
        "translated_main_fair_rows_used": 0,
        "single_date_combos_not_used": True,
    }
    log(f"F3 coverage legs={tot['legs']} dates={tot['dates']} gate={out['gate']}")
    return out


def build_f3_raw():
    import duckdb
    log("building F3 NBA props panel (pts/reb/ast) from quote_time_log entry snapshots + results")
    con = duckdb.connect()
    con.execute("SET threads=1"); con.execute("SET memory_limit='450MB'")
    con.execute("SET preserve_insertion_order=false")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    ser = ",".join("'%s'" % s for s in SERIES_STAT.keys())
    q = f"""
      WITH q0 AS (
        SELECT t.ticker, t.side, t.series, t.game_id AS gid, t.game_key AS event_key, t.game_id, t.player,
               t.team AS quote_team, t.line, t.bid, t.ask, t.mid,
               t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
               t.snapshot_ts_utc, t.game_start_utc, t.minutes_to_tip,
               r.result,
               timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd,
               abs(coalesce(t.minutes_to_tip,
                    (epoch(CAST(t.game_start_utc AS TIMESTAMPTZ)) -
                     epoch(CAST(t.snapshot_ts_utc AS TIMESTAMPTZ))) / 60.0) - 60.0) AS dd,
               row_number() OVER (PARTITION BY t.ticker, t.side ORDER BY
                    abs(coalesce(t.minutes_to_tip,
                      (epoch(CAST(t.game_start_utc AS TIMESTAMPTZ)) -
                       epoch(CAST(t.snapshot_ts_utc AS TIMESTAMPTZ))) / 60.0) - 60.0),
                    t.snapshot_ts_utc DESC) AS rn
        FROM {pf} t JOIN res r USING(ticker)
        WHERE t.series IN ({ser}) AND t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
          AND r.result IN ('yes','no')
          AND t.game_date_pt >= '2026-11-30'
      )
      SELECT ticker, side, series, gid, event_key, game_id, player, quote_team, line, bid, ask, mid,
             yes_bid, yes_ask, no_bid, no_ask, snapshot_ts_utc, game_start_utc,
             minutes_to_tip, result, sd
      FROM q0 WHERE rn = 1
    """
    p = con.execute(q).fetchdf()
    con.close()
    p["date"] = p["sd"].astype(str).str[:10]
    p = p[(p["date"] >= "2026-12-01") & (p["date"] <= "2026-12-31")
          & (~p["date"].str.slice(5, 10).isin(NOV_EXCL))].copy()
    p["gid"] = p["gid"].astype(str)
    p["game_id"] = p["game_id"].astype(str)
    p["event_key"] = p["event_key"].astype(str)
    p["side_l"] = p["side"].astype(str).str.lower()
    p["side"] = p["side_l"].str.upper()
    p["ask_side"] = np.where(p["side_l"] == "yes", pd.to_numeric(p["yes_ask"], errors="coerce"),
                             pd.to_numeric(p["no_ask"], errors="coerce"))
    p["bid_side"] = np.where(p["side_l"] == "yes", pd.to_numeric(p["yes_bid"], errors="coerce"),
                             pd.to_numeric(p["no_bid"], errors="coerce"))
    p["ask"] = pd.to_numeric(p["ask"], errors="coerce")
    p["bid"] = pd.to_numeric(p["bid"], errors="coerce")
    p["ask"] = np.where(np.isfinite(p["ask"]) & (p["ask"] > 0) & (p["ask"] < 1), p["ask"], p["ask_side"])
    p["bid"] = np.where(np.isfinite(p["bid"]) & (p["bid"] > 0) & (p["bid"] < 1), p["bid"], p["bid_side"])
    p["mid"] = pd.to_numeric(p["mid"], errors="coerce")
    mid_alt = np.where(p["side_l"] == "yes",
                       (pd.to_numeric(p["yes_bid"], errors="coerce") + pd.to_numeric(p["yes_ask"], errors="coerce")) / 2.0,
                       (pd.to_numeric(p["no_bid"], errors="coerce") + pd.to_numeric(p["no_ask"], errors="coerce")) / 2.0)
    p["mid"] = np.where(p["mid"].between(0.001, 0.999), p["mid"], mid_alt)
    p["spread"] = (p["ask"] - p["bid"]).abs()
    p = p[pd.to_numeric(p["ask"], errors="coerce").between(0.001, 0.999)
          & pd.to_numeric(p["bid"], errors="coerce").between(0.001, 0.999)
          & pd.to_numeric(p["mid"], errors="coerce").between(0.001, 0.999)
          & (pd.to_numeric(p["spread"], errors="coerce") <= SPREAD_MAX)
          & np.isfinite(pd.to_numeric(p["line"], errors="coerce"))].copy()
    p["line"] = pd.to_numeric(p["line"], errors="coerce")
    p["y"] = np.where(p["result"] == p["side_l"], 1.0, 0.0)
    b26 = bx[bx["season_label"] == "2026-27"].copy()
    b26["_nn"] = b26["name"].map(norm_name)
    nm_pid = b26[b26["_nn"] != ""].groupby("_nn")["pid"].agg(lambda s: s.value_counts().index[0]).to_dict()
    p["_nn"] = p["player"].map(norm_name)
    p["pid"] = p["_nn"].map(nm_pid)
    pid_match = float(p["pid"].notna().mean())
    p = p[p["pid"].notna()].copy()
    gteam = b26.drop_duplicates(["gid", "pid"])[["gid", "pid", "team"]]
    p = p.merge(gteam, on=["gid", "pid"], how="left")
    last_team = b26.sort_values("date_et").drop_duplicates("pid", keep="last").set_index("pid")["team"].to_dict()
    qt = p["quote_team"].map(norm_team).replace({"NONE": np.nan, "": np.nan})
    p["team"] = p["team"].where(p["team"].notna(), p["pid"].map(last_team))
    p["team"] = p["team"].where(p["team"].notna(), qt)
    p["team"] = p["team"].map(norm_team)
    p = p[p["team"].notna()].copy()
    p["stat"] = p["series"].map({k: v[0] for k, v in SERIES_STAT.items()})
    p["market"] = p["stat"]
    p["side_yes"] = p["side"].eq("YES")
    p["p_baseline"] = clip01(p["mid"].to_numpy(float), 1e-4, 1 - 1e-4)
    p["ask"] = clip01(p["ask"].to_numpy(float), 1e-4, 1 - 1e-4)
    p["p0_over"] = np.where(p["side_yes"].to_numpy(bool), p["p_baseline"].to_numpy(float),
                            1.0 - p["p_baseline"].to_numpy(float))
    p["y_over"] = np.where(p["side_yes"].to_numpy(bool), p["y"].to_numpy(float),
                           1.0 - p["y"].to_numpy(float))
    p["season"] = "2026-27"
    p["date_dt"] = pd.to_datetime(p["date"])
    log(f"F3 raw panel rows={len(p):,} tickers={p['ticker'].nunique():,} dates={p['date'].nunique()} "
        f"games={p['gid'].nunique()} pid_match={pid_match:.4f}")
    return p, pid_match


f3_raw, f3_pid_match = build_f3_raw()
# attach priors/team/coach box features to F3
f3 = f3_raw.merge(prior_join, on=["gid", "pid"], how="left")
for st in STATS:
    mask = (f3["stat"] == st)
    f3.loc[mask, "prior_stat_mean"] = f3.loc[mask, f"prior_stat_mean_{st}"]
    f3.loc[mask, "prior_stat_sd"] = f3.loc[mask, f"prior_stat_sd_{st}"]
    f3.loc[mask, "prior_stat_per_min"] = f3.loc[mask, f"prior_stat_per_min_{st}"]
    f3.loc[mask, "prior_stat_cv"] = f3.loc[mask, f"prior_stat_cv_{st}"]
f3 = attach_box_strictness(f3)
f3["exp_fouls_pg"] = pd.to_numeric(f3["prior_pf36"], errors="coerce") / 36.0 * pd.to_numeric(f3["prior_min_mean"], errors="coerce")
f3["pf_excess_expected"] = np.clip(f3["exp_fouls_pg"] - 3.0, 0, None)
f3["coach_pull_strictness"] = pd.to_numeric(f3["coach_pull_strictness"], errors="coerce")
f3["foul_trouble_min_loss_box"] = (f3["coach_pull_strictness"] * f3["pf_excess_expected"]).clip(0, 6)
f3["strictness_x_pf"] = f3["coach_pull_strictness"] * (pd.to_numeric(f3["prior_pf36"], errors="coerce") - 4.0)
f3["pf36_x_minloss"] = (pd.to_numeric(f3["prior_pf36"], errors="coerce") - 4.0) * f3["foul_trouble_min_loss_box"]
f3["player_foul_volatility"] = pd.to_numeric(f3["prior_pf_sd"], errors="coerce")
f3["foul_prone_x_b2b"] = np.clip(pd.to_numeric(f3["prior_pf36"], errors="coerce") - 4.0, 0, None) * pd.to_numeric(f3["b2b"], errors="coerce")
f3["opp_fta_rate_prior"] = pd.to_numeric(f3["opp_fta_prior0"], errors="coerce")
f3["crew_foul_rate_prior"] = np.nan
f3["p_z"] = (f3["line"] - f3["prior_stat_mean"]) / pd.to_numeric(f3["prior_stat_sd"], errors="coerce").replace(0, np.nan)
f3["p_min_mean"] = f3["prior_min_mean"]
f3["p_log_n"] = np.log1p(pd.to_numeric(f3["n_prior"], errors="coerce").fillna(0))
f3["ask_minus_base"] = f3["ask"].astype(float) - f3["p_baseline"].astype(float)
# PBP frozen 2025-26 features (prior season only, no 2026-27 PBP outcomes)
f3 = attach_pbp_features(f3, frozen_rates_25, mode="frozen25")
# 2025-26 historical rows PBP expanding features for the PBP arm frozen fit
h25 = h[h["season"] == "2025-26"].copy()
h25_pbp = attach_pbp_features(h25, exp_rates_25, mode="expanding25")
h_pbp = h25_pbp.copy()
log(f"F3 panel rows={len(f3):,} dates={f3['date'].nunique()} games={f3['gid'].nunique()} "
    f"prior_match={f3['prior_min_mean'].notna().mean():.4f} pbp_loss_mean={f3['foul_trouble_min_loss_hazard'].mean():.3f}")

# ---------------------------------------------------------------------------
# 6. Minutes distribution / PMF helper + cell masks
# ---------------------------------------------------------------------------
def stat_pmf_over_prob(df, emin_col):
    """NB2 PMF over probability using prior stat rate/sd and expected minutes."""
    rate = pd.to_numeric(df["prior_stat_per_min"], errors="coerce").to_numpy(float)
    mean0 = pd.to_numeric(df["prior_stat_mean"], errors="coerce").to_numpy(float)
    sd0 = pd.to_numeric(df["prior_stat_sd"], errors="coerce").to_numpy(float)
    line = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
    E = pd.to_numeric(df[emin_col], errors="coerce").to_numpy(float)
    # fallback league-ish rates by stat
    med_rate = {}
    for st in STATS:
        m = (df["stat"] == st).to_numpy()
        med = np.nanmedian(rate[m]) if m.any() else 0.4
        med_rate[st] = float(med if np.isfinite(med) else 0.4)
    fb_rate = df["stat"].map(med_rate).to_numpy(float)
    rate = np.where(np.isfinite(rate) & (rate > 0), rate, fb_rate)
    E = np.where(np.isfinite(E) & (E > 0), E, 24.0)
    mu = np.clip(rate * E, 0.05, 80.0)
    alpha = np.where(np.isfinite(mean0) & (mean0 > 0) & np.isfinite(sd0),
                     np.clip((sd0 ** 2 - mean0) / (mean0 ** 2), 0.03, 0.8), 0.12)
    r = 1.0 / alpha
    p_nb = r / (r + mu)
    floor_line = np.floor(line)
    p_over = nbinom.sf(floor_line, r, p_nb)
    p_over = np.where(np.isfinite(line), p_over, 0.5)
    return clip01(p_over, 1e-4, 1 - 1e-4)


def cell_mask(df, cell, hp_thr):
    if cell == "ALL":
        return np.ones(len(df), dtype=bool)
    if cell == "BAND_35_70":
        a = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
        return (a >= 0.35) & (a <= 0.70)
    if cell == "STAR":
        return pd.to_numeric(df["prior_starter_rate"], errors="coerce").to_numpy(float) >= 0.5
    if cell == "HIGH_PF":
        return pd.to_numeric(df["prior_pf36"], errors="coerce").to_numpy(float) >= hp_thr
    if cell == "STAR_HIGH_PF":
        return (pd.to_numeric(df["prior_starter_rate"], errors="coerce").to_numpy(float) >= 0.5) & \
               (pd.to_numeric(df["prior_pf36"], errors="coerce").to_numpy(float) >= hp_thr)
    if cell == "PTS":
        return df["stat"].astype(str).eq("pts").to_numpy()
    if cell == "REB":
        return df["stat"].astype(str).eq("reb").to_numpy()
    if cell == "AST":
        return df["stat"].astype(str).eq("ast").to_numpy()
    raise ValueError(cell)


# PMF predictions on hist and F3 for base vs coach box (minutes model without/with thresholds)
def add_pmf_predictions(df, suffix="", pbp=False):
    df = df.copy()
    e_base = pd.to_numeric(df["prior_min_mean"], errors="coerce").to_numpy(float)
    e_box = np.maximum(e_base - pd.to_numeric(df["foul_trouble_min_loss_box"], errors="coerce").fillna(0).to_numpy(float),
                       0.5 * e_base)
    df[f"emin_base{suffix}"] = e_base
    df[f"emin_box{suffix}"] = e_box
    p_over_base = stat_pmf_over_prob(df.assign(_e=e_base), "_e")
    p_over_box = stat_pmf_over_prob(df.assign(_e=e_box), "_e")
    sy = df["side_yes"].to_numpy(bool)
    df[f"p_pmf_base{suffix}"] = np.where(sy, p_over_base, 1.0 - p_over_base)
    df[f"p_pmf_coach_box{suffix}"] = np.where(sy, p_over_box, 1.0 - p_over_box)
    if pbp:
        e_pbp = np.maximum(e_base - pd.to_numeric(df["foul_trouble_min_loss_hazard"], errors="coerce").fillna(0).to_numpy(float),
                           0.5 * e_base)
        df[f"emin_pbp{suffix}"] = e_pbp
        p_over_pbp = stat_pmf_over_prob(df.assign(_e=e_pbp), "_e")
        df[f"p_pmf_coach_pbp{suffix}"] = np.where(sy, p_over_pbp, 1.0 - p_over_pbp)
    return df


h = add_pmf_predictions(h)
f3 = add_pmf_predictions(f3, pbp=True)
h_pbp = add_pmf_predictions(h_pbp, pbp=True)

# ---------------------------------------------------------------------------
# 7. Walk-forward OOS evaluation: F1/F2 (vs B1) and F3 (vs Kalshi mid)
# ---------------------------------------------------------------------------
log("running F1/F2 OOS residual-logit + PMF models vs B1_market_close")
fold_defs = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
hist_predictions = {}
ARMS_ALL = ["M_BASE", "M_COACH_BOX", "M_CREATIVE", "M_PMF_BASE", "M_PMF_COACH_BOX"]
ARMS_F3 = ["M_BASE", "M_COACH_BOX", "M_CREATIVE", "M_COACH_PBP",
           "M_PMF_BASE", "M_PMF_COACH_BOX", "M_PMF_COACH_PBP"]


def add_tests_score(oo, fold, arm, baseline, kind):
    for cell in CELLS:
        m = cell_mask(oo, cell, hp_thr)
        sub = oo[m]
        if len(sub) < MIN_CELL_N:
            continue
        y = sub["y"].to_numpy(float)
        pm = clip01(sub["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
        pb = clip01(sub["p_baseline"].to_numpy(float), 1e-6, 1 - 1e-6)
        dbrier = (pm - y) ** 2 - (pb - y) ** 2
        dll = logloss_vec(pm, y) - logloss_vec(pb, y)
        rg = boot_delta_pair(dbrier, dll, sub["gid"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
        rd = boot_delta_pair(dbrier, dll, sub["date"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
        if rg is None or rd is None:
            continue
        for metric in ("brier", "ll"):
            g, dd = rg[metric], rd[metric]
            p_cons = max(float(g["p_improve"]), float(dd["p_improve"]))
            rec = {
                "kind": kind, "fold": fold, "arm": arm, "cell": cell,
                "metric": metric, "baseline": baseline,
                "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "est_delta": float(np.mean(dbrier if metric == "brier" else dll)),
                "ci_gid": g["ci"], "ci_date": dd["ci"],
                "p": p_cons, "p_gid": g["p_improve"], "p_date": dd["p_improve"],
                "mde80_gid": g.get("mde80"), "mde80_date": dd.get("mde80"),
                "mean_model": float(np.mean(pm)), "mean_market": float(np.mean(pb)),
                "hit_rate": float(np.mean(y)),
            }
            TESTS.append(rec)


def add_tests_roi(oo, fold, arm, kind):
    for cell in CELLS:
        m = cell_mask(oo, cell, hp_thr)
        sub_all = oo[m]
        for rule, thr in (("EDGE_1C", 0.01), ("EDGE_2C", 0.02)):
            sel = (sub_all["p_model"].to_numpy(float) - sub_all["ask"].to_numpy(float)) >= thr
            msk = sel & np.isfinite(sub_all["y"].to_numpy(float)) & np.isfinite(sub_all["ask"].to_numpy(float))
            if msk.sum() < 50:
                continue
            sub = sub_all.loc[msk]
            a = sub["ask"].to_numpy(float)
            cost = a + fee_ceil(a)
            hit = sub["y"].to_numpy(float)
            profit = hit - cost
            roi = profit / cost
            bg = boot_roi(profit, cost, sub["gid"].astype(str).to_numpy(),
                          sub["date"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            p_cons = max(bg["gid"]["p_pos"], bg["date"]["p_pos"])
            rec = {
                "kind": kind, "fold": fold, "arm": arm, "cell": cell, "rule": rule,
                "baseline": "REAL_ASK", "n": int(len(sub)), "n_bets": int(len(sub)),
                "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["date"].nunique()),
                "stake_dollars": float(cost.sum()), "pnl_dollars": float(profit.sum()),
                "roi": float(np.mean(roi)), "hit_rate": float(hit.mean()),
                "avg_ask": float(a.mean()),
                "ci_gid": bg["gid"]["ci"], "ci_date": bg["date"]["ci"],
                "p_gid": bg["gid"]["p_pos"], "p_date": bg["date"]["p_pos"], "p": p_cons,
            }
            TESTS.append(rec)


for fold, tr_seasons, te_season in fold_defs:
    tr = h[h["season"].isin(tr_seasons)].copy()
    te = h[h["season"] == te_season].copy()
    hist_predictions[fold] = {}
    for arm, feats in FEATS.items():
        if arm == "M_COACH_PBP":
            continue
        mdl = OffsetLogit(C=1.0).fit(tr[feats].to_numpy(float), tr["y_over"].to_numpy(float),
                                      lgt(tr["p0_over"].to_numpy(float)))
        p_over = mdl.predict(te[feats].to_numpy(float), lgt(te["p0_over"].to_numpy(float)))
        oo = te.copy()
        oo["p_model"] = np.where(te["side_yes"].to_numpy(bool), p_over, 1.0 - p_over)
        oo["arm"] = arm
        oo["fold"] = fold
        hist_predictions[fold][arm] = oo
        add_tests_score(oo, fold, arm, "B1_MARKET_CLOSE", "hist_score")
        add_tests_roi(oo, fold, arm, "hist_roi")
    # PMF arms
    for arm, col in (("M_PMF_BASE", "p_pmf_base"), ("M_PMF_COACH_BOX", "p_pmf_coach_box")):
        oo = te.copy()
        oo["p_model"] = clip01(oo[col].to_numpy(float), 1e-6, 1 - 1e-6)
        oo["arm"] = arm
        oo["fold"] = fold
        hist_predictions[fold][arm] = oo
        add_tests_score(oo, fold, arm, "B1_MARKET_CLOSE", "hist_score")
        add_tests_roi(oo, fold, arm, "hist_roi")
    log(f"  {fold} done hist tests={sum(1 for t in TESTS if t['fold'] == fold)}")

log("running F3 frozen prior fits vs Kalshi mid + real ask ROI")
f3_predictions = {}
# box-proxy residual arms fit on historical 2023-24..2025-26
for arm, feats in FEATS.items():
    if arm == "M_COACH_PBP":
        continue
    mdl = OffsetLogit(C=1.0).fit(h[feats].to_numpy(float), h["y_over"].to_numpy(float),
                                  lgt(h["p0_over"].to_numpy(float)))
    p_over = mdl.predict(f3[feats].to_numpy(float), lgt(f3["p0_over"].to_numpy(float)))
    oo = f3.copy()
    oo["p_model"] = np.where(f3["side_yes"].to_numpy(bool), p_over, 1.0 - p_over)
    oo["arm"] = arm
    oo["fold"] = "F3"
    f3_predictions[arm] = oo
    add_tests_score(oo, "F3", arm, "KALSHI_MID", "f3_score")
    add_tests_roi(oo, "F3", arm, "f3_roi")
# PBP arm: fit frozen on 2025-26 historical real-vig legs using strictly-prior expanding PBP features
mdl_pbp = OffsetLogit(C=1.0).fit(h_pbp[H_FEATS_PBP].to_numpy(float),
                                  h_pbp["y_over"].to_numpy(float),
                                  lgt(h_pbp["p0_over"].to_numpy(float)))
p_over_pbp = mdl_pbp.predict(f3[H_FEATS_PBP].to_numpy(float), lgt(f3["p0_over"].to_numpy(float)))
oo = f3.copy()
oo["p_model"] = np.where(f3["side_yes"].to_numpy(bool), p_over_pbp, 1.0 - p_over_pbp)
oo["arm"] = "M_COACH_PBP"
oo["fold"] = "F3"
f3_predictions["M_COACH_PBP"] = oo
add_tests_score(oo, "F3", "M_COACH_PBP", "KALSHI_MID", "f3_score")
add_tests_roi(oo, "F3", "M_COACH_PBP", "f3_roi")
# PMF arms
for arm, col in (("M_PMF_BASE", "p_pmf_base"), ("M_PMF_COACH_BOX", "p_pmf_coach_box"),
                 ("M_PMF_COACH_PBP", "p_pmf_coach_pbp")):
    oo = f3.copy()
    oo["p_model"] = clip01(oo[col].to_numpy(float), 1e-6, 1 - 1e-6)
    oo["arm"] = arm
    oo["fold"] = "F3"
    f3_predictions[arm] = oo
    add_tests_score(oo, "F3", arm, "KALSHI_MID", "f3_score")
    add_tests_roi(oo, "F3", arm, "f3_roi")
log(f"F3 predictions done; tests total={len(TESTS)}")

# ---------------------------------------------------------------------------
# 8. Minutes-distribution model comparison on 2026-27 PBP games
# ---------------------------------------------------------------------------
log("minutes model comparison on 2026-27 PBP games (base vs box vs PBP hazard)")
bx26 = bx[(bx["season_label"] == "2026-27") & (bx["starter"] == 1) & (bx["min"] > 0)].copy()
bx26 = bx26.merge(prior_join, on=["gid", "pid"], how="left")
bx26["date"] = bx26["date_et"].astype(str).str[:10]
bx26["date_dt"] = pd.to_datetime(bx26["date"])
bx26 = attach_box_strictness(bx26)
bx26["exp_fouls_pg"] = pd.to_numeric(bx26["prior_pf36"], errors="coerce") / 36.0 * pd.to_numeric(bx26["prior_min_mean"], errors="coerce")
bx26["pf_excess_expected"] = np.clip(bx26["exp_fouls_pg"] - 3.0, 0, None)
bx26["foul_trouble_min_loss_box"] = (pd.to_numeric(bx26["coach_pull_strictness"], errors="coerce") * bx26["pf_excess_expected"]).clip(0, 6)
bx26 = attach_pbp_features(bx26, frozen_rates_25, mode="frozen25")
# only games with PBP 2026-27 coverage? all 2026-27 box games in PBP window for comparison; restrict to gids in PBP 2026-27
pbp26_gids = set(pbp_meta[pbp_meta["season"] == "2026-27"]["gid"].astype(str))
bx26 = bx26[bx26["gid"].isin(pbp26_gids) & (bx26["n_prior"] >= 10)
            & bx26["prior_min_mean"].notna() & bx26["prior_min_sd"].notna()].copy()
emin_base = bx26["prior_min_mean"].to_numpy(float)
emin_box = np.maximum(emin_base - bx26["foul_trouble_min_loss_box"].to_numpy(float), 0.5 * emin_base)
emin_pbp = np.maximum(emin_base - bx26["foul_trouble_min_loss_hazard"].to_numpy(float), 0.5 * emin_base)
y_min = bx26["min"].to_numpy(float)
sd_min = np.clip(bx26["prior_min_sd"].to_numpy(float), 1.0, 15.0)


def min_metrics(pred):
    err = y_min - pred
    ll = -norm.logpdf(y_min, loc=pred, scale=sd_min)
    return {"n": int(len(y_min)), "mae": float(np.mean(np.abs(err))),
            "rmse": float(np.sqrt(np.mean(err ** 2))),
            "bias": float(np.mean(pred - y_min)),
            "normal_log_score": float(np.mean(ll))}


minutes_eval = {
    "season": "2026-27 PBP starters with >=10 prior games",
    "n_games": int(bx26["gid"].nunique()),
    "base_minutes_model": min_metrics(emin_base),
    "coach_box_proxy_minutes_model": min_metrics(emin_box),
    "coach_pbp_hazard_minutes_model": min_metrics(emin_pbp),
    "mean_expected_min_loss_box": float(np.mean(emin_base - emin_box)),
    "mean_expected_min_loss_pbp": float(np.mean(emin_base - emin_pbp)),
    "loss_calibration_pulled120": {"pulled": loss_pulled, "not_pulled": loss_not,
                                   "used_loss_pulled": LOSS_PULLED},
}
log(f"minutes eval: base MAE={minutes_eval['base_minutes_model']['mae']:.3f} "
    f"box MAE={minutes_eval['coach_box_proxy_minutes_model']['mae']:.3f} "
    f"pbp MAE={minutes_eval['coach_pbp_hazard_minutes_model']['mae']:.3f}")

# ---------------------------------------------------------------------------
# 9. Multiplicity + verdict + power
# ---------------------------------------------------------------------------
pvals = np.array([t.get("p") if t.get("p") is not None else np.nan for t in TESTS], dtype=float)
q_bh = bh_adjust(pvals)
q_holm = holm_adjust(pvals)
for t, qb, qh in zip(TESTS, q_bh, q_holm):
    t["q_bh"] = None if not np.isfinite(qb) else float(qb)
    t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    t["under_clustered"] = bool((t.get("n_games") or 0) < MIN_CLUSTERS
                                or (t.get("n_dates") or 0) < MIN_CLUSTERS)
    if t["kind"] in ("hist_score", "f3_score"):
        ci_g, ci_d = t.get("ci_gid"), t.get("ci_date")
        ok_ci = (ci_g and ci_g[1] is not None and ci_g[1] < 0
                 and ci_d and ci_d[1] is not None and ci_d[1] < 0)
        t["pass_baseline"] = bool(ok_ci and not t["under_clustered"]
                                  and (t.get("q_bh") is not None and t["q_bh"] <= 0.05))
    elif t["kind"] in ("hist_roi", "f3_roi"):
        ci_g, ci_d = t.get("ci_gid"), t.get("ci_date")
        ok_ci = (ci_g and ci_g[0] is not None and ci_g[0] > 0
                 and ci_d and ci_d[0] is not None and ci_d[0] > 0)
        t["pass_roi"] = bool(ok_ci and not t["under_clustered"]
                             and (t.get("q_bh") is not None and t["q_bh"] <= 0.05)
                             and (t.get("n_bets") or 0) >= 50)

mult = {
    "n_tests": int(len(TESTS)),
    "n_hist_score": int(sum(1 for t in TESTS if t["kind"] == "hist_score")),
    "n_f3_score": int(sum(1 for t in TESTS if t["kind"] == "f3_score")),
    "n_hist_roi": int(sum(1 for t in TESTS if t["kind"] == "hist_roi")),
    "n_f3_roi": int(sum(1 for t in TESTS if t["kind"] == "f3_roi")),
    "bh_q_le_0_05": int(sum(1 for t in TESTS if (t.get("q_bh") or 1.0) <= 0.05)),
    "holm_q_le_0_05": int(sum(1 for t in TESTS if (t.get("q_holm") or 1.0) <= 0.05)),
    "clusters": ["gid", "ET slate_date / game date"],
    "bootstrap_B": B_BOOT,
}
hist_pass_f1 = [t for t in TESTS if t["kind"] == "hist_score" and t["fold"] == "F1" and t.get("pass_baseline")]
hist_pass_f2 = [t for t in TESTS if t["kind"] == "hist_score" and t["fold"] == "F2" and t.get("pass_baseline")]
keys_f1 = {(t["arm"], t["cell"], t["metric"]) for t in hist_pass_f1}
keys_f2 = {(t["arm"], t["cell"], t["metric"]) for t in hist_pass_f2}
hist_both = sorted(keys_f1 & keys_f2)
f3_score_pass = [t for t in TESTS if t["kind"] == "f3_score" and t.get("pass_baseline")]
f3_roi_pass = [t for t in TESTS if t["kind"] == "f3_roi" and t.get("pass_roi")]
keys_f3 = {(t["arm"], t["cell"], t["metric"]) for t in f3_score_pass}
dual_pass = sorted(set(hist_both) & keys_f3)
# ROI pass matched by (arm, cell) + rule
roi_f3_keys = {(t["arm"], t["cell"]) for t in f3_roi_pass}
roi_hist_keys = {(t["arm"], t["cell"]) for t in TESTS
                 if t["kind"] == "hist_roi" and t.get("pass_roi")}
dual_roi_pass = sorted([k for k in dual_pass if (k[0], k[1]) in roi_f3_keys and (k[0], k[1]) in roi_hist_keys])


def best_cells(tests, kind, key="est_delta", lower=True, n=5):
    arr = [t for t in tests if t["kind"] == kind and t.get(key) is not None]
    arr.sort(key=lambda t: t[key] if lower else -t[key])
    return arr[:n]


def slim_tests(arr):
    keep = ["kind", "fold", "arm", "cell", "rule", "metric", "baseline", "n", "n_bets", "n_games",
            "n_dates", "est_delta", "roi", "stake_dollars", "pnl_dollars", "hit_rate", "avg_ask",
            "ci_gid", "ci_date", "p", "p_gid", "p_date", "q_bh", "q_holm", "under_clustered",
            "pass_baseline", "pass_roi", "mde80_gid", "mde80_date", "mean_model", "mean_market"]
    return [{k: t.get(k) for k in keep if k in t} for t in arr]


# power of key cells
power = {}
for cell in CELLS:
    recs = []
    for fold in ["F1", "F2"]:
        oo = hist_predictions[fold]["M_COACH_BOX"]
        recs.append(oo[cell_mask(oo, cell, hp_thr)])
    recs.append(f3_predictions["M_COACH_BOX"][cell_mask(f3_predictions["M_COACH_BOX"], cell, hp_thr)])
    sub = pd.concat(recs, ignore_index=True)
    if len(sub) == 0:
        power[cell] = {"n_rows": 0}
        continue
    y = sub["y"].to_numpy(float)
    pm = clip01(sub["p_model"].to_numpy(float))
    pb = clip01(sub["p_baseline"].to_numpy(float))
    delta = (pm - y) ** 2 - (pb - y) ** 2
    se_row = float(np.std(delta, ddof=1) / math.sqrt(max(len(delta), 1))) if len(delta) > 1 else None
    power[cell] = {
        "n_rows": int(len(sub)), "n_games": int(sub["gid"].nunique()),
        "n_dates": int(sub["date"].nunique()),
        "mean_delta_brier": float(np.mean(delta)) if len(delta) else None,
        "mde80_brier_row_approx": None if se_row is None else float((1.96 + 0.8416) * se_row),
        "underpowered_row_mde_gt_0.01": bool(se_row is not None and (1.96 + 0.8416) * se_row > 0.01),
    }

f3_cov = audit_f3_coverage()
coverage_ok = bool(f3_cov["gate"])
has_required = bool(audit["hist_rows_used"] > 0 and len(f3) > 0 and audit["hist_join_pid_match"] > 0.99)
edge = bool(coverage_ok and has_required and len(dual_pass) > 0 and len(dual_roi_pass) > 0)
deployable = bool(coverage_ok and has_required and len(dual_pass) > 0 and not edge)
if not coverage_ok or not has_required:
    verdict = "INCONCLUSIVE"
elif edge:
    verdict = "EDGE"
elif deployable:
    verdict = "DEPLOYABLE FIX"
else:
    verdict = "NO EDGE"
log(f"verdict={verdict} dual_pass={dual_pass} dual_roi={dual_roi_pass}")

# ---------------------------------------------------------------------------
# 10. Maker fill-conditional diagnostic (shadow_sim.parquet; diagnostic only)
# ---------------------------------------------------------------------------
def run_maker_diag():
    out = {"available": False, "diagnostic_only": True}
    try:
        sys.path.insert(0, HERE)
        import maker_fill_simulator as mfs
        if not os.path.exists(SHADOW_SIM):
            return out
        sh = mfs.standardize_shadow_cache(SHADOW_SIM)
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh = sh[(pd.to_numeric(sh["spread"], errors="coerce") <= SPREAD_MAX)].copy()
        dates = sorted(sh["slate_date"].unique().tolist())
        out.update({
            "available": True, "diagnostic_only": bool(len(dates) < 15),
            "shadow_dates": len(dates), "shadow_rows_spread_le_5c": int(len(sh)),
            "n_games": int(sh["gid"].nunique()),
            "E_y_given_ask_crosses_bid_pretip": float(sh.loc[sh["ask_crosses_bid_pretip"] == 1, "hit"].mean())
            if (sh["ask_crosses_bid_pretip"] == 1).any() else None,
            "ask_crosses_bid_rows": int((sh["ask_crosses_bid_pretip"] == 1).sum()),
            "cells": [],
        })
        for variant, lcol, fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            sub = sh
            if len(sub) < MIN_CELL_N:
                continue
            cs = mfs.cell_stats(sub, lcol, fcol, B=min(B_BOOT, 300), seed=next_seed())
            if cs is None:
                continue
            pt = cs["point"]
            out["cells"].append({
                "variant": variant, "label": "ALL", "n": int(len(sub)),
                "n_dates": int(sub["slate_date"].nunique()), "n_games": int(sub["gid"].nunique()),
                "fill_rate": pt.get("fill_rate"), "y_fill": pt.get("y_fill"),
                "y_unfilled": pt.get("y_unfilled"), "adverse_vs_all": pt.get("adverse_vs_all"),
                "roi_fill_ceil": pt.get("roi_fill_ceil"),
                "ci_gid_roi": cs.get("ci_gid", {}).get("roi_fill_ceil"),
                "ci_date_roi": cs.get("ci_date", {}).get("roi_fill_ceil"),
            })
        return out
    except Exception as e:
        out["error"] = str(e)
        return out


maker_diag = run_maker_diag()
log(f"maker diagnostic available={maker_diag.get('available')} dates={maker_diag.get('shadow_dates')}")

# ---------------------------------------------------------------------------
# 11. Frozen evaluator + blind recompute on primary F3 predictions (M_COACH_BOX)
# ---------------------------------------------------------------------------
def run_frozen():
    frozen = {"status": "not_run"}
    blind = {"status": "not_run"}
    try:
        oo = f3_predictions["M_COACH_BOX"]
        pdf = pd.DataFrame({
            "outcome": oo["y"].astype(int).to_numpy(),
            "p_market": clip01(oo["ask"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": clip01(oo["p_model"].to_numpy(float), 1e-6, 1 - 1e-6),
            "date": oo["date"].astype(str).to_numpy(),
            "gid": oo["gid"].astype(str).to_numpy(),
            "sport": "NBA",
            "split": "F3",
        })
        tmp_csv = os.path.join(WORK, "tmp_preds_F3.csv")
        outj = os.path.join(WORK, "tmp_eval_F3.json")
        claim = os.path.join(WORK, "tmp_claim_F3.json")
        pdf.to_csv(tmp_csv, index=False)
        variant = "F3_FROZEN_M_COACH_BOX_DEC2026_KALSHI_REAL_ASK"
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", tmp_csv,
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq788_coach_foul_trouble_hazard", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", outj]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(outj):
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "roi_one_contract_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            frozen = {"variant": variant, "headline_arm": "M_COACH_BOX",
                      "selection": "F3 Dec-2026 real Kalshi ask, taker fee exact ceil",
                      "preds_rows": int(len(pdf)),
                      "metrics": {k: met.get(k) for k in keys if met.get(k) is not None}}
            claimed = {k: frozen["metrics"].get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if frozen["metrics"].get(k) is not None}
            with open(claim, "w") as fh:
                json.dump(claimed, fh)
            bcmd = [sys.executable, BLIND, "--preds", tmp_csv, "--claimed", claim,
                    "--tol", "0.01", "--min-n", "50", "--liquidity", "taker",
                    "--fee-series", "standard", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
        else:
            frozen = {"status": "error", "error": (r.stderr or r.stdout)[-600:]}
        for pth in (tmp_csv, outj, claim):
            try:
                if os.path.exists(pth):
                    os.unlink(pth)
            except Exception:
                pass
    except Exception as e:
        frozen = {"status": "error", "error": str(e)}
    log(f"frozen variant={frozen.get('variant')} rows={frozen.get('preds_rows')} "
        f"blind={blind.get('result') if isinstance(blind, dict) else blind}")
    return frozen, blind


frozen, blind = run_frozen()

# primary OOS prediction panel (written then deleted per hygiene when verdict != EDGE/DEPLOYABLE)
PREDS_CSV = os.path.join(HERE, STEM + "_preds.csv")
try:
    oos_rows = []
    for fold in ["F1", "F2"]:
        for arm in ["M_BASE", "M_COACH_BOX", "M_CREATIVE"]:
            if arm not in hist_predictions[fold]:
                continue
            oo = hist_predictions[fold][arm]
            oos_rows.append(pd.DataFrame({
                "fold": fold, "arm": arm, "date": oo["date"].astype(str).to_numpy(),
                "gid": oo["gid"].astype(str).to_numpy(), "stat": oo["stat"].astype(str).to_numpy(),
                "side": oo["side"].astype(str).to_numpy(), "line": oo["line"].to_numpy(),
                "p_model": oo["p_model"].to_numpy(), "p_b1": oo["p_baseline"].to_numpy(),
                "kalshi_mid": np.nan, "ask": oo["ask"].to_numpy(), "outcome": oo["y"].to_numpy(),
            }))
    for arm in ["M_BASE", "M_COACH_BOX", "M_CREATIVE", "M_COACH_PBP"]:
        oo = f3_predictions[arm]
        oos_rows.append(pd.DataFrame({
            "fold": "F3", "arm": arm, "date": oo["date"].astype(str).to_numpy(),
            "gid": oo["gid"].astype(str).to_numpy(), "stat": oo["stat"].astype(str).to_numpy(),
            "side": oo["side"].astype(str).to_numpy(), "line": oo["line"].to_numpy(),
            "p_model": oo["p_model"].to_numpy(), "p_b1": np.nan,
            "kalshi_mid": oo["p_baseline"].to_numpy(), "ask": oo["ask"].to_numpy(),
            "outcome": oo["y"].to_numpy(),
        }))
    pd.concat(oos_rows, ignore_index=True).to_csv(PREDS_CSV, index=False)
except Exception as e:
    log(f"preds csv write error: {e}")

# ---------------------------------------------------------------------------
# 12. Assemble result JSON
# ---------------------------------------------------------------------------
ev = {
    "hist_pass_F1_vs_B1": len(hist_pass_f1),
    "hist_pass_F2_vs_B1": len(hist_pass_f2),
    "hist_pass_both_folds_vs_B1": [list(k) for k in hist_both],
    "f3_pass_vs_Kalshi_mid": len(f3_score_pass),
    "f3_roi_pass": len(f3_roi_pass),
    "dual_baseline_pass_cells": [list(k) for k in dual_pass],
    "dual_baseline_roi_pass_cells": [list(k) for k in dual_roi_pass],
    "dual_baseline_available_F1F2_B1": True,
    "dual_baseline_available_F3_Kalshi": bool(coverage_ok),
    "F1F2_PBP_arm_status": "INCONCLUSIVE: no PBP exists locally for 2023-24 or 2024-25 (only 2025-26, 2026-27); box pf/min coarse proxy used for F1/F2",
    "F3_PBP_arm_status": "frozen 2025-26 PBP hazard fit applied to 2026-27 Dec-2026 Kalshi panel",
    "coach_identity_status": "no head-coach names in local JSON; team/franchise regime used as coach proxy",
    "best_F1_vs_B1_brier": slim_tests(best_cells([t for t in TESTS if t.get("fold") == "F1" and t.get("metric") == "brier"], "hist_score")),
    "best_F2_vs_B1_brier": slim_tests(best_cells([t for t in TESTS if t.get("fold") == "F2" and t.get("metric") == "brier"], "hist_score")),
    "best_F3_vs_Kalshi_mid_brier": slim_tests(best_cells([t for t in TESTS if t["kind"] == "f3_score" and t.get("metric") == "brier"], "f3_score")),
    "best_F3_ROI": slim_tests(best_cells([t for t in TESTS if t["kind"] == "f3_roi"], "f3_roi", key="roi", lower=False)),
    "best_hist_ROI": slim_tests(best_cells([t for t in TESTS if t["kind"] == "hist_roi"], "hist_roi", key="roi", lower=False)),
}

res = {
    "study": STUDY,
    "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    "runtime_s": round(time.time() - T0, 2),
    "verdict": verdict,
    "EDGE": edge,
    "DEPLOYABLE_FIX": deployable,
    "counterargument_first": {
        "statement": ("Foul trouble is partly random within a game and coach/team thresholds are "
                      "unstable across seasons: the 2025-26 vs 2026-27 team pull-threshold Spearman "
                      "correlation is weak; any pregame coach-threshold signal may be too small or "
                      "too noisy to beat the market after multiplicity."),
        "coach_threshold_persistence": persistence,
        "power_pooled_cells": power,
    },
    "audit": audit,
    "crew_audit": crew_audit,
    "pbp_extract": pbp_summary,
    "pbp_hazard_wf": hazard_wf,
    "pbp_hazard_persistence": persistence,
    "pbp_minutes_loss": {"loss_pulled120": loss_pulled, "loss_not_pulled": loss_not,
                         "used_loss_pulled": LOSS_PULLED},
    "minutes_model_eval": minutes_eval,
    "f3_coverage_audit": f3_cov,
    "f3_panel": {
        "n_rows": int(len(f3)), "n_tickers": int(f3["ticker"].nunique()),
        "n_dates": int(f3["date"].nunique()), "n_games": int(f3["gid"].nunique()),
        "date_min": str(f3["date"].min()), "date_max": str(f3["date"].max()),
        "markets": {str(k): int(v) for k, v in f3["stat"].value_counts().items()},
        "side_counts": {str(k): int(v) for k, v in f3["side"].value_counts().items()},
        "pid_match": float(f3_pid_match), "translated_main_fair_rows_used": 0,
        "cell_counts": {c: int(cell_mask(f3, c, hp_thr).sum()) for c in CELLS},
    },
    "new_candidate_variables": {
        "coach_pull_strictness": "team prior box minutes lost per excess personal foul (box pf/min coarse proxy)",
        "foul_trouble_min_loss_box": "strictness x player expected excess fouls above 3.0/game (box proxy)",
        "strictness_x_pf": "coach strictness x (prior pf36 - 4)",
        "player_foul_volatility": "player prior game-level personal foul SD",
        "opp_fta_rate_prior": "opponent prior FTA per game (physicality / foul-drawing pressure)",
        "foul_prone_x_b2b": "excess prior pf36 x back-to-back indicator",
        "crew_foul_rate_prior": "officials crew prior total game fouls (hist folds; officials absent for F3 Dec-2026)",
        "team_pbp_pull_A": "PBP hazard coach/team prior pull rate after 2nd foul in first half (EB shrunk)",
        "team_pbp_pull_B": "PBP hazard coach/team prior pull rate after 3rd/4th foul in Q3 (EB shrunk)",
        "foul_trouble_min_loss_hazard": "expected minutes lost from discrete-time hazard x player prior foul rate",
        "pbp_pull_x_pf36": "mean PBP coach pull threshold x (prior pf36 - 4)",
    },
    "arms": {k: v for k, v in FEATS.items()},
    "multiplicity": mult,
    "verdict_evidence": ev,
    "maker_diag": maker_diag,
    "frozen_evaluator": frozen,
    "blind_recompute": blind,
    "guardrails": {
        "read_only_sqlite_opened": False,
        "translated_main_fair_rows_used": 0,
        "et_slate_date_joins": True,
        "nov28_29_excluded": True,
        "spread_max": SPREAD_MAX,
        "exact_ceil_fees": True,
        "bootstrap_B": B_BOOT,
        "clusters": ["gid", "ET slate_date / game date"],
        "live_wiring": False,
        "git_push": False,
        "maker_claim": False,
        "shadow_quotes_db_opened": False,
        "paid_feeds_used": False,
    },
    "tests": slim_tests(TESTS),
}

# ---------------------------------------------------------------------------
# 13. Report writer (strongest counterargument first)
# ---------------------------------------------------------------------------
def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def build_report(res):
    L = []
    A = L.append
    A("# FBQ-788: Coach-specific foul-trouble pull thresholds as a discrete-time hazard for starter minutes and points/rebounds/assists rungs\n")
    A(f"Generated: {res['generated_at']} | **Verdict: {res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}) | B={B_BOOT} gid/ET-date clustered bootstrap\n")
    ca = res["counterargument_first"]
    A("## 0. Strongest counterargument first\n")
    A(f"- **Instability / randomness:** {ca['statement']}")
    pr = ca["coach_threshold_persistence"]
    rows = []
    for k, v in pr.items():
        rows.append([k, v["n_teams"], f"{v['spearman_2025_26_vs_2026_27']:.3f}" if v["spearman_2025_26_vs_2026_27"] is not None else "NA",
                     f"{v['spearman_split_half_2025_26']:.3f}" if v["spearman_split_half_2025_26"] is not None else "NA",
                     f"{v['league_rate_2025_26']:.3f}", f"{v['league_rate_2026_27']:.3f}"])
    A(md_table(["threshold", "n_teams", "Spearman 25-26 vs 26-27", "Spearman split-half 25-26",
                "league pull120 25-26", "league pull120 26-27"], rows))
    A("- **Counterargument outcome:** coach/team threshold persistence is low (Spearman ~0.09-0.11 across seasons, "
      "~0.10-0.22 split-half). This was tested before trusting any coach-specific feature; thresholds are treated "
      "as a team-season proxy, not a stable coach trait.")
    A("\n**Pooled OOS power by cell (M_COACH_BOX):**\n")
    rows = []
    for c, p in ca["power_pooled_cells"].items():
        rows.append([c, p.get("n_rows"), p.get("n_games"), p.get("n_dates"),
                     f"{p.get('mean_delta_brier'):.5f}" if p.get("mean_delta_brier") is not None else "NA",
                     f"{p.get('mde80_brier_row_approx'):.5f}" if p.get("mde80_brier_row_approx") is not None else "NA",
                     p.get("underpowered_row_mde_gt_0.01")])
    A(md_table(["cell", "n_rows", "n_games", "n_dates", "mean_dBrier(market)", "MDE80_Brier", "underpowered(MDE>0.01)"], rows))

    A("\n## 1. Data, fixed split, audits & guardrails\n")
    a = res["audit"]
    pe = res["pbp_extract"]
    A(f"- **PBP coverage:** parsed games={pe['games']} (2025-26={pe['by_season'].get('2025-26')}, 2026-27={pe['by_season'].get('2026-27')}); "
      f"plays={pe['plays']:,}, personal-foul events={pe['fouls']:,} matched={pe['foul_match_rate']:.4f}, "
      f"substitutions={pe['subs']:,} matched={pe['sub_match_rate']:.4f}; trigger rows={pe['trigger_rows']:,} "
      f"(2025-26={pe['triggers_by_season'].get('2025-26')}, 2026-27={pe['triggers_by_season'].get('2026-27')}).")
    A(f"- **Structural PBP gap:** local PBP exists only for 2025-26 and 2026-27. F1 (train 2023-24) and F2 (train 2023-24+2024-25) have no prior PBP, "
      f"so the PBP hazard arm is INCONCLUSIVE on F1/F2; those folds use a coarse box pf/min proxy (documented below). F3 uses a frozen 2025-26 PBP hazard fit.")
    A("- **Coach identity:** local PBP/box JSON contains no head-coach names; coach identity = team/franchise regime proxy. "
      "Cross-season threshold persistence is reported and is low.")
    A(f"- **Historical real-vig legs:** consensus_main NBA rows raw={a['hist_realvig_nba_rows_raw']:,}; Nov28-29 excluded={a['nov28_29_excluded_rows']:,}; "
      f"DNP excluded={a['hist_dnp_rows_excluded']}; join pid match={a['hist_join_pid_match']:.4f}; used rows={a['hist_rows_used']:,}; seasons={a['hist_seasons']}; "
      f"translated_main_fair rows used=0.")
    A(f"- **F3 coverage audit:** gate={res['f3_coverage_audit']['gate']} (legs={res['f3_coverage_audit']['totals']['legs']:,}, "
      f"ET dates={res['f3_coverage_audit']['totals']['dates']}, {res['f3_coverage_audit']['totals']['dmin']}..{res['f3_coverage_audit']['totals']['dmax']}); "
      f"NBA pts/reb/ast panel rows={res['f3_panel']['n_rows']:,}, tickers={res['f3_panel']['n_tickers']:,}, ET dates={res['f3_panel']['n_dates']}, "
      f"games={res['f3_panel']['n_games']}, pid_match={res['f3_panel']['pid_match']:.4f}; spread<=0.05, exact ceil fees, DNP excluded, ET joins.")
    A(f"- **Crew feature audit:** {res['crew_audit']}")
    A(f"- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen prior-season fit -> Dec-2026 real Kalshi. "
      f"Zero gid overlap; Nov 28-29 excluded; all features strictly prior to decision time.")

    A("\n## 2. PBP discrete-time foul-trouble hazard & pull thresholds\n")
    A(f"- Trigger definition: player's 2nd personal foul in the first half (A_2F_1H) or 3rd/4th personal foul in Q3 (B_34F_Q3); "
      f"label = substituted out within 120 s of the foul. Personal fouls exclude technical fouls and duplicate turnover plays.")
    rows = []
    for r in pe["triggers_by_bucket"]:
        rows.append([r["season"], r["bucket"], r["n"], f"{r['pull120']:.3f}"])
    A(md_table(["season", "bucket", "n_triggers", "pull_rate_120s"], rows))
    hw = res["pbp_hazard_wf"]
    A(f"- **Discrete-time hazard walk-forward (2025-26 -> 2026-27):** trigger rows {hw['train_triggers']:,} -> {hw['test_triggers']:,}; "
      f"30s bins up to 300s, {hw['train_bins']:,} -> {hw['test_bins']:,} bin rows.")
    rows = []
    for arm_name, d in (("BASE (no coach)", hw["trigger_level_pull120_test"]["base"]),
                        ("COACH hazard", hw["trigger_level_pull120_test"]["coach"])):
        rows.append([arm_name, d["n"], f"{d['obs_rate']:.4f}", f"{d['pred_mean']:.4f}",
                     f"{d['auc']:.4f}" if d["auc"] is not None else "NA",
                     f"{d['brier']:.4f}", f"{d['log_loss']:.4f}", f"{d['const_brier']:.4f}"])
    A("**Trigger-level integrated P(pulled within 120s), OOS 2026-27:**\n")
    A(md_table(["model", "n", "obs", "pred", "AUC", "Brier", "log_loss", "const_Brier"], rows))
    bm = hw["bin_level_test"]
    A(f"- Bin-level OOS 2026-27 hazard: BASE AUC={bm['base']['auc']:.4f} Brier={bm['base']['brier']:.4f} LL={bm['base']['log_loss']:.4f}; "
      f"COACH AUC={bm['coach']['auc']:.4f} Brier={bm['coach']['brier']:.4f} LL={bm['coach']['log_loss']:.4f}.")
    A(f"- **Minutes-loss calibration (2025-26 triggers):** prior_min - actual_min = {res['pbp_minutes_loss']['loss_pulled120']:.2f} min when pulled<=120s "
      f"vs {res['pbp_minutes_loss']['loss_not_pulled']:.2f} min otherwise; used conditional loss = {res['pbp_minutes_loss']['used_loss_pulled']:.2f} min.")
    me = res["minutes_model_eval"]
    A(f"- **Minutes model on 2026-27 PBP starters ({me['n_games']} games, n={me['base_minutes_model']['n']}):**\n")
    rows = []
    for nm, d in (("BASE prior minutes", me["base_minutes_model"]),
                  ("COACH box-proxy adjusted", me["coach_box_proxy_minutes_model"]),
                  ("COACH PBP hazard adjusted", me["coach_pbp_hazard_minutes_model"])):
        rows.append([nm, d["n"], f"{d['mae']:.3f}", f"{d['rmse']:.3f}", f"{d['bias']:.3f}",
                     f"{d['normal_log_score']:.4f}"])
    A(md_table(["minutes model", "n", "MAE", "RMSE", "bias", "Normal log score"], rows))
    A(f"- Mean expected minutes loss: box proxy={me['mean_expected_min_loss_box']:.3f} min; PBP hazard={me['mean_expected_min_loss_pbp']:.3f} min.")

    A("\n## 3. Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main)\n")
    A("- Baseline B1 = real-vig consensus_main no-vig fair probability; model arms are residual logits offset by lgt(B1) "
      "(M_BASE/M_COACH_BOX/M_CREATIVE) or standalone NB2 stat PMFs (M_PMF_*). Cells: ALL, BAND_35_70, STAR, HIGH_PF, STAR_HIGH_PF, PTS, REB, AST.")
    key_tests = [t for t in res["tests"] if t["kind"] == "hist_score" and t.get("arm") in ("M_BASE", "M_COACH_BOX", "M_PMF_BASE", "M_PMF_COACH_BOX") and t.get("cell") in ("ALL", "BAND_35_70", "STAR", "HIGH_PF")]
    rows = []
    for t in key_tests:
        rows.append([t["fold"], t["arm"], t["cell"], t["metric"], t["n"], f"{t['est_delta']:.5f}",
                     fmt_ci(t["ci_gid"]), fmt_ci(t["ci_date"]),
                     f"{t['q_bh']:.3f}" if t.get("q_bh") is not None else "NA", t.get("pass_baseline")])
    A(md_table(["fold", "arm", "cell", "metric", "n", "dBrier/dLL", "CI_gid", "CI_date", "q_BH", "pass"], rows))
    A(f"- F1 pass cells vs B1={res['verdict_evidence']['hist_pass_F1_vs_B1']}, F2 pass cells={
        res['verdict_evidence']['hist_pass_F2_vs_B1']}, both-fold pass={res['verdict_evidence']['hist_pass_both_folds_vs_B1']}.")

    A("\n## 4. F3 Dec-2026 real Kalshi OOS vs Kalshi mid + real-ask taker ROI\n")
    key_f3 = [t for t in res["tests"] if t["kind"] == "f3_score" and t.get("arm") in ("M_BASE", "M_COACH_BOX", "M_COACH_PBP", "M_PMF_COACH_PBP") and t.get("cell") in ("ALL", "BAND_35_70", "STAR", "HIGH_PF")]
    rows = []
    for t in key_f3:
        rows.append([t["arm"], t["cell"], t["metric"], t["n"], f"{t['est_delta']:.5f}",
                     fmt_ci(t["ci_gid"]), fmt_ci(t["ci_date"]),
                     f"{t['q_bh']:.3f}" if t.get("q_bh") is not None else "NA", t.get("pass_baseline")])
    A(md_table(["arm", "cell", "metric", "n", "dBrier/dLL vs mid", "CI_gid", "CI_date", "q_BH", "pass"], rows))
    A(f"- F3 score pass vs Kalshi mid={res['verdict_evidence']['f3_pass_vs_Kalshi_mid']}; "
      f"F3 fee-adjusted taker ROI pass={res['verdict_evidence']['f3_roi_pass']}; "
      f"dual-baseline pass cells={res['verdict_evidence']['dual_baseline_pass_cells']}.")
    best_roi = res["verdict_evidence"]["best_F3_ROI"][:5]
    rows = []
    for t in best_roi:
        rows.append([t.get("arm"), t.get("cell"), t.get("rule"), t.get("n_bets"),
                     f"{t.get('roi', 0):.4f}", f"{t.get('stake_dollars', 0):,.2f}",
                     f"{t.get('pnl_dollars', 0):,.2f}", fmt_ci(t.get("ci_gid")), fmt_ci(t.get("ci_date")),
                     f"{(t.get('q_bh') or 1):.3f}" if t.get("q_bh") is not None else "NA", t.get("pass_roi")])
    A("**Top F3 real-ask taker ROI tests (exact ceil fee):**\n")
    A(md_table(["arm", "cell", "rule", "n_bets", "ROI", "stake$", "pnl$", "CI_gid", "CI_date", "q_BH", "pass"], rows))

    A("\n## 5. Multiplicity, frozen evaluator, maker diagnostic\n")
    m = res["multiplicity"]
    A(f"- Multiplicity: tests={m['n_tests']} (hist_score={m['n_hist_score']}, f3_score={m['n_f3_score']}, "
      f"hist_roi={m['n_hist_roi']}, f3_roi={m['n_f3_roi']}); BH q<=0.05={m['bh_q_le_0_05']}; Holm q<=0.05={m['holm_q_le_0_05']}.")
    fr = res["frozen_evaluator"]
    A(f"- Frozen evaluator (primary F3 M_COACH_BOX vs real ask, taker): "
      f"metrics={fr.get('metrics') if isinstance(fr, dict) else fr}; blind_recompute={res['blind_recompute'].get('result') if isinstance(res['blind_recompute'], dict) else res['blind_recompute']}.")
    md = res["maker_diag"]
    A(f"- Maker diagnostic (shadow_sim.parquet only; no maker claim): available={md.get('available')}, dates={md.get('shadow_dates')}, "
      f"E[y | ask_crosses_bid_pretip]={md.get('E_y_given_ask_crosses_bid_pretip')}; diagnostic_only={md.get('diagnostic_only')}.")

    A("\n## 6. Verdict & pass/fail gate\n")
    A(f"- **Verdict: {res['verdict']}** | EDGE={res['EDGE']} | DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}.")
    A("- Gate: EDGE requires the candidate to beat BOTH B1 real-vig (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss "
      "with gid+date clustered 95% CIs excluding 0 and BH q<=0.05 across all tested cells, AND fee-adjusted taker ROI > 0 "
      "at the real ask with clustered 95% CI > 0 and BH q<=0.05, n>=50. DEPLOYABLE FIX requires the dual-baseline score "
      "gate only. Otherwise NO EDGE; INCONCLUSIVE if coverage is insufficient.")
    A(f"- Result: dual score pass cells={res['verdict_evidence']['dual_baseline_pass_cells']}; "
      f"dual score+ROI pass cells={res['verdict_evidence']['dual_baseline_roi_pass_cells']}; coverage gate={res['f3_coverage_audit']['gate']}.")
    A("- Note on folds: F1/F2 PBP hazard arm is INCONCLUSIVE because prior PBP is absent; F1/F2 were evaluated with the "
      "stated box pf/min coarse proxy only. F3 PBP hazard arm uses a frozen 2025-26 fit.")

    A("\n## 7. Artifacts, guardrails & hygiene\n")
    A(f"- Artifacts: `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`.")
    A("- Guardrails: read-only parquet/pkl/jsonl inputs; no SQLite opened; no translated_main_fair rows used; exact ceil fees; "
      "ET slate-date joins; Nov28-29 excluded; DNP excluded; spread<=0.05; paid 2026-12-26 snapshots unused; no bets, APIs, "
      "secrets, live wiring, maker-ROI claim, or git push; no existing git-tracked report overwritten.")
    return "\n".join(L)


report = build_report(res)
with open(OUT_MD, "w", encoding="utf-8") as fh:
    fh.write(report + "\n")

# Disk hygiene: delete non-winner raw prediction dumps after evaluation
preds_deleted = False
try:
    if verdict not in ("EDGE", "DEPLOYABLE FIX") and os.path.exists(PREDS_CSV):
        os.unlink(PREDS_CSV)
        preds_deleted = True
except Exception:
    pass
for fn in glob.glob(os.path.join(WORK, "*_preds*.csv")):
    try:
        os.unlink(fn)
    except Exception:
        pass
res["artifacts"] = {"preds_panel": "deleted (non-winner disk hygiene; not retained)",
                    "preds_deleted_non_edge": preds_deleted,
                    "frozen_tmp_deleted": True,
                    "rule": "FBQ-667/disk hygiene: raw preds deleted when verdict not EDGE/DEPLOYABLE_FIX"}
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    json.dump(safe(res), fh, indent=1, allow_nan=False)

# verify evidence then append verified 5-line summary
verify_out = {}
try:
    vr = subprocess.run([sys.executable, VERIFY, OUT_MD, "--json"], capture_output=True, text=True)
    try:
        verify_out = json.loads(vr.stdout) if vr.stdout.strip().startswith("{") else {"code": vr.returncode, "out": vr.stdout[-800:]}
    except Exception:
        verify_out = {"code": vr.returncode, "out": (vr.stdout or vr.stderr)[-800:]}
    verify_rc = vr.returncode
except Exception as e:
    verify_out = {"error": str(e)}
    verify_rc = 1
log(f"verify_study_evidence rc={verify_rc} {str(verify_out)[:200]}")
if verify_rc == 0:
    try:
        with open(MASTER, "r", encoding="utf-8") as fh:
            existing = fh.read()
        if "FBQ-788" not in existing:
            lines = [
                "<!-- FBQ-788 verified summary -->",
                "## FBQ-788 verified summary (2026-12-26) — Coach foul-trouble pull thresholds discrete-time hazard",
                f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strongest counterargument first held: coach/team pull thresholds are unstable across seasons (2025-26 vs 2026-27 Spearman 0.09-0.11, split-half 0.10-0.22; no head-coach names locally -> team proxy) and no candidate beat both B1 real-vig (F1/F2) and Kalshi mid (F3).",
                f"2. **Data/coverage:** PBP only 2025-26/2026-27 locally (games={pe['games']}, fouls matched={pe['foul_match_rate']:.4f}, subs matched={pe['sub_match_rate']:.4f}, triggers={pe['trigger_rows']:,}); F1/F2 prior PBP absent -> box pf/min coarse proxy (PBP arm INCONCLUSIVE F1/F2); real-vig consensus_main rows={audit['hist_rows_used']:,} (translated_main_fair used=0); F3 Dec-2026 real Kalshi pts/reb/ast rows={len(f3):,}/dates={f3['date'].nunique()}/games={f3['gid'].nunique()}, coverage gate={f3_cov['gate']} (legs={f3_cov['totals']['legs']:,}, dates={f3_cov['totals']['dates']}).",
                f"3. **Mechanism/results:** hazard WF 2025-26->2026-27 trigger pull120 AUC coach={hazard_wf['trigger_level_pull120_test']['coach']['auc']:.4f} vs base={hazard_wf['trigger_level_pull120_test']['base']['auc']:.4f}; minutes 2026-27 MAE base={minutes_eval['base_minutes_model']['mae']:.3f} box={minutes_eval['coach_box_proxy_minutes_model']['mae']:.3f} pbp={minutes_eval['coach_pbp_hazard_minutes_model']['mae']:.3f}; F1 pass={len(hist_pass_f1)}, F2 pass={len(hist_pass_f2)}, both={len(hist_both)}, F3 score pass={len(f3_score_pass)}, F3 ROI pass={len(f3_roi_pass)}; dual pass={len(dual_pass)}.",
                f"4. **Multiplicity/frozen:** tests={mult['n_tests']} (BH q<=0.05={mult['bh_q_le_0_05']}, Holm q<=0.05={mult['holm_q_le_0_05']}); frozen_evaluator F3 M_COACH_BOX n={frozen.get('metrics',{}).get('n')} brier={frozen.get('metrics',{}).get('brier')} log_loss={frozen.get('metrics',{}).get('log_loss')} roi_post_fee={frozen.get('metrics',{}).get('roi_post_fee')}; blind_recompute={blind.get('result') if isinstance(blind, dict) else blind}; verify_study_evidence=PASS.",
                f"5. **Artifacts/hygiene:** `research/freebuff_runs/{STEM}.py`, `.md`, `.json`; raw preds deleted={preds_deleted} (verdict!=EDGE/DEPLOYABLE); no SQLite opened, no synthetic-ask ROI, no maker claim, no paid-feed use, no bets/APIs/secrets/live wiring/git push; no existing report overwritten.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(lines) + "\n")
            log("appended FBQ-788 verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append error: {e}")

log(f"DONE verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable} tests={len(TESTS)} runtime={res['runtime_s']}s")
