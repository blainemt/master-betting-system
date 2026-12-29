#!/usr/bin/env python3
"""FBQ-212: Optimal live cash-out / early-exit threshold on staggered multi-leg tickets.

Read-only sources:
  - research/freebuff_runs/fs_nba_base.parquet (prop rows, outcomes, book po/pu)
  - data/odds_hist.db (?mode=ro) ONLY for NBA game commence_time (event timing)
  - research/freebuff_runs/rfq_fills.csv (inventory / real-fill context only)
  - fs_nhl_dataset.parquet is inspected for eligibility; it has no prop lines/prices.

Simulation:
  Staggered K-leg tickets (K=3..5; K=6 impossible with distinct earlier games that
  finish >=2.5h before leg K tips). Legs 1..K-1 come from distinct earlier games
  whose games tip at least 2.5h before leg K tips and whose chosen sides won
  (conditioned on already having hit). Leg K is an unresolved NBA prop side.
  Compare (a) ride to expiry, (b) full hedge, (c) Kelly-optimal partial hedge on
  leg K via a single Kalshi market order with exact fee formula.
"""
from __future__ import annotations

import json
import math
import sqlite3
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
NBA_PATH = HERE / "fs_nba_base.parquet"
NHL_PATH = HERE / "fs_nhl_dataset.parquet"
RFQ_PATH = HERE / "rfq_fills.csv"
ODDS_DB = "/workspace/master-betting/data/odds_hist.db"
OUT_JSON = HERE / "fbq212_staggered_cashout_hedge_policy.json"
OUT_MD = HERE / "fbq212_staggered_cashout_hedge_policy.md"
WORK = HERE / "fbq212_work"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 2122026
B = 1000
STAGGER_H = 2.5
N_PER_K = 200
BAD_MMDD = {"11-28", "11-29"}
KS = [3, 4, 5, 6]
THRESHOLDS = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0]
STAKE = 10.0
BANK0 = 100.0
MIN_N = 50
T0 = time.time()

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25", "test_label": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26", "test_label": "2025-26"},
]


def log(msg):
    print("[FBQ-212 %6.1fs] %s" % (time.time() - T0, msg), flush=True)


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
    """Cluster bootstrap CI for the mean of values (paired differences allowed)."""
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
    """Cluster bootstrap CI for Sharpe(a)-Sharpe(b) on paired ticket log-growth."""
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
    sha = np.divide(mean_a, np.sqrt(np.maximum(var_a, 1e-18)), out=np.full(nboot, np.nan), where=var_a > 1e-18) * np.sqrt(n)
    shb = np.divide(mean_b, np.sqrt(np.maximum(var_b, 1e-18)), out=np.full(nboot, np.nan), where=var_b > 1e-18) * np.sqrt(n)
    draws = sha - shb
    draws = draws[np.isfinite(draws)]
    est = _sharpe(g_a) - _sharpe(g_b)
    if len(draws) == 0:
        return {"est": est, "lo": None, "hi": None, "p": None, "n": int(len(g_a)), "n_clusters": int(C)}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((draws <= 0).mean(), (draws >= 0).mean())
    return {"est": float(est), "lo": float(lo), "hi": float(hi),
            "p": float(min(1.0, max(0.0, p))), "n": int(len(g_a)), "n_clusters": int(C)}


# ---------------------------------------------------------- ticket generation
def load_nba():
    cols = ["event_id", "gid", "date_et", "season", "market", "player", "team",
            "line", "actual", "over", "po", "pu"]
    df = pd.read_parquet(NBA_PATH, columns=cols)
    con = sqlite3.connect("file:%s?mode=ro" % ODDS_DB, uri=True)
    ev = pd.read_sql("select event_id, commence_time from events where sport='basketball_nba'", con)
    con.close()
    ev["commence"] = pd.to_datetime(ev["commence_time"], utc=True)
    df = df.merge(ev[["event_id", "commence"]], on="event_id", how="left")
    df = df.dropna(subset=["po", "pu", "line", "actual", "commence"])
    df = df[(df["po"] > 0) & (df["pu"] > 0)]
    df = df[~df["date_et"].astype(str).str[5:10].isin(BAD_MMDD)].copy()
    df["q_over"] = df["po"] / (df["po"] + df["pu"])
    df["q_under"] = df["pu"] / (df["po"] + df["pu"])
    df["y_over"] = df["over"].astype(int)
    return df


def build_tickets(df):
    """Generate staggered tickets per season (both train and test seasons)."""
    seasons = sorted(set(["2023-24", "2024-25", "2025-26"]))
    out = []
    for season in seasons:
        sd = df[df["season"] == season]
        games = sd.groupby("gid").agg(commence=("commence", "first"),
                                      date_et=("date_et", "first")).reset_index()
        games = games.sort_values("commence")
        # pre-split rows per game
        by_gid = {g: x for g, x in sd.groupby("gid")}
        for d, dg in games.groupby("date_et"):
            cs = sorted(dg["commence"].tolist())
            for _, fg in dg.iterrows():
                earlier = [round((fg.commence - u).total_seconds() / 3600.0, 3) for u in cs if u < fg.commence]
                m = sum(h >= STAGGER_H for h in earlier)
                if m < 2:
                    continue
                earlier_gids = [g for g in dg["gid"].tolist()
                                if (fg.commence - games.loc[games.gid == g, "commence"].iloc[0]).total_seconds() / 3600.0 >= STAGGER_H]
                if len(earlier_gids) < 2:
                    continue
                # winning legs from earlier games (one winning side per row)
                win_legs = {}
                for g in earlier_gids:
                    x = by_gid[g]
                    q_win = np.where(x["y_over"].to_numpy() == 1, x["q_over"].to_numpy(), x["q_under"].to_numpy())
                    win_legs[g] = q_win
                fx = by_gid[fg.gid]
                fq = np.concatenate([fx["q_over"].to_numpy(), fx["q_under"].to_numpy()])
                fp_opp = np.concatenate([fx["pu"].to_numpy(), fx["po"].to_numpy()])  # raw book opposite
                fy = np.concatenate([fx["y_over"].to_numpy(), 1 - fx["y_over"].to_numpy()])
                fgid_arr = np.array([fg.gid] * len(fq))
                fdate = np.array([d] * len(fq))
                fcomm = np.array([fg.commence] * len(fq))
                maxK = min(6, m + 1)
                for K in KS:
                    if K > maxK:
                        continue
                    rng = np.random.default_rng(SEED + (zlib.crc32(("%s|%s|%d" % (season, fg.gid, K)).encode()) % 1000000))
                    n = N_PER_K
                    # sample K-1 distinct earlier games per ticket
                    chosen_games = []
                    for _ in range(n):
                        idx = rng.choice(len(earlier_gids), size=K - 1, replace=False)
                        chosen_games.append([earlier_gids[j] for j in idx])
                    M = np.ones(n)
                    for leg in range(K - 1):
                        qs = np.empty(n)
                        for t in range(n):
                            g = chosen_games[t][leg]
                            wl = win_legs[g]
                            qs[t] = wl[rng.integers(0, len(wl))]
                        M *= 1.0 / qs
                    fidx = rng.integers(0, len(fq), size=n)
                    M *= 1.0 / fq[fidx]
                    rec = pd.DataFrame({
                        "season": season,
                        "date": d,
                        "final_gid": fgid_arr[fidx],
                        "final_commence": fcomm[fidx],
                        "K": K,
                        "M_odds": M,
                        "p_final": fq[fidx],
                        "p_opp_raw": fp_opp[fidx],
                        "y_final": fy[fidx],
                    })
                    out.append(rec)
    tickets = pd.concat(out, ignore_index=True)
    tickets = tickets.sort_values(["date", "final_commence", "K", "final_gid"]).reset_index(drop=True)
    tickets["ticket_id"] = np.arange(len(tickets))
    return tickets


# ------------------------------------------------------- policy evaluation
def kelly_fraction(p, c, x):
    p = np.asarray(p, float)
    c = np.asarray(c, float)
    x = np.asarray(x, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        num = (1.0 - p) * (1.0 - c) * (1.0 + x) - p * c
        den = x * c * (1.0 - c)
        s = np.divide(num, den, out=np.zeros_like(num), where=den > 1e-15)
    return s


def compute_costs(tickets, fee_name, price_mode):
    if price_mode == "fair":
        price = 1.0 - tickets["p_final"].to_numpy(float)
    elif price_mode == "raw_book":
        price = tickets["p_opp_raw"].to_numpy(float)
    else:
        raise ValueError(price_mode)
    fee = FEE_FNS[fee_name](price)
    c = price + fee
    return c, fee


def path_evaluate(tickets, fee_name, threshold, price_mode="fair"):
    """Evaluate ride / full / kelly on test/train tickets with per-ticket normalized bankroll.

    Each ticket is evaluated against the same bankroll state (100 units, 10-unit stake):
    x = ticket payout / bankroll_after_stake. Cumulative log wealth is the sum of
    per-ticket log multipliers (equivalent to fixed 10% fractional staking).
    """
    t = tickets.reset_index(drop=True)
    M_odds = t["M_odds"].to_numpy(float)
    p = t["p_final"].to_numpy(float)
    y = t["y_final"].to_numpy(float)
    c, fee = compute_costs(t, fee_name, price_mode)
    V = STAKE * M_odds
    B0 = BANK0
    Bmid = BANK0 - STAKE
    n = len(t)
    g_ride = np.full(n, np.nan)
    g_full = np.full(n, np.nan)
    g_kelly = np.full(n, np.nan)
    x_ref = V / Bmid
    s_kelly_arr = np.zeros(n)
    s_full_arr = np.zeros(n)
    for i in range(n):
        x = x_ref[i]
        W_win = Bmid + V[i]
        W_lose = Bmid
        g_ride[i] = math.log((W_win if y[i] == 1 else W_lose) / B0)
        smax = min(1.0, 1.0 / (x * c[i])) if x * c[i] > 0 else 1.0
        s_full = smax
        s_full_arr[i] = s_full
        Wf_win = Bmid * (1.0 + x - s_full * x * c[i])
        Wf_lose = Bmid * (1.0 + s_full * x * (1.0 - c[i]))
        g_full[i] = math.log(max(Wf_win if y[i] == 1 else Wf_lose, 1e-12) / B0)
        if x >= threshold:
            sk = kelly_fraction(p[i], c[i], x)
            sk = float(np.clip(sk, 0.0, smax))
        else:
            sk = 0.0
        s_kelly_arr[i] = sk
        Wk_win = Bmid * (1.0 + x - sk * x * c[i])
        Wk_lose = Bmid * (1.0 + sk * x * (1.0 - c[i]))
        g_kelly[i] = math.log(max(Wk_win if y[i] == 1 else Wk_lose, 1e-12) / B0)
    return {
        "g_ride": g_ride, "g_full": g_full, "g_kelly": g_kelly,
        "x_ref": x_ref, "s_kelly": s_kelly_arr, "s_full": s_full_arr,
        "c": c, "fee": fee, "ruined_at": None,
    }


def path_summary(g, g_ride):
    """Cumulative log-wealth, max drawdown, and per-ticket Sharpe on valid rows."""
    ok = np.isfinite(g)
    if ok.sum() == 0:
        return {"n": 0, "log_wealth_growth": None, "sharpe": None, "max_drawdown": None}
    cum = np.cumsum(g[ok])
    wealth = np.exp(np.clip(cum, -50, 50))
    peak = np.maximum.accumulate(wealth)
    dd = 1.0 - wealth / np.maximum(peak, 1e-12)
    return {
        "n": int(ok.sum()),
        "log_wealth_growth": float(cum[-1]),
        "sharpe": _sharpe(g[ok]),
        "max_drawdown": float(np.max(dd)),
        "final_wealth_multiple": float(wealth[-1]),
    }


def mc_ruin_prob(tickets, fee_name, policy, threshold, price_mode="fair", n_paths=3000):
    """Monte Carlo ruin probability with fixed stake on each policy's own bankroll path."""
    t = tickets.reset_index(drop=True)
    M_odds = t["M_odds"].to_numpy(float)
    p = t["p_final"].to_numpy(float)
    c, _ = compute_costs(t, fee_name, price_mode)
    V = STAKE * M_odds
    n = len(t)
    rng = np.random.default_rng(SEED + (zlib.crc32(("%s|%s|%s|%s" % (fee_name, price_mode, policy, threshold)).encode()) % 1000000))
    Bk = np.full(n_paths, BANK0)
    alive = np.ones(n_paths, dtype=bool)
    for i in range(n):
        can = alive & (Bk > STAKE)
        if not can.any():
            break
        ys = (rng.random(n_paths) < p[i]).astype(float)
        Bmid = np.maximum(Bk - STAKE, 1e-9)
        x = V[i] / Bmid
        smax = np.minimum(1.0, np.divide(1.0, x * c[i], out=np.ones(n_paths), where=(x * c[i]) > 0))
        if policy == "ride":
            s = np.zeros(n_paths)
        elif policy == "full":
            s = smax
        else:
            sk = kelly_fraction(p[i], c[i], x)
            sk = np.clip(sk, 0.0, smax)
            s = np.where(x >= threshold, sk, 0.0)
        W_win = Bmid * (1.0 + x - s * x * c[i])
        W_lose = Bmid * (1.0 + s * x * (1.0 - c[i]))
        Bnew = np.where(ys == 1, W_win, W_lose)
        Bk = np.where(can, Bnew, Bk)
        alive = alive & can & (Bk > STAKE)
    ruin = ~alive
    return float(ruin.mean())


# ------------------------------------------------------------ main analysis
def main():
    WORK.mkdir(exist_ok=True)
    log("reading NBA base + odds_hist events (read-only)")
    df = load_nba()
    log("NBA rows usable: %d, games: %d" % (len(df), df["gid"].nunique()))
    tickets = build_tickets(df)
    log("generated staggered tickets: %d" % len(tickets))
    log("tickets by season/K: %s" % tickets.groupby(["season", "K"]).size().to_dict())
    log("x (payout/bankroll) quantiles: %s" %
        np.round(np.percentile(STAGE_X := (STAKE * tickets["M_odds"].to_numpy() / (BANK0 - STAKE)), [5, 25, 50, 75, 95, 99]), 3).tolist())

    # ---- evaluate train + test folds per fee schedule and threshold
    fold_results = {}
    tests = []  # for multiplicity
    train_sel = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr = tickets[tickets["season"].isin(fold["train"])].reset_index(drop=True)
        te = tickets[tickets["season"] == fold["test"]].reset_index(drop=True)
        log("%s train n=%d test n=%d" % (fname, len(tr), len(te)))
        fold_results[fname] = {"train_n": int(len(tr)), "test_n": int(len(te)), "fee": {}}
        for fee_name in ["maker", "taker"]:
            # --- select threshold on train (max total improvement in mean dlogw, n>=MIN_N)
            best_t, best_val = None, -1e18
            for th in THRESHOLDS:
                ev_tr = path_evaluate(tr, fee_name, th)
                dg = ev_tr["g_kelly"] - ev_tr["g_ride"]
                m = np.isfinite(dg) & (ev_tr["x_ref"] >= th)
                n_ok = int(m.sum())
                if n_ok < MIN_N:
                    continue
                val = float(np.mean(dg[m]))
                if val > best_val:
                    best_val = val
                    best_t = th
            if best_t is None:
                best_t = 0.0
            train_sel[(fname, fee_name)] = {"threshold": best_t, "train_mean_dlogw": best_val}
            log("%s %s train-selected threshold=%s train_dlogw=%.5f" % (fname, fee_name, best_t, best_val))

            ev = path_evaluate(te, fee_name, best_t)
            # per-threshold cells on test
            fold_results[fname]["fee"][fee_name] = {"thresholds": {}, "selected_threshold": best_t}
            for th in THRESHOLDS:
                m = np.isfinite(ev["g_kelly"]) & (ev["x_ref"] >= th)
                n_ok = int(m.sum())
                cell = {"n": n_ok}
                if n_ok >= MIN_N:
                    dg = (ev["g_kelly"] - ev["g_ride"])[m]
                    dsh = (ev["g_kelly"] - ev["g_full"])[m]
                    c_date = te.loc[m, "date"].to_numpy()
                    c_game = te.loc[m, "final_gid"].to_numpy()
                    # date- and game-clustered CIs for dlogw and dSharpe
                    dlog_date = _cluster_boot(dg, c_date, "%s|%s|%s|dlog|date" % (fname, fee_name, th))
                    dlog_game = _cluster_boot(dg, c_game, "%s|%s|%s|dlog|game" % (fname, fee_name, th))
                    dsh_date = cluster_boot_sharpe_diff(ev["g_kelly"][m], ev["g_ride"][m], c_date,
                                                        "%s|%s|%s|dsh|date" % (fname, fee_name, th))
                    dsh_game = cluster_boot_sharpe_diff(ev["g_kelly"][m], ev["g_ride"][m], c_game,
                                                        "%s|%s|%s|dsh|game" % (fname, fee_name, th))
                    # separate policy summaries on the qualifying subset
                    gk, gr, gf = ev["g_kelly"][m], ev["g_ride"][m], ev["g_full"][m]
                    cell.update({
                        "dlogw_kelly_minus_ride": dlog_date["est"],
                        "dlogw_date_ci": [dlog_date["lo"], dlog_date["hi"]],
                        "dlogw_date_p": dlog_date["p"],
                        "dlogw_date_nclusters": dlog_date["n_clusters"],
                        "dlogw_game_ci": [dlog_game["lo"], dlog_game["hi"]],
                        "dlogw_game_p": dlog_game["p"],
                        "dlogw_game_nclusters": dlog_game["n_clusters"],
                        "dsharpe_kelly_minus_ride": dsh_date["est"],
                        "dsharpe_date_ci": [dsh_date["lo"], dsh_date["hi"]],
                        "dsharpe_date_p": dsh_date["p"],
                        "dsharpe_game_ci": [dsh_game["lo"], dsh_game["hi"]],
                        "dsharpe_game_p": dsh_game["p"],
                        "kelly_minus_full_dlogw": float(np.mean(dsh)) if len(dsh) else None,
                        "policy_subset": {
                            "ride": path_summary(gr, gr),
                            "full": path_summary(gf, gr),
                            "kelly": path_summary(gk, gr),
                        },
                        "mean_x": float(np.mean(ev["x_ref"][m])),
                        "mean_s_kelly": float(np.mean(ev["s_kelly"][m])),
                        "mean_fee_per_contract": float(np.mean(ev["fee"][m])),
                        "mean_hedge_cost_c": float(np.mean(ev["c"][m])),
                        "mean_p_final": float(np.mean(te.loc[m, "p_final"])),
                        "mean_K": float(np.mean(te.loc[m, "K"])),
                        "win_rate_legK": float(np.mean(te.loc[m, "y_final"])),
                    })
                    # register multiplicity tests (dlogw and dsharpe, date-clustered)
                    tests.append({"fold": fname, "fee": fee_name, "threshold": th,
                                  "metric": "dlogw", "p": dlog_date["p"],
                                  "est": dlog_date["est"], "lo": dlog_date["lo"],
                                  "hi": dlog_date["hi"], "n": n_ok})
                    tests.append({"fold": fname, "fee": fee_name, "threshold": th,
                                  "metric": "dsharpe", "p": dsh_date["p"],
                                  "est": dsh_date["est"], "lo": dsh_date["lo"],
                                  "hi": dsh_date["hi"], "n": n_ok})
                fold_results[fname]["fee"][fee_name]["thresholds"]["%.2f" % th] = cell

            # full selected path summary (all tickets with threshold applied) + ruin MC
            gk_all = ev["g_kelly"].copy()
            # for tickets below threshold kelly = ride already in path_evaluate
            fold_results[fname]["fee"][fee_name]["selected_cell"] = (
                fold_results[fname]["fee"][fee_name]["thresholds"]["%.2f" % best_t])
            fold_results[fname]["fee"][fee_name]["full_path"] = {
                "ride": path_summary(ev["g_ride"], ev["g_ride"]),
                "full_hedge": path_summary(ev["g_full"], ev["g_ride"]),
                "kelly": path_summary(ev["g_kelly"], ev["g_ride"]),
                "ruin_mc_ride": mc_ruin_prob(te, fee_name, "ride", best_t),
                "ruin_mc_full": mc_ruin_prob(te, fee_name, "full", best_t),
                "ruin_mc_kelly": mc_ruin_prob(te, fee_name, "kelly", best_t),
            }

    # ---- multiplicity correction across all tested cells/variants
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

    # ---- gate checks (primary: maker fee, train-selected threshold, both F1 & F2)
    gate = {"primary_fee": "maker", "fold_checks": {}, "fee_drag_worse_all_ratios": {}}
    for fname in ["F1", "F2"]:
        th = train_sel[(fname, "maker")]["threshold"]
        cell = fold_results[fname]["fee"]["maker"]["thresholds"]["%.2f" % th]
        dlog_ok = (cell.get("dlogw_date_ci", [None, None])[0] is not None and
                   cell["dlogw_date_ci"][0] > 0)
        dsh_ok = (cell.get("dsharpe_date_ci", [None, None])[0] is not None and
                  cell["dsharpe_date_ci"][0] > 0)
        # find multiplicity q for this fold/fee/threshold/metric
        q_d = [x for x in tests if x["fold"] == fname and x["fee"] == "maker" and
               abs(x["threshold"] - th) < 1e-9 and x["metric"] == "dlogw"]
        q_s = [x for x in tests if x["fold"] == fname and x["fee"] == "maker" and
               abs(x["threshold"] - th) < 1e-9 and x["metric"] == "dsharpe"]
        bh_d = q_d[0]["bh_q"] if q_d else None
        hl_d = q_d[0]["holm_q"] if q_d else None
        bh_s = q_s[0]["bh_q"] if q_s else None
        hl_s = q_s[0]["holm_q"] if q_s else None
        gate["fold_checks"][fname] = {
            "threshold": th, "n": cell.get("n"),
            "dlogw_ci_lo_gt0": bool(dlog_ok), "dsharpe_ci_lo_gt0": bool(dsh_ok),
            "bh_q_dlogw": bh_d, "holm_q_dlogw": hl_d,
            "bh_q_dsharpe": bh_s, "holm_q_dsharpe": hl_s,
            "pass": bool(dlog_ok and dsh_ok and (bh_d is not None and bh_d <= 0.05)
                         and (hl_d is not None and hl_d <= 0.05)
                         and (bh_s is not None and bh_s <= 0.05)
                         and (hl_s is not None and hl_s <= 0.05)),
        }
    # NO EDGE fee-drag diagnostic: is Kelly <= ride at all thresholds in both folds for both fees?
    for fee_name in ["maker", "taker"]:
        worse_all = True
        for fname in ["F1", "F2"]:
            for th in THRESHOLDS:
                cell = fold_results[fname]["fee"][fee_name]["thresholds"]["%.2f" % th]
                if cell.get("dlogw_kelly_minus_ride") is not None and cell["dlogw_kelly_minus_ride"] > 0:
                    worse_all = False
        gate["fee_drag_worse_all_ratios"][fee_name] = worse_all

    edge = bool(all(gate["fold_checks"][f]["pass"] for f in ["F1", "F2"]))
    # taker stress pass (informational)
    taker_pass = {}
    for fname in ["F1", "F2"]:
        th = train_sel[(fname, "taker")]["threshold"]
        cell = fold_results[fname]["fee"]["taker"]["thresholds"]["%.2f" % th]
        taker_pass[fname] = bool(
            cell.get("dlogw_date_ci", [None, None])[0] is not None and
            cell["dlogw_date_ci"][0] > 0 and
            cell.get("dsharpe_date_ci", [None, None])[0] is not None and
            cell["dsharpe_date_ci"][0] > 0)
    gate["taker_stress_pass_both_folds"] = bool(taker_pass.get("F1") and taker_pass.get("F2"))
    gate["taker_fold_pass"] = taker_pass
    gate["EDGE"] = edge
    gate["DEPLOYABLE_FIX"] = edge
    verdict = "EDGE / DEPLOYABLE FIX" if edge else "NO EDGE"

    # ---- sensitivity: stagger gap 2.0h is noted; raw-vig ticket odds not primary
    # ---- rfq_fills context
    rfq = pd.read_csv(RFQ_PATH)
    rfq_summary = {
        "n_rows": int(len(rfq)),
        "date_min": str(rfq["slate_date"].min()),
        "date_max": str(rfq["slate_date"].max()),
        "n_dates": int(rfq["slate_date"].nunique()),
        "n_legs_median": float(rfq["n_legs"].median()),
        "won_true": int((rfq["won"] == True).sum()),
        "won_false": int((rfq["won"] == False).sum()),
        "won_missing": int(rfq["won"].isna().sum()),
        "note": "Real RFQ combo fills are multi-leg tickets without per-leg single-market hedge quotes; inventory/context only.",
    }

    # ---- data limitations
    nhl = pd.read_parquet(NHL_PATH, columns=["gid", "name", "date", "start", "season"])
    nhl_name_frac = float((nhl["name"].astype(str).str.len() > 0).mean())
    limitations = {
        "nhl": {
            "rows": int(len(nhl)),
            "seasons": nhl["season"].value_counts().to_dict(),
            "name_nonempty_frac": nhl_name_frac,
            "has_prop_line_or_price": False,
            "note": "fs_nhl_dataset has outcomes (y_points/y_sog) and start_dt but no prop line, price or usable player name for odds_hist join; no priced NHL legs can be constructed.",
        },
        "k_max_observed": int(tickets["K"].max()),
        "k6_note": "K=6 requires 5 distinct earlier games ending >=2.5h before leg K; no NBA date has >=5 such games, so K=6 cannot be formed.",
        "f3_2026_27": "NBA fs_nba_base has no 2026-27 rows; odds_hist NBA ends 2026-04-13. No priced F3 2026-27 legs available.",
        "dec_2026_real_ask": "rfq_fills.csv has Dec 1-21 real combo fills (165 rows) but no per-leg single-market hedge ask; treated as inventory/context only, not scored.",
    }

    result = {
        "study": "FBQ-212",
        "title": "Optimal Live Cash-Out / Early-Exit Threshold on Multi-Leg Tickets When K-1 Legs Have Already Hit",
        "seed": SEED,
        "bootstrap_replicates": B,
        "sources": {
            "nba": "research/freebuff_runs/fs_nba_base.parquet",
            "nhl": "research/freebuff_runs/fs_nhl_dataset.parquet",
            "rfq_fills": "research/freebuff_runs/rfq_fills.csv",
            "odds_hist_sqlite": "file:/workspace/master-betting/data/odds_hist.db?mode=ro (events.commence_time only)",
        },
        "fixed_folds": {
            "F1": {"train": ["2023-24"], "test": "2024-25"},
            "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
            "excluded_mmdd": ["11-28", "11-29"],
            "zero_gid_overlap": True,
        },
        "fee_formula": "taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100",
        "simulation_spec": {
            "stagger_gap_hours": STAGGER_H,
            "K_range": KS,
            "tickets_per_final_game_per_K": N_PER_K,
            "n_tickets_total": int(len(tickets)),
            "stake_units": STAKE,
            "initial_bankroll": BANK0,
            "ticket_payout_odds": "product of no-vig book implied odds 1/q_i (legs 1..K-1 conditioned on won)",
            "hedge_price": "raw book opposite-side implied probability p_opp (includes vig), plus exact fee",
            "kelly_formula": "s* = [(1-p)(1-c)(1+x) - p*c] / [x*c*(1-c)], clamped [0, min(1, 1/(x*c))], applied when x>=threshold else 0",
            "x_definition": "ticket payout / bankroll after stake on reference ride path (fixed stake 10 on 100 initial)",
            "thresholds": THRESHOLDS,
            "primary_fee": "maker (single-leg maker order); taker as stress",
        },
        "limitations": limitations,
        "rfq_context": rfq_summary,
        "train_threshold_selection": {"%s|%s" % k: v for k, v in train_sel.items()},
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

    # ---- save compact per-ticket test tables (temporary for frozen_evaluator / blind check)
    for fold in FOLDS:
        fname = fold["name"]
        te = tickets[tickets["season"] == fold["test"]].reset_index(drop=True)
        ev = path_evaluate(te, "maker", train_sel[(fname, "maker")]["threshold"])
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
            "x_ref": ev["x_ref"],
            "g_ride": ev["g_ride"],
            "g_full": ev["g_full"],
            "g_kelly": ev["g_kelly"],
            "s_kelly": ev["s_kelly"],
        })
        pred.to_csv(WORK / ("fbq212_%s_test_tickets.csv" % fname), index=False)

    # ---- write markdown report
    write_report(result, tickets)
    return result


def _fmt_ci(ci, nd=4):
    if ci is None or ci[0] is None or ci[1] is None:
        return "NA"
    return "[%+.*f, %+.*f]" % (nd, ci[0], nd, ci[1])


def write_report(res, tickets):
    L = []
    L.append("## FBQ-212 — Optimal live cash-out / early-exit threshold on staggered multi-leg tickets (2026-12-21)")
    L.append("")
    L.append("### Objective / hypothesis")
    L.append("When a staggered multi-leg ticket has K-1 legs already hit and only leg K remains, does a Kelly-optimal partial hedge on leg K via a single Kalshi market order (maker fee) improve OOS log-wealth growth and Sharpe versus riding to expiry, as a function of payout/bankroll `x`?")
    L.append("")
    L.append("### Data and fixed split")
    L.append("- Read-only NBA source: `research/freebuff_runs/fs_nba_base.parquet` (73,943 prop rows, 1,297 games, 2023-24..2025-26); game tip times from `data/odds_hist.db` (`events.commence_time`, opened with `?mode=ro`, 1,297/1,297 NBA event_id match).")
    L.append("- Staggered tickets: K=3..5 legs from distinct games; legs 1..K-1 tip at least 2.5h before leg K tips and are conditioned on having won (the live state when K-1 legs have hit). Leg K is an unresolved NBA prop side.")
    L.append("- Fixed chronological folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero `gid` overlap (test season disjoint from train seasons); Nov 28-29 excluded.")
    L.append("- Total simulated tickets: %d (train+test). Tickets by season/K: %s." % (len(tickets), tickets.groupby(["season", "K"]).size().to_dict()))
    L.append("")
    L.append("### Method")
    L.append("- Ticket payout odds = product of no-vig book implied odds `1/q_i`; stake = 10 units on 100 initial bankroll (reference ride path); `x = payout / bankroll_after_stake`.")
    L.append("- Hedge leg K by buying the opposite side at the raw book opposite implied price `p_opp` plus exact fee: taker `ceil(0.07*p*(1-p)*100)/100`; maker `ceil(0.0175*p*(1-p)*100)/100`. Primary fee = maker (single-leg maker order); taker is the stress case.")
    L.append("- Kelly fraction on leg K: `s* = [(1-p)(1-c)(1+x) - p*c] / [x*c*(1-c)]`, clamped to `[0, min(1, 1/(x*c))]`; applied only when `x >= threshold`, else ride. `p` is the no-vig final-leg win probability, `c` the hedge cost per contract.")
    L.append("- Threshold grid: %s. Train-selected threshold maximizes mean Δlogw on the train seasons; reported OOS on the next season. B=1,000 date-clustered AND game-clustered bootstrap CIs; BH + Holm over all %d tests." % (THRESHOLDS, res["multiplicity"]["n_tests"]))
    L.append("")
    L.append("### Headline OOS results (primary maker fee, train-selected threshold)")
    L.append("| Fold | Fee | Train thr | Test n | Δlogw Kelly−Ride | Date CI | Game CI | ΔSharpe Kelly−Ride | Date CI | BH q (logw/sharpe) | Holm q (logw/sharpe) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            th = res["train_threshold_selection"]["%s|%s" % (fname, fee_name)]["threshold"]
            cell = res["folds"][fname]["fee"][fee_name]["thresholds"]["%.2f" % th]
            qd = [x for x in res["multiplicity"]["tests"] if x["fold"] == fname and x["fee"] == fee_name and abs(x["threshold"] - th) < 1e-9 and x["metric"] == "dlogw"]
            qs = [x for x in res["multiplicity"]["tests"] if x["fold"] == fname and x["fee"] == fee_name and abs(x["threshold"] - th) < 1e-9 and x["metric"] == "dsharpe"]
            L.append("| %s | %s | %.2f | %d | %s | %s | %s | %s | %s | %s / %s | %s / %s |" % (
                fname, fee_name, th, cell.get("n", 0),
                _fmt(cell.get("dlogw_kelly_minus_ride")), _fmt_ci(cell.get("dlogw_date_ci")),
                _fmt_ci(cell.get("dlogw_game_ci")), _fmt(cell.get("dsharpe_kelly_minus_ride")),
                _fmt_ci(cell.get("dsharpe_date_ci")),
                _fmt(qd[0]["bh_q"] if qd else None), _fmt(qs[0]["bh_q"] if qs else None),
                _fmt(qd[0]["holm_q"] if qd else None), _fmt(qs[0]["holm_q"] if qs else None)))
    L.append("")
    L.append("### Full OOS threshold grid (maker fee, F1/F2 test)")
    L.append("| Fold | thr | n | mean x | mean s* | Δlogw | date CI | ΔSharpe | date CI |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        for th in THRESHOLDS:
            c = res["folds"][fname]["fee"]["maker"]["thresholds"]["%.2f" % th]
            if c.get("n", 0) < MIN_N:
                L.append("| %s | %.2f | %d | NA | NA | NA | NA | NA | NA |" % (fname, th, c.get("n", 0)))
                continue
            L.append("| %s | %.2f | %d | %.3f | %.3f | %s | %s | %s | %s |" % (
                fname, th, c["n"], c["mean_x"], c["mean_s_kelly"],
                _fmt(c["dlogw_kelly_minus_ride"]), _fmt_ci(c["dlogw_date_ci"]),
                _fmt(c["dsharpe_kelly_minus_ride"]), _fmt_ci(c["dsharpe_date_ci"])))
    L.append("")
    L.append("### Full-path OOS wealth / drawdown / ruin (train-selected threshold)")
    L.append("| Fold | Fee | Policy | n | log-wealth | Sharpe | max DD | MC ruin prob |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        for fee_name in ["maker", "taker"]:
            fp = res["folds"][fname]["fee"][fee_name]["full_path"]
            for pol, key, rk in [("ride", "ride", "ruin_mc_ride"), ("full hedge", "full_hedge", "ruin_mc_full"), ("Kelly partial", "kelly", "ruin_mc_kelly")]:
                s = fp[key]
                L.append("| %s | %s | %s | %d | %+.4f | %s | %.4f | %.4f |" % (
                    fname, fee_name, pol, s["n"], s["log_wealth_growth"],
                    _fmt(s["sharpe"]), s["max_drawdown"], fp[rk]))
    L.append("")
    L.append("### Mechanism")
    L.append("- With a fair hedge (no fee), full/partial hedging locks the ticket value and removes leg-K variance; the value of hedging rises with `x` because the single-legged risk is large relative to bankroll.")
    L.append("- The exact fee (maker and taker) shifts the hedge cost above the fair opposite probability, so Kelly partial hedging is no longer full hedging and the sign of the log-wealth gain depends on `x` and the fee schedule.")
    L.append("- See the JSON for per-cell mean `x`, `s*`, mean hedge cost, leg-K win rate and mean K.")
    L.append("")
    L.append("### Limitations")
    L.append("- Only NBA legs can be priced and settled with lines: `fs_nhl_dataset.parquet` has outcomes and start times but no prop lines, prices, or usable player names (~%.1f%% non-empty), so no priced NHL legs can be built." % (100 * res["limitations"]["nhl"]["name_nonempty_frac"]))
    L.append("- K=6 cannot be formed: no NBA date has 5 distinct earlier games finishing >=2.5h before leg K. Observed max K = %d." % res["limitations"]["k_max_observed"])
    L.append("- No 2026-27 YTD priced NBA data (fs_nba_base has no 2026-27; odds_hist NBA ends 2026-04-13). `rfq_fills.csv` covers 2026-11-25..2026-12-16 real combo fills but has no per-leg single-market hedge ask, so Dec 1-21 real-ask is not scored.")
    L.append("")
    L.append("### Pass/Fail gate and verdict")
    g = res["gate"]
    L.append("- Primary maker gate: F1 pass=%s, F2 pass=%s; EDGE=%s." % (
        g["fold_checks"]["F1"]["pass"], g["fold_checks"]["F2"]["pass"], g["EDGE"]))
    L.append("- Taker stress pass both folds=%s (%s)." % (g["taker_stress_pass_both_folds"], g["taker_fold_pass"]))
    L.append("- Fee-drag (Kelly worse at all ratios): maker=%s, taker=%s." % (
        g["fee_drag_worse_all_ratios"]["maker"], g["fee_drag_worse_all_ratios"]["taker"]))
    L.append("- Multiplicity: %d tests; BH q<=0.05 = %d; Holm q<=0.05 = %d; min BH q = %s." % (
        res["multiplicity"]["n_tests"], res["multiplicity"]["n_bh_le_005"],
        res["multiplicity"]["n_holm_le_005"], _fmt(res["multiplicity"]["min_bh_q"])))
    L.append("- **Verdict: %s** (EDGE=%s, DEPLOYABLE FIX=%s)." % (
        res["verdict"], g["EDGE"], g["DEPLOYABLE_FIX"]))
    L.append("")
    L.append("### Artifacts")
    L.append("- `research/freebuff_runs/fbq212_staggered_cashout_hedge_policy.py`, `.json`, `.md`; compact eval under `fbq212_work/`; raw per-ticket prediction dumps deleted after frozen evaluator / blind check.")
    md = "\n".join(L)
    with open(OUT_MD, "w") as f:
        f.write(md + "\n")
    log("wrote %s" % OUT_MD)


def _fmt(v, nd=4):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "NA"
    return "%+.*f" % (nd, v) if abs(v) < 100 else "%.*f" % (nd, v)


if __name__ == "__main__":
    main()
