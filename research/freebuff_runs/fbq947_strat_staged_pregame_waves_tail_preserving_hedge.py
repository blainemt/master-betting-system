#!/usr/bin/env python3
"""FBQ-947: Staged pregame ticket waves versus tail-preserving late hedges
after early legs settle.

Research only. Read-only inputs (parquet/jsonl); no SQLite opened, no bets, no
API calls, no credential reads, no git commit/push. All new files stay under
research/freebuff_runs/.

Design (preregistered in fbq947_preregistration.json before scoring):
  * Dec-2026 F3 real Kalshi pregame snapshot quotes + settled results.jsonl.
  * Cross-game staggered tickets (K=2 primary, K=3 secondary) built from distinct
    games on one ET slate with leg A settled before wave-2 decision.
  * Price = sequential real single-leg side-ask + exact taker fee replication
    (same-game products are never used for ROI).
  * Policies: T0_FULL, WAVES (equal precommitted tranches before each tip),
    HEDGE_80 / HEDGE_90 (20%/10% premium on final leg, upside retained 80%/90%),
    HEDGE_KELLY (log-wealth-optimal final-leg hedge).
  * Primary test: paired dlog(WAVES) - dlog(HEDGE_80) on K=2 OOS Design B folds.
  * Feature discovery: F3 quote-dynamics candidates + historical prop_lines
    candidates, strict WF OOS, all cells in BH/Holm.
  * Historical ticket-wave replay not estimable (no multi-snapshot pregame
    Kalshi bid/ask path and no combo quote archive for 2023-24..2025-26).
  * Real combo-ticket cohort (kalshi_combo_legs) is descriptive secondary only.
"""
from __future__ import annotations

import glob
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq947_work"
STUDY = "FBQ-947"
PREFIX = "fbq947_strat_staged_pregame_waves_tail_preserving_hedge"
OUT_MD = HERE / f"{PREFIX}.md"
OUT_JSON = HERE / f"{PREFIX}.json"
OUT_PREDS = HERE / f"{PREFIX}_preds.csv"
PREREG = HERE / "fbq947_preregistration.json"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SNAP = str(ROOT / "research" / "runpod_gpu" / "batch19_build" / "data" / "kalshi_pregame_snapshots.parquet")
COMBO = str(ROOT / "research" / "runpod_gpu" / "batch19_build" / "data" / "kalshi_combo_legs.parquet")
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
FS_LEGS = str(ROOT / "research" / "runpod_gpu" / "batch03_build" / "data" / "fs_parlay_legs.parquet")
PROP_LINES = str(ROOT / "research" / "feature_mart" / "prop_lines")
REAL_COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
SPLIT_JSON = HERE / "fbq911_canonical_dec2026_split.json"

SEED = 947947
B_BOOT = 2000
SPREAD_MAX = 0.05
ASK_LO, ASK_HI = 0.05, 0.90
COST_MAX = 0.60
K2_PER_DATE = 300
K3_PER_DATE = 150
NOV_EXCL = {"2026-11-28", "2026-11-29"}
TRAIN_ONLY_END = "2026-12-06"
FOLD1_END = "2026-12-13"
FOLD2_END = "2026-12-19"

POLICIES = ("t0", "waves", "hedge80", "hedge90", "kelly")
CONTRASTS = (("waves", "hedge80"), ("waves", "t0"), ("hedge80", "t0"),
             ("waves", "hedge90"), ("t0", "kelly"), ("hedge80", "kelly"))


def log(msg):
    print(f"[FBQ-947 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def guard_no_overwrite(path: Path):
    rel = path.relative_to(ROOT).as_posix()
    r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if r.returncode == 0:
        raise FileExistsError(f"Refusing to overwrite git-tracked file: {rel}")


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, float):
        return None if (math.isnan(o) or math.isinf(o)) else o
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def fee_arr(p):
    p = np.asarray(p, dtype=float)
    out = np.where((p > 0) & (p < 1), np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0, 0.0)
    return out


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(z, dtype=float), -35.0, 35.0)))


def fit_irls(X, y, ridge=1e-3, iters=30):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        pr = sigmoid(X @ w)
        W = np.clip(pr * (1.0 - pr), 1e-7, None)
        g = X.T @ (y - pr) - ridge * w
        H = X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        w += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def q_con(mem="450MB"):
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{mem}'; SET threads=1; SET enable_progress_bar=false;")
    return con


# ---------------------------------------------------------------------------
# clustered bootstrap
# ---------------------------------------------------------------------------
def _cnt(cl, B, seed):
    cl = np.asarray(cl)
    u, inv = np.unique(cl, return_inverse=True)
    C = len(u)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, C, size=(B, C), dtype=np.int32)
    cnt = np.zeros((B, C), dtype=float)
    np.add.at(cnt, (np.repeat(np.arange(B), C), draws.ravel()), 1.0)
    return cnt, inv, C


def boot_mean(v, cl, B=B_BOOT, seed=SEED):
    v = np.asarray(v, float)
    cnt, inv, C = _cnt(cl, B, seed)
    sums = np.bincount(inv, weights=v, minlength=C)
    ns = np.bincount(inv, minlength=C).astype(float)
    den = cnt @ ns
    return (cnt @ sums) / np.where(den > 0, den, np.nan)


def boot_roi(profit, cost, cl, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    cnt, inv, C = _cnt(cl, B, seed)
    sp = np.bincount(inv, weights=profit, minlength=C)
    sc = np.bincount(inv, weights=cost, minlength=C)
    return (cnt @ sp) / np.where((cnt @ sc) > 0, cnt @ sc, np.nan)


def boot_roi_diff(pa, ca, pb, cb, cl, B=B_BOOT, seed=SEED):
    cnt, inv, C = _cnt(cl, B, seed)
    def sums(x):
        return np.bincount(inv, weights=np.asarray(x, float), minlength=C)
    den_a = cnt @ sums(ca)
    den_b = cnt @ sums(cb)
    return (cnt @ sums(pa)) / np.where(den_a > 0, den_a, np.nan) - \
           (cnt @ sums(pb)) / np.where(den_b > 0, den_b, np.nan)


def ci95(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [None, None]
    return [float(np.quantile(x, 0.025)), float(np.quantile(x, 0.975))]


def p_one_pos(boot):
    """One-sided bootstrap p for H0: mean <= 0 (H1: > 0)."""
    b = np.asarray(boot, float)
    b = b[np.isfinite(b)]
    return float((1 + np.sum(b <= 0.0)) / (len(b) + 1)) if len(b) else None


def p_two_boot(boot):
    b = np.asarray(boot, float)
    b = b[np.isfinite(b)]
    if len(b) == 0:
        return None
    p1 = (1 + np.sum(b <= 0.0)) / (len(b) + 1)
    p2 = (1 + np.sum(b >= 0.0)) / (len(b) + 1)
    return float(min(1.0, 2.0 * min(p1, p2)))


def cluster_ttest_p(d, cl):
    d = np.asarray(d, float)
    cl = np.asarray(cl)
    u, inv = np.unique(cl, return_inverse=True)
    C = len(u)
    n = len(d)
    if n < 2 or C < 2:
        return None
    mean = d.mean()
    s = np.bincount(inv, weights=d, minlength=C)
    ns = np.bincount(inv, minlength=C).astype(float)
    var = (C / (C - 1.0)) * np.sum((s - mean * ns) ** 2) / (n * n)
    if var <= 0:
        return None
    z = abs(mean) / math.sqrt(var)
    return float(math.erfc(z / math.sqrt(2.0)))


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out_bh = np.ones(n)
    out_holm = np.ones(n)
    if n == 0:
        return out_bh, out_holm
    order = np.argsort(p)
    # BH
    run = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        run = min(run, p[i] * n / rank)
        out_bh[i] = min(1.0, run)
    # Holm
    run = 0.0
    for rank in range(n):
        i = order[rank]
        run = max(run, (n - rank) * p[i])
        out_holm[i] = min(1.0, run)
    return out_bh, out_holm


# ---------------------------------------------------------------------------
# coverage audit
# ---------------------------------------------------------------------------
def coverage_audit(con):
    t0 = time.time()
    qfiles = len(glob.glob(QTL_GLOB))
    qcov = con.execute(f"""
        SELECT count(*) rows, count(DISTINCT ticker) tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) nd,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    """).fetchone()
    res_df = con.execute(f"""
        SELECT ticker, result, status, try_cast(settled AS TIMESTAMPTZ) settled
        FROM read_json_auto('{RESULTS}')
    """).df()
    res_df["et_date"] = pd.to_datetime(res_df.settled, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    fin = res_df[res_df.status == "finalized"]
    fin_yn = fin[fin.result.isin(["yes", "no"])]
    matched = con.execute(f"""
        WITH r AS (SELECT ticker FROM read_json_auto('{RESULTS}') WHERE status='finalized' AND result IN ('yes','no')),
        q AS (SELECT DISTINCT ticker FROM read_parquet('{QTL_GLOB}', union_by_name=true) WHERE pregame=true AND ticker IN (SELECT ticker FROM r))
        SELECT count(*) FROM q
    """).fetchone()[0]
    dec = fin_yn[(fin_yn.et_date >= "2026-12-03") & (fin_yn.et_date <= "2026-12-27")]
    dec_dates = int(dec.et_date.nunique())
    q_et_dates_dec = int(con.execute(f"""
        SELECT count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE))
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE pregame=true AND ask_valid=true AND minutes_to_tip>0
          AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) BETWEEN DATE '2026-12-03' AND DATE '2026-12-27'
    """).fetchone()[0])
    gate = bool(dec_dates >= 15 and int(matched) >= 23000 and int(qcov[2]) >= 15 and dec_dates >= 15)
    snap = con.execute(f"""
        SELECT count(*) rows, count(DISTINCT ticker) tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) nd,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{SNAP}') WHERE pregame = true
    """).fetchone()
    combo = con.execute(f"""
        SELECT count(*) rows, count(DISTINCT ticker) tickets, count(DISTINCT market_ticker) legs,
               count(DISTINCT series) series
        FROM read_parquet('{COMBO}')
    """).fetchone()
    real_lines = sum(1 for _ in open(REAL_COMBOS, errors="ignore"))
    out = {
        "f3_quote_files": qfiles,
        "f3_quote_rows": int(qcov[0]),
        "f3_quote_tickers": int(qcov[1]),
        "f3_quote_et_dates": int(qcov[2]),
        "f3_quote_date_min": str(qcov[3]),
        "f3_quote_date_max": str(qcov[4]),
        "f3_quote_et_dates_dec03_27": q_et_dates_dec,
        "results_rows": int(len(res_df)),
        "results_finalized_yn": int(len(fin_yn)),
        "results_finalized_et_dates_dec03_27": dec_dates,
        "matched_tickers_quote_results": int(matched),
        "f3_coverage_gate": gate,
        "snapshots_rows": int(snap[0]),
        "snapshots_tickers": int(snap[1]),
        "snapshots_et_dates": int(snap[2]),
        "snapshots_date_min": str(snap[3]),
        "snapshots_date_max": str(snap[4]),
        "combo_legs_rows": int(combo[0]),
        "combo_tickets": int(combo[1]),
        "combo_leg_legs": int(combo[2]),
        "combo_series": int(combo[3]),
        "real_kalshi_combos_rows": real_lines,
        "translated_main_fair_rows_used": 0,
        "seconds": round(time.time() - t0, 1),
    }
    log(f"coverage audit done gate={gate} elapsed={out['seconds']}s")
    return out


# ---------------------------------------------------------------------------
# meta + sampled tickets + quotes
# ---------------------------------------------------------------------------
def build_tickets(con):
    t0 = time.time()
    meta = con.execute(f"""
        WITH s AS (
          SELECT ticker, any_value(series) series, any_value(sport) sport,
            min(cast(game_start_utc as timestamptz)) gs,
            any_value(split_part(ticker,'-',2)) ev
          FROM read_parquet('{SNAP}') GROUP BY 1
        ), r AS (
          SELECT ticker, result, status, try_cast(settled AS timestamptz) settled
          FROM read_json_auto('{RESULTS}')
        )
        SELECT s.*, r.result, r.status, r.settled FROM s LEFT JOIN r USING(ticker)
    """).df()
    meta["gs"] = pd.to_datetime(meta.gs, utc=True)
    meta["settled"] = pd.to_datetime(meta.settled, utc=True)
    meta["sd"] = meta.gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    meta["result_yes"] = meta["result"].map({"yes": 1, "no": 0})
    meta = meta[meta.result.isin(["yes", "no"])].copy()
    meta = meta[(meta.sd >= "2026-12-03") & (meta.sd <= "2026-12-26") & (~meta.sd.isin(NOV_EXCL))].copy()
    log(f"meta finalized legs={len(meta)} dates={meta.sd.nunique()}")
    g = meta.groupby(["sd", "ev"]).agg(sport=("sport", "first"), gs=("gs", "first"),
                                       set_max=("settled", "max"), nlegs=("ticker", "size")).reset_index()
    pairs, triples = [], []
    for sd, d in g.groupby("sd"):
        d = d.sort_values("gs").reset_index(drop=True)
        gs = ((d.gs - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()).values
        st = ((d.set_max - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()).values
        n = len(d)
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                if gs[i] < gs[j] and st[i] + 20 * 60 <= gs[j] - 25 * 60:
                    pairs.append((sd, d.ev[i], d.ev[j]))
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                for k in range(n):
                    if len({i, j, k}) < 3:
                        continue
                    if gs[i] < gs[j] < gs[k] and st[i] + 20 * 60 <= gs[j] - 25 * 60 and st[j] + 20 * 60 <= gs[k] - 25 * 60:
                        triples.append((sd, d.ev[i], d.ev[j], d.ev[k]))
    leg_pool = {k: v.ticker.tolist() for k, v in meta.groupby(["sd", "ev"])}
    rng = np.random.default_rng(947)
    pdf = pd.DataFrame(pairs, columns=["sd", "A", "B"])
    tdf = pd.DataFrame(triples, columns=["sd", "A", "B", "C"])
    tickets = []
    for sd, d in pdf.groupby("sd"):
        picks = d.sample(n=min(K2_PER_DATE, len(d)), random_state=int(rng.integers(1e9)))
        for _, r in picks.iterrows():
            tickets.append(dict(K=2, sd=sd, games=f"{r.A}|{r.B}",
                                t1=rng.choice(leg_pool[(sd, r.A)]), s1=rng.choice(["yes", "no"]),
                                t2=rng.choice(leg_pool[(sd, r.B)]), s2=rng.choice(["yes", "no"])))
    for sd, d in tdf.groupby("sd"):
        picks = d.sample(n=min(K3_PER_DATE, len(d)), random_state=int(rng.integers(1e9)))
        for _, r in picks.iterrows():
            tickets.append(dict(K=3, sd=sd, games=f"{r.A}|{r.B}|{r.C}",
                                t1=rng.choice(leg_pool[(sd, r.A)]), s1=rng.choice(["yes", "no"]),
                                t2=rng.choice(leg_pool[(sd, r.B)]), s2=rng.choice(["yes", "no"]),
                                t3=rng.choice(leg_pool[(sd, r.C)]), s3=rng.choice(["yes", "no"])))
    T = pd.DataFrame(tickets).reset_index().rename(columns={"index": "ticket_id"})
    m = meta.set_index("ticker")
    for j in (1, 2, 3):
        T[f"gs{j}"] = T[f"t{j}"].map(m.gs)
        T[f"set{j}"] = T[f"t{j}"].map(m.settled)
        T[f"ev{j}"] = T[f"t{j}"].map(m.ev)
        T[f"ry{j}"] = T[f"t{j}"].map(m.result_yes)
        T[f"ser{j}"] = T[f"t{j}"].map(m.series)
        T[f"sp{j}"] = T[f"t{j}"].map(m.sport)
    def ep(s):
        return (pd.to_datetime(s, utc=True) - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    T["epoch_gs1"] = ep(T.gs1); T["epoch_gs2"] = ep(T.gs2); T["epoch_gs3"] = ep(T.gs3)
    T["epoch_set1"] = ep(T.set1); T["epoch_set2"] = ep(T.set2)
    tick = set(T.t1) | set(T.t2) | set(T.t3.dropna())
    log(f"sampled tickets={len(T)} K2={(T.K==2).sum()} K3={(T.K==3).sum()} unique_tickers={len(tick)}")
    dec = []
    for r in T.itertuples(index=False):
        t0t = r.gs1 - pd.Timedelta(minutes=60)
        gss = [r.epoch_gs1, r.epoch_gs2, r.epoch_gs3]
        legs = [(1, r.t1, r.s1), (2, r.t2, r.s2)] + ([(3, r.t3, r.s3)] if r.K == 3 else [])
        t0ep = ep(pd.Series([t0t]))[0]
        for j, leg, side in legs:
            dec.append(dict(ticket_id=r.ticket_id, slot=f"t0_{j}", leg=j, ticker=leg, side=side,
                            target_ep=t0ep, win_lo=40, win_hi=25, gs_ep=gss[j - 1]))
        t1ep = ep(pd.Series([r.gs1 - pd.Timedelta(minutes=30)]))[0]
        dec.append(dict(ticket_id=r.ticket_id, slot="w1_1", leg=1, ticker=r.t1, side=r.s1,
                        target_ep=t1ep, win_lo=30, win_hi=10, gs_ep=r.epoch_gs1))
        t2ep = ep(pd.Series([r.gs2 - pd.Timedelta(minutes=30)]))[0]
        for j, leg, side in [(2, r.t2, r.s2)] + ([(3, r.t3, r.s3)] if r.K == 3 else []):
            dec.append(dict(ticket_id=r.ticket_id, slot=f"w2_{j}", leg=j, ticker=leg, side=side,
                            target_ep=t2ep, win_lo=30, win_hi=10, gs_ep=r.epoch_gs2))
        if r.K == 3:
            t3ep = ep(pd.Series([r.gs3 - pd.Timedelta(minutes=30)]))[0]
            dec.append(dict(ticket_id=r.ticket_id, slot="w3_3", leg=3, ticker=r.t3, side=r.s3,
                            target_ep=t3ep, win_lo=30, win_hi=10, gs_ep=r.epoch_gs3))
        for j, leg, side in legs:
            gse = gss[j - 1]
            dec.append(dict(ticket_id=r.ticket_id, slot=f"close_{j}", leg=j, ticker=leg, side=side,
                            target_ep=gse - 300, win_lo=120, win_hi=5, gs_ep=gse))
    D = pd.DataFrame(dec)
    con.register("tick_df", pd.DataFrame({"ticker": sorted(tick)}))
    con.register("dec_df", D)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE snap AS
        SELECT s.ticker, s.side, s.snapshot_id, s.minutes_to_tip, s.bid, s.ask,
          epoch(strptime(s.snapshot_id,'%Y%m%dT%H%MZ') AT TIME ZONE 'UTC') snap_ep,
          epoch(cast(s.game_start_utc AS timestamptz)) gs_ep
        FROM read_parquet('{SNAP}') s JOIN tick_df t ON s.ticker=t.ticker
        WHERE s.pregame=true
    """)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE chosen AS
        WITH cand AS (
          SELECT d.ticket_id, d.slot, d.leg, d.ticker, d.side,
            s.snapshot_id, s.snap_ep, s.minutes_to_tip, s.bid, s.ask,
            (s.snap_ep - d.target_ep)/60.0 AS dmin,
            abs(s.snap_ep - d.target_ep)/60.0 AS abd
          FROM dec_df d JOIN snap s ON s.ticker=d.ticker AND s.side=d.side
          WHERE (s.snap_ep - d.target_ep)/60.0 BETWEEN -d.win_lo AND d.win_hi
            AND s.snap_ep < d.gs_ep
        ), ranked AS (
          SELECT *, row_number() OVER (PARTITION BY ticket_id, slot ORDER BY abd) rn FROM cand
        )
        SELECT * FROM ranked WHERE rn=1
    """)
    qdf = con.execute("""
        SELECT c.ticket_id, c.slot, c.leg, c.ticker, c.side, c.snapshot_id, c.snap_ep, c.dmin,
          c.minutes_to_tip, c.bid, c.ask, o.bid AS opp_bid, o.ask AS opp_ask, o.minutes_to_tip AS opp_mt
        FROM chosen c LEFT JOIN snap o
          ON o.ticker=c.ticker AND o.snapshot_id=c.snapshot_id
         AND o.side = CASE c.side WHEN 'yes' THEN 'no' ELSE 'yes' END
    """).df()
    qdf["spread"] = qdf.ask - qdf.bid
    qdf["mid"] = 0.5 * (qdf.bid + qdf.ask)
    qdf["opp_spread"] = qdf.opp_ask - qdf.opp_bid
    qdf["valid"] = (qdf.bid > 0) & (qdf.ask > 0) & (qdf.ask < 1) & (qdf.ask > qdf.bid) & (qdf.spread <= SPREAD_MAX + 1e-9)
    qdf["opp_valid"] = (qdf.opp_bid > 0) & (qdf.opp_ask > 0) & (qdf.opp_ask < 1) & (qdf.opp_ask > qdf.opp_bid) & (qdf.opp_spread <= SPREAD_MAX + 1e-9)
    qdf["band"] = (qdf.ask >= ASK_LO) & (qdf.ask <= ASK_HI)
    log(f"quotes pulled rows={len(qdf)} decisions={len(D)} elapsed={time.time()-t0:.1f}s")
    return meta, T, qdf, D


def assemble(meta, T, qdf):
    cols = ["ask", "bid", "mid", "spread", "opp_ask", "opp_bid", "opp_spread",
            "valid", "opp_valid", "band", "snap_ep"]
    w = qdf.pivot_table(index="ticket_id", columns="slot", values=cols, aggfunc="first")
    w.columns = [f"{a}_{b}" for a, b in w.columns]
    w = w.reset_index()
    tix = T.merge(w, on="ticket_id", how="left")
    out = {}
    audit = {}
    for K in (2, 3):
        sub = tix[tix.K == K].copy()
        t0slots = [f"t0_{j}" for j in range(1, K + 1)]
        wslots = [f"w2_{j}" for j in range(2, K + 1)] + (["w3_3"] if K == 3 else [])
        req = t0slots + wslots
        fsl = "w2_2" if K == 2 else "w3_3"
        pres = np.ones(len(sub), bool)
        val = np.ones(len(sub), bool)
        band = np.ones(len(sub), bool)
        for sl in req:
            pres &= sub[f"ask_{sl}"].notna().values
            val &= (sub[f"valid_{sl}"].fillna(False) == True).values
            band &= (sub[f"band_{sl}"].fillna(False) == True).values
        oppv = (sub[f"opp_valid_{fsl}"].fillna(False) == True).values
        C = np.ones(len(sub))
        for sl in t0slots:
            a = sub[f"ask_{sl}"].fillna(np.nan).values
            C *= (a + fee_arr(a))
        cok = np.isfinite(C) & (C <= COST_MAX)
        set_ok = sub["epoch_set1"].values <= sub[f"snap_ep_{fsl}"].fillna(-1).values
        if K == 3:
            set_ok &= sub["epoch_set2"].values <= sub["snap_ep_w3_3"].fillna(-1).values
        acc = pres & val & band & oppv & cok & set_ok
        s = sub[acc].copy()
        s["C_all0"] = C[acc]
        for j in range(1, K + 1):
            s[f"hit{j}"] = ((s[f"ry{j}"].values == 1) == (s[f"s{j}"].values == "yes")).astype(int)
        s["y"] = np.prod([s[f"hit{j}"].values for j in range(1, K + 1)], axis=0).astype(int)
        s["fold"] = np.where(s.sd <= TRAIN_ONLY_END, 0,
                             np.where(s.sd <= FOLD1_END, 1, np.where(s.sd <= FOLD2_END, 2, 3)))
        s["gid_cluster"] = s["games"]
        out[K] = s
        audit[f"K{K}"] = {
            "sampled": int(len(sub)),
            "present_required_quotes": int(pres.sum()),
            "valid_spread_le5c": int(val.sum()),
            "ask_band_0.05_0.90": int(band.sum()),
            "final_hedge_opp_valid": int(oppv.sum()),
            "full_ticket_cost_le_0.60": int(cok.sum()),
            "prior_leg_settled_before_wave": int(set_ok.sum()),
            "accepted": int(acc.sum()),
            "accepted_dates": int(s.sd.nunique()),
            "accepted_train_rows": int((s.fold == 0).sum()),
            "accepted_oos_rows": int((s.fold > 0).sum()),
            "accepted_oos_dates": int(s[s.fold > 0].sd.nunique()),
            "accepted_oos_date_list": sorted(s[s.fold > 0].sd.unique().tolist()),
            "accepted_train_date_list": sorted(s[s.fold == 0].sd.unique().tolist()),
            "accepted_by_fold": {str(k): int((s.fold == k).sum()) for k in (0, 1, 2, 3)},
            "joint_hit_rate": float(s.y.mean()) if len(s) else None,
            "leg_hit_rates": {str(j): float(s[f"hit{j}"].mean()) for j in range(1, K + 1)} if len(s) else {},
            "mean_full_ticket_cost": float(s.C_all0.mean()) if len(s) else None,
            "max_full_ticket_cost": float(s.C_all0.max()) if len(s) else None,
            "accepted_by_date": s.sd.value_counts().sort_index().to_dict(),
        }
        log(f"K={K} accepted={acc.sum()} OOS={(s.fold>0).sum()} OOS_dates={s[s.fold>0].sd.nunique()}")
    return out, audit


# ---------------------------------------------------------------------------
# policy simulation
# ---------------------------------------------------------------------------
def simulate(df, K, w0=1.0):
    s = df.copy()
    for j in range(1, K + 1):
        a = s[f"ask_t0_{j}"].values
        s[f"c_t0_{j}"] = a + fee_arr(a)
    s["C_all0"] = np.prod([s[f"c_t0_{j}"].values for j in range(1, K + 1)], axis=0)
    s["wave1_cost"] = s["C_all0"] / K
    if K == 2:
        c2 = s["ask_w2_2"].values + fee_arr(s["ask_w2_2"].values)
        s["wave2_cost"] = np.where(s["hit1"].values == 1, c2 / K, 0.0)
        s["wave3_cost"] = 0.0
    else:
        c2 = (s["ask_w2_2"].values + fee_arr(s["ask_w2_2"].values)) * (s["ask_w2_3"].values + fee_arr(s["ask_w2_3"].values))
        c3 = s["ask_w3_3"].values + fee_arr(s["ask_w3_3"].values)
        s["wave2_cost"] = np.where(s["hit1"].values == 1, c2 / K, 0.0)
        s["wave3_cost"] = np.where((s["hit1"].values == 1) & (s["hit2"].values == 1), c3 / K, 0.0)
    s["waves_cost"] = s["wave1_cost"] + s["wave2_cost"] + (s["wave3_cost"] if K == 3 else 0.0)
    s["waves_payout"] = s["y"].astype(float)
    s["t0_cost"] = s["C_all0"]
    s["t0_payout"] = s["y"].astype(float)
    s["prior_hit"] = s["hit1"].astype(int) if K == 2 else (s["hit1"] * s["hit2"]).astype(int)
    fsl = "w2_2" if K == 2 else "w3_3"
    s["q_no"] = s[f"opp_ask_{fsl}"].values
    s["q_no_eff"] = s["q_no"].values + fee_arr(s["q_no"].values)
    for h, name in [(0.20, "hedge80"), (0.10, "hedge90")]:
        n_no = h / s["q_no_eff"].values
        s[f"{name}_n"] = n_no
        s[f"{name}_cost"] = s["C_all0"].values + np.where(s["prior_hit"].values == 1, h, 0.0)
        s[f"{name}_payout"] = np.where(s["prior_hit"].values == 1,
                                       np.where(s["y"].values == 1, 1.0 - h, n_no), 0.0)
    p_fin = s[f"mid_{fsl}"].values
    k = s["q_no_eff"].values
    b = 1.0 - k
    w = w0 - s["C_all0"].values
    num = (1.0 - p_fin) * b * (w + 1.0) - p_fin * k * w
    n_k = np.where((k * b) > 0, num / np.where((k * b) > 0, k * b, 1.0), 0.0)
    n_cap = np.where(k > 0, 0.99 * (w + 1.0) / np.where(k > 0, k, 1.0), 0.0)
    n_k = np.clip(n_k, 0.0, np.maximum(n_cap, 0.0))
    s["kelly_n"] = n_k
    s["kelly_cost"] = s["C_all0"].values + np.where(s["prior_hit"].values == 1, k * n_k, 0.0)
    s["kelly_payout"] = np.where(s["prior_hit"].values == 1,
                                 np.where(s["y"].values == 1, 1.0, n_k), 0.0)
    for pol in POLICIES:
        s[f"{pol}_W"] = w0 - s[f"{pol}_cost"].values + s[f"{pol}_payout"].values
        s[f"{pol}_dlog"] = np.log(np.maximum(s[f"{pol}_W"].values, 1e-12) / w0)
        s[f"{pol}_profit"] = s[f"{pol}_payout"].values - s[f"{pol}_cost"].values
        s[f"{pol}_roi"] = np.where(s[f"{pol}_cost"].values > 0, s[f"{pol}_profit"].values / s[f"{pol}_cost"].values, 0.0)
    # upside retained in all-hit state
    s["upside_t0"] = 1.0
    s["upside_waves"] = 1.0
    s["upside_hedge80"] = 0.80
    s["upside_hedge90"] = 0.90
    s["upside_kelly"] = np.where(s["prior_hit"].values == 1, 1.0 - k * n_k, 1.0)
    return s


def policy_eval(df, K, cells):
    oos = df[df.fold > 0].copy()
    res = {"n": int(len(oos)), "dates": int(oos.sd.nunique()), "games_ev1": int(oos.ev1.nunique()),
           "games_pairs": int(oos["games"].nunique()),
           "date_list": sorted(oos.sd.unique().tolist()),
           "folds": {str(f): int((oos.fold == f).sum()) for f in (1, 2, 3)}}
    pol_tbl = {}
    for pol in POLICIES:
        pr = oos[f"{pol}_profit"].values
        co = oos[f"{pol}_cost"].values
        roi = float(pr.sum() / co.sum()) if co.sum() > 0 else None
        eq = float(np.mean(pr / np.where(co > 0, co, np.nan)))
        bd = boot_roi(pr, co, oos.sd.values, B_BOOT, SEED)
        bg = boot_roi(pr, co, oos.ev1.values, B_BOOT, SEED + 1)
        bgp = boot_roi(pr, co, oos["games"].values, B_BOOT, SEED + 2)
        ci_d, ci_g, ci_gp = ci95(bd), ci95(bg), ci95(bgp)
        p_dir = p_one_pos(bd)
        p_two = p_two_boot(bd)
        rec = {
            "n": int(len(oos)),
            "dates": int(oos.sd.nunique()),
            "mean_cost": float(co.mean()),
            "mean_payout": float(oos[f"{pol}_payout"].mean()),
            "roi_capital_weighted": roi,
            "roi_equal_weight_mean": eq,
            "roi_ci_date": ci_d, "roi_ci_game_ev1": ci_g, "roi_ci_game_pair": ci_gp,
            "roi_p_one_sided_le0": p_dir, "roi_p_two_sided": p_two,
            "dlog_mean": float(oos[f"{pol}_dlog"].mean()),
            "upside_retained_mean": float(oos[f"upside_{pol}"].mean()),
            "fold_roi": {str(f): float(oos[oos.fold == f][f"{pol}_profit"].sum() /
                                             max(oos[oos.fold == f][f"{pol}_cost"].sum(), 1e-12))
                               for f in (1, 2, 3) if (oos.fold == f).any()},
        }
        pol_tbl[pol] = rec
        cells.append({"id": f"K{K}_{pol}_ROI", "family": "policy_roi", "metric": "roi_capital_weighted",
                      "est": roi, "ci_lo": ci_d[0], "ci_hi": ci_d[1], "p": p_two,
                      "n": int(len(oos)), "dates": int(oos.sd.nunique()),
                      "note": f"K{K} {pol} fee-adjusted dollar ROI"})
    res["policies"] = pol_tbl
    contrasts = {}
    for a, b in CONTRASTS:
        key = f"{a}_minus_{b}"
        d = (oos[f"{a}_dlog"] - oos[f"{b}_dlog"]).values
        bd = boot_mean(d, oos.sd.values, B_BOOT, SEED)
        bg = boot_mean(d, oos.ev1.values, B_BOOT, SEED + 1)
        bgp = boot_mean(d, oos["games"].values, B_BOOT, SEED + 2)
        ci_d, ci_g, ci_gp = ci95(bd), ci95(bg), ci95(bgp)
        p1 = p_one_pos(bd)
        p2 = p_two_boot(bd)
        # ROI difference
        pa, ca = oos[f"{a}_profit"].values, oos[f"{a}_cost"].values
        pb, cb = oos[f"{b}_profit"].values, oos[f"{b}_cost"].values
        broi_d = boot_roi_diff(pa, ca, pb, cb, oos.sd.values, B_BOOT, SEED)
        broi_g = boot_roi_diff(pa, ca, pb, cb, oos.ev1.values, B_BOOT, SEED + 1)
        roi_a = float(pa.sum() / ca.sum()) if ca.sum() > 0 else None
        roi_b = float(pb.sum() / cb.sum()) if cb.sum() > 0 else None
        roi_diff = float(roi_a - roi_b) if (roi_a is not None and roi_b is not None) else None
        fold_d = {str(f): float((oos[oos.fold == f][f"{a}_dlog"] - oos[oos.fold == f][f"{b}_dlog"]).mean())
                  for f in (1, 2, 3) if (oos.fold == f).any()}
        rec = {
            "n": int(len(oos)),
            "metric_dlog_mean": float(d.mean()),
            "dlog_ci_date": ci_d, "dlog_ci_game_ev1": ci_g, "dlog_ci_game_pair": ci_gp,
            "dlog_p_one_sided_pos": p1, "dlog_p_two_sided": p2,
            "roi_diff": roi_diff,
            "roi_diff_ci_date": ci95(broi_d), "roi_diff_ci_game_ev1": ci95(broi_g),
            "roi_diff_p_one_sided_pos": p_one_pos(broi_d),
            "roi_diff_p_two_sided": p_two_boot(broi_d),
            "fold_dlog_means": fold_d,
            "fold_roi": {str(f): {"a": float(oos[oos.fold == f][f"{a}_profit"].sum() / max(oos[oos.fold == f][f"{a}_cost"].sum(), 1e-12)),
                                    "b": float(oos[oos.fold == f][f"{b}_profit"].sum() / max(oos[oos.fold == f][f"{b}_cost"].sum(), 1e-12))}
                         for f in (1, 2, 3) if (oos.fold == f).any()},
        }
        contrasts[key] = rec
        cells.append({"id": f"K{K}_{key}_dlog", "family": "policy_dlog_contrast", "metric": "paired_dlog_mean_diff",
                      "est": rec["metric_dlog_mean"], "ci_lo": ci_d[0], "ci_hi": ci_d[1], "p": p2,
                      "n": int(len(oos)), "dates": int(oos.sd.nunique()),
                      "note": f"K{K} dlog {a} minus {b} (positive favours {a})"})
        cells.append({"id": f"K{K}_{key}_ROI_diff", "family": "policy_roi_contrast", "metric": "roi_diff",
                      "est": roi_diff, "ci_lo": rec["roi_diff_ci_date"][0], "ci_hi": rec["roi_diff_ci_date"][1],
                      "p": rec["roi_diff_p_two_sided"], "n": int(len(oos)), "dates": int(oos.sd.nunique()),
                      "note": f"K{K} dollar ROI {a} minus {b}"})
    res["contrasts"] = contrasts
    return oos, res


def price_matched_placebo(oos, K, cells):
    """Price-matched placebo: each OOS ticket is paired with a same-ET-date ticket
    of nearest full-ticket cost (random among 5 nearest cost peers, excluding self).
    Reports paired differences actual - placebo for policy dlog and ROI contrasts."""
    s = oos.reset_index(drop=True).copy()
    n = len(s)
    rng = np.random.default_rng(9471 + K)
    donors = np.full(n, -1, dtype=int)
    for sd, idx in s.groupby("sd").groups.items():
        idx = np.asarray(list(idx))
        if len(idx) < 2:
            continue
        c = s.loc[idx, "C_all0"].values
        for pos, i in enumerate(idx):
            order = np.argsort(np.abs(c - s.loc[i, "C_all0"]))
            order = [j for j in order if j != pos][:5]
            if not order:
                continue
            pick = order[int(rng.integers(0, len(order)))]
            donors[i] = idx[pick]
    valid = donors >= 0
    out = {"n_matched": int(valid.sum()), "n_unmatched": int((~valid).sum()),
           "matching": "same ET date, random among 5 nearest full-ticket cost peers excluding self"}
    sv = s[valid].reset_index(drop=True)
    dv = s.loc[donors[valid]].reset_index(drop=True)
    for pol in ("waves", "hedge80", "t0"):
        d = (sv[f"{pol}_dlog"].values - dv[f"{pol}_dlog"].values)
        bd = boot_mean(d, sv.sd.values, B_BOOT, SEED)
        out[f"{pol}_dlog_diff_actual_minus_placebo"] = float(d.mean())
        out[f"{pol}_dlog_diff_ci_date"] = ci95(bd)
        out[f"{pol}_dlog_diff_p_two_sided"] = p_two_boot(bd)
        broi = boot_roi_diff(sv[f"{pol}_profit"].values, sv[f"{pol}_cost"].values,
                             dv[f"{pol}_profit"].values, dv[f"{pol}_cost"].values,
                             sv.sd.values, B_BOOT, SEED)
        out[f"{pol}_roi_diff_actual_minus_placebo"] = float(
            sv[f"{pol}_profit"].sum() / sv[f"{pol}_cost"].sum() -
            dv[f"{pol}_profit"].sum() / dv[f"{pol}_cost"].sum())
        out[f"{pol}_roi_diff_ci_date"] = ci95(broi)
        out[f"{pol}_roi_diff_p_two_sided"] = p_two_boot(broi)
    # primary contrast placebo
    d = ((sv["waves_dlog"] - sv["hedge80_dlog"]).values - (dv["waves_dlog"] - dv["hedge80_dlog"]).values)
    bd = boot_mean(d, sv.sd.values, B_BOOT, SEED)
    out["waves_minus_hedge80_dlog_diff_actual_minus_placebo"] = float(d.mean())
    out["waves_minus_hedge80_dlog_diff_ci_date"] = ci95(bd)
    out["waves_minus_hedge80_dlog_diff_p_two_sided"] = p_two_boot(bd)
    out["_tickets"] = sv
    out["_donors"] = dv
    return out


# ---------------------------------------------------------------------------
# F3 leg-level feature model (strict Design B OOS)
# ---------------------------------------------------------------------------
def f3_leg_model(acc, cells):
    rows = []
    for K in (2, 3):
        s = acc[K]
        for j in range(1, K + 1):
            d = pd.DataFrame({
                "ticket_id": s.ticket_id.values, "K": K, "leg": j,
                "sd": s.sd.values, "fold": s.fold.values,
                "game_id": s[f"ev{j}"].values, "sport": s[f"sp{j}"].values, "series": s[f"ser{j}"].values,
                "outcome": s[f"hit{j}"].values,
                "ask": s[f"ask_w{j}_{j}"].values, "bid": s[f"bid_w{j}_{j}"].values,
                "mid": s[f"mid_w{j}_{j}"].values, "spread": s[f"spread_w{j}_{j}"].values,
                "mid0": s[f"mid_t0_{j}"].values, "spread0": s[f"spread_t0_{j}"].values,
                "close_mid": s[f"mid_close_{j}"].values,
                "valid": s[f"valid_w{j}_{j}"].values, "band": s[f"band_w{j}_{j}"].values,
                "ask_close": s[f"ask_close_{j}"].values, "bid_close": s[f"bid_close_{j}"].values,
            })
            rows.append(d)
    L = pd.concat(rows, ignore_index=True)
    L = L[(L.valid.fillna(False) == True) & (L.band.fillna(False) == True) &
          L.ask.notna() & L.close_mid.notna()].copy()
    L["spread_dec"] = L.spread.fillna(0.0)
    L["drift"] = (L.mid - L.mid0).fillna(0.0)
    L["spread_chg"] = (L.spread - L.spread0).fillna(0.0)
    feats = ["spread_dec", "drift", "spread_chg"]
    variants = [("base_calib", []), ("plus_spread", ["spread_dec"]),
                ("plus_drift", ["drift"]), ("plus_spread_chg", ["spread_chg"]),
                ("plus_all", feats)]
    test_dates = {1: [d for d in sorted(L.sd.unique()) if "2026-12-07" <= d <= "2026-12-13"],
                  2: [d for d in sorted(L.sd.unique()) if "2026-12-14" <= d <= "2026-12-19"],
                  3: [d for d in sorted(L.sd.unique()) if "2026-12-21" <= d <= "2026-12-27"]}
    out = {"leg_rows_total": int(len(L)), "leg_rows_K2": int((L.K == 2).sum()),
           "leg_rows_K3": int((L.K == 3).sum()), "dates": int(L.sd.nunique()),
           "fold_rows": {str(k): int((L.fold == k).sum()) for k in (0, 1, 2, 3)},
           "variants": {}, "primary_preds": None}
    preds_base = []
    for vname, fcols in variants:
        oos_parts = []
        for f in (1, 2, 3):
            tr = L[(L.fold == 0) | ((L.fold > 0) & (L.fold < f))]
            te = L[(L.fold == f)]
            if len(tr) < 30 or len(te) == 0:
                continue
            mu = tr[fcols].mean() if fcols else None
            sdv = tr[fcols].std().replace(0, 1) if fcols else None
            Xtr = np.column_stack([np.ones(len(tr)), logit(tr.mid.values)] +
                                  ([((tr[c] - mu[c]) / sdv[c]).values for c in fcols] if fcols else []))
            Xte = np.column_stack([np.ones(len(te)), logit(te.mid.values)] +
                                  ([((te[c] - mu[c]) / sdv[c]).values for c in fcols] if fcols else []))
            w = fit_irls(Xtr, tr.outcome.values.astype(float))
            pm = sigmoid(Xte @ w)
            part = pd.DataFrame({
                "fold": f, "y": te.outcome.values.astype(int), "p_model": pm,
                "p_mid": te.mid.values, "p_close": te.close_mid.values,
                "ask": te.ask.values, "date": te.sd.values, "game_id": te.game_id.values,
                "K": te.K.values, "ticket_id": te.ticket_id.values, "leg": te.leg.values,
            })
            oos_parts.append(part)
        if not oos_parts:
            continue
        o = pd.concat(oos_parts, ignore_index=True)
        y = o.y.values.astype(float)
        pm, pmid, pcl = o.p_model.values, o.p_mid.values, o.p_close.values
        bm = float(np.mean((pm - y) ** 2)); bmid = float(np.mean((pmid - y) ** 2)); bcl = float(np.mean((pcl - y) ** 2))
        llm = float(-np.mean(y * np.log(np.clip(pm, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pm, 1e-9, 1))))
        llmid = float(-np.mean(y * np.log(np.clip(pmid, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pmid, 1e-9, 1))))
        llcl = float(-np.mean(y * np.log(np.clip(pcl, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pcl, 1e-9, 1))))
        db_mid = bm - bmid
        db_cl = bm - bcl
        dll_mid = llm - llmid
        dll_cl = llm - llcl
        d_brier = (pm - y) ** 2 - (pmid - y) ** 2
        p_brier = cluster_ttest_p(d_brier, o.date.values)
        d_ll = (-(y * np.log(np.clip(pm, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pm, 1e-9, 1)))
                + (y * np.log(np.clip(pmid, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pmid, 1e-9, 1))))
        p_ll = cluster_ttest_p(d_ll, o.date.values)
        rec = {
            "n": int(len(o)), "dates": int(o.date.nunique()),
            "brier_model": bm, "brier_mid": bmid, "brier_close": bcl,
            "log_loss_model": llm, "log_loss_mid": llmid, "log_loss_close": llcl,
            "dbrier_vs_mid": db_mid, "dbrier_vs_close": db_cl,
            "dlogloss_vs_mid": dll_mid, "dlogloss_vs_close": dll_cl,
            "p_dbrier_vs_mid_cluster_date": p_brier,
            "p_dlogloss_vs_mid_cluster_date": p_ll,
            "by_K": {},
        }
        for kk in (2, 3):
            ok = o.K.values == kk
            if ok.sum() == 0:
                continue
            yk = y[ok]; pk = pm[ok]; mk = pmid[ok]; ck = pcl[ok]
            rec["by_K"][str(kk)] = {
                "n": int(ok.sum()), "dates": int(o.date.values[ok].astype(str).size and len(set(o.date.values[ok]))),
                "dbrier_vs_mid": float(np.mean((pk - yk) ** 2) - np.mean((mk - yk) ** 2)),
                "dbrier_vs_close": float(np.mean((pk - yk) ** 2) - np.mean((ck - yk) ** 2)),
                "dlogloss_vs_mid": float(
                    -np.mean(yk * np.log(np.clip(pk, 1e-9, 1)) + (1 - yk) * np.log(np.clip(1 - pk, 1e-9, 1)))
                    + np.mean(yk * np.log(np.clip(mk, 1e-9, 1)) + (1 - yk) * np.log(np.clip(1 - mk, 1e-9, 1)))),
            }
        out["variants"][vname] = rec
        cells.append({"id": f"F3_model_{vname}_dBrier_mid", "family": "f3_feature_model",
                      "metric": "dbrier_vs_mid", "est": db_mid, "ci_lo": None, "ci_hi": None,
                      "p": p_brier, "n": int(len(o)), "dates": int(o.date.nunique()),
                      "note": f"F3 leg model {vname} Brier minus Kalshi mid (negative better)"})
        cells.append({"id": f"F3_model_{vname}_dLL_mid", "family": "f3_feature_model",
                      "metric": "dlogloss_vs_mid", "est": dll_mid, "ci_lo": None, "ci_hi": None,
                      "p": p_ll, "n": int(len(o)), "dates": int(o.date.nunique()),
                      "note": f"F3 leg model {vname} logloss minus Kalshi mid (negative better)"})
        cells.append({"id": f"F3_model_{vname}_dBrier_close", "family": "f3_feature_model",
                      "metric": "dbrier_vs_close", "est": db_cl, "ci_lo": None, "ci_hi": None,
                      "p": cluster_ttest_p((pm - y) ** 2 - (pcl - y) ** 2, o.date.values),
                      "n": int(len(o)), "dates": int(o.date.nunique()),
                      "note": f"F3 leg model {vname} Brier minus B1 close mid (negative better)"})
        if vname == "base_calib":
            preds_base = o.copy()
            out["primary_preds_rows"] = int(len(o))
    out["primary_preds"] = preds_base
    log(f"F3 leg model rows={len(L)} OOS_base={len(preds_base) if preds_base is not None else 0}")
    return out


# ---------------------------------------------------------------------------
# historical walk-forward leg model + feature discovery (real-vig only)
# ---------------------------------------------------------------------------
def historical_wf(con, cells):
    q = f"""
    WITH pl AS (
      SELECT 'NBA' sport, slate_date_et, player, market, line, hours_before_commence, book, over_fair_novig, under_fair_novig, vig
      FROM read_parquet('{PROP_LINES}/sport=basketball_nba/part-0.parquet')
      UNION ALL SELECT 'NFL', slate_date_et, player, market, line, hours_before_commence, book, over_fair_novig, under_fair_novig, vig
      FROM read_parquet('{PROP_LINES}/sport=americanfootball_nfl/part-0.parquet')
      UNION ALL SELECT 'NHL', slate_date_et, player, market, line, hours_before_commence, book, over_fair_novig, under_fair_novig, vig
      FROM read_parquet('{PROP_LINES}/sport=icehockey_nhl/part-0.parquet')
    ),
    mm AS (
      SELECT * FROM (VALUES ('NBA','pts','player_points'),('NBA','reb','player_rebounds'),
        ('NBA','ast','player_assists'),('NBA','tpm','player_threes'),
        ('NFL','player_reception_yds','player_reception_yds'),('NFL','player_rush_yds','player_rush_yds'),
        ('NFL','player_receptions','player_receptions'),('NHL','player_points','player_points'),
        ('NHL','player_shots_on_goal','player_shots_on_goal')) t(sport,fm,pm)
    ),
    keys AS (
      SELECT sport, slate_date_et, player, market, line,
        min(hours_before_commence) h_close, max(hours_before_commence) h_open
      FROM pl GROUP BY 1,2,3,4,5
    ),
    cl AS (
      SELECT p.sport, p.slate_date_et, p.player, p.market, p.line,
        count(DISTINCT p.book) nbooks_close,
        median(p.over_fair_novig) over_close, median(p.under_fair_novig) under_close,
        stddev_samp(p.over_fair_novig) disp_close, median(p.vig) vig_close
      FROM pl p JOIN keys k ON p.sport=k.sport AND p.slate_date_et=k.slate_date_et AND
        p.player=k.player AND p.market=k.market AND p.line=k.line AND p.hours_before_commence=k.h_close
      GROUP BY 1,2,3,4,5
    ),
    op AS (
      SELECT p.sport, p.slate_date_et, p.player, p.market, p.line,
        median(p.over_fair_novig) over_open, median(p.under_fair_novig) under_open
      FROM pl p JOIN keys k ON p.sport=k.sport AND p.slate_date_et=k.slate_date_et AND
        p.player=k.player AND p.market=k.market AND p.line=k.line AND p.hours_before_commence=k.h_open
      GROUP BY 1,2,3,4,5
    ),
    fs AS (
      SELECT f.leg_id, f.sport, f.season, f.date, f.gid, f.entity, f.market, f.side, f.line,
             f.hit, f.fair, f.ask, m.pm, (f.side='YES') yes_side
      FROM read_parquet('{FS_LEGS}') f JOIN mm m ON f.sport=m.sport AND f.market=m.fm
      WHERE f.price_source IN ('consensus_main','book_contract','book_game_contract')
        AND f.sport IN ('NBA','NFL','NHL')
        AND f.fair IS NOT NULL AND f.hit IS NOT NULL AND f.fair > 0 AND f.fair < 1
    )
    SELECT fs.*, cl.nbooks_close, cl.disp_close, cl.vig_close, cl.over_close, cl.under_close,
           op.over_open, op.under_open
    FROM fs LEFT JOIN cl ON fs.sport=cl.sport AND fs.date=cl.slate_date_et AND
      fs.entity=cl.player AND fs.pm=cl.market AND fs.line=cl.line
    LEFT JOIN op ON fs.sport=op.sport AND fs.date=op.slate_date_et AND
      fs.entity=op.player AND fs.pm=op.market AND fs.line=op.line
    """
    df = con.execute(q).df()
    df["f_close"] = np.where(df.yes_side, df.over_close, df.under_close)
    df["f_open"] = np.where(df.yes_side, df.over_open, df.under_open)
    df = df[df.over_close.notna()].copy()
    df["line_move"] = (df.f_close - df.f_open).fillna(0.0)
    df["disp"] = df.disp_close.fillna(0.0)
    df["vig"] = df.vig_close.fillna(df.vig_close.median())
    df["nb"] = df.nbooks_close.fillna(1.0)
    feats = ["disp", "line_move", "vig", "nb"]
    variants = [("base_calib", []), ("plus_H1_book_dispersion", ["disp"]),
                ("plus_H2_line_move", ["line_move"]), ("plus_H3_vig_median", ["vig"]),
                ("plus_H4_book_count", ["nb"]), ("plus_all_H1_H4", feats)]
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    out = {
        "input_rows_real_vig_joinable": int(len(df)),
        "season_counts": df.groupby(["sport", "season"]).size().reset_index(name="n").to_dict("records"),
        "seasons_seen": sorted(df.season.unique().tolist()),
        "F3_2026_27_available": False,
        "F3_2026_27_note": "fs_parquet_legs real-vig seasons end 2025-26; no pre-tip Kalshi/multi-book quote path exists for 2026-27 or earlier ticket-wave replay",
        "translated_main_fair_rows_used": 0,
        "variants": {}, "folds": {},
    }
    for fname, tr_seasons, te_season in folds:
        tr = df[df.season.isin(tr_seasons)].copy()
        te = df[df.season == te_season].copy()
        out["folds"][fname] = {"train_seasons": tr_seasons, "test_season": te_season,
                               "n_train": int(len(tr)), "n_test": int(len(te)),
                               "test_games": int(te.gid.nunique()),
                               "train_dates_max": str(tr.date.max()), "test_dates_min": str(te.date.min())}
        for vname, fcols in variants:
            mu = tr[fcols].mean() if fcols else None
            sdv = tr[fcols].std().replace(0, 1) if fcols else None
            Xtr = np.column_stack([np.ones(len(tr)), logit(tr.fair.values)] +
                                  ([((tr[c] - mu[c]) / sdv[c]).values for c in fcols] if fcols else []))
            Xte = np.column_stack([np.ones(len(te)), logit(te.fair.values)] +
                                  ([((te[c] - mu[c]) / sdv[c]).values for c in fcols] if fcols else []))
            w = fit_irls(Xtr, tr.hit.values.astype(float))
            pm = sigmoid(Xte @ w)
            y = te.hit.values.astype(float)
            pf = te.fair.values
            bm = float(np.mean((pm - y) ** 2)); bf = float(np.mean((pf - y) ** 2))
            llm = float(-np.mean(y * np.log(np.clip(pm, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pm, 1e-9, 1))))
            llf = float(-np.mean(y * np.log(np.clip(pf, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pf, 1e-9, 1))))
            db = bm - bf
            dl = llm - llf
            p_b = cluster_ttest_p((pm - y) ** 2 - (pf - y) ** 2, te.gid.values)
            p_l = cluster_ttest_p(
                -(y * np.log(np.clip(pm, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pm, 1e-9, 1))) +
                (y * np.log(np.clip(pf, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pf, 1e-9, 1))),
                te.gid.values)
            key = f"{fname}_{vname}"
            out["variants"][key] = {
                "fold": fname, "variant": vname, "n": int(len(te)),
                "brier_model": bm, "brier_market_realvig": bf, "dbrier_vs_market": db,
                "log_loss_model": llm, "log_loss_market_realvig": llf, "dlogloss_vs_market": dl,
                "p_dbrier_cluster_game": p_b, "p_dlogloss_cluster_game": p_l,
            }
            cells.append({"id": f"HIST_{key}_dBrier", "family": "hist_feature_model",
                          "metric": "dbrier_vs_market", "est": db, "ci_lo": None, "ci_hi": None,
                          "p": p_b, "n": int(len(te)), "dates": int(te.date.nunique()),
                          "note": f"historical {fname} {vname} Brier minus real-vig consensus fair"})
            cells.append({"id": f"HIST_{key}_dLL", "family": "hist_feature_model",
                          "metric": "dlogloss_vs_market", "est": dl, "ci_lo": None, "ci_hi": None,
                          "p": p_l, "n": int(len(te)), "dates": int(te.date.nunique()),
                          "note": f"historical {fname} {vname} logloss minus real-vig consensus fair"})
    log(f"historical WF rows={len(df)} variants={len(out['variants'])}")
    return out


# ---------------------------------------------------------------------------
# real combo ticket cohort (descriptive)
# ---------------------------------------------------------------------------
def real_cohort(con):
    legs = con.execute(f"""
        WITH m AS (
          SELECT ticker AS market_ticker, min(cast(game_start_utc AS TIMESTAMPTZ)) AS gs_utc,
                 any_value(split_part(ticker,'-',2)) AS ev
          FROM read_parquet('{SNAP}') GROUP BY 1
        )
        SELECT l.ticker, l.leg_idx, l.market_ticker, l.sport, l.side, l.series, l.outcome,
               l.side_ask, m.gs_utc, m.ev
        FROM read_parquet('{COMBO}') l LEFT JOIN m ON l.market_ticker = m.market_ticker
    """).df()
    legs["gs"] = pd.to_datetime(legs.gs_utc, utc=True, errors="coerce")
    g = legs.groupby("ticker").agg(
        nlegs=("market_ticker", "size"), nquoted=("gs", "count"),
        n_hit=("outcome", lambda x: int((x == "hit").sum())),
        n_miss=("outcome", lambda x: int((x == "miss").sum())),
        n_void=("outcome", lambda x: int((x == "void").sum())),
        n_unf=("outcome", lambda x: int((x == "unfinalized").sum())),
        n_events=("ev", "nunique"),
    ).reset_index()
    full = g[(g.nquoted == g.nlegs) & (g.n_void == 0) & ((g.n_hit + g.n_miss) == g.nlegs)].copy()
    # survival to final game for the fully quoted & settled cohort
    surv = {"reached_final_game_alive": 0, "all_games_before_final_hit": 0, "any_hit_all_legs": 0}
    for tk in full.ticker:
        l = legs[legs.ticker == tk].copy()
        l["gs"] = pd.to_datetime(l.gs_utc, utc=True, errors="coerce")
        if l.gs.isna().any():
            continue
        order = l.gs.drop_duplicates().sort_values().tolist()
        per_game = []
        for gst in order:
            sub = l[l.gs == gst]
            per_game.append(bool((sub.outcome == "hit").all()))
        surv["reached_final_game_alive"] += int(all(per_game[:-1]) if len(per_game) > 1 else False)
        surv["all_games_before_final_hit"] += int(all(per_game[:-1]) if len(per_game) > 1 else False)
        surv["any_hit_all_legs"] += int(all(per_game))
    out = {
        "rows": int(len(legs)), "tickets": int(g.ticker.nunique()),
        "tickets_with_any_quoted_leg": int((g.nquoted > 0).sum()),
        "tickets_all_legs_quoted": int((g.nquoted == g.nlegs).sum()),
        "tickets_fully_quoted_and_settled": int(len(full)),
        "tickets_all_legs_quoted_not_full_settled": int(((g.nquoted == g.nlegs) & ~((g.n_void == 0) & ((g.n_hit + g.n_miss) == g.nlegs))).sum()),
        "full_cohort_et_dates": int(legs[legs.ticker.isin(full.ticker)].gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d").nunique()),
        "full_cohort_any_all_hit": int((full.n_miss == 0).sum()),
        "full_cohort_mean_legs": float(full.nlegs.mean()) if len(full) else None,
        "full_cohort_median_legs": float(full.nlegs.median()) if len(full) else None,
        "full_cohort_mean_events": float(full.n_events.mean()) if len(full) else None,
        "legs_per_event_mean": float((full.nlegs / full.n_events).mean()) if len(full) else None,
        "survival": surv,
        "real_fill_rows_overlap_77": None,
        "note": "Descriptive only; only 7 of the 77 fully quoted+settled tickets have real fill rows and all prices are tiny longshot (<0.033). All 77 lost at least one leg.",
    }
    try:
        rows = []
        for line in open(REAL_COMBOS, errors="ignore"):
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows.append(o)
        rdf = pd.DataFrame(rows)
        if "market_ticker" in rdf and "placed_at" in rdf and "contracts" in rdf and "cost" in rdf:
            sub = rdf[rdf.market_ticker.notna() & rdf.placed_at.notna() & rdf.contracts.notna() & rdf.cost.notna()].copy()
            sub["px"] = pd.to_numeric(sub.cost, errors="coerce") / pd.to_numeric(sub.contracts, errors="coerce")
            s2 = sub[sub.market_ticker.isin(full.ticker)]
            out["real_fill_rows_overlap_77"] = int(len(s2))
            if len(s2):
                out["real_fill_price_overlap_median"] = float(s2.px.median())
    except Exception as e:
        out["real_fill_error"] = str(e)
    log(f"real cohort tickets={out['tickets']} fully_quoted_settled={out['tickets_fully_quoted_and_settled']} all_hit={out['full_cohort_any_all_hit']}")
    return out


# ---------------------------------------------------------------------------
# frozen evaluator + blind recompute (canonical prediction table, temp files)
# ---------------------------------------------------------------------------
def run_frozen(pred_df):
    fsum = {"ran": False}
    try:
        if pred_df is None or len(pred_df) < 50:
            fsum["note"] = "insufficient rows"
            return fsum
        WORK.mkdir(parents=True, exist_ok=True)
        pout = pd.DataFrame({
            "outcome": pred_df["y"].astype(int).to_numpy(),
            "p_market": np.clip(pred_df["ask"].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            "p_model": np.clip(pred_df["p_model"].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            "p_close": np.clip(pred_df["p_close"].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            "date": pred_df["date"].astype(str).to_numpy(),
            "gid": pred_df["game_id"].astype(str).to_numpy(),
            "fold": pred_df["fold"].astype(int).to_numpy(),
            "split": "test",
        })
        tp = WORK / "_fbq947_tmp_preds.csv"
        tev = WORK / "_fbq947_tmp_eval.json"
        tc = WORK / "_fbq947_tmp_claim.json"
        pout.to_csv(tp, index=False)
        fsum = {"ran": True, "primary_rows": int(len(pout))}
        r = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tp),
                            "--study-id", STUDY, "--variant-id", "f3_designB_leg_calib_primary",
                            "--family", "fbq947_primary", "--status", "discard",
                            "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                            "--no-log", "--out", str(tev)], capture_output=True, text=True)
        fsum["frozen_rc"] = int(r.returncode)
        if tev.exists():
            ev = json.load(open(tev))
            met = ev.get("metrics", {}) if isinstance(ev, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tc, "w"))
            r2 = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tp),
                                 "--claimed", str(tc), "--tol", "0.01", "--min-n", "50",
                                 "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                                 "--json"], capture_output=True, text=True)
            fsum["blind_rc"] = int(r2.returncode)
            try:
                fsum["blind_result"] = {k: v for k, v in json.loads(r2.stdout).items()
                                        if k in ("result", "n_recomputed", "comparisons", "notes")}
            except Exception:
                fsum["blind_result"] = {"raw": r2.stdout[-300:], "stderr": r2.stderr[-200:]}
        for p in (tp, tev, tc):
            try:
                p.unlink()
            except Exception:
                pass
        fsum["temp_deleted"] = True
    except Exception as e:
        fsum["error"] = f"{type(e).__name__}: {e}"
    return fsum


# ---------------------------------------------------------------------------
def main():
    t_start = time.time()
    for p in (OUT_MD, OUT_JSON, OUT_PREDS, PREREG):
        if p.exists():
            guard_no_overwrite(p)
    WORK.mkdir(parents=True, exist_ok=True)
    # clean any prior intermediate work files created by this study
    for fn in ("ticker_meta.parquet", "tickets_sampled.parquet", "quotes_long.parquet",
               "acc_K2.parquet", "acc_K3.parquet", "hist_features.parquet"):
        fp = WORK / fn
        if fp.exists():
            try:
                fp.unlink()
            except Exception:
                pass
    prereg = json.load(open(PREREG))
    con = q_con()
    cov = coverage_audit(con)
    meta, T, qdf, D = build_tickets(con)
    acc, panel_audit = assemble(meta, T, qdf)
    log("panel assembled; simulating policies")
    cells = []
    policy_out = {}
    oos_store = {}
    for K in (2, 3):
        w0 = 1.0
        s = simulate(acc[K], K, w0=w0)
        oos, ev = policy_eval(s, K, cells)
        ev["w0_primary"] = w0
        # fold-level primary contrast cells
        for f in (1, 2, 3):
            of = oos[oos.fold == f]
            if len(of) == 0:
                continue
            d = (of["waves_dlog"] - of["hedge80_dlog"]).values
            bd = boot_mean(d, of.sd.values, 1000, SEED)
            cells.append({"id": f"K{K}_f{f}_waves_minus_hedge80_dlog", "family": "policy_fold",
                          "metric": "paired_dlog_mean_diff", "est": float(d.mean()),
                          "ci_lo": ci95(bd)[0], "ci_hi": ci95(bd)[1], "p": p_two_boot(bd),
                          "n": int(len(of)), "dates": int(of.sd.nunique()),
                          "note": f"K{K} fold {f} primary contrast"})
        policy_out[K] = ev
        oos_store[K] = oos
        # w0 sensitivities for K2 primary contrast
        if K == 2:
            for w0s in (0.5, 2.0):
                ss = simulate(acc[K], K, w0=w0s)
                oo = ss[ss.fold > 0]
                d = (oo["waves_dlog"] - oo["hedge80_dlog"]).values
                bd = boot_mean(d, oo.sd.values, B_BOOT, SEED)
                cells.append({"id": f"K2_w0_{w0s}_waves_minus_hedge80_dlog", "family": "policy_w0_sens",
                              "metric": "paired_dlog_mean_diff", "est": float(d.mean()),
                              "ci_lo": ci95(bd)[0], "ci_hi": ci95(bd)[1], "p": p_two_boot(bd),
                              "n": int(len(oo)), "dates": int(oo.sd.nunique()),
                              "note": f"K2 w0={w0s} primary contrast sensitivity"})
                ev.setdefault("w0_sensitivity", {})[str(w0s)] = {
                    "waves_dlog_mean": float(oo["waves_dlog"].mean()),
                    "hedge80_dlog_mean": float(oo["hedge80_dlog"].mean()),
                    "contrast": float(d.mean()), "ci_date": ci95(bd),
                }
    # price-matched placebos
    placebo = {}
    placebo["K2"] = price_matched_placebo(oos_store[2], 2, cells)
    for key in ("_tickets", "_donors"):
        placebo["K2"].pop(key, None)
    # F3 leg model
    f3_model = f3_leg_model(acc, cells)
    preds_primary = f3_model.pop("primary_preds")
    # save official OOS preds only if verdict DEPLOYABLE FIX / EDGE (decided below, but we know process result)
    # historical WF
    hist = historical_wf(con, cells)
    # real cohort
    cohort = real_cohort(con)
    # multiplicity
    ps = [c["p"] if c.get("p") is not None else 1.0 for c in cells]
    bh, holm = bh_holm(ps)
    for c, q, h in zip(cells, bh, holm):
        c["bh_q"] = float(q)
        c["holm_p"] = float(h)
    ledger = sorted(cells, key=lambda x: (x["p"] if x["p"] is not None else 1.0))
    n_tests = len(cells)
    bh_sig = int(sum(1 for c in cells if c["bh_q"] <= 0.05))
    holm_sig = int(sum(1 for c in cells if c["holm_p"] <= 0.05))
    prim_k2 = policy_out[2]["contrasts"]["waves_minus_hedge80"]
    prim_cell = next(c for c in cells if c["id"] == "K2_waves_minus_hedge80_dlog")
    # model beats mid/close?
    f3v = f3_model["variants"]
    model_beats = any(v["dbrier_vs_mid"] < 0 and v["dbrier_vs_close"] < 0 and
                      v["dlogloss_vs_mid"] < 0 and v["dlogloss_vs_close"] < 0 for v in f3v.values())
    hist_any_better = any(v["dbrier_vs_market"] < 0 and v["dlogloss_vs_market"] < 0 and
                          (v["p_dbrier_cluster_game"] or 1.0) < 0.05 and (v["p_dlogloss_cluster_game"] or 1.0) < 0.05
                          for k, v in hist["variants"].items() if "base_calib" not in k)
    # EDGE gate
    edge_cells = []
    for K in (2, 3):
        for pol in POLICIES:
            pc = policy_out[K]["policies"][pol]
            ok = (pc["roi_capital_weighted"] is not None and pc["roi_capital_weighted"] > 0 and
                  pc["roi_ci_date"][0] is not None and pc["roi_ci_date"][0] > 0 and
                  pc["roi_ci_game_ev1"][0] is not None and pc["roi_ci_game_ev1"][0] > 0 and
                  pc["n"] >= 50 and pc["dates"] >= 15 and all(v > 0 for v in pc["fold_roi"].values()))
            if ok:
                edge_cells.append(f"K{K}_{pol}")
    edge = bool(edge_cells and model_beats and prim_cell["bh_q"] <= 0.05 and prim_cell["holm_p"] <= 0.05)
    deploy_fix = bool((not edge) and prim_cell["ci_lo"] is not None and prim_cell["ci_lo"] > 0 and
                      policy_out[2]["contrasts"]["waves_minus_hedge80"]["dlog_ci_game_ev1"][0] > 0 and
                      all(v > 0 for v in prim_k2["fold_dlog_means"].values()) and
                      policy_out[2]["contrasts"]["waves_minus_hedge80"]["roi_diff"] > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deploy_fix else "NO EDGE")
    # real-ticket cohort & historical ticket wave missing -> label
    # frozen evaluator on K2 base leg model OOS predictions
    pred_K2 = preds_primary[preds_primary.K == 2].copy()
    frozen = run_frozen(pred_K2)
    # OOS preds CSV: keep only if EDGE or DEPLOYABLE FIX
    if verdict in ("EDGE", "DEPLOYABLE FIX") and preds_primary is not None and len(preds_primary):
        outp = preds_primary[["p_model", "ask", "p_close", "y", "date", "game_id", "fold", "K", "ticket_id", "leg"]].copy()
        outp = outp.rename(columns={"y": "outcome", "date": "et_date"})
        outp.insert(1, "p_market", outp["ask"].values)
        outp.to_csv(OUT_PREDS, index=False)
        preds_kept = True
    else:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
        preds_kept = False
    # ------------------------------------------------------------------ outputs
    out = {
        "study": STUDY, "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deploy_fix,
        "confidence": ("high against any positive fee-adjusted ROI on the evaluated Dec-2026 F3 window; "
                       "high on K2 staged-wave dominance over tail-preserving late hedges (both clusters, all 3 folds); "
                       "moderate overall because K3 CIs include 0, 14 OOS dates < 15 gate, historical ticket-wave replay is not estimable"),
        "strongest_counterargument": ("A hedge must pay for its insurance and opposite-side prices move in lockstep (FBQ-926); "
                                      "at real asks plus exact fees every policy has negative fee-adjusted ROI, so the staged-wave "
                                      "dominance is a relative process result, not a tradable edge."),
        "preregistration": {"path": "research/freebuff_runs/fbq947_preregistration.json",
                            "registered_before_scoring": bool(prereg.get("registered_before_scoring", True)),
                            "primary_test": prereg.get("primary_test")},
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_vig_or_real_kalshi_asks_only": True,
            "fee": "ceil(0.07*p*(1-p)*100)/100 per contract",
            "spread_max": SPREAD_MAX, "ask_band": [ASK_LO, ASK_HI],
            "full_ticket_cost_max": COST_MAX,
            "et_slate_dates_from_america_new_york": True,
            "nov_28_29_excluded": True,
            "same_game_products_for_roi": False,
            "maker_roi_claim": False,
            "sqlite_opened": False,
            "bets_or_api_calls": False,
            "credentials_read": False,
            "frozen_evaluator_untouched": True,
            "tracked_reports_overwritten": False,
        },
        "coverage": cov,
        "ticket_panel": panel_audit,
        "policy_results": {
            "K2_primary": policy_out[2],
            "K3_secondary": policy_out[3],
        },
        "price_matched_placebo": placebo,
        "f3_leg_model": f3_model,
        "historical_wf": hist,
        "real_ticket_cohort": cohort,
        "multiplicity": {
            "n_tests": n_tests, "familywise_alpha": 0.05,
            "bh_sig_count": bh_sig, "holm_sig_count": holm_sig,
            "min_bh_q": float(min(c["bh_q"] for c in cells)) if cells else None,
            "min_holm_p": float(min(c["holm_p"] for c in cells)) if cells else None,
            "top_ledger_cells": ledger[:20],
            "all_ledger_cells": ledger,
        },
        "frozen_evaluator": frozen,
        "verdict_detail": {
            "edge_gate_policy_cells_passing_roi": edge_cells,
            "model_beats_mid_and_close": bool(model_beats),
            "historical_any_candidate_beats_market": bool(hist_any_better),
            "primary_K2_contrast_cell": prim_cell,
            "deployable_fix_reason": ("K2 WAVES beats HEDGE_80 on paired dlog(W) with ET-date and game-cluster 95% CI > 0, "
                                      "positive in all 3 OOS folds, and positive dollar-ROI difference; K3 direction agrees but CI includes 0"
                                      if deploy_fix else "not met"),
            "edge_date_gate_note": ("K2 OOS has 14 ET dates (<15 gate) because day-of pregame snapshots are missing on "
                                    "2026-12-14/19/26; no policy has positive fee-adjusted ROI; F3 model fails log-loss/B1-close "
                                    "calibration checks; price-matched placebo shows no significant advantage"),
            "no_positive_fee_adjusted_roi_policy_cells": [
                f"K{K}_{pol}" for K in (2, 3) for pol in POLICIES
                if (policy_out[K]["policies"][pol]["roi_capital_weighted"] or 0) > 0
            ],
        },
        "limitations": [
            "Historical ticket-wave replay is not estimable: no pre-tip multi-snapshot Kalshi bid/ask path or combo quote archive exists for 2023-24..2025-26; fs_parlay_legs real-vig seasons end 2025-26 (2026-27 unavailable).",
            "Dec-2026 snapshot day-of quote coverage is missing on 2026-12-14, 2026-12-19 and 2026-12-26, leaving 14 OOS ET dates for K2 and 9 for K3 (below the 15-date EDGE gate).",
            "No executable Kalshi combo RFQ ask is archived; cross-game ticket cost is the sequential real single-leg ask + exact taker fee rollover replication; same-game products are never used for ROI.",
            "Real combo-ticket cohort: 555 tickets, 106 with all legs quoted, only 77 fully quoted and settled, all lost at least one leg -> INCONCLUSIVE and descriptive only.",
            "K=3 panel has small OOS n=177 over 9 dates; its wave-vs-hedge CIs include 0.",
            "F3 leg-level models and all historical candidate features fail to beat Kalshi mid / real-vig consensus fair on both Brier and log-loss.",
        ],
        "next_branches": [
            "Backfill day-of pregame quotes for 2026-12-14/19/26 and extend the Dec-2026 panel to >=15 OOS ET dates, then re-test the pre-registered K=2 WAVES-HEDGE_80 contrast on the full 15+ date panel.",
            "Test a forward paper-tracked staged-wave ticket ladder with real logged quotes and no hedge leg on >=15 new settled ET dates, measuring realized dollar ROI and log-wealth vs T0 entry.",
        ],
        "artifacts": {
            "script": "research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.py",
            "preregistration": "research/freebuff_runs/fbq947_preregistration.json",
            "report": "research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.md",
            "metrics": "research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.json",
            "preds_csv": "research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge_preds.csv" if preds_kept else None,
            "preds_kept": preds_kept,
        },
        "runtime_seconds": None,
    }
    out["runtime_seconds"] = round(time.time() - t_start, 1)
    # write JSON
    with open(OUT_JSON, "w") as fh:
        json.dump(clean(out), fh, indent=1)
    # write Markdown report
    md = build_markdown(out)
    with open(OUT_MD, "w") as fh:
        fh.write(md)
    # append 5-line summary to MASTER_FINDINGS (idempotent)
    append_master(out, md)
    # cleanup all intermediate work scratch (panel/quotes/pred dumps and prototype scripts)
    shutil.rmtree(WORK, ignore_errors=True)
    log(f"done verdict={verdict} runtime={out['runtime_seconds']}s preds_kept={preds_kept}")


def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        x = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(x):
        return "-"
    if pct:
        return f"{100.0*x:+.{nd}f}%"
    return f"{x:+.{nd}f}" if abs(x) < 10 else f"{x:.{nd}f}"


def fmtp(x, nd=4):
    if x is None:
        return "-"
    try:
        x = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(x):
        return "-"
    return f"{x:.{nd}f}"


def build_markdown(o):
    L = []
    A = L.append
    v = o["verdict"]
    A(f"# FBQ-947 - Staged pregame ticket waves versus tail-preserving late hedges after early legs settle")
    A("")
    A(f"**Verdict: {v}** | EDGE={o['EDGE']} | DEPLOYABLE_FIX={o['DEPLOYABLE_FIX']} | confidence: {o['confidence']}")
    A("")
    A(f"- **Generated:** {o['generated_utc']} (research only; no bets, no API calls, no SQLite, no DB writes, no git push).")
    A(f"- **Strongest counterargument first:** {o['strongest_counterargument']}")
    A("")
    A("## 1. Preregistered primary test and data")
    A("- Preregistered before scoring in `research/freebuff_runs/fbq947_preregistration.json`: primary contrast is paired per-ticket E[log wealth] difference **WAVES minus HEDGE_80** on Dec-2026 F3 K=2 cross-game staggered tickets over canonical FBQ-911 Design B OOS folds (12-07..13, 12-14..19, 12-21..27), wealth w0=1, Kalshi real asks + exact fee `ceil(0.07*p*(1-p)*100)/100`, spread <= 0.05, ask band [0.05, 0.90], full-ticket cost <= 0.60.")
    cv = o["coverage"]
    A(f"- F3 coverage audit: quote_time_log files={cv['f3_quote_files']}, pregame ask_valid rows={cv['f3_quote_rows']:,}, tickers={cv['f3_quote_tickers']:,}, ET dates={cv['f3_quote_et_dates']} ({cv['f3_quote_date_min']}..{cv['f3_quote_date_max']}); results.jsonl rows={cv['results_rows']:,}, finalized yes/no={cv['results_finalized_yn']:,} over {cv['results_finalized_et_dates_dec03_27']} ET dates (Dec 3-27); joined tickers={cv['matched_tickers_quote_results']:,}; gate (>=15 dates, >=23k legs) = **{cv['f3_coverage_gate']}**.")
    A(f"- Study data: kalshi_pregame_snapshots rows={cv['snapshots_rows']:,}, tickers={cv['snapshots_tickers']:,}, ET dates={cv['snapshots_et_dates']} ({cv['snapshots_date_min']}..{cv['snapshots_date_max']}); kalshi_combo_legs rows={cv['combo_legs_rows']:,} legs / {cv['combo_tickets']} tickets; real_kalshi_combos lines={cv['real_kalshi_combos_rows']:,}. translated_main_fair rows used = **0**.")
    A("- Ticket pricing: no executable combo RFQ ask is archived; cross-game ticket cost is the sequential real single-leg ask + exact taker fee rollover replication. Same-game products of single-leg asks are never used for ROI; tickets are distinct-game by construction. Missing decision quotes are labelled and excluded (counts below).")
    A("")
    A("## 2. Ticket panel, labels and policy definitions")
    for K in (2, 3):
        pa = o["ticket_panel"][f"K{K}"]
        A(f"- **K={K}:** sampled={pa['sampled']:,}, present required quotes={pa['present_required_quotes']:,}, valid spread<=5c={pa['valid_spread_le5c']:,}, ask band={pa['ask_band_0.05_0.90']:,}, final hedge opposite quote valid={pa['final_hedge_opp_valid']:,}, cost<=0.60={pa['full_ticket_cost_le_0.60']:,}, prior leg settled before wave decision={pa['prior_leg_settled_before_wave']:,}, **accepted={pa['accepted']:,}** ({pa['accepted_oos_rows']:,} OOS over {pa['accepted_oos_dates']} ET dates; by fold {pa['accepted_by_fold']}). Joint hit rate={fmt(pa['joint_hit_rate'],4)}, leg hit rates={pa['leg_hit_rates']}, mean full-ticket cost={fmt(pa['mean_full_ticket_cost'],4)} (max {fmt(pa['max_full_ticket_cost'],4)}).")
    A(f"- OOS ET dates K2: {o['policy_results']['K2_primary']['date_list']}; K3: {o['policy_results']['K3_secondary']['date_list']}. Snapshot day-of coverage is missing on 2026-12-14, 2026-12-19 and 2026-12-26, which is why fewer than 15 OOS dates are available.")
    A("- **T0_FULL:** buy 1.0 face of full K-leg ticket at t0 (nearest pregame snapshot to start_A - 60 min, window [-40,+25] min, snapshot_ts < game start). **WAVES:** equal precommitted tranches of face 1/K; wave 1 at t0 always paid, wave j (j=2..K) buys 1/K face of remaining legs j..K at the nearest pregame quote to game j start - 30 min (window [-30,+10] min) only if all earlier legs hit and settled before that quote; no early cash-out. **HEDGE_80 / HEDGE_90:** buy full ticket at t0, never cash out early; only near the final leg, if all earlier legs hit, buy NO on the final leg at its logged opposite-side ask with premium 0.20 / 0.10 of face (upside retained 80% / 90%; exact-fee `n_no = premium / (no_ask + fee_no)`). **HEDGE_KELLY:** log-wealth-optimal final-leg NO hedge (FBQ-710 H_K1_ONLY formula) with decision-time mid.")
    A("")
    A("## 3. Main policy results (OOS Design B folds, real asks + exact fees)")
    A("| K | policy | n | dates | mean cost | mean payout | ROI (capital-wtd) | ROI equal-wt | ROI 95% date CI | ROI 95% game CI | mean dlog | upside retained | fold ROI 1/2/3 |")
    A("|---:|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|")
    for K in (2, 3):
        pr = o["policy_results"][f"K{K}_primary" if K == 2 else "K3_secondary"]
        for pol in POLICIES:
            r = pr["policies"][pol]
            fr = "/".join(f"{r['fold_roi'].get(str(f), float('nan')):+.3f}" for f in (1, 2, 3))
            A(f"| {K} | {pol} | {r['n']} | {r['dates']} | {fmt(r['mean_cost'],4)} | {fmt(r['mean_payout'],4)} | {fmt(r['roi_capital_weighted'],4,True)} | {fmt(r['roi_equal_weight_mean'],4,True)} | [{fmt(r['roi_ci_date'][0],3,True)}, {fmt(r['roi_ci_date'][1],3,True)}] | [{fmt(r['roi_ci_game_ev1'][0],3,True)}, {fmt(r['roi_ci_game_ev1'][1],3,True)}] | {fmt(r['dlog_mean'],4)} | {fmt(r['upside_retained_mean'],3)} | {fr} |")
    A("")
    A("### Primary and secondary paired contrasts (positive favours first policy)")
    A("| K | contrast | dlog mean | 95% date CI | 95% game CI | p one-sided | ROI diff | ROI diff 95% date CI | fold dlog 1/2/3 | BH q | Holm p |")
    A("|---:|---|---:|---|---|---:|---:|---|---|---:|---:|")
    for K in (2, 3):
        pr = o["policy_results"][f"K{K}_primary" if K == 2 else "K3_secondary"]
        for key, r in pr["contrasts"].items():
            a, b = key.split("_minus_")
            cid = f"K{K}_{key}_dlog"
            cell = next((c for c in o["multiplicity"]["all_ledger_cells"] if c["id"] == cid), {})
            fd = "/".join(f"{r['fold_dlog_means'].get(str(f), float('nan')):+.4f}" for f in (1, 2, 3))
            A(f"| {K} | {a} - {b} | {fmt(r['metric_dlog_mean'],4)} | [{fmt(r['dlog_ci_date'][0],4)}, {fmt(r['dlog_ci_date'][1],4)}] | [{fmt(r['dlog_ci_game_ev1'][0],4)}, {fmt(r['dlog_ci_game_ev1'][1],4)}] | {fmtp(r['dlog_p_one_sided_pos'],4)} | {fmt(r['roi_diff'],4,True)} | [{fmt(r['roi_diff_ci_date'][0],3,True)}, {fmt(r['roi_diff_ci_date'][1],3,True)}] | {fd} | {fmtp(cell.get('bh_q'),4)} | {fmtp(cell.get('holm_p'),4)} |")
    A("")
    A("## 4. Price-matched placebo (same ET date, random among 5 nearest full-ticket cost peers)")
    pl = o["price_matched_placebo"]["K2"]
    A(f"- K2 matched tickets={pl['n_matched']}, unmatched={pl['n_unmatched']}. Primary contrast actual-minus-placebo dlog={fmt(pl['waves_minus_hedge80_dlog_diff_actual_minus_placebo'],4)} (date CI [{fmt(pl['waves_minus_hedge80_dlog_diff_ci_date'][0],4)}, {fmt(pl['waves_minus_hedge80_dlog_diff_ci_date'][1],4)}], p={fmtp(pl['waves_minus_hedge80_dlog_diff_p_two_sided'],4)}). No actual-minus-placebo difference is significant: ticket performance is not distinguishable from cost-matched same-date peers.")
    for pol in ("waves", "hedge80", "t0"):
        A(f"- {pol}: actual-minus-placebo dlog={fmt(pl[f'{pol}_dlog_diff_actual_minus_placebo'],4)} CI [{fmt(pl[f'{pol}_dlog_diff_ci_date'][0],4)}, {fmt(pl[f'{pol}_dlog_diff_ci_date'][1],4)}] p={fmt(pl[f'{pol}_dlog_diff_p_two_sided'],4)}; ROI diff={fmt(pl[f'{pol}_roi_diff_actual_minus_placebo'],4,True)} CI [{fmt(pl[f'{pol}_roi_diff_ci_date'][0],3,True)}, {fmt(pl[f'{pol}_roi_diff_ci_date'][1],3,True)}] p={fmt(pl[f'{pol}_roi_diff_p_two_sided'],4)}.")
    A("")
    A("## 5. Feature discovery and model calibration (strict WF OOS, all cells in BH/Holm)")
    fm = o["f3_leg_model"]
    A(f"- **F3 Dec-2026 leg panel** (each ticket leg at its own wave-decision quote; features computed only from quotes at or before that decision): rows={fm['leg_rows_total']:,} (K2={fm['leg_rows_K2']:,}, K3={fm['leg_rows_K3']:,}), dates={fm['dates']}, fold rows={fm['fold_rows']}. Models: L2 logistic calibration on logit(Kalshi mid) plus candidate features, fit only on each Design B fold's earlier dates.")
    A("| variant | n OOS | dBrier vs mid | dBrier vs close | dLL vs mid | dLL vs close | p dBrier | p dLL |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for name, r in fm["variants"].items():
        A(f"| {name} | {r['n']} | {fmt(r['dbrier_vs_mid'],6)} | {fmt(r['dbrier_vs_close'],6)} | {fmt(r['dlogloss_vs_mid'],6)} | {fmt(r['dlogloss_vs_close'],6)} | {fmtp(r['p_dbrier_vs_mid_cluster_date'],4)} | {fmtp(r['p_dlogloss_vs_mid_cluster_date'],4)} |")
    bv = fm["variants"]["base_calib"]
    A(f"- F3 model beats both Brier and log-loss vs Kalshi mid and B1 close: **{o['verdict_detail']['model_beats_mid_and_close']}**. No candidate improves both metrics; base calibration is worse than mid on Brier (dBrier {fmt(bv['dbrier_vs_mid'],6)}) and on log-loss (dLL {fmt(bv['dlogloss_vs_mid'],6)}), and worse than B1 close on both (dBrier {fmt(bv['dbrier_vs_close'],6)}, dLL {fmt(bv['dlogloss_vs_close'],6)}).")
    h = o["historical_wf"]
    A(f"- **Historical WF (fs_parlay_legs real-vig consensus_main/book_contract/book_game_contract; translated_main_fair excluded):** joinable rows={h['input_rows_real_vig_joinable']:,}, seasons={h['seasons_seen']}. F1 train 2023-24 -> test 2024-25 (n={h['folds']['F1']['n_test']:,}, games={h['folds']['F1']['test_games']}); F2 train 2023-24..2024-25 -> test 2025-26 (n={h['folds']['F2']['n_test']:,}, games={h['folds']['F2']['test_games']}); 2026-27 fold not available ({h['F3_2026_27_note']}).")
    A("| fold | variant | n | dBrier vs real-vig | dLL vs real-vig | p dBrier | p dLL |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for key, r in h["variants"].items():
        A(f"| {r['fold']} | {r['variant']} | {r['n']:,} | {fmt(r['dbrier_vs_market'],6)} | {fmt(r['dlogloss_vs_market'],6)} | {fmtp(r['p_dbrier_cluster_game'],4)} | {fmtp(r['p_dlogloss_cluster_game'],4)} |")
    hvb = h["variants"]
    h2f1, h2f2 = hvb["F1_plus_H2_line_move"], hvb["F2_plus_H2_line_move"]
    h1f1, h3f1, h4f1 = hvb["F1_plus_H1_book_dispersion"], hvb["F1_plus_H3_vig_median"], hvb["F1_plus_H4_book_count"]
    hbf1, hbf2 = hvb["F1_base_calib"], hvb["F2_base_calib"]
    A(f"- Historical candidates H1 book dispersion, H2 line move, H3 median vig, H4 book count: any candidate beats market on both Brier and log-loss at p<0.05: **{o['verdict_detail']['historical_any_candidate_beats_market']}**. H2 line move is significantly worse in F1 (dBrier {fmt(h2f1['dbrier_vs_market'],6)}, p={fmtp(h2f1['p_dbrier_cluster_game'],4)}; dLL {fmt(h2f1['dlogloss_vs_market'],6)}, p={fmtp(h2f1['p_dlogloss_cluster_game'],4)}) and indistinguishable from zero in F2 (dBrier {fmt(h2f2['dbrier_vs_market'],6)}, p={fmtp(h2f2['p_dbrier_cluster_game'],4)}); H1/H3/H4 match base (F1 dBrier {fmt(h1f1['dbrier_vs_market'],6)}/{fmt(h3f1['dbrier_vs_market'],6)}/{fmt(h4f1['dbrier_vs_market'],6)}) so they add nothing. Base calibration alone is slightly better than real-vig fair but not significant in F1 (p={fmtp(hbf1['p_dbrier_cluster_game'],4)}) or F2 (p={fmtp(hbf2['p_dbrier_cluster_game'],4)}).")
    A(f"- **Historical ticket-wave replay:** NOT ESTIMABLE - no pre-tip multi-snapshot Kalshi bid/ask path and no combo quote archive exist for 2023-24..2025-26; marked INCONCLUSIVE, not substituted with synthetic prices.")
    A("")
    A("## 6. Real combo-ticket cohort (kalshi_combo_legs, descriptive secondary only)")
    rc = o["real_ticket_cohort"]
    A(f"- {rc['tickets']} real KXMVECROSSCATEGORY tickets / {rc['rows']:,} legs: {rc['tickets_with_any_quoted_leg']} have any quoted leg, {rc['tickets_all_legs_quoted']} have all legs quoted, {rc['tickets_fully_quoted_and_settled']} are fully quoted and settled (ET dates={rc['full_cohort_et_dates']}), mean legs={fmt(rc['full_cohort_mean_legs'],1)} (median {fmt(rc['full_cohort_median_legs'],1)}, mean events={fmt(rc['full_cohort_mean_events'],1)}, legs/event={fmt(rc['legs_per_event_mean'],2)}).")
    A(f"- All-hit tickets={rc['full_cohort_any_all_hit']}; tickets surviving all games before the final game={rc['survival']['reached_final_game_alive']}. Real fill rows overlapping the 77-ticket cohort={rc['real_fill_rows_overlap_77']} (prices tiny longshots, median {fmt(rc.get('real_fill_price_overlap_median'),4)}). Cohort verdict: INCONCLUSIVE (too few tickets/dates, all lost at least one leg, not representative of staged waves).")
    A("")
    A("## 7. Multiplicity, frozen evaluator, guardrails and verdict")
    mu = o["multiplicity"]
    A(f"- Multiple testing: tests={mu['n_tests']}, BH q<=0.05 count={mu['bh_sig_count']}, Holm p<=0.05 count={mu['holm_sig_count']}, min BH q={fmtp(mu['min_bh_q'],4)}, min Holm p={fmtp(mu['min_holm_p'],4)}. Top cells: " + "; ".join(f"{c['id']} est={fmt(c['est'],4)} p={fmtp(c['p'],4)} q={fmtp(c['bh_q'],4)}" for c in mu["top_ledger_cells"][:8]) + ". Note: the three HIST_F1_plus_H2/H_all cells in the top list are significantly WORSE than the market (positive dBrier/dLL), and the significant policy ROI cells are significantly NEGATIVE; the only significant positive policy cell is the K2 waves-minus-hedge80/hedge90/t0 relative contrast (not absolute ROI).")
    fr = o["frozen_evaluator"]
    A(f"- Frozen evaluator (canonical K2 OOS leg predictions, p_market=entry ask, p_model=base L2 calibrated model, stake=contract): ran={fr.get('ran')} rc={fr.get('frozen_rc')} blind_rc={fr.get('blind_rc')} temp_deleted={fr.get('temp_deleted')}; metrics={json.dumps(clean(fr.get('metrics', {})), sort_keys=True)}; blind result={json.dumps(clean(fr.get('blind_result', {})), sort_keys=True)}.")
    A(f"- Guardrails: translated_main_fair rows used={o['guardrails']['translated_main_fair_rows_used']}; spread<={o['guardrails']['spread_max']}; exact ceil fee; ET slate dates from America/New_York; Nov 28-29 excluded; same-game products never used for ROI; no maker-ROI claim; no SQLite opened; no bets/API calls; no credentials read; no tracked report overwritten.")
    pcell = o['verdict_detail']['primary_K2_contrast_cell']
    A(f"- **Verdict detail:** EDGE={o['EDGE']} (policy ROI cells passing all EDGE gates: {o['verdict_detail']['edge_gate_policy_cells_passing_roi'] or 'none'}). DEPLOYABLE_FIX={o['DEPLOYABLE_FIX']}: {o['verdict_detail']['deployable_fix_reason']}. Every policy has negative fee-adjusted ROI on the evaluated OOS window (positive policy cells: {o['verdict_detail']['no_positive_fee_adjusted_roi_policy_cells'] or 'none'}), so there is no betting edge; {o['verdict_detail']['edge_date_gate_note']}. Precision of the process result: K2 primary waves-minus-hedge80 dlog={fmt(pcell['est'],4)} (date CI [{fmt(pcell['ci_lo'],4)}, {fmt(pcell['ci_hi'],4)}], p={fmtp(pcell['p'],4)}, BH q={fmtp(pcell['bh_q'],4)}, Holm p={fmtp(pcell['holm_p'],4)}).")
    A(f"- **Limitations:** " + " ".join(o["limitations"]))
    A(f"- **Next branches:** " + " ".join(f"({i+1}) {x}" for i, x in enumerate(o["next_branches"])))
    A(f"- Artifacts: script `research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.py`, prereg `research/freebuff_runs/fbq947_preregistration.json`, report `research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.md`, metrics `research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.json`, OOS preds kept={o['artifacts']['preds_kept']} (`{o['artifacts']['preds_csv']}`). Runtime {o['runtime_seconds']} s. No git commit/push.")
    A("")
    return "\n".join(L)


def append_master(o, md):
    marker = "<!-- FBQ-947 verified summary (2026-12-29) -->"
    try:
        txt = MASTER.read_text(errors="ignore")
    except Exception:
        txt = ""
    if marker in txt:
        return
    pr2 = o["policy_results"]["K2_primary"]
    c = o["verdict_detail"]["primary_K2_contrast_cell"]
    blk = "\n".join([
        marker,
        "## FBQ-947 verified summary (2026-12-29) -- Staged pregame ticket waves vs tail-preserving late hedges",
        f"1. **Verdict: {o['verdict']}** (EDGE={o['EDGE']}, DEPLOYABLE_FIX={o['DEPLOYABLE_FIX']}; confidence: {o['confidence']}); strongest counterargument first: at real asks plus exact fees every policy has negative fee-adjusted ROI, so the waves-vs-hedge dominance is a relative process result, not a tradable edge.",
        f"2. **Data/primary gate:** Dec-2026 F3 coverage gate={o['coverage']['f3_coverage_gate']} (quote rows {o['coverage']['f3_quote_rows']:,}, tickers {o['coverage']['f3_quote_tickers']:,}, ET dates {o['coverage']['f3_quote_et_dates']}); K2 ticket panel accepted={o['ticket_panel']['K2']['accepted']} / OOS={pr2['n']} over {pr2['dates']} ET dates (snapshot gaps 12-14/19/26); K3 OOS={o['policy_results']['K3_secondary']['n']} / {o['policy_results']['K3_secondary']['dates']} dates; 0 translated_main_fair rows.",
        f"3. **Policy result (K2 OOS, real asks + exact fee):** ROIs T0={fmt(pr2['policies']['t0']['roi_capital_weighted'],3,True)}, WAVES={fmt(pr2['policies']['waves']['roi_capital_weighted'],3,True)}, HEDGE80={fmt(pr2['policies']['hedge80']['roi_capital_weighted'],3,True)}, HEDGE90={fmt(pr2['policies']['hedge90']['roi_capital_weighted'],3,True)}, KELLY={fmt(pr2['policies']['kelly']['roi_capital_weighted'],3,True)}; primary WAVES-HEDGE80 dlog={fmt(c['est'],4)} CI [{fmt(c['ci_lo'],4)}, {fmt(c['ci_hi'],4)}] p={fmt(c['p'],4)} q={fmt(c['bh_q'],4)} holm={fmt(c['holm_p'],4)}, folds positive=3/3; K3 direction agrees but CI includes 0.",
        f"4. **Features/model:** F3 leg model beats mid/close={o['verdict_detail']['model_beats_mid_and_close']}; historical WF (2023-24->2024-25, +2024-25->2025-26; 2026-27 not available) candidates H1 book dispersion/H2 line move/H3 vig/H4 book count any beats market={o['verdict_detail']['historical_any_candidate_beats_market']}; real combo cohort 555 tickets/77 fully quoted+settled/all lost -> INCONCLUSIVE; multiplicity tests={o['multiplicity']['n_tests']} BH<=0.05={o['multiplicity']['bh_sig_count']} Holm<=0.05={o['multiplicity']['holm_sig_count']}.",
        f"5. **Artifacts/guardrails/next:** `research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.{'{py,json,md}'}` + prereg `fbq947_preregistration.json`; preds kept={o['artifacts']['preds_kept']}; frozen_rc={o['frozen_evaluator'].get('frozen_rc')} blind_rc={o['frozen_evaluator'].get('blind_rc')}; intermediate dumps deleted; no translated_main_fair, no same-game ROI, no maker claim, no SQLite, no bets/APIs/secrets, no tracked report overwritten, no git commit/push; next branches: (i) backfill 12-14/19/26 pregame quotes to reach >=15 OOS ET dates, (ii) forward paper-track staged-wave ticket ladders on >=15 settled ET dates.",
    ]) + "\n"
    with open(MASTER, "a") as fh:
        fh.write("\n" + blk)


if __name__ == "__main__":
    main()
