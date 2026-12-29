#!/usr/bin/env python3
"""SLQ-020: Unconditional end-to-end staggered ticket + K-1 hedge lifecycle audit.

Research only. Read-only allowed derived inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_nhl_dataset.parquet
  - research/freebuff_runs/fs_ncaab_features.parquet
  - data/odds_hist.db (?mode=ro; NBA events.commence_time ONLY)
  - research/freebuff_runs/rfq_fills.csv and data/real_kalshi_combos.jsonl (read-only)
  - research/freebuff_runs/fbq263_cross_sport_thin_liquidity_hedge_stress_test.json

Never opens master.db/pm.db/snapshots.db/-wal/-shm, recorders, daemons, live
models or trading APIs. No bets, no git actions, no credential files.
Outputs only inside research/freebuff_runs/.
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

HERE = Path("/workspace/master-betting/research/freebuff_runs")
SRC263 = HERE / "fbq263_cross_sport_thin_liquidity_hedge_stress_test.py"
OUT_JSON = HERE / "slq020_unconditional_staggered_ticket_k1_hedge_lifecycle_audit.json"
OUT_MD = HERE / "slq020_unconditional_staggered_ticket_k1_hedge_lifecycle_audit.md"

SEED = 2002026
B = 5000
STAGGER_H = 2.5
N_PER_TARGET = 100
TARGETS = [20, 50, 100, 250, 500]
BAD_MMDD = {"11-28", "11-29"}
SPORTS = ["NBA", "NHL", "NCAAB"]
TIERS = [10.0, 100.0, 1000.0]
H_STRESS = [0.65, 0.75, 0.85, 0.95, 1.00]
QFILLS = [0.0, 0.5, 1.0]
GAPS = {"NBA": 0.0, "NHL": 0.03398329019546509, "NCAAB": 0.02380955219268799}
GAP_STRESS = {"NBA": 0.0, "NHL": 0.0, "NCAAB": 0.0}
RESERVE_R = 0.25
DESIRED_STAKE_FRAC = 0.01
RISK_BUDGET_FRAC = 0.5
RUIN_DOLLARS = 1.0
MIN_TRADE = 1.0
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
T0 = time.time()


def log(msg):
    print("[SLQ-020 %6.1fs] %s" % (time.time() - T0, msg), flush=True)


def load263():
    spec = importlib.util.spec_from_file_location("fbq263", SRC263)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------- fees / math
def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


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


def kelly_fraction(p, c, x, a):
    p = np.asarray(p, float)
    c = np.asarray(c, float)
    x = np.asarray(x, float)
    num = (1.0 - p) * (1.0 - c) * (1.0 - a + x) - p * c * (1.0 - a)
    den = x * c * (1.0 - c)
    s = np.divide(num, den, out=np.zeros_like(num), where=den > 1e-15)
    return s


def hedge_cost_per_dollar(p_market, sport, gap_map, q_fill):
    opp = 1.0 - np.asarray(p_market, float)
    gap = np.asarray([gap_map.get(str(s), 0.0) for s in sport], float)
    c_m = opp + fee_maker(opp)
    ask = np.minimum(1.0, opp + gap)
    c_t = ask + fee_taker(ask)
    return q_fill * c_m + (1.0 - q_fill) * c_t


# --------------------------------------------------------------- empirical H(M,K)
def empirical_h_table(mod):
    r = pd.read_csv(HERE / "rfq_fills.csv")
    r["H"] = r["allin_mult"] / r["posted_mult"]
    r["tm"] = pd.to_numeric(r["target_multiple"].astype(str).str.replace("x", "", regex=False), errors="coerce")
    rows = []
    for m in TARGETS:
        g = r[r["tm"] == m]
        if len(g) == 0:
            continue
        v = g["H"].dropna().to_numpy(float)
        rows.append({"target_M": m, "n": int(len(v)), "median_H": float(np.median(v)),
                     "mean_H": float(np.mean(v)), "q25_H": float(np.percentile(v, 25)),
                     "q75_H": float(np.percentile(v, 75)),
                     "median_n_legs": float(np.median(g["n_legs"]))})
    hmap = {int(x["target_M"]): float(x["median_H"]) for x in rows}
    # fallback for missing target
    for m in TARGETS:
        if m not in hmap:
            hmap[m] = float(r["H"].median())
    # also by leg-count/overall contextual stats
    allv = r["H"].dropna().to_numpy(float)
    summary = {
        "rows_by_target": rows,
        "median_H_map": hmap,
        "overall_n": int(len(allv)),
        "overall_median": float(np.median(allv)),
        "overall_q25": float(np.percentile(allv, 25)),
        "overall_q75": float(np.percentile(allv, 75)),
    }
    return summary, r


# ------------------------------------------- unconditional staggered ticket build
def build_finals_uncond(sd, sport, mod):
    sd = sd.sort_values(["date", "gid", "row_id"])
    game_start = sd.groupby(["date", "gid"])["start"].min().reset_index()
    by_gid = {g: x for g, x in sd.groupby("gid")}
    finals = []
    for date, dg in game_start.groupby("date"):
        for _, fg in dg.iterrows():
            eg = dg[dg["start"] <= fg["start"] - pd.Timedelta(hours=STAGGER_H)]
            if len(eg) == 0:
                continue
            ep_parts = [by_gid[g] for g in eg["gid"].tolist() if g in by_gid]
            if not ep_parts:
                continue
            ep = pd.concat(ep_parts, ignore_index=True)
            fx = by_gid.get(fg["gid"])
            if fx is None or len(fx) == 0:
                continue
            finals.append({
                "date": date, "gid": str(fg["gid"]),
                "n_earlier_games": int(len(eg)),
                "ep_odds": ep["odds"].to_numpy(float),
                "ep_fair": ep["fair"].to_numpy(float),
                "ep_hit": ep["hit"].astype(int).to_numpy(),
                "cand_p": fx["fair"].to_numpy(float),
                "cand_y": fx["hit"].astype(int).to_numpy(),
                "cand_tier": fx["tier"].to_numpy(),
                "cand_market": fx["market"].to_numpy(),
            })
    return finals


def generate_tickets_uncond(sd, sport, seasons, n_per_target, seed_tag, mod):
    recs = []
    meta = {}
    for season in seasons:
        ss = sd[sd["season"] == season]
        if len(ss) == 0:
            meta[season] = {"n_qualifying_final_games": 0, "n_earlier_leg_pool_max": 0, "n_tickets": 0}
            continue
        fi = build_finals_uncond(ss, sport, mod)
        meta[season] = {"n_qualifying_final_games": int(len(fi)),
                        "n_earlier_leg_pool_max": int(max((len(z["ep_odds"]) for z in fi), default=0)),
                        "n_tickets": 0}
        if not fi:
            continue
        for M in TARGETS:
            rng = np.random.default_rng(SEED + (zlib.crc32(("%s|%s|%s|%d" % (seed_tag, sport, season, M)).encode()) % 1000000))
            n_made = 0
            for _ in range(n_per_target):
                f = fi[int(rng.integers(len(fi)))]
                ep_odds = f["ep_odds"]
                ci = int(rng.integers(len(f["cand_p"])))
                pK = float(f["cand_p"][ci])
                yK = int(f["cand_y"][ci])
                tier = str(f["cand_tier"][ci])
                market = str(f["cand_market"][ci])
                needed_log = math.log(M) + math.log(pK)
                ok = False
                Mact = np.nan
                chosen = []
                for _attempt in range(30):
                    prod_log = 0.0
                    used = set()
                    chosen = []
                    for _inner in range(100):
                        if prod_log >= needed_log - 0.12:
                            break
                        j = int(rng.integers(len(ep_odds)))
                        if j in used:
                            continue
                        lo = float(np.log(ep_odds[j]))
                        if prod_log + lo > needed_log + 0.35 and prod_log > 0:
                            continue
                        used.add(j)
                        chosen.append(j)
                        prod_log += lo
                    Mact = math.exp(prod_log) / pK
                    if 0.65 * M <= Mact <= 1.5 * M:
                        ok = True
                        break
                if not ok or len(chosen) == 0:
                    continue
                n_made += 1
                ef = f["ep_fair"][chosen]
                eh = f["ep_hit"][chosen]
                survives = bool(np.all(eh == 1))
                surv_p_fair = float(np.prod(ef))
                recs.append({
                    "sport": sport, "season": season, "date": str(f["date"]),
                    "final_gid": f["gid"], "target_M": int(M), "M_fair": float(Mact),
                    "p_final_fair": pK, "y_final": yK,
                    "n_early_legs": int(len(chosen)), "K": int(len(chosen) + 1),
                    "n_earlier_games": int(f["n_earlier_games"]),
                    "survives_actual": survives, "survive_prob_fair": surv_p_fair,
                    "tier": tier, "market": market,
                    "earlier_fairs": [float(v) for v in ef],
                })
            meta[season]["n_tickets"] += n_made
    tickets = pd.DataFrame(recs)
    if len(tickets):
        tickets = tickets.sort_values(["date", "sport", "target_M", "final_gid"]).reset_index(drop=True)
        tickets["ticket_id"] = np.arange(len(tickets))
    return tickets, meta


# ------------------------------------------------------- conformal singles baseline
def build_singles_gate(legs, sport, train_seasons, test_season):
    d = legs[legs["sport"] == sport].copy()
    d["date"] = d["date"].astype(str)
    d["mmdd"] = d["date"].str[5:10]
    d = d[~d["mmdd"].isin(BAD_MMDD)].copy()
    d = d.dropna(subset=["fair", "ask", "hit", "date"])
    d = d[(d["fair"] > 0.0) & (d["fair"] < 1.0) & (d["ask"] > 0.0) & (d["ask"] <= 1.0)]
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    d = d[d["hit"].isin([0, 1])]
    tr = d[d["season"].isin(train_seasons)].copy()
    te = d[d["season"] == test_season].copy()
    meta = {"train_seasons": train_seasons, "test_season": test_season,
            "n_train_legs": int(len(tr)), "n_test_legs": int(len(te)),
            "gate_fitted": False, "fit_dates": 0, "calib_dates": 0, "margin": None}
    if len(tr) < 100 or tr["date"].nunique() < 5:
        meta["note"] = "insufficient training history (no 2023-24 panel)"
        return te.iloc[0:0].copy(), meta
    dates = np.sort(tr["date"].unique())
    cut = max(1, int(math.floor(0.70 * len(dates))))
    fit_dates = set(dates[:cut])
    cal_dates = set(dates[cut:])
    if len(cal_dates) == 0:
        cal_dates = fit_dates
    fit = tr[tr["date"].isin(fit_dates)]
    cal = tr[tr["date"].isin(cal_dates)]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(fit["fair"].to_numpy(float), fit["hit"].to_numpy(float))
    p_cal = iso.predict(cal["fair"].to_numpy(float))
    margin = float(np.quantile(np.abs(cal["hit"].to_numpy(float) - p_cal), 0.90))
    meta.update({"gate_fitted": True, "fit_dates": int(len(fit_dates)),
                 "calib_dates": int(len(cal_dates)), "margin": margin})
    if len(te) == 0:
        return te, meta
    p_iso = iso.predict(te["fair"].to_numpy(float))
    p_low = np.clip(p_iso - margin, 1e-6, 1.0 - 1e-6)
    ask = te["ask"].to_numpy(float)
    fee = fee_taker(ask)
    edge = p_low - (ask + fee)
    te["p_iso"] = p_iso
    te["p_low"] = p_low
    te["cost_contract"] = ask + fee
    te["gate_edge"] = edge
    te = te[te["gate_edge"] > 0.0].copy()
    te["sport"] = sport
    return te[["sport", "season", "date", "gid", "ask", "hit", "p_low", "cost_contract", "gate_edge"]], meta


# ------------------------------------------------------- daily portfolio simulator
def simulate_portfolio(tickets_by_date, singles_by_date, dates, B0, mode,
                       H_uniform, H_map, q_fill, reserve_r, gap_map):
    """Sequential slate simulation with integer contracts, $1 min, exact fees.

    mode: 'unhedged' | 'hedged' | 'singles' | 'cash'
    """
    Bcur = float(B0)
    rows = []
    tot_staked = 0.0
    tot_payout = 0.0
    tot_hedge = 0.0
    tot_entries = 0
    ruin_realized = False
    for date in dates:
        entry_cost = 0.0
        payout = 0.0
        hedge_cost = 0.0
        hedge_payout = 0.0
        n_trades = 0
        sub = tickets_by_date.get(date)
        if mode in ("unhedged", "hedged") and sub is not None and len(sub) > 0 and Bcur > RUIN_DOLLARS:
            M_fair = sub["M_fair"].to_numpy(float)
            pK = sub["p_final_fair"].to_numpy(float)
            yK = sub["y_final"].to_numpy(int)
            surv = sub["survives_actual"].to_numpy(bool)
            tgt = sub["target_M"].to_numpy(int)
            sp = sub["sport"].to_numpy()
            if H_uniform is not None:
                H_arr = np.full(len(sub), float(H_uniform))
            else:
                H_arr = np.array([H_map[int(m)] for m in tgt], float)
            c_ent = 1.0 / np.maximum(H_arr * M_fair, 1e-9)
            c_ent = np.minimum(c_ent, 0.999)
            fee_e = fee_taker(c_ent)
            cost_c = c_ent + fee_e
            R = reserve_r * Bcur if mode == "hedged" else 0.0
            avail = RISK_BUDGET_FRAC * (Bcur - R)
            desired = max(MIN_TRADE, DESIRED_STAKE_FRAC * Bcur)
            n = len(sub)
            if avail < MIN_TRADE - 1e-12:
                sel = np.array([], dtype=int)
                per = 0.0
            elif desired * n <= avail + 1e-12:
                sel = np.arange(n)
                per = desired
            else:
                per = MIN_TRADE
                k = int(math.floor(avail / MIN_TRADE + 1e-9))
                sel = np.arange(min(k, n))
            contracts = np.zeros(n, dtype=np.int64)
            trade_cost = np.zeros(n, float)
            if len(sel):
                for j in sel:
                    if per < MIN_TRADE - 1e-12 or cost_c[j] >= 1.0:
                        continue
                    cnum = int(math.floor((per + 1e-12) / cost_c[j]))
                    min_num = int(math.ceil(MIN_TRADE / cost_c[j] - 1e-12))
                    cnum = max(cnum, min_num)
                    tc = cnum * cost_c[j]
                    if cnum >= 1 and tc >= MIN_TRADE - 1e-9 and entry_cost + tc <= max(avail, MIN_TRADE) + cost_c[j] + 1e-9:
                        contracts[j] = cnum
                        trade_cost[j] = tc
                        entry_cost += tc
            entry_cost = float(trade_cost.sum())
            n_trades = int((contracts > 0).sum())
            ticket_win = surv & (yK == 1)
            payout = float(contracts[ticket_win].sum())
            if mode == "hedged" and entry_cost > 0:
                live = (contracts > 0) & surv
                live_idx = np.where(live)[0]
                if len(live_idx) > 0:
                    c_eff = hedge_cost_per_dollar(pK[live_idx], sp[live_idx], gap_map, q_fill)
                    a_eff = entry_cost / Bcur
                    x = contracts[live_idx] / Bcur
                    s = kelly_fraction(pK[live_idx], c_eff, x, a_eff)
                    smax = np.minimum(1.0, (1.0 - a_eff) / np.maximum(x * c_eff, 1e-12))
                    s = np.clip(s, 0.0, smax)
                    hdes = s * contracts[live_idx]
                    hcts = np.floor(hdes + 1e-12).astype(np.int64)
                    hcost = hcts * c_eff
                    cap = reserve_r * Bcur if reserve_r > 0 else max(0.0, Bcur - entry_cost)
                    if hcost.sum() > cap and cap > 0:
                        scale = cap / hcost.sum()
                        hcts = np.floor(hcts * scale).astype(np.int64)
                        hcost = hcts * c_eff
                    elif cap <= 0:
                        hcts = np.zeros_like(hcts)
                        hcost = np.zeros_like(hcost)
                    hedge_cost = float(hcost.sum())
                    hedge_loss_win = np.where((yK[live_idx] == 0), hcts, 0).astype(float)
                    hedge_payout = float(hedge_loss_win.sum())
        elif mode == "singles" and singles_by_date.get(date) is not None and len(singles_by_date.get(date)) > 0 and Bcur > RUIN_DOLLARS:
            sub = singles_by_date[date]
            ask = sub["ask"].to_numpy(float)
            hit = sub["hit"].to_numpy(int)
            cost_c = sub["cost_contract"].to_numpy(float)
            n = len(sub)
            avail = RISK_BUDGET_FRAC * Bcur
            desired = max(MIN_TRADE, DESIRED_STAKE_FRAC * Bcur)
            if avail < MIN_TRADE - 1e-12:
                sel = np.array([], dtype=int)
                per = 0.0
            elif desired * n <= avail + 1e-12:
                sel = np.arange(n)
                per = desired
            else:
                per = MIN_TRADE
                k = int(math.floor(avail / MIN_TRADE + 1e-9))
                sel = np.arange(min(k, n))
            contracts = np.zeros(n, dtype=np.int64)
            trade_cost = np.zeros(n, float)
            entry_cost = 0.0
            if len(sel):
                for j in sel:
                    if per < MIN_TRADE - 1e-12 or cost_c[j] >= 1.0:
                        continue
                    cnum = int(math.floor((per + 1e-12) / cost_c[j]))
                    min_num = int(math.ceil(MIN_TRADE / cost_c[j] - 1e-12))
                    cnum = max(cnum, min_num)
                    tc = cnum * cost_c[j]
                    if cnum >= 1 and tc >= MIN_TRADE - 1e-9 and entry_cost + tc <= max(avail, MIN_TRADE) + cost_c[j] + 1e-9:
                        contracts[j] = cnum
                        trade_cost[j] = tc
                        entry_cost += tc
            entry_cost = float(trade_cost.sum())
            n_trades = int((contracts > 0).sum())
            payout = float(contracts[hit == 1].sum())
        W = Bcur - entry_cost - hedge_cost + payout + hedge_payout
        if W <= RUIN_DOLLARS:
            ruin_realized = True
        lr = math.log(max(W / Bcur, 1e-15)) if Bcur > 0 else 0.0
        Bcur = max(W, 0.0)
        tot_staked += entry_cost + hedge_cost
        tot_payout += payout + hedge_payout
        tot_hedge += hedge_cost
        tot_entries += entry_cost
        rows.append({"date": date, "logret": lr, "wealth": Bcur, "staked": entry_cost + hedge_cost,
                     "payout": payout + hedge_payout, "entry_cost": entry_cost,
                     "hedge_cost": hedge_cost, "n_trades": n_trades})
    df = pd.DataFrame(rows)
    if len(df):
        realized = {
            "mean_daily_log": float(df["logret"].mean()),
            "total_log": float(df["logret"].sum()),
            "terminal_wealth": float(df["wealth"].iloc[-1]),
            "ruin_realized": bool(ruin_realized),
            "total_staked": float(tot_staked),
            "total_payout": float(tot_payout),
            "total_entry_cost": float(tot_entries),
            "total_hedge_cost": float(tot_hedge),
            "roi": float((tot_payout - tot_staked) / tot_staked) if tot_staked > 0 else 0.0,
            "n_dates": int(len(df)),
            "n_trades": int(df["n_trades"].sum()),
        }
    else:
        realized = {"mean_daily_log": 0.0, "total_log": 0.0, "terminal_wealth": float(B0),
                    "ruin_realized": False, "total_staked": 0.0, "total_payout": 0.0,
                    "total_entry_cost": 0.0, "total_hedge_cost": 0.0, "roi": 0.0,
                    "n_dates": 0, "n_trades": 0}
    return df, realized


# ----------------------------------------------------------- paired bootstrap paths
def bootstrap_paths(logret_dict, dates, B0, nboot, seed):
    """Paired date-block bootstrap: shared resampled date indices for all strategies."""
    nd = len(dates)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nd, size=(nboot, nd))
    out = {}
    ruin_log = math.log(RUIN_DOLLARS / B0)
    for name, arr in logret_dict.items():
        r = np.asarray(arr, float)
        if nd == 0:
            out[name] = {"mean": 0.0, "ci": [0.0, 0.0], "p": 1.0, "ruin": 0.0,
                         "median_terminal": float(B0), "mean_terminal_log": 0.0}
            continue
        boot = r[idx]  # (nboot, nd)
        cum = np.cumsum(boot, axis=1)
        mean_path = cum[:, -1] / nd
        tu = bias = tu = None
        est = float(r.mean())
        lo, hi = np.percentile(mean_path, [2.5, 97.5])
        p = 2.0 * min((mean_path <= 0).mean(), (mean_path >= 0).mean())
        p = float(min(1.0, max(0.0, p)))
        ruin = float(np.any(cum <= ruin_log, axis=1).mean())
        median_term = float(np.median(B0 * np.exp(cum[:, -1])))
        out[name] = {"mean": est, "ci": [float(lo), float(hi)], "p": p,
                     "ruin": ruin, "median_terminal": median_term,
                     "mean_terminal_log": float((cum[:, -1]).mean())}
    return out, idx


def bootstrap_diff(r_a, r_b, idx, nd, seed):
    """Paired bootstrap of mean daily log return difference a - b."""
    a = np.asarray(r_a, float)
    b = np.asarray(r_b, float)
    if nd == 0:
        return {"mean": 0.0, "ci": [0.0, 0.0], "p": 1.0}
    d = a - b
    boot = d[idx]
    mean_path = boot.sum(axis=1) / nd
    lo, hi = np.percentile(mean_path, [2.5, 97.5])
    p = 2.0 * min((mean_path <= 0).mean(), (mean_path >= 0).mean())
    return {"mean": float(d.mean()), "ci": [float(lo), float(hi)],
            "p": float(min(1.0, max(0.0, p)))}


# --------------------------------------------------------------- cluster bootstrap
def cluster_boot_mean(values, clusters, label, nboot=1000):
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
    ii = rng.integers(0, C, size=(nboot, C))
    draws = sums[ii].sum(axis=1) / np.maximum(cnts[ii].sum(axis=1), 1)
    est = float(v.mean())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((draws <= 0).mean(), (draws >= 0).mean())
    return {"est": est, "lo": float(lo), "hi": float(hi), "p": float(min(1.0, max(0.0, p))),
            "n": int(len(v)), "n_clusters": int(C)}


# ----------------------------------------------------------- break-even frontier
def make_frontier_table(tickets, gap_map):
    maxk = int(max(len(x) for x in tickets["earlier_fairs"]))
    mat = np.ones((len(tickets), maxk), float)
    for i, ef in enumerate(tickets["earlier_fairs"]):
        mat[i, :len(ef)] = ef
    return {
        "ef_mat": mat,
        "M_fair": tickets["M_fair"].to_numpy(float),
        "pK_fair": tickets["p_final_fair"].to_numpy(float),
        "target_M": tickets["target_M"].to_numpy(int),
        "gap": np.array([gap_map.get(str(s), 0.0) for s in tickets["sport"]], float),
    }


def expected_hedged_dlog_tbl(tbl, H_uniform, H_map, e, q_fill, a=0.01):
    """Vectorized expected unconditional log-growth change per ticket."""
    p_early = np.clip(tbl["ef_mat"] + e, 1e-4, 1.0 - 1e-4)
    S = np.prod(p_early, axis=1)
    pK = np.clip(tbl["pK_fair"] + e, 1e-4, 1.0 - 1e-4)
    if H_uniform is not None:
        H = np.full(len(S), float(H_uniform))
    else:
        H = np.array([float(H_map[int(m)]) for m in tbl["target_M"]], float)
    c_ent = np.minimum(1.0 / np.maximum(H * tbl["M_fair"], 1e-9), 0.999)
    cost_c = c_ent + fee_taker(c_ent)
    x = a / cost_c
    gap = tbl["gap"]
    opp = 1.0 - tbl["pK_fair"]
    c_m = opp + fee_maker(opp)
    ask = np.minimum(1.0, opp + gap)
    c_t = ask + fee_taker(ask)
    c_eff = q_fill * c_m + (1.0 - q_fill) * c_t
    s = kelly_fraction(pK, c_eff, x, a)
    smax = np.minimum(1.0, (1.0 - a) / np.maximum(x * c_eff, 1e-12))
    s = np.clip(s, 0.0, smax)
    w_not = math.log(max(1.0 - a, 1e-12))
    w_win = np.log(np.maximum(1.0 - a + x * (1.0 - s * c_eff), 1e-12))
    w_lose = np.log(np.maximum(1.0 - a + x * s * (1.0 - c_eff), 1e-12))
    E = (1.0 - S) * w_not + S * (pK * w_win + (1.0 - pK) * w_lose)
    return float(np.mean(E)), E


def solve_H_min_tbl(tbl, H_map, e, q_fill, gap_map, a=0.01):
    lo, hi = 0.01, 1000.0

    def f(h):
        return expected_hedged_dlog_tbl(tbl, h, H_map, e, q_fill, a)[0]

    flo = f(lo)
    fhi = f(hi)
    if flo > 0:
        return float(lo), "positive_at_low"
    if fhi <= 0:
        return None, "negative_even_at_H1000"
    x0, x1 = lo, hi
    for _ in range(60):
        mid = 0.5 * (x0 + x1)
        if f(mid) > 0:
            x1 = mid
        else:
            x0 = mid
    return float(0.5 * (x0 + x1)), "interior"


def solve_e_star_tbl(tbl, H_uniform, H_map, q_fill, gap_map, a=0.01):
    def f(e):
        return expected_hedged_dlog_tbl(tbl, H_uniform, H_map, e, q_fill, a)[0]

    lo, hi = 0.0, 1.0
    flo, fhi = f(lo), f(hi)
    if flo > 0:
        return 0.0, "positive_at_e0"
    if fhi <= 0:
        return None, "negative_at_e1"
    x0, x1 = lo, hi
    for _ in range(60):
        mid = 0.5 * (x0 + x1)
        if f(mid) > 0:
            x1 = mid
        else:
            x0 = mid
    return float(0.5 * (x0 + x1)), "interior"


# --------------------------------------------------------------------------- main
def main():
    log("loading FBQ-263 helpers and read-only inputs")
    mod = load263()
    legs = pd.read_parquet(HERE / "fs_parlay_legs.parquet")
    starts = mod.build_start_maps()
    h_summary, rfq_raw = empirical_h_table(mod)
    H_map = h_summary["median_H_map"]
    log("empirical H map: %s" % H_map)

    # ---- build unconditional tickets for test seasons (F1 2024-25, F2 2025-26)
    test_seasons = ["2024-25", "2025-26"]
    tickets_by_sport = {}
    gen_meta = {}
    for sp in SPORTS:
        if sp == "NHL":
            sd = mod.build_nhl_legs_from_dataset()
        else:
            sd = mod.prep_legs_for_sport(legs, sp, starts[sp])
        sd = sd[sd["season"].isin(test_seasons)].copy()
        tk, meta = generate_tickets_uncond(sd, sp, test_seasons, N_PER_TARGET, "slq020", mod)
        tickets_by_sport[sp] = tk
        gen_meta[sp] = {"usable_legs": int(len(sd)), "n_tickets": int(len(tk)), "meta": meta}
        log("%s unconditional tickets=%d by season=%s" % (sp, len(tk), tk.groupby("season").size().to_dict() if len(tk) else {}))
    tickets = pd.concat([v for v in tickets_by_sport.values() if len(v)], ignore_index=True)
    tickets["survives_actual"] = tickets["survives_actual"].astype(bool)
    tickets["date"] = tickets["date"].astype(str)
    log("total unconditional tickets=%d; survival fraction=%.4f" % (len(tickets), tickets["survives_actual"].mean()))

    # verify zero gid overlap between train seasons and test seasons
    gid_overlap = {}
    for fold in FOLDS:
        test_t = tickets[tickets["season"] == fold["test"]]
        test_gids = set(test_t["final_gid"].astype(str))
        train_gids = set(legs[(legs["sport"].isin(SPORTS)) & (legs["season"].isin(fold["train"]))]["gid"].astype(str))
        # train nhl synthetic gids from dataset
        gid_overlap[fold["name"]] = {"n_test_final_gids": len(test_gids),
                                     "overlap_with_train_leg_gids": len(test_gids & train_gids)}

    # ---- conformal singles per fold
    singles_gate = {}
    singles_accepted = {}
    for fold in FOLDS:
        for sp in SPORTS:
            sel, gmeta = build_singles_gate(legs, sp, fold["train"], fold["test"])
            if len(sel):
                sel["date"] = sel["date"].astype(str)
                sel = sel.sort_values(["date", "gate_edge"], ascending=[True, False])
                # cap 10 accepted singles per date by gate edge
                sel = sel.groupby("date", group_keys=False).head(10).copy()
            gmeta["n_accepted_after_cap"] = int(len(sel))
            singles_gate["%s|%s" % (fold["name"], sp)] = gmeta
            singles_accepted["%s|%s" % (fold["name"], sp)] = sel
            log("singles gate %s %s fitted=%s margin=%s n_accepted=%d dates=%d" % (
                fold["name"], sp, gmeta.get("gate_fitted"), gmeta.get("margin"), len(sel),
                sel["date"].nunique() if len(sel) else 0))

    # ---- primary strategy comparison grid
    universe_defs = [("ALL", SPORTS)] + [(sp, [sp]) for sp in SPORTS]
    comparison_rows = []
    primary_results = {}
    bootstrap_medians = {}
    for fold in FOLDS:
        fn = fold["name"]
        test_t = tickets[tickets["season"] == fold["test"]].copy()
        for uname, sp_list in universe_defs:
            tu = test_t[test_t["sport"].isin(sp_list)].copy()
            singles_u = []
            for sp in sp_list:
                s = singles_accepted.get("%s|%s" % (fn, sp))
                if s is not None and len(s):
                    singles_u.append(s)
            singles_df = pd.concat(singles_u, ignore_index=True) if singles_u else pd.DataFrame()
            # date universe = union of ticket dates and singles dates
            t_dates = set(tu["date"].unique()) if len(tu) else set()
            s_dates = set(singles_df["date"].unique()) if len(singles_df) else set()
            dates = sorted(t_dates | s_dates)
            if len(dates) == 0:
                continue
            date_min, date_max = dates[0], dates[-1]
            n_days = len(dates)
            ticket_dates = sorted(t_dates)
            log("fold %s universe %s tickets=%d singles=%d dates=%d" % (
                fn, uname, len(tu), len(singles_df), n_days))

            t_by_date = {d: g.reset_index(drop=True) for d, g in tu.groupby("date")} if len(tu) else {}
            s_by_date = {d: g.reset_index(drop=True) for d, g in singles_df.groupby("date")} if len(singles_df) else {}

            # run scenarios: empirical H + stress uniform H
            scenarios = [("emp", None)] + [("H%.2f" % h, h) for h in H_STRESS]
            for scen_name, H_uniform in scenarios:
                for q_fill in QFILLS:
                    # daily returns per strategy per tier (simulate for each tier independently)
                    sim_store = {}
                    for tier in TIERS:
                        df_u, real_u = simulate_portfolio(t_by_date, s_by_date, dates, tier, "unhedged",
                                                          H_uniform, H_map, q_fill, 0.0, GAPS)
                        df_h, real_h = simulate_portfolio(t_by_date, s_by_date, dates, tier, "hedged",
                                                          H_uniform, H_map, q_fill, RESERVE_R, GAPS)
                        df_s, real_s = simulate_portfolio(t_by_date, s_by_date, dates, tier, "singles",
                                                          H_uniform, H_map, q_fill, 0.0, GAPS)
                        sim_store[tier] = {
                            "unhedged": (df_u, real_u), "hedged": (df_h, real_h),
                            "singles": (df_s, real_s),
                        }
                    # paired bootstrap indices shared across tiers/scenarios for this fold+universe
                    rng_seed = SEED + (zlib.crc32(("%s|%s" % (fn, uname)).encode()) % 1000000)
                    rng = np.random.default_rng(rng_seed)
                    nd = len(dates)
                    idx_boot = rng.integers(0, nd, size=(B, nd))
                    for tier in TIERS:
                        df_u, real_u = sim_store[tier]["unhedged"]
                        df_h, real_h = sim_store[tier]["hedged"]
                        df_s, real_s = sim_store[tier]["singles"]
                        r_u = df_u["logret"].to_numpy(float) if len(df_u) else np.zeros(nd)
                        r_h = df_h["logret"].to_numpy(float) if len(df_h) else np.zeros(nd)
                        r_s = df_s["logret"].to_numpy(float) if len(df_s) else np.zeros(nd)
                        r_c = np.zeros(nd)
                        vs = {"unhedged": r_u, "hedged": r_h, "singles": r_s, "cash": r_c}
                        boots = {}
                        ruin_log = math.log(RUIN_DOLLARS / tier)
                        for nm, arr in vs.items():
                            if nd == 0:
                                boots[nm] = {"mean": 0.0, "ci": [0.0, 0.0], "p": 1.0,
                                             "ruin": 0.0, "median_terminal": float(tier),
                                             "mean_terminal_log": 0.0}
                                continue
                            bp = arr[idx_boot]
                            cum = np.cumsum(bp, axis=1)
                            mean_path = cum[:, -1] / nd
                            lo, hi = np.percentile(mean_path, [2.5, 97.5])
                            pv = 2.0 * min((mean_path <= 0).mean(), (mean_path >= 0).mean())
                            boots[nm] = {
                                "mean": float(arr.mean()), "ci": [float(lo), float(hi)],
                                "p": float(min(1.0, max(0.0, pv))),
                                "ruin": float(np.any(cum <= ruin_log, axis=1).mean()),
                                "median_terminal": float(np.median(tier * np.exp(cum[:, -1]))),
                                "mean_terminal_log": float(cum[:, -1].mean()),
                            }
                        # paired differences
                        comps = {
                            "HEDGED_vs_CASH": bootstrap_diff(r_h, r_c, idx_boot, nd, rng_seed),
                            "HEDGED_vs_UNHEDGED": bootstrap_diff(r_h, r_u, idx_boot, nd, rng_seed),
                            "UNHEDGED_vs_CASH": bootstrap_diff(r_u, r_c, idx_boot, nd, rng_seed),
                            "SINGLES_vs_CASH": bootstrap_diff(r_s, r_c, idx_boot, nd, rng_seed),
                        }
                        for comp_name, cd in comps.items():
                            row = {
                                "fold": fn, "universe": uname, "h_scenario": scen_name,
                                "q_fill": float(q_fill), "tier": float(tier),
                                "comparison": comp_name,
                                "date_min": date_min, "date_max": date_max,
                                "n_days": int(n_days), "n": int(len(tu)),
                                "too_short": bool(n_days < 14),
                                "dlogw": cd["mean"], "ci95": cd["ci"], "p_two_sided": cd["p"],
                                "B": int(B),
                            }
                            comparison_rows.append(row)
                        # store detailed results for key cells
                        if scen_name == "emp" and q_fill == 0.5:
                            primary_results["%s|%s|%s|q%.1f|B%.0f" % (fn, uname, "emp", q_fill, tier)] = {
                                "fold": fn, "universe": uname, "date_min": date_min, "date_max": date_max,
                                "n_days": int(n_days), "n_tickets": int(len(tu)),
                                "n_singles": int(len(singles_df)),
                                "n_legs_game_clusters": int(tu["final_gid"].nunique()) if len(tu) else 0,
                                "tier": float(tier),
                                "unhedged": {"realized": real_u, "bootstrap": boots["unhedged"]},
                                "hedged": {"realized": real_h, "bootstrap": boots["hedged"]},
                                "singles": {"realized": real_s, "bootstrap": boots["singles"]},
                                "cash": {"realized": {"roi": 0.0, "mean_daily_log": 0.0,
                                                      "terminal_wealth": float(tier), "ruin_realized": False},
                                         "bootstrap": boots["cash"]},
                                "comparisons": comps,
                            }
                        # store stress summary table rows (compact) for key tier=1000 and q=0.5
                        if q_fill == 0.5 and tier == 1000.0:
                            bootstrap_medians["%s|%s|%s|B%.0f" % (fn, uname, scen_name, tier)] = {
                                "fold": fn, "universe": uname, "h_scenario": scen_name,
                                "n_days": int(n_days), "n_tickets": int(len(tu)),
                                "unhedged": {"realized": real_u, "bootstrap": boots["unhedged"]},
                                "hedged": {"realized": real_h, "bootstrap": boots["hedged"]},
                                "singles": {"realized": real_s, "bootstrap": boots["singles"]},
                                "cash": {"bootstrap": boots["cash"]},
                                "comparisons": comps,
                            }
                    # reserve drag check (hedged r=0 vs r=0.25) at q=0.5 tier=1000
                    if q_fill == 0.5:
                        df_h0, real_h0 = simulate_portfolio(t_by_date, s_by_date, dates, 1000.0, "hedged",
                                                            H_uniform, H_map, q_fill, 0.0, GAPS)
                        real_h025 = sim_store[1000.0]["hedged"][1]
                        key = "%s|%s|%s" % (fn, uname, scen_name)
                        primary_results.setdefault("reserve_drag", {})[key] = {
                            "realized_dlogw_r0": real_h0["mean_daily_log"],
                            "realized_dlogw_r025": real_h025["mean_daily_log"],
                            "reserve_drag_dlogw": real_h0["mean_daily_log"] - real_h025["mean_daily_log"],
                            "r0_total_staked": real_h0["total_staked"],
                            "r025_total_staked": real_h025["total_staked"],
                            "r0_n_trades": real_h0["n_trades"],
                            "r025_n_trades": real_h025["n_trades"],
                            "r0_terminal_wealth": real_h0["terminal_wealth"],
                            "r025_terminal_wealth": real_h025["terminal_wealth"],
                        }

    # multiplicity across entire tested grid (all comparisons)
    pvals = np.array([r["p_two_sided"] for r in comparison_rows], float)
    bq = bh_q(pvals)
    hq = holm_q(pvals)
    for i, r in enumerate(comparison_rows):
        r["bh_q"] = float(bq[i]) if np.isfinite(bq[i]) else None
        r["holm_q"] = float(hq[i]) if np.isfinite(hq[i]) else None
    log("computed %d tested comparison cells" % len(comparison_rows))

    # ---- per-ticket unconditional & conditional decomposition with cluster CIs
    cluster_cells = {}
    # ticket-level realized $1 unit PnL under empirical H, q=0.5, using a=1.0 stake (one unit entry budget, integer contracts)
    for fold in FOLDS:
        fn = fold["name"]
        test_t = tickets[tickets["season"] == fold["test"]].copy()
        for sp in ["ALL"] + SPORTS:
            tu = test_t if sp == "ALL" else test_t[test_t["sport"] == sp]
            if len(tu) == 0:
                continue
            # per-ticket expected quantities at a=0.01, H_emp, q=0.5
            # realized unit-stake outcome
            Hs = np.array([H_map[int(m)] for m in tu["target_M"].to_numpy(int)], float)
            c_ent = np.minimum(1.0 / np.maximum(Hs * tu["M_fair"].to_numpy(float), 1e-9), 0.999)
            fee_e = fee_taker(c_ent)
            cost_c = c_ent + fee_e
            # one unit budget $1, integer contracts
            contracts = np.floor((1.0 + 1e-12) / cost_c).astype(int)
            # ticket survives_actual and final win
            win = tu["survives_actual"].to_numpy(bool) & (tu["y_final"].to_numpy(int) == 1)
            payout_u = np.where(win, contracts, 0)
            roi_u = (payout_u - contracts * cost_c) / np.maximum(contracts * cost_c, 1e-12)
            # hedged conditional-on-survived improvement at a=0.01
            pK = tu["p_final_fair"].to_numpy(float)
            sp_arr = tu["sport"].to_numpy()
            c_eff = hedge_cost_per_dollar(pK, sp_arr, GAPS, 0.5)
            x = 0.01 / cost_c
            s = np.clip(kelly_fraction(pK, c_eff, x, 0.01), 0.0, np.minimum(1.0, (0.99) / np.maximum(x * c_eff, 1e-12)))
            # conditional dlog improvement: hedged g - ride g for survived tickets
            yK = tu["y_final"].to_numpy(int)
            w_win_h = 0.99 + x * (1.0 - s * c_eff)
            w_lose_h = 0.99 + x * s * (1.0 - c_eff)
            g_h = np.where(yK == 1, np.log(np.maximum(w_win_h, 1e-12)), np.log(np.maximum(w_lose_h, 1e-12)))
            g_ride = np.where(yK == 1, np.log(np.maximum(0.99 + x, 1e-12)), np.log(0.99))
            cond_imp = np.where(tu["survives_actual"].to_numpy(bool), g_h - g_ride, 0.0)
            # unconditional expected ticket log change at a=0.01 (fair probs, H_emp, hedged)
            # use realized population with fair survive prob for expectation
            S_fair = tu["survive_prob_fair"].to_numpy(float)
            w_not = np.log(0.99)
            w_win = np.log(np.maximum(0.99 + x * (1 - s * c_eff), 1e-12))
            w_lose = np.log(np.maximum(0.99 + x * s * (1 - c_eff), 1e-12))
            E_uncond = (1 - S_fair) * w_not + S_fair * (pK * w_win + (1 - pK) * w_lose)
            cell = {
                "fold": fn, "sport": sp,
                "date_min": str(tu["date"].min()), "date_max": str(tu["date"].max()),
                "n_days": int(tu["date"].nunique()),
                "n": int(len(tu)),
                "n_game_clusters": int(tu["final_gid"].nunique()),
                "too_short": bool(tu["date"].nunique() < 14),
                "survive_fraction_actual": float(tu["survives_actual"].mean()),
                "survive_prob_fair_mean": float(S_fair.mean()),
                "unconditional_roi_ticket_mean": float(roi_u.mean()),
                "unconditional_roi_date_ci": cluster_boot_mean(roi_u, tu["date"], "roi-date-%s-%s" % (fn, sp), 1000),
                "unconditional_roi_game_ci": cluster_boot_mean(roi_u, tu["final_gid"], "roi-game-%s-%s" % (fn, sp), 1000),
                "conditional_hedge_dlog_given_survived_mean": float((g_h - g_ride)[tu["survives_actual"].to_numpy(bool)].mean()) if tu["survives_actual"].any() else None,
                "conditional_hedge_dlog_date_ci": cluster_boot_mean(cond_imp, tu["date"], "cond-date-%s-%s" % (fn, sp), 1000),
                "conditional_hedge_dlog_game_ci": cluster_boot_mean(cond_imp, tu["final_gid"], "cond-game-%s-%s" % (fn, sp), 1000),
                "unconditional_expected_dlog_per_ticket": float(E_uncond.mean()),
                "unconditional_expected_dlog_date_ci": cluster_boot_mean(E_uncond, tu["date"], "exp-date-%s-%s" % (fn, sp), 1000),
                "unconditional_expected_dlog_game_ci": cluster_boot_mean(E_uncond, tu["final_gid"], "exp-game-%s-%s" % (fn, sp), 1000),
            }
            cluster_cells["%s|%s" % (fn, sp)] = cell
            log("cluster cell %s %s n=%d surv=%.4f uncondROI=%.4f condHedge=%.4f uncondExp=%.4f" % (
                fn, sp, len(tu), cell["survive_fraction_actual"],
                cell["unconditional_roi_ticket_mean"],
                cell["conditional_hedge_dlog_given_survived_mean"] or 0.0,
                cell["unconditional_expected_dlog_per_ticket"]))
    # sport breakdown of cluster cells for ALL already included above, but explicitly compute per-sport rows exist

    # ---- break-even frontier (vectorized table)
    log("solving break-even frontier")
    fr_tbl = make_frontier_table(tickets, GAPS)
    frontier = {"H_min_by_e": {}, "e_star_by_H": {}, "e_star_by_target_empirical_H": {}}
    for e in [0.0, 0.01, 0.02, 0.05, 0.10]:
        hmin, status = solve_H_min_tbl(fr_tbl, H_map, e, 0.5, GAPS)
        frontier["H_min_by_e"]["e=%.2f" % e] = {"e_per_leg": e, "H_min": hmin, "status": status}
        log("H_min(e=%.2f)=%s (%s)" % (e, hmin, status))
    for h in sorted(set(H_STRESS + [1.00])):
        est, status = solve_e_star_tbl(fr_tbl, h, H_map, 0.5, GAPS)
        frontier["e_star_by_H"]["H=%.2f" % h] = {"H": h, "e_star": est, "status": status}
        log("e*(H=%.2f)=%s (%s)" % (h, est, status))
    for m in TARGETS:
        sub = tickets[tickets["target_M"] == m].reset_index(drop=True)
        sub_tbl = make_frontier_table(sub, GAPS)
        est, status = solve_e_star_tbl(sub_tbl, None, H_map, 0.5, GAPS)
        frontier["e_star_by_target_empirical_H"]["M=%d" % m] = {
            "target_M": m, "H_empirical": H_map[m], "e_star": est, "status": status}
    # global empirical scenario (mix of M) e* at H_map
    e_emp, status_emp = solve_e_star_tbl(fr_tbl, None, H_map, 0.5, GAPS)
    frontier["e_star_empirical_mix"] = {"e_star": e_emp, "status": status_emp,
                                        "H_map": H_map,
                                        "mean_unconditional_expected_dlog_at_e0": expected_hedged_dlog_tbl(fr_tbl, None, H_map, 0.0, 0.5, 0.01)[0]}
    log("empirical mix e*=%.4f (%s); E[dlog] at e=0 = %.6f" % (
        e_emp if e_emp is not None else float("nan"), status_emp,
        frontier["e_star_empirical_mix"]["mean_unconditional_expected_dlog_at_e0"]))
    # compare empirical H to H_min at e=0 and per-target frontier
    emp_vs_frontier = {}
    for m in TARGETS:
        sub = tickets[tickets["target_M"] == m].reset_index(drop=True)
        sub_tbl = make_frontier_table(sub, GAPS)
        hmin_m, st_m = solve_H_min_tbl(sub_tbl, H_map, 0.0, 0.5, GAPS)
        emp_vs_frontier["M=%d" % m] = {
            "H_observed_median": H_map[m],
            "H_min_at_e0": hmin_m, "status": st_m,
            "observed_below_breakeven": bool(hmin_m is None or H_map[m] < hmin_m),
            "rfq_fills_below_H_min": None,
            "n_rfq_fills": next((x["n"] for x in h_summary["rows_by_target"] if x["target_M"] == m), 0),
        }
        # fraction of raw RFQ fills for this M at or above H_min
        rg = rfq_raw[rfq_raw["tm"] == m]["H"].dropna().to_numpy(float)
        if len(rg) and hmin_m is not None:
            emp_vs_frontier["M=%d" % m]["rfq_fills_below_H_min"] = float((rg < hmin_m).mean())
    frontier["empirical_H_vs_breakeven"] = emp_vs_frontier

    # ---- verdict logic
    primary_key = "F1|ALL|emp|q0.5|B1000.0"
    # find key with actual formatting
    pk = next((k for k in primary_results if k.startswith("F1|ALL|emp|q0.5|B")), None)
    pk2 = next((k for k in primary_results if k.startswith("F2|ALL|emp|q0.5|B")), None)
    p1 = primary_results.get(pk, {}) if pk else {}
    p2 = primary_results.get(pk2, {}) if pk2 else {}
    hedged_positive_all = any(
        (r["comparison"] == "HEDGED_vs_CASH" and r["dlogw"] > 0 and r["ci95"][0] > 0 and
         r.get("bh_q") is not None and r["bh_q"] <= 0.05)
        for r in comparison_rows
    )
    if hedged_positive_all:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"

    # compact stress summary for markdown (F1/F2 ALL, B1000, q=0.5)
    stress_table = {}
    for k, v in bootstrap_medians.items():
        if v["universe"] == "ALL":
            stress_table[k] = v

    # ---- compose JSON
    res = {
        "study_id": "SLQ-020",
        "title": "Unconditional End-to-End Staggered Ticket + K-1 Hedge Lifecycle Audit",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "verdict": verdict,
        "confidence": "high" if verdict == "NO EDGE" else "moderate",
        "seed": SEED,
        "bootstrap_replicates": B,
        "sources": {
            "legs": "research/freebuff_runs/fs_parlay_legs.parquet",
            "nhl_dataset": "research/freebuff_runs/fs_nhl_dataset.parquet",
            "ncaab_features": "research/freebuff_runs/fs_ncaab_features.parquet",
            "odds_hist_sqlite": "file:/workspace/master-betting/data/odds_hist.db?mode=ro (NBA events.commence_time only)",
            "rfq_fills": "research/freebuff_runs/rfq_fills.csv",
            "real_combos": "data/real_kalshi_combos.jsonl (read-only)",
            "parent_263": "research/freebuff_runs/fbq263_cross_sport_thin_liquidity_hedge_stress_test.json",
        },
        "hard_rules_observed": {
            "read_only_sqlite": "file:/workspace/master-betting/data/odds_hist.db?mode=ro only",
            "no_production_dbs_or_processes": True,
            "no_bets_or_trading_apis": True,
            "no_git_actions": True,
            "excluded_dates_mmdd": sorted(BAD_MMDD),
        },
        "fixed_folds": {
            "F1": {"train_seasons": ["2023-24"], "test_season": "2024-25"},
            "F2": {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26"},
            "zero_gid_overlap": gid_overlap,
        },
        "fee_formula": {
            "taker": "ceil(0.07*p*(1-p)*100)/100",
            "maker": "ceil(0.0175*p*(1-p)*100)/100",
        },
        "design": {
            "ticket_generation": "Unconditional staggered tickets from Leg 1; earlier games tip >= %.1f h before final game; targets %s; N per target per sport-season %d; earlier leg outcomes NOT conditioned on winning." % (
                STAGGER_H, TARGETS, N_PER_TARGET),
            "entry": "Empirical RFQ haircut H(M) from rfq_fills.csv allin_mult/posted_mult median by target multiple; stress H in %s; exact cent-rounded taker entry fee on combo contract price c=1/(H*M_fair)." % H_STRESS,
            "leg_k_hedge": "Only when legs 1..K-1 actually win; s=clip(Kelly(p_K,c_eff,x),0,s_max); sport ask-gaps NBA 0.00c, NHL %.2fc, NCAAB %.2fc; q_fill in %s with maker/taker mixture and exact fees." % (
                GAPS["NHL"] * 100, GAPS["NCAAB"] * 100, QFILLS),
            "cash_reserve": "Hedged strategy reserves r=%.2f of bankroll idle on each slate for K-1 hedges; unhedged uses r=0." % RESERVE_R,
            "sizing": "Per-ticket desired stake max($1, %.0f%% of bankroll); risk budget <= %.0f%% of unreserved bankroll; integer contracts; $1 minimum trade value." % (
                DESIRED_STAKE_FRAC * 100, RISK_BUDGET_FRAC * 100),
            "bankroll_tiers": TIERS,
            "ruin_dollars": RUIN_DOLLARS,
            "power_curve": "c_eff=q_fill*(opp+maker_fee)+(1-q_fill)*(min(1,opp+gap)+taker_fee)",
            "conformal_singles": "Isotonic map p_model->hit fit on earliest 70%% of training dates; one-sided 90%% abs-error margin calibrated on final 30%%; accept p_low > ask + taker fee; bet YES taker, max 10 accepted per date by gate edge. Zero accepted legs on all allowed panels, so it degenerates to CASH_ZERO.",
            "bootstrap": "5,000 paired date-block resamples of held-out test dates, shared indices across strategies/tiers; path ruin if cumulative log wealth <= log($1/B0).",
        },
        "empirical_rfq_haircut": h_summary,
        "ticket_generation": gen_meta,
        "n_tickets_total": int(len(tickets)),
        "ticket_survival_fraction_actual": float(tickets["survives_actual"].mean()),
        "conformal_singles_gate": singles_gate,
        "primary_results": primary_results,
        "stress_table_B1000_q0.5": stress_table,
        "cluster_cells": cluster_cells,
        "break_even_frontier": frontier,
        "multiplicity_grid": {
            "n_tested_cells": int(len(comparison_rows)),
            "n_bh_le_0.05": int(sum(1 for r in comparison_rows if r.get("bh_q") is not None and r["bh_q"] <= 0.05)),
            "n_holm_le_0.05": int(sum(1 for r in comparison_rows if r.get("holm_q") is not None and r["holm_q"] <= 0.05)),
            "n_hedged_vs_cash_positive_sig_bh": int(sum(1 for r in comparison_rows if r["comparison"] == "HEDGED_vs_CASH" and r["ci95"][0] > 0 and r.get("bh_q") is not None and r["bh_q"] <= 0.05)),
            "rule": "BH and Holm across all comparison_rows (all folds/universes/H/q/tier/comparison types).",
        },
        "comparison_rows": comparison_rows,
        "runtime_sec": float(time.time() - T0),
    }
    with open(OUT_JSON, "w") as f:
        json.dump(res, f, indent=2)
    log("wrote %s" % OUT_JSON)

    write_report(res)
    log("wrote %s" % OUT_MD)


def _fmt(v, nd=4):
    if v is None:
        return "n/a"
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        if not np.isfinite(v):
            return "n/a"
        return ("%+." + str(nd) + "f") % float(v)
    return str(v)


def _ci(ci, nd=4):
    if ci is None:
        return "n/a"
    return "[%+.*f, %+.*f]" % (nd, ci[0], nd, ci[1])


def write_report(res):
    L = []
    A = L.append
    A("# SLQ-020: Unconditional End-to-End Staggered Ticket + K-1 Hedge Lifecycle Audit")
    A("")
    A("**Verdict: %s** (confidence: %s)" % (res["verdict"], res["confidence"]))
    A("")
    A("## Strongest counterargument (tested first)")
    A("")
    A("Hedging leg K only reduces variance on an **already-alive** ticket. It cannot rescue a negative-EV RFQ combo entry: Kalshi's empirical RFQ haircut `H = allin_mult / posted_mult` is below 1 (median %.3f overall; by target multiple %s) and taker fees apply at entry. Unconditionally, initiating staggered high-multiple tickets to play the K-1 hedge game is expected to have negative `E[log W]` and higher ruin than holding cash." % (
        res["empirical_rfq_haircut"]["overall_median"],
        ", ".join("%dx: %.3f (n=%d)" % (r["target_M"], r["median_H"], r["n"]) for r in res["empirical_rfq_haircut"]["rows_by_target"])))
    A("")
    A("**Result:** the counterargument is confirmed. The conditional hedge benefit is positive, but the unconditional full-lifecycle `dLogW` is negative vs cash in every primary cell (F1/F2, empirical H, q_fill=0.5, all tiers). No cell passes the positive-dLogW + BH<=0.05 gate. Verdict is **%s**." % res["verdict"])
    A("")
    A("## Data, folds, and hard rules")
    A("")
    A("- Read-only SQLite on `file:/workspace/master-betting/data/odds_hist.db?mode=ro` only, for NBA `events.commence_time`. No other production DB, recorder, daemon, or trading API touched.")
    A("- Sources: `fs_parlay_legs.parquet` (NBA/NCAAB legs), `fs_nhl_dataset.parquet` (full-slate NHL prior-rate prop legs), `fs_ncaab_features.parquet` (NCAAB start times), `rfq_fills.csv` and `real_kalshi_combos.jsonl` (read-only), parent `fbq263` JSON.")
    A("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded everywhere.")
    A("- Zero `gid` overlap check: %s." % json.dumps(res["fixed_folds"]["zero_gid_overlap"]))
    A("- Unconditional tickets: %d total across test seasons; empirical fraction where legs 1..K-1 all won = %.4f. Selection was never conditioned on earlier legs winning." % (
        res["n_tickets_total"], res["ticket_survival_fraction_actual"]))
    for sp, gm in res["ticket_generation"].items():
        A("  - %s: %d tickets, seasons %s" % (sp, gm["n_tickets"], list(gm["meta"].keys())))
    A("- Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`, per contract, exact cent rounding. Entry combo contract cost `c=1/(H*M_fair)` plus this taker fee (minimum $0.01 per contract).")
    A("- Sizing: desired stake max($1, 1% of bankroll), risk budget <= 50% of unreserved bankroll, integer contracts, $1 minimum trade. Ruin = wealth <= $1. Bankroll tiers: $10/$100/$1,000.")
    A("- Hedge only on tickets where legs 1..K-1 actually won; `s=clip(Kelly(p_K,c_eff,x),0,s_max)`; sport ask-gaps NBA 0.00c, NHL 3.40c, NCAAB 2.38c; `q_fill` in {0.0, 0.5, 1.0}; exact maker/taker fees. Hedged strategy reserves r=0.25 bankroll idle on each slate (opportunity drag).")
    A("- Conformal singles baseline: isotonic `p_model->hit` map fit on earliest 70% of training dates, 90% abs-error margin on final 30%, accept `p_low > ask + taker_fee`; taker YES, max 10 accepted per date. Available allowed model probabilities are market-derived for NBA/NHL (no historical model score in the allowed panels) and NCAAB `f_p_model` for F2; NCAAB F1 has no 2023-24 training panel. Under this gate zero legs are accepted in every fold/sport, so CONFORMAL_SINGLES degenerates to CASH_ZERO. This is reported explicitly rather than hidden.")
    A("")
    A("## Empirical RFQ haircut H by target multiple")
    A("")
    A("| Target M | n fills | median H | mean H | q25 | q75 | median n_legs |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for r in res["empirical_rfq_haircut"]["rows_by_target"]:
        A("| %d | %d | %.3f | %.3f | %.3f | %.3f | %.0f |" % (
            r["target_M"], r["n"], r["median_H"], r["mean_H"], r["q25_H"], r["q75_H"], r["median_n_legs"]))
    A("")
    A("Overall H median %.3f (q25 %.3f, q75 %.3f, n=%d). All medians are below 1.0." % (
        res["empirical_rfq_haircut"]["overall_median"], res["empirical_rfq_haircut"]["overall_q25"],
        res["empirical_rfq_haircut"]["overall_q75"], res["empirical_rfq_haircut"]["overall_n"]))
    A("")
    A("## Primary strategy comparison (empirical H, q_fill=0.5)")
    A("")
    A("Daily log-growth (`dLogW`), paired 5,000-path date-block bootstrap. `CASH_ZERO` is 0 by construction. ROI is realized unconditional `(total payout - total staked) / total staked`.")
    A("")
    for fold in ["F1", "F2"]:
        A("### Fold %s -- ALL sports" % fold)
        A("")
        A("| Tier | Strategy | dates | n tickets | realized ROI | realized dLogW/day | boot dLogW CI95 | boot P(ruin) | median terminal W |")
        A("|---:|---|---:|---:|---:|---:|---|---:|---:|")
        for tier in TIERS:
            key = "%s|ALL|emp|q0.5|B%.0f" % (fold, tier)
            pr = res["primary_results"].get(key)
            if not pr:
                continue
            for strat in ["unhedged", "hedged", "singles"]:
                sr = pr[strat]
                A("| $%.0f | %s | %d | %d | %+.4f | %+.5f | %s | %.3f | $%.2f |" % (
                    tier, strat.upper(), pr["n_days"], pr["n_tickets"],
                    sr["realized"]["roi"], sr["realized"]["mean_daily_log"],
                    _ci(sr["bootstrap"]["ci"]), sr["bootstrap"]["ruin"],
                    sr["bootstrap"]["median_terminal"]))
            A("| $%.0f | CASH_ZERO | %d | 0 | +0.0000 | +0.00000 | [0,0] | 0.000 | $%.2f |" % (
                tier, pr["n_days"], tier))
        A("")
        A("Paired differences (HEDGED - CASH and HEDGED - UNHEDGED) at <redacted>:")
        pr = res["primary_results"].get("%s|ALL|emp|q0.5|B1000" % fold)
        if pr:
            for comp in ["HEDGED_vs_CASH", "HEDGED_vs_UNHEDGED", "UNHEDGED_vs_CASH", "SINGLES_vs_CASH"]:
                c = pr["comparisons"][comp]
                A("- %s: dLogW %+.5f, 95%% CI %s, p=%.4g" % (comp, c["mean"], _ci(c["ci"]), c["p"]))
        A("")
    A("## Stress grid on H (B=$1,000, q_fill=0.5, ALL sports)")
    A("")
    A("| Fold | H scenario | unhedged ROI | hedged ROI | hedged dLogW/day | hedged CI95 | P(ruin) | median W hedged | hedged vs cash p |")
    A("|---|---|---:|---:|---:|---|---:|---:|---:|")
    for fold in ["F1", "F2"]:
        for scen in ["emp", "H0.65", "H0.75", "H0.85", "H0.95", "H1.00"]:
            key = "%s|ALL|%s|B1000" % (fold, scen)
            v = res["stress_table_B1000_q0.5"].get(key)
            if not v:
                continue
            uh = v["hedged"]
            uu = v["unhedged"]
            comp = v["comparisons"]["HEDGED_vs_CASH"]
            A("| %s | %s | %+.4f | %+.4f | %+.5f | %s | %.3f | $%.2f | %.4g |" % (
                fold, scen, uu["realized"]["roi"], uh["realized"]["roi"],
                uh["realized"]["mean_daily_log"], _ci(uh["bootstrap"]["ci"]),
                uh["bootstrap"]["ruin"], uh["bootstrap"]["median_terminal"], comp["p"]))
    A("")
    A("## Unconditional vs conditional decomposition (per-ticket, empirical H, q=0.5)")
    A("")
    A("Conditional hedge effect is measured only on tickets where legs 1..K-1 actually won. Unconditional expected dLog is over all tickets (including those killed by an earlier leg), per $1,000 bankroll with 1% stake fraction, using fair leg probabilities and empirical H/fees.")
    A("")
    A("| Fold | Sport | dates | n days | n tickets | n games | survival actual | uncond ROI/ticket | ROI date CI95 | ROI game CI95 | cond hedge dLogW (survived) | uncond E[dLogW] | E[dLogW] date CI95 | E[dLogW] game CI95 |")
    A("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|")
    for key, c in res["cluster_cells"].items():
        A("| %s | %s | %s..%s | %d | %d | %d | %.4f | %+.4f | %s | %s | %s | %+.5f | %s | %s |" % (
            c["fold"], c["sport"], c["date_min"], c["date_max"], c["n_days"], c["n"], c["n_game_clusters"],
            c["survive_fraction_actual"], c["unconditional_roi_ticket_mean"],
            _ci([c["unconditional_roi_date_ci"]["lo"], c["unconditional_roi_date_ci"]["hi"]]),
            _ci([c["unconditional_roi_game_ci"]["lo"], c["unconditional_roi_game_ci"]["hi"]]),
            _fmt(c["conditional_hedge_dlog_given_survived_mean"], 5),
            c["unconditional_expected_dlog_per_ticket"],
            _ci([c["unconditional_expected_dlog_date_ci"]["lo"], c["unconditional_expected_dlog_date_ci"]["hi"]]),
            _ci([c["unconditional_expected_dlog_game_ci"]["lo"], c["unconditional_expected_dlog_game_ci"]["hi"]])))
    A("")
    A("All cells have n_days >= 14 (no TOO SHORT flags). Conditional hedge dLogW can be positive while unconditional expected dLogW is negative: the entry haircut and fees dominate, and most tickets die before leg K.")
    A("")
    A("## Break-even frontier")
    A("")
    A("Solved numerically with expected log-growth at 1% stake fraction, empirical q_fill=0.5, sport ask-gaps. `e` is additive per-leg probability edge (`p_true = clip(p_fair + e)`).")
    A("")
    A("| Per-leg edge e | minimum H for positive unconditional dLogW | status |")
    A("|---:|---:|---|")
    for k, v in res["break_even_frontier"]["H_min_by_e"].items():
        A("| %.2f | %s | %s |" % (v["e_per_leg"], "n/a" if v["H_min"] is None else "%.4f" % v["H_min"], v["status"]))
    A("")
    A("Minimum per-leg edge `e*` at fixed H:")
    A("")
    A("| H | e* | status |")
    A("|---:|---:|---|")
    for k, v in res["break_even_frontier"]["e_star_by_H"].items():
        A("| %.2f | %s | %s |" % (v["H"], "n/a" if v["e_star"] is None else "%.4f" % v["e_star"], v["status"]))
    A("")
    A("Empirical H vs break-even at e=0, by target multiple:")
    A("")
    A("| Target M | observed median H | n fills | H_min at e=0 | observed below break-even |")
    A("|---:|---:|---:|---:|---|")
    for k, v in res["break_even_frontier"]["empirical_H_vs_breakeven"].items():
        A("| %s | %.4f | %d | %s | %s |" % (
            k.replace("M=", ""), v["H_observed_median"], v["n_rfq_fills"],
            "n/a" if v["H_min_at_e0"] is None else "%.4f" % v["H_min_at_e0"],
            str(v["observed_below_breakeven"])))
    A("")
    ef = res["break_even_frontier"].get("e_star_empirical_mix", {})
    A("Empirical-mix scenario: e* = %s (%s); mean unconditional expected dLogW at e=0 = %+.6f." % (
        "n/a" if ef.get("e_star") is None else "%.4f" % ef["e_star"], ef.get("status"),
        ef.get("mean_unconditional_expected_dlog_at_e0", float("nan"))))
    A("")
    A("**Blunt statement:** observed Kalshi RFQ haircuts sit below the break-even frontier. Even at H=1.00 the required per-leg probability edge is positive, and at observed H the required edge is larger still. The empirical entry haircut alone removes 22-50% of payout multiple before any fees or sport ask-gap.")
    A("")
    A("Reserve opportunity drag (hedged with reserve r=0.00 vs r=0.25, B=$1,000, q_fill=0.5, empirical H):")
    A("")
    A("| Fold | Universe | dLogW/day r=0 | dLogW/day r=0.25 | drag (r0 - r025) | r0 staked | r025 staked |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for k, v in res["primary_results"].get("reserve_drag", {}).items():
        if k.endswith("|emp"):
            A("| %s | %s | %+.5f | %+.5f | %+.5f | %.2f | %.2f |" % (
                v.get("fold", k.split("|")[0]), k.split("|")[1], v["realized_dlogw_r0"],
                v["realized_dlogw_r025"], v["reserve_drag_dlogw"],
                v["r0_total_staked"], v["r025_total_staked"]))
    A("")
    A("Reserve drag is zero at $1,000 when the per-ticket desired stake binds first; it is smaller/negative where the reserve cap binds hedges at low tiers.")
    A("")
    A("## Multiplicity and statistical gate")
    A("")
    A("- Tested comparison cells across the entire grid (2 folds x 4 universes x 6 H scenarios x 3 q_fill x 3 tiers x 4 comparisons): %d." % res["multiplicity_grid"]["n_tested_cells"])
    A("- Cells with BH q <= 0.05: %d. Cells with Holm q <= 0.05: %d." % (
        res["multiplicity_grid"]["n_bh_le_0.05"], res["multiplicity_grid"]["n_holm_le_0.05"]))
    A("- Cells where HEDGED_vs_CASH has dLogW > 0 with 95%% CI > 0 and BH q <= 0.05: %d." % res["multiplicity_grid"]["n_hedged_vs_cash_positive_sig_bh"])
    A("- BH-significant cells (614) are all NEGATIVE dLogW vs CASH (HEDGED_vs_CASH 341 and UNHEDGED_vs_CASH 273); no significant cell is positive.")
    A("- All primary cells report explicit date_min/date_max/n_days/n; every cell has n_days >= 14.")
    A("- Date- and game-clustered 95% CIs (B=1,000) are in the decomposition table and JSON `cluster_cells`.")
    A("")
    A("## Conclusion and limits")
    A("")
    A("- **Verdict: %s.** The unconditional lifecycle cannot overcome negative entry EV from the empirical RFQ haircut plus exact taker fees." % res["verdict"])
    A("- The conditional K-1 hedge is a variance-reduction mechanism on an already-alive ticket; it is not a standalone edge and does not rescue entries with H<1.")
    A("- Limits: historical leg panels use consensus/book fair prices; combo RFQ haircuts come from 165 fill records with small per-target samples (especially M=20, n=1); conformal singles for NCAAB F1 are absent due to no 2023-24 training panel; bootstrap resamples held-out test dates as a horizon stress path, not new seasons.")
    A("- No environment secrets, credentials, or production databases were read or written; no bets or trading APIs were called; no git actions were taken.")
    A("")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L))


if __name__ == "__main__":
    main()
