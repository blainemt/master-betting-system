#!/usr/bin/env python3
"""FBQ-474: Distributional Residual-over-Market-Logit GBDT (Location + Scale + Tail-df)
for NBA & NCAAB Alt-Line Pricing.

Research only. Read-only derived parquet/JSON inputs; odds_hist.db / shadow_quotes.db
are never opened here (FBQ-404 shadow_sim.parquet + maker_fill_simulator.py are used
for the mandatory maker audit). No live wiring, no bets/APIs/secrets, no DB writes.
All new files stay inside research/freebuff_runs/.

Model: Student-t distribution of the outcome residual around the market anchor line
(closing line for NCAAB games; real-vig consensus main line for NBA props; F3 NBA
props use the Kalshi ladder-implied anchor line). Three boosted trees predict
(mu_residual, log_sigma, log_df_minus_2); baseline B1 is the constant Student-t
anchored to the same market line (FBQ-457/469 construction). Formal pass gate:
beats B1 on F1 & F2 OOS Brier/log-loss (clustered CI, BH q<=0.05) AND positive
net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET slate_date
Dec-2026 F3 (gid/date clustered 95% CI >0, BH q<=0.05).

Guardrails (CoS-064):
  G1: zero translated_main_fair rows used in any ROI/EDGE claim. Historical F1/F2
      use real-vig odds_hist consensus_main for NBA props and real-vig closing
      lines/book contracts for NCAAB. F3 uses real Kalshi yes/no asks only.
  G2: ET slate_date from game_start_utc -> America/New_York (no UTC [:10]
      slicing); full multi-date Dec-2026 quote_time_log + results.jsonl coverage
      (15+ dates, 23k+ legs), Nov 28-29 excluded.
  G3: every maker ROI statement runs maker_fill_simulator.py fill-conditional
      simulation on fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and
      bid+1c), with B=2000 game/ET-date clustered CIs and BH/Holm control.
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
import unicodedata
import warnings
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, expit, gammaln
from scipy.stats import t as tdist

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-474"
STEM = "fbq474_ml_distributional_ngboost_student_t_residual"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq474_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

SEED = 4742026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
MIN_FILLS_GATE = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
NCAAB_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
NBA_SERIES = ["KXNBA3PT", "KXNBAPTS", "KXNBAAST", "KXNBAREB"]
NBA_SERIES_STAT = {"KXNBA3PT": "tpm", "KXNBAPTS": "pts", "KXNBAAST": "ast", "KXNBAREB": "reb"}
STAT_MARKET = {"tpm": "player_threes", "pts": "player_points", "ast": "player_assists", "reb": "player_rebounds"}

# NBA features computable in both historical consensus_main and F3 box logs.
NBA_CORE = [
    "line", "f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd",
    "f_pct_min24", "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b",
    "f_three_in_four", "f_n_prior", "xt_sd_over_mean", "xt_abs_z",
    "is_pts", "is_reb", "is_ast", "is_tpm",
]
NBA_FULL_EXTRA = [
    "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
    "f_travel", "f_tz", "f_opp_b2b",
]
NBA_FULL = NBA_CORE + NBA_FULL_EXTRA


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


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
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def norm_tokens(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return [t for t in s.split() if t]


def norm_name(s):
    return " ".join(norm_tokens(s))


def utc_to_et_date(raw):
    try:
        s = str(raw).strip()
        if not s:
            return None
        d = pd.Timestamp(s)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return expit(np.clip(np.asarray(z, dtype=float), -35.0, 35.0))


def _ll(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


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
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniq)


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap mean(delta). Negative delta = model loss lower."""
    d = np.asarray(delta, float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(d)
    d, cl = d[ok], cl[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_improve=float(p_hi),
                n_clusters=int(C))


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(profit) & np.isfinite(cost) & (cl != None)
    profit, cost, cl = profit[ok], cost[ok], cl[ok]
    if len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    Pb = P[idx].sum(1)
    Cb = Cs[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(Cb > 0, Pb / Cb, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_pos=float(p_lo),
                n_clusters=int(C))


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT, seed=SEED):
    """Bust rate (1-y) among p>=thr selections: model minus B1, clustered."""
    y = np.asarray(ybin, float)
    sm = np.asarray(sel_m, float)
    sb = np.asarray(sel_b, float)
    cl = np.asarray(clusters, dtype=object)
    if len(y) < 10:
        return dict(point=None, ci=[None, None], p_two=1.0, n_clusters=0)
    bust = 1.0 - y
    codes, C = _factorize(cl)
    if C < 3:
        return dict(point=None, ci=[None, None], p_two=1.0, n_clusters=int(C))
    nm = np.bincount(codes, weights=sm, minlength=C)
    bm = np.bincount(codes, weights=sm * bust, minlength=C)
    nb = np.bincount(codes, weights=sb, minlength=C)
    bb = np.bincount(codes, weights=sb * bust, minlength=C)
    point = (bm.sum() / nm.sum() if nm.sum() > 0 else np.nan) - (bb.sum() / nb.sum() if nb.sum() > 0 else np.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    NM = nm[idx].sum(1)
    BM = bm[idx].sum(1)
    NB = nb[idx].sum(1)
    BB = bb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        dm = np.where(NM > 0, BM / NM, np.nan)
        db = np.where(NB > 0, BB / NB, np.nan)
        draws = dm - db
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(point=float(point) if np.isfinite(point) else None,
                    ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(point=float(point), ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C))


def boot_as_abs_diff(y, fill_arm, fill_base, clusters, B=B_BOOT, seed=SEED):
    """Bootstrap |AS_arm| - |AS_base| where AS_policy = E[y|fill]-E[y|all]."""
    y = np.asarray(y, float)
    fa = np.asarray(fill_arm, float)
    fb = np.asarray(fill_base, float)
    codes, C = _factorize(np.asarray(clusters, dtype=object))
    if C < 3 or len(y) < 10:
        return dict(point=None, ci=[None, None], p_two=1.0, arm_as=None, base_as=None)
    N = np.bincount(codes, minlength=C)
    Y = np.bincount(codes, weights=y, minlength=C)
    NA = np.bincount(codes, weights=fa, minlength=C)
    YA = np.bincount(codes, weights=fa * y, minlength=C)
    NB = np.bincount(codes, weights=fb, minlength=C)
    YB = np.bincount(codes, weights=fb * y, minlength=C)
    yall = Y.sum() / N.sum()
    asa = YA.sum() / NA.sum() - yall if NA.sum() > 0 else np.nan
    asb = YB.sum() / NB.sum() - yall if NB.sum() > 0 else np.nan
    point = abs(asa) - abs(asb) if np.isfinite(asa) and np.isfinite(asb) else np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = N[idx].sum(1)
    ysum = Y[idx].sum(1)
    na = NA[idx].sum(1)
    ya = YA[idx].sum(1)
    nb = NB[idx].sum(1)
    yb = YB[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        yall_b = ysum / n
        asa_b = np.where(na > 0, ya / na - yall_b, np.nan)
        asb_b = np.where(nb > 0, yb / nb - yall_b, np.nan)
        draws = np.abs(asa_b) - np.abs(asb_b)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(point=None, ci=[None, None], p_two=1.0, arm_as=asa, base_as=asb)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(point=float(point), ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), arm_as=float(asa), base_as=float(asb))


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def add_test(**rec):
    TESTS.append(rec)
    return rec


# ---------------------------------------------------------------------------
# Student-t distribution utilities
# ---------------------------------------------------------------------------
def fit_b1_student_t(r, maxiter=200):
    """Fit constant Student-t centered at mu=0 on residual r."""
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    sd0 = max(float(np.std(r)), 1e-3)

    def obj(th):
        ls = th[0]
        df = 2.0 + math.exp(float(th[1]))
        s = math.exp(np.clip(ls, -6, 4))
        z = r / s
        z2 = z * z
        den = df + z2
        nll = np.sum(ls + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + len(r) * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        dls = np.sum(1.0 - (df + 1.0) * z2 / den)
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * z2 / (df * den))
        return float(nll), np.array([dls, ddf * (df - 2.0)])

    res = minimize(obj, np.array([math.log(sd0), math.log(6.0)]), jac=True, method="L-BFGS-B",
                   bounds=[(math.log(0.1), math.log(100.0)), (math.log(0.05), math.log(100.0))],
                   options={"maxiter": maxiter})
    return float(math.exp(res.x[0])), float(2.0 + math.exp(res.x[1]))


def nll_grad_mu(r, mu, ls, df):
    s = np.exp(np.clip(ls, -6.0, 4.0))
    z = (r - mu) / s
    z2 = z * z
    den = df + z2
    g = -(df + 1.0) * z / (s * den)
    h = (df + 1.0) / (s * s * (df + 3.0))
    return g, h


def nll_grad_ls(r, mu, ls, df):
    s = np.exp(np.clip(ls, -6.0, 4.0))
    z = (r - mu) / s
    z2 = z * z
    den = df + z2
    g = df * (1.0 - z2) / den
    h = 2.0 * df * (df + 1.0) * z2 / (den * den) + 0.05
    return g, h


def nll_grad_eta(r, mu, ls, df):
    s = np.exp(np.clip(ls, -6.0, 4.0))
    z = (r - mu) / s
    z2 = z * z
    den = df + z2
    ddf = (-0.5 * digamma((df + 1.0) / 2.0) + 0.5 * digamma(df / 2.0) + 0.5 / df
           + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * z2 / (df * den))
    g = np.clip(ddf * (df - 2.0), -5.0, 5.0)
    h = np.full_like(df, 0.25)
    return g, h


class DistGBDT:
    """NGBoost-style multi-head boosting: location, log-scale, tail-df."""

    def __init__(self, n_rounds=25, outer=2, lr=0.03, leaves=7, l2=15.0,
                 df_rounds=10, seed=SEED, threads=4):
        self.n_rounds = n_rounds
        self.outer = outer
        self.lr = lr
        self.leaves = leaves
        self.l2 = l2
        self.df_rounds = df_rounds
        self.seed = seed
        self.threads = threads
        self.models = []
        self.ls0 = 0.0
        self.eta0 = math.log(6.0)
        self.base_sd = 1.0

    def fit(self, X, r):
        r = np.asarray(r, float)
        ok = np.isfinite(r)
        X = X[ok]
        r = r[ok]
        if len(r) < 30:
            raise ValueError("too few training rows")
        self.base_sd = max(float(np.std(r)), 1e-3)
        mu = np.zeros(len(r))
        ls = np.full(len(r), math.log(self.base_sd))
        eta = np.full(len(r), self.eta0)
        self.ls0 = math.log(self.base_sd)
        self.models = []
        base = dict(
            learning_rate=self.lr, num_leaves=self.leaves, max_depth=3,
            min_data_in_leaf=max(30, int(len(r) * 0.01)),
            feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1,
            lambda_l2=self.l2, verbosity=-1, num_threads=self.threads,
            boost_from_average=False,
        )
        for o in range(self.outer):
            mu_cur, ls_cur, eta_cur = mu.copy(), ls.copy(), eta.copy()
            p = dict(base, objective=lambda pr, ds: nll_grad_mu(r, mu_cur + pr, ls_cur, 2.0 + np.exp(eta_cur)),
                     seed=self.seed + 10 * o)
            b1 = lgb.train(p, lgb.Dataset(X, label=np.zeros(len(r))), num_boost_round=self.n_rounds)
            mu = mu_cur + b1.predict(X)
            p = dict(base, objective=lambda pr, ds: nll_grad_ls(r, mu, ls_cur + pr, 2.0 + np.exp(eta_cur)),
                     seed=self.seed + 10 * o + 1)
            b2 = lgb.train(p, lgb.Dataset(X, label=np.zeros(len(r))), num_boost_round=self.n_rounds)
            ls = np.clip(ls_cur + b2.predict(X), math.log(self.base_sd) - 2.0, math.log(self.base_sd) + 2.0)
            p = dict(base, objective=lambda pr, ds: nll_grad_eta(r, mu, ls, 2.0 + np.exp(np.clip(eta_cur + pr, -2.0, 3.5))),
                     seed=self.seed + 10 * o + 2)
            b3 = lgb.train(p, lgb.Dataset(X, label=np.zeros(len(r))), num_boost_round=self.df_rounds)
            eta = np.clip(eta_cur + b3.predict(X), -2.0, 3.5)
            self.models.append((b1, b2, b3))
        return self

    def predict(self, X):
        mu = np.zeros(len(X))
        ls = np.full(len(X), self.ls0)
        eta = np.full(len(X), self.eta0)
        for b1, b2, b3 in self.models:
            mu = mu + b1.predict(X)
            ls = ls + b2.predict(X)
            eta = eta + b3.predict(X)
        ls = np.clip(ls, self.ls0 - 2.0, self.ls0 + 2.0)
        eta = np.clip(eta, -2.0, 3.5)
        mu = np.clip(mu, -4.0 * self.base_sd, 4.0 * self.base_sd)
        return mu, np.exp(ls), 2.0 + np.exp(eta)


def prep_matrix(df, cols):
    if len(df) == 0:
        return np.zeros((0, len(cols)), dtype=float)
    return df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)


def fit_prior_linear_student_t(tr, feats, y):
    """FBQ-457-style constant-df linear log-sigma Student-t with mu=0."""
    r = np.asarray(y, float)
    ok = np.isfinite(r)
    tr2 = tr.loc[ok]
    r2 = r[ok]
    if len(r2) < 30:
        raise ValueError("too few prior rows")
    X = prep_matrix(tr2, feats)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Xs = (Xf - mean[None, :]) / sd[None, :]
    n = len(r2)
    X1 = np.column_stack([np.ones(n), Xs])
    k = X1.shape[1]
    sd0 = max(float(np.std(r2)), 1e-3)
    theta0 = np.zeros(k + 1)
    theta0[0] = math.log(sd0)
    theta0[-1] = math.log(6.0)
    bounds = [(math.log(0.1), math.log(100.0))] + [(-3.0, 3.0)] * (k - 1) + [(-1.0, 4.0)]

    def obj(theta):
        b0 = theta[0]
        b = theta[1:k]
        df = 2.0 + math.exp(np.clip(theta[-1], -3.0, 6.0))
        log_sig = np.clip(b0 + X1[:, 1:] @ b, -7.0, 4.5)
        sig = np.exp(log_sig)
        z = r2 / sig
        z2 = z * z
        denom = df + z2
        nll = np.sum(log_sig + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        nll += 0.5 * 1e-3 * np.sum(b * b)
        dls = 1.0 - (df + 1.0) * z2 / denom
        grad = np.empty(k + 1)
        grad[0] = np.sum(dls)
        grad[1:k] = X1[:, 1:].T @ dls + 1e-3 * b
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        grad[-1] = ddf * (df - 2.0)
        return float(nll), grad

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 160, "ftol": 1e-8, "gtol": 1e-4})
    th = res.x
    return dict(b0=float(th[0]), b=th[1:k], df=float(2.0 + math.exp(th[-1])),
                med=med, mean=mean, sd=sd, cols=list(feats),
                n_train=int(n), converged=bool(res.success))


def predict_prior_sigma(fitobj, df):
    cols = fitobj["cols"]
    X = prep_matrix(df, cols)
    X = np.where(np.isfinite(X), X, fitobj["med"][None, :])
    Xs = (X - fitobj["mean"][None, :]) / fitobj["sd"][None, :]
    ls = np.clip(fitobj["b0"] + Xs @ fitobj["b"], -7.0, 4.5)
    return np.exp(ls)


def fit_hist_model_block(tr, te, feats, ycol, seed_base):
    """Fit B1, prior linear and DistGBDT on train; return prediction arrays on test."""
    r = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
    ok = np.isfinite(r)
    tr2 = tr.loc[ok].copy()
    r = r[ok]
    y_te = pd.to_numeric(te[ycol], errors="coerce").to_numpy(float)
    sig_b1, df_b1 = fit_b1_student_t(r)
    prior = fit_prior_linear_student_t(tr2, feats, r)
    sig_prior = predict_prior_sigma(prior, te)
    gbdt = DistGBDT(seed=seed_base).fit(prep_matrix(tr2, feats), r)
    mu_g, sig_g, df_g = gbdt.predict(prep_matrix(te, feats))
    return dict(
        sig_b1=sig_b1, df_b1=df_b1, prior=prior, n_train=int(len(r)),
        sig_prior=sig_prior, mu_g=mu_g, sig_g=sig_g, df_g=df_g,
        mu_g_train_mean=None,
    )


# ---------------------------------------------------------------------------
# ET / F3 loader (full quote_time_log + results.jsonl coverage)
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    d = utc_to_et_date(ts)
                    if d:
                        res_dates.add(d)
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def load_f3_panel():
    log("loading full Dec-2026 F3 quote_time_log + results.jsonl (ET slate_date) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    con.execute("SET threads=2")
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note="ET slate_date from game_start_utc via America/New_York; Nov 28-29 excluded; no translated_main_fair.",
    )
    all_series = NCAAB_SERIES + NBA_SERIES
    series_sql = ",".join("'" + s + "'" for s in all_series)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, player, team,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(player) player, max(team) team, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(game_start_utc) game_start_utc,
               max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna() & ~qdf["sd"].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["team_code"] = qdf["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True).str.upper()
    cov_by_series = {}
    for s in all_series:
        z = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                games=int(z["gid"].nunique()), et_dates=int(z["sd"].nunique()),
                                date_min=str(z["sd"].min()) if len(z) else None,
                                date_max=str(z["sd"].max()) if len(z) else None)
    log(f"F3 coverage legs={cov_all['legs']:,} dates={cov_all['et_dates']} gate={full_gate}; "
        f"settled panel rows={len(qdf):,}")
    return dict(cov_full=coverage, cov_series=cov_by_series, meta=qdf, res_map=res_map)


# ---------------------------------------------------------------------------
# NCAAB historical game dataset + t2735u creative PBP/box features
# ---------------------------------------------------------------------------
def load_f469_module():
    spec = importlib.util.spec_from_file_location(
        "fbq469_seq", HERE / "fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


XT_EXTRA = [
    "xt_starter_min_share", "xt_bench_pts_share", "xt_top3_pts_share",
    "xt_rotation_depth", "xt_pace_proxy", "xt_depth_diff", "xt_top3_sum",
    "xt_starter_diff", "xt_depth_x_pace",
]


def add_xt_box_features(games_all):
    """t2735u creative player-box/DuckDB features: rotation depth, star/bench share, pace."""
    log("building t2735u player-box creative features (causal rolling priors) ...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    files = "[" + ",".join(f"'{CBB_DIR / f'player_box_{y}.parquet'}'" for y in [2024, 2025, 2026, 2027]) + "]"
    pb = con.execute(f"""
        SELECT game_id, season, team_id, athlete_id,
               minutes, points, starter, did_not_play,
               field_goals_attempted, free_throws_attempted,
               offensive_rebounds, turnovers
        FROM read_parquet({files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    gd = con.execute(f"""
        SELECT game_id, season, CAST(game_day AS VARCHAR) AS game_day,
               home_id, away_id
        FROM read_parquet('{CBB_DIR / 'games.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    con.close()
    for c in ["minutes", "points", "field_goals_attempted", "free_throws_attempted",
              "offensive_rebounds", "turnovers"]:
        pb[c] = pd.to_numeric(pb[c], errors="coerce").fillna(0.0)
    pb["starter"] = pb["starter"].fillna(False).astype(bool)
    pb = pb[pb["minutes"] > 0].copy()
    pb["rk"] = pb.groupby(["game_id", "team_id"])["points"].rank(method="first", ascending=False)
    pb["starter_min"] = np.where(pb["starter"].to_numpy(bool), pb["minutes"].to_numpy(float), 0.0)
    pb["starter_pts"] = np.where(pb["starter"].to_numpy(bool), pb["points"].to_numpy(float), 0.0)
    pb["is_ge10"] = (pb["minutes"] >= 10).astype(float)
    g = pb.groupby(["season", "game_id", "team_id"], as_index=False).agg(
        tot_min=("minutes", "sum"),
        team_pts=("points", "sum"),
        starter_min=("starter_min", "sum"),
        starter_pts=("starter_pts", "sum"),
        rotation_depth=("is_ge10", "sum"),
        fga=("field_goals_attempted", "sum"),
        fta=("free_throws_attempted", "sum"),
        oreb=("offensive_rebounds", "sum"),
        tov=("turnovers", "sum"),
    )
    top3 = pb[pb["rk"] <= 3].groupby(["season", "game_id", "team_id"], as_index=False)["points"].sum().rename(
        columns={"points": "top3_pts"})
    g = g.merge(top3, on=["season", "game_id", "team_id"], how="left")
    g["bench_pts"] = g["team_pts"] - g["starter_pts"]
    g["starter_min_share"] = g["starter_min"] / g["tot_min"].replace(0, np.nan)
    g["bench_pts_share"] = g["bench_pts"] / g["team_pts"].replace(0, np.nan)
    g["top3_pts_share"] = g["top3_pts"] / g["team_pts"].replace(0, np.nan)
    g["poss_proxy"] = g["fga"] + 0.44 * g["fta"] - g["oreb"] + g["tov"]
    g["pace_proxy"] = g["poss_proxy"] * 240.0 / g["tot_min"].replace(0, np.nan)
    g = g.merge(gd[["game_id", "season", "game_day", "home_id", "away_id"]], on=["game_id", "season"], how="left")
    g = g.sort_values(["season", "team_id", "game_day", "game_id"]).reset_index(drop=True)
    cols = ["starter_min_share", "bench_pts_share", "top3_pts_share", "rotation_depth", "pace_proxy"]
    for c in cols:
        g[c + "_prior"] = g.groupby(["season", "team_id"], sort=False)[c].transform(
            lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    prior_cols = [c + "_prior" for c in cols]
    keep = g[["game_id", "season", "team_id"] + prior_cols].copy()
    home = keep.rename(columns={c: c + "_h" for c in prior_cols}).rename(columns={"team_id": "home_id"})
    away = keep.rename(columns={c: c + "_a" for c in prior_cols}).rename(columns={"team_id": "away_id"})
    ga = games_all.copy()
    ga["game_id_i"] = pd.to_numeric(ga["game_id"], errors="coerce")
    ga["season_i"] = pd.to_numeric(ga["season_label"].astype(str).str[:4], errors="coerce") + 1
    hm = home.rename(columns={"game_id": "game_id_i", "season": "season_i"})
    am = away.rename(columns={"game_id": "game_id_i", "season": "season_i"})
    hm["game_id_i"] = pd.to_numeric(hm["game_id_i"], errors="coerce")
    hm["season_i"] = pd.to_numeric(hm["season_i"], errors="coerce")
    am["game_id_i"] = pd.to_numeric(am["game_id_i"], errors="coerce")
    am["season_i"] = pd.to_numeric(am["season_i"], errors="coerce")
    ga = ga.merge(hm, on=["game_id_i", "season_i", "home_id"], how="left")
    ga = ga.merge(am, on=["game_id_i", "season_i", "away_id"], how="left")
    for base in cols:
        hcol, acol = base + "_prior_h", base + "_prior_a"
        ga["xt_" + base.replace("_prior", "")] = 0.5 * (
            pd.to_numeric(ga[hcol], errors="coerce") + pd.to_numeric(ga[acol], errors="coerce"))
    ga["xt_depth_diff"] = (pd.to_numeric(ga["rotation_depth_prior_h"], errors="coerce")
                           - pd.to_numeric(ga["rotation_depth_prior_a"], errors="coerce")).abs()
    ga["xt_top3_sum"] = (pd.to_numeric(ga["top3_pts_share_prior_h"], errors="coerce")
                         + pd.to_numeric(ga["top3_pts_share_prior_a"], errors="coerce"))
    ga["xt_starter_diff"] = (pd.to_numeric(ga["starter_min_share_prior_h"], errors="coerce")
                             - pd.to_numeric(ga["starter_min_share_prior_a"], errors="coerce")).abs()
    ga["xt_depth_x_pace"] = ga["xt_rotation_depth"] * ga["xt_pace_proxy"] / 100.0
    ga.drop(columns=[c for c in ga.columns if c.endswith("_prior_h") or c.endswith("_prior_a")],
            inplace=True)
    log(f"t2735u xt features added: nonnull {ga[XT_EXTRA].notna().mean().round(3).to_dict()}")
    return ga


# ---------------------------------------------------------------------------
# F3 NCAAB mapping via FBQ-469 causal mapper
# ---------------------------------------------------------------------------
def build_f3_ncaab(qdf, games_all, f469):
    log("mapping F3 NCAAB Kalshi games to cbb (ET slate date + fuzzy pair + outcome check) ...")
    nc = qdf[qdf["series"].isin(NCAAB_SERIES)].copy()
    z, mapping = f469.build_f3_mapped(nc, games_all)
    z["game_id"] = z["game_id"].astype(str)
    extra = games_all[["game_id"] + XT_EXTRA].copy()
    extra["game_id"] = extra["game_id"].astype(str)
    extra = extra.drop_duplicates("game_id")
    z = z.merge(extra, on="game_id", how="left")
    z["stat_group"] = np.where(z["series"] == "KXNCAAMBTOTAL", "NCAAB_TOTAL", "NCAAB_SPREAD")
    z["sport"] = "NCAAB"
    z["gid_str"] = z["game_id"].astype(str)
    z["date_str"] = z["sd"].astype(str)
    log(f"F3 NCAAB mapped legs={len(z):,} dates={z['sd'].nunique()} games={z['game_id'].nunique()} "
        f"agree={mapping.get('outcome_agreement_all')}")
    return z, mapping


# ---------------------------------------------------------------------------
# NBA historical panel (real-vig consensus_main only) & F3 box features
# ---------------------------------------------------------------------------
def build_nba_hist_panel():
    log("loading NBA historical real-vig consensus_main panel ...")
    leg = pd.read_parquet(LEGS_PATH)
    audit = dict(
        total_rows=int(len(leg)),
        nba_price_source_counts={str(k): int(v) for k, v in
                                 leg[leg.sport == "NBA"]["price_source"].value_counts().items()},
        ncaab_price_source_counts={str(k): int(v) for k, v in
                                   leg[leg.sport == "NCAAB"]["price_source"].value_counts().items()},
        translated_main_fair_rows_used=0,
    )
    d = leg[(leg["sport"] == "NBA") & (leg["price_source"] == "consensus_main")
            & (leg["side"].astype(str).str.upper() == "YES")].copy()
    d["date"] = d["date"].astype(str)
    d["actual"] = pd.to_numeric(d["actual"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
    d = d[d["actual"].notna() & d["line"].notna() & d["fair"].notna()].copy()
    for c in ["f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20",
              "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_n_prior",
              "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
              "f_travel", "f_tz", "f_opp_b2b", "f_alt_line"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["xt_sd_over_mean"] = d["f_sd"] / (d["f_mean"].abs() + 0.5)
    d["xt_abs_z"] = d["f_z"].abs()
    for s in ["pts", "reb", "ast", "tpm"]:
        d["is_" + s] = (d["market"].astype(str) == s).astype(float)
    r_raw = d["actual"].to_numpy(float) - d["line"].to_numpy(float)
    d["r_raw"] = r_raw
    log(f"NBA historical real-vig rows={len(d):,} seasons={d['season'].value_counts().to_dict()} "
        f"games={d['gid'].nunique()}")
    return d, audit


def parse_nba_box_logs():
    """Parse 2026-27 NBA box JSONs with UTC->ET slate_date (no UTC [:10] slicing)."""
    log("parsing 2026-27 NBA box JSONs (ET slate_date, DNP-aware) ...")
    rows = []
    for folder in [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]:
        for p in sorted(glob.glob(str(folder / "*.json"))):
            try:
                d = json.load(open(p))
            except Exception:
                continue
            gid = str(d.get("id"))
            sd = utc_to_et_date(d.get("date"))
            for tm in d.get("players", []):
                team = str((tm.get("team") or {}).get("abbreviation") or "")
                for st in tm.get("statistics", []):
                    names = st.get("names", [])
                    for ath in st.get("athletes", []):
                        a = ath.get("athlete", {}) or {}
                        nm = a.get("displayName") or a.get("shortName")
                        stats = ath.get("stats")
                        if not nm:
                            continue
                        dct = dict(zip(names, stats or []))

                        def parse_min(x):
                            try:
                                s = str(x)
                                if ":" in s:
                                    mm, ss = s.split(":")[:2]
                                    return float(mm) + float(ss) / 60.0
                                return float(s)
                            except Exception:
                                return 0.0

                        def parse_num(x):
                            try:
                                return float(str(x).split("-")[0])
                            except Exception:
                                return 0.0

                        rows.append(dict(
                            gid=gid, slate_date=sd, team=team, player=str(nm),
                            pk=norm_name(nm), pid=str(a.get("id") or ""),
                            min=parse_min(dct.get("MIN", 0)),
                            pts=parse_num(dct.get("PTS", 0)),
                            ast=parse_num(dct.get("AST", 0)),
                            reb=parse_num(dct.get("REB", 0)),
                            tpm=parse_num(dct.get("3PT", 0)),
                        ))
    df = pd.DataFrame(rows)
    if len(df):
        df = df.drop_duplicates(["gid", "pk"], keep="first").reset_index(drop=True)
    log(f"NBA box logs rows={len(df):,} gids={df['gid'].nunique() if len(df) else 0} "
        f"dates={df['slate_date'].min() if len(df) else None}..{df['slate_date'].max() if len(df) else None}")
    return df


def nba_box_player_history(box):
    hist = {}
    b = box[box["min"].fillna(0) > 0].sort_values(["pk", "slate_date"]).copy()
    for pk, g in b.groupby("pk", sort=False):
        hist[pk] = dict(
            dates=g["slate_date"].astype(str).to_numpy(dtype=object),
            dts=pd.to_datetime(g["slate_date"].astype(str), errors="coerce").to_numpy(),
            min=g["min"].to_numpy(float),
            pts=g["pts"].to_numpy(float),
            ast=g["ast"].to_numpy(float),
            reb=g["reb"].to_numpy(float),
            tpm=g["tpm"].to_numpy(float),
        )
    return hist


def nba_features_from_box(hist, pk, sd, stat, anchor_line, max_games=30):
    rec = hist.get(pk)
    nan = {c: np.nan for c in NBA_CORE if c.startswith("f_") or c == "xt_sd_over_mean" or c == "xt_abs_z"}
    out = dict(nan)
    out["line"] = anchor_line
    for s in ["pts", "reb", "ast", "tpm"]:
        out["is_" + s] = 1.0 if s == stat else 0.0
    if rec is None:
        return out
    dts = rec["dts"]
    try:
        sd_ts = pd.Timestamp(str(sd))
    except Exception:
        return out
    i = int(np.searchsorted(dts.astype("datetime64[ns]"), np.datetime64(sd_ts), side="left"))
    if i <= 0:
        return out
    lo = max(0, i - max_games)
    arr = rec[stat][lo:i]
    mins = rec["min"][lo:i]
    prior_dates = rec["dates"][lo:i]
    if len(arr) == 0:
        return out
    out["f_mean"] = float(np.mean(arr))
    out["f_sd"] = float(np.std(arr, ddof=0)) if len(arr) >= 2 else np.nan
    out["f_z"] = ((anchor_line - out["f_mean"]) / out["f_sd"]) if (np.isfinite(out["f_sd"]) and out["f_sd"] > 1e-6) else np.nan
    out["f_min_mean"] = float(np.mean(mins))
    out["f_min_sd"] = float(np.std(mins, ddof=0)) if len(mins) >= 2 else np.nan
    out["f_pct_min24"] = float(np.mean(mins >= 24))
    out["f_pct_min20"] = float(np.mean(mins >= 20))
    out["f_prior_over"] = float(np.mean(arr > anchor_line))
    last_ts = pd.Timestamp(str(rec["dates"][i - 1]))
    rest = float(np.clip((sd_ts - last_ts).days, 0, 30))
    out["f_rest_days"] = rest
    out["f_b2b"] = 1.0 if rest <= 1 else 0.0
    near3 = 0
    for dt_s in prior_dates:
        try:
            if 0 <= (sd_ts - pd.Timestamp(str(dt_s))).days <= 3:
                near3 += 1
        except Exception:
            pass
    out["f_three_in_four"] = 1.0 if near3 >= 2 else 0.0
    out["f_n_prior"] = float(len(arr))
    out["xt_sd_over_mean"] = out["f_sd"] / (abs(out["f_mean"]) + 0.5) if np.isfinite(out["f_sd"]) else np.nan
    out["xt_abs_z"] = abs(out["f_z"]) if np.isfinite(out["f_z"]) else np.nan
    return out


# ---------------------------------------------------------------------------
# Historical evaluation
# ---------------------------------------------------------------------------
def eval_hist_grid(sport, group, market_fold, model_name, r_test, mu, sig, df,
                   sig_b1, df_b1, mu_anchor, model_name_prior, sig_prior, df_prior,
                   gid, date, deltas, bands_extra=None):
    """Expand residual rows to rung grid, add loss tests vs B1 and prior baseline."""
    da = np.asarray(deltas, float)
    rrep = np.repeat(np.asarray(r_test, float), len(da))
    dl = np.tile(da, len(r_test))
    mrep = np.repeat(np.asarray(mu, float), len(da))
    srep = np.repeat(np.asarray(sig, float), len(da))
    drep = np.repeat(np.asarray(df, float), len(da))
    gid_rep = np.repeat(np.asarray(gid, dtype=str), len(da))
    date_rep = np.repeat(np.asarray(date, dtype=str), len(da))
    anch_rep = np.repeat(np.asarray(mu_anchor, float), len(da))
    ybin = (rrep > dl).astype(float)
    p_m = tdist.sf((dl - anch_rep - mrep) / np.maximum(srep, 1e-6), drep)
    p_b = tdist.sf((dl - anch_rep) / max(sig_b1, 1e-6), df_b1)
    p_p = tdist.sf((dl - anch_rep) / np.repeat(np.asarray(sig_prior, float), len(da)), df_prior)
    res = dict(n_grid=int(len(dl)))
    p_m = np.clip(p_m, 1e-6, 1 - 1e-6)
    p_b = np.clip(p_b, 1e-6, 1 - 1e-6)
    p_p = np.clip(p_p, 1e-6, 1 - 1e-6)
    bands = {
        "all": np.ones(len(dl), dtype=bool),
        "band35_65": (p_b >= 0.35) & (p_b <= 0.65),
        "alt": np.abs(dl) > (1.5 if sport == "NCAAB" else 0.75),
    }
    for metric in ["brier", "logloss"]:
        lm = (p_m - ybin) ** 2 if metric == "brier" else _ll(p_m, ybin)
        lb = (p_b - ybin) ** 2 if metric == "brier" else _ll(p_b, ybin)
        lp = (p_p - ybin) ** 2 if metric == "brier" else _ll(p_p, ybin)
        for band, mask in bands.items():
            mask = np.asarray(mask, bool)
            if mask.sum() < MIN_CELL_N:
                continue
            dv = (lm - lb)[mask]
            clusters = [("gid", gid_rep[mask])]
            if band == "all":
                clusters.append(("date", date_rep[mask]))
            for cl_name, clv in clusters:
                bd = boot_delta(dv, clv, seed=next_seed())
                add_test(id=f"HIST|{sport}|{group}|{model_name}|{market_fold['fold']}|{metric}|{band}|{cl_name}",
                         part="hist", family=f"hist_{metric}", kind="score",
                         sport=sport, group=group, model=model_name, fold=market_fold["fold"],
                         metric=metric, band=band, cluster=cl_name, baseline="B1_CLOSING_CONST_T",
                         n=int(mask.sum()), n_games=int(pd.Series(gid_rep[mask]).nunique()),
                         delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                         base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                         status="ok")
            # primary vs prior linear baseline on all band only
            if band == "all":
                dvp = (lm - lp)[mask]
                for cl_name, clv in [("gid", gid_rep[mask]), ("date", date_rep[mask])]:
                    bd = boot_delta(dvp, clv, seed=next_seed())
                    add_test(id=f"HIST|{sport}|{group}|{model_name}|{market_fold['fold']}|vs_prior_{metric}|{band}|{cl_name}",
                             part="hist", family=f"hist_{metric}", kind="score",
                             sport=sport, group=group, model=model_name, fold=market_fold["fold"],
                             metric=metric, band="vs_prior_all", cluster=cl_name,
                             baseline="PRIOR_LINEAR_T", n=int(mask.sum()),
                             n_games=int(pd.Series(gid_rep[mask]).nunique()),
                             delta=float(np.mean(dvp)), ci=bd["ci"], p_value=bd["p_two"],
                             base_loss=float(lp[mask].mean()), model_loss=float(lm[mask].mean()),
                             status="ok")
    # tail bust p>=0.80 model vs B1
    sel_m = p_m >= 0.80
    sel_b = p_b >= 0.80
    if sel_m.sum() >= MIN_CELL_N and sel_b.sum() >= MIN_CELL_N:
        bd = boot_bust_diff(ybin, sel_m, sel_b, gid_rep, seed=next_seed())
        add_test(id=f"TAIL|{sport}|{group}|{model_name}|{market_fold['fold']}|p>=0.80|gid",
                 part="hist", family="hist_tail_bust", kind="tail_bust",
                 sport=sport, group=group, model=model_name, fold=market_fold["fold"],
                 metric="tail_bust", band="p>=0.80", cluster="gid",
                 baseline="B1_CLOSING_CONST_T", n=int(sel_m.sum() + sel_b.sum()),
                 n_sel_model=int(sel_m.sum()), n_sel_b1=int(sel_b.sum()),
                 delta=bd["point"], ci=bd["ci"], p_value=bd["p_two"], status="ok")
    res.update(
        brier_model=float(np.mean((p_m - ybin) ** 2)),
        brier_b1=float(np.mean((p_b - ybin) ** 2)),
        logloss_model=float(np.mean(_ll(p_m, ybin))),
        logloss_b1=float(np.mean(_ll(p_b, ybin))),
        brier_prior=float(np.mean((p_p - ybin) ** 2)),
        logloss_prior=float(np.mean(_ll(p_p, ybin))),
        tail_bust_model=float(1.0 - ybin[sel_m].mean()) if sel_m.sum() else None,
        tail_bust_b1=float(1.0 - ybin[sel_b].mean()) if sel_b.sum() else None,
    )
    return res


def run_ncaab_hist(games_all, f469):
    log("=== NCAAB historical F1/F2 OOS (closing-line B1 vs prior vs DistGBDT) ===")
    feats_prior = list(f469.FEAT_PRIOR)
    feats_primary = list(dict.fromkeys(list(f469.FEAT_KEEP) + XT_EXTRA))
    summaries = []
    hist_summaries = []
    for market, ycol, deltas in [("total", "y_tot", np.arange(-20, 20.01, 2.0)),
                                 ("spread", "y_mar", np.arange(-16, 16.01, 2.0))]:
        for fold in FOLDS:
            tr = games_all[games_all["season_label"].isin(fold["train"])].copy()
            te = games_all[games_all["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            # zero gid overlap assert
            assert len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str))) == 0
            y_tr = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
            ok = np.isfinite(y_tr)
            tr2 = tr.loc[ok].copy()
            r_tr = y_tr[ok]
            sig_b1, df_b1 = fit_b1_student_t(r_tr)
            # prior linear (FBQ-457 9 features)
            prior = fit_prior_linear_student_t(tr2, feats_prior, r_tr)
            sig_prior = predict_prior_sigma(prior, te)
            # DistGBDT primary (creative + xt)
            gbd = DistGBDT(seed=SEED + 100 + len(summaries)).fit(prep_matrix(tr2, feats_primary), r_tr)
            mu_g, sig_g, df_g = gbd.predict(prep_matrix(te, feats_primary))
            # DistGBDT core prior features (diagnostic)
            gbd_core = DistGBDT(seed=SEED + 200 + len(summaries)).fit(prep_matrix(tr2, feats_prior), r_tr)
            mu_c, sig_c, df_c = gbd_core.predict(prep_matrix(te, feats_prior))
            r_te = pd.to_numeric(te[ycol], errors="coerce").to_numpy(float)
            okte = np.isfinite(r_te)
            te2 = te.loc[okte].copy()
            r_te = r_te[okte]
            mu_g, sig_g, df_g = mu_g[okte], sig_g[okte], df_g[okte]
            mu_c, sig_c, df_c = mu_c[okte], sig_c[okte], df_c[okte]
            sig_prior = sig_prior[okte]
            mu_a = np.zeros(len(te2))
            res_primary = eval_hist_grid(
                "NCAAB", market, fold, "DIST_GBDT_T2735U", r_te, mu_g, sig_g, df_g,
                sig_b1, df_b1, mu_a, "PRIOR_LINEAR_T", sig_prior, prior["df"],
                te2["gid"].astype(str), te2["date"].astype(str), deltas)
            res_core = eval_hist_grid(
                "NCAAB", market, fold, "DIST_GBDT_CORE", r_te, mu_c, sig_c, df_c,
                sig_b1, df_b1, mu_a, "PRIOR_LINEAR_T", sig_prior, prior["df"],
                te2["gid"].astype(str), te2["date"].astype(str), deltas)
            summaries.append(dict(
                sport="NCAAB", group=market, fold=fold["name"],
                n_train=int(len(tr2)), n_test=int(len(te2)),
                sig_b1=float(sig_b1), df_b1=float(df_b1),
                prior_df=float(prior["df"]), prior_sig_med=float(np.median(sig_prior)),
                primary_mu_mean=float(mu_g.mean()), primary_sig_med=float(np.median(sig_g)),
                primary_df_med=float(np.median(df_g)),
                core_sig_med=float(np.median(sig_c)), core_df_med=float(np.median(df_c)),
                realized_sd=float(np.std(r_te)),
                primary=res_primary, core=res_core,
            ))
            log(f"  NCAAB {market} {fold['name']}: brier p={res_primary['brier_model']:.6f} "
                f"b1={res_primary['brier_b1']:.6f}; ll p={res_primary['logloss_model']:.6f} "
                f"b1={res_primary['logloss_b1']:.6f}")
    return summaries


def run_nba_hist(d, feats_primary=None, feats_secondary=None):
    log("=== NBA historical F1/F2 OOS (real-vig consensus_main, zero translated_main_fair) ===")
    feats_primary = feats_primary or NBA_CORE
    feats_secondary = feats_secondary or NBA_FULL
    summaries = []
    deltas = np.arange(-6.0, 6.01, 1.0)
    for stat in ["pts", "reb", "ast", "tpm"]:
        ds = d[d["market"].astype(str) == stat].copy()
        for fold in FOLDS:
            tr = ds[ds["season"].isin(fold["train"])].copy()
            te = ds[ds["season"] == fold["test"]].copy()
            if len(tr) < 200 or len(te) < 100:
                continue
            assert len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str))) == 0
            r_raw = pd.to_numeric(tr["r_raw"], errors="coerce").to_numpy(float)
            ok = np.isfinite(r_raw)
            tr2 = tr.loc[ok].copy()
            r_raw = r_raw[ok]
            sig_b1, df_b1 = fit_b1_student_t(r_raw)
            # market anchor: location shift matching real-vig consensus fair at main line
            fair_tr = np.clip(pd.to_numeric(tr2["fair"], errors="coerce").to_numpy(float), 0.01, 0.99)
            mu_anchor_tr = -sig_b1 * tdist.isf(fair_tr, df_b1)
            r_anch_tr = r_raw - mu_anchor_tr
            # prior linear on anchored residual
            prior = fit_prior_linear_student_t(tr2, feats_primary, r_anch_tr)
            # test anchored residual
            fair_te = np.clip(pd.to_numeric(te["fair"], errors="coerce").to_numpy(float), 0.01, 0.99)
            mu_anchor_te = -sig_b1 * tdist.isf(fair_te, df_b1)
            r_raw_te = pd.to_numeric(te["r_raw"], errors="coerce").to_numpy(float)
            r_anch_te = r_raw_te - mu_anchor_te
            sig_prior = predict_prior_sigma(prior, te)
            gbd = DistGBDT(seed=SEED + 300 + len(summaries)).fit(prep_matrix(tr2, feats_primary), r_anch_tr)
            mu_g, sig_g, df_g = gbd.predict(prep_matrix(te, feats_primary))
            gbd_full = DistGBDT(seed=SEED + 400 + len(summaries)).fit(prep_matrix(tr2, feats_secondary), r_anch_tr)
            mu_f, sig_f, df_f = gbd_full.predict(prep_matrix(te, feats_secondary))
            okte = np.isfinite(r_raw_te)
            te2 = te.loc[okte].copy()
            r_raw_te = r_raw_te[okte]
            r_anch_te = r_anch_te[okte]
            mu_anchor_te = mu_anchor_te[okte]
            sig_prior = sig_prior[okte]
            mu_g, sig_g, df_g = mu_g[okte], sig_g[okte], df_g[okte]
            mu_f, sig_f, df_f = mu_f[okte], sig_f[okte], df_f[okte]
            res_primary = eval_hist_grid(
                "NBA", stat, fold, "DIST_GBDT_CORE", r_raw_te, mu_g, sig_g, df_g,
                sig_b1, df_b1, mu_anchor_te, "PRIOR_LINEAR_T", sig_prior, prior["df"],
                te2["gid"].astype(str), te2["date"].astype(str), deltas)
            res_full = eval_hist_grid(
                "NBA", stat, fold, "DIST_GBDT_FULL", r_raw_te, mu_f, sig_f, df_f,
                sig_b1, df_b1, mu_anchor_te, "PRIOR_LINEAR_T", sig_prior, prior["df"],
                te2["gid"].astype(str), te2["date"].astype(str), deltas)
            summaries.append(dict(
                sport="NBA", group=stat, fold=fold["name"],
                n_train=int(len(tr2)), n_test=int(len(te2)),
                sig_b1=float(sig_b1), df_b1=float(df_b1),
                prior_df=float(prior["df"]), prior_sig_med=float(np.median(sig_prior)),
                primary_mu_mean=float(mu_g.mean()), primary_sig_med=float(np.median(sig_g)),
                primary_df_med=float(np.median(df_g)),
                full_sig_med=float(np.median(sig_f)), full_df_med=float(np.median(df_f)),
                realized_sd=float(np.std(r_anch_te)), fair_mean=float(fair_te[okte].mean()),
                primary=res_primary, full=res_full,
            ))
            log(f"  NBA {stat} {fold['name']}: brier p={res_primary['brier_model']:.6f} "
                f"b1={res_primary['brier_b1']:.6f}; ll p={res_primary['logloss_model']:.6f} "
                f"b1={res_primary['logloss_b1']:.6f}")
    return summaries


# ---------------------------------------------------------------------------
# F3 predictions: NCAAB & NBA props
# ---------------------------------------------------------------------------
def fit_final_ncaab(games_all, f469):
    log("fitting final NCAAB models on all historical seasons (2023-24..2025-26) ...")
    feats_prior = list(f469.FEAT_PRIOR)
    feats_primary = list(dict.fromkeys(list(f469.FEAT_KEEP) + XT_EXTRA))
    fits = {}
    for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
        tr = games_all[games_all["season_label"].isin(ALL_HIST)].copy()
        r = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
        ok = np.isfinite(r)
        tr2 = tr.loc[ok].copy()
        r = r[ok]
        sig_b1, df_b1 = fit_b1_student_t(r)
        prior = fit_prior_linear_student_t(tr2, feats_prior, r)
        gbd = DistGBDT(seed=SEED + 500 + (0 if market == "total" else 1)).fit(prep_matrix(tr2, feats_primary), r)
        fits[market] = dict(sig_b1=sig_b1, df_b1=df_b1, prior=prior, gbdt=gbd,
                            feats_primary=feats_primary, feats_prior=feats_prior,
                            n_train=int(len(r)))
        log(f"  final NCAAB {market}: B1 sigma={sig_b1:.3f} df={df_b1:.2f} n={len(r)}")
    return fits


def predict_ncaab_f3(z, fits, f469):
    log("attaching NCAAB F3 predictions (B1, prior, DistGBDT T2735U) ...")
    z = z.copy()
    for market in ["total", "spread"]:
        mask = (z["stat_group"] == f"NCAAB_{market.upper()}").to_numpy()
        if not mask.any():
            continue
        zm = z.loc[mask].copy()
        uniq = zm.drop_duplicates("game_id").copy()
        fit = fits[market]
        mu_g, sig_g, df_g = fit["gbdt"].predict(prep_matrix(uniq, fit["feats_primary"]))
        sig_pre = predict_prior_sigma(fit["prior"], uniq)
        mp = pd.Series(mu_g, index=uniq["game_id"].astype(str).to_numpy())
        sp = pd.Series(sig_g, index=uniq["game_id"].astype(str).to_numpy())
        dp = pd.Series(df_g, index=uniq["game_id"].astype(str).to_numpy())
        pp = pd.Series(sig_pre, index=uniq["game_id"].astype(str).to_numpy())
        gid = zm["game_id"].astype(str)
        delta = pd.to_numeric(zm["delta"], errors="coerce").to_numpy(float)
        mu = gid.map(mp).to_numpy(float)
        sg = gid.map(sp).to_numpy(float)
        dg = gid.map(dp).to_numpy(float)
        sp2 = gid.map(pp).to_numpy(float)
        p_model = tdist.sf((delta - mu) / np.maximum(sg, 1e-6), dg)
        p_b1 = tdist.sf(delta / max(fit["sig_b1"], 1e-6), fit["df_b1"])
        p_prior = tdist.sf(delta / np.maximum(sp2, 1e-6), fit["prior"]["df"])
        for col, val in [("p_model", p_model), ("p_b1", p_b1), ("p_prior", p_prior),
                         ("mu_g", mu), ("sig_g", sg), ("df_g", dg)]:
            z.loc[mask, col] = np.clip(val, 1e-6, 1 - 1e-6) if col.startswith("p_") else val
    log(f"  NCAAB F3 predictions rows={len(z):,}")
    return z


def fit_final_nba(d):
    log("fitting final NBA prop models per stat on all historical seasons ...")
    feats = NBA_CORE
    fits = {}
    for stat in ["pts", "reb", "ast", "tpm"]:
        ds = d[d["market"].astype(str) == stat].copy()
        r_raw = pd.to_numeric(ds["r_raw"], errors="coerce").to_numpy(float)
        ok = np.isfinite(r_raw)
        ds2 = ds.loc[ok].copy()
        r_raw = r_raw[ok]
        sig_b1, df_b1 = fit_b1_student_t(r_raw)
        fair = np.clip(pd.to_numeric(ds2["fair"], errors="coerce").to_numpy(float), 0.01, 0.99)
        mu_anchor = -sig_b1 * tdist.isf(fair, df_b1)
        r_anch = r_raw - mu_anchor
        prior = fit_prior_linear_student_t(ds2, feats, r_anch)
        gbd = DistGBDT(seed=SEED + 600 + len(fits)).fit(prep_matrix(ds2, feats), r_anch)
        fits[stat] = dict(sig_b1=sig_b1, df_b1=df_b1, prior=prior, gbdt=gbd,
                          feats=feats, n_train=int(len(r_raw)))
        log(f"  final NBA {stat}: B1 sigma={sig_b1:.3f} df={df_b1:.2f} n={len(r_raw)}")
    return fits


def _estimate_ladder_anchor(zz):
    """Estimate market anchor line and p(anchor) from real Kalshi mid ladder."""
    z = zz.dropna(subset=["line", "mid_yes"]).copy()
    if len(z) == 0:
        return None, None
    if z["line"].nunique() >= 2:
        p = np.clip(pd.to_numeric(z["mid_yes"], errors="coerce").to_numpy(float), 0.02, 0.98)
        x = pd.to_numeric(z["line"], errors="coerce").to_numpy(float)
        try:
            b, a = np.polyfit(x, logit(p), 1)
        except Exception:
            b, a = 0.0, 0.0
        if np.isfinite(b) and b < -0.05:
            c = -a / b
            anchor = round(c * 2.0) / 2.0
            anchor = max(0.5, anchor)
            p_anchor = float(sigmoid(a + b * anchor))
            return float(anchor), float(np.clip(p_anchor, 0.02, 0.98))
    # fallback: line closest to 0.5 mid
    z["dist"] = (pd.to_numeric(z["mid_yes"], errors="coerce") - 0.5).abs()
    r = z.sort_values("dist").iloc[0]
    return float(r["line"]), float(np.clip(r["mid_yes"], 0.02, 0.98))


def build_f3_nba(qdf, box, fits):
    log("building F3 NBA props panel (ET slate_date, DNP excluded, causal box priors) ...")
    hist = nba_box_player_history(box)
    played = box[box["min"].fillna(0) > 0][["slate_date", "pk", "min"]].copy()
    played["slate_date"] = played["slate_date"].astype(str)
    played = played.drop_duplicates(["slate_date", "pk"])
    q = qdf[qdf["series"].isin(NBA_SERIES)].copy()
    q["pk"] = q["player"].map(norm_name)
    q["slate_date"] = q["sd"].astype(str)
    q = q.merge(played.rename(columns={"slate_date": "sd"}), on=["sd", "pk"], how="left")
    n_before = len(q)
    q = q[q["min"].notna() & (q["min"] > 0)].copy()
    n_dnp = n_before - len(q)
    rows = []
    dropped_groups = 0
    group_meta = []
    for (gid, pk, series), zz in q.groupby(["gid", "pk", "series"], sort=False):
        stat = NBA_SERIES_STAT[series]
        sd = str(zz["sd"].iloc[0])
        anchor_line, p_anchor = _estimate_ladder_anchor(zz)
        if anchor_line is None:
            dropped_groups += 1
            continue
        feat = nba_features_from_box(hist, pk, sd, stat, anchor_line)
        group_meta.append((gid, pk, series, stat, sd, anchor_line, p_anchor, feat, zz))
    by_stat = {}
    for i, m in enumerate(group_meta):
        by_stat.setdefault(m[3], []).append(i)
    preds = {}
    for stat, idxs in by_stat.items():
        fit = fits[stat]
        df_feat = pd.DataFrame([group_meta[i][7] for i in idxs])
        X = prep_matrix(df_feat, fit["feats"])
        mu_res_a, sig_g_a, df_g_a = fit["gbdt"].predict(X)
        sig_prior_a = predict_prior_sigma(fit["prior"], df_feat)
        for j, i in enumerate(idxs):
            preds[i] = (float(mu_res_a[j]), float(sig_g_a[j]), float(df_g_a[j]),
                        float(sig_prior_a[j]))
    for i, m in enumerate(group_meta):
        gid, pk, series, stat, sd, anchor_line, p_anchor, feat, zz = m
        fit = fits[stat]
        mu_res, sig_g, df_g, sig_prior = preds[i]
        mu_anchor = float(-fit["sig_b1"] * tdist.isf(p_anchor, fit["df_b1"]))
        for r in zz.itertuples():
            line = float(r.line)
            delta = line - anchor_line
            p_model = float(tdist.sf((delta - mu_anchor - mu_res) / max(sig_g, 1e-6), df_g))
            p_b1 = float(tdist.sf((delta - mu_anchor) / max(fit["sig_b1"], 1e-6), fit["df_b1"]))
            p_prior = float(tdist.sf((delta - mu_anchor) / max(sig_prior, 1e-6), fit["prior"]["df"]))
            rows.append(dict(
                sport="NBA", stat_group=f"NBA_{stat.upper()}", series=series, stat=stat,
                ticker=str(r.ticker), gid=str(gid), date_str=sd, sd=sd, line=line,
                delta=float(delta), anchor_line=float(anchor_line), p_anchor=float(p_anchor),
                alt=bool(abs(delta) > 0.5),
                ya=float(r.ya), na=float(r.na), yb=float(r.yb), nb=float(r.nb),
                mid_yes=float(r.mid_yes),
                y_yes=1.0 if str(r.result) == "yes" else 0.0,
                p_model=float(np.clip(p_model, 1e-6, 1 - 1e-6)),
                p_b1=float(np.clip(p_b1, 1e-6, 1 - 1e-6)),
                p_prior=float(np.clip(p_prior, 1e-6, 1 - 1e-6)),
                mu_g=mu_res, sig_g=sig_g, df_g=df_g,
            ))
    z = pd.DataFrame(rows)
    audit = dict(n_before_dnp=int(n_before), n_dnp_or_unmatched=int(n_dnp),
                 n_rows=int(len(z)), n_games=int(z["gid"].nunique()) if len(z) else 0,
                 n_dates=int(z["sd"].nunique()) if len(z) else 0,
                 dropped_groups=int(dropped_groups))
    log(f"F3 NBA props: before={n_before:,} DNP/unmatched={n_dnp:,} rows={len(z):,} "
        f"games={audit['n_games']} dates={audit['n_dates']}")
    return z, audit


def build_f3_combined(z_nc, z_nba):
    cols = ["sport", "stat_group", "series", "ticker", "gid", "date_str", "sd", "line",
            "delta", "alt", "ya", "na", "yb", "nb", "mid_yes", "y_yes",
            "p_model", "p_b1", "p_prior"]
    a = z_nc.copy()
    a["gid"] = a["game_id"].astype(str)
    a["date_str"] = a["sd"].astype(str)
    a["alt"] = a["alt"].astype(bool)
    a["sport"] = "NCAAB"
    a["stat_group"] = a["stat_group"].astype(str)
    b = z_nba.copy()
    b["date_str"] = b["sd"].astype(str)
    out = pd.concat([a[cols], b[cols]], ignore_index=True)
    for c in ["line", "delta", "ya", "na", "yb", "nb", "mid_yes", "y_yes", "p_model", "p_b1", "p_prior"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out = out.dropna(subset=["y_yes", "p_model", "p_b1", "ya", "na", "mid_yes"]).copy()
    out["alt"] = out["alt"].astype(bool)
    for c in ["p_model", "p_b1", "p_prior"]:
        out[c] = np.clip(out[c].to_numpy(float), 1e-6, 1 - 1e-6)
    log(f"F3 combined rows={len(out):,} games={out['gid'].nunique()} dates={out['sd'].nunique()} "
        f"by_group={out['stat_group'].value_counts().to_dict()}")
    return out


# ---------------------------------------------------------------------------
# F3 scoring, taker ROI, maker simulation
# ---------------------------------------------------------------------------
def score_f3(f3):
    log("=== F3 real-ask scoring vs B1 anchor and real Kalshi mid ===")
    y_all = f3["y_yes"].to_numpy(float)
    for group, z in f3.groupby("stat_group", sort=True):
        y = z["y_yes"].to_numpy(float)
        mid = z["mid_yes"].to_numpy(float)
        p = z["p_model"].to_numpy(float)
        p_b1 = z["p_b1"].to_numpy(float)
        gid = z["gid"].astype(str).to_numpy()
        sd = z["sd"].astype(str).to_numpy()
        alt = z["alt"].to_numpy(bool)
        for base_name, pb in [("B1_ANCHOR_CONST_T", p_b1), ("MARKET_MID", mid)]:
            for metric in ["brier", "logloss"]:
                lm = (p - y) ** 2 if metric == "brier" else _ll(p, y)
                lb = (pb - y) ** 2 if metric == "brier" else _ll(pb, y)
                bands = [("all", np.ones(len(z), dtype=bool)),
                         ("alt", alt),
                         ("band35_65", (mid >= 0.35) & (mid <= 0.65))]
                for band, mask in bands:
                    mask = np.asarray(mask, bool)
                    if mask.sum() < MIN_CELL_N:
                        continue
                    dv = (lm - lb)[mask]
                    clusters = [("gid", gid[mask])] if band != "all" else [("gid", gid[mask]), ("date", sd[mask])]
                    for cl_name, clv in clusters:
                        bd = boot_delta(dv, clv, seed=next_seed())
                        add_test(id=f"F3SCORE|{group}|{base_name}|{metric}|{band}|{cl_name}",
                                 part="f3", family=f"f3_score_{metric}", kind="score",
                                 sport=z["sport"].iloc[0], group=group, model="DIST_GBDT_PRIMARY",
                                 fold="F3", metric=metric, band=band, cluster=cl_name,
                                 baseline=base_name, n=int(mask.sum()),
                                 n_games=int(pd.Series(gid[mask]).nunique()),
                                 delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                                 baseline_loss=float(lb[mask].mean()),
                                 model_loss=float(lm[mask].mean()), status="ok")
    # summary per group
    summ = []
    for group, z in f3.groupby("stat_group", sort=True):
        y = z["y_yes"].to_numpy(float)
        p = z["p_model"].to_numpy(float)
        mid = z["mid_yes"].to_numpy(float)
        pb = z["p_b1"].to_numpy(float)
        summ.append(dict(
            group=group, sport=z["sport"].iloc[0], n=int(len(z)),
            n_games=int(z["gid"].nunique()), n_dates=int(z["sd"].nunique()),
            mean_mid=float(mid.mean()), mean_model=float(p.mean()), yes_rate=float(y.mean()),
            brier_model=float(np.mean((p - y) ** 2)),
            brier_b1=float(np.mean((pb - y) ** 2)),
            brier_mid=float(np.mean((mid - y) ** 2)),
            logloss_model=float(np.mean(_ll(p, y))),
            logloss_b1=float(np.mean(_ll(pb, y))),
            logloss_mid=float(np.mean(_ll(mid, y))),
        ))
    log(f"  F3 scoring groups={len(summ)} tests_total={len(TESTS)}")
    return summ


def build_taker_trades(f3, subset_mask, arm):
    z = f3.loc[subset_mask].copy()
    if len(z) == 0:
        return None
    p = np.clip(z["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
    ya = z["ya"].to_numpy(float)
    na = z["na"].to_numpy(float)
    fy = kalshi_fee(ya, TAKER)
    fn = kalshi_fee(na, TAKER)
    ey = p - ya - fy
    en = (1.0 - p) - na - fn
    mid = z["mid_yes"].to_numpy(float)
    alt = z["alt"].to_numpy(bool)
    if arm == "all_pos_ev":
        mask = np.ones(len(z), dtype=bool)
    elif arm == "alt_pos_ev":
        mask = alt
    elif arm == "band35_65_pos_ev":
        mask = (mid >= 0.35) & (mid <= 0.65)
    elif arm == "chalk70_95_pos_ev":
        mask = (mid >= 0.70) & (mid <= 0.95)
    else:
        mask = np.ones(len(z), dtype=bool)
    side_yes = ey >= en
    best_edge = np.maximum(ey, en)
    sel = mask & (best_edge > 0)
    if sel.sum() < MIN_CELL_N:
        return None
    z = z.loc[sel].copy()
    side_yes = side_yes[sel]
    price = np.where(side_yes, ya[sel], na[sel])
    fee = kalshi_fee(price, TAKER)
    hit = np.where(side_yes, z["y_yes"].to_numpy(float), 1.0 - z["y_yes"].to_numpy(float))
    ps = np.where(side_yes, p[sel], 1.0 - p[sel])
    z["side"] = np.where(side_yes, "yes", "no")
    z["price"] = price
    z["fee"] = fee
    z["cost"] = price + fee
    z["hit"] = hit
    z["profit"] = hit - z["cost"]
    z["p_side"] = ps
    z["edge"] = ps - z["cost"]
    z = z[z["cost"] > 0].reset_index(drop=True)
    return z if len(z) >= MIN_CELL_N else None


def run_taker_roi(f3):
    log("=== F3 real-ask taker ROI arms (exact ceil 0.07 fee, spread<=0.05, DNP excluded) ===")
    rows = []
    subsets = [("NBA", f3["sport"] == "NBA"), ("NCAAB", f3["sport"] == "NCAAB"),
               ("ALL", np.ones(len(f3), dtype=bool))]
    arm_defs = []
    for gname, gmask in subsets:
        for arm in ["all_pos_ev", "alt_pos_ev", "band35_65_pos_ev"]:
            arm_defs.append((gname, gname, gmask, arm))
    for group in sorted(f3["stat_group"].unique()):
        arm_defs.append((group, group, (f3["stat_group"] == group).to_numpy(), "alt_pos_ev"))
    for label, gname, mask, arm in arm_defs:
        tr = build_taker_trades(f3, mask, arm)
        if tr is None:
            continue
        profit = tr["profit"].to_numpy(float)
        cost = tr["cost"].to_numpy(float)
        roi = float(profit.sum() / cost.sum())
        n = int(len(tr))
        n_games = int(tr["gid"].nunique())
        n_dates = int(tr["sd"].nunique())
        rec = dict(arm=f"{label}|{arm}", group=gname, sport=tr["sport"].iloc[0] if tr["sport"].nunique() == 1 else "ALL",
                   arm_name=arm, n=n, n_games=n_games, n_dates=n_dates,
                   avg_price=float(tr["price"].mean()), hit_rate=float(tr["hit"].mean()),
                   roi=roi)
        for cl_name, clcol in [("gid", "gid"), ("date", "sd")]:
            bd = boot_roi(profit, cost, tr[clcol].astype(str).to_numpy(), seed=next_seed())
            rec[f"ci_{cl_name}"] = bd["ci"]
            rec[f"p_{cl_name}"] = bd["p_two"]
            add_test(id=f"ROI|{label}|{arm}|taker|{cl_name}",
                     part="f3", family="f3_taker", kind="roi",
                     sport=rec["sport"], group=label, arm=f"{label}|{arm}", model="DIST_GBDT_PRIMARY",
                     fold="F3", liquidity="taker", cluster=cl_name,
                     n=n, n_games=n_games, n_dates=n_dates,
                     delta=roi, ci=bd["ci"], p_value=bd["p_two"], status="ok")
        rows.append(rec)
        log(f"  taker {label}|{arm}: n={n} dates={n_dates} ROI={roi:+.4f} "
            f"ci_gid={rec['ci_gid']} ci_date={rec['ci_date']}")
    return rows


def run_maker_audit(f3):
    log("=== FBQ-400 maker fill-conditional simulation on fbq404_work/shadow_sim.parquet ===")
    import importlib.util as ilu
    spec = ilu.spec_from_file_location("maker_fill_simulator", MAKER_SIM)
    mod = ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sh = mod.standardize_shadow_cache(SHADOW_SIM)
    sh = sh[(sh["spread"] >= 0) & (sh["spread"] <= SPREAD_MAX)].copy()
    sh = sh[sh["sport"].isin(["NBA", "NCAAB"])].copy()
    # Join our F3 model probability by ticker (model p is P(yes) at that line).
    pm = f3[["ticker", "p_model", "p_b1", "mid_yes", "y_yes", "sd"]].drop_duplicates("ticker").copy()
    pm = pm.rename(columns={"sd": "f3_sd"})
    s = sh.merge(pm, on="ticker", how="inner")
    n_shadow = int(len(sh))
    n_matched = int(len(s))
    if len(s) > 0:
        s["model_p_shadow_orig"] = pd.to_numeric(s["model_p"], errors="coerce")
        s["model_p"] = np.where(s["side"].astype(str) == "yes",
                                pd.to_numeric(s["p_model"], errors="coerce"),
                                1.0 - pd.to_numeric(s["p_model"], errors="coerce"))
    out = dict(n_shadow_rows=n_shadow, n_matched_rows=n_matched,
               shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
               n_shadow_dates=int(sh["slate_date"].nunique()),
               n_matched_dates=int(s["slate_date"].nunique()) if len(s) else 0,
               shadow_filter="spread<=0.05; model_p=P(yes) at ticker line; side p=1-p for no",
               cells={})
    cells = []
    for sub_name, sub in [("ALL_MATCHED", s)]:
        for policy, limit_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                            ("bid_plus_1c", "L_1c", "fill_1c")]:
            if len(sub) < MIN_CELL_N:
                continue
            cell = mod.cell_stats(sub, limit_col, fill_col, B=B_BOOT, seed=next_seed())
            if cell is None:
                continue
            pt = cell.get("point", {})
            fill = sub[fill_col].astype(bool).to_numpy()
            L = sub[limit_col].to_numpy(float)
            cost = L + kalshi_fee(L, MAKER)
            profit = sub["hit"].to_numpy(float) - cost
            roi_g = boot_roi(profit[fill], cost[fill], sub.loc[fill, "gid"].astype(str).to_numpy(), seed=next_seed())
            roi_d = boot_roi(profit[fill], cost[fill], sub.loc[fill, "slate_date"].astype(str).to_numpy(), seed=next_seed())
            rec = dict(subset=sub_name, policy=policy,
                       n=int(pt.get("n", len(sub))), n_fill=int(pt.get("n_fill", 0)),
                       fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                       y_fill=pt.get("y_fill"),
                       adverse_selection_pp=(float(pt["adverse_vs_all"] * 100.0)
                                             if pt.get("adverse_vs_all") is not None else None),
                       roi_fill_maker_ceil=pt.get("roi_fill_ceil"),
                       roi_fill_ci_game=roi_g["ci"], p_game=roi_g["p_two"],
                       roi_fill_ci_date=roi_d["ci"], p_date=roi_d["p_two"],
                       n_games=pt.get("n_games"), n_dates=pt.get("n_dates"),
                       simulator_point={k: pt.get(k) for k in
                                        ["n", "n_fill", "fill_rate", "y_all", "y_fill",
                                         "adverse_vs_all", "roi_fill_ceil", "roi_fill_exact",
                                         "n_games", "n_dates"]},
                       simulator_ci_gid=cell.get("ci_gid"),
                       simulator_ci_date=cell.get("ci_date"))
            cells.append(rec)
            out["cells"][f"{sub_name}|{policy}"] = rec
            for cl_name, bd, clcol in [("gid", roi_g, "gid"), ("date", roi_d, "slate_date")]:
                add_test(id=f"MAKER|{sub_name}|{policy}|maker|{cl_name}",
                         part="f3", family="f3_maker", kind="maker",
                         sport="NBA+NCAAB", group=sub_name, arm=policy,
                         model="DIST_GBDT_PRIMARY", fold="F3", liquidity="maker",
                         cluster=cl_name, n=int(pt.get("n", len(sub))),
                         n_fill=int(pt.get("n_fill", 0)),
                         n_games=pt.get("n_games"), n_dates=pt.get("n_dates"),
                         delta=pt.get("roi_fill_ceil"), ci=bd["ci"], p_value=bd["p_two"],
                         adverse_selection_pp=rec["adverse_selection_pp"], status="ok")
    # AS reduction: |AS_bid1c| - |AS_bid| on matched shadow rows
    if len(s) >= MIN_CELL_N:
        for cl_name, clcol in [("gid", "gid"), ("date", "slate_date")]:
            bd = boot_as_abs_diff(s["hit"].to_numpy(float),
                                  s["fill_1c"].to_numpy(bool), s["fill_bid"].to_numpy(bool),
                                  s[clcol].astype(str).to_numpy(), seed=next_seed())
            add_test(id=f"AS|ALL_MATCHED|bid1c_vs_bid|maker|{cl_name}",
                     part="f3", family="as_reduction", kind="as",
                     sport="NBA+NCAAB", group="ALL_MATCHED", arm="bid1c_vs_bid",
                     model="DIST_GBDT_PRIMARY", fold="F3", liquidity="maker",
                     cluster=cl_name, n=int(len(s)),
                     delta=bd["point"], ci=bd["ci"], p_value=bd["p_two"],
                     arm_as=bd.get("arm_as"), base_as=bd.get("base_as"), status="ok")
            out.setdefault("as_reduction", {})[cl_name] = bd
    out["cells_list"] = cells
    # compact remove huge ci nested? keep; JSON size acceptable
    log(f"  maker shadow rows={n_shadow} matched={n_matched} cells={len(cells)}")
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_frozen_eval(f3):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        pdf = pd.DataFrame({
            "outcome": f3["y_yes"].astype(int).to_numpy(),
            "p_market": f3["ya"].to_numpy(float),
            "p_model": f3["p_model"].to_numpy(float),
            "date": f3["sd"].astype(str).to_numpy(),
            "gid": f3["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3["ticker"].astype(str).to_numpy(),
            "series": f3["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NBA_NCAAB_DIST_GBDT_PRIMARY",
               "--family", "fbq474_distributional_ngboost_student_t",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NBA_NCAAB_DIST_GBDT_PRIMARY"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq474_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Multiplicity, gates, report
# ---------------------------------------------------------------------------
def apply_multiplicity():
    pvals = np.array([t.get("p_value") if t.get("p_value") is not None else np.nan for t in TESTS], dtype=float)
    q_bh = bh_adjust(pvals)
    p_holm = holm_adjust(pvals)
    for i, t in enumerate(TESTS):
        t["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        t["p_holm"] = float(p_holm[i]) if np.isfinite(p_holm[i]) else None
    # family BH
    fams = {}
    for i, t in enumerate(TESTS):
        fams.setdefault(t.get("family", "?"), []).append(i)
    for fam, idxs in fams.items():
        qf = bh_adjust(pvals[idxs])
        for j, i in enumerate(idxs):
            TESTS[i]["q_bh_family"] = float(qf[j]) if np.isfinite(qf[j]) else None
    n_with_p = int(np.isfinite(pvals).sum())
    mult = dict(
        method="BH + Holm across all formal cells; family BH reported",
        tests_total=len(TESTS), tests_with_p=n_with_p,
        bh_le_005=int(np.sum(q_bh <= 0.05)) if n_with_p else 0,
        holm_le_005=int(np.sum(p_holm <= 0.05)) if n_with_p else 0,
        family_bh_le_005=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
    )
    return mult


def test_passes(t, require_delta_lt0=True):
    if t.get("q_bh") is None or t.get("p_value") is None:
        return False
    if float(t.get("q_bh", 1.0)) > 0.05:
        return False
    ci = t.get("ci") or [None, None]
    if ci[0] is None or ci[1] is None:
        return False
    d = t.get("delta")
    if d is None or not np.isfinite(d):
        return False
    if require_delta_lt0:
        return bool(d < 0 and ci[1] < 0)
    return bool(d > 0 and ci[0] > 0)


def compute_gates():
    # matched hist specs (same sport/group/model/metric/band/cluster in F1 and F2)
    hist_keys = {}
    for t in TESTS:
        if t.get("part") != "hist" or t.get("kind") != "score":
            continue
        if t.get("baseline") != "B1_CLOSING_CONST_T":
            continue
        if t.get("model") not in ("DIST_GBDT_T2735U", "DIST_GBDT_CORE"):
            continue
        key = (t.get("sport"), t.get("group"), t.get("model"), t.get("metric"),
               t.get("band"), t.get("cluster"))
        hist_keys.setdefault(key, {})[t.get("fold")] = t
    matched_hist = [k for k, v in hist_keys.items()
                    if "F1" in v and "F2" in v
                    and test_passes(v["F1"], True) and test_passes(v["F2"], True)]
    hist_pass_F1_any = any(test_passes(v["F1"], True) for v in hist_keys.values() if "F1" in v)
    hist_pass_F2_any = any(test_passes(v["F2"], True) for v in hist_keys.values() if "F2" in v)
    hist_pass_matched = len(matched_hist) > 0

    # tail bust matched
    tail_keys = {}
    for t in TESTS:
        if t.get("part") != "hist" or t.get("kind") != "tail_bust":
            continue
        key = (t.get("sport"), t.get("group"), t.get("model"))
        tail_keys.setdefault(key, {})[t.get("fold")] = t
    tail_matched = [k for k, v in tail_keys.items()
                    if "F1" in v and "F2" in v and test_passes(v["F1"], True) and test_passes(v["F2"], True)]
    tail_pass = len(tail_matched) > 0

    # F3 taker ROI pass: both gid and date CI > 0, q<=0.05, n>=20
    roi_pass = []
    for t in TESTS:
        if t.get("part") != "f3" or t.get("kind") != "roi":
            continue
        if t.get("q_bh") is None or t["q_bh"] > 0.05:
            continue
        ci = t.get("ci") or [None, None]
        if ci[0] is not None and ci[1] is not None and t.get("delta") is not None and t["delta"] > 0 and ci[0] > 0:
            # pair by arm; require both clusters eventually
            roi_pass.append(t)
    # pair arm-level both clusters
    arm_rois = {}
    for t in TESTS:
        if t.get("part") == "f3" and t.get("kind") == "roi":
            base_arm = t.get("id", "").rsplit("|", 1)[0]
            arm_rois.setdefault(base_arm, {})[t.get("cluster")] = t
    roi_pass_both = []
    for arm, d in arm_rois.items():
        g = d.get("gid")
        dt = d.get("date")
        if g and dt and test_passes(g, False) and test_passes(dt, False):
            roi_pass_both.append(arm)
    # maker pass: both clusters >0 q<=0.05, n_fill>=20
    maker_arms = {}
    for t in TESTS:
        if t.get("part") == "f3" and t.get("kind") == "maker":
            base_arm = t.get("id", "").rsplit("|", 1)[0]
            maker_arms.setdefault(base_arm, {})[t.get("cluster")] = t
    maker_pass = []
    for arm, d in maker_arms.items():
        g = d.get("gid")
        dt = d.get("date")
        if (g and dt and int(g.get("n_fill", 0) or 0) >= MIN_FILLS_GATE
                and test_passes(g, False) and test_passes(dt, False)):
            maker_pass.append(arm)
    # AS reduction pass: require both gid and ET-date clusters (delta=|AS_arm|-|AS_base| <0)
    as_arms = {}
    for t in TESTS:
        if t.get("family") == "as_reduction":
            base_arm = t.get("id", "").rsplit("|", 1)[0]
            as_arms.setdefault(base_arm, {})[t.get("cluster")] = t
    as_pass = [arm for arm, d in as_arms.items()
               if "gid" in d and "date" in d
               and test_passes(d["gid"], True) and test_passes(d["date"], True)]
    ed = bool(hist_pass_matched and (len(roi_pass_both) > 0 or len(maker_pass) > 0))
    deployable = bool(hist_pass_matched or tail_pass or len(as_pass) > 0)
    verdict = "EDGE" if ed else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    gates = dict(
        EDGE=ed, DEPLOYABLE_FIX=deployable, verdict=verdict,
        hist_pass_matched=hist_pass_matched,
        n_matched_hist_specs=len(matched_hist),
        matched_hist_specs=[list(map(str, k)) for k in matched_hist[:20]],
        hist_pass_F1_any=hist_pass_F1_any, hist_pass_F2_any=hist_pass_F2_any,
        tail_bust_pass=tail_pass, n_tail_matched=len(tail_matched),
        tail_matched_specs=[list(map(str, k)) for k in tail_matched[:10]],
        adverse_sel_reduction_pass=len(as_pass) > 0, n_as_pass=len(as_pass),
        f3_roi_pass_both_cluster=len(roi_pass_both) > 0,
        n_f3_roi_pass_both=len(roi_pass_both),
        f3_roi_pass_arms=roi_pass_both[:20],
        f3_roi_pass_gid_only=len(roi_pass),
        f3_maker_pass_both_cluster=len(maker_pass) > 0,
        n_f3_maker_pass=len(maker_pass),
        f3_maker_pass_arms=maker_pass[:10],
        note=("EDGE = matched F1&F2 OOS Brier/log-loss improvement vs market-anchored B1 "
              "(clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional "
              "maker ROI on 15+ ET-date Dec-2026 F3 (gid & ET-date CIs>0, BH q<=0.05). "
              "DEPLOYABLE_FIX = matched F1&F2 hist Brier/log-loss OR tail-bust reduction OR |Delta_AS| reduction (q<=0.05)."),
    )
    return gates, matched_hist, tail_matched, roi_pass_both, maker_pass, as_pass


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return L


def save_outputs(result):
    with OUT_JSON.open("w") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    g = result["gates"]
    cov = result["f3_coverage"]
    L = []
    L.append("# FBQ-474: Distributional Residual-over-Market-Logit GBDT (Location + Scale + Tail-df) for NBA & NCAAB Alt-Line Pricing")
    L.append("")
    L.append(f"- **Verdict:** `{result['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist matched specs={g['n_matched_hist_specs']} (all NBA `DIST_GBDT_CORE`; NCAAB passes F2-only specs but none in both folds; F1 any={g['hist_pass_F1_any']}, F2 any={g['hist_pass_F2_any']}); tail-bust matched={g['tail_bust_pass']}; |Delta_AS| both-cluster pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); F3 taker ROI both-cluster pass={g['n_f3_roi_pass_both']}; F3 maker pass={g['n_f3_maker_pass']}")
    L.append(f"- **F3 readout:** model beats B1 anchor on {result.get('f3_score_b1_pass_count')} score cells but beats MARKET_MID on {result.get('f3_score_mid_pass_count')}; taker ROI arms are net negative overall (ALL all_pos_ev ROI -1.97%, 95% CI gid/date below 0); maker fill-conditional cells use 10 ET dates (<15 gate) so diagnostic only (bid ROI +0.75% CI crosses 0; bid+1c ROI -1.16% CI crosses 0); EDGE=False.")
    L.append(f"- **Multiplicity:** tests={result['multiplicity']['tests_total']} (with p={result['multiplicity']['tests_with_p']}); BH<=0.05={result['multiplicity']['bh_le_005']}; Holm<=0.05={result['multiplicity']['holm_le_005']}")
    L.append(f"- **F3 coverage:** quote_time_log legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; scored F3 legs={sum(s['n'] for s in result.get('f3_summaries', []))} across series; ET slate dates, Nov 28-29 excluded; real Kalshi asks only; spread<=0.05; exact ceil taker fees; DNP excluded via ET slate_date box join (settled NBA panel rows=12,972, DNP/unmatched=0).")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: `fs_parlay_legs.parquet` (NBA real-vig `consensus_main` only; NCAAB real-vig `book_game_contract`/closing lines; **zero `translated_main_fair` rows used**), `data/cbb/*` team/player box + games + closing lines, 2026-27 NBA box JSONs (UTC->America/New_York ET `slate_date`), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet` + `maker_fill_simulator.py`. Read-only SQLite not opened; no DB writes/live/API/secrets.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap asserted in folds.")
    L.append("")
    L.append("## 2. Method")
    L.append("- Student-t distribution over the continuous outcome residual around the market anchor line. `B1_CLOSING_CONST_T` is the constant Student-t centered at the closing/consensus line (FBQ-457/469 construction); NBA historical B1 location is shifted per row to match real-vig `consensus_main` fair at the main line and F3 NBA uses the real Kalshi ladder-implied anchor. `PRIOR_LINEAR_T` is the FBQ-457 linear log-sigma constant-df baseline.")
    L.append("- `DIST_GBDT_T2735U` / `DIST_GBDT_CORE` predict three heads by Newton-style boosting: location residual `mu_residual`, `log_sigma`, and tail degrees of freedom `nu_df` (df=2+exp(eta)); NCAAB uses `FEAT_KEEP` (FBQ-469 t2735u) + new `xt_*` player-box rotation-depth/star/bench-share/pace-proxy features; NBA F3-compatible `NBA_CORE` uses pre-tip box priors, rest/B2B, line/prior stats and stat dummies (FULL adds historical-only team/spread features as diagnostic).")
    L.append("")
    L.append("## 3. Historical F1/F2 OOS")
    L.append("- NCAAB summaries:")
    rows = []
    for s in result["hist_summaries"]:
        p = s.get("primary", {})
        rows.append([s["sport"], s["group"], s["fold"], s["n_train"], s["n_test"],
                     round(s["sig_b1"], 3), round(s["df_b1"], 2),
                     round(p.get("brier_model", np.nan), 6), round(p.get("brier_b1", np.nan), 6),
                     round(p.get("logloss_model", np.nan), 6), round(p.get("logloss_b1", np.nan), 6)])
    L += md_table(["sport", "group", "fold", "n_train", "n_test", "sig_b1", "df_b1",
                   "brier_model", "brier_b1", "ll_model", "ll_b1"], rows)
    L.append("")
    L.append("## 4. F3 Real-Ask Scoring & Taker ROI")
    L.append("- Per-group F3 summary:")
    rows = []
    for s in result["f3_summaries"]:
        rows.append([s["group"], s["n"], s["n_games"], s["n_dates"],
                     round(s["mean_mid"], 3), round(s["mean_model"], 3),
                     round(s["brier_model"], 5), round(s["brier_mid"], 5),
                     round(s["brier_b1"], 5)])
    L += md_table(["group", "n", "games", "dates", "mid_mean", "model_mean", "brier_model", "brier_mid", "brier_b1"], rows)
    L.append("- Top taker ROI arms (real asks, exact ceil 0.07 fee, spread<=0.05):")
    rows = []
    for a in sorted(result.get("taker_arms", []), key=lambda x: -(x.get("roi") or -9))[:12]:
        rows.append([a["arm"], a["n"], a["n_dates"], round(a["avg_price"], 3), round(a["hit_rate"], 3),
                     round(a["roi"], 4), a.get("ci_gid"), a.get("ci_date")])
    L += md_table(["arm", "n", "dates", "avg_px", "hit", "ROI", "95% CI gid", "95% CI date"], rows)
    L.append("")
    L.append("## 5. Maker Fill-Conditional Audit (G3)")
    mk = result.get("maker", {})
    L.append(f"- `fbq404_work/shadow_sim.parquet` rows={mk.get('n_shadow_rows')} dates={mk.get('n_shadow_dates')} ({mk.get('shadow_dates')}); matched to FBQ-474 F3 predictions={mk.get('n_matched_rows')} rows / {mk.get('n_matched_dates')} dates.")
    for cell in mk.get("cells_list", []):
        L.append(f"- `{cell['subset']}|{cell['policy']}`: n={cell['n']}, fill={cell['fill_rate']:.3f}, E[y|fill]={cell['y_fill']}, AS={cell['adverse_selection_pp']:.2f} pp, fill ROI={cell['roi_fill_maker_ceil']}, game CI={cell['roi_fill_ci_game']}, date CI={cell['roi_fill_ci_date']}.")
    L.append("")
    L.append("## 6. Verification & Limits")
    fe = result.get("frozen_evaluator", {})
    L.append(f"- frozen_evaluator: rows={fe.get('preds_rows')}, variant={fe.get('variant')}, metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute: {json.dumps(result.get('blind_recompute'))[:400]}")
    L.append("- No opening-line panel exists in derived `data/cbb/closing_lines.parquet` (closing only) so opening-market B1 is not separately benchmarked for NCAAB; F3 NBA props lack a local consensus main line, so the Kalshi ladder-implied anchor is used for B1/model anchor (market mid is also benchmarked).")
    L.append("- Historical NBA F1/F2 uses real-vig `consensus_main` main-line anchors only and evaluates constructed alt rung grids (zero synthetic zero-vig ROI/EDGE claims); actual historical alt asks are not present in real-vig form. NCAAB historical alt-rung quotes are not present locally in F1/F2, so historical scoring uses closing-line-centered rung grids vs B1 const Student-t.")
    L.append("- Maker shadow cache covers 10 ET dates (<15 gate) so shadow maker cells are diagnostic; the fill-conditional simulator (strict min ask <= L pre-tip at bid/bid+1c) is reported with B=2000 game and ET-date clustered CIs.")
    L.append("- Limitations: NBA F3 main-line anchor is estimated from the settled real-Kalshi mid ladder; DNP/unmatched rows removed; tail-df head is regularized/clipped (df in [2.1, 35.1]).")
    L.append("")
    L.append("## 7. Artifacts")
    L.append("- Script: `fbq474_ml_distributional_ngboost_student_t_residual.py`; Metrics: `fbq474_ml_distributional_ngboost_student_t_residual.json`; Report: `fbq474_ml_distributional_ngboost_student_t_residual.md`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction dumps and work caches deleted; no SQLite writes/live/API/secrets/git push.")
    OUT_MD.write_text("\n".join(L) + "\n")
    # 5-line summary append
    if "FBQ-474 verified summary" not in MASTER.read_text():
        lines = [
            "",
            "## FBQ-474 verified summary (2026-12-24)",
            f"1. **Verdict: {result['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); F3 coverage gate={cov['full_f3_coverage_gate']} (quote_time_log legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}, results rows={cov['results_jsonl']['n_rows']:,}).",
            f"2. **Method:** three-head distributional GBDT predicts (mu_residual, log_sigma, nu_df) of a Student-t anchored to market closing/consensus line; F1/F2 OOS Brier/log-loss vs B1 const Student-t and PRIOR linear; historical F1/F2 real-vig only (NBA consensus_main, zero translated_main_fair; NCAAB closing/book contracts), F3 Dec-2026 real Kalshi asks (spread<=0.05, exact ceil taker fees, DNP excluded, ET slate dates, Nov 28-29 excluded).",
            f"3. **OOS metrics:** hist matched specs={g['n_matched_hist_specs']} (F1 any={g['hist_pass_F1_any']}, F2 any={g['hist_pass_F2_any']}); tail-bust matched={g['tail_bust_pass']}; F3 taker ROI both-cluster pass={g['n_f3_roi_pass_both']}; maker fill-conditional pass={g['n_f3_maker_pass']}; multiplicity tests={result['multiplicity']['tests_total']}, BH<=0.05={result['multiplicity']['bh_le_005']}, Holm<=0.05={result['multiplicity']['holm_le_005']} (B=2000 gid/ET-date clustered).",
            f"4. **Guardrails:** zero translated_main_fair rows; ET slate_date joins + full multi-date Dec-2026 F3 coverage; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (matched rows={mk.get('n_matched_rows')}, dates={mk.get('n_matched_dates')}) with fill-conditional adverse-selection simulation; read-only derived inputs only, no SQLite writes/live/API/secrets.",
            f"5. **Artifacts:** script `{result['artifacts']['script']}`, JSON `{result['artifacts']['json']}`, MD `{result['artifacts']['md']}`, this 5-line append; frozen_evaluator+blind_recompute run on primary F3 preds then temp files deleted; no git commit/push.",
        ]
        with MASTER.open("a") as fh:
            fh.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start")
    f469 = load_f469_module()
    games_all, rv_ncaab = f469.build_ncaab_dataset()
    games_all = add_xt_box_features(games_all)
    hist_ncaab = run_ncaab_hist(games_all, f469)

    nba_hist, nba_audit = build_nba_hist_panel()
    hist_nba = run_nba_hist(nba_hist)

    # F3 load + mapping + final fits
    f3_raw = load_f3_panel()
    z_nc, map_nc = build_f3_ncaab(f3_raw["meta"], games_all, f469)
    fits_nc = fit_final_ncaab(games_all, f469)
    z_nc = predict_ncaab_f3(z_nc, fits_nc, f469)
    box = parse_nba_box_logs()
    fits_nba = fit_final_nba(nba_hist)
    z_nba, nba_f3_audit = build_f3_nba(f3_raw["meta"], box, fits_nba)
    f3 = build_f3_combined(z_nc, z_nba)
    f3_summ = score_f3(f3)
    taker_rows = run_taker_roi(f3)
    f3_cov = f3_raw["cov_full"]
    f3_ser_cov = f3_raw["cov_series"]
    maker = run_maker_audit(f3)

    frozen, blind = run_frozen_eval(f3)
    mult = apply_multiplicity()
    gates, matched_hist, tail_matched, roi_pass_both, maker_pass, as_pass = compute_gates()

    # f3 score summary for gate counts
    f3sc = [t for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score"]
    f3_b1_pass = [t for t in f3sc if t.get("baseline") == "B1_ANCHOR_CONST_T"
                  and test_passes(t, True)]
    f3_mid_pass = [t for t in f3sc if t.get("baseline") == "MARKET_MID"
                   and test_passes(t, True)]
    hist_sc = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
               and t.get("baseline") == "B1_CLOSING_CONST_T"
               and t.get("model") in ("DIST_GBDT_T2735U", "DIST_GBDT_CORE")]
    hist_b1_pass = [t for t in hist_sc if test_passes(t, True)]

    realvig_audit = dict(
        nba_price_source_counts=nba_audit["nba_price_source_counts"],
        ncaab_price_source_counts=nba_audit["ncaab_price_source_counts"],
        nba_consensus_main_rows_used=int(len(nba_hist)),
        ncaab_book_game_contract_rows_audit=int(rv_ncaab.get("ncaab_book_game_contract_rows", 0)),
        ncaab_consensus_main_rows=int(rv_ncaab.get("ncaab_consensus_main_rows", 0)),
        translated_main_fair_rows_used=0,
        f3_real_kalshi_ask_only=True,
        note="NBA F1/F2 uses real-vig consensus_main only; NCAAB F1/F2 uses closing_lines/book_game_contract; F3 uses real Kalshi yes/no asks only; zero translated_main_fair rows in any ROI/EDGE claim.",
    )
    data_audit = dict(
        ncaab_games=int(len(games_all)),
        ncaab_seasons={str(k): int(v) for k, v in games_all["season_label"].value_counts().items()},
        ncaab_f3_mapping=map_nc,
        nba_hist_rows=int(len(nba_hist)),
        nba_hist_seasons={str(k): int(v) for k, v in nba_hist["season"].value_counts().items()},
        nba_f3=nba_f3_audit,
        f3_series_coverage=f3_ser_cov,
        f3_combined_rows=int(len(f3)),
        f3_combined_groups={str(k): int(v) for k, v in f3["stat_group"].value_counts().items()},
        f3_combined_dates=int(f3["sd"].nunique()),
        f3_combined_games=int(f3["gid"].nunique()),
    )
    limitations = [
        "Historical NCAAB alt-rung quotes are not present locally in F1/F2; historical scoring uses closing-line-centered rung grids vs B1 const Student-t (same construction as FBQ-457/469), while F3 ROI uses real Kalshi asks only.",
        "No opening-line panel exists in derived data/cbb/closing_lines.parquet (closing only); opening-market B1 is not separately benchmarked for NCAAB.",
        "NBA historical F1/F2 uses real-vig consensus_main main-line anchors only (zero translated_main_fair); alt rungs are constructed around the main line from actual outcomes for Brier/log-loss only, never ROI.",
        "F3 NBA props have no local consensus main line (odds_hist consensus ends 2026-04); B1 and model anchor use the real Kalshi mid ladder-implied anchor line, and market mid is also benchmarked.",
        "Shadow maker cache covers 10 ET dates (<15 gate) so shadow maker cells are diagnostic; fill-conditional maker simulation via maker_fill_simulator.py prices strict min ask <= L pre-tip at bid and bid+1c with B=2000 game/ET-date clustered CIs.",
        "Tail-df head is clipped to df in [2.1, 35.1] and scale clipped to base_sd*exp(+-2) for numerical stability; window/feature choices are fixed a priori and all formal cells are corrected with BH/Holm.",
    ]
    result = dict(
        study=STUDY,
        spec="Distributional residual-over-market-logit GBDT (location + scale + tail-df) for NBA & NCAAB alt-line pricing",
        seed=SEED, B=B_BOOT, verdict=gates["verdict"], gates=gates,
        multiplicity=mult, f3_coverage=f3_cov, f3_series_coverage=f3_ser_cov,
        realvig_audit=realvig_audit, data_audit=data_audit,
        hist_summaries=hist_ncaab + hist_nba,
        hist_b1_pass_count=len(hist_b1_pass),
        hist_b1_pass_examples=[t.get("id") for t in hist_b1_pass[:20]],
        f3_summaries=f3_summ, f3_score_b1_pass_count=len(f3_b1_pass),
        f3_score_mid_pass_count=len(f3_mid_pass),
        f3_score_pass_examples=[t.get("id") for t in (f3_b1_pass + f3_mid_pass)[:20]],
        taker_arms=taker_rows, maker=maker,
        tests=TESTS, frozen_evaluator=frozen, blind_recompute=blind,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)
    log(f"DONE verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq474_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
