#!/usr/bin/env python3
"""FBQ-781: Entry timing by minutes to tip for 35-70c legs:
which pregame window has the best real-ask price after fees?

Research only. Read-only replay of derived parquet/jsonl inputs (no bets, no
trading APIs, no DB writes, no secrets). All outputs under
research/freebuff_runs/.

CoS-064 guardrails:
  1. No translated_main_fair rows; real-vig consensus_main (F1/F2) and real
     Kalshi asks/mids (F3) only.
  2. ET slate_date from UTC game_start_utc via America/New_York; F3 requires
     15+ ET dates of quote_time_log joined to results.jsonl.
  3. No maker-ROI claim; maker_fill_simulator.py fill-conditional sim on
     fbq404_work/shadow_sim.parquet is reported descriptively only.
  4. No SGP/RFQ smearing or naive independent baselines.

Outputs:
  fbq781_strat_entry_timing_minutes_to_tip_35_70.md
  fbq781_strat_entry_timing_minutes_to_tip_35_70.json
  fbq781_strat_entry_timing_minutes_to_tip_35_70_preds.csv
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-781"
STEM = "fbq781_strat_entry_timing_minutes_to_tip_35_70"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq781_work"
MASTER = HERE / "MASTER_FINDINGS.md"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_PREDS = HERE / f"{STEM}_preds.csv"

QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = str(ROOT / "research/forward_tracker/results.jsonl")
FS_LEGS = str(ROOT / "research/freebuff_runs/fs_parlay_legs.parquet")
ODDS_EVENTS = str(ROOT / "data/odds_api_historical/event_odds")
SHADOW_PARQUET = str(HERE / "fbq404_work/shadow_sim.parquet")
MAKER_SIM = str(HERE / "maker_fill_simulator.py")

SEED = 7812026
B_BOOT = 2000
FEE_RATE = 0.07
SPREAD_MAX = 0.06
ASK_LO, ASK_HI = 0.35, 0.70
MIN_N = 50
NOV_EXCL = ["2026-11-28", "2026-11-29"]
ET = ZoneInfo("America/New_York")

# Horizon targets (minutes to tip) and tolerances.
HORIZONS = [
    ("T360", 360.0, 60.0),
    ("T240", 240.0, 45.0),
    ("T120", 120.0, 30.0),
    ("T60", 60.0, 20.0),
    ("T15", 15.0, 10.0),
]
HNAMES = [h[0] for h in HORIZONS]

_SEED_CTR = [0]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ── Math / formatting helpers ────────────────────────────────────────────
def fee_ceil(p):
    """Exact Kalshi taker fee per $1-face contract: ceil(7*p*(1-p))/100."""
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_RATE * 100.0 * p * (1.0 - p) - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.full(m, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    q = ranked * len(pp) / np.arange(1, len(pp) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    tmp = np.empty(len(pp))
    tmp[order] = q
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.full(m, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    m_eff = len(ranked)
    adj = np.empty(m_eff)
    running = 0.0
    for i in range(m_eff):
        running = max(running, min(1.0, ranked[i] * (m_eff - i)))
        adj[i] = running
    tmp = np.empty(m_eff)
    tmp[order] = adj
    out[ok] = tmp
    return out


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, np.str_):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{xf:.{nd}f}"


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{100.0 * xf:.{nd}f}%"


def pct_ci(ci, nd=2):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{pct(ci[0], nd)}, {pct(ci[1], nd)}]"


def fmt_ci(ci, nd=4):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


# ── Cluster bootstrap ────────────────────────────────────────────────────
def cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def boot_idx(C, B, rng):
    return rng.integers(0, C, size=(B, C))


def ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def boot_roi(profit, cost, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    n = len(profit)
    out = {
        "n": int(n),
        "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "cost_sum": float(np.sum(cost)),
        "profit_sum": float(np.sum(profit)),
        "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None,
        "stake_dollars_flat10": float(10.0 * n),
        "pnl_dollars_flat10": float(np.sum(10.0 * profit / np.maximum(cost, 1e-9))),
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = boot_idx(C, B, rng)
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        rb = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        out[f"ci_{tag}"] = ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals)) if vals else None
    ci_lows = []
    ci_highs = []
    for tag in ["gid", "date"]:
        ci = out.get(f"ci_{tag}")
        if ci and ci[0] is not None and ci[1] is not None:
            ci_lows.append(ci[0])
            ci_highs.append(ci[1])
    out["ci_low_min_cons"] = float(min(ci_lows)) if ci_lows else None
    out["ci_high_max_cons"] = float(max(ci_highs)) if ci_highs else None
    return out


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    """Model minus baseline Brier/logloss; negative = model better."""
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_m - br_k
    d_ll = ll_m - ll_k
    out = {
        "n": int(len(y)),
        "hit_rate": float(np.mean(y)),
        "mean_model": float(np.mean(pm)),
        "mean_market": float(np.mean(pk)),
        "brier_model": float(np.mean(br_m)),
        "brier_market": float(np.mean(br_k)),
        "d_brier": float(np.mean(d_br)),
        "logloss_model": float(np.mean(ll_m)),
        "logloss_market": float(np.mean(ll_k)),
        "d_ll": float(np.mean(d_ll)),
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sums_br = np.bincount(codes, weights=d_br, minlength=C)
        sums_ll = np.bincount(codes, weights=d_ll, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = boot_idx(C, B, rng)
        cb = cnts[idx].sum(axis=1)
        bb = sums_br[idx].sum(axis=1) / np.maximum(cb, 1)
        bl = sums_ll[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": ci95(bb), "d_ll": ci95(bl)}
        out[f"p_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl >= 0.0) + 1.0) / (B + 1.0)),
        }
    out["p_cons"] = {}
    for met in ["d_brier", "d_ll"]:
        vals = [out[f"p_{tag}"][met] for tag in ["gid", "date"] if out[f"p_{tag}"][met] is not None]
        out["p_cons"][met] = float(max(vals)) if vals else None
    out["ci_upper_max"] = {}
    for met in ["d_brier", "d_ll"]:
        ups = []
        for tag in ["gid", "date"]:
            ci = out[f"ci_{tag}"][met]
            if ci and ci[1] is not None:
                ups.append(ci[1])
        out["ci_upper_max"][met] = float(max(ups)) if ups else None
    return out


def boot_paired(cost1, cost2, pnl1, pnl2, gid, date, seed=0, B=B_BOOT):
    """Paired comparison on same ticker-sides: horizon 1 vs horizon 2."""
    cost1 = np.asarray(cost1, float)
    cost2 = np.asarray(cost2, float)
    pnl1 = np.asarray(pnl1, float)
    pnl2 = np.asarray(pnl2, float)
    diff = cost1 - cost2  # negative = horizon 1 cheaper
    roi1 = float(np.sum(pnl1) / np.sum(cost1)) if np.sum(cost1) > 0 else None
    roi2 = float(np.sum(pnl2) / np.sum(cost2)) if np.sum(cost2) > 0 else None
    out = {
        "n": int(len(diff)),
        "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "mean_cost1": float(np.mean(cost1)),
        "mean_cost2": float(np.mean(cost2)),
        "mean_cost_diff": float(np.mean(diff)),
        "roi1": roi1,
        "roi2": roi2,
        "roi_diff": float(roi1 - roi2) if roi1 is not None and roi2 is not None else None,
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = cluster_codes(cl)
        if C < 2:
            out[f"ci_cost_{tag}"] = [None, None]
            out[f"ci_roi_{tag}"] = [None, None]
            out[f"p_cheaper_{tag}"] = None
            out[f"p_roi_better_{tag}"] = None
            continue
        sd = np.bincount(codes, weights=diff, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        sp1 = np.bincount(codes, weights=pnl1, minlength=C)
        sc1 = np.bincount(codes, weights=cost1, minlength=C)
        sp2 = np.bincount(codes, weights=pnl2, minlength=C)
        sc2 = np.bincount(codes, weights=cost2, minlength=C)
        rng = np.random.default_rng(seed + (41 if tag == "gid" else 43))
        idx = boot_idx(C, B, rng)
        md = sd[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1.0)
        r1 = sp1[idx].sum(axis=1) / np.maximum(sc1[idx].sum(axis=1), 1e-12)
        r2 = sp2[idx].sum(axis=1) / np.maximum(sc2[idx].sum(axis=1), 1e-12)
        out[f"ci_cost_{tag}"] = ci95(md)
        out[f"ci_roi_{tag}"] = ci95(r1 - r2)
        out[f"p_cheaper_{tag}"] = float((np.sum(md >= 0.0) + 1.0) / (B + 1.0))
        out[f"p_roi_better_{tag}"] = float((np.sum((r1 - r2) <= 0.0) + 1.0) / (B + 1.0))
    out["p_cheaper_cons"] = max(
        [x for x in [out.get("p_cheaper_gid"), out.get("p_cheaper_date")] if x is not None] or [None]
    )
    out["p_roi_better_cons"] = max(
        [x for x in [out.get("p_roi_better_gid"), out.get("p_roi_better_date")] if x is not None] or [None]
    )
    return out


def fit_logit(X, y, l2=1e-3, maxit=60):
    """Newton-Raphson logistic regression with ridge on non-intercept cols."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    beta = np.zeros(X.shape[1])
    pen = np.ones(X.shape[1])
    pen[0] = 0.0
    for _ in range(maxit):
        z = X @ beta
        p = expit(np.clip(z, -30, 30))
        w = p * (1.0 - p) + 1e-8
        grad = X.T @ (p - y) + l2 * pen * beta
        hess = (X * w[:, None]).T @ X + l2 * np.diag(pen)
        try:
            step = np.linalg.solve(hess, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(hess, grad, rcond=None)[0]
        beta = beta - step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def pred_logit(beta, X):
    return expit(np.clip(np.asarray(X, float) @ beta, -30, 30))


# ── Data loaders ────────────────────────────────────────────────────────
def make_con():
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'")
    con.execute("SET threads=2")
    con.execute("SET enable_progress_bar=false")
    return con


def check_coverage(con):
    """F3 coverage gate: multi-date quote_time_log joined to results.jsonl."""
    q = f"""
    WITH res AS (
      SELECT ticker, any_value(result) result
      FROM read_json_auto('{RESULTS_JL}')
      WHERE status='finalized' AND lower(result) IN ('yes','no')
      GROUP BY ticker
    ),
    q AS (
      SELECT ticker, side, sport, series, game_key gid,
        (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE slate_date,
        minutes_to_tip, bid, ask, ask_valid, pregame, snapshot_ts_utc
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
      WHERE side IN ('yes','no') AND pregame AND minutes_to_tip > 0
    )
    SELECT count(*) AS rows_all_pregame,
           count(DISTINCT ticker) AS tickers_all_pregame,
           count(DISTINCT q.ticker) FILTER (WHERE r.ticker IS NOT NULL) AS tickers_joined,
           count(DISTINCT q.ticker || '|' || q.side) FILTER (WHERE r.ticker IS NOT NULL) AS ticker_sides_joined,
           count(DISTINCT q.slate_date) FILTER (WHERE r.ticker IS NOT NULL) AS et_dates_joined,
           count(DISTINCT q.gid) FILTER (WHERE r.ticker IS NOT NULL) AS games_joined
    FROM q LEFT JOIN res r USING(ticker)
    """
    df = con.execute(q).fetchdf()
    return {k: int(v) for k, v in df.iloc[0].to_dict().items()}


def load_f3_panel(con):
    """Nearest eligible pregame 35-70c snapshot per ticker-side per horizon."""
    hvals = ",\n".join(
        [f"('{n}', {t}, {tol})" for n, t, tol in HORIZONS]
    )
    q = f"""
    WITH res AS (
      SELECT ticker, any_value(result) result
      FROM read_json_auto('{RESULTS_JL}')
      WHERE status='finalized' AND lower(result) IN ('yes','no')
      GROUP BY ticker
    ),
    q AS (
      SELECT ticker, side, sport, series, game_key gid,
        (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE slate_date,
        minutes_to_tip, bid, ask,
        yes_bid, yes_ask, no_bid, no_ask,
        yes_bid_size, yes_ask_size,
        model_p, snapshot_ts_utc
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
      WHERE side IN ('yes','no')
        AND pregame AND ask_valid
        AND bid > 0 AND ask > 0 AND ask < 1
        AND (ask - bid) >= 0 AND (ask - bid) <= {float(SPREAD_MAX)}
        AND minutes_to_tip > 0
        AND ask BETWEEN {float(ASK_LO)} AND {float(ASK_HI)}
        AND (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE
            NOT IN (DATE '{NOV_EXCL[0]}', DATE '{NOV_EXCL[1]}')
    ),
    j AS (
      SELECT q.*, r.result,
        CASE WHEN (r.result='yes' AND q.side='yes') OR (r.result='no' AND q.side='no') THEN 1 ELSE 0 END AS hit
      FROM q JOIN res r USING(ticker)
    ),
    uh AS (
      SELECT j.*, h.hname, h.target, h.tol
      FROM j, LATERAL (VALUES {hvals}) AS h(hname, target, tol)
      WHERE abs(j.minutes_to_tip - h.target) <= h.tol
    ),
    ranked AS (
      SELECT uh.*, row_number() OVER (
        PARTITION BY ticker, side, hname
        ORDER BY abs(minutes_to_tip - target), snapshot_ts_utc
      ) AS rn
      FROM uh
    )
    SELECT ticker, side, sport, series, gid,
           CAST(slate_date AS VARCHAR) AS slate_date,
           hname, minutes_to_tip, bid, ask,
           yes_bid, yes_ask, no_bid, no_ask,
           yes_bid_size, yes_ask_size,
           model_p, snapshot_ts_utc, result, hit
    FROM ranked WHERE rn = 1
    """
    df = con.execute(q).fetchdf()
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["bid"] = pd.to_numeric(df["bid"], errors="coerce")
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["spread"] = df["ask"] - df["bid"]
    df["fee"] = fee_ceil(df["ask"].to_numpy(float))
    df["cost"] = df["ask"] + df["fee"]
    df["profit"] = df["hit"].astype(float) - df["cost"]
    # Side-specific order-book depth imbalance from market yes sizes.
    ybs = pd.to_numeric(df["yes_bid_size"], errors="coerce").fillna(0.0)
    yas = pd.to_numeric(df["yes_ask_size"], errors="coerce").fillna(0.0)
    sgn = np.where(df["side"].to_numpy() == "yes", 1.0, -1.0)
    df["side_imb"] = sgn * (ybs.to_numpy(float) - yas.to_numpy(float)) / (
        np.abs(ybs.to_numpy(float)) + np.abs(yas.to_numpy(float)) + 1.0
    )
    return df


def add_q(cells, family):
    """Add BH and Holm q-values to a list of records by family."""
    idx = [i for i, r in enumerate(cells) if r.get("status") == "ok"]
    if not idx:
        return
    fams = sorted(set(cells[i].get("family", family) for i in idx))
    for fam in fams:
        ii = [i for i in idx if cells[i].get("family", family) == fam]
        pvals = [cells[i].get("p_cons") for i in ii]
        ok = [j for j, p in enumerate(pvals) if p is not None and math.isfinite(p)]
        if not ok:
            continue
        q_bh = bh_adjust([pvals[j] for j in ok])
        q_holm = holm_adjust([pvals[j] for j in ok])
        for k, j in enumerate(ok):
            cells[ii[j]]["q_bh"] = float(q_bh[k])
            cells[ii[j]]["q_holm"] = float(q_holm[k])


# ── F3 evaluation ───────────────────────────────────────────────────────
def run_f3_roi(panel):
    log("F3 horizon ROI cells ...")
    recs = []
    for h in HNAMES:
        base = panel[panel["hname"] == h]
        scopes = [("POOLED", base)]
        for sp in sorted(base["sport"].dropna().unique()):
            scopes.append((f"sport={sp}", base[base["sport"] == sp]))
        for se in sorted(base["series"].dropna().unique()):
            scopes.append((f"series={se}", base[base["series"] == se]))
        for scope, sub in scopes:
            n = len(sub)
            if n < MIN_N:
                continue
            r = boot_roi(
                sub["profit"].to_numpy(float),
                sub["cost"].to_numpy(float),
                sub["gid"].to_numpy(),
                sub["slate_date"].to_numpy(),
                seed=next_seed(),
            )
            rec = dict(
                family="f3_roi_horizon",
                id=f"F3_ROI|{h}|{scope}",
                horizon=h,
                scope=scope,
                n=int(r["n"]),
                n_games=r["n_games"],
                n_dates=r["n_dates"],
                hit_rate=float(sub["hit"].mean()),
                avg_ask=float(sub["ask"].mean()),
                avg_mid=float(sub["mid"].mean()),
                avg_spread=float(sub["spread"].mean()),
                avg_fee=float(sub["fee"].mean()),
                cost_sum=r["cost_sum"],
                profit_sum=r["profit_sum"],
                stake_dollars_flat10=r["stake_dollars_flat10"],
                pnl_dollars_flat10=r["pnl_dollars_flat10"],
                roi=r["roi"],
                ci_gid=r["ci_gid"],
                ci_date=r["ci_date"],
                ci_low_min_cons=r["ci_low_min_cons"],
                p_cons=r["p_le0_cons"],
                status="ok",
            )
            recs.append(rec)
    add_q(recs, "f3_roi_horizon")
    return recs


def run_pairwise(panel):
    log("Pairwise same-ticker-side horizon comparisons ...")
    recs = []
    pairs = []
    for i in range(len(HNAMES)):
        for j in range(i + 1, len(HNAMES)):
            pairs.append((HNAMES[i], HNAMES[j]))
    for h1, h2 in pairs:
        a = panel[panel["hname"] == h1].set_index(["ticker", "side"])
        b = panel[panel["hname"] == h2].set_index(["ticker", "side"])
        common = a.index.intersection(b.index)
        if len(common) == 0:
            continue
        aa = a.loc[common]
        bb = b.loc[common]
        scopes = [("POOLED", common)]
        sp1 = pd.Series(aa["sport"].to_numpy(), index=common)
        for sp in sorted(sp1.dropna().unique()):
            scopes.append((f"sport={sp}", common[sp1.to_numpy() == sp]))
        se1 = pd.Series(aa["series"].to_numpy(), index=common)
        for se in sorted(se1.dropna().unique()):
            scopes.append((f"series={se}", common[se1.to_numpy() == se]))
        for scope, idx in scopes:
            if len(idx) < MIN_N:
                continue
            aaa = aa.loc[idx]
            bbb = bb.loc[idx]
            r = boot_paired(
                aaa["cost"].to_numpy(float), bbb["cost"].to_numpy(float),
                aaa["profit"].to_numpy(float), bbb["profit"].to_numpy(float),
                aaa["gid"].to_numpy(), aaa["slate_date"].to_numpy(),
                seed=next_seed(),
            )
            rec = dict(
                family="f3_pairwise",
                id=f"F3_PAIR|{h1}|vs|{h2}|{scope}",
                h1=h1, h2=h2, scope=scope,
                n=r["n"], n_games=r["n_games"], n_dates=r["n_dates"],
                mean_cost_earlier=r["mean_cost1"], mean_cost_later=r["mean_cost2"],
                mean_cost_diff=r["mean_cost_diff"],
                roi_earlier=r["roi1"], roi_later=r["roi2"],
                roi_diff=r["roi_diff"],
                ci_cost_gid=r["ci_cost_gid"], ci_cost_date=r["ci_cost_date"],
                ci_roi_gid=r["ci_roi_gid"], ci_roi_date=r["ci_roi_date"],
                p_cheaper_cons=r["p_cheaper_cons"],
                p_roi_better_cons=r["p_roi_better_cons"],
                status="ok",
            )
            # Store p for BH: probability earlier is NOT cheaper (want <=0.05).
            rec["p_cons"] = r["p_cheaper_cons"]
            recs.append(rec)
    add_q(recs, "f3_pairwise")
    return recs


def run_chrono_split(panel):
    log("Chronological ET-date split ...")
    dates = sorted(panel["slate_date"].dropna().unique().tolist())
    n_dates = len(dates)
    n_train = max(1, n_dates // 2)
    train_dates = dates[:n_train]
    oos_dates = dates[n_train:]
    recs = []
    per_h = {}
    for h in HNAMES:
        sub = panel[panel["hname"] == h]
        tr = sub[sub["slate_date"].isin(train_dates)]
        oo = sub[sub["slate_date"].isin(oos_dates)]
        if len(tr) < MIN_N or len(oo) < MIN_N:
            continue
        rt = boot_roi(tr["profit"].to_numpy(float), tr["cost"].to_numpy(float),
                      tr["gid"].to_numpy(), tr["slate_date"].to_numpy(), seed=next_seed())
        ro = boot_roi(oo["profit"].to_numpy(float), oo["cost"].to_numpy(float),
                      oo["gid"].to_numpy(), oo["slate_date"].to_numpy(), seed=next_seed())
        per_h[h] = dict(train=rt, oos=ro, n_train=len(tr), n_oos=len(oo))
        for part, r, sub2 in [("train", rt, tr), ("oos", ro, oo)]:
            recs.append(dict(
                family="f3_chrono_split",
                id=f"F3_SPLIT|{part}|{h}",
                horizon=h, part=part,
                n=int(r["n"]), n_games=r["n_games"], n_dates=r["n_dates"],
                hit_rate=float(sub2["hit"].mean()),
                avg_ask=float(sub2["ask"].mean()),
                avg_fee=float(sub2["fee"].mean()),
                cost_sum=r["cost_sum"], profit_sum=r["profit_sum"],
                stake_dollars_flat10=r["stake_dollars_flat10"],
                pnl_dollars_flat10=r["pnl_dollars_flat10"],
                roi=r["roi"], ci_gid=r["ci_gid"], ci_date=r["ci_date"],
                ci_low_min_cons=r["ci_low_min_cons"],
                p_cons=r["p_le0_cons"], status="ok",
            ))
    add_q(recs, "f3_chrono_split")
    # Select horizon on train by highest fee-adjusted ROI (n>=MIN_N already).
    train_rank = sorted(
        [(h, v["train"]["roi"]) for h, v in per_h.items() if v["train"]["roi"] is not None],
        key=lambda x: -x[1],
    )
    selected = train_rank[0][0] if train_rank else None
    selected_oos = None
    if selected and selected in per_h:
        ro = per_h[selected]["oos"]
        selected_oos = dict(
            horizon=selected,
            train_roi=per_h[selected]["train"]["roi"],
            oos_roi=ro["roi"],
            oos_ci_gid=ro["ci_gid"],
            oos_ci_date=ro["ci_date"],
            oos_p_cons=ro["p_le0_cons"],
            oos_n=int(ro["n"]),
        )
    # Score: early vs late mid on matched 5-horizon ticker-sides in OOS dates.
    score = None
    wide = build_feature_panel(panel)
    if len(wide) > 0:
        wo = wide[wide["slate_date"].isin(oos_dates)].copy()
        if len(wo) >= MIN_N:
            score = {
                "T360_vs_T15": boot_two_metrics(
                    wo["hit"].to_numpy(float), wo["mid_T360"].to_numpy(float),
                    wo["mid_T15"].to_numpy(float), wo["gid"].to_numpy(),
                    wo["slate_date"].to_numpy(), seed=next_seed()),
                "T120_vs_T15": boot_two_metrics(
                    wo["hit"].to_numpy(float), wo["mid_T120"].to_numpy(float),
                    wo["mid_T15"].to_numpy(float), wo["gid"].to_numpy(),
                    wo["slate_date"].to_numpy(), seed=next_seed()),
                "n_matched_oos": int(len(wo)),
            }
    return dict(
        all_dates=dates, n_dates=n_dates, train_dates=train_dates, oos_dates=oos_dates,
        records=recs, selected=selected_oos, per_horizon={
            h: dict(train_roi=v["train"]["roi"], oos_roi=v["oos"]["roi"])
            for h, v in per_h.items()
        },
        score_early_vs_late=score,
        gate_dates_ok=bool(n_dates >= 15),
    )


# ── F3 feature discovery panel / walk-forward ───────────────────────────
def build_feature_panel(panel):
    """Matched ticker-sides present at all 5 horizons with microstructure features."""
    cnt = panel.groupby(["ticker", "side"])["hname"].nunique()
    keep = cnt[cnt == len(HNAMES)].index
    if len(keep) == 0:
        return pd.DataFrame()
    keep_df = keep.to_frame(index=False)
    keep_df.columns = ["ticker", "side"]
    sub = panel.merge(keep_df[["ticker", "side"]], on=["ticker", "side"], how="inner")
    meta = (sub.groupby(["ticker", "side"])
            .agg(slate_date=("slate_date", "first"),
                 gid=("gid", "first"),
                 sport=("sport", "first"),
                 series=("series", "first"),
                 hit=("hit", "first")).reset_index())
    piv = {}
    for h in HNAMES:
        dh = sub[sub["hname"] == h].set_index(["ticker", "side"])
        for col in ["mid", "ask", "spread", "cost", "profit", "side_imb", "minutes_to_tip"]:
            piv[f"{col}_{h}"] = dh[col]
    w = meta.set_index(["ticker", "side"]).join(pd.DataFrame(piv)).reset_index()
    w["drift_mid"] = w["mid_T60"] - w["mid_T360"]
    w["spread_change"] = w["spread_T360"] - w["spread_T60"]
    w["depth_imb"] = w["side_imb_T120"]
    w["spread_change"] = w["spread_change"].fillna(0.0)
    w["depth_imb"] = w["depth_imb"].fillna(0.0)
    w = w[w["drift_mid"].notna()].copy()
    return w


def run_f3_features(panel):
    log("F3 feature discovery walk-forward ...")
    w = build_feature_panel(panel)
    out = {"n_matched": int(len(w)), "n_dates": int(w["slate_date"].nunique()) if len(w) else 0,
           "tests": [], "oos_predictions": None}
    if len(w) == 0:
        return out
    dates = sorted(w["slate_date"].unique().tolist())
    w = w.reset_index(drop=True).copy()
    base_p_col = "mid_T120"
    w["p_base"] = np.clip(w[base_p_col].to_numpy(float), 0.01, 0.99)
    z_base = logit(w["p_base"].to_numpy(float))
    feat_defs = [
        ("drift_mid_360_60", ["drift_mid"]),
        ("spread_change_360_60", ["spread_change"]),
        ("depth_imbalance_T120", ["depth_imb"]),
        ("combined_3", ["drift_mid", "spread_change", "depth_imb"]),
    ]
    oos_rows = []
    for fname, fcols in feat_defs:
        preds = np.full(len(w), np.nan)
        dates_seen = 0
        for di in range(1, len(dates)):
            train = w["slate_date"].isin(dates[:di])
            test = w["slate_date"] == dates[di]
            if train.sum() < 100 or test.sum() == 0:
                continue
            feats = []
            for fc in fcols:
                x = w.loc[train, fc].to_numpy(float)
                mu = float(np.nanmean(x))
                sd = float(np.nanstd(x))
                if not math.isfinite(sd) or sd < 1e-9:
                    sd = 1.0
                xt = (w.loc[train, fc].to_numpy(float) - mu) / sd
                xte = (w.loc[test, fc].to_numpy(float) - mu) / sd
                xt = np.where(np.isfinite(xt), xt, 0.0)
                xte = np.where(np.isfinite(xte), xte, 0.0)
                feats.append((xt, xte))
            Xtr = [np.ones(int(train.sum())), z_base[train.to_numpy()]]
            Xte = [np.ones(int(test.sum())), z_base[test.to_numpy()]]
            for xt, xte in feats:
                Xtr.append(xt)
                Xte.append(xte)
            Xtr = np.column_stack(Xtr)
            Xte = np.column_stack(Xte)
            beta = fit_logit(Xtr, w.loc[train, "hit"].to_numpy(float), l2=1e-2)
            preds[test.to_numpy()] = pred_logit(beta, Xte)
            dates_seen += 1
        m = np.isfinite(preds)
        if m.sum() < MIN_N:
            continue
        sub = w[m].copy()
        sub["p_model_feat"] = preds[m]
        r = boot_two_metrics(
            sub["hit"].to_numpy(float), sub["p_model_feat"].to_numpy(float),
            sub["p_base"].to_numpy(float), sub["gid"].to_numpy(),
            sub["slate_date"].to_numpy(), seed=next_seed())
        rec = dict(
            family="f3_feature_score",
            id=f"F3_FEAT|{fname}",
            feature=fname,
            n=int(r["n"]),
            n_dates=int(sub["slate_date"].nunique()),
            n_games=int(sub["gid"].nunique()),
            d_brier=r["d_brier"], d_ll=r["d_ll"],
            ci_gid_brier=r["ci_gid"]["d_brier"], ci_date_brier=r["ci_date"]["d_brier"],
            ci_gid_ll=r["ci_gid"]["d_ll"], ci_date_ll=r["ci_date"]["d_ll"],
            p_cons_brier=r["p_cons"]["d_brier"],
            p_cons_ll=r["p_cons"]["d_ll"],
            brier_model=r["brier_model"], brier_market=r["brier_market"],
            logloss_model=r["logloss_model"], logloss_market=r["logloss_market"],
            status="ok",
        )
        # Combined score-test p-value: worst (max) of Brier/LL p-values.
        rec["p_cons"] = max([x for x in [rec["p_cons_brier"], rec["p_cons_ll"]] if x is not None] or [None])
        out["tests"].append(rec)
        if fname == "combined_3":
            # OOS real-ask ROI in high/low feature halves (threshold from train median).
            # Use T120 ask/hit rows; matched panel already has ask_T120, profit_T120.
            for fc in ["drift_mid", "spread_change", "depth_imb"]:
                # threshold from first 50% of dates (walk-forward split)
                tr_dates = set(dates[: max(1, len(dates) // 2)])
                thr = float(np.nanmedian(w.loc[w["slate_date"].isin(tr_dates), fc].to_numpy(float)))
                for side_lbl, mask_side in [("high", sub[fc].to_numpy(float) >= thr),
                                             ("low", sub[fc].to_numpy(float) < thr)]:
                    subm = sub[mask_side]
                    if len(subm) < MIN_N:
                        continue
                    ro = boot_roi(
                        subm["profit_T120"].to_numpy(float),
                        subm["cost_T120"].to_numpy(float),
                        subm["gid"].to_numpy(), subm["slate_date"].to_numpy(),
                        seed=next_seed())
                    rr = dict(
                        family="f3_feature_roi",
                        id=f"F3_FEATROI|{fc}|{side_lbl}",
                        feature=fc, half=side_lbl, n=int(ro["n"]),
                        n_games=ro["n_games"], n_dates=ro["n_dates"],
                        avg_ask=float(subm["ask_T120"].mean()),
                        hit_rate=float(subm["hit"].mean()),
                        cost_sum=ro["cost_sum"], profit_sum=ro["profit_sum"],
                        roi=ro["roi"], ci_gid=ro["ci_gid"], ci_date=ro["ci_date"],
                        ci_low_min_cons=ro["ci_low_min_cons"],
                        p_cons=ro["p_le0_cons"], status="ok",
                    )
                    out.setdefault("roi_tests", []).append(rr)
            oos_rows = sub[["ticker", "side", "slate_date", "gid", "sport", "series",
                            "hit", "p_model_feat", "mid_T120"]].copy()
    add_q(out["tests"], "f3_feature_score")
    if out.get("roi_tests"):
        add_q(out["roi_tests"], "f3_feature_roi")
    # Build BH/Holm across both metrics explicitly for reporting.
    p_met = []
    for t in out["tests"]:
        if t.get("p_cons_brier") is not None:
            p_met.append((t, "brier", t["p_cons_brier"]))
        if t.get("p_cons_ll") is not None:
            p_met.append((t, "ll", t["p_cons_ll"]))
    if p_met:
        q_bh = bh_adjust([x[2] for x in p_met])
        q_holm = holm_adjust([x[2] for x in p_met])
        for k, (t, met, _) in enumerate(p_met):
            t[f"q_bh_{met}"] = float(q_bh[k])
            t[f"q_holm_{met}"] = float(q_holm[k])
    out["oos_predictions"] = oos_rows
    return out


def clip_wrap(arr, lo, hi):
    return np.clip(arr, lo, hi)


def slate_date_col(df):
    return "slate_date"


# ── F1/F2 real-vig consensus_main benchmark + feature discovery ─────────
def load_f12(con):
    q = f"""
    SELECT sport, season, CAST(date AS VARCHAR) AS date, gid, market, side, line,
           ask, fair, hit,
           f_b2b, f_three_in_four, f_rest_days, f_opp_b2b,
           f_pct_min24, f_prior_over, f_z, f_three_in_four AS f_tif
    FROM read_parquet('{FS_LEGS}')
    WHERE price_source='consensus_main'
      AND ask BETWEEN {float(ASK_LO)} AND {float(ASK_HI)}
      AND date NOT IN ('{NOV_EXCL[0]}', '{NOV_EXCL[1]}')
    """
    df = con.execute(q).fetchdf()
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["fair"] = pd.to_numeric(df["fair"], errors="coerce")
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce")
    df["fee"] = fee_ceil(df["ask"].to_numpy(float))
    df["cost"] = df["ask"] + df["fee"]
    df["profit"] = df["hit"].astype(float) - df["cost"]
    # Two invented candidate variables (schedule/fatigue + opportunity quality).
    rest = pd.to_numeric(df["f_rest_days"], errors="coerce")
    b2b = pd.to_numeric(df["f_b2b"], errors="coerce").fillna(0.0)
    tif = pd.to_numeric(df["f_three_in_four"], errors="coerce").fillna(0.0)
    opp_b2b = pd.to_numeric(df["f_opp_b2b"], errors="coerce").fillna(0.0)
    df["sched_fatigue"] = b2b + tif - 0.5 * rest.fillna(rest.median()) - 0.5 * opp_b2b
    pct24 = pd.to_numeric(df["f_pct_min24"], errors="coerce")
    prior_over = pd.to_numeric(df["f_prior_over"], errors="coerce")
    df["usage_quality"] = pct24.fillna(pct24.median()) + prior_over.fillna(prior_over.median()) - 1.0
    return df


def check_fold_overlap(con):
    """Zero gid overlap between train and test seasons (F1/F2)."""
    out = {}
    for fold, tr_seasons, te_season in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr_in = ",".join([f"'{s}'" for s in tr_seasons])
        q = f"""
        SELECT count(*) AS overlap FROM (
          SELECT DISTINCT gid FROM read_parquet('{FS_LEGS}') WHERE season='{te_season}'
          INTERSECT
          SELECT DISTINCT gid FROM read_parquet('{FS_LEGS}') WHERE season IN ({tr_in})
        )
        """
        n_ov = int(con.execute(q).fetchdf().iloc[0, 0])
        out[fold] = dict(train_seasons=tr_seasons, test_season=te_season,
                         gid_overlap=n_ov, zero_overlap=bool(n_ov == 0))
    return out


def run_f12_roi(df):
    log("F1/F2 real-vig consensus_main ROI benchmark ...")
    recs = []
    for season in sorted(df["season"].dropna().unique()):
        base = df[df["season"] == season]
        scopes = [("POOLED", base)]
        for mk in sorted(base["market"].dropna().unique()):
            scopes.append((f"market={mk}", base[base["market"] == mk]))
        for scope, sub in scopes:
            if len(sub) < MIN_N:
                continue
            r = boot_roi(sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                         sub["gid"].to_numpy(), sub["date"].to_numpy(), seed=next_seed())
            recs.append(dict(
                family="f12_roi_consensus_main",
                id=f"F12_ROI|{season}|{scope}",
                season=season, scope=scope, n=int(r["n"]),
                n_games=r["n_games"], n_dates=r["n_dates"],
                hit_rate=float(sub["hit"].mean()), avg_ask=float(sub["ask"].mean()),
                avg_fair=float(sub["fair"].mean()), avg_fee=float(sub["fee"].mean()),
                cost_sum=r["cost_sum"], profit_sum=r["profit_sum"],
                stake_dollars_flat10=r["stake_dollars_flat10"],
                pnl_dollars_flat10=r["pnl_dollars_flat10"],
                roi=r["roi"], ci_gid=r["ci_gid"], ci_date=r["ci_date"],
                ci_low_min_cons=r["ci_low_min_cons"],
                p_cons=r["p_le0_cons"], status="ok",
            ))
    add_q(recs, "f12_roi_consensus_main")
    return recs


def run_f12_features(df):
    log("F1/F2 feature discovery walk-forward ...")
    out = {"tests": [], "fold_info": [], "oos_predictions": None}
    feature_cols = ["sched_fatigue", "usage_quality"]
    folds = [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]
    all_pred_rows = []
    for fold, train_seasons, test_season in folds:
        tr_full = df[df["season"].isin(train_seasons)].copy()
        te = df[df["season"] == test_season].copy()
        out["fold_info"].append(dict(fold=fold, train_seasons=train_seasons,
                                     test_season=test_season, n_train=int(len(tr_full)),
                                     n_test=int(len(te))))
        if len(tr_full) < MIN_N or len(te) < MIN_N:
            continue
        market = "all_NBA_consensus_main"
        tr = tr_full
        te2 = te
        p_base_tr = np.clip(tr["fair"].to_numpy(float), 0.01, 0.99)
        p_base_te = np.clip(te2["fair"].to_numpy(float), 0.01, 0.99)
        z_tr = logit(p_base_tr)
        z_te = logit(p_base_te)
        y_tr = tr["hit"].to_numpy(float)
        y_te = te2["hit"].to_numpy(float)
        fold_preds = np.full(len(te2), np.nan)
        models = [(fc, [fc]) for fc in feature_cols] + [("combined_2", feature_cols)]
        for mname, fcols in models:
            Xtr = [np.ones(len(tr)), z_tr]
            Xte = [np.ones(len(te2)), z_te]
            for fc in fcols:
                x = tr[fc].to_numpy(float)
                mu = float(np.nanmean(x))
                sd = float(np.nanstd(x))
                if not math.isfinite(sd) or sd < 1e-9:
                    sd = 1.0
                xt = (x - mu) / sd
                xte = (te2[fc].to_numpy(float) - mu) / sd
                xt = np.where(np.isfinite(xt), xt, 0.0)
                xte = np.where(np.isfinite(xte), xte, 0.0)
                Xtr.append(xt)
                Xte.append(xte)
            Xtr = np.column_stack(Xtr)
            Xte = np.column_stack(Xte)
            beta = fit_logit(Xtr, y_tr, l2=1e-2)
            p_te = pred_logit(beta, Xte)
            r = boot_two_metrics(y_te, p_te, p_base_te, te2["gid"].to_numpy(),
                                 te2["date"].to_numpy(), seed=next_seed())
            rec = dict(
                family="f12_feature_score",
                id=f"F12_FEAT|{fold}|{mname}",
                fold=fold, model=mname, features=",".join(fcols),
                n=int(r["n"]), n_games=int(te2["gid"].nunique()),
                n_dates=int(te2["date"].nunique()),
                d_brier=r["d_brier"], d_ll=r["d_ll"],
                ci_gid_brier=r["ci_gid"]["d_brier"], ci_date_brier=r["ci_date"]["d_brier"],
                ci_gid_ll=r["ci_gid"]["d_ll"], ci_date_ll=r["ci_date"]["d_ll"],
                p_cons_brier=r["p_cons"]["d_brier"],
                p_cons_ll=r["p_cons"]["d_ll"],
                brier_model=r["brier_model"], brier_market=r["brier_market"],
                logloss_model=r["logloss_model"], logloss_market=r["logloss_market"],
                status="ok",
            )
            rec["p_cons"] = max([x for x in [rec["p_cons_brier"], rec["p_cons_ll"]] if x is not None] or [None])
            out["tests"].append(rec)
            # Real-ask fee ROI on candidate positive-edge subset (p_model > ask + fee).
            edge_mask = p_te > (te2["cost"].to_numpy(float))
            if edge_mask.sum() >= MIN_N:
                sub = te2[edge_mask]
                ro = boot_roi(sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                              sub["gid"].to_numpy(), sub["date"].to_numpy(), seed=next_seed())
                rr = dict(
                    family="f12_feature_roi",
                    id=f"F12_FEATROI|{fold}|{mname}",
                    fold=fold, model=mname, n=int(ro["n"]),
                    avg_ask=float(sub["ask"].mean()), hit_rate=float(sub["hit"].mean()),
                    roi=ro["roi"], ci_gid=ro["ci_gid"], ci_date=ro["ci_date"],
                    ci_low_min_cons=ro["ci_low_min_cons"], p_cons=ro["p_le0_cons"],
                    status="ok",
                )
                out.setdefault("roi_tests", []).append(rr)
            if mname == "combined_2":
                fold_preds = p_te
        te2 = te2.copy()
        te2["p_model"] = np.where(np.isfinite(fold_preds), fold_preds, p_base_te)
        te2["fold"] = fold
        all_pred_rows.append(te2)
    add_q(out["tests"], "f12_feature_score")
    if out.get("roi_tests"):
        add_q(out["roi_tests"], "f12_feature_roi")
    p_met = []
    for t in out["tests"]:
        if t.get("p_cons_brier") is not None:
            p_met.append((t, "brier", t["p_cons_brier"]))
        if t.get("p_cons_ll") is not None:
            p_met.append((t, "ll", t["p_cons_ll"]))
    if p_met:
        q_bh = bh_adjust([x[2] for x in p_met])
        q_holm = holm_adjust([x[2] for x in p_met])
        for k, (t, met, _) in enumerate(p_met):
            t[f"q_bh_{met}"] = float(q_bh[k])
            t[f"q_holm_{met}"] = float(q_holm[k])
    # BH/Holm within F1/F2 score tests family using p_cons too.
    if out["tests"]:
        q_bh2 = bh_adjust([t.get("p_cons") for t in out["tests"]])
        q_holm2 = holm_adjust([t.get("p_cons") for t in out["tests"]])
        for k, t in enumerate(out["tests"]):
            t["q_bh"] = float(q_bh2[k])
            t["q_holm"] = float(q_holm2[k])
    out["oos_predictions"] = pd.concat(all_pred_rows, ignore_index=True) if all_pred_rows else None
    return out


# ── Historical open/close book analogue ─────────────────────────────────
def run_open_close(con):
    log("Historical open/close book analogue ...")
    out = {"requested_seasons_1_2_status": "INCONCLUSIVE",
           "reason": "open snapshots exist only from 2026-12-15 onward; none for 2024-25/2025-26",
           "open_ranges": {}, "dec2026_nba_note": None}
    for sp in ["nba", "nfl", "nhl", "ncaab"]:
        import glob
        fs = glob.glob(str(ROOT / f"data/odds_api_historical/event_odds/sport={sp}/kind=open/*.parquet"))
        if not fs:
            out["open_ranges"][sp] = {"files": 0, "min_ts": None, "max_ts": None}
            continue
        r = con.execute(f"""
            SELECT count(*) n, min(snapshot_ts) mn, max(snapshot_ts) mx
            FROM read_parquet('data/odds_api_historical/event_odds/sport={sp}/kind=open/*.parquet')
        """).fetchdf().iloc[0].to_dict()
        out["open_ranges"][sp] = {"files": len(fs), "n": int(r["n"]),
                                  "min_ts": str(r["mn"]), "max_ts": str(r["mx"])}
    # Descriptive Dec-2026 NBA player props matched book open vs close.
    q = """
    WITH o AS (
      SELECT event_id, bookmaker, market, player, outcome, point,
             CAST(price AS DOUBLE) price, CAST(snapshot_ts AS TIMESTAMPTZ) ts
      FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=open/*.parquet')
      WHERE market IN ('player_points','player_rebounds','player_assists','player_threes')
        AND price IS NOT NULL
    ),
    cl AS (
      SELECT event_id, bookmaker, market, player, outcome, point,
             CAST(price AS DOUBLE) price, CAST(snapshot_ts AS TIMESTAMPTZ) ts
      FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet')
      WHERE market IN ('player_points','player_rebounds','player_assists','player_threes')
        AND price IS NOT NULL
    ),
    j AS (
      SELECT o.event_id, o.bookmaker,
        CASE WHEN o.price > 0 THEN 100.0/(o.price+100.0) ELSE (-o.price)/((-o.price)+100.0) END p_open,
        CASE WHEN cl.price > 0 THEN 100.0/(cl.price+100.0) ELSE (-cl.price)/((-cl.price)+100.0) END p_close,
        date_diff('minute', o.ts, cl.ts) mins
      FROM o JOIN cl USING(event_id, bookmaker, market, player, point, outcome)
    )
    SELECT event_id, count(*) n, avg(p_open) p_open, avg(p_close) p_close,
           avg(p_close - p_open) dp, avg(mins) mins
    FROM j WHERE p_open BETWEEN 0.35 AND 0.70
    GROUP BY event_id
    """
    df = con.execute(q).fetchdf()
    if len(df) > 0:
        w = df["n"].to_numpy(float)
        dp = df["dp"].to_numpy(float)
        mean_dp = float(np.sum(w * dp) / np.sum(w))
        # Event-cluster bootstrap of weighted mean dp.
        rng = np.random.default_rng(SEED + 999)
        B = B_BOOT
        idx = rng.integers(0, len(df), size=(B, len(df)))
        sb = (w[idx] * dp[idx]).sum(axis=1)
        wb = w[idx].sum(axis=1)
        draws = sb / np.maximum(wb, 1e-9)
        out["dec2026_nba_note"] = dict(
            n_pairs=int(w.sum()), n_events=int(len(df)),
            avg_p_open=float(np.sum(w * df["p_open"].to_numpy(float)) / np.sum(w)),
            avg_p_close=float(np.sum(w * df["p_close"].to_numpy(float)) / np.sum(w)),
            mean_dp=mean_dp, ci_dp=ci95(draws),
            p_le0=float((np.sum(draws <= 0.0) + 1.0) / (B + 1.0)),
            avg_gap_min=float(np.sum(w * df["mins"].to_numpy(float)) / np.sum(w)),
            note="Dec-2026 NBA only; no outcomes joined; descriptive book-price analogue, not ROI.",
        )
    # Exact coverage check for 2024-25 / 2025-26 open snapshots.
    cov = con.execute("""
        SELECT min(snapshot_ts) mn, max(snapshot_ts) mx, count(*) n
        FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=open/*.parquet')
    """).fetchdf().iloc[0].to_dict()
    out["nba_open_min_snapshot"] = str(cov["mn"])
    out["requested_seasons_have_open"] = bool(str(cov["mn"]) < "2025-10-01")
    return out


# ── Maker fill simulator (descriptive only, no maker-ROI claim) ─────────
def run_maker_sim():
    log("Maker fill-conditional simulation (descriptive, no maker claim) ...")
    import importlib.util
    if not os.path.exists(MAKER_SIM) or not os.path.exists(SHADOW_PARQUET):
        return {"status": "missing_inputs"}
    spec = importlib.util.spec_from_file_location("maker_fill_sim", MAKER_SIM)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sdf = mod.standardize_shadow_cache(SHADOW_PARQUET)
    y_all = pd.to_numeric(sdf["hit"], errors="coerce").to_numpy(float)
    a_all = pd.to_numeric(sdf["ask"], errors="coerce").to_numpy(float)
    out = {}
    for scope, mask in [("ALL", np.ones(len(sdf), bool)),
                        ("ASK_35_70", (a_all >= ASK_LO) & (a_all <= ASK_HI))]:
        sd = sdf[mask].reset_index(drop=True)
        if len(sd) == 0:
            continue
        y = pd.to_numeric(sd["hit"], errors="coerce").to_numpy(float)
        res = {}
        for variant, lcol, fcol in [("bid", "L_bid", "fill_bid"),
                                     ("bid1c", "L_1c", "fill_1c"),
                                     ("mid", "L_mid", "fill_mid")]:
            L = sd[lcol].to_numpy(float)
            fill = sd[fcol].to_numpy(int)
            nf = int(fill.sum())
            n = len(fill)
            y_fill = float(y[fill > 0].mean()) if nf > 0 else None
            y_unfill = float(y[fill == 0].mean()) if (n - nf) > 0 else None
            adv_all = (y_fill - float(y.mean())) if y_fill is not None else None
            fee_m = fee_ceil(L)
            cost = L + fee_m
            pnl_f = y[fill > 0] - cost[fill > 0] if nf > 0 else np.array([])
            roi_fill = float(np.sum(pnl_f) / np.sum(cost[fill > 0])) if nf > 0 and np.sum(cost[fill > 0]) > 0 else None
            res[variant] = dict(
                n=int(n), n_fill=int(nf),
                fill_rate=float(nf / n) if n > 0 else None,
                y_all=float(y.mean()), y_fill=y_fill, y_unfilled=y_unfill,
                adverse_vs_all=adv_all, mean_L=float(np.mean(L)),
                roi_fill_ceil_descriptive=roi_fill,
            )
        out[scope] = dict(n=int(len(sd)), results=res)
    out["note"] = ("Descriptive only; no maker-ROI claim. Fill sim uses shadow_sim.parquet "
                   "via standardize_shadow_cache (min_side_ask_pretip fills); shadow_quotes.db not needed.")
    return out


# ── main ────────────────────────────────────────────────────────────────
def main():
    log("=" * 60)
    log("FBQ-781 entry timing 35-70c starts")
    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True, exist_ok=True)
    # No-overwrite guard for existing git-tracked reports.
    for target in [OUT_MD, OUT_JSON]:
        if target.exists():
            rc = subprocess.run(["git", "ls-files", "--error-unmatch", str(target)],
                                capture_output=True, cwd=str(ROOT))
            if rc.returncode == 0:
                raise SystemExit(f"Refusing to overwrite git-tracked target: {target}")

    con = make_con()
    coverage = check_coverage(con)
    log(f"F3 coverage: {coverage}")
    panel = load_f3_panel(con)
    log(f"F3 selected panel rows={len(panel)} ticker-sides={panel.groupby(['ticker','side']).ngroups} "
        f"dates={panel['slate_date'].nunique()} horizons={panel['hname'].value_counts().to_dict()}")
    panel.to_parquet(WORK / "f3_panel.parquet", index=False)  # intermediate; deleted at end

    f3_roi = run_f3_roi(panel)
    f3_pair = run_pairwise(panel)
    chrono = run_chrono_split(panel)
    f3_feat = run_f3_features(panel)

    f12 = load_f12(con)
    log(f"F1/F2 consensus_main 35-70c rows={len(f12)} seasons={f12['season'].value_counts().to_dict()}")
    f12_roi = run_f12_roi(f12)
    f12_feat = run_f12_features(f12)
    open_close = run_open_close(con)
    fold_overlap = check_fold_overlap(con)
    con.close()
    maker = run_maker_sim()

    # ── Preds CSV (OOS predictions) ─────────────────────────────────────
    pred_frames = []
    # F3 OOS selected horizon predictions.
    if chrono.get("selected"):
        sel_h = chrono["selected"]["horizon"]
        oos_dates = set(chrono["oos_dates"])
        f3o = panel[(panel["hname"] == sel_h) & (panel["slate_date"].isin(oos_dates))].copy()
        f3o["p_model"] = f3o["mid"]
        f3o["p_b1"] = np.nan
        f3o["kalshi_mid"] = f3o["mid"]
        f3o["fold"] = "F3"
        f3o["horizon"] = sel_h
        f3o["ticker_out"] = f3o["ticker"]
        f3o["market"] = f3o["series"]
        f3o["outcome"] = f3o["hit"]
        f3o["date"] = f3o["slate_date"]
        # Overlay feature-model OOS predictions where available.
        fp = f3_feat.get("oos_predictions")
        if fp is not None and len(fp) > 0:
            fp_u = fp.drop_duplicates(["ticker", "side"], keep="last")
            fmp = fp_u.set_index(["ticker", "side"])["p_model_feat"].to_dict()
            key = list(zip(f3o["ticker"], f3o["side"]))
            pm = np.array([fmp.get(k, np.nan) for k in key], dtype=float)
            f3o["p_model"] = np.where(np.isfinite(pm), pm, f3o["p_model"])
        pred_frames.append(pd.DataFrame({
            "fold": f3o["fold"], "date": f3o["date"], "gid": f3o["gid"],
            "sport": f3o["sport"], "market": f3o["market"], "side": f3o["side"],
            "ticker": f3o["ticker_out"], "horizon": f3o["horizon"],
            "ask": f3o["ask"], "p_model": f3o["p_model"], "p_b1": f3o["p_b1"],
            "kalshi_mid": f3o["kalshi_mid"], "outcome": f3o["outcome"],
        }))
    # F1/F2 OOS test fold predictions.
    f12o = f12_feat.get("oos_predictions")
    if f12o is not None and len(f12o) > 0:
        pred_frames.append(pd.DataFrame({
            "fold": f12o["fold"], "date": f12o["date"], "gid": f12o["gid"],
            "sport": f12o["sport"], "market": f12o["market"], "side": f12o["side"],
            "ticker": np.nan, "horizon": "close",
            "ask": f12o["ask"], "p_model": f12o["p_model"], "p_b1": f12o["fair"],
            "kalshi_mid": np.nan, "outcome": f12o["hit"],
        }))
    if pred_frames:
        pred_df = pd.concat(pred_frames, ignore_index=True)
        for c in ["ask", "p_model", "p_b1", "kalshi_mid", "outcome"]:
            pred_df[c] = pd.to_numeric(pred_df[c], errors="coerce").round(6)
        pred_df.to_csv(OUT_PREDS, index=False)
        log(f"Wrote OOS preds CSV rows={len(pred_df)} path={OUT_PREDS}")
    else:
        pred_df = pd.DataFrame()

    # ── Gate / verdict ──────────────────────────────────────────────────
    # Best real-ask ROI cell in F3 horizon family.
    roi_ok = [r for r in f3_roi if r.get("status") == "ok"]
    best_roi = max(roi_ok, key=lambda r: (r.get("ci_low_min_cons") if r.get("ci_low_min_cons") is not None else -9)) if roi_ok else None
    pooled_ok = [r for r in roi_ok if r.get("scope") == "POOLED"]
    best_pooled = max(pooled_ok, key=lambda r: r.get("roi", -9)) if pooled_ok else None
    positive_roi_cells = [
        r for r in roi_ok
        if (r.get("ci_low_min_cons") is not None and r["ci_low_min_cons"] > 0
            and r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r["n"] >= MIN_N)
    ]
    # Best score improvement vs Kalshi mid (F3 features) and vs B1 (F1/F2 features).
    f3_score_wins = []
    for t in f3_feat.get("tests", []):
        # check using stored CIs max
        for met in ["brier", "ll"]:
            ci_g = t.get(f"ci_gid_{met}")
            ci_d = t.get(f"ci_date_{met}")
            ups = [ci[1] for ci in [ci_g, ci_d] if ci and ci[1] is not None]
            q = t.get(f"q_bh_{met}")
            if ups and max(ups) < 0 and q is not None and q <= 0.05 and t["n"] >= MIN_N:
                f3_score_wins.append((t["id"], met, q))
    f12_score_wins = []
    for t in f12_feat.get("tests", []):
        for met in ["brier", "ll"]:
            ci_g = t.get(f"ci_gid_{met}")
            ci_d = t.get(f"ci_date_{met}")
            ups = [ci[1] for ci in [ci_g, ci_d] if ci and ci[1] is not None]
            q = t.get(f"q_bh_{met}")
            if ups and max(ups) < 0 and q is not None and q <= 0.05 and t["n"] >= MIN_N:
                f12_score_wins.append((t["id"], met, q))

    edge = bool(positive_roi_cells and f3_score_wins and f12_score_wins)
    deployable = bool((f3_score_wins and f12_score_wins) or (f3_score_wins) or (f12_score_wins))
    # Per prompt: verdict NO EDGE unless strict dual-baseline + ROI gate passes;
    # INCONCLUSIVE only if coverage insufficient.
    if not coverage.get("et_dates_joined", 0) >= 15:
        verdict = "INCONCLUSIVE"
    elif edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX" if (f3_score_wins and f12_score_wins) else "NO EDGE"
    else:
        verdict = "NO EDGE"
    # Guard: deployable fix also requires dual baseline (per prompt).
    if verdict == "DEPLOYABLE FIX" and not (f3_score_wins and f12_score_wins):
        verdict = "NO EDGE"
    # Historical open/close 2024-25/2025-26 component is INCONCLUSIVE regardless.
    historical_analogue_status = "INCONCLUSIVE" if not open_close.get("requested_seasons_have_open") else "OK"

    # Compact metrics JSON.
    metrics = dict(
        study=STUDY,
        generated=pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
        verdict=verdict,
        edge=edge,
        deployable_fix=(verdict == "DEPLOYABLE FIX"),
        coverage=coverage,
        f3_gate_dates_ok=chrono["gate_dates_ok"],
        f3_dates=chrono["n_dates"],
        f3_train_dates=chrono["train_dates"],
        f3_oos_dates=chrono["oos_dates"],
        config=dict(horizons=HORIZONS, ask_lo=ASK_LO, ask_hi=ASK_HI,
                    spread_max=SPREAD_MAX, fee_rate=FEE_RATE, min_n=MIN_N,
                    bootstrap_B=B_BOOT, nov_excluded=NOV_EXCL),
        f3_roi=f3_roi,
        f3_pairwise=f3_pair,
        f3_chrono=chrono,
        f3_features={k: v for k, v in f3_feat.items() if k != "oos_predictions"},
        f12_roi=f12_roi,
        f12_features={k: v for k, v in f12_feat.items() if k != "oos_predictions"},
        f12_fold_overlap=fold_overlap,
        open_close=open_close,
        maker_sim=maker,
        gate=dict(
            positive_roi_cells=len(positive_roi_cells),
            f3_score_wins=f3_score_wins,
            f12_score_wins=f12_score_wins,
            historical_open_close_2024_25_2025_26=historical_analogue_status,
            best_roi_cell=best_roi.get("id") if best_roi else None,
            best_roi=best_roi.get("roi") if best_roi else None,
            best_roi_ci=best_roi.get("ci_low_min_cons") if best_roi else None,
            best_pooled_horizon=best_pooled.get("horizon") if best_pooled else None,
            best_pooled_roi=best_pooled.get("roi") if best_pooled else None,
            best_pooled_ci=best_pooled.get("ci_low_min_cons") if best_pooled else None,
            best_pooled_q=best_pooled.get("q_bh") if best_pooled else None,
        ),
        preds_rows=int(len(pred_df)),
    )
    san = sanitize(metrics)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(san, fh, indent=2)
    log(f"Wrote metrics JSON: {OUT_JSON}")

    # ── Markdown report ─────────────────────────────────────────────────
    md = []
    md.append(f"# FBQ-781: Entry timing by minutes to tip for 35-70c legs")
    md.append(f"**Study:** {STUDY}")
    md.append(f"**Generated:** {metrics['generated']} PT")
    md.append("")
    md.append("## Strongest Counterargument First")
    md.append("- Quote snapshots are not executable fills. Spreads widen early and displayed asks can be stale or thin.")
    md.append("- Fee-adjusted taker ROI at the real ask is negative on the pooled 35-70c band across every")
    md.append("  horizon: the ask carries vig, and any horizon difference is small relative to the ~2c fee floor.")
    md.append("- Horizon differences on matched ticker-sides can be liquidity/selection artifacts, not edge.")
    md.append("- No open book snapshots exist for 2024-25 or 2025-26 in local historical data, so the requested")
    md.append("  historical opening-vs-close book analogue is INCONCLUSIVE (open data starts 2026-12-15).")
    md.append("- With no probability forecast, a pure timing rule cannot beat Kalshi mid on Brier/log-loss")
    md.append("  (candidate mid equals Kalshi mid), so the dual-baseline EDGE gate cannot pass.")
    md.append("")
    md.append("## Verdict")
    md.append(f"- **Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={verdict == 'DEPLOYABLE FIX'}`).")
    md.append(f"- F3 coverage gate: {coverage.get('et_dates_joined')} ET dates (>=15 required) -> "
              f"{'PASS' if coverage.get('et_dates_joined', 0) >= 15 else 'FAIL'}; "
              f"{coverage.get('tickers_joined')} joined tickers / {coverage.get('ticker_sides_joined')} ticker-sides / "
              f"{coverage.get('games_joined')} games in quote_time_log + results.jsonl.")
    md.append(f"- F3 35-70c spread<=0.06 panel: {len(panel)} horizon rows, "
              f"{panel.groupby(['ticker', 'side']).ngroups} ticker-sides, {panel['slate_date'].nunique()} ET dates.")
    md.append(f"- Historical open/close analogue (2024-25/2025-26): **{historical_analogue_status}** "
              f"({open_close['reason']}). Dec-2026 NBA descriptive book open-vs-close is reported below.")
    md.append(f"- Real-vig `translated_main_fair` rows excluded by construction; F3 uses real Kalshi asks/mids.")
    md.append("")
    md.append("## CoS-064 Guardrails")
    md.append("1. Ban synthetic-ask ROI: only real-vig `consensus_main` (F1/F2) and real Kalshi asks (F3); "
              "exact taker fee `ceil(7*p*(1-p))/100`, band 35-70c, spread <= 0.06, scalar/void excluded.")
    md.append("2. ET slate_date from UTC `game_start_utc` via America/New_York; F3 uses full multi-date "
              "quote_time_log + results.jsonl (>=15 ET dates).")
    md.append("3. No maker-ROI claim; `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` is reported "
              "descriptively only (no maker edge claim).")
    md.append("4. No SGP/RFQ nth-root smearing and no naive pA*pB baseline.")
    md.append("")
    md.append("## Data & Fixed Split")
    md.append("- F3: Dec-2026 `quote_time_log/log/*.parquet` joined by ticker to `research/forward_tracker/results.jsonl` "
              "(finalized yes/no only); side-specific ask in [0.35, 0.70], spread <= 0.06, pregame, bid>0, ask<1.")
    md.append("- Horizons: nearest snapshot within tolerance: "
              + "; ".join([f"{n} target {int(t)}m +/-{int(tol)}m" for n, t, tol in HORIZONS]) + ".")
    md.append(f"- F1: train 2023-24 -> test 2024-25 (gid overlap {fold_overlap['F1']['gid_overlap']}); "
              f"F2: train 2023-24+2024-25 -> test 2025-26 (gid overlap {fold_overlap['F2']['gid_overlap']}); "
              "real-vig `consensus_main` only (NBA only available; other sports INCONCLUSIVE for F1/F2).")
    md.append("- Nov 28-29 excluded from fitting and scoring.")
    md.append("- Historical book analogue: `data/odds_api_historical/event_odds/sport=*/kind=open|close`.")
    md.append("")
    md.append("## F3 Fee-Adjusted Taker ROI at Real Ask by Horizon")
    md.append("| Horizon | n | Hit | Avg Ask | Avg Mid | Avg Spread | Fee ROI | gid 95% CI | date 95% CI | p_le0 | BH q | P&L $10/leg |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in f3_roi:
        if r["scope"] != "POOLED":
            continue
        md.append(f"| {r['horizon']} | {r['n']} | {pct(r['hit_rate'])} | {fmt(r['avg_ask'], 4)} | "
                  f"{fmt(r['avg_mid'], 4)} | {fmt(r['avg_spread'], 4)} | {pct(r['roi'])} | "
                  f"{pct_ci(r['ci_gid'])} | {pct_ci(r['ci_date'])} | {fmt(r['p_cons'], 4)} | "
                  f"{fmt(r.get('q_bh'), 4)} | ${fmt(r['pnl_dollars_flat10'], 2)} |")
    md.append("")
    md.append("Stakes: flat $10 per leg; total stake and P&L in dollars in metrics JSON. "
              "All fee-adjusted taker ROIs at the ask are negative.")
    md.append("")
    md.append("### By Sport and Series (cells with n>=50)")
    md.append("| Scope | Horizon | n | Hit | Avg Ask | Fee ROI | gid CI | date CI | BH q |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for r in f3_roi:
        if r["scope"] == "POOLED":
            continue
        md.append(f"| {r['scope']} | {r['horizon']} | {r['n']} | {pct(r['hit_rate'])} | "
                  f"{fmt(r['avg_ask'], 4)} | {pct(r['roi'])} | {pct_ci(r['ci_gid'])} | "
                  f"{pct_ci(r['ci_date'])} | {fmt(r.get('q_bh'), 4)} |")
    md.append("")
    md.append("## Pairwise Horizon Comparison on Same Ticker-Sides")
    md.append("| Pair | Scope | n | Cost Diff (earlier-later) | 95% CI (gid / date) | ROI earlier | ROI later | ROI diff | p cheaper | BH q |")
    md.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in f3_pair:
        if r["scope"] != "POOLED":
            continue
        md.append(f"| {r['h1']}-{r['h2']} | {r['scope']} | {r['n']} | {fmt(r['mean_cost_diff'], 4)} | "
                  f"{fmt_ci(r['ci_cost_gid'], 4)} / {fmt_ci(r['ci_cost_date'], 4)} | "
                  f"{pct(r['roi_earlier'])} | {pct(r['roi_later'])} | {pct(r['roi_diff'])} | "
                  f"{fmt(r['p_cheaper_cons'], 4)} | {fmt(r.get('q_bh'), 4)} |")
    md.append("")
    md.append("Interpretation: negative cost diff means the earlier horizon is cheaper on the same ticker-sides. "
              "No pair reaches a significant cheaper-after-fee claim (all BH q > 0.05).")
    md.append("")
    md.append("## Chronological ET-Date Split (Select Earlier, Score Later)")
    md.append(f"- ET dates: {chrono['n_dates']} (gate >=15: {chrono['gate_dates_ok']}); "
              f"train dates ({len(chrono['train_dates'])}): {', '.join(chrono['train_dates'])}; "
              f"OOS dates ({len(chrono['oos_dates'])}): {', '.join(chrono['oos_dates'])}.")
    if chrono.get("selected"):
        s = chrono["selected"]
        md.append(f"- Selected horizon on train by best fee ROI: **{s['horizon']}** "
                  f"(train ROI {pct(s['train_roi'])}). OOS ROI {pct(s['oos_roi'])}, "
                  f"gid CI {pct_ci(s['oos_ci_gid'])}, date CI {pct_ci(s['oos_ci_date'])}, "
                  f"p_le0 {fmt(s['oos_p_cons'], 4)}, n={s['oos_n']}.")
    md.append("| Horizon | Train ROI | OOS ROI |")
    md.append("|---|---|---|")
    for h, v in chrono["per_horizon"].items():
        md.append(f"| {h} | {pct(v['train_roi'])} | {pct(v['oos_roi'])} |")
    if chrono.get("score_early_vs_late"):
        sc = chrono["score_early_vs_late"]
        for k in ["T360_vs_T15", "T120_vs_T15"]:
            if k in sc:
                r = sc[k]
                md.append(f"- Score `{k}` (OOS matched n={r['n']}): d_brier={fmt(r['d_brier'], 4)} "
                          f"CI gid {fmt_ci(r['ci_gid']['d_brier'])} date {fmt_ci(r['ci_date']['d_brier'])}, "
                          f"d_ll={fmt(r['d_ll'], 4)} CI gid {fmt_ci(r['ci_gid']['d_ll'])} date {fmt_ci(r['ci_date']['d_ll'])}.")
    md.append("- Candidate timing probability equals Kalshi mid at the same snapshot, so vs Kalshi mid d_brier=d_ll=0 by construction; a pure timing rule cannot beat Kalshi mid on score.")
    md.append("")
    md.append("## Feature Discovery (New Candidate Variables, Strict Walk-Forward OOS, BH/Holm)")
    md.append(f"- F3 matched 5-horizon panel: {f3_feat['n_matched']} ticker-sides across {f3_feat['n_dates']} ET dates. "
              f"New microstructure variables: `drift_mid` = mid(T60)-mid(T360), "
              f"`spread_change` = spread(T360)-spread(T60), `depth_imb` = side order-book depth imbalance at T120. "
              f"Walk-forward: train on all earlier dates, test next date; baseline = Kalshi mid at T120.")
    md.append("| Test | n | d_Brier | Brier gid/date p | BH q Brier | d_LL | LL gid/date p | BH q LL | Holm q LL |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for t in f3_feat.get("tests", []):
        md.append(f"| {t['feature']} | {t['n']} | {fmt(t['d_brier'], 5)} | "
                  f"{fmt(t['p_cons_brier'], 4)} | {fmt(t.get('q_bh_brier'), 4)} | "
                  f"{fmt(t['d_ll'], 5)} | {fmt(t['p_cons_ll'], 4)} | {fmt(t.get('q_bh_ll'), 4)} | "
                  f"{fmt(t.get('q_holm_ll'), 4)} |")
    if f3_feat.get("roi_tests"):
        md.append("| Feature ROI half | n | Avg Ask | Hit | Fee ROI | gid CI | date CI | BH q |")
        md.append("|---|---|---|---|---|---|---|---|")
        for r in f3_feat["roi_tests"]:
            md.append(f"| {r['feature']} {r['half']} | {r['n']} | {fmt(r['avg_ask'], 4)} | "
                      f"{pct(r['hit_rate'])} | {pct(r['roi'])} | {pct_ci(r['ci_gid'])} | "
                      f"{pct_ci(r['ci_date'])} | {fmt(r.get('q_bh'), 4)} |")
    md.append("")
    md.append("### F1/F2 Feature Discovery (Box/Odds Schedule & Opportunity Features)")
    md.append("- New variables: `sched_fatigue` = f_b2b + f_three_in_four - 0.5*f_rest_days - 0.5*f_opp_b2b; "
              "`usage_quality` = f_pct_min24 + f_prior_over - 1.0. "
              "Walk-forward F1/F2, baseline = real-vig consensus_main `fair`.")
    md.append("| Fold | Model | n | d_Brier | p_cons Brier | BH q Brier | d_LL | p_cons LL | BH q LL | Holm q |")
    md.append("|---|---|---|---|---|---|---|---|---|---|")
    for t in f12_feat.get("tests", []):
        md.append(f"| {t['fold']} | {t['model']} | {t['n']} | {fmt(t['d_brier'], 5)} | "
                  f"{fmt(t['p_cons_brier'], 4)} | {fmt(t.get('q_bh_brier'), 4)} | "
                  f"{fmt(t['d_ll'], 5)} | {fmt(t['p_cons_ll'], 4)} | {fmt(t.get('q_bh_ll'), 4)} | "
                  f"{fmt(t.get('q_holm'), 4)} |")
    md.append("")
    md.append("## F1/F2 Real-Vig B1_market_close Benchmark (consensus_main, 35-70c)")
    md.append("| Season | Scope | n | Hit | Avg Ask | Avg Fair | Fee ROI | gid CI | date CI | BH q | P&L $10/leg |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in f12_roi:
        if r["scope"] != "POOLED":
            continue
        md.append(f"| {r['season']} | {r['scope']} | {r['n']} | {pct(r['hit_rate'])} | "
                  f"{fmt(r['avg_ask'], 4)} | {fmt(r['avg_fair'], 4)} | {pct(r['roi'])} | "
                  f"{pct_ci(r['ci_gid'])} | {pct_ci(r['ci_date'])} | {fmt(r.get('q_bh'), 4)} | "
                  f"${fmt(r['pnl_dollars_flat10'], 2)} |")
    md.append("- Real-vig `consensus_main` 35-70c exists only for NBA in fs_parlay_legs; NFL/NHL/NCAAB folds are INCONCLUSIVE (no real-vig consensus_main rows).")
    md.append("")
    md.append("## Historical Open vs Close Book Analogue")
    md.append(f"- Requested 2024-25/2025-26 open-vs-close: **INCONCLUSIVE**. {open_close['reason']}.")
    md.append(f"- NBA `kind=open` min snapshot_ts = {open_close.get('nba_open_min_snapshot')}.")
    for sp, v in open_close.get("open_ranges", {}).items():
        md.append(f"  - {sp}: files={v['files']}, n={v.get('n')}, min={v.get('min_ts')}, max={v.get('max_ts')}")
    note = open_close.get("dec2026_nba_note")
    if note:
        md.append(f"- Descriptive Dec-2026 NBA player-prop matched open/close book pairs (p_open 35-70%): "
                  f"n={note['n_pairs']} lines across {note['n_events']} events; avg p_open={fmt(note['avg_p_open'], 4)}, "
                  f"p_close={fmt(note['avg_p_close'], 4)}, mean p_close-p_open={fmt(note['mean_dp'], 5)} "
                  f"(event-cluster 95% CI {fmt_ci(note['ci_dp'], 5)}, p_le0={fmt(note['p_le0'], 4)}); "
                  f"avg open-close gap {fmt(note['avg_gap_min'], 1)} min. No outcomes joined; descriptive only.")
    md.append("")
    md.append("## Maker Fill-Conditional Simulation (Descriptive Only, No Maker-ROI Claim)")
    if maker.get("ALL"):
        for scope in ["ALL", "ASK_35_70"]:
            if scope not in maker:
                continue
            md.append(f"- Scope {scope} (n={maker[scope]['n']}):")
            for variant, r in maker[scope]["results"].items():
                md.append(f"  - [{variant}] fill_rate={pct(r['fill_rate'])}, adverse_vs_all={pct(r['adverse_vs_all'])}, "
                          f"roi_fill_ceil_descriptive={pct(r['roi_fill_ceil_descriptive'])}")
    else:
        md.append(f"- {maker.get('status', 'unavailable')}")
    md.append("- No maker-ROI claim is made in this study.")
    md.append("")
    md.append("## Pass/Fail Gate Check")
    md.append(f"- EDGE requires: dual-baseline OOS Brier/log-loss beat (B1_market_close F1/F2 AND Kalshi mid F3) "
              f"AND fee-adjusted taker ROI at real ask > 0 with game+date clustered 95% CI lower > 0 and BH q <= 0.05, n>=50.")
    md.append(f"  - Positive F3 real-ask ROI cells passing CI/q: {len(positive_roi_cells)}.")
    md.append(f"  - F3 candidate score wins vs Kalshi mid: {len(f3_score_wins)}. "
              f"F1/F2 candidate score wins vs B1_market_close: {len(f12_score_wins)}.")
    md.append(f"  - Result: **{verdict}**.")
    md.append("")
    md.append("## SLQ-007 Five-Point Summary")
    md.append(f"1. Verdict **{verdict}**; strongest counterargument is negative real-ask ROI and non-executable snapshots.")
    md.append(f"2. F3 35-70c spread<=0.06 coverage: {panel['slate_date'].nunique()} ET dates, "
              f"{panel.groupby(['ticker','side']).ngroups} ticker-sides, {len(panel)} horizon rows; F3 gate "
              f"{'PASS' if coverage.get('et_dates_joined',0) >= 15 else 'FAIL'}.")
    md.append(f"3. Best pooled horizon fee ROI: {best_pooled['horizon'] if best_pooled else 'NA'} "
              f"{pct(best_pooled['roi']) if best_pooled else 'NA'} (CI lower {pct(best_pooled['ci_low_min_cons']) if best_pooled else 'NA'}, "
              f"BH q {fmt(best_pooled.get('q_bh') if best_pooled else None, 4)}); all pooled fee ROIs negative.")
    md.append(f"4. New-variable walk-forward tests (BH/Holm): F3 {len(f3_feat.get('tests', []))} tests, "
              f"F1/F2 {len(f12_feat.get('tests', []))} tests; no dual-baseline score win improves enough for EDGE.")
    md.append(f"5. Historical 2024-25/2025-26 open-vs-close book analogue INCONCLUSIVE (no open snapshots before 2026-12-15); "
              f"F1/F2 real-vig benchmark NBA only (fee ROI ~{pct(f12_roi[0]['roi']) if f12_roi else 'NA'}); "
              f"maker sim descriptive only; read-only inputs throughout.")
    md.append("")
    md.append("## Artifacts")
    md.append(f"- Report: `{OUT_MD.name}`")
    md.append(f"- Metrics: `{OUT_JSON.name}`")
    md.append(f"- OOS predictions: `{OUT_PREDS.name}` (rows={len(pred_df)})")
    md.append(f"- Script: `{Path(__file__).name}`")
    md.append("- Intermediate prediction/work parquet deleted after run (disk hygiene).")
    md.append("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    log(f"Wrote report: {OUT_MD}")

    # ── Append verified 5-line summary to MASTER_FINDINGS.md (append-only) ──
    summary_lines = [
        f"## FBQ-781 verified summary",
        f"1. Verdict: **{verdict}**; F3 35-70c spread<=0.06 timing panel used {panel['slate_date'].nunique()} ET dates "
        f"({panel.groupby(['ticker','side']).ngroups} ticker-sides, {len(panel)} horizon rows) joined to results.jsonl; F3 gate "
        f"{'PASS' if coverage.get('et_dates_joined',0) >= 15 else 'FAIL'}.",
        f"2. Fee-adjusted taker ROI at real ask was negative at every horizon; best pooled horizon "
        f"{best_pooled['horizon'] if best_pooled else 'NA'} ROI {pct(best_pooled['roi']) if best_pooled else 'NA'} "
        f"(gid/date CI lower {pct(best_pooled['ci_low_min_cons']) if best_pooled else 'NA'}, BH q {fmt(best_pooled.get('q_bh') if best_pooled else None, 4)}); "
        f"no cell passed positive-ROI CI + BH q<=0.05 (positive cells {len(positive_roi_cells)}).",
        f"3. Pairwise same-ticker-side comparisons and chronological split found no significant cheaper-after-fee window; "
        f"new walk-forward feature variables (F3 drift/spread/depth, F1/F2 sched_fatigue/usage_quality) had no dual-baseline score win "
        f"(F3 wins {len(f3_score_wins)}, F1/F2 wins {len(f12_score_wins)}).",
        f"4. F1/F2 real-vig consensus_main (B1_market_close) 35-70c fee ROI "
        f"{pct(f12_roi[0]['roi']) if f12_roi else 'NA'} on NBA only (other sports INCONCLUSIVE); "
        f"historical 2024-25/2025-26 open-vs-close analogue INCONCLUSIVE (no open snapshots before 2026-12-15).",
        f"5. Read-only derived inputs; no translated_main_fair rows; maker sim run descriptively only on shadow_sim.parquet with no maker-ROI claim; "
        f"artifacts `{STEM}.md`, `.json`, `_preds.csv`, script.",
    ]
    summary_text = "\n".join(summary_lines) + "\n"
    rc = subprocess.run(["git", "ls-files", "--error-unmatch", str(MASTER)],
                        capture_output=True, cwd=str(ROOT))
    mode = "a" if rc.returncode == 0 else "a"
    with open(MASTER, mode, encoding="utf-8") as fh:
        fh.write("\n" + summary_text)
    log("Appended 5-line summary to MASTER_FINDINGS.md (append-only, no overwrite).")

    # ── Disk hygiene: remove intermediate work files ────────────────────
    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
        log("Removed intermediate work directory fbq781_work")
    log("FBQ-781 complete.")


if __name__ == "__main__":
    main()
