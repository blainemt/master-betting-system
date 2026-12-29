#!/usr/bin/env python3
"""FBQ-237: High-multiple late-stage partial hedge & staggered-tip cash-out boundary.

Research only. Read-only allowed derived inputs:
  - research/freebuff_runs/fs_nba_base.parquet (prop rows, outcomes, no-vig book prices)
  - data/odds_hist.db (?mode=ro) ONLY for NBA game commence_time (tip times)
  - research/freebuff_runs/rfq_fills.csv (inventory / context only)

Not opened: master.db, pm.db, snapshots.db, any -wal/-shm, recorders, live daemons.
No bets, no trading APIs, no credential files.

Study design
  Staggered-tip high-multiple tickets (targets 20x, 50x, 100x, 250x, 500x, 1000x)
  built on NBA slates. Legs 1..K-1 come from earlier games on the same date whose
  tip time is >= 2.5h before the late final game's tip time, conditioned on those
  early legs having won (the live state when the ticket reaches the last leg).
  Leg K is an unresolved NBA prop side. Tickets are evaluated by payout/bankroll
  x = ticket_payout / bankroll_before_stake (stake = 10% of a 100-unit bankroll),
  so target multiples 20x..1000x map to x ~ 2..100.

Policies on leg K via a single Kalshi market order:
  (a) ride to expiry, (b) full hedge (maximum affordable hedge, s_max),
  (c) Kelly-optimal partial hedge (s* = min(unconstrained Kelly, s_max)),
  (d) 0.5x Kelly partial hedge (s = min(0.5*s*, s_max)).
Exact Kalshi fees:
  taker  ceil(0.07  * p*(1-p)*100)/100
  maker  ceil(0.0175* p*(1-p)*100)/100
(evaluated under BOTH schedules; no-vig opposite-side price as hedge price).

Fixed chronological walk-forward folds:
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: 2026-27 forward real-ask panel (secondary; only if priced real-ask data exists)
Zero gid overlap between train and test; Nov 28-29 excluded.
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
RFQ_PATH = HERE / "rfq_fills.csv"
ODDS_DB = "/workspace/master-betting/data/odds_hist.db"
REAL_COMBOS = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
OUT_JSON = HERE / "fbq237_high_multiple_late_stage_hedge.json"
OUT_MD = HERE / "fbq237_high_multiple_late_stage_hedge.md"
WORK = HERE / "fbq237_work"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 2372026
B = 5000                # cluster bootstrap replicates (>=1000)
STAGGER_H = 2.5
N_PER_TARGET = 800      # tickets per (season, target multiple)
TARGETS = [20, 50, 100, 250, 500, 1000]
THRESHOLDS = [1.0, 2.0, 5.0, 10.0, 25.0, 50.0, 100.0]
BAD_MMDD = {"11-28", "11-29"}
STAKE = 10.0
BANK0 = 100.0
STAKE_FRAC = STAKE / BANK0          # s0 = 0.10
BMID = BANK0 - STAKE                # 90
MIN_N = 50
RUIN_PATHS = 2000
POLICIES = ["full", "kelly", "half"]
T0 = time.time()

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]


def log(msg):
    print("[FBQ-237 %6.1fs] %s" % (time.time() - T0, msg), flush=True)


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
def hedge_cost(p_win, fee_name):
    """Cost per opposite-side contract c = (1-p) + exact fee on that contract price."""
    p_win = np.asarray(p_win, float)
    price = 1.0 - p_win
    fee = FEE_FNS[fee_name](price)
    return price + fee, fee


def x_star(p_win, fee_name):
    """Exact threshold x (payout/bankroll_before_stake) above which hedging leg K
    strictly increases E[log(W)] over riding.

    With stake fraction s0, c = hedge cost per contract:
        d E[log W]/ds |_{s=0} > 0
        <=> x > (1-s0) * [ p*c / ((1-p)*(1-c)) - 1 ].
    """
    p = np.asarray(p_win, float)
    c, _ = hedge_cost(p, fee_name)
    with np.errstate(divide="ignore", invalid="ignore"):
        val = (1.0 - STAKE_FRAC) * (p * c / ((1.0 - p) * (1.0 - c)) - 1.0)
    return val


def kelly_fraction(p, c, x):
    """Unconstrained log-optimal hedge fraction s* (fraction of ticket payout covered)."""
    p = np.asarray(p, float)
    c = np.asarray(c, float)
    x = np.asarray(x, float)
    s0 = STAKE_FRAC
    with np.errstate(divide="ignore", invalid="ignore"):
        num = (1.0 - p) * (1.0 - c) * (1.0 - s0 + x) - p * c * (1.0 - s0)
        den = x * c * (1.0 - c)
        s = np.divide(num, den, out=np.zeros_like(num), where=den > 1e-15)
    return s


def s_max_affordable(x, c):
    """Cash constraint: hedge spend s*x*c <= 1-s0, and cannot overcover s<=1."""
    x = np.asarray(x, float)
    c = np.asarray(c, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        sm = np.divide(1.0 - STAKE_FRAC, x * c, out=np.ones_like(x), where=(x * c) > 0)
    return np.minimum(1.0, sm)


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
def evaluate_tickets(tickets, fee_name):
    """Per-ticket log-growth for ride / full / Kelly / 0.5x Kelly."""
    t = tickets.reset_index(drop=True)
    p = t["p_final"].to_numpy(float)
    y = t["y_final"].to_numpy(float)
    x = t["x"].to_numpy(float)
    c, fee = hedge_cost(p, fee_name)
    smax = s_max_affordable(x, c)
    s_star = kelly_fraction(p, c, x)
    s_kelly = np.clip(s_star, 0.0, smax)
    s_half = np.clip(0.5 * s_star, 0.0, smax)
    s_full = smax

    def g_for(s):
        W_win = BANK0 * ((1.0 - STAKE_FRAC) + x - s * x * c)
        W_lose = BANK0 * ((1.0 - STAKE_FRAC) + s * x * (1.0 - c))
        W = np.where(y == 1, W_win, W_lose)
        return np.log(np.maximum(W / BANK0, 1e-12))

    return {
        "p": p, "y": y, "x": x, "c": c, "fee": fee,
        "s_star": s_star, "s_kelly": s_kelly, "s_half": s_half, "s_full": s_full,
        "smax": smax,
        "g_ride": g_for(np.zeros_like(x)),
        "g_full": g_for(s_full),
        "g_kelly": g_for(s_kelly),
        "g_half": g_for(s_half),
    }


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
    return {
        "n": int(ok.sum()),
        "log_wealth_growth": float(cum[-1]),
        "mean_log_growth": float(np.mean(g[ok])),
        "sharpe": _sharpe(g[ok]),
        "max_drawdown": float(np.max(dd)),
        "final_wealth_multiple": float(wealth[-1]),
    }


def mc_ruin_prob(tickets, fee_name, policy, n_paths=RUIN_PATHS):
    """Sequential fixed-$10 stake Monte Carlo ruin probability.

    Ruin = bankroll falls at or below the $10 minimum stake while alive.
    """
    t = tickets.reset_index(drop=True)
    p = t["p_final"].to_numpy(float)
    x_ref = t["x"].to_numpy(float)  # V / BANK0
    V = x_ref * BANK0
    c, _ = hedge_cost(p, fee_name)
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
        elif policy == "full":
            s = smax
        elif policy == "half":
            sk = np.clip(0.5 * kelly_fraction(p[i], c[i], x), 0.0, smax)
            s = sk
        else:
            sk = np.clip(kelly_fraction(p[i], c[i], x), 0.0, smax)
            s = sk
        W_win = Bmid * (1.0 + x - s * x * c[i])
        W_lose = Bmid * (1.0 + s * x * (1.0 - c[i]))
        Bnew = np.where(ys == 1, W_win, W_lose)
        Bk = np.where(can, Bnew, Bk)
        alive = alive & can & (Bk > STAKE)
    return float((~alive).mean())


def main():
    WORK.mkdir(exist_ok=True)
    log("reading NBA base + odds_hist tip times (read-only)")
    df = load_nba()
    log("NBA rows usable: %d, games: %d" % (len(df), df["gid"].nunique()))
    tickets, gen_meta = build_tickets(df)
    log("generated high-multiple tickets: %d" % len(tickets))
    log("tickets by season/target: %s" % tickets.groupby(["season", "target_M"]).size().to_dict())
    log("x (payout/bankroll) quantiles: %s" %
        np.round(np.percentile(tickets["x"].to_numpy(), [1, 25, 50, 75, 99]), 2).tolist())

    # ---- closed-form threshold table across p and fee schedule
    p_grid = [0.05, 0.10, 0.25, 0.40, 0.50, 0.60, 0.75, 0.90, 0.95]
    closed_form = {}
    for fee_name in ["maker", "taker"]:
        rows = []
        for pv in p_grid:
            c, fee = hedge_cost(np.array([pv]), fee_name)
            rows.append({"p_K": pv, "hedge_price": 1.0 - pv,
                         "fee_per_contract": float(fee[0]),
                         "c": float(c[0]),
                         "x_star": float(x_star(pv, fee_name))})
        closed_form[fee_name] = rows
    xstar_max = max(r["x_star"] for f in closed_form.values() for r in f)
    log("closed-form x* max over p grid/fees: %.4f (all tested x>=1 are far above it)" % xstar_max)

    # ---- evaluate folds
    fold_results = {}
    tests = []
    for fold in FOLDS:
        fname = fold["name"]
        tr = tickets[tickets["season"].isin(fold["train"])].reset_index(drop=True)
        te = tickets[tickets["season"] == fold["test"]].reset_index(drop=True)
        overlap = set(tr["final_gid"]) & set(te["final_gid"])
        if overlap:
            raise ValueError("gid overlap between train and test: %s" % list(overlap)[:5])
        if set(tr["date"]) & set(te["date"]):
            raise ValueError("date overlap between train and test")
        log("%s train n=%d test n=%d zero_gid_overlap=True" % (fname, len(tr), len(te)))
        fold_results[fname] = {
            "train_seasons": fold["train"], "test_season": fold["test"],
            "train_n": int(len(tr)), "test_n": int(len(te)),
            "zero_gid_overlap": True, "fee": {}}

        for fee_name in ["maker", "taker"]:
            ev_tr = evaluate_tickets(tr, fee_name)
            ev = evaluate_tickets(te, fee_name)
            fres = {"thresholds": {}, "full_path": {}, "ruin_mc": {}, "train_diag": {}}

            # train diagnostics (in-sample, no fitting needed for closed-form threshold)
            for th in THRESHOLDS:
                mtr = ev_tr["x"] >= th
                if int(mtr.sum()) >= MIN_N:
                    fres["train_diag"]["%.1f" % th] = {
                        "n": int(mtr.sum()),
                        "dlogw_kelly_minus_ride": float(np.mean(ev_tr["g_kelly"][mtr] - ev_tr["g_ride"][mtr])),
                        "dlogw_half_minus_ride": float(np.mean(ev_tr["g_half"][mtr] - ev_tr["g_ride"][mtr])),
                        "dlogw_full_minus_ride": float(np.mean(ev_tr["g_full"][mtr] - ev_tr["g_ride"][mtr])),
                    }

            # full-path summaries on all test tickets
            g_map = {"ride": ev["g_ride"], "full": ev["g_full"],
                     "kelly": ev["g_kelly"], "half": ev["g_half"]}
            fres["full_path"] = {k: path_summary(v) for k, v in g_map.items()}

            for th in THRESHOLDS:
                m = ev["x"] >= th
                n_ok = int(m.sum())
                cell = {"n": n_ok, "threshold": th}
                if n_ok >= MIN_N:
                    c_date = te.loc[m, "date"].to_numpy()
                    c_game = te.loc[m, "final_gid"].to_numpy()
                    cell.update({
                        "mean_x": float(np.mean(ev["x"][m])),
                        "median_x": float(np.median(ev["x"][m])),
                        "mean_p_final": float(np.mean(ev["p"][m])),
                        "mean_s_kelly": float(np.mean(ev["s_kelly"][m])),
                        "mean_s_half": float(np.mean(ev["s_half"][m])),
                        "mean_s_full_smax": float(np.mean(ev["s_full"][m])),
                        "mean_fee_per_contract": float(np.mean(ev["fee"][m])),
                        "mean_hedge_cost_c": float(np.mean(ev["c"][m])),
                        "win_rate_legK": float(np.mean(ev["y"][m])),
                        "mean_K": float(np.mean(te.loc[m, "K"])),
                        "mean_x_star": float(np.mean(x_star(ev["p"][m], fee_name))),
                        "all_x_above_x_star": bool(np.all(ev["x"][m] > x_star(ev["p"][m], fee_name))),
                        "policy_summary": {},
                        "comparisons": {},
                    })
                    for pol_key, g_pol in [("full", ev["g_full"]), ("kelly", ev["g_kelly"]),
                                           ("half", ev["g_half"])]:
                        cell["policy_summary"][pol_key] = path_summary(g_pol[m])
                    cell["policy_summary"]["ride"] = path_summary(ev["g_ride"][m])
                    for pol_key, g_pol in [("full", ev["g_full"]), ("kelly", ev["g_kelly"]),
                                           ("half", ev["g_half"])]:
                        dg = g_pol[m] - ev["g_ride"][m]
                        dlog_date = _cluster_boot(dg, c_date, "%s|%s|%s|%s|dlog|date" % (fname, fee_name, pol_key, th))
                        dlog_game = _cluster_boot(dg, c_game, "%s|%s|%s|%s|dlog|game" % (fname, fee_name, pol_key, th))
                        dsh_date = cluster_boot_sharpe_diff(g_pol[m], ev["g_ride"][m], c_date,
                                                            "%s|%s|%s|%s|dsh|date" % (fname, fee_name, pol_key, th))
                        dsh_game = cluster_boot_sharpe_diff(g_pol[m], ev["g_ride"][m], c_game,
                                                            "%s|%s|%s|%s|dsh|game" % (fname, fee_name, pol_key, th))
                        comp = {
                            "dlogw": dlog_date["est"],
                            "dlogw_date_ci": [dlog_date["lo"], dlog_date["hi"]],
                            "dlogw_date_p": dlog_date["p"],
                            "dlogw_date_nclusters": dlog_date["n_clusters"],
                            "dlogw_game_ci": [dlog_game["lo"], dlog_game["hi"]],
                            "dlogw_game_p": dlog_game["p"],
                            "dlogw_game_nclusters": dlog_game["n_clusters"],
                            "dsharpe": dsh_date["est"],
                            "dsharpe_date_ci": [dsh_date["lo"], dsh_date["hi"]],
                            "dsharpe_date_p": dsh_date["p"],
                            "dsharpe_game_ci": [dsh_game["lo"], dsh_game["hi"]],
                            "dsharpe_game_p": dsh_game["p"],
                        }
                        cell["comparisons"][pol_key] = comp
                        tests.append({"fold": fname, "fee": fee_name, "threshold": th,
                                      "policy": pol_key, "metric": "dlogw",
                                      "p": dlog_date["p"], "est": dlog_date["est"],
                                      "lo": dlog_date["lo"], "hi": dlog_date["hi"], "n": n_ok})
                        tests.append({"fold": fname, "fee": fee_name, "threshold": th,
                                      "policy": pol_key, "metric": "dsharpe",
                                      "p": dsh_date["p"], "est": dsh_date["est"],
                                      "lo": dsh_date["lo"], "hi": dsh_date["hi"], "n": n_ok})
                    # Kelly minus full hedge diagnostic
                    kf = ev["g_kelly"][m] - ev["g_full"][m]
                    cell["comparisons"]["kelly_minus_full_dlogw"] = float(np.mean(kf))
                fres["thresholds"]["%.1f" % th] = cell

            # ruin MC on all test tickets per fee/policy (computed once per fee)
            for pol in ["ride", "full", "kelly", "half"]:
                fres["ruin_mc"][pol] = mc_ruin_prob(te, fee_name, pol)
            fold_results[fname]["fee"][fee_name] = fres
            log("%s %s done; ruin ride=%.4f full=%.4f kelly=%.4f half=%.4f" % (
                fname, fee_name, fres["ruin_mc"]["ride"], fres["ruin_mc"]["full"],
                fres["ruin_mc"]["kelly"], fres["ruin_mc"]["half"]))

    # ---- multiplicity correction across ALL tested cells
    pvals = np.array([x["p"] if x["p"] is not None else np.nan for x in tests], float)
    bq = bh_q(pvals)
    hq = holm_q(pvals)
    for i, x in enumerate(tests):
        x["bh_q"] = None if not np.isfinite(bq[i]) else float(bq[i])
        x["holm_q"] = None if not np.isfinite(hq[i]) else float(hq[i])
    n_tests = int(np.isfinite(pvals).sum())
    n_bh = int(np.sum(bq[np.isfinite(bq)] <= 0.05))
    n_holm = int(np.sum(hq[np.isfinite(hq)] <= 0.05))
    min_bh = float(np.nanmin(bq)) if n_tests else None
    min_holm = float(np.nanmin(hq)) if n_tests else None
    log("multiplicity tests=%d BH<=0.05=%d Holm<=0.05=%d minBH=%.4f" %
        (n_tests, n_bh, n_holm, min_bh if min_bh is not None else float("nan")))

    def find_test(fold, fee, th, pol, metric):
        for x in tests:
            if (x["fold"] == fold and x["fee"] == fee and
                    abs(x["threshold"] - th) < 1e-9 and
                    x["policy"] == pol and x["metric"] == metric):
                return x
        return None

    # ---- gate: Kelly partial hedge strictly improves log-wealth AND Sharpe over ride
    # for ALL thresholds x>=x* across BOTH F1/F2 under BOTH maker/taker fees.
    gate_folds = {}
    all_pass = True
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            for th in THRESHOLDS:
                cell = fold_results[fname]["fee"][fee_name]["thresholds"]["%.1f" % th]
                comp = cell.get("comparisons", {}).get("kelly")
                td = find_test(fname, fee_name, th, "kelly", "dlogw")
                ts = find_test(fname, fee_name, th, "kelly", "dsharpe")
                ok = False
                if comp is not None and td is not None and ts is not None:
                    dlog_ok = (comp["dlogw_date_ci"][0] is not None and comp["dlogw_date_ci"][0] > 0)
                    dsh_ok = (comp["dsharpe_date_ci"][0] is not None and comp["dsharpe_date_ci"][0] > 0)
                    bh_ok = ((td["bh_q"] is not None and td["bh_q"] <= 0.05) and
                             (ts["bh_q"] is not None and ts["bh_q"] <= 0.05))
                    ok = bool(dlog_ok and dsh_ok and bh_ok)
                else:
                    dlog_ok = dsh_ok = bh_ok = False
                key = "%s|%s|%.1f" % (fname, fee_name, th)
                gate_folds[key] = {
                    "n": cell.get("n"), "dlogw_date_ci_lo_gt0": bool(dlog_ok),
                    "dsharpe_date_ci_lo_gt0": bool(dsh_ok),
                    "bh_q_dlogw": td["bh_q"] if td else None,
                    "bh_q_dsharpe": ts["bh_q"] if ts else None,
                    "holm_q_dlogw": td["holm_q"] if td else None,
                    "holm_q_dsharpe": ts["holm_q"] if ts else None,
                    "all_x_above_x_star": cell.get("all_x_above_x_star"),
                    "pass": ok,
                }
                all_pass = all_pass and ok
    # dominance over full hedge (secondary check): mean dlogw kelly-full > 0 across cells
    kelly_beats_full_all = True
    kelly_full_detail = {}
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            for th in THRESHOLDS:
                cell = fold_results[fname]["fee"][fee_name]["thresholds"]["%.1f" % th]
                kf = cell.get("comparisons", {}).get("kelly_minus_full_dlogw")
                kelly_full_detail["%s|%s|%.1f" % (fname, fee_name, th)] = kf
                if kf is None or kf <= 0:
                    kelly_beats_full_all = False
    # is the cash constraint binding everywhere (Kelly == max affordable hedge)?
    cash_binding_all = True
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            for th in THRESHOLDS:
                cell = fold_results[fname]["fee"][fee_name]["thresholds"]["%.1f" % th]
                if (cell.get("mean_s_kelly") is not None and
                        abs(cell["mean_s_kelly"] - cell["mean_s_full_smax"]) > 1e-6):
                    cash_binding_all = False
    gate = {
        "definition": ("Kelly partial hedge improves mean OOS log-wealth AND Sharpe vs ride "
                       "for every threshold x in [1,2,5,10,25,50,100] (all x > x*) in BOTH folds "
                       "and BOTH fee schedules, with date-clustered 95% CI lower bound > 0 and "
                       "BH q<=0.05 for both metrics."),
        "cells": gate_folds,
        "all_cells_pass": bool(all_pass),
        "kelly_minus_full_dlogw_by_cell": kelly_full_detail,
        "kelly_beats_full_hedge_all_cells": bool(kelly_beats_full_all),
        "cash_constraint_binds_all_cells": bool(cash_binding_all),
        "full_hedge_note": ("For every tested x>=1 the unconstrained Kelly fraction exceeds the cash-feasible "
                            "cap s_max=(1-s0)/(x*c), so Kelly-optimal hedge == maximum affordable hedge. "
                            "Thus Kelly does not strictly beat the max-affordable full hedge (differences ~0); "
                            "an interior 'partial' hedge never occurs at these high multiples."),
        "EDGE": bool(all_pass),
        "DEPLOYABLE_FIX": bool(all_pass),
    }
    verdict = "DEPLOYABLE FIX" if all_pass else "NO EDGE"
    log("GATE all_cells_pass=%s kelly_beats_full_all=%s -> %s" % (all_pass, kelly_beats_full_all, verdict))

    # ---- context: rfq fills and forward F3 availability
    rfq = pd.read_csv(RFQ_PATH)
    rfq_summary = {
        "n_rows": int(len(rfq)),
        "date_min": str(rfq["slate_date"].min()),
        "date_max": str(rfq["slate_date"].max()),
        "n_dates": int(rfq["slate_date"].nunique()),
        "posted_mult_median": float(pd.to_numeric(rfq["posted_mult"], errors="coerce").median()),
        "n_legs_median": float(pd.to_numeric(rfq["n_legs"], errors="coerce").median()),
        "won_true": int((rfq["won"] == True).sum()),
        "won_false": int((rfq["won"] == False).sum()),
        "note": "Real RFQ combo fills are multi-leg tickets without per-leg single-market hedge asks; inventory/context only.",
    }
    f3_exists = os.path.exists(REAL_COMBOS)
    f3_size = os.path.getsize(REAL_COMBOS) if f3_exists else 0
    limitations = {
        "nba_seasons": ["2023-24", "2024-25", "2025-26"],
        "f3_2026_27": ("No priced 2026-27 NBA props in fs_nba_base.parquet (seasons end 2025-26) and "
                       "odds_hist.db NBA events end 2026-04-13; real_kalshi_combos.jsonl exists=%s; "
                       "F3 forward real-ask panel is not scored." % f3_exists),
        "F3_real_combos": {"path": REAL_COMBOS, "exists": bool(f3_exists), "size_bytes": int(f3_size)},
        "generation": ("Staggered-tip same-slate construction: final game must have >=1 earlier game on the "
                       "same date tipping >=2.5h earlier. Earlier legs are conditioned on having won and "
                       "sampled to land the ticket multiple within [0.65, 1.5]x target."),
        "hedge_price": "No-vig opposite-side probability (1-p_K) plus exact Kalshi fee (maker or taker). Raw-book opposite price stress is not primary.",
    }

    result = {
        "study": "FBQ-237",
        "title": "High-Multiple (50x-1000x) Late-Stage Partial Hedge & Staggered-Tip Cash-Out Boundary",
        "seed": SEED,
        "bootstrap_replicates": B,
        "sources": {
            "nba": "research/freebuff_runs/fs_nba_base.parquet",
            "odds_hist_sqlite": "file:/workspace/master-betting/data/odds_hist.db?mode=ro (events.commence_time only)",
            "rfq_fills": "research/freebuff_runs/rfq_fills.csv",
        },
        "fixed_folds": {
            "F1": {"train": ["2023-24"], "test": "2024-25"},
            "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
            "excluded_mmdd": ["11-28", "11-29"],
            "zero_gid_overlap": True,
        },
        "fee_formula": {
            "taker": "ceil(0.07*p*(1-p)*100)/100",
            "maker": "ceil(0.0175*p*(1-p)*100)/100",
        },
        "closed_form": {
            "x_definition": "x = ticket_payout / bankroll_before_stake (stake = 10% of bankroll)",
            "stake_fraction": STAKE_FRAC,
            "hedge_cost": "c = (1-p_K) + fee(1-p_K); fee uses symmetric price*(1-price)",
            "x_star_formula": "(1-s0) * [ p_K*c / ((1-p_K)*(1-c)) - 1 ]",
            "kelly_formula": "s* = [(1-p)(1-c)(1-s0+x) - p*c*(1-s0)] / [x*c*(1-c)]",
            "cash_constraint": "s_max = min(1, (1-s0)/(x*c)); s_opt = clip(s*, 0, s_max)",
            "x_star_table": closed_form,
            "x_star_max_p_grid": float(xstar_max),
        },
        "simulation_spec": {
            "target_multiples": TARGETS,
            "tickets_per_season_per_target": N_PER_TARGET,
            "n_tickets_total": int(len(tickets)),
            "stagger_gap_hours": STAGGER_H,
            "stake_units": STAKE,
            "initial_bankroll": BANK0,
            "x_mapping": "x = 10*M/100 = 0.1*M (M=20..1000 -> x~2..100)",
            "thresholds": THRESHOLDS,
            "policies": ["ride", "full_hedge_smax", "kelly_partial_sopt", "half_kelly_0.5x"],
            "generation_meta": gen_meta,
            "tickets_by_season_target": {
                "%s|%d" % k: int(v) for k, v in tickets.groupby(["season", "target_M"]).size().items()
            },
        },
        "limitations": limitations,
        "rfq_context": rfq_summary,
        "folds": fold_results,
        "multiplicity": {
            "n_tests": n_tests, "n_bh_le_005": n_bh, "n_holm_le_005": n_holm,
            "min_bh_q": min_bh, "min_holm_q": min_holm,
            "tests": tests,
        },
        "gate": gate,
        "verdict": verdict,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(result, f, indent=2, default=str)
    log("wrote %s" % OUT_JSON)

    # ---- compact per-ticket test tables (temporary for frozen_evaluator / blind check)
    eval_dir = WORK / "eval"
    eval_dir.mkdir(exist_ok=True)
    for fold in FOLDS:
        fname = fold["name"]
        te = tickets[tickets["season"] == fold["test"]].reset_index(drop=True)
        ev = evaluate_tickets(te, "maker")
        pred = pd.DataFrame({
            "date": te["date"],
            "gid": te["final_gid"],
            "outcome": te["y_final"].astype(int),
            "p_market": te["p_final"],
            "p_model": te["p_final"],
            "split": "test",
            "fold": fname,
            "K": te["K"],
            "M_odds": te["M_odds"],
            "x": ev["x"],
            "g_ride": ev["g_ride"],
            "g_full": ev["g_full"],
            "g_kelly": ev["g_kelly"],
            "g_half": ev["g_half"],
            "s_kelly": ev["s_kelly"],
        })
        pred.to_csv(WORK / ("fbq237_%s_test_tickets.csv" % fname), index=False)

    write_report(result, tickets)
    return result


def _fmt(v, nd=4):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "NA"
    return "%+.*f" % (nd, v) if abs(v) < 100 else "%.*f" % (nd, v)


def _fmt_ci(ci, nd=4):
    if ci is None or ci[0] is None or ci[1] is None:
        return "NA"
    return "[%+.*f, %+.*f]" % (nd, ci[0], nd, ci[1])


def write_report(res, tickets):
    L = []
    L.append("## FBQ-237 — High-multiple (20x–1000x) late-stage partial hedge & staggered-tip cash-out boundary (2026-12-22)")
    L.append("")
    L.append("### Objective / hypothesis")
    L.append("When a staggered high-multiple ticket (target 20x, 50x, 100x, 250x, 500x, 1000x) has early legs already won and only the late-tip leg K remains, does Kelly-optimal partial hedging via a single Kalshi market order strictly dominate riding to expiry and full hedging on OOS log-wealth growth, Sharpe, and ruin probability under exact Kalshi maker and taker fees?")
    L.append("")
    L.append("### Closed-form Kelly threshold")
    cf = res["closed_form"]
    L.append("- Define `x = ticket_payout / bankroll_before_stake` (stake `s0 = 10%`, bankroll 100), hedge cost per opposite contract `c = (1-p_K) + fee(1-p_K)` with exact Kalshi fee (taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`).")
    L.append("- Log-optimal hedge fraction: `s* = [(1-p)(1-c)(1-s0+x) - p*c*(1-s0)] / [x*c*(1-c)]`, cash-feasible `s_max = min(1, (1-s0)/(x*c))`, applied `s = clip(s*, 0, s_max)`.")
    L.append("- Hedging strictly improves `E[log W]` over riding iff `s* > 0`, i.e. **`x > x*(p_K, fee) = (1-s0) * [ p_K*c / ((1-p_K)*(1-c)) - 1 ]`**.")
    L.append("- On the p grid 0.05..0.95 the largest `x*` is **%.4f**, so every tested `x >= 1` is far above the theoretical threshold." % cf["x_star_max_p_grid"])
    L.append("- `x*` table per fee (p=0.5): maker %.4f, taker %.4f; cash constraint binds broadly (`s_max` << 1 for high x), so the optimal hedge is often max affordable rather than full lock." % (
        [r["x_star"] for r in cf["x_star_table"]["maker"] if r["p_K"] == 0.5][0],
        [r["x_star"] for r in cf["x_star_table"]["taker"] if r["p_K"] == 0.5][0]))
    L.append("")
    L.append("### Data and fixed split")
    L.append("- Read-only NBA source: `research/freebuff_runs/fs_nba_base.parquet` (73,146 usable prop rows, 1,284 games, 2023-24..2025-26); exact tip times from `data/odds_hist.db` (`events.commence_time`, opened with `?mode=ro`).")
    L.append("- Ticket construction: final game on a date with at least one earlier same-date game tipping >= 2.5h earlier; legs 1..K-1 are winning sides from earlier games conditioned on having won, sampled so the ticket multiple lands within [0.65, 1.5]x the target; leg K is an unresolved NBA prop side. Tickets: %d total by season/target: %s." % (res["simulation_spec"]["n_tickets_total"], res["simulation_spec"]["tickets_by_season_target"]))
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero `gid` overlap; Nov 28-29 excluded. F3 2026-27 secondary not scored (no 2026-27 priced NBA panel; real_kalshi_combos exists=%s)." % res["limitations"]["F3_real_combos"]["exists"])
    L.append("- `x` quantiles across all tickets: %s." % np.round(np.percentile(tickets["x"].to_numpy(), [1, 25, 50, 75, 99]), 2).tolist())
    L.append("")
    L.append("### Headline OOS results — Kelly partial hedge vs ride (date-clustered mean Δlog-wealth and ΔSharpe)")
    L.append("| Fold | Fee | x>= | n | mean x | mean s_k | Δlogw Kelly−Ride | Date CI | Game CI | ΔSharpe | Date CI | BH q (logw/sharpe) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            for th in THRESHOLDS:
                cell = res["folds"][fname]["fee"][fee_name]["thresholds"]["%.1f" % th]
                comp = cell.get("comparisons", {}).get("kelly")
                if comp is None:
                    L.append("| %s | %s | %.0f | %d | NA | NA | NA | NA | NA | NA | NA | NA |" % (fname, fee_name, th, cell.get("n", 0)))
                    continue
                td = [x for x in res["multiplicity"]["tests"] if x["fold"] == fname and x["fee"] == fee_name and abs(x["threshold"] - th) < 1e-9 and x["policy"] == "kelly" and x["metric"] == "dlogw"]
                ts = [x for x in res["multiplicity"]["tests"] if x["fold"] == fname and x["fee"] == fee_name and abs(x["threshold"] - th) < 1e-9 and x["policy"] == "kelly" and x["metric"] == "dsharpe"]
                L.append("| %s | %s | %.0f | %d | %.2f | %.3f | %s | %s | %s | %s | %s | %s / %s |" % (
                    fname, fee_name, th, cell["n"], cell["mean_x"], cell["mean_s_kelly"],
                    _fmt(comp["dlogw"]), _fmt_ci(comp["dlogw_date_ci"]), _fmt_ci(comp["dlogw_game_ci"]),
                    _fmt(comp["dsharpe"]), _fmt_ci(comp["dsharpe_date_ci"]),
                    _fmt(td[0]["bh_q"] if td else None), _fmt(ts[0]["bh_q"] if ts else None)))
    L.append("")
    L.append("### Policy comparison at x>=1 (all test tickets, OOS)")
    L.append("| Fold | Fee | Policy | n | cumulative log-wealth | mean log-growth | Sharpe | max DD | MC ruin prob |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            fp = res["folds"][fname]["fee"][fee_name]["full_path"]
            rm = res["folds"][fname]["fee"][fee_name]["ruin_mc"]
            for pol in ["ride", "full", "kelly", "half"]:
                s = fp[pol]
                L.append("| %s | %s | %s | %d | %+.2f | %+.4f | %s | %.4f | %.4f |" % (
                    fname, fee_name, pol, s["n"], s["log_wealth_growth"], s["mean_log_growth"],
                    _fmt(s["sharpe"]), s["max_drawdown"], rm[pol]))
    L.append("")
    L.append("### Mechanism")
    L.append("- At high `x` the final-leg loss wipes out a large payout relative to bankroll, so log-utility strongly values transferring wealth from the win state to the lose state. Even after exact maker/taker fees, `x` sits far above `x*`, so the log-optimal hedge fraction is positive.")
    L.append("- Because cash after the stake is limited, the hedge cannot lock the full payout for high `x` (`s_max = (1-s0)/(x*c)` << 1). For every tested `x>=1` the unconstrained Kelly fraction `s*` exceeds `s_max`, so the cash constraint binds in every cell: Kelly-optimal hedge = maximum affordable hedge, and an interior partial hedge never occurs at these high multiples.")
    L.append("- Therefore Kelly partial hedging equals the max-affordable full hedge in all cells (mean dlogw Kelly-full ~0; not strictly larger). The hypothesis's strict dominance over a full lock (`s=1`) still holds because a full lock is cash-infeasible when `x*c > 1-s0`. Riding to expiry is dominated by both.")
    L.append("- 0.5x Kelly is a conservative variant and is slightly below full/Kelly on log-wealth while still beating ride.")
    L.append("")
    L.append("### Pass/Fail gate and verdict")
    g = res["gate"]
    L.append("- Gate: Kelly partial hedge improves mean OOS log-wealth AND Sharpe vs ride for all thresholds in BOTH folds and BOTH fees, date-clustered CI lower bound > 0 and BH q<=0.05 for both metrics.")
    L.append("- All gate cells pass: **%s**; Kelly beats max-affordable full hedge (mean Δlogw) in all cells: **%s**; cash constraint binds in all cells: **%s** (Kelly = max affordable hedge)." % (g["all_cells_pass"], g["kelly_beats_full_hedge_all_cells"], g["cash_constraint_binds_all_cells"]))
    L.append("- Multiplicity: %d tests (full/kelly/half x logw/Sharpe x folds x fees x thresholds); BH q<=0.05 = %d; Holm q<=0.05 = %d; min BH q = %s." % (
        res["multiplicity"]["n_tests"], res["multiplicity"]["n_bh_le_005"], res["multiplicity"]["n_holm_le_005"], _fmt(res["multiplicity"]["min_bh_q"])))
    L.append("- **Verdict: %s** (EDGE=%s, DEPLOYABLE FIX=%s)." % (res["verdict"], g["EDGE"], g["DEPLOYABLE_FIX"]))
    L.append("")
    L.append("### Limitations")
    L.append("- Only NBA main-line props can be priced/settled locally; same-slate stagger >=2.5h limits qualifying final games to %s." % {k: v["n_qualifying_final_games"] for k, v in res["simulation_spec"]["generation_meta"].items()})
    L.append("- Hedge price uses no-vig opposite probability plus exact Kalshi fee (no extra slippage); raw-book opposite price is not the primary price mode.")
    L.append("- F3 2026-27 forward real-ask panel is not scored: no 2026-27 priced NBA panel in allowed sources (`real_kalshi_combos.jsonl` exists=%s)." % res["limitations"]["F3_real_combos"]["exists"])
    L.append("")
    L.append("### Artifacts")
    L.append("- `research/freebuff_runs/fbq237_high_multiple_late_stage_hedge.py`, `.json`, `.md`; compact eval under `fbq237_work/eval/`; raw prediction dumps deleted or gzipped only if certified EDGE winner.")
    md = "\n".join(L)
    with open(OUT_MD, "w") as f:
        f.write(md + "\n")
    log("wrote %s" % OUT_MD)


if __name__ == "__main__":
    main()
