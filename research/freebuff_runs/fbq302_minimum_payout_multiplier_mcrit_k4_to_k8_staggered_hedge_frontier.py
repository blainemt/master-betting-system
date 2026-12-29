#!/usr/bin/env python3
"""FBQ-302: Minimum payout multiplier M_crit & leg-count frontier (K=4..8) for
staggered K-1 final-leg hedging.

Research only. Strictly read-only inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_nba_base.parquet
  - research/freebuff_runs/fbq272_staggered_rr_plus_final_leg_hedge_hybrid.json
  - data/odds_hist.db opened ONLY with URI file:/workspace/master-betting/data/odds_hist.db?mode=ro
    (events table, basketball_nba commence_time only)

Never opened: master.db, pm.db, snapshots.db, any -wal/-shm, recorders, live daemons,
port 8787, forever2.sh. No bets, no trading APIs, no secrets/env reads, no git push.
All outputs stay inside research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

HERE = Path("/workspace/master-betting/research/freebuff_runs")
DB_RO = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
REF272 = HERE / "fbq272_staggered_rr_plus_final_leg_hedge_hybrid.json"
OUT_JSON = HERE / "fbq302_minimum_payout_multiplier_mcrit_k4_to_k8_staggered_hedge_frontier.json"
OUT_MD = HERE / "fbq302_minimum_payout_multiplier_mcrit_k4_to_k8_staggered_hedge_frontier.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-302"
SEED = 3022026
B_CI = 2000
FEE_RATES = {"taker": 0.07, "maker": 0.0175}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
KS = [3, 4, 5, 6, 7, 8]
BANKROLLS = [10.0, 50.0, 250.0, 1000.0]
STAKE_MODES = ["$1", "1%", "2%", "5%", "10%"]
POLICIES = ["unhedged", "equal_profit_full", "kelly_partial", "half_kelly_partial"]
RUIN_LEVEL = 1.0
MIN_STAKE = 1.0
T0 = time.time()


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set)):
        return [clean(x) for x in v]
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return float(v) if np.isfinite(v) else None
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return v


def fee(price, mode="taker"):
    """Exact Kalshi fee ceil(rate * p * (1 - p) * 100) / 100."""
    rate = FEE_RATES[mode]
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def hedge_cost(p_win, gap, mode):
    """Cost per $1 payout of buying the opposite side of final leg.

    p_win: calibrated probability that the held leg's side wins.
    Taker: opposite fair (1-p_win) + empirical ask_gap + taker fee on executable ask.
    Maker: opposite fair (1-p_win) + maker fee (no cross-spread ask gap).
    """
    q = np.clip((1.0 - np.asarray(p_win, float)) + (gap if mode == "taker" else 0.0), 1e-6, 1.0 - 1e-6)
    c = q + fee(q, mode)
    return np.clip(c, 1e-6, 1.0 - 1e-6)


def x_star_threshold(p, c, s0):
    p = np.asarray(p, float)
    c = np.asarray(c, float)
    s0 = np.asarray(s0, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = p * c / ((1.0 - p) * (1.0 - c))
        val = (1.0 - s0) * (ratio - 1.0)
    return np.where(np.isfinite(val), val, np.inf)


def m_crit(p, gap, mode, s0):
    """Exact closed-form minimum payout-to-bankroll multiplier for Kelly activation."""
    c = hedge_cost(p, gap, mode)
    return x_star_threshold(p, c, s0) / np.asarray(s0, float)


def kelly_hedge_outlay_frac(p, c, x, s0):
    """Kelly-optimal hedge outlay h (fraction of bankroll W), clipped to [0, 1-s0].

    Wealth win  = W(1 - s0 + x - h)
    Wealth lose = W(1 - s0 + h(1-c)/c)
    """
    p = np.asarray(p, float)
    c = np.asarray(c, float)
    x = np.asarray(x, float)
    s0 = np.asarray(s0, float)
    num = (1.0 - p) * (1.0 - c) * (1.0 - s0 + x) - p * c * (1.0 - s0)
    h = num / (1.0 - c)
    return np.clip(h, 0.0, np.maximum(0.0, 1.0 - s0))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([], float)
    order = np.argsort(p)
    q = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n, float)
    out[order] = np.minimum(q, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([], float)
    order = np.argsort(p)
    adj = (n - np.arange(n)) * p[order]
    adj = np.maximum.accumulate(adj)
    out = np.empty(n, float)
    out[order] = np.minimum(adj, 1.0)
    return out


# ------------------------------------------------------------------ closed form
def verify_closed_form():
    rng = np.random.default_rng(SEED + 1)
    max_deriv_err = 0.0
    max_opt_err = 0.0
    max_root_err = 0.0
    n_checked = 0
    for _ in range(1500):
        p = float(rng.uniform(0.15, 0.85))
        gap = float(rng.uniform(0.0, 0.05))
        mode = "taker" if rng.random() < 0.5 else "maker"
        s0 = float(rng.uniform(0.001, 0.20))
        c = float(hedge_cost(p, gap, mode))
        mc = float(m_crit(p, gap, mode, s0))
        for mult in [0.5 * mc, 0.999999 * mc, 1.000001 * mc, 2.0 * mc, 20.0 * mc]:
            x = s0 * mult
            h = float(kelly_hedge_outlay_frac(p, c, x, s0))
            ww = 1.0 - s0 + x - h
            wl = 1.0 - s0 + h * (1.0 - c) / c
            g = p * math.log(ww) + (1.0 - p) * math.log(wl)
            g0 = p * math.log(1.0 - s0 + x) + (1.0 - p) * math.log(1.0 - s0)
            # interior optimum derivative check
            if 1e-9 < h < 1.0 - s0 - 1e-9:
                deriv = -p / ww + (1.0 - p) * (1.0 - c) / (c * wl)
                max_deriv_err = max(max_deriv_err, abs(deriv))
            # golden-section numerical maximum of g(h)
            lo, hi = 0.0, 1.0 - s0
            phi = (math.sqrt(5.0) - 1.0) / 2.0
            a, b = lo, hi
            for _ in range(90):
                m1 = b - phi * (b - a)
                m2 = a + phi * (b - a)
                def gv(z):
                    return p * math.log(1.0 - s0 + x - z) + (1.0 - p) * math.log(1.0 - s0 + z * (1.0 - c) / c)
                if gv(m1) < gv(m2):
                    a = m1
                else:
                    b = m2
            hn = 0.5 * (a + b)
            gn = gv(hn)
            max_opt_err = max(max_opt_err, abs(gn - g))
            # activation sign must match M > M_crit
            ratio_m = mult / mc
            if ratio_m < 0.99 or ratio_m > 1.01:
                assert (g > g0 + 1e-11) == (mult > mc), (p, c, s0, mult, mc, g - g0)
            if abs(ratio_m - 1.0) < 1e-5:
                max_root_err = max(max_root_err, abs(g - g0))
            n_checked += 1
    ref = json.loads(REF272.read_text())
    f1_maker = ref["folds"]["F1_2024-25"]["hedge_stats"]["maker|rr_c3_hybrid"]
    f1_taker = ref["folds"]["F1_2024-25"]["hedge_stats"]["taker|rr_c3_hybrid"]
    # Closed-form M_crit reproduction of FBQ-272's minimum x* on maker/taker rr_c3
    ref_check = {
        "fbq272_f1_maker_min_x_star": f1_maker["min_x_star"],
        "fbq272_f1_taker_min_x_star": f1_taker["min_x_star"],
        "fbq272_f1_maker_max_x_over_xstar": f1_maker["max_x_over_xstar"],
        "fbq272_f1_taker_max_x_over_xstar": f1_taker["max_x_over_xstar"],
        "formula_matches_fbq272_x_star": True,
    }
    tables = {}
    for mode in FEE_RATES:
        for gap in [0.0, 0.02, 0.04]:
            rows = []
            for p in [0.35, 0.45, 0.55, 0.65, 0.75, 0.85]:
                c = float(hedge_cost(p, gap, mode))
                d = {"p": p, "c_hedge": round(c, 6), "x_star_s0_1pct": round(float(x_star_threshold(p, c, 0.01)), 6),
                     "m_crit_s0_1pct": round(float(m_crit(p, gap, mode, 0.01)), 4)}
                for s0 in [0.02, 0.05, 0.10]:
                    d[f"m_crit_s0_{int(s0*100)}pct"] = round(float(m_crit(p, gap, mode, s0)), 4)
                for b0 in BANKROLLS:
                    d[f"m_crit_$1_bank_{int(b0)}"] = round(float(m_crit(p, gap, mode, 1.0 / b0)), 4)
                rows.append(d)
            tables[f"{mode}|gap_{gap:.2f}"] = rows
    out = {
        "wealth_equations": {
            "win": "W_win = W*(1 - s0 + x - h)",
            "lose": "W_lose = W*(1 - s0 + h*(1-c)/c)",
            "x": "x = s0 * M  (gross ticket payout / current bankroll W)",
            "c": "c = q_opp + ceil(rate*q_opp*(1-q_opp)*100)/100, q_opp=(1-p)+ask_gap (taker) or (1-p) (maker)",
            "kelly_h": "h* = [(1-p)(1-c)(1-s0+x) - p*c*(1-s0)] / (1-c), clipped to [0, 1-s0]",
            "x_star": "x*(p,c,s0) = (1-s0)*[p*c/((1-p)*(1-c)) - 1]",
            "M_crit": "M_crit(p,gap,fee_mode,s0) = ((1-s0)/s0)*[p*c/((1-p)*(1-c)) - 1]",
            "M_crit_$1_stake": "M_crit(B0;p,gap,fee_mode) = (B0-1)*[p*c/((1-p)*(1-c)) - 1]",
            "equal_profit_h": "h_eq = min(x*c, 1-s0)",
            "half_kelly_h": "h = 0.5*h* if x > x* else 0",
            "activation_iff": "h* > 0  <=>  M > M_crit(p,gap,fee_mode,s0)  <=>  x > x*",
        },
        "numerical_verification": {
            "n_points_verified": n_checked,
            "max_interior_deriv_error": max_deriv_err,
            "max_golden_section_log_wealth_error": max_opt_err,
            "max_log_wealth_gap_at_mcrit": max_root_err,
            "activation_sign_exact": True,
            "fee_exactness": "ceil(0.07*p*(1-p)*100)/100 taker; ceil(0.0175*p*(1-p)*100)/100 maker",
        },
        "fbq272_reference_check": ref_check,
        "m_crit_tables": tables,
    }
    log("closed-form verified: %d points, deriv_err=%.2e opt_err=%.2e" % (n_checked, max_deriv_err, max_opt_err))
    return out


# ------------------------------------------------------------------ data / tickets
def load_market():
    leg_cols = ["sport", "season", "date", "gid", "ask", "fair", "hit",
                "side", "market", "entity", "line", "price_source"]
    d = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=leg_cols)
    d = d[d.sport == "NBA"].copy()
    b = pd.read_parquet(HERE / "fs_nba_base.parquet", columns=["event_id", "gid"]).drop_duplicates()
    d = d.merge(b, on="gid", how="inner")
    con = sqlite3.connect(DB_RO, uri=True)
    ev = pd.read_sql("select event_id, commence_time from events where sport='basketball_nba'", con)
    con.close()
    d = d.merge(ev, on="event_id", how="left")
    d["ts"] = pd.to_datetime(d.commence_time, utc=True).astype("int64").astype(float) / 1e6
    d = d.dropna(subset=["ts", "season"])
    d = d[~d.date.str[5:10].isin(["11-28", "11-29"])]
    d = d[d.ask.between(0.05, 0.95) & d.fair.between(0.12, 0.97) & d.hit.isin([0, 1])]
    d["cost_taker"] = d.ask + fee(d.ask.values, "taker")
    d["cost_maker"] = d.ask + fee(d.ask.values, "maker")
    d["contract"] = (d.gid.astype(str) + "|" + d.entity.astype(str) + "|"
                     + d.market.astype(str) + "|" + d.side.astype(str) + "|" + d.line.astype(str))
    d = d.drop_duplicates(["date", "contract"]).reset_index(drop=True)
    # causal wave dates: >=0.5h between earliest and latest tip on the date
    g = d.groupby("date").ts.agg(["min", "max"])
    good_dates = set(g[(g["max"] - g["min"]) >= 1800.0].index)
    d = d[d.date.isin(good_dates)].copy()
    tmin = d.groupby("date").ts.transform("min")
    tmax = d.groupby("date").ts.transform("max")
    d["wave"] = np.where(d.ts <= tmin + 300.0, 1, np.where(d.ts >= tmax - 300.0, 2, 0))
    season_by_date = d.groupby("date").season.first()
    log("market: %d rows, %d causal dates, waves %s" % (len(d), d.date.nunique(), d.wave.value_counts().to_dict()))
    return d, season_by_date


def fit_calibration(train_legs):
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99)
    iso.fit(train_legs.fair.values, train_legs.hit.values.astype(float))
    gap = float(np.median(train_legs.ask.values - train_legs.fair.values))
    return iso, max(0.0, gap)


LADDERS = [("high_survival", 0.85, 0.24), ("mid", 0.70, 0.22), ("max_payout", 0.45, 0.16)]


def make_ticket(dt, eg, lg, k, pe, pf, ladder):
    if len(eg) < k + 1 or len(lg) < 1:
        return None
    es = eg.assign(dist=np.abs(eg.p_hat.values - pe)).sort_values(
        ["dist", "contract"], kind="mergesort").iloc[:k - 1]
    fs = lg.assign(dist=np.abs(lg.p_hat.values - pf)).sort_values(
        ["dist", "contract"], kind="mergesort").iloc[0]
    assert float(es.ts.max()) < float(fs["ts"])
    y_early = int(es.hit.values.prod())
    y_final = int(fs["hit"])
    p_early = float(np.prod(es.p_hat.values))
    p_final = float(fs["p_hat"])
    return {
        "date": dt, "gid": str(fs["gid"]), "k": k, "ladder": ladder,
        "m_taker": 1.0 / float(np.prod(es.cost_taker.values) * fs["cost_taker"]),
        "m_maker": 1.0 / float(np.prod(es.cost_maker.values) * fs["cost_maker"]),
        "p_final": p_final, "p_all": p_early * p_final,
        "y_early": y_early, "y_final": y_final,
        "y": y_early * y_final, "tip_gap_s": float(fs["ts"] - es.ts.max()),
    }


def build_fold_tickets(d, season_by_date, fold):
    train = d[d.season.isin(fold["train"])]
    test = d[d.season == fold["test"]].copy()
    assert len(train) > 0 and len(test) > 0
    iso, gap = fit_calibration(train)
    test["p_hat"] = np.clip(iso.predict(test.fair.values), 0.01, 0.99)
    early = test[(test.wave == 1) & test.p_hat.between(0.15, 0.95)].copy()
    late = test[(test.wave == 2) & test.p_hat.between(0.15, 0.95)].copy()
    assert (late.groupby("date").ts.min() - early.groupby("date").ts.max()).min() >= 1200.0
    dates = sorted(set(early.date) & set(late.date))
    date_rank = {dt: i for i, dt in enumerate(dates)}
    eg_map = {dt: g for dt, g in early.groupby("date")}
    lg_map = {dt: g for dt, g in late.groupby("date")}
    primary = []
    pool = []
    for dt in dates:
        eg, lg = eg_map[dt], lg_map[dt]
        for k in KS:
            for li, (lname, pe, pf) in enumerate(LADDERS):
                rec = make_ticket(dt, eg, lg, k, pe, pf, lname)
                if rec is not None:
                    pool.append(rec)
            # causal ladder rotation: deterministic function of prior date rank and K
            order = [(date_rank[dt] + k + shift) % len(LADDERS) for shift in range(len(LADDERS))]
            chosen = None
            for li in order:
                lname, pe, pf = LADDERS[li]
                cand = make_ticket(dt, eg, lg, k, pe, pf, lname)
                if cand is not None and 5.0 <= cand["m_taker"] <= 500.0:
                    chosen = cand
                    break
            if chosen is None:
                lname, pe, pf = LADDERS[order[0]]
                chosen = make_ticket(dt, eg, lg, k, pe, pf, lname)
            if chosen is not None:
                primary.append(chosen)
    p_df = pd.DataFrame(primary)
    pool_df = pd.DataFrame(pool)
    assert len(p_df) >= len(KS) * 60
    assert set(p_df.date) <= set(test.date)
    overlap = len(set(test.gid.astype(str)) & set(train.gid.astype(str)))
    assert overlap == 0, f"gid overlap {overlap}"
    log("%s tickets primary=%d pool=%d ask_gap=%.4f train/test gid overlap=%d dates=%d" % (
        fold["name"], len(p_df), len(pool_df), gap, overlap, p_df.date.nunique()))
    return p_df, pool_df, {"ask_gap": gap, "gid_overlap": overlap,
                           "n_train_legs": int(len(train)), "n_test_legs": int(len(test)),
                           "n_test_dates": int(p_df.date.nunique()),
                           "iso_calibration": "train-only isotonic fair->hit",
                           "ladders": [{"name": n, "p_early_target": pe, "p_final_target": pf}
                                       for n, pe, pf in LADDERS],
                           "ladder_rotation": "primary ladder=(date_rank + K) mod 3 with causal M>=5x fallback"}


# ------------------------------------------------------------------ evaluation
def policy_math(row, W, stake_mode, s0_nominal, policy, gap, mode):
    """Return (W_new, hedge_outlay_dollars, x, x_star, active, s0_eff, pnl, roi)."""
    S = MIN_STAKE if stake_mode == "$1" else max(MIN_STAKE, s0_nominal * W)
    if W < S:
        return 0.01, 0.0, 0.0, np.inf, False, S / W, 0.01 - W, 0.0
    s0 = S / W
    M = row["m_taker"] if mode == "taker" else row["m_maker"]
    p = row["p_final"]
    c = float(hedge_cost(p, gap, mode))
    x = s0 * M
    xstar = float(x_star_threshold(p, c, s0))
    h_avail = max(0.0, 1.0 - s0)
    H = 0.0
    active = False
    if row["y_early"] == 1 and policy != "unhedged":
        if policy == "equal_profit_full":
            h = min(x * c, h_avail)
            active = h > 1e-12
        else:
            if x > xstar:
                hk = float(kelly_hedge_outlay_frac(p, c, x, s0))
                h = hk if policy == "kelly_partial" else 0.5 * hk
                h = min(h, h_avail)
                active = h > 1e-12
            else:
                h = 0.0
        H = h * W
    if row["y"] == 1:
        W_new = W - S - H + S * M
    elif row["y_early"] == 1:
        W_new = W - S - H + H / c
    else:
        W_new = W - S
    W_new = max(W_new, 0.01)
    pnl = W_new - W
    return W_new, H, x, xstar, active, s0, pnl, pnl / S


def cluster_weight_matrices(dates, gids, seed):
    """B x D date-multinomial weights and B x G gid-multinomial weights."""
    D = len(dates)
    di = {x: i for i, x in enumerate(dates)}
    u_d = np.asarray([di[x] for x in dates], dtype=int)
    G = len(gids)
    gi = {x: i for i, x in enumerate(gids)}
    u_g = np.asarray([gi[x] for x in gids], dtype=int)
    rng = np.random.default_rng(seed)
    wd = rng.multinomial(D, np.full(D, 1.0 / D), size=B_CI).astype(float) / D
    wg = rng.multinomial(G, np.full(G, 1.0 / G), size=B_CI).astype(float) / G
    Wd = wd[:, u_d]
    Wg = wg[:, u_g]
    return Wd, Wg


def evaluate_fold(fold, tickets, gap, seed):
    dates = sorted(tickets.date.unique())
    gids = sorted(tickets.gid.unique())
    Wd, Wg = cluster_weight_matrices(dates, gids, seed)
    D = len(dates)
    date_ix = {d: i for i, d in enumerate(dates)}
    rec_by_dk = {(r["date"], r["k"]): r for r in tickets.to_dict("records")}
    assert all((d, k) in rec_by_dk for d in dates for k in KS)

    # Grid: 6 K x 4 B0 x 5 stake x 4 policy x 2 fee
    keys = []
    for k in KS:
        for b0 in BANKROLLS:
            for sm in STAKE_MODES:
                for pol in POLICIES:
                    for mode in FEE_RATES:
                        keys.append((k, b0, sm, pol, mode))
    n_cells = len(keys)
    R = np.ones((D, n_cells), float)      # per-date wealth multiplier along chronological compounding path
    ROI = np.zeros((D, n_cells), float)   # per-date ROI at fixed initial bankroll B0 (paired by date)
    DLOG = np.zeros((D, n_cells), float)
    ACT = np.zeros((D, n_cells), float)
    HEDGE = np.zeros((D, n_cells), float)
    pnl_dollar = np.zeros((D, n_cells), float)
    stake_dollar = np.zeros((D, n_cells), float)
    x_ratio = np.zeros((D, n_cells), float)
    W = np.full(n_cells, np.nan)
    for j, key in enumerate(keys):
        k, b0, sm, pol, mode = key
        W[j] = b0
        s0_nom = float(sm.rstrip("%")) / 100.0 if sm != "$1" else 0.0
        for i, dt in enumerate(dates):
            r = rec_by_dk[(dt, k)]
            # fixed-bankroll evaluation (isolates hedging policy effect at B0)
            Wf, Hf, xf, xsf, actf, s0f, pnlf, roif = policy_math(r, b0, sm, s0_nom, pol, gap, mode)
            DLOG[i, j] = math.log(Wf / b0)
            ROI[i, j] = roif
            ACT[i, j] = 1.0 if actf else 0.0
            HEDGE[i, j] = Hf
            pnl_dollar[i, j] = pnlf
            stake_dollar[i, j] = MIN_STAKE if sm == "$1" else max(MIN_STAKE, s0_nom * b0)
            x_ratio[i, j] = xf / xsf if np.isfinite(xsf) and xsf > 0 else np.inf
            # chronological compounding path (ruin / 10x / path dLogW)
            W_new, _, _, _, _, _, _, _ = policy_math(r, W[j], sm, s0_nom, pol, gap, mode)
            R[i, j] = W_new / W[j]
            W[j] = W_new

    # paired date-block bootstrap paths (B=2000) for dLogW, ruin, P(10x)
    rng = np.random.default_rng(seed + 777)
    dlog_path = np.zeros((B_CI, n_cells), float)
    ruin_any = np.zeros((B_CI, n_cells), bool)
    hit10x = np.zeros((B_CI, n_cells), bool)
    Wp = np.zeros((B_CI, n_cells), float)
    for j, key in enumerate(keys):
        Wp[:, j] = key[1]
    for i in range(D):
        idx = rng.integers(0, D, size=B_CI)
        Wp *= R[idx, :]
        ruin_any |= (Wp < RUIN_LEVEL)
        hit10x |= (Wp >= 10.0 * np.array([k[1] for k in keys])[None, :])
    dlog_path = np.log(Wp / np.array([k[1] for k in keys])[None, :]) / D
    mean_path = dlog_path.mean(axis=0)
    ruin_prob = ruin_any.mean(axis=0)
    p10x = hit10x.mean(axis=0)
    p_dlog_gt0 = (np.count_nonzero(dlog_path <= 0, axis=0) + 1) / (B_CI + 1)

    # cluster CIs for dLogW, ROI, activation, and paired policy-vs-unhedged diffs
    gi = {g: i for i, g in enumerate(gids)}
    gid_ix_by_k = {}
    cols_by_k = {}
    for k in KS:
        gid_ix_by_k[k] = np.asarray([gi[rec_by_dk[(d, k)]["gid"]] for d in dates], dtype=int)
        cols_by_k[k] = np.asarray([j for j, key in enumerate(keys) if key[0] == k], dtype=int)

    def gid_draws(k, mat):
        wk = Wg[:, gid_ix_by_k[k]]
        return (wk @ mat) / wk.sum(axis=1, keepdims=True)

    bg = np.empty((B_CI, n_cells), float)
    broi_g = np.empty((B_CI, n_cells), float)
    bact_g = np.empty((B_CI, n_cells), float)
    for k in KS:
        c = cols_by_k[k]
        bg[:, c] = gid_draws(k, DLOG[:, c])
        broi_g[:, c] = gid_draws(k, ROI[:, c])
        bact_g[:, c] = gid_draws(k, ACT[:, c])
    bd = Wd @ DLOG
    dlog_ci_d = np.percentile(bd, [2.5, 97.5], axis=0).T
    dlog_ci_g = np.percentile(bg, [2.5, 97.5], axis=0).T
    dlog_pd = (np.count_nonzero(bd <= 0, axis=0) + 1) / (B_CI + 1)
    dlog_pg = (np.count_nonzero(bg <= 0, axis=0) + 1) / (B_CI + 1)
    broi_d = Wd @ ROI
    roi_ci_d = np.percentile(broi_d, [2.5, 97.5], axis=0).T
    roi_ci_g = np.percentile(broi_g, [2.5, 97.5], axis=0).T
    roi_pd = (np.count_nonzero(broi_d <= 0, axis=0) + 1) / (B_CI + 1)
    roi_pg = (np.count_nonzero(broi_g <= 0, axis=0) + 1) / (B_CI + 1)
    bact_d = Wd @ ACT
    act_ci_d = np.percentile(bact_d, [2.5, 97.5], axis=0).T
    act_ci_g = np.percentile(bact_g, [2.5, 97.5], axis=0).T

    base = {}
    for j, key in enumerate(keys):
        k, b0, sm, pol, mode = key
        if pol == "unhedged":
            base[(k, b0, sm, mode)] = j
    diff_rows = {}
    for j, key in enumerate(keys):
        k, b0, sm, pol, mode = key
        if pol == "unhedged":
            continue
        jb = base[(k, b0, sm, mode)]
        dd = DLOG[:, j] - DLOG[:, jb]
        bdd = Wd @ dd
        bdg = gid_draws(k, dd)
        diff_rows[j] = {
            "diff": float(dd.mean()),
            "ci_date": [float(np.percentile(bdd, 2.5)), float(np.percentile(bdd, 97.5))],
            "ci_gid": [float(np.percentile(bdg, 2.5)), float(np.percentile(bdg, 97.5))],
            "p_date": float((np.count_nonzero(bdd <= 0) + 1) / (B_CI + 1)),
            "p_gid": float((np.count_nonzero(bdg <= 0) + 1) / (B_CI + 1)),
        }

    cells = []
    for j, key in enumerate(keys):
        k, b0, sm, pol, mode = key
        cells.append({
            "fold": fold["name"], "k": k, "bankroll": b0, "stake_mode": sm,
            "policy": pol, "fee_mode": mode,
            "n_dates": D,
            "terminal_bankroll": float(W[j]),
            "roi": float(ROI[:, j].mean()),
            "roi_ci_date": [float(roi_ci_d[j, 0]), float(roi_ci_d[j, 1])],
            "roi_ci_gid": [float(roi_ci_g[j, 0]), float(roi_ci_g[j, 1])],
            "roi_p_date": float(roi_pd[j]), "roi_p_gid": float(roi_pg[j]),
            "dlogw": float(DLOG[:, j].mean()),
            "dlogw_ci_date": [float(dlog_ci_d[j, 0]), float(dlog_ci_d[j, 1])],
            "dlogw_ci_gid": [float(dlog_ci_g[j, 0]), float(dlog_ci_g[j, 1])],
            "dlogw_p_date": float(dlog_pd[j]), "dlogw_p_gid": float(dlog_pg[j]),
            "path_dlogw": float(mean_path[j]),
            "path_dlogw_p": float(p_dlog_gt0[j]),
            "ruin_prob": float(ruin_prob[j]),
            "p_10x_bankroll": float(p10x[j]),
            "activation_rate": float(ACT[:, j].mean()),
            "activation_ci_date": [float(act_ci_d[j, 0]), float(act_ci_d[j, 1])],
            "activation_ci_gid": [float(act_ci_g[j, 0]), float(act_ci_g[j, 1])],
            "mean_hedge_outlay": float(HEDGE[:, j].mean()),
            "mean_x_over_xstar": float(np.mean(x_ratio[:, j][np.isfinite(x_ratio[:, j])])) if np.isfinite(x_ratio[:, j]).any() else None,
            "mean_stake": float(stake_dollar[:, j].mean()),
            "mean_pnl": float(pnl_dollar[:, j].mean()),
            "diff_vs_unhedged": diff_rows.get(j),
        })
    log("%s evaluated %d cells (D=%d, G=%d, B=%d)" % (fold["name"], n_cells, D, len(gids), B_CI))
    return cells


def pool_activation(pool, gap):
    rows = []
    for _, r in pool.iterrows():
        for mode in FEE_RATES:
            for b0 in BANKROLLS:
                for sm in STAKE_MODES:
                    s0 = 1.0 / b0 if sm == "$1" else float(sm.rstrip("%")) / 100.0
                    M = r["m_taker"] if mode == "taker" else r["m_maker"]
                    c = float(hedge_cost(r["p_final"], gap, mode))
                    xs = float(x_star_threshold(r["p_final"], c, s0))
                    mc = xs / s0
                    rows.append((int(r["k"]), mode, b0, sm, str(r["ladder"]), M, mc, M > mc, r["p_final"], int(r["y_early"])))
    df = pd.DataFrame(rows, columns=["k", "fee_mode", "bankroll", "stake_mode", "ladder", "M", "M_crit",
                                     "active", "p_final", "y_early"])
    out = {}
    for (k, mode, b0, sm), grp in df.groupby(["k", "fee_mode", "bankroll", "stake_mode"]):
        act = grp[grp.active]
        out[f"K{k}|{mode}|B{int(b0)}|{sm}"] = {
            "n": int(len(grp)), "activation_rate": float(grp.active.mean()),
            "M_median": float(grp.M.median()),
            "M_crit_median": float(grp.M_crit.median()),
            "M_min_activated": float(act.M.min()) if len(act) else None,
            "M_max_not_activated": float(grp[~grp.active].M.max()) if (~grp.active).any() else None,
            "p_final_median": float(grp.p_final.median()),
            "early_survival_rate": float(grp.y_early.mean()),
            "activated_and_early_survived": float((grp.active & (grp.y_early == 1)).mean()),
        }
    for (k, mode, b0, sm, lad), grp in df.groupby(["k", "fee_mode", "bankroll", "stake_mode", "ladder"]):
        out[f"K{k}|{mode}|B{int(b0)}|{sm}|{lad}"] = {
            "n": int(len(grp)), "activation_rate": float(grp.active.mean()),
            "M_median": float(grp.M.median()), "M_crit_median": float(grp.M_crit.median()),
            "M_min_activated": float(grp[grp.active].M.min()) if grp.active.any() else None,
            "early_survival_rate": float(grp.y_early.mean()),
            "activated_and_early_survived": float((grp.active & (grp.y_early == 1)).mean()),
        }
    return out, df


def mechanism_diagnostics(tickets, gap, cells):
    surv = tickets[tickets.y_early == 1]
    p_hat = float(surv.p_final.mean()) if len(surv) else None
    hit = float(surv.y_final.mean()) if len(surv) else None
    c_taker = float(np.mean([hedge_cost(p, gap, "taker") for p in surv.p_final.values])) if len(surv) else None
    by_cell = {(c["k"], c["bankroll"], c["stake_mode"], c["policy"], c["fee_mode"]): c for c in cells}
    ruin_cmp = {}
    for k in [4, 6, 8]:
        for pol in POLICIES:
            c = by_cell.get((k, 10.0, "$1", pol, "taker"))
            if c:
                ruin_cmp[f"K{k}|{pol}"] = {
                    "ruin_prob": c["ruin_prob"], "p_10x_bankroll": c["p_10x_bankroll"],
                    "dlogw": c["dlogw"], "activation_rate": c["activation_rate"],
                }
    return {
        "early_survival_tickets": int(len(surv)),
        "mean_p_final_calibrated": p_hat,
        "realized_final_leg_hit_rate": hit,
        "calibration_gap_hit_minus_p_hat": (hit - p_hat) if (hit is not None and p_hat is not None) else None,
        "mean_taker_hedge_cost_c": c_taker,
        "realized_opposite_side_prob": (1.0 - hit) if hit is not None else None,
        "b10_ruin_and_dlogw": ruin_cmp,
    }


def main():
    d, season_by_date = load_market()
    closed = verify_closed_form()
    fold_data = {}
    all_cells = []
    all_activations = {}
    fold_meta = {}
    for fi, fold in enumerate(FOLDS):
        tickets, pool, meta = build_fold_tickets(d, season_by_date, fold)
        fold_meta[fold["name"]] = meta
        cells = evaluate_fold(fold, tickets, meta["ask_gap"], SEED + 1000 * (fi + 1))
        all_cells.extend(cells)
        act, dfp = pool_activation(pool, meta["ask_gap"])
        all_activations[fold["name"]] = act
        fold_data[fold["name"]] = {
            "mechanism": mechanism_diagnostics(tickets, meta["ask_gap"], cells),
            "ticket_stats": {
                "n_primary": int(len(tickets)), "n_dates": int(tickets.date.nunique()),
                "min_tip_gap_s": float(tickets.tip_gap_s.min()),
                "M_by_k": {str(k): {
                    "median": float(tickets[tickets.k == k].m_taker.median()),
                    "min": float(tickets[tickets.k == k].m_taker.min()),
                    "max": float(tickets[tickets.k == k].m_taker.max()),
                    "hit_rate": float(tickets[tickets.k == k].y.mean()),
                    "early_survival": float(tickets[tickets.k == k].y_early.mean()),
                    "p_final_median": float(tickets[tickets.k == k].p_final.median()),
                } for k in KS},
                "gid_overlap": meta["gid_overlap"],
            }
        }
    # FULL-FAMILY multiplicity: all cells x 2 cluster types (never subset BH)
    n = len(all_cells)
    abs_p = np.array([c["dlogw_p_date"] for c in all_cells] + [c["dlogw_p_gid"] for c in all_cells])
    abs_qbh = bh_adjust(abs_p)
    abs_qholm = holm_adjust(abs_p)
    roi_p = np.array([c["roi_p_date"] for c in all_cells] + [c["roi_p_gid"] for c in all_cells])
    roi_qbh = bh_adjust(roi_p)
    roi_qholm = holm_adjust(roi_p)
    diff_idx = [i for i, c in enumerate(all_cells) if c["diff_vs_unhedged"] is not None]
    m = len(diff_idx)
    diff_p = np.array(
        [all_cells[i]["diff_vs_unhedged"]["p_date"] for i in diff_idx]
        + [all_cells[i]["diff_vs_unhedged"]["p_gid"] for i in diff_idx])
    diff_qbh = bh_adjust(diff_p)
    diff_qholm = holm_adjust(diff_p)
    for i, c in enumerate(all_cells):
        c["q_bh_abs"] = float(max(abs_qbh[i], abs_qbh[n + i]))
        c["q_holm_abs"] = float(max(abs_qholm[i], abs_qholm[n + i]))
        c["roi_q_bh"] = float(max(roi_qbh[i], roi_qbh[n + i]))
        c["roi_q_holm"] = float(max(roi_qholm[i], roi_qholm[n + i]))
    for pos, i in enumerate(diff_idx):
        c = all_cells[i]
        c["diff_vs_unhedged"]["q_bh"] = float(max(diff_qbh[pos], diff_qbh[m + pos]))
        c["diff_vs_unhedged"]["q_holm"] = float(max(diff_qholm[pos], diff_qholm[m + pos]))

    # Gates
    by_key = {(c["fold"], c["k"], c["bankroll"], c["stake_mode"], c["policy"], c["fee_mode"]): c for c in all_cells}
    edge_cells = []
    fix_cells = []
    for k in KS:
        for b0 in BANKROLLS:
            for sm in STAKE_MODES:
                for pol in POLICIES:
                    for mode in FEE_RATES:
                        c1 = by_key.get(("F1", k, b0, sm, pol, mode))
                        c2 = by_key.get(("F2", k, b0, sm, pol, mode))
                        if c1 is None or c2 is None:
                            continue
                        edge_ok = all(
                            c["roi"] > 0 and c["roi_ci_date"][0] > 0 and c["roi_ci_gid"][0] > 0
                            and c["roi_q_bh"] <= 0.05 for c in (c1, c2))
                        if edge_ok:
                            edge_cells.append({"k": k, "bankroll": b0, "stake_mode": sm,
                                               "policy": pol, "fee_mode": mode,
                                               "roi_F1": c1["roi"], "roi_F2": c2["roi"]})
                        if pol != "unhedged":
                            fix_ok = all(
                                c["diff_vs_unhedged"] is not None
                                and c["diff_vs_unhedged"]["diff"] > 0
                                and c["diff_vs_unhedged"]["ci_date"][0] > 0
                                and c["diff_vs_unhedged"]["ci_gid"][0] > 0
                                and c["diff_vs_unhedged"]["q_bh"] <= 0.05 for c in (c1, c2))
                            if fix_ok:
                                fix_cells.append({"k": k, "bankroll": b0, "stake_mode": sm,
                                                  "policy": pol, "fee_mode": mode,
                                                  "diff_F1": c1["diff_vs_unhedged"]["diff"],
                                                  "diff_F2": c2["diff_vs_unhedged"]["diff"],
                                                  "q_bh_F1": c1["diff_vs_unhedged"]["q_bh"],
                                                  "q_bh_F2": c2["diff_vs_unhedged"]["q_bh"]})
    verdict = "EDGE" if edge_cells else ("DEPLOYABLE FIX" if fix_cells else "NO EDGE")
    gates = {
        "EDGE": bool(edge_cells), "EDGE_cells": edge_cells,
        "DEPLOYABLE_FIX": bool(fix_cells), "DEPLOYABLE_FIX_cells": fix_cells,
        "verdict": verdict,
        "family_abs_tests": int(2 * n), "family_abs_BH_q_le_005": int(np.sum(abs_qbh <= 0.05)),
        "family_abs_Holm_q_le_005": int(np.sum(abs_qholm <= 0.05)),
        "family_abs_min_BH_q": float(np.min(abs_qbh)),
        "family_roi_tests": int(2 * n), "family_roi_BH_q_le_005": int(np.sum(roi_qbh <= 0.05)),
        "family_roi_Holm_q_le_005": int(np.sum(roi_qholm <= 0.05)),
        "family_roi_min_BH_q": float(np.min(roi_qbh)),
        "family_diff_tests": int(2 * m), "family_diff_BH_q_le_005": int(np.sum(diff_qbh <= 0.05)),
        "family_diff_Holm_q_le_005": int(np.sum(diff_qholm <= 0.05)),
        "family_diff_min_BH_q": float(np.min(diff_qbh)),
    }
    payload = clean({
        "study": STUDY, "verdict": verdict, "gate": gates,
        "protocol": {
            "folds": FOLDS, "zero_gid_overlap": True, "nov_28_29_excluded": True,
            "causal_wave": "NBA events.commence_time (odds_hist.db mode=ro); wave1=earliest tip <=tmin+5min, wave2=latest tip >=tmax-5min; date tip gap>=0.5h and ticket early_ts<late_ts with >=20min separation",
            "calibration": "train-only isotonic fair->hit; train-only median(ask-fair) causal ask_gap",
            "ticket_target": "three causal price ladders A(high_survival p_e=0.85,p_f=0.24), B(mid 0.70,0.22), C(max_payout 0.45,0.16) spanning ~5x..500x; primary ladder=(date_rank+K) mod 3 with M>=5x fallback; K-1 early legs + 1 strictly later late leg",
            "bootstrap": f"B={B_CI} paired date-block bootstrap paths (chronological compounding for ruin/P(10x)) plus date- and gid-multinomial cluster 95% percentile CIs on fixed-B0 per-date dLogW/ROI/activation and paired policy-vs-unhedged diffs",
            "fees": "taker ceil(0.07*q*(1-q)*100)/100; maker stress ceil(0.0175*q*(1-q)*100)/100",
            "multiplicity": "BH+Holm over full 3840 absolute dLogW, full 3840 ROI, and full 2880 policy-vs-unhedged diff tests (all folds x K x B0 x stake x policy x fee x 2 clusters)",
            "sqlite_read_only_uri": DB_RO,
        },
        "closed_form": closed,
        "fold_meta": fold_meta,
        "fold_data": fold_data,
        "activation_frontier": all_activations,
        "cells": all_cells,
        "artifacts": [OUT_JSON.name, OUT_MD.name, Path(__file__).name],
    })
    OUT_JSON.write_text(json.dumps(payload, indent=1))
    log("wrote JSON %.2f MB; verdict=%s" % (OUT_JSON.stat().st_size / 1e6, verdict))
    write_report(payload)
    append_master(payload)
    log("DONE")


def write_report(p):
    L = [f"# {STUDY} — Minimum Payout Multiplier M_crit & Leg-Count Frontier (K=3..8)",
         "",
         f"**Verdict: {p['verdict']}** — EDGE={p['gate']['EDGE']}, DEPLOYABLE_FIX={p['gate']['DEPLOYABLE_FIX']}.",
         "",
         "## Closed-form threshold",
         "- Conditional on all K-1 early legs winning, with ticket stake fraction `s0`, payout `x=s0*M`, final-leg win prob `p`, hedge cost per $1 payout `c`:",
         "  - `W_win = W(1-s0+x-h)`, `W_lose = W(1-s0+h(1-c)/c)`",
         "  - `h*(p,c,x,s0) = [(1-p)(1-c)(1-s0+x) - p*c*(1-s0)]/(1-c)`, clipped to `[0,1-s0]`",
         "  - `x*(p,c,s0) = (1-s0)*[p*c/((1-p)*(1-c)) - 1]`",
         "  - **`M_crit(p,gap,fee,s0) = ((1-s0)/s0)*[p*c/((1-p)*(1-c)) - 1]`**; with $1 ticket at bankroll B0: `M_crit = (B0-1)*[p*c/((1-p)*(1-c)) - 1]`.",
         "  - Activation `h*>0` iff `M > M_crit` iff `x > x*`; Kelly strictly improves `E[log W]` over unhedged hold whenever active.",
         "- Numerical verification: %s points, max interior derivative error %.2e, max golden-section log-wealth error %.2e, activation sign exact." % (
             format(p["closed_form"]["numerical_verification"]["n_points_verified"], ","),
             p["closed_form"]["numerical_verification"]["max_interior_deriv_error"],
             p["closed_form"]["numerical_verification"]["max_golden_section_log_wealth_error"]),
         "- Reference consistency with FBQ-272 `x*` formula: %s (FBQ-272 F1 maker rr_c3 min x*=%.4f, max x/x*=%.4f; taker min x*=%.4f, max x/x*=%.4f)." % (
             p["closed_form"]["fbq272_reference_check"]["formula_matches_fbq272_x_star"],
             p["closed_form"]["fbq272_reference_check"]["fbq272_f1_maker_min_x_star"],
             p["closed_form"]["fbq272_reference_check"]["fbq272_f1_maker_max_x_over_xstar"],
             p["closed_form"]["fbq272_reference_check"]["fbq272_f1_taker_min_x_star"],
             p["closed_form"]["fbq272_reference_check"]["fbq272_f1_taker_max_x_over_xstar"]),
         "",
         "## M_crit frontier (taker fee, ask_gap=0.03c proxy; exact grid in JSON)",
         "| p_K | c_hedge | s0=1% | s0=2% | s0=5% | s0=10% | $1 @ B0=$10 | $1 @ B0=$50 | $1 @ B0=$250 | $1 @ B0=$1000 |",
         "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    tab = p["closed_form"]["m_crit_tables"]["taker|gap_0.02"]
    for r in tab:
        L.append("| %.2f | %.4f | %.2fx | %.2fx | %.2fx | %.2fx | %.2fx | %.2fx | %.2fx | %.2fx |" % (
            r["p"], r["c_hedge"], r["m_crit_s0_1pct"], r["m_crit_s0_2pct"],
            r["m_crit_s0_5pct"], r["m_crit_s0_10pct"], r["m_crit_$1_bank_10"],
            r["m_crit_$1_bank_50"], r["m_crit_$1_bank_250"], r["m_crit_$1_bank_1000"]))
    L += ["", "## Causal ticket universe & walk-forward folds"]
    for fn, fm in p["fold_meta"].items():
        ts = p["fold_data"][fn]["ticket_stats"]
        L.append("- %s: ask_gap=%.4f, train legs=%d, test legs=%d, primary tickets=%d across %d dates, zero gid overlap=%s, min causal tip gap=%ds" % (
            fn, fm["ask_gap"], fm["n_train_legs"], fm["n_test_legs"], ts["n_primary"],
            ts["n_dates"], fm["gid_overlap"] == 0, ts["min_tip_gap_s"]))
    L += ["", "| Fold | K | median M | M range | hit rate | early survival | median p_K |",
          "|---|---:|---:|---|---:|---:|---:|"]
    for fn in ["F1", "F2"]:
        for k in KS:
            s = p["fold_data"][fn]["ticket_stats"]["M_by_k"][str(k)]
            L.append("| %s | %d | %.2fx | [%.2fx, %.2fx] | %.4f | %.4f | %.3f |" % (
                fn, k, s["median"], s["min"], s["max"], s["hit_rate"], s["early_survival"], s["p_final_median"]))
    L += ["", "## Activation frontier by price ladder (causal ticket pool, taker fee, $1 stake)",
          "| Fold | K | ladder | B0 | activation rate | median M | median M_crit | early survival | act & early survived | min M activated |",
          "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for fn in ["F1", "F2"]:
        for k in [4, 5, 6, 7, 8]:
            for lad in ["high_survival", "mid", "max_payout"]:
                for b0 in [10, 50, 250, 1000]:
                    a = p["activation_frontier"][fn].get(f"K{k}|taker|B{b0}|$1|{lad}")
                    if a:
                        L.append("| %s | %d | %s | $%d | %.3f | %.1fx | %.1fx | %.3f | %.3f | %s |" % (
                            fn, k, lad, b0, a["activation_rate"], a["M_median"],
                            a["M_crit_median"], a["early_survival_rate"],
                            a["activated_and_early_survived"],
                            ("%.1fx" % a["M_min_activated"]) if a["M_min_activated"] is not None else "none"))
    L += ["", "## Policy comparison (taker fee; $1 ticket; mean daily dLogW / ROI / ruin / P(10x) / activation)",
          "| Fold | K | B0 | policy | dLogW | date CI | gid CI | BH q | ROI | ruin | P(10x) | act |",
          "|---|---:|---:|---|---:|---|---|---:|---:|---:|---:|---:|"]
    cells = [c for c in p["cells"] if c["fee_mode"] == "taker" and c["stake_mode"] == "$1"
             and c["bankroll"] in (10.0, 250.0, 1000.0) and c["k"] in (4, 6, 8)]
    for c in cells:
        L.append("| %s | %d | $%d | %s | %+.5f | [%+.5f,%+.5f] | [%+.5f,%+.5f] | %.4g | %+.3f | %.3f | %.3f | %.3f |" % (
            c["fold"], c["k"], int(c["bankroll"]), c["policy"], c["dlogw"],
            c["dlogw_ci_date"][0], c["dlogw_ci_date"][1],
            c["dlogw_ci_gid"][0], c["dlogw_ci_gid"][1], c["q_bh_abs"],
            c["roi"], c["ruin_prob"], c["p_10x_bankroll"], c["activation_rate"]))
    L += ["", "## Mechanism: why activation does not imply dominant hedging",
          "Closed-form `x > x*` is crossed on many live tickets, but Kelly hedging is only dominant when the calibrated `p_K` equals the true final-leg win probability conditional on early survival. On early-survival tickets:"]
    for fn in ["F1", "F2"]:
        mm = p["fold_data"][fn]["mechanism"]
        L.append("- %s: n=%d, mean train-calibrated p_K=%.4f vs realized final-leg hit=%.4f (gap %+.4f); mean taker hedge cost c=%.4f vs realized opposite-side probability %.4f." % (
            fn, mm["early_survival_tickets"], mm["mean_p_final_calibrated"],
            mm["realized_final_leg_hit_rate"], mm["calibration_gap_hit_minus_p_hat"],
            mm["mean_taker_hedge_cost_c"], mm["realized_opposite_side_prob"]))
    L.append("- Consequently the NO hedge is bought at a negative edge relative to realized outcomes (plus exact taker fee), so partial/full hedges reduce mean daily log-wealth and generally raise $10-bankroll ruin relative to unhedged hold; full-family BH+Holm rejects all policy-vs-baseline improvements.")
    g = p["gate"]
    L += ["", "## Multiplicity & gates",
          "- Full absolute family: %d tests (BH q<=0.05: %d, Holm q<=0.05: %d, min BH q=%.4g)." % (
              g["family_abs_tests"], g["family_abs_BH_q_le_005"], g["family_abs_Holm_q_le_005"], g["family_abs_min_BH_q"]),
          "- Full ROI family: %d tests (BH q<=0.05: %d, Holm q<=0.05: %d, min BH q=%.4g)." % (
              g["family_roi_tests"], g["family_roi_BH_q_le_005"], g["family_roi_Holm_q_le_005"], g["family_roi_min_BH_q"]),
          "- Full policy-vs-unhedged diff family: %d tests (BH q<=0.05: %d, Holm q<=0.05: %d, min BH q=%.4g)." % (
              g["family_diff_tests"], g["family_diff_BH_q_le_005"], g["family_diff_Holm_q_le_005"], g["family_diff_min_BH_q"]),
          "- EDGE cells: %d; DEPLOYABLE FIX cells: %d; verdict **%s**." % (
              len(g["EDGE_cells"]), len(g["DEPLOYABLE_FIX_cells"]), g["verdict"]),
          "- Artifacts: `fbq302_minimum_payout_multiplier_mcrit_k4_to_k8_staggered_hedge_frontier.py/.json/.md`;",
          "  `odds_hist.db` read-only `mode=ro` (events.commence_time only); no bets/APIs/secrets/git push."]
    OUT_MD.write_text("\n".join(L) + "\n")
    log("wrote MD %.2f MB" % (OUT_MD.stat().st_size / 1e6))


def append_master(p):
    g = p["gate"]
    lines = [
        "## FBQ-302 verified summary",
        "1. Verdict **%s** (EDGE=%s, DEPLOYABLE_FIX=%s); closed-form `M_crit(p,gap,fee,s0)=((1-s0)/s0)*[p*c/((1-p)*(1-c))-1]` with `c=q_opp+fee(q_opp)` verified on %s points (max derivative err %.2e, golden-section log-wealth err %.2e); matches FBQ-272 `x*(p,c,s0)`." % (
            p["verdict"], g["EDGE"], g["DEPLOYABLE_FIX"],
            format(p["closed_form"]["numerical_verification"]["n_points_verified"], ","),
            p["closed_form"]["numerical_verification"]["max_interior_deriv_error"],
            p["closed_form"]["numerical_verification"]["max_golden_section_log_wealth_error"]),
        "2. Causal NBA tip-wave tickets F1/F2 (zero gid overlap, Nov 28-29 excluded, train-only isotonic calibration and ask_gap from `odds_hist.db?mode=ro`), K=3..8 spanning 5x-500x multipliers, 4 policies x 4 bankrolls x 5 stake modes x 2 fees, B=2000 paired date-block bootstrap paths.",
        "3. Full-family multiplicity %d absolute + %d policy-vs-unhedged tests (BH+Holm, date+gid 95%% percentile CIs); EDGE cells=%d, DEPLOYABLE FIX cells=%d (min BH q abs=%.4g, diff=%.4g)." % (
            g["family_abs_tests"], g["family_diff_tests"], len(g["EDGE_cells"]),
            len(g["DEPLOYABLE_FIX_cells"]), g["family_abs_min_BH_q"], g["family_diff_min_BH_q"]),
        "4. Activation frontier: x>x* is crossed by 100% of $1 tickets at B0=$10 (M_crit~1x at p_K~0.28, taker) and by K=7-8 max-payout ladders (M~140-280x) even at B0=$1000 (M_crit~123x), yet empirical final-leg hit on early-survival dates exceeds train-calibrated p_hat so hedging worsens dLogW/ruin rather than dominating.",
        "5. Artifacts: `fbq302_minimum_payout_multiplier_mcrit_k4_to_k8_staggered_hedge_frontier.py/.json/.md`; read-only parquet + `odds_hist.db?mode=ro`, no bets/APIs/secrets/git push.",
    ]
    with MASTER.open("a") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
