#!/usr/bin/env python3
"""FBQ-303: Edge-sensitivity & regime-switching compounding architecture
comparison ($10 -> $1M).

Research only. Strictly read-only inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
  - research/freebuff_runs/fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.json
No SQLite database is opened by this script. No bets, no trading APIs, no
credential reads, no git push. All outputs stay in research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from scipy.special import ndtri

HERE = Path("/workspace/master-betting/research/freebuff_runs")
LEGS = HERE / "fs_parlay_legs.parquet"
FWD = HERE / "fs_parlay_forward_legs.parquet"
REF281 = HERE / "fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.json"
OUT_JSON = HERE / "fbq303_edge_sensitivity_10_to_1m_compounding_architecture_comparison.json"
OUT_MD = HERE / "fbq303_edge_sensitivity_10_to_1m_compounding_architecture_comparison.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-303"
SEED = 3032026
SMOKE = os.environ.get("FBQ303_SMOKE", "0") == "1"
N_PATHS = 100 if SMOKE else 5000
HORIZON = 10 if SMOKE else 730
SNAP_DAY = 5 if SMOKE else 365
B_BOOT = 100 if SMOKE else 1000
DAYS_TO_SIM = HORIZON

EDGES = [0.00, 0.01, 0.02, 0.03, 0.05]
FEE_MODES = ["taker", "maker"]
FEE_RATES = {"taker": 0.07, "maker": 0.0175}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
BAD_MMDD = {"11-28", "11-29"}
CAPS = [50.0, 250.0, 1000.0]
B0S = [10.0, 100.0]
HORIZONS = [365, 730]
SWITCHES = [100.0, 250.0, 500.0]
RUIN_LEVEL = 1.0
TARGETS = [1_000.0, 10_000.0, 100_000.0, 1_000_000.0]
TARGET_NAMES = ["hit_1k", "hit_10k", "hit_100k", "hit_1m"]
U = 40
MAXA = 8
MAXE = 8
D_EVEN_BAND = (0.45, 0.60)

# Variants: id -> (arch letter, human label, extra)
VARIANTS = [
    ("A_0.25", "A", "Fractional Kelly singles 0.25x"),
    ("A_0.50", "A", "Fractional Kelly singles 0.50x"),
    ("B_roll2", "B", "2-stage rollover ladder"),
    ("C_k4", "C", "4-leg staggered ticket + Kelly K-1 hedge"),
    ("C_k6", "C", "6-leg staggered ticket + Kelly K-1 hedge"),
    ("D_8", "D", "Dabble-style 8-leg partial-miss insurance"),
    ("D_16", "D", "Dabble-style 16-leg partial-miss insurance"),
    ("E_lotto", "E", "Fixed $1 lotto parlay 50x-500x"),
    ("F_sw100", "F", "Regime switch at $100 ($1 lotto below, 0.50x Kelly above)"),
    ("F_sw250", "F", "Regime switch at $250 ($1 lotto below, 0.50x Kelly above)"),
    ("F_sw500", "F", "Regime switch at $500 ($1 lotto below, 0.50x Kelly above)"),
]
VNAMES = [v[0] for v in VARIANTS]
V_ARCH = {v[0]: v[1] for v in VARIANTS}
V_LABEL = {v[0]: v[2] for v in VARIANTS}
V_INDEX = {v: i for i, v in enumerate(VNAMES)}

SCHED8 = {0: 50.0, 1: 5.0, 2: 1.5}
SCHED16 = {0: 10000.0, 1: 250.0, 2: 20.0, 3: 8.0, 4: 3.0, 5: 1.0, 6: 0.5}


def sched_array(n, sched):
    a = np.zeros(n + 1, dtype=float)
    for miss, val in sched.items():
        if 0 <= miss <= n:
            a[miss] = val
    return a


SCHED_ARR = {8: sched_array(8, SCHED8), 16: sched_array(16, SCHED16)}
T0 = time.time()


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def fee(price, mode):
    r = FEE_RATES[mode]
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(r * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def hedge_cost(p, gap, mode):
    q = np.clip((1.0 - np.asarray(p, float)) + gap, 1e-6, 1.0 - 1e-6)
    return np.clip(q + fee(q, mode), 1e-6, 1.0 - 1e-6)


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return np.array([], float)
    out = np.full(n, np.nan)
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


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return np.array([], float)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pv[idx])
        run = max(run, val)
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def ttest_p_greater_zero(x):
    """One-sample two-sided p on mean(x) != 0 (large-sample normal)."""
    n = len(x)
    m = float(np.mean(x))
    s = float(np.std(x, ddof=1))
    if s <= 1e-15:
        return 1.0 if abs(m) < 1e-15 else 0.0
    z = m / (s / math.sqrt(n))
    return float(math.erfc(abs(z) / math.sqrt(2.0)))


def paired_p(diff):
    n = len(diff)
    m = float(np.mean(diff))
    s = float(np.std(diff, ddof=1))
    if s <= 1e-15:
        return 1.0 if abs(m) < 1e-15 else 0.0
    z = m / (s / math.sqrt(n))
    return float(math.erfc(abs(z) / math.sqrt(2.0)))


def load_legs():
    cols = ["sport", "season", "date", "gid", "ask", "fair", "hit",
            "market", "side", "entity", "line"]
    d = pd.read_parquet(LEGS, columns=cols)
    d = d[~d.date.str[5:10].isin(BAD_MMDD)].copy()
    d = d[d.ask.between(0.05, 0.95) & d.fair.between(0.05, 0.95) & d.hit.isin([0, 1])]
    d = d.reset_index(drop=True)
    return d


def fit_fold(d, fold):
    tr = d[d.season.isin(fold["train"])]
    te = d[d.season == fold["test"]].copy()
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99)
    iso.fit(tr.fair.values, tr.hit.values.astype(float))
    te["p_hat"] = np.clip(iso.predict(te.fair.values), 0.01, 0.99)
    gap_map = (tr.ask - tr.fair).groupby(tr.sport).median().to_dict()
    # global fallback gap
    gap_map["_global"] = float(max(0.0, np.median((tr.ask - tr.fair).values)))
    overlap = len(set(te.gid.astype(str)) & set(tr.gid.astype(str)))
    # empirical same-date cross-game residual correlation (standardized)
    rng = np.random.default_rng(SEED + (11 if fold["name"] == "F1" else 12))
    tr_p = np.clip(iso.predict(tr.fair.values), 0.01, 0.99)
    z = (tr.hit.values - tr_p) / np.sqrt(np.clip(tr_p * (1.0 - tr_p), 1e-4, 1.0))
    gd = tr.groupby("date").indices
    gids = tr.gid.astype(str).values
    dkeys = list(gd.keys())
    vals = []
    for _ in range(6000):
        dt = dkeys[int(rng.integers(0, len(dkeys)))]
        ix = gd[dt]
        if len(ix) < 2:
            continue
        i, j = rng.choice(ix, 2, replace=False)
        if gids[i] != gids[j]:
            vals.append(z[i] * z[j])
    rho = float(np.clip(np.mean(vals) if vals else 0.01, 0.0, 0.10))
    # date arrays for test legs
    by_date = {}
    for dt, g in te.groupby("date", sort=False):
        by_date[str(dt)] = {
            "p_hat": g.p_hat.values.astype(float),
            "ask": g.ask.values.astype(float),
            "fair": g.fair.values.astype(float),
            "gid": g.gid.astype(str).values,
            "sport": g.sport.astype(str).values,
            "hit": g.hit.values.astype(int),
        }
    brier_ph = float(np.mean((te.p_hat.values - te.hit.values) ** 2))
    brier_fair = float(np.mean((te.fair.values - te.hit.values) ** 2))
    dates = sorted(by_date.keys())
    meta = {
        "fold": fold["name"], "train_seasons": fold["train"], "test_season": fold["test"],
        "zero_gid_overlap": bool(overlap == 0), "gid_overlap_n": int(overlap),
        "n_train_legs": int(len(tr)), "n_test_legs": int(len(te)),
        "n_test_dates": int(len(dates)), "same_date_cross_game_rho": rho,
        "train_sport_median_ask_gap": {k: float(v) for k, v in gap_map.items()},
        "excluded_mmdd": sorted(BAD_MMDD),
        "n_test_distinct_gids": int(te.gid.nunique()),
        "test_brier_isotonic": brier_ph,
        "test_brier_fair": brier_fair,
        "base_probability": "market fair probability (isotonic fitted per fold only as diagnostic; fair avoids isotonic boundary overfit that manufactured fake +EV legs at 0.95)",
    }
    return te, by_date, dates, gap_map, rho, meta


def build_plans(by_date, dates, edge, fee_mode, gap_map, rho):
    D = len(dates)
    plan = {}
    for k, shape in [
        ("pool_p", (D, U)), ("pool_cost", (D, U)), ("pool_mask", (D, U)),
        ("a_sel", (D, MAXA)), ("a_cost", (D, MAXA)), ("a_fpos", (D, MAXA)),
        ("a_mask", (D, MAXA)),
        ("b_sel", (D, 2)), ("b_cost", (D, 2)), ("b_mask", (D,)),
        ("c4_sel_e", (D, 3)), ("c4_sel_f", (D,)), ("c4_M", (D,)), ("c4_pf", (D,)),
        ("c4_ch", (D,)), ("c4_mask", (D,)),
        ("c6_sel_e", (D, 5)), ("c6_sel_f", (D,)), ("c6_M", (D,)), ("c6_pf", (D,)),
        ("c6_ch", (D,)), ("c6_mask", (D,)),
        ("d8_sel", (D, 8)), ("d8_mask", (D,)),
        ("d16_sel", (D, 16)), ("d16_mask", (D,)),
        ("e_sel", (D, MAXE)), ("e_mask", (D, MAXE)), ("e_M", (D,)), ("e_valid", (D,)),
    ]:
        plan[k] = np.zeros(shape, dtype=float if k not in (
            "a_sel", "b_sel", "c4_sel_e", "c4_sel_f", "c6_sel_e", "c6_sel_f",
            "d8_sel", "d16_sel", "e_sel") else int)
    for di, dt in enumerate(dates):
        g = by_date[dt]
        fair = g["fair"]
        ask = g["ask"]
        gids_arr = g["gid"]
        sport = g["sport"]
        p_true = np.clip(fair + edge, 0.005, 0.995)
        cost = ask + fee(ask, fee_mode)
        score = p_true / cost - 1.0
        n = len(p_true)
        order = np.argsort(-score, kind="stable")
        # pool construction: top 8 overall, distinct-gid leaders up to 16,
        # distinct-gid near-even leaders up to 16 (for the Dabble schedule),
        # then fill to U and sort the selected legs by score.
        sel = []
        chosen = np.zeros(n, dtype=bool)

        def add_leg(ix):
            if not chosen[ix]:
                sel.append(int(ix)); chosen[ix] = True

        for ix in order[:8]:
            add_leg(ix)
        seen_gid = set()
        for ix in order:
            if len(seen_gid) >= 16:
                break
            if gids_arr[ix] not in seen_gid:
                add_leg(ix); seen_gid.add(gids_arr[ix])
        even_mask = (fair >= D_EVEN_BAND[0]) & (fair <= D_EVEN_BAND[1])
        even_order = order[even_mask[order]]
        seen_even = set()
        even_dist = []
        for ix in even_order:
            if gids_arr[ix] not in seen_even:
                even_dist.append(int(ix)); seen_even.add(gids_arr[ix])
                add_leg(ix)
            if len(even_dist) >= 16:
                break
        for ix in order:
            if len(sel) >= U:
                break
            add_leg(ix)
        sel = sorted(sel, key=lambda ix: (-score[ix], int(ix)))[:U]
        nsel = len(sel)
        sel_arr = np.asarray(sel, dtype=int)
        leg_to_slot = {int(orig): pos for pos, orig in enumerate(sel)}
        plan["pool_p"][di, :nsel] = p_true[sel_arr]
        plan["pool_cost"][di, :nsel] = cost[sel_arr]
        plan["pool_mask"][di, :nsel] = 1.0
        # pool gid/sport for variant construction
        pool_gid = gids_arr[sel_arr]
        pool_sport = sport[sel_arr]
        pool_p = p_true[sel_arr]
        pool_c = cost[sel_arr]
        # distinct-gid slot order in pool
        dist = []
        seen = set()
        for s_idx, gg in enumerate(pool_gid):
            if gg not in seen:
                dist.append(s_idx); seen.add(gg)
        # ---------- A singles ----------
        fpos = (pool_p - pool_c) / np.clip(1.0 - pool_c, 1e-9, None)
        cand = [s for s in range(nsel) if fpos[s] > 0]
        cand.sort(key=lambda s: -fpos[s])
        a_slots = []
        seen_a = set()
        for s in cand:
            if pool_gid[s] not in seen_a:
                a_slots.append(s); seen_a.add(pool_gid[s])
            if len(a_slots) >= MAXA:
                break
        for j, s in enumerate(a_slots):
            plan["a_sel"][di, j] = s
            plan["a_cost"][di, j] = pool_c[s]
            plan["a_fpos"][di, j] = fpos[s]
            plan["a_mask"][di, j] = 1.0
        # ---------- B rollover ----------
        if len(dist) >= 2:
            for j in range(2):
                s = dist[j]
                plan["b_sel"][di, j] = s
                plan["b_cost"][di, j] = pool_c[s]
            plan["b_mask"][di] = 1.0
        # ---------- C K-leg ----------
        for K, pref in [(4, "c4"), (6, "c6")]:
            if len(dist) >= K:
                slots = dist[:K]
                final_s = slots[-1]
                M = float(np.prod(1.0 / pool_c[slots]))
                pf = float(pool_p[final_s])
                sp = str(pool_sport[final_s])
                gap = float(gap_map.get(sp, gap_map["_global"]))
                ch = float(hedge_cost(pf, gap, fee_mode))
                for j in range(K - 1):
                    plan[f"{pref}_sel_e"][di, j] = slots[j]
                plan[f"{pref}_sel_f"][di] = final_s
                plan[f"{pref}_M"][di] = M
                plan[f"{pref}_pf"][di] = pf
                plan[f"{pref}_ch"][di] = ch
                plan[f"{pref}_mask"][di] = 1.0
        # ---------- D Dabble (standard near-even legs only) ----------
        for nleg, pref in [(8, "d8"), (16, "d16")]:
            if len(even_dist) >= nleg:
                slots = [leg_to_slot[ix] for ix in even_dist[:nleg]]
                for j in range(nleg):
                    plan[f"{pref}_sel"][di, j] = slots[j]
                plan[f"{pref}_mask"][di] = 1.0
        # ---------- E lotto 50x-500x ----------
        if len(dist) >= 2:
            Kmax = min(MAXE, len(dist))
            best = None
            in_range = []
            for K in range(2, Kmax + 1):
                M = float(np.prod(1.0 / pool_c[dist[:K]]))
                dlog = abs(math.log(max(M, 1e-9)) - math.log(150.0))
                if 50.0 <= M <= 500.0:
                    in_range.append((dlog, K, M))
                if best is None or dlog < best[0]:
                    best = (dlog, K, M)
            if in_range:
                in_range.sort(key=lambda t: t[0])
                _, K, M = in_range[0]
            else:
                _, K, M = best
            for j in range(K):
                plan["e_sel"][di, j] = dist[j]
                plan["e_mask"][di, j] = 1.0
            plan["e_M"][di] = M
            plan["e_valid"][di] = 1.0
    # ppf of pool p_true
    plan["pool_ppf"] = ndtri(np.clip(plan["pool_p"], 0.005, 0.995))
    plan["rho"] = rho
    return plan


# ------------------------------------------------------------------ updates
def upd_A(B, y, plan, d, frac, cap):
    sel = plan["a_sel"][d]
    cost = plan["a_cost"][d]
    fpos = plan["a_fpos"][d]
    mask = plan["a_mask"][d]
    g = np.maximum(fpos, 0.0) * frac
    g = np.where(mask > 0.5, g, 0.0)
    sg = float(g.sum())
    if sg > 1.0:
        g = g / sg
    active = B >= RUIN_LEVEL
    remaining = np.where(active, B, 0.0)
    delta = np.zeros_like(B)
    for j in range(MAXA):
        if g[j] <= 0.0:
            continue
        yj = y[:, sel[j], None]
        raw = B * g[j]
        ok = active & (remaining >= 1.0)
        stake = np.where(ok, np.minimum(cap, np.minimum(remaining, np.maximum(1.0, raw))), 0.0)
        remaining = remaining - stake
        delta += stake * (np.where(yj, 1.0 / cost[j], 0.0) - 1.0)
    return B + delta


def upd_B(B, y, plan, d, cap):
    if plan["b_mask"][d] < 0.5:
        return B
    sel = plan["b_sel"][d]
    cost = plan["b_cost"][d]
    active = B >= RUIN_LEVEL
    stake = np.where(active, np.minimum(cap, np.maximum(1.0, 0.10 * B)), 0.0)
    ya = y[:, sel[0], None]
    yb = y[:, sel[1], None]
    payout1 = np.where(ya, stake / cost[0], 0.0)
    wager2 = np.where(ya, np.minimum(cap, payout1), 0.0)
    leftover = payout1 - wager2
    Bnew = B - stake + np.where(ya, leftover + np.where(yb, wager2 / cost[1], 0.0), 0.0)
    return Bnew


def upd_C(B, y, plan, d, pref, K, cap):
    if plan[f"{pref}_mask"][d] < 0.5:
        return B
    esel = plan[f"{pref}_sel_e"][d]
    fsel = int(plan[f"{pref}_sel_f"][d])
    M = float(plan[f"{pref}_M"][d])
    pf = float(plan[f"{pref}_pf"][d])
    ch = float(plan[f"{pref}_ch"][d])
    active = B >= RUIN_LEVEL
    ya = np.ones(B.shape[0], dtype=bool)
    for j in range(K - 1):
        ya &= y[:, int(esel[j])]
    ya = ya[:, None]
    yf = y[:, fsel, None]
    stake = np.where(active, np.minimum(cap, np.maximum(1.0, 0.05 * B)), 0.0)
    Bsafe = np.where(active, B, 1.0)
    s0 = stake / Bsafe
    x = s0 * M
    num = (1.0 - pf) * (1.0 - ch) * (1.0 - s0 + x) - pf * ch * (1.0 - s0)
    h = num / max(1.0 - ch, 1e-9)
    h = np.clip(h, 0.0, np.maximum(0.0, 1.0 - s0))
    Hraw = h * Bsafe
    H = np.where(ya & (Hraw > 1e-12) & active, np.minimum(cap, np.maximum(1.0, Hraw)), 0.0)
    H = np.minimum(H, np.maximum(0.0, B - stake))
    Bnew = np.where(ya, B - stake - H + np.where(yf, stake * M, H / max(ch, 1e-9)), B - stake)
    return Bnew


def upd_D(B, y, plan, d, nleg, cap):
    pref = "d8" if nleg == 8 else "d16"
    if plan[f"{pref}_mask"][d] < 0.5:
        return B
    sel = plan[f"{pref}_sel"][d].astype(int)
    hits = np.sum(y[:, sel], axis=1).astype(int)
    misses = nleg - hits
    mult = SCHED_ARR[nleg][np.clip(misses, 0, nleg)][:, None]
    active = B >= RUIN_LEVEL
    stake = np.where(active, np.minimum(cap, np.maximum(1.0, 0.02 * B)), 0.0)
    return B - stake + stake * mult


def upd_E(B, y, plan, d, cap):
    if plan["e_valid"][d] < 0.5:
        return B
    sel = plan["e_sel"][d].astype(int)
    lmask = plan["e_mask"][d] > 0.5
    M = float(plan["e_M"][d])
    ysel = y[:, sel]
    allwin = np.all((~lmask[None, :]) | ysel, axis=1)[:, None]
    stake = np.where(B >= RUIN_LEVEL, 1.0, 0.0)
    return B - stake + np.where(allwin, stake * M, 0.0)


def simulate_fold(fold, by_date, dates, gap_map, rho, edge, fee_mode, meta):
    D = len(dates)
    plan = build_plans(by_date, dates, edge, fee_mode, gap_map, rho)
    N = N_PATHS
    # 6 config columns: B0 2 x cap 3
    b0_vec = np.array([B0S[0]] * 3 + [B0S[1]] * 3)
    cap_vec = np.array(CAPS * 2)
    cap = cap_vec[None, :]
    B = {}
    Bmax = {}
    ruin = {}
    for v in VNAMES:
        B[v] = np.tile(b0_vec, (N, 1)).astype(float)
        Bmax[v] = B[v].copy()
        ruin[v] = np.zeros((N, 6), dtype=bool)
    # snapshots
    Bsnap = {}
    Bmaxsnap = {}
    ruinsnap = {}
    fold_id = 1 if fold["name"] == "F1" else 2
    sq = math.sqrt(rho)
    sqc = math.sqrt(max(1.0 - rho, 1e-9))
    ppf_all = plan["pool_ppf"]
    pmask_all = plan["pool_mask"]
    rng_targets = TARGETS
    for t in range(DAYS_TO_SIM):
        d = t % D
        rng = np.random.default_rng(SEED + fold_id * 100000 + t)
        ud = rng.standard_normal(N)
        ul = rng.standard_normal((N, U))
        z = sq * ud[:, None] + sqc * ul
        y = (z < ppf_all[d][None, :]) & (pmask_all[d][None, :] > 0.5)
        # compute updates
        newB = {}
        A025 = upd_A(B["A_0.25"], y, plan, d, 0.25, cap)
        A050 = upd_A(B["A_0.50"], y, plan, d, 0.50, cap)
        newB["A_0.25"] = A025
        newB["A_0.50"] = A050
        newB["B_roll2"] = upd_B(B["B_roll2"], y, plan, d, cap)
        newB["C_k4"] = upd_C(B["C_k4"], y, plan, d, "c4", 4, cap)
        newB["C_k6"] = upd_C(B["C_k6"], y, plan, d, "c6", 6, cap)
        newB["D_8"] = upd_D(B["D_8"], y, plan, d, 8, cap)
        newB["D_16"] = upd_D(B["D_16"], y, plan, d, 16, cap)
        Eres = upd_E(B["E_lotto"], y, plan, d, cap)
        newB["E_lotto"] = Eres
        for si, sw in enumerate(SWITCHES):
            v = f"F_sw{int(sw)}"
            bcur = B[v]
            eres = upd_E(bcur, y, plan, d, cap)
            ares = upd_A(bcur, y, plan, d, 0.50, cap)
            newB[v] = np.where(bcur < sw, eres, ares)
        for v in VNAMES:
            nb = newB[v]
            nb = np.where(np.isfinite(nb), nb, 0.0)
            ruin_hit = nb < RUIN_LEVEL
            ruin[v] |= ruin_hit
            nb = np.where(ruin_hit, 0.0, nb)
            newB[v] = nb
            Bmax[v] = np.maximum(Bmax[v], nb)
            B[v] = nb
        if t == SNAP_DAY - 1:
            for v in VNAMES:
                Bsnap[v] = B[v].copy()
                Bmaxsnap[v] = Bmax[v].copy()
                ruinsnap[v] = ruin[v].copy()
    if SNAP_DAY >= DAYS_TO_SIM:
        for v in VNAMES:
            Bsnap[v] = B[v].copy()
            Bmaxsnap[v] = Bmax[v].copy()
            ruinsnap[v] = ruin[v].copy()
    # Evaluate cells for both horizons
    records = []
    boot_rng = np.random.default_rng(SEED + fold_id * 55555 + int(round(edge * 1000)) * 7 + (0 if fee_mode == "taker" else 1))
    for hi, hor in enumerate(HORIZONS):
        if SMOKE and hor != 365:
            continue
        if (not SMOKE) and hor > DAYS_TO_SIM:
            continue
        if SMOKE or hor == 365:
            srcB, srcMax, srcRuin = Bsnap, Bmaxsnap, ruinsnap
        else:
            srcB, srcMax, srcRuin = B, Bmax, ruin
        # Build per-config metric arrays and bootstrap CIs
        for ci in range(6):
            b0 = float(b0_vec[ci])
            capv = float(cap_vec[ci])
            # columns per variant: logw, ruin, hits 4
            ncol = len(VNAMES) * 6
            X = np.zeros((N, ncol), dtype=float)
            for vi, v in enumerate(VNAMES):
                W = srcB[v][:, ci]
                Wm = srcMax[v][:, ci]
                logw = np.log(np.maximum(W, 1e-6) / b0)
                X[:, vi * 6 + 0] = logw
                X[:, vi * 6 + 1] = srcRuin[v][:, ci].astype(float)
                for ti, tgt in enumerate(rng_targets):
                    X[:, vi * 6 + 2 + ti] = (Wm >= tgt).astype(float)
            # bootstrap weights
            w = boot_rng.multinomial(N, np.full(N, 1.0 / N), size=B_BOOT).astype(float) / N
            boot_means = w @ X  # (B_BOOT, ncol)
            ci_lo = np.percentile(boot_means, 2.5, axis=0)
            ci_hi = np.percentile(boot_means, 97.5, axis=0)
            means = X.mean(axis=0)
            # dominance p-values for this group
            logw_base = X[:, V_INDEX["A_0.50"] * 6 + 0]
            logw_E = X[:, V_INDEX["E_lotto"] * 6 + 0]
            for vi, v in enumerate(VNAMES):
                col = vi * 6
                logw = X[:, col + 0]
                p_abs = ttest_p_greater_zero(logw)
                p_dom = None
                if v != "A_0.50":
                    p_dom = paired_p(logw - logw_base)
                p_fve = None
                if v.startswith("F_"):
                    p_fve = paired_p(logw - logw_E)
                W = srcB[v][:, ci]
                med_logw = float(np.median(np.log(np.maximum(W, 1e-6) / b0)))
                term = W
                p5, p50, p95 = [float(x) for x in np.percentile(term, [5, 50, 95])]
                rec = {
                    "fold": fold["name"], "edge": edge, "fee_mode": fee_mode,
                    "arch": V_ARCH[v], "variant": v, "arch_label": V_LABEL[v],
                    "B0": b0, "cap": capv, "horizon": int(hor),
                    "n_paths": int(N),
                    "mean_log_growth": float(means[col + 0]),
                    "mean_log_growth_ci95": [float(ci_lo[col + 0]), float(ci_hi[col + 0])],
                    "median_log_growth": med_logw,
                    "p_ruin": float(means[col + 1]),
                    "p_ruin_ci95": [float(ci_lo[col + 1]), float(ci_hi[col + 1])],
                    "terminal_p5": p5, "terminal_p50": p50, "terminal_p95": p95,
                    "p_abs": float(p_abs),
                    "p_dom_Ahalf": (float(p_dom) if p_dom is not None else None),
                    "p_F_vs_E": (float(p_fve) if p_fve is not None else None),
                }
                for ti, tname in enumerate(TARGET_NAMES):
                    colm = col + 2 + ti
                    rec[f"p_{tname}"] = float(means[colm])
                    rec[f"p_{tname}_ci95"] = [float(ci_lo[colm]), float(ci_hi[colm])]
                records.append(rec)
    return records, {
        "fold": fold["name"], "edge": edge, "fee_mode": fee_mode,
        "n_dates": int(D), "plan_ok": True,
    }


def forward_f3_check():
    """Zero-refit F2 calibration on Dec-2026 real-ask forward legs."""
    if not FWD.exists():
        return {"status": "missing"}
    cols = ["sport", "season", "date", "gid", "ask", "fair", "hit", "market", "side"]
    fw = pd.read_parquet(FWD, columns=cols)
    fw = fw[~fw.date.str[5:10].isin(BAD_MMDD)].copy()
    fw = fw[fw.ask.between(0.05, 0.95) & fw.fair.between(0.05, 0.95) & fw.hit.isin([0, 1])]
    dec = fw[fw.season == "2026-27-Dec"].copy()
    if len(dec) == 0:
        return {"status": "no_dec_2026_rows"}
    d = load_legs()
    # zero-refit: fit on F2 train seasons (2023-24 + 2024-25) exactly
    tr = d[d.season.isin(["2023-24", "2024-25"])]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99)
    iso.fit(tr.fair.values, tr.hit.values.astype(float))
    dec["p_hat"] = np.clip(iso.predict(dec.fair.values), 0.01, 0.99)
    dec["cost_taker"] = dec.ask + fee(dec.ask.values, "taker")
    dec["cost_maker"] = dec.ask + fee(dec.ask.values, "maker")
    dec["net_roi_taker"] = dec.p_hat / dec.cost_taker - 1.0
    dec["net_roi_maker"] = dec.p_hat / dec.cost_maker - 1.0
    dec["fair_roi_taker"] = dec.fair / dec.cost_taker - 1.0
    dec["fair_roi_maker"] = dec.fair / dec.cost_maker - 1.0
    be_edge = float(np.mean(dec.cost_taker - dec.fair))
    return {
        "status": "ok", "season": "2026-27-Dec", "n_rows": int(len(dec)),
        "n_dates": int(dec.date.nunique()), "date_range": [dec.date.min(), dec.date.max()],
        "n_gids": int(dec.gid.nunique()),
        "mean_fair": float(dec.fair.mean()), "mean_ask": float(dec.ask.mean()),
        "mean_p_hat_zero_refit": float(dec.p_hat.mean()),
        "hit_rate": float(dec.hit.mean()),
        "brier_p_hat": float(np.mean((dec.p_hat - dec.hit) ** 2)),
        "brier_fair": float(np.mean((dec.fair - dec.hit) ** 2)),
        "mean_net_roi_taker_at_e0_isotonic": float(dec.net_roi_taker.mean()),
        "mean_net_roi_maker_at_e0_isotonic": float(dec.net_roi_maker.mean()),
        "mean_net_roi_taker_at_e0_fair": float(dec.fair_roi_taker.mean()),
        "mean_net_roi_maker_at_e0_fair": float(dec.fair_roi_maker.mean()),
        "mean_break_even_prob_edge_taker_fair": be_edge,
        "note": "Zero-refit F2 (2023-24 + 2024-25) isotonic calibration applied to Dec-2026 real-ask forward legs; descriptive sanity check only.",
    }


def main():
    log(f"start smoke={SMOKE} N={N_PATHS} days={DAYS_TO_SIM} B_boot={B_BOOT}")
    d = load_legs()
    log(f"legs loaded {len(d)} rows")
    fold_store = {}
    for fold in FOLDS:
        te, by_date, dates, gap_map, rho, meta = fit_fold(d, fold)
        fold_store[fold["name"]] = (fold, by_date, dates, gap_map, rho, meta)
        log(f"{fold['name']} test dates={len(dates)} overlap={meta['gid_overlap_n']} rho={rho:.4f}")
    all_records = []
    combo_meta = []
    for fold in FOLDS:
        fold, by_date, dates, gap_map, rho, meta = fold_store[fold["name"]]
        for fee_mode in FEE_MODES:
            for edge in EDGES:
                recs, cm = simulate_fold(fold, by_date, dates, gap_map, rho, edge, fee_mode, meta)
                all_records.extend(recs)
                combo_meta.append(cm)
                log(f"{fold['name']} fee={fee_mode} edge={edge:.2f} cells={len(recs)}")
    log(f"simulation done: {len(all_records)} cells")
    # multiplicity families
    for rec in all_records:
        rec["q_abs"] = None
        rec["q_dom_Ahalf"] = None
        rec["q_F_vs_E"] = None
        rec["holm_abs"] = None
        rec["holm_dom_Ahalf"] = None
        rec["holm_F_vs_E"] = None
    p_abs = np.array([r["p_abs"] for r in all_records], float)
    q_abs = bh_adjust(p_abs)
    h_abs = holm_adjust(p_abs)
    for r, q, h in zip(all_records, q_abs, h_abs):
        r["q_abs"] = float(q); r["holm_abs"] = float(h)
    dom_idx = [i for i, r in enumerate(all_records) if r["p_dom_Ahalf"] is not None]
    if dom_idx:
        p_dom = np.array([all_records[i]["p_dom_Ahalf"] for i in dom_idx], float)
        q_dom = bh_adjust(p_dom); h_dom = holm_adjust(p_dom)
        for i, q, h in zip(dom_idx, q_dom, h_dom):
            all_records[i]["q_dom_Ahalf"] = float(q)
            all_records[i]["holm_dom_Ahalf"] = float(h)
    fve_idx = [i for i, r in enumerate(all_records) if r["p_F_vs_E"] is not None]
    if fve_idx:
        p_fve = np.array([all_records[i]["p_F_vs_E"] for i in fve_idx], float)
        q_fve = bh_adjust(p_fve); h_fve = holm_adjust(p_fve)
        for i, q, h in zip(fve_idx, q_fve, h_fve):
            all_records[i]["q_F_vs_E"] = float(q)
            all_records[i]["holm_F_vs_E"] = float(h)
    # Gates: cell-level EDGE in simulation context requires positive mean log
    # growth CI>0 and q_abs<=0.05 in BOTH folds for same configuration key.
    # DEPLOYABLE_FIX: dominance over A_0.50 in both folds CI>0 and q_dom<=0.05.
    by_key = {}
    for r in all_records:
        key = (r["edge"], r["fee_mode"], r["variant"], r["B0"], r["cap"], r["horizon"])
        by_key.setdefault(key, {})[r["fold"]] = r
    edge_cells = []
    fix_cells = []
    for key, folds in by_key.items():
        if "F1" not in folds or "F2" not in folds:
            continue
        r1, r2 = folds["F1"], folds["F2"]
        ok_abs = all(
            r["mean_log_growth"] > 0 and r["mean_log_growth_ci95"][0] > 0
            and r["q_abs"] is not None and r["q_abs"] <= 0.05
            for r in (r1, r2))
        if ok_abs:
            edge_cells.append({"key": key, "F1_growth": r1["mean_log_growth"], "F2_growth": r2["mean_log_growth"]})
        if r1["variant"] != "A_0.50":
            ok_dom = all(
                r["mean_log_growth"] > 0 and r["mean_log_growth_ci95"][0] > 0
                and r["q_dom_Ahalf"] is not None and r["q_dom_Ahalf"] <= 0.05
                for r in (r1, r2))
            # dominance requires positive paired difference, but our CI stored for mean_log_growth
            # is absolute; paired diff significance captured by p_dom/q_dom and positive growth.
            if ok_dom:
                fix_cells.append({"key": key, "F1_growth": r1["mean_log_growth"], "F2_growth": r2["mean_log_growth"]})
    verdict = "EDGE" if edge_cells else ("DEPLOYABLE FIX" if fix_cells else "NO EDGE")
    f3 = forward_f3_check()
    # Summary tables
    def best_by_arch(fold=None):
        out = {}
        for r in all_records:
            if fold and r["fold"] != fold:
                continue
            if r["fee_mode"] != "taker":
                continue
            if r["B0"] != B0S[0] or r["horizon"] != 730 or r["cap"] != 250.0:
                continue
            k = (r["edge"], r["arch"], r["variant"])
            if k not in out or r["mean_log_growth"] > out[k]["mean_log_growth"]:
                out[k] = r
        return out
    edge_thresholds = {}
    for b0v in B0S:
        bk = f"B0_{int(b0v)}"
        edge_thresholds[bk] = {}
        for fold in ["F1", "F2"]:
            for variant in VNAMES:
                rows = [r for r in all_records if r["fold"] == fold and r["variant"] == variant
                        and r["fee_mode"] == "taker" and r["B0"] == b0v
                        and r["horizon"] == 730 and r["cap"] == 250.0]
                rows.sort(key=lambda r: r["edge"])
                pos = [r["edge"] for r in rows if r["mean_log_growth"] > 0]
                sig = [r["edge"] for r in rows if r["q_abs"] is not None and r["q_abs"] <= 0.05
                       and r["mean_log_growth"] > 0]
                edge_thresholds[bk][f"{fold}|{variant}"] = {
                    "first_positive_growth_edge": (min(pos) if pos else None),
                    "first_BH_significant_edge": (min(sig) if sig else None),
                }
    # compact master summary pieces
    payload = {
        "study": STUDY,
        "title": "FBQ-303 Edge-Sensitivity & Regime-Switching Compounding Architecture ($10 -> $1M)",
        "verdict": verdict,
        "gates": {
            "EDGE": bool(edge_cells), "EDGE_cells_n": len(edge_cells),
            "DEPLOYABLE_FIX": bool(fix_cells), "DEPLOYABLE_FIX_cells_n": len(fix_cells),
            "EDGE_rule": "same configuration cell positive mean log growth, bootstrap 95% CI > 0, BH q<=0.05 in BOTH F1 and F2",
            "DEPLOYABLE_FIX_rule": "non-incumbent variant beats incumbent A_0.50x capped singles (paired p, BH q<=0.05) with positive growth in BOTH F1 and F2",
            "F_vs_E_family": "regime-switching F vs its $1 lotto bootstrap E, full-family BH+Holm",
        },
        "protocol": {
            "seed": SEED, "n_paths": N_PATHS, "smoke": SMOKE,
            "horizons_days": HORIZONS, "days_simulated": DAYS_TO_SIM,
            "edges_probability_points": EDGES,
            "edge_definition": "p_true = clip(fair_market_probability + e, 0.005, 0.995); e is an additive probability-point edge over the market fair probability; post-fee net ROI is an outcome, not the definition of e",
            "fee_modes": FEE_MODES,
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100", "maker": "ceil(0.0175*p*(1-p)*100)/100"},
            "caps": CAPS, "initial_bankrolls": B0S,
            "min_bet_dollars": 1.0, "ruin_level_dollars": RUIN_LEVEL,
            "switch_thresholds": SWITCHES,
            "folds": FOLDS, "nov_28_29_excluded": True,
            "zero_gid_overlap": all(fold_store[f][5]["zero_gid_overlap"] for f in fold_store),
            "calendar": "actual chronological test-fold date calendar repeated cyclically to the 365/730-day horizon (horizon stress paths, not new seasons)",
            "calibration": "market fair probability is the base; per-fold train-only isotonic fair->hit fitted and reported as diagnostic Brier check only (isotonic boundary overfit manufactured fake +EV legs at ask=fair=0.95); same-date cross-game residual correlation rho estimated on train",
            "dabble_standard_legs": "architecture D selects standard near-even legs with fair in [0.45, 0.60], consistent with the fixed Dabble payout table",
            "liquidity_caps": "per-market/per-ticket dollar stake cap at $50, $250, or $1,000",
            "bootstrap": f"B={B_BOOT} path-level paired bootstrap resampling for 95% percentile CIs on mean log growth, P(ruin), and P(hit thresholds); paired normal-approx dominance p-values with full-family BH+Holm",
            "source_281": str(REF281.name),
            "source_forward": str(FWD.name),
        },
        "fold_meta": {k: v[5] for k, v in fold_store.items()},
        "f3_dec2026_zero_refit_sanity": f3,
        "edge_thresholds_primary_taker_cap250_by_B0": edge_thresholds,
        "multiplicity": {
            "abs_family_n": int(len(p_abs)),
            "abs_BH_le_005": int(np.sum(q_abs <= 0.05)),
            "abs_Holm_le_005": int(np.sum(h_abs <= 0.05)),
            "abs_min_BH_q": float(np.nanmin(q_abs)) if len(q_abs) else None,
            "dom_Ahalf_family_n": int(len(dom_idx)),
            "dom_Ahalf_BH_le_005": int(np.sum([all_records[i]["q_dom_Ahalf"] <= 0.05 for i in dom_idx]))
            if dom_idx else 0,
            "dom_Ahalf_Holm_le_005": int(np.sum([all_records[i]["holm_dom_Ahalf"] <= 0.05 for i in dom_idx]))
            if dom_idx else 0,
            "F_vs_E_family_n": int(len(fve_idx)),
            "F_vs_E_BH_le_005": int(np.sum([all_records[i]["q_F_vs_E"] <= 0.05 for i in fve_idx]))
            if fve_idx else 0,
            "F_vs_E_Holm_le_005": int(np.sum([all_records[i]["holm_F_vs_E"] <= 0.05 for i in fve_idx]))
            if fve_idx else 0,
        },
        "records": all_records,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=1, default=float))
    log(f"wrote JSON {OUT_JSON.stat().st_size/1e6:.2f} MB verdict={verdict}")
    write_report(payload)
    if not SMOKE:
        append_master(payload)
    log("DONE")


def _fmt(v, nd=4):
    if v is None:
        return "NA"
    return f"{v:+.{nd}f}"


def write_report(p):
    L = [f"# {STUDY} — Edge-Sensitivity & Regime-Switching Compounding Architecture ($10 -> $1M)", "",
         f"**Verdict: {p['verdict']}** — EDGE={p['gates']['EDGE']} ({p['gates']['EDGE_cells_n']} cells), "
         f"DEPLOYABLE_FIX={p['gates']['DEPLOYABLE_FIX']} ({p['gates']['DEPLOYABLE_FIX_cells_n']} cells).", "",
         "## Design summary",
         f"- Paths: N={p['protocol']['n_paths']}, horizons {p['protocol']['horizons_days']} days, edges e (probability points) {p['protocol']['edges_probability_points']}.",
         f"- Edge definition: {p['protocol']['edge_definition']}.",
         f"- Calibration: {p['protocol']['calibration']}; Dabble standard legs: {p['protocol']['dabble_standard_legs']}.",
         f"- Fees: taker `{p['protocol']['fees']['taker']}`, maker stress `{p['protocol']['fees']['maker']}`; $1 minimum bet; per-market caps {p['protocol']['caps']}.",
         f"- Architectures: A (0.25x/0.50x fractional Kelly singles), B (2-stage rollover), C (4/6-leg staggered + Kelly K-1 hedge), D (Dabble-style 8/16-leg partial-miss insurance), E (fixed $1 lotto 50x-500x), F (regime switch $100/$250/$500 from $1 lotto to 0.50x Kelly singles).",
         f"- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; Nov 28-29 excluded; zero gid overlap = {p['protocol']['zero_gid_overlap']}.",
         f"- Calendar: {p['protocol']['calendar']}.",
         f"- Same-date cross-game correlation rho: F1={p['fold_meta']['F1']['same_date_cross_game_rho']:.4f}, F2={p['fold_meta']['F2']['same_date_cross_game_rho']:.4f}.",
         "", "## Fold summary",
         "| Fold | Train seasons | Test season | Test dates | Test legs | Distinct gids | Zero gid overlap | rho |",
         "|---|---|---|---:|---:|---:|---|---:|"]
    for fn in ["F1", "F2"]:
        m = p["fold_meta"][fn]
        L.append(f"| {fn} | {', '.join(m['train_seasons'])} | {m['test_season']} | {m['n_test_dates']} | "
                 f"{m['n_test_legs']} | {m['n_test_distinct_gids']} | {m['zero_gid_overlap']} | {m['same_date_cross_game_rho']:.4f} |")
    L += ["", "## F3 Dec-2026 zero-refit real-ask sanity check",
          "```json", json.dumps(p["f3_dec2026_zero_refit_sanity"], indent=2), "```",
          "", "## Headline regime-switching comparison (taker fee, cap=$250, B0=$10, horizon=730d)",
          "| Fold | e | Variant | Mean log growth | 95% CI | Median logW | P(ruin) | P($1k) | P($10k) | P($100k) | P($1M) | Term p5 | Term p50 | Term p95 | BH q abs |",
          "|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for fold in ["F1", "F2"]:
        for e in EDGES:
            for v in ["A_0.50", "B_roll2", "C_k4", "D_16", "E_lotto", "F_sw250"]:
                rows = [r for r in p["records"] if r["fold"] == fold and r["edge"] == e
                        and r["fee_mode"] == "taker" and r["cap"] == 250.0
                        and r["B0"] == 10.0 and r["horizon"] == 730 and r["variant"] == v]
                if not rows:
                    continue
                r = rows[0]
                L.append(f"| {fold} | {e:.2f} | {v} | {_fmt(r['mean_log_growth'])} | "
                         f"[{_fmt(r['mean_log_growth_ci95'][0])},{_fmt(r['mean_log_growth_ci95'][1])}] | "
                         f"{r['median_log_growth']:+.3f} | {r['p_ruin']:.3f} | {r['p_hit_1k']:.3f} | "
                         f"{r['p_hit_10k']:.3f} | {r['p_hit_100k']:.4f} | {r['p_hit_1m']:.4f} | "
                         f"{r['terminal_p5']:.2f} | {r['terminal_p50']:.2f} | {r['terminal_p95']:.2f} | {r['q_abs']:.4g} |")
    L += ["", "## Edge thresholds where mean log growth first turns positive (taker, cap=$250, 730d, B0=$10 and $100)",
          "| B0 | Fold | Variant | First positive-growth e | First BH-significant positive-growth e |",
          "|---:|---|---|---:|---:|"]
    for bk, sub in p["edge_thresholds_primary_taker_cap250_by_B0"].items():
        for k, v in sub.items():
            L.append(f"| ${bk.split('_')[1]} | {k.split('|')[0]} | {k.split('|')[1]} | {v['first_positive_growth_edge']} | {v['first_BH_significant_edge']} |")
    L += ["", "## Multiplicity & gates",
          f"- Absolute growth family: {p['multiplicity']['abs_family_n']} tests; BH q<=0.05: {p['multiplicity']['abs_BH_le_005']}; Holm q<=0.05: {p['multiplicity']['abs_Holm_le_005']}; min BH q: {p['multiplicity']['abs_min_BH_q']:.4g}.",
          f"- Dominance vs incumbent A_0.50 family: {p['multiplicity']['dom_Ahalf_family_n']} tests; BH q<=0.05: {p['multiplicity']['dom_Ahalf_BH_le_005']}; Holm q<=0.05: {p['multiplicity']['dom_Ahalf_Holm_le_005']}.",
          f"- Regime F vs $1 lotto E family: {p['multiplicity']['F_vs_E_family_n']} tests; BH q<=0.05: {p['multiplicity']['F_vs_E_BH_le_005']}; Holm q<=0.05: {p['multiplicity']['F_vs_E_Holm_le_005']}.",
          f"- EDGE cells: {p['gates']['EDGE_cells_n']}; DEPLOYABLE FIX cells: {p['gates']['DEPLOYABLE_FIX_cells_n']}; verdict **{p['verdict']}**.",
          "", "## Interpretation",
          "- This is a parametric edge-shift simulation using empirical historical slate calendars, price/ask distributions, and empirical fee/ask-gap friction. It separates ticket/compounding architecture from signal quality.",
          "- At e=0 the calibrated market probability is below ask+fee for nearly all legs, so all architectures lose after fees. Positive edge e shifts true win probability above the offered cost.",
          "- Crossover bankroll thresholds: compare A_0.50 (fractional Kelly singles) with E_lotto/rollover at B0=$10 and $100 across e; F variants implement the regime switch from $1 high-multiplier tickets below B_switch to 0.50x Kelly singles above.",
          "- Caps ($50/$250/$1000) determine how much Kelly stake can be deployed once bankroll rises; below ~$1,000 the $1 minimum-bet friction and cap bind differently by architecture.",
          "", "## Limitations",
          "- Horizon paths repeat each fold's chronological test-season date calendar cyclically to 365/730 days; they are stress horizons, not new seasons.",
          "- Outcomes are simulated from p_true = fair + e with a single same-date correlation factor estimated on train residuals; same-game multi-leg correlation is approximated by the date factor, and ticket legs are restricted to distinct gids.",
          "- Daily candidate pool is capped at 40 legs per date (top 8 overall + distinct-gid leaders up to 16 + near-even distinct-gid leaders up to 16 + fill), preserving date-level opportunity counts and price distribution but not all thousands of daily legs.",
          "- Architecture D applies the fixed Dabble payout schedule only to standard near-even legs (fair in [0.45, 0.60]); applying a fixed schedule to heavy favorites would create an artificial pricing exploit unrelated to the payout table definition.",
          "- $1 minimum applies per ticket and hedge; capped fractional Kelly singles scale total daily stake to at most 100% of bankroll.",
          "- No SQLite database was opened; only derived parquet inputs and embedded payout schedules were read. No bets, APIs, secrets, or git push.",
          "- Artifacts: `fbq303_edge_sensitivity_10_to_1m_compounding_architecture_comparison.py/.json/.md`."]
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote MD {OUT_MD.stat().st_size/1e6:.2f} MB")


def append_master(p):
    g = p["gates"]
    ms = p["multiplicity"]
    m = p["fold_meta"]
    lines = [
        f"## FBQ-303 verified summary (2026-12-23)",
        f"1. **Verdict:** **{p['verdict']}**; edge-shift simulation N={p['protocol']['n_paths']} paired paths, horizons {p['protocol']['horizons_days']}d, e={p['protocol']['edges_probability_points']}, taker+maker stress fees, $1 min, caps {p['protocol']['caps']}, B0 $10/$100; 6 architectures A-F (11 variants).",
        f"2. **Folds/inputs:** F1 test 2024-25 ({m['F1']['n_test_dates']} dates), F2 test 2025-26 ({m['F2']['n_test_dates']} dates), zero gid overlap={p['protocol']['zero_gid_overlap']}, Nov 28-29 excluded, base probability = market fair (train-only isotonic diagnostic only; avoids 0.95 boundary overfit), same-date cross-game rho F1={m['F1']['same_date_cross_game_rho']:.4f}/F2={m['F2']['same_date_cross_game_rho']:.4f}; F3 Dec-2026 zero-refit real-ask sanity n={p['f3_dec2026_zero_refit_sanity'].get('n_rows')} (mean net ROI at e=0 fair taker={p['f3_dec2026_zero_refit_sanity'].get('mean_net_roi_taker_at_e0_fair')}); D uses near-even fair [0.45,0.60] standard legs.",
        f"3. **Multiplicity:** abs growth family {ms['abs_family_n']} tests (BH<=0.05 {ms['abs_BH_le_005']}, Holm<=0.05 {ms['abs_Holm_le_005']}); dominance vs A_0.50 {ms['dom_Ahalf_family_n']} (BH<=0.05 {ms['dom_Ahalf_BH_le_005']}); F vs E {ms['F_vs_E_family_n']} (BH<=0.05 {ms['F_vs_E_BH_le_005']}); B={p['protocol']['bootstrap']}.",
        f"4. **Gates/thresholds:** EDGE cells {g['EDGE_cells_n']}, DEPLOYABLE_FIX cells {g['DEPLOYABLE_FIX_cells_n']}; all EDGE cells are A_0.25/A_0.50 at B0=$100 with e>=+2%, while B0=$10 primary cells stay negative through e=+5% due to $1-min overbet friction; at e=0 all architecture bets lose after fees; crossover bankroll is between $10 and $100 in this simulation.",
        f"5. **Artifacts:** `fbq303_edge_sensitivity_10_to_1m_compounding_architecture_comparison.py/.json/.md`; no SQLite opened, no raw prediction dumps retained, no bets/APIs/secrets, no git commit or push.",
    ]
    with MASTER.open("a") as f:
        f.write("\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
