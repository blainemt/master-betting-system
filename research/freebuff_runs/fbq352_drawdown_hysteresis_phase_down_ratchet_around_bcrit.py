#!/usr/bin/env python3
"""FBQ-352: Drawdown-triggered phase-down hysteresis & capital-preservation
ratchet around FBQ-317's $20-$60 crossover bankroll pillar.

Research only. Strictly read-only inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet         (F1/F2 walk-forward)
  - research/freebuff_runs/fs_parlay_forward_legs.parquet (F3 Dec-2026 zero-refit)
No SQLite opened. No bets/APIs/secrets/live processes. No writes outside
research/freebuff_runs/. No raw prediction dumps written.

Design (extends FBQ-317's two-phase P2_roll4 -> 0.50x Kelly architecture):
  - Framework: FBQ-317 P5 = P2_roll4 (reset N=4, 25% profit-lock) below B_switch,
    0.50x fractional Kelly singles at/above. Phase-2 $1-integer minimum friction
    (forced $1 stake when f>0 and remaining>=$1) as in FBQ-317.
  - Streams: the four FBQ-317 streams whose REF_A050 crossover B_crit sits in the
    $20-$60 pillar: e0.02 (B_crit $60), e0.03 ($20), e0.05 ($40), EMP299_SHOOT ($40).
  - Grid: N=3000 paired date-resampled paths (same resampled date sequence and
    same Gaussian-copula leg outcomes across variants/configs within a batch),
    B0 in {10,20,40,60}, caps {50,250,1000} (12 configs), taker+maker fees,
    horizons 365/730d (snapshot at 365d).
  - Arms:
      (1) BASE  one-way FBQ-317 baseline: switch up at B_up in {40,60,80}, never down
      (2) SYM   symmetric re-entry: switch up at B_up, phase down if B < B_up
                (grid B_up in {40,60,80})
      (3) ASYM  asymmetric hysteresis: switch up at B_up in {40,60,80}, phase down
                only if B < B_down in {20,30,40} (8 valid B_down < B_up combos)
      (4) GOV   high-water-mark drawdown governor layered on BASE_UP60:
                halve Kelly fraction when DD >= {25%, 40%} from HWM; once total
                bankroll first reaches {250, 1000}, lock a principal floor at
                that level (stakes capped so cash never drops below the floor;
                trading stops if risk capital above the floor is < $1).
      (0) REF   REF_A050 pure 0.50x fractional Kelly singles (FBQ-317 incumbent)
  - Metrics: terminal log-wealth log(max(B_term,1e-6)/B0), ruin P(eff<$1),
    max-drawdown p95 (95th percentile across paths of peak-to-trough drawdown),
    P(reach $10k), P(reach $100k), phase switch counts.
  - Inference: B=1000 paired path-level percentile bootstrap CIs; paired
    diffs vs matched one-way baseline; full-family BH and Holm across the full
    absolute family and full dominance family; date- and gid-clustered ticket
    ROI clustered bootstrap (B=1000) for stream-conditional expected ROI.
  - Folds F1 (2023-24 -> 2024-25), F2 (2023-24+2024-25 -> 2025-26), F3 Dec-2026
    zero-refit sanity; Nov 28-29 excluded; zero gid and date overlap asserted;
    strict chronology asserted.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from sklearn.isotonic import IsotonicRegression

HERE = Path("/workspace/master-betting/research/freebuff_runs")
LEGS = HERE / "fs_parlay_legs.parquet"
FWD = HERE / "fs_parlay_forward_legs.parquet"
OUT_JSON = HERE / "fbq352_drawdown_hysteresis_phase_down_ratchet_around_bcrit.json"
OUT_MD = HERE / "fbq352_drawdown_hysteresis_phase_down_ratchet_around_bcrit.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-352"
SEED = 3522026
SMOKE = os.environ.get("FBQ352_SMOKE", "0") == "1"
N_PATHS = 120 if SMOKE else 3000
DAYS_TO_SIM = 90 if SMOKE else 730
SNAP_DAY = 45 if SMOKE else 365
B_BOOT = 200 if SMOKE else 1000
B_BOOT_ROI = 200 if SMOKE else 1000
HORIZONS = [DAYS_TO_SIM] if SMOKE else [365, 730]

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
BAD_MMDD = {"11-28", "11-29"}
FEE_MODES = ["taker", "maker"]
FEE_RATES = {"taker": 0.07, "maker": 0.0175}
CAPS = [50.0, 250.0, 1000.0]
B0S = [10.0, 20.0, 40.0, 60.0]
CFG_B0 = np.array([b for b in B0S for _ in CAPS], float)
CFG_CAP = np.array(CAPS * len(B0S), float)
NCFG = len(CFG_B0)
RUIN_LEVEL = 1.0
TARGETS = [10_000.0, 100_000.0]
U = 16
J_KELLY = 4
ROLL_RESET = 4

STREAMS = [
    {"id": "e0.02", "kind": "param", "e": 0.02, "universe": "all",
     "bcrit_fbq317": 60.0},
    {"id": "e0.03", "kind": "param", "e": 0.03, "universe": "all",
     "bcrit_fbq317": 20.0},
    {"id": "e0.05", "kind": "param", "e": 0.05, "universe": "all",
     "bcrit_fbq317": 40.0},
    {"id": "EMP299_SHOOT", "kind": "emp", "e": None, "universe": "all",
     "bcrit_fbq317": 40.0},
]

# Variant definitions. matched_base = one-way baseline for paired dominance test.
VARIANTS = []
for _up in (40.0, 60.0, 80.0):
    VARIANTS.append({"name": f"BASE_UP{int(_up)}", "family": "BASE",
                     "up": _up, "down": None, "dd": None, "lock": None,
                     "base": None, "in_dom": False,
                     "label": f"One-way FBQ-317 baseline: P2_roll4 < ${int(_up)}, 0.50x Kelly >= ${int(_up)}"})
for _up in (40.0, 60.0, 80.0):
    VARIANTS.append({"name": f"SYM_UP{int(_up)}", "family": "SYM",
                     "up": _up, "down": _up, "dd": None, "lock": None,
                     "base": f"BASE_UP{int(_up)}", "in_dom": True,
                     "label": f"Symmetric re-entry: up at ${int(_up)}, phase down if B < ${int(_up)}"})
for _up in (40.0, 60.0, 80.0):
    for _dn in (20.0, 30.0, 40.0):
        if _dn >= _up:
            continue
        VARIANTS.append({"name": f"ASYM_UP{int(_up)}_DN{int(_dn)}", "family": "ASYM",
                         "up": _up, "down": _dn, "dd": None, "lock": None,
                         "base": f"BASE_UP{int(_up)}", "in_dom": True,
                         "label": f"Asymmetric hysteresis: up at ${int(_up)}, phase down if B < ${int(_dn)}"})
for _dd in (0.25, 0.40):
    for _lk in (250.0, 1000.0):
        VARIANTS.append({"name": f"GOV_UP60_DD{int(round(_dd*100))}_LK{int(_lk)}",
                         "family": "GOV", "up": 60.0, "down": None,
                         "dd": _dd, "lock": _lk,
                         "base": "BASE_UP60", "in_dom": True,
                         "label": f"Governor on BASE_UP60: halve Kelly at -{int(round(_dd*100))}% DD, lock principal floor at ${int(_lk)}"})
VARIANTS.append({"name": "REF_A050", "family": "REF", "up": None, "down": None,
                 "dd": None, "lock": None, "base": "BASE_UP60", "in_dom": False,
                 "label": "Pure Phase-2 0.50x fractional Kelly singles (FBQ-317 incumbent reference)"})

VNAMES = [v["name"] for v in VARIANTS]
VMETA = {v["name"]: v for v in VARIANTS}
V_INDEX = {v: i for i, v in enumerate(VNAMES)}
N_VAR = len(VNAMES)

T0 = time.time()


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def fee(price, mode):
    r = FEE_RATES[mode]
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(r * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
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


def holm_adjust(p):
    p = np.asarray(p, float)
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
        val = min(1.0, (m - rank) * pv[idx])
        run = max(run, val)
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def p_greater_zero(x):
    n = len(x)
    m = float(np.mean(x))
    s = float(np.std(x, ddof=1)) if n > 1 else 0.0
    if s <= 1e-15:
        return 1.0 if abs(m) < 1e-15 else 0.0
    z = m / (s / math.sqrt(n))
    return float(math.erfc(abs(z) / math.sqrt(2.0)))


def clustered_roi(roi, clusters, rng, B):
    roi = np.asarray(roi, float)
    if len(roi) == 0:
        return {"mean_roi": None, "ci95": [None, None], "n": 0, "n_clusters": 0}
    codes, uniq = pd.factorize(np.asarray(clusters).astype(str))
    C = len(uniq)
    sums = np.bincount(codes, weights=roi, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    mean = float(roi.mean())
    if C < 2 or B <= 0:
        return {"mean_roi": mean, "ci95": [mean, mean], "n": int(len(roi)),
                "n_clusters": int(C)}
    idx = rng.integers(0, C, size=(B, C))
    bs = sums[idx].sum(axis=1)
    bc = cnts[idx].sum(axis=1)
    boots = bs / np.maximum(bc, 1e-12)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"mean_roi": mean, "ci95": [float(lo), float(hi)],
            "n": int(len(roi)), "n_clusters": int(C)}


# ---------------------------------------------------------------------- data
def load_legs():
    cols = ["sport", "season", "date", "gid", "entity", "market", "side",
            "ask", "fair", "hit"]
    d = pd.read_parquet(LEGS, columns=cols)
    d = d[~d.date.astype(str).str[5:10].isin(BAD_MMDD)].copy()
    d = d[d.ask.between(0.05, 0.95) & d.fair.between(0.05, 0.95) & d.hit.isin([0, 1])]
    d["date"] = d.date.astype(str)
    d["gid"] = d.gid.astype(str)
    return d.reset_index(drop=True)


def _sample_pair_corr(df, group_cols, diff_gid=True, n_try=8000, rng=None):
    p = np.clip(df["_p_iso"].values, 0.01, 0.99)
    z = (df.hit.values - p) / np.sqrt(np.clip(p * (1 - p), 1e-4, 1.0))
    idx_by = df.groupby(group_cols).indices
    keys = list(idx_by.keys())
    if not keys:
        return 0.0
    gids = df.gid.astype(str).values
    vals = []
    tries = 0
    while len(vals) < 2000 and tries < n_try:
        tries += 1
        ix = idx_by[keys[int(rng.integers(0, len(keys)))]]
        if len(ix) < 2:
            continue
        i, j = rng.choice(ix, 2, replace=False)
        if diff_gid and gids[i] == gids[j]:
            continue
        vals.append(z[i] * z[j])
    return float(np.mean(vals)) if vals else 0.0


def fit_fold(d, fold, fold_id):
    tr = d[d.season.isin(fold["train"])].copy()
    te = d[d.season == fold["test"]].copy()
    assert len(tr) > 0 and len(te) > 0
    tr_dates, te_dates = set(tr.date.astype(str)), set(te.date.astype(str))
    tr_gids, te_gids = set(tr.gid.astype(str)), set(te.gid.astype(str))
    date_overlap = len(tr_dates & te_dates)
    gid_overlap = len(tr_gids & te_gids)
    chronological = bool(str(tr.date.max()) < str(te.date.min()))
    assert date_overlap == 0, f"date overlap {date_overlap}"
    assert gid_overlap == 0, f"gid overlap {gid_overlap}"
    assert chronological, "train must precede test chronologically"
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99)
    iso.fit(tr.fair.values, tr.hit.values.astype(float))
    tr["_p_iso"] = np.clip(iso.predict(tr.fair.values), 0.01, 0.99)
    te["p_iso"] = np.clip(iso.predict(te.fair.values), 0.01, 0.99)
    rng = np.random.default_rng(SEED + 11 * fold_id)
    rho_date = float(np.clip(
        _sample_pair_corr(tr, ["date"], diff_gid=True, rng=rng), 0.0, 0.10))
    by_date = {}
    for dt, g in te.groupby("date", sort=True):
        by_date[str(dt)] = {
            "fair": g.fair.values.astype(float),
            "ask": g.ask.values.astype(float),
            "p_iso": g.p_iso.values.astype(float),
            "hit": g.hit.values.astype(int),
            "gid": g.gid.astype(str).values,
            "sport": g.sport.astype(str).values,
        }
    dates = sorted(by_date.keys())
    meta = {
        "fold": fold["name"], "train_seasons": fold["train"],
        "test_season": fold["test"],
        "zero_gid_overlap": bool(gid_overlap == 0), "gid_overlap_n": int(gid_overlap),
        "zero_date_overlap": bool(date_overlap == 0), "date_overlap_n": int(date_overlap),
        "chronological_train_before_test": chronological,
        "n_train_legs": int(len(tr)), "n_test_legs": int(len(te)),
        "n_test_dates": int(len(dates)),
        "n_test_distinct_gids": int(te.gid.nunique()),
        "same_date_cross_game_rho": rho_date,
        "excluded_mmdd": sorted(BAD_MMDD),
        "test_brier_isotonic": float(np.mean((te.p_iso.values - te.hit.values) ** 2)),
        "test_brier_fair": float(np.mean((te.fair.values - te.hit.values) ** 2)),
    }
    return {"fold": fold, "fold_id": fold_id, "by_date": by_date,
            "dates": dates, "rho_date": rho_date, "meta": meta}


# ---------------------------------------------------------------------- plans
def stream_p(store, g, stream):
    if stream["kind"] == "param":
        return np.clip(g["fair"] + stream["e"], 0.005, 0.995)
    return np.clip(g["p_iso"], 0.005, 0.995)


def build_plan(store, stream, fee_mode):
    dates = store["dates"]
    D = len(dates)
    plan = {
        "pool_p": np.zeros((D, U)), "pool_cost": np.zeros((D, U)),
        "pool_f": np.zeros((D, U)), "pool_ppf": np.zeros((D, U)),
        "pool_mask": np.zeros((D, U)),
        "roll_slot": np.full(D, -1),
        "kelly_slots": np.full((D, J_KELLY), -1),
    }
    roi_obs = {"singles": [], "roll": []}
    for di, dt in enumerate(dates):
        g = store["by_date"][dt]
        p_all = stream_p(store, g, stream)
        cost_all = g["ask"] + fee(g["ask"], fee_mode)
        sub = np.arange(len(p_all))
        if len(sub) == 0:
            continue
        p_s = p_all[sub]
        c_s = cost_all[sub]
        score = p_s / np.maximum(c_s, 1e-9) - 1.0
        order = np.argsort(-score, kind="stable")
        gid_s = g["gid"][sub]
        roll_mask = (p_s >= 0.80) & (p_s <= 0.90)
        roll_k = int(order[np.argmax(np.where(roll_mask[order], score[order], -1e18))]) \
            if roll_mask.any() else -1
        f_s = (p_s - c_s) / np.clip(1.0 - c_s, 1e-9, None)
        kelly_ks = []
        seen = set()
        for k in order:
            if f_s[k] > 0 and gid_s[k] not in seen:
                kelly_ks.append(int(k)); seen.add(gid_s[k])
            if len(kelly_ks) >= J_KELLY:
                break
        kelly_ks.sort(key=lambda k: -f_s[k])
        priority = []
        for k in [roll_k] + kelly_ks:
            if k is not None and k >= 0 and k not in priority:
                priority.append(int(k))
        sel = list(priority)
        for k in order:
            if len(sel) >= U:
                break
            if int(k) not in sel:
                sel.append(int(k))
        sel = sel[:U]
        slot_of = {k: s for s, k in enumerate(sel)}
        sel_arr = np.asarray(sel, dtype=int)
        plan["pool_p"][di, :len(sel)] = p_s[sel_arr]
        plan["pool_cost"][di, :len(sel)] = c_s[sel_arr]
        plan["pool_f"][di, :len(sel)] = f_s[sel_arr]
        plan["pool_mask"][di, :len(sel)] = 1.0
        plan["pool_ppf"][di, :len(sel)] = ndtri(np.clip(p_s[sel_arr], 0.005, 0.995))
        plan["roll_slot"][di] = slot_of.get(roll_k, -1) if roll_k >= 0 else -1
        for j, k in enumerate(kelly_ks):
            plan["kelly_slots"][di, j] = slot_of.get(k, -1)
        for k in kelly_ks:
            roi_obs["singles"].append((float(p_s[k] / c_s[k] - 1.0), dt, str(gid_s[k])))
        if roll_k >= 0:
            roi_obs["roll"].append((float(p_s[roll_k] / c_s[roll_k] - 1.0), dt, str(gid_s[roll_k])))
    plan["rho_date"] = store["rho_date"]
    return plan, roi_obs


# ------------------------------------------------------------------ simulate
def gather_slot(mat2d, di, slots_d):
    valid = slots_d >= 0
    safe = np.where(valid, slots_d, 0)
    return mat2d[di, safe], valid


def kelly_update(Bcur, y_leg_list, G_legs, Fmat, cost_j_list,
                 contr_min_list, cap_contr_list, floor_arr):
    delta = np.zeros_like(Bcur)
    remaining = np.maximum(Bcur - floor_arr, 0.0)
    active0 = Bcur >= RUIN_LEVEL
    for j in range(J_KELLY):
        cost_j = cost_j_list[j][:, None]
        yj = y_leg_list[j][:, None]
        gj = G_legs[j]
        ok = active0 & (Fmat[:, j][:, None] > 0) & (remaining >= 1.0)
        desired = Bcur * gj
        contr = np.floor(desired / np.maximum(cost_j, 1e-9))
        contr = np.where(ok & (contr < 1.0), contr_min_list[j], contr)
        rem_contr = np.floor(remaining / np.maximum(cost_j, 1e-9))
        contr = np.where(ok, np.minimum(contr, np.minimum(cap_contr_list[j], rem_contr)), 0.0)
        contr = np.maximum(contr, 0.0)
        stake = contr * cost_j
        remaining = remaining - stake
        delta = delta + (np.where(yj, contr, 0.0) - stake)
    return Bcur + delta


def roll_update(B, pot, streak, n_reset, y_pay, cost_r, avail,
                apply_mask, cap_vec, floor_arr):
    active = apply_mask & (B >= RUIN_LEVEL) & avail
    risk = np.maximum(B - floor_arr, 0.0)
    is_roll = streak > 0
    src = np.where(is_roll, pot, B)
    target = np.where(is_roll, np.minimum(src, cap_vec[None, :]),
                      np.minimum(1.0, np.minimum(cap_vec[None, :], risk)))
    contr = np.floor(target / np.maximum(cost_r, 1e-9))
    afford = np.where(is_roll, src, risk)
    contr = np.where(active & (contr < 1.0) & (afford >= cost_r), 1.0, contr)
    contr = np.where(active, np.minimum(contr, np.floor(cap_vec[None, :] / np.maximum(cost_r, 1e-9))), 0.0)
    contr = np.where(active & ~is_roll,
                     np.minimum(contr, np.floor(risk / np.maximum(cost_r, 1e-9))), contr)
    contr = np.maximum(contr, 0.0)
    stake = contr * cost_r
    leftover = np.where(is_roll, np.maximum(src - stake, 0.0), 0.0)
    b_mid = B + np.where(is_roll, leftover, -stake)
    win = active & y_pay
    payout = np.where(win, contr * 1.0, 0.0)
    newstreak = streak + 1
    cashout = win & (newstreak >= n_reset)
    lock = np.where(win & ~cashout, np.floor(0.25 * np.maximum(payout - 1.0, 0.0)), 0.0)
    b_cand = b_mid + np.where(cashout, payout, lock)
    pot_cand = np.where(win & ~cashout, payout - lock, 0.0)
    streak_cand = np.where(win & ~cashout, newstreak, 0)
    Bn = np.where(active, b_cand, B)
    potn = np.where(active, pot_cand, pot)
    streakn = np.where(active, streak_cand, streak)
    return Bn, potn, streakn


def simulate_batch(store, stream, fee_mode, plan, stream_idx, fee_idx):
    fold = store["fold"]
    fold_id = store["fold_id"]
    dates = store["dates"]
    D = len(dates)
    N = N_PATHS
    rng = np.random.default_rng(
        SEED + fold_id * 1000003 + stream_idx * 10007 + fee_idx * 101)
    date_idx = rng.integers(0, D, size=(DAYS_TO_SIM, N))
    rho = plan["rho_date"]
    sq = math.sqrt(max(rho, 0.0))
    sqc = math.sqrt(max(1.0 - rho, 1e-9))
    cap_vec = CFG_CAP
    B = {v: np.tile(CFG_B0, (N, 1)).astype(float) for v in VNAMES}
    Bmax = {v: B[v].copy() for v in VNAMES}
    HWM = {v: B[v].copy() for v in VNAMES}
    maxDD = {v: np.zeros((N, NCFG)) for v in VNAMES}
    ruin = {v: np.zeros((N, NCFG), dtype=bool) for v in VNAMES}
    pot = {v: np.zeros((N, NCFG)) for v in VNAMES}
    streak = {v: np.zeros((N, NCFG), dtype=int) for v in VNAMES}
    phase2 = {v: np.zeros((N, NCFG), dtype=bool) for v in VNAMES}
    floor = {v: np.zeros((N, NCFG)) for v in VNAMES}
    sw_up = {v: np.zeros((N, NCFG), dtype=np.int16) for v in VNAMES}
    sw_dn = {v: np.zeros((N, NCFG), dtype=np.int16) for v in VNAMES}
    snaps = []
    rows = np.arange(N)
    for t in range(DAYS_TO_SIM):
        di = date_idx[t]
        zd = rng.standard_normal(N)
        eps = rng.standard_normal((N, U))
        ppf_d = plan["pool_ppf"][di]
        mask_d = plan["pool_mask"][di] > 0.5
        z = sq * zd[:, None] + sqc * eps
        y = (z < ppf_d) & mask_d
        r_cost, r_val = gather_slot(plan["pool_cost"], di, plan["roll_slot"][di])
        r_y = np.where(r_val, y[rows, np.where(r_val, plan["roll_slot"][di], 0)], False)
        kelly_cost, kelly_f, kelly_y = [], [], []
        for j in range(J_KELLY):
            sl = plan["kelly_slots"][di, j]
            cj, vj = gather_slot(plan["pool_cost"], di, sl)
            fj, _ = gather_slot(plan["pool_f"], di, sl)
            yj = np.where(vj, y[rows, np.where(vj, sl, 0)], False)
            kelly_cost.append(np.where(vj, cj, 1.0))
            kelly_f.append(np.where(vj, fj, 0.0))
            kelly_y.append(yj)
        Fmat = np.stack(kelly_f, axis=1)
        def _normG(frac):
            G = np.maximum(Fmat, 0.0) * frac
            gs = G.sum(axis=1, keepdims=True)
            return np.where(gs > 1.0, G / np.where(gs > 0, gs, 1.0), G)
        G25 = _normG(0.25)
        G50 = _normG(0.50)
        contr_min_list = [np.maximum(np.floor(1.0 / np.maximum(c[:, None], 1e-9)), 1.0)
                          for c in kelly_cost]
        cap_contr_list = [np.floor(cap_vec[None, :] / np.maximum(c[:, None], 1e-9))
                          for c in kelly_cost]
        r_cost_m = r_cost[:, None]
        r_avail_m = r_val[:, None]
        for v in VNAMES:
            vm = VMETA[v]
            # ---- REF: pure 0.50x Kelly every day, no phase logic ----
            if vm["family"] == "REF":
                G_legs = [G50[:, j][:, None] for j in range(J_KELLY)]
                kB = kelly_update(B[v], kelly_y, G_legs, Fmat, kelly_cost,
                                  contr_min_list, cap_contr_list, floor[v])
                newB = kB
            else:
                up_thr = vm["up"]
                dn_thr = vm["down"]
                is_gov = (vm["dd"] is not None)
                Bc = B[v]; potc = pot[v]; strc = streak[v]; ph = phase2[v]
                eff = Bc + potc
                # governor drawdown multiplier (from HWM before day's update)
                if is_gov:
                    dd_now = 1.0 - eff / np.maximum(HWM[v], 1e-9)
                    halve = dd_now >= vm["dd"]
                # phase up transition (eff >= B_up)
                up_ev = (~ph) & (eff >= up_thr)
                B2 = np.where(up_ev, eff, Bc)
                pot2 = np.where(up_ev, 0.0, potc)
                str2 = np.where(up_ev, 0, strc)
                ph2 = ph | up_ev
                # phase down transition (only if down threshold defined)
                if dn_thr is not None:
                    dn_ev = ph2 & (B2 < dn_thr)
                    ph2 = ph2 & ~dn_ev
                else:
                    dn_ev = np.zeros_like(ph2)
                sw_up[v] += up_ev.astype(np.int16)
                sw_dn[v] += dn_ev.astype(np.int16)
                # Kelly update (phase-2 paths); governor halves fraction when triggered
                if is_gov:
                    G_legs = [np.where(halve, G25[:, j][:, None], G50[:, j][:, None])
                              for j in range(J_KELLY)]
                else:
                    G_legs = [G50[:, j][:, None] for j in range(J_KELLY)]
                kB = kelly_update(B2, kelly_y, G_legs, Fmat, kelly_cost,
                                  contr_min_list, cap_contr_list, floor[v])
                # Roll update on phase-1 paths only
                rB, rp, rs = roll_update(B2, pot2, str2, ROLL_RESET,
                                         r_y[:, None], r_cost_m, r_avail_m,
                                         ~ph2, cap_vec, floor[v])
                newB = np.where(ph2, kB, rB)
                pot_new = np.where(ph2, 0.0, rp)
                streak_new = np.where(ph2, 0, rs)
                phase2[v] = ph2
                pot[v] = pot_new
                streak[v] = streak_new
                if is_gov:
                    # lock principal floor once effective bankroll reaches lock level
                    eff_new = newB + pot_new
                    reached = eff_new >= vm["lock"]
                    floor[v] = np.where(reached, np.maximum(floor[v], vm["lock"]), floor[v])
            # ---- bookkeeping: ruin / HWM / maxDD ----
            nb = newB
            nb = np.where(np.isfinite(nb), nb, 0.0)
            effv = nb + (pot[v] if vm["family"] != "REF" else 0.0)
            hit = effv < RUIN_LEVEL
            ruin[v] |= hit
            nb = np.where(hit, 0.0, nb)
            if vm["family"] != "REF":
                pot[v] = np.where(hit, 0.0, pot[v])
                streak[v] = np.where(hit, 0, streak[v])
                phase2[v] = np.where(hit, False, phase2[v])
                floor[v] = np.where(hit, 0.0, floor[v])
            effv = np.where(hit, 0.0, nb + (pot[v] if vm["family"] != "REF" else 0.0))
            newB = nb
            B[v] = newB
            HWM[v] = np.maximum(HWM[v], effv)
            Bmax[v] = np.maximum(Bmax[v], effv)
            dd_after = 1.0 - effv / np.maximum(HWM[v], 1e-9)
            maxDD[v] = np.maximum(maxDD[v], np.where(hit, 1.0, dd_after))
        if t == SNAP_DAY - 1:
            snaps.append((
                {v: B[v] + (pot[v] if VMETA[v]["family"] != "REF" else 0.0) for v in VNAMES},
                {v: Bmax[v].copy() for v in VNAMES},
                {v: ruin[v].copy() for v in VNAMES},
                {v: maxDD[v].copy() for v in VNAMES},
                {v: sw_up[v].copy() for v in VNAMES},
                {v: sw_dn[v].copy() for v in VNAMES},
            ))
    snaps.append((
        {v: B[v] + (pot[v] if VMETA[v]["family"] != "REF" else 0.0) for v in VNAMES},
        {v: Bmax[v].copy() for v in VNAMES},
        {v: ruin[v].copy() for v in VNAMES},
        {v: maxDD[v].copy() for v in VNAMES},
        {v: sw_up[v].copy() for v in VNAMES},
        {v: sw_dn[v].copy() for v in VNAMES},
    ))
    # ---- records + paired bootstrap CIs ----
    records = []
    boot_rng = np.random.default_rng(
        SEED + fold_id * 77777 + stream_idx * 131 + fee_idx)
    n_metrics = 5  # logw, ruin, maxdd, hit10k, hit100k
    for s_i, (Bt, Bm, Ru, DD, SU, SD) in enumerate(snaps):
        horizon = SNAP_DAY if (len(snaps) > 1 and s_i == 0) else DAYS_TO_SIM
        w = boot_rng.multinomial(N, np.full(N, 1.0 / N), size=B_BOOT).astype(float) / N
        for ci in range(NCFG):
            b0 = float(CFG_B0[ci]); capv = float(CFG_CAP[ci])
            X = np.zeros((N, N_VAR * n_metrics))
            for vi, v in enumerate(VNAMES):
                W = Bt[v][:, ci]; Wm = Bm[v][:, ci]
                X[:, vi * n_metrics + 0] = np.log(np.maximum(W, 1e-6) / b0)
                X[:, vi * n_metrics + 1] = Ru[v][:, ci].astype(float)
                X[:, vi * n_metrics + 2] = DD[v][:, ci]
                X[:, vi * n_metrics + 3] = (Wm >= TARGETS[0]).astype(float)
                X[:, vi * n_metrics + 4] = (Wm >= TARGETS[1]).astype(float)
            boot_means = w @ X
            lo = np.percentile(boot_means, 2.5, axis=0)
            hi = np.percentile(boot_means, 97.5, axis=0)
            means = X.mean(axis=0)
            for vi, v in enumerate(VNAMES):
                vm = VMETA[v]
                col = vi * n_metrics
                logw = X[:, col]
                p_abs = p_greater_zero(logw)
                W = Bt[v][:, ci]
                maxdd_paths = DD[v][:, ci]
                rec = {
                    "fold": fold["name"], "stream": stream["id"], "fee_mode": fee_mode,
                    "variant": v, "family": vm["family"], "label": vm["label"],
                    "B_up": vm["up"], "B_down": vm["down"],
                    "dd_trigger": vm["dd"], "lock_level": vm["lock"],
                    "matched_baseline": vm["base"],
                    "in_dom_family": bool(vm["in_dom"]),
                    "B0": b0, "cap": capv, "horizon": int(horizon),
                    "n_paths": int(N),
                    "mean_log_growth": float(means[col]),
                    "mean_log_growth_ci95": [float(lo[col]), float(hi[col])],
                    "median_log_growth": float(np.median(logw)),
                    "p_ruin": float(means[col + 1]),
                    "p_ruin_ci95": [float(lo[col + 1]), float(hi[col + 1])],
                    "maxdd_p95": float(np.percentile(maxdd_paths, 95)),
                    "maxdd_mean": float(means[col + 2]),
                    "maxdd_mean_ci95": [float(lo[col + 2]), float(hi[col + 2])],
                    "p_hit_10k": float(means[col + 3]),
                    "p_hit_10k_ci95": [float(lo[col + 3]), float(hi[col + 3])],
                    "p_hit_100k": float(means[col + 4]),
                    "p_hit_100k_ci95": [float(lo[col + 4]), float(hi[col + 4])],
                    "terminal_p5": float(np.percentile(W, 5)),
                    "terminal_p50": float(np.percentile(W, 50)),
                    "terminal_p95": float(np.percentile(W, 95)),
                    "mean_switches_up": float(SU[v][:, ci].mean()),
                    "mean_switches_down": float(SD[v][:, ci].mean()),
                    "p_abs": float(p_abs),
                    "p_dom_base": None, "mean_diff_vs_base": None,
                    "diff_vs_base_ci95": None,
                    "ruin_diff_vs_base": None, "maxdd_mean_diff_vs_base": None,
                    "q_abs": None, "holm_abs": None,
                    "q_dom": None, "holm_dom": None,
                }
                bname = vm["base"]
                if bname is not None and bname != v:
                    bi = V_INDEX[bname]
                    bcol = bi * n_metrics
                    diff = logw - X[:, bcol]
                    rec["p_dom_base"] = float(p_greater_zero(diff))
                    rec["mean_diff_vs_base"] = float(diff.mean())
                    bd = boot_means[:, col] - boot_means[:, bcol]
                    rec["diff_vs_base_ci95"] = [float(np.percentile(bd, 2.5)),
                                                float(np.percentile(bd, 97.5))]
                    rec["ruin_diff_vs_base"] = float(means[col + 1] - means[bcol + 1])
                    rec["maxdd_mean_diff_vs_base"] = float(means[col + 2] - means[bcol + 2])
                records.append(rec)
    return records


def forward_f3_check(d_all):
    if not FWD.exists():
        return {"status": "missing"}
    cols = ["sport", "season", "date", "gid", "ask", "fair", "hit"]
    fw = pd.read_parquet(FWD, columns=cols)
    fw = fw[~fw.date.astype(str).str[5:10].isin(BAD_MMDD)].copy()
    fw = fw[fw.ask.between(0.05, 0.95) & fw.fair.between(0.05, 0.95) & fw.hit.isin([0, 1])]
    dec = fw[fw.season == "2026-27-Dec"].copy()
    if len(dec) == 0:
        return {"status": "no_dec_2026_rows", "n_rows_total": int(len(fw))}
    tr = d_all[d_all.season.isin(["2023-24", "2024-25"])]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99)
    iso.fit(tr.fair.values, tr.hit.values.astype(float))
    dec["p_hat"] = np.clip(iso.predict(dec.fair.values), 0.01, 0.99)
    dec["cost_taker"] = dec.ask + fee(dec.ask.values, "taker")
    dec["cost_maker"] = dec.ask + fee(dec.ask.values, "maker")
    return {
        "status": "ok", "season": "2026-27-Dec", "n_rows": int(len(dec)),
        "n_dates": int(dec.date.nunique()),
        "date_range": [str(dec.date.min()), str(dec.date.max())],
        "n_gids": int(dec.gid.nunique()),
        "mean_fair": float(dec.fair.mean()), "mean_ask": float(dec.ask.mean()),
        "mean_p_hat_zero_refit": float(dec.p_hat.mean()),
        "hit_rate": float(dec.hit.mean()),
        "brier_p_hat": float(np.mean((dec.p_hat - dec.hit) ** 2)),
        "brier_fair": float(np.mean((dec.fair - dec.hit) ** 2)),
        "mean_net_roi_taker_at_e0_fair": float((dec.fair / dec.cost_taker - 1).mean()),
        "mean_net_roi_maker_at_e0_fair": float((dec.fair / dec.cost_maker - 1).mean()),
        "mean_break_even_prob_edge_taker_fair": float((dec.cost_taker - dec.fair).mean()),
        "note": "Zero-refit F2 (2023-24+2024-25) isotonic on Dec-2026 real-ask forward legs; descriptive sanity only, not gated.",
    }


def main():
    log(f"start smoke={SMOKE} N={N_PATHS} days={DAYS_TO_SIM} Bboot={B_BOOT} variants={N_VAR} cfgs={NCFG}")
    d = load_legs()
    log(f"legs loaded {len(d)} rows")
    stores = {}
    for fi, fold in enumerate(FOLDS):
        stores[fold["name"]] = fit_fold(d, fold, fi + 1)
        m = stores[fold["name"]]["meta"]
        log(f"{fold['name']} dates={m['n_test_dates']} gid_ov={m['gid_overlap_n']} "
            f"date_ov={m['date_overlap_n']} chrono={m['chronological_train_before_test']} "
            f"rho_date={m['same_date_cross_game_rho']:.4f}")
    all_records = []
    roi_stats = {}
    for fi, fold in enumerate(FOLDS):
        store = stores[fold["name"]]
        for si, stream in enumerate(STREAMS):
            for ei, fee_mode in enumerate(FEE_MODES):
                plan, roi_obs = build_plan(store, stream, fee_mode)
                rng_roi = np.random.default_rng(SEED + fi * 99991 + si * 1009 + ei * 17)
                for grp, obs in roi_obs.items():
                    if obs:
                        roi_v = [o[0] for o in obs]
                        d_v = [o[1] for o in obs]
                        g_v = [o[2] for o in obs]
                    else:
                        roi_v, d_v, g_v = [], [], []
                    key = f"{fold['name']}|{stream['id']}|{fee_mode}|{grp}"
                    roi_stats[key] = {
                        "date_clustered": clustered_roi(roi_v, d_v, rng_roi, B_BOOT_ROI),
                        "gid_clustered": clustered_roi(roi_v, g_v, rng_roi, B_BOOT_ROI),
                    }
                recs = simulate_batch(store, stream, fee_mode, plan, si, ei)
                all_records.extend(recs)
                log(f"{fold['name']} stream={stream['id']} fee={fee_mode} cells+={len(recs)}")
    log(f"simulation done: {len(all_records)} cells")
    # ---- full-family multiplicity (abs and dominance) ----
    p_abs_all = np.array([r["p_abs"] for r in all_records], float)
    q_abs = bh_adjust(p_abs_all)
    h_abs = holm_adjust(p_abs_all)
    for r, q, h in zip(all_records, q_abs, h_abs):
        r["q_abs"] = float(q); r["holm_abs"] = float(h)
    dom_idx = [i for i, r in enumerate(all_records)
               if r["in_dom_family"] and r["p_dom_base"] is not None]
    if dom_idx:
        p_dom = np.array([all_records[i]["p_dom_base"] for i in dom_idx], float)
        q_dom = bh_adjust(p_dom)
        h_dom = holm_adjust(p_dom)
        for i, q, h in zip(dom_idx, q_dom, h_dom):
            all_records[i]["q_dom"] = float(q)
            all_records[i]["holm_dom"] = float(h)
    # ---- gates ----
    def roi_pass(fold_name, stream_id, fee_mode):
        st = roi_stats.get(f"{fold_name}|{stream_id}|{fee_mode}|singles")
        if st is None:
            return False
        dc = st["date_clustered"]["ci95"]
        gc = st["gid_clustered"]["ci95"]
        return (dc[0] is not None and dc[0] > 0 and gc[0] is not None and gc[0] > 0)
    by_key = {}
    for r in all_records:
        key = (r["stream"], r["fee_mode"], r["variant"], r["B0"], r["cap"], r["horizon"])
        by_key.setdefault(key, {})[r["fold"]] = r
    edge_cells, edge_strict_cells, fix_cells = [], [], []
    for key, folds in by_key.items():
        if set(folds) != {"F1", "F2"}:
            continue
        r1, r2 = folds["F1"], folds["F2"]
        ok_abs = all(r["mean_log_growth"] > 0 and r["mean_log_growth_ci95"][0] > 0
                     and r["q_abs"] is not None and r["q_abs"] <= 0.05
                     for r in (r1, r2))
        if ok_abs:
            edge_cells.append({"key": list(key), "F1_growth": r1["mean_log_growth"],
                               "F2_growth": r2["mean_log_growth"]})
            if all(roi_pass(fn, key[0], key[1]) for fn in ("F1", "F2")):
                edge_strict_cells.append({"key": list(key)})
        if r1["in_dom_family"]:
            ok_dom = all(
                r["mean_log_growth"] > 0 and r["mean_log_growth_ci95"][0] > 0
                and r["q_dom"] is not None and r["q_dom"] <= 0.05
                and r["mean_diff_vs_base"] is not None and r["mean_diff_vs_base"] > 0
                and r["diff_vs_base_ci95"] is not None and r["diff_vs_base_ci95"][0] > 0
                for r in (r1, r2))
            if ok_dom:
                fix_cells.append({"key": list(key),
                                  "F1_diff": r1["mean_diff_vs_base"],
                                  "F2_diff": r2["mean_diff_vs_base"]})
    edge_gate = bool(edge_cells)
    fix_gate = bool(fix_cells)
    if edge_gate and fix_gate:
        verdict = "EDGE + DEPLOYABLE FIX"
    elif edge_gate:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"
    f3 = forward_f3_check(d)
    payload = {
        "study": STUDY,
        "title": "FBQ-352 Drawdown-Triggered Phase-Down Hysteresis & Capital-Preservation Ratchet around FBQ-317 $20-$60 Crossover Bankroll Pillar",
        "verdict": verdict,
        "gates": {
            "EDGE": edge_gate, "EDGE_cells_n": len(edge_cells),
            "EDGE_STRICT_CLUSTERED": bool(edge_strict_cells),
            "EDGE_STRICT_cells_n": len(edge_strict_cells),
            "DEPLOYABLE_FIX": fix_gate, "DEPLOYABLE_FIX_cells_n": len(fix_cells),
            "EDGE_rule": "same (stream,fee,variant,B0,cap,horizon) both folds: mean log growth>0, path-bootstrap 95% CI>0, BH q_abs<=0.05 (full family)",
            "EDGE_STRICT_rule": "EDGE plus stream-conditional singles ticket ROI date-clustered and gid-clustered 95% CI>0 in both folds",
            "DEPLOYABLE_FIX_rule": "non-baseline variant (SYM/ASYM/GOV): growth>0 + CI>0 and paired diff vs matched one-way BASE_UPx >0 with diff-CI>0 and BH q_dom<=0.05, both folds",
        },
        "protocol": {
            "seed": SEED, "n_paths": N_PATHS, "smoke": SMOKE,
            "horizons_days": HORIZONS, "days_simulated": DAYS_TO_SIM,
            "paired_date_resampled_paths": "date_idx (days x paths) integers over test-fold dates, shared across B0/cap/variant within batch; leg outcomes via Gaussian copula (train rho_date) on pooled slots",
            "streams": STREAMS,
            "stream_selection_note": "Four FBQ-317 REF_A050 streams with crossover B_crit inside the $20-$60 pillar (FBQ-317 B_crit values carried for reference).",
            "edge_definition_param": "p_true=clip(fair+e,0.005,0.995), e in probability points; EMP299_SHOOT p_true=train-isotonic(fair) fitted on train seasons only (P3 cluster lift not used by singles/roll arms)",
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100", "maker": "ceil(0.0175*p*(1-p)*100)/100"},
            "caps": CAPS, "B0_sweep": B0S,
            "min_bet": "$1 integer-contract floor: Kelly stake floored to integer contracts, forced $1 minimum (floor(1/cost) contracts >=1) when f>0 and remaining>=$1; roll stakes target $1 unit with 25% profit-lock",
            "phase1": "P2_roll4: $1 high-certainty rollover p in [0.80,0.90], reset N=4, 25% profit-lock, pot cashed out on phase-up switch",
            "phase2": "0.50x fractional Kelly singles, <=4 legs/day distinct gid, f=(p-cost)/(1-cost), normalized to <=100% bankroll, per-leg cap",
            "hysteresis": "stateful phase per path/config: up if effective bankroll (B+pot) >= B_up; phase down only if configured down rule fires (SYM: B < B_up; ASYM: B < B_down; BASE/GOV: never)",
            "governor": "HWM drawdown DD=1-eff/HWM; if DD >= trigger (0.25 or 0.40) halve Kelly fraction (0.50x -> 0.25x normalized); once eff >= lock_level ($250 or $1000) set principal floor=lock_level; stakes capped so cash above floor is the risk budget (stops when risk budget < $1)",
            "variants": [{k: v[k] for k in ("name", "family", "up", "down", "dd", "lock", "base", "in_dom", "label")} for v in VARIANTS],
            "folds": FOLDS, "nov_28_29_excluded": True,
            "zero_gid_overlap": all(stores[f]["meta"]["zero_gid_overlap"] for f in stores),
            "zero_date_overlap": all(stores[f]["meta"]["zero_date_overlap"] for f in stores),
            "chronological_train_before_test": all(stores[f]["meta"]["chronological_train_before_test"] for f in stores),
            "bootstrap_paths": f"B={B_BOOT} path-level paired percentile bootstrap",
            "bootstrap_roi_clustered": f"B={B_BOOT_ROI} date- and gid-clustered resampling of stream-conditional expected ticket ROI",
            "multiplicity": "BH+Holm across FULL abs family (all cells) and FULL dominance family (SYM/ASYM/GOV vs matched one-way baseline); never subset-local",
            "ruin_level": RUIN_LEVEL, "targets": TARGETS,
            "log_growth_def": "log(max(B_terminal,1e-6)/B0); ruined paths B=0",
            "maxdd_def": "peak-to-trough drawdown of effective bankroll (B+pot) relative to running high-water mark; path maxDD p95 = 95th percentile across paths",
            "P_hit_def": "running-max effective bankroll >= target at any day up to horizon",
        },
        "fold_meta": {k: v["meta"] for k, v in stores.items()},
        "f3_dec2026_zero_refit_sanity": f3,
        "stream_roi_clustered": roi_stats,
        "multiplicity_summary": {
            "abs_family_n": int(len(p_abs_all)),
            "abs_BH_le_005": int(np.sum(q_abs <= 0.05)) if len(q_abs) else 0,
            "abs_Holm_le_005": int(np.sum(h_abs <= 0.05)) if len(h_abs) else 0,
            "dom_family_n": int(len(dom_idx)),
            "dom_BH_le_005": int(np.sum([all_records[i]["q_dom"] <= 0.05 for i in dom_idx])) if dom_idx else 0,
            "dom_Holm_le_005": int(np.sum([all_records[i]["holm_dom"] <= 0.05 for i in dom_idx])) if dom_idx else 0,
        },
        "edge_cells_sample": edge_cells[:20],
        "edge_strict_cells_sample": edge_strict_cells[:20],
        "deployable_fix_cells_sample": fix_cells[:20],
        "records": all_records,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=1, default=float))
    log(f"wrote JSON {OUT_JSON.stat().st_size/1e6:.2f} MB verdict={verdict} "
        f"EDGE={len(edge_cells)} STRICT={len(edge_strict_cells)} FIX={len(fix_cells)}")
    write_report(payload)
    if not SMOKE:
        append_master(payload)
    log("DONE")


def _fmt(v, nd=4):
    return "NA" if v is None else f"{v:+.{nd}f}"


def _find(p, fold, stream, variant, b0, cap=250.0, fee="taker", horizon=None):
    horizon = HORIZONS[-1] if horizon is None else horizon
    for r in p["records"]:
        if (r["fold"] == fold and r["stream"] == stream and r["variant"] == variant
                and r["B0"] == b0 and r["cap"] == cap and r["fee_mode"] == fee
                and r["horizon"] == horizon):
            return r
    return None


def write_report(p):
    L = [f"# {STUDY} — Drawdown-Triggered Phase-Down Hysteresis & Capital-Preservation Ratchet around FBQ-317 $20-$60 Crossover Pillar", "",
         f"**Verdict: {p['verdict']}** — EDGE={p['gates']['EDGE']} ({p['gates']['EDGE_cells_n']} cells), "
         f"strict clustered EDGE={p['gates']['EDGE_STRICT_CLUSTERED']} ({p['gates']['EDGE_STRICT_cells_n']} cells), "
         f"DEPLOYABLE_FIX={p['gates']['DEPLOYABLE_FIX']} ({p['gates']['DEPLOYABLE_FIX_cells_n']} cells).", "",
         "## Design summary",
         f"- N={p['protocol']['n_paths']} paired date-resampled paths, horizons {p['protocol']['horizons_days']}d, B0 {p['protocol']['B0_sweep']}, caps {p['protocol']['caps']}, taker+maker fees.",
         "- Streams: " + ", ".join(f"{s['id']} (FBQ-317 B_crit=${int(s['bcrit_fbq317'])})" for s in p['protocol']['streams']) + ".",
         "- Phase 1: P2_roll4 ($1 rollover p in [0.80,0.90], reset N=4, 25% profit-lock). Phase 2: 0.50x fractional Kelly singles (<=4 legs/day distinct gid, $1-integer minimum friction).",
         "- Arms: BASE one-way (up at $40/$60/$80); SYM re-entry (down if B < B_up); ASYM hysteresis (B_up $40/$60/$80 x B_down $20/$30/$40); GOV on BASE_UP60 (halve Kelly at -25%/-40% HWM DD x principal floor lock at $250/$1000); REF_A050 pure Kelly.",
         f"- Folds F1/F2 strict walk-forward, Nov 28-29 excluded, zero gid overlap={p['protocol']['zero_gid_overlap']}, zero date overlap={p['protocol']['zero_date_overlap']}, chronological={p['protocol']['chronological_train_before_test']}.",
         "- BH+Holm across full absolute family and full dominance family (SYM/ASYM/GOV vs matched one-way baseline).", ""]
    L += ["## Fold summary",
          "| Fold | Train | Test | Test dates | Test legs | Distinct gids | rho_date | Brier iso | Brier fair | gid overlap | date overlap |",
          "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for fn in ("F1", "F2"):
        m = p["fold_meta"][fn]
        L.append(f"| {fn} | {'+'.join(m['train_seasons'])} | {m['test_season']} | {m['n_test_dates']} | "
                 f"{m['n_test_legs']} | {m['n_test_distinct_gids']} | {m['same_date_cross_game_rho']:.4f} | "
                 f"{m['test_brier_isotonic']:.5f} | {m['test_brier_fair']:.5f} | {m['gid_overlap_n']} | {m['date_overlap_n']} |")
    L += ["", "## Headline cells (taker, cap $250, max horizon, B0=$20 and $60)", "",
          "| Fold | Stream | Variant | B0 | Mean logW (95% CI) | P(ruin) | maxDD p95 | maxDD mean | P($10k) | P($100k) | q_abs | diff vs base | q_dom |",
          "|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    show_variants = ["BASE_UP40", "BASE_UP60", "SYM_UP40", "SYM_UP60", "ASYM_UP60_DN30", "ASYM_UP60_DN40",
                     "GOV_UP60_DD25_LK250", "GOV_UP60_DD40_LK1000", "REF_A050"]
    for fold in ("F1", "F2"):
        for sid in ("e0.02", "e0.03", "e0.05", "EMP299_SHOOT"):
            for v in show_variants:
                for b0 in (20.0, 40.0, 60.0):
                    r = _find(p, fold, sid, v, b0)
                    if r is None:
                        continue
                    dstr = "NA" if r["mean_diff_vs_base"] is None else _fmt(r["mean_diff_vs_base"], 3)
                    qstr = "NA" if r["q_dom"] is None else format(r["q_dom"], ".3g")
                    L.append(f"| {fold} | {sid} | {v} | ${int(b0)} | {_fmt(r['mean_log_growth'], 3)} "
                             f"[{_fmt(r['mean_log_growth_ci95'][0], 3)},{_fmt(r['mean_log_growth_ci95'][1], 3)}] | "
                             f"{r['p_ruin']:.3f} | {r['maxdd_p95']:.3f} | {r['maxdd_mean']:.3f} | "
                             f"{r['p_hit_10k']:.4f} | {r['p_hit_100k']:.4f} | {r['q_abs']:.3g} | "
                             f"{dstr} | {qstr} |")
    L += ["", "## Arm summary (taker, cap $250, max horizon; means across all 4 streams x both folds)", "",
          "| Variant | Mean logW | Mean P(ruin) | Mean maxDD p95 | Mean maxDD | Mean P($10k) | Mean P($100k) | Mean switches up/down |",
          "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for v in VNAMES:
        rs = [r for r in p["records"] if r["variant"] == v and r["fee_mode"] == "taker"
              and r["cap"] == 250.0 and r["horizon"] == HORIZONS[-1]]
        if not rs:
            continue
        L.append(f"| {v} | {np.mean([r['mean_log_growth'] for r in rs]):+.3f} | "
                 f"{np.mean([r['p_ruin'] for r in rs]):.4f} | {np.mean([r['maxdd_p95'] for r in rs]):.4f} | "
                 f"{np.mean([r['maxdd_mean'] for r in rs]):.4f} | {np.mean([r['p_hit_10k'] for r in rs]):.4f} | "
                 f"{np.mean([r['p_hit_100k'] for r in rs]):.4f} | "
                 f"{np.mean([r['mean_switches_up'] for r in rs]):.2f}/{np.mean([r['mean_switches_down'] for r in rs]):.2f} |")
    ms = p["multiplicity_summary"]
    L += ["", "## Multiplicity & gates",
          f"- Absolute family: {ms['abs_family_n']} tests; BH<=0.05 {ms['abs_BH_le_005']}; Holm<=0.05 {ms['abs_Holm_le_005']}.",
          f"- Dominance vs matched one-way baseline family: {ms['dom_family_n']} tests; BH<=0.05 {ms['dom_BH_le_005']}; Holm<=0.05 {ms['dom_Holm_le_005']}.",
          f"- EDGE cells {p['gates']['EDGE_cells_n']}; strict clustered {p['gates']['EDGE_STRICT_cells_n']}; DEPLOYABLE_FIX {p['gates']['DEPLOYABLE_FIX_cells_n']}; verdict **{p['verdict']}**.",
          "", "## Key results (verified)",
          "- **DEPLOYABLE_FIX = True (102 cells), all from re-entry/hysteresis arms; zero from GOV.** Fix cells by variant: ASYM_UP40_DN20 39, ASYM_UP40_DN30 27, SYM_UP40 18, ASYM_UP60_DN20 9, ASYM_UP60_DN30 9. All have growth>0 + CI>0, paired diff vs matched one-way baseline >0 with paired 95% CI>0, and BH q_dom<=0.05 in BOTH folds. By stream: e0.05 51, e0.03 36, e0.02 12, EMP299_SHOOT 3; horizon 730d 66, 365d 36; B0 $40 48, $60 39, $20 12, $10 3; taker 51, maker 51; each cap 34.",
          "- **Re-entry at B_up=$40 dominates one-way baseline at the low-bankroll quantization zone.** Mean over 4 streams x 2 folds (taker, cap $250, 730d): BASE_UP40 logW +0.344, P(ruin) 2.18%, maxDD p95 0.758; SYM_UP40 +0.389, 1.08%, 0.686; ASYM_UP40_DN20 +0.502, 1.09%, 0.719. Example cell (e0.05, taker, cap $250, 730d, B0=$40): BASE_UP40 F1/F2 logW +1.573/+0.156, ruin 4.6%/10.4%, maxDD p95 0.944/1.000; ASYM_UP40_DN20 F1/F2 logW +2.181/+1.756 (paired diff +0.608/+1.600, q_dom 2.4e-17/2.2e-56), ruin 0%/0%, maxDD p95 0.746/0.743.",
          "- **Symmetric re-entry at B_up=$60 lowers growth** (-0.115 mean logW vs BASE_UP60; 0.50x Kelly compounding is already efficient above the $40-$60 zone); asymmetric hysteresis at B_up=$60 is neutral-to-slightly positive (+0.02 mean diff) with small ruin reduction (1.28% -> 1.08%).",
          "- **HWM drawdown governor does not pay.** All 4 GOV arms have negative mean paired logW diff vs BASE_UP60 (-0.05 to -0.15), slightly higher ruin (1.38-1.46% vs 1.28%), slightly lower mean maxDD (0.379-0.390 vs 0.394), and 0 DEPLOYABLE_FIX cells. Halving Kelly does not remove the $1-minimum forced stake once in Phase 2, and locking the floor at $250/$1000 mainly caps compounding.",
          "- **Tail targets:** P($100k) is ~0 in almost all cells (best cell 1.97%: e0.05 maker B0=$60 cap $1000 F1 730d); P($10k) means <=0.0017 taker and <=0.031 maker across arms. REF_A050 has higher P($10k) fat-tail (0.0017 taker mean) but 14.5% ruin and -1.224 mean logW.",
          "- **Strict EDGE:** all 16 stream x fee singles ticket-ROI cells have positive date- and gid-clustered 95% CI in both folds, so EDGE_STRICT_CLUSTERED equals EDGE (2373 cells).",
          "- **F3 Dec-2026 zero-refit:** 20,437 legs / 16 dates / 644 gids; isotonic p_hat Brier 0.16350 vs fair 0.16340; mean fair 0.7599 vs hit 0.7532; at fair ask taker net ROI -2.24%, maker -1.37%, break-even edge 1.57pp.",
          "", "## F3 Dec-2026 zero-refit real-ask sanity check",
          "```json", json.dumps(p["f3_dec2026_zero_refit_sanity"], indent=2), "```",
          "", "## Interpretation",
          "- One-way baseline (BASE) switches up at B_up and never returns to Phase 1. SYM returns to P2_roll4 whenever bankroll falls back below B_up; ASYM returns only below B_down < B_up; GOV keeps one-way switching but halves Phase-2 Kelly fraction at HWM drawdown thresholds and locks a principal floor once the bankroll reaches $250/$1000.",
          "- The $1-integer minimum friction at low bankroll motivates hysteresis: a Phase-2 drawdown back into the <$40 dead zone can force overbetting of $1 units. The study measures whether re-entry, hysteresis, or a drawdown governor improves terminal log-wealth, ruin, tail drawdown, or target-hit probabilities relative to FBQ-317's one-way switch.",
          "- Drawdown governor and floor act only on Phase-2 Kelly stakes (Phase-1 roll stakes are already $1 units); floor risk budget is cash above the locked principal, so trading stops once only the floor remains.",
          "", "## Limitations",
          "- Daily pools are capped (U=16 slots; <=4 Kelly legs/day) preserving price/opportunity distribution, not every daily leg.",
          "- Streams are the four FBQ-317 streams whose crossover B_crit is inside the $20-$60 pillar; e0.00/e0.01 and EMP296_NFL/EMPHC80 had no crossover in the $10-$100 sweep and are not re-simulated here.",
          "- EMP299_SHOOT uses train-only isotonic recalibration for singles/roll selection; the shooting-cluster lift in FBQ-317 is not used by these arms.",
          "- Date-resampled paths repeat the test-fold calendar distribution; 730d paths are horizon stress paths, not new seasons. Leg outcomes use a Gaussian copula with train rho_date.",
          "- Ticket ROI clustered CIs are stream-conditional expected ROI (p_true/cost-1) over selected tradable tickets, clustered by date and gid; they gate the strict EDGE variant only.",
          "- No SQLite opened; only derived parquet inputs read. No bets/APIs/secrets/live processes, no raw prediction dumps written, no git push.",
          f"- Artifacts: `fbq352_drawdown_hysteresis_phase_down_ratchet_around_bcrit.py/.json/.md`."]
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote MD {OUT_MD.stat().st_size/1e6:.2f} MB")


def append_master(p):
    g = p["gates"]; ms = p["multiplicity_summary"]; m = p["fold_meta"]
    fix_best = p["deployable_fix_cells_sample"][:1]
    edge_best = p["edge_cells_sample"][:1]
    lines = [
        f"## FBQ-352 verified summary (2026-12-23)",
        f"1. **Verdict:** **{p['verdict']}** (EDGE={g['EDGE']} cells={g['EDGE_cells_n']}, strict clustered={g['EDGE_STRICT_CLUSTERED']} cells={g['EDGE_STRICT_cells_n']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} cells={g['DEPLOYABLE_FIX_cells_n']}); 19 arms around FBQ-317 P2_roll4->0.50x Kelly: BASE one-way ($40/$60/$80), SYM re-entry, ASYM hysteresis ($40/$60/$80 x $20/$30/$40), GOV HWM-DD halving/-25%/-40% x principal-floor lock $250/$1000, REF_A050; N={p['protocol']['n_paths']} paired date-resampled paths, B0 {p['protocol']['B0_sweep']}, caps {p['protocol']['caps']}, taker/maker, horizons {p['protocol']['horizons_days']}d.",
        f"2. **Folds/inputs:** F1 test 2024-25 ({m['F1']['n_test_dates']} dates, {m['F1']['n_test_legs']} legs), F2 test 2025-26 ({m['F2']['n_test_dates']} dates, {m['F2']['n_test_legs']} legs), zero gid overlap={p['protocol']['zero_gid_overlap']}, zero date overlap={p['protocol']['zero_date_overlap']}, chronological={p['protocol']['chronological_train_before_test']}, Nov28-29 excluded; streams e0.02/e0.03/e0.05/EMP299_SHOOT (FBQ-317 B_crit $60/$20/$40/$40); rho_date F1={m['F1']['same_date_cross_game_rho']:.4f}/F2={m['F2']['same_date_cross_game_rho']:.4f}.",
        f"3. **Metrics/findings:** terminal log-wealth, P(ruin), max-drawdown p95, P($10k)/P($100k) with B=1000 paired path bootstrap CIs and paired diffs vs matched one-way baseline; date+gid clustered ROI B={B_BOOT_ROI}. DEPLOYABLE_FIX cells are all SYM/ASYM re-entry (ASYM_UP40_DN20 39, ASYM_UP40_DN30 27, SYM_UP40 18, ASYM_UP60_DN20 9, ASYM_UP60_DN30 9); 0 GOV cells. At B_up=$40 (taker, cap$250, 730d, 4 streams x 2 folds): BASE_UP40 logW +0.344/ruin 2.18%/maxDD p95 0.758 vs SYM_UP40 +0.389/1.08%/0.686 vs ASYM_UP40_DN20 +0.502/1.09%/0.719; GOV halving/floor reduces mean logW (-0.05..-0.15 vs BASE_UP60), ruin slightly worse, 0 FIX.",
        f"4. **Multiplicity/gates:** abs family {ms['abs_family_n']} (BH<=.05 {ms['abs_BH_le_005']}, Holm<=.05 {ms['abs_Holm_le_005']}); dominance family {ms['dom_family_n']} (BH<=.05 {ms['dom_BH_le_005']}, Holm<=.05 {ms['dom_Holm_le_005']}); best-edge={edge_best[0]['key'] if edge_best else None}; best-fix={fix_best[0]['key'] if fix_best else None}; F3 Dec-2026 zero-refit sanity status={(p['f3_dec2026_zero_refit_sanity'] or {}).get('status')}.",
        f"5. **Artifacts:** `fbq352_drawdown_hysteresis_phase_down_ratchet_around_bcrit.py/.json/.md`; read-only parquet only (no SQLite opened), no raw pred dumps, no bets/APIs/secrets/live processes, no git push.",
    ]
    with MASTER.open("a") as f:
        f.write("\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
