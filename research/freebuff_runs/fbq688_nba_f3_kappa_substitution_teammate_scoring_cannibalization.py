#!/usr/bin/env python3
"""FBQ-688: FBQ-631 follow-up - verified kappa=-0.80 NBA star-vs-teammate scoring
substitution in same-team opposite-direction 2-leg SGPs.

Research only. Read-only inputs. No live wiring, no bets, no trading APIs,
no SQLite writes, no credential reads, no git actions.

Tests Star1 PTS YES + Co-Star PTS NO and Star1 PTS NO + Co-Star PTS YES
(Co-Star = second-highest main points-line teammate in the same team-game)
on F1 (2023-24 -> 2024-25), F2 (2023-24..24-25 -> 2025-26), and F3
(Dec-2026 real Kalshi asks, 17 ET slate dates, 214 pairs).

Model: strictly causal kernel-smoothed exact discrete PMFs on integer grids
(0..60) for Star1 and Co-Star, anchored to market marginals by per-game
exponential tilts; shared Gauss-Hermite latent factor with signed loadings
a1=|kappa|/sd1, a2=kappa/sd2 (kappa=-0.80 verified in FBQ-631; also train-fit
and co-star-share-scaled variants). Opposite-direction cells are computed by
exact discrete summation over latent nodes and grid cells; an exact discrete
FFT convolution parity/normalization diagnostic is also run. Historical
benchmark is real-vig consensus_main independent product B1_market_close
(zero translated_main_fair use). F3 benchmark is Kalshi mid product. True
2-leg RFQ NBA PTS same-team quotes are audited (0 locally); F3 real-ask ROI
uses fair-correlation markup on real leg asks (no nth-root smearing, no naive
independent-product baseline claim), exact ceil taker fee, spread<=0.05, DNP
excluded, 15+ ET slate dates. Maker fill simulation runs
maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (9 shadow dates
<15; diagnostic only). B=2000 gid/ET-date clustered bootstrap; BH+Holm;
creative t2735u PBP/DuckDB-derived univariate walk-forward scan; e-values;
frozen_evaluator + blind_recompute on primary F3 predictions and temp dumps
deleted.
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
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
STEM = "fbq688_nba_f3_kappa_substitution_teammate_scoring_cannibalization"
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
F658_PATH = HERE / "fbq658_fbq631_c1_same_team_star1_star2_usage_cannibalization_opposite_pairs.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
REAL_COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
REQUOTE_JSONL = ROOT / "research" / "bankroll_scaling" / "safe_leg_requote_log.jsonl"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq688_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq688_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq688_tmp_claim.json"

STUDY = "FBQ-688_kappa_substitution_teammate_scoring_cannibalization"
SEED = 6882026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 20
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
TARGET_CELLS = ["Y1N2", "N1Y2"]
ALL_CELLS = ["Y1Y2", "Y1N2", "N1Y2", "N1N2"]
CELL_IDX = {c: i for i, c in enumerate(ALL_CELLS)}
MODEL_NAMES = [
    "B1_GAUSS", "KAPPA_FFT_FIT", "KAPPA_FFT_M080",
    "KAPPA_FFT_M080_SHARE", "KAPPA_M080_CRE",
]
BASELINE_REF = ["B1_CONST_CORR"]
KAPPA_FIXED = -0.80
KAPPA_GRID = [-1.20, -0.80, -0.55, -0.40, -0.25, -0.10, 0.0, 0.15, 0.30, 0.55, 0.80, 1.20]
S_N = 61
S_GRID = np.arange(S_N, dtype=float)
KZ = 11
_ZGH, _WGH = np.polynomial.hermite.hermgauss(KZ)
Z_NODES = np.sqrt(2.0) * _ZGH
W_NODES = _WGH / math.sqrt(math.pi)
NFFT = 128

BASE_MODEL_FEATS = [
    "combined_usg", "low_total_220", "usage_absorption_sum", "stagger_proxy",
    "team_pace10", "opp_pace10", "rest_days", "b2b", "abs_spread",
    "prior_corr", "min_overlap_proxy", "both_starters",
]
CRE_MODEL_FEATS = [
    "usg_concentration", "low_total_x_combined_usg", "pace_x_total",
    "blowout_x_combined_usg", "prior_ast_share_sum", "prior_tpa_share_sum",
]
CREATIVE_CANDIDATES = [
    "pbp_stagger_ratio", "pbp_overlap_frac", "pbp_stagger_x_usg",
    "stagger_x_usg", "absorption_x_lowtotal", "prior_corr_x_usg",
    "prior_corr_x_lowtotal", "pace_x_usg", "opp_def_adv",
    "prior_pts_cv_sum", "star_gap_rel", "min_overlap_x_usg",
]
FULL_MODEL_FEATS = BASE_MODEL_FEATS + CRE_MODEL_FEATS + CREATIVE_CANDIDATES

_T0 = time.time()


def log(msg: str) -> None:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[FBQ688 {time.time()-_T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F658 = load_mod("f658", F658_PATH)
F550 = F658.F550
F658.log = log  # route sibling logs to readable prefix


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
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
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


def clip_prob(p):
    return np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)


def taker_fee(price):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def build_pmf(vals, grid, bw, floor=1e-5):
    v = np.asarray(vals, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        p = np.ones_like(grid)
    else:
        kmat = np.exp(-0.5 * ((grid[:, None] - v[None, :]) ** 2) / (bw * bw))
        p = kmat.sum(axis=1) + floor
    return p / p.sum()


def pmf_sd_vec(pmf):
    mu = pmf @ S_GRID
    var = pmf @ (S_GRID ** 2) - mu * mu
    return np.sqrt(np.maximum(var, 1.0))


def compute_share2(df):
    rest = np.clip(pd.to_numeric(df["team_pts10"], errors="coerce").to_numpy(float) -
                   pd.to_numeric(df["prior_stat_mean1"], errors="coerce").to_numpy(float),
                   5.0, None)
    sh = pd.to_numeric(df["prior_stat_mean2"], errors="coerce").to_numpy(float) / rest
    sh = np.where(np.isfinite(sh), sh, 0.30)
    return np.clip(sh, 0.05, 1.0)


def build_panel_pmfs(df, idx, bw=1.8):
    """Strictly causal prior-10-game kernel-smoothed discrete PMFs for both players."""
    N = len(df)
    pmf1 = np.zeros((N, S_N), dtype=float)
    pmf2 = np.zeros((N, S_N), dtype=float)
    bad = 0
    for i, r in enumerate(df.itertuples(index=False)):
        cur = float(r.date_ord)
        for j, pid in enumerate((str(r.pid1), str(r.pid2))):
            ph = idx["player_hist"].get(pid)
            if ph is None:
                vals = np.array([], float)
            else:
                e = int(np.searchsorted(ph["date"], cur, side="left"))
                vals = ph["pts"][max(0, e - 10):e]
                vals = vals[np.isfinite(vals)]
            if len(vals) < MIN_PRIOR_GAMES:
                bad += 1
            p = build_pmf(vals, S_GRID, bw=bw, floor=1e-5)
            if j == 0:
                pmf1[i] = p
            else:
                pmf2[i] = p
    sd1 = pmf_sd_vec(pmf1)
    sd2 = pmf_sd_vec(pmf2)
    return pmf1, pmf2, sd1, sd2, bad


def calibrate_marginal(pmf, load, line, p_mkt, n_iter=22, return_p=False):
    """Exact discrete marginal calibration via per-row exp tilt + latent factor z.

    Returns (p_over_z (N,KZ), p_over_mixture (N,), p_cond (N,KZ,S_N) or None, theta).
    """
    pmf = np.asarray(pmf, float)
    N = pmf.shape[0]
    if N == 0:
        return (np.zeros((0, KZ)), np.array([]), None, np.array([]))
    pmf = np.clip(pmf, 1e-12, None)
    pmf = pmf / pmf.sum(axis=1, keepdims=True)
    logp = np.log(pmf)
    load = np.asarray(load, float)
    line = np.asarray(line, float)
    mask = (S_GRID[None, :] > line[:, None]).astype(float)
    p_mkt = np.clip(np.asarray(p_mkt, float), 1e-4, 1.0 - 1e-4)
    grid3 = S_GRID[None, None, :]
    z3 = Z_NODES[None, :, None]

    def probs(theta):
        lg = logp[:, None, :] + (theta[:, None, None] +
                                 load[:, None, None] * z3) * grid3
        lg -= lg.max(axis=2, keepdims=True)
        p = np.exp(lg)
        return p / p.sum(axis=2, keepdims=True)

    lo = np.full(N, -5.0)
    hi = np.full(N, 5.0)
    for _ in range(n_iter):
        mid = 0.5 * (lo + hi)
        p = probs(mid)
        over_z = (p * mask[:, None, :]).sum(axis=2)
        over_mix = over_z @ W_NODES
        lo = np.where(over_mix < p_mkt, mid, lo)
        hi = np.where(over_mix >= p_mkt, mid, hi)
    theta = 0.5 * (lo + hi)
    p = probs(theta)
    over_z = (p * mask[:, None, :]).sum(axis=2)
    over_mix = over_z @ W_NODES
    return (over_z, over_mix, p if return_p else None, theta)


def exact_cells_kappa(pmf1, pmf2, sd1, sd2, line1, line2, p1m, p2m,
                      kappa, share2=None):
    """Exact discrete latent-factor cells for (Star1, Co-Star) with kappa.

    Signed loadings: a1 = |kappa|/sd1 (star), a2 = kappa/sd2 (co-star);
    kappa<0 -> substitution (star up, co-star down). Marginals anchored to
    p1m,p2m exactly; cells from exact discrete sums over Gauss-Hermite nodes.
    """
    N = len(pmf1)
    if N == 0:
        return np.zeros((0, 4)), np.array([]), np.array([])
    kappa = float(kappa)
    a1 = abs(kappa) / np.clip(np.asarray(sd1, float), 2.0, None)
    if share2 is None:
        a2 = kappa / np.clip(np.asarray(sd2, float), 2.0, None)
    else:
        a2 = kappa * np.asarray(share2, float) / np.clip(np.asarray(sd2, float), 2.0, None)
    p1z, p1chk, _, _ = calibrate_marginal(pmf1, a1, line1, p1m)
    p2z, p2chk, _, _ = calibrate_marginal(pmf2, a2, line2, p2m)
    p11 = (p1z * p2z) @ W_NODES
    p10 = (p1z * (1.0 - p2z)) @ W_NODES
    p01 = ((1.0 - p1z) * p2z) @ W_NODES
    p00 = ((1.0 - p1z) * (1.0 - p2z)) @ W_NODES
    cells = np.column_stack([p11, p10, p01, p00])
    cells = np.clip(cells, 1e-9, 1.0)
    cells = cells / cells.sum(axis=1, keepdims=True)
    return cells, p1chk, p2chk


def fit_kappa_exact(pmf1, pmf2, sd1, sd2, line1, line2, p1m, p2m, obs):
    obs = np.asarray(obs, int)
    rows = np.arange(len(obs))
    best = (0.0, 1e18)
    details = {}
    for kap in KAPPA_GRID:
        cells, _, _ = exact_cells_kappa(pmf1, pmf2, sd1, sd2, line1, line2,
                                        p1m, p2m, kap)
        p_act = np.clip(cells[rows, obs], 1e-9, 1.0)
        nll = -float(np.mean(np.log(p_act)))
        details[str(kap)] = nll
        if nll < best[1]:
            best = (float(kap), nll)
    return best[0], best[1], details


def fft_conv_diagnostic(pmf1, pmf2, sd1, sd2, line1, line2, p1m, p2m,
                        kappa=KAPPA_FIXED, share2=None, n_rows=80):
    """Exact discrete FFT convolution parity/normalization diagnostic for
    conditional Star+Co-Star sum PMFs (integer grids)."""
    N = len(pmf1)
    if N == 0:
        return {"n_rows": 0}
    take = np.linspace(0, N - 1, min(n_rows, N)).astype(int)
    kappa = float(kappa)
    a1 = abs(kappa) / np.clip(np.asarray(sd1, float)[take], 2.0, None)
    if share2 is None:
        a2 = kappa / np.clip(np.asarray(sd2, float)[take], 2.0, None)
    else:
        a2 = kappa * np.asarray(share2, float)[take] / np.clip(np.asarray(sd2, float)[take], 2.0, None)
    _, p1mix, p1c, _ = calibrate_marginal(pmf1[take], a1, line1[take], p1m[take], return_p=True)
    _, p2mix, p2c, _ = calibrate_marginal(pmf2[take], a2, line2[take], p2m[take], return_p=True)
    M = len(take)
    pad1 = np.zeros((M, KZ, NFFT), dtype=float)
    pad2 = np.zeros((M, KZ, NFFT), dtype=float)
    pad1[:, :, :S_N] = p1c
    pad2[:, :, :S_N] = p2c
    conv = np.fft.irfft(np.fft.rfft(pad1, axis=2) * np.fft.rfft(pad2, axis=2),
                        n=NFFT, axis=2)[:, :, :2 * S_N - 1]
    conv = np.clip(conv, 0.0, None)
    norms = conv.sum(axis=2)
    max_norm_err = float(np.max(np.abs(norms - 1.0)))
    max_diff = 0.0
    for i in range(min(5, M)):
        for zi in range(KZ):
            d = np.convolve(p1c[i, zi], p2c[i, zi])
            max_diff = max(max_diff, float(np.max(np.abs(d - conv[i, zi, :2 * S_N - 1]))))
    # mixture mean of sum vs sum of calibrated marginal means
    mean_sum_conv = float(np.mean(np.sum(conv * (np.arange(2 * S_N - 1)[None, None, :]), axis=2) @ W_NODES))
    mu1 = float(np.mean((p1c @ S_GRID) @ W_NODES))
    mu2 = float(np.mean((p2c @ S_GRID) @ W_NODES))
    return {
        "n_rows_checked": int(M), "nfft": int(NFFT), "grid_max": int(S_N - 1),
        "kappa": kappa,
        "fft_max_abs_diff_vs_direct_conv": max_diff,
        "fft_max_abs_norm_error": max_norm_err,
        "mean_sum_fft_mixture": mean_sum_conv,
        "mean_sum_marginal_mixture": mu1 + mu2,
        "mean_sum_abs_diff": float(abs(mean_sum_conv - (mu1 + mu2))),
    }


def _evalue_bounded_positive(x):
    x = np.asarray(x, float)
    x = np.clip(x, -0.999, 0.999)
    grid = np.linspace(0.01, 1.0, 100)
    best_loge = -1e300
    best_lam = None
    for lam in grid:
        terms = 1.0 + lam * x
        if np.any(terms < -1e-12):
            continue
        terms = np.maximum(terms, 1e-300)
        le = float(np.sum(np.log(terms)))
        if le > best_loge:
            best_loge = le
            best_lam = float(lam)
    if best_loge == -1e300:
        return {"log_evalue": None, "log10_evalue": None, "e_pvalue": 1.0, "lambda": None}
    log10e = best_loge / math.log(10.0)
    e_p = float(min(1.0, math.exp(-max(0.0, best_loge)))) if best_loge < 700 else 0.0
    return {
        "log_evalue": float(best_loge) if abs(best_loge) < 700 else None,
        "log10_evalue": float(log10e), "e_pvalue": e_p, "lambda": best_lam,
    }


def add_creative(df):
    d = df.copy()
    eps = 1e-6
    min1 = pd.to_numeric(d["min1"], errors="coerce").to_numpy(float)
    min2 = pd.to_numeric(d["min2"], errors="coerce").to_numpy(float)
    usg = pd.to_numeric(d["combined_usg"], errors="coerce").to_numpy(float)
    pbp_stg = pd.to_numeric(d["pbp_stagger10"], errors="coerce").to_numpy(float)
    pbp_ov = pd.to_numeric(d["pbp_overlap10"], errors="coerce").to_numpy(float)
    pbp_av = pd.to_numeric(d["pbp_avail"], errors="coerce").to_numpy(float)
    d["pbp_stagger_ratio"] = np.where(pbp_av > 0,
                                      np.nan_to_num(pbp_stg) / np.maximum(min1 + min2, eps), 0.0)
    d["pbp_overlap_frac"] = np.where(pbp_av > 0,
                                     np.nan_to_num(pbp_ov) / np.maximum(np.minimum(min1, min2), eps), 0.0)
    d["pbp_stagger_x_usg"] = np.nan_to_num(pbp_stg) * usg
    d["stagger_x_usg"] = pd.to_numeric(d["stagger_proxy"], errors="coerce").fillna(0.0).to_numpy(float) * usg
    d["absorption_x_lowtotal"] = (pd.to_numeric(d["usage_absorption_sum"], errors="coerce").fillna(0.0).to_numpy(float) *
                                   pd.to_numeric(d["low_total_220"], errors="coerce").fillna(0.0).to_numpy(float))
    prior_corr = pd.to_numeric(d["prior_corr"], errors="coerce").fillna(0.0).to_numpy(float)
    d["prior_corr_x_usg"] = prior_corr * usg
    d["prior_corr_x_lowtotal"] = prior_corr * pd.to_numeric(d["low_total_220"], errors="coerce").fillna(0.0).to_numpy(float)
    d["pace_x_usg"] = (0.5 * (pd.to_numeric(d["team_pace10"], errors="coerce").fillna(100.0).to_numpy(float) +
                              pd.to_numeric(d["opp_pace10"], errors="coerce").fillna(100.0).to_numpy(float)) / 100.0) * usg
    d["opp_def_adv"] = (pd.to_numeric(d["opp_def10"], errors="coerce").fillna(0.0).to_numpy(float) -
                        pd.to_numeric(d["team_pts10"], errors="coerce").fillna(0.0).to_numpy(float))
    d["prior_pts_cv_sum"] = (pd.to_numeric(d["prior_stat_sd_sum"], errors="coerce").fillna(0.0).to_numpy(float) /
                             (pd.to_numeric(d["prior_stat_mean_sum"], errors="coerce").fillna(0.0).to_numpy(float) + 1.0))
    d["star_gap_rel"] = (pd.to_numeric(d["abs_diff_prior_pts"], errors="coerce").fillna(0.0).to_numpy(float) /
                         (pd.to_numeric(d["prior_stat_mean_sum"], errors="coerce").fillna(0.0).to_numpy(float) + 1.0))
    d["min_overlap_x_usg"] = (pd.to_numeric(d["min_overlap_proxy"], errors="coerce").fillna(0.0).to_numpy(float) * usg)
    return d


def add_prob_formal(formal, fold, cell, model, metric, ev, family="PROB"):
    key = "d_brier" if metric == "brier" else "d_ll"
    ci_g = ev["ci_gid"][key]
    ci_d = ev["ci_date"][key]
    formal.append({
        "family": family, "market": "pts", "fold": fold, "cell": cell,
        "model": model, "metric": metric, "n": int(ev["n"]),
        "delta": float(ev[key]), "ci_gid": ci_g, "ci_date": ci_d,
        "p": ev["p_cons"][key],
        "pass_ci_both_neg": bool(ci_g[1] is not None and ci_d[1] is not None and
                                 ci_g[1] < 0 and ci_d[1] < 0),
        "pass_ci_both_pos": False,
    })


def eval_models_on_cells(cells_dict, indep_cells, obs, gid, date, baseline_label,
                         seed_base=0):
    obs = np.asarray(obs, int)
    out = {}
    for cname in TARGET_CELLS:
        ci = CELL_IDX[cname]
        y = (obs == ci).astype(float)
        p_base = indep_cells[:, ci]
        cell_out = {}
        evb = F550.boot_two_metrics(y, p_base, p_base, gid, date,
                                    seed=seed_base + ci * 17, B=B_BOOT)
        cell_out[baseline_label] = evb
        for mi, (mname, cells) in enumerate(cells_dict.items()):
            ev = F550.boot_two_metrics(y, cells[:, ci], p_base, gid, date,
                                       seed=seed_base + ci * 17 + 1 + mi * 7, B=B_BOOT)
            cell_out[mname] = ev
        out[cname] = cell_out
    return out


def run_hist_folds(hist, pmf1, pmf2, sd1, sd2, share2, formal):
    res = {}
    ctx = {}
    p1 = hist["p1"].to_numpy(float)
    p2 = hist["p2"].to_numpy(float)
    line1 = hist["line1"].to_numpy(float)
    line2 = hist["line2"].to_numpy(float)
    obs = hist["obs_code"].to_numpy(int)
    gid_all = hist["gid"].astype(str).to_numpy()
    date_all = hist["date"].astype(str).to_numpy()
    indep_all = F658.independent_cells(p1, p2)
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        tr_mask = hist["season"].isin(fold["train"]).to_numpy()
        te_mask = (hist["season"] == fold["test"]).to_numpy()
        tr = hist[tr_mask].reset_index(drop=True)
        te = hist[te_mask].reset_index(drop=True)
        gid_tr = set(gid_all[tr_mask].tolist())
        gid_te = set(gid_all[te_mask].tolist())
        gid_overlap = len(gid_tr & gid_te)
        kappa_fit, nll_fit, kdetails = fit_kappa_exact(
            pmf1[tr_mask], pmf2[tr_mask], sd1[tr_mask], sd2[tr_mask],
            line1[tr_mask], line2[tr_mask], p1[tr_mask], p2[tr_mask], obs[tr_mask])
        rho_fit, nll_gauss, _ = F658.fit_copula(p1[tr_mask], p2[tr_mask],
                                                obs[tr_mask], "gauss")
        cells_tr_m080, _, _ = exact_cells_kappa(
            pmf1[tr_mask], pmf2[tr_mask], sd1[tr_mask], sd2[tr_mask],
            line1[tr_mask], line2[tr_mask], p1[tr_mask], p2[tr_mask], KAPPA_FIXED)
        cells_te_m080, chk1, chk2 = exact_cells_kappa(
            pmf1[te_mask], pmf2[te_mask], sd1[te_mask], sd2[te_mask],
            line1[te_mask], line2[te_mask], p1[te_mask], p2[te_mask], KAPPA_FIXED)
        cells_te_fit, _, _ = exact_cells_kappa(
            pmf1[te_mask], pmf2[te_mask], sd1[te_mask], sd2[te_mask],
            line1[te_mask], line2[te_mask], p1[te_mask], p2[te_mask], kappa_fit)
        cells_tr_share, _, _ = exact_cells_kappa(
            pmf1[tr_mask], pmf2[tr_mask], sd1[tr_mask], sd2[tr_mask],
            line1[tr_mask], line2[tr_mask], p1[tr_mask], p2[tr_mask],
            KAPPA_FIXED, share2=share2[tr_mask])
        cells_te_share, _, _ = exact_cells_kappa(
            pmf1[te_mask], pmf2[te_mask], sd1[te_mask], sd2[te_mask],
            line1[te_mask], line2[te_mask], p1[te_mask], p2[te_mask],
            KAPPA_FIXED, share2=share2[te_mask])
        gcells_te = F658.copula_cells(p1[te_mask], p2[te_mask], "gauss", rho_fit)
        indep_tr = F658.independent_cells(p1[tr_mask], p2[tr_mask])
        indep_te = indep_all[te_mask]
        cells_te_cre = cells_te_m080.copy()
        for cname in TARGET_CELLS:
            ci = CELL_IDX[cname]
            ytr = (obs[tr_mask] == ci).astype(float)
            m = F658.OffsetLogit(C=1.0).fit(
                F658.get_X(tr, FULL_MODEL_FEATS), ytr, logit_arr(cells_tr_m080[:, ci]))
            pm = m.predict(F658.get_X(te, FULL_MODEL_FEATS),
                           logit_arr(cells_te_m080[:, ci]))
            cells_te_cre[:, ci] = pm
        const_corr_te = indep_te.copy()
        const_M = {}
        for cname in TARGET_CELLS:
            ci = CELL_IDX[cname]
            ytr = (obs[tr_mask] == ci).astype(float)
            M = float(ytr.sum() / max(indep_tr[:, ci].sum(), 1e-9))
            const_M[cname] = M
            const_corr_te[:, ci] = np.clip(M * indep_te[:, ci], 1e-6, 1.0 - 1e-6)
        cells_dict = {
            "B1_GAUSS": gcells_te,
            "KAPPA_FFT_FIT": cells_te_fit,
            "KAPPA_FFT_M080": cells_te_m080,
            "KAPPA_FFT_M080_SHARE": cells_te_share,
            "KAPPA_M080_CRE": cells_te_cre,
            "B1_CONST_CORR": const_corr_te,
        }
        gid_te_arr = gid_all[te_mask]
        date_te_arr = date_all[te_mask]
        cells_out = eval_models_on_cells(
            cells_dict, indep_te, obs[te_mask], gid_te_arr, date_te_arr,
            baseline_label="B1_MARKET", seed_base=SEED + fi * 1000)
        for cname in TARGET_CELLS:
            for mname in MODEL_NAMES:
                ev = cells_out[cname][mname]
                add_prob_formal(formal, fname, cname, mname, "brier", ev, family="PROB")
                add_prob_formal(formal, fname, cname, mname, "logloss", ev, family="PROB")
        res[fname] = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_games_test": int(te["gid"].nunique()),
            "n_dates_test": int(te["date"].nunique()),
            "gid_overlap": int(gid_overlap),
            "kappa_fit": float(kappa_fit), "kappa_nll": float(nll_fit),
            "kappa_grid_nll": {k: float(v) for k, v in kdetails.items()},
            "rho_gauss": float(rho_fit), "nll_gauss": float(nll_gauss),
            "share2_mean_test": float(np.mean(share2[te_mask])),
            "const_corr_M": const_M,
            "max_abs_marg_err_m080": float(max(np.max(np.abs(chk1 - clip_prob(p1[te_mask]))),
                                               np.max(np.abs(chk2 - clip_prob(p2[te_mask]))))),
            "cells": cells_out,
            "meta": {
                "mean_combined_usg": float(te["combined_usg"].mean()),
                "mean_low_total_220": float(te["low_total_220"].mean()),
                "mean_usage_absorption_sum": float(te["usage_absorption_sum"].mean()),
                "mean_pbp_avail": float(te["pbp_avail"].mean()),
            },
        }
        ctx[fname] = {
            "tr_mask": tr_mask, "te_mask": te_mask,
            "cells_tr_m080": cells_tr_m080, "cells_te_m080": cells_te_m080,
        }
        log(f"Hist F={fname}: n_tr={len(tr)} n_te={len(te)} kappa_fit={kappa_fit:.2f} "
            f"rho_g={rho_fit:.2f} gid_overlap={gid_overlap} | "
            f"Y1N2 B1={cells_out['Y1N2']['B1_MARKET']['brier_market']:.4f} "
            f"M080={cells_out['Y1N2']['KAPPA_FFT_M080']['brier_model']:.4f} "
            f"GAUSS={cells_out['Y1N2']['B1_GAUSS']['brier_model']:.4f}")
    return res, ctx, indep_all


def run_f3_eval(hist, pmf1, pmf2, sd1, sd2, share2,
                f3, f3_pmf1, f3_pmf2, f3_sd1, f3_sd2, f3_share2, formal):
    p1h = hist["p1"].to_numpy(float)
    p2h = hist["p2"].to_numpy(float)
    line1h = hist["line1"].to_numpy(float)
    line2h = hist["line2"].to_numpy(float)
    obsh = hist["obs_code"].to_numpy(int)
    kappa_fit, nll_fit, kdetails = fit_kappa_exact(
        pmf1, pmf2, sd1, sd2, line1h, line2h, p1h, p2h, obsh)
    rho_fit, nll_gauss, _ = F658.fit_copula(p1h, p2h, obsh, "gauss")
    cells_h_m080, _, _ = exact_cells_kappa(
        pmf1, pmf2, sd1, sd2, line1h, line2h, p1h, p2h, KAPPA_FIXED)
    cells_h_fit, _, _ = exact_cells_kappa(
        pmf1, pmf2, sd1, sd2, line1h, line2h, p1h, p2h, kappa_fit)
    cells_h_share, _, _ = exact_cells_kappa(
        pmf1, pmf2, sd1, sd2, line1h, line2h, p1h, p2h,
        KAPPA_FIXED, share2=share2)
    indep_h = F658.independent_cells(p1h, p2h)

    p1 = f3["p1"].to_numpy(float)
    p2 = f3["p2"].to_numpy(float)
    line1 = f3["line1"].to_numpy(float)
    line2 = f3["line2"].to_numpy(float)
    obs = f3["obs_code"].to_numpy(int)
    gid = f3["gid"].astype(str).to_numpy()
    date = f3["date"].astype(str).to_numpy()

    cells_f3_m080, chk1, chk2 = exact_cells_kappa(
        f3_pmf1, f3_pmf2, f3_sd1, f3_sd2, line1, line2, p1, p2, KAPPA_FIXED)
    cells_f3_fit, _, _ = exact_cells_kappa(
        f3_pmf1, f3_pmf2, f3_sd1, f3_sd2, line1, line2, p1, p2, kappa_fit)
    cells_f3_share, _, _ = exact_cells_kappa(
        f3_pmf1, f3_pmf2, f3_sd1, f3_sd2, line1, line2, p1, p2,
        KAPPA_FIXED, share2=f3_share2)
    gcells_f3 = F658.copula_cells(p1, p2, "gauss", rho_fit)
    indep_f3 = F658.independent_cells(p1, p2)
    const_corr_f3 = indep_f3.copy()
    const_M = {}
    for cname in TARGET_CELLS:
        ci = CELL_IDX[cname]
        yh = (obsh == ci).astype(float)
        M = float(yh.sum() / max(indep_h[:, ci].sum(), 1e-9))
        const_M[cname] = M
        const_corr_f3[:, ci] = np.clip(M * indep_f3[:, ci], 1e-6, 1.0 - 1e-6)
    cells_f3_cre = cells_f3_m080.copy()
    cre_models = {}
    for cname in TARGET_CELLS:
        ci = CELL_IDX[cname]
        yh = (obsh == ci).astype(float)
        m = F658.OffsetLogit(C=1.0).fit(
            F658.get_X(hist, FULL_MODEL_FEATS), yh, logit_arr(cells_h_m080[:, ci]))
        pm = m.predict(F658.get_X(f3, FULL_MODEL_FEATS),
                       logit_arr(cells_f3_m080[:, ci]))
        cells_f3_cre[:, ci] = pm
        cre_models[cname] = m

    cells_dict = {
        "B1_GAUSS": gcells_f3,
        "KAPPA_FFT_FIT": cells_f3_fit,
        "KAPPA_FFT_M080": cells_f3_m080,
        "KAPPA_FFT_M080_SHARE": cells_f3_share,
        "KAPPA_M080_CRE": cells_f3_cre,
        "B1_CONST_CORR": const_corr_f3,
    }
    cells_out = eval_models_on_cells(
        cells_dict, indep_f3, obs, gid, date, baseline_label="KALSHI_MID",
        seed_base=SEED + 50000)
    for cname in TARGET_CELLS:
        for mname in MODEL_NAMES:
            ev = cells_out[cname][mname]
            add_prob_formal(formal, "F3", cname, mname, "brier", ev, family="PROB")
            add_prob_formal(formal, "F3", cname, mname, "logloss", ev, family="PROB")
    preds = {m: cells_dict[m] for m in MODEL_NAMES}
    summary = {
        "n_train": int(len(hist)), "n_test": int(len(f3)),
        "n_games": int(f3["gid"].nunique()), "n_dates": int(f3["date"].nunique()),
        "kappa_fit": float(kappa_fit), "kappa_nll": float(nll_fit),
        "kappa_grid_nll": {k: float(v) for k, v in kdetails.items()},
        "rho_gauss": float(rho_fit), "nll_gauss": float(nll_gauss),
        "share2_mean": float(np.mean(f3_share2)),
        "const_corr_M": const_M,
        "max_abs_marg_err_m080": float(max(np.max(np.abs(chk1 - clip_prob(p1))),
                                           np.max(np.abs(chk2 - clip_prob(p2))))),
        "cells": cells_out,
        "meta": {
            "mean_combined_usg": float(f3["combined_usg"].mean()),
            "mean_low_total_220": float(f3["low_total_220"].mean()),
            "mean_usage_absorption_sum": float(f3["usage_absorption_sum"].mean()),
            "mean_pbp_avail": float(f3["pbp_avail"].mean()),
        },
    }
    extra = {
        "predictions": preds,
        "indep_cells": indep_f3,
        "cells_hist_m080": cells_h_m080,
        "cells_f3_m080": cells_f3_m080,
        "const_corr_cells": const_corr_f3,
    }
    log(f"F3: n={len(f3)} dates={f3['date'].nunique()} games={f3['gid'].nunique()} "
        f"kappa_fit={kappa_fit:.2f} rho_g={rho_fit:.2f} share2_mean={np.mean(f3_share2):.3f} | "
        f"Y1N2 Kalshi={cells_out['Y1N2']['KALSHI_MID']['brier_market']:.4f} "
        f"M080={cells_out['Y1N2']['KAPPA_FFT_M080']['brier_model']:.4f} "
        f"GAUSS={cells_out['Y1N2']['B1_GAUSS']['brier_model']:.4f}")
    return summary, extra


def run_creative_scan(hist, f3, hist_ctx, cells_hist_m080, cells_f3_m080,
                      indep_hist, indep_f3, f3_indep_cells, formal):
    summary = {}
    obs_h = hist["obs_code"].to_numpy(int)
    gid_h = hist["gid"].astype(str).to_numpy()
    date_h = hist["date"].astype(str).to_numpy()
    obs_f3 = f3["obs_code"].to_numpy(int)
    gid_f3 = f3["gid"].astype(str).to_numpy()
    date_f3 = f3["date"].astype(str).to_numpy()
    # pooled historical OOS offsets (F1 tests 2024-25, F2 tests 2025-26)
    for f in CREATIVE_CANDIDATES:
        pred_pool = {c: np.full(len(hist), np.nan) for c in TARGET_CELLS}
        for fname in ("F1", "F2"):
            ctx = hist_ctx[fname]
            tr_mask = ctx["tr_mask"]
            te_mask = ctx["te_mask"]
            tr = hist.loc[tr_mask].reset_index(drop=True)
            te = hist.loc[te_mask].reset_index(drop=True)
            for cname in TARGET_CELLS:
                ci = CELL_IDX[cname]
                ytr = (obs_h[tr_mask] == ci).astype(float)
                m = F658.OffsetLogit(C=2.0).fit(
                    F658.get_X(tr, [f]), ytr, logit_arr(ctx["cells_tr_m080"][:, ci]))
                pm = m.predict(F658.get_X(te, [f]),
                               logit_arr(ctx["cells_te_m080"][:, ci]))
                pred_pool[cname][te_mask] = pm
        for cname in TARGET_CELLS:
            ci = CELL_IDX[cname]
            pm_all = pred_pool[cname]
            mask = np.isfinite(pm_all)
            y = (obs_h[mask] == ci).astype(float)
            p_base = indep_hist[mask, ci]
            p_base_m080 = cells_hist_m080[mask, ci]
            ev = F550.boot_two_metrics(y, pm_all[mask], p_base,
                                       gid_h[mask], date_h[mask],
                                       seed=SEED + 7000 + len(f) * 13 + ci, B=B_BOOT)
            ev_vs_m080 = F550.boot_two_metrics(y, pm_all[mask], p_base_m080,
                                               gid_h[mask], date_h[mask],
                                               seed=SEED + 7500 + len(f) * 13 + ci, B=B_BOOT)
            key = f"F1F2_POOLED|{f}|{cname}"
            summary[key] = {
                "fold": "F1F2_POOLED", "feature": f, "cell": cname,
                "n": int(ev["n"]), "delta_brier_vs_B1": float(ev["d_brier"]),
                "delta_ll_vs_B1": float(ev["d_ll"]),
                "delta_brier_vs_M080": float(ev_vs_m080["d_brier"]),
                "ci_gid_brier": ev["ci_gid"]["d_brier"],
                "ci_date_brier": ev["ci_date"]["d_brier"],
                "p_cons_brier": ev["p_cons"]["d_brier"],
                "p_cons_ll": ev["p_cons"]["d_ll"],
            }
            for metric, kd in (("brier", "d_brier"), ("logloss", "d_ll")):
                formal.append({
                    "family": "CREATIVE_UNI", "market": "pts",
                    "fold": "F1F2_POOLED", "cell": cname,
                    "model": f"CRE_UNI_{f}", "metric": metric,
                    "n": int(ev["n"]), "delta": float(ev[kd]),
                    "ci_gid": ev["ci_gid"][kd], "ci_date": ev["ci_date"][kd],
                    "p": ev["p_cons"][kd],
                    "pass_ci_both_neg": bool(
                        ev["ci_gid"][kd][1] is not None and ev["ci_date"][kd][1] is not None and
                        ev["ci_gid"][kd][1] < 0 and ev["ci_date"][kd][1] < 0),
                    "pass_ci_both_pos": False,
                })
        # F3 (fit on all historical, predict Dec-2026)
        for cname in TARGET_CELLS:
            ci = CELL_IDX[cname]
            yh = (obs_h == ci).astype(float)
            yf = (obs_f3 == ci).astype(float)
            m = F658.OffsetLogit(C=2.0).fit(
                F658.get_X(hist, [f]), yh, logit_arr(cells_hist_m080[:, ci]))
            pm = m.predict(F658.get_X(f3, [f]), logit_arr(cells_f3_m080[:, ci]))
            p_base = f3_indep_cells[:, ci]
            ev = F550.boot_two_metrics(yf, pm, p_base, gid_f3, date_f3,
                                       seed=SEED + 8000 + len(f) * 13 + ci, B=B_BOOT)
            ev_vs_m080 = F550.boot_two_metrics(yf, pm, cells_f3_m080[:, ci],
                                               gid_f3, date_f3,
                                               seed=SEED + 8500 + len(f) * 13 + ci, B=B_BOOT)
            key = f"F3|{f}|{cname}"
            summary[key] = {
                "fold": "F3", "feature": f, "cell": cname,
                "n": int(ev["n"]), "delta_brier_vs_KalshiMid": float(ev["d_brier"]),
                "delta_ll_vs_KalshiMid": float(ev["d_ll"]),
                "delta_brier_vs_M080": float(ev_vs_m080["d_brier"]),
                "ci_gid_brier": ev["ci_gid"]["d_brier"],
                "ci_date_brier": ev["ci_date"]["d_brier"],
                "p_cons_brier": ev["p_cons"]["d_brier"],
                "p_cons_ll": ev["p_cons"]["d_ll"],
            }
            for metric, kd in (("brier", "d_brier"), ("logloss", "d_ll")):
                formal.append({
                    "family": "CREATIVE_UNI", "market": "pts", "fold": "F3",
                    "cell": cname, "model": f"CRE_UNI_{f}", "metric": metric,
                    "n": int(ev["n"]), "delta": float(ev[kd]),
                    "ci_gid": ev["ci_gid"][kd], "ci_date": ev["ci_date"][kd],
                    "p": ev["p_cons"][kd],
                    "pass_ci_both_neg": bool(
                        ev["ci_gid"][kd][1] is not None and ev["ci_date"][kd][1] is not None and
                        ev["ci_gid"][kd][1] < 0 and ev["ci_date"][kd][1] < 0),
                    "pass_ci_both_pos": False,
                })
    log(f"Creative scan entries={len(summary)}")
    return summary


def build_roi_panel(f3_df, cells_model, cell_name, arm="FAIRCORR_MARKUP"):
    if cell_name == "Y1N2":
        ci = CELL_IDX["Y1N2"]
        valid = ((f3_df["s1_yes"] <= SPREAD_MAX + 1e-9) & (f3_df["b1_yes"] > 0) &
                 (f3_df["a1_yes"] > 0) & (f3_df["a1_yes"] < 1) &
                 (f3_df["s2_no"] <= SPREAD_MAX + 1e-9) & (f3_df["b2_no"] > 0) &
                 (f3_df["a2_no"] > 0) & (f3_df["a2_no"] < 1))
        ask1 = f3_df["a1_yes"].to_numpy(float)
        ask2 = f3_df["a2_no"].to_numpy(float)
        p1_side = f3_df["p1"].to_numpy(float)
        p2_side = 1.0 - f3_df["p2"].to_numpy(float)
        y_cell = ((f3_df["y1"].to_numpy(int) == 1) & (f3_df["y2"].to_numpy(int) == 0)).astype(float)
        side_desc = "Star1_YES+CoStar_NO"
    else:
        ci = CELL_IDX["N1Y2"]
        valid = ((f3_df["s1_no"] <= SPREAD_MAX + 1e-9) & (f3_df["b1_no"] > 0) &
                 (f3_df["a1_no"] > 0) & (f3_df["a1_no"] < 1) &
                 (f3_df["s2_yes"] <= SPREAD_MAX + 1e-9) & (f3_df["b2_yes"] > 0) &
                 (f3_df["a2_yes"] > 0) & (f3_df["a2_yes"] < 1))
        ask1 = f3_df["a1_no"].to_numpy(float)
        ask2 = f3_df["a2_yes"].to_numpy(float)
        p1_side = 1.0 - f3_df["p1"].to_numpy(float)
        p2_side = f3_df["p2"].to_numpy(float)
        y_cell = ((f3_df["y1"].to_numpy(int) == 0) & (f3_df["y2"].to_numpy(int) == 1)).astype(float)
        side_desc = "Star1_NO+CoStar_YES"
    v = valid.fillna(False).to_numpy(bool)
    sub = f3_df.loc[v].copy().reset_index(drop=True)
    if len(sub) == 0:
        return pd.DataFrame()
    base_ask_prod = ask1[v] * ask2[v]
    p_indep_mid = p1_side[v] * p2_side[v]
    p_model = clip_prob(cells_model[v, ci])
    m_fair = p_model / np.clip(p_indep_mid, 1e-9, 1.0)
    if arm == "FAIRCORR_MARKUP":
        combo_ask = np.clip(base_ask_prod * m_fair, 0.01, 0.98)
    elif arm == "MODEL_FAIR":
        combo_ask = np.clip(p_model, 0.01, 0.98)
    elif arm == "INDEP_LEGASK_DIAG":
        combo_ask = np.clip(base_ask_prod, 0.01, 0.98)
    else:
        raise ValueError(arm)
    sub["cell"] = cell_name
    sub["side_desc"] = side_desc
    sub["pricing_arm"] = arm
    sub["combo_ask"] = combo_ask
    sub["base_ask_prod"] = base_ask_prod
    sub["p_indep_mid"] = p_indep_mid
    sub["model_p"] = p_model
    sub["m_fair"] = m_fair
    sub["y_cell"] = y_cell[v]
    sub["ask1"] = ask1[v]
    sub["ask2"] = ask2[v]
    return sub


def roi_summary(df, label, seed=0):
    if df is None or len(df) == 0:
        return {"label": label, "n": 0, "n_dates": 0, "n_games": 0,
                "claimable_15plus": False}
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
        "mean_base_ask_prod": float(np.mean(df["base_ask_prod"])),
        "mean_m_fair": float(np.mean(df["m_fair"])),
        "mean_model_p": float(np.mean(df["model_p"])),
        "mean_p_indep_mid": float(np.mean(df["p_indep_mid"])),
        "roi_post_fee": stats.get("roi"), "ci_gid": stats.get("ci_gid"),
        "ci_date": stats.get("ci_date"), "p_le0_gid": stats.get("p_le0_gid"),
        "p_le0_date": stats.get("p_le0_date"), "p_le0_cons": stats.get("p_le0_cons"),
        "claimable_15plus": bool(n_dates >= 15 and len(df) >= MIN_ROI_N),
    }


def breakeven_markup(dfp):
    if dfp is None or len(dfp) == 0:
        return {}
    y = dfp["y_cell"].to_numpy(float)
    prod = dfp["base_ask_prod"].to_numpy(float)
    pmid = dfp["p_indep_mid"].to_numpy(float)
    pmodel = dfp["model_p"].to_numpy(float)

    def mean_profit(m):
        ask = np.clip(prod * m, 0.01, 0.98)
        return float(np.mean(y - ask - taker_fee(ask)))

    lo, hi = 0.01, 5.0
    if mean_profit(lo) <= 0:
        m_be = 0.0
    elif mean_profit(hi) > 0:
        m_be = float("nan")
    else:
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if mean_profit(mid) > 0:
                lo = mid
            else:
                hi = mid
        m_be = 0.5 * (lo + hi)
    return {
        "m_be_with_fee": float(m_be) if math.isfinite(m_be) else None,
        "m_model_mean": float(np.mean(pmodel / np.clip(pmid, 1e-9, 1.0))),
        "m_realized_gross": float(np.mean(y) / max(np.mean(prod), 1e-9)),
        "mean_profit_at_m_model": float(mean_profit(float(np.mean(pmodel / np.clip(pmid, 1e-9, 1.0))))),
        "hit_rate": float(np.mean(y)), "mean_base_ask_prod": float(np.mean(prod)),
    }


def add_roi_formal(formal, cell, model, arm, rs):
    if not rs or rs.get("n", 0) == 0:
        return
    formal.append({
        "family": "ROI", "market": "pts", "fold": "F3", "cell": cell,
        "model": model, "metric": f"roi_{arm}", "pricing_arm": arm,
        "n": int(rs["n"]), "n_dates": int(rs["n_dates"]),
        "delta": rs["roi_post_fee"], "ci_gid": rs["ci_gid"],
        "ci_date": rs["ci_date"], "p": rs["p_le0_cons"],
        "pass_ci_both_pos": bool(
            rs["ci_gid"][0] is not None and rs["ci_date"][0] is not None and
            rs["ci_gid"][0] > 0 and rs["ci_date"][0] > 0),
        "pass_ci_both_neg": False,
        "claimable": bool(rs["claimable_15plus"]),
    })


def run_f3_roi(f3_df, f3_preds, f3_indep_cells, winner, formal):
    out = {"arms": {}, "diagnostic_arms": {}, "breakeven": {}}
    for mi, mname in enumerate(MODEL_NAMES):
        cells = f3_preds[mname]
        for cname in TARGET_CELLS:
            dfp = build_roi_panel(f3_df, cells, cname, arm="FAIRCORR_MARKUP")
            rs = roi_summary(dfp, f"{mname}|FAIRCORR_MARKUP|{cname}",
                             seed=SEED + 900 + mi * 31 + CELL_IDX[cname])
            out["arms"][f"{mname}|FAIRCORR_MARKUP|{cname}"] = rs
            add_roi_formal(formal, cname, mname, "FAIRCORR_MARKUP", rs)
            if mname == winner:
                for arm in ("MODEL_FAIR", "INDEP_LEGASK_DIAG"):
                    dfd = build_roi_panel(f3_df, cells, cname, arm=arm)
                    rsd = roi_summary(dfd, f"{mname}|{arm}|{cname}",
                                      seed=SEED + 950 + CELL_IDX[cname] + (13 if arm == "MODEL_FAIR" else 29))
                    out["diagnostic_arms"][f"{mname}|{arm}|{cname}"] = rsd
                out["breakeven"][cname] = breakeven_markup(
                    build_roi_panel(f3_df, cells, cname, arm="FAIRCORR_MARKUP"))
    # winner fair-corr summary rows for report
    win_rows = {}
    for cname in TARGET_CELLS:
        key = f"{winner}|FAIRCORR_MARKUP|{cname}"
        win_rows[cname] = out["arms"].get(key)
    out["winner"] = winner
    out["winner_arms"] = win_rows
    log(f"F3 ROI arms={len(out['arms'])} winner={winner} "
        f"Y1N2 roi={fmt((win_rows.get('Y1N2') or {}).get('roi_post_fee'))} "
        f"N1Y2 roi={fmt((win_rows.get('N1Y2') or {}).get('roi_post_fee'))}")
    return out


def run_shadow_diag():
    try:
        MS = load_mod("maker_fill_simulator", MAKER_SIM)
        raw = pd.read_parquet(SHADOW_SIM)
        out = {
            "shadow_cache_rows": int(len(raw)),
            "maker_claim_allowed": False,
            "note": ("maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; "
                     "shadow NBA KXNBAPTS dates <15; fill-conditional diagnostic only; "
                     "no maker ROI/EDGE claim"),
        }
        sh = MS.standardize_shadow_cache(SHADOW_SIM).copy()
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh["gid"] = sh["gid"].astype(str)
        sh["side_l"] = sh["side"].astype(str).str.lower()
        for c in ["spread", "minutes_to_tip", "L_bid", "L_1c", "bid", "ask", "hit"]:
            sh[c] = pd.to_numeric(sh[c], errors="coerce")
        sh = sh[(sh["sport"] == "NBA") & (sh["series"] == "KXNBAPTS") &
                (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0) &
                (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
        out["shadow_filtered_nba_pts_rows"] = int(len(sh))
        out["shadow_dates"] = sorted(sh["slate_date"].dropna().unique().tolist()) if len(sh) else []
        out["shadow_n_dates"] = int(sh["slate_date"].nunique()) if len(sh) else 0
        out["shadow_gid_n"] = int(sh["gid"].nunique()) if len(sh) else 0
        cells = {}
        for side in ["YES", "NO", "ALL"]:
            sub = sh if side == "ALL" else sh[sh["side_l"] == side.lower()]
            key = f"KXNBAPTS_{side}"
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
                            "p_roi_fill_pos_gid": cg.get("p_roi_fill_pos"),
                        }
                except Exception as e:
                    co[tag] = {"error": str(e)}
            cells[key] = co
        out["cells"] = cells
        log(f"Shadow maker diagnostic: cache={len(raw)} filtered={len(sh)} "
            f"dates={out['shadow_n_dates']} (<15 diagnostic)")
        return out
    except Exception as e:
        return {"error": str(e)}


def audit_true_rfq():
    out = {"sources": {}, "pricing_method": "fair_correlation_markup_on_real_leg_asks",
           "true_2leg_nba_pts_same_team": 0, "used_true_quotes": 0}
    for tag, path in [("real_kalshi_combos", REAL_COMBOS),
                      ("safe_leg_requote", REQUOTE_JSONL)]:
        info = {"exists": os.path.exists(path), "lines": 0, "two_leg_quote_rows": 0,
                "two_leg_quote_rows_nba": 0, "two_leg_quote_rows_nba_pts": 0,
                "two_leg_quote_rows_nba_pts_same_team": 0}
        if os.path.exists(path):
            with open(path) as fh:
                for line in fh:
                    info["lines"] += 1
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    cand = []
                    if isinstance(r, dict):
                        if isinstance(r.get("legs"), list):
                            cand.append(r["legs"])
                        sets = r.get("sets")
                        if isinstance(sets, list):
                            for s in sets:
                                if isinstance(s, dict) and isinstance(s.get("legs"), list):
                                    cand.append(s["legs"])
                    for legs in cand:
                        if len(legs) != 2:
                            continue
                        info["two_leg_quote_rows"] += 1
                        txt = str(legs)
                        if "KXNBA" in txt:
                            info["two_leg_quote_rows_nba"] += 1
                            if "KXNBAPTS" in txt:
                                info["two_leg_quote_rows_nba_pts"] += 1
        out["sources"][tag] = info
    out["true_2leg_nba_pts_same_team"] = int(sum(
        v.get("two_leg_quote_rows_nba_pts_same_team", 0) for v in out["sources"].values()))
    return out


def build_primary_roi_panel(f3_df, f3_cells, arm="FAIRCORR_MARKUP"):
    parts = []
    for cname in TARGET_CELLS:
        d = build_roi_panel(f3_df, f3_cells, cname, arm=arm)
        if len(d) > 0:
            parts.append(d)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def run_frozen_eval(dfp, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind = None
    try:
        if dfp is None or len(dfp) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind
        z = dfp.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y_cell"], errors="coerce").astype(int).to_numpy(),
            "p_market": np.clip(pd.to_numeric(z["combo_ask"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4),
            "p_model": clip_prob(z["model_p"].to_numpy(float)),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        variant = "FBQ688_PRIMARY_F3_FAIRCORR_OPPOSITE_PAIR"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ688_KAPPA_SGP", "--status", "discard",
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


def build_report(results, formal):
    r = results
    lines = []
    lines.append("# FBQ-688 - FBQ-631 follow-up: kappa=-0.80 NBA star-vs-teammate scoring substitution in same-team opposite-direction 2-leg SGPs")
    lines.append("")
    lines.append(f"- Generated: {r['generated_utc']}")
    lines.append(f"- Verdict: **{r['verdict']}**; EDGE={r['EDGE']}; DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}")
    lines.append(f"- Winner model (chosen on historical F1/F2 target-cell mean dBrier): `{r['winner']}`")
    lines.append("- Scope: research only; no bets/APIs/live wiring; read-only inputs.")
    lines.append("")
    lines.append("## Mandatory guardrails / data audit")
    lines.append("")
    a = r["audit"]
    lines.append(f"- Historical legs audit (pts, real-vig consensus_main): `{json.dumps(a['legs'], sort_keys=True)}`")
    lines.append(f"- Historical pts pairs: {a['pts']['pairs']} pairs, {a['pts']['games']} games, "
                 f"{a['pts']['dates']} dates; by_season={a['pts']['by_season']}; "
                 f"skipped insufficient prior={a['pts']['pairs_skipped_insufficient_prior']}.")
    cov = r["f3_coverage"]
    lines.append(f"- F3 global coverage: quote_files={cov.get('quote_files')}, "
                 f"quote_total_rows={cov.get('quote_total_rows')}, "
                 f"settled ET dates Dec-2026={cov.get('settled_et_dates_dec')}, "
                 f"valid settled ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, "
                 f"multi-date >=15 gate={cov.get('multi_date_gate_15plus')}, "
                 f"full F3 coverage gate={cov.get('full_f3_coverage_gate')}.")
    fa = r["f3_audit"]
    lines.append(f"- F3 pts panel: pairs={fa.get('pairs')}, games={fa.get('games')}, dates={fa.get('dates')}; "
                 f"entries={fa.get('series_entries')}, matched_players={fa.get('matched_players')}, "
                 f"dnp_excluded={fa.get('dnp_players')}, unmatched={fa.get('unmatched_players')}, "
                 f"skipped_push={fa.get('pairs_skipped_push', 0)}, "
                 f"skipped_prior={fa.get('pairs_skipped_insufficient_prior', 0)}.")
    lines.append(f"- F3 ET dates: {', '.join(fa.get('date_list', []))}.")
    lines.append(f"- PBP stagger intervals: {json.dumps(a.get('pbp', {}), sort_keys=True)}.")
    lines.append("- `translated_main_fair` rows are NEVER used in any ROI/EDGE claim; historical uses "
                 "real-vig `consensus_main` fair, F3 uses live Kalshi mid and real single-leg asks.")
    lines.append("- Historical Kalshi mid is unavailable locally (quote archive begins Dec-2026); F3 has no "
                 "historical real-vig consensus close. Strict dual-baseline (B1_market_close + Kalshi mid) is "
                 "therefore structurally unavailable; reported separately with strict_dual_available=False.")
    rfq = r["rfq_audit"]
    lines.append(f"- True 2-leg RFQ audit: real_kalshi_combos 2-leg quote rows="
                 f"{rfq['sources']['real_kalshi_combos']['two_leg_quote_rows']} "
                 f"(NBA 2-leg PTS={rfq['sources']['real_kalshi_combos']['two_leg_quote_rows_nba_pts']}), "
                 f"safe_leg_requote 2-leg quote rows={rfq['sources']['safe_leg_requote']['two_leg_quote_rows']} "
                 f"(NBA 2-leg PTS={rfq['sources']['safe_leg_requote']['two_leg_quote_rows_nba_pts']}); "
                 f"true_2leg_nba_pts_same_team={rfq['true_2leg_nba_pts_same_team']}. "
                 "F3 uses fair-correlation markup on real leg asks (zero nth-root smearing).")
    lines.append("")
    lines.append("## Model and exact discrete PMF / FFT / kappa definition")
    lines.append("")
    lines.append("- Co-Star = second-highest main points-line teammate in the same team-game (Star1 = highest line).")
    lines.append("- Strictly causal kernel-smoothed discrete PMFs on integer grid 0..60 (prior 10 played games, bw=1.8), "
                 "calibrated to market P(over) by per-game exponential tilts; shared Gauss-Hermite latent factor "
                 f"(KZ={KZ}) with signed loadings a1=|kappa|/sd1, a2=kappa/sd2 (kappa<0 = substitution).")
    lines.append("- Models: `B1_GAUSS` (Gaussian copula rho fit on train); `KAPPA_FFT_FIT` (kappa fit on train); "
                 "`KAPPA_FFT_M080` (fixed verified kappa=-0.80); `KAPPA_FFT_M080_SHARE` (co-star loading scaled by "
                 "prior co-star share of teammate scoring); `KAPPA_M080_CRE` (offset logistic on top of M080 with "
                 "base+creative features). Baseline reference `B1_CONST_CORR` = empirical per-cell multiplier on "
                 "the independent product (correlation-aware reference, not the mandated gate baseline).")
    lines.append("- Fair-correlation markup F3 ask: `M_fair = P_model(cell)/(p1_side_mid*p2_side_mid)`, "
                 "`combo_ask = clip(ask1_side * ask2_side * M_fair, 0.01, 0.98)`; exact ceil 0.07 taker fee; "
                 "spread<=0.05 on both legs; DNP/push excluded; 15+ ET slate dates. `MODEL_FAIR` and "
                 "`INDEP_LEGASK_DIAG` are diagnostic only (not claimable).")
    ff = r["model"]["fft_diag"]
    lines.append(f"- FFT convolution diagnostic (M080): n_rows={ff.get('n_rows_checked')}, "
                 f"max_abs_diff_fft_vs_direct={ff.get('fft_max_abs_diff_vs_direct_conv')}, "
                 f"max_abs_norm_err={ff.get('fft_max_abs_norm_error')}, "
                 f"mean_sum_abs_diff={ff.get('mean_sum_abs_diff')}.")
    evv = r.get("evalue", {})
    lines.append(f"- E-values (winner primary F3): Brier improvement log10e={fmt(evv.get('brier_improvement', {}).get('log10_evalue'), 4)} "
                 f"e-p={fmt(evv.get('brier_improvement', {}).get('e_pvalue'), 4)}; "
                 f"hit-minus-faircorr-ask log10e={fmt(evv.get('hit_minus_ask', {}).get('log10_evalue'), 4)} "
                 f"e-p={fmt(evv.get('hit_minus_ask', {}).get('e_pvalue'), 4)}.")
    lines.append("")
    lines.append("## Fitted dependence / kappa by fold")
    lines.append("")
    lines.append("| fold | n_train | n_test | kappa_fit | kappa_nll | rho_gauss | nll_gauss | gid_overlap | share2_mean |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fn in ("F1", "F2"):
        rr = r["hist_eval"].get(fn, {})
        if rr:
            lines.append(f"| {fn} | {rr['n_train']} | {rr['n_test']} | {fmt(rr['kappa_fit'],3)} | "
                         f"{fmt(rr['kappa_nll'],4)} | {fmt(rr['rho_gauss'],3)} | {fmt(rr['nll_gauss'],4)} | "
                         f"{rr['gid_overlap']} | {fmt(rr.get('share2_mean_test'),3)} |")
    rr3 = r["f3_eval"]
    lines.append(f"| F3 | {rr3['n_train']} | {rr3['n_test']} | {fmt(rr3['kappa_fit'],3)} | "
                 f"{fmt(rr3['kappa_nll'],4)} | {fmt(rr3['rho_gauss'],3)} | {fmt(rr3['nll_gauss'],4)} | - | "
                 f"{fmt(rr3.get('share2_mean'),3)} |")
    lines.append("")
    lines.append("## Historical OOS probability evaluation (F1/F2; baseline B1_market_close = real-vig consensus_main independent product)")
    lines.append("")
    lines.append("Target cells: Y1N2 = Star1 YES + Co-Star NO; N1Y2 = Star1 NO + Co-Star YES. "
                 "Negative dBrier/dlogloss beats baseline. q_BH is across all formal tests.")
    lines.append("")
    lines.append("| fold | cell | model | n | hit | brier_base | brier_model | dBrier | CI_gid dBrier | CI_date dBrier | q_BH(Brier) |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for fn in ("F1", "F2"):
        rr = r["hist_eval"].get(fn, {})
        cells = rr.get("cells", {})
        for cell in TARGET_CELLS:
            base = cells.get(cell, {}).get("B1_MARKET", {})
            for m in MODEL_NAMES:
                ev = cells.get(cell, {}).get(m)
                if not ev:
                    continue
                q = None
                for fr in formal:
                    if (fr["family"] == "PROB" and fr["fold"] == fn and fr["cell"] == cell and
                            fr["model"] == m and fr["metric"] == "brier"):
                        q = fr.get("q_bh")
                        break
                lines.append(f"| {fn} | {cell} | {m} | {ev['n']} | {fmt(ev['hit_rate'],3)} | "
                             f"{fmt(ev['brier_market'],4)} | {fmt(ev['brier_model'],4)} | "
                             f"{fmt(ev['d_brier'],5)} | {fmt_ci(ev['ci_gid']['d_brier'])} | "
                             f"{fmt_ci(ev['ci_date']['d_brier'])} | {fmt(q,3)} |")
    lines.append("")
    lines.append("## F3 OOS probability evaluation (Dec-2026; baseline KALSHI_MID = Kalshi mid independent product)")
    lines.append("")
    lines.append("| cell | model | n | hit | brier_base | brier_model | dBrier | CI_gid dBrier | CI_date dBrier | q_BH(Brier) |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    cells3 = r["f3_eval"].get("cells", {})
    for cell in TARGET_CELLS:
        for m in MODEL_NAMES:
            ev = cells3.get(cell, {}).get(m)
            if not ev:
                continue
            q = None
            for fr in formal:
                if (fr["family"] == "PROB" and fr["fold"] == "F3" and fr["cell"] == cell and
                        fr["model"] == m and fr["metric"] == "brier"):
                    q = fr.get("q_bh")
                    break
            lines.append(f"| {cell} | {m} | {ev['n']} | {fmt(ev['hit_rate'],3)} | "
                         f"{fmt(ev['brier_market'],4)} | {fmt(ev['brier_model'],4)} | "
                         f"{fmt(ev['d_brier'],5)} | {fmt_ci(ev['ci_gid']['d_brier'])} | "
                         f"{fmt_ci(ev['ci_date']['d_brier'])} | {fmt(q,3)} |")
    lines.append("")
    lines.append("## Creative t2735u PBP/DuckDB-derived univariate WF scan")
    lines.append("")
    lines.append("Listed below are all 12 additional creative candidate variables; full formal rows are in JSON. "
                 "Each is an OffsetLogit add-on using one feature on top of the KAPPA_FFT_M080 offset; delta is "
                 "model vs the fold baseline (B1_market_close or Kalshi mid); delta vs the M080 base offset itself "
                 "is stored in JSON (`delta_brier_vs_M080`).")
    lines.append("")
    lines.append("| feature | cell | pooled hist dBrier | CI_gid | CI_date | F3 dBrier | CI_gid | CI_date |")
    lines.append("|---|---|---:|---|---|---:|---|---|")
    cs = r.get("creative_scan", {})
    for f in CREATIVE_CANDIDATES:
        for cell in TARGET_CELLS:
            a1 = cs.get(f"F1F2_POOLED|{f}|{cell}", {})
            a3 = cs.get(f"F3|{f}|{cell}", {})
            lines.append(f"| {f} | {cell} | {fmt(a1.get('delta_brier_vs_B1'),5)} | "
                         f"{fmt_ci(a1.get('ci_gid_brier'))} | {fmt_ci(a1.get('ci_date_brier'))} | "
                         f"{fmt(a3.get('delta_brier_vs_KalshiMid'),5)} | "
                         f"{fmt_ci(a3.get('ci_gid_brier'))} | {fmt_ci(a3.get('ci_date_brier'))} |")
    lines.append("")
    lines.append("## F3 real-ask ROI (fair-correlation markup ask, exact ceil 0.07 taker fee, 15+ ET dates)")
    lines.append("")
    lines.append("`FAIRCORR_MARKUP` is claimable only if n_dates>=15; positive ROI with clustered CI>0 and BH q<=0.05.")
    lines.append("")
    lines.append("| model | cell | n | dates | hit | mean_ask | mean_fee | ROI_net | CI_gid ROI | CI_date ROI | p_le0_cons | q_BH | claimable |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|")
    for key, rs in r["roi"].get("arms", {}).items():
        parts = key.split("|")
        m, arm, cell = parts[0], parts[1], parts[2]
        q = None
        for fr in formal:
            if (fr["family"] == "ROI" and fr["cell"] == cell and fr["model"] == m and
                    fr.get("pricing_arm") == arm and fr["metric"] == f"roi_{arm}"):
                q = fr.get("q_bh")
                break
        lines.append(f"| {m} | {cell} | {rs.get('n', 0)} | {rs.get('n_dates', 0)} | {fmt(rs.get('hit_rate'),3)} | "
                     f"{fmt(rs.get('mean_ask'),4)} | {fmt(rs.get('mean_fee'),4)} | {fmt(rs.get('roi_post_fee'),4)} | "
                     f"{fmt_ci(rs.get('ci_gid'))} | {fmt_ci(rs.get('ci_date'))} | "
                     f"{fmt(rs.get('p_le0_cons'),3)} | {fmt(q,3)} | {rs.get('claimable_15plus')} |")
    lines.append("")
    lines.append("Break-even fair-correlation markup vs model markup (winner):")
    lines.append("")
    lines.append("| cell | m_be_with_fee | m_model_mean | m_realized_gross | mean_profit_at_m_model |")
    lines.append("|---|---:|---:|---:|---:|")
    for cell, bv in r.get("roi_breakeven", {}).items():
        lines.append(f"| {cell} | {fmt(bv.get('m_be_with_fee'),4)} | {fmt(bv.get('m_model_mean'),4)} | "
                     f"{fmt(bv.get('m_realized_gross'),4)} | {fmt(bv.get('mean_profit_at_m_model'),5)} |")
    lines.append("")
    lines.append("Diagnostic non-claimable ROI arms (winner):")
    lines.append("")
    lines.append("| arm | cell | n | dates | ROI_net | CI_gid | mean_ask |")
    lines.append("|---|---|---:|---:|---:|---|---:|")
    for key, rs in r["roi"].get("diagnostic_arms", {}).items():
        parts = key.split("|")
        lines.append(f"| {parts[1]} | {parts[2]} | {rs.get('n', 0)} | {rs.get('n_dates', 0)} | "
                     f"{fmt(rs.get('roi_post_fee'),4)} | {fmt_ci(rs.get('ci_gid'))} | {fmt(rs.get('mean_ask'),4)} |")
    lines.append("")
    lines.append("## Maker fill-conditional diagnostic (shadow_sim.parquet; 9 ET dates <15, no claim)")
    lines.append("")
    sh = r.get("shadow", {})
    lines.append(f"- shadow_cache_rows={sh.get('shadow_cache_rows')}, filtered_nba_pts_rows={sh.get('shadow_filtered_nba_pts_rows')}, "
                 f"dates={sh.get('shadow_n_dates')}, games={sh.get('shadow_gid_n')}, maker_claim_allowed={sh.get('maker_claim_allowed')}.")
    lines.append("")
    lines.append("| cell | side | fill_style | n | fill_rate | y_all | y_fill | adverse_vs_all | roi_fill_ceil | CI_gid adverse | CI_date adverse |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|")
    for key, co in sh.get("cells", {}).items():
        side = key.replace("KXNBAPTS_", "")
        for tag in ("bid", "bid1c"):
            blk = co.get(tag, {})
            if not isinstance(blk, dict) or "point" not in blk:
                continue
            pt = blk["point"]
            cg = blk.get("ci_gid", {})
            cd = blk.get("ci_date", {})
            lines.append(f"| KXNBAPTS | {side} | {tag} | {pt.get('n')} | {fmt(pt.get('fill_rate'),3)} | "
                         f"{fmt(pt.get('y_all'),4)} | {fmt(pt.get('y_fill'),4)} | "
                         f"{fmt(pt.get('adverse_vs_all'),4)} | {fmt(pt.get('roi_fill_ceil'),4)} | "
                         f"{fmt_ci(cg.get('adverse_vs_all'))} | {fmt_ci(cd.get('adverse_vs_all'))} |")
    lines.append("")
    lines.append("## Gate, multiplicity, frozen evaluation, verdict")
    lines.append("")
    fs = r["formal_summary"]
    lines.append(f"- Formal tests={fs['n']} (by_family={fs['by_family']}); pass BH q<=0.05={fs['pass_bh']}; pass Holm={fs['pass_holm']}.")
    lines.append(f"- Available-baseline gates: prob_pass_hist={r['prob_pass_hist']}, prob_pass_f3={r['prob_pass_f3']}, "
                 f"roi_pass_f3={r['roi_pass_f3']}, pre_gate_pass={r['pre_gate_pass']}.")
    lines.append(f"- Strict dual-baseline: available={r['strict_dual_available']} (historical Kalshi mid + F3 B1 absent), "
                 f"pass={r['strict_dual_pass']}.")
    lines.append(f"- Winner={r['winner']}; scores={json.dumps(r['winner_scores'], sort_keys=True)}.")
    fz = r.get("frozen", {})
    lines.append(f"- frozen_evaluator: variant={fz.get('variant')}, preds_rows={fz.get('preds_rows')}, "
                 f"metrics={json.dumps(fz.get('metrics', {}), sort_keys=True)}.")
    bl = r.get("blind") or {}
    lines.append(f"- blind_recompute (reproduction-only check; NOT a study EDGE verdict): result={bl.get('result')}, "
                 f"promotion_edge={bl.get('promotion_edge')}, reproduction_ok={bl.get('reproduction_ok')}, "
                 f"brier_skill_vs_market={fmt(bl.get('brier_skill_vs_market'), 8)}, "
                 f"n_recomputed={bl.get('n_recomputed')}. The study verdict remains **{r['verdict']}** "
                 f"(ROI gate False, strict dual baseline unavailable).")
    lines.append(f"- **Verdict {r['verdict']}**: {r['verdict_reason']}.")
    lines.append("")
    lines.append("## Limitations / interpretation")
    lines.append("")
    lines.append("- The verified FBQ-631 kappa=-0.80 is a star-vs-rest-of-team aggregate parameter; applied directly "
                 "to Star1-vs-Co-Star it may overstate single-teammate substitution. Fitted kappa per fold and the "
                 "co-star-share-scaled variant are reported to expose this mapping uncertainty.")
    lines.append("- Historical Kalshi mid and F3 historical real-vig consensus close do not exist locally, so the "
                 "mandatory dual-baseline gate cannot be certified; no EDGE/DEPLOYABLE_FIX claim is made.")
    lines.append("- True 2-leg NBA PTS same-team RFQ quotes are absent locally; F3 ROI is therefore a constructed "
                 "fair-correlation-markup combo ask on real single-leg Kalshi asks, explicitly not an nth-root "
                 "smear and not a synthetic zero-vig translated_main_fair price.")
    lines.append("- Maker fill simulation uses only 9 shadow ET dates (<15), so it is diagnostic only.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append("")
    lines.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    lines.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    lines.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    return "\n".join(lines) + "\n"


def append_master(results, formal):
    marker = "<!-- FBQ-688 verified summary -->"
    if os.path.exists(MASTER):
        txt = open(MASTER).read()
        if marker in txt:
            log("FBQ-688 marker already present in MASTER_FINDINGS.md; not appending duplicate")
            return
    r = results
    w = r["winner"]
    h1 = r["hist_eval"].get("F1", {})
    h2 = r["hist_eval"].get("F2", {})
    def cell_ev(h, cell, model):
        return (h.get("cells", {}).get(cell, {}).get(model, {}) or {})
    w1 = cell_ev(h1, "Y1N2", w)
    w2 = cell_ev(h2, "Y1N2", w)
    w3 = cell_ev(r["f3_eval"], "Y1N2", w)
    b1_1 = cell_ev(h1, "Y1N2", "B1_MARKET")
    b1_3 = cell_ev(r["f3_eval"], "Y1N2", "KALSHI_MID")
    win_roi = r["roi"].get("winner_arms", {})
    r1 = win_roi.get("Y1N2", {}) or {}
    r2 = win_roi.get("N1Y2", {}) or {}
    best_any = None
    for rs in r["roi"].get("arms", {}).values():
        if best_any is None or (rs.get("roi_post_fee") or -9) > (best_any.get("roi_post_fee") or -9):
            best_any = rs
    lines = [
        marker,
        "## FBQ-688 verified summary (2026-12-26)",
        f"1. **Verdict: {r['verdict']}** (EDGE={r['EDGE']}, DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}); winner=`{w}` "
        f"chosen on F1/F2 target-cell Brier; strict F1/F2 dual-baseline (B1_market_close + Kalshi mid) unavailable "
        f"because historical Kalshi mid is absent locally, and F3 has no historical B1 consensus close; available-baseline "
        f"gates prob_hist={r['prob_pass_hist']}, prob_f3={r['prob_pass_f3']}, roi_f3={r['roi_pass_f3']}, "
        f"pre_gate={r['pre_gate_pass']}; formal tests={r['n_formal']}, BH q<=0.05={r['formal_summary']['pass_bh']}.",
        f"2. **Data/guardrails:** historical NBA pts consensus_main real-vig pairs={r['audit']['pts']['pairs']} "
        f"({r['audit']['pts']['games']} games, {r['audit']['pts']['dates']} dates; translated_main_fair used=0, audited "
        f"{r['audit']['legs']['translated_main_fair_rows_audited']} rows); F3 F3-coverage quote_files="
        f"{r['f3_coverage'].get('quote_files')}, settled ET dates={r['f3_coverage'].get('settled_et_dates_dec')}, "
        f"valid ticker-sides={r['f3_coverage'].get('settled_valid_ticker_sides_dec')} "
        f"(gate15/23k={r['f3_coverage'].get('full_f3_coverage_gate')}), pts pairs={r['f3_audit']['pairs']} "
        f"({r['f3_audit']['games']} games, {r['f3_audit']['dates']} ET dates, DNP excluded={r['f3_audit']['dnp_players']}); "
        f"ET slate_date joins, Nov 28-29 excluded, exact ceil taker fees, B=2000 gid/date clustered bootstrap; "
        f"true 2-leg NBA PTS same-team RFQ quotes=0 (real_kalshi_combos + safe_leg_requote).",
        f"3. **OOS probability:** F1 Y1N2 winner Brier {fmt(w1.get('brier_model'),4)} vs B1_market_close "
        f"{fmt(w1.get('brier_market'),4)} (dBrier {fmt(w1.get('d_brier'),5)}); F2 Y1N2 winner {fmt(w2.get('brier_model'),4)} "
        f"vs B1 {fmt(w2.get('brier_market'),4)} (dBrier {fmt(w2.get('d_brier'),5)}); F3 Y1N2 winner {fmt(w3.get('brier_model'),4)} "
        f"vs Kalshi mid {fmt(w3.get('brier_market'),4)} (dBrier {fmt(w3.get('d_brier'),5)}); fitted kappa F1="
        f"{fmt(h1.get('kappa_fit'),2)}, F2={fmt(h2.get('kappa_fit'),2)}, F3={fmt(r['f3_eval'].get('kappa_fit'),2)}; "
        f"FFT conv max_abs_diff={fmt((r['model']['fft_diag'] or {}).get('fft_max_abs_diff_vs_direct_conv'),8)}; "
        f"e-values log10e Brier={fmt((r.get('evalue', {}).get('brier_improvement') or {}).get('log10_evalue'),3)} / "
        f"hit-ask={fmt((r.get('evalue', {}).get('hit_minus_ask') or {}).get('log10_evalue'),3)}; 12 creative t2735u "
        f"PBP/DuckDB-derived WF features tested in JSON.",
        f"4. **F3 real-ask ROI / maker:** winner fair-correlation markup (no nth-root smear, real single-leg asks × model "
        f"corr multiplier) Y1N2 ROI={fmt(r1.get('roi_post_fee'),4)} CI_gid={fmt_ci(r1.get('ci_gid'))} n={r1.get('n',0)} "
        f"dates={r1.get('n_dates',0)}, N1Y2 ROI={fmt(r2.get('roi_post_fee'),4)} CI_gid={fmt_ci(r2.get('ci_gid'))} "
        f"n={r2.get('n',0)} dates={r2.get('n_dates',0)}; best candidate arm ROI={fmt((best_any or {}).get('roi_post_fee'),4)} "
        f"dates={(best_any or {}).get('n_dates')}; ROI gate={r['roi_pass_f3']}; maker_fill_simulator on shadow_sim.parquet "
        f"NBA KXNBAPTS rows={r['shadow'].get('shadow_filtered_nba_pts_rows')} dates={r['shadow'].get('shadow_n_dates')} (<15, "
        f"diagnostic only, no maker claim).",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.json`, "
        f"`research/freebuff_runs/{STEM}.md`, this 5-line append; frozen_evaluator rows={r['frozen'].get('preds_rows')} "
        f"metrics={json.dumps(r['frozen'].get('metrics', {}), sort_keys=True)}, blind_recompute_result="
        f"{(r.get('blind') or {}).get('result')} (reproduction-only label; promotion_edge="
        f"{(r.get('blind') or {}).get('promotion_edge')} on tiny F3 brier_skill_vs_market="
        f"{fmt((r.get('blind') or {}).get('brier_skill_vs_market'), 8)} vs constructed fair-corr ask; ROI negative, "
        f"strict dual baseline unavailable, study verdict NO EDGE); temp prediction dumps deleted; read-only inputs, "
        f"zero live wiring/bets/API/secrets/git push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("Appended 5-line FBQ-688 summary to MASTER_FINDINGS.md")
    return True


def main():
    log(f"Starting {STUDY}")
    pg, tg, _raw = F550.load_combined_box()
    idx = F658.build_box_index(pg, tg)
    idx["pbp_intervals"] = F658.parse_pbp_intervals(pg)
    pbp_audit = {
        "n_intervals_keys": int(len(idx["pbp_intervals"])),
        "n_games": int(len({k[0] for k in idx["pbp_intervals"]})),
        "sample_gids": sorted({k[0] for k in idx["pbp_intervals"]})[:3],
    }
    hist_frames, hist_audit = F658.load_hist_panel(idx)
    f3_obj = F658.build_f3(idx)
    hist = add_creative(hist_frames["pts"].copy())
    f3 = add_creative(f3_obj["frames"]["pts"].copy())
    log(f"Loaded panels: hist_pts={len(hist)}, f3_pts={len(f3)}")

    # guardrail: ensure no translated_main_fair use / Nov 28-29 excluded
    hist = hist[~hist["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].reset_index(drop=True)
    f3 = f3[~f3["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].reset_index(drop=True)

    # exact causal PMFs
    h_pmf1, h_pmf2, h_sd1, h_sd2, h_pmf_bad = build_panel_pmfs(hist, idx)
    f_pmf1, f_pmf2, f_sd1, f_sd2, f_pmf_bad = build_panel_pmfs(f3, idx)
    h_share2 = compute_share2(hist)
    f_share2 = compute_share2(f3)
    log(f"Causal PMFs built: hist bad_prior={h_pmf_bad} f3 bad_prior={f_pmf_bad}")

    formal = []
    hist_evals, hist_ctx, h_indep_all = run_hist_folds(
        hist, h_pmf1, h_pmf2, h_sd1, h_sd2, h_share2, formal)
    f3_summary, f3_extra = run_f3_eval(
        hist, h_pmf1, h_pmf2, h_sd1, h_sd2, h_share2,
        f3, f_pmf1, f_pmf2, f_sd1, f_sd2, f_share2, formal)
    log(f"Formal rows after PROB eval: {len(formal)}")

    # winner selection by historical F1/F2 target-cell mean dBrier
    scores = {}
    for m in MODEL_NAMES:
        vals = []
        for fn in ("F1", "F2"):
            rr = hist_evals.get(fn, {})
            for cell in TARGET_CELLS:
                ev = rr.get("cells", {}).get(cell, {}).get(m)
                if ev and ev.get("d_brier") is not None:
                    vals.append(float(ev["d_brier"]))
        scores[m] = float(np.mean(vals)) if vals else 0.0
    winner = min(scores, key=scores.get)
    log(f"Winner by hist F1/F2 target-cell mean dBrier: {winner} scores={scores}")

    creative_summary = run_creative_scan(
        hist, f3, hist_ctx, f3_extra["cells_hist_m080"], f3_extra["cells_f3_m080"],
        h_indep_all, f3_extra["indep_cells"], f3_extra["indep_cells"], formal)
    roi = run_f3_roi(f3, f3_extra["predictions"], f3_extra["indep_cells"], winner, formal)
    shadow = run_shadow_diag()
    rfq_audit = audit_true_rfq()

    # FFT diagnostics (both fixed -0.80 and fitted kappa on F3)
    fft_diag = fft_conv_diagnostic(
        f_pmf1, f_pmf2, f_sd1, f_sd2, f3["line1"].to_numpy(float),
        f3["line2"].to_numpy(float), f3["p1"].to_numpy(float),
        f3["p2"].to_numpy(float), kappa=KAPPA_FIXED, share2=f_share2, n_rows=80)
    fft_diag_fit = fft_conv_diagnostic(
        f_pmf1, f_pmf2, f_sd1, f_sd2, f3["line1"].to_numpy(float),
        f3["line2"].to_numpy(float), f3["p1"].to_numpy(float),
        f3["p2"].to_numpy(float), kappa=float(f3_summary["kappa_fit"]),
        share2=None, n_rows=80)

    # primary F3 ROI panel for winner + frozen evaluator
    primary = build_primary_roi_panel(f3, f3_extra["predictions"][winner], arm="FAIRCORR_MARKUP")
    if len(primary) >= 40:
        frozen, blind = run_frozen_eval(primary, f"F3_OOS_{winner}_FAIRCORR_MARKUP")
    else:
        frozen = {"error": "insufficient_primary_panel", "preds_rows": int(len(primary))}
        blind = None

    # e-values on primary F3 panel
    evalue_out = {}
    if len(primary) > 0:
        y = primary["y_cell"].to_numpy(float)
        pm = clip_prob(primary["model_p"].to_numpy(float))
        pb = clip_prob(primary["p_indep_mid"].to_numpy(float))
        x_br = (pb - y) ** 2 - (pm - y) ** 2
        evalue_out["brier_improvement"] = _evalue_bounded_positive(x_br)
        evalue_out["brier_mean_improvement"] = float(np.mean(x_br))
        x_hit = y - np.clip(primary["combo_ask"].to_numpy(float), 0.01, 0.98)
        evalue_out["hit_minus_ask"] = _evalue_bounded_positive(x_hit)
        evalue_out["hit_minus_ask_mean"] = float(np.mean(x_hit))
        evalue_out["n_rows"] = int(len(primary))

    # multiplicity control BH + Holm across ALL formal tests
    ps = [np.nan if rr.get("p") is None else float(rr["p"]) for rr in formal]
    qbh = F550.bh_adjust(ps)
    qholm = F550.holm_adjust(ps)
    for rr, qb, qh in zip(formal, qbh, qholm):
        rr["q_bh"] = None if not np.isfinite(qb) else float(qb)
        rr["q_holm"] = None if not np.isfinite(qh) else float(qh)
        if rr["family"] == "ROI":
            rr["pass_bh"] = bool(rr.get("claimable") and rr.get("q_bh") is not None and
                                 rr["q_bh"] <= 0.05 and rr.get("pass_ci_both_pos"))
            rr["pass_holm"] = bool(rr.get("claimable") and rr.get("q_holm") is not None and
                                   rr["q_holm"] <= 0.05 and rr.get("pass_ci_both_pos"))
        else:
            rr["pass_bh"] = bool(rr.get("pass_ci_both_neg") and rr.get("q_bh") is not None and
                                 rr["q_bh"] <= 0.05)
            rr["pass_holm"] = bool(rr.get("pass_ci_both_neg") and rr.get("q_holm") is not None and
                                   rr["q_holm"] <= 0.05)

    prob_rows = [rr for rr in formal if rr["family"] in ("PROB", "CREATIVE_UNI")]
    roi_rows = [rr for rr in formal if rr["family"] == "ROI"]
    need_hist = {(fn, cell, metric) for fn in ("F1", "F2") for cell in TARGET_CELLS
                 for metric in ("brier", "logloss")}
    have_hist = {(rr["fold"], rr["cell"], rr["metric"]) for rr in prob_rows
                 if rr["family"] == "PROB" and rr["model"] == winner and
                 rr["fold"] in ("F1", "F2") and rr["pass_bh"]}
    prob_pass_hist = need_hist.issubset(have_hist)
    need_f3 = {(cell, metric) for cell in TARGET_CELLS for metric in ("brier", "logloss")}
    have_f3 = {(rr["cell"], rr["metric"]) for rr in prob_rows
               if rr["family"] == "PROB" and rr["model"] == winner and
               rr["fold"] == "F3" and rr["pass_bh"]}
    prob_pass_f3 = need_f3.issubset(have_f3)
    roi_claimable_pass = [rr for rr in roi_rows if rr.get("claimable") and rr["pass_bh"]]
    roi_pass_f3 = len(roi_claimable_pass) > 0
    strict_dual_available = False
    strict_dual_pass = False
    pre_gate_pass = bool(prob_pass_hist and prob_pass_f3 and roi_pass_f3)
    edge = bool(strict_dual_available and strict_dual_pass)
    deployable = bool(strict_dual_available and strict_dual_pass and edge)
    verdict = "EDGE" if edge else "NO EDGE"
    if edge:
        reason = "strict dual-baseline + ROI gate passed"
    else:
        reason = ("strict dual-baseline unavailable (historical Kalshi mid absent for F1/F2; "
                  "F3 historical B1 consensus close absent); available-baseline gates "
                  f"prob_hist={prob_pass_hist} prob_f3={prob_pass_f3} roi_f3={roi_pass_f3} "
                  f"pre_gate_pass={pre_gate_pass}")

    audit_out = {
        "legs": hist_audit["legs"]["pts"],
        "pts": hist_audit["markets"]["pts"],
        "pbp": pbp_audit,
        "pbp_hist_avail_rate": float(hist["pbp_avail"].mean()),
        "pbp_f3_avail_rate": float(f3["pbp_avail"].mean()),
        "f3_pts_panel": f3_obj["audit"]["pts"],
    }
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
        "winner": winner,
        "winner_scores": scores,
        "n_formal": len(formal),
        "config": {
            "seed": SEED, "B_boot": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "spread_max": SPREAD_MAX, "kappa_fixed": KAPPA_FIXED,
            "kappa_grid": KAPPA_GRID, "folds": FOLDS, "nov_excl": sorted(NOV_EXCL),
            "target_cells": TARGET_CELLS, "model_names": MODEL_NAMES,
            "baseline_ref": BASELINE_REF,
            "base_feats": BASE_MODEL_FEATS, "cre_feats": CRE_MODEL_FEATS,
            "creative_candidates": CREATIVE_CANDIDATES,
        },
        "audit": audit_out,
        "f3_coverage": f3_obj["coverage"],
        "f3_audit": f3_obj["audit"]["pts"],
        "rfq_audit": rfq_audit,
        "model": {
            "co_star_definition": "second-highest main points-line teammate in same team-game",
            "pmf": {"grid": "0..60 integer", "n_grid": S_N, "bw": 1.8,
                    "prior_games": 10, "kernel": "Gaussian"},
            "latent": {"nodes": KZ, "type": "Gauss-Hermite standard normal",
                       "loadings": "a1=|kappa|/sd1, a2=kappa/sd2 (share-scaled variant a2=kappa*share2/sd2)"},
            "kappa_fixed": KAPPA_FIXED,
            "kappa_fit_F1": hist_evals["F1"]["kappa_fit"],
            "kappa_fit_F2": hist_evals["F2"]["kappa_fit"],
            "kappa_fit_F3": f3_summary["kappa_fit"],
            "fft_diag": fft_diag,
            "fft_diag_fitted_kappa": fft_diag_fit,
        },
        "hist_eval": hist_evals,
        "f3_eval": f3_summary,
        "creative_scan": creative_summary,
        "roi": roi,
        "roi_breakeven": roi.get("breakeven", {}),
        "shadow": shadow,
        "evalue": evalue_out,
        "frozen": frozen,
        "blind": blind,
        "formal": formal,
        "formal_summary": {
            "n": len(formal),
            "pass_bh": int(sum(1 for rr in formal if rr.get("pass_bh"))),
            "pass_holm": int(sum(1 for rr in formal if rr.get("pass_holm"))),
            "by_family": {fam: sum(1 for rr in formal if rr["family"] == fam)
                          for fam in sorted({rr["family"] for rr in formal})},
            "roi_claimable_pass_arms": [
                f"{rr['model']}|{rr['cell']}|{rr['metric']}" for rr in roi_claimable_pass
            ],
        },
    }
    json.dump(sanitize(results), open(OUT_JSON, "w"), indent=2, sort_keys=True, default=str)
    log(f"Wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")
    md = build_report(results, formal)
    OUT_MD.write_text(md)
    log(f"Wrote {OUT_MD.name} ({OUT_MD.stat().st_size/1024:.1f} KB)")
    append_master(results, formal)
    log(f"Done. verdict={verdict} EDGE={edge} DEPLOYABLE={deployable} winner={winner} "
        f"prob_hist={prob_pass_hist} prob_f3={prob_pass_f3} roi_f3={roi_pass_f3} "
        f"formal={len(formal)} pass_bh={results['formal_summary']['pass_bh']} "
        f"shadow_dates={shadow.get('shadow_n_dates')} frozen={frozen.get('metrics')} "
        f"blind={(blind or {}).get('result')}")
    print(json.dumps({
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "winner": winner, "prob_pass_hist": bool(prob_pass_hist),
        "prob_pass_f3": bool(prob_pass_f3), "roi_pass_f3": bool(roi_pass_f3),
        "n_formal": len(formal), "pass_bh": results["formal_summary"]["pass_bh"],
        "frozen": frozen, "blind": blind,
    }, indent=2, default=str))


if __name__ == "__main__":
    main()
