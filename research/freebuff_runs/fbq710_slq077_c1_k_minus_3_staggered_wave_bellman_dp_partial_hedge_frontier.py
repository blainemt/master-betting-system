#!/usr/bin/env python3
"""FBQ-710 SLQ-077 Child #1: K-3 staggered-wave Bellman DP partial-hedge &
cash-out frontier under live orderbook friction.

Research only. Read-only local inputs (parquet/jsonl). No SQLite writes, no
orders/API calls, no credential reads, no git commit/push. All outputs stay
under research/freebuff_runs/.

Core design
-----------
* F3 panel: real Dec-2026 Kalshi two-sided quotes (quote_time_log) +
  settled results.jsonl, ET slate_date from game_start_utc -> America/New_York.
  Each row is a synthetic K-leg ticket with 3 REMAINING legs A,B,C (K-3 early
  legs already won and settled before T_dec), real-vig mid p_fair and real
  NO ask q for each leg, exact ceil taker fee, spread <= 0.05, DNP/Out/scalar
  excluded. Zero translated_main_fair rows; zero synthetic-ask ROI claims.
* Wave structures from realized settlement vs next game start:
    WS3            : set_A < start_B and set_B < start_C (3 staggered waves).
    WS21_A_then_BC : set_A < start_B, set_B >= start_C (A wave then B,C wave).
    WS21_AB_then_C : set_A >= start_B, set_B < start_C, set_A < start_C.
    SIM            : all start before prior leg settles (simultaneous chain).
* Policies evaluated with exact contract accounting:
    H0_HOLD, H1_RFQ_CASHOUT(h), H3_SIM, H_K1_ONLY, H_K2_AFTER_A, H3_DP,
    plus H21_DP_A_then_BC / H21_SIMAB_then_C on 2+1 structures.
  H3_DP is solved by backward induction / vectorized bisection + Newton:
    stage 3 K-1 Kelly on C, stage 2 Bellman hedge on B, stage 1 Bellman
    hedge on A. Zero lookahead: each stage's continuation forecast uses the
    decision-time quotes; realized decisions at t1/t2 use the new quotes.
* Dual baseline: F3 Kalshi mid/ask (preds CSV) and F1/F2 historical real-vig
  NCAAB book_game_contract (B1_market_close=f_p_market, p_model=f_p_model)
  with chronological season walk-forward F1 (test 2024-25) and F2 (test
  2025-26); 2023-24 has zero real-vig p_model rows and is documented.
* Multiplicity: BH + Holm across every formal arm/slice/variable tested.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import shutil
import subprocess
import time
from collections import Counter
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

REPO = Path("/workspace/master-betting")
HERE = REPO / "research" / "freebuff_runs"
WORK = HERE / "fbq710_work"
QUOTE_GLOB = str(REPO / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")
RESULTS_JSONL = REPO / "research" / "forward_tracker" / "results.jsonl"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
NBA_BOX = HERE / "fbq704_work_v2" / "nba_box_2026.parquet"

STEM = "fbq710_slq077_c1_k_minus_3_staggered_wave_bellman_dp_partial_hedge_frontier"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PY = HERE / f"{STEM}.py"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER_FINDINGS = HERE / "MASTER_FINDINGS.md"
PANEL_PATH = WORK / "k3_panel.parquet"

ET = "America/New_York"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
KS = (4, 5, 7)                    # K total legs -> K-3 early legs, 3 remaining
R_GRID = (0.5, 1.0, 2.0, 5.0, 10.0, 25.0)
H_GRID = (0.00, 0.06, 0.10, 0.15, 0.25)
SPREAD_BANDS = ("ALL", "le2c", "3to5c", "gt5c")
STRUCTURES = ("WS3", "WS21_A_then_BC", "WS21_AB_then_C", "SIM")
C_PAYOUT = 100.0
B_BOOT = 2000
SEED = 710710
C_SAMPLE_PER_DATE = 320
MAX_VARIANTS = 1
SPREAD_MAX = 0.05
TRANSLATED_MAIN_FAIR_USED = 0
MAKER_CLAIM_ALLOWED = False


def log(msg: str) -> None:
    print(f"[FBQ-710 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def utc_to_et_date(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return None
    try:
        t = pd.Timestamp(s)
    except Exception:
        return None
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.tz_convert(ET).strftime("%Y-%m-%d")


def guard_no_overwrite(path: Path) -> None:
    rel = path.relative_to(REPO).as_posix()
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", rel], cwd=REPO,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    ).returncode == 0
    if tracked:
        raise FileExistsError(f"Refusing to overwrite git-tracked file: {rel}")


# ---------------------------------------------------------------------------
# Exact fees / cash-out / Bellman DP
# ---------------------------------------------------------------------------
def fee_no_vec(q):
    """Exact cent-rounded Kalshi taker fee per contract: ceil(7*q*(1-q))/100."""
    q = np.asarray(q, dtype=float)
    return np.where((q > 0.0) & (q < 1.0), np.ceil(7.0 * q * (1.0 - q) - 1e-12) / 100.0, 0.0)


def exact_net_frac_vec(g):
    """CoS-093A exact floor_to_centicent net cash-out proceeds per $1 payout (C=100)."""
    g = np.clip(np.asarray(g, dtype=float), 0.0, 1.0)
    C = C_PAYOUT
    gross = C * g
    raw = 0.07 * C * g * (1.0 - g)
    net = np.floor((gross - raw) * 10000.0 + 1e-6) / 10000.0
    net = np.where(g >= 1.0, gross, np.maximum(net, 0.0))
    return net / C


def kelly_last(w, p, k, b):
    """Stage-3 K-1 Kelly hedge on last remaining leg.
    n = NO contracts per $1 ticket payout. If leg wins: wealth w+1-k*n;
    if leg loses: wealth w+b*n. Returns n, V=log-wealth, V'=dV/dw.
    """
    w = np.asarray(w, float); p = np.asarray(p, float)
    k = np.asarray(k, float); b = np.asarray(b, float)
    eps = 1e-12
    ok = (p > 0) & (p < 1) & (k > 0) & (b > 0)
    num = (1.0 - p) * b * (w + 1.0) - p * k * w
    den = k * b
    n_calc = np.where(den > 0, num / np.where(den > 0, den, 1.0), 0.0)
    n_cap = np.where(k > 0, 0.99 * (w + 1.0) / np.where(k > 0, k, 1.0), 0.0)
    n = np.where(ok, np.clip(n_calc, 0.0, np.maximum(n_cap, 0.0)), 0.0)
    W_win = np.maximum(w + 1.0 - k * n, eps)
    W_lose = np.maximum(w + b * n, eps)
    V = p * np.log(W_win) + (1.0 - p) * np.log(W_lose)
    Vp = p / W_win + (1.0 - p) / W_lose
    return n, V, Vp


def solve_stage2(w, pB, kB, bB, pC, kC, bC, n_iter=36):
    """Bellman hedge on B with continuation value of C (decision-time quotes)."""
    w = np.asarray(w, float); pB = np.asarray(pB, float)
    kB = np.asarray(kB, float); bB = np.asarray(bB, float)
    pC = np.asarray(pC, float); kC = np.asarray(kC, float); bC = np.asarray(bC, float)
    eps = 1e-12

    def deriv(n):
        w_next = np.maximum(w - kB * n, 1e-9)
        _, _, V3p = kelly_last(w_next, pC, kC, bC)
        Wl = np.maximum(w + bB * n, 1e-9)
        return pB * (-kB) * V3p + (1.0 - pB) * bB / Wl

    n_hi = np.where(kB > 0, 0.99 * w / np.where(kB > 0, kB, 1.0), 0.0)
    d0 = deriv(np.zeros_like(w))
    dhi = deriv(n_hi)
    active = (d0 > 0.0) & (bB > 0.0) & (pB > 0.0) & (pB < 1.0) & (kB > 0.0)
    lo = np.zeros_like(w)
    hi = n_hi.copy()
    for _ in range(n_iter):
        if not np.any(active):
            break
        mid = 0.5 * (lo + hi)
        dm = deriv(mid)
        pos = active & (dm > 0.0)
        lo = np.where(pos, mid, lo)
        hi = np.where(active & (~pos), mid, hi)
    n = np.where(active, np.where(dhi >= 0.0, n_hi, 0.5 * (lo + hi)), 0.0)
    w_next = np.maximum(w - kB * n, eps)
    _, V3, V3p = kelly_last(w_next, pC, kC, bC)
    V2 = pB * V3 + (1.0 - pB) * np.log(np.maximum(w + bB * n, eps))
    V2p = pB * V3p + (1.0 - pB) / np.maximum(w + bB * n, eps)
    return n, V2, V2p


def solve_stage1(w0, pA, kA, bA, pB, kB, bB, pC, kC, bC, n_iter=30):
    """Stage-1 Bellman hedge on A with continuation (B then C) from t0 quotes."""
    w0 = np.asarray(w0, float); pA = np.asarray(pA, float)
    kA = np.asarray(kA, float); bA = np.asarray(bA, float)

    def deriv(n):
        w_next = np.maximum(w0 - kA * n, 1e-9)
        _, _, V2p = solve_stage2(w_next, pB, kB, bB, pC, kC, bC, n_iter=24)
        Wl = np.maximum(w0 + bA * n, 1e-9)
        return pA * (-kA) * V2p + (1.0 - pA) * bA / Wl

    n_hi = np.where(kA > 0, 0.99 * w0 / np.where(kA > 0, kA, 1.0), 0.0)
    d0 = deriv(np.zeros_like(w0))
    dhi = deriv(n_hi)
    active = (d0 > 0.0) & (bA > 0.0) & (pA > 0.0) & (pA < 1.0) & (kA > 0.0)
    lo = np.zeros_like(w0)
    hi = n_hi.copy()
    for _ in range(n_iter):
        if not np.any(active):
            break
        mid = 0.5 * (lo + hi)
        dm = deriv(mid)
        pos = active & (dm > 0.0)
        lo = np.where(pos, mid, lo)
        hi = np.where(active & (~pos), mid, hi)
    n = np.where(active, np.where(dhi >= 0.0, n_hi, 0.5 * (lo + hi)), 0.0)
    return n


def solve_sim3(w0, pA, pB, pC, kA, bA, kB, bB, kC, bC, max_iter=70, tol=1e-9):
    """Vectorized projected damped Newton for simultaneous 3-leg NO hedge.
    Exact 8-state E[log W] with exact taker fees; wealth strictly positive.
    Returns nA,nB,nC (contracts per $1 payout).
    """
    pA = np.asarray(pA, float); pB = np.asarray(pB, float); pC = np.asarray(pC, float)
    kA = np.asarray(kA, float); bA = np.asarray(bA, float)
    kB = np.asarray(kB, float); bB = np.asarray(bB, float)
    kC = np.asarray(kC, float); bC = np.asarray(bC, float)
    w0 = np.asarray(w0, float)
    N = len(w0)
    ones = np.ones(N); zeros = np.zeros(N)
    pa = np.column_stack([ones, ones, ones, ones, zeros, zeros, zeros, zeros])
    pb = np.column_stack([ones, ones, zeros, zeros, ones, ones, zeros, zeros])
    pc = np.column_stack([ones, zeros, ones, zeros, ones, zeros, ones, zeros])
    pi = np.column_stack([
        pA * pB * pC, pA * pB * (1 - pC), pA * (1 - pB) * pC, pA * (1 - pB) * (1 - pC),
        (1 - pA) * pB * pC, (1 - pA) * pB * (1 - pC), (1 - pA) * (1 - pB) * pC,
        (1 - pA) * (1 - pB) * (1 - pC)])
    cA = np.where(pa > 0.5, -kA[:, None], bA[:, None])
    cB = np.where(pb > 0.5, -kB[:, None], bB[:, None])
    cC = np.where(pc > 0.5, -kC[:, None], bC[:, None])
    base = np.tile(w0[:, None], (1, 8))
    base[:, 0] += 1.0
    nA = np.zeros(N); nB = np.zeros(N); nC = np.zeros(N)
    eps = 1e-12
    for it in range(max_iter):
        W = base + cA * nA[:, None] + cB * nB[:, None] + cC * nC[:, None]
        Wc = np.maximum(W, eps)
        F = (pi * np.log(Wc)).sum(axis=1)
        inv = pi / (Wc * Wc)
        gA = (pi * cA / Wc).sum(axis=1)
        gB = (pi * cB / Wc).sum(axis=1)
        gC = (pi * cC / Wc).sum(axis=1)
        HAA = (inv * cA * cA).sum(axis=1) + 1e-12
        HBB = (inv * cB * cB).sum(axis=1) + 1e-12
        HCC = (inv * cC * cC).sum(axis=1) + 1e-12
        HAB = (inv * cA * cB).sum(axis=1)
        HAC = (inv * cA * cC).sum(axis=1)
        HBC = (inv * cB * cC).sum(axis=1)
        freeA = (nA > 1e-12) | (gA > 0.0)
        freeB = (nB > 1e-12) | (gB > 0.0)
        freeC = (nC > 1e-12) | (gC > 0.0)
        dA = np.zeros(N); dB = np.zeros(N); dC = np.zeros(N)
        m3 = freeA & freeB & freeC
        if np.any(m3):
            H = np.zeros((int(m3.sum()), 3, 3))
            H[:, 0, 0] = HAA[m3]; H[:, 1, 1] = HBB[m3]; H[:, 2, 2] = HCC[m3]
            H[:, 0, 1] = H[:, 1, 0] = HAB[m3]
            H[:, 0, 2] = H[:, 2, 0] = HAC[m3]
            H[:, 1, 2] = H[:, 2, 1] = HBC[m3]
            det = np.linalg.det(H)
            bad = np.abs(det) < 1e-24
            if np.any(bad):
                H[bad] += np.eye(3)[None, :, :] * 1e-8
            gvec = np.column_stack([gA[m3], gB[m3], gC[m3]])
            sol = np.linalg.solve(H, gvec[..., None])[..., 0]
            dA[m3] = sol[:, 0]; dB[m3] = sol[:, 1]; dC[m3] = sol[:, 2]
        for (m2, ia, ib) in (((freeA & freeB & ~freeC), 0, 1),
                             ((freeA & freeC & ~freeB), 0, 2),
                             ((freeB & freeC & ~freeA), 1, 2)):
            if not np.any(m2):
                continue
            if ia == 0 and ib == 1:
                haa, hbb, hab = HAA[m2], HBB[m2], HAB[m2]
                ga, gb = gA[m2], gB[m2]
            elif ia == 0 and ib == 2:
                haa, hbb, hab = HAA[m2], HCC[m2], HAC[m2]
                ga, gb = gA[m2], gC[m2]
            else:
                haa, hbb, hab = HBB[m2], HCC[m2], HBC[m2]
                ga, gb = gB[m2], gC[m2]
            det = haa * hbb - hab * hab
            det = np.where(np.abs(det) < 1e-24, 1e-24, det)
            da = (hbb * ga - hab * gb) / det
            db = (haa * gb - hab * ga) / det
            if ia == 0 and ib == 1:
                dA[m2] = da; dB[m2] = db
            elif ia == 0 and ib == 2:
                dA[m2] = da; dC[m2] = db
            else:
                dB[m2] = da; dC[m2] = db
        for m1, gv, hv, which in ((freeA & ~freeB & ~freeC, gA, HAA, 0),
                                  (freeB & ~freeA & ~freeC, gB, HBB, 1),
                                  (freeC & ~freeA & ~freeB, gC, HCC, 2)):
            if not np.any(m1):
                continue
            d = gv[m1] / np.maximum(hv[m1], 1e-18)
            if which == 0:
                dA[m1] = d
            elif which == 1:
                dB[m1] = d
            else:
                dC[m1] = d
        step = np.maximum(np.maximum(np.abs(dA), np.abs(dB)), np.abs(dC))
        scale = np.where(step > 5.0, 5.0 / np.maximum(step, 1e-30), 1.0)
        dA *= scale; dB *= scale; dC *= scale
        alpha = np.ones(N); done = np.zeros(N, dtype=bool)
        xnA = nA.copy(); xnB = nB.copy(); xnC = nC.copy()
        for _bt in range(24):
            todo = ~done
            if not np.any(todo):
                break
            cA_ = np.maximum(0.0, nA[todo] + alpha[todo] * dA[todo])
            cB_ = np.maximum(0.0, nB[todo] + alpha[todo] * dB[todo])
            cC_ = np.maximum(0.0, nC[todo] + alpha[todo] * dC[todo])
            Wn = base[todo] + cA[todo] * cA_[:, None] + cB[todo] * cB_[:, None] + cC[todo] * cC_[:, None]
            feas = (Wn > eps).all(axis=1)
            Fn = (pi[todo] * np.log(np.maximum(Wn, eps))).sum(axis=1)
            acc = feas & (Fn >= F[todo] - 1e-12)
            idx = np.where(todo)[0]
            ai = idx[acc]
            xnA[ai] = cA_[acc]; xnB[ai] = cB_[acc]; xnC[ai] = cC_[acc]
            done[ai] = True
            alpha[idx[~acc]] *= 0.5
        move = np.maximum(np.maximum(np.abs(xnA - nA), np.abs(xnB - nB)), np.abs(xnC - nC))
        nA, nB, nC = xnA, xnB, xnC
        if np.max(move) < tol:
            break
    return nA, nB, nC


def solve_sim2(w0, pB, pC, kB, bB, kC, bC, max_iter=60, tol=1e-9):
    """Vectorized projected damped Newton for simultaneous 2-leg NO hedge.
    Exact 4-state E[log W]; returns nB,nC contracts per $1 payout.
    """
    pB = np.asarray(pB, float); pC = np.asarray(pC, float)
    kB = np.asarray(kB, float); bB = np.asarray(bB, float)
    kC = np.asarray(kC, float); bC = np.asarray(bC, float)
    w0 = np.asarray(w0, float)
    N = len(w0)
    ones = np.ones(N); zeros = np.zeros(N)
    pb = np.column_stack([ones, ones, zeros, zeros])
    pc = np.column_stack([ones, zeros, ones, zeros])
    pi = np.column_stack([pB * pC, pB * (1 - pC), (1 - pB) * pC, (1 - pB) * (1 - pC)])
    cB = np.where(pb > 0.5, -kB[:, None], bB[:, None])
    cC = np.where(pc > 0.5, -kC[:, None], bC[:, None])
    base = np.tile(w0[:, None], (1, 4))
    base[:, 0] += 1.0
    nB = np.zeros(N); nC = np.zeros(N)
    eps = 1e-12
    for it in range(max_iter):
        W = base + cB * nB[:, None] + cC * nC[:, None]
        Wc = np.maximum(W, eps)
        F = (pi * np.log(Wc)).sum(axis=1)
        inv = pi / (Wc * Wc)
        gB = (pi * cB / Wc).sum(axis=1)
        gC = (pi * cC / Wc).sum(axis=1)
        HBB = (inv * cB * cB).sum(axis=1) + 1e-12
        HCC = (inv * cC * cC).sum(axis=1) + 1e-12
        HBC = (inv * cB * cC).sum(axis=1)
        freeB = (nB > 1e-12) | (gB > 0.0)
        freeC = (nC > 1e-12) | (gC > 0.0)
        dB = np.zeros(N); dC = np.zeros(N)
        m2 = freeB & freeC
        if np.any(m2):
            det = HBB[m2] * HCC[m2] - HBC[m2] * HBC[m2]
            det = np.where(np.abs(det) < 1e-24, 1e-24, det)
            dB[m2] = (HCC[m2] * gB[m2] - HBC[m2] * gC[m2]) / det
            dC[m2] = (HBB[m2] * gC[m2] - HBC[m2] * gB[m2]) / det
        m1b = freeB & ~freeC
        if np.any(m1b):
            dB[m1b] = gB[m1b] / HBB[m1b]
        m1c = freeC & ~freeB
        if np.any(m1c):
            dC[m1c] = gC[m1c] / HCC[m1c]
        step = np.maximum(np.abs(dB), np.abs(dC))
        scale = np.where(step > 5.0, 5.0 / np.maximum(step, 1e-30), 1.0)
        dB *= scale; dC *= scale
        alpha = np.ones(N); done = np.zeros(N, dtype=bool)
        xnB = nB.copy(); xnC = nC.copy()
        for _bt in range(24):
            todo = ~done
            if not np.any(todo):
                break
            cB_ = np.maximum(0.0, nB[todo] + alpha[todo] * dB[todo])
            cC_ = np.maximum(0.0, nC[todo] + alpha[todo] * dC[todo])
            Wn = base[todo] + cB[todo] * cB_[:, None] + cC[todo] * cC_[:, None]
            feas = (Wn > eps).all(axis=1)
            Fn = (pi[todo] * np.log(np.maximum(Wn, eps))).sum(axis=1)
            acc = feas & (Fn >= F[todo] - 1e-12)
            idx = np.where(todo)[0]
            ai = idx[acc]
            xnB[ai] = cB_[acc]; xnC[ai] = cC_[acc]
            done[ai] = True
            alpha[idx[~acc]] *= 0.5
        move = np.maximum(np.abs(xnB - nB), np.abs(xnC - nC))
        nB, nC = xnB, xnC
        if np.max(move) < tol:
            break
    return nB, nC


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float); n = len(p)
    order = np.argsort(p)
    bh = np.empty(n); q = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        q = min(q, p[i] * n / rank)
        bh[i] = min(1.0, q)
    holm = np.empty(n); run = 0.0
    for rank in range(n):
        i = order[rank]
        run = max(run, (n - rank) * p[i])
        holm[i] = min(1.0, run)
    return bh, holm


def count_matrix(draws, C, B=B_BOOT):
    M = np.zeros((B, C), dtype=np.float64)
    np.add.at(M, (np.repeat(np.arange(B), C), draws.ravel()), 1.0)
    return M


def build_boot(sd_arr, game_arr):
    dates_sorted = sorted(set(sd_arr.tolist()))
    sd_code = np.searchsorted(np.array(dates_sorted), sd_arr).astype(np.int32)
    games_sorted = sorted(set(game_arr.tolist()))
    g_code = np.searchsorted(np.array(games_sorted), game_arr).astype(np.int32)
    D, G = len(dates_sorted), len(games_sorted)
    rng = np.random.default_rng(SEED + 1)
    game_draws = rng.integers(0, G, size=(B_BOOT, G), dtype=np.int32)
    date_draws = rng.integers(0, D, size=(B_BOOT, D), dtype=np.int32)
    n_blocks = math.ceil(D / 5)
    starts = rng.integers(0, D, size=(B_BOOT, n_blocks), dtype=np.int32)
    offs = np.arange(5, dtype=np.int32)[None, :]
    blk = (starts[:, :, None] + offs[None, :, :]) % D
    block_draws = blk.reshape(B_BOOT, -1)[:, :D].astype(np.int32)
    D_game = count_matrix(game_draws, G)
    D_date = count_matrix(date_draws, D)
    D_block = count_matrix(block_draws, D)
    return {
        "dates_sorted": dates_sorted, "games_sorted": games_sorted,
        "sd_code": sd_code, "g_code": g_code, "D": D, "G": G,
        "D_game": D_game, "D_date": D_date, "D_block": D_block,
        "D_game_f32": D_game.astype(np.float32), "D_date_f32": D_date.astype(np.float32),
        "D_block_f32": D_block.astype(np.float32),
    }


def boot_tail_dist(dd, codes, Dmat_f32, cc_f32, q=0.05, B=B_BOOT):
    """Cluster-bootstrap distribution of worst-5% tail mean of dd."""
    N = len(dd)
    order = np.argsort(dd)
    y = dd[order].astype(np.float32)
    c = codes[order]
    cutoff_all = q * (Dmat_f32 @ cc_f32)
    res = np.full(B, np.nan, dtype=np.float64)
    remaining = cutoff_all > 0
    for frac in (0.10, 0.25, 0.50, 1.00):
        if not np.any(remaining):
            break
        m = min(N, int(np.ceil(frac * N)))
        for st in range(0, B, 200):
            en = min(B, st + 200)
            sel = np.arange(st, en)[remaining[st:en]]
            if len(sel) == 0:
                continue
            Dc = Dmat_f32[sel]
            W = Dc[:, c[:m]]
            cs = np.cumsum(W, axis=1)
            ok = cs[:, -1] >= cutoff_all[sel]
            if not np.any(ok):
                continue
            rows = np.where(ok)[0]
            cut = cutoff_all[sel][rows]
            Wr = W[rows]; csr = cs[rows]
            csy = np.cumsum(y[:m][None, :] * Wr, axis=1)
            idx = np.argmax(csr >= cut[:, None], axis=1)
            a = np.arange(len(rows))
            prev_y = np.where(idx > 0, csy[a, idx - 1], 0.0)
            prev_c = np.where(idx > 0, csr[a, idx - 1], 0.0)
            tail_sum = prev_y + y[idx] * (cut - prev_c)
            vals = tail_sum / np.maximum(cut, 1e-30)
            ch = sel[rows]
            res[ch] = vals.astype(np.float64)
            remaining[ch] = False
    return res


# ---------------------------------------------------------------------------
# Coverage audit
# ---------------------------------------------------------------------------
def coverage_stats():
    t0 = time.time()
    files = sorted(glob.glob(QUOTE_GLOB))
    con = duckdb.connect()
    cov = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) games,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) nd
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
    """).fetchone()
    res_map = {}
    res_dates = set(); n_res = 0
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[str(o["ticker"])] = {"result": o["result"], "settled": o.get("settled")}
            d = utc_to_et_date(o.get("settled") or o.get("fetched_at"))
            if d:
                res_dates.add(d)
    meta = con.execute(f"""
        SELECT DISTINCT ticker
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE side='yes'
          AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= DATE '2026-12-01'
          AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'
    """).df()
    valid_set = set(meta.ticker.astype(str)) & set(res_map.keys())
    q2 = con.execute(f"""
        SELECT count(DISTINCT ticker || '|' || side) ticker_sides, count(DISTINCT ticker) tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) nd,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= DATE '2026-12-01'
          AND ticker IN (SELECT unnest(?))
    """, [sorted(valid_set)]).fetchone()
    con.close()
    gate = bool(cov[5] >= 15 and int(q2[1]) >= 23000 and q2[2] >= 15)
    out = {
        "quote_files": len(files),
        "quote_rows": int(cov[0]),
        "quote_unique_legs": int(cov[1]),
        "quote_unique_games": int(cov[2]),
        "quote_et_dates": int(cov[5]),
        "date_min": str(cov[3]),
        "date_max": str(cov[4]),
        "results_rows": int(n_res),
        "results_settled_et_dates": len(res_dates),
        "results_date_min": min(res_dates) if res_dates else None,
        "results_date_max": max(res_dates) if res_dates else None,
        "dec_valid_settled_ticker_sides": int(q2[0]),
        "dec_valid_tickers": int(q2[1]),
        "dec_et_dates": int(q2[2]),
        "dec_date_min": str(q2[3]),
        "dec_date_max": str(q2[4]),
        "full_f3_coverage_gate": gate,
        "translated_main_fair_used": TRANSLATED_MAIN_FAIR_USED,
        "et_conversion": "game_start_utc -> America/New_York; no raw UTC [:10] slicing",
        "excluded": "Nov 28-29, Out/DNP, void/scalar legs; no synthetic/translated_main_fair rows",
    }
    log(f"coverage: quotes={cov[0]:,} legs={cov[1]:,} dates={cov[3]}..{cov[4]} ({cov[5]}d) gate={gate} t={time.time()-t0:.1f}s")
    return out, res_map


# ---------------------------------------------------------------------------
# K-3 panel construction
# ---------------------------------------------------------------------------
def _quote_at_factory(cols, snap_ns, idx_map):
    def quote_at(t, t_ns):
        if t not in idx_map:
            return None
        a, b = idx_map[t]
        pos = int(np.searchsorted(snap_ns[a:b], t_ns, side="right")) - 1
        if pos < 0:
            return None
        j = a + pos
        age_min = (t_ns - int(snap_ns[j])) / 60e9
        if age_min > 180.0:
            return None
        if float(cols["minutes_to_tip"][j]) <= 0:
            return None
        sp = float(cols["yes_ask"][j] - cols["yes_bid"][j])
        if sp > SPREAD_MAX + 1e-9:
            return None
        p_fair = float(cols["p_fair"][j])
        q_no = float(cols["no_ask"][j])
        if not (0.01 < p_fair < 0.99) or not (0.0 < q_no < 1.0):
            return None
        inj = str(cols["injury_status"][j]).upper() if "injury_status" in cols else ""
        if inj in ("OUT", "DNP"):
            return None
        mp = cols["model_p"][j]
        return {
            "p_fair": p_fair, "no_ask": q_no, "yes_bid": float(cols["yes_bid"][j]),
            "yes_ask": float(cols["yes_ask"][j]), "no_bid": float(cols["no_bid"][j]),
            "spread": sp, "minutes_to_tip": float(cols["minutes_to_tip"][j]),
            "age_min": age_min, "snap_ns": int(snap_ns[j]),
            "model_p": float(mp) if not np.isnan(mp) else np.nan,
        }
    return quote_at


def build_k3_panel(res_map, force_rebuild=False):
    t0 = time.time()
    if PANEL_PATH.exists() and not force_rebuild:
        df = pd.read_parquet(PANEL_PATH)
        log(f"loaded cached K-3 panel {PANEL_PATH} shape={df.shape}")
        return df
    log("loading Dec-2026 read-only F3 quotes via DuckDB ...")
    con = duckdb.connect()
    q = con.execute(f"""
        SELECT ticker, series, sport, game_key, game_id,
               snapshot_ts_utc, game_start_utc, minutes_to_tip, ask_valid,
               yes_bid, yes_ask, no_bid, no_ask, injury_status, model_p
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE side='yes'
          AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND no_bid IS NOT NULL AND no_ask IS NOT NULL
          AND yes_bid > 0 AND yes_ask > yes_bid AND yes_ask < 1
          AND no_bid > 0 AND no_ask > no_bid AND no_ask < 1
          AND ask_valid AND minutes_to_tip > 0
          AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= DATE '2026-12-01'
          AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'
    """).df()
    con.close()
    q["snap"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, format="mixed")
    q["gs"] = pd.to_datetime(q["game_start_utc"], utc=True, format="mixed")
    q["sd"] = q["gs"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    q = q[q["sd"].str.startswith("2026-12") & ~q["sd"].isin(NOV_EXCL)].copy()
    q = q[q.ticker.isin(res_map)].copy()
    q = q[~q["injury_status"].fillna("").astype(str).str.upper().isin(["OUT", "DNP"])].copy()
    q["p_fair"] = 0.5 * (q["yes_ask"] + (1.0 - q["no_ask"]))
    q["spread"] = q["yes_ask"] - q["yes_bid"]
    q["result"] = q.ticker.map(lambda t: res_map[t]["result"])
    q["settled"] = pd.to_datetime(q.ticker.map(lambda t: res_map[t]["settled"]), utc=True, format="mixed")
    q = q[(q.p_fair > 0.01) & (q.p_fair < 0.99) & (q.snap < q.settled) & (q.spread <= SPREAD_MAX + 1e-9)].copy()
    q = q.sort_values(["ticker", "snap"]).reset_index(drop=True)
    log(f"quote rows={len(q):,} tickers={q.ticker.nunique():,} dates={q.sd.nunique()} t={time.time()-t0:.1f}s")

    qgrp = q.groupby("ticker", sort=False).indices
    snap_ns = q["snap"].dt.as_unit("ns").astype("int64").to_numpy()
    need_cols = ["yes_bid", "yes_ask", "no_bid", "no_ask", "p_fair", "spread", "minutes_to_tip", "model_p"]
    cols = {c: q[c].to_numpy(float) for c in need_cols}
    cols["injury_status"] = q["injury_status"].fillna("").astype(str).to_numpy()
    idx_map = {t: (int(v[0]), int(v[-1]) + 1) for t, v in qgrp.items()}
    quote_at = _quote_at_factory(cols, snap_ns, idx_map)

    g = q.groupby("ticker", sort=False).agg(
        series=("series", "first"), sport=("sport", "first"),
        game_key=("game_key", "first"), game_id=("game_id", "first"),
        gs=("gs", "first"), sd=("sd", "first"), result=("result", "first"),
        settled=("settled", "first")).reset_index()
    g["gs_ns"] = g["gs"].dt.as_unit("ns").astype("int64")
    g["set_ns"] = g["settled"].dt.as_unit("ns").astype("int64")
    g["y"] = (g["result"] == "yes").astype(int)
    gmap = g.set_index("ticker")
    wg = g[g.result == "yes"].sort_values(["game_key", "set_ns"]).groupby("game_key", as_index=False).tail(1).copy()
    wg = wg.sort_values("set_ns", ascending=False).reset_index(drop=True)
    w_tickers = wg.ticker.to_numpy()
    w_games = wg.game_key.to_numpy()
    w_gs_ns = wg.gs_ns.to_numpy()
    w_set_ns = wg.set_ns.to_numpy()

    rng = np.random.default_rng(7101)
    records = []
    dbg = Counter()
    for sd in sorted(g.sd.unique()):
        day = g[g.sd == sd].copy().reset_index(drop=True)
        if len(day) == 0:
            continue
        day_games = day.game_key.to_numpy()
        day_gs = day.gs_ns.to_numpy()
        day_set = day.set_ns.to_numpy()
        tick_list = day.ticker.to_numpy()
        gs_med = float(np.quantile(day_gs, 0.6))
        late_list = day.ticker.to_numpy()[day_gs >= gs_med]
        n_late = min(int(C_SAMPLE_PER_DATE * 0.75), len(late_list))
        n_any = min(int(C_SAMPLE_PER_DATE * 0.25), len(tick_list))
        sample_parts = []
        if n_late > 0:
            sample_parts.append(rng.choice(late_list, size=n_late, replace=False))
        if n_any > 0:
            sample_parts.append(rng.choice(tick_list, size=n_any, replace=False))
        B_sample = np.unique(np.concatenate(sample_parts)) if sample_parts else np.array([], dtype=object)
        n_before = len(records)
        for C in B_sample:
            rC = gmap.loc[C]
            gsC = int(rC.gs_ns); setC = int(rC.set_ns); gameC = rC.game_key
            mb = (day_gs <= gsC) & (day_games != gameC)
            idxB = np.where(mb)[0]
            if len(idxB) == 0:
                continue
            poolsB = [
                idxB[day_gs[idxB] <= gsC - int(pd.Timedelta(minutes=165).value)],
                idxB[(day_gs[idxB] > gsC - int(pd.Timedelta(minutes=90).value)) & (day_gs[idxB] <= gsC)],
            ]
            B_picks = []
            for pool, npick in zip(poolsB, [4, 1]):
                if len(pool) == 0:
                    continue
                games_pool = list(pd.unique(day_games[pool]))
                take = rng.choice(games_pool, size=min(npick, len(games_pool)), replace=False)
                for gk in take:
                    inds = pool[day_games[pool] == gk]
                    B_picks.append(int(inds[int(rng.integers(0, len(inds)))]))
            for ib in B_picks:
                B = day.ticker.iloc[ib]
                rB = gmap.loc[B]
                gsB = int(rB.gs_ns); setB = int(rB.set_ns); gameB = rB.game_key
                ma = (day_gs <= gsB) & (day_games != gameC) & (day_games != gameB)
                idxA = np.where(ma)[0]
                if len(idxA) == 0:
                    continue
                poolsA = [
                    idxA[day_gs[idxA] <= gsB - int(pd.Timedelta(minutes=165).value)],
                    idxA[(day_gs[idxA] > gsB - int(pd.Timedelta(minutes=90).value)) & (day_gs[idxA] <= gsB)],
                ]
                A_picks = []
                for pool, npick in zip(poolsA, [4, 1]):
                    if len(pool) == 0:
                        continue
                    games_pool = list(pd.unique(day_games[pool]))
                    take = rng.choice(games_pool, size=min(npick, len(games_pool)), replace=False)
                    for gk in take:
                        inds = pool[day_games[pool] == gk]
                        A_picks.append(int(inds[int(rng.integers(0, len(inds)))]))
                for ia in A_picks:
                    A = day.ticker.iloc[ia]
                    rA = gmap.loc[A]
                    gsA = int(rA.gs_ns); setA = int(rA.set_ns); gameA = rA.game_key
                    dbg["triples"] += 1
                    T_anchor = gsA - int(pd.Timedelta(minutes=120).value)
                    ms = ((w_games != gameA) & (w_games != gameB) & (w_games != gameC) &
                          (w_set_ns < T_anchor))
                    idxs = np.where(ms)[0]
                    if len(idxs) == 0:
                        continue
                    dbg["after_early"] += 1
                    for K in KS:
                        need = K - 3
                        if len(idxs) < need:
                            continue
                        n_var = min(MAX_VARIANTS, len(idxs) - need + 1)
                        for ci in range(n_var):
                            chosen_i = idxs[ci:ci + need]
                            T_dec = int(T_anchor)
                            if T_dec >= gsA or T_dec >= setA or T_dec >= setB or T_dec >= setC or T_dec >= gsC:
                                continue
                            qa = quote_at(A, T_dec); qb = quote_at(B, T_dec); qc = quote_at(C, T_dec)
                            if qa is None or qb is None or qc is None:
                                dbg["fail_q0"] += 1
                                continue
                            dbg["after_q0"] += 1
                            seq1 = setA < gsB
                            seq2 = setB < gsC
                            if seq1 and seq2:
                                structure = "WS3"
                            elif seq1 and (not seq2):
                                structure = "WS21_A_then_BC"
                            elif (not seq1) and seq2:
                                structure = "WS21_AB_then_C" if setA < gsC else "SIM"
                            else:
                                structure = "SIM"
                            dbg["str_" + structure] += 1
                            qb1 = qc1 = qc2 = None
                            if structure == "WS3":
                                qb1 = quote_at(B, setA); qc1 = quote_at(C, setA)
                                qc2 = quote_at(C, setB)
                                if qb1 is None or qc1 is None or qc2 is None:
                                    dbg["ws3_fail_q"] += 1
                                    continue
                            elif structure == "WS21_A_then_BC":
                                qb1 = quote_at(B, setA); qc1 = quote_at(C, setA)
                                if qb1 is None or qc1 is None:
                                    continue
                            elif structure == "WS21_AB_then_C":
                                t2 = max(setA, setB)
                                if t2 >= gsC:
                                    structure = "SIM"
                                else:
                                    qc2 = quote_at(C, t2)
                                    if qc2 is None:
                                        structure = "SIM"
                            rec = {
                                "sd": sd, "K": int(K), "structure": structure,
                                "game_A": gameA, "game_B": gameB, "game_C": gameC,
                                "ticker_A": A, "ticker_B": B, "ticker_C": C,
                                "series_A": rA.series, "series_B": rB.series, "series_C": rC.series,
                                "sport_A": rA.sport, "sport_B": rB.sport, "sport_C": rC.sport,
                                "y_A": int(rA.y), "y_B": int(rB.y), "y_C": int(rC.y),
                                "gs_A_ns": gsA, "gs_B_ns": gsB, "gs_C_ns": gsC,
                                "set_A_ns": setA, "set_B_ns": setB, "set_C_ns": setC,
                                "T_dec_ns": T_dec, "n_early": int(need),
                                "p_A": qa["p_fair"], "q_A": qa["no_ask"], "sp_A": qa["spread"],
                                "model_A": qa["model_p"], "age_A": qa["age_min"],
                                "p_B": qb["p_fair"], "q_B": qb["no_ask"], "sp_B": qb["spread"],
                                "model_B": qb["model_p"], "age_B": qb["age_min"],
                                "p_C": qc["p_fair"], "q_C": qc["no_ask"], "sp_C": qc["spread"],
                                "model_C": qc["model_p"], "age_C": qc["age_min"],
                                "p_B1": qb1["p_fair"] if qb1 else np.nan,
                                "q_B1": qb1["no_ask"] if qb1 else np.nan,
                                "sp_B1": qb1["spread"] if qb1 else np.nan,
                                "p_C1": qc1["p_fair"] if qc1 else np.nan,
                                "q_C1": qc1["no_ask"] if qc1 else np.nan,
                                "sp_C1": qc1["spread"] if qc1 else np.nan,
                                "p_C2": qc2["p_fair"] if qc2 else np.nan,
                                "q_C2": qc2["no_ask"] if qc2 else np.nan,
                                "sp_C2": qc2["spread"] if qc2 else np.nan,
                            }
                            records.append(rec)
        # --- targeted WS3 top-up: direct game-triple sampling ---
        day_g = g[g.sd == sd]
        if day_g.game_key.nunique() >= 3:
            wsg = day_g.groupby("game_key").agg(gs=("gs_ns", "first"), set_med=("set_ns", "median")).reset_index()
            tickers_by_game = {gk: grp.ticker.to_numpy() for gk, grp in day_g.groupby("game_key")}
            gs_arr = wsg.gs.to_numpy(); set_arr = wsg.set_med.to_numpy(); games_arr = wsg.game_key.to_numpy()
            seen_triples = set()
            attempts = 0
            target = 280
            while len(seen_triples) < target and attempts < 8000:
                attempts += 1
                ic = int(rng.integers(0, len(games_arr)))
                gsC_ = int(gs_arr[ic]); gameC_ = games_arr[ic]
                cb = np.where((gs_arr <= gsC_) & (games_arr != gameC_) & (set_arr < gsC_))[0]
                if len(cb) == 0:
                    continue
                ib = int(cb[int(rng.integers(0, len(cb)))])
                gsB_ = int(gs_arr[ib]); gameB_ = games_arr[ib]
                ca = np.where((gs_arr <= gsB_) & (games_arr != gameC_) & (games_arr != gameB_) & (set_arr < gsB_))[0]
                if len(ca) == 0:
                    continue
                ia = int(ca[int(rng.integers(0, len(ca)))])
                gameA_ = games_arr[ia]
                key = (str(gameA_), str(gameB_), str(gameC_))
                if key in seen_triples:
                    continue
                seen_triples.add(key)
                ta = tickers_by_game[gameA_]; tb = tickers_by_game[gameB_]; tc = tickers_by_game[gameC_]
                A = str(ta[int(rng.integers(0, len(ta)))])
                B = str(tb[int(rng.integers(0, len(tb)))])
                C = str(tc[int(rng.integers(0, len(tc)))])
                rA = gmap.loc[A]; rB = gmap.loc[B]; rC = gmap.loc[C]
                gsA = int(rA.gs_ns); setA = int(rA.set_ns); gameA = rA.game_key
                gsB = int(rB.gs_ns); setB = int(rB.set_ns); gameB = rB.game_key
                gsC = int(rC.gs_ns); setC = int(rC.set_ns); gameC = rC.game_key
                if not (setA < gsB and setB < gsC):
                    continue
                T_anchor = gsA - int(pd.Timedelta(minutes=120).value)
                ms = ((w_games != gameA) & (w_games != gameB) & (w_games != gameC) &
                      (w_set_ns < T_anchor))
                idxs = np.where(ms)[0]
                if len(idxs) == 0:
                    continue
                for K in KS:
                    need = K - 3
                    if len(idxs) < need:
                        continue
                    chosen_i = idxs[0:need]
                    T_dec = int(T_anchor)
                    if T_dec >= gsA or T_dec >= setA or T_dec >= setB or T_dec >= setC:
                        continue
                    qa = quote_at(A, T_dec); qb = quote_at(B, T_dec); qc = quote_at(C, T_dec)
                    if qa is None or qb is None or qc is None:
                        continue
                    qb1 = quote_at(B, setA); qc1 = quote_at(C, setA); qc2 = quote_at(C, setB)
                    if qb1 is None or qc1 is None or qc2 is None:
                        continue
                    dbg["ws3_target_rows"] += 1
                    rec = {
                        "sd": sd, "K": int(K), "structure": "WS3",
                        "game_A": gameA, "game_B": gameB, "game_C": gameC,
                        "ticker_A": A, "ticker_B": B, "ticker_C": C,
                        "series_A": rA.series, "series_B": rB.series, "series_C": rC.series,
                        "sport_A": rA.sport, "sport_B": rB.sport, "sport_C": rC.sport,
                        "y_A": int(rA.y), "y_B": int(rB.y), "y_C": int(rC.y),
                        "gs_A_ns": gsA, "gs_B_ns": gsB, "gs_C_ns": gsC,
                        "set_A_ns": setA, "set_B_ns": setB, "set_C_ns": setC,
                        "T_dec_ns": T_dec, "n_early": int(need),
                        "p_A": qa["p_fair"], "q_A": qa["no_ask"], "sp_A": qa["spread"],
                        "model_A": qa["model_p"], "age_A": qa["age_min"],
                        "p_B": qb["p_fair"], "q_B": qb["no_ask"], "sp_B": qb["spread"],
                        "model_B": qb["model_p"], "age_B": qb["age_min"],
                        "p_C": qc["p_fair"], "q_C": qc["no_ask"], "sp_C": qc["spread"],
                        "model_C": qc["model_p"], "age_C": qc["age_min"],
                        "p_B1": qb1["p_fair"], "q_B1": qb1["no_ask"], "sp_B1": qb1["spread"],
                        "p_C1": qc1["p_fair"], "q_C1": qc1["no_ask"], "sp_C1": qc1["spread"],
                        "p_C2": qc2["p_fair"], "q_C2": qc2["no_ask"], "sp_C2": qc2["spread"],
                    }
                    records.append(rec)
        log(f"{sd}: +{len(records)-n_before} rows (total {len(records)}) t={time.time()-t0:.1f}s")
    log(f"debug counters: {dict(dbg)}")
    df = pd.DataFrame.from_records(records)
    if len(df):
        df["spread_mean"] = (df["sp_A"] + df["sp_B"] + df["sp_C"]) / 3.0
        df["spread_band"] = np.where(df["spread_mean"] <= 0.0201, "le2c",
                            np.where(df["spread_mean"] <= 0.0501, "3to5c", "gt5c"))
        df["wave_gap_min"] = np.minimum(df["gs_B_ns"] - df["gs_A_ns"], df["gs_C_ns"] - df["gs_B_ns"]) / 60e9
        df["friction_A"] = (df["q_A"] + fee_no_vec(df["q_A"])) - (1.0 - df["p_A"])
        df["friction_B"] = (df["q_B"] + fee_no_vec(df["q_B"])) - (1.0 - df["p_B"])
        df["friction_C"] = (df["q_C"] + fee_no_vec(df["q_C"])) - (1.0 - df["p_C"])
        df["hedge_friction"] = (df["friction_A"] + df["friction_B"] + df["friction_C"]) / 3.0
        df["model_disagreement"] = np.nanmean(np.column_stack([
            np.abs(df["model_A"].to_numpy() - df["p_A"].to_numpy()),
            np.abs(df["model_B"].to_numpy() - df["p_B"].to_numpy()),
            np.abs(df["model_C"].to_numpy() - df["p_C"].to_numpy())]), axis=1)
        os.makedirs(WORK, exist_ok=True)
        df.to_parquet(PANEL_PATH, index=False)
    log(f"panel rows={len(df)} unique dates={df.sd.nunique() if len(df) else 0} t={time.time()-t0:.1f}s")
    return df


def evaluate_panel(df, r_grid=R_GRID, box_map=None, mu_theta=False):
    N = len(df)
    yA = df.y_A.to_numpy(float); yB = df.y_B.to_numpy(float); yC = df.y_C.to_numpy(float)
    sd_arr = df.sd.astype(str).to_numpy()
    game_arr = df.game_C.astype(str).to_numpy()
    boot = build_boot(sd_arr, game_arr)
    log(f"bootstrap clusters: game_C={boot['G']}, ET dates={boot['D']}, B={B_BOOT}")
    structure_arr = df.structure.astype(str).to_numpy()
    band_arr = df.spread_band.astype(str).to_numpy()
    cells = []; formal_tests = []; cell_lookup = {}
    h_map = {h1_name(h): h for h in H_GRID}
    min_wealth = {}
    creative_results = {}
    cv_eval = None

    def add_contrast_specs(structure):
        if structure == "WS3":
            return [
                ("H3_DP_MINUS_H0", "H3_DP", "H0_HOLD", "H3_VS_BASELINE"),
                ("H3_DP_MINUS_K1", "H3_DP", "H_K1_ONLY", "H3_VS_BASELINE"),
                ("H3_DP_MINUS_K2_AFTER_A", "H3_DP", "H_K2_AFTER_A", "H3_VS_K2"),
                ("H3_DP_MINUS_H3_SIM", "H3_DP", "H3_SIM", "H3_VS_SIM"),
                ("H3_DP_MINUS_H1_006", "H3_DP", h1_name(0.06), "H3_VS_H1"),
                ("H3_DP_MINUS_H1_015", "H3_DP", h1_name(0.15), "H3_VS_H1"),
                ("H1_006_MINUS_H0", h1_name(0.06), "H0_HOLD", "H1_VS_H0"),
            ]
        if structure == "WS21_A_then_BC":
            return [
                ("H21_AFTER_A_SIM_MINUS_H0", "H21_AFTER_A_SIM", "H0_HOLD", "H21_VS_H0"),
                ("H21_AFTER_A_SIM_MINUS_H3_SIM", "H21_AFTER_A_SIM", "H3_SIM", "H21_VS_SIM"),
                ("H21_AFTER_A_SIM_MINUS_H1_006", "H21_AFTER_A_SIM", h1_name(0.06), "H21_VS_H1"),
                ("H3_SIM_MINUS_H0", "H3_SIM", "H0_HOLD", "SIM_VS_H0"),
            ]
        if structure == "WS21_AB_then_C":
            return [
                ("H_K1_ONLY_MINUS_H0", "H_K1_ONLY", "H0_HOLD", "K1_VS_H0"),
                ("H_K1_ONLY_MINUS_H3_SIM", "H_K1_ONLY", "H3_SIM", "K1_VS_SIM"),
                ("H_K1_ONLY_MINUS_H1_006", "H_K1_ONLY", h1_name(0.06), "K1_VS_H1"),
                ("H3_SIM_MINUS_H0", "H3_SIM", "H0_HOLD", "SIM_VS_H0"),
            ]
        return [
            ("H3_SIM_MINUS_H0", "H3_SIM", "H0_HOLD", "SIM_VS_H0"),
            ("H3_SIM_MINUS_H1_006", "H3_SIM", h1_name(0.06), "SIM_VS_H1"),
        ]

    def add_creative_at_r5(nets, r):
        nonlocal cv_eval
        i3 = np.where(structure_arr == "WS3")[0]
        if len(i3) == 0 or (not np.all(np.isfinite(nets["H3_DP"][i3]))):
            return {}
        sd3 = sd_arr[i3]
        dates = sorted(set(sd3.tolist()))
        var_arrays = {
            "CV1_wave_gap_high": ("wave_gap_min", df.wave_gap_min.to_numpy(float)[i3], "high"),
            "CV2_hedge_friction_low": ("hedge_friction", df.hedge_friction.to_numpy(float)[i3], "low"),
            "CV3_box_prior14d_total_high": ("box_prior14d_total",
                np.array([float(box_map.get(str(s), np.nan)) if box_map else np.nan for s in sd3]), "high"),
        }
        res = {}
        dp3 = nets["H3_DP"][i3]; k13 = nets["H_K1_ONLY"][i3]; h03 = nets["H0_HOLD"][i3]
        for cv_name, (var_name, vv, direction) in var_arrays.items():
            selected_parts = []; per_date = {}
            for j, sdd in enumerate(dates):
                if j < 3:
                    continue
                prior = sd3 < sdd
                pv = vv[prior & np.isfinite(vv)]
                if len(pv) == 0:
                    continue
                thr = float(np.median(pv))
                cur = (sd3 == sdd) & np.isfinite(vv)
                sel = cur & ((vv >= thr) if direction == "high" else (vv <= thr))
                if sel.sum() > 0:
                    selected_parts.append(np.where(sel)[0])
                    per_date[sdd] = int(sel.sum())
            if not selected_parts:
                res[cv_name] = {"variable": var_name, "direction": direction, "n": 0, "n_dates": 0,
                                "note": "no chronologically eligible rows (need >=3 prior ET dates)"}
                continue
            sel_rel = np.concatenate(selected_parts)
            sel_global = i3[sel_rel]
            sub = _make_sub(boot, sel_global)
            diff_dp_k1_dlog = np.log1p(r * dp3[sel_rel]) - np.log1p(r * k13[sel_rel])
            diff_dp_k1_net = dp3[sel_rel] - k13[sel_rel]
            diff_dp_h0_dlog = np.log1p(r * dp3[sel_rel]) - np.log1p(r * h03[sel_rel])
            diff_dp_h0_net = dp3[sel_rel] - h03[sel_rel]
            point, gm, dm, bm = _boot_multi(sub, [diff_dp_k1_dlog, diff_dp_k1_net, diff_dp_h0_dlog, diff_dp_h0_net], boot)
            ds_dates = sorted(set(sd_arr[sel_global].tolist()))
            rec = {
                "variable": var_name, "direction": direction,
                "n": int(len(sel_global)), "n_dates": int(len(ds_dates)),
                "date_min": ds_dates[0], "date_max": ds_dates[-1],
                "selected_share": round(float(len(sel_global) / len(i3)), 4),
                "r": r, "delta_dp_minus_k1_dlog": round(float(point[0]), 6),
                "delta_dp_minus_k1_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, 0], [0.025, 0.975])],
                "delta_dp_minus_k1_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, 0], [0.025, 0.975])],
                "delta_dp_minus_k1_p_date": _p_from_date(dm[:, 0]),
                "delta_dp_minus_h0_dlog": round(float(point[2]), 6),
                "delta_dp_minus_h0_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, 2], [0.025, 0.975])],
                "delta_dp_minus_h0_p_date": _p_from_date(dm[:, 2]),
                "per_date_selected": per_date,
            }
            res[cv_name] = rec
            for isel, (cname, pp, pq, fam) in enumerate([
                ("CV_DP_MINUS_K1", "H3_DP", "H_K1_ONLY", "CREATIVE_CV"),
                ("CV_DP_MINUS_H0", "H3_DP", "H0_HOLD", "CREATIVE_CV")]):
                ci_d = np.quantile(dm[:, 2 * isel], [0.025, 0.975])
                ci_g = np.quantile(gm[:, 2 * isel], [0.025, 0.975])
                ci_b = np.quantile(bm[:, 2 * isel], [0.025, 0.975])
                formal_tests.append({
                    "test": cname, "policy_p": pp, "policy_q": pq, "family": fam,
                    "structure": "WS3", "spread_band": "WS3_CV_OOS", "r": r, "h_exit": None,
                    "cv_name": cv_name, "n": int(len(sel_global)), "n_dates": int(len(ds_dates)),
                    "date_min": ds_dates[0], "date_max": ds_dates[-1],
                    "too_short": bool(len(ds_dates) < 14),
                    "delta_dlog": round(float(point[2 * isel]), 6),
                    "delta_ci_date": [round(float(x), 6) for x in ci_d],
                    "delta_ci_gid": [round(float(x), 6) for x in ci_g],
                    "delta_ci_block5d": [round(float(x), 6) for x in ci_b],
                    "p_two_sided": _p_from_date(dm[:, 2 * isel]),
                    "delta_excess_ev": round(float(point[2 * isel + 1]), 6),
                    "delta_excess_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, 2 * isel + 1], [0.025, 0.975])],
                    "delta_excess_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, 2 * isel + 1], [0.025, 0.975])],
                    "delta_excess_ci_block5d": [round(float(x), 6) for x in np.quantile(bm[:, 2 * isel + 1], [0.025, 0.975])],
                    "delta_cvar95_dd_point": None,
                })
        cv_eval = res
        return res

    for r in r_grid:
        tr = time.time()
        nets = _policy_nets_for_r(df, r)
        # minimum wealth diagnostic (must be > 0)
        for pn, nv in nets.items():
            finite = np.isfinite(nv)
            if np.any(finite):
                min_wealth[f"{pn}|r{r}"] = round(float((1.0 / r + nv[finite]).min()), 6)
        for structure in STRUCTURES:
            smask = (structure_arr == structure)
            if not np.any(smask):
                continue
            pol_names = ["H0_HOLD"] + [h1_name(h) for h in H_GRID] + ["H3_SIM"]
            if structure == "WS3":
                pol_names += ["H_K1_ONLY", "H_K2_AFTER_A", "H3_DP"]
            elif structure == "WS21_A_then_BC":
                pol_names += ["H21_AFTER_A_SIM"]
            elif structure == "WS21_AB_then_C":
                pol_names += ["H_K1_ONLY"]
            specs = add_contrast_specs(structure)
            for band in SPREAD_BANDS:
                if band == "ALL":
                    bmask = np.ones(N, dtype=bool)
                else:
                    bmask = (band_arr == band)
                mask = smask & bmask
                idx = np.where(mask)[0]
                if len(idx) == 0:
                    continue
                sub = _make_sub(boot, idx)
                ds = sorted(set(sd_arr[idx].tolist()))
                vals = []; meta = []
                nets_sub = {}
                cell_extra = {}
                for pn in pol_names:
                    ns = nets[pn][idx]
                    if np.any(~np.isfinite(ns)):
                        continue
                    nets_sub[pn] = ns
                    dlog = np.log1p(r * ns)
                    excess = ns - nets_sub["H0_HOLD"]
                    dd = r * ns
                    k = max(1, int(round(0.05 * len(dd))))
                    s_sorted = np.sort(dd)
                    cvar = float(-s_sorted[:k].mean())
                    pdd50 = float(np.mean(dd <= -0.5))
                    cell_extra[pn] = (cvar, pdd50, float(ns.mean()))
                    vals.append(dlog); meta.append(("cell_dlog", pn))
                    vals.append(excess); meta.append(("cell_excess", pn))
                for (cname, pp, pq, fam) in specs:
                    if pp not in nets_sub or pq not in nets_sub:
                        continue
                    ddlog = np.log1p(r * nets_sub[pp]) - np.log1p(r * nets_sub[pq])
                    dnet = nets_sub[pp] - nets_sub[pq]
                    vals.append(ddlog); meta.append(("test_dlog", (cname, pp, pq, fam)))
                    vals.append(dnet); meta.append(("test_excess", (cname, pp, pq, fam)))
                if not vals:
                    continue
                point, gm, dm, bm = _boot_multi(sub, vals, boot)
                too_short = bool(len(ds) < 14)
                for mi, (kind, key) in enumerate(meta):
                    if kind == "cell_dlog":
                        pn = key
                        cvar, pdd50, mean_net = cell_extra[pn]
                        hh = h_map.get(pn, None)
                        rec = {
                            "policy": pn, "structure": structure, "spread_band": band,
                            "r": r, "h_exit": hh, "n": sub["n"], "n_dates": len(ds),
                            "date_min": ds[0], "date_max": ds[-1], "too_short": too_short,
                            "dlog_mean": round(float(point[mi]), 6),
                            "dlog_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, mi], [0.025, 0.975])],
                            "dlog_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, mi], [0.025, 0.975])],
                            "dlog_ci_block5d": [round(float(x), 6) for x in np.quantile(bm[:, mi], [0.025, 0.975])],
                            "mean_net_per_unit_payout": round(mean_net, 6),
                            "excess_ev_vs_hold_per_unit_payout": round(float(point[mi + 1]), 6),
                            "excess_ev_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, mi + 1], [0.025, 0.975])],
                            "excess_ev_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, mi + 1], [0.025, 0.975])],
                            "excess_ev_ci_block5d": [round(float(x), 6) for x in np.quantile(bm[:, mi + 1], [0.025, 0.975])],
                            "cvar95_dd_frac_W": round(cvar, 6),
                            "p_bankroll_dd50": round(pdd50, 6),
                        }
                        cells.append(rec)
                        cell_lookup[(structure, band, r, hh, pn)] = rec
                    elif kind == "test_dlog":
                        cname, pp, pq, fam = key
                        if mi + 1 >= len(point) or meta[mi + 1][0] != "test_excess" or meta[mi + 1][1] != key:
                            continue
                        hh = h_map.get(pp, None) or h_map.get(pq, None)
                        # paired contrast CVaR point
                        dd_p = r * nets_sub[pp]; dd_q = r * nets_sub[pq]
                        kk = max(1, int(round(0.05 * len(dd_p))))
                        cvp = -float(np.sort(dd_p)[:kk].mean()); cvq = -float(np.sort(dd_q)[:kk].mean())
                        rec = {
                            "test": cname, "policy_p": pp, "policy_q": pq, "family": fam,
                            "structure": structure, "spread_band": band, "r": r, "h_exit": hh,
                            "n": sub["n"], "n_dates": len(ds), "date_min": ds[0], "date_max": ds[-1],
                            "too_short": too_short,
                            "delta_dlog": round(float(point[mi]), 6),
                            "delta_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, mi], [0.025, 0.975])],
                            "delta_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, mi], [0.025, 0.975])],
                            "delta_ci_block5d": [round(float(x), 6) for x in np.quantile(bm[:, mi], [0.025, 0.975])],
                            "p_two_sided": _p_from_date(dm[:, mi]),
                            "delta_excess_ev": round(float(point[mi + 1]), 6),
                            "delta_excess_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, mi + 1], [0.025, 0.975])],
                            "delta_excess_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, mi + 1], [0.025, 0.975])],
                            "delta_excess_ci_block5d": [round(float(x), 6) for x in np.quantile(bm[:, mi + 1], [0.025, 0.975])],
                            "delta_cvar95_dd_point": round(cvp - cvq, 6),
                        }
                        formal_tests.append(rec)
                # CVaR date-cluster CIs on main WS3 ALL frontier cells
                if structure == "WS3" and band == "ALL" and r in (2.0, 5.0, 10.0, 25.0):
                    for pn in ["H0_HOLD", "H1_RFQ_CASHOUT_h0.06", "H3_SIM", "H_K1_ONLY", "H3_DP"]:
                        if pn not in nets_sub:
                            continue
                        cell = cell_lookup.get((structure, band, r, h_map.get(pn, None), pn))
                        if cell is None:
                            continue
                        dd = r * nets_sub[pn]
                        bt = boot_tail_dist(dd, sub["dsub"], boot["D_date_f32"], sub["ccd_f32"])
                        cell["cvar95_dd_ci_date"] = [round(float(x), 6) for x in np.quantile(-bt, [0.025, 0.975])]
        if mu_theta and abs(r - 5.0) < 1e-12:
            add_creative_at_r5(nets, r)
            log(f"creative variables evaluated at r={r}")
        log(f"r={r}: cells={len(cells)} tests={len(formal_tests)} t={time.time()-tr:.1f}s")
    pvals = [t["p_two_sided"] for t in formal_tests]
    bh, holm = bh_holm(pvals)
    for t, qb, qh in zip(formal_tests, bh, holm):
        t["q_bh"] = float(qb); t["q_holm"] = float(qh)
    mult = {
        "n_tests": len(formal_tests),
        "n_bh_0_05": int(np.sum(bh <= 0.05)),
        "n_holm_0_05": int(np.sum(holm <= 0.05)),
        "n_cells": len(cells),
        "n_too_short_cells": int(sum(1 for c in cells if c["too_short"])),
    }
    log(f"formal tests={mult['n_tests']} BH<=0.05={mult['n_bh_0_05']} Holm<=0.05={mult['n_holm_0_05']} cells={mult['n_cells']}")
    return {
        "cells": cells, "formal_tests": formal_tests, "multiplicity": mult,
        "bootstrap": {"B": B_BOOT, "game_clusters": boot["G"], "et_date_clusters": boot["D"],
                      "methods": ["game_C-cluster paired", "ET-date-cluster paired", "5-day circular block"],
                      "multiplicity": "BH + Holm across entire tested grid + creative variables"},
        "min_wealth_over_C": min_wealth,
        "creative_variables": cv_eval or {},
    }


def _make_sub(boot, idx):
    gsub = boot["g_code"][idx]
    dsub = boot["sd_code"][idx]
    D, G = boot["D"], boot["G"]
    ccg = np.bincount(gsub, minlength=G).astype(np.float64)
    ccd = np.bincount(dsub, minlength=D).astype(np.float64)
    den_g = np.maximum(boot["D_game"] @ ccg, 1.0)
    den_d = np.maximum(boot["D_date"] @ ccd, 1.0)
    den_b = np.maximum(boot["D_block"] @ ccd, 1.0)
    return {
        "idx": idx, "gsub": gsub, "dsub": dsub, "n": int(len(idx)),
        "ccg_f32": ccg.astype(np.float32), "ccd_f32": ccd.astype(np.float32),
        "den_g": den_g, "den_d": den_d, "den_b": den_b,
    }


def _boot_multi(sub, vals_list, boot):
    D, G = boot["D"], boot["G"]
    gsub, dsub = sub["gsub"], sub["dsub"]
    nv = len(vals_list)
    cs_g = np.empty((G, nv), dtype=np.float64)
    cs_d = np.empty((D, nv), dtype=np.float64)
    for k, v in enumerate(vals_list):
        vv = np.asarray(v, dtype=float)
        cs_g[:, k] = np.bincount(gsub, weights=vv, minlength=G)
        cs_d[:, k] = np.bincount(dsub, weights=vv, minlength=D)
    gm = (boot["D_game"] @ cs_g) / sub["den_g"][:, None]
    dm = (boot["D_date"] @ cs_d) / sub["den_d"][:, None]
    bm = (boot["D_block"] @ cs_d) / sub["den_b"][:, None]
    point = cs_g.sum(axis=0) / sub["n"]
    return point, gm, dm, bm


def _p_from_date(draws):
    return float(min(1.0, max(2.0 * min(float(np.mean(draws <= 0.0)), float(np.mean(draws >= 0.0))), 1.0 / B_BOOT)))


def h1_name(h):
    return f"H1_RFQ_CASHOUT_h{h}"


def _policy_nets_for_r(df, r):
    """Compute all policy net-profit-per-$1-payout arrays for one r.
    Contract accounting: NO hedge costs k=q+fee if leg wins, pays b=1-k if leg loses.
    """
    N = len(df)
    yA = df.y_A.to_numpy(float); yB = df.y_B.to_numpy(float); yC = df.y_C.to_numpy(float)
    pA = df.p_A.to_numpy(float); pB = df.p_B.to_numpy(float); pC = df.p_C.to_numpy(float)
    qA = df.q_A.to_numpy(float); qB = df.q_B.to_numpy(float); qC = df.q_C.to_numpy(float)
    kA = qA + fee_no_vec(qA); bA = 1.0 - kA
    kB = qB + fee_no_vec(qB); bB = 1.0 - kB
    kC = qC + fee_no_vec(qC); bC = 1.0 - kC
    w0 = np.full(N, 1.0 / r)
    nets = {}
    net_h0 = yA * yB * yC
    nets["H0_HOLD"] = net_h0
    for h in H_GRID:
        nets[h1_name(h)] = exact_net_frac_vec(np.clip(pA * pB * pC * (1.0 - h), 0.0, 1.0))
    nA_s, nB_s, nC_s = solve_sim3(w0, pA, pB, pC, kA, bA, kB, bB, kC, bC)
    net_sim = (yA * yB * yC
               + np.where(yA > 0.5, -kA * nA_s, bA * nA_s)
               + np.where(yB > 0.5, -kB * nB_s, bB * nB_s)
               + np.where(yC > 0.5, -kC * nC_s, bC * nC_s))
    nets["H3_SIM"] = net_sim

    # K-1-only hedge on WS3 and WS21_AB_then_C (t2 quote available)
    k1_mask = df.structure.isin(["WS3", "WS21_AB_then_C"]).to_numpy()
    i1 = np.where(k1_mask)[0]
    nets["H_K1_ONLY"] = np.full(N, np.nan)
    if len(i1):
        pC2 = df.p_C2.to_numpy(float)[i1]
        qC2 = df.q_C2.to_numpy(float)[i1]
        kC2 = qC2 + fee_no_vec(qC2); bC2 = 1.0 - kC2
        nC1, _, _ = kelly_last(w0[i1], pC2, kC2, bC2)
        val = np.where((yA[i1] > 0.5) & (yB[i1] > 0.5),
                       np.where(yC[i1] > 0.5, 1.0 - kC2 * nC1, bC2 * nC1), 0.0)
        nets["H_K1_ONLY"][i1] = val

    # WS3 sequential policies
    i3 = np.where((df.structure == "WS3").to_numpy())[0]
    nets["H3_DP"] = np.full(N, np.nan)
    nets["H_K2_AFTER_A"] = np.full(N, np.nan)
    if len(i3):
        pA3 = pA[i3]; pB3 = pB[i3]; pC3 = pC[i3]
        kA3 = kA[i3]; bA3 = bA[i3]
        pB1 = df.p_B1.to_numpy(float)[i3]; qB1 = df.q_B1.to_numpy(float)[i3]
        kB1 = qB1 + fee_no_vec(qB1); bB1 = 1.0 - kB1
        pC1 = df.p_C1.to_numpy(float)[i3]; qC1 = df.q_C1.to_numpy(float)[i3]
        kC1 = qC1 + fee_no_vec(qC1); bC1 = 1.0 - kC1
        pC2 = df.p_C2.to_numpy(float)[i3]; qC2 = df.q_C2.to_numpy(float)[i3]
        kC2 = qC2 + fee_no_vec(qC2); bC2 = 1.0 - kC2
        yA3 = yA[i3]; yB3 = yB[i3]; yC3 = yC[i3]
        w0_3 = w0[i3]
        # H3_DP: stage 1 decision at T0 uses T0 B/C quotes as continuation forecast
        nA_dp = solve_stage1(w0_3, pA3, kA3, bA3, pB3, kB[i3], bB[i3], pC3, kC[i3], bC[i3])
        w1 = w0_3 - kA3 * nA_dp
        nB_dp, _, _ = solve_stage2(w1, pB1, kB1, bB1, pC1, kC1, bC1)
        w2 = w1 - kB1 * nB_dp
        nC_dp, _, _ = kelly_last(w2, pC2, kC2, bC2)
        val_dp = np.where(
            yA3 > 0.5,
            np.where(yB3 > 0.5,
                     np.where(yC3 > 0.5, 1.0 - kA3 * nA_dp - kB1 * nB_dp - kC2 * nC_dp,
                              -kA3 * nA_dp - kB1 * nB_dp + bC2 * nC_dp),
                     -kA3 * nA_dp + bB1 * nB_dp),
            bA3 * nA_dp)
        nets["H3_DP"][i3] = val_dp
        # H_K2_AFTER_A: wait for A to win, then exact 2-stage DP on B,C using t1/t2 quotes
        nB_k2, _, _ = solve_stage2(w0_3, pB1, kB1, bB1, pC1, kC1, bC1)
        w2_k2 = w0_3 - kB1 * nB_k2
        nC_k2, _, _ = kelly_last(w2_k2, pC2, kC2, bC2)
        val_k2 = np.where(
            yA3 > 0.5,
            np.where(yB3 > 0.5,
                     np.where(yC3 > 0.5, 1.0 - kB1 * nB_k2 - kC2 * nC_k2,
                              -kB1 * nB_k2 + bC2 * nC_k2),
                     bB1 * nB_k2),
            0.0)
        nets["H_K2_AFTER_A"][i3] = val_k2

    # WS21_A_then_BC: wait for A, then simultaneous B,C hedge at t1
    ia = np.where((df.structure == "WS21_A_then_BC").to_numpy())[0]
    nets["H21_AFTER_A_SIM"] = np.full(N, np.nan)
    if len(ia):
        pB1 = df.p_B1.to_numpy(float)[ia]; qB1 = df.q_B1.to_numpy(float)[ia]
        kB1 = qB1 + fee_no_vec(qB1); bB1 = 1.0 - kB1
        pC1 = df.p_C1.to_numpy(float)[ia]; qC1 = df.q_C1.to_numpy(float)[ia]
        kC1 = qC1 + fee_no_vec(qC1); bC1 = 1.0 - kC1
        nB2, nC2 = solve_sim2(w0[ia], pB1, pC1, kB1, bB1, kC1, bC1)
        hedge = np.where(yB[ia] > 0.5, -kB1 * nB2, bB1 * nB2) + np.where(yC[ia] > 0.5, -kC1 * nC2, bC1 * nC2)
        ticket = yB[ia] * yC[ia]
        nets["H21_AFTER_A_SIM"][ia] = np.where(yA[ia] > 0.5, ticket + hedge, 0.0)
    return nets


def load_box_prior14d():
    out = {}
    if not os.path.exists(NBA_BOX):
        return out
    try:
        b = pd.read_parquet(NBA_BOX, columns=["gid", "slate_date", "pts"])
        b = b.dropna(subset=["gid", "slate_date", "pts"])
        b["slate_date"] = b["slate_date"].astype(str).str[:10]
        game_tot = b.groupby(["slate_date", "gid"], as_index=False)["pts"].sum()
        daily = game_tot.groupby("slate_date")["pts"].mean().to_dict()
        ds = sorted(daily.keys())
        for d in ds:
            prior = [x for x in ds if x < d and (pd.Timestamp(d) - pd.Timestamp(x)).days <= 14]
            if prior:
                out[d] = float(np.mean([daily[x] for x in prior]))
    except Exception as e:
        log(f"box prior14d failed: {e}")
    return out


def _calib_metrics(y, pmod, pmkt):
    y = np.asarray(y, float); pmod = np.clip(np.asarray(pmod, float), 1e-6, 1 - 1e-6)
    pmkt = np.clip(np.asarray(pmkt, float), 1e-6, 1 - 1e-6)
    bmod = float(np.mean((pmod - y) ** 2)); bmkt = float(np.mean((pmkt - y) ** 2))
    ll_mod = float(-np.mean(y * np.log(pmod) + (1 - y) * np.log(1 - pmod)))
    ll_mkt = float(-np.mean(y * np.log(pmkt) + (1 - y) * np.log(1 - pmkt)))
    return {
        "n": int(len(y)), "hit_rate": round(float(y.mean()), 6),
        "brier_model": round(bmod, 6), "brier_market": round(bmkt, 6),
        "brier_skill_model_vs_market": round(float(1.0 - bmod / bmkt), 6) if bmkt > 0 else None,
        "logloss_model": round(ll_mod, 6), "logloss_market": round(ll_mkt, 6),
        "logloss_skill_model_vs_market": round(float(1.0 - ll_mod / ll_mkt), 6) if ll_mkt > 0 else None,
    }


def load_hist_folds():
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit",
            "price_source", "f_p_model", "f_p_market", "line", "entity"]
    d = pd.read_parquet(FS_PARLAY, columns=cols)
    n_raw = int(len(d))
    n_translated = int((d.price_source == "translated_main_fair").sum())
    real = d[d.price_source != "translated_main_fair"].copy()
    real["date"] = real["date"].astype(str).str[:10]
    real = real[~real["date"].str[5:10].isin(["11-28", "11-29"])]
    real = real[real.ask.between(0.01, 0.99) & real.hit.notna()].copy()
    src_counts = real.groupby(["sport", "price_source"]).size().reset_index(name="n")
    src_counts = {f"{r.sport}|{r.price_source}": int(r.n) for r in src_counts.itertuples()}
    real["side"] = real["side"].astype(str).str.upper()
    usable = real[real.f_p_model.notna() & real.f_p_market.notna() &
                  real.side.eq("YES") & real.sport.eq("NCAAB") &
                  real.season.isin(["2024-25", "2025-26"])].copy()
    rng = np.random.default_rng(SEED + 77)
    folds = {}
    ticket_records = []
    for season, fold in [("2024-25", "F1"), ("2025-26", "F2")]:
        sub = usable[usable.season == season].copy()
        sub["date"] = sub["date"].astype(str)
        legs_y = sub.hit.to_numpy(float); legs_pm = sub.f_p_model.to_numpy(float)
        legs_pk = sub.f_p_market.to_numpy(float)
        legs_ask = sub.ask.to_numpy(float)
        fee_ask = fee_no_vec(legs_ask)
        sel = legs_pm > legs_pk
        def roi(mask):
            if not np.any(mask):
                return {"n": 0, "roi_post_fee": None, "roi_pre_fee": None, "hit_rate": None}
            stake = legs_ask[mask] + fee_ask[mask]
            net = legs_y[mask] - stake
            pre = legs_y[mask] - legs_ask[mask]
            return {"n": int(mask.sum()), "hit_rate": round(float(legs_y[mask].mean()), 6),
                    "roi_post_fee": round(float(net.sum() / stake.sum()), 6) if stake.sum() > 0 else None,
                    "roi_pre_fee": round(float(pre.sum() / legs_ask[mask].sum()), 6) if legs_ask[mask].sum() > 0 else None}
        leg_cal = _calib_metrics(legs_y, legs_pm, legs_pk)
        leg_cal["roi_model_select_p_model_gt_p_market"] = roi(sel)
        leg_cal["roi_all_bet_yes"] = roi(np.ones(len(sub), dtype=bool))
        leg_cal["roi_market_close_select_p_market_gt_ask"] = roi(legs_pk > legs_ask)
        # 3-leg ticket OOS predictions (one row per sampled combo)
        tmod = []; tmkt = []; tout = []; tdate = []; tgid = []
        for date_val, day in sub.groupby("date", sort=True):
            gids = day.gid.astype(str).unique()
            if len(gids) < 3:
                continue
            n_t = min(60, len(gids) * 2)
            for _ in range(n_t):
                chosen = rng.choice(gids, size=3, replace=False)
                pm = 1.0; pk = 1.0; yy = 1.0
                for gk in chosen:
                    row = day[day.gid.astype(str) == gk].iloc[int(rng.integers(0, int((day.gid.astype(str) == gk).sum())))]
                    pm *= float(row.f_p_model); pk *= float(row.f_p_market); yy *= float(row.hit)
                tmod.append(pm); tmkt.append(pk); tout.append(yy); tdate.append(str(date_val)); tgid.append(str(chosen[-1]))
        tmod = np.asarray(tmod); tmkt = np.asarray(tmkt); tout = np.asarray(tout)
        ticket_metrics = _calib_metrics(tout, tmod, tmkt) if len(tout) else {"n": 0}
        # date-clustered paired brier diff CI (ticket rows)
        if len(tout):
            dates = sorted(set(tdate))
            diffs = (tmod - tout) ** 2 - (tmkt - tout) ** 2
            sums = np.array([float(diffs[np.array(tdate) == dd].sum()) for dd in dates])
            cnts = np.array([float(np.sum(np.array(tdate) == dd)) for dd in dates])
            dr = rng.integers(0, len(dates), size=(B_BOOT, len(dates)))
            dm = sums[dr].sum(axis=1) / np.maximum(cnts[dr].sum(axis=1), 1.0)
            ticket_metrics["brier_model_minus_market_ci_date"] = [round(float(x), 6) for x in np.quantile(dm, [0.025, 0.975])]
            ticket_metrics["brier_model_minus_market_p_date"] = _p_from_date(dm)
            ticket_metrics["n_dates"] = int(len(dates))
        ticket_df = pd.DataFrame({"split": fold, "p_model": tmod, "p_market": tmkt,
                                  "outcome": tout, "date": tdate, "gid": tgid})
        if len(ticket_df):
            ticket_records.append(ticket_df)
        train_seasons = ["2023-24"] if fold == "F1" else ["2023-24", "2024-25"]
        train_gids = set(d[(d.season.isin(train_seasons)) & (d.price_source != "translated_main_fair")].gid.astype(str))
        test_gids = set(sub.gid.astype(str))
        folds[fold] = {
            "test_season": season, "train_seasons": train_seasons,
            "n_legs_usable": int(len(sub)), "n_days": int(sub.date.nunique()),
            "date_min": str(sub.date.min()) if len(sub) else None,
            "date_max": str(sub.date.max()) if len(sub) else None,
            "sports": {"NCAAB": int(len(sub))},
            "price_source": "book_game_contract (real-vig; not translated_main_fair)",
            "gid_overlap_train_test": int(len(train_gids & test_gids)),
            "train_usable_p_model_rows_2023_24": int((real[(real.season == "2023-24")].f_p_model.notna()).sum()),
            "leg_calibration": leg_cal,
            "ticket_calibration": ticket_metrics,
        }
    preds_hist = pd.concat(ticket_records, ignore_index=True) if ticket_records else pd.DataFrame(columns=["split", "p_model", "p_market", "outcome", "date", "gid"])
    meta = {
        "n_raw_rows_read": n_raw,
        "n_translated_main_fair_excluded": n_translated,
        "real_vig_rows_after_source_filter": int(len(real)),
        "real_vig_source_sport_counts": src_counts,
        "usable_p_model_rows_NCAAB_book_game_contract": int(len(usable)),
        "season_2023_24_real_vig_p_model_rows": int(real[real.season == "2023-24"].f_p_model.notna().sum()),
        "note_F1_train": "2023-24 has zero real-vig p_model rows; F1 test=2024-25, F2 test=2025-26 (expanding seasons, no gid overlap)",
        "translated_main_fair_used": 0,
        "fair_eq_ask_rate": round(float((usable.fair.notna() & np.isclose(usable.fair, usable.ask)).mean()), 6) if len(usable) else None,
        "folds": folds,
    }
    return meta, preds_hist


def f3_dual_baseline(df):
    N = len(df)
    model = np.column_stack([df.model_A.to_numpy(float), df.model_B.to_numpy(float), df.model_C.to_numpy(float)])
    pfair = np.column_stack([df.p_A.to_numpy(float), df.p_B.to_numpy(float), df.p_C.to_numpy(float)])
    sp = np.column_stack([df.sp_A.to_numpy(float), df.sp_B.to_numpy(float), df.sp_C.to_numpy(float)])
    y = np.column_stack([df.y_A.to_numpy(float), df.y_B.to_numpy(float), df.y_C.to_numpy(float)])
    complete = np.isfinite(model).all(axis=1)
    out = {"n_panel": N, "n_complete_model_rows": int(complete.sum()),
           "n_complete_model_rows_dates": int(df.sd[complete].nunique()) if complete.any() else 0}
    if complete.any():
        pmod = model[complete].prod(axis=1)
        pmkt = pfair[complete].prod(axis=1)
        ask_yes = np.clip(pfair[complete] + 0.5 * sp[complete], 1e-4, 1 - 1e-4)
        pmkt_ask = ask_yes.prod(axis=1)
        yy = y[complete].prod(axis=1)
        met = _calib_metrics(yy, pmod, pmkt)
        met_ask = _calib_metrics(yy, pmod, pmkt_ask)
        out["ticket_model_vs_kalshi_mid"] = met
        out["ticket_model_vs_kalshi_ask"] = met_ask
        sd_sub = df.sd[complete].astype(str).to_numpy()
        dates = sorted(set(sd_sub.tolist()))
        diffs = (pmod - yy) ** 2 - (pmkt - yy) ** 2
        sums = np.array([float(diffs[sd_sub == dd].sum()) for dd in dates])
        cnts = np.array([float(np.sum(sd_sub == dd)) for dd in dates])
        rng = np.random.default_rng(SEED + 88)
        dr = rng.integers(0, len(dates), size=(B_BOOT, len(dates)))
        dm = sums[dr].sum(axis=1) / np.maximum(cnts[dr].sum(axis=1), 1.0)
        met["brier_model_minus_market_ci_date"] = [round(float(x), 6) for x in np.quantile(dm, [0.025, 0.975])]
        met["brier_model_minus_market_p_date"] = _p_from_date(dm)
        out["ticket_model_vs_kalshi_mid"] = met
        # leg-level fee-adjusted ROI on real ask (observed quote ask = mid + spread/2)
        ml = model[complete].ravel(); pl = pfair[complete].ravel(); al = ask_yes.ravel(); yl = y[complete].ravel()
        fin = np.isfinite(ml) & np.isfinite(pl) & np.isfinite(al)
        ml = ml[fin]; pl = pl[fin]; al = al[fin]; yl = yl[fin]
        fl = fee_no_vec(al)
        sel = ml > pl
        def roi(mask):
            if not np.any(mask):
                return {"n": 0, "roi_post_fee": None, "roi_pre_fee": None, "hit_rate": None}
            stake = al[mask] + fl[mask]
            return {"n": int(mask.sum()), "hit_rate": round(float(yl[mask].mean()), 6),
                    "roi_post_fee": round(float((yl[mask] - al[mask] - fl[mask]).sum() / stake.sum()), 6),
                    "roi_pre_fee": round(float((yl[mask] - al[mask]).sum() / al[mask].sum()), 6)}
        out["leg_roi_model_select_p_model_gt_p_fair"] = roi(sel)
        out["leg_roi_all_bet_yes_at_ask"] = roi(np.ones(len(ml), dtype=bool))
        out["ask_definition"] = "observed real Kalshi yes ask = p_fair + spread/2 (not synthetic; no translated_main_fair)"
    return out


def threshold_tables():
    ps = (0.25, 0.35, 0.5, 0.65)
    ss = (0.01, 0.02, 0.03, 0.05)
    hs = (0.0, 0.06, 0.15, 0.25)
    rg = np.geomspace(0.02, 200.0, 600)
    out = {"r_star_dp_vs_h0": {}, "r_star_dp_vs_k1": {},
           "r_star_h1_vs_h0": {}, "r_star_dp_vs_h1": {}, "note": "symmetric p, s=yes spread in dollars (no_ask=1-p+s/2), exact ceil fee, h_exit RFQ haircut; smallest r with positive E[log W] gap"}
    def first_cross(diff):
        pos = np.where(diff > 1e-7)[0]
        return float(round(rg[pos[0]], 4)) if len(pos) else None
    for p in ps:
        keyp = str(p)
        out["r_star_dp_vs_h0"][keyp] = {}
        out["r_star_dp_vs_k1"][keyp] = {}
        out["r_star_h1_vs_h0"][keyp] = {}
        out["r_star_dp_vs_h1"][keyp] = {}
        for s in ss:
            keys = str(s)
            q = float(np.clip(1.0 - p + 0.5 * s, 1e-4, 1 - 1e-4))
            k = float(q + fee_no_vec(np.array([q]))[0])
            b = 1.0 - k
            w0 = 1.0 / rg
            pv = np.full_like(rg, p); kv = np.full_like(rg, k); bv = np.full_like(rg, b)
            E0 = p ** 3 * np.log1p(rg)
            nC, _, _ = kelly_last(w0, pv, kv, bv)
            logw0 = np.log(w0)
            EK1 = p ** 2 * (p * np.log(w0 + 1.0 - k * nC) + (1.0 - p) * np.log(w0 + b * nC)) + (1.0 - p ** 2) * logw0 - logw0
            nA = solve_stage1(w0, pv, kv, bv, pv, kv, bv, pv, kv, bv)
            w1 = w0 - k * nA
            nB, _, _ = solve_stage2(w1, pv, kv, bv, pv, kv, bv)
            w2 = w1 - k * nB
            nC2, _, _ = kelly_last(w2, pv, kv, bv)
            VC = p * np.log(w2 + 1.0 - k * nC2) + (1.0 - p) * np.log(w2 + b * nC2)
            VB = p * VC + (1.0 - p) * np.log(w1 + b * nB)
            VA = p * VB + (1.0 - p) * np.log(w0 + b * nA)
            EDP = VA - logw0
            out["r_star_dp_vs_h0"][keyp][keys] = first_cross(EDP - E0)
            out["r_star_dp_vs_k1"][keyp][keys] = first_cross(EDP - EK1)
            out["r_star_h1_vs_h0"][keyp][keys] = {}
            out["r_star_dp_vs_h1"][keyp][keys] = {}
            for h in hs:
                net1 = exact_net_frac_vec(np.full_like(rg, float(p ** 3 * (1.0 - h))))
                E1 = np.log1p(rg * net1)
                out["r_star_h1_vs_h0"][keyp][keys][str(h)] = first_cross(E1 - E0)
                out["r_star_dp_vs_h1"][keyp][keys][str(h)] = first_cross(EDP - E1)
    return out


def panel_summary(df):
    out = {
        "n": int(len(df)),
        "n_days": int(df.sd.nunique()) if len(df) else 0,
        "date_min": str(df.sd.min()) if len(df) else None,
        "date_max": str(df.sd.max()) if len(df) else None,
        "K_counts": {str(k): int(v) for k, v in df.K.value_counts().sort_index().items()} if len(df) else {},
        "structure_counts": {str(k): int(v) for k, v in df.structure.value_counts().items()} if len(df) else {},
        "structure_dates": {str(k): int(df[df.structure == k].sd.nunique()) for k in STRUCTURES} if len(df) else {},
        "spread_band_counts": {str(k): int(v) for k, v in df.spread_band.value_counts().items()} if len(df) else {},
        "structure_spread_counts": {},
        "joint_win_rate": round(float((df.y_A * df.y_B * df.y_C).mean()), 6) if len(df) else None,
        "implied_joint_prob": round(float((df.p_A * df.p_B * df.p_C).mean()), 6) if len(df) else None,
        "yA_mean": round(float(df.y_A.mean()), 6) if len(df) else None,
        "yB_mean": round(float(df.y_B.mean()), 6) if len(df) else None,
        "yC_mean": round(float(df.y_C.mean()), 6) if len(df) else None,
        "pA_mean": round(float(df.p_A.mean()), 6) if len(df) else None,
        "pB_mean": round(float(df.p_B.mean()), 6) if len(df) else None,
        "pC_mean": round(float(df.p_C.mean()), 6) if len(df) else None,
        "age_median_A": round(float(df.age_A.median()), 4) if len(df) else None,
        "age_median_B": round(float(df.age_B.median()), 4) if len(df) else None,
        "age_median_C": round(float(df.age_C.median()), 4) if len(df) else None,
        "spread_mean_median": round(float(df.spread_mean.median()), 5) if len(df) else None,
    }
    for s in STRUCTURES:
        sub = df[df.structure == s]
        if len(sub):
            out["structure_spread_counts"][s] = {
                str(k): {"n": int(v), "n_dates": int(sub[sub.spread_band == k].sd.nunique())}
                for k, v in sub.spread_band.value_counts().items()}
    return out


def _fmt_ci(ci):
    if ci is None:
        return "NA"
    return "[%+.5f,%+.5f]" % (ci[0], ci[1])


def _lookup_cells(ev):
    return {(c["structure"], c["spread_band"], c["r"], c["h_exit"], c["policy"]): c for c in ev["cells"]}


def _lookup_tests(ev):
    return {(t["structure"], t["spread_band"], t["r"], t["test"]): t for t in ev["formal_tests"]}


def build_markdown(out):
    ev = out["evaluation"]
    cl = _lookup_cells(ev)
    tl = _lookup_tests(ev)
    cov = out["coverage"]
    ps = out["panel_summary"]
    L = []; A = L.append
    A(f"# FBQ-710 — SLQ-077 Child #1: K-3 Staggered-Wave Bellman DP Partial-Hedge & Cash-Out Frontier")
    A("")
    A(f"**Verdict: {out['verdict_label']}** | EDGE={out['EDGE']} | DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']} | confidence={out['confidence']}")
    A("")
    A(f"{out['edge_note']}")
    A("")
    A("## 1. Data, coverage and guardrails")
    A(f"- F3 real two-sided quote_time_log + settled results.jsonl: quote_files={cov['quote_files']}, rows={cov['quote_rows']:,}, unique_legs={cov['quote_unique_legs']:,}, quote_ET_dates={cov['quote_et_dates']} ({cov['date_min']}..{cov['date_max']}); results rows={cov['results_rows']:,}, settled_ET_dates={cov['results_settled_et_dates']}; Dec valid settled ticker-sides={cov['dec_valid_settled_ticker_sides']:,} / legs={cov['dec_valid_tickers']:,} over {cov['dec_et_dates']} ET dates (full F3 coverage gate={cov['full_f3_coverage_gate']}).")
    A("- ET slate_date from game_start_utc -> America/New_York only (no raw UTC [:10] slicing); Nov 28-29, Out/DNP, void/scalar excluded; translated_main_fair used=0; exact Kalshi ceil taker fee ceil(7*p*(1-p))/100; spread <= 0.05; zero maker-priced ROI/EDGE claims (maker_fill_simulator/shadow_sim has <15 ET dates; not invoked).")
    A(f"- F3 K-3 panel: n={ps['n']:,} across {ps['n_days']} ET dates ({ps['date_min']}..{ps['date_max']}); structures={ps['structure_counts']}; structure dates={ps['structure_dates']}; K_counts={ps['K_counts']}; spread_bands={ps['spread_band_counts']}; joint_win={ps['joint_win_rate']} vs implied={ps['implied_joint_prob']}; realized yA/yB/yC={ps['yA_mean']}/{ps['yB_mean']}/{ps['yC_mean']} vs pA/pB/pC={ps['pA_mean']}/{ps['pB_mean']}/{ps['pC_mean']}; median quote age A/B/C={ps['age_median_A']}/{ps['age_median_B']}/{ps['age_median_C']} min.")
    A(f"- F1/F2 historical dual-baseline: {out['historical_folds']['note_F1_train']}; usable NCAAB book_game_contract rows={out['historical_folds']['usable_p_model_rows_NCAAB_book_game_contract']:,}; translated_main_fair excluded={out['historical_folds']['n_translated_main_fair_excluded']:,}; fair==ask rate={out['historical_folds']['fair_eq_ask_rate']}.")
    A("")
    A("## 2. Exact fee, hedge and Bellman DP definitions")
    A("- A ticket pays $1 per unit only if all 3 remaining legs A,B,C win. A NO hedge on leg j at real no_ask q_j costs k_j=q_j+ceil(7*q_j*(1-q_j))/100 per contract if the leg wins, and pays b_j=1-k_j if the leg loses. Wealth is w0=1/r (r = payout/wealth concentration).")
    A("- H0_HOLD: hold to expiry. H1_RFQ_CASHOUT(h): cash out at T0 at g=pA*pB*pC*(1-h) with exact CoS-093A floor_to_centicent fee. H3_SIM: simultaneous optimal NO hedge on A,B,C at T0 (8-state log-wealth Newton). H_K1_ONLY: wait until A and B both win, then K-1 Kelly hedge on C at t2. H_K2_AFTER_A: wait for A to win, then exact 2-stage Bellman DP on B,C at t1/t2. H3_DP: 3-stage backward-induction Bellman DP (stage 3 K-1 Kelly on C, stage 2 hedge on B, stage 1 hedge on A); zero lookahead: each stage forecasts continuation with decision-time quotes and realizes t1/t2 hedges with new quotes.")
    A("- Wave structures: WS3 (set_A<start_B and set_B<start_C), WS21_A_then_BC (A resolves first; B,C overlap), WS21_AB_then_C (A,B overlap; C late), SIM (all overlap). Promotion gate evaluates WS3.")
    A("")
    A("## 3. Main WS3 staggered-wave frontier (ALL spread band)")
    A("| r | H0 dlog | H3_DP dlog | H_K1 dlog | H_K2_afterA dlog | H3_SIM dlog | H1 h=6% dlog | DP-H0 delta [95% date CI] q_bh | DP-K1 delta [95% date CI] q_bh |")
    A("|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for r in R_GRID:
        def cv(pn):
            c = cl.get(("WS3", "ALL", r, None if not pn.startswith("H1") else 0.06, pn))
            return c["dlog_mean"] if c else None
        t0 = tl.get(("WS3", "ALL", r, "H3_DP_MINUS_H0"))
        t1 = tl.get(("WS3", "ALL", r, "H3_DP_MINUS_K1"))
        A(f"| {r} | {cv('H0_HOLD'):.5f} | {cv('H3_DP'):.5f} | {cv('H_K1_ONLY'):.5f} | {cv('H_K2_AFTER_A'):.5f} | {cv('H3_SIM'):.5f} | {cv('H1_RFQ_CASHOUT_h0.06'):.5f} | "
          f"{t0['delta_dlog']:+.5f} {_fmt_ci(t0['delta_ci_date'])} q={t0['q_bh']:.4f} | {t1['delta_dlog']:+.5f} {_fmt_ci(t1['delta_ci_date'])} q={t1['q_bh']:.4f} |" if (t0 and t1) else f"| {r} | ... |")
    A("")
    A("## 4. Wave-structure comparison (r=5, ALL band, paired date-cluster CIs)")
    A("| structure | n | dates | policy | dlog mean | dlog 95% date CI | excess EV vs H0 | CVaR95 dd |")
    A("|---|---:|---:|---|---:|---|---:|---:|")
    for s in STRUCTURES:
        names = {"WS3": ["H0_HOLD", "H3_DP", "H_K1_ONLY", "H_K2_AFTER_A", "H3_SIM", "H1_RFQ_CASHOUT_h0.06"],
                 "WS21_A_then_BC": ["H0_HOLD", "H21_AFTER_A_SIM", "H3_SIM", "H1_RFQ_CASHOUT_h0.06"],
                 "WS21_AB_then_C": ["H0_HOLD", "H_K1_ONLY", "H3_SIM", "H1_RFQ_CASHOUT_h0.06"],
                 "SIM": ["H0_HOLD", "H3_SIM", "H1_RFQ_CASHOUT_h0.06"]}[s]
        for pn in names:
            c = cl.get((s, "ALL", 5.0, 0.06 if pn.startswith("H1") else None, pn))
            if not c:
                continue
            A(f"| {s} | {c['n']} | {c['n_dates']} | {pn} | {c['dlog_mean']:.5f} | {_fmt_ci(c['dlog_ci_date'])} | {c['excess_ev_vs_hold_per_unit_payout']:+.5f} | {c['cvar95_dd_frac_W']:.4f} |")
    A("")
    A("## 5. Cash-out haircut frontier (WS3, ALL band, r=5)")
    A("| h_exit | H1 dlog | H3_DP - H1 delta [95% date CI] | q_bh |")
    A("|---:|---:|---|---:|")
    for h in H_GRID:
        H1p = h1_name(h)
        c = cl.get(("WS3", "ALL", 5.0, h, H1p))
        t = tl.get(("WS3", "ALL", 5.0, "H3_DP_MINUS_H1_006" if abs(h - 0.06) < 1e-12 else "H3_DP_MINUS_H1_015" if abs(h - 0.15) < 1e-12 else ""))
        if c and t:
            A(f"| {h:.2f} | {c['dlog_mean']:.5f} | {t['delta_dlog']:+.5f} {_fmt_ci(t['delta_ci_date'])} | {t['q_bh']:.4f} |")
        elif c:
            A(f"| {h:.2f} | {c['dlog_mean']:.5f} | (contrast not pre-registered at this h) | - |")
    A("")
    A("## 6. Dual baseline: F1/F2 historical vs F3 Kalshi mid/ask")
    hf = out["historical_folds"]
    for fold, f in hf["folds"].items():
        lc = f["leg_calibration"]; tc = f["ticket_calibration"]
        A(f"- **{fold} test={f['test_season']}** (train={f['train_seasons']}): legs n={lc['n']:,}, dates={f['n_days']}, Brier model/market={lc['brier_model']}/{lc['brier_market']} skill={lc['brier_skill_model_vs_market']}, post-fee ROI model select(p_model>p_market)={lc['roi_model_select_p_model_gt_p_market']}, all-bet={lc['roi_all_bet_yes']}; 3-leg tickets n={tc.get('n')}, Brier skill={tc.get('brier_skill_model_vs_market')} CI={tc.get('brier_model_minus_market_ci_date')}.")
    db = out["dual_baseline_F3"]
    A(f"- **F3 Kalshi baseline** complete-model rows={db.get('n_complete_model_rows')}/{db.get('n_panel')} over {db.get('n_complete_model_rows_dates')} ET dates: ticket model vs Kalshi mid: n={db['ticket_model_vs_kalshi_mid']['n']} Brier skill={db['ticket_model_vs_kalshi_mid']['brier_skill_model_vs_market']} Brier diff CI={db['ticket_model_vs_kalshi_mid'].get('brier_model_minus_market_ci_date')}; vs Kalshi ask Brier skill={db['ticket_model_vs_kalshi_ask']['brier_skill_model_vs_market']}; leg ROI model select vs Kalshi real ask={db.get('leg_roi_model_select_p_model_gt_p_fair')}; all-bet={db.get('leg_roi_all_bet_yes_at_ask')}.")
    A("")
    A("## 7. Creative variable expansion (strict chronological expanding OOS, r=5)")
    A("| variable | direction | n OOS | dates | DP-K1 delta | 95% date CI | p_date | BH q |")
    A("|---|---|---:|---:|---:|---|---:|---:|")
    for cvn, cvd in (ev.get("creative_variables") or {}).items():
        if cvd.get("n", 0) == 0:
            A(f"| {cvn} | {cvd.get('direction')} | 0 | 0 | n/a | n/a | n/a | n/a |")
            continue
        t = next((x for x in ev["formal_tests"] if x.get("cv_name") == cvn and x["test"] == "CV_DP_MINUS_K1"), None)
        A(f"| {cvd['variable']} | {cvd['direction']} | {cvd['n']} | {cvd['n_dates']} | {cvd['delta_dp_minus_k1_dlog']:+.5f} | {_fmt_ci(cvd['delta_dp_minus_k1_ci_date'])} | {cvd['delta_dp_minus_k1_p_date']:.4f} | {t['q_bh'] if t else 'NA'} |")
    A("")
    A("## 8. Thresholds, multiplicity, counterargument")
    th = out["thresholds"]
    A(f"- Closed-form r* table (selected p=0.35/0.50, s=2c/5c): DP>H0={ {p: th['r_star_dp_vs_h0'][p] for p in ('0.35','0.5')} }; DP>K1={ {p: th['r_star_dp_vs_k1'][p] for p in ('0.35','0.5')} }.")
    A(f"- Empirical WS3 ALL crossings (date CI>0 & BH q<=0.05): {out['empirical_crossings']}.")
    mult = ev["multiplicity"]
    A(f"- Multiplicity: tests={mult['n_tests']}, BH<=0.05={mult['n_bh_0_05']}, Holm<=0.05={mult['n_holm_0_05']}, cells={mult['n_cells']}, too_short_cells={mult['n_too_short_cells']}.")
    A(f"- Counterargument: {out['counterargument_verdict']}")
    A(f"- Verdict detail: {out['verdict_detail']}")
    A("")
    A("## 9. Limitations and artifacts")
    A(f"- Limitations: {out['limitations_md']}")
    A(f"- Artifacts: script `research/freebuff_runs/{OUT_PY.name}`, report `research/freebuff_runs/{OUT_MD.name}`, metrics `research/freebuff_runs/{OUT_JSON.name}`, OOS preds `research/freebuff_runs/{OUT_PREDS.name}`.")
    A(f"- Runtime: {out['runtime_s']} s; no SQLite writes, no live orders/API calls, no credential reads, no git commit/push.")
    return "\n".join(L) + "\n"


def append_master_findings(out):
    if not MASTER_FINDINGS.exists():
        return
    try:
        txt = MASTER_FINDINGS.read_text(encoding="utf-8", errors="ignore")
        if "FBQ-710 verified summary" in txt[-30000:]:
            log("MASTER_FINDINGS already contains FBQ-710 summary; skipping append")
            return
    except Exception:
        pass
    cov = out["coverage"]; ps = out["panel_summary"]; ev = out["evaluation"]
    tl = _lookup_tests(ev)
    ws3_ads = []
    for r in R_GRID:
        t = tl.get(("WS3", "ALL", r, "H3_DP_MINUS_H0")) or {}
        ws3_ads.append(f"r={r}:{t.get('delta_dlog')}/{t.get('q_bh')}")
    lines = []
    A = lines.append
    A("")
    A("<!-- FBQ-710 verified summary -->")
    A("## FBQ-710 verified summary (2026-12-26)")
    A(f"1. **Verdict: {out['verdict_label']}** | EDGE={out['EDGE']} | DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']} | confidence={out['confidence']} | K-3 3-stage Bellman DP gate (WS3 ALL, paired ET-date CI>0 & BH q<=0.05): passing_r={out['passing_r']}; DP-H0={ws3_ads}.")
    A(f"2. **Coverage/guardrails:** F3 quote_time_log+results rows={cov['quote_rows']:,} legs={cov['quote_unique_legs']:,} quote_dates={cov['quote_et_dates']} ({cov['date_min']}..{cov['date_max']}), Dec valid settled ticker-sides={cov['dec_valid_settled_ticker_sides']:,}/legs={cov['dec_valid_tickers']:,} over {cov['dec_et_dates']} ET dates; F3 coverage gate={cov['full_f3_coverage_gate']}; K-3 panel n={ps['n']:,} structures={ps['structure_counts']} WS3_dates={ps['structure_dates'].get('WS3')}; ET slate_date joins, Nov28-29/DNP/Out/void/scalar excluded, translated_main_fair_used=0, exact ceil fees, spread<=0.05, zero maker claims (shadow_sim <15 ET dates).")
    A(f"3. **Core frontier:** WS3 r grid paired deltas and CIs in JSON; multiplicity tests={ev['multiplicity']['n_tests']}, BH<=0.05={ev['multiplicity']['n_bh_0_05']}, Holm<=0.05={ev['multiplicity']['n_holm_0_05']}; creative vars={list((ev.get('creative_variables') or {}).keys())} chronological OOS (see JSON); thresholds closed-form r* table in JSON.")
    A(f"4. **Counterargument/dual baseline:** {out['counterargument_verdict']} | F1/F2 NCAAB book_game_contract real-vig only (2023-24 p_model rows=0; F1 test 2024-25, F2 test 2025-26); F3 model-vs-Kalshi-mid Brier skill={out['dual_baseline_F3'].get('ticket_model_vs_kalshi_mid',{}).get('brier_skill_model_vs_market')}.")
    A(f"5. **Artifacts:** `research/freebuff_runs/{OUT_PY.name}`, `research/freebuff_runs/{OUT_JSON.name}`, `research/freebuff_runs/{OUT_MD.name}`, `research/freebuff_runs/{OUT_PREDS.name}`; read-only derived inputs, no intermediate panel dumps kept, no SQLite/live/API/secrets, no git commit/push.")
    with open(MASTER_FINDINGS, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild-panel", action="store_true")
    ap.add_argument("--panel-only", action="store_true")
    ap.add_argument("--keep-work", action="store_true")
    args = ap.parse_args()
    t_all = time.time()
    cov, res_map = coverage_stats()
    df = build_k3_panel(res_map, force_rebuild=args.rebuild_panel)
    ps = panel_summary(df)
    print(json.dumps(ps, indent=1)[:4000])
    if args.panel_only:
        return
    box_map = load_box_prior14d()
    log(f"box prior14d dates available: {len(box_map)}")
    hist_meta, preds_hist = load_hist_folds()
    log(f"historical folds loaded: folds={list(hist_meta['folds'].keys())}")
    ev = evaluate_panel(df, R_GRID, box_map=box_map, mu_theta=True)
    th = threshold_tables()
    log("threshold tables done")
    dual = f3_dual_baseline(df)
    # empirical crossings from WS3 ALL tests
    tl = _lookup_tests(ev)
    emp = {}
    for cname in ("H3_DP_MINUS_H0", "H3_DP_MINUS_K1"):
        for band in ("ALL", "le2c", "3to5c"):
            key = f"{cname}|WS3|{band}"
            rs = [r for r in R_GRID if (lambda t: t and t["delta_ci_date"][0] > 0 and t["q_bh"] <= 0.05)(tl.get(("WS3", band, r, cname)))]
            emp[key] = rs
    th["empirical_crossings"] = emp
    passing_r = []
    for r in R_GRID:
        t0 = tl.get(("WS3", "ALL", r, "H3_DP_MINUS_H0"))
        t1 = tl.get(("WS3", "ALL", r, "H3_DP_MINUS_K1"))
        if t0 and t1 and t0["delta_ci_date"][0] > 0 and t1["delta_ci_date"][0] > 0 and t0["q_bh"] <= 0.05 and t1["q_bh"] <= 0.05:
            passing_r.append(r)
    ws3_n = ps["structure_counts"].get("WS3", 0)
    ws3_dates = ps["structure_dates"].get("WS3", 0)
    if not cov["full_f3_coverage_gate"]:
        verdict_label = "NO EDGE"; EDGE = False; DEPLOYABLE_FIX = False
        verdict_detail = "FAIL-CLOSED: F3 coverage gate failed (<15 ET dates or <23k settled legs)."
    elif ws3_n < 100 or ws3_dates < 3:
        verdict_label = "INCONCLUSIVE"; EDGE = False; DEPLOYABLE_FIX = False
        verdict_detail = "WS3 staggered-wave panel too small for a k=3 DP claim."
    elif passing_r:
        verdict_label = "EDGE"; EDGE = True; DEPLOYABLE_FIX = False
        verdict_detail = ("H3_DP beats both H0_HOLD and H_K1_ONLY on paired E[log W] with 95% ET-date-clustered CI > 0 and BH q<=0.05 "
                          f"at r in {passing_r} on WS3 ALL (conditional exit/hedge log-wealth edge under exact fees; NOT betting-ROI edge, NOT universal policy dominance).")
    else:
        verdict_label = "NO EDGE"; EDGE = False; DEPLOYABLE_FIX = False
        verdict_detail = "No r in grid had H3_DP beat both H0 and H_K1_ONLY with date-cluster 95% CI > 0 and BH q<=0.05 on WS3 ALL; fail-closed NO EDGE."
    # counterargument string
    ca_parts = []
    for r in (2.0, 5.0, 10.0):
        for cname in ("H3_DP_MINUS_H1_006", "H3_DP_MINUS_K2_AFTER_A", "H3_DP_MINUS_H3_SIM", "H3_DP_MINUS_K1"):
            t = tl.get(("WS3", "ALL", r, cname))
            if t:
                ca_parts.append(f"r={r} {cname}={t['delta_dlog']:+.5f} CI{_fmt_ci(t['delta_ci_date'])} q={t['q_bh']:.3f}")
    h1_006 = tl.get(("WS3", "ALL", 5.0, "H1_006_MINUS_H0"))
    counter_verdict = ("; ".join(ca_parts) +
        (f"; H1_h6_MINUS_H0={h1_006['delta_dlog']:+.5f} CI{_fmt_ci(h1_006['delta_ci_date'])} q={h1_006['q_bh']:.3f}" if h1_006 else ""))
    # shadow/maker audit
    shadow_meta = {"available": os.path.exists(SHADOW_SIM)}
    if shadow_meta["available"]:
        try:
            sd = pd.read_parquet(SHADOW_SIM, columns=["slate_date"])
            shadow_meta.update({"rows": int(len(sd)), "et_dates": int(sd.slate_date.nunique()),
                                "date_min": str(sd.slate_date.min()), "date_max": str(sd.slate_date.max())})
        except Exception:
            pass
    maker_audit = {
        "maker_claim_allowed": MAKER_CLAIM_ALLOWED,
        "shadow_sim": shadow_meta,
        "note": "No maker-priced ROI/EDGE claim in this study. maker_fill_simulator.py was not invoked because shadow_sim covers %s ET dates (<15 required for a maker claim). Hedges are priced at real taker NO ask with exact ceil taker fee." % (shadow_meta.get("et_dates", "NA")),
        "calls": 0,
    }
    # preds CSV (required artifact)
    parts = []
    if len(preds_hist):
        parts.append(preds_hist)
    model_cols = np.column_stack([df.model_A.to_numpy(float), df.model_B.to_numpy(float), df.model_C.to_numpy(float)])
    complete = np.isfinite(model_cols).all(axis=1)
    if complete.any():
        f3pred = pd.DataFrame({
            "p_model": model_cols[complete].prod(axis=1),
            "p_market": (df.p_A.to_numpy(float)[complete] * df.p_B.to_numpy(float)[complete] * df.p_C.to_numpy(float)[complete]),
            "outcome": (df.y_A.to_numpy(int)[complete] * df.y_B.to_numpy(int)[complete] * df.y_C.to_numpy(int)[complete]),
            "date": df.sd.astype(str).to_numpy()[complete],
            "gid": df.game_C.astype(str).to_numpy()[complete],
            "split": "F3",
        })
        parts.append(f3pred)
    preds = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["p_model", "p_market", "outcome", "date", "gid", "split"])
    preds = preds[["p_model", "p_market", "outcome", "date", "gid", "split"]]
    out = {
        "study_id": "FBQ-710",
        "parent": "SLQ-077",
        "verdict_label": verdict_label,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "passing_r": passing_r,
        "verdict_detail": verdict_detail,
        "edge_note": "EDGE=True denotes a CONDITIONAL exit/hedge log-wealth improvement vs H0/H_K1 under exact fees on verified staggered-wave F3 states; it is NOT a betting-ROI edge and NOT universal dominance.",
        "confidence": f"coverage gate={cov['full_f3_coverage_gate']}; WS3 n={ws3_n}, WS3_dates={ws3_dates}; BH-sig passing_r={passing_r}; see limitations.",
        "coverage": cov,
        "guardrails": {
            "translated_main_fair_used": 0, "synthetic_ask_roi_claims": False,
            "et_slate_date": "game_start_utc -> America/New_York; no raw UTC [:10] slicing",
            "nov_28_29_excluded": True, "out_dnp_void_scalar_excluded": True,
            "spread_max": SPREAD_MAX, "exact_fee": "ceil(7*p*(1-p))/100 per contract",
            "maker_roi_claim": False, "sqlite_writes": 0, "live_orders_or_rfq": 0,
            "api_calls": 0, "credential_reads": 0, "git_commit_or_push": False,
        },
        "fee_spec": {
            "single_leg_no_taker": "k=q+ceil(7*q*(1-q))/100; b=1-k",
            "cos093a_rfq_exit": "net=floor_to_centicent(C*g - 0.07*C*g*(1-g)); g=pA*pB*pC*(1-h_exit)",
            "h_exit_grid": list(H_GRID), "r_grid": list(R_GRID),
            "spread_bands": "spread_mean=(sp_A+sp_B+sp_C)/3; le2c<=0.0201, 3to5c<=0.0501, gt5c>0.0501; per-leg spread<=0.05",
        },
        "panel_summary": ps,
        "historical_folds": hist_meta,
        "dual_baseline_F3": dual,
        "evaluation": ev,
        "multiplicity": ev["multiplicity"],
        "bootstrap": ev["bootstrap"],
        "thresholds": th,
        "empirical_crossings": emp,
        "counterargument_verdict": counter_verdict,
        "maker_audit": maker_audit,
        "limitations_md": (f"WS3 staggered-wave subset has {ws3_dates} ET dates (too_short<14 flag on WS3 cells) and is a seeded sample, not full enumeration; "
                           "early K-3 legs are drawn from already-settled winners before T_anchor (can span prior ET dates) and K in {4,5,7}; "
                           "H1 RFQ haircut is a stress grid, not live observed RFQ quotes; WS21/SIM sequential policies are restricted to what is executable pregame; "
                           "F1/F2 real-vig usable p_model rows exist only for NCAAB book_game_contract in 2024-25/2025-26 (2023-24 zero); no maker-priced claims."),
        "artifacts": {"script": str(OUT_PY), "report": str(OUT_MD), "metrics": str(OUT_JSON), "preds": str(OUT_PREDS)},
        "runtime_s": round(time.time() - t_all, 2),
    }
    md = build_markdown(out)
    guard_no_overwrite(OUT_MD); guard_no_overwrite(OUT_JSON); guard_no_overwrite(OUT_PREDS)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, separators=(",", ":"), default=str)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    preds.to_csv(OUT_PREDS, index=False)
    append_master_findings(out)
    log(f"wrote JSON={os.path.getsize(OUT_JSON)/1e6:.2f}MB MD={os.path.getsize(OUT_MD)/1e3:.1f}KB preds_rows={len(preds)}; runtime={out['runtime_s']}s")
    if not args.keep_work:
        shutil.rmtree(WORK, ignore_errors=True)
        log("removed intermediate work dir")


if __name__ == "__main__":
    main()
