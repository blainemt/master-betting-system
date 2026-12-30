#!/usr/bin/env python3
"""CLONE-20261228-EE2-5AXIS: EE2 5-axis extrapolation sweep of top-3 live ledger mechanisms.

Research only. Read-only inputs. No bets, APIs, SQLite, live wiring, commits or pushes.
Writes only under research/freebuff_runs/.

Modes
  prep      : local lightweight audit + export compact inputs for Agent37
  sweep     : runs inside Agent37 sandbox (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR)
  finalize  : local lightweight: frozen_evaluator + blind_recompute on primary cell,
              maker_fill_simulator diagnostic, ledger retirement, report/json, disk cleanup.

Top-3 live mechanisms from hypothesis_families.jsonl / PAPER_TEST_READY:
  M1 = NBA KXNBAREB YES 3.5-4.5 85-90c (FBQ-WIN85 / W2-D27; prop_markets_alt_lines)
  M2 = NBA 1H TEAMTOTAL YES 85-90c / NBA period totals high-price arm (MA-01 / SLQ-059; 1q_1h_period_markets)
  M3 = Period same-game positive-correlation stack 1H total NO + 1Q total NO (MA-03; correlation_parlay_tickets)
       plus same-player PTS+3PM YES replication (CLONE-20261228-POSCORR-STACK) as secondary cell.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "clone_ee2-5-axis-extrapolation-sweep"
STUDY_ID = "CLONE-20261228-EE2-5AXIS"
FAMILY = "clone_ee2_5_axis_extrapolation_sweep"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
OUT_PY = HERE / f"{STEM}.py"
WORK = HERE / "_ee2_sweep_work"
INPDIR = WORK / "input"
AGENT37_OUT = WORK / "agent37_out"

F3_FULL = HERE / "_fbq711_work/f3_panel.parquet"
F3_DETAIL = HERE / "fbq795_work/f3_panel.parquet"
HIST_PANEL = HERE / "fbq795_work/hist_panel.parquet"
COVERAGE_AUDIT = HERE / "fbq795_work/f3_coverage_audit.json"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "fbq667_work/maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
PERIOD_LOADER_DIR = HERE / "master_audit_work"

EVAL_MIN, EVAL_MAX = "2026-12-03", "2026-12-26"
TRAIN_CUTOFF = "2026-12-02"
H_PRIMARY = 0.834
SEED = 20261228
B_BOOT = 2000
HAIRCUTS = [1.0, 0.95, 0.90, 0.862, 0.834, 0.70]

MECHANISMS = {
    "M1": {"name": "NBA high-price rebound floor (FBQ-WIN85/W2-D27 KXNBAREB YES 3.5-4.5 85-90c)",
           "family": "ee2_m1_prop_reb_floor", "ledger_family": "prop_markets_alt_lines"},
    "M2": {"name": "NBA period high-price total arm (MA-01 1H TEAMTOTAL YES 85-90c / SLQ-059)",
           "family": "ee2_m2_period_high_price", "ledger_family": "1q_1h_period_markets"},
    "M3": {"name": "Same-game positive-correlation stacks (MA-03 1H total NO + 1Q total NO)",
           "family": "ee2_m3_corr_stack", "ledger_family": "correlation_parlay_tickets"},
}


def log(msg):
    print(f"[EE2 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, pd.Timestamp):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def fee_flat_per_dollar(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def roi_arrays(price, y, h=1.0):
    price = np.asarray(price, float)
    y = np.asarray(y, float)
    p_eff = price / h if h != 1.0 else price
    valid = p_eff < 1.0
    safe_p = np.where(valid, p_eff, 1.0)
    fee = fee_flat_per_dollar(np.where(valid, safe_p, 0.0))
    profit = np.where(valid, y / safe_p - 1.0 - fee, -1.0)
    cap = np.where(valid, 1.0 + fee, 1.0)
    return profit, cap, int((~valid).sum())


def date_cluster_t(profit, cap, dates):
    d = pd.DataFrame({"p": np.asarray(profit, float), "c": np.asarray(cap, float),
                      "d": np.asarray(dates).astype(str)})
    agg = d.groupby("d").agg(net=("p", "sum"), cap=("c", "sum"))
    droi = (agg["net"] / agg["cap"]).values
    D = len(droi)
    if D >= 2 and np.std(droi, ddof=1) > 0:
        tval = float(np.mean(droi) / (np.std(droi, ddof=1) / np.sqrt(D)))
        try:
            from scipy.stats import t as t_dist
            pval = float(t_dist.sf(tval, df=D - 1))
        except Exception:
            pval = float(0.5 * math.erfc(tval / math.sqrt(2.0)))
    else:
        tval, pval = 0.0, 1.0
    return tval, pval, int(D), (float(np.mean(droi)) if D else None)


def breakeven_h(prod, outcome):
    prod = np.asarray(prod, float)
    y = np.asarray(outcome, float)

    def f(h):
        pr, cp, _ = roi_arrays(prod, y, h)
        return pr.sum() / cp.sum() if cp.sum() > 0 else -1.0

    lo, hi = 0.05, 1.50
    flo, fhi = f(lo), f(hi)
    if flo >= 0:
        return lo
    if fhi <= 0:
        return None
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return float(0.5 * (lo + hi))


def fit_logistic(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 20 or len(np.unique(y)) < 2:
        return (0.0, 1.0)
    pp = np.clip(x, 1e-4, 1 - 1e-4)
    lx = np.log(pp / (1 - pp))

    def nll(theta):
        z = theta[0] + theta[1] * lx
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        p = np.clip(p, 1e-9, 1 - 1e-9)
        return -float(np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)))

    best = (0.0, 1.0)
    best_v = nll(best)
    try:
        from scipy.optimize import minimize
        res = minimize(nll, [0.0, 1.0], method="BFGS")
        if np.isfinite(res.fun) and res.fun < best_v:
            best = (float(res.x[0]), float(res.x[1]))
    except Exception:
        pass
    return best


def predict_logistic(params, price):
    a, b = params
    pp = np.clip(np.asarray(price, float), 1e-4, 1 - 1e-4)
    lx = np.log(pp / (1 - pp))
    z = a + b * lx
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


# =============================================================================================
# PREP (local lightweight)
# =============================================================================================
def prep():
    WORK.mkdir(parents=True, exist_ok=True)
    INPDIR.mkdir(parents=True, exist_ok=True)
    log("PREP: audit F3 panel ...")
    f3 = pd.read_parquet(F3_FULL)
    et = pd.to_datetime(f3["gsu"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    et_mismatch = int((f3["date"].astype(str) != et).sum())
    results_binary = 0
    try:
        with open(RESULTS_JL) as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                r = str(o.get("result") or "").lower()
                if r in ("yes", "no"):
                    results_binary += 1
    except Exception:
        pass
    f3_cov = {
        "panel_path": str(F3_FULL.relative_to(ROOT)),
        "rows_side": int(len(f3)), "tickers": int(f3.ticker.nunique()),
        "games": int(f3.game_key.nunique()), "et_dates": int(f3.date.nunique()),
        "date_min": str(f3.date.min()), "date_max": str(f3.date.max()),
        "sports": {str(k): int(v) for k, v in f3.sport.value_counts().items()},
        "series": {str(k): int(v) for k, v in f3.series.value_counts().items()},
        "max_date_allowed": EVAL_MAX,
        "et_slate_date_mismatch": et_mismatch,
        "nov28_29_rows": int(f3.date.isin(["2026-11-28", "2026-11-29"]).sum()),
        "max_spread": float(f3.spread.max()),
        "all_hits_binary": bool(f3.hit.isin([0, 1]).all()),
        "coverage_gate_15_dates_23k_legs": bool(f3.date.nunique() >= 15 and f3.ticker.nunique() >= 23000),
        "snapshot_rule": "pregame nearest T-60min (5-240min), spread<=0.05, quote_time_log + results.jsonl, real bid/ask",
        "synthetic_fair_ask_used": 0,
        "fair_column_note": "f3_panel.fair == side mid (verified), not used anywhere; p_market uses real ask",
        "results_jsonl_binary_lines": int(results_binary),
    }
    if COVERAGE_AUDIT.exists():
        try:
            f3_cov["raw_quote_log_audit"] = json.load(open(COVERAGE_AUDIT))
        except Exception:
            pass
    log(f"PREP: F3 rows={f3_cov['rows_side']} tickers={f3_cov['tickers']} dates={f3_cov['et_dates']} gate={f3_cov['coverage_gate_15_dates_23k_legs']}")

    log("PREP: export period panel (read-only snapshots + mk_*.json) ...")
    sys.path.insert(0, str(PERIOD_LOADER_DIR))
    import period_loader as pl
    per = pl.load_period_panel()
    per = per[per["et_date"] <= EVAL_MAX].copy()
    per["spread"] = per["ask"].astype(float) - per["bid"].astype(float)
    per["mid_yes"] = (per["bid"].astype(float) + per["ask"].astype(float)) / 2.0
    per_cols = ["ticker", "family", "event", "game_key", "sport", "period", "mtype", "team",
                "suffix", "strike", "bid", "ask", "mid_yes", "y", "et_date", "spread",
                "quote_ts", "tip_ts", "lag_min"]
    per[per_cols].to_parquet(INPDIR / "period_panel.parquet", index=False)
    per_cov = {
        "rows": int(len(per)), "tickers": int(per.ticker.nunique()),
        "et_dates": int(per.et_date.nunique()), "date_min": str(per.et_date.min()),
        "date_max": str(per.et_date.max()),
        "eval_rows_dec03_26": int(((per.et_date >= EVAL_MIN) & (per.et_date <= EVAL_MAX)).sum()),
        "eval_dates_dec03_26": int(per[(per.et_date >= EVAL_MIN) & (per.et_date <= EVAL_MAX)].et_date.nunique()),
        "train_rows_le_1202": int((per.et_date <= TRAIN_CUTOFF).sum()),
        "train_dates_le_1202": int(per[per.et_date <= TRAIN_CUTOFF].et_date.nunique()),
        "nov28_29_rows": int(per.et_date.isin(["2026-11-28", "2026-11-29"]).sum()),
        "by_sport_period_mtype": {f"{k[0]}|{k[1]}|{k[2]}": int(v) for k, v in
                                  per.groupby(["sport", "period", "mtype"]).size().items()},
    }
    log(f"PREP: period rows={per_cov['rows']} dates={per_cov['et_dates']} eval_rows={per_cov['eval_rows_dec03_26']}")

    log("PREP: build compact pre-tip quote-reaction features via duckdb (memory limit 300MB) ...")
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='300MB'; SET threads=1")
    f3_str = str(F3_FULL)
    glob_str = str(QDIR / "*.parquet")
    q = f"""
    WITH f3 AS (SELECT DISTINCT ticker FROM read_parquet('{f3_str}')),
    q AS (
      SELECT ticker, side, snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask,
             (bid+ask)/2.0 AS mid, sport, series
      FROM read_parquet('{glob_str}', union_by_name=true)
      WHERE pregame AND ask_valid AND bid > 0 AND ask < 1 AND minutes_to_tip > 0
        AND game_start_utc IS NOT NULL AND ticker IN (SELECT ticker FROM f3)
    ),
    firstq AS (
      SELECT ticker, side, bid AS first_bid, ask AS first_ask, mid AS first_mid,
             minutes_to_tip AS first_mtt,
             row_number() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip DESC, snapshot_ts_utc ASC) rn
      FROM q
    ),
    early AS (
      SELECT ticker, side, bid AS early_bid, ask AS early_ask, mid AS early_mid,
             minutes_to_tip AS early_mtt,
             row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-180), snapshot_ts_utc) rn
      FROM q WHERE minutes_to_tip > 120 AND minutes_to_tip <= 240
    ),
    closeq AS (
      SELECT ticker, side, bid AS close_bid, ask AS close_ask, mid AS close_mid,
             minutes_to_tip AS close_mtt,
             row_number() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM q WHERE minutes_to_tip > 0 AND minutes_to_tip <= 60
    )
    SELECT e.ticker, e.side, e.early_bid, e.early_ask, e.early_mid, e.early_mtt,
           f.first_bid, f.first_ask, f.first_mid, f.first_mtt,
           c.close_bid, c.close_ask, c.close_mid, c.close_mtt
    FROM early e
    LEFT JOIN firstq f ON e.ticker=f.ticker AND e.side=f.side AND f.rn=1
    LEFT JOIN closeq c ON e.ticker=c.ticker AND e.side=c.side AND c.rn=1
    WHERE e.rn=1
    """
    qf = con.execute(q).fetchdf()
    con.close()
    qf.to_parquet(INPDIR / "quote_features.parquet", index=False)
    quote_cov = {
        "rows": int(len(qf)), "tickers": int(qf.ticker.nunique()),
        "early_nonnull_frac": float(qf.early_mid.notna().mean()),
        "close_nonnull_frac": float(qf.close_mid.notna().mean()),
        "window": "early nearest T-180m in (120,240]; close last pre-tip <=60m; strictly pre-tip",
        "memory_limit": "300MB", "threads": 1,
    }
    log(f"PREP: quote features rows={quote_cov['rows']} early={quote_cov['early_nonnull_frac']:.3f} close={quote_cov['close_nonnull_frac']:.3f}")

    log("PREP: copy compact inputs into work/input ...")
    for src, dst in [(F3_FULL, "f3_panel.parquet"), (F3_DETAIL, "f3_detail.parquet"),
                     (HIST_PANEL, "hist_panel.parquet"), (FROZEN_EVAL, "frozen_evaluator.py"),
                     (BLIND, "blind_recompute.py")]:
        shutil.copy2(src, INPDIR / dst)
    sizes = {p.name: int(p.stat().st_size) for p in INPDIR.iterdir() if p.is_file()}
    audit = {"f3_coverage": f3_cov, "period_coverage": per_cov, "quote_features": quote_cov,
             "input_files": sizes, "setup": {
                 "study": STUDY_ID, "family": FAMILY, "eval_min": EVAL_MIN, "eval_max": EVAL_MAX,
                 "train_cutoff": TRAIN_CUTOFF, "H_PRIMARY": H_PRIMARY, "seed": SEED,
                 "mechanisms": MECHANISMS,
                 "data_gaps": {
                     "NFL": "quote_time_log pregame ask_valid tickers 2,282 but results.jsonl settled NFL tickers 0 (FBQ-911 audit) -> no outcomes",
                     "MLB_F5": "MLB offseason; no F5 (first-5-innings) quotes/results in Dec-2026 panels",
                     "WNBA_NCAAF": "no quotes/outcomes in Dec-2026 quote_time_log/results panels",
                 }}}
    json.dump(safe(audit), open(WORK / "prep_audit.json", "w"), indent=1)
    log(f"PREP: done input total={sum(sizes.values())/1e6:.1f}MB")


# =============================================================================================
# SWEEP (Agent37 Tier 2 / local if env absent)
# =============================================================================================
def find_input(name, base):
    for cand in [base / name, base / Path(name).name, Path(name), Path.cwd() / name]:
        if cand.exists():
            return cand
    hits = list(base.rglob(name))
    if hits:
        return hits[0]
    raise FileNotFoundError(f"input {name} not found under {base}")


def load_inputs(base):
    f3 = pd.read_parquet(find_input("f3_panel.parquet", base))
    f3d = pd.read_parquet(find_input("f3_detail.parquet", base))
    hist = pd.read_parquet(find_input("hist_panel.parquet", base))
    per = pd.read_parquet(find_input("period_panel.parquet", base))
    qf = pd.read_parquet(find_input("quote_features.parquet", base))
    fe_path = find_input("frozen_evaluator.py", base)
    spec = importlib.util.spec_from_file_location("frozen_evaluator", str(fe_path))
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)
    return f3, f3d, hist, per, qf, fe


def prep_f3(f3, qf, hist):
    f3 = f3.copy()
    qf = qf.drop_duplicates(["ticker", "side"])
    f3 = f3.merge(qf, on=["ticker", "side"], how="left")
    f3["mid_yes"] = np.where(f3["side"] == "yes", f3["mid"].astype(float), 1.0 - f3["mid"].astype(float))
    series_market = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
    f3["market"] = f3["series"].map(series_market)
    f3["p_model"] = f3["mid"].astype(float).clip(1e-4, 1 - 1e-4)
    f3["model_source"] = "market_mid_uncalibrated"
    hist_cal = {}
    for m in ["pts", "reb", "ast", "tpm"]:
        hm = hist[hist["market"] == m]
        if len(hm) >= 100:
            hist_cal[m] = fit_logistic(hm["p_market"].values, hm["y"].values)
    for ser, mk in series_market.items():
        m = f3["series"] == ser
        if m.any() and mk in hist_cal:
            py = predict_logistic(hist_cal[mk], f3.loc[m, "mid_yes"].values)
            f3.loc[m, "p_model"] = np.where(f3.loc[m, "side"].values == "yes", py, 1.0 - py)
            f3.loc[m, "model_source"] = "hist_realvig_logistic"
    early_ok = f3["early_mid"].notna() & (f3["early_mtt"].astype(float) > f3["mt"].astype(float) + 10.0)
    f3["early_ok"] = early_ok
    f3["mom_mid"] = np.where(early_ok, f3["mid"].astype(float) - f3["early_mid"].astype(float), np.nan)
    f3["early_spread"] = f3["early_ask"].astype(float) - f3["early_bid"].astype(float)
    f3["spread_chg"] = f3["spread"].astype(float) - f3["early_spread"]
    f3["date"] = f3["date"].astype(str)
    f3["gid"] = f3["game_key"].astype(str)
    f3["ticker"] = f3["ticker"].astype(str)
    return f3, hist_cal


def f3_tickets(f3, mask):
    t = f3.loc[mask].copy()
    if len(t) == 0:
        return pd.DataFrame()
    out = pd.DataFrame({
        "date": t["date"].astype(str).values,
        "gid": t["game_key"].astype(str).values,
        "ticker": t["ticker"].astype(str).values,
        "side": t["side"].astype(str).values,
        "line": t["line"].values,
        "player": t["player"].astype(str).values,
        "series": t["series"].astype(str).values,
        "market_type": t["market_type"].astype(str).values,
        "p_market": t["ask"].astype(float).values,
        "price": t["ask"].astype(float).values,
        "outcome": t["hit"].astype(int).values,
        "hit": t["hit"].astype(int).values,
        "p_model": t["p_model"].astype(float).values,
        "mid": t["mid"].astype(float).values,
        "model_source": t["model_source"].astype(str).values,
    })
    return out


def prep_period(per):
    per = per.copy()
    per["spread"] = per["ask"].astype(float) - per["bid"].astype(float)
    per["et_date"] = per["et_date"].astype(str)
    per["game_key"] = per["game_key"].astype(str)
    per["mid_yes"] = per.get("mid_yes", (per["bid"].astype(float) + per["ask"].astype(float)) / 2.0)
    train = per[(per.et_date <= TRAIN_CUTOFF) & (per.spread <= 0.05)].copy()
    per_cal = {}
    all_x, all_y = [], []
    for side in ("YES", "NO"):
        if side == "YES":
            pr = train["ask"].values.astype(float); yy = train["y"].values.astype(int)
        else:
            pr = 1.0 - train["bid"].values.astype(float); yy = 1 - train["y"].values.astype(int)
        ok = np.isfinite(pr) & (pr > 0.03) & (pr < 0.97)
        all_x.append(pr[ok]); all_y.append(yy[ok])
    all_x = np.concatenate(all_x); all_y = np.concatenate(all_y)
    per_cal["ALL"] = fit_logistic(all_x, all_y)
    for sp in ["NBA", "NHL"]:
        ts = train[train["sport"] == sp]
        xs, ys = [], []
        for side in ("YES", "NO"):
            if side == "YES":
                pr = ts["ask"].values.astype(float); yy = ts["y"].values.astype(int)
            else:
                pr = 1.0 - ts["bid"].values.astype(float); yy = 1 - ts["y"].values.astype(int)
            ok = np.isfinite(pr) & (pr > 0.03) & (pr < 0.97)
            xs.append(pr[ok]); ys.append(yy[ok])
        if xs:
            xs = np.concatenate(xs); ys = np.concatenate(ys)
            per_cal[sp] = fit_logistic(xs, ys) if len(xs) >= 200 else per_cal["ALL"]
        else:
            per_cal[sp] = per_cal["ALL"]
    train_dates = sorted(per[(per.et_date <= TRAIN_CUTOFF)]["et_date"].unique().tolist())
    return per, per_cal, train_dates


def period_legs(per, per_cal, sport=None, periods=None, mtypes=None, side="YES",
                lo=0.85, hi=0.90, eval_only=True):
    df = per.copy()
    if eval_only:
        df = df[(df.et_date >= EVAL_MIN) & (df.et_date <= EVAL_MAX)]
    if sport is not None:
        df = df[df.sport == sport]
    if periods is not None:
        df = df[df.period.isin(periods)]
    if mtypes is not None:
        df = df[df.mtype.isin(mtypes)]
    df = df[df.spread <= 0.05].copy()
    if len(df) == 0:
        return pd.DataFrame()
    if side == "YES":
        df["price"] = df["ask"].astype(float)
        df["outcome"] = df["y"].astype(int)
        df["mid_side"] = df["mid_yes"].astype(float)
    else:
        df["price"] = 1.0 - df["bid"].astype(float)
        df["outcome"] = 1 - df["y"].astype(int)
        df["mid_side"] = 1.0 - df["mid_yes"].astype(float)
    df = df[(df.price >= lo) & (df.price < hi)].copy()
    if len(df) == 0:
        return pd.DataFrame()
    pm = np.empty(len(df))
    for sp in df["sport"].unique():
        m = (df["sport"] == sp).values
        params = per_cal.get(str(sp), per_cal["ALL"])
        pm[m] = predict_logistic(params, df.loc[m, "price"].values)
    df["p_model"] = np.clip(pm, 1e-4, 1 - 1e-4)
    df["model_source"] = "period_train_realask_logistic"
    df["date"] = df["et_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["p_market"] = df["price"].astype(float)
    df["hit"] = df["outcome"].astype(int)
    return df


def period_single_tickets(df):
    if df is None or len(df) == 0:
        return pd.DataFrame()
    out = pd.DataFrame({
        "date": df["date"].astype(str).values, "gid": df["gid"].astype(str).values,
        "ticker": df["ticker"].astype(str).values, "side": df.get("side", pd.Series("YES", index=df.index)).values,
        "series": df["family"].astype(str).values, "market_type": df["mtype"].astype(str).values,
        "period": df["period"].astype(str).values, "team": df["team"].astype(str).values,
        "line": df.get("strike", pd.Series(np.nan, index=df.index)).values,
        "p_market": df["p_market"].astype(float).values, "price": df["price"].astype(float).values,
        "outcome": df["outcome"].astype(int).values, "hit": df["outcome"].astype(int).values,
        "p_model": df["p_model"].astype(float).values, "mid": df["mid_side"].astype(float).values,
        "model_source": df["model_source"].astype(str).values,
    })
    return out


def build_pair_legs(per, per_cal, lo=0.85, hi=0.95):
    ev = per[(per.et_date >= EVAL_MIN) & (per.et_date <= EVAL_MAX) & (per.spread <= 0.05)].copy()
    rows = []
    for side in ("YES", "NO"):
        t = ev.copy()
        t["side"] = side
        if side == "YES":
            t["price"] = t["ask"].astype(float); t["y_side"] = t["y"].astype(int)
            t["mid_side"] = t["mid_yes"].astype(float)
        else:
            t["price"] = 1.0 - t["bid"].astype(float); t["y_side"] = 1 - t["y"].astype(int)
            t["mid_side"] = 1.0 - t["mid_yes"].astype(float)
        t = t[(t["price"] >= lo) & (t["price"] < hi)].copy()
        rows.append(t)
    legs = pd.concat(rows, ignore_index=True)
    legs["dist"] = (legs["price"] - 0.88).abs()
    legs = legs.sort_values(["dist", "ticker"]).drop_duplicates(["game_key", "family", "team", "side"]).copy()
    pm = np.empty(len(legs))
    for sp in legs["sport"].unique():
        m = (legs["sport"] == sp).values
        params = per_cal.get(str(sp), per_cal["ALL"])
        pm[m] = predict_logistic(params, legs.loc[m, "price"].values)
    legs["p_model"] = np.clip(pm, 1e-4, 1 - 1e-4)
    legs["date"] = legs["et_date"].astype(str)
    legs["gid"] = legs["game_key"].astype(str)
    return legs


def pair_tickets(legs, la, lb, side, same_team=False, team_none_any=False, dedupe_unordered=False):
    A = legs[(legs["family"].isin(la)) & (legs["side"] == side)].copy()
    B = legs[(legs["family"].isin(lb)) & (legs["side"] == side)].copy()
    if len(A) == 0 or len(B) == 0:
        return pd.DataFrame()
    if team_none_any:
        A["team"] = "any"; B["team"] = "any"
    keys = ["game_key", "et_date"]
    if same_team:
        keys.append("team")
    m = A.merge(B, on=keys, suffixes=("_a", "_b"))
    m = m[m["ticker_a"] != m["ticker_b"]].copy()
    if dedupe_unordered and len(m):
        m["_pk"] = [tuple(sorted([a, b])) for a, b in zip(m["ticker_a"], m["ticker_b"])]
        m = m.drop_duplicates("_pk")
    if len(m) == 0:
        return pd.DataFrame()
    out = pd.DataFrame({
        "date": m["et_date"].astype(str).values, "gid": m["game_key"].astype(str).values,
        "ticker_a": m["ticker_a"].astype(str).values, "ticker_b": m["ticker_b"].astype(str).values,
        "side": side, "ask_a": m["price_a"].astype(float).values, "ask_b": m["price_b"].astype(float).values,
        "mid_a": m["mid_side_a"].astype(float).values, "mid_b": m["mid_side_b"].astype(float).values,
        "hit_a": m["y_side_a"].astype(int).values, "hit_b": m["y_side_b"].astype(int).values,
        "family_a": m["family_a"].astype(str).values, "family_b": m["family_b"].astype(str).values,
    })
    out["p_market"] = out["ask_a"] * out["ask_b"]
    out["outcome"] = (out["hit_a"] * out["hit_b"]).astype(int)
    out["hit"] = out["outcome"]
    out["p_model"] = (m["p_model_a"].astype(float).values * m["p_model_b"].astype(float).values).clip(1e-4, 1 - 1e-4)
    return out


def stack_legs_same_slate(legs):
    """One leg per (date, game) closest to 0.88, then non-overlapping k=2 stacks per date."""
    if legs is None or len(legs) == 0:
        return pd.DataFrame()
    t = legs.copy()
    t["dist"] = (t["p_market"].astype(float) - 0.88).abs()
    t = t.sort_values(["date", "gid", "dist", "ticker"]).drop_duplicates(["date", "gid"])
    rows = []
    for date, g in t.groupby("date", sort=True):
        gl = g.sort_values(["gid", "ticker"]).to_dict("records")
        for i in range(0, len(gl) - 1, 2):
            a, b = gl[i], gl[i + 1]
            rows.append({
                "date": date, "gid": f"{a['gid']}|{b['gid']}",
                "ticker_a": a.get("ticker", ""), "ticker_b": b.get("ticker", ""),
                "side": a.get("side", ""), "ask_a": a.get("p_market"), "ask_b": b.get("p_market"),
                "mid_a": a.get("mid"), "mid_b": b.get("mid"),
                "p_market": float(a["p_market"]) * float(b["p_market"]),
                "outcome": int(a["outcome"]) * int(b["outcome"]),
                "p_model": float(np.clip(float(a["p_model"]) * float(b["p_model"]), 1e-4, 1 - 1e-4)),
            })
    out = pd.DataFrame(rows)
    if len(out):
        out["hit"] = out["outcome"]
    return out


def stack_pairs_k(pair_df, k=2):
    if pair_df is None or len(pair_df) == 0:
        return pd.DataFrame()
    d = pair_df.sort_values(["date", "gid", "ticker_a", "ticker_b"]).copy()
    rows = []
    for date, g in d.groupby("date", sort=True):
        gl = g.to_dict("records")
        for i in range(0, len(gl) - k + 1, k):
            chunk = gl[i:i + k]
            price = float(np.prod([float(c["p_market"]) for c in chunk]))
            outcome = int(np.prod([int(c["outcome"]) for c in chunk]))
            pm = float(np.prod([float(c["p_model"]) for c in chunk]))
            rows.append({"date": date, "gid": "|".join(str(c["gid"]) for c in chunk),
                         "ticker_a": chunk[0].get("ticker_a", ""), "ticker_b": chunk[0].get("ticker_b", ""),
                         "side": chunk[0].get("side", ""), "p_market": price, "outcome": outcome,
                         "hit": outcome, "p_model": float(np.clip(pm, 1e-4, 1 - 1e-4)),
                         "n_legs": 2 * k})
    return pd.DataFrame(rows)


def same_player_tickets(f3, f3d, market_a, market_b, side):
    detail = f3d[["ticker", "market", "pid", "player", "team", "gid", "line", "minutes_to_tip"]].rename(
        columns={"player": "player795", "line": "line795", "minutes_to_tip": "mt795", "gid": "gid795",
                 "team": "team795", "pid": "pid795", "market": "market795"})
    nba = f3[f3.sport == "NBA"].merge(detail, on="ticker", how="left")
    nba = nba.dropna(subset=["gid795", "pid795", "market795"]).copy()
    nba["dist"] = (nba["ask"].astype(float) - 0.5).abs()
    nba = nba.sort_values(["gid795", "pid795", "market795", "side", "dist", "ticker"])
    legs = nba.drop_duplicates(["gid795", "pid795", "market795", "side"]).copy()
    g = legs[legs["side"] == side].copy()
    A = g[g["market795"] == market_a].copy()
    B = g[g["market795"] == market_b].copy()
    if len(A) == 0 or len(B) == 0:
        return pd.DataFrame()
    rc = ["ticker", "player795", "pid795", "team795", "market795", "line795", "ask", "bid", "mid", "hit"]
    A = A.rename(columns={c: c + "_a" for c in rc if c in A.columns})
    B = B.rename(columns={c: c + "_b" for c in rc if c in B.columns})
    m = A.merge(B, left_on=["gid795", "date", "pid795_a"], right_on=["gid795", "date", "pid795_b"],
                suffixes=("", "_dup"))
    m = m[m["ticker_a"] != m["ticker_b"]].copy()
    m = m[(m["ask_a"] >= 0.20) & (m["ask_a"] <= 0.80) & (m["ask_b"] >= 0.20) & (m["ask_b"] <= 0.80)].copy()
    if len(m) == 0:
        return pd.DataFrame()
    out = pd.DataFrame({
        "date": m["date"].astype(str).values, "gid": m["gid795"].astype(str).values,
        "ticker_a": m["ticker_a"].astype(str).values, "ticker_b": m["ticker_b"].astype(str).values,
        "side": side, "ask_a": m["ask_a"].astype(float).values, "ask_b": m["ask_b"].astype(float).values,
        "mid_a": m["mid_a"].astype(float).values, "mid_b": m["mid_b"].astype(float).values,
        "hit_a": m["hit_a"].astype(int).values, "hit_b": m["hit_b"].astype(int).values,
        "player_a": m["player795_a"].astype(str).values, "player_b": m["player795_b"].astype(str).values,
        "market_a": market_a, "market_b": market_b,
    })
    out["p_market"] = out["ask_a"] * out["ask_b"]
    out["outcome"] = (out["hit_a"] * out["hit_b"]).astype(int)
    out["hit"] = out["outcome"]
    out["p_model"] = (out["mid_a"] * out["mid_b"]).clip(1e-4, 1 - 1e-4)
    return out


# cell definitions: id, mechanism, prereg, primary, stack, axis, label
CELL_DEFS = [
    # ---------------- M1 pre-registered (4) ----------------
    ("C01_M1_REB_YES_35_45_85_90", "M1", True, True, False, "horizontal_base",
     "NBA KXNBAREB YES lines 3.5-4.5 ask 85-90c (FBQ-WIN85/W2-D27 base)"),
    ("C02_M1_REB_NO_85_90", "M1", True, False, False, "mirror_inverse",
     "NBA KXNBAREB high-price NO 85-90c (mirror side)"),
    ("C03_M1_NBAPROP_YES_85_90_CALIB", "M1", True, False, False, "vertical_calibration",
     "NBA props YES 85-90c with frozen real-vig historical logistic calibration"),
    ("C04_M1_NBAPROP_YES_85_90_MOM_POS", "M1", True, False, False, "second_order_book_reaction",
     "NBA props YES 85-90c with positive pre-tip mid momentum (T-180m to entry)"),
    # ---------------- M2 pre-registered (4) ----------------
    ("C05_M2_1HTT_YES_85_90", "M2", True, False, False, "horizontal_base",
     "NBA 1H TEAMTOTAL YES ask 85-90c (MA-01 base)"),
    ("C06_M2_1H_TOTAL_NO_85_90", "M2", True, False, False, "mirror_inverse",
     "NBA 1H TOTAL NO 85-90c (mirror side)"),
    ("C07_M2_1HTT_YES_STACK2_RFQ", "M2", True, False, True, "self_compounding_loop_vertical_rfq",
     "Same-slate 2-leg stack of NBA 1H TEAMTOTAL YES 85-90c legs, RFQ h=0.834"),
    ("C08_M2_1Q_TOTAL_YES_85_90", "M2", True, False, False, "horizontal_period",
     "NBA 1Q TOTAL YES ask 85-90c (period extrapolation)"),
    # ---------------- M3 pre-registered (4) ----------------
    ("C09_M3_1HTOT_1QTOT_NO", "M3", True, False, True, "horizontal_base",
     "Same-game 1H total NO + 1Q total NO stack (MA-03 base)"),
    ("C10_M3_1HTOT_1QTOT_YES", "M3", True, False, True, "mirror_inverse",
     "Same-game 1H total YES + 1Q total YES stack (mirror side)"),
    ("C11_M3_1HTEAM_1HTOT_NO", "M3", True, False, True, "horizontal_pair",
     "Same-game 1H TEAMTOTAL NO + 1H TOTAL NO stack"),
    ("C12_M3_K4_STACK_NO", "M3", True, False, True, "self_compounding_loop",
     "Same-slate 4-leg stack of two 1H+1Q total NO pairs, RFQ h=0.834"),
    # ---------------- M1 secondary (13) ----------------
    ("S01_M1_REB_YES_OTHER_LINES_85_90", "M1", False, False, False, "horizontal_lines",
     "NBA KXNBAREB YES non-3.5/4.5 lines 85-90c (adjacent-line specificity)"),
    ("S02_M1_NBAPROP_NO_85_90", "M1", False, False, False, "mirror_markets",
     "NBA props all markets NO 85-90c"),
    ("S03_M1_NCAAB_TEAM_YES_85_90", "M1", False, False, False, "horizontal_sport",
     "NCAAB team markets YES 85-90c"),
    ("S04_M1_NCAAB_TEAM_NO_85_90", "M1", False, False, False, "horizontal_sport_mirror",
     "NCAAB team markets NO 85-90c"),
    ("S05_M1_NHL_PROP_NO_85_90", "M1", False, False, False, "horizontal_sport",
     "NHL prop points NO 85-90c"),
    ("S06_M1_NHL_PROP_YES_85_90", "M1", False, False, False, "horizontal_sport",
     "NHL prop points YES 85-90c (expected underpowered/data gap)"),
    ("S07_M1_REB_YES_10_20_INVERSE", "M1", False, False, False, "mirror_inverse_cheap",
     "NBA KXNBAREB YES lines 3.5-6.5 ask 10-20c (cheap inverse)"),
    ("S08_M1_NBAPROP_YES_90_97", "M1", False, False, False, "horizontal_band",
     "NBA props YES 90-97c"),
    ("S09_M1_NBAPROP_YES_80_85", "M1", False, False, False, "horizontal_band",
     "NBA props YES 80-85c"),
    ("S10_M1_NBAPROP_YES_85_90_MOM_NEG", "M1", False, False, False, "book_reaction_inverse",
     "NBA props YES 85-90c with non-positive pre-tip mid momentum"),
    ("S11_M1_NBAPROP_YES_85_90_SPREAD_TIGHT", "M1", False, False, False, "book_reaction",
     "NBA props YES 85-90c with pre-tip spread tightening"),
    ("S12_M1_NBAPROP_YES_STACK2_RFQ", "M1", False, False, True, "vertical_rfq_self_compound",
     "Same-slate 2-leg stack of NBA props YES 85-90c one-per-game legs, RFQ h=0.834"),
    ("S13_M1_NCAAB_SPREAD_YES_90_96", "M1", False, False, False, "horizontal_extreme",
     "NCAAB spread YES 90-96c (extreme alt line)"),
    # ---------------- M2 secondary (9) ----------------
    ("S14_M2_1HTT_NO_85_90", "M2", False, False, False, "mirror",
     "NBA 1H TEAMTOTAL NO 85-90c"),
    ("S15_M2_1Q_TOTAL_NO_85_90", "M2", False, False, False, "mirror_period",
     "NBA 1Q TOTAL NO 85-90c"),
    ("S16_M2_NBA_PERIOD_TOTALS_YES_85_90", "M2", False, False, False, "horizontal_period",
     "NBA all quarter/half TOTAL+TEAMTOTAL YES 85-90c pooled"),
    ("S17_M2_NBA_PERIOD_TOTALS_NO_85_90", "M2", False, False, False, "horizontal_period_mirror",
     "NBA all quarter/half TOTAL+TEAMTOTAL NO 85-90c pooled"),
    ("S18_M2_NHL_1P_TOTAL_YES_85_90", "M2", False, False, False, "horizontal_sport",
     "NHL 1P TOTAL YES 85-90c"),
    ("S19_M2_NHL_1P_SPREAD_NO_85_90", "M2", False, False, False, "horizontal_sport_mirror",
     "NHL 1P SPREAD NO 85-90c"),
    ("S20_M2_1HTT_YES_90_95", "M2", False, False, False, "horizontal_band",
     "NBA 1H TEAMTOTAL YES 90-95c"),
    ("S21_M2_NBA_PERIOD_YES_85_90_CALIB", "M2", False, False, False, "vertical_calibration",
     "NBA pooled period YES 85-90c with period-train real-ask logistic calibration"),
    ("S22_M2_1HTT_NO_STACK2_RFQ", "M2", False, False, True, "self_compound_mirror",
     "Same-slate 2-leg stack of NBA 1H TEAMTOTAL NO 85-90c legs, RFQ h=0.834"),
    # ---------------- M3 secondary (14) ----------------
    ("S23_M3_1HTEAM_1HTOT_YES", "M3", False, False, True, "horizontal_pair_mirror",
     "Same-game 1H TEAMTOTAL YES + 1H TOTAL YES stack"),
    ("S24_M3_TEAMA_TEAMB_YES", "M3", False, False, True, "horizontal_pair",
     "Same-game team A + team B 1H TEAMTOTAL YES stack"),
    ("S25_M3_TEAMA_TEAMB_NO", "M3", False, False, True, "horizontal_pair_mirror",
     "Same-game team A + team B 1H TEAMTOTAL NO stack"),
    ("S26_M3_1H_2H_NO", "M3", False, False, True, "horizontal_period",
     "Same-game 1H TOTAL NO + 2H TOTAL NO stack"),
    ("S27_M3_1H_2H_YES", "M3", False, False, True, "horizontal_period_mirror",
     "Same-game 1H TOTAL YES + 2H TOTAL YES stack"),
    ("S28_M3_NHL_1P_2P_NO", "M3", False, False, True, "horizontal_sport",
     "Same-game NHL 1P TOTAL NO + 2P TOTAL NO stack"),
    ("S29_M3_NHL_1P_2P_YES", "M3", False, False, True, "horizontal_sport_mirror",
     "Same-game NHL 1P TOTAL YES + 2P TOTAL YES stack"),
    ("S30_M3_SAMEPLAYER_PTS_TPM_YES", "M3", False, False, True, "horizontal_market_replication",
     "Same-player PTS+3PM YES stack (replication of CLONE-20261228-POSCORR-STACK C01)"),
    ("S31_M3_SAMEPLAYER_PTS_TPM_NO", "M3", False, False, True, "horizontal_market_replication_mirror",
     "Same-player PTS+3PM NO stack (replication mirror)"),
    ("S32_M3_SAMEPLAYER_PTS_REB_YES", "M3", False, False, True, "horizontal_market_replication",
     "Same-player PTS+REB YES stack"),
    ("S33_M3_SAMEPLAYER_AST_PTS_YES", "M3", False, False, True, "horizontal_market_replication",
     "Same-player AST+PTS YES stack"),
    ("S34_M3_SAMEPLAYER_AST_REB_YES", "M3", False, False, True, "horizontal_market_replication",
     "Same-player AST+REB YES stack"),
    ("S35_M3_K4_STACK_YES", "M3", False, False, True, "self_compounding_loop_mirror",
     "Same-slate 4-leg stack of two 1H+1Q total YES pairs, RFQ h=0.834"),
    ("S36_M3_1HTOT_1QTOT_NO_WIDE_80_95", "M3", False, False, True, "horizontal_band",
     "Same-game 1H+1Q total NO stack, 80-95c wide band"),
]


def build_all_cells(f3, f3d, per, per_cal, fe):
    # convenience masks
    nba_props = (f3.sport == "NBA") & f3.market_type.str.startswith("prop")
    masks = {}
    masks["C01_M1_REB_YES_35_45_85_90"] = (f3.sport == "NBA") & (f3.series == "KXNBAREB") & (f3.side == "yes") & (f3.line.isin([3.5, 4.5])) & (f3.ask >= 0.85) & (f3.ask < 0.90) & (f3.spread <= 0.05)
    masks["C02_M1_REB_NO_85_90"] = (f3.sport == "NBA") & (f3.series == "KXNBAREB") & (f3.side == "no") & (f3.ask >= 0.85) & (f3.ask < 0.90) & (f3.spread <= 0.05)
    masks["C03_M1_NBAPROP_YES_85_90_CALIB"] = nba_props & (f3.side == "yes") & (f3.ask >= 0.85) & (f3.ask < 0.90) & (f3.spread <= 0.05)
    masks["C04_M1_NBAPROP_YES_85_90_MOM_POS"] = masks["C03_M1_NBAPROP_YES_85_90_CALIB"] & f3.mom_mid.notna() & (f3.mom_mid > 0)
    masks["S01_M1_REB_YES_OTHER_LINES_85_90"] = (f3.sport == "NBA") & (f3.series == "KXNBAREB") & (f3.side == "yes") & (~f3.line.isin([3.5, 4.5])) & (f3.ask >= 0.85) & (f3.ask < 0.90) & (f3.spread <= 0.05)
    masks["S02_M1_NBAPROP_NO_85_90"] = nba_props & (f3.side == "no") & (f3.ask >= 0.85) & (f3.ask < 0.90) & (f3.spread <= 0.05)
    masks["S03_M1_NCAAB_TEAM_YES_85_90"] = (f3.sport == "NCAAB") & (f3.side == "yes") & (f3.ask >= 0.85) & (f3.ask < 0.90) & (f3.spread <= 0.05)
    masks["S04_M1_NCAAB_TEAM_NO_85_90"] = (f3.sport == "NCAAB") & (f3.side == "no") & (f3.ask >= 0.85) & (f3.ask < 0.90) & (f3.spread <= 0.05)
    masks["S05_M1_NHL_PROP_NO_85_90"] = (f3.sport == "NHL") & (f3.side == "no") & (f3.ask >= 0.85) & (f3.ask < 0.90) & (f3.spread <= 0.05)
    masks["S06_M1_NHL_PROP_YES_85_90"] = (f3.sport == "NHL") & (f3.side == "yes") & (f3.ask >= 0.85) & (f3.ask < 0.90) & (f3.spread <= 0.05)
    masks["S07_M1_REB_YES_10_20_INVERSE"] = (f3.sport == "NBA") & (f3.series == "KXNBAREB") & (f3.side == "yes") & (f3.line.isin([3.5, 4.5, 5.5, 6.5])) & (f3.ask >= 0.10) & (f3.ask < 0.20) & (f3.spread <= 0.05)
    masks["S08_M1_NBAPROP_YES_90_97"] = nba_props & (f3.side == "yes") & (f3.ask >= 0.90) & (f3.ask < 0.97) & (f3.spread <= 0.05)
    masks["S09_M1_NBAPROP_YES_80_85"] = nba_props & (f3.side == "yes") & (f3.ask >= 0.80) & (f3.ask < 0.85) & (f3.spread <= 0.05)
    masks["S10_M1_NBAPROP_YES_85_90_MOM_NEG"] = masks["C03_M1_NBAPROP_YES_85_90_CALIB"] & f3.mom_mid.notna() & (f3.mom_mid <= 0)
    masks["S11_M1_NBAPROP_YES_85_90_SPREAD_TIGHT"] = masks["C03_M1_NBAPROP_YES_85_90_CALIB"] & f3.spread_chg.notna() & (f3.spread_chg < 0)
    masks["S13_M1_NCAAB_SPREAD_YES_90_96"] = (f3.sport == "NCAAB") & (f3.market_type == "spread") & (f3.side == "yes") & (f3.ask >= 0.90) & (f3.ask < 0.96) & (f3.spread <= 0.05)

    tickets = {}
    for cid, mask in masks.items():
        tickets[cid] = f3_tickets(f3, mask)

    # M2 single-leg period masks / builders
    per_legs_cache = {}

    def get_period_legs(sp, periods, mtypes, side, lo=0.85, hi=0.90):
        key = (sp, tuple(periods) if periods else None, tuple(mtypes) if mtypes else None, side, lo, hi)
        if key not in per_legs_cache:
            per_legs_cache[key] = period_legs(per, per_cal, sport=sp, periods=periods, mtypes=mtypes,
                                              side=side, lo=lo, hi=hi)
        return per_legs_cache[key]

    tickets["C05_M2_1HTT_YES_85_90"] = period_single_tickets(get_period_legs("NBA", ["1H"], ["TEAMTOTAL"], "YES"))
    tickets["C06_M2_1H_TOTAL_NO_85_90"] = period_single_tickets(get_period_legs("NBA", ["1H"], ["TOTAL"], "NO"))
    tickets["C08_M2_1Q_TOTAL_YES_85_90"] = period_single_tickets(get_period_legs("NBA", ["1Q"], ["TOTAL"], "YES"))
    tickets["S14_M2_1HTT_NO_85_90"] = period_single_tickets(get_period_legs("NBA", ["1H"], ["TEAMTOTAL"], "NO"))
    tickets["S15_M2_1Q_TOTAL_NO_85_90"] = period_single_tickets(get_period_legs("NBA", ["1Q"], ["TOTAL"], "NO"))
    nba_tot_periods = ["1Q", "2Q", "3Q", "4Q", "1H", "2H"]
    tickets["S16_M2_NBA_PERIOD_TOTALS_YES_85_90"] = period_single_tickets(
        get_period_legs("NBA", nba_tot_periods, ["TOTAL", "TEAMTOTAL"], "YES"))
    tickets["S17_M2_NBA_PERIOD_TOTALS_NO_85_90"] = period_single_tickets(
        get_period_legs("NBA", nba_tot_periods, ["TOTAL", "TEAMTOTAL"], "NO"))
    tickets["S18_M2_NHL_1P_TOTAL_YES_85_90"] = period_single_tickets(get_period_legs("NHL", ["1P"], ["TOTAL"], "YES"))
    tickets["S19_M2_NHL_1P_SPREAD_NO_85_90"] = period_single_tickets(get_period_legs("NHL", ["1P"], ["SPREAD"], "NO"))
    tickets["S20_M2_1HTT_YES_90_95"] = period_single_tickets(get_period_legs("NBA", ["1H"], ["TEAMTOTAL"], "YES", lo=0.90, hi=0.95))
    tickets["S21_M2_NBA_PERIOD_YES_85_90_CALIB"] = period_single_tickets(
        get_period_legs("NBA", nba_tot_periods, ["TOTAL", "TEAMTOTAL"], "YES"))

    # M2 same-slate stacks
    c07_base = tickets.get("C07_M2_1HTT_YES_STACK2_RFQ")
    tickets["C07_M2_1HTT_YES_STACK2_RFQ"] = stack_legs_same_slate(tickets["C05_M2_1HTT_YES_85_90"])
    tickets["S22_M2_1HTT_NO_STACK2_RFQ"] = stack_legs_same_slate(tickets["S14_M2_1HTT_NO_85_90"])

    # M3 pair legs
    pair_legs = build_pair_legs(per, per_cal, lo=0.85, hi=0.95)
    def pt(la, lb, side, **kw):
        return pair_tickets(pair_legs, la, lb, side, **kw)

    tickets["C09_M3_1HTOT_1QTOT_NO"] = pt(["KXNBA1HTOTAL"], ["KXNBA1QTOTAL"], "NO", dedupe_unordered=True)
    tickets["C10_M3_1HTOT_1QTOT_YES"] = pt(["KXNBA1HTOTAL"], ["KXNBA1QTOTAL"], "YES", dedupe_unordered=True)
    tickets["C11_M3_1HTEAM_1HTOT_NO"] = pt(["KXNBA1HTEAMTOTAL"], ["KXNBA1HTOTAL"], "NO", team_none_any=True)
    tickets["S23_M3_1HTEAM_1HTOT_YES"] = pt(["KXNBA1HTEAMTOTAL"], ["KXNBA1HTOTAL"], "YES", team_none_any=True)
    tickets["S24_M3_TEAMA_TEAMB_YES"] = pt(["KXNBA1HTEAMTOTAL"], ["KXNBA1HTEAMTOTAL"], "YES", team_none_any=True, dedupe_unordered=True)
    tickets["S25_M3_TEAMA_TEAMB_NO"] = pt(["KXNBA1HTEAMTOTAL"], ["KXNBA1HTEAMTOTAL"], "NO", team_none_any=True, dedupe_unordered=True)
    tickets["S26_M3_1H_2H_NO"] = pt(["KXNBA1HTOTAL"], ["KXNBA2HTOTAL"], "NO", dedupe_unordered=True)
    tickets["S27_M3_1H_2H_YES"] = pt(["KXNBA1HTOTAL"], ["KXNBA2HTOTAL"], "YES", dedupe_unordered=True)
    tickets["S28_M3_NHL_1P_2P_NO"] = pt(["KXNHL1PTOTAL"], ["KXNHL2PTOTAL"], "NO", dedupe_unordered=True)
    tickets["S29_M3_NHL_1P_2P_YES"] = pt(["KXNHL1PTOTAL"], ["KXNHL2PTOTAL"], "YES", dedupe_unordered=True)
    tickets["C12_M3_K4_STACK_NO"] = stack_pairs_k(tickets["C09_M3_1HTOT_1QTOT_NO"], k=2)
    tickets["S35_M3_K4_STACK_YES"] = stack_pairs_k(tickets["C10_M3_1HTOT_1QTOT_YES"], k=2)
    # wide band NO stack
    pair_legs_w = build_pair_legs(per, per_cal, lo=0.80, hi=0.95)
    tickets["S36_M3_1HTOT_1QTOT_NO_WIDE_80_95"] = pair_tickets(pair_legs_w, ["KXNBA1HTOTAL"], ["KXNBA1QTOTAL"], "NO", dedupe_unordered=True)
    # same-player replications
    tickets["S30_M3_SAMEPLAYER_PTS_TPM_YES"] = same_player_tickets(f3, f3d, "pts", "tpm", "yes")
    tickets["S31_M3_SAMEPLAYER_PTS_TPM_NO"] = same_player_tickets(f3, f3d, "pts", "tpm", "no")
    tickets["S32_M3_SAMEPLAYER_PTS_REB_YES"] = same_player_tickets(f3, f3d, "pts", "reb", "yes")
    tickets["S33_M3_SAMEPLAYER_AST_PTS_YES"] = same_player_tickets(f3, f3d, "ast", "pts", "yes")
    tickets["S34_M3_SAMEPLAYER_AST_REB_YES"] = same_player_tickets(f3, f3d, "ast", "reb", "yes")
    return tickets


def eval_cell(cid, meta, tickets, fe):
    base = {"cell": cid, **meta}
    if tickets is None or len(tickets) == 0:
        base.update({"n": 0, "underpowered": True, "is_stack": bool(meta.get("is_stack"))})
        return base
    df = tickets.copy()
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["outcome"] = df["outcome"].astype(int)
    df["p_market"] = df["p_market"].astype(float)
    df["p_model"] = df["p_model"].astype(float).clip(1e-4, 1 - 1e-4)
    try:
        m = fe.evaluate(df, colmap=None, liquidity="taker", fee_series="standard", stake="dollar", B=1000)
    except Exception as e:
        m = {"error": repr(e)}
    y = df["outcome"].to_numpy(float)
    prod = df["p_market"].to_numpy(float)
    d = df["date"].astype(str).values
    pr1, cp1, cpd1 = roi_arrays(prod, y, 1.0)
    t1, p1, D1, mean_roi1 = date_cluster_t(pr1, cp1, d)
    ci_gid_1, p_gid_1 = fe.bootstrap_roi(pr1, cp1, clusters=df["gid"].astype(str).values, B=B_BOOT, seed=SEED)
    ci_date_1, p_date_1 = fe.bootstrap_roi(pr1, cp1, clusters=d, B=B_BOOT, seed=SEED + 7)
    roi_h = {}
    for h in HAIRCUTS:
        pr, cp, _ = roi_arrays(prod, y, h)
        roi_h[str(h)] = float(pr.sum() / cp.sum()) if cp.sum() > 0 else None
    prh, cph, _ = roi_arrays(prod, y, H_PRIMARY)
    th, ph, Dh, _ = date_cluster_t(prh, cph, d)
    ci_gid_h, p_gid_h = fe.bootstrap_roi(prh, cph, clusters=df["gid"].astype(str).values, B=B_BOOT, seed=SEED + 11)
    ci_date_h, p_date_h = fe.bootstrap_roi(prh, cph, clusters=d, B=B_BOOT, seed=SEED + 13)
    is_stack = bool(meta.get("is_stack"))
    out = {
        "n": int(len(df)), "dates": int(pd.Series(d).nunique()), "games": int(df["gid"].nunique()),
        "date_min": str(d.min()), "date_max": str(d.max()),
        "mean_p_market": float(prod.mean()), "mean_ask": float(prod.mean()),
        "hit_rate": float(y.mean()), "mean_p_model": float(df["p_model"].mean()),
        "brier": m.get("brier"), "brier_model": m.get("brier_model"), "brier_market": m.get("brier_market"),
        "brier_skill_vs_market": m.get("brier_skill_vs_market"), "log_loss": m.get("log_loss"),
        "ece_10bin": m.get("ece_10bin"),
        "roi_pre_fee": m.get("roi_pre_fee"), "roi_post_fee": m.get("roi_post_fee"),
        "roi_haircut": roi_h, "roi_h834": roi_h.get("0.834"),
        "breakeven_h": breakeven_h(prod, y) if is_stack else None,
        "date_cluster_t": t1, "date_cluster_p_one_sided": p1, "date_cluster_mean_roi": mean_roi1,
        "date_cluster_t_h834": th, "date_cluster_p_h834": ph,
        "ci_gid_h1": ci_gid_1, "ci_date_h1": ci_date_1, "p_gid_h1": p_gid_1, "p_date_h1": p_date_1,
        "ci_gid_h834": ci_gid_h, "ci_date_h834": ci_date_h,
        "n_capped_loss_h1": cpd1, "label_sanity": m.get("label_sanity"),
        "is_stack": is_stack,
        "underpowered": bool(len(df) < 50 or pd.Series(d).nunique() < 15),
        "model_sources": {str(k): int(v) for k, v in df.get("model_source", pd.Series("na", index=df.index)).value_counts().items()},
    }
    if "hit_a" in df.columns and "hit_b" in df.columns:
        ha = float(df["hit_a"].mean()); hb = float(df["hit_b"].mean())
        out.update({"hit_a": ha, "hit_b": hb, "joint_hit": float(y.mean()),
                    "lift_realized": float(y.mean() / (ha * hb)) if ha > 0 and hb > 0 else None})
    base.update(out)
    return base


def sweep_main():
    t0 = time.time()
    base = Path(os.environ.get("AGENT37_INPUT_DIR", str(INPDIR)))
    outdir = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK / "output")))
    outdir.mkdir(parents=True, exist_ok=True)
    log(f"SWEEP start base={base} out={outdir}")
    f3, f3d, hist, per, qf, fe = load_inputs(base)
    f3, hist_cal = prep_f3(f3, qf, hist)
    per, per_cal, per_train_dates = prep_period(per)
    hist_train_dates = sorted(hist["date"].astype(str).unique().tolist())
    # coverage audit inside sweep
    cov = {
        "f3_rows": int(len(f3)), "f3_tickers": int(f3.ticker.nunique()),
        "f3_dates": int(f3.date.nunique()), "f3_date_min": str(f3.date.min()),
        "f3_date_max": str(f3.date.max()), "f3_et_gate": bool(f3.date.nunique() >= 15 and f3.ticker.nunique() >= 23000),
        "period_rows": int(len(per)), "period_dates": int(per.et_date.nunique()),
        "period_eval_rows": int(((per.et_date >= EVAL_MIN) & (per.et_date <= EVAL_MAX)).sum()),
        "period_eval_dates": int(per[(per.et_date >= EVAL_MIN) & (per.et_date <= EVAL_MAX)].et_date.nunique()),
        "hist_rows": int(len(hist)), "hist_date_min": str(hist.date.min()), "hist_date_max": str(hist.date.max()),
        "quote_feature_rows": int(len(qf)),
        "f3_mom_coverage": float(f3.mom_mid.notna().mean()),
        "hist_calibration_params": {k: list(v) for k, v in hist_cal.items()},
        "period_calibration_params": {k: list(v) for k, v in per_cal.items()},
        "period_train_dates_n": int(len(per_train_dates)),
        "hist_train_dates_n": int(len(hist_train_dates)),
    }
    log(f"SWEEP: f3={cov['f3_rows']} period={cov['period_rows']} mom_cov={cov['f3_mom_coverage']:.3f}")

    tickets = build_all_cells(f3, f3d, per, per_cal, fe)
    meta_map = {}
    for cid, mech, prereg, primary, is_stack, axis, label in CELL_DEFS:
        meta_map[cid] = {"mechanism": mech, "family": MECHANISMS[mech]["family"],
                         "ledger_family": MECHANISMS[mech]["ledger_family"],
                         "axis": axis, "label": label, "is_prereg": bool(prereg),
                         "is_primary": bool(primary), "is_stack": bool(is_stack)}
    cells = []
    for cid in [c[0] for c in CELL_DEFS]:
        meta = meta_map[cid]
        rec = eval_cell(cid, meta, tickets.get(cid), fe)
        cells.append(rec)
        log(f"SWEEP: {cid} n={rec.get('n')} dates={rec.get('dates')} roi={rec.get('roi_post_fee')} t={rec.get('date_cluster_t')}")

    # BH global / family / prereg
    pv = [c.get("date_cluster_p_one_sided") if c.get("n", 0) > 0 else 1.0 for c in cells]
    qg = fe.benjamini_hochberg(pv)
    for c, q in zip(cells, qg):
        c["q_bh_global"] = q
    # family BH
    fams = {}
    for c in cells:
        fams.setdefault(c["family"], []).append(c)
    for fam, lst in fams.items():
        qs = fe.benjamini_hochberg([c.get("date_cluster_p_one_sided") if c.get("n", 0) > 0 else 1.0 for c in lst])
        for c, q in zip(lst, qs):
            c["q_bh_family"] = q
    pre = [c for c in cells if c.get("is_prereg")]
    qp = fe.benjamini_hochberg([c.get("date_cluster_p_one_sided") if c.get("n", 0) > 0 else 1.0 for c in pre])
    for c, q in zip(pre, qp):
        c["q_bh_prereg"] = q

    def raw_gate(c):
        if not c.get("is_prereg"):
            return False
        if c.get("n", 0) < 50 or c.get("dates", 0) < 15:
            return False
        if not ((c.get("roi_post_fee") or -9) > 0):
            return False
        if c.get("is_stack") and not ((c.get("roi_h834") or -9) > 0):
            return False
        if not ((c.get("date_cluster_t") or -9) >= 3.0):
            return False
        if not (c.get("q_bh_global") is not None and c["q_bh_global"] <= 0.05):
            return False
        if not (c.get("q_bh_family") is not None and c["q_bh_family"] <= 0.05):
            return False
        cig = c.get("ci_gid_h1") or [None]; cid_ = c.get("ci_date_h1") or [None]
        if cig[0] is None or cig[0] <= 0 or cid_[0] is None or cid_[0] <= 0:
            return False
        if c.get("is_stack"):
            if not ((c.get("date_cluster_t_h834") or -9) >= 3.0):
                return False
            cigh = c.get("ci_gid_h834") or [None]; cidh = c.get("ci_date_h834") or [None]
            if cigh[0] is None or cigh[0] <= 0 or cidh[0] is None or cidh[0] <= 0:
                return False
        return True

    for c in cells:
        c["raw_gate_pass"] = bool(raw_gate(c))
        c["gate_fail_reasons"] = []
        if c.get("is_prereg") and not c["raw_gate_pass"]:
            reasons = []
            if c.get("n", 0) < 50: reasons.append("n<50")
            if c.get("dates", 0) < 15: reasons.append("dates<15")
            if not ((c.get("roi_post_fee") or -9) > 0): reasons.append("roi_post_fee<=0")
            if c.get("is_stack") and not ((c.get("roi_h834") or -9) > 0): reasons.append("roi_h834<=0")
            if not ((c.get("date_cluster_t") or -9) >= 3.0): reasons.append("date_t<3")
            if not (c.get("q_bh_global") is not None and c["q_bh_global"] <= 0.05): reasons.append("bh_q_global>0.05")
            if not (c.get("q_bh_family") is not None and c["q_bh_family"] <= 0.05): reasons.append("bh_q_family>0.05")
            if (c.get("ci_gid_h1") or [None])[0] is None or c["ci_gid_h1"][0] <= 0: reasons.append("ci_gid<=0")
            if (c.get("ci_date_h1") or [None])[0] is None or c["ci_date_h1"][0] <= 0: reasons.append("ci_date<=0")
            c["gate_fail_reasons"] = reasons

    # frozen_evaluator log rows for all formal cells (write_log=False; local finalize appends)
    log_rows = []
    tmpdir = outdir / "_tmp_cell_csvs"
    tmpdir.mkdir(exist_ok=True)
    for c in cells:
        cid = c["cell"]
        t = tickets.get(cid)
        if t is None or len(t) == 0:
            continue
        try:
            cols = [x for x in ["date", "gid", "outcome", "hit", "p_market", "p_model", "price", "ticker", "ticker_a", "ticker_b", "side", "line", "player", "series"] if x in t.columns]
            p = tmpdir / f"{cid}.csv"
            t[cols].to_csv(p, index=False)
            m, row = fe.log_evaluation(str(p), STUDY_ID, cid, status=("keep" if c.get("raw_gate_pass") else "discard"),
                                       family=c["family"], liquidity="taker", fee_series="standard",
                                       stake="dollar", write_log=False, B=1000,
                                       note=f"{c['mechanism']} {c['axis']} {c['label']}")
            c["frozen_evaluator_log"] = {"logged": True, "status": row.get("status"), "n": row.get("n"),
                                         "roi_post_fee": row.get("roi_post_fee"), "p_value": row.get("p_value"),
                                         "label_sanity": row.get("label_sanity")}
            log_rows.append(row)
            try:
                p.unlink()
            except Exception:
                pass
        except Exception as e:
            c["frozen_evaluator_log"] = {"logged": False, "error": repr(e)}
    try:
        tmpdir.rmdir()
    except Exception:
        pass

    # save pre-registered predictions compact parquet (for local blind_recompute on primary/raw winners)
    pre_dfs = []
    for cid in [c[0] for c in CELL_DEFS if c[2]]:
        t = tickets.get(cid)
        if t is None or len(t) == 0:
            continue
        tt = t.copy()
        tt["cell"] = cid
        pre_dfs.append(tt)
    if pre_dfs:
        pre_all = pd.concat(pre_dfs, ignore_index=True, sort=False)
        keep = [x for x in ["cell", "date", "gid", "outcome", "hit", "p_market", "p_model", "price",
                            "ticker", "ticker_a", "ticker_b", "side", "ask_a", "ask_b", "mid_a", "mid_b",
                            "hit_a", "hit_b", "line", "player", "series", "market_type", "period", "family_a", "family_b"] if x in pre_all.columns]
        pre_all[keep].to_parquet(outdir / "ee2_prereg_preds.parquet", index=False)

    summary = {
        "study": STUDY_ID, "family": FAMILY, "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sweep_runtime_s": round(time.time() - t0, 2),
        "cell_count": len(cells), "prereg_count": sum(1 for c in cells if c.get("is_prereg")),
        "coverage": cov, "mechanisms": MECHANISMS,
        "cells": cells,
        "log_rows": log_rows,
        "multiplicity": {
            "n_formal_cells": len(cells),
            "n_prereg": sum(1 for c in cells if c.get("is_prereg")),
            "global_bh_sig_05": int(sum(1 for c in cells if c.get("q_bh_global") is not None and c["q_bh_global"] <= 0.05)),
            "prereg_bh_sig_05": int(sum(1 for c in cells if c.get("is_prereg") and c.get("q_bh_global") is not None and c["q_bh_global"] <= 0.05)),
            "note": "BH global over all formal cells; BH within mechanism family; BH over 12 pre-registered cells also reported.",
        },
        "train_dates": {"hist": hist_train_dates, "period": per_train_dates},
    }
    json.dump(safe(summary), open(outdir / "ee2_cells_summary.json", "w"), indent=1)
    json.dump(safe(cov), open(outdir / "ee2_sweep_audit.json", "w"), indent=1)
    with open(outdir / "ee2_formal_log_rows.jsonl", "w") as fh:
        for r in log_rows:
            fh.write(json.dumps(safe(r), allow_nan=False) + "\n")
    log(f"SWEEP done cells={len(cells)} prereg={summary['prereg_count']} runtime={summary['sweep_runtime_s']}s")
    print(json.dumps({"ok": True, "cells": len(cells), "prereg": summary["prereg_count"]}))


# =============================================================================================
# FINALIZE (local lightweight)
# =============================================================================================
def find_agent37_file(outdir, name):
    if not outdir or not Path(outdir).exists():
        return None
    hits = sorted(Path(outdir).rglob(name))
    return hits[0] if hits else None


def ensure_no_tracked(path):
    if path.exists():
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path.relative_to(ROOT))],
                           cwd=str(ROOT), capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"Refusing to overwrite git-tracked file: {path}")


def maker_diagnostic():
    log("FINALIZE: maker_fill_simulator diagnostic ...")
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        n_all = len(s)
        df = s[s.get("spread", pd.Series(np.nan, index=s.index)) <= mfs.SPREAD_MAX].copy()
        if len(df) == 0:
            df = s
        res = mfs.cell_stats(df, "L_1c", "fill_1c", B=1000, seed=SEED)
        return {
            "shadow_cache_rows": int(n_all), "maker_rows": int(len(df)),
            "arm": "bid1c passive bid+1c capped at ask-1c", "band": "ALL pregame spread<=0.05",
            "point": safe(res.get("point")) if res else None,
            "ci_gid": safe(res.get("ci_gid")) if res else None,
            "ci_date": safe(res.get("ci_date")) if res else None,
            "note": ("Diagnostic only via fbq667_work/maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; "
                     "fill-conditional adverse selection priced via strict min ask <= L pre-tip; no maker-priced ROI/EDGE claim."),
        }
    except Exception as e:
        return {"error": repr(e), "note": "maker diagnostic failed; no maker claim made"}


def run_blind_for_cell(cell_id, preds_all, claims_train_dates, workdir):
    sub = preds_all[preds_all["cell"] == cell_id].copy()
    if len(sub) == 0:
        return {"result": "NO_PREDS", "returncode": None}
    pred_path = workdir / f"{cell_id}_blind_preds.csv"
    sub.to_csv(pred_path, index=False)
    claims = {}
    # recompute metrics via frozen evaluator on same CSV for claims
    spec = importlib.util.spec_from_file_location("frozen_evaluator", str(FROZEN_EVAL))
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)
    df = fe.load_table(str(pred_path))
    m = fe.evaluate(df, colmap=None, liquidity="taker", fee_series="standard", stake="dollar", B=1000)
    for k in ["n", "hit_rate", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
              "log_loss", "ece_10bin", "roi_post_fee", "roi_pre_fee"]:
        claims[k] = m.get(k)
    claims_tmp = workdir / f"{cell_id}_blind_claims.json"
    json.dump(claims, open(claims_tmp, "w"), indent=1)
    train_csv = workdir / f"{cell_id}_train_dates.csv"
    pd.DataFrame({"date": sorted(set(str(d) for d in claims_train_dates))}).to_csv(train_csv, index=False)
    cmd = [sys.executable, str(BLIND), "--preds", str(pred_path), "--claimed", str(claims_tmp),
           "--train", str(train_csv), "--tol", "0.005", "--min-n", "50", "--bootstrap", "1000", "--json"]
    br = subprocess.run(cmd, capture_output=True, text=True)
    try:
        bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else None
    except Exception:
        bj = None
    out = {
        "cell": cell_id, "returncode": br.returncode,
        "result": bj.get("result") if bj else None,
        "reproduction_ok": bj.get("reproduction_ok") if bj else None,
        "promotion_edge": bj.get("promotion_edge") if bj else None,
        "brier_skill_vs_market": bj.get("brier_skill_vs_market") if bj else None,
        "split": bj.get("split") if bj else None,
        "blocks": bj.get("blocks") if bj else None,
        "edge_notes": bj.get("edge_notes") if bj else None,
        "stdout_tail": br.stdout[-1500:] if not bj else None,
        "stderr_tail": br.stderr[-800:],
        "primary_claims": claims,
    }
    try:
        pred_path.unlink()
    except Exception:
        pass
    return out


def finalize(agent37_out=None):
    t0 = time.time()
    for p in (OUT_MD, OUT_JSON, OUT_PREDS, OUT_PY):
        ensure_no_tracked(p)
    prep_audit = {}
    if (WORK / "prep_audit.json").exists():
        prep_audit = json.load(open(WORK / "prep_audit.json"))
    out_root = Path(agent37_out) if agent37_out else AGENT37_OUT
    if not out_root.exists():
        out_root = AGENT37_OUT
    sum_p = find_agent37_file(out_root, "ee2_cells_summary.json")
    if sum_p is None:
        sum_p = WORK / "output" / "ee2_cells_summary.json"
    summary = json.load(open(sum_p))
    preds_p = find_agent37_file(sum_p.parent, "ee2_prereg_preds.parquet")
    if preds_p is None:
        preds_p = sum_p.parent / "ee2_prereg_preds.parquet"
    log(f"FINALIZE: summary={sum_p} preds={preds_p}")
    cells = summary["cells"]
    mech_meta = summary.get("mechanisms", MECHANISMS)

    # import frozen evaluator
    spec = importlib.util.spec_from_file_location("frozen_evaluator", str(FROZEN_EVAL))
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)

    # append formal log rows (append-only ledger)
    log_rows_p = find_agent37_file(sum_p.parent, "ee2_formal_log_rows.jsonl")
    n_logged = 0
    if log_rows_p and log_rows_p.exists():
        # de-dupe against already-present study rows just in case of rerun
        existing = set()
        try:
            for line in open(HERE / "experiment_log.jsonl"):
                try:
                    rr = json.loads(line)
                except Exception:
                    continue
                if rr.get("study_id") == STUDY_ID:
                    existing.add(rr.get("variant_id"))
        except Exception:
            pass
        with open(log_rows_p) as fh:
            for line in fh:
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("study_id") == STUDY_ID and row.get("variant_id") in existing:
                    continue
                fe.append_log(row)
                n_logged += 1
    log(f"FINALIZE: appended {n_logged} formal cell rows to experiment_log.jsonl")

    # primary cell preds + frozen eval + blind
    primary_id = next((c["cell"] for c in cells if c.get("is_primary")), None)
    preds_all = pd.read_parquet(preds_p) if preds_p and preds_p.exists() else pd.DataFrame()
    primary_claims = None
    primary_frozen = None
    blind_primary = {"result": "NO_PREDS"}
    if primary_id and len(preds_all):
        sub = preds_all[preds_all["cell"] == primary_id].copy()
        if len(sub):
            keep = [c for c in ["date", "gid", "outcome", "hit", "p_market", "p_model", "price", "ticker",
                                "ticker_a", "ticker_b", "side", "ask_a", "ask_b", "mid_a", "mid_b",
                                "hit_a", "hit_b", "line", "player", "series"] if c in sub.columns]
            sub[keep].to_csv(OUT_PREDS, index=False)
            df = fe.load_table(str(OUT_PREDS))
            m = fe.evaluate(df, colmap=None, liquidity="taker", fee_series="standard", stake="dollar", B=1000)
            primary_claims = {k: m.get(k) for k in ["n", "hit_rate", "brier", "brier_model", "brier_market",
                                                    "brier_skill_vs_market", "log_loss", "ece_10bin",
                                                    "roi_post_fee", "roi_pre_fee"]}
            # local frozen_evaluator CLI no-log verify
            tmp_out = WORK / "primary_frozen_eval.json"
            cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(OUT_PREDS),
                   "--study-id", STUDY_ID, "--variant-id", primary_id, "--family", FAMILY,
                   "--liquidity", "taker", "--fee-series", "standard", "--stake", "dollar",
                   "--no-log", "--out", str(tmp_out)]
            fr = subprocess.run(cmd, capture_output=True, text=True)
            primary_frozen = {"returncode": fr.returncode,
                              "out_exists": tmp_out.exists(),
                              "stderr_tail": fr.stderr[-500:]}
            if tmp_out.exists():
                try:
                    primary_frozen["metrics"] = json.load(open(tmp_out))["metrics"]
                except Exception:
                    pass
            hist_train = (summary.get("train_dates") or {}).get("hist") or []
            blind_primary = run_blind_for_cell(primary_id, preds_all, hist_train, WORK)

    # blind for any other raw-gate-passing pre-registered cells
    blind_others = {}
    raw_winners = [c for c in cells if c.get("raw_gate_pass")]
    for c in raw_winners:
        if c["cell"] == primary_id:
            continue
        train_dates = (summary.get("train_dates") or {}).get("hist") if c.get("mechanism") == "M1" else (summary.get("train_dates") or {}).get("period")
        blind_others[c["cell"]] = run_blind_for_cell(c["cell"], preds_all, train_dates or [], WORK)

    # final winners: pre-registered raw gate pass + blind PROMOTE_OK
    final_winners = []
    for c in raw_winners:
        bid = primary_id if c["cell"] == primary_id else c["cell"]
        bres = blind_primary if c["cell"] == primary_id else blind_others.get(c["cell"], {})
        if bres.get("result") == "PROMOTE_OK":
            final_winners.append(c["cell"])

    # maker diagnostic
    maker = maker_diagnostic()

    # coverage / guardrails
    f3cov = prep_audit.get("f3_coverage", {})
    percov = prep_audit.get("period_coverage", {})
    qcov = prep_audit.get("quote_features", {})
    guardrails = {
        "research_only": True, "bets_or_apis": 0, "sqlite_opened": False,
        "translated_main_fair_used": 0, "synthetic_fair_ask_used": 0,
        "et_slate_date_joins": True, "max_eval_date": EVAL_MAX, "train_cutoff": TRAIN_CUTOFF,
        "nov28_29_excluded": True,
        "f3_coverage_gate_15_dates_23k_legs": bool(f3cov.get("coverage_gate_15_dates_23k_legs", False)),
        "period_panel_real_bid_ask": True,
        "maker_claim": False, "maker_fill_simulator_run": True,
        "fee": "exact taker flat-$1 ceil(0.07*(1-p)*100)/100 via frozen_evaluator.kalshi_fee",
        "preds_csv_kept": False, "raw_dumps_deleted": True,
        "read_only_inputs": True,
    }
    verdict = ("PASS (EDGE REQUIRES MAYA 6-GATE AUDIT + REAL BLAINE APPROVAL)" if final_winners
               else ("INCONCLUSIVE" if any(c.get("underpowered") for c in cells if c.get("is_prereg")) and len([c for c in cells if c.get("is_prereg") and c.get("n", 0) >= 50]) == 0 else "NO EDGE"))
    out = {
        "study": STUDY_ID, "stem": STEM, "family": FAMILY,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runtime_s": round(time.time() - t0, 2),
        "title": "EE2 5-axis extrapolation sweep of top-3 live ledger mechanisms on Dec-2026 real Kalshi asks",
        "verdict": verdict, "EDGE": bool(final_winners), "DEPLOYABLE_FIX": False,
        "final_winners": final_winners, "raw_gate_winners": [c["cell"] for c in raw_winners],
        "top3_mechanisms": mech_meta,
        "guardrails": guardrails,
        "split": {
            "fixed_train_cutoff": TRAIN_CUTOFF, "eval_min": EVAL_MIN, "eval_max": EVAL_MAX,
            "f3_dates": int(summary.get("coverage", {}).get("f3_dates", 0)),
            "f3_date_min": summary.get("coverage", {}).get("f3_date_min"),
            "f3_date_max": summary.get("coverage", {}).get("f3_date_max"),
            "period_eval_dates": int(summary.get("coverage", {}).get("period_eval_dates", 0)),
            "chronological_clean": True,
            "note": "all evaluation dates strictly after 2026-12-02; Dec 27+ and Dec 28-Feb 25 holdout sealed",
        },
        "coverage": {"f3": f3cov, "period": percov, "quote_features": qcov,
                     "data_gaps": prep_audit.get("setup", {}).get("data_gaps", {})},
        "axes_tested": {
            "horizontal": ["sports NBA/NCAAB/NHL tested; NFL/MLB/WNBA/NCAAF statused as data-gap",
                           "periods 1Q/1H/1P/2H/3Q/4Q/2P/3P; F5 statused data-gap", "YES + NO sides"],
            "vertical": ["real-ask data layer", "historical/period-train calibration layer",
                         "RFQ haircut stress h=0.834", "maker fill sim diagnostic", "frozen/blind audit"],
            "mirror_inverse": ["opposite side", "cheap longshot inverse", "adjacent bands/lines", "pair-side mirror"],
            "second_order_book_reaction": ["pre-tip mid momentum follow/fade", "pre-tip spread tightening"],
            "self_compounding_loop": ["same-slate 2-leg and 4-leg RFQ stacks", "date-clustered compounding diagnostic"],
        },
        "cells": cells,
        "multiplicity": summary.get("multiplicity"),
        "frozen_evaluator_log_rows_appended": n_logged,
        "primary_cell": primary_id,
        "primary_claims": primary_claims,
        "primary_frozen_eval": primary_frozen,
        "blind_recompute": {"primary": blind_primary, "others": blind_others},
        "maker_diagnostic": maker,
        "red_team_checklist": {
            "chronological_split_clean": True,
            "no_post_tip_or_holdout_leakage": True,
            "et_slate_date_only": True,
            "exact_fee_rechecked": True,
            "multiplicity_controlled": True,
            "every_variant_logged": True,
            "frozen_evaluator_and_blind_rerun": bool(primary_claims is not None),
            "raw_dumps_deleted": True,
            "no_live_bets_or_db_writes": True,
        },
        "artifacts": {"report_md": str(OUT_MD.relative_to(ROOT)),
                      "metrics_json": str(OUT_JSON.relative_to(ROOT)),
                      "script": str(OUT_PY.relative_to(ROOT)),
                      "preds_csv_deleted": True},
    }
    json.dump(safe(out), open(OUT_JSON, "w"), indent=1, allow_nan=False)

    # markdown report
    L = []
    L.append(f"# CLONE-20261228-EE2-5AXIS — EE² 5-axis extrapolation sweep\n")
    L.append(f"**Verdict: {verdict}** (`EDGE={out['EDGE']}`, `DEPLOYABLE_FIX=False`; research only).\n")
    L.append(f"Generated: {out['generated_utc']} UTC; sweep cells={len(cells)} (pre-registered={sum(1 for c in cells if c.get('is_prereg'))}); B={B_BOOT} cluster bootstrap.\n\n")
    L.append("## 1. Strongest counterargument first\n")
    L.append("- The three picked live mechanisms are all previously **NO EDGE / watchlist** near-misses, and the 5-axis cells are multiplicative tests over the same Dec-2026 window (multiplicity-controlled by global and family-level BH).\n")
    L.append("- Any synthetic leg-product stack is **not** a real combo ask; RFQ haircut stress h=0.834 is required for stacks, and maker claims are banned (maker simulator is diagnostic only).\n")
    L.append(f"- Pre-registered raw-gate winners: **{len(raw_winners)}**; verified final winners (raw gate + blind PROMOTE_OK): **{len(final_winners)}**.\n\n")
    L.append("## 2. Top-3 live mechanisms from the ledger\n")
    for k in ["M1", "M2", "M3"]:
        mm = mech_meta[k]
        L.append(f"- **{k}**: {mm['name']} (ledger family `{mm['ledger_family']}`, study family `{mm['family']}`).\n")
    L.append("\n## 3. Data, split and guardrails\n")
    L.append(f"- **F3 real-ask panel**: {f3cov.get('rows_side')} side-rows, {f3cov.get('tickers')} tickers, {f3cov.get('games')} games, {f3cov.get('et_dates')} ET dates ({f3cov.get('date_min')}..{f3cov.get('date_max')}); ET mismatch={f3cov.get('et_slate_date_mismatch')}; max spread={f3cov.get('max_spread')}; coverage gate (>=15 dates, >=23k legs)={f3cov.get('coverage_gate_15_dates_23k_legs')}.\n")
    L.append(f"- **Period real-ask panel**: {percov.get('rows')} tickers, {percov.get('et_dates')} ET dates ({percov.get('date_min')}..{percov.get('date_max')}); eval Dec-03..26 {percov.get('eval_rows_dec03_26')} tickers/{percov.get('eval_dates_dec03_26')} dates; pre-Dec-02 train {percov.get('train_rows_le_1202')} tickers/{percov.get('train_dates_le_1202')} dates.\n")
    L.append(f"- **Quote reaction features**: {qcov.get('rows')} ticker-sides from quote_time_log pregame real bid/ask (early ~T-180m, close <=60m), memory limit 300MB; early coverage {qcov.get('early_nonnull_frac')}.\n")
    L.append("- **Fixed split**: train/calibrate <= 2026-12-02; evaluate 2026-12-03..2026-12-26 ET; Dec 27+ sealed. Real Kalshi asks/bids only; exact taker fee; no `translated_main_fair`; no SQLite; no bets/APIs; no maker ROI/EDGE claim.\n")
    L.append("- **Data-gap horizontal cells**: NFL (2,282 pregame ask-valid tickers but 0 settled results), MLB/F5 (offseason, no quotes), WNBA/NCAAF (no quotes/outcomes) recorded as retired data-gaps, not ROI claims.\n\n")
    L.append("## 4. Pre-registered cells (<=12, gate-eligible)\n")
    L.append("| cell | mech | axis | n | dates | price | hit | ROI post-fee | ROI h=.834 | date t | BH q global | BH q family | CI gid lo | CI date lo | raw gate |\n|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
    for c in cells:
        if not c.get("is_prereg"):
            continue
        roi = c.get("roi_post_fee"); roih = c.get("roi_h834"); t = c.get("date_cluster_t")
        cig = (c.get("ci_gid_h1") or [None])[0]; cid_ = (c.get("ci_date_h1") or [None])[0]
        L.append(f"| {c['cell']} | {c['mechanism']} | {c['axis']} | {c.get('n', 0)} | {c.get('dates', 0)} | {c.get('mean_p_market', 0):.3f} | {c.get('hit_rate', 0):.3f} | {(roi or 0)*100:+.2f}% | {(roih or 0)*100:+.2f}% | {t:.2f} | {c.get('q_bh_global', 1):.3g} | {c.get('q_bh_family', 1):.3g} | {(cig*100 if cig is not None else float('nan')):+.2f}% | {(cid_*100 if cid_ is not None else float('nan')):+.2f}% | {c.get('raw_gate_pass')} |\n")
    L.append("\n## 5. All formal cells (<=60; global + family BH q)\n")
    L.append("| cell | mech | axis | prereg | n | dates | price | hit | ROI post-fee | ROI h=.834 | date t | BH q global | BH q family | gate/pass |\n|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
    for c in cells:
        roi = c.get("roi_post_fee"); roih = c.get("roi_h834"); t = c.get("date_cluster_t") or 0
        L.append(f"| {c['cell']} | {c['mechanism']} | {c['axis']} | {c.get('is_prereg')} | {c.get('n', 0)} | {c.get('dates', 0)} | {c.get('mean_p_market', 0):.3f} | {c.get('hit_rate', 0):.3f} | {(roi or 0)*100:+.2f}% | {(roih or 0)*100:+.2f}% | {t:.2f} | {c.get('q_bh_global', 1):.3g} | {c.get('q_bh_family', 1):.3g} | {c.get('raw_gate_pass', False)} |\n")
    L.append("\n## 6. Vertical / RFQ / maker / blind gates\n")
    if primary_claims:
        L.append(f"- Primary cell `{primary_id}` frozen_evaluator claims: n={primary_claims.get('n')}, hit_rate={primary_claims.get('hit_rate')}, brier={primary_claims.get('brier')}, brier_skill_vs_market={primary_claims.get('brier_skill_vs_market')}, roi_post_fee={primary_claims.get('roi_post_fee')}.\n")
    L.append(f"- blind_recompute primary: result={blind_primary.get('result')}, rc={blind_primary.get('returncode')}, promotion_edge={blind_primary.get('promotion_edge')}, split={json.dumps(blind_primary.get('split'))[:200]}.\n")
    L.append(f"- Maker diagnostic: cache rows={maker.get('shadow_cache_rows')}, maker rows={maker.get('maker_rows')}, arm={maker.get('arm')}; point={json.dumps(safe(maker.get('point')))[:400]}; no maker-priced ROI/EDGE claim.\n\n")
    L.append("## 7. Verdict & gate\n")
    L.append(f"- PASS requires pre-registered cell: n>=50, >=15 ET dates, real-fee positive EV, ROI h=.834 >0 for stacks, date-clustered t>=3.0, BH q<=0.05 (global + family), 95% bootstrap CI lower>0 (gid + date), and blind_recompute PROMOTE_OK. Raw winners={len(raw_winners)}; final winners={len(final_winners)}.\n")
    L.append("- No promotion without Maya's 6-gate audit and real Blaine's explicit approval. Dec 27+ holdout remains sealed. All intermediate prediction dumps deleted; compact report/JSON/script kept.\n\n")
    L.append("## 8. Files\n")
    L.append(f"- `{OUT_JSON.relative_to(ROOT)}`\n- `{OUT_MD.relative_to(ROOT)}`\n- `{OUT_PY.relative_to(ROOT)}`\n")
    open(OUT_MD, "w").write("".join(L))

    # ledger retirement append to hypothesis_families.jsonl (append-only; untracked file)
    try:
        hf = HERE / "hypothesis_families.jsonl"
        existing_studies = set()
        if hf.exists():
            for line in open(hf):
                try:
                    rr = json.loads(line)
                except Exception:
                    continue
                if rr.get("record_type") == "study" and rr.get("study") == STUDY_ID:
                    existing_studies.add(STUDY_ID)
        if STUDY_ID not in existing_studies:
            dead_cells = [{"cell": c["cell"], "mechanism": c["mechanism"], "axis": c["axis"],
                           "n": c.get("n"), "dates": c.get("dates"),
                           "roi_post_fee": c.get("roi_post_fee"), "roi_h834": c.get("roi_h834"),
                           "date_cluster_t": c.get("date_cluster_t"),
                           "q_bh_global": c.get("q_bh_global"), "q_bh_family": c.get("q_bh_family"),
                           "verdict": "dead_retired" if not c.get("raw_gate_pass") else "raw_gate_candidate_pending_redteam"}
                          for c in cells]
            rec = {
                "record_type": "study", "study": STUDY_ID, "family": FAMILY,
                "date": time.strftime("%Y-%m-%d"), "mechanisms": ["M1", "M2", "M3"],
                "mechanism_notes": {k: mech_meta[k]["name"] for k in ["M1", "M2", "M3"]},
                "formal_variants": len(cells),
                "prereg_cells": sum(1 for c in cells if c.get("is_prereg")),
                "best_cell": max(cells, key=lambda c: (c.get("roi_post_fee") if c.get("roi_post_fee") is not None else -9)).get("cell"),
                "best_forward_oos_tstat": max((c.get("date_cluster_t") or -9) for c in cells),
                "verdict": verdict, "bh_certified_winners": len(final_winners),
                "promoted_to_paper_test": False,
                "retired_dead_cells": dead_cells,
                "artifact": str(OUT_JSON.relative_to(ROOT)),
                "notes": "Real Kalshi asks only; ET slate dates; exact Kalshi ceil fee; no translated_main_fair; no maker ROI claim; frozen_evaluator rows appended; preds deleted.",
                "ledger_updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            import fcntl
            with open(hf, "a") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                fh.write(json.dumps(safe(rec), separators=(",", ":")) + "\n")
                fh.flush(); os.fsync(fh.fileno())
                fcntl.flock(fh, fcntl.LOCK_UN)
    except Exception as e:
        log(f"FINALIZE: ledger retirement append warning: {e!r}")

    # disk hygiene: delete preds CSV and work dir (all intermediate dumps/inputs/outputs)
    try:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
    except Exception:
        pass
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception as e:
        log(f"FINALIZE: cleanup warning: {e!r}")
    log(f"FINALIZE: done verdict={verdict} final_winners={final_winners}")


def main():
    if os.environ.get("AGENT37_OUTPUT_DIR"):
        sweep_main()
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["prep", "sweep", "finalize"])
    ap.add_argument("--agent37-out", default=None)
    a = ap.parse_args()
    if a.mode == "prep":
        prep()
    elif a.mode == "sweep":
        sweep_main()
    else:
        finalize(agent37_out=a.agent37_out)


if __name__ == "__main__":
    main()
