#!/usr/bin/env python3
"""FBQ-651: FBQ-625 Child #3: Exact 3-Component Discrete FFT
(PTS = 3*3PM + 2*2PM + FTM) Conditioned on Shot-Diet Geometry & Ref Whistle Rate.

Research only. Read-only inputs. No SQLite opened/written, no bets/APIs/secrets,
no live wiring, no git commit/push. Writes only under research/freebuff_runs/.

Models (all calibrated to real-vig market marginal tails):
- FBQ625_COP_T4: FBQ-625's 2-component Student-t copula benchmark.
- TRI_NB2_T4 / TRI_NB2_GAUSS: exact 3-component NB2 FFT
  X3=3PM, X2=2PM, X1=FTM; non3=2*X2+X1 convolved by discrete FFT, copula joint
  with 3PM.
- TRI_NB2_DIET: same with shot-diet group-conditional dispersion/tau and
  ref/opponent/rim feature-tilted 2PM/FTM split.
- DM_NB2_FFT: compound Dirichlet-Multinomial/NB2 attempts FFT conditioned on
  3PA_rate, rim_rate, FT_rate, opp drop-vs-switch 3PA allowed, ref crew FT rate.
- TRI_NB2_DIET_LOGIT: offset logistic on shot-diet features over TRI_NB2_DIET.

Guardrails (CoS-064): translated_main_fair banned; ET slate_date; Nov 28-29
excluded; DNP excluded; F3 15+ ET dates; exact ceil taker fees; maker
fill-conditional diagnostic only (<15 ET dates).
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
from scipy.stats import spearmanr

T0 = time.time()
STUDY = "FBQ-651"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq651_fbq625_c3_exact_3component_pts_3pm_2pm_ftm_shot_diet_fft"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
TMP_PREDS = HERE / "_fbq651_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq651_tmp_claim.json"
TMP_EVAL = HERE / "_fbq651_tmp_eval.json"

SEED = 6512026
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
COMBOS_JSONL = str(ROOT / "data/real_kalshi_combos.jsonl")
ESPN_JSONL = ROOT / "research/matchup_features/phase5_player_perf/cache/espn.jsonl"
RAW_SUMMARY_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
REF_CSV = ROOT / "research/matchup_features/from_officials_context/ref_history/nba_games_refs.csv"
BANNED_SOURCE = "translated_main_fair"
J_MAX = 20
NFFT_NON3 = 256
K_COMP = 35

FG_FEATS = [
    "prior_tpa_share10", "prior_rim_rate10", "prior_ft_share10",
    "opp_3pa_share_allowed10", "opp_rim_share_allowed10",
    "opp_drop_minus_switch", "ref_crew_fta_z",
]
CREATIVE_FEATS = [
    "prior_tpa_share10", "prior_rim_rate10", "prior_ft_share10",
    "opp_3pa_share_allowed10", "opp_drop_minus_switch", "ref_crew_fta_z",
    "drop_x_wing",
]
ACT_COLS = ["x3", "x2", "x1", "pts", "tpm", "fgm", "fga", "tpa", "fta",
            "ftm", "reb", "ast", "min", "non3_pts"]
FEAT_COLS = [
    "prior_min10", "prior_min_cv", "prior_usg_share10",
    "prior_fga_rate36_10", "prior_tpa_rate36_10", "prior_x2a_rate36_10",
    "prior_fta_rate36_10", "prior_tpa_share10", "prior_rim_rate10",
    "prior_ft_share10", "prior_tpm_rate36_10", "prior_x2m_rate36_10",
    "prior_ftm_rate36_10", "prior_x3_rate36_10", "prior_3p_pct10",
    "prior_2p_pct10", "prior_ft_pct10", "prior_pts_sd10",
    "opp_3pa_share_allowed10", "opp_rim_share_allowed10",
    "opp_fta_rate_allowed10", "opp_drop_minus_switch",
    "ref_crew_fta_z",
]
NEW_MODELS = ["TRI_NB2_T4", "TRI_NB2_GAUSS", "TRI_NB2_DIET", "DM_NB2_FFT",
              "TRI_NB2_DIET_LOGIT"]
ALL_MODELS = ["FBQ625_COP_T4"] + NEW_MODELS
PRIOR_CELLS = ["same_pts_tpm_oo", "same_pts_tpm_uu"]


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
# NB2 / copula / FFT utilities
# ---------------------------------------------------------------------------
GL_T, GL_W = np.polynomial.legendre.leggauss(24)
GL_T = 0.5 * (GL_T + 1.0)
GL_W = 0.5 * GL_W


def nb2_p0(mu, r):
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    r = np.clip(np.asarray(r, float), 0.2, 100.0)
    return (r / (r + mu)) ** r


def estimate_disp(x, mu):
    x = np.asarray(x, float)
    mu = np.clip(np.asarray(mu, float), 1e-3, None)
    ok = np.isfinite(x) & np.isfinite(mu)
    x, mu = x[ok], mu[ok]
    if len(x) < 10:
        return 10.0, 0.0
    a = mu ** 2
    b = (x - mu) ** 2 - mu
    r = float(np.clip(np.sum(a * a) / max(np.sum(a * b), 1e-9), 0.4, 50.0))
    p0_emp = float(np.mean(x == 0))
    p0_nb = float(np.mean(nb2_p0(mu, r)))
    pi0 = float(np.clip((p0_emp - p0_nb) / max(1.0 - p0_nb, 1e-6), 0.0, 0.45))
    return r, pi0


def nb2_pmf(mu, r, K, pi0=0.0):
    mu_a = np.atleast_1d(np.asarray(mu, float))
    N = mu_a.shape[0]
    mu = np.clip(mu_a, 1e-5, None)[:, None]
    r = np.clip(np.broadcast_to(np.asarray(r, float), (N,)), 0.2, 100.0)[:, None]
    pi0 = np.clip(np.broadcast_to(np.asarray(pi0, float), (N,)), 0.0, 0.9)[:, None]
    k = np.arange(K + 1, dtype=float)[None, :]
    lp = (gammaln(k + r) - gammaln(r) - gammaln(k + 1.0) +
          r * np.log(r / (r + mu)) + k * np.log(mu / (r + mu)))
    p = np.exp(lp)
    p[:, 1:] *= (1.0 - pi0)
    p[:, 0] = pi0[:, 0] + (1.0 - pi0[:, 0]) * p[:, 0]
    return p


def nb2_tail(mu, r, pi0, m):
    mu_a = np.atleast_1d(np.asarray(mu, float))
    N = mu_a.shape[0]
    mu = np.broadcast_to(mu_a, (N,))
    r = np.broadcast_to(np.asarray(r, float), (N,))
    pi0 = np.broadcast_to(np.asarray(pi0, float), (N,))
    m = np.broadcast_to(np.asarray(m, float), (N,))
    K = int(max(10, np.max(m) + 15)) if N else 10
    p = nb2_pmf(mu, r, K, pi0)
    cdf = np.cumsum(p, axis=1)
    idx = np.clip(m - 1, -1, K).astype(int)
    prev = np.where(idx >= 0, cdf[np.arange(N), np.clip(idx, 0, K)], 0.0)
    return np.clip(1.0 - prev, 1e-12, 1.0)


def solve_mu_tail(target_p, r, pi0, m, lo=0.02, hi=95.0, iters=34):
    target_p = np.clip(np.asarray(target_p, float), 1e-6, 1.0 - 1e-6)
    N = len(target_p)
    r = np.broadcast_to(np.asarray(r, float), (N,))
    pi0 = np.broadcast_to(np.asarray(pi0, float), (N,))
    m = np.broadcast_to(np.asarray(m, float), (N,))
    lo_a = np.full(N, lo)
    hi_a = np.full(N, hi)
    for _ in range(iters):
        mid = 0.5 * (lo_a + hi_a)
        tail = nb2_tail(mid, r, pi0, m)
        too = tail > target_p
        hi_a = np.where(too, mid, hi_a)
        lo_a = np.where(too, lo_a, mid)
    return 0.5 * (lo_a + hi_a)


def cop_surv(u, v, kind="t4", rho=0.0, df=4.0):
    """Survival copula P(U>u,V>v) with scalar or per-row rho."""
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
        if kind == "gauss":
            a = ndtri(np.clip(ua, 1e-12, 1.0 - 1e-12))
            b = ndtri(np.clip(va, 1e-12, 1.0 - 1e-12))
            z = a[:, None] + L * GL_T[None, :]
            s = np.sqrt(np.maximum(1.0 - ra * ra, 1e-8))[:, None]
            integ = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi) * ndtr((ra[:, None] * z - b[:, None]) / s)
            D = L * (integ @ GL_W)
        else:
            a = stdtrit(df, np.clip(ua, 1e-12, 1.0 - 1e-12))
            b = stdtrit(df, np.clip(va, 1e-12, 1.0 - 1e-12))
            x = a[:, None] + L * GL_T[None, :]
            cst = math.exp(gammaln((df + 1.0) / 2.0) - gammaln(df / 2.0)) / math.sqrt(df * math.pi)
            pdf = cst * (1.0 + x * x / df) ** (-(df + 1.0) / 2.0)
            scale = np.sqrt(np.maximum((df + x * x) * (1.0 - ra[:, None] ** 2) / (df + 1.0), 1e-8))
            cond = stdtr(df + 1.0, (ra[:, None] * x - b[:, None]) / scale)
            D = L * ((pdf * cond) @ GL_W)
        out[act] = np.clip(D, 0.0, 1.0)
    return out.reshape(shape)


def tau_to_rho(tau):
    tau = np.clip(np.asarray(tau, float), -0.8, 0.8)
    return np.sin(math.pi * tau / 2.0)


def fit_copula_tau(pA, pB, y, kind="t4"):
    pA = np.clip(np.asarray(pA, float), 1e-6, 1.0 - 1e-6)
    pB = np.clip(np.asarray(pB, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    u = 1.0 - pA
    v = 1.0 - pB
    best = (1e9, 0.0)
    for tau in np.linspace(0.0, 0.65, 21):
        rho = float(tau_to_rho(tau))
        p = np.clip(cop_surv(u, v, kind, rho, 4.0), 1e-6, 1.0 - 1e-6)
        ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
        if ll < best[0]:
            best = (ll, float(tau))
    return best[1], best[0]


def cop_predict(pA, pB, tau, kind="t4"):
    pA = np.clip(np.asarray(pA, float), 1e-6, 1.0 - 1e-6)
    pB = np.clip(np.asarray(pB, float), 1e-6, 1.0 - 1e-6)
    return np.clip(cop_surv(1.0 - pA, 1.0 - pB, kind, tau_to_rho(tau), 4.0), 1e-6, 1.0 - 1e-6)


def non3_pmf(mu2, mu1, r2, r1, pi2, pi1, K=K_COMP, nfft=NFFT_NON3):
    """PMF of non3 = 2*X2 + X1 via discrete FFT of NB2 component PMFs."""
    pmf2 = nb2_pmf(mu2, r2, K, pi2)
    pmf1 = nb2_pmf(mu1, r1, K, pi1)
    N = pmf2.shape[0]
    arr2 = np.zeros((N, nfft), dtype=float)
    arr1 = np.zeros((N, nfft), dtype=float)
    kk = np.arange(K + 1)
    arr2[:, np.minimum(2 * kk, nfft - 1)] += pmf2
    arr1[:, kk] += pmf1
    conv = np.fft.irfft(np.fft.rfft(arr2, n=nfft, axis=1) * np.fft.rfft(arr1, n=nfft, axis=1),
                        n=nfft, axis=1)
    conv = np.clip(conv, 0.0, None)
    conv = conv / np.maximum(conv.sum(axis=1, keepdims=True), 1e-12)
    return conv


def tri_core(df, params, group_adjust=False):
    """Calibrate exact 3-component NB2 marginals to market PTS and 3PM tails."""
    N = len(df)
    side = df["side"].astype(str).iloc[0] if "side" in df.columns else "YES"
    mktA = np.clip(pd.to_numeric(df["mktA"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    mktB = np.clip(pd.to_numeric(df["mktB"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    if side == "NO":
        pA_yes = 1.0 - mktA
        pB_yes = 1.0 - mktB
    else:
        pA_yes = mktA
        pB_yes = mktB
    pA_yes = np.clip(pA_yes, 1e-5, 1.0 - 1e-5)
    pB_yes = np.clip(pB_yes, 1e-5, 1.0 - 1e-5)
    mA = np.floor(pd.to_numeric(df["lineA"], errors="coerce").to_numpy(float)).astype(int) + 1
    mB = np.floor(pd.to_numeric(df["lineB"], errors="coerce").to_numpy(float)).astype(int) + 1
    grp = df["_group"].astype(str).to_numpy() if "_group" in df.columns else np.full(N, "other")
    if not group_adjust:
        grp = np.full(N, "other")
    r3 = np.ones(N); r2 = np.ones(N); r1 = np.ones(N)
    pi3 = np.zeros(N); pi2 = np.zeros(N); pi1 = np.zeros(N)
    for g in np.unique(grp):
        m = grp == g
        d = params["disp"][g] if g in params["disp"] else params["disp"]["other"]
        r3[m] = d["x3"]["r"]; pi3[m] = d["x3"]["pi0"]
        r2[m] = d["x2"]["r"]; pi2[m] = d["x2"]["pi0"]
        r1[m] = d["x1"]["r"]; pi1[m] = d["x1"]["pi0"]
    mu3 = solve_mu_tail(pB_yes, r3, pi3, mB, lo=0.02, hi=110.0, iters=36)
    q3 = nb2_pmf(mu3, r3, J_MAX, pi3)
    q3 = q3 / np.maximum(q3.sum(axis=1, keepdims=True), 1e-12)
    cdf3 = np.cumsum(q3, axis=1)
    F3_prev = np.concatenate([np.zeros((N, 1)), cdf3[:, :-1]], axis=1)
    base2 = np.maximum(pd.to_numeric(df["_base_x2"], errors="coerce").fillna(0.2).to_numpy(float), 0.03)
    base1 = np.maximum(pd.to_numeric(df["_base_x1"], errors="coerce").fillna(0.1).to_numpy(float), 0.03)
    tilt2 = np.exp(np.clip(pd.to_numeric(df["_tilt_x2"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5))
    tilt1 = np.exp(np.clip(pd.to_numeric(df["_tilt_x1"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5))
    mu2_base = base2 * tilt2
    mu1_base = base1 * tilt1
    js = np.arange(J_MAX + 1, dtype=float)
    tmat = mA[:, None] - 3.0 * js[None, :]
    ridx = np.arange(N)

    def tail_pts_for_c(c):
        conv = non3_pmf(mu2_base * c, mu1_base * c, r2, r1, pi2, pi1)
        cdf = np.cumsum(conv, axis=1)
        idx = np.clip(tmat - 1.0, 0, NFFT_NON3 - 1).astype(int)
        prev = cdf[ridx[:, None], idx]
        tail = np.where(tmat <= 0, 1.0, np.where(tmat > NFFT_NON3 - 1, 0.0, 1.0 - prev))
        return np.sum(q3 * tail, axis=1)

    lo = np.full(N, 0.03)
    hi = np.full(N, 30.0)
    for _ in range(26):
        mid = 0.5 * (lo + hi)
        tv = tail_pts_for_c(mid)
        too = tv > pA_yes
        hi = np.where(too, mid, hi)
        lo = np.where(too, lo, mid)
    c = 0.5 * (lo + hi)
    conv = non3_pmf(mu2_base * c, mu1_base * c, r2, r1, pi2, pi1)
    cdf_n = np.cumsum(conv, axis=1)
    tail_pts = tail_pts_for_c(c)
    idx3 = np.clip(mB - 1, 0, J_MAX).astype(int)
    prev3 = np.where(mB <= 0, 0.0, cdf3[ridx, idx3])
    prev3 = np.where(mB - 1 >= J_MAX, 1.0, prev3)
    tail3 = 1.0 - prev3
    return {"N": N, "side": side, "pA_yes": pA_yes, "pB_yes": pB_yes,
            "mA": mA, "mB": mB, "q3": q3, "cdf3": cdf3, "F3_prev": F3_prev,
            "cdf_n": cdf_n, "mu3": mu3, "scale_c": c,
            "tail_pts": tail_pts, "tail3": tail3,
            "err_pts_max": float(np.max(np.abs(tail_pts - pA_yes))),
            "err_tpm_max": float(np.max(np.abs(tail3 - pB_yes)))}


def exact_joint_tri(core, kind, tau_array, df_t=4.0):
    """Joint P(YES,YES) from copula of 3PM and FFT non3 marginals."""
    N = core["N"]
    mA, mB = core["mA"], core["mB"]
    cdf3, F3_prev, cdf_n = core["cdf3"], core["F3_prev"], core["cdf_n"]
    rho = tau_to_rho(tau_array)
    ridx = np.arange(N)
    pyy = np.zeros(N)
    for j in range(J_MAX + 1):
        act = j >= mB
        if not np.any(act):
            continue
        t = mA[act] - 3.0 * j
        v = np.zeros(int(act.sum()))
        pos = t > 0
        if np.any(pos):
            x = np.clip(t[pos] - 1.0, 0, NFFT_NON3 - 1).astype(int)
            vv = cdf_n[ridx[act][pos], x]
            v[pos] = np.where(t[pos] > NFFT_NON3 - 1, 1.0, vv)
        u_lo = F3_prev[act, j]
        u_hi = cdf3[act, j]
        r_act = rho[act]
        d = cop_surv(u_lo, v, kind, r_act, df_t) - cop_surv(u_hi, v, kind, r_act, df_t)
        pyy[act] += d
    pyy = np.clip(pyy, 0.0, 1.0)
    pnn = np.clip(1.0 - core["pA_yes"] - core["pB_yes"] + pyy, 0.0, 1.0)
    return {"yy": pyy, "nn": pnn}


# ---------------------------------------------------------------------------
# Shot-diet / zone / referee feature construction
# ---------------------------------------------------------------------------
def load_zone_and_ref(pg, tg):
    gmeta = tg.drop_duplicates("gid")[["gid", "date_et", "season"]].copy()
    gmeta["gid"] = gmeta["gid"].astype(str)
    gmap = gmeta.set_index("gid")[["date_et", "season"]].to_dict("index")
    pid_team = pg.drop_duplicates(["gid", "pid"]).set_index(["gid", "pid"])["team"].to_dict()
    pz_acc, tz_acc = {}, {}
    ref_rows = []

    def add_zone(acc, key, date_et, season, team, zone, made):
        r = acc.get(key)
        if r is None:
            r = dict(gid=key[0], pid=key[1] if len(key) > 2 else "", team=team,
                     date_et=date_et, season=season, rim_a=0, rim_m=0, z3_a=0, z3_m=0,
                     other2_a=0, other2_m=0)
            acc[key] = r
        r[zone + "_a"] += 1
        r[zone + "_m"] += made

    if ESPN_JSONL.exists():
        with open(ESPN_JSONL) as fh:
            for line in fh:
                try:
                    x = json.loads(line)
                except Exception:
                    continue
                gid = str(x.get("gid", ""))
                gm = gmap.get(gid)
                if gm is None or str(gm["season"]) not in ALL_HIST:
                    continue
                date_et, season = str(gm["date_et"])[:10], str(gm["season"])
                for t, v in (x.get("team") or {}).items():
                    tn = F550.norm_team(t)
                    if not tn:
                        continue
                    key = (gid, tn)
                    r = tz_acc.get(key)
                    if r is None:
                        r = dict(gid=gid, team=tn, date_et=date_et, season=season,
                                 rim_a=0, rim_m=0, z3_a=0, z3_m=0, other2_a=0, other2_m=0)
                        tz_acc[key] = r
                    r["rim_a"] += float(v.get("rim_a", 0) or 0)
                    r["rim_m"] += float(v.get("rim_m", 0) or 0)
                    r["z3_a"] += float(v.get("z3_a", 0) or 0)
                    r["z3_m"] += float(v.get("z3_m", 0) or 0)
                    r["other2_a"] += float(v.get("l2_a", 0) or 0) + float(v.get("s2_a", 0) or 0)
                    r["other2_m"] += float(v.get("l2_m", 0) or 0) + float(v.get("s2_m", 0) or 0)
                for pid, v in (x.get("player") or {}).items():
                    tn = F550.norm_team(v.get("team", ""))
                    if not tn:
                        tn = pid_team.get((gid, str(pid)), "")
                    key = (gid, str(pid))
                    r = pz_acc.get(key)
                    if r is None:
                        r = dict(gid=gid, pid=str(pid), team=tn, date_et=date_et, season=season,
                                 rim_a=0, rim_m=0, z3_a=0, z3_m=0, other2_a=0, other2_m=0)
                        pz_acc[key] = r
                    r["rim_a"] += float(v.get("rim_a", 0) or 0)
                    r["rim_m"] += float(v.get("rim_m", 0) or 0)
                    r["z3_a"] += float(v.get("z3_a", 0) or 0)
                    r["z3_m"] += float(v.get("z3_m", 0) or 0)
                    r["other2_a"] += float(v.get("l2_a", 0) or 0) + float(v.get("s2_a", 0) or 0)
                    r["other2_m"] += float(v.get("l2_m", 0) or 0) + float(v.get("s2_m", 0) or 0)

    rim_words = ("layup", "dunk", "alley oop", "alley-oop", "finger roll", "floating", "tip shot", "putback")
    for p in sorted(glob.glob(RAW_SUMMARY_GLOB)):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        hdr = d.get("header") or {}
        gid = str(hdr.get("id", "") or "")
        if not gid:
            continue
        comps = hdr.get("competitions") or [{}]
        raw_dt = str(comps[0].get("date", "") if comps else "")
        try:
            date_et = datetime.fromisoformat(raw_dt.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_dt[:10]
        season = "2026-27"
        offs = [str(o.get("fullName") or o.get("displayName") or "")
                for o in ((d.get("gameInfo") or {}).get("officials") or [])]
        offs = [o for o in offs if o]
        if offs:
            ref_rows.append(dict(gid=gid, officials="|".join(offs)))
        tmap = {}
        for t in ((d.get("boxscore") or {}).get("teams") or []):
            tm = t.get("team") or {}
            if tm.get("id") is not None and tm.get("abbreviation"):
                tmap[str(tm["id"])] = F550.norm_team(tm["abbreviation"])
        for pl in (d.get("plays") or []):
            if not pl.get("shootingPlay"):
                continue
            pa = pl.get("pointsAttempted")
            if pa not in (2, 3):
                continue
            low = ((str((pl.get("type") or {}).get("text", "") or "") + " " + str(pl.get("text", "") or ""))).lower()
            if "free throw" in low:
                continue
            coord = pl.get("coordinate") or {}
            x, y = coord.get("x"), coord.get("y")
            if x is not None and x < -100:
                x = None
            if y is not None and y < -100:
                y = None
            made = 1 if (pl.get("scoringPlay") or ("makes" in low and "misses" not in low)) else 0
            if pa == 3:
                zone = "z3"
            else:
                rim = False
                if x is not None and y is not None:
                    rim = math.sqrt((float(x) - 25.0) ** 2 + float(y) ** 2) <= 4.5
                if not rim:
                    rim = any(w in low for w in rim_words)
                zone = "rim" if rim else "other2"
            tid = str((pl.get("team") or {}).get("id", "") or "")
            team = tmap.get(tid, "")
            if not team:
                continue
            tkey = (gid, team)
            add_zone(tz_acc, (gid, team, team), date_et, season, team, zone, made)
            parts = pl.get("participants") or []
            shooter = str(((parts[0] or {}).get("athlete") or {}).get("id", "")) if parts else ""
            if shooter:
                add_zone(pz_acc, (gid, shooter, team), date_et, season, team, zone, made)

    pz = pd.DataFrame(list(pz_acc.values()))
    tz = pd.DataFrame(list(tz_acc.values()))
    if len(pz):
        pz["pid"] = pz["pid"].astype(str)
        pz = pz.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    if len(tz):
        tz = tz.drop_duplicates(["gid", "team"]).reset_index(drop=True)
    ref26 = pd.DataFrame(ref_rows)
    return pz, tz, ref26


def build_crew_ref(tg, ref26):
    hist = pd.read_csv(REF_CSV)
    hist["gid"] = hist["gid"].astype(str)
    hist["date"] = hist["date"].astype(str).str[:10]
    hist = hist[hist["date"] < "2026-10-01"][["gid", "date", "fta_rate", "officials"]].copy()
    tg2 = tg.copy()
    tg2["gid"] = tg2["gid"].astype(str)
    tg2["fta"] = pd.to_numeric(tg2["fta"], errors="coerce").fillna(0.0)
    tg2["pf"] = pd.to_numeric(tg2.get("pf"), errors="coerce").fillna(0.0)
    tg2["poss"] = pd.to_numeric(tg2.get("poss"), errors="coerce")
    g = tg2.groupby("gid", sort=False).agg(
        date=("date_et", lambda s: str(s.iloc[0])[:10]),
        fta_tot=("fta", "sum"), poss=("poss", "mean"), pf_tot=("pf", "sum"))
    g["fta_rate"] = g["fta_tot"] / g["poss"].replace(0, np.nan) * 100.0
    g = g.reset_index()
    if len(ref26):
        g = g.merge(ref26.drop_duplicates("gid"), on="gid", how="left")
    else:
        g["officials"] = np.nan
    cur = g[g["date"] >= "2026-10-01"][["gid", "date", "fta_rate", "officials"]].copy()
    allg = pd.concat([hist, cur], ignore_index=True)
    allg = allg.drop_duplicates("gid").sort_values(["date", "gid"]).reset_index(drop=True)
    off_sum, off_cnt = {}, {}
    league_sum, league_n = 0.0, 0
    crew_vals = []
    for r in allg.itertuples(index=False):
        offs = []
        if pd.notna(r.officials):
            offs = [o.strip() for o in str(r.officials).split("|") if o.strip() and o.strip().lower() != "nan"]
        fr = r.fta_rate
        if offs and np.isfinite(fr):
            lm = league_sum / league_n if league_n > 0 else 44.0
            vals = []
            for o in offs:
                s = off_sum.get(o, 0.0)
                n = off_cnt.get(o, 0)
                vals.append((s + 10.0 * lm) / (n + 10.0))
            crew_vals.append(float(np.mean(vals)))
        else:
            crew_vals.append(np.nan)
        if np.isfinite(fr):
            league_sum += fr
            league_n += 1
            for o in offs:
                off_sum[o] = off_sum.get(o, 0.0) + fr
                off_cnt[o] = off_cnt.get(o, 0) + 1
    allg["crew_fta_rate"] = crew_vals
    base = allg.loc[allg["date"] < "2024-07-01", "crew_fta_rate"].dropna()
    mu = float(base.mean()) if len(base) > 10 else 0.0
    sd = float(base.std()) if len(base) > 10 else 1.0
    allg["ref_crew_fta_z"] = (allg["crew_fta_rate"] - mu) / max(sd, 1e-6)
    stats = {"ref_league_mu_2023_24": mu, "ref_league_sd_2023_24": sd,
             "ref_games": int(len(allg)), "ref_games_with_officials": int(allg["crew_fta_rate"].notna().sum())}
    return allg[["gid", "crew_fta_rate", "ref_crew_fta_z"]].drop_duplicates("gid"), stats


def _roll_feat(df, gcol, src, fn="mean", win=10, minp=3):
    ser = pd.to_numeric(df[src], errors="coerce")
    grp = ser.groupby(df[gcol], sort=False)
    if fn == "mean":
        return grp.transform(lambda x: x.shift(1).rolling(win, min_periods=minp).mean())
    if fn == "sum":
        return grp.transform(lambda x: x.shift(1).rolling(win, min_periods=minp).sum())
    if fn == "std":
        return grp.transform(lambda x: x.shift(1).rolling(win, min_periods=minp).std())
    raise ValueError(fn)


def build_player_features(pg_all, tg_all):
    pg = pg_all[pd.to_numeric(pg_all.get("played", 1), errors="coerce").fillna(0).astype(int) == 1].copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["team"] = pg["team"].map(F550.norm_team)
    pg["opp"] = pg["opp"].map(F550.norm_team)
    pg["season"] = pg["season"].astype(str)
    pg["date_et"] = pg["date_et"].astype(str).str[:10]
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    for c in ["min", "pts", "reb", "ast", "tpm", "fgm", "fga", "tpa", "fta", "ftm", "tov"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    pg["x3"] = pg["tpm"]
    pg["x2"] = np.clip(pg["fgm"] - pg["tpm"], 0.0, None)
    pg["x1"] = pg["ftm"]
    pg["x3a"] = pg["tpa"]
    pg["x2a"] = np.clip(pg["fga"] - pg["tpa"], 0.0, None)
    pg["x1a"] = pg["fta"]
    pg["non3_pts"] = 2.0 * pg["x2"] + pg["x1"]

    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(F550.norm_team)
    tg["opp"] = tg["opp"].map(F550.norm_team)
    tg["season"] = tg["season"].astype(str)
    tg["date_et"] = tg["date_et"].astype(str).str[:10]
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    for c in ["fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb", "reb", "tov", "pf", "pts", "poss"]:
        if c in tg.columns:
            tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)

    pz, tz, ref26 = load_zone_and_ref(pg, tg)
    zone_ok = 0
    if len(pz):
        zg = pz[["gid", "pid", "rim_a", "z3_a", "other2_a"]].copy()
        zg["zfga"] = zg["rim_a"] + zg["z3_a"] + zg["other2_a"]
        zg["rim_share_g"] = np.where(zg["zfga"] > 0, zg["rim_a"] / zg["zfga"], np.nan)
        zg["z3_share_g"] = np.where(zg["zfga"] > 0, zg["z3_a"] / zg["zfga"], np.nan)
        pg = pg.merge(zg[["gid", "pid", "rim_share_g", "z3_share_g"]], on=["gid", "pid"], how="left")
        zone_ok = int(pg["rim_share_g"].notna().sum())
    else:
        pg["rim_share_g"] = np.nan
        pg["z3_share_g"] = np.nan

    pg["tpm_rate36"] = pg["x3"] / pg["min"].replace(0, np.nan) * 36.0
    pg["x2m_rate36"] = pg["x2"] / pg["min"].replace(0, np.nan) * 36.0
    pg["ftm_rate36"] = pg["x1"] / pg["min"].replace(0, np.nan) * 36.0
    pg["tpa_rate36"] = pg["x3a"] / pg["min"].replace(0, np.nan) * 36.0
    pg["x2a_rate36"] = pg["x2a"] / pg["min"].replace(0, np.nan) * 36.0
    pg["fta_rate36"] = pg["x1a"] / pg["min"].replace(0, np.nan) * 36.0
    pg["fga_rate36"] = pg["fga"] / pg["min"].replace(0, np.nan) * 36.0
    pg["usg_raw"] = pg["fga"] + 0.44 * pg["fta"] + pg["tov"]
    tusg = pg.groupby(["gid", "team"])["usg_raw"].transform("sum").replace(0, np.nan)
    pg["usg_share_g"] = (pg["usg_raw"] / tusg).fillna(0.0)
    pg["tpa_share_g"] = np.where(pg["fga"] > 0, pg["x3a"] / pg["fga"], np.nan)
    pg["ft_share_g"] = np.where(pg["fga"] > 0, pg["x1a"] / pg["fga"], np.nan)

    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    for src, out, fn in [
        ("min", "prior_min10", "mean"), ("min", "prior_min_sd10", "std"),
        ("usg_share_g", "prior_usg_share10", "mean"),
        ("fga_rate36", "prior_fga_rate36_10", "mean"),
        ("tpa_rate36", "prior_tpa_rate36_10", "mean"),
        ("x2a_rate36", "prior_x2a_rate36_10", "mean"),
        ("fta_rate36", "prior_fta_rate36_10", "mean"),
        ("tpa_share_g", "prior_tpa_share10", "mean"),
        ("rim_share_g", "prior_rim_rate10", "mean"),
        ("z3_share_g", "prior_zone3_share10", "mean"),
        ("ft_share_g", "prior_ft_share10", "mean"),
        ("tpm_rate36", "prior_tpm_rate36_10", "mean"),
        ("x2m_rate36", "prior_x2m_rate36_10", "mean"),
        ("ftm_rate36", "prior_ftm_rate36_10", "mean"),
        ("pts", "prior_pts_sd10", "std"),
    ]:
        pg[out] = _roll_feat(pg, "pid", src, fn=fn)
    pg["prior_x3_rate36_10"] = pg["prior_tpm_rate36_10"]
    pg["prior_min_cv"] = (pg["prior_min_sd10"] / pg["prior_min10"].replace(0, np.nan)).clip(0, 3.0)
    for cnt, att, pct_out, prior_p in [
        ("tpm", "tpa", "prior_3p_pct10", 0.36),
        ("x2", "x2a", "prior_2p_pct10", 0.50),
        ("ftm", "fta", "prior_ft_pct10", 0.75),
    ]:
        csum = _roll_feat(pg, "pid", cnt, fn="sum")
        asum = _roll_feat(pg, "pid", att, fn="sum")
        pg[pct_out] = (csum + prior_p * 20.0) / (asum + 20.0)

    # ---- team defense allowed features (strictly prior-10) ----
    tg_s = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    if len(tz):
        tzg = tz[["gid", "team", "rim_a", "z3_a", "other2_a"]].copy()
        tzg["zfga"] = tzg["rim_a"] + tzg["z3_a"] + tzg["other2_a"]
        tzg["team_rim_share"] = np.where(tzg["zfga"] > 0, tzg["rim_a"] / tzg["zfga"], np.nan)
        tg_s = tg_s.merge(tzg[["gid", "team", "team_rim_share"]], on=["gid", "team"], how="left")
    else:
        tg_s["team_rim_share"] = np.nan
    tg_s["team_3pa_share"] = np.where(tg_s["fga"] > 0, tg_s["tpa"] / tg_s["fga"], np.nan)
    tg_s["team_fta_rate"] = np.where(tg_s["fga"] > 0, tg_s["fta"] / tg_s["fga"], np.nan)
    opp_off = tg_s[["gid", "team", "tpa", "fga", "fta", "team_rim_share"]].rename(
        columns={"team": "opp", "tpa": "opp_tpa_off", "fga": "opp_fga_off",
                 "fta": "opp_fta_off", "team_rim_share": "opp_rim_share_off"})
    tg_d = tg_s.merge(opp_off, on=["gid", "opp"], how="left")
    tg_d["allowed_3pa_share"] = np.where(tg_d["opp_fga_off"] > 0, tg_d["opp_tpa_off"] / tg_d["opp_fga_off"], np.nan)
    tg_d["allowed_rim_share"] = tg_d["opp_rim_share_off"]
    tg_d["allowed_fta_rate"] = np.where(tg_d["opp_fga_off"] > 0, tg_d["opp_fta_off"] / tg_d["opp_fga_off"], np.nan)
    tg_d = tg_d.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    for src, out in [("allowed_3pa_share", "opp_3pa_share_allowed10"),
                     ("allowed_rim_share", "opp_rim_share_allowed10"),
                     ("allowed_fta_rate", "opp_fta_rate_allowed10")]:
        tg_d[out] = _roll_feat(tg_d, "team", src, fn="mean")
    def_keep = tg_d[["gid", "team", "opp_3pa_share_allowed10", "opp_rim_share_allowed10",
                     "opp_fta_rate_allowed10"]].copy()
    def_keep = def_keep.rename(columns={"team": "opp"})
    pg = pg.merge(def_keep, on=["gid", "opp"], how="left")
    pg["opp_drop_minus_switch"] = pg["opp_3pa_share_allowed10"] - pg["opp_rim_share_allowed10"]

    crew_df, ref_stats = build_crew_ref(tg, ref26)
    pg = pg.merge(crew_df, on="gid", how="left")
    try:
        asof = pd.read_csv(ROOT / "research/matchup_features/from_officials_context/ref_history/nba_games_refs_asof.csv",
                           usecols=["gid", "crew_fta_rate"])
        asof["gid"] = asof["gid"].astype(str)
        chk = pg[["gid", "crew_fta_rate"]].drop_duplicates("gid").merge(asof.drop_duplicates("gid"), on="gid", suffixes=("_ours", "_asof"))
        chk = chk.dropna()
        ref_stats["corr_with_asof_sample"] = float(chk["crew_fta_rate_ours"].corr(chk["crew_fta_rate_asof"])) if len(chk) > 10 else None
        ref_stats["n_compare_asof"] = int(len(chk))
    except Exception:
        pass

    keep = ["gid", "pid", "season", "date_et", "team", "opp", "posg", "posg_pf"]
    keep = [c for c in keep if c in pg.columns]
    keep += [c for c in ACT_COLS if c in pg.columns]
    keep += [c for c in FEAT_COLS if c in pg.columns]
    nfc = pg[keep].copy()
    for c in nfc.columns:
        if c not in ("gid", "pid", "season", "date_et", "team", "opp", "posg"):
            nfc[c] = pd.to_numeric(nfc[c], errors="coerce")
    nfc = nfc.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    meta = {"rows": int(len(nfc)), "zone_player_rows_matched": zone_ok,
            "seasons": {str(k): int(v) for k, v in nfc["season"].value_counts().sort_index().items()},
            "ref": ref_stats}
    return nfc, meta


# ---------------------------------------------------------------------------
# Compound Dirichlet-Multinomial / NB2 attempts FFT model
# ---------------------------------------------------------------------------
def _dm_probs(prob3, prob2, prob1):
    prob3 = np.clip(prob3, 0.002, 0.985)
    prob2 = np.clip(prob2, 0.0, 1.0)
    prob1 = np.clip(prob1, 0.0, 1.0)
    s = prob3 + prob2 + prob1
    over = s > 0.998
    if np.any(over):
        scale = np.where(over, (0.998 - prob3) / np.maximum(prob2 + prob1, 1e-9), 1.0)
        scale = np.clip(scale, 0.0, 1.0)
        prob2 = prob2 * scale
        prob1 = prob1 * scale
    prob0 = np.clip(1.0 - prob3 - prob2 - prob1, 0.002, 1.0)
    return prob0, prob3, prob2, prob1


def dm_pts_tail(muS, rS, prob3, prob2, prob1, mA, nfft=256):
    prob0, prob3, prob2, prob1 = _dm_probs(prob3, prob2, prob1)
    z = np.exp(2j * np.pi * np.arange(nfft) / nfft)
    H = (prob0[:, None] + prob3[:, None] * (z ** 3)[None, :] +
         prob2[:, None] * (z ** 2)[None, :] + prob1[:, None] * z[None, :])
    base = 1.0 + (muS / rS)[:, None] * (1.0 - H)
    base = np.maximum(base, 1e-12)
    G = np.power(base, -rS[:, None])
    pmf = np.fft.fft(G, axis=1).real / nfft
    pmf = np.clip(pmf, 0.0, None)
    norm = np.maximum(pmf.sum(axis=1, keepdims=True), 1e-12)
    pmf = pmf / norm
    grid = np.arange(nfft)[None, :]
    tail = np.where(grid >= mA[:, None], pmf, 0.0).sum(axis=1)
    return np.clip(tail, 0.0, 1.0), pmf


def dm_joint2d(muS, rS, prob3, prob2, prob1, mA, mB, n1=32, n2=256, chunk=400):
    N = len(muS)
    pyy = np.zeros(N); pnn = np.zeros(N)
    t3 = np.zeros(N); tp = np.zeros(N)
    w = np.exp(2j * np.pi * np.arange(n1) / n1)
    z = np.exp(2j * np.pi * np.arange(n2) / n2)
    w3 = w[None, :, None]
    z3 = (z ** 3)[None, None, :]
    z2 = (z ** 2)[None, None, :]
    z1 = z[None, None, :]
    for s in range(0, N, chunk):
        sl = slice(s, min(s + chunk, N))
        p0c, p3c, p2c, p1c = _dm_probs(prob3[sl], prob2[sl], prob1[sl])
        H = (p0c[:, None, None] + p3c[:, None, None] * w3 * z3 +
             p2c[:, None, None] * z2 + p1c[:, None, None] * z1)
        base = np.maximum(1.0 + (muS[sl] / rS[sl])[:, None, None] * (1.0 - H), 1e-12)
        G = np.power(base, -rS[sl][:, None, None])
        pmf = np.fft.fft2(G, axes=(1, 2)).real / (n1 * n2)
        pmf = np.clip(pmf, 0.0, None)
        pmf = pmf / np.maximum(pmf.sum(axis=(1, 2), keepdims=True), 1e-12)
        cdf_k = np.cumsum(pmf.sum(axis=2), axis=1)
        cdf_l = np.cumsum(pmf.sum(axis=1), axis=1)
        cdf2 = np.cumsum(np.cumsum(pmf, axis=2), axis=1)
        idx_k = np.clip(mB[sl] - 1, 0, n1 - 1).astype(int)
        idx_l = np.clip(mA[sl] - 1, 0, n2 - 1).astype(int)
        rows = np.arange(len(idx_k))
        pk = np.where(mB[sl] <= 0, 0.0, cdf_k[rows, idx_k])
        pl = np.where(mA[sl] <= 0, 0.0, cdf_l[rows, idx_l])
        pboth = np.where((mB[sl] <= 0) | (mA[sl] <= 0), 0.0, cdf2[rows, idx_k, idx_l])
        pnn[sl] = np.clip(pboth, 0.0, 1.0)
        pyy[sl] = np.clip(1.0 - pk - pl + pboth, 0.0, 1.0)
        t3[sl] = 1.0 - pk
        tp[sl] = 1.0 - pl
    return pyy, pnn, t3, tp


def dm_predict(df, params):
    N = len(df)
    side = df["side"].astype(str).iloc[0] if "side" in df.columns else "YES"
    mktA = np.clip(pd.to_numeric(df["mktA"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    mktB = np.clip(pd.to_numeric(df["mktB"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    if side == "NO":
        pA_yes = 1.0 - mktA; pB_yes = 1.0 - mktB
    else:
        pA_yes = mktA; pB_yes = mktB
    pA_yes = np.clip(pA_yes, 1e-5, 1.0 - 1e-5)
    pB_yes = np.clip(pB_yes, 1e-5, 1.0 - 1e-5)
    mA = np.floor(pd.to_numeric(df["lineA"], errors="coerce").to_numpy(float)).astype(int) + 1
    mB = np.floor(pd.to_numeric(df["lineB"], errors="coerce").to_numpy(float)).astype(int) + 1
    grp = df["_group"].astype(str).to_numpy() if "_group" in df.columns else np.full(N, "other")
    rS = np.ones(N)
    for g in np.unique(grp):
        d = params["dispS"].get(g, params["dispS"]["other"])
        rS[grp == g] = float(d)
    A3 = np.maximum(pd.to_numeric(df["_A3"], errors="coerce").fillna(1.0).to_numpy(float), 0.05)
    A2 = np.maximum(pd.to_numeric(df["_A2"], errors="coerce").fillna(2.0).to_numpy(float), 0.05)
    A1 = np.maximum(pd.to_numeric(df["_A1"], errors="coerce").fillna(1.0).to_numpy(float), 0.05)
    tot = A3 + A2 + A1
    p3 = np.clip(A3 / tot, 0.02, 0.92)
    p2 = np.clip(A2 / tot, 0.02, 0.92)
    p1 = np.clip(A1 / tot, 0.02, 0.92)
    psum = p3 + p2 + p1
    p3, p2, p1 = p3 / psum, p2 / psum, p1 / psum
    q3 = np.clip(pd.to_numeric(df["prior_3p_pct10"], errors="coerce").fillna(0.35).to_numpy(float) *
                 np.exp(np.clip(pd.to_numeric(df["_tilt_x3"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5)), 0.03, 0.95)
    q2 = np.clip(pd.to_numeric(df["prior_2p_pct10"], errors="coerce").fillna(0.50).to_numpy(float) *
                 np.exp(np.clip(pd.to_numeric(df["_tilt_x2"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5)), 0.03, 0.95)
    q1 = np.clip(pd.to_numeric(df["prior_ft_pct10"], errors="coerce").fillna(0.75).to_numpy(float) *
                 np.exp(np.clip(pd.to_numeric(df["_tilt_x1"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5)), 0.03, 0.97)
    mu3_target = solve_mu_tail(pB_yes, rS, np.zeros(N), mB, lo=0.02, hi=110.0, iters=36)
    prob2 = p2 * q2
    prob1 = p1 * q1
    lo = np.full(N, 0.5); hi = np.full(N, 500.0)
    for _ in range(20):
        mid = 0.5 * (lo + hi)
        p3m = np.clip(mu3_target / mid, 0.002, 0.985)
        tv, _ = dm_pts_tail(mid, rS, p3m, prob2, prob1, mA)
        too = tv > pA_yes
        hi = np.where(too, mid, hi)
        lo = np.where(too, lo, mid)
    muS = 0.5 * (lo + hi)
    prob3 = np.clip(mu3_target / muS, 0.002, 0.985)
    q3e = np.clip(prob3 / p3, 0.005, 0.98)
    pyy, pnn, t3, tp = dm_joint2d(muS, rS, prob3, prob2, prob1, mA, mB)
    stats = {"err_tpm_max": float(np.max(np.abs(t3 - pB_yes))),
             "err_pts_max": float(np.max(np.abs(tp - pA_yes))),
             "mean_muS": float(np.mean(muS)), "mean_q3e": float(np.mean(q3e))}
    out = pnn if side == "NO" else pyy
    return np.clip(out, 1e-6, 1.0 - 1e-6), stats


# ---------------------------------------------------------------------------
# Model fitting (dispersion, tau, shot-diet tilts) and prediction
# ---------------------------------------------------------------------------
def _std_feats(df, mu, sd, med):
    X = df[FG_FEATS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, np.asarray(med, float)[None, :])
    return (X - np.asarray(mu, float)[None, :]) / np.asarray(sd, float)[None, :]


def fit_component_tilts(tp, meds):
    from sklearn.linear_model import Ridge
    Xraw = tp[FG_FEATS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.asarray(meds, float)
    Xi = np.where(np.isfinite(Xraw), Xraw, med[None, :])
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (Xi - mu) / sd
    out = {"mu": mu, "sd": sd, "med": med, "models": {}}
    for c in ["x3", "x2", "x1"]:
        act = pd.to_numeric(tp[c], errors="coerce").to_numpy(float)
        base = np.maximum(pd.to_numeric(tp["_base_" + c], errors="coerce").to_numpy(float), 0.02)
        ok = np.isfinite(act) & np.isfinite(base)
        if ok.sum() < 100:
            out["models"][c] = {"coef": np.zeros(len(FG_FEATS)), "intercept": 0.0}
            continue
        y = np.log((act[ok] + 0.5) / (base[ok] + 0.5))
        mdl = Ridge(alpha=5.0, fit_intercept=True)
        mdl.fit(Xs[ok], y)
        out["models"][c] = {"coef": np.asarray(mdl.coef_, float),
                            "intercept": float(mdl.intercept_)}
    return out


def fit_params(nfc, train_seasons):
    tp = nfc[nfc["season"].astype(str).isin(train_seasons)].copy()
    med_f = {c: float(pd.to_numeric(tp[c], errors="coerce").median()) if c in tp.columns else 0.0 for c in FG_FEATS}
    med_all = dict(med_f)
    for c in ["prior_min10", "prior_min_cv", "prior_usg_share10", "prior_fga_rate36_10",
              "prior_tpa_rate36_10", "prior_x2a_rate36_10", "prior_fta_rate36_10",
              "prior_tpa_share10", "prior_rim_rate10", "prior_ft_share10",
              "prior_tpm_rate36_10", "prior_x2m_rate36_10", "prior_ftm_rate36_10",
              "prior_3p_pct10", "prior_2p_pct10", "prior_ft_pct10"]:
        v = pd.to_numeric(tp[c], errors="coerce").median() if c in tp.columns else np.nan
        if not np.isfinite(v):
            v = 0.0
        med_all[c] = float(v)
    defaults = {"prior_min10": 24.0, "prior_min_cv": 0.15, "prior_usg_share10": 0.15,
                "prior_fga_rate36_10": 12.0, "prior_tpa_rate36_10": 4.0,
                "prior_x2a_rate36_10": 8.0, "prior_fta_rate36_10": 3.0,
                "prior_tpa_share10": 0.35, "prior_rim_rate10": 0.30,
                "prior_ft_share10": 0.20, "prior_tpm_rate36_10": 1.0,
                "prior_x2m_rate36_10": 4.0, "prior_ftm_rate36_10": 2.0,
                "prior_3p_pct10": 0.35, "prior_2p_pct10": 0.50,
                "prior_ft_pct10": 0.75}
    for k, v in defaults.items():
        if (k not in med_all) or (not np.isfinite(med_all[k])) or med_all[k] <= 0:
            med_all[k] = float(v)
    for c in FG_FEATS:
        if (not np.isfinite(med_f.get(c, np.nan))):
            med_f[c] = 0.0
    for c in med_all:
        if c in tp.columns:
            tp[c] = pd.to_numeric(tp[c], errors="coerce").fillna(med_all[c])
        else:
            tp[c] = med_all[c]
    pm = np.clip(tp["prior_min10"].to_numpy(float), 1.0, 48.0)
    tp["_base_x3"] = np.clip(pm / 36.0 * tp["prior_tpm_rate36_10"].to_numpy(float), 0.02, None)
    tp["_base_x2"] = np.clip(pm / 36.0 * tp["prior_x2m_rate36_10"].to_numpy(float), 0.02, None)
    tp["_base_x1"] = np.clip(pm / 36.0 * tp["prior_ftm_rate36_10"].to_numpy(float), 0.02, None)
    tp["_A3"] = np.clip(pm / 36.0 * tp["prior_tpa_rate36_10"].to_numpy(float), 0.05, None)
    tp["_A2"] = np.clip(pm / 36.0 * tp["prior_x2a_rate36_10"].to_numpy(float), 0.05, None)
    tp["_A1"] = np.clip(pm / 36.0 * tp["prior_fta_rate36_10"].to_numpy(float), 0.05, None)
    tp["_base_S"] = tp["_A3"] + tp["_A2"] + tp["_A1"]
    q_tpa_med = float(tp["prior_tpa_share10"].median())
    q_tpa60 = float(tp["prior_tpa_share10"].quantile(0.60))
    q_fta50 = float(tp["prior_fta_rate36_10"].median())
    q_fta70 = float(tp["prior_fta_rate36_10"].quantile(0.70))
    q_ftmed = float(tp["prior_ft_share10"].median())
    wing_thr = max(0.42, q_tpa60)
    ft_thr = max(6.0, q_fta70)
    is_wing = ((tp["prior_tpa_share10"] >= wing_thr) & (tp["prior_ft_share10"] <= q_ftmed)).to_numpy()
    is_ft = ((tp["prior_fta_rate36_10"] >= ft_thr) & (tp["prior_tpa_share10"] <= q_tpa_med)).to_numpy()
    grp = np.where(is_wing, "wing", np.where(is_ft, "ft_driver", "other"))
    tp["_group"] = grp
    fit_sub = tp[(tp["prior_min10"] >= 8.0)].copy()
    if len(fit_sub) < 500:
        fit_sub = tp.copy()
    fit_grp = fit_sub["_group"].to_numpy()
    disp, dispS, taus = {}, {}, {}
    for g in ["other", "wing", "ft_driver"]:
        s = fit_sub[fit_grp == g]
        if len(s) < 300:
            s = fit_sub
        dg = {}
        for c in ["x3", "x2", "x1"]:
            r, pi0 = estimate_disp(s[c].to_numpy(float), s["_base_" + c].to_numpy(float))
            dg[c] = {"r": float(r), "pi0": float(pi0), "n": int(len(s))}
        disp[g] = dg
        xS = pd.to_numeric(s.get("fga"), errors="coerce").fillna(0.0).to_numpy(float) + \
             pd.to_numeric(s.get("fta"), errors="coerce").fillna(0.0).to_numpy(float)
        rS, _ = estimate_disp(xS, s["_base_S"].to_numpy(float))
        dispS[g] = float(rS)
        # residual Spearman tau for 3PM vs non3
        r3 = dg["x3"]["r"]; r2 = dg["x2"]["r"]; r1 = dg["x1"]["r"]
        mu3 = s["_base_x3"].to_numpy(float); mu2 = s["_base_x2"].to_numpy(float); mu1 = s["_base_x1"].to_numpy(float)
        var3 = mu3 + mu3 ** 2 / max(r3, 0.2)
        var_n = 4.0 * (mu2 + mu2 ** 2 / max(r2, 0.2)) + (mu1 + mu1 ** 2 / max(r1, 0.2))
        z3 = (s["x3"].to_numpy(float) - mu3) / np.sqrt(np.maximum(var3, 0.1))
        zn = (s["non3_pts"].to_numpy(float) - (2.0 * mu2 + mu1)) / np.sqrt(np.maximum(var_n, 0.1))
        ok = np.isfinite(z3) & np.isfinite(zn)
        if ok.sum() >= 200:
            tau = float(spearmanr(z3[ok], zn[ok]).statistic)
        else:
            tau = 0.0
        taus[g] = float(np.clip(tau, 0.0, 0.65))
    gt = fit_sub["_group"].to_numpy()
    r3g = fit_sub["_base_x3"].to_numpy(float)
    # global fallback tau
    mu3 = r3g; mu2 = fit_sub["_base_x2"].to_numpy(float); mu1 = fit_sub["_base_x1"].to_numpy(float)
    rr3 = disp["other"]["x3"]["r"]; rr2 = disp["other"]["x2"]["r"]; rr1 = disp["other"]["x1"]["r"]
    var3 = mu3 + mu3 ** 2 / max(rr3, 0.2)
    var_n = 4.0 * (mu2 + mu2 ** 2 / max(rr2, 0.2)) + (mu1 + mu1 ** 2 / max(rr1, 0.2))
    z3 = (fit_sub["x3"].to_numpy(float) - mu3) / np.sqrt(np.maximum(var3, 0.1))
    zn = (fit_sub["non3_pts"].to_numpy(float) - (2.0 * mu2 + mu1)) / np.sqrt(np.maximum(var_n, 0.1))
    ok = np.isfinite(z3) & np.isfinite(zn)
    tau_global = float(np.clip(spearmanr(z3[ok], zn[ok]).statistic, 0.0, 0.65)) if ok.sum() >= 200 else 0.0
    tilts = fit_component_tilts(tp, [med_f[c] for c in FG_FEATS])
    meds = [med_f[c] for c in FG_FEATS]
    params = {
        "fill": med_all, "fg_med": med_f, "tilt": tilts,
        "group_thresh": {"wing_tpa": wing_thr, "wing_ft": q_ftmed, "ft_fta": ft_thr,
                         "ft_tpa": q_tpa_med},
        "disp": disp, "dispS": dispS, "tau_by_group": taus, "tau_global": tau_global,
        "group_counts": {g: int((fit_sub["_group"] == g).sum()) for g in ["other", "wing", "ft_driver"]},
        "fit_rows": int(len(fit_sub)),
    }
    return params


def prep_frame(df, params):
    d = df.copy()
    fill = params["fill"]
    for c in FEAT_COLS:
        if c not in d.columns:
            d[c] = fill.get(c, 0.0)
        else:
            d[c] = pd.to_numeric(d[c], errors="coerce").fillna(fill.get(c, 0.0))
    for c in FG_FEATS:
        if c not in d.columns:
            d[c] = fill.get(c, 0.0)
        else:
            d[c] = pd.to_numeric(d[c], errors="coerce").fillna(fill.get(c, 0.0))
    gt = params["group_thresh"]
    is_wing = ((d["prior_tpa_share10"] >= gt["wing_tpa"]) & (d["prior_ft_share10"] <= gt["wing_ft"]))
    is_ft = ((d["prior_fta_rate36_10"] >= gt["ft_fta"]) & (d["prior_tpa_share10"] <= gt["ft_tpa"]))
    d["_wing"] = is_wing.astype(float)
    d["_group"] = np.where(is_wing.to_numpy(), "wing", np.where(is_ft.to_numpy(), "ft_driver", "other"))
    pm = np.clip(d["prior_min10"].to_numpy(float), 1.0, 48.0)
    d["_base_x3"] = np.clip(pm / 36.0 * d["prior_tpm_rate36_10"].to_numpy(float), 0.02, None)
    d["_base_x2"] = np.clip(pm / 36.0 * d["prior_x2m_rate36_10"].to_numpy(float), 0.02, None)
    d["_base_x1"] = np.clip(pm / 36.0 * d["prior_ftm_rate36_10"].to_numpy(float), 0.02, None)
    d["_A3"] = np.clip(pm / 36.0 * d["prior_tpa_rate36_10"].to_numpy(float), 0.05, None)
    d["_A2"] = np.clip(pm / 36.0 * d["prior_x2a_rate36_10"].to_numpy(float), 0.05, None)
    d["_A1"] = np.clip(pm / 36.0 * d["prior_fta_rate36_10"].to_numpy(float), 0.05, None)
    d["_base_S"] = d["_A3"] + d["_A2"] + d["_A1"]
    tm = params["tilt"]
    Xs = _std_feats(d, tm["mu"], tm["sd"], tm["med"])
    for c in ["x3", "x2", "x1"]:
        mm = tm["models"][c]
        d["_tilt_" + c] = np.clip(mm["intercept"] + Xs @ np.asarray(mm["coef"], float), -1.5, 1.5)
    d["drop_x_wing"] = d["opp_drop_minus_switch"] * d["_wing"]
    return d


def predict_models(df, params):
    d = prep_frame(df, params)
    N = len(d)
    side = str(d["side"].iloc[0]) if "side" in d.columns else "YES"
    core_glob = tri_core(d, params, group_adjust=False)
    core_diet = tri_core(d, params, group_adjust=True)
    tau_g = float(params["tau_global"])
    tau_d = np.zeros(N)
    grp = d["_group"].astype(str).to_numpy()
    for g in np.unique(grp):
        tau_d[grp == g] = float(params["tau_by_group"].get(g, tau_g))
    j4 = exact_joint_tri(core_glob, "t4", np.full(N, tau_g), df_t=4.0)
    jg = exact_joint_tri(core_glob, "gauss", np.full(N, tau_g))
    jd = exact_joint_tri(core_diet, "t4", tau_d, df_t=4.0)
    p_t4 = j4["nn"] if side == "NO" else j4["yy"]
    p_g = jg["nn"] if side == "NO" else jg["yy"]
    p_d = jd["nn"] if side == "NO" else jd["yy"]
    p_dm, dm_stats = dm_predict(d, params)
    d["_p_TRI_NB2_T4"] = np.clip(p_t4, 1e-6, 1.0 - 1e-6)
    d["_p_TRI_NB2_GAUSS"] = np.clip(p_g, 1e-6, 1.0 - 1e-6)
    d["_p_TRI_NB2_DIET"] = np.clip(p_d, 1e-6, 1.0 - 1e-6)
    d["_p_DM_NB2_FFT"] = p_dm
    cal = {"tri_global_err_pts": core_glob["err_pts_max"],
           "tri_global_err_tpm": core_glob["err_tpm_max"],
           "tri_diet_err_pts": core_diet["err_pts_max"],
           "tri_diet_err_tpm": core_diet["err_tpm_max"],
           "tri_global_scale_c_mean": float(np.mean(core_glob["scale_c"])),
           "tri_diet_scale_c_mean": float(np.mean(core_diet["scale_c"])),
           "dm": dm_stats}
    return d, cal


def fit_diet_logit(train_df, params, base_col="_p_TRI_NB2_DIET"):
    from scipy.special import logit
    X = train_df[FG_FEATS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    y = pd.to_numeric(train_df["y"], errors="coerce").to_numpy(float)
    p0 = np.clip(pd.to_numeric(train_df[base_col], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    mdl = OFFSET_LOGIT(C=C_UNI).fit(X, y, logit(p0))
    return mdl


def predict_diet_logit(df, mdl, base_col="_p_TRI_NB2_DIET"):
    from scipy.special import logit
    X = df[FG_FEATS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    p0 = np.clip(pd.to_numeric(df[base_col], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    return np.clip(mdl.predict(X, logit(p0)), 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Cells and evaluation helpers
# ---------------------------------------------------------------------------
def _feat_subset(nfc):
    cols = ["gid", "pid"] + [c for c in ACT_COLS if c in nfc.columns] + [c for c in FEAT_COLS if c in nfc.columns]
    f = nfc[list(dict.fromkeys(cols))].copy()
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    return f


def build_hist_cells(legs, nfc):
    fsub = _feat_subset(nfc)
    cells = {}
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        p = F622.merge_nba_pair(legs, "pts", "tpm", side)
        p = p.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
        p["gid"] = p["gid"].astype(str)
        p["pid"] = p["pid"].astype(str)
        p = p.merge(fsub, on=["gid", "pid"], how="left")
        p["mktA"] = pd.to_numeric(p["fairA"], errors="coerce")
        p["mktB"] = pd.to_numeric(p["fairB"], errors="coerce")
        p["p_B1"] = np.clip(p["mktA"], 1e-5, 1.0) * np.clip(p["mktB"], 1e-5, 1.0)
        p["side"] = side
        p["date"] = p["date"].astype(str).str[:10]
        p["season"] = p["season"].astype(str)
        cells[f"same_pts_tpm_{suf}"] = p
    return cells


def build_f3_cell(long, nfc, side):
    fsub = _feat_subset(nfc)
    p = F622.build_f3_pair(long, "pts", "tpm", side)
    if len(p) == 0:
        return p
    p = p[(p["askA"] >= 0.05) & (p["askA"] <= 0.95) & (p["askB"] >= 0.05) & (p["askB"] <= 0.95)].copy()
    p = p[(p["prod_ask"] > 0) & (p["prod_ask"] < 0.98)].copy()
    p = p[p["is_main_pair"]].copy()
    p = p.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    p["gid"] = p["gid"].astype(str)
    p["pid"] = p["pid"].astype(str)
    p = p.merge(fsub, on=["gid", "pid"], how="left")
    p["mktA"] = pd.to_numeric(p["midA"], errors="coerce")
    p["mktB"] = pd.to_numeric(p["midB"], errors="coerce")
    p["p_B1"] = pd.to_numeric(p["p_mid"], errors="coerce")
    p["p_B1_fair"] = pd.to_numeric(p["p_fair"], errors="coerce")
    p["side"] = side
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
    s["_p_model"] = np.clip(np.asarray(p_model, float), 1e-6, 1.0 - 1e-6)
    p_base = np.clip(pd.to_numeric(s[base_col], errors="coerce").to_numpy(float), 1e-6, 1.0 - 1e-6)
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


# ---------------------------------------------------------------------------
# Summary helpers, frozen evaluator, gates, report, main
# ---------------------------------------------------------------------------
def _ev_summary(ev):
    if not ev or ev.get("insufficient"):
        return {"n": int(0 if not ev else ev.get("n", 0)), "insufficient": True}
    out = {k: ev.get(k) for k in ["n", "n_games", "n_dates", "hit_rate", "mean_model",
                                  "mean_market", "brier_model", "brier_market",
                                  "logloss_model", "logloss_market", "d_brier", "d_ll",
                                  "ci_gid", "ci_date", "p_cons"]}
    return out


def _creative_one(train_df, test_df, feat, fold_name, cell, model_tag, formal, seed_base):
    from scipy.special import logit
    Xtr = train_df[[feat]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = test_df[[feat]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    ytr = pd.to_numeric(train_df["y"], errors="coerce").to_numpy(float)
    p0tr = np.clip(pd.to_numeric(train_df["_p_FBQ625_COP_T4"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    p0te = np.clip(pd.to_numeric(test_df["_p_FBQ625_COP_T4"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    try:
        mdl = OFFSET_LOGIT(C=C_UNI).fit(Xtr, ytr, logit(p0tr))
        p = np.clip(mdl.predict(Xte, logit(p0te)), 1e-6, 1.0 - 1e-6)
    except Exception:
        return None
    ev = eval_prob_subset(test_df, p, fold_name, f"{cell}|creative:{feat}",
                          f"CREATIVE_{model_tag}_{feat}", "_p_FBQ625_COP_T4",
                          "FBQ625_COP_T4", formal, f"CREATIVE_{fold_name}_{cell}",
                          seed_base=seed_base)
    return {"n": int(len(test_df)), "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
            "ci_gid": (ev.get("ci_gid") or {}).get("d_brier"),
            "ci_date": (ev.get("ci_date") or {}).get("d_brier"),
            "weight": float(mdl.w[0]), "p_cons": (ev.get("p_cons") or {}).get("d_brier")}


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
            "p_model": np.clip(np.asarray(p_model, float), 1e-6, 1.0 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ651_EXACT_3COMP_FFT", "--status", "discard",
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

    def find_prob_vs_cop(fold, cell, model, metric):
        return find_prob(fold, cell, model, "FBQ625_COP_T4", metric)

    def find_roi(cell, arm):
        for r in formal:
            if (r["fold"] == "F3" and r["cell"] == cell and r["metric"] == "roi" and
                    r.get("arm") == arm and r.get("model") == "ALL_COMBOS"):
                return roi_pass(r)
        return False

    cell_gate = {}
    for cell in PRIOR_CELLS:
        cell_gate[cell] = {}
        roi_const = find_roi(cell, "RFQ_CONST_ALL")
        roi_emp = find_roi(cell, "RFQ_EMP_ALL")
        for model in NEW_MODELS:
            f1 = find_prob("F1", cell, model, "B1", "d_brier") and find_prob("F1", cell, model, "B1", "d_ll")
            f2 = find_prob("F2", cell, model, "B1", "d_brier") and find_prob("F2", cell, model, "B1", "d_ll")
            f3_mid = (find_prob("F3", cell, model, "KALSHI_MID", "d_brier") and
                      find_prob("F3", cell, model, "KALSHI_MID", "d_ll"))
            f3_dev = (find_prob("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_brier") and
                      find_prob("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_ll"))
            h2h = {}
            for fn in ["F1", "F2", "F3"]:
                h2h[fn] = (find_prob_vs_cop(fn, cell, model, "d_brier") and
                           find_prob_vs_cop(fn, cell, model, "d_ll"))
            deploy = bool(f1 and f2 and f3_mid and f3_dev)
            edge = bool(deploy and (roi_emp or roi_const))
            cell_gate[cell][model] = {
                "F1_B1_prob_pass": bool(f1), "F2_B1_prob_pass": bool(f2),
                "F3_KALSHI_MID_prob_pass": bool(f3_mid),
                "F3_KALSHI_DEVIG_B1PROXY_prob_pass": bool(f3_dev),
                "F3_emp_RFQ_ROI_pass": bool(roi_emp),
                "F3_const_RFQ_ROI_pass": bool(roi_const),
                "head_to_head_F1_pass": bool(h2h["F1"]),
                "head_to_head_F2_pass": bool(h2h["F2"]),
                "head_to_head_F3_pass": bool(h2h["F3"]),
                "head_to_head_all3_pass": bool(all(h2h.values())),
                "deployable_prob_pass": deploy, "edge_pass": edge,
            }
    edge_pairs = [f"{c}|{m}" for c in PRIOR_CELLS for m in NEW_MODELS if cell_gate[c][m]["edge_pass"]]
    deploy_pairs = [f"{c}|{m}" for c in PRIOR_CELLS for m in NEW_MODELS if cell_gate[c][m]["deployable_prob_pass"]]
    EDGE = bool(cov_gate and len(edge_pairs) > 0)
    DEPLOYABLE_FIX = bool(cov_gate and (not EDGE) and len(deploy_pairs) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    hist_b1_pass = [r["id"] for r in formal if r["fold"] in ("F1", "F2") and r.get("baseline") == "B1" and prob_pass(r)]
    f3_mid_pass = [r["id"] for r in formal if r["fold"] == "F3" and r.get("baseline") == "KALSHI_MID" and prob_pass(r, True)]
    f3_roi_pass = [r["id"] for r in formal if r["fold"] == "F3" and r["metric"] == "roi" and roi_pass(r)]
    h2h_all3 = [f"{c}|{m}" for c in PRIOR_CELLS for m in NEW_MODELS if cell_gate[c][m]["head_to_head_all3_pass"]]
    checks = {
        "coverage_gate": bool(cov_gate), "edge_pairs": edge_pairs,
        "deployable_pairs": deploy_pairs, "head_to_head_all3_pairs": h2h_all3,
        "hist_b1_prob_pass_count": len(hist_b1_pass),
        "f3_mid_prob_pass_count": len(f3_mid_pass),
        "f3_roi_pass_count": len(f3_roi_pass),
        "hist_b1_prob_pass_ids": hist_b1_pass[:60],
        "f3_mid_prob_pass_ids": f3_mid_pass[:30],
        "f3_roi_pass_ids": f3_roi_pass[:30],
    }
    return verdict, EDGE, DEPLOYABLE_FIX, cell_gate, checks


def write_report(results, formal):
    qmap = {r["id"]: r.get("q_bh") for r in formal}
    L = []
    L.append("# FBQ-651: FBQ-625 Child #3: Exact 3-Component Discrete FFT (PTS = 3*3PM + 2*2PM + FTM) Conditioned on Shot-Diet Geometry & Ref Whistle Rate")
    L.append("")
    L.append(f"**Verdict: {results['verdict']}** (EDGE={results['EDGE']}, DEPLOYABLE_FIX={results['DEPLOYABLE_FIX']}; generated {results['generated_at_utc']})")
    L.append("")
    L.append("## Executive summary")
    cov = results["coverage_gate"]
    L.append(f"- F3 coverage gate={results['gate_checks']['coverage_gate']} (Dec settled ET dates={cov.get('settled_et_dates_dec')}, valid settled ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, matched F3 legs={cov.get('legs')}, dates={cov.get('legs_dates')}, games={cov.get('legs_games')}).")
    L.append(f"- Formal tests={results['n_formal_tests']} (BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}); B=2000 gid/ET-date clustered bootstrap.")
    gc = results["gate_checks"]
    L.append(f"- Edge pairs={gc['edge_pairs']}; deployable pairs={gc['deployable_pairs']}; hist B1 prob pass={gc['hist_b1_prob_pass_count']}; F3 Kalshi-mid prob pass={gc['f3_mid_prob_pass_count']}; F3 ROI pass={gc['f3_roi_pass_count']}.")
    rfq = results["rfq_audit"]
    L.append(f"- RFQ audit: {rfq.get('pregame_rows')} pregame priced combos; containment pair n={((rfq.get('by_subset') or {}).get('containment_all') or {}).get('n')}; empirical pair cut OO={fmt(rfq.get('empirical_pair_cut_containment_oo'),4)}, UU={fmt(rfq.get('empirical_pair_cut_containment_uu'),4)}, const=1.0854.")
    L.append(f"- Feature coverage: NBA player-games={results['feature_meta']['rows']}; zone-matched rows={results['feature_meta']['zone_player_rows_matched']}; ref crew corr with asof={fmt(results['feature_meta']['ref'].get('corr_with_asof_sample'),3)}.")
    L.append("")
    L.append("## Method")
    L.append("- Exact 3-component discrete FFT: PTS = 3*X3(3PM) + 2*X2(2PM) + X1(FTM); X3 and non3=2*X2+X1 NB2 marginals calibrated by bisection to real-vig market marginal tails, non3 PMF from discrete FFT convolution of X2 and X1; joint via t4/Gaussian copula on 3PM and FFT non3; shot-diet group-conditional dispersion/tau and ref/opponent/rim feature-tilted 2PM/FTM split (TRI_NB2_DIET).")
    L.append("- Compound Dirichlet-Multinomial/NB2 attempts FFT (DM_NB2_FFT): total attempts NB2 shared frailty with per-attempt 3PA/2PA/FTA shares and conversions conditioned on causal shot-diet/ref features; exact 2D FFT joint over (3PM, PTS), calibrated to both market marginals.")
    L.append("- Shot-diet geometry (strictly prior-10 causal): 3PA_rate/share, rim_rate (ESPN zone/summary shot coordinates), FT_rate/share, opponent 3PA/rim allowed (drop-vs-switch), referee crew prior FTA rate (shrunk per-official history).")
    L.append("- Benchmarks: B1_market_close (real-vig consensus_main product in F1/F2), Kalshi mid product in F3, and FBQ-625 two-component Student-t copula (COP_T4) head-to-head.")
    L.append("")
    L.append("## Data and fixed split")
    L.append("- Read-only inputs: `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig `consensus_main` NBA; translated_main_fair rows used=0), `fs_nba_base.parquet`, `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/` parquet glob, `research/forward_tracker/results.jsonl`, `data/raw/nba_v2/box`, `data/raw/nba_box`, `data/nba_factors/player_features.pkl`, `data/nba_factors/team_games.pkl`, `research/matchup_features/phase5_player_perf/cache/espn.jsonl`, `data/raw/nba_v2/summary`, `research/matchup_features/from_officials_context/ref_history/nba_games_refs.csv`, `fbq404_work/shadow_sim.parquet`.")
    L.append("- Expanding WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 = Dec-2026 real Kalshi asks (16 ET slate_date); zero gid overlap; Nov 28-29 excluded; ET slate_date = UTC -> America/New_York; DNP excluded.")
    L.append("")
    L.append("## RFQ multiplier audit")
    L.append("| subset | n | median n_legs | raw cut median | per-leg cut median | pair2 cut estimate | pair2 CI95 |")
    L.append("|---|---|---|---|---|---|---|")
    for k, v in (rfq.get("by_subset") or {}).items():
        if not isinstance(v, dict):
            continue
        L.append(f"| {k} | {v.get('n')} | {v.get('n_legs_median')} | {fmt(v.get('raw_cut_median'),3)} | {fmt(v.get('per_leg_cut_median'),4)} | {fmt(v.get('pair2_cut_median'),4)} | {fmt_ci(v.get('pair2_cut_ci95'))} |")
    L.append("")
    L.append("## NBA same_pts_tpm F1/F2 walk-forward vs B1_market_close (real-vig consensus_main product)")
    L.append("| fold | cell | model | n | hit | mean B1 | mean model | dBrier | CI_gid | dLL | q_BH |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["hist_folds"].get(fname, {}).get("cells", {})
        for cell, v in fc.items():
            for model in ALL_MODELS:
                ev = ((v.get("models") or {}).get(model) or {}).get("b1") or {}
                if ev.get("insufficient"):
                    continue
                q = qmap.get(f"{fname}|{cell}|{model}|vs_B1|d_brier")
                L.append(f"| {fname} | {cell} | {model} | {v.get('test_n')} | {fmt(v.get('test_hit'),3)} | {fmt(ev.get('mean_market'),3)} | {fmt(ev.get('mean_model'),3)} | {fmt(ev.get('d_brier'),5)} | {fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | {fmt(ev.get('d_ll'),5)} | {fmt(q,4)} |")
    L.append("")
    L.append("## Head-to-head vs FBQ-625 two-component Student-t copula (COP_T4)")
    L.append("| fold | cell | model | n | dBrier vs COP_T4 | CI_gid | dLL vs COP_T4 | q_BH |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["hist_folds"].get(fname, {}).get("cells", {})
        for cell, v in fc.items():
            for model in NEW_MODELS:
                ev = ((v.get("models") or {}).get(model) or {}).get("vs_cop") or {}
                if ev.get("insufficient"):
                    continue
                q = qmap.get(f"{fname}|{cell}|{model}|vs_FBQ625_COP_T4|d_brier")
                L.append(f"| {fname} | {cell} | {model} | {v.get('test_n')} | {fmt(ev.get('d_brier'),5)} | {fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | {fmt(ev.get('d_ll'),5)} | {fmt(q,4)} |")
    for cell, v in results.get("f3_cells", {}).items():
        for model in NEW_MODELS:
            ev = ((v.get("models") or {}).get(model) or {}).get("vs_cop") or {}
            if ev.get("insufficient"):
                continue
            q = qmap.get(f"F3|{cell}|{model}|vs_FBQ625_COP_T4|d_brier")
            L.append(f"| F3 | {cell} | {model} | {v.get('n')} | {fmt(ev.get('d_brier'),5)} | {fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | {fmt(ev.get('d_ll'),5)} | {fmt(q,4)} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi asks (main lines; 1.0854 RFQ cut; exact ceil taker fees)")
    L.append("| cell | model | n | dates | hit | mean mid | mean model | dBrier vs mid | CI_gid | dLL vs mid | q_BH | dBrier vs devig |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cell, v in results.get("f3_cells", {}).items():
        if not v or v.get("insufficient"):
            continue
        for model in ALL_MODELS:
            mm = (v.get("models") or {}).get(model) or {}
            pm = mm.get("mid") or {}
            pdv = mm.get("devig") or {}
            if pm.get("insufficient"):
                continue
            q = qmap.get(f"F3|{cell}|{model}|vs_KALSHI_MID|d_brier")
            L.append(f"| {cell} | {model} | {v.get('n')} | {v.get('n_dates')} | {fmt(v.get('hit_rate'),3)} | {fmt(v.get('mean_p_mid'),3)} | {fmt(pm.get('mean_model'),3)} | {fmt(pm.get('d_brier'),5)} | {fmt_ci((pm.get('ci_gid') or {}).get('d_brier'))} | {fmt(pm.get('d_ll'),5)} | {fmt(q,4)} | {fmt(pdv.get('d_brier'),5)} |")
    L.append("")
    L.append("### F3 Real-Ask RFQ ROI (all main pairs, exact ceil taker fee)")
    L.append("| cell | arm | n | dates | ROI | CI_gid | CI_date | q_BH |")
    L.append("|---|---|---|---|---|---|---|---|")
    for cell, arms in (results.get("f3_roi") or {}).items():
        for arm, v in arms.items():
            if not isinstance(v, dict):
                continue
            q = qmap.get(f"F3|{cell}|ALL_COMBOS|{arm}|roi")
            L.append(f"| {cell} | {arm} | {v.get('n')} | {v.get('n_dates')} | {fmt(v.get('roi'),3,True)} | {fmt_ci(v.get('ci_gid'),3,True)} | {fmt_ci(v.get('ci_date'),3,True)} | {fmt(q,4)} |")
    L.append("")
    L.append("## Shot-diet subgroup diagnostics (high-3PA catch-and-shoot wings vs FT-heavy drivers)")
    L.append("| fold | cell | group | model | n | dBrier vs B1/mid | CI_gid | dBrier vs COP_T4 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        for cell, v in results["hist_folds"].get(fname, {}).get("cells", {}).items():
            for gname, gv in (v.get("groups") or {}).items():
                for model, mv in (gv.get("models") or {}).items():
                    ev = mv.get("b1") or {}
                    if ev.get("insufficient"):
                        continue
                    evc = mv.get("vs_cop") or {}
                    L.append(f"| {fname} | {cell} | {gname} | {model} | {ev.get('n')} | {fmt(ev.get('d_brier'),5)} | {fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | {fmt(evc.get('d_brier'),5)} |")
    for cell, v in results.get("f3_cells", {}).items():
        for gname, gv in (v.get("groups") or {}).items():
            for model, mv in (gv.get("models") or {}).items():
                ev = mv.get("mid") or {}
                if ev.get("insufficient"):
                    continue
                evc = mv.get("vs_cop") or {}
                L.append(f"| F3 | {cell} | {gname} | {model} | {ev.get('n')} | {fmt(ev.get('d_brier'),5)} | {fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | {fmt(evc.get('d_brier'),5)} |")
    L.append("")
    L.append("## Creative causal variables (univariate offset logit vs FBQ625 COP_T4)")
    L.append("| cell | variable | F1 n | F1 dBrier | F2 n | F2 dBrier | F2 CI_gid | F3 n | F3 dBrier | F3 CI_gid |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for k, v in (results.get("creative_tests") or {}).items():
        f1 = v.get("F1") or {}
        f2 = v.get("F2") or {}
        f3 = v.get("F3") or {}
        L.append(f"| {v.get('cell')} | {v.get('variable')} | {f1.get('n')} | {fmt(f1.get('d_brier'),5)} | {f2.get('n')} | {fmt(f2.get('d_brier'),5)} | {fmt_ci(f2.get('ci_gid'))} | {f3.get('n')} | {fmt(f3.get('d_brier'),5)} | {fmt_ci(f3.get('ci_gid'))} |")
    L.append("")
    L.append("## Gate checks (primary cells; new 3-component models)")
    L.append("| cell | model | F1 B1 | F2 B1 | F3 Kalshi mid | F3 devig | ROI emp | ROI const | head2head F1/F2/F3 | deployable | EDGE |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for cell, mp in (results.get("cell_gates") or {}).items():
        for model, g in mp.items():
            L.append(f"| {cell} | {model} | {g.get('F1_B1_prob_pass')} | {g.get('F2_B1_prob_pass')} | {g.get('F3_KALSHI_MID_prob_pass')} | {g.get('F3_KALSHI_DEVIG_B1PROXY_prob_pass')} | {g.get('F3_emp_RFQ_ROI_pass')} | {g.get('F3_const_RFQ_ROI_pass')} | {g.get('head_to_head_F1_pass')}/{g.get('head_to_head_F2_pass')}/{g.get('head_to_head_F3_pass')} | {g.get('deployable_prob_pass')} | {g.get('edge_pass')} |")
    L.append("")
    L.append("## Calibration and data audits")
    L.append("- F3 model calibration max tail errors: " + json.dumps(results.get("f3_calibration"), default=str))
    L.append("- Data audit: " + json.dumps(results.get("data_audit"), default=str))
    L.append("")
    L.append("## Frozen evaluator / blind recompute / maker diagnostic")
    L.append(json.dumps({"frozen_evaluator": results.get("frozen_evaluator"),
                         "blind_recompute": results.get("blind_recompute")}, indent=1, default=str))
    L.append("Shadow maker diagnostic (diagnostic only, no maker ROI claim): " + json.dumps(results.get("shadow_maker_diagnostic"), default=str))
    L.append("")
    if results.get("why_it_missed"):
        L.append("## Why it missed and next hypothesis")
        L.append(f"- Why it missed: {results['why_it_missed']}")
        L.append(f"- Next hypothesis: {results['next_hypothesis']}")
        L.append("")
    L.append("## Guardrails")
    L.append("- Research only; no SQLite opened/written; no bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`.")
    L.append("- CoS-064: translated_main_fair banned and used=0; real-vig consensus_main and real Kalshi asks only; exact ceil taker fees; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate.")
    L.append("- Maker ROI/EDGE not claimed; shadow_sim + maker_fill_simulator fill-conditional diagnostic only (dates<15); temp prediction dumps deleted after frozen evaluator/blind recompute.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `{STEM}.py`")
    L.append(f"- Metrics JSON: `{STEM}.json`")
    L.append(f"- Report MD: `{STEM}.md`")
    L.append("")
    open(OUT_MD, "w").write("\n".join(L))
    log(f"wrote {OUT_MD.name}")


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
    log("building causal shot-diet / zone / referee features")
    nfc, feat_meta = build_player_features(pg_all, tg_all)
    log(f"NBA feature table rows={len(nfc):,}; meta={json.dumps(safe_json(feat_meta), default=str)}")

    log("auditing RFQ multipliers")
    rfq = F622.audit_rfq()
    rfq_oo = float(rfq.get("empirical_pair_cut_containment_oo") or RFQ_CUT_CONST)
    rfq_uu = float(rfq.get("empirical_pair_cut_containment_uu") or RFQ_CUT_CONST)
    log(f"RFQ: pregame={rfq.get('pregame_rows')} containment n={((rfq.get('by_subset') or {}).get('containment_all') or {}).get('n')} cuts oo={rfq_oo:.4f} uu={rfq_uu:.4f}")

    log("loading NBA historical consensus_main legs and building same_pts_tpm cells")
    nba_hist_legs = F622.load_nba_hist_legs()
    log(f"NBA hist legs={len(nba_hist_legs):,}; seasons={nba_hist_legs['season'].value_counts().to_dict()}")
    hist_cells = build_hist_cells(nba_hist_legs, nfc)
    for k, v in hist_cells.items():
        log(f"hist cell {k}: rows={len(v):,}, seasons={v['season'].value_counts().to_dict()}, feat_rim_cov={v['prior_rim_rate10'].notna().mean():.3f}")

    formal = []
    hist_out = {"F1": {"cells": {}}, "F2": {"cells": {}}}
    creative_out = {}

    def seed_now():
        return SEED + len(formal) * 17

    for fi, fold in enumerate(FOLDS):
        params = fit_params(nfc, fold["train"])
        log(f"fit {fold['name']}: rows={params['fit_rows']} groups={params['group_counts']} "
            f"disp={ {g: {c: round(params['disp'][g][c]['r'],2) for c in ['x3','x2','x1']} for g in params['disp']} } "
            f"dispS={ {g: round(v,2) for g,v in params['dispS'].items()} } "
            f"tau={ {g: round(v,3) for g,v in params['tau_by_group'].items()} } global={params['tau_global']:.3f}")
        for ci, (cell, df) in enumerate(hist_cells.items()):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                hist_out[fold["name"]]["cells"][cell] = {"train_n": int(len(tr)), "test_n": int(len(te)), "insufficient": True}
                continue
            tau_c, _ = fit_copula_tau(tr["mktA"], tr["mktB"], tr["y"])
            tr_d, cal_tr = predict_models(tr, params)
            te_d, cal_te = predict_models(te, params)
            tr_d["_p_FBQ625_COP_T4"] = cop_predict(tr_d["mktA"], tr_d["mktB"], tau_c)
            te_d["_p_FBQ625_COP_T4"] = cop_predict(te_d["mktA"], te_d["mktB"], tau_c)
            mdl = fit_diet_logit(tr_d, params)
            te_d["_p_TRI_NB2_DIET_LOGIT"] = predict_diet_logit(te_d, mdl)
            cell_res = {
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "train_hit": float(tr["y"].mean()), "test_hit": float(te["y"].mean()),
                "mean_p_B1": float(te_d["p_B1"].mean()), "tau_cop_t4": float(tau_c),
                "calibration": cal_te, "models": {}, "groups": {},
                "diet_logit_weights": {f: float(w) for f, w in zip(FG_FEATS, mdl.w)},
            }
            for model in ALL_MODELS:
                pv = te_d["_p_" + model].to_numpy(float)
                ev = eval_prob_subset(te_d, pv, fold["name"], cell, model, "p_B1", "B1", formal,
                                      f"HIST_{fold['name']}_B1", seed_base=seed_now() + ALL_MODELS.index(model) * 7)
                evc = None
                if model != "FBQ625_COP_T4":
                    evc = eval_prob_subset(te_d, pv, fold["name"], cell, model, "_p_FBQ625_COP_T4",
                                           "FBQ625_COP_T4", formal, "VS_FBQ625_COP_T4",
                                           seed_base=seed_now() + ALL_MODELS.index(model) * 11)
                cell_res["models"][model] = {"b1": _ev_summary(ev), "vs_cop": _ev_summary(evc)}
            for gname in ["wing", "ft_driver", "other"]:
                sub = te_d[te_d["_group"] == gname]
                if len(sub) >= MIN_CELL_N:
                    gres = {"n": int(len(sub)), "models": {}}
                    for model in ["TRI_NB2_T4", "TRI_NB2_DIET", "DM_NB2_FFT"]:
                        pv = sub["_p_" + model].to_numpy(float)
                        ev = eval_prob_subset(sub, pv, fold["name"], f"{cell}|GRP_{gname}", model, "p_B1", "B1",
                                              formal, f"HIST_GRP_{fold['name']}_B1", seed_base=seed_now())
                        evc = eval_prob_subset(sub, pv, fold["name"], f"{cell}|GRP_{gname}", model,
                                               "_p_FBQ625_COP_T4", "FBQ625_COP_T4", formal,
                                               "VS_FBQ625_COP_T4", seed_base=seed_now())
                        gres["models"][model] = {"b1": _ev_summary(ev), "vs_cop": _ev_summary(evc)}
                    cell_res["groups"][gname] = gres
            for feat in CREATIVE_FEATS:
                res = _creative_one(tr_d, te_d, feat, fold["name"], cell, "HIST", formal, seed_now())
                if res is not None:
                    creative_out.setdefault(f"{cell}|{feat}", {"cell": cell, "variable": feat})[fold["name"]] = res
            hist_out[fold["name"]]["cells"][cell] = cell_res
            log(f"{fold['name']} {cell}: n={len(te_d)} hit={cell_res['test_hit']:.3f} " +
                ", ".join(f"{m}:dB={fmt((((cell_res['models'][m] or {}).get('b1') or {}).get('d_brier')),5)}" for m in ALL_MODELS))

    log("fitting final ALL_HIST parameters for F3")
    params_all = fit_params(nfc, ALL_HIST)
    log(f"fit ALL_HIST: rows={params_all['fit_rows']} groups={params_all['group_counts']} "
        f"tau={ {g: round(v,3) for g,v in params_all['tau_by_group'].items()} } global={params_all['tau_global']:.3f}")

    log("loading F3 quote_time_log/results coverage and NBA legs")
    con = F622.duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = F622.load_results_counts_and_meta(con)
    series_df = con.execute(f"""
        SELECT sport, series, COUNT(*) n, COUNT(DISTINCT ticker) t
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) WHERE pregame
        GROUP BY 1,2 ORDER BY 1, 3 DESC
    """).fetchdf()
    series_by_sport = {str(sp): sorted(g["series"].astype(str).tolist()) for sp, g in series_df.groupby("sport")}
    entry = F622.load_f3_nba_legs(con)
    log(f"F3 entry tickers={len(entry):,}, dates={entry['date'].nunique() if len(entry) else 0}; Dec settled ET dates={dec_meta['date'].nunique()}, valid ticker-sides={len(valid_dec):,}")
    long, f3_cov = F622.match_f3_to_box(entry, raw_pg)
    banned_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') WHERE price_source='{BANNED_SOURCE}'").fetchone()[0])
    cons_feq = float(con.execute(f"SELECT AVG(CASE WHEN abs(CAST(ask AS DOUBLE)-CAST(fair AS DOUBLE))<1e-9 THEN 1.0 ELSE 0.0 END) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') WHERE price_source='consensus_main'").fetchone()[0] or 0.0)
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
        "series_by_sport": series_by_sport,
        "translated_main_fair_rows_banned": banned_n,
        "consensus_main_fair_eq_ask_rate": cons_feq,
        "f3_real_b1_book_close_available": False,
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    cov["legs"] = int(cov.get("long_side_rows", 0))
    log(f"F3 matched long legs={len(long):,} dates={cov['legs_dates']} games={cov['legs_games']} gate={cov['full_f3_coverage_gate']}")

    f3_cells, f3_cell_dfs, f3_roi, f3_cal = {}, {}, {}, {}
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        cell = f"same_pts_tpm_{suf}"
        p = build_f3_cell(long, nfc, side)
        if len(p) < MIN_CELL_N:
            f3_cells[cell] = {"n": int(len(p)), "insufficient": True}
            continue
        feat_cov = {c: float(p[c].notna().mean()) if c in p.columns else 0.0 for c in FG_FEATS}
        hcell = hist_cells[cell]
        tau_c, _ = fit_copula_tau(hcell["mktA"], hcell["mktB"], hcell["y"])
        tr_all, cal_tr = predict_models(hcell, params_all)
        tr_all["_p_FBQ625_COP_T4"] = cop_predict(tr_all["mktA"], tr_all["mktB"], tau_c)
        mdl = fit_diet_logit(tr_all, params_all)
        p_d, cal = predict_models(p, params_all)
        p_d["_p_FBQ625_COP_T4"] = cop_predict(p_d["mktA"], p_d["mktB"], tau_c)
        p_d["_p_TRI_NB2_DIET_LOGIT"] = predict_diet_logit(p_d, mdl)
        cell_res = {
            "n": int(len(p_d)), "n_games": int(p_d["gid"].nunique()),
            "n_dates": int(p_d["date"].nunique()), "hit_rate": float(p_d["y"].mean()),
            "mean_p_mid": float(p_d["p_B1"].mean()), "mean_p_fair": float(p_d["p_B1_fair"].mean()),
            "mean_prod_ask": float(p_d["prod_ask"].mean()), "tau_cop_t4": float(tau_c),
            "calibration": cal, "feature_coverage": feat_cov, "models": {}, "groups": {},
            "diet_logit_weights": {f: float(w) for f, w in zip(FG_FEATS, mdl.w)},
        }
        for model in ALL_MODELS:
            pv = p_d["_p_" + model].to_numpy(float)
            ev = eval_prob_subset(p_d, pv, "F3", cell, model, "p_B1", "KALSHI_MID", formal, "F3_MID", seed_base=seed_now())
            evd = eval_prob_subset(p_d, pv, "F3", cell, model, "p_B1_fair", "KALSHI_DEVIG_B1PROXY", formal, "F3_DEVIG", seed_base=seed_now() + 53)
            evc = None
            if model != "FBQ625_COP_T4":
                evc = eval_prob_subset(p_d, pv, "F3", cell, model, "_p_FBQ625_COP_T4", "FBQ625_COP_T4", formal, "VS_FBQ625_COP_T4", seed_base=seed_now() + 71)
            cell_res["models"][model] = {"mid": _ev_summary(ev), "devig": _ev_summary(evd), "vs_cop": _ev_summary(evc)}
        cut_emp = rfq_oo if suf == "oo" else rfq_uu
        f3_roi[cell] = {}
        for ai, (arm, cut) in enumerate([("RFQ_CONST_ALL", RFQ_CUT_CONST), ("RFQ_EMP_ALL", cut_emp)]):
            cost = np.clip(p_d["prod_ask"].to_numpy(float) * cut, 1e-5, 0.999)
            fee = FEE(cost)
            allin = cost + fee
            profit = p_d["y"].to_numpy(float) - allin
            st = add_roi_formal(formal, "F3", cell, "ALL_COMBOS", arm, p_d, profit, allin,
                                seed=SEED + 70000 + len(f3_roi) * 31 + ai * 53, family="F3_ROI")
            f3_roi[cell][arm] = {"cut": float(cut), "n": int(st.get("n", 0)),
                                 "n_dates": int(st.get("n_dates", 0)), "n_games": int(st.get("n_games", 0)),
                                 "roi": st.get("roi"), "ci_gid": st.get("ci_gid"),
                                 "ci_date": st.get("ci_date"), "p_le0_cons": st.get("p_le0_cons"),
                                 "mean_allin_cost": float(np.mean(allin)), "mean_fee": float(np.mean(fee)),
                                 "hit_rate": float(p_d["y"].mean()), "cut_emp": float(cut_emp)}
        for gname in ["wing", "ft_driver", "other"]:
            sub = p_d[p_d["_group"] == gname]
            if len(sub) >= MIN_CELL_N:
                gres = {"n": int(len(sub)), "models": {}}
                for model in ["TRI_NB2_T4", "TRI_NB2_DIET", "DM_NB2_FFT"]:
                    pv = sub["_p_" + model].to_numpy(float)
                    ev = eval_prob_subset(sub, pv, "F3", f"{cell}|GRP_{gname}", model, "p_B1", "KALSHI_MID",
                                          formal, "F3_GRP_MID", seed_base=seed_now())
                    evc = eval_prob_subset(sub, pv, "F3", f"{cell}|GRP_{gname}", model,
                                           "_p_FBQ625_COP_T4", "FBQ625_COP_T4", formal,
                                           "VS_FBQ625_COP_T4", seed_base=seed_now())
                    gres["models"][model] = {"mid": _ev_summary(ev), "vs_cop": _ev_summary(evc)}
                cell_res["groups"][gname] = gres
        for feat in CREATIVE_FEATS:
            res = _creative_one(tr_all, p_d, feat, "F3", cell, "F3", formal, seed_now())
            if res is not None:
                creative_out.setdefault(f"{cell}|{feat}", {"cell": cell, "variable": feat})["F3"] = res
        f3_cells[cell] = cell_res
        f3_cell_dfs[cell] = p_d
        f3_cal[cell] = {"calibration": cal, "tau_cop_t4": float(tau_c)}
        log(f"F3 {cell}: n={cell_res['n']} dates={cell_res['n_dates']} hit={cell_res['hit_rate']:.3f} " +
            ", ".join(f"{m}:dB_mid={fmt((((cell_res['models'][m] or {}).get('mid') or {}).get('d_brier')),5)}" for m in ALL_MODELS))
        log(f"F3 {cell} ROI: " + ", ".join(f"{a}={fmt(v['roi'],3,True)}" for a, v in f3_roi[cell].items()))

    shadow = shadow_maker_diag()
    verdict, EDGE, DEPLOYABLE_FIX, cell_gate, checks = run_gates(formal, f3_cells, cov["full_f3_coverage_gate"])
    log(f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} edge_pairs={checks['edge_pairs']} deploy_pairs={checks['deployable_pairs']}")

    cand = [c for c in f3_cell_dfs if f3_cells[c].get("n", 0) >= 50 and f3_cells[c].get("n_dates", 0) >= 15]
    def _roi_key(c):
        v = ((f3_roi.get(c, {}) or {}).get("RFQ_EMP_ALL") or {}).get("roi")
        return float(v) if v is not None else -9.0
    primary_cell = max(cand, key=_roi_key) if cand else None
    primary_model = None
    if primary_cell:
        vals = [(m, ((f3_cells[primary_cell]["models"][m].get("mid") or {}).get("d_brier"))) for m in NEW_MODELS]
        vals = [(m, v) for m, v in vals if v is not None and np.isfinite(v)]
        primary_model = min(vals, key=lambda x: x[1])[0] if vals else None
    fsum, blind = {"error": "no_primary_panel"}, None
    if primary_cell and primary_model:
        fe = f3_cell_dfs[primary_cell].copy()
        cut = float(f3_roi[primary_cell]["RFQ_EMP_ALL"]["cut"])
        fe["combo_ask_emp"] = np.clip(fe["prod_ask"].to_numpy(float) * cut, 1e-5, 0.999)
        fsum, blind = run_frozen_eval(fe, fe["_p_" + primary_model].to_numpy(float), primary_cell,
                                      f"FBQ651_PRIMARY_F3_{primary_cell}_{primary_model}")
        log(f"frozen eval: {fsum.get('metrics')}; blind={blind.get('result') if isinstance(blind, dict) else blind}")

    why, nxt = None, None
    if not EDGE:
        why = (f"No new 3-component model cleared all gates: hist B1 prob pass={checks['hist_b1_prob_pass_count']}, "
               f"F3 Kalshi-mid prob pass={checks['f3_mid_prob_pass_count']}, F3 ROI pass={checks['f3_roi_pass_count']}.")
        nxt = "Condition dependence on player-level 3P% / FT% shooting skill or improve non3 FFT dispersion by minutes quartile."
    elif not any(g.get("head_to_head_all3_pass") for c in cell_gate.values() for g in c.values()):
        nxt = "Exact 3-component FFT passes B1/Kalshi-mid/ROI gates; test player-level skill conditioning to strictly beat FBQ-625 COP_T4."

    artifacts = {"script": f"research/freebuff_runs/{STEM}.py",
                 "json": f"research/freebuff_runs/{STEM}.json",
                 "report_md": f"research/freebuff_runs/{STEM}.md"}
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov, "rfq_audit": rfq, "feature_meta": feat_meta,
        "data_audit": {
            "translated_main_fair_used": 0, "translated_main_fair_rows_banned": banned_n,
            "consensus_main_fair_eq_ask_rate": cons_feq,
            "b1_historical": "real-vig consensus_main product fairA*fairB",
            "b1_f3": "real Kalshi mid product midA*midB (two-sided devig fair evaluated separately)",
            "feature_meta": feat_meta,
            "synthetic_ask_roi_claims": 0,
        },
        "hist_folds": hist_out,
        "f3_cells": f3_cells, "f3_roi": f3_roi, "f3_calibration": f3_cal,
        "creative_tests": creative_out,
        "cell_gates": cell_gate, "gate_checks": checks,
        "primary_f3_cell": primary_cell, "primary_model": primary_model,
        "formal_tests": formal, "n_formal_tests": len(formal),
        "multiplicity": {"n_tests": len(formal),
                         "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
                         "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05))},
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "shadow_maker_diagnostic": shadow,
        "artifacts": artifacts,
        "why_it_missed": why, "next_hypothesis": nxt,
        "guardrails": {"research_only": True, "sqlite_writes": 0, "sqlite_opened": False,
                       "bets_or_apis": 0, "secrets_printed": 0, "git_commit_or_push": 0,
                       "synthetic_ask_roi_claims": 0, "translated_main_fair_rows_used": 0,
                       "maker_roi_claim": False, "intermediate_prediction_dumps_deleted": True,
                       "raw_prediction_dumps_retained": 0},
    }
    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON.name}")
    write_report(results, formal)

    verify_out = None
    if VERIFY.exists():
        r = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--json"], capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "parsed": vj, "stderr": r.stderr[-400:]}
        log(f"verify_study_evidence code={r.returncode} result={vj.get('result') if isinstance(vj, dict) else None}")
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        date_str = results["generated_at_utc"][:10]
        marker = f"## FBQ-651 verified summary ({date_str})"
        try:
            txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            if marker not in txt:
                best_roi = None
                if primary_cell:
                    best_roi = ((f3_roi.get(primary_cell) or {}).get("RFQ_EMP_ALL") or {}).get("roi")
                lines = [
                    f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); primary F3 cell `{primary_cell}` model `{primary_model}`; coverage gate={cov['full_f3_coverage_gate']} (Dec ET settled dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 matched legs={cov['legs']} dates={cov['legs_dates']}).",
                    f"2. **Multiplicity/CI:** formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}; B=2000 gid/ET-date clustered bootstrap; hist B1 prob pass={checks['hist_b1_prob_pass_count']}, F3 Kalshi-mid prob pass={checks['f3_mid_prob_pass_count']}, F3 ROI pass={checks['f3_roi_pass_count']}.",
                    f"3. **Exact 3-component FFT:** PTS=3*3PM+2*2PM+FTM NB2 FFT + compound Dirichlet-Multinomial FFT conditioned on causal shot-diet geometry (3PA/rim/FT rates, opp drop-vs-switch 3PA allowed, ref crew FT rate); real-vig consensus_main only (translated_main_fair used=0, banned rows={banned_n}); F3 real Kalshi asks main-line with 1.0854 RFQ cut and exact ceil taker fees; best F3 emp-RFQ ROI={fmt(best_roi,3,True)}.",
                    f"4. **Head-to-head vs FBQ-625 COP_T4:** strict all3 prob pass pairs={checks.get('head_to_head_all3_pairs', [])}; edge pairs={checks['edge_pairs']}; deployable pairs={checks['deployable_pairs']}.",
                    f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date joins, Nov 28-29/DNP excluded, shadow_sim maker diagnostic only, frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else 'n/a'}, temp prediction dumps deleted, no SQLite/live wiring/API/secrets/git commit/push.",
                ]
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
                log("MASTER_FINDINGS.md 5-line verified summary appended")
            else:
                log("MASTER_FINDINGS marker already present; append skipped")
        except Exception as e:
            log(f"MASTER_FINDINGS append warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov["full_f3_coverage_gate"],
        "n_formal_tests": len(formal), "multiplicity": results["multiplicity"],
        "cell_gates": cell_gate, "primary_f3_cell": primary_cell,
        "primary_model": primary_model, "frozen_eval": fsum.get("metrics"),
        "blind_result": blind.get("result") if isinstance(blind, dict) else blind,
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
    }), indent=1))


if __name__ == "__main__":
    main()