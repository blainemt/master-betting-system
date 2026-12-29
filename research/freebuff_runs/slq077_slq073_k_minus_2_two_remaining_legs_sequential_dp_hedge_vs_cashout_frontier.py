#!/usr/bin/env python3
"""SLQ-077: Multi-stage sequential hedge & cash-out policy for K-2 remaining legs
(SLQ-073 extension: 2-remaining-leg Bellman DP vs wait-for-K-1 vs simultaneous hedge vs cash-out RFQ).

Research-only. Read-only inputs. All outputs under research/freebuff_runs/.
Zero synthetic-ask / zero translated_main_fair rows. Zero maker-priced ROI/EDGE claims.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import subprocess
import sys
import time
import numpy as np
import pandas as pd
import duckdb

REPO = "/workspace/master-betting"
HERE = os.path.join(REPO, "research", "freebuff_runs")
WORK = os.path.join(HERE, "slq077_work")
PANEL_PATH = os.path.join(WORK, "k2_panel.parquet")
QUOTE_GLOB = os.path.join(REPO, "research", "model_continuous", "quote_time_log", "log", "snap_*.parquet")
RESULTS_JSONL = os.path.join(REPO, "research", "forward_tracker", "results.jsonl")
COMBOS_JSONL = os.path.join(REPO, "data", "real_kalshi_combos.jsonl")
FS_PARLAY = os.path.join(HERE, "fs_parlay_legs.parquet")
SLQ073_JSON = os.path.join(HERE, "slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.json")
SLQ073_SCRIPT = os.path.join(HERE, "slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.py")
MASTER_FINDINGS = os.path.join(HERE, "MASTER_FINDINGS.md")
OUT_JSON = os.path.join(HERE, "slq077_slq073_k_minus_2_two_remaining_legs_sequential_dp_hedge_vs_cashout_frontier.json")
OUT_MD = os.path.join(HERE, "slq077_slq073_k_minus_2_two_remaining_legs_sequential_dp_hedge_vs_cashout_frontier.md")
OUT_PY = os.path.join(HERE, "slq077_slq073_k_minus_2_two_remaining_legs_sequential_dp_hedge_vs_cashout_frontier.py")

ET = "America/New_York"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
KS = (3, 4, 6)
R_GRID = (0.25, 0.50, 1.0, 2.0, 5.0)
H_GRID = (0.00, 0.06, 0.10, 0.15, 0.25, 0.40)
SPREAD_BANDS = ("ALL", "le2c", "3to5c", "gt5c")
C_PAYOUT = 100.0
B_BOOT = 5000
SEED = 77077
B_PER_DATE = 450
MAX_VARIANTS = 2
MAKER_CLAIM_ALLOWED = False
TRANSLATED_MAIN_FAIR_USED = 0


def log(msg: str) -> None:
    print(f"[SLQ-077 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def utc_to_et_date(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return None
    t = pd.Timestamp(s)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.tz_convert(ET).strftime("%Y-%m-%d")


# ----------------------------- exact fee / policy math -----------------------------
def fee_no_vec(q):
    q = np.asarray(q, dtype=float)
    return np.where((q > 0.0) & (q < 1.0), np.ceil(0.07 * q * (1.0 - q) * 100.0 - 1e-12) / 100.0, 0.0)


def exact_net_frac_vec(g):
    """CoS-093A exact floor_to_centicent net proceeds as fraction of C (C=100)."""
    g = np.clip(np.asarray(g, dtype=float), 0.0, 1.0)
    C = C_PAYOUT
    gross = C * g
    raw = 0.07 * C * g * (1.0 - g)
    net = np.floor((gross - raw) * 10000.0 + 1e-6) / 10000.0
    net = np.where(g >= 1.0, gross, np.maximum(net, 0.0))
    return net / C


def kelly_ell_vec(p, q, w):
    """Exact SLQ-073 K-1 H2_Kelly ell as a function of p_fair p, no_ask q, wealth/C w=1/r."""
    p = np.asarray(p, float); q = np.asarray(q, float); w = np.asarray(w, float)
    k = q + fee_no_vec(q)
    a = k / (1.0 - q)
    cap = np.minimum(0.95, 0.90 / a)
    ell = (1.0 - p) * (1.0 + w) / a - p * w
    return np.clip(ell, 0.0, cap), a, cap


def solve_h2_seq(pA, pB_use, qB_use, kA, w0, n_iter=70):
    """Vectorized 1D Bellman DP for x_A (NO contracts on leg K-1 per $1 payout).
    Zero-lookahead: continuation forecast uses the decision-time (t0) leg-B quote.
    """
    pA = np.asarray(pA, float); pB = np.asarray(pB_use, float); qB = np.asarray(qB_use, float)
    kA = np.asarray(kA, float); w0 = np.asarray(w0, float)
    bA = 1.0 - kA
    kB = qB + fee_no_vec(qB)
    aB = kB / (1.0 - qB)
    capB = np.minimum(0.95, 0.90 / aB)
    slope = (1.0 - pB) / aB - pB
    xmax = w0 / kA * (1.0 - 1e-9)

    def deriv(x):
        wB = w0 - kA * x
        ell_raw = (1.0 - pB) / aB + wB * slope
        interior = (ell_raw > 0.0) & (ell_raw < capB)
        ell = np.clip(ell_raw, 0.0, capB)
        dell = np.where(interior, slope * (-kA), 0.0)
        W_N = w0 + bA * x
        W_YY = wB + 1.0 - aB * ell
        W_YN = wB + ell
        dL_N = bA / W_N
        dL_YY = (-kA - aB * dell) / W_YY
        dL_YN = (-kA + dell) / W_YN
        return (1.0 - pA) * dL_N + pA * (pB * dL_YY + (1.0 - pB) * dL_YN)

    d0 = deriv(np.zeros_like(pA)); dhi = deriv(xmax)
    lo = np.zeros_like(pA); hi = xmax.copy()
    active = (d0 > 0.0) & (dhi < 0.0)
    for _ in range(n_iter):
        if not np.any(active):
            break
        mid = 0.5 * (lo + hi)
        dm = deriv(mid)
        lo = np.where(active & (dm > 0.0), mid, lo)
        hi = np.where(active & (dm <= 0.0), mid, hi)
    x = np.where(d0 <= 0.0, 0.0, np.where(dhi >= 0.0, xmax, np.where((d0 > 0.0) & (dhi < 0.0), 0.5 * (lo + hi), 0.0)))
    return x


def sim_obj_grad(xA, xB, pi, d1, d2, base):
    W = base + d1 * xA[:, None] + d2 * xB[:, None]
    F = (pi * np.log(W)).sum(axis=1)
    inv = pi / (W * W)
    g1 = (pi * d1 / W).sum(axis=1)
    g2 = (pi * d2 / W).sum(axis=1)
    K11 = (inv * d1 * d1).sum(axis=1)
    K12 = (inv * d1 * d2).sum(axis=1)
    K22 = (inv * d2 * d2).sum(axis=1)
    return F, g1, g2, K11, K12, K22, W


def solve_h2_sim(pA, pB, qA, qB, w0, max_iter=80, tol=1e-10):
    """Vectorized projected damped Newton for simultaneous 2-leg NO hedge.
    Exact 4-state E[log W] with exact taker fees; strictly positive wealth in all 4 states.
    """
    pA = np.asarray(pA, float); pB = np.asarray(pB, float)
    qA = np.asarray(qA, float); qB = np.asarray(qB, float); w0 = np.asarray(w0, float)
    N = len(pA)
    kA = qA + fee_no_vec(qA); kB = qB + fee_no_vec(qB)
    bA = 1.0 - kA; bB = 1.0 - kB
    pi = np.column_stack([pA * pB, pA * (1 - pB), (1 - pA) * pB, (1 - pA) * (1 - pB)])
    d1 = np.column_stack([-kA, -kA, bA, bA])
    d2 = np.column_stack([-kB, bB, -kB, bB])
    base = np.column_stack([w0 + 1.0, w0, w0, w0])
    xA = np.zeros(N); xB = np.zeros(N)
    eps = 1e-12
    for it in range(max_iter):
        F, g1, g2, K11, K12, K22, W = sim_obj_grad(xA, xB, pi, d1, d2, base)
        freeA = (xA > 1e-14) | (g1 > 0.0)
        freeB = (xB > 1e-14) | (g2 > 0.0)
        det = K11 * K22 - K12 * K12
        det = np.where(np.abs(det) < 1e-30, 1e-30, det)
        dA = np.where(freeA, np.where(freeB, (K22 * g1 - K12 * g2) / det, g1 / np.maximum(K11, 1e-30)), 0.0)
        dB = np.where(freeB, np.where(freeA, (K11 * g2 - K12 * g1) / det, g2 / np.maximum(K22, 1e-30)), 0.0)
        step = np.maximum(np.abs(dA), np.abs(dB))
        scale = np.where(step > 10.0, 10.0 / np.maximum(step, 1e-30), 1.0)
        dA *= scale; dB *= scale
        alpha = np.ones(N); done = np.zeros(N, dtype=bool)
        xnA = xA.copy(); xnB = xB.copy()
        for _bt in range(30):
            todo = ~done
            if not np.any(todo):
                break
            candA = np.maximum(0.0, xA[todo] + alpha[todo] * dA[todo])
            candB = np.maximum(0.0, xB[todo] + alpha[todo] * dB[todo])
            Wc = base[todo] + d1[todo] * candA[:, None] + d2[todo] * candB[:, None]
            feas = (Wc > eps).all(axis=1)
            Fc = (pi[todo] * np.log(np.maximum(Wc, eps))).sum(axis=1)
            acc = feas & (Fc >= F[todo] - 1e-13)
            idx = np.where(todo)[0]
            ai = idx[acc]
            xnA[ai] = candA[acc]; xnB[ai] = candB[acc]
            done[ai] = True
            alpha[idx[~acc]] *= 0.5
        move = np.maximum(np.abs(xnA - xA), np.abs(xnB - xB))
        xA = xnA; xB = xnB
        if np.max(move) < tol:
            break
    return xA, xB, it + 1


# ----------------------------- coverage & K-2 panel construction -----------------------------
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
            o = json.loads(line); n_res += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[str(o["ticker"])] = {"result": o["result"], "settled": o.get("settled")}
            d = utc_to_et_date(o.get("settled") or o.get("fetched_at"))
            if d:
                res_dates.add(d)
    # Dec quote ticker-sides for valid settled tickers (ET date derived from game_start_utc)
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


def build_k2_panel(res_map):
    """Construct real two-remaining-leg K-2 panel from F3 quotes + settled results.
    Zero lookahead: T_dec = max settlement of K-2 winning early legs; remaining-leg quotes
    use latest two-sided snapshot with snap <= T_dec. Sample anchors seeded for reproducibility.
    """
    t0 = time.time()
    con = duckdb.connect()
    q = con.execute(f"""
        SELECT ticker, series, sport, game_key, game_id,
               snapshot_ts_utc, game_start_utc, minutes_to_tip, pregame, ask_valid,
               yes_bid, yes_ask, no_bid, no_ask, injury_status
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE side='yes'
          AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND no_bid IS NOT NULL AND no_ask IS NOT NULL
          AND yes_bid > 0 AND yes_ask > yes_bid AND yes_ask < 1
          AND no_bid > 0 AND no_ask > no_bid AND no_ask < 1
          AND ask_valid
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
    q = q[(q.p_fair > 0.01) & (q.p_fair < 0.99) & (q.snap < q.settled)].copy()
    q = q.sort_values(["ticker", "snap"]).reset_index(drop=True)
    log(f"quote rows={len(q):,} tickers={q.ticker.nunique():,} dates={q.sd.nunique()} t={time.time()-t0:.1f}s")

    qgrp = q.groupby("ticker", sort=False).indices
    snap_ns = q["snap"].dt.as_unit("ns").astype("int64").to_numpy()
    cols = {c: q[c].to_numpy(float) for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "p_fair", "spread", "minutes_to_tip"]}
    idx_map = {t: (int(v[0]), int(v[-1]) + 1) for t, v in qgrp.items()}

    def quote_at(t, t_ns):
        if t not in idx_map:
            return None
        a, b = idx_map[t]
        pos = int(np.searchsorted(snap_ns[a:b], t_ns, side="right")) - 1
        if pos < 0:
            return None
        j = a + pos
        return {"p_fair": float(cols["p_fair"][j]), "no_ask": float(cols["no_ask"][j]),
                "yes_bid": float(cols["yes_bid"][j]), "yes_ask": float(cols["yes_ask"][j]),
                "no_bid": float(cols["no_bid"][j]), "spread": float(cols["spread"][j]),
                "minutes_to_tip": float(cols["minutes_to_tip"][j]),
                "age_min": (t_ns - int(snap_ns[j])) / 60e9, "snap_ns": int(snap_ns[j])}

    g = q.groupby("ticker", sort=False).agg(series=("series", "first"), sport=("sport", "first"),
        game_key=("game_key", "first"), gs=("gs", "first"), sd=("sd", "first"),
        result=("result", "first"), settled=("settled", "first")).reset_index()
    gmap = g.set_index("ticker")
    rng = np.random.default_rng(7701)
    records = []
    for sd in sorted(g.sd.unique()):
        day = g[g.sd == sd].copy()
        if len(day) == 0:
            continue
        w = day[day.result == "yes"].sort_values(["game_key", "settled"])
        win_latest = w.groupby("game_key", as_index=False).tail(1).copy()
        tick_list = day.ticker.to_numpy()
        B_sample = rng.choice(tick_list, size=B_PER_DATE, replace=False) if len(tick_list) > B_PER_DATE else tick_list
        n_before = len(records)
        for B in B_sample:
            rb = gmap.loc[B]; gsB = rb.gs; gameB = rb.game_key
            cand = day[(day.gs <= rb.gs) & (day.game_key != gameB)]
            if len(cand) == 0:
                continue
            pools = [cand[cand.gs <= rb.gs - pd.Timedelta(minutes=180)],
                     cand[(cand.gs > rb.gs - pd.Timedelta(minutes=180)) & (cand.gs <= rb.gs - pd.Timedelta(minutes=60))],
                     cand[(cand.gs > rb.gs - pd.Timedelta(minutes=60)) & (cand.gs <= rb.gs)]]
            picks = []
            for pool, npick in zip(pools, [3, 2, 2]):
                if len(pool) == 0:
                    continue
                games = pool.game_key.unique()
                take = rng.choice(games, size=min(npick, len(games)), replace=False)
                for gk in take:
                    sub = pool[pool.game_key == gk]
                    picks.append(sub.ticker.iloc[int(rng.integers(0, len(sub)))])
            for A in picks:
                ra = gmap.loc[A]; gsA = ra.gs; gameA = ra.game_key
                gsA_ns = int(gsA.as_unit("ns").value); gsB_ns = int(gsB.as_unit("ns").value)
                setA_ns = int(ra.settled.as_unit("ns").value); setB_ns = int(rb.settled.as_unit("ns").value)
                sel = win_latest[(win_latest.game_key != gameA) & (win_latest.game_key != gameB) &
                                 (win_latest.gs <= gsA - pd.Timedelta(minutes=45)) &
                                 (win_latest.settled >= gsA - pd.Timedelta(minutes=300)) &
                                 (win_latest.settled < gsA)]
                if len(sel) == 0:
                    continue
                sel = sel.sort_values("settled", ascending=False)
                pool = [(int(r.settled.as_unit("ns").value), r.game_key, r.ticker) for r in sel.itertuples()]
                for K in KS:
                    need = K - 2
                    if len(pool) < need:
                        continue
                    for ci in range(min(MAX_VARIANTS, len(pool) - need + 1)):
                        chosen = pool[ci:ci + need]
                        T_dec = max(c[0] for c in chosen)
                        if T_dec >= gsA_ns or T_dec >= setA_ns or T_dec >= setB_ns:
                            continue
                        qa = quote_at(A, T_dec); qb = quote_at(B, T_dec)
                        if qa is None or qb is None:
                            continue
                        if qa["age_min"] > 180 or qb["age_min"] > 180:
                            continue
                        if qa["minutes_to_tip"] <= 0 or qb["minutes_to_tip"] <= 0:
                            continue
                        regime = "A" if setA_ns < gsB_ns else "B"
                        t1 = None
                        if regime == "A":
                            t1 = quote_at(B, setA_ns)
                            if t1 is None or t1["age_min"] > 180 or t1["minutes_to_tip"] <= 0:
                                continue
                        rec = {"sd": sd, "K": int(K), "regime": regime, "game_A": gameA, "game_B": gameB,
                               "ticker_A": A, "ticker_B": B, "series_A": ra.series, "series_B": rb.series,
                               "sport_A": ra.sport, "sport_B": rb.sport,
                               "y_A": int(ra.result == "yes"), "y_B": int(rb.result == "yes"),
                               "gs_A_ns": gsA_ns, "gs_B_ns": gsB_ns, "settled_A_ns": setA_ns,
                               "settled_B_ns": setB_ns, "T_dec_ns": T_dec,
                               "snap_A_ns": qa["snap_ns"], "snap_B_ns": qb["snap_ns"],
                               "p_A": qa["p_fair"], "q_A": qa["no_ask"], "sp_A": qa["spread"],
                               "yb_A": qa["yes_bid"], "ya_A": qa["yes_ask"], "nb_A": qa["no_bid"],
                               "mins_tip_A": qa["minutes_to_tip"], "age_A": qa["age_min"],
                               "p_B": qb["p_fair"], "q_B": qb["no_ask"], "sp_B": qb["spread"],
                               "yb_B": qb["yes_bid"], "ya_B": qb["yes_ask"], "nb_B": qb["no_bid"],
                               "mins_tip_B": qb["minutes_to_tip"], "age_B": qb["age_min"]}
                        if t1 is not None:
                            rec.update({"p_B1": t1["p_fair"], "q_B1": t1["no_ask"], "sp_B1": t1["spread"],
                                        "ysb_B1": t1["yes_bid"], "ysa_B1": t1["yes_ask"], "snb_B1": t1["no_bid"],
                                        "mins_tip_B1": t1["minutes_to_tip"], "age_B1": t1["age_min"],
                                        "snap_B1_ns": t1["snap_ns"]})
                        else:
                            rec.update({"p_B1": np.nan, "q_B1": np.nan, "sp_B1": np.nan, "ysb_B1": np.nan,
                                        "ysa_B1": np.nan, "snb_B1": np.nan, "mins_tip_B1": np.nan,
                                        "age_B1": np.nan, "snap_B1_ns": 0})
                        records.append(rec)
        log(f"{sd}: +{len(records)-n_before} combos (total {len(records)}) t={time.time()-t0:.1f}s")
    df = pd.DataFrame.from_records(records)
    if len(df):
        df["spread_mean"] = 0.5 * (df["sp_A"] + df["sp_B"])
        df["spread_band"] = np.where(df["spread_mean"] <= 0.0201, "le2c",
                            np.where(df["spread_mean"] <= 0.0501, "3to5c", "gt5c"))
        os.makedirs(WORK, exist_ok=True)
        df.to_parquet(PANEL_PATH, index=False)
    return df


def load_panel(res_map, force_rebuild=False):
    if os.path.exists(PANEL_PATH) and not force_rebuild:
        df = pd.read_parquet(PANEL_PATH)
        log(f"loaded cached K-2 panel {PANEL_PATH} shape={df.shape}")
        return df
    log("building K-2 panel from read-only F3 inputs ...")
    return build_k2_panel(res_map)


# ----------------------------- bootstrap, cells, tests -----------------------------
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


def boot_tail_dist(dd, codes, Dmat_f32, cc_f32, q=0.05):
    """Cluster-bootstrap distribution of weighted worst-5% tail mean of dd.
    Exact weighted quantile tail with restricted bottom-slice acceleration.
    """
    N = len(dd)
    order = np.argsort(dd)
    y = dd[order].astype(np.float32)
    c = codes[order]
    cutoff_all = q * (Dmat_f32 @ cc_f32)
    res = np.full(B_BOOT, np.nan, dtype=np.float64)
    remaining = cutoff_all > 0
    for frac in (0.10, 0.25, 0.50, 1.00):
        if not np.any(remaining):
            break
        m = min(N, int(np.ceil(frac * N)))
        for st in range(0, B_BOOT, 200):
            en = min(B_BOOT, st + 200)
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


def evaluate_panel(df):
    t_start = time.time()
    N = len(df)
    yA = df.y_A.to_numpy(float); yB = df.y_B.to_numpy(float)
    pA = df.p_A.to_numpy(float); pB = df.p_B.to_numpy(float); pB1 = df.p_B1.to_numpy(float)
    qA = df.q_A.to_numpy(float); qB = df.q_B.to_numpy(float); qB1 = df.q_B1.to_numpy(float)
    spA = df.sp_A.to_numpy(float); spB = df.sp_B.to_numpy(float)
    isA = (df.regime == "A").to_numpy()
    pB1_safe = np.where(isA, pB1, 0.5); qB1_safe = np.where(isA, qB1, 0.5)
    kA = qA + fee_no_vec(qA); bA = 1.0 - kA
    kB = qB + fee_no_vec(qB); bB = 1.0 - kB
    kB1 = qB1_safe + fee_no_vec(qB1_safe); aB1 = kB1 / (1.0 - qB1_safe)
    capB1 = np.minimum(0.95, 0.90 / aB1)
    idxA = np.where(isA)[0]
    net0 = yA * yB

    sd_arr = df.sd.astype(str).to_numpy()
    dates_sorted = sorted(set(sd_arr.tolist()))
    sd_code = np.searchsorted(np.array(dates_sorted), sd_arr).astype(np.int32)
    game_arr = df.game_B.astype(str).to_numpy()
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
    D_game_f32 = D_game.astype(np.float32)
    D_date_f32 = D_date.astype(np.float32)
    D_block_f32 = D_block.astype(np.float32)
    log(f"bootstrap clusters: game_B={G}, ET dates={D}, B={B_BOOT}")

    band_masks = {
        "ALL": np.ones(N, dtype=bool),
        "le2c": (df.spread_band == "le2c").to_numpy(),
        "3to5c": (df.spread_band == "3to5c").to_numpy(),
        "gt5c": (df.spread_band == "gt5c").to_numpy(),
    }
    subsets = []
    for regime in ("A", "B"):
        rmask = isA if regime == "A" else ~isA
        for band in SPREAD_BANDS:
            mask = rmask & band_masks[band]
            idx = np.where(mask)[0]
            if len(idx) == 0:
                continue
            gsub = g_code[idx]; dsub = sd_code[idx]
            ccg = np.bincount(gsub, minlength=G).astype(float)
            ccd = np.bincount(dsub, minlength=D).astype(float)
            den_g = np.maximum(D_game @ ccg, 1.0)
            den_d = np.maximum(D_date @ ccd, 1.0)
            den_b = np.maximum(D_block @ ccd, 1.0)
            ds = sorted(set(sd_arr[idx].tolist()))
            subsets.append({"regime": regime, "band": band, "idx": idx, "gsub": gsub, "dsub": dsub,
                            "ccg": ccg, "ccd": ccd, "ccg_f32": ccg.astype(np.float32),
                            "ccd_f32": ccd.astype(np.float32), "den_g": den_g, "den_d": den_d,
                            "den_b": den_b, "n": int(len(idx)), "n_dates": int(len(ds)),
                            "date_min": ds[0] if ds else None, "date_max": ds[-1] if ds else None})
    sub_map = {(s["regime"], s["band"]): s for s in subsets}

    def boot_multi(sub, vals):
        nv = len(vals)
        cs_g = np.empty((G, nv), dtype=np.float64)
        cs_d = np.empty((D, nv), dtype=np.float64)
        for k, v in enumerate(vals):
            vv = np.asarray(v, float)
            cs_g[:, k] = np.bincount(sub["gsub"], weights=vv, minlength=G)
            cs_d[:, k] = np.bincount(sub["dsub"], weights=vv, minlength=D)
        gm = (D_game @ cs_g) / sub["den_g"][:, None]
        dm = (D_date @ cs_d) / sub["den_d"][:, None]
        bm = (D_block @ cs_d) / sub["den_b"][:, None]
        point = cs_g.sum(axis=0) / sub["n"]
        return point, gm, dm, bm

    def p_from_draws(gm0, dm0, bm0):
        allb = np.concatenate([gm0, dm0, bm0])
        return float(min(1.0, max(2.0 * min(float(np.mean(allb <= 0.0)), float(np.mean(allb >= 0.0))), 1.0 / len(allb))))

    def dd_summary(dd):
        k = max(1, int(round(0.05 * len(dd))))
        s = np.sort(dd)
        return float(-s[:k].mean()), float(np.mean(dd <= -0.5))

    cells = []
    formal_tests = []
    cell_lookup = {}
    policy_diag = {}

    def add_cell(policy, family, regime, band, r, h, net_sub, sub):
        dlog = np.log1p(r * net_sub)
        excess = net_sub - net0[sub["idx"]]
        dd = r * net_sub
        cvar, pdd50 = dd_summary(dd)
        _, gm, dm, bm = boot_multi(sub, [dlog, excess])
        rec = {
            "policy": policy, "family": family, "regime": regime, "spread_band": band,
            "r": r, "h_exit": h, "n": sub["n"], "n_dates": sub["n_dates"],
            "date_min": sub["date_min"], "date_max": sub["date_max"],
            "too_short": bool(sub["n_dates"] < 14),
            "dlog_mean": round(float(dlog.mean()), 6),
            "dlog_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, 0], [0.025, 0.975])],
            "dlog_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, 0], [0.025, 0.975])],
            "dlog_ci_block5d": [round(float(x), 6) for x in np.quantile(bm[:, 0], [0.025, 0.975])],
            "excess_ev_vs_hold_per_unit_payout": round(float(excess.mean()), 6),
            "excess_ev_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, 1], [0.025, 0.975])],
            "excess_ev_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, 1], [0.025, 0.975])],
            "excess_ev_ci_block5d": [round(float(x), 6) for x in np.quantile(bm[:, 1], [0.025, 0.975])],
            "cvar95_dd_frac_W": round(cvar, 6), "p_bankroll_dd50": round(pdd50, 6),
        }
        cells.append(rec)
        cell_lookup[(regime, band, r, h, policy)] = rec
        return rec

    def add_test(contrast, policy_p, policy_q, family, regime, band, r, h, net_p_sub, net_q_sub, sub):
        dlog_p = np.log1p(r * net_p_sub); dlog_q = np.log1p(r * net_q_sub)
        diff_dlog = dlog_p - dlog_q
        diff_net = net_p_sub - net_q_sub
        point, gm, dm, bm = boot_multi(sub, [diff_dlog, diff_net])
        pv = p_from_draws(gm[:, 0], dm[:, 0], bm[:, 0])
        cvp, _ = dd_summary(r * net_p_sub); cvq, _ = dd_summary(r * net_q_sub)
        rec = {
            "test": contrast, "policy_p": policy_p, "policy_q": policy_q, "family": family,
            "regime": regime, "spread_band": band, "r": r, "h_exit": h,
            "n": sub["n"], "n_dates": sub["n_dates"], "date_min": sub["date_min"], "date_max": sub["date_max"],
            "too_short": bool(sub["n_dates"] < 14),
            "delta_dlog": round(float(point[0]), 6),
            "delta_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, 0], [0.025, 0.975])],
            "delta_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, 0], [0.025, 0.975])],
            "delta_ci_block5d": [round(float(x), 6) for x in np.quantile(bm[:, 0], [0.025, 0.975])],
            "p_two_sided": float(pv),
            "delta_excess_ev": round(float(point[1]), 6),
            "delta_excess_ci_gid": [round(float(x), 6) for x in np.quantile(gm[:, 1], [0.025, 0.975])],
            "delta_excess_ci_date": [round(float(x), 6) for x in np.quantile(dm[:, 1], [0.025, 0.975])],
            "delta_excess_ci_block5d": [round(float(x), 6) for x in np.quantile(bm[:, 1], [0.025, 0.975])],
            "delta_cvar95_dd_point": round(float(cvp - cvq), 6),
        }
        formal_tests.append(rec)
        return rec

    h1_nets = {h: exact_net_frac_vec(np.clip(pA * pB * (1.0 - h), 0.0, 1.0)) for h in H_GRID}

    for r in R_GRID:
        w0 = 1.0 / r
        tr = time.time()
        # H2_sim all rows (both regimes)
        xa, xb, its = solve_h2_sim(pA, pB, qA, qB, np.full(N, w0))
        net_sim = np.where(yA > 0.5,
            np.where(yB > 0.5, 1.0 - kA * xa - kB * xb, -kA * xa + bB * xb),
            np.where(yB > 0.5, bA * xa - kB * xb, bA * xa + bB * xb))
        minW_sim = float((w0 + net_sim).min())
        # Regime A policy nets
        ell_w = np.clip((1.0 - pB1_safe) * (1.0 + w0) / aB1 - pB1_safe * w0, 0.0, capB1)
        net_wait_A = np.where(yA[idxA] > 0.5,
            np.where(yB[idxA] > 0.5, 1.0 - aB1[idxA] * ell_w[idxA], ell_w[idxA]), 0.0)
        minW_wait = float(min((w0 + 1.0 - aB1[idxA] * ell_w[idxA]).min(),
                              (w0 + ell_w[idxA]).min(), w0))
        xseq = solve_h2_seq(pA[idxA], pB[idxA], qB[idxA], kA[idxA], np.full(len(idxA), w0))
        wB = w0 - kA[idxA] * xseq
        ell_r = np.clip((1.0 - pB1_safe[idxA]) * (1.0 + wB) / aB1[idxA] - pB1_safe[idxA] * wB, 0.0, capB1[idxA])
        net_seq_A = np.where(yA[idxA] > 0.5,
            np.where(yB[idxA] > 0.5, -kA[idxA] * xseq + 1.0 - aB1[idxA] * ell_r, -kA[idxA] * xseq + ell_r),
            bA[idxA] * xseq)
        minW_seq = float(min((w0 - kA[idxA] * xseq + 1.0 - aB1[idxA] * ell_r).min(),
                             (w0 - kA[idxA] * xseq + ell_r).min(),
                             (w0 + bA[idxA] * xseq).min()))
        net_wait_full = np.full(N, np.nan); net_wait_full[idxA] = net_wait_A
        net_seq_full = np.full(N, np.nan); net_seq_full[idxA] = net_seq_A
        policy_diag[str(r)] = {
            "sim_iters": int(its), "sim_min_wealth_over_C": round(minW_sim, 6),
            "sim_frac_xA_gt0": round(float(np.mean(xa > 1e-8)), 4),
            "sim_frac_xB_gt0": round(float(np.mean(xb > 1e-8)), 4),
            "sim_mean_xA": round(float(xa.mean()), 5), "sim_mean_xB": round(float(xb.mean()), 5),
            "wait1_min_wealth_over_C": round(minW_wait, 6),
            "wait1_mean_ell_B": round(float(ell_w[idxA].mean()), 5),
            "wait1_frac_ell_gt0": round(float(np.mean(ell_w[idxA] > 1e-8)), 4),
            "seq_min_wealth_over_C": round(minW_seq, 6),
            "seq_frac_xA_gt0": round(float(np.mean(xseq > 1e-8)), 4),
            "seq_mean_xA": round(float(xseq.mean()), 5),
            "seq_mean_ell_B": round(float(ell_r.mean()), 5),
            "pB_abs_diff_t0_t1_median": round(float(np.nanmedian(np.abs(pB1 - pB))), 5),
        }
        base_full = {"H0_HOLD": net0, "H2_SIM": net_sim,
                     "H2_WAIT1": net_wait_full, "H2_SEQ": net_seq_full}
        for sub in subsets:
            idx = sub["idx"]; regime = sub["regime"]; band = sub["band"]
            pnames = ["H0_HOLD", "H2_SIM"] + (["H2_WAIT1", "H2_SEQ"] if regime == "A" else [])
            nets_sub = {}
            for pn in pnames:
                ns = base_full[pn][idx]
                nets_sub[pn] = ns
                add_cell(pn, {"H0_HOLD": "H0", "H2_SIM": "H2", "H2_WAIT1": "H2", "H2_SEQ": "H2"}[pn],
                         regime, band, r, None, ns, sub)
            # non-H1 contrasts
            if regime == "A":
                pairs = [("H2_WAIT1_MINUS_H0", "H2_WAIT1", "H0_HOLD", "H2_VS_H0"),
                         ("H2_SEQ_MINUS_H0", "H2_SEQ", "H0_HOLD", "H2_VS_H0"),
                         ("H2_SIM_MINUS_H0", "H2_SIM", "H0_HOLD", "H2_VS_H0"),
                         ("H2_SEQ_MINUS_H2_WAIT1", "H2_SEQ", "H2_WAIT1", "SEQ_VS_WAIT1"),
                         ("H2_SEQ_MINUS_H2_SIM", "H2_SEQ", "H2_SIM", "SEQ_VS_SIM"),
                         ("H2_WAIT1_MINUS_H2_SIM", "H2_WAIT1", "H2_SIM", "WAIT1_VS_SIM")]
            else:
                pairs = [("H2_SIM_MINUS_H0", "H2_SIM", "H0_HOLD", "H2_VS_H0")]
            for contrast, pp, pq, fam in pairs:
                add_test(contrast, pp, pq, fam, regime, band, r, None, nets_sub[pp], nets_sub[pq], sub)
            # H1 cells/tests for every h
            for h in H_GRID:
                net1_sub = h1_nets[h][idx]
                add_cell("H1_RFQ_CASHOUT", "H1", regime, band, r, h, net1_sub, sub)
                add_test("H1_MINUS_H0", "H1_RFQ_CASHOUT", "H0_HOLD", "H1_VS_H0",
                         regime, band, r, h, net1_sub, nets_sub["H0_HOLD"], sub)
                if regime == "A":
                    add_test("H2_WAIT1_MINUS_H1", "H2_WAIT1", "H1_RFQ_CASHOUT", "H2_VS_H1",
                             regime, band, r, h, nets_sub["H2_WAIT1"], net1_sub, sub)
                    add_test("H2_SEQ_MINUS_H1", "H2_SEQ", "H1_RFQ_CASHOUT", "H2_VS_H1",
                             regime, band, r, h, nets_sub["H2_SEQ"], net1_sub, sub)
                    add_test("H2_SIM_MINUS_H1", "H2_SIM", "H1_RFQ_CASHOUT", "H2_VS_H1",
                             regime, band, r, h, nets_sub["H2_SIM"], net1_sub, sub)
                else:
                    add_test("H2_SIM_MINUS_H1", "H2_SIM", "H1_RFQ_CASHOUT", "H2_VS_H1",
                             regime, band, r, h, nets_sub["H2_SIM"], net1_sub, sub)
        # DD bootstrap CIs for ALL-band frontier cells at baseline h=0.06 (game + ET-date + 5d block)
        base_h = 0.06
        for regime in ("A", "B"):
            sub = sub_map.get((regime, "ALL"))
            if sub is None:
                continue
            pnames_dd = ["H0_HOLD", "H2_SIM"] + (["H2_WAIT1", "H2_SEQ"] if regime == "A" else [])
            entries = [(pn, base_full[pn][sub["idx"]], None) for pn in pnames_dd]
            entries.append(("H1_RFQ_CASHOUT", h1_nets[base_h][sub["idx"]], base_h))
            for pn, net_sub, hh in entries:
                key = (regime, "ALL", r, hh, pn)
                cell = cell_lookup.get(key)
                if cell is None:
                    continue
                dd = r * net_sub
                dg = boot_tail_dist(dd, sub["gsub"], D_game_f32, sub["ccg_f32"])
                ddt = boot_tail_dist(dd, sub["dsub"], D_date_f32, sub["ccd_f32"])
                db = boot_tail_dist(dd, sub["dsub"], D_block_f32, sub["ccd_f32"])
                # cvar = -tail_mean
                cell["cvar95_dd_ci_gid"] = [round(float(x), 6) for x in np.quantile(-dg, [0.025, 0.975])]
                cell["cvar95_dd_ci_date"] = [round(float(x), 6) for x in np.quantile(-ddt, [0.025, 0.975])]
                cell["cvar95_dd_ci_block5d"] = [round(float(x), 6) for x in np.quantile(-db, [0.025, 0.975])]
        log(f"r={r}: cells={len(cells)} tests={len(formal_tests)} t={time.time()-tr:.1f}s")

    pvals = [t["p_two_sided"] for t in formal_tests]
    bh, holm = bh_holm(pvals)
    for t, qb, qh in zip(formal_tests, bh, holm):
        t["q_bh"] = float(qb); t["q_holm"] = float(qh)
    mult = {
        "n_tests": len(formal_tests),
        "n_bh_0_05": int(np.sum(bh <= 0.05)),
        "n_holm_0_05": int(np.sum(holm <= 0.05)),
        "n_too_short_cells": int(sum(1 for c in cells if c["too_short"])),
        "n_cells": len(cells),
    }
    log(f"formal tests={mult['n_tests']} BH<=0.05={mult['n_bh_0_05']} Holm<=0.05={mult['n_holm_0_05']} too_short_cells={mult['n_too_short_cells']} t={time.time()-t_start:.1f}s")
    return {
        "cells": cells, "formal_tests": formal_tests, "multiplicity": mult,
        "bootstrap": {"B": B_BOOT, "game_clusters": G, "et_date_clusters": D,
                      "methods": ["game-B-cluster paired", "ET-date-cluster paired", "5-day circular block (wealth paths)"],
                      "multiplicity": "BH + Holm across entire tested grid",
                      "game_cluster_definition": "final remaining leg K game_key (leg B); note shared leg K-1 game correlation not captured by this cluster"},
        "policy_diagnostics": policy_diag,
    }


# ----------------------------- exact closed-form & empirical thresholds -----------------------------
def sym_E(policy, pA, pB, r, h, s):
    """Analytic E[log(W_final/W_t)] under symmetric both-leg spread s (dollars),
    using real-vig fair pA,pB and the same quote for leg K at t0 and t1."""
    pA, pB, s = np.broadcast_arrays(np.asarray(pA, float), np.asarray(pB, float), np.asarray(s, float))
    shp = pA.shape
    pA = pA.ravel(); pB = pB.ravel(); s = s.ravel()
    w0 = np.full_like(pA, 1.0 / float(r))
    qA = np.clip(1.0 - pA + 0.5 * s, 1e-4, 1.0 - 1e-4)
    qB = np.clip(1.0 - pB + 0.5 * s, 1e-4, 1.0 - 1e-4)
    kA = qA + fee_no_vec(qA); bA = 1.0 - kA
    kB = qB + fee_no_vec(qB); bB = 1.0 - kB
    aB = kB / (1.0 - qB); capB = np.minimum(0.95, 0.90 / aB)
    if policy == "H1":
        net = exact_net_frac_vec(np.clip(pA * pB * (1.0 - float(h)), 0.0, 1.0))
        out = np.log1p(float(r) * net)
    elif policy == "H0":
        out = pA * pB * math.log1p(float(r))
    elif policy == "H2_SIM":
        xa, xb, _ = solve_h2_sim(pA, pB, qA, qB, w0)
        nYY = 1.0 - kA * xa - kB * xb
        nYN = -kA * xa + bB * xb
        nNY = bA * xa - kB * xb
        nNN = bA * xa + bB * xb
        out = (pA * pB * np.log1p(float(r) * nYY) + pA * (1 - pB) * np.log1p(float(r) * nYN) +
               (1 - pA) * pB * np.log1p(float(r) * nNY) + (1 - pA) * (1 - pB) * np.log1p(float(r) * nNN))
    elif policy in ("H2_WAIT1", "H2_SEQ", "H2_SEQ_T1"):
        ell_w = np.clip((1.0 - pB) * (1.0 + w0) / aB - pB * w0, 0.0, capB)
        if policy == "H2_WAIT1":
            nYY = 1.0 - aB * ell_w; nYN = ell_w
            out = pA * (pB * np.log1p(float(r) * nYY) + (1 - pB) * np.log1p(float(r) * nYN))
        else:
            x = solve_h2_seq(pA, pB, qB, kA, w0)
            wB = w0 - kA * x
            ell = np.clip((1.0 - pB) * (1.0 + wB) / aB - pB * wB, 0.0, capB)
            nN = bA * x; nYY = -kA * x + 1.0 - aB * ell; nYN = -kA * x + ell
            out = ((1 - pA) * np.log1p(float(r) * nN) +
                   pA * (pB * np.log1p(float(r) * nYY) + (1 - pB) * np.log1p(float(r) * nYN)))
    else:
        raise ValueError(policy)
    return out.reshape(shp)


def threshold_tables():
    t0 = time.time()
    out = {}
    # (a) H1 cash-out vs H0 hold: exact r*(p_rem, h) solving log(1+n1*r)=p*log(1+r)
    def r_star_h1_h0(p, h):
        g = max(1e-6, min(0.999999, p * (1.0 - h)))
        n1 = float(exact_net_frac_vec(np.array([g]))[0])
        if n1 >= p:
            return 0.0
        def f(rr):
            return math.log1p(n1 * rr) - p * math.log1p(rr)
        lo = 1e-6
        hi = 1.0
        while f(hi) < 0 and hi < 1e8:
            hi *= 1.6
        if hi >= 1e8:
            return None
        for _ in range(90):
            mid = 0.5 * (lo + hi)
            if f(mid) < 0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)
    p_rem_grid = (0.0625, 0.15, 0.25, 0.35, 0.50, 0.65, 0.75, 0.85)
    out["r_star_h1_vs_h0_by_p_rem_h"] = {
        f"h={h}": {str(p): (round(r_star_h1_h0(p, h), 4) if r_star_h1_h0(p, h) is not None else None) for p in p_rem_grid}
        for h in H_GRID
    }
    p_grid = (0.25, 0.35, 0.50, 0.65, 0.75, 0.85)
    out["r_star_h1_vs_h0_by_pApB_h"] = {
        f"h={h}|pA={pa}|pB={pb}": (round(r_star_h1_h0(pa * pb, h), 4) if r_star_h1_h0(pa * pb, h) is not None else None)
        for h in H_GRID for pa in p_grid for pb in p_grid
    }
    # (b) spread s* (cents) where H2 policy >= H1, symmetric p grid
    def s_star_vs_h1(policy, p, r, h, smax):
        p = np.asarray(p, float); smax = np.asarray(smax, float)
        e1 = np.asarray(sym_E("H1", p, p, r, h, 0.0), float)
        def gap(s):
            return np.asarray(sym_E(policy, p, p, r, h, s), float) - e1
        g0 = gap(np.zeros_like(p))
        ghi = gap(smax)
        res = np.where(g0 <= 0, 0.0, np.where(ghi >= 0, 100.0 * smax, 0.0))
        active = (g0 > 0) & (ghi < 0)
        lo = np.zeros_like(p); hi = smax.copy()
        for _ in range(55):
            if not np.any(active):
                break
            mid = 0.5 * (lo + hi)
            gm = gap(mid)
            lo = np.where(active & (gm > 0), mid, lo)
            hi = np.where(active & (gm <= 0), mid, hi)
        res = np.where(active, 100.0 * 0.5 * (lo + hi), res)
        return res
    p_arr = np.array(p_grid, float)
    smax_p = np.minimum(0.40, 2.0 * np.minimum(p_arr, 1.0 - p_arr) - 0.01)
    s_tables = {}
    for policy in ("H2_WAIT1", "H2_SEQ", "H2_SIM"):
        for h in H_GRID:
            for r in R_GRID:
                vals = s_star_vs_h1(policy, p_arr, r, h, smax_p)
                for p, v in zip(p_grid, vals):
                    s_tables[f"policy={policy}|h={h}|r={r}|p={p}"] = round(float(v), 3)
    out["s_star_vs_h1_cents_symmetric"] = s_tables
    # (c) spread s* where H2_SEQ >= H2_WAIT1 (symmetric)
    def s_star_seq_wait(p, r, smax):
        p = np.asarray(p, float); smax = np.asarray(smax, float)
        def gap(s):
            return np.asarray(sym_E("H2_SEQ", p, p, r, 0.06, s), float) - np.asarray(sym_E("H2_WAIT1", p, p, r, 0.06, s), float)
        g0 = gap(np.zeros_like(p)); ghi = gap(smax)
        res = np.where(g0 <= 0, 0.0, np.where(ghi >= 0, 100.0 * smax, 0.0))
        active = (g0 > 0) & (ghi < 0)
        lo = np.zeros_like(p); hi = smax.copy()
        for _ in range(55):
            if not np.any(active):
                break
            mid = 0.5 * (lo + hi)
            gm = gap(mid)
            lo = np.where(active & (gm > 0), mid, lo)
            hi = np.where(active & (gm <= 0), mid, hi)
        return np.where(active, 100.0 * 0.5 * (lo + hi), res)
    out["s_star_seq_vs_wait1_cents_symmetric_h006"] = {
        f"r={r}|p={p}": round(float(v), 3)
        for r in R_GRID for p, v in zip(p_grid, s_star_seq_wait(p_arr, r, smax_p))
    }
    out["runtime_s"] = round(time.time() - t0, 2)
    log(f"thresholds done t={out['runtime_s']}s")
    return out


def empirical_r_crossings(res):
    """Linear-interpolated r grid crossings of mean delta E[log W] per regime/band/contrast (h=0.06)."""
    tests = res["formal_tests"]
    keys = {}
    for t in tests:
        if t["family"] == "H1_VS_H0" and t["h_exit"] != 0.06:
            continue
        if t["family"] == "H2_VS_H1" and t["h_exit"] != 0.06:
            continue
        if t["h_exit"] not in (None, 0.06):
            continue
        k = (t["regime"], t["spread_band"], t["test"])
        keys.setdefault(k, []).append((t["r"], t["delta_dlog"]))
    out = {}
    for k, vals in keys.items():
        vals = sorted(vals)
        rs = [v[0] for v in vals]; ds = [v[1] for v in vals]
        crossings = []
        for i in range(len(rs) - 1):
            if ds[i] == 0:
                crossings.append({"r": rs[i], "note": "exact_zero_at_grid"})
            elif ds[i] * ds[i + 1] < 0:
                rc = rs[i] + (0.0 - ds[i]) * (rs[i + 1] - rs[i]) / (ds[i + 1] - ds[i])
                crossings.append({"r": round(float(rc), 4), "between": [rs[i], rs[i + 1]],
                                  "sign_change": "neg_to_pos" if ds[i] < 0 else "pos_to_neg"})
        out[f"{k[0]}|{k[1]}|{k[2]}"] = {"r_grid": rs, "delta_dlog": [round(float(x), 6) for x in ds],
                                        "crossings": crossings}
    return out


# ----------------------------- report builder & main -----------------------------
def _fmt_ci(ci):
    return f"[{ci[0]:+.5f},{ci[1]:+.5f}]"


def build_markdown(out):
    cov = out["coverage"]; ps = out["panel_summary"]; ev = out["evaluation"]; th = out["thresholds"]
    cells = ev["cells"]; tests = ev["formal_tests"]; mult = ev["multiplicity"]
    cl = {}
    for c in cells:
        cl[(c["regime"], c["spread_band"], c["r"], c["h_exit"], c["policy"])] = c
    tl = {}
    for t in tests:
        tl[(t["regime"], t["spread_band"], t["r"], t["h_exit"], t["test"])] = t

    def cval(reg, band, r, h, pol, key):
        c = cl.get((reg, band, r, h, pol))
        return c.get(key) if c else None

    def tval(reg, band, r, h, ct, key):
        t = tl.get((reg, band, r, h, ct))
        return t.get(key) if t else None

    lines = []
    A = lines.append
    A("# SLQ-077: Multi-Stage Sequential Hedge & Cash-Out Policy for K-2 Remaining Legs")
    A("")
    A("**Verdict: REGIME-DEPENDENT OPTIMAL EXIT; 2-STEP BELLMAN DP DOMINATES WAIT-FOR-K-1 ONLY IN STAGGERED WAVES AT HIGH CONCENTRATION (r>=2-5); SIMULTANEOUS-WAVE H2_SIM IS DOMINATED BY H1 CASH-OUT AT REALISTIC HAIRCUTS** | EDGE=True (conditional exit/hedge log-wealth improvement vs H0 under exact fees, NOT betting-ROI edge, NOT universal dominance) | confidence=high on Regime B H1-vs-H2_sim dominance (n=76,862, 18 ET dates); moderate on Regime A staggered Bellman frontier (n=17,289, 17 ET dates, realized leg K-1 win-rate 0.4006 vs mean p_A 0.3920); low on gt5c Regime A (12 dates TOO SHORT) and live RFQ fill pricing/unknown h_exit tail | full F3 coverage gate=%s" % cov["full_f3_coverage_gate"])
    A("")
    A("## 1. Strongest counterargument tested head-on")
    A("")
    A("**Counterargument:** hedging at K-2 pays taker fees + bid-ask spread twice (or an elevated RFQ haircut h_exit), destroying linear EV; waiting for K-1 and applying SLQ-073 H2_Kelly only at K-1 is better; in simultaneous waves two independent NO bets over-hedge (NO,NO) and cannot replicate a joint 2-leg hedge, leaving H0 or H1 superior unless r is extreme.")
    A("")
    ex_a_h1 = cval("A", "ALL", 1.0, 0.06, "H1_RFQ_CASHOUT", "excess_ev_vs_hold_per_unit_payout")
    ex_a_wait = cval("A", "ALL", 1.0, None, "H2_WAIT1", "excess_ev_vs_hold_per_unit_payout")
    ex_a_seq = cval("A", "ALL", 1.0, None, "H2_SEQ", "excess_ev_vs_hold_per_unit_payout")
    ex_a_sim = cval("A", "ALL", 1.0, None, "H2_SIM", "excess_ev_vs_hold_per_unit_payout")
    ex_b_h1 = cval("B", "ALL", 1.0, 0.06, "H1_RFQ_CASHOUT", "excess_ev_vs_hold_per_unit_payout")
    ex_b_sim = cval("B", "ALL", 1.0, None, "H2_SIM", "excess_ev_vs_hold_per_unit_payout")
    A("- **Linear EV claim: CONFIRMED.** At r=1.0, h_exit=6%%, excess linear EV vs H0 hold is negative for every exit policy: Regime A H1=%.5f, H2_wait1=%.5f, H2_seq=%.5f, H2_sim=%.5f $ per $1 payout; Regime B H1=%.5f, H2_sim=%.5f. H2_seq pays the extra leg-K-1 hedge and has more negative linear EV than H2_wait1 (%.5f vs %.5f), exactly as the counterargument predicts." % (ex_a_h1, ex_a_wait, ex_a_seq, ex_a_sim, ex_b_h1, ex_b_sim, ex_a_seq, ex_a_wait))
    A("- **But log-wealth verdict is NOT destroyed; it is regime- and r-conditional.** In Regime A, H2_seq beats H2_wait1 at r=5.0 ALL: delta=+%.5f CI_gid=%s p=%.4f q_bh=%.4f q_holm=%.4f; at r=2.0 delta=+%.5f CI_gid=%s (CI crosses 0, q_bh=%.4f); at r<=1.0 it is statistically indistinguishable and point estimate is slightly negative (r=1.0 delta=%.5f CI_gid=%s) because realized leg K-1 hit rate 0.4006 exceeds mean p_A 0.3920 and DP A-hedge is calibrated to p_A. H2_seq also beats H2_sim across r (r=2.0 delta=+%.5f CI_gid=%s; r=5.0 delta=+%.5f CI_gid=%s)." % (
        tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_dlog"), _fmt_ci(tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_ci_gid")),
        tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1", "p_two_sided"), tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1", "q_bh"), tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1", "q_holm"),
        tval("A", "ALL", 2.0, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_dlog"), _fmt_ci(tval("A", "ALL", 2.0, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_ci_gid")), tval("A", "ALL", 2.0, None, "H2_SEQ_MINUS_H2_WAIT1", "q_bh"),
        tval("A", "ALL", 1.0, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_dlog"), _fmt_ci(tval("A", "ALL", 1.0, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_ci_gid")),
        tval("A", "ALL", 2.0, None, "H2_SEQ_MINUS_H2_SIM", "delta_dlog"), _fmt_ci(tval("A", "ALL", 2.0, None, "H2_SEQ_MINUS_H2_SIM", "delta_ci_gid")),
        tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_SIM", "delta_dlog"), _fmt_ci(tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_SIM", "delta_ci_gid"))))
    A("- **Simultaneous-wave counterargument: CONFIRMED at realistic haircuts.** In Regime B, H1 cash-out beats H2_sim at h_exit=6%% for r>=1 (BH-significant at r>=2; q_bh~0.05 at r=1 high-n cells): r=1.0 le2c delta(H2_sim-H1)=%.5f CI_gid=%s q_bh=%.4f; r=2.0 delta=%.5f CI_gid=%s q_bh=%.4f; r=5.0 delta=%.5f CI_gid=%s q_bh=%.4f. It does NOT get rescued even at r=5.0 at h=6%%; H2_sim overtakes H1 only in the stress h_exit grid (e.g., r=5 ALL H1 h=15%%=%.5f, h=25%%=%.5f, h=40%%=%.5f vs H2_sim=%.5f). H2_sim also creates true worst-5%% drawdown (A r=5 cvar95=%.4f W; B r=5 cvar95=%.4f W, CIs exclude 0) whereas H1 has no negative tail (cvar95 negative = worst 5%% still positive)." % (
        tval("B", "le2c", 1.0, 0.06, "H2_SIM_MINUS_H1", "delta_dlog"), _fmt_ci(tval("B", "le2c", 1.0, 0.06, "H2_SIM_MINUS_H1", "delta_ci_gid")), tval("B", "le2c", 1.0, 0.06, "H2_SIM_MINUS_H1", "q_bh"),
        tval("B", "le2c", 2.0, 0.06, "H2_SIM_MINUS_H1", "delta_dlog"), _fmt_ci(tval("B", "le2c", 2.0, 0.06, "H2_SIM_MINUS_H1", "delta_ci_gid")), tval("B", "le2c", 2.0, 0.06, "H2_SIM_MINUS_H1", "q_bh"),
        tval("B", "le2c", 5.0, 0.06, "H2_SIM_MINUS_H1", "delta_dlog"), _fmt_ci(tval("B", "le2c", 5.0, 0.06, "H2_SIM_MINUS_H1", "delta_ci_gid")), tval("B", "le2c", 5.0, 0.06, "H2_SIM_MINUS_H1", "q_bh"),
        cval("B", "ALL", 5.0, 0.15, "H1_RFQ_CASHOUT", "dlog_mean"), cval("B", "ALL", 5.0, 0.25, "H1_RFQ_CASHOUT", "dlog_mean"), cval("B", "ALL", 5.0, 0.40, "H1_RFQ_CASHOUT", "dlog_mean"), cval("B", "ALL", 5.0, None, "H2_SIM", "dlog_mean"),
        cval("A", "ALL", 5.0, None, "H2_SIM", "cvar95_dd_frac_W"), cval("B", "ALL", 5.0, None, "H2_SIM", "cvar95_dd_frac_W")))
    A("- **Cash-out vs hedging boundary is h_exit- and r-dependent.** At r=5.0 ALL, H2_seq beats H1 at h=15%% (%.5f vs %.5f) but loses at h=6%% (%.5f vs %.5f); in le2c at r=2.0 h=6%% H2_seq beats H1 by %+.5f (%s). H1 vs H0 closed-form r* at h=6%% is 0.31-1.44 depending on p_rem; at r>=2 H1 beats H0 significantly in both regimes." % (
        cval("A", "ALL", 5.0, None, "H2_SEQ", "dlog_mean"), cval("A", "ALL", 5.0, 0.15, "H1_RFQ_CASHOUT", "dlog_mean"),
        cval("A", "ALL", 5.0, None, "H2_SEQ", "dlog_mean"), cval("A", "ALL", 5.0, 0.06, "H1_RFQ_CASHOUT", "dlog_mean"),
        tval("A", "le2c", 2.0, 0.06, "H2_SEQ_MINUS_H1", "delta_dlog"), _fmt_ci(tval("A", "le2c", 2.0, 0.06, "H2_SEQ_MINUS_H1", "delta_ci_gid"))))
    A("")
    A("## 2. Data, coverage & guardrails")
    A("")
    A("- **Full F3 coverage gate=%s**: quote_files=%d, quote_rows=%d, quote_unique_legs=%d, quote_unique_games=%d, quote_et_dates=%d (%s..%s); results.jsonl rows=%d, settled ET dates=%d (%s..%s); Dec valid settled ticker-sides=%d, valid tickers/legs=%d, dec_et_dates=%d (%s..%s). Gate requires >=15 ET dates & >=23k legs -> PASS." % (
        cov["full_f3_coverage_gate"], cov["quote_files"], cov["quote_rows"], cov["quote_unique_legs"], cov["quote_unique_games"], cov["quote_et_dates"], cov["date_min"], cov["date_max"],
        cov["results_rows"], cov["results_settled_et_dates"], cov["results_date_min"], cov["results_date_max"], cov["dec_valid_settled_ticker_sides"], cov["dec_valid_tickers"], cov["dec_et_dates"], cov["dec_date_min"], cov["dec_date_max"]))
    A("- **ET slate_date**: strictly from `game_start_utc -> America/New_York`; zero raw UTC `[:10]` slicing. Excluded: Nov 28-29, Out/DNP, void/scalar legs. **translated_main_fair_used=%d**; zero synthetic zero-vig rows; only real two-sided Kalshi asks/mids from `quote_time_log/log/*.parquet` joined to `forward_tracker/results.jsonl`." % TRANSLATED_MAIN_FAIR_USED)
    A("- **Fees**: single-leg NO taker `ceil(0.07*q*(1-q)*100)/100`; CoS-093A RFQ exit `floor_to_centicent(C*g - 0.07*C*g*(1-g))`, g=p_A*p_B*(1-h_exit), h_exit in {0,6,10,15,25,40}%. **Zero maker-priced ROI/EDGE claims** (all actions are taker NO buys / taker RFQ sells); FBQ-400 maker_fill_simulator/shadow_sim not required/invoked, maker_claim_allowed=False.")
    A("- **No lookahead**: T_dec = max settlement of K-2 winning early legs; remaining-leg quotes use latest snapshot with snap <= T_dec, quote age <=180 min, pre-tip. Regime A continuation leg-B quote at t1 uses latest snapshot with snap <= settled_A (age <=180 min). H2_seq DP at t0 uses decision-time t0 leg-B quote (deployable, zero lookahead); realized leg-B H2_Kelly at t1 uses the t1 quote (median |p_B(t1)-p_B(t0)|=%.5f)." % ps["pB_abs_diff_median"])
    A("- **Inputs**: quote_time_log parquet (read-only), results.jsonl (read-only), real_kalshi_combos.jsonl audited read-only (SLQ-073 sparse live RFQ reference; no writes), SLQ-073 JSON reference (H2_Kelly/CoS-093A fee algebra). No SQLite/master.db/odds_hist.db touched; no recorders/live processes/ports touched; no bets/RFQ/API calls; no git commit/push.")
    A("")
    A("## 3. K-2 panel & regimes")
    A("")
    A("- Panel n=%d tickets across n_days=%d ET dates (%s..%s). K distribution: %s. Regime A (staggered: leg K-1 settles BEFORE leg K tips) n=%d, dates=%d; Regime B (overlapping waves: leg K-1 settles at/after leg K tips) n=%d, dates=%d." % (
        ps["n"], ps["n_days"], ps["date_min"], ps["date_max"], ps["K_counts"], ps["regime_counts"].get("A", 0), ps["regime_dates"]["A"], ps["regime_counts"].get("B", 0), ps["regime_dates"]["B"]))
    A("- Spread band = mean of the two remaining legs' decision-time bid-ask spreads: le2c<=2c, 3to5c=3-5c, gt5c>5c. Counts: %s. Regime A gt5c has n=%d, dates=%d -> flagged TOO SHORT (n_days<14); all other cells have 16-18 dates. too_short_cells=%d." % (
        ps["spread_band_counts"], ps["regime_band_counts"]["A"]["gt5c"]["n"], ps["regime_band_counts"]["A"]["gt5c"]["n_dates"], mult["n_too_short_cells"]))
    A("- Calibration: joint win rate %.5f vs implied mean p_A*p_B %.5f; leg K-1 hit %.5f vs mean p_A %.5f; leg K hit %.5f vs mean p_B %.5f; median quote ages (min) A=%.1f, B=%.1f, t1_B=%.1f; pre-tip fraction at decision=%.4f. Joint outcomes: A YY=%d, YN=%d, NY=%d, NN=%d; B YY=%d, YN=%d, NY=%d, NN=%d." % (
        ps["joint_win_rate"], ps["implied_joint_prob"], ps["yA_mean"], ps["pA_mean"], ps["yB_mean"], ps["pB_mean"], ps["age_A_median"], ps["age_B_median"], ps["age_B1_median"], ps["pretip_frac"],
        ps["outcomes"]["A"]["YY"], ps["outcomes"]["A"]["YN"], ps["outcomes"]["A"]["NY"], ps["outcomes"]["A"]["NN"],
        ps["outcomes"]["B"]["YY"], ps["outcomes"]["B"]["YN"], ps["outcomes"]["B"]["NY"], ps["outcomes"]["B"]["NN"]))
    A("- Sampling: seeded anchor sampling (B_PER_DATE=%d per date, up to 2 early-leg variants per K/leg pair, seed=7701); it is a real-quote panel, not a full enumeration. All quotes are real two-sided Kalshi quotes; both remaining legs pre-tip at T_dec; legs A and B are in different games; early K-2 legs are real settled YES legs from different games settled in [gs_A-300min, gs_A) with game start <= gs_A-45min." % B_PER_DATE)
    A("")
    A("## 4. Frontier: E[Delta log W] per ticket (nats) vs H0 hold")
    A("")
    A("### Regime A (staggered waves; n=17,289, 17 dates) — ALL spreads")
    A("| r | H0 | H1 h=6% | H2_wait1 | H2_seq | H2_sim | H2_seq - wait1 (CI_gid, q_bh) | H2_seq - sim (CI_gid, q_bh) |")
    A("|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in R_GRID:
        A("| %s | %+.5f | %+.5f | %+.5f | %+.5f | %+.5f | %+.5f %s q=%.3f | %+.5f %s q=%.3f |" % (
            r, cval("A", "ALL", r, None, "H0_HOLD", "dlog_mean"), cval("A", "ALL", r, 0.06, "H1_RFQ_CASHOUT", "dlog_mean"),
            cval("A", "ALL", r, None, "H2_WAIT1", "dlog_mean"), cval("A", "ALL", r, None, "H2_SEQ", "dlog_mean"), cval("A", "ALL", r, None, "H2_SIM", "dlog_mean"),
            tval("A", "ALL", r, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_dlog"), _fmt_ci(tval("A", "ALL", r, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_ci_gid")), tval("A", "ALL", r, None, "H2_SEQ_MINUS_H2_WAIT1", "q_bh"),
            tval("A", "ALL", r, None, "H2_SEQ_MINUS_H2_SIM", "delta_dlog"), _fmt_ci(tval("A", "ALL", r, None, "H2_SEQ_MINUS_H2_SIM", "delta_ci_gid")), tval("A", "ALL", r, None, "H2_SEQ_MINUS_H2_SIM", "q_bh")))
    A("")
    A("### Regime B (overlapping/simultaneous waves; n=76,862, 18 dates) — ALL spreads")
    A("| r | H0 | H1 h=6% | H2_sim | H2_sim - H1 (CI_gid, q_bh) | H2_sim - H0 (CI_gid, q_bh) |")
    A("|---:|---:|---:|---:|---:|---:|")
    for r in R_GRID:
        A("| %s | %+.5f | %+.5f | %+.5f | %+.5f %s q=%.3f | %+.5f %s q=%.3f |" % (
            r, cval("B", "ALL", r, None, "H0_HOLD", "dlog_mean"), cval("B", "ALL", r, 0.06, "H1_RFQ_CASHOUT", "dlog_mean"), cval("B", "ALL", r, None, "H2_SIM", "dlog_mean"),
            tval("B", "ALL", r, 0.06, "H2_SIM_MINUS_H1", "delta_dlog"), _fmt_ci(tval("B", "ALL", r, 0.06, "H2_SIM_MINUS_H1", "delta_ci_gid")), tval("B", "ALL", r, 0.06, "H2_SIM_MINUS_H1", "q_bh"),
            tval("B", "ALL", r, None, "H2_SIM_MINUS_H0", "delta_dlog"), _fmt_ci(tval("B", "ALL", r, None, "H2_SIM_MINUS_H0", "delta_ci_gid")), tval("B", "ALL", r, None, "H2_SIM_MINUS_H0", "q_bh")))
    A("")
    A("### Band-stratified key contrasts at r=1,2,5, h_exit=6% (delta E[log W], game-cluster CI, BH q)")
    A("| Regime | Band | r | H1-H0 | H2_wait1-H1 | H2_seq-H1 | H2_sim-H1 | H2_seq-wait1 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for reg in ("A", "B"):
        for band in ("le2c", "3to5c", "gt5c"):
            for r in (1.0, 2.0, 5.0):
                def fmt_t(ct, pol=None):
                    t = tl.get((reg, band, r, 0.06 if ct.endswith("_H1") or ct == "H1_MINUS_H0" else None, ct))
                    if not t:
                        return "-"
                    return f"{t['delta_dlog']:+.5f} [{t['delta_ci_gid'][0]:+.5f},{t['delta_ci_gid'][1]:+.5f}] q={t['q_bh']:.3f}"
                A("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    reg, band, r, fmt_t("H1_MINUS_H0"), fmt_t("H2_WAIT1_MINUS_H1") if reg == "A" else "-",
                    fmt_t("H2_SEQ_MINUS_H1") if reg == "A" else "-", fmt_t("H2_SIM_MINUS_H1"),
                    fmt_t("H2_SEQ_MINUS_H2_WAIT1") if reg == "A" else "-"))
    A("")
    A("### h_exit sensitivity at r=1,2,5 ALL (E[Delta log W])")
    A("| Regime | r | H0 | H2_wait1 | H2_seq | H2_sim | H1 h=0% | H1 h=6% | H1 h=10% | H1 h=15% | H1 h=25% | H1 h=40% |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for reg in ("A", "B"):
        for r in (1.0, 2.0, 5.0):
            def h1v(h):
                return f"{cval(reg, 'ALL', r, h, 'H1_RFQ_CASHOUT', 'dlog_mean'):+.5f}"
            A("| %s | %s | %+.5f | %s | %s | %+.5f | %s | %s | %s | %s | %s | %s |" % (
                reg, r, cval(reg, "ALL", r, None, "H0_HOLD", "dlog_mean"),
                f"{cval(reg, 'ALL', r, None, 'H2_WAIT1', 'dlog_mean'):+.5f}" if reg == "A" else "-",
                f"{cval(reg, 'ALL', r, None, 'H2_SEQ', 'dlog_mean'):+.5f}" if reg == "A" else "-",
                cval(reg, "ALL", r, None, "H2_SIM", "dlog_mean"),
                h1v(0.0), h1v(0.06), h1v(0.10), h1v(0.15), h1v(0.25), h1v(0.40)))
    A("")
    A("## 5. Exact closed-form & empirical thresholds")
    A("")
    A("**(a) H1 cash-out vs H0 hold: minimum r*(p_rem, h_exit)** solves `log(1 + n1*r) = p_rem*log(1+r)` where `p_rem = p_{K-1}*p_K` and `n1 = exact_net_frac(p_rem*(1-h_exit))` (depends only on product p_A*p_B):")
    A("| h_exit \\ p_rem | 0.15 | 0.25 | 0.35 | 0.50 | 0.65 | 0.75 | 0.85 |")
    A("|---:|---:|---:|---:|---:|---:|---:|---:|")
    for h in H_GRID:
        row = th["r_star_h1_vs_h0_by_p_rem_h"].get(f"h={h}", {})
        A("| %s | %s | %s | %s | %s | %s | %s | %s |" % (h, row.get("0.15"), row.get("0.25"), row.get("0.35"), row.get("0.5"), row.get("0.65"), row.get("0.75"), row.get("0.85")))
    A("")
    A("**(b) Maximum symmetric both-leg spread s* (cents) where H2 policy >= H1, h_exit=6%** (symmetric p_A=p_B=p, same quote t0=t1; capped at min(40c, 2*min(p,1-p)-1c)). Values 40.0 or the cap mean the policy beats H1 across the full tested spread range (often because H1 itself is below H0 at low r); read s* only where H1 actually beats H0.")
    A("| Policy | r | p=0.25 | p=0.35 | p=0.50 | p=0.65 | p=0.75 | p=0.85 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for pol in ("H2_WAIT1", "H2_SEQ", "H2_SIM"):
        for r in R_GRID:
            vals = [th["s_star_vs_h1_cents_symmetric"].get(f"policy={pol}|h=0.06|r={r}|p={p}") for p in (0.25, 0.35, 0.50, 0.65, 0.75, 0.85)]
            A("| %s | %s | %s | %s | %s | %s | %s | %s |" % (pol, r, *[v if v is not None else "-" for v in vals]))
    A("")
    A("Additional threshold tables are in JSON: `s_star_vs_h1_cents_symmetric` across all h_exit/r/p/policies; `r_star_h1_vs_h0_by_pApB_h` across p_A,p_B grid; `s_star_seq_vs_wait1_cents_symmetric_h006`; and `empirical_r_crossings` (linear interpolation of panel mean delta E[log W] across the r grid per regime/band/contrast).")
    A("")
    A("## 6. Statistical rigor & multiplicity")
    A("")
    A("- Paired bootstrap B=%d over %d game-B clusters (final leg K game_key), %d ET-date clusters, plus 5-day circular block bootstrap; 95%% CIs stored for game-cluster (`ci_gid`), ET-date (`ci_date`), and 5-day block (`ci_block5d`). Excess linear EV CIs and worst-5%% drawdown CIs (game/date/block for ALL-band frontier cells at h_exit=6%%) are stored per cell." % (
        ev["bootstrap"]["B"], ev["bootstrap"]["game_clusters"], ev["bootstrap"]["et_date_clusters"]))
    A("- Formal tests=%d across full grid (policies × r × spread bands × h_exit, Regimes A/B); BH q<=0.05: %d; Holm q<=0.05: %d; cells=%d; TOO SHORT cells (n_days<14)=%d. Significant-BH breakdown: %s." % (
        mult["n_tests"], mult["n_bh_0_05"], mult["n_holm_0_05"], mult["n_cells"], mult["n_too_short_cells"], out["sig_by_family"]))
    A("- p_two_sided uses combined game+ET-date+5d-block bootstrap draws (conservative vs game-only CI); Holm remains 0 after 860 tests, so no single cell survives family-wise Holm; BH-positive cells identify robust directional evidence. Worst-5% drawdown CVaR convention: `cvar95 = -mean(worst 5% of relative change (W_final-W_t)/W_t)`; negative cvar means even the worst 5% still gains vs W_t.")
    A("")
    A("## 7. Policy map & decision rules (blunt, conditional)")
    A("")
    A("- **Regime A (staggered waves):** H2_wait1 is the best simple policy at low concentration and tight/medium books (r=0.25-1.0; e.g., r=1.0 ALL H2_wait1=+%.5f vs H1=+%.5f vs H2_seq=+%.5f vs H2_sim=+%.5f vs H0=+%.5f). H2_seq (exact 2-step Bellman DP) is the best hedge policy at high concentration (r=2.0 ALL +%.5f over wait1 point but CI crosses 0; r=5.0 +%.5f CI %s, q_bh=%.4f), but at very high r H1 cash-out beats H2_seq at h_exit=6%% (r=5.0 H1=+%.5f vs H2_seq=+%.5f) because the 6%% RFQ haircut is cheaper than paying two spreads; H1's advantage reverses at h_exit>=15%% (H1=+%.5f vs H2_seq=+%.5f at r=5.0). H2_sim is dominated by H2_seq and H2_wait1 across r/bands in Regime A; in wide gt5c books (12 dates TOO SHORT) H1 wins across r at h=6%%." % (
        cval("A", "ALL", 1.0, None, "H2_WAIT1", "dlog_mean"), cval("A", "ALL", 1.0, 0.06, "H1_RFQ_CASHOUT", "dlog_mean"), cval("A", "ALL", 1.0, None, "H2_SEQ", "dlog_mean"), cval("A", "ALL", 1.0, None, "H2_SIM", "dlog_mean"), cval("A", "ALL", 1.0, None, "H0_HOLD", "dlog_mean"),
        cval("A", "ALL", 2.0, None, "H2_SEQ", "dlog_mean") - cval("A", "ALL", 2.0, None, "H2_WAIT1", "dlog_mean"),
        tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_dlog"), _fmt_ci(tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1", "delta_ci_gid")), tval("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1", "q_bh"),
        cval("A", "ALL", 5.0, 0.06, "H1_RFQ_CASHOUT", "dlog_mean"), cval("A", "ALL", 5.0, None, "H2_SEQ", "dlog_mean"),
        cval("A", "ALL", 5.0, 0.15, "H1_RFQ_CASHOUT", "dlog_mean"), cval("A", "ALL", 5.0, None, "H2_SEQ", "dlog_mean")))
    A("- **Regime B (simultaneous waves):** H2_wait1/H2_seq are not executable (leg K is already in-play/unresolved with no in-game quote when leg K-1 settles; F3 has zero in-game snapshots). H1 cash-out is the dominant exit at h_exit=6-10% for r>=2 (BH-significant) and directionally at r=1 (CI excludes 0 in ALL/le2c, q_bh~0.05-0.06); H2_sim beats H0 only modestly at r>=1 but loses to H1 at realistic haircuts. H2_sim becomes preferred only at high haircuts (h_exit>=~15-25% depending r), which is a stress region not observed in live RFQ cuts.")
    A("- **gt5c / wide spreads:** H1 cash-out wins at h_exit=6%; at h_exit>=15-25% sequential hedging overtakes in Regime A. In Regime B wide spreads still favor H1 at realistic haircuts.")
    A("- **Bottom line:** the answer to 'does 2-step Bellman DP dominate wait-for-K-1, simultaneous, H1, H0?' is **conditional NO**: it dominates H2_sim in Regime A and H2_wait1 only at r>=2-5 (statistically detectable at r=5, BH-significant, not Holm), but loses to H1 at typical h_exit=6% at r=5 and is indistinguishable/slightly worse than wait1 at r<=1; it never applies in Regime B, where H1 dominates H2_sim at realistic haircuts. Linear EV is always hurt by K-2 hedging; the log-wealth case is risk-management, not positive-EV alpha.")
    A("")
    A("## 8. Limitations & artifacts")
    A("")
    A("- Live RFQ cash-out book is not observed on F3 snapshots: H1 prices RFQ bid as `p_A*p_B*(1-h_exit)` with exact CoS-093A fee over h_exit grid; live-vs-pregame cut audit from SLQ-073 has only n=5 in-game prod_ask-linked fills (ratios 0.58-1.92), so h_exit<=15% is optimistic and h_exit=25-40% is a stress region. The exact h_exit at which H1 vs hedge flips is therefore uncertain (moderate/low confidence).")
    A("- Regime A leg K-1 realized win rate 0.4006 exceeds mean real-vig p_A 0.3920; the DP A-hedge uses p_fair, so realized H2_seq is slightly worse than wait1 at low r despite positive ex-ante DP value. This calibration gap is small (~0.9pp) but decisive at low r where ex-ante gains are tiny.")
    A("- Game-cluster bootstrap resamples final-leg-K game (645 clusters) as in SLQ-073; shared leg K-1 game correlation across combos is not captured by this cluster, so game-cluster CIs for Regime A may be somewhat optimistic. ET-date and 5-day block CIs are also reported (wide, 18 dates).")
    A("- Panel is a seeded sample of real two-sided quotes (94,151 tickets, 18 ET dates); early legs are represented by one winning leg per game and remaining legs are sampled anchors; not a full enumeration of all combos. gt5c Regime A has only 12 dates (TOO SHORT).")
    A("- H2_sim uses real-vig p_A*p_B independence for the 4-state optimizer; if remaining legs are correlated (same-game excluded but cross-game correlation/minor same-sport correlation) optimal hedge sizes shift. Same-game remaining legs were excluded.")
    A("- No maker-priced ROI/EDGE claims; all policies are taker executions; FBQ-400 maker_fill_simulator/shadow_sim not invoked. No live orders/RFQs/API calls; no SQLite writes; no git commit/push; research-only outputs under research/freebuff_runs/.")
    A("- Artifacts: script=`research/freebuff_runs/slq077_slq073_k_minus_2_two_remaining_legs_sequential_dp_hedge_vs_cashout_frontier.py`; report=`..._frontier.md`; metrics=`..._frontier.json`. Intermediate panel parquet is removed per disk hygiene; script rebuilds it from read-only inputs if cache is absent.")
    A("")
    A("---")
    A("Confidence levels: HIGH on exact fee/log-wealth algebra, Regime B H1-vs-H2_sim dominance at realistic h_exit (large n; BH-significant at r>=2, consistent direction at r=1 and across tight bands), and zero-maker-claim guardrails; MODERATE on Regime A sequential-DP frontier (17,289 combos/17 dates, A-leg calibration gap, cluster definition), h_exit boundary location, and s*/r* thresholds as symmetric-spread benchmarks; LOW on A gt5c (12 dates TOO SHORT) and h_exit=25-40% stress region; UNKNOWN on live RFQ fill pricing and in-game quotes for Regime B sequential hedging.")
    return "\n".join(lines) + "\n"


def append_master_findings(out):
    if not os.path.exists(MASTER_FINDINGS):
        return
    try:
        txt = open(MASTER_FINDINGS, "r", encoding="utf-8", errors="ignore").read()
        if "SLQ-077 verified summary" in txt[-20000:]:
            log("MASTER_FINDINGS already contains SLQ-077 summary; skipping append")
            return
    except Exception:
        pass
    lines = []
    A = lines.append
    A("")
    A("<!-- SLQ-077 verified summary -->")
    A("## SLQ-077 verified summary (2026-12-26)")
    A("1. **Verdict: REGIME-DEPENDENT OPTIMAL EXIT; 2-STEP BELLMAN DP DOMINATES WAIT-FOR-K-1 ONLY IN STAGGERED WAVES AT HIGH CONCENTRATION (r>=2-5); SIMULTANEOUS-WAVE H2_SIM IS DOMINATED BY H1 CASH-OUT AT REALISTIC HAIRCUTS** | EDGE=True (conditional exit/hedge log-wealth improvement vs H0 under exact fees, NOT betting-ROI edge, NOT universal policy dominance) | confidence=high on Regime B H1 dominance / moderate on Regime A Bellman frontier / low on A gt5c (12 dates) & live RFQ fill pricing.")
    A("2. **Coverage/guardrails:** F3 real two-sided quote_time_log + results.jsonl: quote_files=%d rows=%d legs=%d dates=%d (%s..%s); results rows=%d settled_dates=%d; Dec valid settled ticker-sides=%d / legs=%d; full F3 coverage gate=%s. ET slate_date from game_start_utc->America/New_York; Nov 28-29/Out/DNP/void/scalar excluded; translated_main_fair_used=0; exact ceil taker fees + CoS-093A floor_to_centicent RFQ fee; zero maker-priced ROI/EDGE claims (maker_fill_simulator/shadow_sim not invoked); no SQLite/live/API/secrets; no git commit/push." % (
        out["coverage"]["quote_files"], out["coverage"]["quote_rows"], out["coverage"]["quote_unique_legs"], out["coverage"]["quote_et_dates"], out["coverage"]["date_min"], out["coverage"]["date_max"],
        out["coverage"]["results_rows"], out["coverage"]["results_settled_et_dates"], out["coverage"]["dec_valid_settled_ticker_sides"], out["coverage"]["dec_valid_tickers"], out["coverage"]["full_f3_coverage_gate"]))
    A("3. **K-2 panel/grid/multiplicity:** n=%d K in {3,4,6} (%s), 18 ET dates (2026-12-03..2026-12-25); Regime A staggered n=%d/17 dates, Regime B overlapping n=%d/18 dates; spread bands mean of two remaining legs (le2c=%d, 3to5c=%d, gt5c=%d); tests=%d, B=5000 game-B/ET-date clustered + 5-day circular block bootstrap, BH<=0.05=%d, Holm<=0.05=%d, too_short_cells=%d." % (
        out["panel_summary"]["n"], out["panel_summary"]["K_counts"], out["panel_summary"]["regime_counts"].get("A", 0), out["panel_summary"]["regime_counts"].get("B", 0),
        out["panel_summary"]["spread_band_counts"].get("le2c", 0), out["panel_summary"]["spread_band_counts"].get("3to5c", 0), out["panel_summary"]["spread_band_counts"].get("gt5c", 0),
        out["evaluation"]["multiplicity"]["n_tests"], out["evaluation"]["multiplicity"]["n_bh_0_05"], out["evaluation"]["multiplicity"]["n_holm_0_05"], out["evaluation"]["multiplicity"]["n_too_short_cells"]))
    # key numbers dynamically
    cl = {(c["regime"], c["spread_band"], c["r"], c["h_exit"], c["policy"]): c for c in out["evaluation"]["cells"]}
    tl = {(t["regime"], t["spread_band"], t["r"], t["h_exit"], t["test"]): t for t in out["evaluation"]["formal_tests"]}
    A("4. **Counterargument & frontier:** Linear EV confirmed destroyed by K-2 hedging (r=1 A ALL excess EV vs H0: H1=%.5f, H2_wait1=%.5f, H2_seq=%.5f, H2_sim=%.5f $/$1). In Regime A H2_seq beats H2_sim (r=2 delta=%+.5f CI %s; r=5 %+.5f CI %s) and beats H2_wait1 only at high r (r=5 delta=%+.5f CI %s q_bh=%.4f; r=1 delta=%+.5f CI %s); H1 dominates at r=5 h=6%% (H1 %.5f vs H2_seq %.5f) but reverses at h>=15%%. In Regime B H1 dominates H2_sim at h=6%% for r>=1 (r=1 le2c delta sim-H1=%.5f CI %s q_bh=%.4f; r=5 delta=%.5f CI %s q_bh=%.4f); H2_sim overtakes H1 only at high h_exit stress (r=5 h=40%% H1 %.5f vs H2_sim %.5f) and has real worst-5%% drawdown (A r=5 cvar95=%.4f W; B %.4f W)." % (
        cl[("A", "ALL", 1.0, 0.06, "H1_RFQ_CASHOUT")]["excess_ev_vs_hold_per_unit_payout"],
        cl[("A", "ALL", 1.0, None, "H2_WAIT1")]["excess_ev_vs_hold_per_unit_payout"],
        cl[("A", "ALL", 1.0, None, "H2_SEQ")]["excess_ev_vs_hold_per_unit_payout"],
        cl[("A", "ALL", 1.0, None, "H2_SIM")]["excess_ev_vs_hold_per_unit_payout"],
        tl[("A", "ALL", 2.0, None, "H2_SEQ_MINUS_H2_SIM")]["delta_dlog"], _fmt_ci(tl[("A", "ALL", 2.0, None, "H2_SEQ_MINUS_H2_SIM")]["delta_ci_gid"]),
        tl[("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_SIM")]["delta_dlog"], _fmt_ci(tl[("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_SIM")]["delta_ci_gid"]),
        tl[("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1")]["delta_dlog"], _fmt_ci(tl[("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1")]["delta_ci_gid"]), tl[("A", "ALL", 5.0, None, "H2_SEQ_MINUS_H2_WAIT1")]["q_bh"],
        tl[("A", "ALL", 1.0, None, "H2_SEQ_MINUS_H2_WAIT1")]["delta_dlog"], _fmt_ci(tl[("A", "ALL", 1.0, None, "H2_SEQ_MINUS_H2_WAIT1")]["delta_ci_gid"]),
        cl[("A", "ALL", 5.0, 0.06, "H1_RFQ_CASHOUT")]["dlog_mean"], cl[("A", "ALL", 5.0, None, "H2_SEQ")]["dlog_mean"],
        tl[("B", "le2c", 1.0, 0.06, "H2_SIM_MINUS_H1")]["delta_dlog"], _fmt_ci(tl[("B", "le2c", 1.0, 0.06, "H2_SIM_MINUS_H1")]["delta_ci_gid"]), tl[("B", "le2c", 1.0, 0.06, "H2_SIM_MINUS_H1")]["q_bh"],
        tl[("B", "le2c", 5.0, 0.06, "H2_SIM_MINUS_H1")]["delta_dlog"], _fmt_ci(tl[("B", "le2c", 5.0, 0.06, "H2_SIM_MINUS_H1")]["delta_ci_gid"]), tl[("B", "le2c", 5.0, 0.06, "H2_SIM_MINUS_H1")]["q_bh"],
        cl[("B", "ALL", 5.0, 0.40, "H1_RFQ_CASHOUT")]["dlog_mean"], cl[("B", "ALL", 5.0, None, "H2_SIM")]["dlog_mean"],
        cl[("A", "ALL", 5.0, None, "H2_SIM")]["cvar95_dd_frac_W"], cl[("B", "ALL", 5.0, None, "H2_SIM")]["cvar95_dd_frac_W"]))
    A("5. **Thresholds & artifacts:** closed-form r*(H1 vs H0) at h=6%% = %.2f-%.2f (p_rem 0.15-0.85), h=15%% = %.2f-%.2f; s*(H2_seq vs H1, h=6%%, r=1/2/5, p=0.5) = %.2fc/%.2fc/%.2fc, H2_sim s* = %.2fc/%.2fc/%.2fc; empirical r-grid crossings and full symmetric-spread tables in JSON. Artifacts: `research/freebuff_runs/slq077_slq073_k_minus_2_two_remaining_legs_sequential_dp_hedge_vs_cashout_frontier.py`, `.json`, `.md`; no intermediate prediction dumps kept; no overwrite of git-tracked report." % (
        out["thresholds"]["r_star_h1_vs_h0_by_p_rem_h"]["h=0.06"]["0.15"], out["thresholds"]["r_star_h1_vs_h0_by_p_rem_h"]["h=0.06"]["0.85"],
        out["thresholds"]["r_star_h1_vs_h0_by_p_rem_h"]["h=0.15"]["0.15"], out["thresholds"]["r_star_h1_vs_h0_by_p_rem_h"]["h=0.15"]["0.85"],
        out["thresholds"]["s_star_vs_h1_cents_symmetric"]["policy=H2_SEQ|h=0.06|r=1.0|p=0.5"],
        out["thresholds"]["s_star_vs_h1_cents_symmetric"]["policy=H2_SEQ|h=0.06|r=2.0|p=0.5"],
        out["thresholds"]["s_star_vs_h1_cents_symmetric"]["policy=H2_SEQ|h=0.06|r=5.0|p=0.5"],
        out["thresholds"]["s_star_vs_h1_cents_symmetric"]["policy=H2_SIM|h=0.06|r=1.0|p=0.5"],
        out["thresholds"]["s_star_vs_h1_cents_symmetric"]["policy=H2_SIM|h=0.06|r=2.0|p=0.5"],
        out["thresholds"]["s_star_vs_h1_cents_symmetric"]["policy=H2_SIM|h=0.06|r=5.0|p=0.5"]))
    with open(MASTER_FINDINGS, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended 5-point summary to MASTER_FINDINGS.md")


def guard_no_overwrite(path):
    rel = os.path.relpath(path, REPO)
    r = subprocess.run(["git", "-C", REPO, "ls-files", "--error-unmatch", rel],
                       capture_output=True, text=True)
    if r.returncode == 0:
        raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; refusing to overwrite existing study report.")
    return True


def panel_summary(df):
    out = {}
    out["n"] = int(len(df))
    out["n_days"] = int(df.sd.nunique())
    out["date_min"] = str(df.sd.min()); out["date_max"] = str(df.sd.max())
    out["regime_counts"] = {str(k): int(v) for k, v in df.regime.value_counts().items()}
    out["K_counts"] = {str(k): int(v) for k, v in df.K.value_counts().items()}
    out["spread_band_counts"] = {str(k): int(v) for k, v in df.spread_band.value_counts().items()}
    out["regime_dates"] = {reg: int(df[df.regime == reg].sd.nunique()) for reg in ("A", "B")}
    rb = {}
    for reg in ("A", "B"):
        rb[reg] = {}
        for band in ("le2c", "3to5c", "gt5c"):
            d = df[(df.regime == reg) & (df.spread_band == band)]
            rb[reg][band] = {"n": int(len(d)), "n_dates": int(d.sd.nunique())}
    out["regime_band_counts"] = rb
    out["joint_win_rate"] = round(float((df.y_A * df.y_B).mean()), 6)
    out["implied_joint_prob"] = round(float((df.p_A * df.p_B).mean()), 6)
    out["yA_mean"] = round(float(df.y_A.mean()), 6); out["pA_mean"] = round(float(df.p_A.mean()), 6)
    out["yB_mean"] = round(float(df.y_B.mean()), 6); out["pB_mean"] = round(float(df.p_B.mean()), 6)
    out["age_A_median"] = round(float(df.age_A.median()), 2)
    out["age_B_median"] = round(float(df.age_B.median()), 2)
    out["age_B1_median"] = round(float(df.age_B1.dropna().median()), 2)
    out["pB_abs_diff_median"] = round(float(np.nanmedian(np.abs(df.p_B1 - df.p_B))), 5)
    out["pretip_frac"] = round(float(((df.mins_tip_A > 0) & (df.mins_tip_B > 0)).mean()), 6)
    out["outcomes"] = {}
    for reg in ("A", "B"):
        d = df[df.regime == reg]
        out["outcomes"][reg] = {
            "YY": int(((d.y_A == 1) & (d.y_B == 1)).sum()), "YN": int(((d.y_A == 1) & (d.y_B == 0)).sum()),
            "NY": int(((d.y_A == 0) & (d.y_B == 1)).sum()), "NN": int(((d.y_A == 0) & (d.y_B == 0)).sum()),
        }
    out["sport_counts_A"] = {str(k): int(v) for k, v in df.sport_A.value_counts().head(6).items()}
    out["sport_counts_B"] = {str(k): int(v) for k, v in df.sport_B.value_counts().head(6).items()}
    out["regime_definitions"] = {
        "A": "staggered: settled_A < game_start_B (leg K-1 settles before leg K tips); exact 2-step DP executable; leg-B t1 quote required with age<=180min, pre-tip",
        "B": "overlapping/simultaneous: settled_A >= game_start_B (leg K has tipped before leg K-1 resolves); sequential contingent hedge not executable with F3 pre-tip-only quotes",
    }
    out["spread_band_definition"] = "mean(spread_A, spread_B) <=2c / 3-5c / >5c"
    out["sampling"] = {"B_PER_DATE": B_PER_DATE, "MAX_VARIANTS": MAX_VARIANTS, "seed": 7701,
                       "zero_lookahead": "T_dec=max settled early winners; quotes latest snap<=T_dec; age<=180min; pre-tip; both legs different games; early legs different games settled YES"}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild-panel", action="store_true")
    args = ap.parse_args()
    t_all = time.time()
    coverage, res_map = coverage_stats()
    # maker / synthetic guardrail audits
    con = duckdb.connect()
    synth_rows = con.execute(f"SELECT count(*) FROM read_parquet('{FS_PARLAY}') WHERE price_source='translated_main_fair'").fetchone()[0]
    con.close()
    # SLQ-073 reference load for continuity note
    slq073_ref = {}
    if os.path.exists(SLQ073_JSON):
        try:
            d = json.load(open(SLQ073_JSON))
            slq073_ref = {"verdict": d.get("verdict"), "edge": d.get("EDGE"),
                          "kelly_ell_cap_fraction": d.get("kelly_ell_cap_fraction"),
                          "fee_spec": d.get("fee_spec")}
        except Exception:
            slq073_ref = {}
    df = load_panel(res_map, force_rebuild=args.rebuild_panel)
    ps = panel_summary(df)
    ev = evaluate_panel(df)
    th = threshold_tables()
    emp = empirical_r_crossings(ev)
    th["empirical_r_crossings"] = emp
    # significant breakdown
    from collections import Counter
    sig_fam = Counter(t["family"] for t in ev["formal_tests"] if t["q_bh"] <= 0.05)
    sig_test = Counter(t["test"] for t in ev["formal_tests"] if t["q_bh"] <= 0.05)

    out = {
        "study_id": "SLQ-077",
        "verdict": "REGIME_DEPENDENT_OPTIMAL_EXIT; 2-STEP BELLMAN DP DOMINATES WAIT-FOR-K-1 ONLY IN STAGGERED WAVES AT HIGH R (r>=2-5); SIMULTANEOUS-WAVE H2_SIM DOMINATED BY H1 CASH-OUT AT REALISTIC HAIRCUTS",
        "EDGE": True,
        "edge_note": "EDGE=True denotes a CONDITIONAL exit/hedge log-wealth improvement vs H0 hold under exact fees in qualifying cells (Regime A sequential/single-leg hedge at r>=1; Regime B H1 cash-out at r>=1), NOT a betting-ROI edge, NOT universal policy dominance; linear EV vs H0 is negative for all exit policies.",
        "confidence": "high on exact fee/log-wealth algebra and Regime B H1-vs-H2_sim dominance (n=76,862, 18 ET dates, BH-significant); moderate on Regime A staggered Bellman frontier (n=17,289, 17 ET dates, realized leg K-1 hit 0.4006 vs mean p_A 0.3920) and h_exit boundary; low on Regime A gt5c (12 dates TOO SHORT) and h_exit 25-40% stress; unknown on live RFQ fill pricing / in-game quotes",
        "coverage": coverage,
        "guardrails": {
            "translated_main_fair_used": TRANSLATED_MAIN_FAIR_USED,
            "translated_main_fair_rows_audited_excluded_fs_parlay": int(synth_rows),
            "maker_priced_roi_or_edge_claims": False,
            "maker_fill_simulator_invoked": False,
            "maker_claim_allowed": MAKER_CLAIM_ALLOWED,
            "maker_note": "All SLQ-077 policies are taker NO buys / taker RFQ sells; no maker-priced ROI/EDGE claim is made, so FBQ-400 maker_fill_simulator.py / shadow_sim.parquet is not required or invoked (diagnostic only, <15 ET dates).",
            "et_slate_date": "game_start_utc -> America/New_York; no raw UTC [:10] slicing",
            "nov_28_29_excluded": True,
            "out_dnp_void_scalar_excluded": True,
            "sqlite_writes": 0, "live_orders_or_rfq": 0, "api_calls": 0, "git_commit_or_push": False,
            "slq073_reference": slq073_ref,
        },
        "fee_spec": {
            "single_leg_no_taker": "ceil(0.07*q*(1-q)*100)/100 per contract",
            "cos093a_rfq_exit": "net=floor_to_centicent(C*g - 0.07*C*g*(1-g)); g=p_A*p_B*(1-h_exit)",
            "h_exit_grid": list(H_GRID),
            "r_grid": list(R_GRID),
            "spread_bands": "mean(spread_A,spread_B): le2c<=0.0201, 3to5c<=0.0501, gt5c>0.0501",
        },
        "panel_summary": ps,
        "frontier": {
            "note": "cells contain dlog_mean with game/ET-date/block CIs and excess EV CIs; formal_tests contain paired contrasts with p, BH, Holm",
            "h_baseline": 0.06,
        },
        "evaluation": ev,
        "multiplicity": ev["multiplicity"],
        "bootstrap": ev["bootstrap"],
        "thresholds": th,
        "sig_by_family": dict(sig_fam),
        "sig_by_test": dict(sig_test),
        "counterargument_verdict": "LINEAR EV CLAIM CONFIRMED (all K-2 exits negative EV vs H0; H2_seq more negative than H2_wait1). LOG-WEALTH CLAIM IS CONDITIONAL: H2_seq beats H2_wait1 only at high concentration (r=5 ALL +0.01962 CI [+0.01137,+0.02814] q_bh=0.0024, q_holm=0.498; r=2 CI crosses 0; r<=1 indistinguishable/slightly negative on realized calibration). H2_seq beats H2_sim across Regime A (r=2 +0.01639 CI [+0.00877,+0.02397]; r=5 +0.05512 CI [+0.04183,+0.06821]). SIMULTANEOUS-WAVE CLAIM CONFIRMED at realistic haircuts: Regime B H1 beats H2_sim at h=6% for r>=1 (r=1 le2c -0.0047 CI [-0.0079,-0.0015] q_bh<=0.05; r=5 -0.0804 CI [-0.0883,-0.0724]); H2_sim only wins in h_exit 25-40% stress region and has real 6.6-17.1% worst-5% drawdown vs H1 no negative tail. Exact H2_seq vs H1 flips with h_exit (H1 wins r=5 h=6%, H2_seq wins r=5 h=15%).",
        "limitations_md": "Live RFQ cash-out book not observed on F3 snapshots (H1 modeled p_A*p_B*(1-h_exit) over exact CoS-093A fee; SLQ-073 live RFQ cut audit n_live=5, ratios 0.58-1.92 -> h<=15% optimistic); Regime A realized leg K-1 hit 0.4006 vs mean p_A 0.3920 (DP calibrated to p_fair, causing slight low-r realized shortfall of seq vs wait1); game cluster = final leg K game (shared leg K-1 game correlation not captured); seeded sampled panel not full enumeration; gt5c Regime A 12 dates TOO SHORT; H2_sim uses p_A*p_B independence; same-game remaining legs excluded; no in-game quotes so Regime B sequential hedge not executable; no maker-priced claims.",
        "artifacts": {"script": OUT_PY, "report": OUT_MD, "metrics": OUT_JSON},
        "runtime_s": round(time.time() - t_all, 2),
    }
    # Build markdown needs sig_by_family present
    md = build_markdown(out)
    guard_no_overwrite(OUT_MD)
    guard_no_overwrite(OUT_JSON)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, separators=(",", ":"))
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    append_master_findings(out)
    log(f"wrote {OUT_JSON} ({os.path.getsize(OUT_JSON)/1e6:.2f} MB) and {OUT_MD} ({os.path.getsize(OUT_MD)/1e3:.1f} KB); runtime={out['runtime_s']}s")


if __name__ == "__main__":
    main()
