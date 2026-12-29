#!/usr/bin/env python3
"""FBQ-657 / FBQ-629 Child #2: Venn-Abers Inductive Conformal & Beta/Temperature
Tail Calibration Specifically in the 80-95c 1c-Fee-Cliff Zone.

Research only. Zero live wiring. Reads local parquet/JSONL read-only (no SQLite
needed here). Writes only under research/freebuff_runs/. All heavy compute runs
locally in this script; only compact JSON/Markdown summaries are written.

Design:
  * Strictly out-of-sample F1 (train 2023-24 -> test 2024-25), F2 (train
    2023-24..2024-25 -> test 2025-26) on real-vig historical legs
    (NBA consensus_main; NHL/NFL book_contract; NCAAB book_game_contract;
    translated_main_fair zero-vig rows are banned and never used).
  * F3 = Dec-2026 real Kalshi bids/asks from quote_time_log + results.jsonl,
    nearest T-60 snapshot per game_key/sport, spread <= 0.05, 20 ET slate
    dates (UTC -> America/New_York), DNP/scalar excluded.
  * Calibrators fit only on training/calibration folds and evaluated strictly
    OOS: Platt, temperature, Beta (Kull et al.), isotonic regression, and exact
    inductive Venn-Abers (IVAP) with lower bound p0 used as entry gate.
  * Two base-score families: market close/mid and a causal featured model
    (plus served production model_p on F3 as an uncalibrated model reference).
  * B=2000 game- and ET-date-clustered bootstrap CIs; BH + Holm multiplicity.
  * Maker fill-conditional diagnostic on fbq404_work/shadow_sim.parquet via
    maker_fill_simulator.py (10 shadow dates < 15 -> diagnostic only).
  * 2-leg F3 combo study: independent product, Gaussian and Student-t copulas
    with a causal historical residual correlation; H29 RFQ cut 1.0854.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import stat
import subprocess
import sys
import time
import warnings
import shutil
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm as ndist
from scipy.stats import multivariate_normal, multivariate_t
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-657"
STEM = "fbq657_fbq629_c2_venn_abers_and_beta_tail_calibration_80_95c_fee_cliff"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PY = HERE / f"{STEM}.py"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq657_work"
SMOKE = os.environ.get("FBQ657_SMOKE", "0") == "1"

LEGS = HERE / "fs_parlay_legs.parquet"
FS_NHL_C = HERE / "fs_nhl_contracts_features.parquet"
FS_NHL_D = HERE / "fs_nhl_dataset.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
NHL_NAMES = ROOT / "data/raw/nhl_names.json"
B629_PY = HERE / "fbq629_idea403_std_no_orthogonalized_waves_dataset_b_replication.py"

B_BOOT = 200 if SMOKE else 2000
SEED = 657629
ET = "America/New_York"
SPORTS = ["NBA", "NHL", "NFL", "NCAAB"]
HIST_PS = {"NBA": "consensus_main", "NHL": "book_contract",
           "NFL": "book_contract", "NCAAB": "book_game_contract"}
BAN_SOURCE = "translated_main_fair"
H29_CUT = 1.0854
BAND_LO, BAND_HI = 0.80, 0.95
ECE_EDGES = np.array([0.0, 0.80, 0.85, 0.90, 0.95, 1.0001])
MIN_CELL_N = 30
MIN_SEL_N = 15
WARM = 1.0


def log(msg: str):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


# ---------------------------------------------------------------------------
# Load FBQ-629 helper module (data loaders / causal feature builders reuse)
# ---------------------------------------------------------------------------
def load_b629():
    WORK.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location("fbq629_study", str(B629_PY))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.WORK = WORK
    return m


B629 = load_b629()


def fee_ceil(p):
    if not (math.isfinite(p) and 0 < p < 1):
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -40, 40)
    return 1.0 / (1.0 + np.exp(-x))


def wilson_lo(k, n, z=1.959963984540054):
    if n <= 0:
        return float("nan")
    p = k / n
    den = 1 + z * z / n
    center = p + z * z / (2 * n)
    rad = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return (center - rad) / den


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(n)
    out[order] = ranked
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * (n - np.arange(n))
    ranked = np.maximum.accumulate(ranked)
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(n)
    out[order] = ranked
    return out


def add_test(tests, **kw):
    kw.setdefault("family", "")
    kw.setdefault("hypothesis", "")
    kw.setdefault("metric", "")
    kw.setdefault("direction", "+")
    kw.setdefault("ci_gid", None)
    kw.setdefault("ci_date", None)
    kw.setdefault("p_raw", None)
    kw.setdefault("n", None)
    kw.setdefault("extra", {})
    tests.append(kw)
    return kw


# ---------------------------------------------------------------------------
# Calibration methods
# ---------------------------------------------------------------------------
def _fit_platt(p, y):
    x = logit(p)
    y = np.asarray(y, float)

    def obj(t):
        z = t[0] * x + t[1]
        pp = np.clip(sigmoid(z), 1e-9, 1 - 1e-9)
        return float(-np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp))
                     + 1e-8 * float((t ** 2).sum()))

    r = minimize(obj, np.array([1.0, 0.0]), method="L-BFGS-B")
    a, b = float(r.x[0]), float(r.x[1])
    return (lambda q: sigmoid(a * logit(q) + b)), {"A": a, "B": b}


def _fit_temp(p, y):
    x = logit(p)
    y = np.asarray(y, float)

    def obj(t):
        T = math.exp(float(np.clip(t[0], -4, 4)))
        pp = np.clip(sigmoid(x / T), 1e-9, 1 - 1e-9)
        return float(-np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp))
                     + 1e-8 * float(t[0] ** 2))

    r = minimize(obj, np.array([0.0]), method="L-BFGS-B")
    T = math.exp(float(np.clip(r.x[0], -4, 4)))
    return (lambda q: sigmoid(logit(q) / T)), {"T": T}


def _fit_beta(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    lp, lq = np.log(p), np.log(1 - p)
    y = np.asarray(y, float)

    def obj(t):
        z = t[0] * lp - t[1] * lq + t[2]
        pp = np.clip(sigmoid(z), 1e-9, 1 - 1e-9)
        return float(-np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp))
                     + 1e-6 * float((t ** 2).sum()))

    r = minimize(obj, np.array([1.0, 1.0, 0.0]), method="L-BFGS-B",
                 bounds=[(0.0, None), (0.0, None), (None, None)])
    a, b, c = float(r.x[0]), float(r.x[1]), float(r.x[2])
    return (lambda q: sigmoid(a * np.log(np.clip(q, 1e-6, 1 - 1e-6))
                              - b * np.log(1 - np.clip(q, 1e-6, 1 - 1e-6)) + c)), \
        {"a": a, "b": b, "c": c}


def _fit_iso(p, y):
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(np.asarray(p, float), np.asarray(y, float))
    return (lambda q: iso.predict(np.asarray(q, float))), {"n_cal": int(len(p))}


def _pav_at_tie(ys, prefix, n, kL, kR, y_test):
    """Exact isotonic fitted value at a test point with score tied-group
    [kL,kR) and label y_test (grouped/tied points are pooled)."""
    vals = []
    wts = []
    if kL > 0:
        vals.extend(ys[:kL].tolist())
        wts.extend([1.0] * kL)
    tie_group_idx = len(vals)
    wt = (kR - kL) + 1.0
    vt = ((prefix[kR] - prefix[kL]) + float(y_test)) / wt
    vals.append(vt)
    wts.append(wt)
    if kR < n:
        vals.extend(ys[kR:].tolist())
        wts.extend([1.0] * (n - kR))
    sv = []
    sw = []
    sn = []
    for v, w in zip(vals, wts):
        sv.append(v)
        sw.append(w)
        sn.append(1)
        while len(sv) >= 2 and sv[-2] > sv[-1] + 1e-15:
            w2 = sw[-2] + sw[-1]
            v2 = (sv[-2] * sw[-2] + sv[-1] * sw[-1]) / w2
            n2 = sn[-2] + sn[-1]
            sv[-2:] = [v2]
            sw[-2:] = [w2]
            sn[-2:] = [n2]
    acc = 0
    for v, cnt in zip(sv, sn):
        acc += cnt
        if tie_group_idx < acc:
            return float(v)
    return float(sv[-1])


class VennAbersIVAP:
    """Exact inductive Venn-Abers (IVAP) with isotonic PAV, evaluated on a
    quantile grid of calibration scores with conservative bracketing between
    grid points (same convention as FBQ-123)."""

    def __init__(self, cal_scores, cal_labels, n_grid=65):
        s = np.clip(np.asarray(cal_scores, float), 1e-6, 1 - 1e-6)
        y = np.asarray(cal_labels, float)
        order = np.argsort(s, kind="mergesort")
        self.xs = s[order]
        self.ys = y[order]
        self.prefix = np.concatenate([[0.0], np.cumsum(self.ys)])
        self.n = len(self.xs)
        n_grid = int(min(n_grid, max(8, self.n // 10)))
        qs = np.unique(np.quantile(self.xs, np.linspace(0.0, 1.0, max(8, n_grid))))
        eps = 1e-9 + 1e-6 * (float(self.xs.max() - self.xs.min()) + 1.0)
        self.grid = np.concatenate([[self.xs[0] - eps], qs, [self.xs[-1] + eps]])
        self.p0 = np.empty(len(self.grid))
        self.p1 = np.empty(len(self.grid))
        xs = self.xs
        ys = self.ys
        P = self.prefix
        n = self.n
        for j, g in enumerate(self.grid):
            kL = int(np.searchsorted(xs, g, side="left"))
            kR = int(np.searchsorted(xs, g, side="right"))
            a0 = _pav_at_tie(ys, P, n, kL, kR, 0.0)
            a1 = _pav_at_tie(ys, P, n, kL, kR, 1.0)
            self.p0[j] = min(a0, a1)
            self.p1[j] = max(a0, a1)

    def interval(self, scores):
        scores = np.clip(np.asarray(scores, float), 1e-6, 1 - 1e-6)
        j = np.searchsorted(self.grid, scores, side="right") - 1
        j = np.clip(j, 0, len(self.grid) - 1)
        j2 = np.clip(j + 1, 0, len(self.grid) - 1)
        on_grid = np.isclose(scores, self.grid[j])
        lo = self.p0[j]
        hi = np.where(on_grid, self.p1[j], self.p1[j2])
        hi = np.maximum(hi, lo)
        return lo, hi


def fit_calibrator_suite(p_cal, y_cal):
    p_cal = np.clip(np.asarray(p_cal, float), 1e-6, 1 - 1e-6)
    y_cal = np.asarray(y_cal, float)
    ok = np.isfinite(p_cal) & np.isfinite(y_cal)
    p_cal = p_cal[ok]
    y_cal = y_cal[ok]
    fallback = False
    if len(p_cal) < 10 or len(np.unique(y_cal)) < 2:
        fallback = True
        ident = lambda q: np.clip(np.asarray(q, float), 1e-6, 1 - 1e-6)
        return {
            "platt": (ident, {"fallback": True}), "temp": (ident, {"fallback": True}),
            "beta": (ident, {"fallback": True}), "iso": (ident, {"fallback": True}),
            "va": (None, {"fallback": True}),
        }, {"n_cal": int(len(p_cal)), "fallback": True, "y_rate": float(y_cal.mean()) if len(y_cal) else None}
    suite = {}
    meta = {"n_cal": int(len(p_cal)), "y_rate": float(y_cal.mean()), "fallback": False}
    for name, fn in [("platt", _fit_platt), ("temp", _fit_temp),
                     ("beta", _fit_beta), ("iso", _fit_iso)]:
        f, mm = fn(p_cal, y_cal)
        suite[name] = (f, mm)
        meta[name] = mm
    va = VennAbersIVAP(p_cal, y_cal)
    suite["va"] = (va, {"grid": len(va.grid)})
    meta["va"] = {"grid": int(len(va.grid))}
    return suite, meta


def apply_calibrator_suite(suite, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    out = {}
    for name in ("platt", "temp", "beta", "iso"):
        f, _ = suite[name]
        out[name] = np.clip(np.asarray(f(p), float), 1e-6, 1 - 1e-6)
    va, _ = suite["va"]
    if va is None:
        out["va"] = p.copy()
        out["va_lo"] = p.copy()
        out["va_hi"] = p.copy()
    else:
        lo, hi = va.interval(p)
        out["va"] = np.clip(0.5 * (lo + hi), 1e-6, 1 - 1e-6)
        out["va_lo"] = np.clip(lo, 1e-6, 1 - 1e-6)
        out["va_hi"] = np.clip(hi, 1e-6, 1 - 1e-6)
    return out


# ---------------------------------------------------------------------------
# Cluster bootstrap for paired metric deltas and ROI
# ---------------------------------------------------------------------------
def _factorize_codes(vals):
    codes, uniq = pd.factorize(pd.Series(vals).astype(str), sort=False)
    return np.asarray(codes, int), len(uniq)


def _ece_point(y, p, edges=ECE_EDGES):
    nb = len(edges) - 1
    b = np.searchsorted(edges[1:-1], np.clip(p, 0, 1), side="right")
    sd = np.bincount(b, weights=(y - p), minlength=nb)
    return float(np.abs(sd).sum() / max(len(y), 1))


def _metric_rows(y, p_a, p_b, metric):
    pa = np.clip(np.asarray(p_a, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_b, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        va = (y - pa) ** 2
        vb = (y - pb) ** 2
        return float(va.mean()), float(vb.mean()), va, vb, None, None
    if metric == "logloss":
        va = -(y * np.log(pa) + (1 - y) * np.log(1 - pa))
        vb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
        return float(va.mean()), float(vb.mean()), va, vb, None, None
    if metric == "tail_ece":
        nb = len(ECE_EDGES) - 1
        ba = np.searchsorted(ECE_EDGES[1:-1], pa, side="right")
        bb = np.searchsorted(ECE_EDGES[1:-1], pb, side="right")
        da = y - pa
        db = y - pb
        sa = np.bincount(ba, weights=da, minlength=nb)
        sb = np.bincount(bb, weights=db, minlength=nb)
        return float(np.abs(sa).sum() / len(y)), float(np.abs(sb).sum() / len(y)), da, db, ba, bb
    raise ValueError(metric)


def boot_metric_pair(y, p_a, p_b, gid, date, metric, B=B_BOOT, seed=SEED):
    """Paired delta = metric(a) - metric(b), lower-is-better. Clustered by gid
    and ET date with shared cluster resampling; p = one-sided P(delta>=0)."""
    y = np.asarray(y, float)
    res = {"n": int(len(y))}
    ma, mb, ra, rb, ba, bb = _metric_rows(y, p_a, p_b, metric)
    res["metric_a"] = ma
    res["metric_b"] = mb
    delta = ma - mb
    res["delta"] = float(delta)
    nb = len(ECE_EDGES) - 1
    for name, cl in [("gid", gid), ("date", date)]:
        codes, C = _factorize_codes(cl)
        if C < 2:
            res[f"{name}_ci"] = [float(delta), float(delta)]
            res[f"p_{name}"] = 0.5
            continue
        rng = np.random.default_rng(seed + (101 if name == "gid" else 211)
                                    + int(abs(hash(metric)) % 997))
        cnt = np.bincount(codes, minlength=C).astype(float)
        if metric in ("brier", "logloss"):
            Sa = np.bincount(codes, weights=ra, minlength=C)
            Sb = np.bincount(codes, weights=rb, minlength=C)
            draws = np.empty(B)
            step = max(1, min(B, 250))
            for s in range(0, B, step):
                e = min(B, s + step)
                idx = rng.integers(0, C, size=(e - s, C))
                Nb = cnt[idx].sum(1)
                draws[s:e] = Sa[idx].sum(1) / Nb - Sb[idx].sum(1) / Nb
        else:
            Sa = np.zeros((C, nb))
            Sb = np.zeros((C, nb))
            np.add.at(Sa, (codes, ba), ra)
            np.add.at(Sb, (codes, bb), rb)
            draws = np.empty(B)
            step = max(1, min(B, 100))
            for s in range(0, B, step):
                e = min(B, s + step)
                idx = rng.integers(0, C, size=(e - s, C))
                Nb = cnt[idx].sum(1)
                xa = Sa[idx].sum(1)
                xb = Sb[idx].sum(1)
                draws[s:e] = np.abs(xa).sum(1) / Nb - np.abs(xb).sum(1) / Nb
        res[f"{name}_ci"] = [float(np.percentile(draws, 2.5)),
                             float(np.percentile(draws, 97.5))]
        res[f"p_{name}"] = float((np.sum(draws >= 0) + 1) / (B + 1))
    res["p_raw"] = float(max(res["p_gid"], res["p_date"]))
    res["ci_gid"] = res["gid_ci"]
    res["ci_date"] = res["date_ci"]
    return res


def boot_roi(profit, cost, gid, date, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    tot = float(cost.sum())
    roi = float(profit.sum() / tot) if tot > 0 else float("nan")
    out = {"n": int(len(profit)), "roi": roi, "mean_profit": float(profit.mean()) if len(profit) else None,
           "total_profit": float(profit.sum()), "total_cost": tot}
    for name, cl in [("gid", gid), ("date", date)]:
        codes, C = _factorize_codes(cl)
        if C < 2 or tot <= 0:
            out[f"{name}_ci"] = [roi, roi] if tot > 0 else [None, None]
            out[f"p_{name}"] = 0.5
            continue
        rng = np.random.default_rng(seed + (301 if name == "gid" else 409))
        psum = np.bincount(codes, weights=profit, minlength=C)
        csum = np.bincount(codes, weights=cost, minlength=C)
        draws = np.empty(B)
        step = max(1, min(B, 250))
        for s in range(0, B, step):
            e = min(B, s + step)
            idx = rng.integers(0, C, size=(e - s, C))
            pb = psum[idx].sum(1)
            cb = csum[idx].sum(1)
            with np.errstate(divide="ignore", invalid="ignore"):
                draws[s:e] = np.where(cb > 0, pb / cb, np.nan)
        dr = draws[np.isfinite(draws)]
        if len(dr) < 2:
            out[f"{name}_ci"] = [roi, roi]
            out[f"p_{name}"] = 0.5
        else:
            out[f"{name}_ci"] = [float(np.percentile(dr, 2.5)),
                                 float(np.percentile(dr, 97.5))]
            out[f"p_{name}"] = float((np.sum(dr <= 0) + 1) / (len(dr) + 1))
    out["ci_gid"] = out["gid_ci"]
    out["ci_date"] = out["date_ci"]
    out["p_raw"] = float(max(out["p_gid"], out["p_date"]))
    return out


# ---------------------------------------------------------------------------
# Historical data loading and features
# ---------------------------------------------------------------------------
CAND_FEATS = [
    "logit_mkt", "logit_ask", "side_no", "line", "alt_dist", "logit_pmf",
    "cushion", "z2", "prior_over", "minrisk_z", "blow_rate", "blow_z",
    "rest_days", "b2b", "pace_z", "ewm5", "f_line_vs_modal", "f_prior_miss",
    "f_rest", "f_wind", "f_temp", "f_spread", "f_total", "f_implied",
    "f_abs_spread", "f_close_ml", "f_close_tot", "f_pace", "f_tempo",
]


def load_hist_frame(con, sport):
    ps = HIST_PS[sport]
    q = f"""
    SELECT * FROM read_parquet('{LEGS}')
    WHERE sport = '{sport}' AND price_source = '{ps}'
      AND fair IS NOT NULL AND ask IS NOT NULL AND hit IS NOT NULL
      AND ask > 0 AND ask < 1 AND fair > 0 AND fair < 1
      AND abs(fair - ask) > 1e-9
      AND strftime(CAST(date AS DATE), '%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    if len(df):
        df["date"] = df["date"].astype(str).str[:10]
        df["gid"] = df["gid"].astype(str)
        df["side"] = df["side"].astype(str).str.upper()
        df["y"] = pd.to_numeric(df["hit"], errors="coerce")
        df = df[df["y"].isin([0, 1])].reset_index(drop=True)
        df = add_hist_features(df, sport)
    return df


def add_hist_features(d, sport):
    d = d.copy()
    d["side_no"] = (d["side"].str.upper() == "NO").astype(float)
    d["logit_mkt"] = logit(d["fair"])
    d["logit_ask"] = logit(d["ask"])
    for a, b in [("f_mean", "f_mean"), ("f_sd", "f_sd")]:
        if a not in d.columns:
            d[a] = np.nan
    d["cushion"] = d["f_mean"] - d["line"]
    d["z2"] = np.where(d["f_sd"].abs() > 1e-6,
                       (d["line"] - d["f_mean"]) / d["f_sd"], np.nan)
    d["prior_over"] = d.get("f_prior_over", np.nan)
    d["rest_days"] = d.get("f_rest_days", np.nan)
    d["b2b"] = d.get("f_b2b", np.nan)
    d["pace_z"] = d.get("f_pace", np.nan)
    d["ewm5"] = d.get("f_ewm5_stat", np.nan)
    d["blow_rate"] = d.get("f_blowout_rate", np.nan)
    d["blow_z"] = d["blow_rate"] * d["z2"]
    if all(c in d.columns for c in ["f_min_mean", "f_min_sd"]):
        d["minrisk_z"] = np.where(d["f_min_sd"].abs() > 1e-6,
                                  (d["f_min_mean"] - d["line"]) / d["f_min_sd"], np.nan)
    else:
        d["minrisk_z"] = np.nan
    p_pmf = np.full(len(d), np.nan)
    if sport != "NHL":
        mu = pd.to_numeric(d["f_mean"], errors="coerce").to_numpy(float)
        sd = pd.to_numeric(d["f_sd"], errors="coerce").to_numpy(float)
        line = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
        side_no = d["side"].str.upper().eq("NO").to_numpy()
        kfloor = np.floor(line)
        for i in range(len(d)):
            if not (np.isfinite(mu[i]) and np.isfinite(sd[i]) and mu[i] > 0.02 and sd[i] > 0.02):
                continue
            var = sd[i] ** 2
            if var > mu[i] * 1.02:
                r = mu[i] ** 2 / (var - mu[i])
                p_over = float(B629.nbinom.sf(kfloor[i], r, r / (r + mu[i])))
            else:
                p_over = float(B629.poisson.sf(kfloor[i], mu[i]))
            p_pmf[i] = 1.0 - p_over if side_no[i] else p_over
    d["p_pmf"] = p_pmf
    d["logit_pmf"] = logit(p_pmf)
    return d


def add_nhl_pmf(train_df, target_dfs):
    """Fit causal Poisson scale k on train actuals and set p_pmf on targets."""
    act = pd.to_numeric(train_df.get("actual"), errors="coerce")
    raw = (pd.to_numeric(train_df.get("f_rate_prior"), errors="coerce")
           * pd.to_numeric(train_df.get("f_toi"), errors="coerce") / 60.0)
    ok = act.notna() & raw.notna() & (raw > 1e-6) & act.notna()
    k = float(act[ok].sum() / raw[ok].sum()) if ok.sum() > 20 else 1.0
    k = float(np.clip(k, 0.25, 1.5))
    for df in target_dfs:
        raw_mu = (pd.to_numeric(df.get("f_rate_prior"), errors="coerce").to_numpy(float)
                  * pd.to_numeric(df.get("f_toi"), errors="coerce").to_numpy(float)
                  / 60.0 * k)
        raw_mu = np.clip(raw_mu, 0.02, 8.0)
        line = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
        kfloor = np.floor(line)
        p_over = B629.poisson.sf(kfloor, raw_mu)
        side_no = df["side"].str.upper().eq("NO").to_numpy()
        df["p_pmf"] = np.where(side_no, 1.0 - p_over, p_over)
        df["logit_pmf"] = logit(df["p_pmf"])
    return df, k


def split_chrono(df, frac=0.70):
    dates = sorted(df["date"].astype(str).unique())
    if len(dates) < 4:
        cut = dates[0]
        return df.iloc[0:0].copy(), df.copy(), dates, cut
    k = max(1, min(len(dates) - 1, int(round(len(dates) * frac))))
    cut = dates[k]
    fit = df[df["date"].astype(str) < cut].copy()
    cal = df[df["date"].astype(str) >= cut].copy()
    return fit, cal, dates, cut


def choose_feats(fit, cand=CAND_FEATS):
    feats = []
    for f in cand:
        if f not in fit.columns:
            continue
        s = pd.to_numeric(fit[f], errors="coerce")
        if s.notna().mean() < 0.25:
            continue
        if s.nunique(dropna=True) < 2:
            continue
        feats.append(f)
    for must in ("logit_mkt", "side_no"):
        if must in fit.columns and must not in feats:
            feats.append(must)
    return feats


# ---------------------------------------------------------------------------
# F3 data build
# ---------------------------------------------------------------------------
def build_nhl_raw(con):
    nhl_names = json.load(open(NHL_NAMES)) if Path(NHL_NAMES).exists() else {}
    nhl_map = con.execute(
        f"SELECT DISTINCT pid, player FROM read_parquet('{FS_NHL_C}') WHERE player IS NOT NULL"
    ).fetchdf()
    for r in nhl_map.itertuples(index=False):
        nhl_names.setdefault(str(r.pid), r.player)
    nhl_raw = con.execute(f"""
    SELECT pid, date, season, y_points, toi_prior, pp_toi_prior, pp_share_prior,
           pp_unit_share_prior, pp_unit_prior, shifts_prior, toi_prior3, toi_trend,
           pp_share_trend, goal_rate60_prior, assist_rate60_prior, point_rate60_prior,
           point_rate60_prior3, sog_rate60_prior, rest, b2b, three_in_four, backup,
           close_p_ml, close_tot, team_gf10, team_ga10, opp_team_gf10, opp_team_ga10,
           pdo10, sh10, shot_minus_goal
    FROM read_parquet('{FS_NHL_D}') ORDER BY pid, date
    """).fetchdf()
    nhl_raw["date"] = nhl_raw["date"].astype(str)
    nhl_raw["name_map"] = nhl_raw["pid"].astype(str).map(nhl_names)
    nhl_raw = nhl_raw.dropna(subset=["y_points"])
    grp = nhl_raw.groupby("pid", sort=False)
    y = nhl_raw["y_points"].astype(float)
    nhl_raw["cnt"] = grp.cumcount()
    nhl_raw["csum"] = grp["y_points"].cumsum() - y
    nhl_raw["csq"] = grp["y_points"].transform(lambda s: (s.astype(float) ** 2).cumsum()) - y ** 2
    nhl_raw["prior_mean_nhl"] = np.where(nhl_raw["cnt"] > 0,
                                         nhl_raw["csum"] / nhl_raw["cnt"].replace(0, np.nan), np.nan)
    var = np.where(nhl_raw["cnt"] > 1,
                   nhl_raw["csq"] / nhl_raw["cnt"].replace(0, np.nan) - nhl_raw["prior_mean_nhl"] ** 2, np.nan)
    nhl_raw["prior_sd_nhl"] = np.sqrt(np.maximum(var, 1e-4))
    nhl_raw["prior_n"] = nhl_raw["cnt"]
    return nhl_raw


def build_f3_all(con, res_map):
    log("building F3 nearest-T60 panel")
    f3 = B629.build_f3_panel(con, res_map)
    log(f"F3 full panel rows={len(f3)}, dates={f3['date'].nunique()}, games={f3['gid'].nunique()}")
    box = B629.parse_nba_boxes(con)
    pbp = B629.parse_nba_pbp()
    nhl_raw = build_nhl_raw(con)
    log(f"parsed boxes={len(box)} pbp={len(pbp)} nhl_raw={len(nhl_raw)}")
    box_feat = B629.build_nba_prior_features(box, sorted(f3["date"].astype(str).unique()))
    f3f_cache = WORK / "f3f_features.parquet"
    if f3f_cache.exists():
        try:
            f3f = pd.read_parquet(f3f_cache)
            log(f"loaded cached F3 features shape={f3f.shape}")
        except Exception:
            f3f = B629.add_f3_features(f3, box_feat, pbp, nhl_raw, con)
            f3f.to_parquet(f3f_cache, index=False)
    else:
        f3f = B629.add_f3_features(f3, box_feat, pbp, nhl_raw, con)
        f3f.to_parquet(f3f_cache, index=False)
    log(f"F3 features shape={f3f.shape}")
    # add one invented causal tail-risk interaction variable
    if "pbp_close_share_prior10" in f3f.columns and "pbp_garbage_share_prior10" in f3f.columns:
        f3f["pbp_close_minus_garbage"] = (pd.to_numeric(f3f["pbp_close_share_prior10"], errors="coerce")
                                          - pd.to_numeric(f3f["pbp_garbage_share_prior10"], errors="coerce"))
    del box, box_feat
    return f3f, pbp, nhl_raw


# ---------------------------------------------------------------------------
# Cell evaluation
# ---------------------------------------------------------------------------
def _arm_cols(df):
    cols = []
    for base in ("mkt", "model"):
        for m in ("raw", "platt", "temp", "beta", "iso", "va", "va_lo", "va_hi"):
            c = f"{base}_{m}"
            if c in df.columns:
                cols.append(c)
    for c in ("served_raw", "b1_live"):
        if c in df.columns:
            cols.append(c)
    return cols


GATE_SPECS = [
    ("mkt_raw", "mkt_raw"), ("mkt_platt", "mkt_platt"), ("mkt_temp", "mkt_temp"),
    ("mkt_beta", "mkt_beta"), ("mkt_iso", "mkt_iso"), ("mkt_va_p0", "mkt_va_lo"),
    ("model_raw", "model_raw"), ("model_platt", "model_platt"),
    ("model_temp", "model_temp"), ("model_beta", "model_beta"),
    ("model_iso", "model_iso"), ("model_va_p0", "model_va_lo"),
    ("served_raw", "served_raw"), ("b1_live", "b1_live"),
]


def evaluate_cell(df, cell_name, label, context, tests, formal_specs, do_roi=True):
    """Evaluate all present arms on a masked cell DataFrame."""
    n = len(df)
    if n < MIN_CELL_N:
        return {"n": int(n), "status": "insufficient_n"}
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    day = df["date"].astype(str).to_numpy()
    gid = df["gid"].astype(str).to_numpy()
    fee = np.array([fee_ceil(x) for x in ask])
    cost = ask + fee
    base = {
        "n": int(n), "games": int(df["gid"].nunique()),
        "dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "mean_ask": float(ask.mean()), "hit": float(y.mean()),
        "hits": int(y.sum()), "wilson_lo": float(wilson_lo(y.sum(), n)),
        "mean_fee": float(fee.mean()),
    }
    arms = {}
    arm_cols = _arm_cols(df)
    for c in arm_cols:
        p = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        m = np.isfinite(p)
        if m.sum() < MIN_CELL_N:
            arms[c] = {"n": int(m.sum()), "status": "insufficient"}
            continue
        pm = np.clip(p[m], 1e-6, 1 - 1e-6)
        ym = y[m]
        arms[c] = {
            "n": int(m.sum()), "mean_p": float(pm.mean()),
            "brier": float(((ym - pm) ** 2).mean()),
            "logloss": float(-(ym * np.log(pm) + (1 - ym) * np.log(1 - pm)).mean()),
            "tail_ece": float(_ece_point(ym, pm)),
            "calibration_gap": float(ym.mean() - pm.mean()),
        }
    # pairwise comparison helpers: compute only pairs requested by formal_specs
    needed = {}
    for arm, base_col, metrics in formal_specs:
        if arm in df.columns and base_col in df.columns:
            needed.setdefault((arm, base_col), set()).update(metrics)
    comps = {}
    for (c, b), metrics in needed.items():
        if c == b:
            continue
        pa = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        pb = pd.to_numeric(df[b], errors="coerce").to_numpy(float)
        m = np.isfinite(pa) & np.isfinite(pb) & np.isfinite(ask) & np.isfinite(y)
        if m.sum() < MIN_CELL_N:
            continue
        comps[(c, b)] = {}
        for metric in metrics:
            ev = boot_metric_pair(y[m], pa[m], pb[m], gid[m], day[m], metric,
                                  B=B_BOOT, seed=SEED + (abs(hash((label, cell_name, c, b, metric))) % 100000))
            comps[(c, b)][metric] = ev
        # formal score tests
        for metric in metrics:
            ev = comps[(c, b)].get(metric)
            if not ev:
                continue
            tid = f"{context}|{label}|{cell_name}|{c}_vs_{b}|{metric}"
            add_test(tests, id=tid, family=f"{context}_score_{metric}",
                     hypothesis=f"{c} beats {b} OOS on {metric}",
                     metric=metric, delta=ev["delta"], direction="-",
                     ci_gid=ev["ci_gid"], ci_date=ev["ci_date"], p_raw=ev["p_raw"],
                     n=int(ev["n"]),
                     extra={"label": label, "cell": cell_name, "arm": c,
                            "baseline": b, "dates_ge_15": bool(df["date"].nunique() >= 15)})
    # gating ROI
    roi = {}
    if do_roi:
        for gate_name, gate_col in GATE_SPECS:
            if gate_col not in df.columns:
                continue
            p_gate = pd.to_numeric(df[gate_col], errors="coerce").to_numpy(float)
            sel = np.isfinite(p_gate) & (p_gate > cost) & np.isfinite(y)
            ns = int(sel.sum())
            rec = {"n_sel": ns, "sel_rate": float(ns / n)}
            if ns == 0:
                rec.update({"roi": None, "status": "zero_selected"})
                roi[gate_name] = rec
                continue
            r = boot_roi(y[sel] - cost[sel], cost[sel], gid[sel], day[sel],
                         B=B_BOOT, seed=SEED + (abs(hash((label, cell_name, gate_name))) % 100000))
            rec.update({
                "roi": r["roi"], "roi_gid_ci": r["gid_ci"], "roi_date_ci": r["date_ci"],
                "p_roi": r["p_raw"], "mean_ask_sel": float(ask[sel].mean()),
                "hit_sel": float(y[sel].mean()),
                "mean_p_sel": float(np.nanmean(p_gate[sel])),
                "dates_sel": int(df.loc[sel, "date"].nunique()),
                "games_sel": int(df.loc[sel, "gid"].nunique()),
            })
            if ns < MIN_SEL_N:
                rec["status"] = "lt_min_sel_n"
                roi[gate_name] = rec
                continue
            roi[gate_name] = rec
            # formal ROI test for primary gate arms
            if gate_name in ("mkt_raw", "mkt_platt", "mkt_beta", "mkt_temp", "mkt_iso",
                             "mkt_va_p0", "model_raw", "model_platt", "model_beta",
                             "model_va_p0", "served_raw", "b1_live"):
                add_test(tests, id=f"{context}|{label}|{cell_name}|ROI|{gate_name}",
                         family=f"{context}_roi",
                         hypothesis=f"positive post-fee taker ROI for gate {gate_name}",
                         metric="roi_ceil", delta=r["roi"], direction="+",
                         ci_gid=r["gid_ci"], ci_date=r["date_ci"], p_raw=r["p_raw"],
                         n=ns,
                         extra={"label": label, "cell": cell_name, "gate": gate_name,
                                "mean_ask_sel": float(ask[sel].mean()),
                                "hit_sel": float(y[sel].mean()),
                                "dates_sel": int(df.loc[sel, "date"].nunique()),
                                "dates_ge_15": bool(df["date"].nunique() >= 15)})
    return {"n": int(n), "games": int(df["gid"].nunique()),
            "dates": int(df["date"].nunique()),
            "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
            "mean_ask": float(ask.mean()), "hit": float(y.mean()),
            "hits": int(y.sum()), "wilson_lo": float(wilson_lo(y.sum(), n)),
            "mean_fee": float(fee.mean()),
            "arms": arms, "comparisons": {f"{c}__vs__{b}": v for (c, b), v in comps.items()},
            "roi": roi}


def cells_from_df(df, label_prefix, context, tests, out_cells, formal_specs):
    """Mask and evaluate standard cells on a band (ask in [0.80,0.95)) frame."""
    out = {}
    side_no = df["side"].astype(str).str.lower().eq("no").to_numpy()
    ask = df["ask"].to_numpy(float)
    masks = {
        "NO_80_95": side_no & (ask >= 0.80) & (ask < 0.95),
        "NO_85_90": side_no & (ask >= 0.85) & (ask < 0.90),
        "NO_90_95": side_no & (ask >= 0.90) & (ask < 0.95),
        "NO_80_85": side_no & (ask >= 0.80) & (ask < 0.85),
        "ALL_80_95": (ask >= 0.80) & (ask < 0.95),
    }
    for cname, mask in masks.items():
        sub = df[mask].copy()
        if len(sub) < MIN_CELL_N:
            out[f"{label_prefix}|{cname}"] = {"n": int(len(sub)), "status": "insufficient_n"}
            continue
        res = evaluate_cell(sub, cname, label_prefix, context, tests, formal_specs)
        res["label"] = label_prefix
        res["cell"] = cname
        res["context"] = context
        out[f"{label_prefix}|{cname}"] = res
    out_cells.update(out)
    return out


# ---------------------------------------------------------------------------
# Historical folds
# ---------------------------------------------------------------------------
def build_prob_frame(meta, p_mkt, p_model, suites_mkt, suites_model):
    """Apply fitted market/model calibrators to a test band frame."""
    d = meta.copy()
    out_m = apply_calibrator_suite(suites_mkt, p_mkt) if suites_mkt is not None else None
    out_mod = apply_calibrator_suite(suites_model, p_model) if suites_model is not None else None
    d["mkt_raw"] = np.clip(p_mkt, 1e-6, 1 - 1e-6)
    if out_m:
        for k, v in out_m.items():
            d[f"mkt_{k}"] = v
    if out_mod:
        d["model_raw"] = np.clip(p_model, 1e-6, 1 - 1e-6)
        for k, v in out_mod.items():
            d[f"model_{k}"] = v
    else:
        d["model_raw"] = np.nan
    return d


def process_hist_fold(sport, fold, train_seasons, test_season, hist_df, tests, out):
    tr_all = hist_df[hist_df["season"].isin(train_seasons)].copy()
    te_all = hist_df[hist_df["season"] == test_season].copy()
    if len(tr_all) < 50 or len(te_all) < 30:
        return None, None
    gid_overlap = len(set(tr_all["gid"].astype(str)) & set(te_all["gid"].astype(str)))
    # chronological check + 70/30 split inside train
    fit, cal, dates, cut = split_chrono(tr_all, 0.70)
    if len(fit) < 30 or len(cal) < 20:
        # fallback: use train as fit, cal = train (flag)
        fit = tr_all.copy()
        cal = tr_all.copy()
        cut = "fallback_all_train"
    chrono_ok = bool(fit["date"].max() < te_all["date"].min()
                     and cal["date"].max() < te_all["date"].min())
    # PMF for NHL needs causal scale k fitted on the fit split only
    if sport == "NHL":
        fit, k = add_nhl_pmf(fit, [fit])
        cal, _ = add_nhl_pmf(fit, [cal])
        te_all, _ = add_nhl_pmf(fit, [te_all])
        tr_all = pd.concat([fit, cal], ignore_index=True)
    # model features trained on fit split only
    feats = choose_feats(fit)
    p_model_cal = B629.fit_predict_lr(fit, cal, feats, C=0.1) if len(feats) else np.full(len(cal), 0.5)
    p_model_te = B629.fit_predict_lr(fit, te_all, feats, C=0.1) if len(feats) else np.full(len(te_all), 0.5)
    # calibration subset selection: tail band if enough, else global cal
    cal_band_mask = (cal["ask"].to_numpy(float) >= BAND_LO) & (cal["ask"].to_numpy(float) < BAND_HI)
    if int(cal_band_mask.sum()) >= 60:
        scope = "tail_band"
        cal_mkt_scores = cal.loc[cal_band_mask, "fair"].to_numpy(float)
        cal_y = cal.loc[cal_band_mask, "y"].to_numpy(float)
        cal_model_scores = p_model_cal[cal_band_mask]
    else:
        scope = "global"
        cal_mkt_scores = cal["fair"].to_numpy(float)
        cal_y = cal["y"].to_numpy(float)
        cal_model_scores = p_model_cal
    suite_mkt, meta_mkt = fit_calibrator_suite(cal_mkt_scores, cal_y)
    suite_model, meta_model = fit_calibrator_suite(cal_model_scores, cal_y)
    # test band rows only (all cells are in band)
    te_band = te_all[(te_all["ask"].to_numpy(float) >= BAND_LO)
                     & (te_all["ask"].to_numpy(float) < BAND_HI)].copy()
    te_band["model_pred_tmp"] = p_model_te[(te_all["ask"].to_numpy(float) >= BAND_LO)
                                           & (te_all["ask"].to_numpy(float) < BAND_HI)]
    meta = pd.DataFrame({
        "sport": sport, "fold": fold, "date": te_band["date"].astype(str).to_numpy(),
        "gid": te_band["gid"].astype(str).to_numpy(),
        "side": te_band["side"].astype(str).str.lower().to_numpy(),
        "series": te_band.get("market", pd.Series("", index=te_band.index)).astype(str).to_numpy(),
        "ask": te_band["ask"].to_numpy(float),
        "y": te_band["y"].to_numpy(float),
        "line": pd.to_numeric(te_band.get("line"), errors="coerce").to_numpy(float),
    })
    df_eval = build_prob_frame(meta, te_band["fair"].to_numpy(float),
                               te_band["model_pred_tmp"].to_numpy(float),
                               suite_mkt, suite_model)
    meta_fold = {
        "sport": sport, "fold": fold, "train_seasons": list(train_seasons),
        "test_season": test_season,
        "n_train": int(len(tr_all)), "n_fit": int(len(fit)), "n_cal": int(len(cal)),
        "cal_scope": scope, "n_cal_used": int(len(cal_y)),
        "cal_cutoff": str(cut), "gid_overlap": int(gid_overlap),
        "chronological": chrono_ok,
        "features": feats, "k_nhl": (float(k) if sport == "NHL" else None),
        "cal_meta": {"market": meta_mkt, "model": meta_model},
        "test_band_rows": int(len(df_eval)),
        "test_band_no": int((df_eval["side"] == "no").sum()),
    }
    out.setdefault("historical_f1f2", {}).setdefault(sport, {}).setdefault("folds", {})[fold] = meta_fold
    return df_eval, meta_fold


# ---------------------------------------------------------------------------
# F3 calibrators + arms
# ---------------------------------------------------------------------------
def fit_f3_market_calibrators(hist_frames):
    """Fit market tail calibrators per sport using pre-Dec-2026 data only."""
    res = {}
    for sport in SPORTS:
        df = hist_frames.get(sport)
        if df is None or len(df) == 0:
            continue
        band = df[(df["ask"].to_numpy(float) >= BAND_LO) & (df["ask"].to_numpy(float) < BAND_HI)]
        d25 = df[df["season"] == "2025-26"]
        b25 = d25[(d25["ask"].to_numpy(float) >= BAND_LO) & (d25["ask"].to_numpy(float) < BAND_HI)]
        if len(b25) >= 100:
            cal = b25; scope = "hist2025_tail"
        elif len(band) >= 60:
            cal = band; scope = "hist_all_tail"
        elif len(d25) >= 50:
            cal = d25; scope = "hist2025_global"
        elif len(df) >= 50:
            cal = df; scope = "hist_all_global"
        else:
            res[sport] = {"scope": "insufficient", "n_cal": 0}
            continue
        suite, meta = fit_calibrator_suite(cal["fair"].to_numpy(float), cal["y"].to_numpy(float))
        res[sport] = {"scope": scope, "n_cal": int(len(cal)), "suite": suite, "meta": meta}
    return res


def fit_f3_model_calibrators(sport, hist_df, hist_uni_sport=None):
    """Fit model-score calibrators on pre-Dec training data. Returns suite,
    meta, and a callable that predicts F3 model scores.
    For NBA/NHL use unified LR trained on 2025-26 hist_uni; for others skip."""
    if sport in ("NBA", "NHL") and hist_uni_sport is not None and len(hist_uni_sport) > 100:
        hu = hist_uni_sport.copy()
        hu["y"] = pd.to_numeric(hu["hit"], errors="coerce")
        hu = hu[hu["y"].isin([0, 1])].reset_index(drop=True)
        feats = B629.UNI_NBA_FEATS if sport == "NBA" else B629.UNI_NHL_FEATS
        # keep features available in both hist_uni and F3 built later; caller filters
        return {"hu": hu, "feats": feats}
    return None


# ---------------------------------------------------------------------------
# Combo study
# ---------------------------------------------------------------------------
def estimate_rho_hist(hist_frames, seed=SEED):
    rng = np.random.default_rng(seed)
    xs, ys = [], []
    for sport, df in hist_frames.items():
        if df is None or len(df) == 0:
            continue
        d = df[df["side"].astype(str).str.upper() == "NO"].copy()
        d = d[np.isfinite(d["fair"].to_numpy(float))]
        d["resid"] = d["y"].to_numpy(float) - d["fair"].to_numpy(float)
        for g, grp in d.groupby("gid", sort=False):
            if len(grp) < 2:
                continue
            r = grp["resid"].to_numpy(float)
            m = len(r)
            if m > 25:
                idx = rng.choice(m, size=25, replace=False)
                r = r[idx]
                m = 25
            for i in range(m):
                for j in range(i + 1, m):
                    xs.append(r[i]); ys.append(r[j])
            if len(xs) > 250000:
                break
        if len(xs) > 250000:
            break
    if len(xs) < 200:
        return 0.10, {"n_pairs": len(xs), "fallback": True}
    a = np.asarray(xs); b = np.asarray(ys)
    rho = float(np.corrcoef(a, b)[0, 1]) if a.std() > 1e-9 and b.std() > 1e-9 else 0.10
    if not np.isfinite(rho):
        rho = 0.10
    rho = float(np.clip(rho, -0.2, 0.8))
    return rho, {"n_pairs": int(len(xs)), "fallback": False}


def biv_normal_cdf(z1, z2, rho):
    if abs(rho) < 1e-9:
        return float(ndist.cdf(z1) * ndist.cdf(z2))
    return float(multivariate_normal.cdf([z1, z2], mean=[0.0, 0.0],
                                         cov=[[1.0, rho], [rho, 1.0]]))


def biv_t_cdf(z1, z2, rho, df=5.0):
    if abs(rho) < 1e-9:
        from scipy.stats import t as tdist
        return float(tdist.cdf(z1, df) * tdist.cdf(z2, df))
    return float(multivariate_t.cdf([z1, z2], loc=[0.0, 0.0],
                                    shape=[[1.0, rho], [rho, 1.0]], df=df))


def copula_joint(p1, p2, rho, kind="gauss", df=5.0):
    p1 = np.clip(np.asarray(p1, float), 1e-6, 1 - 1e-6)
    p2 = np.clip(np.asarray(p2, float), 1e-6, 1 - 1e-6)
    out = np.empty(len(p1))
    if kind == "gauss":
        for i in range(len(p1)):
            z1 = ndist.ppf(p1[i]); z2 = ndist.ppf(p2[i])
            out[i] = biv_normal_cdf(z1, z2, rho)
    else:
        from scipy.stats import t as tdist
        for i in range(len(p1)):
            z1 = tdist.ppf(p1[i], df); z2 = tdist.ppf(p2[i], df)
            out[i] = biv_t_cdf(z1, z2, rho, df)
    return np.clip(out, 1e-6, 1 - 1e-6)


def run_combo_study(f3_band, rho, tests, out):
    res = {"rho": rho, "cells": {}}
    d = f3_band[(f3_band["side"].astype(str) == "no")
                & (f3_band["ask"].astype(float) >= 0.80)
                & (f3_band["ask"].astype(float) < 0.95)].copy()
    d["p_primary"] = pd.to_numeric(d.get("mkt_va"), errors="coerce")
    d["p_alt"] = pd.to_numeric(d.get("mkt_beta"), errors="coerce")
    d = d[np.isfinite(d["p_primary"]) & np.isfinite(d["mkt_raw"])
          & np.isfinite(d["y"]) & np.isfinite(d["ask"])]
    if len(d) < 40:
        out["combo_study"] = res
        return
    rows = []
    for date, g in d.groupby("date", sort=True):
        g = g.sort_values("p_primary", ascending=False).reset_index(drop=True)
        used = set()
        n_pair = 0
        for i in range(len(g)):
            if i in used:
                continue
            if n_pair >= 20:
                break
            for j in range(i + 1, len(g)):
                if j in used:
                    continue
                if g.loc[i, "gid"] == g.loc[j, "gid"]:
                    continue
                used.add(i); used.add(j)
                a = g.loc[i]; b = g.loc[j]
                prod_ask = float(a["ask"] * b["ask"])
                price = prod_ask * H29_CUT
                cost = price + fee_ceil(price)
                yc = float(a["y"] * b["y"])
                rows.append({
                    "date": date, "gid": f"{a['gid']}|{b['gid']}",
                    "sport": f"{a['sport']}|{b['sport']}",
                    "prod_ask": prod_ask, "price_h29": price, "cost": cost,
                    "y": yc,
                    "p_base": float(a["mkt_raw"] * b["mkt_raw"]),
                    "p_ind": float(a["p_primary"] * b["p_primary"]),
                    "p_alt_ind": float(a["p_alt"] * b["p_alt"]),
                    "p1": float(a["p_primary"]), "p2": float(b["p_primary"]),
                    "ask1": float(a["ask"]), "ask2": float(b["ask"]),
                })
                n_pair += 1
                break
    if len(rows) < MIN_CELL_N:
        out["combo_study"] = res
        return
    cdf = pd.DataFrame(rows)
    cdf["p_gauss"] = copula_joint(cdf["p1"], cdf["p2"], rho, "gauss")
    cdf["p_t"] = copula_joint(cdf["p1"], cdf["p2"], rho, "t", df=5.0)
    y = cdf["y"].to_numpy(float)
    day = cdf["date"].astype(str).to_numpy()
    gid = cdf["gid"].astype(str).to_numpy()
    cell = {"n_combos": int(len(cdf)), "dates": int(cdf["date"].nunique()),
            "hit_rate": float(y.mean()), "mean_prod_ask": float(cdf["prod_ask"].mean()),
            "mean_cost_h29": float(cdf["cost"].mean()),
            "rho_used": float(rho), "arms": {}}
    for arm in ("p_base", "p_ind", "p_alt_ind", "p_gauss", "p_t"):
        p = cdf[arm].to_numpy(float)
        cell["arms"][arm] = {
            "mean_p": float(p.mean()),
            "brier": float(((y - p) ** 2).mean()),
            "logloss": float(-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6))
                               + (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6))).mean()),
        }
    for arm in ("p_ind", "p_alt_ind", "p_gauss", "p_t"):
        for metric in ("brier", "logloss"):
            ev = boot_metric_pair(y, cdf[arm].to_numpy(float), cdf["p_base"].to_numpy(float),
                                  gid, day, metric, B=B_BOOT,
                                  seed=SEED + abs(hash(("combo", arm, metric))) % 100000)
            cell["arms"][arm][f"vs_base_{metric}"] = ev
            add_test(tests, id=f"F3_COMBO|{arm}_vs_base|{metric}",
                     family=f"f3_combo_{metric}",
                     hypothesis=f"combo {arm} beats independent mid product on {metric}",
                     metric=metric, delta=ev["delta"], direction="-",
                     ci_gid=ev["ci_gid"], ci_date=ev["ci_date"], p_raw=ev["p_raw"], n=int(ev["n"]),
                     extra={"arm": arm, "baseline": "p_base", "n_combos": int(len(cdf)),
                            "dates": int(cdf["date"].nunique()), "h29_cut": H29_CUT})
    # combo ROI at H29 cut: all combos and gated by p_combo > cost
    cost = cdf["cost"].to_numpy(float)
    for arm in ("p_ind", "p_gauss", "p_t"):
        p = cdf[arm].to_numpy(float)
        sel = p > cost
        rec = {"n_sel": int(sel.sum())}
        if sel.sum() >= MIN_SEL_N:
            r = boot_roi(y[sel] - cost[sel], cost[sel], gid[sel], day[sel],
                         B=B_BOOT, seed=SEED + abs(hash(("combo_roi", arm))) % 100000)
            rec.update({"roi": r["roi"], "gid_ci": r["gid_ci"], "date_ci": r["date_ci"],
                        "p_roi": r["p_raw"], "hit_sel": float(y[sel].mean()),
                        "break_even_cut_mean": float((p[sel] / cdf["prod_ask"].to_numpy(float)[sel]).mean())})
            add_test(tests, id=f"F3_COMBO|ROI|{arm}",
                     family="f3_combo_roi",
                     hypothesis="positive H29-cut combo ROI gated by calibrated combo probability",
                     metric="roi_ceil", delta=r["roi"], direction="+",
                     ci_gid=r["gid_ci"], ci_date=r["date_ci"], p_raw=r["p_raw"], n=int(sel.sum()),
                     extra={"arm": arm, "n_combos": int(len(cdf)),
                            "dates": int(cdf["date"].nunique()), "h29_cut": H29_CUT,
                            "dates_ge_15": bool(cdf["date"].nunique() >= 15)})
        cell["arms"][arm]["roi_gated"] = rec
    # raw all-combo ROI reference
    rraw = boot_roi(y - cost, cost, gid, day, B=B_BOOT, seed=SEED + 999)
    cell["roi_raw_all"] = {"roi": rraw["roi"], "gid_ci": rraw["gid_ci"],
                           "date_ci": rraw["date_ci"], "p_roi": rraw["p_raw"], "n": int(len(cdf))}
    res["cells"]["NO_80_95"] = cell
    out["combo_study"] = res


# ---------------------------------------------------------------------------
# Maker adverse-selection simulation
# ---------------------------------------------------------------------------
def run_maker_sim(tests, out, f3_band=None):
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM_PY))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
    except Exception as e:
        out["maker_sim"] = {"error": str(e)}
        return
    try:
        df = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        out["maker_sim"] = {"error": f"standardize failed: {e}"}
        return
    dates = sorted(df["slate_date"].astype(str).unique().tolist())
    info = {"rows": int(len(df)), "dates": len(dates),
            "date_min": dates[0] if dates else None, "date_max": dates[-1] if dates else None,
            "cells": {}, "diagnostic_only_lt15_dates": bool(len(dates) < 15)}
    sub = df.copy()
    if "sport" in sub.columns:
        sub = sub[sub["sport"].astype(str).str.upper().isin(["NBA", "NHL", "NCAAB"])]
    if "side" in sub.columns:
        sub = sub[sub["side"].astype(str).str.lower() == "no"]
    if "ask" in sub.columns:
        sub = sub[(sub["ask"].astype(float) >= 0.80) & (sub["ask"].astype(float) < 0.95)]
    if "spread" in sub.columns:
        sub = sub[sub["spread"].astype(float) <= 0.05]
    sub = sub.reset_index(drop=True)
    # diagnostic calibrated gate: fit tail Platt on F3 band NO rows outside shadow dates
    gate_fn = None
    gate_meta = None
    if f3_band is not None and len(f3_band):
        d = f3_band[(f3_band["side"].astype(str) == "no")
                    & (f3_band["ask"].astype(float) >= 0.80)
                    & (f3_band["ask"].astype(float) < 0.95)].copy()
        outside = d[(d["date"].astype(str) < dates[0]) | (d["date"].astype(str) > dates[-1])]
        if len(outside) >= 100:
            suite, meta = fit_calibrator_suite(outside["mkt_raw"].to_numpy(float),
                                               outside["y"].to_numpy(float))
            gate_fn = (lambda q: apply_calibrator_suite(suite, q))
            gate_meta = {"fit_rows": int(len(outside)), "fit_dates": int(outside["date"].nunique()),
                         "fit_rule": "F3 band NO rows outside shadow date range"}
        else:
            gate_meta = {"fit_rows": int(len(outside)), "status": "insufficient_outside_dates"}
    if gate_fn is not None and len(sub):
        mid = 0.5 * (sub["ask"].to_numpy(float) + sub["bid"].to_numpy(float))
        ap = gate_fn(mid)
        sub["p_cal"] = ap["platt"]
        sub["p_va_lo"] = ap["va_lo"]
    else:
        sub["p_cal"] = np.nan
        sub["p_va_lo"] = np.nan
    info["calibrated_gate"] = gate_meta
    # Define arm subsets: raw, model_p gate, calibrated gate, VA-lower gate
    arm_sets = {"raw": sub}
    if "model_p" in sub.columns:
        mp = pd.to_numeric(sub["model_p"], errors="coerce").to_numpy(float)
        arm_sets["model_gate"] = sub[np.isfinite(mp) & (mp > sub["ask"].to_numpy(float))].copy()
    if "p_cal" in sub.columns and sub["p_cal"].notna().any():
        pc = sub["p_cal"].to_numpy(float)
        arm_sets["cal_gate"] = sub[np.isfinite(pc) & (pc > sub["ask"].to_numpy(float))].copy()
        pv = sub["p_va_lo"].to_numpy(float)
        arm_sets["va_lo_gate"] = sub[np.isfinite(pv) & (pv > sub["ask"].to_numpy(float))].copy()
    for cname, ss in arm_sets.items():
        if len(ss) == 0:
            info["cells"][cname] = {"n": 0}
            continue
        cell = {"n": int(len(ss)),
                "n_dates": int(ss["slate_date"].nunique()) if "slate_date" in ss.columns else None,
                "mean_ask": float(ss["ask"].mean()) if "ask" in ss.columns else None,
                "hit": float(ss["hit"].mean()) if "hit" in ss.columns else None}
        for arm, lcol, fcol in [("L_bid", "L_bid", "fill_bid"), ("L_1c", "L_1c", "fill_1c")]:
            try:
                st = ms.cell_stats(ss, lcol, fcol, B=B_BOOT, seed=SEED + 11 + len(cname) + len(arm))
                pt = (st or {}).get("point", {}) or {}
                cid = (st or {}).get("ci_date", {}) or {}
                cig = (st or {}).get("ci_gid", {}) or {}
                cell[arm] = {
                    "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                    "y_fill": pt.get("y_fill"), "y_all": pt.get("y_all"),
                    "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "roi_uncond_ceil": pt.get("roi_uncond_ceil"),
                    "roi_fill_ci_date": cid.get("roi_fill_ceil"),
                    "roi_fill_ci_gid": cig.get("roi_fill_ceil"),
                    "p_roi_fill_pos": cid.get("p_roi_fill_pos"),
                    "realized_minus_ask": pt.get("realized_minus_ask"),
                    "tail_bust_rate": pt.get("tail_bust_rate"),
                }
                roi = pt.get("roi_fill_ceil"); ci = cid.get("roi_fill_ceil"); pv = cid.get("p_roi_fill_pos")
                if roi is not None and pv is not None:
                    add_test(tests, id=f"MAKER|{cname}|{arm}|roi_fill_ceil",
                             family="maker_adverse_selection",
                             hypothesis="fill-conditional maker ROI > 0 (diagnostic only, <15 shadow dates)",
                             metric="roi_fill_ceil", delta=float(roi), direction="+",
                             ci_gid=(cig.get("roi_fill_ceil") if isinstance(cig.get("roi_fill_ceil"), list) else None),
                             ci_date=(list(ci) if isinstance(ci, (list, tuple)) else None),
                             p_raw=float(pv), n=int(pt.get("n_fill") or len(ss)),
                             extra={"cell": cname, "arm": arm, "n_fill": pt.get("n_fill"),
                                    "fill_rate": pt.get("fill_rate"), "y_fill": pt.get("y_fill"),
                                    "adverse_vs_all": pt.get("adverse_vs_all"),
                                    "diagnostic_only_lt15_dates": True})
            except Exception as e:
                cell[arm] = {"error": str(e)}
        info["cells"][cname] = cell
    out["maker_sim"] = info


# ---------------------------------------------------------------------------
# Creative PBP WF test
# ---------------------------------------------------------------------------
def run_creative_pbp(hist_uni, f3_band, tests, out):
    res = {}
    hu = hist_uni.get("NBA")
    if hu is None or len(hu) < 500:
        out["creative_pbp"] = {"error": "NBA hist_uni unavailable"}
        return
    hu = hu.copy()
    hu["y"] = pd.to_numeric(hu["hit"], errors="coerce")
    hu = hu[hu["y"].isin([0, 1])].reset_index(drop=True)
    base_feats = [c for c in B629.UNI_NBA_FEATS if c in hu.columns and not c.startswith("pbp_")]
    pbp_feats = [c for c in B629.UNI_NBA_FEATS if c in hu.columns and c.startswith("pbp_")]
    if "pbp_close_minus_garbage" in hu.columns:
        pbp_feats = pbp_feats + ["pbp_close_minus_garbage"]
    if "z2" in hu.columns:
        hu["blow_close_z"] = pd.to_numeric(hu["z2"], errors="coerce") * pd.to_numeric(
            hu.get("pbp_garbage_share_prior10", pd.Series(np.nan, index=hu.index)), errors="coerce")
        pbp_feats = pbp_feats + ["blow_close_z"]
    pbp_feats = [c for c in dict.fromkeys(pbp_feats) if c in hu.columns]
    res["features"] = {"base": base_feats, "pbp_creative": pbp_feats,
                       "coverage": {c: float(pd.to_numeric(hu[c], errors="coerce").notna().mean())
                                    for c in base_feats + pbp_feats}}
    # within 2025-26 chronological WF 65/35
    dates = sorted(hu["date"].astype(str).unique())
    if len(dates) >= 5:
        cut = dates[int(len(dates) * 0.65)]
        tr = hu[hu["date"].astype(str) < cut].copy()
        te = hu[hu["date"].astype(str) >= cut].copy()
        if len(tr) > 200 and len(te) > 200:
            p_base = B629.fit_predict_lr(tr, te, base_feats, C=0.1) if base_feats else np.full(len(te), 0.5)
            p_pbp = B629.fit_predict_lr(tr, te, base_feats + pbp_feats, C=0.1) \
                if (base_feats + pbp_feats) else np.full(len(te), 0.5)
            te["p_base_model"] = np.clip(p_base, 1e-6, 1 - 1e-6)
            te["p_pbp_model"] = np.clip(p_pbp, 1e-6, 1 - 1e-6)
            y = te["y"].to_numpy(float)
            gid = te["gid"].astype(str).to_numpy()
            day = te["date"].astype(str).to_numpy()
            wf = {"train_cutoff": str(cut), "n_train": int(len(tr)), "n_test": int(len(te)),
                  "n_test_band_no": int(((te["ask"].astype(float) >= 0.80)
                                         & (te["ask"].astype(float) < 0.95)
                                         & (te["side"].astype(str).str.upper() == "NO")).sum())}
            for metric in ("brier", "logloss"):
                ev = boot_metric_pair(y, te["p_pbp_model"].to_numpy(float),
                                      te["p_base_model"].to_numpy(float),
                                      gid, day, metric, B=B_BOOT,
                                      seed=SEED + abs(hash(("pbp_wf", metric))) % 100000)
                wf[f"pbp_vs_base_{metric}"] = ev
                add_test(tests, id=f"PBP|NBA|2025_26_WF|{metric}_vs_base",
                         family=f"creative_pbp_{metric}",
                         hypothesis="creative PBP variables improve NBA model OOS",
                         metric=metric, delta=ev["delta"], direction="-",
                         ci_gid=ev["ci_gid"], ci_date=ev["ci_date"], p_raw=ev["p_raw"], n=int(ev["n"]),
                         extra={"test": "within_2025_26_WF_all_rows", "train_cutoff": str(cut)})
            # band NO subset if enough rows
            mb = ((te["ask"].astype(float) >= 0.80) & (te["ask"].astype(float) < 0.95)
                  & (te["side"].astype(str).str.upper() == "NO")).to_numpy()
            if mb.sum() >= MIN_CELL_N:
                for metric in ("brier", "logloss"):
                    ev = boot_metric_pair(y[mb], te["p_pbp_model"].to_numpy(float)[mb],
                                          te["p_base_model"].to_numpy(float)[mb],
                                          gid[mb], day[mb], metric, B=B_BOOT,
                                          seed=SEED + 17 + abs(hash(("pbp_wf_band", metric))) % 100000)
                    wf[f"band_no_pbp_vs_base_{metric}"] = ev
            res["within_2025_26"] = wf
    # F3 NBA band NO: train on 2025-26 70% fit, evaluate band NO
    fit, cal, dd, cut = split_chrono(hu, 0.70)
    if f3_band is not None and len(f3_band):
        fb = f3_band[(f3_band["sport"].astype(str) == "NBA")
                     & (f3_band["side"].astype(str) == "no")
                     & (f3_band["ask"].astype(float) >= 0.80)
                     & (f3_band["ask"].astype(float) < 0.95)].copy()
        if len(fb) >= MIN_CELL_N:
            fb["blow_close_z"] = pd.to_numeric(fb.get("z2"), errors="coerce") * pd.to_numeric(
                fb.get("pbp_garbage_share_prior10", pd.Series(np.nan, index=fb.index)), errors="coerce")
            p_base = B629.fit_predict_lr(fit, fb, base_feats, C=0.1)
            p_pbp = B629.fit_predict_lr(fit, fb, base_feats + pbp_feats, C=0.1)
            y = fb["y"].to_numpy(float)
            gid = fb["gid"].astype(str).to_numpy()
            day = fb["date"].astype(str).to_numpy()
            f3res = {"n": int(len(fb)), "dates": int(fb["date"].nunique()),
                     "train_n": int(len(fit)),
                     "p_base_mean": float(p_base.mean()), "p_pbp_mean": float(p_pbp.mean())}
            for metric in ("brier", "logloss"):
                ev = boot_metric_pair(y, p_pbp, p_base, gid, day, metric, B=B_BOOT,
                                      seed=SEED + 71 + abs(hash(("pbp_f3", metric))) % 100000)
                f3res[f"pbp_vs_base_{metric}"] = ev
                add_test(tests, id=f"PBP|NBA|F3_band_NO|{metric}_vs_base",
                         family=f"creative_pbp_{metric}",
                         hypothesis="creative PBP variables improve NBA band NO OOS on F3",
                         metric=metric, delta=ev["delta"], direction="-",
                         ci_gid=ev["ci_gid"], ci_date=ev["ci_date"], p_raw=ev["p_raw"], n=int(ev["n"]),
                         extra={"test": "F3_NBA_band_NO", "dates": int(fb["date"].nunique())})
            res["f3_nba_band_no"] = f3res
    out["creative_pbp"] = res


# ---------------------------------------------------------------------------
# Frozen evaluator wrapper
# ---------------------------------------------------------------------------
def run_frozen_evaluator(pred_df):
    if pred_df is None or len(pred_df) == 0:
        return {"ran": False, "reason": "no primary F3 predictions"}
    WORK.mkdir(parents=True, exist_ok=True)
    sub = pred_df[(pred_df["sport"] == "NBA") & (pred_df["side"] == "no") &
                  (pred_df["ask"] >= 0.85) & (pred_df["ask"] < 0.95)].copy()
    if len(sub) < 50:
        return {"ran": False, "reason": "primary slice <50 rows"}
    pfile = WORK / "fbq657_f3_primary_preds.csv"
    sub_out = sub[["ticker", "side", "date", "gid", "ask", "mid", "y", "p_model_f3", "p_mkt_f3"]].copy()
    sub_out = sub_out.rename(columns={"p_model_f3": "p_model", "p_mkt_f3": "p_market"})
    sub_out.to_csv(pfile, index=False)
    res = {"ran": True, "primary_slice": "NBA|STD|no|0.85-0.95 nearest T-60 F3",
           "n": int(len(sub_out)), "rows": int(sub_out["gid"].nunique()),
           "dates": int(sub_out["date"].nunique())}
    ev_json = WORK / "fbq657_frozen_eval_out.json"
    cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pfile),
           "--study-id", STUDY, "--variant-id", "F3_NBA_HIGH_ASK_NO_T60",
           "--family", "fbq657", "--status", "discard", "--no-log",
           "--out", str(ev_json), "--bootstrap", str(B_BOOT)]
    try:
        rr = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        res["frozen_eval_invoked"] = True
        res["frozen_eval_returncode"] = rr.returncode
        if rr.returncode != 0:
            res["frozen_eval_error_tail"] = (rr.stderr or rr.stdout or "")[-400:]
    except Exception as e:
        res["frozen_eval_err"] = str(e)
    fe_metrics = None
    if ev_json.exists():
        try:
            evd = json.loads(ev_json.read_text())
            fe_metrics = evd.get("metrics", evd)
            res["frozen_eval_summary"] = {k: fe_metrics.get(k) for k in
                                          ("n", "hit_rate", "brier", "log_loss", "brier_market",
                                           "brier_skill_vs_market", "roi_post_fee",
                                           "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                           "date_min", "date_max")}
        except Exception as e:
            res["frozen_eval_read_err"] = str(e)
    if fe_metrics:
        claimed_file = WORK / "fbq657_claimed.json"
        claimed = {k: fe_metrics.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee", "hit_rate")
                   if fe_metrics.get(k) is not None}
        claimed_file.write_text(json.dumps(claimed, indent=2))
        bcmd = [sys.executable, str(BLIND), "--preds", str(pfile), "--claimed", str(claimed_file),
                "--tol", "0.0001", "--min-n", "50", "--bootstrap", "1000", "--json"]
        try:
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            res["blind_invoked"] = True
            res["blind_returncode"] = br.returncode
            try:
                bo = json.loads(br.stdout) if br.stdout else {}
                rec = bo.get("recomputed", {}) or {}
                res["blind_summary"] = {
                    "blocks": bo.get("blocks", []), "notes": bo.get("notes", []),
                    "edge_notes": bo.get("edge_notes", []),
                    "recomputed": {k: rec.get(k) for k in
                                   ("n", "hit_rate", "brier", "log_loss", "roi_post_fee",
                                    "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                    "date_min", "date_max")},
                }
            except Exception:
                res["blind_summary_parse"] = "non-json-output"
            if br.returncode != 0:
                res["blind_output_tail"] = (br.stderr or br.stdout or "")[-400:]
        except Exception as e:
            res["blind_err"] = str(e)
        try:
            if claimed_file.exists():
                claimed_file.unlink()
        except Exception:
            pass
    for f in [pfile, ev_json]:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    return res


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    log("starting FBQ-657" + (" [SMOKE]" if SMOKE else ""))
    for p in [OUT_JSON, OUT_MD, OUT_PY]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")

    con = duckdb.connect()
    con.execute("set threads=2")
    con.execute("set memory_limit='2GB'")

    res_map, res_counts, ticker_meta = B629.load_results_map()
    log(f"results map: {res_counts}")
    f3_cov = B629.audit_f3_coverage(con, res_map)
    log(f"F3 coverage global: {f3_cov['global']} gate={f3_cov['gate_15_dates_23k_legs']}")

    # ---------------- historical frames ----------------
    hist = {}
    for sport in SPORTS:
        hist[sport] = load_hist_frame(con, sport)
        log(f"hist {sport}: rows={len(hist[sport])}, seasons={sorted(hist[sport]['season'].unique().tolist()) if len(hist[sport]) else []}")
    # banned source count (audit)
    banned_n = int(con.execute(
        f"SELECT COUNT(*) AS n FROM read_parquet('{LEGS}') WHERE price_source='{BAN_SOURCE}'"
    ).fetchdf()["n"].iloc[0])

    tests = []
    out = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "rules": {
            "research_only": True, "sqlite_ro_uri_only": True, "sqlite_opened": False,
            "ban_translated_main_fair": True, "translated_main_fair_rows_banned": int(banned_n),
            "et_slate_date": True, "exact_fee_formula": "ceil(7*p*(1-p))/100",
            "h29_cut": H29_CUT, "spread_max": 0.05, "bootstrap_B": B_BOOT,
            "cluster": "gid and ET-date", "band": [BAND_LO, BAND_HI],
            "seed": SEED,
        },
        "coverage_audit": {"f3_quote_time_log": f3_cov, "results_counts": res_counts},
    }

    # ---------------- historical F1/F2 ----------------
    log("running historical F1/F2")
    hist_eval_frames = {"F1": [], "F2": []}
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    for sport in SPORTS:
        for fname, tr_seasons, te_season in folds:
            df_ev, meta = process_hist_fold(sport, fname, tr_seasons, te_season,
                                            hist[sport], tests, out)
            if df_ev is None:
                continue
            hist_eval_frames[fname].append(df_ev)
    # evaluate historical per-sport and pooled cells
    hist_formal_specs = [
        (arm, "mkt_raw", ("brier", "logloss", "tail_ece"))
        for arm in ("mkt_platt", "mkt_temp", "mkt_beta", "mkt_iso", "mkt_va")
    ] + [
        (arm, "model_raw", ("brier", "logloss", "tail_ece"))
        for arm in ("mkt_va", "model_platt", "model_beta", "model_va")
    ]
    hist_cells = {}
    for fname in ("F1", "F2"):
        if hist_eval_frames[fname]:
            pooled = pd.concat(hist_eval_frames[fname], ignore_index=True)
            # per-sport evaluation
            for sport, g in pooled.groupby("sport", sort=True):
                cells_from_df(g, f"{sport}|{fname}", "hist", tests, hist_cells, hist_formal_specs)
            cells_from_df(pooled, f"POOL|{fname}", "hist", tests, hist_cells, hist_formal_specs)
    out["historical_cells"] = hist_cells
    log(f"historical cells done: {len(hist_cells)}")

    # ---------------- F3 build ----------------
    log("building F3 panel/features")
    f3f, pbp, nhl_raw = build_f3_all(con, res_map)
    # F3 nearest-T60 panel audit
    f3_band = f3f[(f3f["ask"].astype(float) >= BAND_LO) & (f3f["ask"].astype(float) < BAND_HI)].copy()
    f3_band["mkt_raw"] = np.clip(f3_band["mid"].astype(float).to_numpy(), 1e-6, 1 - 1e-6)
    f3_band["served_raw"] = pd.to_numeric(f3_band.get("model_p"), errors="coerce").to_numpy(float)
    out["coverage_audit"]["f3_panel"] = {
        "rows": int(len(f3f)), "band_rows": int(len(f3_band)),
        "games": int(f3f["gid"].nunique()), "dates": int(f3f["date"].nunique()),
        "by_sport": {k: int(v) for k, v in f3f["sport"].value_counts().items()},
        "band_no_by_sport": {k: int(v) for k, v in
                             f3_band[f3_band["side"] == "no"]["sport"].value_counts().items()},
    }
    log(f"F3 band rows={len(f3_band)} dates={f3_band['date'].nunique()} by sport={out['coverage_audit']['f3_panel']['by_sport']}")

    # ---------------- F3 market calibrators ----------------
    log("fitting F3 market tail calibrators")
    mkt_cal = fit_f3_market_calibrators(hist)
    out["f3_market_calibrators"] = {
        k: {"scope": v.get("scope"), "n_cal": v.get("n_cal"),
            "meta": v.get("meta")} for k, v in mkt_cal.items()
    }
    # apply per sport
    for col in ("mkt_platt", "mkt_temp", "mkt_beta", "mkt_iso", "mkt_va", "mkt_va_lo", "mkt_va_hi"):
        f3_band[col] = np.nan
    for sport, c in mkt_cal.items():
        if "suite" not in c:
            continue
        mask = f3_band["sport"].astype(str) == sport
        if not mask.any():
            continue
        ap = apply_calibrator_suite(c["suite"], f3_band.loc[mask, "mkt_raw"].to_numpy(float))
        for k, v in ap.items():
            f3_band.loc[mask, f"mkt_{k}"] = v

    # ---------------- B1_LIVE_MARKET F3 (causal pooled market model) ----------------
    log("fitting B1_LIVE_MARKET causal baseline")
    b1_train_frames = []
    for sport, df in hist.items():
        if df is None or len(df) == 0:
            continue
        d = df[(df["ask"].to_numpy(float) >= BAND_LO) & (df["ask"].to_numpy(float) < BAND_HI)].copy()
        if len(d):
            b1_train_frames.append(d)
    if b1_train_frames:
        b1_tr = pd.concat(b1_train_frames, ignore_index=True)
        for sp in SPORTS:
            b1_tr[f"sp_{sp}"] = (b1_tr["sport"].astype(str) == sp).astype(float)
        b1_feats = ["logit_mkt", "side_no", "line"] + [f"sp_{sp}" for sp in SPORTS]
        # fit on all pre-Dec band rows (strictly prior to F3)
        p_b1 = B629.fit_predict_lr(b1_tr, b1_tr, b1_feats, C=0.1)
        out["b1_live_market"] = {"train_rows": int(len(b1_tr)), "features": b1_feats,
                                 "train_hit": float(b1_tr["y"].mean()),
                                 "note": "causal LR on all pre-Dec-2026 real-vig 80-95c band rows (pooled sports)"}
        fb = f3_band.copy()
        fb["side_no"] = (fb["side"].astype(str) == "no").astype(float)
        fb["logit_mkt"] = logit(fb["mkt_raw"].to_numpy(float))
        for sp in SPORTS:
            fb[f"sp_{sp}"] = (fb["sport"].astype(str) == sp).astype(float)
        fb["line"] = pd.to_numeric(fb.get("line"), errors="coerce")
        f3_band["b1_live"] = B629.fit_predict_lr(b1_tr, fb, b1_feats, C=0.1)
    else:
        f3_band["b1_live"] = np.nan
        out["b1_live_market"] = {"error": "no historical band rows"}

    # ---------------- F3 model arms ----------------
    log("building historical unified 2025-26 features for F3 model")
    hist_uni = B629.build_hist_unified(con, nhl_raw, pbp)
    if "pbp_close_minus_garbage" in pbp.columns:
        pass
    for sp in hist_uni:
        hu = hist_uni[sp]
        if "pbp_close_share_prior10" in hu.columns and "pbp_garbage_share_prior10" in hu.columns:
            hu["pbp_close_minus_garbage"] = (pd.to_numeric(hu["pbp_close_share_prior10"], errors="coerce")
                                             - pd.to_numeric(hu["pbp_garbage_share_prior10"], errors="coerce"))
        if "close_share" in hu.columns:
            pass
    if "pbp_close_share_prior10" in f3f.columns and "pbp_garbage_share_prior10" in f3f.columns and "pbp_close_minus_garbage" not in f3f.columns:
        f3f["pbp_close_minus_garbage"] = (pd.to_numeric(f3f["pbp_close_share_prior10"], errors="coerce")
                                          - pd.to_numeric(f3f["pbp_garbage_share_prior10"], errors="coerce"))
    if "pbp_close_minus_garbage" in f3f.columns and "pbp_close_minus_garbage" not in f3_band.columns:
        # F3 band may be a filtered copy; propagate via index-safe merge
        f3_band = f3_band.merge(f3f[["ticker", "side", "pbp_close_minus_garbage"]].drop_duplicates(["ticker", "side"]),
                                on=["ticker", "side"], how="left")

    f3_model_meta = {}
    model_pred_frames = []
    model_pred_cols = []
    for sport in ("NBA", "NHL"):
        hu = hist_uni.get(sport)
        if hu is None or len(hu) < 100:
            continue
        hu = hu.copy()
        hu["y"] = pd.to_numeric(hu["hit"], errors="coerce")
        hu = hu[hu["y"].isin([0, 1])].reset_index(drop=True)
        hu["date"] = hu["date"].astype(str).str[:10]
        hu["gid"] = hu["gid"].astype(str)
        feats_all = B629.UNI_NBA_FEATS if sport == "NBA" else B629.UNI_NHL_FEATS
        # filter features available with coverage
        feats = [c for c in feats_all if c in hu.columns and c in f3f.columns
                 and pd.to_numeric(hu[c], errors="coerce").notna().mean() >= 0.25]
        fit_h, cal_h, dts, cut = split_chrono(hu, 0.70)
        p_cal = B629.fit_predict_lr(fit_h, cal_h, feats, C=0.1)
        f3_sub = f3f[f3f["sport"].astype(str) == sport].copy()
        p_f3 = B629.fit_predict_lr(fit_h, f3_sub, feats, C=0.1)
        cal_band_mask = (cal_h["ask"].to_numpy(float) >= BAND_LO) & (cal_h["ask"].to_numpy(float) < BAND_HI)
        if int(cal_band_mask.sum()) >= 60:
            scope = "model_cal_tail_band"
            cal_scores = p_cal[cal_band_mask]
            cal_y = cal_h.loc[cal_band_mask, "y"].to_numpy(float)
        else:
            scope = "model_cal_global"
            cal_scores = p_cal
            cal_y = cal_h["y"].to_numpy(float)
        suite, meta = fit_calibrator_suite(cal_scores, cal_y)
        f3_model_meta[sport] = {"features": feats, "n_fit": int(len(fit_h)), "n_cal": int(len(cal_h)),
                                "cal_scope": scope, "n_cal_used": int(len(cal_y)),
                                "cal_cutoff": str(cut), "cal_meta": meta}
        # write per (ticker, side) model arms back to f3_band and f3f
        pred = pd.DataFrame({"ticker": f3_sub["ticker"].astype(str).to_numpy(),
                             "side": f3_sub["side"].astype(str).to_numpy(),
                             "model_raw": np.clip(p_f3, 1e-6, 1 - 1e-6)})
        ap = apply_calibrator_suite(suite, p_f3)
        for k, v in ap.items():
            pred[f"model_{k}"] = v
        model_pred_frames.append(pred)
        model_pred_cols = [c for c in pred.columns if c not in ("ticker", "side")]
    if model_pred_frames:
        pred_all = pd.concat(model_pred_frames, ignore_index=True).drop_duplicates(["ticker", "side"], keep="last")
        for target_name in ("f3_band", "f3f"):
            tgt = f3_band if target_name == "f3_band" else f3f
            tgt = tgt.drop(columns=[c for c in model_pred_cols if c in tgt.columns], errors="ignore")
            tgt = tgt.merge(pred_all, on=["ticker", "side"], how="left")
            if target_name == "f3_band":
                f3_band = tgt
            else:
                f3f = tgt
    out["f3_model_calibrators"] = f3_model_meta

    # ensure model columns exist on f3_band even for NCAAB
    for c in ("model_raw", "model_platt", "model_temp", "model_beta", "model_iso",
              "model_va", "model_va_lo", "model_va_hi"):
        if c not in f3_band.columns:
            f3_band[c] = np.nan

    # ---------------- F3 evaluation cells ----------------
    log("evaluating F3 cells")
    f3_formal_specs = []
    for arm in ("mkt_platt", "mkt_temp", "mkt_beta", "mkt_iso", "mkt_va"):
        for base_col in ("mkt_raw", "b1_live"):
            f3_formal_specs.append((arm, base_col, ("brier", "logloss", "tail_ece")))
    for arm in ("mkt_raw", "mkt_va", "mkt_beta", "model_platt", "model_beta", "model_va"):
        f3_formal_specs.append((arm, "served_raw", ("brier", "logloss")))
    for arm in ("mkt_va", "model_platt", "model_beta", "model_va"):
        f3_formal_specs.append((arm, "model_raw", ("brier", "logloss")))

    f3_cells = {}
    for sport, g in f3_band.groupby("sport", sort=True):
        cells_from_df(g, f"{sport}|F3", "f3", tests, f3_cells, f3_formal_specs)
    cells_from_df(f3_band, "POOL|F3", "f3", tests, f3_cells, f3_formal_specs)
    out["f3_cells"] = f3_cells
    log(f"F3 cells done: {len(f3_cells)}")

    # ---------------- combos ----------------
    log("running F3 combo study")
    rho, rho_meta = estimate_rho_hist(hist)
    log(f"estimated historical residual rho={rho:.4f} meta={rho_meta}")
    out["combo_rho"] = {"rho": rho, **rho_meta}
    run_combo_study(f3_band, rho, tests, out)

    # ---------------- creative PBP WF ----------------
    log("running creative PBP WF tests")
    run_creative_pbp(hist_uni, f3_band, tests, out)

    # ---------------- maker sim ----------------
    log("running maker fill-conditional diagnostic")
    run_maker_sim(tests, out, f3_band)

    # ---------------- multiplicity ----------------
    valid = [t for t in tests if t.get("p_raw") is not None and math.isfinite(float(t["p_raw"]))]
    ps = [float(t["p_raw"]) for t in valid]
    q_bh = bh_adjust(ps) if ps else np.array([])
    q_holm = holm_adjust(ps) if ps else np.array([])
    for t, qb, qh in zip(valid, q_bh, q_holm):
        t["q_bh"] = float(qb)
        t["q_holm"] = float(qh)
        d = t.get("delta")
        ci_d = t.get("ci_date")
        good_dir = True
        if d is not None and t.get("direction") == "-":
            good_dir = d < 0
            if ci_d and ci_d[0] is not None:
                good_dir = good_dir and ci_d[1] < 0
        elif d is not None and t.get("direction") == "+":
            good_dir = d > 0
            if ci_d and ci_d[0] is not None:
                good_dir = good_dir and ci_d[0] > 0
        t["pass_bh"] = bool(qb <= 0.05 and good_dir)
        t["pass_holm"] = bool(qh <= 0.05 and good_dir)
    out["formal_tests"] = tests
    out["multiplicity"] = {
        "n_tests": len(tests), "n_tested": len(valid),
        "n_pass_bh": sum(1 for t in valid if t["pass_bh"]),
        "n_pass_holm": sum(1 for t in valid if t["pass_holm"]),
        "families": sorted(set(t.get("family", "") for t in tests)),
    }

    # ---------------- gates ----------------
    def any_pass(subset):
        return any(t.get("pass_bh") for t in subset)
    f3_score_pass_mid = any_pass([t for t in valid if t.get("family") == "f3_score_brier"
                                  and t.get("extra", {}).get("baseline") == "mkt_raw"])
    f3_score_pass_live = any_pass([t for t in valid if t.get("family") == "f3_score_brier"
                                   and t.get("extra", {}).get("baseline") == "b1_live"])
    f3_roi_pass = any_pass([t for t in valid if t.get("family") == "f3_roi"
                            and t.get("extra", {}).get("dates_ge_15")])
    hist_score_pass = any_pass([t for t in valid if t.get("family") == "hist_score_brier"
                                and t.get("extra", {}).get("baseline") == "mkt_raw"])
    kalshi_mid_avail_f1f2 = False
    gates = {
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "NO_EDGE": True,
        "verdict": "NO EDGE",
        "reasons": [
            "Historical F1/F2 legs carry real-vig close fair only; Kalshi bid/ask mid is absent in F1/F2 (quote_time_log is Dec-2026 only), so the strict dual-baseline (B1_market_close AND Kalshi mid) gate cannot pass on F1/F2.",
            f"Historical F1/F2 calibrated-vs-B1_market_close Brier pass (BH q<=0.05, clustered CI)={hist_score_pass}.",
            f"F3 calibrated-vs-Kalshi-mid Brier pass={f3_score_pass_mid}; vs B1_LIVE_MARKET pass={f3_score_pass_live}; F3 15+ ET-date taker ROI pass={f3_roi_pass}.",
            "Maker simulation is diagnostic only (10 shadow dates < 15) and is not a maker ROI/EDGE claim.",
        ],
        "kalshi_mid_available_f1f2": kalshi_mid_avail_f1f2,
        "hist_score_pass_vs_b1": bool(hist_score_pass),
        "f3_score_pass_vs_kalshi_mid_bh": bool(f3_score_pass_mid),
        "f3_score_pass_vs_b1_live_bh": bool(f3_score_pass_live),
        "f3_roi_pass_bh": bool(f3_roi_pass),
    }
    out["gates"] = gates
    log(f"GATES: {gates['verdict']} | tests={len(tests)} pass_bh={out['multiplicity']['n_pass_bh']}")

    # ---------------- frozen evaluator on primary F3 NBA slice ----------------
    primary_slice = None
    if len(f3_band):
        ps_df = f3_band.copy()
        pcol = "mkt_va" if "mkt_va" in ps_df.columns and ps_df["mkt_va"].notna().any() else "mkt_raw"
        ps_df["p_model_f3"] = pd.to_numeric(ps_df[pcol], errors="coerce")
        ps_df["p_mkt_f3"] = pd.to_numeric(ps_df["mkt_raw"], errors="coerce")
        ps_df["date"] = ps_df["date"].astype(str)
        ps_df["gid"] = ps_df["gid"].astype(str)
        if "ticker" in ps_df.columns:
            primary_slice = ps_df
    fe = run_frozen_evaluator(primary_slice) if primary_slice is not None else {"ran": False}
    out["frozen_evaluator"] = fe
    log(f"frozen evaluator ran={fe.get('ran')} rc={fe.get('frozen_eval_returncode')}")

    # ---------------- write JSON / MD ----------------
    clean = sanitize(out)
    OUT_JSON.write_text(json.dumps(clean, indent=2, allow_nan=False))
    log(f"wrote {OUT_JSON}")
    md = build_markdown(clean)
    OUT_MD.write_text(md)
    log(f"wrote {OUT_MD}")

    # ---------------- MASTER append (5-line summary) ----------------
    if not SMOKE:
        already = False
        try:
            with open(MASTER, "r", errors="ignore") as fh:
                already = "FBQ-657 verified summary" in fh.read()[-200000:]
        except Exception:
            already = False
        if not already:
            summary = build_master_summary(clean)
            with open(MASTER, "a") as fh:
                fh.write("\n" + summary.rstrip() + "\n")
            log("appended MASTER_FINDINGS summary")
        else:
            log("MASTER_FINDINGS summary already present; skipped duplicate append")

    # ---------------- cleanup intermediate caches ----------------
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("done")


def _f(x, d=4):
    if x is None:
        return "n/a"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "n/a"
        return f"{v:.{d}f}"
    except Exception:
        return str(x)


def _pct(x, d=2):
    if x is None:
        return "n/a"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "n/a"
        return f"{100*v:+.{d}f}%"
    except Exception:
        return str(x)


def build_markdown(o):
    g = o.get("gates", {})
    lines = []
    A = lines.append
    A("# FBQ-657 — FBQ-629 Child #2: Venn-Abers Inductive Conformal & Beta/Temperature Tail Calibration in the 80-95c 1c-Fee-Cliff Zone")
    A("")
    A(f"**Verdict: {g.get('verdict')}**")
    A("")
    A("Research-only offline study. Zero live wiring, zero SQLite opened. All bootstrap CIs are B="
      f"{o.get('rules',{}).get('bootstrap_B')} gid- and ET-date-clustered; formal tests have BH and Holm multiplicity correction across all cells. "
      "`translated_main_fair` zero-vig rows are banned from all calibration/ROI/EDGE numbers.")
    A("")
    A("## 1. Coverage & guardrail audit")
    cov = o.get("coverage_audit", {})
    gl = (cov.get("f3_quote_time_log", {}) or {}).get("global", {})
    A(f"- F3 quote_time_log + results.jsonl Dec-2026 real Kalshi bids/asks (spread<=0.05, pregame, valid, ET slate_date): "
      f"**{gl.get('legs'):,} ticker-sides**, {gl.get('tickers'):,} tickers, {gl.get('games'):,} games, **{gl.get('dates')} ET dates** "
      f"({gl.get('date_min')}..{gl.get('date_max')}). Gate >=15 dates & >=23k legs: **{cov.get('f3_quote_time_log',{}).get('gate_15_dates_23k_legs')}**.")
    pn = cov.get("f3_panel", {})
    A(f"- F3 nearest-T-60 panel: {pn.get('rows'):,} rows, band 80-95c rows={pn.get('band_rows'):,}, by sport {pn.get('by_sport')}; "
      f"band NO by sport {pn.get('band_no_by_sport')}. results `scalar`={cov.get('results_counts',{}).get('scalar')} (DNP/scalar excluded).")
    A(f"- banned `translated_main_fair` rows={o.get('rules',{}).get('translated_main_fair_rows_banned'):,} used=0. "
      "Historical real-vig sources: NBA consensus_main; NHL/NFL book_contract; NCAAB book_game_contract. Nov 28-29 excluded; ET slate_date = UTC -> America/New_York.")
    A("")
    A("## 2. Historical F1/F2 folds (real-vig close fair only; Kalshi mid absent)")
    A("| Sport | Fold | n_train | n_fit | n_cal | cal_scope | n_cal_used | gid_overlap | chronological | n_features |")
    A("|---|---|---:|---:|---:|---|---:|---:|---|---:|")
    for sport, sd in o.get("historical_f1f2", {}).items():
        for fold, m in (sd.get("folds", {}) or {}).items():
            A(f"| {sport} | {fold} | {m.get('n_train')} | {m.get('n_fit')} | {m.get('n_cal')} | {m.get('cal_scope')} | "
              f"{m.get('n_cal_used')} | {m.get('gid_overlap')} | {m.get('chronological')} | {len(m.get('features',[]))} |")
    A("")
    A("`Kalshi mid available F1/F2 = false`: the historical legs have real-vig consensus/book fair (B1_market_close) only. "
      "The strict dual-baseline gate (beat BOTH B1_market_close AND Kalshi mid on F1/F2) therefore cannot pass by data construction; "
      "all F1/F2 comparisons below are versus B1_market_close and the uncalibrated featured model.")
    A("")
    A("### F1/F2 band cells: calibration metrics (OOS)")
    A("| Cell | n | dates | hit | mean ask | arm | mean p | brier | logloss | tail ECE | gap |")
    A("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
    for label, c in o.get("historical_cells", {}).items():
        if not isinstance(c, dict) or c.get("status") == "insufficient_n":
            continue
        if not any(x in label for x in ("NO_80_95", "NO_85_90", "ALL_80_95")):
            continue
        for arm in ("mkt_raw", "mkt_platt", "mkt_temp", "mkt_beta", "mkt_iso", "mkt_va",
                    "model_raw", "model_beta", "model_va"):
            a = c.get("arms", {}).get(arm)
            if not a or a.get("status") == "insufficient":
                continue
            A(f"| {label} | {c.get('n')} | {c.get('dates')} | {_pct(c.get('hit'),2)} | {_f(c.get('mean_ask'),4)} | {arm} | "
              f"{_f(a.get('mean_p'),4)} | {_f(a.get('brier'),5)} | {_f(a.get('logloss'),5)} | {_f(a.get('tail_ece'),5)} | {_pct(a.get('calibration_gap'),2)} |")
    A("")
    A("## 3. F3 Dec-2026 real Kalshi ask band cells (all available sports; 20 ET dates pooled)")
    A("### F3 market calibrator scopes")
    A("| Sport | scope | n_cal | note |")
    A("|---|---|---:|---|")
    for sp, m in o.get("f3_market_calibrators", {}).items():
        A(f"| {sp} | {m.get('scope')} | {m.get('n_cal')} | fitted pre-Dec-2026 only |")
    A("")
    A("### F3 band cells: calibration metrics (OOS; Kalshi mid baseline = mkt_raw)")
    A("| Cell | n | dates | hit | mean ask | arm | mean p | brier | logloss | tail ECE | gap |")
    A("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
    for label, c in o.get("f3_cells", {}).items():
        if not isinstance(c, dict) or c.get("status") == "insufficient_n":
            continue
        if not any(x in label for x in ("NO_80_95", "NO_85_90", "NO_90_95", "ALL_80_95")):
            continue
        for arm in ("mkt_raw", "b1_live", "mkt_platt", "mkt_temp", "mkt_beta", "mkt_iso", "mkt_va",
                    "served_raw", "model_raw", "model_beta", "model_va"):
            a = c.get("arms", {}).get(arm)
            if not a or a.get("status") == "insufficient":
                continue
            A(f"| {label} | {c.get('n')} | {c.get('dates')} | {_pct(c.get('hit'),2)} | {_f(c.get('mean_ask'),4)} | {arm} | "
              f"{_f(a.get('mean_p'),4)} | {_f(a.get('brier'),5)} | {_f(a.get('logloss'),5)} | {_f(a.get('tail_ece'),5)} | {_pct(a.get('calibration_gap'),2)} |")
    A("")
    A("## 4. Gated post-fee taker ROI (p_gate > ask + ceil fee; Venn-Abers uses lower bound p0)")
    A("| Cell | gate | n_sel | sel% | dates | hit_sel | mean ask | ROI | date 95% CI | gid 95% CI | p(ROI<=0) |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for label, c in {**o.get("historical_cells", {}), **o.get("f3_cells", {})}.items():
        if not isinstance(c, dict) or c.get("status") == "insufficient_n":
            continue
        if not ("NO_80_95" in label or "NO_85_90" in label):
            continue
        roi = c.get("roi", {}) or {}
        for gname, r in roi.items():
            if not isinstance(r, dict) or r.get("status") == "zero_selected":
                continue
            ci = r.get("roi_date_ci") or [None, None]
            A(f"| {label} | {gname} | {r.get('n_sel')} | {_pct(r.get('sel_rate'),2)} | {r.get('dates_sel')} | "
              f"{_pct(r.get('hit_sel'),2)} | {_f(r.get('mean_ask_sel'),4)} | {_pct(r.get('roi'),2)} | "
              f"[{_pct(ci[0]) if ci and ci[0] is not None else 'n/a'}, {_pct(ci[1]) if ci and ci[1] is not None else 'n/a'}] | "
              f"{r.get('roi_gid_ci')} | {_f(r.get('p_roi'),4)} |")
    A("")
    A("## 5. Venn-Abers vs other calibrators: formal score tests (BH/Holm across all)")
    A("| Test | metric | delta (arm-baseline) | date CI | gid CI | p_raw | q_BH | pass_BH |")
    A("|---|---|---:|---|---|---:|---:|---|")
    keep_fams = ("hist_score_brier", "hist_score_logloss", "hist_score_tail_ece",
                 "f3_score_brier", "f3_score_logloss", "f3_score_tail_ece")
    for t in o.get("formal_tests", []):
        if t.get("family") not in keep_fams:
            continue
        if t.get("extra", {}).get("baseline") not in ("mkt_raw", "b1_live", "model_raw", "served_raw"):
            continue
        # limit table size to primary NO_80_95/NO_85_90 cells
        cell = t.get("extra", {}).get("cell", "")
        if cell not in ("NO_80_95", "NO_85_90"):
            continue
        A(f"| {t.get('id')} | {t.get('metric')} | {_f(t.get('delta'),5)} | {t.get('ci_date')} | {t.get('ci_gid')} | "
          f"{_f(t.get('p_raw'),4)} | {_f(t.get('q_bh'),4)} | {t.get('pass_bh')} |")
    A("")
    A("## 6. F3 combo study (2-leg NO band, disjoint games, H29 RFQ cut 1.0854)")
    cs = (o.get("combo_study", {}) or {}).get("cells", {}).get("NO_80_95")
    if cs:
        A(f"- Historical residual correlation rho used: **{_f(o.get('combo_rho',{}).get('rho'),4)}** "
          f"(pairs={o.get('combo_rho',{}).get('n_pairs')}, fallback={o.get('combo_rho',{}).get('fallback')}).")
        A(f"- Combos={cs.get('n_combos')}, ET dates={cs.get('dates')}, combo hit={_pct(cs.get('hit_rate'),2)}, "
          f"mean H29 cost={_f(cs.get('mean_cost_h29'),4)}.")
        A("| Combo arm | mean p | brier | logloss | brier delta vs mid product (date CI) | logloss delta (date CI) |")
        A("|---|---:|---:|---:|---|---|")
        arms = cs.get("arms", {})
        for arm in ("p_base", "p_ind", "p_alt_ind", "p_gauss", "p_t"):
            a = arms.get(arm, {})
            dbr = a.get("vs_base_brier", {}) or {}
            dll = a.get("vs_base_logloss", {}) or {}
            A(f"| {arm} | {_f(a.get('mean_p'),4)} | {_f(a.get('brier'),5)} | {_f(a.get('logloss'),5)} | "
              f"{_f(dbr.get('delta'),5)} {dbr.get('ci_date')} | {_f(dll.get('delta'),5)} {dll.get('ci_date')} |")
        A(f"- Raw all-combo ROI at H29 cut: {_pct((cs.get('roi_raw_all') or {}).get('roi'),2)} "
          f"(date CI {(cs.get('roi_raw_all') or {}).get('date_ci')}).")
        for arm in ("p_ind", "p_gauss", "p_t"):
            rg = arms.get(arm, {}).get("roi_gated")
            if rg:
                A(f"- Gated {arm} ROI: n_sel={rg.get('n_sel')}, roi={_pct(rg.get('roi'),2)}, date CI {rg.get('date_ci')}, "
                  f"mean break-even cut={_f(rg.get('break_even_cut_mean'),4)}.")
        A("- Empirical 2-leg RFQ cut is not estimable from local real RFQ data (CoS-088: no real 2-leg containment RFQ quotes; "
          "reported H29 1.0854 cut + break-even cut).")
    else:
        A("- Combo study not estimable (insufficient combos).")
    A("")
    A("## 7. Creative causal PBP/DuckDB candidate variables (`t2735u`)")
    pbp_out = o.get("creative_pbp", {})
    wf = pbp_out.get("within_2025_26")
    if wf:
        A(f"- Within-2025-26 NBA chronological WF (cut {wf.get('train_cutoff')}; n_train={wf.get('n_train')}, n_test={wf.get('n_test')}): "
          f"Brier delta PBP+creative vs base model={_f((wf.get('pbp_vs_base_brier') or {}).get('delta'),5)} "
          f"(date CI {(wf.get('pbp_vs_base_brier') or {}).get('ci_date')}, p={(wf.get('pbp_vs_base_brier') or {}).get('p_raw')}); "
          f"logloss delta={_f((wf.get('pbp_vs_base_logloss') or {}).get('delta'),5)} "
          f"(date CI {(wf.get('pbp_vs_base_logloss') or {}).get('ci_date')}).")
    f3p = pbp_out.get("f3_nba_band_no")
    if f3p:
        A(f"- F3 NBA band NO (train 2025-26, n={f3p.get('n')}, dates={f3p.get('dates')}): "
          f"Brier delta PBP+creative vs base={_f((f3p.get('pbp_vs_base_brier') or {}).get('delta'),5)} "
          f"(CI {(f3p.get('pbp_vs_base_brier') or {}).get('ci_date')}, p={(f3p.get('pbp_vs_base_brier') or {}).get('p_raw')}); "
          f"logloss delta={_f((f3p.get('pbp_vs_base_logloss') or {}).get('delta'),5)}.")
    A(f"- Invented causal variables include PBP prior-10 close-minus-garbage share (`pbp_close_minus_garbage`), "
      "`blow_close_z = z2 * pbp_garbage_share_prior10`, pace/3PT/FT/TOV/garbage/OT shares, plus historical DuckDB prior features "
      "(prior_over, blowout_rate, rest/b2b, PMF logit, minrisk_z).")
    A("")
    A("## 8. Maker adverse-selection simulation (diagnostic only; 10 shadow dates < 15)")
    ms = o.get("maker_sim", {})
    A(f"- Cache rows={ms.get('rows')}, dates={ms.get('dates')} ({ms.get('date_min')}..{ms.get('date_max')}); "
      f"diagnostic_only_lt15_dates={ms.get('diagnostic_only_lt15_dates')}.")
    A(f"- Calibrated gate fit: {ms.get('calibrated_gate')}.")
    for cname, cell in (ms.get("cells", {}) or {}).items():
        if not isinstance(cell, dict):
            continue
        parts = [f"n={cell.get('n')}", f"n_dates={cell.get('n_dates')}", f"hit={_f(cell.get('hit'),4)}"]
        for arm in ("L_bid", "L_1c"):
            a = cell.get(arm) or {}
            if a:
                parts.append(f"{arm}: n_fill={a.get('n_fill')}, fill_rate={_f(a.get('fill_rate'),3)}, "
                             f"y_fill={_f(a.get('y_fill'),4)}, adverse_vs_all={_f(a.get('adverse_vs_all'),4)}, "
                             f"roi_fill_ceil={_pct(a.get('roi_fill_ceil'),2)}, ci_date={a.get('roi_fill_ci_date')}, "
                             f"p_pos={_f(a.get('p_roi_fill_pos'),4)}")
        A(f"- {cname}: " + "; ".join(parts))
    A("")
    A("## 9. Multiplicity, gates & verdict")
    mult = o.get("multiplicity", {})
    A(f"- Formal tests: {mult.get('n_tests')} total; pass BH q<=0.05 with direction+CI: {mult.get('n_pass_bh')}; "
      f"pass Holm: {mult.get('n_pass_holm')}.")
    A(f"- Verdict: **{g.get('verdict')}** (EDGE={g.get('EDGE')}, DEPLOYABLE_FIX={g.get('DEPLOYABLE_FIX')}).")
    for r in g.get("reasons", []):
        A(f"  - {r}")
    A("")
    A("## 10. Frozen evaluator / blind recompute")
    fe = o.get("frozen_evaluator", {})
    A(f"- Primary F3 slice: {fe.get('primary_slice')}, n={fe.get('n')}, dates={fe.get('dates')}. "
      f"frozen_evaluator ran={fe.get('ran')} rc={fe.get('frozen_eval_returncode')}; "
      f"blind invoked={fe.get('blind_invoked')} rc={fe.get('blind_returncode')}; "
      f"summary={(fe.get('frozen_eval_summary') or {})}.")
    A("- Intermediate caches and prediction dumps deleted; only compact JSON/MD/script remain.")
    A("")
    A("## Output files")
    A(f"- `research/freebuff_runs/{STEM}.py`")
    A(f"- `research/freebuff_runs/{STEM}.json`")
    A(f"- `research/freebuff_runs/{STEM}.md`")
    return "\n".join(lines) + "\n"


def build_master_summary(o):
    g = o.get("gates", {})
    mult = o.get("multiplicity", {})
    cov = o.get("coverage_audit", {})
    pn = cov.get("f3_panel", {})
    gl = (cov.get("f3_quote_time_log", {}) or {}).get("global", {})
    fe = o.get("frozen_evaluator", {})
    # pick strongest F3 evidence deltas for compact summary
    f3_tests = [t for t in o.get("formal_tests", []) if t.get("family") in
                ("f3_score_brier", "f3_roi") and t.get("extra", {}).get("cell") == "NO_80_95"]
    f3_best = None
    for t in f3_tests:
        if t.get("family") == "f3_score_brier" and t.get("extra", {}).get("baseline") == "mkt_raw":
            if f3_best is None or (t.get("delta") or 9) < (f3_best.get("delta") or 9):
                f3_best = t
    lines = []
    lines.append(f"## FBQ-657 verified summary (2026-12-25)")
    lines.append(f"1. **Verdict:** {g.get('verdict')} (EDGE={g.get('EDGE')}, DEPLOYABLE_FIX={g.get('DEPLOYABLE_FIX')}); "
                 f"Kalshi mid available F1/F2 false so strict F1/F2 dual-baseline gate cannot pass; "
                 f"F3 coverage {gl.get('dates')} ET dates / {gl.get('legs'):,} ticker-sides / band rows={pn.get('band_rows')}; "
                 f"hist F1/F2 calibrated-vs-B1 Brier pass={g.get('hist_score_pass_vs_b1')}, "
                 f"F3 calibrated-vs-Kalshi-mid pass={g.get('f3_score_pass_vs_kalshi_mid_bh')}, "
                 f"F3 15+ ET-date taker ROI pass={g.get('f3_roi_pass_bh')}.")
    lines.append(f"2. **Methods/multiplicity:** Platt, temperature, Beta, isotonic, exact Venn-Abers IVAP p0 gate; "
                 f"B={o.get('rules',{}).get('bootstrap_B')} gid/ET-date clustered; formal tests={mult.get('n_tests')} "
                 f"(BH<=0.05={mult.get('n_pass_bh')}, Holm<=0.05={mult.get('n_pass_holm')}); "
                 f"F3 best band NO cal-vs-mid Brier delta={_f((f3_best or {}).get('delta'),5)} "
                 f"CI={(f3_best or {}).get('ci_date')} p={_f((f3_best or {}).get('p_raw'),4)} q={_f((f3_best or {}).get('q_bh'),4)}.")
    cs = ((o.get("combo_study", {}) or {}).get("cells", {}) or {}).get("NO_80_95", {})
    rho = (o.get("combo_rho", {}) or {}).get("rho")
    lines.append(f"3. **F3 combinations/creative tap:** 2-leg H29 1.0854 combos n={cs.get('n_combos')} dates={cs.get('dates')} "
                 f"rho={_f(rho,4)} raw ROI={_pct((cs.get('roi_raw_all') or {}).get('roi'),2)}; "
                 f"creative PBP WF Brier delta={_f(((o.get('creative_pbp',{}).get('within_2025_26') or {}).get('pbp_vs_base_brier') or {}).get('delta'),5)}; "
                 f"maker sim diagnostic only dates={(o.get('maker_sim',{}) or {}).get('dates')}<15 (no maker ROI claim).")
    lines.append(f"4. **Guardrails:** translated_main_fair used=0 (banned rows={o.get('rules',{}).get('translated_main_fair_rows_banned'):,}); "
                 f"ET slate_date UTC->America/New_York; Nov 28-29/DNP-scalar excluded; real Kalshi asks spread<=0.05 exact ceil fees; "
                 f"zero SQLite opened; zero live wiring/API/bets/secrets; intermediate caches deleted.")
    fe_s = fe.get("frozen_eval_summary") or {}
    lines.append(f"5. **Artifacts/verification:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this append; "
                 f"frozen_evaluator n={fe.get('n')} brier={_f(fe_s.get('brier'),5)} "
                 f"roi_post_fee={_pct(fe_s.get('roi_post_fee'),2)} blind_rc={fe.get('blind_returncode')}.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
