#!/usr/bin/env python3
"""FBQ-562: Kalshi Orderbook Microstructure -- Bid/Ask Depth-Ratio Imbalance &
Quote-Refresh Cadence as a Pre-Tip Fill-Quality Predictor.

Research only.  Strictly read-only SQLite on data/odds_hist.db (URI mode=ro).
Never touches master.db / pm.db / snapshots.db, live scripts, daemons, bets,
APIs, credentials, or git.  Zero live wiring.

What this script does
---------------------
1. Audits full Dec-2026 F3 coverage from quote_time_log + results.jsonl
   (ET slate_date from game_start_utc -> America/New_York; Nov 28-29 excluded;
   real Kalshi bids/asks only; spread <= 0.05; void/scalar/determined/DNP
   excluded; exact Kalshi ceil fees).
2. Builds a historical real-vig F1/F2 panel from fs_parlay_legs.parquet
   (NBA consensus_main + NFL/NHL book_contract; ZERO translated_main_fair)
   and joins causal pre-tip cross-book microstructure proxies from
   data/odds_hist.db (read-only): book depth at the last pre-tip snapshot,
   cross-book no-vig dispersion, overround / vig asymmetry, best-price edge
   asymmetry, quote-refresh cadence (event snapshot counts / span),
   line-movement span, and first-vs-last no-vig drift.  Tests anchored
   logistic models strictly over logit(B1_market_close = real-vig fair) on
   F1 (2023-24 -> 2024-25) and F2 (2023-24..2024-25 -> 2025-26).
3. On F3 (17 ET settled dates Dec-2026, 51,850 entry ticker-sides at nearest
   T-180m), builds causal top-of-book features (side-signed OBI depth ratio,
   quote skew / relative spread, quote refresh cadence, refresh-burst count,
   short mid momentum, volume/OI) and tests with expanding walk-forward OOS
   over 15 ET dates:
   - short-horizon mid drift (next ~30m snapshot and close; 5m structurally
     unobservable at ~30m snapshot cadence -> documented NOT_ESTIMABLE),
   - anchored OOS probability model Brier/log-loss vs Kalshi mid,
   - real-ask taker ROI with exact ceil taker fees,
   - fill-conditional maker simulation (strict future min ask <= L at bid and
     bid+1c; exact ceil maker fee; E[y | ask_crosses_bid_pretip], adverse
     selection) with microstructure feature gates.
4. Guardrail 3: runs maker_fill_simulator.py against fbq404_work/shadow_sim.parquet
   (raw shadow_quotes.db offloaded) plus an entry-snapshot micro-feature join,
   labelled diagnostic because shadow coverage is 10 ET dates (< 15).
5. Runs frozen_evaluator.py and blind_recompute.py on primary F3 OOS
   predictions, deletes temp prediction dumps, writes compact JSON + MD,
   verifies evidence and appends a 5-line summary to MASTER_FINDINGS.md only
   after verifier PASS.

Bootstrap: B=2000 game- and ET-date-clustered; BH + Holm multiplicity across
all formal tests.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sqlite3
import subprocess
import time
import unicodedata
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit as sigmoid

import maker_fill_simulator as MS

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq562_exec_kalshi_orderbook_depth_imbalance_price_impact"
SCRIPT_PATH = HERE / f"{STEM}.py"
JSON_PATH = HERE / f"{STEM}.json"
MD_PATH = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = str(ROOT / "data/odds_hist.db")
PARLAY = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

TMP_PREDS = HERE / "_fbq562_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq562_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq562_tmp_claim.json"

SEED = 562
B_BOOT = 2000
BS_CHUNK = 250
ET = ZoneInfo("America/New_York")
NOV_EXCL_MMDD = ("11-28", "11-29")
SPREAD_MAX = 0.05
MIN_CELL_N = 200
MIN_ROI_N = 100
C_MODEL = 0.05

STUDY = "FBQ-562"
VARIANT = "FBQ562_EXEC_MICRO_PRIMARY_F3_OOS"
FAMILY = "FBQ562_KALSHI_ORDERBOOK_MICRO"

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_CELLS = ["ALL", "BAND_35_70", "NBA_ALL", "NFL_ALL", "NHL_ALL"]
HIST_MODELS = ["MICRO_LOGIT", "MICRO_CREATIVE"]

MICRO_FEATS = [
    "nb_line", "sd_nv", "range_nv", "overround", "vig_asym_side",
    "best_edge_side", "depth_imb", "log_lead", "ev_n_snap", "snap_rate_hr",
    "line_span", "nv_drift_side", "pm_n_snap", "n_line_snaps",
]
SPORT_DUMMIES = ["sport_NFL", "sport_NHL"]
MICRO_MODEL_FEATS = MICRO_FEATS + SPORT_DUMMIES

CREATIVE_CANDIDATES = [
    "c_depth_disp", "c_spread_disp", "c_vig_depth", "c_refresh_disp",
    "c_stale_depth", "c_line_span_disp", "c_steam_refresh", "c_imb_disp",
    "c_depth_vol", "c_disp_pace",
]
MICRO_CREATIVE_FEATS = MICRO_MODEL_FEATS + CREATIVE_CANDIDATES

F3_FEATS = [
    "obi", "log_depth", "depth_ratio_log", "spread_c", "spread_rel",
    "quote_skew_c", "gap_min_log", "cadence_ph", "quote_changed_prev",
    "refresh_burst", "mid_mom_c", "log_volume", "log_oi",
]
DRIFT_ARMS = [
    ("MODEL", F3_FEATS),
    ("OBI", ["obi"]),
    ("REFRESH", ["refresh_burst"]),
    ("SPREAD", ["spread_c"]),
]

MAKER_GATES = ["ALL", "OBI_POS", "OBI_NEG", "REFRESH", "BURST2", "TIGHT1C", "MOM_POS"]
MAKER_ROI_FORMAL = [
    ("ALL", "bid"), ("ALL", "1c"), ("ALL", "raw1c"),
    ("OBI_POS", "bid"), ("OBI_POS", "1c"), ("OBI_NEG", "bid"),
    ("REFRESH", "bid"), ("REFRESH", "1c"), ("TIGHT1C", "bid"),
    ("TIGHT1C", "1c"), ("MOM_POS", "bid"), ("BURST2", "bid"),
]
MAKER_AS_FORMAL = [
    ("OBI_POS", "bid"), ("OBI_POS", "1c"), ("OBI_NEG", "bid"),
    ("REFRESH", "bid"), ("REFRESH", "1c"), ("TIGHT1C", "bid"),
    ("MOM_POS", "bid"), ("BURST2", "bid"),
]
TAKER_ARMS = ["ALL", "MODEL_EDGE", "OBI_POS", "OBI_NEG", "REFRESH", "TIGHT1C"]


def log(msg):
    print(f"[FBQ-562 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ---------------------------------------------------------------------------
# sanitize / IO
# ---------------------------------------------------------------------------
_BAD_STR = re.compile(r"(?<![A-Za-z0-9_])(?:nan|NaN|NAN|-?inf|-?Inf|Infinity)(?![A-Za-z0-9_])")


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
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if isinstance(obj, str):
        return _BAD_STR.sub("[missing]", obj)
    if obj is None:
        return None
    if isinstance(obj, (np.ndarray, pd.Series)):
        return sanitize(obj.tolist())
    return obj


def write_json(path, obj):
    clean = sanitize(obj)
    with open(path, "w") as fh:
        json.dump(clean, fh, indent=2, allow_nan=False)


def _num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except Exception:
        return None


def _n(v):
    try:
        return int(v)
    except Exception:
        return None


def fmt(x, nd=4):
    v = _num(x)
    if v is None:
        return "-"
    return f"{v:.{nd}f}"


def pct(x, nd=2):
    v = _num(x)
    if v is None:
        return "-"
    return f"{100.0 * v:.{nd}f}%"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or _num(ci[0]) is None or _num(ci[1]) is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci, nd=2):
    if not ci or len(ci) < 2 or _num(ci[0]) is None or _num(ci[1]) is None:
        return "-"
    return f"[{100.0 * float(ci[0]):.{nd}f}%, {100.0 * float(ci[1]):.{nd}f}%]"


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------------------
# cluster bootstrap helpers (B=2000, gid + ET date, chunked for memory)
# ---------------------------------------------------------------------------
def _cluster_codes(cl):
    arr = np.asarray(cl)
    if arr.dtype.kind in "iu":
        codes, uniq = pd.factorize(arr, sort=False)
    else:
        codes, uniq = pd.factorize(pd.Series(arr).astype(str), sort=False)
    return codes.astype(int), int(len(uniq))


def _ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def _boot_from_sums(mats, cnts, B, rng):
    """Resample cluster rows of precomputed sufficient statistics.

    mats: (C, K) cluster sum statistics; cnts: (C,) cluster counts.
    Returns draws array (B, K) normalized per draw by resampled counts.
    """
    C = mats.shape[0]
    out = np.empty((B, mats.shape[1]), dtype=float)
    for s in range(0, B, BS_CHUNK):
        b = min(BS_CHUNK, B - s)
        idx = rng.integers(0, C, size=(b, C), dtype=np.int32)
        num = mats[idx].sum(axis=1)
        den = cnts[idx].sum(axis=1)
        out[s:s + b, :] = num / np.maximum(den[:, None], 1e-12)
    return out


def _boot_from_sums_den(mats, cnts, B, rng, cnts_den=None):
    """Variant allowing a separate denominator (for gate vs all AS)."""
    C = mats.shape[0]
    out = np.empty((B, mats.shape[1]), dtype=float)
    for s in range(0, B, BS_CHUNK):
        b = min(BS_CHUNK, B - s)
        idx = rng.integers(0, C, size=(b, C), dtype=np.int32)
        num = mats[idx].sum(axis=1)
        den = (cnts if cnts_den is None else cnts_den)[idx].sum(axis=1)
        out[s:s + b, :] = num / np.maximum(den[:, None], 1e-12)
    return out


def boot_mean(vals, gid, date, seed=0, B=B_BOOT, direction="neg"):
    """Clustered bootstrap for a mean. direction='neg' tests mean<0;
    direction='pos' tests mean>0."""
    vals = np.asarray(vals, float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    out = {"n": int(len(vals)), "mean": float(np.mean(vals)) if len(vals) else None}
    if len(vals) == 0:
        out["ci_gid"] = [None, None]
        out["ci_date"] = [None, None]
        out["p_cons"] = None
        return out
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        sums = np.bincount(codes, weights=vals, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        draws = _boot_from_sums(sums.reshape(C, 1), cnts, B, rng)[:, 0]
        d = draws[np.isfinite(draws)]
        out[f"ci_{tag}"] = _ci95(d)
        if direction == "neg":
            p = float((np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0))
        elif direction == "pos":
            p = float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0))
        else:
            p = None
        out[f"p_{tag}"] = p
        if p is not None:
            ps.append(p)
    out["p_cons"] = float(max(ps)) if ps else None
    return out


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_m - br_k
    d_ll = ll_m - ll_k
    out = {
        "n": int(len(y)), "hit_rate": float(np.mean(y)) if len(y) else None,
        "mean_model": float(np.mean(pm)) if len(y) else None,
        "mean_market": float(np.mean(pk)) if len(y) else None,
        "brier_model": float(np.mean(br_m)) if len(y) else None,
        "brier_market": float(np.mean(br_k)) if len(y) else None,
        "d_brier": float(np.mean(d_br)) if len(y) else None,
        "logloss_model": float(np.mean(ll_m)) if len(y) else None,
        "logloss_market": float(np.mean(ll_k)) if len(y) else None,
        "d_ll": float(np.mean(d_ll)) if len(y) else None,
    }
    if len(y) == 0:
        out["ci_gid"] = {"d_brier": [None, None], "d_ll": [None, None]}
        out["ci_date"] = {"d_brier": [None, None], "d_ll": [None, None]}
        out["p_cons"] = {"d_brier": None, "d_ll": None}
        return out
    ps = {"d_brier": [], "d_ll": []}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        mats = np.vstack([
            np.bincount(codes, weights=d_br, minlength=C),
            np.bincount(codes, weights=d_ll, minlength=C),
        ]).T
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        draws = _boot_from_sums(mats, cnts, B, rng)
        cb, cl_ = draws[:, 0], draws[:, 1]
        db = cb[np.isfinite(cb)]
        dl = cl_[np.isfinite(cl_)]
        out[f"ci_{tag}"] = {"d_brier": _ci95(db), "d_ll": _ci95(dl)}
        pb = float((np.sum(db >= 0.0) + 1.0) / (len(db) + 1.0))
        pl = float((np.sum(dl >= 0.0) + 1.0) / (len(dl) + 1.0))
        out[f"p_{tag}"] = {"d_brier": pb, "d_ll": pl}
        ps["d_brier"].append(pb)
        ps["d_ll"].append(pl)
    out["p_cons"] = {
        "d_brier": float(max(ps["d_brier"])) if ps["d_brier"] else None,
        "d_ll": float(max(ps["d_ll"])) if ps["d_ll"] else None,
    }
    return out


def boot_roi(profit, cost, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    out = {
        "n": int(len(profit)), "cost_sum": float(np.sum(cost)),
        "profit_sum": float(np.sum(profit)),
        "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None,
    }
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        mats = np.vstack([
            np.bincount(codes, weights=profit, minlength=C),
            np.bincount(codes, weights=cost, minlength=C),
        ]).T
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        draws = _boot_from_sums(mats, cnts, B, rng)
        rb = np.where(draws[:, 1] > 1e-12, draws[:, 0] / np.maximum(draws[:, 1], 1e-12), np.nan)
        rd = rb[np.isfinite(rb)]
        out[f"ci_{tag}"] = _ci95(rd)
        p = float((np.sum(rd <= 0.0) + 1.0) / (len(rd) + 1.0)) if len(rd) else None
        out[f"p_le0_{tag}"] = p
        if p is not None:
            ps.append(p)
    out["p_le0_cons"] = float(max(ps)) if ps else None
    return out


def boot_as_delta(df, gate_mask, fill_col, gid_col="gid", date_col="date", seed=0, B=B_BOOT):
    """Clustered bootstrap for Delta_AS = AS_gate - AS_all (AS = E[y|fill]-E[y|all]).

    Positive Delta_AS means the gate reduces fill adverse selection.  Returns
    one-sided p_raw = P(draw <= 0) (conservative over gid/date clusters).
    """
    y = df["hit"].to_numpy(float)
    f = df[fill_col].to_numpy(float)
    g = np.asarray(gate_mask, float)
    n = float(len(y))
    ng = float(g.sum())
    fg = float((f * g).sum())
    as_all = float((y * f).sum() / fg - y.sum() / n) if fg > 0 else None
    as_gate = float((y * f * g).sum() / fg - (y * g).sum() / ng) if fg > 0 and ng > 0 else None
    delta = float(as_gate - as_all) if as_gate is not None and as_all is not None else None
    out = {
        "n": int(n), "n_gate": int(ng), "n_fill_gate": int(fg),
        "as_all": as_all, "as_gate": as_gate, "delta_as": delta,
    }
    ps = []
    for tag, col in [("gid", gid_col), ("date", date_col)]:
        codes, C = _cluster_codes(df[col].to_numpy())
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        # Per-cluster stats: n, ng, y, yg, f, fg, yf, yfg
        mats = np.vstack([
            np.bincount(codes, weights=np.ones(len(y)), minlength=C),
            np.bincount(codes, weights=g, minlength=C),
            np.bincount(codes, weights=y, minlength=C),
            np.bincount(codes, weights=y * g, minlength=C),
            np.bincount(codes, weights=f, minlength=C),
            np.bincount(codes, weights=f * g, minlength=C),
            np.bincount(codes, weights=y * f, minlength=C),
            np.bincount(codes, weights=y * f * g, minlength=C),
        ]).T
        cnts = np.ones(C, dtype=float)
        rng = np.random.default_rng(seed + (61 if tag == "gid" else 67))
        draws = _boot_from_sums(mats, cnts, B, rng)
        with np.errstate(divide="ignore", invalid="ignore"):
            a_all = draws[:, 6] / draws[:, 4] - draws[:, 2] / draws[:, 0]
            a_gate = draws[:, 7] / draws[:, 5] - draws[:, 3] / draws[:, 1]
            db = a_gate - a_all
        db = db[np.isfinite(db)]
        out[f"ci_{tag}"] = _ci95(db)
        p = float((np.sum(db <= 0.0) + 1.0) / (len(db) + 1.0)) if len(db) else None
        out[f"p_{tag}"] = p
        if p is not None:
            ps.append(p)
    out["p_cons"] = float(max(ps)) if ps else None
    return out


class OffsetLogit:
    """L2 logistic regression with a fixed offset (FBQ-550 convention)."""

    def __init__(self, C=C_MODEL):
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
            grad = Xs.T @ (sigmoid(z) - y) + reg * w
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
        return np.clip(sigmoid(offset + Xs @ self.w), 1e-4, 1.0 - 1e-4)


def fit_ridge(X, y, lam=1.0):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    y = np.asarray(y, float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med[None, :])
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (Xi - mu) / sd
    A = Xs.T @ Xs + lam * np.eye(Xs.shape[1])
    b = Xs.T @ y
    try:
        w = np.linalg.solve(A, b)
    except np.linalg.LinAlgError:
        w = np.linalg.lstsq(A, b, rcond=None)[0]
    return {"med": med, "mu": mu, "sd": sd, "w": w}


def predict_ridge(model, X):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    Xi = np.where(np.isfinite(X), X, model["med"][None, :])
    Xs = (Xi - model["mu"]) / model["sd"]
    return Xs @ model["w"]


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


# ---------------------------------------------------------------------------
# results.jsonl + coverage audit
# ---------------------------------------------------------------------------
def load_results_binary():
    out = {}
    counts = {"total_lines": 0, "finalized_yes": 0, "finalized_no": 0,
              "void_scalar": 0, "determined_yes": 0, "determined_no": 0, "other": 0}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            counts["total_lines"] += 1
            st = r.get("status")
            res = r.get("result")
            tk = r.get("ticker")
            if st == "finalized" and res in ("yes", "no"):
                counts["finalized_" + res] += 1
                if tk:
                    out[tk] = res
            elif st == "void" and res == "scalar":
                counts["void_scalar"] += 1
            elif st == "determined" and res in ("yes", "no"):
                counts["determined_" + res] += 1
            else:
                counts["other"] += 1
    counts["settled_binary_tickers"] = len(out)
    counts["excluded_non_binary"] = (counts["void_scalar"] + counts["determined_yes"] +
                                     counts["determined_no"] + counts["other"])
    return out, counts


def audit_quote_coverage(res_map, res_counts):
    con = duckdb.connect()
    con.execute("SET threads=4")
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "result": list(res_map.values())})
    con.register("res", res_df)
    files = sorted(glob.glob(QUOTE_GLOB))
    q_tot = con.sql(f"""
        WITH d AS (
          SELECT ticker, game_key,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
          WHERE game_start_utc IS NOT NULL
        )
        SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
               count(DISTINCT game_key) AS gids, count(DISTINCT sd) AS et_dates,
               min(sd) AS min_date, max(sd) AS max_date
        FROM d
    """).fetchdf().iloc[0].to_dict()
    nov_row = con.sql(f"""
        SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers
        FROM (
          SELECT ticker, CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
          WHERE game_start_utc IS NOT NULL
        ) WHERE sd IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchdf().iloc[0].to_dict()
    q_valid = con.sql(f"""
        WITH q AS (
          SELECT t.ticker, t.side, t.sport, t.game_key AS gid,
                 CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t JOIN res r USING(ticker)
          WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
            AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
            AND (t.ask - t.bid) >= -1e-9 AND (t.ask - t.bid) <= 0.0500001
            AND t.minutes_to_tip > 0 AND t.minutes_to_tip <= 270
            AND t.game_start_utc IS NOT NULL
        )
        SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
               count(DISTINCT ticker || '|' || side) AS ticker_sides,
               count(DISTINCT gid) AS gids, count(DISTINCT sd) AS et_dates,
               min(sd) AS min_date, max(sd) AS max_date,
               sum(CASE WHEN sd IN (DATE '2026-11-28', DATE '2026-11-29') THEN 1 ELSE 0 END) AS nov_rows,
               sum(CASE WHEN sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
                        AND NOT (sd IN (DATE '2026-11-28', DATE '2026-11-29')) THEN 1 ELSE 0 END) AS dec_rows
        FROM q
    """).fetchdf().iloc[0].to_dict()
    q_sport = con.sql(f"""
        WITH q AS (
          SELECT t.ticker, t.side, t.sport, t.game_key AS gid,
                 CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t JOIN res r USING(ticker)
          WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
            AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
            AND (t.ask - t.bid) >= -1e-9 AND (t.ask - t.bid) <= 0.0500001
            AND t.minutes_to_tip > 0 AND t.minutes_to_tip <= 270
            AND t.game_start_utc IS NOT NULL
        )
        SELECT sport, count(DISTINCT ticker || '|' || side) AS ticker_sides,
               count(DISTINCT ticker) AS tickers, count(DISTINCT gid) AS gids,
               count(DISTINCT sd) AS et_dates
        FROM q GROUP BY sport ORDER BY ticker_sides DESC
    """).fetchdf().to_dict("records")
    con.close()
    cov = {
        "quote_files": int(len(files)),
        "quote_total_rows_all": _n(q_tot.get("rows")),
        "quote_total_tickers_all": _n(q_tot.get("tickers")),
        "quote_total_gids_all": _n(q_tot.get("gids")),
        "quote_et_dates_all": _n(q_tot.get("et_dates")),
        "quote_min_date_all": str(q_tot.get("min_date")),
        "quote_max_date_all": str(q_tot.get("max_date")),
        "quote_nov28_29_rows_all": _n(nov_row.get("rows")),
        "quote_nov28_29_tickers_all": _n(nov_row.get("tickers")),
        "settled_valid_rows": _n(q_valid.get("rows")),
        "settled_valid_tickers": _n(q_valid.get("tickers")),
        "settled_valid_ticker_sides": _n(q_valid.get("ticker_sides")),
        "settled_valid_gids": _n(q_valid.get("gids")),
        "settled_et_dates_dec": _n(q_valid.get("et_dates")),
        "settled_min_date": str(q_valid.get("min_date")),
        "settled_max_date": str(q_valid.get("max_date")),
        "settled_nov28_29_rows_excluded": _n(q_valid.get("nov_rows")),
        "settled_valid_sport_mix": q_sport,
        "nov28_29_excluded": 1,
        "translated_main_fair_rows_used": 0,
    }
    cov.update({f"results_{k}": v for k, v in res_counts.items()})
    log(f"coverage: quote_all rows={cov['quote_total_rows_all']}, tickers={cov['quote_total_tickers_all']}, "
        f"ET dates={cov['quote_et_dates_all']}; settled valid ticker-sides={cov['settled_valid_ticker_sides']}, "
        f"ET dates={cov['settled_et_dates_dec']}, snapshots={cov['settled_valid_rows']}")
    return cov


# ---------------------------------------------------------------------------
# DNP exclusion via 2026-27 raw boxes (ET slate_date, never UTC [:10])
# ---------------------------------------------------------------------------
def _parse_nba_boxes():
    rows = {}
    files = sorted(glob.glob(str(ROOT / "data/raw/nba_v2/box/*.json"))) + \
        sorted(glob.glob(str(ROOT / "data/raw/nba_box/*.json")))
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            de = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            de = raw[:10]
        if not de.startswith("2026-12"):
            continue
        for t in d.get("players", []) or []:
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            mi = idx.get("MIN")
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete") or {}
                nm = norm_name(ath.get("displayName", ""))
                if not nm:
                    continue
                dnp = bool(a.get("didNotPlay", False))
                vals = a.get("stats") or []
                mn = 0.0
                if mi is not None and mi < len(vals):
                    try:
                        mn = float(str(vals[mi]).split(":")[0])
                    except Exception:
                        mn = 0.0
                rows[(de, nm)] = int((not dnp) and mn > 0)
    return rows


def _parse_nhl_boxes():
    rows = {}
    for p in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gd = str(d.get("gameDate", ""))[:10]
        if not gd.startswith("2026-12"):
            continue
        pg = d.get("playerByGameStats") or {}
        for sidek in ("awayTeam", "homeTeam"):
            ab = str((d.get(sidek) or {}).get("abbrev", "")).upper()
            stats = pg.get(sidek) or {}
            for pos in ("forwards", "defense", "goalies"):
                for pl in stats.get(pos) or []:
                    nm = str((pl.get("name") or {}).get("default", ""))
                    toi = str(pl.get("toi") or "0:00")
                    parts = nm.replace(".", "").split()
                    if len(parts) < 2:
                        continue
                    fi = parts[0][0].lower()
                    ln = norm_name(" ".join(parts[1:]))
                    rows[(gd, ab, ln, fi)] = int(toi not in ("0:00", "", "0"))
    return rows


def apply_dnp_exclusion(entry):
    audit = {"settled_nonbinary_excluded": None, "nba_box_matched": 0,
             "nba_box_matched_frac": None, "nba_dnp_excluded": 0,
             "nhl_box_matched": 0, "nhl_box_matched_frac": None,
             "nhl_dnp_excluded": 0, "ncaab_player_props": 0,
             "dnp_excluded_total": 0}
    entry = entry.copy()
    keep = np.ones(len(entry), dtype=bool)
    # NBA player props
    nba_rows = _parse_nba_boxes()
    m_nba = entry["sport"].eq("NBA") & entry["player"].notna()
    if m_nba.any():
        nn = entry.loc[m_nba, "player"].map(norm_name)
        dd = entry.loc[m_nba, "date"].astype(str)
        vals = [nba_rows.get((d, n), None) for d, n in zip(dd, nn)]
        matched = np.array([v is not None for v in vals])
        dnp = np.array([v == 0 for v in vals])
        audit["nba_box_matched"] = int(matched.sum())
        audit["nba_box_matched_frac"] = float(matched.mean()) if len(matched) else None
        audit["nba_dnp_excluded"] = int(dnp.sum())
        idx = entry.index[m_nba][dnp]
        keep[entry.index.get_indexer(idx)] = False
    # NCAAB player props (none in settled pending panel; box available for future)
    ncaab_player = entry["sport"].eq("NCAAB") & entry["player"].notna()
    audit["ncaab_player_props"] = int(ncaab_player.sum())
    if ncaab_player.any():
        try:
            pb = pd.read_parquet(ROOT / "data/cbb/player_box_2027.parquet",
                                 columns=["game_date", "athlete_display_name", "did_not_play", "minutes"])
            pb["gd"] = pb["game_date"].astype(str).str[:10]
            pb["nn"] = pb["athlete_display_name"].map(norm_name)
            dmap = {(r.gd, r.nn): r.did_not_play or (r.minutes <= 0)
                    for r in pb.itertuples(index=False)}
            nn = entry.loc[ncaab_player, "player"].map(norm_name)
            dd = entry.loc[ncaab_player, "date"].astype(str)
            vals = [dmap.get((d, n), None) for d, n in zip(dd, nn)]
            dnp = np.array([v is True for v in vals])
            audit["ncaab_dnp_excluded"] = int(dnp.sum())
            idx = entry.index[ncaab_player][dnp]
            keep[entry.index.get_indexer(idx)] = False
        except Exception:
            pass
    # NHL player props
    nhl_rows = _parse_nhl_boxes()
    m_nhl = entry["sport"].eq("NHL") & entry["player"].notna()
    if m_nhl.any():
        def _nhl_key(row):
            nn = norm_name(row["player"])
            parts = nn.split()
            if len(parts) < 2:
                return None
            return (str(row["date"])[:10], str(row["team"]).upper(), " ".join(parts[1:]), parts[0][0])
        keys = entry.loc[m_nhl].apply(_nhl_key, axis=1)
        vals = [nhl_rows.get(k, None) if isinstance(k, tuple) else None for k in keys]
        matched = np.array([v is not None for v in vals])
        dnp = np.array([v == 0 for v in vals])
        audit["nhl_box_matched"] = int(matched.sum())
        audit["nhl_box_matched_frac"] = float(matched.mean()) if len(matched) else None
        audit["nhl_dnp_excluded"] = int(dnp.sum())
        idx = entry.index[m_nhl][dnp]
        keep[entry.index.get_indexer(idx)] = False
    audit["dnp_excluded_total"] = int(audit["nba_dnp_excluded"] + audit.get("ncaab_dnp_excluded", 0) +
                                      audit["nhl_dnp_excluded"])
    entry = entry[keep].reset_index(drop=True)
    return entry, audit


# ---------------------------------------------------------------------------
# F3 quote panel + causal features
# ---------------------------------------------------------------------------
def load_f3_panel(res_map):
    con = duckdb.connect()
    con.execute("SET threads=4")
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "result": list(res_map.values())})
    con.register("res", res_df)
    q = f"""
      WITH q AS (
        SELECT t.ticker, t.side, t.sport, t.series, t.game_key AS gid,
               t.player, t.team, t.line,
               CAST(t.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
               CAST(t.game_start_utc AS TIMESTAMPTZ) AS gs,
               t.minutes_to_tip AS mtt, t.bid, t.ask,
               t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
               t.yes_bid_size, t.yes_ask_size, t.volume, t.open_interest,
               t.model_p, t.injury_status, t.proj_minutes,
               CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= -1e-9 AND (t.ask - t.bid) <= 0.0500001
          AND t.minutes_to_tip > 0 AND t.minutes_to_tip <= 270
          AND t.game_start_utc IS NOT NULL
      ), x AS (
        SELECT q.*,
          min(ask) OVER (PARTITION BY ticker, side ORDER BY ts
                         ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask,
          count(*) OVER (PARTITION BY ticker, side ORDER BY ts
                         ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS n_future,
          lag(ts) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ts,
          lag(bid) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_bid,
          lag(ask) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ask,
          lag(yes_bid_size) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ybs,
          lag(yes_ask_size) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_yas,
          lead(bid) OVER (PARTITION BY ticker, side ORDER BY ts) AS next_bid,
          lead(ask) OVER (PARTITION BY ticker, side ORDER BY ts) AS next_ask,
          last_value(bid) OVER (PARTITION BY ticker, side ORDER BY ts
                                ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_bid,
          last_value(ask) OVER (PARTITION BY ticker, side ORDER BY ts
                                ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_ask
        FROM q
      )
      SELECT x.*, r.result
      FROM x JOIN res r USING(ticker)
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df["prev_ts"] = pd.to_datetime(df["prev_ts"], utc=True)
    df["sd"] = df["sd"].astype(str)
    n_before = len(df)
    df = df[~df["sd"].str.slice(5, 10).isin(list(NOV_EXCL_MMDD))].copy()
    nov_excl_rows = int(n_before - len(df))
    for c in ["mtt", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
              "yes_bid_size", "yes_ask_size", "volume", "open_interest", "model_p",
              "future_min_ask", "prev_bid", "prev_ask", "prev_ybs", "prev_yas",
              "next_bid", "next_ask", "last_bid", "last_ask", "n_future", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)

    is_yes = df["side"].to_numpy() == "yes"
    mid = ((df["bid"] + df["ask"]) / 2.0).to_numpy(float)
    spread = (df["ask"] - df["bid"]).to_numpy(float)
    ybs = df["yes_bid_size"].to_numpy(float)
    yas = df["yes_ask_size"].to_numpy(float)
    own_bid = np.where(is_yes, ybs, yas)
    own_ask = np.where(is_yes, yas, ybs)
    den = own_bid + own_ask
    df["mid_side"] = mid
    df["spread"] = spread
    df["spread_c"] = spread * 100.0
    df["spread_rel"] = spread / np.maximum(mid * (1.0 - mid), 0.01)
    df["quote_skew_c"] = (mid - 0.5) * 100.0
    df["obi"] = np.where(den > 0, (own_bid - own_ask) / np.where(den > 0, den, 1.0), 0.0)
    df["log_depth"] = np.log1p(np.clip(den, 0.0, None))
    df["depth_ratio_log"] = np.log((own_bid + 0.5) / (own_ask + 0.5))
    df["depth_total"] = den
    p_own_bid = np.where(is_yes, df["prev_ybs"].to_numpy(float), df["prev_yas"].to_numpy(float))
    p_own_ask = np.where(is_yes, df["prev_yas"].to_numpy(float), df["prev_ybs"].to_numpy(float))
    prev_den = p_own_bid + p_own_ask
    prev_log_depth = np.log1p(np.clip(prev_den, 0.0, None))
    df["depth_chg"] = df["log_depth"].to_numpy(float) - prev_log_depth
    prev_mid = ((df["prev_bid"] + df["prev_ask"]) / 2.0).to_numpy(float)
    df["mid_mom_c"] = (mid - prev_mid) * 100.0
    gap_min = (df["ts"] - df["prev_ts"]).dt.total_seconds().to_numpy(float) / 60.0
    df["gap_min_prev"] = gap_min
    df["gap_min_log"] = np.log1p(np.clip(gap_min, 0.0, None))
    with np.errstate(divide="ignore", invalid="ignore"):
        cad = np.where(gap_min > 0, 60.0 / gap_min, np.nan)
    df["cadence_ph"] = np.clip(cad, 0.0, 12.0)
    prev_ok = df["prev_bid"].notna().to_numpy()
    qchg = ((df["bid"].to_numpy(float) != df["prev_bid"].to_numpy(float)) |
            (df["ask"].to_numpy(float) != df["prev_ask"].to_numpy(float))) & prev_ok
    df["quote_changed_prev"] = np.where(prev_ok, qchg.astype(float), 0.0)
    gq = df.groupby(["ticker", "side"], sort=False)
    lag1 = gq["quote_changed_prev"].shift(1).fillna(0.0)
    lag2 = gq["quote_changed_prev"].shift(2).fillna(0.0)
    df["refresh_burst"] = df["quote_changed_prev"].fillna(0.0) + lag1 + lag2
    df["n_prior_snaps"] = gq.cumcount()
    df["log_volume"] = np.log1p(np.clip(df["volume"].to_numpy(float), 0.0, None))
    df["log_oi"] = np.log1p(np.clip(df["open_interest"].to_numpy(float), 0.0, None))
    df["next_mid"] = ((df["next_bid"] + df["next_ask"]) / 2.0).to_numpy(float)
    df["close_mid"] = ((df["last_bid"] + df["last_ask"]) / 2.0).to_numpy(float)
    df["drift_next_c"] = (df["next_mid"].to_numpy(float) - mid) * 100.0
    df["drift_close_c"] = (df["close_mid"].to_numpy(float) - mid) * 100.0
    df["hit"] = (df["result"].to_numpy() == df["side"].to_numpy()).astype(int)
    mp = df["model_p"].to_numpy(float)
    df["model_side"] = np.where(is_yes, mp, 1.0 - mp)
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["sd"].astype(str)
    df["side_yes"] = is_yes.astype(int)

    # structural audit
    gaps = df["gap_min_prev"].dropna().to_numpy(float)
    gaps = gaps[gaps > 0]
    gap_stat = {
        "n_gaps": int(len(gaps)),
        "gap_p01_min": float(np.percentile(gaps, 1)) if len(gaps) else None,
        "gap_p10_min": float(np.percentile(gaps, 10)) if len(gaps) else None,
        "gap_median_min": float(np.median(gaps)) if len(gaps) else None,
        "gap_min_min": float(np.min(gaps)) if len(gaps) else None,
        "n_gaps_le_5m": int(np.sum(gaps <= 5.0)),
        "n_gaps_le_10m": int(np.sum(gaps <= 10.0)),
        "last_snapshot_mtt_median": float(df.groupby(["ticker", "side"])["mtt"].min().median()),
    }
    yes_df = df[df["side"] == "yes"]
    spread_sym = np.abs((yes_df["yes_ask"] - yes_df["yes_bid"]) -
                        (yes_df["no_ask"] - yes_df["no_bid"]))
    comp_err = np.abs(yes_df["yes_bid"] + yes_df["no_ask"] - 1.0)
    struct = {
        "panel_rows": int(len(df)),
        "panel_tickers": int(df["ticker"].nunique()),
        "panel_ticker_sides": int(df.groupby(["ticker", "side"]).ngroups),
        "panel_gids": int(df["gid"].nunique()),
        "panel_et_dates": int(df["date"].nunique()),
        "panel_min_date": str(df["date"].min()),
        "panel_max_date": str(df["date"].max()),
        "nov28_29_rows_excluded": int(nov_excl_rows),
        "gap_stats": gap_stat,
        "horizon_5m_status": ("NOT_ESTIMABLE_NO_SNAPSHOTS_WITHIN_10M"
                              if gap_stat["n_gaps_le_10m"] == 0 else "ESTIMABLE"),
        "two_sided_spread_symmetry_mean_abs_diff": float(spread_sym.mean()) if len(spread_sym) else None,
        "two_sided_complement_mean_abs_err": float(comp_err.mean()) if len(comp_err) else None,
    }
    log(f"F3 panel: rows={struct['panel_rows']:,}, tickers={struct['panel_tickers']:,}, "
        f"dates={struct['panel_et_dates']}, gaps<=10m={gap_stat['n_gaps_le_10m']}, "
        f"median_gap={fmt(gap_stat['gap_median_min'], 2)}m, 5m_status={struct['horizon_5m_status']}")

    # Entry selection: nearest T-180m in (135, 270] with a strictly later snapshot
    sub = df[(df["mtt"] > 135.0) & (df["mtt"] <= 270.0) & df["future_min_ask"].notna()].copy()
    sub["dist_to_180"] = (sub["mtt"] - 180.0).abs()
    sub = sub.sort_values(["ticker", "side", "dist_to_180", "ts"])
    entry = sub.drop_duplicates(["ticker", "side"], keep="first").copy()
    entry["L_bid"] = MS.passive_limit(entry["bid"].to_numpy(float), entry["ask"].to_numpy(float), "bid")
    entry["L_1c"] = MS.passive_limit(entry["bid"].to_numpy(float), entry["ask"].to_numpy(float), "bid1c")
    entry["L_1c_raw"] = MS.passive_limit(entry["bid"].to_numpy(float), entry["ask"].to_numpy(float), "bid1c_raw")
    fma = entry["future_min_ask"].to_numpy(float)
    entry["fill_bid"] = (fma <= entry["L_bid"].to_numpy(float) + 1e-9).astype(int)
    entry["fill_1c"] = (fma <= entry["L_1c"].to_numpy(float) + 1e-9).astype(int)
    entry["fill_1c_raw"] = (fma <= entry["L_1c_raw"].to_numpy(float) + 1e-9).astype(int)
    entry["ask_crosses_bid_pretip"] = entry["fill_bid"]
    entry["slate_date"] = entry["date"]
    entry["mtt_entry"] = entry["mtt"]
    log(f"F3 entries: sides={len(entry):,}, tickers={entry['ticker'].nunique():,}, "
        f"dates={entry['date'].nunique()}, games={entry['gid'].nunique()}, "
        f"sports={entry['sport'].value_counts().to_dict()}")
    return df, entry, struct


# ---------------------------------------------------------------------------
# Historical F1/F2 panel: real-vig parlay legs + odds_hist micro-proxies
# ---------------------------------------------------------------------------
def build_historical_panel():
    t0 = time.time()
    pl_all = pd.read_parquet(PARLAY, columns=[
        "sport", "season", "date", "gid", "player_key", "market", "line", "side",
        "fair", "ask", "hit", "price_source", "f_min_sd", "f_pace",
    ])
    src_counts = pl_all.groupby(["sport", "price_source"]).size().reset_index(name="n")
    src_counts = src_counts.to_dict("records")
    translated_rows = int((pl_all["price_source"] == "translated_main_fair").sum())
    ncaab_game_rows = int((pl_all["price_source"] == "book_game_contract").sum())
    pl = pl_all[pl_all["price_source"].isin(["consensus_main", "book_contract"])].copy()
    pl = pl[pl["side"].isin(["YES", "NO"])].copy()

    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    odds = pd.read_sql_query(
        "SELECT sport, event_id, commence_time, snapshot_ts, book, market, player, line, "
        "over_price, under_price FROM prop_lines", con)
    con.close()
    odds["comm"] = pd.to_datetime(odds["commence_time"], utc=True)
    odds["ts"] = pd.to_datetime(odds["snapshot_ts"], utc=True)
    odds = odds[(odds["ts"] < odds["comm"]) & odds["over_price"].notna() &
                odds["under_price"].notna()].copy()

    def am2p(o):
        o = np.asarray(o, float)
        out = np.full(len(o), np.nan)
        neg = o < 0
        pos = o > 0
        out[neg] = -o[neg] / (-o[neg] + 100.0)
        out[pos] = 100.0 / (o[pos] + 100.0)
        return out

    odds["po"] = am2p(odds["over_price"].to_numpy())
    odds["pu"] = am2p(odds["under_price"].to_numpy())
    odds = odds[(odds["po"] > 0) & (odds["pu"] > 0) & odds["po"].notna() & odds["pu"].notna()].copy()
    odds["nv"] = odds["po"] / (odds["po"] + odds["pu"])
    odds["date_et"] = odds["comm"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    pretip_rows = int(len(odds))
    key = ["sport", "event_id", "market", "player", "line"]
    odds["last_ts"] = odds.groupby(key)["ts"].transform("max")
    dfl = odds[odds["ts"] == odds["last_ts"]].copy()
    g = dfl.groupby(key)
    feat = g.agg(
        nb_line=("book", "nunique"), avg_po=("po", "mean"), avg_pu=("pu", "mean"),
        min_po=("po", "min"), min_pu=("pu", "min"), sd_nv=("nv", "std"),
        nv_min=("nv", "min"), nv_max=("nv", "max"), nv_mean=("nv", "mean"),
        last_ts=("ts", "max"), last_comm=("comm", "first"), date_et=("date_et", "first"),
    ).reset_index()
    feat["range_nv"] = feat["nv_max"] - feat["nv_min"]
    feat["sd_nv"] = feat["sd_nv"].fillna(0.0)
    feat["overround"] = feat["avg_po"] + feat["avg_pu"] - 1.0
    feat["vig_asym"] = feat["avg_po"] - feat["avg_pu"]
    feat["best_edge_over"] = feat["avg_po"] - feat["min_po"]
    feat["best_edge_under"] = feat["avg_pu"] - feat["min_pu"]
    feat["lead_min"] = (feat["last_comm"] - feat["last_ts"]).dt.total_seconds() / 60.0

    ev = odds.groupby(["sport", "event_id"]).agg(
        ev_n_snap=("ts", "nunique"), ev_n_books=("book", "nunique"),
        ev_first=("ts", "min"), ev_last=("ts", "max")).reset_index()
    ev["ev_span_hr"] = (ev["ev_last"] - ev["ev_first"]).dt.total_seconds() / 3600.0
    ev["snap_rate_hr"] = ev["ev_n_snap"] / ev["ev_span_hr"].clip(lower=0.5)
    feat = feat.merge(ev, on=["sport", "event_id"], how="left")

    pm = odds.groupby(["sport", "event_id", "market", "player"]).agg(
        line_span=("line", lambda x: float(x.max() - x.min())),
        n_lines=("line", "nunique"),
        pm_n_snap=("ts", "nunique")).reset_index()
    g2 = dfl.groupby(key)["nv"].mean().rename("nv_last").reset_index()
    odds["first_line_ts"] = odds.groupby(key)["ts"].transform("min")
    dff = odds[odds["ts"] == odds["first_line_ts"]].groupby(key)["nv"].mean().rename("nv_first").reset_index()
    lsnap = odds.groupby(key)["ts"].nunique().rename("n_line_snaps").reset_index()
    feat = feat.merge(g2, on=key).merge(dff, on=key)
    feat = feat.merge(pm, on=["sport", "event_id", "market", "player"], how="left")
    feat = feat.merge(lsnap, on=key)
    feat["nv_drift"] = feat["nv_last"] - feat["nv_first"]

    # normalised join key (dedup collisions from accent variants in raw player names)
    feat["pk"] = feat["player"].map(norm_name)
    feat["osport"] = feat["sport"]
    mm = {"pts": "player_points", "reb": "player_rebounds",
          "ast": "player_assists", "tpm": "player_threes"}
    pl["omarket"] = pl["market"].map(lambda m: mm.get(m, m))
    sm = {"NBA": "basketball_nba", "NFL": "americanfootball_nfl", "NHL": "icehockey_nhl"}
    pl["osport"] = pl["sport"].map(sm)
    pl["pk"] = pl["player_key"].map(norm_name)
    feat = feat.sort_values(["last_ts", "nb_line"]).drop_duplicates(
        ["osport", "date_et", "pk", "market", "line"], keep="last").copy()

    m = pl.merge(feat, left_on=["osport", "date", "pk", "omarket", "line"],
                 right_on=["osport", "date_et", "pk", "market", "line"],
                 how="left", suffixes=("", "_oh"))
    # keep 1:1 with real-vig parlay rows
    assert len(m) == len(pl), "historical merge expanded rows"
    match_by_sport = m.groupby("sport")["last_ts"].apply(lambda s: float(s.notna().mean())).to_dict()
    matched_by_sport_season = m[m["last_ts"].notna()].groupby(["sport", "season"]).size().to_dict()

    m["y"] = pd.to_numeric(m["hit"], errors="coerce")
    m["p_B1"] = pd.to_numeric(m["fair"], errors="coerce")
    m = m[m["y"].isin([0, 1]) & m["p_B1"].notna()].copy()
    sign = np.where(m["side"] == "YES", 1.0, -1.0)
    m["vig_asym_side"] = m["vig_asym"] * sign
    m["best_edge_side"] = np.where(m["side"] == "YES", m["best_edge_over"], m["best_edge_under"])
    other_edge = np.where(m["side"] == "YES", m["best_edge_under"], m["best_edge_over"])
    m["depth_imb"] = m["best_edge_side"] - other_edge
    m["nv_drift_side"] = m["nv_drift"] * sign
    m["log_lead"] = np.log1p(np.clip(m["lead_min"].to_numpy(float), 0.0, None))
    m["sport_NFL"] = (m["sport"] == "NFL").astype(float)
    m["sport_NHL"] = (m["sport"] == "NHL").astype(float)

    # creative t2735u candidates (causal interactions + prior PBP/box proxies)
    m["c_depth_disp"] = np.log1p(m["nb_line"]) * m["sd_nv"]
    m["c_spread_disp"] = m["overround"] * m["sd_nv"]
    m["c_vig_depth"] = m["vig_asym_side"] * np.log1p(m["nb_line"])
    m["c_refresh_disp"] = m["snap_rate_hr"] * m["sd_nv"]
    m["c_stale_depth"] = m["log_lead"] * np.log1p(m["nb_line"])
    m["c_line_span_disp"] = m["line_span"] * m["sd_nv"]
    m["c_steam_refresh"] = m["nv_drift_side"] * m["snap_rate_hr"]
    m["c_imb_disp"] = m["depth_imb"] * m["sd_nv"]
    m["c_depth_vol"] = np.log1p(m["nb_line"]) * pd.to_numeric(m["f_min_sd"], errors="coerce")
    m["c_disp_pace"] = m["sd_nv"] * pd.to_numeric(m["f_pace"], errors="coerce")
    for c in MICRO_FEATS + CREATIVE_CANDIDATES:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    m = m.reset_index(drop=True)
    audit = {
        "price_source_counts": src_counts,
        "translated_main_fair_rows_total": translated_rows,
        "translated_main_fair_rows_used": 0,
        "ncaab_game_contract_rows_not_micro_matched": ncaab_game_rows,
        "realvig_rows_used": int(len(m)),
        "rows_by_side": m["side"].value_counts().to_dict(),
        "rows_by_sport": m["sport"].value_counts().to_dict(),
        "rows_by_sport_source": m.groupby(["sport", "price_source"]).size().reset_index(name="n").to_dict("records"),
        "odds_hist_pretip_rows": pretip_rows,
        "odds_hist_feature_rows": int(len(feat)),
        "odds_hist_matched_frac_by_sport": match_by_sport,
        "matched_rows_sport_season": {f"{k[0]}|{k[1]}": int(v) for k, v in matched_by_sport_season.items()},
        "f1_f2_feature_summary": {
            c: {"mean": float(m[c].mean()), "sd": float(m[c].std()),
                "p50": float(m[c].median())}
            for c in MICRO_FEATS + CREATIVE_CANDIDATES
        },
        "nfl_folds_note": "Local real-vig NFL prop market prices cover seasons 2023-24..2025-26 only; "
                          "requested 2020-2022 market-price folds are not locally available. NFL uses "
                          "F1 2023-24 -> 2024-25 and F2 2023-24..2024-25 -> 2025-26 (causal weekly/prior "
                          "features include 2020-2026 player priors where present).",
        "ncaab_f1_f2_note": "odds_hist.db has zero NCAAB snapshot rows; NCAAB book_game_contract "
                            "game lines are excluded from F1/F2 micro-proxy tests and appear only in F3.",
    }
    log(f"historical panel: realvig rows={len(m):,}, matched={match_by_sport}, "
        f"translated_main_fair_used=0, elapsed={time.time()-t0:.1f}s")
    return m, audit


# ---------------------------------------------------------------------------
# Historical F1/F2 tests
# ---------------------------------------------------------------------------
def hist_cell_masks(te):
    return {
        "ALL": np.ones(len(te), dtype=bool),
        "BAND_35_70": te["p_B1"].between(0.35, 0.70).to_numpy(),
        "NBA_ALL": (te["sport"] == "NBA").to_numpy(),
        "NFL_ALL": (te["sport"] == "NFL").to_numpy(),
        "NHL_ALL": (te["sport"] == "NHL").to_numpy(),
    }


def run_hist_folds(hist, formal):
    fold_out = {}
    seed_i = 0
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono = bool(pd.to_datetime(tr["date"]).max() < pd.to_datetime(te["date"]).min())
        preds = {}
        for mname, feats in [("MICRO_LOGIT", MICRO_MODEL_FEATS),
                             ("MICRO_CREATIVE", MICRO_CREATIVE_FEATS)]:
            mdl = OffsetLogit(C=C_MODEL).fit(
                tr[feats].to_numpy(float), tr["y"].to_numpy(float),
                logit(tr["p_B1"].to_numpy(float)))
            preds[mname] = mdl.predict(te[feats].to_numpy(float),
                                       logit(te["p_B1"].to_numpy(float)))
            log(f"hist {fold['name']} {mname}: train={len(tr):,}, test={len(te):,}, "
                f"gid_overlap={overlap}")
        fold_info = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_seasons": fold["train"], "test_season": fold["test"],
            "gid_overlap": int(overlap), "chronology": chrono,
            "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
            "test_dates": [str(te["date"].min()), str(te["date"].max())],
            "cells": {},
        }
        masks = hist_cell_masks(te)
        for cell in HIST_CELLS:
            mask = masks.get(cell)
            if mask is None or int(mask.sum()) < MIN_CELL_N:
                fold_info["cells"][cell] = {"n": int(mask.sum()) if mask is not None else 0,
                                            "insufficient": True}
                continue
            sub = te[mask].copy()
            c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                     "n_dates": int(sub["date"].nunique())}
            for mname in HIST_MODELS:
                p = preds[mname][mask]
                seed_i += 1
                st = boot_two_metrics(sub["y"], p, sub["p_B1"],
                                      sub["gid"], sub["date"],
                                      seed=SEED + 1000 + seed_i, B=B_BOOT)
                c_out[mname] = st
                for metric in ["d_brier", "d_ll"]:
                    formal.append({
                        "id": f"{fold['name']}|{cell}|{mname}|{metric}",
                        "family": "HIST_PROB", "fold": fold["name"], "cell": cell,
                        "model": mname, "metric": metric, "n": int(st["n"]),
                        "delta": st[metric],
                        "ci_gid": st["ci_gid"][metric],
                        "ci_date": st["ci_date"][metric],
                        "p_raw": st["p_cons"][metric],
                    })
            fold_info["cells"][cell] = c_out
        fold_out[fold["name"]] = fold_info
    return fold_out


def run_t2735u(hist, formal):
    out = {}
    seed_i = 0
    for cand in CREATIVE_CANDIDATES:
        out[cand] = {}
        for fold in FOLDS:
            tr = hist[hist["season"].isin(fold["train"])].copy()
            te = hist[hist["season"] == fold["test"]].copy()
            feats = [cand] + SPORT_DUMMIES
            mdl = OffsetLogit(C=C_MODEL).fit(
                tr[feats].to_numpy(float), tr["y"].to_numpy(float),
                logit(tr["p_B1"].to_numpy(float)))
            p = mdl.predict(te[feats].to_numpy(float), logit(te["p_B1"].to_numpy(float)))
            seed_i += 1
            st = boot_two_metrics(te["y"], p, te["p_B1"], te["gid"], te["date"],
                                  seed=SEED + 5000 + seed_i, B=B_BOOT)
            out[cand][fold["name"]] = st
            for metric in ["d_brier", "d_ll"]:
                formal.append({
                    "id": f"T2735U|{fold['name']}|{cand}|{metric}",
                    "family": "T2735U", "fold": fold["name"], "cell": "ALL",
                    "model": cand, "metric": metric, "n": int(st["n"]),
                    "delta": st[metric],
                    "ci_gid": st["ci_gid"][metric],
                    "ci_date": st["ci_date"][metric],
                    "p_raw": st["p_cons"][metric],
                })
    log(f"t2735u candidates tested: {len(CREATIVE_CANDIDATES)}")
    return out


# ---------------------------------------------------------------------------
# F3 Dec-2026 tests: WF probability, drift, taker ROI, maker AS/ROI
# ---------------------------------------------------------------------------
def run_f3(entry, formal):
    entry = entry.copy()
    dates = sorted(entry["date"].unique())
    oos_dates = dates[2:]
    log(f"F3 WF: dates={len(dates)}, initial_train_dates=2, oos_dates={len(oos_dates)} "
        f"({oos_dates[0]}..{oos_dates[-1]})")
    entry["p_model"] = np.nan
    for h in ["next", "close"]:
        for arm, _ in DRIFT_ARMS:
            entry[f"pred_{arm}_{h}"] = np.nan
    fold_overlap = []
    for d in oos_dates:
        train = entry[entry["date"] < d]
        test_idx = entry.index[entry["date"] == d]
        fold_overlap.append(len(set(train["gid"]) & set(entry.loc[test_idx, "gid"])))
        mdl = OffsetLogit(C=C_MODEL).fit(
            train[F3_FEATS].to_numpy(float), train["hit"].to_numpy(float),
            logit(train["mid_side"].to_numpy(float)))
        p = mdl.predict(entry.loc[test_idx, F3_FEATS].to_numpy(float),
                        logit(entry.loc[test_idx, "mid_side"].to_numpy(float)))
        entry.loc[test_idx, "p_model"] = p
        tr = train
        te = entry.loc[test_idx]
        for h, ycol in [("next", "drift_next_c"), ("close", "drift_close_c")]:
            tr_ok = tr[tr[ycol].notna()]
            for arm, feats in DRIFT_ARMS:
                mdl_r = fit_ridge(tr_ok[feats].to_numpy(float), tr_ok[ycol].to_numpy(float), lam=1.0)
                entry.loc[test_idx, f"pred_{arm}_{h}"] = predict_ridge(
                    mdl_r, te[feats].to_numpy(float))
    entry["is_oos"] = entry["p_model"].notna()
    oos = entry[entry["is_oos"]].copy()
    log(f"F3 OOS rows={len(oos):,}, dates={oos['date'].nunique()}, max_gid_overlap={max(fold_overlap) if fold_overlap else 0}")

    out = {
        "wf": {"dates_total": len(dates), "dates_oos": int(oos["date"].nunique()),
               "initial_train_dates": 2, "oos_first_date": str(oos["date"].min()),
               "oos_last_date": str(oos["date"].max()),
               "oos_rows": int(len(oos)), "max_gid_overlap": int(max(fold_overlap) if fold_overlap else 0),
               "chronology": True},
        "prob": {}, "drift": {}, "taker": {}, "maker": {},
        "primary": None,
    }
    # --- probability model
    mid_clip = np.clip(oos["mid_side"].to_numpy(float), 1e-4, 1 - 1e-4)
    oos["p_B1"] = mid_clip
    seed_i = 0
    for cell, mask in [("ALL", np.ones(len(oos), dtype=bool)),
                       ("BAND_35_70", oos["mid_side"].between(0.35, 0.70).to_numpy())]:
        if int(mask.sum()) < MIN_CELL_N:
            out["prob"][cell] = {"n": int(mask.sum()), "insufficient": True}
            continue
        sub = oos[mask]
        seed_i += 1
        st = boot_two_metrics(sub["hit"], sub["p_model"], sub["p_B1"],
                              sub["gid"], sub["date"], seed=SEED + 2000 + seed_i, B=B_BOOT)
        st["n_dates"] = int(sub["date"].nunique())
        st["n_games"] = int(sub["gid"].nunique())
        out["prob"][cell] = st
        for metric in ["d_brier", "d_ll"]:
            formal.append({
                "id": f"F3_PROB|{cell}|MICRO_LOGIT|{metric}",
                "family": "F3_PROB", "fold": "F3", "cell": cell,
                "model": "MICRO_LOGIT", "metric": metric, "n": int(st["n"]),
                "delta": st[metric], "ci_gid": st["ci_gid"][metric],
                "ci_date": st["ci_date"][metric], "p_raw": st["p_cons"][metric],
                "n_dates": st["n_dates"],
            })
    out["prob"]["by_sport"] = []
    for sp, grp in oos.groupby("sport"):
        st = boot_two_metrics(grp["hit"], grp["p_model"], grp["p_B1"],
                              grp["gid"], grp["date"], seed=SEED + 2100 + seed_i, B=B_BOOT)
        out["prob"]["by_sport"].append({
            "sport": sp, "n": int(st["n"]), "n_dates": int(grp["date"].nunique()),
            "d_brier": st["d_brier"], "d_ll": st["d_ll"],
        })

    # --- drift tests
    drift_out = {}
    for h in ["next", "close"]:
        ycol = "drift_next_c" if h == "next" else "drift_close_c"
        for arm, _ in DRIFT_ARMS:
            pcol = f"pred_{arm}_{h}"
            sub = oos[oos[pcol].notna() & oos[ycol].notna()].copy()
            if len(sub) < MIN_CELL_N:
                drift_out[f"{arm}|{h}"] = {"n": int(len(sub)), "insufficient": True}
                continue
            y = sub[ycol].to_numpy(float)
            pr = sub[pcol].to_numpy(float)
            d_mse = pr ** 2 - 2.0 * pr * y
            seed_i += 1
            bm = boot_mean(d_mse, sub["gid"], sub["date"],
                           seed=SEED + 2500 + seed_i, B=B_BOOT, direction="neg")
            nz = np.abs(y) > 1e-12
            if int(nz.sum()) >= MIN_CELL_N:
                corr = ((pr[nz] * y[nz]) > 0).astype(float)
                bd = boot_mean(corr - 0.5, sub["gid"].to_numpy()[nz], sub["date"].to_numpy()[nz],
                               seed=SEED + 2600 + seed_i, B=B_BOOT, direction="pos")
                acc = float(corr.mean())
                acc_n = int(nz.sum())
            else:
                bd = {"n": 0, "mean": None, "ci_gid": [None, None],
                      "ci_date": [None, None], "p_cons": None}
                acc = None
                acc_n = int(nz.sum())
            rec = {
                "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                "n_games": int(sub["gid"].nunique()),
                "mean_drift_c": float(np.mean(y)),
                "mse_model": float(np.mean((pr - y) ** 2)),
                "mse_zero": float(np.mean(y ** 2)),
                "d_mse": bm["mean"], "ci_gid_d_mse": bm["ci_gid"],
                "ci_date_d_mse": bm["ci_date"], "p_d_mse": bm["p_cons"],
                "dir_acc": acc, "dir_acc_n": acc_n,
                "dir_acc_delta": bd["mean"], "ci_gid_dir_acc": bd["ci_gid"],
                "ci_date_dir_acc": bd["ci_date"], "p_dir_acc": bd["p_cons"],
                "corr": float(np.corrcoef(pr, y)[0, 1]) if len(y) > 2 and np.std(pr) > 0 else None,
            }
            drift_out[f"{arm}|{h}"] = rec
            formal.append({
                "id": f"F3_DRIFT|{arm}|{h}|d_mse", "family": "DRIFT", "fold": "F3",
                "cell": "ALL", "model": arm, "metric": "d_mse", "n": int(bm["n"]),
                "delta": bm["mean"], "ci_gid": bm["ci_gid"], "ci_date": bm["ci_date"],
                "p_raw": bm["p_cons"], "n_dates": rec["n_dates"],
            })
            if acc is not None:
                formal.append({
                    "id": f"F3_DRIFT|{arm}|{h}|dir_acc", "family": "DRIFT", "fold": "F3",
                    "cell": "ALL", "model": arm, "metric": "dir_acc", "n": acc_n,
                    "delta": bd["mean"], "ci_gid": bd["ci_gid"], "ci_date": bd["ci_date"],
                    "p_raw": bd["p_cons"], "n_dates": rec["n_dates"],
                })
    out["drift"] = drift_out

    # --- taker ROI on real Kalshi asks (exact ceil taker fee)
    fee_t = MS.taker_fee_ceil(oos["ask"].to_numpy(float))
    oos["cost_taker"] = oos["ask"].to_numpy(float) + fee_t
    oos["profit_taker"] = oos["hit"].to_numpy(float) - oos["cost_taker"].to_numpy(float)
    taker_masks = {
        "ALL": np.ones(len(oos), dtype=bool),
        "MODEL_EDGE": (oos["p_model"].to_numpy(float) > oos["cost_taker"].to_numpy(float)),
        "OBI_POS": (oos["obi"].to_numpy(float) > 0),
        "OBI_NEG": (oos["obi"].to_numpy(float) < 0),
        "REFRESH": (oos["quote_changed_prev"].to_numpy(float) >= 0.5),
        "TIGHT1C": (oos["spread"].to_numpy(float) <= 0.0110001),
    }
    for arm in TAKER_ARMS:
        mask = taker_masks[arm]
        n = int(mask.sum())
        if n < MIN_ROI_N:
            out["taker"][arm] = {"n": n, "insufficient": True}
            continue
        sub = oos[mask]
        seed_i += 1
        roi = boot_roi(sub["profit_taker"].to_numpy(float), sub["cost_taker"].to_numpy(float),
                       sub["gid"], sub["date"], seed=SEED + 4000 + seed_i, B=B_BOOT)
        rec = {
            "n": int(n), "n_dates": int(sub["date"].nunique()),
            "n_games": int(sub["gid"].nunique()),
            "hit_rate": float(sub["hit"].mean()), "mean_ask": float(sub["ask"].mean()),
            "mean_fee": float(np.mean(fee_t[mask])), "roi": roi["roi"],
            "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
            "p_le0_cons": roi["p_le0_cons"],
            "mean_p_model": float(sub["p_model"].mean()),
            "mean_ask_edge": float((sub["p_model"] - sub["ask"]).mean()),
        }
        out["taker"][arm] = rec
        formal.append({
            "id": f"F3_TAKER|{arm}|roi", "family": "TAKER", "fold": "F3",
            "cell": arm, "model": "TAKER", "metric": "roi", "n": int(n),
            "delta": roi["roi"], "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
            "p_raw": roi["p_le0_cons"], "n_dates": rec["n_dates"],
        })
    out["taker"]["by_sport_ALL"] = []
    for sp, grp in oos.groupby("sport"):
        if len(grp) < MIN_ROI_N:
            continue
        roi = boot_roi(grp["profit_taker"], grp["cost_taker"], grp["gid"], grp["date"],
                       seed=SEED + 4200 + seed_i, B=B_BOOT)
        out["taker"]["by_sport_ALL"].append({
            "sport": sp, "n": int(len(grp)), "n_dates": int(grp["date"].nunique()),
            "roi": roi["roi"], "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
        })

    # --- maker fill-conditional simulation on F3 quote panel (all 17 dates)
    mdf = entry.copy()
    mdf["slate_date"] = mdf["date"].astype(str)
    mdf["gid"] = mdf["gid"].astype(str)
    mdf["model_p"] = mdf["model_side"]
    mdf["hit"] = mdf["hit"].astype(float)
    gates = {
        "ALL": np.ones(len(mdf), dtype=bool),
        "OBI_POS": (mdf["obi"].to_numpy(float) > 0),
        "OBI_NEG": (mdf["obi"].to_numpy(float) < 0),
        "REFRESH": (mdf["quote_changed_prev"].to_numpy(float) >= 0.5),
        "BURST2": (mdf["refresh_burst"].to_numpy(float) >= 2),
        "TIGHT1C": (mdf["spread"].to_numpy(float) <= 0.0110001),
        "MOM_POS": (mdf["mid_mom_c"].fillna(0.0).to_numpy(float) > 0),
    }
    variants = [("bid", "L_bid", "fill_bid"), ("1c", "L_1c", "fill_1c"),
                ("raw1c", "L_1c_raw", "fill_1c_raw")]
    maker_cells = {}
    cell_index = {}
    for gname in MAKER_GATES:
        mask = gates[gname]
        ng = int(mask.sum())
        if ng < MIN_ROI_N:
            maker_cells[gname] = {"n": ng, "insufficient": True}
            continue
        sub = mdf[mask].copy()
        c_out = {"n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                 "n_games": int(sub["gid"].nunique()), "variants": {}}
        for tag, lim, fill in variants:
            if int(sub[fill].sum()) < 1:
                c_out["variants"][tag] = {"insufficient": True}
                continue
            seed_i += 1
            st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 3000 + seed_i,
                               include_date=True)
            if st is None:
                c_out["variants"][tag] = {"insufficient": True}
                continue
            pt = st["point"]
            co = {
                "point": {k: pt.get(k) for k in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "y_unfilled",
                    "adverse_vs_all", "adverse_vs_unfilled", "mean_ask",
                    "realized_minus_ask", "tail_bust_rate", "roi_fill_ceil",
                    "roi_fill_ceil_07", "roi_fill_exact", "roi_fill_fee0",
                    "roi_uncond_ceil", "close_price", "edge_cents_fill",
                    "n_games", "n_dates"]},
                "ci_gid": {k: st.get("ci_gid", {}).get(k) for k in
                           ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "ci_date": {k: st.get("ci_date", {}).get(k) for k in
                            ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "p_roi_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_roi_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            c_out["variants"][tag] = co
            cell_index[(gname, tag)] = (st, co, sub, fill)
        maker_cells[gname] = c_out
    out["maker"]["cells"] = maker_cells
    for gname, tag in MAKER_ROI_FORMAL:
        key = (gname, tag)
        if key not in cell_index:
            continue
        st, co, sub, fill = cell_index[key]
        pt = st["point"]
        pvals = [x for x in [co["p_roi_gid"], co["p_roi_date"]] if x is not None]
        formal.append({
            "id": f"F3_MAKER|{gname}|{tag}|roi_fill", "family": "MAKER", "fold": "F3",
            "cell": gname, "model": "MAKER_" + tag, "metric": "roi_fill",
            "n": int(pt.get("n_fill", 0)), "delta": pt.get("roi_fill_ceil"),
            "ci_gid": co["ci_gid"].get("roi_fill_ceil"),
            "ci_date": co["ci_date"].get("roi_fill_ceil"),
            "p_raw": float(max(pvals)) if pvals else None,
            "n_dates": int(pt.get("n_dates", 0)),
        })
    # Delta_AS gate tests (gate AS minus all-entries AS; positive = toxicity reduction)
    as_tests = {}
    for gname, tag in MAKER_AS_FORMAL:
        lim, fill = ("L_bid", "fill_bid") if tag == "bid" else ("L_1c", "fill_1c")
        mask = gates[gname]
        if int((mask & (mdf[fill].to_numpy(bool))).sum()) < MIN_ROI_N:
            continue
        seed_i += 1
        ad = boot_as_delta(mdf, mask, fill, "gid", "date",
                           seed=SEED + 3500 + seed_i, B=B_BOOT)
        ad["n_dates"] = int(mdf.loc[mask, "date"].nunique())
        ad["gate"] = gname
        ad["tag"] = tag
        as_tests[f"{gname}|{tag}"] = ad
        formal.append({
            "id": f"F3_MAKER|{gname}|{tag}|delta_as", "family": "MAKER", "fold": "F3",
            "cell": gname, "model": "MAKER_" + tag, "metric": "delta_as",
            "n": int(ad["n_fill_gate"]), "delta": ad["delta_as"],
            "ci_gid": ad["ci_gid"], "ci_date": ad["ci_date"],
            "p_raw": ad["p_cons"], "n_dates": int(ad["n_dates"]),
        })
    out["maker"]["as_delta"] = as_tests
    out["maker"]["by_sport_ALL_bid"] = []
    for sp, grp in mdf.groupby("sport"):
        if len(grp) < MIN_ROI_N or int(grp["fill_bid"].sum()) < 1:
            continue
        st = MS.cell_stats(grp, "L_bid", "fill_bid", B=B_BOOT,
                           seed=SEED + 3900 + seed_i, include_date=False)
        if st is None:
            continue
        pt = st["point"]
        out["maker"]["by_sport_ALL_bid"].append({
            "sport": sp, "n": int(len(grp)), "n_fill": int(pt.get("n_fill", 0)),
            "n_dates": int(pt.get("n_dates", 0)), "fill_rate": pt.get("fill_rate"),
            "y_fill": pt.get("y_fill"), "adverse_vs_all": pt.get("adverse_vs_all"),
            "roi_fill_ceil": pt.get("roi_fill_ceil"),
            "ci_gid_roi": st.get("ci_gid", {}).get("roi_fill_ceil"),
        })

    # primary OOS prediction rows for frozen evaluator
    prim = oos[["date", "gid", "hit", "p_B1", "p_model", "midt_side" if False else "mid_side"]].copy()
    out["primary"] = prim
    # structural notes
    out["horizon_5m_note"] = ("Structurally NOT_ESTIMABLE: quote_time_log snapshots are ~30m apart; "
                              "zero inter-snapshot gaps <= 10m; next-snapshot (~30m) and close are tested.")
    log(f"F3 tests done: prob_ALL={fmt(out['prob'].get('ALL', {}).get('d_brier'))}, "
        f"taker_ALL_roi={pct(out['taker'].get('ALL', {}).get('roi'))}, "
        f"maker_ALL_bid_AS={fmt((out['maker']['cells'].get('ALL', {}).get('variants', {}).get('bid', {}).get('point') or {}).get('adverse_vs_all'))}")
    return out


# ---------------------------------------------------------------------------
# Guardrail 3: maker_fill_simulator.py on shadow_sim.parquet (+ micro join)
# ---------------------------------------------------------------------------
def run_shadow_guardrail(formal):
    out = {"shadow_cache_rows": 0, "matched_quote_rows": 0, "matched_frac": None,
           "shadow_dates": 0, "shadow_date_list": [], "cells": {}, "micro_joined": False,
           "micro_features_joined": 0, "formal": []}
    try:
        sh = MS.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = f"shadow load failed: {e}"
        return out
    out["shadow_cache_rows"] = int(len(sh))
    out["shadow_dates"] = int(sh["slate_date"].nunique())
    out["shadow_date_list"] = sorted(sh["slate_date"].unique().tolist())
    sh["gid"] = sh["gid"].astype(str)
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["date"] = sh["slate_date"]
    sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).astype(float)
    # join micro snapshot features at exact entry_ts (entry_ts matches snapshot epoch)
    try:
        cols = [c for c in ["ticker", "side", "series", "sport", "entry_ts", "slate_date",
                            "gid", "hit", "bid", "ask", "spread", "model_p", "minutes_to_tip"]
                if c in sh.columns]
        shk = sh[cols].copy()
        shk["entry_ts"] = pd.to_numeric(shk["entry_ts"], errors="coerce").astype("Int64")
        con = duckdb.connect()
        con.execute("SET threads=4")
        con.register("shk", shk[["ticker", "side", "entry_ts"]].dropna())
        q = f"""
          SELECT t.ticker, t.side,
                 CAST(epoch(CAST(t.snapshot_ts_utc AS TIMESTAMPTZ)) AS BIGINT) AS ep,
                 t.yes_bid_size, t.yes_ask_size, t.bid AS q_bid, t.ask AS q_ask
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
          JOIN shk k ON t.ticker = k.ticker AND t.side = k.side
            AND CAST(epoch(CAST(t.snapshot_ts_utc AS TIMESTAMPTZ)) AS BIGINT) = CAST(k.entry_ts AS BIGINT)
        """
        mq = con.execute(q).fetchdf()
        con.close()
        mq = mq.drop_duplicates(["ticker", "side", "ep"], keep="first")
        shk["ep"] = pd.to_numeric(shk["entry_ts"], errors="coerce")
        sh2 = shk.merge(mq, left_on=["ticker", "side", "ep"],
                        right_on=["ticker", "side", "ep"], how="left")
        # merge back into sh
        keep_cols = ["ticker", "side", "ep", "yes_bid_size", "yes_ask_size"]
        sh_m = sh.merge(sh2[keep_cols].drop_duplicates(["ticker", "side", "ep"]),
                        left_on=["ticker", "side", "entry_ts"],
                        right_on=["ticker", "side", "ep"], how="left")
        sh_m = sh_m.drop_duplicates(["ticker", "side"]).reset_index(drop=True)
        matched = sh_m["yes_bid_size"].notna().to_numpy()
        out["matched_quote_rows"] = int(matched.sum())
        out["matched_frac"] = float(matched.mean()) if len(sh_m) else None
        if int(matched.sum()) > 0:
            is_yes = sh_m["side"].to_numpy() == "yes"
            ybs = pd.to_numeric(sh_m["yes_bid_size"], errors="coerce").to_numpy(float)
            yas = pd.to_numeric(sh_m["yes_ask_size"], errors="coerce").to_numpy(float)
            own_bid = np.where(is_yes, ybs, yas)
            own_ask = np.where(is_yes, yas, ybs)
            den = own_bid + own_ask
            sh_m["obi"] = np.where(den > 0, (own_bid - own_ask) / np.where(den > 0, den, 1.0), np.nan)
            sh_m["spread"] = pd.to_numeric(sh_m["spread"], errors="coerce")
            out["micro_joined"] = True
            out["micro_features_joined"] = int(matched.sum())
            # gate cells run below with sh_m
            sh_use = sh_m
        else:
            sh_use = sh
    except Exception as e:
        out["micro_join_error"] = str(e)[:300]
        sh_use = sh
    # standard simulator cells
    subsets = [("ALL", np.ones(len(sh_use), dtype=bool))]
    ask = pd.to_numeric(sh_use["ask"], errors="coerce").to_numpy(float)
    spread = pd.to_numeric(sh_use["spread"], errors="coerce").to_numpy(float)
    for bname, lo, hi in MS.ASK_BANDS:
        subsets.append((f"ASK_{bname}", (ask >= lo) & (ask < hi)))
    subsets.append(("ALL35-95", (ask >= 0.35) & (ask < 0.95)))
    subsets.append(("SPREAD_1c", spread <= 0.0110001))
    if out["micro_joined"]:
        obi = sh_use["obi"].to_numpy(float)
        subsets.append(("OBI_POS", obi > 0))
        subsets.append(("OBI_NEG", obi < 0))
    seed_i = 0
    for name, mask in subsets:
        if int(mask.sum()) < 20:
            continue
        sub = sh_use[mask].copy()
        if "hit" not in sub.columns or len(sub) == 0:
            continue
        c_out = {"n": int(len(sub)), "n_dates": int(sub["slate_date"].nunique()),
                 "variants": {}}
        for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c"),
                               ("bid1c_raw", "L_1c_raw", "fill_1c_raw")]:
            if int(sub[fill].sum()) < 1:
                continue
            seed_i += 1
            st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 6000 + seed_i,
                               include_date=True)
            if st is None:
                continue
            pt = st["point"]
            c_out["variants"][tag] = {
                "point": {k: pt.get(k) for k in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all",
                    "roi_fill_ceil", "roi_fill_ceil_07", "roi_fill_fee0",
                    "realized_minus_ask", "close_price", "n_games", "n_dates"]},
                "ci_gid": {k: st.get("ci_gid", {}).get(k) for k in
                           ["roi_fill_ceil", "adverse_vs_all", "fill_rate"]},
                "ci_date": {k: st.get("ci_date", {}).get(k) for k in
                            ["roi_fill_ceil", "adverse_vs_all", "fill_rate"]},
                "p_roi_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_roi_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
        out["cells"][name] = c_out
    # formal diagnostic tests on shadow simulator (10 dates < 15 gate)
    for name in ["ALL", "OBI_POS"]:
        if name not in out["cells"]:
            continue
        for tag in ["bid", "bid1c"]:
            v = out["cells"][name]["variants"].get(tag)
            if not v:
                continue
            pt = v["point"]
            pvals = [x for x in [v["p_roi_gid"], v["p_roi_date"]] if x is not None]
            out["formal"].append({
                "id": f"SHADOW_MAKER|{name}|{tag}|roi_fill", "family": "SHADOW_MAKER",
                "fold": "F3_shadow", "cell": name, "model": "SHADOW_" + tag,
                "metric": "roi_fill", "n": int(pt.get("n_fill", 0)),
                "delta": pt.get("roi_fill_ceil"),
                "ci_gid": v["ci_gid"].get("roi_fill_ceil"),
                "ci_date": v["ci_date"].get("roi_fill_ceil"),
                "p_raw": float(max(pvals)) if pvals else None,
                "n_dates": int(pt.get("n_dates", 0)),
            })
    if out["micro_joined"] and "ALL" in out["cells"] and "OBI_POS" in out["cells"]:
        for tag, fill in [("bid", "fill_bid"), ("bid1c", "fill_1c")]:
            if int(sh_use[fill].sum()) < 1:
                continue
            seed_i += 1
            gate = (sh_use["obi"].to_numpy(float) > 0)
            ad = boot_as_delta(sh_use, gate, fill, "gid", "slate_date",
                               seed=SEED + 6500 + seed_i, B=B_BOOT)
            ad["n_dates"] = int(sh_use.loc[gate, "slate_date"].nunique())
            out.setdefault("as_delta", {})[f"OBI_POS|{tag}"] = ad
            out["formal"].append({
                "id": f"SHADOW_MAKER|OBI_POS|{tag}|delta_as", "family": "SHADOW_MAKER",
                "fold": "F3_shadow", "cell": "OBI_POS", "model": "SHADOW_" + tag,
                "metric": "delta_as", "n": int(ad["n_fill_gate"]),
                "delta": ad["delta_as"], "ci_gid": ad["ci_gid"],
                "ci_date": ad["ci_date"], "p_raw": ad["p_cons"],
                "n_dates": int(ad["n_dates"]),
            })
    out["diagnostic_note"] = ("shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); "
                              "all shadow cells are diagnostic only and satisfy Guardrail-3 simulator execution.")
    log(f"shadow guardrail: rows={out['shadow_cache_rows']}, dates={out['shadow_dates']}, "
        f"micro_joined={out['micro_features_joined']}, cells={len(out['cells'])}")
    return out


# ---------------------------------------------------------------------------
# formal multiplicity + gates
# ---------------------------------------------------------------------------
def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = MS.bh_adjust(pvals)
    qh = MS.holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
    return formal


def compute_gates(cov, hist_out, t2735_out, f3_out, shadow, thr):
    all_formal = thr["all_formal"]
    by_id = {r["id"]: r for r in all_formal}
    cov_gate = bool(
        (cov.get("quote_et_dates_all") or 0) >= 22 and
        (cov.get("settled_et_dates_dec") or 0) >= 15 and
        (cov.get("settled_valid_ticker_sides") or 0) >= 23000 and
        (f3_out["wf"].get("dates_oos") or 0) >= 15
    )

    def prob_pass(fold, cell, metric, model):
        r = by_id.get(f"{fold}|{cell}|{model}|{metric}")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] < 0 and
                    ci_g[1] is not None and ci_g[1] < 0 and
                    ci_d[1] is not None and ci_d[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                    (r.get("n") or 0) >= MIN_CELL_N)

    def f3_roi_pass():
        for r in all_formal:
            if r["family"] not in ("TAKER", "MAKER"):
                continue
            if r["metric"] not in ("roi", "roi_fill"):
                continue
            ci_g = r.get("ci_gid") or [None, None]
            ci_d = r.get("ci_date") or [None, None]
            if (r.get("n_dates", 0) >= 15 and (r.get("n") or 0) >= MIN_ROI_N and
                    r.get("delta") is not None and r["delta"] > 0 and
                    ci_g[0] is not None and ci_g[0] > 0 and
                    ci_d[0] is not None and ci_d[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                return True, r["id"]
        return False, None

    def maker_as_pass():
        for r in all_formal:
            if r["family"] != "MAKER" or r["metric"] != "delta_as":
                continue
            ci_g = r.get("ci_gid") or [None, None]
            ci_d = r.get("ci_date") or [None, None]
            if (r.get("n_dates", 0) >= 15 and (r.get("n") or 0) >= MIN_ROI_N and
                    r.get("delta") is not None and r["delta"] > 0 and
                    ci_g[0] is not None and ci_g[0] > 0 and
                    ci_d[0] is not None and ci_d[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                return True, r["id"]
        return False, None

    deploy_cells, edge_cells, cell_detail = [], [], {}
    for model in HIST_MODELS:
        for cell in HIST_CELLS:
            ok_f1_b = prob_pass("F1", cell, "d_brier", model)
            ok_f1_l = prob_pass("F1", cell, "d_ll", model)
            ok_f2_b = prob_pass("F2", cell, "d_brier", model)
            ok_f2_l = prob_pass("F2", cell, "d_ll", model)
            ok_prob = ok_f1_b and ok_f1_l and ok_f2_b and ok_f2_l
            key = f"{model}|{cell}"
            cell_detail[key] = {
                "F1_d_brier": ok_f1_b, "F1_d_ll": ok_f1_l,
                "F2_d_brier": ok_f2_b, "F2_d_ll": ok_f2_l,
                "prob_pass": ok_prob,
            }
            if ok_prob:
                deploy_cells.append(key)
                edge_cells.append(key)
    f3_roi_ok, f3_roi_id = f3_roi_pass()
    as_ok, as_id = maker_as_pass()
    hist_pass = len(deploy_cells) > 0
    deployable_fix = bool(hist_pass or as_ok)
    EDGE = bool(hist_pass and f3_roi_ok and cov_gate)
    t2735_rank = []
    for cand in CREATIVE_CANDIDATES:
        ok = True
        ds = []
        for fold in ["F1", "F2"]:
            for metric in ["d_brier", "d_ll"]:
                r = by_id.get(f"T2735U|{fold}|{cand}|{metric}")
                if r is None:
                    ok = False
                    continue
                ci_g = r.get("ci_gid") or [None, None]
                ci_d = r.get("ci_date") or [None, None]
                if not (r.get("delta") is not None and r["delta"] < 0 and
                        ci_g[1] is not None and ci_g[1] < 0 and
                        ci_d[1] is not None and ci_d[1] < 0 and
                        r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                    ok = False
                if metric == "d_brier" and r.get("delta") is not None:
                    ds.append(r["delta"])
        t2735_rank.append({
            "candidate": cand, "pass_both_folds_all_metrics": bool(ok),
            "mean_d_brier": float(np.mean(ds)) if ds else None,
        })
    t2735_rank.sort(key=lambda x: (x["mean_d_brier"] if x["mean_d_brier"] is not None else 9e9))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    return {
        "coverage_gate": cov_gate,
        "EDGE": EDGE, "DEPLOYABLE_FIX": deployable_fix, "verdict": verdict,
        "hist_prob_pass": bool(hist_pass),
        "deploy_cells": deploy_cells, "edge_cells": edge_cells,
        "cell_detail": cell_detail,
        "f3_roi_pass": bool(f3_roi_ok), "f3_roi_test_id": f3_roi_id,
        "maker_as_reduction_pass": bool(as_ok), "maker_as_test_id": as_id,
        "t2735_rank": t2735_rank,
        "n_formal_tests": int(len(all_formal)),
        "bh_le_005": int(sum(1 for r in all_formal if (r.get("q_bh") or 1.0) <= 0.05)),
        "holm_le_005": int(sum(1 for r in all_formal if (r.get("q_holm") or 1.0) <= 0.05)),
    }


# ---------------------------------------------------------------------------
# frozen evaluator + blind recompute (temp prediction dumps deleted)
# ---------------------------------------------------------------------------
def run_frozen_eval(primary_rows):
    fsum = {"preds_rows": 0, "variant": None, "deleted_temp_files": True}
    blind_summary = None
    try:
        if primary_rows is None or len(primary_rows) < 50:
            return fsum, blind_summary
        z = primary_rows.copy().sort_values(["date", "gid"]).reset_index(drop=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["hit"], errors="coerce").astype(int).to_numpy(),
            "p_market": np.clip(pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(pd.to_numeric(z["p_model"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", VARIANT, "--family", FAMILY,
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market"]
            fsum["variant"] = VARIANT
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                    "--json"]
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
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction dumps deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# report writing + master findings append
# ---------------------------------------------------------------------------
def write_report(res, verdict):
    cov = res["coverage"]
    ha = res["historical_audit"]
    f3s = res["f3_struct"]
    f3 = res["f3"]
    g = res["gates"]
    thr = res["thresholds"]
    fsum = res["frozen_eval"]
    blind = res["blind_recompute"]
    dnp = res.get("dnp_audit") or {}
    L = []
    A = L.append
    A("# FBQ-562: Kalshi Orderbook Microstructure -- Bid/Ask Depth-Ratio Imbalance & Quote-Refresh Cadence as a Pre-Tip Fill-Quality Predictor")
    A(f"Generated: {res['generated_at']} | Seed: {res['seed']} | B={res['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Objective & Hypothesis")
    A("- Test whether real Kalshi top-of-book depth-ratio imbalance (OBI), quote skew/relative spread, and quote-refresh bursts/cadence predict short-horizon mid-price drift, probability calibration vs B1_market_close, real-ask taker ROI, and passive-maker fill toxicity `E[y | ask_crosses_bid_pretip]` on full Dec-2026 F3 (17 ET settled dates, 51,850 entry ticker-sides) strictly over the real market baseline.")
    A("- Historical F1/F2 tests use causal pre-tip cross-book microstructure proxies from read-only `data/odds_hist.db` (book depth, cross-book no-vig dispersion, overround/vig asymmetry, best-price edge asymmetry, quote-refresh cadence, line span, first-vs-last drift) joined to real-vig `fs_parlay_legs.parquet` rows (NBA `consensus_main`; NFL/NHL `book_contract`; zero `translated_main_fair`). Counter-hypothesis: microstructure proxies are already priced in the real-vig close / Kalshi quotes and do not survive clustered uncertainty, exact ceil fees, and BH/Holm control; NO EDGE.")
    A("")
    A("## Coverage & Guardrails (CoS-064)")
    A(f"- `quote_time_log`: files={cov['quote_files']}, rows={cov['quote_total_rows_all']}, tickers={cov['quote_total_tickers_all']}, games={cov['quote_total_gids_all']}, ET dates={cov['quote_et_dates_all']} ({cov['quote_min_date_all']}..{cov['quote_max_date_all']}); Nov 28-29 rows excluded={cov['quote_nov28_29_rows_all']}.")
    A(f"- `results.jsonl`: total lines={cov['results_total_lines']}, finalized yes/no tickers={cov['results_settled_binary_tickers']} (yes={cov['results_finalized_yes']}, no={cov['results_finalized_no']}); void/scalar={cov['results_void_scalar']}; determined yes/no={cov['results_determined_yes']}/{cov['results_determined_no']}; excluded non-binary/DNP-type={cov['results_excluded_non_binary']}.")
    A(f"- F3 valid settled pregame panel (spread <= 0.05, 0 < bid < ask < 1, minutes_to_tip in (0, 270], ET slate_date from game_start_utc -> America/New_York): snapshot rows={cov['settled_valid_rows']}, tickers={cov['settled_valid_tickers']}, ticker-sides={cov['settled_valid_ticker_sides']}, games={cov['settled_valid_gids']}, ET dates={cov['settled_et_dates_dec']} ({cov['settled_min_date']}..{cov['settled_max_date']}); Nov 28-29 rows excluded={cov['settled_nov28_29_rows_excluded']}.")
    A(f"- DNP audit (settled binary filter already removes void/scalar/determined): NBA raw box matched={dnp.get('nba_box_matched')} ({pct(dnp.get('nba_box_matched_frac'))}), DNP excluded={dnp.get('nba_dnp_excluded')}; NHL raw box matched={dnp.get('nhl_box_matched')} ({pct(dnp.get('nhl_box_matched_frac'))}), DNP excluded={dnp.get('nhl_dnp_excluded')}; NCAAB player-prop entries={dnp.get('ncaab_player_props')} (settled NCAAB slate is game markets only); DNP rows dropped from entry panel={dnp.get('dnp_excluded_total')}.")
    A(f"- Coverage gate (quote ET dates >= 22, settled binary ET dates >= 15, valid settled ticker-sides >= 23,000, OOS dates >= 15): **{g['coverage_gate']}**.")
    A("- Real Kalshi bids/asks only; zero synthetic asks; zero `translated_main_fair` rows used; exact Kalshi ceil fees (taker 0.07, maker 0.0175); Nov 28-29 excluded; ET slate_date from UTC->America/New_York everywhere.")
    A("")
    A("## Historical Panel & Fixed Split (F1/F2)")
    A(f"- `fs_parlay_legs.parquet` price sources audited (rows): {ha['price_source_counts']}.")
    A(f"- Real-vig rows used={ha['realvig_rows_used']:,} (sports={ha['rows_by_sport']}); `translated_main_fair` rows in file={ha['translated_main_fair_rows_total']:,}, used=**0**; NCAAB `book_game_contract` rows excluded from micro-proxy folds (no odds_hist NCAAB snapshots)={ha['ncaab_game_contract_rows_not_micro_matched']:,}.")
    A(f"- `odds_hist.db` (read-only URI mode=ro) pre-tip rows={ha['odds_hist_pretip_rows']:,}; line-level feature rows={ha['odds_hist_feature_rows']:,}; join match fraction by sport: {ha['odds_hist_matched_frac_by_sport']}.")
    A(f"- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; both zero gid overlap and strict chronology. NFL note: {ha['nfl_folds_note']}")
    A("")
    A("### F1/F2 Anchored Logistic Results vs B1_market_close (real-vig fair; dBrier/dL2 = model - B1, negative is better; B=2000 gid/date clustered)")
    A("| Fold | Cell | Model | n | dBrier [gid CI | date CI] | dLogLoss [gid CI | date CI] | q_BH(Brier) | q_BH(LL) |")
    A("|---|---|---|---|---|---|---|---|---|")
    for fold in ["F1", "F2"]:
        for cell in HIST_CELLS:
            c = res["hist_folds"].get(fold, {}).get("cells", {}).get(cell, {})
            if not c or c.get("insufficient"):
                A(f"| {fold} | {cell} | - | {c.get('n', 0)} | - | - | - | - |")
                continue
            for mname in HIST_MODELS:
                st = c.get(mname)
                if not st:
                    continue
                rb = next((r for r in thr["all_formal"] if r["id"] == f"{fold}|{cell}|{mname}|d_brier"), {})
                rl = next((r for r in thr["all_formal"] if r["id"] == f"{fold}|{cell}|{mname}|d_ll"), {})
                A(f"| {fold} | {cell} | {mname} | {st['n']} | {fmt(st['d_brier'], 5)} [{fmt_ci(st['ci_gid']['d_brier'], 5)} | {fmt_ci(st['ci_date']['d_brier'], 5)}] | "
                  f"{fmt(st['d_ll'], 5)} [{fmt_ci(st['ci_gid']['d_ll'], 5)} | {fmt_ci(st['ci_date']['d_ll'], 5)}] | "
                  f"{fmt(rb.get('q_bh'), 4)} | {fmt(rl.get('q_bh'), 4)} |")
    A("")
    A("### t2735u Creative Candidate Variables (univariate offset logit, ALL cell, F1/F2, B=2000 clustered)")
    A("| Candidate | F1 dBrier | F2 dBrier | F1 dLL | F2 dLL | Pass both folds all metrics (q<=0.05, CI<0) |")
    A("|---|---|---|---|---|---|")
    for cand in CREATIVE_CANDIDATES:
        c = res["t2735"].get(cand, {})
        f1 = c.get("F1", {})
        f2 = c.get("F2", {})
        rk = next((x for x in g["t2735_rank"] if x["candidate"] == cand), {})
        A(f"| {cand} | {fmt(f1.get('d_brier'), 5)} | {fmt(f2.get('d_brier'), 5)} | {fmt(f1.get('d_ll'), 5)} | {fmt(f2.get('d_ll'), 5)} | {rk.get('pass_both_folds_all_metrics', False)} |")
    A("")
    A("## F3 Dec-2026 Real Kalshi Microstructure (real asks, exact ceil fees, DNP excluded)")
    A(f"- Snapshot panel: rows={f3s['panel_rows']:,}, tickers={f3s['panel_tickers']:,}, ticker-sides={f3s['panel_ticker_sides']:,}, games={f3s['panel_gids']}, ET dates={f3s['panel_et_dates']} ({f3s['panel_min_date']}..{f3s['panel_max_date']}); Nov 28-29 excluded={f3s['nov28_29_rows_excluded']}.")
    A(f"- Snapshot cadence audit: median gap={fmt(f3s['gap_stats']['gap_median_min'], 2)} min, p10={fmt(f3s['gap_stats']['gap_p10_min'], 2)} min, p01={fmt(f3s['gap_stats']['gap_p01_min'], 2)} min, min={fmt(f3s['gap_stats']['gap_min_min'], 2)} min; gaps <= 5m={f3s['gap_stats']['n_gaps_le_5m']}, <= 10m={f3s['gap_stats']['n_gaps_le_10m']}; last-snapshot time-to-tip median={fmt(f3s['gap_stats']['last_snapshot_mtt_median'], 1)} min.")
    A(f"- **5m horizon status: {f3s['horizon_5m_status']}** (no probes within 10m; next-snapshot ~30m and close horizons tested; no synthetic interpolation). Two-sided spread symmetry mean |yes spread - no spread|={fmt(f3s['two_sided_spread_symmetry_mean_abs_diff'], 6)}, complement mean error={fmt(f3s['two_sided_complement_mean_abs_err'], 6)} (Kalshi complementary quotes imply zero two-sided spread asymmetry; observable asymmetry is depth-ratio OBI and quote skew around 0.50).")
    A(f"- Entry panel: nearest T-180m in (135, 270] with future snapshot, n={res['f3_entry_n']:,} ticker-sides over {res['f3_entry_dates']} ET dates and {res['f3_entry_games']} games; sports={res['f3_entry_sports']}; entry time-to-tip median={fmt(res['f3_entry_mtt_median'], 1)} min.")
    A(f"- Expanding walk-forward OOS: initial train first 2 ET dates, OOS dates={f3['wf']['dates_oos']} ({f3['wf']['oos_first_date']}..{f3['wf']['oos_last_date']}), OOS rows={f3['wf']['oos_rows']:,}, max train/test gid overlap={f3['wf']['max_gid_overlap']}.")
    A("")
    A("### F3 Anchored Probability Model vs Kalshi Mid (real ask for ROI; dBrier/dL2 negative is better)")
    A("| Cell | n | Dates | dBrier [gid CI | date CI] | dLogLoss [gid CI | date CI] | q_BH(Brier) | q_BH(LL) |")
    A("|---|---|---|---|---|---|---|")
    for cell in ["ALL", "BAND_35_70"]:
        st = f3["prob"].get(cell, {})
        if not st or st.get("insufficient"):
            A(f"| {cell} | {st.get('n', 0)} | - | - | - | - | - |")
            continue
        rb = next((r for r in thr["all_formal"] if r["id"] == f"F3_PROB|{cell}|MICRO_LOGIT|d_brier"), {})
        rl = next((r for r in thr["all_formal"] if r["id"] == f"F3_PROB|{cell}|MICRO_LOGIT|d_ll"), {})
        A(f"| {cell} | {st['n']} | {st.get('n_dates')} | {fmt(st['d_brier'], 5)} [{fmt_ci(st['ci_gid']['d_brier'], 5)} | {fmt_ci(st['ci_date']['d_brier'], 5)}] | "
          f"{fmt(st['d_ll'], 5)} [{fmt_ci(st['ci_gid']['d_ll'], 5)} | {fmt_ci(st['ci_date']['d_ll'], 5)}] | {fmt(rb.get('q_bh'), 4)} | {fmt(rl.get('q_bh'), 4)} |")
    A("")
    A("### Short-Horizon Mid-Price Drift (OOS expanding WF ridge; dMSE = model - zero baseline, negative good; dir_acc = directional accuracy vs 0.50)")
    A("| Arm | Horizon | n | dMSE [gid CI | date CI] | q_BH | DirAcc | DirAcc-CI [gid] | q_BH |")
    A("|---|---|---|---|---|---|---|---|---|")
    for arm, _ in DRIFT_ARMS:
        for h in ["next", "close"]:
            r = f3["drift"].get(f"{arm}|{h}", {})
            if not r or r.get("insufficient"):
                A(f"| {arm} | {h} | {r.get('n', 0)} | - | - | - | - | - |")
                continue
            rm = next((x for x in thr["all_formal"] if x["id"] == f"F3_DRIFT|{arm}|{h}|d_mse"), {})
            ra = next((x for x in thr["all_formal"] if x["id"] == f"F3_DRIFT|{arm}|{h}|dir_acc"), {})
            A(f"| {arm} | {h} | {r['n']} | {fmt(r['d_mse'], 5)} [{fmt_ci(r['ci_gid_d_mse'], 5)} | {fmt_ci(r['ci_date_d_mse'], 5)}] | {fmt(rm.get('q_bh'), 4)} | "
              f"{fmt(r['dir_acc'], 4)} | {fmt_ci(r['ci_gid_dir_acc'], 4)} | {fmt(ra.get('q_bh'), 4)} |")
    A("")
    A("### F3 Taker ROI at Real Kalshi Ask (exact ceil taker fee 0.07; B=2000 clustered)")
    A("| Arm | n | Dates | Hit | Mean ask | ROI [gid CI | date CI] | p(ROI<=0) | q_BH |")
    A("|---|---|---|---|---|---|---|---|")
    for arm in TAKER_ARMS:
        r = f3["taker"].get(arm, {})
        if not r or r.get("insufficient"):
            A(f"| {arm} | {r.get('n', 0)} | - | - | - | - | - | - |")
            continue
        rt = next((x for x in thr["all_formal"] if x["id"] == f"F3_TAKER|{arm}|roi"), {})
        A(f"| {arm} | {r['n']} | {r['n_dates']} | {pct(r['hit_rate'])} | {fmt(r['mean_ask'], 4)} | {pct(r['roi'])} [{pct_ci(r['ci_gid'])} | {pct_ci(r['ci_date'])}] | "
          f"{fmt(r['p_le0_cons'], 4)} | {fmt(rt.get('q_bh'), 4)} |")
    A("")
    A("### F3 Passive-Maker Fill-Conditional Sim (strict future min ask <= L at bid and bid+1c; exact ceil maker fee 0.0175)")
    A("| Gate | Variant | n | n_fill | FillRate | y_all | y_fill | AS=E[y|fill]-E[y|all] | Fill ROI [gid CI | date CI] | q_BH |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for gname in MAKER_GATES:
        c = f3["maker"]["cells"].get(gname, {})
        if not c or c.get("insufficient"):
            continue
        for tag in ["bid", "1c", "raw1c"]:
            co = c.get("variants", {}).get(tag)
            if not co or co.get("insufficient"):
                continue
            pt = co["point"]
            rr = next((x for x in thr["all_formal"] if x["id"] == f"F3_MAKER|{gname}|{tag}|roi_fill"), {})
            A(f"| {gname} | {tag} | {pt.get('n')} | {pt.get('n_fill')} | {pct(pt.get('fill_rate'))} | {pct(pt.get('y_all'))} | {pct(pt.get('y_fill'))} | "
              f"{pct(pt.get('adverse_vs_all'))} | {pct(pt.get('roi_fill_ceil'))} [{pct_ci(co['ci_gid'].get('roi_fill_ceil'))} | {pct_ci(co['ci_date'].get('roi_fill_ceil'))}] | {fmt(rr.get('q_bh'), 4)} |")
    A("")
    A("#### Fill Adverse-Selection Reduction Gates (Delta_AS = AS_gate - AS_all; positive = less toxic fills vs naive all-entries)")
    A("| Gate | Variant | n_fill_gate | AS_gate | AS_all | Delta_AS [gid CI | date CI] | p(delta<=0) | q_BH |")
    A("|---|---|---|---|---|---|---|---|")
    for key, ad in (f3["maker"].get("as_delta") or {}).items():
        rt = next((x for x in thr["all_formal"] if x["id"] == f"F3_MAKER|{ad['gate']}|{ad['tag']}|delta_as"), {})
        A(f"| {ad['gate']} | {ad['tag']} | {ad['n_fill_gate']} | {pct(ad.get('as_gate'))} | {pct(ad.get('as_all'))} | "
          f"{pct(ad.get('delta_as'))} [{pct_ci(ad.get('ci_gid'))} | {pct_ci(ad.get('ci_date'))}] | {fmt(ad.get('p_cons'), 4)} | {fmt(rt.get('q_bh'), 4)} |")
    A("")
    A("### Guardrail-3: maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (+ exact entry_ts micro join)")
    A(f"- shadow_sim rows={res['shadow'].get('shadow_cache_rows')}, ET dates={res['shadow'].get('shadow_dates')} (<15 gate -> diagnostic only), micro-feature joined rows={res['shadow'].get('micro_features_joined')} ({pct(res['shadow'].get('matched_frac'))} match at exact entry_ts snapshot).")
    A("| Shadow Cell | Variant | n | n_fill | FillRate | y_fill | AS | Fill ROI [gid CI] | n_dates |")
    A("|---|---|---|---|---|---|---|---|---|")
    for cname, c in (res["shadow"].get("cells") or {}).items():
        for tag in ["bid", "bid1c"]:
            co = (c.get("variants") or {}).get(tag)
            if not co:
                continue
            pt = co["point"]
            A(f"| {cname} | {tag} | {pt.get('n')} | {pt.get('n_fill')} | {pct(pt.get('fill_rate'))} | {pct(pt.get('y_fill'))} | {pct(pt.get('adverse_vs_all'))} | "
              f"{pct(pt.get('roi_fill_ceil'))} [{pct_ci(co['ci_gid'].get('roi_fill_ceil'))}] | {pt.get('n_dates')} |")
    A("")
    A("## Formal Multiplicity, Gates & Verdict")
    A(f"- Formal tests across all families: {g['n_formal_tests']}; BH q<=0.05: {g['bh_le_005']}; Holm q<=0.05: {g['holm_le_005']}; B={res['bootstrap_B']} gid/ET-date clustered.")
    A(f"- Gates: coverage_gate={g['coverage_gate']}, hist_prob_pass={g['hist_prob_pass']}, F3_ROI_pass={g['f3_roi_pass']} ({g['f3_roi_test_id']}), maker_AS_reduction_pass={g['maker_as_reduction_pass']} ({g['maker_as_test_id']}).")
    A(f"- **EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, Verdict={verdict}.**")
    A("- Gate rules applied: EDGE requires F1 and F2 both Brier and log-loss CI<0 with BH q<=0.05 vs B1_market_close AND positive net-of-fee real-ask taker or fill-conditional maker ROI on >=15 ET F3 dates with clustered CI>0 and BH q<=0.05; DEPLOYABLE FIX requires the F1/F2 probability pass OR fill-conditional AS reduction (Delta_AS>0, CI>0, BH q<=0.05, >=15 ET dates).")
    A("")
    A("## Frozen Evaluator & Blind Recompute (F3 primary OOS predictions; temp dumps deleted)")
    A(f"- frozen_evaluator: rows={fsum.get('preds_rows')}, variant={fsum.get('variant')}, metrics={fsum.get('metrics')}, error={fsum.get('error')}.")
    A(f"- blind_recompute: {blind}.")
    A("- Intermediate raw OOS prediction CSV/JSON dumps were deleted after evaluation; only compact eval JSONs, report, script remain.")
    A("")
    A("## Limitations / Notes")
    A("- 5-minute drift horizon is structurally not estimable: quote_time_log snapshots are ~30 minutes apart with zero inter-snapshot gaps within 10 minutes; only next-snapshot (~30m) and close drift are tested without interpolation.")
    A("- Historical F1/F2 orderbook features are cross-book snapshot proxies (no per-book depth sizes exist in `data/odds_hist.db`); F1/F2 tests therefore evaluate probability calibration, while F3 tests use true Kalshi top-of-book sizes and refresh cadence.")
    A("- Raw `shadow_quotes.db` is offloaded by Backup Bot; `fbq404_work/shadow_sim.parquet` is used for the Guardrail-3 simulator run and covers 10 ET dates, so it is diagnostic only.")
    A("- Local real-vig NFL prop market prices cover 2023-2025 seasons only; requested 2020-2022 market-price folds are unavailable locally. NCAAB has zero odds_hist snapshot rows, so NCAAB is F3-only.")
    A("- Kalshi yes/no quotes are complementary, so two-sided spread asymmetry is structurally zero; observable spread/quote asymmetry is measured by quote skew around 0.50, relative spread, and depth-ratio OBI.")
    A("")
    A("## Artifacts")
    A(f"- Script: `{STEM}.py`")
    A(f"- Metrics JSON: `{STEM}.json`")
    A(f"- Report: `{STEM}.md`")
    A(f"- 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    A("- Research only; no SQLite writes, no live wiring, no bets, no API calls, no git commit/push.")
    return "\n".join(L) + "\n"


def append_master(res, verdict):
    cov = res["coverage"]
    g = res["gates"]
    f3 = res["f3"]
    ha = res["historical_audit"]
    f3s = res["f3_struct"]
    dn = res.get("dnp_audit") or {}
    hist_pass_cells = g["deploy_cells"]
    s1 = (f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); Kalshi top-of-book depth-ratio imbalance / quote-refresh cadence tested strictly against B1_market_close / real Kalshi ask; coverage gate={g['coverage_gate']} (quote_time_log {cov['quote_et_dates_all']} ET dates / {cov['quote_total_rows_all']} rows / {cov['quote_total_tickers_all']} tickers; Dec-2026 F3 settled binary {cov['settled_et_dates_dec']} ET dates, valid ticker-sides={cov['settled_valid_ticker_sides']}, entry sides={res['f3_entry_n']} across {res['f3_entry_dates']} ET dates / {res['f3_entry_games']} games; DNP excluded={dn.get('dnp_excluded_total', 0)} plus {cov['results_excluded_non_binary']} void/scalar/determined).")
    s2 = (f"2. **Historical F1/F2 real-vig panel:** real-vig rows={ha['realvig_rows_used']} ({ha['rows_by_sport']}), odds_hist match={ha['odds_hist_matched_frac_by_sport']}, translated_main_fair rows used=0; F1 2023-24->2024-25 and F2 2023-24..2024-25->2025-26 zero gid overlap; hist_prob_pass={g['hist_prob_pass']} (deploy cells={hist_pass_cells}), t2735u candidates tested={len(CREATIVE_CANDIDATES)}.")
    pr = f3["prob"].get("ALL", {})
    tk = f3["taker"].get("ALL", {})
    mk = (f3["maker"]["cells"].get("ALL", {}).get("variants", {}).get("bid", {}).get("point") or {})
    s3 = (f"3. **F3 Dec-2026 OOS (15 ET dates, expanding WF, B=2000 gid/ET-date clustered; 5m horizon={f3s['horizon_5m_status']}, median snapshot gap={fmt(f3s['gap_stats']['gap_median_min'], 2)}m):** probability dBrier={fmt(pr.get('d_brier'), 5)}, dLogLoss={fmt(pr.get('d_ll'), 5)}; taker ALL real-ask ROI={pct(tk.get('roi'))}; maker naive bid fill n={mk.get('n_fill')}, fill_rate={pct(mk.get('fill_rate'))}, y_fill={pct(mk.get('y_fill'))}, AS={pct(mk.get('adverse_vs_all'))}, ROI={pct(mk.get('roi_fill_ceil'))}; formal tests={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}.")
    s4 = (f"4. **Guardrail-3 maker sim:** shadow_sim.parquet rows={res['shadow'].get('shadow_cache_rows')}, dates={res['shadow'].get('shadow_dates')} (<15 diagnostic), exact entry_ts micro join rows={res['shadow'].get('micro_features_joined')}, matched_frac={pct(res['shadow'].get('matched_frac'))}; maker_AS_reduction_pass={g['maker_as_reduction_pass']} ({g['maker_as_test_id']}); F3 ROI pass={g['f3_roi_pass']} ({g['f3_roi_test_id']}).")
    s5 = (f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; real-vig consensus_main/book_contract and real Kalshi asks only (translated_main_fair used=0); exact ceil fees; frozen_evaluator+blind_recompute on F3 primary OOS predictions with temp dumps deleted; no SQLite writes, no live wiring/API/secrets/bets/git commit/push.")
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join([s1, s2, s3, s4, s5]) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    log(f"start FBQ-562 (seed={SEED}, B={B_BOOT})")
    # no-overwrite guard for git-tracked targets
    for pth in (SCRIPT_PATH, JSON_PATH, MD_PATH):
        if pth.exists() and pth != SCRIPT_PATH:
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked artifact: {pth}")
    res_map, res_counts = load_results_binary()
    cov = audit_quote_coverage(res_map, res_counts)

    panel, entry_raw, f3_struct = load_f3_panel(res_map)
    entry, dnp_audit = apply_dnp_exclusion(entry_raw)
    dnp_audit["settled_nonbinary_excluded"] = res_counts["excluded_non_binary"]
    cov["dnp_excluded_total"] = dnp_audit["dnp_excluded_total"]

    hist, hist_audit = build_historical_panel()

    formal = []
    hist_folds = run_hist_folds(hist, formal)
    t2735 = run_t2735u(hist, formal)
    f3 = run_f3(entry, formal)
    primary = f3.pop("primary")
    shadow = run_shadow_guardrail(formal)
    formal.extend(shadow.pop("formal", []))
    formal = finalize_formal(formal)
    fsum, blind = run_frozen_eval(primary)

    thresholds = {"all_formal": formal}
    # add entry metadata to F3 output
    for k in ["kpi"]:
        pass
    f3_entry_n = int(len(entry))
    f3_entry_dates = int(entry["date"].nunique())
    f3_entry_games = int(entry["gid"].nunique())
    f3_entry_sports = entry["sport"].value_counts().to_dict()
    f3_entry_mtt_median = float(entry["mtt"].median())

    res = {
        "study": STUDY, "title": "Kalshi Orderbook Microstructure: Bid/Ask Depth-Ratio Imbalance & Quote-Refresh Cadence as a Pre-Tip Fill-Quality Predictor",
        "generated_at": datetime.now(ET).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": None,
        "coverage": cov,
        "dnp_audit": dnp_audit,
        "historical_audit": hist_audit,
        "hist_folds": hist_folds,
        "t2735": t2735,
        "f3_struct": f3_struct,
        "f3_entry_n": f3_entry_n,
        "f3_entry_dates": f3_entry_dates,
        "f3_entry_games": f3_entry_games,
        "f3_entry_sports": f3_entry_sports,
        "f3_entry_mtt_median": f3_entry_mtt_median,
        "f3": f3,
        "shadow": shadow,
        "frozen_eval": fsum,
        "blind_recompute": blind,
        "thresholds": {
            "min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
            "spread_max": SPREAD_MAX, "nov_excluded": list(NOV_EXCL_MMDD),
            "fee_taker_rate": MS.FEE_TAKER_RATE, "fee_maker_rate": MS.FEE_MAKER_RATE,
            "f1_f2_folds": FOLDS,
            "hist_features": MICRO_MODEL_FEATS,
            "creative_candidates": CREATIVE_CANDIDATES,
            "f3_features": F3_FEATS,
            "horizon_5m": f3_struct["horizon_5m_status"],
        },
        "formal_tests": formal,
        "notes": [
            "5m drift horizon structurally NOT_ESTIMABLE at ~30m snapshot cadence (zero gaps <=10m); next-snapshot (~30m) and close tested.",
            "F1/F2 use real-vig consensus_main + book_contract only; translated_main_fair rows used=0.",
            "F3 uses real Kalshi asks/bids, spread<=0.05, ET slate_date from game_start_utc, Nov28-29 excluded, DNP/void/scalar excluded.",
            "Guardrail-3 maker simulator run on fbq404_work/shadow_sim.parquet (10 ET dates, diagnostic only) plus exact entry_ts micro join.",
            "data/odds_hist.db opened read-only URI mode=ro; no other SQLite touched; no live wiring/bets/commits.",
        ],
    }
    # gates need thresholds["all_formal"]
    gates = compute_gates(cov, hist_folds, t2735, f3, shadow, thresholds)
    res["gates"] = gates
    verdict = gates["verdict"]
    res["verdict"] = verdict
    log(f"GATES: verdict={verdict}, EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}, "
        f"coverage_gate={gates['coverage_gate']}, n_formal={gates['n_formal_tests']}, "
        f"BH<=0.05={gates['bh_le_005']}, Holm<=0.05={gates['holm_le_005']}")

    # write compact artifacts
    write_json(JSON_PATH, res)
    md = write_report(res, verdict)
    with open(MD_PATH, "w") as fh:
        fh.write(md)
    log(f"wrote {JSON_PATH.name} and {MD_PATH.name}")

    # verify evidence before appending MASTER_FINDINGS
    vr = subprocess.run(["python3", str(VERIFY), str(JSON_PATH), "--min-n", "50", "--json"],
                        capture_output=True, text=True)
    log(f"verify_study_evidence rc={vr.returncode}")
    if vr.returncode == 0:
        append_master(res, verdict)
    else:
        log("verify FAILED; MASTER_FINDINGS not updated")
        log((vr.stdout or vr.stderr)[-1000:])
    log(f"done in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
