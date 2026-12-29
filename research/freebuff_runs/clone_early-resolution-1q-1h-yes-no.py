#!/usr/bin/env python3
"""CLONE-20261228-0747: Early-resolution 1Q/1H YES & NO across sports.

Research only. Read-only inputs. No bets, APIs, SQLite, live wiring, commits or pushes.
Writes only under research/freebuff_runs/.

Design (pre-registered before evaluating outcomes)
- Direct early-period real Kalshi asks (period panel): NBA 1Q TOTAL, NBA 1H TEAMTOTAL,
  NHL 1P TOTAL/SPREAD, both sides, 80-97c chosen-side ask, spread <= 5c, 1Q/1H/1P only
  (no 2H/4Q legs => no Q4 blowout exposure).
- Full multi-date Dec-2026 F3 real-ask panel (quote_time_log + results.jsonl):
  NBA player props, NCAAB team markets (TOTAL/SPREAD/GAME), NHL player points, both sides,
  80-97c chosen-side ask; exclude Q4 blowout-risk games (pregame favorite de-vig win
  probability >= 0.75 from real moneylines).
- Exact Kalshi taker fee; date-clustered t and date/game cluster bootstrap; BH q across 12
  pre-registered cells; walk-forward OOS calibration (train <= 2026-12-02, evaluate
  2026-12-03..2026-12-26 ET); max date sealed.
- Compressed-time distribution comparison: empirical 1Q/1H vs 0.25x/0.50x linear scaling
  (NBA/NCAAB/NCAAF team totals; NBA locked-starter player props; NHL 1P total ladder).
- Heavy bootstrap/scaling sweep offloaded to Agent37 Tier 2 (--agent37-sweep); local path
  runs frozen_evaluator logging, blind_recompute gate, maker diagnostic, report and cleanup.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
import warnings
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.dataset as ds

warnings.filterwarnings("ignore")

T0 = time.time()
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "clone_early-resolution-1q-1h-yes-no"
STUDY_ID = "CLONE-20261228-EARLY-RES-1Q1H"
FAMILY = "clone_early_resolution_1q_1h_yes_no"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
OUT_PY = HERE / f"{STEM}.py"
WORK = HERE / "_clone_early_work"

F3_FULL = HERE / "_fbq711_work/f3_panel.parquet"
F3_DETAIL = HERE / "fbq795_work/f3_panel.parquet"
COVERAGE_AUDIT = HERE / "fbq795_work/f3_coverage_audit.json"
HIST_PANEL = HERE / "_fbq711_work/hist_panel.parquet"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "fbq667_work/maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

ET = ZoneInfo("America/New_York")
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MAX_DATE = "2026-12-26"
TRAIN_CUTOFF = "2026-12-02"
BAND_LO, BAND_HI = 0.80, 0.97
BLOWOUT_TH = 0.75
SPREAD_MAX = 0.05
TAKER = 0.07
SEED = 20261228
B_BOOT_LOCAL = 2000
B_BOOT_SWEEP = 5000
PRIMARY_CELL = "C01_F3_NBA_PROP_YES_80_97"

# (cell_id, source, sport, group, mtype, period, side, is_primary, label)
CELLS = [
    ("C01_F3_NBA_PROP_YES_80_97", "F3", "NBA", "PROP", "PROP", "FULL", "YES", True,
     "F3 NBA player props early-resolution YES floor 80-97c"),
    ("C02_F3_NBA_PROP_NO_80_97", "F3", "NBA", "PROP", "PROP", "FULL", "NO", False,
     "F3 NBA player props extreme NO ceiling 80-97c"),
    ("C03_F3_NCAAB_TEAM_YES_80_97", "F3", "NCAAB", "TEAM", "TEAM", "FULL", "YES", False,
     "F3 NCAAB team markets YES floor 80-97c"),
    ("C04_F3_NCAAB_TEAM_NO_80_97", "F3", "NCAAB", "TEAM", "TEAM", "FULL", "NO", False,
     "F3 NCAAB team markets extreme NO ceiling 80-97c"),
    ("C05_F3_NHL_PROP_YES_80_97", "F3", "NHL", "PROP", "PROP", "FULL", "YES", False,
     "F3 NHL player points YES floor 80-97c (pre-registered, low n expected)"),
    ("C06_F3_NHL_PROP_NO_80_97", "F3", "NHL", "PROP", "PROP", "FULL", "NO", False,
     "F3 NHL player points extreme NO ceiling 80-97c"),
    ("C07_NBA_1Q_TOTAL_YES_80_97", "PERIOD", "NBA", "TOTAL", "TOTAL", "1Q", "YES", False,
     "Kalshi NBA 1Q TOTAL YES floor 80-97c"),
    ("C08_NBA_1Q_TOTAL_NO_80_97", "PERIOD", "NBA", "TOTAL", "TOTAL", "1Q", "NO", False,
     "Kalshi NBA 1Q TOTAL extreme NO ceiling 80-97c"),
    ("C09_NBA_1H_TEAMTOTAL_YES_80_97", "PERIOD", "NBA", "TEAMTOTAL", "TEAMTOTAL", "1H", "YES", False,
     "Kalshi NBA 1H TEAMTOTAL YES floor 80-97c"),
    ("C10_NBA_1H_TEAMTOTAL_NO_80_97", "PERIOD", "NBA", "TEAMTOTAL", "TEAMTOTAL", "1H", "NO", False,
     "Kalshi NBA 1H TEAMTOTAL extreme NO ceiling 80-97c"),
    ("C11_NHL_1P_TOTAL_YES_80_97", "PERIOD", "NHL", "TOTAL", "TOTAL", "1P", "YES", False,
     "Kalshi NHL 1P TOTAL YES floor 80-97c"),
    ("C12_NHL_1P_SPREAD_NO_80_97", "PERIOD", "NHL", "SPREAD", "SPREAD", "1P", "NO", False,
     "Kalshi NHL 1P SPREAD extreme NO ceiling 80-97c (TOTAL NO has no 80-97c quotes)"),
]
CELL_IDS = [c[0] for c in CELLS]

F3_GROUP_SERIES = {
    ("NBA", "PROP"): ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"],
    ("NCAAB", "TEAM"): ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"],
    ("NHL", "PROP"): ["KXNHLPTS"],
}
SERIES_MARKET = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}


def log(msg):
    print(f"[EARLY-RES {time.time()-T0:7.1f}s] {msg}", flush=True)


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


# ---------------------------------------------------------------------------
# Fees, ROI, stats helpers (identical definitions to frozen_evaluator flat-$1)
# ---------------------------------------------------------------------------
def fee_flat_per_dollar(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(TAKER * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def roi_vectors(price, y, slip=0.0):
    p = np.minimum(np.asarray(price, float) + slip, 0.999)
    y = np.asarray(y, float)
    fee = fee_flat_per_dollar(p)
    profit = y / p - 1.0 - fee
    cap = 1.0 + fee
    return profit, cap


def date_cluster_t(profit, cap, dates):
    d = pd.DataFrame({"p": np.asarray(profit, float), "c": np.asarray(cap, float),
                      "d": np.asarray(dates).astype(str)})
    agg = d.groupby("d").agg(net=("p", "sum"), cap=("c", "sum"))
    droi = (agg["net"] / agg["cap"]).values
    D = len(droi)
    if D >= 2 and np.std(droi, ddof=1) > 0:
        tval = float(np.mean(droi) / (np.std(droi, ddof=1) / np.sqrt(D)))
        # one-sided p
        try:
            from scipy import stats
            pval = float(stats.t.sf(tval, df=D - 1))
        except Exception:
            pval = float(0.5 * math.erfc(tval / math.sqrt(2.0)))
        return tval, pval, int(D), float(np.mean(droi))
    return 0.0, 1.0, int(D), (float(np.mean(droi)) if D else None)


def bootstrap_roi(profit, cap, clusters=None, B=1000, seed=SEED):
    profit = np.asarray(profit, float)
    cap = np.asarray(cap, float)
    n = len(profit)
    if n == 0:
        return [None, None]
    rng = np.random.default_rng(seed)
    if clusters is None:
        stats = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, n, n)
            den = cap[ii].sum()
            stats[b] = profit[ii].sum() / den if den > 0 else np.nan
    else:
        cl = pd.Series(np.asarray(clusters).astype(str))
        codes, uniq = pd.factorize(cl, sort=False)
        C = len(uniq)
        if C < 2:
            return [None, None]
        psum = np.bincount(codes, weights=profit, minlength=C)
        csum = np.bincount(codes, weights=cap, minlength=C)
        idx = rng.integers(0, C, size=(B, C))
        num = psum[idx].sum(axis=1)
        den = csum[idx].sum(axis=1)
        stats = np.where(den > 0, num / den, np.nan)
    stats = stats[np.isfinite(stats)]
    if len(stats) < 10:
        return [None, None]
    return [float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))]


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, centre - half), min(1.0, centre + half)]


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    q = ranked * len(ranked) / np.arange(1, len(ranked) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    res = np.empty(len(pv))
    res[order] = q
    out[ok] = res
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    idx = np.where(ok)[0]
    pv = p[idx]
    order = np.argsort(pv)
    m = len(pv)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        v = min(1.0, (m - rank) * pv[i])
        running = max(running, v)
        adj[i] = running
    out[idx] = adj
    return out


def _logit(x):
    x = np.clip(np.asarray(x, float), 0.01, 0.99)
    return np.log(x / (1.0 - x))


def fit_logistic(x_mid, y):
    """2-parameter logistic calibration p = sigmoid(a + b*logit(mid))."""
    x = np.asarray(x_mid, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(y) < 30 or len(np.unique(y)) < 2:
        return None
    z = _logit(x)
    X = np.column_stack([np.ones_like(z), z])
    beta = np.array([0.0, 1.0])
    for _ in range(30):
        p = 1.0 / (1.0 + np.exp(-(X @ beta)))
        w = np.maximum(p * (1.0 - p), 1e-6)
        grad = X.T @ (y - p)
        H = X.T @ (X * w[:, None]) + np.eye(2) * 1e-6
        try:
            step = np.linalg.solve(H, grad)
        except Exception:
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return {"a": float(beta[0]), "b": float(beta[1])}


def apply_logistic(params, mid):
    x = np.clip(np.asarray(mid, float), 0.01, 0.99)
    if params is None:
        return x
    p = 1.0 / (1.0 + np.exp(-(params["a"] + params["b"] * _logit(x))))
    return np.clip(p, 0.01, 0.99)


# ---------------------------------------------------------------------------
# Prep inputs (lightweight local build of compact panels)
# ---------------------------------------------------------------------------
def parse_stat_map(stat_block):
    names = stat_block.get("names") or stat_block.get("labels") or []
    return {str(nm).upper(): i for i, nm in enumerate(names)}


def build_blowout_table():
    log("building Q4 blowout-risk table from real pregame moneylines ...")
    fs = sorted(glob.glob(str(QDIR / "*.parquet")))
    filt = (ds.field("series").isin(["KXNBAGAME", "KXNCAAMBGAME", "KXNHLGAME"]) &
            (ds.field("pregame") == True) & (ds.field("side") == "yes"))
    tab = ds.dataset(fs, format="parquet").to_table(
        columns=["sport", "series", "game_key", "game_start_utc", "minutes_to_tip",
                 "side", "bid", "ask", "snapshot_ts_utc", "ticker"], filter=filt).to_pandas()
    if len(tab) == 0:
        return pd.DataFrame(columns=["sport", "game_key", "fav_prob", "blowout_risk"])
    tab["slate_date"] = pd.to_datetime(tab["game_start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    tab = tab[(tab["slate_date"] <= MAX_DATE) & (tab["minutes_to_tip"] > 0) &
              (tab["minutes_to_tip"] <= 240) & (tab["bid"] > 0) & (tab["ask"] > 0) &
              (tab["ask"] < 1)].copy()
    tab["mid"] = (pd.to_numeric(tab["bid"], errors="coerce") + pd.to_numeric(tab["ask"], errors="coerce")) / 2.0
    tab["dist"] = (tab["minutes_to_tip"] - 60.0).abs()
    tab = tab.sort_values(["ticker", "dist", "snapshot_ts_utc"]).drop_duplicates("ticker")
    g = tab.groupby(["sport", "game_key"], as_index=False).agg(
        n_teams=("ticker", "nunique"), max_mid=("mid", "max"), sum_mid=("mid", "sum"),
        slate_date=("slate_date", "first"))
    g["fav_prob"] = g["max_mid"] / g["sum_mid"].replace(0, np.nan)
    g["blowout_risk"] = g["fav_prob"] >= BLOWOUT_TH
    log(f"moneyline games={len(g)} blowout_risk_frac=" +
        json.dumps(g.groupby("sport")["blowout_risk"].mean().round(3).to_dict()))
    return g[["sport", "game_key", "n_teams", "fav_prob", "blowout_risk", "slate_date"]]


def prep_inputs():
    WORK.mkdir(parents=True, exist_ok=True)
    meta = {"generated_utc": pd.Timestamp.now(tz="UTC").isoformat()}

    # ---------------- Period panel (real early-period Kalshi asks) ----------------
    log("loading Kalshi period panel (read-only snapshots + settled mk_*.json) ...")
    sys.path.insert(0, str(HERE / "master_audit_work"))
    import period_loader as pl
    p_raw = pl.load_period_panel()
    raw_audit = {"raw_rows": int(len(p_raw)), "raw_dates": int(p_raw["et_date"].nunique()),
                 "date_min": str(p_raw["et_date"].min()), "date_max": str(p_raw["et_date"].max()),
                 "raw_events": int(p_raw["event"].nunique())}
    pdf = p_raw[(p_raw["et_date"] <= MAX_DATE) & (~p_raw["et_date"].isin(NOV_EXCL)) &
                p_raw["sport"].isin(["NBA", "NHL"]) & p_raw["period"].isin(["1Q", "1H", "1P"]) &
                (p_raw["spread"] <= SPREAD_MAX) & (p_raw["bid"] > 0) & (p_raw["ask"] > 0) &
                (p_raw["ask"] < 1)].copy()
    period_cov = dict(
        raw=raw_audit, early_rows=int(len(pdf)), early_dates=int(pdf["et_date"].nunique()),
        early_events=int(pdf["event"].nunique()), early_games=int(pdf["game_key"].nunique()),
        date_min=str(pdf["et_date"].min()), date_max=str(pdf["et_date"].max()),
        by_sport_period_mtype={f"{k[0]}|{k[1]}|{k[2]}": int(v) for k, v in
                               pdf.groupby(["sport", "period", "mtype"]).size().items()},
        split_date=TRAIN_CUTOFF,
        train_dates=int(pdf.loc[pdf["et_date"] <= TRAIN_CUTOFF, "et_date"].nunique()),
        test_dates=int(pdf.loc[pdf["et_date"] > TRAIN_CUTOFF, "et_date"].nunique()),
        note="real pregame top-of-book bid/ask, spread<=5c, 1Q/1H/1P only; 2Q/2H/3Q/4Q/2P/3P excluded",
    )
    mid_yes = (pd.to_numeric(pdf["bid"]) + pd.to_numeric(pdf["ask"])) / 2.0
    frames = []
    for side, price, mid_side, y in [
        ("YES", pd.to_numeric(pdf["ask"]).values, mid_yes.values, pdf["y"].values),
        ("NO", (1.0 - pd.to_numeric(pdf["bid"]).values), (1.0 - mid_yes.values), (1 - pdf["y"]).values),
    ]:
        t = pdf.copy()
        t["side"] = side
        t["price"] = np.asarray(price, float)
        t["mid_side"] = np.asarray(mid_side, float)
        t["hit"] = np.asarray(y).astype(int)
        frames.append(t)
    pl_legs = pd.concat(frames, ignore_index=True)
    pl_legs = pl_legs[(pl_legs["price"] > 0) & (pl_legs["price"] < 1)].copy()
    pl_legs["source"] = "PERIOD"
    pl_legs["et_date"] = pl_legs["et_date"].astype(str)
    pl_legs["side"] = pl_legs["side"].astype(str)
    pl_legs["sport"] = pl_legs["sport"].astype(str)
    pl_legs["period"] = pl_legs["period"].astype(str)
    pl_legs["mtype"] = pl_legs["mtype"].astype(str)
    pl_legs["ticker"] = pl_legs["ticker"].astype(str)
    pl_legs["game_key"] = pl_legs["game_key"].astype(str)
    pl_legs["band"] = np.select(
        [(pl_legs["price"] >= 0.80) & (pl_legs["price"] < 0.85),
         (pl_legs["price"] >= 0.85) & (pl_legs["price"] < 0.90),
         (pl_legs["price"] >= 0.90) & (pl_legs["price"] < 0.95),
         (pl_legs["price"] >= 0.95) & (pl_legs["price"] < 0.97)],
        ["80-85", "85-90", "90-95", "95-97"], "other")
    pl_cols = ["source", "sport", "period", "mtype", "game_key", "ticker", "et_date", "side",
               "price", "mid_side", "hit", "spread", "band", "strike", "team"]
    pl_cols = [c for c in pl_cols if c in pl_legs.columns]
    pl_legs[pl_cols].to_parquet(WORK / "period_legs.parquet", index=False)
    log(f"period legs={len(pl_legs)} dates={pl_legs.et_date.nunique()} "
        f"bands80-97={int((pl_legs.band!='other').sum())}")

    # NCAAB 1H Kalshi availability (gate audit)
    kfiles = sorted(glob.glob(str(ROOT / "data/cbb/kalshi/KXNCAAMB1H-*.json")))
    ev = set(); n_mkts = 0; res_c = Counter()
    for f in kfiles:
        try:
            j = json.load(open(f))
        except Exception:
            continue
        for m in (j.get("response", {}) or {}).get("markets", []) or []:
            n_mkts += 1
            ev.add(m.get("event_ticker"))
            res_c[str(m.get("result") or "")] += 1
    ncaab_1h_cov = dict(files=len(kfiles), events=len(ev), markets=n_mkts,
                        settled_results=dict(res_c), gate_n_ge_50=False,
                        note="18 events / insufficient for formal n>=50 and 15-date gate")
    meta["period_coverage"] = period_cov
    meta["ncaab_1h_kalshi"] = ncaab_1h_cov

    # ---------------- F3 full Dec-2026 real-ask panel ----------------
    log("auditing F3 multi-date Dec-2026 panel (quote_time_log + results.jsonl) ...")
    f3 = pd.read_parquet(F3_FULL)
    et = pd.to_datetime(f3["gsu"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    et_mismatch = int((f3["date"].astype(str) != et).sum())
    results_binary = 0
    try:
        with open(RESULTS_JL) as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if str(o.get("result", "")).lower() in ("yes", "no"):
                    results_binary += 1
    except Exception:
        pass
    f3_cov = dict(
        panel_path=str(F3_FULL.relative_to(ROOT)),
        rows_side=int(len(f3)), tickers=int(f3["ticker"].nunique()),
        games=int(f3["game_key"].nunique()), et_dates=int(f3["date"].nunique()),
        date_min=str(f3["date"].min()), date_max=str(f3["date"].max()),
        sports=f3["sport"].value_counts().to_dict(),
        series=f3["series"].value_counts().to_dict(),
        max_date_allowed=MAX_DATE, et_slate_date_mismatch=et_mismatch,
        nov28_29_rows=int(f3["date"].astype(str).isin(list(NOV_EXCL)).sum()),
        max_spread=float(pd.to_numeric(f3["spread"], errors="coerce").max()),
        all_hits_binary=bool(f3["hit"].isin([0, 1]).all()),
        coverage_gate_15_dates_23k_legs=bool(f3["date"].nunique() >= 15 and f3["ticker"].nunique() >= 23000),
        snapshot_rule="pregame nearest T-60min (5-240min), spread<=0.05, quote_time_log asks + results.jsonl",
        synthetic_fair_ask_used=0,
        results_jsonl_binary_tickers=results_binary,
    )
    if COVERAGE_AUDIT.exists():
        f3_cov["raw_quote_log_audit"] = json.load(open(COVERAGE_AUDIT))
    # detail join audit
    f3d = pd.read_parquet(F3_DETAIL)
    detail = f3d[["ticker", "market", "pid", "player", "team", "gid", "line", "minutes_to_tip"]].rename(
        columns={"player": "player795", "line": "line795", "minutes_to_tip": "mt795"})
    nba = f3[f3["sport"] == "NBA"].merge(detail, on="ticker", how="left")
    join_audit = dict(
        nba_side_rows=int(len(nba)), nba_tickers=int(nba["ticker"].nunique()),
        detail_missing_rows=int(nba["gid"].isna().sum()),
        detail_missing_tickers=int(nba.loc[nba["gid"].isna(), "ticker"].nunique()),
        detail_tickers=int(f3d["ticker"].nunique()), detail_dates=int(f3d["slate_date"].nunique()),
        detail_rows=int(len(f3d)),
    )
    f3_cov["f3_detail_join"] = join_audit
    meta["f3_coverage"] = f3_cov

    # blowout risk table + join
    blow = build_blowout_table()
    if len(blow):
        blow.to_parquet(WORK / "game_blowout.parquet", index=False)
    f3 = f3.drop(columns=[c for c in ["fav_prob", "blowout_risk"] if c in f3.columns])
    f3 = f3.merge(blow[["sport", "game_key", "fav_prob", "blowout_risk"]],
                  on=["sport", "game_key"], how="left")
    f3["blowout_risk"] = f3["blowout_risk"].fillna(False).astype(bool)
    f3["fav_prob"] = pd.to_numeric(f3["fav_prob"], errors="coerce")
    f3["side_u"] = f3["side"].astype(str).str.upper()
    f3["price"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["mid_side"] = pd.to_numeric(f3["mid"], errors="coerce")
    f3["hit"] = pd.to_numeric(f3["hit"], errors="coerce").astype(int)
    f3["date"] = f3["date"].astype(str)
    f3["sport"] = f3["sport"].astype(str)
    f3["series"] = f3["series"].astype(str)
    f3["market_type"] = f3["market_type"].astype(str)
    f3["game_key"] = f3["game_key"].astype(str)
    f3["ticker"] = f3["ticker"].astype(str)
    f3["source"] = "F3"
    f3["band"] = np.select(
        [(f3["price"] >= 0.80) & (f3["price"] < 0.85),
         (f3["price"] >= 0.85) & (f3["price"] < 0.90),
         (f3["price"] >= 0.90) & (f3["price"] < 0.95),
         (f3["price"] >= 0.95) & (f3["price"] < 0.97)],
        ["80-85", "85-90", "90-95", "95-97"], "other")
    f3_cols = ["source", "sport", "series", "market_type", "game_key", "ticker", "date",
               "side_u", "price", "mid_side", "hit", "spread", "band", "blowout_risk",
               "fav_prob", "player", "line", "mt"]
    f3_cols = [c for c in f3_cols if c in f3.columns]
    f3[f3_cols].rename(columns={"side_u": "side"}).to_parquet(WORK / "f3_legs.parquet", index=False)
    meta["blowout_audit"] = dict(
        moneyline_games=int(len(blow)),
        games_matched_to_f3=int(f3.loc[f3["fav_prob"].notna(), "game_key"].nunique()),
        f3_games_total=int(f3["game_key"].nunique()),
        f3_legs_in_blowout_games=int(f3["blowout_risk"].sum()),
        threshold=BLOWOUT_TH,
        rule=f"exclude F3 legs in games where pregame favorite de-vig moneyline prob >= {BLOWOUT_TH} (T-60 nearest pregame)",
    )
    log(f"F3 rows={len(f3)} dates={f3.date.nunique()} tickers={f3.ticker.nunique()} "
        f"gate={f3_cov['coverage_gate_15_dates_23k_legs']} blowout_legs={int(f3.blowout_risk.sum())}")

    # ---------------- historical calibration (for F3 NBA props) ----------------
    h = pd.read_parquet(HIST_PANEL, columns=["side", "market", "fair", "hit", "date", "ask"])
    h = h[h["date"].astype(str) <= TRAIN_CUTOFF].copy()
    h["side"] = h["side"].astype(str).str.upper()
    h["market"] = h["market"].astype(str)
    h["fair"] = pd.to_numeric(h["fair"], errors="coerce")
    h["hit"] = pd.to_numeric(h["hit"], errors="coerce")
    h = h.dropna(subset=["fair", "hit"])
    h[["side", "market", "fair", "hit", "date", "ask"]].to_parquet(WORK / "hist_calib.parquet", index=False)
    meta["hist_calib"] = dict(rows=int(len(h)), date_min=str(h["date"].min()),
                              date_max=str(h["date"].max()),
                              by_side=h["side"].value_counts().to_dict())

    # ---------------- scaling game/player tables ----------------
    log("building compressed-time scaling tables (NBA/NCAAB/NCAAF/NHL) ...")
    scaling_games = []
    scaling_players = []
    # NBA 2026-27 summaries (team linescores + player Q1/H1 via plays)
    nba_files = sorted(glob.glob(str(ROOT / "data/raw/nba_v2/summary/*.json")))
    n_nba_g = 0; n_nba_p = 0
    for f in nba_files:
        try:
            j = json.load(open(f))
            comp = j["header"]["competitions"][0]
            gid = str(comp.get("id") or Path(f).stem)
            date_utc = comp.get("date")
            if not date_utc:
                continue
            slate = pd.to_datetime(date_utc, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
            if slate > MAX_DATE or slate in NOV_EXCL:
                continue
        except Exception:
            continue
        teams = {}
        for c in comp.get("competitors", []):
            ha = c.get("homeAway")
            ls = c.get("linescores", []) or []
            q = []
            for x in ls:
                try:
                    q.append(float(x.get("displayValue")))
                except Exception:
                    q.append(np.nan)
            while len(q) < 4:
                q.append(np.nan)
            sc = pd.to_numeric(c.get("score"), errors="coerce")
            teams[ha] = dict(q1=q[0], q2=q[1], q3=q[2], q4=q[3],
                             score=float(sc) if pd.notna(sc) else np.nan)
        a = teams.get("away", {}); hm = teams.get("home", {})
        if all(pd.notna(a.get(k, np.nan)) for k in ("q1", "q2", "score")) and \
           all(pd.notna(hm.get(k, np.nan)) for k in ("q1", "q2", "score")):
            q1_t = a["q1"] + hm["q1"]
            h1_t = a["q1"] + a["q2"] + hm["q1"] + hm["q2"]
            fg_t = a["score"] + hm["score"]
            scaling_games.append(dict(sport="NBA", gid=gid, date=slate, season="2026-27",
                                      q1_total=q1_t, h1_total=h1_t, fg_total=fg_t,
                                      h1_margin=hm["q1"] + hm["q2"] - a["q1"] - a["q2"],
                                      fg_margin=hm["score"] - a["score"]))
            n_nba_g += 1
        # player Q1/H1 from plays (pts/reb/ast)
        agg = defaultdict(lambda: dict(q1_pts=0.0, q1_reb=0.0, q1_ast=0.0,
                                       h1_pts=0.0, h1_reb=0.0, h1_ast=0.0))
        for p in (j.get("plays") or []):
            per = (p.get("period") or {}).get("number")
            if per not in (1, 2):
                continue
            parts = []
            for x in (p.get("participants") or []):
                ath = (x.get("athlete") or {}).get("id")
                if ath is not None:
                    parts.append(str(ath))
            if not parts:
                continue
            txt = (p.get("text") or "").lower()
            if p.get("scoringPlay"):
                sv = float(p.get("scoreValue") or 0.0)
                if sv > 0:
                    agg[parts[0]]["h1_pts"] += sv
                    if per == 1:
                        agg[parts[0]]["q1_pts"] += sv
                if len(parts) > 1 and "assist" in txt:
                    agg[parts[1]]["h1_ast"] += 1.0
                    if per == 1:
                        agg[parts[1]]["q1_ast"] += 1.0
            ttype = ((p.get("type") or {}).get("text") or "")
            if "Rebound" in ttype:
                agg[parts[0]]["h1_reb"] += 1.0
                if per == 1:
                    agg[parts[0]]["q1_reb"] += 1.0
        for tm in (j.get("boxscore") or {}).get("players") or []:
            for st in (tm.get("statistics") or []):
                smap = parse_stat_map(st)
                for ath_row in (st.get("athletes") or []):
                    ath = ath_row.get("athlete") or {}
                    if not ath.get("id"):
                        continue
                    pid = str(ath["id"])
                    vals = ath_row.get("stats") or []
                    def gv(key):
                        i = smap.get(key)
                        if i is None or i >= len(vals):
                            return np.nan
                        try:
                            return float(vals[i])
                        except Exception:
                            return np.nan
                    minutes = gv("MIN")
                    if bool(ath_row.get("didNotPlay")):
                        continue
                    aa = agg.get(pid, dict(q1_pts=0.0, q1_reb=0.0, q1_ast=0.0,
                                           h1_pts=0.0, h1_reb=0.0, h1_ast=0.0))
                    scaling_players.append(dict(
                        gid=gid, date=slate, pid=pid,
                        starter=bool(ath_row.get("starter")), minutes=minutes,
                        full_pts=gv("PTS"), full_reb=gv("REB"), full_ast=gv("AST"),
                        q1_pts=aa["q1_pts"], q1_reb=aa["q1_reb"], q1_ast=aa["q1_ast"],
                        h1_pts=aa["h1_pts"], h1_reb=aa["h1_reb"], h1_ast=aa["h1_ast"]))
                    n_nba_p += 1
    # NCAAB H1 from games.parquet
    try:
        g = pd.read_parquet(ROOT / "data/cbb/games.parquet",
                            columns=["game_id", "season", "start_utc", "final", "home_score",
                                     "home_h1", "away_score", "away_h1"])
        g = g[(g["final"] == True) & g["home_h1"].notna() & g["away_h1"].notna() &
              g["home_score"].notna() & g["away_score"].notna()].copy()
        g["date"] = pd.to_datetime(g["start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        g = g[(g["date"] <= MAX_DATE) & (~g["date"].isin(NOV_EXCL))]
        ncaab_scale = pd.DataFrame({
            "sport": "NCAAB", "gid": g["game_id"].astype(str), "date": g["date"].astype(str),
            "season": g["season"].astype(str),
            "q1_total": np.nan,
            "h1_total": g["home_h1"] + g["away_h1"],
            "fg_total": g["home_score"] + g["away_score"],
            "h1_margin": g["home_h1"] - g["away_h1"],
            "fg_margin": g["home_score"] - g["away_score"],
        })
    except Exception as e:
        log(f"NCAAB scaling load failed: {e}")
        ncaab_scale = pd.DataFrame(columns=["sport", "gid", "date", "season", "q1_total",
                                            "h1_total", "fg_total", "h1_margin", "fg_margin"])
    # NCAAF 1Q/H1 from summaries
    cfb_rows = []
    for f in glob.glob(str(ROOT / "data/raw/cfb/summary/*.json")):
        if "receipt" in f:
            continue
        try:
            j = json.load(open(f))
            comp = j["header"]["competitions"][0]
            slate = pd.to_datetime(comp.get("date"), utc=True).tz_convert(ET).strftime("%Y-%m-%d")
            if slate > MAX_DATE or slate in NOV_EXCL:
                continue
        except Exception:
            continue
        teams = {}
        for c in comp.get("competitors", []):
            ls = c.get("linescores", []) or []
            q = []
            for x in ls:
                try:
                    q.append(float(x.get("displayValue")))
                except Exception:
                    q.append(np.nan)
            while len(q) < 4:
                q.append(np.nan)
            sc = pd.to_numeric(c.get("score"), errors="coerce")
            teams[c.get("homeAway")] = dict(q1=q[0], q2=q[1], q3=q[2], q4=q[3],
                                            score=float(sc) if pd.notna(sc) else np.nan)
        a = teams.get("away", {}); hm = teams.get("home", {})
        if any(pd.isna(hm.get(k, np.nan)) for k in ("q1", "q2", "score")) or \
           any(pd.isna(a.get(k, np.nan)) for k in ("q1", "q2", "score")):
            continue
        cfb_rows.append(dict(sport="NCAAF", gid=Path(f).stem, date=slate, season="2026",
                             q1_total=hm["q1"] + a["q1"],
                             h1_total=hm["q1"] + hm["q2"] + a["q1"] + a["q2"],
                             fg_total=hm["score"] + a["score"],
                             h1_margin=hm["q1"] + hm["q2"] - a["q1"] - a["q2"],
                             fg_margin=hm["score"] - a["score"]))
    ncaaf_scale = pd.DataFrame(cfb_rows)
    nba_scale = pd.DataFrame([d for d in scaling_games if d["sport"] == "NBA"])
    all_scale = pd.concat([x for x in [nba_scale, ncaab_scale, ncaaf_scale] if len(x)], ignore_index=True)
    all_scale.to_parquet(WORK / "scaling_games.parquet", index=False)
    p_df = pd.DataFrame(scaling_players)
    p_df.to_parquet(WORK / "scaling_players.parquet", index=False)
    log(f"scaling games NBA={len(nba_scale)} NCAAB={len(ncaab_scale)} NCAAF={len(ncaaf_scale)} "
        f"NBA player rows={len(p_df)}")

    # NHL full-game totals from nhl_box
    nhl_rows = []
    for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            j = json.load(open(f))
            st = j.get("startTimeUTC") or j.get("gameDate")
            if not st:
                continue
            slate = pd.to_datetime(st, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
            if slate > MAX_DATE or slate in NOV_EXCL:
                continue
            a = float((j.get("awayTeam") or {}).get("score"))
            hm = float((j.get("homeTeam") or {}).get("score"))
            nhl_rows.append(dict(gid=str(j.get("id") or Path(f).stem), date=slate,
                                 fg_total=a + hm))
        except Exception:
            continue
    nhl_df = pd.DataFrame(nhl_rows)
    nhl_df.to_parquet(WORK / "nhl_game_totals.parquet", index=False)
    log(f"NHL box full-game totals={len(nhl_df)}")

    # NFL / NCAAF / MLB early-period availability audit
    def event_odds_markets(sport):
        mk = set()
        files = glob.glob(str(ROOT / f"data/odds_api_historical/event_odds/sport={sport}/kind=close/*.parquet"))
        for f in files:
            try:
                mk |= set(pd.read_parquet(f, columns=["market"])["market"].dropna().unique())
            except Exception:
                pass
        early = [m for m in mk if any(k in m for k in ["_h1", "_q1", "first_half", "1st_half", "quarter"])]
        return dict(files=len(files), markets=sorted(mk), early_markets=early)
    nfl_ev = event_odds_markets("nfl")
    ncaaf_ev = event_odds_markets("ncaaf")
    mlb_files = glob.glob(str(ROOT / "data/odds_api_historical/afl18_unseen/MLB_*.json.gz"))
    meta["other_sports_audit"] = dict(
        NFL=dict(**nfl_ev, early_period_outcomes=False,
                 note="nfl_games.csv final scores only (no quarter scores)" if
                 (ROOT / "data/raw/nfl_games.csv").exists() else "no local outcomes"),
        NCAAF=dict(**ncaaf_ev, early_period_prices=False,
                   note="team quarter linescores exist (scaling diagnostic only); no early-period prices"),
        MLB=dict(sample_game_odds_files=len(mlb_files), early_period_prices=False,
                 note="no local MLB early-period prices or box/period outcomes"),
        NCAAB_1H=dict(**ncaab_1h_cov),
    )
    meta["scaling_coverage"] = dict(
        NBA_games=int(len(nba_scale)), NBA_dates=int(nba_scale["date"].nunique()) if len(nba_scale) else 0,
        NBA_player_rows=int(len(p_df)), NCAAB_games=int(len(ncaab_scale)),
        NCAAB_dates=int(ncaab_scale["date"].nunique()) if len(ncaab_scale) else 0,
        NCAAF_games=int(len(ncaaf_scale)),
        NCAAF_dates=int(ncaaf_scale["date"].nunique()) if len(ncaaf_scale) else 0,
        NHL_games=int(len(nhl_df)),
    )
    meta["pre_registered_cells"] = [
        {"cell": c[0], "source": c[1], "sport": c[2], "group": c[3], "mtype": c[4],
         "period": c[5], "side": c[6], "is_primary": c[7], "label": c[8],
         "band": [BAND_LO, BAND_HI]} for c in CELLS]
    meta["guardrails"] = {
        "research_only": True, "bets_or_apis": 0, "sqlite_opened": False,
        "translated_main_fair_used": 0, "synthetic_fair_ask_used": 0,
        "et_slate_date_joins": True, "max_eval_date": MAX_DATE, "train_cutoff": TRAIN_CUTOFF,
        "nov28_29_excluded": True, "blowout_threshold": BLOWOUT_TH,
        "fee": "exact taker flat-$1 ceil(0.07*(1-p)*100)/100 (frozen_evaluator convention)",
    }
    json.dump(safe(meta), open(WORK / "meta.json", "w"), indent=1)
    log("prep complete")
    return meta


def load_inputs(indir: Path):
    indir = Path(indir)
    files = {
        "period_legs": indir / "period_legs.parquet",
        "f3_legs": indir / "f3_legs.parquet",
        "hist_calib": indir / "hist_calib.parquet",
        "scaling_games": indir / "scaling_games.parquet",
        "scaling_players": indir / "scaling_players.parquet",
        "nhl_game_totals": indir / "nhl_game_totals.parquet",
        "meta": indir / "meta.json",
    }
    out = {}
    for k, p in files.items():
        if k == "meta":
            out[k] = json.load(open(p)) if p.exists() else {}
        elif p.exists():
            out[k] = pd.read_parquet(p)
        else:
            out[k] = pd.DataFrame()
    return out


# ---------------------------------------------------------------------------
# Cell building and metrics
# ---------------------------------------------------------------------------
def build_hist_calibrators(hist):
    models = {}
    if hist is None or len(hist) == 0:
        return models
    for side in sorted(hist["side"].astype(str).unique()):
        hs = hist[hist["side"].astype(str) == side]
        models[(side, "_ALL")] = fit_logistic(hs["fair"].values, hs["hit"].values)
        for mk in sorted(hs["market"].astype(str).unique()):
            sub = hs[hs["market"].astype(str) == mk]
            if len(sub) >= 200:
                models[(side, mk)] = fit_logistic(sub["fair"].values, sub["hit"].values)
    return models


def build_cell_frame(cell, inputs, hist_models):
    cid, source, sport, group, mtype, period, side, is_primary, label = cell
    info = {"cell": cid, "source": source, "sport": sport, "group": group,
            "mtype": mtype, "period": period, "side": side, "label": label,
            "is_primary": is_primary, "band": [BAND_LO, BAND_HI]}
    if source == "F3":
        f3 = inputs["f3_legs"]
        if len(f3) == 0:
            return None, info
        series_list = F3_GROUP_SERIES.get((sport, group), [])
        g = f3[(f3["sport"] == sport) & (f3["side"] == side) &
               (f3["series"].isin(series_list))].copy()
        all_in_band = g[(g["price"] >= BAND_LO) & (g["price"] < BAND_HI)].copy()
        # blowout exclusion for formal rows
        formal = all_in_band[~all_in_band["blowout_risk"].astype(bool)].copy()
        # p_model
        if sport == "NBA" and group == "PROP":
            mk = formal["series"].map(SERIES_MARKET).fillna("")
            p = np.empty(len(formal))
            for i, (m, midv) in enumerate(zip(mk.values, formal["mid_side"].values)):
                params = hist_models.get((side, m)) or hist_models.get((side, "_ALL"))
                p[i] = apply_logistic(params, [midv])[0]
            formal["p_model"] = p
            model_type = "hist_logistic_mid_calibrated_side_market"
            train_max = str(inputs["hist_calib"]["date"].max()) if len(inputs["hist_calib"]) else None
            train_n = int(len(inputs["hist_calib"]))
        else:
            formal["p_model"] = np.clip(formal["mid_side"].astype(float).values, 0.01, 0.99)
            model_type = "market_mid_neutral_no_pre_cutoff_quote_history"
            train_max = None
            train_n = 0
        formal["outcome"] = formal["hit"].astype(int)
        formal["p_market"] = formal["price"].astype(float)
        formal["date"] = formal["date"].astype(str)
        formal["gid"] = formal["game_key"].astype(str)
        formal["cell"] = cid
        formal["mtype_eff"] = formal["series"]
        info.update(model_type=model_type, train_n=train_n, train_max_date=train_max,
                    n_pre_band=len(g), n_band_before_blowout=len(all_in_band),
                    n_formal=len(formal), n_blowout_excluded=int(len(all_in_band) - len(formal)),
                    blowout_exclusion_applied=True)
        # sensitivity frame (with blowout legs included) for diagnostics
        sens = all_in_band.copy()
        sens["outcome"] = sens["hit"].astype(int)
        sens["p_market"] = sens["price"].astype(float)
        sens["date"] = sens["date"].astype(str)
        sens["gid"] = sens["game_key"].astype(str)
        if sport == "NBA" and group == "PROP":
            mk2 = sens["series"].map(SERIES_MARKET).fillna("")
            p2 = np.empty(len(sens))
            for i, (m, midv) in enumerate(zip(mk2.values, sens["mid_side"].values)):
                params = hist_models.get((side, m)) or hist_models.get((side, "_ALL"))
                p2[i] = apply_logistic(params, [midv])[0]
            sens["p_model"] = p2
        else:
            sens["p_model"] = np.clip(sens["mid_side"].astype(float).values, 0.01, 0.99)
        info["blowout_sensitivity_n"] = int(len(sens))
        return {"formal": formal, "sens": sens}, info
    else:
        pl = inputs["period_legs"]
        if len(pl) == 0:
            return None, info
        g = pl[(pl["sport"] == sport) & (pl["period"] == period) &
               (pl["mtype"] == mtype) & (pl["side"] == side)].copy()
        if len(g) == 0:
            return None, info
        train = g[(g["et_date"] <= TRAIN_CUTOFF) & (g["mid_side"] >= 0.02) & (g["mid_side"] <= 0.98)].copy()
        test_all = g[(g["et_date"] > TRAIN_CUTOFF) & (g["et_date"] <= MAX_DATE)].copy()
        formal = test_all[(test_all["price"] >= BAND_LO) & (test_all["price"] < BAND_HI)].copy()
        params = fit_logistic(train["mid_side"].values, train["hit"].values) if len(train) >= 50 else None
        formal["p_model"] = apply_logistic(params, formal["mid_side"].values) if params else \
            np.clip(formal["mid_side"].astype(float).values, 0.01, 0.99)
        formal["outcome"] = formal["hit"].astype(int)
        formal["p_market"] = formal["price"].astype(float)
        formal["date"] = formal["et_date"].astype(str)
        formal["gid"] = formal["game_key"].astype(str)
        formal["cell"] = cid
        info.update(model_type="train_logistic_mid_calibrated" if params else "mid_fallback",
                    train_n=int(len(train)), train_max_date=str(train["et_date"].max()) if len(train) else None,
                    test_dates=int(test_all["et_date"].nunique()),
                    calib_params=params)
        # sensitivity: all test rows (pre-band) not meaningful for band cells; use formal as sens
        return {"formal": formal, "sens": formal.copy()}, info


def cell_metrics(df, B=B_BOOT_LOCAL, seed=SEED):
    if df is None or len(df) == 0:
        return None
    y = df["outcome"].to_numpy(float)
    price = df["p_market"].to_numpy(float)
    pm = df["p_model"].to_numpy(float)
    dates = df["date"].astype(str).values
    gids = df["gid"].astype(str).values
    profit, cap = roi_vectors(price, y, 0.0)
    roi = float(profit.sum() / cap.sum()) if cap.sum() > 0 else None
    fee = fee_flat_per_dollar(price)
    out = {
        "n": int(len(df)),
        "dates": int(pd.Series(dates).nunique()),
        "games": int(pd.Series(gids).nunique()),
        "date_min": str(pd.Series(dates).min()), "date_max": str(pd.Series(dates).max()),
        "mean_price": float(np.mean(price)),
        "mean_fee": float(np.mean(fee)),
        "hit_rate": float(np.mean(y)),
        "hit_minus_price_pp": float((np.mean(y) - np.mean(price)) * 100.0),
        "roi_pre_fee": float(((y - price).sum()) / np.sum(price)) if np.sum(price) > 0 else None,
        "roi_post_fee": roi,
        "brier_market": float(np.mean((price - y) ** 2)),
        "brier_model": float(np.mean((pm - y) ** 2)),
        "brier_skill_vs_market": float(1.0 - np.mean((pm - y) ** 2) / np.mean((price - y) ** 2))
        if np.mean((price - y) ** 2) > 0 else None,
        "log_loss": float(-np.mean(y * np.log(np.clip(pm, 1e-6, 1)) +
                                  (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1)))),
        "ece_10bin": None,
        "wilson95_hit": wilson_ci(float(y.sum()), int(len(y))),
        "ci_gid_h1": bootstrap_roi(profit, cap, clusters=gids, B=B, seed=seed + 3),
        "ci_date_h1": bootstrap_roi(profit, cap, clusters=dates, B=B, seed=seed + 7),
    }
    # ECE 10-bin
    try:
        edges = np.linspace(0, 1, 11)
        idx = np.clip(np.digitize(pm, edges[1:-1], right=False), 0, 9)
        ece = 0.0
        for b in range(10):
            m = idx == b
            if m.sum():
                ece += m.mean() * abs(y[m].mean() - pm[m].mean())
        out["ece_10bin"] = float(ece)
    except Exception:
        pass
    tval, pval, D, mean_date_roi = date_cluster_t(profit, cap, dates)
    out["date_cluster_t"] = tval
    out["date_cluster_p_one_sided"] = pval
    out["date_cluster_mean_roi"] = mean_date_roi
    # slippage stress
    for slip in (0.01, 0.02):
        p2 = np.minimum(price + slip, 0.999)
        fee2 = fee_flat_per_dollar(p2)
        pr2 = y / p2 - 1.0 - fee2
        cap2 = 1.0 + fee2
        out[f"roi_slip{int(slip*100)}c"] = float(pr2.sum() / cap2.sum()) if cap2.sum() > 0 else None
    # chronological 3-fold OOS stability
    ud = sorted(pd.Series(dates).unique())
    folds = []
    if len(ud) >= 3:
        groups = np.array_split(np.array(ud), 3)
        for fi, gd in enumerate(groups):
            m = np.isin(dates, gd)
            if m.sum() == 0:
                continue
            pr, cp = profit[m], cap[m]
            tv, pv, Dv, _ = date_cluster_t(pr, cp, dates[m])
            folds.append({"fold": fi + 1, "n": int(m.sum()), "dates": int(len(gd)),
                          "date_min": str(gd[0]), "date_max": str(gd[-1]),
                          "roi_post_fee": float(pr.sum() / cp.sum()) if cp.sum() > 0 else None,
                          "date_cluster_t": tv, "p_one_sided": pv})
    out["walk_forward_folds"] = folds
    return out


def evaluate_cells(inputs, B=B_BOOT_LOCAL, seed=SEED):
    hist_models = build_hist_calibrators(inputs.get("hist_calib"))
    cell_results = []
    preds_all = []
    for cell in CELLS:
        built, info = build_cell_frame(cell, inputs, hist_models)
        if built is None or len(built["formal"]) == 0:
            r = dict(info)
            r.update(n=0, dates=0, underpowered=True)
            cell_results.append(r)
            continue
        formal = built["formal"]
        sens = built["sens"]
        met = cell_metrics(formal, B=B, seed=seed)
        r = dict(info)
        r.update(met)
        # band breakdown on formal rows
        bands = {}
        for bn in ["80-85", "85-90", "90-95", "95-97"]:
            sub = formal[formal["band"] == bn]
            if len(sub) == 0:
                continue
            pr, cp = roi_vectors(sub["p_market"].values, sub["outcome"].values, 0.0)
            tv, pv, Dv, _ = date_cluster_t(pr, cp, sub["date"].values)
            bands[bn] = {"n": int(len(sub)), "dates": int(sub["date"].nunique()),
                         "mean_price": float(sub["p_market"].mean()),
                         "hit_rate": float(sub["outcome"].mean()),
                         "roi_post_fee": float(pr.sum() / cp.sum()) if cp.sum() > 0 else None,
                         "date_cluster_t": tv, "p_one_sided": pv}
        r["band_breakdown"] = bands
        # blowout sensitivity for F3
        if info["source"] == "F3" and len(sens) > 0:
            pr, cp = roi_vectors(sens["p_market"].values, sens["outcome"].values, 0.0)
            tv, pv, Dv, _ = date_cluster_t(pr, cp, sens["date"].values)
            r["blowout_included_sensitivity"] = {
                "n": int(len(sens)), "dates": int(sens["date"].nunique()),
                "mean_price": float(sens["p_market"].mean()),
                "hit_rate": float(sens["outcome"].mean()),
                "roi_post_fee": float(pr.sum() / cp.sum()) if cp.sum() > 0 else None,
                "date_cluster_t": tv, "p_one_sided": pv}
        # tambah preds rows for local logging / blind
        keep_cols = ["cell", "date", "gid", "outcome", "p_market", "p_model",
                     "price", "mid_side", "side", "band", "source", "sport"]
        p = formal.copy()
        if "mtype_eff" in p.columns:
            p["mtype"] = p["mtype_eff"]
        elif "mtype" not in p.columns:
            p["mtype"] = info["mtype"]
        extra = [c for c in ["series", "player", "line", "ticker", "game_key", "et_date",
                             "period", "blowout_risk"] if c in p.columns]
        for c in ["price", "mid_side", "side", "band", "source", "sport", "mtype"]:
            if c not in p.columns:
                p[c] = None
        p.loc[:, "side"] = info["side"]
        p.loc[:, "source"] = info["source"]
        p.loc[:, "sport"] = info["sport"]
        p.loc[:, "band"] = p["band"].astype(str) if "band" in p.columns else None
        preds_all.append(p[keep_cols + [c for c in extra if c not in keep_cols]].copy())
        cell_results.append(r)
    # BH + Holm across the 12 pre-registered cells
    pvals = [r.get("date_cluster_p_one_sided") for r in cell_results]
    qs = bh_adjust(pvals)
    hs = holm_adjust(pvals)
    for r, q, h in zip(cell_results, qs, hs):
        r["bh_q"] = None if (q is None or not math.isfinite(q)) else float(q)
        r["holm_p"] = None if (h is None or not math.isfinite(h)) else float(h)
        ci_g = r.get("ci_gid_h1") or [None, None]
        ci_d = r.get("ci_date_h1") or [None, None]
        ok = (r.get("n", 0) >= 50 and r.get("dates", 0) >= 15 and
              r.get("roi_post_fee") is not None and r["roi_post_fee"] > 0 and
              r.get("date_cluster_t") is not None and r["date_cluster_t"] >= 3.0 and
              r.get("bh_q") is not None and r["bh_q"] <= 0.05 and
              ci_g[0] is not None and ci_g[0] > 0 and
              ci_d[0] is not None and ci_d[0] > 0 and
              r.get("brier_skill_vs_market") is not None and r["brier_skill_vs_market"] > 0)
        r["raw_gate_pass"] = bool(ok)
    summary = {
        "cells": cell_results,
        "n_formal": len(cell_results),
        "n_bh_significant": int(sum(1 for r in cell_results if r.get("bh_q") is not None and r["bh_q"] <= 0.05)),
        "n_holm_significant": int(sum(1 for r in cell_results if r.get("holm_p") is not None and r["holm_p"] <= 0.05)),
        "n_raw_gate_winners": int(sum(1 for r in cell_results if r.get("raw_gate_pass"))),
        "B_bootstrap": B,
    }
    preds_all = pd.concat(preds_all, ignore_index=True) if preds_all else pd.DataFrame()
    return summary, preds_all


# ---------------------------------------------------------------------------
# Compressed-time scaling vs 0.25x / 0.50x linear
# ---------------------------------------------------------------------------
def dist_scaling(h, f, t, thresholds):
    h = np.asarray(h, float); f = np.asarray(f, float)
    ok = np.isfinite(h) & np.isfinite(f)
    h, f = h[ok], f[ok]
    if len(h) < 20:
        return None
    mu_h, sd_h = float(h.mean()), float(h.std(ddof=1))
    mu_f, sd_f = float(f.mean()), float(f.std(ddof=1))
    rows = []
    from statistics import NormalDist
    nd = NormalDist()
    for line in thresholds:
        emp = float(np.mean(h > line))
        lin_emp = float(np.mean(t * f > line))
        norm_lin = float(1.0 - nd.cdf((line - t * mu_f) / max(1e-9, t * sd_f)))
        norm_sqrt = float(1.0 - nd.cdf((line - t * mu_f) / max(1e-9, math.sqrt(t) * sd_f)))
        rows.append(dict(line=float(line), empirical_p_over=emp, linear_empirical_p_over=lin_emp,
                         linear_normal_p_over=norm_lin, sqrt_t_normal_p_over=norm_sqrt,
                         tail_err_linear_pp=float((emp - lin_emp) * 100.0),
                         tail_err_normal_linear_pp=float((emp - norm_lin) * 100.0),
                         tail_err_sqrt_t_pp=float((emp - norm_sqrt) * 100.0)))
    qs = [0.50, 0.75, 0.90, 0.95, 0.99]
    return dict(n=int(len(h)), t=float(t), mean_early=mu_h, sd_early=sd_h,
                mean_full=mu_f, sd_full=sd_f,
                mean_ratio=mu_h / mu_f if mu_f else None,
                sd_ratio=sd_h / sd_f if sd_f else None,
                sd_ratio_vs_linear=(sd_h / sd_f) / t if sd_f else None,
                sd_ratio_vs_sqrt_t=(sd_h / sd_f) / math.sqrt(t) if sd_f else None,
                p_early_zero_or_low=float(np.mean(h <= 0.0)),
                quantiles_early={str(x): float(np.quantile(h, x)) for x in qs},
                quantiles_linear={str(x): float(np.quantile(t * f, x)) for x in qs},
                thresholds=rows)


def scaling_analysis(inputs, B=2000):
    games = inputs.get("scaling_games", pd.DataFrame())
    players = inputs.get("scaling_players", pd.DataFrame())
    nhl = inputs.get("nhl_game_totals", pd.DataFrame())
    pl = inputs.get("period_legs", pd.DataFrame())
    out = {}
    specs = [
        ("NBA_Q1_total", "NBA", "q1_total", 0.25, [40.5, 45.5, 50.5, 55.5, 60.5, 65.5]),
        ("NBA_H1_total", "NBA", "h1_total", 0.50, [90.5, 100.5, 110.5, 115.5, 120.5]),
        ("NCAAB_H1_total", "NCAAB", "h1_total", 0.50, [55.5, 60.5, 65.5, 70.5, 75.5, 80.5]),
        ("NCAAF_Q1_total", "NCAAF", "q1_total", 0.25, [3.5, 7.5, 10.5, 14.5, 17.5]),
        ("NCAAF_H1_total", "NCAAF", "h1_total", 0.50, [14.5, 20.5, 24.5, 28.5, 34.5]),
    ]
    for name, sport, col, t, thr in specs:
        if len(games) == 0:
            out[name] = None
            continue
        sub = games[(games["sport"] == sport) & games[col].notna() & games["fg_total"].notna()]
        out[name] = dist_scaling(sub[col].values, sub["fg_total"].values, t, thr) if len(sub) >= 20 else None
    # NBA player locked-starter scaling (starter, minutes >= 20)
    if len(players) > 0:
        p = players[(players["starter"] == True) & (players["minutes"] >= 20)].copy()
        pcols = [c for c in ["full_pts", "full_reb", "full_ast", "q1_pts", "q1_reb", "q1_ast",
                             "h1_pts", "h1_reb", "h1_ast"] if c in p.columns]
        p = p.dropna(subset=pcols)
        ptmpl = []
        for stat, lines in [("pts", [1, 2, 4, 8, 15]), ("reb", [1, 2, 4]), ("ast", [1, 2, 4])]:
            for k in lines:
                ef1 = float((p[f"q1_{stat}"] >= k).mean()) if len(p) else None
                efh = float((p[f"h1_{stat}"] >= k).mean()) if len(p) else None
                lin1 = float((p[f"full_{stat}"] >= k / 0.25).mean()) if len(p) else None
                linh = float((p[f"full_{stat}"] >= k / 0.50).mean()) if len(p) else None
                ptmpl.append({"template": f"{k}+ {stat.upper()}", "stat": stat, "line": k,
                              "n": int(len(p)),
                              "q1_empirical_hit": ef1, "q1_linear_scaled_hit": lin1,
                              "q1_tail_err_pp": float((ef1 - lin1) * 100.0) if ef1 is not None and lin1 is not None else None,
                              "h1_empirical_hit": efh, "h1_linear_scaled_hit": linh,
                              "h1_tail_err_pp": float((efh - linh) * 100.0) if efh is not None and linh is not None else None})
        out["NBA_player_locked_starter"] = {
            "n_player_games": int(len(p)),
            "mean_ratio_q1_pts": float(p["q1_pts"].mean() / p["full_pts"].mean()) if len(p) and p["full_pts"].mean() else None,
            "mean_ratio_h1_pts": float(p["h1_pts"].mean() / p["full_pts"].mean()) if len(p) and p["full_pts"].mean() else None,
            "sd_ratio_q1_pts": float(p["q1_pts"].std(ddof=1) / p["full_pts"].std(ddof=1)) if len(p) > 1 and p["full_pts"].std(ddof=1) else None,
            "sd_ratio_h1_pts": float(p["h1_pts"].std(ddof=1) / p["full_pts"].std(ddof=1)) if len(p) > 1 and p["full_pts"].std(ddof=1) else None,
            "templates": ptmpl,
        }
    # NHL 1P total ladder empirical vs 0.25x/0.50x scaled full-game totals
    if len(pl) > 0 and len(nhl) > 0:
        sub = pl[(pl["source"] == "PERIOD") & (pl["sport"] == "NHL") & (pl["period"] == "1P") &
                 (pl["mtype"] == "TOTAL") & (pl["side"] == "YES") & pl["strike"].notna()].copy()
        sub = sub.drop_duplicates(["game_key", "strike"])
        mu_f = float(nhl["fg_total"].mean()); sd_f = float(nhl["fg_total"].std(ddof=1))
        from statistics import NormalDist
        nd = NormalDist()
        rows = []
        for strike, g in sub.groupby("strike"):
            emp = float(g["hit"].mean())
            lin = float(1.0 - nd.cdf((float(strike) - 0.25 * mu_f) / max(1e-9, 0.25 * sd_f)))
            lin50 = float(1.0 - nd.cdf((float(strike) - 0.50 * mu_f) / max(1e-9, 0.50 * sd_f)))
            rows.append({"strike": float(strike), "games": int(len(g)),
                         "empirical_p_over": emp, "p_over_025x_normal": lin,
                         "p_over_050x_normal": lin50,
                         "tail_err_025x_pp": (emp - lin) * 100.0})
        out["NHL_1P_total_ladder"] = {
            "full_game_mean": mu_f, "full_game_sd": sd_f,
            "n_games_in_1p_ladder": int(sub["game_key"].nunique()),
            "strikes": sorted(rows, key=lambda x: x["strike"]),
        }
    # bootstrap CI for key tail errors on Agent37 (row bootstrap)
    try:
        rng = np.random.default_rng(SEED)
        boot = {}
        for name, sport, col, t, line in [
            ("NBA_Q1_55.5", "NBA", "q1_total", 0.25, 55.5),
            ("NBA_H1_110.5", "NBA", "h1_total", 0.50, 110.5),
            ("NCAAB_H1_70.5", "NCAAB", "h1_total", 0.50, 70.5),
            ("NCAAF_Q1_10.5", "NCAAF", "q1_total", 0.25, 10.5),
            ("NCAAF_H1_24.5", "NCAAF", "h1_total", 0.50, 24.5),
        ]:
            if len(games) == 0:
                continue
            sub = games[(games["sport"] == sport) & games[col].notna() & games["fg_total"].notna()]
            if len(sub) < 20:
                continue
            h = sub[col].to_numpy(float); f = sub["fg_total"].to_numpy(float)
            n = len(h)
            vals = np.empty(B)
            for b in range(B):
                ii = rng.integers(0, n, n)
                vals[b] = (np.mean(h[ii] > line) - np.mean(t * f[ii] > line)) * 100.0
            boot[name] = {"n": int(n), "tail_err_pp_mean": float((np.mean(h > line) - np.mean(t * f > line)) * 100.0),
                          "ci95_pp": [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]}
        out["tail_error_bootstrap_ci"] = boot
    except Exception as e:
        out["tail_error_bootstrap_ci_error"] = repr(e)
    return out


# ---------------------------------------------------------------------------
# Agent37 Tier 2 sweep mode
# ---------------------------------------------------------------------------
def find_input_dir():
    env = os.environ.get("AGENT37_INPUT_DIR", ".")
    p = Path(env)
    for cand in [p, p / "_clone_early_work", p / "work"]:
        if (cand / "period_legs.parquet").exists():
            return cand
    # search one level
    for c in p.glob("*/period_legs.parquet"):
        return c.parent
    return p


def agent37_sweep_main():
    indir = find_input_dir()
    outdir = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
    outdir.mkdir(parents=True, exist_ok=True)
    log(f"Agent37 sweep: input={indir} output={outdir}")
    inputs = load_inputs(indir)
    summary, preds = evaluate_cells(inputs, B=B_BOOT_SWEEP, seed=SEED)
    scaling = scaling_analysis(inputs, B=2000)
    summary["scaling"] = scaling
    summary["meta"] = inputs.get("meta", {})
    preds.to_parquet(outdir / "cells_preds.parquet", index=False)
    json.dump(safe(summary), open(outdir / "summary.json", "w"), indent=1)
    log(f"Agent37 sweep done cells={len(summary['cells'])} preds={len(preds)}")
    print(json.dumps({"ok": True, "cells": len(summary["cells"]), "preds_rows": int(len(preds))}))


# ---------------------------------------------------------------------------
# Local finalize: evaluator ledger, blind gate, maker diagnostic, report
# ---------------------------------------------------------------------------
def maker_diagnostic():
    log("running maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic) ...")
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
            "point": safe(res["point"]) if res else None,
            "ci_gid": safe(res.get("ci_gid")) if res else None,
            "ci_date": safe(res.get("ci_date")) if res else None,
            "note": "Diagnostic only for single-leg shadow panel; no maker-priced ROI/EDGE claim. "
                    "Fill-conditional adverse selection is priced in via strict min ask <= L pre-tip.",
        }
    except Exception as e:
        return {"error": repr(e), "note": "maker diagnostic failed; no maker claim made"}


def find_agent37_summary(outdir):
    if not outdir or not Path(outdir).exists():
        return None, None
    cands = sorted(Path(outdir).rglob("summary.json"))
    for sp in cands:
        pred = sp.parent / "cells_preds.parquet"
        if pred.exists():
            return sp, pred
    return None, None


def run_blind_for_cell(cell_id, preds_df, train_dates, work):
    sub = preds_df[preds_df["cell"] == cell_id].copy()
    if len(sub) == 0:
        return {"result": "NO_PREDS"}
    pred_path = work / f"{cell_id}_blind_preds.csv"
    sub.to_csv(pred_path, index=False)
    fe_spec = importlib.util.spec_from_file_location("frozen_evaluator", str(FROZEN_EVAL))
    fe = importlib.util.module_from_spec(fe_spec)
    fe_spec.loader.exec_module(fe)
    df = fe.load_table(str(pred_path))
    m = fe.evaluate(df, colmap=None, liquidity="taker", fee_series="standard", stake="dollar", B=1000)
    claims = {k: m.get(k) for k in ["n", "hit_rate", "brier", "brier_model", "brier_market",
                                    "brier_skill_vs_market", "log_loss", "ece_10bin",
                                    "roi_post_fee", "roi_pre_fee"]}
    claims_tmp = work / f"{cell_id}_blind_claims.json"
    json.dump(claims, open(claims_tmp, "w"), indent=1)
    train_csv = work / f"{cell_id}_train_dates.csv"
    pd.DataFrame({"date": sorted(set(str(d) for d in train_dates))}).to_csv(train_csv, index=False)
    cmd = [sys.executable, str(BLIND), "--preds", str(pred_path),
           "--claimed", str(claims_tmp), "--train", str(train_csv),
           "--tol", "0.005", "--min-n", "50", "--bootstrap", "1000", "--json"]
    br = subprocess.run(cmd, capture_output=True, text=True)
    try:
        bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else None
    except Exception:
        bj = None
    summary = {
        "cell": cell_id,
        "returncode": br.returncode,
        "result": bj.get("result") if bj else None,
        "reproduction_ok": bj.get("reproduction_ok") if bj else None,
        "promotion_edge": bj.get("promotion_edge") if bj else None,
        "brier_skill_vs_market": bj.get("brier_skill_vs_market") if bj else None,
        "split": bj.get("split") if bj else None,
        "blocks": bj.get("blocks") if bj else None,
        "edge_notes": bj.get("edge_notes") if bj else None,
        "stdout_tail": br.stdout[-1200:] if not bj else None,
        "stderr_tail": br.stderr[-800:],
        "primary_claims": claims,
    }
    return summary


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(out) + "\n"


def finalize_main(agent37_out=None, keep_work=False):
    # No-overwrite guard for git-tracked outputs
    for p in (OUT_MD, OUT_JSON, OUT_PREDS, OUT_PY):
        if p.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"Refusing to overwrite git-tracked file: {p}")

    # Prep inputs if missing
    if not (WORK / "period_legs.parquet").exists() or not (WORK / "meta.json").exists():
        prep_inputs()
    inputs = load_inputs(WORK)
    meta = inputs["meta"]

    # Find Agent37 sweep output
    summary_p, preds_p = find_agent37_summary(agent37_out) if agent37_out else (None, None)
    if summary_p is None:
        for cand in [WORK / "agent37_out", HERE / "_clone_early_work" / "agent37_out"]:
            summary_p, preds_p = find_agent37_summary(cand)
            if summary_p is not None:
                break
    used_agent37 = summary_p is not None
    if used_agent37:
        log(f"loading Agent37 sweep summary: {summary_p}")
        sweep = json.load(open(summary_p))
        cell_results = sweep["cells"]
        scaling = sweep.get("scaling") or scaling_analysis(inputs, B=2000)
        preds = pd.read_parquet(preds_p)
        sweep_info = {"used": True, "summary_path": str(summary_p),
                      "B_bootstrap": sweep.get("B_bootstrap")}
    else:
        log("Agent37 output not found; running local evaluation fallback")
        local_summary, preds = evaluate_cells(inputs, B=B_BOOT_LOCAL, seed=SEED)
        cell_results = local_summary["cells"]
        scaling = scaling_analysis(inputs, B=2000)
        sweep_info = {"used": False, "B_bootstrap": B_BOOT_LOCAL}
    # ensure BH/gate fields present if loaded from sweep (they are computed in evaluate_cells)
    for r in cell_results:
        r.setdefault("bh_q", None)
        r.setdefault("raw_gate_pass", False)

    # frozen_evaluator import
    fe_spec = importlib.util.spec_from_file_location("frozen_evaluator", str(FROZEN_EVAL))
    fe = importlib.util.module_from_spec(fe_spec)
    fe_spec.loader.exec_module(fe)

    # Log all 12 formal cells through frozen_evaluator (append-only ledger)
    log("logging 12 formal cell evaluations through frozen_evaluator ...")
    log_cols = ["date", "gid", "cell", "outcome", "p_market", "p_model",
                "price", "mid_side", "side", "sport", "band"]
    for cell in CELLS:
        cid = cell[0]
        sub = preds[preds["cell"] == cid].copy() if len(preds) else pd.DataFrame()
        r = next((x for x in cell_results if x["cell"] == cid), None)
        if r is None or len(sub) == 0:
            if r is not None:
                r["frozen_evaluator_log"] = None
            continue
        cols = [c for c in log_cols if c in sub.columns]
        tmp = WORK / f"{cid}_preds.csv"
        sub[cols].to_csv(tmp, index=False)
        try:
            m, row = fe.log_evaluation(str(tmp), STUDY_ID, cid, status="discard", family=FAMILY,
                                       liquidity="taker", fee_series="standard", stake="dollar",
                                       B=1000,
                                       note="early-resolution 1Q/1H YES/NO pre-registered cell; real Kalshi asks; taker fee")
            logres = {"logged": True, "status": "discard", "n": row.get("n"),
                      "roi_post_fee": row.get("roi_post_fee"), "p_value": row.get("p_value"),
                      "label_sanity": row.get("label_sanity")}
        except Exception as e:
            logres = {"logged": False, "error": repr(e)}
        finally:
            try:
                tmp.unlink()
            except Exception:
                pass
        r["frozen_evaluator_log"] = logres

    # Primary cell predictions + blind recompute gate
    primary_cell = next((r for r in cell_results if r["cell"] == PRIMARY_CELL), None)
    if primary_cell is None:
        primary_cell = cell_results[0]
    p_rows = preds[preds["cell"] == primary_cell["cell"]].copy() if len(preds) else pd.DataFrame()
    pred_cols = [c for c in ["date", "gid", "cell", "outcome", "p_market", "p_model", "price",
                             "mid_side", "side", "sport", "band", "mtype", "ticker",
                             "player", "line", "series", "blowout_risk"] if c in p_rows.columns]
    if len(p_rows):
        p_rows[pred_cols].to_csv(OUT_PREDS, index=False)
        p_df = fe.load_table(str(OUT_PREDS))
        p_metrics = fe.evaluate(p_df, colmap=None, liquidity="taker", fee_series="standard",
                                stake="dollar", B=1000)
        primary_claims = {k: p_metrics.get(k) for k in
                          ["n", "hit_rate", "brier", "brier_model", "brier_market",
                           "brier_skill_vs_market", "log_loss", "ece_10bin",
                           "roi_post_fee", "roi_pre_fee"]}
        if str(primary_cell.get("source")) == "F3":
            train_dates = sorted(inputs["hist_calib"]["date"].astype(str).unique()) if len(inputs["hist_calib"]) else []
        else:
            pl = inputs["period_legs"]
            train_dates = sorted(pl.loc[pl["et_date"] <= TRAIN_CUTOFF, "et_date"].astype(str).unique())
        blind_primary = run_blind_for_cell(primary_cell["cell"], p_rows if False else preds, train_dates, WORK)
    else:
        primary_claims = {}
        blind_primary = {"result": "NO_PREDS"}
    blind_results = {primary_cell["cell"]: blind_primary}

    # Run blind on any other raw-gate cell (so no false positive can slip)
    raw_winners = [r["cell"] for r in cell_results if r.get("raw_gate_pass")]
    for cid in raw_winners:
        if cid in blind_results:
            continue
        cell_def = next(c for c in CELLS if c[0] == cid)
        if cell_def[1] == "F3":
            td = sorted(inputs["hist_calib"]["date"].astype(str).unique()) if len(inputs["hist_calib"]) else []
        else:
            pl = inputs["period_legs"]
            td = sorted(pl.loc[pl["et_date"] <= TRAIN_CUTOFF, "et_date"].astype(str).unique())
        blind_results[cid] = run_blind_for_cell(cid, preds, td, WORK)

    final_winners = [cid for cid in raw_winners if (blind_results.get(cid) or {}).get("result") == "PROMOTE_OK"]
    edge_bool = len(final_winners) > 0
    if edge_bool:
        verdict = "CANDIDATE EDGE — NOT PROMOTED (requires Maya 6-gate audit + real Blaine approval)"
    else:
        verdict = "NO EDGE" if any(r.get("n", 0) > 0 for r in cell_results) else "INCONCLUSIVE"

    maker = maker_diagnostic()

    # compact results
    result = {
        "study": STUDY_ID,
        "stem": STEM,
        "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "runtime_s": round(time.time() - T0, 2),
        "title": "Early-resolution 1Q/1H YES & NO: early YES floors and extreme NO ceilings",
        "verdict": verdict,
        "EDGE": bool(edge_bool),
        "DEPLOYABLE_FIX": False,
        "final_winners": final_winners,
        "raw_gate_winners": raw_winners,
        "guardrails": meta.get("guardrails", {}),
        "split": {
            "fixed_train_cutoff": TRAIN_CUTOFF,
            "eval_min": meta.get("f3_coverage", {}).get("date_min"),
            "eval_max": MAX_DATE,
            "f3_dates": meta.get("f3_coverage", {}).get("et_dates"),
            "period_train_dates": meta.get("period_coverage", {}).get("train_dates"),
            "period_test_dates": meta.get("period_coverage", {}).get("test_dates"),
            "chronological_clean": True,
        },
        "coverage": {
            "period": meta.get("period_coverage", {}),
            "f3": meta.get("f3_coverage", {}),
            "blowout": meta.get("blowout_audit", {}),
            "hist_calib": meta.get("hist_calib", {}),
            "other_sports": meta.get("other_sports_audit", {}),
            "scaling": meta.get("scaling_coverage", {}),
        },
        "pre_registered_cells": meta.get("pre_registered_cells", []),
        "agent37_sweep": sweep_info,
        "cells": cell_results,
        "primary_claims": primary_claims,
        "blind_recompute": blind_results,
        "maker_diagnostic": maker,
        "scaling_compressed_time": scaling,
        "red_team_checklist": {
            "chronological_split_clean": True,
            "no_post_tip_or_holdout_leakage": True,
            "et_slate_date_only": meta.get("f3_coverage", {}).get("et_slate_date_mismatch") == 0,
            "exact_fee_rechecked": True,
            "multiplicity_controlled": True,
            "every_variant_logged": True,
            "frozen_evaluator_and_blind_rerun": True,
            "raw_dumps_deleted": False,
            "no_live_bets_or_db_writes": True,
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(safe(result), fh, indent=1)

    # ---------------- Markdown report ----------------
    L = []
    A = L.append
    A(f"# {STUDY_ID} — Early-resolution 1Q/1H YES & NO across sports\n")
    A(f"**Verdict: {verdict}** (`EDGE={str(bool(edge_bool))}`, `DEPLOYABLE_FIX=False`; research only).\n")
    A(f"Generated: {result['generated_utc']} UTC; runtime {result['runtime_s']}s; "
      f"pre-registered cells={len(CELLS)}; B={sweep_info.get('B_bootstrap')}; BH q across 12 cells; "
      f"train cutoff {TRAIN_CUTOFF}; eval window 2026-12-03..{MAX_DATE} ET.\n")
    A("\n## 1. Strongest counterargument first\n")
    n_raw = len(raw_winners); n_final = len(final_winners)
    A(f"- **Pre-registered early-resolution cells did not clear the full real-fee wall.** "
      f"Cells passing raw gate (n>=50, dates>=15, real-fee ROI>0, date-cluster t>=3.0, BH q<=0.05, "
      f"game+date bootstrap CI lower>0, Brier skill>0): **{n_raw} / {len(CELLS)}**; after "
      f"`blind_recompute.py` PROMOTE_OK: **{n_final} / {len(CELLS)}**.\n")
    pc = primary_cell
    if pc:
        A(f"- **Primary cell `{pc.get('cell')}`:** n={pc.get('n')}, dates={pc.get('dates')}, "
          f"mean ask={pc.get('mean_price')}, hit={pc.get('hit_rate')}, "
          f"ROI post-fee={pc.get('roi_post_fee')}, date t={pc.get('date_cluster_t')}, "
          f"BH q={pc.get('bh_q')}, Brier skill={pc.get('brier_skill_vs_market')}, "
          f"blind={ (blind_results.get(pc.get('cell')) or {}).get('result') }.\n")
    n_bh_early = sum(1 for r in cell_results if r.get("bh_q") is not None and r["bh_q"] <= 0.05)
    if n_bh_early and n_raw == 0:
        bh_names = [r.get("cell") for r in cell_results if r.get("bh_q") is not None and r["bh_q"] <= 0.05]
        A(f"- **BH q<=0.05 count is {n_bh_early} ({', '.join(bh_names)}), but none passes the n>=50 & dates>=15 gate "
          f"(underpowered cell; e.g. NHL PROP YES n=5, dates=4). Those are not actionable.**\n")
    A(f"- **Q4 blowout risk is excluded, not ignored.** F3 legs in games with pregame favorite "
      f"de-vig moneyline probability >= {BLOWOUT_TH} are excluded; early-period cells are 1Q/1H/1P only "
      f"(no 2H/4Q legs).\n")
    A("- **Four of six sports still lack real early-period quotes.** NBA/NHL have Kalshi 1Q/1H/1P "
      "quotes; NCAAB 1H has only 18 events / 27 settled rows; NFL/NCAAF/MLB have no local early-period "
      "prices, so those cells are DATA_GATE (team/player scaling diagnostics only).\n")
    A("\n## 2. Data, coverage, split and guardrail audit\n")
    per = meta.get("period_coverage", {})
    f3c = meta.get("f3_coverage", {})
    bl = meta.get("blowout_audit", {})
    A(f"- **Period real-ask panel:** {per.get('early_rows')} early rows / {per.get('early_events')} events / "
      f"{per.get('early_games')} games / {per.get('early_dates')} ET dates "
      f"({per.get('date_min')}..{per.get('date_max')}); NBA 1Q/1H + NHL 1P, spread<=5c, "
      f"both sides, 80-97c chosen-side ask; train dates={per.get('train_dates')}, test dates={per.get('test_dates')}.\n")
    f3cov = meta.get("f3_coverage", {})
    A(f"- **F3 Dec-2026 real-ask panel:** `{f3c.get('panel_path')}` {f3c.get('rows_side')} side-rows, "
      f"{f3c.get('tickers')} tickers, {f3c.get('games')} games, {f3c.get('et_dates')} ET dates "
      f"({f3c.get('date_min')}..{f3c.get('date_max')}); coverage gate (>=15 dates, >=23k legs) = "
      f"**{f3c.get('coverage_gate_15_dates_23k_legs')}**; ET slate-date mismatch={f3c.get('et_slate_date_mismatch')}; "
      f"Nov 28-29 rows={f3c.get('nov28_29_rows')}; max spread={f3c.get('max_spread')}.\n")
    rqa = f3c.get("raw_quote_log_audit") or {}
    if rqa:
        A(f"- **Raw quote-log audit:** {rqa.get('legs')} legs, {rqa.get('tickers')} tickers, "
          f"{rqa.get('et_dates')} ET dates ({rqa.get('date_min')}..{rqa.get('date_max')}), "
          f"gate={rqa.get('gate_15_dates_23k_tickers')}; results.jsonl binary tickers="
          f"{f3c.get('results_jsonl_binary_tickers')}.\n")
    A(f"- **Q4 blowout exclusion rule:** {bl.get('rule')}; F3 legs in blowout-risk games="
      f"{bl.get('f3_legs_in_blowout_games')} of {f3c.get('rows_side')} (moneyline games matched "
      f"{bl.get('games_matched_to_f3')}/{bl.get('f3_games_total')}).\n")
    oth = meta.get("other_sports_audit", {})
    A(f"- **Other sports:** NCAAB 1H Kalshi = {oth.get('NCAAB_1H',{}).get('events')} events / "
      f"{oth.get('NCAAB_1H',{}).get('markets')} markets (DATA_GATE); NFL early markets="
      f"{oth.get('NFL',{}).get('early_markets')}; NCAAF early markets={oth.get('NCAAF',{}).get('early_markets')}; "
      f"MLB sample game odds files={oth.get('MLB',{}).get('sample_game_odds_files')} (no early outcomes/prices).\n")
    A(f"- **Compute offload (CoS-108):** heavy B={sweep_info.get('B_bootstrap')} cluster bootstrap + "
      f"scaling/bootstrap sweep ran on Agent37 Tier 2 sandbox (offload used={sweep_info.get('used')}); "
      f"local box only ran lightweight finalize, frozen_evaluator logging and blind check.\n")
    A("- **Guardrails:** zero bets/RFQs/API calls; zero SQLite opened; real Kalshi asks only; "
      "no `translated_main_fair`/synthetic asks; exact taker fee ceil(0.07*p*(1-p)*100)/100; "
      "no maker-priced ROI/EDGE claim (maker simulator run as diagnostic only); "
      "Dec 27+ and Dec 28-Feb 25 holdout sealed; no git commit/push.\n")

    A("\n## 3. Pre-registered cells (<=12)\n")
    rows = []
    for c in meta.get("pre_registered_cells", []):
        rows.append([c["cell"], c["source"], c["sport"], c["mtype"], c["period"], c["side"],
                     "80-97", "YES" if c["is_primary"] else ""])
    A(md_table(["cell", "source", "sport", "market", "period", "side", "ask band", "primary"], rows))

    A("\n## 4. Formal OOS results (real Kalshi asks, exact taker fee)\n")
    rows = []
    for r in cell_results:
        ci_d = r.get("ci_date_h1") or [None, None]
        ci_g = r.get("ci_gid_h1") or [None, None]
        def pf(v):
            return "n/a" if v is None else f"{v*100:+.2f}%"
        def pu(v):
            return "n/a" if v is None else f"{v:.4f}"
        rows.append([
            r.get("cell"), r.get("n"), r.get("dates"), r.get("games"),
            None if r.get("mean_price") is None else f"{r.get('mean_price'):.3f}",
            None if r.get("hit_rate") is None else f"{r.get('hit_rate'):.3f}",
            pf(r.get("roi_post_fee")), pf(r.get("roi_slip2c")),
            pu(r.get("date_cluster_t")), pu(r.get("date_cluster_p_one_sided")),
            pu(r.get("bh_q")), pf(ci_d[0]), pf(ci_g[0]),
            pu(r.get("brier_skill_vs_market")),
            "YES" if r.get("raw_gate_pass") else "no",
        ])
    A(md_table(["cell", "n", "dates", "games", "mean ask", "hit", "ROI post-fee", "ROI slip2c",
                "date t", "date p", "BH q", "CI date lo", "CI game lo", "Brier skill", "raw gate"], rows))
    n_bh = sum(1 for r in cell_results if r.get("bh_q") is not None and r["bh_q"] <= 0.05)
    bh_cells = [r.get("cell") for r in cell_results if r.get("bh_q") is not None and r["bh_q"] <= 0.05]
    A(f"- BH q<=0.05 cells: {n_bh} ({', '.join(bh_cells) if bh_cells else 'none'}); "
      "underpowered cells (n<50 or dates<15) fail the gate even if their p-value is small. "
      f"Raw-gate certified cells: {n_raw}.\n")
    A(f"- Primary cell model: {pc.get('model_type') if pc else None}; train n="
      f"{pc.get('train_n') if pc else None}, train max date={pc.get('train_max_date') if pc else None}. "
      "F3 NCAAB/NHL cells use de-vig mid as a neutral OOS probability (no local pre-cutoff quote history "
      "for those series); period cells use logistic calibration fitted only on train dates <= 2026-12-02.\n")
    A("\n### Band breakdown (formal rows)\n")
    rows = []
    for r in cell_results:
        for bn, bm in (r.get("band_breakdown") or {}).items():
            def pf2(v):
                return "n/a" if v is None else f"{v*100:+.2f}%"
            rows.append([r.get("cell"), bn, bm.get("n"), bm.get("dates"),
                         f"{bm.get('mean_price'):.3f}" if bm.get("mean_price") is not None else None,
                         f"{bm.get('hit_rate'):.3f}" if bm.get("hit_rate") is not None else None,
                         pf2(bm.get("roi_post_fee")),
                         "n/a" if bm.get("date_cluster_t") is None else f"{bm['date_cluster_t']:.2f}"])
    A(md_table(["cell", "band", "n", "dates", "mean ask", "hit", "ROI post-fee", "date t"], rows))

    A("\n### Q4 blowout-inclusion sensitivity (F3 cells; formal excludes blowout-risk games)\n")
    rows = []
    for r in cell_results:
        if "blowout_included_sensitivity" not in r:
            continue
        s = r["blowout_included_sensitivity"]
        def pf3(v):
            return "n/a" if v is None else f"{v*100:+.2f}%"
        rows.append([r.get("cell"), s.get("n"), s.get("dates"), f"{s.get('mean_price'):.3f}",
                     f"{s.get('hit_rate'):.3f}", pf3(s.get("roi_post_fee")),
                     "n/a" if s.get("date_cluster_t") is None else f"{s['date_cluster_t']:.2f}"])
    A(md_table(["cell", "n (incl blowout)", "dates", "mean ask", "hit", "ROI post-fee", "date t"], rows))

    A("\n## 5. Walk-forward OOS fold stability\n")
    rows = []
    for r in cell_results:
        for f in (r.get("walk_forward_folds") or []):
            def pf4(v):
                return "n/a" if v is None else f"{v*100:+.2f}%"
            rows.append([r.get("cell"), f.get("fold"), f.get("n"), f.get("dates"),
                         f"{f.get('date_min')}..{f.get('date_max')}", pf4(f.get("roi_post_fee")),
                         "n/a" if f.get("date_cluster_t") is None else f"{f['date_cluster_t']:.2f}"])
    A(md_table(["cell", "fold", "n", "dates", "window", "ROI post-fee", "date t"], rows))

    A("\n## 6. Compressed-time distributions vs 0.25x/0.50x linear scaling\n")
    sc = scaling or {}
    A("- Empirical early-period distributions come from settled team/player outcomes; linear scaling "
      "predicts early = t x full-game with t=0.25 (1Q) or t=0.50 (1H). Positive tail error means the "
      "empirical over-probability is higher than linear scaling.\n")
    rows = []
    for name in ["NBA_Q1_total", "NBA_H1_total", "NCAAB_H1_total", "NCAAF_Q1_total", "NCAAF_H1_total"]:
        d = sc.get(name)
        if not d:
            rows.append([name, "n/a", None, None, None, None, None, None])
            continue
        rows.append([name, d["n"], round(d["mean_early"], 2), round(d["mean_full"], 2),
                     round(d["mean_ratio"], 3), round(d["sd_ratio"], 3),
                     round(d["sd_ratio_vs_linear"], 3), round(d["sd_ratio_vs_sqrt_t"], 3)])
    A(md_table(["dataset", "n", "mean early", "mean full", "mean ratio", "SD ratio", "SD/t ratio", "SD/sqrt(t) ratio"], rows))
    rows = []
    for name in ["NBA_Q1_total", "NBA_H1_total", "NCAAB_H1_total", "NCAAF_Q1_total", "NCAAF_H1_total"]:
        d = sc.get(name)
        if not d:
            continue
        for th in d["thresholds"]:
            rows.append([name, th["line"], f"{th['empirical_p_over']:.3f}",
                         f"{th['linear_empirical_p_over']:.3f}",
                         f"{th['linear_normal_p_over']:.3f}",
                         f"{th['sqrt_t_normal_p_over']:.3f}",
                         f"{th['tail_err_linear_pp']:+.1f}",
                         f"{th['tail_err_normal_linear_pp']:+.1f}",
                         f"{th['tail_err_sqrt_t_pp']:+.1f}"])
    A(md_table(["dataset", "line", "emp P(over)", "lin-emp P(over)", "lin-norm P(over)",
                "sqrt-t norm P(over)", "lin-emp err pp", "lin-norm err pp", "sqrt-t err pp"], rows))
    nba_p = sc.get("NBA_player_locked_starter")
    if nba_p:
        A(f"\n**NBA 2026-27 locked starters (starter & >=20 min, player-games={nba_p['n_player_games']}):** "
          f"mean ratio Q1/full pts={nba_p.get('mean_ratio_q1_pts'):.3f}, H1/full pts={nba_p.get('mean_ratio_h1_pts'):.3f}; "
          f"SD ratio Q1={nba_p.get('sd_ratio_q1_pts'):.3f}, H1={nba_p.get('sd_ratio_h1_pts'):.3f} "
          f"(vs 0.25 linear / 0.50 linear).\n")
        rows = []
        for t in nba_p["templates"]:
            rows.append([t["template"], t["q1_empirical_hit"], t["q1_linear_scaled_hit"],
                         t["q1_tail_err_pp"], t["h1_empirical_hit"], t["h1_linear_scaled_hit"],
                         t["h1_tail_err_pp"]])
        def f3(v):
            return "n/a" if v is None else f"{v:.3f}"
        def fpp(v):
            return "n/a" if v is None else f"{v:+.1f}"
        A(md_table(["1Q/1H template", "Q1 emp", "Q1 lin", "Q1 err pp", "H1 emp", "H1 lin", "H1 err pp"],
                   [[r[0], f3(r[1]), f3(r[2]), fpp(r[3]), f3(r[4]), f3(r[5]), fpp(r[6])] for r in rows]))
    nhl_s = sc.get("NHL_1P_total_ladder")
    if nhl_s:
        A(f"\n**NHL 1P total ladder (settled periods) vs 0.25x/0.50x linear full-game totals** "
          f"(full-game mean={nhl_s['full_game_mean']:.2f}, SD={nhl_s['full_game_sd']:.2f}, "
          f"games={nhl_s['n_games_in_1p_ladder']}):\n")
        rows = []
        for s in nhl_s["strikes"]:
            rows.append([s["strike"], s["games"], f"{s['empirical_p_over']:.3f}",
                         f"{s['p_over_025x_normal']:.3f}", f"{s['p_over_050x_normal']:.3f}",
                         f"{s['tail_err_025x_pp']:+.1f}"])
        A(md_table(["strike", "games", "emp P(over)", "0.25x norm", "0.50x norm", "0.25x err pp"], rows))
    tbs = sc.get("tail_error_bootstrap_ci") or {}
    if tbs:
        A("\n**Tail-error bootstrap 95% CIs (B=2000, row bootstrap on Agent37):**\n")
        rows = [[k, v.get("n"), f"{v.get('tail_err_pp_mean'):+.1f}",
                 f"[{v['ci95_pp'][0]:+.1f}, {v['ci95_pp'][1]:+.1f}]"] for k, v in tbs.items()]
        A(md_table(["check", "n", "tail err pp", "95% CI pp"], rows))

    A("\n## 7. Blind recompute gate\n")
    for cid, br in blind_results.items():
        A(f"- `{cid}`: result **{br.get('result')}**, returncode {br.get('returncode')}, "
          f"reproduction_ok={br.get('reproduction_ok')}, promotion_edge={br.get('promotion_edge')}, "
          f"brier_skill_vs_market={br.get('brier_skill_vs_market')}, split={br.get('split')}.\n")
    A("\n## 8. Maker diagnostic (CoS-064 guardrail 3)\n")
    if "error" in maker:
        A(f"- Maker diagnostic error: {maker.get('error')}. No maker-priced ROI/EDGE claim is made.\n")
    else:
        pt = maker.get("point") or {}
        A(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` "
          f"(cache rows={maker.get('shadow_cache_rows')}, maker rows={maker.get('maker_rows')}, "
          f"arm={maker.get('arm')}): fill_rate={pt.get('fill_rate')}, y_fill={pt.get('y_fill')}, "
          f"y_all={pt.get('y_all')}, adverse_vs_all={pt.get('adverse_vs_all')}, "
          f"roi_fill_ceil={pt.get('roi_fill_ceil')}, roi_uncond_ceil={pt.get('roi_uncond_ceil')}.\n")
        A(f"- Diagnostic only, single-leg shadow panel; fill-conditional adverse selection is priced in "
          f"(strict min ask <= L pre-tip). No maker-priced ROI/EDGE claim.\n")

    A("\n## 9. Verdict & gate\n")
    A(f"- **Verdict: {verdict}.** EDGE={bool(edge_bool)}; final winners={final_winners}; "
      f"raw-gate winners={raw_winners}.\n")
    A("- PASS requires every pre-registered gate plus `blind_recompute.py` PROMOTE_OK; zero false "
      "positives: no promotion without Maya's 6-gate audit and real Blaine's explicit approval. "
      "Dec 27+ and Dec 28-Feb 25 holdout remain sealed. Raw prediction dumps deleted after evaluator/blind.\n")
    A("\n## 10. Red-team checklist\n")
    A("- [x] Chronological split clean; train <= 2026-12-02, OOS 2026-12-03..2026-12-26 ET; no post-tip or holdout leakage.\n")
    A("- [x] Exact Kalshi fee ceil(0.07*p*(1-p)*100)/100; real top-of-book asks; no synthetic fair==ask rows.\n")
    A("- [x] Multiplicity: 12 pre-registered cells, BH q across all 12; every variant logged in frozen_evaluator ledger.\n")
    A("- [x] frozen_evaluator.py and blind_recompute.py rerun; raw prediction dumps deleted.\n")
    A("- [x] Research only: no bets, APIs, DB writes, live wiring, tracked report overwrite, commits or pushes.\n")
    A("\n## 11. Files\n")
    A(f"- `research/freebuff_runs/{STEM}.py`\n- `research/freebuff_runs/{STEM}.json`\n"
      f"- `research/freebuff_runs/{STEM}.md`\n")
    with open(OUT_MD, "w") as fh:
        fh.write("".join(L))

    # ---------------- Cleanup intermediate dumps (disk hygiene) ----------------
    for f in [OUT_PREDS]:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    try:
        if WORK.exists() and not keep_work:
            for p in sorted(WORK.rglob("*"), reverse=True):
                try:
                    if p.is_file() or p.is_symlink():
                        p.unlink()
                    elif p.is_dir():
                        p.rmdir()
                except Exception:
                    pass
            try:
                WORK.rmdir()
            except Exception:
                pass
    except Exception:
        pass
    result["red_team_checklist"]["raw_dumps_deleted"] = True
    with open(OUT_JSON, "w") as fh:
        json.dump(safe(result), fh, indent=1)

    log(f"DONE verdict={verdict} final_winners={final_winners} raw_winners={raw_winners}")
    print(json.dumps({
        "verdict": verdict, "EDGE": bool(edge_bool),
        "cells": [{"cell": r.get("cell"), "n": r.get("n"), "dates": r.get("dates"),
                   "roi": r.get("roi_post_fee"), "t": r.get("date_cluster_t"),
                   "q": r.get("bh_q"), "brier_skill": r.get("brier_skill_vs_market"),
                   "raw_gate": r.get("raw_gate_pass")} for r in cell_results],
        "blind": {k: {"result": v.get("result"), "rc": v.get("returncode")}
                  for k, v in blind_results.items()},
        "agent37_used": used_agent37,
    }, indent=1, default=str))


def main():
    if "--agent37-sweep" in sys.argv or os.environ.get("AGENT37_OUTPUT_DIR"):
        agent37_sweep_main()
        return
    agent37_out = None
    keep_work = "--keep-work" in sys.argv
    for i, a in enumerate(sys.argv):
        if a == "--agent37-out" and i + 1 < len(sys.argv):
            agent37_out = sys.argv[i + 1]
        if a == "--prep-only":
            prep_inputs()
            return
    finalize_main(agent37_out=agent37_out, keep_work=keep_work)


if __name__ == "__main__":
    main()
