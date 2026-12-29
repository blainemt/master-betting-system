#!/usr/bin/env python3
"""FBQ-658: FBQ-631 Child #1 - same-team Star1-vs-Star2 usage cannibalization
and staggered-minutes copula (KXNBAPTS/KXNBAAST opposite-side pairs).

Research only. Read-only datasets; no SQLite; no live wiring; no bets/APIs/
secrets; writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import collections
import glob
import importlib.util
import json
import math
import os
import re
import resource
import subprocess
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gamma, ndtr, ndtri, roots_genlaguerre
from scipy.stats import t as student_t

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-658"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq658_fbq631_c1_same_team_star1_star2_usage_cannibalization_opposite_pairs"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
ESPN_PATH = (ROOT / "research" / "model_continuous" / "idea370_nba_spread_sigma_2026-12-17"
             / "data_raw" / "nba_espn_2023_2026.csv")
COMBOS_PATH = ROOT / "data" / "real_kalshi_combos.jsonl"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
SLIM_SUMMARY_GLOB = str(ROOT / "data" / "nba_factors" / "summary_slim" / "*.json")
RAW_SUMMARY_GLOB = str(ROOT / "data" / "raw" / "nba_v2" / "summary" / "*.json")
TMP_PREDS = HERE / "_fbq658_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq658_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq658_tmp_claim.json"

ET = ZoneInfo("America/New_York")
SEED = 6582026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 20
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
MARKETS = ["pts", "ast", "all"]
TARGET_CELLS = ["Y1N2", "N1Y2"]
ALL_CELLS = ["Y1Y2", "Y1N2", "N1Y2", "N1N2"]
CELL_IDX = {c: i for i, c in enumerate(ALL_CELLS)}
MODEL_NAMES = ["B1_GAUSS", "B1_STUDENTT", "CRE_BASE", "CRE_FULL"]
RHO_GRID = [round(float(x), 2) for x in np.arange(-0.9, 0.91, 0.1)]
NU_GRID = [4.0, 8.0, 30.0]
GL_X, GL_W = np.polynomial.legendre.leggauss(8)
TL_ORDER = 12
_t_cache = {}

BASE_MODEL_FEATS = [
    "combined_usg", "low_total_220", "usage_absorption_sum", "stagger_proxy",
    "team_pace10", "opp_pace10", "rest_days", "b2b", "abs_spread",
    "prior_corr", "min_overlap_proxy", "both_starters",
]
CRE_MODEL_FEATS = [
    "usg_concentration", "low_total_x_combined_usg", "pace_x_total",
    "blowout_x_combined_usg", "prior_ast_share_sum", "prior_tpa_share_sum",
]
FULL_MODEL_FEATS = BASE_MODEL_FEATS + CRE_MODEL_FEATS
CREATIVE_CANDIDATES = [
    "combined_usg", "star1_usg", "star2_usg", "usg_concentration",
    "stagger_proxy", "stagger_ratio", "min_overlap_proxy",
    "usage_absorption_sum", "usage_absorption_1", "usage_absorption_2",
    "team_pace10", "opp_pace10", "pace_x_total", "low_total_x_combined_usg",
    "total_minus_225", "blowout_x_combined_usg", "rest_days", "b2b_x_combined_usg",
    "prior_corr", "prior_stat_sd_sum", "prior_ast_share_sum", "prior_tpa_share_sum",
    "prior_fta_rate_sum", "prior_fga_share_sum", "both_starters", "min_sum",
    "pbp_overlap10", "pbp_stagger10",
]
P_TEAM, P_DATE, P_USG, P_PTS, P_AST, P_MIN, P_STARTER, P_AST_SH, P_TPA_SH, P_FGA_SH, P_FTA_R = range(11)


def log(msg: str) -> None:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time()-T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("f550", F550_PATH)
log("F550 helpers imported")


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
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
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


def fee_ceil(price, rate):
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


def bvn_cdf(a, b, rho):
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    sh = a.shape
    aa = a.reshape(-1, 1)
    bb = b.reshape(-1, 1)
    s = 0.5 * rho * (GL_X[None, :] + 1.0)
    w = 0.5 * rho * GL_W[None, :]
    dens = np.exp(-(aa * aa - 2.0 * s * aa * bb + bb * bb) / (2.0 * (1.0 - s * s)))
    dens = dens / (2.0 * np.pi * np.sqrt(1.0 - s * s))
    out = ndtr(aa[:, 0]) * ndtr(bb[:, 0]) + np.sum(dens * w, axis=1)
    return out.reshape(sh)


def t_nodes(nu):
    if nu not in _t_cache:
        shape = nu / 2.0
        x, w = roots_genlaguerre(TL_ORDER, shape - 1.0)
        w = w / gamma(shape)
        _t_cache[nu] = (2.0 * x, w)
    return _t_cache[nu]


def t_cdf(a, b, rho, nu):
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    sh = a.shape
    aa_ = a.reshape(-1, 1)
    bb_ = b.reshape(-1, 1)
    chi2, w = t_nodes(float(nu))
    scale = np.sqrt(chi2 / float(nu))[None, :]
    z = bvn_cdf(aa_ * scale, bb_ * scale, rho)
    out = np.sum(z * w[None, :], axis=1)
    return out.reshape(sh)


def copula_cells(p1, p2, kind, rho, nu=5.0):
    p1 = clip_prob(p1)
    p2 = clip_prob(p2)
    if kind == "gauss":
        a = ndtri(p1)
        b = ndtri(p2)
        p11 = np.clip(bvn_cdf(a, b, rho), 1e-7, 1.0 - 1e-7)
        p00 = np.clip(bvn_cdf(-a, -b, rho), 1e-7, 1.0 - 1e-7)
    else:
        t1 = student_t.ppf(p1, df=nu)
        t2 = student_t.ppf(p2, df=nu)
        p11 = np.clip(t_cdf(t1, t2, rho, nu), 1e-7, 1.0 - 1e-7)
        p00 = np.clip(t_cdf(-t1, -t2, rho, nu), 1e-7, 1.0 - 1e-7)
    p10 = np.clip(p1 - p11, 1e-9, 1.0)
    p01 = np.clip(p2 - p11, 1e-9, 1.0)
    cells = np.column_stack([p11, p10, p01, p00])
    cells = np.clip(cells, 1e-9, 1.0)
    cells = cells / cells.sum(axis=1, keepdims=True)
    return cells


def independent_cells(p1, p2):
    p1 = clip_prob(p1)
    p2 = clip_prob(p2)
    cells = np.column_stack([p1 * p2, p1 * (1 - p2), (1 - p1) * p2, (1 - p1) * (1 - p2)])
    return np.clip(cells, 1e-9, 1.0)


def obs_code_from_y(y1, y2):
    y1 = np.asarray(y1, int)
    y2 = np.asarray(y2, int)
    code = np.full(len(y1), 3, dtype=int)
    code[(y1 == 1) & (y2 == 1)] = 0
    code[(y1 == 1) & (y2 == 0)] = 1
    code[(y1 == 0) & (y2 == 1)] = 2
    return code


def fit_copula(p1, p2, obs_code, kind):
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    obs = np.asarray(obs_code, int)
    rows = np.arange(len(obs))
    best = (0.0, float("inf"), None)
    for rho in RHO_GRID:
        if kind == "gauss":
            cells = copula_cells(p1, p2, "gauss", rho)
            p_act = cells[rows, obs]
            nll = -float(np.mean(np.log(np.clip(p_act, 1e-9, 1.0))))
            if nll < best[1]:
                best = (float(rho), nll, None)
        else:
            for nu in NU_GRID:
                cells = copula_cells(p1, p2, "student_t", rho, nu)
                p_act = cells[rows, obs]
                nll = -float(np.mean(np.log(np.clip(p_act, 1e-9, 1.0))))
                if nll < best[1]:
                    best = (float(rho), float(nll), float(nu))
    return best


class OffsetLogit:
    def __init__(self, C=1.0):
        self.C = C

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
            grad = Xs.T @ (logistic(z) - y) + reg * w
            return loss, grad

        res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.w = np.asarray(res.x, float)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(logistic(offset + Xs @ self.w), 1e-4, 1.0 - 1e-4)


def get_X(df, feats):
    X = df.reindex(columns=feats).to_numpy(float)
    return np.where(np.isfinite(X), X, np.nan)


def build_box_index(pg_all, tg_all):
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_et"] = pg["date_et"].astype(str).str[:10]
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
              "tov", "pf", "oreb", "dreb", "blk", "stl", "starter"]:
        if c not in pg.columns:
            pg[c] = 0.0
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    pg["played"] = pd.to_numeric(pg.get("played", 1), errors="coerce").fillna(0).astype(int)
    pg["team"] = pg["team"].map(F550.norm_team)
    pg["opp"] = pg["opp"].map(F550.norm_team)
    pg = pg[pg["date_ord"].notna() & pg["team"].notna()].copy()
    pg["nn"] = pg.get("nn", pg.get("name", "")).fillna("").astype(str).map(F550.norm_name)
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)

    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_et"] = tg["date_et"].astype(str).str[:10]
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    tg["team"] = tg["team"].map(F550.norm_team)
    tg["opp"] = tg["opp"].map(F550.norm_team)
    tg["pts"] = pd.to_numeric(tg["pts"], errors="coerce")
    tg["pace_est"] = pd.to_numeric(tg["pace_est"], errors="coerce")
    tg = tg[tg["date_ord"].notna() & tg["team"].notna()].copy()

    play = pg[pg["played"] == 1].copy().sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    play["usg_raw"] = play["fga"] + 0.44 * play["fta"] + play["tov"]
    team_usg = play.groupby(["gid", "team"])["usg_raw"].transform("sum").replace(0, np.nan)
    play["usg_share"] = (play["usg_raw"] / team_usg).fillna(0.0)
    team_ast = play.groupby(["gid", "team"])["ast"].transform("sum").replace(0, np.nan)
    play["ast_share"] = (play["ast"] / team_ast).fillna(0.0)
    team_tpa = play.groupby(["gid", "team"])["tpa"].transform("sum").replace(0, np.nan)
    play["tpa_share"] = (play["tpa"] / team_tpa).fillna(0.0)
    team_fga = play.groupby(["gid", "team"])["fga"].transform("sum").replace(0, np.nan)
    play["fga_share"] = (play["fga"] / team_fga).fillna(0.0)
    play["fta_rate"] = (play["fta"] / play["min"].replace(0, np.nan) * 36.0).fillna(0.0)

    player_hist = {}
    for pid, grp in play.groupby("pid", sort=False):
        grp = grp.sort_values(["date_ord", "gid"])
        player_hist[str(pid)] = {
            "date": grp["date_ord"].to_numpy(float),
            "gid": grp["gid"].astype(str).to_numpy(),
            "usg": grp["usg_share"].to_numpy(float),
            "pts": grp["pts"].to_numpy(float),
            "ast": grp["ast"].to_numpy(float),
            "min": grp["min"].to_numpy(float),
            "starter": grp["starter"].to_numpy(float),
            "ast_share": grp["ast_share"].to_numpy(float),
            "tpa_share": grp["tpa_share"].to_numpy(float),
            "fga_share": grp["fga_share"].to_numpy(float),
            "fta_rate": grp["fta_rate"].to_numpy(float),
        }

    pts_map = {(str(r.gid), str(r.team)): float(r.pts) for r in tg.itertuples(index=False)
               if pd.notna(r.pts)}
    tg["opp_pts"] = [pts_map.get((str(r.gid), str(r.opp)), np.nan) for r in tg.itertuples(index=False)]
    team_hist = {}
    tg_idx = {}
    for team, grp in tg.groupby("team", sort=False):
        grp = grp.sort_values(["date_ord", "gid"])
        team_hist[str(team)] = {
            "date": grp["date_ord"].to_numpy(float),
            "gid": grp["gid"].astype(str).to_numpy(),
            "pts": grp["pts"].to_numpy(float),
            "opp_pts": grp["opp_pts"].to_numpy(float),
            "pace": grp["pace_est"].to_numpy(float),
            "opp": grp["opp"].astype(str).to_numpy(),
        }
        for r in grp.itertuples(index=False):
            tg_idx[(str(r.gid), str(r.team))] = (
                str(r.opp), float(r.date_ord), str(r.date_et),
                float(r.pts) if pd.notna(r.pts) else np.nan,
                float(r.opp_pts) if pd.notna(r.opp_pts) else np.nan,
                float(r.pace_est) if pd.notna(r.pace_est) else 100.0,
            )

    play_idx = {}
    for r in play.itertuples(index=False):
        play_idx[(str(r.gid), str(r.pid))] = (
            str(r.team), float(r.date_ord), float(r.usg_share), float(r.pts), float(r.ast),
            float(r.min), float(r.starter), float(r.ast_share), float(r.tpa_share),
            float(r.fga_share), float(r.fta_rate),
        )
    name_pid = {}
    for r in pg.itertuples(index=False):
        name_pid[(str(r.gid), str(r.team), str(r.nn))] = str(r.pid)

    log(f"Box index: play rows={len(play):,}, team rows={len(tg):,}, "
        f"player_hist={len(player_hist)}, team_hist={len(team_hist)}")
    return {
        "pg": pg, "tg": tg, "play": play, "player_hist": player_hist,
        "team_hist": team_hist, "play_idx": play_idx, "tg_idx": tg_idx,
        "name_pid": name_pid,
    }


def _parse_clock(s):
    m = re.search(r"(\d+):(\d+)", str(s))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def _play_elapsed(period, clock):
    rem = _parse_clock(clock)
    try:
        p = int(period)
    except Exception:
        p = 1
    if rem is None:
        return None
    if p <= 4:
        return (p - 1) * 720 + (720 - rem)
    return 2880 + (p - 5) * 300 + (300 - rem)


def parse_pbp_intervals(pg_all):
    starters = {}
    for r in pg_all.itertuples(index=False):
        try:
            played = int(pd.to_numeric(getattr(r, "played", 1), errors="coerce") or 0)
            st = int(pd.to_numeric(getattr(r, "starter", 0), errors="coerce") or 0)
        except Exception:
            continue
        if played == 1 and st == 1:
            starters.setdefault((str(r.gid), F550.norm_team(r.team)), set()).add(str(r.pid))
    files = [(p, "slim") for p in sorted(glob.glob(SLIM_SUMMARY_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(RAW_SUMMARY_GLOB))]
    intervals = {}
    games_seen = set()
    n_ok = 0
    n_sub = 0
    for path, kind in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            tmap = {str(c["id"]): F550.norm_team(c["abbr"])
                    for c in (d.get("competitors") or [])
                    if c.get("id") is not None and c.get("abbr")}
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comps = hdr.get("competitions") or [{}]
            comp = comps[0] if comps else {}
            tmap = {}
            for c in (comp.get("competitors") or []):
                tm = c.get("team") or {}
                if tm.get("id") is not None and tm.get("abbreviation"):
                    tmap[str(tm["id"])] = F550.norm_team(tm["abbreviation"])
            plays = d.get("plays") or []
        if not gid or not tmap or not plays:
            continue
        if not any(starters.get((gid, t)) for t in tmap.values()):
            continue
        n_ok += 1
        games_seen.add(gid)
        state = {t: {pid: 0.0 for pid in starters.get((gid, t), set())} for t in tmap.values()}
        last_elapsed = 0.0
        max_period = 4
        for pl in plays:
            if kind == "slim":
                p = pl.get("p")
                c = pl.get("c")
                typ = str(pl.get("t", ""))
                tid = str(pl.get("tm", ""))
                ath = pl.get("ath") or []
                in_pid = str(ath[0]) if len(ath) > 0 and ath[0] is not None else ""
                out_pid = str(ath[1]) if len(ath) > 1 and ath[1] is not None else ""
            else:
                per = pl.get("period") or {}
                clk = pl.get("clock") or {}
                p = per.get("number") if isinstance(per, dict) else per
                c = clk.get("displayValue") if isinstance(clk, dict) else clk
                typ = str((pl.get("type") or {}).get("text", "") or pl.get("shortDescription", ""))
                tm = pl.get("team")
                tid = str((tm or {}).get("id", "") if isinstance(tm, dict) else (tm or ""))
                parts = pl.get("participants") or []

                def _ath(x):
                    if isinstance(x, dict):
                        return str((x.get("athlete") or {}).get("id", "") or "")
                    return str(x) if x is not None else ""

                in_pid = _ath(parts[0]) if len(parts) > 0 else ""
                out_pid = _ath(parts[1]) if len(parts) > 1 else ""
            if p is not None:
                try:
                    max_period = max(max_period, int(p))
                except Exception:
                    pass
            elapsed = _play_elapsed(p, c)
            if elapsed is None:
                continue
            last_elapsed = max(last_elapsed, float(elapsed))
            if typ != "Substitution":
                continue
            team = tmap.get(str(tid))
            if not team:
                continue
            n_sub += 1
            st = state.setdefault(team, {})
            if out_pid and out_pid in st and st[out_pid] is not None:
                s0 = st[out_pid]
                if elapsed > s0:
                    intervals.setdefault((gid, team, out_pid), []).append((float(s0), float(elapsed)))
                st[out_pid] = None
            if in_pid and (in_pid not in st or st[in_pid] is None):
                st[in_pid] = float(elapsed)
        end_elapsed = 2880.0 if max_period <= 4 else 2880.0 + (max_period - 4) * 300.0
        end_elapsed = max(end_elapsed, last_elapsed)
        for team, st in state.items():
            for pid, s0 in st.items():
                if s0 is not None and end_elapsed > s0:
                    intervals.setdefault((gid, team, pid), []).append((float(s0), float(end_elapsed)))
    log(f"PBP stagger parsed: files_ok={n_ok}, games={len(games_seen)}, subs={n_sub}, "
        f"player_game_intervals={len(intervals)}")
    return intervals


def _overlap_seconds(int1, int2):
    if not int1 or not int2:
        return 0.0
    i = j = 0
    tot = 0.0
    while i < len(int1) and j < len(int2):
        a0, a1 = int1[i]
        b0, b1 = int2[j]
        lo = max(a0, b0)
        hi = min(a1, b1)
        if hi > lo:
            tot += hi - lo
        if a1 < b1:
            i += 1
        else:
            j += 1
    return tot


def pair_features(idx, pid1, pid2, team, opp, date_ord, total_line, abs_spread, market):
    pid1, pid2 = str(pid1), str(pid2)
    team, opp = str(team), str(opp)
    cur_date = float(date_ord)
    ph1 = idx["player_hist"].get(pid1)
    ph2 = idx["player_hist"].get(pid2)
    if ph1 is None or ph2 is None:
        return None
    e1 = int(np.searchsorted(ph1["date"], cur_date, side="left"))
    e2 = int(np.searchsorted(ph2["date"], cur_date, side="left"))
    if e1 < MIN_PRIOR_GAMES or e2 < MIN_PRIOR_GAMES:
        return None
    s1 = slice(max(0, e1 - 10), e1)
    s2 = slice(max(0, e2 - 10), e2)

    def pmean(ph, sl, key):
        v = ph[key][sl]
        v = v[np.isfinite(v)]
        return float(np.mean(v)) if len(v) else 0.0

    def psd(ph, sl, key):
        v = ph[key][sl]
        v = v[np.isfinite(v)]
        return float(np.std(v, ddof=1)) if len(v) >= 2 else 0.0

    usg1 = pmean(ph1, s1, "usg")
    usg2 = pmean(ph2, s2, "usg")
    min1 = pmean(ph1, s1, "min")
    min2 = pmean(ph2, s2, "min")
    min_sd1 = psd(ph1, s1, "min")
    min_sd2 = psd(ph2, s2, "min")
    starter1 = pmean(ph1, s1, "starter")
    starter2 = pmean(ph2, s2, "starter")
    asc1 = pmean(ph1, s1, "ast_share")
    asc2 = pmean(ph2, s2, "ast_share")
    tsh1 = pmean(ph1, s1, "tpa_share")
    tsh2 = pmean(ph2, s2, "tpa_share")
    fsh1 = pmean(ph1, s1, "fga_share")
    fsh2 = pmean(ph2, s2, "fga_share")
    ftr1 = pmean(ph1, s1, "fta_rate")
    ftr2 = pmean(ph2, s2, "fta_rate")
    stat_key = "pts" if market == "pts" else ("ast" if market == "ast" else "pts")
    st1 = pmean(ph1, s1, stat_key)
    st2 = pmean(ph2, s2, stat_key)
    stsd1 = psd(ph1, s1, stat_key)
    stsd2 = psd(ph2, s2, stat_key)
    n_min = float(min(e1, e2, 10))

    th = idx["team_hist"].get(team)
    oh = idx["team_hist"].get(opp)
    if th is None or len(th["date"]) == 0:
        return None
    et = int(np.searchsorted(th["date"], cur_date, side="left"))
    if et < MIN_PRIOR_GAMES:
        return None
    ts = slice(max(0, et - 10), et)

    def tmean(h, sl, key, default=0.0):
        v = h[key][sl]
        v = v[np.isfinite(v)]
        return float(np.mean(v)) if len(v) else default

    team_pts10 = tmean(th, ts, "pts")
    team_def10 = tmean(th, ts, "opp_pts")
    team_pace10 = tmean(th, ts, "pace", 100.0)
    if oh is not None and len(oh["date"]):
        eo = int(np.searchsorted(oh["date"], cur_date, side="left"))
        os_ = slice(max(0, eo - 10), eo)
        opp_pace10 = tmean(oh, os_, "pace", 100.0)
        opp_def10 = tmean(oh, os_, "opp_pts")
        opp_pts10 = tmean(oh, os_, "pts")
    else:
        opp_pace10, opp_def10, opp_pts10 = 100.0, team_pts10, team_pts10

    last_date = float(th["date"][et - 1]) if et >= 1 else cur_date - 7.0
    rest_days = max(1.0, cur_date - last_date)
    b2b = 1.0 if rest_days <= 1.0 else 0.0
    tif = 0.0
    if et >= 3:
        tif = 1.0 if int(np.sum((cur_date - th["date"][max(0, et - 5):et]) <= 3)) >= 2 else 0.0

    abs_slice = slice(max(0, et - 20), et)
    seen_gids = th["gid"][abs_slice]
    s1_abs, s1_pres, s2_abs, s2_pres = [], [], [], []
    corr_x, corr_y = [], []
    for g in seen_gids:
        g = str(g)
        p1 = idx["play_idx"].get((g, pid1))
        p2 = idx["play_idx"].get((g, pid2))
        p1_ok = p1 is not None and p1[P_TEAM] == team
        p2_ok = p2 is not None and p2[P_TEAM] == team
        if p1_ok:
            if p2_ok:
                s1_pres.append(p1[P_USG])
            else:
                s1_abs.append(p1[P_USG])
        if p2_ok:
            if p1_ok:
                s2_pres.append(p2[P_USG])
            else:
                s2_abs.append(p2[P_USG])
        if p1_ok and p2_ok:
            corr_x.append(p1[P_PTS] if stat_key == "pts" else p1[P_AST])
            corr_y.append(p2[P_PTS] if stat_key == "pts" else p2[P_AST])

    def _delta(absent, present):
        if not absent or not present:
            return 0.0
        return float(np.mean(absent) - np.mean(present))

    delta1 = _delta(s1_abs, s1_pres)
    delta2 = _delta(s2_abs, s2_pres)
    if len(corr_x) >= 3 and np.std(corr_x) > 1e-9 and np.std(corr_y) > 1e-9:
        cc = np.corrcoef(corr_x, corr_y)[0, 1]
        prior_corr = float(cc) if np.isfinite(cc) else 0.0
    else:
        prior_corr = 0.0

    last10_gids = th["gid"][ts]
    absent1 = 0
    absent2 = 0
    for g in last10_gids:
        g = str(g)
        p1 = idx["play_idx"].get((g, pid1))
        p2 = idx["play_idx"].get((g, pid2))
        if p1 is None or p1[P_TEAM] != team:
            absent1 += 1
        if p2 is None or p2[P_TEAM] != team:
            absent2 += 1
    n10 = max(len(last10_gids), 1)
    absent1_rate = absent1 / n10
    absent2_rate = absent2 / n10

    pbp_int = idx.get("pbp_intervals", {})
    ov_list, stg_list = [], []
    if pbp_int:
        for g in last10_gids:
            g = str(g)
            i1 = pbp_int.get((g, team, pid1))
            i2 = pbp_int.get((g, team, pid2))
            if not i1 or not i2:
                continue
            on1 = sum(b - a for a, b in i1)
            on2 = sum(b - a for a, b in i2)
            ov = _overlap_seconds(i1, i2)
            ov_list.append(ov / 60.0)
            stg_list.append((on1 + on2 - 2.0 * ov) / 60.0)
    if ov_list:
        pbp_overlap10 = float(np.mean(ov_list))
        pbp_stagger10 = float(np.mean(stg_list))
        pbp_avail = 1.0
    else:
        pbp_overlap10 = np.nan
        pbp_stagger10 = np.nan
        pbp_avail = 0.0

    overlap_proxy = min1 * min2 / 48.0 if min1 > 0 and min2 > 0 else 0.0
    stagger_proxy = max(0.0, min1 + min2 - 2.0 * overlap_proxy)
    combined_usg = usg1 + usg2
    if total_line is None or not np.isfinite(total_line):
        tl_val = np.nan
        low_total_220 = 0.0
        total_minus_225 = np.nan
        low_total_x_usg = np.nan
        pace_x_total = np.nan
    else:
        tl_val = float(total_line)
        low_total_220 = 1.0 if tl_val <= 220.0 else 0.0
        total_minus_225 = tl_val - 225.0
        low_total_x_usg = low_total_220 * combined_usg
        pace_x_total = 0.5 * (team_pace10 + opp_pace10) * tl_val / 100.0
    asp = float(abs_spread) if abs_spread is not None and np.isfinite(abs_spread) else 0.0
    min_cv_sum = ((min_sd1 / max(min1, 1e-6)) if min1 > 0 else 0.0) + \
                 ((min_sd2 / max(min2, 1e-6)) if min2 > 0 else 0.0)
    feats = {
        "combined_usg": combined_usg, "star1_usg": usg1, "star2_usg": usg2,
        "usg_abs_diff": abs(usg1 - usg2), "usg_concentration": combined_usg ** 2,
        "min1": min1, "min2": min2, "min_sum": min1 + min2, "min_cv_sum": min_cv_sum,
        "min_overlap_proxy": overlap_proxy, "stagger_proxy": stagger_proxy,
        "stagger_ratio": stagger_proxy / max(min1 + min2, 1e-6),
        "usage_absorption_1": delta1, "usage_absorption_2": delta2,
        "usage_absorption_sum": delta1 + delta2,
        "teammate_absence_shock": abs(delta1) + abs(delta2),
        "star1_absence_rate10": absent1_rate, "star2_absence_rate10": absent2_rate,
        "prior_corr": prior_corr, "prior_stat_mean1": st1, "prior_stat_mean2": st2,
        "prior_stat_mean_sum": st1 + st2, "prior_stat_sd_sum": stsd1 + stsd2,
        "abs_diff_prior_pts": abs(st1 - st2),
        "prior_ast_share_sum": asc1 + asc2, "prior_tpa_share_sum": tsh1 + tsh2,
        "prior_fga_share_sum": fsh1 + fsh2, "prior_fta_rate_sum": ftr1 + ftr2,
        "both_starters": 1.0 if (starter1 >= 0.5 and starter2 >= 0.5) else 0.0,
        "starter_rate_sum": starter1 + starter2,
        "team_pace10": team_pace10, "opp_pace10": opp_pace10,
        "team_pts10": team_pts10, "team_def10": team_def10,
        "opp_def10": opp_def10, "opp_pts10": opp_pts10,
        "rest_days": rest_days, "b2b": b2b, "three_in_four": tif,
        "total_line": tl_val, "low_total_220": low_total_220,
        "total_minus_225": total_minus_225,
        "low_total_x_combined_usg": low_total_x_usg, "pace_x_total": pace_x_total,
        "abs_spread": asp, "blowout_x_combined_usg": asp * combined_usg,
        "b2b_x_combined_usg": b2b * combined_usg, "prior_n_min": n_min,
        "pbp_overlap10": pbp_overlap10, "pbp_stagger10": pbp_stagger10,
        "pbp_avail": pbp_avail,
    }
    return feats


def load_hist_panel(idx):
    con = duckdb.connect()
    legs = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(season AS VARCHAR) season,
               CAST(date AS VARCHAR) date, lower(trim(entity)) player_key,
               CAST(line AS DOUBLE) line, upper(CAST(side AS VARCHAR)) side,
               CAST(fair AS DOUBLE) fair, CAST(ask AS DOUBLE) ask,
               CAST(hit AS DOUBLE) hit, CAST(alt_dist AS DOUBLE) alt_dist,
               price_source, market
        FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NBA' AND market IN ('pts','ast')
    """).fetchdf()
    audit_legs = {}
    for mk in ("pts", "ast"):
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
            "translated_rows_used": 0,
            "alt_dist_nonzero_used": 0,
        }

    espn = pd.read_csv(ESPN_PATH)
    espn["gid"] = espn["event_id"].astype(str)
    espn["date"] = espn["game_date"].astype(str).str[:10]
    espn = espn[espn["season"].isin(ALL_HIST)].copy()
    espn = espn[~espn["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    espn["home_spread"] = pd.to_numeric(espn["home_spread"], errors="coerce")
    espn["total"] = pd.to_numeric(espn["total"], errors="coerce")
    espn = espn[espn["total"].notna() & espn["home_spread"].notna()].copy()
    espn["abs_spread"] = espn["home_spread"].abs()
    ts_map = {str(r.gid): (float(r.total), float(r.abs_spread)) for r in espn.itertuples(index=False)}

    base_all = con.execute(f"""
        SELECT DISTINCT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
               CAST(season AS VARCHAR) season, CAST(date_et AS VARCHAR) date_et,
               market, player, team, opp, CAST(line AS DOUBLE) line,
               CAST(actual AS DOUBLE) actual, CAST(min_actual AS DOUBLE) min_actual,
               CAST(mean_stat AS DOUBLE) mean_stat
        FROM read_parquet('{BASE_PATH}')
        WHERE market IN ('player_points','player_assists')
          AND season IN ('2023-24','2024-25','2025-26')
    """).fetchdf()
    base_all["team"] = base_all["team"].map(F550.norm_team)
    base_all["opp"] = base_all["opp"].map(F550.norm_team)
    base_all["player_key"] = base_all["player"].astype(str).str.lower().str.strip()
    base_all["date_et"] = base_all["date_et"].astype(str).str[:10]
    base_all = base_all[~base_all["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    base_all = base_all[base_all["min_actual"] > 0].copy()
    base_all["line"] = pd.to_numeric(base_all["line"], errors="coerce")
    base_all["actual"] = pd.to_numeric(base_all["actual"], errors="coerce")
    base_all = base_all[base_all["line"].notna() & base_all["actual"].notna()].copy()

    frames = {}
    audit = {"legs": audit_legs, "markets": {}}
    for mk, base_market in [("pts", "player_points"), ("ast", "player_assists")]:
        base = base_all[base_all["market"] == base_market].copy()
        cm = legs[(legs["market"] == mk) & (legs["price_source"] == "consensus_main") &
                  (legs["side"] == "YES") & (legs["alt_dist"] == 0)].copy()
        cm["gid"] = cm["gid"].astype(str)
        cm["line"] = pd.to_numeric(cm["line"], errors="coerce")
        cm["fair"] = pd.to_numeric(cm["fair"], errors="coerce")
        cm = cm[cm["fair"].between(1e-4, 1 - 1e-4) & cm["line"].notna()].copy()
        base = base.merge(cm[["gid", "player_key", "line", "fair"]].rename(
            columns={"fair": "fair_yes"}), on=["gid", "player_key", "line"], how="inner")
        base = base.sort_values(["gid", "team", "player_key", "line"]).drop_duplicates(
            ["gid", "team", "player_key", "line"], keep="first")
        base["_ms"] = pd.to_numeric(base["mean_stat"], errors="coerce").fillna(-1.0)
        base = base.sort_values(
            ["gid", "team", "line", "_ms", "player_key"],
            ascending=[True, True, False, False, True])
        rows = []
        n_pairs_skip = 0
        n_pairs = 0
        for (gid, team), grp in base.groupby(["gid", "team"], sort=False):
            if len(grp) < 2:
                continue
            top = grp.head(2)
            r1, r2 = top.iloc[0], top.iloc[1]
            gid_s = str(gid)
            if gid_s not in ts_map:
                continue
            total_line, abs_spread = ts_map[gid_s]
            tinfo = idx["tg_idx"].get((gid_s, str(team)))
            if tinfo is None:
                continue
            opp_s, date_ord, date_et = tinfo[0], tinfo[1], tinfo[2]
            if abs(float(r1["actual"]) - float(r1["line"])) < 1e-9 or abs(float(r2["actual"]) - float(r2["line"])) < 1e-9:
                continue
            fp = pair_features(idx, r1["pid"], r2["pid"], team, opp_s, date_ord,
                               total_line, abs_spread, mk)
            if fp is None:
                n_pairs_skip += 1
                continue
            y1 = int(float(r1["actual"]) > float(r1["line"]))
            y2 = int(float(r2["actual"]) > float(r2["line"]))
            oc = int(obs_code_from_y([y1], [y2])[0])
            row = {
                "gid": gid_s, "date": date_et, "date_ord": date_ord,
                "season": str(r1["season"]), "team": str(team), "opp": opp_s,
                "market": mk, "pid1": str(r1["pid"]), "pid2": str(r2["pid"]),
                "player1": str(r1["player"]), "player2": str(r2["player"]),
                "line1": float(r1["line"]), "line2": float(r2["line"]),
                "actual1": float(r1["actual"]), "actual2": float(r2["actual"]),
                "y1": y1, "y2": y2, "obs_code": oc,
                "p1": float(r1["fair_yes"]), "p2": float(r2["fair_yes"]),
                "fair_yes1": float(r1["fair_yes"]), "fair_yes2": float(r2["fair_yes"]),
                "total_line": float(total_line), "abs_spread": float(abs_spread),
            }
            row.update(fp)
            rows.append(row)
            n_pairs += 1
        df = pd.DataFrame(rows)
        frames[mk] = df
        audit["markets"][mk] = {
            "base_rows": int(len(base)), "pairs": int(n_pairs),
            "pairs_skipped_insufficient_prior": int(n_pairs_skip),
            "games": int(df["gid"].nunique()) if len(df) else 0,
            "dates": int(df["date"].nunique()) if len(df) else 0,
            "by_season": df["season"].value_counts().sort_index().to_dict() if len(df) else {},
        }
        log(f"Historical {mk}: pairs={n_pairs}, seasons={audit['markets'][mk]['by_season']}, "
            f"skipped_prior={n_pairs_skip}")
    frames["all"] = pd.concat([frames["pts"], frames["ast"]], ignore_index=True)
    audit["all"] = {
        "pairs": int(len(frames["all"])),
        "games": int(frames["all"]["gid"].nunique()) if len(frames["all"]) else 0,
        "dates": int(frames["all"]["date"].nunique()) if len(frames["all"]) else 0,
        "by_season": frames["all"]["season"].value_counts().sort_index().to_dict() if len(frames["all"]) else {},
    }
    return frames, audit


def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "other": 0, "total_lines": 0}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            counts["total_lines"] += 1
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if not tk:
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                counts[rr] += 1
                res[str(tk)] = 1 if rr == "yes" else 0
            else:
                counts["other"] += 1
    return res, counts


def build_f3(idx):
    res, res_counts = load_results_map()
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
        meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
        cov["settled_et_dates_dec"] = int(meta["date"].nunique())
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
                AND timezone('{ET}', CAST(q.game_start_utc AS TIMESTAMPTZ))::DATE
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
    log(f"F3 global coverage: dates={cov.get('settled_et_dates_dec')} "
        f"sides={cov.get('settled_valid_ticker_sides_dec')} gate={cov.get('full_f3_coverage_gate')} "
        f"err={cov.get('error')}")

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
            AND q.series IN ('KXNBAPTS','KXNBAAST','KXNBATOTAL','KXNBASPREAD','KXNBAGAME')
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    ent["date"] = pd.to_datetime(ent["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ent = ent[(ent["date"] >= "2026-12-01") & (ent["date"] <= "2026-12-31") &
              ~ent["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    ent["team_norm"] = ent["team"].map(F550.norm_team)
    for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "line", "minutes_to_tip"]:
        ent[c] = pd.to_numeric(ent[c], errors="coerce")
    ent["yes_mid"] = 0.5 * (ent["yes_bid"] + ent["yes_ask"])
    ent["no_mid"] = 0.5 * (ent["no_bid"] + ent["no_ask"])
    ent["mid"] = ent["yes_mid"]

    tot = ent[ent["series"] == "KXNBATOTAL"].copy()
    tot["d50"] = (tot["mid"] - 0.5).abs()
    tot = tot.sort_values(["game_key", "d50", "line", "ticker"])
    tot_main = tot.groupby("game_key", as_index=False).head(1).copy()
    total_map = {str(r.game_key): float(r.line) for r in tot_main.itertuples(index=False)
                 if pd.notna(r.line)}

    sp = ent[ent["series"] == "KXNBASPREAD"].copy()
    sp["code"] = sp["ticker"].str.extract(r"-([A-Z]+)\d+$")[0].map(F550.norm_team)
    sp = sp.dropna(subset=["code"]).copy()
    sp["d50"] = (sp["mid"] - 0.5).abs()
    sp = sp.sort_values(["game_key", "code", "d50", "line", "ticker"])
    sp_main = sp.groupby(["game_key", "code"], as_index=False).head(1).copy()
    spread_map = {}
    for r in sp_main.itertuples(index=False):
        spread_map[(str(r.game_key), str(r.code))] = (float(r.line), float(r.mid))
    ml = ent[ent["series"] == "KXNBAGAME"].copy()
    ml["code"] = ml["ticker"].str.extract(r"-([A-Z]+)\d*$")[0].map(F550.norm_team)
    ml = ml.dropna(subset=["code"]).drop_duplicates(["game_key", "code"])
    ml_map = {}
    for r in ml.itertuples(index=False):
        ml_map.setdefault(str(r.game_key), {})[str(r.code)] = float(r.mid)
    abs_spread_map = {}
    for gk, grp in sp_main.groupby("game_key", sort=False):
        gk = str(gk)
        codes = grp["code"].astype(str).tolist()
        ml_d = ml_map.get(gk, {})
        if ml_d:
            fav = max(ml_d, key=ml_d.get)
        elif codes:
            fav = max(codes, key=lambda c: grp.loc[grp["code"] == c, "mid"].max())
        else:
            continue
        if (gk, fav) in spread_map:
            abs_spread_map[gk] = spread_map[(gk, fav)][0]
        else:
            abs_spread_map[gk] = float(grp["line"].max()) if len(grp) else 0.0

    tg = idx["tg"]
    tg26 = tg[tg["season"] == "2026-27"].copy()
    tg26_info = {}
    for r in tg26.itertuples(index=False):
        tg26_info[(str(r.gid), str(r.team))] = (str(r.opp), float(r.date_ord), str(r.date_et))
    box_gids = set(tg26["gid"].astype(str).unique())
    game_gid = {}
    for r in ent.drop_duplicates("game_key").itertuples(index=False):
        game_gid[str(r.game_key)] = str(r.game_id)
    frames = {}
    audit = {"coverage": cov, "series_entries": int(len(ent)),
             "total_games": len(total_map), "spread_games": len(abs_spread_map)}
    for mk, series_name in [("pts", "KXNBAPTS"), ("ast", "KXNBAAST")]:
        rows_in = ent[ent["series"] == series_name].copy()
        rows_in["player_norm"] = rows_in["player"].map(F550.norm_name)
        rows_in["d50"] = (rows_in["mid"] - 0.5).abs()
        rows_in = rows_in.dropna(subset=["team_norm", "player_norm", "game_key", "line"]).copy()
        rows_in = rows_in.sort_values(["game_key", "team_norm", "player_norm", "d50", "line", "ticker"])
        mainp = rows_in.groupby(["game_key", "team_norm", "player_norm"], as_index=False).head(1).copy()
        matched = []
        unmatched = 0
        dnp = 0
        no_box_game = 0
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
            pr = idx["play_idx"].get((gid, pid))
            if pr is None or pr[P_TEAM] != team:
                dnp += 1
                continue
            actual = float(pr[P_PTS] if mk == "pts" else pr[P_AST])
            matched.append({
                "game_key": gk, "game_id": gid, "date": str(r.date), "team": team,
                "player_norm": str(r.player_norm), "player": str(r.player), "pid": str(pid),
                "line": float(r.line), "actual": actual,
                "yes_bid": float(r.yes_bid), "yes_ask": float(r.yes_ask),
                "no_bid": float(r.no_bid), "no_ask": float(r.no_ask),
                "mid": float(r.mid), "minutes_to_tip": float(r.minutes_to_tip),
                "ticker": str(r.ticker),
            })
        mp = pd.DataFrame(matched)
        rows = []
        n_team_games = 0
        n_skip_total = 0
        n_skip_prior = 0
        n_skip_push = 0
        if len(mp):
            for (gk, team), grp in mp.groupby(["game_key", "team"], sort=False):
                if len(grp) < 2:
                    continue
                grp = grp.sort_values(["line", "player_norm"], ascending=[False, True])
                r1, r2 = grp.iloc[0], grp.iloc[1]
                gid = str(r1["game_id"])
                tinfo = tg26_info.get((gid, team))
                if tinfo is None:
                    continue
                opp, date_ord, date_et = tinfo
                tl = total_map.get(str(gk), np.nan)
                if not np.isfinite(tl):
                    n_skip_total += 1
                    continue
                asp = float(abs_spread_map.get(str(gk), 0.0))
                if abs(float(r1["actual"]) - float(r1["line"])) < 1e-9 or abs(float(r2["actual"]) - float(r2["line"])) < 1e-9:
                    n_skip_push += 1
                    continue
                fp = pair_features(idx, r1["pid"], r2["pid"], team, opp, date_ord, tl, asp, mk)
                if fp is None:
                    n_skip_prior += 1
                    continue
                y1 = int(float(r1["actual"]) > float(r1["line"]))
                y2 = int(float(r2["actual"]) > float(r2["line"]))
                oc = int(obs_code_from_y([y1], [y2])[0])
                row = {
                    "gid": gid, "date": date_et, "date_ord": date_ord, "game_key": str(gk),
                    "team": team, "opp": opp, "market": mk,
                    "pid1": str(r1["pid"]), "pid2": str(r2["pid"]),
                    "player1": str(r1["player"]), "player2": str(r2["player"]),
                    "line1": float(r1["line"]), "line2": float(r2["line"]),
                    "actual1": float(r1["actual"]), "actual2": float(r2["actual"]),
                    "y1": y1, "y2": y2, "obs_code": oc,
                    "p1": float(r1["mid"]), "p2": float(r2["mid"]),
                    "p1_yes_mid": float(r1["mid"]), "p2_yes_mid": float(r2["mid"]),
                    "b1_yes": float(r1["yes_bid"]), "a1_yes": float(r1["yes_ask"]),
                    "b1_no": float(r1["no_bid"]), "a1_no": float(r1["no_ask"]),
                    "b2_yes": float(r2["yes_bid"]), "a2_yes": float(r2["yes_ask"]),
                    "b2_no": float(r2["no_bid"]), "a2_no": float(r2["no_ask"]),
                    "s1_yes": float(r1["yes_ask"] - r1["yes_bid"]),
                    "s1_no": float(r1["no_ask"] - r1["no_bid"]),
                    "s2_yes": float(r2["yes_ask"] - r2["yes_bid"]),
                    "s2_no": float(r2["no_ask"] - r2["no_bid"]),
                    "total_line": float(tl), "abs_spread": float(asp),
                }
                row.update(fp)
                rows.append(row)
                n_team_games += 1
        df = pd.DataFrame(rows)
        frames[mk] = df
        audit[mk] = {
            "series_entries": int(len(rows_in)),
            "main_players": int(len(mainp)),
            "matched_players": int(len(mp)),
            "unmatched_players": int(unmatched),
            "dnp_players": int(dnp),
            "no_box_game_players": int(no_box_game),
            "team_games_pairs": int(n_team_games),
            "pairs_skipped_no_total": int(n_skip_total),
            "pairs_skipped_insufficient_prior": int(n_skip_prior),
            "pairs_skipped_push": int(n_skip_push),
            "pairs": int(len(df)),
            "games": int(df["gid"].nunique()) if len(df) else 0,
            "dates": int(df["date"].nunique()) if len(df) else 0,
            "date_list": sorted(df["date"].unique().tolist()) if len(df) else [],
        }
        log(f"F3 {mk}: entries={len(rows_in)}, main_players={len(mainp)}, matched={len(mp)} "
            f"(unmatched={unmatched}, dnp={dnp}), pairs={len(df)}, games={audit[mk]['games']}, "
            f"dates={audit[mk]['dates']}, skipped_prior={n_skip_prior}, skipped_total={n_skip_total}")
    frames["all"] = pd.concat([frames["pts"], frames["ast"]], ignore_index=True)
    audit["all"] = {
        "pairs": int(len(frames["all"])),
        "games": int(frames["all"]["gid"].nunique()) if len(frames["all"]) else 0,
        "dates": int(frames["all"]["date"].nunique()) if len(frames["all"]) else 0,
        "date_list": sorted(frames["all"]["date"].unique().tolist()) if len(frames["all"]) else [],
    }
    return {"frames": frames, "audit": audit, "coverage": cov, "res": res,
            "res_counts": res_counts, "entries": ent}


def eval_pair(y, p_model, p_base, gid, date, seed=0):
    y = np.asarray(y, float)
    p_model = clip_prob(p_model)
    p_base = clip_prob(p_base)
    out = F550.boot_two_metrics(y, p_model, p_base, gid, date, seed=seed, B=B_BOOT)
    out["hit_rate"] = float(np.mean(y))
    out["mean_model"] = float(np.mean(p_model))
    out["mean_base"] = float(np.mean(p_base))
    out["brier_model"] = float(np.mean((p_model - y) ** 2))
    out["logloss_model"] = float(np.mean(-(y * np.log(p_model) + (1 - y) * np.log(1 - p_model))))
    out["brier_base"] = float(np.mean((p_base - y) ** 2))
    out["logloss_base"] = float(np.mean(-(y * np.log(p_base) + (1 - y) * np.log(1 - p_base))))
    return out


def add_formal(formal, market, fold, cell, model, metric, ev, family="PROB", claimable=None):
    d = ev["d_brier"] if metric == "brier" else ev["d_ll"]
    ci_g = ev["ci_gid"]["d_brier"] if metric == "brier" else ev["ci_gid"]["d_ll"]
    ci_d = ev["ci_date"]["d_brier"] if metric == "brier" else ev["ci_date"]["d_ll"]
    p = ev["p_cons"]["d_brier"] if metric == "brier" else ev["p_cons"]["d_ll"]
    formal.append({
        "family": family, "market": market, "fold": fold, "cell": cell, "model": model,
        "metric": metric, "n": int(ev["n"]), "delta": float(d),
        "ci_gid": ci_g, "ci_date": ci_d, "p": p,
        "pass_ci_both_neg": bool((ci_g[0] is not None and ci_g[1] is not None and ci_g[1] < 0) and
                                 (ci_d[0] is not None and ci_d[1] is not None and ci_d[1] < 0)),
        "pass_ci_both_pos": bool((ci_g[0] is not None and ci_g[1] is not None and ci_g[0] > 0) and
                                 (ci_d[0] is not None and ci_d[1] is not None and ci_d[0] > 0)),
        "claimable": claimable,
    })


def fit_models_on_train(tr):
    p1 = tr["p1"].to_numpy(float)
    p2 = tr["p2"].to_numpy(float)
    obs = tr["obs_code"].to_numpy(int)
    rho_g, nll_g, _ = fit_copula(p1, p2, obs, "gauss")
    rho_t, nll_t, nu_t = fit_copula(p1, p2, obs, "student_t")
    cells_g = copula_cells(p1, p2, "gauss", rho_g)
    m_base, m_full = {}, {}
    for cname in TARGET_CELLS:
        ci = CELL_IDX[cname]
        y = (obs == ci).astype(float)
        off = logit_arr(cells_g[:, ci])
        m_base[cname] = OffsetLogit(C=1.0).fit(get_X(tr, BASE_MODEL_FEATS), y, off)
        m_full[cname] = OffsetLogit(C=1.0).fit(get_X(tr, FULL_MODEL_FEATS), y, off)
    return {
        "rho_gauss": float(rho_g), "nll_gauss": float(nll_g),
        "rho_t": float(rho_t), "nu_t": float(nu_t) if nu_t is not None else None,
        "nll_t": float(nll_t), "m_base": m_base, "m_full": m_full,
    }


def predict_models(fit, df):
    p1 = df["p1"].to_numpy(float)
    p2 = df["p2"].to_numpy(float)
    cells_ind = independent_cells(p1, p2)
    cells_g = copula_cells(p1, p2, "gauss", fit["rho_gauss"])
    nu = fit["nu_t"] if fit["nu_t"] is not None else 5.0
    cells_t = copula_cells(p1, p2, "student_t", fit["rho_t"], nu)
    cre_b = cells_g.copy()
    cre_f = cells_g.copy()
    for cname in TARGET_CELLS:
        ci = CELL_IDX[cname]
        off = logit_arr(cells_g[:, ci])
        cre_b[:, ci] = fit["m_base"][cname].predict(get_X(df, BASE_MODEL_FEATS), off)
        cre_f[:, ci] = fit["m_full"][cname].predict(get_X(df, FULL_MODEL_FEATS), off)
    return {"B1_MARKET": cells_ind, "B1_GAUSS": cells_g,
            "B1_STUDENTT": cells_t, "CRE_BASE": cre_b, "CRE_FULL": cre_f}


def eval_models_on_test(te, preds, baseline="B1_MARKET", cells=ALL_CELLS):
    out = {}
    obs = te["obs_code"].to_numpy(int)
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    for cname in cells:
        ci = CELL_IDX[cname]
        y = (obs == ci).astype(float)
        base_p = preds[baseline][:, ci]
        for mname, mat in preds.items():
            pm = mat[:, ci]
            ev = eval_pair(y, pm, base_p, gid, date,
                           seed=SEED + 17 * ci + 3 * len(mname))
            out.setdefault(cname, {})[mname] = ev
    return out


def run_hist_folds(frames, formal):
    results = {}
    for mk in MARKETS:
        panel = frames[mk].copy()
        results[mk] = {}
        for fold in FOLDS:
            fname = fold["name"]
            train_mask = panel["season"].isin(fold["train"]).to_numpy()
            test_mask = (panel["season"] == fold["test"]).to_numpy()
            if train_mask.sum() < 50 or test_mask.sum() < 20:
                results[mk][fname] = {"error": "insufficient_rows",
                                      "n_train": int(train_mask.sum()),
                                      "n_test": int(test_mask.sum())}
                continue
            tr = panel[train_mask].reset_index(drop=True)
            te = panel[test_mask].reset_index(drop=True)
            fit = fit_models_on_train(tr)
            preds = predict_models(fit, te)
            cells_out = eval_models_on_test(te, preds, baseline="B1_MARKET", cells=ALL_CELLS)
            for cname in TARGET_CELLS:
                for mname in MODEL_NAMES:
                    ev = cells_out[cname][mname]
                    add_formal(formal, mk, fname, cname, mname, "brier", ev, family="PROB")
                    add_formal(formal, mk, fname, cname, mname, "logloss", ev, family="PROB")
            results[mk][fname] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "rho_gauss": fit["rho_gauss"], "nll_gauss": fit["nll_gauss"],
                "rho_t": fit["rho_t"], "nu_t": fit["nu_t"], "nll_t": fit["nll_t"],
                "cells": cells_out,
                "meta": {
                    "mean_combined_usg": float(te["combined_usg"].mean()),
                    "mean_low_total_220": float(te["low_total_220"].mean()),
                    "mean_absorption_sum": float(te["usage_absorption_sum"].mean()),
                    "mean_min1": float(te["min1"].mean()), "mean_min2": float(te["min2"].mean()),
                    "mean_stagger_proxy": float(te["stagger_proxy"].mean()),
                },
            }
            b = results[mk][fname]["cells"]["Y1N2"]["B1_MARKET"]["brier_base"]
            g = results[mk][fname]["cells"]["Y1N2"]["B1_GAUSS"]["brier_model"]
            t = results[mk][fname]["cells"]["Y1N2"]["B1_STUDENTT"]["brier_model"]
            fb = results[mk][fname]["cells"]["Y1N2"]["CRE_FULL"]["brier_model"]
            log(f"Hist {mk} {fname}: n_tr={len(tr)} n_te={len(te)} "
                f"rho_g={fit['rho_gauss']:.2f} rho_t={fit['rho_t']:.2f} nu_t={fit['nu_t']} | "
                f"Y1N2 B1={b:.4f} G={g:.4f} T={t:.4f} FULL={fb:.4f}")
    return results


def run_f3_eval(frames, f3_frames, formal):
    results = {}
    for mk in MARKETS:
        train = frames[mk].copy()
        test = f3_frames[mk].copy()
        if len(train) < 50 or len(test) < MIN_CELL_N:
            results[mk] = {"error": "insufficient_rows", "n_train": int(len(train)),
                           "n_test": int(len(test))}
            continue
        fit = fit_models_on_train(train)
        preds = predict_models(fit, test)
        cells_out = eval_models_on_test(test, preds, baseline="B1_MARKET", cells=ALL_CELLS)
        for cname in TARGET_CELLS:
            for mname in MODEL_NAMES:
                ev = cells_out[cname][mname]
                add_formal(formal, mk, "F3", cname, mname, "brier", ev, family="PROB")
                add_formal(formal, mk, "F3", cname, mname, "logloss", ev, family="PROB")
        results[mk] = {
            "n_train": int(len(train)), "n_test": int(len(test)),
            "n_games": int(test["gid"].nunique()), "n_dates": int(test["date"].nunique()),
            "rho_gauss": fit["rho_gauss"], "nll_gauss": fit["nll_gauss"],
            "rho_t": fit["rho_t"], "nu_t": fit["nu_t"], "nll_t": fit["nll_t"],
            "cells": cells_out,
            "meta": {
                "mean_combined_usg": float(test["combined_usg"].mean()),
                "mean_low_total_220": float(test["low_total_220"].mean()),
                "mean_absorption_sum": float(test["usage_absorption_sum"].mean()),
                "mean_min1": float(test["min1"].mean()), "mean_min2": float(test["min2"].mean()),
                "mean_stagger_proxy": float(test["stagger_proxy"].mean()),
            },
            "predictions": {m: preds[m] for m in preds},
        }
        b = results[mk]["cells"]["Y1N2"]["B1_MARKET"]["brier_base"]
        g = results[mk]["cells"]["Y1N2"]["B1_GAUSS"]["brier_model"]
        t = results[mk]["cells"]["Y1N2"]["B1_STUDENTT"]["brier_model"]
        fb = results[mk]["cells"]["Y1N2"]["CRE_FULL"]["brier_model"]
        log(f"F3 {mk}: n={len(test)} dates={test['date'].nunique()} games={test['gid'].nunique()} "
            f"rho_g={fit['rho_gauss']:.2f} rho_t={fit['rho_t']:.2f} nu_t={fit['nu_t']} | "
            f"Y1N2 Kalshi={b:.4f} G={g:.4f} T={t:.4f} FULL={fb:.4f}")
    return results


def run_creative_scan(frames, f3_frames, hist_fits, f3_fits, formal):
    mk = "all"
    summary = {}
    for fold in FOLDS:
        fname = fold["name"]
        panel = frames[mk]
        tr_mask = panel["season"].isin(fold["train"]).to_numpy()
        te_mask = (panel["season"] == fold["test"]).to_numpy()
        if tr_mask.sum() < 50 or te_mask.sum() < 20:
            continue
        tr = panel[tr_mask].reset_index(drop=True)
        te = panel[te_mask].reset_index(drop=True)
        fit = hist_fits.get(mk, {}).get(fname)
        if not fit:
            continue
        cells_tr_g = copula_cells(tr["p1"].to_numpy(float), tr["p2"].to_numpy(float),
                                  "gauss", fit["rho_gauss"])
        cells_te_g = copula_cells(te["p1"].to_numpy(float), te["p2"].to_numpy(float),
                                  "gauss", fit["rho_gauss"])
        for f in CREATIVE_CANDIDATES:
            for cname in TARGET_CELLS:
                ci = CELL_IDX[cname]
                ytr = (tr["obs_code"].to_numpy(int) == ci).astype(float)
                yte = (te["obs_code"].to_numpy(int) == ci).astype(float)
                m = OffsetLogit(C=2.0).fit(get_X(tr, [f]), ytr, logit_arr(cells_tr_g[:, ci]))
                pm = m.predict(get_X(te, [f]), logit_arr(cells_te_g[:, ci]))
                ev = eval_pair(yte, pm, cells_te_g[:, ci], te["gid"].astype(str).to_numpy(),
                               te["date"].astype(str).to_numpy(),
                               seed=SEED + 700 + len(f) + ci)
                key = f"{fname}|{f}|{cname}"
                summary[key] = {
                    "market": mk, "fold": fname, "feature": f, "cell": cname,
                    "n": int(ev["n"]), "delta_brier": float(ev["d_brier"]),
                    "delta_ll": float(ev["d_ll"]),
                    "ci_gid_brier": ev["ci_gid"]["d_brier"],
                    "ci_date_brier": ev["ci_date"]["d_brier"],
                    "ci_gid_ll": ev["ci_gid"]["d_ll"],
                    "ci_date_ll": ev["ci_date"]["d_ll"],
                    "p_brier": ev["p_cons"]["d_brier"], "p_ll": ev["p_cons"]["d_ll"],
                    "p_base": ev["mean_base"], "p_model": ev["mean_model"],
                }
                for metric, key_d in [("brier", "brier"), ("logloss", "ll")]:
                    formal.append({
                        "family": "CREATIVE_UNI", "market": mk, "fold": fname,
                        "cell": cname, "model": f"CRE_UNI_{f}", "metric": metric,
                        "n": int(ev["n"]), "delta": float(ev["d_" + key_d]),
                        "ci_gid": ev["ci_gid"]["d_" + key_d],
                        "ci_date": ev["ci_date"]["d_" + key_d],
                        "p": ev["p_cons"]["d_" + key_d],
                        "pass_ci_both_neg": bool(
                            ev["ci_gid"]["d_" + key_d][1] is not None and
                            ev["ci_date"]["d_" + key_d][1] is not None and
                            ev["ci_gid"]["d_" + key_d][1] < 0 and
                            ev["ci_date"]["d_" + key_d][1] < 0),
                        "pass_ci_both_pos": False,
                    })
    # F3 creative scan against Gaussian copula offset
    panel = frames[mk]
    te = f3_frames[mk]
    fit = f3_fits.get(mk)
    if len(te) >= MIN_CELL_N and fit:
        cells_tr_g = copula_cells(panel["p1"].to_numpy(float), panel["p2"].to_numpy(float),
                                  "gauss", fit["rho_gauss"])
        cells_te_g = copula_cells(te["p1"].to_numpy(float), te["p2"].to_numpy(float),
                                  "gauss", fit["rho_gauss"])
        for f in CREATIVE_CANDIDATES:
            for cname in TARGET_CELLS:
                ci = CELL_IDX[cname]
                ytr = (panel["obs_code"].to_numpy(int) == ci).astype(float)
                yte = (te["obs_code"].to_numpy(int) == ci).astype(float)
                m = OffsetLogit(C=2.0).fit(get_X(panel, [f]), ytr, logit_arr(cells_tr_g[:, ci]))
                pm = m.predict(get_X(te, [f]), logit_arr(cells_te_g[:, ci]))
                ev = eval_pair(yte, pm, cells_te_g[:, ci], te["gid"].astype(str).to_numpy(),
                               te["date"].astype(str).to_numpy(),
                               seed=SEED + 800 + len(f) + ci)
                key = f"F3|{f}|{cname}"
                summary[key] = {
                    "market": mk, "fold": "F3", "feature": f, "cell": cname,
                    "n": int(ev["n"]), "delta_brier": float(ev["d_brier"]),
                    "delta_ll": float(ev["d_ll"]),
                    "ci_gid_brier": ev["ci_gid"]["d_brier"],
                    "ci_date_brier": ev["ci_date"]["d_brier"],
                    "ci_gid_ll": ev["ci_gid"]["d_ll"],
                    "ci_date_ll": ev["ci_date"]["d_ll"],
                    "p_brier": ev["p_cons"]["d_brier"], "p_ll": ev["p_cons"]["d_ll"],
                    "p_base": ev["mean_base"], "p_model": ev["mean_model"],
                }
                for metric, key_d in [("brier", "brier"), ("logloss", "ll")]:
                    formal.append({
                        "family": "CREATIVE_UNI", "market": mk, "fold": "F3",
                        "cell": cname, "model": f"CRE_UNI_{f}", "metric": metric,
                        "n": int(ev["n"]), "delta": float(ev["d_" + key_d]),
                        "ci_gid": ev["ci_gid"]["d_" + key_d],
                        "ci_date": ev["ci_date"]["d_" + key_d],
                        "p": ev["p_cons"]["d_" + key_d],
                        "pass_ci_both_neg": bool(
                            ev["ci_gid"]["d_" + key_d][1] is not None and
                            ev["ci_date"]["d_" + key_d][1] is not None and
                            ev["ci_gid"]["d_" + key_d][1] < 0 and
                            ev["ci_date"]["d_" + key_d][1] < 0),
                        "pass_ci_both_pos": False,
                    })
    log(f"Creative scan entries={len(summary)}")
    return summary


def add_roi_formal(formal, market, cell, model, label, rs, cut):
    if not rs or rs.get("n", 0) == 0:
        return
    formal.append({
        "family": "ROI", "market": market, "fold": "F3", "cell": cell,
        "model": model, "metric": f"roi_{label}", "n": int(rs["n"]),
        "delta": rs["roi_post_fee"], "ci_gid": rs["ci_gid"],
        "ci_date": rs["ci_date"], "p": rs["p_le0_cons"],
        "pass_ci_both_pos": bool(
            rs["ci_gid"][0] is not None and rs["ci_date"][0] is not None and
            rs["ci_gid"][0] > 0 and rs["ci_date"][0] > 0),
        "pass_ci_both_neg": False,
        "claimable": bool(rs["claimable_15plus"]),
        "cut": float(cut), "roi_label": label,
    })


def roi_summary(df, label, seed=0):
    if len(df) == 0:
        return {"label": label, "n": 0, "n_dates": 0, "claimable_15plus": False}
    y = df["y_cell"].to_numpy(float)
    ask = np.clip(df["combo_ask"].to_numpy(float), 0.01, 0.98)
    fee = taker_fee(ask)
    cost = ask + fee
    profit = y - cost
    stats = F550.boot_roi(profit, cost, df["gid"].astype(str).to_numpy(),
                          df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    n_dates = int(df["date"].nunique())
    return {
        "label": label, "n": int(len(df)), "n_dates": n_dates,
        "n_games": int(df["gid"].nunique()),
        "hit_rate": float(np.mean(y)), "mean_ask": float(np.mean(ask)),
        "mean_fee": float(np.mean(fee)), "mean_cost": float(np.mean(cost)),
        "roi_post_fee": stats.get("roi"), "ci_gid": stats.get("ci_gid"),
        "ci_date": stats.get("ci_date"), "p_le0_gid": stats.get("p_le0_gid"),
        "p_le0_date": stats.get("p_le0_date"), "p_le0_cons": stats.get("p_le0_cons"),
        "claimable_15plus": bool(n_dates >= 15 and len(df) >= MIN_ROI_N),
    }


def build_f3_roi_panel(mk, f3_df, preds, model_name, cut):
    rows = []
    for cname in TARGET_CELLS:
        ci = CELL_IDX[cname]
        if cname == "Y1N2":
            valid = ((f3_df["s1_yes"] <= SPREAD_MAX + 1e-9) & (f3_df["b1_yes"] > 0) &
                     (f3_df["a1_yes"] > 0) & (f3_df["a1_yes"] < 1) &
                     (f3_df["s2_no"] <= SPREAD_MAX + 1e-9) & (f3_df["b2_no"] > 0) &
                     (f3_df["a2_no"] > 0) & (f3_df["a2_no"] < 1))
            ask = np.clip(f3_df["a1_yes"].to_numpy(float) *
                          f3_df["a2_no"].to_numpy(float) * cut, 0.01, 0.98)
            y_cell = ((f3_df["y1"].to_numpy(int) == 1) &
                      (f3_df["y2"].to_numpy(int) == 0))
        else:
            valid = ((f3_df["s1_no"] <= SPREAD_MAX + 1e-9) & (f3_df["b1_no"] > 0) &
                     (f3_df["a1_no"] > 0) & (f3_df["a1_no"] < 1) &
                     (f3_df["s2_yes"] <= SPREAD_MAX + 1e-9) & (f3_df["b2_yes"] > 0) &
                     (f3_df["a2_yes"] > 0) & (f3_df["a2_yes"] < 1))
            ask = np.clip(f3_df["a1_no"].to_numpy(float) *
                          f3_df["a2_yes"].to_numpy(float) * cut, 0.01, 0.98)
            y_cell = ((f3_df["y1"].to_numpy(int) == 0) &
                      (f3_df["y2"].to_numpy(int) == 1))
        v = valid.to_numpy()
        sub = f3_df.loc[v].copy().reset_index(drop=True)
        if len(sub) == 0:
            continue
        sub["cell"] = cname
        sub["market"] = mk
        sub["combo_ask"] = ask[v]
        sub["y_cell"] = y_cell[v].astype(float)
        sub["model_p"] = preds[model_name][v, ci]
        rows.append(sub)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def run_f3_roi(f3_frames, f3_evals, winner, hist_frames, formal):
    out = {}
    stag_med = float(np.nanmedian(hist_frames["all"]["stagger_proxy"].to_numpy(float))) \
        if len(hist_frames["all"]) else 18.0
    for mk in MARKETS:
        df = f3_frames[mk]
        fit_res = f3_evals.get(mk, {})
        preds = fit_res.get("predictions") if isinstance(fit_res, dict) else None
        if not preds or len(df) == 0:
            out[mk] = {"error": "no_panel_or_preds"}
            continue
        market_out = {"stagger_median_hist": stag_med, "arms": {}}
        for cut in [RFQ_CUT, 1.0]:
            cut_tag = "H29" if abs(cut - RFQ_CUT) < 1e-9 else "NOCUT"
            rp = build_f3_roi_panel(mk, df, preds, winner, cut)
            if len(rp) == 0:
                continue
            for cname in TARGET_CELLS:
                sub_cell = rp[rp["cell"] == cname]
                if len(sub_cell) == 0:
                    continue
                conds = {
                    "ALL": sub_cell,
                    "HIGH_USG": sub_cell[sub_cell["combined_usg"] >= 0.35],
                    "LOW_TOTAL_220": sub_cell[sub_cell["low_total_220"] >= 0.5],
                    "HIGH_USG_LOW_TOTAL": sub_cell[(sub_cell["combined_usg"] >= 0.35) &
                                                   (sub_cell["low_total_220"] >= 0.5)],
                    "ABSORPTION_POS": sub_cell[sub_cell["usage_absorption_sum"] > 0],
                    "STAGGER_HIGH": sub_cell[sub_cell["stagger_proxy"] > stag_med],
                    "MODEL_EDGE": sub_cell[sub_cell["model_p"] > sub_cell["combo_ask"]],
                }
                for cname2, sub in conds.items():
                    label = f"{cname}_{cname2}"
                    rs = roi_summary(sub, f"{mk}|{winner}|{cut_tag}|{label}",
                                     seed=SEED + 900 + len(mk) + len(label))
                    market_out["arms"][f"{cut_tag}|{label}"] = rs
                    add_roi_formal(formal, mk, cname, winner, label, rs, cut)
        out[mk] = market_out
    return out


def run_shadow_diag():
    try:
        MS = load_mod("maker_fill_simulator", MAKER_SIM)
        raw = pd.read_parquet(SHADOW_SIM)
        out = {"shadow_cache_rows": int(len(raw)), "maker_claim_allowed": False,
               "note": "shadow_sim dates < 15; diagnostic only; no maker ROI/EDGE claim"}
        sh = MS.standardize_shadow_cache(SHADOW_SIM).copy()
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh["gid"] = sh["gid"].astype(str)
        sh["side_l"] = sh["side"].astype(str).str.lower()
        for c in ["spread", "minutes_to_tip", "L_bid", "L_1c", "bid", "ask", "hit"]:
            sh[c] = pd.to_numeric(sh[c], errors="coerce")
        sh = sh[(sh["sport"] == "NBA") &
                (sh["series"].isin(["KXNBAPTS", "KXNBAAST"])) &
                (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0) &
                (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
        out["shadow_filtered_nba_prop_rows"] = int(len(sh))
        out["shadow_dates"] = sorted(sh["slate_date"].dropna().unique().tolist())
        out["shadow_n_dates"] = int(sh["slate_date"].nunique()) if len(sh) else 0
        out["series_counts"] = sh["series"].value_counts().to_dict() if len(sh) else {}
        cells = {}
        for series in ["KXNBAPTS", "KXNBAAST"]:
            for side in ["YES", "NO", "ALL"]:
                sub = sh[sh["series"] == series]
                if side != "ALL":
                    sub = sub[sub["side_l"] == side.lower()]
                key = f"{series}_{side}"
                if len(sub) < 5:
                    cells[key] = {"n": int(len(sub)), "insufficient": True}
                    continue
                co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                      "n_dates": int(sub["slate_date"].nunique())}
                for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c", "L_1c", "fill_1c")]:
                    try:
                        st = MS.cell_stats(sub, lim_col, fill_col, B=min(B_BOOT, 1000),
                                           seed=SEED + 8800, rate=MAKER, include_date=True)
                        if st is not None:
                            pt = st["point"]
                            co[tag] = {k: pt.get(k) for k in
                                       ["n", "n_fill", "fill_rate", "y_all", "y_fill",
                                        "adverse_vs_all", "roi_fill_ceil"] if k in pt}
                    except Exception as e:
                        co[tag] = {"error": str(e)}
                cells[key] = co
        out["cells"] = cells
        log(f"Shadow maker diagnostic: cache={len(raw)} filtered={len(sh)} "
            f"dates={out['shadow_n_dates']} (<15 diagnostic)")
        return out
    except Exception as e:
        return {"error": str(e)}


def run_frozen_eval(dfp, p_model, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind = None
    try:
        if dfp is None or p_model is None or len(dfp) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind
        z = dfp.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y_cell"], errors="coerce").astype(int).to_numpy(),
            "p_market": np.clip(pd.to_numeric(z["combo_ask"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4),
            "p_model": clip_prob(p_model),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        variant = "FBQ658_PRIMARY_F3_OPPOSITE_PAIR_REAL_ASK"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ658_OPPOSITE_PAIR", "--status", "discard",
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
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons",
                          "blocks", "notes"] if k in bj}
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


def build_report(results, formal):
    r = results
    lines = []
    lines.append("# FBQ-658 - FBQ-631 Child #1: Same-team Star1-vs-Star2 usage cannibalization (opposite-side pairs)")
    lines.append("")
    lines.append(f"- Generated: {r['generated_utc']}")
    lines.append(f"- Verdict: **{r['verdict']}**; EDGE={r['EDGE']}; DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}")
    lines.append(f"- Winner model (chosen on historical F1/F2 target-cell brier): `{r['winner']}`")
    lines.append("- Scope: research only; no bets/APIs/live wiring; reads are read-only.")
    lines.append("")
    lines.append("## Mandatory guardrails / data audit")
    lines.append("")
    cov = r["f3_coverage"]
    lines.append(f"- Historical legs audit: `{json.dumps(r['audit']['legs'], sort_keys=True)}`")
    lines.append(f"- Historical pairs: pts={r['audit']['markets']['pts']['pairs']} "
                 f"({r['audit']['markets']['pts']['games']} games, {r['audit']['markets']['pts']['dates']} dates), "
                 f"ast={r['audit']['markets']['ast']['pairs']} "
                 f"({r['audit']['markets']['ast']['games']} games, {r['audit']['markets']['ast']['dates']} dates), "
                 f"all={r['audit']['all']['pairs']}.")
    lines.append(f"- F3 global coverage: settled ET dates in Dec-2026={cov.get('settled_et_dates_dec')}, "
                 f"valid settled ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, "
                 f"multi-date >=15+ gate={cov.get('full_f3_coverage_gate')}; "
                 f"NBA series rows={cov.get('nba_series_rows')}.")
    for mk in ("pts", "ast", "all"):
        a = r["f3_audit"][mk]
        lines.append(f"- F3 {mk}: pairs={a['pairs']}, games={a['games']}, dates={a['dates']}; "
                     f"skipped total={a.get('pairs_skipped_no_total', 0)}, "
                     f"prior={a.get('pairs_skipped_insufficient_prior', 0)}, "
                     f"push={a.get('pairs_skipped_push', 0)}.")
    lines.append(f"- PBP stagger intervals: {json.dumps(r['audit']['pbp'], sort_keys=True)}")
    lines.append("- `translated_main_fair` rows are NEVER used in any ROI/EDGE claim; historical baseline "
                 "uses real-vig `consensus_main` YES fair (fair != ask); F3 uses live Kalshi mid and real asks.")
    lines.append("- Historical Kalshi mid is unavailable, so the strict F1/F2 dual-baseline "
                 "(B1_market_close + Kalshi mid) gate is structurally unavailable; F3 has no B1 historical "
                 "consensus baseline. Reported separately; strict dual-baseline claim=False.")
    lines.append("- Empirical 2-leg NBA RFQ cut unavailable in `real_kalshi_combos.jsonl` (0 records); "
                 f"canonical H29/SLQ-028 cut {RFQ_CUT} with 1.0 sensitivity.")
    lines.append("")
    lines.append("## Fitted copula dependence")
    lines.append("")
    lines.append("| market | fold | n_train | n_test | rho_gauss | NLL_g | rho_t | nu_t | NLL_t |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for mk in ("pts", "ast", "all"):
        for fn in ("F1", "F2"):
            rr = r["hist_eval"].get(mk, {}).get(fn, {})
            if "error" in rr or not rr:
                continue
            lines.append(f"| {mk} | {fn} | {rr['n_train']} | {rr['n_test']} | {fmt(rr['rho_gauss'],3)} | "
                         f"{fmt(rr['nll_gauss'],4)} | {fmt(rr['rho_t'],3)} | {rr.get('nu_t')} | {fmt(rr['nll_t'],4)} |")
        rr = r["f3_eval"].get(mk, {})
        if rr and "error" not in rr:
            lines.append(f"| {mk} | F3 | {rr['n_train']} | {rr['n_test']} | {fmt(rr['rho_gauss'],3)} | "
                         f"{fmt(rr['nll_gauss'],4)} | {fmt(rr['rho_t'],3)} | {rr.get('nu_t')} | {fmt(rr['nll_t'],4)} |")
    lines.append("")
    lines.append("## Historical OOS probability evaluation (F1/F2, B1_market_close = independent consensus_main fair)")
    lines.append("")
    lines.append("Target cells are the opposite-side pairs: Y1N2 = Star1 YES + Star2 NO, N1Y2 = Star1 NO + Star2 YES. "
                 "Negative delta_Brier / delta_logloss beats baseline. `q_bh` is multiplicity-adjusted across all formal tests.")
    lines.append("")
    lines.append("| market | fold | cell | model | n | hit | brier_base | brier_model | dBrier | CI_gid | CI_date | q_BH |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for mk in ("pts", "ast", "all"):
        for fn in ("F1", "F2"):
            rr = r["hist_eval"].get(mk, {}).get(fn, {})
            if "error" in rr or "cells" not in rr:
                continue
            for cell in TARGET_CELLS:
                for m in MODEL_NAMES:
                    ev = rr["cells"][cell][m]
                    fr = r["_formal_lookup"].get(("PROB", mk, fn, cell, m, "brier"))
                    q = fr["q_bh"] if fr else None
                    lines.append(f"| {mk} | {fn} | {cell} | {m} | {ev['n']} | {fmt(ev['hit_rate'],3)} | "
                                 f"{fmt(ev['brier_base'],4)} | {fmt(ev['brier_model'],4)} | {fmt(ev['d_brier'],4)} | "
                                 f"{fmt_ci(ev['ci_gid']['d_brier'])} | {fmt_ci(ev['ci_date']['d_brier'])} | {fmt(q,3)} |")
    lines.append("")
    lines.append("## F3 OOS probability evaluation (Dec-2026 real Kalshi mid baseline, real ask ROI below)")
    lines.append("")
    lines.append("| market | cell | model | n | hit | brier_base | brier_model | dBrier | CI_gid | CI_date | q_BH |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for mk in ("pts", "ast", "all"):
        rr = r["f3_eval"].get(mk, {})
        if not rr or "error" in rr or "cells" not in rr:
            continue
        for cell in TARGET_CELLS:
            for m in MODEL_NAMES:
                ev = rr["cells"][cell][m]
                fr = r["_formal_lookup"].get(("PROB", mk, "F3", cell, m, "brier"))
                q = fr["q_bh"] if fr else None
                lines.append(f"| {mk} | {cell} | {m} | {ev['n']} | {fmt(ev['hit_rate'],3)} | "
                             f"{fmt(ev['brier_base'],4)} | {fmt(ev['brier_model'],4)} | {fmt(ev['d_brier'],4)} | "
                             f"{fmt_ci(ev['ci_gid']['d_brier'])} | {fmt_ci(ev['ci_date']['d_brier'])} | {fmt(q,3)} |")
    lines.append("")
    lines.append("## F3 real-ask opposite-side ROI (winner model, taker fee, clustered bootstrap)")
    lines.append("")
    lines.append(f"`combo_ask = clip(ask_leg1 * ask_leg2 * cut, 0.01, 0.98)`, taker fee `ceil(0.07*p*(1-p)*100)/100`; "
                 f"winner=`{r['winner']}`; H29 cut={RFQ_CUT} primary, 1.0 sensitivity.")
    lines.append("")
    lines.append("| market | cut | cell | condition | n | dates | hit | mean_ask | ROI | CI_gid | CI_date | p_le0 | q_BH |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for mk in ("pts", "ast", "all"):
        ro = r["roi"].get(mk, {})
        arms = ro.get("arms", {}) if isinstance(ro, dict) else {}
        for key, rs in arms.items():
            parts = key.split("|")
            if len(parts) != 2:
                continue
            cut_tag, label = parts
            if cut_tag != "H29":
                continue
            cell, cond = (label.split("_", 1) + [""])[:2] if "_" in label else (label, "ALL")
            # label was built as f"{cname}_{cname2}" where cname2 can contain underscores; recover cname prefix
            if label.startswith("Y1N2_"):
                cell, cond = "Y1N2", label[len("Y1N2_"):]
            elif label.startswith("N1Y2_"):
                cell, cond = "N1Y2", label[len("N1Y2_"):]
            fr = r["_roi_lookup"].get((mk, "H29", label))
            q = fr["q_bh"] if fr else None
            lines.append(f"| {mk} | H29 | {cell} | {cond} | {rs.get('n')} | {rs.get('n_dates')} | "
                         f"{fmt(rs.get('hit_rate'),3)} | {fmt(rs.get('mean_ask'),3)} | "
                         f"{fmt(rs.get('roi_post_fee'),4)} | {fmt_ci(rs.get('ci_gid'))} | "
                         f"{fmt_ci(rs.get('ci_date'))} | {fmt(rs.get('p_le0_cons'),3)} | {fmt(q,3)} |")
    lines.append("")
    lines.append("Sensitivity cut=1.0 (all conditions, compact):")
    lines.append("")
    lines.append("| market | cell | condition | n | dates | ROI | CI_gid | CI_date | p_le0 |")
    lines.append("|---|---|---|---:|---:|---:|---|---|---:|")
    for mk in ("pts", "ast", "all"):
        arms = r["roi"].get(mk, {}).get("arms", {}) if isinstance(r["roi"].get(mk), dict) else {}
        for key, rs in arms.items():
            if not key.startswith("NOCUT|"):
                continue
            label = key.split("|", 1)[1]
            if label.startswith("Y1N2_"):
                cell, cond = "Y1N2", label[len("Y1N2_"):]
            elif label.startswith("N1Y2_"):
                cell, cond = "N1Y2", label[len("N1Y2_"):]
            else:
                cell, cond = "-", label
            lines.append(f"| {mk} | {cell} | {cond} | {rs.get('n')} | {rs.get('n_dates')} | "
                         f"{fmt(rs.get('roi_post_fee'),4)} | {fmt_ci(rs.get('ci_gid'))} | "
                         f"{fmt_ci(rs.get('ci_date'))} | {fmt(rs.get('p_le0_cons'),3)} |")
    lines.append("")
    lines.append("## Creative one-feature scan (offset-logit, C=2) vs Gaussian-copula offset")
    lines.append("")
    cs = r["creative_summary"]
    ranked = sorted(cs.values(), key=lambda z: z.get("delta_brier", 1e9))
    lines.append("| fold | feature | cell | n | dBrier | CI_gid | CI_date | p |")
    lines.append("|---|---|---|---:|---:|---|---|---:|")
    for z in ranked[:15]:
        lines.append(f"| {z['fold']} | {z['feature']} | {z['cell']} | {z['n']} | {fmt(z['delta_brier'],4)} | "
                     f"{fmt_ci(z['ci_gid_brier'])} | {fmt_ci(z['ci_date_brier'])} | {fmt(z['p_brier'],3)} |")
    lines.append("")
    lines.append("## Shadow maker diagnostic (diagnostic only; not a maker claim)")
    lines.append("")
    sd = r["shadow"]
    lines.append(f"- `shadow_sim.parquet` rows={sd.get('shadow_cache_rows')}, filtered NBA PTS/AST rows={sd.get('shadow_filtered_nba_prop_rows')}, "
                 f"slate dates={sd.get('shadow_n_dates')} (<15 required), dates={sd.get('shadow_dates')}.")
    lines.append(f"- {sd.get('note')}")
    if "cells" in sd:
        for k, v in sd["cells"].items():
            if isinstance(v, dict) and "bid" in v:
                lines.append(f"- {k}: n={v.get('n')}, n_games={v.get('n_games')}, n_dates={v.get('n_dates')}, "
                             f"bid={json.dumps(v.get('bid'), sort_keys=True)}, bid1c={json.dumps(v.get('bid1c'), sort_keys=True)}")
    lines.append("")
    lines.append("## Frozen evaluator and blind recompute")
    lines.append("")
    lines.append(f"- Frozen: {json.dumps(r['frozen'], sort_keys=True)}")
    lines.append(f"- Blind: {json.dumps(r['blind'], sort_keys=True)}")
    lines.append("")
    lines.append("## Multiplicity and gate")
    lines.append("")
    lines.append(f"- Formal tests: {r['n_formal']}; BH q<=0.05 & CI-both gates evaluated below.")
    lines.append(f"- Historical probability gate (winner, ALL market, F1+F2, both cells, Brier+logloss, "
                 f"BH q<=0.05): **{r['prob_pass_hist']}**; F3 probability gate: **{r['prob_pass_f3']}**.")
    lines.append(f"- F3 real-ask ROI gate (BH q<=0.05, positive cluster CI): **{r['roi_pass_f3']}**; "
                 f"per-market ROI pass={json.dumps(r['roi_pass_by_market'], sort_keys=True)}.")
    lines.append(f"- Strict dual-baseline available: {r['strict_dual_available']}; strict pass: {r['strict_dual_pass']}.")
    lines.append(f"- Pre-gate pass (hist+F3 prob+ROI, still missing strict dual baseline): {r['pre_gate_pass']}.")
    lines.append(f"- **EDGE={r['EDGE']}**, **DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}**, verdict **{r['verdict']}**. "
                 f"Reason: {r['verdict_reason']}")
    lines.append("")
    lines.append("## Artifacts")
    lines.append("")
    lines.append(f"- Script: `{Path(__file__).name}`")
    lines.append(f"- Report: `{OUT_MD.name}`")
    lines.append(f"- Metrics: `{OUT_JSON.name}`")
    lines.append("")
    return "\n".join(lines)


def append_master(results, formal):
    heading = "## FBQ-658 verified summary"
    try:
        existing = MASTER.read_text()
    except Exception:
        existing = ""
    if heading in existing:
        log("MASTER_FINDINGS already contains FBQ-658 summary; not appending duplicate")
        return False
    p = results["_formal_lookup"].get(("PROB", "all", "F1", "Y1N2", results["winner"], "brier"))
    base = results["hist_eval"].get("all", {}).get("F1", {})
    b1 = base.get("cells", {}).get("Y1N2", {}).get("B1_MARKET", {}) if base else {}
    fb = results["hist_eval"].get("all", {}).get("F2", {}).get("cells", {}).get("Y1N2", {}).get(
        results["winner"], {}) if results["hist_eval"].get("all", {}).get("F2") else {}
    f3 = results["f3_eval"].get("all", {}).get("cells", {}).get("Y1N2", {}).get(
        results["winner"], {}) if results["f3_eval"].get("all") else {}
    roi = results.get("_roi_best_primary") or {}
    lines = [
        heading,
        f"1. FBQ-658 tested Star1-vs-Star2 same-team usage cannibalization via opposite-side pairs on "
        f"pts+ast: historical {results['audit']['all']['pairs']} pairs ({results['audit']['markets']['pts']['pairs']} pts / "
        f"{results['audit']['markets']['ast']['pairs']} ast); F3 Dec-2026 {results['f3_audit']['all']['pairs']} pairs "
        f"over {results['f3_audit']['all']['games']} games / {results['f3_audit']['all']['dates']} ET dates; "
        f"full F3 coverage gate={results['f3_coverage'].get('full_f3_coverage_gate')}.",
        f"2. Fitted Gaussian/Student-t copula dependence was weak/moderate: ALL-market F1 rho_g={fmt(base.get('rho_gauss'),3)} "
        f"F2 rho_g={fmt(results['hist_eval'].get('all',{}).get('F2',{}).get('rho_gauss'),3)} "
        f"F3 rho_g={fmt(results['f3_eval'].get('all',{}).get('rho_gauss'),3)}; winner `{results['winner']}` "
        f"chosen on historical F1/F2 target-cell Brier.",
        f"3. OOS probability: F1 Y1N2 winner Brier {fmt(fb and None,4) if False else fmt(results['hist_eval'].get('all',{}).get('F1',{}).get('cells',{}).get('Y1N2',{}).get(results['winner'],{}).get('brier_model'),4)} "
        f"vs B1 baseline {fmt(b1.get('brier_model'),4)}, F2 {fmt(fb.get('brier_model'),4)} "
        f"vs {fmt(results['hist_eval'].get('all',{}).get('F2',{}).get('cells',{}).get('Y1N2',{}).get('B1_MARKET',{}).get('brier_model'),4)}; "
        f"F3 {fmt(f3.get('brier_model'),4)} vs Kalshi-mid baseline {fmt(f3.get('brier_base'),4)}; "
        f"hist prob gate={results['prob_pass_hist']}, F3 prob gate={results['prob_pass_f3']}.",
        f"4. F3 real-ask ROI (winner, taker fee, H29 cut {RFQ_CUT}, 1.0 sensitivity): best ALL-market arm "
        f"ROI={fmt(roi.get('roi_post_fee'),4)} CI_gid={fmt_ci(roi.get('ci_gid'))} CI_date={fmt_ci(roi.get('ci_date'))} "
        f"p_le0={fmt(roi.get('p_le0_cons'),3)} n={roi.get('n')} dates={roi.get('n_dates')}; ROI gate={results['roi_pass_f3']} "
        f"(maker shadow diagnostic only, {results['shadow'].get('shadow_n_dates')} dates <15).",
        f"5. Verdict **{results['verdict']}** (EDGE={results['EDGE']}, DEPLOYABLE_FIX={results['DEPLOYABLE_FIX']}): "
        f"{results['verdict_reason']}. Formal tests={results['n_formal']}, frozen={results['frozen'].get('metrics')}, "
        f"blind={results['blind'].get('result') if isinstance(results['blind'], dict) else None}; artifacts "
        f"`{OUT_JSON.name}` / `{OUT_MD.name}`; no live wiring, no translated_main_fair ROI.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("Appended 5-line FBQ-658 summary to MASTER_FINDINGS.md")
    return True


def main():
    pg_all = F550.load_combined_box()[0]
    tg_all = F550.load_combined_box()[1]
    idx = build_box_index(pg_all, tg_all)
    idx["pbp_intervals"] = parse_pbp_intervals(pg_all)
    pbp_audit = {
        "n_intervals_keys": int(len(idx["pbp_intervals"])),
        "n_games": int(len({k[0] for k in idx["pbp_intervals"]})),
        "sample_gids": sorted({k[0] for k in idx["pbp_intervals"]})[:3],
    }
    hist_frames, hist_audit = load_hist_panel(idx)
    hist_audit["pbp"] = pbp_audit
    f3_obj = build_f3(idx)
    f3_frames = f3_obj["frames"]
    log("Loaded historical and F3 panels")

    formal = []
    hist_evals = run_hist_folds(hist_frames, formal)
    f3_evals = run_f3_eval(hist_frames, f3_frames, formal)
    log(f"Formal rows after PROB eval: {len(formal)}")

    scores = {}
    for m in MODEL_NAMES:
        vals = []
        for fn in ("F1", "F2"):
            rr = hist_evals.get("all", {}).get(fn, {})
            if "cells" not in rr:
                continue
            for cell in TARGET_CELLS:
                ev = rr["cells"][cell].get(m)
                if ev:
                    vals.append(float(ev["d_brier"]))
        scores[m] = float(np.mean(vals)) if vals else 0.0
    winner = min(scores, key=scores.get)
    log(f"Winner by hist F1/F2 all target-cell mean dBrier: {winner} scores={scores}")

    creative_summary = run_creative_scan(hist_frames, f3_frames, hist_evals, f3_evals, formal)
    roi = run_f3_roi(f3_frames, f3_evals, winner, hist_frames, formal)
    shadow = run_shadow_diag()
    frozen = {"note": "skipped"}
    blind = {"result": "skipped"}
    primary_roi = build_f3_roi_panel("all", f3_frames["all"], f3_evals["all"]["predictions"],
                                     winner, RFQ_CUT) if "predictions" in f3_evals.get("all", {}) else None
    if primary_roi is not None and len(primary_roi) >= 40:
        frozen, blind = run_frozen_eval(primary_roi, primary_roi["model_p"].to_numpy(float),
                                        f"F3_OOS_{winner}")
    else:
        frozen = {"note": "insufficient primary panel", "rows": int(len(primary_roi)) if primary_roi is not None else 0}

    ps = [np.nan if rr.get("p") is None else float(rr["p"]) for rr in formal]
    qbh = F550.bh_adjust(ps)
    qholm = F550.holm_adjust(ps)
    for rr, qb, qh in zip(formal, qbh, qholm):
        rr["q_bh"] = None if not np.isfinite(qb) else float(qb)
        rr["q_holm"] = None if not np.isfinite(qh) else float(qh)
        if rr["family"] == "ROI":
            rr["pass_bh"] = bool(rr.get("claimable") and qb <= 0.05 and rr.get("pass_ci_both_pos"))
            rr["pass_holm"] = bool(rr.get("claimable") and qh <= 0.05 and rr.get("pass_ci_both_pos"))
        else:
            rr["pass_bh"] = bool(rr.get("pass_ci_both_neg") and qb <= 0.05)
            rr["pass_holm"] = bool(rr.get("pass_ci_both_neg") and qh <= 0.05)

    prob_rows = [rr for rr in formal if rr["family"] in ("PROB", "CREATIVE_UNI")]
    roi_rows = [rr for rr in formal if rr["family"] == "ROI"]
    need_hist = {(fn, cell, metric) for fn in ("F1", "F2") for cell in TARGET_CELLS
                 for metric in ("brier", "logloss")}
    have_hist = {(rr["fold"], rr["cell"], rr["metric"]) for rr in prob_rows
                 if rr["market"] == "all" and rr["model"] == winner and
                 rr["fold"] in ("F1", "F2") and rr["pass_bh"]}
    prob_pass_hist = need_hist.issubset(have_hist)
    need_f3 = {(cell, metric) for cell in TARGET_CELLS for metric in ("brier", "logloss")}
    have_f3 = {(rr["cell"], rr["metric"]) for rr in prob_rows
               if rr["market"] == "all" and rr["model"] == winner and
               rr["fold"] == "F3" and rr["pass_bh"]}
    prob_pass_f3 = need_f3.issubset(have_f3)

    roi_h29_all = [rr for rr in roi_rows if rr["market"] == "all" and
                   abs(rr.get("cut", 0) - RFQ_CUT) < 1e-9 and rr["pass_bh"]]
    roi_pass_f3 = len(roi_h29_all) > 0
    roi_pass_by_market = {}
    for mk in ("pts", "ast", "all"):
        pass_r = [rr for rr in roi_rows if rr["market"] == mk and
                  abs(rr.get("cut", 0) - RFQ_CUT) < 1e-9 and rr["pass_bh"]]
        roi_pass_by_market[mk] = bool(len(pass_r) > 0)
    strict_dual_available = False
    strict_dual_pass = False
    pre_gate_pass = bool(prob_pass_hist and prob_pass_f3 and roi_pass_f3)
    edge = bool(strict_dual_available and strict_dual_pass)
    deployable = bool(strict_dual_available and strict_dual_pass and edge)
    verdict = "EDGE" if edge else "NO EDGE"
    if edge:
        reason = "strict dual-baseline + ROI gate passed"
    else:
        reason = ("strict dual-baseline unavailable (historical Kalshi mid absent; F3 B1 consensus "
                  "close absent); pre_gate_pass=%s" % pre_gate_pass)

    results = {
        "study": STUDY,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "verdict_reason": reason,
        "pre_gate_pass": pre_gate_pass,
        "strict_dual_available": strict_dual_available,
        "strict_dual_pass": strict_dual_pass,
        "prob_pass_hist": bool(prob_pass_hist),
        "prob_pass_f3": bool(prob_pass_f3),
        "roi_pass_f3": bool(roi_pass_f3),
        "roi_pass_by_market": roi_pass_by_market,
        "winner": winner,
        "winner_scores": scores,
        "n_formal": len(formal),
        "config": {
            "seed": SEED, "B_boot": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "spread_max": SPREAD_MAX, "rfq_cut": RFQ_CUT,
            "folds": FOLDS, "nov_excl": sorted(NOV_EXCL),
            "target_cells": TARGET_CELLS,
            "model_names": MODEL_NAMES,
            "base_feats": BASE_MODEL_FEATS, "cre_feats": CRE_MODEL_FEATS,
            "creative_candidates": CREATIVE_CANDIDATES,
        },
        "audit": hist_audit,
        "f3_coverage": f3_obj["coverage"],
        "f3_audit": f3_obj["audit"],
        "hist_eval": hist_evals,
        "f3_eval": {k: {kk: vv for kk, vv in v.items() if kk != "predictions"}
                    for k, v in f3_evals.items()},
        "creative_summary": creative_summary,
        "roi": roi,
        "shadow": shadow,
        "frozen": frozen,
        "blind": blind,
        "formal": formal,
        "formal_summary": {
            "n": len(formal),
            "pass_bh": int(sum(1 for rr in formal if rr.get("pass_bh"))),
            "pass_holm": int(sum(1 for rr in formal if rr.get("pass_holm"))),
            "by_family": {fam: sum(1 for rr in formal if rr["family"] == fam)
                          for fam in sorted({rr["family"] for rr in formal})},
        },
        "_formal_lookup": {("PROB", rr["market"], rr["fold"], rr["cell"], rr["model"], rr["metric"]): rr
                           for rr in formal if rr["family"] == "PROB"},
        "_roi_lookup": {},
        "_roi_best_primary": None,
    }
    for rr in formal:
        if rr["family"] == "ROI":
            key = (rr["market"], "H29" if abs(rr["cut"] - RFQ_CUT) < 1e-9 else "NOCUT",
                   rr.get("roi_label"))
            results["_roi_lookup"][key] = rr
    roi_all_rows = [rs for rs in roi.get("all", {}).get("arms", {}).items()
                    if rs[0].startswith("H29|")]
    if roi_all_rows:
        best = max(roi_all_rows, key=lambda kv: (kv[1].get("roi_post_fee") if kv[1].get("roi_post_fee") is not None else -1e9))
        results["_roi_best_primary"] = best[1]

    json.dump(sanitize(results), open(OUT_JSON, "w"), indent=2, sort_keys=True, default=str)
    log(f"Wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")

    md = build_report(results, formal)
    OUT_MD.write_text(md)
    log(f"Wrote {OUT_MD.name} ({OUT_MD.stat().st_size/1024:.1f} KB)")

    append_master(results, formal)
    log(f"Done. verdict={verdict} EDGE={edge} DEPLOYABLE={deployable} winner={winner} "
        f"prob_hist={prob_pass_hist} prob_f3={prob_pass_f3} roi_f3={roi_pass_f3} "
        f"formal={len(formal)} pass_bh={results['formal_summary']['pass_bh']}")
    print(json.dumps({
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "winner": winner, "prob_pass_hist": bool(prob_pass_hist),
        "prob_pass_f3": bool(prob_pass_f3), "roi_pass_f3": bool(roi_pass_f3),
        "n_formal": len(formal), "pass_bh": results["formal_summary"]["pass_bh"],
        "frozen": frozen, "blind": blind,
    }, indent=2, default=str))


if __name__ == "__main__":
    main()

