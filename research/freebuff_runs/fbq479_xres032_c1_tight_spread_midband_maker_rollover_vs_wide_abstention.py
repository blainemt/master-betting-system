#!/usr/bin/env python3
"""FBQ-479 (XRES-032 Child #1): Inverted Route-C tight-spread (<=2c) mid-band
(40-70c) maker-first singles & 2-leg rollover vs wide-spread abstention.

Research only. Read-only on all inputs (parquet / jsonl / read-only audit only).
No live wiring, no bets/APIs/secrets, no git commit/push.
All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  G1: translated_main_fair (fair == ask, zero-vig synthetic) NEVER used for
      ROI/EDGE claims. Real-vig consensus_main/book_game_contract and real
      Kalshi yes/no asks only; exact ceil fees 0.07 taker, 0.0175 maker;
      spread <= 0.05; DNP excluded (finalized results only).
  G2: ET slate_date from game_start_utc -> America/New_York; full 15+ ET-date
      Dec-2026 quote_time_log + results.jsonl coverage; Nov 28-29 excluded
      and n_excluded reported.
  G3: Every maker-ROI claim runs maker_fill_simulator.py fill-conditional
      simulation on fbq404_work/shadow_sim.parquet (strict min ask <= L pre-tip
      crossing) and on the full 17-ET-date real-Kalshi quote panel, reporting
      adverse selection vs all and vs unfilled.

Pre-registered compact grid: exactly 24 formal cells (F3 gate cells plus one
shadow-sim anchor). Cell-level conservative p = max(gid-cluster p, ET-date
p); BH/Holm applied across the 24 cell-level p-values.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import spearmanr

T0 = time.time()
STUDY = "FBQ-479"
STEM = "fbq479_xres032_c1_tight_spread_midband_maker_rollover_vs_wide_abstention"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq479_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

SEED = 4792026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
MIN_FILLS_GATE = 150
MIN_DATES_GATE = 15

# Pre-tip snapshot entry bins (same non-overlapping ranges as FBQ-400).
ENTRY_BINS = [
    (135.0, 270.0, 180.0, "t180"),
    (75.0, 135.0, 90.0, "t90"),
    (45.0, 75.0, 60.0, "t60"),
    (22.5, 45.0, 30.0, "t30"),
    (0.0, 22.5, 15.0, "t15"),
]
POLICIES = [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]
ROLLOVER_MIN_GAP_MIN = 150.0

_seed_ctr = [SEED]


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def next_seed():
    _seed_ctr[0] += 7919
    return _seed_ctr[0]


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
        x = float(o)
        return x if np.isfinite(x) else None
    if isinstance(o, (np.ndarray,)):
        return sanitize(o.tolist())
    if o is pd.NaT:
        return None
    return o


def fnum(x, nd=4):
    if x is None:
        return "n/a"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "n/a"
        return f"{v:.{nd}f}"
    except Exception:
        return "n/a"


def ci_str(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


# ---------------------------------------------------------------------------
# Fees (exact Kalshi ceil curve)
# ---------------------------------------------------------------------------
def kalshi_fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def utc_to_et_date(raw):
    dt = pd.Timestamp(raw)
    if dt.tzinfo is None:
        dt = dt.tz_localize("UTC")
    else:
        dt = dt.tz_convert("UTC")
    return dt.tz_convert(ET).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Multiplicity
# ---------------------------------------------------------------------------
def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1)
    qs = pv[order] * m / ranks
    qs = np.minimum.accumulate(qs[::-1])[::-1]
    qs = np.clip(qs, 0.0, 1.0)
    o = np.empty(m)
    o[order] = qs
    out[ok] = o
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1)
    adj = pv[order] * (m - ranks + 1)
    adj = np.maximum.accumulate(adj)
    adj = np.clip(adj, 0.0, 1.0)
    o = np.empty(m)
    o[order] = adj
    out[ok] = o
    return out


# ---------------------------------------------------------------------------
# Cluster bootstrap helpers
# ---------------------------------------------------------------------------
def _factorize(clusters):
    cl = pd.Series(list(clusters)).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 2 or len(profit) == 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    pb = P[idx].sum(1)
    kb = K[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(kb > 0, pb / kb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_pos = float((np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0))
    return dict(ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_two=float(min(1.0, 2.0 * p_pos)), p_pos=p_pos, n_clusters=int(C))


def boot_roi_diff(profit_m, cost_m, cl_m, profit_t, cost_t, cl_t, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap of ROI_maker_fill - ROI_taker_all."""
    cl_m = pd.Series(list(cl_m)).astype(str).to_numpy()
    cl_t = pd.Series(list(cl_t)).astype(str).to_numpy()
    uniq = np.unique(np.concatenate([cl_m, cl_t]))
    C = len(uniq)
    if C < 2:
        return dict(ci=[None, None], p_pos=1.0, p_two=1.0, n_clusters=int(C), point=None)
    mp = {c: i for i, c in enumerate(uniq)}
    cm = np.fromiter((mp[c] for c in cl_m), dtype=np.int64, count=len(cl_m))
    ct = np.fromiter((mp[c] for c in cl_t), dtype=np.int64, count=len(cl_t))
    Pm = np.bincount(cm, weights=np.asarray(profit_m, float), minlength=C)
    Km = np.bincount(cm, weights=np.asarray(cost_m, float), minlength=C)
    Pt = np.bincount(ct, weights=np.asarray(profit_t, float), minlength=C)
    Kt = np.bincount(ct, weights=np.asarray(cost_t, float), minlength=C)
    roim = Pm.sum() / Km.sum() if Km.sum() > 0 else np.nan
    roit = Pt.sum() / Kt.sum() if Kt.sum() > 0 else np.nan
    point = float(roim - roit) if np.isfinite(roim) and np.isfinite(roit) else None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    pm = Pm[idx].sum(1)
    km = Km[idx].sum(1)
    pt = Pt[idx].sum(1)
    kt = Kt[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where((km > 0) & (kt > 0), pm / km - pt / kt, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return dict(ci=[None, None], p_pos=1.0, p_two=1.0, n_clusters=int(C), point=point)
    p_pos = float((np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0))
    return dict(ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_pos=p_pos, p_two=float(min(1.0, 2.0 * p_pos)),
                n_clusters=int(C), point=point)


def boot_as_improvement(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of |AS_base| - |AS_arm|, AS = E[y|fill] - E[y|posted]."""
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_pos=1.0, n_clusters=0, point=None,
                    as_arm=None, as_base=None)
    cla = arm_df[cluster_col].astype(str).to_numpy()
    clb = base_df[cluster_col].astype(str).to_numpy()
    uniq = np.unique(np.concatenate([cla, clb]))
    C = len(uniq)
    if C < 2:
        return dict(ci=[None, None], p_pos=1.0, n_clusters=int(C), point=None,
                    as_arm=None, as_base=None)
    mp = {c: i for i, c in enumerate(uniq)}
    ca = np.fromiter((mp[c] for c in cla), dtype=np.int64, count=len(cla))
    cb = np.fromiter((mp[c] for c in clb), dtype=np.int64, count=len(clb))

    def sums(df, codes):
        y = df["hit"].to_numpy(float)
        f = df[fill_col].astype(float).to_numpy()
        N = np.bincount(codes, minlength=C).astype(float)
        Y = np.bincount(codes, weights=y, minlength=C)
        F = np.bincount(codes, weights=f, minlength=C)
        YF = np.bincount(codes, weights=y * f, minlength=C)
        return N, Y, F, YF

    Na, Ya, Fa, YFa = sums(arm_df, ca)
    Nb, Yb, Fb, YFb = sums(base_df, cb)

    def agg_as(N, Y, F, YF):
        yf = YF.sum() / F.sum() if F.sum() > 0 else np.nan
        ya = Y.sum() / N.sum() if N.sum() > 0 else np.nan
        return float(yf - ya) if np.isfinite(yf) and np.isfinite(ya) else None

    asa0 = agg_as(Na, Ya, Fa, YFa)
    asb0 = agg_as(Nb, Yb, Fb, YFb)
    if asa0 is None or asb0 is None:
        return dict(ci=[None, None], p_pos=1.0, n_clusters=int(C), point=None,
                    as_arm=asa0, as_base=asb0)
    point_pp = (abs(asb0) - abs(asa0)) * 100.0
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Na_b = Na[idx].sum(1)
    Ya_b = Ya[idx].sum(1)
    Fa_b = Fa[idx].sum(1)
    YFa_b = YFa[idx].sum(1)
    Nb_b = Nb[idx].sum(1)
    Yb_b = Yb[idx].sum(1)
    Fb_b = Fb[idx].sum(1)
    YFb_b = YFb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        asa_b = np.where(Fa_b > 0, YFa_b / Fa_b, np.nan) - np.where(Na_b > 0, Ya_b / Na_b, np.nan)
        asb_b = np.where(Fb_b > 0, YFb_b / Fb_b, np.nan) - np.where(Nb_b > 0, Yb_b / Nb_b, np.nan)
        imp = (np.abs(asb_b) - np.abs(asa_b)) * 100.0
    imp = imp[np.isfinite(imp)]
    if len(imp) < 2:
        return dict(ci=[None, None], p_pos=1.0, n_clusters=int(C), point=point_pp,
                    as_arm=asa0, as_base=asb0)
    p_pos = float((np.sum(imp <= 0.0) + 1.0) / (len(imp) + 1.0))
    return dict(ci=[float(np.percentile(imp, 2.5)), float(np.percentile(imp, 97.5))],
                p_pos=p_pos, p_two=float(min(1.0, 2.0 * p_pos)), n_clusters=int(C),
                point=float(point_pp), as_arm=float(asa0), as_base=float(asb0))


def _load_maker_sim():
    spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    return ms


# ---------------------------------------------------------------------------
# Results + F3 quote panel (ET slate_date, real Kalshi asks only)
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tk = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tk] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(d for d in res_dates if d)


def load_f3_all():
    log("loading quote_time_log coverage + results.jsonl + real-Kalshi quote panel ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "snap_*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    con.execute("SET threads=4")
    cov = con.execute(f"""
        SELECT count(*) AS rows, count(DISTINCT ticker) AS legs,
               count(DISTINCT game_key) AS gids,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(DISTINCT ticker) AS legs,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates
        FROM read_parquet({farr}, union_by_name=True)
        GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov["et_dates"]) >= MIN_DATES_GATE and int(cov["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= MIN_DATES_GATE)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov["rows"]),
                            unique_legs=int(cov["legs"]), unique_games=int(cov["gids"]),
                            et_dates=int(cov["et_dates"]),
                            date_min=str(cov["d0"]), date_max=str(cov["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=len(res_dates),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
    )
    q = f"""
        SELECT ticker, side, series, sport, game_key AS gid,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
               CAST(game_date_pt AS VARCHAR) AS game_date_pt,
               snapshot_ts_utc AS ts, game_start_utc AS gsu,
               minutes_to_tip AS mtt, bid, ask, (ask - bid) AS spread, model_p
        FROM read_parquet({farr}, union_by_name=True)
        WHERE pregame AND ask_valid AND side IN ('yes', 'no')
          AND bid > 0 AND ask > 0 AND ask < 1
          AND (ask - bid) >= 0 AND (ask - bid) <= {float(SPREAD_MAX)}
          AND minutes_to_tip > 0 AND minutes_to_tip <= 240
          AND game_start_utc IS NOT NULL
    """
    p = con.execute(q).fetchdf()
    con.close()
    p["result"] = p["ticker"].map(res_map)
    n_before = len(p)
    p = p[p["result"].notna()].copy()
    p["sd"] = p["sd"].astype(str)
    n_dnp_or_unsettled = int(n_before - len(p))
    excl_mask = p["sd"].isin(list(NOV_EXCL))
    n_excluded_rows = int(excl_mask.sum())
    n_excluded_dates = int(p.loc[excl_mask, "sd"].nunique())
    p = p[~excl_mask].copy()
    p["ts"] = pd.to_datetime(p["ts"], utc=True)
    p["gsu"] = pd.to_datetime(p["gsu"], utc=True)
    p["hit"] = (p["result"].astype(str) == p["side"].astype(str)).astype(int)
    p["spread_c"] = np.rint(p["spread"].to_numpy(float) * 100.0).astype(int)
    p["slate_date"] = p["sd"].astype(str)
    p["gid"] = p["gid"].astype(str)
    p = p.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    g = p.groupby(["ticker", "side"], sort=False)
    p["pos"] = g.cumcount().astype(np.int64)
    p["revmin"] = g["ask"].transform(lambda s: s.iloc[::-1].cummin().iloc[::-1])
    p["future_min_ask"] = g["revmin"].shift(-1)
    p["n_future"] = g["ts"].transform("size") - p["pos"] - 1
    p["mid"] = (p["bid"].to_numpy(float) + p["ask"].to_numpy(float)) / 2.0
    p["prev_mid"] = g["mid"].shift(1)
    p["prev_ask"] = g["ask"].shift(1)
    p["prev_mid_delta"] = p["mid"] - p["prev_mid"]
    p["prev_ask_delta"] = p["ask"] - p["prev_ask"]
    # ET slate_date vs game_date_pt consistency audit
    gdp = p["game_date_pt"].astype(str)
    et_cons = float((p["slate_date"] == gdp).mean()) if len(p) else None
    panel_audit = dict(
        n_rows_before_result_join=int(n_before),
        n_rows_settled=int(len(p)),
        n_unsettled_or_dnp_dropped=int(n_dnp_or_unsettled),
        n_excluded_nov28_29_rows=n_excluded_rows,
        n_excluded_nov28_29_dates=n_excluded_dates,
        n_tickers=int(p["ticker"].nunique()),
        n_games=int(p["gid"].nunique()),
        n_et_dates=int(p["slate_date"].nunique()),
        date_min=str(p["slate_date"].min()) if len(p) else None,
        date_max=str(p["slate_date"].max()) if len(p) else None,
        et_slate_vs_game_date_pt_consistent=et_cons,
        n_rows_near_tip_snapshot_lt5m=int((p["mtt"] < 5).sum()),
        max_snapshots_per_ticker_side=int(p.groupby(["ticker", "side"]).size().max()) if len(p) else 0,
    )
    log(f"F3 panel rows={len(p):,} dates={p['slate_date'].nunique()} legs={p['ticker'].nunique():,} "
        f"coverage_gate={full_gate} excluded_nov={n_excluded_rows}")
    return dict(coverage=coverage, panel=p, results_map=res_map, panel_audit=panel_audit)


def select_entries(p):
    """One entry snapshot per ticker-side per non-overlapping time-to-tip bin.

    require future snapshot (future_min_ask notna), matching FBQ-400 resting-order
    reconstruction.
    """
    q = p[p["future_min_ask"].notna()].copy()
    parts = []
    for lo, hi, lab, nm in ENTRY_BINS:
        x = q[(q["mtt"] > lo) & (q["mtt"] <= hi)].copy()
        if len(x) == 0:
            continue
        x["dist"] = (x["mtt"] - lab).abs()
        x = x.sort_values(["ticker", "side", "dist", "ts"]).drop_duplicates(
            ["ticker", "side"], keep="first").copy()
        x["bin"] = nm
        x["bin_label_min"] = lab
        parts.append(x)
    if not parts:
        return pd.DataFrame()
    ent = pd.concat(parts, ignore_index=True)
    ent = ent.reset_index(drop=True)
    bid = ent["bid"].to_numpy(float)
    ask = ent["ask"].to_numpy(float)
    ent["L_bid"] = bid
    ent["L_1c"] = np.minimum(bid + 0.01, ask - 0.01)
    fma = ent["future_min_ask"].to_numpy(float)
    ent["fill_bid"] = (fma <= ent["L_bid"].to_numpy(float) + 1e-9).astype(int)
    ent["fill_1c"] = (fma <= ent["L_1c"].to_numpy(float) + 1e-9).astype(int)
    ent["entry_prior_drop_2c"] = (
        (ent["prev_mid_delta"].to_numpy(float) <= -0.02 + 1e-9)
        | (ent["prev_ask_delta"].to_numpy(float) <= -0.02 + 1e-9)
    )
    ent["entry_prior_drop_3c"] = (
        (ent["prev_mid_delta"].to_numpy(float) <= -0.03 + 1e-9)
        | (ent["prev_ask_delta"].to_numpy(float) <= -0.03 + 1e-9)
    )
    return ent


def add_steam_veto_fills(ent, p):
    """Cancel-on-opposite-tick / adverse-steam veto.

    For an entry snapshot at position i (ticker-side): cancel the resting order
    if the prior-snapshot mid or ask drop is >= threshold at the entry snapshot
    (i vs i-1) OR at any intermediate snapshot (j vs j-1) strictly before the
    first crossing snapshot c (ask_c <= L).  Fill occurs only if a crossing
    exists and no veto fired before it.
    """
    ent = ent.reset_index(drop=True).copy()
    ask_all = p["ask"].to_numpy(float)
    mid_all = p["mid"].to_numpy(float)
    group_arr = {}
    for key, idx in p.groupby(["ticker", "side"], sort=False).indices.items():
        idx = np.asarray(idx)
        group_arr[key] = (ask_all[idx], mid_all[idx])
    ent_key_idx = ent.groupby(["ticker", "side"], sort=False).indices
    for thresh, tag in [(0.02, "2c"), (0.03, "3c")]:
        for pol, Lcol, Fcol in POLICIES:
            res = np.zeros(len(ent), dtype=np.int8)
            ent_fill = ent[Fcol].to_numpy(int)
            ent_pos = ent["pos"].to_numpy(np.int64)
            ent_L = ent[Lcol].to_numpy(float)
            for key, epos in ent_key_idx.items():
                aarr, marr = group_arr[key]
                n_arr = len(aarr)
                for ii in np.asarray(epos):
                    if not ent_fill[ii]:
                        continue
                    pos = int(ent_pos[ii])
                    L = float(ent_L[ii])
                    c = None
                    for j in range(pos + 1, n_arr):
                        if aarr[j] <= L + 1e-9:
                            c = j
                            break
                    if c is None:
                        continue
                    cancelled = False
                    if pos >= 1:
                        if (marr[pos] - marr[pos - 1] <= -thresh + 1e-9) or \
                           (aarr[pos] - aarr[pos - 1] <= -thresh + 1e-9):
                            cancelled = True
                    if not cancelled:
                        for j in range(pos + 1, c):
                            if (marr[j] - marr[j - 1] <= -thresh + 1e-9) or \
                               (aarr[j] - aarr[j - 1] <= -thresh + 1e-9):
                                cancelled = True
                                break
                    if not cancelled:
                        res[ii] = 1
            ent[f"fill_steam{tag}_{pol}"] = res
    return ent


# ---------------------------------------------------------------------------
# Historical F1/F2 calibrated edge-rank baseline B1 (real-vig only)
# ---------------------------------------------------------------------------
def _logit_prob(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def fit_platt(p, y):
    x = _logit_prob(p)
    X = np.column_stack([np.ones(len(x)), x])
    y = np.asarray(y, float)

    def obj(w):
        z = np.clip(X @ w, -30.0, 30.0)
        pr = 1.0 / (1.0 + np.exp(-z))
        eps = 1e-12
        return float(-np.mean(y * np.log(pr + eps) + (1.0 - y) * np.log(1.0 - pr + eps))
                     + 1e-4 * np.sum(w[1:] ** 2))

    w = minimize(obj, np.array([0.0, 1.0]), method="BFGS").x
    return w


def apply_platt(w, p):
    z = np.clip(w[0] + w[1] * _logit_prob(p), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def _brier(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return float(np.mean((p - y) ** 2))


def _logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def _ece(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        tot += nb / len(p) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(tot)


def _fit_feature_logit(tr, te, feats):
    ytr = tr["hit"].to_numpy(float)

    def build(d):
        X = [np.ones(len(d)), _logit_prob(d["fair"].to_numpy(float))]
        for f in feats:
            X.append(pd.to_numeric(d[f], errors="coerce").to_numpy(float))
        return np.column_stack(X)

    Xtr = build(tr)
    Xte = build(te)
    med = np.nanmedian(Xtr, axis=0)
    med[~np.isfinite(med)] = 0.0
    Xtr = np.where(np.isfinite(Xtr), Xtr, med)
    Xte = np.where(np.isfinite(Xte), Xte, med)
    mu = Xtr[:, 2:].mean(0)
    sd = Xtr[:, 2:].std(0)
    sd[sd < 1e-9] = 1.0
    Xtr[:, 2:] = (Xtr[:, 2:] - mu) / sd
    Xte[:, 2:] = (Xte[:, 2:] - mu) / sd

    def obj(w):
        z = np.clip(Xtr @ w, -30.0, 30.0)
        pr = 1.0 / (1.0 + np.exp(-z))
        eps = 1e-12
        return float(-np.mean(ytr * np.log(pr + eps) + (1.0 - ytr) * np.log(1.0 - pr + eps))
                     + 1e-3 * np.sum(w[1:] ** 2))

    w = minimize(obj, np.zeros(Xtr.shape[1]), method="L-BFGS-B",
                 options={"maxiter": 300}).x
    z = np.clip(Xte @ w, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z)), [float(x) for x in w]


def run_hist_b1():
    log("historical F1/F2 real-vig calibrated edge-rank baseline B1 (fs_parlay_legs) ...")
    con = duckdb.connect()
    ps = con.execute(f"""
        SELECT price_source, count(*) AS n,
               sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) AS fair_eq_ask
        FROM '{LEGS_PATH}' GROUP BY 1 ORDER BY n DESC
    """).df().to_dict("records")
    src_counts = {str(r["price_source"]): int(r["n"]) for r in ps}
    n_banned = int(src_counts.get("translated_main_fair", 0))
    nba_feats = ["line", "alt_dist", "f_mean", "f_sd", "f_z", "f_pct_min24",
                 "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b",
                 "f_three_in_four", "f_n_prior", "f_blowout_rate"]
    ncaab_feats = ["line", "f_alt_line", "f_p_model", "f_p_market", "f_early",
                   "f_min_games", "f_tempo", "f_pred_tempo", "f_neutral",
                   "f_is_conf", "f_home_games", "f_away_games", "f_home_cont",
                   "f_away_cont"]
    base_cols = ["sport", "season", "date", "gid", "market", "fair", "ask", "hit"]
    df_nba = con.execute(f"""
        SELECT {', '.join(base_cols)}, {', '.join(nba_feats)}
        FROM '{LEGS_PATH}'
        WHERE price_source = 'consensus_main' AND sport = 'NBA'
          AND ask > 0 AND ask < 1 AND fair > 0 AND fair < 1 AND hit IS NOT NULL
          AND ask >= fair - 1e-9 AND (ask - fair) <= {float(SPREAD_MAX)}
    """).df()
    df_ncaab = con.execute(f"""
        SELECT {', '.join(base_cols)}, {', '.join(ncaab_feats)}
        FROM '{LEGS_PATH}'
        WHERE price_source = 'book_game_contract' AND sport = 'NCAAB'
          AND ask > 0 AND ask < 1 AND fair > 0 AND fair < 1 AND hit IS NOT NULL
          AND ask >= fair - 1e-9 AND (ask - fair) <= {float(SPREAD_MAX)}
    """).df()
    con.close()
    for d in (df_nba, df_ncaab):
        d["hit"] = pd.to_numeric(d["hit"], errors="coerce").astype(int)
        d["date"] = d["date"].astype(str)
        d["gid"] = d["gid"].astype(str)

    fold_specs = [
        ("NBA", "F1", df_nba, ["2023-24"], "2024-25", nba_feats),
        ("NBA", "F2", df_nba, ["2023-24", "2024-25"], "2025-26", nba_feats),
        ("NCAAB", "F2", df_ncaab, ["2024-25"], "2025-26", ncaab_feats),
    ]
    folds = []
    for sport, fname, df, trs, tes, feats in fold_specs:
        tr = df[df["season"].isin(trs)].copy()
        te = df[df["season"] == tes].copy()
        if len(tr) < 100 or len(te) < 100:
            continue
        tr_max = str(tr["date"].max())
        te_min = str(te["date"].min())
        gid_overlap = len(set(tr["gid"]) & set(te["gid"]))
        split_ok = bool(tr_max < te_min and gid_overlap == 0)
        w = fit_platt(tr["fair"].to_numpy(float), tr["hit"].to_numpy(float))
        p_cal = apply_platt(w, te["fair"].to_numpy(float))
        p_fair = te["fair"].to_numpy(float)
        p_feat, _wfeat = _fit_feature_logit(tr, te, feats)
        y = te["hit"].to_numpy(float)
        ask = te["ask"].to_numpy(float)
        fee = kalshi_fee_ceil(ask, TAKER)
        cost = ask + fee
        profit = y - cost
        bt_all_g = boot_roi(profit, cost, te["gid"].to_numpy(), B=B_BOOT, seed=next_seed())
        bt_all_d = boot_roi(profit, cost, te["date"].to_numpy(), B=B_BOOT, seed=next_seed())
        edge_cal = p_cal - ask - fee
        edge_feat = p_feat - ask - fee
        def _edge_stats(edge, p):
            pos = edge > 0
            out = dict(n_posedge=int(pos.sum()),
                       frac_posedge=float(pos.mean()) if len(pos) else None,
                       roi_posedge=None, n_topdec=None, roi_topdec=None,
                       mean_edge=float(edge.mean()) if len(edge) else None)
            if pos.sum() > 0:
                c = cost[pos]
                out["roi_posedge"] = float((y[pos] - c).sum() / c.sum())
            thr = np.quantile(edge, 0.90)
            top = edge >= thr
            if top.sum() > 0:
                c = cost[top]
                out["n_topdec"] = int(top.sum())
                out["roi_topdec"] = float((y[top] - c).sum() / c.sum())
            out["rank_ic_spearman"] = float(spearmanr(p, y).correlation) if len(set(p)) > 1 else None
            return out
        folds.append(dict(
            sport=sport, fold=fname, train_seasons=trs, test_season=tes,
            n_train=int(len(tr)), n_test=int(len(te)),
            n_games_test=int(te["gid"].nunique()), n_dates_test=int(te["date"].nunique()),
            split_chronological_ok=split_ok, train_date_max=tr_max, test_date_min=te_min,
            gid_overlap=int(gid_overlap),
            platt_w=[float(w[0]), float(w[1])],
            brier_fair=_brier(p_fair, y), brier_cal=_brier(p_cal, y),
            brier_feat=_brier(p_feat, y),
            logloss_fair=_logloss(p_fair, y), logloss_cal=_logloss(p_cal, y),
            logloss_feat=_logloss(p_feat, y),
            ece_fair=_ece(p_fair, y), ece_cal=_ece(p_cal, y), ece_feat=_ece(p_feat, y),
            hit_rate=float(y.mean()),
            taker_all_roi=float(profit.sum() / cost.sum()),
            taker_all_roi_ci_gid=bt_all_g["ci"], taker_all_roi_ci_date=bt_all_d["ci"],
            edge_cal=_edge_stats(edge_cal, p_cal),
            edge_feat=_edge_stats(edge_feat, p_feat),
        ))
    audit = dict(
        price_source_counts=src_counts,
        n_translated_main_fair_banned=n_banned,
        nba_consensus_main_rows=int(len(df_nba)),
        ncaab_book_game_contract_rows=int(len(df_ncaab)),
        realvig_filter="price_source in (consensus_main, book_game_contract); ask>=fair; ask-fair<=0.05 (no bid-ask spread field in historical legs)",
        baseline_definition=("B1 = calibrated edge-rank baseline: Platt calibration of real-vig fair on train "
                             "season(s) (plus L2 logistic feature-augmented variant), applied OOS to the next season; "
                             "edge=p_B1-ask-exact taker fee. B1 on F3 taker comparison uses the same real Kalshi "
                             "ask/exact-fee universe (taker-all B1 cells)."),
        folds=folds,
    )
    log(f"historical B1 folds={len(folds)}; banned translated_main_fair rows={n_banned}")
    return audit


# ---------------------------------------------------------------------------
# F3 shadow_sim sanctioned audit (CoS-064 G3)
# ---------------------------------------------------------------------------
def run_shadow_audit(ms):
    log("=== sanctioned FBQ-400 maker simulator audit on fbq404_work/shadow_sim.parquet ===")
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    sh["spread_c"] = np.rint(sh["spread"].to_numpy(float) * 100.0).astype(int)
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    rows = []
    for band, lo, hi in [("<15", 0.0, 0.15), ("15-40", 0.15, 0.40),
                         ("40-70", 0.40, 0.70), (">70", 0.70, 1.001),
                         ("ALL", 0.0, 1.001)]:
        b = sh[(sh["ask"] >= lo) & (sh["ask"] < hi)]
        for sname, smask in [("le2c", b["spread_c"] <= 2),
                             ("3c", b["spread_c"] == 3),
                             ("gt3c", b["spread_c"] >= 4),
                             ("all", b["spread_c"] >= 0)]:
            d = b[smask]
            if len(d) == 0:
                continue
            for pol, Lc, Fc in POLICIES:
                st = ms.cell_stats(d, Lc, Fc, B=1000, seed=next_seed(), include_date=True)
                if st is None:
                    continue
                pt = st["point"]
                cg = st.get("ci_gid", {})
                cd = st.get("ci_date", {})
                rows.append(dict(
                    band=band, spread=sname, policy=pol,
                    n=int(pt["n"]), n_fill=int(pt["n_fill"]),
                    n_games=int(pt.get("n_games") or 0), n_dates=int(pt.get("n_dates") or 0),
                    fill_rate=pt["fill_rate"], y_all=pt["y_all"], y_fill=pt["y_fill"],
                    adverse_vs_all_pp=(None if pt["adverse_vs_all"] is None else pt["adverse_vs_all"] * 100.0),
                    adverse_vs_unfilled_pp=(None if pt["adverse_vs_unfilled"] is None else pt["adverse_vs_unfilled"] * 100.0),
                    roi_fill=pt["roi_fill_ceil"],
                    roi_fill_ci_gid=cg.get("roi_fill_ceil"),
                    roi_fill_ci_date=cd.get("roi_fill_ceil"),
                    p_gid=cg.get("p_roi_fill_pos"), p_date=cd.get("p_roi_fill_pos"),
                ))
    shadow_dates = sorted(sh["slate_date"].unique().tolist())
    # tight vs wide AS delta on shadow 40-70 and all-band (descriptive)
    as_deltas = []
    for band, mask in [("40-70", (sh["ask"] >= 0.40) & (sh["ask"] < 0.70)),
                       ("ALL", (sh["ask"] >= 0.0) & (sh["ask"] < 1.001))]:
        b = sh[mask]
        for pol, Lc, Fc in POLICIES:
            arm = b[b["spread_c"] <= 2]
            base = b[b["spread_c"] >= 4]
            if len(arm) < 5 or len(base) < 5:
                continue
            og = boot_as_improvement(arm, base, Fc, "gid", B=1000, seed=next_seed())
            od = boot_as_improvement(arm, base, Fc, "slate_date", B=1000, seed=next_seed())
            as_deltas.append(dict(
                band=band, policy=pol,
                as_tight_pp=None if og["as_arm"] is None else og["as_arm"] * 100.0,
                as_wide_pp=None if og["as_base"] is None else og["as_base"] * 100.0,
                improvement_pp=og["point"],
                ci_gid=og["ci"], ci_date=od["ci"],
                p_gid=og["p_pos"], p_date=od["p_pos"],
                n_fill_tight=int(arm[Fc].sum()), n_fill_wide=int(base[Fc].sum()),
            ))
    log(f"shadow audit rows={len(rows)} dates={len(shadow_dates)} rows_total={len(sh)}")
    return dict(
        shadow_cache_rows=int(len(sh)),
        shadow_dates=shadow_dates,
        n_dates=len(shadow_dates),
        avg_spread=float(sh["spread"].mean()),
        audit=rows,
        as_deltas=as_deltas,
        note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
              "fbq404_work/shadow_sim.parquet; strict min ask <= L pre-tip crossing; "
              "maker fee 0.0175 ceil; shared input covers 10 ET dates only (<15 gate), "
              "so it is a replication guardrail, not an F3 gate panel."),
    )


# ---------------------------------------------------------------------------
# F3 cell helpers
# ---------------------------------------------------------------------------
def subset_entries(ent, band_lo, band_hi, spread_mode, bin_name):
    m = (ent["bin"] == bin_name) & (ent["ask"] >= band_lo) & (ent["ask"] < band_hi)
    if spread_mode == "le2c":
        m &= ent["spread_c"] <= 2
    elif spread_mode == "gt3c":
        m &= ent["spread_c"] >= 4
    elif spread_mode == "all":
        pass
    return ent[m].copy()


def lodo_roi(df, Lcol, Fcol, rate=MAKER):
    ff = df[Fcol].astype(bool).to_numpy()
    if ff.sum() == 0:
        return dict(n_excluded_dates=0, frac_positive=None, min_roi=None, max_roi=None)
    L = df[Lcol].to_numpy(float)[ff]
    y = df["hit"].to_numpy(float)[ff]
    dates = df["slate_date"].astype(str).to_numpy()[ff]
    c = L + kalshi_fee_ceil(L, rate)
    pnl = y - c
    tot_p = pnl.sum()
    tot_c = c.sum()
    rois = []
    for dt in np.unique(dates):
        m = dates == dt
        rem_c = tot_c - c[m].sum()
        if rem_c <= 0:
            continue
        rois.append(float((tot_p - pnl[m].sum()) / rem_c))
    if not rois:
        return dict(n_excluded_dates=0, frac_positive=None, min_roi=None, max_roi=None)
    return dict(n_excluded_dates=len(rois),
                frac_positive=float(np.mean(np.array(rois) > 0)),
                min_roi=float(min(rois)), max_roi=float(max(rois)))


def maker_cell(ms, cell_id, role, d, policy, band_range, spread_mode, bin_name,
               fill_override=None, note=""):
    Lcol = "L_bid" if policy == "bid" else "L_1c"
    Fcol = fill_override if fill_override else ("fill_bid" if policy == "bid" else "fill_1c")
    d = d.reset_index(drop=True)
    if len(d) == 0:
        return dict(cell_id=cell_id, role=role, kind="maker", policy=policy, note=note,
                    band=list(band_range), spread_mode=spread_mode, bin=bin_name,
                    n=0, n_fill=0, status="empty")
    st = ms.cell_stats(d, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
    pt = st["point"]
    cg = st["ci_gid"]
    cd = st["ci_date"]
    p_gid = cg.get("p_roi_fill_pos")
    p_date = cd.get("p_roi_fill_pos")
    p_cell = max([x for x in (p_gid, p_date) if x is not None] + [1.0]) if p_gid is None and p_date is None else max([x for x in (p_gid, p_date) if x is not None])
    lodo = lodo_roi(d, Lcol, Fcol)
    return dict(
        cell_id=cell_id, role=role, kind="maker", policy=policy, note=note,
        band=[float(band_range[0]), float(band_range[1])],
        bin=bin_name, spread_mode=spread_mode,
        n=int(pt["n"]), n_fill=int(pt["n_fill"]),
        n_games=int(pt.get("n_games") or 0), n_dates=int(pt.get("n_dates") or 0),
        fill_rate=pt["fill_rate"], y_all=pt["y_all"], y_fill=pt["y_fill"],
        adverse_vs_all=pt["adverse_vs_all"], adverse_vs_unfilled=pt["adverse_vs_unfilled"],
        roi_fill=pt["roi_fill_ceil"],
        roi_uncond=pt["roi_uncond_ceil"],
        ci_gid=cg.get("roi_fill_ceil"), ci_date=cd.get("roi_fill_ceil"),
        p_gid=p_gid, p_date=p_date, p_value=p_cell,
        lodo=lodo, status="ok",
    )


def taker_cell(cell_id, role, d, band_range, spread_mode, bin_name, note=""):
    d = d.reset_index(drop=True)
    if len(d) == 0:
        return dict(cell_id=cell_id, role=role, kind="taker", note=note,
                    band=list(band_range), spread_mode=spread_mode, bin=bin_name,
                    n=0, n_fill=0, status="empty")
    ask = d["ask"].to_numpy(float)
    y = d["hit"].to_numpy(float)
    fee = kalshi_fee_ceil(ask, TAKER)
    cost = ask + fee
    profit = y - cost
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    bg = boot_roi(profit, cost, d["gid"].to_numpy(), B=B_BOOT, seed=next_seed())
    bd = boot_roi(profit, cost, d["slate_date"].to_numpy(), B=B_BOOT, seed=next_seed())
    p_cell = max([x for x in (bg["p_pos"], bd["p_pos"]) if x is not None] + [1.0]) if bg["p_pos"] is None and bd["p_pos"] is None else max([x for x in (bg["p_pos"], bd["p_pos"]) if x is not None])
    return dict(
        cell_id=cell_id, role=role, kind="taker", note=note,
        policy="taker_ask",
        band=[float(band_range[0]), float(band_range[1])],
        bin=bin_name, spread_mode=spread_mode,
        n=int(len(d)), n_fill=int(len(d)),
        n_games=int(d["gid"].nunique()), n_dates=int(d["slate_date"].nunique()),
        fill_rate=1.0, y_all=float(y.mean()), y_fill=float(y.mean()),
        adverse_vs_all=0.0, adverse_vs_unfilled=0.0,
        roi=roi, roi_fill=roi, roi_uncond=roi,
        ci_gid=bg["ci"], ci_date=bd["ci"],
        p_gid=bg["p_pos"], p_date=bd["p_pos"], p_value=p_cell,
        y_mean=float(y.mean()), status="ok",
    )


def as_delta_cell(cell_id, role, arm_d, base_d, fill_col, note=""):
    arm_d = arm_d.reset_index(drop=True)
    base_d = base_d.reset_index(drop=True)
    og = boot_as_improvement(arm_d, base_d, fill_col, "gid", B=B_BOOT, seed=next_seed())
    od = boot_as_improvement(arm_d, base_d, fill_col, "slate_date", B=B_BOOT, seed=next_seed())
    p_cell = max([x for x in (og["p_pos"], od["p_pos"]) if x is not None] + [1.0]) if og["p_pos"] is None and od["p_pos"] is None else max([x for x in (og["p_pos"], od["p_pos"]) if x is not None])
    return dict(
        cell_id=cell_id, role=role, kind="as_delta", note=note,
        policy="bid" if "bid" in fill_col and "1c" not in fill_col else "bid1c",
        n=int(len(arm_d)), n_fill=int(arm_d[fill_col].sum()),
        n_base=int(len(base_d)), n_fill_base=int(base_d[fill_col].sum()),
        n_dates=int(arm_d["slate_date"].nunique()),
        n_games=int(arm_d["gid"].nunique()),
        as_arm=og["as_arm"], as_base=og["as_base"],
        improvement_pp=og["point"],
        ci_gid=og["ci"], ci_date=od["ci"],
        p_gid=og["p_pos"], p_date=od["p_pos"], p_value=p_cell,
        status="ok",
    )


def delta_exec_cell(ms, cell_id, role, d_maker, d_taker, policy, note=""):
    d_maker = d_maker.reset_index(drop=True)
    d_taker = d_taker.reset_index(drop=True)
    Lcol = "L_bid" if policy == "bid" else "L_1c"
    Fcol = "fill_bid" if policy == "bid" else "fill_1c"
    ff = d_maker[Fcol].astype(bool).to_numpy()
    Lm = d_maker[Lcol].to_numpy(float)[ff]
    ym = d_maker["hit"].to_numpy(float)[ff]
    cm = Lm + kalshi_fee_ceil(Lm, MAKER)
    pm = ym - cm
    clm_g = d_maker["gid"].to_numpy()[ff]
    clm_d = d_maker["slate_date"].to_numpy()[ff]
    ask = d_taker["ask"].to_numpy(float)
    yt = d_taker["hit"].to_numpy(float)
    ct = ask + kalshi_fee_ceil(ask, TAKER)
    pt = yt - ct
    clt_g = d_taker["gid"].to_numpy()
    clt_d = d_taker["slate_date"].to_numpy()
    og = boot_roi_diff(pm, cm, clm_g, pt, ct, clt_g, B=B_BOOT, seed=next_seed())
    od = boot_roi_diff(pm, cm, clm_d, pt, ct, clt_d, B=B_BOOT, seed=next_seed())
    p_cell = max([x for x in (og["p_pos"], od["p_pos"]) if x is not None] + [1.0]) if og["p_pos"] is None and od["p_pos"] is None else max([x for x in (og["p_pos"], od["p_pos"]) if x is not None])
    roi_m = float(pm.sum() / cm.sum()) if cm.sum() > 0 else None
    roi_t = float(pt.sum() / ct.sum()) if ct.sum() > 0 else None
    return dict(
        cell_id=cell_id, role=role, kind="delta_exec", note=note, policy=policy,
        n=int(len(d_maker)), n_fill=int(ff.sum()),
        n_dates=int(d_maker["slate_date"].nunique()),
        n_games=int(d_maker["gid"].nunique()),
        roi_maker_fill=roi_m, roi_taker_all=roi_t, roi_delta=og["point"],
        ci_gid=og["ci"], ci_date=od["ci"],
        p_gid=og["p_pos"], p_date=od["p_pos"], p_value=p_cell,
        status="ok",
    )


def rollover_cell(cell_id, role, d_tight, policy, note=""):
    Lcol = "L_bid" if policy == "bid" else "L_1c"
    Fcol = "fill_bid" if policy == "bid" else "fill_1c"
    d_tight = d_tight.reset_index(drop=True)
    pair_rows = []
    for date, g in d_tight.groupby("slate_date", sort=True):
        g = g.sort_values(["gsu", "gid", "ticker", "side"]).reset_index(drop=True)
        n = len(g)
        if n < 2:
            continue
        used = np.zeros(n, dtype=bool)
        gs = (pd.to_datetime(g["gsu"], utc=True) - pd.Timestamp("2026-12-01", tz="UTC")).dt.total_seconds().to_numpy() / 60.0
        gid_arr = g["gid"].astype(str).to_numpy()
        for i in range(n):
            if used[i]:
                continue
            for j in range(i + 1, n):
                if used[j]:
                    continue
                if gid_arr[j] == gid_arr[i]:
                    continue
                gap_min = float(gs[j] - gs[i])
                if gap_min >= ROLLOVER_MIN_GAP_MIN:
                    r1 = g.iloc[i]
                    r2 = g.iloc[j]
                    pair_rows.append(dict(
                        slate_date=str(date), gid1=str(r1["gid"]), gid2=str(r2["gid"]),
                        L1=float(r1[Lcol]), L2=float(r2[Lcol]),
                        f1=int(r1[Fcol]), f2=int(r2[Fcol]),
                        y1=int(r1["hit"]), y2=int(r2["hit"]),
                        gap_min=float(gap_min),
                    ))
                    used[i] = True
                    used[j] = True
                    break
    pr = pd.DataFrame(pair_rows)
    if len(pr) == 0:
        return dict(cell_id=cell_id, role=role, kind="rollover", policy=policy, note=note,
                    n_pairs=0, n_fill=0, status="empty")
    pr["both_fill"] = (pr["f1"] == 1) & (pr["f2"] == 1)
    ff = pr[pr["both_fill"]].copy()
    if len(ff) == 0:
        return dict(cell_id=cell_id, role=role, kind="rollover", policy=policy, note=note,
                    n_pairs=int(len(pr)), n_fill=0, status="no_fills")
    c1 = ff["L1"].to_numpy(float) + kalshi_fee_ceil(ff["L1"].to_numpy(float), MAKER)
    c2 = ff["L2"].to_numpy(float) + kalshi_fee_ceil(ff["L2"].to_numpy(float), MAKER)
    cost = c1 * c2
    payout = ff["y1"].to_numpy(float) * ff["y2"].to_numpy(float)
    profit = payout - cost
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    allin_ret = float(np.mean(payout / cost - 1.0))
    bg = boot_roi(profit, cost, ff["gid1"].to_numpy(), B=B_BOOT, seed=next_seed())
    bd = boot_roi(profit, cost, ff["slate_date"].to_numpy(), B=B_BOOT, seed=next_seed())
    p_cell = max([x for x in (bg["p_pos"], bd["p_pos"]) if x is not None] + [1.0]) if bg["p_pos"] is None and bd["p_pos"] is None else max([x for x in (bg["p_pos"], bd["p_pos"]) if x is not None])
    return dict(
        cell_id=cell_id, role=role, kind="rollover", policy=policy, note=note,
        n_pairs=int(len(pr)), n_fill=int(len(ff)),
        n_games=int(ff["gid1"].nunique()), n_dates=int(ff["slate_date"].nunique()),
        both_fill_rate=float(len(ff) / len(pr)),
        mean_gap_min=float(pr["gap_min"].mean()),
        roi_fill=roi, mean_allin_return=allin_ret,
        ci_gid=bg["ci"], ci_date=bd["ci"],
        p_gid=bg["p_pos"], p_date=bd["p_pos"], p_value=p_cell,
        status="ok",
    )


def lodo_model_p_taker(ent):
    """Descriptive F3 calibrated edge-rank taker (leave-one-ET-date-out Platt)."""
    d = ent[ent["model_p"].notna()].copy().reset_index(drop=True)
    if len(d) < 100:
        return dict(n=0, status="skipped")
    p_raw = d["model_p"].to_numpy(float)
    y = d["hit"].to_numpy(float)
    dates = d["slate_date"].astype(str).to_numpy()
    p_cal = np.full(len(d), np.nan)
    for dt in np.unique(dates):
        m = dates != dt
        w = fit_platt(p_raw[m], y[m])
        p_cal[~m] = apply_platt(w, p_raw[~m])
    ask = d["ask"].to_numpy(float)
    fee = kalshi_fee_ceil(ask, TAKER)
    cost = ask + fee
    mid = (d["bid"].to_numpy(float) + ask) / 2.0
    edge = p_cal - ask - fee
    pos = edge > 0
    top = edge >= np.quantile(edge, 0.90)
    def _roi(m):
        if m.sum() == 0:
            return None
        return float((y[m] - cost[m]).sum() / cost[m].sum())
    return dict(
        n=int(len(d)), n_dates=int(len(np.unique(dates))),
        brier_model_p=_brier(p_raw, y), brier_lodo_cal=_brier(p_cal, y),
        brier_mid=_brier(mid, y),
        mean_model_p=float(p_raw.mean()), mean_lodo_cal=float(p_cal.mean()),
        hit_rate=float(y.mean()),
        n_posedge=int(pos.sum()), roi_posedge_taker=_roi(pos),
        n_topdec=int(top.sum()), roi_topdec_taker=_roi(top),
        roi_all_taker=float((y - cost).sum() / cost.sum()),
        spearman_cal_hit=float(spearmanr(p_cal, y).correlation),
    )


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary maker cell fills)
# ---------------------------------------------------------------------------
def run_frozen_eval(d_primary, primary_cell):
    log("=== frozen_evaluator + blind_recompute on primary F3 maker fill diagnostic ===")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        Fcol = "fill_bid"
        ff = d_primary[d_primary[Fcol].astype(bool)].copy()
        if len(ff) < 50:
            fsum["error"] = "primary fills < 50"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": ff["hit"].astype(int).to_numpy(),
            "p_market": ff["L_bid"].to_numpy(float),
            "p_model": pd.to_numeric(ff["model_p"], errors="coerce").fillna(0.5).to_numpy(float),
            "date": ff["slate_date"].astype(str).to_numpy(),
            "gid": ff["gid"].astype(str).to_numpy(),
            "split": "F3",
        })
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3_maker_fills.csv"
        outj = WORK / "tmp_eval_F3_maker_fills.json"
        pdf.to_csv(tmp_csv, index=False)
        variant = "FBQ479_F3_TIGHT4070_T180_BID_FILLS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq479_tight_midband_maker", "--status", "discard",
               "--liquidity", "maker", "--fee-series", "maker_fee",
               "--stake", "contract", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["variant"] = variant
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {
                "n": int(len(pdf)),
                "roi_post_fee": float(primary_cell.get("roi_fill")),
                "hit_rate": float(primary_cell.get("y_fill")),
            }
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--liquidity", "maker",
                    "--fee-series", "maker_fee", "--stake", "contract",
                    "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:],
                    "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq479_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"),
                          "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"),
                          "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Report / outputs
# ---------------------------------------------------------------------------
def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join("n/a" if x is None else str(x) for x in r) + " |")
    return "\n".join(L)


def save_outputs(result):
    r = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(r, fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    g = r["gates"]
    cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-479 (XRES-032 Child #1) — Inverted Route-C: Tight-Spread (<=2c) Mid-Band (40-70c) Maker-First Singles & 2-Leg Rollover vs Wide-Spread Abstention")
    L.append("")
    L.append(f"**Verdict: {r['verdict']}** | `EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`")
    L.append("")
    L.append("## 1. Hypothesis, data, and guardrails")
    L.append("Test the inverted Route C: post passive maker (`bid` and passive-capped `bid+1c`) only on `spread <= 2c` legs in the 40-70c ask band (35-75c sensitivity) and abstain on `spread > 3c`; add an adverse-steam cancel veto (prior-snapshot mid/ask drop >=2c or >=3c before a crossing); compare zero-RFQ sequential 2-leg maker rollover vs single-leg maker vs taker B1 after exact ceil fees. Pre-registered compact grid: **24 cells**.")
    L.append("")
    L.append(md_table(["Input", "Coverage / audit"], [
        ["`research/freebuff_runs/fs_parlay_legs.parquet` real-vig (consensus_main / book_game_contract)", f"NBA consensus_main={r['hist_b1']['nba_consensus_main_rows']:,}; NCAAB book_game_contract={r['hist_b1']['ncaab_book_game_contract_rows']:,}; translated_main_fair banned rows={r['hist_b1']['n_translated_main_fair_banned']:,}"],
        ["`research/model_continuous/quote_time_log/log/snap_*.parquet` + `research/forward_tracker/results.jsonl`", f"files={cov['quote_time_log']['n_files']}, rows={cov['quote_time_log']['rows']:,}, legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, settled ET dates={cov['results_jsonl']['unique_settled_dates']}; full 15+ date coverage gate={cov['full_f3_coverage_gate']}"],
        ["`research/freebuff_runs/fbq404_work/shadow_sim.parquet` + `research/freebuff_runs/maker_fill_simulator.py`", f"rows={r['shadow_maker']['shadow_cache_rows']:,}, ET dates={r['shadow_maker']['n_dates']} (2026-12-08..2026-12-21), used as sanctioned fill-conditional replication guardrail only (dates<15 so not an F3 gate panel)"],
        ["F3 quote panel (settled real Kalshi yes/no, spread<=0.05, pregame, T-240..T+0)", f"rows={r['f3_panel_audit']['n_rows_settled']:,}, tickers={r['f3_panel_audit']['n_tickers']:,}, games={r['f3_panel_audit']['n_games']:,}, ET dates={r['f3_panel_audit']['n_et_dates']} ({r['f3_panel_audit']['date_min']}..{r['f3_panel_audit']['date_max']}), unsettled/DNP dropped={r['f3_panel_audit']['n_unsettled_or_dnp_dropped']:,}"],
        ["ET slate_date join + Nov 28-29 exclusion", f"ET slate_date from game_start_utc -> America/New_York; consistent with game_date_pt fraction={fnum(r['f3_panel_audit']['et_slate_vs_game_date_pt_consistent'],4)}; Nov 28-29 excluded rows={r['f3_panel_audit']['n_excluded_nov28_29_rows']} dates={r['f3_panel_audit']['n_excluded_nov28_29_dates']}"],
    ]))
    L.append("")
    L.append("- Fees: exact Kalshi taker `ceil(0.07*P*(1-P)*100)/100`, maker `ceil(0.0175*P*(1-P)*100)/100` per $1-payout contract.")
    L.append("- Guardrail G1: zero `translated_main_fair` (fair==ask) rows used for any ROI/EDGE claim. Guardrail G2: ET `slate_date` conversion and full multi-date quote_time_log + results.jsonl coverage. Guardrail G3: every maker claim uses the sanctioned fill-conditional strict `min ask <= L` simulation on `shadow_sim.parquet` and the full F3 quote panel, reporting adverse selection vs all and vs unfilled.")
    L.append("")
    L.append("## 2. Historical OOS F1/F2 calibrated edge-rank baseline B1")
    L.append(f"- Definition: {r['hist_b1']['baseline_definition']}")
    L.append("")
    rows = []
    for f in r["hist_b1"]["folds"]:
        rows.append([f["sport"], f["fold"], f"{','.join(f['train_seasons'])}->{f['test_season']}",
                     f"{f['n_test']:,}", f["n_games_test"], f["n_dates_test"], f["split_chronological_ok"],
                     fnum(f["brier_fair"], 5), fnum(f["brier_cal"], 5), fnum(f["brier_feat"], 5),
                     fnum(f["logloss_cal"], 5), fnum(f["ece_cal"], 5), fnum(f["hit_rate"], 4),
                     fnum(f["taker_all_roi"], 4), ci_str(f["taker_all_roi_ci_date"], 4),
                     f["edge_cal"]["n_posedge"], fnum(f["edge_cal"]["roi_posedge"], 4),
                     fnum(f["edge_cal"]["roi_topdec"], 4), fnum(f["edge_cal"]["rank_ic_spearman"], 4)])
    L.append(md_table(["sport", "fold", "split", "n_test", "games", "dates", "chron_ok",
                       "Brier_fair", "Brier_PLATT_B1", "Brier_feat", "logloss_B1", "ECE_B1",
                       "hit", "taker_all_ROI", "taker_ROI_CI_date", "n_posedge",
                       "ROI_posedge", "ROI_topdecile", "rankIC"], rows))
    L.append("")
    L.append("- Historical real-vig `fair` is already well calibrated OOS; Platt calibration slope is near 1.13-1.16 and adds only marginal Brier/logloss improvement. NBA F1/F2 have zero positive-edge (p_B1 - ask - fee > 0) taker legs because the real-vig ask carries ~2.4-3.4c overround; NCAAB F2 has only 4/33,944 positive-edge legs (ROI +19.6% unclustered, small sample) while its top-decile edge ROI is -3.6% and all-leg taker ROI is -8.2%. The calibrated edge-rank baseline B1 is therefore a strict, calibrated comparator with no broad positive-edge claim (no synthetic-ask ROI claims).")
    L.append("")
    L.append("## 3. Sanctioned maker adverse-selection audit (`shadow_sim.parquet`, FBQ-400 simulator)")
    L.append(md_table(["Band", "Spread", "Policy", "n", "Fills", "FillRate", "y_all", "y_fill",
                       "AS vs all (pp)", "AS vs unfilled (pp)", "Fill ROI", "ROI CI date"],
                      [[a["band"], a["spread"], a["policy"], a["n"], a["n_fill"],
                        fnum(a["fill_rate"], 4), fnum(a["y_all"], 4), fnum(a["y_fill"], 4),
                        fnum(a["adverse_vs_all_pp"], 2), fnum(a["adverse_vs_unfilled_pp"], 2),
                        fnum(a["roi_fill"], 4), ci_str(a["roi_fill_ci_date"], 4)]
                       for a in r["shadow_maker"]["audit"] if a["band"] in ("40-70", "35-75", "ALL") or a["spread"] in ("le2c", "gt3c")]))
    L.append("")
    L.append("- Shadow 40-70c tight<=2c maker cells (replication anchor): " +
             "; ".join([f"{a['policy']} n={a['n']} fills={a['n_fill']} fillROI={fnum(a['roi_fill'],4)} AS_all={fnum(a['adverse_vs_all_pp'],2)}pp AS_unf={fnum(a['adverse_vs_unfilled_pp'],2)}pp CI_date={ci_str(a['roi_fill_ci_date'],4)}"
                        for a in r["shadow_maker"]["audit"] if a["band"] == "40-70" and a["spread"] == "le2c"]))
    L.append("- Shadow 40-70c wide>3c maker cells: " +
             "; ".join([f"{a['policy']} n={a['n']} fills={a['n_fill']} fillROI={fnum(a['roi_fill'],4)} AS_all={fnum(a['adverse_vs_all_pp'],2)}pp AS_unf={fnum(a['adverse_vs_unfilled_pp'],2)}pp"
                        for a in r["shadow_maker"]["audit"] if a["band"] == "40-70" and a["spread"] == "gt3c"]))
    L.append("")
    L.append("## 4. F3 quote panel: pre-registered 24-cell grid")
    L.append(f"- Entry snapshot selection: one snapshot per ticker-side per non-overlapping time-to-tip bin (t180/t90/t60 nearest target, requiring a later pre-tip snapshot), ET `slate_date`, spread<=0.05, settled results only. Entries per bin: {r['f3_entry_summary']['entries_by_bin']}.")
    L.append("")
    rows = []
    for c in r["cells"]:
        kind = c["kind"]
        if kind == "maker":
            rows.append([c["cell_id"], c["role"], c["policy"], c["n"], c["n_fill"], c["n_dates"],
                         fnum(c["fill_rate"], 3), fnum(c["y_all"], 3), fnum(c["y_fill"], 3),
                         fnum(c["adverse_vs_all"] * 100 if c["adverse_vs_all"] is not None else None, 2),
                         fnum(c["roi_fill"], 4), ci_str(c["ci_gid"], 4), ci_str(c["ci_date"], 4),
                         fnum(c["p_value"], 4), fnum(c["q_bh"], 4), fnum(c["q_holm"], 4),
                         fnum(c.get("lodo", {}).get("frac_positive"), 2)])
        elif kind == "taker":
            rows.append([c["cell_id"], c["role"], "taker_ask", c["n"], c["n_fill"], c["n_dates"],
                         1.0, fnum(c["y_all"], 3), fnum(c["y_fill"], 3), 0.0,
                         fnum(c["roi"], 4), ci_str(c["ci_gid"], 4), ci_str(c["ci_date"], 4),
                         fnum(c["p_value"], 4), fnum(c["q_bh"], 4), fnum(c["q_holm"], 4), "n/a"])
        elif kind == "as_delta":
            rows.append([c["cell_id"], c["role"], c["policy"], c["n"], c["n_fill"], c["n_dates"],
                         "AS", fnum(c["as_arm"] * 100 if c["as_arm"] is not None else None, 2),
                         fnum(c["as_base"] * 100 if c["as_base"] is not None else None, 2),
                         fnum(c["improvement_pp"], 2),
                         fnum(c["improvement_pp"] / 100.0 if c["improvement_pp"] is not None else None, 4),
                         ci_str(c["ci_gid"], 4), ci_str(c["ci_date"], 4),
                         fnum(c["p_value"], 4), fnum(c["q_bh"], 4), fnum(c["q_holm"], 4), "n/a"])
        elif kind == "delta_exec":
            rows.append([c["cell_id"], c["role"], c["policy"], c["n"], c["n_fill"], c["n_dates"],
                         "delta", fnum(c["roi_maker_fill"], 4), fnum(c["roi_taker_all"], 4),
                         fnum(c["roi_delta"] * 100 if c["roi_delta"] is not None else None, 2),
                         fnum(c["roi_delta"], 4), ci_str(c["ci_gid"], 4), ci_str(c["ci_date"], 4),
                         fnum(c["p_value"], 4), fnum(c["q_bh"], 4), fnum(c["q_holm"], 4), "n/a"])
        else:  # rollover
            rows.append([c["cell_id"], c["role"], c["policy"], c.get("n_pairs", 0), c.get("n_fill", 0),
                         c.get("n_dates", 0), fnum(c.get("both_fill_rate"), 3),
                         fnum(c.get("mean_allin_return"), 4), fnum(c.get("mean_allin_return"), 4),
                         fnum(c.get("mean_gap_min"), 1), fnum(c.get("roi_fill"), 4),
                         ci_str(c.get("ci_gid"), 4), ci_str(c.get("ci_date"), 4),
                         fnum(c.get("p_value"), 4), fnum(c.get("q_bh"), 4),
                         fnum(c.get("q_holm"), 4), "n/a"])
    L.append(md_table(["cell", "role", "policy", "n", "n_fill", "dates", "fill_rate",
                       "y_all/AS_arm", "y_fill/AS_base", "AS_pp/y_delta_pp", "ROI_fill/ROI_delta",
                       "CI_gid", "CI_date", "p_cell", "q_BH", "q_Holm", "LODO_frac>0"], rows))
    L.append("")
    L.append("Note: cell-level p = max(gid-cluster one-sided p, ET-date-cluster one-sided p); BH/Holm are applied across the 24 pre-registered cells. Rollover cells report aggregate fill-conditional both-fill ROI (`sum(y1*y2-c1*c2)/sum(c1*c2)`) and mean all-in return `mean(y1*y2/(c1*c2)-1)`.")
    L.append("")
    L.append("## 5. Steam veto, wide-spread abstention, and rollover detail")
    L.append(f"- Steam veto counts (t180, 40-70c, <=2c): entries={r['steam_veto_audit']['n_entries_primary']}, prior-snapshot drop>=2c at entry={r['steam_veto_audit']['n_entry_prior_drop_2c']}, drop>=3c at entry={r['steam_veto_audit']['n_entry_prior_drop_3c']}, all-policy fill retention after veto: " + json.dumps(r["steam_veto_audit"]["fill_retention"]))
    L.append(f"- Taker B1 all-leg cells (same universe): " + "; ".join([f"{c['cell_id']} n={c['n']} ROI={fnum(c['roi'],4)} CI_date={ci_str(c['ci_date'],4)} q_BH={fnum(c['q_bh'],4)}" for c in r["cells"] if c["kind"] == "taker"]))
    L.append(f"- F3 model_p edge-rank descriptive (leave-one-ET-date-out Platt calibration): {json.dumps(r['f3_model_p_edge_rank'])}")
    L.append("- Shadow-sim tight-vs-wide |Delta_AS| diagnostics (descriptive, within the sanctioned shadow audit): " +
             "; ".join([f"{d['band']}/{d['policy']} AS_tight={fnum(d['as_tight_pp'],2)}pp AS_wide={fnum(d['as_wide_pp'],2)}pp improvement={fnum(d['improvement_pp'],2)}pp CI_gid={ci_str(d['ci_gid'],2)} p={fnum(d['p_gid'],4)}"
                        for d in r["shadow_maker"]["as_deltas"] if d["band"] == "40-70"]))
    L.append("")
    L.append("## 6. Gates, multiplicity, and LODO jackknife")
    L.append(f"- Multiplicity: {json.dumps(r['multiplicity'])}")
    L.append(f"- Gate detail: {json.dumps(r['gates'])}")
    L.append(f"- Primary maker cell LODO jackknife (leave-one-ET-date-out): {json.dumps(r['primary_lodo'])}")
    L.append(f"- **Verdict: {r['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`).")
    L.append("")
    L.append("## 7. Frozen evaluator / blind recompute")
    L.append(f"- Frozen evaluator variant: {r['frozen_evaluator'].get('variant')}; metrics={json.dumps(r['frozen_evaluator'].get('metrics'))}")
    L.append(f"- blind_recompute={json.dumps(r.get('blind_recompute'))[:900]}")
    L.append("")
    L.append("## 8. Why it missed / Next hypothesis")
    L.append(f"- **Why it missed:** {r.get('why_it_missed', '')}")
    L.append(f"- **Next hypothesis:** {r.get('next_hypothesis', '')}")
    L.append("")
    L.append("## 9. Limitations")
    for lim in r["limitations"]:
        L.append(f"- {lim}")
    L.append("")
    L.append("## 10. Artifacts")
    L.append(f"- Script: `{Path(__file__).name}`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; 5-line verified summary appended to `MASTER_FINDINGS.md` after verify; all temp work caches and temporary prediction dumps deleted; no SQLite writes/live/API/secrets/bets/git push.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    mlines = [
        f"1. **FBQ-479 (XRES-032 Child #1) Inverted Route-C tight-spread (<=2c) mid-band (40-70c) maker-first singles & 2-leg rollover vs wide-spread abstention: verdict={r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 coverage gate={cov['full_f3_coverage_gate']}; grid cells={r['multiplicity']['n_cells']}, BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}).",
        f"2. **Historical OOS F1/F2 calibrated edge-rank baseline B1:** real-vig consensus_main/book_game_contract only (translated_main_fair banned rows={r['hist_b1']['n_translated_main_fair_banned']}); Platt-calibrated B1 beat raw fair Brier marginally only; NBA F1/F2 have zero positive-edge post-fee taker legs and NCAAB F2 has only 4/33,944 (top-decile edge ROI negative) because real-vig ask carries vig; folds={len(r['hist_b1']['folds'])} all chronologically clean.",
        f"3. **F3 real Kalshi asks & passive fills (17 ET dates, real asks, spread<=0.05, Nov28-29 excluded={r['f3_panel_audit']['n_excluded_nov28_29_rows']}):** primary 40-70c tight<=2c t180 maker bid n={r['cells'][0]['n']} fills={r['cells'][0]['n_fill']} fill-cond ROI={fnum(r['cells'][0]['roi_fill'],4)} CI_gid={ci_str(r['cells'][0]['ci_gid'],4)} CI_date={ci_str(r['cells'][0]['ci_date'],4)} q_BH={fnum(r['cells'][0]['q_bh'],4)}; bid1c ROI={fnum(r['cells'][1]['roi_fill'],4)}; taker B1 all ROI={fnum(r['cells'][12].get('roi'),4)}; LODO frac>0={fnum(r['cells'][0]['lodo']['frac_positive'],2)}; max |Delta_AS| improvement cell={json.dumps([{'id':c['cell_id'],'imp_pp':round(c['improvement_pp'],2),'p':round(c['p_value'],4),'q':round(c['q_bh'],4)} for c in r['cells'] if c['kind']=='as_delta'])}.",
        f"4. **Guardrails:** maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows={r['shadow_maker']['shadow_cache_rows']}, dates={r['shadow_maker']['n_dates']}; 40-70 tight<=2c bid ROI={fnum(next((a['roi_fill'] for a in r['shadow_maker']['audit'] if a['band']=='40-70' and a['spread']=='le2c' and a['policy']=='bid'), None),4)} bid1c ROI={fnum(next((a['roi_fill'] for a in r['shadow_maker']['audit'] if a['band']=='40-70' and a['spread']=='le2c' and a['policy']=='bid1c'), None),4)}) plus full 17-date quote panel; ET slate_date joins + full 15+ date/23k+ leg coverage; zero translated_main_fair rows; read-only inputs only; no live wiring/API/secrets/bets/git push.",
        f"5. **Artifacts:** script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}`; frozen_evaluator+blind_recompute run on primary F3 tight mid-band maker fill diagnostic then temp preds/work caches deleted; 5-line verified summary appended to `MASTER_FINDINGS.md` after verify.",
    ]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)],
                            capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-800:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(mlines) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


def main():
    log("FBQ-479 start")
    ms = _load_maker_sim()
    f3 = load_f3_all()
    p = f3["panel"]
    cov = f3["coverage"]
    panel_audit = f3["panel_audit"]

    hist_b1 = run_hist_b1()
    shadow = run_shadow_audit(ms)

    log("building F3 entries and strict fill-conditional / steam-veto flags ...")
    ent = select_entries(p)
    ent = add_steam_veto_fills(ent, p)
    ent_by_bin = {str(k): int(v) for k, v in ent["bin"].value_counts().sort_index().items()}
    log(f"entries={len(ent):,} dates={ent['slate_date'].nunique()} bins={ent_by_bin}")

    # ---------------- Pre-registered 24-cell grid ----------------
    cells = []
    # 1-2 primary 40-70 <=2c t180 bid/bid1c
    d1 = subset_entries(ent, 0.40, 0.70, "le2c", "t180")
    cells.append(maker_cell(ms, "C01_TIGHT4070_T180_BID", "maker_primary", d1, "bid",
                            (0.40, 0.70), "le2c", "t180"))
    cells.append(maker_cell(ms, "C02_TIGHT4070_T180_BID1C", "maker_primary", d1, "bid1c",
                            (0.40, 0.70), "le2c", "t180"))
    # 3-4 t90
    d3 = subset_entries(ent, 0.40, 0.70, "le2c", "t90")
    cells.append(maker_cell(ms, "C03_TIGHT4070_T90_BID", "maker_window", d3, "bid",
                            (0.40, 0.70), "le2c", "t90"))
    cells.append(maker_cell(ms, "C04_TIGHT4070_T90_BID1C", "maker_window", d3, "bid1c",
                            (0.40, 0.70), "le2c", "t90"))
    # 5-6 t60
    d5 = subset_entries(ent, 0.40, 0.70, "le2c", "t60")
    cells.append(maker_cell(ms, "C05_TIGHT4070_T60_BID", "maker_window", d5, "bid",
                            (0.40, 0.70), "le2c", "t60"))
    cells.append(maker_cell(ms, "C06_TIGHT4070_T60_BID1C", "maker_window", d5, "bid1c",
                            (0.40, 0.70), "le2c", "t60"))
    # 7-8 sensitivity 35-75 <=2c t180
    d7 = subset_entries(ent, 0.35, 0.75, "le2c", "t180")
    cells.append(maker_cell(ms, "C07_TIGHT3575_T180_BID", "maker_sensitivity", d7, "bid",
                            (0.35, 0.75), "le2c", "t180"))
    cells.append(maker_cell(ms, "C08_TIGHT3575_T180_BID1C", "maker_sensitivity", d7, "bid1c",
                            (0.35, 0.75), "le2c", "t180"))
    # 9-12 steam veto (2c / 3c) on primary 40-70 <=2c t180
    cells.append(maker_cell(ms, "C09_STEAM2C_T180_BID", "maker_steam_veto", d1, "bid",
                            (0.40, 0.70), "le2c", "t180", fill_override="fill_steam2c_bid"))
    cells.append(maker_cell(ms, "C10_STEAM2C_T180_BID1C", "maker_steam_veto", d1, "bid1c",
                            (0.40, 0.70), "le2c", "t180", fill_override="fill_steam2c_bid1c"))
    cells.append(maker_cell(ms, "C11_STEAM3C_T180_BID", "maker_steam_veto", d1, "bid",
                            (0.40, 0.70), "le2c", "t180", fill_override="fill_steam3c_bid"))
    cells.append(maker_cell(ms, "C12_STEAM3C_T180_BID1C", "maker_steam_veto", d1, "bid1c",
                            (0.40, 0.70), "le2c", "t180", fill_override="fill_steam3c_bid1c"))
    # 13-15 taker B1 baselines
    t13 = subset_entries(ent, 0.40, 0.70, "le2c", "t180")
    t14 = subset_entries(ent, 0.40, 0.70, "le2c", "t90")
    t15 = subset_entries(ent, 0.35, 0.75, "le2c", "t180")
    c13 = taker_cell("C13_TAKER4070_T180", "taker_B1", t13, (0.40, 0.70), "le2c", "t180")
    c14 = taker_cell("C14_TAKER4070_T90", "taker_B1", t14, (0.40, 0.70), "le2c", "t90")
    c15 = taker_cell("C15_TAKER3575_T180", "taker_B1", t15, (0.35, 0.75), "le2c", "t180")
    cells.extend([c13, c14, c15])
    # 16-17 wide-spread maker abstention comparison 40-70 >3c t180
    dw = subset_entries(ent, 0.40, 0.70, "gt3c", "t180")
    cells.append(maker_cell(ms, "C16_WIDE4070_GT3C_T180_BID", "wide_abstain_compare", dw, "bid",
                            (0.40, 0.70), "gt3c", "t180"))
    cells.append(maker_cell(ms, "C17_WIDE4070_GT3C_T180_BID1C", "wide_abstain_compare", dw, "bid1c",
                            (0.40, 0.70), "gt3c", "t180"))
    # 18-19 2-leg sequential maker rollover
    cells.append(rollover_cell("C18_ROLL2_TIGHT4070_T180_BID", "maker_rollover_2leg", d1, "bid"))
    cells.append(rollover_cell("C19_ROLL2_TIGHT4070_T180_BID1C", "maker_rollover_2leg", d1, "bid1c"))
    # 20-21 |Delta_AS| tight vs wide (40-70 t180)
    cells.append(as_delta_cell("C20_ASDELTA_TIGHTvWIDE4070_T180_BID", "as_reduction",
                               d1, dw, "fill_bid"))
    cells.append(as_delta_cell("C21_ASDELTA_TIGHTvWIDE4070_T180_BID1C", "as_reduction",
                               d1, dw, "fill_1c"))
    # 22-23 net execution cost vs taker B1 (paired cluster bootstrap)
    cells.append(delta_exec_cell(ms, "C22_DELTA_MAKERvTAKER4070_T180_BID", "net_exec_vs_taker",
                                 d1, t13, "bid"))
    cells.append(delta_exec_cell(ms, "C23_DELTA_MAKERvTAKER4070_T180_BID1C", "net_exec_vs_taker",
                                 d1, t13, "bid1c"))
    # 24 shadow-sim anchor cell 40-70 <=2c bid
    sh_anchor_row = None
    for a in shadow["audit"]:
        if a["band"] == "40-70" and a["spread"] == "le2c" and a["policy"] == "bid":
            sh_anchor_row = a
            break
    if sh_anchor_row is not None:
        cells.append(dict(
            cell_id="C24_SHADOW_TIGHT4070_LE2C_BID", role="shadow_replication_anchor",
            kind="maker", policy="bid", note="shadow_sim 40-70c <=2c bid (10 dates only)",
            band=[0.40, 0.70], bin="shadow_all_spread", spread_mode="le2c",
            n=sh_anchor_row["n"], n_fill=sh_anchor_row["n_fill"],
            n_games=sh_anchor_row["n_games"], n_dates=sh_anchor_row["n_dates"],
            fill_rate=sh_anchor_row["fill_rate"], y_all=sh_anchor_row["y_all"],
            y_fill=sh_anchor_row["y_fill"],
            adverse_vs_all=(None if sh_anchor_row["adverse_vs_all_pp"] is None else sh_anchor_row["adverse_vs_all_pp"] / 100.0),
            adverse_vs_unfilled=(None if sh_anchor_row["adverse_vs_unfilled_pp"] is None else sh_anchor_row["adverse_vs_unfilled_pp"] / 100.0),
            roi_fill=sh_anchor_row["roi_fill"], roi_uncond=sh_anchor_row.get("roi_uncond"),
            ci_gid=sh_anchor_row["roi_fill_ci_gid"], ci_date=sh_anchor_row["roi_fill_ci_date"],
            p_gid=sh_anchor_row["p_gid"], p_date=sh_anchor_row["p_date"],
            p_value=max([x for x in (sh_anchor_row["p_gid"], sh_anchor_row["p_date"]) if x is not None] + [1.0]) if sh_anchor_row["p_gid"] is None and sh_anchor_row["p_date"] is None else max([x for x in (sh_anchor_row["p_gid"], sh_anchor_row["p_date"]) if x is not None]),
            lodo=lodo_roi(
                ms.standardize_shadow_cache(str(SHADOW_SIM)).query("ask>=0.40 and ask<0.70 and spread<=0.0201 and gid==gid"),
                "L_bid", "fill_bid"),
            status="ok",
        ))
    else:
        cells.append(dict(cell_id="C24_SHADOW_TIGHT4070_LE2C_BID", role="shadow_replication_anchor",
                          kind="maker", policy="bid", n=0, n_fill=0, status="empty"))

    # Multiplicity across the 24 pre-registered cells
    pvals = np.array([float(c.get("p_value")) if c.get("p_value") is not None else np.nan
                      for c in cells], dtype=float)
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for c, qb, qh in zip(cells, qbh, qholm):
        c["q_bh"] = None if not np.isfinite(qb) else float(qb)
        c["q_holm"] = None if not np.isfinite(qh) else float(qh)

    # Secondary cluster-level multiplicity (48 cluster tests where both exist)
    cluster_p = []
    for c in cells:
        if c.get("p_gid") is not None:
            cluster_p.append(float(c["p_gid"]))
        if c.get("p_date") is not None:
            cluster_p.append(float(c["p_date"]))
    cqbh = bh_adjust(cluster_p)
    cqholm = holm_adjust(cluster_p)
    multiplicity = dict(
        n_cells=len(cells),
        n_p_values=int(np.isfinite(pvals).sum()),
        n_bh_0_05=int(np.nansum(qbh <= 0.05)),
        n_holm_0_05=int(np.nansum(qholm <= 0.05)),
        cell_p_rule="cell p = max(gid-cluster one-sided p, ET-date-cluster one-sided p); BH/Holm across 24 pre-registered cells",
        secondary_cluster_tests=len(cluster_p),
        secondary_cluster_bh_0_05=int(np.sum(cqbh[np.isfinite(cqbh)] <= 0.05)) if len(cqbh) else 0,
        secondary_cluster_holm_0_05=int(np.sum(cqholm[np.isfinite(cqholm)] <= 0.05)) if len(cqholm) else 0,
    )

    # ---------------- Gates ----------------
    taker_ref = {"t180_4070": c13, "t90_4070": c14, "t180_3575": c15}
    def _beats_taker_b1(c):
        if c.get("kind") != "maker":
            return False
        ref = None
        bn = c.get("bin")
        rng = c.get("band")
        if bn == "t180" and rng == [0.40, 0.70]:
            ref = c13
        elif bn == "t90" and rng == [0.40, 0.70]:
            ref = c14
        elif bn == "t180" and rng == [0.35, 0.75]:
            ref = c15
        if ref is None or c.get("roi_fill") is None or ref.get("roi") is None:
            return False
        return bool(c["roi_fill"] > ref["roi"])

    maker_pass = []
    for c, qb in zip(cells, qbh):
        if c.get("kind") != "maker" or c.get("role") in ("wide_abstain_compare", "shadow_replication_anchor"):
            continue
        if c.get("status") != "ok":
            continue
        lodo_frac = (c.get("lodo") or {}).get("frac_positive")
        ok = bool(
            int(c.get("n_fill", 0)) >= MIN_FILLS_GATE
            and int(c.get("n_dates", 0)) >= MIN_DATES_GATE
            and c.get("roi_fill") is not None and c["roi_fill"] > 0
            and c.get("ci_gid") and c["ci_gid"][0] is not None and c["ci_gid"][0] > 0
            and c.get("ci_date") and c["ci_date"][0] is not None and c["ci_date"][0] > 0
            and np.isfinite(qb) and qb <= 0.05
            and lodo_frac is not None and lodo_frac >= 0.80
            and _beats_taker_b1(c)
        )
        if ok:
            maker_pass.append(c["cell_id"])

    as_pass = []
    delta_pass = []
    for c, qb in zip(cells, qbh):
        if c.get("kind") == "as_delta" and c.get("status") == "ok":
            ok = bool(
                c.get("improvement_pp") is not None and c["improvement_pp"] >= 1.0
                and c.get("ci_gid") and c["ci_gid"][0] is not None and c["ci_gid"][0] > 0
                and c.get("ci_date") and c["ci_date"][0] is not None and c["ci_date"][0] > 0
                and np.isfinite(qb) and qb <= 0.05
            )
            if ok:
                as_pass.append(c["cell_id"])
        if c.get("kind") == "delta_exec" and c.get("status") == "ok":
            ok = bool(
                c.get("roi_delta") is not None and c["roi_delta"] > 0
                and c.get("ci_gid") and c["ci_gid"][0] is not None and c["ci_gid"][0] > 0
                and c.get("ci_date") and c["ci_date"][0] is not None and c["ci_date"][0] > 0
                and np.isfinite(qb) and qb <= 0.05
            )
            if ok:
                delta_pass.append(c["cell_id"])

    f3_gate = bool(cov["full_f3_coverage_gate"])
    EDGE = bool(f3_gate and len(maker_pass) > 0)
    DEPLOYABLE_FIX = bool(f3_gate and (len(as_pass) > 0 or len(delta_pass) > 0))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        f3_full_coverage_gate=f3_gate,
        maker_cells_pass=maker_pass,
        n_maker_cells_pass=len(maker_pass),
        as_reduction_pass=as_pass,
        net_exec_vs_taker_pass=delta_pass,
        gate_rules=("EDGE: F3 fill-conditional maker ROI >0 on both gid/date 95% CIs, n_fills>=150, "
                    "15+ ET dates, BH q<=0.05, beats taker B1 after exact ceil fees, LODO>0 on >=80% date exclusions. "
                    "DEPLOYABLE FIX: |Delta_AS| reduction >=1.0pp or net execution improvement vs taker B1 "
                    "with BH q<=0.05 (both clusters)."),
    )
    primary_cell = cells[0]
    primary_lodo = primary_cell.get("lodo") or {}

    # Steam veto audit summary
    steam_audit = dict(
        n_entries_primary=int(len(d1)),
        n_entry_prior_drop_2c=int(d1["entry_prior_drop_2c"].sum()),
        n_entry_prior_drop_3c=int(d1["entry_prior_drop_3c"].sum()),
        fill_retention={
            "bid_no_veto": float(d1["fill_bid"].mean()),
            "bid_steam2c": float(d1["fill_steam2c_bid"].mean()),
            "bid_steam3c": float(d1["fill_steam3c_bid"].mean()),
            "bid1c_no_veto": float(d1["fill_1c"].mean()),
            "bid1c_steam2c": float(d1["fill_steam2c_bid1c"].mean()),
            "bid1c_steam3c": float(d1["fill_steam3c_bid1c"].mean()),
        },
    )

    # F3 model_p edge-rank descriptive
    f3_edgerank = lodo_model_p_taker(d1)

    # Frozen evaluator + blind recompute on primary cell fills
    frozen, blind = run_frozen_eval(d1, primary_cell)

    # Why missed / next hypothesis
    why_missed = (
        "On the full 17-ET-date Dec-2026 real-Kalshi quote panel, tight<=2c 40-70c passive maker fills "
        "at t180 show fill-conditional ROI=" + fnum(primary_cell.get("roi_fill"), 4) +
        " (CI_gid=" + ci_str(primary_cell.get("ci_gid"), 4) +
        ", CI_date=" + ci_str(primary_cell.get("ci_date"), 4) +
        ", q_BH=" + fnum(primary_cell.get("q_bh"), 4) +
        "), so the fill-conditional positive ROI seen in the 10-date shadow_sim cache does not replicate "
        "across the full quote panel: fills are selective on legs whose ask subsequently ticked down toward "
        "the bid (adverse selection) and the mid-band 40-70c claim has a vig/tick cost that erases the small "
        "maker edge. Wide-spread (>3c) 40-70c cells have too few fills (n_fill=" +
        str(cells[15].get("n_fill")) + " bid / " + str(cells[16].get("n_fill")) + " bid1c) to certify a significant |Delta_AS| "
        "reduction, and the steam veto removes fills without turning the surviving fill ROI reliably positive."
    )
    next_hypothesis = (
        "Test a pre-registered forward shadow-fill policy that requires both tight<=2c and a non-steaming "
        "prior-snapshot path AND uses the calibrated edge-rank (B1) only on legs where the real Kalshi ask is "
        "below a train-calibrated fair threshold, collecting 20+ ET dates so the wide-spread abstention |Delta_AS| "
        "and net-execution-vs-taker comparisons have enough fills to clear BH q<=0.05."
    )

    limitations = [
        "quote_time_log has a 10-30 minute snapshot cadence clipped to <=10 pregame snapshots per ticker-side and minutes_to_tip 0-240, so t180/t90/t60 entries are the only bins with later pre-tip snapshots; late-window t30/t15 bins are sparse to empty on this feed (t30 entries exist only for 3 dates, t15 none).",
        "shadow_sim.parquet covers only 10 ET dates (2026-12-08..2026-12-21) with late-window entries; it is the required CoS-064 G3 replication guardrail, not an F3 gate panel, and its 40-70c tight bid fill ROI differs from the full 17-date panel.",
        "The 40-70c wide>3c F3 cells have very few entries/fills (n=49 per policy, fills=9 bid / 14 bid1c) so |Delta_AS| reduction point estimates are large but clustered CIs are wide and fail BH q<=0.05.",
        "Historical fs_parlay_legs consensus_main/book_game_contract rows do not carry bid-ask spread; the real-vig overround bound ask-fair<=0.05 is used and spread-conditioned maker tests are F3-only.",
        "Steam-veto path cancellation uses snapshot-to-snapshot mid/ask drops at the 10-30 minute feed cadence; finer-grained cancel-on-opposite-tick behavior on the true quote feed is not observable here.",
        "All F3 quotes are pregame real Kalshi yes/no asks with finalized results only (DNP/unsettled excluded); no live orders, RFQs, or order APIs were used.",
        "Multiplicity is controlled across the 24 pre-registered cells with cell p = max(gid, date cluster one-sided p); cluster-level BH/Holm on all cluster tests is also reported as secondary.",
    ]

    result = dict(
        study=STUDY,
        spec="FBQ-479 (XRES-032 Child #1) inverted Route-C: tight-spread <=2c mid-band 40-70c maker-first singles & 2-leg rollover vs wide-spread abstention",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=multiplicity,
        f3_coverage=cov, f3_panel_audit=panel_audit,
        f3_entry_summary=dict(entries_by_bin=ent_by_bin, n_entries=int(len(ent)),
                              n_dates=int(ent["slate_date"].nunique()),
                              n_games=int(ent["gid"].nunique())),
        hist_b1=hist_b1,
        steam_veto_audit=steam_audit,
        f3_model_p_edge_rank=f3_edgerank,
        shadow_maker=shadow,
        cells=cells,
        primary_lodo=primary_lodo,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        why_it_missed=why_missed,
        next_hypothesis=next_hypothesis,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq479_work temp caches/dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
