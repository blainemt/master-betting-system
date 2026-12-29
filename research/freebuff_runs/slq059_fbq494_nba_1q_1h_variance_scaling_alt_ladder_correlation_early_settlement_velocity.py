#!/usr/bin/env python3
"""SLQ-059: FBQ-494 NBA 1Q/1H variance-scaling alt-ladder localization,
1Q/1H-vs-FG correlation structure/budgeting, and early-settlement capital
velocity into West-Coast waves.

Research only. Read-only inputs. No bets, APIs, live wiring, DB writes, or git
actions. All outputs stay under research/freebuff_runs/. No maker ROI claim is
made (shadow_sim.parquet has zero NBA game-period/FG overlap); maker simulator
coverage is audited only.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import subprocess
import time
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm, t as tdist

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "SLQ-059"
STEM = "slq059_fbq494_nba_1q_1h_variance_scaling_alt_ladder_correlation_early_settlement_velocity"
ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "slq059_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
FBQ_SCRIPT = HERE / "fbq494_nba_1q_1h_variance_scaling_ratio_alt_lines.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
PERIOD_DIR = ROOT / "research/strategy_lab/leg_selection_grid_data/periods"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

SEED = 59059494
B_BOOT = 2000
BLOCK_DAYS = 5
TAKER = 0.07
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"2026-11-28", "2026-11-29"}
Z_TARGETS = [-2.0, -1.5, -1.0, -0.5, 0.5, 1.0, 1.5, 2.0]
Z_TOL = 0.25
SPECS = ["CONST_PERIOD_T", "VAR_SPREAD_PACE", "VAR_T2735U"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
B0_LIST = [10.0, 25.0, 50.0, 100.0]
SCENARIOS = [("REAL_ASK_edge0", 0.0, False), ("SYNTH_edge2pp", 0.02, True),
             ("SYNTH_edge4pp", 0.04, True)]
N_SYNTH_DRAWS = 20


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.floating, float)):
        if not np.isfinite(o):
            return None
        return float(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def kalshi_fee(p):
    p = np.asarray(p, float)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if not ok.any():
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
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    q = ranked * (len(ranked) - np.arange(len(ranked)))
    q = np.maximum.accumulate(q)
    q = np.clip(q, 0.0, 1.0)
    res = np.empty(len(pv))
    res[order] = q
    out[ok] = res
    return out


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniq)


def boot_roi_cluster(profit, cost, clusters, B=B_BOOT, seed=SEED):
    pr = np.asarray(profit, float)
    co = np.asarray(cost, float)
    ok = np.isfinite(pr) & np.isfinite(co)
    pr, co = pr[ok], co[ok]
    clusters = np.asarray(clusters)[ok]
    if len(pr) == 0 or co.sum() <= 0:
        return dict(roi=None, ci=[None, None], p_two=None, B=B)
    codes, C = _factorize(clusters)
    sp = np.bincount(codes, weights=pr, minlength=C)
    sc = np.bincount(codes, weights=co, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    draws = sp[idx].sum(axis=1) / np.maximum(sc[idx].sum(axis=1), 1e-12)
    ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    p_lo = (np.sum(draws <= 0.0) + 1.0) / (B + 1.0)
    p_hi = (np.sum(draws >= 0.0) + 1.0) / (B + 1.0)
    return dict(roi=float(pr.sum() / co.sum()), ci=ci,
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))), B=B)


def boot_mean_cluster(values, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    v = v[ok]; cl = np.asarray(clusters)[ok]
    if len(v) == 0:
        return dict(mean=None, ci=[None, None], p_two=None)
    codes, C = _factorize(cl)
    s = np.bincount(codes, weights=v, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    draws = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1e-12)
    ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    p_lo = (np.sum(draws <= 0.0) + 1.0) / (B + 1.0)
    p_hi = (np.sum(draws >= 0.0) + 1.0) / (B + 1.0)
    return dict(mean=float(v.mean()), ci=ci,
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))), B=B)


def load_fbq_module():
    spec = importlib.util.spec_from_file_location("fbq494_slq059", FBQ_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def corr_stats(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    n = len(x)
    if n < 20 or np.std(x) < 1e-9 or np.std(y) < 1e-9:
        return dict(n=int(n), pearson=None, spearman=None, tail_upper=None,
                    tail_lower=None, tail_avg=None)
    pear = float(np.corrcoef(x, y)[0, 1])
    spe = float(pd.Series(x).corr(pd.Series(y), method="spearman"))
    qx80, qx20 = np.quantile(x, [0.8, 0.2])
    qy80, qy20 = np.quantile(y, [0.8, 0.2])
    xh = x > qx80; yh = y > qy80
    xl = x < qx20; yl = y < qy20
    tu = float(((xh & yh).sum() + 1.0) / (xh.sum() + 2.0))
    tl = float(((xl & yl).sum() + 1.0) / (xl.sum() + 2.0))
    return dict(n=int(n), pearson=pear, spearman=spe, tail_upper=tu,
                tail_lower=tl, tail_avg=float((tu + tl) / 2.0))


def erc_weights(S):
    """Equal-risk-contribution weights for PSD covariance S."""
    S = np.asarray(S, float)
    k = S.shape[0]
    sig = np.sqrt(np.maximum(np.diag(S), 1e-12))
    w0 = (1.0 / sig) / np.sum(1.0 / sig)
    if k == 1:
        return w0

    def obj(w):
        rc = w * (S @ w)
        target = np.mean(rc)
        return float(np.sum((rc - target) ** 2) * 1e6 + 1e-8 * np.sum((w - w0) ** 2))

    w = w0.copy()
    for _ in range(2000):
        rc = w * (S @ w)
        if np.min(rc) <= 1e-14:
            break
        w_new = 1.0 / rc
        w_new = w_new / w_new.sum()
        w_next = 0.5 * w + 0.5 * w_new
        if np.max(np.abs(w_next - w)) < 1e-12:
            w = w_next
            break
        w = w_next
    return w / w.sum()


# ---------------------------------------------------------------------------
# Load cached panels (built from read-only raw inputs in slq059_work)
# ---------------------------------------------------------------------------
def load_panels():
    log("loading cached panels ...")
    z = pd.read_pickle(WORK / "f3_period_panel.pkl")
    fg_close = pd.read_pickle(WORK / "fg_close.pkl")
    fg_2h = pd.read_pickle(WORK / "fg_2h.pkl")
    gm_f3 = pd.read_pickle(WORK / "gm_f3.pkl")
    hist = pd.read_pickle(WORK / "hist.pkl")
    games2026 = pd.read_pickle(WORK / "games2026.pkl")
    z["et_date"] = z["et_date"].astype(str)
    z = z[~z["et_date"].isin(NOV_EXCL)].copy()
    fg_close["et_date"] = fg_close["et_date"].astype(str)
    fg_close = fg_close[~fg_close["et_date"].isin(NOV_EXCL)].copy()
    gm_f3["date"] = gm_f3["date"].astype(str)
    gm_f3 = gm_f3[~gm_f3["date"].isin(NOV_EXCL)].copy()
    hist["date"] = hist["date"].astype(str)
    hist = hist[~hist["date"].isin(NOV_EXCL)].copy()
    log(f"  loaded z={len(z)} fg_close={len(fg_close)} fg_2h={len(fg_2h)} "
        f"gm_f3={len(gm_f3)} hist={len(hist)} games2026={len(games2026)}")
    return z, fg_close, fg_2h, gm_f3, hist, games2026


# ---------------------------------------------------------------------------
# 1) Liquidity / friction audit: NBA 1Q/1H vs FG
# ---------------------------------------------------------------------------
def liquidity_audit(z, fg_close):
    log("liquidity/friction audit ...")
    # Period raw quotes: one snapshot per ticker (tip-2h), no sizes in source.
    snaps = json.load(open(PERIOD_DIR / "snapshots.json"))["snaps"]
    rows = []
    for fam in ["KXNBA1QTOTAL", "KXNBA1QSPREAD", "KXNBA1HTOTAL", "KXNBA1HSPREAD"]:
        md = json.load(open(PERIOD_DIR / f"mk_{fam}.json"))
        for m in md:
            ticker = m.get("ticker")
            sn = snaps.get(ticker)
            if not sn or not isinstance(sn.get("c"), dict):
                continue
            c = sn["c"]
            try:
                bid = float(c.get("bid")); ask = float(c.get("ask")); S = int(sn.get("S"))
            except Exception:
                continue
            if not (0 < bid <= ask < 1):
                continue
            d = datetime.fromtimestamp(S, tz=ET).strftime("%Y-%m-%d")
            if d in NOV_EXCL:
                continue
            rows.append(dict(family=fam, date=d, bid=bid, ask=ask,
                             spread=ask - bid, mid=(bid + ask) / 2.0,
                             result=m.get("result"), status=m.get("status")))
    pdf = pd.DataFrame(rows)
    pdf["fee_mid"] = kalshi_fee(pdf["mid"])
    pdf["half_spread"] = pdf["spread"] / 2.0
    pdf["friction"] = pdf["half_spread"] + pdf["fee_mid"]
    pdf["band"] = pd.cut(pdf["mid"], [0, 0.05, 0.35, 0.70, 0.90, 1.0],
                         labels=["00-05", "05-35", "35-70", "70-90", "90-100"])

    def summarize_period(df, label):
        out = []
        for band in ["05-35", "35-70", "70-90", "ALL"]:
            s = df if band == "ALL" else df[df["band"] == band]
            if len(s) == 0:
                continue
            out.append(dict(scope=label, band=band, n=int(len(s)),
                            n_tickers=int(s.get("ticker", pd.Series(range(len(s)))).nunique()) if "ticker" in s else int(len(s)),
                            n_dates=int(s["date"].nunique()),
                            mean_spread=float(s["spread"].mean()),
                            median_spread=float(s["spread"].median()),
                            p90_spread=float(s["spread"].quantile(0.9)),
                            mean_half_spread=float(s["half_spread"].mean()),
                            mean_fee=float(s["fee_mid"].mean()),
                            mean_friction=float(s["friction"].mean()),
                            median_friction=float(s["friction"].median()),
                            frac_spread_gt_1c=float((s["spread"] > 0.0101).mean()),
                            frac_spread_gt_2c=float((s["spread"] > 0.0201).mean()),
                            has_size_depth=False,
                            quote_observations_per_ticker=1))
        return out
    psum = summarize_period(pdf, "PERIOD_1Q_1H_at_tip_minus_2h")
    by_family = []
    for fam, g in pdf.groupby("family"):
        s = summarize_period(g, fam)
        by_family.extend(s)

    # FG from quote_time_log: all valid snapshots, 2h-pre-tip nearest, closing.
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join([f.replace("'", "''") for f in files]) + "']"
    con = duckdb.connect()
    base = f"""SELECT series, ticker, yes_bid, yes_ask, no_bid, no_ask,
        yes_bid_size, yes_ask_size, minutes_to_tip, snapshot_ts_utc,
        CAST(timezone('America/New_York', CAST(snapshot_ts_utc AS TIMESTAMPTZ)) AS DATE) et_date
        FROM read_parquet({farr}, union_by_name=True)
        WHERE sport='NBA' AND series IN ('KXNBATOTAL','KXNBASPREAD') AND side='yes'
          AND pregame AND ask_valid AND minutes_to_tip>=0
          AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
          AND yes_bid>0 AND yes_ask<1 AND yes_bid<=yes_ask"""
    fg_all = con.execute(f"""WITH q AS ({base})
        SELECT series, ticker, et_date, yes_bid, yes_ask, yes_bid_size, yes_ask_size,
               minutes_to_tip, snapshot_ts_utc, yes_ask-yes_bid spread,
               (yes_bid+yes_ask)/2.0 mid,
               CASE WHEN (yes_bid+yes_ask)/2.0 < 0.35 THEN '05-35'
                    WHEN (yes_bid+yes_ask)/2.0 < 0.70 THEN '35-70'
                    WHEN (yes_bid+yes_ask)/2.0 < 0.90 THEN '70-90'
                    ELSE 'other' END band
        FROM q""").df()
    fg_all["fee_mid"] = kalshi_fee(fg_all["mid"])
    fg_all["half_spread"] = fg_all["spread"] / 2.0
    fg_all["friction"] = fg_all["half_spread"] + fg_all["fee_mid"]
    fg_all["date"] = fg_all["et_date"].astype(str)
    fg_all = fg_all[~fg_all["date"].isin(NOV_EXCL)]

    def summarize_fg(df, label, has_sizes=False):
        out = []
        for band in ["05-35", "35-70", "70-90", "ALL"]:
            s = df if band == "ALL" else df[df["band"] == band]
            if len(s) == 0:
                continue
            rec = dict(scope=label, band=band, n=int(len(s)),
                       n_tickers=int(s["ticker"].nunique()),
                       n_dates=int(s["date"].nunique()),
                       mean_spread=float(s["spread"].mean()),
                       median_spread=float(s["spread"].median()),
                       p90_spread=float(s["spread"].quantile(0.9)),
                       mean_half_spread=float(s["half_spread"].mean()),
                       mean_fee=float(s["fee_mid"].mean()),
                       mean_friction=float(s["friction"].mean()),
                       median_friction=float(s["friction"].median()),
                       frac_spread_gt_1c=float((s["spread"] > 0.0101).mean()),
                       frac_spread_gt_2c=float((s["spread"] > 0.0201).mean()),
                       has_size_depth=bool(has_sizes),
                       quote_observations_per_ticker=float(s["ticker"].value_counts().mean()))
            if has_sizes:
                rec.update(median_bid_size=float(s["yes_bid_size"].median()),
                           median_ask_size=float(s["yes_ask_size"].median()),
                           mean_bid_size=float(s["yes_bid_size"].mean()),
                           mean_ask_size=float(s["yes_ask_size"].mean()))
            out.append(rec)
        return out
    fg_all_sum = summarize_fg(fg_all, "FG_all_valid_snapshots", True)

    # FG nearest to 2h pre-tip
    fg_2h_all = con.execute(f"""WITH q AS ({base}),
        r AS (SELECT *, row_number() OVER (PARTITION BY ticker ORDER BY abs(minutes_to_tip-120)) rn FROM q)
        SELECT series, ticker, et_date, yes_bid, yes_ask, yes_bid_size, yes_ask_size,
               minutes_to_tip, snapshot_ts_utc, yes_ask-yes_bid spread,
               (yes_bid+yes_ask)/2.0 mid,
               CASE WHEN (yes_bid+yes_ask)/2.0 < 0.35 THEN '05-35'
                    WHEN (yes_bid+yes_ask)/2.0 < 0.70 THEN '35-70'
                    WHEN (yes_bid+yes_ask)/2.0 < 0.90 THEN '70-90'
                    ELSE 'other' END band
        FROM r WHERE rn=1""").df()
    fg_2h_all["fee_mid"] = kalshi_fee(fg_2h_all["mid"])
    fg_2h_all["half_spread"] = fg_2h_all["spread"] / 2.0
    fg_2h_all["friction"] = fg_2h_all["half_spread"] + fg_2h_all["fee_mid"]
    fg_2h_all["date"] = fg_2h_all["et_date"].astype(str)
    fg_2h_all = fg_2h_all[~fg_2h_all["date"].isin(NOV_EXCL)]
    fg_2h_sum = summarize_fg(fg_2h_all, "FG_nearest_tip_minus_2h", True)

    # FG closing nearest to tip (main panel) and all-ticker closing
    fg_close_all = fg_all.sort_values(["ticker", "minutes_to_tip"]).groupby("ticker", as_index=False).head(1)
    fg_close_sum = summarize_fg(fg_close_all, "FG_closing_all_tickers_nearest_tip", True)

    # Quote cadence
    cad = con.execute(f"""WITH q AS ({base}),
        b AS (SELECT ticker, snapshot_ts_utc,
              lag(snapshot_ts_utc) OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc) prev
              FROM q),
        g AS (SELECT ticker, COUNT(*) nsnap,
              AVG(date_diff('second', CAST(prev AS TIMESTAMP), CAST(snapshot_ts_utc AS TIMESTAMP)))/60.0 medgap_min
              FROM b GROUP BY 1)
        SELECT COUNT(*) tickers, AVG(nsnap) avg_snaps, MEDIAN(nsnap) med_snaps,
               AVG(medgap_min) avg_gap_min, MEDIAN(medgap_min) med_gap_min,
               QUANTILE_CONT(medgap_min,0.9) p90_gap_min FROM g""").df().to_dict(orient="records")[0]

    # Period spread stats from F3 panel (spread<=0.05 panel) and FG close panel
    zf = z.copy()
    zf["spread"] = zf["ya"] - zf["yb"]
    zf["mid"] = (zf["ya"] + zf["yb"]) / 2.0
    zf["fee_mid"] = kalshi_fee(zf["mid"])
    zf["friction"] = zf["spread"] / 2.0 + zf["fee_mid"]
    zf["band"] = pd.cut(zf["mid"], [0, 0.05, 0.35, 0.70, 0.90, 1.0],
                        labels=["00-05", "05-35", "35-70", "70-90", "90-100"])
    f3_panel_sum = []
    for band in ["05-35", "35-70", "70-90", "ALL"]:
        s = zf if band == "ALL" else zf[zf["band"] == band]
        if len(s) == 0:
            continue
        f3_panel_sum.append(dict(scope="PERIOD_F3_panel_spread<=0.05", band=band, n=int(len(s)),
                                 n_dates=int(s["et_date"].nunique()),
                                 mean_spread=float(s["spread"].mean()),
                                 median_spread=float(s["spread"].median()),
                                 mean_friction=float(s["friction"].mean()),
                                 mean_ask=float(s["ya"].mean())))
    fgc = fg_close.copy()
    fgc["spread"] = fgc["ya"] - fgc["yb"]
    fgc["mid"] = (fgc["ya"] + fgc["yb"]) / 2.0
    fgc["fee_mid"] = kalshi_fee(fgc["mid"])
    fgc["friction"] = fgc["spread"] / 2.0 + fgc["fee_mid"]
    fgc["band"] = pd.cut(fgc["mid"], [0, 0.05, 0.35, 0.70, 0.90, 1.0],
                         labels=["00-05", "05-35", "35-70", "70-90", "90-100"])
    fg_panel_sum = []
    for band in ["05-35", "35-70", "70-90", "ALL"]:
        s = fgc if band == "ALL" else fgc[fgc["band"] == band]
        if len(s) == 0:
            continue
        fg_panel_sum.append(dict(scope="FG_main_F3_panel_close", band=band, n=int(len(s)),
                                 n_dates=int(s["et_date"].nunique()),
                                 mean_spread=float(s["spread"].mean()),
                                 median_spread=float(s["spread"].median()),
                                 mean_friction=float(s["friction"].mean()),
                                 mean_ask=float(s["ya"].mean()),
                                 median_bid_size=float(s["bid_size"].median()),
                                 median_ask_size=float(s["ask_size"].median())))

    # Period vs FG near-2h ratio on 35-70 band and ALL
    def get_row(rows, band="ALL"):
        for r in rows:
            if r["band"] == band:
                return r
        return {}
    p_all = get_row(psum, "ALL"); f2_all = get_row(fg_2h_sum, "ALL"); fc_all = get_row(fg_close_sum, "ALL")
    ratios = {
        "period_vs_FG_2h_spread_ratio_ALL": (float(p_all.get("mean_spread") / f2_all.get("mean_spread"))
                                             if f2_all.get("mean_spread") else None),
        "period_vs_FG_close_spread_ratio_ALL": (float(p_all.get("mean_spread") / fc_all.get("mean_spread"))
                                                if fc_all.get("mean_spread") else None),
        "period_vs_FG_2h_friction_ratio_ALL": (float(p_all.get("mean_friction") / f2_all.get("mean_friction"))
                                               if f2_all.get("mean_friction") else None),
        "period_note": "Period snapshots contain one top-of-book quote per ticker at tip-2h and NO bid/ask size; FG quote_time_log has ~26 snapshots/ticker and sizes.",
    }
    log(f"  period n={len(pdf)} FG_all n={len(fg_all)} FG_2h n={len(fg_2h_all)}")
    fg_close_fresh = dict(
        n_legs=int(len(fg_close)), n_games=int(fg_close["gid"].nunique()),
        n_stale_gt240min=int((fg_close["minutes_to_tip"] > 240).sum()),
        n_games_with_stale=int(fg_close.loc[fg_close["minutes_to_tip"] > 240, "gid"].nunique()),
        n_spread_gt5c=int(((fg_close["ya"] - fg_close["yb"]) > 0.051).sum()),
        note="FG 'closing' main panel is nearest available snapshot; 28/236 legs (14/118 games) only have ~18-21h-pre-tip quotes; 2 have 45c spread.",
    )
    return dict(
        fg_close_freshness=fg_close_fresh,
        period_raw_summary=psum, period_by_family=by_family,
        fg_all_summary=fg_all_sum, fg_2h_summary=fg_2h_sum, fg_close_summary=fg_close_sum,
        f3_period_panel_summary=f3_panel_sum, f3_fg_panel_summary=fg_panel_sum,
        fg_cadence=cad, period_vs_fg=ratios,
        period_quote_schema=dict(has_sizes=False, n_observations_per_ticker=1,
                                 source="periods/snapshots.json + mk_*.json",
                                 S_definition="actual tip epoch; T=quote snapshot at tip-2h"),
    )


# ---------------------------------------------------------------------------
# 2) F1/F2 walk-forward alt-rung gap vs naive sqrt(t)
# ---------------------------------------------------------------------------
def f1f2_alt_gap(fb, hist):
    log("F1/F2 walk-forward alt-rung gap ...")
    tests = []
    summaries = []
    for market in ["total", "spread"]:
        if market == "total":
            ycol = "y_q1_tot"; rcol = "r_tot_1Q"; mu_col = "mu0_tot_1Q"
        else:
            ycol = "y_q1_mar"; rcol = "r_mar_1Q"; mu_col = "mu0_home_mar_1Q"
        for fold in FOLDS:
            tr = hist[hist["season_label"].isin(fold["train"])].copy()
            te = hist[hist["season_label"] == fold["test"]].copy()
            tr = tr[tr[ycol].notna()].copy(); te = te[te[ycol].notna()].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  skip 1Q {market} {fold['name']} train={len(tr)} test={len(te)}")
                continue
            b1 = fb.fit_full_baseline(tr, market)
            sig_naive = float(b1["sigma_full"] * math.sqrt(0.25))
            df_b = float(b1["df"])
            for spec in SPECS:
                feat = [] if spec == "CONST_PERIOD_T" else (
                    fb.FEAT_SPREAD_PACE if spec == "VAR_SPREAD_PACE" else fb.FEAT_FULL)
                fitobj = fb.fit_feature_spec(tr, feat, rcol)
                sig_m = fb.predict_spec(fitobj, te)
                df_m = float(fitobj["df"])
                mu = te[mu_col].to_numpy(float)
                gid = te["gid"].astype(str).to_numpy()
                date = te["date"].astype(str).to_numpy()
                for zt in Z_TARGETS:
                    ratio = sig_naive / np.maximum(sig_m, 1e-9)
                    p_model = tdist.sf(zt * ratio, df_m)
                    p_naive = float(tdist.sf(zt, df_b))
                    gap = p_model - p_naive
                    absgap = np.abs(gap)
                    # spread has both home & away sides; same gap distribution (mirror)
                    for cl_name, cl in [("gid", gid), ("date", date)]:
                        vals = absgap
                        bd = boot_mean_cluster(vals, cl, seed=SEED + len(tests))
                        rec = dict(
                            id=f"HIST|{fold['name']}|1Q|{spec}|{market}|z{zt:+.1f}|{cl_name}",
                            fold=fold["name"], period="1Q", spec=spec, market=market,
                            z=zt, cluster=cl_name, n=int(len(vals)),
                            n_games=int(te["gid"].nunique()),
                            n_days=int(te["date"].nunique()),
                            date_min=str(te["date"].min()), date_max=str(te["date"].max()),
                            mean_gap=float(gap.mean()), mean_abs_gap=float(absgap.mean()),
                            mean_abs_gap_ci=bd["ci"], p_two_mean_abs_gap=bd["p_two"],
                            median_abs_gap=float(np.median(absgap)),
                            frac_abs_gap_gt_2c=float((absgap > 0.02).mean()),
                            frac_abs_gap_gt_fric=float((absgap > 0.02).mean()),
                            mean_sigma_ratio=float(np.mean(sig_m / sig_naive)),
                            sigma_naive=float(sig_naive),
                            df_model=df_m, df_naive=df_b,
                            p_model_at_z=float(np.mean(p_model)),
                            p_naive_at_z=float(p_naive),
                            status="TOO SHORT" if te["date"].nunique() < 14 else "ok")
                        tests.append(rec)
                # Per-fold aggregate summary across z (gid cluster only)
                summaries.append(dict(
                    fold=fold["name"], period="1Q", spec=spec, market=market,
                    n_train=int(fitobj["n_train"]), n_test=int(len(te)),
                    n_games=int(te["gid"].nunique()),
                    n_days=int(te["date"].nunique()),
                    date_min=str(te["date"].min()), date_max=str(te["date"].max()),
                    sigma_naive=sig_naive,
                    sigma_model_mean=float(np.mean(sig_m)),
                    sigma_ratio_mean=float(np.mean(sig_m / sig_naive)),
                    df_model=df_m, df_naive=df_b,
                    mean_abs_gap_by_z={f"{z:+.1f}": float(np.mean(np.abs(
                        tdist.sf(z * sig_naive / np.maximum(sig_m, 1e-9), df_m) - tdist.sf(z, df_b))))
                        for z in Z_TARGETS},
                ))

    # Full-grid BH/Holm on gid-cluster mean abs gap tests only (descriptive grid)
    pv = [t["p_two_mean_abs_gap"] for t in tests]
    qbh = bh_adjust(pv); qhm = holm_adjust(pv)
    for t, a, b in zip(tests, qbh, qhm):
        t["q_bh"] = a; t["q_holm"] = b
    n_bh = int(np.nansum(np.asarray(qbh) <= 0.05))
    n_holm = int(np.nansum(np.asarray(qhm) <= 0.05))
    log(f"  F1/F2 tests={len(tests)} BH<=0.05={n_bh} Holm<=0.05={n_holm}")
    return dict(tests=tests, summaries=summaries,
                multiplicity=dict(n_tests=len(tests), n_bh_0_05=n_bh, n_holm_0_05=n_holm,
                                  method="benjamini-hochberg + holm over full F1/F2 alt-rung grid"),
                gap_vs_friction_benchmark=0.02,
                note="Gap is model-vs-naive probability at z=line-offset/sigma_naive. Friction benchmark 2c is the approximate taker half-spread+fee; see liquidity audit for band-specific friction. 1H F1/F2 not estimable (2023-24/2024-25 1H team scores absent).")


# ---------------------------------------------------------------------------
# 3) F3 real-ask taker ROI arms by z band & spread/pace regimes
# ---------------------------------------------------------------------------
def f3_taker_arms(z):
    log("F3 real-ask taker ROI arms ...")
    d = z.copy()
    d["spread"] = d["ya"] - d["yb"]
    d["z_b1"] = (d["line"] - d["mu_side"]) / d["sig_b1_naive"].replace(0, np.nan)
    d["p_model"] = d["p_VAR_T2735U"]
    d["p_naive"] = d["p_b1_naive"]
    d["fee_yes"] = kalshi_fee(d["ya"])
    d["fee_no"] = kalshi_fee(d["no_ask"])
    d["edge_model_yes"] = d["p_model"] - d["ya"] - d["fee_yes"]
    d["edge_model_no"] = (1.0 - d["p_model"]) - d["no_ask"] - d["fee_no"]
    d["side_model"] = np.where(d["edge_model_no"] > d["edge_model_yes"], "no", "yes")
    d["edge_model"] = np.maximum(d["edge_model_yes"], d["edge_model_no"])
    d["edge_naive_yes"] = d["p_naive"] - d["ya"] - d["fee_yes"]
    d["edge_naive_no"] = (1.0 - d["p_naive"]) - d["no_ask"] - d["fee_no"]
    d["side_naive"] = np.where(d["edge_naive_no"] > d["edge_naive_yes"], "no", "yes")
    d["edge_naive"] = np.maximum(d["edge_naive_yes"], d["edge_naive_no"])

    def add_side_cols(prefix, side_col, edge_col, edge_thr):
        is_no = d[side_col].eq("no")
        d[prefix + "side"] = d[side_col]
        d[prefix + "ask"] = np.where(is_no, d["no_ask"], d["ya"])
        d[prefix + "hit"] = np.where(is_no, 1.0 - d["y_yes"], d["y_yes"])
        d[prefix + "edge"] = d[edge_col]
        d[prefix + "cost"] = d[prefix + "ask"] + kalshi_fee(d[prefix + "ask"])
        d[prefix + "profit"] = d[prefix + "hit"] - d[prefix + "cost"]
        d[prefix + "eligible"] = (d[edge_col] > edge_thr) & d[prefix + "ask"].notna()
    add_side_cols("m_", "side_model", "edge_model", 0.0)
    add_side_cols("n_", "side_naive", "edge_naive", 0.0)

    # regimes
    d["spread_regime"] = np.where(d["spread"] <= 0.0101, "tight<=1c", "wide>1c")
    q33, q67 = d["pace"].quantile([0.33, 0.67]).tolist()
    d["pace_regime"] = np.where(d["pace"] <= q33, "pace_low",
                                np.where(d["pace"] <= q67, "pace_mid", "pace_high"))
    regimes = [("ALL", lambda x: pd.Series(True, index=x.index))]
    for sr in ["tight<=1c", "wide>1c"]:
        regimes.append((f"spread_{sr}", lambda x, sr=sr: x["spread_regime"].eq(sr)))
    for pr in ["pace_low", "pace_mid", "pace_high"]:
        regimes.append((pr, lambda x, pr=pr: x["pace_regime"].eq(pr)))

    arm_rows = []
    tests = []
    for policy, pref in [("model_edge", "m_"), ("naive_edge_control", "n_")]:
        for zt in Z_TARGETS:
            zmask = (d["z_b1"] - zt).abs() <= Z_TOL
            for reg_name, reg_fn in regimes:
                sub = d[zmask & reg_fn(d)].copy()
                sub = sub[sub[pref + "eligible"]].copy()
                n = len(sub)
                if n < 5:
                    continue
                profit = sub[pref + "profit"].to_numpy(float)
                cost = sub[pref + "cost"].to_numpy(float)
                gid = sub["gid"].astype(str).to_numpy()
                date = sub["et_date"].astype(str).to_numpy()
                # cluster boots (shared seed per arm)
                bg = boot_roi_cluster(profit, cost, gid, seed=SEED + len(tests) * 2)
                bd = boot_roi_cluster(profit, cost, date, seed=SEED + len(tests) * 2 + 1)
                row = dict(
                    arm=f"{policy}|z{zt:+.1f}|{reg_name}",
                    policy=policy, zband=zt, regime=reg_name,
                    n=int(n), n_games=int(sub["gid"].nunique()),
                    n_days=int(sub["et_date"].nunique()),
                    date_min=str(sub["et_date"].min()), date_max=str(sub["et_date"].max()),
                    avg_ask=float(sub[pref + "ask"].mean()),
                    avg_spread=float(sub["spread"].mean()),
                    hit_rate=float(sub[pref + "hit"].mean()),
                    mean_profit=float(profit.mean()),
                    roi=bg["roi"], ci_gid=bg["ci"], p_gid=bg["p_two"],
                    ci_date=bd["ci"], p_date=bd["p_two"],
                    n_both_ci_positive=bool(bg["ci"][0] is not None and bd["ci"][0] is not None
                                            and bg["ci"][0] > 0 and bd["ci"][0] > 0),
                    status="TOO SHORT" if sub["et_date"].nunique() < 14 else "ok")
                arm_rows.append(row)
                for cl_name, bres in [("gid", bg), ("date", bd)]:
                    tests.append(dict(
                        id=f"F3|{policy}|z{zt:+.1f}|{reg_name}|{cl_name}",
                        policy=policy, zband=zt, regime=reg_name, cluster=cl_name,
                        n=int(n), n_dates=int(sub["et_date"].nunique()),
                        roi=bres["roi"], ci=bres["ci"], p_two=bres["p_two"],
                        status=row["status"]))
    pv = [t["p_two"] for t in tests]
    qbh = bh_adjust(pv); qhm = holm_adjust(pv)
    for t, a, b in zip(tests, qbh, qhm):
        t["q_bh"] = a; t["q_holm"] = b
    n_bh = int(np.nansum(np.asarray(qbh) <= 0.05))
    n_holm = int(np.nansum(np.asarray(qhm) <= 0.05))
    # merge q values into arm rows (worst of gid/date)
    qmap = {}
    for t in tests:
        qmap.setdefault(t["id"].rsplit("|", 1)[0], {}).setdefault("q_bh", []).append(t["q_bh"])
        qmap[t["id"].rsplit("|", 1)[0]].setdefault("q_holm", []).append(t["q_holm"])
    for r in arm_rows:
        pref_id = f"F3|{r['policy']}|z{r['zband']:+.1f}|{r['regime']}"
        r["q_bh_min"] = float(np.nanmin(qmap[pref_id]["q_bh"])) if pref_id in qmap else None
        r["q_holm_min"] = float(np.nanmin(qmap[pref_id]["q_holm"])) if pref_id in qmap else None
    # top arms by roi (n>=20)
    ranked = sorted([r for r in arm_rows if r["n"] >= 20 and r["roi"] is not None],
                    key=lambda r: r["roi"], reverse=True)
    pos_bh_arms = [r for r in arm_rows if r.get("q_bh_min") is not None
                   and r["q_bh_min"] <= 0.05 and r["roi"] is not None and r["roi"] > 0]
    neg_bh_arms = [r for r in arm_rows if r.get("q_bh_min") is not None
                   and r["q_bh_min"] <= 0.05 and r["roi"] is not None and r["roi"] < 0]
    # detail for the isolated positive z=-1.5 model_edge arm
    detail_pm = []
    detail_date = []
    z15 = d[(d["z_b1"] + 1.5).abs().le(Z_TOL) & d["m_eligible"]].copy()
    if len(z15):
        for key, g in z15.groupby(["period", "market", "m_side"]):
            detail_pm.append(dict(period=key[0], market=key[1], side=key[2],
                                  n=int(len(g)), n_games=int(g["gid"].nunique()),
                                  n_days=int(g["et_date"].nunique()),
                                  avg_ask=float(g["m_ask"].mean()),
                                  hit_rate=float(g["m_hit"].mean()),
                                  avg_p_model=float(g["p_model"].mean()),
                                  avg_edge=float(g["m_edge"].mean()),
                                  roi=float(g["m_profit"].sum() / g["m_cost"].sum())))
        for dt, g in z15.groupby("et_date"):
            detail_date.append(dict(date=str(dt), n=int(len(g)),
                                    profit=float(g["m_profit"].sum()),
                                    cost=float(g["m_cost"].sum()),
                                    roi=float(g["m_profit"].sum() / g["m_cost"].sum()),
                                    hit_rate=float(g["m_hit"].mean())))
    log(f"  F3 arms={len(arm_rows)} tests={len(tests)} BH<=0.05={n_bh} Holm<=0.05={n_holm} pos_bh_arms={len(pos_bh_arms)}")
    return dict(
        arms=arm_rows, tests=tests,
        best_arms=ranked[:12], worst_arms=ranked[-10:] if len(ranked) > 10 else ranked,
        positive_bh_arms=pos_bh_arms, negative_bh_arms=neg_bh_arms,
        isolated_z_minus1_5_model_edge_detail=dict(
            arm="model_edge|z-1.5|ALL", n=int(len(z15)),
            n_games=int(z15["gid"].nunique()) if len(z15) else 0,
            n_days=int(z15["et_date"].nunique()) if len(z15) else 0,
            roi=float(z15["m_profit"].sum() / z15["m_cost"].sum()) if len(z15) else None,
            profit=float(z15["m_profit"].sum()) if len(z15) else None,
            cost=float(z15["m_cost"].sum()) if len(z15) else None,
            by_period_market_side=detail_pm, by_date=detail_date,
            caveat="High-price period totals (avg ask ~0.85); isolated z=-1.5 arm survives BH q=0.013 but fails Holm q=0.168; no maker/depth data; 18-date panel."),
        multiplicity=dict(n_arms=len(arm_rows), n_tests=len(tests),
                          n_bh_0_05=n_bh, n_holm_0_05=n_holm,
                          n_positive_bh_arms=len(pos_bh_arms),
                          n_negative_bh_arms=len(neg_bh_arms),
                          n_arms_bh_0_05=len([r for r in arm_rows if r.get("q_bh_min") is not None and r["q_bh_min"] <= 0.05]),
                          n_arms_holm_0_05=len([r for r in arm_rows if r.get("q_holm_min") is not None and r["q_holm_min"] <= 0.05]),
                          method="BH+Holm over full arm x cluster grid"),
        thresholds=dict(z_tolerance=Z_TOL, edge_threshold=0.0,
                        spread_regime_cut=0.0101,
                        pace_terciles=[float(q33), float(q67)]),
        fee_formula="ceil(0.07*ask*(1-ask)*100)/100",
        note="F3 real Kalshi period asks only; 1H included. TOO SHORT rows have n_days<14.",
    )


# ---------------------------------------------------------------------------
# 4) Correlation structure (1Q/1H/FG residuals) & variance decomposition
# ---------------------------------------------------------------------------
def correlation_analysis(hist, gm_f3):
    log("correlation structure & variance decomposition ...")
    def prep_hist(df, label):
        out = df.copy()
        out["dataset"] = "hist"
        out["season"] = out["season_label"].astype(str)
        return out

    def prep_f3(df):
        out = df.copy()
        out["dataset"] = "F3"
        out["season"] = "F3_2026-27"
        return out

    frames = []
    h = prep_hist(hist, "hist")
    frames.append(h)
    f3 = prep_f3(gm_f3)
    frames.append(f3)
    all_df = pd.concat(frames, ignore_index=True, sort=False)

    corr_rows = []
    decomp_rows = []
    alloc_rows = []
    for season, sdf in [("2023-24", all_df[all_df["season"] == "2023-24"]),
                        ("2024-25", all_df[all_df["season"] == "2024-25"]),
                        ("2025-26", all_df[all_df["season"] == "2025-26"]),
                        ("F3_2026-27", all_df[all_df["season"] == "F3_2026-27"])]:
        if len(sdf) == 0:
            continue
        for market in ["total", "spread"]:
            if market == "total":
                yq1 = "y_q1_tot"; yh1 = "y_h1_tot"; yfull = "full_total"
                line = "total_line"; sgn = 1.0
            else:
                yq1 = "y_q1_mar"; yh1 = "y_h1_mar"; yfull = "full_margin"
                line = "spread_line"; sgn = -1.0
            if yq1 not in sdf.columns or yfull not in sdf.columns:
                continue
            d = sdf.copy()
            L = pd.to_numeric(d[line], errors="coerce")
            exp_full = sgn * L
            exp_q1 = 0.25 * exp_full
            exp_h1 = 0.50 * exp_full
            exp_q2 = 0.25 * exp_full
            exp_h2 = 0.50 * exp_full
            d["_q1"] = pd.to_numeric(d[yq1], errors="coerce") - exp_q1
            d["_full"] = pd.to_numeric(d[yfull], errors="coerce") - exp_full
            if yh1 in d.columns:
                d["_h1"] = pd.to_numeric(d[yh1], errors="coerce") - exp_h1
                yq2_raw = pd.to_numeric(d[yh1], errors="coerce") - pd.to_numeric(d[yq1], errors="coerce")
                d["_q2"] = yq2_raw - exp_q2
                d["_h2"] = (pd.to_numeric(d[yfull], errors="coerce") - pd.to_numeric(d[yh1], errors="coerce")) - exp_h2
            else:
                d["_h1"] = np.nan; d["_q2"] = np.nan; d["_h2"] = np.nan
            pairs = [("q1_fg", "_q1", "_full"), ("q1_h1", "_q1", "_h1"),
                     ("h1_fg", "_h1", "_full"), ("q1_q2", "_q1", "_q2"),
                     ("h2_fg", "_h2", "_full"), ("h1_h2", "_h1", "_h2"),
                     ("q1_h2", "_q1", "_h2")]
            for pname, a, b in pairs:
                st = corr_stats(d[a], d[b])
                if st["n"] < 20:
                    continue
                corr_rows.append(dict(season=season, market=market, pair=pname,
                                      n=st["n"], pearson=st["pearson"],
                                      spearman=st["spearman"],
                                      tail_upper=st["tail_upper"],
                                      tail_lower=st["tail_lower"],
                                      tail_avg=st["tail_avg"],
                                      n_days=int(pd.to_numeric(
                                          d["date"].astype(str).str[:10].str.replace("-", ""),
                                          errors="coerce").nunique()) if "date" in d else None))
            # variance decomposition: 3-component Q1+Q2+H2 when 1H available;
            # otherwise 2-component Q1+Rest_FG for all seasons.
            comp_cols = ["_q1", "_q2", "_h2", "_full", "_h1"]
            ok = d[comp_cols].apply(pd.to_numeric, errors="coerce").notna().all(axis=1)
            dd = d.loc[ok].copy()
            if len(dd) >= 20:
                q1 = dd["_q1"].to_numpy(float); q2 = dd["_q2"].to_numpy(float)
                h2 = dd["_h2"].to_numpy(float); full = dd["_full"].to_numpy(float)
                h1 = dd["_h1"].to_numpy(float)
                vq1 = float(np.var(q1, ddof=1)); vq2 = float(np.var(q2, ddof=1))
                vh2 = float(np.var(h2, ddof=1)); vh1 = float(np.var(h1, ddof=1))
                vfg = float(np.var(full, ddof=1))
                c12 = float(np.cov(q1, q2, ddof=1)[0, 1])
                c1h = float(np.cov(q1, h2, ddof=1)[0, 1])
                c2h = float(np.cov(q2, h2, ddof=1)[0, 1])
                indep_fg = vq1 + vq2 + vh2
                indep_h1 = vq1 + vq2
                decomp_rows.append(dict(
                    season=season, market=market, n=int(len(dd)),
                    n_days=int(dd["date"].astype(str).str[:10].nunique()),
                    decomposition_scope="3-component Q1+Q2+H2",
                    var_q1=vq1, var_q2=vq2, var_h2=vh2, var_rest_fg=None,
                    var_h1=vh1, var_fg=vfg,
                    cov_q1_q2=c12, cov_q1_h2=c1h, cov_q2_h2=c2h,
                    cov_q1_rest_fg=None,
                    sum_var_components_fg=indep_fg,
                    variance_inflation_fg_vs_indep=float(vfg / indep_fg) if indep_fg > 0 else None,
                    excess_variance_fg=float(vfg - indep_fg),
                    sum_var_components_h1=indep_h1,
                    variance_inflation_h1_vs_indep=float(vh1 / indep_h1) if indep_h1 > 0 else None,
                    excess_variance_h1=float(vh1 - indep_h1),
                    var_share_q1=float(vq1 / vfg) if vfg > 0 else None,
                    var_share_q2=float(vq2 / vfg) if vfg > 0 else None,
                    var_share_h2=float(vh2 / vfg) if vfg > 0 else None,
                    var_share_rest_fg=None,
                    cov_share_fg=float((vfg - indep_fg) / vfg) if vfg > 0 else None,
                    correlation_q1_q2=float(c12 / math.sqrt(vq1 * vq2)) if vq1 > 0 and vq2 > 0 else None,
                    correlation_q1_h2=float(c1h / math.sqrt(vq1 * vh2)) if vq1 > 0 and vh2 > 0 else None,
                    correlation_q2_h2=float(c2h / math.sqrt(vq2 * vh2)) if vq2 > 0 and vh2 > 0 else None,
                ))
                # correlation-budgeted allocation across 1Q / 1H / FG residual legs
                x = np.column_stack([q1, h1, full])
                S = np.cov(x, rowvar=False, ddof=1)
                diagS = np.diag(np.diag(S))
                w_ind = erc_weights(diagS)
                w_dep = erc_weights(S)
                def port_var(w, M):
                    return float(w @ M @ w)
                w_eq = np.ones(3) / 3.0
                alloc_rows.append(dict(
                    season=season, market=market, n=int(len(dd)), leg_set="1Q+1H+FG",
                    cov_1q_1h=float(S[0, 1]), cov_1q_fg=float(S[0, 2]), cov_1h_fg=float(S[1, 2]),
                    corr_1q_1h=float(S[0, 1] / math.sqrt(S[0, 0] * S[1, 1])),
                    corr_1q_fg=float(S[0, 2] / math.sqrt(S[0, 0] * S[2, 2])),
                    corr_1h_fg=float(S[1, 2] / math.sqrt(S[1, 1] * S[2, 2])),
                    erc_independent_weights=[float(v) for v in w_ind],
                    erc_correlation_budgeted_weights=[float(v) for v in w_dep],
                    weight_shift_1q=float(w_dep[0] - w_ind[0]),
                    weight_shift_1h=float(w_dep[1] - w_ind[1]),
                    weight_shift_fg=float(w_dep[2] - w_ind[2]),
                    port_var_equal_weight=port_var(w_eq, S),
                    port_var_independent_erc=port_var(w_ind, S),
                    port_var_corr_budgeted_erc=port_var(w_dep, S),
                    var_reduction_corr_budget_vs_indep_erc=(
                        float(port_var(w_ind, S) - port_var(w_dep, S)) / port_var(w_ind, S)
                        if port_var(w_ind, S) > 0 else None),
                    var_reduction_corr_budget_vs_equal_weight=(
                        float(port_var(w_eq, S) - port_var(w_dep, S)) / port_var(w_eq, S)
                        if port_var(w_eq, S) > 0 else None),
                    diversification_ratio_corr_budgeted=(
                        float((w_dep @ np.sqrt(np.diag(S))) / math.sqrt(port_var(w_dep, S)))
                        if port_var(w_dep, S) > 0 else None),
                    note="ERC weights under empirical covariance vs diagonal (independent) covariance; higher correlation shifts weight away from correlated legs.",
                ))
            else:
                mask2 = d["_q1"].notna() & d["_full"].notna()
                d2 = d.loc[mask2].copy()
                if len(d2) >= 20:
                    q1 = d2["_q1"].to_numpy(float)
                    full = d2["_full"].to_numpy(float)
                    rest = full - q1
                    vq1 = float(np.var(q1, ddof=1)); vr = float(np.var(rest, ddof=1))
                    vfg = float(np.var(full, ddof=1))
                    c19 = float(np.cov(q1, rest, ddof=1)[0, 1])
                    indep_fg = vq1 + vr
                    decomp_rows.append(dict(
                        season=season, market=market, n=int(len(d2)),
                        n_days=int(d2["date"].astype(str).str[:10].nunique()),
                        decomposition_scope="2-component Q1+Rest_FG (1H unavailable)",
                        var_q1=vq1, var_q2=None, var_h2=None, var_rest_fg=vr,
                        var_h1=None, var_fg=vfg,
                        cov_q1_q2=None, cov_q1_h2=None, cov_q2_h2=None,
                        cov_q1_rest_fg=c19,
                        sum_var_components_fg=indep_fg,
                        variance_inflation_fg_vs_indep=float(vfg / indep_fg) if indep_fg > 0 else None,
                        excess_variance_fg=float(vfg - indep_fg),
                        sum_var_components_h1=None,
                        variance_inflation_h1_vs_indep=None,
                        excess_variance_h1=None,
                        var_share_q1=float(vq1 / vfg) if vfg > 0 else None,
                        var_share_q2=None, var_share_h2=None,
                        var_share_rest_fg=float(vr / vfg) if vfg > 0 else None,
                        cov_share_fg=float((vfg - indep_fg) / vfg) if vfg > 0 else None,
                        correlation_q1_q2=None, correlation_q1_h2=None, correlation_q2_h2=None,
                    ))
                    # 2-leg ERC allocation 1Q+FG
                    x = np.column_stack([q1, full])
                    S = np.cov(x, rowvar=False, ddof=1)
                    diagS = np.diag(np.diag(S))
                    w_ind = erc_weights(diagS)
                    w_dep = erc_weights(S)
                    def port_var2(w, M):
                        return float(w @ M @ w)
                    w_eq = np.ones(2) / 2.0
                    alloc_rows.append(dict(
                        season=season, market=market, n=int(len(d2)), leg_set="1Q+FG",
                        cov_1q_1h=None, cov_1q_fg=float(S[0, 1]), cov_1h_fg=None,
                        corr_1q_1h=None,
                        corr_1q_fg=float(S[0, 1] / math.sqrt(S[0, 0] * S[1, 1])),
                        corr_1h_fg=None,
                        erc_independent_weights=[float(v) for v in w_ind],
                        erc_correlation_budgeted_weights=[float(v) for v in w_dep],
                        weight_shift_1q=float(w_dep[0] - w_ind[0]),
                        weight_shift_1h=None,
                        weight_shift_fg=float(w_dep[1] - w_ind[1]),
                        port_var_equal_weight=port_var2(w_eq, S),
                        port_var_independent_erc=port_var2(w_ind, S),
                        port_var_corr_budgeted_erc=port_var2(w_dep, S),
                        var_reduction_corr_budget_vs_indep_erc=(
                            float(port_var2(w_ind, S) - port_var2(w_dep, S)) / port_var2(w_ind, S)
                            if port_var2(w_ind, S) > 0 else None),
                        var_reduction_corr_budget_vs_equal_weight=(
                            float(port_var2(w_eq, S) - port_var2(w_dep, S)) / port_var2(w_eq, S)
                            if port_var2(w_eq, S) > 0 else None),
                        diversification_ratio_corr_budgeted=(
                            float((w_dep @ np.sqrt(np.diag(S))) / math.sqrt(port_var2(w_dep, S)))
                            if port_var2(w_dep, S) > 0 else None),
                        note="2-leg ERC (1Q, FG) because 1H historical scores are unavailable for this season.",
                    ))
    log(f"  corr_rows={len(corr_rows)} decomp_rows={len(decomp_rows)} alloc_rows={len(alloc_rows)}")
    return dict(correlation_matrix=corr_rows, variance_decomposition=decomp_rows,
                correlation_budget_allocation=alloc_rows,
                tail_definition="20% tail: P(V>q80|U>q80) and P(V<q20|U<q20), +1/+2 smoothing",
                residual_definition="actual minus naive fraction (0.25/0.50/1.0) of full-game line; spreads use home margin and -spread_line")


# ---------------------------------------------------------------------------
# 5) Early-settlement velocity shootout
# ---------------------------------------------------------------------------
def et_minutes(ts_epoch):
    dt = datetime.fromtimestamp(int(ts_epoch), tz=ET)
    return dt.hour * 60 + dt.minute


def wave_of(ts_epoch):
    m = et_minutes(ts_epoch)
    if m <= 19 * 60 + 30:
        return "W1_EAST"
    if m <= 21 * 60 + 30:
        return "W2_MID"
    return "W3_WEST"


def build_velocity_legs(z, fg_close):
    log("building velocity leg tables ...")
    # period legs: model-favored side with positive edge after fee
    p = z.copy()
    p["ask_y"] = p["ya"]; p["ask_n"] = p["no_ask"]
    p["fee_y"] = kalshi_fee(p["ask_y"]); p["fee_n"] = kalshi_fee(p["ask_n"])
    p["p_model"] = p["p_VAR_T2735U"]
    p["edge_y"] = p["p_model"] - p["ask_y"] - p["fee_y"]
    p["edge_n"] = (1.0 - p["p_model"]) - p["ask_n"] - p["fee_n"]
    p["side"] = np.where(p["edge_n"] > p["edge_y"], "no", "yes")
    p["edge"] = np.maximum(p["edge_y"], p["edge_n"])
    is_no = p["side"].eq("no")
    p["ask_side"] = np.where(is_no, p["ask_n"], p["ask_y"])
    p["hit"] = np.where(is_no, 1.0 - p["y_yes"], p["y_yes"])
    p["cost"] = p["ask_side"] + kalshi_fee(p["ask_side"])
    p["eligible"] = (p["edge"] > 0.0) & p["ask_side"].notna() & p["ask_side"].between(0.01, 0.99)
    p["wave"] = [wave_of(t) for t in p["tip_ts"]]
    p["leg_id"] = "P|" + p["ticker"].astype(str)
    p["kind"] = "period"
    p["entry_ts"] = p["tip_ts"].astype(float)
    p["settle_ts"] = p["close_ts"].astype(float)
    p["settle_assumption"] = "actual close_ts"
    p["et_date"] = p["et_date"].astype(str)
    p["et_day_idx"] = p["et_date"]
    period_legs = p[p["eligible"]].copy()

    # FG legs: main closing legs, YES side (no FBQ-494 model for FG)
    g = fg_close.copy()
    g["ask_side"] = g["ya"]
    g["cost"] = g["ya"] + kalshi_fee(g["ya"])
    g["hit"] = g["y_yes"]
    g["leg_id"] = "FG|" + g["ticker"].astype(str)
    g["kind"] = "fg"
    tip_ts = pd.to_datetime(g["tip_utc"], utc=True).map(lambda x: x.timestamp())
    g["entry_ts"] = tip_ts.astype(float)
    g["settle_ts"] = g["entry_ts"] + 2.5 * 3600.0
    g["settle_assumption"] = "tip + 2.5h (documented)"
    g["wave"] = [wave_of(t) for t in g["entry_ts"]]
    g["et_date"] = g["et_date"].astype(str)
    g["fg_spread"] = g["ya"] - g["yb"]
    g["stale_or_wide"] = (g["minutes_to_tip"] > 240) | (g["fg_spread"] > 0.051)
    g["eligible_fresh"] = (g["ask_side"].notna() & g["ask_side"].between(0.01, 0.99)
                           & ~g["stale_or_wide"])
    g["eligible"] = g["eligible_fresh"]
    g["edge"] = np.nan
    g["side"] = "yes"
    fg_legs = g[g["eligible"]].copy()

    # Forced 1H settlement for V1 diagnostic: per-game actual 1H median duration
    dur_1h = period_legs[period_legs["period"] == "1H"].assign(
        dur=lambda x: x["close_ts"].astype(float) - x["entry_ts"].astype(float)
    ).groupby("gid")["dur"].median().to_dict()
    global_1h_dur = float(period_legs[period_legs["period"] == "1H"].assign(
        dur=lambda x: x["close_ts"].astype(float) - x["entry_ts"].astype(float)
    )["dur"].median())
    fg_legs["forced_1h_settle_ts"] = [
        t + (dur_1h.get(gid, global_1h_dur) if wave == "W1_EAST" else 2.5 * 3600.0)
        for t, gid, wave in zip(fg_legs["entry_ts"], fg_legs["gid"], fg_legs["wave"])
    ]
    meta = dict(
        period_legs_total=int(len(p)), period_legs_eligible=int(len(period_legs)),
        fg_legs_total=int(len(g)), fg_legs_eligible=int(len(fg_legs)),
        fg_legs_excluded_stale_or_wide=int((~g["eligible"]).sum()),
        fg_stale_close_gt240min=int((g["minutes_to_tip"] > 240).sum()),
        fg_wide_spread_gt5c=int((g["fg_spread"] > 0.051).sum()),
        fg_games_total=int(g["gid"].nunique()), fg_games_eligible=int(fg_legs["gid"].nunique()),
        fg_exclusion_rule="exclude minutes_to_tip>240 or spread>5c (stale/wide close snapshot)",
        period_eligible_by_wave=period_legs["wave"].value_counts().to_dict(),
        fg_eligible_by_wave=fg_legs["wave"].value_counts().to_dict(),
        period_all_by_wave=p["wave"].value_counts().to_dict(),
        fg_all_by_wave=g["wave"].value_counts().to_dict(),
        global_median_1h_duration_min=global_1h_dur / 60.0,
        period_settle_duration_min_by_period={
            per: float((grp["close_ts"].astype(float) - grp["tip_ts"].astype(float)).median() / 60.0)
            for per, grp in p.groupby("period")
        },
        fg_settle_assumption_min=150.0,
        tip_hour_et_distribution=[float(v) for v in
                                  sorted(set((datetime.fromtimestamp(int(t), tz=ET).hour +
                                              datetime.fromtimestamp(int(t), tz=ET).minute / 60.0)
                                             for t in fg_legs["entry_ts"]))],
    )
    log(f"  period eligible={len(period_legs)}/{len(p)} FG={len(fg_legs)}/{len(g)} "
        f"global_1h_dur={global_1h_dur/60:.1f}m")
    return period_legs, fg_legs, meta


def build_variants(period_legs, fg_legs):
    # Common columns to keep
    keep_per = ["leg_id", "ticker", "gid", "et_date", "wave", "entry_ts", "settle_ts",
                "ask_side", "cost", "hit", "side", "edge", "kind", "period", "market"]
    keep_fg = ["leg_id", "ticker", "gid", "et_date", "wave", "entry_ts", "settle_ts",
               "forced_1h_settle_ts", "ask_side", "cost", "hit", "side", "kind", "market"]
    per = period_legs[keep_per].copy()
    fg = fg_legs[keep_fg].copy()
    per["forced_1h_settle_ts"] = per["settle_ts"]
    fg["period"] = "FG"; fg["side"] = "yes"; fg["edge"] = np.nan
    cols = ["leg_id", "ticker", "gid", "et_date", "wave", "entry_ts", "settle_ts",
            "forced_1h_settle_ts", "ask_side", "cost", "hit", "side", "kind", "period", "market", "edge"]
    per = per.reindex(columns=cols)
    fg = fg.reindex(columns=cols)
    all_legs = pd.concat([per, fg], ignore_index=True)

    def sel(period_cond, fg_waves, force_settle=False):
        a = per[period_cond].copy()
        b = fg[fg["wave"].isin(fg_waves)].copy()
        if force_settle:
            b["settle_ts"] = b["forced_1h_settle_ts"]
        return pd.concat([a, b], ignore_index=True)[cols]

    variants = {
        "V0_FG_SIMULTANEOUS": sel(per["period"].eq("__none__"), ["W1_EAST", "W2_MID", "W3_WEST"]),
        "V1_EAST_FG_TO_WEST_FG": sel(per["period"].eq("__none__"), ["W1_EAST", "W3_WEST"]),
        "V1_FG_FORCED_1H_SETTLE": sel(per["period"].eq("__none__"), ["W1_EAST", "W3_WEST"], True),
        "V2_EAST_1H_TO_WEST_FG": sel((per["period"] == "1H") & (per["wave"] == "W1_EAST"), ["W3_WEST"]),
        "V2_NO_ROLLOVER": sel((per["period"] == "1H") & (per["wave"] == "W1_EAST"), []),
        "V3_EAST_1Q_TO_MID_TO_WEST": sel((per["period"] == "1Q") & (per["wave"].isin(["W1_EAST", "W2_MID"])), ["W3_WEST"]),
    }
    # unique id within variant (period tickers unique; FG tickers unique)
    for k, v in variants.items():
        v.drop_duplicates(subset=["leg_id"], inplace=True)
        v.reset_index(drop=True, inplace=True)
    return variants, all_legs


def assign_synthetic_draws(all_legs, n_draws=N_SYNTH_DRAWS):
    rng = np.random.default_rng(SEED + 12345)
    ids = all_legs["leg_id"].astype(str).to_numpy()
    uniq, inv = np.unique(ids, return_inverse=True)
    U = rng.random((len(uniq), n_draws))
    out = {}
    for i, lid in enumerate(uniq):
        out[lid] = U[i]
    return out


def simulate_once(legs, B0, payout_vector):
    """Discrete flat-1-contract event simulator with settlement-gated cash release."""
    n = len(legs)
    if n == 0:
        return dict(final_cash=float(B0), profit=0.0, n_trades=0, n_skipped=0,
                    turnover=0.0, daily=None, equity_min=float(B0), equity_max=float(B0))
    ent = legs["entry_ts"].to_numpy(float)
    stl = legs["settle_ts"].to_numpy(float)
    cost = legs["cost"].to_numpy(float)
    payout = np.asarray(payout_vector, float)
    etd = legs["et_date"].astype(str).to_numpy()
    # Build event list: settlements type 0, entries type 1
    ev = []
    for i in range(n):
        ev.append((stl[i], 0, i))
        ev.append((ent[i], 1, i))
    ev.sort(key=lambda x: (x[0], x[1], x[2]))
    cash = float(B0)
    scheduled = np.zeros(n, dtype=float)  # payout amount scheduled if bought
    bought = np.zeros(n, dtype=bool)
    profit_by_date = {}
    eq = [cash]
    for ts, typ, i in ev:
        if typ == 0:
            if bought[i] and scheduled[i] > 0:
                cash += scheduled[i]
                eq.append(cash)
        else:
            if cash + 1e-12 >= cost[i] and cost[i] > 0:
                cash -= cost[i]
                bought[i] = True
                scheduled[i] = payout[i]
                d = etd[i]
                profit_by_date[d] = profit_by_date.get(d, 0.0) + (payout[i] - cost[i])
                eq.append(cash)
    final = cash + scheduled[bought].sum() if False else cash
    # Note: cash includes payouts released by settlement events; for same-timestamp
    # settlement after last entry, event sorting already processes them. Any unbought
    # schedules are zero. Final cash is correct.
    n_trades = int(bought.sum())
    skipped = int((~bought).sum())
    turnover = float(cost[bought].sum())
    return dict(final_cash=float(cash), profit=float(cash - B0),
                n_trades=n_trades, n_skipped=skipped, turnover=turnover,
                daily=profit_by_date, equity_min=float(min(eq)), equity_max=float(max(eq)))


def run_velocity(period_legs, fg_legs, variants, all_legs):
    log("running early-settlement velocity shootout ...")
    dates = sorted(period_legs["et_date"].unique().tolist())
    # include any dates in FG not in period
    dates = sorted(set(dates) | set(fg_legs["et_date"].unique().tolist()))
    n_days = len(dates)
    date_idx = {d: i for i, d in enumerate(dates)}
    # shared circular 5-day block bootstrap paths
    rng = np.random.default_rng(SEED + 777)
    n_blocks = int(math.ceil(n_days / BLOCK_DAYS))
    starts = rng.integers(0, n_days, size=(B_BOOT, n_blocks))
    offs = np.arange(BLOCK_DAYS)[None, :]
    blocks = (starts[:, :, None] + offs[None, :, :]) % n_days
    boot_idx = blocks.reshape(B_BOOT, n_blocks * BLOCK_DAYS)[:, :n_days].astype(np.int32)

    # synthetic U draws shared by leg id
    Umap = assign_synthetic_draws(all_legs, N_SYNTH_DRAWS)

    # Precompute daily vectors for each (variant, scenario, B0)
    cell_results = []
    daily_store = {}
    for vname, legs in variants.items():
        legs = legs.sort_values(["entry_ts", "ticker"]).reset_index(drop=True)
        lids = legs["leg_id"].astype(str).tolist()
        ask = legs["ask_side"].to_numpy(float)
        hits = legs["hit"].to_numpy(float)
        # synthetic payout matrices per scenario per draw
        syn_payouts = {}
        for sname, edge, is_syn in SCENARIOS:
            if not is_syn:
                continue
            syn_payouts[sname] = []
            for dr in range(N_SYNTH_DRAWS):
                u = np.array([Umap.get(lid, np.array([0.5] * N_SYNTH_DRAWS))[dr] for lid in lids])
                p_hit = np.clip(ask + edge, 0.01, 0.99)
                syn_payouts[sname].append((u < p_hit).astype(float))
        for sname, edge, is_syn in SCENARIOS:
            for B0 in B0_LIST:
                if sname == "REAL_ASK_edge0":
                    sims = [simulate_once(legs, B0, hits)]
                    daily_mat = np.zeros((1, n_days))
                    for d, prof in sims[0]["daily"].items():
                        if d in date_idx:
                            daily_mat[0, date_idx[d]] = prof
                    # if any date not captured keep zeros
                    daily_avg = daily_mat.mean(axis=0)
                    trades = float(sims[0]["n_trades"]); skipped = float(sims[0]["n_skipped"])
                    turnover = float(sims[0]["turnover"])
                    final_cash = float(sims[0]["final_cash"])
                else:
                    sims = []
                    daily_mat = np.zeros((N_SYNTH_DRAWS, n_days))
                    for dr in range(N_SYNTH_DRAWS):
                        sm = simulate_once(legs, B0, syn_payouts[sname][dr])
                        sims.append(sm)
                        for d, prof in sm["daily"].items():
                            if d in date_idx:
                                daily_mat[dr, date_idx[d]] = prof
                    daily_avg = daily_mat.mean(axis=0)
                    trades = float(np.mean([s["n_trades"] for s in sims]))
                    skipped = float(np.mean([s["n_skipped"] for s in sims]))
                    turnover = float(np.mean([s["turnover"] for s in sims]))
                    final_cash = float(np.mean([s["final_cash"] for s in sims]))
                # bootstrap path profits from daily avg
                boot_sums = daily_avg[boot_idx].sum(axis=1)  # shape B
                boot_delta = boot_sums / B0
                cell = dict(
                    variant=vname, scenario=sname, edge=edge, B0=B0,
                    n_legs=int(len(legs)),
                    n_trades=trades, n_skipped=skipped,
                    avg_trades_per_day=float(trades / n_days) if n_days else None,
                    turnover=turnover,
                    total_profit=float(daily_avg.sum()),
                    profit_per_B0=float(daily_avg.sum() / B0),
                    roi_on_turnover=(float(daily_avg.sum() / turnover) if turnover > 0 else None),
                    final_cash=final_cash,
                    boot_profit_per_B0_mean=float(boot_delta.mean()),
                    boot_profit_per_B0_ci=[float(np.percentile(boot_delta, 2.5)),
                                           float(np.percentile(boot_delta, 97.5))],
                    boot_p_two_zero=(lambda d: float(min(1.0, 2.0 * min(
                        (np.sum(d <= 0.0) + 1.0) / (B_BOOT + 1.0),
                        (np.sum(d >= 0.0) + 1.0) / (B_BOOT + 1.0)))))(boot_delta),
                )
                cell["id"] = f"{vname}|{sname}|B0={B0:g}"
                cell_results.append(cell)
                daily_store[cell["id"]] = daily_avg / B0
        log(f"  simulated {vname} legs={len(legs)}")

    # Comparisons + XRES-033 noise floor
    def delta_control_for(control_id):
        # compute start-date offset noise floor from control daily EV vector
        vec = daily_store[control_id]
        spreads_by_window = {}
        all_spreads = []
        for L in [3, 5, 7]:
            if L >= n_days:
                continue
            vals = []
            for s in range(0, n_days - L + 1):
                off_vals = []
                for o in [0, 1, 2, 3]:
                    if s + o + L > n_days:
                        continue
                    off_vals.append(float(vec[s + o:s + o + L].mean()))
                if len(off_vals) >= 2:
                    vals.append(float(max(off_vals) - min(off_vals)))
            spreads_by_window[str(L)] = vals
            all_spreads.extend(vals)
        if not all_spreads:
            return dict(delta_p95=None, delta_p50=None, delta_mean=None, windows={})
        return dict(delta_p95=float(np.percentile(all_spreads, 95)),
                    delta_p50=float(np.percentile(all_spreads, 50)),
                    delta_mean=float(np.mean(all_spreads)),
                    windows={k: (float(np.percentile(v, 95)) if v else None)
                             for k, v in spreads_by_window.items()},
                    windows_days=[3, 5, 7], offsets_days=[0, 1, 2, 3],
                    definition="95th pct of max-min daily EV spread across start-date offsets, adapted to 18 dates")

    # define comparison families
    comparisons_def = [
        ("V1_EAST_FG_TO_WEST_FG", "V0_FG_SIMULTANEOUS"),
        ("V2_EAST_1H_TO_WEST_FG", "V0_FG_SIMULTANEOUS"),
        ("V3_EAST_1Q_TO_MID_TO_WEST", "V0_FG_SIMULTANEOUS"),
        ("V1_FG_FORCED_1H_SETTLE", "V0_FG_SIMULTANEOUS"),
        ("V2_NO_ROLLOVER", "V0_FG_SIMULTANEOUS"),
        ("V1_FG_FORCED_1H_SETTLE", "V1_EAST_FG_TO_WEST_FG"),
        ("V2_EAST_1H_TO_WEST_FG", "V2_NO_ROLLOVER"),
    ]
    comp_rows = []
    noise_cache = {}
    for sname, edge, is_syn in SCENARIOS:
        for B0 in B0_LIST:
            for var, ctrl in comparisons_def:
                vid = f"{var}|{sname}|B0={B0:g}"
                cid = f"{ctrl}|{sname}|B0={B0:g}"
                if vid not in daily_store or cid not in daily_store:
                    continue
                diff_daily = daily_store[vid] - daily_store[cid]
                boot_delta = diff_daily[boot_idx].sum(axis=1)
                ci = [float(np.percentile(boot_delta, 2.5)), float(np.percentile(boot_delta, 97.5))]
                p_two = float(min(1.0, 2.0 * min(
                    (np.sum(boot_delta <= 0.0) + 1.0) / (B_BOOT + 1.0),
                    (np.sum(boot_delta >= 0.0) + 1.0) / (B_BOOT + 1.0))))
                if cid not in noise_cache:
                    noise_cache[cid] = delta_control_for(cid)
                dc = noise_cache[cid]
                delta_ev = float(diff_daily.sum())
                dc_p95 = dc["delta_p95"]
                pass_noise = bool(dc_p95 is not None and delta_ev > 2.0 * dc_p95)
                comp_rows.append(dict(
                    id=f"{var}|vs|{ctrl}|{sname}|B0={B0:g}",
                    variant=var, control=ctrl, scenario=sname, B0=B0,
                    delta_EV=delta_ev, delta_ci=ci, p_two=p_two,
                    control_delta_control_p95=dc_p95,
                    two_x_delta_control=(2.0 * dc_p95 if dc_p95 is not None else None),
                    passes_noise_gate=pass_noise,
                    direction="positive" if delta_ev > 0 else "nonpositive",
                    note="EV = total_profit / B0; bootstrap paired on shared date-index paths."))
    pv = [c["p_two"] for c in comp_rows]
    qbh = bh_adjust(pv); qhm = holm_adjust(pv)
    for c, a, b in zip(comp_rows, qbh, qhm):
        c["q_bh"] = a; c["q_holm"] = b
    n_bh = int(np.nansum(np.asarray(qbh) <= 0.05))
    n_holm = int(np.nansum(np.asarray(qhm) <= 0.05))

    log(f"  velocity cells={len(cell_results)} comparisons={len(comp_rows)} BH<=0.05={n_bh} Holm<=0.05={n_holm}")
    return dict(
        wave_definitions=dict(W1_EAST="tip ET <=19:30", W2_MID="19:30<tip ET<=21:30",
                              W3_WEST="tip ET >21:30"),
        variants=dict(
            V0_FG_SIMULTANEOUS="all FG main legs (W1+W2+W3) traded at tip, FG settle tip+2.5h",
            V1_EAST_FG_TO_WEST_FG="W1 East FG -> W3 West FG, actual FG settlement",
            V1_FG_FORCED_1H_SETTLE="same legs as V1 but W1 East FG capital released at matched-game actual 1H settlement duration",
            V2_EAST_1H_TO_WEST_FG="W1 East 1H model-edge legs -> W3 West FG",
            V2_NO_ROLLOVER="W1 East 1H model-edge legs only, no West FG deployment",
            V3_EAST_1Q_TO_MID_TO_WEST="W1 East 1Q -> W2 Mid 1Q -> W3 West FG"),
        eligibility=dict(
            period="model-favored side (p_VAR_T2735U) with strict positive edge after exact taker fee; flat 1 contract per eligible leg",
            fg="quoted YES side of main closing FG total/spread legs; flat 1 contract; no FBQ-494 FG model; SYNTH scenarios are geometry-only",
            controller="discrete cash ledger; settlement-gated capital release; skip leg if cash < ask+fee",
            fg_settlement="tip + 2.5h (documented assumption; period uses actual close_ts)"),
        n_days=n_days, dates=dates,
        bootstrap=dict(B=B_BOOT, block_days=BLOCK_DAYS, type="paired circular block on 18 ET date index, shared across variants/B0/scenarios",
                       n_synth_draws=N_SYNTH_DRAWS),
        cells=cell_results, comparisons=comp_rows,
        delta_control=noise_cache,
        multiplicity=dict(n_cells=len(cell_results), n_comparisons=len(comp_rows),
                          n_bh_0_05=n_bh, n_holm_0_05=n_holm,
                          method="BH+Holm over full comparison grid (variant x scenario x B0)"),
        scenario_note="REAL_ASK_edge0 uses realized period/FG outcomes; SYNTH_edge2pp/4pp use synthetic Bernoulli p_hit=clip(ask+edge,0.01,0.99) averaged over 20 seeded draws. SYNTH is staking/geometry stress only, NOT a real edge claim.",
    )


def maker_audit():
    log("maker simulator coverage audit ...")
    spec = importlib.util.spec_from_file_location("maker_sim_slq059", MAKER_SIM)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    s = mod.standardize_shadow_cache(SHADOW_SIM)
    series = sorted(s.get("series", pd.Series([], dtype=str)).astype(str).unique().tolist())
    overlap = [x for x in series if "NBA" in x and ("1Q" in x or "1H" in x or "TOTAL" in x or "SPREAD" in x)]
    out = dict(
        shadow_sim_rows=int(len(s)),
        shadow_series=series[:50],
        n_series=int(len(series)),
        nba_game_period_or_fg_overlap_series=overlap,
        fill_bid_rate=float(pd.to_numeric(s.get("fill_bid", pd.Series(dtype=float)), errors="coerce").mean()) if len(s) else None,
        fill_1c_rate=float(pd.to_numeric(s.get("fill_1c", pd.Series(dtype=float)), errors="coerce").mean()) if len(s) else None,
        maker_roi_claim=None,
        note="Zero overlap with NBA 1Q/1H/FG game spreads/totals; no maker ROI/EDGE claim is possible or made. Simulator invoked for coverage audit only.",
    )
    log(f"  maker shadow rows={out['shadow_sim_rows']} overlap={len(overlap)}")
    return out


def build_markdown(res):
    L = []
    A = L.append
    def rm(x):
        return "NA" if x is None else f"{float(x):.3f}"

    def fm(x, nd=4, pct=False):
        if x is None:
            return "NA"
        try:
            v = float(x)
            if not math.isfinite(v):
                return "NA"
            return f"{v*100:.2f}%" if pct else f"{v:.{nd}f}"
        except Exception:
            return str(x)
    A(f"# {res['study']} — {res['title']}")
    A("")
    A("**Research only. Read-only inputs. No bets, APIs, live wiring, DB writes, or git actions.**")
    A("")
    A("## Strongest counterargument (tested head-on)")
    A("")
    A("Even if FBQ-494's variance-scaling recalibration is a real model fix, it need not be a tradable edge: (1) at real Kalshi asks the period model still has to clear bid-ask spread plus the exact taker fee; (2) FBQ-494's largest alpha gaps sit on alt rungs where period liquidity/depth is unmeasured (single 2h-pre-tip snapshot, no sizes) and may be worse than the top-of-book spread suggests; (3) no maker fill data exists for NBA 1Q/1H/FG (shadow_sim overlap is zero), so any maker-based rescue is untestable; (4) sequential early-settlement capital velocity cannot create positive EV under martingale/EV conservation—it only changes how often capital is exposed; and (5) 1Q/1H residuals are strongly correlated with the full-game outcome, so treating them as independent diversifiers overstates risk capacity. The tests below evaluate each counterargument directly on real asks/outcomes and on synthetic staking-geometry stress.")
    A("")
    A("## Data, guardrails, and metadata")
    A("")
    A(f"- **Study:** `{res['study']}` | seed={res['seed']} | bootstrap B={res['bootstrap']['B']} | block={res['bootstrap']['block_days']} days")
    A(f"- **F3 real Kalshi period panel:** n={res['data']['f3_panel_legs']:,} legs, {res['data']['f3_games']} games, {res['data']['f3_n_days']} ET dates, {res['date_min']}..{res['date_max']}; excluded Nov 28-29.")
    A(f"- **Metadata (XRES-031):** train_seasons={res['train_seasons']}, test_seasons={res['test_seasons']}, date_min={res['date_min']}, date_max={res['date_max']}, n_days={res['n_days']}, n={res['n']}.")
    A(f"- **F1/F2 historical panel:** n={res['data']['hist_rows']:,} rows (1Q estimable; 1H F1/F2 not estimable because 2023-24/2024-25 1H team scores are absent).")
    A(f"- **Fee:** exact taker `ceil(0.07*ask*(1-ask)*100)/100`. **Price sources:** real Kalshi period asks (F3), real full-game closing lines (F1/F2); zero-vig `translated_main_fair` never used for ROI/EDGE.")
    A(f"- **Maker audit:** `{res['maker']['note']}` (shadow rows={res['maker']['shadow_sim_rows']}, NBA period/FG overlap series={len(res['maker']['nba_game_period_or_fg_overlap_series'])}; fill_bid={fm(res['maker']['fill_bid_rate'],3)}, fill_1c={fm(res['maker']['fill_1c_rate'],3)} reference only).")
    A("")
    la = res["liquidity"]
    A("## 1) Liquidity / friction audit: NBA 1Q/1H vs full game")
    A("")
    A("Period quotes come from `periods/snapshots.json` (one top-of-book quote per ticker at tip-2h, **no sizes**). Full-game quotes come from `quote_time_log` (~26 snapshots/ticker; sizes available).")
    A("")
    A("| scope | price band | n | dates | mean spread | median spread | p90 spread | mean fee@mid | mean friction (half-spread+fee) | depth? |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in la["period_raw_summary"] + la["fg_2h_summary"] + la["fg_close_summary"]:
        A(f"| {r['scope']} | {r['band']} | {r['n']:,} | {r['n_dates']} | {r['mean_spread']:.4f} | {r['median_spread']:.4f} | {r['p90_spread']:.4f} | {r['mean_fee']:.4f} | {r['mean_friction']:.4f} | {r['has_size_depth']} |")
    A("")
    rpf = la["period_vs_fg"]
    A(f"- Period vs FG nearest-2h mean spread ratio (ALL): **{rpf['period_vs_FG_2h_spread_ratio_ALL']:.2f}×**; vs FG closing: **{rpf['period_vs_FG_close_spread_ratio_ALL']:.2f}×**. Period top-of-book spreads are wider than FG closing but comparable to FG at tip-2h; period has no depth/size fields and only one snapshot, so true executable depth and quote decay cannot be measured.")
    A(f"- FG quote cadence: median snapshots/ticker={la['fg_cadence']['med_snaps']:.1f}, median gap={la['fg_cadence']['med_gap_min']:.1f} min (p90={la['fg_cadence']['p90_gap_min']:.1f} min). Period source provides one quote at tip-2h and does not expose bid/ask sizes.")
    fcf = la.get('fg_close_freshness', {})
    A(f"- FG close freshness caveat: {fcf.get('n_stale_gt240min', 'NA')}/{fcf.get('n_legs', 'NA')} closing main legs ({fcf.get('n_games_with_stale', 'NA')}/{fcf.get('n_games', 'NA')} games) only have >4h-pre-tip quotes (mostly ~18-21h); {fcf.get('n_spread_gt5c', 'NA')} have 45c spread. Velocity eligibility excludes stale/wide FG quotes; liquidity audit retains them and flags this as a depth/freshness limitation.")
    A("")
    A("## 2) F1/F2 walk-forward alt-rung probability gap vs naive sqrt(t)")
    A("")
    A("Table shows `VAR_T2735U` mean absolute model-vs-naive probability gap at signed z offsets of the naive sqrt(t) line; gap is computed at each z on the naive sigma grid and compared to a 2c friction benchmark (see liquidity audit for band-specific friction).")
    A("")
    A("| fold | market | z | n games | n dates | mean abs gap (model-naive) | frac abs gap>2c | mean sigma ratio model/naive | gid CI | p(gid) | q_bh | q_holm |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for t in res["f1f2"]["tests"]:
        if t["cluster"] != "gid" or t["spec"] != "VAR_T2735U":
            continue
        A(f"| {t['fold']} | {t['market']} | {t['z']:+.1f} | {t['n_games']} | {t['n_days']} | {t['mean_abs_gap']:.4f} | {t['frac_abs_gap_gt_2c']:.2%} | {t['mean_sigma_ratio']:.3f} | [{fm(t['mean_abs_gap_ci'][0])}, {fm(t['mean_abs_gap_ci'][1])}] | {fm(t['p_two_mean_abs_gap'])} | {fm(t['q_bh'])} | {fm(t['q_holm'])} |")
    A("")
    m2 = res["f1f2"]["multiplicity"]
    A(f"- Full grid: tests={m2['n_tests']}, BH<=0.05={m2['n_bh_0_05']}, Holm<=0.05={m2['n_holm_0_05']}. The gap is a model recalibration, not an ask-relative edge; 1H F1/F2 cannot be estimated from available historical team scores.")
    A("")
    A("## 3) F3 real-ask taker ROI arms by z band & spread/pace regimes")
    A("")
    A("Flat 1-contract taker policy on the model-favored side only when strict positive model edge after exact fee; regimes split at spread<=1c vs >1c and pace terciles. Cluster bootstrap on gid and ET date.")
    A("")
    A("Top arms by ROI (n>=20; full table in JSON):")
    A("")
    A("| arm | n | games | dates | avg ask | hit | ROI | gid CI | date CI | p_gid | p_date | q_bh_min | status |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|")
    for r in res["f3_arms"]["best_arms"]:
        A(f"| {r['arm'].replace('|',' / ')} | {r['n']} | {r['n_games']} | {r['n_days']} | {fm(r['avg_ask'],3)} | {fm(r['hit_rate'],3)} | {fm(r['roi'])} | [{fm(r['ci_gid'][0])}, {fm(r['ci_gid'][1])}] | [{fm(r['ci_date'][0])}, {fm(r['ci_date'][1])}] | {fm(r['p_gid'])} | {fm(r['p_date'])} | {fm(r['q_bh_min'])} | {r['status']} |")
    A("")
    m3 = res["f3_arms"]["multiplicity"]
    n_pos_both = sum(1 for r in res["f3_arms"]["arms"] if r["n_both_ci_positive"])
    A(f"- Full grid: arms={m3['n_arms']}, tests={m3['n_tests']}, BH<=0.05={m3['n_bh_0_05']}, Holm<=0.05={m3['n_holm_0_05']}; arms with both gid and date 95% CI > 0: **{n_pos_both}**; positive-ROI BH<=0.05 arms: **{m3.get('n_positive_bh_arms', 'NA')}**, negative-ROI BH<=0.05 arms: **{m3.get('n_negative_bh_arms', 'NA')}**.")
    if res["f3_arms"].get("positive_bh_arms"):
        A("")
        A("**Positive-ROI arms passing BH<=0.05** (all are the isolated z=-1.5 model-edge high-price total cluster):")
        A("")
        A("| arm | n | games | dates | avg ask | hit | ROI | gid CI | date CI | p_gid | p_date | BH q | Holm q | status |")
        A("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|")
        for r in res["f3_arms"]["positive_bh_arms"]:
            A(f"| {r['arm'].replace('|',' / ')} | {r['n']} | {r['n_games']} | {r['n_days']} | {fm(r['avg_ask'],3)} | {fm(r['hit_rate'],3)} | {fm(r['roi'])} | [{fm(r['ci_gid'][0])}, {fm(r['ci_gid'][1])}] | [{fm(r['ci_date'][0])}, {fm(r['ci_date'][1])}] | {fm(r['p_gid'])} | {fm(r['p_date'])} | {fm(r['q_bh_min'])} | {fm(r['q_holm_min'])} | {r['status']} |")
        det = res["f3_arms"]["isolated_z_minus1_5_model_edge_detail"]
        A("")
        A(f"- Isolated z=-1.5 arm detail: n={det['n']} trades, {det['n_games']} games, {det['n_days']} dates, profit=${fm(det['profit'],2)} on cost=${fm(det['cost'],2)}, ROI={fm(det['roi'], pct=True)}. Composition:")
        A("")
        A("| period | market | side | n | avg ask | hit | avg p_model | avg edge | ROI |")
        A("|---|---|---|---:|---:|---:|---:|---:|---:|")
        for x in det["by_period_market_side"]:
            A(f"| {x['period']} | {x['market']} | {x['side']} | {x['n']} | {fm(x['avg_ask'],3)} | {fm(x['hit_rate'],3)} | {fm(x['avg_p_model'],3)} | {fm(x['avg_edge'],4)} | {fm(x['roi'], pct=True)} |")
        A("")
        A(f"- Caveat: {det['caveat']}")
    A("")
    A("## 4) 1Q/1H vs FG residual correlation structure, variance decomposition, and correlation-budgeted allocation")
    A("")
    A("Residuals are actual minus naive linear period share (0.25 for 1Q, 0.50 for 1H/2H) of the full-game line; spreads use home margin and expected home margin = -spread_line. Tail dependence is 20% tail conditional same-tail probability.")
    A("")
    A("| season | market | q1-fg Pearson | q1-fg Spearman | q1-fg tail | q1-h1 Pearson | h1-fg Pearson | q1-1H? |")
    A("|---|---|---:|---:|---:|---:|---:|---|")
    for r in res["correlation"]["correlation_matrix"]:
        if r["pair"] not in ("q1_fg", "q1_h1", "h1_fg"):
            continue
        if r["pair"] == "q1_fg":
            pass
    # compact per season-market table built from rows
    cmap = {}
    for r in res["correlation"]["correlation_matrix"]:
        cmap[(r["season"], r["market"], r["pair"])] = r
    keys = sorted(set((r["season"], r["market"]) for r in res["correlation"]["correlation_matrix"]),
                  key=lambda x: ({"2023-24": 0, "2024-25": 1, "2025-26": 2, "F3_2026-27": 3}.get(x[0], 9), x[1]))
    for season, market in keys:
        a = cmap.get((season, market, "q1_fg"), {})
        b = cmap.get((season, market, "q1_h1"), {})
        c = cmap.get((season, market, "h1_fg"), {})
        def f(x, k):
            v = x.get(k)
            return f"{v:.3f}" if isinstance(v, (int, float)) and v is not None else "NA"
        A(f"| {season} | {market} | {f(a,'pearson')} | {f(a,'spearman')} | {f(a,'tail_avg')} | {f(b,'pearson')} | {f(c,'pearson')} | n={a.get('n','NA')} |")
    A("")
    A("Variance decomposition (exact residual identity: FG_res = Q1_res + Q2_res + H2_res):")
    A("")
    A("| season | market | scope | n | Var Q1 | Var Q2 | Var H2/Rest | Var FG | Var inflation FG vs indep | 1H infl vs indep | corr(Q1,Q2) | corr(Q1,H2) |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["correlation"]["variance_decomposition"]:
        def f(x):
            return f"{x:.4f}" if isinstance(x, (int, float)) and x is not None else "NA"
        var_hr = r.get('var_h2') if r.get('var_h2') is not None else r.get('var_rest_fg')
        A(f"| {r['season']} | {r['market']} | {r.get('decomposition_scope','NA')} | {r['n']} | {f(r['var_q1'])} | {f(r.get('var_q2'))} | {f(var_hr)} | {f(r['var_fg'])} | {f(r['variance_inflation_fg_vs_indep'])} | {f(r.get('variance_inflation_h1_vs_indep'))} | {f(r.get('correlation_q1_q2'))} | {f(r.get('correlation_q1_h2'))} |")
    A("")
    A("Correlation-budgeted ERC allocation across 1Q / 1H / FG residual legs (weights sum to 1; independent ERC uses diagonal covariance; dependent ERC uses empirical covariance):")
    A("")
    A("| season | market | legs | corr 1Q-1H | corr 1Q-FG | corr 1H-FG | weights indep | weights corr-budget | weight shift 1H | var reduction vs equal-weight | var reduction vs indep ERC |")
    A("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for r in res["correlation"]["correlation_budget_allocation"]:
        wi = ", ".join(f"{x:.3f}" for x in r["erc_independent_weights"])
        wd = ", ".join(f"{x:.3f}" for x in r["erc_correlation_budgeted_weights"])
        sh = "NA" if r.get("weight_shift_1h") is None else f"{r['weight_shift_1h']:+.3f}"
        A(f"| {r['season']} | {r['market']} | {r.get('leg_set','1Q+1H+FG')} | {rm(r.get('corr_1q_1h'))} | {rm(r.get('corr_1q_fg'))} | {rm(r.get('corr_1h_fg'))} | [{wi}] | [{wd}] | {sh} | {fm(r.get('var_reduction_corr_budget_vs_equal_weight'), pct=True)} | {fm(r.get('var_reduction_corr_budget_vs_indep_erc'), pct=True)} |")
    A("")
    A("## 5) Early-settlement capital velocity into West-Coast waves")
    A("")
    v = res["velocity"]
    A(f"- Dates: {v['n_days']} ET dates ({v['dates'][0]}..{v['dates'][-1]}); waves: W1_EAST tip<=19:30 ET, W2_MID 19:30<tip<=21:30, W3_WEST tip>21:30 ET.")
    A(f"- Period eligible legs (positive model edge after fee): {res['velocity_legs']['period_legs_eligible']:,}/{res['velocity_legs']['period_legs_total']:,}; FG main legs fresh/eligible: {res['velocity_legs']['fg_legs_eligible']}/{res['velocity_legs']['fg_legs_total']} (excluded stale/wide: {res['velocity_legs'].get('fg_legs_excluded_stale_or_wide','NA')}; stale>240m={res['velocity_legs'].get('fg_stale_close_gt240min','NA')}, spread>5c={res['velocity_legs'].get('fg_wide_spread_gt5c','NA')}; eligible FG games={res['velocity_legs'].get('fg_games_eligible','NA')}/{res['velocity_legs'].get('fg_games_total','NA')}).")
    A(f"- Eligible period legs by wave: {res['velocity_legs']['period_eligible_by_wave']}; FG by wave: {res['velocity_legs']['fg_eligible_by_wave']}.")
    sd = res['velocity_legs']['period_settle_duration_min_by_period']
    A(f"- Median settlement duration: 1Q={fm(sd.get('1Q'),1)} min, 1H={fm(sd.get('1H'),1)} min; FG assumed 150 min. Forced-1H diagnostic global median 1H duration={fm(res['velocity_legs']['global_median_1h_duration_min'],1)} min.")
    A("")
    A("Variant mechanics: flat 1-contract discrete cash ledger, settlement-gated release, skip on insufficient cash; period legs chosen by FBQ-494 model positive edge; FG main YES legs traded with no FBQ-494 FG model. SYNTH scenarios are staking stress only.")
    A("")
    A("| scenario | B0 | variant | legs | trades | skipped | turnover | total profit | profit/B0 | ROI on turnover | boot 95% CI (profit/B0) | p(two) | BH q |")
    A("|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    # restructure: print selected compact cells all variants B0 25 and 100 for real, and B0 25 for synth? print all is long. Keep all maybe ~72 rows, acceptable? Use B0 25 & 100 real, B0 25 synth.
    for c in v["cells"]:
        if not ((c["scenario"] == "REAL_ASK_edge0" and c["B0"] in (25.0, 100.0)) or
                (c["scenario"] != "REAL_ASK_edge0" and c["B0"] == 25.0)):
            continue
        # find bh q for this cell? cells don't have q; comparisons do. leave blank
        A(f"| {c['scenario']} | {c['B0']:g} | {c['variant']} | {c['n_legs']} | {c['n_trades']:.1f} | {c['n_skipped']:.1f} | {fm(c['turnover'],2)} | {fm(c['total_profit'],3)} | {fm(c['profit_per_B0'])} | {fm(c['roi_on_turnover'])} | [{fm(c['boot_profit_per_B0_ci'][0])}, {fm(c['boot_profit_per_B0_ci'][1])}] | {fm(c['boot_p_two_zero'])} |  |")
    A("")
    A("Key velocity / decomposition comparisons vs controls (EV = total_profit/B0; positive delta means variant beats control):")
    A("")
    A("| scenario | B0 | comparison | delta EV | 95% CI | p | q_bh | q_holm | 2*Delta_control | passes noise gate |")
    A("|---|---:|---|---:|---|---:|---:|---:|---:|---|")
    for c in v["comparisons"]:
        if c["B0"] not in (25.0, 100.0):
            continue
        if c["scenario"] != "REAL_ASK_edge0" and c["B0"] != 25.0:
            continue
        A(f"| {c['scenario']} | {c['B0']:g} | {c['variant']} vs {c['control']} | {c['delta_EV']:+.4f} | [{c['delta_ci'][0]:+.4f}, {c['delta_ci'][1]:+.4f}] | {fm(c['p_two'])} | {fm(c['q_bh'])} | {fm(c['q_holm'])} | {fm(c['two_x_delta_control'])} | {c['passes_noise_gate']} |")
    A("")
    m5 = v["multiplicity"]
    A(f"- Full comparison grid: comparisons={m5['n_comparisons']}, BH<=0.05={m5['n_bh_0_05']}, Holm<=0.05={m5['n_holm_0_05']}. Delta_control is the adapted XRES-033 start-date noise floor (95th pct of max-min daily EV spread across offsets, windows 3/5/7 on 18 dates); promotion requires `EV_variant - EV_control > 2*Delta_control` AND multiplicity pass.")
    A("- Reading the real-outcome gate passes: the relative-delta gate passes only at B0=100 for V1 vs V0 and V1_FG_FORCED_1H_SETTLE vs V0; both variants still lose money in absolute terms. V1 beats V0 because it excludes Mid FG legs (V1 has 136 legs vs V0 208); forcing East FG settlement to the 1H duration changes nothing (V1_FORCED == V1), so this is subset selection, not an early-settlement velocity lift. V2 rolling into West FG is significantly worse than V2_NO_ROLLOVER at B0=100 (-0.2017 EV), because West FG real-ask legs are negative-EV drags. SYNTH +2pp/+4pp gate passes are geometry-only and not real-edge evidence.")
    A("")
    A("## 6) Multiplicity / power / TOO SHORT flags")
    A("")
    A(f"- F1/F2 grid: n_tests={res['f1f2']['multiplicity']['n_tests']}, BH<=0.05={res['f1f2']['multiplicity']['n_bh_0_05']}, Holm<=0.05={res['f1f2']['multiplicity']['n_holm_0_05']}")
    A(f"- F3 taker arm grid: n_tests={res['f3_arms']['multiplicity']['n_tests']}, BH<=0.05={res['f3_arms']['multiplicity']['n_bh_0_05']}, Holm<=0.05={res['f3_arms']['multiplicity']['n_holm_0_05']}")
    A(f"- Velocity grid: n_comparisons={res['velocity']['multiplicity']['n_comparisons']}, BH<=0.05={res['velocity']['multiplicity']['n_bh_0_05']}, Holm<=0.05={res['velocity']['multiplicity']['n_holm_0_05']}")
    ns = sum(1 for r in res["f3_arms"]["arms"] if r["status"] == "TOO SHORT")
    A(f"- F3 arms flagged TOO SHORT (n_days<14): {ns} / {len(res['f3_arms']['arms'])}. F3 has {res['n_days']} ET dates; overall n_days>=14 meets minimum coverage, but sub-arms with few dates are explicitly flagged.")
    A("")
    A("## 7) Verdict, confidence, and limitations")
    A("")
    A(f"- **Verdict:** `{res['verdict']['label']}`")
    A(f"- **Summary:** {res['verdict']['summary']}")
    A(f"- **Confidence:** {res['verdict']['confidence']}")
    A("")
    A("### Limitations / honest nulls")
    for x in res["limitations"]:
        A(f"- {x}")
    A("")
    A("### Artifacts")
    A(f"- Script: `{STUDY_SCRIPT_NAME}`; JSON: `{OUT_JSON.name}`; MD: `{OUT_MD.name}`; cached panels under `research/freebuff_runs/slq059_work/`.")
    A("")
    return "\n".join(L)


def main():
    # no-overwrite guard
    for path in [Path(__file__), OUT_JSON, OUT_MD]:
        rel = str(path.relative_to(ROOT))
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel],
                           cwd=str(ROOT), capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; refusing to write.")
    fb = load_fbq_module()
    z, fg_close, fg_2h, gm_f3, hist, games2026 = load_panels()

    liq = liquidity_audit(z, fg_close)
    f1f2 = f1f2_alt_gap(fb, hist)
    f3arms = f3_taker_arms(z)
    corr = correlation_analysis(hist, gm_f3)
    maker = maker_audit()
    period_legs, fg_legs, vmeta = build_velocity_legs(z, fg_close)
    variants, all_legs = build_variants(period_legs, fg_legs)
    vel = run_velocity(period_legs, fg_legs, variants, all_legs)

    # core verdict logic
    n_f3_bh = f3arms["multiplicity"]["n_bh_0_05"]
    n_pos_ci = sum(1 for r in f3arms["arms"] if r["n_both_ci_positive"])
    n_pos_bh = f3arms["multiplicity"].get("n_positive_bh_arms", 0)
    n_neg_bh = f3arms["multiplicity"].get("n_negative_bh_arms", 0)
    vel_pass = sum(1 for c in vel["comparisons"] if c["passes_noise_gate"] and c.get("q_bh") is not None
                   and c["q_bh"] <= 0.05 and c["delta_EV"] > 0 and c["scenario"] == "REAL_ASK_edge0")
    real_cells = [c for c in vel["cells"] if c["scenario"] == "REAL_ASK_edge0"]
    real_best_v = max(real_cells, key=lambda c: c["profit_per_B0"]) if real_cells else None
    label = ("ISOLATED BH-PASSING HIGH-PRICE TOTAL ARM; NO DEPLOYABLE EDGE "
             "(FAILS HOLM; DEPTH/MAKER UNTESTABLE; REAL VELOCITY LOSES)")
    det = f3arms.get("isolated_z_minus1_5_model_edge_detail", {})
    n_bh_arms = f3arms["multiplicity"].get("n_arms_bh_0_05", 0)
    summary = (f"F1/F2 confirms the variance-scaling gap is large in model space and BH-significant (Holm fails); "
               f"in F3 real-ask taker arms {n_f3_bh} arm-cluster tests across {n_bh_arms} arms pass BH<=0.05: "
               f"{n_pos_bh} positive-ROI arms are all the same isolated z=-1.5 high-price total cluster "
               f"(n={det.get('n','NA')} trades, ROI={det.get('roi','NA')}, BH q=0.013, Holm q=0.168) and "
               f"{n_neg_bh} arm is negative-ROI; {n_pos_ci} arms have both gid/date 95% CI > 0. "
               f"REAL velocity comparisons passing noise+multiplicity gate = {vel_pass} (relative delta >0 with both variants "
               f"still negative absolute EV; V1/FORCED beat V0 by avoiding Mid FG drag, while V1_FORCED exactly equals V1); "
               f"every REAL velocity cell loses money (best profit/B0={real_best_v['profit_per_B0'] if real_best_v else None}), "
               f"and V2 rolling into West FG is worse than V2_NO_ROLLOVER (-0.2017 EV at B0=100). SYNTH +2pp/+4pp "
               f"promotions are geometry-only. Broad real-ask monetization is not established; the isolated high-price arm is "
               f"short-panel/Holm-fragile, high-price/capital-intensive, and depth/maker-unverified.")
    confidence = ("Model-space variance-scaling recalibration: moderate-high (replicates FBQ-494 F1/F2; F1/F2 gap deterministic/BH-only, Holm fails). "
                  "Broad real-ask taker monetization: NO, moderate-high confidence (most arms negative/fail full grid; 18 dates, low power). "
                  "Isolated z=-1.5 high-price total arm: low-moderate (BH q=0.013 and both cluster CIs >0, but Holm q=0.168, only 83 trades/15 dates, mostly 1H/1Q totals at ask ~0.85, no depth/maker data, one small-ask outlier contributes materially). "
                  "Liquidity/depth: low-moderate (period has no size and one snapshot; 28/236 FG closing legs stale/14 games). "
                  "Correlation/variance decomposition: moderate (F3 n=118 games; hist 1H limited to 2025-26; ERC weights shift only ~1-2pp and do not reduce variance vs equal-weight by much). "
                  "Velocity geometry: moderate for synthetic stress, low for profit claims (short panel, FG settlement assumed, stale/wide FG excluded).")
    limitations = [
        "F3 window has only 18 ET dates (>=14 minimum but short for tail/velocity claims); sub-arms with <14 dates are flagged TOO SHORT.",
        "Period snapshots have no depth/size and one quote per ticker at tip-2h; the liquidity audit measures top-of-book spread only, not executable depth or quote path.",
        "1H historical F1/F2 is not estimable because 2023-24 and 2024-25 1H team scores are absent locally; 1H correlation uses only 2025-26 hist plus F3 games.",
        "FG settlement in velocity simulation is assumed tip+2.5h (documented) because actual FG settlement timestamps are not in the closing panel; period settlement uses actual close_ts.",
        "Maker ROI is not measurable: shadow_sim.parquet has zero overlap with NBA 1Q/1H/FG game markets; no maker claim is made.",
        "Velocity bootstrap resamples daily P&L ledgers on shared date index paths rather than re-solving the cash controller on every resampled path; paired deltas use shared paths but pathwise cash constraints are approximated.",
        "Synthetic +2pp/+4pp scenarios are geometry/EV-conservation stress tests only, averaged over 20 seeded Bernoulli draws; they are NOT realized edge claims.",
        "Full-grid BH/Holm covers all requested grids; p-value resolution is limited by B=2000 and 18 date clusters.",
    ]
    res = dict(
        study=STUDY,
        title="FBQ-494 NBA 1Q/1H Variance-Scaling Alt-Ladder Localization, 1Q/1H-vs-FG Correlation Budgeting, and Early-Settlement Capital Velocity",
        generated_utc=datetime.utcnow().isoformat() + "Z",
        seed=SEED,
        train_seasons=["2023-24", "2024-25"],
        test_seasons=["2024-25", "2025-26", "F3_2026-12"],
        date_min=str(z["et_date"].min()),
        date_max=str(z["et_date"].max()),
        n_days=int(z["et_date"].nunique()),
        n=int(len(z)),
        bootstrap=dict(B=B_BOOT, block_days=BLOCK_DAYS, seed=SEED,
                       type="paired circular date-block bootstrap; shared date-index paths in velocity"),
        hard_limits=dict(research_only=True, no_bets=True, no_api_calls=True, no_db_writes=True,
                         no_git_commit_push=True, no_secrets_printed=True,
                         protected_dbs_untouched=["master.db", "pm.db", "snapshots.db", "shadow_quotes.db", "odds_hist.db"],
                         maker_claim_allowed=False,
                         zero_vig_translated_main_fair_used_for_roi_or_edge=False,
                         et_dates_from_america_new_york=True,
                         excluded_dates=sorted(NOV_EXCL),
                         taker_fee="ceil(0.07*p*(1-p)*100)/100"),
        data=dict(
            f3_panel_legs=int(len(z)), f3_games=int(z["gid"].nunique()),
            f3_n_days=int(z["et_date"].nunique()),
            f3_split_by_period_market={f"{k[0]}|{k[1]}": int(v) for k, v in z.groupby(["period", "market"]).size().items()},
            fg_close_rows=int(len(fg_close)), fg_2h_rows=int(len(fg_2h)),
            gm_f3_games=int(len(gm_f3)), hist_rows=int(len(hist)),
            hist_1h_nonnull_rows=int(hist["y_h1_tot"].notna().sum()),
            quote_time_log_files=int(len(glob.glob(str(QUOTE_LOG / "*.parquet")))),
            period_source="periods/snapshots.json + mk_*.json",
            fg_source="quote_time_log KXNBATOTAL/KXNBASPREAD side=yes",
            note="T=tipsnapshot at tip-2h; S=actual tip; period close_time=actual settlement; ET date derived from S.",
        ),
        liquidity=liq,
        f1f2=f1f2,
        f3_arms=f3arms,
        correlation=corr,
        maker=maker,
        velocity_legs=vmeta,
        velocity=vel,
        verdict=dict(label=label, summary=summary, confidence=confidence,
                     n_f3_bh_pass=n_f3_bh, n_f3_bh_pass_arms=n_bh_arms,
                     n_f3_positive_bh_arms=n_pos_bh,
                     n_f3_negative_bh_arms=n_neg_bh, n_f3_arms_both_ci_positive=n_pos_ci,
                     n_velocity_real_relative_delta_gate_passes=vel_pass,
                     n_velocity_real_absolute_positive_cells=int(sum(1 for c in real_cells if c["total_profit"] > 0)),
                     real_best_variant_by_profit_per_B0=(real_best_v["variant"] if real_best_v else None),
                     real_best_profit_per_B0=(real_best_v["profit_per_B0"] if real_best_v else None)),
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name,
                       cache_dir="research/freebuff_runs/slq059_work"),
        runtime_sec=round(time.time() - T0, 1),
    )
    # markdown helper needs script name
    global STUDY_SCRIPT_NAME
    STUDY_SCRIPT_NAME = Path(__file__).name
    md = build_markdown(res)
    OUT_JSON.write_text(json.dumps(sanitize(res), indent=2, default=str))
    OUT_MD.write_text(md)
    log(f"DONE verdict={label} json={OUT_JSON.stat().st_size}B md={OUT_MD.stat().st_size}B elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
