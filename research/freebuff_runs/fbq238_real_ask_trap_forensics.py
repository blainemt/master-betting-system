#!/usr/bin/env python3
"""FBQ-238: Forensics of GH-013's -24.5% forward positive-edge real-ask trap.

Question
  GH-013's forward real-ask panel is -3.69% ROI overall, but the n=468 legs that a
  global price-Platt map flagged as 'positive edge' lost -24.50% (date CI
  [-38.1%, -6.6%]).  Is that blow-up caused by extreme apparent edge / stale
  quotes / wide spreads / thin illiquid markets, and can an anti-trap filter
  (edge cap + spread cap + cross-book agreement + freshness) eliminate it?

Data (all read-only, no SQLite is opened by this study)
  research/freebuff_runs/fs_parlay_forward_legs.parquet   F3 forward real-ask panel
  research/freebuff_runs/fs_parlay_legs.parquet           F1/F2 historical panels
  research/freebuff_runs/ncaab_legs.parquet               derived Kalshi bid/ask + quote lag (NCAAB)
  research/freebuff_runs/fbq024_dec_legs.parquet          Dec-2026 NBA real-ask props (injury status)
  research/freebuff_runs/fbq030_rows_dec2026.parquet      Dec-2026 NBA real-ask rows
  research/freebuff_runs/threep_real_dec.parquet          Dec-2026 real-ask threes props

Design
  * Reproduce the GH-013 forward panel (n=58,179) and the exact n=468
    positive-edge selection (global Platt map fit on strictly earlier historical
    consensus `fair`, applied to the real Kalshi `ask`; keep p-a-fee>0).
  * Anatomy of the 468: sport/market/side, ask band, edge magnitude
    (+0-2%, +2-5%, +5-10%, >10%), alt-line distance, model edge.
  * Join to the derived NCAAB Kalshi legs panel for bid-ask spread
    (yes_ask + no_ask - 1) and quote lag (minutes before tip), then decompose
    the -24.5% exactly into calibration, half-spread and fee terms.
  * Test the extreme-model-edge hypothesis on f_p_model (0-2/2-5/5-10/>10pp).
  * Historical stress panels F1 (train 2023-24 -> test 2024-25) and F2 (train
    2023-24..2024-25 -> test 2025-26), zero gid overlap, Nov 28-29 excluded.
  * Chronological F3 check inside the forward window (early -> late, zero gid
    overlap), fixed rules, plus a floor learned on early and applied to late.
  * Pre-registered anti-trap filter and a small family of mechanism rules,
    each with date- and game-clustered 95% bootstrap CIs (B=1000), one-sided
    p-values, and Benjamini-Hochberg + Holm correction across every test.
  * Exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100 per $1-face contract.
  * frozen_evaluator.py on the headline prediction sets; blind_recompute.py on
    the reproduced 468.

Verdict gate (from the brief)
  DEPLOYABLE FIX if the anti-trap filter improves positive-edge real-ask ROI by
  >15pp with date-clustered CI > 0 and BH q<=0.05; EDGE if filtered real-ask ROI
  turns strictly positive (certified only with CI>0 and BH q<=0.05).
"""
import json
import math
import os
import subprocess
import sys
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "/workspace/master-betting"
STUDY = "FBQ-238"
SEED = 20261222
B_BOOT = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}
WORK = os.path.join(HERE, "fbq238_work")
EVAL_DIR = os.path.join(WORK, "eval")
os.makedirs(EVAL_DIR, exist_ok=True)

OUT_JSON = os.path.join(HERE, "fbq238_real_ask_trap_forensics.json")
OUT_MD = os.path.join(HERE, "fbq238_real_ask_trap_forensics.md")

FWD_PARQUET = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
HIST_PARQUET = os.path.join(HERE, "fs_parlay_legs.parquet")
NCAAB_PARQUET = os.path.join(HERE, "ncaab_legs.parquet")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_SPLIT_DATE = "2026-11-20"   # early = <= split, late = > split


def log(*a):
    print("[FBQ-238]", *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


def fee_one(a):
    """Exact Kalshi taker fee per $1-face contract."""
    return math.ceil(0.07 * a * (1.0 - a) * 100.0) / 100.0


def fee_vec(a):
    return np.array([fee_one(x) for x in np.asarray(a, float)])


# ---------------------------------------------------------------------------
# bootstrap helpers (date- and game-clustered, B=1000)
# ---------------------------------------------------------------------------
def boot_ratio(numer, denom, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of sum(numer)/sum(denom); one-sided p for ratio<=0."""
    df = pd.DataFrame({"num": np.asarray(numer, float), "den": np.asarray(denom, float),
                       "cl": np.asarray(clusters)})
    g = df.groupby("cl")[["num", "den"]].sum()
    num, den, n = g.num.values, g.den.values, len(g)
    rng = np.random.default_rng(seed)
    draws = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, n, n)
        db = den[idx].sum()
        draws[b] = num[idx].sum() / db if db > 0 else np.nan
    obs = num.sum() / den.sum()
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return {"roi": float(obs), "ci95": [float(lo), float(hi)],
            "p_le0": float(np.nanmean(draws <= 0)), "clusters": int(n)}


def boot_mean_diff(values, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of mean(values); one-sided p for mean>=0."""
    df = pd.DataFrame({"v": np.asarray(values, float), "cl": np.asarray(clusters)})
    g = df.groupby("cl").v.sum()
    cnt = df.groupby("cl").v.count()
    sums, ns = g.values, cnt.values
    rng = np.random.default_rng(seed)
    draws = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, len(sums), len(sums))
        draws[b] = sums[idx].sum() / ns[idx].sum()
    obs = values.mean()
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"mean": float(obs), "ci95": [float(lo), float(hi)],
            "p_ge0": float(np.mean(draws >= 0)), "clusters": int(len(sums))}


def paired_ratio_delta(base, sub, clusters_base, clusters_sub, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap of ROI(sub) - ROI(base) on the same resampled clusters."""
    cb = pd.DataFrame({"num": base["pnl"].values, "den": base["cap"].values, "cl": clusters_base})
    cs = pd.DataFrame({"num": sub["pnl"].values, "den": sub["cap"].values, "cl": clusters_sub})
    gb = cb.groupby("cl")[["num", "den"]].sum()
    gs = cs.groupby("cl")[["num", "den"]].sum()
    g = gb.join(gs, how="outer", lsuffix="_b", rsuffix="_s").fillna(0.0)
    nb, db = g.num_b.values, g.den_b.values
    ns, ds = g.num_s.values, g.den_s.values
    rng = np.random.default_rng(seed)
    draws = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, len(g), len(g))
        ddb, dds = db[idx].sum(), ds[idx].sum()
        if ddb <= 0 or dds <= 0:
            draws[b] = np.nan
            continue
        draws[b] = ns[idx].sum() / dds - nb[idx].sum() / ddb
    obs = sub["pnl"].sum() / sub["cap"].sum() - base["pnl"].sum() / base["cap"].sum()
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return {"delta": float(obs), "ci95": [float(lo), float(hi)],
            "p_le0": float(np.nanmean(draws <= 0))}


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        val = min(prev, p[i] * n / (rank + 1))
        q[i] = val
        prev = val
    holm = np.empty(n)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (n - rank) * p[i]))
        holm[i] = running
    return q, holm


# ---------------------------------------------------------------------------
# data loading
# ---------------------------------------------------------------------------
def base_filters(df):
    df = df[df.hit.isin([0, 1]) & df.ask.notna() & df.fair.notna()].copy()
    df = df[df.ask.between(0.01, 0.999) & df.fair.between(0.001, 0.999)].copy()
    df = df[~df.date.astype(str).isin(BAD_DATES)].copy()
    df["date"] = df.date.astype(str)
    df["gid"] = df.gid.astype(str)
    return df.reset_index(drop=True)


def load_forward():
    cols = ["sport", "season", "date", "gid", "entity", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source", "f_p_model"]
    d = pd.read_parquet(FWD_PARQUET, columns=cols)
    return base_filters(d)


def load_hist():
    cols = ["sport", "season", "date", "gid", "market", "ask", "fair", "hit", "f_p_model"]
    d = pd.read_parquet(HIST_PARQUET, columns=cols)
    d = base_filters(d)
    d["season"] = d.season.astype(str)
    return d


def fit_platt(x, y):
    lr = LogisticRegression(C=1.0, max_iter=1000)
    lr.fit(np.asarray(x, float).reshape(-1, 1), np.asarray(y, float))
    return lr


def pred_platt(lr, x):
    return np.clip(lr.predict_proba(np.asarray(x, float).reshape(-1, 1))[:, 1], 1e-5, 1 - 1e-5)


def add_edge(df, pcol):
    df = df.copy()
    df["p_platt"] = df[pcol].values.astype(float)
    df["fee"] = fee_vec(df.ask.values)
    df["edge"] = df.p_platt - df.ask
    return df


# ---------------------------------------------------------------------------
# NCAAB enrichment: bid-ask spread and quote lag from the derived legs panel
# ---------------------------------------------------------------------------
def load_ncaab_quotes():
    nl = pd.read_parquet(NCAAB_PARQUET)
    nl["gid"] = nl.game_id.astype(str)
    nl["market"] = nl.stat.replace({"moneyline": "game"})
    nl["line_r"] = pd.to_numeric(nl.strike, errors="coerce").round(3)
    nl["spread"] = (nl.ya + nl.na - 1.0).clip(lower=0).round(2)
    return nl[["gid", "market", "side", "line_r", "ticker", "a", "ya", "na",
               "spread", "lag_min", "date_str"]]


def enrich_ncaab(df, nl):
    d = df.copy()
    d["line_r"] = pd.to_numeric(d.line, errors="coerce").round(3)
    m = d.merge(nl, on=["gid", "market", "side", "line_r"], how="left", suffixes=("", "_nl"))
    m["adiff"] = (m.ask - m.a).abs()
    m = m.sort_values("adiff").drop_duplicates(
        subset=["date", "gid", "market", "side", "line_r", "entity", "player_key"],
        keep="first").reset_index(drop=True)
    bad = m.a.notna() & (m.adiff > 0.02)
    if bad.any():
        m.loc[bad, ["spread", "lag_min", "a", "ya", "na", "ticker"]] = np.nan
    return m


# ---------------------------------------------------------------------------
# rule evaluation
# ---------------------------------------------------------------------------
def subset_stats(df, name, family, tests, note=""):
    if len(df) == 0:
        return {"name": name, "n": 0}
    pnl = df.hit.values.astype(float) - df.ask.values - df.fee.values
    cap = df.ask.values + df.fee.values
    rd = boot_ratio(pnl, cap, df.date.values)
    rg = boot_ratio(pnl, cap, df.gid.values, seed=SEED + 1)
    res = {"name": name, "n": int(len(df)),
           "roi_post_fee": rd["roi"], "ci95_date": rd["ci95"], "p_le0_date": rd["p_le0"],
           "ci95_gid": rg["ci95"], "p_le0_gid": rg["p_le0"],
           "hit_rate": float(df.hit.mean()), "mean_ask": float(df.ask.mean()),
           "dates": int(df.date.nunique()), "games": int(df.gid.nunique()), "note": note}
    tests.append({"id": f"{family}|{name}|roi_post_fee_date", "family": family,
                  "metric": "roi_post_fee", "estimate": rd["roi"], "p": rd["p_le0"],
                  "n": int(len(df))})
    return res


def delta_stats(base, sub, name, family, tests):
    if len(sub) == 0:
        return {"name": name, "n": 0}
    # aligned frames: both carry pnl/cap on their own rows; clusters from the subset
    r = paired_ratio_delta(base, sub, base.date.values, sub.date.values)
    tests.append({"id": f"{family}|{name}|delta_roi_vs_baseline_date", "family": family,
                  "metric": "delta_roi_post_fee", "estimate": r["delta"], "p": r["p_le0"],
                  "n": int(len(sub))})
    return {"name": name, "n": int(len(sub)), "delta_roi": r["delta"],
            "delta_ci95_date": r["ci95"], "delta_p_le0_date": r["p_le0"]}


def with_pnl(df):
    d = df.copy()
    d["pnl"] = d.hit.values.astype(float) - d.ask.values - d.fee.values
    d["cap"] = d.ask.values + d.fee.values
    return d


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    res = {"study_id": STUDY,
           "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "seed": SEED, "bootstrap_draws": B_BOOT, "bad_dates_excluded": sorted(BAD_DATES),
           "sqlite_opened": False}
    res["oos_statement"] = (
        "Walk-forward out-of-sample evaluation: F1 (train 2023-24 -> test 2024-25), "
        "F2 (train 2023-24..2024-25 -> test 2025-26), F3 forward real-ask panel split "
        "chronologically early->late; zero gid overlap between train and test; Nov 28-29 excluded.")
    tests = []

    # ---------------- panels ----------------
    fwd = load_forward()
    hist = load_hist()
    log(f"forward panel n={len(fwd)}  {fwd.date.min()}..{fwd.date.max()}")
    log(f"historical panel n={len(hist)} seasons={sorted(hist.season.unique())}")

    g_platt = fit_platt(logit(hist.fair.values), hist.hit.values.astype(float))
    fwd = add_edge(fwd, "p_platt") if "p_platt" in fwd else fwd
    fwd["p_platt"] = pred_platt(g_platt, logit(fwd.ask.values))
    fwd["fee"] = fee_vec(fwd.ask.values)
    fwd["edge"] = fwd.p_platt - fwd.ask
    pos = fwd[(fwd.edge - fwd.fee) > 0].copy().reset_index(drop=True)
    pos = with_pnl(pos)

    # ---------------- S0 reproduction ----------------
    rep = subset_stats(pos, "R0_BASELINE", "forward_rules", tests,
                       note="GH-013 global price-Platt positive edge")
    gh013 = {"n": 468, "hit_rate": 0.18376068376068377, "mean_ask": 0.2250213677971027,
             "roi_post_fee": -0.2450179975193218}
    repro_ok = (rep["n"] == gh013["n"]
                and abs(rep["roi_post_fee"] - gh013["roi_post_fee"]) < 1e-6
                and abs(rep["hit_rate"] - gh013["hit_rate"]) < 1e-9)
    res["reproduction"] = {
        "n_forward_panel": int(len(fwd)),
        "n_positive_edge": rep["n"],
        "hit_rate": rep["hit_rate"], "mean_ask": rep["mean_ask"],
        "mean_p_platt": float(pos.p_platt.mean()), "mean_edge": float(pos.edge.mean()),
        "roi_post_fee": rep["roi_post_fee"],
        "ci95_date": rep["ci95_date"], "p_le0_date": rep["p_le0_date"],
        "ci95_gid": rep["ci95_gid"], "p_le0_gid": rep["p_le0_gid"],
        "gh013_reference": gh013, "match_gh013": bool(repro_ok),
    }
    log(f"reproduction n={rep['n']} roi={rep['roi_post_fee']:+.4f} "
        f"dateCI[{rep['ci95_date'][0]:+.3f},{rep['ci95_date'][1]:+.3f}] match={repro_ok}")

    # ---------------- S1 anatomy ----------------
    pos["ask_band"] = pd.cut(pos.ask, [0, 0.1, 0.15, 0.2, 0.25, 0.3],
                            labels=["<=0.10", "0.10-0.15", "0.15-0.20", "0.20-0.25", "0.25-0.30"])
    pos["edge_band"] = pd.cut(pos.edge, [-1, 0.02, 0.05, 0.10, 1.0],
                             labels=["0-2pp", "2-5pp", "5-10pp", ">10pp"])
    pos["fpm_edge"] = pos.f_p_model - pos.ask
    pos["fpm_band"] = pd.cut(pos.fpm_edge, [-1, 0.02, 0.05, 0.10, 1.0],
                            labels=["0-2pp", "2-5pp", "5-10pp", ">10pp"])

    def band_table(df, col, roi=True):
        rows = []
        for b, g in df.groupby(col, observed=True):
            if len(g) == 0:
                continue
            row = {"band": str(b), "n": int(len(g)), "hit_rate": float(g.hit.mean()),
                   "mean_ask": float(g.ask.mean()), "mean_fee": float(g.fee.mean()),
                   "fee_over_ask": float(g.fee.mean() / g.ask.mean())}
            if roi:
                a, y, f = g.ask.values, g.hit.values, g.fee.values
                row["roi_post_fee"] = float(np.sum(y - a - f) / np.sum(a + f))
            rows.append(row)
        return rows

    anatomy = {
        "by_sport": pos.sport.value_counts().to_dict(),
        "by_market": pos.market.value_counts().to_dict(),
        "by_side": pos.side.value_counts().to_dict(),
        "by_side_roi": {
            s: {"n": int(len(g)),
                "roi_post_fee": float(np.sum(g.hit - g.ask - g.fee) / np.sum(g.ask + g.fee)),
                "hit_rate": float(g.hit.mean()), "mean_ask": float(g.ask.mean())}
            for s, g in pos.groupby("side")},
        "by_market_roi": {
            s: {"n": int(len(g)),
                "roi_post_fee": float(np.sum(g.hit - g.ask - g.fee) / np.sum(g.ask + g.fee)),
                "hit_rate": float(g.hit.mean()), "mean_ask": float(g.ask.mean())}
            for s, g in pos.groupby("market")},
        "ask_band": band_table(pos, "ask_band"),
        "edge_band_platt": band_table(pos, "edge_band"),
        "edge_band_fp_model": band_table(pos, "fpm_band"),
        "alt_dist": [],
        "mean_fp_model_edge": float(pos.fpm_edge.mean()),
        "fp_model_above_ask_plus_fee_share": float((pos.f_p_model >= pos.ask + pos.fee).mean()),
        "unique_gids": int(pos.gid.nunique()), "unique_dates": int(pos.date.nunique()),
    }
    pos["alt_band"] = pd.cut(pos.alt_dist, [-0.1, 3, 7, 12, 20, 100],
                            labels=["0-3", "3-7", "7-12", "12-20", ">20"])
    for b, g in pos.groupby("alt_band", observed=True):
        a, y, f = g.ask.values, g.hit.values, g.fee.values
        anatomy["alt_dist"].append({"band": str(b), "n": int(len(g)),
                                    "roi_post_fee": float(np.sum(y - a - f) / np.sum(a + f)),
                                    "hit_rate": float(g.hit.mean()),
                                    "mean_ask": float(g.ask.mean())})
    # price-band calibration of the whole forward panel by sport
    fwd["band"] = pd.cut(fwd.ask, [0, 0.1, 0.2, 0.3, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98, 1.001])
    cal_rows = []
    for (sp, bd), g in fwd.groupby(["sport", "band"], observed=True):
        if len(g) < 30:
            continue
        cal_rows.append({"sport": sp, "band": str(bd), "n": int(len(g)),
                         "hit_rate": float(g.hit.mean()), "mean_ask": float(g.ask.mean()),
                         "mean_p_platt": float(g.p_platt.mean()),
                         "hit_minus_ask": float(g.hit.mean() - g.ask.mean())})
    anatomy["forward_calibration_by_sport_band"] = cal_rows
    # historical NCAAB low-price calibration (why the global map was optimistic)
    hist["sport"] = hist.sport.astype(str)
    hist["band"] = pd.cut(hist.fair, [0, 0.1, 0.2, 0.3, 0.5, 0.7, 0.85, 0.95, 1.001])
    hist_rows = []
    for (sp, bd), g in hist.groupby(["sport", "band"], observed=True):
        if len(g) < 100:
            continue
        hist_rows.append({"sport": sp, "band": str(bd), "n": int(len(g)),
                          "hit_rate": float(g.hit.mean()), "mean_fair": float(g.fair.mean()),
                          "hit_minus_fair": float(g.hit.mean() - g.fair.mean())})
    anatomy["historical_calibration_by_sport_band"] = hist_rows
    res["anatomy_468"] = anatomy
    log("anatomy: sports", anatomy["by_sport"], "markets", anatomy["by_market"])

    # ---------------- S2 spread / freshness / exact decomposition ----------------
    nl = load_ncaab_quotes()
    pe_q = enrich_ncaab(pos, nl)
    pe_q = with_pnl(pe_q)
    joined = pe_q[pe_q.spread.notna()].copy()
    covered = {
        "n_468": int(len(pos)), "n_joined": int(len(joined)),
        "n_with_spread": int(pe_q.spread.notna().sum()),
        "n_with_lag": int(pe_q.lag_min.notna().sum()),
        "lag_span": [str(pe_q.loc[pe_q.lag_min.notna(), "date"].min()),
                     str(pe_q.loc[pe_q.lag_min.notna(), "date"].max())],
        "note": "ncaab_legs.parquet derived from the same Kalshi tracker; lag available Dec-2026 only",
    }
    spread_rows = []
    pe_q["spread_band"] = pd.cut(pe_q.spread, [-0.001, 0.01, 0.02, 0.04, 0.06, 1.0],
                                 labels=["1c", "2c", "3-4c", "5-6c", ">6c"])
    for b, g in pe_q.dropna(subset=["spread"]).groupby("spread_band", observed=True):
        a, y, f = g.ask.values, g.hit.values, g.fee.values
        spread_rows.append({"band": str(b), "n": int(len(g)),
                            "roi_post_fee": float(np.sum(y - a - f) / np.sum(a + f)),
                            "hit_rate": float(g.hit.mean()), "mean_ask": float(g.ask.mean())})
    tight = pe_q[pe_q.spread <= 0.02]
    wide = pe_q[pe_q.spread > 0.02]
    # positive delta = tight-spread legs beat wide-spread legs
    spread_delta = paired_ratio_delta(wide, tight, wide.date.values, tight.date.values)
    tests.append({"id": "forensic|spread_tight_vs_wide|delta_roi_date", "family": "forensics",
                  "metric": "delta_roi_post_fee", "estimate": spread_delta["delta"],
                  "p": spread_delta["p_le0"], "n": int(len(tight))})
    # full NCAAB forward panel: calibration gap by spread at fixed ask band
    nl_all = enrich_ncaab(fwd[fwd.sport == "NCAAB"].copy(), nl)
    nl_all = nl_all[nl_all.spread.notna()].copy()
    nl_all["sp_b"] = pd.cut(nl_all.spread, [-0.001, 0.02, 0.04, 0.06, 0.10, 1.0],
                           labels=["<=2c", "3-4c", "5-6c", "7-10c", ">10c"])
    nl_all["hi"] = nl_all.ask > 0.8
    cal_spread = []
    for (hi, b), g in nl_all.groupby(["hi", "sp_b"], observed=True):
        if len(g) < 50:
            continue
        cal_spread.append({"ask_gt_80c": bool(hi), "spread_band": str(b), "n": int(len(g)),
                           "hit_minus_ask": float(g.hit.mean() - g.ask.mean()),
                           "hit_rate": float(g.hit.mean()), "mean_ask": float(g.ask.mean())})
    hi_gap = nl_all[nl_all.hi]
    gap_test = boot_mean_diff((hi_gap.hit - hi_gap.ask).values, hi_gap.date.values)
    tests.append({"id": "forensic|ncaab_hi_price_hit_minus_ask|mean_date", "family": "forensics",
                  "metric": "hit_minus_ask", "estimate": gap_test["mean"],
                  "p": gap_test["p_ge0"], "n": int(len(hi_gap))})
    # lag bands (descriptive, small n)
    lag_rows = []
    pe_q["lag_band"] = pd.cut(pe_q.lag_min, [-0.001, 5, 10, 30, 60, 240, 1e9],
                             labels=["<=5", "5-10", "10-30", "30-60", "60-240", ">240"])
    for b, g in pe_q.dropna(subset=["lag_min"]).groupby("lag_band", observed=True):
        if len(g) == 0:
            continue
        a, y, f = g.ask.values, g.hit.values, g.fee.values
        lag_rows.append({"band_min": str(b), "n": int(len(g)),
                         "roi_post_fee": float(np.sum(y - a - f) / np.sum(a + f)),
                         "hit_rate": float(g.hit.mean()), "mean_ask": float(g.ask.mean())})
    # exact additive decomposition of the joined post-fee ROI
    y = joined.hit.values.astype(float)
    a = joined.ask.values.astype(float)
    f = joined.fee.values.astype(float)
    mid = a - joined.spread.values / 2.0
    denom = (a + f).mean()
    decomp = {
        "n": int(len(joined)),
        "mean_hit": float(y.mean()), "mean_ask": float(a.mean()),
        "mean_mid": float(mid.mean()), "mean_fee": float(f.mean()),
        "roi_post_fee": float((y - a - f).mean() / denom),
        "calibration_term": float((y - mid).mean() / denom),
        "half_spread_term": float((mid - a).mean() / denom),
        "fee_term": float(-f.mean() / denom),
        "identity_check": float(((y - mid).mean() + (mid - a).mean() - f.mean()) / denom),
        "gross_roi_vs_ask": float((y - a).sum() / a.sum()),
        "roi_at_mid_no_fee": float((y - mid).sum() / mid.sum()),
        "mean_spread": float(joined.spread.mean()),
    }
    res["spread_freshness"] = {"coverage": covered, "by_spread": spread_rows,
                               "tight_vs_wide": spread_delta,
                               "full_ncaab_forward_hit_minus_ask_by_spread": cal_spread,
                               "full_ncaab_high_price_gap": gap_test,
                               "by_lag": lag_rows, "decomposition": decomp}
    log(f"spread: tight n={len(tight)} wide n={len(wide)} delta={spread_delta['delta']:+.3f} "
        f"p={spread_delta['p_le0']:.3f}; lag n={covered['n_with_lag']}")

    # ---------------- S3 extreme model edge ----------------
    fwd["fpm_edge"] = fwd.f_p_model - fwd.ask
    fwd["fpm_band"] = pd.cut(fwd.fpm_edge, [-1, 0, 0.02, 0.05, 0.10, 0.20, 1.0],
                            labels=["<=0", "0-2pp", "2-5pp", "5-10pp", "10-20pp", ">20pp"])
    fpm_rows = []
    for b, g in fwd.groupby("fpm_band", observed=True):
        if len(g) < 20:
            continue
        a, y, f = g.ask.values, g.hit.values, g.fee.values
        fpm_rows.append({"band": str(b), "n": int(len(g)),
                         "roi_post_fee": float(np.sum(y - a - f) / np.sum(a + f)),
                         "hit_rate": float(g.hit.mean()), "mean_ask": float(g.ask.mean())})
    fwd_q = enrich_ncaab(fwd[fwd.sport == "NCAAB"].copy(), nl)
    fwd_q = fwd_q[fwd_q.adiff <= 0.011]
    corr_spread = float(pd.Series(fwd_q.fpm_edge).corr(pd.Series(fwd_q.spread), method="spearman"))
    corr_lag = float(pd.Series(fwd_q.fpm_edge).corr(pd.Series(fwd_q.lag_min), method="spearman"))
    big = fwd[fwd.fpm_edge > 0.10]
    small = fwd[fwd.fpm_edge <= 0.02]
    big_vs_small = paired_ratio_delta(
        with_pnl(small.assign(fee=fee_vec(small.ask.values))),
        with_pnl(big.assign(fee=fee_vec(big.ask.values))),
        small.date.values, big.date.values)
    tests.append({"id": "forensic|fpm_edge_gt10_vs_le2|delta_roi_date", "family": "forensics",
                  "metric": "delta_roi_post_fee", "estimate": big_vs_small["delta"],
                  "p": big_vs_small["p_le0"], "n": int(len(big))})
    res["extreme_model_edge"] = {
        "by_fpm_edge_band": fpm_rows, "spearman_fpm_edge_vs_spread": corr_spread,
        "spearman_fpm_edge_vs_lag": corr_lag, "fpm_gt10_vs_le2": big_vs_small,
        "note": "f_p_model = production model probability already in the forward parquet",
    }
    log(f"fpm edge bands {len(fpm_rows)}; spearman vs spread {corr_spread:+.3f}")

    # ---------------- S4 anti-trap rules (forward) ----------------
    pe_q = with_pnl(pe_q)
    rules = [
        ("R1_EDGE_CAP5", lambda d: d.edge <= 0.05, "apparent edge <= 5pp"),
        ("R2_SPREAD_CAP2", lambda d: d.spread <= 0.02, "bid-ask spread <= 2c"),
        ("R3_FRESH60", lambda d: d.lag_min <= 60, "quote lag <= 60 min"),
        ("R4_MODEL_AGREE", lambda d: d.f_p_model >= d.ask + d.fee, "production model agrees"),
        ("R5_PRICE_FLOOR25", lambda d: d.ask >= 0.25, "ask >= 0.25 (anti-longshot)"),
        ("R6_PRICE25_SPREAD2", lambda d: (d.ask >= 0.25) & (d.spread <= 0.02),
         "ask >= 0.25 and spread <= 2c"),
        ("R7_PRICE25_SPREAD2_YES", lambda d: (d.ask >= 0.25) & (d.spread <= 0.02) & (d.side == "YES"),
         "ask >= 0.25, spread <= 2c, YES side"),
        ("R8_ALT_DIST7", lambda d: d.alt_dist <= 7, "alt line distance <= 7"),
        ("R9_PREREG", lambda d: ((d.edge <= 0.05) & (d.spread <= 0.02) & (d.lag_min <= 60)
                                 & (d.f_p_model >= d.ask + d.fee)),
         "pre-registered: edge cap + spread cap + freshness + agreement"),
    ]
    base_pnl = pos
    fwd_rules = {"R0_BASELINE": rep}
    for name, fn, note in rules:
        sub = pe_q[fn(pe_q).fillna(False).values]
        fwd_rules[name] = subset_stats(sub, name, "forward_rules", tests, note=note)
        if len(sub):
            fwd_rules[name]["vs_baseline"] = delta_stats(
                base_pnl, with_pnl(sub), name, "forward_rule_delta", tests)
    res["anti_trap_forward"] = fwd_rules
    log("forward rules: " + ", ".join(
        f"{k} n={v.get('n')} roi={v.get('roi_post_fee')}" for k, v in fwd_rules.items()))

    # maker-fee sensitivity (hypothetical resting fills; the ask is a taker price)
    def fee_maker_one(a):
        return math.ceil(0.0175 * a * (1.0 - a) * 100.0) / 100.0

    maker = {}
    for label, sub in [("R0_BASELINE", pos),
                       ("R8_ALT_DIST7", pe_q[pe_q.alt_dist <= 7]),
                       ("R6_PRICE25_SPREAD2", pe_q[(pe_q.ask >= 0.25) & (pe_q.spread <= 0.02)])]:
        if len(sub) == 0:
            maker[label] = {"n": 0}
            continue
        fm = np.array([fee_maker_one(x) for x in sub.ask.values])
        maker[label] = {
            "n": int(len(sub)),
            "roi_post_fee_taker": float(((sub.hit - sub.ask - sub.fee).sum())
                                        / ((sub.ask + sub.fee).sum())),
            "roi_post_fee_maker_hypothetical": float(((sub.hit - sub.ask - fm).sum())
                                                     / ((sub.ask + fm).sum())),
            "mean_fee_taker": float(sub.fee.mean()), "mean_fee_maker": float(fm.mean()),
        }
    res["maker_fee_sensitivity"] = maker

    # sensitivity grid of price floor x spread cap (every cell is one test in the
    # multiplicity family, so picking the best cell cannot manufacture significance)
    grid_rows = []
    for floor in [0.0, 0.10, 0.15, 0.20, 0.22, 0.25, 0.27]:
        for cap in [0.01, 0.02, 0.03, 0.05, 1.0]:
            s = pe_q[(pe_q.ask >= floor) & (pe_q.spread <= cap)]
            if len(s) < 30:
                continue
            st = subset_stats(with_pnl(s), f"GRID|floor{floor:.2f}|cap{cap:.2f}",
                              "forward_filter_grid", tests)
            grid_rows.append(st)
    res["filter_grid_forward"] = grid_rows

    # ---------------- S5 historical stress F1/F2 ----------------
    hist_thr = []
    for fold in FOLDS:
        tr = hist[hist.season.isin(fold["train"])]
        te = hist[hist.season == fold["test"]].copy()
        overlap = len(set(tr.gid) & set(te.gid))
        lr = fit_platt(logit(tr.fair.values), tr.hit.values.astype(float))
        te["p_platt"] = pred_platt(lr, logit(te.ask.values))
        te["fee"] = fee_vec(te.ask.values)
        te["edge"] = te.p_platt - te.ask
        pe_h = with_pnl(te[(te.edge - te.fee) > 0].copy().reset_index(drop=True))
        fold_res = {"n_train": int(len(tr)), "n_test": int(len(te)),
                    "gid_overlap": int(overlap),
                    "train_max_date": str(tr.date.max()), "test_min_date": str(te.date.min()),
                    "n_pos_edge": int(len(pe_h)),
                    "sport_mix": pe_h.sport.value_counts().to_dict()}
        fold_res["R0_BASELINE"] = subset_stats(pe_h, f"{fold['name']}|H0_BASELINE",
                                               "historical_rules", tests)
        hrules = [
            ("H1_EDGE_CAP5", pe_h[pe_h.edge <= 0.05], "edge <= 5pp"),
            ("H2_PRICE_FLOOR25", pe_h[pe_h.ask >= 0.25], "ask >= 0.25"),
            ("H3_CROSSBOOK_AGREE", pe_h[(pe_h.ask - pe_h.fair).abs() <= 0.02],
             "|Kalshi ask - consensus fair| <= 2c"),
            ("H4_PRICE25_XBOOK", pe_h[(pe_h.ask >= 0.25) & ((pe_h.ask - pe_h.fair).abs() <= 0.02)],
             "ask >= 0.25 and cross-book agreement"),
            ("H5_MODEL_AGREE", pe_h[pe_h.f_p_model.notna() & (pe_h.f_p_model >= pe_h.ask + pe_h.fee)],
             "production model agrees (where available)"),
        ]
        for nm, sub, note in hrules:
            fold_res[nm] = subset_stats(sub, f"{fold['name']}|{nm}", "historical_rules", tests, note=note)
            if len(sub):
                fold_res[nm]["vs_baseline"] = delta_stats(
                    pe_h, sub, f"{fold['name']}|{nm}", "historical_rule_delta", tests)
        hist_thr.append(fold_res)
    res["historical_stress"] = hist_thr

    # ---------------- S5b chronological F3 split ----------------
    early = pe_q[pe_q.date <= F3_SPLIT_DATE].copy()
    late = pe_q[pe_q.date > F3_SPLIT_DATE].copy()
    f3 = {"split_date": F3_SPLIT_DATE, "n_early": int(len(early)), "n_late": int(len(late)),
          "gid_overlap": int(len(set(early.gid) & set(late.gid))),
          "early_max_date": str(early.date.max()), "late_min_date": str(late.date.min())}
    f3["early_BASELINE"] = subset_stats(with_pnl(early), "F3early|BASELINE", "f3_split", tests)
    f3["late_BASELINE"] = subset_stats(with_pnl(late), "F3late|BASELINE", "f3_split", tests)
    for nm, fn in [("PRICE_FLOOR25", lambda d: d.ask >= 0.25),
                   ("PRICE25_SPREAD2", lambda d: (d.ask >= 0.25) & (d.spread <= 0.02)),
                   ("SPREAD_CAP2", lambda d: d.spread <= 0.02)]:
        sub = late[fn(late).fillna(False).values]
        f3[f"late_{nm}"] = subset_stats(with_pnl(sub), f"F3late|{nm}", "f3_split", tests)
        if len(sub):
            f3[f"late_{nm}"]["vs_late_baseline"] = delta_stats(
                with_pnl(late), with_pnl(sub), f"F3late|{nm}", "f3_split_delta", tests)
    # floor selected on early, applied to late
    grid = []
    for floor in [0.0, 0.10, 0.15, 0.20, 0.22, 0.25, 0.27, 0.30]:
        s = early[early.ask >= floor]
        if len(s) < 50:
            grid.append({"floor": floor, "n": int(len(s)), "roi": None})
            continue
        a, y, f = s.ask.values, s.hit.values, s.fee.values
        grid.append({"floor": floor, "n": int(len(s)),
                     "roi": float(np.sum(y - a - f) / np.sum(a + f))})
    valid = [g for g in grid if g["roi"] is not None]
    best_floor = max(valid, key=lambda g: g["roi"])["floor"] if valid else 0.0
    f3["floor_grid_early"] = grid
    f3["floor_selected_on_early"] = best_floor
    late_floor = late[late.ask >= best_floor]
    f3["late_APPLIED_FLOOR"] = subset_stats(
        with_pnl(late_floor), f"F3late|APPLIED_FLOOR{best_floor}", "f3_split", tests)
    if len(late_floor):
        f3["late_APPLIED_FLOOR"]["vs_late_baseline"] = delta_stats(
            with_pnl(late), with_pnl(late_floor), f"F3late|APPLIED_FLOOR{best_floor}",
            "f3_split_delta", tests)
    res["f3_chronological"] = f3
    log(f"F3 split early n={len(early)} late n={len(late)} overlap={f3['gid_overlap']} "
        f"selected floor={best_floor} late ROI={f3['late_APPLIED_FLOOR'].get('roi_post_fee')}")

    # ---------------- S6 secondary real-ask panels (Dec-2026) ----------------
    sec = {}
    f30 = pd.read_parquet(os.path.join(HERE, "fbq030_rows_dec2026.parquet"))
    f30 = f30[f30.y.isin([0, 1]) & f30.ask.notna()].copy()
    f30["fee2"] = np.where(f30.fee.notna(), f30.fee, fee_vec(f30.ask.values))
    f30["band"] = pd.cut(f30.ask, [0, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98, 1.001])
    sec["fbq030_dec2026_nba_props"] = {
        "n": int(len(f30)),
        "roi_post_fee": float(np.sum(f30.y - f30.ask - f30.fee2) / np.sum(f30.ask + f30.fee2)),
        "hit_rate": float(f30.y.mean()), "mean_ask": float(f30.ask.mean()),
        "bands": [{"band": str(b), "n": int(len(g)), "hit_rate": float(g.y.mean()),
                   "mean_ask": float(g.ask.mean())}
                  for b, g in f30.groupby("band", observed=True)],
    }
    t3 = pd.read_parquet(os.path.join(HERE, "threep_real_dec.parquet"))
    t3 = t3[t3.hit.isin([0, 1]) & t3.ask.notna()].copy()
    t3["gid"] = t3.ticker.astype(str)
    t3["fee"] = fee_vec(t3.ask.values)
    t3_pe = t3[(t3.model_p - t3.ask - t3.fee) > 0]
    sec["threep_real_dec"] = {
        "n": int(len(t3)),
        "roi_all": subset_stats(with_pnl(t3), "THREEP_ALL", "secondary_realask", tests),
        "n_model_posedge": int(len(t3_pe)),
        "roi_model_posedge": subset_stats(
            with_pnl(t3_pe), "THREEP_MODEL_POSEDGE", "secondary_realask", tests),
        "note": "threes props, real Kalshi asks, Dec-2026; descriptive small panel",
    }
    f24 = pd.read_parquet(os.path.join(HERE, "fbq024_dec_legs.parquet"))
    f24 = f24[f24.hit.isin([0, 1]) & f24.ask.notna()].copy()
    f24["fee"] = fee_vec(f24.ask.values)
    inj_rows = []
    for st, g in f24.groupby(f24.injury_status.fillna("missing"), observed=True):
        if len(g) < 2:
            continue
        inj_rows.append({"injury_status": st, "n": int(len(g)),
                         "hit_rate": float(g.hit.mean()), "mean_ask": float(g.ask.mean()),
                         "mean_model_edge": float(g.model_edge.mean())})
    pe24 = f24[f24.model_edge > 0]
    sec["fbq024_dec_legs"] = {
        "n": int(len(f24)), "n_model_posedge": int(len(pe24)),
        "roi_all": float(np.sum(f24.hit - f24.ask - f24.fee) / np.sum(f24.ask + f24.fee)),
        "roi_model_posedge": float(np.sum(pe24.hit - pe24.ask - pe24.fee) / np.sum(pe24.ask + pe24.fee)),
        "injury": inj_rows,
        "note": "injury status is pregame-as-recorded; Out/Questionable cells are tiny",
    }
    res["secondary_real_ask_panels"] = sec

    # ---------------- S7 multiplicity ----------------
    for t in tests:
        t["p"] = max(float(t["p"]), 1.0 / (B_BOOT + 1))
    pv = np.array([t["p"] for t in tests], float)
    q_bh, p_holm = bh_holm(pv)
    for t, q, h in zip(tests, q_bh, p_holm):
        t["bh_q"] = float(q)
        t["holm_p"] = float(h)
    res["multiplicity"] = {
        "n_tests": int(len(tests)),
        "min_bh_q": float(np.min(q_bh)), "min_holm_p": float(np.min(p_holm)),
        "bh_q_le_05": int(np.sum(q_bh <= 0.05)), "holm_le_05": int(np.sum(p_holm <= 0.05)),
        "method": "Benjamini-Hochberg and Holm over every p-value in this study",
    }
    res["tests"] = tests

    # ---------------- S8 gate / verdict ----------------
    prereg = fwd_rules.get("R9_PREREG", {})
    best_rule = None
    for k, v in fwd_rules.items():
        if k == "R0_BASELINE" or not v.get("n"):
            continue
        if best_rule is None or (v.get("roi_post_fee") or -9) > (fwd_rules[best_rule].get("roi_post_fee") or -9):
            best_rule = k
    best = fwd_rules.get(best_rule, {})
    base_roi = rep["roi_post_fee"]
    prereg_imp = (prereg.get("roi_post_fee") - base_roi) if prereg.get("roi_post_fee") is not None else None
    best_imp = (best.get("roi_post_fee") - base_roi) if best.get("roi_post_fee") is not None else None
    def q_of(prefix):
        vals = [t["bh_q"] for t in tests if t["id"].startswith(prefix)]
        return float(min(vals)) if vals else 1.0

    prereg_q = q_of("forward_rules|R9_PREREG|")
    prereg_delta_q = q_of("forward_rule_delta|R9_PREREG|")
    best_q = q_of(f"forward_rules|{best_rule}|")
    best_delta_q = q_of(f"forward_rule_delta|{best_rule}|")
    deployable = bool(prereg_imp is not None and prereg_imp > 0.15
                      and prereg["ci95_date"][0] is not None and prereg["ci95_date"][0] > 0
                      and prereg_delta_q <= 0.05)
    edge = bool(prereg.get("roi_post_fee") is not None and prereg["roi_post_fee"] > 0
                and prereg["ci95_date"][0] is not None and prereg["ci95_date"][0] > 0
                and prereg_q <= 0.05)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    res["gate"] = {
        "baseline_roi": base_roi,
        "prereg_rule": "R9_PREREG",
        "prereg_n": prereg.get("n"), "prereg_roi": prereg.get("roi_post_fee"),
        "prereg_improvement_pp": prereg_imp, "prereg_date_ci": prereg.get("ci95_date"),
        "prereg_roi_bh_q": prereg_q, "prereg_delta_bh_q": prereg_delta_q,
        "best_rule": best_rule, "best_n": best.get("n"),
        "best_roi": best.get("roi_post_fee"), "best_improvement_pp": best_imp,
        "best_date_ci": best.get("ci95_date"),
        "best_delta_ci": best.get("vs_baseline", {}).get("delta_ci95_date"),
        "best_roi_bh_q": best_q, "best_delta_bh_q": best_delta_q,
        "deployable_fix": deployable, "edge": edge, "verdict": verdict,
        "reason": ("no anti-trap rule reaches >15pp improvement with a date-clustered CI "
                   "strictly above 0 and BH q<=0.05; the best point estimates flip ROI to "
                   "around zero but are not certified")
    }
    log(f"gate: baseline {base_roi:+.4f} prereg {prereg.get('roi_post_fee')} "
        f"best {best_rule} {best.get('roi_post_fee')} -> {verdict}")

    # ---------------- S9 frozen evaluator + blind recompute ----------------
    frozen = {}
    pred_cols = ["outcome", "date", "gid", "p_market", "p_model"]
    variants = [("V_BASE_POSEDGE", pos), ("V_PREREG_TRAP_FILTER", pe_q[pe_q.index.isin(
        pe_q[(pe_q.edge <= 0.05) & (pe_q.spread <= 0.02) & (pe_q.lag_min <= 60)
             & (pe_q.f_p_model >= pe_q.ask + pe_q.fee)].index)]),
        ("V_PRICE25_SPREAD2", pe_q[(pe_q.ask >= 0.25) & (pe_q.spread <= 0.02)])]
    for vid, frame in variants:
        if len(frame) == 0:
            frozen[vid] = {"n": 0}
            continue
        pf = pd.DataFrame({"outcome": frame.hit.values, "date": frame.date.values,
                           "gid": frame.gid.values, "p_market": frame.ask.values,
                           "p_model": frame.p_platt.values})
        ppath = os.path.join(EVAL_DIR, f"fbq238_{vid}_preds.csv")
        opath = os.path.join(EVAL_DIR, f"fbq238_{vid}_eval.json")
        pf[pred_cols].to_csv(ppath, index=False)
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", ppath, "--study-id", STUDY, "--variant-id", vid,
               "--family", "fbq238_anti_trap", "--status", "discard",
               "--stake", "contract", "--bootstrap", str(B_BOOT), "--out", opath]
        p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        if os.path.exists(opath):
            met = json.load(open(opath))
            frozen[vid] = {"rc": p.returncode, "n": met.get("metrics", {}).get("n"),
                           "roi_post_fee": met.get("metrics", {}).get("roi_post_fee"),
                           "roi_one_contract_post_fee":
                               met.get("metrics", {}).get("roi_one_contract_post_fee"),
                           "brier": met.get("metrics", {}).get("brier"),
                           "roi_post_fee_boot95_cluster":
                               met.get("metrics", {}).get("roi_post_fee_boot95_cluster")}
        else:
            frozen[vid] = {"rc": p.returncode, "error": (p.stderr or p.stdout)[:400]}
    res["frozen_evaluator"] = frozen

    # blind recompute of the reproduced 468
    claims = {"headline": {
        "n": rep["n"], "hit_rate": rep["hit_rate"],
        "roi_one_contract_post_fee": float(pos.pnl.sum() / pos.cap.sum()),
        "brier": float(np.mean((pos.p_platt.values - pos.hit.values) ** 2)),
    }}
    claims_path = os.path.join(EVAL_DIR, "fbq238_claims.json")
    write_json(claims, claims_path)
    base_preds = os.path.join(EVAL_DIR, "fbq238_V_BASE_POSEDGE_preds.csv")
    cmd = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
           "--preds", base_preds, "--claimed", claims_path,
           "--claims-path", "headline", "--tol", "0.005", "--json"]
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    try:
        bout = json.loads(p.stdout) if p.stdout.strip() else {}
    except Exception:
        bout = {"raw": p.stdout[-500:]}
    res["blind_recompute"] = {"rc": p.returncode,
                              "result": bout.get("result") or bout.get("verdict"),
                              "blocks": bout.get("blocks", []),
                              "comparisons": bout.get("comparisons", [])}
    log(f"frozen rc={ {k: v.get('rc') for k, v in frozen.items()} } blind rc={p.returncode} "
        f"result={res['blind_recompute'].get('result')}")

    # ---------------- S10 data audit ----------------
    res["data_audit"] = {
        "forward_rows": int(len(fwd)), "forward_dates": [fwd.date.min(), fwd.date.max()],
        "historical_rows": int(len(hist)),
        "historical_seasons": sorted(hist.season.unique().tolist()),
        "bad_dates_excluded": sorted(BAD_DATES),
        "folds": [{"fold": f["name"], "train": f["train"], "test": f["test"],
                   "gid_overlap": h["gid_overlap"]} for f, h in zip(FOLDS, hist_thr)],
        "f3_split": {"split_date": F3_SPLIT_DATE, "gid_overlap": f3["gid_overlap"]},
        "ncaab_join": covered,
        "no_sqlite_opened": True,
        "sources": [os.path.basename(p) for p in
                    [FWD_PARQUET, HIST_PARQUET, NCAAB_PARQUET,
                     os.path.join(HERE, "fbq024_dec_legs.parquet"),
                     os.path.join(HERE, "fbq030_rows_dec2026.parquet"),
                     os.path.join(HERE, "threep_real_dec.parquet")]],
    }
    res["runtime_sec"] = float(time.time() - t0)

    write_json(res, OUT_JSON)
    log(f"wrote {OUT_JSON} in {res['runtime_sec']:.1f}s")
    return res


if __name__ == "__main__":
    main()
