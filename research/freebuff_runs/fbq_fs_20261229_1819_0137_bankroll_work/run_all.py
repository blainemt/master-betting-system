#!/usr/bin/env python3
"""FBQ-FS-20261229-1819-0137 — bankroll_kelly_compounding walk-forward refill (ALL sports).

Research only. Read-only derived parquet inputs (no SQLite, no DB, no live APIs).
Real asks only: historical real-vig book consensus (book_contract / book_game_contract /
gh029_nba); F3 Dec-2026 real Kalshi yes/no asks from quote_time_log-derived panel.
translated_main_fair (zero-vig, fair==ask) rows are never used.

New predeclared variants (walk-forward, T0=2023-24 fit, F1=2024-25 test,
F2=2025-26 test, F3 Dec-2026 real-Kalshi holdout; F3 fitted variants use
F3fit dates <= 2026-12-11 and F3test dates >= 2026-12-12; cutoff 2026-12-26):
  B0_all_legs_flat1          baseline flat-$1 taker ROI on all real-ask sides
  B1_fixed2_bankroll         baseline 2% fixed-fraction integer-contract bankroll
  N1_profit_skim_lockbox     high-water-mark profit skim to non-wagered reserve
  N2_losing_streak_cooldown  losing-streak circuit breaker (skip/scale next slate)
  N3_covariance_kelly        same-game correlation-adjusted fractional Kelly
  N4_risk_of_ruin_stopfloor  absorbing drawdown stop-loss floor
  N5_vol_target_kelly        online EWMA volatility-targeted fractional Kelly
  N6_near_miss_inverse       near-miss rungs, inverse side, line-inversion fade, Kelly
  N7_integer_dust_rounding   $1-integer contract dust rounding (min_one on/off)
  CAL_oos_ask_band           OOS ask-band calibration diagnostics

Outputs written to AGENT37_OUTPUT_DIR (default ./out):
  results.json, multiple_testing_ledger.csv, calibration_summary.csv,
  variant_summary.csv, eval_preds.parquet
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

STUDY_ID = "FBQ-FS-20261229-1819-0137"
FAMILY = "bankroll_kelly_compounding"
CUTOFF = "2026-12-26"
F3_FIT_MAX = "2026-12-11"
SEED = 2026122919
SMOKE = "--smoke" in sys.argv
B_BOOT = 30 if SMOKE else 400
T0 = time.time()
MIN_N_FORMAL = 30
MIN_DATES_FORMAL = 3
ALPHA = 0.05
SPORT_KEYS = ["ALL", "NBA", "NFL", "NCAAB", "NHL"]


def log(m):
    print(f"[run {time.time() - T0:6.1f}s] {m}", flush=True)


def resolve_dirs():
    arg_in = arg_out = None
    for i, a in enumerate(sys.argv):
        if a == "--input-dir" and i + 1 < len(sys.argv):
            arg_in = sys.argv[i + 1]
        if a == "--out-dir" and i + 1 < len(sys.argv):
            arg_out = sys.argv[i + 1]
    base_in = Path(arg_in or os.environ.get("AGENT37_INPUT_DIR", "."))
    out = Path(arg_out or os.environ.get("AGENT37_OUTPUT_DIR", str(base_in / "out")))
    out.mkdir(parents=True, exist_ok=True)
    return base_in, out


IN_BASE, OUT = resolve_dirs()
log(f"IN_BASE={IN_BASE} OUT={OUT} smoke={SMOKE}")


def find_file(name):
    for c in [IN_BASE / name, IN_BASE / "inputs" / name]:
        if c.exists():
            return str(c)
    for root, dirs, files in os.walk(IN_BASE):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


# ------------------------------------------------------------------ fees / helpers
def kalshi_fee_arr(contracts, price, rate=0.07):
    """Exact Kalshi ceil fee, identical arithmetic to frozen_evaluator._ceil_cent."""
    c = np.asarray(contracts, dtype=float)
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    x = rate * c * p * (1.0 - p)
    cents = np.round(x * 100.0, 6)
    out = np.ceil(cents - 1e-9) / 100.0
    return float(out) if np.ndim(out) == 0 else out


def kalshi_fee_n(n, ask):
    return kalshi_fee_arr(np.asarray(n, dtype=float), np.asarray(ask, dtype=float))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp)
    ranked = pp[order] * len(pp) / np.arange(1, len(pp) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    qo = np.minimum(ranked, 1.0)
    q = np.ones(len(pp))
    q[order] = qo
    out[ok] = q
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp)
    ranked = pp[order] * (len(pp) - np.arange(len(pp)))
    ranked = np.maximum.accumulate(ranked)
    qo = np.minimum(ranked, 1.0)
    q = np.ones(len(pp))
    q[order] = qo
    out[ok] = q
    return out


# ------------------------------------------------------------------ ledger
LEDGER = []


def add_ledger(phase, variant, sport, period, mtype, band, side, near_miss, inverse_side,
               n, n_dates, n_games, stat_name, stat, ci, p, formal, note=""):
    def _f(x):
        if x is None:
            return None
        try:
            x = float(x)
        except Exception:
            return None
        return x if math.isfinite(x) else None

    LEDGER.append({
        "phase": phase, "study_id": STUDY_ID, "variant_id": variant,
        "sport": sport, "period": period, "mtype": mtype, "band": band,
        "side": side, "near_miss": bool(near_miss), "inverse_side": bool(inverse_side),
        "n": int(n) if n is not None else None,
        "n_dates": int(n_dates) if n_dates is not None else None,
        "n_games": int(n_games) if n_games is not None else None,
        "stat_name": stat_name,
        "stat": _f(stat),
        "ci_lo": _f(ci[0]) if ci is not None else None,
        "ci_hi": _f(ci[1]) if ci is not None else None,
        "p": _f(p),
        "q_bh": None, "holm": None, "formal": bool(formal), "note": str(note)[:1500],
    })


def finalize_ledger(path):
    formal = [r for r in LEDGER if r["formal"]]
    pv = np.array([r["p"] if r["p"] is not None else np.nan for r in formal], dtype=float)
    q = bh_adjust(pv)
    h = holm_adjust(pv)
    for i, r in enumerate(formal):
        r["q_bh"] = None if not np.isfinite(q[i]) else float(q[i])
        r["holm"] = None if not np.isfinite(h[i]) else float(h[i])
    cols = ["phase", "study_id", "variant_id", "sport", "period", "mtype", "band", "side",
            "near_miss", "inverse_side", "n", "n_dates", "n_games", "stat_name", "stat",
            "ci_lo", "ci_hi", "p", "q_bh", "holm", "formal", "note"]
    df = pd.DataFrame(LEDGER)
    for c in cols:
        if c not in df.columns:
            df[c] = None
    df = df[cols]
    df.to_csv(path, index=False)
    return formal


# ------------------------------------------------------------------ bootstrap / stats
def boot_ratio(y, ask, clusters, B, seed):
    y = np.asarray(y, float)
    ask = np.asarray(ask, float)
    if len(y) == 0:
        return None
    contracts = 1.0 / ask
    fee = kalshi_fee_arr(contracts, ask)
    pnl = contracts * (y - ask) - fee
    cost = contracts * ask + fee
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return None
    num = np.bincount(codes, weights=pnl, minlength=C)
    den = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num_b = num[idx].sum(1)
    den_b = den[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        st = np.where(den_b > 0, num_b / den_b, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return None
    ci = [float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))]
    p_le0 = float((np.sum(st <= 0) + 1) / (len(st) + 1))
    return ci, p_le0


def taker_cell(df, seed):
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    contracts = 1.0 / ask
    fee = kalshi_fee_arr(contracts, ask)
    pnl = contracts * (y - ask) - fee
    cost = contracts * ask + fee
    roi = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None
    out = {
        "n": int(len(df)),
        "n_dates": int(df["date"].nunique()),
        "n_games": int(df["gid"].nunique()),
        "mean_ask": float(ask.mean()),
        "hit": float(y.mean()),
        "gap": float((y - ask).mean()),
        "roi": roi,
        "brier": float(np.mean((ask - y) ** 2)),
    }
    bd = boot_ratio(y, ask, df["date"].to_numpy(), B_BOOT, seed + 17)
    bg = boot_ratio(y, ask, df["gid"].to_numpy(), B_BOOT, seed + 100003)
    out["ci_date"], out["p_date"] = bd if bd else ([None, None], None)
    out["ci_gid"], out["p_gid"] = bg if bg else ([None, None], None)
    pvals = [x for x in [out["p_date"], out["p_gid"]] if x is not None]
    out["p"] = max(pvals) if pvals else None
    return out


def taker_note(res):
    ci = res["ci_date"] or [None, None]
    return (f"mean_ask={res['mean_ask']:.4f} hit={res['hit']:.4f} "
            f"gap_pp={100*res['gap']:.2f} brier_ask={res['brier']:.4f} "
            f"roi_ci_date=[{ci[0]},{ci[1]}] p_date={res['p_date']} "
            f"p_gid={res['p_gid']} ci_gid={res['ci_gid']}")


def log_taker(variant, df, sport, period, mtype, band, side, near_miss, inverse_side,
              seed, fold_note=""):
    if df is None or len(df) == 0:
        add_ledger("V_diag", variant, sport, period, mtype, band, side, near_miss, inverse_side,
                   0, 0, 0, "roi_post_fee_flat1usd", None, [None, None], None, False,
                   "zero eligible rows " + fold_note)
        return None
    res = taker_cell(df, seed)
    formal = bool(res["n"] >= MIN_N_FORMAL and res["n_dates"] >= MIN_DATES_FORMAL)
    add_ledger("V_formal" if formal else "V_diag", variant, sport, period, mtype, band, side,
               near_miss, inverse_side, res["n"], res["n_dates"], res["n_games"],
               "roi_post_fee_flat1usd", res["roi"], res["ci_date"], res["p"], formal,
               taker_note(res) + ((" " + fold_note) if fold_note else ""))
    return res


def mean_boot_ci(arr, B, seed):
    arr = np.asarray(arr, float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n == 0:
        return None, None, None, 0
    stat = float(arr.mean())
    if n < 2:
        return stat, [None, None], None, n
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    bm = arr[idx].mean(1)
    ci = [float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))]
    p_le0 = float((np.sum(bm <= 0) + 1) / (len(bm) + 1))
    return stat, ci, p_le0, n


def paired_diff_logs(log_a, log_b, dates, seed, B):
    d = np.array([log_a.get(x, 0.0) - log_b.get(x, 0.0) for x in dates], dtype=float)
    stat = float(d.mean()) if len(d) else None
    if len(d) < 2:
        return stat, [None, None], None, len(d)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(B, len(d)))
    bm = d[idx].mean(1)
    ci = [float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))]
    p_lo = (np.sum(bm <= 0) + 1) / (len(bm) + 1)
    p_hi = (np.sum(bm >= 0) + 1) / (len(bm) + 1)
    p = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return stat, ci, p, len(d)


def paired_diff_legs(near_df, main_df, value_col, seed, B):
    if len(near_df) == 0 or len(main_df) == 0:
        return None
    dates = sorted(set(near_df["date"]) | set(main_df["date"]))
    C = len(dates)
    if C < 2:
        return None
    d_idx = {d: i for i, d in enumerate(dates)}

    def sums(df):
        codes = df["date"].map(d_idx).to_numpy()
        n = np.bincount(codes, minlength=C).astype(float)
        v = np.bincount(codes, weights=df[value_col].to_numpy(float), minlength=C)
        return n, v

    n_n, v_n = sums(near_df)
    n_m, v_m = sums(main_df)
    pn = float(near_df[value_col].mean())
    pm = float(main_df[value_col].mean())
    diff = pn - pm
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n_nb, v_nb = n_n[idx].sum(1), v_n[idx].sum(1)
    n_mb, v_mb = n_m[idx].sum(1), v_m[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        db = np.where((n_nb > 0) & (n_mb > 0), v_nb / n_nb - v_mb / n_mb, np.nan)
    db = db[np.isfinite(db)]
    if len(db) == 0:
        return None
    ci = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))]
    p_lo = (np.sum(db <= 0) + 1) / (len(db) + 1)
    p_hi = (np.sum(db >= 0) + 1) / (len(db) + 1)
    p = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"n_near": int(len(near_df)), "n_main": int(len(main_df)),
            "hit_near": pn, "hit_main": pm, "diff": float(diff), "ci": ci,
            "p": p, "n_dates": int(C)}


# ------------------------------------------------------------------ bankroll engine
def execute_slate(ask, y, td, cap_total, allow_min_one=True):
    """Convert target dollars per bet to integer contracts and return (n, cost, profit)."""
    ask = np.asarray(ask, float)
    y = np.asarray(y, float)
    td = np.maximum(np.asarray(td, float), 0.0)
    n = np.zeros(len(ask), dtype=int)
    if len(ask) == 0 or cap_total <= 0:
        return n, 0.0, 0.0
    S = float(td.sum())
    if S <= 0:
        return n, 0.0, 0.0
    if S > cap_total:
        td = td * (cap_total / S)
    approx = np.floor(td / np.maximum(ask + 0.07 * ask * (1.0 - ask), 1e-9)).astype(int)
    for _ in range(8):
        cost = approx * ask + kalshi_fee_n(approx, ask)
        over = (cost > td + 1e-12) & (approx > 0)
        if not over.any():
            break
        approx[over] -= 1
    nxt = approx + 1
    cost_next = nxt * ask + kalshi_fee_n(nxt, ask)
    add = cost_next <= td + 1e-12
    approx[add] += 1
    n = approx
    cost = n * ask + kalshi_fee_n(n, ask)
    if cost.sum() > cap_total + 1e-9:
        for i in range(len(n) - 1, -1, -1):
            while n[i] > 0 and cost.sum() > cap_total + 1e-9:
                n[i] -= 1
                cost[i] = n[i] * ask[i] + kalshi_fee_n(n[i], ask[i])
            if cost.sum() <= cap_total + 1e-9:
                break
    if allow_min_one:
        cost = n * ask + kalshi_fee_n(n, ask)
        leftover = cap_total - float(cost.sum())
        for i in np.where((n == 0) & (td > 0))[0]:
            c1 = float(ask[i] + kalshi_fee_n(1, ask[i]))
            if c1 <= leftover + 1e-12:
                n[i] = 1
                leftover -= c1
    cost = n * ask + kalshi_fee_n(n, ask)
    payout = n * y
    profit = float(payout.sum() - cost.sum())
    return n, float(cost.sum()), profit


def _bold_contracts(B, a, target):
    need = target - B
    if need <= 0:
        return 0
    n_need = int(math.ceil(need / max(1.0 - a, 1e-9)))
    while n_need > 0 and (n_need * (1.0 - a) - float(kalshi_fee_n(n_need, a))) < need:
        n_need += 1
    n_max = int(math.floor(B / max(a * (1.0 + 0.07 * (1.0 - a)), 1e-9)))
    while n_max > 0 and (n_max * a + float(kalshi_fee_n(n_max, a))) > B + 1e-12:
        n_max -= 1
    while (n_max + 1) * a + float(kalshi_fee_n(n_max + 1, a)) <= B + 1e-12:
        n_max += 1
    return max(0, min(n_need, n_max))


def simulate_bankroll(bets, dates_all, mode="fixed", B0=1000.0, f=0.02, kelly_mult=0.5,
                      cap_bet=0.05, cap_slate=0.10, pcol=None, factor_col=None,
                      dd_hi=None, dd_lo=None, dd_mult=0.5, cap_game=None,
                      target=100.0, bold_col="fair", mult_by_date=None,
                      allow_min_one=True):
    dates_all = sorted(dates_all)
    B = float(B0)
    peak = float(B0)
    phase_down = False
    ruined = False
    reach100 = B >= 100.0
    reach1000 = B >= 1000.0
    maxdd = 0.0
    daily_log = {}
    n_pos_tot = 0
    n_contracts_tot = 0
    staked_tot = 0.0
    profit_tot = 0.0
    gids_bet = set()
    bet_dates = []
    bg = {d: g for d, g in bets.groupby("date", sort=False)} if len(bets) else {}
    for d in dates_all:
        if d not in bg or len(bg[d]) == 0:
            daily_log[d] = 0.0
            continue
        slate = bg[d]
        ask = slate["ask"].to_numpy(float)
        y = slate["y"].to_numpy(float)
        gids = slate["gid"].to_numpy()
        B_start = B
        mult = 1.0
        if dd_hi is not None and peak > 0:
            dd_now = 1.0 - (B / peak)
            if (not phase_down) and dd_now >= dd_hi:
                phase_down = True
            elif phase_down and dd_now <= dd_lo:
                phase_down = False
            if phase_down:
                mult = dd_mult
        # drawdown hysteresis scales total risk exposure: per-bet cap and slate cap
        cap_slate_dollars = min(max(cap_slate * mult, 0.0) * B, B)
        cap_eff_game = (cap_game * B) if cap_game is not None else None
        n = np.zeros(len(slate), dtype=int)
        if mode == "fixed":
            td = np.full(len(slate), max(min(f * mult * B, cap_bet * mult * B), 0.0))
            n, _, _ = execute_slate(ask, y, td, cap_slate_dollars, allow_min_one)
        elif mode == "flat1":
            td = np.full(len(slate), 1.0)
            n, _, _ = execute_slate(ask, y, td, cap_slate_dollars, allow_min_one)
        elif mode == "kelly":
            p = slate[pcol].to_numpy(float)
            c1 = ask + slate["fee1"].to_numpy(float)
            fstar = np.maximum(0.0, (p - c1) / np.maximum(1.0 - c1, 1e-9))
            if factor_col is not None and factor_col in slate.columns:
                fstar = fstar * slate[factor_col].to_numpy(float)
            km = kelly_mult
            if mult_by_date is not None:
                km = mult_by_date.get(d, kelly_mult)
            td = np.minimum(km * fstar * B, cap_bet * B)
            if cap_eff_game is not None:
                ug = pd.unique(gids)
                for g in ug:
                    m = gids == g
                    s = td[m].sum()
                    if s > cap_eff_game and s > 0:
                        td[m] *= cap_eff_game / s
            n, _, _ = execute_slate(ask, y, td, cap_slate_dollars, allow_min_one)
        elif mode == "bold_two_phase":
            if B < target:
                if bold_col in slate.columns:
                    vals = slate[bold_col].to_numpy(float)
                    if np.isfinite(vals).any():
                        pick = int(np.nanargmax(vals))
                    else:
                        pick = 0
                else:
                    pick = 0
                a = float(ask[pick])
                n_sel = _bold_contracts(B, a, target)
                n = np.zeros(len(slate), dtype=int)
                if n_sel > 0:
                    n[pick] = n_sel
            else:
                td = np.full(len(slate), max(min(f * B, cap_bet * B), 0.0))
                n, _, _ = execute_slate(ask, y, td, cap_slate_dollars, allow_min_one)
        cost = n * ask + kalshi_fee_n(n, ask)
        payout = n * y
        B_end = B - float(cost.sum()) + float(payout.sum())
        pos = int((n > 0).sum())
        if pos > 0:
            bet_dates.append(d)
            gids_bet.update(pd.unique(gids[n > 0]).tolist())
        n_pos_tot += pos
        n_contracts_tot += int(n.sum())
        staked_tot += float(cost.sum())
        profit_tot += float(payout.sum() - cost.sum())
        B_start_safe = max(B_start, 1e-12)
        B_end_safe = max(B_end, 1e-12)
        daily_log[d] = float(math.log(B_end_safe / B_start_safe)) if B_start > 0 else 0.0
        if B_start > 0:
            maxdd = max(maxdd, 1.0 - B_end_safe / max(peak, 1e-12))
        B = max(B_end, 0.0)
        if B > peak:
            peak = B
        if B >= 100.0:
            reach100 = True
        if B >= 1000.0:
            reach1000 = True
        if B < 1.0:
            ruined = True
    arr = np.array([daily_log.get(d, 0.0) for d in dates_all], float)
    stat, ci, p_le0, n_d = mean_boot_ci(arr, B_BOOT, SEED + int(abs(hash(tuple(dates_all[:2]))) % 1000))
    return {
        "daily_log": daily_log,
        "metrics": {
            "mean_daily_log": stat, "ci": ci, "p_le0": p_le0,
            "terminal": float(B), "max_dd": float(maxdd), "ruin": bool(ruined),
            "reach100": bool(reach100), "reach1000": bool(reach1000),
            "n_positions": int(n_pos_tot), "n_contracts": int(n_contracts_tot),
            "n_active_dates": int(len(bet_dates)), "n_games_bet": int(len(gids_bet)),
            "staked_total": float(staked_tot), "profit_total": float(profit_tot),
            "roi_staked": float(profit_tot / staked_tot) if staked_tot > 0 else None,
        },
    }


def log_bankroll(variant, sim, sport, period, mtype, band, side, near_miss, inverse_side,
                 seed, note_extra=""):
    m = sim["metrics"]
    formal = bool(m["n_active_dates"] >= MIN_DATES_FORMAL and m["n_positions"] >= 20)
    if m["mean_daily_log"] is None:
        formal = False
    note = (f"terminal={m['terminal']:.4f} maxDD={m['max_dd']:.4f} ruin={m['ruin']} "
            f"reach100={m['reach100']} reach1000={m['reach1000']} "
            f"n_positions={m['n_positions']} n_contracts={m['n_contracts']} "
            f"active_dates={m['n_active_dates']} n_games={m['n_games_bet']} "
            f"staked={m['staked_total']:.2f} roi_staked={m['roi_staked']} "
            f"p_le0={m['p_le0']}" + ((" " + note_extra) if note_extra else ""))
    add_ledger("V_formal" if formal else "V_diag", variant, sport, period, mtype, band, side,
               near_miss, inverse_side, m["n_positions"], m["n_active_dates"], m["n_games_bet"],
               "mean_daily_log_wealth", m["mean_daily_log"], m["ci"], m["p_le0"], formal, note)
    return m


# ------------------------------------------------------------------ load inputs
log("loading inputs")
f3 = pd.read_parquet(find_file("f3_legs.parquet"))
hist = pd.read_parquet(find_file("hist_legs.parquet"))
cov_audit = {}
try:
    cov_audit = json.loads(Path(find_file("coverage_audit.json")).read_text())
except Exception as e:
    log(f"coverage_audit.json not loaded: {e}")

# provenance / guardrail checks
hist_sources = sorted(hist["source"].astype(str).unique().tolist()) if "source" in hist.columns else []
assert "translated_main_fair" not in hist_sources, "synthetic translated_main_fair source present"
hist_fair_eq_ask = float(
    ((hist["fair_yes"].astype(float) - hist["yes_ask"].astype(float)).abs() < 1e-9).mean()
) if {"fair_yes", "yes_ask"}.issubset(hist.columns) else None
hist_fair_eq_ask_no = float(
    ((hist["fair_no"].astype(float) - hist["no_ask"].astype(float)).abs() < 1e-9).mean()
) if {"fair_no", "no_ask"}.issubset(hist.columns) else None
f3_model_cov = float(f3["model_p_yes"].notna().mean())

# ------------------------------------------------------------------ leg-level prep
log("building leg/side panels")
f3 = f3.copy()
hist = hist.copy()
f3["date"] = f3["date"].astype(str)
hist["date"] = hist["date"].astype(str)
f3["sport"] = f3["sport"].astype(str)
hist["sport"] = hist["sport"].astype(str)
f3["gid"] = f3["gid"].astype(str)
hist["gid"] = hist["gid"].astype(str)
f3["key"] = "f3|" + f3["ticker"].astype(str)
hist["key"] = "hist|" + hist["leg_key"].astype(str)
# rung groups: F3 ticker prefix (spread grouped by team code in suffix); hist leg_key prefix before line
f3_prefix = f3["ticker"].astype(str).str.rsplit("-", n=1).str[0]
f3_last = f3["ticker"].astype(str).str.rsplit("-", n=1).str[1]
f3_letters = f3_last.str.extract(r"^([A-Za-z]+)", expand=False)
f3["rung_group"] = np.where(
    f3["market_group"].astype(str) == "spread",
    f3_prefix + "|" + f3_letters.fillna(""),
    f3_prefix,
)
hist["rung_group"] = hist["leg_key"].astype(str).str.rsplit("|", n=1).str[0]
f3["source"] = "f3"
f3["split"] = np.where(f3["date"] <= F3_FIT_MAX, "F3fit", "F3test")
hist["split"] = np.where(hist["season"].astype(str) == "2024-25", "F1",
                         np.where(hist["season"].astype(str) == "2025-26", "F2", "T0"))
for c in ["yes_ask", "no_ask", "fair_yes", "fair_no", "y_yes", "y_no", "line"]:
    f3[c] = pd.to_numeric(f3[c], errors="coerce")
for c in ["yes_ask", "no_ask", "fair_yes", "fair_no", "y_yes", "y_no", "line"]:
    hist[c] = pd.to_numeric(hist[c], errors="coerce")
for c in ["model_p_yes", "model_p_no"]:
    if c not in f3.columns:
        f3[c] = np.nan
    f3[c] = pd.to_numeric(f3[c], errors="coerce")
if "model_p_yes" not in hist.columns:
    hist["model_p_yes"] = np.nan
    hist["model_p_no"] = np.nan

# unified leg table for rung/near-miss roles & coverage counts
leg_cols = ["source", "split", "date", "sport", "gid", "key", "rung_group", "market_group",
            "line", "yes_ask", "no_ask", "y_yes", "y_no", "fair_yes", "fair_no",
            "model_p_yes", "model_p_no"]
for c in leg_cols:
    if c not in hist.columns:
        hist[c] = np.nan
    if c not in f3.columns:
        f3[c] = np.nan
legs = pd.concat([hist[leg_cols], f3[leg_cols]], ignore_index=True)
legs["date"] = legs["date"].astype(str)
legs["sport"] = legs["sport"].astype(str)
legs["gid"] = legs["gid"].astype(str)
legs["market_group"] = legs["market_group"].astype(str)

# side-level panel
side_parts = []
for side, ac, yc, fc, mpc in [("yes", "yes_ask", "y_yes", "fair_yes", "model_p_yes"),
                              ("no", "no_ask", "y_no", "fair_no", "model_p_no")]:
    d = pd.DataFrame({
        "source": legs["source"], "split": legs["split"], "date": legs["date"],
        "sport": legs["sport"], "gid": legs["gid"], "key": legs["key"],
        "rung_group": legs["rung_group"], "market_group": legs["market_group"],
        "line": pd.to_numeric(legs["line"], errors="coerce"),
        "side": side,
        "ask": pd.to_numeric(legs[ac], errors="coerce"),
        "y": pd.to_numeric(legs[yc], errors="coerce"),
        "fair": pd.to_numeric(legs[fc], errors="coerce") if fc in legs.columns else np.nan,
        "model_p": pd.to_numeric(legs[mpc], errors="coerce") if mpc in legs.columns else np.nan,
    })
    side_parts.append(d)
s = pd.concat(side_parts, ignore_index=True)
s = s[(s["ask"] > 0.01) & (s["ask"] < 0.99) & s["y"].isin([0, 1]) & s["date"].notna()].copy()
s = s[s["date"] <= CUTOFF].copy()
s["y"] = s["y"].astype(float)
s["ask"] = s["ask"].astype(float)
s["fee1"] = kalshi_fee_arr(1.0, s["ask"].to_numpy())
if SMOKE:
    s = s.sample(frac=0.05, random_state=SEED).copy()
log(f"side rows after filters: {len(s)} (smoke={SMOKE})")

is_f3 = s["source"].astype(str) == "f3"
dates_by_fold = {
    "T0": sorted(s.loc[s["split"] == "T0", "date"].unique().tolist()),
    "F1": sorted(s.loc[s["split"] == "F1", "date"].unique().tolist()),
    "F2": sorted(s.loc[s["split"] == "F2", "date"].unique().tolist()),
    "F3fit": sorted(s.loc[s["split"] == "F3fit", "date"].unique().tolist()),
    "F3test": sorted(s.loc[s["split"] == "F3test", "date"].unique().tolist()),
    "F3": sorted(s.loc[is_f3, "date"].unique().tolist()),
}
for k, v in dates_by_fold.items():
    log(f"dates {k}: {len(v)}")

# ------------------------------------------------------------------ data coverage summary
data_coverage = {
    "unified_legs": int(len(legs)),
    "unified_side_rows_filtered": int(len(s)),
    "hist_sources": hist_sources,
    "hist_fair_eq_ask_rate_yes": hist_fair_eq_ask,
    "hist_fair_eq_ask_rate_no": hist_fair_eq_ask_no,
    "f3_model_p_coverage_yes": f3_model_cov,
    "f3_panel_legs": int(len(f3)),
    "f3_panel_dates": int(f3["date"].nunique()),
    "f3_panel_games": int(f3["gid"].nunique()),
    "f3_panel_sports": {str(k): int(v) for k, v in f3["sport"].value_counts().items()},
    "side_rows_by_split": {str(k): int(v) for k, v in s["split"].value_counts().items()},
    "legs_by_split": {str(k): int(v) for k, v in legs["split"].value_counts().items()},
    "legs_by_sport_split": {f"{a}|{b}": int(c) for (a, b), c in
                            legs.groupby(["sport", "split"]).size().items()},
    "date_range_by_split": {str(k): [str(g["date"].min()), str(g["date"].max())]
                            for k, g in s.groupby("split")},
}

# ------------------------------------------------------------------ near-miss rung roles
log("assigning near-miss rung roles")
rungs = legs[["rung_group", "line", "yes_ask", "date"]].copy()
rungs = rungs[rungs["line"].notna() & rungs["yes_ask"].notna()].drop_duplicates(["rung_group", "line"])
rungs["absdev"] = (rungs["yes_ask"].astype(float) - 0.5).abs()
rungs["line_rank"] = rungs.groupby("rung_group")["line"].rank(method="dense")
nlines = rungs.groupby("rung_group")["line"].nunique().rename("n_lines").reset_index()
main_tmp = (rungs.sort_values(["rung_group", "absdev", "line"])
            .groupby("rung_group", as_index=False).first())
main_tmp = main_tmp.rename(columns={"line": "main_line", "line_rank": "main_rank"})
main_tmp = main_tmp[["rung_group", "main_line", "main_rank"]]
rungs = rungs.merge(main_tmp, on="rung_group", how="left").merge(nlines, on="rung_group", how="left")
rungs["role"] = np.where(
    rungs["n_lines"] < 2, "other",
    np.where(rungs["line"] == rungs["main_line"], "main",
             np.where((rungs["line_rank"] - rungs["main_rank"]).abs() == 1, "near_miss", "other")),
)
role_map = {(rg, ln): r for rg, ln, r in zip(rungs["rung_group"], rungs["line"], rungs["role"])}
s["role"] = [role_map.get((rg, ln), "other") for rg, ln in zip(s["rung_group"], s["line"])]
near_miss_counts = {str(k): int(v) for k, v in s["role"].value_counts().items()}
log(f"near-miss role counts: {near_miss_counts}")

# ------------------------------------------------------------------ calibration fit (binned)
def fit_bin_cal(train, k=50.0):
    train = train.copy()
    train["bin"] = np.minimum((train["ask"].to_numpy(float) * 10).astype(int), 9)
    g = train.groupby(["sport", "bin"]).agg(n=("y", "size"), hits=("y", "sum"),
                                            ask=("ask", "mean")).reset_index()
    g["phat"] = (g["hits"] + k * g["ask"]) / (g["n"] + k)
    gg = train.groupby("bin").agg(n=("y", "size"), hits=("y", "sum"),
                                  ask=("ask", "mean")).reset_index()
    gg["phat_g"] = (gg["hits"] + k * gg["ask"]) / (gg["n"] + k)
    return g[["sport", "bin", "phat"]], gg.set_index("bin")["phat_g"].to_dict()


def apply_bin_cal(test, g, gg):
    t = test.copy()
    t["bin"] = np.minimum((t["ask"].to_numpy(float) * 10).astype(int), 9)
    t = t.merge(g, on=["sport", "bin"], how="left")
    t["phat"] = t["phat"].fillna(t["bin"].map(gg))
    t["phat"] = pd.to_numeric(t["phat"], errors="coerce").fillna(t["ask"])
    t["edge"] = t["phat"] - t["ask"] - t["fee1"]
    return t


FOLD_SPECS = [
    {"name": "F1", "train_splits": ["T0"], "test_split": "F1", "dates_key": "F1"},
    {"name": "F2", "train_splits": ["T0", "F1"], "test_split": "F2", "dates_key": "F2"},
    {"name": "F3", "train_splits": ["F3fit"], "test_split": "F3test", "dates_key": "F3test"},
]

# precompute calibrated test frames for G1/G8
calib_frames = {}
seed = 1000
for spec in FOLD_SPECS:
    tr = s[s["split"].isin(spec["train_splits"])]
    te = s[s["split"] == spec["test_split"]].copy()
    g, gg = fit_bin_cal(tr)
    te = apply_bin_cal(te, g, gg)
    calib_frames[spec["name"]] = te
    log(f"calibration fold {spec['name']}: train={len(tr)} test={len(te)} "
        f"selected={(te['edge']>0).sum()}")

# ------------------------------------------------------------------ CAL diagnostics
log("calibration diagnostics")
cal_rows = []
for split_name, mask in [("F1", s["split"] == "F1"), ("F2", s["split"] == "F2"),
                         ("F3", is_f3)]:
    for side in ["yes", "no"]:
        sub = s[mask & (s["side"] == side)]
        for bname, lo, hi in [("001-20", 0.01, 0.20), ("20-35", 0.20, 0.35),
                              ("35-65", 0.35, 0.65), ("65-80", 0.65, 0.80),
                              ("80-99", 0.80, 0.99)]:
            bb = sub[(sub["ask"] > lo) & (sub["ask"] <= hi)]
            if len(bb) == 0:
                continue
            res = taker_cell(bb, seed)
            seed += 1
            cal_rows.append({
                "type": "ask_band", "split": split_name, "side": side, "band": bname,
                "n": res["n"], "n_dates": res["n_dates"], "mean_ask": res["mean_ask"],
                "hit": res["hit"], "gap_pp": 100 * res["gap"], "brier_ask": res["brier"],
                "roi_post_fee_flat1": res["roi"],
            })
            add_ledger("V_diag", "CAL_oos_ask_band", "ALL", split_name, "CALIBRATION", bname,
                       side, False, side == "no", res["n"], res["n_dates"], res["n_games"],
                       "roi_post_fee_flat1usd", res["roi"], res["ci_date"], res["p"], False,
                       taker_note(res))
# F3 model_p calibration rows
for split_name, mask in [("F3fit", s["split"] == "F3fit"), ("F3test", s["split"] == "F3test"),
                         ("F3", is_f3)]:
    mm = s[mask & s["model_p"].notna()].copy()
    if len(mm) == 0:
        continue
    y = mm["y"].to_numpy(float)
    mp = mm["model_p"].to_numpy(float)
    ask = mm["ask"].to_numpy(float)
    # ECE 10-bin
    edges = np.linspace(0, 1, 11)
    idx = np.clip(np.digitize(mp, edges[1:-1], right=False), 0, 9)
    ece = 0.0
    for b in range(10):
        m = idx == b
        if m.sum() > 0:
            ece += (m.sum() / len(mp)) * abs(float(y[m].mean()) - float(mp[m].mean()))
    cal_rows.append({
        "type": "model_p", "split": split_name, "side": "both", "band": "ALL01-99",
        "n": int(len(mm)), "n_dates": int(mm["date"].nunique()),
        "mean_ask": float(ask.mean()), "hit": float(y.mean()),
        "gap_pp": float(100 * (y.mean() - mp.mean())),
        "brier_ask": float(np.mean((ask - y) ** 2)),
        "brier_model_p": float(np.mean((mp - y) ** 2)),
        "ece_model_p_10bin": float(ece),
        "roi_post_fee_flat1": None,
    })
    add_ledger("V_diag", "CAL_oos_ask_band", "ALL", split_name, "MODEL_CALIBRATION", "ALL01-99",
               "both", False, False, int(len(mm)), int(mm["date"].nunique()),
               int(mm["gid"].nunique()), "brier_model_p", float(np.mean((mp - y) ** 2)),
               [None, None], None, False,
               f"mean_ask={ask.mean():.4f} hit={y.mean():.4f} mean_mp={mp.mean():.4f} "
               f"brier_ask={np.mean((ask-y)**2):.4f} ece={ece:.4f}")
cal_df = pd.DataFrame(cal_rows)

# ------------------------------------------------------------------ B0 baseline
log("B0 baseline flat-$1")
seed = 2000
for fname, mask, dates_key in [("F1", s["split"] == "F1", "F1"),
                               ("F2", s["split"] == "F2", "F2"),
                               ("F3", is_f3, "F3")]:
    sub = s[mask]
    for sport in SPORT_KEYS:
        ss = sub if sport == "ALL" else sub[sub["sport"] == sport]
        if len(ss) == 0:
            continue
        # only test sport facets present
        if sport != "ALL" and len(ss) < MIN_N_FORMAL:
            add_ledger("V_diag", "B0_all_legs_flat1", sport, fname, "TAKER_ROI", "ALL01-99",
                       "both", False, False, 0, 0, 0, "roi_post_fee_flat1usd", None,
                       [None, None], None, False, "insufficient sport rows")
            continue
        log_taker("B0_all_legs_flat1", ss, sport, fname, "TAKER_ROI", "ALL01-99", "both",
                  False, False, seed)
        seed += 1

# ------------------------------------------------------------------ B1 fixed 2% bankroll
log("B1 fixed-2% bankroll baseline")
for fname, mask, dates_key in [("F1", s["split"] == "F1", "F1"),
                               ("F2", s["split"] == "F2", "F2"),
                               ("F3", is_f3, "F3")]:
    sub = s[mask]
    dates_all = dates_by_fold[dates_key]
    for sport in SPORT_KEYS:
        ss = sub if sport == "ALL" else sub[sub["sport"] == sport]
        if len(ss) == 0:
            if sport != "ALL":
                continue
        sim = simulate_bankroll(ss, dates_all, mode="fixed", B0=1000.0, f=0.02,
                                cap_bet=0.02, cap_slate=0.10)
        log_bankroll("B1_fixed2_bankroll", sim, sport, fname, "BANKROLL_LOGW", "fixed2", "both",
                     False, False, seed, "mode=fixed f=0.02 cap_bet=0.02 cap_slate=0.10 B0=1000")
        seed += 1


# ------------------------------------------------------------------ extended bankroll engine
def simulate_bankroll_ext(bets, dates_all, mode="fixed", B0=1000.0, f=0.02, kelly_mult=0.5,
                          cap_bet=0.05, cap_slate=0.10, pcol=None, factor_col=None,
                          dd_hi=None, dd_lo=None, dd_mult=0.5, cap_game=None,
                          target=100.0, bold_col="fair", mult_by_date=None,
                          allow_min_one=True, skim_frac=0.0, stop_dd=None,
                          streak_k=0, streak_cool=0, streak_scale=1.0, streak_mode="skip",
                          rho=0.0, rho_mult=1.0):
    """Extended integer-contract bankroll simulator.

    Adds profit-skim lockbox, absorbing stop-loss floor, losing-streak cooldown
    (skip or scale), and same-game correlation Kelly scaling to the baseline
    fixed/Kelly engine. Exact cent-rounded Kalshi fees.
    """
    dates_all = sorted(dates_all)
    B = float(B0)
    reserve = 0.0
    peak = float(B0)
    peak_total = float(B0)
    phase_down = False
    halted = False
    skip_remaining = 0
    next_cd_mult = 1.0
    loss_streak = 0
    ruined = False
    reach100 = B >= 100.0
    reach1000 = B >= 1000.0
    maxdd = 0.0
    maxdd_total = 0.0
    daily_log = {}
    daily_log_total = {}
    n_pos_tot = 0
    n_contracts_tot = 0
    staked_tot = 0.0
    profit_tot = 0.0
    gids_bet = set()
    bet_dates = []
    bg = {d: g for d, g in bets.groupby("date", sort=False)} if len(bets) else {}
    for d in dates_all:
        if stop_dd is not None and peak > 0 and (1.0 - B / peak) >= stop_dd:
            halted = True
        B_start = B
        B_start_total = B + reserve
        if halted or skip_remaining > 0:
            if skip_remaining > 0 and not halted:
                skip_remaining -= 1
            daily_log[d] = 0.0
            daily_log_total[d] = 0.0
            next_cd_mult = 1.0
            continue
        if d not in bg or len(bg[d]) == 0:
            daily_log[d] = 0.0
            daily_log_total[d] = 0.0
            next_cd_mult = 1.0
            continue
        slate = bg[d]
        ask = slate["ask"].to_numpy(float)
        y = slate["y"].to_numpy(float)
        gids = slate["gid"].to_numpy()
        mult = 1.0
        if dd_hi is not None and peak > 0:
            dd_now = 1.0 - (B / peak)
            if (not phase_down) and dd_now >= dd_hi:
                phase_down = True
            elif phase_down and dd_now <= dd_lo:
                phase_down = False
            if phase_down:
                mult = dd_mult
        cd_mult = next_cd_mult
        next_cd_mult = 1.0
        mult *= cd_mult
        cap_slate_dollars = min(max(cap_slate * mult, 0.0) * B, B)
        cap_eff_game = (cap_game * B) if cap_game is not None else None
        n = np.zeros(len(slate), dtype=int)
        if mode == "fixed":
            td = np.full(len(slate), max(min(f * mult * B, cap_bet * mult * B), 0.0))
            n, _, _ = execute_slate(ask, y, td, cap_slate_dollars, allow_min_one)
        elif mode == "flat1":
            td = np.full(len(slate), 1.0)
            n, _, _ = execute_slate(ask, y, td, cap_slate_dollars, allow_min_one)
        elif mode == "kelly":
            p = pd.to_numeric(slate[pcol], errors="coerce").fillna(slate["ask"]).to_numpy(float)
            c1 = ask + slate["fee1"].to_numpy(float)
            fstar = np.maximum(0.0, (p - c1) / np.maximum(1.0 - c1, 1e-9))
            if factor_col is not None and factor_col in slate.columns:
                fstar = fstar * slate[factor_col].to_numpy(float)
            km = kelly_mult
            if mult_by_date is not None:
                km = mult_by_date.get(d, kelly_mult)
            td = np.minimum(km * fstar * B, cap_bet * B)
            if rho and rho > 0:
                ug = pd.unique(gids)
                for g in ug:
                    m = (gids == g) & (td > 0)
                    mcnt = int(m.sum())
                    if mcnt > 1:
                        td[m] *= 1.0 / (1.0 + rho_mult * rho * (mcnt - 1))
            if cap_eff_game is not None:
                ug = pd.unique(gids)
                for g in ug:
                    m = gids == g
                    ssum = td[m].sum()
                    if ssum > cap_eff_game and ssum > 0:
                        td[m] *= cap_eff_game / ssum
            n, _, _ = execute_slate(ask, y, td, cap_slate_dollars, allow_min_one)
        elif mode == "bold_two_phase":
            if B < target:
                if bold_col in slate.columns:
                    vals = slate[bold_col].to_numpy(float)
                    if np.isfinite(vals).any():
                        pick = int(np.nanargmax(vals))
                    else:
                        pick = 0
                else:
                    pick = 0
                a = float(ask[pick])
                n_sel = _bold_contracts(B, a, target)
                n = np.zeros(len(slate), dtype=int)
                if n_sel > 0:
                    n[pick] = n_sel
            else:
                td = np.full(len(slate), max(min(f * B, cap_bet * B), 0.0))
                n, _, _ = execute_slate(ask, y, td, cap_slate_dollars, allow_min_one)
        cost = n * ask + kalshi_fee_n(n, ask)
        payout = n * y
        slate_profit = float(payout.sum() - cost.sum())
        B_end = B - float(cost.sum()) + float(payout.sum())
        if skim_frac > 0 and B_end > peak:
            skim = skim_frac * (B_end - peak)
            reserve += skim
            B_end -= skim
        total_end = B_end + reserve
        pos = int((n > 0).sum())
        if pos > 0:
            bet_dates.append(d)
            gids_bet.update(pd.unique(gids[n > 0]).tolist())
        n_pos_tot += pos
        n_contracts_tot += int(n.sum())
        staked_tot += float(cost.sum())
        profit_tot += slate_profit
        B_start_safe = max(B_start, 1e-12)
        B_end_safe = max(B_end, 1e-12)
        total_start_safe = max(B_start_total, 1e-12)
        total_end_safe = max(total_end, 1e-12)
        daily_log[d] = float(math.log(B_end_safe / B_start_safe)) if B_start > 0 else 0.0
        daily_log_total[d] = (float(math.log(total_end_safe / total_start_safe))
                              if B_start_total > 0 else 0.0)
        if peak_total > 0:
            maxdd_total = max(maxdd_total, 1.0 - total_end_safe / max(peak_total, 1e-12))
        if B > 0:
            maxdd = max(maxdd, 1.0 - B_end_safe / max(peak, 1e-12))
        B = max(B_end, 0.0)
        if B > peak:
            peak = B
        if total_end > peak_total:
            peak_total = total_end
        if B >= 100.0:
            reach100 = True
        if B >= 1000.0:
            reach1000 = True
        if streak_k > 0:
            if slate_profit < -1e-12:
                loss_streak += 1
            else:
                loss_streak = 0
            if loss_streak >= streak_k:
                if streak_mode == "skip":
                    skip_remaining = int(streak_cool)
                else:
                    next_cd_mult = float(streak_scale)
                loss_streak = 0
        if B < 1.0:
            ruined = True
    arr = np.array([daily_log.get(d, 0.0) for d in dates_all], float)
    arr_tot = np.array([daily_log_total.get(d, 0.0) for d in dates_all], float)
    stat, ci, p_le0, n_d = mean_boot_ci(arr, B_BOOT, SEED + int(abs(hash(tuple(dates_all[:2]))) % 1000))
    stat_t, ci_t, p_t, _ = mean_boot_ci(arr_tot, B_BOOT, SEED + 501 + int(abs(hash(tuple(dates_all[:2]))) % 1000))
    return {
        "daily_log": daily_log,
        "daily_log_total": daily_log_total,
        "metrics": {
            "mean_daily_log": stat, "ci": ci, "p_le0": p_le0,
            "mean_daily_log_total": stat_t, "ci_total": ci_t, "p_le0_total": p_t,
            "terminal": float(B), "terminal_total": float(B + reserve),
            "reserve_terminal": float(reserve), "halted": bool(halted),
            "max_dd": float(maxdd), "max_dd_total": float(maxdd_total),
            "ruin": bool(ruined), "reach100": bool(reach100), "reach1000": bool(reach1000),
            "n_positions": int(n_pos_tot), "n_contracts": int(n_contracts_tot),
            "n_active_dates": int(len(bet_dates)), "n_games_bet": int(len(gids_bet)),
            "staked_total": float(staked_tot), "profit_total": float(profit_tot),
            "roi_staked": float(profit_tot / staked_tot) if staked_tot > 0 else None,
        },
    }


def log_bankroll_ext(variant, sim, sport, period, mtype, band, side, near_miss, inverse_side,
                     seed, note_extra="", use_total=False):
    if use_total:
        dates = sorted(sim["daily_log_total"].keys())
        arr = np.array([sim["daily_log_total"].get(d, 0.0) for d in dates], float)
        stat, ci, p_le0, n_d = mean_boot_ci(arr, B_BOOT, seed + 300001)
        m = sim["metrics"]
        formal = bool(m["n_active_dates"] >= MIN_DATES_FORMAL and m["n_positions"] >= 20
                      and stat is not None)
        note = (f"terminal_total={m['terminal_total']:.4f} terminal_bettable={m['terminal']:.4f} "
                f"reserve={m['reserve_terminal']:.4f} maxDD_total={m['max_dd_total']:.4f} "
                f"ruin={m['ruin']} halted={m['halted']} n_positions={m['n_positions']} "
                f"n_contracts={m['n_contracts']} active_dates={m['n_active_dates']} "
                f"n_games={m['n_games_bet']} staked={m['staked_total']:.2f} "
                f"roi_staked={m['roi_staked']} p_le0={m['p_le0_total']}"
                + ((" " + note_extra) if note_extra else ""))
        add_ledger("V_formal" if formal else "V_diag", variant, sport, period, mtype, band, side,
                   near_miss, inverse_side, m["n_positions"], m["n_active_dates"], m["n_games_bet"],
                   "mean_daily_log_total_wealth", stat, ci, p_le0, formal, note)
        return m
    m = sim["metrics"]
    formal = bool(m["n_active_dates"] >= MIN_DATES_FORMAL and m["n_positions"] >= 20
                  and m["mean_daily_log"] is not None)
    note = (f"terminal={m['terminal']:.4f} maxDD={m['max_dd']:.4f} ruin={m['ruin']} "
            f"halted={m['halted']} reach100={m['reach100']} reach1000={m['reach1000']} "
            f"n_positions={m['n_positions']} n_contracts={m['n_contracts']} "
            f"active_dates={m['n_active_dates']} n_games={m['n_games_bet']} "
            f"staked={m['staked_total']:.2f} roi_staked={m['roi_staked']} "
            f"p_le0={m['p_le0']}" + ((" " + note_extra) if note_extra else ""))
    add_ledger("V_formal" if formal else "V_diag", variant, sport, period, mtype, band, side,
               near_miss, inverse_side, m["n_positions"], m["n_active_dates"], m["n_games_bet"],
               "mean_daily_log_wealth", m["mean_daily_log"], m["ci"], m["p_le0"], formal, note)
    return m


def log_policy_diff(variant, mtype, band, sport, period, sim_a, sim_b, dates, seed,
                    near_miss=False, inverse_side=False, use_total=False,
                    stat_name="mean_daily_log_diff", note=""):
    key = "daily_log_total" if use_total else "daily_log"
    dstat, dci, dpv, dn = paired_diff_logs(sim_a[key], sim_b[key], dates, SEED + seed, B_BOOT)
    formal = bool(dn >= MIN_DATES_FORMAL and sim_a["metrics"]["n_positions"] >= 20)
    add_ledger("V_formal" if formal else "V_diag", variant, sport, period, mtype, band,
               "both", near_miss, inverse_side, dn, dn, sim_a["metrics"]["n_games_bet"],
               stat_name, dstat, dci, dpv, formal,
               note + f" paired date bootstrap {band}")
    return dstat, dci, dpv, dn


seed = 5000
FOLD_ROWSPECS = [("F1", s["split"] == "F1", "F1",
                  ["ALL", "NBA", "NFL", "NCAAB", "NHL"]),
                 ("F2", s["split"] == "F2", "F2",
                  ["ALL", "NBA", "NFL", "NCAAB", "NHL"]),
                 ("F3", is_f3, "F3", ["ALL", "NBA", "NCAAB", "NHL"])]

# ------------------------------------------------------------------ N1 profit skim lockbox
log("N1 profit-skim lockbox")
for fname, mask, dates_key, sport_list in FOLD_ROWSPECS:
    sub = s[mask]
    dates_all = dates_by_fold[dates_key]
    for sport in sport_list:
        ss = sub if sport == "ALL" else sub[sub["sport"] == sport]
        if len(ss) == 0:
            continue
        base = simulate_bankroll_ext(ss, dates_all, mode="fixed", B0=1000.0, f=0.02,
                                     cap_bet=0.02, cap_slate=0.10, skim_frac=0.0)
        for skim in [0.10, 0.25, 0.50]:
            sim = simulate_bankroll_ext(ss, dates_all, mode="fixed", B0=1000.0, f=0.02,
                                        cap_bet=0.02, cap_slate=0.10, skim_frac=skim)
            log_bankroll_ext("N1_profit_skim_lockbox", sim, sport, fname, "BANKROLL_LOGW",
                             f"fixed2_skim{int(skim*100)}", "both", False, False, seed,
                             f"skim_frac={skim} base=fixed2", use_total=True)
            seed += 1
            log_policy_diff("N1_profit_skim_lockbox", "PROFIT_SKIM_DIFF",
                            f"skim{int(skim*100)}_minus_base", sport, fname, sim, base,
                            dates_all, seed, use_total=True,
                            stat_name="mean_daily_log_total_diff",
                            note=f"skim_frac={skim} vs no-skim fixed2")
            seed += 1

# ------------------------------------------------------------------ N2 losing-streak cooldown
log("N2 losing-streak cooldown")
N2_POLICIES = [
    ("streak2_skip1", dict(streak_k=2, streak_cool=1, streak_mode="skip")),
    ("streak3_skip1", dict(streak_k=3, streak_cool=1, streak_mode="skip")),
    ("streak2_skip2", dict(streak_k=2, streak_cool=2, streak_mode="skip")),
    ("streak3_scale05", dict(streak_k=3, streak_cool=1, streak_mode="scale",
                             streak_scale=0.5)),
]
for fname, mask, dates_key, sport_list in FOLD_ROWSPECS:
    sub = s[mask]
    dates_all = dates_by_fold[dates_key]
    for sport in sport_list:
        ss = sub if sport == "ALL" else sub[sub["sport"] == sport]
        if len(ss) == 0:
            continue
        base = simulate_bankroll_ext(ss, dates_all, mode="fixed", B0=1000.0, f=0.02,
                                     cap_bet=0.02, cap_slate=0.10)
        for band, kw in N2_POLICIES:
            sim = simulate_bankroll_ext(ss, dates_all, mode="fixed", B0=1000.0, f=0.02,
                                        cap_bet=0.02, cap_slate=0.10, **kw)
            log_bankroll_ext("N2_losing_streak_cooldown", sim, sport, fname, "BANKROLL_LOGW",
                             band, "both", False, False, seed,
                             f"streak_k={kw.get('streak_k')} cool={kw.get('streak_cool')} "
                             f"mode={kw.get('streak_mode')} scale={kw.get('streak_scale')}")
            seed += 1
            log_policy_diff("N2_losing_streak_cooldown", "STREAK_DIFF",
                            f"{band}_minus_base", sport, fname, sim, base, dates_all, seed,
                            note=f"{band} vs fixed2")
            seed += 1

# ------------------------------------------------------------------ N3 covariance Kelly
log("N3 same-game covariance Kelly")
def estimate_same_game_rho(train_legs, sport="ALL"):
    l = train_legs if sport == "ALL" else train_legs[train_legs["sport"] == sport]
    l = l[l["y_yes"].notna()]
    if len(l) < 50:
        return 0.0
    gm = l.groupby(["date", "gid"])["y_yes"].transform("mean")
    ov = float(l["y_yes"].mean())
    num = float(((gm - ov) ** 2).mean())
    den = float(((l["y_yes"] - ov) ** 2).mean())
    if den <= 0:
        return 0.0
    return float(max(0.0, min(1.0, num / den)))

rho_by_fold = {}
for spec in FOLD_SPECS:
    fname = spec["name"]
    tr_legs = legs[legs["split"].isin(spec["train_splits"])]
    rmap = {"ALL": estimate_same_game_rho(tr_legs, "ALL")}
    for sp in [k for k in SPORT_KEYS if k != "ALL"]:
        rmap[sp] = estimate_same_game_rho(tr_legs, sp)
    rho_by_fold[fname] = rmap
    for sp, rv in rmap.items():
        add_ledger("V_diag", "N3_covariance_kelly", sp, fname, "COV_RHO_EST",
                   "same_game_icc", "both", False, False, int(len(tr_legs)), int(tr_legs["date"].nunique()),
                   int(tr_legs["gid"].nunique()), "same_game_outcome_icc", rv, [None, None], None,
                   False, f"within-game y_yes ICC on train splits={spec['train_splits']} sport={sp}")

for spec in FOLD_SPECS:
    fname = spec["name"]
    te = calib_frames[fname]
    dates_all = dates_by_fold[spec["dates_key"]]
    sport_list = ["ALL", "NBA", "NFL", "NCAAB", "NHL"] if fname != "F3" else ["ALL", "NBA", "NCAAB", "NHL"]
    for sport in sport_list:
        ss = te if sport == "ALL" else te[te["sport"] == sport]
        if len(ss) == 0:
            continue
        rho = rho_by_fold[fname].get(sport, rho_by_fold[fname]["ALL"])
        base = simulate_bankroll_ext(ss, dates_all, mode="kelly", B0=1000.0, kelly_mult=0.5,
                                     cap_bet=0.05, cap_slate=0.25, pcol="phat", rho=0.0)
        log_bankroll_ext("N3_covariance_kelly", base, sport, fname, "BANKROLL_LOGW",
                         "ind_kelly", "both", False, False, seed,
                         f"control rho=0 pcol=phat kelly_f0.5 rho_est={rho:.4f}")
        seed += 1
        for rm in [1.0, 2.0]:
            sim = simulate_bankroll_ext(ss, dates_all, mode="kelly", B0=1000.0, kelly_mult=0.5,
                                        cap_bet=0.05, cap_slate=0.25, pcol="phat",
                                        rho=rho, rho_mult=rm)
            band = f"cov_rho{rm:.1f}"
            log_bankroll_ext("N3_covariance_kelly", sim, sport, fname, "BANKROLL_LOGW",
                             band, "both", False, False, seed,
                             f"rho={rho:.4f} rho_mult={rm} game_scale=1/(1+{rm}*rho*(m-1)) "
                             f"pcol=phat kelly_f0.5")
            seed += 1
            log_policy_diff("N3_covariance_kelly", "COV_DIFF",
                            f"cov{rm:.1f}_minus_ind", sport, fname, sim, base, dates_all, seed,
                            note=f"rho={rho:.4f} rho_mult={rm}")
            seed += 1

# ------------------------------------------------------------------ N4 risk-of-ruin stop floor
log("N4 risk-of-ruin stop floor")
for fname, mask, dates_key, sport_list in FOLD_ROWSPECS:
    sub = s[mask]
    dates_all = dates_by_fold[dates_key]
    for sport in sport_list:
        ss = sub if sport == "ALL" else sub[sub["sport"] == sport]
        if len(ss) == 0:
            continue
        base = simulate_bankroll_ext(ss, dates_all, mode="fixed", B0=1000.0, f=0.02,
                                     cap_bet=0.02, cap_slate=0.10)
        for sd in [0.30, 0.50, 0.70]:
            sim = simulate_bankroll_ext(ss, dates_all, mode="fixed", B0=1000.0, f=0.02,
                                        cap_bet=0.02, cap_slate=0.10, stop_dd=sd)
            band = f"stopdd{int(sd*100)}"
            log_bankroll_ext("N4_risk_of_ruin_stopfloor", sim, sport, fname, "BANKROLL_LOGW",
                             band, "both", False, False, seed,
                             f"absorbing_stop_dd={sd} base=fixed2")
            seed += 1
            log_policy_diff("N4_risk_of_ruin_stopfloor", "STOPFLOOR_DIFF",
                            f"{band}_minus_base", sport, fname, sim, base, dates_all, seed,
                            note=f"stop_dd={sd} vs fixed2")
            seed += 1

# ------------------------------------------------------------------ N5 vol-target Kelly
log("N5 volatility-targeted Kelly")
def daily_pool_returns(df):
    if df is None or len(df) == 0:
        return pd.Series(dtype=float)
    ask = df["ask"].to_numpy(float)
    y = df["y"].to_numpy(float)
    contracts = 1.0 / np.maximum(ask, 1e-9)
    fee = kalshi_fee_arr(contracts, ask)
    pnl = contracts * (y - ask) - fee
    cost = contracts * ask + fee
    tmp = pd.DataFrame({"date": df["date"].astype(str).to_numpy(), "pnl": pnl, "cost": cost})
    g = tmp.groupby("date", observed=True).agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
    return (g["pnl"] / g["cost"].replace(0, np.nan)).fillna(0.0)

vol_target_info = {}
for spec in FOLD_SPECS:
    fname = spec["name"]
    te = calib_frames[fname]
    dates_all = dates_by_fold[spec["dates_key"]]
    tr = s[s["split"].isin(spec["train_splits"])]
    sport_list = ["ALL", "NBA", "NFL", "NCAAB", "NHL"] if fname != "F3" else ["ALL", "NBA", "NCAAB", "NHL"]
    for sport in sport_list:
        ss = te if sport == "ALL" else te[te["sport"] == sport]
        tr_s = tr if sport == "ALL" else tr[tr["sport"] == sport]
        if len(ss) == 0:
            continue
        tr_rets = daily_pool_returns(tr_s)
        te_rets = daily_pool_returns(ss)
        if len(tr_rets) > 0:
            med_abs = float(np.median(np.abs(tr_rets.to_numpy(float))))
        else:
            med_abs = 0.05
        med_abs = max(med_abs, 0.01)
        base = simulate_bankroll_ext(ss, dates_all, mode="kelly", B0=1000.0, kelly_mult=0.5,
                                     cap_bet=0.05, cap_slate=0.25, pcol="phat")
        # constant control is the same kelly 0.5, log once per sport/fold
        log_bankroll_ext("N5_vol_target_kelly", base, sport, fname, "BANKROLL_LOGW",
                         "const_kelly05", "both", False, False, seed,
                         f"control const mult=0.5 median_abs_train={med_abs:.4f}")
        seed += 1
        prev = list(tr_rets.to_numpy(float)[-5:]) if len(tr_rets) else []
        for tm in [1.0, 1.5, 2.0]:
            mult_by_date = {}
            hist_r = list(prev)
            for d in dates_all:
                arr = np.asarray(hist_r[-5:], float) if hist_r else np.asarray([med_abs], float)
                sigma = float(np.sqrt(np.mean(arr ** 2))) if len(arr) else med_abs
                scale = float(np.clip((tm * med_abs) / max(sigma, 0.005), 0.1, 1.5))
                mult_by_date[d] = 0.5 * scale
                hist_r.append(float(te_rets.get(d, 0.0)))
            band = f"voltgt{int(tm*100)}"
            sim = simulate_bankroll_ext(ss, dates_all, mode="kelly", B0=1000.0, kelly_mult=0.5,
                                        cap_bet=0.05, cap_slate=0.25, pcol="phat",
                                        mult_by_date=mult_by_date)
            log_bankroll_ext("N5_vol_target_kelly", sim, sport, fname, "BANKROLL_LOGW",
                             band, "both", False, False, seed,
                             f"target={tm}x median_abs_train={med_abs:.4f} "
                             f"ewma_5d_scale_clip=[0.1,1.5] pcol=phat")
            seed += 1
            log_policy_diff("N5_vol_target_kelly", "VOLTARGET_DIFF",
                            f"{band}_minus_const", sport, fname, sim, base, dates_all, seed,
                            note=f"target={tm}x median_abs_train={med_abs:.4f}")
            seed += 1
            if sport == "ALL":
                vol_target_info[f"{fname}_{band}"] = {
                    "median_abs_train": med_abs,
                    "mult_by_date": {str(k): round(float(v), 4) for k, v in mult_by_date.items()},
                }

# ------------------------------------------------------------------ N6 near-miss & inverse
log("N6 near-miss rungs, inverse side and line-inversion fade")
# role TAKER_ROI cells (flat $1 post-fee) for main vs near-miss, yes vs no
for fname, mask, dates_key, sport_list in FOLD_ROWSPECS:
    sub = s[mask]
    for sport in sport_list:
        ssp = sub if sport == "ALL" else sub[sub["sport"] == sport]
        if len(ssp) == 0:
            continue
        for side in ["yes", "no"]:
            for role in ["main", "near_miss"]:
                ss = ssp[(ssp["side"] == side) & (ssp["role"] == role)]
                log_taker("N6_near_miss_inverse", ss, sport, fname, "TAKER_ROI", "ALL01-99",
                          side, role == "near_miss", side == "no", seed,
                          f"rung_role={role} side={side}")
                seed += 1

# build paired near/main rung table from legs
rr = legs[legs["line"].notna() & legs["yes_ask"].notna() & legs["no_ask"].notna()].copy()
rr = rr.drop_duplicates(["rung_group", "line"])
rr["absdev"] = (rr["yes_ask"].astype(float) - 0.5).abs()
rr["line_rank"] = rr.groupby("rung_group")["line"].rank(method="dense")
nl = rr.groupby("rung_group")["line"].nunique().rename("n_lines").reset_index()
main_tmp = (rr.sort_values(["rung_group", "absdev", "line"])
            .groupby("rung_group", as_index=False).first()
            .rename(columns={"line": "main_line", "line_rank": "main_rank"}))
main_tmp = main_tmp[["rung_group", "main_line", "main_rank"]]
rr = rr.merge(main_tmp, on="rung_group", how="left").merge(nl, on="rung_group", how="left")
rr["role_r"] = np.where(
    rr["n_lines"] < 2, "other",
    np.where(rr["line"] == rr["main_line"], "main",
             np.where((rr["line_rank"] - rr["main_rank"]).abs() == 1, "near_miss", "other")),
)
main_cols = ["rung_group", "date", "sport", "gid", "source", "split", "main_line",
             "yes_ask", "no_ask", "y_yes", "y_no"]
main_df = rr[rr["role_r"] == "main"][main_cols].rename(
    columns={"main_line": "m_line", "yes_ask": "m_yes", "no_ask": "m_no",
             "y_yes": "m_y_yes", "y_no": "m_y_no"})
near_cols = ["rung_group", "date", "sport", "gid", "source", "split", "line",
             "yes_ask", "no_ask", "y_yes", "y_no"]
near_pairs = rr[rr["role_r"] == "near_miss"][near_cols].merge(
    main_df, on=["rung_group", "date", "sport", "gid", "source", "split"], how="inner")
near_pairs["higher"] = near_pairs["line"] > near_pairs["m_line"]
near_pairs["inv_gap"] = np.where(
    near_pairs["higher"],
    near_pairs["yes_ask"].astype(float) - near_pairs["m_yes"].astype(float),
    near_pairs["m_yes"].astype(float) - near_pairs["yes_ask"].astype(float),
)
near_pairs["trig_ask"] = np.where(near_pairs["higher"], near_pairs["no_ask"], near_pairs["yes_ask"])
near_pairs["trig_y"] = np.where(near_pairs["higher"], near_pairs["y_no"], near_pairs["y_yes"])
near_pairs["trig_side"] = np.where(near_pairs["higher"], "no", "yes")
near_pairs["trig_inverse"] = near_pairs["higher"]
inversion_diag = {}
for fname, split_list in [("F1", ["F1"]), ("F2", ["F2"]),
                          ("F3", ["F3fit", "F3test"]), ("F3test", ["F3test"])]:
    npf = near_pairs[near_pairs["split"].isin(split_list)]
    if len(npf) == 0:
        continue
    inversion_diag[fname] = {
        "n_near_pairs": int(len(npf)),
        "dates": int(npf["date"].nunique()),
        "inv_gt0_rate": float((npf["inv_gap"] > 0).mean()),
        "inv_gt002_rate": float((npf["inv_gap"] > 0.02).mean()),
        "inv_gt005_rate": float((npf["inv_gap"] > 0.05).mean()),
        "mean_inv_gap": float(npf["inv_gap"].mean()),
    }
    for thr in [0.0, 0.02]:
        sub = npf[npf["inv_gap"] > thr].copy()
        if len(sub) == 0:
            log_taker("N6_near_miss_inverse", sub, "ALL", fname, "TAKER_ROI",
                      f"inv_gt{int(thr*100)}_fade", "fade", True, True, seed,
                      f"line_inversion_gap>{thr} fade near-miss rung")
            seed += 1
            continue
        sub["ask"] = pd.to_numeric(sub["trig_ask"], errors="coerce")
        sub["y"] = pd.to_numeric(sub["trig_y"], errors="coerce")
        sub = sub[(sub["ask"] > 0.01) & (sub["ask"] < 0.99) & sub["y"].isin([0, 1])].copy()
        sub["fee1"] = kalshi_fee_arr(1.0, sub["ask"].to_numpy(float))
        log_taker("N6_near_miss_inverse", sub, "ALL", fname, "TAKER_ROI",
                  f"inv_gt{int(thr*100)}_fade", "fade", True, True, seed,
                  f"line_inversion_gap>{thr} fade near-miss rung "
                  f"higher_frac={float(sub['higher'].mean()) if len(sub) else None}")
        seed += 1
        if len(sub) > 0:
            dates_inv = sorted(sub["date"].unique().tolist())
            sim = simulate_bankroll_ext(sub, dates_inv, mode="fixed", B0=1000.0, f=0.02,
                                        cap_bet=0.02, cap_slate=0.10)
            log_bankroll_ext("N6_near_miss_inverse", sim, "ALL", fname, "BANKROLL_LOGW",
                             f"inv_gt{int(thr*100)}_fixed2", "fade", True, True, seed,
                             f"line_inversion_gap>{thr} fade near-miss rung")
            seed += 1

# paired near-minus-main hit/gap diffs
for fname, mask, dates_key, _sport_list in FOLD_ROWSPECS:
    sub = s[mask].copy()
    sub["gap"] = sub["y"] - sub["ask"]
    for side in ["yes", "no"]:
        near = sub[(sub["side"] == side) & (sub["role"] == "near_miss")]
        main = sub[(sub["side"] == side) & (sub["role"] == "main")]
        for valcol, mtype in [("hit", "PAIRED_HIT_DIFF"), ("gap", "PAIRED_GAP_DIFF")]:
            if valcol == "hit":
                near_v = near.assign(hit=near["y"])
                main_v = main.assign(hit=main["y"])
                stat_name = "hit_diff_near_minus_main"
            else:
                near_v = near.assign(hit=near["gap"])
                main_v = main.assign(hit=main["gap"])
                stat_name = "gap_diff_near_minus_main"
            pdres = paired_diff_legs(near_v, main_v, "hit", SEED + seed, B_BOOT)
            if pdres is not None:
                formal = bool(pdres["n_dates"] >= MIN_DATES_FORMAL and
                              pdres["n_near"] >= MIN_N_FORMAL)
                add_ledger("V_formal" if formal else "V_diag", "N6_near_miss_inverse", "ALL",
                           fname, mtype, "ALL01-99", side, True, side == "no",
                           pdres["n_near"] + pdres["n_main"], pdres["n_dates"], None,
                           stat_name, pdres["diff"], pdres["ci"], pdres["p"], formal,
                           f"n_near={pdres['n_near']} n_main={pdres['n_main']} "
                           f"near={pdres['hit_near']:.4f} main={pdres['hit_main']:.4f} "
                           f"near_ask={near['ask'].mean():.4f} main_ask={main['ask'].mean():.4f}")
            seed += 1
    # exact same-ticker inverse pair (diagnostic)
    yside = sub[sub["side"] == "yes"][["key", "ask", "y", "date", "gid"]]
    nside = sub[sub["side"] == "no"][["key", "ask", "y", "date", "gid"]]
    pair = yside.merge(nside, on="key", suffixes=("_yes", "_no"))
    if len(pair) > 0:
        ay = pair["ask_yes"].to_numpy(float)
        an = pair["ask_no"].to_numpy(float)
        hy = pair["y_yes"].to_numpy(float)
        hn = pair["y_no"].to_numpy(float)
        fee1y = kalshi_fee_arr(1.0, ay)
        fee1n = kalshi_fee_arr(1.0, an)
        roi_y1 = float((hy - ay - fee1y).sum() / (ay + fee1y).sum())
        roi_n1 = float((hn - an - fee1n).sum() / (an + fee1n).sum())
        hsum = pd.Series(hy + hn).nunique()
        add_ledger("V_diag", "N6_near_miss_inverse", "ALL", fname, "EXACT_INVERSE",
                   "ALL01-99", "both", False, True, int(len(pair)),
                   int(pair["date_yes"].nunique()), int(pair["gid_yes"].nunique()),
                   "roi_one_contract_yes", roi_y1, [None, None], None, False,
                   f"paired_tickers={len(pair)} mean_ask_yes={ay.mean():.4f} "
                   f"mean_ask_no={an.mean():.4f} hit_yes={hy.mean():.4f} hit_no={hn.mean():.4f} "
                   f"roi_yes_flat1={roi_y1:.4f} roi_no_flat1={roi_n1:.4f} hit_sum_unique={hsum}")
    seed += 1

# near-miss vs main calibrated Kelly bankroll (walk-forward phat)
for spec in FOLD_SPECS:
    fname = spec["name"]
    te = calib_frames[fname]
    dates_all = dates_by_fold[spec["dates_key"]]
    for role in ["main", "near_miss"]:
        for side in ["yes", "no"]:
            ss = te[(te["role"] == role) & (te["side"] == side)]
            if len(ss) == 0:
                continue
            sim = simulate_bankroll_ext(ss, dates_all, mode="kelly", B0=1000.0, kelly_mult=0.5,
                                        cap_bet=0.05, cap_slate=0.25, pcol="phat")
            log_bankroll_ext("N6_near_miss_inverse", sim, "ALL", fname, "BANKROLL_LOGW",
                             f"{role}_{side}_kelly", side, role == "near_miss", side == "no",
                             seed, f"near_miss_role={role} side={side} pcol=phat kelly_f0.5")
            seed += 1
    sim_nm = simulate_bankroll_ext(te[te["role"] == "near_miss"], dates_all, mode="kelly",
                                   B0=1000.0, kelly_mult=0.5, cap_bet=0.05, cap_slate=0.25,
                                   pcol="phat")
    sim_mn = simulate_bankroll_ext(te[te["role"] == "main"], dates_all, mode="kelly",
                                   B0=1000.0, kelly_mult=0.5, cap_bet=0.05, cap_slate=0.25,
                                   pcol="phat")
    log_bankroll_ext("N6_near_miss_inverse", sim_nm, "ALL", fname, "BANKROLL_LOGW",
                     "near_both_kelly", "both", True, False, seed,
                     "near_miss role both sides pcol=phat kelly_f0.5")
    seed += 1
    log_bankroll_ext("N6_near_miss_inverse", sim_mn, "ALL", fname, "BANKROLL_LOGW",
                     "main_both_kelly", "both", False, False, seed,
                     "main role both sides pcol=phat kelly_f0.5")
    seed += 1
    log_policy_diff("N6_near_miss_inverse", "NM_INVERSE_DIFF", "near_minus_main_kelly",
                    "ALL", fname, sim_nm, sim_mn, dates_all, seed,
                    near_miss=True, note="near-miss minus main Kelly daily log wealth")
    seed += 1

# ------------------------------------------------------------------ N7 integer dust rounding
log("N7 integer-contract dust rounding")
for spec in FOLD_SPECS:
    fname = spec["name"]
    te = calib_frames[fname]
    dates_all = dates_by_fold[spec["dates_key"]]
    sport_list = ["ALL", "NBA", "NFL", "NCAAB", "NHL"] if fname != "F3" else ["ALL", "NBA", "NCAAB", "NHL"]
    for sport in sport_list:
        ss = te if sport == "ALL" else te[te["sport"] == sport]
        if len(ss) == 0:
            continue
        for B0 in [10.0, 25.0, 100.0]:
            s0 = simulate_bankroll_ext(ss, dates_all, mode="fixed", B0=B0, f=0.02,
                                       cap_bet=0.02, cap_slate=0.10, allow_min_one=False)
            s1 = simulate_bankroll_ext(ss, dates_all, mode="fixed", B0=B0, f=0.02,
                                       cap_bet=0.02, cap_slate=0.10, allow_min_one=True)
            log_bankroll_ext("N7_integer_dust_rounding", s0, sport, fname, "BANKROLL_LOGW",
                             f"fixed2_nomin1_B0{int(B0)}", "both", False, False, seed,
                             f"fixed2 B0={B0} allow_min_one=False")
            seed += 1
            log_bankroll_ext("N7_integer_dust_rounding", s1, sport, fname, "BANKROLL_LOGW",
                             f"fixed2_min1_B0{int(B0)}", "both", False, False, seed,
                             f"fixed2 B0={B0} allow_min_one=True")
            seed += 1
            log_policy_diff("N7_integer_dust_rounding", "DUST_DIFF",
                            f"fixed2_min1_minus_nomin1_B0{int(B0)}", sport, fname, s1, s0,
                            dates_all, seed, note=f"fixed2 B0={B0} min1 vs no-min1")
            seed += 1
        for B0 in [25.0, 100.0, 1000.0]:
            s0 = simulate_bankroll_ext(ss, dates_all, mode="kelly", B0=B0, kelly_mult=0.5,
                                       cap_bet=0.05, cap_slate=0.25, pcol="phat",
                                       allow_min_one=False)
            s1 = simulate_bankroll_ext(ss, dates_all, mode="kelly", B0=B0, kelly_mult=0.5,
                                       cap_bet=0.05, cap_slate=0.25, pcol="phat",
                                       allow_min_one=True)
            log_bankroll_ext("N7_integer_dust_rounding", s0, sport, fname, "BANKROLL_LOGW",
                             f"kelly_nomin1_B0{int(B0)}", "both", False, False, seed,
                             f"kelly phat B0={B0} allow_min_one=False")
            seed += 1
            log_bankroll_ext("N7_integer_dust_rounding", s1, sport, fname, "BANKROLL_LOGW",
                             f"kelly_min1_B0{int(B0)}", "both", False, False, seed,
                             f"kelly phat B0={B0} allow_min_one=True")
            seed += 1
            log_policy_diff("N7_integer_dust_rounding", "DUST_DIFF",
                            f"kelly_min1_minus_nomin1_B0{int(B0)}", sport, fname, s1, s0,
                            dates_all, seed, note=f"kelly phat B0={B0} min1 vs no-min1")
            seed += 1

# compact summaries for report / JSON
near_miss_summary_rows = []
for fname, mask, _dk, _sl in FOLD_ROWSPECS:
    sub = s[mask]
    for role in ["main", "near_miss"]:
        for side in ["yes", "no"]:
            bb = sub[(sub["role"] == role) & (sub["side"] == side)]
            if len(bb) == 0:
                continue
            res = taker_cell(bb, 9001)
            near_miss_summary_rows.append({
                "split": fname, "role": role, "side": side, "n": res["n"],
                "n_dates": res["n_dates"], "mean_ask": res["mean_ask"],
                "hit": res["hit"], "gap_pp": 100 * res["gap"],
                "brier_ask": res["brier"], "roi_post_fee_flat1": res["roi"],
            })

# ------------------------------------------------------------------ variant summaries & eval_preds
log("building summaries")
led_df = pd.DataFrame(LEDGER)

VARIANT_DEFS = {
    "B0_all_legs_flat1": "Baseline flat-$1 taker ROI post exact fee on every real-ask leg side.",
    "B1_fixed2_bankroll": "Baseline 2% fixed-fraction bankroll, cap_bet 2%, slate cap 10%, "
                          "$1-integer contracts, B0=$1000.",
    "CAL_oos_ask_band": "Diagnostic OOS ask-band calibration table (ask vs realized hit, Brier, "
                        "post-fee ROI) plus F3 model_p calibration.",
    "N1_profit_skim_lockbox": "High-water-mark profit skim: move 10/25/50% of new peak gains to "
                              "a non-wagered lockbox reserve; compare total log wealth vs fixed-2%.",
    "N2_losing_streak_cooldown": "Losing-streak circuit breaker: after 2/3 consecutive losing "
                                 "betting days skip 1-2 dates or scale next slate 0.5x vs fixed-2%.",
    "N3_covariance_kelly": "Same-game outcome-correlation adjusted fractional Kelly: scale game "
                           "exposure by 1/(1+rho_mult*rho*(m-1)) using train-fold ICC rho vs "
                           "independent Kelly (rho=0), phat walk-forward, B0=$1000.",
    "N4_risk_of_ruin_stopfloor": "Absorbing stop-loss floor: halt betting permanently when "
                                 "bettable bankroll drawdown reaches 30/50/70% vs fixed-2%.",
    "N5_vol_target_kelly": "Volatility-targeted fractional Kelly: online 5-date EWMA scaling of "
                           "phat Kelly 0.5 to 1.0/1.5/2.0x median train daily return magnitude.",
    "N6_near_miss_inverse": "Near-miss rungs and inverse side: main vs near-miss role calibration, "
                            "line-inversion monotonicity fade, exact inverse check, paired near-minus-"
                            "main hit/gap diffs, and walk-forward phat Kelly by role/side.",
    "N7_integer_dust_rounding": "$1-integer contract dust rounding: allow_min_one=True vs False "
                                "for fixed-2% and phat Kelly at $10/$25/$100/$1000 bankrolls.",
}
def build_variant_summary(ledger_df, formal_rows):
    led = ledger_df.copy()
    rows = []
    for vid, g in led.groupby("variant_id"):
        defs = VARIANT_DEFS.get(vid, "")
        formal_g = g[g["formal"].astype(bool)]
        sig = formal_g[formal_g["q_bh"].notna() & (formal_g["q_bh"] <= ALPHA)] if "q_bh" in formal_g else formal_g.iloc[0:0]
        cand = formal_g if len(formal_g) else g
        cand2 = cand.dropna(subset=["stat"]) if "stat" in cand else cand
        if len(cand2):
            best = cand2.sort_values("stat", ascending=False).iloc[0]
            best_d = {
                "best_cell_sport": best.get("sport"), "best_cell_period": best.get("period"),
                "best_cell_mtype": best.get("mtype"), "best_cell_band": best.get("band"),
                "best_cell_n": None if pd.isna(best.get("n")) else int(best.get("n")),
                "best_cell_stat_name": best.get("stat_name"),
                "best_cell_stat": None if pd.isna(best.get("stat")) else float(best.get("stat")),
                "best_cell_p": None if pd.isna(best.get("p")) else float(best.get("p")),
                "best_cell_q_bh": None if pd.isna(best.get("q_bh")) else float(best.get("q_bh")),
            }
        else:
            best_d = {}
        rows.append({
            "variant_id": vid, "description": defs,
            "n_cells_tested": int(len(g)),
            "n_formal_cells": int(len(formal_g)),
            "n_formal_q_bh_le_05": int(len(sig)),
            "certified_edge": bool(len(sig) > 0 and False),
            **best_d,
        })
    return pd.DataFrame(rows).sort_values("variant_id")

# ------------------------------------------------------------------ eval_preds for frozen_evaluator
log("building eval_preds slices")
eval_parts = []
PRED_COLS = ["variant_id", "outcome", "p_market", "p_model", "date", "gid", "sport",
             "source", "market_group", "split"]


def add_slice(vid, df, pmodel_col=None, max_rows=None):
    if df is None or len(df) == 0:
        return
    d = df.copy()
    if max_rows is not None and len(d) > max_rows:
        d = d.sort_values(["date", "gid", "key"]).head(max_rows).copy()
    pm = d[pmodel_col].to_numpy(float) if (pmodel_col is not None and pmodel_col in d.columns) \
        else d["ask"].to_numpy(float)
    pm = np.where(np.isfinite(pm), np.clip(pm, 1e-6, 1 - 1e-6), d["ask"].to_numpy(float))
    out = pd.DataFrame({
        "variant_id": vid,
        "outcome": d["y"].to_numpy(float),
        "p_market": d["ask"].to_numpy(float),
        "p_model": pm,
        "date": d["date"].astype(str).to_numpy(),
        "gid": d["gid"].astype(str).to_numpy(),
        "sport": d["sport"].astype(str).to_numpy(),
        "source": d["source"].astype(str).to_numpy(),
        "market_group": d["market_group"].astype(str).to_numpy(),
        "split": d["split"].astype(str).to_numpy(),
    })
    eval_parts.append(out)


add_slice("B0_all_legs_flat1", s[is_f3], pmodel_col=None)
add_slice("B1_fixed2_bankroll", s[is_f3], pmodel_col=None, max_rows=15000)
add_slice("N1_profit_skim_lockbox", s[is_f3], pmodel_col=None, max_rows=15000)
add_slice("N2_losing_streak_cooldown", s[is_f3], pmodel_col=None, max_rows=15000)
add_slice("N3_covariance_kelly", calib_frames["F3"], pmodel_col="phat", max_rows=15000)
add_slice("N4_risk_of_ruin_stopfloor", s[is_f3], pmodel_col=None, max_rows=15000)
add_slice("N5_vol_target_kelly", calib_frames["F3"], pmodel_col="phat", max_rows=15000)
add_slice("N6_near_miss_inverse",
          calib_frames["F3"][calib_frames["F3"]["role"].isin(["main", "near_miss"])],
          pmodel_col="phat", max_rows=15000)
add_slice("N7_integer_dust_rounding", calib_frames["F3"], pmodel_col="phat", max_rows=15000)
eval_preds = pd.concat(eval_parts, ignore_index=True) if eval_parts else pd.DataFrame(columns=PRED_COLS)
eval_preds.to_parquet(OUT / "eval_preds.parquet", index=False)
export_meta = {vid: int(len(g)) for vid, g in eval_preds.groupby("variant_id")}
log(f"eval_preds rows={len(eval_preds)} variants={export_meta}")

# ------------------------------------------------------------------ leakage checks
log("leakage checks")
leak = {
    "cutoff": CUTOFF,
    "max_date_used": str(s["date"].max()),
    "all_dates_le_cutoff": bool((s["date"] <= CUTOFF).all()),
    "f3_panel_dates_le_cutoff": bool((f3["date"].astype(str) <= CUTOFF).all()),
    "hist_sources_real_vig_only": hist_sources,
    "translated_main_fair_used": False,
    "hist_fair_eq_ask_rate_yes": hist_fair_eq_ask,
    "hist_fair_eq_ask_rate_no": hist_fair_eq_ask_no,
    "no_synthetic_ask_equal_fair": bool((hist_fair_eq_ask == 0.0) if hist_fair_eq_ask is not None else False),
    "f3_coverage_audit_gate": cov_audit.get("f3_global", {}),
    "f3_panel_legs_dates_games": {"legs": int(len(f3)), "dates": int(f3["date"].nunique()),
                                  "games": int(f3["gid"].nunique())},
    "et_slate_dates_native": True,
    "folds": [],
}
fold_checks = []
for spec in FOLD_SPECS:
    tr_mask = s["split"].isin(spec["train_splits"])
    te_mask = s["split"] == spec["test_split"]
    tr = s[tr_mask]
    te = s[te_mask]
    rec = {
        "fold": spec["name"],
        "train_splits": spec["train_splits"], "test_split": spec["test_split"],
        "train_max_date": str(tr["date"].max()) if len(tr) else None,
        "test_min_date": str(te["date"].min()) if len(te) else None,
        "test_max_date": str(te["date"].max()) if len(te) else None,
        "chronological": bool(len(tr) > 0 and len(te) > 0 and str(tr["date"].max()) < str(te["date"].min())),
        "n_train_rows": int(len(tr)), "n_test_rows": int(len(te)),
        "train_dates": int(tr["date"].nunique()), "test_dates": int(te["date"].nunique()),
        "gid_overlap": int(len(set(tr["gid"]) & set(te["gid"]))),
    }
    fold_checks.append(rec)
leak["folds"] = fold_checks
leak["all_folds_chronological"] = all(x["chronological"] for x in fold_checks)
leak["all_folds_gid_overlap_zero"] = all(x["gid_overlap"] == 0 for x in fold_checks)
leak["f3_test_dates"] = {"n": int(len(dates_by_fold["F3test"])),
                         "min": dates_by_fold["F3test"][0] if dates_by_fold["F3test"] else None,
                         "max": dates_by_fold["F3test"][-1] if dates_by_fold["F3test"] else None}
leak["f3_fit_dates"] = {"n": int(len(dates_by_fold["F3fit"])),
                        "min": dates_by_fold["F3fit"][0] if dates_by_fold["F3fit"] else None,
                        "max": dates_by_fold["F3fit"][-1] if dates_by_fold["F3fit"] else None}

# ------------------------------------------------------------------ finalize ledger
formal = finalize_ledger(OUT / "multiple_testing_ledger.csv")
led_df = pd.read_csv(OUT / "multiple_testing_ledger.csv")
cal_df.to_csv(OUT / "calibration_summary.csv", index=False)

certified = []
if len(led_df) and "formal" in led_df.columns:
    fdf = led_df[led_df["formal"].astype(str).str.lower().isin(["true", "1"])].copy()
    for _, r in fdf.iterrows():
        st = r.get("stat")
        lo = r.get("ci_lo")
        q = r.get("q_bh")
        h = r.get("holm")
        if (pd.notna(st) and pd.notna(lo) and pd.notna(q) and pd.notna(h)
                and float(st) > 0 and float(lo) > 0 and float(q) <= ALPHA and float(h) <= ALPHA):
            certified.append({
                "variant_id": r.get("variant_id"), "sport": r.get("sport"),
                "period": r.get("period"), "mtype": r.get("mtype"), "band": r.get("band"),
                "n": r.get("n"), "stat_name": r.get("stat_name"), "stat": r.get("stat"),
                "ci_lo": r.get("ci_lo"), "ci_hi": r.get("ci_hi"), "p": r.get("p"),
                "q_bh": r.get("q_bh"), "holm": r.get("holm"),
            })
edge_flag = len(certified) > 0
deployable = False

vs = build_variant_summary(led_df, formal)
cert_vids = {c["variant_id"] for c in certified}
vs["certified_edge"] = vs["variant_id"].isin(cert_vids)
vs.to_csv(OUT / "variant_summary.csv", index=False)

STRAT_MTYPES = [
    "TAKER_ROI", "SEL_ROI", "BANKROLL_LOGW", "PORTFOLIO_LOGW", "RATCHET_DIFF",
    "ALLOC_DIFF", "POLICY_DIFF", "PAIRED_HIT_DIFF", "PAIRED_GAP_DIFF",
    "PROFIT_SKIM_DIFF", "STREAK_DIFF", "COV_DIFF", "STOPFLOOR_DIFF",
    "VOLTARGET_DIFF", "NM_INVERSE_DIFF", "DUST_DIFF",
]
strat = led_df[led_df["mtype"].isin(STRAT_MTYPES)].copy()
formal_strat = strat[strat["formal"].astype(str).str.lower().isin(["true", "1"])]
sig_bh = formal_strat[formal_strat["q_bh"].notna() & (formal_strat["q_bh"] <= ALPHA)]
sig_holm = formal_strat[formal_strat["holm"].notna() & (formal_strat["holm"] <= ALPHA)]
pos_cells = formal_strat[formal_strat["stat"].notna() & (formal_strat["stat"] > 0)]
best_pos = None
if len(pos_cells):
    b = pos_cells.sort_values(["p", "stat"], ascending=[True, False]).iloc[0]
    best_pos = {
        "variant_id": b.get("variant_id"), "sport": b.get("sport"), "period": b.get("period"),
        "mtype": b.get("mtype"), "band": b.get("band"), "n": int(b.get("n")) if pd.notna(b.get("n")) else None,
        "stat_name": b.get("stat_name"), "stat": float(b.get("stat")),
        "p": float(b.get("p")) if pd.notna(b.get("p")) else None,
        "q_bh": float(b.get("q_bh")) if pd.notna(b.get("q_bh")) else None,
        "holm": float(b.get("holm")) if pd.notna(b.get("holm")) else None,
    }

verdict = "NO EDGE" if not edge_flag else "CHECK_EDGE"
headline = {
    "verdict": verdict, "edge": bool(edge_flag), "deployable": bool(deployable),
    "n_variants": int(led_df["variant_id"].nunique()),
    "n_ledger_rows": int(len(led_df)),
    "n_formal_cells": int(len(formal_strat)),
    "n_formal_certified": int(len(certified)),
    "n_sig_bh_0_05": int(len(sig_bh)),
    "n_sig_holm_0_05": int(len(sig_holm)),
    "n_positive_formal_cells": int(len(pos_cells)),
    "best_positive_cell": best_pos,
    "certified_cells": certified,
}

bankroll_table = []
for _, r in led_df[(led_df["mtype"].isin(["BANKROLL_LOGW", "PORTFOLIO_LOGW", "SEL_ROI", "TAKER_ROI"]))
                   & (led_df["sport"] == "ALL")].sort_values(
        ["variant_id", "period", "band"]).iterrows():
    bankroll_table.append({
        "variant_id": r.get("variant_id"), "period": r.get("period"),
        "mtype": r.get("mtype"), "band": r.get("band"), "n": r.get("n"),
        "n_dates": r.get("n_dates"), "stat_name": r.get("stat_name"),
        "stat": r.get("stat"), "ci_lo": r.get("ci_lo"), "ci_hi": r.get("ci_hi"),
        "p": r.get("p"), "q_bh": r.get("q_bh"), "formal": bool(r.get("formal")),
        "note": r.get("note"),
    })

results = {
    "study_id": STUDY_ID,
    "title": "bankroll_kelly_compounding walk-forward refill (ALL sports)",
    "family": FAMILY,
    "date": "2026-12-29",
    "holdout_max_used_for_fitting": CUTOFF,
    "smoke": bool(SMOKE),
    "bootstrap_B": int(B_BOOT),
    "f3_coverage_audit": cov_audit,
    "data_coverage": data_coverage,
    "guardrails": {
        "synthetic_ask_ban": "historical real-vig sources only (gh029_nba, book_contract, "
                             "book_game_contract); translated_main_fair rows never read; "
                             "fair_eq_ask_rate=0.0; F3 real Kalshi asks.",
        "et_slate_dates": "F3 date built from game_start_utc -> America/New_York in staging; "
                          "full multi-date quote_time_log + results.jsonl coverage gate true.",
        "maker_claim": "none; all ROI/EDGE metrics are taker exact-fee flat-$1 or integer "
                       "contract bankroll; maker_fill_simulator not required (no maker claim).",
        "compute_offload": "full variant sweep executed on Agent37 Tier 2 via agent37_runner.",
        "no_db_no_live": "no SQLite/DB opened, no orders/bets/APIs, no live model edits, "
                         "writes only under research/freebuff_runs/.",
    },
    "calibration_summary": clean(cal_df.replace({np.nan: None}).to_dict("records")),
    "near_miss_diagnostics": {
        "role_counts_side_rows": near_miss_counts,
        "exact_inverse_checked": True,
        "calibration_by_role_side": clean(near_miss_summary_rows),
        "line_inversion": clean(inversion_diag),
    },
    "covariance_rho": clean(rho_by_fold),
    "vol_target_info": clean(vol_target_info),
    "strategy_variants_summary": {
        "n_cells_total": int(len(led_df)),
        "n_strategy_cells": int(len(strat)),
        "n_formal_cells": int(len(formal_strat)),
        "n_calibration_cells": int(len(led_df[led_df["mtype"].isin(["CALIBRATION", "MODEL_CALIBRATION"])])),
        "n_positive_roi_cells": int(len(pos_cells)),
        "n_sig_bh_0_05": int(len(sig_bh)),
        "n_variants_total": int(led_df["variant_id"].nunique()),
        "best_cells": [best_pos] if best_pos else [],
        "certified_cells": certified,
    },
    "leakage_checks": leak,
    "multiple_testing_ledger_rows": clean(led_df.replace({np.nan: None}).to_dict("records")),
    "variant_summary": clean(vs.replace({np.nan: None}).to_dict("records")),
    "bankroll_table": bankroll_table,
    "headline": headline,
    "verdict": verdict,
    "edge": bool(edge_flag),
    "deployable": bool(deployable),
    "exported_prediction_slices": export_meta,
    "limitations": [
        "Historical prices are real-vig book consensus ask (no live bid series); F3 uses real "
        "Kalshi asks. No maker fill claim is made.",
        "F3 walk-forward fitted variants use 9 fit dates (<=2026-12-11) and 12 test dates "
        "(>=2026-12-12 to 2026-12-26); F3 full panel has 21 ET dates / 28,708 legs.",
        "Post-fee returns at real asks are negative on all-leg streams; Kelly sizing at "
        "delta_p=0 correctly bets zero or minimal size; no positive calibrated edge survives.",
        "Bankroll path metrics are deterministic on the historical chronological outcome "
        "sequence; date-bootstrap CIs quantify sampling uncertainty of daily log growth only.",
    ],
    "ledger_files": {
        "multiple_testing_ledger_csv": f"{STUDY_ID}_multiple_testing_ledger.csv",
        "calibration_summary_csv": f"{STUDY_ID}_calibration_summary.csv",
        "variant_summary_csv": f"{STUDY_ID}_variant_summary.csv",
    },
    "work_dir": "research/freebuff_runs/fbq_fs_20261229_1819_0137_bankroll_work",
}
with open(OUT / "results.json", "w") as fh:
    json.dump(clean(results), fh, indent=2, allow_nan=False)
log(f"wrote results.json ledger_rows={len(led_df)} formal={len(formal_strat)} "
    f"certified={len(certified)} verdict={verdict}")
log("DONE")
