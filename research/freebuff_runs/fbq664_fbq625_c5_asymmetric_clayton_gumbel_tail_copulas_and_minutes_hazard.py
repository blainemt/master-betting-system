#!/usr/bin/env python3
"""FBQ-664: FBQ-625 Child #5: Asymmetric Tail Copula Shootout
(Gumbel Upper-Tail for OO vs Clayton Lower-Tail + Minutes-Survival Hazard for UU)
on NBA Same-Player SGPs.

Research only. Read-only inputs. No SQLite opened/written, no bets/APIs/secrets,
no live wiring, no git commit/push. Writes only under research/freebuff_runs/.

Models (all use causal real-vig market marginals; tail structure is the only
model-specific component):
- IND_PROD: independent product pA*pB (benchmark).
- STUDENT_T: symmetric Student-t copula (FBQ-625 COP_T4 benchmark).
- GUMBEL: Gumbel upper-tail copula (theta>=1; OO upper-tail dependence).
- CLAYTON: Clayton lower-tail copula (theta>0; UU lower-tail dependence).
- ROTCLAY: 180-deg rotated Clayton (upper-tail dependence).
- MH_MIX: Minutes-Survival Hazard Mixture: base Gumbel (OO) / Clayton (UU)
  mixed with an elevated-margin hazard regime driven by strictly prior
  P(min<20), with lambda/kappa fitted on train fold only.

Cells: 4 same-player pair types x 2 sides (OO/UU) =
same_{pts_tpm,pts_ast,pts_reb,reb_ast}_{oo,uu}.

Guardrails (CoS-064): translated_main_fair banned (used=0); ET slate_date;
Nov 28-29 excluded; DNP excluded; F3 15+ ET dates / 23k+ legs; exact ceil taker
fees; maker fill-conditional diagnostic only (<15 ET dates).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import gammaln, ndtri, ndtr, stdtrit, stdtr

T0 = time.time()
STUDY = "FBQ-664"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq664_fbq625_c5_asymmetric_clayton_gumbel_tail_copulas_and_minutes_hazard"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
TMP_PREDS = HERE / "_fbq664_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq664_tmp_claim.json"
TMP_EVAL = HERE / "_fbq664_tmp_eval.json"

SEED = 6642026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
RFQ_CUT_CONST = 1.0854
C_UNI = 0.50
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
BANNED_SOURCE = "translated_main_fair"

PAIR_CELLS = [
    ("pts", "tpm", "same_pts_tpm"),
    ("pts", "ast", "same_pts_ast"),
    ("pts", "reb", "same_pts_reb"),
    ("reb", "ast", "same_reb_ast"),
]
CELLS = [f"{base}_{suf}" for _, _, base in PAIR_CELLS for suf in ("oo", "uu")]
ALL_MODELS = ["IND_PROD", "STUDENT_T", "GUMBEL", "CLAYTON", "ROTCLAY", "MH_MIX"]
NEW_MODELS = ["GUMBEL", "CLAYTON", "ROTCLAY", "MH_MIX"]

FEAT_COLS = [
    "prior_min_mean", "prior_min_sd", "prior_min_cv", "prior_pmin_lt20",
    "prior_pmin_lt24", "prior_foul36", "prior_pf4_rate", "prior_start_rate",
    "prior_pts_mean", "prior_reb_mean", "prior_ast_mean", "prior_tpm_mean",
    "prior_team_blowout", "prior_team_pace",
]
CREATIVE_FEATS = [
    "min_hazard_joint", "min_lt24_joint", "min_cv_mean", "foul_rate_mean",
    "blowout_rate_max", "blowout_x_minhazard", "starter_rate",
    "usage_x_minhazard",
]
GL_T, GL_W = np.polynomial.legendre.leggauss(24)
GL_T = 0.5 * (GL_T + 1.0)
GL_W = 0.5 * GL_W


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = _load_mod("fbq550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F622 = _load_mod("fbq622", HERE / "fbq622_containment_sgp_vs_rfq.py")
FEE = F550.taker_fee
OFFSET_LOGIT = F550.OffsetLogit


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return safe_json(o.item())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, Path):
        return str(o)
    return o


def fmt(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    if pct:
        return f"{100.0*x:+.{nd}f}%"
    return f"{x:+.{nd}f}"


def fmt_ci(ci, nd=4, pct=False):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    try:
        a, b = float(ci[0]), float(ci[1])
    except Exception:
        return "n/a"
    if not (np.isfinite(a) and np.isfinite(b)):
        return "n/a"
    if pct:
        return f"[{100*a:+.{nd}f}%, {100*b:+.{nd}f}%]"
    return f"[{a:+.{nd}f}, {b:+.{nd}f}]"


# ---------------------------------------------------------------------------
# Copulas: joint lower C(u,v)=P(U<=u,V<=v) and upper survival S(u,v)=P(U>u,V>v)
# ---------------------------------------------------------------------------
def clip_p(p):
    return np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)


def gumbel_C(u, v, theta):
    u = np.clip(u, 1e-9, 1.0 - 1e-9)
    v = np.clip(v, 1e-9, 1.0 - 1e-9)
    th = max(float(theta), 1.0)
    if th <= 1.000001:
        return u * v
    a = (-np.log(u)) ** th
    b = (-np.log(v)) ** th
    return np.exp(-((a + b) ** (1.0 / th)))


def gumbel_S(u, v, theta):
    return np.clip(1.0 - u - v + gumbel_C(u, v, theta), 0.0, 1.0)


def clayton_C(u, v, theta):
    u = np.clip(u, 1e-9, 1.0 - 1e-9)
    v = np.clip(v, 1e-9, 1.0 - 1e-9)
    th = max(float(theta), 1e-4)
    if th <= 1e-3:
        return u * v
    return (u ** (-th) + v ** (-th) - 1.0) ** (-1.0 / th)


def clayton_S(u, v, theta):
    return np.clip(1.0 - u - v + clayton_C(u, v, theta), 0.0, 1.0)


def rotclay_C(u, v, theta):
    return np.clip(u + v - 1.0 + clayton_C(1.0 - u, 1.0 - v, theta), 0.0, 1.0)


def t_surv(u, v, rho, df=4.0):
    """P(U>u, V>v) for bivariate Student-t copula."""
    u = np.asarray(u, float)
    v = np.asarray(v, float)
    shape = np.broadcast_shapes(u.shape, v.shape)
    u = np.broadcast_to(u, shape).ravel()
    v = np.broadcast_to(v, shape).ravel()
    rho = np.broadcast_to(np.asarray(rho, float), shape).ravel()
    out = np.zeros(u.size)
    out = np.where(v <= 0, 1.0 - u, out)
    out = np.where(u <= 0, 1.0 - v, out)
    out = np.where((u >= 1) | (v >= 1), 0.0, out)
    act = (u > 0) & (v > 0) & (u < 1) & (v < 1)
    if np.any(act):
        ua = u[act]
        va = v[act]
        ra = np.clip(rho[act], -0.85, 0.85)
        L = 10.0
        a = stdtrit(df, np.clip(ua, 1e-12, 1.0 - 1e-12))
        b = stdtrit(df, np.clip(va, 1e-12, 1.0 - 1e-12))
        cst = math.exp(gammaln((df + 1.0) / 2.0) - gammaln(df / 2.0)) / math.sqrt(df * math.pi)
        res = np.empty(ua.size)
        chunk = 6000
        for i in range(0, ua.size, chunk):
            ai = a[i:i + chunk]
            bi = b[i:i + chunk]
            ri = ra[i:i + chunk]
            x = ai[:, None] + L * GL_T[None, :]
            pdf = cst * (1.0 + x * x / df) ** (-(df + 1.0) / 2.0)
            scale = np.sqrt(np.maximum((df + x * x) * (1.0 - ri[:, None] ** 2) / (df + 1.0), 1e-8))
            cond = stdtr(df + 1.0, (ri[:, None] * x - bi[:, None]) / scale)
            res[i:i + chunk] = L * ((pdf * cond) @ GL_W)
        out[act] = np.clip(res, 0.0, 1.0)
    return out.reshape(shape)


def tau_to_rho(tau):
    tau = np.clip(np.asarray(tau, float), -0.8, 0.8)
    return np.sin(math.pi * tau / 2.0)


def predict_family(fam, pA, pB, side, par, h=None):
    pA = clip_p(pA)
    pB = clip_p(pB)
    if fam == "IND_PROD":
        return clip_p(pA * pB)
    if fam == "STUDENT_T":
        return clip_p(t_surv(1.0 - pA, 1.0 - pB, float(par)))
    theta = par.get("theta") if isinstance(par, dict) else float(par)
    if fam == "GUMBEL":
        if side == "oo":
            return clip_p(gumbel_S(1.0 - pA, 1.0 - pB, theta))
        return clip_p(gumbel_C(pA, pB, theta))
    if fam == "CLAYTON":
        if side == "oo":
            return clip_p(clayton_S(1.0 - pA, 1.0 - pB, theta))
        return clip_p(clayton_C(pA, pB, theta))
    if fam == "ROTCLAY":
        if side == "oo":
            return clip_p(clayton_C(pA, pB, theta))
        return clip_p(rotclay_C(pA, pB, theta))
    if fam == "MH_MIX":
        base = "GUMBEL" if side == "oo" else "CLAYTON"
        p_base = predict_family(base, pA, pB, side, {"theta": theta})
        if h is None:
            h = np.zeros_like(pA)
        h = np.clip(np.asarray(h, float), 0.0, 1.0)
        lam = float(par.get("lam", 1.0))
        kap = float(par.get("kappa", 0.5))
        hpair = np.clip(lam * (1.0 - (1.0 - h) * (1.0 - h)), 0.0, 1.0)
        pA_h = np.clip(pA + (1.0 - pA) * kap * h, 1e-5, 1.0 - 1e-5)
        pB_h = np.clip(pB + (1.0 - pB) * kap * h, 1e-5, 1.0 - 1e-5)
        q_haz = predict_family(base, pA_h, pB_h, side, {"theta": theta})
        return clip_p((1.0 - hpair) * p_base + hpair * q_haz)
    raise ValueError(fam)


def _logloss(y, p):
    p = clip_p(p)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


GUMBEL_GRID = [1.0, 1.03, 1.06, 1.10, 1.15, 1.20, 1.30, 1.40, 1.55, 1.70, 1.90, 2.20, 2.60, 3.20]
CLAYTON_GRID = [0.02, 0.05, 0.10, 0.18, 0.28, 0.40, 0.55, 0.75, 1.00, 1.35, 1.80, 2.50, 3.50]
TAU_GRID = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.47, 0.55, 0.63]


def fit_family(fam, pA, pB, y, side, h=None):
    pA = clip_p(pA)
    pB = clip_p(pB)
    y = np.asarray(y, float)
    if fam == "IND_PROD":
        return {}
    if fam == "STUDENT_T":
        best = (1e9, 0.0)
        for tau in TAU_GRID:
            rho = float(tau_to_rho(tau))
            ll = _logloss(y, t_surv(1.0 - pA, 1.0 - pB, rho))
            if ll < best[0]:
                best = (ll, rho)
        return float(best[1])
    if fam in ("GUMBEL", "CLAYTON", "ROTCLAY"):
        grid = GUMBEL_GRID if fam == "GUMBEL" else CLAYTON_GRID
        best = (1e9, grid[0])
        for th in grid:
            ll = _logloss(y, predict_family(fam, pA, pB, side, {"theta": th}))
            if ll < best[0]:
                best = (ll, th)
        return float(best[1])
    if fam == "MH_MIX":
        base = "GUMBEL" if side == "oo" else "CLAYTON"
        grid = GUMBEL_GRID if base == "GUMBEL" else CLAYTON_GRID
        best_th = (1e9, grid[0])
        for th in grid:
            ll = _logloss(y, predict_family(base, pA, pB, side, {"theta": th}))
            if ll < best_th[0]:
                best_th = (ll, th)
        theta = float(best_th[1])
        if h is None:
            h = np.full_like(pA, 0.10)
        h = np.clip(np.asarray(h, float), 0.0, 1.0)
        best = (1e9, 1.0, 0.0)
        for lam in [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0]:
            for kap in [0.0, 0.25, 0.5, 0.75, 1.0]:
                par = {"theta": theta, "lam": lam, "kappa": kap}
                ll = _logloss(y, predict_family("MH_MIX", pA, pB, side, par, h=h))
                if ll < best[0]:
                    best = (ll, float(lam), float(kap))
        return {"theta": theta, "lam": best[1], "kappa": best[2],
                "base": base, "fit_ll": float(best[0])}
    raise ValueError(fam)


# ---------------------------------------------------------------------------
# Causal prior box/team features (strictly prior games; ET date_et)
# ---------------------------------------------------------------------------
def _prior_roll(df, grp, col, win=10, minp=3):
    s = df.groupby(grp, sort=False)[col].shift(1)
    r = s.groupby(df[grp], sort=False).rolling(win, min_periods=minp).mean()
    return r.reset_index(level=0, drop=True).sort_index()


def _prior_roll_std(df, grp, col, win=10, minp=3):
    s = df.groupby(grp, sort=False)[col].shift(1)
    r = s.groupby(df[grp], sort=False).rolling(win, min_periods=minp).std()
    return r.reset_index(level=0, drop=True).sort_index()


def build_causal_features(pg_all, tg_all):
    pg = pg_all[pg_all["played"].fillna(0).astype(float) > 0.5].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "pf", "starter"]:
        if c not in pg.columns:
            pg[c] = np.nan
        pg[c] = pd.to_numeric(pg[c], errors="coerce")
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_et"] = pg["date_et"].astype(str).str[:10]
    pg = pg.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    pg["_min_lt20"] = (pg["min"] < 20).astype(float)
    pg["_min_lt24"] = (pg["min"] < 24).astype(float)
    pg["_pf36"] = np.where(pg["min"] > 0, pg["pf"] * 36.0 / pg["min"].replace(0, np.nan), 0.0)
    pg["_pf4"] = (pg["pf"] >= 4).astype(float)
    pg["_start"] = pd.to_numeric(pg["starter"], errors="coerce").fillna(0.0)
    pg["prior_min_mean"] = _prior_roll(pg, "pid", "min")
    pg["prior_min_sd"] = _prior_roll_std(pg, "pid", "min")
    pg["prior_min_cv"] = pg["prior_min_sd"] / np.maximum(pg["prior_min_mean"].fillna(0.0), 1.0)
    pg["prior_pmin_lt20"] = _prior_roll(pg, "pid", "_min_lt20")
    pg["prior_pmin_lt24"] = _prior_roll(pg, "pid", "_min_lt24")
    pg["prior_foul36"] = _prior_roll(pg, "pid", "_pf36")
    pg["prior_pf4_rate"] = _prior_roll(pg, "pid", "_pf4")
    pg["prior_start_rate"] = _prior_roll(pg, "pid", "_start")
    pg["prior_pts_mean"] = _prior_roll(pg, "pid", "pts")
    pg["prior_reb_mean"] = _prior_roll(pg, "pid", "reb")
    pg["prior_ast_mean"] = _prior_roll(pg, "pid", "ast")
    pg["prior_tpm_mean"] = _prior_roll(pg, "pid", "tpm")

    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].astype(str)
    tg["opp"] = tg["opp"].astype(str)
    tg["pts"] = pd.to_numeric(tg.get("pts"), errors="coerce")
    pts_map = tg.drop_duplicates(["gid", "team"]).set_index(["gid", "team"])["pts"].to_dict()
    tg["opp_pts"] = [pts_map.get((g, o), np.nan) for g, o in zip(tg["gid"], tg["opp"])]
    tg["_blowout"] = (tg["pts"] - tg["opp_pts"]).abs().ge(15).astype(float)
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    if "pace_est" in tg.columns:
        tg["_pace"] = pd.to_numeric(tg["pace_est"], errors="coerce").fillna(100.0)
    else:
        tg["_pace"] = 100.0
    tg["prior_team_blowout"] = _prior_roll(tg, "team", "_blowout")
    tg["prior_team_pace"] = _prior_roll(tg, "team", "_pace")
    tkeep = tg[["gid", "team", "prior_team_blowout", "prior_team_pace"]].drop_duplicates(["gid", "team"])
    pg = pg.merge(tkeep, on=["gid", "team"], how="left")
    keep = ["gid", "pid", "season", "date_et"] + FEAT_COLS
    fdf = pg[keep].drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    for c in FEAT_COLS:
        fdf[c] = pd.to_numeric(fdf[c], errors="coerce")
        med = float(fdf[c].median()) if np.isfinite(fdf[c].median()) else 0.0
        fdf[c] = fdf[c].fillna(med)
    fdf["gid"] = fdf["gid"].astype(str)
    fdf["pid"] = fdf["pid"].astype(str)
    meta = {
        "player_game_rows": int(len(fdf)),
        "seasons": {str(k): int(v) for k, v in fdf["season"].value_counts().sort_index().items()},
        "coverage": {c: float(fdf[c].notna().mean()) for c in FEAT_COLS},
    }
    return fdf, meta


def attach_feats(p, fdf):
    p = p.copy()
    p["gid"] = p["gid"].astype(str)
    p["pid"] = p["pid"].astype(str)
    p = p.merge(fdf.drop(columns=["season", "date_et"], errors="ignore"), on=["gid", "pid"], how="left")
    for c in FEAT_COLS:
        if c not in p.columns:
            p[c] = np.nan
        p[c] = pd.to_numeric(p[c], errors="coerce")
        med = float(fdf[c].median()) if np.isfinite(fdf[c].median()) else 0.0
        p[c] = p[c].fillna(med)
    h20 = p["prior_pmin_lt20"].to_numpy(float)
    h24 = p["prior_pmin_lt24"].to_numpy(float)
    p["min_hazard_joint"] = 1.0 - (1.0 - h20) * (1.0 - h20)
    p["min_lt24_joint"] = 1.0 - (1.0 - h24) * (1.0 - h24)
    p["min_cv_mean"] = p["prior_min_cv"].to_numpy(float)
    p["foul_rate_mean"] = p["prior_foul36"].to_numpy(float)
    p["blowout_rate_max"] = p["prior_team_blowout"].to_numpy(float)
    p["blowout_x_minhazard"] = p["prior_team_blowout"].to_numpy(float) * p["min_hazard_joint"].to_numpy(float)
    p["starter_rate"] = p["prior_start_rate"].to_numpy(float)
    p["usage_x_minhazard"] = p["min_hazard_joint"].to_numpy(float) * np.log1p(np.maximum(p["prior_pts_mean"].to_numpy(float), 0.0))
    return p


# ---------------------------------------------------------------------------
# Cells and formal tests
# ---------------------------------------------------------------------------
def build_hist_cells(legs, fdf):
    cells = {}
    for m1, m2, base in PAIR_CELLS:
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            p = F622.merge_nba_pair(legs, m1, m2, side)
            p = p.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
            p["gid"] = p["gid"].astype(str)
            p["pid"] = p["pid"].astype(str)
            p = attach_feats(p, fdf)
            p["mktA"] = clip_p(pd.to_numeric(p["fairA"], errors="coerce"))
            p["mktB"] = clip_p(pd.to_numeric(p["fairB"], errors="coerce"))
            p["p_B1"] = clip_p(p["mktA"] * p["mktB"])
            p["side_name"] = suf
            p["date"] = p["date"].astype(str).str[:10]
            p["season"] = p["season"].astype(str)
            cells[f"{base}_{suf}"] = p
    return cells


def build_f3_cell(long, fdf, m1, m2, base, side, suf):
    p = F622.build_f3_pair(long, m1, m2, side)
    if len(p) == 0:
        return p
    p = p[(p["askA"] >= 0.05) & (p["askA"] <= 0.95) & (p["askB"] >= 0.05) & (p["askB"] <= 0.95)].copy()
    p = p[(p["prod_ask"] > 0) & (p["prod_ask"] < 0.98)].copy()
    p = p[p["is_main_pair"]].copy()
    p = p.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    p["gid"] = p["gid"].astype(str)
    p["pid"] = p["pid"].astype(str)
    p = attach_feats(p, fdf)
    p["midA"] = clip_p(pd.to_numeric(p["midA"], errors="coerce"))
    p["midB"] = clip_p(pd.to_numeric(p["midB"], errors="coerce"))
    p["fairA"] = clip_p(pd.to_numeric(p["fairA"], errors="coerce"))
    p["fairB"] = clip_p(pd.to_numeric(p["fairB"], errors="coerce"))
    p["p_B1"] = clip_p(p["midA"] * p["midB"])
    p["p_B1_fair"] = clip_p(p["fairA"] * p["fairB"])
    p["side_name"] = suf
    p["date"] = p["date"].astype(str).str[:10]
    return p


def add_prob_formal(formal, ev, fold, cell, model, family_label, baseline="B1"):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll"]:
        if ev.get(metric) is None or not np.isfinite(ev[metric]):
            continue
        cg = ev.get("ci_gid", {}).get(metric, [None, None])
        cd = ev.get("ci_date", {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        p_raw = ev.get("p_cons", {}).get(metric)
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": family_label, "fold": fold, "cell": cell, "model": model,
            "baseline": baseline, "metric": metric, "n": int(ev["n"]),
            "delta": float(ev[metric]), "ci_gid": [float(cg[0]), float(cg[1])],
            "ci_date": [float(cd[0]), float(cd[1])], "p_raw": p_raw,
            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
            "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
        })


def eval_prob_subset(sub, p_model, fold, cell, model, base_col, baseline_tag,
                     formal, family_label, seed_base=0):
    if sub is None or len(sub) < MIN_CELL_N:
        return {"n": int(0 if sub is None else len(sub)), "insufficient": True}
    s = sub.copy()
    s["_p_model"] = clip_p(np.asarray(p_model, float))
    p_base = clip_p(pd.to_numeric(s[base_col], errors="coerce").to_numpy(float))
    ev = F550.boot_two_metrics(
        s["y"].to_numpy(float), s["_p_model"].to_numpy(float), p_base,
        s["gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
        seed=SEED + seed_base, B=B_BOOT)
    add_prob_formal(formal, ev, fold, cell, model, family_label, baseline=baseline_tag)
    return ev


def add_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                       df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                       seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost)) if len(cost) else None
    st["hit_rate"] = float(np.mean(pd.to_numeric(df["y"], errors="coerce"))) if "y" in df.columns else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    p_raw = st.get("p_le0_cons")
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": p_raw, "mean_cost": st.get("mean_cost"), "hit_rate": st.get("hit_rate"),
    })
    return st


def _ev_summary(ev):
    if not ev or ev.get("insufficient"):
        return {"n": int(0 if not ev else ev.get("n", 0)), "insufficient": True}
    keys = ["n", "n_games", "n_dates", "hit_rate", "mean_model", "mean_market",
            "brier_model", "brier_market", "logloss_model", "logloss_market",
            "d_brier", "d_ll", "ci_gid", "ci_date", "p_cons"]
    return {k: ev.get(k) for k in keys}


def _creative_one(train_df, test_df, feat, fold_name, cell, model_tag, side,
                  base_fam, formal, seed_base):
    from scipy.special import logit
    Xtr = train_df[[feat]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = test_df[[feat]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    ytr = pd.to_numeric(train_df["y"], errors="coerce").to_numpy(float)
    p0tr = clip_p(pd.to_numeric(train_df["_p_" + base_fam], errors="coerce").to_numpy(float))
    p0te = clip_p(pd.to_numeric(test_df["_p_" + base_fam], errors="coerce").to_numpy(float))
    try:
        mdl = OFFSET_LOGIT(C=C_UNI).fit(Xtr, ytr, logit(p0tr))
        p = clip_p(mdl.predict(Xte, logit(p0te)))
    except Exception:
        return None
    base_col = "_p_" + base_fam
    if fold_name == "F3":
        ev = eval_prob_subset(test_df, p, fold_name, f"{cell}|creative:{feat}",
                              f"CREATIVE_{model_tag}_{feat}", base_col, base_fam,
                              formal, f"CREATIVE_{fold_name}_{cell}", seed_base=seed_base)
        # also vs Kalshi mid for F3
        ev2 = eval_prob_subset(test_df, p, fold_name, f"{cell}|creative:{feat}",
                               f"CREATIVE_{model_tag}_{feat}", "p_B1", "KALSHI_MID",
                               formal, f"CREATIVE_{fold_name}_{cell}_MID", seed_base=seed_base + 19)
        ev_use = ev2
    else:
        ev = eval_prob_subset(test_df, p, fold_name, f"{cell}|creative:{feat}",
                              f"CREATIVE_{model_tag}_{feat}", "p_B1", "B1",
                              formal, f"CREATIVE_{fold_name}_{cell}", seed_base=seed_base)
        ev_use = ev
    return {"n": int(len(test_df)), "d_brier": ev_use.get("d_brier"), "d_ll": ev_use.get("d_ll"),
            "ci_gid": (ev_use.get("ci_gid") or {}).get("d_brier"),
            "ci_date": (ev_use.get("ci_date") or {}).get("d_brier"),
            "weight": float(mdl.w[0]), "p_cons": (ev_use.get("p_cons") or {}).get("d_brier"),
            "d_brier_vs_base": ev.get("d_brier")}


def run_frozen_eval(df, p_model, label, variant):
    fsum, blind_summary = {"preds_rows": 0, "variant": variant, "panel": label}, None
    try:
        if df is None or len(df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind_summary
        z = df.copy().reset_index(drop=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["combo_ask_emp"], errors="coerce").to_numpy(float),
            "p_model": clip_p(np.asarray(p_model, float)),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ664_ASYM_TAIL_COPULA", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0",
                    "mean_entry_price"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split", "comparisons",
                                  "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for p in [TMP_PREDS, TMP_CLAIM, TMP_EVAL]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    return fsum, blind_summary


def run_gates(formal, f3_cells, cov_gate):
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)

    def prob_pass(r, need_dates=False):
        if r.get("metric") not in ("d_brier", "d_ll"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        n_ok = (r.get("n") or 0) >= MIN_CELL_N
        ok = bool(cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                  r.get("q_bh") is not None and r["q_bh"] <= 0.05 and n_ok)
        if need_dates:
            ok = ok and ((r.get("n_dates") or 0) >= 15)
        return ok

    def roi_pass(r):
        if r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        return bool(cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                    (r.get("n") or 0) >= MIN_ROI_N and (r.get("n_dates") or 0) >= 15)

    def find_prob(fold, cell, model, baseline, metric):
        for r in formal:
            if (r["fold"] == fold and r["cell"] == cell and r["model"] == model and
                    r.get("baseline") == baseline and r["metric"] == metric):
                return prob_pass(r, need_dates=(fold == "F3"))
        return False

    def find_roi(cell, model):
        for r in formal:
            if (r["fold"] == "F3" and r["cell"] == cell and r["metric"] == "roi" and
                    r.get("model") == model):
                if roi_pass(r):
                    return True
        return False

    cell_gate = {}
    for cell in CELLS:
        cell_gate[cell] = {}
        for model in ALL_MODELS:
            f1 = find_prob("F1", cell, model, "B1", "d_brier") and find_prob("F1", cell, model, "B1", "d_ll")
            f2 = find_prob("F2", cell, model, "B1", "d_brier") and find_prob("F2", cell, model, "B1", "d_ll")
            f3_mid = (find_prob("F3", cell, model, "KALSHI_MID", "d_brier") and
                      find_prob("F3", cell, model, "KALSHI_MID", "d_ll"))
            f3_dev = (find_prob("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_brier") and
                      find_prob("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_ll"))
            h2h = {}
            for fn in ["F1", "F2", "F3"]:
                base_tag = "STUDENT_T" if fn != "F3" else "STUDENT_T"
                # head-to-head vs symmetric Student-t uses the same baseline family tag
                if fn == "F3":
                    ok_br = any(r["fold"] == "F3" and r["cell"] == cell and r["model"] == model and
                                r.get("baseline") in ("STUDENT_T", "STUDENT_T_FAIR") and
                                r["metric"] == "d_brier" and prob_pass(r, True) for r in formal)
                    ok_ll = any(r["fold"] == "F3" and r["cell"] == cell and r["model"] == model and
                                r.get("baseline") in ("STUDENT_T", "STUDENT_T_FAIR") and
                                r["metric"] == "d_ll" and prob_pass(r, True) for r in formal)
                    h2h[fn] = bool(ok_br and ok_ll)
                else:
                    h2h[fn] = (find_prob(fn, cell, model, "STUDENT_T", "d_brier") and
                               find_prob(fn, cell, model, "STUDENT_T", "d_ll"))
            roi = find_roi(cell, model)
            deploy = bool(f1 and f2 and f3_mid and f3_dev)
            edge = bool(deploy and roi)
            cell_gate[cell][model] = {
                "F1_B1_prob_pass": bool(f1), "F2_B1_prob_pass": bool(f2),
                "F3_KALSHI_MID_prob_pass": bool(f3_mid),
                "F3_KALSHI_DEVIG_B1PROXY_prob_pass": bool(f3_dev),
                "F3_ROI_pass": bool(roi),
                "head_to_head_F1_pass": bool(h2h["F1"]),
                "head_to_head_F2_pass": bool(h2h["F2"]),
                "head_to_head_F3_pass": bool(h2h["F3"]),
                "head_to_head_all3_pass": bool(all(h2h.values())),
                "deployable_prob_pass": deploy, "edge_pass": edge,
            }
    edge_pairs = [f"{c}|{m}" for c in CELLS for m in NEW_MODELS if cell_gate[c][m]["edge_pass"]]
    deploy_pairs = [f"{c}|{m}" for c in CELLS for m in NEW_MODELS if cell_gate[c][m]["deployable_prob_pass"]]
    EDGE = bool(cov_gate and len(edge_pairs) > 0)
    DEPLOYABLE_FIX = bool(cov_gate and (not EDGE) and len(deploy_pairs) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    hist_b1_pass = [r["id"] for r in formal if r["fold"] in ("F1", "F2") and r.get("baseline") == "B1" and prob_pass(r)]
    f3_mid_pass = [r["id"] for r in formal if r["fold"] == "F3" and r.get("baseline") == "KALSHI_MID" and prob_pass(r, True)]
    f3_dev_pass = [r["id"] for r in formal if r["fold"] == "F3" and r.get("baseline") == "KALSHI_DEVIG_B1PROXY" and prob_pass(r, True)]
    f3_roi_pass = [r["id"] for r in formal if r["fold"] == "F3" and r["metric"] == "roi" and roi_pass(r)]
    checks = {
        "coverage_gate": bool(cov_gate), "edge_pairs": edge_pairs,
        "deployable_pairs": deploy_pairs,
        "head_to_head_all3_pairs": [f"{c}|{m}" for c in CELLS for m in NEW_MODELS
                                    if cell_gate[c][m]["head_to_head_all3_pass"]],
        "hist_b1_prob_pass_count": len(hist_b1_pass),
        "f3_mid_prob_pass_count": len(f3_mid_pass),
        "f3_dev_prob_pass_count": len(f3_dev_pass),
        "f3_roi_pass_count": len(f3_roi_pass),
        "hist_b1_prob_pass_ids": hist_b1_pass[:60],
        "f3_mid_prob_pass_ids": f3_mid_pass[:30],
        "f3_roi_pass_ids": f3_roi_pass[:30],
    }
    return verdict, EDGE, DEPLOYABLE_FIX, cell_gate, checks


def shadow_maker_diag():
    out = F622.shadow_maker_diagnostic()
    try:
        sh = pd.read_parquet(HERE / "fbq404_work/shadow_sim.parquet")
        sim = _load_mod("maker_sim", HERE / "maker_fill_simulator.py")
        hit = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).to_numpy(float)
        fill = sh["fill_at_L"].astype(bool).to_numpy()
        fill1 = sh["fill_at_L_plus_1c"].astype(bool).to_numpy()
        out["fill_conditional_at_L"] = {
            "n": int(len(sh)), "n_fill": int(fill.sum()),
            "E_y_fill": float(hit[fill].mean()) if fill.any() else None,
            "E_y_nofill": float(hit[~fill].mean()) if (~fill).any() else None,
            "adverse_selection_delta": float(hit[fill].mean() - hit[~fill].mean()) if fill.any() and (~fill).any() else None,
        }
        out["fill_conditional_at_L_plus_1c"] = {
            "n_fill": int(fill1.sum()),
            "E_y_fill": float(hit[fill1].mean()) if fill1.any() else None,
            "E_y_nofill": float(hit[~fill1].mean()) if (~fill1).any() else None,
            "adverse_selection_delta": float(hit[fill1].mean() - hit[~fill1].mean()) if fill1.any() and (~fill1).any() else None,
        }
        out["maker_fill_simulator_loaded"] = True
        out["maker_fee_ceil_fn"] = bool(hasattr(sim, "maker_fee_ceil"))
    except Exception as e:
        out["maker_fill_sim_error"] = str(e)
    out["maker_roi_claim"] = False
    return out


def write_report(results, formal):
    qmap = {r["id"]: r.get("q_bh") for r in formal}
    L = []
    L.append("# FBQ-664: FBQ-625 Child #5: Asymmetric Tail Copula Shootout (Gumbel Upper-Tail OO vs Clayton Lower-Tail + Minutes-Survival Hazard UU) on NBA Same-Player SGPs")
    L.append("")
    L.append(f"**Verdict: {results['verdict']}** (EDGE={results['EDGE']}, DEPLOYABLE_FIX={results['DEPLOYABLE_FIX']}; generated {results['generated_at_utc']})")
    L.append("")
    L.append("## Executive summary")
    cov = results["coverage_gate"]
    L.append(f"- F3 coverage gate={results['gate_checks']['coverage_gate']} (Dec settled ET dates={cov.get('settled_et_dates_dec')}, valid settled ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, matched F3 legs={cov.get('legs')}, dates={cov.get('legs_dates')}, games={cov.get('legs_games')}).")
    L.append(f"- Formal tests={results['n_formal_tests']} (BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}); B=2000 gid/ET-date clustered bootstrap.")
    gc = results["gate_checks"]
    L.append(f"- Edge pairs={gc['edge_pairs']}; deployable pairs={gc['deployable_pairs']}; hist B1 prob pass={gc['hist_b1_prob_pass_count']}; F3 Kalshi-mid prob pass={gc['f3_mid_prob_pass_count']}; F3 devig-B1 prob pass={gc['f3_dev_prob_pass_count']}; F3 ROI pass={gc['f3_roi_pass_count']}.")
    rfq = results["rfq_audit"]
    L.append(f"- RFQ audit: {rfq.get('pregame_rows')} pregame priced combos; containment pair n={((rfq.get('by_subset') or {}).get('containment_all') or {}).get('n')}; empirical pair cut OO={fmt(rfq.get('empirical_pair_cut_containment_oo'),4)}, UU={fmt(rfq.get('empirical_pair_cut_containment_uu'),4)}, const=1.0854.")
    fm = results["feature_meta"]
    L.append(f"- Causal features: NBA player-games={fm['player_game_rows']}; seasons={fm['seasons']}.")
    L.append("")
    L.append("## Method")
    L.append("- All models keep real-vig market marginals fixed and vary ONLY the joint tail copula: IND_PROD (pA*pB), STUDENT_T (symmetric t4, FBQ-625 benchmark), GUMBEL (upper-tail dependence, theta>=1), CLAYTON (lower-tail dependence, theta>0), ROTCLAY (180-deg rotated Clayton, upper-tail dependence), and MH_MIX (Minutes-Survival Hazard Mixture: base Gumbel for OO / Clayton for UU mixed with an elevated-margin hazard regime driven by strictly prior P(min<20), with lambda/kappa fitted on train only).")
    L.append("- OO event = both YES legs hit: Gumbel/ROTCLAY use upper-tail dependence S(1-pA,1-pB); UU event = both NO legs hit: Clayton uses lower-tail C(pA,pB).")
    L.append("- Cells: 4 same-player pair types (PTS+3PM, PTS+AST, PTS+REB, REB+AST) x 2 sides (OO, UU).")
    L.append("- Benchmarks: B1_market_close (real-vig consensus_main product in F1/F2), Kalshi mid product and Kalshi two-sided devig B1 proxy in F3, plus symmetric Student-t copula head-to-head.")
    L.append("- Creative causal t2735u variables (prior box/team only): min_hazard_joint, min_lt24_joint, min_cv_mean, foul_rate_mean, blowout_rate_max, blowout_x_minhazard, starter_rate, usage_x_minhazard, tested via offset logistic on F1/F2/F3.")
    L.append("")
    L.append("## Data and fixed split")
    L.append("- Read-only inputs: `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig `consensus_main` NBA; translated_main_fair rows used=0), `fs_nba_base.parquet`, `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/` parquet glob, `research/forward_tracker/results.jsonl`, local raw NBA boxes (via FBQ-550 combined box), `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    L.append("- Expanding WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 = Dec-2026 real Kalshi asks (16+ ET slate_date); zero gid overlap; Nov 28-29 excluded; ET slate_date = UTC -> America/New_York; DNP excluded.")
    L.append("")
    L.append("## RFQ multiplier audit")
    L.append("| subset | n | median n_legs | raw cut median | per-leg cut median | pair2 cut estimate | pair2 CI95 |")
    L.append("|---|---|---|---|---|---|---|")
    for k, v in (rfq.get("by_subset") or {}).items():
        if not isinstance(v, dict):
            continue
        L.append(f"| {k} | {v.get('n')} | {v.get('n_legs_median')} | {fmt(v.get('raw_cut_median'),3)} | {fmt(v.get('per_leg_cut_median'),4)} | {fmt(v.get('pair2_cut_median'),4)} | {fmt_ci(v.get('pair2_cut_ci95'))} |")
    L.append("")
    L.append("## F1/F2 walk-forward vs B1_market_close (real-vig consensus_main product)")
    L.append("| fold | cell | model | n | hit | mean B1 | mean model | dBrier | CI_gid | dLL | q_BH |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["hist_folds"].get(fname, {}).get("cells", {})
        for cell in CELLS:
            v = fc.get(cell) or {}
            for model in ALL_MODELS:
                ev = ((v.get("models") or {}).get(model) or {}).get("b1") or {}
                if ev.get("insufficient"):
                    continue
                q = qmap.get(f"{fname}|{cell}|{model}|vs_B1|d_brier")
                L.append(f"| {fname} | {cell} | {model} | {v.get('test_n')} | {fmt(v.get('test_hit'),3)} | {fmt(ev.get('mean_market'),3)} | {fmt(ev.get('mean_model'),3)} | {fmt(ev.get('d_brier'),5)} | {fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | {fmt(ev.get('d_ll'),5)} | {fmt(q,4)} |")
    L.append("")
    L.append("## Head-to-head vs symmetric Student-t (FBQ-625 COP_T4) F1/F2")
    L.append("| fold | cell | model | n | dBrier vs t | CI_gid | dLL vs t | q_BH |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["hist_folds"].get(fname, {}).get("cells", {})
        for cell in CELLS:
            v = fc.get(cell) or {}
            for model in NEW_MODELS:
                ev = ((v.get("models") or {}).get(model) or {}).get("vs_t") or {}
                if ev.get("insufficient"):
                    continue
                q = qmap.get(f"{fname}|{cell}|{model}|vs_STUDENT_T|d_brier")
                L.append(f"| {fname} | {cell} | {model} | {ev.get('n')} | {fmt(ev.get('d_brier'),5)} | {fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | {fmt(ev.get('d_ll'),5)} | {fmt(q,4)} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi asks: probability vs Kalshi mid and devig B1 proxy")
    L.append("| cell | model | n | n_dates | dBrier_mid | CI_gid | dLL_mid | q_BH | dBrier_devig | dLL_devig |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for cell in CELLS:
        v = results["f3_cells"].get(cell) or {}
        for model in ALL_MODELS:
            mm = ((v.get("models") or {}).get(model) or {}).get("mid") or {}
            dd = ((v.get("models") or {}).get(model) or {}).get("devig") or {}
            if mm.get("insufficient"):
                continue
            q = qmap.get(f"F3|{cell}|{model}|vs_KALSHI_MID|d_brier")
            L.append(f"| {cell} | {model} | {v.get('n')} | {v.get('n_dates')} | {fmt(mm.get('d_brier'),5)} | {fmt_ci((mm.get('ci_gid') or {}).get('d_brier'))} | {fmt(mm.get('d_ll'),5)} | {fmt(q,4)} | {fmt(dd.get('d_brier'),5)} | {fmt(dd.get('d_ll'),5)} |")
    L.append("")
    L.append("### F3 Real-Ask RFQ ROI (exact ceil taker fee; model-selected p_model > all-in cost)"
             " plus ALL_COMBOS benchmark)")
    L.append("| cell | model | arm | n | n_dates | ROI | CI_gid | CI_date | q_BH |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for cell in CELLS:
        ro = results["f3_roi"].get(cell) or {}
        for model in ["ALL_COMBOS"] + ALL_MODELS:
            for arm in ["RFQ_CONST", "RFQ_EMP"]:
                v = (ro.get(model) or {}).get(arm) or {}
                if v.get("insufficient") or v.get("roi") is None:
                    continue
                q = qmap.get(f"F3|{cell}|{model}|{arm}|roi")
                L.append(f"| {cell} | {model} | {arm} | {v.get('n')} | {v.get('n_dates')} | {fmt(v.get('roi'),3,True)} | {fmt_ci(v.get('ci_gid'),2,True)} | {fmt_ci(v.get('ci_date'),2,True)} | {fmt(q,4)} |")
    L.append("")
    L.append("## Creative causal t2735u variables (offset logistic over side-appropriate tail copula)")
    L.append("| cell | variable | F1 n | F1 dBrier | F2 n | F2 dBrier | F3 n | F3 dBrier vs mid |")
    L.append("|---|---|---|---|---|---|---|---|")
    for cell in CELLS:
        for var in CREATIVE_FEATS:
            v = results["creative_tests"].get(f"{cell}|{var}") or {}
            f1, f2, f3 = v.get("F1") or {}, v.get("F2") or {}, v.get("F3") or {}
            if not (f1 or f2 or f3):
                continue
            L.append(f"| {cell} | {var} | {f1.get('n')} | {fmt(f1.get('d_brier'),5)} | {f2.get('n')} | {fmt(f2.get('d_brier'),5)} | {f3.get('n')} | {fmt(f3.get('d_brier'),5)} |")
    L.append("")
    L.append("## Gate matrix (new asymmetric models)")
    L.append("| cell | model | F1 B1 prob | F2 B1 prob | F3 mid prob | F3 devig prob | F3 ROI | h2h F1/F2/F3 | deployable | EDGE |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for cell in CELLS:
        for model in NEW_MODELS:
            g = (results["cell_gates"].get(cell) or {}).get(model) or {}
            L.append(f"| {cell} | {model} | {g.get('F1_B1_prob_pass')} | {g.get('F2_B1_prob_pass')} | {g.get('F3_KALSHI_MID_prob_pass')} | {g.get('F3_KALSHI_DEVIG_B1PROXY_prob_pass')} | {g.get('F3_ROI_pass')} | {g.get('head_to_head_F1_pass')}/{g.get('head_to_head_F2_pass')}/{g.get('head_to_head_F3_pass')} | {g.get('deployable_prob_pass')} | {g.get('edge_pass')} |")
    L.append("")
    L.append("## Maker fill-conditional diagnostic (shadow_sim.parquet; diagnostic only, <15 ET dates)")
    L.append("- " + json.dumps(safe_json(results.get("shadow_maker_diagnostic")), default=str))
    L.append("")
    L.append("## Frozen evaluator and blind recompute")
    L.append("- " + json.dumps(safe_json(results.get("frozen_evaluator")), default=str))
    L.append("- " + json.dumps(safe_json(results.get("blind_recompute")), default=str))
    L.append("")
    L.append("## Guardrails")
    L.append("- CoS-064: translated_main_fair banned and used=0; real-vig consensus_main and real Kalshi asks only; exact ceil taker fees; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate.")
    L.append("- No SQLite opened/written; no live wiring, bets, APIs, secrets; no git commit/push. Temp prediction dumps deleted.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `{STEM}.py`")
    L.append(f"- Metrics JSON: `{STEM}.json`")
    L.append(f"- Report MD: `{STEM}.md`")
    L.append("")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(L))
    log(f"wrote {OUT_MD.name}")


def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    log("loading combined NBA box + 2026-27 raw boxes")
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    log(f"box rows: pg_all={len(pg_all):,}, tg_all={len(tg_all):,}, raw_pg={len(raw_pg):,}")
    log("building causal prior box/team features")
    fdf, feat_meta = build_causal_features(pg_all, tg_all)
    log(f"causal feature rows={len(fdf):,}; seasons={feat_meta['seasons']}")

    log("auditing RFQ multipliers")
    rfq = F622.audit_rfq()
    rfq_oo = float(rfq.get("empirical_pair_cut_containment_oo") or RFQ_CUT_CONST)
    rfq_uu = float(rfq.get("empirical_pair_cut_containment_uu") or RFQ_CUT_CONST)
    log(f"RFQ: pregame={rfq.get('pregame_rows')} cuts oo={rfq_oo:.4f} uu={rfq_uu:.4f}")

    log("loading NBA historical consensus_main legs and building pair cells")
    nba_hist_legs = F622.load_nba_hist_legs()
    log(f"NBA hist legs={len(nba_hist_legs):,}; seasons={nba_hist_legs['season'].value_counts().to_dict()}")
    hist_cells = build_hist_cells(nba_hist_legs, fdf)
    for k, v in hist_cells.items():
        log(f"hist cell {k}: rows={len(v):,}, seasons={v['season'].value_counts().to_dict()}")

    formal = []
    hist_out = {"F1": {"cells": {}}, "F2": {"cells": {}}}
    creative_out = {}

    def seed_now():
        return SEED + len(formal) * 17

    for fi, fold in enumerate(FOLDS):
        log(f"fitting {fold['name']} copulas per cell (train={fold['train']} -> test={fold['test']})")
        for cell in CELLS:
            df = hist_cells[cell]
            side = "oo" if cell.endswith("_oo") else "uu"
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                hist_out[fold["name"]]["cells"][cell] = {
                    "train_n": int(len(tr)), "test_n": int(len(te)), "insufficient": True}
                continue
            h_tr = tr["prior_pmin_lt20"].to_numpy(float)
            h_te = te["prior_pmin_lt20"].to_numpy(float)
            params = {}
            for model in ALL_MODELS:
                par = fit_family(model, tr["mktA"].to_numpy(float), tr["mktB"].to_numpy(float),
                                 tr["y"].to_numpy(float), side, h=h_tr)
                params[model] = par
                tr["_p_" + model] = predict_family(model, tr["mktA"].to_numpy(float),
                                                   tr["mktB"].to_numpy(float), side, par, h=h_tr)
                te["_p_" + model] = predict_family(model, te["mktA"].to_numpy(float),
                                                   te["mktB"].to_numpy(float), side, par, h=h_te)
            cell_res = {
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "train_hit": float(tr["y"].mean()), "test_hit": float(te["y"].mean()),
                "mean_p_B1": float(te["p_B1"].mean()),
                "params": {m: (params[m] if not isinstance(params[m], dict)
                               else {k: v for k, v in params[m].items()}) for m in ALL_MODELS},
                "models": {},
            }
            for model in ALL_MODELS:
                pv = te["_p_" + model].to_numpy(float)
                ev = eval_prob_subset(te, pv, fold["name"], cell, model, "p_B1", "B1", formal,
                                      f"HIST_{fold['name']}_B1",
                                      seed_base=seed_now() + ALL_MODELS.index(model) * 7)
                evt = None
                if model != "STUDENT_T":
                    evt = eval_prob_subset(te, pv, fold["name"], cell, model, "_p_STUDENT_T",
                                           "STUDENT_T", formal, "VS_STUDENT_T",
                                           seed_base=seed_now() + ALL_MODELS.index(model) * 11)
                cell_res["models"][model] = {"b1": _ev_summary(ev), "vs_t": _ev_summary(evt)}
            # creative t2735u variables on side-appropriate base copula
            base_fam = "GUMBEL" if side == "oo" else "CLAYTON"
            for vi, feat in enumerate(CREATIVE_FEATS):
                if feat not in tr.columns:
                    continue
                res = _creative_one(tr, te, feat, fold["name"], cell, fold["name"], side,
                                    base_fam, formal, seed_base=20000 + fi * 5000 + vi * 41)
                if res is not None:
                    creative_out.setdefault(f"{cell}|{feat}", {"cell": cell, "variable": feat})[fold["name"]] = res
            hist_out[fold["name"]]["cells"][cell] = cell_res
            log(f"{fold['name']} {cell}: n={len(te)} hit={te['y'].mean():.3f} " +
                ", ".join(f"{m}:dB={fmt((((cell_res['models'][m] or {}).get('b1') or {}).get('d_brier')),5)}"
                          for m in ALL_MODELS))

    log("loading F3 quote_time_log/results coverage and NBA legs")
    con = F622.duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = F622.load_results_counts_and_meta(con)
    entry = F622.load_f3_nba_legs(con)
    log(f"F3 entry tickers={len(entry):,}, dates={entry['date'].nunique() if len(entry) else 0}; "
        f"Dec settled ET dates={dec_meta['date'].nunique()}, valid ticker-sides={len(valid_dec):,}")
    long, f3_cov = F622.match_f3_to_box(entry, raw_pg)
    banned_n = int(con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') "
        f"WHERE price_source='{BANNED_SOURCE}'").fetchone()[0])
    cons_feq = float(con.execute(
        f"SELECT AVG(CASE WHEN abs(CAST(ask AS DOUBLE)-CAST(fair AS DOUBLE))<1e-9 THEN 1.0 ELSE 0.0 END) "
        f"FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') "
        f"WHERE price_source='consensus_main'").fetchone()[0] or 0.0)
    cov = {
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "results_counts": {str(r.iloc[0]): int(r.iloc[1]) for _, r in res_counts.iterrows()},
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)),
        "entry_dates": int(entry["date"].nunique()) if len(entry) else 0,
        **f3_cov,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(len(long) > 0 and long["date"].nunique() >= 15),
        "translated_main_fair_rows_banned": banned_n,
        "consensus_main_fair_eq_ask_rate": cons_feq,
        "f3_real_b1_book_close_available": False,
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    cov["legs"] = int(cov.get("long_side_rows", 0))
    log(f"F3 matched long legs={len(long):,} dates={cov['legs_dates']} games={cov['legs_games']} gate={cov['full_f3_coverage_gate']}")

    f3_cells, f3_cell_dfs, f3_roi = {}, {}, {}
    for m1, m2, base in PAIR_CELLS:
        # fit final ALL_HIST params once per pair/side from full history cell
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            cell = f"{base}_{suf}"
            hcell = hist_cells[cell]
            side_n = "oo" if suf == "oo" else "uu"
            h_all = hcell["prior_pmin_lt20"].to_numpy(float)
            final_params = {}
            for model in ALL_MODELS:
                final_params[model] = fit_family(
                    model, hcell["mktA"].to_numpy(float), hcell["mktB"].to_numpy(float),
                    hcell["y"].to_numpy(float), side_n, h=h_all)
            p = build_f3_cell(long, fdf, m1, m2, base, side, suf)
            if len(p) < MIN_CELL_N:
                f3_cells[cell] = {"n": int(len(p)), "insufficient": True}
                continue
            h_p = p["prior_pmin_lt20"].to_numpy(float)
            p_d = p.copy()
            p_d_fair = p.copy()
            for model in ALL_MODELS:
                par = final_params[model]
                p_d["_p_" + model] = predict_family(
                    model, p_d["midA"].to_numpy(float), p_d["midB"].to_numpy(float),
                    side_n, par, h=h_p)
                p_d_fair["_p_" + model] = predict_family(
                    model, p_d_fair["fairA"].to_numpy(float), p_d_fair["fairB"].to_numpy(float),
                    side_n, par, h=h_p)
            cell_res = {
                "n": int(len(p_d)), "n_games": int(p_d["gid"].nunique()),
                "n_dates": int(p_d["date"].nunique()), "hit_rate": float(p_d["y"].mean()),
                "mean_p_mid": float(p_d["p_B1"].mean()),
                "mean_p_fair": float(p_d["p_B1_fair"].mean()),
                "mean_prod_ask": float(p_d["prod_ask"].mean()),
                "params": {m: (final_params[m] if not isinstance(final_params[m], dict)
                               else {k: v for k, v in final_params[m].items()}) for m in ALL_MODELS},
                "models": {},
            }
            for model in ALL_MODELS:
                pv_mid = p_d["_p_" + model].to_numpy(float)
                pv_fair = p_d_fair["_p_" + model].to_numpy(float)
                ev_mid = eval_prob_subset(p_d, pv_mid, "F3", cell, model, "p_B1",
                                          "KALSHI_MID", formal, "F3_MID",
                                          seed_base=seed_now())
                ev_dev = eval_prob_subset(p_d_fair, pv_fair, "F3", cell, model, "p_B1_fair",
                                          "KALSHI_DEVIG_B1PROXY", formal, "F3_DEVIG",
                                          seed_base=seed_now() + 53)
                ev_mid_t = ev_dev_t = None
                if model != "STUDENT_T":
                    ev_mid_t = eval_prob_subset(p_d, pv_mid, "F3", cell, model,
                                                "_p_STUDENT_T", "STUDENT_T", formal,
                                                "VS_STUDENT_T", seed_base=seed_now() + 71)
                    ev_dev_t = eval_prob_subset(p_d_fair, pv_fair, "F3", cell, model,
                                                "_p_STUDENT_T", "STUDENT_T_FAIR", formal,
                                                "VS_STUDENT_T_FAIR", seed_base=seed_now() + 89)
                cell_res["models"][model] = {
                    "mid": _ev_summary(ev_mid), "devig": _ev_summary(ev_dev),
                    "vs_t_mid": _ev_summary(ev_mid_t), "vs_t_fair": _ev_summary(ev_dev_t)}
            # ROI arms: model-selected trades (p_model > all-in cost) + ALL_COMBOS benchmark
            cut_emp = rfq_oo if suf == "oo" else rfq_uu
            f3_roi[cell] = {}
            yv = p_d["y"].to_numpy(float)
            prod_ask = p_d["prod_ask"].to_numpy(float)
            for ai, (arm, cut) in enumerate([("RFQ_CONST", RFQ_CUT_CONST), ("RFQ_EMP", cut_emp)]):
                cost = np.clip(prod_ask * cut, 1e-5, 0.999)
                fee = FEE(cost)
                allin = cost + fee
                profit = yv - allin
                # ALL_COMBOS benchmark
                st_all = add_roi_formal(formal, "F3", cell, "ALL_COMBOS", arm, p_d, profit, allin,
                                        seed=SEED + 70000 + ai * 53, family="F3_ROI")
                f3_roi[cell].setdefault("ALL_COMBOS", {})[arm] = {
                    "cut": float(cut), "n": int(st_all.get("n", 0)),
                    "n_dates": int(st_all.get("n_dates", 0)), "n_games": int(st_all.get("n_games", 0)),
                    "roi": st_all.get("roi"), "ci_gid": st_all.get("ci_gid"),
                    "ci_date": st_all.get("ci_date"), "p_le0_cons": st_all.get("p_le0_cons"),
                    "mean_cost": st_all.get("mean_cost"), "hit_rate": st_all.get("hit_rate"),
                    "insufficient": bool(st_all.get("insufficient", False)),
                }
                for model in ALL_MODELS:
                    pm = p_d["_p_" + model].to_numpy(float)
                    mask = pm > allin
                    sub = p_d[mask].reset_index(drop=True)
                    st = add_roi_formal(formal, "F3", cell, model, arm, sub,
                                        profit[mask], allin[mask],
                                        seed=SEED + 80000 + ai * 57 + ALL_MODELS.index(model) * 13,
                                        family="F3_ROI")
                    f3_roi[cell].setdefault(model, {})[arm] = {
                        "cut": float(cut), "n": int(st.get("n", 0)),
                        "n_dates": int(st.get("n_dates", 0)), "n_games": int(st.get("n_games", 0)),
                        "roi": st.get("roi"), "ci_gid": st.get("ci_gid"),
                        "ci_date": st.get("ci_date"), "p_le0_cons": st.get("p_le0_cons"),
                        "mean_cost": st.get("mean_cost"), "hit_rate": st.get("hit_rate"),
                        "insufficient": bool(st.get("insufficient", False)),
                    }
            # creative variables on F3 (offset logistic over side-appropriate base copula)
            base_fam = "GUMBEL" if side_n == "oo" else "CLAYTON"
            tr_all = attach_feats(hcell, fdf)
            # recompute base predictions on full history using final params
            tr_all["_p_" + base_fam] = predict_family(
                base_fam, tr_all["mktA"].to_numpy(float), tr_all["mktB"].to_numpy(float),
                side_n, final_params[base_fam], h=tr_all["prior_pmin_lt20"].to_numpy(float))
            p_d["_p_" + base_fam] = predict_family(
                base_fam, p_d["midA"].to_numpy(float), p_d["midB"].to_numpy(float),
                side_n, final_params[base_fam], h=h_p)
            for vi, feat in enumerate(CREATIVE_FEATS):
                if feat not in tr_all.columns:
                    continue
                res = _creative_one(tr_all, p_d, feat, "F3", cell, "F3", side_n,
                                    base_fam, formal, seed_base=SEED + 90000 + vi * 41)
                if res is not None:
                    creative_out.setdefault(f"{cell}|{feat}", {"cell": cell, "variable": feat})["F3"] = res
            f3_cells[cell] = cell_res
            f3_cell_dfs[cell] = p_d
            log(f"F3 {cell}: n={cell_res['n']} dates={cell_res['n_dates']} hit={cell_res['hit_rate']:.3f} " +
                ", ".join(f"{m}:dB_mid={fmt((((cell_res['models'][m] or {}).get('mid') or {}).get('d_brier')),5)}"
                          for m in ALL_MODELS))

    shadow = shadow_maker_diag()
    verdict, EDGE, DEPLOYABLE_FIX, cell_gate, checks = run_gates(formal, f3_cells, cov["full_f3_coverage_gate"])
    log(f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"edge_pairs={checks['edge_pairs']} deploy_pairs={checks['deployable_pairs']}")

    # primary F3 cell/model for frozen evaluator: best mid dBrier among new models, 15+ dates
    cand = [c for c in f3_cell_dfs if f3_cells[c].get("n", 0) >= 50 and f3_cells[c].get("n_dates", 0) >= 15]
    primary_cell, primary_model = None, None
    if cand:
        def _roi_key(c):
            vals = [((f3_roi.get(c, {}).get(m) or {}).get("RFQ_EMP") or {}).get("roi")
                    for m in NEW_MODELS]
            vals = [float(v) for v in vals if v is not None]
            return max(vals) if vals else -9.0
        primary_cell = max(cand, key=_roi_key)
        vals = [(m, ((f3_cells[primary_cell]["models"][m].get("mid") or {}).get("d_brier")))
                for m in NEW_MODELS]
        vals = [(m, v) for m, v in vals if v is not None and np.isfinite(v)]
        primary_model = min(vals, key=lambda x: x[1])[0] if vals else NEW_MODELS[0]
    fsum, blind = {"error": "no_primary_panel"}, None
    if primary_cell and primary_model:
        fe = f3_cell_dfs[primary_cell].copy()
        cut = rfq_oo if primary_cell.endswith("_oo") else rfq_uu
        fe["combo_ask_emp"] = np.clip(fe["prod_ask"].to_numpy(float) * cut, 1e-5, 0.999)
        fsum, blind = run_frozen_eval(fe, fe["_p_" + primary_model].to_numpy(float), primary_cell,
                                      f"FBQ664_PRIMARY_F3_{primary_cell}_{primary_model}")
        log(f"frozen eval: {fsum.get('metrics')}; blind={blind.get('result') if isinstance(blind, dict) else blind}")

    # multiplicity
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qhol = F550.holm_adjust(pvals)
    mult = {
        "n_tests": int(len(formal)),
        "bh_le_005": int(sum(1 for q in qbh if q is not None and np.isfinite(q) and q <= 0.05)),
        "holm_le_005": int(sum(1 for q in qhol if q is not None and np.isfinite(q) and q <= 0.05)),
    }

    why, nxt = None, None
    if not EDGE and not DEPLOYABLE_FIX:
        why = (f"No asymmetric-tail model cleared both dual baselines plus F3 gates: hist B1 prob pass="
               f"{checks['hist_b1_prob_pass_count']}, F3 Kalshi-mid prob pass={checks['f3_mid_prob_pass_count']}, "
               f"F3 devig-B1 prob pass={checks['f3_dev_prob_pass_count']}, F3 ROI pass={checks['f3_roi_pass_count']}.")
        nxt = "Check whether UU Clayton/MH hazard helps only high-foul/high-minutes-volatility subgroups or alt lines; inspect per-cell dBrier and calibrated tail parameters."

    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict, "EDGE": bool(EDGE), "DEPLOYABLE_FIX": bool(DEPLOYABLE_FIX),
        "coverage_gate": cov, "rfq_audit": rfq, "feature_meta": feat_meta,
        "hist_folds": hist_out, "f3_cells": f3_cells, "f3_roi": f3_roi,
        "creative_tests": creative_out, "cell_gates": cell_gate, "gate_checks": checks,
        "primary_f3_cell": primary_cell, "primary_model": primary_model,
        "formal_tests": formal, "n_formal_tests": len(formal), "multiplicity": mult,
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "shadow_maker_diagnostic": shadow,
        "why_it_missed": why, "next_hypothesis": nxt,
        "guardrails": {
            "translated_main_fair_used": 0,
            "translated_main_fair_rows_banned": banned_n,
            "consensus_main_fair_eq_ask_rate": cons_feq,
            "synthetic_ask_roi_claims": 0,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "dnp_excluded": True,
            "fees": "exact ceil 0.07*p*(1-p)*100/100",
            "rfq_cut_const": RFQ_CUT_CONST,
            "shadow_maker_diagnostic_only": bool(shadow.get("diagnostic_only_lt15_dates")),
            "sqlite_opened": False,
            "live_wiring": False,
            "bets_or_apis": False,
            "temp_prediction_dumps_deleted": True,
            "artifacts": {"script": f"{STEM}.py", "json": f"{STEM}.json", "md": f"{STEM}.md"},
        },
    }
    results = safe_json(results)
    json.dump(results, open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON.name}")
    write_report(results, formal)

    # verify evidence then append 5-line summary to MASTER_FINDINGS.md
    marker = f"## FBQ-664 verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})"
    verify_out = None
    try:
        vr = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                            capture_output=True, text=True)
        verify_out = json.loads(vr.stdout) if vr.stdout.strip().startswith("{") else {
            "code": vr.returncode, "stdout": vr.stdout[-400:], "stderr": vr.stderr[-400:]}
        log(f"verify_study_evidence: {verify_out.get('result') if isinstance(verify_out, dict) else verify_out}")
    except Exception as e:
        log(f"verify error: {e}")
    try:
        already = marker in open(MASTER, encoding="utf-8").read()
        if not already and isinstance(verify_out, dict) and verify_out.get("result") == "PASS":
            covd = results["coverage_gate"]
            gc = results["gate_checks"]
            lines = [
                f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); "
                f"asymmetric tail copulas Gumbel/Clayton/Rotated-Clayton/Student-t/Minutes-Hazard-Mixture "
                f"on 4 same-player NBA SGP pair types x OO/UU; formal tests={len(formal)}, "
                f"BH<=0.05={mult['bh_le_005']}, Holm<=0.05={mult['holm_le_005']}; "
                f"B=2000 gid/ET-date clustered bootstrap.",
                f"2. **Coverage/guardrails:** F3 quote_time_log+results Dec-2026 ET dates={covd.get('settled_et_dates_dec')}, "
                f"F3 matched legs={covd.get('legs')} dates={covd.get('legs_dates')}, gate>=15d/23k={covd.get('full_f3_coverage_gate')}; "
                f"translated_main_fair used=0 (banned rows={banned_n}); real-vig consensus_main + real Kalshi asks only; "
                f"Nov 28-29/DNP excluded; exact ceil taker fees; RFQ 1.0854 const and empirical cut; maker diagnostic only.",
                f"3. **Prob gates:** hist B1 prob pass={gc['hist_b1_prob_pass_count']}; "
                f"F3 Kalshi-mid prob pass={gc['f3_mid_prob_pass_count']}; "
                f"F3 devig-B1 proxy prob pass={gc['f3_dev_prob_pass_count']}; "
                f"edge pairs={gc['edge_pairs']}; deployable pairs={gc['deployable_pairs']}.",
                f"4. **F3 ROI:** F3 real-ask taker ROI pass (15+ dates, BH q<=0.05)={gc['f3_roi_pass_count']}; "
                f"primary F3 cell={primary_cell} model={primary_model}; "
                f"frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else 'n/a'}.",
                f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this append; "
                f"shadow_sim maker fill-conditional diagnostic only (<15 dates); temp prediction dumps deleted; "
                f"zero SQLite/live wiring/bets/API/secrets/git commit/push.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
            log("MASTER_FINDINGS.md 5-line verified summary appended")
        elif already:
            log("MASTER_FINDINGS marker already present; append skipped")
        else:
            log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")

    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov["full_f3_coverage_gate"],
        "n_formal_tests": len(formal), "multiplicity": mult,
        "edge_pairs": checks["edge_pairs"], "deployable_pairs": checks["deployable_pairs"],
        "primary_f3_cell": primary_cell, "primary_model": primary_model,
        "frozen_eval": fsum.get("metrics"),
        "blind_result": blind.get("result") if isinstance(blind, dict) else blind,
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
    }), indent=1))


if __name__ == "__main__":
    main()
