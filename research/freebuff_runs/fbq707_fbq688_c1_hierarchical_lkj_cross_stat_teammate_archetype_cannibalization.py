#!/usr/bin/env python3
"""FBQ-707: FBQ-688 Child #1 - Hierarchical LKJ(eta=3) cross-stat covariance and
role-conditional teammate usage/rebound cannibalization.

Research only. Read-only derived inputs; no SQLite writes; no bets; no trading
APIs; no credential reads; no git actions. All new files under
research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import resource
import subprocess
import sys
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
STEM = "fbq707_fbq688_c1_hierarchical_lkj_cross_stat_teammate_archetype_cannibalization"
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
OUT_PREDS = HERE / (STEM + "_preds.csv")
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
F658_PATH = HERE / "fbq658_fbq631_c1_same_team_star1_star2_usage_cannibalization_opposite_pairs.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
BASE_PATH = HERE / "fs_nba_base.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq707_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq707_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq707_tmp_claim.json"

ET = ZoneInfo("America/New_York")
STUDY = "FBQ-707_LKJ_CROSS_STAT_TEAMMATE_ARCHETYPE"
SEED = 7072026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
STATS6 = ["pts", "reb", "ast", "tpm", "stl", "blk"]
STATS4 = ["pts", "reb", "ast", "tpm"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
BASE_MARKET = {"player_points": "pts", "player_rebounds": "reb",
               "player_assists": "ast", "player_threes": "tpm"}
FLOOR = {"pts": 2.0, "reb": 1.5, "ast": 1.5, "tpm": 0.8, "stl": 0.6, "blk": 0.6}
ALL_CELLS = ["Y1Y2", "Y1N2", "N1Y2", "N1N2"]
CELL_IDX = {c: i for i, c in enumerate(ALL_CELLS)}
CELL_LABEL = {"Y1Y2": "YY", "Y1N2": "YN", "N1Y2": "NY", "N1N2": "NN"}
AR_FEATS = [
    "abs_top_creator", "abs_top_rim", "abs_top_wing",
    "abs_usg_sum", "abs_ast_sum", "abs_reb_sum", "abs_blk_sum",
    "abs_creator_x_secondary", "abs_rim_x_nonbig", "abs_wing_x_secondary",
    "prior10_usg_share", "prior10_ast_share", "prior10_reb_share", "prior10_min",
]
CRE_SHARED = ["c_creator_overlap_x_abs", "c_rim_overlap_x_abs_nonbig"]
CRE_CANDIDATES = ["c_creator_overlap_x_abs", "c_rim_overlap_x_abs_nonbig",
                  "prior_arch_abs_shift"]
MARG_MODELS = ["LKJ_AR_ANCHOR", "LKJ_AR_CRE_ANCHOR"]
PAIR_MODELS = ["B1_GAUSS_PAIR", "LKJ_COV", "LKJ_AR_COPULA", "LKJ_AR_CRE_COPULA"]
WINNER_CANDIDATES = ["M_AR", "M_AR_CRE", "M_LKJ_COV"]
ETA = 3.0
RIDGE_LAM = 1.0

_T0 = time.time()


def log(msg: str) -> None:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[FBQ707 {time.time()-_T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("f550", F550_PATH)
F658 = load_mod("f658", F658_PATH)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, Path):
        return str(o)
    return o


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        return "-" if not math.isfinite(v) else f"{v:.{nd}f}"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def logistic(z):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(z, float), -30.0, 30.0)))


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def clip_prob(p):
    return np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)


def make_pd(R):
    R = np.asarray(R, float).copy()
    if R.ndim != 2 or R.shape[0] != R.shape[1]:
        return np.eye(6)
    R = np.where(np.isfinite(R), R, 0.0)
    R = 0.5 * (R + R.T)
    np.fill_diagonal(R, 1.0)
    try:
        vals, vecs = np.linalg.eigh(R)
        vals = np.clip(vals, 1e-4, None)
        R2 = vecs @ np.diag(vals) @ vecs.T
        d = np.sqrt(np.maximum(np.diag(R2), 1e-12))
        R2 = R2 / np.outer(d, d)
        np.fill_diagonal(R2, 1.0)
        return R2
    except Exception:
        return np.eye(R.shape[0])


def shrink_corr(n, R_sample, R_prior, eta=ETA):
    """LKJ(eta=3) shrinkage: n*S + eta*R_prior then renormalize to correlation."""
    n = float(max(n, 0.0))
    S = np.asarray(R_sample, float).copy() if R_sample is not None else None
    P = make_pd(R_prior)
    if S is None or S.shape != P.shape or not np.all(np.isfinite(S)):
        return P
    np.fill_diagonal(S, 1.0)
    W = n * S + eta * P
    d = np.sqrt(np.maximum(np.diag(W), 1e-12))
    R = W / np.outer(d, d)
    np.fill_diagonal(R, 1.0)
    return make_pd(R)


def safe_corr(M):
    M = np.asarray(M, float)
    if M.ndim != 2 or M.shape[1] < 2 or M.shape[0] < 8:
        return None
    ok = np.all(np.isfinite(M), axis=1)
    M = M[ok]
    if len(M) < 8:
        return None
    sd = M.std(axis=0)
    if np.any(sd < 1e-9):
        return None
    return np.corrcoef(M, rowvar=False)


class RidgeZ:
    def __init__(self, lam=RIDGE_LAM):
        self.lam = lam

    def fit(self, X, y):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
        X, y = X[ok], y[ok]
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        self.y_mean = float(np.mean(y))
        A = Xs.T @ Xs + self.lam * np.eye(Xs.shape[1])
        b = Xs.T @ (y - self.y_mean)
        self.w = np.linalg.solve(A, b)
        return self

    def predict(self, X):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        return self.y_mean + Xs @ self.w


def design(df, cols):
    return np.column_stack([pd.to_numeric(df[c], errors="coerce").to_numpy(float)
                            if c in df.columns else np.zeros(len(df))
                            for c in cols])


def assign_group(df):
    ast = pd.to_numeric(df.get("prior10_ast_share"), errors="coerce").fillna(0).to_numpy(float)
    blk36 = pd.to_numeric(df.get("prior10_blk_p36"), errors="coerce").fillna(0).to_numpy(float)
    reb = pd.to_numeric(df.get("prior10_reb_share"), errors="coerce").fillna(0).to_numpy(float)
    usg = pd.to_numeric(df.get("prior10_usg_share"), errors="coerce").fillna(0).to_numpy(float)
    is_big = pd.to_numeric(df.get("is_big"), errors="coerce").fillna(0).to_numpy(float)
    g = np.full(len(df), "other", dtype=object)
    g[(is_big < 0.5) & (usg >= 0.16)] = "wing"
    g[(blk36 >= 1.2) | (reb >= 0.18)] = "rim"
    g[ast >= 0.20] = "creator"
    return g

# __PART2__


def build_overlap_map(pbp):
    by_gt = {}
    for (gid, team, pid) in pbp.keys():
        by_gt.setdefault((gid, team), []).append(str(pid))
    ov_map = {}
    for (gid, team), pids in by_gt.items():
        pids = sorted(set(pids))
        n = len(pids)
        for a in range(n):
            ia = pbp[(gid, team, pids[a])]
            for b in range(a + 1, n):
                ov = F658._overlap_seconds(ia, pbp[(gid, team, pids[b])]) / 60.0
                if ov > 0:
                    ov_map[(gid, team, pids[a], pids[b])] = float(ov)
    return ov_map


def ov_get(ov_map, gid, team, p1, p2):
    if p1 == p2:
        return 0.0
    a, b = (p1, p2) if str(p1) < str(p2) else (p2, p1)
    return ov_map.get((str(gid), str(team), str(a), str(b)), 0.0)


def build_player_game_features():
    pg_all, tg_all, _raw = F550.load_combined_box()
    idx = F658.build_box_index(pg_all, tg_all)
    pbp = F658.parse_pbp_intervals(pg_all)
    pbp_keys = set((str(k[0]), str(k[1]), str(k[2])) for k in pbp.keys())
    ov_map = build_overlap_map(pbp)
    pbp_audit = {
        "n_intervals_keys": int(len(pbp)),
        "n_games": int(len({k[0] for k in pbp})),
        "n_overlap_pairs": int(len(ov_map)),
        "sample_gids": sorted({str(k[0]) for k in pbp})[:3],
    }
    log(f"PBP intervals={pbp_audit['n_intervals_keys']} games={pbp_audit['n_games']} "
        f"overlap_pairs={pbp_audit['n_overlap_pairs']}")

    play = idx["play"].copy()
    play["gid"] = play["gid"].astype(str)
    play["pid"] = play["pid"].astype(str)
    play["team"] = play["team"].astype(str)
    play["opp"] = play["opp"].astype(str)
    play["date_ord"] = pd.to_numeric(play["date_ord"], errors="coerce").astype(int)
    play["date_et"] = play["date_et"].astype(str).str[:10]
    play["season"] = play["season"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tpm", "stl", "blk", "oreb", "dreb", "fga",
              "fta", "tov", "starter", "tpa"]:
        play[c] = pd.to_numeric(play.get(c), errors="coerce").fillna(0.0)
    play["is_big"] = (play["posg"].astype(str) == "C").astype(float)
    play = play[(play["min"] > 0)].copy()
    ggt = play.groupby(["gid", "team"])
    play["reb_share"] = (play["reb"] / ggt["reb"].transform("sum").replace(0, np.nan)).fillna(0.0)
    play["oreb_share"] = (play["oreb"] / ggt["oreb"].transform("sum").replace(0, np.nan)).fillna(0.0)
    play["dreb_share"] = (play["dreb"] / ggt["dreb"].transform("sum").replace(0, np.nan)).fillna(0.0)
    play["blk_p36"] = play["blk"] / play["min"].clip(lower=1.0) * 36.0
    play["stl_p36"] = play["stl"] / play["min"].clip(lower=1.0) * 36.0
    play = play.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)

    g = play.groupby("pid", sort=False)
    roll_cols = ["min", "pts", "reb", "ast", "tpm", "stl", "blk", "usg_share",
                 "ast_share", "reb_share", "tpa_share", "fga_share", "starter",
                 "blk_p36", "stl_p36"]
    for c in roll_cols:
        play[f"prior10_{c}"] = g[c].transform(
            lambda s: s.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    for c in STATS6:
        play[f"prior10_sd_{c}"] = g[c].transform(
            lambda s: s.shift(1).rolling(10, min_periods=2).std(ddof=1))
    for c in STATS6:
        play[f"prior10_sd_{c}"] = pd.to_numeric(play[f"prior10_sd_{c}"], errors="coerce").fillna(FLOOR[c])
    play["prior_n"] = g.cumcount()

    ph_cols = ["prior10_ast_share", "prior10_usg_share", "prior10_reb_share",
               "prior10_blk_p36", "prior10_min"]
    ph = {}
    for pid, grp in play.groupby("pid", sort=False):
        grp = grp.sort_values(["date_ord", "gid"])
        dd = {"date": grp["date_ord"].to_numpy(float), "is_big": grp["is_big"].to_numpy(float)}
        for c in ph_cols:
            dd[c] = grp[c].to_numpy(float)
        ph[str(pid)] = dd

    def get_profile(pid, cur_date):
        h = ph.get(str(pid))
        if h is None:
            return None
        e = int(np.searchsorted(h["date"], cur_date, side="left"))
        if e < 1:
            return None
        i = e - 1
        if not np.isfinite(h["prior10_min"][i]) or h["prior10_min"][i] <= 0:
            return None
        return {"ast_share": float(h["prior10_ast_share"][i]),
                "usg": float(h["prior10_usg_share"][i]),
                "reb_share": float(h["prior10_reb_share"][i]),
                "blk_p36": float(h["prior10_blk_p36"][i]),
                "min": float(h["prior10_min"][i]),
                "is_big": float(h["is_big"][i])}

    roster, min_map = {}, {}
    for r in play[["gid", "team", "pid", "min"]].itertuples(index=False):
        roster.setdefault((str(r.gid), str(r.team)), []).append(str(r.pid))
        min_map[(str(r.gid), str(r.pid))] = float(r.min)
    own_prior_min = {}
    for r in play[["gid", "pid", "prior10_min"]].itertuples(index=False):
        own_prior_min[(str(r.gid), str(r.pid))] = float(r.prior10_min) if np.isfinite(r.prior10_min) else 0.0

    tg = idx["tg"].copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].astype(str)
    tg["opp"] = tg["opp"].astype(str)
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce").astype(int)
    tg["date_et"] = tg["date_et"].astype(str).str[:10]
    team_sched = {t: grp.sort_values(["date_ord", "gid"])
                  for t, grp in tg.groupby("team", sort=False)}

    tg_feat = {}
    pbp_for_cols = {}
    for team, sched in team_sched.items():
        gids = sched["gid"].astype(str).tolist()
        dates = sched["date_ord"].to_numpy(float)
        for i in range(len(gids)):
            gid = gids[i]
            cur_date = float(dates[i])
            j_end = int(np.searchsorted(dates, cur_date, side="left"))
            prior_gids = [gids[j] for j in range(max(0, j_end - 10), j_end)]
            if j_end >= 1:
                rest_days = max(1.0, cur_date - float(dates[j_end - 1]))
                b2b = 1.0 if rest_days <= 1.0 else 0.0
            else:
                rest_days, b2b = 7.0, 0.0
            counts, mins = {}, {}
            for pg_ in prior_gids:
                for pid in roster.get((pg_, team), []):
                    counts[pid] = counts.get(pid, 0) + 1
                    mins[pid] = mins.get(pid, 0.0) + min_map.get((pg_, pid), 0.0)
            rotation = []
            if len(prior_gids) >= MIN_PRIOR_GAMES:
                need = max(MIN_PRIOR_GAMES, int(math.ceil(0.6 * len(prior_gids))))
                for pid, c in counts.items():
                    if c >= need and mins[pid] / max(c, 1) >= 15.0:
                        rotation.append(pid)
            played_set = set(roster.get((gid, team), []))
            profs = {}
            for pid in rotation:
                pr = get_profile(pid, cur_date)
                if pr is not None:
                    profs[pid] = pr
            top_creator = top_rim = top_wing = None
            if profs:
                top_creator = max(profs, key=lambda p: profs[p]["ast_share"])
                top_rim = max(profs, key=lambda p: profs[p]["blk_p36"] + 10.0 * profs[p]["reb_share"])
                nb = [p for p in profs if profs[p]["is_big"] < 0.5]
                cand = nb if nb else list(profs)
                top_wing = max(cand, key=lambda p: profs[p]["usg"])
            missing = [p for p in profs if p not in played_set]
            flags = {
                "abs_top_creator": 1.0 if (top_creator is not None and top_creator in missing) else 0.0,
                "abs_top_rim": 1.0 if (top_rim is not None and top_rim in missing) else 0.0,
                "abs_top_wing": 1.0 if (top_wing is not None and top_wing in missing) else 0.0,
                "abs_usg_sum": float(sum(profs[p]["usg"] for p in missing)),
                "abs_ast_sum": float(sum(profs[p]["ast_share"] for p in missing)),
                "abs_reb_sum": float(sum(profs[p]["reb_share"] for p in missing)),
                "abs_blk_sum": float(sum(profs[p]["blk_p36"] for p in missing)),
                "n_rotation": int(len(profs)), "n_missing": int(len(missing)),
            }
            tg_feat[(gid, team)] = {**flags, "top_creator": top_creator, "top_rim": top_rim,
                                    "top_wing": top_wing, "rest_days": rest_days,
                                    "b2b": b2b, "prior_gids": prior_gids}
            for pid in played_set:
                pmin = max(own_prior_min.get((gid, pid), 0.0), 1.0)
                oc, orr = [], []
                for pg_ in prior_gids:
                    if top_creator is not None and (pg_, team, pid) in pbp_keys and (pg_, team, top_creator) in pbp_keys:
                        oc.append(ov_get(ov_map, pg_, team, pid, top_creator))
                    if top_rim is not None and (pg_, team, pid) in pbp_keys and (pg_, team, top_rim) in pbp_keys:
                        orr.append(ov_get(ov_map, pg_, team, pid, top_rim))
                pbp_for_cols[(gid, pid)] = {
                    "pbp_creator_frac": float(np.mean(oc) / pmin) if oc else 0.0,
                    "pbp_rim_frac": float(np.mean(orr) / pmin) if orr else 0.0,
                    "pbp_avail": 1.0 if (oc or orr) else 0.0,
                }
    log(f"Team-game archetype pass: team_games={len(tg_feat)} pbp_rows={len(pbp_for_cols)}")

    keys = list(zip(play["gid"].astype(str), play["team"].astype(str)))
    def _tg(col, default=0.0):
        return np.array([tg_feat.get(k, {}).get(col, default) for k in keys], dtype=float)
    for c in ["abs_top_creator", "abs_top_rim", "abs_top_wing", "abs_usg_sum",
              "abs_ast_sum", "abs_reb_sum", "abs_blk_sum", "rest_days", "b2b"]:
        play[c] = _tg(c, 0.0)
    play["n_rotation"] = _tg("n_rotation", 0.0)
    play["n_missing"] = _tg("n_missing", 0.0)
    play["is_top_creator"] = np.array([
        1.0 if tg_feat.get((str(g_), str(t_)), {}).get("top_creator") == str(p_) else 0.0
        for g_, t_, p_ in zip(play["gid"], play["team"], play["pid"])], dtype=float)
    play["is_top_rim"] = np.array([
        1.0 if tg_feat.get((str(g_), str(t_)), {}).get("top_rim") == str(p_) else 0.0
        for g_, t_, p_ in zip(play["gid"], play["team"], play["pid"])], dtype=float)
    play["is_top_wing"] = np.array([
        1.0 if tg_feat.get((str(g_), str(t_)), {}).get("top_wing") == str(p_) else 0.0
        for g_, t_, p_ in zip(play["gid"], play["team"], play["pid"])], dtype=float)
    pk = list(zip(play["gid"].astype(str), play["pid"].astype(str)))
    play["pbp_creator_frac"] = np.array([pbp_for_cols.get(k, {}).get("pbp_creator_frac", 0.0) for k in pk], dtype=float)
    play["pbp_rim_frac"] = np.array([pbp_for_cols.get(k, {}).get("pbp_rim_frac", 0.0) for k in pk], dtype=float)
    play["pbp_avail"] = np.array([pbp_for_cols.get(k, {}).get("pbp_avail", 0.0) for k in pk], dtype=float)

    shift_names = [f"prior_abs_shift_{s}" for s in STATS6]
    for c in shift_names:
        play[c] = 0.0
    play["min"] = play["min"].clip(lower=1.0)
    for s in STATS6:
        play[f"rate36_{s}"] = play[s] / play["min"] * 36.0
    for pid, grp in play.groupby("pid", sort=False):
        grp = grp.sort_values(["date_ord", "gid"])
        idxs = grp.index.to_numpy()
        arr = grp[["rate36_pts", "rate36_reb", "rate36_ast", "rate36_tpm", "rate36_stl",
                   "rate36_blk", "abs_top_creator", "abs_top_rim"]].to_numpy(float)
        q = {s: {0: deque(maxlen=20), 1: deque(maxlen=20)} for s in STATS6}
        vals = {s: np.zeros(len(grp)) for s in STATS6}
        for k in range(len(grp)):
            row = arr[k]
            rates = {"pts": row[0], "reb": row[1], "ast": row[2], "tpm": row[3],
                     "stl": row[4], "blk": row[5]}
            creat, rim = row[6], row[7]
            for s in STATS6:
                arch_flag = rim if s in ("reb", "blk") else creat
                d0, d1 = q[s][0], q[s][1]
                if arch_flag > 0.5 and len(d0) > 0 and len(d1) > 0:
                    mp = float(np.mean(d1))
                    vals[s][k] = float(np.clip((np.mean(d0) - mp) / max(mp, 1.0), -1.0, 1.0))
                q[s][int(arch_flag > 0.5)].append(rates[s])
        for s in STATS6:
            play.loc[idxs, f"prior_abs_shift_{s}"] = vals[s]

    pgfeat = play[(play["prior_n"] >= MIN_PRIOR_GAMES) & play["prior10_min"].notna()].copy()
    for s in STATS6:
        pgfeat[f"prior10_sd_{s}"] = pd.to_numeric(pgfeat[f"prior10_sd_{s}"], errors="coerce").fillna(FLOOR[s])
        pgfeat[f"r_{s}"] = pd.to_numeric(pgfeat[s], errors="coerce") - pd.to_numeric(pgfeat[f"prior10_{s}"], errors="coerce")
        pgfeat[f"z_{s}"] = pgfeat[f"r_{s}"] / np.maximum(pgfeat[f"prior10_sd_{s}"].to_numpy(float), FLOOR[s])
    pgfeat["secondary_creator"] = np.minimum(pgfeat["prior10_ast_share"].fillna(0.0) / 0.25, 1.5) * (1.0 - pgfeat["is_top_creator"])
    pgfeat["secondary_scorer"] = np.minimum(pgfeat["prior10_usg_share"].fillna(0.0) / 0.25, 1.5) * (1.0 - pgfeat["is_top_wing"])
    pgfeat["abs_creator_x_secondary"] = pgfeat["abs_top_creator"] * pgfeat["secondary_creator"]
    pgfeat["abs_rim_x_nonbig"] = pgfeat["abs_top_rim"] * (1.0 - pgfeat["is_big"]) * np.minimum(pgfeat["prior10_reb_share"].fillna(0.0) / 0.15, 2.0)
    pgfeat["abs_wing_x_secondary"] = pgfeat["abs_top_wing"] * pgfeat["secondary_scorer"]
    pgfeat["c_creator_overlap_x_abs"] = pgfeat["pbp_creator_frac"] * pgfeat["abs_top_creator"]
    pgfeat["c_rim_overlap_x_abs_nonbig"] = pgfeat["pbp_rim_frac"] * pgfeat["abs_top_rim"] * (1.0 - pgfeat["is_big"])
    pgfeat["arch_group"] = assign_group(pgfeat)
    pgfeat = pgfeat[~pgfeat["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    audit = {
        "pbp": pbp_audit,
        "pgfeat_rows": int(len(pgfeat)),
        "pgfeat_seasons": pgfeat["season"].value_counts().sort_index().to_dict(),
        "pgfeat_pbp_avail": float(pgfeat["pbp_avail"].mean()) if len(pgfeat) else 0.0,
        "pgfeat_abs_top_creator_rate": float(pgfeat["abs_top_creator"].mean()) if len(pgfeat) else 0.0,
        "pgfeat_abs_top_rim_rate": float(pgfeat["abs_top_rim"].mean()) if len(pgfeat) else 0.0,
        "pgfeat_abs_top_wing_rate": float(pgfeat["abs_top_wing"].mean()) if len(pgfeat) else 0.0,
        "pgfeat_arch_groups": pgfeat["arch_group"].value_counts().to_dict() if len(pgfeat) else {},
        "pbp_avail_by_season": pgfeat.groupby("season")["pbp_avail"].mean().to_dict() if len(pgfeat) else {},
    }
    log(f"pgfeat rows={len(pgfeat)} seasons={audit['pgfeat_seasons']} "
        f"pbp_avail={audit['pgfeat_pbp_avail']:.3f} abs_creator={audit['pgfeat_abs_top_creator_rate']:.3f}")
    return {"idx": idx, "pgfeat": pgfeat, "play": play, "tg": tg,
            "tg_feat": tg_feat, "pbp": pbp, "pbp_keys": pbp_keys, "ov_map": ov_map,
            "audit": audit}

# __PART3__


FEAT_COLS = [
    "gid", "pid", "season", "date_et", "date_ord", "team", "opp", "posg", "is_big",
    "prior_n", "arch_group",
] + [f"prior10_{c}" for c in ["min", "pts", "reb", "ast", "tpm", "stl", "blk",
                              "usg_share", "ast_share", "reb_share", "tpa_share",
                              "fga_share", "starter", "blk_p36", "stl_p36"]] \
  + [f"prior10_sd_{s}" for s in STATS6] \
  + ["abs_top_creator", "abs_top_rim", "abs_top_wing", "abs_usg_sum", "abs_ast_sum",
     "abs_reb_sum", "abs_blk_sum", "rest_days", "b2b", "n_rotation", "n_missing",
     "is_top_creator", "is_top_rim", "is_top_wing", "secondary_creator",
     "secondary_scorer", "abs_creator_x_secondary", "abs_rim_x_nonbig",
     "abs_wing_x_secondary", "pbp_creator_frac", "pbp_rim_frac", "pbp_avail",
     "c_creator_overlap_x_abs", "c_rim_overlap_x_abs_nonbig"] \
  + [f"prior_abs_shift_{s}" for s in STATS6]


def _make_pairs(marg):
    if len(marg) == 0:
        return pd.DataFrame()
    marg = marg.loc[:, ~marg.columns.duplicated()].copy()
    marg["gid"] = marg["gid"].astype(str)
    marg["pid"] = marg["pid"].astype(str)
    shared = marg.drop_duplicates(["gid", "pid"]).set_index(["gid", "pid"])
    shared_cols = [c for c in FEAT_COLS + ["player", "date"] if c in shared.columns and
                   c not in ("gid", "pid", "stat")]
    shared_f = shared[shared_cols].reset_index()
    leg_extra = [c for c in ["yes_ask", "no_ask", "yes_bid", "no_bid", "spread_yes", "spread_no"]
                 if c in marg.columns]
    legs = {}
    for st in STATS4:
        sub = marg[marg["stat"].astype(str) == st].drop_duplicates(["gid", "pid"]).copy()
        keep = ["gid", "pid", "y", "p_market", "line", "actual"] + leg_extra
        sub = sub[keep].set_index(["gid", "pid"])
        sub = sub.rename(columns={c: f"{c}_{st}" for c in keep if c not in ("gid", "pid")})
        legs[st] = sub
    wide = legs[STATS4[0]]
    for st in STATS4[1:]:
        wide = wide.join(legs[st], how="outer")
    parts = []
    for i in range(len(STATS4)):
        for j in range(i + 1, len(STATS4)):
            s1, s2 = STATS4[i], STATS4[j]
            c1, c2 = f"p_market_{s1}", f"p_market_{s2}"
            if c1 not in wide.columns or c2 not in wide.columns:
                continue
            sub = wide[wide[c1].notna() & wide[c2].notna()].reset_index()
            if len(sub) == 0:
                continue
            y1 = sub[f"y_{s1}"].astype(int).to_numpy()
            y2 = sub[f"y_{s2}"].astype(int).to_numpy()
            oc = F658.obs_code_from_y(y1, y2)
            out = pd.DataFrame({
                "gid": sub["gid"].astype(str), "pid": sub["pid"].astype(str),
                "stat1": s1, "stat2": s2, "pair": f"{s1}_{s2}",
                "line1": sub[f"line_{s1}"].astype(float), "line2": sub[f"line_{s2}"].astype(float),
                "actual1": sub[f"actual_{s1}"].astype(float), "actual2": sub[f"actual_{s2}"].astype(float),
                "y1": y1, "y2": y2, "obs_code": oc.astype(int),
                "p1": sub[c1].astype(float), "p2": sub[c2].astype(float),
            })
            for tag, st in (("1", s1), ("2", s2)):
                for col in leg_extra:
                    k = f"{col}_{st}"
                    if k in sub.columns:
                        out[f"{col}{tag}"] = sub[k].astype(float).to_numpy()
            out = out.merge(shared_f, on=["gid", "pid"], how="left")
            for tag, st in (("1", s1), ("2", s2)):
                out[f"creative_arch_shift{tag}"] = out[f"prior_abs_shift_{st}"].to_numpy(float)
            parts.append(out)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def load_hist_panels(data):
    pgfeat = data["pgfeat"]
    con = duckdb.connect()
    legs = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(season AS VARCHAR) season,
               CAST(date AS VARCHAR) date, lower(trim(entity)) player_key,
               CAST(line AS DOUBLE) line, upper(CAST(side AS VARCHAR)) side,
               CAST(fair AS DOUBLE) fair, CAST(ask AS DOUBLE) ask,
               CAST(alt_dist AS DOUBLE) alt_dist, price_source, market
        FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NBA' AND market IN ('pts','reb','ast','tpm')
    """).fetchdf()
    audit_legs = {}
    for mk in STATS4:
        sub = legs[legs["market"] == mk]
        trans = sub[sub["price_source"] == "translated_main_fair"]
        cm = sub[(sub["price_source"] == "consensus_main") & (sub["side"] == "YES") &
                 (sub["alt_dist"] == 0)].copy()
        audit_legs[mk] = {
            "nba_rows": int(len(sub)),
            "translated_main_fair_rows_audited": int(len(trans)),
            "translated_fair_eq_ask_rate": float(np.isclose(trans["fair"], trans["ask"]).mean()) if len(trans) else 0.0,
            "consensus_main_yes_main_rows": int(len(cm)),
            "consensus_fair_eq_ask_rate": float(np.isclose(cm["fair"], cm["ask"]).mean()) if len(cm) else 0.0,
            "translated_rows_used": 0, "alt_dist_nonzero_used": 0,
        }

    base_all = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
               CAST(season AS VARCHAR) season, CAST(date_et AS VARCHAR) date_et,
               market, player, team, opp, CAST(line AS DOUBLE) line,
               CAST(actual AS DOUBLE) actual, CAST(min_actual AS DOUBLE) min_actual
        FROM read_parquet('{BASE_PATH}')
        WHERE market IN ('player_points','player_rebounds','player_assists','player_threes')
          AND season IN ('2023-24','2024-25','2025-26')
    """).fetchdf()
    base_all["team"] = base_all["team"].map(F550.norm_team)
    base_all["opp"] = base_all["opp"].map(F550.norm_team)
    base_all["player_key"] = base_all["player"].astype(str).str.lower().str.strip()
    base_all["date_et"] = base_all["date_et"].astype(str).str[:10]
    base_all = base_all[~base_all["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    base_all = base_all[pd.to_numeric(base_all["min_actual"], errors="coerce") > 0].copy()
    base_all["line"] = pd.to_numeric(base_all["line"], errors="coerce")
    base_all["actual"] = pd.to_numeric(base_all["actual"], errors="coerce")
    base_all = base_all[base_all["line"].notna() & base_all["actual"].notna()].copy()
    base_all["stat"] = base_all["market"].map(BASE_MARKET)

    pgf = pgfeat[[c for c in FEAT_COLS if c in pgfeat.columns]].copy()
    pgf["gid"] = pgf["gid"].astype(str)
    pgf["pid"] = pgf["pid"].astype(str)
    pgf["team"] = pgf["team"].astype(str)
    pgf = pgf.rename(columns={"date_et": "date_box", "season": "season_box"})

    frames, audit = {}, {"legs": audit_legs, "markets": {}}
    all_rows = []
    for mk in STATS4:
        base = base_all[base_all["stat"] == mk].copy()
        cm = legs[(legs["market"] == mk) & (legs["price_source"] == "consensus_main") &
                  (legs["side"] == "YES") & (legs["alt_dist"] == 0)].copy()
        cm["gid"] = cm["gid"].astype(str)
        cm["line"] = pd.to_numeric(cm["line"], errors="coerce")
        cm["fair"] = pd.to_numeric(cm["fair"], errors="coerce")
        cm = cm[cm["fair"].between(1e-4, 1 - 1e-4) & cm["line"].notna()].copy()
        base = base.merge(cm[["gid", "player_key", "line", "fair"]].rename(
            columns={"fair": "p_market"}), on=["gid", "player_key", "line"], how="inner")
        base = base.sort_values(["gid", "team", "player_key", "line"]).drop_duplicates(
            ["gid", "team", "player_key", "line"], keep="first")
        base["pid"] = base["pid"].astype(str)
        base = base.merge(pgf, on=["gid", "pid"], how="inner", suffixes=("", "_box"))
        if "team_box" in base.columns:
            base = base[base["team"] == base["team_box"]].drop(columns=["team_box", "opp_box"])
        base["date"] = base["date_box"].astype(str).str[:10]
        base["date_ord"] = pd.to_numeric(base["date_ord"], errors="coerce")
        base = base[base["date_ord"].notna()].copy()
        base = base[~base["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
        base["y"] = (pd.to_numeric(base["actual"], errors="coerce") > base["line"]).astype(int)
        base = base[np.abs(pd.to_numeric(base["actual"], errors="coerce") - base["line"]) > 1e-9].copy()
        base = base[base["prior10_min"].notna()].copy()
        base["market"] = mk
        base["stat"] = mk
        keep = []
        for c in ["gid", "pid", "date", "date_ord", "season_box", "team", "opp", "player",
                  "market", "stat", "line", "actual", "y", "p_market"] + FEAT_COLS:
            if c in base.columns and c not in keep:
                keep.append(c)
        base = base[keep].rename(columns={"season_box": "season"})
        base = base.loc[:, ~base.columns.duplicated()].copy()
        frames[mk] = base
        all_rows.append(base)
        audit["markets"][mk] = {
            "rows": int(len(base)),
            "games": int(base["gid"].nunique()) if len(base) else 0,
            "dates": int(base["date"].nunique()) if len(base) else 0,
            "by_season": base["season"].value_counts().sort_index().to_dict() if len(base) else {},
            "pbp_avail": float(base["pbp_avail"].mean()) if len(base) else 0.0,
        }
        log(f"Hist {mk}: rows={len(base)} seasons={audit['markets'][mk]['by_season']} "
            f"pbp_avail={audit['markets'][mk]['pbp_avail']:.3f}")
    marg = pd.concat(all_rows, ignore_index=True) if all_rows else pd.DataFrame()
    pairs = _make_pairs(marg) if len(marg) else pd.DataFrame()
    audit["marg"] = {
        "rows": int(len(marg)),
        "games": int(marg["gid"].nunique()) if len(marg) else 0,
        "dates": int(marg["date"].nunique()) if len(marg) else 0,
        "by_stat": marg["stat"].value_counts().to_dict() if len(marg) else {},
        "by_season": marg["season"].value_counts().sort_index().to_dict() if len(marg) else {},
    }
    audit["pairs"] = {
        "rows": int(len(pairs)),
        "games": int(pairs["gid"].nunique()) if len(pairs) else 0,
        "dates": int(pairs["date"].nunique()) if len(pairs) else 0,
        "by_pair": pairs["pair"].value_counts().to_dict() if len(pairs) else {},
        "by_season": pairs["season"].value_counts().sort_index().to_dict() if len(pairs) else {},
    }
    log(f"Hist panel: marg={len(marg)} pairs={len(pairs)} pair_types={audit['pairs']['by_pair']}")
    return {"marg": marg, "pairs": pairs, "audit": audit}

# __PART4__


def build_f3_panels(data):
    idx = data["idx"]
    pgfeat = data["pgfeat"]
    play = data["play"]
    res, res_counts = F658.load_results_map()
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    quote_files = sorted(glob.glob(QUOTE_GLOB))
    cov = {"quote_files": int(len(quote_files))}
    try:
        cov["quote_total_rows"] = int(con.execute(
            "SELECT count(*) n FROM read_parquet(?, union_by_name=true)",
            [quote_files]).fetchdf().iloc[0, 0])
        res_df = pd.DataFrame({"ticker": list(res.keys())})
        con.register("res", res_df)
        meta = con.execute(f"""
            SELECT q.ticker, any_value(q.sport) sport, any_value(q.series) series,
                   any_value(q.game_start_utc) gst
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
            JOIN res USING(ticker)
            GROUP BY q.ticker
        """).fetchdf()
        meta["et_date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce") \
            .dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        meta = meta[(meta["et_date"] >= "2026-12-01") & (meta["et_date"] <= "2026-12-31") &
                    ~meta["et_date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
        cov["settled_et_dates_dec"] = int(meta["et_date"].nunique())
        cov["settled_tickers_dec"] = int(len(meta))
        vs = con.execute(f"""
            SELECT count(*) n FROM (
              SELECT DISTINCT q.ticker, q.side
              FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
              JOIN res USING(ticker)
              WHERE q.sport='NBA' AND q.side IN ('yes','no') AND q.pregame AND q.ask_valid
                AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
                AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
                AND q.game_start_utc IS NOT NULL
                AND timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ))::DATE
                    BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
                AND q.ticker NOT LIKE '%26NOV28%' AND q.ticker NOT LIKE '%26NOV29%'
            )
        """).fetchdf().iloc[0, 0]
        cov["settled_valid_ticker_sides_dec"] = int(vs)
        cov["multi_date_gate_15plus"] = bool(cov["settled_et_dates_dec"] >= 15 and
                                             cov["settled_valid_ticker_sides_dec"] >= 23000)
        series_nba = con.execute(f"""
            SELECT series, count(*) n FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' GROUP BY 1 ORDER BY 2 DESC
        """).fetchdf()
        cov["nba_series_rows"] = {str(r.series): int(r.n) for r in series_nba.itertuples(index=False)}
    except Exception as e:
        cov["error"] = str(e)
    cov["full_f3_coverage_gate"] = bool(cov.get("multi_date_gate_15plus", False))
    log(f"F3 coverage: files={cov.get('quote_files')} rows={cov.get('quote_total_rows')} "
        f"dates={cov.get('settled_et_dates_dec')} sides={cov.get('settled_valid_ticker_sides_dec')} "
        f"gate={cov.get('full_f3_coverage_gate')} err={cov.get('error')}")

    ent = con.execute(f"""
        WITH q AS (
          SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                 q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                 q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
                 ROW_NUMBER() OVER (PARTITION BY q.ticker
                    ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
          WHERE q.sport='NBA' AND q.side='yes' AND q.pregame AND q.ask_valid
            AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
            AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
            AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
            AND q.game_start_utc IS NOT NULL
            AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    ent["date"] = pd.to_datetime(ent["game_start_utc"], utc=True, errors="coerce") \
        .dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ent = ent[(ent["date"] >= "2026-12-01") & (ent["date"] <= "2026-12-31") &
              ~ent["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    ent["team_norm"] = ent["team"].map(F550.norm_team)
    for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "line", "minutes_to_tip"]:
        ent[c] = pd.to_numeric(ent[c], errors="coerce")
    ent["yes_mid"] = 0.5 * (ent["yes_bid"] + ent["yes_ask"])
    ent["no_mid"] = 0.5 * (ent["no_bid"] + ent["no_ask"])
    ent["mid"] = ent["yes_mid"]
    ent["stat"] = ent["series"].map(SERIES_STAT)

    tg = idx["tg"]
    tg26 = tg[tg["season"] == "2026-27"].copy()
    box_gids = set(tg26["gid"].astype(str).unique())
    game_gid = {}
    for r in ent.drop_duplicates("game_key").itertuples(index=False):
        game_gid[str(r.game_key)] = str(r.game_id)
    play_stat = {}
    for r in play[["gid", "pid", "team", "min", "pts", "reb", "ast", "tpm", "stl", "blk"]].itertuples(index=False):
        if str(r.gid) in box_gids:
            play_stat[(str(r.gid), str(r.pid))] = {
                "team": str(r.team), "min": float(r.min), "pts": float(r.pts),
                "reb": float(r.reb), "ast": float(r.ast), "tpm": float(r.tpm),
                "stl": float(r.stl), "blk": float(r.blk),
            }

    pgf = pgfeat[[c for c in FEAT_COLS if c in pgfeat.columns]].copy()
    pgf["gid"] = pgf["gid"].astype(str)
    pgf["pid"] = pgf["pid"].astype(str)
    pgf["team"] = pgf["team"].astype(str)
    pgf = pgf.rename(columns={"date_et": "date_box", "season": "season_box"})

    matched_rows = []
    audit = {"coverage": cov, "series_entries": int(len(ent)), "by_stat": {}}
    for mk in STATS4:
        rows_in = ent[ent["stat"] == mk].copy()
        rows_in["player_norm"] = rows_in["player"].map(F550.norm_name)
        rows_in["d50"] = (rows_in["mid"] - 0.5).abs()
        rows_in = rows_in.dropna(subset=["team_norm", "player_norm", "game_key", "line"]).copy()
        rows_in = rows_in.sort_values(["game_key", "team_norm", "player_norm", "d50", "line", "ticker"])
        mainp = rows_in.groupby(["game_key", "team_norm", "player_norm"], as_index=False).head(1).copy()
        matched, unmatched, dnp, no_box_game, push = [], 0, 0, 0, 0
        for r in mainp.itertuples(index=False):
            gk = str(r.game_key)
            gid = game_gid.get(gk)
            team = str(r.team_norm)
            if gid is None or gid not in box_gids:
                no_box_game += 1
                continue
            pid = idx["name_pid"].get((gid, team, str(r.player_norm)))
            if not pid:
                unmatched += 1
                continue
            pr = play_stat.get((gid, str(pid)))
            if pr is None or pr["team"] != team or pr["min"] <= 0:
                dnp += 1
                continue
            actual = float(pr[mk])
            if abs(actual - float(r.line)) < 1e-9:
                push += 1
                continue
            matched.append({
                "gid": gid, "pid": str(pid), "date": str(r.date),
                "team": team, "player": str(r.player), "stat": mk, "market": mk,
                "line": float(r.line), "actual": actual,
                "y": int(actual > float(r.line)),
                "p_market": float(r.mid),
                "yes_bid": float(r.yes_bid), "yes_ask": float(r.yes_ask),
                "no_bid": float(r.no_bid), "no_ask": float(r.no_ask),
                "spread_yes": float(r.yes_ask - r.yes_bid),
                "spread_no": float(r.no_ask - r.no_bid),
                "minutes_to_tip": float(r.minutes_to_tip),
                "ticker": str(r.ticker),
            })
        mp = pd.DataFrame(matched)
        n_skip_prior = 0
        if len(mp):
            mp = mp.merge(pgf, on=["gid", "pid"], how="left", suffixes=("", "_pgf"))
            n_skip_prior = int(pd.to_numeric(mp.get("prior_n"), errors="coerce").isna().sum())
            mp = mp[pd.to_numeric(mp.get("prior_n"), errors="coerce").notna()].copy()
            if "team_pgf" in mp.columns:
                mp = mp[mp["team"] == mp["team_pgf"]].drop(columns=["team_pgf"])
            if "opp_pgf" in mp.columns:
                mp = mp.drop(columns=["opp_pgf"])
            mp["date_ord"] = pd.to_numeric(mp["date_ord"], errors="coerce")
            mp["season"] = mp.get("season_box", pd.Series("2026-27", index=mp.index)).astype(str)
            mp = mp[pd.to_numeric(mp["prior10_min"], errors="coerce").notna()].copy()
            mp["date"] = mp["date"].astype(str).str[:10]
        matched_rows.append(mp)
        audit["by_stat"][mk] = {
            "series_entries": int(len(rows_in)), "main_players": int(len(mainp)),
            "matched": int(len(mp)), "unmatched": int(unmatched), "dnp_excluded": int(dnp),
            "no_box_game": int(no_box_game), "push_excluded": int(push),
            "skipped_prior": int(n_skip_prior),
            "games": int(mp["gid"].nunique()) if len(mp) else 0,
            "dates": int(mp["date"].nunique()) if len(mp) else 0,
        }
        log(f"F3 {mk}: entries={len(rows_in)} main={len(mainp)} matched={len(mp)} dnp={dnp} "
            f"unmatched={unmatched} nobox={no_box_game} push={push} skip_prior={n_skip_prior}")
    marg = pd.concat(matched_rows, ignore_index=True) if matched_rows else pd.DataFrame()
    if len(marg):
        marg = marg.loc[:, ~marg.columns.duplicated()].copy()
    pairs = _make_pairs(marg) if len(marg) else pd.DataFrame()
    if len(pairs):
        pairs = pairs.loc[:, ~pairs.columns.duplicated()].copy()
    audit["marg"] = {
        "rows": int(len(marg)), "games": int(marg["gid"].nunique()) if len(marg) else 0,
        "dates": int(marg["date"].nunique()) if len(marg) else 0,
        "date_list": sorted(marg["date"].unique().tolist()) if len(marg) else [],
        "by_stat": marg["stat"].value_counts().to_dict() if len(marg) else {},
    }
    audit["pairs"] = {
        "rows": int(len(pairs)), "games": int(pairs["gid"].nunique()) if len(pairs) else 0,
        "dates": int(pairs["date"].nunique()) if len(pairs) else 0,
        "by_pair": pairs["pair"].value_counts().to_dict() if len(pairs) else {},
    }
    log(f"F3 panel: marg={len(marg)} pairs={len(pairs)} dates={audit['marg']['dates']} "
        f"games={audit['marg']['games']}")
    return {"marg": marg, "pairs": pairs, "coverage": cov, "audit": audit,
            "res_counts": res_counts}

# __PART5__


def design_arm(df, stat, arm):
    cols = AR_FEATS + (CRE_SHARED if arm == "AR_CRE" else [])
    X = design(df, cols)
    if arm == "AR_CRE":
        sh = pd.to_numeric(df[f"prior_abs_shift_{stat}"], errors="coerce").fillna(0.0).to_numpy(float)
        X = np.column_stack([X, sh])
    return X


def fit_arm(pg_train, arm):
    models, resid = {}, []
    for s in STATS6:
        y = pd.to_numeric(pg_train[f"z_{s}"], errors="coerce").to_numpy(float)
        X = design_arm(pg_train, s, arm)
        m = RidgeZ(RIDGE_LAM).fit(X, y)
        models[s] = m
        pred = m.predict(X)
        e = y - pred
        ok = np.isfinite(e)
        mu = float(np.mean(e[ok])) if ok.any() else 0.0
        sd = float(np.std(e[ok])) if ok.any() else 1.0
        e = (e - mu) / max(sd, 1e-9)
        resid.append(e)
    E = np.column_stack(resid)
    ok = np.all(np.isfinite(E), axis=1)
    E = E[ok]
    sub = pg_train.loc[ok].reset_index(drop=True)
    R0_raw = safe_corr(E)
    R0 = make_pd(R0_raw) if R0_raw is not None else np.eye(6)
    groups = sub["arch_group"].astype(str).to_numpy()
    R_group = {}
    for g in ["creator", "rim", "wing", "other"]:
        mask = groups == g
        n = int(mask.sum())
        Rs = safe_corr(E[mask]) if n >= 30 else None
        R_group[g] = shrink_corr(n, Rs, R0, ETA) if Rs is not None else R0.copy()
    pid_arr = sub["pid"].astype(str).to_numpy()
    player_corr, pid_group = {}, {}
    sub_idx = pd.DataFrame({"pid": pid_arr, "i": np.arange(len(pid_arr))})
    for pid, grp_i in sub_idx.groupby("pid", sort=False):
        idxs = grp_i["i"].to_numpy()
        g = str(groups[idxs[0]])
        pid_group[str(pid)] = g
        if len(idxs) >= 8:
            Rs = safe_corr(E[idxs])
            if Rs is not None:
                player_corr[str(pid)] = shrink_corr(len(idxs), Rs, R_group[g], ETA)
    return {"arm": arm, "models": models, "R_global": R0, "R_group": R_group,
            "player_corr": player_corr, "pid_group": pid_group,
            "n_train_rows": int(len(sub))}


def _collect_leg_arrays(df, stat_col, line_col, p_col):
    idx = df[stat_col].map({s: i for i, s in enumerate(STATS6)}).to_numpy()
    mu_mat = df[[f"prior10_{s}" for s in STATS6]].to_numpy(float)
    sd_mat = df[[f"prior10_sd_{s}" for s in STATS6]].to_numpy(float)
    sh_mat = df[[f"prior_abs_shift_{s}" for s in STATS6]].to_numpy(float)
    fl_mat = np.array([FLOOR[s] for s in STATS6])
    r = np.arange(len(df))
    mu = mu_mat[r, idx]
    sd = np.maximum(sd_mat[r, idx], fl_mat[idx])
    sh = np.nan_to_num(sh_mat[r, idx], nan=0.0)
    line = pd.to_numeric(df[line_col], errors="coerce").to_numpy(float)
    p_market = pd.to_numeric(df[p_col], errors="coerce").to_numpy(float)
    return idx, mu, sd, sh, line, p_market


def predict_leg(fit, df, arm, stat_col="stat", line_col="line", p_col="p_market"):
    idx, mu, sd, sh, line, p_market = _collect_leg_arrays(df, stat_col, line_col, p_col)
    cols = AR_FEATS + (CRE_SHARED if arm == "AR_CRE" else [])
    Xbase = design(df, cols)
    X = np.column_stack([Xbase, sh]) if arm == "AR_CRE" else Xbase
    pred_z = np.zeros(len(df))
    for si, s in enumerate(STATS6):
        mask = idx == si
        if mask.any():
            pred_z[mask] = fit["models"][s].predict(X[mask])
    zline = (line - mu) / np.maximum(sd, 1e-9)
    p_res = np.clip(1.0 - ndtr(zline - pred_z), 1e-4, 1.0 - 1e-4)
    return p_res, pred_z


def fit_eta_anchor(fit, arm, train_marg):
    p_res, _ = predict_leg(fit, train_marg, arm)
    y = pd.to_numeric(train_marg["y"], errors="coerce").to_numpy(float)
    p_market = clip_prob(train_marg["p_market"].to_numpy(float))
    diff = logit_arr(p_res) - logit_arr(p_market)
    model = F550.OffsetLogit(C=1.0).fit(diff.reshape(-1, 1), y, logit_arr(p_market))
    eta = float(np.asarray(model.w, float).ravel()[0])
    return model, eta


def predict_anchor(fit, arm, eta_model, df, stat_col="stat", line_col="line", p_col="p_market"):
    p_res, pred_z = predict_leg(fit, df, arm, stat_col, line_col, p_col)
    p_market = clip_prob(pd.to_numeric(df[p_col], errors="coerce").to_numpy(float))
    diff = logit_arr(p_res) - logit_arr(p_market)
    p_anchor = eta_model.predict(diff.reshape(-1, 1), logit_arr(p_market))
    return np.clip(p_anchor, 1e-4, 1.0 - 1e-4), p_res


def get_pair_rho(fit, df):
    si = {s: i for i, s in enumerate(STATS6)}
    s1 = df["stat1"].map(si).to_numpy(int)
    s2 = df["stat2"].map(si).to_numpy(int)
    grp = assign_group(df)
    pids = df["pid"].astype(str).to_numpy()
    rho = np.zeros(len(df))
    cache = {}
    for i in range(len(df)):
        key = (pids[i], s1[i], s2[i], str(grp[i]))
        v = cache.get(key)
        if v is None:
            R = fit["player_corr"].get(pids[i])
            if R is None:
                R = fit["R_group"].get(str(grp[i]), fit["R_global"])
            v = float(R[s1[i], s2[i]])
            cache[key] = v
        rho[i] = v
    return np.clip(rho, -0.95, 0.95)


def fit_pair_rho(fit, train_pairs):
    if len(train_pairs) == 0:
        return {"ALL": 0.0}, {}
    p1 = train_pairs["p1"].to_numpy(float)
    p2 = train_pairs["p2"].to_numpy(float)
    obs = train_pairs["obs_code"].to_numpy(int)
    rho_all = float(F658.fit_copula(p1, p2, obs, "gauss")[0]) if len(train_pairs) >= 30 else 0.0
    out = {"ALL": rho_all}
    for pr, grp in train_pairs.groupby("pair", sort=False):
        if len(grp) >= 30:
            out[str(pr)] = float(F658.fit_copula(grp["p1"].to_numpy(float),
                                                 grp["p2"].to_numpy(float),
                                                 grp["obs_code"].to_numpy(int), "gauss")[0])
    return out, {"pooled_rho": rho_all, "by_pair": {k: v for k, v in out.items() if k != "ALL"}}


GL_X = np.asarray(F658.GL_X, float)
GL_W = np.asarray(F658.GL_W, float)


def bvn_cdf_vec(a, b, rho):
    a, b, rho = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float),
                                    np.asarray(rho, float))
    sh = a.shape
    aa = a.ravel()[:, None]
    bb = b.ravel()[:, None]
    rr = np.clip(rho.ravel()[:, None], -0.95, 0.95)
    s = 0.5 * rr * (GL_X[None, :] + 1.0)
    w = 0.5 * rr * GL_W[None, :]
    den = np.maximum(1.0 - s * s, 1e-12)
    dens = np.exp(-(aa * aa - 2.0 * s * aa * bb + bb * bb) / (2.0 * den))
    dens = dens / (2.0 * np.pi * np.sqrt(den))
    out = ndtr(aa[:, 0]) * ndtr(bb[:, 0]) + np.sum(dens * w, axis=1)
    return out.reshape(sh)


def copula_cells_vec(p1, p2, rho):
    p1 = clip_prob(p1)
    p2 = clip_prob(p2)
    a = ndtri(p1)
    b = ndtri(p2)
    rho = np.clip(np.asarray(rho, float), -0.95, 0.95)
    p11 = np.clip(bvn_cdf_vec(a, b, rho), 1e-7, 1.0 - 1e-7)
    p00 = np.clip(bvn_cdf_vec(-a, -b, rho), 1e-7, 1.0 - 1e-7)
    p10 = np.clip(p1 - p11, 1e-9, 1.0)
    p01 = np.clip(p2 - p11, 1e-9, 1.0)
    cells = np.column_stack([p11, p10, p01, p00])
    cells = np.clip(cells, 1e-9, 1.0)
    return cells / cells.sum(axis=1, keepdims=True)


def predict_pairs(pair_fit_rho, fit_ar, fit_cre, eta_ar, eta_cre, df):
    p1 = clip_prob(df["p1"].to_numpy(float))
    p2 = clip_prob(df["p2"].to_numpy(float))
    pa1_ar, _ = predict_anchor(fit_ar, "AR", eta_ar, df, "stat1", "line1", "p1")
    pa2_ar, _ = predict_anchor(fit_ar, "AR", eta_ar, df, "stat2", "line2", "p2")
    pa1_cre, _ = predict_anchor(fit_cre, "AR_CRE", eta_cre, df, "stat1", "line1", "p1")
    pa2_cre, _ = predict_anchor(fit_cre, "AR_CRE", eta_cre, df, "stat2", "line2", "p2")
    rho_ar = get_pair_rho(fit_ar, df)
    rho_cre = get_pair_rho(fit_cre, df)
    rho_gp = np.array([pair_fit_rho.get(str(pr), pair_fit_rho.get("ALL", 0.0))
                       for pr in df["pair"]], dtype=float)
    out = {
        "B1_INDEP": F658.independent_cells(p1, p2),
        "B1_GAUSS_PAIR": copula_cells_vec(p1, p2, rho_gp),
        "LKJ_COV": copula_cells_vec(p1, p2, rho_ar),
        "LKJ_AR_COPULA": copula_cells_vec(pa1_ar, pa2_ar, rho_ar),
        "LKJ_AR_CRE_COPULA": copula_cells_vec(pa1_cre, pa2_cre, rho_cre),
    }
    meta = {"rho_ar_mean": float(np.mean(rho_ar)), "rho_cre_mean": float(np.mean(rho_cre)),
            "rho_gp_mean": float(np.mean(rho_gp)),
            "pa1_ar": pa1_ar, "pa2_ar": pa2_ar, "pa1_cre": pa1_cre, "pa2_cre": pa2_cre}
    return out, meta

# __PART6__


def add_formal(formal, family, fold, market, model, metric, ev, claimable=None):
    delta_key = "d_brier" if metric == "brier" else "d_ll"
    d = ev.get(delta_key)
    ci_g = (ev.get("ci_gid") or {}).get(delta_key, [None, None])
    ci_d = (ev.get("ci_date") or {}).get(delta_key, [None, None])
    p = (ev.get("p_cons") or {}).get(delta_key)
    formal.append({
        "family": family, "fold": fold, "market": market, "model": model,
        "metric": metric, "n": int(ev.get("n", 0)), "delta": d,
        "ci_gid": ci_g, "ci_date": ci_d, "p": p,
        "pass_ci_both_neg": bool(ci_g[0] is not None and ci_g[1] is not None and ci_g[1] < 0 and
                                 ci_d[0] is not None and ci_d[1] is not None and ci_d[1] < 0),
        "pass_ci_both_pos": bool(ci_g[0] is not None and ci_g[1] is not None and ci_g[0] > 0 and
                                 ci_d[0] is not None and ci_d[1] is not None and ci_d[0] > 0),
        "claimable": claimable,
    })


def eval_marg_block(df, preds, fold, formal, family="PROB_MARG", add_slices=True):
    out = {}
    y = df["y"].to_numpy(float)
    gid = df["gid"].astype(str).to_numpy()
    date = df["date"].astype(str).to_numpy()
    p_base = clip_prob(df["p_market"].to_numpy(float))
    slices = [("ALL", np.ones(len(df), bool))]
    if add_slices:
        for s in STATS4:
            slices.append((s, (df["stat"].astype(str) == s).to_numpy()))
    for label, mask in slices:
        if int(mask.sum()) < MIN_CELL_N:
            continue
        evs = {}
        for mname, pm in preds.items():
            ev = F550.boot_two_metrics(y[mask], clip_prob(pm[mask]), p_base[mask],
                                       gid[mask], date[mask],
                                       seed=SEED + 13 * len(label) + 7 * len(mname) + 3 * len(fold),
                                       B=B_BOOT)
            evs[mname] = ev
            if mname != "B1_MARKET":
                add_formal(formal, family, fold, label, mname, "brier", ev)
                add_formal(formal, family, fold, label, mname, "logloss", ev)
        out[label] = evs
    return out


def eval_pair_block(df, cells_pred, fold, formal, family="PROB_PAIR"):
    out = {}
    obs = df["obs_code"].to_numpy(int)
    gid = df["gid"].astype(str).to_numpy()
    date = df["date"].astype(str).to_numpy()
    base = cells_pred["B1_INDEP"]
    for cname in ALL_CELLS:
        ci = CELL_IDX[cname]
        y = (obs == ci).astype(float)
        if y.sum() < 1 or len(y) < MIN_CELL_N:
            continue
        evs = {}
        for mname, mat in cells_pred.items():
            ev = F550.boot_two_metrics(y, clip_prob(mat[:, ci]), clip_prob(base[:, ci]),
                                       gid, date,
                                       seed=SEED + 101 * ci + 11 * len(mname) + 5 * len(fold),
                                       B=B_BOOT)
            evs[mname] = ev
            if mname != "B1_INDEP":
                add_formal(formal, family, fold, cname, mname, "brier", ev)
                add_formal(formal, family, fold, cname, mname, "logloss", ev)
        out[cname] = evs
    return out


def run_hist_models(data, hist, formal):
    pgfeat = data["pgfeat"]
    marg = hist["marg"]
    pairs = hist["pairs"]
    hist_out = {"folds": {}, "marg_pred_frames": [], "pair_pred_frames": [], "_creative_ctx": {}}
    for fold in FOLDS:
        fn = fold["name"]
        tr_pg = pgfeat[pgfeat["season"].isin(fold["train"])].reset_index(drop=True)
        tr_m = marg[marg["season"].isin(fold["train"])].reset_index(drop=True)
        te_m = marg[marg["season"] == fold["test"]].reset_index(drop=True)
        tr_p = pairs[pairs["season"].isin(fold["train"])].reset_index(drop=True) if len(pairs) else pd.DataFrame()
        te_p = pairs[pairs["season"] == fold["test"]].reset_index(drop=True) if len(pairs) else pd.DataFrame()
        fit_ar = fit_arm(tr_pg, "AR")
        fit_cre = fit_arm(tr_pg, "AR_CRE")
        eta_ar_m, eta_ar = fit_eta_anchor(fit_ar, "AR", tr_m)
        eta_cre_m, eta_cre = fit_eta_anchor(fit_cre, "AR_CRE", tr_m)
        pair_rho, pair_rho_info = fit_pair_rho(fit_ar, tr_p)
        log(f"Fold {fn}: train_pg={len(tr_pg)} train_m={len(tr_m)} test_m={len(te_m)} "
            f"train_p={len(tr_p)} test_p={len(te_p)} eta_ar={eta_ar:.4f} eta_cre={eta_cre:.4f} "
            f"rho_pair={pair_rho.get('ALL', 0):.4f}")

        def make_marg_preds(df):
            p_ar_anc, p_ar_res = predict_anchor(fit_ar, "AR", eta_ar_m, df)
            p_cre_anc, p_cre_res = predict_anchor(fit_cre, "AR_CRE", eta_cre_m, df)
            return {
                "B1_MARKET": clip_prob(df["p_market"].to_numpy(float)),
                "LKJ_AR_RAW": p_ar_res, "LKJ_AR_ANCHOR": p_ar_anc,
                "LKJ_AR_CRE_RAW": p_cre_res, "LKJ_AR_CRE_ANCHOR": p_cre_anc,
            }, {"p_anchor_AR": p_ar_anc, "p_res_AR": p_ar_res,
                "p_anchor_AR_CRE": p_cre_anc, "p_res_AR_CRE": p_cre_res}

        te_marg_preds, te_aux = make_marg_preds(te_m)
        te_m_ev = eval_marg_block(te_m, te_marg_preds, fn, formal, add_slices=True)
        tr_marg_preds, _tr_aux = make_marg_preds(tr_m)
        pair_cells, pair_meta = ({}, {})
        te_p_ev = {}
        if len(te_p):
            pair_cells, pair_meta = predict_pairs(pair_rho, fit_ar, fit_cre, eta_ar_m, eta_cre_m, te_p)
            te_p_ev = eval_pair_block(te_p, pair_cells, fn, formal)

        mf = te_m.copy()
        for k, v in te_marg_preds.items():
            mf[f"pred_{k}"] = v
        for k, v in te_aux.items():
            mf[k] = v
        mf["fold"] = fn
        hist_out["marg_pred_frames"].append(mf)
        if len(te_p):
            pf = te_p.copy()
            for mname, mat in pair_cells.items():
                for cname in ALL_CELLS:
                    pf[f"pred_{mname}_{CELL_LABEL[cname]}"] = mat[:, CELL_IDX[cname]]
            for k, v in pair_meta.items():
                if isinstance(v, np.ndarray) and len(v) == len(pf):
                    pf[k] = v
            pf["fold"] = fn
            hist_out["pair_pred_frames"].append(pf)
        hist_out["folds"][fn] = {
            "n_train_pg": int(len(tr_pg)), "n_train_marg": int(len(tr_m)),
            "n_test_marg": int(len(te_m)), "n_train_pairs": int(len(tr_p)),
            "n_test_pairs": int(len(te_p)), "eta_ar": float(eta_ar),
            "eta_ar_cre": float(eta_cre), "pair_rho": pair_rho_info,
            "R_global": fit_ar["R_global"].tolist(),
            "R_groups": {g: R.tolist() for g, R in fit_ar["R_group"].items()},
            "R_global_cre": fit_cre["R_global"].tolist(),
            "n_player_corr_ar": int(len(fit_ar["player_corr"])),
            "n_player_corr_cre": int(len(fit_cre["player_corr"])),
            "coef_ar": {s: {AR_FEATS[i]: float(fit_ar["models"][s].w[i]) for i in range(len(AR_FEATS))}
                        for s in STATS6},
            "coef_cre": {s: {AR_FEATS[i]: float(fit_cre["models"][s].w[i]) for i in range(len(AR_FEATS))}
                         for s in STATS6},
            "marg_eval": {k: {m: {kk: vv for kk, vv in ev.items()}
                              for m, ev in d.items()} for k, d in te_m_ev.items()},
            "pair_eval": {k: {m: {kk: vv for kk, vv in ev.items()}
                              for m, ev in d.items()} for k, d in te_p_ev.items()},
        }
        ctx = {"tr_m": tr_m.copy(), "te_m": te_m.copy(),
               "tr_base": clip_prob(tr_marg_preds["LKJ_AR_ANCHOR"]),
               "te_base": clip_prob(te_marg_preds["LKJ_AR_ANCHOR"])}
        hist_out["_creative_ctx"][fn] = ctx
    return hist_out


def run_f3_models(data, hist, f3, formal):
    pgfeat = data["pgfeat"]
    tr_pg = pgfeat[pgfeat["season"].isin(ALL_HIST)].reset_index(drop=True)
    tr_m = hist["marg"].reset_index(drop=True)
    tr_p = hist["pairs"].reset_index(drop=True) if len(hist["pairs"]) else pd.DataFrame()
    te_m = f3["marg"].reset_index(drop=True)
    te_p = f3["pairs"].reset_index(drop=True) if len(f3["pairs"]) else pd.DataFrame()
    fit_ar = fit_arm(tr_pg, "AR")
    fit_cre = fit_arm(tr_pg, "AR_CRE")
    eta_ar_m, eta_ar = fit_eta_anchor(fit_ar, "AR", tr_m)
    eta_cre_m, eta_cre = fit_eta_anchor(fit_cre, "AR_CRE", tr_m)
    pair_rho, pair_rho_info = fit_pair_rho(fit_ar, tr_p)
    log(f"F3 fit: train_pg={len(tr_pg)} train_m={len(tr_m)} train_p={len(tr_p)} "
        f"test_m={len(te_m)} test_p={len(te_p)} eta_ar={eta_ar:.4f} eta_cre={eta_cre:.4f}")
    preds, aux = {}, {}
    if len(te_m):
        p_ar_anc, p_ar_res = predict_anchor(fit_ar, "AR", eta_ar_m, te_m)
        p_cre_anc, p_cre_res = predict_anchor(fit_cre, "AR_CRE", eta_cre_m, te_m)
        preds = {
            "B1_MARKET": clip_prob(te_m["p_market"].to_numpy(float)),
            "LKJ_AR_RAW": p_ar_res, "LKJ_AR_ANCHOR": p_ar_anc,
            "LKJ_AR_CRE_RAW": p_cre_res, "LKJ_AR_CRE_ANCHOR": p_cre_anc,
        }
        aux = {"p_anchor_AR": p_ar_anc, "p_res_AR": p_ar_res,
               "p_anchor_AR_CRE": p_cre_anc, "p_res_AR_CRE": p_cre_res}
    p_tr_ar_anc, _ = predict_anchor(fit_ar, "AR", eta_ar_m, tr_m)
    te_m_ev = eval_marg_block(te_m, preds, "F3", formal, add_slices=True) if len(te_m) else {}
    pair_cells, pair_meta = ({}, {})
    te_p_ev = {}
    if len(te_p):
        pair_cells, pair_meta = predict_pairs(pair_rho, fit_ar, fit_cre, eta_ar_m, eta_cre_m, te_p)
        te_p_ev = eval_pair_block(te_p, pair_cells, "F3", formal)
    mf = te_m.copy() if len(te_m) else pd.DataFrame()
    for k, v in preds.items():
        mf[f"pred_{k}"] = v
    for k, v in aux.items():
        mf[k] = v
    mf["fold"] = "F3"
    pf = te_p.copy() if len(te_p) else pd.DataFrame()
    if len(pf):
        for mname, mat in pair_cells.items():
            for cname in ALL_CELLS:
                pf[f"pred_{mname}_{CELL_LABEL[cname]}"] = mat[:, CELL_IDX[cname]]
        for k, v in pair_meta.items():
            if isinstance(v, np.ndarray) and len(v) == len(pf):
                pf[k] = v
        pf["fold"] = "F3"
    out = {
        "n_train_pg": int(len(tr_pg)), "n_train_marg": int(len(tr_m)),
        "n_test_marg": int(len(te_m)), "n_test_pairs": int(len(te_p)),
        "eta_ar": float(eta_ar), "eta_cre": float(eta_cre), "pair_rho": pair_rho_info,
        "R_global": fit_ar["R_global"].tolist(),
        "R_groups": {g: R.tolist() for g, R in fit_ar["R_group"].items()},
        "R_global_cre": fit_cre["R_global"].tolist(),
        "marg_eval": te_m_ev, "pair_eval": te_p_ev,
        "marg_pred_frame": mf, "pair_pred_frame": pf,
        "pair_cells": pair_cells,
        "_creative_ctx": {"tr_m": tr_m.copy(), "tr_base": clip_prob(p_tr_ar_anc),
                          "te_m": mf.copy(),
                          "te_base": clip_prob(mf["pred_LKJ_AR_ANCHOR"].to_numpy(float)) if len(mf) else np.array([])},
    }
    return out


def get_stat_shift(df):
    S = df[[f"prior_abs_shift_{s}" for s in STATS6]].to_numpy(float)
    idx = df["stat"].map({s: i for i, s in enumerate(STATS6)}).to_numpy()
    return np.nan_to_num(S[np.arange(len(df)), idx], nan=0.0)


def run_creative_scan(hist, f3_out, formal):
    summary = {}
    ctxs = dict(hist.get("_creative_ctx", {}))
    if f3_out and f3_out.get("_creative_ctx"):
        ctxs["F3"] = f3_out["_creative_ctx"]
    for c in CRE_CANDIDATES:
        res = {"var": c, "folds": {}}
        for fn in ["F1", "F2", "F3"]:
            ctx = ctxs.get(fn)
            if not ctx or len(ctx.get("te_m", [])) == 0:
                continue
            tr_m, te_m = ctx["tr_m"], ctx["te_m"]
            base_tr = ctx["tr_base"]
            base_te = ctx["te_base"]
            if c == "prior_arch_abs_shift":
                x_tr = get_stat_shift(tr_m)
                x_te = get_stat_shift(te_m)
            else:
                x_tr = pd.to_numeric(tr_m[c], errors="coerce").fillna(0.0).to_numpy(float)
                x_te = pd.to_numeric(te_m[c], errors="coerce").fillna(0.0).to_numpy(float)
            y_tr = tr_m["y"].to_numpy(float)
            m = F550.OffsetLogit(C=1.0).fit(x_tr.reshape(-1, 1), y_tr, logit_arr(base_tr))
            p_te = m.predict(x_te.reshape(-1, 1), logit_arr(base_te))
            y_te = te_m["y"].to_numpy(float)
            gid = te_m["gid"].astype(str).to_numpy()
            date = te_m["date"].astype(str).to_numpy()
            ev_base = F550.boot_two_metrics(y_te, p_te, base_te, gid, date,
                                            seed=SEED + 501 + len(c) + len(fn), B=B_BOOT)
            p_mkt = clip_prob(te_m["p_market"].to_numpy(float))
            ev_mkt = F550.boot_two_metrics(y_te, p_te, p_mkt, gid, date,
                                           seed=SEED + 601 + len(c) + len(fn), B=B_BOOT)
            add_formal(formal, "CREATIVE_UNI", fn, "ALL", c, "brier", ev_base)
            add_formal(formal, "CREATIVE_UNI", fn, "ALL", c, "logloss", ev_base)
            res["folds"][fn] = {
                "coef": float(np.asarray(m.w, float).ravel()[0]),
                "n_train": int(len(tr_m)), "n_test": int(len(te_m)),
                "x_nonzero_rate": float(np.mean(np.abs(x_te) > 1e-9)),
                "vs_base_anchor": ev_base, "vs_market": ev_mkt,
            }
            log(f"Creative {c} {fn}: coef={res['folds'][fn]['coef']:.4f} "
                f"vs_base_dBrier={ev_base['d_brier']:.5f} vs_mkt_dBrier={ev_mkt['d_brier']:.5f}")
        summary[c] = res
    return summary

# __PART7__


def roi_summary_ask(df, label, seed=0):
    if len(df) == 0:
        return {"label": label, "n": 0, "n_dates": 0, "claimable_15plus": False}
    y = df["y_side"].to_numpy(float)
    ask = np.clip(df["ask_side"].to_numpy(float), 0.01, 0.98)
    fee = taker_fee(ask)
    cost = ask + fee
    profit = y - cost
    stats = F550.boot_roi(profit, cost, df["gid"].astype(str).to_numpy(),
                          df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    n_dates = int(df["date"].nunique())
    return {
        "label": label, "n": int(len(df)), "n_dates": n_dates,
        "n_games": int(df["gid"].nunique()), "hit_rate": float(np.mean(y)),
        "mean_ask": float(np.mean(ask)), "mean_fee": float(np.mean(fee)),
        "mean_cost": float(np.mean(cost)),
        "roi_post_fee": stats.get("roi"), "ci_gid": stats.get("ci_gid"),
        "ci_date": stats.get("ci_date"), "p_le0_gid": stats.get("p_le0_gid"),
        "p_le0_date": stats.get("p_le0_date"), "p_le0_cons": stats.get("p_le0_cons"),
        "claimable_15plus": bool(n_dates >= 15 and len(df) >= MIN_ROI_N),
    }


def add_roi_formal(formal, family, fold, market, model, rs, claimable):
    ci_g = rs.get("ci_gid") or [None, None]
    ci_d = rs.get("ci_date") or [None, None]
    formal.append({
        "family": family, "fold": fold, "market": market, "model": model,
        "metric": "roi", "n": int(rs.get("n", 0)), "delta": rs.get("roi_post_fee"),
        "ci_gid": ci_g, "ci_date": ci_d, "p": rs.get("p_le0_cons"),
        "pass_ci_both_neg": False,
        "pass_ci_both_pos": bool(ci_g[0] is not None and ci_g[1] is not None and ci_g[0] > 0 and
                                 ci_d[0] is not None and ci_d[1] is not None and ci_d[0] > 0),
        "claimable": bool(claimable),
    })


def build_f3_single_leg_roi(mf, marg_model_col, formal):
    out = {"arms": {}}
    if len(mf) == 0:
        return out
    p_yes = clip_prob(mf[marg_model_col].to_numpy(float))
    y_yes = mf["y"].to_numpy(float)
    yes_ask = pd.to_numeric(mf["yes_ask"], errors="coerce").to_numpy(float)
    no_ask = pd.to_numeric(mf["no_ask"], errors="coerce").to_numpy(float)
    yes_bid = pd.to_numeric(mf["yes_bid"], errors="coerce").to_numpy(float)
    no_bid = pd.to_numeric(mf["no_bid"], errors="coerce").to_numpy(float)
    valid = (yes_ask > 0) & (yes_ask < 1) & (no_ask > 0) & (no_ask < 1) & \
            (yes_bid > 0) & (no_bid > 0) & \
            (yes_ask - yes_bid <= SPREAD_MAX + 1e-9) & (no_ask - no_bid <= SPREAD_MAX + 1e-9)
    ev_yes = p_yes - (yes_ask + taker_fee(yes_ask))
    ev_no = (1.0 - p_yes) - (no_ask + taker_fee(no_ask))
    pref_yes = ev_yes >= ev_no
    side = np.where(pref_yes, "YES", "NO")
    ask_side = np.where(pref_yes, yes_ask, no_ask)
    y_side = np.where(pref_yes, y_yes, 1.0 - y_yes)
    p_model_side = np.where(pref_yes, p_yes, 1.0 - p_yes)
    mid_yes = 0.5 * (yes_bid + yes_ask)
    mid_no = 0.5 * (no_bid + no_ask)
    p_mid_side = np.where(pref_yes, mid_yes, mid_no)
    base = pd.DataFrame({
        "gid": mf["gid"].astype(str).to_numpy(), "date": mf["date"].astype(str).to_numpy(),
        "stat": mf["stat"].astype(str).to_numpy(), "ticker": mf["ticker"].astype(str).to_numpy(),
        "p_model_yes": p_yes, "y_yes": y_yes, "side": side, "ask_side": ask_side,
        "y_side": y_side, "p_model_side": p_model_side, "p_mid_side": p_mid_side,
        "ev_yes": ev_yes, "ev_no": ev_no, "max_ev": np.maximum(ev_yes, ev_no),
        "valid": valid,
    })
    valid_df = base[base["valid"]].copy()
    arms = {
        "SINGLE_LEG_ALL_PREF": valid_df,
        "SINGLE_LEG_EDGE_ONLY": valid_df[valid_df["max_ev"] > 0.0].copy(),
    }
    yay = valid_df.copy()
    yay["side"] = "YES"
    yay["ask_side"] = yes_ask[valid]
    yay["y_side"] = y_yes[valid]
    yay["p_model_side"] = p_yes[valid]
    arms["SINGLE_LEG_ALL_YES_BENCH"] = yay
    for arm, df in arms.items():
        rs = roi_summary_ask(df, f"F3|{arm}", seed=SEED + 900 + len(arm))
        claimable = bool(arm != "SINGLE_LEG_ALL_YES_BENCH" and rs.get("claimable_15plus"))
        out["arms"][arm] = rs
        add_roi_formal(formal, "ROI", "F3", "SINGLE_LEG_REAL_ASK", arm, rs, claimable)
        log(f"F3 ROI {arm}: n={rs['n']} dates={rs['n_dates']} roi={fmt(rs.get('roi_post_fee'))} "
            f"ci_gid={fmt_ci(rs.get('ci_gid'))}")
    out["primary_panel"] = valid_df
    return out


def build_f3_pair_roi(pf, pair_model_prefix, formal):
    out = {"arms": {}}
    if len(pf) == 0:
        return out
    for cname in ALL_CELLS:
        ci = CELL_IDX[cname]
        y_cell = (pf["obs_code"].to_numpy(int) == ci).astype(float)
        p_model = clip_prob(pf[f"pred_{pair_model_prefix}_{CELL_LABEL[cname]}"].to_numpy(float))
        side1_yes = cname in ("Y1Y2", "Y1N2")
        side2_yes = cname in ("Y1Y2", "N1Y2")
        p1_mid = clip_prob(pf["p1"].to_numpy(float))
        p2_mid = clip_prob(pf["p2"].to_numpy(float))
        c1 = "yes" if side1_yes else "no"
        c2 = "yes" if side2_yes else "no"
        k1 = f"{c1}_ask1"
        k2 = f"{c2}_ask2"
        if k1 not in pf.columns or k2 not in pf.columns:
            continue
        ask1 = pd.to_numeric(pf[k1], errors="coerce").to_numpy(float)
        ask2 = pd.to_numeric(pf[k2], errors="coerce").to_numpy(float)
        spr1 = pd.to_numeric(pf.get(f"spread_{c1}1", pd.Series(np.zeros(len(pf)))), errors="coerce").to_numpy(float)
        spr2 = pd.to_numeric(pf.get(f"spread_{c2}2", pd.Series(np.zeros(len(pf)))), errors="coerce").to_numpy(float)
        valid = (ask1 > 0) & (ask1 < 1) & (ask2 > 0) & (ask2 < 1) & \
                (spr1 <= SPREAD_MAX + 1e-9) & (spr2 <= SPREAD_MAX + 1e-9)
        p1_side = p1_mid if side1_yes else (1.0 - p1_mid)
        p2_side = p2_mid if side2_yes else (1.0 - p2_mid)
        M_fair = np.clip(p_model / np.maximum(p1_side * p2_side, 1e-4), 0.05, 4.0)
        combo_ask = np.clip(ask1 * ask2 * M_fair, 0.01, 0.98)
        sub = pd.DataFrame({
            "gid": pf["gid"].astype(str).to_numpy(), "date": pf["date"].astype(str).to_numpy(),
            "y_side": y_cell, "ask_side": combo_ask, "p_model": p_model,
        })
        sub = sub[valid].copy()
        rs = roi_summary_ask(sub, f"F3_PAIR_MARKUP|{cname}", seed=SEED + 1200 + ci)
        out["arms"][cname] = rs
        add_roi_formal(formal, "ROI_DIAG", "F3", "PAIR_FAIRCORR_MARKUP_DIAG", cname, rs, False)
    return out


def run_shadow_diag():
    try:
        MS = load_mod("maker_fill_simulator", MAKER_SIM)
        raw = pd.read_parquet(SHADOW_SIM)
        out = {"shadow_cache_rows": int(len(raw)), "maker_claim_allowed": False,
               "note": ("maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; "
                        "fill-conditional diagnostic only; no maker ROI/EDGE claim")}
        sh = MS.standardize_shadow_cache(SHADOW_SIM).copy()
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh["gid"] = sh["gid"].astype(str)
        sh["side_l"] = sh["side"].astype(str).str.lower()
        for c in ["spread", "minutes_to_tip", "L_bid", "L_1c", "bid", "ask", "hit"]:
            sh[c] = pd.to_numeric(sh[c], errors="coerce")
        sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(list(SERIES_STAT.keys()))) &
                (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0) &
                (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
        out["shadow_filtered_nba_prop_rows"] = int(len(sh))
        out["shadow_dates"] = sorted(sh["slate_date"].dropna().unique().tolist()) if len(sh) else []
        out["shadow_n_dates"] = int(sh["slate_date"].nunique()) if len(sh) else 0
        out["shadow_gid_n"] = int(sh["gid"].nunique()) if len(sh) else 0
        cells = {}
        for ser in sorted(sh["series"].dropna().unique().tolist()):
            sub_s = sh[sh["series"] == ser]
            for side in ["ALL", "YES", "NO"]:
                sub = sub_s if side == "ALL" else sub_s[sub_s["side_l"] == side.lower()]
                key = f"{ser}_{side}"
                if len(sub) < 5:
                    cells[key] = {"n": int(len(sub)), "insufficient": True}
                    continue
                co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                      "n_dates": int(sub["slate_date"].nunique())}
                for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c", "L_1c", "fill_1c")]:
                    try:
                        st = MS.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                                           seed=SEED + 8800, rate=MAKER, include_date=True)
                        if st is not None:
                            pt = st["point"]
                            cg = st.get("ci_gid", {})
                            cd = st.get("ci_date", {})
                            co[tag] = {
                                "point": {k: pt.get(k) for k in
                                          ["n", "n_fill", "fill_rate", "y_all", "y_fill",
                                           "adverse_vs_all", "adverse_vs_unfilled",
                                           "roi_fill_ceil", "roi_uncond_ceil"] if k in pt},
                                "ci_gid": {k: cg.get(k) for k in
                                           ["fill_rate", "y_fill", "adverse_vs_all",
                                            "roi_fill_ceil"] if k in cg},
                                "ci_date": {k: cd.get(k) for k in
                                            ["fill_rate", "y_fill", "adverse_vs_all",
                                             "roi_fill_ceil"] if k in cd},
                            }
                    except Exception as e:
                        co[tag] = {"error": str(e)}
                cells[key] = co
        out["cells"] = cells
        log(f"Shadow maker diagnostic: cache={len(raw)} filtered={len(sh)} "
            f"dates={out['shadow_n_dates']} (diagnostic only)")
        return out
    except Exception as e:
        return {"error": str(e)}


def run_frozen_eval(dfp, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind = None
    try:
        if dfp is None or len(dfp) == 0:
            return {"error": "empty_panel", "preds_rows": 0}, None
        pdf = pd.DataFrame({
            "outcome": dfp["y_side"].astype(int).to_numpy(),
            "date": dfp["date"].astype(str).to_numpy(),
            "p_market": clip_prob(dfp["ask_side"].to_numpy(float)),
            "p_model": clip_prob(dfp["p_model_side"].to_numpy(float)),
            "gid": dfp["gid"].astype(str).to_numpy(),
            "fee_type": "taker",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        variant = "FBQ707_PRIMARY_F3_SINGLE_LEG_REAL_ASK"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ707_LKJ_CROSS_STAT", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum["variant"] = variant
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            if claimed:
                json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "promotion_edge", "reproduction_ok",
                          "brier_skill_vs_market", "tol", "n_recomputed", "split",
                          "comparisons", "blocks", "notes", "edge_notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind

# __PART8__


def build_report(r, formal):
    lines = []
    lines.append("# FBQ-707 - FBQ-688 Child #1: Hierarchical LKJ(eta=3) cross-stat covariance and role-conditional teammate archetype cannibalization")
    lines.append("")
    lines.append(f"- Generated: {r['generated_utc']}")
    lines.append(f"- Verdict: **{r['verdict']}**; EDGE={r['EDGE']}; DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}")
    lines.append(f"- Winner model (chosen on historical F1/F2 target-cell mean dBrier): `{r['winner']}` "
                 f"(marg=`{r['winner_marg_model']}`, pair=`{r['winner_pair_model']}`)")
    lines.append("- Scope: research only; read-only inputs; no bets/APIs/live wiring; no SQLite writes.")
    lines.append("")
    lines.append("## Guardrails and data audit")
    lines.append("")
    a = r["audit"]
    lines.append(f"- Historical legs audit (real-vig consensus_main only): `{json.dumps(a['legs'], sort_keys=True)}`")
    lines.append(f"- Historical marginal panel: rows={a['marg']['rows']}, games={a['marg']['games']}, "
                 f"dates={a['marg']['dates']}, by_stat={a['marg']['by_stat']}, by_season={a['marg']['by_season']}.")
    lines.append(f"- Historical same-player cross-stat pairs: rows={a['pairs']['rows']}, "
                 f"games={a['pairs']['games']}, by_pair={a['pairs']['by_pair']}, by_season={a['pairs']['by_season']}.")
    lines.append(f"- Box/PBP feature audit: `{json.dumps(a.get('feature_audit', {}), sort_keys=True)}`")
    cov = r["f3_coverage"]
    lines.append(f"- F3 global coverage: quote_files={cov.get('quote_files')}, "
                 f"quote_total_rows={cov.get('quote_total_rows')}, settled ET dates Dec-2026="
                 f"{cov.get('settled_et_dates_dec')}, valid settled ticker-sides="
                 f"{cov.get('settled_valid_ticker_sides_dec')}, multi-date >=15 gate="
                 f"{cov.get('multi_date_gate_15plus')}, full F3 coverage gate="
                 f"{cov.get('full_f3_coverage_gate')}.")
    fa = r["f3_audit"]
    lines.append(f"- F3 marginal panel: rows={fa['marg']['rows']}, games={fa['marg']['games']}, "
                 f"dates={fa['marg']['dates']}, by_stat={fa['marg']['by_stat']}; ET dates: "
                 f"{', '.join(fa['marg'].get('date_list', []))}.")
    lines.append(f"- F3 same-player cross-stat pairs: rows={fa['pairs']['rows']}, games={fa['pairs']['games']}, "
                 f"dates={fa['pairs']['dates']}, by_pair={fa['pairs']['by_pair']}.")
    lines.append(f"- F3 per-stat audit: `{json.dumps(fa['by_stat'], sort_keys=True)}`")
    lines.append("- `translated_main_fair` rows are NEVER used. F1/F2 use real-vig `consensus_main` fair "
                 "(B1_market_close); F3 uses Kalshi mid for probability eval and real single-leg Kalshi asks "
                 "for ROI, exact ceil 0.07 taker fee, spread<=0.05, DNP/push excluded, 15+ ET slate dates. "
                 "ET slate_date derived from game_start_utc -> America/New_York (no raw UTC [:10] slicing).")
    lines.append("- Historical Kalshi mid is unavailable locally (quote archive starts Dec-2026); F3 has no "
                 "real-vig consensus close. Each fold is benchmarked against its own market baseline "
                 "(B1_market_close for F1/F2; Kalshi mid/ask for F3).")
    lines.append("")
    lines.append("## Model and mechanism definition")
    lines.append("")
    lines.append("- Six cross-stat residuals (PTS, REB, AST, 3PM, STL, BLK): z = (actual - causal prior-10 mean)/prior sd; "
                 "causal residual-mean ridge models condition on missing teammate archetypes (top-primary-creator, "
                 "top-rim-protector, top-high-usage-wing absence + role interactions) and t2735u creative variables.")
    lines.append("- Hierarchical LKJ(eta=3) shrinkage on the standardized residual correlation matrix: "
                 "global R_global -> role archetype (creator/rim/wing/other) R_group = corr(n*S + 3*R_global) -> "
                 "player R_player = corr(n_p*S_p + 3*R_group); player used if n>=8 else group else global.")
    lines.append("- Marginal model market-anchored: p_model = sigmoid(logit(p_market) + eta*(logit(p_resid)-logit(p_market))), "
                 "eta fit on train. 2-leg model: Gaussian copula on market (or anchor) marginals with LKJ-shrunk "
                 "player/role cross-stat rho. Baseline B1_market_close = consensus_main fair / Kalshi mid; "
                 "B1 joint = independent product. LKJ(eta=3) is the hierarchical shrinkage pseudo-weight on the prior correlation.")
    lines.append(f"- PBP stagger intervals: `{json.dumps(a.get('feature_audit', {}).get('pbp', {}), sort_keys=True)}`; pbp_avail over panel rows: "
                 f"all panel rows={a.get('feature_audit', {}).get('pgfeat_pbp_avail')}; by season={a.get('feature_audit', {}).get('pbp_avail_by_season')}.")
    for mk in STATS4:
        mm = a["markets"].get(mk, {})
        lines.append(f"  - {mk}: rows={mm.get('rows')}, games={mm.get('games')}, dates={mm.get('dates')}, "
                     f"by_season={mm.get('by_season')}, pbp_avail={fmt(mm.get('pbp_avail'), 3)}.")
    lines.append("")
    lines.append("## Fitted dependence / anchors / mechanism coefficients")
    lines.append("")
    lines.append("| fold | n_train_pg | eta_AR | eta_CRE | rho_pair_pooled | n_player_corr_AR |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for fn in ("F1", "F2", "F3"):
        rr = r["hist_eval"].get(fn) or (r.get("f3_eval", {}) if fn == "F3" else {})
        if not rr:
            continue
        lines.append(f"| {fn} | {rr.get('n_train_pg')} | {fmt(rr.get('eta_ar'))} | {fmt(rr.get('eta_ar_cre'))} | "
                     f"{fmt((rr.get('pair_rho') or {}).get('pooled_rho'))} | {rr.get('n_player_corr_ar')} |")
    lines.append("")
    lines.append("- R_global (F2; stats order PTS,REB,AST,3PM,STL,BLK):")
    lines.append("```")
    for row in r["hist_eval"]["F2"]["R_global"]:
        lines.append(" ".join(f"{x:+.3f}" for x in row))
    lines.append("```")
    lines.append("- F2 AR residual-mean coefficients (standardized z units):")
    lines.append("```json")
    lines.append(json.dumps(r["hist_eval"]["F2"]["coef_ar"], sort_keys=True))
    lines.append("```")
    lines.append("")
    lines.append("## Historical OOS probability evaluation (F1/F2; baseline B1_market_close = real-vig consensus_main)")
    lines.append("")
    for fold in ("F1", "F2"):
        rr = r["hist_eval"].get(fold, {})
        if not rr:
            continue
        lines.append(f"### {fold} marginal (pooled ALL)")
        lines.append("| model | n | hit | brier_base | brier_model | dBrier | CI_gid dBrier | CI_date dBrier |")
        lines.append("|---|---:|---:|---:|---:|---:|---|---|")
        evs = rr["marg_eval"].get("ALL", {})
        for mname in ["B1_MARKET", "LKJ_AR_RAW", "LKJ_AR_ANCHOR", "LKJ_AR_CRE_RAW", "LKJ_AR_CRE_ANCHOR"]:
            if mname not in evs:
                continue
            ev = evs[mname]
            lines.append(f"| {mname} | {ev['n']} | {fmt(ev['hit_rate'])} | {fmt(ev['brier_market'])} | "
                         f"{fmt(ev['brier_model'])} | {fmt(ev['d_brier'])} | "
                         f"{fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | "
                         f"{fmt_ci((ev.get('ci_date') or {}).get('d_brier'))} |")
        lines.append("")
        lines.append(f"{fold} marginal by stat (dBrier / dlogloss for key models):")
        for st in ["pts", "reb", "ast", "tpm"]:
            evs = rr["marg_eval"].get(st, {})
            if not evs:
                continue
            parts = []
            for mname in ["LKJ_AR_ANCHOR", "LKJ_AR_CRE_ANCHOR"]:
                ev = evs.get(mname)
                if ev:
                    parts.append(f"{mname}: dB={fmt(ev['d_brier'], 5)}, dLL={fmt(ev['d_ll'], 5)}")
            if parts:
                lines.append(f"  - {st}: n={evs[list(evs)[0]]['n']}; " + "; ".join(parts))
        lines.append("")
        lines.append(f"### {fold} same-player cross-stat 2-leg pairs (baseline B1_INDEP)")
        lines.append("| cell | model | n | hit | brier_base | brier_model | dBrier | CI_gid | CI_date |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---|---|")
        for cell in ALL_CELLS:
            cev = rr["pair_eval"].get(cell, {})
            for mname in ["B1_INDEP", "B1_GAUSS_PAIR", "LKJ_COV", "LKJ_AR_COPULA", "LKJ_AR_CRE_COPULA"]:
                if mname not in cev:
                    continue
                ev = cev[mname]
                lines.append(f"| {cell} | {mname} | {ev['n']} | {fmt(ev['hit_rate'])} | "
                             f"{fmt(ev['brier_market'])} | {fmt(ev['brier_model'])} | {fmt(ev['d_brier'])} | "
                             f"{fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | "
                             f"{fmt_ci((ev.get('ci_date') or {}).get('d_brier'))} |")
        lines.append("")
    lines.append("## F3 zero-refit OOS evaluation (Dec-2026 real Kalshi mid; 15+ ET dates gate)")
    lines.append("")
    f3e = r.get("f3_eval", {})
    if f3e:
        lines.append(f"- n_test_marg={f3e.get('n_test_marg')}, n_test_pairs={f3e.get('n_test_pairs')}, "
                     f"eta_ar={fmt(f3e.get('eta_ar'))}, eta_cre={fmt(f3e.get('eta_cre'))}.")
        lines.append("| panel | slice | model | n | hit | brier_base | brier_model | dBrier | CI_gid | CI_date |")
        lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---|")
        ev_all = (f3e.get("marg_eval") or {}).get("ALL", {})
        for mname in ["B1_MARKET", "LKJ_AR_RAW", "LKJ_AR_ANCHOR", "LKJ_AR_CRE_RAW", "LKJ_AR_CRE_ANCHOR"]:
            if mname in ev_all:
                ev = ev_all[mname]
                lines.append(f"| marg | ALL | {mname} | {ev['n']} | {fmt(ev['hit_rate'])} | "
                             f"{fmt(ev['brier_market'])} | {fmt(ev['brier_model'])} | {fmt(ev['d_brier'])} | "
                             f"{fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | "
                             f"{fmt_ci((ev.get('ci_date') or {}).get('d_brier'))} |")
        for cell in ALL_CELLS:
            cev = (f3e.get("pair_eval") or {}).get(cell, {})
            for mname in ["B1_INDEP", "B1_GAUSS_PAIR", "LKJ_COV", "LKJ_AR_COPULA", "LKJ_AR_CRE_COPULA"]:
                if mname in cev:
                    ev = cev[mname]
                    lines.append(f"| pair | {cell} | {mname} | {ev['n']} | {fmt(ev['hit_rate'])} | "
                                 f"{fmt(ev['brier_market'])} | {fmt(ev['brier_model'])} | {fmt(ev['d_brier'])} | "
                                 f"{fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | "
                                 f"{fmt_ci((ev.get('ci_date') or {}).get('d_brier'))} |")
    lines.append("")
    lines.append("## t2735u creative variable walk-forward scan (incremental vs AR anchor base)")
    lines.append("")
    lines.append("| var | fold | coef | n_test | nonzero_rate | dBrier vs anchor | CI_gid | dBrier vs market |")
    lines.append("|---|---|---:|---:|---:|---:|---|---:|")
    for c, cv in r.get("creative_scan", {}).items():
        for fn, fv in cv.get("folds", {}).items():
            evb = fv.get("vs_base_anchor", {})
            evm = fv.get("vs_market", {})
            lines.append(f"| {c} | {fn} | {fmt(fv.get('coef'))} | {fv.get('n_test')} | "
                         f"{fmt(fv.get('x_nonzero_rate'))} | {fmt(evb.get('d_brier'))} | "
                         f"{fmt_ci((evb.get('ci_gid') or {}).get('d_brier'))} | {fmt(evm.get('d_brier'))} |")
    lines.append("")
    lines.append("## F3 real-ask ROI (single-leg actual Kalshi asks, exact ceil 0.07 taker fee, 15+ ET dates)")
    lines.append("")
    lines.append("| arm | n | dates | hit | mean_ask | mean_fee | ROI_net | CI_gid | CI_date | claimable |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|---|---|")
    for arm, rs in (r.get("roi", {}).get("single_leg", {}).get("arms", {})).items():
        lines.append(f"| {arm} | {rs.get('n')} | {rs.get('n_dates')} | {fmt(rs.get('hit_rate'))} | "
                     f"{fmt(rs.get('mean_ask'))} | {fmt(rs.get('mean_fee'))} | {fmt(rs.get('roi_post_fee'))} | "
                     f"{fmt_ci(rs.get('ci_gid'))} | {fmt_ci(rs.get('ci_date'))} | {rs.get('claimable_15plus')} |")
    lines.append("")
    lines.append("2-leg fair-correlation markup diagnostic (not a real combo ask; claimable=False):")
    for cell, rs in (r.get("roi", {}).get("pair_markup_diag", {}).get("arms", {})).items():
        lines.append(f"  - {cell}: n={rs.get('n')}, dates={rs.get('n_dates')}, "
                     f"ROI_net={fmt(rs.get('roi_post_fee'))}, CI_gid={fmt_ci(rs.get('ci_gid'))}, "
                     f"CI_date={fmt_ci(rs.get('ci_date'))}")
    lines.append("")
    lines.append("## Maker fill-conditional diagnostic (CoS-064 Guardrail 3; no maker claim)")
    lines.append("")
    sh = r.get("shadow", {})
    lines.append(f"- shadow_cache_rows={sh.get('shadow_cache_rows')}, filtered_nba_prop_rows="
                 f"{sh.get('shadow_filtered_nba_prop_rows')}, dates={sh.get('shadow_n_dates')} "
                 f"(<15 -> diagnostic only, maker_claim_allowed={sh.get('maker_claim_allowed')}).")
    if sh.get("cells"):
        for key, co in sh["cells"].items():
            if co.get("insufficient"):
                continue
            pt = (co.get("bid") or {}).get("point", {})
            lines.append(f"  - {key}: n={co.get('n')}, bid_fill_rate={fmt(pt.get('fill_rate'))}, "
                         f"y_fill={fmt(pt.get('y_fill'))}, adverse_vs_all={fmt(pt.get('adverse_vs_all'))}, "
                         f"roi_fill_ceil={fmt(pt.get('roi_fill_ceil'))}")
    lines.append("")
    lines.append("## Gate, multiplicity, frozen evaluation, verdict")
    lines.append("")
    lines.append(f"- Formal tests={r['n_formal']}, BH<=0.05={r['formal_summary']['pass_bh']}, "
                 f"Holm<=0.05={r['formal_summary']['pass_holm']}, by_family={r['formal_summary']['by_family']}.")
    fz = r.get("frozen", {})
    lines.append(f"- frozen_evaluator: variant={fz.get('variant')}, preds_rows={fz.get('preds_rows')}, "
                 f"metrics={json.dumps(fz.get('metrics', {}), sort_keys=True)}, error={fz.get('error')}.")
    lines.append(f"- blind_recompute: {json.dumps(r.get('blind', {}), sort_keys=True)}")
    lines.append(f"- Gates: f3_coverage_gate={r['f3_coverage_gate']}, prob_pass_hist={r['prob_pass_hist']}, "
                 f"prob_pass_f3={r['prob_pass_f3']}, roi_pass_f3={r['roi_pass_f3']}, "
                 f"winner_scores={json.dumps(r['winner_scores'], sort_keys=True)}.")
    lines.append(f"- Strongest counterargument: a market-anchored residual model can only improve OOS Brier/log-loss "
                 f"if teammate-archetype absence and PBP role-shift features carry information beyond the closing "
                 f"line/mid; in F1/F2 the real-vig consensus_main close already absorbs public injury/lineup news, "
                 f"and in F3 the Kalshi mid is efficient at the 60-minute pregame snapshot. If fitted eta_AR is small "
                 f"or residual deltas' 95% CIs cross 0 (or marginally negative but BH q>0.05), the mechanism does "
                 f"not clear the promotion bar. Result: prob_pass_hist={r['prob_pass_hist']}, "
                 f"prob_pass_f3={r['prob_pass_f3']}, roi_pass_f3={r['roi_pass_f3']}.")
    lines.append(f"- Verdict: **{r['verdict']}** (EDGE={r['EDGE']}, DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}); "
                 f"fail-closed to NO EDGE if CIs cross 0 or F3 coverage gate fails.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append("")
    lines.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    lines.append(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    lines.append(f"- OOS predictions CSV: `research/freebuff_runs/{STEM}_preds.csv`")
    lines.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    lines.append("- All intermediate/temp prediction dumps were deleted after frozen_evaluator/blind_recompute; "
                 "no SQLite databases were modified; no live processes/recorders/APIs touched.")
    return "\n".join(lines) + "\n"


def append_master(r, formal):
    if MASTER.exists() and "<!-- FBQ-707 verified summary -->" in MASTER.read_text():
        log("MASTER_FINDINGS already contains FBQ-707 summary; skipping append")
        return
    h = r["hist_eval"]
    f1 = (h.get("F1", {}).get("marg_eval", {}).get("ALL", {}) or {})
    f2 = (h.get("F2", {}).get("marg_eval", {}).get("ALL", {}) or {})
    wm = r["winner_marg_model"]
    wp = r["winner_pair_model"]
    def dbr(evd, m):
        e = evd.get(m) or {}
        return e.get("d_brier")
    f3e = r.get("f3_eval", {})
    f3m = (f3e.get("marg_eval") or {}).get("ALL", {})
    roi_sl = r.get("roi", {}).get("single_leg", {}).get("arms", {})
    lines = []
    lines.append("")
    lines.append("<!-- FBQ-707 verified summary -->")
    lines.append("## FBQ-707 verified summary (2026-12-26)")
    lines.append(f"1. **Verdict: {r['verdict']}** (EDGE={r['EDGE']}, DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}); "
                 f"winner={r['winner']} (marg={wm}, pair={wp}); gate: f3_coverage_gate={r['f3_coverage_gate']}, "
                 f"prob_pass_hist={r['prob_pass_hist']}, prob_pass_f3={r['prob_pass_f3']}, roi_pass_f3={r['roi_pass_f3']}; "
                 f"weakest/strongest counterargument tested head-on: market-efficient close/mid absorbs absent-archetype news "
                 f"(fitted eta_AR={fmt(f1.get('LKJ_AR_ANCHOR', {}).get('mean_model') if False else r['hist_eval']['F1'].get('eta_ar'))}, "
                 f"eta_CRE={fmt(r['hist_eval']['F1'].get('eta_ar_cre'))}); formal tests={r['n_formal']}, "
                 f"BH<=0.05={r['formal_summary']['pass_bh']}, Holm<=0.05={r['formal_summary']['pass_holm']}.")
    cov = r["f3_coverage"]
    a = r["audit"]
    lines.append(f"2. **Coverage/guardrails:** F1/F2 real-vig consensus_main {'/'.join(STATS4)} rows="
                 f"{a['marg']['rows']} (games={a['marg']['games']}, dates={a['marg']['dates']}), "
                 f"same-player cross-stat pairs={a['pairs']['rows']}; F3 quote_time_log+results rows="
                 f"{cov.get('settled_valid_ticker_sides_dec')} valid settled ticker-sides across "
                 f"{cov.get('settled_et_dates_dec')} ET dates (full F3 coverage gate="
                 f"{cov.get('full_f3_coverage_gate')} >=15 dates & >=23k legs); F3 marg rows={r['f3_audit']['marg']['rows']} "
                 f"over {r['f3_audit']['marg']['dates']} ET dates, pairs={r['f3_audit']['pairs']['rows']}; "
                 f"translated_main_fair used=0, ET slate_date from game_start_utc->America/New_York, "
                 f"Nov28-29/DNP/push excluded, exact ceil taker fee, spread<=0.05, no SQLite/live/API/secrets.")
    lines.append(f"3. **Mechanism/model:** hierarchical LKJ(eta=3) cross-stat covariance (PTS,REB,AST,3PM,STL,BLK) "
                 f"with global->role->player correlation shrinkage; role-conditional missing archetype (primary creator, "
                 f"rim protector, high-usage wing) residual shifts + t2735u PBP overlap and prior-absence-shift variables; "
                 f"PBP intervals keys={a.get('feature_audit', {}).get('pbp', {}).get('n_intervals_keys')} games={a.get('feature_audit', {}).get('pbp', {}).get('n_games')} "
                 f"overlap_pairs={a.get('feature_audit', {}).get('pbp', {}).get('n_overlap_pairs')}; R_global F2 diagonal=1 with key cross-stat rho "
                 f"reported in JSON/report; B=2000 gid/ET-date clustered bootstrap, BH+Holm over all formal rows.")
    lines.append(f"4. **OOS metrics:** F1 marg dBrier {wm}={fmt(dbr(f1, wm), 5)} (CI_gid="
                 f"{fmt_ci((f1.get(wm) or {}).get('ci_gid', {}).get('d_brier') if isinstance((f1.get(wm) or {}).get('ci_gid'), dict) else None, 5)}), "
                 f"F2 marg dBrier {wm}={fmt(dbr(f2, wm), 5)}, F3 marg dBrier vs Kalshi mid {wm}={fmt(dbr(f3m, wm), 5)}; "
                 f"F3 single-leg real-ask ROI ALL_PREF={fmt((roi_sl.get('SINGLE_LEG_ALL_PREF') or {}).get('roi_post_fee'))} "
                 f"CI_gid={fmt_ci((roi_sl.get('SINGLE_LEG_ALL_PREF') or {}).get('ci_gid'))}, EDGE_ONLY="
                 f"{fmt((roi_sl.get('SINGLE_LEG_EDGE_ONLY') or {}).get('roi_post_fee'))} n="
                 f"{(roi_sl.get('SINGLE_LEG_EDGE_ONLY') or {}).get('n')}; frozen_evaluator rows="
                 f"{r.get('frozen', {}).get('preds_rows')} metrics={json.dumps(r.get('frozen', {}).get('metrics', {}), sort_keys=True)}, "
                 f"blind_recompute={r.get('blind', {}).get('result')}.")
    lines.append(f"5. **Artifacts & hygiene:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.csv`; "
                 f"maker fill-conditional diagnostic run on fbq404_work/shadow_sim.parquet (shadow NBA prop dates="
                 f"{r.get('shadow', {}).get('shadow_n_dates')} <15, maker_claim_allowed=False); "
                 f"read-only derived/DuckDB inputs, no SQLite writes, no bets/APIs, no git commit/push; "
                 f"temp prediction dumps deleted; only compact eval JSON, markdown, script and required OOS preds CSV remain.")
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    log("Appended 5-line verified summary to MASTER_FINDINGS.md")


def main():
    log(f"Start {STUDY}")
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(pth.relative_to(ROOT))],
                               cwd=ROOT, capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: {pth} is git-tracked; stopping.")
    data = build_player_game_features()
    hist = load_hist_panels(data)
    f3 = build_f3_panels(data)
    formal = []
    hist_out = run_hist_models(data, hist, formal)
    f3_out = run_f3_models(data, hist, f3, formal)
    creative = run_creative_scan(hist, f3_out, formal)
    MAP = {"M_AR": ("LKJ_AR_ANCHOR", "LKJ_AR_COPULA"),
           "M_AR_CRE": ("LKJ_AR_CRE_ANCHOR", "LKJ_AR_CRE_COPULA"),
           "M_LKJ_COV": ("B1_MARKET", "LKJ_COV")}
    scores = {}
    for m, (mm, pm) in MAP.items():
        vals = []
        for fn in ("F1", "F2"):
            me = hist_out["folds"][fn]["marg_eval"].get("ALL", {}).get(mm)
            if me:
                vals.append(float(me["d_brier"]))
            for c in ALL_CELLS:
                pe = hist_out["folds"][fn]["pair_eval"].get(c, {}).get(pm)
                if pe:
                    vals.append(float(pe["d_brier"]))
        scores[m] = float(np.mean(vals)) if vals else 0.0
    winner = min(scores, key=scores.get)
    win_marg, win_pair = MAP[winner]
    log(f"Winner by historical F1/F2 target-cell mean dBrier: {winner} "
        f"(marg={win_marg}, pair={win_pair}) scores={scores}")

    hist_marg_all = pd.concat(hist_out["marg_pred_frames"], ignore_index=True)
    hist_pair_all = pd.concat(hist_out["pair_pred_frames"], ignore_index=True) if hist_out["pair_pred_frames"] else pd.DataFrame()
    f3_marg = f3_out["marg_pred_frame"]
    f3_pair = f3_out["pair_pred_frame"]

    single_leg_roi = build_f3_single_leg_roi(f3_marg, f"pred_{win_marg}", formal) if len(f3_marg) else {"arms": {}}
    pair_markup_roi = build_f3_pair_roi(f3_pair, win_pair, formal) if len(f3_pair) else {"arms": {}}
    shadow = run_shadow_diag()

    ps = [rr["p"] if rr.get("p") is not None and np.isfinite(rr["p"]) else np.nan for rr in formal]
    qbh = F550.bh_adjust(ps)
    qholm = F550.holm_adjust(ps)
    for rr, qb, qh in zip(formal, qbh, qholm):
        rr["q_bh"] = None if not np.isfinite(qb) else float(qb)
        rr["q_holm"] = None if not np.isfinite(qh) else float(qh)
        if rr["family"] in ("ROI", "ROI_DIAG"):
            rr["pass_bh"] = bool(rr.get("claimable") and qb <= 0.05 and rr.get("pass_ci_both_pos"))
            rr["pass_holm"] = bool(rr.get("claimable") and qh <= 0.05 and rr.get("pass_ci_both_pos"))
        else:
            rr["pass_bh"] = bool(rr.get("pass_ci_both_neg") and qb <= 0.05)
            rr["pass_holm"] = bool(rr.get("pass_ci_both_neg") and qh <= 0.05)

    def has_pass(family, fold, market, model, metric):
        return any(rr["family"] == family and rr["fold"] == fold and rr["market"] == market and
                   rr["model"] == model and rr["metric"] == metric and rr.get("pass_bh")
                   for rr in formal)

    need_hist = [(("PROB_MARG", fn, "ALL", win_marg, met)) for fn in ("F1", "F2")
                 for met in ("brier", "logloss")]
    need_hist += [(("PROB_PAIR", fn, cell, win_pair, met)) for fn in ("F1", "F2")
                  for cell in ALL_CELLS for met in ("brier", "logloss")]
    prob_pass_hist = bool(all(has_pass(*k) for k in need_hist))
    need_f3 = [("PROB_MARG", "F3", "ALL", win_marg, met) for met in ("brier", "logloss")]
    need_f3 += [("PROB_PAIR", "F3", cell, win_pair, met) for cell in ALL_CELLS for met in ("brier", "logloss")]
    prob_pass_f3 = bool(all(has_pass(*k) for k in need_f3))
    roi_claimable = [rr for rr in formal if rr["family"] == "ROI" and rr["fold"] == "F3" and
                     rr["market"] == "SINGLE_LEG_REAL_ASK" and rr["model"] in
                     ("SINGLE_LEG_ALL_PREF", "SINGLE_LEG_EDGE_ONLY") and rr.get("claimable")]
    roi_pass_f3 = bool(any(rr.get("pass_bh") for rr in roi_claimable))
    f3_cov_gate = bool(f3["coverage"].get("full_f3_coverage_gate", False))
    edge = bool(f3_cov_gate and prob_pass_hist and prob_pass_f3 and roi_pass_f3)
    deployable = edge
    verdict = "EDGE" if edge else "NO EDGE"

    primary_panel = single_leg_roi.get("primary_panel")
    if primary_panel is not None and len(primary_panel) >= 50:
        frozen, blind = run_frozen_eval(primary_panel, f"F3_OOS_{winner}_SINGLE_LEG_REAL_ASK")
    else:
        frozen = {"error": "insufficient_primary_panel", "preds_rows": int(len(primary_panel)) if primary_panel is not None else 0}
        blind = None

    # required OOS predictions CSV (winner marginals across F1/F2/F3)
    pred_parts = []
    for src, fold_name in ((hist_marg_all, None), (f3_marg, "F3")):
        if len(src) == 0:
            continue
        d = pd.DataFrame({
            "fold": src["fold"].astype(str) if "fold" in src.columns else (fold_name or ""),
            "panel": "marg", "model": winner, "stat": src["stat"].astype(str),
            "market": src["stat"].astype(str), "date": src["date"].astype(str),
            "gid": src["gid"].astype(str), "pid": src["pid"].astype(str),
            "p_model": clip_prob(src[f"pred_{win_marg}"].to_numpy(float)),
            "p_market": clip_prob(src["p_market"].to_numpy(float)),
            "outcome": src["y"].astype(int).to_numpy(),
        })
        if "ticker" in src.columns:
            d["ticker"] = src["ticker"].astype(str).to_numpy()
        pred_parts.append(d)
    preds_out = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    preds_out.to_csv(OUT_PREDS, index=False)
    log(f"Wrote required OOS preds CSV: {OUT_PREDS.name} rows={len(preds_out)}")

    results = {
        "study": STUDY, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "pre_gate_pass": bool(prob_pass_hist and prob_pass_f3 and roi_pass_f3),
        "f3_coverage_gate": f3_cov_gate,
        "prob_pass_hist": prob_pass_hist, "prob_pass_f3": prob_pass_f3,
        "roi_pass_f3": roi_pass_f3,
        "strict_dual_note": ("historical Kalshi mid unavailable; F3 real-vig consensus close unavailable; "
                             "each fold benchmarked vs its own market baseline (B1_market_close F1/F2; Kalshi mid/ask F3)"),
        "winner": winner, "winner_marg_model": win_marg, "winner_pair_model": win_pair,
        "winner_scores": scores,
        "n_formal": len(formal),
        "config": {
            "seed": SEED, "B_boot": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "spread_max": SPREAD_MAX, "lkjs_eta": ETA, "folds": FOLDS,
            "nov_excl": sorted(NOV_EXCL), "stats6": STATS6, "stats4": STATS4,
            "ar_feats": AR_FEATS, "cre_shared": CRE_SHARED, "creative_candidates": CRE_CANDIDATES,
            "marg_models": MARG_MODELS, "pair_models": PAIR_MODELS,
            "winner_candidates": WINNER_CANDIDATES,
        },
        "audit": {**hist["audit"], "feature_audit": data["audit"]},
        "f3_coverage": f3["coverage"],
        "f3_audit": f3["audit"],
        "f3_results_counts": f3.get("res_counts"),
        "hist_eval": hist_out["folds"],
        "f3_eval": {k: v for k, v in f3_out.items() if k not in ("marg_pred_frame", "pair_pred_frame", "pair_cells", "_creative_ctx")},
        "creative_scan": creative,
        "roi": {"single_leg": {"arms": single_leg_roi.get("arms", {})},
                "pair_markup_diag": {"arms": pair_markup_roi.get("arms", {}),
                                     "note": "fair-correlation markup on real leg asks; not a real 2-leg combo ask; claimable=False"}},
        "shadow": shadow,
        "frozen": frozen, "blind": blind,
        "formal": formal,
        "formal_summary": {
            "n": len(formal),
            "pass_bh": int(sum(1 for rr in formal if rr.get("pass_bh"))),
            "pass_holm": int(sum(1 for rr in formal if rr.get("pass_holm"))),
            "by_family": {fam: sum(1 for rr in formal if rr["family"] == fam)
                          for fam in sorted({rr["family"] for rr in formal})},
        },
        "preds_csv": {"path": str(OUT_PREDS), "rows": int(len(preds_out))},
    }
    json.dump(sanitize(results), open(OUT_JSON, "w"), indent=2, sort_keys=True, default=str)
    log(f"Wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")
    md = build_report(results, formal)
    OUT_MD.write_text(md)
    log(f"Wrote {OUT_MD.name} ({OUT_MD.stat().st_size/1024:.1f} KB)")
    append_master(results, formal)
    for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
        try:
            if os.path.exists(pth):
                os.unlink(pth)
        except Exception:
            pass
    log(f"Done. verdict={verdict} EDGE={edge} winner={winner} "
        f"prob_hist={prob_pass_hist} prob_f3={prob_pass_f3} roi_f3={roi_pass_f3} "
        f"formal={len(formal)} pass_bh={results['formal_summary']['pass_bh']}")
    print(json.dumps({
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable, "winner": winner,
        "winner_marg_model": win_marg, "winner_pair_model": win_pair,
        "prob_pass_hist": prob_pass_hist, "prob_pass_f3": prob_pass_f3,
        "roi_pass_f3": roi_pass_f3, "f3_coverage_gate": f3_cov_gate,
        "n_formal": len(formal), "pass_bh": results["formal_summary"]["pass_bh"],
        "pass_holm": results["formal_summary"]["pass_holm"],
        "frozen": frozen, "blind": blind,
    }, indent=2, default=str))


if __name__ == "__main__":
    main()
