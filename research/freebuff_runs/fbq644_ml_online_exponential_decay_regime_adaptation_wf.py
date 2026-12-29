#!/usr/bin/env python3
"""FBQ-644: Online Exponential-Decay Expanding-Window Retraining vs Static
Seasonal Models Across Mid-Season Coaching/Roster Shifts.

Research only. Zero live wiring. Reads local parquet/JSONL read-only
(DuckDB in-memory, odds_hist.db never written). Writes only under
research/freebuff_runs/.

Design
------
For NBA/NHL/NFL/NCAAB:
  * Strictly causal historical panels (real-vig consensus_main NBA /
    book_contract NFL,NHL / book_game_contract NCAAB; ZERO translated_main_fair).
  * Expanding walk-forward F1/F2 folds with zero gid overlap and Nov 28-29 excluded.
  * Models are L2 logistic corrections on top of a fixed market offset
    logit(market): P(y=1) = sigmoid(logit(market) + b0 + b_mkt*z(logit_mkt)
    + X w). This starts exactly at the market baseline.
  * Arms:
      STATIC_PRIOR_SEASONS : frozen fit on all prior seasons, uniform weights
      STATIC_LAST_SEASON   : frozen fit on most recent prior season, uniform
      ONLINE_UNIFORM       : expanding-window retrain per test slate on all
                             prior settled slates (date < slate_date), uniform
      ONLINE_HL14/30/60    : same expanding window with exponential decay
                             weights 0.5 ** (age_days / half_life)
  * Creative t2735u causal features: player/team exponentially-decayed form
    (14/30/60d half-lives) computed strictly from prior games via cumulative
    weighted prefix sums (fs_nba_base, fs_nhl_contracts_features,
    fs_nfl_dataset, fs_ncaab_features), including form_shift (14d - 60d) to
    detect mid-season role/regime shifts.
  * F3: Dec-2026 real Kalshi asks from quote_time_log + results.jsonl with ET
    slate_date, spread<=0.05, exact ceil taker fees, DNP/scalar excluded.
    Online arms retrain per F3 ET date on historical rows + prior settled F3
    slates (date < slate_date); static arms are frozen historical fits.
  * Head-to-head vs BOTH Kalshi mid and B1 real ask (plus historical
    B1_market_close); B=2000 gid- and ET-date-clustered bootstrap CIs;
    BH/Holm multiplicity control across all formal tests.
  * Maker fill-conditional adverse-selection diagnostic via
    maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (10 shadow
    dates <15 -> diagnostic only, no maker claim allowed).
"""
from __future__ import annotations

import gc
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-644"
STEM = "fbq644_ml_online_exponential_decay_regime_adaptation_wf"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq644_work"

LEGS = HERE / "fs_parlay_legs.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NHL_C = HERE / "fs_nhl_contracts_features.parquet"
FS_NHL_D = HERE / "fs_nhl_dataset.parquet"
FS_NFL_C = HERE / "fs_nfl_contracts_features.parquet"
FS_NFL_D = HERE / "fs_nfl_dataset.parquet"
FS_NCAAB = HERE / "fs_ncaab_features.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
RESULTS_SV = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

B_BOOT = 2000
SEED = 644001
MIN_N = 50
ET = "America/New_York"
NOV_EXCL = {"11-28", "11-29"}
HLS = [14, 30, 60]
ARMS = ["STATIC_PRIOR_SEASONS", "STATIC_LAST_SEASON", "ONLINE_UNIFORM",
        "ONLINE_HL14", "ONLINE_HL30", "ONLINE_HL60"]
ONLINE_ARMS = ["ONLINE_UNIFORM", "ONLINE_HL14", "ONLINE_HL30", "ONLINE_HL60"]

NBA_STD_SERIES = ["KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST"]
SERIES_TO_NBA_MK = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
SERIES_TO_NCAAB_MK = {"KXNCAAMBGAME": "moneyline", "KXNCAAMBSPREAD": "spread",
                      "KXNCAAMBTOTAL": "total"}


def log(msg):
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
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


def fee_ceil(p):
    if not (math.isfinite(p) and 0 < p < 1):
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_arr(p):
    return np.array([fee_ceil(float(x)) for x in np.asarray(p, float)], dtype=float)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -40, 40)
    return 1.0 / (1.0 + np.exp(-x))


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    return " ".join(s.split())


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


def _code_clusters(vals):
    codes, uniq = pd.factorize(pd.Series(vals).astype(str), sort=False)
    return np.asarray(codes, int), len(uniq)


def score_pair(y, p_mod, p_base, gid, date, seed=SEED, B=B_BOOT):
    y = np.asarray(y, float)
    p_mod = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    p_base = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    bm = (y - p_mod) ** 2
    bb = (y - p_base) ** 2
    lm = -(y * np.log(p_mod) + (1 - y) * np.log(1 - p_mod))
    lb = -(y * np.log(p_base) + (1 - y) * np.log(1 - p_base))
    bdiff = bm - bb
    ldiff = lm - lb
    out = {
        "n": int(len(y)),
        "n_games": int(pd.Series(gid).astype(str).nunique()),
        "n_dates": int(pd.Series(date).astype(str).nunique()),
        "brier_model": float(bm.mean()),
        "brier_base": float(bb.mean()),
        "ll_model": float(lm.mean()),
        "ll_base": float(lb.mean()),
        "delta_brier": float(bdiff.mean()),
        "delta_ll": float(ldiff.mean()),
    }
    for name, codes_raw, off in [("gid", gid, 11), ("date", date, 13)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_brier_{name}"] = [out["delta_brier"], out["delta_brier"]]
            out[f"ci_ll_{name}"] = [out["delta_ll"], out["delta_ll"]]
            out[f"p_brier_{name}"] = 0.5
            out[f"p_ll_{name}"] = 0.5
            continue
        sb = np.bincount(codes, weights=bdiff, minlength=C)
        sl = np.bincount(codes, weights=ldiff, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + off + len(y) % 97)
        idx = rng.integers(0, C, size=(B, C))
        den = np.maximum(cnt[idx].sum(1), 1e-12)
        db = sb[idx].sum(1) / den
        dl = sl[idx].sum(1) / den
        out[f"ci_brier_{name}"] = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))]
        out[f"ci_ll_{name}"] = [float(np.percentile(dl, 2.5)), float(np.percentile(dl, 97.5))]
        # one-sided p for model better (delta < 0): fraction of draws >= 0
        out[f"p_brier_{name}"] = float((np.sum(db >= 0) + 1) / (B + 1))
        out[f"p_ll_{name}"] = float((np.sum(dl >= 0) + 1) / (B + 1))
    out["p_brier"] = float(max(out["p_brier_gid"], out["p_brier_date"]))
    out["p_ll"] = float(max(out["p_ll_gid"], out["p_ll_date"]))
    out["beat_both_brier_ll"] = bool(out["delta_brier"] < 0 and out["delta_ll"] < 0)
    return out


def boot_roi(pnl, cost, gid, date, seed=SEED, B=B_BOOT):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    roi = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else float("nan")
    out = {
        "n": int(len(pnl)),
        "n_games": int(pd.Series(gid).astype(str).nunique()),
        "n_dates": int(pd.Series(date).astype(str).nunique()),
        "roi": roi,
        "mean_pnl": float(pnl.mean()) if len(pnl) else None,
        "total_pnl": float(pnl.sum()),
        "total_cost": float(cost.sum()),
    }
    for name, codes_raw, off in [("gid", gid, 31), ("date", date, 37)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_roi_{name}"] = [roi, roi]
            out[f"p_roi_{name}"] = 0.5
            continue
        sp = np.bincount(codes, weights=pnl, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + off + len(pnl) % 89)
        idx = rng.integers(0, C, size=(B, C))
        draws = sp[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12)
        out[f"ci_roi_{name}"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        out[f"p_roi_{name}"] = float((np.sum(draws <= 0) + 1) / (B + 1))
    out["p_roi"] = float(max(out["p_roi_gid"], out["p_roi_date"]))
    return out


def add_test(tests, **kw):
    kw.setdefault("family", "")
    kw.setdefault("hypothesis", "")
    kw.setdefault("metric", "")
    kw.setdefault("direction", "-")
    kw.setdefault("ci_gid", None)
    kw.setdefault("ci_date", None)
    kw.setdefault("p_raw", None)
    kw.setdefault("n", None)
    kw.setdefault("extra", {})
    tests.append(kw)
    return kw


def apply_multiplicity(tests):
    p = np.array([t.get("p_raw") if t.get("p_raw") is not None else np.nan for t in tests], dtype=float)
    qbh = bh_adjust(p)
    pholm = holm_adjust(p)
    for i, t in enumerate(tests):
        t["q_bh"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        t["p_holm"] = float(pholm[i]) if np.isfinite(pholm[i]) else None
        ok = (t.get("p_raw") is not None and np.isfinite(float(t["p_raw"])) and
              t.get("n") is not None and int(t["n"]) >= MIN_N)
        cg, cd = t.get("ci_gid"), t.get("ci_date")
        if t.get("direction") == "+":
            good = bool(cg is not None and cd is not None and cg[0] is not None and
                        cd[0] is not None and cg[0] > 0 and cd[0] > 0)
        else:
            good = bool(cg is not None and cd is not None and cg[1] is not None and
                        cd[1] is not None and cg[1] < 0 and cd[1] < 0)
        t["pass_bh"] = bool(ok and t["q_bh"] is not None and t["q_bh"] <= 0.05 and good)
        t["pass_holm"] = bool(ok and t["p_holm"] is not None and t["p_holm"] <= 0.05 and good)


# ---------------------------------------------------------------------------
# Fast L2 logistic residual fit on fixed market offset (Newton/IRLS)
# ---------------------------------------------------------------------------
def _logistic_loss(b, X, y, v, offset, pen):
    eta = np.clip(offset + X @ b, -30, 30)
    prob = 1.0 / (1.0 + np.exp(-eta))
    ll = -(y * np.log(np.clip(prob, 1e-9, 1)) +
           (1 - y) * np.log(np.clip(1 - prob, 1e-9, 1)))
    return float(np.dot(v, ll) + 0.5 * np.sum(pen * b * b))


def fast_fit(X, y, w, offset, beta0=None, pen=None, max_iter=15, tol=2e-4):
    n, p = X.shape
    sw = float(w.sum())
    if not np.isfinite(sw) or sw <= 0 or len(np.unique(y)) < 2:
        return None
    v = w / sw
    y = np.asarray(y, float)
    offset = np.asarray(offset, float)
    b = np.zeros(p) if beta0 is None else beta0.copy()
    if pen is None:
        pen = np.full(p, 1e-3)
        pen[0] = 0.0
    f0 = _logistic_loss(b, X, y, v, offset, pen)
    for _ in range(max_iter):
        eta = np.clip(offset + X @ b, -30, 30)
        prob = 1.0 / (1.0 + np.exp(-eta))
        g = X.T @ (v * (prob - y)) + pen * b
        h = (X * (v * prob * (1 - prob))[:, None]).T @ X
        h[np.diag_indices(p)] += pen + 1e-7
        try:
            step = np.linalg.solve(h, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(h, g, rcond=None)[0]
        # damped Newton with simple backtracking
        t = 1.0
        accepted = False
        for _ls in range(8):
            bn = b - t * step
            fn = _logistic_loss(bn, X, y, v, offset, pen)
            if np.isfinite(fn) and fn <= f0 + 1e-12:
                b = bn
                f0 = fn
                accepted = True
                break
            t *= 0.5
        if not accepted:
            b = b - 0.05 * step
            f0 = _logistic_loss(b, X, y, v, offset, pen)
        if t * float(np.max(np.abs(step))) < tol:
            break
    return b


def make_scaler(tr_df, features, mkt_col="logit_mkt"):
    feats = []
    stats = {}
    for f in features:
        if f not in tr_df.columns:
            continue
        x = pd.to_numeric(tr_df[f], errors="coerce").to_numpy(float)
        if np.isfinite(x).mean() < 0.30:
            continue
        med = float(np.nanmedian(x)) if np.isfinite(x).any() else 0.0
        xi = np.where(np.isfinite(x), x, med)
        mu = float(xi.mean())
        sd = float(xi.std())
        if not np.isfinite(sd) or sd <= 1e-9:
            continue
        feats.append(f)
        stats[f] = (med, mu, sd)
    m = pd.to_numeric(tr_df[mkt_col], errors="coerce").to_numpy(float) if mkt_col in tr_df.columns else np.zeros(len(tr_df))
    m = np.where(np.isfinite(m), m, 0.0)
    stats["__mkt__"] = (0.0, float(m.mean()), float(m.std()) if m.std() > 1e-9 else 1.0)
    return feats, stats


def transform_design(df, feats, stats, mkt_col="logit_mkt"):
    n = len(df)
    X = np.empty((n, 2 + len(feats)), dtype=float)
    X[:, 0] = 1.0
    m = pd.to_numeric(df[mkt_col], errors="coerce").to_numpy(float) if mkt_col in df.columns else np.zeros(n)
    m = np.where(np.isfinite(m), m, 0.0)
    mm, ms, msd = stats["__mkt__"]
    X[:, 1] = np.clip((m - ms) / msd, -8, 8)
    for j, f in enumerate(feats):
        med, mu, sd = stats[f]
        x = pd.to_numeric(df[f], errors="coerce").to_numpy(float)
        x = np.where(np.isfinite(x), x, med)
        X[:, 2 + j] = np.clip((x - mu) / sd, -8, 8)
    # mkt_col already holds logit(market); use it directly as the fixed offset.
    offset = np.clip(m, -30.0, 30.0)
    pen = np.full(X.shape[1], 1e-3)
    pen[0] = 0.0
    pen[1] = 1e-4
    return X, offset, pen


def date_ords(values):
    return pd.to_datetime(pd.Series(values).astype(str)).to_numpy(dtype="datetime64[D]").astype(int)


# ---------------------------------------------------------------------------
# Vectorized causal exponential-decay form features
# ---------------------------------------------------------------------------
def causal_decay_for_group(ords, vals, hls=HLS):
    ords = np.asarray(ords, dtype=int)
    vals = np.asarray(vals, float)
    n = len(ords)
    out = {k: np.full(n, np.nan) for k in
           ["unif", "unif_sd"] + [f"hl{h}" for h in hls] + [f"hl{h}_sd" for h in hls]}
    ok = np.isfinite(vals)
    if ok.sum() < 1:
        return out
    o = ords[ok]
    x = vals[ok]
    order = np.argsort(o, kind="mergesort")
    o = o[order]
    x = x[order]
    om = o.max()
    idx = np.searchsorted(o, ords, side="left")
    # uniform prior
    cn = idx.astype(float)
    cx = np.concatenate([[0.0], np.cumsum(x)])
    cx2 = np.concatenate([[0.0], np.cumsum(x * x)])
    den = cn
    with np.errstate(divide="ignore", invalid="ignore"):
        m = np.where(den > 0, cx[idx] / den, np.nan)
        v = np.where(den > 0, np.maximum(cx2[idx] / den - m * m, 1e-6), np.nan)
    out["unif"] = m
    out["unif_sd"] = np.sqrt(v)
    for hl in hls:
        w = 0.5 ** ((om - o) / float(hl))
        cw = np.concatenate([[0.0], np.cumsum(w)])
        cwx = np.concatenate([[0.0], np.cumsum(w * x)])
        cwx2 = np.concatenate([[0.0], np.cumsum(w * x * x)])
        den = cw[idx]
        with np.errstate(divide="ignore", invalid="ignore"):
            m = np.where(den > 0, cwx[idx] / den, np.nan)
            v = np.where(den > 0, np.maximum(cwx2[idx] / den - m * m, 1e-6), np.nan)
        out[f"hl{hl}"] = m
        out[f"hl{hl}_sd"] = np.sqrt(v)
    return out


def compute_game_form(df, group_cols, date_col, value_col, hls=HLS):
    """Attach causal decay form columns to each row of a game-log frame."""
    d = df.copy()
    d["_ord"] = date_ords(d[date_col])
    res = {c: np.full(len(d), np.nan) for c in
           ["unif", "unif_sd"] + [f"hl{h}" for h in hls] + [f"hl{h}_sd" for h in hls]}
    for _, g in d.groupby(group_cols, sort=False):
        o = causal_decay_for_group(g["_ord"].to_numpy(), g[value_col].to_numpy(float), hls)
        idx = g.index.to_numpy()
        for k, arr in o.items():
            res[k][d.index.get_indexer(idx)] = arr
    for k, arr in res.items():
        d[k] = arr
    return d


def latest_decay_summary(df, group_cols, date_col, value_col, hls=HLS):
    """As-of future date summary (all rows strictly prior to future date)."""
    d = df.dropna(subset=[value_col]).copy()
    d["_ord"] = date_ords(d[date_col])
    rows = []
    for key, g in d.groupby(group_cols, sort=False):
        o = g["_ord"].to_numpy()
        x = g[value_col].to_numpy(float)
        om = o.max()
        rec = dict(zip(group_cols, key if isinstance(key, tuple) else (key,)))
        rec["unif"] = float(x.mean())
        rec["unif_sd"] = float(max(x.std(), 1e-3))
        for hl in hls:
            w = 0.5 ** ((om - o) / float(hl))
            sw = w.sum()
            m = float((w * x).sum() / sw)
            v = float((w * (x - m) ** 2).sum() / sw)
            rec[f"hl{hl}"] = m
            rec[f"hl{hl}_sd"] = float(max(math.sqrt(max(v, 1e-6)), 1e-3))
        rows.append(rec)
    return pd.DataFrame(rows)


def _attach_form_to_legs(legs, base, base_key_map=None, hockey_norm=False):
    """Compute causal form on base game logs then merge onto legs.

    base columns after key_map: gid, player, market, date, value
    legs: gid, entity, market, line, side
    """
    if len(base) == 0 or len(legs) == 0:
        return legs
    b = base.copy()
    b["player"] = b["player"].astype(str).str.lower()
    b = b.dropna(subset=["value"])
    b = b.sort_values(["player", "market", "_ord"] if "_ord" in b.columns else
                      ["player", "market", "date"]).reset_index(drop=True)
    b["_ord"] = date_ords(b["date"])
    # dedupe same player-game-market
    b = b.drop_duplicates(["gid", "player", "market"], keep="last").reset_index(drop=True)
    feats = ["unif", "unif_sd"] + [f"hl{h}" for h in HLS] + [f"hl{h}_sd" for h in HLS]
    mat = {f: np.full(len(b), np.nan) for f in feats}
    for _, g in b.groupby(["player", "market"], sort=False):
        o = causal_decay_for_group(g["_ord"].to_numpy(), g["value"].to_numpy(float), HLS)
        pos = b.index.get_indexer(g.index)
        for k, arr in o.items():
            mat[k][pos] = arr
    for k in feats:
        b[k] = mat[k]
    key = b[["gid", "player", "market"] + feats].copy()
    key["gid"] = key["gid"].astype(str)
    l = legs.copy()
    l["gid"] = l["gid"].astype(str)
    l["player"] = l["entity"].astype(str).str.lower()
    l["market"] = l["market"].astype(str)
    l = l.merge(key, on=["gid", "player", "market"], how="left", suffixes=("", "_base"))
    side_up = l["side"].astype(str).str.upper()
    sign = np.where(side_up == "NO", -1.0, 1.0)
    line = pd.to_numeric(l["line"], errors="coerce").to_numpy(float)
    for h in HLS:
        f = pd.to_numeric(l[f"hl{h}"], errors="coerce").to_numpy(float)
        sd = pd.to_numeric(l[f"hl{h}_sd"], errors="coerce").to_numpy(float)
        l[f"form{h}_cushion"] = sign * (f - line)
        l[f"form{h}_z"] = np.where(sd > 1e-6, sign * (f - line) / np.maximum(sd, 0.25), np.nan)
    f14 = pd.to_numeric(l["hl14"], errors="coerce").to_numpy(float)
    f30 = pd.to_numeric(l["hl30"], errors="coerce").to_numpy(float)
    f60 = pd.to_numeric(l["hl60"], errors="coerce").to_numpy(float)
    fu = pd.to_numeric(l["unif"], errors="coerce").to_numpy(float)
    l["form14_cushion"] = sign * (f14 - line)
    l["form30_cushion"] = sign * (f30 - line)
    l["form60_cushion"] = sign * (f60 - line)
    l["form14_z"] = np.where(
        pd.to_numeric(l["hl14_sd"], errors="coerce").to_numpy(float) > 1e-6,
        sign * (f14 - line) / np.maximum(
            pd.to_numeric(l["hl14_sd"], errors="coerce").to_numpy(float), 0.25), np.nan)
    l["form_shift_cushion"] = sign * (f14 - f60)
    l["form_trend_cushion"] = sign * (f14 - fu)
    l = l.drop(columns=[c for c in l.columns if c == "player" or c == "unif" or
                        c == "unif_sd" or c in [f"hl{h}" for h in HLS] or
                        c in [f"hl{h}_sd" for h in HLS] or c.endswith("_base")])
    return l


def make_f3_form_lookup(base, player_col, market_col, value_col, date_col="date", hls=HLS):
    b = base.dropna(subset=[value_col]).copy()
    b[player_col] = b[player_col].map(norm_name)
    b["market"] = b[market_col].astype(str)
    rows = []
    for (pl, mk), g in b.groupby([player_col, "market"], sort=False):
        o = date_ords(g[date_col])
        x = g[value_col].to_numpy(float)
        om = int(o.max())
        rec = {"player_n": pl, "market": mk, "unif": float(x.mean()),
               "unif_sd": float(max(x.std(), 1e-3))}
        for hl in hls:
            w = 0.5 ** ((om - o) / float(hl))
            sw = w.sum()
            m = float((w * x).sum() / sw)
            v = float((w * (x - m) ** 2).sum() / sw)
            rec[f"hl{hl}"] = m
            rec[f"hl{hl}_sd"] = float(max(math.sqrt(max(v, 1e-6)), 1e-3))
        rows.append(rec)
    return pd.DataFrame(rows)


def add_f3_form_features(frame, lookup):
    d = frame.merge(lookup, on=["player_n", "market"], how="left")
    side_no = d["side"].astype(str).str.lower() == "no"
    sign = np.where(side_no, -1.0, 1.0)
    line = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    f14 = pd.to_numeric(d.get("hl14"), errors="coerce").to_numpy(float)
    f30 = pd.to_numeric(d.get("hl30"), errors="coerce").to_numpy(float)
    f60 = pd.to_numeric(d.get("hl60"), errors="coerce").to_numpy(float)
    fu = pd.to_numeric(d.get("unif"), errors="coerce").to_numpy(float)
    sd14 = pd.to_numeric(d.get("hl14_sd"), errors="coerce").to_numpy(float)
    d["form14_cushion"] = sign * (f14 - line)
    d["form30_cushion"] = sign * (f30 - line)
    d["form60_cushion"] = sign * (f60 - line)
    d["form14_z"] = np.where(sd14 > 1e-6, sign * (f14 - line) / np.maximum(sd14, 0.25), np.nan)
    d["form_shift_cushion"] = sign * (f14 - f60)
    d["form_trend_cushion"] = sign * (f14 - fu)
    return d.drop(columns=["unif", "unif_sd", "hl14", "hl30", "hl60", "hl14_sd", "hl30_sd", "hl60_sd"],
                  errors="ignore")


# ---------------------------------------------------------------------------
# Results / F3 panel
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    ticker_meta = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if not tk:
                continue
            v = str(r.get("result", "")).lower()
            ticker_meta[tk] = r
            if v in ("yes", "no"):
                res[tk] = v
                counts[v] += 1
            elif v == "scalar":
                counts["scalar"] += 1
            else:
                counts["other"] += 1
    return res, counts, ticker_meta


def audit_f3_coverage(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq644_audit", rd)
    q = f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) legs,
           count(DISTINCT t.ticker) tickers,
           count(DISTINCT t.game_key) games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq644_audit r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    """
    g = con.execute(q).fetchdf().to_dict("records")[0]
    q2 = q.replace(
        "count(DISTINCT t.ticker||'|'||t.side) legs,",
        "upper(t.sport) sport, count(DISTINCT t.ticker||'|'||t.side) legs,")
    q2 = q2.replace("WHERE t.side", "WHERE t.side") + " GROUP BY 1 ORDER BY 1"
    # rebuild cleanly because GROUP BY position differs
    q2 = f"""
    SELECT upper(t.sport) sport, count(DISTINCT t.ticker||'|'||t.side) legs,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) dates
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq644_audit r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    GROUP BY 1 ORDER BY 1
    """
    bys = con.execute(q2).fetchdf().to_dict("records")
    return {"global": g, "by_sport": bys,
            "gate_15_dates_23k_legs": bool(g["dates"] >= 15 and g["legs"] >= 23000)}


def build_f3_panel(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq644_panel", rd)
    q = f"""
    WITH base AS (
      SELECT t.*, r.result,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res_yesno_fbq644_panel r USING(ticker)
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
        AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
            BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
            NOT IN ('11-28','11-29')
    ),
    snap AS (
      SELECT DISTINCT game_key, upper(sport) AS sport, snapshot_id, snapshot_ts_utc,
             row_number() OVER (PARTITION BY game_key, upper(sport)
                 ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) AS rn
      FROM base
    ),
    picks AS (
      SELECT game_key, sport, snapshot_id, snapshot_ts_utc FROM snap WHERE rn=1
    ),
    snaprows AS (
      SELECT t.ticker, t.side, upper(t.sport) AS sport, t.series, t.line, t.player, t.team,
             t.game_key, t.snapshot_id, t.snapshot_ts_utc, t.minutes_to_tip, t.bid, t.ask,
             0.5*(t.bid+t.ask) AS mid, t.model_p, t.yes_p_raw, t.main_line_rank,
             t.proj_minutes, t.injury_status, t.game_start_utc, t.volume, t.open_interest,
             t.yes_sub_title, t.kalshi_title,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN picks p ON t.game_key=p.game_key AND upper(t.sport)=p.sport
                  AND t.snapshot_id=p.snapshot_id AND t.snapshot_ts_utc=p.snapshot_ts_utc
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0
    )
    SELECT sr.*, r.result
    FROM snaprows sr JOIN res_yesno_fbq644_panel r USING(ticker)
    """
    df = con.execute(q).fetchdf()
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["series"] = df["series"].astype(str)
    df["y"] = (df["result"].astype(str).str.lower() == df["side"].astype(str).str.lower()).astype(float)
    for c in ["ask", "bid", "mid", "line", "model_p", "minutes_to_tip", "volume", "open_interest"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    df["date"] = df["slate_date"].astype(str).str[:10]
    df["gid"] = df["game_key"].astype(str)
    df["side_no"] = (df["side"] == "no").astype(float)
    df["logit_mkt"] = logit(df["mid"])
    df["ask_gap"] = df["ask"] - df["mid"]
    df = df.dropna(subset=["ask", "bid", "mid"]).reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Historical panel loaders (real-vig only, zero translated_main_fair)
# ---------------------------------------------------------------------------
def _pmf_over(mu, sd, line):
    mu = np.asarray(mu, float)
    sd = np.asarray(sd, float)
    line = np.asarray(line, float)
    k = np.floor(line)
    out = np.full(len(mu), np.nan)
    for i in range(len(mu)):
        m, s = mu[i], sd[i]
        if not (np.isfinite(m) and np.isfinite(s) and m > 0.02 and s > 0.02):
            continue
        var = s * s
        if var > m * 1.02:
            r = m * m / (var - m)
            p_over = float(nbinom.sf(k[i], r, r / (r + m)))
        else:
            p_over = float(poisson.sf(k[i], m))
        out[i] = p_over
    return out


def _to_num(df, exclude):
    for c in df.columns:
        if c not in exclude:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _nba_form_base(con):
    q = f"""
    SELECT gid, lower(player) AS player, date_et AS date,
           CASE market WHEN 'player_points' THEN 'pts'
                       WHEN 'player_rebounds' THEN 'reb'
                       WHEN 'player_assists' THEN 'ast'
                       WHEN 'player_threes' THEN 'tpm' END AS market,
           actual AS value
    FROM read_parquet('{FS_NBA}')
    WHERE market IN ('player_points','player_rebounds','player_assists','player_threes')
    """
    b = con.execute(q).fetchdf()
    b["gid"] = b["gid"].astype(str)
    b["value"] = pd.to_numeric(b["value"], errors="coerce")
    return b


def _nhl_form_base(con):
    q = f"""
    SELECT DISTINCT gid, lower(player) AS player, market, date, actual AS value
    FROM read_parquet('{FS_NHL_C}')
    WHERE market IN ('player_points','player_shots_on_goal')
    """
    b = con.execute(q).fetchdf()
    b["gid"] = b["gid"].astype(str)
    b["value"] = pd.to_numeric(b["value"], errors="coerce")
    return b


def _nfl_form_base(con):
    q = f"""
    SELECT gid, lower(player_name) AS player, date,
           receptions, receiving_yards, rushing_yards
    FROM read_parquet('{FS_NFL_D}')
    """
    b = con.execute(q).fetchdf()
    b["gid"] = b["gid"].astype(str)
    b["date"] = pd.to_datetime(b["date"]).dt.strftime("%Y-%m-%d")
    out = []
    for mk, col in [("player_receptions", "receptions"),
                    ("player_reception_yds", "receiving_yards"),
                    ("player_rush_yds", "rushing_yards")]:
        x = b[["gid", "player", "date"]].copy()
        x["market"] = mk
        x["value"] = pd.to_numeric(b[col], errors="coerce")
        out.append(x)
    return pd.concat(out, ignore_index=True)


def _ncaab_game_form(con):
    q = f"""
    SELECT game_id, game_day, home_id, away_id, home_score, away_score
    FROM read_parquet('{FS_NCAAB}')
    WHERE final AND home_score IS NOT NULL AND away_score IS NOT NULL
    """
    g = con.execute(q).fetchdf()
    g["game_id"] = g["game_id"].astype(str)
    g["date"] = g["game_day"].astype(str).str[:10]
    g["home_id"] = g["home_id"].astype(str)
    g["away_id"] = g["away_id"].astype(str)
    frames = []
    for side in ["home", "away"]:
        tid = g[f"{side}_id"]
        sc = g[f"{side}_score"]
        oc = g[f"away_score"] if side == "home" else g["home_score"]
        x = pd.DataFrame({"game_id": g["game_id"], "date": g["date"],
                          "team": tid, "margin": sc - oc, "total": sc + oc,
                          "side": side})
        frames.append(x)
    tg = pd.concat(frames, ignore_index=True)
    tg = tg.sort_values(["team", "date"]).reset_index(drop=True)
    tg["_ord"] = date_ords(tg["date"])
    out_cols = {}
    for valcol in ["margin", "total"]:
        for stat in ["unif"] + [f"hl{h}" for h in HLS]:
            out_cols[f"{valcol}_{stat}"] = np.full(len(tg), np.nan)
    for _, sub in tg.groupby("team", sort=False):
        for valcol in ["margin", "total"]:
            res = causal_decay_for_group(sub["_ord"].to_numpy(), sub[valcol].to_numpy(float), HLS)
            for k, arr in res.items():
                if k.endswith("_sd"):
                    continue
                out_cols[f"{valcol}_{k}"][sub.index.to_numpy()] = arr
    for k, arr in out_cols.items():
        tg[k] = arr
    stat_cols = [f"margin_{s}" for s in ["unif"] + [f"hl{h}" for h in HLS]] + \
                [f"total_{s}" for s in ["unif"] + [f"hl{h}" for h in HLS]]
    home = tg[tg["side"] == "home"][["game_id"] + stat_cols].copy()
    away = tg[tg["side"] == "away"][["game_id"] + stat_cols].copy()
    home.columns = ["game_id"] + [f"home_{c}" for c in stat_cols]
    away.columns = ["game_id"] + [f"away_{c}" for c in stat_cols]
    mg = home.merge(away, on="game_id", how="inner")
    return mg


def load_hist_nba(con):
    q = f"""
    SELECT l.leg_id, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit,
           l.f_mean, l.f_sd, l.f_min_mean, l.f_min_sd, l.f_pct_min24, l.f_pct_min20,
           l.f_prior_over, l.f_rest_days, l.f_b2b, l.f_three_in_four, l.f_travel,
           l.f_tz, l.f_opp_b2b, l.f_pace, l.f_dvp, l.f_blowout_rate, l.f_n_prior,
           l.f_ewm5_stat, l.f_ewm5_usage, l.f_alt_line, l.f_line_vs_modal,
           b.mean_stat, b.sd_stat, b.min_mean, b.min_sd, b.pct_min24, b.pct_min20,
           b.p_min_lt24, b.p_min_lt20, b.prior_over_main, b.rest_days AS b_rest_days,
           b.b2b AS b_b2b, b.three_in_four AS b_three_in_four, b.four_in_six,
           b.travel_miles, b.tz_shift, b.opp_b2b AS b_opp_b2b, b.rest_adv, b.p_pf36,
           b.home, b.nbooks_all, b.open_lead, b.max_span, b.has_move,
           b.prior_hit_yes_1, b.prior_miss_yes_1, b.prior_hit_yes_2, b.prior_hit_yes_3,
           b.z_alt_yes_1, b.z_alt_no_1, b.p_implied_yes_1, b.p_implied_no_1,
           b.alt_line_yes_1, b.alt_line_no_1, b.p_implied_yes_2, b.alt_line_yes_2,
           b.blowout_proxy, b.blowout_sens, b.blowout_rate_prior, b.t_pace, b.ot_pace,
           b.t_net_rtg, b.ot_net_rtg, b.t_blowout_game, b.t_garbage_game,
           b.dvp_posg_pts, b.dvp_posg_reb, b.dvp_posg_ast, b.dvp_posg_tpm,
           b.rating_home, b.rating_away, b.opp_rest_days, b.dvp_stat
    FROM read_parquet('{LEGS}') l
    LEFT JOIN (
        SELECT gid, lower(player) AS player,
               CASE market WHEN 'player_points' THEN 'pts'
                           WHEN 'player_rebounds' THEN 'reb'
                           WHEN 'player_assists' THEN 'ast'
                           WHEN 'player_threes' THEN 'tpm' END AS mk,
               line, mean_stat, sd_stat, min_mean, min_sd, pct_min24, pct_min20,
               p_min_lt24, p_min_lt20, prior_over_main, rest_days, b2b, three_in_four,
               four_in_six, travel_miles, tz_shift, opp_b2b, rest_adv, p_pf36, home,
               nbooks_all, open_lead, max_span, has_move, prior_hit_yes_1,
               prior_miss_yes_1, prior_hit_yes_2, prior_hit_yes_3, z_alt_yes_1,
               z_alt_no_1, p_implied_yes_1, p_implied_no_1, alt_line_yes_1,
               alt_line_no_1, p_implied_yes_2, alt_line_yes_2, blowout_proxy,
               blowout_sens, blowout_rate_prior, t_pace, ot_pace, t_net_rtg, ot_net_rtg,
               t_blowout_game, t_garbage_game, dvp_posg_pts, dvp_posg_reb, dvp_posg_ast,
               dvp_posg_tpm, rating_home, rating_away, opp_rest_days, dvp_stat
        FROM read_parquet('{FS_NBA}')
    ) b ON CAST(l.gid AS VARCHAR)=CAST(b.gid AS VARCHAR) AND lower(l.entity)=b.player
       AND l.market=b.mk AND l.line=b.line
    WHERE l.sport='NBA' AND l.price_source='consensus_main'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    df = _to_num(df, {"leg_id", "season", "date", "gid", "entity", "market", "side"})
    df = df[df["fair"].between(1e-6, 1 - 1e-6) & df["ask"].between(1e-6, 1 - 1e-6)]
    df = df.dropna(subset=["fair", "ask", "line", "hit"]).reset_index(drop=True)
    df["y"] = df["hit"].astype(float)
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    side_up = df["side"].astype(str).str.upper()
    sign = np.where(side_up == "NO", -1.0, 1.0)
    df["side_no"] = (side_up == "NO").astype(float)
    df["logit_mkt"] = logit(df["fair"])
    mean = df["mean_stat"].fillna(df["f_mean"])
    sd = df["sd_stat"].fillna(df["f_sd"])
    df["cushion_hit"] = sign * (mean - df["line"])
    df["z_hit"] = np.where(sd > 1e-6, sign * (mean - df["line"]) / sd, np.nan)
    df["min_cv"] = np.where(df["min_mean"] > 0, df["min_sd"] / df["min_mean"], np.nan)
    df["minrisk_z_hit"] = np.where(df["min_sd"] > 1e-6,
                                   sign * (df["min_mean"] - df["line"]) / df["min_sd"], np.nan)
    df["minrisk_gap"] = df["min_mean"] - mean
    prior_over = df["prior_over_main"].fillna(df["f_prior_over"])
    df["prior_hit"] = np.where(side_up == "NO", 1.0 - prior_over, prior_over)
    df["prior_gap"] = df["prior_hit"] - df["fair"]
    alt_hit_imp = np.where(side_up == "NO", df["p_implied_no_1"], df["p_implied_yes_1"])
    df["alt_implied_hit"] = alt_hit_imp
    df["alt_gap"] = alt_hit_imp - df["fair"]
    df["alt_z"] = np.where(side_up == "NO", df["z_alt_no_1"], df["z_alt_yes_1"])
    den = df["alt_line_yes_2"] - df["alt_line_yes_1"]
    slope_yes = np.where(np.abs(den) > 1e-6,
                         (df["p_implied_yes_2"] - df["p_implied_yes_1"]) / den, np.nan)
    df["ladder_slope"] = sign * slope_yes
    p_over = _pmf_over(mean, sd, df["line"])
    p_hit = np.where(side_up == "NO", 1.0 - p_over, p_over)
    df["logit_pmf"] = logit(p_hit)
    df["logit_pmf_gap"] = df["logit_pmf"] - df["logit_mkt"]
    df["blow_rate"] = df["blowout_rate_prior"].fillna(df["f_blowout_rate"])
    df["blow_z"] = df["blow_rate"] * df["z_hit"]
    df["pace_x_min"] = (df["t_pace"] / 100.0) * (df["min_mean"] / 36.0)
    b2b = df["b_b2b"].fillna(df["f_b2b"])
    tif = df["b_three_in_four"].fillna(df["f_three_in_four"])
    trv = df["travel_miles"].fillna(df["f_travel"])
    df["rest_load"] = 2.0 * b2b.fillna(0) + tif.fillna(0) + trv.fillna(0) / 1000.0
    df["b2b"] = b2b
    df["three_in_four"] = tif
    df["rest_days"] = df["b_rest_days"].fillna(df["f_rest_days"])
    df["ask_gap"] = df["ask"] - df["fair"]
    df["dvp_stat"] = df["dvp_stat"].fillna(df["f_dvp"])
    df["t_pace"] = df["t_pace"].fillna(df["f_pace"])
    df["ewm5_stat"] = df["f_ewm5_stat"]
    df["ewm5_usage"] = df["f_ewm5_usage"]
    df["n_prior"] = df["f_n_prior"]
    df["line_vs_modal"] = df["f_line_vs_modal"]
    df["is_pts"] = (df["market"] == "pts").astype(float)
    df["is_reb"] = (df["market"] == "reb").astype(float)
    df["is_ast"] = (df["market"] == "ast").astype(float)
    df["is_tpm"] = (df["market"] == "tpm").astype(float)
    # creative causal half-life player form
    base = _nba_form_base(con)
    df = _attach_form_to_legs(df, base)
    return df


NBA_CANDIDATES = [
    "logit_pmf", "logit_pmf_gap", "cushion_hit", "z_hit", "min_cv", "minrisk_z_hit",
    "minrisk_gap", "pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20", "prior_hit",
    "prior_gap", "alt_implied_hit", "alt_gap", "alt_z", "ladder_slope", "blow_z",
    "rest_load", "rest_days", "b2b", "three_in_four", "home", "nbooks_all", "open_lead",
    "max_span", "has_move", "p_pf36", "dvp_stat", "t_pace", "ot_pace", "t_net_rtg",
    "ot_net_rtg", "blowout_proxy", "blowout_sens", "blow_rate", "ewm5_stat", "ewm5_usage",
    "line_vs_modal", "pace_x_min", "is_pts", "is_reb", "is_ast", "is_tpm", "line",
    "side_no", "ask_gap",
    "form14_cushion", "form30_cushion", "form60_cushion", "form14_z",
    "form_shift_cushion", "form_trend_cushion",
]
NBA_F3_FEATURES = [
    "logit_pmf", "logit_pmf_gap", "cushion_hit", "z_hit", "min_cv", "prior_gap",
    "is_pts", "is_reb", "is_ast", "is_tpm", "line", "side_no", "ask_gap",
    "form14_cushion", "form30_cushion", "form60_cushion", "form14_z",
    "form_shift_cushion", "form_trend_cushion",
]


def load_hist_nhl(con):
    q = f"""
    SELECT l.leg_id, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit,
           l.f_toi, l.f_pp_toi, l.f_pp_share, l.f_shifts, l.f_rate_prior, l.f_rate_prior3,
           l.f_toi_trend, l.f_backup, l.f_close_ml, l.f_close_tot, l.f_team_gf10,
           l.f_team_ga10, l.f_opp_team_gf10, l.f_opp_team_ga10, l.f_rest, l.f_b2b,
           l.f_three_in_four,
           c.pos_D, c.home, c.pp_unit_share_prior, c.pp_unit_prior,
           c.point_rate60_prior, c.point_rate60_prior3, c.sog_rate60_prior,
           c.sog_rate60_prior3, c.goal_rate60_prior, c.assist_rate60_prior, c.ppg_prior,
           c.toi_prior, c.pp_share_prior, c.toi_trend AS c_toi_trend,
           c.pp_share_trend AS c_pp_share_trend, c.pdo10, c.sh10, c.shot_minus_goal,
           c.ppg_for, c.ppg_against, c.travel_km, c.n_prior, c.backup AS c_backup,
           c.b2b AS c_b2b, c.rest AS c_rest, c.three_in_four AS c_three_in_four,
           c.close_p_ml AS c_close_p_ml, c.close_tot AS c_close_tot,
           c.team_gf10 AS c_team_gf10, c.team_ga10 AS c_team_ga10,
           c.opp_team_gf10 AS c_opp_team_gf10, c.opp_team_ga10 AS c_opp_team_ga10
    FROM read_parquet('{LEGS}') l
    LEFT JOIN (
        SELECT gid, lower(player) AS player, market, line, season,
               pos_D, home, pp_unit_share_prior, pp_unit_prior, point_rate60_prior,
               point_rate60_prior3, sog_rate60_prior, sog_rate60_prior3,
               goal_rate60_prior, assist_rate60_prior, ppg_prior, toi_prior,
               pp_share_prior, toi_trend, pp_share_trend, pdo10, sh10, shot_minus_goal,
               ppg_for, ppg_against, travel_km, n_prior, backup, b2b, rest,
               three_in_four, close_p_ml, close_tot, team_gf10, team_ga10,
               opp_team_gf10, opp_team_ga10
        FROM read_parquet('{FS_NHL_C}')
    ) c ON CAST(l.gid AS VARCHAR)=CAST(c.gid AS VARCHAR) AND lower(l.entity)=c.player
       AND l.market=c.market AND l.line=c.line AND l.season=c.season
    WHERE l.sport='NHL' AND l.price_source='book_contract'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    df = _to_num(df, {"leg_id", "season", "date", "gid", "entity", "market", "side"})
    df = df[df["fair"].between(1e-6, 1 - 1e-6) & df["ask"].between(1e-6, 1 - 1e-6)]
    df = df.dropna(subset=["fair", "ask", "line", "hit"]).reset_index(drop=True)
    df["y"] = df["hit"].astype(float)
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    side_up = df["side"].astype(str).str.upper()
    sign = np.where(side_up == "NO", -1.0, 1.0)
    df["side_no"] = (side_up == "NO").astype(float)
    df["logit_mkt"] = logit(df["fair"])
    is_sog = df["market"].str.contains("shot", case=False, na=False)
    rate_prior = np.where(is_sog, df["sog_rate60_prior"], df["point_rate60_prior"])
    rate_prior = np.where(np.isfinite(rate_prior), rate_prior, df["f_rate_prior"])
    rate3 = np.where(is_sog, df["sog_rate60_prior3"], df["point_rate60_prior3"])
    rate3 = np.where(np.isfinite(rate3), rate3, df["f_rate_prior3"])
    toi = df["toi_prior"].fillna(df["f_toi"])
    df["rate_prior"] = rate_prior
    df["rate_prior3"] = rate3
    df["rate_gap"] = rate_prior - rate3
    mu = rate_prior * toi / 60.0
    df["mu"] = mu
    df["cushion_hit"] = sign * (mu - df["line"])
    df["z_hit"] = np.where(mu > 1e-6, sign * (mu - df["line"]) / np.sqrt(np.maximum(mu, 0.25)), np.nan)
    k = np.floor(df["line"].to_numpy(float))
    p_over = np.full(len(df), np.nan)
    mu_arr = mu.to_numpy(float)
    for i in range(len(df)):
        m = mu_arr[i]
        if not (np.isfinite(m) and m > 0.02):
            continue
        p_over[i] = float(poisson.sf(k[i], m))
    p_hit = np.where(side_up == "NO", 1.0 - p_over, p_over)
    df["logit_pmf"] = logit(p_hit)
    df["logit_pmf_gap"] = df["logit_pmf"] - df["logit_mkt"]
    toi_prior = df["toi_prior"].fillna(df["f_toi"])
    pp_share = df["pp_share_prior"].fillna(df["f_pp_share"])
    df["toi_load"] = toi_prior * pp_share
    team_gf = df["c_team_gf10"].fillna(df["f_team_gf10"])
    team_ga = df["c_team_ga10"].fillna(df["f_team_ga10"])
    opp_gf = df["c_opp_team_gf10"].fillna(df["f_opp_team_gf10"])
    opp_ga = df["c_opp_team_ga10"].fillna(df["f_opp_team_ga10"])
    df["team_diff"] = (team_gf - team_ga) - (opp_gf - opp_ga)
    df["team_gf10"] = team_gf
    df["team_ga10"] = team_ga
    df["opp_team_gf10"] = opp_gf
    df["opp_team_ga10"] = opp_ga
    df["close_ml"] = df["c_close_p_ml"].fillna(df["f_close_ml"])
    df["close_tot"] = df["c_close_tot"].fillna(df["f_close_tot"])
    df["backup"] = df["c_backup"].fillna(df["f_backup"])
    df["rest"] = df["c_rest"].fillna(df["f_rest"])
    df["b2b"] = df["c_b2b"].fillna(df["f_b2b"])
    df["three_in_four"] = df["c_three_in_four"].fillna(df["f_three_in_four"])
    df["toi_trend"] = df["c_toi_trend"].fillna(df["f_toi_trend"])
    df["pp_share_trend"] = df["c_pp_share_trend"]
    df["pp_share_prior"] = pp_share
    df["toi_prior"] = toi_prior
    df["ask_gap"] = df["ask"] - df["fair"]
    base = _nhl_form_base(con)
    df = _attach_form_to_legs(df, base)
    return df


NHL_CANDIDATES = [
    "mu", "cushion_hit", "z_hit", "logit_pmf", "logit_pmf_gap", "toi_load", "team_diff",
    "rate_gap", "rate_prior", "rate_prior3", "pp_unit_share_prior", "pp_unit_prior",
    "ppg_prior", "toi_prior", "pp_share_prior", "toi_trend", "pp_share_trend",
    "goal_rate60_prior", "assist_rate60_prior", "pdo10", "sh10", "shot_minus_goal",
    "ppg_for", "ppg_against", "backup", "rest", "b2b", "three_in_four", "close_ml",
    "close_tot", "team_gf10", "team_ga10", "opp_team_gf10", "opp_team_ga10",
    "travel_km", "home", "pos_D", "line", "side_no", "ask_gap",
    "form14_cushion", "form30_cushion", "form60_cushion", "form14_z",
    "form_shift_cushion", "form_trend_cushion",
]
NHL_F3_FEATURES = [
    "logit_pmf", "logit_pmf_gap", "cushion_hit", "z_hit", "rate_gap", "rate_prior",
    "rate_prior3", "toi_load", "team_diff", "pp_unit_share_prior", "ppg_prior",
    "toi_prior", "pp_share_prior", "toi_trend", "pp_share_trend", "backup", "rest",
    "b2b", "three_in_four", "line", "side_no", "ask_gap",
    "form14_cushion", "form30_cushion", "form60_cushion", "form14_z",
    "form_shift_cushion", "form_trend_cushion",
]


def load_hist_nfl(con):
    q = f"""
    SELECT l.leg_id, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit,
           l.f_ewm5_stat, l.f_ewm5_usage, l.f_target_share, l.f_wopr,
           l.f_snap, l.f_spread, l.f_total, l.f_implied, l.f_abs_spread, l.f_rest,
           l.f_wind, l.f_temp, l.f_is_qb, l.f_is_rb, l.f_is_wr, l.f_is_te,
           l.f_line_vs_modal, l.f_alt_line, c.route_proxy_ewm5
    FROM read_parquet('{LEGS}') l
    LEFT JOIN (
        SELECT gid, lower(player) AS player, market, line,
               avg(route_proxy_ewm5) AS route_proxy_ewm5
        FROM read_parquet('{FS_NFL_C}')
        GROUP BY 1,2,3,4
    ) c ON CAST(l.gid AS VARCHAR)=CAST(c.gid AS VARCHAR) AND lower(l.entity)=c.player
       AND l.market=c.market AND l.line=c.line
    WHERE l.sport='NFL' AND l.price_source='book_contract'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    df = _to_num(df, {"leg_id", "season", "date", "gid", "entity", "market", "side"})
    df = df[df["fair"].between(1e-6, 1 - 1e-6) & df["ask"].between(1e-6, 1 - 1e-6)]
    df = df.dropna(subset=["fair", "ask", "line", "hit"]).reset_index(drop=True)
    df["y"] = df["hit"].astype(float)
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    side_up = df["side"].astype(str).str.upper()
    df["side_no"] = (side_up == "NO").astype(float)
    df["logit_mkt"] = logit(df["fair"])
    df["line_ewm_gap"] = df["line"] - df["f_ewm5_stat"]
    df["ewm5_stat"] = df["f_ewm5_stat"]
    df["ewm5_usage"] = df["f_ewm5_usage"]
    df["usage_gap"] = df["f_ewm5_usage"] - df["f_ewm5_stat"]
    df["target_share"] = df["f_target_share"]
    df["wopr"] = df["f_wopr"]
    df["route"] = pd.to_numeric(df["route_proxy_ewm5"], errors="coerce")
    df["snap"] = df["f_snap"]
    df["route_snap"] = df["route"] * df["f_snap"]
    df["spread"] = df["f_spread"]
    df["total"] = df["f_total"]
    df["implied"] = df["f_implied"]
    df["abs_spread"] = df["f_abs_spread"]
    df["rest"] = df["f_rest"]
    df["rest_short"] = 7.0 - df["f_rest"]
    df["wind"] = df["f_wind"]
    df["temp"] = df["f_temp"]
    df["weather_load"] = (df["f_wind"] ** 2) / 100.0 + np.where(df["f_temp"] < 32, 1.0, 0.0)
    df["is_qb"] = df["f_is_qb"]
    df["is_rb"] = df["f_is_rb"]
    df["is_wr"] = df["f_is_wr"]
    df["is_te"] = df["f_is_te"]
    df["line_vs_modal"] = df["f_line_vs_modal"]
    df["alt_line"] = pd.to_numeric(df["f_alt_line"], errors="coerce")
    df["alt_gap"] = df["alt_line"] - df["line"]
    df["spread_total"] = df["f_abs_spread"] * df["f_total"] / 100.0
    df["implied_vs_spread"] = df["f_implied"] - df["f_total"] / 2.0
    df["ask_gap"] = df["ask"] - df["fair"]
    base = _nfl_form_base(con)
    df = _attach_form_to_legs(df, base)
    return df


NFL_CANDIDATES = [
    "line_ewm_gap", "ewm5_stat", "ewm5_usage", "usage_gap", "target_share", "wopr",
    "route", "snap", "route_snap", "spread", "total", "implied", "abs_spread", "rest",
    "rest_short", "wind", "temp", "weather_load", "is_qb", "is_rb", "is_wr", "is_te",
    "line_vs_modal", "spread_total", "implied_vs_spread", "line",
    "side_no", "ask_gap",
    "form14_cushion", "form30_cushion", "form60_cushion", "form14_z",
    "form_shift_cushion", "form_trend_cushion",
]


def load_hist_ncaab(con):
    q = f"""
    SELECT l.leg_id, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit, l.f_p_model, l.f_p_market, l.f_early, l.f_min_games,
           l.f_tempo, l.f_pred_tempo, l.f_neutral, l.f_is_conf, l.f_home_games,
           l.f_away_games, l.f_home_cont, l.f_away_cont, l.f_alt_line
    FROM read_parquet('{LEGS}') l
    WHERE l.sport='NCAAB' AND l.price_source='book_game_contract'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    df = _to_num(df, {"leg_id", "season", "date", "gid", "entity", "market", "side"})
    df = df[df["fair"].between(1e-6, 1 - 1e-6) & df["ask"].between(1e-6, 1 - 1e-6)]
    df = df.dropna(subset=["fair", "ask", "line", "hit"]).reset_index(drop=True)
    df["y"] = df["hit"].astype(float)
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    side_up = df["side"].astype(str).str.upper()
    df["side_no"] = (side_up == "NO").astype(float)
    df["logit_mkt"] = logit(df["fair"])
    df["line_abs"] = np.abs(df["line"])
    df["ask_gap"] = df["ask"] - df["fair"]
    df["model_gap"] = df["f_p_model"] - df["fair"]
    df["logit_model_gap"] = logit(df["f_p_model"]) - df["logit_mkt"]
    df["tempo_gap"] = np.nan
    df["tempo"] = np.nan
    df["pred_tempo"] = df["f_pred_tempo"]
    df["games_load"] = df["f_home_games"].fillna(0) + df["f_away_games"].fillna(0)
    df["cont_mean"] = 0.5 * (df["f_home_cont"] + df["f_away_cont"])
    df["cont_diff"] = df["f_home_cont"] - df["f_away_cont"]
    df["early"] = df["f_early"]
    df["min_games"] = df["f_min_games"]
    df["neutral"] = df["f_neutral"]
    df["is_conf"] = df["f_is_conf"]
    df["alt_gap"] = df["f_alt_line"] - df["line"]
    df["is_total"] = (df["market"] == "total").astype(float)
    df["is_spread"] = (df["market"] == "spread").astype(float)
    df["is_ml"] = (df["market"] == "moneyline").astype(float)
    # creative team-form causal features from game results
    mg = _ncaab_game_form(con)
    mg["gid"] = mg["game_id"].astype(str)
    d = df.merge(mg.drop(columns=["game_id"]), on="gid", how="left")
    orient = d["entity"].astype(str).str.split("|").str[-1]
    dir_ = np.where(orient == "home_or_over", 1.0, -1.0)
    side_sign = np.where(d["side_no"].to_numpy() == 1.0, -1.0, 1.0)
    sdir = side_sign * dir_
    line = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    is_total = d["is_total"].to_numpy(float)
    is_spread = d["is_spread"].to_numpy(float)
    is_ml = d["is_ml"].to_numpy(float)
    for tag in ["unif"] + [f"hl{h}" for h in HLS]:
        hm = pd.to_numeric(d[f"home_margin_{tag}"], errors="coerce").to_numpy(float)
        am = pd.to_numeric(d[f"away_margin_{tag}"], errors="coerce").to_numpy(float)
        ht = pd.to_numeric(d[f"home_total_{tag}"], errors="coerce").to_numpy(float)
        at = pd.to_numeric(d[f"away_total_{tag}"], errors="coerce").to_numpy(float)
        mdiff = hm - am
        tmean = np.where(np.isfinite(ht) & np.isfinite(at), 0.5 * (ht + at), np.nan)
        cushion = np.where(is_total > 0, sdir * (tmean - line),
                           np.where(is_spread > 0, sdir * (mdiff + line),
                                    sdir * mdiff))
        d[f"team_form_cushion_{tag}"] = cushion
        d[f"team_form_margin_{tag}"] = sdir * mdiff
        d[f"team_form_total_{tag}"] = sdir * tmean
    d["team_form_shift_cushion"] = d["team_form_cushion_hl14"] - d["team_form_cushion_hl60"]
    d["team_form_trend_cushion"] = d["team_form_cushion_hl14"] - d["team_form_cushion_unif"]
    return d


NCAAB_CANDIDATES = [
    "logit_model_gap", "model_gap", "pred_tempo", "games_load",
    "cont_mean", "cont_diff", "early", "min_games", "neutral", "is_conf", "alt_gap",
    "line", "line_abs", "side_no", "ask_gap", "is_total", "is_spread", "is_ml",
    "team_form_cushion_hl14", "team_form_cushion_hl30", "team_form_cushion_hl60",
    "team_form_cushion_unif", "team_form_shift_cushion", "team_form_trend_cushion",
]
NCAAB_F3_FEATURES = [
    "line", "line_abs", "side_no", "ask_gap", "is_total", "is_spread", "is_ml",
]


# ---------------------------------------------------------------------------
# F3 feature builders
# ---------------------------------------------------------------------------
def build_nba_player_prior(con):
    q = f"""
    SELECT lower(player) AS player,
           CASE market WHEN 'player_points' THEN 'pts'
                       WHEN 'player_rebounds' THEN 'reb'
                       WHEN 'player_assists' THEN 'ast'
                       WHEN 'player_threes' THEN 'tpm' END AS mk,
           avg(mean_stat) AS mean_stat, avg(sd_stat) AS sd_stat,
           avg(min_mean) AS min_mean, avg(min_sd) AS min_sd,
           avg(pct_min24) AS pct_min24, avg(pct_min20) AS pct_min20,
           avg(p_min_lt24) AS p_min_lt24, avg(p_min_lt20) AS p_min_lt20,
           avg(prior_over_main) AS prior_over_main,
           avg(blowout_rate_prior) AS blow_rate, avg(t_pace) AS t_pace,
           avg(dvp_stat) AS dvp_stat, avg(prior_hit_yes_1) AS prior_hit_yes_1,
           avg(prior_miss_yes_1) AS prior_miss_yes_1, count(*) AS n_prior_rows
    FROM read_parquet('{FS_NBA}')
    WHERE season='2025-26'
    GROUP BY 1, 2
    """
    df = con.execute(q).fetchdf()
    df["player_n"] = df["player"].map(norm_name)
    df["mk"] = df["mk"].astype(str)
    return df.drop(columns=["player"])


def build_nhl_player_prior(con):
    q = f"""
    SELECT lower(player) AS player,
           avg(pp_unit_share_prior) AS pp_unit_share_prior,
           avg(pp_unit_prior) AS pp_unit_prior, avg(ppg_prior) AS ppg_prior,
           avg(toi_prior) AS toi_prior, avg(pp_share_prior) AS pp_share_prior,
           avg(toi_trend) AS toi_trend, avg(pp_share_trend) AS pp_share_trend,
           avg(point_rate60_prior) AS point_rate60_prior,
           avg(point_rate60_prior3) AS point_rate60_prior3,
           avg(goal_rate60_prior) AS goal_rate60_prior,
           avg(assist_rate60_prior) AS assist_rate60_prior,
           avg(pdo10) AS pdo10, avg(sh10) AS sh10,
           avg(shot_minus_goal) AS shot_minus_goal, avg(ppg_for) AS ppg_for,
           avg(ppg_against) AS ppg_against, avg(backup) AS backup,
           avg(rest) AS rest, avg(b2b) AS b2b, avg(three_in_four) AS three_in_four,
           avg(close_p_ml) AS close_ml, avg(close_tot) AS close_tot,
           avg(team_gf10) AS team_gf10, avg(team_ga10) AS team_ga10,
           avg(opp_team_gf10) AS opp_team_gf10, avg(opp_team_ga10) AS opp_team_ga10,
           avg(travel_km) AS travel_km, avg(home) AS home, avg(pos_D) AS pos_D,
           count(*) AS n_prior_rows
    FROM read_parquet('{FS_NHL_C}')
    WHERE season='2025-26' AND market='player_points'
    GROUP BY 1
    """
    df = con.execute(q).fetchdf()
    df["player_n"] = df["player"].map(norm_name)
    return df.drop(columns=["player"])


def prepare_f3_nba(f3, con):
    pri = build_nba_player_prior(con)
    nba = f3[(f3["sport"] == "NBA") & f3["series"].isin(list(SERIES_TO_NBA_MK)) &
             f3["player"].notna()].copy()
    nba["player_n"] = nba["player"].map(norm_name)
    nba["mk"] = nba["series"].map(SERIES_TO_NBA_MK)
    nba = nba.merge(pri, on=["player_n", "mk"], how="left")
    # form lookup from all nba base games (max date 2026-04 < Dec-2026 F3 dates)
    base = _nba_form_base(con)
    lookup = make_f3_form_lookup(base, "player", "market", "value", date_col="date")
    nba = nba.rename(columns={"mk": "market"})
    nba = add_f3_form_features(nba, lookup)
    side_no = nba["side"] == "no"
    sign = np.where(side_no, -1.0, 1.0)
    mean = pd.to_numeric(nba["mean_stat"], errors="coerce")
    sd = pd.to_numeric(nba["sd_stat"], errors="coerce")
    line = pd.to_numeric(nba["line"], errors="coerce")
    nba["cushion_hit"] = sign * (mean - line)
    nba["z_hit"] = np.where(sd > 1e-6, sign * (mean - line) / sd, np.nan)
    nba["min_cv"] = np.where(nba["min_mean"] > 0, nba["min_sd"] / nba["min_mean"], np.nan)
    prior_over = pd.to_numeric(nba["prior_over_main"], errors="coerce")
    nba["prior_hit"] = np.where(side_no, 1.0 - prior_over, prior_over)
    nba["prior_gap"] = nba["prior_hit"] - nba["mid"]
    p_over = _pmf_over(mean, sd, line)
    p_hit = np.where(side_no, 1.0 - p_over, p_over)
    nba["logit_pmf"] = logit(p_hit)
    nba["logit_mkt"] = logit(nba["mid"])
    nba["logit_pmf_gap"] = nba["logit_pmf"] - nba["logit_mkt"]
    nba["ask_gap"] = nba["ask"] - nba["mid"]
    nba["is_pts"] = (nba["market"] == "pts").astype(float)
    nba["is_reb"] = (nba["market"] == "reb").astype(float)
    nba["is_ast"] = (nba["market"] == "ast").astype(float)
    nba["is_tpm"] = (nba["market"] == "tpm").astype(float)
    nba["side_no"] = side_no.astype(float)
    nba = nba[nba["mean_stat"].notna()].reset_index(drop=True)
    return nba


def prepare_f3_nhl(f3, con):
    pri = build_nhl_player_prior(con)
    nhl = f3[(f3["sport"] == "NHL") & (f3["series"] == "KXNHLPTS") &
             f3["player"].notna()].copy()
    nhl["player_n"] = nhl["player"].map(norm_name)
    nhl = nhl.merge(pri, on=["player_n"], how="left")
    base = _nhl_form_base(con).rename(columns={"market": "market"})
    lookup = make_f3_form_lookup(base, "player", "market", "value", date_col="date")
    nhl["market"] = "player_points"
    nhl = add_f3_form_features(nhl, lookup)
    side_no = nhl["side"] == "no"
    sign = np.where(side_no, -1.0, 1.0)
    line = pd.to_numeric(nhl["line"], errors="coerce")
    rate_prior = pd.to_numeric(nhl["point_rate60_prior"], errors="coerce")
    rate3 = pd.to_numeric(nhl["point_rate60_prior3"], errors="coerce")
    toi = pd.to_numeric(nhl["toi_prior"], errors="coerce")
    mu = rate_prior * toi / 60.0
    nhl["mu"] = mu
    nhl["cushion_hit"] = sign * (mu - line)
    nhl["z_hit"] = np.where(mu > 1e-6, sign * (mu - line) / np.sqrt(np.maximum(mu, 0.25)), np.nan)
    k = np.floor(line.to_numpy(float))
    p_over = np.full(len(nhl), np.nan)
    mu_arr = mu.to_numpy(float)
    for i in range(len(nhl)):
        m = mu_arr[i]
        if not (np.isfinite(m) and m > 0.02):
            continue
        p_over[i] = float(poisson.sf(k[i], m))
    p_hit = np.where(side_no, 1.0 - p_over, p_over)
    nhl["logit_pmf"] = logit(p_hit)
    nhl["logit_mkt"] = logit(nhl["mid"])
    nhl["logit_pmf_gap"] = nhl["logit_pmf"] - nhl["logit_mkt"]
    nhl["rate_prior"] = rate_prior
    nhl["rate_prior3"] = rate3
    nhl["rate_gap"] = rate_prior - rate3
    nhl["toi_load"] = toi * pd.to_numeric(nhl["pp_share_prior"], errors="coerce")
    team_gf = pd.to_numeric(nhl["team_gf10"], errors="coerce")
    team_ga = pd.to_numeric(nhl["team_ga10"], errors="coerce")
    opp_gf = pd.to_numeric(nhl["opp_team_gf10"], errors="coerce")
    opp_ga = pd.to_numeric(nhl["opp_team_ga10"], errors="coerce")
    nhl["team_diff"] = (team_gf - team_ga) - (opp_gf - opp_ga)
    nhl["ask_gap"] = nhl["ask"] - nhl["mid"]
    nhl["line"] = line
    nhl["side_no"] = side_no.astype(float)
    nhl = nhl[nhl["mu"].notna()].reset_index(drop=True)
    return nhl


def prepare_f3_ncaab(f3):
    d = f3[f3["sport"] == "NCAAB"].copy()
    d["market"] = d["series"].map(SERIES_TO_NCAAB_MK)
    d = d[d["market"].notna()].copy()
    line = pd.to_numeric(d["line"], errors="coerce")
    d["line"] = line
    d["line_abs"] = line.abs().fillna(0.0)
    d["side_no"] = (d["side"] == "no").astype(float)
    d["ask_gap"] = d["ask"] - d["mid"]
    d["is_total"] = (d["market"] == "total").astype(float)
    d["is_spread"] = (d["market"] == "spread").astype(float)
    d["is_ml"] = (d["market"] == "moneyline").astype(float)
    d["line"] = d["line"].fillna(0.0)
    return d.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Arm prediction engines
# ---------------------------------------------------------------------------
def predict_arms_hist(df, features, fold_tr_seasons, test_season, seed=SEED):
    """Return dict arm -> predictions aligned to test frame, plus te frame."""
    tr_seasons = list(fold_tr_seasons)
    te_all = df[df["season"] == test_season].copy()
    tr_all = df[df["season"].isin(tr_seasons)].copy()
    if len(tr_all) < MIN_N or len(te_all) < MIN_N:
        return None, None
    overlap = set(tr_all["gid"].astype(str)) & set(te_all["gid"].astype(str))
    if overlap:
        tr_all = tr_all[~tr_all["gid"].astype(str).isin(overlap)].copy()
    te = te_all.reset_index(drop=True)
    feats, stats = make_scaler(tr_all, features)
    if not feats:
        return None, None
    X_te, off_te, pen = transform_design(te, feats, stats)
    y_te = te["y"].to_numpy(float)
    # full df sorted by date for expanding windows
    df2 = df.copy()
    df2["_ord"] = date_ords(df2["date"])
    df2 = df2.sort_values("_ord", kind="mergesort").reset_index(drop=True)
    X_all, off_all, _ = transform_design(df2, feats, stats)
    y_all = df2["y"].to_numpy(float)
    ord_all = df2["_ord"].to_numpy()
    gid_all = df2["gid"].astype(str).to_numpy()
    te_ord = date_ords(te["date"])
    test_dates = np.sort(np.unique(te_ord))
    preds = {a: np.full(len(te), np.nan) for a in ARMS}

    # Static arms
    pen_use = pen.copy()
    X_tr_static, off_tr_static, _ = transform_design(tr_all, feats, stats)
    b = fast_fit(X_tr_static, tr_all["y"].to_numpy(float), np.ones(len(tr_all)),
                 off_tr_static, beta0=None, pen=pen_use)
    if b is None:
        b = np.zeros(X_te.shape[1])
    preds["STATIC_PRIOR_SEASONS"] = np.clip(sigmoid(off_te + X_te @ b), 1e-6, 1 - 1e-6)
    last_season = max(tr_seasons)
    tr_last = tr_all[tr_all["season"] == last_season]
    X_tr_last, off_tr_last, _ = transform_design(tr_last, feats, stats)
    b_last = fast_fit(X_tr_last, tr_last["y"].to_numpy(float), np.ones(len(tr_last)),
                      off_tr_last, beta0=None, pen=pen_use)
    if b_last is None:
        b_last = b.copy()
    preds["STATIC_LAST_SEASON"] = np.clip(sigmoid(off_te + X_te @ b_last), 1e-6, 1 - 1e-6)

    # Online arms
    arm_specs = {"ONLINE_UNIFORM": None, "ONLINE_HL14": 14, "ONLINE_HL30": 30, "ONLINE_HL60": 60}
    for arm, hl in arm_specs.items():
        beta = None
        p_arm = np.full(len(te), np.nan)
        for d in test_dates:
            idx_te = np.where(te_ord == d)[0]
            k = int(np.searchsorted(ord_all, d, side="left"))
            if k < 20:
                p_arm[idx_te] = np.clip(sigmoid(off_te[idx_te] + X_te[idx_te] @
                                                (beta if beta is not None else np.zeros(X_te.shape[1]))),
                                        1e-6, 1 - 1e-6)
                continue
            Xtr_d = X_all[:k]
            ytr_d = y_all[:k]
            off_d = off_all[:k]
            gid_d = gid_all[:k]
            # drop test gids (defensive; date<d already prevents)
            if len(idx_te) > 0:
                test_gids = set(te["gid"].astype(str).to_numpy()[idx_te])
                keep = ~pd.Series(gid_d).isin(test_gids).to_numpy()
                if not keep.all():
                    Xtr_d = Xtr_d[keep]
                    ytr_d = ytr_d[keep]
                    off_d = off_d[keep]
                    ord_d = ord_all[:k][keep]
                else:
                    ord_d = ord_all[:k]
            else:
                ord_d = ord_all[:k]
            if hl is None:
                w = np.ones(len(ytr_d), dtype=float)
            else:
                age = (d - ord_d).astype(float)
                w = 0.5 ** (age / float(hl))
            beta_new = fast_fit(Xtr_d, ytr_d, w, off_d, beta0=beta, pen=pen_use)
            if beta_new is not None:
                beta = beta_new
            p_arm[idx_te] = np.clip(sigmoid(off_te[idx_te] + X_te[idx_te] @ beta), 1e-6, 1 - 1e-6)
        preds[arm] = p_arm
    info = {"features_used": feats, "n_features": len(feats),
            "n_train": int(len(tr_all)), "n_test": int(len(te)),
            "train_seasons": tr_seasons, "test_season": test_season,
            "gid_overlap_removed": int(len(overlap)),
            "test_dates": int(te["date"].nunique()),
            "test_games": int(te["gid"].nunique())}
    return preds, (te, info)


def predict_arms_f3(hist, f3sport, features, seed=SEED):
    """Train static + online arms on historical rows + prior settled F3 slates."""
    hist = hist.copy()
    hist["date"] = hist["date"].astype(str).str[:10]
    f3d = f3sport.reset_index(drop=True).copy()
    f3d["date"] = f3d["date"].astype(str).str[:10]
    f3d["logit_mkt"] = logit(f3d["mid"])
    # scaler from historical rows
    feats, stats = make_scaler(hist, features)
    if not feats:
        return None, None
    X_hist, off_hist, pen = transform_design(hist, feats, stats)
    y_hist = hist["y"].to_numpy(float)
    X_f3, off_f3, _ = transform_design(f3d, feats, stats)
    y_f3 = f3d["y"].to_numpy(float)
    ord_hist = date_ords(hist["date"])
    ord_f3 = date_ords(f3d["date"])
    dates_f3 = np.sort(np.unique(ord_f3))
    # combined for online arms (historical + prior F3 settled slates)
    X_comb = np.vstack([X_hist, X_f3])
    y_comb = np.concatenate([y_hist, y_f3])
    off_comb = np.concatenate([off_hist, off_f3])
    ord_comb = np.concatenate([ord_hist, ord_f3])
    gid_comb = np.concatenate([hist["gid"].astype(str).to_numpy(),
                               f3d["gid"].astype(str).to_numpy()])
    order = np.argsort(ord_comb, kind="mergesort")
    X_comb = X_comb[order]
    y_comb = y_comb[order]
    off_comb = off_comb[order]
    ord_comb = ord_comb[order]
    gid_comb = gid_comb[order]
    preds = {a: np.full(len(f3d), np.nan) for a in ARMS}
    # static prior seasons = all historical rows
    b = fast_fit(X_hist, y_hist, np.ones(len(y_hist)), off_hist, beta0=None, pen=pen)
    if b is None:
        b = np.zeros(X_f3.shape[1])
    preds["STATIC_PRIOR_SEASONS"] = np.clip(sigmoid(off_f3 + X_f3 @ b), 1e-6, 1 - 1e-6)
    latest = "2025-26"
    hist_last = hist[hist["season"].astype(str) == latest]
    if len(hist_last) < MIN_N:
        hist_last = hist
    X_hl, off_hl, _ = transform_design(hist_last, feats, stats)
    b_last = fast_fit(X_hl, hist_last["y"].to_numpy(float), np.ones(len(hist_last)),
                      off_hl, beta0=None, pen=pen)
    if b_last is None:
        b_last = b.copy()
    preds["STATIC_LAST_SEASON"] = np.clip(sigmoid(off_f3 + X_f3 @ b_last), 1e-6, 1 - 1e-6)
    arm_specs = {"ONLINE_UNIFORM": None, "ONLINE_HL14": 14, "ONLINE_HL30": 30, "ONLINE_HL60": 60}
    for arm, hl in arm_specs.items():
        beta = None
        p_arm = np.full(len(f3d), np.nan)
        for d in dates_f3:
            idx_te = np.where(ord_f3 == d)[0]
            k = int(np.searchsorted(ord_comb, d, side="left"))
            if k < 20:
                p_arm[idx_te] = np.clip(sigmoid(off_f3[idx_te] + X_f3[idx_te] @
                                                (beta if beta is not None else np.zeros(X_f3.shape[1]))),
                                        1e-6, 1 - 1e-6)
                continue
            Xtr_d = X_comb[:k]
            ytr_d = y_comb[:k]
            off_d = off_comb[:k]
            ord_d = ord_comb[:k]
            gid_d = gid_comb[:k]
            test_gids = set(f3d["gid"].astype(str).to_numpy()[idx_te])
            keep = ~pd.Series(gid_d).isin(test_gids).to_numpy()
            if not keep.all():
                Xtr_d = Xtr_d[keep]
                ytr_d = ytr_d[keep]
                off_d = off_d[keep]
                ord_d = ord_d[keep]
            if hl is None:
                w = np.ones(len(ytr_d), dtype=float)
            else:
                w = 0.5 ** ((d - ord_d).astype(float) / float(hl))
            beta_new = fast_fit(Xtr_d, ytr_d, w, off_d, beta0=beta, pen=pen)
            if beta_new is not None:
                beta = beta_new
            p_arm[idx_te] = np.clip(sigmoid(off_f3[idx_te] + X_f3[idx_te] @ beta), 1e-6, 1 - 1e-6)
        preds[arm] = p_arm
    info = {"features_used": feats, "n_features": len(feats),
            "n_hist_train": int(len(hist)), "n_test": int(len(f3d)),
            "n_games": int(f3d["gid"].nunique()),
            "n_dates": int(f3d["date"].nunique()),
            "date_min": str(f3d["date"].min()), "date_max": str(f3d["date"].max())}
    return preds, (f3d, info)


def add_score_tests(tests, preds, te, sport, fold_or_f3, baselines, family_prefix,
                    roi_prefix, dates_ge15=False, extra_common=None):
    y = te["y"].to_numpy(float)
    ask = te["ask"].to_numpy(float)
    gids = te["gid"].astype(str).to_numpy()
    dates = te["date"].astype(str).to_numpy()
    out_models = {}
    fee = fee_arr(ask)
    cost = ask + fee
    for arm in ARMS:
        p = preds.get(arm)
        if p is None or not np.all(np.isfinite(p)):
            continue
        rec = {"n": int(len(y)), "mean_p": float(np.mean(p))}
        for base_name, base_arr in baselines.items():
            m = score_pair(y, p, base_arr, gids, dates,
                           seed=SEED + abs(hash((sport, fold_or_f3, arm, base_name))) % 9000)
            rec[f"vs_{base_name}"] = m
            fam = f"{family_prefix}_{base_name}"
            ex = {"sport": sport, "fold": fold_or_f3, "arm": arm, "baseline": base_name,
                  "delta_ll": m["delta_ll"], "p_ll": m["p_ll"]}
            if extra_common:
                ex.update(extra_common)
            add_test(tests, id=f"{family_prefix.upper()}|{sport}|{fold_or_f3}|{arm}|{base_name}|brier",
                     family=fam, hypothesis=f"beats {base_name} OOS Brier",
                     metric="brier", delta=m["delta_brier"], direction="-",
                     ci_gid=m["ci_brier_gid"], ci_date=m["ci_brier_date"],
                     p_raw=m["p_brier"], n=m["n"], extra=ex)
            add_test(tests, id=f"{family_prefix.upper()}|{sport}|{fold_or_f3}|{arm}|{base_name}|logloss",
                     family=fam, hypothesis=f"beats {base_name} OOS log-loss",
                     metric="logloss", delta=m["delta_ll"], direction="-",
                     ci_gid=m["ci_ll_gid"], ci_date=m["ci_ll_date"],
                     p_raw=m["p_ll"], n=m["n"], extra=ex)
        # ROI arms on real ask (if ask is a real quote/price; always available)
        roi_cells = []
        for thr_name, thr in [("edge0", 0.0), ("edge1c", 0.01)]:
            mask = (p - cost) >= thr
            n_take = int(mask.sum())
            cell = {"arm": arm, "threshold": thr, "n": n_take}
            if n_take >= 30:
                r = boot_roi(y[mask] - cost[mask], cost[mask], gids[mask], dates[mask],
                             seed=SEED + 850 + len(tests) + abs(hash((sport, fold_or_f3, arm, thr_name))) % 5000)
                cell.update(r)
                cell["mean_ask"] = float(ask[mask].mean())
                cell["hit_rate"] = float(y[mask].mean())
                ex = {"sport": sport, "fold": fold_or_f3, "arm": arm, "threshold": thr,
                      "dates": r["n_dates"], "dates_ge_15": bool(r["n_dates"] >= 15),
                      "mean_ask": cell["mean_ask"], "hit_rate": cell["hit_rate"]}
                if extra_common:
                    ex.update(extra_common)
                add_test(tests, id=f"{roi_prefix.upper()}|{sport}|{fold_or_f3}|{arm}|{thr_name}",
                         family=roi_prefix, hypothesis="positive net-of-fee real-ask taker ROI",
                         metric="roi_taker", delta=r["roi"], direction="+",
                         ci_gid=r["ci_roi_gid"], ci_date=r["ci_roi_date"],
                         p_raw=r["p_roi"], n=r["n"], extra=ex)
            roi_cells.append(cell)
        rec["roi_arms"] = roi_cells
        out_models[arm] = rec
    return out_models


def paired_online_vs_static(tests, preds, te, sport, fold_or_f3, prefix):
    y = te["y"].to_numpy(float)
    gids = te["gid"].astype(str).to_numpy()
    dates = te["date"].astype(str).to_numpy()
    out = {}
    for base_arm in ["STATIC_PRIOR_SEASONS", "STATIC_LAST_SEASON"]:
        if base_arm not in preds:
            continue
        for arm in ONLINE_ARMS:
            if arm not in preds:
                continue
            p_a = preds[arm]
            p_b = preds[base_arm]
            if not (np.all(np.isfinite(p_a)) and np.all(np.isfinite(p_b))):
                continue
            m = score_pair(y, p_a, p_b, gids, dates,
                           seed=SEED + abs(hash((sport, fold_or_f3, arm, base_arm))) % 7000)
            key = f"{arm}_vs_{base_arm}"
            out[key] = m
            ex = {"sport": sport, "fold": fold_or_f3, "arm": arm, "baseline_arm": base_arm,
                  "delta_brier_vs_static": m["delta_brier"],
                  "delta_ll_vs_static": m["delta_ll"]}
            add_test(tests, id=f"{prefix.upper()}|{sport}|{fold_or_f3}|{key}|brier",
                     family="online_vs_static", hypothesis="online decay/expanding beats static seasonal Brier",
                     metric="brier", delta=m["delta_brier"], direction="-",
                     ci_gid=m["ci_brier_gid"], ci_date=m["ci_brier_date"],
                     p_raw=m["p_brier"], n=m["n"], extra=ex)
            add_test(tests, id=f"{prefix.upper()}|{sport}|{fold_or_f3}|{key}|logloss",
                     family="online_vs_static", hypothesis="online decay/expanding beats static seasonal log-loss",
                     metric="logloss", delta=m["delta_ll"], direction="-",
                     ci_gid=m["ci_ll_gid"], ci_date=m["ci_ll_date"],
                     p_raw=m["p_ll"], n=m["n"], extra=ex)
    return out


# ---------------------------------------------------------------------------
# Maker simulation
# ---------------------------------------------------------------------------
def run_maker_sim(con):
    res = {"available": False}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq644", str(MAKER_SIM_PY))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        sh = sh[(sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1) &
                (sh["spread"] >= 0) & (sh["spread"] <= 0.05)].copy()
        dates = sorted(sh["slate_date"].astype(str).unique().tolist())
        arms = []
        subsets = [("ALL", sh)]
        nba = sh[sh["series"].isin(NBA_STD_SERIES)].copy()
        if len(nba):
            subsets.append(("NBA_PROPS", nba))
        for sname, sub in subsets:
            for variant, Lcol, fcol in [("bid", "L_bid", "fill_bid"),
                                        ("bid1c", "L_1c", "fill_1c"),
                                        ("mid", "L_mid", "fill_mid")]:
                cs = ms.cell_stats(sub, Lcol, fcol, B=B_BOOT,
                                   seed=SEED + abs(hash((sname, variant))) % 4000,
                                   rate=ms.FEE_MAKER_RATE)
                if cs is None:
                    continue
                pt = cs.get("point", {})
                arms.append({
                    "subset": sname, "variant": variant,
                    "n": int(pt.get("n") or 0), "n_fill": int(pt.get("n_fill") or 0),
                    "fill_rate": pt.get("fill_rate"),
                    "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                    "adverse_vs_all": pt.get("adverse_vs_all"),
                    "adverse_vs_all_ci_gid": (cs.get("ci_gid") or {}).get("adverse_vs_all"),
                    "adverse_vs_all_ci_date": (cs.get("ci_date") or {}).get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "roi_fill_ceil_ci_gid": (cs.get("ci_gid") or {}).get("roi_fill_ceil"),
                    "roi_fill_ceil_ci_date": (cs.get("ci_date") or {}).get("roi_fill_ceil"),
                    "p_roi_fill_pos": (cs.get("ci_gid") or {}).get("p_roi_fill_pos"),
                })
        res = {
            "available": True,
            "shadow_cache_rows": int(len(sh)),
            "n_shadow_dates": len(dates),
            "shadow_dates": dates,
            "date_min": dates[0] if dates else None,
            "date_max": dates[-1] if dates else None,
            "nba_props_rows": int(len(nba)),
            "arms": arms,
            "maker_claim_allowed": bool(len(dates) >= 15),
            "diagnostic_only_lt15_dates": bool(len(dates) < 15),
            "note": ("Fill-conditional maker diagnostic run via maker_fill_simulator.py on "
                     "fbq404_work/shadow_sim.parquet. Shadow cache covers 10 ET dates (<15), "
                     "so maker_claim_allowed=False; no maker ROI/EDGE claim is made."),
        }
    except Exception as e:
        res["error"] = str(e)
    return res


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp files only, deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(primary):
    fsum = {"ran": False}
    blind = None
    try:
        if primary is None or len(primary) < 50:
            fsum["reason"] = "primary slice <50"
            return fsum, blind
        WORK.mkdir(exist_ok=True)
        te = primary
        te = te[np.isfinite(te["p_model"]) & (te["p_model"] > 0) & (te["p_model"] < 1) &
                np.isfinite(te["ask"]) & (te["ask"] > 0) & (te["ask"] < 1)].copy()
        if len(te) < 50:
            fsum["reason"] = "primary slice <50 after filter"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": te["y"].astype(int).to_numpy(),
            "p_market": te["ask"].astype(float).to_numpy(),
            "p_model": te["p_model"].astype(float).to_numpy(),
            "date": te["date"].astype(str).to_numpy(),
            "gid": te["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": te["ticker"].astype(str).to_numpy(),
            "series": te["series"].astype(str).to_numpy(),
        })
        tmp_csv = WORK / "fbq644_f3_primary_preds.csv"
        outj = WORK / "fbq644_frozen_eval.json"
        pdf.to_csv(tmp_csv, index=False)
        variant = "F3_NBA_PROPS_ONLINE_HL30_T60"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq644_online_decay", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj), "--bootstrap", str(B_BOOT)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=420)
        fsum = {"ran": True, "primary_slice": "F3 NBA props ONLINE_HL30 nearest-T60 all sides",
                "n": int(len(pdf)), "dates": int(te["date"].nunique()),
                "games": int(te["gid"].nunique()), "frozen_eval_returncode": int(r.returncode)}
        if outj.exists():
            raw = json.loads(outj.read_text())
            met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "log_loss", "brier_market", "brier_skill_vs_market",
                    "ece_10bin", "roi_post_fee", "roi_post_fee_boot95_cluster",
                    "p_value_roi_post_fee_le0", "hit_rate", "date_min", "date_max"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if met.get(k) is not None}
            cpath = WORK / "fbq644_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = [sys.executable, str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=420)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "code": br.returncode,
                    "stdout": br.stdout[-500:], "stderr": br.stderr[-300:]}
            except Exception:
                bj = {"result": "UNPARSED", "code": br.returncode}
            for k in list(bj.keys()):
                if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                    bj.pop(k, None)
            blind = bj
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        try:
            if WORK.exists():
                for p in WORK.iterdir():
                    try:
                        p.unlink()
                    except Exception:
                        pass
                WORK.rmdir()
        except Exception:
            pass
    log("  frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"starting {STUDY}")
    # NO-OVERWRITE GUARD
    for p in [OUT_JSON, OUT_MD, HERE / (STEM + ".py")]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")
    con = duckdb.connect()
    con.execute("set threads=1")
    con.execute("set memory_limit='2GB'")

    res_map, res_counts, ticker_meta = load_results_map()
    log(f"results map: {res_counts}")
    f3_cov = audit_f3_coverage(con, res_map)
    log(f"F3 coverage: {f3_cov['global']} gate={f3_cov['gate_15_dates_23k_legs']}")

    scalar_info = {"results_scalar_rows": res_counts.get("scalar", 0)}
    try:
        sv = [json.loads(l) for l in open(RESULTS_SV) if l.strip()]
        scalar_info["results_scalar_sv_rows"] = len(sv)
        scalar_info["dnp_confirmed"] = sum(
            1 for r in sv if "dnp" in json.dumps(r).lower() or "did not play" in json.dumps(r).lower())
    except Exception as e:
        scalar_info["err"] = str(e)

    tmf_n = 0
    try:
        tmf_n = int(con.execute(
            f"select count(*) from read_parquet('{LEGS}') where price_source='translated_main_fair'"
        ).fetchall()[0][0])
    except Exception:
        pass
    log(f"translated_main_fair audit rows={tmf_n} (used=0)")

    f3 = build_f3_panel(con, res_map)
    log(f"F3 nearest-T60 panel rows={len(f3)} games={f3['gid'].nunique()} dates={f3['date'].nunique()} "
        f"by_sport={f3.groupby('sport').size().to_dict()}")

    tests = []
    out = {
        "study_id": STUDY,
        "coverage": {
            "results_counts": res_counts,
            "scalar_dnp": scalar_info,
            "translated_main_fair_rows_audited": int(tmf_n),
            "translated_main_fair_rows_used": 0,
            "kalshi_mid_available_f1f2": False,
            "kalshi_mid_note": ("Local historical real-vig legs carry close fair only; "
                                "quote_time_log Kalshi mid starts 2026-12-03."),
            "f3_quote_time_log": f3_cov,
        },
        "historical": {},
        "f3_models": {},
        "f3_panel": {
            "rows": int(len(f3)),
            "games": int(f3["gid"].nunique()),
            "dates": int(f3["date"].nunique()),
            "by_sport": {k: int(v) for k, v in f3.groupby("sport").size().items()},
            "series_count": int(f3["series"].nunique()),
        },
    }

    f3_sport_cfg = {
        "NBA": (load_hist_nba, NBA_CANDIDATES, NBA_F3_FEATURES, prepare_f3_nba, "2025-26"),
        "NHL": (load_hist_nhl, NHL_CANDIDATES, NHL_F3_FEATURES, prepare_f3_nhl, "2025-26"),
        "NFL": (load_hist_nfl, NFL_CANDIDATES, None, None, "2025-26"),
        "NCAAB": (load_hist_ncaab, NCAAB_CANDIDATES, NCAAB_F3_FEATURES,
                  lambda d, c: prepare_f3_ncaab(d), "2025-26"),
    }
    folds_cfg = {
        "NBA": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
        "NHL": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
        "NFL": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
        "NCAAB": [("F2", ["2024-25"], "2025-26")],
    }

    primary_frame = None
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        loader, cand, f3feat, f3prep, latest_season = f3_sport_cfg[sport]
        log(f"loading historical {sport} ...")
        panel = loader(con)
        log(f"  {sport} panel rows={len(panel)} seasons={sorted(panel['season'].astype(str).unique().tolist())}")
        sd = {
            "rows": int(len(panel)),
            "games": int(panel["gid"].nunique()) if len(panel) else 0,
            "seasons": sorted(panel["season"].astype(str).unique().tolist()) if len(panel) else [],
            "date_range": [str(panel["date"].min()), str(panel["date"].max())] if len(panel) else None,
            "folds": {},
            "kalshi_mid_available_f1f2": False,
        }
        out["historical"][sport] = sd
        for fname, tr_seasons, te_season in folds_cfg[sport]:
            if len(panel) == 0:
                sd["folds"][fname] = {"available": False, "reason": "empty panel"}
                continue
            log(f"  hist {sport} {fname}: train={tr_seasons} test={te_season}")
            preds, info_pair = predict_arms_hist(panel, cand, tr_seasons, te_season)
            if preds is None:
                sd["folds"][fname] = {"available": False, "reason": "insufficient rows"}
                continue
            te, info = info_pair
            baselines = {"B1_market_close": te["fair"].to_numpy(float)}
            models = add_score_tests(tests, preds, te, sport, fname, baselines,
                                     "hist_f1f2", "hist_roi")
            ovs = paired_online_vs_static(tests, preds, te, sport, fname, "online_vs_static")
            sd["folds"][fname] = {
                "available": True, **info, "models": models,
                "online_vs_static": ovs,
            }
            log(f"    {sport} {fname}: test n={len(te)} feats={info['n_features']} "
                f"models={len(models)}")

        # F3 evaluation for sports with real Kalshi markets
        if f3feat is not None and len(panel) > 0:
            log(f"  F3 {sport} feature prep ...")
            if sport == "NBA":
                f3sp = f3prep(f3, con)
            elif sport == "NHL":
                f3sp = f3prep(f3, con)
            else:
                f3sp = f3prep(f3, con)
            log(f"    F3 {sport} rows={len(f3sp)} dates={f3sp['date'].nunique() if len(f3sp) else 0}")
            if len(f3sp) >= MIN_N:
                preds3, info_pair3 = predict_arms_f3(panel, f3sp, f3feat)
                if preds3 is not None:
                    te3, info3 = info_pair3
                    baselines3 = {"Kalshi_mid": te3["mid"].to_numpy(float),
                                  "B1_real_ask": te3["ask"].to_numpy(float)}
                    models3 = add_score_tests(tests, preds3, te3, sport, "F3", baselines3,
                                              "f3_score", "f3_roi")
                    ovs3 = paired_online_vs_static(tests, preds3, te3, sport, "F3",
                                                   "online_vs_static_f3")
                    out["f3_models"][sport] = {**info3, "models": models3,
                                               "online_vs_static": ovs3}
                    if sport == "NBA" and "ONLINE_HL30" in preds3:
                        primary_frame = te3.assign(p_model=preds3["ONLINE_HL30"]).copy()
                    log(f"    F3 {sport} models={len(models3)} dates={info3['n_dates']}")
        del panel
        gc.collect()

    maker = run_maker_sim(con)
    out["maker_sim"] = maker
    log(f"maker sim available={maker.get('available')} dates={maker.get('n_shadow_dates')}")

    fe, blind = run_frozen_eval(primary_frame)
    out["frozen_evaluator"] = fe
    out["blind_recompute"] = blind

    apply_multiplicity(tests)
    out["formal_tests"] = tests
    valid = [t for t in tests if t.get("p_raw") is not None and np.isfinite(float(t["p_raw"]))]
    out["multiplicity"] = {
        "n_tests": len(tests),
        "n_tested": len(valid),
        "n_pass_bh": sum(1 for t in valid if t.get("pass_bh")),
        "n_pass_holm": sum(1 for t in valid if t.get("pass_holm")),
        "families": sorted(set(t.get("family", "") for t in tests)),
    }

    def test_by_id(tid):
        return next((t for t in valid if t.get("id") == tid), None)

    def arm_beats_both_metrics(sp, fold, arm, base):
        b = test_by_id(f"HIST|{sp}|{fold}|{arm}|{base}|brier")
        l = test_by_id(f"HIST|{sp}|{fold}|{arm}|{base}|logloss")
        return bool(b and l and b.get("pass_bh") and l.get("pass_bh"))

    hist_b1_pass = []
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fold, fd in out["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for arm in fd.get("models", {}):
                if arm_beats_both_metrics(sp, fold, arm, "B1_market_close"):
                    hist_b1_pass.append(f"{sp}|{fold}|{arm}")

    ovs_pass = []
    for t in valid:
        if t.get("family", "").startswith("online_vs_static") and t.get("pass_bh"):
            ovs_pass.append(t.get("id"))

    f3_mid_pass = []
    for sp in out["f3_models"]:
        for arm in out["f3_models"][sp].get("models", {}):
            mb = test_by_id(f"F3_SCORE|{sp}|F3|{arm}|Kalshi_mid|brier")
            ml = test_by_id(f"F3_SCORE|{sp}|F3|{arm}|Kalshi_mid|logloss")
            if mb and ml and mb.get("pass_bh") and ml.get("pass_bh"):
                f3_mid_pass.append(f"{sp}|{arm}")

    f3_roi_pass_ge15 = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh") and
                        (t.get("extra", {}).get("dates", 0) or 0) >= 15]
    f3_roi_pass_any = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh")]

    hist_dual_ok = False
    strict_f1f2 = bool(hist_dual_ok and len(hist_b1_pass) > 0)
    maker_as_pass = bool(maker.get("maker_claim_allowed") and
                         any(a.get("adverse_vs_all") is not None and
                             (a.get("adverse_vs_all_ci_gid") or [0, 0])[0] > 0
                             for a in maker.get("arms", [])))
    edge = bool(strict_f1f2 and len(f3_roi_pass_ge15) > 0)
    deployable_fix = bool(strict_f1f2 and (len(f3_mid_pass) > 0 or maker_as_pass))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    gates = {
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable_fix,
        "NO_EDGE": verdict == "NO EDGE",
        "verdict": verdict,
        "hist_kalshi_mid_available_f1f2": False,
        "strict_f1f2_dual_baseline_certifiable": hist_dual_ok,
        "hist_b1_beats_cells": hist_b1_pass,
        "online_vs_static_pass_cells": ovs_pass,
        "f3_score_beats_kalshi_mid_bh": f3_mid_pass,
        "f3_roi_pass_bh_ge15dates": len(f3_roi_pass_ge15),
        "f3_roi_pass_bh_any_dates": len(f3_roi_pass_any),
        "maker_claim_allowed": bool(maker.get("maker_claim_allowed")),
        "maker_as_reduction_pass": maker_as_pass,
        "f3_coverage_gate": bool(f3_cov.get("gate_15_dates_23k_legs")),
        "reasons": [
            ("Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot "
             "be certified: local historical 2023-26 real-vig legs carry close fair only; "
             "Kalshi quote_time_log starts 2026-12-03."),
            ("EDGE/DEPLOYABLE_FIX therefore require the strict F1/F2 dual-baseline gate, "
             "which is structurally unmet by available local data."),
            ("F3 uses real Kalshi asks (spread<=0.05, exact ceil taker fees, ET slate_date, "
             "15+ dates/23k+ legs gate) and prior-settled online retraining."),
            ("Maker sim uses maker_fill_simulator.py on shadow_sim.parquet; 10 shadow "
             "dates <15 -> maker_claim_allowed=False (diagnostic only)."),
        ],
    }
    out["gates"] = gates

    # ---------------- Markdown report ----------------
    lines = []
    lines.append("# FBQ-644 — Online Exponential-Decay Expanding-Window Retraining vs Static Seasonal Models")
    lines.append("")
    lines.append(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix})")
    lines.append("")
    lines.append("Research-only offline study. Zero live wiring. Models are L2 logistic corrections on a fixed "
                 "market offset logit(market): P(y=1)=sigmoid(logit(market)+b0+b_mkt*z(logit_mkt)+Xw). "
                 "Arms compare frozen static seasonal fits against expanding-window per-slate retraining "
                 "with uniform or exponential-decay sample weights (half-lives 14d/30d/60d) on prior settled "
                 "slates only. B=2000 game- and ET-date-clustered bootstrap CIs; BH and Holm multiplicity "
                 "correction across all formal cells.")
    lines.append("")
    lines.append("## 1. Coverage & guardrails")
    lines.append(f"- **Historical real-vig rows:** NBA={out['historical']['NBA']['rows']:,}, "
                 f"NHL={out['historical']['NHL']['rows']:,}, NFL={out['historical']['NFL']['rows']:,}, "
                 f"NCAAB={out['historical']['NCAAB']['rows']:,}. "
                 f"`translated_main_fair` used=0 (audited rows={int(tmf_n):,}).")
    lines.append(f"- **F3 Dec-2026 real Kalshi quotes (quote_time_log+results.jsonl, ET slate_date, spread<=0.05):** "
                 f"{f3_cov['global']['legs']:,} ticker-sides, {f3_cov['global']['tickers']:,} tickers, "
                 f"{f3_cov['global']['games']:,} games, {f3_cov['global']['dates']} ET dates "
                 f"({f3_cov['global']['date_min']}..{f3_cov['global']['date_max']}); "
                 f"gate >=15 dates & >=23k legs = **{f3_cov['gate_15_dates_23k_legs']}**.")
    lines.append(f"- **F3 nearest-T60 panel:** {len(f3):,} rows, {f3['gid'].nunique():,} games, "
                 f"{f3['date'].nunique()} ET dates; by sport {out['f3_panel']['by_sport']}. "
                 f"Scalar/DNP excluded: results scalar={res_counts.get('scalar', 0)}.")
    lines.append("- **Historical Kalshi mid availability:** False (F1/F2 carry close fair only); strict F1/F2 "
                 "dual-baseline pass is therefore structurally uncertifiable (same as FBQ-596/643/651).")
    lines.append("- **Creative t2735u causal features:** player/team exponentially-decayed form (14/30/60d half-lives) "
                 "with form_shift (14d-60d) computed strictly from prior games via cumulative weighted prefix sums "
                 "from fs_nba_base, fs_nhl_contracts_features, fs_nfl_dataset and fs_ncaab_features.")
    lines.append("")
    lines.append("## 2. Historical F1/F2 OOS vs B1_market_close (real-vig close)")
    lines.append("| Sport | Fold | Arm | n | Brier delta | LL delta | Brier CI gid | LL CI gid | p_Brier | p_LL | q_BH(Brier) |")
    lines.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fold, fd in out["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for arm in ARMS:
                rec = fd.get("models", {}).get(arm)
                if not rec:
                    continue
                m = rec.get("vs_B1_market_close", {})
                t = test_by_id(f"HIST|{sp}|{fold}|{arm}|B1_market_close|brier")
                q = t.get("q_bh") if t else None
                lines.append(
                    f"| {sp} | {fold} | {arm} | {m.get('n')} | {m.get('delta_brier'):+.5f} | "
                    f"{m.get('delta_ll'):+.5f} | [{m['ci_brier_gid'][0]:+.5f},{m['ci_brier_gid'][1]:+.5f}] | "
                    f"[{m['ci_ll_gid'][0]:+.5f},{m['ci_ll_gid'][1]:+.5f}] | "
                    f"{m.get('p_brier'):.4f} | {m.get('p_ll'):.4f} | "
                    f"{(f'{q:.4f}' if q is not None else 'NA')} |")
    lines.append("")
    lines.append("Negative deltas mean the arm beats B1_market_close. NCAAB F1 is not estimable (no 2023-24 "
                 "real-vig NCAAB panel); NFL local real-vig closes cover 2023-2025 seasons (2020-22 market "
                 "closes absent locally), so NFL uses the full available multi-season chronological WF F1/F2.")
    lines.append("")
    lines.append("## 3. Online (uniform / decay) vs static seasonal (paired OOS deltas)")
    lines.append("| Sport | Fold | Comparison | dBrier (online-static) | CI gid | dLL | CI gid LL | p_Brier | p_LL |")
    lines.append("|---|---|---|---:|---|---:|---|---:|---:|")
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fold, fd in out["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for key, m in fd.get("online_vs_static", {}).items():
                lines.append(
                    f"| {sp} | {fold} | {key} | {m['delta_brier']:+.5f} | "
                    f"[{m['ci_brier_gid'][0]:+.5f},{m['ci_brier_gid'][1]:+.5f}] | "
                    f"{m['delta_ll']:+.5f} | "
                    f"[{m['ci_ll_gid'][0]:+.5f},{m['ci_ll_gid'][1]:+.5f}] | "
                    f"{m['p_brier']:.4f} | {m['p_ll']:.4f} |")
    lines.append("")
    lines.append("## 4. F3 Dec-2026 real Kalshi asks (nearest T-60, ET slate_date)")
    lines.append("| Sport | Arm | n | dates | vs Kalshi mid dBrier (CI gid) | vs Kalshi mid dLL (CI gid) | p_Brier | p_LL | vs B1 real ask dBrier (CI gid) | vs B1 real ask dLL |")
    lines.append("|---|---|---:|---:|---|---|---:|---:|---|---|")
    for sp in out["f3_models"]:
        for arm in ARMS:
            rec = out["f3_models"][sp].get("models", {}).get(arm)
            if not rec:
                continue
            mm = rec.get("vs_Kalshi_mid", {})
            ma = rec.get("vs_B1_real_ask", {})
            lines.append(
                f"| {sp} | {arm} | {mm.get('n')} | {mm.get('n_dates')} | "
                f"{mm.get('delta_brier'):+.5f} ({mm['ci_brier_gid'][0]:+.5f},{mm['ci_brier_gid'][1]:+.5f}) | "
                f"{mm.get('delta_ll'):+.5f} ({mm['ci_ll_gid'][0]:+.5f},{mm['ci_ll_gid'][1]:+.5f}) | "
                f"{mm.get('p_brier'):.4f} | {mm.get('p_ll'):.4f} | "
                f"{ma.get('delta_brier'):+.5f} ({ma['ci_brier_gid'][0]:+.5f},{ma['ci_brier_gid'][1]:+.5f}) | "
                f"{ma.get('delta_ll'):+.5f} |")
    lines.append("")
    lines.append("## 5. F3 real-ask taker ROI arms (exact ceil fees; H29 1.0854 RFQ cut N/A for singles)")
    lines.append("| Sport | Arm | Threshold | n | dates | mean ask | hit | ROI | ROI CI gid | p_ROI |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|")
    for sp in out["f3_models"]:
        for arm in ARMS:
            rec = out["f3_models"][sp].get("models", {}).get(arm)
            if not rec:
                continue
            for cell in rec.get("roi_arms", []):
                if cell.get("n", 0) >= 30:
                    lines.append(
                        f"| {sp} | {arm} | {cell.get('threshold')} | {cell.get('n')} | {cell.get('n_dates')} | "
                        f"{cell.get('mean_ask'):.4f} | {cell.get('hit_rate'):.4f} | {cell.get('roi'):+.4f} | "
                        f"[{cell['ci_roi_gid'][0]:+.4f},{cell['ci_roi_gid'][1]:+.4f}] | {cell.get('p_roi'):.4f} |")
    lines.append("")
    lines.append("## 6. Maker fill-conditional adverse-selection diagnostic")
    if maker.get("available"):
        lines.append(f"- Shadow cache rows={maker.get('shadow_cache_rows')}, ET dates={maker.get('n_shadow_dates')} "
                     f"({maker.get('date_min')}..{maker.get('date_max')}); maker_claim_allowed="
                     f"**{maker.get('maker_claim_allowed')}** (10 dates <15 -> diagnostic only).")
        lines.append("| Subset | Variant | n | fill_rate | y_all | y_fill | adverse_vs_all | ROI fill ceil |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
        for a in maker.get("arms", []):
            lines.append(
                f"| {a.get('subset')} | {a.get('variant')} | {a.get('n')} | {a.get('fill_rate')} | "
                f"{a.get('y_all')} | {a.get('y_fill')} | {a.get('adverse_vs_all')} | {a.get('roi_fill_ceil')} |")
    else:
        lines.append(f"- Maker sim unavailable: {maker.get('error')}")
    lines.append("")
    lines.append("## 7. Multiplicity & gates")
    lines.append(f"- Formal tests={out['multiplicity']['n_tests']}, tested={out['multiplicity']['n_tested']}, "
                 f"BH q<=0.05={out['multiplicity']['n_pass_bh']}, Holm q<=0.05={out['multiplicity']['n_pass_holm']}.")
    lines.append(f"- Historical B1_market_close both-metric BH passes: {hist_b1_pass if hist_b1_pass else 'none'}.")
    lines.append(f"- Online-vs-static BH passes: {len(ovs_pass)} cells.")
    lines.append(f"- F3 Kalshi-mid both-metric BH passes: {f3_mid_pass if f3_mid_pass else 'none'}.")
    lines.append(f"- F3 taker ROI BH passes (15+ ET dates): {len(f3_roi_pass_ge15)}; any dates={len(f3_roi_pass_any)}.")
    lines.append(f"- Frozen evaluator: ran={fe.get('ran')}, n={fe.get('n')}, metrics={fe.get('metrics')}; "
                 f"blind_recompute={((blind or {}).get('result'))}.")
    lines.append(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}).")
    lines.append("")
    out["markdown_written"] = True

    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(out), fh, indent=1)
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"wrote {OUT_JSON.name}, {OUT_MD.name}")

    # ---------------- 5-line MASTER_FINDINGS append ----------------
    best_hist = None
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fold, fd in out["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for arm, rec in fd.get("models", {}).items():
                m = rec.get("vs_B1_market_close", {})
                key = (m.get("delta_brier", 1e9), f"{sp}|{fold}|{arm}")
                if best_hist is None or key[0] < best_hist[0]:
                    best_hist = (key[0], key[1], m.get("delta_ll"), m.get("p_brier"), m.get("p_ll"))
    best_f3 = None
    for sp in out["f3_models"]:
        for arm, rec in out["f3_models"][sp].get("models", {}).items():
            mm = rec.get("vs_Kalshi_mid", {})
            key = (mm.get("delta_brier", 1e9), f"{sp}|{arm}")
            if best_f3 is None or key[0] < best_f3[0]:
                best_f3 = (key[0], key[1], mm.get("delta_ll"), mm.get("p_brier"), mm.get("p_ll"))
    bh = out["multiplicity"]["n_pass_bh"]
    hm = out["multiplicity"]["n_pass_holm"]
    f3c = f3_cov.get("global", {})
    summary = []
    summary.append("<!-- FBQ-644 verified summary -->")
    summary.append(
        f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); online exponential-decay "
        f"(HL14/30/60) vs uniform expanding and static seasonal arms across NBA/NHL/NFL/NCAAB F1/F2 and F3; "
        f"formal tests={len(tests)}, BH<=0.05={bh}, Holm<=0.05={hm}; strict F1/F2 dual-baseline pass=False "
        f"because historical Kalshi mid is absent locally.")
    summary.append(
        f"2. **Coverage/guardrails:** real-vig historical rows NBA={out['historical']['NBA']['rows']}, "
        f"NHL={out['historical']['NHL']['rows']}, NFL={out['historical']['NFL']['rows']}, "
        f"NCAAB={out['historical']['NCAAB']['rows']}; translated_main_fair used=0 (audited {int(tmf_n)}); "
        f"F3 Dec-2026 ET dates={f3c.get('dates')}, valid legs={f3c.get('legs')} "
        f"(gate15/23k={f3_cov['gate_15_dates_23k_legs']}); ET slate_date joins, Nov 28-29/DNP excluded, "
        f"exact ceil taker fees, B=2000 gid/date clustered bootstrap.")
    if best_hist:
        summary.append(
            f"3. **Historical vs B1_market_close:** best OOS cell {best_hist[1]} dBrier={best_hist[0]:+.5f}, "
            f"dLL={best_hist[2]:+.5f}, pBrier={best_hist[3]:.4f}, pLL={best_hist[4]:.4f}; B1 both-metric BH passes="
            f"{hist_b1_pass if hist_b1_pass else 'none'}; online-vs-static BH pass cells={len(ovs_pass)}.")
    else:
        summary.append("3. **Historical vs B1_market_close:** no estimable cells.")
    if best_f3:
        summary.append(
            f"4. **F3 real Kalshi:** best vs Kalshi mid cell {best_f3[1]} dBrier={best_f3[0]:+.5f}, "
            f"dLL={best_f3[2]:+.5f}, pBrier={best_f3[3]:.4f}, pLL={best_f3[4]:.4f}; F3 mid both-metric BH pass="
            f"{f3_mid_pass if f3_mid_pass else 'none'}; F3 real-ask taker ROI BH pass (15+ dates)="
            f"{len(f3_roi_pass_ge15)} (any dates {len(f3_roi_pass_any)}); maker sim diagnostic only "
            f"(10 shadow dates <15, maker_claim_allowed=False).")
    else:
        summary.append("4. **F3 real Kalshi:** no F3 model cells estimable; maker sim diagnostic only (<15 dates).")
    summary.append(
        f"5. **Artifacts/guardrails:** `research/freebuff_runs/{STEM}.py/.json/.md`; frozen_evaluator "
        f"ran={fe.get('ran')} n={fe.get('n')}; blind_recompute_result={(blind or {}).get('result')} "
        f"(reproduction check only); temp prediction dumps deleted; read-only SQLite unused/zero writes, "
        f"zero live wiring/bets/API/secrets/git push.")
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(summary).rstrip() + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")
    log("done")


if __name__ == "__main__":
    main()
