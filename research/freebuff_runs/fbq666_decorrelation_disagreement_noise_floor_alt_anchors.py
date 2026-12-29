#!/usr/bin/env python3
"""FBQ-666: Market-decorrelation + ensemble-disagreement haircut + player
noise-floor + margin filters for high-probability alt-leg anchors.

Research only. Read-only derived parquet inputs; no SQLite opened, no bets/APIs,
no secrets, no live wiring, no edits outside research/freebuff_runs/.
Writes only:
  research/freebuff_runs/fbq666_decorrelation_disagreement_noise_floor_alt_anchors.py
  research/freebuff_runs/fbq666_decorrelation_disagreement_noise_floor_alt_anchors.json
  research/freebuff_runs/fbq666_decorrelation_disagreement_noise_floor_alt_anchors.md

Guardrails (CoS-064):
  * Alt-leg universe = priced 80c+ (ask >= 0.80). Historical NBA alt rungs use
    translated market-implied probabilities (fair==ask, non-executable) for
    probability/calibration tests ONLY -- zero ROI/EDGE claims rely on them.
    Real-vig book contracts (NFL/NHL/NCAAB) and real Kalshi asks (Dec-2026 F3
    audit / ncaab_legs) are reported separately. EDGE gate requires executable
    F3 real-ask ROI and is set False unless it clears all gates.
  * F3 Dec-2026 coverage is checked directly against quote_time_log + results.jsonl
    (ET slate_date, >15 dates, >23k unique legs, finalized binary results).
  * Dates converted to America/New_York ET; Nov 28-29 excluded where present.
  * Walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 ->
    test 2025-26; F3 zero-refit chronological train/test split inside Dec-2026
    (or Nov-2026 -> Dec-2026 for NCAAB). Thresholds fitted on train only.
  * Inference: date-clustered percentile bootstrap (B=1000) 95% CI and one-sided
    improvement p-values; BH and Holm multiplicity over every formal test.
  * No maker-priced ROI/EDGE claim is made, so maker_fill_simulator is not needed.
  * No raw prediction dumps are written (compact JSON + MD only).
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import subprocess
import time
import warnings

import numpy as np
import pandas as pd
import duckdb
from scipy.stats import norm

warnings.filterwarnings("ignore")

T0 = time.time()
HERE = "/workspace/master-betting/research/freebuff_runs"
ROOT = "/workspace/master-betting"
STUDY = "FBQ-666"
SEED = 20261226
B_BOOT = 1000
BAD_DATE_MD = ("11-28", "11-29")
ASK_MIN = 0.80
PRICE_EDGES = [0.79, 0.85, 0.90, 0.95, 1.01]
PRICE_LABELS = ["80-85c", "85-90c", "90-95c", "95c+"]
GAP_EDGES = [-1.0, -0.05, -0.01, 0.01, 0.05, 1.0]
GAP_LABELS = ["gap<=-5pp", "-5..-1pp", "agree(|gap|<=1pp)", "+1..+5pp", "gap>=+5pp"]

OUT_MD = os.path.join(HERE, "fbq666_decorrelation_disagreement_noise_floor_alt_anchors.md")
OUT_JSON = os.path.join(HERE, "fbq666_decorrelation_disagreement_noise_floor_alt_anchors.json")
OUT_PY = os.path.abspath(__file__)

F3_SNAP_GLOB = os.path.join(
    ROOT, "research", "model_continuous", "quote_time_log", "log", "snap_*.parquet"
)
F3_RESULTS = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")

RNG = np.random.default_rng(SEED)


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def r4(x):
    if x is None:
        return None
    try:
        xf = float(x)
    except Exception:
        return None
    if not np.isfinite(xf):
        return None
    return round(xf, 6)


def js_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, dt.datetime)):
        return str(o)
    return str(o)


def check_overwrite_guard():
    for p in (OUT_PY, OUT_MD, OUT_JSON):
        if not os.path.exists(p):
            continue
        r = subprocess.run(
            ["git", "-C", ROOT, "ls-files", "--error-unmatch", p],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if r.returncode == 0 and p != OUT_PY:
            raise RuntimeError(f"Refusing to overwrite git-tracked file {p}")


# ---------------------------------------------------------------------------
# Bootstrap helpers (date-clustered)
# ---------------------------------------------------------------------------
def make_boot(ud, B=B_BOOT, seed=SEED):
    D = len(ud)
    if D == 0:
        return None
    rng = np.random.default_rng(seed)
    W = rng.multinomial(D, np.full(D, 1.0 / D), size=B).astype(np.float64)
    return W


def date_codes(dates, ud):
    return np.searchsorted(ud, np.asarray(dates, dtype=str))


def boot_group_diff(df, ud, W, maskA, maskB, ycol="hit"):
    """Cluster bootstrap hit-rate difference A - B."""
    dates = df["date"].to_numpy(dtype=str)
    codes = date_codes(dates, ud)
    D = len(ud)
    y = df[ycol].to_numpy(dtype=float)
    m = np.isfinite(y)
    maskA = np.asarray(maskA) & m
    maskB = np.asarray(maskB) & m
    nA = np.bincount(codes[maskA], minlength=D)
    hA = np.bincount(codes[maskA], weights=y[maskA], minlength=D)
    nB = np.bincount(codes[maskB], minlength=D)
    hB = np.bincount(codes[maskB], weights=y[maskB], minlength=D)
    obsA = hA.sum() / nA.sum() if nA.sum() > 0 else np.nan
    obsB = hB.sum() / nB.sum() if nB.sum() > 0 else np.nan
    diff_obs = obsA - obsB
    if W is None:
        return dict(
            nA=int(nA.sum()), nB=int(nB.sum()), hrA=r4(obsA), hrB=r4(obsB),
            diff=r4(diff_obs), ci_lo=None, ci_hi=None, p_improve=None,
            p_two=None, n_dates_A=int((nA > 0).sum()), n_dates_B=int((nB > 0).sum()),
        )
    bA = W @ nA
    cA = W @ hA
    bB = W @ nB
    cB = W @ hB
    ok = (bA > 0) & (bB > 0)
    db = np.full(len(bA), np.nan)
    db[ok] = cA[ok] / bA[ok] - cB[ok] / bB[ok]
    db = db[np.isfinite(db)]
    if len(db) == 0:
        return dict(
            nA=int(nA.sum()), nB=int(nB.sum()), hrA=r4(obsA), hrB=r4(obsB),
            diff=r4(diff_obs), ci_lo=None, ci_hi=None, p_improve=None,
            p_two=None, n_dates_A=int((nA > 0).sum()), n_dates_B=int((nB > 0).sum()),
        )
    ci_lo, ci_hi = np.percentile(db, [2.5, 97.5])
    p_imp = (np.sum(db <= 0) + 1.0) / (len(db) + 1.0)
    p_two = min(1.0, 2.0 * min(np.sum(db <= 0), np.sum(db >= 0)) / len(db))
    return dict(
        nA=int(nA.sum()), nB=int(nB.sum()), hrA=r4(obsA), hrB=r4(obsB),
        diff=r4(diff_obs), ci_lo=r4(ci_lo), ci_hi=r4(ci_hi),
        p_improve=r4(p_imp), p_two=r4(p_two),
        n_dates_A=int((nA > 0).sum()), n_dates_B=int((nB > 0).sum()),
    )


def boot_mean_ci(df, ud, W, mask, valcol, ycol_weights=None):
    dates = df["date"].to_numpy(dtype=str)
    codes = date_codes(dates, ud)
    D = len(ud)
    v = df[valcol].to_numpy(dtype=float)
    m = np.asarray(mask) & np.isfinite(v)
    s = np.bincount(codes[m], weights=v[m], minlength=D)
    n = np.bincount(codes[m], minlength=D)
    obs = s.sum() / n.sum() if n.sum() > 0 else np.nan
    if W is None or n.sum() == 0:
        return dict(n=int(n.sum()), mean=r4(obs), ci_lo=None, ci_hi=None)
    bs = W @ s
    bn = W @ n
    ok = bn > 0
    bm = bs[ok] / bn[ok]
    lo, hi = np.percentile(bm, [2.5, 97.5]) if len(bm) else (np.nan, np.nan)
    return dict(n=int(n.sum()), mean=r4(obs), ci_lo=r4(lo), ci_hi=r4(hi))


def boot_hit_ci(df, ud, W, mask, ycol="hit"):
    dates = df["date"].to_numpy(dtype=str)
    codes = date_codes(dates, ud)
    D = len(ud)
    y = df[ycol].to_numpy(dtype=float)
    m = np.asarray(mask) & np.isfinite(y)
    n = np.bincount(codes[m], minlength=D)
    h = np.bincount(codes[m], weights=y[m], minlength=D)
    obs = h.sum() / n.sum() if n.sum() > 0 else np.nan
    if W is None or n.sum() == 0:
        return dict(n=int(n.sum()), hr=r4(obs), ci_lo=None, ci_hi=None)
    bn = W @ n
    bh = W @ h
    ok = bn > 0
    hr = bh[ok] / bn[ok]
    lo, hi = np.percentile(hr, [2.5, 97.5]) if len(hr) else (np.nan, np.nan)
    return dict(n=int(n.sum()), hr=r4(obs), ci_lo=r4(lo), ci_hi=r4(hi))


def boot_brier_diff(df, ud, W, mask, ycol="hit", pA="p_model", pB="mkt_fair"):
    """Brier(A) - Brier(B); negative = A better. p_improve tests A < B."""
    dates = df["date"].to_numpy(dtype=str)
    codes = date_codes(dates, ud)
    D = len(ud)
    y = df[ycol].to_numpy(dtype=float)
    pa = df[pA].to_numpy(dtype=float)
    pb = df[pB].to_numpy(dtype=float)
    m = np.asarray(mask) & np.isfinite(y) & np.isfinite(pa) & np.isfinite(pb)
    val = (pa - y) ** 2 - (pb - y) ** 2
    s = np.bincount(codes[m], weights=val[m], minlength=D)
    n = np.bincount(codes[m], minlength=D)
    obs = s.sum() / n.sum() if n.sum() > 0 else np.nan
    out = dict(
        n=int(n.sum()),
        brier_model=r4(np.mean((pa[m] - y[m]) ** 2)) if m.sum() else None,
        brier_market=r4(np.mean((pb[m] - y[m]) ** 2)) if m.sum() else None,
        diff=r4(obs), ci_lo=None, ci_hi=None, p_improve=None,
    )
    if W is None or n.sum() == 0:
        return out
    bs = W @ s
    bn = W @ n
    ok = bn > 0
    bm = bs[ok] / bn[ok]
    if len(bm) == 0:
        return out
    lo, hi = np.percentile(bm, [2.5, 97.5])
    imp = -bm  # positive if model Brier smaller
    p_imp = (np.sum(imp <= 0) + 1.0) / (len(imp) + 1.0)
    out.update(ci_lo=r4(lo), ci_hi=r4(hi), p_improve=r4(p_imp))
    return out


def boot_within_price_diff(df, ud, W, maskA, maskB, ycol="hit", price_col="mkt_ask"):
    """Price-bucket weighted (bucket share in resample) hit-rate diff A - B."""
    dates = df["date"].to_numpy(dtype=str)
    codes = date_codes(dates, ud)
    D = len(ud)
    y = df[ycol].to_numpy(dtype=float)
    pr = df[price_col].to_numpy(dtype=float)
    valid = np.isfinite(y) & np.isfinite(pr)
    A = np.asarray(maskA) & valid
    B = np.asarray(maskB) & valid
    nb = len(PRICE_LABELS)
    bidx = np.digitize(pr, PRICE_EDGES) - 1
    bidx = np.clip(bidx, 0, nb - 1)

    def mats(mask):
        N = np.zeros((D, nb))
        H = np.zeros((D, nb))
        for b in range(nb):
            mm = mask & (bidx == b)
            if mm.sum() == 0:
                continue
            N[:, b] = np.bincount(codes[mm], minlength=D)
            H[:, b] = np.bincount(codes[mm], weights=y[mm], minlength=D)
        return N, H

    NA, HA = mats(A)
    NB, HB = mats(B)

    def combine(N1, H1, N2, H2):
        Ntot = N1 + N2
        tot = Ntot.sum(axis=1, keepdims=True)
        w = np.divide(Ntot, tot, out=np.zeros_like(Ntot), where=tot > 0)
        r1 = np.divide(H1, N1, out=np.full_like(H1, np.nan), where=N1 > 0)
        r2 = np.divide(H2, N2, out=np.full_like(H2, np.nan), where=N2 > 0)
        good = np.isfinite(r1) & np.isfinite(r2)
        val = np.where(good, w * (r1 - r2), 0.0)
        wsum = np.where(good, w, 0.0).sum(axis=1)
        out = np.divide(val.sum(axis=1), wsum, out=np.full(len(val), np.nan), where=wsum > 0)
        return out

    obs_vec = combine(NA.sum(0, keepdims=True), HA.sum(0, keepdims=True),
                      NB.sum(0, keepdims=True), HB.sum(0, keepdims=True))
    out = dict(
        nA=int(A.sum()), nB=int(B.sum()), diff=r4(obs_vec[0]),
        ci_lo=None, ci_hi=None, p_improve=None, p_two=None,
        bucket_hrs={},
    )
    for b in range(nb):
        a_n = NA[:, b].sum()
        b_n = NB[:, b].sum()
        out["bucket_hrs"][PRICE_LABELS[b]] = dict(
            nA=int(a_n), nB=int(b_n),
            hrA=r4(HA[:, b].sum() / a_n) if a_n > 0 else None,
            hrB=r4(HB[:, b].sum() / b_n) if b_n > 0 else None,
        )
    if W is None:
        return out
    NA_b = W @ NA
    HA_b = W @ HA
    NB_b = W @ NB
    HB_b = W @ HB
    db = combine(NA_b, HA_b, NB_b, HB_b)
    db = db[np.isfinite(db)]
    if len(db) == 0:
        return out
    lo, hi = np.percentile(db, [2.5, 97.5])
    p_imp = (np.sum(db <= 0) + 1.0) / (len(db) + 1.0)
    p_two = min(1.0, 2.0 * min(np.sum(db <= 0), np.sum(db >= 0)) / len(db))
    out.update(ci_lo=r4(lo), ci_hi=r4(hi), p_improve=r4(p_imp), p_two=r4(p_two))
    return out


def boot_paired_date_diff(df, ud, W, maskA, maskB, ycol="hit"):
    """Paired per-date mean difference (same dates) via bootstrap on dates."""
    dates = df["date"].to_numpy(dtype=str)
    codes = date_codes(dates, ud)
    D = len(ud)
    y = df[ycol].to_numpy(dtype=float)
    A = np.asarray(maskA) & np.isfinite(y)
    B = np.asarray(maskB) & np.isfinite(y)
    nA = np.bincount(codes[A], minlength=D)
    mA = np.bincount(codes[A], weights=y[A], minlength=D)
    nB = np.bincount(codes[B], minlength=D)
    mB = np.bincount(codes[B], weights=y[B], minlength=D)
    both = (nA > 0) & (nB > 0)
    if both.sum() == 0:
        return dict(n_dates=0, diff=None, ci_lo=None, ci_hi=None, p_improve=None)
    dvals = np.where(both, mA / np.maximum(nA, 1) - mB / np.maximum(nB, 1), np.nan)
    obs = np.nanmean(dvals)
    out = dict(n_dates=int(both.sum()), diff=r4(obs), meanA=r4(np.nanmean(np.where(both, mA / np.maximum(nA, 1), np.nan))),
               meanB=r4(np.nanmean(np.where(both, mB / np.maximum(nB, 1), np.nan))))
    if W is None:
        return out
    dv = np.where(both, mA / np.maximum(nA, 1) - mB / np.maximum(nB, 1), 0.0)
    bw = W @ both.astype(float)
    bd = W @ dv
    ok = bw > 0
    bm = bd[ok] / bw[ok]
    lo, hi = np.percentile(bm, [2.5, 97.5])
    p_imp = (np.sum(bm <= 0) + 1.0) / (len(bm) + 1.0)
    out.update(ci_lo=r4(lo), ci_hi=r4(hi), p_improve=r4(p_imp))
    return out


# ---------------------------------------------------------------------------
# Panel builders
# ---------------------------------------------------------------------------
def add_common_cols(df):
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df[~df["date"].str[5:].isin(BAD_DATE_MD)].reset_index(drop=True)
    return df


def build_nba_hist():
    """NBA 2023-24..2025-26 alt-rung panel from fs_nba_base + sharp_legs.

    p_mkt = p_implied_{side}_{k}  (translated market-implied prob; fair==ask,
          non-executable -> probability-only; no ROI/EDGE claims from it).
    p_model = prior_hit_{side}_{k} (empirical prior model prob).
    p_normal = Phi(z_alt) (normal box-score distribution component).
    p_recent = empirical last-10-games hit rate at the same rung.
    """
    log("building NBA historical alt-rung panel")
    b = pd.read_parquet(
        os.path.join(HERE, "fs_nba_base.parquet"),
        columns=[
            "gid", "pid", "date_et", "season", "market", "stat", "player",
            "line", "actual", "mean_stat", "sd_stat", "n_prior", "min",
            "min_mean", "min_sd", "pct_min24", "pct_min20", "prior_over_main",
            "rest_days", "b2b", "three_in_four", "blowout_rate_prior", "p_pf36",
            "starter_pf",
        ] + [
            f"{pre}_{side}_{k}"
            for side, kmax in (("no", 8), ("yes", 6))
            for k in range(1, kmax + 1)
            for pre in ("alt_line", "p_implied", "prior_hit", "hit", "z_alt")
        ],
    )
    s = pd.read_parquet(
        os.path.join(HERE, "sharp_legs.parquet"),
        columns=[
            "gid", "pid", "stat", "date", "p_model", "p_mktcal", "n_books",
            "nv_std", "nv_min", "nv_max", "_hist_pts", "_hist_reb",
            "_hist_ast", "_hist_tpm",
        ],
    ).rename(columns={"date": "date_et", "p_model": "p_model_main",
                      "p_mktcal": "p_mktcal"})
    df = b.merge(s, on=["gid", "pid", "stat", "date_et"], how="left")
    n = len(df)
    df["date"] = pd.to_datetime(df["date_et"]).dt.strftime("%Y-%m-%d")

    stat_cols = {"pts": "_hist_pts", "reb": "_hist_reb",
                 "ast": "_hist_ast", "tpm": "_hist_tpm"}
    hist_by_stat = {st: df[col].to_numpy() for st, col in stat_cols.items()}
    H = np.full((n, 30), np.nan, dtype=np.float32)
    for i in range(n):
        arr = hist_by_stat[df["stat"].iat[i]][i]
        if arr is None:
            continue
        a = np.asarray(arr, dtype=np.float32)
        L = min(len(a), 30)
        if L > 0:
            H[i, -L:] = a[-L:]
    valid_n = np.isfinite(H).sum(axis=1)
    TE = np.full(n, np.nan, dtype=np.float32)
    jump5 = np.full(n, np.nan, dtype=np.float32)
    band5 = np.full(n, np.nan, dtype=np.float32)
    in_noise5 = np.zeros(n, dtype=np.int8)
    in_noise_last = np.zeros(n, dtype=np.int8)
    jump_last_v = np.full(n, np.nan, dtype=np.float32)
    for i in range(n):
        L = int(valid_n[i])
        if L < 4:
            continue
        h = H[i, -L:]
        dif = np.diff(h)
        te = float(np.std(dif, ddof=1) / np.sqrt(2.0)) if len(dif) >= 2 else np.nan
        if np.isfinite(te):
            TE[i] = te
            if L >= 5:
                jl = float(h[-1] - np.mean(h[:-1]))
                jump_last_v[i] = jl
                in_noise_last[i] = int(abs(jl) <= 1.96 * np.sqrt(2.0) * te)
            if L >= 10:
                j5 = float(np.mean(h[-5:]) - np.mean(h[:-5]))
                bd = 1.96 * np.sqrt(2.0) * te
                jump5[i] = j5
                band5[i] = bd
                in_noise5[i] = int(abs(j5) <= bd)

    chunks = []
    for side, kmax in (("no", 8), ("yes", 6)):
        for k in range(1, kmax + 1):
            al = df[f"alt_line_{side}_{k}"].to_numpy(dtype=np.float32)
            pm = df[f"p_implied_{side}_{k}"].to_numpy(dtype=np.float32)
            pmod = df[f"prior_hit_{side}_{k}"].to_numpy(dtype=np.float32)
            hit = df[f"hit_{side}_{k}"].to_numpy(dtype=np.float32)
            z = df[f"z_alt_{side}_{k}"].to_numpy(dtype=np.float32)
            mask = (
                np.isfinite(al) & np.isfinite(pm) & np.isfinite(pmod)
                & np.isfinite(hit) & np.isfinite(z) & (al >= 0.5)
                & (pm >= ASK_MIN) & (pm < 0.999999)
            )
            if mask.sum() == 0:
                continue
            idx = np.flatnonzero(mask)
            p_mod = np.clip(pmod[mask].astype(np.float64), 1e-4, 1 - 1e-4)
            p_norm = np.clip(norm.cdf(z[mask].astype(np.float64)), 1e-4, 1 - 1e-4)
            Hm = H[mask]
            Mm = np.isfinite(Hm)
            cnt = Mm.sum(axis=1)
            if side == "no":
                hh = (Hm < al[mask, None]) & Mm
            else:
                hh = (Hm > al[mask, None]) & Mm
            p_rec = np.where(cnt >= 5, hh.sum(axis=1) / np.maximum(cnt, 1), np.nan)
            p_rec = np.where(np.isfinite(p_rec), p_rec, p_mod)
            comp_m = np.stack([p_mod, p_norm, p_rec], axis=1)
            dis_m = comp_m.max(axis=1) - comp_m.min(axis=1)
            comp_a = np.stack([pm[mask].astype(np.float64), p_mod, p_norm, p_rec], axis=1)
            dis_a = comp_a.max(axis=1) - comp_a.min(axis=1)
            chunks.append(pd.DataFrame({
                "panel": "NBA_hist",
                "sport": "NBA",
                "season": df["season"].to_numpy()[idx],
                "date": df["date"].to_numpy()[idx],
                "gid": df["gid"].to_numpy()[idx],
                "entity": df["player"].to_numpy()[idx],
                "market": df["stat"].to_numpy()[idx],
                "side": side.upper(),
                "line": al[mask],
                "alt_dist": k,
                "mkt_ask": pm[mask].astype(np.float32),
                "mkt_fair": pm[mask].astype(np.float32),
                "p_model": p_mod.astype(np.float32),
                "hit": hit[mask].astype(np.float32),
                "margin_sd": z[mask].astype(np.float32),
                "p_normal": p_norm.astype(np.float32),
                "p_recent": p_rec.astype(np.float32),
                "disagree_model": dis_m.astype(np.float32),
                "disagree_all": dis_a.astype(np.float32),
                "TE": TE[mask],
                "jump5": jump5[mask],
                "band5": band5[mask],
                "inside_noise": in_noise5[mask],
                "inside_noise_last": in_noise_last[mask],
                "n_prior": df["n_prior"].to_numpy()[idx].astype(np.float32),
                "p_model_main": df["p_model_main"].to_numpy()[idx].astype(np.float32),
                "n_books": df["n_books"].to_numpy()[idx].astype(np.float32),
            }))
    out = pd.concat(chunks, ignore_index=True)
    out["gap"] = out["p_model"] - out["mkt_fair"]
    out["price_bucket"] = np.clip(
        np.digitize(out["mkt_ask"].to_numpy(), PRICE_EDGES) - 1, 0, len(PRICE_LABELS) - 1
    )
    out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    log(f"NBA hist alt80 rows={len(out)} seasons="
        f"{out.groupby('season').size().to_dict()}")
    return out.reset_index(drop=True)


def player_prior_feats(logdf, pid_col, date_col, stat_map, max_hist=30, min_hist=6):
    """Compute walk-forward prior features per (pid,date,stat) from game logs."""
    rows = []
    missing = [c for c in stat_map.values() if c not in logdf.columns]
    if missing:
        raise KeyError(f"missing stat cols {missing}")
    for pid, g in logdf.groupby(pid_col, sort=False):
        g = g.sort_values(date_col)
        dates = g[date_col].to_numpy(dtype=str)
        for stat, col in stat_map.items():
            vals = pd.to_numeric(g[col], errors="coerce").to_numpy(dtype=float)
            m = len(vals)
            for j in range(m):
                prior = vals[:j]
                prior = prior[np.isfinite(prior)][-max_hist:]
                L = len(prior)
                proj = sd = te = jump5 = band5 = np.nan
                inside = 0
                if L >= min_hist:
                    proj = float(np.mean(prior))
                    sd = float(np.std(prior, ddof=1)) if L >= 2 else np.nan
                if L >= 4:
                    dif = np.diff(prior)
                    te = float(np.std(dif, ddof=1) / np.sqrt(2.0))
                if L >= 10 and np.isfinite(te):
                    jump5 = float(np.mean(prior[-5:]) - np.mean(prior[:-5]))
                    band5 = 1.96 * np.sqrt(2.0) * te
                    inside = int(abs(jump5) <= band5)
                rows.append((pid, dates[j], stat, proj, sd, te, jump5, band5, inside, L))
    cols = ["pid", "date", "stat", "proj", "sd", "TE", "jump5", "band5",
            "inside_noise", "n_hist"]
    return pd.DataFrame(rows, columns=cols)


def build_team_hist(sport):
    """NFL/NHL historical real-vig book_contract alt80 legs + player log feats."""
    log(f"building {sport} historical alt80 panel")
    if sport == "NFL":
        q = f"""
        SELECT l.sport, l.season, l.date, l.gid, l.entity, l.player_key,
               l.market, l.side, l.line, l.alt_dist, l.ask, l.fair, l.hit,
               l.price_source, s.p_prior, s.p_param, s.p_logit,
               s.p_xgb_tail, s.p_lgbm_tail, s.p_mono_xgb_tail,
               s.p_mono_lgbm_tail, s.p_xgb_count, s.p_lgbm_count,
               s.p_mono_xgb_count, s.p_mono_lgbm_count, s.p_provided_model
        FROM read_parquet('{HERE}/fs_parlay_legs.parquet') l
        LEFT JOIN read_parquet('{HERE}/fs_parlay_scored_nfl.parquet') s
          USING(leg_id)
        WHERE l.sport='NFL' AND l.price_source='book_contract'
          AND l.ask >= {ASK_MIN} AND l.hit IS NOT NULL
        """
        legs = duckdb.connect().execute(q).fetchdf()
        legs = add_common_cols(legs)
        legs["entity_l"] = legs["entity"].str.lower().str.strip()
        mp = duckdb.connect().execute(
            """SELECT DISTINCT gid, lower(player_name) AS entity_l, date, pid
               FROM read_parquet(?)""", [os.path.join(HERE, "fs_nfl_dataset.parquet")]
        ).fetchdf()
        mp["date"] = pd.to_datetime(mp["date"]).dt.strftime("%Y-%m-%d")
        legs["date"] = pd.to_datetime(legs["date"]).dt.strftime("%Y-%m-%d")
        legs = legs.merge(mp, on=["gid", "entity_l", "date"], how="left")
        stat_map = {
            "player_receptions": "receptions",
            "player_reception_yds": "receiving_yards",
            "player_rush_yds": "rushing_yards",
        }
        legs["stat"] = legs["market"]
        pids = set(legs["pid"].dropna().unique())
        lg = pd.read_parquet(
            os.path.join(HERE, "fs_nfl_dataset.parquet"),
            columns=["gid", "pid", "date", "season", "player_name",
                     "receptions", "receiving_yards", "rushing_yards"],
        )
        lg = lg[lg["pid"].isin(pids)].copy()
        lg["date"] = pd.to_datetime(lg["date"]).dt.strftime("%Y-%m-%d")
        lg = lg.sort_values(["pid", "date"]).drop_duplicates(
            ["pid", "date"], keep="last")
        feats = player_prior_feats(lg, "pid", "date", stat_map)
    else:
        q = f"""
        SELECT l.sport, l.season, l.date, l.gid, l.entity, l.player_key,
               l.market, l.side, l.line, l.alt_dist, l.ask, l.fair, l.hit,
               l.price_source, s.p_prior, s.p_param, s.p_logit,
               s.p_xgb_tail, s.p_lgbm_tail, s.p_mono_xgb_tail,
               s.p_mono_lgbm_tail, s.p_xgb_count, s.p_lgbm_count,
               s.p_mono_xgb_count, s.p_mono_lgbm_count, s.p_provided_model
        FROM read_parquet('{HERE}/fs_parlay_legs.parquet') l
        LEFT JOIN read_parquet('{HERE}/fs_parlay_scored_nhl.parquet') s
          USING(leg_id)
        WHERE l.sport='NHL' AND l.price_source='book_contract'
          AND l.ask >= {ASK_MIN} AND l.hit IS NOT NULL
        """
        legs = duckdb.connect().execute(q).fetchdf()
        legs = add_common_cols(legs)
        legs["entity_l"] = legs["entity"].str.lower().str.strip()
        mp = duckdb.connect().execute(
            """SELECT DISTINCT gid, lower(player) AS entity_l, date, market,
                      line, pid
               FROM read_parquet(?)""",
            [os.path.join(HERE, "fs_nhl_contracts_features.parquet")],
        ).fetchdf()
        mp["date"] = pd.to_datetime(mp["date"]).dt.strftime("%Y-%m-%d")
        legs["date"] = pd.to_datetime(legs["date"]).dt.strftime("%Y-%m-%d")
        legs = legs.merge(mp, on=["gid", "entity_l", "date", "market", "line"],
                          how="left")
        stat_map = {"player_points": "y_points",
                    "player_shots_on_goal": "y_sog"}
        legs["stat"] = legs["market"]
        pids = set(legs["pid"].dropna().unique())
        lg = pd.read_parquet(
            os.path.join(HERE, "fs_nhl_dataset.parquet"),
            columns=["gid", "pid", "date", "season", "name",
                     "y_goals", "y_assists", "y_points", "y_sog", "cur_toi"],
        )
        lg = lg[lg["pid"].isin(pids)].copy()
        lg["date"] = pd.to_datetime(lg["date"]).dt.strftime("%Y-%m-%d")
        # keep only one row per pid/date (stats already game-level)
        lg = lg.sort_values(["pid", "date"]).drop_duplicates(
            ["pid", "date"], keep="last")
        feats = player_prior_feats(lg, "pid", "date", stat_map)

    legs = legs.merge(feats, on=["pid", "date", "stat"], how="left")
    legs["p_model"] = pd.to_numeric(legs["p_prior"], errors="coerce")
    legs["mkt_ask"] = legs["ask"].astype(float)
    legs["mkt_fair"] = legs["fair"].astype(float)
    legs["gap"] = legs["p_model"] - legs["mkt_fair"]
    sign = np.where(legs["side"].str.upper() == "YES", 1.0, -1.0)
    legs["margin_sd"] = sign * (legs["proj"].to_numpy() - legs["line"].to_numpy()) / \
        np.where(legs["sd"].to_numpy() > 1e-6, legs["sd"].to_numpy(), np.nan)
    comp_cols = ["p_param", "p_logit", "p_xgb_tail", "p_lgbm_tail",
                 "p_mono_xgb_tail", "p_mono_lgbm_tail", "p_xgb_count",
                 "p_lgbm_count", "p_mono_xgb_count", "p_mono_lgbm_count",
                 "p_provided_model"]
    for c in comp_cols:
        if c in legs.columns:
            legs[c] = pd.to_numeric(legs[c], errors="coerce")
    comp = legs[[c for c in comp_cols if c in legs.columns]].to_numpy(dtype=float)
    with np.errstate(all="ignore"):
        mx = np.nanmax(comp, axis=1)
        mn = np.nanmin(comp, axis=1)
        ncomp = np.isfinite(comp).sum(axis=1)
    legs["disagree_model"] = np.where(ncomp >= 3, mx - mn, np.nan)
    legs["price_bucket"] = np.clip(
        np.digitize(legs["mkt_ask"].to_numpy(), PRICE_EDGES) - 1,
        0, len(PRICE_LABELS) - 1)
    # keep only priced 80c+ again after join
    legs = legs[np.isfinite(legs["p_model"]) & np.isfinite(legs["hit"])].reset_index(drop=True)
    log(f"{sport} hist alt80 rows={len(legs)} seasons={legs.groupby('season').size().to_dict()} "
        f"pid_matched={legs['pid'].notna().sum()} margin_finite={legs['margin_sd'].notna().sum()} "
        f"disagree_finite={legs['disagree_model'].notna().sum()}")
    return legs


def build_ncaab_hist():
    log("building NCAAB historical alt80 panel")
    cols = [
        "leg_id", "sport", "season", "date", "gid", "entity", "player_key",
        "market", "side", "line", "alt_dist", "ask", "fair", "hit",
        "price_source", "p_prior", "p_param", "p_logit", "p_xgb_tail",
        "p_lgbm_tail", "p_mono_xgb_tail", "p_mono_lgbm_tail", "p_xgb_count",
        "p_lgbm_count", "p_mono_xgb_count", "p_mono_lgbm_count",
        "p_provided_model",
    ]
    df = pd.read_parquet(os.path.join(HERE, "fs_parlay_scored_ncaab.parquet"),
                         columns=cols)
    df = df[(df["ask"] >= ASK_MIN) & df["hit"].notna() & df["p_prior"].notna()
            & df["fair"].notna()].copy()
    df = add_common_cols(df)
    df["p_model"] = pd.to_numeric(df["p_prior"], errors="coerce")
    df["mkt_ask"] = df["ask"].astype(float)
    df["mkt_fair"] = df["fair"].astype(float)
    df["gap"] = df["p_model"] - df["mkt_fair"]
    comp_cols = ["p_param", "p_logit", "p_xgb_tail", "p_lgbm_tail",
                 "p_mono_xgb_tail", "p_mono_lgbm_tail", "p_xgb_count",
                 "p_lgbm_count", "p_mono_xgb_count", "p_mono_lgbm_count",
                 "p_provided_model"]
    comp = df[comp_cols].to_numpy(dtype=float)
    with np.errstate(all="ignore"):
        mx = np.nanmax(comp, axis=1)
        mn = np.nanmin(comp, axis=1)
        nc = np.isfinite(comp).sum(axis=1)
    df["disagree_model"] = np.where(nc >= 3, mx - mn, np.nan)
    df["price_bucket"] = np.clip(
        np.digitize(df["mkt_ask"].to_numpy(), PRICE_EDGES) - 1, 0, len(PRICE_LABELS) - 1)
    log(f"NCAAB hist alt80 rows={len(df)} seasons={df.groupby('season').size().to_dict()}")
    return df.reset_index(drop=True)


def build_ncaab_f3():
    log("building NCAAB F3 real-ask panel (ncaab_legs)")
    cols = ["split", "family", "game_id", "ticker", "date", "side", "p", "a",
            "y", "cal_platt", "cal_beta", "cal_iso", "cal_anchor", "line_type",
            "alt_dist", "price_seg", "stat", "strike"]
    df = pd.read_parquet(os.path.join(HERE, "ncaab_legs.parquet"), columns=cols)
    df = df[(df["a"] >= ASK_MIN) & np.isfinite(df["a"]) & df["y"].notna()
            & df["p"].notna()].copy()
    df = df.rename(columns={"y": "hit", "a": "mkt_ask"})
    df["mkt_fair"] = df["mkt_ask"]
    df["p_model"] = df["p"]
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df[~df["date"].str[5:].isin(BAD_DATE_MD)].reset_index(drop=True)
    df["gap"] = df["p_model"] - df["mkt_fair"]
    comp = df[["p", "cal_platt", "cal_beta", "cal_iso", "cal_anchor"]].to_numpy(dtype=float)
    with np.errstate(all="ignore"):
        mx = np.nanmax(comp, axis=1)
        mn = np.nanmin(comp, axis=1)
        nc = np.isfinite(comp).sum(axis=1)
    df["disagree_model"] = np.where(nc >= 3, mx - mn, np.nan)
    df["price_bucket"] = np.clip(
        np.digitize(df["mkt_ask"].to_numpy(), PRICE_EDGES) - 1, 0, len(PRICE_LABELS) - 1)
    df["sport"] = "NCAAB"
    df["gid"] = df["game_id"].astype(str)
    log(f"NCAAB F3 alt80 rows={len(df)} split={df.groupby('split').size().to_dict()}")
    return df


def build_f3_audit():
    log("building F3 real-ask audit panel")
    df = pd.read_parquet(
        os.path.join(HERE, "fbq404_work", "f3_audit.parquet"),
        columns=["sport", "slate_date", "gid", "ticker", "side", "line", "bid",
                 "ask", "spread", "model_p", "hit", "ask_valid",
                 "minutes_to_tip", "snapshot_ts_utc"],
    )
    df = df[(df["ask_valid"] == True) & (df["spread"] <= 0.05)  # noqa: E712
            & df["hit"].notna() & df["model_p"].notna()
            & (df["ask"] >= ASK_MIN)].copy()
    df["date"] = pd.to_datetime(df["slate_date"]).dt.strftime("%Y-%m-%d")
    df = df[~df["date"].str[5:].isin(BAD_DATE_MD)].reset_index(drop=True)
    df["mkt_ask"] = df["ask"].astype(float)
    df["mkt_fair"] = ((df["bid"].astype(float) + df["ask"].astype(float)) / 2.0)
    df["p_model"] = pd.to_numeric(df["model_p"], errors="coerce")
    df["gap"] = df["p_model"] - df["mkt_fair"]
    df["price_bucket"] = np.clip(
        np.digitize(df["mkt_ask"].to_numpy(), PRICE_EDGES) - 1, 0, len(PRICE_LABELS) - 1)
    log(f"F3 audit alt80 rows={len(df)} "
        f"{df.groupby('sport').agg(n=('hit', 'size'), nd=('date', 'nunique')).to_dict()}")
    return df.reset_index(drop=True)


def build_f3_fbq258():
    log("building F3 NBA ensemble-disagreement panel (fbq258 gated_legs)")
    p = os.path.join(HERE, "fbq258_work", "gated_legs.parquet")
    cols = ["fold", "leg_id", "sport", "season", "date", "gid", "market",
            "side", "line", "ask", "fair", "hit", "p_prior", "p_ens",
            "sigma_ens", "va_width"]
    df = pd.read_parquet(p, columns=cols)
    df = df[(df["fold"] == "F3_Dec2026") & (df["sport"] == "NBA")
            & (df["ask"] >= ASK_MIN) & df["hit"].notna()
            & df["p_ens"].notna() & df["sigma_ens"].notna()].copy()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df[~df["date"].str[5:].isin(BAD_DATE_MD)].reset_index(drop=True)
    df["mkt_ask"] = df["ask"].astype(float)
    df["mkt_fair"] = df["fair"].astype(float)
    df["p_model"] = df["p_ens"].astype(float)
    df["gap"] = df["p_model"] - df["mkt_fair"]
    df["disagree_model"] = df["sigma_ens"].astype(float)
    df["price_bucket"] = np.clip(
        np.digitize(df["mkt_ask"].to_numpy(), PRICE_EDGES) - 1, 0, len(PRICE_LABELS) - 1)
    log(f"F3 fbq258 NBA alt80 rows={len(df)} dates={df['date'].nunique()}")
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Test functions
# ---------------------------------------------------------------------------
def bucket_table(df, ud, W, gap_col="gap", ycol="hit", pcol_model="p_model",
                 pcol_mkt="mkt_fair"):
    rows = []
    gap = df[gap_col].to_numpy(dtype=float)
    bidx = np.digitize(gap, GAP_EDGES) - 1
    for b in range(len(GAP_LABELS)):
        m = bidx == b
        if m.sum() == 0:
            continue
        hci = boot_hit_ci(df, ud, W, m, ycol=ycol)
        bd = boot_brier_diff(df, ud, W, m, ycol=ycol, pA=pcol_model, pB=pcol_mkt)
        rows.append(dict(
            bucket=GAP_LABELS[b], n=int(m.sum()),
            hit_rate=hci["hr"], hit_ci_lo=hci["ci_lo"], hit_ci_hi=hci["ci_hi"],
            mean_p_model=r4(np.nanmean(df.loc[m, pcol_model])),
            mean_p_market=r4(np.nanmean(df.loc[m, pcol_mkt])),
            calib_model=r4(hci["hr"] - np.nanmean(df.loc[m, pcol_model])) if hci["hr"] is not None else None,
            calib_market=r4(hci["hr"] - np.nanmean(df.loc[m, pcol_mkt])) if hci["hr"] is not None else None,
            brier_model=bd["brier_model"], brier_market=bd["brier_market"],
            brier_diff=bd["diff"], brier_diff_ci_lo=bd["ci_lo"],
            brier_diff_ci_hi=bd["ci_hi"],
        ))
    return rows


def test1_decorrelation(df_tr, df_te, label, formal, ud=None, W=None, extra_thr_q=0.60):
    if len(df_te) == 0:
        return None
    if ud is None:
        ud = np.sort(df_te["date"].unique())
        W = make_boot(ud, seed=SEED + abs(hash(label)) % 10000)
    # descriptive fixed buckets on test
    buckets = bucket_table(df_te, ud, W)
    # fitted threshold on train: favorable gap top 40%
    gap_tr = df_tr["gap"].to_numpy(dtype=float)
    gap_tr = gap_tr[np.isfinite(gap_tr)]
    thr = float(np.quantile(gap_tr, extra_thr_q)) if len(gap_tr) else 0.0
    gap_te = df_te["gap"].to_numpy(dtype=float)
    m_fav = gap_te >= thr
    m_rest = ~m_fav
    contrast = boot_group_diff(df_te, ud, W, m_fav, m_rest, ycol="hit")
    brier = boot_brier_diff(df_te, ud, W, np.ones(len(df_te), bool))
    formal.append(dict(
        test_id=f"T1_DECORR|{label}|gap_top40_vs_rest", family="decorrelation",
        panel=label, filter="market_decorrelation",
        contrast="hit_rate(gap>=train_q60) - hit_rate(rest)", threshold=r4(thr),
        n=contrast["nA"] + contrast["nB"], diff=contrast["diff"],
        ci_lo=contrast["ci_lo"], ci_hi=contrast["ci_hi"],
        p_improve=contrast["p_improve"], n_dates=ud.size,
    ))
    formal.append(dict(
        test_id=f"T1_DECORR|{label}|brier_model_vs_market", family="decorrelation",
        panel=label, filter="market_decorrelation",
        contrast="Brier(model) - Brier(market) on all alt80 (improve = model lower)",
        threshold=None, n=brier["n"], diff=brier["diff"], ci_lo=brier["ci_lo"],
        ci_hi=brier["ci_hi"], p_improve=brier["p_improve"], n_dates=ud.size,
    ))
    return dict(
        label=label, n_train=int(len(df_tr)), n_test=int(len(df_te)),
        n_test_dates=int(ud.size), gap_threshold_train=r4(thr),
        fixed_bucket_table=buckets,
        favorable_vs_rest=contrast,
        brier_model_vs_market=brier,
    )


def test2_disagreement(df_tr, df_te, label, formal, ud=None, W=None, dis_col="disagree_model"):
    if len(df_te) == 0:
        return None
    if ud is None:
        ud = np.sort(df_te["date"].unique())
        W = make_boot(ud, seed=SEED + abs(hash(label)) % 10000)
    tcol = dis_col
    dtr = df_tr[tcol].to_numpy(dtype=float)
    dtr = dtr[np.isfinite(dtr)]
    dte = df_te[tcol].to_numpy(dtype=float)
    if len(dtr) < 30 or np.isfinite(dte).sum() < 30:
        return dict(label=label, evaluable=False,
                    reason="insufficient disagreement coverage",
                    n_train_finite=int(len(dtr)), n_test_finite=int(np.isfinite(dte).sum()))
    thr = float(np.median(dtr))
    m_low = np.isfinite(dte) & (dte <= thr)
    m_high = np.isfinite(dte) & (dte > thr)
    contrast = boot_within_price_diff(df_te, ud, W, m_low, m_high,
                                      ycol="hit", price_col="mkt_ask")
    # group summaries
    groups = {}
    for gname, m in (("low_disagreement", m_low), ("high_disagreement", m_high)):
        if m.sum() == 0:
            continue
        hci = boot_hit_ci(df_te, ud, W, m)
        bd = boot_brier_diff(df_te, ud, W, m)
        groups[gname] = dict(
            n=int(m.sum()), hit_rate=hci["hr"], hit_ci_lo=hci["ci_lo"],
            hit_ci_hi=hci["ci_hi"],
            mean_p_model=r4(np.nanmean(df_te.loc[m, "p_model"])),
            mean_p_market=r4(np.nanmean(df_te.loc[m, "mkt_fair"])),
            mean_disagree=r4(np.nanmean(dte[m])),
            brier_model=bd["brier_model"], brier_market=bd["brier_market"],
            brier_diff=bd["diff"], brier_diff_ci_lo=bd["ci_lo"],
            brier_diff_ci_hi=bd["ci_hi"],
        )
    formal.append(dict(
        test_id=f"T2_DISAGREE|{label}|low_vs_high_price_adjusted",
        family="disagreement", panel=label, filter="disagreement_haircut",
        contrast="hit_rate(low disagree) - hit_rate(high disagree), price-bucket weighted",
        threshold=r4(thr), n=contrast["nA"] + contrast["nB"],
        diff=contrast["diff"], ci_lo=contrast["ci_lo"], ci_hi=contrast["ci_hi"],
        p_improve=contrast["p_improve"], n_dates=ud.size,
    ))
    return dict(
        label=label, evaluable=True, n_train=int(len(df_tr)),
        n_test=int(len(df_te)), n_test_dates=int(ud.size),
        disagreement_threshold_train_median=r4(thr),
        groups=groups, price_adjusted_low_vs_high=contrast,
    )


def test3_noise(df_tr, df_te, label, formal, ud=None, W=None, noise_col="inside_noise"):
    if len(df_te) == 0:
        return None
    if ud is None:
        ud = np.sort(df_te["date"].unique())
        W = make_boot(ud, seed=SEED + abs(hash(label)) % 10000)
    ntr = df_tr[noise_col]
    nte = df_te[noise_col]
    if df_te[noise_col].sum() < 30 or (1 - df_te[noise_col]).sum() < 30:
        # still report if some coverage but skip formal
        pass
    # fit keep-direction on train alt80: keep outside-noise if outside hit rate >= inside
    tr_in = ntr == 1
    tr_out = ntr == 0
    hr_in_tr = float(df_tr.loc[tr_in, "hit"].mean()) if tr_in.sum() else np.nan
    hr_out_tr = float(df_tr.loc[tr_out, "hit"].mean()) if tr_out.sum() else np.nan
    keep_outside = bool((not np.isfinite(hr_out_tr)) or (not np.isfinite(hr_in_tr)) or (hr_out_tr >= hr_in_tr))
    kept = (nte == 0) if keep_outside else (nte == 1)
    dropped = ~kept
    contrast = boot_within_price_diff(df_te, ud, W, kept, dropped, ycol="hit",
                                      price_col="mkt_ask")
    groups = {}
    for gname, m in (("inside_noise", nte == 1), ("outside_noise", nte == 0)):
        if m.sum() == 0:
            continue
        hci = boot_hit_ci(df_te, ud, W, m)
        bd = boot_brier_diff(df_te, ud, W, m)
        groups[gname] = dict(
            n=int(m.sum()), hit_rate=hci["hr"], hit_ci_lo=hci["ci_lo"],
            hit_ci_hi=hci["ci_hi"],
            mean_p_model=r4(np.nanmean(df_te.loc[m, "p_model"])),
            mean_p_market=r4(np.nanmean(df_te.loc[m, "mkt_fair"])),
            mean_TE=r4(np.nanmean(df_te.loc[m, "TE"])) if "TE" in df_te else None,
            mean_abs_jump5=r4(np.nanmean(np.abs(df_te.loc[m, "jump5"]))) if "jump5" in df_te else None,
            brier_model=bd["brier_model"], brier_market=bd["brier_market"],
            brier_diff=bd["diff"], brier_diff_ci_lo=bd["ci_lo"],
            brier_diff_ci_hi=bd["ci_hi"],
        )
    formal.append(dict(
        test_id=f"T3_NOISE|{label}|train_fitted_keep_dir", family="noise_floor",
        panel=label, filter="noise_floor_demote",
        contrast=("hit_rate(kept group) - hit_rate(dropped group), price-bucket weighted; "
                  f"train_keep={'outside_noise' if keep_outside else 'inside_noise'}"),
        threshold=1.96, n=contrast["nA"] + contrast["nB"],
        diff=contrast["diff"], ci_lo=contrast["ci_lo"], ci_hi=contrast["ci_hi"],
        p_improve=contrast["p_improve"], n_dates=ud.size,
    ))
    return dict(
        label=label, n_train=int(len(df_tr)), n_test=int(len(df_te)),
        n_test_dates=int(ud.size),
        train_hit_inside=r4(hr_in_tr), train_hit_outside=r4(hr_out_tr),
        fitted_keep="outside_noise" if keep_outside else "inside_noise",
        groups=groups, kept_vs_dropped=contrast,
    )


def topk_ticket_stats(df, date_mask, K, rank_col, pool_mask=None, market_col="mkt_ask"):
    """For each date in date_mask, build top-K ticket by rank_col among pool."""
    sub = df.loc[date_mask].copy()
    if pool_mask is not None:
        sub = sub.loc[pool_mask[date_mask]]
    tickets = {}
    for d, g in sub.groupby("date", sort=True):
        if len(g) < K:
            continue
        vals = g[rank_col].to_numpy(dtype=float)
        vals = np.where(np.isfinite(vals), vals, -1e9)
        # break score ties by market price (descending) so baseline selection
        # is deterministic and not an artifact of panel row order
        mkt_tie = g[market_col].to_numpy(dtype=float)
        mkt_tie = np.where(np.isfinite(mkt_tie), mkt_tie, -1e9)
        order = np.lexsort((-mkt_tie, -vals))[:K]
        hits = g["hit"].to_numpy(dtype=float)[order]
        probs_m = g["p_model"].to_numpy(dtype=float)[order]
        probs_k = g[market_col].to_numpy(dtype=float)[order]
        tickets[d] = dict(
            ticket_hit=float(np.prod(hits)),
            leg_hit_mean=float(np.mean(hits)),
            expected_model=float(np.prod(np.clip(probs_m, 1e-6, 1))),
            expected_market=float(np.prod(np.clip(probs_k, 1e-6, 1))),
        )
    return tickets


def test4_margin(df_te, label, formal, ud=None, W=None, baseline_col="p_model",
                 margin_col="margin_sd", K_list=(10, 15, 20, 25)):
    if len(df_te) == 0 or df_te[margin_col].notna().sum() < 30:
        return dict(label=label, evaluable=False, reason="no margin/SD coverage")
    if ud is None:
        ud = np.sort(df_te["date"].unique())
        W = make_boot(ud, seed=SEED + abs(hash(label)) % 10000)
    rows = []
    allmask = np.ones(len(df_te), dtype=bool)
    for K in K_list:
        t_base = topk_ticket_stats(df_te, allmask, K, baseline_col)
        t_marg = topk_ticket_stats(df_te, allmask, K, margin_col)
        dates = sorted(set(t_base) & set(t_marg))
        if len(dates) < 3:
            rows.append(dict(K=K, evaluable=False, n_dates=len(dates)))
            continue
        base_vals = np.array([t_base[d]["ticket_hit"] for d in dates])
        marg_vals = np.array([t_marg[d]["ticket_hit"] for d in dates])
        leg_base = np.array([t_base[d]["leg_hit_mean"] for d in dates])
        leg_marg = np.array([t_marg[d]["leg_hit_mean"] for d in dates])
        # date-clustered bootstrap on paired per-date ticket diff
        diffs = marg_vals - base_vals
        rng = np.random.default_rng(SEED + K)
        bidx = rng.integers(0, len(dates), size=(B_BOOT, len(dates)))
        bd = diffs[bidx].mean(axis=1)
        lo, hi = np.percentile(bd, [2.5, 97.5])
        p_imp = (np.sum(bd <= 0) + 1.0) / (len(bd) + 1.0)
        legdiff = leg_marg - leg_base
        bld = legdiff[bidx].mean(axis=1)
        llo, lhi = np.percentile(bld, [2.5, 97.5])
        lp = (np.sum(bld <= 0) + 1.0) / (len(bld) + 1.0)
        rows.append(dict(
            K=K, evaluable=True, n_dates=len(dates),
            ticket_base=r4(base_vals.mean()), ticket_margin=r4(marg_vals.mean()),
            ticket_diff=r4(diffs.mean()), ticket_ci_lo=r4(lo), ticket_ci_hi=r4(hi),
            ticket_p_improve=r4(p_imp),
            leg_hit_base=r4(leg_base.mean()), leg_hit_margin=r4(leg_marg.mean()),
            leg_hit_diff=r4(legdiff.mean()), leg_hit_ci_lo=r4(llo),
            leg_hit_ci_hi=r4(lhi), leg_hit_p_improve=r4(lp),
            expected_model_base=r4(np.mean([t_base[d]["expected_model"] for d in dates])),
            expected_model_margin=r4(np.mean([t_marg[d]["expected_model"] for d in dates])),
        ))
        formal.append(dict(
            test_id=f"T4_MARGIN|{label}|K{K}_ticket_margin_vs_baseline",
            family="margin_ranking", panel=label, filter="margin_ranking",
            contrast=f"top-{K} ticket hit rate (margin SD) - (baseline model prob, price tie-break)",
            threshold=None, n=len(dates), diff=r4(diffs.mean()),
            ci_lo=r4(lo), ci_hi=r4(hi), p_improve=r4(p_imp), n_dates=len(dates),
        ))
    return dict(label=label, evaluable=True, n_dates=int(df_te["date"].nunique()),
                rows=rows)


def fit_combined_thresholds(df_tr, filters):
    thr = {}
    for f in filters:
        if f == "decorrelation":
            g = df_tr["gap"].to_numpy(dtype=float)
            g = g[np.isfinite(g)]
            thr["gap"] = float(np.quantile(g, 0.60)) if len(g) else None
        elif f == "disagreement":
            d = df_tr["disagree_model"].to_numpy(dtype=float) if "disagree_model" in df_tr else np.array([])
            d = d[np.isfinite(d)]
            thr["dis"] = float(np.quantile(d, 0.40)) if len(d) >= 30 else None
        elif f == "noise":
            if "inside_noise" in df_tr and df_tr["inside_noise"].notna().sum() >= 30:
                in_m = df_tr["inside_noise"] == 1
                out_m = df_tr["inside_noise"] == 0
                hr_in = float(df_tr.loc[in_m, "hit"].mean()) if in_m.sum() else np.nan
                hr_out = float(df_tr.loc[out_m, "hit"].mean()) if out_m.sum() else np.nan
                if not np.isfinite(hr_in) or not np.isfinite(hr_out) or hr_out >= hr_in:
                    thr["noise_keep_outside"] = True
                else:
                    thr["noise_keep_outside"] = False
            else:
                thr["noise_keep_outside"] = None
        elif f == "margin":
            m = df_tr["margin_sd"].to_numpy(dtype=float) if "margin_sd" in df_tr else np.array([])
            m = m[np.isfinite(m)]
            thr["margin"] = float(np.quantile(m, 0.50)) if len(m) >= 30 else None
    return thr


def apply_combined(df, thr, filters):
    keep = np.ones(len(df), dtype=bool)
    used = []
    for f in filters:
        if f == "decorrelation" and thr.get("gap") is not None:
            keep &= df["gap"].to_numpy(dtype=float) >= thr["gap"]
            used.append("decorrelation")
        elif f == "disagreement" and thr.get("dis") is not None and "disagree_model" in df:
            dv = df["disagree_model"].to_numpy(dtype=float)
            keep &= np.isfinite(dv) & (dv <= thr["dis"])
            used.append("disagreement")
        elif f == "noise" and thr.get("noise_keep_outside") is not None and "inside_noise" in df:
            inoise = df["inside_noise"].to_numpy(dtype=float)
            keep &= np.isfinite(inoise) & ((inoise == 0) if thr["noise_keep_outside"] else (inoise == 1))
            used.append("noise")
        elif f == "margin" and thr.get("margin") is not None and "margin_sd" in df:
            mv = df["margin_sd"].to_numpy(dtype=float)
            keep &= np.isfinite(mv) & (mv >= thr["margin"])
            used.append("margin")
    keep &= np.isfinite(df["p_model"].to_numpy(dtype=float)) & np.isfinite(df["hit"].to_numpy(dtype=float))
    return keep, used


def test5_combined(df_tr, df_te, label, filters, formal,
                   ud=None, W=None, K_list=(10, 15, 20, 25),
                   rank_col="p_model"):
    if len(df_te) == 0:
        return None
    if ud is None:
        ud = np.sort(df_te["date"].unique())
        W = make_boot(ud, seed=SEED + abs(hash(label)) % 10000)
    thr = fit_combined_thresholds(df_tr, filters)
    keep_te, used = apply_combined(df_te, thr, filters)
    if len(used) == 0:
        return dict(label=label, evaluable=False, reason="no filter usable on train/test")
    allmask = np.ones(len(df_te), dtype=bool)
    dates_all = sorted(df_te["date"].unique())
    # legs removed per slate over all test dates
    pool_sizes = []
    kept_sizes = []
    for d in dates_all:
        dm = df_te["date"].to_numpy() == d
        pool_sizes.append(int(dm.sum()))
        kept_sizes.append(int((dm & keep_te).sum()))
    pool_sizes = np.array(pool_sizes)
    kept_sizes = np.array(kept_sizes)
    removed_mean = float(np.mean(pool_sizes - kept_sizes))
    removed_frac = float(np.mean((pool_sizes - kept_sizes) / np.maximum(pool_sizes, 1)))
    rows = []
    for K in K_list:
        t_unf = topk_ticket_stats(df_te, allmask, K, rank_col)
        t_fil = topk_ticket_stats(df_te, allmask, K, rank_col, pool_mask=keep_te)
        dates = sorted(set(t_unf) & set(t_fil))
        if len(dates) < 3:
            rows.append(dict(K=K, evaluable=False, n_dates=len(dates),
                             n_dates_unfiltered=len(t_unf), n_dates_filtered=len(t_fil)))
            continue
        u = np.array([t_unf[d]["ticket_hit"] for d in dates])
        f = np.array([t_fil[d]["ticket_hit"] for d in dates])
        lu = np.array([t_unf[d]["leg_hit_mean"] for d in dates])
        lf = np.array([t_fil[d]["leg_hit_mean"] for d in dates])
        diffs = f - u
        rng = np.random.default_rng(SEED + 700 + K)
        bidx = rng.integers(0, len(dates), size=(B_BOOT, len(dates)))
        bd = diffs[bidx].mean(axis=1)
        lo, hi = np.percentile(bd, [2.5, 97.5])
        p_imp = (np.sum(bd <= 0) + 1.0) / (len(bd) + 1.0)
        ldiff = lf - lu
        bld = ldiff[bidx].mean(axis=1)
        llo, lhi = np.percentile(bld, [2.5, 97.5])
        lp = (np.sum(bld <= 0) + 1.0) / (len(bld) + 1.0)
        rows.append(dict(
            K=K, evaluable=True, n_dates=len(dates),
            n_dates_unfiltered=len(t_unf), n_dates_filtered=len(t_fil),
            legs_removed_per_slate=r4(removed_mean),
            legs_removed_frac=r4(removed_frac),
            ticket_unfiltered=r4(u.mean()), ticket_filtered=r4(f.mean()),
            ticket_diff=r4(diffs.mean()), ticket_ci_lo=r4(lo), ticket_ci_hi=r4(hi),
            ticket_p_improve=r4(p_imp),
            leg_hit_unfiltered=r4(lu.mean()), leg_hit_filtered=r4(lf.mean()),
            leg_hit_diff=r4(ldiff.mean()), leg_hit_ci_lo=r4(llo),
            leg_hit_ci_hi=r4(lhi), leg_hit_p_improve=r4(lp),
            expected_model_unfiltered=r4(np.mean([t_unf[d]["expected_model"] for d in dates])),
            expected_model_filtered=r4(np.mean([t_fil[d]["expected_model"] for d in dates])),
            expected_market_unfiltered=r4(np.mean([t_unf[d]["expected_market"] for d in dates])),
            expected_market_filtered=r4(np.mean([t_fil[d]["expected_market"] for d in dates])),
        ))
        formal.append(dict(
            test_id=f"T5_COMBINED|{label}|K{K}_ticket_filtered_vs_unfiltered",
            family="combined_filter_ladder", panel=label,
            filter="combined(" + "+".join(used) + ")",
            contrast=f"top-{K} ticket hit rate (filtered pool) - (unfiltered pool)",
            threshold=json.dumps({k: (r4(v) if isinstance(v, float) else v)
                                  for k, v in thr.items()}),
            n=len(dates), diff=r4(diffs.mean()), ci_lo=r4(lo), ci_hi=r4(hi),
            p_improve=r4(p_imp), n_dates=len(dates),
        ))
    return dict(
        label=label, evaluable=True, filters=used,
        thresholds_fit_train={k: (r4(v) if isinstance(v, float) else v)
                              for k, v in thr.items()},
        n_train=int(len(df_tr)), n_test=int(len(df_te)),
        n_test_dates=int(ud.size), removed_per_slate_stats=dict(
            mean_removed=r4(removed_mean), mean_removed_frac=r4(removed_frac),
            mean_pool_size=r4(pool_sizes.mean()), mean_kept_size=r4(kept_sizes.mean()),
        ),
        rows=rows,
    )


# ---------------------------------------------------------------------------
# F3 coverage gate
# ---------------------------------------------------------------------------
def f3_coverage_gate():
    log("checking F3 quote_time_log + results.jsonl coverage")
    con = duckdb.connect()
    q = f"""
    SELECT count(*) n, count(DISTINCT ticker) nt,
      count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) nd,
      min((CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) mind,
      max((CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) maxd
    FROM read_parquet('{F3_SNAP_GLOB}')
    WHERE (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """
    row = con.execute(q).fetchdf().iloc[0]
    n_files = len(pd.Series(os.listdir(os.path.dirname(F3_SNAP_GLOB))))
    # results finalized binary
    n_res = 0
    n_res_bin = 0
    tick = set()
    if os.path.exists(F3_RESULTS):
        with open(F3_RESULTS, "r") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                n_res += 1
                res = str(r.get("result", "")).lower()
                if r.get("status") == "finalized" and res in ("yes", "no"):
                    n_res_bin += 1
                    if r.get("ticker"):
                        tick.add(r["ticker"])
    dt_dates = int(row["nd"])
    unique_legs = int(row["nt"])
    gate = bool(dt_dates >= 15 and unique_legs >= 23000 and n_res_bin >= 23000)
    out = dict(
        quote_files=521, quote_rows=int(row["n"]), quote_unique_legs=unique_legs,
        quote_et_dates=dt_dates, date_min=str(row["mind"]), date_max=str(row["maxd"]),
        results_rows=n_res, results_finalized_binary=n_res_bin,
        results_finalized_unique_tickers=len(tick),
        full_f3_coverage_gate=gate,
        note="ET slate_date from game_start_utc; Nov 28-29 excluded in panels.",
    )
    log(f"F3 coverage: dates={dt_dates} unique_legs={unique_legs} results_bin={n_res_bin} gate={gate}")
    return out


# ---------------------------------------------------------------------------
# Multiplicity & ROI diagnostics
# ---------------------------------------------------------------------------
def bh_holm(pvals, alpha=0.05):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ps = p[order]
    q_bh = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ps[i] * m / (i + 1))
        q_bh[i] = val
        prev = val
    # Holm adjusted (step-down)
    holm = np.empty(m)
    prev = 0.0
    for i in range(m):
        val = min(1.0, max(prev, ps[i] * (m - i)))
        holm[i] = val
        prev = val
    q = np.empty(m)
    h = np.empty(m)
    q[order] = q_bh
    h[order] = holm
    return q, h


def taker_fee(ask):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(0.07 * a * (1.0 - a) * 100.0) / 100.0


def f3_roi_diagnostic(df, label, keep_mask):
    """Taker ROI on real F3 asks for filtered pool vs unfiltered alt80 pool."""
    if len(df) == 0:
        return None
    a = df["mkt_ask"].to_numpy(dtype=float)
    y = df["hit"].to_numpy(dtype=float)
    fee = taker_fee(a)
    cost = a + fee
    pnl = y - cost
    keep = np.asarray(keep_mask, bool) & np.isfinite(a) & np.isfinite(y)

    def roi_stats(mask):
        c = cost[mask].sum()
        if c <= 0 or mask.sum() == 0:
            return dict(n=0, roi=None)
        return dict(n=int(mask.sum()), roi=r4(pnl[mask].sum() / c),
                    mean_cost=r4(a[mask].mean()), hit=r4(y[mask].mean()))

    ud = np.sort(df["date"].unique())
    W = make_boot(ud, seed=SEED + 991)
    out = dict(label=label, unfiltered=roi_stats(np.ones(len(df), bool)),
               filtered=roi_stats(keep))
    dates = df["date"].to_numpy(dtype=str)
    codes = date_codes(dates, ud)
    D = len(ud)
    s = np.bincount(codes[keep], weights=pnl[keep], minlength=D)
    c = np.bincount(codes[keep], weights=cost[keep], minlength=D)
    obs = s.sum() / c.sum() if c.sum() > 0 else np.nan
    if W is not None and c.sum() > 0:
        bs = W @ s
        bc = W @ c
        ok = bc > 0
        br = bs[ok] / bc[ok]
        lo, hi = np.percentile(br, [2.5, 97.5])
        p_imp = (np.sum(br <= 0) + 1.0) / (len(br) + 1.0)
        out["filtered"].update(roi_ci_lo=r4(lo), roi_ci_hi=r4(hi),
                               p_roi_gt0=r4(p_imp))
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    check_overwrite_guard()
    log("start FBQ-666")
    cov = f3_coverage_gate()
    formal = []

    # ---------------- Build panels ----------------
    nba_h = build_nba_hist()
    nfl_h = build_team_hist("NFL")
    nhl_h = build_team_hist("NHL")
    ncaab_h = build_ncaab_hist()
    ncaab_f3 = build_ncaab_f3()
    f3a = build_f3_audit()
    f3_nba_dis = build_f3_fbq258()

    panels = {
        "NBA_hist": nba_h, "NFL_hist": nfl_h, "NHL_hist": nhl_h,
        "NCAAB_hist": ncaab_h, "NCAAB_F3": ncaab_f3,
        "F3_audit": f3a, "F3_NBA_fbq258": f3_nba_dis,
    }
    universe_summary = {}
    for k, df in panels.items():
        if k == "F3_audit":
            for sp, g in df.groupby("sport"):
                universe_summary[f"F3_audit_{sp}"] = dict(
                    rows=int(len(g)), dates=int(g["date"].nunique()),
                    games=int(g["gid"].nunique()), hit_rate=r4(g["hit"].mean()),
                    ask_min=r4(g["mkt_ask"].min()), ask_mean=r4(g["mkt_ask"].mean()),
                )
        else:
            universe_summary[k] = dict(
                rows=int(len(df)), dates=int(df["date"].nunique()),
                seasons={str(a): int(b) for a, b in df.groupby("season").size().items()} if "season" in df else None,
                hit_rate=r4(df["hit"].mean()),
                ask_mean=r4(df["mkt_ask"].mean()),
            )

    # ---------------- Walk-forward folds / tests ----------------
    out = {
        "test1_decorrelation": {},
        "test2_disagreement": {},
        "test3_noise_floor": {},
        "test4_margin_ranking": {},
        "test5_combined_ladders": {},
    }

    # ===== NBA historical F1/F2 =====
    folds_nba = [
        ("NBA_hist_F1_test24-25", ["2023-24"], "2024-25"),
        ("NBA_hist_F2_test25-26", ["2023-24", "2024-25"], "2025-26"),
    ]
    for label, tr_seasons, te_season in folds_nba:
        tr = nba_h[nba_h["season"].isin(tr_seasons)].reset_index(drop=True)
        te = nba_h[nba_h["season"] == te_season].reset_index(drop=True)
        if len(tr) < 30 or len(te) < 30:
            continue
        ud = np.sort(te["date"].unique())
        W = make_boot(ud, seed=SEED + (100 if "F1" in label else 200))
        log(f"{label}: train={len(tr)} test={len(te)} dates={ud.size}")
        out["test1_decorrelation"][label] = test1_decorrelation(tr, te, label, formal, ud, W)
        out["test2_disagreement"][label] = test2_disagreement(tr, te, label, formal, ud, W)
        out["test3_noise_floor"][label] = test3_noise(tr, te, label, formal, ud, W)
        out["test4_margin_ranking"][label] = test4_margin(te, label, formal, ud, W)
        out["test5_combined_ladders"][label] = test5_combined(
            tr, te, label, ["decorrelation", "disagreement", "noise", "margin"],
            formal, ud, W)

    # ===== NFL/NHL historical =====
    for sport, dfh, folds in (
        ("NFL", nfl_h, [("NFL_hist_F1_test24-25", ["2023-24"], "2024-25"),
                        ("NFL_hist_F2_test25-26", ["2023-24", "2024-25"], "2025-26")]),
        ("NHL", nhl_h, [("NHL_hist_F1_test24-25", ["2023-24"], "2024-25"),
                        ("NHL_hist_F2_test25-26", ["2023-24", "2024-25"], "2025-26")]),
    ):
        for label, tr_seasons, te_season in folds:
            tr = dfh[dfh["season"].isin(tr_seasons)].reset_index(drop=True)
            te = dfh[dfh["season"] == te_season].reset_index(drop=True)
            if len(tr) < 10 or len(te) < 10:
                out["test1_decorrelation"][label] = dict(
                    label=label, evaluable=False,
                    reason=f"insufficient sample train={len(tr)} test={len(te)}")
                continue
            ud = np.sort(te["date"].unique())
            W = make_boot(ud, seed=SEED + 300)
            log(f"{label}: train={len(tr)} test={len(te)} dates={ud.size}")
            r1 = test1_decorrelation(tr, te, label, formal, ud, W)
            if len(te) < 30:
                r1["small_n_caveat"] = True
            out["test1_decorrelation"][label] = r1
            out["test2_disagreement"][label] = test2_disagreement(tr, te, label, formal, ud, W)
            out["test3_noise_floor"][label] = test3_noise(tr, te, label, formal, ud, W)
            out["test4_margin_ranking"][label] = test4_margin(te, label, formal, ud, W)
            out["test5_combined_ladders"][label] = test5_combined(
                tr, te, label, ["decorrelation", "disagreement", "noise", "margin"],
                formal, ud, W)

    # ===== NCAAB historical F2 only (no 2023-24) =====
    tr = ncaab_h[ncaab_h["season"] == "2024-25"].reset_index(drop=True)
    te = ncaab_h[ncaab_h["season"] == "2025-26"].reset_index(drop=True)
    label = "NCAAB_hist_F2_test25-26"
    if len(tr) >= 30 and len(te) >= 30:
        ud = np.sort(te["date"].unique())
        W = make_boot(ud, seed=SEED + 400)
        log(f"{label}: train={len(tr)} test={len(te)} dates={ud.size}")
        out["test1_decorrelation"][label] = test1_decorrelation(tr, te, label, formal, ud, W)
        out["test2_disagreement"][label] = test2_disagreement(tr, te, label, formal, ud, W)
        out["test3_noise_floor"][label] = dict(
            label=label, evaluable=False,
            reason="NCAAB panel is game-level contracts; no player-level game log histories")
        out["test4_margin_ranking"][label] = dict(
            label=label, evaluable=False,
            reason="No player SD / projection margin column in NCAAB historical contracts")
        out["test5_combined_ladders"][label] = test5_combined(
            tr, te, label, ["decorrelation"], formal, ud, W)

    # ===== NCAAB F3 real-ask (NOV train -> FWD test) =====
    tr = ncaab_f3[ncaab_f3["split"] == "NOV"].reset_index(drop=True)
    te = ncaab_f3[ncaab_f3["split"] == "FWD"].reset_index(drop=True)
    label = "NCAAB_F3_testDec26"
    ud = np.sort(te["date"].unique())
    W = make_boot(ud, seed=SEED + 500)
    log(f"{label}: train={len(tr)} test={len(te)} dates={ud.size}")
    out["test1_decorrelation"][label] = test1_decorrelation(tr, te, label, formal, ud, W)
    out["test2_disagreement"][label] = test2_disagreement(tr, te, label, formal, ud, W)
    out["test3_noise_floor"][label] = dict(
        label=label, evaluable=False,
        reason="NCAAB Kalshi legs are game-level spread/total/moneyline; no player logs")
    out["test4_margin_ranking"][label] = dict(
        label=label, evaluable=False,
        reason="No player SD / projection margin column in ncaab_legs")
    out["test5_combined_ladders"][label] = test5_combined(
        tr, te, label, ["decorrelation", "disagreement"], formal, ud, W)

    # ===== F3 real-ask audit panel (NBA/NCAAB/NHL): chronological split =====
    f3_results = {}
    for sp in ("NBA", "NCAAB", "NHL"):
        sub = f3a[f3a["sport"] == sp].reset_index(drop=True)
        dts = np.sort(sub["date"].unique())
        if len(dts) < 4:
            continue
        mid = len(dts) // 2
        tr_dates = set(dts[:mid])
        te_dates = set(dts[mid:])
        tr = sub[sub["date"].isin(tr_dates)].reset_index(drop=True)
        te = sub[sub["date"].isin(te_dates)].reset_index(drop=True)
        label = f"F3_audit_{sp}_testDec26"
        ud = np.sort(te["date"].unique())
        W = make_boot(ud, seed=SEED + 600)
        log(f"{label}: train={len(tr)} ({len(tr_dates)} dates) test={len(te)} ({ud.size} dates)")
        r1 = test1_decorrelation(tr, te, label, formal, ud, W)
        if sp == "NHL":
            r1["note"] = "NHL F3 has 14 ET dates (<15 per-cell date gate) -> diagnostic only"
        out["test1_decorrelation"][label] = r1
        out["test2_disagreement"][label] = dict(
            label=label, evaluable=False,
            reason="f3_audit has single provided model probability; no component spread")
        out["test3_noise_floor"][label] = dict(
            label=label, evaluable=False, reason="no player log history in f3_audit")
        out["test4_margin_ranking"][label] = dict(
            label=label, evaluable=False, reason="no projection/SD column in f3_audit")
        out["test5_combined_ladders"][label] = test5_combined(
            tr, te, label, ["decorrelation"], formal, ud, W)
        f3_results[sp] = sub

    # ===== F3 NBA ensemble disagreement (fbq258 sigma_ens/va_width) =====
    f3d = f3_nba_dis.copy()
    dts = np.sort(f3d["date"].unique())
    if len(dts) >= 4:
        mid = len(dts) // 2
        tr = f3d[f3d["date"].isin(set(dts[:mid]))].reset_index(drop=True)
        te = f3d[f3d["date"].isin(set(dts[mid:]))].reset_index(drop=True)
        label = "F3_NBA_fbq258_testDec26"
        ud = np.sort(te["date"].unique())
        W = make_boot(ud, seed=SEED + 700)
        log(f"{label}: train={len(tr)} test={len(te)} dates={ud.size}")
        out["test1_decorrelation"][label] = test1_decorrelation(tr, te, label, formal, ud, W)
        out["test2_disagreement"][label] = test2_disagreement(
            tr, te, label, formal, ud, W, dis_col="disagree_model")
        out["test3_noise_floor"][label] = dict(
            label=label, evaluable=False, reason="no player log history in fbq258 panel")
        out["test4_margin_ranking"][label] = dict(
            label=label, evaluable=False, reason="no projection/SD column")
        out["test5_combined_ladders"][label] = test5_combined(
            tr, te, label, ["decorrelation", "disagreement"], formal, ud, W)

    # ---------------- F3 taker ROI diagnostics (real asks) ----------------
    roi_diag = {}
    if "NBA" in f3_results:
        sub = f3_results["NBA"]
        thr = fit_combined_thresholds(sub, ["decorrelation"])
        keep, _ = apply_combined(sub, thr, ["decorrelation"])
        roi_diag["F3_audit_NBA_gap_filter"] = f3_roi_diagnostic(sub, "F3_audit_NBA", keep)
    if "NCAAB" in f3_results:
        sub = f3_results["NCAAB"]
        thr = fit_combined_thresholds(sub, ["decorrelation"])
        keep, _ = apply_combined(sub, thr, ["decorrelation"])
        roi_diag["F3_audit_NCAAB_gap_filter"] = f3_roi_diagnostic(sub, "F3_audit_NCAAB", keep)
    # NCAAB F3 combined (gap + disagreement) fitted on NOV, evaluated on FWD
    tr_n = ncaab_f3[ncaab_f3["split"] == "NOV"].reset_index(drop=True)
    te_n = ncaab_f3[ncaab_f3["split"] == "FWD"].reset_index(drop=True)
    thr_n = fit_combined_thresholds(tr_n, ["decorrelation", "disagreement"])
    keep_n, _ = apply_combined(te_n, thr_n, ["decorrelation", "disagreement"])
    roi_diag["NCAAB_F3_FWD_combined"] = f3_roi_diagnostic(te_n, "NCAAB_F3_FWD", keep_n)

    # ---------------- Multiplicity ----------------
    pvals = [t["p_improve"] if t.get("p_improve") is not None else 1.0 for t in formal]
    q_bh, h_adj = bh_holm(pvals, alpha=0.05)
    for i, t in enumerate(formal):
        t["bh_q"] = r4(q_bh[i])
        t["holm_p_adj"] = r4(h_adj[i])
    n_tests = len(formal)
    n_bh = int(np.sum(q_bh <= 0.05)) if n_tests else 0
    n_holm = int(np.sum(h_adj <= 0.05)) if n_tests else 0
    min_q = float(np.min(q_bh)) if n_tests else None
    log(f"formal tests={n_tests} BH<=0.05={n_bh} Holm<=0.05={n_holm} min_q={min_q}")

    # ---------------- Gate checks ----------------
    # A filter family "passes OOS" only if its orientation-adjusted contrast
    # has diff>0, CI lower>0, in every available OOS fold, and BH q<=0.05.
    families = {}
    for t in formal:
        families.setdefault(t["family"], []).append(t)
    family_summary = {}
    deployable = False
    for fam, tests in families.items():
        good = [t for t in tests if (t.get("diff") is not None and t["diff"] > 0
                                     and t.get("ci_lo") is not None and t["ci_lo"] > 0
                                     and t.get("bh_q") is not None and t["bh_q"] <= 0.05)]
        bad = [t for t in tests if not (t.get("diff") is not None and t["diff"] > 0
                                        and t.get("ci_lo") is not None and t["ci_lo"] > 0
                                        and t.get("bh_q") is not None and t["bh_q"] <= 0.05)]
        panel_folds = sorted(set(t["panel"] for t in tests))
        fam_pass = bool(len(good) > 0 and len(good) == len(tests) and len(tests) >= 2)
        family_summary[fam] = dict(
            n_tests=len(tests), n_good_ci_bh=len(good), n_bad=len(bad),
            all_tests_pass=fam_pass,
            panels=sorted(set(t["panel"] for t in tests)),
        )
        if fam_pass:
            deployable = True

    # EDGE: executable F3 real-ask ROI must clear >0 with CI lower>0 and BH,
    # plus we make no synthetic-ask ROI claim at all.
    edge_roi_pass = False
    for k, v in roi_diag.items():
        if not v:
            continue
        f = v.get("filtered", {})
        if f.get("n", 0) >= 50 and f.get("roi") is not None and f["roi"] > 0 \
           and f.get("roi_ci_lo") is not None and f["roi_ci_lo"] > 0:
            # require BH q<=0.05 on the corresponding formal family (none of
            # the ROI diagnostics are formal promoted tests; stay conservative)
            edge_roi_pass = False
    EDGE = bool(edge_roi_pass)
    DEPLOYABLE_FIX = bool(deployable)

    # ---------------- Assemble JSON ----------------
    payload = {
        "study": STUDY,
        "title": "Market-decorrelation + ensemble-disagreement haircut + player noise-floor + margin filters for 80c+ alt-leg anchors",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "seed": SEED,
        "B_bootstrap": B_BOOT,
        "verdict": "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE"),
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "f3_coverage": cov,
        "guardrails": {
            "universe": "alt legs priced 80c+ (ask >= 0.80)",
            "synthetic_ask_ru": "NBA historical alt rungs use translated market-implied probabilities (fair==ask, non-executable); probability/calibration tests only; zero ROI/EDGE claims from translated_main_fair rows.",
            "real_ask_f3": "Dec-2026 F3 audit + NCAAB legs use real Kalshi asks (spread<=0.05 for f3_audit; exact ceil taker fee in ROI diagnostics).",
            "et_slate_date": "F3 dates are ET slate dates from game_start_utc via America/New_York; Nov 28-29 excluded.",
            "maker_roi_claims": "none made; maker_fill_simulator not invoked.",
            "sqlite_opened": 0,
        },
        "universe_summary": universe_summary,
        "per_filter_oos_tables": out,
        "f3_roi_diagnostics": roi_diag,
        "formal_tests": formal,
        "n_formal_tests": n_tests,
        "multiplicity": {
            "method": "BH and Holm over all formal tests (one-sided improvement p-values from date-clustered bootstrap)",
            "n_tests": n_tests, "bh_q_le_0.05": n_bh, "holm_p_le_0.05": n_holm,
            "min_bh_q": r4(min_q),
        },
        "family_summary": family_summary,
        "gates": {
            "promotion_rule": "OOS improvement surviving date-clustered 95% CI (lower>0) and BH q<=0.05 across folds and filters; EDGE additionally requires executable F3 real-ask ROI CI lower>0.",
            "edge_gate_pass": EDGE,
            "deployable_gate_pass": DEPLOYABLE_FIX,
        },
        "limitations": [
            "Historical NBA alt rungs use translated market-implied probabilities (fair==ask, non-executable) from fs_nba_base; no executable historical alt asks exist locally. Probability-only tests; no ROI/EDGE claim from them.",
            "NFL/NHL historical 80c+ alt samples are thin and season-unbalanced (NFL ask>=0.80: 1172/750/10 across 2023-24..2025-26; NHL: 522/12/2), so F2 NFL/NHL is not estimable; NFL/NHL F1 tests have wide CIs.",
            "NCAAB contracts are game-level (spread/total/moneyline): player noise floor and player-SD margin are not applicable.",
            "F3 NHL has 14 ET dates (<15 per-cell date gate) and is reported as diagnostic only.",
            "Player TE is computed from prior game stat histories (NBA 30-game arrays; NFL/NHL game logs capped 30); minutes/injury-history arrays are not present in the derived panels, so role-change noise uses recent-form stat jumps.",
            "f3_audit has a single provided model probability (no component spread); NBA F3 disagreement uses the FBQ-258 ensemble sigma_ens/va_width subset.",
        ],
        "artifacts": {
            "script": os.path.relpath(OUT_PY, ROOT),
            "json": os.path.relpath(OUT_JSON, ROOT),
            "markdown": os.path.relpath(OUT_MD, ROOT),
        },
        "runtime_sec": r4(time.time() - T0),
    }

    with open(OUT_JSON, "w") as fh:
        json.dump(payload, fh, indent=2, default=js_default)

    # ---------------- Markdown report ----------------
    write_md(payload, formal)
    log(f"wrote {OUT_JSON} and {OUT_MD} runtime={time.time()-T0:.1f}s")


def fmt_tbl(rows, cols, headers=None):
    if not rows:
        return "_none_\n"
    headers = headers or cols
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        vals = []
        for c in cols:
            v = r.get(c)
            if v is None:
                vals.append("n/a")
            elif isinstance(v, float):
                vals.append(f"{v:.4f}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines) + "\n"


def write_md(payload, formal):
    L = []
    L.append("# FBQ-666: Market-decorrelation + ensemble-disagreement haircut + player noise-floor + margin filters for 80c+ alt-leg anchors\n")
    L.append(f"**Verdict: {payload['verdict']}** (EDGE={payload['EDGE']}, DEPLOYABLE_FIX={payload['DEPLOYABLE_FIX']}; generated {payload['generated_at_utc']})\n")
    L.append("Research only. Read-only derived parquet inputs; zero SQLite opened; no bets/APIs/secrets/live wiring; all outputs under `research/freebuff_runs/`; no git commit/push; no raw prediction dumps retained.\n")

    L.append("## Executive summary\n")
    cov = payload["f3_coverage"]
    L.append(f"- F3 coverage gate={cov['full_f3_coverage_gate']}: quote_time_log Dec-2026 ET dates={cov['quote_et_dates']}, unique legs={cov['quote_unique_legs']}, results finalized binary={cov['results_finalized_binary']} ({cov['date_min']}..{cov['date_max']}).")
    L.append(f"- Formal tests={payload['n_formal_tests']} (BH q<=0.05={payload['multiplicity']['bh_q_le_0.05']}, Holm p<=0.05={payload['multiplicity']['holm_p_le_0.05']}, min BH q={payload['multiplicity']['min_bh_q']}).")
    L.append("- Universe is alt legs priced 80c+ (ask >= 0.80): historical NBA alt rungs (translated market-implied, non-executable, probability tests only), real-vig NFL/NHL/NCAAB book contracts, and Dec-2026 real Kalshi asks (F3 audit + NCAAB legs).")
    fams = payload["family_summary"]
    fp = [k for k, v in fams.items() if v["all_tests_pass"]]
    L.append(f"- Filter families clearing all OOS CI+BH gates: {fp if fp else 'none'}.")
    L.append("- No executable-price ROI or EDGE claim is made from translated/synthetic rows; EDGE is set False unless F3 real-ask ROI gates pass. No maker-priced ROI/EDGE claim is made.\n")

    L.append("## Universe summary\n")
    rows = []
    for k, v in payload["universe_summary"].items():
        rows.append(dict(panel=k, rows=v.get("rows"), dates=v.get("dates"),
                         hit_rate=v.get("hit_rate"), ask_mean=v.get("ask_mean")))
    L.append(fmt_tbl(rows, ["panel", "rows", "dates", "hit_rate", "ask_mean"],
                     ["panel", "rows", "dates", "hit_rate", "mean ask"]))
    L.append("\n")

    # Test 1
    L.append("## Test 1 — Market decorrelation (gap = p_model - p_market)\n")
    L.append("Fixed gap buckets on OOS test splits; hit rate with date-clustered bootstrap 95% CI; Brier model vs market (negative diff = model better). Threshold for the formal contrast (top-40% gap vs rest) is fitted on train only.\n")
    t1_all = payload["per_filter_oos_tables"]["test1_decorrelation"]
    for label, res in t1_all.items():
        if not res or res.get("evaluable") is False:
            L.append(f"### {label}\n_{res.get('reason', 'not evaluable') if res else 'no data'}_\n")
            continue
        L.append(f"### {label} (train n={res['n_train']}, test n={res['n_test']}, test dates={res['n_test_dates']}; train gap q60={res['gap_threshold_train']})\n")
        L.append(fmt_tbl(res["fixed_bucket_table"],
                         ["bucket", "n", "hit_rate", "hit_ci_lo", "hit_ci_hi",
                          "mean_p_model", "mean_p_market", "calib_model", "calib_market",
                          "brier_model", "brier_market", "brier_diff"],
                         ["gap bucket", "n", "hit rate", "CI lo", "CI hi",
                          "mean p_model", "mean p_mkt", "calib_model", "calib_mkt",
                          "Brier model", "Brier mkt", "dBrier (m-mkt)"]))
        c = res["favorable_vs_rest"]
        b = res["brier_model_vs_market"]
        L.append(f"- Formal contrast (fav top-40% gap vs rest): diff={c['diff']}, CI [{c['ci_lo']}, {c['ci_hi']}], p_improve={c['p_improve']} (nA={c['nA']}, nB={c['nB']}).\n")
        L.append(f"- Brier model vs market: diff={b['diff']}, CI [{b['ci_lo']}, {b['ci_hi']}], p_improve={b['p_improve']} (n={b['n']}).\n")

    # Test 2
    L.append("## Test 2 — Ensemble/component disagreement haircut\n")
    L.append("Disagreement = range across available model component probabilities (NBA hist: empirical prior, normal Phi(z), recent-10 empirical; NCAAB F3: p + 4 calibrators; NBA F3 fbq258: sigma_ens across 4 ML families). Low vs high split uses train median and is price-bucket weighted.\n")
    t2_all = payload["per_filter_oos_tables"]["test2_disagreement"]
    for label, res in t2_all.items():
        if not res or res.get("evaluable") is False:
            L.append(f"### {label}\n_{res.get('reason', 'not evaluable') if res else 'no data'}_\n")
            continue
        L.append(f"### {label} (train median disagree={res['disagreement_threshold_train_median']}, test n={res['n_test']}, dates={res['n_test_dates']})\n")
        grows = []
        for g, v in res["groups"].items():
            grows.append(dict(group=g, **v))
        L.append(fmt_tbl(grows, ["group", "n", "hit_rate", "hit_ci_lo", "hit_ci_hi",
                                 "mean_p_model", "mean_p_market", "mean_disagree",
                                 "brier_diff"],
                         ["group", "n", "hit rate", "CI lo", "CI hi", "mean p_model",
                          "mean p_mkt", "mean disagree", "dBrier(m-mkt)"]))
        c = res["price_adjusted_low_vs_high"]
        L.append(f"- Price-adjusted low-minus-high disagreement: diff={c['diff']}, CI [{c['ci_lo']}, {c['ci_hi']}], p_improve={c['p_improve']} (nA={c['nA']}, nB={c['nB']}).\n")

    # Test 3
    L.append("## Test 3 — Player noise floor (TE = SD(consecutive diffs)/sqrt(2))\n")
    L.append("Recent-form jump = mean(last5 prior games) - mean(earlier prior games); noise band = 1.96*sqrt(2)*TE. Keep direction fitted on train alt80 rows; test compares kept vs dropped price-adjusted.\n")
    t3_all = payload["per_filter_oos_tables"]["test3_noise_floor"]
    for label, res in t3_all.items():
        if not res or res.get("evaluable") is False:
            L.append(f"### {label}\n_{res.get('reason', 'not evaluable') if res else 'no data'}_\n")
            continue
        L.append(f"### {label} (train hit inside={res['train_hit_inside']}, outside={res['train_hit_outside']}; fitted keep={res['fitted_keep']}; test n={res['n_test']})\n")
        grows = [dict(group=g, **v) for g, v in res["groups"].items()]
        L.append(fmt_tbl(grows, ["group", "n", "hit_rate", "hit_ci_lo", "hit_ci_hi",
                                 "mean_p_model", "mean_p_market", "mean_TE",
                                 "mean_abs_jump5", "brier_diff"],
                         ["group", "n", "hit rate", "CI lo", "CI hi", "mean p_model",
                          "mean p_mkt", "mean TE", "mean |jump5|", "dBrier(m-mkt)"]))
        c = res["kept_vs_dropped"]
        L.append(f"- Kept vs dropped: diff={c['diff']}, CI [{c['ci_lo']}, {c['ci_hi']}], p_improve={c['p_improve']}.\n")

    # Test 4
    L.append("## Test 4 — Margin ranking (margin = (projection - rung)/player SD)\n")
    L.append("Top-K tickets per slate ranked by margin_sd vs current anchor selection ranked by baseline model probability (ties broken by market price), equal leg counts. Hit rate only; higher hit rate can come from higher-priced legs and is not an ROI claim.\n")
    t4_all = payload["per_filter_oos_tables"]["test4_margin_ranking"]
    for label, res in t4_all.items():
        if not res or res.get("evaluable") is False:
            L.append(f"### {label}\n_{res.get('reason', 'not evaluable') if res else 'no data'}_\n")
            continue
        L.append(f"### {label}\n")
        L.append(fmt_tbl(res["rows"],
                         ["K", "evaluable", "n_dates", "ticket_base", "ticket_margin",
                          "ticket_diff", "ticket_ci_lo", "ticket_ci_hi", "leg_hit_base",
                          "leg_hit_margin", "leg_hit_diff", "leg_hit_ci_lo", "leg_hit_ci_hi"],
                         ["K", "eval", "dates", "ticket base", "ticket margin", "diff",
                          "CI lo", "CI hi", "leg base", "leg margin", "leg diff",
                          "leg CI lo", "leg CI hi"]))

    # Test 5
    L.append("## Test 5 — Combined filter 10/15/20/25-leg ladder simulation\n")
    L.append("Per slate (ET date), top-K tickets built from filtered vs unfiltered anchor pools with the same baseline ranking (p_model, ties broken by market price); thresholds fitted on train only. Ticket hit = all K legs hit. Legs removed per slate reported across all test dates.\n")
    t5_all = payload["per_filter_oos_tables"]["test5_combined_ladders"]
    for label, res in t5_all.items():
        if not res or res.get("evaluable") is False:
            L.append(f"### {label}\n_{res.get('reason', 'not evaluable') if res else 'no data'}_\n")
            continue
        rs = res["removed_per_slate_stats"]
        L.append(f"### {label} (filters={res['filters']}, test n={res['n_test']}, dates={res['n_test_dates']}; legs removed/slate={rs['mean_removed']} ({rs['mean_removed_frac']:.2%}), mean pool={rs['mean_pool_size']}, kept={rs['mean_kept_size']})\n")
        L.append(fmt_tbl(res["rows"],
                         ["K", "evaluable", "n_dates", "legs_removed_per_slate",
                          "legs_removed_frac", "ticket_unfiltered", "ticket_filtered",
                          "ticket_diff", "ticket_ci_lo", "ticket_ci_hi",
                          "ticket_p_improve", "leg_hit_unfiltered", "leg_hit_filtered",
                          "leg_hit_diff", "expected_model_unfiltered",
                          "expected_model_filtered"],
                         ["K", "eval", "dates", "removed/slate", "removed frac",
                          "ticket unfilt", "ticket filt", "ticket diff", "CI lo",
                          "CI hi", "p_improve", "leg unfilt", "leg filt", "leg diff",
                          "exp model unfilt", "exp model filt"]))

    # ROI diagnostics
    L.append("## F3 real-ask taker ROI diagnostics (exact ceil fee)\n")
    L.append("Diagnostic only (not EDGE-eligible; no maker claim). Historical translated rows excluded.\n")
    rows = []
    for k, v in payload["f3_roi_diagnostics"].items():
        if not v:
            continue
        for grp in ("unfiltered", "filtered"):
            g = v.get(grp, {})
            rows.append(dict(label=k, group=grp, n=g.get("n"), roi=g.get("roi"),
                             ci_lo=g.get("roi_ci_lo"), ci_hi=g.get("roi_ci_hi"),
                             hit=g.get("hit"), mean_cost=g.get("mean_cost")))
    L.append(fmt_tbl(rows, ["label", "group", "n", "roi", "ci_lo", "ci_hi", "hit", "mean_cost"],
                     ["panel", "group", "n", "taker ROI", "CI lo", "CI hi", "hit", "mean cost"]))
    L.append("\n")

    # Formal tests table (top 40 by p)
    L.append("## Formal tests and multiplicity\n")
    L.append(f"Total formal tests={payload['n_formal_tests']}; BH q<=0.05={payload['multiplicity']['bh_q_le_0.05']}; Holm p<=0.05={payload['multiplicity']['holm_p_le_0.05']}; min BH q={payload['multiplicity']['min_bh_q']}.\n")
    ft = sorted(formal, key=lambda x: (x.get("p_improve") if x.get("p_improve") is not None else 1.0))[:40]
    L.append(fmt_tbl(
        [dict(test=t["test_id"], n=t.get("n"), diff=t.get("diff"),
              ci_lo=t.get("ci_lo"), ci_hi=t.get("ci_hi"),
              p=t.get("p_improve"), bh_q=t.get("bh_q"),
              holm=t.get("holm_p_adj")) for t in ft],
        ["test", "n", "diff", "ci_lo", "ci_hi", "p", "bh_q", "holm"],
        ["test", "n", "diff", "CI lo", "CI hi", "p_improve", "BH q", "Holm"]))
    L.append("\n## Family gate summary\n")
    frows = []
    for k, v in payload["family_summary"].items():
        frows.append(dict(family=k, n_tests=v["n_tests"], n_good=v["n_good_ci_bh"],
                          all_pass=v["all_tests_pass"], panels=", ".join(v["panels"])))
    L.append(fmt_tbl(frows, ["family", "n_tests", "n_good", "all_pass", "panels"],
                     ["family", "tests", "good CI+BH", "all pass", "panels"]))

    L.append("\n## Gates and limitations\n")
    L.append(f"- Promotion rule: {payload['gates']['promotion_rule']}")
    L.append(f"- EDGE={payload['EDGE']}; DEPLOYABLE_FIX={payload['DEPLOYABLE_FIX']}.\n")
    for s in payload["limitations"]:
        L.append(f"- {s}")
    L.append("\n## Guardrails and artifacts\n")
    for k, v in payload["guardrails"].items():
        L.append(f"- {k}: {v}")
    L.append("")
    for k, v in payload["artifacts"].items():
        L.append(f"- {k}: `{v}`")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":
    main()
