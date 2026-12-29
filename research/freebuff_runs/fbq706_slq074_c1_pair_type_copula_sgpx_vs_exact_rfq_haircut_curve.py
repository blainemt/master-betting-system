#!/usr/bin/env python3
"""FBQ-706: SLQ-074 Child #1: Pair-Type Empirical Copula Selection
(Gaussian / Student-t / Clayton / Gumbel) vs Exact 2-Leg Kalshi RFQ Haircut Curve.

Research only. Read-only inputs only. No SQLite writes, no bets, no trading APIs,
no live wiring, no secrets, no git commit/push. Writes only under
research/freebuff_runs/.

Models (causal real-vig / Kalshi devig marginals; dependence is model-specific):
- IND_PROD      : pA * pB (independence / B1 market-close product)
- GAUSS         : bivariate Gaussian copula (symmetric)
- STUDENT_T     : bivariate Student-t(4) copula (symmetric, tail dependence)
- CLAYTON       : Clayton copula (lower-tail; OO uses survival orientation)
- GUMBEL        : Gumbel copula (upper-tail; UU uses CDF orientation)
- CONST_CORR_MID: M_train * pA * pB (SLQ-074 constant-correlation benchmark)
- GAUSS3        : trivariate Gaussian equicorrelation copula for 3-leg combos

Pair taxonomy:
1 same_player_cross_stat (NBA pts/tpm/reb/ast sub-pairs)
2 teammate_pg_ast_x_c_pts_reb (NBA guard AST x center PTS/REB)
3 opponent_pace_linked (NBA opposing-team top-2 pts pairs)
4 nhl_pp1_linemate (NHL same-team top-2 prior PP-share points pairs)
5 nfl_teammate_receiving (NFL same-team receiver pairs, historical WF)
6 ncaab_game_total_x_spread (NCAAB same-game total x spread pairs)
7 same_player_triple (3-leg NBA same-player triples)
8 teammate_triple (3-leg NBA guard AST x center PTS x center REB)

Guardrails (CoS-064):
- translated_main_fair banned (used=0); real-vig consensus_main / book_contract /
  book_game_contract (F1/F2) and real Kalshi asks (F3); exact ceil taker fees.
- ET slate_date from UTC->America/New_York on all joins; Nov 28-29 excluded; DNP
  excluded; F3 15+ ET slate dates and 23k+ legs gate.
- Maker fill-conditional diagnostic only (<15 ET dates); zero maker ROI claims.
- SQLite read-only audit only (data/odds_hist.db via URI mode=ro).
- B=2000 game/ET-date clustered bootstrap, global BH/Holm multiplicity.
- Intermediate prediction dumps are deleted; the named OOS predictions CSV is
  the required study artifact.
"""
from __future__ import annotations

import glob
import importlib.util
import re
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import gammaln, ndtr, ndtri, stdtr, stdtrit

T0 = time.time()
STUDY = "FBQ-706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
TMP_PREDS = HERE / "_fbq706_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq706_tmp_claim.json"
TMP_EVAL = HERE / "_fbq706_tmp_eval.json"

SEED = 7062026
FAST = os.environ.get("FBQ706_FAST", "0") == "1"
B_BOOT = 150 if FAST else 2000
FIT_N = 3000 if FAST else 8000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_TRAIN_N = 80
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    {"name": "F3", "train": ALL_HIST, "test": "2026-27"},
]
H_CONST = 1.0854
H_GRID = [1.00, 1.02, 1.03, 1.05, 1.0854, 1.12, 1.20]
SCENARIOS = [("H_EMP", "emp"), ("H_CONST", "const"), ("H_1.00", "one")]
BANNED_SOURCE = "translated_main_fair"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
COMBOS_JSONL = str(ROOT / "data/real_kalshi_combos.jsonl")
ODDS_HIST = str(ROOT / "data/odds_hist.db")
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FAMILIES = ["GAUSS", "STUDENT_T", "CLAYTON", "GUMBEL"]
ALL_MODELS = ["IND_PROD"] + FAMILIES
PT_SAME = "same_player_cross_stat"
PT_TM = "teammate_pg_ast_x_c_pts_reb"
PT_OPP = "opponent_pace_linked"
PT_NHL = "nhl_pp1_linemate"
PT_NFL = "nfl_teammate_receiving"
PT_NCAAB = "ncaab_game_total_x_spread"
PT_SAME3 = "same_player_triple"
PT_TM3 = "teammate_triple"
PT_ORDER = [PT_SAME, PT_TM, PT_OPP, PT_NHL, PT_NFL, PT_NCAAB, PT_SAME3, PT_TM3]
SUBPAIRS = {
    PT_SAME: ["pts_tpm", "pts_ast", "pts_reb", "reb_ast"],
    PT_TM: ["ast_pts", "ast_reb"],
    PT_OPP: ["pts_pts"],
    PT_NHL: ["pts_pts"],
    PT_NFL: ["rec_yds_rec_yds"],
    PT_NCAAB: ["total_spread"],
    PT_SAME3: ["pts_tpm_reb", "pts_tpm_ast", "pts_reb_ast"],
    PT_TM3: ["ast_pts_reb"],
}


def log(msg):
    print(f"[FBQ706 {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, pd.Timestamp):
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
    return f"{100.0*x:+.{nd}f}%" if pct else f"{x:+.{nd}f}"


def fmt_ci(ci, nd=4, pct=False):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    if not (np.isfinite(ci[0]) and np.isfinite(ci[1])):
        return "n/a"
    return f"[{100*ci[0]:+.{nd}f}%, {100*ci[1]:+.{nd}f}%]" if pct else f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def fee_ceil(p):
    p = np.asarray(p, float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def clip_p(p):
    return np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-7, 1.0 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def brier_vec(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def bh_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(v) for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q = np.clip(ranked, 0.0, 1.0)
    out[np.where(ok)[0][order]] = q
    return out


def holm_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(v) for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    out[np.where(ok)[0]] = np.clip(adj, 0.0, 1.0)
    return out


def c_max_for_p(p):
    p = np.asarray(p, float)
    grid = np.arange(0.01, 1.00, 0.01)
    allin = grid + fee_ceil(grid)
    idx = np.searchsorted(allin, p, side="right") - 1
    out = np.where(idx >= 0, grid[np.clip(idx, 0, len(grid) - 1)], 0.0)
    return out


# ---------------------------------------------------------------------------
# Copulas: binary joint hit probability P(Y1=1, Y2=1) with marginals pA, pB
# ---------------------------------------------------------------------------
GL_X, GL_W = np.polynomial.legendre.leggauss(28)
GL_T = 0.5 * (GL_X + 1.0)
GL_W = 0.5 * GL_W
TAU_GRID = np.linspace(-0.25, 0.80, 15)
GUMBEL_GRID = [1.0, 1.05, 1.10, 1.20, 1.35, 1.55, 1.80, 2.20, 2.80, 3.60]
CLAYTON_GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.55, 0.80, 1.20, 1.80, 2.70, 3.80]
TAU3_GRID = np.linspace(0.0, 0.75, 16)


def bvn_surv(u, v, rho):
    u = np.clip(np.asarray(u, float), 1e-7, 1.0 - 1e-7).ravel()
    v = np.clip(np.asarray(v, float), 1e-7, 1.0 - 1e-7).ravel()
    rho = float(np.clip(rho, -0.85, 0.85))
    a = ndtri(u)
    b = ndtri(v)
    s = math.sqrt(max(1.0 - rho * rho, 1e-8))
    L = 10.0
    out = np.empty(a.size)
    chunk = 8000
    for i in range(0, a.size, chunk):
        ai = a[i:i + chunk]
        bi = b[i:i + chunk]
        z = ai[:, None] + L * GL_T[None, :]
        integ = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi) * ndtr((rho * z - bi[:, None]) / s)
        out[i:i + chunk] = L * (integ @ GL_W)
    return np.clip(out, 0.0, 1.0)


def t_surv(u, v, rho, df=4.0):
    u = np.asarray(u, float).ravel()
    v = np.asarray(v, float).ravel()
    rho_a = np.broadcast_to(np.asarray(rho, float), u.shape).ravel()
    out = np.zeros(u.size)
    out = np.where(v <= 0, 1.0 - u, out)
    out = np.where(u <= 0, 1.0 - v, out)
    out = np.where((u >= 1) | (v >= 1), 0.0, out)
    act = (u > 0) & (v > 0) & (u < 1) & (v < 1)
    if np.any(act):
        ua = u[act]
        va = v[act]
        ra = np.clip(rho_a[act], -0.85, 0.85)
        L = 10.0
        a = stdtrit(df, np.clip(ua, 1e-12, 1.0 - 1e-12))
        b = stdtrit(df, np.clip(va, 1e-12, 1.0 - 1e-12))
        cst = math.exp(gammaln((df + 1.0) / 2.0) - gammaln(df / 2.0)) / math.sqrt(df * math.pi)
        res = np.empty(ua.size)
        chunk = 6000
        for i in range(0, ua.size, chunk):
            ai, bi, ri = a[i:i + chunk], b[i:i + chunk], ra[i:i + chunk]
            x = ai[:, None] + L * GL_T[None, :]
            pdf = cst * (1.0 + x * x / df) ** (-(df + 1.0) / 2.0)
            scale = np.sqrt(np.maximum((df + x * x) * (1.0 - ri[:, None] ** 2) / (df + 1.0), 1e-8))
            cond = stdtr(df + 1.0, (ri[:, None] * x - bi[:, None]) / scale)
            res[i:i + chunk] = L * ((pdf * cond) @ GL_W)
        out[act] = np.clip(res, 0.0, 1.0)
    return out


def gumbel_C(u, v, th):
    u = np.clip(u, 1e-9, 1.0 - 1e-9)
    v = np.clip(v, 1e-9, 1.0 - 1e-9)
    th = max(float(th), 1.0)
    if th <= 1.000001:
        return u * v
    return np.exp(-(((-np.log(u)) ** th + (-np.log(v)) ** th) ** (1.0 / th)))


def clayton_C(u, v, th):
    u = np.clip(u, 1e-9, 1.0 - 1e-9)
    v = np.clip(v, 1e-9, 1.0 - 1e-9)
    th = max(float(th), 1e-4)
    if th <= 1e-3:
        return u * v
    return (u ** (-th) + v ** (-th) - 1.0) ** (-1.0 / th)


def predict_family(fam, pA, pB, side, par):
    pA = clip_p(pA)
    pB = clip_p(pB)
    if fam == "IND_PROD":
        return clip_p(pA * pB)
    if fam == "GAUSS":
        rho = float(par)
        return clip_p(bvn_surv(1.0 - pA, 1.0 - pB, rho))
    if fam == "STUDENT_T":
        rho = float(par)
        return clip_p(t_surv(1.0 - pA, 1.0 - pB, rho, df=4.0))
    th = float(par)
    if fam == "GUMBEL":
        if side == "OO":
            return clip_p(1.0 - (1.0 - pA) - (1.0 - pB) + gumbel_C(1.0 - pA, 1.0 - pB, th))
        return clip_p(gumbel_C(pA, pB, th))
    if fam == "CLAYTON":
        if side == "OO":
            return clip_p(1.0 - (1.0 - pA) - (1.0 - pB) + clayton_C(1.0 - pA, 1.0 - pB, th))
        return clip_p(clayton_C(pA, pB, th))
    raise ValueError(fam)


def fit_family(fam, pA, pB, y, side):
    pA = clip_p(pA)
    pB = clip_p(pB)
    y = np.asarray(y, float)
    if len(pA) > FIT_N:
        rng = np.random.default_rng(SEED + 17)
        idx = np.sort(rng.choice(len(pA), size=FIT_N, replace=False))
        pA, pB, y = pA[idx], pB[idx], y[idx]
    if fam == "IND_PROD":
        return 0.0
    if fam in ("GAUSS", "STUDENT_T"):
        best = (1e9, 0.0)
        for tau in TAU_GRID:
            rho = math.sin(math.pi * float(tau) / 2.0)
            l = float(np.mean(logloss_vec(y, predict_family(fam, pA, pB, side, rho))))
            if l < best[0]:
                best = (l, rho)
        return float(best[1])
    grid = GUMBEL_GRID if fam == "GUMBEL" else CLAYTON_GRID
    best = (1e9, grid[0])
    for th in grid:
        l = float(np.mean(logloss_vec(y, predict_family(fam, pA, pB, side, th))))
        if l < best[0]:
            best = (l, float(th))
    return float(best[1])


def gauss3_surv(p1, p2, p3, R):
    r12, r13, r23 = float(R[0, 1]), float(R[0, 2]), float(R[1, 2])
    a1 = ndtri(1.0 - clip_p(p1))
    a2 = ndtri(1.0 - clip_p(p2))
    a3 = ndtri(1.0 - clip_p(p3))
    L = 10.0
    z = a1[:, None] + L * GL_T[None, :]
    s12 = math.sqrt(max(1.0 - r12 * r12, 1e-8))
    s13 = math.sqrt(max(1.0 - r13 * r13, 1e-8))
    b2 = (a2[:, None] - r12 * z) / s12
    b3 = (a3[:, None] - r13 * z) / s13
    rho_c = float(np.clip((r23 - r12 * r13) / max(s12 * s13, 1e-8), -0.85, 0.85))
    phi = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
    bv = bvn_surv(ndtr(b2).ravel(), ndtr(b3).ravel(), rho_c).reshape(z.shape)
    return clip_p(L * ((phi * bv) @ GL_W))


def predict_gauss3(p1, p2, p3, rho):
    R = np.array([[1.0, rho, rho], [rho, 1.0, rho], [rho, rho, 1.0]], float)
    return gauss3_surv(p1, p2, p3, R)


def fit_gauss3(p1, p2, p3, y):
    p1, p2, p3, y = clip_p(p1), clip_p(p2), clip_p(p3), np.asarray(y, float)
    if len(p1) > min(FIT_N, 4000):
        rng = np.random.default_rng(SEED + 23)
        idx = np.sort(rng.choice(len(p1), size=min(FIT_N, 4000), replace=False))
        p1, p2, p3, y = p1[idx], p2[idx], p3[idx], y[idx]
    best = (1e9, 0.0)
    for tau in TAU3_GRID:
        rho = math.sin(math.pi * float(tau) / 2.0)
        l = float(np.mean(logloss_vec(y, predict_gauss3(p1, p2, p3, rho))))
        if l < best[0]:
            best = (l, rho)
    return float(best[1])


# ---------------------------------------------------------------------------
# Cluster bootstrap helpers (game gid and ET slate_date clusters)
# ---------------------------------------------------------------------------
def _cluster_codes(df, col):
    if col not in df.columns:
        return None, 0
    codes, uniq = pd.factorize(df[col].astype(str).to_numpy(), sort=False)
    return codes.astype(int), len(uniq)


def boot_delta(vals, df, cluster_col, B, seed, improvement="lower"):
    """Bootstrap mean of per-row vals by cluster. p = one-sided p for improvement."""
    codes, K = _cluster_codes(df, cluster_col)
    vals = np.asarray(vals, float)
    ok = np.isfinite(vals)
    if codes is None or K < 2 or ok.sum() < 2:
        return {"mean": None, "ci95": None, "p_raw": None, "n_clusters": int(K or 0)}
    codes = codes[ok]
    vals = vals[ok]
    # re-factorize after filtering
    codes, uniq = pd.factorize(codes, sort=False)
    K = len(uniq)
    sums = np.bincount(codes, weights=vals, minlength=K)
    cnts = np.bincount(codes, minlength=K).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, K, size=(B, K))
    num = sums[idx].sum(axis=1)
    den = np.maximum(cnts[idx].sum(axis=1), 1.0)
    draws = num / den
    mean = float(np.mean(vals))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    if improvement == "lower":
        p = float(np.mean(draws >= 0.0))
    else:
        p = float(np.mean(draws <= 0.0))
    return {"mean": mean, "ci95": [float(lo), float(hi)], "p_raw": p,
            "n_clusters": int(K), "boot_sd": float(np.std(draws))}


def boot_roi(profit, cost, df, cluster_col, B, seed):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, K = _cluster_codes(df, cluster_col)
    ok = np.isfinite(profit) & np.isfinite(cost)
    if codes is None or K < 2 or ok.sum() < 2:
        return {"roi": None, "ci95": None, "p_raw": None, "n_clusters": int(K or 0)}
    codes = codes[ok]
    profit, cost = profit[ok], cost[ok]
    codes, uniq = pd.factorize(codes, sort=False)
    K = len(uniq)
    sp = np.bincount(codes, weights=profit, minlength=K)
    sc = np.bincount(codes, weights=cost, minlength=K)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, K, size=(B, K))
    num = sp[idx].sum(axis=1)
    den = sc[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"roi": None, "ci95": None, "p_raw": None, "n_clusters": int(K)}
    roi = float(np.sum(profit) / max(np.sum(cost), 1e-12))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = float(np.mean(draws <= 0.0))
    return {"roi": roi, "ci95": [float(lo), float(hi)], "p_raw": p,
            "n_clusters": int(K), "boot_sd": float(np.std(draws))}


def cluster_pair_stats(vals, df, seed, improvement="lower", B=B_BOOT):
    """Return gid and date clustered bootstrap summaries + conservative p = max(p_gid,p_date)."""
    g = boot_delta(vals, df, "gid", B, seed, improvement)
    d = boot_delta(vals, df, "date", B, seed + 101, improvement)
    ps = [x for x in [g.get("p_raw"), d.get("p_raw")] if x is not None]
    return {"gid": g, "date": d,
            "p_cons": float(max(ps)) if ps else None,
            "mean": g.get("mean") if g.get("mean") is not None else d.get("mean"),
            "ci95_gid": g.get("ci95"), "ci95_date": d.get("ci95")}


def cluster_roi_stats(profit, cost, df, seed, B=B_BOOT):
    g = boot_roi(profit, cost, df, "gid", B, seed)
    d = boot_roi(profit, cost, df, "date", B, seed + 101)
    ps = [x for x in [g.get("p_raw"), d.get("p_raw")] if x is not None]
    return {"roi": g.get("roi") if g.get("roi") is not None else d.get("roi"),
            "ci95_gid": g.get("ci95"), "ci95_date": d.get("ci95"),
            "p_gid": g.get("p_raw"), "p_date": d.get("p_raw"),
            "p_cons": float(max(ps)) if ps else None,
            "n_clusters_gid": g.get("n_clusters"), "n_clusters_date": d.get("n_clusters")}


# ---------------------------------------------------------------------------
# Data loading and causal feature construction
# ---------------------------------------------------------------------------
F550 = _load_mod("fbq550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F622 = _load_mod("fbq622", HERE / "fbq622_containment_sgp_vs_rfq.py")
F683 = _load_mod("fbq683", HERE / "fbq683_exec_true_2leg_rfq_haircut_taxonomy_no_nth_root_smear.py")


def load_nba_hist_legs():
    con = duckdb.connect()
    q = f"""
        WITH b AS (
            SELECT DISTINCT gid, player, stat, line, pid, team, opp,
                   posg_pf AS posg, date_et, season
            FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')
        )
        SELECT DISTINCT l.gid, CAST(l.season AS VARCHAR) season,
               CAST(l.date AS VARCHAR) date, l.entity player, l.market,
               CAST(l.line AS DOUBLE) line, upper(CAST(l.side AS VARCHAR)) side,
               CAST(l.fair AS DOUBLE) fair, CAST(l.ask AS DOUBLE) ask,
               CAST(l.hit AS DOUBLE) hit, CAST(b.pid AS VARCHAR) pid,
               b.team, b.opp, b.posg
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') l
        JOIN b ON l.gid=b.gid AND l.entity=b.player AND l.market=b.stat AND l.line=b.line
        WHERE l.sport='NBA' AND l.price_source='consensus_main'
          AND l.market IN ('pts','tpm','reb','ast')
    """
    legs = con.execute(q).fetchdf()
    con.close()
    legs["date"] = legs["date"].astype(str).str[:10]
    legs["season"] = legs["season"].astype(str)
    legs = legs[~legs["date"].str[5:10].isin(NOV_EXCL)].copy()
    legs = legs.drop_duplicates(["gid", "pid", "market", "side"]).reset_index(drop=True)
    for c in ["line", "fair", "ask", "hit"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs = legs[(legs["fair"].between(0.01, 0.99)) & (legs["ask"].between(0.01, 0.99)) &
                legs["hit"].notna()].copy()
    legs["y"] = (legs["hit"] > 0.5).astype(int)
    legs["pid"] = legs["pid"].astype(str)
    return legs.sort_values(["date", "gid", "pid", "market", "side"], kind="mergesort").reset_index(drop=True)


def build_nba_features(pg_all, tg_all):
    pg = pg_all.copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "played"]:
        if c in pg.columns:
            pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    pg = pg[pg.get("played", 1).astype(float) > 0.5].copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = pg.groupby("pid", sort=False)
    pg["prior_min_mean"] = gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    pg["prior_min_sd"] = gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std())
    pg["prior_min_cv"] = (pg["prior_min_sd"] / pg["prior_min_mean"].replace(0, np.nan)).fillna(0.5)
    pg["prior_pts_mean"] = gp["pts"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).fillna(0.0)
    pg["prior_ast_mean"] = gp["ast"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).fillna(0.0)
    pg["prior_reb_mean"] = gp["reb"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).fillna(0.0)
    tg = tg_all.copy()
    tg["pace_est"] = pd.to_numeric(tg.get("pace_est"), errors="coerce").fillna(100.0).clip(80.0, 130.0)
    tg["gid"] = tg["gid"].astype(str)
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    tg["prior_pace"] = tg.groupby("team", sort=False)["pace_est"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    tg["prior_pace"] = tg["prior_pace"].fillna(tg["pace_est"]).fillna(100.0)
    feat = pg[["gid", "pid", "team", "date_et", "season", "prior_min_mean",
               "prior_min_cv", "prior_pts_mean", "prior_ast_mean", "prior_reb_mean"]].copy()
    feat = feat.merge(tg[["gid", "team", "prior_pace"]].drop_duplicates(["gid", "team"]),
                      on=["gid", "team"], how="left")
    feat["prior_pace"] = feat["prior_pace"].fillna(100.0)
    feat = feat.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    return feat


def load_f3_nba_panel():
    con = duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = F622.load_results_counts_and_meta(con)
    entry = F622.load_f3_nba_legs(con)
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    long, f3_cov = F622.match_f3_to_box(entry, raw_pg)
    con.close()
    if len(long):
        long = long.sort_values(["date", "gid", "pid", "market", "side", "line", "ticker"],
                                kind="mergesort").reset_index(drop=True)
        long["gid"] = long["gid"].astype(str)
        long["pid"] = long["pid"].astype(str)
        long["date"] = long["date"].astype(str)
        for c in ["ask", "bid", "mid", "devig_fair", "y", "line"]:
            long[c] = pd.to_numeric(long[c], errors="coerce")
    cov = {
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)),
        "matched_nba_legs": int(len(long)),
        "matched_nba_dates": int(long["date"].nunique()) if len(long) else 0,
        "matched_nba_games": int(long["gid"].nunique()) if len(long) else 0,
        **f3_cov,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and
                                        valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(len(long) > 0 and long["date"].nunique() >= 15),
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    return long, cov, pg_all, tg_all


def load_f3_other_legs():
    """F3 NHL KXNHLPTS + NCAAB total/spread from FBQ-683 main-line loader, both sides."""
    f3, audit = F683.load_f3_legs()
    keep = f3[f3["sport"].isin(["NHL", "NCAAB"])].copy()
    keep = keep[keep["series"].isin(["KXNHLPTS", "KXNCAAMBTOTAL", "KXNCAAMBSPREAD"])].copy()
    keep["gid"] = keep["gid"].astype(str)
    keep["date"] = keep["slate_date"].astype(str)
    keep["side"] = "YES"
    if "posg" not in keep.columns:
        keep["posg"] = ""
    for c in ["ask", "bid", "mid", "devig_fair", "y", "line", "yes_bid", "yes_ask",
              "no_bid", "no_ask", "mid_yes", "mid_no"]:
        keep[c] = pd.to_numeric(keep[c], errors="coerce")
    # derive NO side rows with spread<=0.05 and valid ask/bid
    no = keep.copy()
    no["side"] = "NO"
    no["ask"] = no["no_ask"]
    no["bid"] = no["no_bid"]
    no["mid"] = 0.5 * (no["no_bid"] + no["no_ask"])
    no["devig_fair"] = np.where((no["mid_yes"] + no["mid_no"]) > 0,
                                 no["mid"] / (no["mid_yes"] + no["mid_no"]), np.nan)
    no["y"] = 1.0 - no["y"]
    sp_no = no["no_ask"] - no["no_bid"]
    ok_no = (no["no_ask"] > 0) & (no["no_ask"] < 1) & (no["no_bid"] > 0) & \
            (sp_no >= 0) & (sp_no <= SPREAD_MAX + 1e-9) & no["devig_fair"].between(0.01, 0.99)
    no = no[ok_no].copy()
    yes = keep.copy()
    sp_yes = yes["yes_ask"] - yes["yes_bid"]
    ok_yes = (yes["ask"] > 0) & (yes["ask"] < 1) & (yes["bid"] > 0) & \
             (sp_yes >= 0) & (sp_yes <= SPREAD_MAX + 1e-9) & yes["devig_fair"].between(0.01, 0.99)
    yes = yes[ok_yes].copy()
    out = pd.concat([yes, no], ignore_index=True)
    out = out.drop(columns=["hit"], errors="ignore")
    out["y_n"] = (out["y"] > 0.5).astype(int)
    if len(out):
        out = out.sort_values(["date", "gid", "series", "player", "side", "line", "ticker"],
                              kind="mergesort").reset_index(drop=True)
    return out, audit


def load_hist_other_legs():
    """Historical NHL points, NFL rec yards, NCAAB game total/spread (real book contracts)."""
    con = duckdb.connect()
    nhl = con.execute(f"""
        SELECT DISTINCT gid, CAST(season AS VARCHAR) season, CAST(date AS VARCHAR) date,
               entity player, market, CAST(line AS DOUBLE) line,
               upper(CAST(side AS VARCHAR)) side, CAST(fair AS DOUBLE) fair,
               CAST(ask AS DOUBLE) ask, CAST(hit AS DOUBLE) hit
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}')
        WHERE sport='NHL' AND price_source='book_contract' AND market='player_points'
    """).fetchdf()
    nfl = con.execute(f"""
        SELECT DISTINCT gid, CAST(season AS VARCHAR) season, CAST(date AS VARCHAR) date,
               entity player, market, CAST(line AS DOUBLE) line,
               upper(CAST(side AS VARCHAR)) side, CAST(fair AS DOUBLE) fair,
               CAST(ask AS DOUBLE) ask, CAST(hit AS DOUBLE) hit
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}')
        WHERE sport='NFL' AND price_source='book_contract' AND market='player_reception_yds'
    """).fetchdf()
    ncaab = con.execute(f"""
        SELECT DISTINCT gid, CAST(season AS VARCHAR) season, CAST(date AS VARCHAR) date,
               entity, market, CAST(line AS DOUBLE) line,
               upper(CAST(side AS VARCHAR)) side, CAST(fair AS DOUBLE) fair,
               CAST(ask AS DOUBLE) ask, CAST(hit AS DOUBLE) hit
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}')
        WHERE sport='NCAAB' AND price_source='book_game_contract'
          AND market IN ('total','spread')
    """).fetchdf()
    nhl_map = con.execute(f"""
        SELECT DISTINCT CAST(pid AS VARCHAR) pid, lower(trim(player)) player_l
        FROM read_parquet('{HERE / 'fs_nhl_contracts_features.parquet'}')
        WHERE player IS NOT NULL AND player != ''
    """).fetchdf()
    nhl_ds = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid, team,
               CAST(date AS VARCHAR) date, CAST(pp_share AS DOUBLE) pp_share
        FROM read_parquet('{HERE / 'fs_nhl_dataset.parquet'}')
        WHERE pp_share IS NOT NULL AND pid IS NOT NULL
    """).fetchdf()
    nfl_ds = con.execute(f"""
        SELECT DISTINCT CAST(gid AS VARCHAR) gid, lower(trim(player_name)) name_l, team
        FROM read_parquet('{HERE / 'fs_nfl_dataset.parquet'}')
        WHERE player_name IS NOT NULL AND player_name != ''
    """).fetchdf()
    con.close()
    def _clean_legs(x):
        x = x.copy()
        x["date"] = x["date"].astype(str).str[:10]
        x["season"] = x["season"].astype(str)
        x["gid"] = x["gid"].astype(str)
        x = x[~x["date"].str[5:10].isin(NOV_EXCL)].copy()
        for c in ["line", "fair", "ask", "hit"]:
            x[c] = pd.to_numeric(x[c], errors="coerce")
        x = x[(x["fair"].between(0.01, 0.99)) & (x["ask"].between(0.01, 0.99)) &
              x["hit"].notna()].copy()
        x["y"] = (x["hit"] > 0.5).astype(int)
        return x
    nhl, nfl, ncaab = _clean_legs(nhl), _clean_legs(nfl), _clean_legs(ncaab)
    # ---- NHL prior pp_share (strictly prior 10 games per pid, fallback player mean)
    nhl_ds = nhl_ds.sort_values(["pid", "date", "gid"], kind="mergesort").reset_index(drop=True)
    nhl_ds["pp_share"] = pd.to_numeric(nhl_ds["pp_share"], errors="coerce")
    nhl_ds["prior_pp_share"] = nhl_ds.groupby("pid", sort=False)["pp_share"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    pmean = nhl_ds.groupby("pid", sort=False)["pp_share"].transform("mean")
    nhl_ds["prior_pp_share"] = nhl_ds["prior_pp_share"].fillna(pmean).fillna(0.3)
    nhl["player_l"] = nhl["player"].astype(str).str.lower().str.strip()
    nhl = nhl.merge(nhl_map.drop_duplicates("player_l"), on="player_l", how="left")
    nhl["pid"] = nhl["pid"].fillna("").astype(str)
    nhl.loc[nhl["pid"].eq(""), "pid"] = "NA_" + nhl.loc[nhl["pid"].eq(""), "player_l"]
    nhl = nhl.merge(nhl_ds[["gid", "pid", "team", "prior_pp_share"]].drop_duplicates(["gid", "pid"]),
                    on=["gid", "pid"], how="left")
    nhl["prior_pp_share"] = pd.to_numeric(nhl["prior_pp_share"], errors="coerce")
    nhl["prior_pp_share"] = nhl["prior_pp_share"].fillna(0.3)
    nhl = nhl.drop_duplicates(["gid", "player_l", "side"]).reset_index(drop=True)
    # ---- NFL team mapping
    nfl["name_l"] = nfl["player"].astype(str).str.lower().str.strip()
    nfl = nfl.merge(nfl_ds, on=["gid", "name_l"], how="left")
    nfl = nfl.dropna(subset=["team"]).drop_duplicates(["gid", "name_l", "side"]).reset_index(drop=True)
    nfl["pid"] = nfl["name_l"]
    nfl["player_l"] = nfl["name_l"]
    return nhl, nfl, ncaab, nhl_ds


# ---------------------------------------------------------------------------
# Empirical Kalshi RFQ haircut curve H(pair_type, price) from real combos
# ---------------------------------------------------------------------------
def audit_empirical_rfq():
    raw = [json.loads(l) for l in open(COMBOS_JSONL) if l.strip()]
    recs, skipped = [], {"no_price": 0, "no_legs": 0, "no_ask": 0, "cut_range": 0,
                         "ingame": 0, "nov_excl": 0, "lt2": 0}
    for r in raw:
        price, pk = F622.rfq_get_price(r)
        legs = F622.rfq_get_legs(r)
        if price is None:
            skipped["no_price"] += 1
            continue
        if not legs:
            skipped["no_legs"] += 1
            continue
        n = len(legs)
        if n < 2:
            skipped["lt2"] += 1
            continue
        asks = [F622.rfq_get_ask(l) for l in legs]
        if not all(a is not None and 0 < a < 1 for a in asks):
            skipped["no_ask"] += 1
            continue
        prod = math.prod(asks)
        if prod <= 0:
            continue
        cut = price / prod
        if not (0.2 < cut < 5.0):
            skipped["cut_range"] += 1
            continue
        date = str(r.get("slate_date") or r.get("date") or r.get("placed_at") or "")[:10]
        mmdd = date[5:10] if len(date) >= 10 else ""
        ingame = bool(r.get("in_game")) or bool(r.get("live")) or (r.get("in_game_legs") or 0) > 0
        src = str(r.get("source") or "") + " " + str(r.get("tag") or "")
        if re.search(r"live|ingame|in_game", src, re.I):
            ingame = True
        if ingame:
            skipped["ingame"] += 1
            continue
        if mmdd in NOV_EXCL:
            skipped["nov_excl"] += 1
            continue
        cont = F622.rfq_containment(legs)
        side_cat = cont[0]["side_cat"] if cont else None
        c1 = cut ** (1.0 / n)
        recs.append({"cut": float(cut), "n": int(n), "price": float(price), "prod": float(prod),
                     "c1": float(c1), "h2": float(c1 ** 2), "h3": float(c1 ** 3),
                     "date": date, "containment": bool(cont), "side_cat": side_cat,
                     "direct2": bool(n == 2)})
    rec = pd.DataFrame(recs)
    if len(rec) == 0:
        return {"pregame_rows": 0, "skipped": skipped, "error": "no_rows"}

    def _fit_slope(sub):
        if len(sub) < 25:
            return None
        X = np.column_stack([np.ones(len(sub)), np.log(np.maximum(sub["price"], 0.002)),
                             np.log(sub["n"].astype(float))])
        yv = np.log(np.maximum(sub["c1"].to_numpy(float), 1e-6))
        beta = np.linalg.lstsq(X, yv, rcond=None)[0]
        return {"a": float(beta[0]), "b_price": float(beta[1]), "c_logn": float(beta[2]),
                "n": int(len(sub))}

    def _subset_stats(sub, label):
        if len(sub) == 0:
            return {"n": 0}
        rng = np.random.default_rng(SEED + 31)
        h2 = sub["h2"].to_numpy(float)
        h3 = sub["h3"].to_numpy(float)
        B = 600 if FAST else 2000
        idx = rng.integers(0, len(sub), size=(B, len(sub)))
        b2 = np.median(h2[idx], axis=1)
        b3 = np.median(h3[idx], axis=1)
        return {"n": int(len(sub)), "h2_median": float(np.median(h2)),
                "h2_ci95": [float(np.percentile(b2, 2.5)), float(np.percentile(b2, 97.5))],
                "h3_median": float(np.median(h3)),
                "h3_ci95": [float(np.percentile(b3, 2.5)), float(np.percentile(b3, 97.5))],
                "median_price": float(np.median(sub["price"])),
                "n_legs_median": float(np.median(sub["n"]))}

    cont = rec[rec["containment"]]
    non = rec[~rec["containment"]]
    subsets = {
        "containment_all": cont,
        "containment_YES_YES": rec[rec["side_cat"].eq("YES_YES")],
        "containment_NO_NO": rec[rec["side_cat"].eq("NO_NO")],
        "containment_MIXED": rec[rec["side_cat"].eq("MIXED")],
        "noncontainment_all": non,
        "noncontainment_YES_YES": non[non["side_cat"].isna()] if len(non) else non,
        "all_pregame": rec,
    }
    stats = {k: _subset_stats(v, k) for k, v in subsets.items()}
    # price slope on non-containment and containment separately, fallback pooled
    slope_non = _fit_slope(non)
    slope_cont = _fit_slope(cont)
    slope_all = _fit_slope(rec)
    b_price = (slope_non or slope_all or {}).get("b_price", 0.0)
    b_cont = (slope_cont or slope_all or {}).get("b_price", b_price)

    def h_emp(pair_type, side, n_legs, price):
        """Empirical haircut multiplier H(pair_type, price) for 2/3-leg combos."""
        price = float(np.clip(price if np.isfinite(price) else 0.1, 0.002, 0.95))
        is_contain = pair_type in (PT_SAME, PT_SAME3)
        if is_contain:
            key = "containment_YES_YES" if side == "OO" else "containment_NO_NO"
            if stats.get(key, {}).get("n", 0) < 8:
                key = "containment_all"
            st = stats.get(key, stats["containment_all"])
            bb = b_cont
        else:
            st = stats["noncontainment_all"] if stats["noncontainment_all"].get("n", 0) >= 5 else stats["all_pregame"]
            bb = b_price
        base_h = st.get("h2_median" if n_legs == 2 else "h3_median", 1.03 if n_legs == 2 else 1.045)
        pref = st.get("median_price", float(np.median(rec["price"]))) or 0.1
        h = float(base_h) * (price / max(pref, 1e-4)) ** float(bb)
        return float(np.clip(h, 0.90, 1.60))

    return {
        "total_rows": int(len(raw)), "pregame_parsed_rows": int(len(rec)),
        "skipped": skipped, "method_counts_pregame": {"price/prod_asks": int(len(rec))},
        "direct_2leg_pregame_rows": int(rec["direct2"].sum()),
        "by_subset": stats,
        "price_slope": {"noncontainment": slope_non, "containment": slope_cont,
                        "pooled": slope_all},
        "h_emp_curve": {
            "description": "H(pair_type, side, n_legs, price) = flat_median_H * (price/median_price)^b_price, clipped [0.90,1.60]; containment taxonomy for same-player pairs, noncontainment for cross-player pairs.",
            "b_price_noncontainment": b_price, "b_price_containment": b_cont,
            "examples": {f"price={p}": {"same_O": h_emp(PT_SAME, "OO", 2, p),
                                          "same_U": h_emp(PT_SAME, "UU", 2, p),
                                          "cross_O": h_emp(PT_TM, "OO", 2, p),
                                          "cross3_U": h_emp(PT_TM3, "UU", 3, p)}
                         for p in (0.02, 0.05, 0.10, 0.20, 0.35)},
        },
        "canonical_conservative_H": H_CONST,
        "direct_2leg_note": "True same-game 2-leg RFQ quotes remain absent in primary logs (FBQ-683); haircut surface inferred from pregame combo price/prod(ask) per-leg geometric cuts by containment taxonomy and price.",
    }


# ---------------------------------------------------------------------------
# Pair builders (standardized columns)
# ---------------------------------------------------------------------------
def _std_pair(a, b, ptype, subpair, side, pcol="fair", midcol="fair", askcol="ask"):
    out = pd.DataFrame({
        "ptype": ptype, "subpair": subpair, "side": side,
        "date": a["date"].astype(str).to_numpy(),
        "gid": a["gid"].astype(str).to_numpy(),
        "season": a.get("season", pd.Series([""] * len(a))).astype(str).to_numpy() if "season" in a else "",
        "pA": np.clip(pd.to_numeric(a[pcol], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5),
        "pB": np.clip(pd.to_numeric(b[pcol], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5),
        "midA": np.clip(pd.to_numeric(a[midcol], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5),
        "midB": np.clip(pd.to_numeric(b[midcol], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5),
        "askA": np.clip(pd.to_numeric(a[askcol], errors="coerce").to_numpy(float), 1e-5, 0.999),
        "askB": np.clip(pd.to_numeric(b[askcol], errors="coerce").to_numpy(float), 1e-5, 0.999),
        "yA": pd.to_numeric(a["hit"], errors="coerce").fillna(0).astype(int).to_numpy() if "hit" in a else a.get("y", pd.Series([0] * len(a))).astype(int).to_numpy(),
        "yB": pd.to_numeric(b["hit"], errors="coerce").fillna(0).astype(int).to_numpy() if "hit" in b else b.get("y", pd.Series([0] * len(b))).astype(int).to_numpy(),
        "pidA": a["pid"].astype(str).to_numpy() if "pid" in a else "",
        "pidB": b["pid"].astype(str).to_numpy() if "pid" in b else "",
        "teamA": a["team"].astype(str).to_numpy() if "team" in a else "",
        "teamB": b["team"].astype(str).to_numpy() if "team" in b else "",
        "feat_pace": a["prior_pace"].to_numpy(float) if "prior_pace" in a else np.nan,
        "feat_min_cv": a["prior_min_cv"].to_numpy(float) if "prior_min_cv" in a else np.nan,
        "feat_pp": a["prior_pp_share"].to_numpy(float) if "prior_pp_share" in a else np.nan,
    })
    if "prior_pace" in b:
        out["feat_pace"] = 0.5 * (out["feat_pace"].to_numpy(float) + b["prior_pace"].to_numpy(float))
    if "prior_min_cv" in b:
        out["feat_min_cv"] = 0.5 * (out["feat_min_cv"].to_numpy(float) + b["prior_min_cv"].to_numpy(float))
    if "prior_pp_share" in b:
        out["feat_pp"] = 0.5 * (out["feat_pp"].to_numpy(float) + b["prior_pp_share"].to_numpy(float))
    out["y"] = (out["yA"] > 0.5).astype(int) * (out["yB"] > 0.5).astype(int)
    out["base_ask"] = np.clip(out["askA"] * out["askB"], 1e-5, 0.999)
    out["base_fair"] = np.clip(out["pA"] * out["pB"], 1e-6, 1.0 - 1e-6)
    out["base_mid"] = np.clip(out["midA"] * out["midB"], 1e-6, 1.0 - 1e-6)
    return out


def _collect_hist_2leg(legs, feat,
                       ptype, side):
    """Build all 2-leg historical pair frames for one ptype/side."""
    L = legs[legs["side"] == side].copy()
    L["pid"] = L["pid"].astype(str)
    if feat is not None and len(feat):
        L = L.merge(feat[["gid", "pid", "prior_min_cv", "prior_pts_mean", "prior_ast_mean",
                          "prior_reb_mean", "prior_pace"]],
                    on=["gid", "pid"], how="left")
        L["prior_pace"] = pd.to_numeric(L["prior_pace"], errors="coerce").fillna(100.0)
        L["prior_min_cv"] = pd.to_numeric(L["prior_min_cv"], errors="coerce").fillna(0.5)
        L["prior_pts_mean"] = pd.to_numeric(L["prior_pts_mean"], errors="coerce").fillna(0.0)
        L["prior_ast_mean"] = pd.to_numeric(L["prior_ast_mean"], errors="coerce").fillna(0.0)
        L["prior_reb_mean"] = pd.to_numeric(L["prior_reb_mean"], errors="coerce").fillna(0.0)
    else:
        L["prior_pace"] = 100.0
        L["prior_min_cv"] = 0.5
        L["prior_pts_mean"] = 0.0
        L["prior_ast_mean"] = 0.0
        L["prior_reb_mean"] = 0.0
    out = {}
    if ptype == PT_SAME:
        for m1, m2 in [("pts", "tpm"), ("pts", "ast"), ("pts", "reb"), ("reb", "ast")]:
            sub = f"{m1}_{m2}"
            a = L[L["market"] == m1].copy()
            b = L[L["market"] == m2].copy()
            j = a.merge(b, on=["gid", "pid", "date", "season"], suffixes=("A", "B"))
            if len(j) == 0:
                continue
            # restore feature columns after suffix
            for c in ["prior_pace", "prior_min_cv"]:
                if c + "A" in j.columns:
                    j[c] = j[c + "A"]
            j["ptype"] = ptype
            j["subpair"] = sub
            j["side"] = side
            j["yA"] = j["hitA"].astype(int)
            j["yB"] = j["hitB"].astype(int)
            j["pA"] = j["fairA"]
            j["pB"] = j["fairB"]
            j["midA"] = j["fairA"]
            j["midB"] = j["fairB"]
            j["pidA"] = j["pid"].astype(str)
            j["pidB"] = j["pid"].astype(str)
            j["y"] = (j["yA"] > 0).astype(int) * (j["yB"] > 0).astype(int)
            j["base_ask"] = np.clip(j["askA"] * j["askB"], 1e-5, 0.999)
            j["base_fair"] = np.clip(j["pA"] * j["pB"], 1e-6, 1 - 1e-6)
            j["base_mid"] = j["base_fair"]
            keep = ["ptype", "subpair", "side", "date", "gid", "season", "pA", "pB", "midA", "midB",
                    "askA", "askB", "yA", "yB", "y", "base_ask", "base_fair", "base_mid", "pidA", "pidB",
                    "teamA", "teamB", "prior_pace", "prior_min_cv"]
            keep = [c for c in keep if c in j.columns]
            j = j[keep].rename(columns={"prior_pace": "feat_pace", "prior_min_cv": "feat_min_cv"})
            j["feat_pp"] = np.nan
            out[sub] = j.reset_index(drop=True)
    elif ptype == PT_TM:
        for m2 in ["pts", "reb"]:
            sub = f"ast_{m2}"
            a = L[(L["market"] == "ast") & (L["posg"] == "G")].copy()
            b = L[(L["market"] == m2) & (L["posg"] == "C")].copy()
            j = a.merge(b, on=["gid", "date", "season", "team"], suffixes=("A", "B"))
            j = j[j["pidA"] != j["pidB"]]
            if len(j) == 0:
                continue
            j["ptype"] = ptype
            j["subpair"] = sub
            j["side"] = side
            j["yA"] = j["hitA"].astype(int)
            j["yB"] = j["hitB"].astype(int)
            j["pA"] = j["fairA"]
            j["pB"] = j["fairB"]
            j["midA"] = j["fairA"]
            j["midB"] = j["fairB"]
            j["teamA"] = j["team"]
            j["teamB"] = j["team"]
            j["y"] = (j["yA"] > 0).astype(int) * (j["yB"] > 0).astype(int)
            j["base_ask"] = np.clip(j["askA"] * j["askB"], 1e-5, 0.999)
            j["base_fair"] = np.clip(j["pA"] * j["pB"], 1e-6, 1 - 1e-6)
            j["base_mid"] = j["base_fair"]
            j["feat_pace"] = 0.5 * (j["prior_paceA"].fillna(100.0) + j["prior_paceB"].fillna(100.0))
            j["feat_min_cv"] = 0.5 * (j["prior_min_cvA"].fillna(0.5) + j["prior_min_cvB"].fillna(0.5))
            j["feat_pp"] = np.nan
            out[sub] = j[["ptype", "subpair", "side", "date", "gid", "season", "pA", "pB", "midA", "midB",
                          "askA", "askB", "yA", "yB", "y", "base_ask", "base_fair", "base_mid", "pidA", "pidB",
                          "teamA", "teamB", "feat_pace", "feat_min_cv", "feat_pp"]].reset_index(drop=True)
    elif ptype == PT_OPP:
        a = L[L["market"] == "pts"].copy()
        a = a.sort_values(["gid", "team", "prior_pts_mean", "pid"], ascending=[True, True, False, True])
        a["rk"] = a.groupby(["gid", "team"]).cumcount() + 1
        a = a[a["rk"] <= 2].copy()
        j = a.merge(a, on=["gid", "date", "season"], suffixes=("A", "B"))
        j = j[(j["teamA"] != j["teamB"]) & (j["pidA"] < j["pidB"])]
        if len(j):
            j["ptype"] = ptype
            j["subpair"] = "pts_pts"
            j["side"] = side
            j["yA"] = j["hitA"].astype(int)
            j["yB"] = j["hitB"].astype(int)
            j["pA"] = j["fairA"]
            j["pB"] = j["fairB"]
            j["midA"] = j["fairA"]
            j["midB"] = j["fairB"]
            j["y"] = (j["yA"] > 0).astype(int) * (j["yB"] > 0).astype(int)
            j["base_ask"] = np.clip(j["askA"] * j["askB"], 1e-5, 0.999)
            j["base_fair"] = np.clip(j["pA"] * j["pB"], 1e-6, 1 - 1e-6)
            j["base_mid"] = j["base_fair"]
            j["feat_pace"] = 0.5 * (j["prior_paceA"].fillna(100.0) + j["prior_paceB"].fillna(100.0))
            j["feat_min_cv"] = 0.5 * (j["prior_min_cvA"].fillna(0.5) + j["prior_min_cvB"].fillna(0.5))
            j["feat_pp"] = np.nan
            out["pts_pts"] = j[["ptype", "subpair", "side", "date", "gid", "season", "pA", "pB", "midA", "midB",
                                "askA", "askB", "yA", "yB", "y", "base_ask", "base_fair", "base_mid", "pidA", "pidB",
                                "teamA", "teamB", "feat_pace", "feat_min_cv", "feat_pp"]].reset_index(drop=True)
    return out


def _apply_f3_pair_filters(out):
    """SLQ-074/FBQ-622 F3 core filters: main-line pairs, leg asks 0.05-0.95, ask product < 0.98."""
    for k, d in list(out.items()):
        if d is None or len(d) == 0:
            out.pop(k, None)
            continue
        acols = [c for c in ("ask1", "ask2", "ask3") if c in d.columns]
        if not acols:
            acols = [c for c in ("askA", "askB") if c in d.columns]
        m = d["base_ask"].gt(0) & d["base_ask"].lt(0.98)
        for c in acols:
            m &= d[c].between(0.05, 0.95)
        d2 = d.loc[m].reset_index(drop=True)
        if len(d2):
            out[k] = d2
        else:
            out.pop(k, None)
    return out


def _collect_f3_nba_2leg(long, feat):
    """F3 NBA real-ask 2-leg main-line pair frames for both YES (OO) and NO (UU) sides."""
    out = {}
    long = long[long["is_main"].astype(bool)].copy()
    for side in ["YES", "NO"]:
        L = long[long["side"] == side].copy()
        L["pid"] = L["pid"].astype(str)
        L = L.merge(feat[["gid", "pid", "prior_min_cv", "prior_pts_mean", "prior_ast_mean",
                          "prior_reb_mean", "prior_pace"]],
                    on=["gid", "pid"], how="left")
        for c, dv in [("prior_pace", 100.0), ("prior_min_cv", 0.5), ("prior_pts_mean", 0.0),
                      ("prior_ast_mean", 0.0), ("prior_reb_mean", 0.0)]:
            L[c] = pd.to_numeric(L[c], errors="coerce").fillna(dv)
        sd = "OO" if side == "YES" else "UU"
        # same-player cross-stat
        for m1, m2 in [("pts", "tpm"), ("pts", "ast"), ("pts", "reb"), ("reb", "ast")]:
            sub = f"{m1}_{m2}"
            a = L[L["market"] == m1].copy()
            b = L[L["market"] == m2].copy()
            j = a.merge(b, on=["gid", "pid", "date", "season"], suffixes=("A", "B"))
            if len(j) == 0:
                continue
            d = pd.DataFrame({
                "ptype": PT_SAME, "subpair": sub, "side": sd,
                "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                "season": j["season"].astype(str),
                "pA": np.clip(j["devig_fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                "pB": np.clip(j["devig_fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                "midA": np.clip(j["midA"].to_numpy(float), 1e-5, 1 - 1e-5),
                "midB": np.clip(j["midB"].to_numpy(float), 1e-5, 1 - 1e-5),
                "askA": np.clip(j["askA"].to_numpy(float), 1e-5, 0.999),
                "askB": np.clip(j["askB"].to_numpy(float), 1e-5, 0.999),
                "yA": j["yA"].astype(int), "yB": j["yB"].astype(int),
                "pidA": j["pid"].astype(str), "pidB": j["pid"].astype(str),
                "teamA": j["teamA"].astype(str), "teamB": j["teamB"].astype(str),
                "feat_pace": j["prior_paceA"].to_numpy(float),
                "feat_min_cv": j["prior_min_cvA"].to_numpy(float),
                "feat_pp": np.nan,
            })
            d["y"] = (d["yA"] > 0).astype(int) * (d["yB"] > 0).astype(int)
            d["base_ask"] = np.clip(d["askA"] * d["askB"], 1e-5, 0.999)
            d["base_fair"] = np.clip(d["pA"] * d["pB"], 1e-6, 1 - 1e-6)
            d["base_mid"] = np.clip(d["midA"] * d["midB"], 1e-6, 1 - 1e-6)
            out[(PT_SAME, sd, sub)] = d.reset_index(drop=True)
        # teammate guard AST x center PTS/REB
        for m2 in ["pts", "reb"]:
            sub = f"ast_{m2}"
            a = L[(L["market"] == "ast") & (L["posg"] == "G")].copy()
            b = L[(L["market"] == m2) & (L["posg"] == "C")].copy()
            j = a.merge(b, on=["gid", "date", "team", "season"], suffixes=("A", "B"))
            j = j[j["pidA"] != j["pidB"]]
            if len(j) == 0:
                continue
            d = pd.DataFrame({
                "ptype": PT_TM, "subpair": sub, "side": sd,
                "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                "season": j["season"].astype(str),
                "pA": np.clip(j["devig_fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                "pB": np.clip(j["devig_fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                "midA": np.clip(j["midA"].to_numpy(float), 1e-5, 1 - 1e-5),
                "midB": np.clip(j["midB"].to_numpy(float), 1e-5, 1 - 1e-5),
                "askA": np.clip(j["askA"].to_numpy(float), 1e-5, 0.999),
                "askB": np.clip(j["askB"].to_numpy(float), 1e-5, 0.999),
                "yA": j["yA"].astype(int), "yB": j["yB"].astype(int),
                "pidA": j["pidA"].astype(str), "pidB": j["pidB"].astype(str),
                "teamA": j["team"].astype(str), "teamB": j["team"].astype(str),
                "feat_pace": 0.5 * (j["prior_paceA"].to_numpy(float) + j["prior_paceB"].to_numpy(float)),
                "feat_min_cv": 0.5 * (j["prior_min_cvA"].to_numpy(float) + j["prior_min_cvB"].to_numpy(float)),
                "feat_pp": np.nan,
            })
            d["y"] = (d["yA"] > 0).astype(int) * (d["yB"] > 0).astype(int)
            d["base_ask"] = np.clip(d["askA"] * d["askB"], 1e-5, 0.999)
            d["base_fair"] = np.clip(d["pA"] * d["pB"], 1e-6, 1 - 1e-6)
            d["base_mid"] = np.clip(d["midA"] * d["midB"], 1e-6, 1 - 1e-6)
            out[(PT_TM, sd, sub)] = d.reset_index(drop=True)
        # opponent pace-linked (top-2 prior pts per team)
        a = L[L["market"] == "pts"].copy()
        a = a.sort_values(["gid", "team", "prior_pts_mean", "pid"], ascending=[True, True, False, True])
        a["rk"] = a.groupby(["gid", "team"]).cumcount() + 1
        a = a[a["rk"] <= 2].copy()
        j = a.merge(a, on=["gid", "date", "season"], suffixes=("A", "B"))
        j = j[(j["teamA"] != j["teamB"]) & (j["pidA"] < j["pidB"])]
        if len(j):
            d = pd.DataFrame({
                "ptype": PT_OPP, "subpair": "pts_pts", "side": sd,
                "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                "season": j["season"].astype(str),
                "pA": np.clip(j["devig_fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                "pB": np.clip(j["devig_fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                "midA": np.clip(j["midA"].to_numpy(float), 1e-5, 1 - 1e-5),
                "midB": np.clip(j["midB"].to_numpy(float), 1e-5, 1 - 1e-5),
                "askA": np.clip(j["askA"].to_numpy(float), 1e-5, 0.999),
                "askB": np.clip(j["askB"].to_numpy(float), 1e-5, 0.999),
                "yA": j["yA"].astype(int), "yB": j["yB"].astype(int),
                "pidA": j["pidA"].astype(str), "pidB": j["pidB"].astype(str),
                "teamA": j["teamA"].astype(str), "teamB": j["teamB"].astype(str),
                "feat_pace": 0.5 * (j["prior_paceA"].to_numpy(float) + j["prior_paceB"].to_numpy(float)),
                "feat_min_cv": 0.5 * (j["prior_min_cvA"].to_numpy(float) + j["prior_min_cvB"].to_numpy(float)),
                "feat_pp": np.nan,
            })
            d["y"] = (d["yA"] > 0).astype(int) * (d["yB"] > 0).astype(int)
            d["base_ask"] = np.clip(d["askA"] * d["askB"], 1e-5, 0.999)
            d["base_fair"] = np.clip(d["pA"] * d["pB"], 1e-6, 1 - 1e-6)
            d["base_mid"] = np.clip(d["midA"] * d["midB"], 1e-6, 1 - 1e-6)
            out[(PT_OPP, sd, "pts_pts")] = d.reset_index(drop=True)
    return _apply_f3_pair_filters(out)


def _collect_hist_other_2leg(nhl, nfl, ncaab):
    out = {}
    # NHL PP1-proxy: top-2 prior pp_share per team
    for side in ["YES", "NO"]:
        sd = "OO" if side == "YES" else "UU"
        L = nhl[nhl["side"] == side].copy()
        if len(L):
            L = L.sort_values(["gid", "team", "prior_pp_share", "player_l"],
                              ascending=[True, True, False, True])
            L["rk"] = L.groupby(["gid", "team"]).cumcount() + 1
            L = L[L["rk"] <= 2].copy()
            a = L.rename(columns={"pid": "pidA", "fair": "fairA", "ask": "askA",
                                  "hit": "hitA", "prior_pp_share": "ppA", "player_l": "plA"})
            b = L.rename(columns={"pid": "pidB", "fair": "fairB", "ask": "askB",
                                  "hit": "hitB", "prior_pp_share": "ppB", "player_l": "plB"})
            j = a.merge(b, on=["gid", "date", "season", "team"], suffixes=("A", "B"))
            j = j[(j["plA"] < j["plB"]) & (j["pidA"] != j["pidB"])]
            if len(j):
                d = pd.DataFrame({
                    "ptype": PT_NHL, "subpair": "pts_pts", "side": sd,
                    "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                    "season": j["season"].astype(str),
                    "pA": np.clip(j["fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "pB": np.clip(j["fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midA": np.clip(j["fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midB": np.clip(j["fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "askA": np.clip(j["askA"].to_numpy(float), 1e-5, 0.999),
                    "askB": np.clip(j["askB"].to_numpy(float), 1e-5, 0.999),
                    "yA": (j["hitA"].to_numpy(float) > 0.5).astype(int),
                    "yB": (j["hitB"].to_numpy(float) > 0.5).astype(int),
                    "pidA": j["pidA"].astype(str), "pidB": j["pidB"].astype(str),
                    "teamA": j["team"].astype(str), "teamB": j["team"].astype(str),
                    "feat_pace": np.nan, "feat_min_cv": np.nan,
                    "feat_pp": 0.5 * (j["ppA"].to_numpy(float) + j["ppB"].to_numpy(float)),
                })
                d["y"] = (d["yA"] > 0).astype(int) * (d["yB"] > 0).astype(int)
                d["base_ask"] = np.clip(d["askA"] * d["askB"], 1e-5, 0.999)
                d["base_fair"] = np.clip(d["pA"] * d["pB"], 1e-6, 1 - 1e-6)
                d["base_mid"] = d["base_fair"]
                out[(PT_NHL, sd, "pts_pts")] = d.reset_index(drop=True)
        # NFL teammate receivers top-2 line per team
        L = nfl[nfl["side"] == side].copy()
        if len(L):
            L = L.sort_values(["gid", "team", "line", "name_l"], ascending=[True, True, False, True])
            L["rk"] = L.groupby(["gid", "team"]).cumcount() + 1
            L = L[L["rk"] <= 2].copy()
            a = L.rename(columns={"pid": "pidA", "fair": "fairA", "ask": "askA",
                                  "hit": "hitA", "name_l": "nlA"})
            b = L.rename(columns={"pid": "pidB", "fair": "fairB", "ask": "askB",
                                  "hit": "hitB", "name_l": "nlB"})
            j = a.merge(b, on=["gid", "date", "season", "team"], suffixes=("A", "B"))
            j = j[(j["nlA"] < j["nlB"]) & (j["pidA"] != j["pidB"])]
            if len(j):
                d = pd.DataFrame({
                    "ptype": PT_NFL, "subpair": "rec_yds_rec_yds", "side": sd,
                    "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                    "season": j["season"].astype(str),
                    "pA": np.clip(j["fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "pB": np.clip(j["fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midA": np.clip(j["fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midB": np.clip(j["fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "askA": np.clip(j["askA"].to_numpy(float), 1e-5, 0.999),
                    "askB": np.clip(j["askB"].to_numpy(float), 1e-5, 0.999),
                    "yA": (j["hitA"].to_numpy(float) > 0.5).astype(int),
                    "yB": (j["hitB"].to_numpy(float) > 0.5).astype(int),
                    "pidA": j["pidA"].astype(str), "pidB": j["pidB"].astype(str),
                    "teamA": j["team"].astype(str), "teamB": j["team"].astype(str),
                    "feat_pace": np.nan, "feat_min_cv": np.nan, "feat_pp": np.nan,
                })
                d["y"] = (d["yA"] > 0).astype(int) * (d["yB"] > 0).astype(int)
                d["base_ask"] = np.clip(d["askA"] * d["askB"], 1e-5, 0.999)
                d["base_fair"] = np.clip(d["pA"] * d["pB"], 1e-6, 1 - 1e-6)
                d["base_mid"] = d["base_fair"]
                out[(PT_NFL, sd, "rec_yds_rec_yds")] = d.reset_index(drop=True)
        # NCAAB total x spread (home_or_over rows)
        L = ncaab[ncaab["side"] == side].copy()
        if len(L):
            t = L[(L["market"] == "total") & L["entity"].str.contains("home_or_over", na=False)].copy()
            s = L[(L["market"] == "spread") & L["entity"].str.contains("home_or_over", na=False)].copy()
            t = t.rename(columns={"fair": "fairA", "ask": "askA", "hit": "hitA", "line": "lineA"})
            s = s.rename(columns={"fair": "fairB", "ask": "askB", "hit": "hitB", "line": "lineB"})
            j = t.merge(s, on=["gid", "season", "date"], suffixes=("A", "B"))
            if len(j):
                d = pd.DataFrame({
                    "ptype": PT_NCAAB, "subpair": "total_spread", "side": sd,
                    "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                    "season": j["season"].astype(str),
                    "pA": np.clip(j["fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "pB": np.clip(j["fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midA": np.clip(j["fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midB": np.clip(j["fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "askA": np.clip(j["askA"].to_numpy(float), 1e-5, 0.999),
                    "askB": np.clip(j["askB"].to_numpy(float), 1e-5, 0.999),
                    "yA": (j["hitA"].to_numpy(float) > 0.5).astype(int),
                    "yB": (j["hitB"].to_numpy(float) > 0.5).astype(int),
                    "pidA": "", "pidB": "", "teamA": "", "teamB": "",
                    "feat_pace": np.nan, "feat_min_cv": np.nan, "feat_pp": np.nan,
                })
                d["y"] = (d["yA"] > 0).astype(int) * (d["yB"] > 0).astype(int)
                d["base_ask"] = np.clip(d["askA"] * d["askB"], 1e-5, 0.999)
                d["base_fair"] = np.clip(d["pA"] * d["pB"], 1e-6, 1 - 1e-6)
                d["base_mid"] = d["base_fair"]
                out[(PT_NCAAB, sd, "total_spread")] = d.reset_index(drop=True)
    return _apply_f3_pair_filters(out)


def _collect_f3_other_2leg(f3_other, nhl_map, nhl_ds, feat_nba):
    out = {}
    # NHL PP1-proxy
    nh = f3_other[f3_other["sport"] == "NHL"].copy()
    if len(nh):
        nh["player_l"] = nh["player"].astype(str).str.lower().str.strip()
        if "pid" in nh.columns:
            nh = nh.drop(columns=["pid"])
        nh = nh.merge(nhl_map.drop_duplicates("player_l"), on="player_l", how="left")
        nh["pid"] = nh["pid"].fillna("").astype(str)
        # causal prior pp_share as of slate_date using strictly prior games
        by_pid = {}
        for pid, g in nhl_ds.sort_values(["pid", "date", "gid"]).groupby("pid", sort=False):
            by_pid[pid] = (g["date"].astype(str).to_numpy(), g["pp_share"].to_numpy(float))
        def _prior_pp(pid, dt):
            arr = by_pid.get(pid)
            if arr is None:
                return 0.3
            dates, vals = arr
            i = int(np.searchsorted(dates, str(dt), side="left"))
            if i <= 0:
                return float(np.mean(vals)) if len(vals) else 0.3
            use = vals[max(0, i - 10):i]
            return float(np.mean(use)) if np.isfinite(use).any() else 0.3
        nh["prior_pp_share"] = [ _prior_pp(p, d) for p, d in zip(nh["pid"], nh["date"]) ]
        for side, sd in [("YES", "OO"), ("NO", "UU")]:
            L = nh[nh["side"] == side].copy()
            if not len(L):
                continue
            L = L.sort_values(["gid", "team", "prior_pp_share", "player_l"],
                              ascending=[True, True, False, True])
            L["rk"] = L.groupby(["gid", "team"]).cumcount() + 1
            L = L[L["rk"] <= 2].copy()
            a = L.rename(columns={"pid": "pidA", "ask": "askA", "mid": "midA",
                                  "devig_fair": "fairA", "y_n": "hitA", "prior_pp_share": "ppA",
                                  "player_l": "plA"})
            b = L.rename(columns={"pid": "pidB", "ask": "askB", "mid": "midB",
                                  "devig_fair": "fairB", "y_n": "hitB", "prior_pp_share": "ppB",
                                  "player_l": "plB"})
            j = a.merge(b, on=["gid", "date", "season", "team"], suffixes=("A", "B"))
            j = j[j["plA"] < j["plB"]]
            if len(j):
                d = pd.DataFrame({
                    "ptype": PT_NHL, "subpair": "pts_pts", "side": sd,
                    "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                    "season": j["season"].astype(str),
                    "pA": np.clip(j["fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "pB": np.clip(j["fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midA": np.clip(j["midA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midB": np.clip(j["midB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "askA": np.clip(j["askA"].to_numpy(float), 1e-5, 0.999),
                    "askB": np.clip(j["askB"].to_numpy(float), 1e-5, 0.999),
                    "yA": j["hitA"].astype(int), "yB": j["hitB"].astype(int),
                    "pidA": j["pidA"].astype(str), "pidB": j["pidB"].astype(str),
                    "teamA": j["team"].astype(str), "teamB": j["team"].astype(str),
                    "feat_pace": np.nan, "feat_min_cv": np.nan,
                    "feat_pp": 0.5 * (j["ppA"].to_numpy(float) + j["ppB"].to_numpy(float)),
                })
                d["y"] = (d["yA"] > 0).astype(int) * (d["yB"] > 0).astype(int)
                d["base_ask"] = np.clip(d["askA"] * d["askB"], 1e-5, 0.999)
                d["base_fair"] = np.clip(d["pA"] * d["pB"], 1e-6, 1 - 1e-6)
                d["base_mid"] = np.clip(d["midA"] * d["midB"], 1e-6, 1 - 1e-6)
                out[(PT_NHL, sd, "pts_pts")] = d.reset_index(drop=True)
    # NCAAB total x spread
    nc = f3_other[f3_other["sport"] == "NCAAB"].copy()
    if len(nc):
        for side, sd in [("YES", "OO"), ("NO", "UU")]:
            L = nc[nc["side"] == side].copy()
            t = L[L["series"] == "KXNCAAMBTOTAL"].copy()
            s = L[L["series"] == "KXNCAAMBSPREAD"].copy()
            if not len(t) or not len(s):
                continue
            t = t.rename(columns={"ask": "askA", "mid": "midA", "devig_fair": "fairA", "y_n": "hitA", "line": "lineA"})
            s = s.rename(columns={"ask": "askB", "mid": "midB", "devig_fair": "fairB", "y_n": "hitB", "line": "lineB"})
            j = t.merge(s, on=["gid", "date", "season"], suffixes=("A", "B"))
            if len(j):
                d = pd.DataFrame({
                    "ptype": PT_NCAAB, "subpair": "total_spread", "side": sd,
                    "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                    "season": j["season"].astype(str),
                    "pA": np.clip(j["fairA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "pB": np.clip(j["fairB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midA": np.clip(j["midA"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "midB": np.clip(j["midB"].to_numpy(float), 1e-5, 1 - 1e-5),
                    "askA": np.clip(j["askA"].to_numpy(float), 1e-5, 0.999),
                    "askB": np.clip(j["askB"].to_numpy(float), 1e-5, 0.999),
                    "yA": j["hitA"].astype(int), "yB": j["hitB"].astype(int),
                    "pidA": "", "pidB": "", "teamA": "", "teamB": "",
                    "feat_pace": np.nan, "feat_min_cv": np.nan, "feat_pp": np.nan,
                })
                d["y"] = (d["yA"] > 0).astype(int) * (d["yB"] > 0).astype(int)
                d["base_ask"] = np.clip(d["askA"] * d["askB"], 1e-5, 0.999)
                d["base_fair"] = np.clip(d["pA"] * d["pB"], 1e-6, 1 - 1e-6)
                d["base_mid"] = np.clip(d["midA"] * d["midB"], 1e-6, 1 - 1e-6)
                out[(PT_NCAAB, sd, "total_spread")] = d.reset_index(drop=True)
    return _apply_f3_pair_filters(out)


def _std_triple(d):
    d["y"] = (d["y1"] > 0).astype(int) * (d["y2"] > 0).astype(int) * (d["y3"] > 0).astype(int)
    d["base_ask"] = np.clip(d["ask1"] * d["ask2"] * d["ask3"], 1e-5, 0.999)
    d["base_fair"] = np.clip(d["p1"] * d["p2"] * d["p3"], 1e-6, 1 - 1e-6)
    d["base_mid"] = np.clip(d["mid1"] * d["mid2"] * d["mid3"], 1e-6, 1 - 1e-6)
    return d


def _collect_hist_nba_triples(legs, feat):
    out = {}
    L = legs.copy()
    if feat is not None and len(feat):
        L = L.merge(feat[["gid", "pid", "prior_min_cv", "prior_pts_mean", "prior_ast_mean",
                          "prior_reb_mean", "prior_pace"]], on=["gid", "pid"], how="left")
    for c, dv in [("prior_pace", 100.0), ("prior_min_cv", 0.5), ("prior_pts_mean", 0.0),
                  ("prior_ast_mean", 0.0), ("prior_reb_mean", 0.0)]:
        L[c] = pd.to_numeric(L[c], errors="coerce").fillna(dv)
    for side in ["YES", "NO"]:
        S = L[L["side"] == side].copy()
        sd = "OO" if side == "YES" else "UU"
        for trio in [("pts", "tpm", "reb"), ("pts", "tpm", "ast"), ("pts", "reb", "ast")]:
            sub = "_".join(trio)
            parts = []
            for k, m in enumerate(trio):
                q = S[S["market"] == m][["gid", "pid", "date", "season", "team", "fair", "ask",
                                         "hit", "prior_pace", "prior_min_cv"]].copy()
                q = q.rename(columns={"fair": f"p{k+1}", "ask": f"ask{k+1}", "hit": f"hit{k+1}",
                                      "prior_pace": f"pace{k+1}", "prior_min_cv": f"cv{k+1}"})
                parts.append(q)
            j = parts[0].merge(parts[1], on=["gid", "pid", "date", "season"], suffixes=("", "_x"))
            # after first merge duplicate team_x; drop extra team and merge third
            j = j[[c for c in j.columns if not c.endswith("_x") or c in ("p2", "ask2", "hit2", "pace2", "cv2")]]
            j = j.merge(parts[2], on=["gid", "pid", "date", "season", "team"], suffixes=("", "_y"))
            j = j[[c for c in j.columns if not c.endswith("_y") or c in ("p3", "ask3", "hit3", "pace3", "cv3")]]
            if not len(j):
                continue
            d = pd.DataFrame({
                "ptype": PT_SAME3, "subpair": sub, "side": sd,
                "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                "season": j["season"].astype(str),
                "p1": np.clip(j["p1"].to_numpy(float), 1e-5, 1 - 1e-5),
                "p2": np.clip(j["p2"].to_numpy(float), 1e-5, 1 - 1e-5),
                "p3": np.clip(j["p3"].to_numpy(float), 1e-5, 1 - 1e-5),
                "ask1": np.clip(j["ask1"].to_numpy(float), 1e-5, 0.999),
                "ask2": np.clip(j["ask2"].to_numpy(float), 1e-5, 0.999),
                "ask3": np.clip(j["ask3"].to_numpy(float), 1e-5, 0.999),
                "mid1": np.clip(j["p1"].to_numpy(float), 1e-5, 1 - 1e-5),
                "mid2": np.clip(j["p2"].to_numpy(float), 1e-5, 1 - 1e-5),
                "mid3": np.clip(j["p3"].to_numpy(float), 1e-5, 1 - 1e-5),
                "y1": (j["hit1"].to_numpy(float) > 0.5).astype(int),
                "y2": (j["hit2"].to_numpy(float) > 0.5).astype(int),
                "y3": (j["hit3"].to_numpy(float) > 0.5).astype(int),
                "pid1": j["pid"].astype(str), "pid2": j["pid"].astype(str), "pid3": j["pid"].astype(str),
                "team": j["team"].astype(str),
                "feat_pace": j[["pace1", "pace2", "pace3"]].mean(axis=1).to_numpy(float),
                "feat_min_cv": j[["cv1", "cv2", "cv3"]].mean(axis=1).to_numpy(float),
                "feat_pp": np.nan,
            })
            out[(PT_SAME3, sd, sub)] = _std_triple(d).reset_index(drop=True)
        # teammate triple: top-1 guard AST x top-1 center PTS x top-1 center REB per team
        g = S[(S["market"] == "ast") & (S["posg"] == "G")].copy()
        g = g.sort_values(["gid", "team", "prior_ast_mean", "pid"], ascending=[True, True, False, True])
        g["rk"] = g.groupby(["gid", "team"]).cumcount() + 1
        g = g[g["rk"] == 1]
        cp = S[(S["market"] == "pts") & (S["posg"] == "C")].copy()
        cp = cp.sort_values(["gid", "team", "prior_pts_mean", "pid"], ascending=[True, True, False, True])
        cp["rk"] = cp.groupby(["gid", "team"]).cumcount() + 1
        cp = cp[cp["rk"] == 1]
        cr = S[(S["market"] == "reb") & (S["posg"] == "C")].copy()
        cr = cr.sort_values(["gid", "team", "prior_reb_mean", "pid"], ascending=[True, True, False, True])
        cr["rk"] = cr.groupby(["gid", "team"]).cumcount() + 1
        cr = cr[cr["rk"] == 1]
        def _ren(x, pref):
            return x[["gid", "pid", "date", "season", "team", "fair", "ask", "hit",
                      "prior_pace", "prior_min_cv"]].rename(columns={
                "pid": f"pid{pref}", "fair": f"p{pref}", "ask": f"ask{pref}", "hit": f"hit{pref}",
                "prior_pace": f"pace{pref}", "prior_min_cv": f"cv{pref}"})
        a, b, c = _ren(g, 1), _ren(cp, 2), _ren(cr, 3)
        j = a.merge(b, on=["gid", "date", "season", "team"], suffixes=("", "_x"))
        j = j[[c for c in j.columns if not c.endswith("_x") or c in ("p2", "ask2", "hit2", "pace2", "cv2")]]
        j = j.merge(c, on=["gid", "date", "season", "team"], suffixes=("", "_y"))
        j = j[[c for c in j.columns if not c.endswith("_y") or c in ("p3", "ask3", "hit3", "pace3", "cv3")]]
        j = j[(j["pid1"] != j["pid2"]) & (j["pid1"] != j["pid3"])]
        if len(j):
            d = pd.DataFrame({
                "ptype": PT_TM3, "subpair": "ast_pts_reb", "side": sd,
                "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                "season": j["season"].astype(str),
                "p1": np.clip(j["p1"].to_numpy(float), 1e-5, 1 - 1e-5),
                "p2": np.clip(j["p2"].to_numpy(float), 1e-5, 1 - 1e-5),
                "p3": np.clip(j["p3"].to_numpy(float), 1e-5, 1 - 1e-5),
                "ask1": np.clip(j["ask1"].to_numpy(float), 1e-5, 0.999),
                "ask2": np.clip(j["ask2"].to_numpy(float), 1e-5, 0.999),
                "ask3": np.clip(j["ask3"].to_numpy(float), 1e-5, 0.999),
                "mid1": np.clip(j["p1"].to_numpy(float), 1e-5, 1 - 1e-5),
                "mid2": np.clip(j["p2"].to_numpy(float), 1e-5, 1 - 1e-5),
                "mid3": np.clip(j["p3"].to_numpy(float), 1e-5, 1 - 1e-5),
                "y1": (j["hit1"].to_numpy(float) > 0.5).astype(int),
                "y2": (j["hit2"].to_numpy(float) > 0.5).astype(int),
                "y3": (j["hit3"].to_numpy(float) > 0.5).astype(int),
                "pid1": j["pid1"].astype(str), "pid2": j["pid2"].astype(str), "pid3": j["pid3"].astype(str),
                "team": j["team"].astype(str),
                "feat_pace": j[["pace1", "pace2", "pace3"]].mean(axis=1).to_numpy(float),
                "feat_min_cv": j[["cv1", "cv2", "cv3"]].mean(axis=1).to_numpy(float),
                "feat_pp": np.nan,
            })
            out[(PT_TM3, sd, "ast_pts_reb")] = _std_triple(d).reset_index(drop=True)
    return out


def _collect_f3_nba_triples(long, feat):
    out = {}
    L = long[long["is_main"].astype(bool)].copy()
    L["pid"] = L["pid"].astype(str)
    L = L.merge(feat[["gid", "pid", "prior_min_cv", "prior_pts_mean", "prior_ast_mean",
                      "prior_reb_mean", "prior_pace"]], on=["gid", "pid"], how="left")
    for c, dv in [("prior_pace", 100.0), ("prior_min_cv", 0.5), ("prior_pts_mean", 0.0),
                  ("prior_ast_mean", 0.0), ("prior_reb_mean", 0.0)]:
        L[c] = pd.to_numeric(L[c], errors="coerce").fillna(dv)
    for side in ["YES", "NO"]:
        S = L[L["side"] == side].copy()
        sd = "OO" if side == "YES" else "UU"
        for trio in [("pts", "tpm", "reb"), ("pts", "tpm", "ast"), ("pts", "reb", "ast")]:
            sub = "_".join(trio)
            parts = []
            for k, m in enumerate(trio):
                q = S[S["market"] == m][["gid", "pid", "date", "season", "team", "devig_fair",
                                         "ask", "mid", "y", "prior_pace", "prior_min_cv"]].copy()
                q = q.rename(columns={"devig_fair": f"p{k+1}", "ask": f"ask{k+1}", "mid": f"mid{k+1}",
                                      "y": f"y{k+1}", "prior_pace": f"pace{k+1}",
                                      "prior_min_cv": f"cv{k+1}"})
                parts.append(q)
            j = parts[0].merge(parts[1], on=["gid", "pid", "date", "season"], suffixes=("", "_x"))
            j = j[[c for c in j.columns if not c.endswith("_x") or c in ("p2", "ask2", "mid2", "y2", "pace2", "cv2")]]
            j = j.merge(parts[2], on=["gid", "pid", "date", "season", "team"], suffixes=("", "_y"))
            j = j[[c for c in j.columns if not c.endswith("_y") or c in ("p3", "ask3", "mid3", "y3", "pace3", "cv3")]]
            if not len(j):
                continue
            d = pd.DataFrame({
                "ptype": PT_SAME3, "subpair": sub, "side": sd,
                "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                "season": j["season"].astype(str),
                "p1": np.clip(j["p1"].to_numpy(float), 1e-5, 1 - 1e-5),
                "p2": np.clip(j["p2"].to_numpy(float), 1e-5, 1 - 1e-5),
                "p3": np.clip(j["p3"].to_numpy(float), 1e-5, 1 - 1e-5),
                "ask1": np.clip(j["ask1"].to_numpy(float), 1e-5, 0.999),
                "ask2": np.clip(j["ask2"].to_numpy(float), 1e-5, 0.999),
                "ask3": np.clip(j["ask3"].to_numpy(float), 1e-5, 0.999),
                "mid1": np.clip(j["mid1"].to_numpy(float), 1e-5, 1 - 1e-5),
                "mid2": np.clip(j["mid2"].to_numpy(float), 1e-5, 1 - 1e-5),
                "mid3": np.clip(j["mid3"].to_numpy(float), 1e-5, 1 - 1e-5),
                "y1": j["y1"].astype(int), "y2": j["y2"].astype(int), "y3": j["y3"].astype(int),
                "pid1": j["pid"].astype(str), "pid2": j["pid"].astype(str), "pid3": j["pid"].astype(str),
                "team": j["team"].astype(str),
                "feat_pace": j[["pace1", "pace2", "pace3"]].mean(axis=1).to_numpy(float),
                "feat_min_cv": j[["cv1", "cv2", "cv3"]].mean(axis=1).to_numpy(float),
                "feat_pp": np.nan,
            })
            out[(PT_SAME3, sd, sub)] = _std_triple(d).reset_index(drop=True)
        g = S[(S["market"] == "ast") & (S["posg"] == "G")].copy()
        g = g.sort_values(["gid", "team", "prior_ast_mean", "pid"], ascending=[True, True, False, True])
        g["rk"] = g.groupby(["gid", "team"]).cumcount() + 1
        g = g[g["rk"] == 1]
        cp = S[(S["market"] == "pts") & (S["posg"] == "C")].copy()
        cp = cp.sort_values(["gid", "team", "prior_pts_mean", "pid"], ascending=[True, True, False, True])
        cp["rk"] = cp.groupby(["gid", "team"]).cumcount() + 1
        cp = cp[cp["rk"] == 1]
        cr = S[(S["market"] == "reb") & (S["posg"] == "C")].copy()
        cr = cr.sort_values(["gid", "team", "prior_reb_mean", "pid"], ascending=[True, True, False, True])
        cr["rk"] = cr.groupby(["gid", "team"]).cumcount() + 1
        cr = cr[cr["rk"] == 1]
        def _ren(x, pref):
            return x[["gid", "pid", "date", "season", "team", "devig_fair", "ask", "mid", "y",
                      "prior_pace", "prior_min_cv"]].rename(columns={
                "pid": f"pid{pref}", "devig_fair": f"p{pref}", "ask": f"ask{pref}", "mid": f"mid{pref}",
                "y": f"y{pref}", "prior_pace": f"pace{pref}", "prior_min_cv": f"cv{pref}"})
        a, b, c = _ren(g, 1), _ren(cp, 2), _ren(cr, 3)
        j = a.merge(b, on=["gid", "date", "season", "team"], suffixes=("", "_x"))
        j = j[[c for c in j.columns if not c.endswith("_x") or c in ("p2", "ask2", "mid2", "y2", "pace2", "cv2")]]
        j = j.merge(c, on=["gid", "date", "season", "team"], suffixes=("", "_y"))
        j = j[[c for c in j.columns if not c.endswith("_y") or c in ("p3", "ask3", "mid3", "y3", "pace3", "cv3")]]
        j = j[(j["pid1"] != j["pid2"]) & (j["pid1"] != j["pid3"])]
        if len(j):
            d = pd.DataFrame({
                "ptype": PT_TM3, "subpair": "ast_pts_reb", "side": sd,
                "date": j["date"].astype(str), "gid": j["gid"].astype(str),
                "season": j["season"].astype(str),
                "p1": np.clip(j["p1"].to_numpy(float), 1e-5, 1 - 1e-5),
                "p2": np.clip(j["p2"].to_numpy(float), 1e-5, 1 - 1e-5),
                "p3": np.clip(j["p3"].to_numpy(float), 1e-5, 1 - 1e-5),
                "ask1": np.clip(j["ask1"].to_numpy(float), 1e-5, 0.999),
                "ask2": np.clip(j["ask2"].to_numpy(float), 1e-5, 0.999),
                "ask3": np.clip(j["ask3"].to_numpy(float), 1e-5, 0.999),
                "mid1": np.clip(j["mid1"].to_numpy(float), 1e-5, 1 - 1e-5),
                "mid2": np.clip(j["mid2"].to_numpy(float), 1e-5, 1 - 1e-5),
                "mid3": np.clip(j["mid3"].to_numpy(float), 1e-5, 1 - 1e-5),
                "y1": j["y1"].astype(int), "y2": j["y2"].astype(int), "y3": j["y3"].astype(int),
                "pid1": j["pid1"].astype(str), "pid2": j["pid2"].astype(str), "pid3": j["pid3"].astype(str),
                "team": j["team"].astype(str),
                "feat_pace": j[["pace1", "pace2", "pace3"]].mean(axis=1).to_numpy(float),
                "feat_min_cv": j[["cv1", "cv2", "cv3"]].mean(axis=1).to_numpy(float),
                "feat_pp": np.nan,
            })
            out[(PT_TM3, sd, "ast_pts_reb")] = _std_triple(d).reset_index(drop=True)
    return _apply_f3_pair_filters(out)


# ---------------------------------------------------------------------------
# Formal test registry and ROI helpers
# ---------------------------------------------------------------------------
FORMAL = []
SEED_COUNTER = [SEED]


def _next_seed(step=17):
    SEED_COUNTER[0] += step
    return int(SEED_COUNTER[0])


def add_prob_formal(test_id, family, scope, model, baseline, metric, df, p_model, p_base):
    if metric == "logloss":
        vm = logloss_vec(df["y"].to_numpy(int), np.clip(p_model, 1e-7, 1 - 1e-7))
        vb = logloss_vec(df["y"].to_numpy(int), np.clip(p_base, 1e-7, 1 - 1e-7))
        delta = vm - vb
    else:
        vm = brier_vec(df["y"].to_numpy(int), p_model)
        vb = brier_vec(df["y"].to_numpy(int), p_base)
        delta = vm - vb
    st = cluster_pair_stats(delta, df, _next_seed(), improvement="lower")
    rec = {
        "id": test_id, "family": family, "scope": scope, "model": model,
        "baseline": baseline, "metric": metric,
        "n": int(len(df)), "n_dates": int(df["date"].nunique()) if "date" in df else 0,
        "n_games": int(df["gid"].nunique()) if "gid" in df else 0,
        "delta": st.get("mean"), "ci95_gid": st.get("ci95_gid"),
        "ci95_date": st.get("ci95_date"), "p_raw": st.get("p_cons"),
    }
    FORMAL.append(rec)
    return rec


def add_roi_formal(test_id, family, scope, model, scenario, df, profit, cost, selection="ALL"):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(profit) & np.isfinite(cost)
    sub = df.loc[ok].reset_index(drop=True)
    pr, co = profit[ok], cost[ok]
    st = cluster_roi_stats(pr, co, sub, _next_seed(), B=B_BOOT)
    rec = {
        "id": test_id, "family": family, "scope": scope, "model": model,
        "baseline": "ROI_ZERO", "metric": "roi_post_fee", "scenario": scenario,
        "selection": selection, "n": int(len(sub)),
        "n_dates": int(sub["date"].nunique()) if len(sub) and "date" in sub else 0,
        "n_games": int(sub["gid"].nunique()) if len(sub) and "gid" in sub else 0,
        "roi": st.get("roi"), "ci95_gid": st.get("ci95_gid"),
        "ci95_date": st.get("ci95_date"),
        "p_gid": st.get("p_gid"), "p_date": st.get("p_date"), "p_raw": st.get("p_cons"),
    }
    FORMAL.append(rec)
    return rec


def roi_curve_and_hstar(df, profit_fn_cost, H_grid=None):
    """Point ROI over H grid and break-even H* (ROI=0) for ALL tickets."""
    y = df["y"].to_numpy(float)
    base = np.asarray(profit_fn_cost, float)
    hs = np.asarray(H_grid if H_grid is not None else np.linspace(0.6, 2.5, 96))
    rois = []
    for h in hs:
        c = np.clip(base * h, 1e-5, 0.999)
        a = c + fee_ceil(c)
        rois.append(float(np.sum(y - a) / max(np.sum(a), 1e-12)))
    rois = np.asarray(rois)
    pos = rois > 0
    hstar = float(hs[pos].max()) if pos.any() else 0.0
    grid_out = {"H": [float(h) for h in hs], "ROI": [float(r) for r in rois]}
    return hstar, grid_out


def sqlite_readonly_audit():
    import sqlite3
    out = {"path": "data/odds_hist.db", "opened_mode_ro": False, "exists": os.path.exists(ODDS_HIST)}
    if not out["exists"]:
        return out
    try:
        con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        cur = con.cursor()
        tabs = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        out["tables"] = tabs[:40]
        out["n_tables"] = len(tabs)
        out["opened_mode_ro"] = True
        if "prop_lines" in tabs:
            cols = cur.execute("PRAGMA table_info(prop_lines)").fetchall()
            out["prop_lines_columns"] = [str(r[1]) for r in cols][:30]
        out["note"] = "schema audit only; no table scans or row dumps on read-only SQLite; analysis uses derived parquet/json inputs"
        con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


def shadow_maker_diag():
    out = {"maker_roi_claim": False, "diagnostic_only_lt15_dates": True}
    try:
        sh = pd.read_parquet(SHADOW_SIM)
        n_dates = int(pd.to_datetime(sh["slate_date"], errors="coerce").dt.strftime("%Y-%m-%d").nunique())
        hit = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).to_numpy(float)
        fill = sh["fill_at_L"].astype(bool).to_numpy()
        fill1 = sh["fill_at_L_plus_1c"].astype(bool).to_numpy()
        out.update({
            "available": True, "n_rows": int(len(sh)), "n_dates": n_dates,
            "n_gids": int(sh["gid"].nunique()),
            "diagnostic_only_lt15_dates": bool(n_dates < 15),
            "fill_conditional_at_L": {
                "fill_rate": float(fill.mean()),
                "E_y_fill": float(hit[fill].mean()) if fill.any() else None,
                "E_y_nofill": float(hit[~fill].mean()) if (~fill).any() else None,
                "adverse_selection_delta": float(hit[fill].mean() - hit[~fill].mean()) if fill.any() and (~fill).any() else None,
            },
            "fill_conditional_at_L_plus_1c": {
                "fill_rate": float(fill1.mean()),
                "E_y_fill": float(hit[fill1].mean()) if fill1.any() else None,
                "E_y_nofill": float(hit[~fill1].mean()) if (~fill1).any() else None,
                "adverse_selection_delta": float(hit[fill1].mean() - hit[~fill1].mean()) if fill1.any() and (~fill1).any() else None,
            },
        })
        try:
            sim = _load_mod("maker_sim", HERE / "maker_fill_simulator.py")
            out["maker_fill_simulator_loaded"] = True
            out["maker_fee_ceil_fn"] = bool(hasattr(sim, "maker_fee_ceil"))
        except Exception as e:
            out["maker_fill_sim_error"] = str(e)
    except Exception as e:
        out["available"] = False
        out["error"] = str(e)
    return out


def haircut_rows(rfq, ptype, side, nlegs, price_arr):
    price = np.clip(np.asarray(price_arr, float), 0.002, 0.95)
    stats = rfq.get("by_subset", {})
    is_contain = ptype in (PT_SAME, PT_SAME3)
    if is_contain:
        key = "containment_YES_YES" if side == "OO" else "containment_NO_NO"
        if stats.get(key, {}).get("n", 0) < 8:
            key = "containment_all"
        st = stats.get(key, stats.get("containment_all", {}))
        bb = float((rfq.get("price_slope", {}).get("containment") or
                    rfq.get("price_slope", {}).get("pooled") or {}).get("b_price", 0.0))
    else:
        st = stats.get("noncontainment_all", stats.get("all_pregame", {}))
        bb = float((rfq.get("price_slope", {}).get("noncontainment") or
                    rfq.get("price_slope", {}).get("pooled") or {}).get("b_price", 0.0))
    base_h = st.get("h2_median" if nlegs == 2 else "h3_median", 1.03 if nlegs == 2 else 1.045)
    pref = float(st.get("median_price", 0.1) or 0.1)
    h = float(base_h) * (price / max(pref, 1e-4)) ** bb
    return np.clip(h, 0.90, 1.60), float(base_h), float(bb)


def _make_predictions(df, side, is_triple, params, M_train, is_f3, families):
    out = {}
    if is_triple:
        p1 = np.clip(pd.to_numeric(df["p1"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        p2 = np.clip(pd.to_numeric(df["p2"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        p3 = np.clip(pd.to_numeric(df["p3"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        out["IND_PROD"] = clip_p(p1 * p2 * p3)
        for fam in families:
            if fam == "GAUSS3":
                out[fam] = predict_gauss3(p1, p2, p3, params[fam])
        base_mid = np.clip(pd.to_numeric(df["base_mid"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        base_fair = np.clip(pd.to_numeric(df["base_fair"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        out["CONST_CORR_MID"] = clip_p(M_train * (base_mid if is_f3 else base_fair))
        out["base_fair"] = base_fair
    else:
        pA = np.clip(pd.to_numeric(df["pA"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        pB = np.clip(pd.to_numeric(df["pB"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        out["IND_PROD"] = clip_p(pA * pB)
        for fam in families:
            out[fam] = predict_family(fam, pA, pB, side, params[fam])
        base_mid = np.clip(pd.to_numeric(df["base_mid"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        base_fair = np.clip(pd.to_numeric(df["base_fair"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        out["CONST_CORR_MID"] = clip_p(M_train * (base_mid if is_f3 else base_fair))
        out["base_fair"] = base_fair
    return out


def _fit_params(train, side, is_triple, families):
    if is_triple:
        p1 = clip_p(pd.to_numeric(train["p1"], errors="coerce").to_numpy(float))
        p2 = clip_p(pd.to_numeric(train["p2"], errors="coerce").to_numpy(float))
        p3 = clip_p(pd.to_numeric(train["p3"], errors="coerce").to_numpy(float))
        y = train["y"].to_numpy(int)
        params = {"GAUSS3": fit_gauss3(p1, p2, p3, y)}
        m_tr = float(y.sum() / max((p1 * p2 * p3).sum(), 1e-9))
        M_train = float(np.clip(m_tr, 0.2, 5.0))
        pv = predict_gauss3(p1, p2, p3, params["GAUSS3"])
        train_ll = {"GAUSS3": float(np.mean(logloss_vec(y, pv)))}
        return params, M_train, train_ll
    pA = clip_p(pd.to_numeric(train["pA"], errors="coerce").to_numpy(float))
    pB = clip_p(pd.to_numeric(train["pB"], errors="coerce").to_numpy(float))
    y = train["y"].to_numpy(int)
    params, train_ll = {}, {}
    rng = np.random.default_rng(SEED + 41)
    idx = np.arange(len(y))
    if len(idx) > 5000:
        idx = np.sort(rng.choice(len(y), size=5000, replace=False))
    for fam in families:
        par = fit_family(fam, pA, pB, y, side)
        params[fam] = par
        pv = predict_family(fam, pA[idx], pB[idx], side, par)
        train_ll[fam] = float(np.mean(logloss_vec(y[idx], pv)))
    M_train = float(np.clip(float(y.sum() / max((pA * pB).sum(), 1e-9)), 0.2, 5.0))
    return params, M_train, train_ll


def _roi_arrays(df, ptype, side, nlegs, scenario, rfq, H_const=H_CONST):
    base = np.clip(pd.to_numeric(df["base_ask"], errors="coerce").to_numpy(float), 1e-5, 0.999)
    if scenario == "H_EMP":
        H, _, _ = haircut_rows(rfq, ptype, side, nlegs, base)
    elif scenario == "H_CONST":
        H, _, _ = haircut_rows(rfq, ptype, side, nlegs, base) if False else (np.full(len(base), H_const), H_const, 0.0)
    else:
        H = np.ones(len(base))
    c = np.clip(base * H, 1e-5, 0.999)
    allin = c + fee_ceil(c)
    profit = df["y"].to_numpy(float) - allin
    return c, allin, profit, H


def _creative_one(train, test, feat, side, fam, base_par, fold, ptype, sub_label, is_f3):
    if is_triple_guard(fam):
        return None
    if feat not in train.columns or feat not in test.columns:
        return None
    tr = train.copy()
    te = test.copy()
    tr[feat] = pd.to_numeric(tr[feat], errors="coerce")
    te[feat] = pd.to_numeric(te[feat], errors="coerce")
    tr = tr[np.isfinite(tr[feat].to_numpy(float))].copy()
    te = te[np.isfinite(te[feat].to_numpy(float))].copy()
    if len(tr) < 100 or len(te) < 40:
        return None
    med = float(np.median(tr[feat].to_numpy(float)))
    if not np.isfinite(med):
        return None
    tr_low = tr[tr[feat] <= med]
    tr_high = tr[tr[feat] > med]
    if len(tr_low) < 40 or len(tr_high) < 40:
        return None
    par_low = fit_family(fam, tr_low["pA"].to_numpy(float), tr_low["pB"].to_numpy(float),
                         tr_low["y"].to_numpy(int), side)
    par_high = fit_family(fam, tr_high["pA"].to_numpy(float), tr_high["pB"].to_numpy(float),
                          tr_high["y"].to_numpy(int), side)
    pA_te = clip_p(te["pA"].to_numpy(float))
    pB_te = clip_p(te["pB"].to_numpy(float))
    p_base = predict_family(fam, pA_te, pB_te, side, base_par)
    is_high = te[feat].to_numpy(float) > med
    p_mod = np.where(is_high,
                     predict_family(fam, pA_te, pB_te, side, par_high),
                     predict_family(fam, pA_te, pB_te, side, par_low))
    loss_mod = logloss_vec(te["y"].to_numpy(int), p_mod)
    loss_base = logloss_vec(te["y"].to_numpy(int), p_base)
    delta = loss_mod - loss_base
    st = cluster_pair_stats(delta, te, _next_seed(), improvement="lower")
    br_mod = brier_vec(te["y"].to_numpy(int), p_mod)
    br_base = brier_vec(te["y"].to_numpy(int), p_base)
    st_br = cluster_pair_stats(br_mod - br_base, te, _next_seed(), improvement="lower")
    tid = f"{fold}|{ptype}|{sub_label}|{side}|CREATIVE|{feat}|logloss"
    FAMILY_CREATIVE = "CREATIVE"
    rec = {
        "id": tid, "family": "CREATIVE", "scope": ("F3" if is_f3 else fold),
        "model": f"{fam}_REGIME", "baseline": f"{fam}_UNMOD", "metric": "logloss",
        "n": int(len(te)), "n_dates": int(te["date"].nunique()),
        "n_games": int(te["gid"].nunique()),
        "delta": st.get("mean"), "ci95_gid": st.get("ci95_gid"),
        "ci95_date": st.get("ci95_date"), "p_raw": st.get("p_cons"),
        "feat": feat, "median": med, "par_low": float(par_low), "par_high": float(par_high),
        "base_par": float(base_par), "n_low": int((~is_high).sum()), "n_high": int(is_high.sum()),
        "delta_brier": st_br.get("mean"), "ci95_gid_brier": st_br.get("ci95_gid"),
        "p_raw_brier": st_br.get("p_cons"),
        "hit_low": float(te.loc[~is_high, "y"].mean()) if (~is_high).any() else None,
        "hit_high": float(te.loc[is_high, "y"].mean()) if is_high.any() else None,
        "model_low": float(p_mod[~is_high].mean()) if (~is_high).any() else None,
        "model_high": float(p_mod[is_high].mean()) if is_high.any() else None,
    }
    FORMAL.append(rec)
    return rec


def is_triple_guard(fam):
    return str(fam).upper().startswith("GAUSS3")


def build_all_data():
    log("loading NBA historical consensus_main legs (real-vig only)")
    legs = load_nba_hist_legs()
    log(f"NBA hist legs={len(legs):,}; seasons={legs['season'].value_counts().to_dict()}")
    log("loading F3 NBA quote_time_log/results + combined box")
    f3_long, cov, pg_all, tg_all = load_f3_nba_panel()
    log(f"F3 NBA matched legs={len(f3_long):,}; dates={cov['matched_nba_dates']} games={cov['matched_nba_games']} gate={cov['full_f3_coverage_gate']}")
    feat = build_nba_features(pg_all, tg_all)
    log(f"causal NBA features rows={len(feat):,}")
    hist_pairs, f3_pairs = {}, {}
    for side, sd in [("YES", "OO"), ("NO", "UU")]:
        for pt in [PT_SAME, PT_TM, PT_OPP]:
            dd = _collect_hist_2leg(legs, feat, pt, side)
            for sub, df in dd.items():
                hist_pairs[(pt, sd, sub)] = df
    f3_nba_pairs = _collect_f3_nba_2leg(f3_long, feat)
    f3_pairs.update(f3_nba_pairs)
    log(f"F3 NBA pairs built: {sum(len(v) for v in f3_nba_pairs.values()):,} rows across {len(f3_nba_pairs)} cells")
    log("loading historical NHL/NFL/NCAAB real book-contract legs")
    nhl, nfl, ncaab, nhl_ds = load_hist_other_legs()
    log(f"hist other legs: NHL={len(nhl):,} NFL={len(nfl):,} NCAAB={len(ncaab):,}")
    hist_other = _collect_hist_other_2leg(nhl, nfl, ncaab)
    hist_pairs.update(hist_other)
    log("loading F3 NHL/NCAAB main-line legs (both sides derived)")
    f3_other, f3_other_audit = load_f3_other_legs()
    nhl_map = duckdb.connect().execute(f"""
        SELECT DISTINCT CAST(pid AS VARCHAR) pid, lower(trim(player)) player_l
        FROM read_parquet('{HERE / 'fs_nhl_contracts_features.parquet'}')
        WHERE player IS NOT NULL AND player != ''
    """).fetchdf()
    f3_other_pairs = _collect_f3_other_2leg(f3_other, nhl_map, nhl_ds, feat)
    f3_pairs.update(f3_other_pairs)
    log(f"F3 other pairs built: {sum(len(v) for v in f3_other_pairs.values()):,} rows across {len(f3_other_pairs)} cells")
    # triples (3-leg)
    hist_pairs.update(_collect_hist_nba_triples(legs, feat))
    f3_pairs.update(_collect_f3_nba_triples(f3_long, feat))
    # normalize columns / fill missing features
    for store in (hist_pairs, f3_pairs):
        for k, df in list(store.items()):
            if df is None or len(df) == 0:
                store.pop(k, None)
                continue
            for c in ["feat_pace", "feat_min_cv", "feat_pp"]:
                if c not in df.columns:
                    df[c] = np.nan
            df["date"] = df["date"].astype(str)
            df["gid"] = df["gid"].astype(str)
            df["season"] = df["season"].astype(str)
            df["side"] = df["side"].astype(str)
            df["ptype"] = df["ptype"].astype(str)
            df["subpair"] = df["subpair"].astype(str)
            store[k] = df.reset_index(drop=True)
    extra_cov = {
        "n_hist_legs": int(len(legs)),
        "n_hist_nhl": int(len(nhl)), "n_hist_nfl": int(len(nfl)), "n_hist_ncaab": int(len(ncaab)),
        "f3_other_legs": int(len(f3_other)),
        "f3_other_dates": int(f3_other["date"].nunique()) if len(f3_other) else 0,
        "f3_nhl_dates": int(f3_other.loc[f3_other["sport"] == "NHL", "date"].nunique()) if len(f3_other) else 0,
        "f3_ncaab_dates": int(f3_other.loc[f3_other["sport"] == "NCAAB", "date"].nunique()) if len(f3_other) else 0,
        "f3_other_audit": {k: v for k, v in (f3_other_audit or {}).items()
                           if k in ("entry_rows_after_quote_filters", "main_line_rows", "main_line_dates",
                                    "main_line_gids", "injury_out_excluded", "box_dnp_excluded",
                                    "dnp_total_excluded", "box_unmatched_player_rows")},
    }
    log(f"pair worksheets: hist cells={len(hist_pairs)}, F3 cells={len(f3_pairs)}, rows hist={sum(len(v) for v in hist_pairs.values()):,}, rows F3={sum(len(v) for v in f3_pairs.values()):,}")
    return legs, f3_long, feat, hist_pairs, f3_pairs, cov, extra_cov, nhl_ds


def evaluate_fold(fname, fold, is_f3, hist_pairs, f3_pairs, causal_hist, rfq, selected_out):
    res = {"cells": {}, "insufficient": []}
    creative_out = {}
    for pt in PT_ORDER:
        is_triple = pt in (PT_SAME3, PT_TM3)
        families = ["GAUSS3"] if is_triple else FAMILIES
        nlegs = 3 if is_triple else 2
        for sd in ["OO", "UU"]:
            subs = SUBPAIRS.get(pt, [])
            tr_parts, te_parts = [], []
            te_masks = {}
            for sub in subs:
                hk = (pt, sd, sub)
                dfh = hist_pairs.get(hk)
                if is_f3:
                    if dfh is not None and len(dfh):
                        tr_parts.append(dfh)
                    dff = f3_pairs.get(hk)
                    if dff is not None and len(dff):
                        te_parts.append(dff)
                else:
                    if dfh is not None and len(dfh):
                        tr_s = dfh[dfh["season"].isin(fold["train"])]
                        te_s = dfh[dfh["season"] == fold["test"]]
                        if len(tr_s):
                            tr_parts.append(tr_s)
                        if len(te_s):
                            te_parts.append(te_s)
            if not tr_parts or not te_parts:
                res["insufficient"].append(f"{pt}|{sd}:no_data")
                continue
            train = pd.concat(tr_parts, ignore_index=True)
            test = pd.concat(te_parts, ignore_index=True)
            if len(train) < MIN_TRAIN_N or len(test) < MIN_CELL_N:
                res["insufficient"].append(f"{pt}|{sd}:n_train={len(train)},n_test={len(test)}")
                continue
            gid_overlap = len(set(train["gid"].astype(str)) & set(test["gid"].astype(str)))
            params, M_train, train_ll = _fit_params(train, sd, is_triple, families)
            p_preds = _make_predictions(test, sd, is_triple, params, M_train, is_f3, families)
            # ---- causal family selection
            hkey = (pt, sd)
            prior = causal_hist.get(hkey, {})
            prior_fams = [f for f in families if len(prior.get(f, [])) > 0]
            if prior_fams:
                sel = min(prior_fams, key=lambda f: float(np.mean(prior[f])))
                sel_basis = "prior_oos_logloss"
            else:
                sel = min(families, key=lambda f: train_ll.get(f, 1e9))
                sel_basis = "train_logloss"
            # record current fold OOS logloss into history AFTER selection
            for fam in families:
                ll_cur = float(np.mean(logloss_vec(test["y"].to_numpy(int), p_preds[fam])))
                causal_hist.setdefault(hkey, {}).setdefault(fam, []).append(ll_cur)
            # ---- prob eval pooled
            models_out = {}
            for fam in families:
                md = {}
                for bl in ["IND_PROD", "CONST_CORR_MID"]:
                    for met in ["logloss", "brier"]:
                        rec = add_prob_formal(
                            f"{fname}|{pt}|{sd}|POOLED|{fam}|vs_{bl}|{met}",
                            "PROB", ("F3" if is_f3 else fname), fam, bl, met,
                            test, p_preds[fam], p_preds[bl])
                        md.setdefault(bl, {})[met] = {k: rec.get(k) for k in
                                                     ("delta", "ci95_gid", "ci95_date", "p_raw")}
                md["logloss_model"] = float(np.mean(logloss_vec(test["y"].to_numpy(int), p_preds[fam])))
                md["brier_model"] = float(np.mean(brier_vec(test["y"].to_numpy(int), p_preds[fam])))
                models_out[fam] = md
            baseline_out = {
                bl: {"logloss": float(np.mean(logloss_vec(test["y"].to_numpy(int), p_preds[bl]))),
                     "brier": float(np.mean(brier_vec(test["y"].to_numpy(int), p_preds[bl])))}
                for bl in ("IND_PROD", "CONST_CORR_MID")
            }
            # ---- F3 subpair prob formal + descriptive for all folds
            sub_out = {}
            for sub in subs:
                mask = test["subpair"].astype(str).eq(sub).to_numpy()
                if mask.sum() < MIN_CELL_N:
                    continue
                tsub = test.loc[mask].reset_index(drop=True)
                sm = {}
                for fam in families:
                    pv = p_preds[fam][mask]
                    smd = {"n": int(mask.sum()),
                           "logloss": float(np.mean(logloss_vec(tsub["y"].to_numpy(int), pv))),
                           "brier": float(np.mean(brier_vec(tsub["y"].to_numpy(int), pv))),
                           "d_logloss_vs_IND": float(np.mean(logloss_vec(tsub["y"].to_numpy(int), pv) -
                                                             logloss_vec(tsub["y"].to_numpy(int), p_preds["IND_PROD"][mask]))),
                           "d_logloss_vs_CC": float(np.mean(logloss_vec(tsub["y"].to_numpy(int), pv) -
                                                            logloss_vec(tsub["y"].to_numpy(int), p_preds["CONST_CORR_MID"][mask])))}
                    if is_f3:
                        for bl in ["IND_PROD", "CONST_CORR_MID"]:
                            rec = add_prob_formal(
                                f"{fname}|{pt}|{sub}|{sd}|SUB|{fam}|vs_{bl}|logloss",
                                "PROB", "F3", fam, bl, "logloss", tsub, pv, p_preds[bl][mask])
                            smd[f"vs_{bl}"] = {k: rec.get(k) for k in ("delta", "ci95_gid", "ci95_date", "p_raw")}
                    sm[fam] = smd
                sub_out[sub] = sm
            # ---- ROI for historical folds (F1/F2); F3 handled in frontier section
            roi_out = {}
            if not is_f3:
                for sc_name, _ in SCENARIOS:
                    c, allin, profit, H = _roi_arrays(test, pt, sd, nlegs, sc_name, rfq)
                    st_all = cluster_roi_stats(profit, allin, test, _next_seed(), B=B_BOOT)
                    rec_all = add_roi_formal(
                        f"{fname}|{pt}|{sd}|{sc_name}|ALL_TICKETS", "ROI", fname,
                        "ALL_TICKETS", sc_name, test, profit, allin, selection="ALL")
                    sel_mask = p_preds[sel] > allin
                    st_sel = None
                    if sel_mask.sum() >= 5:
                        rec_sel = add_roi_formal(
                            f"{fname}|{pt}|{sd}|{sc_name}|{sel}_MODEL", "ROI", fname, sel,
                            sc_name, test.loc[sel_mask].reset_index(drop=True),
                            profit[sel_mask], allin[sel_mask], selection="MODEL_SELECTED")
                        st_sel = {k: rec_sel.get(k) for k in ("n", "n_dates", "n_games", "roi", "ci95_gid", "ci95_date", "p_raw")}
                    roi_out[sc_name] = {
                        "n_all": int(len(test)), "roi_all": st_all.get("roi"),
                        "ci95_gid_all": st_all.get("ci95_gid"), "ci95_date_all": st_all.get("ci95_date"),
                        "mean_cost_all": float(np.mean(allin)),
                        "hit_all": float(test["y"].mean()),
                        "n_selected": int(sel_mask.sum()),
                        "roi_selected": st_sel.get("roi") if st_sel else None,
                        "ci95_gid_selected": st_sel.get("ci95_gid") if st_sel else None,
                        "ci95_date_selected": st_sel.get("ci95_date") if st_sel else None,
                        "p_selected": st_sel.get("p_raw") if st_sel else None,
                    }
            # ---- creative variables (2-leg only)
            if not is_triple:
                for feat_name in ["feat_pace", "feat_min_cv", "feat_pp"]:
                    cr = _creative_one(train, test, feat_name, sd, sel, params[sel], fname,
                                       pt, "POOLED", is_f3)
                    if cr is not None:
                        creative_out[f"{fname}|{pt}|{sd}|{feat_name}"] = cr
            cell_rec = {
                "n_train": int(len(train)), "n_test": int(len(test)),
                "n_dates_test": int(test["date"].nunique()),
                "n_games_test": int(test["gid"].nunique()),
                "gid_overlap_train_test": int(gid_overlap),
                "hit_test": float(test["y"].mean()),
                "mean_ind": float(p_preds["IND_PROD"].mean()),
                "mean_cc": float(p_preds["CONST_CORR_MID"].mean()),
                "params": {f: float(params[f]) for f in families},
                "M_train": float(M_train), "train_ll": train_ll,
                "selected_family": sel, "selected_basis": sel_basis,
                "baselines": baseline_out, "models": models_out,
                "subpairs": sub_out, "roi": roi_out,
            }
            res["cells"][f"{pt}|{sd}"] = cell_rec
            if is_f3:
                selected_out[(pt, sd)] = {
                    "family": sel, "basis": sel_basis,
                    "params": {f: float(params[f]) for f in families},
                    "M_train": float(M_train), "families": families,
                    "is_triple": is_triple, "nlegs": nlegs,
                    "train_ll": train_ll,
                }
            log(f"{fname} {pt} {sd}: tr={len(train)} te={len(test)} dates={test['date'].nunique()} "
                f"hit={test['y'].mean():.3f} sel={sel}({sel_basis}) "
                + " ".join(f"{f}:{models_out[f]['logloss_model']:.4f}" for f in families))
    return res, creative_out

def run_f3_frontier(f3_pairs, selected_out, rfq):
    frontier = {}
    pred_chunks = []
    for pt in PT_ORDER:
        is_triple = pt in (PT_SAME3, PT_TM3)
        nlegs = 3 if is_triple else 2
        for sd in ["OO", "UU"]:
            if (pt, sd) not in selected_out:
                continue
            si = selected_out[(pt, sd)]
            families = si["families"]
            sel_fam = si["family"]
            params = si["params"]
            M_train = si["M_train"]
            subs = SUBPAIRS.get(pt, [])
            frames = []
            for sub in subs:
                d = f3_pairs.get((pt, sd, sub))
                if d is not None and len(d):
                    frames.append(d)
            if not frames:
                continue
            full = pd.concat(frames, ignore_index=True)
            cells = [("POOLED", full)]
            if len(subs) > 1:
                for sub in subs:
                    d = f3_pairs.get((pt, sd, sub))
                    if d is not None and len(d) >= MIN_CELL_N:
                        cells.append((sub, d))
            for cell_label, df in cells:
                if len(df) < MIN_CELL_N:
                    frontier[f"{pt}|{sd}|{cell_label}"] = {"n": int(len(df)), "insufficient": True}
                    continue
                p_preds = _make_predictions(df, sd, is_triple, params, M_train, True, families)
                n_dates = int(df["date"].nunique())
                n_games = int(df["gid"].nunique())
                rec = {
                    "ptype": pt, "side": sd, "cell": cell_label, "n": int(len(df)),
                    "n_dates": n_dates, "n_games": n_games,
                    "hit_rate": float(df["y"].mean()),
                    "mean_base_ask": float(df["base_ask"].mean()),
                    "selected_family": sel_fam, "families": families,
                    "scenarios": {},
                }
                # profit curves for H* and grid
                base_ask = np.clip(df["base_ask"].to_numpy(float), 1e-5, 0.999)
                yv = df["y"].to_numpy(float)
                hstar_all, _ = roi_curve_and_hstar(df, base_ask)
                rec["H_star_roi_all_tickets"] = float(hstar_all)
                p_sel = p_preds[sel_fam]
                cmax_sel = c_max_for_p(p_sel)
                st_hm = boot_roi(cmax_sel, base_ask, df, "gid", B_BOOT, _next_seed())
                st_hmd = boot_roi(cmax_sel, base_ask, df, "date", B_BOOT, _next_seed())
                rec["H_star_model_sel"] = float(np.sum(cmax_sel) / max(np.sum(base_ask), 1e-12))
                rec["H_star_model_sel_ci_gid"] = st_hm.get("ci95")
                rec["H_star_model_sel_ci_date"] = st_hmd.get("ci95")
                # H-grid ROI point curves for selected family (ALL and MODEL_SELECTED)
                hg_all, hg_mod = {}, {}
                for hval in H_GRID:
                    c_g = np.clip(base_ask * hval, 1e-5, 0.999)
                    a_g = c_g + fee_ceil(c_g)
                    hg_all[str(hval)] = float(np.sum(yv - a_g) / max(np.sum(a_g), 1e-12))
                    m_g = p_sel > a_g
                    hg_mod[str(hval)] = (float(np.sum(yv[m_g] - a_g[m_g]) / max(np.sum(a_g[m_g]), 1e-12))
                                          if m_g.any() else None)
                rec["H_grid_roi_selected_all"] = hg_all
                rec["H_grid_roi_selected_model"] = hg_mod
                for sc_name, _ in SCENARIOS:
                    c, allin, profit, H = _roi_arrays(df, pt, sd, nlegs, sc_name, rfq)
                    st_all = cluster_roi_stats(profit, allin, df, _next_seed(), B=B_BOOT)
                    rid_all = f"F3|{pt}|{cell_label}|{sd}|{sc_name}|ALL_TICKETS"
                    if n_dates >= 2 and len(df) >= 5:
                        add_roi_formal(rid_all, "ROI", "F3", "ALL_TICKETS", sc_name, df,
                                       profit, allin, selection="ALL")
                    sc_rec = {
                        "ALL": {"n": int(len(df)), "n_dates": n_dates, "n_games": n_games,
                                "roi": st_all.get("roi"), "ci95_gid": st_all.get("ci95_gid"),
                                "ci95_date": st_all.get("ci95_date"), "p_raw": st_all.get("p_raw"),
                                "mean_allin": float(np.mean(allin)), "test_id": rid_all},
                        "by_family": {},
                    }
                    for fam in families:
                        mask = p_preds[fam] > allin
                        if mask.sum() < 5:
                            sc_rec["by_family"][fam] = {"n": int(mask.sum()), "insufficient": True}
                            continue
                        sub_df = df.loc[mask].reset_index(drop=True)
                        st = cluster_roi_stats(profit[mask], allin[mask], sub_df, _next_seed(), B=B_BOOT)
                        rid = f"F3|{pt}|{cell_label}|{sd}|{sc_name}|{fam}_MODEL"
                        if sub_df["date"].nunique() >= 2:
                            add_roi_formal(rid, "ROI", "F3", fam, sc_name, sub_df,
                                           profit[mask], allin[mask], selection="MODEL_SELECTED")
                        sc_rec["by_family"][fam] = {
                            "n": int(mask.sum()), "n_dates": int(sub_df["date"].nunique()),
                            "n_games": int(sub_df["gid"].nunique()),
                            "hit_rate": float(sub_df["y"].mean()),
                            "mean_allin": float(np.mean(allin[mask])),
                            "roi": st.get("roi"), "ci95_gid": st.get("ci95_gid"),
                            "ci95_date": st.get("ci95_date"), "p_raw": st.get("p_raw"),
                            "test_id": rid,
                        }
                    for bl in ["IND_PROD", "CONST_CORR_MID"]:
                        mask = p_preds[bl] > allin
                        if mask.sum() >= 5:
                            st = cluster_roi_stats(profit[mask], allin[mask],
                                                   df.loc[mask].reset_index(drop=True), _next_seed(), B=B_BOOT)
                            sc_rec[f"{bl}_MODEL"] = {
                                "n": int(mask.sum()), "roi": st.get("roi"),
                                "ci95_gid": st.get("ci95_gid"), "ci95_date": st.get("ci95_date"),
                                "p_raw": st.get("p_raw"),
                            }
                    rec["scenarios"][sc_name] = sc_rec
                # fair-correlation stress pricing (counterargument: RFQ/mid already prices correlation via M_train)
                H_emp_arr, _, _ = haircut_rows(rfq, pt, sd, nlegs, base_ask)
                base_mid_arr = np.clip(pd.to_numeric(df["base_mid"], errors="coerce").to_numpy(float),
                                       1e-6, 1 - 1e-6)
                cost_fc = np.clip(M_train * base_mid_arr * H_emp_arr, 1e-5, 0.999)
                allin_fc = cost_fc + fee_ceil(cost_fc)
                profit_fc = yv - allin_fc
                st_fc_all = cluster_roi_stats(profit_fc, allin_fc, df, _next_seed(), B=B_BOOT)
                mask_fc = p_sel > allin_fc
                st_fc_sel = None
                if mask_fc.sum() >= 5:
                    st_fc_sel = cluster_roi_stats(profit_fc[mask_fc], allin_fc[mask_fc],
                                                  df.loc[mask_fc].reset_index(drop=True),
                                                  _next_seed(), B=B_BOOT)
                rec["faircorr_pricing"] = {
                    "description": "cost = clip(M_train * base_mid * H_emp) + ceil fee; tests whether edge survives if RFQ prices correlation at the CONST_CORR_MID benchmark",
                    "ALL": {"n": int(len(df)), "roi": st_fc_all.get("roi"),
                            "ci95_gid": st_fc_all.get("ci95_gid"),
                            "ci95_date": st_fc_all.get("ci95_date"),
                            "mean_allin": float(np.mean(allin_fc))},
                    "SELECTED_FAMILY": {"family": sel_fam, "n": int(mask_fc.sum()),
                                        "roi": st_fc_sel.get("roi") if st_fc_sel else None,
                                        "ci95_gid": st_fc_sel.get("ci95_gid") if st_fc_sel else None,
                                        "ci95_date": st_fc_sel.get("ci95_date") if st_fc_sel else None},
                }
                # formal prob ids for selected family
                if cell_label == "POOLED":
                    rec["prob_ids"] = {
                        "vs_IND_PROD": f"F3|{pt}|{sd}|POOLED|{sel_fam}|vs_IND_PROD|logloss",
                        "vs_CONST_CORR_MID": f"F3|{pt}|{sd}|POOLED|{sel_fam}|vs_CONST_CORR_MID|logloss",
                    }
                else:
                    rec["prob_ids"] = {
                        "vs_IND_PROD": f"F3|{pt}|{cell_label}|{sd}|SUB|{sel_fam}|vs_IND_PROD|logloss",
                        "vs_CONST_CORR_MID": f"F3|{pt}|{cell_label}|{sd}|SUB|{sel_fam}|vs_CONST_CORR_MID|logloss",
                    }
                frontier[f"{pt}|{sd}|{cell_label}"] = rec
                log(f"F3 frontier {pt} {sd} {cell_label}: n={rec['n']} dates={n_dates} hit={rec['hit_rate']:.3f} "
                    f"H_emp_roi_all={sc_rec['ALL']['roi'] if False else rec['scenarios']['H_EMP']['ALL']['roi']} "
                    f"H*_model={rec['H_star_model_sel']:.3f}")
                # prediction artifact (2-leg and 3-leg pooled cells)
                if cell_label == "POOLED":
                    H_row, _, _ = haircut_rows(rfq, pt, sd, nlegs, base_ask)
                    c_row = np.clip(base_ask * H_row, 1e-5, 0.999)
                    a_row = c_row + fee_ceil(c_row)
                    z = pd.DataFrame({
                        "p_model": p_sel, "p_market": c_row, "outcome": df["y"].astype(int).to_numpy(),
                        "date": df["date"].astype(str).to_numpy(), "gid": df["gid"].astype(str).to_numpy(),
                        "ptype": pt, "subpair": df["subpair"].astype(str).to_numpy(), "side": sd,
                        "n_legs": nlegs, "base_ask": base_ask, "H_emp": H_row,
                        "allin_cost": a_row, "selected_family": sel_fam,
                    })
                    pred_chunks.append(z)
    preds_df = pd.concat(pred_chunks, ignore_index=True) if pred_chunks else pd.DataFrame()
    return frontier, preds_df


def run_frozen_eval(primary_rec, frontier, preds_df):
    fsum, blind_summary = {"preds_rows": 0, "cell": primary_rec.get("cell") if primary_rec else None}, None
    try:
        if primary_rec is None or len(preds_df) == 0:
            fsum["error"] = "no_primary_panel"
            return fsum, blind_summary
        key = f"{primary_rec['ptype']}|{primary_rec['side']}|{primary_rec['cell']}"
        p = primary_rec
        z = preds_df[(preds_df["ptype"] == p["ptype"]) & (preds_df["side"] == p["side"])].copy()
        if p["cell"] != "POOLED" and "subpair" in z.columns:
            z = z[z["subpair"] == p["cell"]].copy()
        if len(z) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["outcome"].astype(int).to_numpy(),
            "p_market": z["p_market"].astype(float).to_numpy(),
            "p_model": np.clip(z["p_model"].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "test",
        })
        if not np.isfinite(pdf[["p_market", "p_model"]].to_numpy()).all():
            fsum["error"] = "nonfinite_primary_panel"
            return fsum, blind_summary
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", "FBQ706_PRIMARY_F3_SELECTED_COPULA",
               "--family", "FBQ706_PAIRTYPE_COPULA", "--status", "discard",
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
            bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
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
                                 ["result", "tol", "n_recomputed", "split", "comparisons", "blocks", "notes"]
                                 if k in bj}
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

def compute_gates(frontier, formal_by_id, cov):
    gates = {}
    for key, rec in frontier.items():
        if rec.get("insufficient"):
            continue
        pt, sd, cell = rec["ptype"], rec["side"], rec["cell"]
        sel = rec["selected_family"]
        # probability gate
        prob_checks = {}
        prob_pass = True
        for bl in ["IND_PROD", "CONST_CORR_MID"]:
            tid = rec.get("prob_ids", {}).get(f"vs_{bl}")
            fr = formal_by_id.get(tid)
            ok = bool(fr and fr.get("delta") is not None and fr["delta"] < 0 and
                      fr.get("q_bh") is not None and fr["q_bh"] <= 0.05 and
                      fr.get("q_holm") is not None and fr["q_holm"] <= 0.05 and
                      fr.get("ci95_gid") and fr["ci95_gid"][1] < 0 and
                      fr.get("ci95_date") and fr["ci95_date"][1] < 0)
            prob_pass = prob_pass and ok
            prob_checks[bl] = {"test_id": tid,
                               "delta": fr.get("delta") if fr else None,
                               "ci95_gid": fr.get("ci95_gid") if fr else None,
                               "ci95_date": fr.get("ci95_date") if fr else None,
                               "q_bh": fr.get("q_bh") if fr else None,
                               "q_holm": fr.get("q_holm") if fr else None, "pass": ok}
        # ROI gate under H_EMP
        rois = rec["scenarios"].get("H_EMP", {})
        all_r = rois.get("ALL", {})
        fr_all = formal_by_id.get(all_r.get("test_id"))
        roi_all_pass = bool(fr_all and fr_all.get("roi") is not None and fr_all["roi"] > 0 and
                            fr_all.get("ci95_gid") and fr_all["ci95_gid"][0] > 0 and
                            fr_all.get("ci95_date") and fr_all["ci95_date"][0] > 0 and
                            fr_all.get("q_bh") is not None and fr_all["q_bh"] <= 0.05 and
                            fr_all.get("q_holm") is not None and fr_all["q_holm"] <= 0.05)
        sfam = rois.get("by_family", {}).get(sel, {})
        fr_sel = formal_by_id.get(sfam.get("test_id"))
        roi_sel_pass = bool(fr_sel and fr_sel.get("roi") is not None and fr_sel["roi"] > 0 and
                            fr_sel.get("ci95_gid") and fr_sel["ci95_gid"][0] > 0 and
                            fr_sel.get("ci95_date") and fr_sel["ci95_date"][0] > 0 and
                            fr_sel.get("q_bh") is not None and fr_sel["q_bh"] <= 0.05 and
                            fr_sel.get("q_holm") is not None and fr_sel["q_holm"] <= 0.05)
        roi_pass = bool(roi_all_pass or roi_sel_pass)
        dates_ok = bool(rec["n_dates"] >= 15 and rec["n"] >= MIN_CELL_N)
        deploy = bool(roi_pass and dates_ok)
        edge = bool(deploy and prob_pass)
        gates[key] = {
            "ptype": pt, "side": sd, "cell": cell, "n": rec["n"],
            "n_dates": rec["n_dates"], "n_games": rec["n_games"],
            "selected_family": sel, "prob_pass": bool(prob_pass), "prob_checks": prob_checks,
            "roi_all_pass": roi_all_pass, "roi_sel_pass": roi_sel_pass, "roi_pass": roi_pass,
            "dates_15plus_gate": dates_ok, "deployable": deploy, "edge": edge,
        }
    edge_cells = [k for k, v in gates.items() if v["edge"]]
    deploy_cells = [k for k, v in gates.items() if v["deployable"]]
    prob_pass_cells = [k for k, v in gates.items() if v["prob_pass"] and v["dates_15plus_gate"]]
    coverage_ok = bool(cov.get("full_f3_coverage_gate"))
    if coverage_ok:
        if edge_cells:
            verdict = "EDGE"
        elif deploy_cells:
            verdict = "DEPLOYABLE FIX"
        else:
            verdict = "NO EDGE"
    else:
        verdict = "INCONCLUSIVE"
    summary = {
        "verdict": verdict, "EDGE": bool(verdict == "EDGE"),
        "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"),
        "edge_cells": edge_cells, "deployable_cells": deploy_cells,
        "prob_pass_cells": prob_pass_cells,
        "n_cells_tested": len(gates), "coverage_gate": coverage_ok,
        "fail_closed": bool(verdict in ("NO EDGE", "INCONCLUSIVE")),
    }
    return gates, summary


def build_report(payload):
    cov = payload["coverage"]
    rfq = payload["rfq_audit"]
    folds = payload["folds"]
    frontier = payload["f3_frontier"]
    gates = payload["gates"]
    gs = payload["gate_summary"]
    formal = payload["formal"]
    by_id = {r["id"]: r for r in formal}
    L = []
    A = L.append
    A(f"# {STUDY}")
    A("")
    A(f"**Verdict: {gs['verdict']}**")
    A("")
    A(f"Decision flags: EDGE={gs['EDGE']}; DEPLOYABLE_FIX={gs['DEPLOYABLE_FIX']}; fail_closed={gs['fail_closed']}.")
    A(f"Generated {payload['generated_utc']} | runtime {payload['runtime_sec']:.1f}s | seeds={SEED} | B={B_BOOT} | FAST={FAST}")
    A("")
    A("## 1. Executive summary")
    A("")
    A(f"- Tested causal pair-type copula selection (Gaussian, Student-t, Clayton, Gumbel; trivariate Gaussian for 3-leg) against IND_PROD and CONST_CORR_MID on OOS joint log-loss / Brier and post-fee F3 ROI under empirical pair-type RFQ haircuts.")
    A(f"- F3 coverage gate (15+ ET slate dates and 23k+ legs from quote_time_log + results.jsonl): {cov.get('full_f3_coverage_gate')} (NBA prop legs={cov.get('matched_nba_legs')}, dates={cov.get('matched_nba_dates')}, games={cov.get('matched_nba_games')}; settled tickers={cov.get('settled_tickers')}, Dec ET dates={cov.get('settled_et_dates_dec')}).")
    A(f"- Cells tested on F3 frontier: {gs['n_cells_tested']}; probability beats both baselines (q<=0.05, clustered CIs <0): {len(gs['prob_pass_cells'])}; ROI pass under H_EMP with CIs>0 and q<=0.05: {len(gs['deployable_cells'])}; EDGE cells: {len(gs['edge_cells'])}.")
    A(f"- Verdict rule: EDGE requires F3 coverage gate, copula beats IND and CONST_CORR_MID on OOS log-loss (BH q<=0.05, both clustered CIs <0) and positive post-fee F3 ROI with both gid- and ET-date-clustered 95% CIs >0 (BH q<=0.05) under empirical pair-type RFQ haircuts; fail-closed to NO EDGE/INCONCLUSIVE.")
    A("")
    A("## 2. Inputs, guardrails, and data coverage")
    A("")
    A("- Research only; no bets, no trading APIs, no live processes touched, no git commit/push. SQLite opened read-only only for audit.")
    A(f"- Banned synthetic-ask source `translated_main_fair` excluded everywhere (rows used = 0; historical F1/F2 use real-vig `consensus_main` / `book_contract` / `book_game_contract`; F3 uses real Kalshi ask/bid/mid with spread <= 0.05).")
    A(f"- Exact ceil taker fee `ceil(7*p*(1-p))/100` applied to all ROI; DNP/scalar-void excluded; Nov 28-29 excluded; ET slate dates converted from UTC timestamps on box joins.")
    A(f"- F3 quote files={cov.get('quote_files')}, entry rows={cov.get('entry_ticker_sides')}, matched NBA long legs={cov.get('matched_nba_legs')}, F3 other legs={payload['extra_coverage'].get('f3_other_legs')} (NHL dates={payload['extra_coverage'].get('f3_nhl_dates')}, NCAAB dates={payload['extra_coverage'].get('f3_ncaab_dates')}).")
    A(f"- Historical NBA consensus_main legs={payload['n_hist_legs']:,}; historical other legs: NHL={payload['n_hist_nhl']:,}, NFL={payload['n_hist_nfl']:,}, NCAAB={payload['n_hist_ncaab']:,}. All folds have zero gid overlap between train and test (max overlap reported in JSON: {payload['max_gid_overlap']}).")
    A(f"- Maker diagnostic (CoS-064 Guardrail 3): shadow_sim rows={payload['maker_diagnostic'].get('n_rows')}, ET dates={payload['maker_diagnostic'].get('n_dates')} (<15 => diagnostic only, maker ROI claim = False).")
    A(f"- SQLite read-only audit: opened_mode_ro={payload['sqlite_ro_audit'].get('opened_mode_ro')}, tables={payload['sqlite_ro_audit'].get('tables')}.")
    A("")
    A("## 3. Method")
    A("")
    A("- F3 NBA pair construction mirrors the SLQ-074/FBQ-622 core filters: main-line legs only (`is_main`), leg asks in [0.05, 0.95], and ask product < 0.98; this removes alt-line combinatorial duplication and keeps the exact-ask acceptance frontier executable. F3 NHL/NCAAB use FBQ-683 main-line legs with the same ask bounds.")
    A("- Pair types: same_player_cross_stat (pts/tpm/ast/reb sub-pairs), teammate_pg_ast_x_c_pts_reb (G AST x C PTS/REB), opponent_pace_linked (opposing-team top-2 prior-PTS), nhl_pp1_linemate (same-team top-2 causal prior PP-share points), nfl_teammate_receiving (top-2 line, historical WF), ncaab_game_total_x_spread (home_or_over total x spread), same_player_triple and teammate_triple (3-leg, GAUSS3).")
    A("- Copula orientation per FBQ-664: GAUSS/STUDENT_T on survival `bvn_surv(1-pA,1-pB,rho)` / `t_surv(1-pA,1-pB,rho,df=4)`; GUMBEL/CLAYTON upper (UU) uses CDF orientation, lower (OO) uses survival orientation; parameters fitted by train log-loss MLE on a grid. Trivariate Gaussian equicorrelation uses `gauss3_surv` on `1-p`.")
    A("- CONST_CORR_MID = M_train * product of leg fair (F1/F2) or Kalshi mid (F3), M_train = sum(y_train)/sum(product margins train) (SLQ-074 definition). B1_market_close = product of real-vig devig fair; F3 B2 = Kalshi ask/mid real quotes.")
    A("- Causal family selection: F1 by train log-loss; F2 by F1 OOS log-loss; F3 by pooled F1+F2 OOS log-loss (fallback train log-loss when unavailable). Walk-forward only; no refit on test.")
    A("- Empirical RFQ haircut methodology: parse real pregame rows from `data/real_kalshi_combos.jsonl` with FBQ-622 helpers; per-leg geometric cut = (price/prod(ask))^(1/n_legs); containment taxonomy for same-player pairs (YES_YES vs NO_NO orientation), noncontainment for cross-player; flat median H by taxonomy/side/n_legs times a price elasticity fitted by OLS on log per-leg cut vs log(price) and log(n_legs); clipped [0.90,1.60]. Stress scenarios: H_CONST=1.0854 and H=1.00. No nth-root smearing.")
    A("- Multiplicity: global Benjamini-Hochberg and Holm across all formal prob/ROI/creative tests; conservative p = max(p_gid, p_date) from B=2000 cluster bootstrap.")
    A("")
    A("## 4. Empirical RFQ haircut audit (real Kalshi combos)")
    A("")
    A(f"- Total rows={rfq.get('total_rows')}, pregame parsed={rfq.get('pregame_parsed_rows')}, direct 2-leg pregame={rfq.get('direct_2leg_pregame_rows')}, skipped={rfq.get('skipped')}.")
    A(f"- True same-game 2-leg RFQ quotes are absent in primary logs (FBQ-683); haircut surface is inferred from pregame combo price/prod(ask) geometric cuts per leg by containment taxonomy and price.")
    A("")
    A("| subset | n | H2 median | H2 95% CI | H3 median | H3 95% CI | median price | median n_legs |")
    A("|---|---:|---:|---|---:|---|---:|---:|")
    for k in ["containment_YES_YES", "containment_NO_NO", "containment_MIXED", "containment_all", "noncontainment_all", "all_pregame"]:
        st = rfq.get("by_subset", {}).get(k, {})
        if not st.get("n"):
            continue
        A(f"| {k} | {st['n']} | {fmt(st.get('h2_median'),3)} | {fmt_ci(st.get('h2_ci95'),3)} | {fmt(st.get('h3_median'),3)} | {fmt_ci(st.get('h3_ci95'),3)} | {fmt(st.get('median_price'),3)} | {fmt(st.get('n_legs_median'),1)} |")
    A("")
    ex = rfq.get("h_emp_curve", {}).get("examples", {})
    A("| price | same OO H | same UU H | cross OO H | cross3 UU H |")
    A("|---:|---:|---:|---:|---:|")
    for pk, row in ex.items():
        A(f"| {pk.replace('price=','')} | {fmt(row.get('same_O'),3)} | {fmt(row.get('same_U'),3)} | {fmt(row.get('cross_O'),3)} | {fmt(row.get('cross3_U'),3)} |")
    A("")
    A(f"- Price slope (noncontainment): {rfq.get('price_slope', {}).get('noncontainment')}; containment: {rfq.get('price_slope', {}).get('containment')}.")
    A("")
    A("## 5. Historical OOS F1/F2 (real-vig consensus/book contracts)")
    A("")
    A("| fold | pair_type | side | n_test | dates | hit | sel_family | LL IND | LL CC | LL SEL | dLL vs IND [gid CI] | q_BH | dLL vs CC [gid CI] | q_BH | dBrier vs IND | dBrier vs CC |")
    A("|---|---|---|---:|---:|---:|---|---:|---:|---:|---|---:|---|---:|---:|---:|")
    for fname in ["F1", "F2"]:
        if fname not in folds:
            continue
        for key, cell in sorted(folds[fname]["cells"].items()):
            pt, sd = key.split("|")
            sel = cell["selected_family"]
            mm = cell["models"][sel]
            bl = cell["baselines"]
            i_ind = by_id.get(f"{fname}|{pt}|{sd}|POOLED|{sel}|vs_IND_PROD|logloss", {})
            i_cc = by_id.get(f"{fname}|{pt}|{sd}|POOLED|{sel}|vs_CONST_CORR_MID|logloss", {})
            b_ind = by_id.get(f"{fname}|{pt}|{sd}|POOLED|{sel}|vs_IND_PROD|brier", {})
            b_cc = by_id.get(f"{fname}|{pt}|{sd}|POOLED|{sel}|vs_CONST_CORR_MID|brier", {})
            A(f"| {fname} | {pt} | {sd} | {cell['n_test']} | {cell['n_dates_test']} | {fmt(cell['hit_test'],3)} | {sel} | {fmt(bl['IND_PROD']['logloss'],4)} | {fmt(bl['CONST_CORR_MID']['logloss'],4)} | {fmt(mm['logloss_model'],4)} | {fmt(i_ind.get('delta'),4)} {fmt_ci(i_ind.get('ci95_gid'),3)} | {fmt(i_ind.get('q_bh'),4)} | {fmt(i_cc.get('delta'),4)} {fmt_ci(i_cc.get('ci95_gid'),3)} | {fmt(i_cc.get('q_bh'),4)} | {fmt(b_ind.get('delta'),4)} | {fmt(b_cc.get('delta'),4)} |")
    A("")
    A("## 6. F3 OOS probability scores (Dec-2026 real Kalshi quotes, zero-refit)")
    A("")
    A("| pair_type | side | n | dates | games | hit | sel_family | LL IND | LL CC | LL SEL | dLL vs IND [gid CI, date CI] | q_BH | dLL vs CC [gid CI, date CI] | q_BH | dBrier vs IND | dBrier vs CC |")
    A("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---|---:|---:|---:|")
    if "F3" in folds:
        for key, cell in sorted(folds["F3"]["cells"].items()):
            pt, sd = key.split("|")
            sel = cell["selected_family"]
            mm = cell["models"][sel]
            bl = cell["baselines"]
            i_ind = by_id.get(f"F3|{pt}|{sd}|POOLED|{sel}|vs_IND_PROD|logloss", {})
            i_cc = by_id.get(f"F3|{pt}|{sd}|POOLED|{sel}|vs_CONST_CORR_MID|logloss", {})
            b_ind = by_id.get(f"F3|{pt}|{sd}|POOLED|{sel}|vs_IND_PROD|brier", {})
            b_cc = by_id.get(f"F3|{pt}|{sd}|POOLED|{sel}|vs_CONST_CORR_MID|brier", {})
            A(f"| {pt} | {sd} | {cell['n_test']} | {cell['n_dates_test']} | {cell['n_games_test']} | {fmt(cell['hit_test'],3)} | {sel} | {fmt(bl['IND_PROD']['logloss'],4)} | {fmt(bl['CONST_CORR_MID']['logloss'],4)} | {fmt(mm['logloss_model'],4)} | {fmt(i_ind.get('delta'),4)} {fmt_ci(i_ind.get('ci95_gid'),3)} {fmt_ci(i_ind.get('ci95_date'),3)} | {fmt(i_ind.get('q_bh'),4)} | {fmt(i_cc.get('delta'),4)} {fmt_ci(i_cc.get('ci95_gid'),3)} {fmt_ci(i_cc.get('ci95_date'),3)} | {fmt(i_cc.get('q_bh'),4)} | {fmt(b_ind.get('delta'),4)} | {fmt(b_cc.get('delta'),4)} |")
    A("")
    A("## 7. F3 exact 2-leg / 3-leg RFQ acceptance frontier")
    A("")
    A("### 7a. Pooled pair-type cells (selected causal family)")
    A("")
    A("| pair_type | side | cell | n | dates | hit | mean ask | H_emp ROI ALL [gid CI, date CI] | q_BH | ROI ALL H=1.00 | ROI ALL H_CONST | ROI SEL H_emp [gid CI, date CI] | n_sel | q_BH | H*_roi | H*_model [gid CI] | gate |")
    A("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|---|---|")
    def _frow(key, rec):
        pt, sd, cell = rec["ptype"], rec["side"], rec["cell"]
        g = gates.get(key, {})
        sc = rec["scenarios"]
        emp = sc.get("H_EMP", {})
        allr = emp.get("ALL", {})
        fa = by_id.get(allr.get("test_id"), {})
        selr = emp.get("by_family", {}).get(rec["selected_family"], {})
        fs = by_id.get(selr.get("test_id"), {})
        A(f"| {pt} | {sd} | {cell} | {rec['n']} | {rec['n_dates']} | {fmt(rec['hit_rate'],3)} | {fmt(rec['mean_base_ask'],3)} | {fmt(allr.get('roi'),4)} {fmt_ci(allr.get('ci95_gid'),3)} {fmt_ci(allr.get('ci95_date'),3)} | {fmt(fa.get('q_bh'),4)} | {fmt(sc.get('H_1.00', {}).get('ALL', {}).get('roi'),3)} | {fmt(sc.get('H_CONST', {}).get('ALL', {}).get('roi'),3)} | {fmt(selr.get('roi'),4)} {fmt_ci(selr.get('ci95_gid'),3)} {fmt_ci(selr.get('ci95_date'),3)} | {selr.get('n')} | {fmt(fs.get('q_bh'),4)} | {fmt(rec.get('H_star_roi_all_tickets'),3)} | {fmt(rec.get('H_star_model_sel'),3)} {fmt_ci(rec.get('H_star_model_sel_ci_gid'),3)} | {'EDGE' if g.get('edge') else ('DEPLOY' if g.get('deployable') else ('prob' if g.get('prob_pass') else 'fail'))} |")
    pooled_keys = [k for k, r in frontier.items() if not r.get("insufficient") and r["cell"] == "POOLED"]
    for key in pooled_keys:
        _frow(key, frontier[key])
    A("")
    A("### 7b. Sub-pair slices (same-player and teammate sub-pairs)")
    A("")
    A("| pair_type | side | cell | n | dates | hit | mean ask | H_emp ROI ALL [gid CI, date CI] | q_BH | ROI ALL H=1.00 | ROI ALL H_CONST | ROI SEL H_emp [gid CI, date CI] | n_sel | q_BH | H*_roi | H*_model | gate |")
    A("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---|")
    sub_keys = [k for k, r in frontier.items() if not r.get("insufficient") and r["cell"] != "POOLED"]
    for key in sub_keys:
        _frow(key, frontier[key]) if False else None
        pt, sd, cell = frontier[key]["ptype"], frontier[key]["side"], frontier[key]["cell"]
        rec = frontier[key]
        g = gates.get(key, {})
        sc = rec["scenarios"]
        emp = sc.get("H_EMP", {})
        allr = emp.get("ALL", {})
        fa = by_id.get(allr.get("test_id"), {})
        selr = emp.get("by_family", {}).get(rec["selected_family"], {})
        fs = by_id.get(selr.get("test_id"), {})
        A(f"| {pt} | {sd} | {cell} | {rec['n']} | {rec['n_dates']} | {fmt(rec['hit_rate'],3)} | {fmt(rec['mean_base_ask'],3)} | {fmt(allr.get('roi'),4)} {fmt_ci(allr.get('ci95_gid'),3)} {fmt_ci(allr.get('ci95_date'),3)} | {fmt(fa.get('q_bh'),4)} | {fmt(sc.get('H_1.00', {}).get('ALL', {}).get('roi'),3)} | {fmt(sc.get('H_CONST', {}).get('ALL', {}).get('roi'),3)} | {fmt(selr.get('roi'),4)} {fmt_ci(selr.get('ci95_gid'),3)} {fmt_ci(selr.get('ci95_date'),3)} | {selr.get('n')} | {fmt(fs.get('q_bh'),4)} | {fmt(rec.get('H_star_roi_all_tickets'),3)} | {fmt(rec.get('H_star_model_sel'),3)} | {'EDGE' if g.get('edge') else ('DEPLOY' if g.get('deployable') else ('prob' if g.get('prob_pass') else 'fail'))} |")
    A("")
    A("### 7c. Baseline model-selected ROI at H_emp (IND vs CONST_CORR_MID vs selected copula)")
    A("")
    A("| pair_type | side | cell | n | ROI SEL H_emp | n_IND | ROI IND H_emp | n_CC | ROI CC H_emp |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for key in pooled_keys:
        rec = frontier[key]
        emp = rec["scenarios"].get("H_EMP", {})
        selr = emp.get("by_family", {}).get(rec["selected_family"], {})
        ind = emp.get("IND_PROD_MODEL", {}) or {}
        cc = emp.get("CONST_CORR_MID_MODEL", {}) or {}
        A(f"| {rec['ptype']} | {rec['side']} | {rec['cell']} | {rec['n']} | {fmt(selr.get('roi'),4)} | {ind.get('n')} | {fmt(ind.get('roi'),4)} | {cc.get('n')} | {fmt(cc.get('roi'),4)} |")
    A("")
    A("### 7d. Fair-correlation stress pricing (counterargument: RFQ/mid already prices correlation at M_train)")
    A("")
    A("| pair_type | side | cell | n | n_sel | ROI ALL faircorr [gid CI, date CI] | ROI SEL faircorr [gid CI, date CI] |")
    A("|---|---|---|---:|---:|---|---|")
    for key in pooled_keys:
        rec = frontier[key]
        fc = rec.get("faircorr_pricing") or {}
        fa = fc.get("ALL") or {}
        fs = fc.get("SELECTED_FAMILY") or {}
        A(f"| {rec['ptype']} | {rec['side']} | {rec['cell']} | {rec['n']} | {fs.get('n')} | {fmt(fa.get('roi'),4)} {fmt_ci(fa.get('ci95_gid'),3)} {fmt_ci(fa.get('ci95_date'),3)} | {fmt(fs.get('roi'),4)} {fmt_ci(fs.get('ci95_gid'),3)} {fmt_ci(fs.get('ci95_date'),3)} |")
    A("")
    A("## 8. Creative walk-forward causal variables")
    A("")
    cr = payload["creative"]
    if cr:
        A("| fold | pair_type | side | feature | n | median | par_low | par_high | base_par | dLL (mod - unmod) [gid CI] | q_BH | dBrier | n_low | n_high | hit_low | hit_high |")
        A("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|")
        for k, r in sorted(cr.items()):
            parts = k.split("|")
            A(f"| {parts[0]} | {parts[1]} | {parts[2]} | {r.get('feat')} | {r.get('n')} | {fmt(r.get('median'),3)} | {fmt(r.get('par_low'),3)} | {fmt(r.get('par_high'),3)} | {fmt(r.get('base_par'),3)} | {fmt(r.get('delta'),4)} {fmt_ci(r.get('ci95_gid'),3)} | {fmt(r.get('q_bh'),4)} | {fmt(r.get('delta_brier'),4)} | {r.get('n_low')} | {r.get('n_high')} | {fmt(r.get('hit_low'),3)} | {fmt(r.get('hit_high'),3)} |")
    else:
        A("- No creative variable had enough finite train/test coverage for a valid walk-forward test.")
    A("")
    A("## 9. Multiplicity, frozen evaluation, and verification")
    A("")
    mult = payload["multiplicity"]
    A(f"- Formal tests registered: {mult['n_tests']} (prob={mult['n_prob']}, ROI={mult['n_roi']}, creative={mult['n_creative']}); BH q<=0.05 count={mult['bh_sig_05']}; Holm q<=0.05 count={mult['holm_sig_05']}; conservative p=max(p_gid,p_date).")
    A(f"- Frozen evaluator on primary F3 selected-model panel: {payload['frozen_evaluator']}.")
    A(f"- Blind recompute: {payload['blind_recompute']}.")
    A(f"- MASTER_FINDINGS append: {payload.get('master_findings_append')}.")
    A("")
    A("## 10. Strongest counterargument tested head-on")
    A("")
    ca = payload["counterargument"]
    A(f"- Counterargument: Kalshi RFQ already prices pair-type positive correlation (CONST_CORR_MID / empirical haircut), so any copula uplift in hit rate is absorbed before fees. Test: compare selected-family log-loss vs CONST_CORR_MID and ROI_ALL/ROI_MODEL under H_EMP, H_CONST, and H=1.00 across F3 cells.")
    A(f"- Result: probability cells beating CONST_CORR_MID with q<=0.05 and both clustered CIs<0 = {ca['prob_beats_cc_count']}/{ca['n_cells']}; cells with positive ROI at H=1.00 = {ca['roi_pos_at_1_count']}; at H_emp = {ca['roi_pos_at_emp_count']}; under H_CONST = {ca['roi_pos_at_const_count']}; H*_roi median={fmt(ca['median_hstar_roi'],3)}, H*_model median={fmt(ca['median_hstar_model'],3)}. Counterargument {'is NOT supported' if ca['prob_beats_cc_count'] > 0 and ca['roi_pos_at_emp_count'] > 0 else 'is supported: no tested cell clears both the probability and post-fee empirical-haircut ROI gates'}.")
    A("")
    A("## 11. Gates and verdict")
    A("")
    A(f"- Verdict: **{gs['verdict']}**; edge_cells={gs['edge_cells']}; deployable_cells={gs['deployable_cells']}; prob_pass_cells={gs['prob_pass_cells']}; coverage_gate={gs['coverage_gate']}.")
    A(f"- Fail-closed rule applied: any ROI CI crossing 0, missing F3 15-date coverage, or failure of the probability gate prevents EDGE.")
    A(f"- If not EDGE: why missed = {ca['why_missed']}.")
    A("")
    A("## 12. Limitations")
    A("")
    A("- Same-game 2-leg RFQ quotes are absent in primary logs; H_emp is an inferred containment-taxonomy/price surface from pregame combo quotes, supplemented by the SLQ-074 canonical H_CONST=1.0854 stress and H=1.00 no-haircut stress.")
    A("- F3 NHL PP1-linemate legs cover 14 ET dates (<15), so NHL F3 cells are diagnostic only and cannot satisfy the 15-date promotion gate. F3 NCAAB dates are reported in JSON.")
    A("- Maker simulation is single-leg and covers 10 ET dates (<15) in shadow_sim; no maker ROI/EDGE claim is made; maker diagnostic is descriptive only.")
    A("- Historical F1/F2 use real-vig book consensus/contract prices, not Kalshi asks; only F3 uses real Kalshi asks. Copula parameters are pair-type pooled; sub-pair fits may differ.")
    A("")
    A("## 13. Artifacts")
    A("")
    for k, v in payload["artifacts"].items():
        A(f"- {k}: `{v}`")
    A("- Inputs read: `research/freebuff_runs/fs_nba_base.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/freebuff_runs/fs_nhl_dataset.parquet`, `research/freebuff_runs/fs_nhl_contracts_features.parquet`, `research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `data/real_kalshi_combos.jsonl`, `research/forward_tracker/results.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `data/odds_hist.db` (read-only).")
    A("- Reproduce: `python3 research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.py` (set FBQ706_FAST=1 for a quick reduced-bootstrap smoke run).")
    return "\n".join(L) + "\n"

def maybe_append_master(payload):
    marker = "<!-- FBQ-706 verified summary -->"
    if not MASTER.exists():
        return "master_missing"
    txt = MASTER.read_text()
    if marker in txt:
        return "already_present"
    r = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                       capture_output=True, text=True)
    ok = False
    try:
        vj = json.loads(r.stdout)
        ok = bool(r.returncode == 0 and vj.get("result") == "PASS")
    except Exception:
        ok = bool(r.returncode == 0 and "PASS" in r.stdout)
    if not ok:
        return f"not_appended_verify_failed: rc={r.returncode} {r.stdout[-300:]} {r.stderr[-200:]}"
    gs = payload["gate_summary"]
    ca = payload["counterargument"]
    pp = payload.get("primary_panel") or {}
    cov = payload["coverage"]
    mult = payload["multiplicity"]
    fam = pp.get("selected_family") or "n/a"
    ftxt = (f"primary F3 cell {pp.get('ptype')}/{pp.get('side')}/{pp.get('cell')}: n={pp.get('n')}, "
            f"dates={pp.get('n_dates')}, selected_family={fam}, "
            f"ROI_ALL_H_emp={fmt(pp.get('roi_all_h_emp'),4)}, "
            f"ROI_SEL_H_emp={fmt(pp.get('roi_sel_h_emp'),4)}") if pp else "no primary F3 cell"
    lines = [
        marker,
        "## FBQ-706 verified summary (2026-12-26) — SLQ-074 Child #1: pair-type copula selection vs exact RFQ haircut",
        f"1. **Verdict: {gs['verdict']}** — {ftxt}; F3 coverage gate={cov.get('full_f3_coverage_gate')} "
        f"(NBA legs={cov.get('matched_nba_legs')}, dates={cov.get('matched_nba_dates')}); edge_cells={len(gs['edge_cells'])}, "
        f"deployable_cells={len(gs['deployable_cells'])}, prob_pass_cells={len(gs['prob_pass_cells'])}.",
        f"2. **OOS metric & clustered 95% CI**: formal tests={mult['n_tests']} (prob={mult['n_prob']}, ROI={mult['n_roi']}, "
        f"creative={mult['n_creative']}), BH q<=0.05={mult['bh_sig_05']}, Holm q<=0.05={mult['holm_sig_05']}; "
        f"F3 cells beating CONST_CORR_MID on log-loss (q<=0.05, both clustered CIs<0)={ca['prob_beats_cc_count']}/{ca['n_cells']}; "
        f"F3 ROI-positive cells at H_1.00={ca['roi_pos_at_1_count']}, at H_emp={ca['roi_pos_at_emp_count']}, at H_CONST={ca['roi_pos_at_const_count']}; "
        f"median H*_roi={fmt(ca['median_hstar_roi'],3)}, median H*_model={fmt(ca['median_hstar_model'],3)}.",
        f"3. **Mechanism**: pair-type copulas (Gaussian/Student-t/Clayton/Gumbel; GAUSS3 for 3-leg) fitted causally on real-vig "
        f"consensus/book margins with empirical Kalshi RFQ haircuts (containment vs noncontainment taxonomy, price slope; direct 2-leg "
        f"pregame quotes={payload['rfq_audit'].get('direct_2leg_pregame_rows')}, H_CONST stress={H_CONST}); "
        f"counterargument (RFQ/CONST_CORR already prices correlation) {'not supported' if ca['prob_beats_cc_count']>0 and ca['roi_pos_at_emp_count']>0 else 'supported by fail-closed gates'}.",
        f"4. **Verdict detail**: {ca['why_missed']}; frozen_evaluator primary panel rows={payload['frozen_evaluator'].get('preds_rows')}; "
        f"blind_recompute={payload['blind_recompute'].get('result') if isinstance(payload['blind_recompute'], dict) else payload['blind_recompute']}; "
        f"maker diagnostic only (<15 ET dates, maker_roi_claim=False); SQLite opened read-only={payload['sqlite_ro_audit'].get('opened_mode_ro')}.",
        f"5. **Artifacts**: `research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.py`, "
        f"`research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.json`, "
        f"`research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.md`, "
        f"`research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve_preds.csv`.",
    ]
    with open(MASTER, "a") as f:
        f.write("\n" + "\n".join(lines) + "\n")
    return "appended_verified_5line_summary"


def main():
    log("starting FBQ-706 (research only, real-vig / real Kalshi asks, causal walk-forward)")
    sqlite_audit = sqlite_readonly_audit()
    maker = shadow_maker_diag()
    log(f"audits: sqlite_ro={sqlite_audit.get('opened_mode_ro')}; maker_diag_dates={maker.get('n_dates')}")
    legs, f3_long, feat, hist_pairs, f3_pairs, cov, extra_cov, nhl_ds = build_all_data()
    cov_all = dict(cov)
    cov_all.update(extra_cov)
    rfq = audit_empirical_rfq()
    log(f"RFQ audit: pregame_parsed={rfq.get('pregame_parsed_rows')} direct2={rfq.get('direct_2leg_pregame_rows')} "
        f"h2_cont={rfq.get('by_subset',{}).get('containment_all',{}).get('h2_median')} "
        f"h2_non={rfq.get('by_subset',{}).get('noncontainment_all',{}).get('h2_median')}")
    causal_hist, selected_out, folds_out, creative_all = {}, {}, {}, {}
    for fold in FOLDS:
        fname = fold["name"]
        is_f3 = (fname == "F3")
        log(f"=== fold {fname}: train={fold['train']} test={fold['test']} iff3={is_f3} ===")
        res, cr = evaluate_fold(fname, fold, is_f3, hist_pairs, f3_pairs, causal_hist, rfq, selected_out)
        folds_out[fname] = res
        creative_all.update(cr)
        log(f"fold {fname} cells={len(res['cells'])} insufficient={len(res['insufficient'])} creative={len(cr)}")
    max_overlap = 0
    for fname, res in folds_out.items():
        for cell in res["cells"].values():
            max_overlap = max(max_overlap, int(cell.get("gid_overlap_train_test", 0)))
    log(f"max gid overlap across folds={max_overlap}")
    log("running F3 exact 2-leg / 3-leg RFQ acceptance frontier")
    frontier, preds_df = run_f3_frontier(f3_pairs, selected_out, rfq)
    # multiplicity over ALL formal tests
    pvals = [r.get("p_raw") for r in FORMAL]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for r, qb, qh in zip(FORMAL, qbh, qholm):
        r["q_bh"] = None if not np.isfinite(qb) else float(qb)
        r["q_holm"] = None if not np.isfinite(qh) else float(qh)
    formal_by_id = {r["id"]: r for r in FORMAL}
    mult = {
        "n_tests": int(len(FORMAL)),
        "n_prob": int(sum(1 for r in FORMAL if r.get("family") == "PROB")),
        "n_roi": int(sum(1 for r in FORMAL if r.get("family") == "ROI")),
        "n_creative": int(sum(1 for r in FORMAL if r.get("family") == "CREATIVE")),
        "bh_sig_05": int(sum(1 for r in FORMAL if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
        "holm_sig_05": int(sum(1 for r in FORMAL if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
        "conservative_p": "max(p_gid_cluster, p_date_cluster) from B=%d cluster bootstrap" % B_BOOT,
    }
    log(f"formal tests={mult['n_tests']} BH<=0.05={mult['bh_sig_05']} Holm<=0.05={mult['holm_sig_05']}")
    gates, gs = compute_gates(frontier, formal_by_id, cov_all)
    log(f"GATES verdict={gs['verdict']} edge={gs['edge_cells']} deploy={gs['deployable_cells']} prob={gs['prob_pass_cells']}")
    # primary F3 panel for frozen evaluation/blind recompute
    primary_key, primary_roi = None, -1e9
    for k, r in frontier.items():
        if r.get("insufficient"):
            continue
        if r["n_dates"] >= 15 and r["n"] >= 50:
            rr = (r["scenarios"].get("H_EMP", {}).get("ALL", {}) or {}).get("roi")
            if rr is not None and np.isfinite(rr) and rr > primary_roi:
                primary_roi, primary_key = float(rr), k
    primary_rec = frontier.get(primary_key) if primary_key else None
    primary_panel = None
    if primary_rec is not None:
        emp = primary_rec["scenarios"].get("H_EMP", {})
        selr = emp.get("by_family", {}).get(primary_rec["selected_family"], {})
        primary_panel = {
            "key": primary_key, "ptype": primary_rec["ptype"], "side": primary_rec["side"],
            "cell": primary_rec["cell"], "n": primary_rec["n"],
            "n_dates": primary_rec["n_dates"], "n_games": primary_rec["n_games"],
            "hit_rate": primary_rec["hit_rate"],
            "selected_family": primary_rec["selected_family"],
            "roi_all_h_emp": emp.get("ALL", {}).get("roi"),
            "roi_all_h_emp_ci_gid": emp.get("ALL", {}).get("ci95_gid"),
            "roi_all_h_emp_ci_date": emp.get("ALL", {}).get("ci95_date"),
            "roi_sel_h_emp": selr.get("roi"),
            "roi_sel_h_emp_ci_gid": selr.get("ci95_gid"),
            "roi_sel_h_emp_ci_date": selr.get("ci95_date"),
            "n_sel": selr.get("n"),
        }
    log(f"primary F3 panel for frozen eval: {primary_key} roi_all_H_emp={primary_roi:.4f}" if primary_key else "no primary F3 panel")
    fsum, blind_summary = run_frozen_eval(primary_rec, frontier, preds_df)
    log(f"frozen_evaluator: {fsum}; blind: {blind_summary}")
    # counterargument metrics & why-missed narrative
    recs = [r for r in frontier.values() if not r.get("insufficient")]
    n_cells = len(gates)
    prob_beats_cc = int(sum(1 for k, g in gates.items()
                            if g["prob_checks"].get("CONST_CORR_MID", {}).get("pass")))
    def _cnt(sc_name):
        c = 0
        for r in recs:
            rr = (r["scenarios"].get(sc_name, {}).get("ALL", {}) or {}).get("roi")
            if rr is not None and rr > 0:
                c += 1
        return c
    roi1, roie, roic = _cnt("H_1.00"), _cnt("H_EMP"), _cnt("H_CONST")
    hs_roi = [r.get("H_star_roi_all_tickets") for r in recs if r.get("H_star_roi_all_tickets") is not None]
    hs_mod = [r.get("H_star_model_sel") for r in recs if r.get("H_star_model_sel") is not None]
    ca = {
        "n_cells": int(n_cells),
        "prob_beats_cc_count": int(prob_beats_cc),
        "prob_pass_cells": len(gs["prob_pass_cells"]),
        "roi_pos_at_1_count": int(roi1), "roi_pos_at_emp_count": int(roie),
        "roi_pos_at_const_count": int(roic),
        "median_hstar_roi": float(np.median(hs_roi)) if hs_roi else None,
        "median_hstar_model": float(np.median(hs_mod)) if hs_mod else None,
        "deployable_cells": len(gs["deployable_cells"]), "edge_cells": len(gs["edge_cells"]),
    }
    if gs["verdict"] == "EDGE":
        ca["why_missed"] = "n/a (EDGE cells cleared all gates)"
    else:
        parts = []
        if not cov_all.get("full_f3_coverage_gate"):
            parts.append("F3 15-date/23k-leg coverage gate failed")
        if len(gs["prob_pass_cells"]) == 0:
            parts.append(f"0/{n_cells} cells beat both IND and CONST_CORR_MID on OOS log-loss with BH q<=0.05 and both clustered CIs<0")
        if len(gs["deployable_cells"]) == 0:
            parts.append(f"0/{n_cells} cells had positive H_emp post-fee ROI with both gid/date clustered 95% CIs>0 and BH q<=0.05 (ROI-positive points: H=1.00 {roi1}, H_emp {roie}, H_CONST {roic})")
        if len(gs["prob_pass_cells"]) > 0 and len(gs["deployable_cells"]) == 0:
            parts.append("copula probability gains did not exceed the empirical RFQ haircut after fees")
        if len(gs["deployable_cells"]) > 0 and len(gs["edge_cells"]) == 0:
            parts.append("ROI passed but probability gate vs IND/CONST_CORR_MID did not clear multiplicity")
        ca["why_missed"] = "; ".join(parts) if parts else "failed-closed"
    # clean and write predictions artifact
    if len(preds_df):
        preds_df = preds_df.replace([np.inf, -np.inf], np.nan)
        req = ["p_model", "p_market", "outcome", "date", "gid", "base_ask", "H_emp", "allin_cost"]
        preds_df = preds_df.dropna(subset=req).copy()
        preds_df = preds_df[preds_df["p_model"].between(0, 1) & preds_df["p_market"].between(0, 1)].copy()
        preds_df["p_model"] = np.clip(preds_df["p_model"].astype(float), 1e-6, 1 - 1e-6)
        preds_df["p_market"] = np.clip(preds_df["p_market"].astype(float), 1e-6, 1 - 1e-6)
        preds_df = preds_df.reset_index(drop=True)
        preds_df.to_csv(OUT_PREDS, index=False, na_rep="", float_format="%.6f")
    else:
        pd.DataFrame(columns=["p_model", "p_market", "outcome", "date", "gid"]).to_csv(OUT_PREDS, index=False)
    log(f"wrote predictions artifact {OUT_PREDS.name} rows={len(preds_df):,}")
    artifacts = {
        "script": "research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.py",
        "metrics_json": "research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.json",
        "report_md": "research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.md",
        "predictions_csv": "research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve_preds.csv",
        "master_findings": "research/freebuff_runs/MASTER_FINDINGS.md",
    }
    payload = {
        "study_id": STUDY, "verdict": gs["verdict"], "edge": gs["EDGE"],
        "deployable_fix": gs["DEPLOYABLE_FIX"],
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_sec": float(time.time() - T0), "seed": SEED, "B_boot": B_BOOT, "fast": FAST,
        "coverage": cov_all, "extra_coverage": extra_cov,
        "n_hist_legs": int(extra_cov.get("n_hist_legs", 0)),
        "n_hist_nhl": int(extra_cov.get("n_hist_nhl", 0)),
        "n_hist_nfl": int(extra_cov.get("n_hist_nfl", 0)),
        "n_hist_ncaab": int(extra_cov.get("n_hist_ncaab", 0)),
        "max_gid_overlap": int(max_overlap),
        "rfq_audit": rfq,
        "folds": folds_out, "f3_selected": {f"{k[0]}|{k[1]}": v for k, v in selected_out.items()},
        "f3_frontier": frontier, "gates": gates, "gate_summary": gs,
        "creative": creative_all, "formal": FORMAL, "multiplicity": mult,
        "counterargument": ca, "primary_panel": primary_panel,
        "frozen_evaluator": fsum, "blind_recompute": blind_summary,
        "maker_diagnostic": maker, "sqlite_ro_audit": sqlite_audit,
        "artifacts": artifacts, "banned_source_rows_used": 0,
        "master_findings_append": "pending_verification",
    }
    payload = safe_json(payload)
    with open(OUT_JSON, "w") as f:
        json.dump(payload, f, indent=2, allow_nan=False)
    with open(OUT_MD, "w") as f:
        f.write(build_report(payload))
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")
    status = maybe_append_master(payload)
    payload["master_findings_append"] = status
    payload = safe_json(payload)
    with open(OUT_JSON, "w") as f:
        json.dump(payload, f, indent=2, allow_nan=False)
    with open(OUT_MD, "w") as f:
        f.write(build_report(payload))
    log(f"master_findings append status={status}")
    log(f"DONE verdict={payload['verdict']} runtime={time.time()-T0:.1f}s")
    print(json.dumps({
        "verdict": payload["verdict"], "edge_cells": gs["edge_cells"],
        "deployable_cells": gs["deployable_cells"], "prob_pass_cells": gs["prob_pass_cells"],
        "n_formal": mult["n_tests"], "bh_sig_05": mult["bh_sig_05"],
        "f3_gate": cov_all.get("full_f3_coverage_gate"),
        "frozen": fsum, "blind": blind_summary,
        "master_findings_append": status, "runtime_sec": round(time.time() - T0, 1),
    }, indent=2))


if __name__ == "__main__":
    main()








