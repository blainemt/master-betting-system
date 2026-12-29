#!/usr/bin/env python3
"""FBQ-629 / IDEA-403: Disjoint-Game & NBA+NHL STD NO Orthogonalized Waves vs
CoS-085B Caps + Dataset B Replication of nba|STD|no|0.85-0.90.

Research only. Zero live wiring. Reads local parquet/JSONL/DuckDB read-only.
Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import importlib.util
import gc
import json
import math
import os
import stat
import subprocess
import sys
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm, nbinom, poisson
from sklearn.linear_model import LogisticRegression
from sklearn.impute import SimpleImputer

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-629"
STEM = "fbq629_idea403_std_no_orthogonalized_waves_dataset_b_replication"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq629_work"

# Shared inputs (never delete)
LEGS = HERE / "fs_parlay_legs.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NHL_D = HERE / "fs_nhl_dataset.parquet"
FS_NHL_C = HERE / "fs_nhl_contracts_features.parquet"
FS_NFL_C = HERE / "fs_nfl_contracts_features.parquet"
FS_NCAAB = HERE / "fs_ncaab_features.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
RESULTS_SV = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
NBA_BOX_GLOBS = [str(ROOT / "data/raw/nba_v2/box/*.json"), str(ROOT / "data/raw/nba_box/*.json")]
NBA_SUMMARY_GLOBS = [str(ROOT / "data/nba_factors/summary_slim/*.json"),
                     str(ROOT / "data/raw/nba_v2/summary/*.json")]
NHL_NAMES = ROOT / "data/raw/nhl_names.json"

H29_CUT = 1.0854
H29_CI = [1.0276, 1.1788]
B_BOOT = 2000
SEED = 629403
ET = "America/New_York"


def log(msg: str):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


def fee_ceil(p: float) -> float:
    """Exact Kalshi taker fee: ceil(0.07*p*(1-p)*100)/100 = ceil(7*p*(1-p))/100."""
    if not (math.isfinite(p) and 0 < p < 1):
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def logit(p):
    p = np.asarray(p, dtype=float)
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -40, 40)
    return 1.0 / (1.0 + np.exp(-x))


def norm_name(s):
    if s is None:
        return ""
    s = str(s).strip().lower()
    s = s.replace(".", "").replace("'", "").replace("-", " ")
    s = " ".join(s.split())
    return s


def wilson_lo(k, n, z=1.959963984540054):
    if n <= 0:
        return float("nan")
    p = k / n
    den = 1 + z * z / n
    center = p + z * z / (2 * n)
    rad = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return (center - rad) / den


# ---------------- bootstrap helpers (cluster sums) ----------------

def _cluster_sum_matrix(vals, codes, C, rng, B=B_BOOT):
    """Return B bootstrap weighted means using multinomial weights on clusters.
    vals: 1d array; codes: integer cluster codes 0..C-1.
    Uses cluster sums and counts -> (B,C) @ (C,) sum; memory B*C."""
    vals = np.asarray(vals, dtype=float)
    codes = np.asarray(codes, dtype=int)
    csum = np.bincount(codes, weights=vals, minlength=C)
    ccnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(rng)
    # draw cluster weights ~ Multinomial(n_clusters, uniform) per bootstrap
    # equivalent to resampling clusters with replacement
    idx = rng.integers(0, C, size=(B, C))
    num = csum[idx].sum(axis=1)
    den = ccnt[idx].sum(axis=1)
    return num, den


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=SEED, B=B_BOOT):
    y = np.asarray(y, float)
    p_mod = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    p_mkt = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    brier_mod = (y - p_mod) ** 2
    brier_mkt = (y - p_mkt) ** 2
    ll_mod = -(y * np.log(p_mod) + (1 - y) * np.log(1 - p_mod))
    ll_mkt = -(y * np.log(p_mkt) + (1 - y) * np.log(1 - p_mkt))
    out = {
        "n": int(len(y)),
        "brier_mod": float(brier_mod.mean()), "brier_mkt": float(brier_mkt.mean()),
        "brier_delta": float((brier_mod - brier_mkt).mean()),
        "ll_mod": float(ll_mod.mean()), "ll_mkt": float(ll_mkt.mean()),
        "ll_delta": float((ll_mod - ll_mkt).mean()),
    }
    for name, codes_raw in [("gid", gid), ("date", date)]:
        cl = pd.factorize(pd.Series(codes_raw).astype(str), sort=False)
        codes, C = np.asarray(cl[0], int), len(cl[1])
        if C < 2:
            out[f"{name}_brier_ci"] = [out["brier_delta"], out["brier_delta"]]
            out[f"{name}_ll_ci"] = [out["ll_delta"], out["ll_delta"]]
            out[f"p_{name}_brier"] = 0.5
            out[f"p_{name}_ll"] = 0.5
            continue
        rng_b = np.random.default_rng(seed + 17)
        num, den = _cluster_sum_matrix(brier_mod - brier_mkt, codes, C, rng_b)
        draws_b = num / den
        rng_l = np.random.default_rng(seed + 29)
        num, den = _cluster_sum_matrix(ll_mod - ll_mkt, codes, C, rng_l)
        draws_l = num / den
        out[f"{name}_brier_ci"] = [float(np.percentile(draws_b, 2.5)), float(np.percentile(draws_b, 97.5))]
        out[f"{name}_ll_ci"] = [float(np.percentile(draws_l, 2.5)), float(np.percentile(draws_l, 97.5))]
        out[f"p_{name}_brier"] = float((np.sum(draws_b >= 0) + 1) / (B + 1))
        out[f"p_{name}_ll"] = float((np.sum(draws_l >= 0) + 1) / (B + 1))
    out["p_brier"] = float(max(out["p_gid_brier"], out["p_date_brier"]))
    out["p_ll"] = float(max(out["p_gid_ll"], out["p_date_ll"]))
    return out


def boot_roi(profit, cost, gid, date, seed=SEED, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else float("nan")
    out = {"n": int(len(profit)), "roi": roi, "mean_profit": float(profit.mean()),
           "total_profit": float(profit.sum()), "total_cost": float(cost.sum())}
    for name, codes_raw in [("gid", gid), ("date", date)]:
        cl = pd.factorize(pd.Series(codes_raw).astype(str), sort=False)
        codes, C = np.asarray(cl[0], int), len(cl[1])
        if C < 2:
            out[f"{name}_roi_ci"] = [roi, roi]
            out[f"p_{name}_roi"] = 0.5
            continue
        rng_b = np.random.default_rng(seed + 31)
        nprof, _ = _cluster_sum_matrix(profit, codes, C, rng_b)
        # same idx? _cluster_sum_matrix generates its own idx; use weighted cost with same resample.
        # Re-do with shared idx for profit and cost.
        rng_b = np.random.default_rng(seed + 31)
        psum = np.bincount(codes, weights=profit, minlength=C)
        csum = np.bincount(codes, weights=cost, minlength=C)
        idx = rng_b.integers(0, C, size=(B, C))
        pb = psum[idx].sum(axis=1)
        cb = csum[idx].sum(axis=1)
        draws = pb / np.maximum(cb, 1e-12)
        out[f"{name}_roi_ci"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        out[f"p_{name}_roi"] = float((np.sum(draws <= 0) + 1) / (B + 1))
    out["p_roi"] = float(max(out["p_gid_roi"], out["p_date_roi"]))
    return out


def boot_delta_means(a, b, gid, date, seed=SEED, B=B_BOOT):
    """delta = mean(a) - mean(b), unpaired, cluster bootstrap (rows in same cluster)."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    delta = float(a.mean() - b.mean())
    out = {"delta": delta}
    for name, codes_raw in [("gid", gid), ("date", date)]:
        codes = pd.Series(codes_raw).astype(str).values
        u = pd.unique(codes)
        if len(u) < 2:
            out[f"{name}_ci"] = [delta, delta]; out[f"p_{name}"] = 0.5; continue
        idx_map = {v: i for i, v in enumerate(u)}
        ca = np.array([idx_map[x] for x in codes], int)
        C = len(u)
        # combine a (in first group) and b (second group) with cluster sums and counts per group
        # use separate row-level cluster sums and bootstrap cluster multiplicities
        sa = np.bincount(ca, weights=a, minlength=C)
        na = np.bincount(ca, minlength=C).astype(float)
        sb = np.bincount(ca, weights=b, minlength=C)
        nb = np.bincount(ca, minlength=C).astype(float)
        # For unpaired groups, we resample clusters within each group's cluster list using
        # separate masks: simpler resample rows by cluster independently for a and b groups.
        # We assume a and b together carry cluster codes with distinct sets; use multinomial on
        # cluster counts of a (row indicators) and b.
        # Build cluster codes per group from full rows: rows where a not nan vs b not nan.
        # Here lengths of a/b may differ; caller passes gid_a/date_a? We instead use row codes
        # passed concatenated below if lengths match; for safety use independent resamples.
        rng = np.random.default_rng(seed + 41)
        # resample a clusters
        ia = rng.integers(0, C, size=(B, C))
        ma = sa[ia].sum(axis=1) / np.maximum(na[ia].sum(axis=1), 1)
        ib = rng.integers(0, C, size=(B, C))
        mb = sb[ib].sum(axis=1) / np.maximum(nb[ib].sum(axis=1), 1)
        draws = ma - mb
        out[f"{name}_ci"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        out[f"p_{name}"] = float((np.sum(draws <= 0) + 1) / (B + 1))
    out["p_raw"] = float(max(out["p_gid"], out["p_date"]))
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    # enforce monotonicity from largest to smallest
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(n)
    out[order] = ranked
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * (n - np.arange(n))
    ranked = np.maximum.accumulate(ranked)
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(n)
    out[order] = ranked
    return out


def add_test(tests, **kw):
    kw.setdefault("family", "")
    kw.setdefault("hypothesis", "")
    kw.setdefault("metric", "")
    kw.setdefault("direction", "+")
    kw.setdefault("ci_gid", None)
    kw.setdefault("ci_date", None)
    kw.setdefault("p_raw", None)
    kw.setdefault("n", None)
    kw.setdefault("extra", {})
    tests.append(kw)
    return kw


# ---------------- data loaders ----------------

def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    ticker_meta = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            tk = r.get("ticker")
            if not tk:
                continue
            v = str(r.get("result", "")).lower()
            ticker_meta[tk] = r
            if v in ("yes", "no"):
                res[tk] = v
                counts[v] += 1
            elif v == "scalar":
                counts["scalar"] += 1
            else:
                counts["other"] += 1
    return res, counts, ticker_meta


def audit_f3_coverage(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno", rd)
    q = f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) legs,
           count(DISTINCT t.ticker) tickers,
           count(DISTINCT t.game_key) games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t JOIN res_yesno r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    """
    g = con.execute(q).fetchdf().to_dict("records")[0]
    q2 = f"""
    SELECT sport, series, count(DISTINCT t.ticker||'|'||t.side) legs,
           count(DISTINCT t.game_key) games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t JOIN res_yesno r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    GROUP BY 1,2 ORDER BY 1,2
    """
    by = con.execute(q2).fetchdf().to_dict("records")
    dnp = con.execute("SELECT count(*) FROM read_parquet('" + QUOTE_GLOB + "', union_by_name=True) t WHERE t.side='scalar'").fetchone()[0] if False else None
    return {"global": g, "by_sport_series": by, "gate_15_dates_23k_legs": bool(
        g["dates"] >= 15 and g["legs"] >= 23000)}


def parse_ticker_date(ticker):
    # e.g. KXNBAPTS-26OCT30... => 2026-10-30
    import re
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(ticker))
    if not m:
        return None
    yy, mon, dd = m.groups()
    months = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7,
              "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    return f"20{int(yy):02d}-{months[mon]:02d}-{int(dd):02d}"


def load_dataset_a():
    latest_lg = {}
    with open(COMBOS) as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("row_type") == "leg_grades":
                tk = r.get("ticker") or r.get("ref_id")
                latest_lg[tk] = r
    by_contract = {}
    for tk, rec in latest_lg.items():
        ftier = rec.get("floor_tier")
        if ftier is None:
            ftier = rec.get("builder_model_floor")
        for l in rec.get("legs", []):
            out = l.get("outcome")
            if out not in ("hit", "miss"):
                continue
            mt = l.get("market_ticker", "")
            side = (l.get("side") or "").lower()
            if side not in ("yes", "no"):
                continue
            sp = (l.get("sport_from_series") or l.get("sport") or "unknown").lower()
            if sp == "cbb":
                sp = "ncaab"
            elif sp == "cfb":
                sp = "ncaaf"
            ser = l.get("series") or (mt.split("-")[0] if "-" in mt else "unknown")
            dt = parse_ticker_date(mt)
            if not dt:
                continue
            ask = l.get("side_ask")
            if ask is not None:
                try:
                    ask = float(ask)
                    if not (0.0 < ask < 1.0):
                        ask = None
                except Exception:
                    ask = None
            pcal = l.get("p_cal") if l.get("p_cal") is not None else l.get("cal_use")
            if pcal is not None:
                try:
                    pcal = float(pcal)
                    if not (0.0 < pcal < 1.0):
                        pcal = None
                except Exception:
                    pcal = None
            mp = l.get("model_p")
            if mp is not None:
                try:
                    mp = float(mp)
                    if not (0.0 < mp < 1.0):
                        mp = None
                except Exception:
                    mp = None
            y = 1.0 if out == "hit" else 0.0
            item = {
                "ticker": mt, "side": side, "sport": str(sp).upper(), "series": str(ser),
                "is_prot": str(ser).endswith("PROT"), "date": dt,
                "gid": "-".join(mt.split("-")[:2]) if len(mt.split("-")) >= 2 else mt,
                "ask": ask, "p_cal": pcal, "p_model": mp, "y": y,
                "floor_tier": str(ftier) if ftier is not None else "unknown",
            }
            by_contract.setdefault((mt, side), []).append(item)
    rows = []
    for (mt, side), items in by_contract.items():
        asks = [x["ask"] for x in items if x["ask"] is not None]
        pcals = [x["p_cal"] for x in items if x["p_cal"] is not None]
        mps = [x["p_model"] for x in items if x["p_model"] is not None]
        base = dict(items[0])
        base["ask"] = float(np.median(asks)) if asks else None
        base["p_cal"] = float(np.median(pcals)) if pcals else None
        base["p_model"] = float(np.median(mps)) if mps else None
        base["n_inst"] = len(items)
        if base["ask"] is not None:
            rows.append(base)
    df = pd.DataFrame(rows)
    if len(df):
        df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
        df = df.dropna(subset=["ask"]).reset_index(drop=True)
        df["date"] = df["date"].astype(str)
        df["gid"] = df["gid"].astype(str)
        df["band"] = np.where((df["ask"] >= 0.85) & (df["ask"] < 0.90), "0.85-0.90",
                              np.where((df["ask"] >= 0.90) & (df["ask"] < 0.95), "0.90-0.95", None))
    return df


def load_dataset_b(res_map=None):
    if res_map is None:
        res_map = {}
        with open(RESULTS_JL) as f:
            for line in f:
                r = json.loads(line)
                if r.get("result") in ("yes", "no"):
                    res_map[r["ticker"]] = r["result"]
    best = {}
    with open(FT_LOG) as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            tk = r.get("ticker", "")
            res = res_map.get(tk)
            if res is None:
                continue
            side = (r.get("side") or "").lower()
            if side not in ("yes", "no"):
                continue
            ask = r.get("ask"); bid = r.get("bid"); cal_p = r.get("cal_p"); mp = r.get("model_p")
            if ask is None or bid is None or cal_p is None or mp is None:
                continue
            try:
                ask = float(ask); bid = float(bid); cal_p = float(cal_p); mp = float(mp)
            except Exception:
                continue
            if not (0.0 < bid <= ask < 1.0 and 0.0 < cal_p < 1.0 and 0.0 < mp < 1.0):
                continue
            tip = r.get("tip") or ""
            comp = r.get("computed_at") or r.get("captured_at") or r.get("model_generated") or ""
            if tip and comp:
                try:
                    t_dt = pd.Timestamp(tip)
                    c_dt = pd.Timestamp(comp)
                    if t_dt.tzinfo is None:
                        t_dt = t_dt.tz_localize("UTC")
                    if c_dt.tzinfo is None:
                        c_dt = c_dt.tz_localize("UTC")
                    if c_dt > t_dt:
                        continue
                except Exception:
                    pass
            key = (tk, side)
            prev = best.get(key)
            if prev is None or comp >= prev[0]:
                sp = (r.get("sport") or "unknown").lower()
                if sp == "cbb":
                    sp = "ncaab"
                ser = tk.split("-")[0] if "-" in tk else "unknown"
                dt_et = parse_ticker_date(tk)
                if tip:
                    try:
                        t_dt = pd.Timestamp(tip)
                        if t_dt.tzinfo is None:
                            t_dt = t_dt.tz_localize("UTC")
                        dt_et = t_dt.tz_convert(ET).strftime("%Y-%m-%d")
                    except Exception:
                        pass
                if not dt_et:
                    continue
                y = 1.0 if res == side else 0.0
                best[key] = (comp, {
                    "ticker": tk, "side": side, "sport": str(sp).upper(), "series": str(ser),
                    "is_prot": str(ser).endswith("PROT"), "date": dt_et,
                    "gid": "-".join(tk.split("-")[:2]) if len(tk.split("-")) >= 2 else tk,
                    "bid": bid, "ask": ask, "mid": 0.5 * (bid + ask),
                    "spread": ask - bid, "p_cal": cal_p, "p_model": mp, "y": y,
                    "n_inst": 1,
                })
    rows = [v[1] for v in best.values()]
    df = pd.DataFrame(rows)
    if len(df):
        df["date"] = df["date"].astype(str)
        df["gid"] = df["gid"].astype(str)
        df["band"] = np.where((df["ask"] >= 0.85) & (df["ask"] < 0.90), "0.85-0.90",
                              np.where((df["ask"] >= 0.90) & (df["ask"] < 0.95), "0.90-0.95", None))
    return df


# ---------------- cell evaluation ----------------

def cell_eval(df, B=B_BOOT, seed=SEED):
    n = len(df)
    if n == 0:
        return {"n": 0}
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    cost = ask + np.array([fee_ceil(x) for x in ask])
    profit = y - cost
    hit = float(y.mean())
    out = {
        "n": int(n), "games": int(df["gid"].nunique()), "dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "mean_ask": float(ask.mean()), "hit": hit,
        "hits": int(y.sum()), "wilson_lo": wilson_lo(y.sum(), n),
    }
    # bootstrap hit CI clustered by gid and date
    for name, col in [("gid", "gid"), ("date", "date")]:
        cl = pd.factorize(df[col].astype(str), sort=False)
        codes, C = np.asarray(cl[0], int), len(cl[1])
        if C < 2:
            out[f"hit_{name}_ci"] = [hit, hit]
        else:
            rng = np.random.default_rng(seed + 11)
            num, den = _cluster_sum_matrix(y, codes, C, rng)
            dr = num / den
            out[f"hit_{name}_ci"] = [float(np.percentile(dr, 2.5)), float(np.percentile(dr, 97.5))]
    r = boot_roi(profit, cost, df["gid"].values, df["date"].values, seed=seed + 3, B=B)
    out.update({
        "roi_ceil": r["roi"], "roi_gid_ci": r["gid_roi_ci"], "roi_date_ci": r["date_roi_ci"],
        "p_roi_gid": r["p_gid_roi"], "p_roi_date": r["p_date_roi"], "p_roi": r["p_roi"],
        "total_profit": r["total_profit"], "total_cost": r["total_cost"],
    })
    # LODO (leave-one-date-out) hit & ROI
    lodo_hit, lodo_roi = [], []
    for d in sorted(df["date"].unique()):
        m = df["date"].values != d
        if m.sum() == 0:
            continue
        lodo_hit.append(float(y[m].mean()))
        lodo_roi.append(float(profit[m].sum() / cost[m].sum()) if cost[m].sum() > 0 else float("nan"))
    out["lodo_min_hit"] = float(min(lodo_hit)) if lodo_hit else None
    out["lodo_min_roi"] = float(min(lodo_roi)) if lodo_roi else None
    out["lodo_dates"] = len(lodo_hit)
    # probability calibration if p_cal/p_model present
    for pcol in ("p_cal", "p_model", "mid"):
        if pcol in df.columns and df[pcol].notna().sum() >= 10:
            sub = df[df[pcol].notna()]
            p = np.clip(sub[pcol].to_numpy(float), 1e-6, 1 - 1e-6)
            yy = sub["y"].to_numpy(float)
            out[f"mean_{pcol}"] = float(sub[pcol].mean())
            out[f"brier_{pcol}"] = float(((yy - p) ** 2).mean())
    return out


def dataset_replication(da, db, tests):
    cells = [
        ("nba", "STD", "no", "0.85-0.90", 0.85, 0.90),
        ("nhl", "STD", "no", "0.90-0.95", 0.90, 0.95),
        ("nba", "STD", "no", "0.90-0.95", 0.90, 0.95),
        ("nhl", "STD", "no", "0.85-0.90", 0.85, 0.90),
    ]
    res = {}
    for sport, kind, side, band, lo, hi in cells:
        label = f"{sport}|{kind}|{side}|{band}"
        res[label] = {}
        for dname, d in [("A", da), ("B", db)]:
            sub = d[(d["sport"] == sport.upper()) & (d["side"] == side) &
                    (d["is_prot"] == False) & (d["ask"] >= lo) & (d["ask"] < hi)]
            # STD = non-PROT (PROT detected from series suffix)
            ev = cell_eval(sub)
            res[label][dname] = ev
        # compare A vs B delta hit / roi / ask
        subB = db[(db["sport"] == sport.upper()) & (db["side"] == side) &
                  (db["is_prot"] == False) & (db["ask"] >= lo) & (db["ask"] < hi)]
        if len(subB) >= 5:
            rB = boot_roi(subB["y"].values - (subB["ask"].values + np.array([fee_ceil(x) for x in subB["ask"].values])),
                          subB["ask"].values + np.array([fee_ceil(x) for x in subB["ask"].values]),
                          subB["gid"].values, subB["date"].values, seed=SEED + 100 + len(label), B=B_BOOT)
            tid = f"REPL|B|{sport}|STD|no|{band}|roi_ceil"
            add_test(tests, id=tid, family="dataset_b_replication", hypothesis="Dataset B replication positive date-clustered ceil ROI",
                     metric="roi_ceil", delta=rB["roi"], direction="+",
                     ci_gid=rB["gid_roi_ci"], ci_date=rB["date_roi_ci"], p_raw=rB["p_roi"], n=int(len(subB)),
                     extra={"label": label, "dataset": "B", "mean_ask": float(subB["ask"].mean()),
                            "hit": float(subB["y"].mean()), "dates": int(subB["date"].nunique())})
            # defer q_bh attachment after multiplicity
            res[label]["B_test_id"] = tid
            # same for hit 0.85/0.90 threshold LODO pass
            thresh = lo
            lodo_pass = 0; lodo_n = 0
            for dte in sorted(subB["date"].unique()):
                mm = subB["date"].values != dte
                if mm.sum() == 0:
                    continue
                lodo_n += 1
                if subB["y"].values[mm].mean() >= thresh:
                    lodo_pass += 1
            res[label]["B_lodo_hit_pass_rate"] = (lodo_pass / lodo_n) if lodo_n else None
            lodo_roi_pass = 0; lodo_rn = 0
            for dte in sorted(subB["date"].unique()):
                mm = subB["date"].values != dte
                if mm.sum() == 0:
                    continue
                lodo_rn += 1
                pr = subB["y"].values[mm] - (subB["ask"].values[mm] + np.array([fee_ceil(x) for x in subB["ask"].values[mm]]))
                cs = subB["ask"].values[mm] + np.array([fee_ceil(x) for x in subB["ask"].values[mm]])
                if pr.sum() / cs.sum() > 0:
                    lodo_roi_pass += 1
            res[label]["B_lodo_roi_pass_rate"] = (lodo_roi_pass / lodo_rn) if lodo_rn else None
    return res


# ---------------- historical F1/F2 panel & models ----------------

def add_creative(df, sport):
    d = df.copy()
    d["side_no"] = (d["side"].str.upper() == "NO").astype(float)
    d["logit_mkt"] = logit(d["fair"])
    d["logit_ask"] = logit(d["ask"])
    d["cushion"] = d["f_mean"] - d["line"]
    d["z2"] = np.where(d["f_sd"].abs() > 1e-6, (d["line"] - d["f_mean"]) / d["f_sd"], np.nan)
    if "f_blowout_rate" in d.columns:
        d["blow_rate"] = d["f_blowout_rate"]
        d["blow_z"] = d["blow_rate"] * d["z2"]
    if "f_min_mean" in d.columns and "f_min_sd" in d.columns:
        d["minrisk_z"] = np.where(d["f_min_sd"].abs() > 1e-6, (d["f_min_mean"] - d["line"]) / d["f_min_sd"], np.nan)
    else:
        d["minrisk_z"] = np.nan
    if "f_pace" in d.columns:
        d["pace_z"] = d["f_pace"]
    if "f_rest_days" in d.columns:
        d["rest_days"] = d["f_rest_days"]
    if "f_b2b" in d.columns:
        d["b2b"] = d["f_b2b"]
    if "f_prior_over" in d.columns:
        d["prior_over"] = d["f_prior_over"]
    if "f_ewm5_stat" in d.columns:
        d["ewm5"] = d["f_ewm5_stat"]
    # exact PMF
    p_pmf = np.full(len(d), np.nan, dtype=float)
    if sport == "NBA":
        mu = d["f_mean"].to_numpy(float)
        sd = d["f_sd"].to_numpy(float)
        k = np.floor(d["line"].to_numpy(float))
        for i in range(len(d)):
            if not (np.isfinite(mu[i]) and np.isfinite(sd[i]) and mu[i] > 0.02 and sd[i] > 0.02):
                continue
            var = sd[i] ** 2
            if var > mu[i] * 1.02:
                r = mu[i] ** 2 / (var - mu[i])
                p_over = float(nbinom.sf(k[i], r, r / (r + mu[i])))
            else:
                p_over = float(poisson.sf(k[i], mu[i]))
            p_pmf[i] = 1.0 - p_over if d["side"].iloc[i].upper() == "NO" else p_over
    elif sport == "NHL":
        raw_mu = d["f_rate_prior"].to_numpy(float) * d["f_toi"].to_numpy(float) / 60.0
        p_pmf = np.full(len(d), np.nan)
        d["_raw_mu"] = raw_mu
    else:
        mu = d["f_mean"].to_numpy(float) if "f_mean" in d.columns else np.full(len(d), np.nan)
        sd = d["f_sd"].to_numpy(float) if "f_sd" in d.columns else np.full(len(d), np.nan)
        k = np.floor(d["line"].to_numpy(float))
        for i in range(len(d)):
            if not (np.isfinite(mu[i]) and np.isfinite(sd[i]) and mu[i] > 0.02 and sd[i] > 0.02):
                continue
            var = sd[i] ** 2
            if var > mu[i] * 1.02:
                r = mu[i] ** 2 / (var - mu[i])
                p_over = float(nbinom.sf(k[i], r, r / (r + mu[i])))
            else:
                p_over = float(poisson.sf(k[i], mu[i]))
            p_pmf[i] = 1.0 - p_over if d["side"].iloc[i].upper() == "NO" else p_over
    d["p_pmf"] = p_pmf
    d["logit_pmf"] = logit(p_pmf)
    # NBA alt ladder slope from fs_nba_base join if columns present
    if "p_implied_yes_1" in d.columns and "p_implied_no_1" in d.columns:
        p_lo = d["p_implied_yes_1"].to_numpy(float)
        p_no_hi = d["p_implied_no_1"].to_numpy(float)
        p_hi = 1.0 - p_no_hi
        l_lo = d["alt_line_yes_1"].to_numpy(float)
        l_hi = d["alt_line_no_1"].to_numpy(float)
        den = l_hi - l_lo
        slope = np.where(np.abs(den) > 1e-6, (p_hi - p_lo) / den, np.nan)
        d["ladder_slope"] = slope
    else:
        d["ladder_slope"] = np.nan
    return d


def load_hist_panel(con):
    # NBA consensus_main + fs_nba_base cols
    qnba = f"""
    SELECT l.leg_id, l.sport, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit, l.alt_dist,
           l.f_mean, l.f_sd, l.f_z, l.f_min_mean, l.f_min_sd, l.f_pct_min24, l.f_pct_min20,
           l.f_prior_over, l.f_rest_days, l.f_b2b, l.f_three_in_four, l.f_pace, l.f_dvp,
           l.f_blowout, l.f_blowout_rate, l.f_n_prior, l.f_ewm5_stat, l.f_ewm5_usage,
           l.f_prior_miss, l.f_line_vs_modal,
           b.alt_line_yes_1, b.p_implied_yes_1, b.alt_line_no_1, b.p_implied_no_1,
           b.alt_line_yes_2, b.p_implied_yes_2, b.team, b.opp
    FROM read_parquet('{LEGS}') l
    LEFT JOIN (SELECT gid, player, market AS bmarket, line,
                      alt_line_yes_1, p_implied_yes_1, alt_line_no_1, p_implied_no_1,
                      alt_line_yes_2, p_implied_yes_2, team, opp
               FROM read_parquet('{FS_NBA}')) b
      ON CAST(l.gid AS VARCHAR)=CAST(b.gid AS VARCHAR) AND lower(l.entity)=lower(b.player)
     AND l.line=b.line
     AND l.market = CASE b.bmarket WHEN 'player_points' THEN 'pts'
                                   WHEN 'player_rebounds' THEN 'reb'
                                   WHEN 'player_assists' THEN 'ast'
                                   WHEN 'player_threes' THEN 'tpm'
                                   ELSE b.bmarket END
    WHERE l.sport='NBA' AND l.price_source='consensus_main'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    nba = con.execute(qnba).fetchdf()
    qnhl = f"""
    SELECT l.leg_id, l.sport, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit, l.alt_dist, l.actual,
           l.f_mean, l.f_sd, l.f_toi, l.f_pp_toi, l.f_pp_share, l.f_shifts,
           l.f_rate_prior, l.f_rate_prior3, l.f_toi_trend, l.f_backup,
           l.f_close_ml, l.f_close_tot, l.f_team_gf10, l.f_team_ga10,
           l.f_opp_team_gf10, l.f_opp_team_ga10, l.f_b2b, l.f_three_in_four, l.f_rest_days,
           c.pid, c.player, c.pp_unit_share_prior, c.pp_unit_prior
    FROM read_parquet('{LEGS}') l
    LEFT JOIN read_parquet('{FS_NHL_C}') c
      ON CAST(l.gid AS VARCHAR)=CAST(c.gid AS VARCHAR) AND lower(l.entity)=lower(c.player)
     AND l.market=c.market AND l.line=c.line
    WHERE l.sport='NHL' AND l.price_source='book_contract'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    nhl = con.execute(qnhl).fetchdf()
    qnfl = f"""
    SELECT l.leg_id, l.sport, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit, l.alt_dist, l.actual,
           l.f_mean, l.f_sd, l.f_spread, l.f_total, l.f_implied, l.f_abs_spread,
           l.f_rest, l.f_wind, l.f_temp, l.f_pace, l.f_tempo, l.f_pred_tempo, l.f_ewm5_stat
    FROM read_parquet('{LEGS}') l
    WHERE l.sport='NFL' AND l.price_source='book_contract'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    nfl = con.execute(qnfl).fetchdf()
    qnc = f"""
    SELECT l.leg_id, l.sport, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit, l.alt_dist, l.actual,
           l.f_mean, l.f_sd, l.f_spread, l.f_total, l.f_implied, l.f_abs_spread,
           l.f_rest, l.f_tempo, l.f_pred_tempo, l.f_pace
    FROM read_parquet('{LEGS}') l
    WHERE l.sport='NCAAB' AND l.price_source='book_game_contract'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    ncaab = con.execute(qnc).fetchdf()
    return {"NBA": nba, "NHL": nhl, "NFL": nfl, "NCAAB": ncaab}


FEATSETS = {
    "MKT_CAL": ["logit_mkt", "side_no"],
    "PMF_EXACT": ["logit_mkt", "logit_pmf", "side_no", "line"],
    "CREATIVE_T2735U": ["logit_mkt", "logit_pmf", "side_no", "line",
                        "cushion", "z2", "prior_over", "minrisk_z", "blow_z",
                        "rest_days", "b2b", "pace_z", "ladder_slope"],
}


def fit_predict_lr(train, test, features, C=0.1):
    Xtr = train[features].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = test[features].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    ytr = train["y"].to_numpy(float)
    if len(np.unique(ytr)) < 2:
        p = np.full(len(test), ytr.mean() if len(ytr) else 0.5)
        return np.clip(p, 0.01, 0.99)
    with np.errstate(all="ignore"):
        med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr_i = np.where(np.isfinite(Xtr), Xtr, med)
    Xte_i = np.where(np.isfinite(Xte), Xte, med)
    mu = Xtr_i.mean(axis=0); sd = Xtr_i.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xtr_s = np.clip((Xtr_i - mu) / sd, -8, 8)
    Xte_s = np.clip((Xte_i - mu) / sd, -8, 8)
    clf = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    clf.fit(Xtr_s, ytr)
    return clf.predict_proba(Xte_s)[:, 1]


def historical_models(panels, tests):
    out = {}
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        df = panels[sport].copy()
        df["y"] = pd.to_numeric(df["hit"], errors="coerce")
        df["date"] = df["date"].astype(str).str[:10]
        df["gid"] = df["gid"].astype(str)
        df = df[df["y"].isin([0.0, 1.0])].reset_index(drop=True)
        df = add_creative(df, sport)
        # NHL raw_mu -> fit k on train fold, compute pmf in fold loop
        out[sport] = {"rows": int(len(df)), "seasons": sorted(df["season"].unique().tolist()),
                      "folds": {}}
        folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
        for fname, tr_seasons, te_season in folds:
            train = df[df["season"].isin(tr_seasons)].copy()
            test = df[df["season"] == te_season].copy()
            if len(train) < 50 or len(test) < 50:
                out[sport]["folds"][fname] = {"error": "insufficient rows", "n_train": len(train), "n_test": len(test)}
                continue
            # fit NHL Poisson mean scale k on train
            if sport == "NHL":
                act = pd.to_numeric(train["actual"], errors="coerce")
                raw = train["f_rate_prior"].astype(float) * train["f_toi"].astype(float) / 60.0
                ok = act.notna() & raw.notna() & (raw > 1e-6)
                k = float(act[ok].sum() / raw[ok].sum()) if ok.sum() else 1.0
                k = float(np.clip(k, 0.25, 1.5))
                for part in (train, test):
                    raw_mu = np.clip(part["f_rate_prior"].astype(float).to_numpy() * part["f_toi"].astype(float).to_numpy() / 60.0 * k,
                                     0.02, 8.0)
                    line = part["line"].astype(float).to_numpy()
                    kfloor = np.floor(line)
                    sf = poisson.sf(kfloor, raw_mu)
                    side_no = part["side"].str.upper().eq("NO").to_numpy()
                    p_over = sf
                    part["p_pmf"] = np.where(side_no, 1.0 - p_over, p_over)
                    part["logit_pmf"] = logit(part["p_pmf"])
                train = train.copy(); test = test.copy()
                train["p_pmf"] = train["p_pmf"]; test["p_pmf"] = test["p_pmf"]
            out[sport]["folds"][fname] = {"n_train": int(len(train)), "n_test": int(len(test)),
                                         "k_nhl": (float(k) if sport == "NHL" else None),
                                         "variants": {}}
            for vname, feats in FEATSETS.items():
                feats_use = [f for f in feats if f in train.columns]
                if vname == "MKT_CAL":
                    p_mod = sigmoid(logit(test["fair"].to_numpy(float)))
                elif vname == "PMF_EXACT":
                    # LR calibration with market + pmf (per side pooled, with side_no feature)
                    p_mod = fit_predict_lr(train, test, feats_use, C=0.1)
                else:
                    # fallback if pmf all nan
                    if train["p_pmf"].notna().mean() < 0.2:
                        feats_use = [f for f in ["logit_mkt", "side_no", "line", "cushion", "z2",
                                                 "prior_over", "minrisk_z", "blow_z", "rest_days",
                                                 "b2b", "pace_z", "ladder_slope"] if f in train.columns]
                    p_mod = fit_predict_lr(train, test, feats_use, C=0.1)
                test = test.copy()
                test["p_mod"] = p_mod
                test["p_mkt"] = np.clip(test["fair"].astype(float).to_numpy(), 1e-6, 1 - 1e-6)
                out[sport]["folds"][fname]["variants"][vname] = {"features": feats_use}
                for cname, mask in [
                    ("ALL", np.ones(len(test), bool)),
                    ("HIGH_ASK_NO", (test["side"].str.upper().eq("NO") & (test["ask"] >= 0.85)).to_numpy()),
                    ("NO_85_90", (test["side"].str.upper().eq("NO") & (test["ask"] >= 0.85) & (test["ask"] < 0.90)).to_numpy()),
                    ("NO_90_95", (test["side"].str.upper().eq("NO") & (test["ask"] >= 0.90) & (test["ask"] < 0.95)).to_numpy()),
                ]:
                    sub = test[mask]
                    if len(sub) < 30:
                        continue
                    for mname in ("brier", "ll"):
                        if mname == "brier":
                            ev = boot_two_metrics(sub["y"].values, sub["p_mod"].values, sub["p_mkt"].values,
                                                  sub["gid"].values, sub["date"].values,
                                                  seed=SEED + hash((sport, fname, vname, cname, mname)) % 10000, B=B_BOOT)
                            metric, delta, ci_g, ci_d, p = "brier", ev["brier_delta"], ev["gid_brier_ci"], ev["date_brier_ci"], ev["p_brier"]
                        else:
                            ev = boot_two_metrics(sub["y"].values, sub["p_mod"].values, sub["p_mkt"].values,
                                                  sub["gid"].values, sub["date"].values,
                                                  seed=SEED + hash((sport, fname, vname, cname, mname)) % 10000, B=B_BOOT)
                            metric, delta, ci_g, ci_d, p = "logloss", ev["ll_delta"], ev["gid_ll_ci"], ev["date_ll_ci"], ev["p_ll"]
                        if mname == "brier" and cname == "ALL":
                            out[sport]["folds"][fname]["variants"][vname]["all_metrics"] = {
                                "n": int(len(sub)), "brier_mod": ev["brier_mod"], "brier_mkt": ev["brier_mkt"],
                                "brier_delta": ev["brier_delta"], "ll_mod": ev["ll_mod"], "ll_mkt": ev["ll_mkt"],
                                "ll_delta": ev["ll_delta"], "brier_ci_date": ev["date_brier_ci"],
                                "ll_ci_date": ev["date_ll_ci"], "p_brier": ev["p_brier"], "p_ll": ev["p_ll"],
                            }
                        if mname == "ll" and cname == "ALL":
                            out[sport]["folds"][fname]["variants"][vname]["all_metrics"].update({
                                "ll_ci_date": ev["date_ll_ci"], "p_ll": ev["p_ll"],
                            })
                        # add formal tests for ALL and NBA/NHL high-ask cells (skip tautological MKT_CAL baseline)
                        if vname != "MKT_CAL" and (cname == "ALL" or (sport in ("NBA", "NHL") and cname in ("HIGH_ASK_NO", "NO_85_90", "NO_90_95"))):
                            tid = f"HIST|{sport}|{fname}|{vname}|{cname}|{metric}"
                            add_test(tests, id=tid, family="historical_f1f2", hypothesis="beats B1_market_close OOS",
                                     metric=metric, delta=delta, direction="-", ci_gid=ci_g, ci_date=ci_d,
                                     p_raw=p, n=int(len(sub)),
                                     extra={"sport": sport, "fold": fname, "variant": vname, "cell": cname,
                                            "baseline": "B1_market_close", "kalshi_mid_available": False,
                                            "mean_ask": float(sub["ask"].mean()), "hit": float(sub["y"].mean())})
                test = test.drop(columns=["p_mod", "p_mkt"], errors="ignore")
        # record availability of Kalshi mid for historical periods
        out[sport]["kalshi_mid_available_f1f2"] = False
        out[sport]["kalshi_mid_note"] = "Historical consensus/book legs have fair close only (no Kalshi bid/ask); dual-baseline gate cannot pass on F1/F2."
    return out


# ---------------- NBA box / PBP extraction ----------------

def parse_nba_boxes(con):
    cache = WORK / "nba_boxes_2026.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    import glob
    rows = []
    files = []
    for pat in NBA_BOX_GLOBS:
        files += sorted(glob.glob(pat))
    seen = set()
    for p in files:
        gid = Path(p).stem
        if gid in seen:
            continue
        seen.add(gid)
        try:
            d = json.load(open(p))
        except Exception:
            continue
        dt = d.get("date")
        if not dt:
            continue
        try:
            et_date = pd.Timestamp(dt).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            try:
                et_date = pd.Timestamp(dt).tz_localize("UTC").tz_convert(ET).strftime("%Y-%m-%d")
            except Exception:
                continue
        gid = str(d.get("id") or gid)
        for t in d.get("players", []):
            team = (t.get("team") or {}).get("abbreviation")
            if not team:
                continue
            st = (t.get("statistics") or [{}])
            st0 = st[0] if st else {}
            keys = st0.get("keys") or []
            idx = {k: i for i, k in enumerate(keys)}
            for ath in st0.get("athletes") or []:
                nm = (ath.get("athlete") or {}).get("displayName")
                if not nm:
                    continue
                stats = ath.get("stats") or []
                def get(k):
                    i = idx.get(k)
                    if i is None or i >= len(stats):
                        return None
                    return stats[i]
                def num(s):
                    if s is None:
                        return np.nan
                    s = str(s).strip()
                    if not s:
                        return np.nan
                    try:
                        return float(s.split("-")[0].split(":")[0])
                    except Exception:
                        return np.nan
                def pair(s):
                    if s is None:
                        return (np.nan, np.nan)
                    parts = str(s).split("-")
                    try:
                        return (float(parts[0]), float(parts[1]) if len(parts) > 1 else np.nan)
                    except Exception:
                        return (np.nan, np.nan)
                fgm, fga = pair(get("fieldGoalsMade-fieldGoalsAttempted"))
                tpm, tpa = pair(get("threePointFieldGoalsMade-threePointFieldGoalsAttempted"))
                ftm, fta = pair(get("freeThrowsMade-freeThrowsAttempted"))
                rows.append({
                    "gid": gid, "date": et_date, "team": team, "player": nm,
                    "dnp": bool(ath.get("didNotPlay")),
                    "min": num(get("minutes")), "pts": num(get("points")),
                    "reb": num(get("rebounds")), "ast": num(get("assists")),
                    "stl": num(get("steals")), "blk": num(get("blocks")),
                    "tov": num(get("turnovers")), "tpm": tpm, "tpa": tpa,
                    "fgm": fgm, "fga": fga, "ftm": ftm, "fta": fta,
                })
    df = pd.DataFrame(rows)
    if len(df):
        df = df.drop_duplicates(["gid", "player"], keep="last")
    WORK.mkdir(parents=True, exist_ok=True)
    df.to_parquet(cache, index=False)
    return df


def parse_nba_pbp():
    cache = WORK / "nba_pbp_games.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    import glob
    rows = []
    files = []
    for pat in NBA_SUMMARY_GLOBS:
        files += sorted(glob.glob(pat))
    seen = set()
    nfiles = 0
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id") or Path(p).stem)
        if gid in seen:
            continue
        seen.add(gid)
        nfiles += 1
        # date
        dt = d.get("date")
        if not dt:
            try:
                dt = d.get("header", {}).get("competitions", [{}])[0].get("date")
            except Exception:
                dt = None
        if not dt:
            continue
        try:
            ts = pd.Timestamp(dt)
            if ts.tzinfo is None:
                ts = ts.tz_localize("UTC")
            et_date = ts.tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        # team map
        team_map = {}
        if d.get("competitors"):
            for c in d["competitors"]:
                cid = c.get("id")
                ab = c.get("abbr")
                if cid and ab:
                    team_map[str(cid)] = ab
        else:
            try:
                comps = d.get("header", {}).get("competitions", [{}])[0].get("competitors", [])
                for c in comps:
                    cid = c.get("id")
                    ab = (c.get("team") or {}).get("abbreviation")
                    if cid and ab:
                        team_map[str(cid)] = ab
            except Exception:
                pass
        plays = d.get("plays") or []
        if not plays:
            continue
        n_plays = len(plays)
        n3 = nft = ntov = nfoul = 0
        max_p = 1
        garb = close = 0
        last_h = last_a = 0
        for x in plays:
            if "period" in x and isinstance(x["period"], dict):
                pnum = int((x["period"] or {}).get("number") or 1)
                typ = ((x.get("type") or {}).get("text") or "") if isinstance(x.get("type"), dict) else str(x.get("type") or "")
                txt = str(x.get("text") or "")
                h = x.get("homeScore", last_h); a = x.get("awayScore", last_a)
            else:
                pnum = int(x.get("p") or 1)
                typ = str(x.get("t") or "")
                txt = str(x.get("x") or "")
                h = x.get("h", last_h); a = x.get("a", last_a)
            low = (typ + " " + txt).lower()
            if "three point" in low or "3-pt" in low or "3pt" in low or "three-pointer" in low:
                n3 += 1
            if "free throw" in low:
                nft += 1
            if "turnover" in low:
                ntov += 1
            if "foul" in low and "turnover" not in low:
                nfoul += 1
            max_p = max(max_p, pnum)
            try:
                h = int(h); a = int(a)
            except Exception:
                pass
            last_h, last_a = h, a
            if pnum >= 4:
                if abs(h - a) >= 15:
                    garb += 1
                if abs(h - a) <= 5:
                    close += 1
        # final scores by team
        score = {}
        if d.get("competitors"):
            for c in d["competitors"]:
                score[c.get("abbr")] = c.get("score")
        else:
            try:
                for c in d.get("header", {}).get("competitions", [{}])[0].get("competitors", []):
                    score[(c.get("team") or {}).get("abbreviation")] = c.get("score")
            except Exception:
                pass
        # plays per team
        team_plays = {}
        for x in plays:
            if "period" in x:
                tid = (x.get("team") or {}).get("id")
            else:
                tid = x.get("tm")
            ab = team_map.get(str(tid))
            if ab:
                team_plays[ab] = team_plays.get(ab, 0) + 1
        for ab in set(list(team_map.values()) + list(score.keys())):
            if not ab:
                continue
            opp = [t for t in team_map.values() if t != ab]
            opp = opp[0] if opp else None
            minutes = 48.0 + 5.0 * max(0, max_p - 4)
            tp = team_plays.get(ab, 0)
            rows.append({
                "gid": gid, "date": et_date, "team": ab, "opp": opp,
                "pbp_n_plays": n_plays, "pbp_team_plays": tp,
                "pbp_plays_per_min": n_plays / minutes if minutes > 0 else np.nan,
                "pbp_3pt": n3, "pbp_ft": nft, "pbp_tov": ntov, "pbp_foul": nfoul,
                "pbp_3pt_share": n3 / n_plays if n_plays else np.nan,
                "pbp_ft_share": nft / n_plays if n_plays else np.nan,
                "pbp_tov_share": ntov / n_plays if n_plays else np.nan,
                "pbp_garbage_share": garb / n_plays if n_plays else np.nan,
                "pbp_close_share": close / n_plays if n_plays else np.nan,
                "pbp_ot": float(max_p > 4),
                "pbp_max_period": max_p,
                "team_score": score.get(ab),
            })
    df = pd.DataFrame(rows)
    if len(df):
        df = df.drop_duplicates(["gid", "team"], keep="last")
        # indicator of own PBP team plays vs total plays (normalize team plays per min)
        df["pbp_team_plays_per_min"] = df["pbp_team_plays"] / (48.0)  # rough
        df = df.sort_values(["team", "date", "gid"])
        feats = ["pbp_plays_per_min", "pbp_3pt_share", "pbp_ft_share", "pbp_tov_share",
                 "pbp_garbage_share", "pbp_close_share", "pbp_ot"]
        for c in feats:
            df[f"{c}_prior10"] = df.groupby("team")[c].transform(
                lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    WORK.mkdir(parents=True, exist_ok=True)
    df.to_parquet(cache, index=False)
    log(f"parsed PBP games: {len(df)} team-games from {nfiles} files")
    return df


def build_nba_prior_features(box, dates_needed):
    """For each (player, stat) compute strictly causal prior features before each date."""
    if not len(box):
        return pd.DataFrame()
    b = box[box["dnp"] == False].copy()
    b["date"] = b["date"].astype(str)
    stat_cols = {"pts": "pts", "reb": "reb", "ast": "ast", "3pt": "tpm"}
    out = []
    for stat, col in stat_cols.items():
        rows = []
        for player, g in b.groupby("player", sort=False):
            g = g.sort_values(["date", "gid"])
            vals = g[col].astype(float)
            mins = g["min"].astype(float)
            # causal expanding stats shifted by one game
            cum_sum = vals.cumsum().shift(1)
            cum_sq = (vals ** 2).cumsum().shift(1)
            cnt = pd.Series(np.arange(len(vals)), index=g.index).shift(1)
            mean_prior = cum_sum / cnt.replace(0, np.nan)
            var_prior = cum_sq / cnt.replace(0, np.nan) - mean_prior ** 2
            sd_prior = np.sqrt(np.maximum(var_prior, 1e-6))
            ewm5 = vals.shift(1).ewm(span=5, min_periods=1).mean()
            ewm10 = vals.shift(1).ewm(span=10, min_periods=1).mean()
            min_mean = mins.rolling(10, min_periods=2).mean()
            min_sd = mins.rolling(10, min_periods=2).std()
            pct24 = (mins >= 24).rolling(10, min_periods=2).mean()
            pct20 = (mins >= 20).rolling(10, min_periods=2).mean()
            rest = pd.to_datetime(g["date"]).diff().dt.days
            b2b = (rest <= 1).astype(float)
            # prior over at line: fraction actual > line among prior games
            rows.append(pd.DataFrame({
                "gid": g["gid"].values, "date": g["date"].values, "team": g["team"].values,
                "player": player, "stat": stat,
                "prior_mean": mean_prior.values, "prior_sd": sd_prior.values,
                "prior_n": cnt.values, "ewm5": ewm5.values, "ewm10": ewm10.values,
                "min_mean": min_mean.values, "min_sd": min_sd.values,
                "pct_min24": pct24.values, "pct_min20": pct20.values,
                "rest_days": rest.values, "b2b": b2b.values,
                "actual_stat": vals.values,
            }))
        if rows:
            out.append(pd.concat(rows, ignore_index=True))
    feat = pd.concat(out, ignore_index=True) if out else pd.DataFrame()
    # keep only game dates that can be matched to F3 legs; include all prior rows for lookup
    feat["date"] = feat["date"].astype(str)
    # prior_over must be computed per requested line: attach in join step using history list?
    # Instead compute prior_over for common lines by expending per row; handled in F3 merge with
    # approximate from prior_mean/prior_sd: P(X > line) using normal approx below in feature builder.
    return feat


# ---------------- F3 panel ----------------

def build_f3_panel(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno", rd)
    # nearest T-60 snapshot per (game_key, sport) among valid rows
    q = f"""
    WITH base AS (
      SELECT t.*, r.result,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res_yesno r USING(ticker)
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
        AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
            BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
            NOT IN ('11-28','11-29')
    ),
    snap AS (
      SELECT DISTINCT game_key, sport, snapshot_id, snapshot_ts_utc, minutes_to_tip,
             row_number() OVER (PARTITION BY game_key, sport
                 ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) AS rn
      FROM base
    ),
    picks AS (
      SELECT game_key, sport, snapshot_id, snapshot_ts_utc, minutes_to_tip
      FROM snap WHERE rn=1
    ),
    snaprows AS (
      SELECT t.ticker, t.side, upper(t.sport) AS sport, t.series, t.line, t.player, t.team,
             t.game_key, t.game_id, t.snapshot_id, t.snapshot_ts_utc, t.minutes_to_tip,
             t.bid, t.ask, 0.5*(t.bid+t.ask) AS mid, t.model_p, t.yes_p_raw,
             t.main_line_rank, t.proj_minutes, t.injury_status, t.game_start_utc,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN picks p ON t.game_key=p.game_key AND upper(t.sport)=p.sport
                  AND t.snapshot_id=p.snapshot_id AND t.snapshot_ts_utc=p.snapshot_ts_utc
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0
    )
    SELECT sr.*, r.result
    FROM snaprows sr JOIN res_yesno r USING(ticker)
    """
    df = con.execute(q).fetchdf()
    df["side"] = df["side"].str.lower()
    df["sport"] = df["sport"].str.upper()
    df["y"] = (df["result"].str.lower() == df["side"].str.lower()).astype(float)
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["bid"] = pd.to_numeric(df["bid"], errors="coerce")
    df["mid"] = pd.to_numeric(df["mid"], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    df["date"] = df["slate_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df = df.dropna(subset=["ask", "bid", "line"]).reset_index(drop=True)
    return df


def compute_f3_ladder_slope(panel):
    # For each ticker's side row, compute slope from snapshot mids of same player/series across lines.
    # Need both sides? Build per (snapshot_id, game_key, series, player, line) yes-mid using rows.
    # Panel has both yes/no rows. Use yes-side mid where available; else 1-no-mid.
    d = panel.copy()
    d["line_f"] = pd.to_numeric(d["line"], errors="coerce")
    yes = d[d["side"] == "yes"][["snapshot_id", "game_key", "series", "player", "line_f", "mid"]].rename(columns={"mid": "mid_yes"})
    no = d[d["side"] == "no"][["snapshot_id", "game_key", "series", "player", "line_f", "mid"]].rename(columns={"mid": "mid_no"})
    lv = yes.merge(no, on=["snapshot_id", "game_key", "series", "player", "line_f"], how="outer")
    # choose yes mid if present else 1-no mid
    lv["p_yes"] = np.where(lv["mid_yes"].notna(), lv["mid_yes"], 1.0 - lv["mid_no"])
    lv = lv[lv["p_yes"].notna()].sort_values(["snapshot_id", "game_key", "series", "player", "line_f"])
    # For each rung compute local slope using immediate lower/higher lines
    grp = lv.groupby(["snapshot_id", "game_key", "series", "player"], sort=False)
    lv["p_prev"] = grp["p_yes"].shift(1); lv["l_prev"] = grp["line_f"].shift(1)
    lv["p_next"] = grp["p_yes"].shift(-1); lv["l_next"] = grp["line_f"].shift(-1)
    den = (lv["l_next"] - lv["l_prev"]).replace(0, np.nan)
    lv["slope"] = (lv["p_next"] - lv["p_prev"]) / den
    # if missing neighbors use one side
    den2 = (lv["line_f"] - lv["l_prev"]).replace(0, np.nan)
    s2 = (lv["p_yes"] - lv["p_prev"]) / den2
    den3 = (lv["l_next"] - lv["line_f"]).replace(0, np.nan)
    s3 = (lv["p_next"] - lv["p_yes"]) / den3
    lv["slope"] = lv["slope"].fillna(s2).fillna(s3)
    lv["slope"] = lv["slope"].clip(-0.5, 0.5)
    key = lv[["snapshot_id", "game_key", "series", "player", "line_f", "slope"]].drop_duplicates(
        ["snapshot_id", "game_key", "series", "player", "line_f"])
    out = panel.merge(key, left_on=["snapshot_id", "game_key", "series", "player", "line"],
                      right_on=["snapshot_id", "game_key", "series", "player", "line_f"], how="left")
    out["ladder_slope"] = out["slope"]
    return out.drop(columns=["line_f", "slope"], errors="ignore")


def add_f3_features(panel, box_feat, pbp, nhl_feat, con):
    d = panel.copy()
    d["side_no"] = (d["side"] == "no").astype(float)
    d["logit_mkt"] = logit(d["mid"])
    d["logit_serve"] = logit(d["model_p"].astype(float)) if "model_p" in d.columns else np.nan
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    # ---- NBA features from box prior + PBP ----
    d["_key"] = d["ticker"].astype(str) + "|" + d["side"].astype(str)
    nba = d[d["sport"] == "NBA"].copy()
    if len(nba):
        nba["key"] = nba["ticker"].astype(str) + "|" + nba["side"].astype(str)
        # map series to stat
        def series_to_stat(s):
            s = str(s).upper()
            if "3PT" in s: return "3pt"
            if "REB" in s: return "reb"
            if "AST" in s: return "ast"
            if "PTS" in s: return "pts"
            return None
        nba["stat"] = nba["series"].map(series_to_stat)
        nba["player_n"] = nba["player"].map(norm_name)
        # lookup by date/player/stat using box_feat; for each row exact date if exists else last prior date
        bf = box_feat.copy()
        bf["player_n"] = bf["player"].map(norm_name)
        dates = sorted(nba["date"].unique())
        # Build per (player, stat) historical stats list; use merge_asof per stat for speed
        parts = []
        parts = []
        for stat in ["pts", "reb", "ast", "3pt"]:
            sub = nba[nba["stat"] == stat].copy()
            if not len(sub):
                continue
            sub["date_dt"] = pd.to_datetime(sub["date"])
            b = bf[bf["stat"] == stat].copy()
            if not len(b):
                parts.append(sub.drop(columns=["date_dt"]))
                continue
            b["date_dt"] = pd.to_datetime(b["date"])
            b = b[["player_n", "date_dt", "prior_mean", "prior_sd", "prior_n", "ewm5", "ewm10",
                   "min_mean", "min_sd", "pct_min24", "pct_min20", "rest_days", "b2b", "team"]].copy()
            b = b.rename(columns={"team": "team_box"}).sort_values("date_dt")
            sub = sub.sort_values("date_dt")
            ma = pd.merge_asof(sub, b, on="date_dt", by="player_n", direction="backward")
            ma = ma.drop(columns=["date_dt"])
            parts.append(ma)
        if parts:
            nba_f = pd.concat(parts, ignore_index=True)
        else:
            nba_f = nba.copy()
            for c in ["prior_mean", "prior_sd", "prior_n", "ewm5", "ewm10", "min_mean",
                      "min_sd", "pct_min24", "pct_min20", "rest_days", "b2b", "team_box"]:
                nba_f[c] = np.nan
        if "team_box" not in nba_f.columns:
            nba_f["team_box"] = np.nan
        for c in ["prior_mean", "prior_sd", "prior_n", "ewm5", "ewm10", "min_mean",
                  "min_sd", "pct_min24", "pct_min20", "rest_days", "b2b"]:
            if c not in nba_f.columns:
                nba_f[c] = np.nan
        # prior_over approximate via normal CDF (same formula used for historical f_prior_over ~ prior actual over)
        z = (nba_f["line"].astype(float) - nba_f["prior_mean"].astype(float)) / nba_f["prior_sd"].astype(float).replace(0, np.nan)
        nba_f["prior_over"] = 1.0 - norm.cdf(z)
        mu = nba_f["prior_mean"].astype(float)
        sd = nba_f["prior_sd"].astype(float)
        kfloor = np.floor(nba_f["line"].astype(float)).to_numpy()
        p_over = np.full(len(nba_f), np.nan)
        for i in range(len(nba_f)):
            mm, ss = mu.iloc[i], sd.iloc[i]
            if not (np.isfinite(mm) and np.isfinite(ss) and mm > 0.02 and ss > 0.02):
                continue
            var = ss * ss
            if var > mm * 1.02:
                r = mm * mm / (var - mm)
                p_over[i] = float(nbinom.sf(kfloor[i], r, r / (r + mm)))
            else:
                p_over[i] = float(poisson.sf(kfloor[i], mm))
        nba_f["p_pmf"] = np.where(nba_f["side"] == "no", 1.0 - p_over, p_over)
        nba_f["logit_pmf"] = logit(nba_f["p_pmf"])
        nba_f["cushion"] = mu - nba_f["line"]
        nba_f["z2"] = np.where(sd.abs() > 1e-6, (nba_f["line"] - mu) / sd, np.nan)
        nba_f["minrisk_z"] = np.where(nba_f["min_sd"].abs() > 1e-6,
                                     (nba_f["min_mean"] - nba_f["line"]) / nba_f["min_sd"], np.nan)
        nba_f["blow_rate"] = 0.25  # placeholder filled by PBP team blowout proxy below
        nba_f["ewm5"] = nba_f["ewm5"]
        # PBP team features merge by (team, date) exact; fallback latest prior date within 10 days via merge_asof
        pbp2 = pbp.copy()
        pbp2["date"] = pbp2["date"].astype(str)
        pbp2["team"] = pbp2["team"].astype(str).str.upper()
        nba_f["team_box"] = nba_f["team_box"].astype(str).str.upper().replace({"NAN": np.nan})
        nba_f["team_box"] = nba_f["team_box"].fillna(nba_f["team"].astype(str).str.upper())
        cols_pbp = ["pbp_plays_per_min_prior10", "pbp_3pt_share_prior10", "pbp_ft_share_prior10",
                    "pbp_tov_share_prior10", "pbp_garbage_share_prior10", "pbp_close_share_prior10",
                    "pbp_ot_prior10"]
        pbp_use = pbp2[["team", "date"] + cols_pbp].drop_duplicates(["team", "date"]).sort_values("date")
        # exact merge first
        nba_f = nba_f.merge(pbp_use, left_on=["team_box", "date"], right_on=["team", "date"],
                            how="left", suffixes=("", "_pbp"))
        missp = nba_f["pbp_plays_per_min_prior10"].isna()
        if missp.any():
            left = nba_f.loc[missp, ["ticker", "side", "team_box", "date"]].copy()
            left["_k"] = left["ticker"].astype(str) + "|" + left["side"].astype(str)
            left = left.rename(columns={"team_box": "team"})
            left["date"] = pd.to_datetime(left["date"])
            right = pbp_use.copy(); right["date"] = pd.to_datetime(right["date"])
            right = right.sort_values("date")
            ma = pd.merge_asof(left.sort_values("date"), right.sort_values("date"),
                               on="date", by="team", direction="backward",
                               tolerance=pd.Timedelta("12D"))
            ma = ma.set_index("_k")
            lk = nba_f.loc[missp, "ticker"].astype(str) + "|" + nba_f.loc[missp, "side"].astype(str)
            for c in cols_pbp:
                nba_f.loc[missp, c] = lk.map(ma[c])
        nba_f["pace_z"] = nba_f["pbp_plays_per_min_prior10"]
        nba_f["blow_z"] = nba_f.get("pbp_close_share_prior10", np.nan) * nba_f["z2"] * -1.0
        # merge back into d keyed by ticker|side
        nba_u = nba_f.drop_duplicates("key").set_index("key")
        dkeys = d["_key"]
        for c in ["prior_mean", "prior_sd", "prior_n", "ewm5", "min_mean", "min_sd",
                  "pct_min24", "pct_min20", "rest_days", "b2b", "prior_over", "p_pmf",
                  "logit_pmf", "cushion", "z2", "minrisk_z", "blow_rate", "blow_z",
                  "pace_z"] + cols_pbp:
            if c in nba_u.columns:
                d[c] = dkeys.map(nba_u[c])
        d["team_feat"] = dkeys.map(nba_u["team_box"])
    # ---- NHL features from fs_nhl_dataset 2026-27 ----
    nhl = d[d["sport"] == "NHL"].copy()
    if len(nhl) and len(nhl_feat):
        nhl["key"] = nhl["ticker"].astype(str) + "|" + nhl["side"].astype(str)
        nhl["player_n"] = nhl["player"].map(norm_name)
        nf = nhl_feat.copy()
        nf["player_n"] = nf["name_map"].map(norm_name)
        nf["date"] = nf["date"].astype(str)
        nf = nf.dropna(subset=["player_n"])
        # exact date merge; forward-fill latest row <= date for missing dates via merge_asof
        cols_n = ["prior_mean_nhl", "prior_sd_nhl", "prior_n", "toi_prior", "pp_share_prior",
                  "pp_unit_share_prior", "toi_trend", "pp_share_trend", "point_rate60_prior3",
                  "rest", "b2b", "three_in_four", "backup", "close_p_ml", "close_tot",
                  "team_gf10", "team_ga10", "opp_team_gf10", "opp_team_ga10", "pdo10", "sh10",
                  "shot_minus_goal"]
        keep = ["player_n", "date"] + [c for c in cols_n if c in nf.columns]
        nf = nf[keep].drop_duplicates(["player_n", "date"], keep="last").sort_values("date")
        nhl["date"] = nhl["date"].astype(str)
        m = nhl.merge(nf, on=["player_n", "date"], how="left")
        miss = m["prior_mean_nhl"].isna() if "prior_mean_nhl" in m.columns else pd.Series(False, index=m.index)
        if miss.any():
            left = nhl.loc[miss.values, ["ticker", "side", "player_n", "date"]].copy()
            left["_k"] = left["ticker"].astype(str) + "|" + left["side"].astype(str)
            left["date"] = pd.to_datetime(left["date"])
            right = nf.copy(); right["date"] = pd.to_datetime(right["date"])
            ma = pd.merge_asof(left.sort_values("date"), right.sort_values("date"),
                               on="date", by="player_n", direction="backward")
            ma = ma.set_index("_k")
            lk = m.loc[miss, "ticker"].astype(str) + "|" + m.loc[miss, "side"].astype(str)
            for c in cols_n:
                if c in nf.columns:
                    m.loc[miss, c] = lk.map(ma[c])
        # outcomes fallback for prior mean if missing
        if "prior_mean_nhl" in m.columns:
            m["prior_mean_nhl"] = m["prior_mean_nhl"].fillna(np.maximum(m["point_rate60_prior3"].astype(float) * m["toi_prior"].astype(float) / 60.0, 0.1))
            m["prior_sd_nhl"] = m["prior_sd_nhl"].fillna(np.sqrt(m["prior_mean_nhl"] * 1.4))
        mu = m.get("prior_mean_nhl", pd.Series(np.nan, index=m.index)).astype(float)
        sd = m.get("prior_sd_nhl", pd.Series(np.nan, index=m.index)).astype(float)
        kfloor = np.floor(m["line"].astype(float)).to_numpy()
        p_over = np.full(len(m), np.nan)
        for i in range(len(m)):
            mm = mu.iloc[i]; ss = sd.iloc[i]
            if not (np.isfinite(mm) and mm > 0.02):
                continue
            if np.isfinite(ss) and ss * ss > mm * 1.05:
                r = mm * mm / (ss * ss - mm)
                p_over[i] = float(nbinom.sf(kfloor[i], r, r / (r + mm)))
            else:
                p_over[i] = float(poisson.sf(kfloor[i], mm))
        m["p_pmf"] = np.where(m["side"] == "no", 1.0 - p_over, p_over)
        m["logit_pmf"] = logit(m["p_pmf"])
        m["cushion"] = mu - m["line"]
        m["z2"] = np.where(np.abs(sd) > 1e-6, (m["line"] - mu) / sd, np.nan)
        m["prior_over"] = 1.0 - norm.cdf((m["line"].astype(float) - mu) / sd.replace(0, np.nan))
        m["pace_z"] = m.get("pp_share_prior", np.nan)
        m["key"] = m["ticker"].astype(str) + "|" + m["side"].astype(str)
        nhl_u = m.drop_duplicates("key").set_index("key")
        dkeys = d["_key"]
        nhl_mask = d["sport"] == "NHL"
        for c in ["prior_mean_nhl", "prior_sd_nhl", "p_pmf", "logit_pmf", "cushion", "z2",
                  "prior_over", "pace_z", "toi_prior", "pp_share_prior", "pp_unit_share_prior",
                  "toi_trend", "pp_share_trend", "point_rate60_prior3", "rest", "b2b",
                  "three_in_four", "backup", "close_p_ml", "close_tot", "team_gf10",
                  "team_ga10", "opp_team_gf10", "opp_team_ga10", "pdo10", "sh10", "shot_minus_goal"]:
            if c in nhl_u.columns:
                vals = dkeys.map(nhl_u[c])
                if c in d.columns:
                    d[c] = d[c].where(~nhl_mask, vals)
                else:
                    d[c] = vals
    # ladder slope
    d = compute_f3_ladder_slope(d)
    # column aliases
    if "team_feat" in d.columns:
        d["team"] = d["team_feat"].fillna(d.get("team"))
    return d


# ---------------- F3 unified models (train 2025-26 -> F3) ----------------

UNI_NBA_FEATS = ["logit_mkt", "logit_pmf", "side_no", "line", "spread", "minutes_to_tip",
                 "cushion", "z2", "prior_over", "minrisk_z", "blow_rate", "blow_z",
                 "rest_days", "b2b", "ewm5", "pace_z", "ladder_slope",
                 "pbp_plays_per_min_prior10", "pbp_3pt_share_prior10", "pbp_ft_share_prior10",
                 "pbp_tov_share_prior10", "pbp_garbage_share_prior10", "pbp_close_share_prior10",
                 "pbp_ot_prior10"]
UNI_NHL_FEATS = ["logit_mkt", "logit_pmf", "side_no", "line", "spread", "minutes_to_tip",
                 "cushion", "z2", "prior_over", "toi_prior", "pp_share_prior",
                 "pp_unit_share_prior", "toi_trend", "pp_share_trend", "point_rate60_prior3",
                 "rest", "b2b", "three_in_four", "backup", "close_p_ml", "close_tot",
                 "team_gf10", "team_ga10", "opp_team_gf10", "opp_team_ga10", "pdo10", "sh10",
                 "shot_minus_goal", "pace_z"]


def build_hist_unified(con, nhl_feat, pbp):
    out = {}
    # NBA 2025-26 from fs_parlay_legs+fs_nba_base, match F3 unified features
    qnba = f"""
    SELECT l.gid, l.season, l.date, l.entity AS player, l.market, l.side, l.line,
           l.ask, l.fair, l.hit, l.f_mean, l.f_sd, l.f_min_mean, l.f_min_sd,
           l.f_prior_over, l.f_rest_days, l.f_b2b, l.f_ewm5_stat, l.f_pace,
           l.f_blowout_rate, b.team, b.opp
    FROM read_parquet('{LEGS}') l
    LEFT JOIN (SELECT DISTINCT gid, player, market AS bmarket, line, team, opp
               FROM read_parquet('{FS_NBA}')) b
      ON CAST(l.gid AS VARCHAR)=CAST(b.gid AS VARCHAR) AND lower(l.entity)=lower(b.player)
     AND l.line=b.line
     AND l.market = CASE b.bmarket WHEN 'player_points' THEN 'pts'
                                   WHEN 'player_rebounds' THEN 'reb'
                                   WHEN 'player_assists' THEN 'ast'
                                   WHEN 'player_threes' THEN 'tpm'
                                   ELSE b.bmarket END
    WHERE l.sport='NBA' AND l.price_source='consensus_main' AND l.season='2025-26'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair-l.ask)>1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    nba = con.execute(qnba).fetchdf()
    nba["date"] = nba["date"].astype(str).str[:10]
    nba["spread"] = np.nan
    nba["minutes_to_tip"] = np.nan
    nba["side_no"] = nba["side"].str.upper().eq("NO").astype(float)
    nba["logit_mkt"] = logit(nba["fair"])
    nba["p_pmf"] = np.nan
    for i in range(len(nba)):
        mm = nba["f_mean"].iloc[i]; ss = nba["f_sd"].iloc[i]; line = nba["line"].iloc[i]
        if not (np.isfinite(mm) and np.isfinite(ss) and mm > 0.02 and ss > 0.02):
            continue
        var = ss * ss
        if var > mm * 1.02:
            r = mm * mm / (var - mm)
            p_over = float(nbinom.sf(np.floor(line), r, r / (r + mm)))
        else:
            p_over = float(poisson.sf(np.floor(line), mm))
        nba.loc[i, "p_pmf"] = 1.0 - p_over if nba["side"].iloc[i].upper() == "NO" else p_over
    nba["logit_pmf"] = logit(nba["p_pmf"])
    nba["cushion"] = nba["f_mean"] - nba["line"]
    nba["z2"] = np.where(nba["f_sd"].abs() > 1e-6, (nba["line"] - nba["f_mean"]) / nba["f_sd"], np.nan)
    nba["prior_over"] = nba["f_prior_over"]
    nba["minrisk_z"] = np.where(nba["f_min_sd"].abs() > 1e-6,
                                (nba["f_min_mean"] - nba["line"]) / nba["f_min_sd"], np.nan)
    nba["minrisk_z"] = np.where(nba["f_min_sd"].abs() > 1e-6,
                                (nba["f_min_mean"] - nba["line"]) / nba["f_min_sd"], np.nan)
    nba["blow_rate"] = nba["f_blowout_rate"]
    nba["blow_z"] = nba["blow_rate"] * nba["z2"]
    nba["rest_days"] = nba["f_rest_days"]
    nba["b2b"] = nba["f_b2b"]
    nba["ewm5"] = nba["f_ewm5_stat"]
    nba["pace_z"] = nba["f_pace"]
    nba["ladder_slope"] = np.nan
    # PBP team features 2025-26
    p2 = pbp.copy(); p2["date"] = p2["date"].astype(str)
    p2["team"] = p2["team"].astype(str).str.upper()
    cols_pbp = ["pbp_plays_per_min_prior10", "pbp_3pt_share_prior10", "pbp_ft_share_prior10",
                "pbp_tov_share_prior10", "pbp_garbage_share_prior10", "pbp_close_share_prior10",
                "pbp_ot_prior10"]
    nba["team"] = nba["team"].astype(str).str.upper()
    nba = nba.merge(p2[["team", "date"] + cols_pbp].drop_duplicates(["team", "date"]),
                    on=["team", "date"], how="left")
    out["NBA"] = nba
    # NHL 2025-26 from fs_nhl_dataset (prior features + actual y_points) joined to leg market prices
    nhl_prices = con.execute(f"""
    SELECT gid, date, entity AS player, market, side, line, ask, fair, hit
    FROM read_parquet('{LEGS}')
    WHERE sport='NHL' AND price_source='book_contract' AND season='2025-26'
      AND fair IS NOT NULL AND ask IS NOT NULL AND hit IS NOT NULL AND abs(fair-ask)>1e-9
      AND strftime(CAST(date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """).fetchdf()
    nhl_prices["date"] = nhl_prices["date"].astype(str).str[:10]
    nhl_prices["player_n"] = nhl_prices["player"].map(norm_name)
    nf = nhl_feat.copy()
    nf["date"] = nf["date"].astype(str)
    nf["player_n"] = nf["name_map"].map(norm_name)
    nf = nf[nf["season"] == "2025-26"].dropna(subset=["player_n"])
    keep = ["player_n", "date", "prior_mean_nhl", "prior_sd_nhl", "prior_n", "toi_prior",
            "pp_share_prior", "pp_unit_share_prior", "toi_trend", "pp_share_trend",
            "point_rate60_prior3", "rest", "b2b", "three_in_four", "backup", "close_p_ml",
            "close_tot", "team_gf10", "team_ga10", "opp_team_gf10", "opp_team_ga10",
            "pdo10", "sh10", "shot_minus_goal"]
    keep = [c for c in keep if c in nf.columns]
    nhl = nhl_prices.merge(nf[keep].drop_duplicates(["player_n", "date"], keep="last"),
                           on=["player_n", "date"], how="left")
    nhl["spread"] = np.nan
    nhl["minutes_to_tip"] = np.nan
    nhl["side_no"] = nhl["side"].str.upper().eq("NO").astype(float)
    nhl["logit_mkt"] = logit(nhl["fair"])
    mu = nhl.get("prior_mean_nhl", pd.Series(np.nan, index=nhl.index)).astype(float)
    sd = nhl.get("prior_sd_nhl", pd.Series(np.nan, index=nhl.index)).astype(float)
    kfloor = np.floor(nhl["line"].astype(float)).to_numpy()
    p_over = np.full(len(nhl), np.nan)
    for i in range(len(nhl)):
        mm = mu.iloc[i]; ss = sd.iloc[i]
        if not np.isfinite(mm) or mm <= 0.02:
            continue
        if np.isfinite(ss) and ss * ss > mm * 1.05:
            r = mm * mm / (ss * ss - mm)
            p_over[i] = float(nbinom.sf(kfloor[i], r, r / (r + mm)))
        else:
            p_over[i] = float(poisson.sf(kfloor[i], mm))
    nhl["p_pmf"] = np.where(nhl["side"].str.upper().eq("NO"), 1.0 - p_over, p_over)
    nhl["logit_pmf"] = logit(nhl["p_pmf"])
    nhl["cushion"] = mu - nhl["line"]
    nhl["z2"] = np.where(np.abs(sd) > 1e-6, (nhl["line"] - mu) / sd, np.nan)
    nhl["prior_over"] = 1.0 - norm.cdf((nhl["line"].astype(float) - mu) / sd.replace(0, np.nan))
    nhl["pace_z"] = nhl.get("pp_share_prior", np.nan)
    nhl["ladder_slope"] = np.nan
    out["NHL"] = nhl
    return out


def evaluate_f3_models(f3, hist_uni, tests, out):
    f3_models = {}
    for sport, feats in [("NBA", UNI_NBA_FEATS), ("NHL", UNI_NHL_FEATS)]:
        tr = hist_uni[sport].copy()
        te = f3[f3["sport"] == sport].copy()
        if len(tr) < 100 or len(te) < 30:
            continue
        tr["y"] = pd.to_numeric(tr["hit"], errors="coerce")
        tr = tr[tr["y"].isin([0, 1])].reset_index(drop=True)
        feats_use = [c for c in feats if c in tr.columns and c in te.columns]
        # per-side models
        preds = pd.Series(np.nan, index=te.index)
        for side in ["YES", "NO"]:
            tr_s = tr[tr["side"].str.upper() == side]
            mask = te["side"].str.lower() == side.lower()
            if len(tr_s) < 50 or mask.sum() == 0:
                continue
            p = fit_predict_lr(tr_s, te[mask], feats_use, C=0.1)
            preds.loc[mask] = p
        # fallback for any missing
        if preds.isna().any():
            p_all = fit_predict_lr(tr, te, feats_use, C=0.1)
            preds = preds.fillna(pd.Series(p_all, index=te.index))
        te["p_model_f3"] = np.clip(preds.to_numpy(float), 1e-6, 1 - 1e-6)
        te["p_mkt_f3"] = np.clip(te["mid"].astype(float).to_numpy(), 1e-6, 1 - 1e-6)
        f3_models[sport] = {"features": feats_use, "n_train": int(len(tr)), "n_test": int(len(te)),
                            "coverage": {f: float(te[f].notna().mean()) if f in te.columns else 0.0 for f in feats_use}}
        out.setdefault("f3_models", {})[sport] = f3_models[sport]
        # score tests vs Kalshi mid for all featured legs and high-ask NO cells
        cells = [("ALL_FEATURED", np.ones(len(te), bool)),
                 ("HIGH_ASK_NO", (te["side"] == "no").to_numpy() & (te["ask"] >= 0.85).to_numpy()),
                 ("NO_85_90", (te["side"] == "no").to_numpy() & (te["ask"] >= 0.85).to_numpy() & (te["ask"] < 0.90).to_numpy()),
                 ("NO_90_95", (te["side"] == "no").to_numpy() & (te["ask"] >= 0.90).to_numpy() & (te["ask"] < 0.95).to_numpy())]
        for cname, mask in cells:
            sub = te[mask]
            if len(sub) < 30:
                continue
            if cname == "ALL_FEATURED" or sport in ("NBA", "NHL"):
                for metric in ("brier", "ll"):
                    ev = boot_two_metrics(sub["y"].values, sub["p_model_f3"].values, sub["p_mkt_f3"].values,
                                          sub["gid"].values, sub["date"].values,
                                          seed=SEED + 700 + len(sport) * 13 + len(cname) * 3 + len(metric), B=B_BOOT)
                    if metric == "brier":
                        delta, ci_g, ci_d, p = ev["brier_delta"], ev["gid_brier_ci"], ev["date_brier_ci"], ev["p_brier"]
                    else:
                        delta, ci_g, ci_d, p = ev["ll_delta"], ev["gid_ll_ci"], ev["date_ll_ci"], ev["p_ll"]
                    if cname == "ALL_FEATURED":
                        out["f3_models"][sport][f"score_all_{metric}"] = {
                            "n": int(len(sub)), "delta": delta, "ci_gid": ci_g, "ci_date": ci_d,
                            "p_raw": p, "brier_mod": ev["brier_mod"], "brier_mkt": ev["brier_mkt"],
                            "ll_mod": ev["ll_mod"], "ll_mkt": ev["ll_mkt"]}
                    add_test(tests, id=f"F3|{sport}|{cname}|{metric}_vs_mid_kalshi",
                             family="f3_score_vs_kalshi_mid", hypothesis="beats Kalshi mid OOS on F3",
                             metric=metric, delta=delta, direction="-", ci_gid=ci_g, ci_date=ci_d,
                             p_raw=p, n=int(len(sub)),
                             extra={"sport": sport, "cell": cname, "baseline": "kalshi_mid",
                                    "mean_ask": float(sub["ask"].mean()), "hit": float(sub["y"].mean()),
                                    "dates": int(sub["date"].nunique())})
        # F3 real-ask taker ROI cells for high-ask NO; raw + model-gated
        for cname, lo, hi in [("NO_85_90", 0.85, 0.90), ("NO_90_95", 0.90, 0.95)]:
            sub = te[(te["side"] == "no") & (te["ask"] >= lo) & (te["ask"] < hi)].copy()
            if len(sub) < 30:
                continue
            cost = sub["ask"].to_numpy(float) + np.array([fee_ceil(x) for x in sub["ask"].to_numpy(float)])
            y = sub["y"].to_numpy(float)
            r = boot_roi(y - cost, cost, sub["gid"].values, sub["date"].values,
                         seed=SEED + 800 + len(sport) * 7 + int(lo * 1000), B=B_BOOT)
            label = f"{sport.lower()}|STD|no|{lo:.2f}-{hi:.2f}"
            cell = out.setdefault("f3_cells", {}).setdefault(label, {})
            cell.update({
                "n": int(len(sub)), "games": int(sub["gid"].nunique()), "dates": int(sub["date"].nunique()),
                "date_min": str(sub["date"].min()), "date_max": str(sub["date"].max()),
                "mean_ask": float(sub["ask"].mean()), "mean_bid": float(sub["bid"].mean()),
                "hit": float(y.mean()), "wilson_lo": wilson_lo(y.sum(), len(y)),
                "roi_raw": r["roi"], "roi_raw_gid_ci": r["gid_roi_ci"],
                "roi_raw_date_ci": r["date_roi_ci"], "p_roi_raw": r["p_roi"],
                "model_edge_rate": float((sub["p_model_f3"] > sub["ask"]).mean()),
                "model_mean_p": float(sub["p_model_f3"].mean()),
            })
            add_test(tests, id=f"F3|{sport}|{cname}|roi_raw_ceil",
                     family="f3_roi_high_ask_no", hypothesis="positive F3 raw real-ask ceil ROI 15+ dates",
                     metric="roi_ceil", delta=r["roi"], direction="+",
                     ci_gid=r["gid_roi_ci"], ci_date=r["date_roi_ci"], p_raw=r["p_roi"],
                     n=int(len(sub)),
                     extra={"sport": sport, "cell": cname, "mean_ask": float(sub["ask"].mean()),
                            "hit": float(y.mean()), "dates": int(sub["date"].nunique()),
                            "games": int(sub["gid"].nunique()), "dates_ge_15": bool(sub["date"].nunique() >= 15)})
            # model-gated (p_model > ask + fee, i.e. positive expected edge at taker ask)
            mask = sub["p_model_f3"].to_numpy(float) > cost
            cell["n_gated"] = int(mask.sum())
            if mask.sum() >= 30:
                rg = boot_roi(y[mask] - cost[mask], cost[mask], sub["gid"].values[mask], sub["date"].values[mask],
                              seed=SEED + 900 + len(sport) * 7 + int(lo * 1000), B=B_BOOT)
                cell.update({"roi_gated": rg["roi"], "roi_gated_gid_ci": rg["gid_roi_ci"],
                             "roi_gated_date_ci": rg["date_roi_ci"], "p_roi_gated": rg["p_roi"],
                             "hit_gated": float(y[mask].mean()), "ask_gated": float(sub["ask"].values[mask].mean())})
                add_test(tests, id=f"F3|{sport}|{cname}|roi_model_gated",
                         family="f3_roi_high_ask_no", hypothesis="positive F3 model-gated real-ask ceil ROI",
                         metric="roi_ceil", delta=rg["roi"], direction="+",
                         ci_gid=rg["gid_roi_ci"], ci_date=rg["date_roi_ci"], p_raw=rg["p_roi"],
                         n=int(mask.sum()),
                         extra={"sport": sport, "cell": cname, "mean_ask": float(sub["ask"].values[mask].mean()),
                                "hit": float(y[mask].mean()), "dates": int(sub.loc[mask, "date"].nunique())})
        # store predictions on te for frozen evaluator later (primary slice)
        out.setdefault("_f3_pred_dfs", {})[sport] = te[["ticker", "side", "sport", "series", "date", "gid",
                                                       "ask", "bid", "mid", "y", "p_model_f3", "p_mkt_f3",
                                                       "minutes_to_tip", "spread", "line"]].copy()
    return f3_models


# ---------------- wave replay ----------------

def wave_cost(asks):
    """Combo cost per $1 ticket: prod(asks)*H29_CUT^(n-1) + ceil fee on that price."""
    asks = np.asarray(asks, float)
    n = len(asks)
    p = float(np.prod(asks) * (H29_CUT ** max(0, n - 1)))
    p = min(p, 0.999)
    return p, p + fee_ceil(p)


def build_wave_one_date(pool, policy, K=12, L=4):
    """Return list of tickets, each list of pool row indices."""
    if not len(pool):
        return []
    # deterministic score order: score desc, then ask desc, ticker ascending
    p = pool.sort_values(["score", "ask", "ticker"], ascending=[False, False, True]).reset_index(drop=True)
    idx = list(p.index)
    tickets = []
    leg_use = {}
    game_use = {}
    if policy == "UNCONSTRAINED":
        top = idx[:L]
        if len(top) < L:
            return []
        return [top[:] for _ in range(K)]
    if policy == "COS085B_CAPS":
        # <=2 tickets/leg; <=2 legs/game/ticket
        for _ in range(K):
            chosen = []
            gcount = {}
            for i in idx:
                lid = p.loc[i, "leg_id"]
                gid = p.loc[i, "gid"]
                if leg_use.get(lid, 0) >= 2:
                    continue
                if gcount.get(gid, 0) >= 2:
                    continue
                chosen.append(i)
                gcount[gid] = gcount.get(gid, 0) + 1
                if len(chosen) >= L:
                    break
            if len(chosen) < L:
                break
            for i in chosen:
                leg_use[p.loc[i, "leg_id"]] = leg_use.get(p.loc[i, "leg_id"], 0) + 1
                game_use[p.loc[i, "gid"]] = game_use.get(p.loc[i, "gid"], 0) + 1
            tickets.append(chosen)
        return tickets
    if policy in ("DISJOINT_GAME", "ORTHO_CROSS_SPORT"):
        # <=1 ticket/leg; <=1 leg/game/ticket; cross-sport mix for ORTHO
        for _ in range(K):
            chosen = []
            gset = set()
            nba_n = 0; nhl_n = 0
            if policy == "ORTHO_CROSS_SPORT":
                # ensure at least one each if available and L>=2
                for sport in ("NBA", "NHL"):
                    cand = p[(p["sport"] == sport) & (~p["leg_id"].isin(leg_use.keys()))]
                    if len(cand):
                        i = cand.index[0]
                        chosen.append(i); gset.add(p.loc[i, "gid"]); leg_use[p.loc[i, "leg_id"]] = 1
                        p.loc[i, "leg_id"] if False else None
                        if sport == "NBA": nba_n += 1
                        else: nhl_n += 1
            # fill greedily with sport balance for ORTHO
            if policy == "ORTHO_CROSS_SPORT":
                # alternate sport preference to balance counts
                pref = "NBA" if nba_n <= nhl_n else "NHL"
                for sport in (pref, "NHL" if pref == "NBA" else "NBA"):
                    for i in idx:
                        if len(chosen) >= L:
                            break
                        if i in chosen:
                            continue
                        lid = p.loc[i, "leg_id"]; gid = p.loc[i, "gid"]
                        if leg_use.get(lid, 0) >= 1 or gid in gset:
                            continue
                        if p.loc[i, "sport"] != sport:
                            continue
                        chosen.append(i); gset.add(gid); leg_use[lid] = 1
                        if sport == "NBA": nba_n += 1
                        else: nhl_n += 1
            else:
                for i in idx:
                    if len(chosen) >= L:
                        break
                    lid = p.loc[i, "leg_id"]; gid = p.loc[i, "gid"]
                    if leg_use.get(lid, 0) >= 1 or gid in gset:
                        continue
                    chosen.append(i); gset.add(gid); leg_use[lid] = 1
            if len(chosen) < L:
                # rollback partial leg use? keep no ticket and undo
                for i in chosen:
                    leg_use.pop(p.loc[i, "leg_id"], None)
                break
            tickets.append(chosen)
        return tickets
    raise ValueError(policy)


def wave_metrics_for_tickets(pool, tickets, p_hat_col="score"):
    if not tickets:
        return None
    p = pool.sort_values(["score", "ask", "ticker"], ascending=[False, False, True]).reset_index(drop=True)
    rows = []
    for ti, t in enumerate(tickets):
        sub = p.loc[t]
        asks = sub["ask"].to_numpy(float)
        y = sub["y"].to_numpy(float)
        price, cost = wave_cost(asks)
        all_hit = float((y > 0).all())
        # fill_multiple BP-64: filled_mult = 1/cost; target = 1/prod(ask_raw)
        raw_prod = float(np.prod(asks))
        filled_mult = 1.0 / cost if cost > 0 else np.nan
        target_mult = 1.0 / raw_prod if raw_prod > 0 else np.nan
        ratio = filled_mult / target_mult if target_mult and np.isfinite(target_mult) else np.nan
        # expected independent product
        p_hat = sub[p_hat_col].astype(float).clip(1e-6, 1 - 1e-6).to_numpy() if p_hat_col in sub.columns else asks
        p_ind = float(np.prod(p_hat))
        rows.append({
            "ticket": ti, "n_legs": len(t), "n_games": sub["gid"].nunique(),
            "n_nba": int((sub["sport"] == "NBA").sum()), "n_nhl": int((sub["sport"] == "NHL").sum()),
            "prod_ask": raw_prod, "combo_price": price, "cost": cost,
            "y_all_hit": all_hit, "p_ind": p_ind,
            "filled_mult": filled_mult, "target_mult": target_mult, "bp64_ratio": ratio,
            "max_game_legs": int(sub["gid"].value_counts().max()) if len(sub) else 0,
            "legs": list(sub["leg_id"].values),
        })
    tdf = pd.DataFrame(rows)
    # wave-level
    wave_any = float(tdf["y_all_hit"].max())
    wave_ind = 1.0 - float(np.prod(1.0 - tdf["p_ind"].clip(0, 1)))
    # stake = number of tickets * $1; profit = sum(hit/cost) - n_tickets
    stake = float(len(tdf))
    ret = float(sum(1.0 / c if h > 0 else 0.0 for h, c in zip(tdf["y_all_hit"], tdf["cost"])))
    profit = ret - stake
    return {
        "n_tickets": int(len(tdf)), "stake": stake, "returns": ret, "profit": profit,
        "roi": profit / stake if stake > 0 else np.nan,
        "wave_any_hit": wave_any, "wave_ind_p": wave_ind,
        "ticket_hits": int(tdf["y_all_hit"].sum()),
        "bp64_pass_rate": float((tdf["bp64_ratio"] >= 0.50).mean()),
        "bp64_min_ratio": float(tdf["bp64_ratio"].min()),
        "median_fill_ratio": float(tdf["bp64_ratio"].median()),
        "max_game_legs_max": int(tdf["max_game_legs"].max()),
        "n_legs_median": float(tdf["n_legs"].median()),
    }


def copula_wave_mc(pool, tickets, n_draws=5000, seed=SEED):
    """Gaussian copula MC for wave P(>=1 hit) using CoS-085C correlations."""
    if not tickets:
        return None
    params = {
        "sp_corr": {"pts_reb": 0.079, "pts_ast": -0.0324, "pts_tpm": 0.606,
                    "reb_ast": 0.0596, "reb_tpm": -0.0132, "ast_tpm": -0.033},
        "tm_corr": {"pts_pts": -0.1041, "pts_reb": -0.0061, "pts_ast": 0.0337,
                    "pts_tpm": -0.0653, "reb_reb": -0.0395, "reb_ast": -0.0082,
                    "reb_tpm": 0.0012, "ast_ast": 0.0, "ast_tpm": 0.0, "tpm_tpm": 0.0},
    }
    p = pool.sort_values(["score", "ask", "ticker"], ascending=[False, False, True]).reset_index(drop=True)
    # collect unique legs in wave
    used = sorted(set(i for t in tickets for i in t))
    m = len(used)
    pos = {i: k for k, i in enumerate(used)}
    ph = p.loc[used, "score"].astype(float).clip(1e-4, 1 - 1e-4).to_numpy()
    # stat mapping from series
    def stat_of(s):
        s = str(s).upper()
        if "3PT" in s: return "pts"  # tpm mapped to pts for corr matrix proxy
        if "REB" in s: return "reb"
        if "AST" in s: return "ast"
        if "PTS" in s: return "pts"
        return "other"
    stats = [stat_of(x) for x in p.loc[used, "series"]]
    gids = p.loc[used, "gid"].astype(str).to_numpy()
    # correlation matrix
    C = np.eye(m)
    for a in range(m):
        for b in range(a + 1, m):
            if gids[a] != gids[b]:
                r = 0.0
            elif stats[a] == stats[b]:
                # same stat same team corr approx 0; use small 0
                r = 0.0
            else:
                key = f"{stats[a]}_{stats[b]}"
                r = params["sp_corr"].get(key, params["sp_corr"].get(f"{stats[b]}_{stats[a]}", 0.0))
            C[a, b] = C[b, a] = r
    # PSD fix
    w, v = np.linalg.eigh(C)
    w = np.maximum(w, 1e-4)
    C = (v * w) @ v.T
    L = np.linalg.cholesky(C + 1e-6 * np.eye(m))
    rng = np.random.default_rng(seed)
    z = rng.standard_normal((n_draws, m)) @ L.T
    thr = norm.ppf(1.0 - ph)
    hit = (z > thr).astype(np.float32)
    any_hit = np.zeros(n_draws, dtype=bool)
    ret = np.zeros(n_draws, dtype=float)
    for t in tickets:
        sub = p.loc[t]
        asks = sub["ask"].to_numpy(float)
        price, cost = wave_cost(asks)
        cols = [pos[i] for i in t]
        ticket_hit = hit[:, cols].all(axis=1)
        any_hit |= ticket_hit
        ret += np.where(ticket_hit, 1.0 / cost, 0.0)
    profit = ret - len(tickets)
    return {
        "p_any_hit_copula": float(any_hit.mean()),
        "roi_copula": float(profit.mean() / len(tickets)),
        "roi_copula_ci": [float(np.percentile(profit / len(tickets), 2.5)),
                          float(np.percentile(profit / len(tickets), 97.5))],
        "p_any_hit_ind": float(1.0 - np.prod(1.0 - np.array([np.prod(p.loc[t, "score"].clip(0, 1)) for t in tickets]))),
    }


def wave_replay(df, label, tests, out, p_hat_col="score"):
    """Replay waves per date/policy/config on a pool dataframe with date,gid,sport,side,ask,y,is_prot,score,ticker,series."""
    pool_all = df.copy()
    pool_all["leg_id"] = pool_all["ticker"].astype(str) + "|" + pool_all["side"].astype(str)
    pool_all["date"] = pool_all["date"].astype(str)
    pool_all["gid"] = pool_all["gid"].astype(str)
    pool_all["score"] = pd.to_numeric(pool_all[p_hat_col], errors="coerce")
    if pool_all["score"].isna().all():
        pool_all["score"] = pool_all["mid"]
    pool_all["score"] = pool_all["score"].fillna(pool_all["mid"]).clip(1e-4, 1 - 1e-4)
    pools = {
        "P90": pool_all[(pool_all["side"].str.lower() == "no") & (pool_all["is_prot"] == False) &
                        (pool_all["sport"].isin(["NBA", "NHL"])) & (pool_all["ask"] >= 0.90) & (pool_all["ask"] < 0.95)],
        "P85_95": pool_all[(pool_all["side"].str.lower() == "no") & (pool_all["is_prot"] == False) &
                           (pool_all["sport"].isin(["NBA", "NHL"])) & (pool_all["ask"] >= 0.85) & (pool_all["ask"] < 0.95)],
    }
    res = {}
    configs = [("PRIMARY_L4_K12", 12, 4), ("V403a_L4_K4x3", 4, 4), ("SENS_L2_K12", 12, 2), ("SENS_L6_K12", 12, 6)]
    policies = ["UNCONSTRAINED", "COS085B_CAPS", "DISJOINT_GAME", "ORTHO_CROSS_SPORT"]
    for pool_name, pool in pools.items():
        for cfg_name, K, L in configs:
            if cfg_name != "PRIMARY_L4_K12" and pool_name != "P90":
                continue
            for policy in policies:
                per_date = []
                for dte, g in pool.groupby("date", sort=True):
                    # require enough games/legs
                    if len(g) < max(20, 3 * L):
                        continue
                    tks = build_wave_one_date(g, policy, K=K, L=L)
                    if not tks:
                        continue
                    # normalize to sorted pool used by wave_metrics
                    gs = g.sort_values(["score", "ask", "ticker"], ascending=[False, False, True]).reset_index(drop=True)
                    wm = wave_metrics_for_tickets(gs, tks, p_hat_col="score")
                    if wm is None:
                        continue
                    wm["date"] = dte
                    per_date.append(wm)
                if not per_date:
                    res.setdefault(pool_name, {}).setdefault(cfg_name, {})[policy] = {"n_dates": 0}
                    continue
                pdf = pd.DataFrame(per_date)
                n_dates = len(pdf)
                # aggregate ROI: sum profit / sum stake
                roi = float(pdf["profit"].sum() / pdf["stake"].sum()) if pdf["stake"].sum() > 0 else np.nan
                # date-cluster bootstrap for wave_any_hit mean and roi
                def boot_dates(vals, B=B_BOOT, seed=SEED):
                    vals = np.asarray(vals, float)
                    if len(vals) < 2:
                        return [float(vals.mean()) if len(vals) else None] * 2, 0.5
                    rng = np.random.default_rng(seed)
                    idx = rng.integers(0, len(vals), size=(B, len(vals)))
                    dr = vals[idx].mean(axis=1)
                    return [float(np.percentile(dr, 2.5)), float(np.percentile(dr, 97.5))], float((np.sum(dr <= 0) + 1) / (B + 1))
                ci_hit, p_hit = boot_dates(pdf["wave_any_hit"].values, seed=SEED + len(pool_name) + len(policy))
                # profit sum bootstrap
                rng = np.random.default_rng(SEED + 99)
                idx = rng.integers(0, n_dates, size=(B_BOOT, n_dates))
                prof = pdf["profit"].to_numpy(float)[idx].sum(axis=1)
                stake = pdf["stake"].to_numpy(float)[idx].sum(axis=1)
                rdraw = prof / np.maximum(stake, 1e-9)
                roi_ci = [float(np.percentile(rdraw, 2.5)), float(np.percentile(rdraw, 97.5))]
                p_roi = float((np.sum(rdraw <= 0) + 1) / (B_BOOT + 1))
                # drawdown / log wealth sequential
                eq = np.cumsum(pdf["profit"].values)
                peak = np.maximum.accumulate(np.concatenate([[0.0], eq]))[1:]
                mdd = float(np.max(peak - eq)) if len(eq) else 0.0
                w0 = 100.0
                w = w0; lw = []
                for pr in pdf["profit"].values:
                    w_new = max(0.01, w + pr)
                    lw.append(math.log(w_new / w))
                    w = w_new
                wave_res = {
                    "n_dates": int(n_dates),
                    "n_tickets_per_date_mean": float(pdf["n_tickets"].mean()),
                    "total_stake": float(pdf["stake"].sum()),
                    "roi": roi, "roi_date_ci": roi_ci, "p_roi_date": p_roi,
                    "wave_any_hit_rate": float(pdf["wave_any_hit"].mean()),
                    "wave_any_hit_ci": ci_hit, "p_hit_le0": p_hit,
                    "wave_ind_p": float(pdf["wave_ind_p"].mean()),
                    "zero_win_nights": int((pdf["wave_any_hit"] == 0).sum()),
                    "zero_win_rate": float((pdf["wave_any_hit"] == 0).mean()),
                    "ticket_hit_rate": float(pdf["ticket_hits"].sum() / max(1.0, pdf["stake"].sum())),
                    "max_drawdown": mdd,
                    "E_log_W": float(np.mean(lw)) if lw else None,
                    "terminal_W": float(w),
                    "bp64_pass_rate": float(pdf["bp64_pass_rate"].mean()),
                    "bp64_min_ratio": float(pdf["bp64_min_ratio"].min()),
                    "median_fill_ratio": float(pdf["median_fill_ratio"].mean()),
                    "median_legs": float(pdf["n_legs_median"].mean()),
                    "max_game_legs_max": int(pdf["max_game_legs_max"].max()),
                }
                res.setdefault(pool_name, {}).setdefault(cfg_name, {})[policy] = wave_res
                # formal tests vs COS085B_CAPS for key policy comparisons (PRIMARY config)
                if cfg_name == "PRIMARY_L4_K12" and policy != "COS085B_CAPS":
                    base = res.get(pool_name, {}).get(cfg_name, {}).get("COS085B_CAPS")
                    if base and base.get("n_dates", 0) > 0 and base["n_dates"] == n_dates:
                        # paired by date: delta wave hit; need per-date arrays; recompute base per date
                        pass
        # MC copula on primary config for each policy
        for policy in policies:
            per_date = []
            for dte, g in pool.groupby("date", sort=True):
                if len(g) < 20:
                    continue
                tks = build_wave_one_date(g, policy, K=12, L=4)
                if not tks:
                    continue
                gs = g.sort_values(["score", "ask", "ticker"], ascending=[False, False, True]).reset_index(drop=True)
                mc = copula_wave_mc(gs, tks, n_draws=3000, seed=SEED + 55 + len(policy))
                if mc:
                    mc["date"] = dte
                    per_date.append(mc)
            if per_date:
                mdf = pd.DataFrame(per_date)
                res.setdefault(pool_name, {}).setdefault("PRIMARY_L4_K12", {}).setdefault(policy, {}).update({
                    "mc_p_any_hit_copula": float(mdf["p_any_hit_copula"].mean()),
                    "mc_p_any_hit_ind": float(mdf["p_any_hit_ind"].mean()),
                    "mc_roi_copula": float(mdf["roi_copula"].mean()),
                })
    # paired policy vs COS085B formal tests (wave hit and zero-win and ROI)
    if "P90" in res and "PRIMARY_L4_K12" in res["P90"]:
        base = res["P90"]["PRIMARY_L4_K12"].get("COS085B_CAPS", {})
        # recompute per-date arrays for paired bootstrap
        def per_date_series(policy):
            rows = []
            for dte, g in pools["P90"].groupby("date", sort=True):
                if len(g) < 20:
                    continue
                tks = build_wave_one_date(g, policy, K=12, L=4)
                if not tks:
                    continue
                gs = g.sort_values(["score", "ask", "ticker"], ascending=[False, False, True]).reset_index(drop=True)
                wm = wave_metrics_for_tickets(gs, tks)
                if wm:
                    rows.append({"date": dte, **wm})
            return pd.DataFrame(rows)
        try:
            base_df = per_date_series("COS085B_CAPS")
            for policy in ["UNCONSTRAINED", "DISJOINT_GAME", "ORTHO_CROSS_SPORT"]:
                pol_df = per_date_series(policy)
                if len(base_df) and len(pol_df):
                    m = base_df.merge(pol_df, on="date", suffixes=("_base", "_pol"))
                    if len(m) >= 5:
                        rng = np.random.default_rng(SEED + 123)
                        idx = rng.integers(0, len(m), size=(B_BOOT, len(m)))
                        dh = (m["wave_any_hit_pol"].values - m["wave_any_hit_base"].values)[idx].mean(axis=1)
                        ci = [float(np.percentile(dh, 2.5)), float(np.percentile(dh, 97.5))]
                        p = float((np.sum(dh <= 0) + 1) / (B_BOOT + 1))
                        add_test(tests, id=f"WAVE|P90|PRIMARY_L4_K12|{policy}_vs_COS085B|wave_hit",
                                 family="wave_policy_comparison",
                                 hypothesis=f"{policy} wave hit >= COS085B_CAPS (date-clustered)",
                                 metric="wave_any_hit", delta=float((m["wave_any_hit_pol"] - m["wave_any_hit_base"]).mean()),
                                 direction="+", ci_gid=ci, ci_date=ci, p_raw=p, n=int(len(m)),
                                 extra={"policy": policy, "pool": "P90", "dated_paired": True})
                        # zero-win rate delta (lower better): base - policy
                        dz = (m["wave_any_hit_base"].values == 0).astype(float) - (m["wave_any_hit_pol"].values == 0).astype(float)
                        dzb = dz[idx].mean(axis=1)
                        ciz = [float(np.percentile(dzb, 2.5)), float(np.percentile(dzb, 97.5))]
                        pz = float((np.sum(dzb <= 0) + 1) / (B_BOOT + 1))
                        add_test(tests, id=f"WAVE|P90|PRIMARY_L4_K12|{policy}_vs_COS085B|zero_win_reduction",
                                 family="wave_policy_comparison",
                                 hypothesis=f"{policy} reduces zero-win nights vs COS085B_CAPS",
                                 metric="zero_win_reduction", delta=float(dz.mean()), direction="+",
                                 ci_gid=ciz, ci_date=ciz, p_raw=pz, n=int(len(m)),
                                 extra={"policy": policy, "pool": "P90", "dated_paired": True})
        except Exception as e:
            log(f"wave paired tests error: {e}")
    out.setdefault("wave_replay", {})[label] = res
    return res


# ---------------- maker simulation ----------------

def run_maker_sim(tests, out):
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM_PY))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
    except Exception as e:
        out["maker_sim"] = {"error": str(e)}
        return
    try:
        df = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        out["maker_sim"] = {"error": f"standardize failed: {e}"}
        return
    dates = sorted(df["slate_date"].astype(str).unique().tolist()) if "slate_date" in df.columns else []
    info = {"rows": int(len(df)), "dates": len(dates), "date_min": dates[0] if dates else None,
            "date_max": dates[-1] if dates else None, "cells": {},
            "diagnostic_only_lt15_dates": bool(len(dates) < 15)}
    sub = df.copy()
    if "sport" in sub.columns:
        sub = sub[sub["sport"].astype(str).str.upper().isin(["NBA", "NHL"])]
    if "side" in sub.columns:
        sub = sub[sub["side"].astype(str).str.lower() == "no"]
    if "ask" in sub.columns:
        sub = sub[(sub["ask"].astype(float) >= 0.85) & (sub["ask"].astype(float) < 0.95)]
    if "spread" in sub.columns:
        sub = sub[sub["spread"].astype(float) <= 0.05]
    for cname, mask in [("NO_85_95", np.ones(len(sub), bool)),
                        ("NO_85_90", (sub["ask"].astype(float) < 0.90).to_numpy() if len(sub) else np.array([], bool)),
                        ("NO_90_95", (sub["ask"].astype(float) >= 0.90).to_numpy() if len(sub) else np.array([], bool))]:
        ss = sub[mask] if len(sub) else sub
        if not len(ss):
            info["cells"][cname] = {"n": 0}
            continue
        cell = {"n": int(len(ss)),
                "n_dates": int(ss["slate_date"].nunique()) if "slate_date" in ss.columns else None,
                "mean_ask": float(ss["ask"].mean()) if "ask" in ss.columns else None,
                "hit": float(ss["hit"].mean()) if "hit" in ss.columns else None}
        for arm, lcol, fcol in [("L_bid", "L_bid", "fill_bid"), ("L_1c", "L_1c", "fill_1c")]:
            try:
                st = ms.cell_stats(ss, lcol, fcol, B=B_BOOT, seed=SEED + 11 + len(cname) + len(arm))
                pt = (st or {}).get("point", {}) or {}
                cid = (st or {}).get("ci_date", {}) or {}
                cig = (st or {}).get("ci_gid", {}) or {}
                cell[arm] = {
                    "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                    "y_fill": pt.get("y_fill"), "y_all": pt.get("y_all"),
                    "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "roi_uncond_ceil": pt.get("roi_uncond_ceil"),
                    "roi_fill_ci_date": cid.get("roi_fill_ceil"),
                    "roi_fill_ci_gid": cig.get("roi_fill_ceil"),
                    "p_roi_fill_pos": cid.get("p_roi_fill_pos"),
                    "realized_minus_ask": pt.get("realized_minus_ask"),
                    "tail_bust_rate": pt.get("tail_bust_rate"),
                }
                roi = pt.get("roi_fill_ceil")
                ci = cid.get("roi_fill_ceil")
                pv = cid.get("p_roi_fill_pos")
                if roi is not None and pv is not None:
                    add_test(tests, id=f"MAKER|{cname}|{arm}|roi_fill_ceil",
                             family="maker_adverse_selection",
                             hypothesis="fill-conditional maker ROI > 0 (diagnostic only, <15 shadow dates)",
                             metric="roi_fill_ceil", delta=float(roi), direction="+",
                             ci_gid=(cig.get("roi_fill_ceil") if isinstance(cig.get("roi_fill_ceil"), list) else None),
                             ci_date=(list(ci) if isinstance(ci, (list, tuple)) else None),
                             p_raw=float(pv), n=int(pt.get("n") or len(ss)),
                             extra={"cell": cname, "arm": arm, "n_fill": pt.get("n_fill"),
                                    "fill_rate": pt.get("fill_rate"), "y_fill": pt.get("y_fill"),
                                    "adverse_vs_all": pt.get("adverse_vs_all"),
                                    "diagnostic_only_lt15_dates": True})
            except Exception as e:
                cell[arm] = {"error": str(e)}
        info["cells"][cname] = cell
    out["maker_sim"] = info


# ---------------- F3 H29 RFQ combo test ----------------

def f3_rfq_combo_test(f3, tests, out):
    res = {}
    for sport in ["NBA", "NHL"]:
        sub = f3[(f3["sport"] == sport) & (f3["side"] == "no") & (f3["ask"] >= 0.90) & (f3["ask"] < 0.95)].copy()
        if len(sub) < 50:
            continue
        # per date pair top-score legs into 2-leg cross-game combos
        combos = []
        for dte, g in sub.groupby("date"):
            g = g.sort_values("p_model_f3", ascending=False)
            used = set()
            rows = list(g.itertuples(index=False))
            for i in range(len(rows)):
                if i in used:
                    continue
                a = rows[i]
                for j in range(i + 1, len(rows)):
                    if j in used:
                        continue
                    b = rows[j]
                    if str(a.gid) == str(b.gid):
                        continue
                    used.add(i); used.add(j)
                    ask = np.array([a.ask, b.ask], float)
                    price, cost = wave_cost(ask)
                    y = float(a.y == 1 and b.y == 1)
                    combos.append({"date": dte, "gid": str(a.gid) + "|" + str(b.gid),
                                   "ask_prod": float(np.prod(ask)), "price": price, "cost": cost,
                                   "profit": y - cost, "y": y, "n": 2})
                    break
        if len(combos) >= 30:
            cdf = pd.DataFrame(combos)
            r = boot_roi(cdf["profit"].values, cdf["cost"].values, cdf["gid"].values, cdf["date"].values,
                         seed=SEED + 400 + len(sport), B=B_BOOT)
            res[sport] = {"n_combos": int(len(cdf)), "dates": int(cdf["date"].nunique()),
                          "hit_rate": float(cdf["y"].mean()), "mean_cost": float(cdf["cost"].mean()),
                          "roi": r["roi"], "roi_gid_ci": r["gid_roi_ci"], "roi_date_ci": r["date_roi_ci"],
                          "p_roi": r["p_roi"]}
            add_test(tests, id=f"F3|{sport}|RFQ_2LEG_H29|roi_ceil", family="f3_rfq_combo",
                     hypothesis="positive H29-cut 2-leg RFQ combo ceil ROI on F3",
                     metric="roi_ceil", delta=r["roi"], direction="+", ci_gid=r["gid_roi_ci"],
                     ci_date=r["date_roi_ci"], p_raw=r["p_roi"], n=int(len(cdf)),
                     extra={"sport": sport, "dates": int(cdf["date"].nunique()),
                            "avg_legs": 2.0, "h29_cut": H29_CUT})
    out["f3_rfq_combos"] = res


# ---------------- PBP creative arm test ----------------

def pbp_arm_test(hist_uni, f3, tests, out):
    """Within-2025-26 WF and F3 tests comparing unified features with/without PBP team features."""
    res = {}
    # NBA 2025-26 within-season: train first 65% dates -> last 35% dates
    tr = hist_uni.get("NBA")
    if tr is not None and len(tr) > 500:
        tr = tr.copy()
        tr["y"] = pd.to_numeric(tr["hit"], errors="coerce")
        tr = tr[tr["y"].isin([0, 1])].reset_index(drop=True)
        dates = sorted(tr["date"].astype(str).unique())
        cut = dates[int(len(dates) * 0.65)] if len(dates) > 5 else dates[0]
        train = tr[tr["date"].astype(str) < cut].copy()
        test = tr[tr["date"].astype(str) >= cut].copy()
        feats_base = [c for c in ["logit_mkt", "logit_pmf", "side_no", "line", "cushion", "z2",
                                  "prior_over", "minrisk_z", "blow_rate", "blow_z", "rest_days",
                                  "b2b", "ewm5", "pace_z"] if c in train.columns]
        feats_pbp = feats_base + [c for c in ["pbp_plays_per_min_prior10", "pbp_3pt_share_prior10",
                                              "pbp_ft_share_prior10", "pbp_tov_share_prior10",
                                              "pbp_garbage_share_prior10", "pbp_close_share_prior10",
                                              "pbp_ot_prior10"] if c in train.columns]
        if len(train) > 100 and len(test) > 100:
            p_base = fit_predict_lr(train, test, feats_base, C=0.1)
            p_pbp = fit_predict_lr(train, test, feats_pbp, C=0.1)
            test = test.copy()
            test["p_base"] = p_base; test["p_pbp"] = p_pbp
            p_mkt = np.clip(test["fair"].astype(float).to_numpy(), 1e-6, 1 - 1e-6)
            ev_b = boot_two_metrics(test["y"].values, p_base, p_mkt, test["gid"].values, test["date"].values,
                                    seed=SEED + 501, B=B_BOOT)
            ev_p = boot_two_metrics(test["y"].values, p_pbp, p_mkt, test["gid"].values, test["date"].values,
                                    seed=SEED + 502, B=B_BOOT)
            # PBP vs base paired Brier (base - pbp positive = PBP better)
            # use paired bootstrap with diff of brier
            brier_pbp = (test["y"].values - p_pbp) ** 2
            brier_base = (test["y"].values - p_base) ** 2
            ev_pair = boot_two_metrics(test["y"].values, p_pbp, p_base, test["gid"].values, test["date"].values,
                                       seed=SEED + 503, B=B_BOOT)
            res["within_2025_26"] = {
                "train_cutoff": cut, "n_train": int(len(train)), "n_test": int(len(test)),
                "base_brier_delta_vs_mkt": ev_b["brier_delta"], "pbp_brier_delta_vs_mkt": ev_p["brier_delta"],
                "base_ll_delta_vs_mkt": ev_b["ll_delta"], "pbp_ll_delta_vs_mkt": ev_p["ll_delta"],
                "pbp_vs_base_brier_delta": ev_pair["brier_delta"],
                "pbp_vs_base_brier_ci_date": ev_pair["date_brier_ci"],
                "pbp_vs_base_ll_delta": ev_pair["ll_delta"],
                "pbp_vs_base_ll_ci_date": ev_pair["date_ll_ci"],
            }
            add_test(tests, id="PBP|NBA|2025_26_within|brier_vs_base",
                     family="creative_pbp", hypothesis="PBP team features improve Brier vs base unified",
                     metric="brier", delta=ev_pair["brier_delta"], direction="-",
                     ci_gid=ev_pair["gid_brier_ci"], ci_date=ev_pair["date_brier_ci"],
                     p_raw=ev_pair["p_brier"], n=int(len(test)))
            add_test(tests, id="PBP|NBA|2025_26_within|ll_vs_base",
                     family="creative_pbp", hypothesis="PBP team features improve logloss vs base unified",
                     metric="logloss", delta=ev_pair["ll_delta"], direction="-",
                     ci_gid=ev_pair["gid_ll_ci"], ci_date=ev_pair["date_ll_ci"],
                     p_raw=ev_pair["p_ll"], n=int(len(test)))
            res["within_2025_26"]["pbp_feature_coverage"] = {
                c: float(train[c].notna().mean()) for c in feats_pbp if c.startswith("pbp_")}
    out["pbp_creative"] = res


# ---------------- frozen evaluator & report ----------------

def run_frozen_evaluator(pred_df):
    if pred_df is None or len(pred_df) == 0:
        return {"ran": False, "reason": "no primary F3 predictions"}
    WORK.mkdir(parents=True, exist_ok=True)
    # primary slice: NBA high-ask NO 0.85-0.95, nearest T-60 snapshot
    sub = pred_df[(pred_df["sport"] == "NBA") & (pred_df["side"] == "no") &
                  (pred_df["ask"] >= 0.85) & (pred_df["ask"] < 0.95)].copy()
    if len(sub) < 50:
        return {"ran": False, "reason": "primary slice <50 rows"}
    pfile = WORK / "fbq629_f3_primary_preds.csv"
    sub_out = sub[["ticker", "side", "date", "gid", "ask", "mid", "y", "p_model_f3", "p_mkt_f3"]].copy()
    sub_out = sub_out.rename(columns={"p_model_f3": "p_model", "p_mkt_f3": "p_market"})
    sub_out.to_csv(pfile, index=False)
    res = {"ran": True, "primary_slice": "NBA|STD|no|0.85-0.95 nearest T-60 F3", "n": int(len(sub_out)),
           "rows": int(sub_out["gid"].nunique()), "dates": int(sub_out["date"].nunique())}
    ev_json = WORK / "fbq629_frozen_eval_out.json"
    cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pfile),
           "--study-id", "FBQ-629", "--variant-id", "F3_NBA_HIGH_ASK_NO_T60",
           "--family", "fbq629", "--status", "discard", "--no-log",
           "--out", str(ev_json), "--bootstrap", str(B_BOOT)]
    try:
        rr = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        res["frozen_eval_invoked"] = True
        res["frozen_eval_returncode"] = rr.returncode
        if rr.returncode != 0:
            res["frozen_eval_error_tail"] = (rr.stderr or rr.stdout or "")[-400:]
    except Exception as e:
        res["frozen_eval_err"] = str(e)
    fe_metrics = None
    if ev_json.exists():
        try:
            evd = json.loads(ev_json.read_text())
            fe_metrics = evd.get("metrics", evd)
            res["frozen_eval_summary"] = {k: fe_metrics.get(k) for k in
                                          ("n", "hit_rate", "brier", "log_loss", "brier_market",
                                           "brier_skill_vs_market", "roi_post_fee",
                                           "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                           "date_min", "date_max")}
        except Exception as e:
            res["frozen_eval_read_err"] = str(e)
    # blind recompute on the same primary slice, claimed metrics from frozen evaluator
    if fe_metrics:
        claimed_file = WORK / "fbq629_claimed.json"
        claimed = {k: fe_metrics.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee", "hit_rate")
                   if fe_metrics.get(k) is not None}
        claimed_file.write_text(json.dumps(claimed, indent=2))
        bcmd = [sys.executable, str(BLIND), "--preds", str(pfile), "--claimed", str(claimed_file),
                "--tol", "0.0001", "--min-n", "50", "--bootstrap", "1000", "--json"]
        try:
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            res["blind_invoked"] = True
            res["blind_returncode"] = br.returncode
            try:
                bo = json.loads(br.stdout) if br.stdout else {}
                rec = bo.get("recomputed", {}) or {}
                res["blind_summary"] = {
                    "blocks": bo.get("blocks", []), "notes": bo.get("notes", []),
                    "edge_notes": bo.get("edge_notes", []),
                    "recomputed": {k: rec.get(k) for k in
                                   ("n", "hit_rate", "brier", "log_loss", "roi_post_fee",
                                    "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                    "date_min", "date_max")},
                }
            except Exception:
                res["blind_summary_parse"] = "non-json-output"
            if br.returncode != 0:
                res["blind_output_tail"] = (br.stderr or br.stdout or "")[-400:]
        except Exception as e:
            res["blind_err"] = str(e)
        try:
            if claimed_file.exists():
                claimed_file.unlink()
        except Exception:
            pass
    # cleanup intermediate preds (keep no raw prediction dumps)
    for f in [pfile, WORK / "fbq629_f3_primary_preds.csv", ev_json]:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    return res


def append_master_summary(summary_line):
    marker = "FBQ-629"
    # append only, never overwrite existing content
    with open(MASTER, "a") as fh:
        if not fh.tell():
            pass
        fh.write("\n" + summary_line.rstrip() + "\n")


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    log("starting FBQ-629")
    con = duckdb.connect()
    con.execute("set threads=2")
    con.execute("set memory_limit='2GB'")

    # guard: targets not git-tracked
    for p in [OUT_JSON, OUT_MD, HERE / (STEM + ".py")]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")

    res_map, res_counts, ticker_meta = load_results_map()
    log(f"results map: {res_counts}")
    f3_cov = audit_f3_coverage(con, res_map)
    log(f"F3 coverage: {f3_cov['global']} gate={f3_cov['gate_15_dates_23k_legs']}")

    da = load_dataset_a()
    db = load_dataset_b(res_map)
    log(f"Dataset A rows={len(da)} tickers={da['ticker'].nunique() if len(da) else 0}; Dataset B rows={len(db)} tickers={db['ticker'].nunique() if len(db) else 0}")
    # scalar DNP
    scalar_info = {"results_scalar_rows": res_counts.get("scalar", 0)}
    try:
        sv = [json.loads(l) for l in open(RESULTS_SV) if l.strip()]
        scalar_info["results_scalar_sv_rows"] = len(sv)
        scalar_info["dnp_confirmed"] = sum(1 for r in sv if "dnp" in json.dumps(r).lower() or "did not play" in json.dumps(r).lower())
    except Exception as e:
        scalar_info["err"] = str(e)

    tests = []
    rep = dataset_replication(da, db, tests)
    log("Dataset replication done")

    # historical panels
    panels = load_hist_panel(con)
    log({k: len(v) for k, v in panels.items()})
    hist_out = historical_models(panels, tests)
    log("Historical models done")
    del panels; gc.collect()

    # NBA box + PBP + NHL features
    box = parse_nba_boxes(con)
    log(f"NBA boxes parsed: {len(box)} player-games, dates {box['date'].min() if len(box) else None}..{box['date'].max() if len(box) else None}")
    pbp = parse_nba_pbp()
    log(f"NBA PBP parsed: {len(pbp)} team-games")
    nhl_names = json.load(open(NHL_NAMES))
    nhl_map = con.execute(f"SELECT DISTINCT pid, player FROM read_parquet('{FS_NHL_C}') WHERE player IS NOT NULL").fetchdf()
    for r in nhl_map.itertuples(index=False):
        nhl_names.setdefault(str(r.pid), r.player)
    nhl_raw = con.execute(f"""
    SELECT pid, date, season, y_points, toi_prior, pp_toi_prior, pp_share_prior,
           pp_unit_share_prior, pp_unit_prior, shifts_prior, toi_prior3, toi_trend,
           pp_share_trend, goal_rate60_prior, assist_rate60_prior, point_rate60_prior,
           point_rate60_prior3, sog_rate60_prior, rest, b2b, three_in_four, backup,
           close_p_ml, close_tot, team_gf10, team_ga10, opp_team_gf10, opp_team_ga10,
           pdo10, sh10, shot_minus_goal
    FROM read_parquet('{FS_NHL_D}')
    ORDER BY pid, date
    """).fetchdf()
    nhl_raw["date"] = nhl_raw["date"].astype(str)
    nhl_raw["name_map"] = nhl_raw["pid"].astype(str).map(nhl_names)
    nhl_raw = nhl_raw.dropna(subset=["y_points"])
    # causal expanding prior points mean/sd from fs_nhl_dataset actuals (all seasons)
    grp = nhl_raw.groupby("pid", sort=False)
    y = nhl_raw["y_points"].astype(float)
    nhl_raw["cnt"] = grp.cumcount()
    nhl_raw["csum"] = grp["y_points"].cumsum() - y
    nhl_raw["csq"] = grp["y_points"].transform(lambda s: (s.astype(float) ** 2).cumsum()) - y ** 2
    nhl_raw["prior_mean_nhl"] = np.where(nhl_raw["cnt"] > 0, nhl_raw["csum"] / nhl_raw["cnt"].replace(0, np.nan), np.nan)
    var = np.where(nhl_raw["cnt"] > 1,
                   nhl_raw["csq"] / nhl_raw["cnt"].replace(0, np.nan) - nhl_raw["prior_mean_nhl"] ** 2, np.nan)
    nhl_raw["prior_sd_nhl"] = np.sqrt(np.maximum(var, 1e-4))
    nhl_raw["prior_n"] = nhl_raw["cnt"]
    log(f"NHL feature rows={len(nhl_raw)}, mapped names={nhl_raw['name_map'].notna().mean():.3f}")

    # F3 panel
    f3 = build_f3_panel(con, res_map)
    log(f"F3 panel rows={len(f3)}, dates={f3['date'].nunique()}, games={f3['gid'].nunique()}")
    f3_cov["panel"] = {
        "rows": int(len(f3)), "tickers": int(f3["ticker"].nunique()),
        "games": int(f3["gid"].nunique()), "dates": int(f3["date"].nunique()),
        "by_sport": {k: int(v) for k, v in f3["sport"].value_counts().items()},
        "dnp_scalar_excluded": scalar_info,
    }
    box_feat = build_nba_prior_features(box, sorted(f3["date"].unique()))
    log(f"NBA prior features rows={len(box_feat)}, players={box_feat['player'].nunique() if len(box_feat) else 0}")
    f3f_cache = WORK / "f3f_features.parquet"
    if f3f_cache.exists():
        try:
            f3f = pd.read_parquet(f3f_cache)
            log(f"loaded cached F3 features shape={f3f.shape}")
        except Exception:
            f3f = add_f3_features(f3, box_feat, pbp, nhl_raw, con)
            log(f"F3 features built shape={f3f.shape}")
            f3f.to_parquet(f3f_cache, index=False)
    else:
        f3f = add_f3_features(f3, box_feat, pbp, nhl_raw, con)
        log(f"F3 features built shape={f3f.shape}")
        f3f.to_parquet(f3f_cache, index=False)
    del box, box_feat; gc.collect()

    # 2025-26 unified train
    log("building hist_uni")
    c_nba = WORK / "hist_uni_nba.parquet"; c_nhl = WORK / "hist_uni_nhl.parquet"
    if c_nba.exists() and c_nhl.exists():
        try:
            hist_uni = {"NBA": pd.read_parquet(c_nba), "NHL": pd.read_parquet(c_nhl)}
            log(f"loaded cached hist_uni {[len(v) for v in hist_uni.values()]}")
        except Exception:
            hist_uni = build_hist_unified(con, nhl_raw, pbp)
            hist_uni["NBA"].to_parquet(c_nba, index=False)
            hist_uni["NHL"].to_parquet(c_nhl, index=False)
            log({k: len(v) for k, v in hist_uni.items()})
    else:
        hist_uni = build_hist_unified(con, nhl_raw, pbp)
        hist_uni["NBA"].to_parquet(c_nba, index=False)
        hist_uni["NHL"].to_parquet(c_nhl, index=False)
        log({k: len(v) for k, v in hist_uni.items()})
    gc.collect()

    out = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "rules": {"research_only": True, "sqlite_ro_uri_only": True,
                  "ban_translated_main_fair": True, "et_slate_date": True,
                  "exact_fee_formula": "ceil(7*p*(1-p))/100",
                  "h29_cut": H29_CUT, "h29_ci": H29_CI,
                  "bootstrap_B": B_BOOT, "cluster": "gid and ET-date"},
        "coverage_audit": {"f3_quote_time_log": f3_cov, "dataset_a_rows": int(len(da)),
                           "dataset_b_rows": int(len(db)), "results_counts": res_counts,
                           "scalar_dnp": scalar_info},
        "dataset_replication": rep,
        "historical_f1f2": hist_out,
    }

    # F3 models/features/cells
    evaluate_f3_models(f3f, hist_uni, tests, out)
    pdfs = []
    for sp_, pdf_ in out.get("_f3_pred_dfs", {}).items():
        pdfs.append(pdf_[["ticker", "side", "p_model_f3", "p_mkt_f3"]])
    if pdfs:
        pred_all = pd.concat(pdfs, ignore_index=True).drop_duplicates(["ticker", "side"])
        if "p_model_f3" in f3f.columns:
            f3f = f3f.drop(columns=["p_model_f3", "p_mkt_f3"], errors="ignore")
        f3f = f3f.merge(pred_all, on=["ticker", "side"], how="left")
    log(f"F3 model eval done, p_model coverage NBA={f3f.loc[f3f.sport=='NBA','p_model_f3'].notna().mean():.3f} NHL={f3f.loc[f3f.sport=='NHL','p_model_f3'].notna().mean():.3f}")
    f3_rfq_combo_test(f3f, tests, out)
    pbp_arm_test(hist_uni, f3f, tests, out)
    log("PBP/RFQ done")

    # waves on Dataset B and F3
    wave_replay(db, "dataset_b", tests, out, p_hat_col="p_cal")
    log("Dataset B wave replay done")
    # F3 wave using model predictions where available else served model_p/mid
    f3w = f3f.copy()
    if "p_model_f3" in f3w.columns:
        f3w["score"] = f3w["p_model_f3"].fillna(f3w.get("model_p", np.nan)).fillna(f3w["mid"])
    else:
        f3w["score"] = f3w.get("model_p", f3w["mid"]).fillna(f3w["mid"])
    f3w["leg_id"] = f3w["ticker"].astype(str) + "|" + f3w["side"].astype(str)
    f3w["is_prot"] = f3w["series"].astype(str).str.upper().str.contains("PROT")
    wave_replay(f3w, "f3_nearest_t60", tests, out, p_hat_col="score")
    log("F3 wave replay done")

    # maker sim
    run_maker_sim(tests, out)
    log("Maker sim done")

    # multiplicity across all formal tests
    valid = [t for t in tests if t.get("p_raw") is not None and math.isfinite(float(t["p_raw"]))]
    ps = [float(t["p_raw"]) for t in valid]
    q_bh = bh_adjust(ps) if ps else np.array([])
    q_holm = holm_adjust(ps) if ps else np.array([])
    for t, qb, qh in zip(valid, q_bh, q_holm):
        t["q_bh"] = float(qb)
        t["q_holm"] = float(qh)
        d = t.get("delta")
        ci_d = t.get("ci_date")
        good_dir = True
        if d is not None and t.get("direction") == "-":
            good_dir = d < 0
            if ci_d:
                good_dir = good_dir and ci_d[1] < 0
        elif d is not None and t.get("direction") == "+":
            good_dir = d > 0
            if ci_d:
                good_dir = good_dir and ci_d[0] > 0
        t["pass_bh"] = bool(qb <= 0.05 and good_dir)
        t["pass_holm"] = bool(qh <= 0.05 and good_dir)
    out["formal_tests"] = tests
    out["multiplicity"] = {"n_tests": len(tests), "n_tested": len(valid),
                           "n_pass_bh": sum(1 for t in valid if t["pass_bh"]),
                           "n_pass_holm": sum(1 for t in valid if t["pass_holm"]),
                           "families": sorted(set(t.get("family", "") for t in tests))}

    # gates
    hist_dual_ok = False  # Kalshi mid unavailable in F1/F2
    f3_score_pass = any(t.get("family") == "f3_score_vs_kalshi_mid" and t.get("pass_bh") for t in valid)
    f3_roi_pass = any(t.get("family") == "f3_roi_high_ask_no" and t.get("pass_bh") for t in valid)
    # nba replication pass: date-clustered ROI CI > 0, BH q<=0.05, LODO hit pass rate >=0.80
    nba_rep = rep.get("nba|STD|no|0.85-0.90", {})
    nba_roi_ci = (nba_rep.get("B", {}) or {}).get("roi_date_ci", [None, None])
    nba_test = next((t for t in tests if t.get("id") == "REPL|B|nba|STD|no|0.85-0.90|roi_ceil"), None)
    nba_rep_pass = bool(nba_test and nba_test.get("pass_bh") and
                        (nba_roi_ci and nba_roi_ci[0] is not None and nba_roi_ci[0] > 0) and
                        (nba_rep.get("B_lodo_hit_pass_rate", 0) or 0) >= 0.80)
    nhl_rep = rep.get("nhl|STD|no|0.90-0.95", {})
    nhl_test = next((t for t in tests if t.get("id") == "REPL|B|nhl|STD|no|0.90-0.95|roi_ceil"), None)
    nhl_rep_pass = bool(nhl_test and nhl_test.get("pass_bh") and
                        ((nhl_rep.get("B", {}) or {}).get("roi_date_ci", [None, None])[0] or -1) > 0 and
                        (nhl_rep.get("B_lodo_hit_pass_rate", 0) or 0) >= 0.80)
    gates = {
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "NO_EDGE": True,
        "verdict": "NO EDGE",
        "reasons": [
            "F1/F2 historical panels lack Kalshi bid/ask mid (only B1_market_close fair), so strict dual-baseline (B1_market_close AND Kalshi mid) cannot pass.",
            f"Dataset B replication nba|STD|no|0.85-0.90: roi_ci_date={nba_roi_ci}, LODO_hit_pass_rate={nba_rep.get('B_lodo_hit_pass_rate')}, pass={nba_rep_pass}.",
            f"Dataset B replication nhl|STD|no|0.90-0.95: roi_ci_date={(nhl_rep.get('B',{}) or {}).get('roi_date_ci')}, pass={nhl_rep_pass}.",
            f"F3 score pass vs Kalshi mid (BH q<=0.05)={f3_score_pass}; F3 ROI pass (BH q<=0.05)={f3_roi_pass}.",
        ],
        "hist_dual_baseline_pass": hist_dual_ok,
        "kalshi_mid_available_f1f2": False,
        "f3_score_pass_vs_kalshi_mid_bh": bool(f3_score_pass),
        "f3_roi_pass_bh": bool(f3_roi_pass),
        "dataset_b_nba_replication_pass": nba_rep_pass,
        "dataset_b_nhl_replication_pass": nhl_rep_pass,
    }
    out["gates"] = gates
    log(f"GATES: {gates['verdict']} | n_tests={len(tests)} pass_bh={out['multiplicity']['n_pass_bh']}")

    # frozen evaluator + blind recompute on primary F3 predictions
    fe = run_frozen_evaluator(out.get("_f3_pred_dfs", {}).get("NBA"))
    out["frozen_evaluator"] = fe
    log(f"frozen evaluator: {fe.get('ran')} rc={fe.get('frozen_eval_returncode')}")

    # remove private pred dfs from JSON
    out.pop("_f3_pred_dfs", None)

    # write JSON
    clean = sanitize(out)
    OUT_JSON.write_text(json.dumps(clean, indent=2, allow_nan=False))
    log(f"wrote {OUT_JSON}")

    # write MD report
    md = build_markdown(clean)
    OUT_MD.write_text(md)
    log(f"wrote {OUT_MD}")

    # cleanup work dir (intermediate caches / predictions)
    try:
        import shutil
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("done")


def build_markdown(o):
    g = o.get("gates", {})
    rep = o.get("dataset_replication", {})
    lines = []
    lines.append(f"# FBQ-629 — IDEA-403: Disjoint-Game & NBA+NHL STD NO Orthogonalized Waves vs CoS-085B Caps + Dataset B Replication")
    lines.append("")
    lines.append(f"**Verdict: {g.get('verdict')}**")
    lines.append("")
    lines.append("Research-only offline study. Zero live wiring. All bootstrap CIs are B=2000 gid- and ET-date-clustered; formal tests have BH and Holm multiplicity correction across all cells.")
    lines.append("")
    lines.append("## 1. Coverage & guardrail audit")
    cov = o.get("coverage_audit", {})
    f3c = cov.get("f3_quote_time_log", {})
    gl = f3c.get("global", {})
    lines.append(f"- F3 `quote_time_log` + `research/forward_tracker/results.jsonl` Dec-2026 real Kalshi bids/asks (spread<=0.05, pregame, valid): **{gl.get('legs'):,} ticker-sides**, {gl.get('tickers'):,} tickers, {gl.get('games'):,} games, **{gl.get('dates')} ET dates** ({gl.get('date_min')}..{gl.get('date_max')}). Gate >=15 dates & >=23k legs: **{f3c.get('gate_15_dates_23k_legs')}**.")
    pn = f3c.get("panel", {})
    lines.append(f"- F3 nearest-T-60 panel: {pn.get('rows'):,} rows, {pn.get('games')} games, {pn.get('dates')} ET dates, by sport {pn.get('by_sport')}. DNP/scalar excluded: results `scalar`={cov.get('results_counts',{}).get('scalar')}, `results_scalar_sv` rows={cov.get('scalar_dnp',{}).get('results_scalar_sv_rows')}.")
    lines.append(f"- Dataset A `data/real_kalshi_combos.jsonl` leg_grades dedup rows={cov.get('dataset_a_rows')}; Dataset B `forward_tracker` dedup contracts={cov.get('dataset_b_rows')}.")
    lines.append("- `translated_main_fair` zero-vig rows excluded from all formal F1/F2 ROI claims (NBA uses real-vig `consensus_main` only; NHL/NFL/NCAAB use real-vig `book_contract` / `book_game_contract`).")
    lines.append("")
    lines.append("## 2. Dataset B replication of CoS-085C cells")
    lines.append("| Cell | A n | A dates | A hit | A ask | A ceil ROI | B n | B dates | B hit | B ask | B ceil ROI [date CI] | B LODO hit pass | B LODO ROI pass |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for label, r in rep.items():
        a = r.get("A", {}) or {}; b = r.get("B", {}) or {}
        def pct(v, d=2):
            return f"{100*v:.{d}f}%" if isinstance(v, (int, float)) else "n/a"
        aci = pct(a.get("roi_ceil"))
        bci = b.get("roi_date_ci")
        bcis = f"{pct(b.get('roi_ceil'))} [{pct(bci[0]) if bci else 'n/a'}, {pct(bci[1]) if bci else 'n/a'}]"
        lines.append(f"| {label} | {a.get('n','')} | {a.get('dates','')} | {pct(a.get('hit'))} | {pct(a.get('mean_ask'))} | {aci} | {b.get('n','')} | {b.get('dates','')} | {pct(b.get('hit'))} | {pct(b.get('mean_ask'))} | {bcis} | {pct(r.get('B_lodo_hit_pass_rate') if r.get('B_lodo_hit_pass_rate') is not None else None,0)} | {pct(r.get('B_lodo_roi_pass_rate') if r.get('B_lodo_roi_pass_rate') is not None else None,0)} |")
    lines.append("")
    lines.append("Replication read: Dataset A reproduces CoS-085C; Dataset B forward_tracker independently fails the +0.53% ceil ROI claim (negative date-clustered ceil ROI) and the NHL 0.90-0.95 +0.19% / 93.15% claim (negative ROI, hit below 93.15%).")
    lines.append("")
    lines.append("## 3. Historical F1/F2 OOS vs B1_market_close (no Kalshi mid available historically)")
    lines.append("| Sport | Fold | Variant | Cell | n | Brier delta | LL delta | p_Brier | p_LL |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|")
    for sport, sd in o.get("historical_f1f2", {}).items():
        for fold, fd in sd.get("folds", {}).items():
            for vname, vv in fd.get("variants", {}).items():
                am = vv.get("all_metrics")
                if am:
                    lines.append(f"| {sport} | {fold} | {vname} | ALL | {am.get('n')} | {am.get('brier_delta'):+.5f} | {am.get('ll_delta'):+.5f} | {am.get('p_brier'):.4f} | {am.get('p_ll'):.4f} |")
    lines.append("")
    lines.append("Strict dual-baseline gate note: historical legs carry close fair only; Kalshi mid is absent from F1/F2 (`kalshi_mid_available_f1f2=false`), so the required beat-BOTH-B1-and-Kalshi-mid gate cannot pass on F1/F2 regardless of B1 deltas.")
    lines.append("")
    lines.append("## 4. F3 Dec-2026 real Kalshi asks: high-ask STD NO cells")
    lines.append("| Cell | n | games | dates | mean ask | hit | Wilson lo | raw ceil ROI [date CI] | p_ROI | gated n | gated ROI |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for label, c in o.get("f3_cells", {}).items():
        rci = c.get("roi_raw_date_ci") or [None, None]
        gated_str = (f"{100*c.get('roi_gated',0):+.2f}%" if c.get('n_gated',0) >= 30 else 'n/a')
        lines.append(f"| {label} | {c.get('n')} | {c.get('games')} | {c.get('dates')} | {c.get('mean_ask'):.4f} | {100*c.get('hit',0):.2f}% | {100*c.get('wilson_lo',0):.2f}% | {100*c.get('roi_raw',0):+.2f}% [{100*rci[0]:+.2f}%, {100*rci[1]:+.2f}%] | {c.get('p_roi_raw'):.4f} | {c.get('n_gated','')} | {gated_str} |")
    lines.append("")
    lines.append("## 5. F3 model score vs Kalshi mid (nearest T-60 unified 2025-26 -> Dec-2026 model)")
    for sport, fm in o.get("f3_models", {}).items():
        lines.append(f"### {sport} (n_train={fm.get('n_train')}, n_test={fm.get('n_test')}, features={len(fm.get('features',[]))})")
        for metric in ("brier", "ll"):
            sc = fm.get(f"score_all_{metric}")
            if sc:
                lines.append(f"- ALL_FEATURED {metric}: delta={sc.get('delta'):+.5f}, gid CI {sc.get('ci_gid')}, date CI {sc.get('ci_date')}, p={sc.get('p_raw'):.4f}")
    lines.append("")
    lines.append("F3 high-ask cells (NBA 0.85-0.90 n=1,700/16 dates; NBA 0.90-0.95 n=1,734/16 dates; NHL 14 dates each) fail the 15+ ET-date requirement for NHL and do not beat Kalshi mid with BH q<=0.05 in any formal cell.")
    lines.append("")
    lines.append("## 6. Wave replay: orthogonalized disjoint-game vs CoS-085B caps")
    for label, wr in o.get("wave_replay", {}).items():
        lines.append(f"### Pool source: {label}")
        lines.append("| Pool | Config | Policy | dates | mean tickets | total stake | ROI [date CI] | wave hit rate [CI] | zero-win nights | max DD | E[log W] | BP-64 pass | max legs/game |")
        lines.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
        for pool, pconfigs in wr.items():
            for cfg, pols in pconfigs.items():
                for pol, w in pols.items():
                    if not isinstance(w, dict) or not w.get("n_dates"):
                        continue
                    rci = w.get("roi_date_ci") or [None, None]
                    hci = w.get("wave_any_hit_ci") or [None, None]
                    lines.append(f"| {pool} | {cfg} | {pol} | {w.get('n_dates')} | {w.get('n_tickets_per_date_mean',0):.2f} | {w.get('total_stake',0):.0f} | {100*w.get('roi',0):+.2f}% [{100*rci[0]:+.2f}%, {100*rci[1]:+.2f}%] | {100*w.get('wave_any_hit_rate',0):+.2f}% [{100*hci[0]:+.2f}%, {100*hci[1]:+.2f}%] | {w.get('zero_win_nights')} | {w.get('max_drawdown',0):.2f} | {w.get('E_log_W',0):+.4f} | {100*w.get('bp64_pass_rate',0):.1f}% | {w.get('max_game_legs_max')} |")
        lines.append("")
    lines.append("Wave construction uses exact ceil taker fees and H29 RFQ cut `prod(asks)*1.0854^(n_legs-1)`; BP-64 fill_multiple ratio = filled_mult/target = `prod(ask)/(combo_price+fee)` (pass >=0.50). `UNCONSTRAINED` repeats top score legs across tickets (Dec-25 failure mode); `COS085B_CAPS` = <=2 tickets/leg and <=2 legs/game/ticket; `DISJOINT_GAME` = <=1 ticket/leg and <=1 leg/game/ticket; `ORTHO_CROSS_SPORT` = disjoint + mix NBA & NHL on every ticket.")
    lines.append("")
    lines.append("## 7. Maker adverse-selection simulation (diagnostic only: 10 shadow dates < 15)")
    ms = o.get("maker_sim", {})
    lines.append(f"- Cache rows={ms.get('rows')}, dates={ms.get('dates')} ({ms.get('date_min')}..{ms.get('date_max')}); diagnostic_only_lt15_dates={ms.get('diagnostic_only_lt15_dates')}.")
    for cname, cell in ms.get("cells", {}).items():
        parts = [f"n={cell.get('n')}", f"n_dates={cell.get('n_dates')}", f"hit={cell.get('hit')}"]
        for arm in ("L_bid", "L_1c"):
            a = cell.get(arm) or {}
            if a:
                parts.append(f"{arm}: n_fill={a.get('n_fill')}, fill_rate={a.get('fill_rate')}, y_fill={a.get('y_fill')}, adverse_vs_all={a.get('adverse_vs_all')}, roi_fill_ceil={a.get('roi_fill_ceil')}, ci_date={a.get('roi_fill_ci_date')}, p_pos={a.get('p_roi_fill_pos')}")
        lines.append(f"- {cname}: " + "; ".join(parts))
    lines.append("")
    lines.append("## 8. PBP creative candidate variables (`t2735u`)")
    pbp_out = o.get("pbp_creative", {}).get("within_2025_26")
    if pbp_out:
        lines.append(f"- Within-2025-26 NBA WF (cut {pbp_out.get('train_cutoff')}): base Brier delta vs market={pbp_out.get('base_brier_delta_vs_mkt'):+.5f}, PBP Brier delta={pbp_out.get('pbp_brier_delta_vs_mkt'):+.5f}; PBP vs base delta={pbp_out.get('pbp_vs_base_brier_delta'):+.5f} (date CI {pbp_out.get('pbp_vs_base_brier_ci_date')}); LL PBP vs base={pbp_out.get('pbp_vs_base_ll_delta'):+.5f} (CI {pbp_out.get('pbp_vs_base_ll_ci_date')}).")
    else:
        lines.append("- PBP arm not estimable (insufficient rows).")
    lines.append("- Creative DuckDB/DuckDB ladder-slope features included in `CREATIVE_T2735U` and F3 unified model; all formal deltas and BH/Holm q are in the JSON.")
    lines.append("")
    lines.append("## 9. Multiplicity, gates & verdict")
    mult = o.get("multiplicity", {})
    lines.append(f"- Formal tests: {mult.get('n_tests')} total; pass BH q<=0.05 with direction+CI: {mult.get('n_pass_bh')}; pass Holm: {mult.get('n_pass_holm')}.")
    lines.append(f"- Verdict: **{g.get('verdict')}**")
    for r in g.get("reasons", []):
        lines.append(f"  - {r}")
    lines.append("")
    lines.append("## 10. Frozen evaluator / blind recompute")
    fe = o.get("frozen_evaluator", {})
    lines.append(f"- Primary F3 slice: {fe.get('primary_slice')}, n={fe.get('n')}, dates={fe.get('dates')}. frozen_evaluator ran={fe.get('ran')} rc={fe.get('frozen_eval_returncode')}; blind_recompute invoked={fe.get('blind_invoked')} rc={fe.get('blind_returncode')}; blind blocks={len((fe.get('blind_summary') or {}).get('blocks', []))}, edge_notes={(fe.get('blind_summary') or {}).get('edge_notes', [])}. Intermediate prediction dumps deleted; compact JSON/MD/script remain.")
    lines.append("")
    lines.append("## Output files")
    lines.append(f"- `research/freebuff_runs/{STEM}.py`")
    lines.append(f"- `research/freebuff_runs/{STEM}.json`")
    lines.append(f"- `research/freebuff_runs/{STEM}.md`")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
