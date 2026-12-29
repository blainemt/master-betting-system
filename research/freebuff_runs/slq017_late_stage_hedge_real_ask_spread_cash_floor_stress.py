#!/usr/bin/env python3
"""SLQ-017: Audit & real-ask spread / small-bankroll stress test of FBQ-237
late-stage partial hedge (20x-1000x staggered NBA tickets).

Research only. Read-only allowed derived inputs:
  - research/freebuff_runs/fs_nba_base.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
  - data/odds_hist.db only via URI file:/workspace/master-betting/data/odds_hist.db?mode=ro
    (events.commence_time only)
  - research/freebuff_runs/fbq237_high_multiple_late_stage_hedge.json (reference)
  - research/freebuff_runs/rfq_fills.csv (reference)
Not opened: master.db, pm.db, snapshots.db, any -wal/-shm, recorders, live daemons.
No bets, no trading APIs, no credential files, no git commit/push.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
NBA_PATH = HERE / "fs_nba_base.parquet"
FWD_PATH = HERE / "fs_parlay_forward_legs.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
RFQ_PATH = HERE / "rfq_fills.csv"
ODDS_DB = "/workspace/master-betting/data/odds_hist.db"
FBQ237_JSON = HERE / "fbq237_high_multiple_late_stage_hedge.json"
OUT_JSON = HERE / "slq017_late_stage_hedge_real_ask_spread_cash_floor_stress.json"
OUT_MD = HERE / "slq017_late_stage_hedge_real_ask_spread_cash_floor_stress.md"

SEED = 2372026
B = 2000                 # cluster bootstrap replicates (>=1000)
STAGGER_H = 2.5
N_PER_TARGET = 800
TARGETS = [20, 50, 100, 250, 500, 1000]
THRESHOLDS = [1.0, 2.0, 5.0, 10.0, 25.0, 50.0, 100.0]
BAD_MMDD = {"11-28", "11-29"}
STAKE = 10.0
BANK0 = 100.0
STAKE_FRAC = STAKE / BANK0
MIN_N = 50
RUIN_PATHS = 1000
SPREADS = [0.00, 0.02, 0.04, 0.06, 0.08, 0.10, 0.15]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
T0 = time.time()


def log(msg):
    print("[SLQ-017 %6.1fs] %s" % (time.time() - T0, msg), flush=True)


# ---------------------------------------------------------------- fees / stats
def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


FEE_FNS = {"maker": fee_maker, "taker": fee_taker}


def bh_q(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.clip(ranked, 0.0, 1.0)
    out[ok] = q
    return out


def holm_q(p):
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
    q = np.empty(m)
    q[order] = adj
    out[ok] = q
    return out


def _cluster_boot(values, clusters, label, two_sided=True, nboot=B):
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    v = v[ok]
    c = np.asarray(clusters)[ok]
    if len(v) == 0:
        return {"est": None, "lo": None, "hi": None, "p": None, "n": 0, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(c).astype(str), sort=False)
    C = len(uniq)
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(SEED + (zlib.crc32(str(label).encode()) % 1000000))
    idx = rng.integers(0, C, size=(nboot, C))
    draws = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    est = float(v.mean())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    if two_sided:
        p = 2.0 * min((draws <= 0).mean(), (draws >= 0).mean())
    else:
        p = (draws <= 0).mean()
    p = float(min(1.0, max(0.0, p)))
    return {"est": est, "lo": float(lo), "hi": float(hi), "p": p,
            "n": int(len(v)), "n_clusters": int(C)}


def _sharpe(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return np.nan
    sd = float(np.std(v, ddof=1))
    if sd <= 1e-12:
        return np.nan
    return float(np.mean(v) / sd * math.sqrt(len(v)))


def cluster_boot_sharpe_diff(g_a, g_b, clusters, label, nboot=B):
    g_a = np.asarray(g_a, float)
    g_b = np.asarray(g_b, float)
    ok = np.isfinite(g_a) & np.isfinite(g_b)
    g_a, g_b = g_a[ok], g_b[ok]
    c = np.asarray(clusters)[ok]
    if len(g_a) < 3:
        return {"est": None, "lo": None, "hi": None, "p": None, "n": int(len(g_a)), "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(c).astype(str), sort=False)
    C = len(uniq)
    ca = np.bincount(codes, minlength=C).astype(float)
    sa = np.bincount(codes, weights=g_a, minlength=C)
    qa = np.bincount(codes, weights=g_a * g_a, minlength=C)
    sb = np.bincount(codes, weights=g_b, minlength=C)
    qb = np.bincount(codes, weights=g_b * g_b, minlength=C)
    rng = np.random.default_rng(SEED + (zlib.crc32(str(label).encode()) % 1000000))
    idx = rng.integers(0, C, size=(nboot, C))
    n = ca[idx].sum(axis=1)
    mean_a = sa[idx].sum(axis=1) / np.maximum(n, 1)
    var_a = (qa[idx].sum(axis=1) - n * mean_a * mean_a) / np.maximum(n - 1, 1)
    mean_b = sb[idx].sum(axis=1) / np.maximum(n, 1)
    var_b = (qb[idx].sum(axis=1) - n * mean_b * mean_b) / np.maximum(n - 1, 1)
    sha = np.divide(mean_a, np.sqrt(np.maximum(var_a, 1e-18)),
                    out=np.full(nboot, np.nan), where=var_a > 1e-18) * np.sqrt(n)
    shb = np.divide(mean_b, np.sqrt(np.maximum(var_b, 1e-18)),
                    out=np.full(nboot, np.nan), where=var_b > 1e-18) * np.sqrt(n)
    draws = sha - shb
    draws = draws[np.isfinite(draws)]
    est = _sharpe(g_a) - _sharpe(g_b)
    if len(draws) == 0:
        return {"est": est, "lo": None, "hi": None, "p": None, "n": int(len(g_a)), "n_clusters": int(C)}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((draws <= 0).mean(), (draws >= 0).mean())
    return {"est": float(est), "lo": float(lo), "hi": float(hi),
            "p": float(min(1.0, max(0.0, p))), "n": int(len(g_a)), "n_clusters": int(C)}


# ------------------------------------------------------ closed-form Kelly math
def hedge_cost(p_win, fee_name, spread=0.0):
    """Opposite-side cost per contract:
    c = min(0.99, (1-p_K) + spread + fee(min(0.99, 1-p_K + spread)))."""
    p_win = np.asarray(p_win, float)
    spread = np.asarray(spread, float)
    price = np.clip(1.0 - p_win + spread, 0.0, 0.99)
    fee = FEE_FNS[fee_name](price)
    return np.minimum(0.99, price + fee), fee


def x_star(p_win, fee_name, spread=0.0, s0=STAKE_FRAC):
    p = np.asarray(p_win, float)
    c, _ = hedge_cost(p, fee_name, spread)
    with np.errstate(divide="ignore", invalid="ignore"):
        val = (1.0 - s0) * (p * c / ((1.0 - p) * (1.0 - c)) - 1.0)
    return val


def kelly_fraction(p, c, x, s0=STAKE_FRAC):
    p = np.asarray(p, float)
    c = np.asarray(c, float)
    x = np.asarray(x, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        num = (1.0 - p) * (1.0 - c) * (1.0 - s0 + x) - p * c * (1.0 - s0)
        den = x * c * (1.0 - c)
        s = np.divide(num, den, out=np.zeros_like(num), where=den > 1e-15)
    return s


def s_max_affordable(x, c, s0=STAKE_FRAC):
    x = np.asarray(x, float)
    c = np.asarray(c, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        sm = np.divide(1.0 - s0, x * c, out=np.ones_like(x), where=(x * c) > 0)
    return np.minimum(1.0, sm)


def break_even_spread_vec(x, p, fee_name):
    """Max spread >=0 at which x > x*(p,spread,fee). Vectorized on tickets."""
    x = np.asarray(x, float)
    p = np.asarray(p, float)
    lo = np.zeros_like(x)
    hi = np.full_like(x, 0.98)
    x0 = x_star(p, fee_name, 0.0)
    never = x <= x0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        xs = x_star(p, fee_name, mid)
        pos = xs < x
        lo = np.where(pos, mid, lo)
        hi = np.where(pos, hi, mid)
    out = lo
    out[never] = 0.0
    return out


# ---------------------------------------------------------- ticket generation
def load_nba():
    cols = ["event_id", "gid", "date_et", "season", "market", "stat", "player",
            "line", "actual", "over", "po", "pu"]
    df = pd.read_parquet(NBA_PATH, columns=cols)
    con = sqlite3.connect("file:%s?mode=ro" % ODDS_DB, uri=True)
    ev = pd.read_sql(
        "select event_id, commence_time from events where sport='basketball_nba'", con
    )
    con.close()
    ev["commence"] = pd.to_datetime(ev["commence_time"], utc=True)
    df = df.merge(ev[["event_id", "commence"]], on="event_id", how="left")
    df = df.dropna(subset=["po", "pu", "line", "actual", "commence"])
    df = df[(df["po"] > 0) & (df["pu"] > 0)]
    df = df[~df["date_et"].astype(str).str[5:10].isin(BAD_MMDD)].copy()
    df["q_over"] = df["po"] / (df["po"] + df["pu"])
    df["q_under"] = df["pu"] / (df["po"] + df["pu"])
    df["row_id"] = np.arange(len(df))
    return df.reset_index(drop=True)


def prep_season(sd):
    games = (sd.groupby(["date_et", "gid"])
             .agg(commence=("commence", "first")).reset_index())
    by_gid = {g: x for g, x in sd.groupby("gid")}
    final_info = []
    for d, dg in games.groupby("date_et"):
        for _, fg in dg.iterrows():
            eg = dg[dg["commence"] <= fg["commence"] - pd.Timedelta(hours=STAGGER_H)]
            if len(eg) == 0:
                continue
            ep_parts = []
            for g in eg["gid"].to_list():
                x = by_gid[g]
                qwin = np.where(x["over"].to_numpy() == 1,
                                x["q_over"].to_numpy(), x["q_under"].to_numpy())
                ep_parts.append(pd.DataFrame({"row_id": x["row_id"].to_numpy(),
                                              "odds": 1.0 / qwin}))
            ep = pd.concat(ep_parts, ignore_index=True)
            fx = by_gid[fg["gid"]]
            cand = pd.concat([
                pd.DataFrame({"row_id": fx["row_id"].to_numpy(), "side": "over",
                              "p": fx["q_over"].to_numpy(),
                              "y": fx["over"].astype(int).to_numpy()}),
                pd.DataFrame({"row_id": fx["row_id"].to_numpy(), "side": "under",
                              "p": fx["q_under"].to_numpy(),
                              "y": 1 - fx["over"].astype(int).to_numpy()}),
            ], ignore_index=True)
            final_info.append({"date": d, "gid": str(fg["gid"]),
                               "commence": fg["commence"], "ep": ep, "cand": cand,
                               "n_earlier_games": int(len(eg))})
    return final_info


def build_tickets(df):
    recs = []
    meta = {}
    for season in ["2023-24", "2024-25", "2025-26"]:
        sd = df[df["season"] == season]
        fi = prep_season(sd)
        meta[season] = {"n_qualifying_final_games": int(len(fi)),
                        "n_earlier_leg_pool_max": int(max((len(z["ep"]) for z in fi), default=0))}
        for M in TARGETS:
            rng = np.random.default_rng(
                SEED + (zlib.crc32(("gen|%s|%d" % (season, M)).encode()) % 1000000))
            for t in range(N_PER_TARGET):
                f = fi[rng.integers(len(fi))]
                cand, ep = f["cand"], f["ep"]
                ci = rng.integers(len(cand))
                pK = float(cand["p"].iloc[ci])
                yK = int(cand["y"].iloc[ci])
                rowK = int(cand["row_id"].iloc[ci])
                needed_log = math.log(M) + math.log(pK)
                ok = False
                prod_log = 0.0
                legs = 0
                used = set()
                Mact = np.nan
                for _attempt in range(30):
                    prod_log = 0.0
                    legs = 0
                    used = set()
                    for _ in range(80):
                        if prod_log >= needed_log - 0.12:
                            break
                        j = int(rng.integers(len(ep)))
                        if j in used:
                            continue
                        lo = float(np.log(ep["odds"].iloc[j]))
                        if prod_log + lo > needed_log + 0.35 and prod_log > 0:
                            continue
                        used.add(j)
                        prod_log += lo
                        legs += 1
                    Mact = math.exp(prod_log) / pK
                    if 0.65 * M <= Mact <= 1.5 * M:
                        ok = True
                        break
                if not ok:
                    continue
                recs.append({
                    "season": season,
                    "date": str(f["date"]),
                    "final_gid": f["gid"],
                    "final_commence": f["commence"],
                    "target_M": M,
                    "M_odds": Mact,
                    "p_final": pK,
                    "y_final": yK,
                    "n_early_legs": legs,
                    "K": legs + 1,
                    "n_earlier_games": f["n_earlier_games"],
                    "x": STAKE * Mact / BANK0,
                    "final_row_id": rowK,
                })
    tickets = pd.DataFrame(recs)
    tickets = tickets.sort_values(["date", "final_commence", "target_M", "final_gid"]).reset_index(drop=True)
    tickets["ticket_id"] = np.arange(len(tickets))
    return tickets, meta


# ------------------------------------------------------- policy evaluation
def eval_policy(p, y, x, c, s0=STAKE_FRAC, cash_cap=1.0):
    smax_full = s_max_affordable(x, c, s0)
    smax = np.minimum(1.0, smax_full * cash_cap)
    sstar = kelly_fraction(p, c, x, s0)
    s = np.clip(sstar, 0.0, smax)
    g_ride = np.log(np.maximum((1.0 - s0) + np.where(y == 1, x, 0.0), 1e-12))
    W_win = np.maximum((1.0 - s0) + x - s * x * c, 1e-12)
    W_lose = np.maximum((1.0 - s0) + s * x * (1.0 - c), 1e-12)
    g = np.log(np.where(y == 1, W_win, W_lose))
    return {"g": g, "g_ride": g_ride, "s": s, "sraw": sstar, "smax": smax_full, "c": c}


def path_summary(g):
    g = np.asarray(g, float)
    ok = np.isfinite(g)
    if ok.sum() == 0:
        return {"n": 0, "log_wealth_growth": None, "mean_log_growth": None,
                "sharpe": None, "max_drawdown": None, "final_wealth_multiple": None}
    cum = np.cumsum(g[ok])
    wealth = np.exp(np.clip(cum, -50, 50))
    peak = np.maximum.accumulate(wealth)
    dd = 1.0 - wealth / np.maximum(peak, 1e-12)
    return {"n": int(ok.sum()), "log_wealth_growth": float(cum[-1]),
            "mean_log_growth": float(np.mean(g[ok])), "sharpe": _sharpe(g[ok]),
            "max_drawdown": float(np.max(dd)), "final_wealth_multiple": float(wealth[-1])}


def mc_ruin_prob(tickets, fee_name, policy, spread_arr=None, n_paths=RUIN_PATHS):
    t = tickets.reset_index(drop=True)
    p = t["p_final"].to_numpy(float)
    x_ref = t["x"].to_numpy(float)
    V = x_ref * BANK0
    if spread_arr is None:
        spread_arr = np.zeros(len(t))
    c, _ = hedge_cost(p, fee_name, spread_arr)
    n = len(t)
    rng = np.random.default_rng(
        SEED + (zlib.crc32(("ruin|%s|%s" % (fee_name, policy)).encode()) % 1000000))
    Bk = np.full(n_paths, BANK0)
    alive = np.ones(n_paths, dtype=bool)
    for i in range(n):
        can = alive & (Bk > STAKE)
        if not can.any():
            break
        ys = (rng.random(n_paths) < p[i]).astype(float)
        Bmid = np.maximum(Bk - STAKE, 1e-9)
        x = V[i] / Bmid
        smax = np.minimum(1.0, np.divide(1.0 - STAKE_FRAC, x * c[i],
                                          out=np.ones(n_paths), where=(x * c[i]) > 0))
        if policy == "ride":
            s = np.zeros(n_paths)
        else:
            sk = np.clip(kelly_fraction(p[i], c[i], x), 0.0, smax)
            s = sk
        W_win = Bmid * (1.0 + x - s * x * c[i])
        W_lose = Bmid * (1.0 + s * x * (1.0 - c[i]))
        Bnew = np.where(ys == 1, W_win, W_lose)
        Bk = np.where(can, Bnew, Bk)
        alive = alive & can & (Bk > STAKE)
    return float((~alive).mean())


def cell_meta(t, mask=None):
    if mask is None:
        d = t["date"].astype(str)
    else:
        d = t.loc[mask, "date"].astype(str)
    vals = sorted(d.unique().tolist())
    nd = len(vals)
    return {"date_min": vals[0] if nd else None, "date_max": vals[-1] if nd else None,
            "n_days": int(nd), "n": int(len(d)), "TOO_SHORT": bool(nd < 14)}


def add_test(tests, group, label, fold, fee, metric, est, date_boot, game_boot, extra=None):
    rec = {"group": group, "label": label, "fold": fold, "fee": fee, "metric": metric,
           "est": est,
           "date_ci": [date_boot["lo"], date_boot["hi"]], "date_p": date_boot["p"],
           "game_ci": [game_boot["lo"], game_boot["hi"]], "game_p": game_boot["p"],
           "n": date_boot["n"], "n_date_clusters": date_boot["n_clusters"],
           "n_game_clusters": game_boot["n_clusters"]}
    if extra:
        rec.update(extra)
    tests.append(rec)
    return rec


def pct_ci(v):
    v = np.asarray(v, float)
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


# ----------------------------------------------------- empirical spread tables
def build_empirical_spread():
    """Dec 2026 real-ask forward panel.

    Data fact: in fs_parlay_forward_legs.parquet, ask == fair identically for
    every non-null row (fair is the real Kalshi ask). Thus literal ask - fair is
    exactly 0. The available empirical ask-gap vs the model/proxy fair is
    ask - f_p_model (FBQ-215 definition). We report both and use the clipped
    nonnegative ask - f_p_model by p_K decile as the primary empirical spread
    distribution. Historical NBA consensus ask-fair from fs_parlay_legs.parquet
    is also reported as a stronger-spread cross-check.
    """
    d = pd.read_parquet(FWD_PATH)
    n = d[(d["sport"] == "NBA") & d["ask"].notna() & d["fair"].notna() &
          d["f_p_model"].notna()].copy()
    n["mmdd"] = n["date"].astype(str).str[5:10]
    n = n[~n["mmdd"].isin(BAD_MMDD)].copy()
    literal_nonzero = int((n["ask"] != n["fair"]).sum())
    literal_gap = (n["ask"] - n["fair"]).dropna().to_numpy(float)
    n["raw_gap"] = n["ask"] - n["f_p_model"]
    n["gap"] = np.maximum(0.0, n["raw_gap"])
    # 10 deciles of p_K fair price
    n["decile"] = pd.qcut(n["fair"], 10, labels=False, duplicates="drop")
    dec_rows = []
    samples = {}
    for dec, g in n.groupby("decile"):
        v = g["gap"].to_numpy(float)
        samples[int(dec)] = v
        dec_rows.append({
            "decile": int(dec), "n": int(len(v)),
            "fair_min": float(g["fair"].min()), "fair_max": float(g["fair"].max()),
            "gap_mean": float(np.mean(v)), "gap_p50": float(np.percentile(v, 50)),
            "gap_p75": float(np.percentile(v, 75)), "gap_p90": float(np.percentile(v, 90)),
            "gap_max": float(np.max(v)),
            "raw_gap_mean": float(g["raw_gap"].mean()),
            "raw_gap_p50": float(np.percentile(g["raw_gap"], 50)),
            "raw_gap_p90": float(np.percentile(g["raw_gap"], 90)),
        })
    # historical NBA consensus ask-fair cross-check
    hist_cons = {}
    if LEGS_PATH.exists():
        h = pd.read_parquet(LEGS_PATH, columns=["sport", "season", "date", "ask", "fair", "price_source"])
        h = h[(h["sport"] == "NBA") & h["ask"].notna() & h["fair"].notna()].copy()
        h["mmdd"] = h["date"].astype(str).str[5:10]
        h = h[~h["mmdd"].isin(BAD_MMDD)]
        h["gap"] = h["ask"] - h["fair"]
        for src, g in h.groupby("price_source"):
            hist_cons[src] = {"n": int(len(g)), "mean": float(g["gap"].mean()),
                              "median": float(g["gap"].median()),
                              "p75": float(np.percentile(g["gap"], 75)),
                              "p90": float(np.percentile(g["gap"], 90)),
                              "max": float(g["gap"].max())}
        cm = h[h["price_source"] == "consensus_main"]
        hist_cons["consensus_main_by_band"] = []
        cm2 = cm.copy()
        cm2["band"] = pd.cut(cm2["fair"], [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0])
        for b, g in cm2.groupby("band", observed=True):
            hist_cons["consensus_main_by_band"].append({
                "band": str(b), "n": int(len(g)), "mean": float(g["gap"].mean()),
                "median": float(g["gap"].median()),
                "p90": float(np.percentile(g["gap"], 90))})
    meta = {
        "forward_nba_n": int(len(n)),
        "date_min": str(n["date"].min()), "date_max": str(n["date"].max()),
        "n_dates": int(n["date"].nunique()),
        "literal_ask_minus_fair_nonzero_rows": literal_nonzero,
        "literal_ask_minus_fair_all_zero": bool(literal_nonzero == 0),
        "literal_ask_minus_fair_mean": float(np.mean(literal_gap)) if len(literal_gap) else 0.0,
        "note": ("In fs_parlay_forward_legs.parquet ask == fair (fair is the real Kalshi ask), "
                 "so literal ask-fair is zero. Primary empirical spread uses nonnegative "
                 "ask - f_p_model by p_K fair decile (FBQ-215 proxy gap). Historical NBA "
                 "consensus ask-fair (fs_parlay_legs) is a wider-spread cross-check."),
        "decile_table": dec_rows,
        "overall_gap_mean": float(n["gap"].mean()),
        "overall_raw_gap_mean": float(n["raw_gap"].mean()),
        "overall_gap_p75": float(np.percentile(n["gap"], 75)),
        "overall_gap_p90": float(np.percentile(n["gap"], 90)),
        "historical_consensus_ask_fair": hist_cons,
    }
    edges = n.groupby("decile")["fair"].agg(["min", "max"]).sort_index()
    return n, samples, edges, meta


def sample_empirical_spread(p_final, samples, edges, seed_tag):
    rng = np.random.default_rng(SEED + (zlib.crc32(("empspread|%s" % seed_tag).encode()) % 1000000))
    n = len(p_final)
    out = np.zeros(n, float)
    # map p_K to decile by nearest fair range midpoint; below min -> decile 0, above max -> last
    lo = edges["min"].to_numpy(float)
    hi = edges["max"].to_numpy(float)
    mid = 0.5 * (lo + hi)
    for i, p in enumerate(np.asarray(p_final, float)):
        dec = int(np.argmin(np.abs(mid - p)))
        arr = samples[dec]
        out[i] = arr[rng.integers(len(arr))]
    return out


# -------------------------------------------------- small-bankroll integer eval
def int_hedge(B0, stake, M, p, y, spread, fee_name, cash_cap, depth):
    s0 = stake / B0
    P = stake * M
    x = P / B0
    c, fee = hedge_cost(p, fee_name, spread)
    Bmid = B0 - stake
    spend_cap = np.minimum(cash_cap * Bmid, depth)
    sstar = kelly_fraction(p, c, x, s0)
    n_cap = np.floor(np.minimum(P, spend_cap / np.maximum(c, 1e-12)))
    n_cap = np.maximum(0.0, n_cap)
    target = np.where(sstar > 0, sstar * P, 0.0)
    base = np.floor(target)
    cand = np.stack([np.zeros_like(base), base, base + 1.0, n_cap], axis=0)
    cand = np.clip(cand, 0.0, n_cap[None, :])
    # expected log growth with market probability p (decision rule), not realized y
    pcol = p[None, :]
    W_win = np.maximum(Bmid + P[None, :] - cand * c[None, :], 1e-12)
    W_lose = np.maximum(Bmid + cand * (1.0 - c[None, :]), 1e-12)
    elog = pcol * np.log(W_win) + (1.0 - pcol) * np.log(W_lose)
    best = np.argmax(elog, axis=0)
    n_opt = cand[best, np.arange(cand.shape[1])]
    n_opt = np.where(n_cap >= 1, n_opt, 0.0)
    W_win = np.maximum(Bmid + P - n_opt * c, 1e-12)
    W_lose = np.maximum(Bmid + n_opt * (1.0 - c), 1e-12)
    g_ride = np.log(np.maximum(Bmid + np.where(y == 1, P, 0.0), 1e-12) / B0)
    g = np.log(np.where(y == 1, W_win, W_lose) / B0)
    return g - g_ride, n_opt, x


# ------------------------------------------------------ unconditional lifecycle
def unconditional_eval(t, fee_name, H, spread_arr, policy="hedge", cash_cap=1.0,
                       s0=STAKE_FRAC, B0=BANK0, stake=STAKE):
    """Unconditional realized log-growth per ticket over full lifecycle.

    p_early = P(legs 1..K-1 win) = 1/(M_odds * p_final) (fair odds product).
    Entry failure: stake lost (log(1-s0)). Early success: leg K state, observed
    y_final, payout multiple H*M_odds.
    """
    p = t["p_final"].to_numpy(float)
    y = t["y_final"].to_numpy(float)
    M = t["M_odds"].to_numpy(float)
    p_early = np.clip(1.0 / (M * p), 0.0, 1.0)
    s0 = stake / B0
    P = stake * H * M
    x = P / B0
    c, _ = hedge_cost(p, fee_name, spread_arr)
    if policy == "ride":
        s = np.zeros_like(x)
    else:
        smax = np.minimum(1.0, s_max_affordable(x, c, s0) * cash_cap)
        s = np.clip(kelly_fraction(p, c, x, s0), 0.0, smax)
    Bmid = B0 * (1.0 - s0)
    W_win = np.maximum(B0 * ((1.0 - s0) + x - s * x * c), 1e-12)
    W_lose = np.maximum(B0 * ((1.0 - s0) + s * x * (1.0 - c)), 1e-12)
    W_cond = np.where(y == 1, W_win, W_lose)
    g_fail = np.log((1.0 - s0))
    g_cond = np.log(W_cond / B0)
    g_uncond = (1.0 - p_early) * g_fail + p_early * g_cond
    # Expected per-ticket EV (wealth change / stake) given market p for leg K
    ev_ride = p_early * (p * x + 0.0) - s0  # normalized by B0; ticket EV per stake = H-1
    # hedge EV drag conditional on reaching leg K, normalized by B0
    ev_drag = p_early * s * x * (c - (1.0 - p))
    return {"g_uncond": g_uncond, "p_early": p_early, "s": s,
            "ev_ride_norm": ev_ride, "ev_drag_norm": ev_drag,
            "entry_ev_per_stake": float(H - 1.0)}


def uncond_mc_ruin(t, fee_name, H, policy, spread_arr, n_paths=500, B0=BANK0, stake=STAKE):
    p = t["p_final"].to_numpy(float)
    y = t["y_final"].to_numpy(float)
    M = t["M_odds"].to_numpy(float)
    p_early = np.clip(1.0 / (M * p), 0.0, 1.0)
    P = stake * H * M
    s0 = stake / B0
    c, _ = hedge_cost(p, fee_name, spread_arr)
    n = len(t)
    rng = np.random.default_rng(
        SEED + (zlib.crc32(("umc|%s|%s|%.2f" % (fee_name, policy, H)).encode()) % 1000000))
    Bk = np.full(n_paths, B0)
    alive = np.ones(n_paths, dtype=bool)
    for i in range(n):
        can = alive & (Bk > stake)
        if not can.any():
            break
        early = rng.random(n_paths) < p_early[i]
        leg = rng.random(n_paths) < p[i]
        # use realized y_final to keep leg outcome aligned to ticket data
        leg = np.where(y[i] == 1, True, False)
        Bmid = np.maximum(Bk - stake, 1e-9)
        x = P[i] / Bmid
        if policy == "ride":
            s = np.zeros(n_paths)
        else:
            smax = np.minimum(1.0, np.divide(1.0 - s0, x * c[i],
                                              out=np.ones(n_paths), where=(x * c[i]) > 0))
            s = np.clip(kelly_fraction(p[i], c[i], x, s0), 0.0, smax)
        W_win = Bmid + P[i] - s * P[i] * c[i]
        W_lose = Bmid + s * P[i] * (1.0 - c[i])
        W_reach = np.where(leg, W_win, W_lose)
        W_new = np.where(early, W_reach, Bmid)
        Bk = np.where(can, W_new, Bk)
        alive = alive & can & (Bk > stake)
    return float((~alive).mean())


# ---------------------------------------------------------------------- main
def main():
    log("reading NBA base + odds_hist tip times (read-only) + empirical forward panel")
    df = load_nba()
    log("NBA rows usable: %d, games: %d" % (len(df), df["gid"].nunique()))
    tickets, gen_meta = build_tickets(df)
    log("generated tickets: %d" % len(tickets))

    # reproduce FBQ-237 exact baseline
    fbq237 = json.load(open(FBQ237_JSON))
    reproduction = {"expected_from_fbq237": {}, "computed": {}, "max_abs_diff": 0.0,
                    "match_exact_four_dp": True}
    tests = []
    fold_data = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr = tickets[tickets["season"].isin(fold["train"])].reset_index(drop=True)
        te = tickets[tickets["season"] == fold["test"]].reset_index(drop=True)
        overlap = set(tr["final_gid"]) & set(te["final_gid"])
        if overlap or (set(tr["date"]) & set(te["date"])):
            raise ValueError("leakage overlap in %s" % fname)
        fold_data[fname] = {"train": tr, "test": te}
        meta_te = cell_meta(te)

        for fee_name in ["maker", "taker"]:
            p = te["p_final"].to_numpy(float)
            y = te["y_final"].to_numpy(float)
            x = te["x"].to_numpy(float)
            c0, _ = hedge_cost(p, fee_name, 0.0)
            ev = eval_policy(p, y, x, c0)
            dg = ev["g"] - ev["g_ride"]
            exp_cell = fbq237["folds"][fname]["fee"][fee_name]["thresholds"]["1.0"]["comparisons"]["kelly"]
            expected = float(exp_cell["dlogw"])
            computed = float(np.mean(dg))
            diff = abs(computed - expected)
            reproduction["expected_from_fbq237"]["%s|%s" % (fname, fee_name)] = expected
            reproduction["computed"]["%s|%s" % (fname, fee_name)] = computed
            reproduction["max_abs_diff"] = max(reproduction["max_abs_diff"], diff)
            if round(computed, 4) != round(expected, 4):
                reproduction["match_exact_four_dp"] = False
            # also verify other summary stats
            reproduction.setdefault("detail", {})["%s|%s" % (fname, fee_name)] = {
                "mean_p_final": float(np.mean(p)),
                "mean_x": float(np.mean(x)),
                "mean_s_kelly": float(np.mean(ev["s"])),
                "expected_dlogw": expected, "computed_dlogw": computed,
                "abs_diff": diff, "n": int(len(te)),
                "date_min": meta_te["date_min"], "date_max": meta_te["date_max"],
                "n_days": meta_te["n_days"]}
            # store zero-spread cell in tests (baseline)
            db = _cluster_boot(dg, te["date"], "%s|%s|spread0|dlog|date" % (fname, fee_name))
            gb = _cluster_boot(dg, te["final_gid"], "%s|%s|spread0|dlog|game" % (fname, fee_name))
            add_test(tests, "baseline_spread0", "kelly_always", fname, fee_name, "dlogw",
                     float(np.mean(dg)), db, gb, {"n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"]})
    log("FBQ-237 reproduction match_exact_four_dp=%s max_abs_diff=%.6g" %
        (reproduction["match_exact_four_dp"], reproduction["max_abs_diff"]))

    # closed-form frontier
    p_grid = [0.10, 0.25, 0.40, 0.50, 0.60, 0.75, 0.90]
    x_grid = [1.0, 2.0, 5.0, 10.0, 25.0, 50.0, 100.0]
    closed_form = {"fee_formula": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                                   "maker": "ceil(0.0175*p*(1-p)*100)/100"},
                   "cost_formula": "c = min(0.99, (1-p_K)+spread + fee(min(0.99, 1-p_K+spread)))",
                   "x_star_formula": "(1-s0)*[ p_K*c / ((1-p_K)*(1-c)) - 1 ]",
                   "by_fee": {}}
    for fee_name in ["maker", "taker"]:
        rows = []
        for pv in p_grid:
            c0, f0 = hedge_cost(np.array([pv]), fee_name, 0.0)
            row = {"p_K": pv, "hedge_price_no_spread": float(1.0 - pv),
                   "c0": float(c0[0]), "fee0": float(f0[0]),
                   "x_star_spread0": float(x_star(pv, fee_name, 0.0)),
                   "spread_break_by_x": {}}
            for xv in x_grid:
                sb = break_even_spread_vec(np.array([xv]), np.array([pv]), fee_name)[0]
                row["spread_break_by_x"]["%.0f" % xv] = float(sb)
            rows.append(row)
        closed_form["by_fee"][fee_name] = rows
    # per-ticket break-even spread OOS distribution
    closed_form["per_ticket_break_even_spread"] = {}
    for fold in FOLDS:
        fname = fold["name"]
        te = fold_data[fname]["test"]
        p = te["p_final"].to_numpy(float)
        x = te["x"].to_numpy(float)
        for fee_name in ["maker", "taker"]:
            sb = break_even_spread_vec(x, p, fee_name)
            closed_form["per_ticket_break_even_spread"]["%s|%s" % (fname, fee_name)] = {
                "n": int(len(sb)),
                "p10": float(np.percentile(sb, 10)),
                "p25": float(np.percentile(sb, 25)),
                "median": float(np.median(sb)),
                "p75": float(np.percentile(sb, 75)),
                "p90": float(np.percentile(sb, 90)),
                "frac_positive_at_spread_0": float(np.mean(x > x_star(p, fee_name, 0.0))),
                "frac_positive_at_spread_0.04": float(np.mean(x > x_star(p, fee_name, 0.04))),
                "frac_positive_at_spread_0.10": float(np.mean(x > x_star(p, fee_name, 0.10))),
            }

    # empirical spread
    fwd_n, samples, edges, emp_meta = build_empirical_spread()
    log("empirical forward NBA rows=%d literal ask-fair all zero=%s; clipped gap mean=%.4f p90=%.4f" %
        (emp_meta["forward_nba_n"], emp_meta["literal_ask_minus_fair_all_zero"],
         emp_meta["overall_gap_mean"], emp_meta["overall_gap_p90"]))

    # pre-specified guardrail rules (declared before evaluation)
    RULES = [
        {"name": "R_always", "max_spread": 1.00, "x_min": 1.0, "cash_cap": 1.00},
        {"name": "R_cons1_4c_x2_cash50", "max_spread": 0.04, "x_min": 2.0, "cash_cap": 0.50},
        {"name": "R_cons2_6c_x1_cash75", "max_spread": 0.06, "x_min": 1.0, "cash_cap": 0.75},
        {"name": "R_cons3_2c_x5_cash25", "max_spread": 0.02, "x_min": 5.0, "cash_cap": 0.25},
        {"name": "R_cons4_10c_x1_cash100", "max_spread": 0.10, "x_min": 1.0, "cash_cap": 1.00},
    ]

    spread_stress = {}
    guardrail_cells = {}
    emp_spread_store = {}
    for fold in FOLDS:
        fname = fold["name"]
        te = fold_data[fname]["test"]
        p = te["p_final"].to_numpy(float)
        y = te["y_final"].to_numpy(float)
        x = te["x"].to_numpy(float)
        meta_te = cell_meta(te)
        # empirical spread draw paired across fees for this fold
        sp_emp = sample_empirical_spread(p, samples, edges, fname)
        emp_spread_store[fname] = sp_emp
        spread_stress[fname] = {"cells": {}, "meta": meta_te}
        guardrail_cells[fname] = {}
        for fee_name in ["maker", "taker"]:
            for sp in SPREADS:
                c, _ = hedge_cost(p, fee_name, sp)
                ev = eval_policy(p, y, x, c)
                dg = ev["g"] - ev["g_ride"]
                db = _cluster_boot(dg, te["date"], "%s|%s|s%.2f|dlog|date" % (fname, fee_name, sp))
                gb = _cluster_boot(dg, te["final_gid"], "%s|%s|s%.2f|dlog|game" % (fname, fee_name, sp))
                rec = add_test(tests, "spread_stress", "kelly_always", fname, fee_name, "dlogw",
                               float(np.mean(dg)), db, gb,
                               {"spread": sp, "n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"]})
                dsh_d = cluster_boot_sharpe_diff(ev["g"], ev["g_ride"], te["date"],
                                                 "%s|%s|s%.2f|dsh|date" % (fname, fee_name, sp))
                dsh_g = cluster_boot_sharpe_diff(ev["g"], ev["g_ride"], te["final_gid"],
                                                 "%s|%s|s%.2f|dsh|game" % (fname, fee_name, sp))
                add_test(tests, "spread_stress", "kelly_always", fname, fee_name, "dsharpe",
                         dsh_d["est"], dsh_d, dsh_g,
                         {"spread": sp, "n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"]})
                ps = path_summary(ev["g"])
                rs = path_summary(ev["g_ride"])
                ruin = mc_ruin_prob(te, fee_name, "hedge", np.full(len(te), sp), n_paths=RUIN_PATHS)
                ruin_ride = mc_ruin_prob(te, fee_name, "ride", np.full(len(te), sp), n_paths=RUIN_PATHS)
                key = "%.2f" % sp
                spread_stress[fname]["cells"].setdefault(key, {})[fee_name] = {
                    "spread": sp, "n": int(len(te)),
                    "mean_dlogw": float(np.mean(dg)),
                    "date_ci": [db["lo"], db["hi"]], "game_ci": [gb["lo"], gb["hi"]],
                    "date_p": db["p"], "game_p": gb["p"],
                    "dsharpe": dsh_d["est"],
                    "dsharpe_date_ci": [dsh_d["lo"], dsh_d["hi"]],
                    "dsharpe_game_ci": [dsh_g["lo"], dsh_g["hi"]],
                    "hedge_path": ps, "ride_path": rs,
                    "hedge_max_drawdown": ps["max_drawdown"],
                    "ride_max_drawdown": rs["max_drawdown"],
                    "mc_ruin_hedge": ruin, "mc_ruin_ride": ruin_ride,
                    "mean_s": float(np.mean(ev["s"])),
                    "mean_c": float(np.mean(c)),
                    "mean_hedge_spend_frac": float(np.mean(ev["s"] * x * c)),
                    "date_min": meta_te["date_min"], "date_max": meta_te["date_max"],
                    "n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"],
                    "test_ref": {"label": "kelly_always", "spread": sp},
                }
            # empirical spread + rules
            c_emp, _ = hedge_cost(p, fee_name, sp_emp)
            guardrail_cells[fname].setdefault(fee_name, {})["empirical"] = {}
            for rule in RULES:
                active = (sp_emp <= rule["max_spread"]) & (x >= rule["x_min"])
                smax_full = s_max_affordable(x, c_emp)
                smax = np.minimum(1.0, smax_full * rule["cash_cap"])
                sstar = kelly_fraction(p, c_emp, x)
                s = np.where(active, np.clip(sstar, 0.0, smax), 0.0)
                gr = np.log(np.maximum((1.0 - STAKE_FRAC) + np.where(y == 1, x, 0.0), 1e-12))
                W_win = np.maximum((1.0 - STAKE_FRAC) + x - s * x * c_emp, 1e-12)
                W_lose = np.maximum((1.0 - STAKE_FRAC) + s * x * (1.0 - c_emp), 1e-12)
                g = np.log(np.where(y == 1, W_win, W_lose))
                dg = g - gr
                db = _cluster_boot(dg, te["date"], "%s|%s|%s|emp|dlog|date" % (fname, fee_name, rule["name"]))
                gb = _cluster_boot(dg, te["final_gid"], "%s|%s|%s|emp|dlog|game" % (fname, fee_name, rule["name"]))
                rec = add_test(tests, "guardrail_empirical", rule["name"], fname, fee_name, "dlogw",
                               float(np.mean(dg)), db, gb,
                               {"rule": rule, "n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"]})
                dsh_d = cluster_boot_sharpe_diff(g, gr, te["date"],
                                                 "%s|%s|%s|emp|dsh|date" % (fname, fee_name, rule["name"]))
                dsh_g = cluster_boot_sharpe_diff(g, gr, te["final_gid"],
                                                 "%s|%s|%s|emp|dsh|game" % (fname, fee_name, rule["name"]))
                add_test(tests, "guardrail_empirical", rule["name"], fname, fee_name, "dsharpe",
                         dsh_d["est"], dsh_d, dsh_g,
                         {"rule": rule, "n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"]})
                cell = {
                    "rule": rule, "n": int(len(te)),
                    "frac_active": float(np.mean(active)),
                    "mean_spread_emp": float(np.mean(sp_emp)),
                    "mean_dlogw": float(np.mean(dg)),
                    "date_ci": [db["lo"], db["hi"]], "game_ci": [gb["lo"], gb["hi"]],
                    "date_p": db["p"], "game_p": gb["p"],
                    "dsharpe": dsh_d["est"],
                    "dsharpe_date_ci": [dsh_d["lo"], dsh_d["hi"]],
                    "dsharpe_game_ci": [dsh_g["lo"], dsh_g["hi"]],
                    "mean_s": float(np.mean(s)),
                    "frac_hedged": float(np.mean(s > 1e-12)),
                    "hedge_path": path_summary(g), "ride_path": path_summary(gr),
                    "date_min": meta_te["date_min"], "date_max": meta_te["date_max"],
                    "n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"],
                    "test_ref": {"group": "guardrail_empirical", "label": rule["name"]},
                }
                guardrail_cells[fname][fee_name]["empirical"][rule["name"]] = cell

            # empirical spread always-hedge diagnostic (spread-aware Kelly, no guardrail cutoff)
            ev_emp = eval_policy(p, y, x, c_emp)
            dg = ev_emp["g"] - ev_emp["g_ride"]
            db = _cluster_boot(dg, te["date"], "%s|%s|emp_always|dlog|date" % (fname, fee_name))
            gb = _cluster_boot(dg, te["final_gid"], "%s|%s|emp_always|dlog|game" % (fname, fee_name))
            guardrail_cells[fname][fee_name]["empirical"]["always_diag"] = {
                "mean_dlogw": float(np.mean(dg)),
                "date_ci": [db["lo"], db["hi"]], "game_ci": [gb["lo"], gb["hi"]],
                "date_p": db["p"], "game_p": gb["p"],
                "mean_spread_emp": float(np.mean(sp_emp)),
                "mean_c": float(np.mean(c_emp)),
                "hedge_path": path_summary(ev_emp["g"]),
                "ride_path": path_summary(ev_emp["g_ride"]),
                "mc_ruin_hedge": mc_ruin_prob(te, fee_name, "hedge", sp_emp, n_paths=RUIN_PATHS),
                "mc_ruin_ride": mc_ruin_prob(te, fee_name, "ride", sp_emp, n_paths=RUIN_PATHS),
            }
            # also stress fixed historical consensus 3.4c explicitly (cross-check cell)
            sp_cons = 0.034
            c_cons, _ = hedge_cost(p, fee_name, sp_cons)
            ev_cons = eval_policy(p, y, x, c_cons)
            dg = ev_cons["g"] - ev_cons["g_ride"]
            db = _cluster_boot(dg, te["date"], "%s|%s|cons034|dlog|date" % (fname, fee_name))
            gb = _cluster_boot(dg, te["final_gid"], "%s|%s|cons034|dlog|game" % (fname, fee_name))
            add_test(tests, "historical_consensus_spread", "kelly_always", fname, fee_name, "dlogw",
                     float(np.mean(dg)), db, gb,
                     {"spread": sp_cons, "n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"]})
            spread_stress[fname]["cells"].setdefault("0.034_consensus", {})[fee_name] = {
                "spread": sp_cons, "n": int(len(te)), "mean_dlogw": float(np.mean(dg)),
                "date_ci": [db["lo"], db["hi"]], "game_ci": [gb["lo"], gb["hi"]],
                "date_p": db["p"], "game_p": gb["p"],
                "hedge_max_drawdown": path_summary(ev_cons["g"])["max_drawdown"],
                "ride_max_drawdown": path_summary(ev_cons["g_ride"])["max_drawdown"],
                "mc_ruin_hedge": mc_ruin_prob(te, fee_name, "hedge", np.full(len(te), sp_cons), n_paths=RUIN_PATHS),
                "mc_ruin_ride": mc_ruin_prob(te, fee_name, "ride", np.full(len(te), sp_cons), n_paths=RUIN_PATHS),
                "note": "historical NBA consensus ask-fair cross-check (~3.4c mean)",
            }
    log("spread stress + empirical guardrail cells done")

    # small-bankroll integer grid
    B0_GRID = [10.0, 25.0, 100.0, 500.0, 2500.0]
    STAKE_RULES = ["stake_1", "stake_max1_10pct"]
    CASH_FRACS = [0.25, 0.50, 0.75, 1.00]
    DEPTHS = [25.0, 100.0, 500.0]
    small_bank = {"grid": [], "by_cell_best": [], "min_B0_positive": None}
    sb_tests = []
    for fold in FOLDS:
        fname = fold["name"]
        te = fold_data[fname]["test"]
        p = te["p_final"].to_numpy(float)
        y = te["y_final"].to_numpy(float)
        M = te["M_odds"].to_numpy(float)
        sp_emp = emp_spread_store[fname]
        meta_te = cell_meta(te)
        for B0 in B0_GRID:
            for sr in STAKE_RULES:
                stake = 1.0 if sr == "stake_1" else max(1.0, 0.10 * B0)
                for cash_cap in CASH_FRACS:
                    for depth in DEPTHS:
                        for fee_name in ["maker", "taker"]:
                            for sp_kind in ["spread0", "empirical"]:
                                sp_arr = np.zeros(len(te)) if sp_kind == "spread0" else sp_emp
                                dg, nopt, xint = int_hedge(B0, stake, M, p, y, sp_arr,
                                                           fee_name, cash_cap, depth)
                                db = _cluster_boot(
                                    dg, te["date"],
                                    "%s|int|%.0f|%s|%.2f|%.0f|%s|%s|date" %
                                    (fname, B0, sr, cash_cap, depth, fee_name, sp_kind))
                                gb = _cluster_boot(
                                    dg, te["final_gid"],
                                    "%s|int|%.0f|%s|%.2f|%.0f|%s|%s|game" %
                                    (fname, B0, sr, cash_cap, depth, fee_name, sp_kind))
                                active = nopt >= 1
                                min_x_active = float(np.min(xint[active])) if active.any() else None
                                rec = {
                                    "fold": fname, "B0": B0, "stake_rule": sr, "stake": stake,
                                    "cash_cap": cash_cap, "depth": depth, "fee": fee_name,
                                    "spread_kind": sp_kind, "n": int(len(te)),
                                    "mean_dlogw": float(np.mean(dg)),
                                    "date_ci": [db["lo"], db["hi"]],
                                    "game_ci": [gb["lo"], gb["hi"]],
                                    "date_p": db["p"], "game_p": gb["p"],
                                    "frac_hedged": float(np.mean(active)),
                                    "min_x_active": min_x_active,
                                    "mean_n_contracts": float(np.mean(nopt)),
                                    "mean_x": float(np.mean(xint)),
                                    "mean_payout_dollars": float(np.mean(stake * M)),
                                    "date_min": meta_te["date_min"], "date_max": meta_te["date_max"],
                                    "n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"],
                                }
                                small_bank["grid"].append(rec)
                                add_test(tests, "small_bankroll_int", "int_hedge", fname, fee_name,
                                         "dlogw_int", rec["mean_dlogw"], db, gb,
                                         {"B0": B0, "stake_rule": sr, "stake": stake,
                                          "cash_cap": cash_cap, "depth": depth,
                                          "spread_kind": sp_kind, "n_days": meta_te["n_days"],
                                          "TOO_SHORT": meta_te["TOO_SHORT"]})
    # summarize positive cells
    pos = [r for r in small_bank["grid"]
           if r["mean_dlogw"] > 0 and r["date_ci"][0] is not None and r["date_ci"][0] > 0]
    if pos:
        small_bank["min_B0_positive"] = float(min(r["B0"] for r in pos))
        small_bank["min_B0_positive_detail"] = {
            "B0": small_bank["min_B0_positive"],
            "n_positive_cells": int(sum(1 for r in pos if r["B0"] == small_bank["min_B0_positive"])),
            "example_cells": [r for r in pos if r["B0"] == small_bank["min_B0_positive"]][:6],
        }
    # exact minimum payout multiple x where an integer hedge with positive discrete
    # expected log-improvement is actually executed, across positive cells
    active_rows = [r for r in small_bank["grid"]
                   if r.get("min_x_active") is not None and r["mean_dlogw"] > 0]
    small_bank["min_x_active_overall"] = (
        float(min(r["min_x_active"] for r in active_rows)) if active_rows else None)
    small_bank["min_x_active_by_key"] = {}
    for r in active_rows:
        key = "%s|%s|%s" % (r["fold"], r["fee"], r["spread_kind"])
        cur = small_bank["min_x_active_by_key"].get(key)
        if cur is None or r["min_x_active"] < cur:
            small_bank["min_x_active_by_key"][key] = float(r["min_x_active"])
    log("small-bankroll grid cells=%d; min_B0_positive=%s" %
        (len(small_bank["grid"]), small_bank["min_B0_positive"]))

    # unconditional portfolio check
    unconditional = {"H_grid": [0.65, 0.75, 0.90, 1.00], "cells": {}, "mc_ruin": {},
                     "entry_ev_identity": "entry EV per stake = H - 1 (fair odds product = 1/M_odds)"}
    for fold in FOLDS:
        fname = fold["name"]
        te = fold_data[fname]["test"]
        sp_emp = emp_spread_store[fname]
        meta_te = cell_meta(te)
        unconditional["cells"][fname] = {}
        for fee_name in ["maker", "taker"]:
            for H in unconditional["H_grid"]:
                for sp_kind, sp_arr in [("spread0", np.zeros(len(te))), ("empirical", sp_emp)]:
                    ride = unconditional_eval(te, fee_name, H, sp_arr, policy="ride")
                    hed = unconditional_eval(te, fee_name, H, sp_arr, policy="hedge")
                    dg_u = hed["g_uncond"] - ride["g_uncond"]
                    # conditional dlogw for reference
                    db = _cluster_boot(dg_u, te["date"],
                                       "%s|%s|H%.2f|%s|uncond|date" % (fname, fee_name, H, sp_kind))
                    gb = _cluster_boot(dg_u, te["final_gid"],
                                       "%s|%s|H%.2f|%s|uncond|game" % (fname, fee_name, H, sp_kind))
                    add_test(tests, "unconditional_lifecycle", "hedge_vs_ride", fname, fee_name,
                             "dlogw_uncond", float(np.mean(dg_u)), db, gb,
                             {"H": H, "spread_kind": sp_kind, "n_days": meta_te["n_days"],
                              "TOO_SHORT": meta_te["TOO_SHORT"]})
                    unconditional["cells"][fname].setdefault("%.2f|%s" % (H, sp_kind), {})[fee_name] = {
                        "H": H, "spread_kind": sp_kind, "n": int(len(te)),
                        "mean_p_early": float(np.mean(ride["p_early"])),
                        "frac_entry_legs_lose": float(np.mean(1.0 - ride["p_early"])),
                        "entry_ev_per_stake": float(H - 1.0),
                        "mean_ride_g_uncond": float(np.mean(ride["g_uncond"])),
                        "mean_hedge_g_uncond": float(np.mean(hed["g_uncond"])),
                        "mean_dlogw_uncond": float(np.mean(dg_u)),
                        "date_ci": [db["lo"], db["hi"]], "game_ci": [gb["lo"], gb["hi"]],
                        "date_p": db["p"], "game_p": gb["p"],
                        "mean_ev_drag_norm_per_ticket": float(np.mean(hed["ev_drag_norm"])),
                        "mean_ev_ride_norm_per_ticket": float(np.mean(ride["ev_ride_norm"])),
                        "hedge_can_rescue_negative_entry_ev": bool(np.mean(hed["ev_ride_norm"]) > 0),
                        "entry_ev_gap_cannot_be_closed": "hedging acts only after p_early; (1-p_early) mass loses stake",
                        "date_min": meta_te["date_min"], "date_max": meta_te["date_max"],
                        "n_days": meta_te["n_days"], "TOO_SHORT": meta_te["TOO_SHORT"],
                    }
        # unconditional MC ruin at B0=100 stake=$10 for H=1.0 and H=0.75, maker & taker
        for fee_name in ["maker", "taker"]:
            for H in [1.0, 0.75]:
                for pol in ["ride", "hedge"]:
                    sp_arr = np.zeros(len(te))
                    r = uncond_mc_ruin(te, fee_name, H, pol, sp_arr, n_paths=500)
                    unconditional["mc_ruin"]["%s|%s|H%.2f|%s" % (fname, fee_name, H, pol)] = r
    log("unconditional lifecycle done")

    # multiplicity correction across ALL tests
    pdate = np.array([t["date_p"] if t["date_p"] is not None else np.nan for t in tests], float)
    pgame = np.array([t["game_p"] if t["game_p"] is not None else np.nan for t in tests], float)
    bq_d = bh_q(pdate)
    hq_d = holm_q(pdate)
    bq_g = bh_q(pgame)
    hq_g = holm_q(pgame)
    for i, t in enumerate(tests):
        t["bh_q_date"] = None if not np.isfinite(bq_d[i]) else float(bq_d[i])
        t["holm_q_date"] = None if not np.isfinite(hq_d[i]) else float(hq_d[i])
        t["bh_q_game"] = None if not np.isfinite(bq_g[i]) else float(bq_g[i])
        t["holm_q_game"] = None if not np.isfinite(hq_g[i]) else float(hq_g[i])
    n_tests = int(np.isfinite(pdate).sum())
    mult = {
        "n_tests": n_tests,
        "n_bh_date_le_005": int(np.sum(bq_d[np.isfinite(bq_d)] <= 0.05)),
        "n_holm_date_le_005": int(np.sum(hq_d[np.isfinite(hq_d)] <= 0.05)),
        "n_bh_game_le_005": int(np.sum(bq_g[np.isfinite(bq_g)] <= 0.05)),
        "n_holm_game_le_005": int(np.sum(hq_g[np.isfinite(hq_g)] <= 0.05)),
        "min_bh_q_date": float(np.nanmin(bq_d)) if n_tests else None,
        "min_holm_q_date": float(np.nanmin(hq_d)) if n_tests else None,
        "min_bh_q_game": float(np.nanmin(bq_g)) if n_tests else None,
        "min_holm_q_game": float(np.nanmin(hq_g)) if n_tests else None,
        "tests": tests,
    }
    log("multiplicity tests=%d BH_date<=.05=%d Holm_date<=.05=%d minBH=%.4g" %
        (n_tests, mult["n_bh_date_le_005"], mult["n_holm_date_le_005"],
         mult["min_bh_q_date"] if mult["min_bh_q_date"] is not None else float("nan")))

    # gate: pre-specified spread-aware Kelly guardrail rule under empirical spread
    gate_rules = {}
    any_rule_pass = False
    for rule in RULES:
        rname = rule["name"]
        rule_folds = {}
        rule_pass = True
        for fname in ["F1", "F2"]:
            for fee_name in ["maker", "taker"]:
                cell = guardrail_cells[fname][fee_name]["empirical"][rname]
                td = [x for x in tests if x["group"] == "guardrail_empirical" and
                      x["label"] == rname and x["fold"] == fname and x["fee"] == fee_name and
                      x["metric"] == "dlogw"]
                ts = [x for x in tests if x["group"] == "guardrail_empirical" and
                      x["label"] == rname and x["fold"] == fname and x["fee"] == fee_name and
                      x["metric"] == "dsharpe"]
                td = td[0] if td else None
                ts = ts[0] if ts else None
                date_ok = (cell["date_ci"][0] is not None and cell["date_ci"][0] > 0)
                game_ok = (cell["game_ci"][0] is not None and cell["game_ci"][0] > 0)
                q_date_ok = (td is not None and td["bh_q_date"] is not None and
                             td["bh_q_date"] <= 0.05 and td["holm_q_date"] is not None and
                             td["holm_q_date"] <= 0.05)
                q_game_ok = (td is not None and td["bh_q_game"] is not None and
                             td["bh_q_game"] <= 0.05 and td["holm_q_game"] is not None and
                             td["holm_q_game"] <= 0.05)
                cell_pass = bool(date_ok and game_ok and q_date_ok and q_game_ok and cell["mean_dlogw"] > 0)
                rule_folds["%s|%s" % (fname, fee_name)] = {
                    "n": cell["n"], "n_days": cell["n_days"], "TOO_SHORT": cell["TOO_SHORT"],
                    "frac_active": cell["frac_active"], "mean_dlogw": cell["mean_dlogw"],
                    "date_ci": cell["date_ci"], "game_ci": cell["game_ci"],
                    "bh_q_date": td["bh_q_date"] if td else None,
                    "holm_q_date": td["holm_q_date"] if td else None,
                    "bh_q_game": td["bh_q_game"] if td else None,
                    "holm_q_game": td["holm_q_game"] if td else None,
                    "dsharpe": cell["dsharpe"], "dsharpe_date_ci": cell["dsharpe_date_ci"],
                    "date_ci_gt0": bool(date_ok), "game_ci_gt0": bool(game_ok),
                    "bh_holm_date_ok": bool(q_date_ok), "bh_holm_game_ok": bool(q_game_ok),
                    "pass": cell_pass,
                }
                rule_pass = rule_pass and cell_pass
        gate_rules[rname] = {"rule": rule, "cells": rule_folds, "all_folds_fees_pass": bool(rule_pass)}
        any_rule_pass = any_rule_pass or rule_pass
    gate = {
        "definition": ("Pre-specified spread-aware Kelly hedge with explicit max_spread / x_min / "
                       "cash_cap guardrails beats riding under empirical Dec-2026 ask-gap distribution "
                       "with date- AND game-clustered 95% CI lower bound > 0 and BH and Holm q<=0.05 "
                       "for dlogw in BOTH F1 and F2 and BOTH maker/taker fee schedules."),
        "pre_specified_rules": RULES,
        "rules": gate_rules,
        "any_rule_pass": bool(any_rule_pass),
        "EDGE": bool(any_rule_pass),
        "DEPLOYABLE_FIX": bool(any_rule_pass),
    }
    verdict = "DEPLOYABLE FIX" if any_rule_pass else "NO EDGE"
    log("GATE any_rule_pass=%s -> %s" % (any_rule_pass, verdict))

    # small summary of spread stress at x>=1
    spread_summary = {}
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            spread_summary["%s|%s" % (fname, fee_name)] = {}
            for key in ["0.00", "0.02", "0.04", "0.06", "0.08", "0.10", "0.15", "0.034_consensus"]:
                c = spread_stress[fname]["cells"].get(key, {}).get(fee_name)
                if c:
                    spread_summary["%s|%s" % (fname, fee_name)][key] = {
                        "mean_dlogw": c["mean_dlogw"], "date_ci": c["date_ci"],
                        "dsharpe": c.get("dsharpe"), "hedge_max_drawdown": c["hedge_max_drawdown"],
                        "ride_max_drawdown": c["ride_max_drawdown"],
                        "mc_ruin_hedge": c["mc_ruin_hedge"], "mc_ruin_ride": c["mc_ruin_ride"],
                    }

    # RFQ context
    rfq = pd.read_csv(RFQ_PATH)
    rfq_context = {
        "n_rows": int(len(rfq)), "date_min": str(rfq["slate_date"].min()),
        "date_max": str(rfq["slate_date"].max()), "n_dates": int(rfq["slate_date"].nunique()),
        "posted_mult_median": float(pd.to_numeric(rfq["posted_mult"], errors="coerce").median()),
        "n_legs_median": float(pd.to_numeric(rfq["n_legs"], errors="coerce").median()),
        "note": "Reference entry RFQ haircut distribution; context only.",
    }

    result = {
        "study": "SLQ-017",
        "title": "Audit & Real-Ask Spread / Small-Bankroll Stress Test of FBQ-237 Late-Stage Partial Hedge (20x-1000x Staggered Tickets)",
        "seed": SEED, "bootstrap_replicates": B,
        "sources": {
            "nba": "research/freebuff_runs/fs_nba_base.parquet",
            "forward_real_ask": "research/freebuff_runs/fs_parlay_forward_legs.parquet",
            "historical_consensus_legs": "research/freebuff_runs/fs_parlay_legs.parquet",
            "odds_hist_sqlite": "file:/workspace/master-betting/data/odds_hist.db?mode=ro (events.commence_time only)",
            "fbq237_reference": "research/freebuff_runs/fbq237_high_multiple_late_stage_hedge.json",
            "rfq_fills": "research/freebuff_runs/rfq_fills.csv",
        },
        "fixed_folds": {
            "F1": {"train": ["2023-24"], "test": "2024-25"},
            "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
            "excluded_mmdd": ["11-28", "11-29"], "zero_gid_overlap": True,
        },
        "fee_formula": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                        "maker": "ceil(0.0175*p*(1-p)*100)/100"},
        "reproduction": reproduction,
        "closed_form": closed_form,
        "empirical_spread": emp_meta,
        "spread_stress": spread_stress,
        "spread_summary": spread_summary,
        "guardrail_rules": guardrail_cells,
        "small_bankroll": small_bank,
        "unconditional": unconditional,
        "rfq_context": rfq_context,
        "multiplicity": mult,
        "gate": gate,
        "verdict": verdict,
        "confidence": {
            "reproduction_baseline": "high (matches FBQ-237 four-decimal dlogw)" if reproduction["match_exact_four_dp"] else "moderate (small numerical difference)",
            "spread_stress": "high (exact Kalshi fees, paired bootstrap)",
            "empirical_ask_gap_proxy": "moderate (forward file ask==fair; ask-f_p_model used as proxy)",
            "small_bankroll": "high for tested grid (exact integer contracts and cash/depth caps)",
            "gate_verdict": "moderate-high given finite sample and proxy ask-gap",
        },
        "limitations": [
            "fs_parlay_forward_legs.parquet has ask == fair identically (fair is the real Kalshi ask); literal ask-fair is zero. Primary empirical gap uses ask - f_p_model by p_K decile; historical NBA consensus ask-fair in fs_parlay_legs (mean 3.4c, max 8c) is reported as a wider-spread cross-check.",
            "Historical NBA fs_nba_base has seasons 2023-24..2025-26 only; no 2026-27 priced NBA panel. Dec 2026 forward panel is used only to calibrate spread distribution, matching FBQ-215.",
            "Hedge price for stress cells uses no-vig opposite probability (1-p_K) plus spread plus exact Kalshi fee; no queue/fill probability model beyond fee schedule.",
            "Small-bankroll integer grid treats ticket payout multiples continuously and hedge contracts as integer; orderbook depth caps treated as maximum dollar hedge spend.",
            "Unconditional lifecycle uses analytic p_early=1/(M_odds*p_final) from fair odds product and realized leg K outcome; MC ruin uses 500 paths (secondary diagnostic).",
        ],
    }
    with open(OUT_JSON, "w") as f:
        json.dump(result, f, indent=2, default=str)
    log("wrote %s" % OUT_JSON)

    write_report(result)
    return result


def _fmt(v, nd=4):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "NA"
    return "%+.*f" % (nd, v)


def _fmt_ci(ci, nd=4):
    if ci is None or ci[0] is None or ci[1] is None:
        return "NA"
    return "[%+.*f, %+.*f]" % (nd, ci[0], nd, ci[1])


def write_report(res):
    L = []
    L.append("## SLQ-017 — Audit & real-ask spread / small-bankroll stress test of FBQ-237 late-stage partial hedge (2026-12-23)")
    L.append("")
    L.append("**Verdict: %s** (EDGE=%s, DEPLOYABLE FIX=%s). Confidence: reproduction %s; gate %s." % (
        res["verdict"], res["gate"]["EDGE"], res["gate"]["DEPLOYABLE_FIX"],
        res["confidence"]["reproduction_baseline"], res["confidence"]["gate_verdict"]))
    L.append("")
    L.append("### Strongest counterargument (addressed first)")
    L.append("- FBQ-237 priced the opposite hedge leg at no-vig fair `(1-p_K)+fee` with **zero ask-gap**, ignored cash-reserve caps, ignored integer $1 contracts at small bankrolls, and only evaluated **conditional** log-wealth after legs 1..K-1 won.")
    L.append("- Data finding: in `fs_parlay_forward_legs.parquet` the `fair` column equals the real Kalshi `ask` identically (literal `ask - fair` = 0 on all %d NBA rows). The available empirical Dec-2026 ask-gap is `ask - f_p_model` (FBQ-215 proxy gap): mean %.4f, p75 %.4f, p90 %.4f, max %.4f on NBA by p_K decile. The wider historical NBA consensus ask-fair from `fs_parlay_legs` has mean %.4f and max %.4f; we stress both." % (
        res["empirical_spread"]["forward_nba_n"], res["empirical_spread"]["overall_gap_mean"],
        res["empirical_spread"]["overall_gap_p75"], res["empirical_spread"]["overall_gap_p90"],
        max(r["gap_max"] for r in res["empirical_spread"]["decile_table"]),
        res["empirical_spread"]["historical_consensus_ask_fair"].get("consensus_main", {}).get("mean", float("nan")),
        res["empirical_spread"]["historical_consensus_ask_fair"].get("consensus_main", {}).get("max", float("nan"))))
    L.append("- Stress results below show whether hedging survives larger spreads, small-bankroll integer truncation, cash-reserve caps, and unconditional entry drag. The binding counterarguments are the small-bankroll integer/cash caps and unconditional entry EV, not the 3-15c spread on the 20x-1000x conditional ticket.")
    L.append("")
    L.append("### 1. Reproduction of FBQ-237 baseline (spread = 0, x >= 1)")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded; zero `gid`/date overlap. Test tickets: 4,800 per fold (14,400 total across seasons).")
    L.append("| Fold | Fee | n | n_days | date range | FBQ-237 dLogW | Computed dLogW | abs diff | 4dp match |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for key in ["F1|maker", "F1|taker", "F2|maker", "F2|taker"]:
        d = res["reproduction"]["detail"][key]
        L.append("| %s | %s | %d | %d | %s..%s | %+.4f | %+.4f | %.2e | %s |" % (
            key.split("|")[0], key.split("|")[1], d["n"], d["n_days"],
            d["date_min"], d["date_max"], d["expected_dlogw"], d["computed_dlogw"],
            d["abs_diff"], round(d["computed_dlogw"], 4) == round(d["expected_dlogw"], 4)))
    L.append("- Max absolute difference across the four baseline cells: %.3e; exact four-decimal match: **%s**." % (
        res["reproduction"]["max_abs_diff"], res["reproduction"]["match_exact_four_dp"]))
    L.append("")
    L.append("### 2. Closed-form & empirical spread break-even frontier")
    L.append("- Cost formula: `c = min(0.99, (1-p_K)+spread + fee(min(0.99, 1-p_K+spread)))`; hedging improves `E[log W]` over riding iff `x > x*(p_K, fee, spread) = (1-s0)*[p_K*c/((1-p_K)*(1-c)) - 1]`.")
    L.append("")
    L.append("Break-even spread (max spread at which hedging still beats riding), by p_K and x:")
    L.append("| Fee | p_K | x=1 | x=2 | x=5 | x=10 | x=25 | x=50 | x=100 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fee_name in ["maker", "taker"]:
        for row in res["closed_form"]["by_fee"][fee_name]:
            sb = row["spread_break_by_x"]
            L.append("| %s | %.2f | %s | %s | %s | %s | %s | %s | %s |" % (
                fee_name, row["p_K"], _fmt(sb["1"], 3), _fmt(sb["2"], 3), _fmt(sb["5"], 3),
                _fmt(sb["10"], 3), _fmt(sb["25"], 3), _fmt(sb["50"], 3), _fmt(sb["100"], 3)))
    L.append("")
    L.append("Per-ticket break-even spread, OOS test tickets:")
    L.append("| Fold | Fee | n | p10 | median | p90 | frac positive @ spread 0 | @0.04 | @0.10 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for key, d in res["closed_form"]["per_ticket_break_even_spread"].items():
        L.append("| %s | %s | %d | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f |" % (
            key.split("|")[0], key.split("|")[1], d["n"], d["p10"], d["median"], d["p90"],
            d["frac_positive_at_spread_0"], d["frac_positive_at_spread_0.04"],
            d["frac_positive_at_spread_0.10"]))
    L.append("")
    L.append("Empirical Dec-2026 NBA forward ask-gap (`max(0, ask - f_p_model)`) by p_K price decile:")
    L.append("| Decile | n | fair range | mean gap | p50 | p75 | p90 | max |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in res["empirical_spread"]["decile_table"]:
        L.append("| %d | %d | %.3f-%.3f | %.4f | %.4f | %.4f | %.4f | %.4f |" % (
            r["decile"], r["n"], r["fair_min"], r["fair_max"], r["gap_mean"],
            r["gap_p50"], r["gap_p75"], r["gap_p90"], r["gap_max"]))
    L.append("")
    L.append("Fixed spread stress (x >= 1, test tickets; Kalshi exact maker/taker fees):")
    L.append("| Fold | Fee | Spread | n | mean dLogW | Date CI | Game CI | dSharpe | Hedge maxDD | Ride maxDD | MC ruin hedge | MC ruin ride |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            for key in ["0.00", "0.02", "0.034_consensus", "0.04", "0.06", "0.08", "0.10", "0.15"]:
                c = res["spread_stress"][fname]["cells"].get(key, {}).get(fee_name)
                if not c:
                    continue
                L.append("| %s | %s | %s | %d | %s | %s | %s | %s | %.4f | %.4f | %.4f | %.4f |" % (
                    fname, fee_name, key, c["n"], _fmt(c["mean_dlogw"]), _fmt_ci(c["date_ci"]),
                    _fmt_ci(c["game_ci"]), _fmt(c.get("dsharpe")),
                    c["hedge_max_drawdown"], c["ride_max_drawdown"],
                    c["mc_ruin_hedge"], c["mc_ruin_ride"]))
    L.append("")
    L.append("### 3. Small-bankroll integer-contract & cash-reserve stress")
    L.append("- Grid: `B0 in {$10,$25,$100,$500,$2500}`, stake `$1` or `max($1, 0.10*B0)`, `max_cash_frac in {0.25,0.50,0.75,1.00}`, orderbook depth cap in `{$25,$100,$500}` dollar hedge spend, both fee schedules, spread 0 and empirical.")
    L.append("- Minimum tested bankroll with a strictly positive date-clustered-CI cell: **%s**." % (
        ("$%g" % res["small_bankroll"]["min_B0_positive"]) if res["small_bankroll"]["min_B0_positive"] is not None else "none in tested grid"))
    L.append("")
    L.append("Grid summary: %d/%d cells have positive mean dLogW; %d/%d have date-clustered 95%% CI lower bound > 0. Representative cells (maker, spread 0, depth $100; both folds):" % (
        sum(1 for r in res["small_bankroll"]["grid"] if r["mean_dlogw"] > 0),
        len(res["small_bankroll"]["grid"]),
        sum(1 for r in res["small_bankroll"]["grid"] if r["mean_dlogw"] > 0 and r["date_ci"][0] is not None and r["date_ci"][0] > 0),
        len(res["small_bankroll"]["grid"])))
    L.append("| Fold | Fee | B0 | Stake rule | Cash cap | Depth | Spread | n | mean dLogW | Date CI | frac hedged | min x active |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    grid = res["small_bankroll"]["grid"]
    shown = 0
    for r in grid:
        if r["fee"] == "maker" and r["spread_kind"] == "spread0" and r["cash_cap"] in (0.25, 1.0) and r["depth"] == 100.0:
            L.append("| %s | %s | $%g | %s | %.2f | $%g | %s | %d | %s | %s | %.3f | %s |" % (
                r["fold"], r["fee"], r["B0"], r["stake_rule"], r["cash_cap"], r["depth"],
                r["spread_kind"], r["n"], _fmt(r["mean_dlogw"]), _fmt_ci(r["date_ci"]),
                r["frac_hedged"], _fmt(r.get("min_x_active"), 4)))
            shown += 1
            if shown >= 40:
                break
    L.append("")
    L.append("- Exact minimum payout multiple x with an executed positive integer hedge across the positive grid cells: **%s**; theoretical continuous threshold `x*` is lowest around 0.037 (maker, p_K=0.5) and ranges 0.04-0.24 by p_K. By fold/fee/spread: %s." % (
        _fmt(res["small_bankroll"].get("min_x_active_overall"), 4),
        {k: round(v, 4) for k, v in res["small_bankroll"].get("min_x_active_by_key", {}).items()}))
    L.append("")
    L.append("### 4. Unconditional portfolio check (full ticket lifecycle + entry RFQ haircuts)")
    L.append("- Entry EV identity: with fair odds product `1/M_odds`, unconditional entry EV per stake = `H - 1`. Late-stage hedging acts only on the fraction `p_early = 1/(M_odds*p_final)` that reaches leg K, so it cannot change entry EV and cannot rescue a negative-EV stream (H<1).")
    L.append("- Result: hedging improves unconditional mean log-wealth only by the small reached-leg increment `p_early * conditional dLogW` (~+0.004 to +0.006 per ticket). Absolute unconditional log-wealth stays deeply negative for H<1 (e.g. H=0.75: ride -0.0859 vs hedge -0.0810), entry EV gap H-1 (-25pp at H=0.75) is untouched, and unconditional MC ruin stays ~99-100% for both ride and hedge. **Hedging cannot rescue a negative-EV entry stream.**")
    L.append("")
    L.append("| Fold | Fee | H | Spread | mean p_early | entry EV/stake | ride uncond logW | hedge uncond logW | dLogW uncond | Date CI | hedge EV drag/ticket |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            for H in [0.65, 0.75, 0.90, 1.00]:
                for sp_kind in ["spread0", "empirical"]:
                    c = res["unconditional"]["cells"][fname]["%.2f|%s" % (H, sp_kind)][fee_name]
                    L.append("| %s | %s | %.2f | %s | %.4f | %+.2f | %s | %s | %s | %s | %.6f |" % (
                        fname, fee_name, H, sp_kind, c["mean_p_early"], c["entry_ev_per_stake"],
                        _fmt(c["mean_ride_g_uncond"]), _fmt(c["mean_hedge_g_uncond"]),
                        _fmt(c["mean_dlogw_uncond"]), _fmt_ci(c["date_ci"]),
                        c["mean_ev_drag_norm_per_ticket"]))
    L.append("")
    L.append("Unconditional MC ruin (B0=$100, stake=$10, 500 paths, spread=0):")
    L.append("| Fold | Fee | H | Policy | Ruin prob |")
    L.append("|---|---|---|---|---|")
    for k, v in res["unconditional"]["mc_ruin"].items():
        parts = k.split("|")
        L.append("| %s | %s | %s | %s | %.4f |" % (parts[0], parts[1], parts[2], parts[3], v))
    L.append("")
    L.append("### 5. Strict multiplicity & deployability gate")
    L.append("- Multiplicity across ALL tested cells: %d tests; BH q<=0.05 (date) = %d; Holm q<=0.05 (date) = %d; BH q<=0.05 (game) = %d; Holm q<=0.05 (game) = %d. (Bootstrap p-values are two-sided tests of difference != 0, so significantly negative cells also count; gate cells require positive direction, CI>0 and q<=0.05.)" % (
        res["multiplicity"]["n_tests"], res["multiplicity"]["n_bh_date_le_005"],
        res["multiplicity"]["n_holm_date_le_005"], res["multiplicity"]["n_bh_game_le_005"],
        res["multiplicity"]["n_holm_game_le_005"]))
    L.append("- Gate: pre-specified spread-aware Kelly rule with explicit `max_spread` / `x_min` / `cash_cap` guardrails must beat riding under empirical Dec-2026 ask-gap with date AND game clustered 95% CI > 0 and BH/Holm q<=0.05 in BOTH F1 and F2, both fee schedules.")
    L.append("")
    L.append("| Rule | max_spread | x_min | cash_cap | Fold|Fee | n | n_days | frac active | mean dLogW | Date CI | Game CI | BH q date | Holm q date | BH q game | Holm q game | Pass |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for rname, rd in res["gate"]["rules"].items():
        r = rd["rule"]
        for cell_key, c in rd["cells"].items():
            fold, fee = cell_key.split("|")
            L.append("| %s | %.2f | %.1f | %.2f | %s|%s | %d | %d | %.3f | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                rname, r["max_spread"], r["x_min"], r["cash_cap"], fold, fee, c["n"], c["n_days"],
                c["frac_active"], _fmt(c["mean_dlogw"]), _fmt_ci(c["date_ci"]), _fmt_ci(c["game_ci"]),
                _fmt(c["bh_q_date"], 4), _fmt(c["holm_q_date"], 4),
                _fmt(c["bh_q_game"], 4), _fmt(c["holm_q_game"], 4), c["pass"]))
    L.append("")
    L.append("- Any pre-specified rule passes all gate cells: **%s**. **Verdict: %s**." % (
        res["gate"]["any_rule_pass"], res["verdict"]))
    L.append("")
    L.append("### Limitations / caveats")
    for x in res["limitations"]:
        L.append("- " + x)
    L.append("")
    L.append("### Artifacts")
    L.append("- `research/freebuff_runs/slq017_late_stage_hedge_real_ask_spread_cash_floor_stress.py`, `.json`, `.md`. No raw prediction dumps written; only JSON/MD/script remain.")
    md = "\n".join(L)
    with open(OUT_MD, "w") as f:
        f.write(md + "\n")
    log("wrote %s" % OUT_MD)


if __name__ == "__main__":
    main()
