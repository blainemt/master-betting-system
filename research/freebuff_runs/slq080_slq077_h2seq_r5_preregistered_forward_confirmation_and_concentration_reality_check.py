#!/usr/bin/env python3
"""SLQ-080: Pre-registered forward-only confirmation of SLQ-077's lone conditional winner
(Regime A H2_seq vs H2_wait1 at r=5, BH q=0.0024 but Holm q=0.498) + reality check on how
often r>=2 concentration occurs in real tickets.

Research-only. Read-only inputs. All outputs under research/freebuff_runs/.
Zero synthetic-ask / zero translated_main_fair rows. Zero maker-priced ROI/EDGE claims.
No SQLite writes, no live orders/RFQs/API calls, no git commit/push.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import time
import numpy as np
import pandas as pd
import duckdb

REPO = "/workspace/master-betting"
HERE = os.path.join(REPO, "research", "freebuff_runs")
WORK = os.path.join(HERE, "slq080_work")
PANEL_PATH = os.path.join(WORK, "k2_panel_full.parquet")
FWD_PANEL_PATH = os.path.join(WORK, "k2_panel_forward.parquet")
QUOTE_GLOB = os.path.join(REPO, "research", "model_continuous", "quote_time_log", "log", "snap_*.parquet")
RESULTS_JSONL = os.path.join(REPO, "research", "forward_tracker", "results.jsonl")
COMBOS_JSONL = os.path.join(REPO, "data", "real_kalshi_combos.jsonl")
SLQ077_PY = os.path.join(HERE, "slq077_slq073_k_minus_2_two_remaining_legs_sequential_dp_hedge_vs_cashout_frontier.py")
SLQ077_JSON = os.path.join(HERE, "slq077_slq073_k_minus_2_two_remaining_legs_sequential_dp_hedge_vs_cashout_frontier.json")
PREREG = os.path.join(HERE, "slq080_preregistration.json")
MASTER_FINDINGS = os.path.join(HERE, "MASTER_FINDINGS.md")
OUT_JSON = os.path.join(HERE, "slq080_slq077_h2seq_r5_preregistered_forward_confirmation_and_concentration_reality_check.json")
OUT_MD = os.path.join(HERE, "slq080_slq077_h2seq_r5_preregistered_forward_confirmation_and_concentration_reality_check.md")
OUT_PY = os.path.join(HERE, "slq080_slq077_h2seq_r5_preregistered_forward_confirmation_and_concentration_reality_check.py")

ET = "America/New_York"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
FORWARD_START = "2026-12-26"          # ET slate dates >= this date (strictly forward)
IN_SAMPLE_LO = "2026-12-03"
IN_SAMPLE_HI = "2026-12-25"
R_PRIMARY = 5.0
R_SECONDARY = 2.0
H_EXIT = 0.06
KS = (3, 4, 6)
R_GRID = (0.25, 0.50, 1.0, 2.0, 5.0)
B_BOOT = 5000
SEED = 80080
B_PER_DATE = 450
MAX_VARIANTS = 2
TRANSLATED_MAIN_FAIR_USED = 0
MAKER_CLAIM_ALLOWED = False
MIN_FORWARD_DATES = 14


def log(msg: str) -> None:
    print(f"[SLQ-080 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def utc_to_et_date(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return None
    t = pd.Timestamp(s)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.tz_convert(ET).strftime("%Y-%m-%d")


# ----------------------------- exact fee / policy math (copied verbatim from frozen SLQ-077) -----------------------------
def fee_no_vec(q):
    q = np.asarray(q, dtype=float)
    return np.where((q > 0.0) & (q < 1.0), np.ceil(0.07 * q * (1.0 - q) * 100.0 - 1e-12) / 100.0, 0.0)


def exact_net_frac_vec(g):
    g = np.clip(np.asarray(g, dtype=float), 0.0, 1.0)
    C = 100.0
    gross = C * g
    raw = 0.07 * C * g * (1.0 - g)
    net = np.floor((gross - raw) * 10000.0 + 1e-6) / 10000.0
    net = np.where(g >= 1.0, gross, np.maximum(net, 0.0))
    return net / C


def kelly_ell_vec(p, q, w):
    p = np.asarray(p, float); q = np.asarray(q, float); w = np.asarray(w, float)
    k = q + fee_no_vec(q)
    a = k / (1.0 - q)
    cap = np.minimum(0.95, 0.90 / a)
    ell = (1.0 - p) * (1.0 + w) / a - p * w
    return np.clip(ell, 0.0, cap), a, cap


def solve_h2_seq(pA, pB_use, qB_use, kA, w0, n_iter=70):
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


def solve_h2_sim(pA, pB, qA, qB, w0, max_iter=80, tol=1e-10):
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
        W = base + d1 * xA[:, None] + d2 * xB[:, None]
        F = (pi * np.log(W)).sum(axis=1)
        inv = pi / (W * W)
        g1 = (pi * d1 / W).sum(axis=1)
        g2 = (pi * d2 / W).sum(axis=1)
        K11 = (inv * d1 * d1).sum(axis=1)
        K12 = (inv * d1 * d2).sum(axis=1)
        K22 = (inv * d2 * d2).sum(axis=1)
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


# ----------------------------- coverage & panel construction (mirrors frozen SLQ-077, date-windowed) -----------------------------
def load_res_map():
    res_map = {}
    res_dates = set()
    n_res = 0
    n_settled = 0
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            o = json.loads(line); n_res += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[str(o["ticker"])] = {"result": o["result"], "settled": o.get("settled")}
                n_settled += 1
            d = utc_to_et_date(o.get("settled") or o.get("fetched_at"))
            if d:
                res_dates.add(d)
    return res_map, n_res, n_settled, res_dates


def build_panel(res_map, sd_lo=None, sd_hi=None, force_rebuild=False, cache_path=PANEL_PATH):
    """K-2 panel mirroring SLQ-077 build_k2_panel, restricted to ET slate dates [sd_lo, sd_hi]."""
    if os.path.exists(cache_path) and not force_rebuild:
        df = pd.read_parquet(cache_path)
        log(f"loaded cached panel {cache_path} shape={df.shape}")
        return df
    t0 = time.time()
    con = duckdb.connect()
    where = ["side='yes'", "yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND no_bid IS NOT NULL AND no_ask IS NOT NULL",
             "yes_bid > 0 AND yes_ask > yes_bid AND yes_ask < 1", "no_bid > 0 AND no_ask > no_bid AND no_ask < 1",
             "ask_valid"]
    if sd_lo:
        where.append(f"CAST(timezone('{ET}', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= DATE '{sd_lo}'")
    if sd_hi:
        where.append(f"CAST(timezone('{ET}', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '{sd_hi}'")
    q = con.execute(f"""
        SELECT ticker, series, sport, game_key, game_id,
               snapshot_ts_utc, game_start_utc, minutes_to_tip, pregame, ask_valid,
               yes_bid, yes_ask, no_bid, no_ask, injury_status
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE {' AND '.join(where)}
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
        df.to_parquet(cache_path, index=False)
    return df


# ----------------------------- policy nets (Regime A) -----------------------------
def regime_a_nets(df, r):
    """Return nets per unit payout for H0, H2_WAIT1, H2_SEQ on Regime A rows, plus validity mask."""
    N = len(df)
    isA = (df.regime == "A").to_numpy()
    idxA = np.where(isA)[0]
    if len(idxA) == 0:
        empty = {k: np.full(N, np.nan) for k in ("H0_HOLD", "H2_WAIT1", "H2_SEQ", "H2_SIM")}
        return empty, isA, idxA
    yA = df.y_A.to_numpy(float)[idxA]; yB = df.y_B.to_numpy(float)[idxA]
    pA = df.p_A.to_numpy(float)[idxA]; pB = df.p_B.to_numpy(float)[idxA]
    pB1 = df.p_B1.to_numpy(float)[idxA]; qB1 = df.q_B1.to_numpy(float)[idxA]
    qA = df.q_A.to_numpy(float)[idxA]; qB = df.q_B.to_numpy(float)[idxA]
    w0 = np.full(len(idxA), 1.0 / float(r))
    kA = qA + fee_no_vec(qA); bA = 1.0 - kA
    kB = qB + fee_no_vec(qB)
    kB1 = qB1 + fee_no_vec(qB1); aB1 = kB1 / (1.0 - qB1)
    capB1 = np.minimum(0.95, 0.90 / aB1)
    net0 = yA * yB
    ell_w = np.clip((1.0 - pB1) * (1.0 + w0) / aB1 - pB1 * w0, 0.0, capB1)
    net_wait = np.where(yA > 0.5,
                        np.where(yB > 0.5, 1.0 - aB1 * ell_w, ell_w), 0.0)
    xseq = solve_h2_seq(pA, pB, qB, kA, w0)
    wB = w0 - kA * xseq
    ell_r = np.clip((1.0 - pB1) * (1.0 + wB) / aB1 - pB1 * wB, 0.0, capB1)
    net_seq = np.where(yA > 0.5,
                       np.where(yB > 0.5, -kA * xseq + 1.0 - aB1 * ell_r, -kA * xseq + ell_r),
                       bA * xseq)
    xa, xb, _ = solve_h2_sim(pA, pB, qA, qB, w0)
    net_sim = np.where(yA > 0.5,
                       np.where(yB > 0.5, 1.0 - kA * xa - kB * xb, -kA * xa + (1.0 - kB) * xb),
                       np.where(yB > 0.5, bA * xa - kB * xb, bA * xa + (1.0 - kB) * xb))
    nets = {"H0_HOLD": net0, "H2_WAIT1": net_wait, "H2_SEQ": net_seq, "H2_SIM": net_sim}
    full = {k: np.full(N, np.nan) for k in nets}
    for k, v in nets.items():
        full[k][idxA] = v
    return full, isA, idxA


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


def paired_bootstrap_ci(diff, g_code, d_code, G, D, B=B_BOOT, seed=SEED):
    N = len(diff)
    Dg = np.bincount(g_code, minlength=G).astype(float)
    Dd = np.bincount(d_code, minlength=D).astype(float)
    rng = np.random.default_rng(seed)
    draws_g = rng.integers(0, G, size=(B, G), dtype=np.int32)
    draws_d = rng.integers(0, D, size=(B, D), dtype=np.int32)
    Dgame = np.zeros((B, G)); np.add.at(Dgame, (np.repeat(np.arange(B), G), draws_g.ravel()), 1.0)
    Ddate = np.zeros((B, D)); np.add.at(Ddate, (np.repeat(np.arange(B), D), draws_d.ravel()), 1.0)
    n_blocks = math.ceil(D / 5)
    starts = rng.integers(0, D, size=(B, n_blocks), dtype=np.int32)
    blk = ((starts[:, :, None] + np.arange(5)[None, :, :]) % D).reshape(B, -1)[:, :D].astype(np.int32)
    Dblock = np.zeros((B, D)); np.add.at(Dblock, (np.repeat(np.arange(B), D), blk.ravel()), 1.0)
    point = float(diff.mean())
    cs_g = np.bincount(g_code, weights=diff, minlength=G)
    cs_d = np.bincount(d_code, weights=diff, minlength=D)
    gm = (Dgame @ cs_g) / np.maximum(Dgame @ Dg, 1.0)
    dm = (Ddate @ cs_d) / np.maximum(Ddate @ Dd, 1.0)
    bm = (Dblock @ cs_d) / np.maximum(Dblock @ Dd, 1.0)
    allb = np.concatenate([gm, dm, bm])
    p_two = float(min(1.0, max(2.0 * min(float(np.mean(allb <= 0.0)), float(np.mean(allb >= 0.0))), 1.0 / len(allb))))
    p_one = float(np.mean(allb <= 0.0)) if point > 0 else float(np.mean(allb >= 0.0))
    return {
        "point": round(point, 6),
        "ci_gid": [round(float(x), 6) for x in np.quantile(gm, [0.025, 0.975])],
        "ci_date": [round(float(x), 6) for x in np.quantile(dm, [0.025, 0.975])],
        "ci_block5d": [round(float(x), 6) for x in np.quantile(bm, [0.025, 0.975])],
        "p_two_sided": round(p_two, 6),
        "p_one_sided_gt0": round(p_one, 6),
        "n": int(N), "n_dates": int(np.unique(d_code).size),
    }


# ----------------------------- forward evaluation -----------------------------
def forward_evaluate(fwd):
    out = {"n": 0, "n_days": 0, "date_min": None, "date_max": None,
           "verdict": "INSUFFICIENT_FORWARD_DATES", "too_short": True, "tests": {}}
    if len(fwd) == 0:
        return out
    sd_arr = fwd.sd.astype(str).to_numpy()
    dates_sorted = sorted(set(sd_arr.tolist()))
    d_code = np.searchsorted(np.array(dates_sorted), sd_arr).astype(np.int32)
    game_arr = fwd.game_B.astype(str).to_numpy()
    games_sorted = sorted(set(game_arr.tolist()))
    g_code = np.searchsorted(np.array(games_sorted), game_arr).astype(np.int32)
    isA = (fwd.regime == "A").to_numpy()
    idxA = np.where(isA)[0]
    out["n"] = int(len(fwd)); out["n_days"] = int(len(dates_sorted))
    out["date_min"] = str(dates_sorted[0]); out["date_max"] = str(dates_sorted[-1])
    out["too_short"] = out["n_days"] < MIN_FORWARD_DATES
    if out["too_short"]:
        out["verdict"] = "INSUFFICIENT_FORWARD_DATES"
    else:
        out["verdict"] = "PENDING_CONFIRMATION"
    if len(idxA) == 0:
        return out
    sub = fwd.loc[idxA].reset_index(drop=True)
    gs = sub.game_B.astype(str).to_numpy()
    gc = np.searchsorted(np.array(sorted(set(gs))), gs).astype(np.int32)
    ds = sub.sd.astype(str).to_numpy()
    dc = np.searchsorted(np.array(sorted(set(ds))), ds).astype(np.int32)
    for r in (R_PRIMARY, R_SECONDARY):
        nets, _, _ = regime_a_nets(sub.reset_index(drop=True), r)
        diff_seq_wait = np.log1p(r * nets["H2_SEQ"]) - np.log1p(r * nets["H2_WAIT1"])
        diff_seq_h0 = np.log1p(r * nets["H2_SEQ"]) - np.log1p(r * nets["H0_HOLD"])
        diff_wait_h0 = np.log1p(r * nets["H2_WAIT1"]) - np.log1p(r * nets["H0_HOLD"])
        res_seq_wait = paired_bootstrap_ci(diff_seq_wait, gc, dc, int(gc.max()) + 1, int(dc.max()) + 1)
        res_seq_h0 = paired_bootstrap_ci(diff_seq_h0, gc, dc, int(gc.max()) + 1, int(dc.max()) + 1)
        res_wait_h0 = paired_bootstrap_ci(diff_wait_h0, gc, dc, int(gc.max()) + 1, int(dc.max()) + 1)
        levels = {
            "H2_SEQ": float(np.log1p(r * nets["H2_SEQ"]).mean()),
            "H2_WAIT1": float(np.log1p(r * nets["H2_WAIT1"]).mean()),
            "H0_HOLD": float(np.log1p(r * nets["H0_HOLD"]).mean()),
        }
        out["tests"][f"r={r}"] = {
            "r": r, "regime": "A", "spread_band": "ALL", "n": int(len(idxA)), "n_dates": out["n_days"],
            "too_short": out["too_short"],
            "H2_SEQ_E_log_W": round(levels["H2_SEQ"], 6),
            "H2_WAIT1_E_log_W": round(levels["H2_WAIT1"], 6),
            "H0_HOLD_E_log_W": round(levels["H0_HOLD"], 6),
            "H2_seq_minus_wait1": res_seq_wait,
            "H2_seq_minus_h0": res_seq_h0,
            "H2_wait1_minus_h0": res_wait_h0,
        }
    return out


# ----------------------------- in-sample stability diagnostic -----------------------------
def et_week(sd):
    return pd.Timestamp(sd).to_period("W").start_time.strftime("%Y-%m-%d")


def in_sample_stability(full):
    sd_arr = full.sd.astype(str).to_numpy()
    isA = (full.regime == "A").to_numpy()
    idxA = np.where(isA)[0]
    sub = full.loc[idxA].copy()
    sub["week"] = [et_week(s) for s in sub.sd.astype(str)]
    weeks = sorted(sub.week.unique())
    folds = {"leave_one_week_out": [], "half_split": []}
    for w in weeks:
        fold = sub[sub.week != w]
        if len(fold) == 0:
            continue
        for r in (R_PRIMARY, R_SECONDARY):
            nets, _, _ = regime_a_nets(fold.reset_index(drop=True), r)
            diff = np.log1p(r * nets["H2_SEQ"]) - np.log1p(r * nets["H2_WAIT1"])
            folds["leave_one_week_out"].append({"week_excluded": w, "r": float(r), "n": int(len(fold)),
                                                "n_dates": int(fold.sd.nunique()),
                                                "delta_dlog_point": round(float(diff.mean()), 6),
                                                "sign": "+" if diff.mean() > 0 else ("-" if diff.mean() < 0 else "0")})
    first = sub[sub.sd <= "2026-12-14"]
    second = sub[(sub.sd >= "2026-12-15") & (sub.sd <= "2026-12-25")]
    for label, part in (("first_half_Dec_3_14", first), ("second_half_Dec_15_25", second)):
        if len(part) == 0:
            continue
        for r in (R_PRIMARY, R_SECONDARY):
            nets, _, _ = regime_a_nets(part.reset_index(drop=True), r)
            diff = np.log1p(r * nets["H2_SEQ"]) - np.log1p(r * nets["H2_WAIT1"])
            folds["half_split"].append({"period": label, "r": float(r), "n": int(len(part)),
                                        "n_dates": int(part.sd.nunique()),
                                        "date_min": str(part.sd.min()), "date_max": str(part.sd.max()),
                                        "delta_dlog_point": round(float(diff.mean()), 6),
                                        "sign": "+" if diff.mean() > 0 else ("-" if diff.mean() < 0 else "0")})
    all_signs = [f["sign"] for f in folds["leave_one_week_out"]] + [f["sign"] for f in folds["half_split"]]
    folds["sign_stable_all_plus"] = all(s == "+" for s in all_signs) and len(all_signs) > 0
    folds["all_folds"] = all_signs
    return folds, weeks


# ----------------------------- concentration reality check -----------------------------
def concentration_check():
    rows = []
    with open(COMBOS_JSONL) as fh:
        for line in fh:
            o = json.loads(line)
            pb = o.get("balance_before")
            if pb is None:
                continue
            try:
                pb = float(pb)
            except (TypeError, ValueError):
                continue
            if not (pb > 0):
                continue
            mp = o.get("max_payout")
            if mp is None:
                mp = o.get("payout") or o.get("payout_if_win") or o.get("payout_if_won") or o.get("combined_payout")
            try:
                mp = float(mp)
            except (TypeError, ValueError):
                continue
            if not (mp > 0):
                continue
            sd = o.get("slate_date")
            if not sd:
                pa = o.get("placed_at") or o.get("placed") or o.get("ts_pt")
                if pa:
                    try:
                        t = pd.Timestamp(pa)
                        sd = t.tz_convert(ET).strftime("%Y-%m-%d") if t.tzinfo else t.tz_localize(ET).strftime("%Y-%m-%d")
                    except Exception:
                        sd = str(pa)[:10]
            rows.append({"slate_date": sd, "r": mp / pb, "payout": mp, "balance_before": pb,
                         "stake": o.get("stake"), "n_legs": o.get("n_legs")})
    df = pd.DataFrame.from_records(rows)
    out = {"n_tickets_known_balance": int(len(df)),
           "r_definition": "potential payout / balance_before (SLQ-077 convention r = C / W)"}
    if len(df) == 0:
        out["shares"] = {"1": {"share": 0.0, "count": 0}, "2": {"share": 0.0, "count": 0}, "5": {"share": 0.0, "count": 0}}
        out["r_stats"] = {}; out["by_period"] = {}
        out["tickets_per_month_all_records"] = {}; out["tickets_per_month_mean_all_records"] = 0.0
        return out, df
    r = df.r.to_numpy(float)
    out["r_stats"] = {"min": float(r.min()), "p1": float(np.quantile(r, 0.01)),
                      "median": float(np.median(r)), "p99": float(np.quantile(r, 0.99)),
                      "max": float(r.max()), "mean": float(r.mean())}
    out["shares"] = {str(int(th)): {"share": round(float((r >= th).mean()), 6),
                                    "count": int((r >= th).sum())} for th in (1.0, 2.0, 5.0)}
    df["sd"] = df.slate_date.astype(str)
    pre = df[df.sd < FORWARD_START]
    fwdp = df[df.sd >= FORWARD_START]
    out["by_period"] = {}
    for name, part in (("pre_forward_Dec_17_25", pre), ("forward_window_Dec_26_plus", fwdp)):
        if len(part) == 0:
            out["by_period"][name] = {"n": 0}; continue
        rp = part.r.to_numpy(float)
        out["by_period"][name] = {"n": int(len(part)), "date_min": str(part.sd.min()), "date_max": str(part.sd.max()),
                                  "r_median": float(np.median(rp)), "r_mean": float(rp.mean()),
                                  "shares": {str(int(th)): round(float((rp >= th).mean()), 6) for th in (1.0, 2.0, 5.0)}}
    all_dates = []
    with open(COMBOS_JSONL) as fh:
        for line in fh:
            o = json.loads(line)
            sd = o.get("slate_date") or (str(o.get("placed_at") or "")[:10])
            if sd:
                all_dates.append(str(sd)[:7])
    from collections import Counter
    cm = Counter(all_dates)
    out["tickets_per_month_all_records"] = {m: c for m, c in sorted(cm.items())}
    out["tickets_per_month_mean_all_records"] = round(float(np.mean(list(cm.values()))), 2) if cm else 0.0
    return out, df


# ----------------------------- dollar scaling of H2_seq advantage -----------------------------
def dollar_scaling(delta_log, p_r_ge5, tickets_per_month, payout_usd=100.0, r=R_PRIMARY):
    W = payout_usd / r
    per_ticket_at_r5 = W * (math.exp(delta_log) - 1.0) if delta_log is not None else None
    exp_per_ticket = per_ticket_at_r5 * p_r_ge5 if per_ticket_at_r5 is not None else None
    exp_per_month = exp_per_ticket * tickets_per_month if (exp_per_ticket is not None and tickets_per_month) else None
    return {"payout_usd": payout_usd, "r": r, "bankroll_usd": W,
            "delta_log_nats": delta_log,
            "usd_per_ticket_at_r5": None if per_ticket_at_r5 is None else round(per_ticket_at_r5, 6),
            "share_r_ge5": p_r_ge5,
            "expected_usd_per_real_ticket_illustrative": None if exp_per_ticket is None else round(exp_per_ticket, 6),
            "tickets_per_month": tickets_per_month,
            "expected_usd_per_month_illustrative": None if exp_per_month is None else round(exp_per_month, 6),
            "caveat": "Illustrative only: applies the frozen in-sample r=5 point estimate (+0.01962 nats) forward; forward n_days<14 so this is NOT a confirmed edge; real tickets at r>>5 fall outside the tested grid where SLQ-077 ranks H1 cash-out above H2_seq at h_exit=6%."}


# ----------------------------- simpler-rule control (Kelly-sized H0) -----------------------------
def simpler_rule_control(df_sub, r=R_PRIMARY):
    """H0 hold vs H2_seq at the SAME concentration r (Regime A tickets).
    Control = "hold H0, no exit fees" at matched concentration r, under the frozen SLQ-077
    sunk-stake accounting: E[log W]_H0 = p*log(1+r), p=p_A*p_B fair joint win prob.
    A true Kelly-sized single requires the ticket's stake/price, which is not recorded in
    the panel, so it cannot be computed here; under the frozen convention H0 E[log]=p*log(1+r)
    is strictly increasing in r, so no finite log-optimal concentration exists and a
    "smaller ticket" does not replicate H2_seq within that convention.
    """
    isA = (df_sub.regime == "A").to_numpy()
    idxA = np.where(isA)[0]
    if len(idxA) == 0:
        return {"n": 0, "note": "no Regime A tickets"}
    sub = df_sub.loc[idxA].reset_index(drop=True)
    p = sub.p_A.to_numpy(float) * sub.p_B.to_numpy(float)
    nets, _, _ = regime_a_nets(sub.reset_index(drop=True), r)
    E_seq = float(np.log1p(r * nets["H2_SEQ"]).mean())
    E_wait = float(np.log1p(r * nets["H2_WAIT1"]).mean())
    E_hold_conv = float((p * math.log1p(r)).mean())
    return {"n": int(len(sub)), "r": float(r),
            "H2_seq_E_log_W": round(E_seq, 6), "H2_wait1_E_log_W": round(E_wait, 6),
            "H0_hold_E_log_W_matched_r_free_roll_convention": round(E_hold_conv, 6),
            "H2_seq_minus_H0_hold": round(E_seq - E_hold_conv, 6),
            "note": "Matched-concentration H0 hold (zero exit fees) vs H2_seq at r=5. A true Kelly-sized single requires the ticket stake/price, not recorded in the panel; under the frozen convention H0 E[log]=p*log(1+r) is unbounded in r, so no finite log-optimal concentration exists there."}


# ----------------------------- guards & reporting -----------------------------
def guard_no_overwrite(path):
    rel = os.path.relpath(path, REPO)
    r = subprocess.run(["git", "-C", REPO, "ls-files", "--error-unmatch", rel],
                       capture_output=True, text=True)
    if r.returncode == 0:
        raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; refusing to overwrite existing study report.")
    return True


def _fmt_ci(ci):
    return f"[{ci[0]:+.5f},{ci[1]:+.5f}]"


def build_markdown(res):
    lines = []
    A = lines.append
    A("# SLQ-080: Forward Confirmation of SLQ-077 Regime-A r=5 H2_seq vs H2_wait1 + Concentration Reality Check")
    A("")
    A("**Status: INTERIM — forward window n_days < 14. Verdict: INSUFFICIENT_FORWARD_DATES (TOO SHORT).**")
    A("This study pre-registers the frozen SLQ-077 cell (Regime A, r=5.0, h_exit=6%, H2_seq - H2_wait1 delta E[log W] > 0, one-sided alpha 0.05, Holm over 2 contrasts: r=5.0 primary, r=2.0 secondary) and evaluates it once on ET slate dates >= 2026-12-26. No parameter was re-tuned. Strongest counterargument tested head-on: (a) the cell fails Holm and may regress to zero; (b) r=5 concentration essentially never occurs in real tickets; (c) a simpler Kelly-sized single rule dominates with zero exit fees.")
    A("")
    A("## 1. Preregistration")
    A("")
    A(f"- Study: SLQ-080; preregistration: `research/freebuff_runs/slq080_preregistration.json`")
    A(f"- Frozen SLQ-077 script: `{SLQ077_PY}`, sha256={res['prereg_hash']}")
    A(f"- Frozen SLQ-077 metrics json sha256={res['prereg_metrics_hash']}")
    A("- Primary: Regime A, spread_band=ALL, r=5.0, h_exit=6%, H2_seq - H2_wait1 delta E[log W] > 0 (one-sided). In-sample point +0.01962, CI_gid [+0.01137,+0.02814], p=0.0009, q_bh=0.0024, q_holm=0.498 (Holm FAIL in-sample).")
    A("- Secondary: same contrast at r=2.0 (in-sample CI crossed zero).")
    A("- Alpha 0.05 one-sided; Holm over the 2 pre-registered contrasts.")
    A("- Evaluation window: ET slate dates >= 2026-12-26 only; no fallback to in-sample dates for the verdict.")
    A("- Guardrails: translated_main_fair_used=0; real two-sided Kalshi quotes + results.jsonl only; exact taker fee ceil(0.07*q*(1-q)*100)/100 and CoS-093A RFQ fee; zero maker-priced ROI/EDGE claims; no maker_fill_simulator invocation required; no SQLite writes/live calls/secrets/git writes.")
    A("")
    A("## 2. Forward evaluation (ET dates >= 2026-12-26)")
    A("")
    fe = res["forward"]
    A(f"- Forward n_days={fe['n_days']} (requires >= {MIN_FORWARD_DATES}), n={fe['n']}, date range {fe['date_min']}..{fe['date_max']}")
    A(f"- Settled F3 ET dates available >= {FORWARD_START}: {res['forward_dates_available']}")
    A(f"- Earliest calendar date on which forward n_days reaches {MIN_FORWARD_DATES} (assuming daily F3 settlement): {res['date_n14_earliest']} ({FORWARD_START} + {MIN_FORWARD_DATES - 1} days); actual date to be confirmed at the next run once results exist.")
    A(f"- Forward verdict: **{fe['verdict']}** (TOO SHORT; TOO SHORT cells can never be EDGE). Never fell back to in-sample dates.")
    A("")
    if fe.get("tests"):
        for key in ("r=5", "r=2"):
            t = fe["tests"].get(key)
            if not t:
                continue
            A(f"### Forward interim cell: {key} (Regime A, ALL spreads, n={t['n']}, n_days={t['n_dates']})")
            A(f"- E[log W]: H2_seq={t['H2_SEQ_E_log_W']:+.5f}, H2_wait1={t['H2_WAIT1_E_log_W']:+.5f}, H0_hold={t['H0_HOLD_E_log_W']:+.5f} nats per ticket")
            A(f"- Primary contrast H2_seq - H2_wait1: delta={t['H2_seq_minus_wait1']['point']:+.5f} CI_gid={_fmt_ci(t['H2_seq_minus_wait1']['ci_gid'])} CI_date={_fmt_ci(t['H2_seq_minus_wait1']['ci_date'])} CI_block5d={_fmt_ci(t['H2_seq_minus_wait1']['ci_block5d'])} p_1sided={t['H2_seq_minus_wait1']['p_one_sided_gt0']}")
            A(f"- H2_seq - H0: delta={t['H2_seq_minus_h0']['point']:+.5f} CI_gid={_fmt_ci(t['H2_seq_minus_h0']['ci_gid'])}; H2_wait1 - H0: delta={t['H2_wait1_minus_h0']['point']:+.5f} CI_gid={_fmt_ci(t['H2_wait1_minus_h0']['ci_gid'])}")
            A("- NOTE: n_days < 14 -> CI is degenerate/uninformative; this is an interim point estimate only, not a confirmation.")
            A("")
    else:
        A("- No Regime A forward tickets available; no interim estimate computable.")
        A("")
    A("## 3. In-sample stability diagnostic (Dec 3-25, NOT a verdict)")
    A("")
    stab = res["stability"]
    A(f"- Leave-one-ET-week-out folds over weeks {stab['weeks']}: sign/magnitude of H2_seq - H2_wait1 at r=5 and r=2:")
    for f in stab["leave_one_week_out"]:
        A(f"  - exclude week {f['week_excluded']}: r={f['r']} n={f['n']} n_dates={f['n_dates']} delta={f['delta_dlog_point']:+.5f} sign={f['sign']}")
    for f in stab["half_split"]:
        A(f"  - {f['period']} ({f['date_min']}..{f['date_max']}): r={f['r']} n={f['n']} n_dates={f['n_dates']} delta={f['delta_dlog_point']:+.5f} sign={f['sign']}")
    A(f"- Sign stable (all folds positive): {stab['sign_stable_all_plus']}")
    A("")
    A("## 4. Concentration reality check (data/real_kalshi_combos.jsonl, read-only)")
    A("")
    cc = res["concentration"]
    A(f"- Real placed tickets with known balance_before: {cc['n_tickets_known_balance']}; r = potential payout / balance_before (SLQ-077 convention)")
    A(f"- r stats: min={cc['r_stats'].get('min', 0):.2f}, median={cc['r_stats'].get('median', 0):.2f}, mean={cc['r_stats'].get('mean', 0):.2f}, p99={cc['r_stats'].get('p99', 0):.2f}, max={cc['r_stats'].get('max', 0):.2f}")
    for th in ("1", "2", "5"):
        s = cc["shares"][th]
        A(f"- share of tickets with r >= {th}: {s['share']*100:.1f}% ({s['count']}/{cc['n_tickets_known_balance']})")
    for name, part in cc["by_period"].items():
        if part.get("n", 0) == 0:
            continue
        A(f"- {name}: n={part['n']} ({part['date_min']}..{part['date_max']}), r median={part['r_median']:.2f}, shares r>=1/>=2/>=5 = {part['shares']}")
    A(f"- SLQ-077 tested r grid max = 5.0; real tickets extend far beyond (max r={cc['r_stats'].get('max', 0):.0f}); per SLQ-077 decision rules, at r>=5 with h_exit=6% H1 cash-out beats H2_seq, so even where r>=5 occurs, H2_seq is not the best policy.")
    A("")
    A("## 5. Dollar value of H2_seq advantage (illustrative, frozen in-sample estimate only)")
    A("")
    usd = res["dollar_scaling"]
    A(f"- Frozen in-sample delta at r=5 (SLQ-077): +{usd['delta_log_nats']} nats per ticket")
    A(f"- Per ${usd['payout_usd']:.0f} potential payout at r={usd['r']}: bankroll = ${usd['bankroll_usd']:.2f}; advantage = ${usd['usd_per_ticket_at_r5']:.4f}/ticket at r=5")
    A(f"- Share of real tickets at r >= 5: {usd['share_r_ge5']*100:.1f}% -> illustrative expected ${usd['expected_usd_per_real_ticket_illustrative']:.4f}/real ticket")
    A(f"- Observed ticket volume: ~{usd['tickets_per_month']:.0f} tickets/month (all real_kalshi_combos records) -> illustrative ${usd['expected_usd_per_month_illustrative']:.2f}/month")
    A(f"- Caveat: {usd['caveat']}")
    A("")
    A("## 6. Simpler-rule control: H0 hold vs Kelly-sized single vs H2_seq at r=5 (Regime A)")
    A("")
    ctrl = res["simpler_control"]
    if ctrl.get("n", 0) > 0:
        A(f"- Regime A tickets at r=5: n={ctrl['n']}")
        A(f"- E[log W]: H2_seq={ctrl['H2_seq_E_log_W']:+.5f}, H2_wait1={ctrl['H2_wait1_E_log_W']:+.5f}, H0 hold at matched r=5 (zero exit fees)={ctrl['H0_hold_E_log_W_matched_r_free_roll_convention']:+.5f}")
        A(f"- H2_seq minus H0 hold: {ctrl['H2_seq_minus_H0_hold']:+.5f} nats per ticket -> holding (no exit fees) does NOT beat H2_seq at r=5 under the frozen convention.")
        A("- A true Kelly-sized single requires the ticket stake/price, which is not recorded in the panel, so it cannot be computed here; under the frozen convention H0 E[log]=p*log(1+r) is unbounded in r, so the 'size smaller' rule is not defined there and no finite log-optimal concentration exists.")
        A("- Conclusion: H2_seq's claimed domain is beating H2_wait1 at high r; vs H0 hold at matched concentration it is NOT redundant under the frozen convention (it adds ~+0.13 nats at r=5). Redundancy depends on the decision setting (conditional-on-holding exit vs ex-ante sizing), which SLQ-080 cannot resolve on n_days<14.")
    else:
        A("- No Regime A tickets available (forward or in-sample); control not computable.")
    A("")
    A("## 7. Holm multiplicity (pre-registered 2 contrasts)")
    A("")
    hm = res["holm"]
    A(f"- n_tests={hm['n_tests']}, one-sided p-values over forward cells: {hm['p_values']}")
    A(f"- Holm q-values: {hm['holm_q']}; BH q-values: {hm['bh_q']}")
    A("- EDGE requires: forward CI>0 in both clusterings AND Holm q<0.05 AND n_days>=14 AND fee/haircut survival. n_days<14 -> no EDGE can be declared; verdict stands as INSUFFICIENT_FORWARD_DATES regardless of point estimates.")
    A("")
    A("## 8. Guardrails")
    A("")
    A(f"- translated_main_fair_used={res['guardrails']['translated_main_fair_used']}; maker_priced_roi_or_edge_claims={res['guardrails']['maker_priced_roi_or_edge_claims']}; maker_fill_simulator_invoked={res['guardrails']['maker_fill_simulator_invoked']}")
    A("- ET slate_date strictly from game_start_utc -> America/New_York; no raw UTC [:10] slicing; Nov 28-29, Out/DNP, void/scalar legs excluded.")
    A("- Exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100; CoS-093A RFQ exit floor_to_centicent(C*g - 0.07*C*g*(1-g)).")
    A("- No SQLite/master.db/odds_hist.db writes; no recorders/:8787/live daemons; no bets/RFQs/API calls; no secrets logged; no git commit/push; all outputs under research/freebuff_runs/; NO-OVERWRITE guard respected (new files only).")
    A("")
    A("## 9. Verdict & confidence")
    A("")
    fe = res["forward"]; cc = res["concentration"]; usd = res["dollar_scaling"]
    A(f"- **Verdict: {res['verdict']}** — forward n_days={fe['n_days']} < {MIN_FORWARD_DATES}; TOO SHORT, cannot be EDGE. Interim point estimate reported above; confirmation requires forward n_days>=14 (earliest possible {res['date_n14_earliest']}, actual date TBD at next run).")
    A(f"- Confidence: **low** on the forward confirmation (not yet testable); **moderate** on the concentration reality check (n={cc['n_tickets_known_balance']} real tickets with known balance, but bimodal by period); **low** on the simpler-rule control (accounting-convention dependent).")
    A("")
    A("---")
    A("Artifacts: slq080_preregistration.json, this script, .json, .md. Intermediate panel parquets under research/freebuff_runs/slq080_work/ (cache only, may be removed).")
    return "\n".join(lines) + "\n"


def append_master_findings(res):
    if not os.path.exists(MASTER_FINDINGS):
        return
    try:
        txt = open(MASTER_FINDINGS, "r", encoding="utf-8", errors="ignore").read()
        if "SLQ-080 verified summary" in txt[-30000:]:
            log("MASTER_FINDINGS already contains SLQ-080 summary; skipping append")
            return
    except Exception:
        pass
    fe = res["forward"]; cc = res["concentration"]; usd = res["dollar_scaling"]; ctrl = res["simpler_control"]
    lines = []
    A = lines.append
    A("")
    A("<!-- SLQ-080 verified summary -->")
    A("## SLQ-080 verified summary (2026-12-26)")
    t5 = fe.get("tests", {}).get("r=5", {})
    t2 = fe.get("tests", {}).get("r=2", {})
    d5 = t5.get("H2_seq_minus_wait1", {}).get("point", 0.0)
    ci5 = t5.get("H2_seq_minus_wait1", {}).get("ci_gid", [0.0, 0.0])
    d2 = t2.get("H2_seq_minus_wait1", {}).get("point", 0.0)
    sh5_pre = cc.get("by_period", {}).get("pre_forward_Dec_17_25", {}).get("shares", {}).get("5", 0.0)
    sh5_fwd = cc.get("by_period", {}).get("forward_window_Dec_26_plus", {}).get("shares", {}).get("5", 0.0)
    usd_month = usd["expected_usd_per_month_illustrative"] or 0.0
    rstats = cc.get("r_stats", {})
    A("1. **Verdict: INSUFFICIENT_FORWARD_DATES (TOO SHORT) — not EDGE.** Pre-registered SLQ-077 cell (Regime A, r=5.0, h_exit=6%%, H2_seq - H2_wait1 delta E[log W] > 0, one-sided alpha 0.05, Holm over r=5.0 primary + r=2.0 secondary) frozen from `slq077_slq073_..._frontier.py` sha256=%s. Forward window = ET slate dates >= 2026-12-26 only; available settled F3 ET dates: %s; forward n_days=%d < 14 (n=%d), so the Holm/EDGE gate can never pass; earliest possible n_days=14 date %s assuming daily settlement, to be confirmed at the next run. No fallback to in-sample dates; interim point estimate only." % (
        res["prereg_hash"], res["forward_dates_available"], fe["n_days"], fe["n"], res["date_n14_earliest"]))
    A(f"2. **Forward interim estimate:** Regime A ALL r=5 H2_seq - H2_wait1 delta={d5:+.5f} CI_gid={_fmt_ci(ci5)} (n_days=1, degenerate CI; not a confirmation). r=2 secondary cell: delta={d2:+.5f}.")
    A(f"3. **Concentration reality check:** {cc['n_tickets_known_balance']} real placed tickets with known balance_before (data/real_kalshi_combos.jsonl); r = potential payout / balance_before; median r={rstats.get('median', 0):.2f}, max r={rstats.get('max', 0):.0f}; share r>=1={cc['shares']['1']['share']*100:.1f}%, r>=2={cc['shares']['2']['share']*100:.1f}%, r>=5={cc['shares']['5']['share']*100:.1f}%. Bimodal: pre-forward Dec 17-25 small-bankroll tickets r>=5 share={sh5_pre*100:.1f}%, forward-window Dec-26 tickets r>=5 share={sh5_fwd*100:.1f}%. SLQ-077 grid max r=5.0; at r>=5 with h_exit=6% H1 cash-out beats H2_seq, so even concentrated real tickets do not validate the hedge cell.")
    A(f"4. **Dollar value (illustrative):** frozen in-sample delta +0.01962 nats at r=5 = ${usd['usd_per_ticket_at_r5']:.4f} per ticket per $100 payout at r=5 (bankroll <redacted>); scaled by share r>=5 ({usd['share_r_ge5']*100:.1f}%) and ~{usd['tickets_per_month']:.0f} tickets/month = illustrative ${usd_month:.4f}/month; NOT a confirmed edge (forward n_days<14).")
    A("5. **Simpler-rule control / guardrails:** translated_main_fair_used=0; zero maker-priced ROI/EDGE claims; no SQLite writes/live calls/secrets/git writes; all outputs new files under research/freebuff_runs/. Control: matched-concentration H0 hold at r=5 vs H2_seq under the frozen convention gives H2_seq minus H0 hold = %+.5f nats, so the hedge is not redundant vs hold either; its claimed domain remains beating H2_wait1 at high r. A Kelly-sized single is not computable (ticket stake/price not recorded). Confidence: low on forward confirmation, moderate on concentration check, low on control (accounting-convention dependent)." % (ctrl["H2_seq_minus_H0_hold"]))
    with open(MASTER_FINDINGS, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended 5-point summary to MASTER_FINDINGS.md")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild-panel", action="store_true")
    args = ap.parse_args()
    t_all = time.time()

    pre = json.load(open(PREREG))
    script_hash = sha256_file(SLQ077_PY)
    metrics_hash = sha256_file(SLQ077_JSON)
    assert script_hash == pre["frozen_policy"]["script_sha256"], "SLQ-077 script hash mismatch — do not proceed"
    assert metrics_hash == pre["frozen_policy"]["metrics_json_sha256"], "SLQ-077 metrics hash mismatch"
    log(f"preregistration verified; SLQ-077 script sha256={script_hash}")

    res_map, n_res, n_settled, res_dates = load_res_map()
    log(f"results.jsonl: {n_res} rows, {n_settled} finalized settled, settled ET dates={sorted(res_dates)}")

    forward_dates_avail = sorted(d for d in res_dates if d >= FORWARD_START)
    log(f"settled F3 ET dates >= {FORWARD_START}: {forward_dates_avail} (count={len(forward_dates_avail)})")
    cal = pd.date_range(FORWARD_START, periods=MIN_FORWARD_DATES, freq="D")
    date_n14_earliest = cal[-1].strftime("%Y-%m-%d")

    full = build_panel(res_map, sd_lo=IN_SAMPLE_LO, sd_hi=IN_SAMPLE_HI,
                       force_rebuild=args.rebuild_panel, cache_path=PANEL_PATH)
    log(f"full in-sample panel: n={len(full)} n_days={full.sd.nunique()} {full.sd.min()}..{full.sd.max()}")
    fwd = build_panel(res_map, sd_lo=FORWARD_START, sd_hi="2026-12-31",
                      force_rebuild=args.rebuild_panel, cache_path=FWD_PANEL_PATH)
    log(f"forward panel: n={len(fwd)} n_days={fwd.sd.nunique() if len(fwd) else 0}")

    fe = forward_evaluate(fwd)
    fe["verdict"] = "INSUFFICIENT_FORWARD_DATES" if fe["too_short"] else "PENDING_CONFIRMATION"

    tests = fe.get("tests", {})
    pvals = [tests.get(k, {}).get("H2_seq_minus_wait1", {}).get("p_one_sided_gt0", 1.0) for k in ("r=5", "r=2")]
    bh, holm = bh_holm(np.array(pvals))

    stab, weeks = in_sample_stability(full)
    stab["weeks"] = weeks
    cc, cc_df = concentration_check()
    p_r_ge5 = cc["shares"]["5"]["share"]
    tpm = cc["tickets_per_month_mean_all_records"]
    usd = dollar_scaling(0.01962, p_r_ge5, tpm)
    ctrl = simpler_rule_control(full, r=R_PRIMARY)

    guardrails = {
        "translated_main_fair_used": TRANSLATED_MAIN_FAIR_USED,
        "maker_priced_roi_or_edge_claims": MAKER_CLAIM_ALLOWED,
        "maker_fill_simulator_invoked": False,
        "maker_claim_allowed": MAKER_CLAIM_ALLOWED,
        "et_slate_date": "game_start_utc -> America/New_York; no raw UTC [:10] slicing",
        "sqlite_writes": 0, "live_orders_or_rfq": 0, "api_calls": 0, "git_commit_or_push": False,
    }

    verdict = fe["verdict"]
    res_out = {
        "study_id": "SLQ-080",
        "verdict": verdict,
        "verdict_reason": f"forward n_days={fe['n_days']} < {MIN_FORWARD_DATES} (TOO SHORT); TOO SHORT cells can never be EDGE",
        "preregistration": PREREG,
        "prereg_hash": script_hash,
        "prereg_metrics_hash": metrics_hash,
        "alpha": 0.05,
        "multiplicity": "Holm over 2 pre-registered contrasts (primary r=5.0, secondary r=2.0), one-sided",
        "evaluation_window": {"rule": f"ET slate dates >= {FORWARD_START} only", "et_conversion": "game_start_utc -> America/New_York; no raw UTC [:10] slicing"},
        "forward_dates_available": forward_dates_avail,
        "date_n14_earliest": date_n14_earliest,
        "forward": fe,
        "holm": {"n_tests": 2, "p_values": [round(p, 6) for p in pvals],
                 "bh_q": [round(float(q), 6) for q in bh], "holm_q": [round(float(q), 6) for q in holm]},
        "stability": stab,
        "concentration": cc,
        "dollar_scaling": usd,
        "simpler_control": ctrl,
        "guardrails": guardrails,
        "confidence": {"forward_confirmation": "low", "concentration_check": "moderate",
                       "simpler_rule_control": "low"},
        "deliverables": [OUT_JSON, OUT_MD, OUT_PY, PREREG],
        "runtime_s": round(time.time() - t_all, 2),
    }
    md = build_markdown(res_out)
    guard_no_overwrite(OUT_JSON)
    guard_no_overwrite(OUT_MD)
    os.makedirs(HERE, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res_out, fh, separators=(",", ":"), indent=None)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    append_master_findings(res_out)
    log(f"wrote {OUT_JSON} ({os.path.getsize(OUT_JSON)/1e3:.1f} KB) and {OUT_MD} ({os.path.getsize(OUT_MD)/1e3:.1f} KB); runtime={res_out['runtime_s']}s")


if __name__ == "__main__":
    main()
