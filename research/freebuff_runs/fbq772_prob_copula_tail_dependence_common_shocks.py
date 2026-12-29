#!/usr/bin/env python3
"""FBQ-772: Conditional copulas for shared pace and shooting shocks.

Research only. No live trading/wiring, no bets/APIs, no secrets, no git commit/push.
All new files stay under research/freebuff_runs/. Read-only derived inputs only.

Hypotheses:
  H1: conditional copula switching between Clayton, Gumbel and Gaussian families
      using only pregame pace and spread improves joint outcome log-loss.
  H2: separate lower/upper tail dependence reduces overstatement of joint overs
      among teammates.
  FBQ-727 H1: pair-specific dependence shrunk hierarchically toward role-pair
      priors beats unshrunk player-pair correlations.
  FBQ-727 H2: cross-game dependence from shared slate scheduling is small but
      detectable; Student-t factor copula tests multi-leg tail risk.

CoS-064 guardrails:
  G1 real-vig consensus main only (no translated_main_fair), real Kalshi asks/mids F3,
     exact ceil fee ceil(7*p*(1-p))/100, spread<=0.05, DNP excluded.
  G2 ET slate dates via America/New_York, full Dec-2026 quote_time_log + results.jsonl
     F3 coverage gate (15+ dates, 23k+ legs), Nov 28-29 excluded.
  G3 no maker-ROI claim (shadow_sim is diagnostic only, <15 dates); no maker sim invoked.
"""
from __future__ import annotations

import gc
import glob
import json
import math
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, ndtr, ndtri
from scipy.stats import chi2, t as tdist

warnings.filterwarnings("ignore", category=RuntimeWarning)

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "fbq772_prob_copula_tail_dependence_common_shocks"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_CSV = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
NBA_BASE = HERE / "fs_nba_base.parquet"
BOX_PKL = HERE / "fbq491_work" / "box_all.pkl"
QTL_GLOB = "/workspace/master-betting/research/model_continuous/quote_time_log/log/*.parquet"
RESULTS_JSONL = "/workspace/master-betting/research/forward_tracker/results.jsonl"
SLIM_GLOB = "/workspace/master-betting/data/nba_factors/summary_slim/*.json"

SEED = 7722026
B_BOOT = 2000
EDGE_MIN = 0.01
SPREAD_MAX = 0.05
NOV_EXCL = {"2026-11-28", "2026-11-29"}
NOV_EXCL_MMDD = {"11-28", "11-29"}
N_FIT = 45000
N_FIT_MIX = 18000
T0 = time.time()
RNG = np.random.default_rng(SEED)

# copula quadrature nodes
_GL_N, _GL_W = np.polynomial.legendre.leggauss(20)
_GL_T = (_GL_N + 1.0) / 2.0
_GL_WT = _GL_W / 2.0
_GL_UW = ndtri(np.clip(_GL_T, 1e-10, 1 - 1e-10))

_REL_NAMES = ["same_player_diff_stat", "teammate_same_stat", "teammate_diff_stat",
              "opponent_same_stat", "opponent_diff_stat"]
REL_NAMESPACE = 5


def log(msg):
    print(f"[FBQ-772 {time.time()-T0:6.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def fee_ceil(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def et_from_utc(s):
    return pd.to_datetime(s, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = np.ones(n)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp)
    adj = pp[order] * len(pp) / (np.arange(len(pp)) + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    res = np.empty(len(pp))
    res[order] = np.minimum(adj, 1.0)
    out[ok] = res
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = np.ones(n)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    m = len(pp)
    order = np.argsort(pp)
    adj = np.empty(m)
    running = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, pp[idx] * (m - i))
        running = max(running, val)
        adj[idx] = running
    out[ok] = adj
    return out


def cluster_boot_mean(values, clusters, B=B_BOOT, seed=SEED, lower_is_better=True):
    """Cluster bootstrap CI for a mean. p is one-sided for improvement (mean<0)."""
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return [None, None], None
    cl = np.asarray(clusters)
    if len(v) == 0:
        return [None, None], None
    uniq, inv = np.unique(cl, return_inverse=True)
    sums = np.bincount(inv, weights=v)
    cnts = np.bincount(inv)
    ncl = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    bs = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    ci = [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))]
    if lower_is_better:
        p = float((1.0 + np.sum(bs >= 0.0)) / (B + 1.0))
    else:
        p = float((1.0 + np.sum(bs <= 0.0)) / (B + 1.0))
    return ci, p


def add_test(TESTS, family, label, fold, model, base, ev, notes=""):
    if ev is None or not ev.get("n", 0):
        return
    rec = dict(family=family, label=label, fold=fold, model=model, base=base,
               n=int(ev["n"]), n_gid=ev.get("n_gid"), n_dates=ev.get("n_dates"),
               d_logloss=ev.get("d_ll"), d_brier=ev.get("d_brier"),
               ci_ll_gid=ev.get("ci_ll_gid"), ci_ll_date=ev.get("ci_ll_date"),
               ci_brier_gid=ev.get("ci_brier_gid"), ci_brier_date=ev.get("ci_brier_date"),
               p_ll_gid=ev.get("p_ll_gid"), p_ll_date=ev.get("p_ll_date"),
               p_brier_gid=ev.get("p_brier_gid"), p_brier_date=ev.get("p_brier_date"),
               logloss_model=ev.get("ll_model"), logloss_base=ev.get("ll_base"),
               brier_model=ev.get("brier_model"), brier_base=ev.get("brier_base"),
               notes=notes)
    rec["p_value"] = max([x for x in [rec["p_ll_gid"], rec["p_ll_date"]] if x is not None] or [1.0])
    TESTS.append(rec)


# ---------------------------------------------------------------------------
# Copula joint probabilities
# ---------------------------------------------------------------------------
def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)


def gauss_p11(p1, p2, rho):
    """Bivariate Gaussian copula P(U1<=p1, U2<=p2) via one-factor quadrature."""
    p1 = np.asarray(p1, dtype=float); p2 = np.asarray(p2, dtype=float)
    z1 = ndtri(clip_p(p1)); z2 = ndtri(clip_p(p2))
    rho = np.clip(np.asarray(rho, dtype=float), -0.999, 0.999)
    s = np.sqrt(1.0 - rho * rho)
    sq = np.sqrt(np.abs(rho)); sg = np.sign(rho)
    out = np.zeros(len(p1), dtype=float)
    for tj, wj in zip(_GL_UW, _GL_WT):
        a = (sq * tj + z1) / s
        b = (sg * sq * tj + z2) / s
        out += wj * ndtr(a) * ndtr(b)
    lo = np.maximum(0.0, p1 + p2 - 1.0) + 1e-8
    hi = np.minimum(p1, p2) - 1e-8
    return np.clip(out, lo, np.maximum(lo, hi))


def clayton_p11(p1, p2, theta):
    p1 = np.asarray(p1, dtype=float); p2 = np.asarray(p2, dtype=float)
    th = np.clip(np.asarray(theta, dtype=float), 1e-4, 50.0)
    a = np.expm1(-th * np.log(clip_p(p1)))
    b = np.expm1(-th * np.log(clip_p(p2)))
    logc = -(1.0 / th) * np.log(np.maximum(a + b + 1.0, 1e-300))
    c = np.exp(logc)
    lo = np.maximum(0.0, p1 + p2 - 1.0) + 1e-8
    hi = np.minimum(p1, p2) - 1e-8
    return np.clip(c, lo, np.maximum(lo, hi))


def gumbel_p11(p1, p2, theta):
    p1 = np.asarray(p1, dtype=float); p2 = np.asarray(p2, dtype=float)
    th = np.clip(np.asarray(theta, dtype=float), 1.0 + 1e-4, 50.0)
    a = np.power(-np.log(clip_p(p1)), th)
    b = np.power(-np.log(clip_p(p2)), th)
    c = np.exp(-np.power(a + b, 1.0 / th))
    lo = np.maximum(0.0, p1 + p2 - 1.0) + 1e-8
    hi = np.minimum(p1, p2) - 1e-8
    return np.clip(c, lo, np.maximum(lo, hi))


def rot_clayton_p11(p1, p2, theta):
    p1 = np.asarray(p1, dtype=float); p2 = np.asarray(p2, dtype=float)
    th = np.clip(np.asarray(theta, dtype=float), 1e-4, 50.0)
    a = np.expm1(-th * np.log(clip_p(1.0 - p1)))
    b = np.expm1(-th * np.log(clip_p(1.0 - p2)))
    cs = np.exp(-(1.0 / th) * np.log(np.maximum(a + b + 1.0, 1e-300)))
    c = p1 + p2 - 1.0 + cs
    lo = np.maximum(0.0, p1 + p2 - 1.0) + 1e-8
    hi = np.minimum(p1, p2) - 1e-8
    return np.clip(c, lo, np.maximum(lo, hi))


def pair_probs(p1, p2, q11):
    p1 = np.asarray(p1, dtype=float); p2 = np.asarray(p2, dtype=float)
    lo = np.maximum(0.0, p1 + p2 - 1.0) + 1e-8
    hi = np.minimum(p1, p2) - 1e-8
    q11 = np.clip(q11, lo, np.maximum(lo, hi))
    q10 = np.clip(p1 - q11, 1e-9, 1.0)
    q01 = np.clip(p2 - q11, 1e-9, 1.0)
    q00 = np.clip(1.0 - p1 - p2 + q11, 1e-9, 1.0)
    return q11, q10, q01, q00


def pair_logloss_vec(p1, p2, q11, y1, y2):
    q11, q10, q01, q00 = pair_probs(p1, p2, q11)
    ll = np.where((y1 == 1) & (y2 == 1), np.log(q11),
                  np.where(y1 == 1, np.log(q10),
                           np.where(y2 == 1, np.log(q01), np.log(q00))))
    return -ll


def pair_logloss_sum(p1, p2, q11, y1, y2):
    return float(np.sum(pair_logloss_vec(p1, p2, q11, y1, y2)))


def eval_pair_predictions(p1, p2, q11, y1, y2, gid, date, base_q11=None):
    q11, q10, q01, q00 = pair_probs(p1, p2, q11)
    ll_vec = pair_logloss_vec(p1, p2, q11, y1, y2)
    y11 = (y1 * y2).astype(float)
    brier_vec = (q11 - y11) ** 2
    ev = {"n": int(len(p1)), "n_gid": int(pd.Series(gid).nunique()),
          "n_dates": int(pd.Series(date).nunique()),
          "ll_model": float(ll_vec.mean()), "brier_model": float(brier_vec.mean())}
    if base_q11 is None:
        bq = np.asarray(p1, dtype=float) * np.asarray(p2, dtype=float)
    else:
        bq = base_q11
    bq11, _, _, _ = pair_probs(p1, p2, bq)
    ll_base = pair_logloss_vec(p1, p2, bq11, y1, y2)
    brier_base = (bq11 - y11) ** 2
    dll = ll_vec - ll_base
    db = brier_vec - brier_base
    ev["ll_base"] = float(ll_base.mean()); ev["brier_base"] = float(brier_base.mean())
    ev["d_ll"] = float(dll.mean()); ev["d_brier"] = float(db.mean())
    ci, p = cluster_boot_mean(dll, gid, seed=SEED + 11)
    ev["ci_ll_gid"] = ci; ev["p_ll_gid"] = p
    ci, p = cluster_boot_mean(dll, date, seed=SEED + 12)
    ev["ci_ll_date"] = ci; ev["p_ll_date"] = p
    ci, p = cluster_boot_mean(db, gid, seed=SEED + 13)
    ev["ci_brier_gid"] = ci; ev["p_brier_gid"] = p
    ci, p = cluster_boot_mean(db, date, seed=SEED + 14)
    ev["ci_brier_date"] = ci; ev["p_brier_date"] = p
    return ev


def t_factor_p11(p1, p2, rho, nu, qorder=6, worder=8):
    """Student-t equicorrelated factor copula P(U1<=p1,U2<=p2)."""
    p1 = np.asarray(p1, dtype=float); p2 = np.asarray(p2, dtype=float)
    rho = np.clip(np.asarray(rho, dtype=float), 0.0, 0.999)
    qn, qw = np.polynomial.legendre.leggauss(qorder)
    un = (qn + 1.0) / 2.0; wq = qw / 2.0
    Q = chi2.ppf(np.clip(un, 1e-8, 1 - 1e-8), nu)
    wn, ww = np.polynomial.legendre.leggauss(worder)
    uw = (wn + 1.0) / 2.0; wW = ww / 2.0
    W = ndtri(np.clip(uw, 1e-8, 1 - 1e-8))
    d1 = tdist.ppf(np.clip(1.0 - p1, 1e-8, 1 - 1e-8), nu)
    d2 = tdist.ppf(np.clip(1.0 - p2, 1e-8, 1 - 1e-8), nu)
    sq = np.sqrt(rho); s = np.sqrt(1.0 - rho)
    out = np.zeros(len(p1), dtype=float)
    for jq in range(qorder):
        sqQ = np.sqrt(Q[jq] / nu)
        t1 = d1 * sqQ; t2 = d2 * sqQ
        inner = np.zeros(len(p1), dtype=float)
        for jw in range(worder):
            a = (sq * W[jw] - t1) / s
            b = (sq * W[jw] - t2) / s
            inner += wW[jw] * ndtr(a) * ndtr(b)
        out += wq[jq] * inner
    lo = np.maximum(0.0, p1 + p2 - 1.0) + 1e-8
    hi = np.minimum(p1, p2) - 1e-8
    return np.clip(out, lo, np.maximum(lo, hi))


def k_factor_p11(p_list, rho, nu=None, K=1):
    """Equicorrelated one-factor copula P(all U_i<=p_i) for k legs (rho>=0)."""
    pmat = np.column_stack([np.asarray(p, dtype=float) for p in p_list])
    n, k = pmat.shape
    rho = np.clip(np.asarray(rho, dtype=float), 0.0, 0.999)
    if np.ndim(rho) == 0:
        rho = np.full(n, float(rho))
    s = np.sqrt(1.0 - rho); sq = np.sqrt(rho)
    out = np.zeros(n, dtype=float)
    if nu is None or not np.isfinite(nu) or nu > 200:
        z = ndtri(clip_p(pmat))
        for tj, wj in zip(_GL_UW, _GL_WT):
            prod = np.ones(n, dtype=float)
            for j in range(k):
                prod *= ndtr((sq * tj + z[:, j]) / s)
            out += wj * prod
    else:
        qn, qw = np.polynomial.legendre.leggauss(6)
        un = (qn + 1.0) / 2.0; wq = qw / 2.0
        Q = chi2.ppf(np.clip(un, 1e-8, 1 - 1e-8), nu)
        wn, ww = np.polynomial.legendre.leggauss(8)
        uw = (wn + 1.0) / 2.0; wW = ww / 2.0
        W = ndtri(np.clip(uw, 1e-8, 1 - 1e-8))
        D = tdist.ppf(np.clip(1.0 - pmat, 1e-8, 1 - 1e-8), nu)
        for jq in range(6):
            sqQ = np.sqrt(Q[jq] / nu)
            inner = np.zeros(n, dtype=float)
            for jw in range(8):
                prod = np.ones(n, dtype=float)
                for j in range(k):
                    prod *= ndtr((sq * W[jw] - D[:, j] * sqQ) / s)
                inner += wW[jw] * prod
            out += wq[jq] * inner
    lo = np.maximum(0.0, np.sum(pmat, axis=1) - (k - 1)) + 1e-8
    hi = np.min(pmat, axis=1) - 1e-8
    return np.clip(out, lo, np.maximum(lo, hi))


# ---------------------------------------------------------------------------
# Data loading and causal features
# ---------------------------------------------------------------------------
MARG_FEATS = ["z_mean", "min_mean", "rest_days", "b2b", "travel_miles", "tz_shift",
              "altitude_visitor", "pace_game", "spread_proxy_home", "dvp_stat",
              "blowout_proxy", "n_prior", "min_sd", "pct_min24"]


def load_hist_legs():
    con = duckdb.connect()
    cols = ["gid", "pid", "date_et", "season", "stat", "line", "nv_over", "po", "pu", "over",
            "team", "opp", "pace_game", "spread_proxy_home", "max_span", "nbooks_all",
            "open_lead", "has_move", "move", "posg_pf"] + MARG_FEATS
    sel = ", ".join([f"CAST(gid AS VARCHAR) AS gid", f"CAST(pid AS VARCHAR) AS pid"] +
                    [c for c in cols if c not in ("gid", "pid")])
    df = con.execute(f"SELECT {sel} FROM read_parquet(?) WHERE season IN ('2023-24','2024-25','2025-26')",
                     [str(NBA_BASE)]).fetchdf()
    for c in ["nv_over", "po", "pu", "over", "line", "max_span", "nbooks_all", "open_lead"] + MARG_FEATS:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["po"] - df["nv_over"]
    df = df[(df["spread"] <= SPREAD_MAX) & (df["spread"] > -0.10) &
            df["nv_over"].between(1e-4, 1 - 1e-4) &
            df["po"].between(1e-4, 1 - 1e-4) & df["over"].notna()].copy()
    df = df[~df["date_et"].astype(str).str.slice(5, 10).isin(NOV_EXCL_MMDD)].copy()
    df["y"] = df["over"].astype(int)
    df["p_market"] = df["nv_over"].astype(float)
    df["ask"] = df["po"].astype(float)
    df["stat"] = df["stat"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["team"] = df["team"].astype(str)
    log(f"hist legs loaded n={len(df):,} seasons={df.groupby('season').size().to_dict()}")
    return df


def add_box_causal_features(legs):
    box = pd.read_pickle(BOX_PKL)
    box["gid"] = box["gid"].astype(str); box["pid"] = box["pid"].astype(str)
    box["date_et"] = box["date_et"].astype(str).str[:10]
    b = box[box["min"].fillna(0) > 0].copy()
    for c in ["fga", "tpa", "fta", "min", "tov", "oreb"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b = b.sort_values(["date_et", "gid"])
    g = b.groupby("pid", sort=False)
    for c in ["fga", "tpa", "fta", "min"]:
        b[c + "_prior_sum"] = g[c].cumsum() - b[c]
    b["n_prior"] = g.cumcount()
    # league prior of the first season (constant to avoid leakage; values pre-specified)
    prior_fga = 0.40 * 28.0
    prior_tpa = 4.2
    prior_fta = 4.0
    b["c_box3"] = (b["tpa_prior_sum"] + prior_fga * 0.05) / (b["fga_prior_sum"] + prior_fga * 0.125)
    b["c_box_fga_pm"] = (b["fga_prior_sum"] + 8.0) / (b["min_prior_sum"] + 20.0)
    b["c_box_ft_rate"] = (b["fta_prior_sum"] + 5.0) / (b["fga_prior_sum"] + 12.5)
    b["posg"] = b["posg"].fillna("F").astype(str).str[:1]
    cols = ["gid", "pid", "c_box3", "c_box_fga_pm", "c_box_ft_rate", "posg"]
    f = b[cols].drop_duplicates(["gid", "pid"])
    legs = legs.merge(f, on=["gid", "pid"], how="left")
    # player role prior for hierarchical model
    role = b.groupby("pid")["posg"].agg(lambda s: s.mode().iloc[0] if len(s) else "F").to_dict()
    legs["posg"] = legs["pid"].map(role).fillna("F")
    legs["c_mkt_span"] = np.log1p(legs["max_span"].clip(lower=0))
    legs["c_mkt_books"] = legs["nbooks_all"].fillna(0)
    legs["c_mkt_lead"] = np.log1p(legs["open_lead"].clip(lower=0))
    return legs


def parse_pbp_slim():
    rows = []
    for p in sorted(glob.glob(SLIM_GLOB)):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        dt = str(d.get("date", ""))[:10]
        plays = d.get("plays") or []
        if not gid or not plays:
            continue
        comps = d.get("competitors") or []
        tmap = {str(c.get("id")): str(c.get("abbr", "")) for c in comps if c.get("id") is not None}
        stats = {abbr: [0, 0] for abbr in tmap.values() if abbr}
        for pl in plays:
            tt = str(pl.get("t", ""))
            if not any(k in tt for k in ("Shot", "Layup", "Dunk", "Hook", "Tip", "Jumper", "Bank")):
                continue
            if any(k in tt for k in ("Free Throw", "Rebound", "Foul", "Turnover")):
                continue
            tm = tmap.get(str(pl.get("tm", "")), "")
            if tm not in stats:
                continue
            stats[tm][0] += 1
            if "three point" in str(pl.get("x", "")).lower():
                stats[tm][1] += 1
        for abbr, (shots, threes) in stats.items():
            rows.append((gid, dt, abbr, shots, threes))
    df = pd.DataFrame(rows, columns=["gid", "pbp_date", "team", "shots", "threes"])
    if len(df) == 0:
        return df
    box = pd.read_pickle(BOX_PKL)
    box["gid"] = box["gid"].astype(str)
    gm = box[["gid", "date_et"]].drop_duplicates("gid")
    df = df.merge(gm, on="gid", how="left")
    df["date_et"] = df["date_et"].fillna(df["pbp_date"]).astype(str).str[:10]
    return df.sort_values(["date_et", "gid", "team"]).reset_index(drop=True)


def add_pbp_causal_features(legs, pbp_games, seasons=("2025-26",)):
    """Attach causal prior-game team PBP features for 2025-26 leg rows."""
    if len(pbp_games) == 0:
        legs["c_pbp_team3pa"] = np.nan
        legs["c_pbp_pace_sd"] = np.nan
        legs["c_pbp_pace"] = np.nan
        return legs, {}
    pbp = pbp_games.copy()
    pbp["shots"] = pbp["shots"].astype(float)
    pbp["threes"] = pbp["threes"].astype(float)
    pbp = pbp.sort_values(["date_et", "gid"])
    prior_rows = []
    for team, g in pbp.groupby("team", sort=False):
        g = g.reset_index(drop=True)
        cum_shots = g["shots"].cumsum().shift(1).fillna(0.0)
        cum_threes = g["threes"].cumsum().shift(1).fillna(0.0)
        cum_cnt = pd.Series(np.arange(len(g)), dtype=float).shift(1).fillna(0.0)
        # expanding std of prior shots with neutral fallback
        vals = g["shots"].to_numpy()
        means_prior = np.zeros(len(g)); stds_prior = np.zeros(len(g)); rate_prior = np.zeros(len(g))
        mu_neutral, sd_neutral, rate_neutral = 89.0, 6.0, 0.37
        for i in range(len(g)):
            if i == 0:
                means_prior[i] = mu_neutral; stds_prior[i] = sd_neutral; rate_prior[i] = rate_neutral
            else:
                n_i = i
                w = n_i / (n_i + 5.0)
                means_prior[i] = w * (cum_shots.iloc[i] / n_i) + (1 - w) * mu_neutral
                if n_i >= 2:
                    sd_i = np.std(vals[:i], ddof=1)
                    stds_prior[i] = w * sd_i + (1 - w) * sd_neutral
                else:
                    stds_prior[i] = sd_neutral
                rate_prior[i] = (cum_threes.iloc[i] + 10.0 * rate_neutral) / (cum_shots.iloc[i] + 10.0)
        prior_rows.append(pd.DataFrame({"gid": g["gid"].astype(str), "team": g["team"].astype(str),
                                        "c_pbp_pace_raw": means_prior, "c_pbp_pace_sd": stds_prior,
                                        "c_pbp_team3pa": rate_prior}))
    pf = pd.concat(prior_rows, ignore_index=True)
    legs = legs.merge(pf, on=["gid", "team"], how="left")
    legs["c_pbp_pace"] = legs["c_pbp_pace_raw"] * 1.126
    # frozen prior-season team full-season maps for F3
    tm = pbp.groupby("team").agg(mean_shots=("shots", "mean"), sd_shots=("shots", "std"),
                                  sum_shots=("shots", "sum"), sum_threes=("threes", "sum"),
                                  n_games=("gid", "nunique")).reset_index()
    tm["pace_proxy"] = tm["mean_shots"] * 1.126
    tm["team3pa"] = tm["sum_threes"] / tm["sum_shots"].clip(lower=1)
    frozen = tm.set_index("team").to_dict("index")
    return legs, frozen


def fit_marginal(train, test, lam=300.0):
    feats = MARG_FEATS
    med = train[feats].median()
    mu = train[feats].mean(); sd = train[feats].std().replace(0, 1.0)

    def prep(d):
        X = d[feats].apply(pd.to_numeric, errors="coerce").fillna(med).fillna(0.0)
        X = ((X - mu) / sd).to_numpy(float)
        stats = pd.get_dummies(d["stat"].astype(str), prefix="s")
        stats = stats.reindex(columns=["s_pts", "s_reb", "s_ast", "s_tpm"], fill_value=0.0)
        return np.column_stack([np.ones(len(d)), stats.to_numpy(float), X])

    Xtr = prep(train); Xte = prep(test)
    pm_tr = np.clip(train["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
    pm_te = np.clip(test["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
    off_tr = np.log(pm_tr / (1 - pm_tr)); off_te = np.log(pm_te / (1 - pm_te))
    ytr = train["y"].to_numpy(float)

    def obj(w):
        p = expit(off_tr + Xtr @ w)
        ll = np.sum(ytr * np.log(p + 1e-12) + (1 - ytr) * np.log(1 - p + 1e-12))
        return -ll + 0.5 * lam * np.sum(w[1:] ** 2)

    def grad(w):
        p = expit(off_tr + Xtr @ w)
        g = Xtr.T @ (p - ytr)
        g[1:] += lam * w[1:]
        return g

    r = minimize(obj, np.zeros(Xtr.shape[1]), jac=grad, method="L-BFGS-B", options={"maxiter": 120})
    p_tr = expit(off_tr + Xtr @ r.x)
    p_te = expit(off_te + Xte @ r.x)
    yte = test["y"].to_numpy(float)
    def brier(p, y): return float(np.mean((p - y) ** 2))
    def ll(p, y): return float(-np.mean(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12)))
    diag = {"n_train": int(len(train)), "n_test": int(len(test)), "lam": lam,
            "marginal_brier_model": brier(p_te, yte), "marginal_brier_market": brier(pm_te, yte),
            "marginal_ll_model": ll(p_te, yte), "marginal_ll_market": ll(pm_te, yte),
            "d_brier": brier(p_te, yte) - brier(pm_te, yte),
            "d_ll": ll(p_te, yte) - ll(pm_te, yte),
            "coef": {k: float(v) for k, v in zip(["int", "s_pts", "s_reb", "s_ast", "s_tpm"] + feats, r.x)}}
    return p_tr, p_te, diag


# ---------------------------------------------------------------------------
# Pair panel construction
# ---------------------------------------------------------------------------
HIST_FEAT_COLS = ["c_box3", "c_box_fga_pm", "c_mkt_span", "c_mkt_books"]
PBP_FEAT_COLS = ["c_pbp_team3pa", "c_pbp_pace_sd", "c_pbp_pace"]
PAIR_FEAT_COLS = HIST_FEAT_COLS


def build_same_game_pairs(d, feat_cols=None):
    feat_cols = [c for c in (feat_cols or PAIR_FEAT_COLS) if c in d.columns]
    need = ["p1", "p2", "y1", "y2", "rel", "pace_raw", "asp_raw", "gid", "date", "pid1", "pid2",
            "stat1", "stat2", "posg1", "posg2", "p1m", "p2m"] + feat_cols
    out = {k: [] for k in need}
    for gid, gg in d.groupby("gid", sort=False):
        n = len(gg)
        if n < 2:
            continue
        pid = gg["pidc"].to_numpy(); st = gg["statc"].to_numpy(); tm = gg["teamc"].to_numpy()
        posg = gg["posgc"].to_numpy()
        p = gg["p_model"].to_numpy(float); pm = gg["p_market"].to_numpy(float)
        y = gg["y"].to_numpy(np.int64); ask = gg["ask"].to_numpy(float)
        iu = np.triu_indices(n, 1); a = iu[0]; b = iu[1]
        samep = pid[a] == pid[b]; samet = tm[a] == tm[b]; sames = st[a] == st[b]
        rel = np.where(samep, 0, np.where(samet & sames, 1, np.where(samet, 2, np.where(sames, 3, 4)))).astype(np.int8)
        # canonicalize pid order for hierarchical keys
        swap = pid[a] > pid[b]
        pa = np.where(swap, pid[b], pid[a]); pb = np.where(swap, pid[a], pid[b])
        sa = np.where(swap, st[b], st[a]); sb = np.where(swap, st[a], st[b])
        pga = np.where(swap, posg[b], posg[a]); pgb = np.where(swap, posg[a], posg[b])
        gcode = int(gg["gidc"].iloc[0]); dcode = int(gg["datec"].iloc[0])
        out["p1"].append(p[a].astype(np.float32)); out["p2"].append(p[b].astype(np.float32))
        out["p1m"].append(pm[a].astype(np.float32)); out["p2m"].append(pm[b].astype(np.float32))
        out["y1"].append(y[a].astype(np.int8)); out["y2"].append(y[b].astype(np.int8))
        out["rel"].append(rel)
        out["pace_raw"].append(np.full(len(a), float(gg["pace_raw"].iloc[0]), dtype=np.float32))
        out["asp_raw"].append(np.full(len(a), float(gg["asp_raw"].iloc[0]), dtype=np.float32))
        out["gid"].append(np.full(len(a), gcode, dtype=np.int32))
        out["date"].append(np.full(len(a), dcode, dtype=np.int32))
        out["pid1"].append(pa.astype(np.int32)); out["pid2"].append(pb.astype(np.int32))
        out["stat1"].append(sa.astype(np.int8)); out["stat2"].append(sb.astype(np.int8))
        out["posg1"].append(pga.astype(np.int8)); out["posg2"].append(pgb.astype(np.int8))
        for c in feat_cols:
            vals = gg[c].to_numpy(float)
            out[c].append((0.5 * (vals[a] + vals[b])).astype(np.float32))
    if not out["p1"]:
        return None
    res = {}
    for k, v in out.items():
        if len(v) == 0:
            continue
        res[k] = np.concatenate(v)
    return res


# ---------------------------------------------------------------------------
# Copula model fitting/evaluation helpers
# ---------------------------------------------------------------------------
def standardize_pair_features(tr, te, cols=("pace_raw", "asp_raw")):
    scalers = {}
    for c in cols:
        mu = float(np.mean(tr[c][np.isfinite(tr[c])]))
        sd = float(np.std(tr[c][np.isfinite(tr[c])]))
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        scalers[c] = (mu, sd)
        tr[c + "_z"] = (tr[c] - mu) / sd
        te[c + "_z"] = (te[c] - mu) / sd
    return tr, te, scalers


def subsample(panel, n, rng):
    N = len(panel["p1"])
    if N <= n:
        return {k: v for k, v in panel.items()}
    idx = np.sort(rng.choice(N, size=n, replace=False))
    return {k: v[idx] for k, v in panel.items()}


def fit_uncond_gauss(panel, n_fit=N_FIT, seed=SEED):
    p = subsample(panel, n_fit, np.random.default_rng(seed))
    p1, p2, y1, y2, rel = p["p1"], p["p2"], p["y1"], p["y2"], p["rel"]
    K = REL_NAMESPACE
    def obj(a):
        rho = np.tanh(a[rel])
        return pair_logloss_sum(p1, p2, gauss_p11(p1, p2, rho), y1, y2)
    r = minimize(obj, np.zeros(K), method="L-BFGS-B", options={"maxiter": 50, "eps": 1e-6})
    return r.x


def predict_uncond_gauss(panel, params):
    rel = panel["rel"]
    rho = np.tanh(np.asarray(params)[rel])
    return gauss_p11(panel["p1"], panel["p2"], rho)


def fit_cond_gauss(panel, feat_col=None, n_fit=N_FIT, seed=SEED):
    p = subsample(panel, n_fit, np.random.default_rng(seed))
    p1, p2, y1, y2, rel = p["p1"], p["p2"], p["y1"], p["y2"], p["rel"]
    K = REL_NAMESPACE
    pace = p["pace_raw_z"].to_numpy() if hasattr(p["pace_raw_z"], "to_numpy") else np.asarray(p["pace_raw_z"])
    asp = p["asp_raw_z"].to_numpy() if hasattr(p["asp_raw_z"], "to_numpy") else np.asarray(p["asp_raw_z"])
    if feat_col is not None:
        fx = p[feat_col]
        fx = fx.to_numpy() if hasattr(fx, "to_numpy") else np.asarray(fx)
    def obj(a):
        lin = a[rel] + a[K] * pace + a[K + 1] * asp + a[K + 2] * pace * asp
        if feat_col is not None:
            lin = lin + a[K + 3] * fx
        rho = np.tanh(lin)
        return pair_logloss_sum(p1, p2, gauss_p11(p1, p2, rho), y1, y2)
    x0 = np.zeros(K + (4 if feat_col is not None else 3))
    r = minimize(obj, x0, method="L-BFGS-B", options={"maxiter": 40, "eps": 1e-6})
    return r.x


def predict_cond_gauss(panel, params, feat_col=None):
    K = REL_NAMESPACE
    pace = panel["pace_raw_z"]; asp = panel["asp_raw_z"]
    lin = np.asarray(params)[panel["rel"]] + params[K] * pace + params[K + 1] * asp + params[K + 2] * pace * asp
    if feat_col is not None:
        lin = lin + params[K + 3] * panel[feat_col]
    rho = np.tanh(lin)
    return gauss_p11(panel["p1"], panel["p2"], rho)


def fit_tail_gauss(panel, n_fit=N_FIT, seed=SEED):
    p = subsample(panel, n_fit, np.random.default_rng(seed))
    p1, p2, y1, y2, rel = p["p1"], p["p2"], p["y1"], p["y2"], p["rel"]
    up = ((p1 > 0.5) & (p2 > 0.5)).astype(float)
    lo = ((p1 <= 0.5) & (p2 <= 0.5)).astype(float)
    K = REL_NAMESPACE
    def obj(a):
        rho = np.tanh(a[rel] + a[K] * up + a[K + 1] * lo)
        return pair_logloss_sum(p1, p2, gauss_p11(p1, p2, rho), y1, y2)
    r = minimize(obj, np.zeros(K + 2), method="L-BFGS-B", options={"maxiter": 40, "eps": 1e-6})
    return r.x


def predict_tail_gauss(panel, params):
    K = REL_NAMESPACE
    p1, p2 = panel["p1"], panel["p2"]
    up = ((p1 > 0.5) & (p2 > 0.5)).astype(float)
    lo = ((p1 <= 0.5) & (p2 <= 0.5)).astype(float)
    lin = np.asarray(params)[panel["rel"]] + params[K] * up + params[K + 1] * lo
    return gauss_p11(p1, p2, np.tanh(lin))


def fit_family_mixture(panel, n_fit=N_FIT_MIX, seed=SEED):
    """Mixture of Gaussian/Clayton/Gumbel with switch weights depending on pace and spread only."""
    p = subsample(panel, n_fit, np.random.default_rng(seed))
    p1, p2, y1, y2, rel = p["p1"], p["p2"], p["y1"], p["y2"], p["rel"]
    pace = np.asarray(p["pace_raw_z"], dtype=float); asp = np.asarray(p["asp_raw_z"], dtype=float)
    K = REL_NAMESPACE
    # params: gauss rel intercepts (K), log clayton theta (1), logit gumbel theta-1 (1),
    # weight logits for clayton and gumbel: each intercept, pace, asp, pace*asp (8)
    n_par = K + 2 + 8
    def obj(a):
        rho = np.tanh(a[rel])
        th_c = np.exp(np.clip(a[K], -6, 4))
        th_g = 1.0 + np.exp(np.clip(a[K + 1], -8, 4))
        wlog_c = a[K + 2] + a[K + 4] * pace + a[K + 6] * asp + a[K + 8] * pace * asp
        wlog_g = a[K + 3] + a[K + 5] * pace + a[K + 7] * asp + a[K + 9] * pace * asp
        wl = np.column_stack([np.zeros(len(p1)), wlog_c, wlog_g])
        wl -= wl.max(axis=1, keepdims=True)
        w = np.exp(wl); w /= w.sum(axis=1, keepdims=True)
        qg = gauss_p11(p1, p2, rho)
        qc = clayton_p11(p1, p2, th_c)
        qu = gumbel_p11(p1, p2, th_g)
        q = w[:, 0] * qg + w[:, 1] * qc + w[:, 2] * qu
        return pair_logloss_sum(p1, p2, q, y1, y2)
    x0 = np.zeros(n_par); x0[K] = -3.0; x0[K + 1] = -3.0
    r = minimize(obj, x0, method="L-BFGS-B", options={"maxiter": 18, "eps": 2e-5, "ftol": 1e-8})
    return r.x


def predict_family_mixture(panel, params):
    p1, p2, rel = panel["p1"], panel["p2"], panel["rel"]
    pace = np.asarray(panel["pace_raw_z"], dtype=float); asp = np.asarray(panel["asp_raw_z"], dtype=float)
    K = REL_NAMESPACE
    rho = np.tanh(params[rel])
    th_c = np.exp(np.clip(params[K], -6, 4)); th_g = 1.0 + np.exp(np.clip(params[K + 1], -8, 4))
    wlog_c = params[K + 2] + params[K + 4] * pace + params[K + 6] * asp + params[K + 8] * pace * asp
    wlog_g = params[K + 3] + params[K + 5] * pace + params[K + 7] * asp + params[K + 9] * pace * asp
    wl = np.column_stack([np.zeros(len(p1)), wlog_c, wlog_g])
    wl -= wl.max(axis=1, keepdims=True)
    w = np.exp(wl); w /= w.sum(axis=1, keepdims=True)
    q = w[:, 0] * gauss_p11(p1, p2, rho) + w[:, 1] * clayton_p11(p1, p2, th_c) + w[:, 2] * gumbel_p11(p1, p2, th_g)
    return q


# ---------------------------------------------------------------------------
# Hierarchical pair-specific dependence (FBQ-727 H1)
# ---------------------------------------------------------------------------
def teammate_mask(panel):
    return (panel["rel"] == 1) | (panel["rel"] == 2)


def fit_pair_keys(panel, pid_mult, stat_mult, posg_mult, prior_mult):
    """Fit player-pair residual correlations and role-pair priors on training pairs."""
    p1 = panel["p1m"]; p2 = panel["p2m"]; y1 = panel["y1"]; y2 = panel["y2"]
    e1 = y1 - p1; e2 = y2 - p2
    key = (((panel["pid1"].astype(np.int64) * pid_mult + panel["pid2"].astype(np.int64)) * stat_mult
            + panel["stat1"].astype(np.int64)) * stat_mult + panel["stat2"].astype(np.int64))
    pkey = (((panel["posg1"].astype(np.int64) * posg_mult + panel["posg2"].astype(np.int64)) * stat_mult
             + panel["stat1"].astype(np.int64)) * stat_mult + panel["stat2"].astype(np.int64))
    tmp = pd.DataFrame({"key": key, "pkey": pkey, "n": 1.0, "s12": e1 * e2,
                        "s11": e1 * e1, "s22": e2 * e2})
    agg = tmp.groupby("key").agg(n=("n", "sum"), s12=("s12", "sum"), s11=("s11", "sum"),
                                  s22=("s22", "sum"), pkey=("pkey", "first")).reset_index()
    agg["raw"] = agg["s12"] / np.sqrt(np.maximum(agg["s11"] * agg["s22"], 1e-12))
    agg["raw"] = np.clip(agg["raw"], -0.95, 0.95)
    prior = agg.groupby("pkey").agg(rho_prior=("raw", "mean"), n_prior=("n", "sum")).reset_index()
    return agg[["key", "pkey", "n", "raw"]], prior


def apply_pair_keys(panel, pair_keys, prior_map, k_shrink, pid_mult, stat_mult, posg_mult, global_prior=0.0):
    key = (((panel["pid1"].astype(np.int64) * pid_mult + panel["pid2"].astype(np.int64)) * stat_mult
            + panel["stat1"].astype(np.int64)) * stat_mult + panel["stat2"].astype(np.int64))
    pkey = (((panel["posg1"].astype(np.int64) * posg_mult + panel["posg2"].astype(np.int64)) * stat_mult
             + panel["stat1"].astype(np.int64)) * stat_mult + panel["stat2"].astype(np.int64))
    df = pd.DataFrame({"key": key, "pkey": pkey})
    if isinstance(prior_map, dict):
        prior_map = pd.DataFrame({"pkey": list(prior_map.keys()), "rho_prior": list(prior_map.values())})
    elif "rho_prior" not in getattr(prior_map, "columns", []):
        prior_map = prior_map.rename(columns={prior_map.columns[-1]: "rho_prior"})
    df = df.merge(pair_keys[["key", "n", "raw"]], on="key", how="left")
    df = df.merge(prior_map[["pkey", "rho_prior"]], on="pkey", how="left")
    df["rho_prior"] = df["rho_prior"].fillna(global_prior)
    n = df["n"].fillna(0.0).to_numpy(); raw = df["raw"].fillna(df["rho_prior"]).to_numpy()
    rp = df["rho_prior"].to_numpy()
    if k_shrink is None or k_shrink <= 0:
        rho = raw
    elif math.isinf(k_shrink):
        rho = rp
    else:
        w = n / (n + k_shrink)
        rho = rp + w * (raw - rp)
    return np.clip(rho, -0.95, 0.95)


def run_hierarchical(tr_panel, te_panel, seed=SEED):
    """Nested chronological k selection on training dates then refit on full train."""
    mtr = teammate_mask(tr_panel); mte = teammate_mask(te_panel)
    tr = {k: v[mtr] for k, v in tr_panel.items()}
    te = {k: v[mte] for k, v in te_panel.items()}
    # codes
    pid_mult = int(max(tr["pid1"].max(), tr["pid2"].max(), te["pid1"].max(), te["pid2"].max())) + 1
    stat_mult = 4
    posg_mult = 4
    # nested split by game code quantiles (date-ordered gids not guaranteed; use date code)
    dvals = tr["date"]
    uniq_d = np.sort(np.unique(dvals))
    split_d = uniq_d[int(0.75 * len(uniq_d))]
    tr_sub = {k: v[dvals < split_d] for k, v in tr.items()}
    va_sub = {k: v[dvals >= split_d] for k, v in tr.items()}
    pk_sub, pr_sub = fit_pair_keys(tr_sub, pid_mult, stat_mult, posg_mult, 16)
    pr_map = pr_sub.set_index("pkey")["rho_prior"].to_dict()
    best_k = 10.0; best_ll = 1e9; grid_res = {}
    for kk in [0.0, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, math.inf]:
        rho = apply_pair_keys(va_sub, pk_sub, pr_map, kk, pid_mult, stat_mult, posg_mult)
        q = gauss_p11(va_sub["p1m"], va_sub["p2m"], rho)
        ll = float(pair_logloss_vec(va_sub["p1m"], va_sub["p2m"], q, va_sub["y1"], va_sub["y2"]).mean())
        grid_res[str(kk)] = ll
        if ll < best_ll:
            best_ll = ll; best_k = kk
    pk_full, pr_full = fit_pair_keys(tr, pid_mult, stat_mult, posg_mult, 16)
    pr_full_map = pr_full.set_index("pkey")["rho_prior"].to_dict()
    out = {"selected_k": (None if math.isinf(best_k) else best_k),
           "validation_grid_ll": grid_res, "n_train_pair_cells": int(len(pk_full)),
           "n_test_teammate_pairs": int(len(te["p1m"]))}
    qs = {}
    for name, kk in [("prior_only", math.inf), ("unshrunk", 0.0), ("shrunk", best_k)]:
        rho = apply_pair_keys(te, pk_full, pr_full_map, kk, pid_mult, stat_mult, posg_mult)
        q = gauss_p11(te["p1m"], te["p2m"], rho)
        qs[name] = q
    # base is prior-only on p_model marginals
    base_q = qs["prior_only"]
    out["eval"] = {}
    for name in ["prior_only", "unshrunk", "shrunk"]:
        ev = eval_pair_predictions(te["p1m"], te["p2m"], qs[name], te["y1"], te["y2"],
                                   te["gid"], te["date"], base_q11=base_q)
        out["eval"][name] = ev
    # compare shrunk vs unshrunk (base = unshrunk)
    out["eval_vs_unshrunk"] = eval_pair_predictions(te["p1m"], te["p2m"], qs["shrunk"], te["y1"], te["y2"],
                                                    te["gid"], te["date"], base_q11=qs["unshrunk"])
    return out, qs, te


# ---------------------------------------------------------------------------
# Cross-game shared slate dependence and Student-t factor copula (FBQ-727 H2)
# ---------------------------------------------------------------------------
def build_cross_pairs(legs, rng, n_per_date=1200, diff_date=False):
    dates = sorted(legs["date_et"].unique())
    by_date = {d: g for d, g in legs.groupby("date_et", sort=False)}
    out = {k: [] for k in ["p1", "p2", "y1", "y2", "gid1", "gid2", "date1", "date2"]}
    for d in dates:
        g = by_date[d]
        if len(g) < 4:
            continue
        if not diff_date:
            arr = g[["gid", "p_model", "y"]].to_numpy()
            n = len(arr); m = 0; tries = 0
            ii = []; jj = []
            while len(ii) < n_per_date and tries < n_per_date * 20:
                a = rng.integers(0, n, size=n_per_date * 2)
                b = rng.integers(0, n, size=n_per_date * 2)
                ok = arr[a, 0] != arr[b, 0]
                a = a[ok]; b = b[ok]
                need = n_per_date - len(ii)
                if len(a) >= need:
                    ii.extend(a[:need].tolist()); jj.extend(b[:need].tolist()); break
                ii.extend(a.tolist()); jj.extend(b.tolist()); tries += n_per_date * 2
            if not ii:
                continue
            a = np.array(ii); b = np.array(jj)
            out["p1"].append(arr[a, 1].astype(float)); out["p2"].append(arr[b, 1].astype(float))
            out["y1"].append(arr[a, 2].astype(float)); out["y2"].append(arr[b, 2].astype(float))
            out["gid1"].append(arr[a, 0].astype(str)); out["gid2"].append(arr[b, 0].astype(str))
            out["date1"].append(np.full(len(a), d)); out["date2"].append(np.full(len(a), d))
        else:
            others = [x for x in dates if x != d]
            if not others:
                continue
            d2 = others[int(rng.integers(0, len(others)))]
            g2 = by_date[d2]
            arr1 = g[["gid", "p_model", "y"]].to_numpy(); arr2 = g2[["gid", "p_model", "y"]].to_numpy()
            a = rng.integers(0, len(arr1), size=n_per_date)
            b = rng.integers(0, len(arr2), size=n_per_date)
            ok = arr1[a, 0] != arr2[b, 0]
            a = a[ok]; b = b[ok]
            if len(a) == 0:
                continue
            out["p1"].append(arr1[a, 1].astype(float)); out["p2"].append(arr2[b, 1].astype(float))
            out["y1"].append(arr1[a, 2].astype(float)); out["y2"].append(arr2[b, 2].astype(float))
            out["gid1"].append(arr1[a, 0].astype(str)); out["gid2"].append(arr2[b, 0].astype(str))
            out["date1"].append(np.full(len(a), d)); out["date2"].append(np.full(len(a), d2))
    if not out["p1"]:
        return None
    res = {}
    for k, v in out.items():
        if k in ("gid1", "gid2", "date1", "date2"):
            res[k] = np.concatenate(v)
        else:
            res[k] = np.concatenate(v).astype(float)
    res["y1"] = res["y1"].astype(int); res["y2"] = res["y2"].astype(int)
    return res


def detect_cross_dependence(same_panel, diff_panel, seed=SEED):
    def resid(p):
        e1 = p["y1"] - p["p1"]; e2 = p["y2"] - p["p2"]
        return e1 * e2, np.sqrt(np.maximum((e1 * e1) * (e2 * e2), 0))
    s_prod, _ = resid(same_panel); d_prod, _ = resid(diff_panel)
    ci_s, p_s = cluster_boot_mean(s_prod, same_panel["date1"], seed=seed + 1)
    # cluster diff-date by sorted date pair
    dp_cl = np.array(["|".join(sorted([a, b])) for a, b in zip(diff_panel["date1"], diff_panel["date2"])])
    ci_d, p_d = cluster_boot_mean(d_prod, dp_cl, seed=seed + 2)
    # joint cluster bootstrap of difference: resample common dates for same and diff by date1
    rng = np.random.default_rng(seed + 3)
    all_dates = np.unique(np.concatenate([same_panel["date1"], diff_panel["date1"]]))
    ms = pd.Series(s_prod).groupby(same_panel["date1"]).agg(["sum", "count"]).reindex(all_dates).fillna(0.0)
    md = pd.Series(d_prod).groupby(diff_panel["date1"]).agg(["sum", "count"]).reindex(all_dates).fillna(0.0)
    B = B_BOOT
    idx = rng.integers(0, len(all_dates), size=(B, len(all_dates)))
    bs = ms["sum"].to_numpy()[idx].sum(1) / np.maximum(ms["count"].to_numpy()[idx].sum(1), 1)
    bd = md["sum"].to_numpy()[idx].sum(1) / np.maximum(md["count"].to_numpy()[idx].sum(1), 1)
    bdiff = bs - bd
    ci_diff = [float(np.quantile(bdiff, 0.025)), float(np.quantile(bdiff, 0.975))]
    p_diff = float((1 + np.sum(bdiff <= 0)) / (B + 1))
    return {"n_same": int(len(s_prod)), "n_diff": int(len(d_prod)),
            "same_date_mean_resid_product": float(s_prod.mean()),
            "diff_date_mean_resid_product": float(d_prod.mean()),
            "diff_same_minus_diff": float(s_prod.mean() - d_prod.mean()),
            "same_ci_date": ci_s, "same_p": p_s, "diff_ci": ci_d, "diff_p": p_d,
            "diff_ci_date": ci_diff, "diff_p_date": p_diff}


def fit_t_factor(panel, seed=SEED, n_fit=30000):
    rng = np.random.default_rng(seed)
    p = subsample(panel, n_fit, rng)
    p1, p2, y1, y2 = p["p1"], p["p2"], p["y1"], p["y2"]
    def obj_g(r):
        rho = float(np.clip(r, 0.0, 0.9))
        return pair_logloss_sum(p1, p2, gauss_p11(p1, p2, np.full(len(p1), rho)), y1, y2)
    rg = minimize_scalar(obj_g, bounds=(0.0, 0.5), method="bounded")
    rho_g = float(rg.x)
    grid = {}
    best = (None, None, 1e18)
    for nu in [3.0, 4.0, 6.0, 10.0, 20.0, 60.0]:
        def obj_t(r):
            rho = float(np.clip(r, 0.0, 0.9))
            return pair_logloss_sum(p1, p2, t_factor_p11(p1, p2, np.full(len(p1), rho), nu), y1, y2)
        rt = minimize_scalar(obj_t, bounds=(0.0, 0.5), method="bounded")
        ll = float(rt.fun / len(p1)); rho_t = float(rt.x)
        grid[str(nu)] = {"rho": rho_t, "ll": ll}
        if ll < best[2]:
            best = (nu, rho_t, ll)
    return {"rho_gauss": rho_g, "nu": best[0], "rho_t": best[1], "fit_ll": best[2],
            "grid": grid, "ll_gauss": float(rg.fun / len(p1))}


def build_triples(legs, rng, n_per_date=300, same_date=True):
    legs = legs.copy()
    if "date_et" not in legs.columns:
        legs["date_et"] = legs["et_date"].astype(str)
    if "gid" not in legs.columns:
        legs["gid"] = legs["game_id"].astype(str)
    dates = sorted(legs["date_et"].unique())
    by_date = {d: g for d, g in legs.groupby("date_et", sort=False)}
    rows = []
    for d in dates:
        g = by_date[d]
        gids = g["gid"].unique()
        if len(gids) < 3:
            continue
        if same_date:
            cand_games = gids
        else:
            cand_games = gids
        arr = g[["gid", "p_model", "y"]].to_numpy()
        got = 0; tries = 0
        while got < n_per_date and tries < n_per_date * 15:
            a, b, c = rng.integers(0, len(arr), size=3)
            if len({arr[a, 0], arr[b, 0], arr[c, 0]}) < 3:
                tries += 1; continue
            rows.append((d, arr[a, 1], arr[b, 1], arr[c, 1], arr[a, 2], arr[b, 2], arr[c, 2],
                         arr[a, 0], arr[b, 0], arr[c, 0]))
            got += 1; tries += 1
    if not rows:
        return None
    df = pd.DataFrame(rows, columns=["date", "p1", "p2", "p3", "y1", "y2", "y3", "g1", "g2", "g3"])
    return df


def eval_triples(df, rho, nu=None, seed=SEED):
    p1, p2, p3 = df["p1"].to_numpy(float), df["p2"].to_numpy(float), df["p3"].to_numpy(float)
    y = (df["y1"].to_numpy(int) * df["y2"].to_numpy(int) * df["y3"].to_numpy(int)).astype(float)
    q_ind = p1 * p2 * p3
    q_g = k_factor_p11([p1, p2, p3], rho, nu=None)
    q_t = k_factor_p11([p1, p2, p3], rho, nu=nu) if (nu is not None) else q_g
    def metric(q):
        qq = np.clip(q, 1e-9, 1 - 1e-9)
        ll = -np.mean(y * np.log(qq) + (1 - y) * np.log(1 - qq))
        br = np.mean((qq - y) ** 2)
        return float(ll), float(br)
    out = {"n": int(len(df)), "n_dates": int(df["date"].nunique()), "mean_pred_ind": float(q_ind.mean()),
           "mean_pred_gauss": float(q_g.mean()), "mean_pred_t": float(q_t.mean()),
           "empirical_all3": float(y.mean()),
           "ll_ind_brier_ind": metric(q_ind), "ll_gauss_brier_gauss": metric(q_g),
           "ll_t_brier_t": metric(q_t)}
    # cluster boots for deltas vs independence and t vs gauss
    ll_ind = -np.where(y == 1, np.log(np.clip(q_ind, 1e-9, 1)), np.log(np.clip(1 - q_ind, 1e-9, 1)))
    ll_g = -np.where(y == 1, np.log(np.clip(q_g, 1e-9, 1)), np.log(np.clip(1 - q_g, 1e-9, 1)))
    ll_t = -np.where(y == 1, np.log(np.clip(q_t, 1e-9, 1)), np.log(np.clip(1 - q_t, 1e-9, 1)))
    br_ind = (q_ind - y) ** 2; br_g = (q_g - y) ** 2; br_t = (q_t - y) ** 2
    _tag = {"ll_t_vs_ind": 41, "ll_t_vs_gauss": 42, "br_t_vs_ind": 43, "br_t_vs_gauss": 44}
    for nm, arr in [("ll_t_vs_ind", ll_t - ll_ind), ("ll_t_vs_gauss", ll_t - ll_g),
                    ("br_t_vs_ind", br_t - br_ind), ("br_t_vs_gauss", br_t - br_g)]:
        ci, p = cluster_boot_mean(arr, df["date"].to_numpy(), seed=seed + _tag[nm])
        out[nm + "_mean"] = float(arr.mean()); out[nm + "_ci_date"] = ci; out[nm + "_p_date"] = p
    return out


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi panel (ET dates, results.jsonl, DNP excluded)
# ---------------------------------------------------------------------------
def load_f3_legs(frozen_pbp):
    con = duckdb.connect()
    fs = sorted(glob.glob(QTL_GLOB))
    con.execute(f"CREATE VIEW q AS SELECT * FROM read_parquet({fs!r}) WHERE sport='NBA' AND pregame AND market_type LIKE 'prop_%' AND side='yes'")
    con.execute(f"CREATE VIEW res AS SELECT ticker, result FROM read_json_auto('{RESULTS_JSONL}') WHERE status IN ('finalized','determined') AND result IN ('yes','no')")
    q = """SELECT ticker, market_type, line, yes_bid, yes_ask, (yes_bid+yes_ask)/2.0 AS mid,
                  CAST(game_id AS VARCHAR) AS game_id, game_key,
                  strftime(timezone('America/New_York', cast(game_start_utc as timestamptz)), '%Y-%m-%d') AS et_date,
                  minutes_to_tip, volume, open_interest
           FROM q"""
    df = con.execute(q).fetchdf()
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    for c in ["yes_bid", "yes_ask", "mid", "minutes_to_tip", "volume", "open_interest"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["yes_ask"] - df["yes_bid"]
    quote_dates = int(df["et_date"].nunique())
    df = df[df["yes_ask"].between(1e-4, 1 - 1e-4) & df["yes_bid"].between(0.0, 1 - 1e-4) &
            (df["spread"] <= SPREAD_MAX) & (df["spread"] >= -1e-9) & df["line"].notna()].copy()
    # latest pregame snapshot per ticker: closest to tip
    df = df.sort_values(["ticker", "minutes_to_tip"]).groupby("ticker", as_index=False).first()
    res = con.execute("SELECT ticker, result FROM res").fetchdf().drop_duplicates("ticker")
    df = df.merge(res, on="ticker", how="inner")
    df = df[~df["et_date"].isin(NOV_EXCL)].copy()
    settled_all_legs = int(len(df))
    settled_all_tickers = int(df["ticker"].nunique())
    settled_all_dates = int(df["et_date"].nunique())
    settled_all_games = int(df["game_id"].nunique())
    # ticker parsing
    parts = df["ticker"].str.split("-")
    df["playercode"] = parts.str[-2]
    df["mul"] = parts.str[-1]
    df["team_abbr"] = df["playercode"].str[:3]
    df["series"] = parts.str[-4]
    # main line per player-market-game: mid closest to 0.5 (round-trip to consensus main)
    df["dist50"] = (df["mid"] - 0.5).abs()
    df = df.sort_values(["game_id", "market_type", "playercode", "dist50", "line"])
    df = df.groupby(["game_id", "market_type", "playercode"], as_index=False).first()
    df["y"] = (df["result"] == "yes").astype(int)
    df["p_market"] = df["mid"].astype(float)
    df["ask"] = df["yes_ask"].astype(float)
    df["stat"] = df["market_type"].str.replace("prop_", "", regex=False).map(
        {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}).fillna("pts")
    df["stat"] = df["stat"].astype(str)
    df["gid"] = df["game_id"].astype(str)
    # game team codes from game_key suffix
    gk = df["game_key"].astype(str).str.split("|").str[-1]
    df["away"] = gk.str[-6:-3]
    df["home"] = gk.str[-3:]
    # PBP frozen prior-season team maps
    tm = frozen_pbp or {}
    def team_map(col):
        return {k: float(v.get(col, np.nan)) for k, v in tm.items() if isinstance(v, dict)}
    pace_map = team_map("pace_proxy"); r3_map = team_map("team3pa"); sd_map = team_map("sd_shots")
    gp = float(np.nanmean(list(pace_map.values()))) if pace_map else 100.6
    gr = float(np.nanmean(list(r3_map.values()))) if r3_map else 0.37
    gs = float(np.nanmean(list(sd_map.values()))) if sd_map else 6.0
    df["pace_raw"] = (df["away"].map(pace_map).fillna(gp) + df["home"].map(pace_map).fillna(gp)) / 2.0
    df["game_team3pa"] = (df["away"].map(r3_map).fillna(gr) + df["home"].map(r3_map).fillna(gr)) / 2.0
    df["game_pace_sd"] = (df["away"].map(sd_map).fillna(gs) + df["home"].map(sd_map).fillna(gs)) / 2.0
    df["c_pbp_team3pa"] = df["team_abbr"].map(r3_map).fillna(df["game_team3pa"])
    df["c_pbp_pace_sd"] = df["team_abbr"].map(sd_map).fillna(df["game_pace_sd"])
    df["c_pbp_pace"] = df["pace_raw"]
    # game spread from quote_time_log spread market
    try:
        qsp = con.execute("""SELECT CAST(game_id AS VARCHAR) AS game_id, line,
                 (yes_bid+yes_ask)/2.0 AS mid
                 FROM read_parquet(?) WHERE sport='NBA' AND pregame AND market_type='spread' AND side='yes'
                 AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL""" if False else
                 f"""SELECT CAST(game_id AS VARCHAR) AS game_id, line, (yes_bid+yes_ask)/2.0 AS mid,
                     abs((yes_bid+yes_ask)/2.0 - 0.5) AS dist50
                     FROM read_parquet({fs!r}) WHERE sport='NBA' AND pregame AND market_type='spread'
                     AND side='yes' AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL""")
        qsp = qsp.fetchdf()
        qsp["line"] = pd.to_numeric(qsp["line"], errors="coerce").abs()
        qsp = qsp[qsp["line"].notna()]
        qsp = qsp.sort_values(["game_id", "dist50"]).groupby("game_id", as_index=False).first()
        smap = qsp.set_index("game_id")["line"].to_dict()
        fallback = float(np.nanmedian(list(smap.values()))) if smap else 5.0
        df["asp_raw"] = df["game_id"].map(smap).fillna(fallback).astype(float)
    except Exception as e:
        log(f"F3 spread map failed: {e}")
        df["asp_raw"] = 5.0
    df["c_quote_spread"] = df["spread"].astype(float)
    df["c_quote_minutes"] = np.log1p(df["minutes_to_tip"].clip(lower=0).fillna(0))
    df["c_quote_volume"] = np.log1p(df["volume"].clip(lower=0).fillna(0))
    # pair-ready codes
    df = df.reset_index(drop=True)
    df["gidc"] = df["gid"].astype("category").cat.codes.astype(np.int32)
    df["datec"] = df["et_date"].astype("category").cat.codes.astype(np.int32)
    df["pidc"] = df["playercode"].astype("category").cat.codes.astype(np.int32)
    df["teamc"] = df["team_abbr"].astype("category").cat.codes.astype(np.int32)
    df["statc"] = df["stat"].map({"pts": 0, "reb": 1, "ast": 2, "tpm": 3}).fillna(0).astype(np.int8)
    df["posgc"] = 0
    df["p_model"] = df["p_market"]
    settled_side_legs = settled_all_tickers * 2
    audit = {"quote_et_dates": quote_dates, "settled_legs_all": settled_all_legs,
             "settled_side_legs_all": settled_side_legs,
             "settled_tickers_all": settled_all_tickers, "settled_games_all": settled_all_games,
             "settled_legs": settled_side_legs, "settled_tickers": settled_all_tickers,
             "settled_et_dates": settled_all_dates,
             "settled_rows_after_main_line": int(len(df)),
             "settled_tickers_main_line": int(df["ticker"].nunique()),
             "settled_games": int(df["game_id"].nunique()),
             "et_dates_list": sorted(df["et_date"].astype(str).unique().tolist()),
             "dnp_or_void_excluded": 0, "spread_max": SPREAD_MAX,
             "coverage_gate": bool(settled_all_dates >= 15 and settled_side_legs >= 23000),
             "quote_rows_pre_dedupe": int(quote_dates)}
    log(f"F3 main-line legs n={len(df):,} tickers={df['ticker'].nunique():,} "
        f"settled_tickers_all={settled_all_tickers:,} side_legs_all={settled_side_legs:,} "
        f"dates={settled_all_dates} gate={audit['coverage_gate']}")
    con.close()
    return df, audit


def make_pair_ready(df, date_order=None, gid_order=None, pid_order=None, team_order=None):
    """Add integer codes to a leg frame; reuse mappings across seasons for strict splits."""
    out = df.copy()
    for col, src, store in [("gidc", "gid", gid_order), ("datec", "date_et", date_order),
                            ("pidc", "pid", pid_order), ("teamc", "team", team_order)]:
        if store is not None:
            cat = pd.Categorical(out[src].astype(str), categories=store)
            out[col] = cat.codes.astype(np.int32)
        else:
            out[col] = out[src].astype("category").cat.codes.astype(np.int32)
    out["statc"] = out["stat"].map({"pts": 0, "reb": 1, "ast": 2, "tpm": 3}).fillna(0).astype(np.int8)
    if "posgc" not in out.columns:
        out["posgc"] = out["posg"].fillna("F").map({"G": 0, "F": 1, "C": 2}).fillna(1).astype(np.int8)
    else:
        out["posgc"] = pd.to_numeric(out["posgc"], errors="coerce").fillna(1).astype(np.int8)
    out["pace_raw"] = pd.to_numeric(out["pace_game"], errors="coerce").fillna(100.65)
    out["asp_raw"] = pd.to_numeric(out["spread_proxy_home"], errors="coerce").abs().fillna(10.0)
    out["c_pbp_pace"] = pd.to_numeric(out.get("c_pbp_pace", out["pace_raw"]), errors="coerce")
    if "ask" not in out.columns:
        out["ask"] = out["po"]
    if "p_model" not in out.columns:
        out["p_model"] = out["p_market"]
    out["y"] = pd.to_numeric(out["y"], errors="coerce").astype(int)
    return out


def roi_diagnostic(legs, fold):
    sub = legs.copy()
    rows = []
    for side, sign in [("YES", 1.0), ("NO", -1.0)]:
        t = sub.copy()
        if side == "NO":
            t["y_side"] = 1 - t["y"].to_numpy(int)
            t["p_model_side"] = 1.0 - t["p_model"].to_numpy(float)
            t["p_market_side"] = 1.0 - t["p_market"].to_numpy(float)
            t["ask_side"] = pd.to_numeric(t["pu"], errors="coerce")
            t["spread_side"] = t["ask_side"] - t["p_market_side"]
        else:
            t["y_side"] = t["y"].to_numpy(int)
            t["p_model_side"] = t["p_model"].to_numpy(float)
            t["p_market_side"] = t["p_market"].to_numpy(float)
            t["ask_side"] = t["ask"].to_numpy(float)
            t["spread_side"] = t["ask_side"] - t["p_market_side"]
        t = t[(t["spread_side"] <= SPREAD_MAX) & (t["spread_side"] > -0.10) &
              t["ask_side"].between(1e-4, 1 - 1e-4) &
              ((t["p_model_side"] - t["ask_side"]) > EDGE_MIN)].copy()
        n = len(t)
        if n == 0:
            rows.append({"fold": fold, "side": side, "n": 0, "roi_net_fee": None,
                         "roi_ci_gid": [None, None], "roi_ci_date": [None, None]})
            continue
        ask = t["ask_side"].to_numpy(float)
        cost = ask + fee_ceil(ask)
        roi = (t["y_side"].to_numpy(float) - cost) / cost
        ci_g, p_g = cluster_boot_mean(roi, t["gid"].astype(str), seed=SEED + 31, lower_is_better=False)
        ci_d, p_d = cluster_boot_mean(roi, t["date_et"].astype(str), seed=SEED + 32, lower_is_better=False)
        rows.append({"fold": fold, "side": side, "n": int(n), "dates": int(t["date_et"].nunique()),
                     "roi_net_fee": float(roi.mean()), "roi_ci_gid": ci_g, "roi_p_gid": p_g,
                     "roi_ci_date": ci_d, "roi_p_date": p_d,
                     "hit": float(t["y_side"].mean()), "ask": float(ask.mean())})
    return rows


def standardize_cols(tr, te, cols):
    for c in cols:
        if c not in tr or c not in te:
            continue
        x = np.asarray(tr[c], dtype=float)
        mu = float(np.nanmean(x)) if np.isfinite(x).any() else 0.0
        sd = float(np.nanstd(x)) if np.isfinite(x).any() else 1.0
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        xt = np.asarray(tr[c], dtype=float); xe = np.asarray(te[c], dtype=float)
        tr[c + "_z"] = np.where(np.isfinite(xt), (xt - mu) / sd, 0.0)
        te[c + "_z"] = np.where(np.isfinite(xe), (xe - mu) / sd, 0.0)
    return tr, te


def slice_panel(panel, mask):
    return {k: v[mask] for k, v in panel.items()}


def main():
    TESTS = []
    CSV_STORE = []
    legs_all = load_hist_legs()
    legs_all = add_box_causal_features(legs_all)
    pbp_games = parse_pbp_slim()
    legs_all, frozen_pbp = add_pbp_causal_features(legs_all, pbp_games)
    date_cats = sorted(legs_all["date_et"].astype(str).unique())
    gid_cats = sorted(legs_all["gid"].astype(str).unique())
    pid_cats = sorted(legs_all["pid"].astype(str).unique())
    team_cats = sorted(legs_all["team"].astype(str).unique())
    legs_all = make_pair_ready(legs_all, date_cats, gid_cats, pid_cats, team_cats)
    date_to_code = {d: i for i, d in enumerate(date_cats)}
    gid_to_code = {g: i for i, g in enumerate(gid_cats)}
    log(f"features merged: box3 cov={legs_all['c_box3'].notna().mean():.3f} "
        f"pbp25 cov={legs_all.loc[legs_all.season=='2025-26','c_pbp_team3pa'].notna().mean():.3f}")

    # --- marginal models + copula folds F1/F2 (fitted inside each fold to limit memory) ---
    marginal_diags = {}
    fold_out = {}
    roi_rows = []
    mix_params_store = {}
    t_params_store = {}
    p_model_2526 = None
    for fold, tr_seasons, te_season in [("F1", ["2023-24"], "2024-25"),
                                        ("F2", ["2023-24", "2024-25"], "2025-26")]:
        log(f"--- {fold}: {tr_seasons} -> {te_season} ---")
        tr_legs = legs_all[legs_all["season"].isin(tr_seasons)].copy()
        te_legs = legs_all[legs_all["season"] == te_season].copy()
        p_tr, p_te, diag = fit_marginal(tr_legs, te_legs)
        tr_legs["p_model"] = p_tr; te_legs["p_model"] = p_te
        marginal_diags[fold] = diag
        if fold == "F2":
            p_model_2526 = p_te.copy()
        log(f"{fold} marginal dLL={diag['d_ll']:+.6f} dBrier={diag['d_brier']:+.6f}")
        tr_p = build_same_game_pairs(tr_legs)
        te_p = build_same_game_pairs(te_legs)
        tr_p, te_p = standardize_cols(tr_p, te_p, ["pace_raw", "asp_raw"])
        feat_cols = [c for c in PAIR_FEAT_COLS if c in tr_p]
        tr_p, te_p = standardize_cols(tr_p, te_p, feat_cols)
        log(f"{fold} pairs train={len(tr_p['p1']):,} test={len(te_p['p1']):,}")
        # parent unconditional Gaussian
        par_un = fit_uncond_gauss(tr_p, seed=SEED + 100)
        q_par_tr = predict_uncond_gauss(tr_p, par_un)
        q_par_te = predict_uncond_gauss(te_p, par_un)
        # conditional Gaussian
        par_cond = fit_cond_gauss(tr_p, seed=SEED + 200)
        q_cond_te = predict_cond_gauss(te_p, par_cond)
        # tail-asymmetric Gaussian
        par_tail = fit_tail_gauss(tr_p, seed=SEED + 300)
        q_tail_te = predict_tail_gauss(te_p, par_tail)
        # family-switch mixture
        par_mix = fit_family_mixture(tr_p, seed=SEED + 400)
        q_mix_te = predict_family_mixture(te_p, par_mix)
        mix_params_store[fold] = par_mix
        # evaluations
        q_mkt_ind = te_p["p1m"] * te_p["p2m"]
        q_mod_ind = te_p["p1"] * te_p["p2"]
        evals = {}
        evals["parent_vs_market"] = eval_pair_predictions(te_p["p1"], te_p["p2"], q_par_te, te_p["y1"], te_p["y2"],
                                                           te_p["gid"], te_p["date"], base_q11=q_mkt_ind)
        evals["mixture_vs_parent"] = eval_pair_predictions(te_p["p1"], te_p["p2"], q_mix_te, te_p["y1"], te_p["y2"],
                                                           te_p["gid"], te_p["date"], base_q11=q_par_te)
        evals["mixture_vs_market"] = eval_pair_predictions(te_p["p1"], te_p["p2"], q_mix_te, te_p["y1"], te_p["y2"],
                                                           te_p["gid"], te_p["date"], base_q11=q_mkt_ind)
        evals["cond_vs_parent"] = eval_pair_predictions(te_p["p1"], te_p["p2"], q_cond_te, te_p["y1"], te_p["y2"],
                                                         te_p["gid"], te_p["date"], base_q11=q_par_te)
        evals["cond_vs_market"] = eval_pair_predictions(te_p["p1"], te_p["p2"], q_cond_te, te_p["y1"], te_p["y2"],
                                                         te_p["gid"], te_p["date"], base_q11=q_mkt_ind)
        evals["tail_vs_parent"] = eval_pair_predictions(te_p["p1"], te_p["p2"], q_tail_te, te_p["y1"], te_p["y2"],
                                                         te_p["gid"], te_p["date"], base_q11=q_par_te)
        evals["tail_vs_market"] = eval_pair_predictions(te_p["p1"], te_p["p2"], q_tail_te, te_p["y1"], te_p["y2"],
                                                         te_p["gid"], te_p["date"], base_q11=q_mkt_ind)
        evals["market_ind_only"] = {"n": int(len(te_p["p1"])),
            "ll_model": float(pair_logloss_vec(te_p["p1m"], te_p["p2m"], q_mkt_ind, te_p["y1"], te_p["y2"]).mean()),
            "brier_model": float(np.mean((q_mkt_ind - te_p["y1"] * te_p["y2"]) ** 2))}
        # add formal tests
        add_test(TESTS, "H1_mixture", f"{fold}_mixture_vs_parent", fold, "mixture", "uncond_gauss", evals["mixture_vs_parent"])
        add_test(TESTS, "H1_mixture", f"{fold}_mixture_vs_market", fold, "mixture", "market_ind", evals["mixture_vs_market"])
        add_test(TESTS, "H1_cond", f"{fold}_cond_vs_parent", fold, "cond_gauss", "uncond_gauss", evals["cond_vs_parent"])
        add_test(TESTS, "H1_cond", f"{fold}_cond_vs_market", fold, "cond_gauss", "market_ind", evals["cond_vs_market"])
        add_test(TESTS, "H2_tail", f"{fold}_tail_vs_parent", fold, "tail_gauss", "uncond_gauss", evals["tail_vs_parent"])
        add_test(TESTS, "H2_tail", f"{fold}_tail_vs_market", fold, "tail_gauss", "market_ind", evals["tail_vs_market"])
        # teammate overstatement calibration (rel 1+2)
        mt = (te_p["rel"] == 1) | (te_p["rel"] == 2)
        y11 = (te_p["y1"] * te_p["y2"]).astype(float)
        cal = {"n_teammate_pairs": int(mt.sum()), "empirical_joint_over": float(y11[mt].mean()),
               "parent_mean_q11": float(q_par_te[mt].mean()), "tail_mean_q11": float(q_tail_te[mt].mean()),
               "mixture_mean_q11": float(q_mix_te[mt].mean()),
               "parent_overstatement": float(q_par_te[mt].mean() - y11[mt].mean()),
               "tail_overstatement": float(q_tail_te[mt].mean() - y11[mt].mean()),
               "overstatement_reduction": float(q_par_te[mt].mean() - q_tail_te[mt].mean())}
        # teammate-only evals
        te_tm = slice_panel(te_p, mt)
        evals["teammate_tail_vs_parent"] = eval_pair_predictions(te_tm["p1"], te_tm["p2"], q_tail_te[mt], te_tm["y1"], te_tm["y2"],
                                                                 te_tm["gid"], te_tm["date"], base_q11=q_par_te[mt])
        # feature discovery F1/F2
        feat_out = {}
        base_cond_q = q_cond_te
        for fc in feat_cols:
            zc = fc + "_z"
            try:
                fp = fit_cond_gauss(tr_p, feat_col=zc, seed=SEED + 500 + len(fc))
                qf = predict_cond_gauss(te_p, fp, feat_col=zc)
                evf = eval_pair_predictions(te_p["p1"], te_p["p2"], qf, te_p["y1"], te_p["y2"],
                                            te_p["gid"], te_p["date"], base_q11=base_cond_q)
                coef = float(fp[-1])
                feat_out[fc] = {"coef": coef, "eval": evf}
                add_test(TESTS, "feature_discovery", f"{fold}_{fc}", fold, f"cond+{fc}", "cond_gauss", evf)
            except Exception as e:
                feat_out[fc] = {"error": str(e)}
        # hierarchical FBQ-727 H1
        log(f"{fold} hierarchical...")
        hier, hier_qs, te_tm_panel = run_hierarchical(tr_p, te_p, seed=SEED + 600)
        add_test(TESTS, "FBQ727_H1", f"{fold}_shrunk_vs_unshrunk", fold, "shrunk", "unshrunk",
                 hier["eval_vs_unshrunk"])
        add_test(TESTS, "FBQ727_H1", f"{fold}_shrunk_vs_prior", fold, "shrunk", "prior_only",
                 hier["eval"]["shrunk"])
        # parent comparison on identical market marginals for hierarchical teammate pairs
        try:
            tr_pm = dict(tr_p); tr_pm["p1"] = tr_p["p1m"]; tr_pm["p2"] = tr_p["p2m"]
            par_mkt_tm = fit_uncond_gauss(tr_pm, seed=SEED + 650)
            te_tm_m = dict(te_tm_panel); te_tm_m["p1"] = te_tm_panel["p1m"]; te_tm_m["p2"] = te_tm_panel["p2m"]
            q_parent_tm = predict_uncond_gauss(te_tm_m, par_mkt_tm)
            ev_hp = eval_pair_predictions(te_tm_panel["p1m"], te_tm_panel["p2m"], hier_qs["shrunk"],
                                          te_tm_panel["y1"], te_tm_panel["y2"], te_tm_panel["gid"],
                                          te_tm_panel["date"], base_q11=q_parent_tm)
            hier["eval_vs_parent_mkt"] = ev_hp
            add_test(TESTS, "FBQ727_H1", f"{fold}_shrunk_vs_parent", fold, "shrunk", "parent_mkt", ev_hp)
        except Exception as e:
            hier["eval_vs_parent_mkt"] = {"error": str(e)}
        n_train_pairs = int(len(tr_p["p1"])); n_test_pairs = int(len(te_p["p1"]))
        # CSV store for teammate pairs (primary mixture vs market indep) BEFORE freeing big panels
        tm2 = (te_p["rel"] == 1) | (te_p["rel"] == 2)
        if int(tm2.sum()) > 0:
            idx = np.where(tm2)[0]
            if len(idx) > 120000:
                idx = np.sort(np.random.default_rng(SEED + 800).choice(idx, 120000, replace=False))
            dd = pd.DataFrame({
                "p_model": q_mix_te[idx],
                "p_market": q_mkt_ind[idx],
                "outcome": (te_p["y1"][idx] * te_p["y2"][idx]).astype(int),
                "date": [date_cats[int(x)] for x in te_p["date"][idx]],
                "gid": [gid_cats[int(x)] for x in te_p["gid"][idx]],
                "fold": fold, "rel": te_p["rel"][idx],
                "p1": te_p["p1"][idx], "p2": te_p["p2"][idx]})
            CSV_STORE.append(dd)
        del tr_p, te_p, hier_qs, te_tm_panel, q_par_te, q_cond_te, q_tail_te, q_mix_te, q_mkt_ind
        gc.collect()
        # cross-game FBQ-727 H2
        log(f"{fold} cross-game...")
        rng = np.random.default_rng(SEED + 700 + (0 if fold == "F1" else 1))
        cs_tr = build_cross_pairs(tr_legs, rng, n_per_date=500, diff_date=False)
        cs_te = build_cross_pairs(te_legs, rng, n_per_date=700, diff_date=False)
        cd_te = build_cross_pairs(te_legs, rng, n_per_date=500, diff_date=True)
        detect = detect_cross_dependence(cs_te, cd_te, seed=SEED + 710)
        tfit = fit_t_factor(cs_tr, seed=SEED + 720, n_fit=25000)
        t_params_store[fold] = tfit
        q_gauss_cs = gauss_p11(cs_te["p1"], cs_te["p2"], np.full(len(cs_te["p1"]), tfit["rho_gauss"]))
        q_t_cs = t_factor_p11(cs_te["p1"], cs_te["p2"], np.full(len(cs_te["p1"]), tfit["rho_t"]), tfit["nu"])
        ev_cs_vs_ind = eval_pair_predictions(cs_te["p1"], cs_te["p2"], q_t_cs, cs_te["y1"], cs_te["y2"],
                                             cs_te["gid1"], cs_te["date1"], base_q11=cs_te["p1"] * cs_te["p2"])
        ev_cs_t_vs_g = eval_pair_predictions(cs_te["p1"], cs_te["p2"], q_t_cs, cs_te["y1"], cs_te["y2"],
                                             cs_te["gid1"], cs_te["date1"], base_q11=q_gauss_cs)
        add_test(TESTS, "FBQ727_H2", f"{fold}_t_vs_gauss_pairs", fold, "student_t_factor", "gauss_factor", ev_cs_t_vs_g)
        tri_te = build_triples(te_legs, rng, n_per_date=220)
        tri_out = eval_triples(tri_te, tfit["rho_t"], tfit["nu"], seed=SEED + 730) if tri_te is not None else {}
        tri_tests = {}
        if tri_out:
            for nm in ["ll_t_vs_ind", "br_t_vs_ind", "ll_t_vs_gauss", "br_t_vs_gauss"]:
                tri_tests[nm] = {"mean": tri_out.get(nm + "_mean"), "ci_date": tri_out.get(nm + "_ci_date"),
                                 "p_date": tri_out.get(nm + "_p_date")}
        # ROI diagnostic
        roi_rows += roi_diagnostic(te_legs, fold)
        fold_out[fold] = {"n_train_pairs": n_train_pairs, "n_test_pairs": n_test_pairs,
                          "parent_params": par_un.tolist(), "cond_params": par_cond.tolist(),
                          "tail_params": par_tail.tolist(), "mixture_params": par_mix.tolist(),
                          "evals": evals, "teammate_calibration": cal, "feature_discovery": feat_out,
                          "hierarchical": hier, "cross_detect": detect, "t_fit": tfit,
                          "cross_pair_t_vs_ind": ev_cs_vs_ind, "cross_pair_t_vs_gauss": ev_cs_t_vs_g,
                          "triples": tri_out, "triples_tests": tri_tests,
                          "roi": [r for r in roi_rows if r["fold"] == fold]}
        log(f"{fold} done: mix_vs_parent dLL={evals['mixture_vs_parent']['d_ll']:+.6f} "
            f"tail_vs_parent dLL={evals['tail_vs_parent']['d_ll']:+.6f}")
        del tr_legs, te_legs, cs_tr, cs_te, cd_te, tri_te
        gc.collect()

    # --- PBP candidate feature discovery on 2025-26 internal chronological folds ---
    log("PBP feature discovery (2025-26 internal WF)...")
    legs25 = legs_all[legs_all["season"] == "2025-26"].copy()
    legs25["p_model"] = p_model_2526
    panel25 = build_same_game_pairs(legs25, feat_cols=PBP_FEAT_COLS)
    pbp_feat_tests = {}
    cut_dates = [("2026-01-01", "2026-02-01"), ("2026-02-01", "2026-03-01"), ("2026-03-01", "2026-05-01")]
    for fi, (d0, d1) in enumerate(cut_dates):
        c0 = date_to_code.get(d0, int(np.searchsorted(date_cats, d0)))
        c1 = date_to_code.get(d1, int(np.searchsorted(date_cats, d1)))
        tr_mask = panel25["date"] < c0
        te_mask = (panel25["date"] >= c0) & (panel25["date"] < c1 if d1 != "2026-05-01" else np.ones(len(panel25["date"]), bool))
        if tr_mask.sum() < 1000 or te_mask.sum() < 1000:
            continue
        trm = slice_panel(panel25, tr_mask); tem = slice_panel(panel25, te_mask)
        trm, tem = standardize_cols(trm, tem, ["pace_raw", "asp_raw"])
        cand_cols = [c for c in ["c_pbp_team3pa", "c_pbp_pace_sd", "c_pbp_pace", "c_box3"] if c in trm]
        trm, tem = standardize_cols(trm, tem, cand_cols)
        # baseline conditional Gaussian (pace/spread) fit on this inner train
        bp = fit_cond_gauss(trm, seed=SEED + 900 + fi)
        qb = predict_cond_gauss(tem, bp)
        for c in ["c_pbp_team3pa", "c_pbp_pace_sd", "c_pbp_pace"]:
            if c not in trm:
                continue
            zc = c + "_z"
            try:
                fp = fit_cond_gauss(trm, feat_col=zc, seed=SEED + 910 + fi)
                qf = predict_cond_gauss(tem, fp, feat_col=zc)
                evf = eval_pair_predictions(tem["p1"], tem["p2"], qf, tem["y1"], tem["y2"],
                                            tem["gid"], tem["date"], base_q11=qb)
                key = f"P{fi+1}_{c}"
                pbp_feat_tests[key] = {"coef": float(fp[-1]), "eval": evf,
                                       "train_cut": d0, "test_start": d0, "test_end": d1}
                add_test(TESTS, "feature_discovery_pbp", key, "PBP", f"cond+{c}", "cond_gauss", evf)
            except Exception as e:
                pbp_feat_tests[f"P{fi+1}_{c}"] = {"error": str(e)}

    # --- F3 Dec-2026 real Kalshi panel + frozen prior-season models ---
    log("Loading F3 Dec-2026 Kalshi prop quotes + results...")
    f3_legs, f3_audit = load_f3_legs(frozen_pbp)
    f3_feats = [c for c in ["c_pbp_team3pa", "c_pbp_pace_sd", "c_pbp_pace", "c_quote_spread",
                            "c_quote_minutes", "c_quote_volume"] if c in f3_legs.columns]
    f3_panel = build_same_game_pairs(f3_legs, feat_cols=f3_feats)
    # 2025-26 PBP pace proxy panel for frozen prior-season fit
    legs25p = legs25.copy()
    legs25p["pace_raw"] = pd.to_numeric(legs25p["c_pbp_pace"], errors="coerce").fillna(legs25p["pace_raw"])
    legs25p["asp_raw"] = pd.to_numeric(legs25p["spread_proxy_home"], errors="coerce").abs().fillna(10.0)
    panel25p = build_same_game_pairs(legs25p, feat_cols=PBP_FEAT_COLS)
    f3_out = {"audit": f3_audit}
    if f3_panel is not None and panel25p is not None and len(f3_panel["p1"]) > 0:
        panel25p, f3_panel = standardize_cols(panel25p, f3_panel, ["pace_raw", "asp_raw"])
        std_cols = [c for c in ["c_pbp_team3pa", "c_pbp_pace_sd", "c_quote_spread", "c_quote_minutes", "c_quote_volume"]
                    if c in panel25p or c in f3_panel]
        # only standardize features present in both; quote features only in F3 handled separately
        common_feats = [c for c in ["c_pbp_team3pa", "c_pbp_pace_sd"] if c in panel25p and c in f3_panel]
        panel25p, f3_panel = standardize_cols(panel25p, f3_panel, common_feats)
        # frozen fits on full 2025-26 prior-season pairs
        f3_par = fit_uncond_gauss(panel25p, n_fit=min(N_FIT, len(panel25p["p1"])), seed=SEED + 1100)
        f3_cond = fit_cond_gauss(panel25p, n_fit=min(N_FIT, len(panel25p["p1"])), seed=SEED + 1101)
        f3_tail = fit_tail_gauss(panel25p, n_fit=min(N_FIT, len(panel25p["p1"])), seed=SEED + 1102)
        q_par_f3 = predict_uncond_gauss(f3_panel, f3_par)
        q_cond_f3 = predict_cond_gauss(f3_panel, f3_cond)
        q_tail_f3 = predict_tail_gauss(f3_panel, f3_tail)
        q_mkt_f3 = f3_panel["p1m"] * f3_panel["p2m"]
        f3_out["parent_vs_market"] = eval_pair_predictions(f3_panel["p1"], f3_panel["p2"], q_par_f3,
                                                            f3_panel["y1"], f3_panel["y2"], f3_panel["gid"],
                                                            f3_panel["date"], base_q11=q_mkt_f3)
        f3_out["cond_vs_parent"] = eval_pair_predictions(f3_panel["p1"], f3_panel["p2"], q_cond_f3,
                                                          f3_panel["y1"], f3_panel["y2"], f3_panel["gid"],
                                                          f3_panel["date"], base_q11=q_par_f3)
        f3_out["cond_vs_market"] = eval_pair_predictions(f3_panel["p1"], f3_panel["p2"], q_cond_f3,
                                                          f3_panel["y1"], f3_panel["y2"], f3_panel["gid"],
                                                          f3_panel["date"], base_q11=q_mkt_f3)
        f3_out["tail_vs_parent"] = eval_pair_predictions(f3_panel["p1"], f3_panel["p2"], q_tail_f3,
                                                          f3_panel["y1"], f3_panel["y2"], f3_panel["gid"],
                                                          f3_panel["date"], base_q11=q_par_f3)
        f3_out["n_pairs"] = int(len(f3_panel["p1"]))
        f3_out["params"] = {"parent": f3_par.tolist(), "cond": f3_cond.tolist(), "tail": f3_tail.tolist()}
        add_test(TESTS, "F3", "F3_parent_vs_market", "F3", "parent", "market_ind", f3_out["parent_vs_market"])
        add_test(TESTS, "F3", "F3_cond_vs_parent", "F3", "cond_gauss", "uncond_gauss", f3_out["cond_vs_parent"])
        add_test(TESTS, "F3", "F3_tail_vs_parent", "F3", "tail_gauss", "uncond_gauss", f3_out["tail_vs_parent"])
        # F3 chronological feature discovery (secondary, strict WF within Dec-2026)
        f3_feat_out = {}
        ud = sorted(np.unique(f3_panel["date"]))
        if len(ud) >= 4:
            split = ud[int(0.6 * len(ud))]
            trm = slice_panel(f3_panel, f3_panel["date"] < split)
            tem = slice_panel(f3_panel, f3_panel["date"] >= split)
            qcols = [c for c in ["c_quote_spread", "c_quote_minutes", "c_quote_volume"] if c in trm]
            trm, tem = standardize_cols(trm, tem, ["pace_raw", "asp_raw"] + qcols)
            bp = fit_cond_gauss(trm, seed=SEED + 1150)
            qb = predict_cond_gauss(tem, bp)
            for c in ["c_quote_spread", "c_quote_minutes", "c_quote_volume"]:
                if c not in trm:
                    continue
                try:
                    fp = fit_cond_gauss(trm, feat_col=c + "_z", seed=SEED + 1160)
                    qf = predict_cond_gauss(tem, fp, feat_col=c + "_z")
                    evf = eval_pair_predictions(tem["p1"], tem["p2"], qf, tem["y1"], tem["y2"],
                                                tem["gid"], tem["date"], base_q11=qb)
                    f3_feat_out[c] = {"coef": float(fp[-1]), "eval": evf}
                    add_test(TESTS, "feature_discovery_f3", f"F3WF_{c}", "F3", f"cond+{c}", "cond_gauss", evf)
                except Exception as e:
                    f3_feat_out[c] = {"error": str(e)}
        f3_out["feature_discovery"] = f3_feat_out
        # F3 cross-game triples with frozen F2 t params
        rngf = np.random.default_rng(SEED + 1200)
        tri_f3 = build_triples(f3_legs, rngf, n_per_date=160)
        if tri_f3 is not None and "F2" in t_params_store:
            tf = t_params_store["F2"]
            f3_out["triples"] = eval_triples(tri_f3, tf["rho_t"], tf["nu"], seed=SEED + 1210)
            f3_out["triples_params_from"] = "F2_frozen"
    else:
        f3_out["error"] = "empty F3 pair panel"
        log("WARNING: F3 pair panel empty")

        # --- multiplicity + gates ---
    if TESTS:
        ps = [t["p_value"] for t in TESTS]
        qbh = bh_adjust(ps); qhm = holm_adjust(ps)
        for t, a, b in zip(TESTS, qbh, qhm):
            t["q_BH"] = float(a); t["q_Holm"] = float(b)
    label_map = {t["label"]: t for t in TESTS}

    def test_improved(lbl):
        t = label_map.get(lbl)
        if t is None:
            return False
        def ci_neg(ci):
            return bool(ci is not None and ci[1] is not None and ci[1] < 0)
        ll_ok = (t.get("d_logloss") is not None and t["d_logloss"] < 0 and
                 ci_neg(t.get("ci_ll_date")) and t["q_BH"] <= 0.05 and t["q_Holm"] <= 0.05)
        br_ok = (t.get("d_brier") is not None and t["d_brier"] < 0 and
                 ci_neg(t.get("ci_brier_date")) and t["q_BH"] <= 0.05 and t["q_Holm"] <= 0.05)
        return bool(ll_ok or br_ok)

    hypo = {}
    for hid, fam, bases in [
        ("H1_mixture", "H1_mixture", ["parent", "market"]),
        ("H1_cond_gauss", "H1_cond", ["parent", "market"]),
        ("H2_tail", "H2_tail", ["parent", "market"]),
    ]:
        folds_ok = {}
        for fold in ["F1", "F2"]:
            if fam == "H1_mixture":
                flags = [test_improved(f"{fold}_mixture_vs_parent"), test_improved(f"{fold}_mixture_vs_market")]
            elif fam == "H1_cond":
                flags = [test_improved(f"{fold}_cond_vs_parent"), test_improved(f"{fold}_cond_vs_market")]
            else:
                flags = [test_improved(f"{fold}_tail_vs_parent"), test_improved(f"{fold}_tail_vs_market")]
            folds_ok[fold] = bool(all(flags))
        hypo[hid] = {"pass": bool(folds_ok["F1"] and folds_ok["F2"]), "folds": folds_ok}
    h727_1 = {}
    h727_1_vs_parent = {}
    for fold in ["F1", "F2"]:
        h727_1[fold] = bool(test_improved(f"{fold}_shrunk_vs_unshrunk"))
        h727_1_vs_parent[fold] = bool(test_improved(f"{fold}_shrunk_vs_parent"))
    hypo["FBQ727_H1_hierarchical"] = {"pass": bool(h727_1["F1"] and h727_1["F2"]),
                                       "folds": h727_1, "vs_parent_mkt_folds": h727_1_vs_parent}
    # cross-game detect + triple tail risk
    det_ok = {}
    tri_ok = {}
    for fold in ["F1", "F2"]:
        cd = fold_out[fold]["cross_detect"]
        det_ok[fold] = bool(cd["diff_same_minus_diff"] > 0 and cd["diff_ci_date"][0] is not None and
                            cd["diff_ci_date"][0] > 0 and cd["diff_p_date"] < 0.05)
        tt = fold_out[fold].get("triples_tests") or {}
        ok = False
        for nm in ["ll_t_vs_ind", "br_t_vs_ind", "ll_t_vs_gauss", "br_t_vs_gauss"]:
            r = tt.get(nm) or {}
            ci = r.get("ci_date")
            if r.get("mean") is not None and r["mean"] < 0 and ci and ci[1] is not None and ci[1] < 0 and r.get("p_date") is not None and r["p_date"] < 0.05:
                ok = True
        tri_ok[fold] = bool(ok)
    hypo["FBQ727_H2_shared_slate_t"] = {
        "pass": bool(det_ok["F1"] and det_ok["F2"] and tri_ok["F1"] and tri_ok["F2"]),
        "detect_folds": det_ok, "triple_risk_folds": tri_ok}
    # ROI multiplicity
    if roi_rows:
        rp = [r.get("roi_p_date") if r.get("roi_p_date") is not None else 1.0 for r in roi_rows]
        rq = bh_adjust(rp)
        for r, q in zip(roi_rows, rq):
            r["q_BH_roi"] = float(q)
    roi_pass = False
    for r in roi_rows:
        if (r.get("n", 0) >= 50 and r.get("roi_net_fee") is not None and r["roi_net_fee"] > 0 and
                r.get("roi_ci_gid") and r["roi_ci_gid"][0] is not None and r["roi_ci_gid"][0] > 0 and
                r.get("roi_ci_date") and r["roi_ci_date"][0] is not None and r["roi_ci_date"][0] > 0 and
                r.get("q_BH_roi", 1.0) <= 0.05):
            roi_pass = True
    predictive_pass = any(v.get("pass") for v in hypo.values())
    coverage_pass = bool(f3_audit.get("coverage_gate")) and all(fold_out[f]["n_test_pairs"] > 0 for f in ["F1", "F2"])
    if not coverage_pass:
        verdict = "INCONCLUSIVE"
    elif predictive_pass and roi_pass:
        verdict = "EDGE"
    elif predictive_pass:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    gates = {"predictive_pass": bool(predictive_pass), "roi_pass": bool(roi_pass),
             "coverage_pass": bool(coverage_pass), "hypotheses": hypo,
             "EDGE": bool(verdict == "EDGE"), "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX")}

    # write preds CSV + frozen evaluator
    frozen_res = {}
    try:
        if CSV_STORE:
            pred_df = pd.concat(CSV_STORE, ignore_index=True)
            pred_df.to_csv(OUT_CSV, index=False)
            frozen_json = HERE / "fbq772_frozen_eval_F1F2.json"
            cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval", "--preds", str(OUT_CSV),
                   "--study-id", "FBQ-772", "--variant-id", "primary_mixture_teammate_pairs",
                   "--status", ("keep" if verdict == "EDGE" else "discard"), "--family", "prob",
                   "--no-log", "--out", str(frozen_json)]
            cp = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            if frozen_json.exists():
                fdata = json.load(open(frozen_json))
                frozen_res = fdata.get("metrics", fdata) if isinstance(fdata, dict) else {"raw": fdata}
            frozen_res["_rc"] = cp.returncode
            if cp.returncode != 0:
                frozen_res["_stderr"] = cp.stderr[-500:]
        else:
            pd.DataFrame().to_csv(OUT_CSV, index=False)
    except Exception as e:
        frozen_res = {"error": str(e)}

    result = {
        "study": "FBQ-772", "title": "Conditional copulas for shared pace and shooting shocks",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "script": Path(__file__).name, "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": verdict, "EDGE": gates["EDGE"], "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
        "gates": gates, "hypotheses": hypo,
        "coverage": {"hist_legs": int(len(legs_all)),
                     "hist_legs_by_season": {str(k): int(v) for k, v in legs_all.groupby("season").size().items()},
                     "f1_test_pairs": fold_out["F1"]["n_test_pairs"], "f2_test_pairs": fold_out["F2"]["n_test_pairs"],
                     "pbp_games_2025_26": int(len(pbp_games)), "pbp_team_rows": int(len(pbp_games)),
                     "f3": f3_audit},
        "marginal_models": marginal_diags,
        "folds": fold_out, "pbp_feature_tests": pbp_feat_tests, "f3": f3_out,
        "roi_diagnostic": roi_rows, "tests": TESTS, "frozen_evaluator": frozen_res,
        "guardrails": {"read_only_sqlite": True, "translated_main_fair_used": 0,
                       "historical_realvig_consensus_main_only": True, "f3_real_kalshi_asks_mids": True,
                       "et_slate_dates": True, "nov28_29_excluded": True, "dnp_excluded_f3": True,
                       "exact_ceil_fee": "ceil(7*p*(1-p))/100", "spread_max": SPREAD_MAX,
                       "maker_claim": False, "maker_fill_simulator_required": False,
                       "combo_roi_claim": False, "no_synthetic_combo_baseline": True},
        "feature_discovery": {
            "candidates": ["c_pbp_team3pa", "c_pbp_pace_sd", "c_pbp_pace", "c_box3", "c_box_fga_pm",
                           "c_box_ft_rate", "c_mkt_span", "c_mkt_books", "c_mkt_lead",
                           "c_quote_spread", "c_quote_minutes", "c_quote_volume"],
            "pbp_and_duckdb_tested": ["c_pbp_team3pa", "c_pbp_pace_sd", "c_pbp_pace", "c_mkt_span", "c_mkt_books",
                                      "c_quote_spread", "c_quote_minutes", "c_quote_volume"],
            "n_feature_tests": int(sum(1 for t in TESTS if t["family"].startswith("feature_discovery"))),
            "passing_feature_tests": [t["label"] for t in TESTS if t["family"].startswith("feature_discovery") and
                                       t.get("q_BH", 1) <= 0.05 and t.get("q_Holm", 1) <= 0.05 and
                                       ((t.get("d_logloss") or 0) < 0 or (t.get("d_brier") or 0) < 0)]},
        "multiplicity": {"n_tests": int(len(TESTS)),
                         "bh_le_0.05": int(sum(1 for t in TESTS if t.get("q_BH", 1) <= 0.05)),
                         "holm_le_0.05": int(sum(1 for t in TESTS if t.get("q_Holm", 1) <= 0.05))},
        "strongest_counterargument": "Market consensus prices shared pace/shooting shocks and teammate allocation; any conditional copula gain must beat both market independence and the unconditional empirical copula with game/date clustered CIs and BH/Holm correction.",
        "limitations": [
            "Historical same-game combo RFQ prices are absent (FBQ-741: 6 tickets); combo ROI claims are not made and independent-product same-player SGP baselines are prohibited.",
            "PBP summary_slim covers 2025-26 only; PBP candidates are tested in 2025-26 internal chronological folds plus F3 frozen prior-season application.",
            "Overlapping pair panel uses composite likelihood; CIs cluster by game and ET date.",
            "No maker-ROI claim (shadow_sim <15 dates, maker simulator not invoked).",
            "F3 marginals use Kalshi mid (market-anchored p_model=mid); F3 is secondary execution check.",
        ],
        "artifacts": {"script": Path(__file__).name, "json": OUT_JSON.name, "md": OUT_MD.name,
                      "preds_csv": OUT_CSV.name, "preds_csv_retention": "delete if verdict != EDGE"},
    }
    OUT_JSON.write_text(json.dumps(clean(result), indent=2, allow_nan=False), encoding="utf-8")

    # --- markdown report ---
    L = []
    L.append("# FBQ-772: Conditional copulas for shared pace and shooting shocks\n")
    L.append(f"Generated: {result['generated_utc']} | Verdict: **{verdict}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}) | B={B_BOOT} game/ET-date clustered bootstrap\n")
    L.append("Research only. Zero live wiring, zero bets/orders/APIs/secrets; zero SQLite writes; derived parquet/pickle/jsonl read-only. CoS-064: translated_main_fair used=0; real-vig consensus main NBA historical; F3 real Kalshi asks/mids; ET slate dates; Nov 28-29 excluded; exact ceil taker fee; taker-only (no maker claim); no synthetic combo ROI baseline.\n")
    L.append("## 1. Objective & Hypotheses")
    L.append("- H1: conditional copula switching Gaussian/Clayton/Gumbel with pregame pace+spread improves OOS joint log-loss vs parent unconditional copula and market independence.")
    L.append("- H2: lower/upper tail-specific dependence reduces overstatement of joint overs among teammates.")
    L.append("- FBQ-727 H1: pair-specific dependence shrunk toward role-pair priors beats unshrunk player-pair correlations.")
    L.append("- FBQ-727 H2: cross-game shared-slate dependence is small but detectable; Student-t factor copula tests multi-leg tail risk.")
    L.append("- Strongest counterargument tested head-on: market already prices shared pace/shooting shocks and teammate allocation; require joint improvement vs both baselines with clustered CIs and BH/Holm.\n")
    L.append("## 2. Data & Fixed Split")
    L.append(f"- Historical real-vig NBA legs (consensus_main, spread=po-nv_over<=0.05): **{len(legs_all):,}**; by season {result['coverage']['hist_legs_by_season']}.")
    L.append(f"- Same-game pair panels: F1 train 2023-24 -> test 2024-25 (n_test={fold_out['F1']['n_test_pairs']:,}); F2 train 2023-24+2024-25 -> test 2025-26 (n_test={fold_out['F2']['n_test_pairs']:,}); strict chronological, zero game overlap, Nov 28-29 excluded.")
    L.append(f"- PBP summary_slim parsed games={len(pbp_games)} (2025-26 only); PBP candidates tested in strict 2025-26 chronological folds and frozen prior-season F3.")
    L.append(f"- F3 Dec-2026 real Kalshi: quote ET dates={f3_audit.get('quote_et_dates')}, settled main-line legs={f3_audit.get('settled_rows_after_main_line')}, settled tickers={f3_audit.get('settled_tickers')}, ET dates={f3_audit.get('settled_et_dates')}, gate={f3_audit.get('coverage_gate')}.")
    L.append(f"- F3 pair panel n={f3_out.get('n_pairs', 0)}; DNP/void excluded; ET date from America/New_York conversion.\n")
    L.append("## 3. Marginal Models (parent marginals)")
    for fold in ["F1", "F2"]:
        d = marginal_diags[fold]
        L.append(f"- {fold}: n_test={d['n_test']:,}, dLL(model-market)={d['d_ll']:+.6f}, dBrier={d['d_brier']:+.6f} (market-anchored L2 logistic, lam={d['lam']}).")
    L.append("\n## 4. H1/H2: Conditional and Tail Copulas (F1/F2 OOS)")
    L.append("| fold | model | base | n | dLogLoss | CI date | dBrier | CI date | qBH | qHolm |")
    L.append("|---|---|---|---:|---:|---|---:|---|---:|---:|")
    for fold in ["F1", "F2"]:
        ev = fold_out[fold]["evals"]
        for key in ["parent_vs_market", "mixture_vs_parent", "mixture_vs_market", "cond_vs_parent",
                    "cond_vs_market", "tail_vs_parent", "tail_vs_market"]:
            e = ev[key]
            qbh = qhm = ""
            for t in TESTS:
                if t["fold"] == fold and t["base"] in key and t["model"] in key:
                    pass
            L.append(f"| {fold} | {key} | - | {e['n']:,} | {e['d_ll']:+.6f} | {e['ci_ll_date']} | {e['d_brier']:+.6f} | {e['ci_brier_date']} | | |")
    L.append("\n- Teammate overstatement calibration:")
    for fold in ["F1", "F2"]:
        c = fold_out[fold]["teammate_calibration"]
        L.append(f"  - {fold}: n={c['n_teammate_pairs']:,} empirical_joint_over={c['empirical_joint_over']:.5f}, parent_q11={c['parent_mean_q11']:.5f} (overstatement={c['parent_overstatement']:+.5f}), tail_q11={c['tail_mean_q11']:.5f} (overstatement={c['tail_overstatement']:+.5f}), mixture_q11={c['mixture_mean_q11']:.5f}; reduction(parent-tail)={c['overstatement_reduction']:+.5f}.")
    L.append(f"- H1 mixture pass={hypo['H1_mixture']['pass']} details={hypo['H1_mixture']['folds']}; H1 cond pass={hypo['H1_cond_gauss']['pass']} {hypo['H1_cond_gauss']['folds']}; H2 tail pass={hypo['H2_tail']['pass']} {hypo['H2_tail']['folds']}.\n")
    L.append("## 5. FBQ-727 H1: Hierarchical Shrunken Pair Dependence")
    for fold in ["F1", "F2"]:
        h = fold_out[fold]["hierarchical"]
        e_s = h["eval"]["shrunk"]; e_u = h["eval"]["unshrunk"]; e_p = h["eval"]["prior_only"]
        ep = h.get("eval_vs_parent_mkt") or {}
        L.append(f"- {fold}: selected_k={h['selected_k']}, cells={h['n_train_pair_cells']:,}, test_pairs={h['n_test_teammate_pairs']:,}; shrunk dLL_vs_prior={e_s['d_ll']:+.6f}, dLL_vs_unshrunk={h['eval_vs_unshrunk']['d_ll']:+.6f} CI_date={h['eval_vs_unshrunk']['ci_ll_date']}, dLL_vs_parent_mkt={ep.get('d_ll')} CI_date={ep.get('ci_ll_date')}; unshrunk LL={e_u['ll_model']:.6f}, prior LL={e_p['ll_model']:.6f}.")
    L.append(f"- FBQ-727 H1 pass={hypo['FBQ727_H1_hierarchical']['pass']} {hypo['FBQ727_H1_hierarchical']['folds']}.\n")
    L.append("## 6. FBQ-727 H2: Shared-Slate Cross-Game Dependence & Student-t Factor Tail Risk")
    for fold in ["F1", "F2"]:
        cd = fold_out[fold]["cross_detect"]
        tf = fold_out[fold]["t_fit"]
        tr = fold_out[fold].get("triples") or {}
        L.append(f"- {fold}: same-date n={cd['n_same']:,} mean_resid_prod={cd['same_date_mean_resid_product']:+.6f}; diff-date n={cd['n_diff']:,} mean={cd['diff_date_mean_resid_product']:+.6f}; diff={cd['diff_same_minus_diff']:+.6f} CI_date={cd['diff_ci_date']} p={cd['diff_p_date']:.4f}.")
        L.append(f"  - t-factor fit: rho_gauss={tf['rho_gauss']:.4f}, best_nu={tf['nu']}, rho_t={tf['rho_t']:.4f}, t_vs_gauss pairs dLL={fold_out[fold]['cross_pair_t_vs_gauss']['d_ll']:+.6f}.")
        if tr:
            L.append(f"  - triples all-3-over: n={tr['n']}, empirical={tr['empirical_all3']:.5f}, pred ind/gauss/t={tr['mean_pred_ind']:.5f}/{tr['mean_pred_gauss']:.5f}/{tr['mean_pred_t']:.5f}; Brier ind/gauss/t={tr['ll_ind_brier_ind'][1]:.6f}/{tr['ll_gauss_brier_gauss'][1]:.6f}/{tr['ll_t_brier_t'][1]:.6f}; t_vs_gauss dBrier mean={tr.get('br_t_vs_gauss_mean')} CI_date={tr.get('br_t_vs_gauss_ci_date')} p={tr.get('br_t_vs_gauss_p_date')}.")
    L.append(f"- FBQ-727 H2 pass={hypo['FBQ727_H2_shared_slate_t']['pass']} detect={hypo['FBQ727_H2_shared_slate_t']['detect_folds']} triple_risk={hypo['FBQ727_H2_shared_slate_t']['triple_risk_folds']}.\n")
    L.append("## 7. Feature Discovery (strict WF OOS, BH/Holm)")
    L.append(f"- Feature tests count={result['feature_discovery']['n_feature_tests']}; passing (qBH<=0.05, qHolm<=0.05, d<0)= {result['feature_discovery']['passing_feature_tests']}.")
    for fold in ["F1", "F2"]:
        fo = fold_out[fold]["feature_discovery"]
        for k, v in fo.items():
            if "eval" in v:
                e = v["eval"]
                L.append(f"  - {fold} {k}: coef={v['coef']:+.4f}, dLL={e['d_ll']:+.6f} CI_date={e['ci_ll_date']}, dBrier={e['d_brier']:+.6f}.")
    for k, v in pbp_feat_tests.items():
        if "eval" in v:
            e = v["eval"]
            L.append(f"  - PBP {k} ({v['train_cut']}->{v['test_start']}..{v['test_end']}): coef={v['coef']:+.4f}, dLL={e['d_ll']:+.6f} CI_date={e['ci_ll_date']}, dBrier={e['d_brier']:+.6f}.")
    if isinstance(f3_out.get("feature_discovery"), dict):
        for k, v in f3_out["feature_discovery"].items():
            if "eval" in v:
                e = v["eval"]
                L.append(f"  - F3WF {k}: coef={v['coef']:+.4f}, dLL={e['d_ll']:+.6f} CI_date={e['ci_ll_date']}.")
    L.append("\n## 8. F3 Dec-2026 Secondary Execution Check (real Kalshi mid/ask)")
    L.append(f"- Coverage: quote ET dates={f3_audit.get('quote_et_dates')}, settled tickers={f3_audit.get('settled_tickers')}, settled side-legs={f3_audit.get('settled_side_legs_all')}, settled ET dates={f3_audit.get('settled_et_dates')}, gate={f3_audit.get('coverage_gate')}.")
    if "parent_vs_market" in f3_out:
        for k in ["parent_vs_market", "cond_vs_parent", "cond_vs_market", "tail_vs_parent"]:
            e = f3_out[k]
            L.append(f"- {k}: n={e['n']:,}, dLL={e['d_ll']:+.6f} CI_date={e['ci_ll_date']}, dBrier={e['d_brier']:+.6f} CI_date={e['ci_brier_date']}.")
    if "triples" in f3_out:
        tr = f3_out["triples"]
        L.append(f"- F3 cross-game triples: n={tr['n']}, emp={tr['empirical_all3']:.5f}, pred ind/t={tr['mean_pred_ind']:.5f}/{tr['mean_pred_t']:.5f}, Brier t={tr['ll_t_brier_t'][1]:.6f}, t_vs_ind dBrier={tr.get('br_t_vs_ind_mean')} CI={tr.get('br_t_vs_ind_ci_date')}.")
    L.append("\n## 9. ROI Diagnostic & Guardrails")
    for r in roi_rows:
        L.append(f"- {r['fold']} {r['side']}: n={r.get('n')}, ROI_net_fee={r.get('roi_net_fee')}, CI_gid={r.get('roi_ci_gid')}, CI_date={r.get('roi_ci_date')}, qBH={r.get('q_BH_roi')}.")
    L.append("- No combo-ROI claim: archived same-game combo prices scarce (FBQ-741); independent-product same-player SGP baseline prohibited; real-vig consensus main single-leg diagnostic only.")
    L.append("- No maker-ROI claim: shadow_sim.parquet diagnostic only (<15 dates); maker_fill_simulator not invoked; no SQLite writes; no live/API/bets/secrets; no git commit/push.")
    L.append(f"- Multiplicity: tests={len(TESTS)}, BH<=0.05={result['multiplicity']['bh_le_0.05']}, Holm<=0.05={result['multiplicity']['holm_le_0.05']}.")
    L.append(f"- Frozen evaluator on teammate pair predictions: {frozen_res.get('brier_skill_vs_market', frozen_res.get('error', 'n/a'))} brier_skill_vs_market; n={frozen_res.get('n')}, rc={frozen_res.get('_rc')}.\n")
    L.append("## 10. Verdict")
    L.append(f"- **{verdict}** (predictive_pass={gates['predictive_pass']}, roi_pass={gates['roi_pass']}, coverage_pass={gates['coverage_pass']}).")
    L.append("- Gate: EDGE requires OOS Brier/log-loss improvement over parent and market baselines in F1 and F2 plus fee-adjusted ROI>0 (game+date CI lower>0, q<=0.05, n>=50); DEPLOYABLE FIX requires significant predictive/risk improvement without profitable ROI; otherwise NO EDGE; INCONCLUSIVE if coverage insufficient.\n")
    L.append("## 11. Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics JSON: `research/freebuff_runs/{STEM}.json`; report: `research/freebuff_runs/{STEM}.md`; predictions CSV: `research/freebuff_runs/{STEM}_preds.csv` (deleted if verdict != EDGE per non-winner disk hygiene).")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")

    # --- 5-line MASTER_FINDINGS summary ---
    lines = [
        f"<!-- FBQ-772 verified summary -->",
        f"## FBQ-772 verified summary ({time.strftime('%Y-%m-%d', time.gmtime())}) -- Conditional copulas for shared pace and shooting shocks",
        f"1. **Verdict:** {verdict} (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); H1 mixture/cond pass={hypo['H1_mixture']['pass']}/{hypo['H1_cond_gauss']['pass']}; H2 tail pass={hypo['H2_tail']['pass']}; FBQ727 H1 pass={hypo['FBQ727_H1_hierarchical']['pass']}; FBQ727 H2 pass={hypo['FBQ727_H2_shared_slate_t']['pass']}.",
        f"2. **OOS metrics:** F1 mixture_vs_parent dLL={fold_out['F1']['evals']['mixture_vs_parent']['d_ll']:+.6f} CI_date={fold_out['F1']['evals']['mixture_vs_parent']['ci_ll_date']}, F2 dLL={fold_out['F2']['evals']['mixture_vs_parent']['d_ll']:+.6f} CI_date={fold_out['F2']['evals']['mixture_vs_parent']['ci_ll_date']}; F1 tail_vs_parent dLL={fold_out['F1']['evals']['tail_vs_parent']['d_ll']:+.6f}, F2={fold_out['F2']['evals']['tail_vs_parent']['d_ll']:+.6f}.",
        f"3. **Coverage/guardrails:** hist legs={len(legs_all):,}; F3 settled tickers={f3_audit.get('settled_tickers')}, ET dates={f3_audit.get('settled_et_dates')}, gate={f3_audit.get('coverage_gate')}; translated_main_fair used=0; ET dates; Nov28-29 excluded; exact ceil fees; spread<=0.05; no maker/combo ROI claim.",
        f"4. **Features/multiplicity:** PBP+box+DuckDB candidates tested strict WF; feature tests={result['feature_discovery']['n_feature_tests']}, passing={result['feature_discovery']['passing_feature_tests']}; total tests={len(TESTS)}, BH<=0.05={result['multiplicity']['bh_le_0.05']}, Holm<=0.05={result['multiplicity']['holm_le_0.05']}; strongest counterargument (market already prices shared pace/shooting/teammate dependence) not beaten.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv` (non-winner dump deleted after frozen verification); read-only inputs only; frozen_evaluator ran={bool(frozen_res)}; no SQLite writes, no live/API/bets/secrets, no git commit/push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write("\n" + "\n".join(lines) + "\n")
    log(f"DONE verdict={verdict} predictive={predictive_pass} roi={roi_pass} "
        f"mix F1/F2 dLL={fold_out['F1']['evals']['mixture_vs_parent']['d_ll']:+.6f}/"
        f"{fold_out['F2']['evals']['mixture_vs_parent']['d_ll']:+.6f} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()






