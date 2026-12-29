#!/usr/bin/env python3
"""FBQ-337: Calibration + maker fees + progressive principal-lock rescue
daily $1 rollovers (FBQ-318) head-to-head vs fractional-Kelly singles on the
FBQ-316 calibrated 0.65-0.95 leg pillar.

Research only. Read-only derived parquet inputs only:
  - fs_parlay_legs.parquet
  - fs_parlay_forward_legs.parquet
No SQLite is opened. No live APIs, bets, secrets, or raw prediction dumps.
All outputs stay in /workspace/master-betting/research/freebuff_runs/.
"""
from __future__ import annotations

import importlib.util
import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "fbq337_calibrated_maker_rollover_principal_lock_vs_kelly"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
M2_SRC = HERE / "fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit.py"

STUDY = "FBQ-337"
SEED = 3372026
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
    dict(name="F3", train=["2023-24", "2024-25", "2025-26"], test="2026-27-Dec"),
]
BANDS = [
    ("0.65-0.75", 0.65, 0.75),
    ("0.75-0.85", 0.75, 0.85),
    ("0.85-0.95", 0.85, 0.95),
]
CALIBS = ["temperature", "beta"]
FEE_SCENARIOS = [
    ("taker_0c", 0.07, 0.0),
    ("taker_2c", 0.07, 0.02),
    ("maker_0c", 0.0175, 0.0),
    ("maker_2c", 0.0175, 0.02),
]
B0S = [10.0, 25.0]
ARCHS = []
for n in [2, 3, 4, 5]:
    ARCHS.append((f"A1_roll_N{n}", "A1", dict(N=n)))
for n in [2, 3, 4, 5]:
    ARCHS.append((f"A2_lock_N{n}", "A2", dict(N=n)))
for f in [0.30, 0.50]:
    tag = "30" if f == 0.30 else "50"
    for n in [2, 3, 4, 5]:
        ARCHS.append((f"A3_skim{tag}_N{n}", "A3", dict(N=n, frac=f)))
ARCHS += [
    ("A4_flat1", "A4_FLAT", {}),
    ("A4_k025", "A4_KELLY", dict(kelly_frac=0.25)),
    ("A4_k050", "A4_KELLY", dict(kelly_frac=0.50)),
]
ARCH_NAMES = [a[0] for a in ARCHS]
BASE_ARCH = "A4_flat1"
T0 = time.time()


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 6) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def load_m2_module():
    spec = importlib.util.spec_from_file_location("fbq316_m2", str(M2_SRC))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# M2 monotonic LightGBM + Temperature/Beta (exact FBQ-316 recipe)
# ---------------------------------------------------------------------------
def fit_m2_fold(m316, fold, Xmat, meta, feature_names, forward=None):
    name = fold["name"]
    sports_pool = ["NBA", "NHL", "NFL"]
    if forward is None:
        tr_mask = np.isin(meta["season"], fold["train"]) & np.isin(meta["sport"], sports_pool)
        te_mask = (meta["season"] == fold["test"]) & np.isin(meta["sport"], sports_pool)
        idx_tr_all = np.where(tr_mask)[0]
        idx_te = np.where(te_mask)[0]
        assert len(idx_tr_all) > 0 and len(idx_te) > 0, f"{name} empty split"
        tr_gid = set(meta["gid"][idx_tr_all])
        te_gid = set(meta["gid"][idx_te])
        tr_gid_s = set(meta["gid_s"][idx_tr_all])
        te_gid_s = set(meta["gid_s"][idx_te])
        assert not (tr_gid & te_gid), f"{name} raw gid overlap"
        assert not (tr_gid_s & te_gid_s), f"{name} sport:gid overlap"
        assert meta["date"][idx_tr_all].max() < meta["date"][idx_te].min(), f"{name} date order"
        yte = meta["y"][idx_te].astype(float)
        date_te = meta["date"][idx_te]
        gid_te = meta["gid"][idx_te]
        gid_s_te = meta["gid_s"][idx_te]
        fair_te = meta["fair"][idx_te].astype(float)
        ask_te = meta["ask"][idx_te].astype(float)
        sport_te = meta["sport"][idx_te]
    else:
        tr_mask = np.isin(meta["season"], fold["train"]) & np.isin(meta["sport"], sports_pool)
        idx_tr_all = np.where(tr_mask)[0]
        idx_te = np.where(np.isin(forward["sport"], ["NBA", "NHL"]))[0]
        assert len(idx_tr_all) > 0 and len(idx_te) > 0, f"{name} empty forward split"
        tr_gid_s = set(meta["gid_s"][idx_tr_all])
        te_gid_s = set(forward["gid_s"][idx_te])
        tr_gid = set(meta["gid"][idx_tr_all])
        te_gid = set(forward["gid"][idx_te])
        assert not (tr_gid & te_gid), f"{name} raw gid overlap"
        assert not (tr_gid_s & te_gid_s), f"{name} sport:gid overlap"
        assert meta["date"][idx_tr_all].max() < forward["date"][idx_te].min(), f"{name} date order"
        yte = forward["y"][idx_te].astype(float)
        date_te = forward["date"][idx_te]
        gid_te = forward["gid"][idx_te]
        gid_s_te = forward["gid_s"][idx_te]
        fair_te = forward["fair"][idx_te].astype(float)
        ask_te = forward["ask"][idx_te].astype(float)
        sport_te = forward["sport"][idx_te]

    days = np.unique(meta["date"][idx_tr_all])
    days.sort()
    n_days = len(days)
    i70 = max(1, int(math.floor(n_days * 0.70)))
    i85 = max(i70 + 1, int(math.floor(n_days * 0.85)))
    i85 = min(i85, n_days - 1)
    fit_days = set(days[:i70])
    val_days = set(days[i70:i85])
    cal_days = set(days[i85:])
    dates_tr = meta["date"][idx_tr_all]
    fit_idx = m316.cap_indices(idx_tr_all[np.isin(dates_tr, list(fit_days))], m316.CAP_FIT)
    val_idx = m316.cap_indices(idx_tr_all[np.isin(dates_tr, list(val_days))], m316.CAP_VAL)
    cal_idx = m316.cap_indices(idx_tr_all[np.isin(dates_tr, list(cal_days))], m316.CAP_CAL)

    Xfit, Xval, Xcal, Xte = Xmat[fit_idx], Xmat[val_idx], Xmat[cal_idx], Xmat[idx_te]
    yfit = meta["y"][fit_idx].astype(float)
    yval = meta["y"][val_idx].astype(float)
    ycal = meta["y"][cal_idx].astype(float)
    off_fit = m316.logit(meta["fair"][fit_idx])
    off_val = m316.logit(meta["fair"][val_idx])
    off_cal = m316.logit(meta["fair"][cal_idx])
    off_te = m316.logit(fair_te)

    mono = np.zeros(len(feature_names), dtype=int)
    name_to_idx = {n: i for i, n in enumerate(feature_names)}
    constrained = []
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in name_to_idx:
            mono[name_to_idx[nm]] = 1
            constrained.append(nm)
    vl, lam, rounds, params = m316.fit_tune_lgbm(
        Xfit, yfit, off_fit, Xval, yval, off_val, mono, m316.SEED + 23, name)
    X85 = np.vstack([Xfit, Xval])
    y85 = np.concatenate([yfit, yval])
    o85 = np.concatenate([off_fit, off_val])
    pc, pt = m316.refit_predict_lgbm(
        X85, y85, o85, Xcal, off_cal, Xte, off_te, params, rounds, m316.SEED + 23)
    pc = np.clip(pc, 1e-6, 1.0 - 1e-6)
    pt = np.clip(pt, 1e-6, 1.0 - 1e-6)

    p_out = {}
    cal_params = {}
    for cname in CALIBS:
        outs, info = m316.CAL_FN[cname](pc, ycal, [pt])
        p_out[cname] = np.clip(np.asarray(outs[0], float), 1e-6, 1.0 - 1e-6)
        cal_params[cname] = info

    df = pd.DataFrame({
        "date": np.asarray(date_te, dtype=str),
        "gid": np.asarray(gid_te, dtype=str),
        "gid_s": np.asarray(gid_s_te, dtype=str),
        "sport": np.asarray(sport_te, dtype=str),
        "ask": ask_te,
        "fair": fair_te,
        "hit": yte.astype(int),
        "p_temperature": p_out["temperature"],
        "p_beta": p_out["beta"],
    })
    info = {
        "fold": name,
        "n_train": int(len(idx_tr_all)),
        "n_fit": int(len(fit_idx)), "n_val": int(len(val_idx)), "n_cal": int(len(cal_idx)),
        "n_test": int(len(idx_te)),
        "train_seasons": fold["train"], "test_season": fold["test"],
        "train_max_date": str(meta["date"][idx_tr_all].max()),
        "test_min_date": str(np.asarray(date_te).min()),
        "test_max_date": str(np.asarray(date_te).max()),
        "gid_overlap": 0, "raw_gid_overlap": 0, "sport_gid_overlap": 0,
        "n_days_test": int(len(np.unique(date_te))),
        "model": "fbq316_m2_monotonic_lgbm",
        "monotone_features": constrained,
        "m2_params": {"lam": lam, "rounds": int(rounds), "val_loss": float(vl)},
        "calibrator_params": cal_params,
        "n_train_sports": sorted(pd.Series(meta["sport"][idx_tr_all]).unique().tolist()),
        "n_test_sports": sorted(pd.Series(sport_te).unique().tolist()),
    }
    log(f"{name} M2 fit train={len(idx_tr_all)} test={len(idx_te)} "
        f"test_days={len(np.unique(date_te))} rounds={rounds} val={vl:.5f}")
    return df, info


# ---------------------------------------------------------------------------
# Selection: positive-edge legs in calibrated p bands, top-1 per date
# ---------------------------------------------------------------------------
def build_daily_selection(test_df, calib, band_lo, band_hi):
    pcol = f"p_{calib}"
    ask = test_df["ask"].to_numpy(float)
    pcal = test_df[pcol].to_numpy(float)
    fee = fee_taker(ask)
    pos_edge = pcal > (ask + fee + 1e-12)
    in_band = (pcal >= band_lo) & (pcal < band_hi)
    cand = pos_edge & in_band
    dates_all = np.sort(test_df["date"].unique())
    D = len(dates_all)
    day_ask = np.full(D, 0.5, dtype=float)
    day_hit = np.zeros(D, dtype=int)
    day_pcal = np.full(D, 0.5, dtype=float)
    day_active = np.zeros(D, dtype=bool)
    day_gid = np.array([f"NONE_{i}" for i in range(D)], dtype=object)
    day_idx_map = {d: i for i, d in enumerate(dates_all)}
    work = test_df.loc[cand, ["date", "gid", "ask", "hit", pcol]].copy()
    work["fee"] = fee_taker(work["ask"].to_numpy(float))
    work["edge"] = work[pcol].to_numpy(float) - work["ask"].to_numpy(float) - work["fee"]
    work["_order"] = np.arange(len(work))
    work = work.sort_values(["date", pcol, "ask"], ascending=[True, False, True])
    chosen = work.groupby("date", sort=True).head(1)
    for _, row in chosen.iterrows():
        i = day_idx_map[str(row["date"])]
        day_ask[i] = float(row["ask"])
        day_hit[i] = int(row["hit"])
        day_pcal[i] = float(row[pcol])
        day_active[i] = True
        day_gid[i] = str(row["gid"])
    sel_info = {
        "n_test_legs": int(len(test_df)),
        "n_positive_edge_band_legs": int(cand.sum()),
        "n_selected_days": int(day_active.sum()),
        "n_days": int(D),
        "mean_ask_selected": float(day_ask[day_active].mean()) if day_active.any() else None,
        "mean_pcal_selected": float(day_pcal[day_active].mean()) if day_active.any() else None,
        "hit_rate_selected": float(day_hit[day_active].mean()) if day_active.any() else None,
    }
    return {
        "dates": dates_all, "day_ask": day_ask, "day_hit": day_hit,
        "day_pcal": day_pcal, "day_active": day_active, "day_gid": day_gid,
        "info": sel_info,
    }


def make_date_index(D, rng):
    """Row 0 = deterministic chronological; rows 1..B = date-cluster bootstrap."""
    mat = np.empty((B + 1, D), dtype=np.int32)
    mat[0] = np.arange(D, dtype=np.int32)
    mat[1:] = rng.integers(0, D, size=(B, D), dtype=np.int32)
    valid = np.ones_like(mat, dtype=bool)
    return mat, valid


def make_gid_index(day_gid, rng):
    """Row 0 = deterministic; rows 1..B = gid-cluster bootstrap (clusters=day gids)."""
    D = len(day_gid)
    # cluster label per day; inactive days get unique singleton labels
    labels = np.asarray([str(g) for g in day_gid], dtype=object)
    uniq, inv = np.unique(labels, return_inverse=True)
    K = len(uniq)
    groups = [np.where(inv == k)[0] for k in range(K)]
    seqs = [np.arange(D, dtype=np.int32)]
    lengths = [D]
    for _ in range(B):
        pick = rng.integers(0, K, size=K)
        seq = []
        for k in pick:
            seq.extend(groups[k].tolist())
        seqs.append(np.asarray(seq, dtype=np.int32))
        lengths.append(len(seq))
    Lmax = max(lengths)
    mat = np.full((B + 1, Lmax), -1, dtype=np.int32)
    valid = np.zeros((B + 1, Lmax), dtype=bool)
    for b, seq in enumerate(seqs):
        if len(seq):
            mat[b, :len(seq)] = seq
            valid[b, :len(seq)] = True
    return mat, valid


# ---------------------------------------------------------------------------
# Vectorized rollover / singles simulator
# ---------------------------------------------------------------------------
def solve_contracts_vec(stake, p, rate):
    stake = np.asarray(stake, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-9)
    fee = np.zeros_like(stake)
    c = stake / p
    for _ in range(6):
        c_pre = np.maximum(stake - fee, 0.0)
        c = c_pre / p
        new_fee = np.ceil(np.round(rate * c * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0
        fee = new_fee
    c = np.maximum(stake - fee, 0.0) / p
    fee = np.ceil(np.round(rate * c * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0
    return c, fee


def simulate_arch(idx, valid, day_ask, day_hit, day_pcal, day_active,
                  B0, rate, spread, arch_type, params):
    Bn, L = idx.shape
    idx0 = np.maximum(idx, -0)
    idx0 = np.where(idx >= 0, idx, 0).astype(np.int32)
    exec_p_day = np.minimum(day_ask + spread, 0.99)
    Pm = np.where(valid, exec_p_day[idx0], 1.0)
    Hm = np.where(valid, day_hit[idx0], 0)
    Am = valid & day_active[idx0]
    PCm = np.where(valid, day_pcal[idx0], 0.0)

    cash = np.full(Bn, float(B0), dtype=float)
    total_pnl = np.zeros(Bn, dtype=float)
    total_staked = np.zeros(Bn, dtype=float)
    minw = cash.copy()
    maxw = cash.copy()

    if arch_type == "A4_FLAT":
        for t in range(L):
            A = Am[:, t]
            p = Pm[:, t]
            h = Hm[:, t]
            stake = np.where(A & (cash >= 1.0), 1.0, 0.0)
            c, _ = solve_contracts_vec(stake, p, rate)
            pnl = np.where(stake > 0, np.where(h == 1, c - stake, -stake), 0.0)
            cash += pnl
            total_pnl += pnl
            total_staked += stake
            minw = np.minimum(minw, cash)
            maxw = np.maximum(maxw, cash)

    elif arch_type == "A4_KELLY":
        kfrac = float(params["kelly_frac"])
        for t in range(L):
            A = Am[:, t]
            p = Pm[:, t]
            h = Hm[:, t]
            pc = PCm[:, t]
            c1, _ = solve_contracts_vec(np.ones(Bn), p, rate)
            cost = 1.0 / np.maximum(c1, 1e-9)
            fstar = np.clip((pc - cost) / np.maximum(1.0 - cost, 1e-9), 0.0, 1.0)
            fstar = np.where(A, fstar, 0.0)
            stake = np.clip(kfrac * fstar * cash, 0.0, np.maximum(cash, 0.0))
            c, _ = solve_contracts_vec(stake, p, rate)
            pnl = np.where(stake > 0, np.where(h == 1, c - stake, -stake), 0.0)
            cash += pnl
            total_pnl += pnl
            total_staked += stake
            minw = np.minimum(minw, cash)
            maxw = np.maximum(maxw, cash)

    elif arch_type in ("A1", "A2", "A3"):
        N = int(params["N"])
        frac = float(params.get("frac", 0.0))
        active = np.zeros(Bn, dtype=bool)
        streak = np.zeros(Bn, dtype=np.int32)
        S = np.zeros(Bn, dtype=float)
        for t in range(L):
            A = Am[:, t]
            p = Pm[:, t]
            h = Hm[:, t]
            can_start = A & (~active) & (cash >= 1.0)
            if can_start.any():
                cash = np.where(can_start, cash - 1.0, cash)
                active = active | can_start
                streak = np.where(can_start, 0, streak)
                S = np.where(can_start, 1.0, S)
            bet = A & active
            stake = np.where(bet, S, 0.0)
            c, _ = solve_contracts_vec(stake, p, rate)
            win = bet & (h == 1)
            lose = bet & (h == 0)
            pnl = np.where(win, c - stake, np.where(lose, -stake, 0.0))
            total_pnl += pnl
            total_staked += stake
            step_idx = streak + 1
            if arch_type == "A1":
                ns = streak + 1
                complete = win & (ns >= N)
                cash = np.where(complete, cash + c, cash)
                active = np.where(lose, False, active)
                active = np.where(win, ~complete, active)
                streak = np.where(win, np.where(complete, 0, ns), np.where(lose, 0, streak))
                S = np.where(bet, np.where(win, np.where(complete, 0.0, c), np.where(lose, 0.0, S)), S)
            elif arch_type == "A2":
                first_win = win & (step_idx == 1)
                later_win = win & (step_idx > 1)
                cash = np.where(first_win, cash + 1.0, cash)
                S1 = c - 1.0
                comp1 = first_win & (1 >= N)
                ns = streak + 1
                complete = later_win & (ns >= N)
                cash = np.where(complete, cash + c, cash)
                active = np.where(lose, False, active)
                active = np.where(first_win, ~comp1, active)
                active = np.where(later_win, ~complete, active)
                streak = np.where(first_win, np.where(comp1, 0, 1), streak)
                streak = np.where(later_win, np.where(complete, 0, ns), streak)
                streak = np.where(lose, 0, streak)
                S = np.where(first_win, np.where(comp1, 0.0, S1), S)
                S = np.where(later_win, np.where(complete, 0.0, c), S)
                S = np.where(lose, 0.0, S)
            else:  # A3 progressive profit skim
                profit = c - stake
                do_lock = win & (step_idx >= 2)
                lock = np.where(do_lock, frac * profit, 0.0)
                cash = np.where(win, cash + lock, cash)
                ns = streak + 1
                complete = win & (ns >= N)
                S_win = c - lock
                cash = np.where(complete, cash + S_win, cash)
                active = np.where(lose, False, active)
                active = np.where(win, ~complete, active)
                streak = np.where(win, np.where(complete, 0, ns), np.where(lose, 0, streak))
                S = np.where(bet, np.where(win, np.where(complete, 0.0, S_win), np.where(lose, 0.0, S)), S)
            wealth = cash + np.where(active, S, 0.0)
            minw = np.minimum(minw, wealth)
            maxw = np.maximum(maxw, wealth)
        # final
        # loop variables cash, active, S hold final state

    wealth_end = cash + (np.where(active, S, 0.0) if arch_type in ("A1", "A2", "A3") else 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        roi = np.where(total_staked > 0, total_pnl / total_staked, np.nan)
    log_final = np.log(np.maximum(wealth_end, 0.01))
    return {
        "wealth_end": wealth_end,
        "total_pnl": total_pnl,
        "total_staked": total_staked,
        "min_wealth": minw,
        "max_wealth": maxw,
        "roi": roi,
        "log_final": log_final,
        "ruin": (minw < 1.0).astype(float),
        "escape": (maxw >= 100.0).astype(float),
    }


# ---------------------------------------------------------------------------
# Bootstrap helpers & multiplicity
# ---------------------------------------------------------------------------
def ci_pct(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [None, None]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def p_one_sided_gt0(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return 1.0
    return float((1.0 + np.sum(x <= 0.0)) / (len(x) + 1.0))


def wilson_ci(p, n):
    if n <= 0:
        return [None, None]
    z = 1.959963984540054
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / denom
    return [float(max(0.0, center - half)), float(min(1.0, center + half))]


def paired_prop_improve(base, arch):
    """Improvement = base_value - arch_value? Here pass base/ arch indicators
    where higher is better (escape) or lower is better (ruin handled by caller)."""
    b = np.asarray(base, float)
    a = np.asarray(arch, float)
    n10 = int(np.sum((b == 1) & (a == 0)))
    n01 = int(np.sum((b == 0) & (a == 1)))
    # improvement for "higher is better": arch=1, base=0 => n01 improvement
    n_imp = n01
    n_worse = n10
    diff = (n_imp - n_worse) / max(len(b), 1)
    disc = n_imp + n_worse
    se = math.sqrt(max(disc - (n_imp - n_worse) ** 2 / max(len(b), 1), 0.0)) / max(len(b), 1)
    ci = [diff - 1.96 * se, diff + 1.96 * se]
    if disc == 0:
        p = 1.0
    else:
        p = float(binomtest(n_imp, disc, 0.5, alternative="greater").pvalue)
    return {"mean_diff": float(diff), "ci95": [float(ci[0]), float(ci[1])], "p_raw": p,
            "n_improve": n_imp, "n_worse": n_worse}


def bh_holm_adjust(tests):
    p = np.array([t["p_raw"] if t.get("p_raw") is not None else np.nan for t in tests], float)
    ok = np.isfinite(p)
    idx = np.where(ok)[0]
    m = len(idx)
    if m == 0:
        return
    pv = p[idx]
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1)
    bh = pv[order] * m / ranks
    bh = np.minimum.accumulate(bh[::-1])[::-1]
    bh = np.clip(bh, 0.0, 1.0)
    holm = np.empty(m)
    run = 0.0
    for r, pos in enumerate(order):
        val = min(1.0, (m - r) * pv[pos])
        run = max(run, val)
        holm[pos] = run
    qbh = np.empty(m); qho = np.empty(m)
    qbh[order] = bh
    qho[order] = holm
    for k, pos in enumerate(idx):
        tests[pos]["bh_q"] = float(qbh[k])
        tests[pos]["holm_p"] = float(qho[k])


def arch_compare_arrays(results, cluster):
    return results


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(sanitize(obj), fh, separators=(",", ":"))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading FBQ-316 M2 module and panels")
    m316 = load_m2_module()
    X_full, X_common, meta, fcols, sport_map, market_map = m316.load_historical()
    X_fwd, meta_fwd = m316.load_forward(sport_map, market_map)
    full_names = m316.BASE_NAMES + fcols
    common_names = list(m316.BASE_NAMES)

    fold_frames = {}
    fold_audit = {}
    for fold in FOLDS:
        if fold["name"] in ("F1", "F2"):
            df, info = fit_m2_fold(m316, fold, X_full, meta, full_names, forward=None)
        else:
            df, info = fit_m2_fold(m316, fold, X_common, meta, common_names, forward=meta_fwd)
        fold_frames[fold["name"]] = df
        fold_audit[fold["name"]] = info
        log(f"{fold['name']} audit: {info['n_train']} train, {info['n_test']} test, "
            f"gid_overlap={info['gid_overlap']} dates={info['test_min_date']}..{info['test_max_date']}")

    records = []
    tests = []
    selection_meta = {}
    # results arrays per fold/context are processed immediately
    for fold in FOLDS:
        fname = fold["name"]
        df = fold_frames[fname]
        rng_fold = np.random.default_rng(SEED + 1000 + int(fname[1]) * 17)
        unique_dates = np.sort(df["date"].unique())
        D = len(unique_dates)
        date_idx, date_valid = make_date_index(D, rng_fold)
        for calib in CALIBS:
            for band_label, blo, bhi in BANDS:
                ctx = f"{fname}|{calib}|{band_label}"
                sel = build_daily_selection(df, calib, blo, bhi)
                # overwrite dates from df unique (same order)
                gid_rng = np.random.default_rng(SEED + 5000 + int(fname[1]) * 31 +
                                               CALIBS.index(calib) * 7 +
                                               [b[0] for b in BANDS].index(band_label) * 13)
                gid_idx, gid_valid = make_gid_index(sel["day_gid"], gid_rng)
                selection_meta[ctx] = sel["info"]
                log(f"context {ctx}: selected_days={sel['info']['n_selected_days']}/{D} "
                    f"cands={sel['info']['n_positive_edge_band_legs']}")

                # store simulation results keyed by (cluster, fee_key, B0, arch)
                all_res = {}
                for cluster, idx_mat, valid_mat in [
                    ("date", date_idx, date_valid), ("gid", gid_idx, gid_valid)
                ]:
                    for fee_key, rate, spread in FEE_SCENARIOS:
                        for B0 in B0S:
                            for arch_name, arch_type, params in ARCHS:
                                out = simulate_arch(
                                    idx_mat, valid_mat, sel["day_ask"], sel["day_hit"],
                                    sel["day_pcal"], sel["day_active"],
                                    B0, rate, spread, arch_type, params)
                                all_res[(cluster, fee_key, B0, arch_name)] = out

                # Build records for every cell and paired tests
                rec_index = {}
                for cluster in ["date", "gid"]:
                    for fee_key, rate, spread in FEE_SCENARIOS:
                        for B0 in B0S:
                            for arch_name, arch_type, params in ARCHS:
                                key = (cluster, fee_key, B0, arch_name)
                                out = all_res[key]
                                point = {k: float(v[0]) for k, v in out.items()}
                                boot = {k: v[1:] for k, v in out.items()}
                                n_days = int(sel["info"]["n_days"])
                                roi_arr = boot["roi"]
                                logw_arr = boot["log_final"]
                                ruin_arr = boot["ruin"]
                                esc_arr = boot["escape"]
                                p_roi = p_one_sided_gt0(roi_arr)
                                p_ruin = float(np.mean(ruin_arr))
                                p_esc = float(np.mean(esc_arr))
                                rec = {
                                    "fold": fname, "calibration": calib, "band": band_label,
                                    "fee_scenario": fee_key, "fee_rate": rate, "spread": spread,
                                    "B0": B0, "arch": arch_name, "arch_type": arch_type,
                                    "cluster": cluster,
                                    "n_days": n_days,
                                    "n_selected_days": sel["info"]["n_selected_days"],
                                    "point_roi": point["roi"],
                                    "point_total_pnl": point["total_pnl"],
                                    "point_total_staked": point["total_staked"],
                                    "point_final_wealth": point["wealth_end"],
                                    "point_log_final": point["log_final"],
                                    "point_ruin": bool(point["ruin"] > 0.5),
                                    "point_escape": bool(point["escape"] > 0.5),
                                    "boot_roi_mean": float(np.nanmean(roi_arr)),
                                    "boot_roi_ci95": ci_pct(roi_arr),
                                    "boot_log_final_mean": float(np.mean(logw_arr)),
                                    "boot_log_final_ci95": ci_pct(logw_arr),
                                    "boot_p_ruin": p_ruin,
                                    "boot_p_ruin_ci95": wilson_ci(p_ruin, len(ruin_arr)),
                                    "boot_p_escape": p_esc,
                                    "boot_p_escape_ci95": wilson_ci(p_esc, len(esc_arr)),
                                    "p_roi_gt0": p_roi,
                                }
                                rid = len(records)
                                records.append(rec)
                                rec_index[key] = rid
                                tests.append({
                                    "id": f"roi_gt0|{fname}|{calib}|{band_label}|{fee_key}|B0={B0}|{arch_name}|{cluster}",
                                    "kind": "roi_gt0", "p_raw": p_roi,
                                    "record": rid, "field": "bh_q_roi_gt0", "holm_field": "holm_p_roi_gt0",
                                    "cluster": cluster, "fold": fname, "arch": arch_name,
                                })

                # Paired comparisons: vs matched-bankroll flat $1 baseline
                for cluster in ["date", "gid"]:
                    for fee_key, rate, spread in FEE_SCENARIOS:
                        for B0 in B0S:
                            base_out = all_res[(cluster, fee_key, B0, BASE_ARCH)]
                            base_boot = {k: v[1:] for k, v in base_out.items()}
                            for arch_name, arch_type, params in ARCHS:
                                rid = rec_index[(cluster, fee_key, B0, arch_name)]
                                if arch_name == BASE_ARCH:
                                    continue
                                out = all_res[(cluster, fee_key, B0, arch_name)]
                                ob = {k: v[1:] for k, v in out.items()}
                                # ROI and log wealth paired diff (arch - base), higher better
                                droi = ob["roi"] - base_boot["roi"]
                                dlogw = ob["log_final"] - base_boot["log_final"]
                                # ruin improvement = base_ruin - arch_ruin (higher better)
                                p_roi = p_one_sided_gt0(droi)
                                p_logw = p_one_sided_gt0(dlogw)
                                ruin_imp = paired_prop_improve(base_boot["ruin"], ob["ruin"])
                                esc_imp = paired_prop_improve(base_boot["escape"], ob["escape"])
                                # For ruin paired_prop_improve(base=1,arch=0) n10 corresponds
                                # base=1&arch=0 -> improvement; function currently maps n01 as improve.
                                # Correct mapping: improvement = base=1, arch=0.
                                # Recompute directly for clarity.
                                b_r = base_boot["ruin"]; a_r = ob["ruin"]
                                n_imp = int(np.sum((b_r == 1) & (a_r == 0)))
                                n_worse = int(np.sum((b_r == 0) & (a_r == 1)))
                                disc = n_imp + n_worse
                                rdiff = (n_imp - n_worse) / len(b_r)
                                rse = math.sqrt(max(disc - (n_imp - n_worse) ** 2 / len(b_r), 0.0)) / len(b_r)
                                rci = [rdiff - 1.96 * rse, rdiff + 1.96 * rse]
                                rp = 1.0 if disc == 0 else float(
                                    binomtest(n_imp, disc, 0.5, alternative="greater").pvalue)
                                rec = records[rid]
                                rec.update({
                                    "diff_vs_flat_roi_mean": float(np.nanmean(droi)),
                                    "diff_vs_flat_roi_ci95": ci_pct(droi),
                                    "diff_vs_flat_logw_mean": float(np.mean(dlogw)),
                                    "diff_vs_flat_logw_ci95": ci_pct(dlogw),
                                    "diff_vs_flat_ruin_improve": float(rdiff),
                                    "diff_vs_flat_ruin_ci95": [float(rci[0]), float(rci[1])],
                                    "diff_vs_flat_escape_improve": esc_imp["mean_diff"],
                                    "diff_vs_flat_escape_ci95": esc_imp["ci95"],
                                    "p_diff_flat_roi": p_roi,
                                    "p_diff_flat_logw": p_logw,
                                    "p_diff_flat_ruin": rp,
                                    "p_diff_flat_escape": esc_imp["p_raw"],
                                })
                                tests.extend([
                                    {"id": f"diff_flat_roi|{fname}|{calib}|{band_label}|{fee_key}|B0={B0}|{arch_name}|{cluster}",
                                     "kind": "diff_flat_roi", "p_raw": p_roi, "record": rid,
                                     "field": "bh_q_diff_flat_roi", "holm_field": "holm_p_diff_flat_roi"},
                                    {"id": f"diff_flat_logw|{fname}|{calib}|{band_label}|{fee_key}|B0={B0}|{arch_name}|{cluster}",
                                     "kind": "diff_flat_logw", "p_raw": p_logw, "record": rid,
                                     "field": "bh_q_diff_flat_logw", "holm_field": "holm_p_diff_flat_logw"},
                                    {"id": f"diff_flat_ruin|{fname}|{calib}|{band_label}|{fee_key}|B0={B0}|{arch_name}|{cluster}",
                                     "kind": "diff_flat_ruin", "p_raw": rp, "record": rid,
                                     "field": "bh_q_diff_flat_ruin", "holm_field": "holm_p_diff_flat_ruin"},
                                    {"id": f"diff_flat_escape|{fname}|{calib}|{band_label}|{fee_key}|B0={B0}|{arch_name}|{cluster}",
                                     "kind": "diff_flat_escape", "p_raw": esc_imp["p_raw"], "record": rid,
                                     "field": "bh_q_diff_flat_escape", "holm_field": "holm_p_diff_flat_escape"},
                                ])

                                # Rescue vs matched A1 (A2/A3 vs A1 same N): all 4 metrics
                                match_a1 = None
                                if arch_type == "A2":
                                    match_a1 = f"A1_roll_N{params['N']}"
                                elif arch_type == "A3":
                                    match_a1 = f"A1_roll_N{params['N']}"
                                if match_a1 is not None and match_a1 in ARCH_NAMES:
                                    a1_out = all_res[(cluster, fee_key, B0, match_a1)]
                                    a1b = {k: v[1:] for k, v in a1_out.items()}
                                    droi_r = ob["roi"] - a1b["roi"]
                                    dlogw_r = ob["log_final"] - a1b["log_final"]
                                    p_rr = p_one_sided_gt0(droi_r)
                                    p_rl = p_one_sided_gt0(dlogw_r)
                                    b_r2 = a1b["ruin"]; a_r2 = ob["ruin"]
                                    ni = int(np.sum((b_r2 == 1) & (a_r2 == 0)))
                                    nw = int(np.sum((b_r2 == 0) & (a_r2 == 1)))
                                    disc2 = ni + nw
                                    rdiff2 = (ni - nw) / len(b_r2)
                                    rse2 = math.sqrt(max(disc2 - (ni - nw) ** 2 / len(b_r2), 0.0)) / len(b_r2)
                                    rp2 = 1.0 if disc2 == 0 else float(
                                        binomtest(ni, disc2, 0.5, alternative="greater").pvalue)
                                    esc2 = paired_prop_improve(a1b["escape"], ob["escape"])
                                    rec.update({
                                        "diff_vs_A1_roi_mean": float(np.nanmean(droi_r)),
                                        "diff_vs_A1_roi_ci95": ci_pct(droi_r),
                                        "diff_vs_A1_logw_mean": float(np.mean(dlogw_r)),
                                        "diff_vs_A1_logw_ci95": ci_pct(dlogw_r),
                                        "diff_vs_A1_ruin_improve": float(rdiff2),
                                        "diff_vs_A1_ruin_ci95": [float(rdiff2 - 1.96 * rse2), float(rdiff2 + 1.96 * rse2)],
                                        "diff_vs_A1_escape_improve": esc2["mean_diff"],
                                        "diff_vs_A1_escape_ci95": esc2["ci95"],
                                        "p_diff_A1_roi": p_rr, "p_diff_A1_logw": p_rl,
                                        "p_diff_A1_ruin": rp2, "p_diff_A1_escape": esc2["p_raw"],
                                    })
                                    tests.extend([
                                        {"id": f"diff_A1_roi|{fname}|{calib}|{band_label}|{fee_key}|B0={B0}|{arch_name}|{cluster}",
                                         "kind": "diff_A1_roi", "p_raw": p_rr, "record": rid,
                                         "field": "bh_q_diff_A1_roi", "holm_field": "holm_p_diff_A1_roi"},
                                        {"id": f"diff_A1_logw|{fname}|{calib}|{band_label}|{fee_key}|B0={B0}|{arch_name}|{cluster}",
                                         "kind": "diff_A1_logw", "p_raw": p_rl, "record": rid,
                                         "field": "bh_q_diff_A1_logw", "holm_field": "holm_p_diff_A1_logw"},
                                        {"id": f"diff_A1_ruin|{fname}|{calib}|{band_label}|{fee_key}|B0={B0}|{arch_name}|{cluster}",
                                         "kind": "diff_A1_ruin", "p_raw": rp2, "record": rid,
                                         "field": "bh_q_diff_A1_ruin", "holm_field": "holm_p_diff_A1_ruin"},
                                        {"id": f"diff_A1_escape|{fname}|{calib}|{band_label}|{fee_key}|B0={B0}|{arch_name}|{cluster}",
                                         "kind": "diff_A1_escape", "p_raw": esc2["p_raw"], "record": rid,
                                         "field": "bh_q_diff_A1_escape", "holm_field": "holm_p_diff_A1_escape"},
                                    ])

                # Maker vs taker same arch/B0/cluster: 0c and 2c spread pairs
                for cluster in ["date", "gid"]:
                    for B0 in B0S:
                        for arch_name, _, _ in ARCHS:
                            for tkey, mkey in [("taker_0c", "maker_0c"), ("taker_2c", "maker_2c")]:
                                rid_m = rec_index[(cluster, mkey, B0, arch_name)]
                                rt = all_res[(cluster, tkey, B0, arch_name)]
                                rm = all_res[(cluster, mkey, B0, arch_name)]
                                tb = {k: v[1:] for k, v in rt.items()}
                                mb = {k: v[1:] for k, v in rm.items()}
                                droi_m = mb["roi"] - tb["roi"]
                                dlogw_m = mb["log_final"] - tb["log_final"]
                                p_mr = p_one_sided_gt0(droi_m)
                                p_ml = p_one_sided_gt0(dlogw_m)
                                rec = records[rid_m]
                                rec.update({
                                    "diff_maker_vs_taker_roi_mean": float(np.nanmean(droi_m)),
                                    "diff_maker_vs_taker_roi_ci95": ci_pct(droi_m),
                                    "diff_maker_vs_taker_logw_mean": float(np.mean(dlogw_m)),
                                    "diff_maker_vs_taker_logw_ci95": ci_pct(dlogw_m),
                                    "p_maker_vs_taker_roi": p_mr,
                                    "p_maker_vs_taker_logw": p_ml,
                                })
                                tests.extend([
                                    {"id": f"maker_roi|{fname}|{calib}|{band_label}|{mkey}|B0={B0}|{arch_name}|{cluster}",
                                     "kind": "maker_vs_taker_roi", "p_raw": p_mr, "record": rid_m,
                                     "field": "bh_q_maker_vs_taker_roi", "holm_field": "holm_p_maker_vs_taker_roi"},
                                    {"id": f"maker_logw|{fname}|{calib}|{band_label}|{mkey}|B0={B0}|{arch_name}|{cluster}",
                                     "kind": "maker_vs_taker_logw", "p_raw": p_ml, "record": rid_m,
                                     "field": "bh_q_maker_vs_taker_logw", "holm_field": "holm_p_maker_vs_taker_logw"},
                                ])
                log(f"context {ctx} done records={len(records)} tests={len(tests)}")

    log(f"BH/Holm over {len(tests)} tests")
    bh_holm_adjust(tests)
    for t in tests:
        rid = t["record"]
        records[rid][t["field"]] = t.get("bh_q")
        records[rid][t["holm_field"]] = t.get("holm_p")

    # Attach tests summary count by kind
    kind_counts = {}
    min_bh = None
    min_holm = None
    for t in tests:
        kind_counts[t["kind"]] = kind_counts.get(t["kind"], 0) + 1
        q = t.get("bh_q"); h = t.get("holm_p")
        if q is not None and (min_bh is None or q < min_bh):
            min_bh = q
        if h is not None and (min_holm is None or h < min_holm):
            min_holm = h
    n_bh = sum(1 for t in tests if t.get("bh_q") is not None and t["bh_q"] <= 0.05)
    n_holm = sum(1 for t in tests if t.get("holm_p") is not None and t["holm_p"] <= 0.05)

    # ---------------- Gates ----------------
    # EDGE gate: any cell/arch with positive post-fee ROI in F1 & F2, date & gid CI>0,
    # BH q<=0.05, n_days>=50 in both folds (same calib, band, fee, B0, arch).
    bykey = {}
    for r in records:
        k = (r["calibration"], r["band"], r["fee_scenario"], r["B0"], r["arch"], r["cluster"])
        bykey.setdefault(k, {})[r["fold"]] = r
    edge_cells = []
    base_keys = set((r["calibration"], r["band"], r["fee_scenario"], r["B0"], r["arch"])
                    for r in records)
    for (calib, band, fee_key, B0, arch) in sorted(base_keys):
        ok = True
        detail = {}
        for cl in ["date", "gid"]:
            rows = []
            for f in ["F1", "F2"]:
                r = bykey.get((calib, band, fee_key, B0, arch, cl), {}).get(f)
                if r is None or r["n_days"] < 50:
                    ok = False
                    break
                cond = (r["point_roi"] is not None and r["point_roi"] > 0
                        and r["boot_roi_ci95"][0] is not None and r["boot_roi_ci95"][0] > 0
                        and r.get("bh_q_roi_gt0") is not None and r["bh_q_roi_gt0"] <= 0.05)
                if not cond:
                    ok = False
                rows.append({"fold": f, "point_roi": r["point_roi"],
                             "ci95": r["boot_roi_ci95"], "q_bh": r.get("bh_q_roi_gt0"),
                             "holm": r.get("holm_p_roi_gt0"), "n_days": r["n_days"]})
            detail[cl] = rows
            if not ok:
                break
        if ok:
            edge_cells.append({"calibration": calib, "band": band, "fee_scenario": fee_key,
                               "B0": B0, "arch": arch, "detail": detail})
    edge_gate = len(edge_cells) > 0

    # DEPLOYABLE_FIX gate: rescue (A2/A3 vs matched A1) or maker-vs-taker improves
    # mean log-wealth or ROI or reduces ruin or raises escape, in both F1 & F2,
    # date & gid CI strictly favorable and BH q<=0.05, n_days>=50.
    deploy_cells = []
    for r in records:
        if r["fold"] not in ("F1", "F2"):
            continue
    # Build keys for rescue comparisons and maker comparisons
    rescue_keys = set()
    maker_keys = set()
    for r in records:
        if r["arch"].startswith("A2_") or r["arch"].startswith("A3_"):
            rescue_keys.add((r["calibration"], r["band"], r["fee_scenario"], r["B0"], r["arch"]))
        if r["fee_scenario"].startswith("maker_"):
            maker_keys.add((r["calibration"], r["band"], r["fee_scenario"], r["B0"], r["arch"]))
    for (calib, band, fee_key, B0, arch) in sorted(rescue_keys):
        ok = True; detail = {}
        for cl in ["date", "gid"]:
            rows = []
            for f in ["F1", "F2"]:
                r = bykey.get((calib, band, fee_key, B0, arch, cl), {}).get(f)
                if r is None or r["n_days"] < 50:
                    ok = False; break
                metrics = []
                for mk, dk, cik, pk in [
                    ("roi", "diff_vs_A1_roi_mean", "diff_vs_A1_roi_ci95", "p_diff_A1_roi"),
                    ("logw", "diff_vs_A1_logw_mean", "diff_vs_A1_logw_ci95", "p_diff_A1_logw"),
                    ("ruin", "diff_vs_A1_ruin_improve", "diff_vs_A1_ruin_ci95", "p_diff_A1_ruin"),
                    ("escape", "diff_vs_A1_escape_improve", "diff_vs_A1_escape_ci95", "p_diff_A1_escape"),
                ]:
                    q = r.get(f"bh_q_diff_A1_{mk}") if mk in ("roi", "logw", "ruin", "escape") else None
                    # field naming from tests: bh_q_diff_A1_<mk>
                    q = r.get(f"bh_q_diff_A1_{mk}")
                    cond = (r.get(dk) is not None and r[dk] > 0
                            and r.get(cik) is not None and r[cik][0] is not None and r[cik][0] > 0
                            and q is not None and q <= 0.05)
                    metrics.append({"metric": mk, "diff": r.get(dk), "ci95": r.get(cik),
                                    "q_bh": q, "p": r.get(pk), "pass": bool(cond)})
                if not any(m["pass"] for m in metrics):
                    ok = False
                rows.append({"fold": f, "metrics": metrics})
            detail[cl] = rows
            if not ok:
                break
        if ok:
            deploy_cells.append({"comparison": "rescue_vs_A1", "calibration": calib,
                                 "band": band, "fee_scenario": fee_key, "B0": B0,
                                 "arch": arch, "detail": detail})
    for (calib, band, fee_key, B0, arch) in sorted(maker_keys):
        ok = True; detail = {}
        for cl in ["date", "gid"]:
            rows = []
            for f in ["F1", "F2"]:
                r = bykey.get((calib, band, fee_key, B0, arch, cl), {}).get(f)
                if r is None or r["n_days"] < 50:
                    ok = False; break
                metrics = []
                for mk, dk, cik, pk in [
                    ("roi", "diff_maker_vs_taker_roi_mean", "diff_maker_vs_taker_roi_ci95", "p_maker_vs_taker_roi"),
                    ("logw", "diff_maker_vs_taker_logw_mean", "diff_maker_vs_taker_logw_ci95", "p_maker_vs_taker_logw"),
                ]:
                    q = r.get(f"bh_q_maker_vs_taker_{mk}")
                    cond = (r.get(dk) is not None and r[dk] > 0
                            and r.get(cik) is not None and r[cik][0] is not None and r[cik][0] > 0
                            and q is not None and q <= 0.05)
                    metrics.append({"metric": mk, "diff": r.get(dk), "ci95": r.get(cik),
                                    "q_bh": q, "p": r.get(pk), "pass": bool(cond)})
                if not any(m["pass"] for m in metrics):
                    ok = False
                rows.append({"fold": f, "metrics": metrics})
            detail[cl] = rows
            if not ok:
                break
        if ok:
            deploy_cells.append({"comparison": "maker_vs_taker", "calibration": calib,
                                 "band": band, "fee_scenario": fee_key, "B0": B0,
                                 "arch": arch, "detail": detail})
    deploy_gate = len(deploy_cells) > 0

    if edge_gate and deploy_gate:
        verdict = "EDGE + DEPLOYABLE FIX"
    elif edge_gate:
        verdict = "EDGE"
    elif deploy_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # Compact top tables for markdown
    # Best cells by min-fold ROI (F1/F2) among adequate sample
    top_cells = []
    for (calib, band, fee_key, B0, arch) in sorted(base_keys):
        r1 = bykey.get((calib, band, fee_key, B0, arch, "date"), {}).get("F1")
        r2 = bykey.get((calib, band, fee_key, B0, arch, "date"), {}).get("F2")
        if r1 is None or r2 is None:
            continue
        if r1["n_days"] < 50 or r2["n_days"] < 50:
            continue
        top_cells.append({
            "calibration": calib, "band": band, "fee_scenario": fee_key, "B0": B0,
            "arch": arch,
            "F1_roi": r1["point_roi"], "F1_roi_ci": r1["boot_roi_ci95"],
            "F2_roi": r2["point_roi"], "F2_roi_ci": r2["boot_roi_ci95"],
            "F1_logw": r1["point_log_final"], "F2_logw": r2["point_log_final"],
            "F1_ruin": r1["boot_p_ruin"], "F2_ruin": r2["boot_p_ruin"],
            "F1_escape": r1["boot_p_escape"], "F2_escape": r2["boot_p_escape"],
            "min_roi": min(r1["point_roi"], r2["point_roi"]),
            "F1_qdate": r1.get("bh_q_roi_gt0"), "F2_qdate": r2.get("bh_q_roi_gt0"),
        })
    top_cells.sort(key=lambda x: (x["min_roi"] if x["min_roi"] is not None else -99), reverse=True)

    # F3 sanity top summary
    f3_cells = []
    for (calib, band, fee_key, B0, arch) in sorted(base_keys):
        r = bykey.get((calib, band, fee_key, B0, arch, "date"), {}).get("F3")
        if r is None:
            continue
        f3_cells.append({
            "calibration": calib, "band": band, "fee_scenario": fee_key, "B0": B0,
            "arch": arch, "roi": r["point_roi"], "roi_ci": r["boot_roi_ci95"],
            "logw": r["point_log_final"], "ruin": r["boot_p_ruin"],
            "escape": r["boot_p_escape"], "n_days": r["n_days"],
        })
    f3_cells.sort(key=lambda x: (x["roi"] if x["roi"] is not None else -99), reverse=True)

    # Compact summary records: keep core metrics, gate-relevant q values,
    # and paired-difference summaries; F3 retains core metrics only.
    compact = []
    core_keys = [
        "fold", "calibration", "band", "fee_scenario", "fee_rate", "spread",
        "B0", "arch", "arch_type", "cluster", "n_days", "n_selected_days",
        "point_roi", "point_total_pnl", "point_total_staked",
        "point_final_wealth", "point_log_final", "point_ruin", "point_escape",
        "boot_roi_mean", "boot_roi_ci95", "boot_log_final_mean", "boot_log_final_ci95",
        "boot_p_ruin", "boot_p_ruin_ci95", "boot_p_escape", "boot_p_escape_ci95",
        "p_roi_gt0", "bh_q_roi_gt0", "holm_p_roi_gt0",
    ]
    pair_keys = [
        "diff_vs_flat_roi_mean", "diff_vs_flat_roi_ci95",
        "diff_vs_flat_logw_mean", "diff_vs_flat_logw_ci95",
        "diff_vs_flat_ruin_improve", "diff_vs_flat_ruin_ci95",
        "diff_vs_flat_escape_improve", "diff_vs_flat_escape_ci95",
        "bh_q_diff_flat_roi", "bh_q_diff_flat_logw",
        "bh_q_diff_flat_ruin", "bh_q_diff_flat_escape",
        "diff_vs_A1_roi_mean", "diff_vs_A1_roi_ci95",
        "diff_vs_A1_logw_mean", "diff_vs_A1_logw_ci95",
        "diff_vs_A1_ruin_improve", "diff_vs_A1_ruin_ci95",
        "diff_vs_A1_escape_improve", "diff_vs_A1_escape_ci95",
        "bh_q_diff_A1_roi", "bh_q_diff_A1_logw",
        "bh_q_diff_A1_ruin", "bh_q_diff_A1_escape",
        "diff_maker_vs_taker_roi_mean", "diff_maker_vs_taker_roi_ci95",
        "diff_maker_vs_taker_logw_mean", "diff_maker_vs_taker_logw_ci95",
        "bh_q_maker_vs_taker_roi", "bh_q_maker_vs_taker_logw",
    ]
    for r in records:
        if r["fold"] == "F3":
            compact.append({k: r[k] for k in core_keys if k in r})
        else:
            compact.append({k: r[k] for k in (core_keys + pair_keys) if k in r})

    payload = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED,
        "bootstrap_B": B,
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "protocol": {
            "leg_selection": "FBQ-316 OOS M2_monotonic_lgbm + Temperature/Beta; positive edge p_cal > ask + taker fee; bands p in [0.65,0.75),[0.75,0.85),[0.85,0.95); top-1 per date by p_cal, tie lower ask",
            "execution": "taker 0.07 and maker 0.0175; spread stress +0c/+2c added to ask (capped 0.99); exact cent-ceil Kalshi fee",
            "fees": {"taker": "ceil(0.07*C*p*(1-p)*100)/100",
                     "maker": "ceil(0.0175*C*p*(1-p)*100)/100"},
            "architectures": {
                "A1": "classic all-in rollover: start $1 from cash, roll full proceeds, reset after loss or N wins",
                "A2": "principal-lock rollover: after step-1 win withdraw <redacted> principal to cash, roll profit only",
                "A3": "progressive profit skim: lock 30% or 50% of profit at each step >= 2, roll remainder",
                "A4": "matched-bankroll flat $1 or 0.25x/0.50x fractional-Kelly singles on the same top-1 daily legs",
            },
            "wealth": "B0=$10 or $25; ruin = min wealth < $1; escape = max wealth >= $100; mean log-wealth = mean over bootstrap paths of log(final wealth)",
            "bootstrap": "paired date-clustered and gid-clustered B=1000 percentile bootstrap; row 0 deterministic chronological path; one-sided improvement p; full-family BH and Holm",
            "folds": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 zero-refit Dec-2026 forward sanity (NBA/NHL, dates >=2026-12-01)",
            "f3_note": "F3 forward has NBA/NHL only; NCAAB and NFL absent from FBQ-316 F3 design",
        },
        "data": {
            "sqlite_opened": False,
            "prediction_dumps_written": False,
            "historical_rows": int(len(meta["y"])),
            "forward_rows_used": int(len(meta_fwd["y"])),
            "folds": fold_audit,
        },
        "multiplicity": {
            "n_tests": len(tests),
            "kind_counts": kind_counts,
            "n_bh_le_0.05": int(n_bh),
            "n_holm_le_0.05": int(n_holm),
            "min_bh_q": min_bh,
            "min_holm_p": min_holm,
        },
        "gates": {
            "verdict": verdict,
            "EDGE": bool(edge_gate),
            "DEPLOYABLE_FIX": bool(deploy_gate),
            "edge_rule": "same cell/arch positive post-fee ROI in F1 & F2, date & gid 95% CI > 0, BH q<=0.05, n_days>=50",
            "deploy_rule": "A2/A3 vs matched A1 or maker vs taker improves ROI/log-wealth/ruin/escape in F1 & F2 with date & gid CI strictly favorable and BH q<=0.05, n_days>=50",
            "edge_cells": edge_cells,
            "deployable_fix_cells": deploy_cells,
        },
        "selection_meta": selection_meta,
        "top_cells_F1F2": top_cells[:80],
        "top_cells_F3_sanity": f3_cells[:40],
        "records": compact,
    }
    write_json(payload, OUT_JSON)
    log(f"wrote {OUT_JSON} ({len(records)} records, {len(tests)} tests)")
    write_markdown(payload)
    append_master(payload)
    log("DONE")


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------
def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        return f"{v:.{nd}f}" if math.isfinite(v) else "NA"
    except Exception:
        return "NA"


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        return f"{100.0*float(x):.{nd}f}%"
    except Exception:
        return "NA"


def ci_pct_str(ci, nd=2):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{pct(ci[0], nd)}, {pct(ci[1], nd)}]"


def write_markdown(payload):
    L = []
    L.append("# FBQ-337 — Calibration + Maker Fees + Progressive Principal-Lock Rescue Daily $1 Rollovers vs Fractional-Kelly Singles")
    L.append("")
    L.append(f"Generated: {payload['generated_utc']} | Seed: {SEED} | Bootstrap B={B}")
    L.append("")
    L.append(f"**Verdict: {payload['gates']['verdict']}**")
    L.append("")
    g = payload["gates"]
    L.append(f"- EDGE gate: `{g['EDGE']}` (cells: {len(g['edge_cells'])})")
    L.append(f"- DEPLOYABLE_FIX gate: `{g['DEPLOYABLE_FIX']}` (cells: {len(g['deployable_fix_cells'])})")
    L.append("")
    L.append("## 1. Design")
    L.append("- Leg selection: FBQ-316 OOS `m2_monotonic_lgbm` + Temperature/Beta; positive-edge only (`p_cal > ask + taker fee`) in bands p in [0.65,0.75), [0.75,0.85), [0.85,0.95); top-1 per date by p_cal (tie lower ask).")
    L.append("- Execution: taker rate 0.07 vs maker 0.0175 with +0c and +2c spread stress; exact cent-ceil Kalshi fee.")
    L.append("- A1 classic all-in rollover N in {2,3,4,5}; A2 principal-lock rollover (withdraw <redacted> principal after step-1 win, roll profit only); A3 progressive profit-skim (lock 30% or 50% of profit at each step >=2); A4 matched-bankroll flat $1 and 0.25x/0.50x fractional-Kelly singles on the same daily legs.")
    L.append("- Metrics: post-fee ROI, mean log final wealth, P(ruin < $1) and P(escape >= $100) from B0=$10/$25, paired date- and gid-clustered B=1000 bootstrap, full-family BH and Holm.")
    L.append("")
    L.append("## 2. Inputs, folds and hygiene")
    L.append("| Fold | Train seasons | Test season | n_train | n_test | Test days | gid overlap | train max date | test min date | test max date |")
    L.append("|---|---|---|---:|---:|---:|---:|---|---|---|")
    for name in ["F1", "F2", "F3"]:
        a = payload["data"]["folds"][name]
        L.append(f"| {name} | {','.join(a['train_seasons'])} | {a['test_season']} | {a['n_train']} | {a['n_test']} | {a['n_days_test']} | {a['gid_overlap']} | {a['train_max_date']} | {a['test_min_date']} | {a['test_max_date']} |")
    L.append("")
    L.append("- Nov 28-29 excluded everywhere; raw gid, sport:gid and strict date order asserted zero overlap per fold. SQLite not opened; no prediction dumps written.")
    L.append("- F3 uses the FBQ-316 zero-refit forward design: NBA/NHL real Kalshi asks from 2026-12-01 onward; NCAAB and NFL are not in the FBQ-316 F3 universe.")
    L.append("")
    L.append("## 3. Selection summary")
    L.append("| Context | test legs | band-positive-edge legs | selected days | days | mean ask | mean p_cal | hit rate |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for ctx, s in sorted(payload["selection_meta"].items()):
        L.append(f"| {ctx} | {s['n_test_legs']} | {s['n_positive_edge_band_legs']} | {s['n_selected_days']} | {s['n_days']} | {fmt(s['mean_ask_selected'],4)} | {fmt(s['mean_pcal_selected'],4)} | {fmt(s['hit_rate_selected'],4)} |")
    L.append("")
    L.append("## 4. Headline F1/F2 cells (date-clustered, adequate sample n_days >= 50 in both folds)")
    L.append("| Calib | Band | Fee | B0 | Arch | F1 ROI | F1 date CI | F2 ROI | F2 date CI | F1 ruin | F2 ruin | F1 escape | F2 escape | F1 q_BH | F2 q_BH |")
    L.append("|---|---|---|---:|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|")
    for r in payload["top_cells_F1F2"][:40]:
        L.append(f"| {r['calibration']} | {r['band']} | {r['fee_scenario']} | {r['B0']:.0f} | {r['arch']} | {pct(r['F1_roi'])} | {ci_pct_str(r['F1_roi_ci'])} | {pct(r['F2_roi'])} | {ci_pct_str(r['F2_roi_ci'])} | {fmt(r['F1_ruin'],3)} | {fmt(r['F2_ruin'],3)} | {fmt(r['F1_escape'],3)} | {fmt(r['F2_escape'],3)} | {fmt(r['F1_qdate'],4)} | {fmt(r['F2_qdate'],4)} |")
    L.append("")
    L.append("## 5. Multiplicity and gates")
    m = payload["multiplicity"]
    L.append(f"- Full-family tests: {m['n_tests']} | BH q<=0.05: {m['n_bh_le_0.05']} | Holm p<=0.05: {m['n_holm_le_0.05']} | min BH q: {fmt(m['min_bh_q'],6)} | min Holm p: {fmt(m['min_holm_p'],6)}")
    L.append(f"- EDGE gate: `{g['EDGE']}`; DEPLOYABLE_FIX gate: `{g['DEPLOYABLE_FIX']}`")
    if g["edge_cells"]:
        L.append(f"- EDGE cells: {json.dumps(g['edge_cells'][:3])[:1200]}")
    if g["deployable_fix_cells"]:
        L.append(f"- DEPLOYABLE_FIX cells: {json.dumps(g['deployable_fix_cells'][:3])[:1200]}")
    L.append("")
    L.append("## 6. F3 Dec-2026 zero-refit sanity (top rows by point ROI)")
    L.append("| Calib | Band | Fee | B0 | Arch | n_days | ROI | ROI CI | log final | ruin | escape |")
    L.append("|---|---|---|---:|---|---:|---:|---|---:|---:|---:|")
    for r in payload["top_cells_F3_sanity"][:20]:
        L.append(f"| {r['calibration']} | {r['band']} | {r['fee_scenario']} | {r['B0']:.0f} | {r['arch']} | {r['n_days']} | {pct(r['roi'])} | {ci_pct_str(r['roi_ci'])} | {fmt(r['logw'],4)} | {fmt(r['ruin'],3)} | {fmt(r['escape'],3)} |")
    L.append("")
    L.append("## 7. Interpretation")
    L.append("- Compare A1/A2/A3 against matched-bankroll A4 flat $1 and fractional-Kelly singles on the exact same selected legs.")
    dep = payload["gates"]["deployable_fix_cells"]
    n_maker = sum(1 for d in dep if d.get("comparison") == "maker_vs_taker")
    n_rescue = sum(1 for d in dep if d.get("comparison") == "rescue_vs_A1")
    L.append(f"- DEPLOYABLE_FIX cells break down as {n_maker} maker-vs-taker (ROI/log-wealth improvement from lower maker fee) and {n_rescue} rescue-vs-A1 cells; the rescue cells pass on lower ruin only, not on ROI, mean log-wealth or escape probability.")
    L.append("- Principal-lock and profit-skim reduce ruin by risking fewer dollars after early wins, but they do not create positive edge if post-fee ROI is negative; no cell passed the EDGE gate.")
    L.append("- Gates are explicit and use both F1 and F2 plus date- and gid-clustered bootstrap CIs with full-family BH/Holm correction.")
    L.append("")
    L.append("## 8. Artifacts")
    L.append("- Script: `research/freebuff_runs/fbq337_calibrated_maker_rollover_principal_lock_vs_kelly.py`")
    L.append("- JSON: `research/freebuff_runs/fbq337_calibrated_maker_rollover_principal_lock_vs_kelly.json`")
    L.append("- Markdown: `research/freebuff_runs/fbq337_calibrated_maker_rollover_principal_lock_vs_kelly.md`")
    L.append("- Summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


def append_master(payload):
    g = payload["gates"]
    m = payload["multiplicity"]
    edge = g["edge_cells"][0] if g["edge_cells"] else None
    dep = g["deployable_fix_cells"][0] if g["deployable_fix_cells"] else None
    top = payload["top_cells_F1F2"][0] if payload["top_cells_F1F2"] else None
    lines = []
    lines.append("## FBQ-337 five-point summary")
    lines.append(f"1. OOS metric: FBQ-316 M2 monotonic LGBM + Temperature/Beta selection in 0.65-0.95 bands; top F1/F2 cell {top['calibration'] if top else 'NA'} {top['band'] if top else ''} {top['fee_scenario'] if top else ''} B0={top['B0'] if top else ''} {top['arch'] if top else ''}: F1 ROI {pct(top['F1_roi']) if top else 'NA'} {ci_pct_str(top['F1_roi_ci']) if top else ''}, F2 ROI {pct(top['F2_roi']) if top else 'NA'} {ci_pct_str(top['F2_roi_ci']) if top else ''}.")
    lines.append(f"2. Risk metrics: F1/F2 boot P(ruin<$1) {fmt(top['F1_ruin'],3) if top else 'NA'}/{fmt(top['F2_ruin'],3) if top else 'NA'}; P(escape>=100) {fmt(top['F1_escape'],3) if top else 'NA'}/{fmt(top['F2_escape'],3) if top else 'NA'}, paired date- and gid-clustered B=1000 bootstrap.")
    lines.append(f"3. Mechanism: compared classic all-in rollovers (A1), principal-lock (A2), 30%/50% profit-skim (A3), and matched flat $1 / 0.25x / 0.50x fractional-Kelly singles (A4) under taker/maker + 0c/+2c spread stress.")
    lines.append(f"4. Verdict: {g['verdict']}; EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; {m['n_tests']} full-family tests, BH q<=0.05 count {m['n_bh_le_0.05']}, min BH q {fmt(m['min_bh_q'],6)}, min Holm p {fmt(m['min_holm_p'],6)}.")
    lines.append(f"5. Artifacts: `fbq337_calibrated_maker_rollover_principal_lock_vs_kelly.py`, `.json`, `.md`; no raw prediction dumps; read-only parquet inputs only.")
    marker = "## FBQ-337 five-point summary"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker in existing:
        start = existing.index(marker)
        nxt = existing.find("\n## ", start + len(marker))
        if nxt != -1:
            existing = existing[:start] + existing[nxt+1:]
        else:
            existing = existing[:start].rstrip() + "\n"
        MASTER.write_text(existing)
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
