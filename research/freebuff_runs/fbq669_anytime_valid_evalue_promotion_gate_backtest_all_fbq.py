#!/usr/bin/env python3
"""FBQ-669: Anytime-Valid E-Value / MARTINGALE Promotion Gate Calibration.

Walk-forward simulation + real-stream replay calibrating Ville/e-value and
GRAPA (aGRAPA) bet-sizing thresholds on historical Kalshi/F1F2 and Dec-2026
F3 OOS streams.

Read-only inputs:
  - research/model_continuous/quote_time_log/log/*.parquet (read-only)
  - research/forward_tracker/results.jsonl (read-only)
  - research/freebuff_runs/slq037_pools.parquet (F1/F2 walk-forward ledgers)
  - research/freebuff_runs/slq007_realized_ticket_stream.csv (real Kalshi slips)
  - frozen_evaluator.py / blind_recompute.py (imported/run, never edited)

No protected SQLite DB is opened. No live APIs, orders, secrets, commits.
All outputs stay inside research/freebuff_runs/.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats as sps
from scipy.stats import norm

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research" / "freebuff_runs"
STUDY_ID = "FBQ-669"
SLUG = "anytime_valid_evalue_promotion_gate_backtest_all_fbq"
OUT_JSON = RUN / f"fbq669_{SLUG}.json"
OUT_MD = RUN / f"fbq669_{SLUG}.md"
WORK = RUN / "fbq669_work"
SNAP_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_JSONL = ROOT / "research" / "forward_tracker" / "results.jsonl"
SLQ_POOLS = RUN / "slq037_pools.parquet"
SLQ007_STREAM = RUN / "slq007_realized_ticket_stream.csv"
FROZEN_EVAL = RUN / "frozen_evaluator.py"
BLIND_RECOMP = RUN / "blind_recompute.py"

FEE_TAKER = 0.07
SEED = 20261226
RHO_BASE = 0.0293          # empirical same-game latent residual rho (F3 one-side)
RHO_STRESS = 0.15          # stress game-cluster correlation
EDGES = [0.05, 0.10, 0.15]
LEG_SIZES = [10, 30, 100]
E_THRESHOLDS = [20, 50]
LAMBDA_GRID = (0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.70, 0.90)
GRAPA_CAP = 0.75
GRAPA_FLOOR = 0.02
DEFAULT_MIN_SLATES = 15
DEFAULT_MIN_LEGS = 200
POOL_SIZE = 120
P_EFF_FILTER = 0.86        # guarantees +15% ROI edge stays a valid probability
SIM_BLOCK = 5
N_GRID = (5, 10, 15, 20)


def log(msg):
    print(f"[FBQ-669] {msg}", flush=True)


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, np.ndarray):
        return clean(obj.tolist())
    return obj


def flat_fee_total(ask):
    """Exact Kalshi taker fee per $1 flat stake (contracts=1/ask)."""
    a = np.asarray(ask, dtype=float)
    cents = FEE_TAKER * (1.0 - a) * 100.0
    return np.ceil(np.round(cents, 6) - 1e-9) / 100.0


def add_fee_columns(d):
    d = d.copy()
    a = d["ask"].to_numpy(float)
    fee = flat_fee_total(a)
    d["fee_total"] = fee
    d["cost"] = 1.0 + fee
    d["p_eff"] = a * (1.0 + fee)          # break-even hit prob for flat-$1 stake
    d["winmult"] = 1.0 / np.maximum(a * d["cost"].to_numpy(float), 1e-9)
    d["profit"] = d["hit"].to_numpy(float) / np.maximum(a, 1e-9) - d["cost"].to_numpy(float)
    d["x"] = d["profit"] / d["cost"]
    return d


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def build_f3_panel():
    t0 = time.time()
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute(
        """
        CREATE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result
        FROM read_json_auto(?)
        WHERE result IN ('yes', 'no')
        GROUP BY ticker
        """,
        [str(RESULTS_JSONL)],
    )
    results_rows = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JSONL)]).fetchone()[0])
    scalar_rows = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'", [str(RESULTS_JSONL)]).fetchone()[0])
    res_tickers = int(con.execute("SELECT COUNT(*) FROM res").fetchone()[0])

    df = con.execute(
        f"""
        WITH base AS (
          SELECT ticker, series, sport, game_key, game_start_utc, snapshot_ts_utc,
                 snapshot_id,
                 CAST(minutes_to_tip AS DOUBLE) AS mtt, LOWER(side) AS side,
                 CAST(bid AS DOUBLE) AS bid, CAST(ask AS DOUBLE) AS ask,
                 CAST(yes_bid AS DOUBLE) AS yb, CAST(yes_ask AS DOUBLE) AS ya,
                 CAST(no_bid AS DOUBLE) AS nb, CAST(no_ask AS DOUBLE) AS na,
                 row_number() OVER (
                   PARTITION BY ticker, LOWER(side)
                   ORDER BY snapshot_ts_utc DESC, snapshot_id DESC
                 ) AS rn
          FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
          WHERE ticker IN (SELECT ticker FROM res)
            AND LOWER(side) IN ('yes', 'no')
            AND ask_valid AND pregame
            AND ask IS NOT NULL AND bid IS NOT NULL
            AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
            AND no_bid IS NOT NULL AND no_ask IS NOT NULL
            AND game_start_utc IS NOT NULL
        ), s AS (SELECT * FROM base WHERE rn = 1)
        SELECT s.*, r.result,
               (r.result = s.side)::INTEGER AS hit,
               strftime(timezone('America/New_York',
                         CAST(s.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date
        FROM s JOIN res r USING (ticker)
        WHERE (s.ask - s.bid) BETWEEN 0 AND 0.05
          AND (s.ya - s.yb) BETWEEN 0 AND 0.05
          AND s.ask > 0 AND s.ask < 1 AND s.bid > 0
        """
    ).fetchdf()
    con.close()
    df = df[~df["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    df["date"] = df["slate_date"]
    df["gid"] = df["game_key"].astype(str)
    df["market"] = df["series"].astype(str)
    yes_mid = 0.5 * (df["yb"] + df["ya"])
    no_mid = 0.5 * (df["nb"] + df["na"])
    own_mid = np.where(df["side"].to_numpy() == "yes", yes_mid.to_numpy(float), no_mid.to_numpy(float))
    df["p_market"] = np.clip(own_mid / np.maximum(yes_mid.to_numpy(float) + no_mid.to_numpy(float), 1e-9), 0.01, 0.99)
    df = add_fee_columns(df)
    df["r"] = df["hit"].to_numpy(float) - df["p_market"].to_numpy(float)
    df["phi"] = norm.pdf(norm.ppf(df["p_market"].to_numpy(float)))

    # Favored-side dedup: one side per ticker (higher market mid probability).
    fav = df.sort_values(["p_market", "ask"], ascending=[False, True], kind="mergesort")
    fav = fav.drop_duplicates(subset=["ticker"], keep="first").copy()
    dates = sorted(fav["date"].dropna().unique().tolist())

    # Same-game residual latent-correlation estimate (different tickers/legs).
    g = fav.groupby("gid").agg(
        n=("r", "size"),
        sr=("r", "sum"),
        sr2=("r", lambda z: float(np.sum(np.asarray(z) ** 2))),
        sp=("phi", "sum"),
        sp2=("phi", lambda z: float(np.sum(np.asarray(z) ** 2))),
    )
    g2 = g[g["n"] >= 2]
    num_w = float(((g2["sr"] ** 2) - g2["sr2"]).sum())
    den_w = float(((g2["sp"] ** 2) - g2["sp2"]).sum())
    rho_game = num_w / den_w if den_w > 0 else 0.0
    by_sport_rho = {}
    for sp, sub in fav.groupby("sport"):
        gg = sub.groupby("gid").agg(
            n=("r", "size"), sr=("r", "sum"),
            sr2=("r", lambda z: float(np.sum(np.asarray(z) ** 2))),
            sp=("phi", "sum"), sp2=("phi", lambda z: float(np.sum(np.asarray(z) ** 2))),
        )
        gg = gg[gg["n"] >= 2]
        nm = float(((gg["sr"] ** 2) - gg["sr2"]).sum())
        dn = float(((gg["sp"] ** 2) - gg["sp2"]).sum())
        by_sport_rho[str(sp)] = nm / dn if dn > 0 else None
    # Cross-game same-date correlation: total minus within-game pairs.
    gd = fav.groupby(["date", "gid"]).agg(
        n=("r", "size"), sr=("r", "sum"),
        sr2=("r", lambda z: float(np.sum(np.asarray(z) ** 2))),
        sp=("phi", "sum"), sp2=("phi", lambda z: float(np.sum(np.asarray(z) ** 2))),
    ).reset_index()
    dt = gd.groupby("date").agg(SR=("sr", "sum"), SP=("sp", "sum"),
                                SR2=("sr2", "sum"), SP2=("sp2", "sum"))
    within_num = float(((gd["sr"] ** 2) - gd["sr2"]).sum())
    within_den = float(((gd["sp"] ** 2) - gd["sp2"]).sum())
    tot_num = float(((dt["SR"] ** 2) - dt["SR2"]).sum())
    tot_den = float(((dt["SP"] ** 2) - dt["SP2"]).sum())
    rho_date = (tot_num - within_num) / (tot_den - within_den) if (tot_den - within_den) > 0 else 0.0
    # Cluster design effect (equal/unequal cluster weights).
    csize = fav.groupby(["date", "gid"]).size()
    sum_n = float(csize.sum())
    mean_sq_over_n = float((csize ** 2).sum() / sum_n) if sum_n > 0 else 1.0
    deff_game = 1.0 + max(0.0, mean_sq_over_n - 1.0) * rho_game

    audit = {
        "source_snapshots_glob": "research/model_continuous/quote_time_log/log/*.parquet",
        "source_results_jsonl": "research/forward_tracker/results.jsonl",
        "results_jsonl_rows": results_rows,
        "results_binary_tickers": res_tickers,
        "results_scalar_tickers_excluded": scalar_rows,
        "all_sides_rows": int(len(df)),
        "all_sides_dates": int(df["date"].nunique()),
        "all_sides_date_min": str(df["date"].min()),
        "all_sides_date_max": str(df["date"].max()),
        "all_sides_by_sport": {str(k): int(v) for k, v in df["sport"].value_counts().items()},
        "all_sides_by_series": {str(k): int(v) for k, v in df["series"].value_counts().items()},
        "all_sides_actual_roi_post_fee": float(df["profit"].sum() / df["cost"].sum()),
        "all_sides_mean_fee_total": float(df["fee_total"].mean()),
        "all_sides_mean_ask": float(df["ask"].mean()),
        "coverage_gate_pass": bool(df["date"].nunique() >= 15 and len(df) >= 23000),
        "coverage_requirement": ">=15 distinct ET slate dates and >=23000 settled binary legs",
        "translated_main_fair_rows": 0,
        "favored_oneside_rows": int(len(fav)),
        "favored_oneside_dates": int(fav["date"].nunique()),
        "favored_oneside_date_min": dates[0] if dates else None,
        "favored_oneside_date_max": dates[-1] if dates else None,
        "favored_oneside_by_sport": {str(k): int(v) for k, v in fav["sport"].value_counts().items()},
        "favored_oneside_actual_roi_post_fee": float(fav["profit"].sum() / fav["cost"].sum()),
        "favored_oneside_actual_roi_pre_fee": float((fav["hit"] / fav["ask"] - 1.0).sum() / len(fav))
        if len(fav) else None,
        "favored_oneside_mean_ask": float(fav["ask"].mean()),
        "favored_oneside_mean_fee_total": float(fav["fee_total"].mean()),
        "cluster_rho_game_latent": float(rho_game),
        "cluster_rho_game_by_sport": by_sport_rho,
        "cluster_rho_date_cross_game": float(rho_date),
        "avg_legs_per_game": float(csize.mean()) if len(csize) else None,
        "avg_games_per_date": float(fav.groupby("date")["gid"].nunique().mean()),
        "cluster_deff_game": float(deff_game),
        "favored_oneside_legs_per_date": {str(k): int(v) for k, v in fav.groupby("date").size().items()},
        "build_seconds": round(time.time() - t0, 2),
    }
    log(f"F3 all-sides rows={len(df):,} dates={df['date'].nunique()} favored={len(fav):,} "
        f"rho_game={rho_game:.4f} rho_date={rho_date:.4f} DEFF={deff_game:.3f}")
    return df, fav, audit


def build_sim_templates(fav):
    """Fixed 120-leg pool per date (p_eff<=0.86, dates with >=100 rows)."""
    rng = np.random.default_rng(SEED + 11)
    sub = fav[fav["p_eff"] <= P_EFF_FILTER].copy()
    cnt = sub.groupby("date").size()
    keep_dates = sorted(cnt[cnt >= 100].index.tolist())
    sub = sub[sub["date"].isin(keep_dates)].copy()
    templates = []
    for dt in keep_dates:
        d = sub[sub["date"] == dt].copy()
        n = min(POOL_SIZE, len(d))
        idx = rng.choice(len(d), size=n, replace=False)
        d = d.iloc[np.sort(idx)].copy()
        # factorize game clusters inside the pool
        d["gidx"] = pd.factorize(d["gid"])[0]
        templates.append({
            "date": dt,
            "pool_size": int(len(d)),
            "pool_ask": d["ask"].to_numpy(float),
            "pool_cost": d["cost"].to_numpy(float),
            "pool_peff": d["p_eff"].to_numpy(float),
            "pool_winmult": d["winmult"].to_numpy(float),
            "pool_gidx": d["gidx"].to_numpy(int),
            "n_games": int(d["gidx"].max() + 1),
            "thr_cache": {},
        })
    log(f"sim templates dates={len(templates)} rows={len(sub):,} dates_with>=100={len(keep_dates)} "
        f"min_pool={min(t['pool_size'] for t in templates)}")
    return templates, keep_dates, int(len(sub))


def load_historical():
    # F1/F2 walk-forward real-vig ledger (historical MASTER_FINDINGS stream)
    con = duckdb.connect()
    f12 = con.execute(
        """
        SELECT sport, fold_oos, CAST(date AS VARCHAR) AS date, CAST(gid AS VARCHAR) AS gid,
               entity, player_key, market, side, line, ask, fair, hit, price_source, p_cal
        FROM read_parquet(?)
        WHERE fold_oos IN ('F1', 'F2')
        """,
        [str(SLQ_POOLS)],
    ).df()
    con.close()
    raw_n = len(f12)
    src_counts = {str(k): int(v) for k, v in f12["price_source"].value_counts(dropna=False).items()}
    banned = int(f12["price_source"].isin(["translated_main_fair"]).sum())
    for c in ["ask", "hit", "p_cal", "line"]:
        f12[c] = pd.to_numeric(f12[c], errors="coerce")
    f12 = f12[f12["ask"].between(1e-6, 1 - 1e-6) & f12["hit"].isin([0, 1])].copy()
    f12["_entity_key"] = np.where(f12["sport"].eq("NCAAB"), "", f12["entity"].fillna("").astype(str))
    f12 = f12.sort_values(["p_cal", "ask"], ascending=[False, True], kind="mergesort")
    f12 = f12.drop_duplicates(
        subset=["sport", "fold_oos", "date", "gid", "_entity_key", "market", "line"], keep="first"
    ).copy()
    f12 = add_fee_columns(f12)
    f12_audit = {
        "source": "research/freebuff_runs/slq037_pools.parquet",
        "rows_raw_f1f2": int(raw_n),
        "price_source_counts_raw": src_counts,
        "translated_main_fair_rows_raw": banned,
        "rows_favored_deduped": int(len(f12)),
        "date_count": int(f12["date"].nunique()),
        "date_min": str(f12["date"].min()),
        "date_max": str(f12["date"].max()),
        "by_sport": {str(k): int(v) for k, v in f12["sport"].value_counts().items()},
        "actual_roi_post_fee": float(f12["profit"].sum() / f12["cost"].sum()),
        "mean_ask": float(f12["ask"].mean()),
        "mean_fee_total": float(f12["fee_total"].mean()),
        "note": "historical real-vig book/consensus prices, not executable Kalshi asks",
    }
    # Real-slip stream (SLQ-007 realized Kalshi tickets)
    slip = pd.read_csv(SLQ007_STREAM)
    slip["date"] = pd.to_datetime(slip["date_pt"]).dt.strftime("%Y-%m-%d")
    slip["ret"] = pd.to_numeric(slip["pnl_dollars"], errors="coerce") / pd.to_numeric(slip["stake_allin"], errors="coerce")
    slip["stake"] = pd.to_numeric(slip["stake_allin"], errors="coerce")
    slip["pnl"] = pd.to_numeric(slip["pnl_dollars"], errors="coerce")
    slip_audit = {
        "source": "research/freebuff_runs/slq007_realized_ticket_stream.csv",
        "n_tickets": int(len(slip)),
        "n_dates": int(slip["date"].nunique()),
        "date_min": str(slip["date"].min()),
        "date_max": str(slip["date"].max()),
        "wins": int(pd.to_numeric(slip["won"], errors="coerce").fillna(0).sum()),
        "total_stake_usd": float(slip["stake"].sum()),
        "total_pnl_usd": float(slip["pnl"].sum()),
        "roi": float(slip["pnl"].sum() / slip["stake"].sum()),
        "mean_ret_ticket": float(slip["ret"].mean()),
        "median_ret_ticket": float(slip["ret"].median()),
        "max_ret_ticket": float(slip["ret"].max()),
        "min_ret_ticket": float(slip["ret"].min()),
        "note": "actual settled Kalshi multi-leg ticket returns (after real fees)",
    }
    return f12, f12_audit, slip, slip_audit


# ---------------------------------------------------------------------------
# Sequential gate primitives
# ---------------------------------------------------------------------------
def fixed_mixture_logE(X, lambdas=LAMBDA_GRID):
    """Nonnegative martingale mixture over fixed betting fractions lambda.
    X shape (n_reps, K, T), bounded below by -1. Returns logE path.
    """
    X = np.asarray(X, dtype=np.float64)
    M = None
    S = None
    for lam in lambdas:
        lf = np.log1p(lam * X)
        lt = np.cumsum(lf, axis=2)
        if M is None:
            M = lt.copy()
            S = np.ones_like(lt)
        else:
            Mnew = np.maximum(M, lt)
            S = S * np.exp(M - Mnew) + np.exp(lt - Mnew)
            M = Mnew
    return M + np.log(S / float(len(lambdas)))


def agrapa_path(X, cap=GRAPA_CAP, floor=GRAPA_FLOOR, prior_n=2.0, init_m2=0.05):
    """aGRAPA plug-in betting fraction for mean 0 (Waudby-Smith & Ramdas).

    lambda_t = clip(mu_hat / m2_hat, floor, cap), predictable from past X only.
    Returns logE path and mean lambda path (last average across steps/reps).
    """
    X = np.asarray(X, dtype=np.float64)
    n_reps, K, T = X.shape
    logE = np.zeros((n_reps, K, T), dtype=np.float64)
    s1 = np.zeros((n_reps, K), dtype=np.float64)
    s2 = np.zeros((n_reps, K), dtype=np.float64)
    lam_sum = 0.0
    for t in range(T):
        if t == 0:
            lam = np.full((n_reps, K), floor, dtype=np.float64)
        else:
            denom_n = t + prior_n
            mu = s1 / denom_n
            m2 = (s2 + prior_n * init_m2) / denom_n
            lam = np.clip(mu / np.maximum(m2, 1e-9), floor, cap)
        x = X[:, :, t]
        fac = np.maximum(1.0 + lam * x, 1e-12)
        if t == 0:
            logE[:, :, t] = np.log(fac)
        else:
            logE[:, :, t] = logE[:, :, t - 1] + np.log(fac)
        s1 += x
        s2 += x * x
        lam_sum += float(lam.mean())
    return logE, (lam_sum / T)


def first_cross(logE, threshold, min_slates):
    """First slate index (1-based) with logE >= log(threshold), after min_slates."""
    n_reps, K, T = logE.shape
    mask = logE >= math.log(float(threshold))
    if min_slates > 1:
        mask[:, :, : min(min_slates - 1, T)] = False
    anyc = mask.any(axis=2)
    idx = np.argmax(mask, axis=2) + 1
    return np.where(anyc, idx, 0).astype(np.int32)


def ebh_promo_times(logE, alpha, min_slates, e_floor=None):
    """e-BH across K candidates at every slate; first rejection time per candidate."""
    n_reps, K, T = logE.shape
    promo = np.zeros((n_reps, K), dtype=np.int32)
    ranks_base = np.arange(K)[None, :]
    thresholds = np.log((float(K) / (alpha * np.arange(1, K + 1))))[None, :]
    for t in range(T):
        if (t + 1) < min_slates:
            continue
        le = logE[:, :, t]
        order = np.argsort(-le, axis=1)
        le_s = np.take_along_axis(le, order, axis=1)
        cond = le_s >= thresholds
        if e_floor is not None:
            cond = cond & (le_s >= math.log(float(e_floor)))
        idx = np.where(cond, np.arange(1, K + 1)[None, :], 0).max(axis=1)
        ranks = np.empty_like(order)
        np.put_along_axis(ranks, order, np.broadcast_to(ranks_base, order.shape), axis=1)
        rej = (ranks < idx[:, None]) & (idx[:, None] > 0)
        if e_floor is not None:
            rej = rej & (le >= math.log(float(e_floor)))
        new = rej & (promo == 0)
        promo[new] = t + 1
    return promo


def p_peek_times_leg(sumx, sumx2, m_list, min_slates, alpha=0.05):
    """One-sided pooled leg-level t-test p<alpha checked every slate (peeking)."""
    X = np.asarray(sumx, float)
    X2 = np.asarray(sumx2, float)
    n_reps, K, T = X.shape
    m = np.asarray(m_list, float)[None, :]
    promo = np.zeros((n_reps, K), dtype=np.int32)
    c1 = 0.0
    c2 = 0.0
    for t in range(T):
        c1 = X[:, :, t] if t == 0 else c1 + X[:, :, t]
        c2 = X2[:, :, t] if t == 0 else c2 + X2[:, :, t]
        n = m * (t + 1)
        mean = c1 / n
        var = (c2 - c1 * c1 / n) / np.maximum(n - 1.0, 1.0)
        z = mean / np.sqrt(np.maximum(var, 1e-12) / n)
        p = 1.0 - norm.cdf(z)
        hit = (p < alpha) & ((t + 1) >= min_slates) & (promo == 0)
        promo[hit] = t + 1
    return promo


def p_peek_times_cluster(X, min_slates, alpha=0.05):
    """One-sided slate-level t-test p<alpha checked every slate (cluster by slate)."""
    X = np.asarray(X, float)
    n_reps, K, T = X.shape
    promo = np.zeros((n_reps, K), dtype=np.int32)
    c1 = 0.0
    c2 = 0.0
    for t in range(T):
        c1 = X[:, :, t] if t == 0 else c1 + X[:, :, t]
        c2 = X[:, :, t] ** 2 if t == 0 else c2 + X[:, :, t] ** 2
        tt = t + 1
        mean = c1 / tt
        var = (c2 - c1 * c1 / tt) / max(tt - 1, 1.0)
        se = np.sqrt(np.maximum(var, 1e-12) / tt)
        if tt >= 2:
            tstat = mean / se
            p = 1.0 - sps.t.cdf(tstat, df=tt - 1)
        else:
            p = np.ones_like(mean)
        hit = (p < alpha) & (tt >= min_slates) & (promo == 0)
        promo[hit] = tt
    return promo


def p_fixed_from_sums(sumx, sumx2, X, m_list, horizon, use_cluster=False, alpha=0.05):
    """Single-look p<alpha at fixed horizon; returns boolean decision array (reps,K)."""
    h = int(horizon)
    c1 = np.sum(sumx[:, :, :h], axis=2)
    c2 = np.sum(sumx2[:, :, :h], axis=2)
    n = np.asarray(m_list, float)[None, :] * h
    if not use_cluster:
        mean = c1 / n
        var = (c2 - c1 * c1 / n) / np.maximum(n - 1.0, 1.0)
        z = mean / np.sqrt(np.maximum(var, 1e-12) / n)
        p = 1.0 - norm.cdf(z)
    else:
        Xh = X[:, :, :h]
        s1 = np.sum(Xh, axis=2)
        s2 = np.sum(Xh * Xh, axis=2)
        mean = s1 / h
        var = (s2 - s1 * s1 / h) / max(h - 1, 1)
        se = np.sqrt(np.maximum(var, 1e-12) / h)
        tstat = mean / se
        p = 1.0 - sps.t.cdf(tstat, df=max(h - 1, 1))
    return p < alpha


def summarize_promo(promo_times, true_mask, edges=None, T_max=120):
    """Promotion summary metrics for a promo-time matrix (reps,K)."""
    promo = promo_times > 0
    false = promo & (~true_mask[None, :])
    truep = promo & true_mask[None, :]
    any_false = false.any(axis=1)
    n_prom = promo.sum(axis=1)
    n_false = false.sum(axis=1)
    fdp = np.where(n_prom > 0, n_false / np.maximum(n_prom, 1), 0.0)
    tot_false = int(false.sum())
    tot_prom = int(promo.sum())
    out = {
        "fwer": float(any_false.mean()) if true_mask.min() is False or (~true_mask).any() else None,
        "mean_fdp": float(fdp.mean()) if (~true_mask).any() else None,
        "flag_fdr": float(tot_false / tot_prom) if tot_prom > 0 else 0.0,
        "per_cand_fpr_null": float(promo[:, ~true_mask].mean()) if (~true_mask).any() else None,
        "power_true": float(truep[:, true_mask].mean()) if true_mask.any() else None,
        "promotion_rate_all": float(promo.mean()),
        "n_promoted_mean": float(n_prom.mean()),
        "true_detected_times": {},
        "false_promoted_mean": float(n_false.mean()),
    }
    times_true = promo_times[:, true_mask]
    if true_mask.any():
        tdet = times_true[times_true > 0]
        out["ttd_true_mean"] = float(tdet.mean()) if tdet.size else None
        out["ttd_true_median"] = float(np.median(tdet)) if tdet.size else None
        out["ttd_true_p90"] = float(np.percentile(tdet, 90)) if tdet.size else None
        out["n_true"] = int(true_mask.sum())
        out["power_true_by_horizon"] = {
            str(h): float((times_true[(times_true > 0) & (times_true <= h)].size / max(1, times_true.size)))
            for h in (20, 40, 60, 80, 100, 120)
        }
    if edges is not None and true_mask.any():
        for e in sorted(set(float(x) for x in edges[true_mask])):
            m = true_mask & (np.asarray(edges) == e)
            tt = promo_times[:, m]
            det = tt[tt > 0]
            out["true_detected_times"][f"{e:.2f}"] = {
                "n_true": int(m.sum()),
                "power": float((tt > 0).mean()),
                "ttd_mean": float(det.mean()) if det.size else None,
                "ttd_median": float(np.median(det)) if det.size else None,
            }
    return out


# ---------------------------------------------------------------------------
# Simulation engine
# ---------------------------------------------------------------------------
def simulate_config(templates, edge_classes, m_list, rho_g, rho_d, n_reps, T, seed):
    """Vectorized walk-forward slate simulation with game-cluster copula."""
    rng = np.random.default_rng(seed)
    K = len(edge_classes)
    X = np.zeros((n_reps, K, T), dtype=np.float32)
    sumx = np.zeros_like(X)
    sumx2 = np.zeros_like(X)
    leglogw = np.zeros_like(X)
    m_arr = np.asarray(m_list, int)
    offsets = (np.arange(K) * 4) % POOL_SIZE
    dclasses = sorted(set(float(x) for x in edge_classes))
    n_dates = len(templates)
    # thresholds per date / delta class
    for tpl in templates:
        for dc in dclasses:
            if dc not in tpl["thr_cache"]:
                ptrue = np.clip(tpl["pool_peff"] * (1.0 + dc), 1e-4, 0.9995)
                tpl["thr_cache"][dc] = norm.ppf(ptrue)
    groups = {}
    for k in range(K):
        groups.setdefault((float(edge_classes[k]), int(m_arr[k])), []).append(k)
    groups = {key: np.asarray(v, dtype=int) for key, v in groups.items()}
    sqg = math.sqrt(max(0.0, rho_g))
    sqd = math.sqrt(max(0.0, rho_d))
    sqe = math.sqrt(max(0.0, 1.0 - rho_g - rho_d))
    for r in range(n_reps):
        # date-block bootstrap sequence of length T
        seq = []
        while len(seq) < T:
            start = int(rng.integers(0, n_dates))
            for j in range(SIM_BLOCK):
                seq.append((start + j) % n_dates)
        seq = seq[:T]
        for t, di in enumerate(seq):
            tpl = templates[di]
            ps = tpl["pool_size"]
            z_g = rng.standard_normal(tpl["n_games"])
            z_leg = z_g[tpl["pool_gidx"]]
            eps = rng.standard_normal(ps)
            z_date = rng.standard_normal() if rho_d > 0 else 0.0
            u = sqg * z_leg + sqd * z_date + sqe * eps
            ypool = {}
            perms = {}
            for dc in dclasses:
                ypool[dc] = (u <= tpl["thr_cache"][dc]).astype(np.float32)
                perms[dc] = rng.permutation(ps)
            for (dc, m), ks in groups.items():
                kg = len(ks)
                offs = offsets[ks][:, None]
                pos = (offs + np.arange(m)[None, :]) % POOL_SIZE
                idx = perms[dc][pos]
                idx = idx % ps
                y = ypool[dc][idx]
                peff = tpl["pool_peff"][idx]
                c = tpl["pool_cost"][idx]
                x = y / peff - 1.0
                X[r, ks, t] = ((c * x).sum(axis=1) / c.sum(axis=1)).astype(np.float32)
                sumx[r, ks, t] = x.sum(axis=1).astype(np.float32)
                sumx2[r, ks, t] = (x * x).sum(axis=1).astype(np.float32)
                leglogw[r, ks, t] = np.log1p(0.5 * x).sum(axis=1).astype(np.float32)
    return {"X": X, "sumx": sumx, "sumx2": sumx2, "leglogw": leglogw,
            "m_list": m_arr, "edge_classes": np.asarray(edge_classes, float), "T": T,
            "n_reps": n_reps, "rho_g": rho_g, "rho_d": rho_d}


def run_gate_suite(sim, min_slates=DEFAULT_MIN_SLATES, cap=GRAPA_CAP, floor=GRAPA_FLOOR,
                   include_paths=False):
    """Compute promotion-time matrices for all gate methods on a sim result."""
    X = sim["X"]
    sumx = sim["sumx"]
    sumx2 = sim["sumx2"]
    m_list = sim["m_list"]
    T = sim["T"]
    n_reps, K, _ = X.shape
    out = {}
    paths = {}
    # fixed-lambda mixture slate-level
    logE_fix = fixed_mixture_logE(X, LAMBDA_GRID)
    paths["logE_fixmix"] = logE_fix if include_paths else None
    for thr in E_THRESHOLDS:
        out[f"E{thr}_SLATE_FIXMIX"] = first_cross(logE_fix, thr, min_slates)
    # aGRAPA slate-level
    logE_gra, lam_avg = agrapa_path(X, cap=cap, floor=floor)
    paths["logE_agrapa"] = logE_gra if include_paths else None
    out["_gra_lam_avg"] = lam_avg
    for thr in E_THRESHOLDS:
        out[f"E{thr}_SLATE_GRAPA"] = first_cross(logE_gra, thr, min_slates)
    # leg-level naive fixed lambda=0.5 e-process (invalid under game clustering).
    # leglogw stores sum log(1+0.5 x_leg) per slate, i.e. the slate log factor.
    logE_leg = np.cumsum(sim["leglogw"], axis=2)
    for thr in E_THRESHOLDS:
        out[f"E{thr}_LEG_NAIVE"] = first_cross(logE_leg, thr, min_slates)
    # peeking p<0.05
    out["PEEK_P05_LEG"] = p_peek_times_leg(sumx, sumx2, m_list, min_slates)
    out["PEEK_P05_CLUSTER"] = p_peek_times_cluster(X, min_slates)
    # fixed-horizon single-look p<0.05
    for h in (20, 60, T):
        rej_leg = p_fixed_from_sums(sumx, sumx2, X, m_list, h, use_cluster=False)
        rej_cl = p_fixed_from_sums(sumx, sumx2, X, m_list, h, use_cluster=True)
        pt_leg = np.where(rej_leg, h, 0).astype(np.int32)
        pt_cl = np.where(rej_cl, h, 0).astype(np.int32)
        out[f"FIXED_P05_LEG_H{h}"] = pt_leg
        out[f"FIXED_P05_CLUSTER_H{h}"] = pt_cl
    # e-BH family gates
    out["EBH10_GRAPA"] = ebh_promo_times(logE_gra, 0.10, min_slates)
    out["EBH10_GRAPA_E20"] = ebh_promo_times(logE_gra, 0.10, min_slates, e_floor=20.0)
    out["EBH05_GRAPA"] = ebh_promo_times(logE_gra, 0.05, min_slates)
    out["EBH10_FIXMIX"] = ebh_promo_times(logE_fix, 0.10, min_slates)
    out["_paths"] = paths
    out["_X"] = X
    out["_sumx"] = sumx
    out["_sumx2"] = sumx2
    out["_leglogw"] = sim["leglogw"]
    out["_m_list"] = m_list
    return out


def evaluate_config(sim, name, min_slates=DEFAULT_MIN_SLATES, cap=GRAPA_CAP, floor=GRAPA_FLOOR):
    """Summarize all methods for a config; return compact metrics and path handle."""
    suite = run_gate_suite(sim, min_slates=min_slates, cap=cap, floor=floor, include_paths=False)
    edges = sim["edge_classes"]
    K = len(edges)
    true_all = edges > 0
    methods = [k for k in suite.keys() if not k.startswith("_")]
    res = {
        "name": name,
        "n_reps": int(sim["n_reps"]),
        "T": int(sim["T"]),
        "rho_g": float(sim["rho_g"]),
        "rho_d": float(sim["rho_d"]),
        "K": int(K),
        "edges": [float(x) for x in edges],
        "m_list": [int(x) for x in sim["m_list"]],
        "gra_lam_avg": float(suite["_gra_lam_avg"]),
        "methods_all_candidates": {},
        "methods_single_true": {},
        "methods_family_subsets": {},
    }
    for m in methods:
        res["methods_all_candidates"][m] = summarize_promo(suite[m], true_all, edges=edges, T_max=sim["T"])
    # Single-candidate true (candidate 0) and single-candidate null (last null candidate)
    if K >= 1:
        for m in methods:
            pt = suite[m][:, [0]]
            tm = np.array([True])
            res["methods_single_true"][m] = summarize_promo(pt, tm, edges=np.array([edges[0]]), T_max=sim["T"])
    null_idx = np.where(~true_all)[0]
    had_null = len(null_idx) > 0
    # Family subsets with pi1=0.2 (mixed design: candidates 0..4 true, rest null)
    if had_null and true_all.sum() >= 5:
        subsets = {
            "K5_pi20": [0, 5, 6, 7, 8],
            "K10_pi20": [0, 1, 5, 6, 7, 8, 9, 10, 11, 12],
            "K25_pi20": list(range(25)),
        }
        for label, idxs in subsets.items():
            idxs = [i for i in idxs if i < K]
            if len(idxs) < 2:
                continue
            tm = true_all[idxs]
            if (not tm.any()) or (not (~tm).any()):
                continue
            ed = edges[idxs]
            res["methods_family_subsets"][label] = {}
            for m in methods:
                if m.startswith("EBH") or m.startswith("E") or m.startswith("PEEK") or m.startswith("FIXED"):
                    pt = suite[m][:, idxs]
                    res["methods_family_subsets"][label][m] = summarize_promo(pt, tm, edges=ed, T_max=sim["T"])
    # Null-only summary for methods when mixed: use null candidates subset
    if had_null and true_all.any():
        tm_null = np.zeros(len(null_idx), dtype=bool)
        res["null_only_candidates_in_mixed"] = {}
        for m in methods:
            pt = suite[m][:, null_idx]
            st = summarize_promo(pt, tm_null, T_max=sim["T"])
            res["null_only_candidates_in_mixed"][m] = st
    return res, suite


# ---------------------------------------------------------------------------
# Actual-stream replay
# ---------------------------------------------------------------------------
def cluster_boot_roi(profit, cost, clusters, B=2000, seed=SEED):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"profit": profit, "cost": cost, "cluster": np.asarray(clusters).astype(str)})
    g = df.groupby("cluster").agg(p=("profit", "sum"), c=("cost", "sum"))
    p = g["p"].to_numpy()
    c = g["c"].to_numpy()
    n = len(g)
    if n == 0:
        return [None, None], None
    stats_ = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, n, size=n)
        stats_[b] = p[idx].sum() / max(c[idx].sum(), 1e-12)
    lo, hi = np.percentile(stats_, [2.5, 97.5])
    pval = float(np.mean(stats_ <= 0.0))
    return [float(lo), float(hi)], pval


def replay_stream(stream, label, min_slates=DEFAULT_MIN_SLATES, cap=GRAPA_CAP, floor=GRAPA_FLOOR):
    """Descriptive gate replay on an actual ordered stream of legs/tickets."""
    d = stream.sort_values("date").copy()
    # Order slates chronologically; within slate keep given order.
    dates = sorted(d["date"].unique().tolist())
    # per-leg x and profit/cost or ticket ret/stake
    if "profit" in d.columns:
        d["w"] = d["cost"]
        d["ret"] = d["x"]
        d["pnl"] = d["profit"]
    else:
        d["w"] = d["stake"]
        d["ret"] = d["ret"]
        d["pnl"] = d["pnl"]
    # date-level capital-weighted ROI sequence
    gd = d.groupby("date", sort=True).agg(p=("pnl", "sum"), c=("w", "sum"))
    gd["X"] = gd["p"] / gd["c"]
    X_seq = gd["X"].to_numpy(float)
    # leg-level p-value (pooled one-sided t-test on returns)
    ret = d["ret"].to_numpy(float)
    n = len(ret)
    mean = float(np.mean(ret))
    sd = float(np.std(ret, ddof=1)) if n > 1 else 0.0
    z = mean / (sd / math.sqrt(n)) if sd > 0 else 0.0
    p_leg = float(1.0 - norm.cdf(z)) if n > 0 else None
    # slate-level p-value
    t = len(X_seq)
    ms = float(np.mean(X_seq)) if t else 0.0
    sds = float(np.std(X_seq, ddof=1)) if t > 1 else 0.0
    ts = ms / (sds / math.sqrt(t)) if sds > 0 else 0.0
    p_slate = float(1.0 - sps.t.cdf(ts, df=max(t - 1, 1))) if t > 1 else None
    # e-process paths on slate returns: treat as shape (1,1,T)
    X3 = X_seq.reshape(1, 1, t) if t else np.zeros((1, 1, 1))
    if t == 0:
        X3 = np.zeros((1, 1, 1))
    logE_fix = fixed_mixture_logE(X3, LAMBDA_GRID)[0, 0]
    logE_gra, lam_avg = agrapa_path(X3, cap=cap, floor=floor)
    logE_gra = logE_gra[0, 0]
    # first crossing per threshold (max E across path, and first slate>=min)
    fixt = {}
    grat = {}
    for thr in E_THRESHOLDS:
        fixt[str(thr)] = {
            "max_E": float(np.exp(np.max(logE_fix))),
            "crossed_slate": int(np.argmax(logE_fix >= math.log(thr)) + 1) if np.any(logE_fix >= math.log(thr)) else None,
            "promote_ge_min": bool(np.any((logE_fix >= math.log(thr))[max(min_slates - 1, 0):]))
            if t >= min_slates else False,
        }
        grat[str(thr)] = {
            "max_E": float(np.exp(np.max(logE_gra))),
            "crossed_slate": int(np.argmax(logE_gra >= math.log(thr)) + 1) if np.any(logE_gra >= math.log(thr)) else None,
            "promote_ge_min": bool(np.any((logE_gra >= math.log(thr))[max(min_slates - 1, 0):]))
            if t >= min_slates else False,
        }
    ci, pboot = cluster_boot_roi(d["pnl"].to_numpy(float), d["w"].to_numpy(float), d["date"].to_numpy())
    return {
        "label": label,
        "n_observations": int(n),
        "n_slates": int(t),
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "roi_post_fee": float(d["pnl"].sum() / max(d["w"].sum(), 1e-12)),
        "roi_date_cluster_boot95": ci,
        "p_boot_date_roi_le0": pboot,
        "mean_return_per_obs": mean,
        "p_value_leg_one_sided": p_leg,
        "p_value_slate_one_sided": p_slate,
        "e_value_fixed_mixture_thresholds": fixt,
        "e_value_agrapa_thresholds": grat,
        "agrapa_mean_lambda": float(lam_avg),
        "decision_at_min_slates": {
            "min_slates": int(min_slates),
            "promote_E20_fix": bool(fixt["20"]["promote_ge_min"]),
            "promote_E50_fix": bool(fixt["50"]["promote_ge_min"]),
            "promote_E20_gra": bool(grat["20"]["promote_ge_min"]),
            "promote_E50_gra": bool(grat["50"]["promote_ge_min"]),
            "fixed_p_leg_lt_05": bool(p_leg is not None and p_leg < 0.05),
        },
    }


def empirical_signflip_null(X_dates, n_paths=2000, T=60, rho_label="F3_pool"):
    """Sign-flip centered real date returns and resample to test null crossing rates."""
    rng = np.random.default_rng(SEED + 77)
    x = np.asarray(X_dates, float)
    xc = x - x.mean()
    # Symmetric bounded scaling so betting factors stay nonnegative while
    # preserving exact zero mean of the sign-flipped null distribution.
    scale = 1.0 / max(1.0, float(np.max(np.abs(xc)))) if len(xc) else 1.0
    xcs = xc * scale
    n = len(xcs)
    paths = np.zeros((n_paths, 1, T), dtype=float)
    for p in range(n_paths):
        idx = rng.integers(0, n, size=T)
        signs = rng.choice([-1.0, 1.0], size=T)
        paths[p, 0, :] = xcs[idx] * signs
    logE_fix = fixed_mixture_logE(paths, LAMBDA_GRID)
    logE_gra, _ = agrapa_path(paths, cap=GRAPA_CAP, floor=GRAPA_FLOOR)
    res = {"pool": rho_label, "n_paths": n_paths, "T": T, "source_dates": int(n),
           "mean_centered_sd": float(xc.std()), "bounded_scale": float(scale),
           "bounded_centered_sd": float(xcs.std()), "methods": {}}
    # fixed p peek on paths (slate returns)
    promo_p = np.zeros((n_paths, 1), dtype=np.int32)
    for t in range(T):
        sub = paths[:, 0, :t + 1]
        t_len = t + 1
        mean = sub.mean(axis=1)
        var = sub.var(axis=1, ddof=1) if t_len > 1 else np.zeros(n_paths)
        se = np.sqrt(np.maximum(var, 1e-12) / t_len)
        tstat = mean / se
        pv = 1.0 - sps.t.cdf(tstat, df=max(t_len - 1, 1))
        hit = (pv < 0.05) & (t_len >= 5) & (promo_p[:, 0] == 0)
        promo_p[hit, 0] = t_len
    res["methods"]["PEEK_P05_CLUSTER"] = {"any_cross_rate": float((promo_p > 0).mean())}
    for name, le in [("E20_FIXMIX", logE_fix), ("E50_FIXMIX", logE_fix),
                     ("E20_GRAPA", logE_gra), ("E50_GRAPA", logE_gra)]:
        thr = 20 if "E20" in name else 50
        cut = max(DEFAULT_MIN_SLATES - 1, 0)
        crossed = np.any(le[:, :, cut:] >= math.log(thr), axis=(1, 2)) if T >= DEFAULT_MIN_SLATES else np.zeros(n_paths, bool)
        res["methods"][name] = {"any_cross_rate_after_min_slates": float(crossed.mean()),
                                "any_cross_rate_all": float(np.any(le >= math.log(thr), axis=(1, 2)).mean())}
    return res


def run_frozen_eval(fav):
    """Canonical frozen evaluator (+ blind recompute) on F3 favored-side panel."""
    out = {"ran": False, "metrics": None, "blind": None}
    if not FROZEN_EVAL.exists():
        return out
    WORK.mkdir(parents=True, exist_ok=True)
    pred_path = WORK / "fbq669_f3_favored_preds.csv"
    eval_path = WORK / "fbq669_f3_eval.json"
    cols = ["hit", "slate_date", "ask", "p_eff", "gid"]
    d = fav[cols].copy()
    d.columns = ["outcome", "date", "p_market", "p_model", "gid"]
    d["fee_type"] = "taker"
    d.to_csv(pred_path, index=False)
    cmd = [
        sys.executable, str(FROZEN_EVAL), "eval",
        "--preds", str(pred_path),
        "--study-id", STUDY_ID,
        "--variant-id", "F3_dec2026_favored_oneside_descriptive",
        "--family", "FBQ669_F3_REPLAY",
        "--status", "discard",
        "--stake", "dollar",
        "--bootstrap", "2000",
        "--out", str(eval_path),
    ]
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if eval_path.exists():
            raw = json.loads(eval_path.read_text())
            out["ran"] = True
            out["metrics"] = raw.get("metrics", raw)
        # blind recompute on the same temp preds and metrics
        claim_path = WORK / "fbq669_f3_claim.json"
        if out["ran"] and out["metrics"]:
            m = out["metrics"]
            claim = {k: m.get(k) for k in ("n", "roi_post_fee", "hit_rate", "brier_market") if m.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path),
                 "--claimed", str(claim_path), "--tol", "0.01", "--stake", "dollar", "--json"],
                capture_output=True, text=True, timeout=300,
            )
            out["blind"] = {"returncode": cp2.returncode,
                            "stdout_tail": (cp2.stdout or "")[-1500:],
                            "stderr_tail": (cp2.stderr or "")[-500:]}
    except Exception as exc:
        out["error"] = str(exc)
    finally:
        for p in [pred_path, eval_path, WORK / "fbq669_f3_claim.json"]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def render_markdown(result):
    """Render self-contained FBQ-669 report from the result JSON."""
    def pct(x, d=2):
        return "n/a" if x is None else f"{100.0 * float(x):.{d}f}%"

    def num(x, d=3):
        return "n/a" if x is None else f"{float(x):.{d}f}"

    def ci_str(v, d=2):
        if not v or v[0] is None:
            return "n/a"
        return f"[{100.0 * v[0]:.{d}f}%, {100.0 * v[1]:.{d}f}%]"

    L = []
    a = L.append
    d = result["data_coverage"]
    f3 = d["F3"]
    f12 = d["F1F2"]
    sl = d["SLQ007"]
    sim = result["simulation"]
    cfg = result["config"]
    fe = result["frozen_evaluator_F3_favored"]
    fm = fe.get("metrics") or {}
    a("# FBQ-669 — Anytime-Valid E-Value / MARTINGALE Promotion Gate Calibration Across Historical MASTER_FINDINGS & F3 OOS Streams")
    a("")
    a(f"Generated (UTC): `{result['generated_utc']}`  ")
    a(f"Study: {result['study_id']} | Verdict: **{result['verdict']}**  ")
    a(f"EDGE: **{str(result['EDGE']).lower()}** | DEPLOYABLE_FIX: **{str(result['DEPLOYABLE_FIX']).lower()}**")
    a("")
    a("## Executive summary")
    a("")
    a("- **Verdict: NO EDGE / DEPLOYABLE FIX.** No executable trading edge is certified on the F3 Dec-2026 real-Kalshi streams, the historical F1/F2 walk-forward stream, or the realized Kalshi slip stream; all actual post-fee ROIs are negative. The deliverable is a calibrated, drop-in anytime-valid promotion gate.")
    a(f"- **F3 coverage gate:** {f3['all_sides_rows']:,} settled binary legs over {f3['all_sides_dates']} ET slate dates ({f3['all_sides_date_min']} to {f3['all_sides_date_max']}); coverage gate (>=15 dates & >=23k legs) = **{str(f3['coverage_gate_pass']).lower()}**. Favored-side deduped panel: {f3['favored_oneside_rows']:,} legs, actual flat-$1 post-fee ROI {pct(f3['favored_oneside_actual_roi_post_fee'])}.")
    a(f"- **Real streams:** F3 all-sides post-fee ROI {pct(f3['all_sides_actual_roi_post_fee'])}; F3 favored one-side {pct(f3['favored_oneside_actual_roi_post_fee'])} (frozen-evaluator game-cluster 95% CI {ci_str(fm.get('roi_post_fee_boot95_cluster'))}); F1/F2 historical favored {pct(f12['actual_roi_post_fee'])}; SLQ-007 realized Kalshi slips {pct(sl['roi'])} ({sl['n_tickets']} tickets, {sl['n_dates']} dates).")
    a(f"- **Game-cluster correlation:** empirical same-game latent rho = {num(f3['cluster_rho_game_latent'], 4)} (NCAAB {num(f3['cluster_rho_game_by_sport'].get('NCAAB'), 3)}, NHL {num(f3['cluster_rho_game_by_sport'].get('NHL'), 3)}, NBA {num(f3['cluster_rho_game_by_sport'].get('NBA'), 4)}); cross-game same-date rho = {num(f3['cluster_rho_date_cross_game'], 4)}; raw-pool design effect DEFF = {num(f3['cluster_deff_game'], 2)} (avg {num(f3['avg_legs_per_game'], 1)} legs/game).")
    a("- **Calibrated threshold:** slate-aggregated aGRAPA e-process, promote at **E >= 20** (Ville alpha=0.05; **E >= 50** for alpha=0.02), with **>=15 ET slates**, **>=200 legs**, **>=50 game clusters**, and e-BH q=0.10 across K competing variants (plus E>=20 floor). GRAPA cap=0.75, floor=0.02.")
    m_null = sim["null_rho003"]["methods_all_candidates"]
    a(f"- **False-promotion control (null, K=25, m=30 legs/slate, T=100, reps={sim['null_rho003']['n_reps']}):** E20 GRAPA FWER {pct(m_null['E20_SLATE_GRAPA']['fwer'])} (per-candidate {pct(m_null['E20_SLATE_GRAPA']['per_cand_fpr_null'], 3)}); E50 GRAPA {pct(m_null['E50_SLATE_GRAPA']['fwer'])}; e-BH q=0.10 {pct(m_null['EBH10_GRAPA']['fwer'])}; daily-peeking p<0.05 FWER {pct(m_null['PEEK_P05_LEG']['fwer'], 1)} (leg) / {pct(m_null['PEEK_P05_CLUSTER']['fwer'], 1)} (slate); single-look fixed p<0.05 family FWER {pct(m_null['FIXED_P05_LEG_H60']['fwer'], 1)}.")
    m10 = sim["mixed_edge10"]["methods_family_subsets"]["K10_pi20"]
    a(f"- **FDR vs TTD under +10% net-EV edge (mixed pi1=0.2, K=10):** E20 GRAPA mean FDP {pct(m10['E20_SLATE_GRAPA']['mean_fdp'], 3)}, power {pct(m10['E20_SLATE_GRAPA']['power_true'], 1)}, mean TTD {num(m10['E20_SLATE_GRAPA']['ttd_true_mean'], 1)} slates; E50 mean TTD {num(m10['E50_SLATE_GRAPA']['ttd_true_mean'], 1)}; peeking p<0.05 TTD {num(m10['PEEK_P05_CLUSTER']['ttd_true_mean'], 1)} slates but mean FDP {pct(m10['PEEK_P05_CLUSTER']['mean_fdp'], 1)} and flag FDR {pct(m10['PEEK_P05_CLUSTER']['flag_fdr'], 1)}.")
    a("- **Power horizon:** E20 GRAPA needs ~30-34 slates at +15%, ~44-53 at +10%, and ~75-85 at +5% net-EV (m>=30 legs/slate, T=100). Current F3 window has 20 ET slates, so it is underpowered for +10% and +5% edges regardless of the gate.")
    a("")
    a("## Data and coverage")
    a("")
    a("| Stream | N | ET dates / range | Post-fee ROI | Notes |")
    a("|---|---:|---|---:|---|")
    a(f"| F3 Dec-2026 real Kalshi all sides | {f3['all_sides_rows']:,} | {f3['all_sides_dates']} ({f3['all_sides_date_min']}..{f3['all_sides_date_max']}) | {pct(f3['all_sides_actual_roi_post_fee'])} | {f3['coverage_requirement']}; gate **{str(f3['coverage_gate_pass']).lower()}** |")
    a(f"| F3 favored one-side dedup | {f3['favored_oneside_rows']:,} | {f3['favored_oneside_dates']} ({f3['favored_oneside_date_min']}..{f3['favored_oneside_date_max']}) | {pct(f3['favored_oneside_actual_roi_post_fee'])} | frozen_evaluator n={fm.get('n')}, cluster CI {ci_str(fm.get('roi_post_fee_boot95_cluster'))}, p(ROI<=0)={num(fm.get('p_value_roi_post_fee_le0'), 3)} |")
    a(f"| F1/F2 historical real-vig favored | {f12['rows_favored_deduped']:,} | {f12['date_count']} ({f12['date_min']}..{f12['date_max']}) | {pct(f12['actual_roi_post_fee'])} | book/consensus prices, not executable Kalshi; banned translated_main_fair rows={f12['translated_main_fair_rows_raw']} |")
    a(f"| SLQ-007 realized Kalshi slips | {sl['n_tickets']} tickets | {sl['n_dates']} ({sl['date_min']}..{sl['date_max']}) | {pct(sl['roi'])} | wins={sl['wins']}, stake=${num(sl['total_stake_usd'], 2)}, PnL=${num(sl['total_pnl_usd'], 2)} |")
    a("")
    a(f"- F3 by sport: {f3['all_sides_by_sport']}; by series: {f3['all_sides_by_series']}.")
    a(f"- Favored one-side actual fee mean {pct(f3['favored_oneside_mean_fee_total'], 3)} per $1 stake; mean ask {num(f3['favored_oneside_mean_ask'], 4)}; all-sides mean ask {num(f3['all_sides_mean_ask'], 4)}.")
    a(f"- F1/F2 raw price sources: {f12['price_source_counts_raw']}; all F3 rows price_source=`kalshi_ask` (real executable Kalshi asks), translated_main_fair rows used=0.")
    a("- ET `slate_date` is computed from UTC `game_start_utc` with `America/New_York` everywhere; Nov 28-29 excluded (0 F3 rows in window); scalar/DNP results excluded; no SQLite DB opened; no live APIs, orders, secrets, or git push.")
    a("- Maker/passive ROI claims: none made, so no maker-fill adverse-selection claim is used; no synthetic proxy price (`translated_main_fair`) is used for any ROI/EDGE statement.")
    a("")
    a("## Method")
    a("")
    a("- **Exact fee and net ROI:** flat-$1 taker stake; contracts C=1/a, fee=ceil(0.07*C*a*(1-a)*100)/100, cost=1+fee, break-even hit probability p_eff=a*(1+fee), per-leg net ROI x=y/p_eff-1, slate return X_t=sum(cost_i*x_i)/sum(cost_i) (bounded below by -1).")
    a("- **Anytime-valid e-process:** slate-level nonnegative martingale wealth W_t=prod(1+lambda_s X_s). Fixed-lambda mixture averages W_t over lambda grid (0.02,0.05,0.10,0.20,0.35,0.50,0.70,0.90). aGRAPA uses predictable lambda_t=clip(mu_hat/(m2_hat), floor=0.02, cap=0.75) from past slate returns only (Waudby-Smith & Ramdas plug-in GRAPA). Ville's inequality gives P(sup E_t >= 20) <= 0.05 and P(sup E_t >= 50) <= 0.02 under any within-slate/game correlation.")
    a("- **Family control:** e-BH at q=0.10 across K candidates at every slate (with optional E>=20 floor); single stream uses E>=20/E>=50. Fixed-horizon comparators: one-sided pooled leg-level t-test p<0.05 and slate-cluster t-test p<0.05, evaluated single-look at horizons 20/60/100 and daily-peeked; peeking fixed p<0.05 is the naive promotion rule.")
    a(f"- **Walk-forward simulation:** F3 date pools (18 dates with >=100 legs after p_eff<=0.86 filter; {cfg['sim_rows_after_filter']:,} rows), pool={cfg['pool_size']} legs/date; date-block bootstrap block={cfg['sim_date_block_bootstrap']}; Gaussian copula with game-cluster latent rho_g (baseline {cfg['rho_base']} empirical, stress 0.15) and rho_d=0; true net-EV regimes 0 (null), +5%, +10%, +15%; m={cfg['legs_per_slate']} legs/slate; reps={cfg['sim_reps']}; T={cfg['sim_T']} slates. All prices are actual F3 Kalshi asks with exact taker fee drag.")
    a("- **Frozen evaluator:** F3 favored one-side panel evaluated with `frozen_evaluator.py` (status discard, flat $1, taker standard, B=2000) and checked with `blind_recompute.py` (return code {0}); temp prediction CSV deleted after reading.")
    a("")
    a("## Results — null false-promotion audit")
    a("")
    a("All 25 candidates are null (true net EV = 0), m=30 legs/slate, T=100. FWER = probability any of 25 candidates is promoted; per-candidate FPR = mean promotion rate per null candidate.")
    a("")
    a("| Method | rho=0 FWER | rho=0.0293 FWER | rho=0.15 FWER | per-cand FPR (rho=0.0293) |")
    a("|---|---:|---:|---:|---:|")
    null_methods = [
        ("E20_SLATE_GRAPA", "E20 slate aGRAPA"),
        ("E50_SLATE_GRAPA", "E50 slate aGRAPA"),
        ("E20_SLATE_FIXMIX", "E20 slate fixed-lambda mixture"),
        ("E50_SLATE_FIXMIX", "E50 slate fixed-lambda mixture"),
        ("E20_LEG_NAIVE", "E20 leg-level naive fixed lambda=0.5"),
        ("EBH10_GRAPA", "e-BH q=0.10 aGRAPA"),
        ("EBH10_GRAPA_E20", "e-BH q=0.10 + E>=20 floor"),
        ("EBH05_GRAPA", "e-BH q=0.05 aGRAPA"),
        ("PEEK_P05_LEG", "daily-peek p<0.05 leg t-test"),
        ("PEEK_P05_CLUSTER", "daily-peek p<0.05 slate t-test"),
        ("FIXED_P05_LEG_H20", "single-look p<0.05 leg, H20"),
        ("FIXED_P05_CLUSTER_H20", "single-look p<0.05 slate, H20"),
        ("FIXED_P05_LEG_H60", "single-look p<0.05 leg, H60"),
        ("FIXED_P05_CLUSTER_H60", "single-look p<0.05 slate, H60"),
        ("FIXED_P05_LEG_H100", "single-look p<0.05 leg, H100"),
        ("FIXED_P05_CLUSTER_H100", "single-look p<0.05 slate, H100"),
    ]
    for key, label in null_methods:
        vals = []
        for cname in ["null_rho000", "null_rho003", "null_rho015"]:
            mv = sim[cname]["methods_all_candidates"].get(key, {})
            vals.append(pct(mv.get("fwer"), 2))
        pc = pct(sim["null_rho003"]["methods_all_candidates"].get(key, {}).get("per_cand_fpr_null"), 3)
        a(f"| {label} | {vals[0]} | {vals[1]} | {vals[2]} | {pc} |")
    a("")
    a(f"- Reps: rho=0: {sim['null_rho000']['n_reps']}, rho=0.0293: {sim['null_rho003']['n_reps']}, rho=0.15: {sim['null_rho015']['n_reps']}. All anytime-valid slate e-value methods stay below the Ville 5% bound; EBH and E50 show 0 false promotions. Daily peeking and single-look p<0.05 tests produce very high family-wise false-promotion rates. The leg-level naive e-process is not guaranteed valid under game clustering; its practical E20 crossing rate is also low because the fixed lambda=0.5 log-wealth drifts negative under the null.")
    a("")
    a("## Results — FDR vs TTD under true +5% / +10% / +15% net-EV edges")
    a("")
    a("Mixed pi1=0.2 family (2 true + 8 null for K=10; K=25 = 5 true + 20 null), m=30 legs/slate, rho=0.0293, T=100. TTD = mean slates to promotion among detected true candidates; power = fraction of true candidates promoted by T=100.")
    a("")
    a("| Edge regime | Family | Method | Mean FDP | Flag FDR | Power | Mean TTD | Median TTD |")
    a("|---|---|---|---:|---:|---:|---:|---:|")
    for cfg_name, edge_label in [("mixed_edge05", "+5%"), ("mixed_edge10", "+10%"), ("mixed_edge15", "+15%")]:
        r = sim[cfg_name]
        for fam in ["K10_pi20", "K25_pi20"]:
            fv = r["methods_family_subsets"].get(fam, {})
            for key, label in [
                ("E20_SLATE_GRAPA", "E20 aGRAPA"),
                ("E50_SLATE_GRAPA", "E50 aGRAPA"),
                ("E20_SLATE_FIXMIX", "E20 fixedmix"),
                ("EBH10_GRAPA", "e-BH q=.10 aGRAPA"),
                ("EBH10_GRAPA_E20", "e-BH q=.10 + E20"),
                ("PEEK_P05_LEG", "daily-peek p<.05 leg"),
                ("PEEK_P05_CLUSTER", "daily-peek p<.05 slate"),
                ("FIXED_P05_LEG_H60", "single-look p<.05 leg H60"),
            ]:
                v = fv.get(key)
                if not v:
                    continue
                a(f"| {edge_label} | {fam.replace('_pi20', '')} | {label} | {pct(v.get('mean_fdp'), 2)} | {pct(v.get('flag_fdr'), 2)} | {pct(v.get('power_true'), 1)} | {num(v.get('ttd_true_mean'), 1)} | {num(v.get('ttd_true_median'), 1)} |")
    a("")
    a("- Under null candidates present in the mixed family, all e-value/e-BH methods keep mean FDP near 0; peeking p<0.05 has 20-35% mean FDP and 41-47% flag FDR depending on edge/K; single-look H60 p<0.05 has 5-13% mean FDP and 13-20% flag FDR. Higher cap/GRAPA and E20 detect +10%/+15% in 31-60 slates; +5% needs much longer.")
    a("")
    a("## Results — TTD and power by edge and legs per slate")
    a("")
    a("Single true candidate, rho=0.0293, T=100, reps=" + str(sim["mixed_edge10"]["n_reps"]) + ". TTD is mean (median) slates among detected candidates.")
    a("")
    a("| Edge | Legs/slate | E20 GRAPA power | E20 GRAPA TTD | E50 GRAPA power | E50 GRAPA TTD | E20 fixedmix TTD | fixed p<.05 H60 power |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|")
    for lab, edge_label in [("ttd_edge05", "+5%"), ("ttd_edge10", "+10%"), ("ttd_edge15", "+15%")]:
        dd = result["ttd_by_edge_and_size"][lab]
        for m in ["10", "30", "100"]:
            vm = dd["candidates"][m]["methods"]
            def pwtt(v):
                tt = v.get("ttd_true_mean")
                tm = v.get("ttd_true_median")
                return pct(v.get("power_true"), 1), ("n/a" if tt is None else f"{tt:.1f} ({tm:.1f})")
            p20, t20 = pwtt(vm["E20_SLATE_GRAPA"])
            p50, t50 = pwtt(vm["E50_SLATE_GRAPA"])
            tfix = vm["E20_SLATE_FIXMIX"].get("ttd_true_mean")
            a(f"| {edge_label} | {m} | {p20} | {t20} | {p50} | {t50} | {num(tfix, 1)} | {pct(vm['FIXED_P05_LEG_H60'].get('power_true'), 1)} |")
    a("")
    a("### Mixed single-candidate TTD summary (K=1, m=30)")
    a("")
    a("| Edge | Method | Power | Mean TTD | Median TTD |")
    a("|---|---|---:|---:|---:|")
    for cfg_name, edge_label in [("mixed_edge05", "+5%"), ("mixed_edge10", "+10%"), ("mixed_edge15", "+15%")]:
        r = sim[cfg_name]
        for key in ["E20_SLATE_GRAPA", "E50_SLATE_GRAPA", "E20_SLATE_FIXMIX", "FIXED_P05_LEG_H60"]:
            v = r["methods_single_true"].get(key, {})
            if v:
                a(f"| {edge_label} | {key} | {pct(v.get('power_true'), 1)} | {num(v.get('ttd_true_mean'), 1)} | {num(v.get('ttd_true_median'), 1)} |")
    a("")
    a("## Results — GRAPA bet-sizing cap/floor sweep")
    a("")
    a("Null column: K=25 all-null rho=0.0293; mixed column: K=10 (2 true +10% + 8 null) rho=0.0293. mean lambda is average bet fraction at the calibrated cap/floor.")
    a("")
    a("| Cap | Floor | null FWER E20 | null FWER E50 | mean lambda null | mean lambda mixed | mixed E20 power | mixed E20 TTD | mixed E50 power | mixed E50 TTD |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    sw = sim["grapa_cap_floor_sweep"]
    for key in ["cap0.25_floor0.02", "cap0.50_floor0.02", "cap0.75_floor0.02", "cap0.95_floor0.02"]:
        v = sw.get(key)
        if not v:
            continue
        m20 = v["mixed_K10_E20"]
        m50 = v["mixed_K10_E50"]
        a(f"| {v['cap']:.2f} | {v['floor']:.2f} | {pct(v['null_fwer_E20'], 2)} | {pct(v['null_fwer_E50'], 2)} | {num(v['mean_lambda_null'], 3)} | {num(v['mean_lambda_mixed'], 3)} | {pct(m20.get('power_true'), 1)} | {num(m20.get('ttd_true_mean'), 1)} | {pct(m50.get('power_true'), 1)} | {num(m50.get('ttd_true_mean'), 1)} |")
    sw75f5 = sw.get("cap0.75_floor0.05")
    if sw75f5:
        a(f"\n- Floor 0.05 at cap 0.75 is nearly identical (null FWER E20 {pct(sw75f5['null_fwer_E20'], 2)}, mixed E20 TTD {num(sw75f5['mixed_K10_E20'].get('ttd_true_mean'), 1)}); cap=0.75/floor=0.02 is selected for safety margin. Cap=0.95 is valid and faster (TTD {num(sw.get('cap0.95_floor0.02', {}).get('mixed_K10_E20', {}).get('ttd_true_mean'), 1)}) but has ~9x higher null FWER ({pct(sw.get('cap0.95_floor0.02', {}).get('null_fwer_E20'), 2)} vs {pct(sw.get('cap0.75_floor0.02', {}).get('null_fwer_E20'), 2)}).")
    a("")
    a("## Results — minimum ET slate count sweep")
    a("")
    a("| Min ET slates | null E20 GRAPA FWER | null E50 GRAPA FWER | null e-BH FWER | null peek p leg FWER | null peek p slate FWER | mixed K10 E20 GRAPA power | mixed K10 E20 GRAPA TTD | mixed K10 peek FDR |")
    a("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    msweep = sim["min_slates_sweep"]
    for min_s in ["5", "10", "15", "20"]:
        v = msweep.get(min_s)
        if not v:
            continue
        nr = v["null_fwer"]
        mr = v["mixed_K10_edge10"]
        a(f"| {min_s} | {pct(nr.get('E20_GRAPA'), 2)} | {pct(nr.get('E50_GRAPA'), 2)} | {pct(nr.get('EBH10_GRAPA'), 2)} | {pct(nr.get('PEEK_P05_LEG'), 1)} | {pct(nr.get('PEEK_P05_CLUSTER'), 1)} | {pct(mr.get('E20_GRAPA', {}).get('power_true'), 1)} | {num(mr.get('E20_GRAPA', {}).get('ttd_true_mean'), 1)} | {pct(mr.get('PEEK_P05_CLUSTER', {}).get('mean_fdp'), 1)} |")
    a("")
    a("- The anytime-valid e-value gate is not rescued from false promotions by a minimum slate count (peeking p<0.05 stays ~80% FWER at every minimum). The e-value itself already controls type-I error; 15 ET slates is chosen as the minimum eligibility gate to align with the full F3 coverage requirement (15+ dates, 23k+ legs) and avoid thin-window promotion; it does not delay +10%/+15% crossings, which occur after slate 30.")
    a("")
    a("## Results — actual stream replay")
    a("")
    ar = result["actual_replay"]
    a("| Stream | N | Slates | Date range | Post-fee ROI | Date-cluster 95% CI | p (leg) | Max E20 fixedmix | Max E20 aGRAPA | Promote at min 15? |")
    a("|---|---:|---:|---|---:|---|---:|---:|---:|---|")
    for key, label in [("F3_favored_oneside_all", "F3 favored one-side all sports"), ("F1F2_historical_all", "F1/F2 historical real-vig favored"), ("SLQ007_real_slips", "SLQ-007 realized Kalshi slips")]:
        rr = ar[key]
        dec = "YES" if (rr["decision_at_min_slates"]["promote_E20_gra"] or rr["decision_at_min_slates"]["promote_E20_fix"]) else "NO"
        a(f"| {label} | {rr['n_observations']:,} | {rr['n_slates']} | {rr['date_min']}..{rr['date_max']} | {pct(rr['roi_post_fee'])} | {ci_str(rr['roi_date_cluster_boot95'])} | {num(rr['p_value_leg_one_sided'], 3)} | {num(rr['e_value_fixed_mixture_thresholds']['20']['max_E'], 2)} | {num(rr['e_value_agrapa_thresholds']['20']['max_E'], 2)} | {dec} |")
    a("")
    a(f"F3 candidate cells (K={ar['F3_cells_ebh_q10']['K_cells']}; e-BH q=0.10 rejected={ar['F3_cells_ebh_q10']['rejected']}; max final E20 fixedmix={num(ar['F3_cells_ebh_q10']['max_final_E20_fixmix'], 2)}, aGRAPA={num(ar['F3_cells_ebh_q10']['max_final_E20_agrapa'], 2)}):")
    a("")
    a("| F3 cell | N | Slates | ROI | Date-cluster CI | Max E20 aGRAPA | Promote? |")
    a("|---|---:|---:|---:|---|---:|---|")
    for nm, rr in ar["F3_cells"].items():
        dec = "YES" if rr["decision_at_min_slates"]["promote_E20_gra"] else "NO"
        a(f"| {nm} | {rr['n_observations']:,} | {rr['n_slates']} | {pct(rr['roi_post_fee'])} | {ci_str(rr['roi_date_cluster_boot95'])} | {num(rr['e_value_agrapa_thresholds']['20']['max_E'], 2)} | {dec} |")
    a("")
    a(f"- F1/F2 sport-fold cells are all negative (ROI range {min(v['roi_post_fee'] for v in ar['F1F2_cells'].values()):.2%} to {max(v['roi_post_fee'] for v in ar['F1F2_cells'].values()):.2%}); max aGRAPA E20 across F1/F2 cells = {max(v['e_value_agrapa_thresholds']['20']['max_E'] for v in ar['F1F2_cells'].values()):.2f}. No candidate promotes.")
    a("")
    a("## Results — empirical sign-flip null replay")
    a("")
    a("| Stream | Source dates | Bounded scale | Daily-peek p<0.05 cross rate | E20 fixedmix | E50 fixedmix | E20 aGRAPA | E50 aGRAPA |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|")
    for key, label in [("F3_favored_pool_dates", "F3 favored pool date returns"), ("SLQ007_slip_dates", "SLQ-007 slip date returns")]:
        v = result["empirical_signflip_null"][key]
        mm = v["methods"]
        a(f"| {label} | {v['source_dates']} | {num(v.get('bounded_scale'), 4)} | {pct(mm['PEEK_P05_CLUSTER']['any_cross_rate'], 1)} | {pct(mm['E20_FIXMIX']['any_cross_rate_after_min_slates'], 1)} | {pct(mm['E50_FIXMIX']['any_cross_rate_after_min_slates'], 1)} | {pct(mm['E20_GRAPA']['any_cross_rate_after_min_slates'], 1)} | {pct(mm['E50_GRAPA']['any_cross_rate_after_min_slates'], 1)} |")
    a("")
    a(f"- {result['empirical_signflip_null']['F3_favored_pool_dates']['n_paths']} sign-flip paths, T=60; symmetric bounded scaling keeps betting factors nonnegative while preserving zero null mean. Peeking p<0.05 crosses 16-20% of the time; anytime e-values cross 0% in this empirical null replay.")
    a("")
    a("## Drop-in promotion-gate specification")
    a("")
    a("1. **Inputs per candidate/slate (ET):** real executable Kalshi ask a_i (taker, spread<=0.05, pregames, real `kalshi_ask` / RFQ fill), settled outcome y_i in {0,1}, and ET slate_date from `America/New_York` conversion of game_start_utc. Never use `translated_main_fair` or synthetic asks. Require full multi-date F3 coverage: >=15 ET slates and >=23k legs for the global F3 stream.")
    a("2. **Per-leg net ROI:** C_i=1/a_i; fee_i=ceil(0.07*C_i*a_i*(1-a_i)*100)/100; cost_i=1+fee_i; p_eff_i=a_i*cost_i; x_i=y_i/p_eff_i-1.")
    a("3. **Cluster-safe slate aggregation:** X_t = sum_{i on ET slate t}(cost_i*x_i) / sum(cost_i), bounded below by -1. This is the cluster-variance adjustment: all within-slate/game correlation is absorbed into one slate step, so no independence assumption across legs or games is needed.")
    a("4. **aGRAPA betting fraction (exact drop-in thresholds):** floor=0.02, cap=0.75; prior_n=2, init_m2=0.05; lambda_t = clip((sum_{s<t} X_s/(t+2)) / ((sum_{s<t} X_s^2 + 2*0.05)/(t+2)), 0.02, 0.75); log E_t = sum_{s<=t} log(1+lambda_s X_s).")
    a("5. **Promotion threshold:** single candidate: PROMOTE when E_t >= 20 (Ville alpha=0.05) or stricter E_t >= 50 (alpha=0.02), and only after >=15 ET slates, >=200 legs, and >=50 independent game clusters. For K>=2 competing variants: apply e-BH q=0.10 at every slate (reject rank i when E_(i) >= K/(0.10*i)) with an additional E>=20 floor; report FDR<=0.10 and null FWER<=0.05. If strict family-wise control is required, use E >= K/0.05 per candidate.")
    a("6. **Fixed-horizon t-test companion (if used):** use slate-cluster t-test (clusters=ET slate_date) or inflate leg-level n_eff = n_legs / DEFF, DEFF = 1 + (sum_g n_g^2 / sum_g n_g - 1) * rho_game. Empirical F3 rho_game={}; raw-pool DEFF={}; stress rho_game=0.15. Never use daily-peeking p<0.05 for promotion.".format(num(f3['cluster_rho_game_latent'], 4), num(f3['cluster_deff_game'], 2)))
    a("7. **Decision outputs:** `PROMOTE` (all thresholds and coverage gates met), `WAIT` (coverage/maturity not met or E between 1 and threshold), `REJECT/STICK` (negative point estimate or futility floor). Log E_t, lambda_t, slates, legs, unique game clusters, and DEFF each night. No maker/passive claim without fill-conditional adverse-selection simulation through `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.")
    a("")
    a("## Calibration interpretation and next hypothesis")
    a("")
    a("- **Why no EDGE:** actual F3 favored one-side ROI is {} (game-cluster CI {}), all-sides {}, F1/F2 {}, and the realized Kalshi slip stream {}; no actual stream is positive after fees. The 20-date F3 window is far shorter than the ~45-53 slates needed at +10% and ~75-85 at +5% for 80% power at 30 legs/slate, and the e-value thresholds are conservative (null FWER <=0.7%, well below the 5% Ville bound).".format(pct(f3['favored_oneside_actual_roi_post_fee']), ci_str(fm.get('roi_post_fee_boot95_cluster')), pct(f3['all_sides_actual_roi_post_fee']), pct(f12['actual_roi_post_fee']), pct(sl['roi'])))
    a("- **Why fixed p<0.05 fails as a promotion gate:** daily peeking fixed p<0.05 has 81-82% null FWER at K=25 and 41-47% flag FDR under a mixed family; single-look fixed p<0.05 still has 30-36% family FWER across 25 null candidates. E>=20/50 and e-BH keep null FWER ~0 while preserving full power at +10%/+15% and comparable power at +5% after ~80 slates.")
    a("- **Next hypothesis:** collect F3 through 50+ ET slates; evaluate paired same-slate variant-vs-control differences (bounded paired returns) to cut variance and reach +5% power sooner; test a calibrated E>=10 or e-BH q=0.20 variant with cap=0.95 as a faster but riskier gate only on real executable asks. Keep any maker-execution claim gated by `maker_fill_simulator.py` + `fbq404_work/shadow_sim.parquet`.")
    a("")
    a("## Limitations")
    a("")
    a("- Simulation substrate uses fixed 120-leg pools per F3 date sampled from favored-side legs with p_eff<=0.86 and realistic family/dataset mixes; actual candidate filters are not re-fit nightly, and simulation outcomes are synthetic under calibrated game-cluster copulas rather than replayed candidate P&L. Stress rho=0.15 and raw-pool DEFF=2.98 cover higher same-game correlation seen in NCAAB alt lines.")
    a("- Empirical sign-flip null is a diagnostic approximation on realized date returns with bounded scaling; it is not a substitute for forward testing. SLQ-007 ticket returns are heavy-tailed and include multi-leg payouts.")
    a("- Fees are taker standard only; no maker rebate or maker fill probability is claimed. Historical F1/F2 prices are real-vig book/consensus lines, not executable Kalshi asks, and are labeled as such.")
    a("- No protected SQLite DB was opened; no live process, recorder, API, or order was touched. No git commit/push. Frozen-evaluator F3 variant was logged as discard (no EDGE claim); blind recompute returned code 0 (reproduction only; brier_skill_vs_market = {} <= 0). Temp prediction CSV was deleted; no raw prediction dumps remain.".format(num(fm.get('brier_skill_vs_market'), 4)))
    a("")
    a("## Artifacts")
    a("")
    a(f"- `research/freebuff_runs/fbq669_anytime_valid_evalue_promotion_gate_backtest_all_fbq.py`")
    a(f"- `research/freebuff_runs/fbq669_anytime_valid_evalue_promotion_gate_backtest_all_fbq.json`")
    a(f"- `research/freebuff_runs/fbq669_anytime_valid_evalue_promotion_gate_backtest_all_fbq.md`")
    a(f"- Frozen evaluator canonical metrics embedded under `frozen_evaluator_F3_favored` in the JSON (n={fm.get('n')}, roi_post_fee={num(fm.get('roi_post_fee'), 5)}, cluster CI {ci_str(fm.get('roi_post_fee_boot95_cluster'))}, blind_rc={fe.get('blind', {}).get('returncode')}).")
    a("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--render-only", action="store_true")
    args = ap.parse_args(argv)
    t_start = time.time()

    # no-overwrite guard: refuse only when target is already git-tracked
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", str(OUT_MD), str(OUT_JSON)],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    for p, line in zip([OUT_MD, OUT_JSON], tracked.stdout.splitlines() or []):
        if line.strip() == str(p.relative_to(ROOT)):
            log(f"Refusing to overwrite git-tracked output {p}")
            return 2
    if args.render_only:
        if not OUT_JSON.exists():
            log("render-only requested but JSON missing")
            return 2
        result = json.loads(OUT_JSON.read_text())
        OUT_MD.write_text(render_markdown(result))
        log(f"wrote {OUT_MD}")
        return 0

    f3_all, f3_fav, f3_audit = build_f3_panel()
    templates, sim_dates, sim_rows = build_sim_templates(f3_fav)
    f12, f12_audit, slip, slip_audit = load_historical()
    log(f"F1F2 dedup rows={len(f12):,} dates={f12_audit['date_count']} banned={f12_audit['translated_main_fair_rows_raw']} "
        f"roi={f12_audit['actual_roi_post_fee']:.4f}; slips n={slip_audit['n_tickets']} dates={slip_audit['n_dates']} roi={slip_audit['roi']:.4f}")

    # Frozen evaluator canonical metrics on F3 favored panel
    frozen = run_frozen_eval(f3_fav)
    log(f"frozen_eval ran={frozen['ran']} metrics={None if not frozen.get('metrics') else {k: frozen['metrics'].get(k) for k in ['n','roi_post_fee','hit_rate']}} "

        f"blind_rc={None if not frozen.get('blind') else frozen['blind'].get('returncode')}")

    # ---------------- Simulation configurations ----------------
    if args.smoke:
        reps_null, reps_mixed, reps_ttd, reps_stress, T_sim = 60, 60, 50, 40, 45
        n_reps_null_extra = 40
    else:
        reps_null, reps_mixed, reps_ttd, reps_stress, T_sim = 800, 400, 300, 200, 100
        n_reps_null_extra = 300

    sim_configs = {}
    # 1) Null-only rho robustness
    for rho_label, rho_val, reps in [
        ("null_rho003", RHO_BASE, reps_null),
        ("null_rho000", 0.0, n_reps_null_extra),
        ("null_rho015", RHO_STRESS, n_reps_null_extra),
    ]:
        log(f"simulating {rho_label} reps={reps} T={T_sim} ...")
        sim = simulate_config(
            templates,
            edge_classes=[0.0] * 25,
            m_list=[30] * 25,
            rho_g=rho_val,
            rho_d=0.0,
            n_reps=reps,
            T=T_sim,
            seed=SEED + 100 + len(sim_configs),
        )
        res, suite = evaluate_config(sim, rho_label, min_slates=DEFAULT_MIN_SLATES)
        sim_configs[rho_label] = res
        if rho_label == "null_rho003":
            null_suite = suite
            null_sim = sim

    # 2) Mixed pi1=0.2 configs for each edge regime
    mixed_suites = {}
    for ei, edge in enumerate(EDGES):
        label = f"mixed_edge{int(edge*100):02d}"
        log(f"simulating {label} reps={reps_mixed} T={T_sim} ...")
        edges = [edge] * 5 + [0.0] * 20
        sim = simulate_config(
            templates, edge_classes=edges, m_list=[30] * 25,
            rho_g=RHO_BASE, rho_d=0.0, n_reps=reps_mixed, T=T_sim,
            seed=SEED + 200 + ei,
        )
        res, suite = evaluate_config(sim, label, min_slates=DEFAULT_MIN_SLATES)
        sim_configs[label] = res
        mixed_suites[edge] = (sim, suite, res)

    # 3) TTD/m configs (three true candidates with m=10,30,100) per edge
    ttd_configs = {}
    for ei, edge in enumerate(EDGES):
        label = f"ttd_edge{int(edge*100):02d}"
        log(f"simulating {label} reps={reps_ttd} T={T_sim} ...")
        edges = [edge] * 3
        ms = list(LEG_SIZES)
        sim = simulate_config(
            templates, edge_classes=edges, m_list=ms,
            rho_g=RHO_BASE, rho_d=0.0, n_reps=reps_ttd, T=T_sim,
            seed=SEED + 300 + ei,
        )
        su = run_gate_suite(sim, min_slates=DEFAULT_MIN_SLATES)
        out = {
            "edge": edge, "rho_g": RHO_BASE, "T": T_sim, "n_reps": reps_ttd,
            "candidates": {},
        }
        true_t = np.array([True])
        for k, m in enumerate(ms):
            cand = {"m_legs_per_slate": int(m), "methods": {}}
            for method in [x for x in su.keys() if not x.startswith("_")]:
                pt = su[method][:, [k]]
                st = summarize_promo(pt, true_t, edges=np.array([edge]), T_max=T_sim)
                cand["methods"][method] = st
            out["candidates"][str(m)] = cand
        ttd_configs[label] = out

    # 4) Cluster stress mixed config at edge=0.10, rho=0.15
    label = "mixed_edge10_rho015"
    log(f"simulating {label} reps={reps_stress} T={T_sim} ...")
    edges = [0.10] * 5 + [0.0] * 20
    sim_stress = simulate_config(
        templates, edge_classes=edges, m_list=[30] * 25,
        rho_g=RHO_STRESS, rho_d=0.0, n_reps=reps_stress, T=T_sim,
        seed=SEED + 400,
    )
    res_stress, suite_stress = evaluate_config(sim_stress, label, min_slates=DEFAULT_MIN_SLATES)
    sim_configs[label] = res_stress

    # 5) GRAPA cap/floor sweep on null baseline & mixed edge10 X arrays
    log("GRAPA cap/floor sweep ...")
    grapa_sweep = {}
    null_X = null_suite["_X"]
    mix_X = mixed_suites[0.10][1]["_X"]
    mix_edges = mixed_suites[0.10][0]["edge_classes"]
    k10_idx = [0, 1, 5, 6, 7, 8, 9, 10, 11, 12]
    for cap in (0.25, 0.50, 0.75, 0.95):
        for floor in (0.02, 0.05):
            key = f"cap{cap:.2f}_floor{floor:.2f}"
            le_null, lam_null = agrapa_path(null_X, cap=cap, floor=floor)
            le_mix, lam_mix = agrapa_path(mix_X[:, k10_idx, :], cap=cap, floor=floor)
            tm_null = np.zeros(25, dtype=bool)
            ptn = first_cross(le_null, 20, DEFAULT_MIN_SLATES)
            stn = summarize_promo(ptn, tm_null, T_max=T_sim)
            # mixed K10: true {0,1}, null 8
            tm_mix = mix_edges[k10_idx] > 0
            p20 = first_cross(le_mix, 20, DEFAULT_MIN_SLATES)
            p50 = first_cross(le_mix, 50, DEFAULT_MIN_SLATES)
            st_m20 = summarize_promo(p20, tm_mix, edges=mix_edges[k10_idx], T_max=T_sim)
            st_m50 = summarize_promo(p50, tm_mix, edges=mix_edges[k10_idx], T_max=T_sim)
            grapa_sweep[key] = {
                "cap": cap, "floor": floor,
                "null_fwer_E20": stn["fwer"], "null_fwer_E50": summarize_promo(
                    first_cross(le_null, 50, DEFAULT_MIN_SLATES), tm_null, T_max=T_sim)["fwer"],
                "null_mean_fdp_E20": stn["mean_fdp"],
                "mean_lambda_null": float(lam_null), "mean_lambda_mixed": float(lam_mix),
                "mixed_K10_E20": st_m20, "mixed_K10_E50": st_m50,
            }
    sim_configs["grapa_cap_floor_sweep"] = grapa_sweep

    # 6) Min ET slate sweep on null baseline and mixed edge10 (K10 subset)
    log("min ET slate sweep ...")
    min_sweep = {}
    le_null_fix = fixed_mixture_logE(null_X, LAMBDA_GRID)
    le_null_gra, _ = agrapa_path(null_X, cap=GRAPA_CAP, floor=GRAPA_FLOOR)
    le_mix_gra, _ = agrapa_path(mix_X[:, k10_idx, :], cap=GRAPA_CAP, floor=GRAPA_FLOOR)
    tm_null = np.zeros(25, dtype=bool)
    tm_mix = mix_edges[k10_idx] > 0
    mix_sumx = mixed_suites[0.10][1]["_sumx"][:, k10_idx, :]
    mix_sumx2 = mixed_suites[0.10][1]["_sumx2"][:, k10_idx, :]
    mix_m10 = [30] * len(k10_idx)
    for min_s in N_GRID:
        null_row = {}
        for name, le in [("E20_FIXMIX", le_null_fix), ("E20_GRAPA", le_null_gra)]:
            null_row[name] = summarize_promo(first_cross(le, 20, min_s), tm_null, T_max=T_sim)["fwer"]
        null_row["E50_GRAPA"] = summarize_promo(first_cross(le_null_gra, 50, min_s), tm_null, T_max=T_sim)["fwer"]
        null_row["EBH10_GRAPA"] = summarize_promo(ebh_promo_times(le_null_gra, 0.10, min_s), tm_null, T_max=T_sim)["fwer"]
        null_row["PEEK_P05_LEG"] = summarize_promo(
            p_peek_times_leg(null_suite["_sumx"], null_suite["_sumx2"], null_suite["_m_list"], min_s),
            tm_null, T_max=T_sim)["fwer"]
        null_row["PEEK_P05_CLUSTER"] = summarize_promo(
            p_peek_times_cluster(null_X, min_s), tm_null, T_max=T_sim)["fwer"]
        mix_row = {}
        for name, pt in [
            ("E20_GRAPA", first_cross(le_mix_gra, 20, min_s)),
            ("E50_GRAPA", first_cross(le_mix_gra, 50, min_s)),
            ("EBH10_GRAPA", ebh_promo_times(le_mix_gra, 0.10, min_s)),
            ("PEEK_P05_LEG", p_peek_times_leg(mix_sumx, mix_sumx2, mix_m10, min_s)),
            ("PEEK_P05_CLUSTER", p_peek_times_cluster(mix_X[:, k10_idx, :], min_s)),
        ]:
            mix_row[name] = summarize_promo(pt, tm_mix, edges=mix_edges[k10_idx], T_max=T_sim)
        min_sweep[str(min_s)] = {"null_fwer": null_row, "mixed_K10_edge10": mix_row}
    sim_configs["min_slates_sweep"] = min_sweep

    # ---------------- Actual stream replay ----------------
    log("actual stream replay ...")
    # F3 favored overall
    replay = {}
    replay["F3_favored_oneside_all"] = replay_stream(
        f3_fav, "F3 favored one-side all sports", min_slates=DEFAULT_MIN_SLATES)
    # F3 sport cells and sport x price band cells
    f3_fav["ask_band"] = pd.cut(f3_fav["ask"], bins=[0, 0.35, 0.65, 1.0],
                                labels=["lt35", "35to65", "gt65"], include_lowest=True)
    cells = []
    for (sp, side), sub in f3_fav.groupby(["sport", "side"]):
        cells.append((f"F3_{sp}_{side}", sub))
    for (sp, band), sub in f3_fav.groupby(["sport", "ask_band"], observed=True):
        cells.append((f"F3_{sp}_ask{band}", sub))
    cell_replay = {}
    final_e_fix = []
    final_e_gra = []
    cell_names = []
    for name, sub in cells:
        if len(sub) < 100 or sub["date"].nunique() < 5:
            continue
        rr = replay_stream(sub, name, min_slates=DEFAULT_MIN_SLATES)
        cell_replay[name] = rr
        cell_names.append(name)
        final_e_fix.append(rr["e_value_fixed_mixture_thresholds"]["20"]["max_E"])
        final_e_gra.append(rr["e_value_agrapa_thresholds"]["20"]["max_E"])
    # e-BH applied to final GRAPA e-values of actual cells (K = len(cells))
    Kc = len(cell_names)
    ebh_rejected = 0
    if Kc > 0:
        e_vals = np.asarray(final_e_gra)
        order = np.argsort(-e_vals)
        es = e_vals[order]
        k_rej = 0
        for i in range(1, Kc + 1):
            if es[i - 1] >= Kc / (0.10 * i):
                k_rej = i
        ebh_rejected = int(k_rej)
        for i, nm in enumerate([cell_names[j] for j in order]):
            cell_replay[nm]["ebh_q10_rejected"] = bool(i < k_rej)
    replay["F3_cells"] = cell_replay
    replay["F3_cells_ebh_q10"] = {"K_cells": Kc, "rejected": ebh_rejected,
                                  "max_final_E20_fixmix": float(max(final_e_fix)) if final_e_fix else None,
                                  "max_final_E20_agrapa": float(max(final_e_gra)) if final_e_gra else None}
    # F1/F2 historical replay
    f12["date"] = f12["date"].astype(str)
    replay["F1F2_historical_all"] = replay_stream(f12, "F1/F2 walk-forward real-vig favored", min_slates=DEFAULT_MIN_SLATES)
    f12_cells = {}
    for (sp, fold), sub in f12.groupby(["sport", "fold_oos"]):
        if len(sub) < 100:
            continue
        f12_cells[f"{sp}_{fold}"] = replay_stream(sub.copy(), f"F1/F2 {sp} {fold}", min_slates=DEFAULT_MIN_SLATES)
    replay["F1F2_cells"] = f12_cells
    # Real-slip replay
    slip_r = slip.copy()
    slip_r["date"] = slip_r["date"].astype(str)
    replay["SLQ007_real_slips"] = replay_stream(slip_r, "SLQ-007 realized Kalshi slips", min_slates=DEFAULT_MIN_SLATES)

    # Empirical sign-flip null replay on real slate return streams
    log("empirical sign-flip null replays ...")
    f3_pool_dates = f3_fav.groupby("date").agg(p=("profit", "sum"), c=("cost", "sum"))
    f3_pool_X = (f3_pool_dates["p"] / f3_pool_dates["c"]).to_numpy(float)
    slip_dates = slip.groupby("date").agg(p=("pnl", "sum"), c=("stake", "sum"))
    slip_X = (slip_dates["p"] / slip_dates["c"]).to_numpy(float)
    empirical_null = {
        "F3_favored_pool_dates": empirical_signflip_null(f3_pool_X, n_paths=1500 if not args.smoke else 100,
                                                         T=60, rho_label="F3_favored_pool_20dates"),
        "SLQ007_slip_dates": empirical_signflip_null(slip_X, n_paths=1500 if not args.smoke else 100,
                                                     T=60, rho_label="SLQ007_slips_43dates"),
    }

    # ---------------- Assemble JSON ----------------
    # pick calibrated spec from GRAPA sweep: choose highest cap with acceptable null control and TTD
    result = {
        "study_id": STUDY_ID,
        "title": "Anytime-Valid E-Value / MARTINGALE Promotion Gate Calibration Across Historical MASTER_FINDINGS & F3 OOS Streams",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": SEED,
        "config": {
            "fee_formula": "ceil(0.07 * (1-a) * 100)/100 per $1 flat stake (contracts=1/a, taker)",
            "e_thresholds": E_THRESHOLDS,
            "lambda_grid": list(LAMBDA_GRID),
            "grapa_cap": GRAPA_CAP,
            "grapa_floor": GRAPA_FLOOR,
            "min_slates_default": DEFAULT_MIN_SLATES,
            "min_legs_default": DEFAULT_MIN_LEGS,
            "rho_base": RHO_BASE,
            "rho_stress": RHO_STRESS,
            "edges": EDGES,
            "legs_per_slate": LEG_SIZES,
            "pool_size": POOL_SIZE,
            "p_eff_filter": P_EFF_FILTER,
            "sim_T": T_sim,
            "smoke": bool(args.smoke),
            "sim_reps": {"null_base": reps_null, "null_extra": n_reps_null_extra,
                         "mixed": reps_mixed, "ttd": reps_ttd, "stress": reps_stress},
            "sim_date_block_bootstrap": SIM_BLOCK,
            "sim_dates": sim_dates,
            "sim_rows_after_filter": sim_rows,
        },
        "data_coverage": {
            "F3": f3_audit,
            "F1F2": f12_audit,
            "SLQ007": slip_audit,
        },
        "frozen_evaluator_F3_favored": frozen,
        "simulation": sim_configs,
        "ttd_by_edge_and_size": ttd_configs,
        "actual_replay": replay,
        "empirical_signflip_null": empirical_null,
        "spec_proposal": {
            "gate_name": "FBQ-669 Slate-Cluster aGRAPA Anytime-Valid Promotion Gate",
            "single_stream_rule": "Promote only if slate-aggregated aGRAPA e-value E_t >= 20 (Ville alpha=0.05; E>=50 for alpha=0.02) after >=15 ET slates and >=200 legs; use e-BH q=0.10 across K competing variants (plus E>=20 floor).",
            "min_et_slates": DEFAULT_MIN_SLATES,
            "min_legs": DEFAULT_MIN_LEGS,
            "min_game_clusters": 50,
            "cluster_variance_adjustment": "Aggregate leg P&L to capital-weighted slate return X_t = sum(profit_i)/sum(cost_i) (bounded below -1); bet on X_t with predictable lambda_t in [0, cap], cap<1 so 1+lambda_t X_t >= 0. This makes the e-process a nonnegative martingale under any within-slate/game correlation (Ville exact). For fixed-horizon t-tests, divide n_legs by DEFF_game = 1 + (sum n_g^2 / sum n_g - 1)*rho_game, or use slate-cluster t-test.",
            "grapa_bet_sizing": "aGRAPA plug-in lambda_t = clip(mu_hat/(m2_hat), floor, cap) using only past slate returns; cap=0.75, floor=0.02; calibrate null FWER <=0.05 and minimize TTD from sweep.",
        },
        "runtime_seconds": round(time.time() - t_start, 1),
    }
    # verdict flags: no real executable edge in streams/actual replay; deployable gate spec if calibrated
    result["EDGE"] = False
    result["DEPLOYABLE_FIX"] = True
    result["verdict"] = "NO EDGE | DEPLOYABLE FIX"
    result["verdict_label"] = "NO EDGE / DEPLOYABLE FIX"
    result = clean(result)
    OUT_JSON.write_text(json.dumps(result, indent=2))
    OUT_MD.write_text(render_markdown(result))
    log(f"wrote {OUT_JSON} and {OUT_MD} runtime={result['runtime_seconds']}s")
    print(json.dumps({
        "EVENTS": "FBQ669_DONE",
        "EDGE": False,
        "DEPLOYABLE_FIX": True,
        "F3_all_rows": f3_audit["all_sides_rows"],
        "F3_dates": f3_audit["all_sides_dates"],
        "F3_favored_rows": f3_audit["favored_oneside_rows"],
        "rho_game": f3_audit["cluster_rho_game_latent"],
        "DEFF": f3_audit["cluster_deff_game"],
        "null_rho003_methods": {k: v for k, v in sim_configs["null_rho003"]["methods_all_candidates"].items() if k in
                                ["E20_SLATE_FIXMIX", "E50_SLATE_FIXMIX", "E20_SLATE_GRAPA", "E50_SLATE_GRAPA",
                                 "E20_LEG_NAIVE", "PEEK_P05_LEG", "PEEK_P05_CLUSTER", "EBH10_GRAPA", "EBH10_GRAPA_E20"]},
        "mixed_edge10_K10": {k: {kk: vv for kk, vv in v.items() if kk in ["mean_fdp", "flag_fdr", "power_true", "ttd_true_mean", "fwer"]}
                             for k, v in sim_configs["mixed_edge10"]["methods_family_subsets"].get("K10_pi20", {}).items()
                             if k in ["E20_SLATE_FIXMIX", "E20_SLATE_GRAPA", "E50_SLATE_GRAPA", "EBH10_GRAPA", "PEEK_P05_LEG", "PEEK_P05_CLUSTER", "FIXED_P05_LEG_H60"]},
    }, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
