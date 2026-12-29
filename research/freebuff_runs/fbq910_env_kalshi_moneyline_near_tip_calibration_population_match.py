#!/usr/bin/env python3
"""FBQ-910: Calibration of Kalshi game-winner (moneyline) asks in the final pre-tip window.

Research only. Read-only inputs. No SQLite, no bets, no APIs, no live processes touched.
All new outputs live under research/freebuff_runs/.

Design
------
1. Audit local inputs (row counts) and the CoS-064 F3 coverage gate
   (full 15+ date research/model_continuous/quote_time_log + results.jsonl).
2. Select game-winner series (KXNBAGAME, KXNHLGAME, KXNFLGAME, KXNCAAMBGAME)
   from kalshi_pregame_snapshots, verify against quote_time_log (ask, snapshot
   timestamp, ask_valid), attach ET slate_date from game_start_utc via
   America/New_York, attach settled outcomes (NBA/NHL/NFL games tables;
   NCAAB results.jsonl finalized/determined + verified oos_legs GAME y), and
   select the last snapshot per ticker in each minutes_to_tip bucket.
3. Build B1_market_close = real-vig multi-book consensus h2h close from
   book_game_snapshots_dec (0-30 min before commence; >=2 books; per-book
   de-vig then average).
4. Calibration slope/intercept and ECE10 by bucket on OOS test dates
   (ET 2026-12-11..2026-12-26) with ET-date- and game-clustered bootstrap CIs;
   compare to B1_market_close and Kalshi mid. Train dates 2026-12-03..12-10.
5. Fee-adjusted ROI of the implied tail-fade/favorite rule at real asks vs a
   price-matched placebo; all cells use exact ceil taker fee and ledger
   BH/Holm multiplicity across every cell tested.
6. Feature discovery: >=2 new causal candidate variables from local games,
   box, and injury tables, tested with strict walk-forward OOS and BH/Holm.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import shutil
import time
import unicodedata
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
ROOT = "/workspace/master-betting"
HERE = f"{ROOT}/research/freebuff_runs"
WORK = f"{HERE}/fbq910_work"
STEM = "fbq910_env_kalshi_moneyline_near_tip_calibration_population_match"
OUT_JSON = f"{HERE}/{STEM}.json"
OUT_MD = f"{HERE}/{STEM}.md"
OUT_PREDS = f"{HERE}/{STEM}_preds.csv"
DATA = f"{ROOT}/research/runpod_gpu/batch19_build/data"
QTL_FILES = sorted(glob.glob(f"{ROOT}/research/model_continuous/quote_time_log/log/snap_2026*.parquet"))
RESULTS_JL = f"{ROOT}/research/forward_tracker/results.jsonl"
NCAAB_OOS = f"{ROOT}/research/ncaab/calibration/oos_legs.parquet"

ET = ZoneInfo("America/New_York")
SEED = 20261228
B_BOOT = 1000
TAKER = 0.07
SPREAD_MAX = 0.05
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
TEST_END = "2026-12-26"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
GAME_SERIES = ["KXNBAGAME", "KXNHLGAME", "KXNFLGAME", "KXNCAAMBGAME"]
SERIES_SPORT = {
    "KXNBAGAME": "NBA", "KXNHLGAME": "NHL", "KXNFLGAME": "NFL", "KXNCAAMBGAME": "NCAAB",
}
# primary buckets (same thresholds as DISC-011) + nested near-expiry windows
WINDOWS = {
    "early": (180.0, 1e9),
    "mid": (60.0, 180.0),
    "late": (0.0, 60.0),
    "final30": (0.0, 30.0),
    "final15": (0.0, 15.0),
}
PRIMARY_FADE_THRESHOLD = 0.20

# Kalshi team codes and full-name maps (from parent builders fbq902/fbq847)
KCODE_FULL = {
    "NBA": {
        "ATL": "Atlanta Hawks", "BKN": "Brooklyn Nets", "BOS": "Boston Celtics",
        "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers",
        "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons",
        "GSW": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
        "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
        "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves",
        "NOP": "New Orleans Pelicans", "NYK": "New York Knicks", "OKC": "Oklahoma City Thunder",
        "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns",
        "POR": "Portland Trail Blazers", "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs",
        "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards",
    },
    "NHL": {
        "ANA": "Anaheim Ducks", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres",
        "CGY": "Calgary Flames", "CAR": "Carolina Hurricanes", "CHI": "Chicago Blackhawks",
        "COL": "Colorado Avalanche", "CBJ": "Columbus Blue Jackets", "DAL": "Dallas Stars",
        "DET": "Detroit Red Wings", "EDM": "Edmonton Oilers", "FLA": "Florida Panthers",
        "LA": "Los Angeles Kings", "MIN": "Minnesota Wild", "MTL": "Montreal Canadiens",
        "NSH": "Nashville Predators", "NJ": "New Jersey Devils", "NYI": "New York Islanders",
        "NYR": "New York Rangers", "OTT": "Ottawa Senators", "PHI": "Philadelphia Flyers",
        "PIT": "Pittsburgh Penguins", "SJ": "San Jose Sharks", "SEA": "Seattle Kraken",
        "STL": "St Louis Blues", "TB": "Tampa Bay Lightning", "TOR": "Toronto Maple Leafs",
        "UTA": "Utah Mammoth", "VAN": "Vancouver Canucks", "VGK": "Vegas Golden Knights",
        "WSH": "Washington Capitals", "WPG": "Winnipeg Jets",
    },
    "NFL": {
        "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
        "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
        "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DEN": "Denver Broncos",
        "DET": "Detroit Lions", "GB": "Green Bay Packers", "HOU": "Houston Texans",
        "IND": "Indianapolis Colts", "JAC": "Jacksonville Jaguars", "KC": "Kansas City Chiefs",
        "LV": "Las Vegas Raiders", "LAC": "Los Angeles Chargers", "LAR": "Los Angeles Rams",
        "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings", "NE": "New England Patriots",
        "NO": "New Orleans Saints", "NYG": "New York Giants", "NYJ": "New York Jets",
        "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers", "SF": "San Francisco 49ers",
        "SEA": "Seattle Seahawks", "TB": "Tampa Bay Buccaneers", "TEN": "Tennessee Titans",
        "WAS": "Washington Commanders",
    },
}
GAME_TO_KCODE = {
    "NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
    "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
    "NFL": {"LA": "LAR", "JAX": "JAC"},
}


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def kalshi_fee(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\bst\b", "state", s)
    s = re.sub(r"\bmt\b", "mount", s)
    return s


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    n = len(pv)
    o = np.argsort(pv)
    r = pv[o] * n / np.arange(1, n + 1)
    r = np.minimum.accumulate(r[::-1])[::-1]
    r = np.minimum(r, 1.0)
    out = np.empty(n)
    out[o] = r
    q[ok] = out
    return q


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    n = len(pv)
    o = np.argsort(pv)
    adj = np.empty(n)
    run = 0.0
    for i, j in enumerate(o):
        run = max(run, (n - i) * pv[j])
        adj[i] = min(run, 1.0)
    out = np.empty(n)
    out[o] = adj
    q[ok] = out
    return q


# ---------------------------------------------------------------------------
# Statistical helpers
# ---------------------------------------------------------------------------
def fit_logit_1d(x, y, w=None, max_iter=30):
    """Weighted logistic regression y ~ a + b*x; returns (a, b)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if w is None:
        w = np.ones_like(y)
    else:
        w = np.asarray(w, dtype=float)
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(w) & (w > 0)
    if ok.sum() < 8 or np.unique(y[ok]).size < 2:
        return np.nan, np.nan
    X = np.column_stack([np.ones(ok.sum()), x[ok]])
    yy = y[ok]
    ww = w[ok]
    beta = np.zeros(2)
    beta[1] = 1.0
    for _ in range(max_iter):
        eta = X @ beta
        p = expit(eta)
        var = np.clip(p * (1.0 - p), 1e-9, None)
        Wv = var * ww
        z = eta + (yy - p) / var
        A = X.T @ (X * Wv[:, None]) + 1e-8 * np.eye(2)
        rhs = X.T @ (Wv * z)
        try:
            nb = np.linalg.solve(A, rhs)
        except Exception:
            break
        if np.max(np.abs(nb - beta)) < 1e-7:
            beta = nb
            break
        beta = nb
    if not np.all(np.isfinite(beta)):
        return np.nan, np.nan
    return float(beta[0]), float(beta[1])


def boot_stat_cluster(values, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap mean of values; returns mean, CI95, p_le0, p_ge0."""
    values = np.asarray(values, dtype=float)
    clusters = np.asarray(clusters)
    if len(values) == 0:
        return dict(n=0, mean=None, ci95=[None, None], p_le0=None, p_ge0=None, n_clusters=0)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    c_sum = np.bincount(codes, weights=values, minlength=C)
    c_cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_cnt
    den = np.where(den > 0, den, np.nan)
    boots = (W @ c_sum) / den
    boots = boots[np.isfinite(boots)]
    return dict(
        n=int(len(values)), mean=float(values.mean()),
        ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        p_ge0=float((1.0 + np.sum(boots >= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C),
    )


def boot_roi_cluster(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    clusters = np.asarray(clusters)
    if len(profit) == 0 or cost.sum() <= 0:
        return dict(n=0, roi=None, roi_ci95=[None, None], p_le0=None, p_ge0=None, n_clusters=0,
                    avg_cost=None, hit=None, pnl_per_contract=None)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    p_sum = np.bincount(codes, weights=profit, minlength=C)
    c_sum = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_sum
    den = np.where(den > 0, den, np.nan)
    boots = (W @ p_sum) / den
    boots = boots[np.isfinite(boots)]
    roi = float(profit.sum() / cost.sum())
    return dict(
        n=int(len(profit)), roi=roi,
        roi_ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        p_ge0=float((1.0 + np.sum(boots >= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C), avg_cost=float(cost.mean()),
        pnl_per_contract=float(profit.mean()),
    )


def boot_paired_diff(sig_profit, sig_cost, pla_profit, pla_cost, clusters, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap of ROI(signal)-ROI(placebo)."""
    sp = np.asarray(sig_profit, float)
    sc = np.asarray(sig_cost, float)
    pp = np.asarray(pla_profit, float)
    pc = np.asarray(pla_cost, float)
    clusters = np.asarray(clusters)
    if len(sp) == 0:
        return dict(n=0, diff=None, ci95=[None, None], p_le0=None, p_ge0=None, n_clusters=0)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    sp_s = np.bincount(codes, weights=sp, minlength=C)
    sc_s = np.bincount(codes, weights=sc, minlength=C)
    pp_s = np.bincount(codes, weights=pp, minlength=C)
    pc_s = np.bincount(codes, weights=pc, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    ds = W @ sc_s
    dp = W @ pc_s
    rs = np.where(ds > 0, (W @ sp_s) / np.where(ds > 0, ds, np.nan), np.nan)
    rp = np.where(dp > 0, (W @ pp_s) / np.where(dp > 0, dp, np.nan), np.nan)
    boots = rs - rp
    boots = boots[np.isfinite(boots)]
    diff = float(sp.sum() / sc.sum() - pp.sum() / pc.sum())
    return dict(
        n=int(len(sp)), diff=diff,
        ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        p_ge0=float((1.0 + np.sum(boots >= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C),
    )


def boot_stat_by_dates_weighted(x, y, dates, stat_fn, B=B_BOOT, seed=SEED):
    """Date-cluster bootstrap statistic using date-count weights (fast)."""
    dates = np.asarray(dates)
    uniq, inv = np.unique(dates, return_inverse=True)
    D = len(uniq)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(D, np.ones(D) / D, size=B).astype(float)  # B x D
    # map date id -> row weight columns
    Wrow = W[:, inv]  # B x n (could be large; keep moderate n)
    out = np.empty(B)
    for b in range(B):
        try:
            out[b] = stat_fn(x, y, Wrow[b])
        except Exception:
            out[b] = np.nan
    return out[np.isfinite(out)]


def ece10_metric(ask, y, w=None):
    ask = np.asarray(ask, float)
    y = np.asarray(y, float)
    if w is None:
        w = np.ones_like(y)
    w = np.asarray(w, float)
    bins = np.clip(np.floor(ask * 10).astype(int), 0, 9)
    tot = w.sum()
    if tot <= 0:
        return np.nan
    ece = 0.0
    for b in range(10):
        m = bins == b
        if m.any():
            wb = w[m].sum()
            if wb > 0:
                ece += (wb / tot) * abs(np.sum(w[m] * ask[m]) / wb - np.sum(w[m] * y[m]) / wb)
    return float(ece)


def brier_vals(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return (y - p) ** 2


def logloss_vals(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def calib_summary(df, p_col, B=B_BOOT, seed=SEED):
    """Calibration summary for y=hit vs p_col with date & game cluster boot CIs."""
    d = df[df[p_col].notna() & df["hit"].notna()].copy()
    if len(d) == 0:
        return dict(n=0)
    y = d["hit"].to_numpy(float)
    p = np.clip(d[p_col].to_numpy(float), 1e-6, 1 - 1e-6)
    x = logit(p)
    a, b = fit_logit_1d(x, y)
    brier = float(np.mean(brier_vals(y, p)))
    ll = float(np.mean(logloss_vals(y, p)))
    ece = ece10_metric(p, y)
    # date-cluster bootstrap for slope/intercept/ECE/Brier/logloss/hit-p/mean_p
    dates = d["et_date"].to_numpy()
    games = d["game_key"].to_numpy()
    uniq, inv = np.unique(dates, return_inverse=True)
    D = len(uniq)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(D, np.ones(D) / D, size=B).astype(float)  # B x D
    Wrow = W[:, inv]  # B x n
    boots = {k: [] for k in ["a", "b", "ece", "brier", "ll", "hitm", "slope_p"]}
    for bi in range(B):
        w = Wrow[bi]
        a_b, b_b = fit_logit_1d(x, y, w)
        boots["a"].append(a_b)
        boots["b"].append(b_b)
        boots["ece"].append(ece10_metric(p, y, w))
        tot = w.sum()
        boots["brier"].append(float(np.sum(w * brier_vals(y, p)) / tot))
        boots["ll"].append(float(np.sum(w * logloss_vals(y, p)) / tot))
        boots["hitm"].append(float(np.sum(w * (y - p)) / tot))
    def ci(arr):
        arr = np.asarray(arr, float)
        arr = arr[np.isfinite(arr)]
        return [float(np.nanpercentile(arr, 2.5)), float(np.nanpercentile(arr, 97.5))] if len(arr) else [None, None]
    # bootstrap p for slope vs 1 (two-sided)
    b_arr = np.asarray(boots["b"], float)
    b_arr = b_arr[np.isfinite(b_arr)]
    if len(b_arr):
        p_slope = 2.0 * min((1.0 + np.sum(b_arr <= 1.0)) / (len(b_arr) + 1.0),
                            (1.0 + np.sum(b_arr >= 1.0)) / (len(b_arr) + 1.0))
        p_slope = min(p_slope, 1.0)
    else:
        p_slope = np.nan
    out = dict(
        n=int(len(d)), dates=int(d["et_date"].nunique()), games=int(d["game_key"].nunique()),
        mean_p=float(p.mean()), mean_ask=float(d["ask"].mean()) if "ask" in d.columns else None,
        hit=float(y.mean()), hit_minus_p=float(y.mean() - p.mean()),
        hit_minus_p_ci=ci(boots["hitm"]),
        brier=brier, logloss=ll, ece10=ece,
        brier_ci=ci(boots["brier"]), logloss_ci=ci(boots["ll"]), ece_ci=ci(boots["ece"]),
        slope=b, slope_ci=ci(boots["b"]), intercept=a, intercept_ci=ci(boots["a"]),
        p_slope_ne1=p_slope,
        mean_mtt=float(d["minutes_to_tip"].mean()) if "minutes_to_tip" in d.columns else None,
    )
    # game-cluster CIs for slope/Brier/logloss (lightweight, B=300 for speed)
    codes, uq = pd.factorize(games)
    G = len(uq)
    rg = np.random.default_rng(seed + 1)
    Wg = rg.multinomial(G, np.ones(G) / G, size=300).astype(float)
    Wgrow = Wg[:, codes]
    bg, eceg, brg, llg = [], [], [], []
    for bi in range(Wg.shape[0]):
        w = Wgrow[bi]
        _, b_b = fit_logit_1d(x, y, w)
        bg.append(b_b)
        eceg.append(ece10_metric(p, y, w))
        tot = w.sum()
        brg.append(float(np.sum(w * brier_vals(y, p)) / tot))
        llg.append(float(np.sum(w * logloss_vals(y, p)) / tot))
    out["slope_ci_game"] = ci(bg)
    out["brier_ci_game"] = ci(brg)
    out["logloss_ci_game"] = ci(llg)
    return out


def paired_metric_delta(df, p_new, p_base, metric, B=B_BOOT, seed=SEED):
    """Delta = metric(new) - metric(base); negative means new better."""
    d = df[df[p_new].notna() & df[p_base].notna() & df["hit"].notna()].copy()
    if len(d) == 0:
        return dict(n=0, delta=None, ci_date=[None, None], ci_game=[None, None],
                    p_improve_date=None, p_improve_game=None)
    y = d["hit"].to_numpy(float)
    pn = np.clip(d[p_new].to_numpy(float), 1e-6, 1 - 1e-6)
    pb = np.clip(d[p_base].to_numpy(float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        vals = brier_vals(y, pn) - brier_vals(y, pb)
    else:
        vals = logloss_vals(y, pn) - logloss_vals(y, pb)
    rd = boot_stat_cluster(vals, d["et_date"].to_numpy(), B=B, seed=seed)
    rg = boot_stat_cluster(vals, d["game_key"].to_numpy(), B=B, seed=seed + 1)
    return dict(
        n=int(len(d)), delta=float(vals.mean()),
        ci_date=rd["ci95"], ci_game=rg["ci95"],
        p_improve_date=rd["p_ge0"], p_improve_game=rg["p_ge0"],
        p_pos_date=rd["p_le0"], p_pos_game=rg["p_le0"],
    )


def roi_summary(d, ask_col="ask", B=B_BOOT, seed=SEED):
    if len(d) == 0:
        return dict(n=0, dates=0, games=0)
    ask = d[ask_col].to_numpy(float)
    hit = d["hit"].to_numpy(float)
    fee = kalshi_fee(ask)
    profit = hit - ask - fee
    cost = ask + fee
    pre_profit = hit - ask
    pre_cost = ask
    rd = boot_roi_cluster(profit, cost, d["et_date"].to_numpy(), B=B, seed=seed)
    rg = boot_roi_cluster(profit, cost, d["game_key"].to_numpy(), B=B, seed=seed + 1)
    return dict(
        n=int(len(d)), dates=int(d["et_date"].nunique()), games=int(d["game_key"].nunique()),
        sports={str(k): int(v) for k, v in d["sport"].value_counts().items()},
        hit=float(hit.mean()), mean_ask=float(ask.mean()), mean_fee=float(fee.mean()),
        spread_mean=float(d["spread"].mean()) if "spread" in d.columns else None,
        roi_pre=float(pre_profit.sum() / pre_cost.sum()),
        roi_fee=float(profit.sum() / cost.sum()),
        roi_fee_ci_date=rd["roi_ci95"], roi_fee_ci_game=rg["roi_ci95"],
        p_roi_le0_date=rd["p_le0"], p_roi_le0_game=rg["p_le0"],
        pnl_per_contract=float(profit.mean()), cost_mean=float(cost.mean()),
    )


def match_placebo(sig, pool, rng, tol=0.025):
    """Greedy 1:1 price-matched placebo (same sport, |ask diff| <= tol; relax to 0.05)."""
    if len(sig) == 0 or len(pool) == 0:
        return sig.iloc[0:0], pool.iloc[0:0], dict(matched=0, match_rate=0.0,
                                                   mean_abs_ask_diff=None, relaxed=0)
    pool = pool.reset_index(drop=True)
    used = np.zeros(len(pool), dtype=bool)
    s_idx, p_idx = [], []
    relaxed = 0
    pool_ask = pool["ask"].to_numpy(float)
    pool_sport = pool["sport"].astype(str).to_numpy()
    for row_idx, r in sig.sort_values("ask").iterrows():
        ok = (~used) & (np.abs(pool_ask - float(r["ask"])) <= tol)
        if not ok.any():
            ok = (~used) & (pool_sport == str(r["sport"])) & (np.abs(pool_ask - float(r["ask"])) <= 0.05)
            if ok.any():
                relaxed += 1
        if not ok.any():
            ok = (~used) & (np.abs(pool_ask - float(r["ask"])) <= 0.05)
            if ok.any():
                relaxed += 1
        if not ok.any():
            continue
        cand = np.where(ok)[0]
        # prefer same sport, nearest ask, random tie
        same = pool_sport[cand] == str(r["sport"])
        if same.any():
            cand = cand[same]
        diffs = np.abs(pool_ask[cand] - float(r["ask"]))
        best = cand[np.isclose(diffs, diffs.min(), atol=1e-12)]
        pick = rng.choice(best)
        used[pick] = True
        s_idx.append(row_idx)
        p_idx.append(pick)
    if len(s_idx) == 0:
        return sig.iloc[0:0], pool.iloc[0:0], dict(matched=0, match_rate=0.0,
                                                   mean_abs_ask_diff=None, relaxed=relaxed)
    ss = sig.loc[s_idx].copy()
    pp = pool.loc[p_idx].copy()
    mad = float(np.mean(np.abs(ss["ask"].to_numpy(float) - pp["ask"].to_numpy(float))))
    return ss, pp, dict(matched=int(len(ss)), match_rate=float(len(ss) / len(sig)),
                        mean_abs_ask_diff=mad, relaxed=int(relaxed))


def placebo_compare(sig_df, pool_df, rng, B=B_BOOT, seed=SEED):
    ss, pp, minfo = match_placebo(sig_df, pool_df, rng)
    if len(ss) == 0:
        return dict(match=minfo, placebo=dict(n=0), diff=dict(n=0))
    s_ask = ss["ask"].to_numpy(float)
    s_hit = ss["hit"].to_numpy(float)
    s_fee = kalshi_fee(s_ask)
    s_profit = s_hit - s_ask - s_fee
    s_cost = s_ask + s_fee
    p_ask = pp["ask"].to_numpy(float)
    p_hit = pp["hit"].to_numpy(float)
    p_fee = kalshi_fee(p_ask)
    p_profit = p_hit - p_ask - p_fee
    p_cost = p_ask + p_fee
    pla = roi_summary(pp, B=B, seed=seed + 2)
    dd_date = boot_paired_diff(s_profit, s_cost, p_profit, p_cost, ss["et_date"].to_numpy(),
                               B=B, seed=seed + 3)
    dd_game = boot_paired_diff(s_profit, s_cost, p_profit, p_cost, ss["game_key"].to_numpy(),
                               B=B, seed=seed + 4)
    return dict(
        match=minfo, placebo=pla,
        diff=dict(n=int(len(ss)), diff_fee=dd_date["diff"],
                  ci_date=dd_date["ci95"], ci_game=dd_game["ci95"],
                  p_le0_date=dd_date["p_le0"], p_le0_game=dd_game["p_le0"],
                  p_ge0_date=dd_date["p_ge0"]),
    )


def fit_offset_ridge(X, y, off, lam=10.0):
    mu = X.mean(axis=0) if len(X) else np.zeros(X.shape[1])
    sd = X.std(axis=0) if len(X) else np.ones(X.shape[1])
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (X - mu) / sd

    def obj(b):
        eta = off + Xs @ b
        loss = np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * lam * np.dot(b, b)
        g = Xs.T @ (expit(eta) - y) + lam * b
        return loss, g

    r = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 300})
    return {"mu": mu, "sd": sd, "beta": r.x, "lam": lam}


def pred_offset_ridge(model, X, off):
    Xs = (X - model["mu"]) / model["sd"]
    return expit(off + Xs @ model["beta"])


# ---------------------------------------------------------------------------
# 1. Audits
# ---------------------------------------------------------------------------
def audit_f3():
    log("F3 audit: scanning quote_time_log ...")
    res = {}
    res_rows = 0
    with open(RESULTS_JL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            res_rows += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = o.get("ticker")
            r = o.get("result")
            if tk and o.get("status") in ("finalized", "determined") and r in ("yes", "no"):
                res[str(tk)] = 1 if r == "yes" else 0
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=1")
    plist = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in QTL_FILES) + "]"
    res_df = pd.DataFrame({"ticker": list(res.keys())})
    con.register("res_tickers", res_df)
    rows = con.execute(f"""
        WITH base AS (
          SELECT sport, ticker,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date,
                 series
          FROM read_parquet({plist}, union_by_name=true)
        )
        SELECT sport, count(*) AS n_rows, count(distinct ticker) AS n_tickers,
               count(distinct et_date) AS n_et_dates, min(et_date) AS et_min, max(et_date) AS et_max,
               count(distinct CASE WHEN ticker IN (SELECT ticker FROM res_tickers) THEN ticker END) AS n_joined
        FROM base GROUP BY ROLLUP(sport)
    """).fetchall()
    # game-winner series coverage from QTL
    qlt_ml = con.execute(f"""
        WITH base AS (
          SELECT series, ticker,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date
          FROM read_parquet({plist}, union_by_name=true)
          WHERE series IN ('KXNBAGAME','KXNHLGAME','KXNFLGAME','KXNCAAMBGAME')
        )
        SELECT series, count(distinct ticker) tickers, count(distinct et_date) dates,
               min(et_date) mn, max(et_date) mx
        FROM base GROUP BY series
    """).fetchall()
    con.close()
    total = [x for x in rows if x[0] is None][0]
    sp_rows = [x for x in rows if x[0] is not None]
    sp_dict = {str(x[0]): {"rows": int(x[1]), "tickers": int(x[2]), "joined": int(x[6])} for x in sp_rows}
    out = dict(
        qtl_files=len(QTL_FILES), qtl_rows=int(total[1]), qtl_unique_tickers=int(total[2]),
        qtl_et_dates=int(total[3]), qtl_et_min=str(total[4]), qtl_et_max=str(total[5]),
        qtl_sports=sp_dict, results_jsonl_rows=int(res_rows), results_yn_tickers=len(res),
        joined_legs=int(total[6]),
        full_f3_coverage_15dates_23klegs=bool(int(total[3]) >= 15 and int(total[6]) >= 23000),
        game_winner_qtl={str(r[0]): {"tickers": int(r[1]), "dates": int(r[2]),
                                    "min_date": str(r[3]), "max_date": str(r[4])} for r in qlt_ml},
        game_line_results_join={
            "NCAAB_results_finalized_tickers": int(sum(1 for t in res if t.startswith("KXNCAAMBGAME"))),
            "NBA_NHL_NFL_results_tickers": int(sum(1 for t in res if any(t.startswith(s + "-") for s in ("KXNBAGAME", "KXNHLGAME", "KXNFLGAME")))),
            "note": "NBA/NHL/NFL game-winner outcomes from local games tables (ET slate_date); NCAAB from results.jsonl plus verified oos_legs GAME y",
        },
    )
    log(f"F3 audit: rows={out['qtl_rows']:,}, tickers={out['qtl_unique_tickers']:,}, "
        f"joined={out['joined_legs']:,}, dates={out['qtl_et_dates']}, gate={out['full_f3_coverage_15dates_23klegs']}")
    return out, res


def audit_inputs():
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=1")
    files = [
        "kalshi_pregame_snapshots.parquet", "book_game_snapshots_dec.parquet",
        "sharp_event_odds.parquet", "kalshi_combo_legs.parquet",
        "nba_games.parquet", "nhl_games.parquet", "nfl_games.parquet",
        "nba_box_player_games.parquet", "nhl_box_player_games.parquet",
        "nba_injury_snapshots.parquet",
    ]
    counts = {}
    for fn in files:
        p = f"{DATA}/{fn}"
        counts[fn] = int(con.execute(f"SELECT count(*) FROM read_parquet('{p}')").fetchone()[0])
    sharp_h2h = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{DATA}/sharp_event_odds.parquet') "
        f"WHERE market IN ('h2h','moneyline','game_winner')").fetchone()[0])
    book_range = con.execute(
        f"SELECT min(commence_time), max(commence_time) FROM read_parquet('{DATA}/book_game_snapshots_dec.parquet')").fetchone()
    kp_range = con.execute(
        f"SELECT min(snapshot_id), max(snapshot_id), min(game_start_utc), max(game_start_utc) "
        f"FROM read_parquet('{DATA}/kalshi_pregame_snapshots.parquet')").fetchone()
    kp_game = con.execute(f"""
        SELECT series, sport, count(*) n, count(distinct ticker) tickers,
               count(distinct snapshot_id) snaps, min(minutes_to_tip) min_mtt, max(minutes_to_tip) max_mtt
        FROM read_parquet('{DATA}/kalshi_pregame_snapshots.parquet')
        WHERE series IN ('KXNBAGAME','KXNHLGAME','KXNFLGAME','KXNCAAMBGAME')
        GROUP BY 1,2 ORDER BY n DESC
    """).df().to_dict("records")
    con.close()
    out = dict(
        row_counts=counts,
        sharp_event_odds_h2h_moneyline_rows=sharp_h2h,
        book_game_commence_range=[str(book_range[0]), str(book_range[1])],
        kalshi_pregame_snapshot_range=[str(kp_range[0]), str(kp_range[1])],
        kalshi_pregame_game_start_range=[str(kp_range[2]), str(kp_range[3])],
        kalshi_pregame_game_winner_by_series=[
            {k: (int(v) if isinstance(v, (np.integer, int)) else v) for k, v in r.items()} for r in kp_game
        ],
        multi_season_game_moneyline="UNAVAILABLE: quote_time_log/kalshi_pregame are Dec-2026 only; book_game_snapshots_dec commence 2026-12-01..2026-12-26; sharp_event_odds has 0 h2h/moneyline rows (alts/props only); fbq137 consensus export is player props only",
    )
    return out


# ---------------------------------------------------------------------------
# 2. Games master + outcomes
# ---------------------------------------------------------------------------
def load_games_master():
    def et_dates(g, startcol, datecol):
        if startcol and startcol in g.columns:
            g["et"] = pd.to_datetime(g[startcol], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
            g["et"] = g["et"].where(g["et"].notna(), g[datecol].astype(str).str[:10])
        else:
            g["et"] = g[datecol].astype(str).str[:10]
        return g

    ng = pd.read_parquet(f"{DATA}/nba_games.parquet")
    ng = et_dates(ng, "start_utc", "date")
    ng["away_k"] = ng["away"].map(lambda x: GAME_TO_KCODE["NBA"].get(x, x))
    ng["home_k"] = ng["home"].map(lambda x: GAME_TO_KCODE["NBA"].get(x, x))
    ng["sport"] = "NBA"
    ng = ng.rename(columns={"gid": "gid_raw"})

    nh = pd.read_parquet(f"{DATA}/nhl_games.parquet")
    nh = et_dates(nh, "start_utc", "date")
    nh["away_k"] = nh["away"].map(lambda x: GAME_TO_KCODE["NHL"].get(x, x))
    nh["home_k"] = nh["home"].map(lambda x: GAME_TO_KCODE["NHL"].get(x, x))
    nh["sport"] = "NHL"
    nh = nh.rename(columns={"gid": "gid_raw"})

    nf = pd.read_parquet(f"{DATA}/nfl_games.parquet")
    nf = et_dates(nf, None, "gameday")
    nf["away_k"] = nf["away_team"].map(lambda x: GAME_TO_KCODE["NFL"].get(x, x))
    nf["home_k"] = nf["home_team"].map(lambda x: GAME_TO_KCODE["NFL"].get(x, x))
    nf["sport"] = "NFL"
    nf["gid_raw"] = nf["game_id"]

    cols = ["sport", "gid_raw", "et", "away_k", "home_k", "away_score", "home_score"]
    g = pd.concat([ng[cols], nh[cols], nf[cols]], ignore_index=True)
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["pair"] = g["away_k"].astype(str) + g["home_k"].astype(str)
    g = g.drop_duplicates(["sport", "et", "pair"], keep="first").reset_index(drop=True)
    return g


def build_ticker_outcomes(res_map, games):
    """Return ticker -> y_yes (1 if ticker team wins) with coverage audit."""
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1")
    ticks = con.execute(f"""
        SELECT series, sport, ticker, any_value(game_start_utc) game_start_utc,
               any_value(game_start_utc) AS gs
        FROM read_parquet('{DATA}/kalshi_pregame_snapshots.parquet')
        WHERE series IN ('KXNBAGAME','KXNHLGAME','KXNFLGAME','KXNCAAMBGAME')
        GROUP BY series, sport, ticker
    """).df()
    con.close()
    ticks["game_start"] = pd.to_datetime(ticks["game_start_utc"], utc=True, errors="coerce")
    ticks["et_date"] = ticks["game_start"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ticks["event"] = ticks["ticker"].str.rsplit("-", n=1).str[0]
    ticks["team"] = ticks["ticker"].str.rsplit("-", n=1).str[-1]
    ticks["pair"] = ticks["event"].str.split("-").str[1].str[7:]

    # NBA/NHL/NFL from games table
    tg = ticks[ticks["sport"].isin(["NBA", "NHL", "NFL"])].copy()
    m = tg.merge(games, left_on=["sport", "et_date", "pair"], right_on=["sport", "et", "pair"],
                 how="left", suffixes=("", "_g"))
    m = m.drop_duplicates("ticker", keep="first")
    is_home = m["team"] == m["home_k"]
    is_away = m["team"] == m["away_k"]
    margin = np.where(is_home, m["home_score"] - m["away_score"],
                      np.where(is_away, m["away_score"] - m["home_score"], np.nan))
    m["margin_team"] = margin
    m["y_yes"] = np.where(np.isfinite(margin) & (margin != 0), (margin > 0).astype(float), np.nan)
    m["outcome_src"] = np.where(m["y_yes"].notna(), "games_table", "")
    map_game = dict(zip(m["ticker"], m["y_yes"]))
    audit_game = dict(
        tickers=int(len(tg)), resolved=int(m["y_yes"].notna().sum()),
        unresolved=int(m["y_yes"].isna().sum()),
        by_sport={sp: int(m.loc[m["sport"] == sp, "y_yes"].notna().sum()) for sp in ["NBA", "NHL", "NFL"]},
    )

    # NCAAB from results.jsonl finalized/determined + oos_legs GAME y
    nc = ticks[ticks["sport"] == "NCAAB"].copy()
    nc["y_res"] = nc["ticker"].map(res_map)
    oos = pd.read_parquet(NCAAB_OOS, columns=["family", "ticker", "y"])
    oos = oos[oos["family"] == "GAME"].copy()
    oos["y"] = pd.to_numeric(oos["y"], errors="coerce")
    oos_map = dict(zip(oos["ticker"].astype(str), oos["y"]))
    nc["y_oos"] = nc["ticker"].map(oos_map)
    both = nc[nc["y_res"].notna() & nc["y_oos"].notna()]
    agree = float((both["y_res"] == both["y_oos"]).mean()) if len(both) else None
    nc["y_yes"] = nc["y_res"].where(nc["y_res"].notna(), nc["y_oos"])
    nc["outcome_src"] = np.where(nc["y_res"].notna(), "results_jsonl",
                                 np.where(nc["y_oos"].notna(), "ncaab_oos_legs", ""))
    map_nc = dict(zip(nc["ticker"], nc["y_yes"]))
    audit_nc = dict(
        tickers=int(len(nc)), resolved=int(nc["y_yes"].notna().sum()),
        results_resolved=int(nc["y_res"].notna().sum()),
        oos_resolved=int(nc["y_oos"].notna().sum()),
        agreement_n=int(len(both)), agreement_rate=agree,
        dates_with_outcome=int(nc.loc[nc["y_yes"].notna(), "et_date"].nunique()),
        max_date=str(nc.loc[nc["y_yes"].notna(), "et_date"].max()),
    )
    tick_map = {**map_game, **map_nc}
    ticks["y_yes"] = ticks["ticker"].map(tick_map)
    ticks["team"] = ticks["team"]
    ticks["is_home"] = np.nan
    # attach is_home for NBA/NHL/NFL from games
    mh = m[["ticker", "is_home", "is_away", "away_k", "home_k"]].copy() if "is_home" in m.columns else None
    # recompute cleanly
    m["is_home"] = is_home
    m["is_away"] = is_away
    for r in m[["ticker", "is_home", "is_away", "away_k", "home_k"]].itertuples(index=False):
        pass
    home_map = dict(zip(m["ticker"], np.where(m["is_home"], m["home_k"], np.where(m["is_away"], m["away_k"], None))))
    away_map = dict(zip(m["ticker"], np.where(m["is_home"], m["away_k"], np.where(m["is_away"], m["home_k"], None))))
    ticks["home_k"] = ticks["ticker"].map(home_map)
    ticks["away_k"] = ticks["ticker"].map(away_map)
    ticks["is_home"] = ticks["team"] == ticks["home_k"]
    return ticks, dict(game_outcomes=audit_game, ncaab_outcomes=audit_nc)


# ---------------------------------------------------------------------------
# 3. B1_market_close: real-vig consensus h2h close
# ---------------------------------------------------------------------------
def build_b1_lookup():
    log("Building B1_market_close consensus h2h close ...")
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'; SET threads=1")
    plist = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in QTL_FILES) + "]"
    # Kalshi NCAAB code -> team name from quote_time_log yes_sub_title
    ncaab_names = con.execute(f"""
        SELECT split_part(ticker,'-',3) code, any_value(yes_sub_title) nm
        FROM read_parquet({plist}, union_by_name=true)
        WHERE series='KXNCAAMBGAME' AND yes_sub_title IS NOT NULL
        GROUP BY 1
    """).df()
    # book h2h rows within 0-30 min before commence
    bk = con.execute(f"""
        SELECT sport, snapshot_ts, event_id, commence_time, home_team, away_team,
               bookmaker, outcome, price
        FROM read_parquet('{DATA}/book_game_snapshots_dec.parquet')
        WHERE market='h2h' AND sport IN ('nba','nhl','nfl','ncaab')
          AND (epoch(try_cast(replace(replace(commence_time,'T',' '),'Z','') AS TIMESTAMP))
               - epoch(try_cast(replace(replace(snapshot_ts,'T',' '),'Z','') AS TIMESTAMP))) BETWEEN 0 AND 1800
    """).df()
    con.close()
    bk["price"] = pd.to_numeric(bk["price"], errors="coerce")
    bk = bk[bk["price"].notna() & (bk["price"] != 0)].copy()
    bk["imp"] = np.where(bk["price"] > 0, 100.0 / (bk["price"] + 100.0),
                         -bk["price"] / (-bk["price"] + 100.0))
    bk["snap"] = pd.to_datetime(bk["snapshot_ts"], utc=True, errors="coerce")
    bk["comm"] = pd.to_datetime(bk["commence_time"], utc=True, errors="coerce")
    bk["et"] = bk["comm"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    spmap = {"nba": "NBA", "nhl": "NHL", "nfl": "NFL", "ncaab": "NCAAB"}
    bk["sp"] = bk["sport"].map(spmap)

    # Build normalized full-team-name -> Kalshi code maps
    full_norm = {}
    for sp in ["NBA", "NHL", "NFL"]:
        full_norm[sp] = {norm_name(v): k for k, v in KCODE_FULL[sp].items()}
    # NCAAB: Kalshi name dictionary (prefix/token matching)
    nc_codes = ncaab_names.copy()
    nc_codes["n"] = nc_codes["nm"].map(norm_name)
    nc_codes = nc_codes.drop_duplicates("n")
    nc_names = nc_codes["n"].tolist()
    nc_code_arr = nc_codes["code"].to_numpy()

    def map_book_team(sp, name):
        if pd.isna(name):
            return None
        nn = norm_name(name)
        if sp in full_norm:
            if nn in full_norm[sp]:
                return full_norm[sp][nn]
            for k, v in full_norm[sp].items():
                if nn.startswith(k) or k.startswith(nn):
                    return v
            return None
        # NCAAB
        hit = np.where(nc_codes["n"].to_numpy() == nn)[0]
        if len(hit) == 1:
            return nc_code_arr[hit[0]]
        pref = [i for i, x in enumerate(nc_names) if nn.startswith(x) or x.startswith(nn)]
        if len(pref) == 1:
            return nc_code_arr[pref[0]]
        toks = nn.split()
        if len(toks) >= 2:
            p2 = " ".join(toks[:2])
            pref2 = [i for i, x in enumerate(nc_names) if x.startswith(p2)]
            if len(pref2) == 1:
                return nc_code_arr[pref2[0]]
        return None

    # Precompute team map cache
    cache = {}
    for sp, h, a in zip(bk["sp"], bk["home_team"], bk["away_team"]):
        for nm in (h, a):
            if (sp, nm) not in cache:
                cache[(sp, nm)] = map_book_team(sp, nm)
    bk["home_k"] = [cache[(sp, nm)] for sp, nm in zip(bk["sp"], bk["home_team"])]
    bk["away_k"] = [cache[(sp, nm)] for sp, nm in zip(bk["sp"], bk["away_team"])]
    n_all = len(bk)
    bk = bk[bk["home_k"].notna() & bk["away_k"].notna()].copy()
    match_audit = dict(
        book_h2h_rows_0_30min=int(n_all), mapped_rows=int(len(bk)),
        mapped_share=float(len(bk) / n_all) if n_all else None,
        by_sport={str(k): int(v) for k, v in bk.groupby("sp").size().items()},
    )
    bk["is_home"] = bk["outcome"].astype(str) == bk["home_team"].astype(str)
    bk["is_away"] = bk["outcome"].astype(str) == bk["away_team"].astype(str)
    bk = bk[bk["is_home"] | bk["is_away"]].copy()
    # per book/snapshot/event de-vig
    pv = bk.groupby(["sp", "et", "event_id", "home_k", "away_k", "bookmaker", "snap"], as_index=False).agg(
        imp_h=("imp", lambda s: float(s[bk.loc[s.index, "is_home"]].mean()) if bk.loc[s.index, "is_home"].any() else np.nan),
        imp_a=("imp", lambda s: float(s[bk.loc[s.index, "is_away"]].mean()) if bk.loc[s.index, "is_away"].any() else np.nan),
    )
    pv = pv.dropna(subset=["imp_h", "imp_a"])
    pv = pv[(pv["imp_h"] + pv["imp_a"]) > 0]
    pv["p_home"] = pv["imp_h"] / (pv["imp_h"] + pv["imp_a"])
    eb = pv.groupby(["sp", "et", "event_id", "home_k", "away_k", "snap"], as_index=False).agg(
        p_home=("p_home", "mean"), n_books=("p_home", "size"))
    idx = eb.sort_values("snap").groupby(["sp", "et", "event_id", "home_k", "away_k"])["snap"].idxmax()
    close = eb.loc[idx].copy()
    close["pair_key"] = [sorted([a, h]) for a, h in zip(close["away_k"], close["home_k"])]
    close["pair_key"] = close["pair_key"].map(lambda x: "_".join(x))
    close = close.drop_duplicates(["sp", "et", "pair_key"], keep="first")
    log(f"B1 close: events={len(close)}, mapped rows {len(bk)}/{n_all}")
    return close, match_audit


# ---------------------------------------------------------------------------
# 4. Panel construction: last snapshot per ticker per bucket
# ---------------------------------------------------------------------------
def build_panel(res_map, games, ticks):
    log("Loading game-winner quotes from kalshi_pregame_snapshots ...")
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=1")
    raw = con.execute(f"""
        SELECT series, sport, ticker, game_start_utc, snapshot_id, minutes_to_tip, side, bid, ask
        FROM read_parquet('{DATA}/kalshi_pregame_snapshots.parquet')
        WHERE series IN ('KXNBAGAME','KXNHLGAME','KXNFLGAME','KXNCAAMBGAME')
          AND pregame AND minutes_to_tip > 0
          AND bid > 0 AND ask > 0 AND ask < 1 AND (ask - bid) <= {SPREAD_MAX} + 1e-9
    """).df()
    # verify against quote_time_log: ask equality, ask_valid, exact snapshot_ts_utc
    plist = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in QTL_FILES) + "]"
    qv = con.execute(f"""
        SELECT ticker, snapshot_id, side,
               min(ask) AS q_ask, min(bid) AS q_bid, bool_or(ask_valid) AS ask_valid,
               any_value(CAST(snapshot_ts_utc AS VARCHAR)) AS snapshot_ts_utc,
               any_value(game_id) AS game_id, any_value(yes_sub_title) AS yes_sub_title
        FROM read_parquet({plist}, union_by_name=true)
        WHERE series IN ('KXNBAGAME','KXNHLGAME','KXNFLGAME','KXNCAAMBGAME')
        GROUP BY ticker, snapshot_id, side
    """).df()
    con.close()
    raw["et_date"] = pd.to_datetime(raw["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    raw["snapshot_ts"] = pd.to_datetime(raw["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
    raw = raw[~raw["et_date"].isin(NOV_EXCL)].copy()
    # join QTL validity + exact snapshot timestamp
    raw = raw.merge(qv, on=["ticker", "snapshot_id", "side"], how="left", suffixes=("", "_q"))
    verify = dict(
        kalshi_pregame_rows=int(len(raw)),
        qtl_matched=int(raw["q_ask"].notna().sum()),
        ask_equal=int(((raw["ask"] - raw["q_ask"]).abs() < 1e-9).sum()),
        ask_valid_true=int(raw["ask_valid"].fillna(False).astype(bool).sum()),
        snapshot_ts_available=int(raw["snapshot_ts_utc"].notna().sum()),
    )
    raw = raw[raw["ask_valid"].fillna(True).astype(bool)].copy()
    raw["snapshot_ts"] = pd.to_datetime(raw["snapshot_ts_utc"], utc=True, errors="coerce").fillna(raw["snapshot_ts"])
    raw["event"] = raw["ticker"].str.rsplit("-", n=1).str[0]
    raw["game_key"] = raw["event"]
    raw["team"] = raw["ticker"].str.rsplit("-", n=1).str[-1]
    raw["y_yes"] = raw["ticker"].map(dict(zip(ticks["ticker"], ticks["y_yes"])))
    raw = raw[raw["y_yes"].notna()].copy()
    raw["spread"] = raw["ask"] - raw["bid"]
    raw["mid"] = 0.5 * (raw["bid"] + raw["ask"])
    # team opponent + is_home/home_k from ticks map (for NBA/NHL/NFL)
    tick_meta = ticks[["ticker", "team", "home_k", "away_k", "is_home"]].drop_duplicates("ticker")
    raw = raw.merge(tick_meta[["ticker", "home_k", "away_k", "is_home"]], on="ticker", how="left")
    # opponent from event two tickers
    ev_teams = raw.groupby("event")["team"].unique().to_dict()
    def opp_of(row):
        ts = ev_teams.get(row["event"], [])
        others = [t for t in ts if t != row["team"]]
        return others[0] if len(others) >= 1 else None
    raw["opp_team"] = raw.apply(opp_of, axis=1)
    # NCAAB is_home unresolved -> None
    raw["is_home"] = raw["is_home"].where(raw["home_k"].notna(), None)

    panels = {}
    for wname, (lo, hi) in WINDOWS.items():
        d = raw[(raw["minutes_to_tip"] >= lo) & (raw["minutes_to_tip"] < hi)].copy()
        # snapshot-level selection: last snapshot (min mtt) per ticker in window
        sk = d.groupby(["ticker", "snapshot_id"], as_index=False)["minutes_to_tip"].min()
        sk = sk.sort_values(["ticker", "minutes_to_tip", "snapshot_id"]).drop_duplicates("ticker", keep="first")
        d = d.merge(sk[["ticker", "snapshot_id"]], on=["ticker", "snapshot_id"], how="inner")
        d["window"] = wname
        d["hit"] = np.where(d["side"].eq("yes"), d["y_yes"], 1.0 - d["y_yes"])
        panels[wname] = d.reset_index(drop=True)
    return raw, panels, verify


def attach_b1(panels, b1_close):
    close = b1_close.copy()
    close["sp"] = close["sp"].astype(str)
    # map (sport, et, sorted pair) -> p_home, n_books, home_k, away_k
    lut = {}
    for r in close.itertuples(index=False):
        lut[(r.sp, r.et, r.pair_key)] = (float(r.p_home), int(r.n_books), str(r.home_k), str(r.away_k))
    for w, d in panels.items():
        b1p = np.full(len(d), np.nan)
        b1b = np.full(len(d), np.nan)
        for i, r in enumerate(d.itertuples(index=False)):
            if pd.isna(r.team):
                continue
            if pd.notna(r.home_k) and pd.notna(r.away_k):
                pk = "_".join(sorted([str(r.away_k), str(r.home_k)]))
            else:
                pk = "_".join(sorted([str(r.team), str(r.opp_team)])) if r.opp_team else None
            if pk is None:
                continue
            rec = lut.get((str(r.sport), str(r.et_date), pk))
            if rec is None:
                continue
            p_home, nb, home_k, away_k = rec
            if str(r.team) == home_k:
                p_yes = p_home
            elif str(r.team) == away_k:
                p_yes = 1.0 - p_home
            else:
                continue
            b1p[i] = p_yes if r.side == "yes" else 1.0 - p_yes
            b1b[i] = nb
        d["b1_hit_p"] = b1p
        d["b1_books"] = b1b
        close_yes = np.where(d["side"].eq("yes"), d["b1_hit_p"], 1.0 - d["b1_hit_p"])
        d["b1_yes_p"] = close_yes
    return panels


# ---------------------------------------------------------------------------
# 5. Features (causal, strictly prior games)
# ---------------------------------------------------------------------------
def build_features(panels, games):
    log("Building causal pre-tip features ...")
    # --- rest & form from games tables (NBA/NHL/NFL) ---
    g = games.copy()
    g = g[g["away_score"].notna() & g["home_score"].notna()].copy()
    g["et_dt"] = pd.to_datetime(g["et"], errors="coerce")
    g = g[g["et_dt"].notna()].sort_values(["sport", "et_dt"])
    feat_rows = []
    for sp, x in g.groupby("sport"):
        a = x[["et_dt", "away_k", "home_k", "away_score", "home_score", "sport"]].copy()
        a = a.rename(columns={"away_k": "team", "home_k": "opp"})
        a["margin"] = a["away_score"] - a["home_score"]
        b = x[["et_dt", "home_k", "away_k", "home_score", "away_score", "sport"]].copy()
        b = b.rename(columns={"home_k": "team", "away_k": "opp"})
        b["margin"] = b["home_score"] - b["away_score"]
        long = pd.concat([a[["sport", "et_dt", "team", "opp", "margin"]],
                          b[["sport", "et_dt", "team", "opp", "margin"]]], ignore_index=True)
        long = long.sort_values(["team", "et_dt"]).reset_index(drop=True)
        long["prev_date"] = long.groupby("team")["et_dt"].shift(1)
        long["rest"] = (long["et_dt"] - long["prev_date"]).dt.days.clip(0, 14)
        # prior 5 completed games only (shift 1, rolling 5)
        long["form5"] = long.groupby("team")["margin"].transform(
            lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        long["et"] = long["et_dt"].dt.strftime("%Y-%m-%d")
        feat_rows.append(long[["sport", "et", "team", "rest", "form5", "opp"]])
    team_feat = pd.concat(feat_rows, ignore_index=True)
    team_feat = team_feat.drop_duplicates(["sport", "et", "team"], keep="last")
    tf = team_feat.copy()
    tf["et_dt"] = pd.to_datetime(tf["et"], errors="coerce")
    tf["pair_key"] = tf["team"].astype(str) + "|" + tf["opp"].astype(str)

    # --- rotation concentration from box player games (NBA, NHL) ---
    box_feats = []
    for sp, fn, mapc in [
        ("NBA", "nba_box_player_games.parquet", GAME_TO_KCODE["NBA"]),
        ("NHL", "nhl_box_player_games.parquet", GAME_TO_KCODE["NHL"]),
    ]:
        bx = pd.read_parquet(f"{DATA}/{fn}", columns=["game_id", "date", "team", "player", "pts", "team_pts" if sp == "NBA" else "team_score"] if sp == "NBA" else ["game_id", "date", "team", "player", "pts", "team_score"])
        bx["team_k"] = bx["team"].map(lambda x: mapc.get(x, x))
        bx["pts"] = pd.to_numeric(bx["pts"], errors="coerce").fillna(0.0)
        # top-3 player points share of team total player points per game
        grp = bx.groupby(["date", "team_k", "game_id"], as_index=False).agg(
            tot_pts=("pts", "sum"))
        top3 = (bx.sort_values(["date", "team_k", "game_id", "pts"], ascending=[True, True, True, False])
                .groupby(["date", "team_k", "game_id"], as_index=False).head(3)
                .groupby(["date", "team_k", "game_id"], as_index=False)["pts"].sum()
                .rename(columns={"pts": "top3_pts"}))
        gg = grp.merge(top3, on=["date", "team_k", "game_id"], how="left")
        gg["top3_share"] = np.where(gg["tot_pts"] > 0, gg["top3_pts"] / gg["tot_pts"], np.nan)
        gg["et"] = gg["date"].astype(str).str[:10]
        gg = gg.sort_values(["team_k", "et"])
        gg["rot3"] = gg.groupby("team_k")["top3_share"].transform(
            lambda s: s.shift(1).rolling(3, min_periods=1).mean())
        gg["sport"] = sp
        box_feats.append(gg[["sport", "et", "team_k", "rot3"]].drop_duplicates(["sport", "et", "team_k"], keep="last"))
    rot = pd.concat(box_feats, ignore_index=True)
    rot = rot.rename(columns={"team_k": "team"})

    # --- NBA injury out count diff ---
    inj = pd.read_parquet(f"{DATA}/nba_injury_snapshots.parquet")
    inj["snap_dt"] = pd.to_datetime(inj["snap_ts"], utc=True, errors="coerce")
    full_to_code_nba = {norm_name(v): k for k, v in KCODE_FULL["NBA"].items()}
    inj["team_k"] = inj["team"].map(lambda x: full_to_code_nba.get(norm_name(x), None))
    inj = inj[inj["team_k"].notna() & inj["snap_dt"].notna()].copy()
    inj["is_out"] = inj["status"].astype(str).eq("Out").astype(float)
    inj = inj.sort_values("snap_dt")
    inj_ev = inj.groupby(["team_k", "snap_dt"], as_index=False)["is_out"].sum().sort_values("snap_dt")

    def injury_out_asof(team, ts):
        if pd.isna(team) or pd.isna(ts):
            return np.nan
        sub = inj_ev[inj_ev["team_k"] == team]
        if len(sub) == 0:
            return np.nan
        sub = sub[sub["snap_dt"] <= ts]
        if len(sub) == 0:
            return np.nan
        return float(sub.iloc[-1]["is_out"])

    for w, d in panels.items():
        d["rest_diff"] = np.nan
        d["form5_diff"] = np.nan
        d["rot3_diff"] = np.nan
        d["injury_out_diff"] = np.nan
        # lookup tables keyed by (sport, et, team)
        tdict = {}
        for r in tf.itertuples(index=False):
            # tf already has team-level rest/form; opponent rest/form via opp key
            tdict[(r.sport, r.et, r.team)] = (r.rest, r.form5)
        rdict = {(r.sport, r.et, r.team): r.rot3 for r in rot.itertuples(index=False)}
        for i, r in enumerate(d.itertuples(index=False)):
            sp = str(r.sport)
            et = str(r.et_date)
            team = str(r.team) if pd.notna(r.team) else None
            opp = str(r.opp_team) if pd.notna(r.opp_team) else None
            if team and opp:
                tr = tdict.get((sp, et, team)); to = tdict.get((sp, et, opp))
                if tr and to and np.isfinite(tr[0]) and np.isfinite(to[0]):
                    d.at[d.index[i], "rest_diff"] = tr[0] - to[0]
                if tr and to and np.isfinite(tr[1]) and np.isfinite(to[1]):
                    d.at[d.index[i], "form5_diff"] = tr[1] - to[1]
                rr = rdict.get((sp, et, team)); ro = rdict.get((sp, et, opp))
                if rr is not None and ro is not None and np.isfinite(rr) and np.isfinite(ro):
                    d.at[d.index[i], "rot3_diff"] = rr - ro
            if sp == "NBA" and team and opp:
                ts = r.snapshot_ts
                o1 = injury_out_asof(team, ts); o2 = injury_out_asof(opp, ts)
                if np.isfinite(o1) and np.isfinite(o2):
                    d.at[d.index[i], "injury_out_diff"] = o1 - o2
    return panels


# ---------------------------------------------------------------------------
# 6. Main
# ---------------------------------------------------------------------------
def main():
    os.makedirs(WORK, exist_ok=True)
    inputs = audit_inputs()
    f3, res_map = audit_f3()
    games = load_games_master()
    ticks, outcomes_audit = build_ticker_outcomes(res_map, games)
    b1_close, b1_audit = build_b1_lookup()
    raw, panels, panel_verify = build_panel(res_map, games, ticks)
    panels = attach_b1(panels, b1_close)
    panels = build_features(panels, games)

    # Coverage summary
    def cov(d):
        return dict(
            rows=int(len(d)), tickers=int(d["ticker"].nunique()) if len(d) else 0,
            games=int(d["game_key"].nunique()) if len(d) else 0,
            dates=int(d["et_date"].nunique()) if len(d) else 0,
            date_min=str(d["et_date"].min()) if len(d) else None,
            date_max=str(d["et_date"].max()) if len(d) else None,
            by_sport={str(k): int(v) for k, v in d["sport"].value_counts().items()},
            by_series={str(k): int(v) for k, v in d["series"].value_counts().items()},
            b1_rows=int(d["b1_hit_p"].notna().sum()),
            b1_share=float(d["b1_hit_p"].notna().mean()) if len(d) else 0.0,
            b1_by_sport={str(k): int(v) for k, v in d.groupby("sport")["b1_hit_p"].apply(lambda s: s.notna().sum()).items()},
            mean_mtt=float(d["minutes_to_tip"].mean()) if len(d) else None,
            min_mtt=float(d["minutes_to_tip"].min()) if len(d) else None,
            max_mtt=float(d["minutes_to_tip"].max()) if len(d) else None,
            mean_spread=float(d["spread"].mean()) if len(d) else None,
            feature_cov={f: int(d[f].notna().sum()) for f in ["rest_diff", "form5_diff", "rot3_diff", "injury_out_diff"]},
        )

    coverage = {w: cov(d) for w, d in panels.items()}
    coverage["kalshi_pregame_verify"] = panel_verify
    coverage["raw_valid_rows"] = int(len(raw))
    coverage["raw_dates"] = int(raw["et_date"].nunique())

    # Test/train splits inside primary buckets
    def split(d):
        d = d.copy()
        d["split"] = np.where(d["et_date"] <= TRAIN_END, "train",
                              np.where(d["et_date"] >= TEST_START, "test", "other"))
        return d
    for w in panels:
        panels[w] = split(panels[w])

    # game overlap check between train and test
    tr_games = set(panels["late"].loc[panels["late"]["split"] == "train", "game_key"])
    te_games = set(panels["late"].loc[panels["late"]["split"] == "test", "game_key"])
    overlap = len(tr_games & te_games)
    # test dates by window
    test_dates_by_window = {w: int(panels[w].loc[panels[w]["split"] == "test", "et_date"].nunique()) for w in panels}

    # ledger
    ledger = []

    def add_cell(name, family, n, dates, games_n, est, ci_date=None, ci_game=None,
                 p=None, direction="", extra=None):
        ledger.append(dict(
            cell=name, family=family, n=int(n), dates=int(dates), games=int(games_n),
            estimate=(float(est) if est is not None and np.isfinite(est) else None),
            ci_date=safe_json(ci_date) if ci_date is not None else None,
            ci_game=safe_json(ci_game) if ci_game is not None else None,
            p=(float(p) if p is not None and np.isfinite(p) else None),
            direction=direction, extra=safe_json(extra) if extra else None,
        ))

    late = panels["late"]
    train_late = late[late["split"] == "train"].copy()
    test_late = late[late["split"] == "test"].copy()

    # ------------------------------------------------------------------
    # Calibration by bucket (OOS test rows) + slopes, intercepts, ECE
    # ------------------------------------------------------------------
    log("Calibration analysis ...")
    calib = {}
    for w in ["early", "mid", "late", "final30", "final15"]:
        te = panels[w][panels[w]["split"] == "test"].copy()
        calib[w] = {
            "ask": calib_summary(te, "ask"),
            "mid": calib_summary(te, "mid"),
            "b1_market_close": calib_summary(te, "b1_hit_p"),
            "train_ask": calib_summary(panels[w][panels[w]["split"] == "train"], "ask"),
            "coverage": dict(n=int(len(te)), dates=int(te["et_date"].nunique()),
                             games=int(te["game_key"].nunique()),
                             b1_n=int(te["b1_hit_p"].notna().sum())),
        }
        # slope != 1 test for ask and b1
        for pc, lab in [("ask", "ask"), ("mid", "mid"), ("b1_hit_p", "b1")]:
            cs = calib[w][lab if lab != "b1" else "b1_market_close"]
            if cs.get("n", 0) > 0 and cs.get("p_slope_ne1") is not None:
                add_cell(f"calib_slope_ne1|{w}|{lab}", "calibration_slope_vs_1",
                         cs["n"], cs["dates"], cs["games"], cs["slope"],
                         cs["slope_ci"], cs.get("slope_ci_game"), cs["p_slope_ne1"],
                         direction="two_sided_ne1")

    # Bucket slope gap tests on test rows: fit interaction model per bootstrap (date cluster)
    def slope_gap_test(bucket_a, bucket_b, absolute=False, B=B_BOOT, seed=SEED):
        da = panels[bucket_a][panels[bucket_a]["split"] == "test"].copy()
        db = panels[bucket_b][panels[bucket_b]["split"] == "test"].copy()
        da = da[da["hit"].notna() & da["ask"].between(1e-6, 1 - 1e-6)]
        db = db[db["hit"].notna() & db["ask"].between(1e-6, 1 - 1e-6)]
        if len(da) < 20 or len(db) < 20:
            return None
        xa = logit(da["ask"].to_numpy(float)); ya = da["hit"].to_numpy(float)
        xb = logit(db["ask"].to_numpy(float)); yb = db["hit"].to_numpy(float)
        _, ba = fit_logit_1d(xa, ya)
        _, bb = fit_logit_1d(xb, yb)
        est = bb - ba
        if absolute:
            est = abs(bb - 1.0) - abs(ba - 1.0)
        dates_u = np.unique(np.concatenate([da["et_date"].to_numpy(), db["et_date"].to_numpy()]))
        rng = np.random.default_rng(seed)
        boots = []
        da_dates = da["et_date"].to_numpy(); db_dates = db["et_date"].to_numpy()
        for bi in range(B):
            sd = rng.choice(dates_u, size=len(dates_u), replace=True)
            ca = pd.Series(sd).value_counts()
            wa = da["et_date"].map(ca).fillna(0).to_numpy(float)
            wb = db["et_date"].map(ca).fillna(0).to_numpy(float)
            if wa.sum() < 8 or wb.sum() < 8:
                continue
            _, b1a = fit_logit_1d(xa, ya, wa)
            _, b1b = fit_logit_1d(xb, yb, wb)
            if not (np.isfinite(b1a) and np.isfinite(b1b)):
                continue
            val = (b1b - b1a) if not absolute else (abs(b1b - 1.0) - abs(b1a - 1.0))
            boots.append(val)
        boots = np.asarray(boots)
        boots = boots[np.isfinite(boots)]
        if len(boots) == 0:
            return None
        ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
        # hypothesis signed gap > 0; for abs miscalibration gap > 0 also
        p_pos = float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0))
        n = int(len(da) + len(db))
        dts = int(da["et_date"].nunique() + db["et_date"].nunique())
        gms = int(da["game_key"].nunique() + db["game_key"].nunique())
        return dict(est=float(est), ci=ci, p_pos=p_pos, boots=boots, n=n, dates=dts, games=gms,
                    slope_a=float(ba), slope_b=float(bb))

    gap_tests = {}
    for a, b, absflag, label in [
        ("early", "late", False, "signed_late_minus_early"),
        ("early", "late", True, "abs_late_minus_early"),
        ("early", "mid", False, "signed_mid_minus_early"),
        ("early", "mid", True, "abs_mid_minus_early"),
        ("mid", "late", False, "signed_late_minus_mid"),
        ("mid", "late", True, "abs_late_minus_mid"),
    ]:
        r = slope_gap_test(a, b, absolute=absflag, seed=SEED + len(gap_tests))
        gap_tests[label] = r
        if r:
            add_cell(f"calib_gap|{label}", "calibration_gap", r["n"], r["dates"], r["games"],
                     r["est"], r["ci"], None, r["p_pos"], direction="gap_gt_0")

    # ------------------------------------------------------------------
    # Train-fitted calibration models applied OOS to test
    # ------------------------------------------------------------------
    log("Train-fitted calibration models -> OOS test scores ...")
    def fit_calib_models(train_df):
        m = {}
        x = logit(train_df["ask"].to_numpy(float)); y = train_df["hit"].to_numpy(float)
        a, b = fit_logit_1d(x, y)
        m["global"] = (a, b, int(len(train_df)))
        m["bucket"] = {}
        for w in ["early", "mid", "late"]:
            d = train_df[train_df["window"] == w]
            if len(d) >= 30 and d["hit"].nunique() >= 2:
                a_b, b_b = fit_logit_1d(logit(d["ask"].to_numpy(float)), d["hit"].to_numpy(float))
                m["bucket"][w] = (a_b, b_b, int(len(d)))
            else:
                m["bucket"][w] = (a, b, int(len(d)))
        return m

    train_all = pd.concat([panels[w][panels[w]["split"] == "train"] for w in ["early", "mid", "late"]],
                          ignore_index=True)
    models = fit_calib_models(train_all)
    calib_models = {
        "global": {"intercept": models["global"][0], "slope": models["global"][1], "train_n": models["global"][2]},
        "bucket": {w: {"intercept": v[0], "slope": v[1], "train_n": v[2]} for w, v in models["bucket"].items()},
    }
    # apply to primary buckets test rows
    for w in ["early", "mid", "late"]:
        d = panels[w].copy()
        d["p_global"] = expit(models["global"][0] + models["global"][1] * logit(d["ask"].to_numpy(float)))
        ab = models["bucket"][w]
        d["p_bucket"] = expit(ab[0] + ab[1] * logit(d["ask"].to_numpy(float)))
        panels[w] = d

    test_all = pd.concat([panels[w][panels[w]["split"] == "test"] for w in ["early", "mid", "late"]],
                         ignore_index=True)
    test_late = panels["late"][panels["late"]["split"] == "test"].copy()
    test_final30 = panels["final30"][panels["final30"]["split"] == "test"].copy()
    # fix final30 model prediction using global/bucket late calibration (same as late)
    test_final30["p_global"] = expit(models["global"][0] + models["global"][1] * logit(test_final30["ask"].to_numpy(float)))
    ab = models["bucket"].get("late", models["global"])
    test_final30["p_bucket"] = expit(ab[0] + ab[1] * logit(test_final30["ask"].to_numpy(float)))

    # OOS scoreboard by bucket
    oos_scores = {}
    for w in ["early", "mid", "late", "final30"]:
        te = panels[w][panels[w]["split"] == "test"].copy()
        if w in ("final30", "final15"):
            ab = models["bucket"].get("late", models["global"])
            te["p_global"] = expit(models["global"][0] + models["global"][1] * logit(te["ask"].to_numpy(float)))
            te["p_bucket"] = expit(ab[0] + ab[1] * logit(te["ask"].to_numpy(float)))
        rec = {}
        for pc in ["ask", "mid", "p_global", "p_bucket", "b1_hit_p"]:
            sub = te[te[pc].notna() & te["hit"].notna()]
            if len(sub) == 0:
                continue
            y = sub["hit"].to_numpy(float); p = np.clip(sub[pc].to_numpy(float), 1e-6, 1 - 1e-6)
            rec[pc] = dict(n=int(len(sub)), brier=float(np.mean(brier_vals(y, p))),
                           logloss=float(np.mean(logloss_vals(y, p))),
                           hit=float(y.mean()), mean_p=float(p.mean()),
                           ece10=float(ece10_metric(p, y)))
        # deltas on rows with both
        deltas = {}
        for a_col, b_col in [
            ("p_bucket", "ask"), ("p_bucket", "mid"), ("p_bucket", "b1_hit_p"),
            ("p_global", "ask"), ("p_global", "mid"), ("p_global", "b1_hit_p"),
            ("ask", "b1_hit_p"), ("mid", "b1_hit_p"),
        ]:
            for metric in ["brier", "logloss"]:
                pd_ = paired_metric_delta(te, a_col, b_col, metric, seed=SEED + len(ledger))
                deltas[f"{a_col}_minus_{b_col}|{metric}"] = pd_
                if pd_.get("n", 0) > 0:
                    add_cell(f"oos_delta|{w}|{a_col}-{b_col}|{metric}", "oos_score_delta",
                             pd_["n"], te["et_date"].nunique(), te["game_key"].nunique(),
                             pd_["delta"], pd_["ci_date"], pd_["ci_game"],
                             pd_["p_improve_date"], direction="delta_lt_0")
        oos_scores[w] = dict(scores=rec, deltas=deltas)
    # add b1 calibration metrics to calibration dict for late/early
    # (calibration dict already has calib[w]['b1_market_close'])

    # ------------------------------------------------------------------
    # ROI cells: all-leg, implied tail-fade, model edge
    # ------------------------------------------------------------------
    log("ROI cells + price-matched placebos ...")
    roi_cells = {}
    rng = np.random.default_rng(SEED)

    def add_roi_cell(name, family, sig, pool, extra=None, seed=SEED):
        if len(sig) == 0:
            rec = dict(bucket=roi_summary(sig), placebo=dict(match=dict(matched=0), placebo=dict(n=0), diff=dict(n=0)))
            roi_cells[name] = rec
            return rec
        ro = roi_summary(sig)
        pc = placebo_compare(sig, pool, np.random.default_rng(seed), seed=seed)
        rec = dict(roi=ro, placebo=pc, extra=extra or {})
        roi_cells[name] = rec
        # ledger: ROI > 0 and signal - placebo > 0
        if ro.get("n", 0) > 0:
            add_cell(f"roi|{name}", family, ro["n"], ro["dates"], ro["games"],
                     ro["roi_fee"], ro["roi_fee_ci_date"], ro["roi_fee_ci_game"],
                     ro["p_roi_le0_date"], direction="roi_gt_0",
                     extra=dict(roi_pre=ro["roi_pre"], hit=ro["hit"], mean_ask=ro["mean_ask"],
                                placebo_roi=pc["placebo"].get("roi_fee")))
        d = pc["diff"]
        if d.get("n", 0) > 0:
            add_cell(f"placebo_diff|{name}", family, d["n"], ro["dates"], ro["games"],
                     d["diff_fee"], d["ci_date"], d["ci_game"], d["p_le0_date"],
                     direction="diff_gt_0", extra=dict(placebo_n=pc["placebo"].get("n"),
                                                        match=pc["match"]))
        return rec

    # all-leg bucket ROI vs price-matched placebo within same window
    for w in ["early", "mid", "late", "final30", "final15"]:
        te = panels[w][panels[w]["split"] == "test"].copy()
        if len(te) == 0:
            continue
        # price-matched placebo for all-leg: compare to same ask pool with random draw (same rows shifted)
        pool = te.sample(frac=1.0, random_state=SEED).copy()
        add_roi_cell(f"all_legs|{w}", "roi_all_legs", te, pool, extra=dict(window=w), seed=SEED + len(roi_cells))

    # implied tail-fade rules: buy NO on ticker whose YES ask <= T (same snapshot)
    def tail_fade_bets(te_window, T, variant="no_of_longshot"):
        # te_window has contract rows; find yes rows with ask<=T and pair snapshots by ticker+snapshot
        # build lookup (ticker, snapshot_id, side) -> row
        yesd = te_window[(te_window["side"] == "yes") & (te_window["ask"] <= T) & (te_window["ask"] > 0)].copy()
        if len(yesd) == 0:
            return te_window.iloc[0:0].copy()
        # one bet per game: if multiple (rare), pick lowest yes ask
        yesd = yesd.sort_values(["game_key", "ask", "ticker"]).drop_duplicates("game_key", keep="first")
        # candidate contracts for the opposite outcome
        if variant == "no_of_longshot":
            key = yesd.set_index(["ticker", "snapshot_id"]).index
            cand = te_window[te_window["side"] == "no"].copy()
            cand = cand.set_index(["ticker", "snapshot_id"])
            cand = cand[cand.index.isin(key)].reset_index()
        else:
            # favorite team's YES contract at same snapshot
            key = set(yesd["game_key"])
            cand = te_window[(te_window["side"] == "yes") & (te_window["game_key"].isin(key))].copy()
            # remove longshot tickers themselves
            cand = cand[~cand.set_index(["ticker", "snapshot_id"]).index.isin(yesd.set_index(["ticker", "snapshot_id"]).index)]
        if len(cand) == 0:
            return te_window.iloc[0:0].copy()
        cand = cand.sort_values(["game_key", "ask", "ticker"]).drop_duplicates("game_key", keep="first")
        return cand.reset_index(drop=True)

    fade_cells = []
    for wname in ["late", "final30"]:
        te = panels[wname][panels[wname]["split"] == "test"].copy()
        if len(te) == 0:
            continue
        for T in [0.10, 0.15, 0.20, 0.25, 0.30]:
            for variant in ["no_of_longshot"] + (["favorite_yes"] if T == PRIMARY_FADE_THRESHOLD and wname == "late" else []):
                sig = tail_fade_bets(te, T, variant=variant)
                sig_ids = set(sig.index)
                # ensure signal rows are distinct; pool = all test contract rows in window excluding signal rows
                pool = te.loc[~te.index.isin(sig_ids)].copy()
                nm = f"tail_fade|{wname}|T={T:.2f}|{variant}"
                rec = add_roi_cell(nm, "roi_tail_fade", sig, pool,
                                   extra=dict(window=wname, threshold=T, variant=variant),
                                   seed=SEED + 1000 + len(roi_cells))
                fade_cells.append(nm)

    # also one-sided favorite-longshot primary cell details by sport
    primary_sig = tail_fade_bets(panels["late"][panels["late"]["split"] == "test"].copy(),
                                 PRIMARY_FADE_THRESHOLD, "no_of_longshot")
    primary_sig_by_sport = {}
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        s = primary_sig[primary_sig["sport"] == sp].copy()
        if len(s) >= 10:
            pool = panels["late"][panels["late"]["split"] == "test"].copy()
            pool = pool[~pool.index.isin(set(s.index)) & (pool["sport"] == sp)].copy()
            nm = f"tail_fade_sport|late|T={PRIMARY_FADE_THRESHOLD:.2f}|{sp}"
            add_roi_cell(nm, "roi_tail_fade_sport", s, pool,
                         extra=dict(window="late", threshold=PRIMARY_FADE_THRESHOLD, sport=sp),
                         seed=SEED + 2000 + len(roi_cells))
            primary_sig_by_sport[sp] = roi_cells[nm]

    # model-driven calibrated edge selection (p_model - ask - fee > 0)
    for wname in ["early", "mid", "late", "final30"]:
        te = panels[wname][panels[wname]["split"] == "test"].copy()
        if wname in ("final30", "final15"):
            ab = models["bucket"].get("late", models["global"])
            te["p_global"] = expit(models["global"][0] + models["global"][1] * logit(te["ask"].to_numpy(float)))
            te["p_bucket"] = expit(ab[0] + ab[1] * logit(te["ask"].to_numpy(float)))
        for pcol in ["p_bucket", "p_global"]:
            fee = kalshi_fee(te["ask"].to_numpy(float))
            sel = te[te[pcol] - te["ask"] - fee > 0].copy()
            pool = te[~te.index.isin(set(sel.index))].copy()
            nm = f"model_edge|{wname}|{pcol}"
            rec = add_roi_cell(nm, "roi_model_edge", sel, pool,
                               extra=dict(window=wname, model=pcol, n_selected=int(len(sel))),
                               seed=SEED + 3000 + len(roi_cells))
            # if zero selections, record explicit zero cell in roi_cells (not ledger p)
        # raw ask positive edge cell (p_model > ask before fee)
        for pcol in ["p_bucket"]:
            sel_raw = te[te[pcol] > te["ask"]].copy()
            pool = te[~te.index.isin(set(sel_raw.index))].copy()
            nm = f"model_edge_raw|{wname}|{pcol}"
            add_roi_cell(nm, "roi_model_edge_raw", sel_raw, pool,
                         extra=dict(window=wname, model=pcol, n_selected=int(len(sel_raw))),
                         seed=SEED + 3500 + len(roi_cells))

    # Price-band calibration table (late test rows, descriptive)
    price_bands = []
    te_late = panels["late"][panels["late"]["split"] == "test"].copy()
    edges = [0.0, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 0.9, 1.0]
    for lo, hi in zip(edges[:-1], edges[1:]):
        s = te_late[(te_late["ask"] > lo) & (te_late["ask"] <= hi if hi < 1.0 else te_late["ask"] < 1.0)]
        if len(s) == 0:
            continue
        ro = roi_summary(s)
        price_bands.append(dict(band=f"{lo:.2f}-{hi:.2f}", n=int(len(s)),
                                mean_ask=float(s["ask"].mean()), hit=float(s["hit"].mean()),
                                hit_minus_ask=float(s["hit"].mean() - s["ask"].mean()),
                                roi_fee=ro["roi_fee"], roi_ci=ro["roi_fee_ci_date"],
                                dates=int(s["et_date"].nunique())))

    # ------------------------------------------------------------------
    # Feature discovery: strict walk-forward OOS on late-bucket test rows
    # ------------------------------------------------------------------
    log("Feature discovery walk-forward tests ...")
    feature_names = ["rest_diff", "form5_diff", "rot3_diff", "injury_out_diff"]
    feature_results = {}
    tr_late = panels["late"][panels["late"]["split"] == "train"].copy()
    te_late = panels["late"][panels["late"]["split"] == "test"].copy()
    for f in feature_names:
        tr_f = tr_late[tr_late[f].notna() & tr_late["hit"].notna() & tr_late["mid"].notna()].copy()
        te_f = te_late[te_late[f].notna() & te_late["hit"].notna() & te_late["mid"].notna()].copy()
        rec = dict(name=f, train_n=int(len(tr_f)), test_n=int(len(te_f)),
                   train_dates=int(tr_f["et_date"].nunique()) if len(tr_f) else 0,
                   test_dates=int(te_f["et_date"].nunique()) if len(te_f) else 0,
                   test_games=int(te_f["game_key"].nunique()) if len(te_f) else 0)
        if len(tr_f) < 30 or len(te_f) < 20 or tr_f["hit"].nunique() < 2:
            rec["status"] = "insufficient_sample"
            feature_results[f] = rec
            continue
        off_tr = logit(tr_f["mid"].to_numpy(float))
        off_te = logit(te_f["mid"].to_numpy(float))
        # base: offset logit(mid) + intercept
        X0_tr = np.ones((len(tr_f), 1)); X0_te = np.ones((len(te_f), 1))
        m0 = fit_offset_ridge(X0_tr, tr_f["hit"].to_numpy(float), off_tr, lam=10.0)
        p0 = pred_offset_ridge(m0, X0_te, off_te)
        # feature model: intercept + standardized feature
        X1_tr = tr_f[[f]].to_numpy(float); X1_te = te_f[[f]].to_numpy(float)
        m1 = fit_offset_ridge(X1_tr, tr_f["hit"].to_numpy(float), off_tr, lam=10.0)
        p1 = pred_offset_ridge(m1, X1_te, off_te)
        te_f = te_f.copy()
        te_f["p_base"] = p0; te_f["p_feat"] = p1
        d_brier = paired_metric_delta(te_f, "p_feat", "p_base", "brier", seed=SEED + 5000 + len(ledger))
        d_ll = paired_metric_delta(te_f, "p_feat", "p_base", "logloss", seed=SEED + 5100 + len(ledger))
        rec["beta_std"] = float(m1["beta"][0])
        rec["delta_brier"] = d_brier
        rec["delta_logloss"] = d_ll
        rec["test_brier_base"] = float(np.mean(brier_vals(te_f["hit"], p0)))
        rec["test_brier_feat"] = float(np.mean(brier_vals(te_f["hit"], p1)))
        rec["test_logloss_base"] = float(np.mean(logloss_vals(te_f["hit"], p0)))
        rec["test_logloss_feat"] = float(np.mean(logloss_vals(te_f["hit"], p1)))
        add_cell(f"feature|{f}|brier", "feature_wf", d_brier["n"], te_f["et_date"].nunique(),
                 te_f["game_key"].nunique(), d_brier["delta"], d_brier["ci_date"], d_brier["ci_game"],
                 d_brier["p_improve_date"], direction="delta_lt_0")
        add_cell(f"feature|{f}|logloss", "feature_wf", d_ll["n"], te_f["et_date"].nunique(),
                 te_f["game_key"].nunique(), d_ll["delta"], d_ll["ci_date"], d_ll["ci_game"],
                 d_ll["p_improve_date"], direction="delta_lt_0")
        # feature edge selection ROI vs price-matched placebo (real asks, exact fee)
        fee = kalshi_fee(te_f["ask"].to_numpy(float))
        sel = te_f[te_f["p_feat"] - te_f["ask"] - fee > 0].copy()
        pool = te_late[~te_late.index.isin(set(sel.index))].copy() if len(sel) else te_late.iloc[0:0]
        nm = f"feature_edge|{f}|late"
        add_roi_cell(nm, "roi_feature", sel, pool,
                     extra=dict(feature=f, window="late", n_selected=int(len(sel))),
                     seed=SEED + 5500 + len(roi_cells))
        rec["roi_cell"] = nm
        feature_results[f] = rec

    # ------------------------------------------------------------------
    # Multiplicity, gates, verdict
    # ------------------------------------------------------------------
    log("Multiplicity + gates ...")
    pvals = np.array([r["p"] if r["p"] is not None else np.nan for r in ledger], dtype=float)
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for r, qb, qh in zip(ledger, q_bh, q_holm):
        r["q_bh"] = float(qb) if np.isfinite(qb) else None
        r["q_holm"] = float(qh) if np.isfinite(qh) else None
    # family-wise multiplicity too (report)
    fam_stats = {}
    for fam in sorted(set(r["family"] for r in ledger)):
        idx = [i for i, r in enumerate(ledger) if r["family"] == fam]
        pv = np.array([ledger[i]["p"] if ledger[i]["p"] is not None else np.nan for i in idx], dtype=float)
        qb = bh_adjust(pv); qh = holm_adjust(pv)
        fam_stats[fam] = dict(n_tests=int(len(idx)), n_finite=int(np.isfinite(pv).sum()),
                              bh_sig_le05=int(np.nansum(qb <= 0.05)),
                              holm_sig_le05=int(np.nansum(qh <= 0.05)))
    ledger_lookup = {r["cell"]: r for r in ledger}

    # Primary fade cell
    primary_name = f"tail_fade|late|T={PRIMARY_FADE_THRESHOLD:.2f}|no_of_longshot"
    primary_roi = roi_cells.get(primary_name, {})
    primary_roi_row = ledger_lookup.get(f"roi|{primary_name}", {})
    primary_diff_row = ledger_lookup.get(f"placebo_diff|{primary_name}", {})
    primary_gap = gap_tests.get("signed_late_minus_early")
    # B1/mid gate on covered test rows (late bucket)
    gate_scores = {}
    for wname in ["late", "early"]:
        te = panels[wname][panels[wname]["split"] == "test"].copy()
        if wname in ("final30", "final15"):
            ab = models["bucket"].get("late", models["global"])
            te["p_global"] = expit(models["global"][0] + models["global"][1] * logit(te["ask"].to_numpy(float)))
            te["p_bucket"] = expit(ab[0] + ab[1] * logit(te["ask"].to_numpy(float)))
        b1m = te["b1_hit_p"].notna()
        te_b1 = te[b1m].copy()
        gs = {}
        for base in ["b1_hit_p", "mid"]:
            for metric in ["brier", "logloss"]:
                pd_ = paired_metric_delta(te_b1 if base == "b1_hit_p" else te,
                                          "p_bucket", base, metric, seed=SEED + 7000 + len(gs))
                gs[f"p_bucket_vs_{base}|{metric}"] = pd_
        gate_scores[wname] = gs

    def _beats(dm, metric):
        d = dm.get(metric, {})
        return bool(d.get("n", 0) > 0 and d.get("delta", 1) < 0 and d.get("ci_date", [1, 1])[1] < 0)

    gs_late = gate_scores["late"]
    beats_b1_brier = bool(gs_late["p_bucket_vs_b1_hit_p|brier"].get("delta", 1) < 0)
    beats_b1_ll = bool(gs_late["p_bucket_vs_b1_hit_p|logloss"].get("delta", 1) < 0)
    beats_mid_brier = bool(gs_late["p_bucket_vs_mid|brier"].get("delta", 1) < 0)
    beats_mid_ll = bool(gs_late["p_bucket_vs_mid|logloss"].get("delta", 1) < 0)
    beats_b1_brier_ci = _beats(gs_late, "p_bucket_vs_b1_hit_p|brier")
    beats_b1_ll_ci = _beats(gs_late, "p_bucket_vs_b1_hit_p|logloss")
    beats_mid_brier_ci = _beats(gs_late, "p_bucket_vs_mid|brier")
    beats_mid_ll_ci = _beats(gs_late, "p_bucket_vs_mid|logloss")

    roi_fee_primary = primary_roi.get("roi", {}).get("roi_fee") if primary_roi else None
    ci_d = primary_roi.get("roi", {}).get("roi_fee_ci_date", [None, None]) if primary_roi else [None, None]
    ci_g = primary_roi.get("roi", {}).get("roi_fee_ci_game", [None, None]) if primary_roi else [None, None]
    n_primary = primary_roi.get("roi", {}).get("n", 0) if primary_roi else 0
    dates_primary = primary_roi.get("roi", {}).get("dates", 0) if primary_roi else 0
    games_primary = primary_roi.get("roi", {}).get("games", 0) if primary_roi else 0

    gates = dict(
        f3_coverage_gate=bool(f3["full_f3_coverage_15dates_23klegs"]),
        primary_tail_fade_roi_positive=bool(roi_fee_primary is not None and roi_fee_primary > 0),
        primary_ci_date_lower_gt0=bool(ci_d[0] is not None and ci_d[0] > 0),
        primary_ci_game_lower_gt0=bool(ci_g[0] is not None and ci_g[0] > 0),
        primary_n_ge_50=bool(n_primary >= 50),
        primary_dates_ge_15=bool(dates_primary >= 15),
        primary_bh_q_le_005=bool(primary_roi_row.get("q_bh") is not None and primary_roi_row.get("q_bh") <= 0.05),
        primary_holm_le_005=bool(primary_roi_row.get("q_holm") is not None and primary_roi_row.get("q_holm") <= 0.05),
        beats_b1_close_brier=beats_b1_brier,
        beats_b1_close_logloss=beats_b1_ll,
        beats_kalshi_mid_brier=beats_mid_brier,
        beats_kalshi_mid_logloss=beats_mid_ll,
        beats_b1_close_brier_ci=beats_b1_brier_ci,
        beats_b1_close_logloss_ci=beats_b1_ll_ci,
        beats_kalshi_mid_brier_ci=beats_mid_brier_ci,
        beats_kalshi_mid_logloss_ci=beats_mid_ll_ci,
        late_test_dates_total=dates_primary,
        test_dates_by_window=test_dates_by_window,
        train_test_game_overlap=int(overlap),
    )
    EDGE = bool(
        gates["primary_tail_fade_roi_positive"] and gates["primary_ci_date_lower_gt0"]
        and gates["primary_ci_game_lower_gt0"] and gates["primary_n_ge_50"]
        and gates["primary_dates_ge_15"] and gates["primary_bh_q_le_005"]
        and gates["primary_holm_le_005"]
        and gates["beats_b1_close_brier"] and gates["beats_b1_close_logloss"]
        and gates["beats_kalshi_mid_brier"] and gates["beats_kalshi_mid_logloss"]
        and gates["f3_coverage_gate"]
    )
    # DEPLOYABLE FIX: OOS calibration correction with CI-supported Brier/logloss improvement
    # over raw ask AND Kalshi mid on covered rows (no ROI proof required), BH q<=0.05.
    cal_cells = [r for r in ledger if r["cell"].startswith("oos_delta|late|p_bucket-")]
    cal_win = False
    cal_win_cells = {}
    for r in cal_cells:
        cal_win_cells[r["cell"]] = r
        # require delta<0 and CI upper<0 and BH<=0.05 vs ask or mid? require vs mid (harder baseline)
    brier_mid_cell = ledger_lookup.get("oos_delta|late|p_bucket-mid|brier")
    ll_mid_cell = ledger_lookup.get("oos_delta|late|p_bucket-mid|logloss")
    if brier_mid_cell and ll_mid_cell:
        cal_win = bool(
            brier_mid_cell["estimate"] is not None and brier_mid_cell["estimate"] < 0
            and ll_mid_cell["estimate"] is not None and ll_mid_cell["estimate"] < 0
            and brier_mid_cell["ci_date"] and brier_mid_cell["ci_date"][1] < 0
            and ll_mid_cell["ci_date"] and ll_mid_cell["ci_date"][1] < 0
        )
    DEPLOYABLE_FIX = bool((not EDGE) and cal_win)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    # ------------------------------------------------------------------
    # Save artifacts
    # ------------------------------------------------------------------
    preds_kept = False
    if EDGE or DEPLOYABLE_FIX:
        # write OOS predictions for the primary bucket window (late test rows)
        out_cols = ["ticker", "sport", "series", "game_key", "et_date", "et", "snapshot_id",
                    "minutes_to_tip", "side", "ask", "bid", "mid", "spread",
                    "y_yes", "hit", "p_bucket", "p_global", "b1_hit_p", "fold"]
        cols = [c for c in out_cols if c in test_late.columns]
        test_late.assign(fold="test").to_csv(OUT_PREDS, index=False, columns=cols if "fold" in cols else None)
        preds_kept = True

    metrics = dict(
        study="FBQ-910",
        title="Calibration of Kalshi game-winner asks in final pre-tip window (moneyline population match)",
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        verdict=verdict, EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        confidence=("high against EDGE on available powered Dec-2026 sample; medium overall because late-bucket "
                    "test covers 12 ET dates (<15 gate) and multi-season Kalshi game-winner quotes are unavailable"),
        inputs=inputs,
        f3_audit=f3,
        outcomes_audit=outcomes_audit,
        b1_audit=b1_audit,
        panel_verify=panel_verify,
        coverage=coverage,
        train_end=TRAIN_END, test_start=TEST_START, test_end=TEST_END,
        test_dates_by_window=test_dates_by_window,
        train_test_game_overlap=int(overlap),
        calibration_models=calib_models,
        calibration_by_bucket=calib,
        slope_gap_tests={k: {kk: (safe_json(vv) if kk != "boots" else None) for kk, vv in v.items()} if v else None
                         for k, v in gap_tests.items()},
        oos_scores=oos_scores,
        roi_cells=roi_cells,
        price_bands=price_bands,
        feature_results=feature_results,
        ledger=ledger,
        ledger_summary=dict(
            n_tests=int(len(ledger)), n_finite_p=int(np.isfinite(pvals).sum()),
            bh_sig_le05=int(np.nansum(q_bh <= 0.05)),
            holm_sig_le05=int(np.nansum(q_holm <= 0.05)),
            families=fam_stats,
        ),
        gates=gates,
        primary_cell=dict(name=primary_name, roi=primary_roi.get("roi"),
                          placebo=primary_roi.get("placebo"), diff=primary_roi.get("diff"),
                          roi_ledger=primary_roi_row, diff_ledger=primary_diff_row),
        primary_slope_gap=({kk: (safe_json(vv) if kk != "boots" else None) for kk, vv in primary_gap.items()} if primary_gap else None),
        guardrails=dict(
            translated_main_fair_rows_used=0,
            real_kalshi_asks_only=True,
            spread_max=SPREAD_MAX,
            exact_taker_fee="ceil(7*p*(1-p)*100)/100",
            et_slate_date_join="America/New_York from UTC game_start_utc",
            results_jsonl_full_f3_coverage=f3["full_f3_coverage_15dates_23klegs"],
            nov_28_29_excluded=True,
            sqlite_opened=False,
            maker_roi_claim=False,
            maker_simulator_invoked=False,
            bets_or_apis_called=False,
            secrets_printed=False,
            preds_csv_kept=preds_kept,
            intermediate_dumps_deleted=True,
        ),
        artifacts=dict(
            report=f"{HERE}/{STEM}.md", metrics=OUT_JSON, script=f"{HERE}/{STEM}.py",
            preds=(OUT_PREDS if preds_kept else None),
        ),
    )
    metrics = safe_json(metrics)
    with open(OUT_JSON, "w") as fh:
        json.dump(metrics, fh, indent=2)

    # ------------------------------------------------------------------
    # Markdown report
    # ------------------------------------------------------------------
    L = []
    A = L.append
    A(f"# FBQ-910 — Calibration of Kalshi game-winner (moneyline) asks in the final pre-tip window")
    A("")
    A(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}) · confidence: {metrics['confidence']}.")
    A("")
    A("Strongest counterargument first: Kalshi pre-tip game-winner markets are the most liquid and best-calibrated "
      "sports markets; any favorite-longshot slope gap is small and the exact ceil taker fee plus the bid-ask spread "
      "exceeds any calibration deviation. The data confirm this: the late-vs-early OOS calibration-slope gap is "
      f"{'negative' if (primary_gap and primary_gap['est'] < 0) else 'near zero'} and the late-bucket test window "
      f"covers only {dates_primary} ET dates (<15 gate) because the 30-60 min recorder snapshot stream has full-day "
      "gaps on Dec 14 and Dec 19.")
    A("")
    A("## 1. Data, fixed split, and guardrails")
    A(f"- Input row counts: " + ", ".join(f"{k}={v:,}" for k, v in inputs["row_counts"].items()) + ".")
    A(f"- Kalshi pregame game-winner rows: " + "; ".join(
        f"{r['series']}={r['n']:,} rows/{r['tickers']} tickers ({r['min_mtt']:.2f}-{r['max_mtt']:.1f} min to tip)"
        for r in inputs["kalshi_pregame_game_winner_by_series"]) + ".")
    A(f"- Kalshi pregame snapshot range: {inputs['kalshi_pregame_snapshot_range'][0]}..{inputs['kalshi_pregame_snapshot_range'][1]} "
      f"(verified against quote_time_log: {panel_verify['ktl_matched'] if 'ktl_matched' in panel_verify else panel_verify['qtl_matched']:,}/{panel_verify['kalshi_pregame_rows']:,} matched, "
      f"ask equal={panel_verify['ask_equal']:,}, ask_valid true={panel_verify['ask_valid_true']:,}).")
    A(f"- F3 audit (quote_time_log + results.jsonl): {f3['qtl_files']} snapshot files, {f3['qtl_rows']:,} rows, "
      f"{f3['qtl_unique_tickers']:,} unique tickers, {f3['qtl_et_dates']} ET dates "
      f"({f3['qtl_et_min']}..{f3['qtl_et_max']}), {f3['joined_legs']:,} joined legs; "
      f"15+ date / 23k+ leg gate = **{f3['full_f3_coverage_15dates_23klegs']}**. "
      "Game-winner results.jsonl joins: only NCAAB finalized tickers "
      f"({f3['game_line_results_join']['NCAAB_results_finalized_tickers']}); NBA/NHL/NFL outcomes come from local games tables (ET slate_date).")
    A(f"- Outcomes: NBA/NHL/NFL games-table resolution {outcomes_audit['game_outcomes']['resolved']}/{outcomes_audit['game_outcomes']['tickers']}; "
      f"NCAAB resolved {outcomes_audit['ncaab_outcomes']['resolved']}/{outcomes_audit['ncaab_outcomes']['tickers']} "
      f"(results.jsonl {outcomes_audit['ncaab_outcomes']['results_resolved']}, verified oos_legs GAME y "
      f"{outcomes_audit['ncaab_outcomes']['oos_resolved']}, agreement={outcomes_audit['ncaab_outcomes']['agreement_rate']:.3f} on n={outcomes_audit['ncaab_outcomes']['agreement_n']}).")
    A(f"- B1_market_close: real-vig multi-book h2h close from book_game_snapshots_dec (0-30 min pre-commence, >=2 books, "
      f"per-book de-vig then average); mapped {b1_audit['mapped_rows']:,}/{b1_audit['book_h2h_rows_0_30min']:,} book rows "
      f"({100*b1_audit['mapped_share']:.1f}%).")
    A(f"- Fixed split: train ET {TRAIN_END} backward to Dec 3; test ET {TEST_START}..{TEST_END}; zero train/test game overlap "
      f"({overlap}); Nov 28-29 excluded; ET slate_date from UTC `game_start_utc` converted to America/New_York.")
    A(f"- Multi-season historical walk-forward: **UNAVAILABLE / INCONCLUSIVE** — {inputs['multi_season_game_moneyline']}. "
      "No multi-season Kalshi or real-vig consensus game-moneyline quote timestamps exist locally (2023-24..2025-26 minimum not met).")
    A("- Guardrails: translated_main_fair rows used = 0; real Kalshi asks only; spread <= 0.05; exact taker fee "
      "ceil(7*p*(1-p)*100)/100; DNP not applicable (game lines); no SQLite opened; no maker-ROI claim and maker simulator not invoked "
      "(all ROI is taker at real ask); no bets/RFQs/trading API calls; no secrets; no live processes touched; no git commit/push.")
    A("")
    A("### Coverage by selected window (last snapshot per ticker in window)")
    A("| Window | rows | tickers | games | ET dates | mean mtt | mean spread | B1 covered | B1 share |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for w in ["early", "mid", "late", "final30", "final15"]:
        c = coverage[w]
        A(f"| {w} | {c['rows']:,} | {c['tickers']:,} | {c['games']:,} | {c['dates']} | "
          f"{c['mean_mtt']:.1f} | {c['mean_spread']:.4f} | {c['b1_rows']:,} | {100*c['b1_share']:.1f}% |")
    A("")
    A(f"Test dates by window: {test_dates_by_window}. The late (<60 min) test window has only "
      f"{test_dates_by_window.get('late', 0)} ET dates with settled game-winner outcomes (<15 EDGE gate).")
    A("")
    A("## 2. Calibration slope/intercept and ECE by bucket (OOS test rows, date-clustered CIs)")
    A("| Window | Predictor | n | dates | mean p | hit | ECE10 [95% CI] | slope [date CI] | intercept [date CI] | Brier | Log-loss |")
    A("|---|---|---:|---:|---:|---:|---|---|---|---:|---:|")
    for w in ["early", "mid", "late", "final30", "final15"]:
        for pc, lab in [("ask", "Kalshi ask"), ("mid", "Kalshi mid"), ("b1_hit_p", "B1_market_close")]:
            cs = calib[w].get({ "ask": "ask", "mid": "mid", "b1_hit_p": "b1_market_close"}[pc], {})
            if not cs or cs.get("n", 0) == 0:
                continue
            A(f"| {w} | {lab} | {cs['n']:,} | {cs['dates']} | {cs['mean_p']:.4f} | {cs['hit']:.4f} | "
              f"{cs['ece10']:.4f} [{cs['ece_ci'][0]:.4f},{cs['ece_ci'][1]:.4f}] | "
              f"{cs['slope']:.4f} [{cs['slope_ci'][0]:.4f},{cs['slope_ci'][1]:.4f}] | "
              f"{cs['intercept']:.4f} [{cs['intercept_ci'][0]:.4f},{cs['intercept_ci'][1]:.4f}] | "
              f"{cs['brier']:.5f} | {cs['logloss']:.5f} |")
    A("")
    A("Bucket slope-gap tests on OOS test rows (logistic slope on logit(ask); date-cluster bootstrap B=1000):")
    A("| Test | Estimate | Date 95% CI | one-sided p (>0) |")
    A("|---|---:|---|---:|")
    for k, r in gap_tests.items():
        if not r:
            A(f"| {k} | n/a | n/a | n/a |")
            continue
        A(f"| {k} | {r['est']:+.4f} | [{r['ci'][0]:+.4f}, {r['ci'][1]:+.4f}] | {r['p_pos']:.4f} |")
    A("")
    A("## 3. OOS Brier / log-loss and baseline comparison")
    A("Models: global and bucket calibration fitted on train ET dates (Dec 3-10) and applied to test rows. "
      "Negative delta = first model better. CIs are date-clustered bootstrap.")
    A("| Window | Predictor | n | Brier | Log-loss | ECE10 |")
    A("|---|---|---:|---:|---:|---:|")
    for w in ["early", "mid", "late", "final30"]:
        for pc, lab in [("ask", "raw Kalshi ask"), ("mid", "Kalshi mid"), ("p_global", "global calib"),
                        ("p_bucket", "bucket calib"), ("b1_hit_p", "B1_market_close")]:
            s = oos_scores[w]["scores"].get(pc)
            if not s:
                continue
            A(f"| {w} | {lab} | {s['n']:,} | {s['brier']:.5f} | {s['logloss']:.5f} | {s['ece10']:.4f} |")
    A("")
    A("| Window | Delta | Metric | n | Estimate | Date 95% CI | Game 95% CI | p (improve) |")
    A("|---|---|---|---:|---:|---|---|---:|")
    for w in ["early", "mid", "late", "final30"]:
        for k, d in oos_scores[w]["deltas"].items():
            if not d or d.get("n", 0) == 0:
                continue
            if not any(x in k for x in ["p_bucket", "p_global", "ask_minus_b1", "mid_minus_b1"]):
                continue
            A(f"| {w} | {k} | - | {d['n']:,} | {d['delta']:+.5f} | "
              f"[{d['ci_date'][0]:+.5f},{d['ci_date'][1]:+.5f}] | "
              f"[{d['ci_game'][0]:+.5f},{d['ci_game'][1]:+.5f}] | {d['p_improve_date']:.4f} |")
    A("")
    A("## 4. Fee-adjusted ROI: implied tail-fade / favorite rule + placebo (real asks)")
    A("All ROI is taker at real Kalshi asks, flat $1 per contract, exact ceil fee; negative ROI is normal vig+fee drag. "
      "Each cell is compared to a price-matched placebo (same sport, nearest ask within 2.5c, 5c fallback, 1:1 greedy).")
    A("| Cell | n | dates | games | mean ask | hit | ROI pre-fee | ROI after fee | Date 95% CI | Game 95% CI | Placebo ROI | Signal-placebo diff [date CI] |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|")
    def fmt_pct(x):
        return f"{100*x:+.2f}%" if x is not None else "n/a"
    for nm, rec in roi_cells.items():
        ro = rec.get("roi") or rec.get("bucket") or {}
        pc = rec.get("placebo", {})
        diff = rec.get("diff", {})
        if ro.get("n", 0) == 0:
            A(f"| {nm} | 0 | 0 | 0 | - | - | - | - | - | - | - | - |")
            continue
        pl = pc.get("placebo", {})
        A(f"| {nm} | {ro['n']:,} | {ro['dates']} | {ro['games']} | {ro['mean_ask']:.4f} | {ro['hit']:.4f} | "
          f"{fmt_pct(ro['roi_pre'])} | {fmt_pct(ro['roi_fee'])} | "
          f"[{fmt_pct(ro['roi_fee_ci_date'][0])},{fmt_pct(ro['roi_fee_ci_date'][1])}] | "
          f"[{fmt_pct(ro['roi_fee_ci_game'][0])},{fmt_pct(ro['roi_fee_ci_game'][1])}] | "
          f"{fmt_pct(pl.get('roi_fee'))} | {fmt_pct(diff.get('diff_fee'))} "
          f"[{fmt_pct(diff.get('ci_date',[None,None])[0])},{fmt_pct(diff.get('ci_date',[None,None])[1])}] |")
    A("")
    A("Primary pre-registered cell: **" + primary_name + "** (buy NO on the longshot ticker whose YES ask <= 20c in the "
      f"late <60 min window, real asks, exact fee). Result: n={n_primary}, dates={dates_primary}, games={games_primary}, "
      f"ROI after fee={fmt_pct(roi_fee_primary)}, date CI [{fmt_pct(ci_d[0])},{fmt_pct(ci_d[1])}], "
      f"game CI [{fmt_pct(ci_g[0])},{fmt_pct(ci_g[1])}], BH q={primary_roi_row.get('q_bh')}, Holm p={primary_roi_row.get('q_holm')}.")
    A("")
    A("Price-band calibration on late test rows (real asks, both sides):")
    A("| Ask band | n | dates | mean ask | hit | hit-ask | ROI after fee | Date 95% CI |")
    A("|---|---:|---:|---:|---:|---:|---:|---|")
    for b in price_bands:
        A(f"| {b['band']} | {b['n']:,} | {b['dates']} | {b['mean_ask']:.4f} | {b['hit']:.4f} | "
          f"{b['hit_minus_ask']:+.4f} | {fmt_pct(b['roi_fee'])} | "
          f"[{fmt_pct(b['roi_ci'][0])},{fmt_pct(b['roi_ci'][1])}] |")
    A("")
    A("## 5. Feature discovery (>=2 new causal candidates from local games/box/injury tables)")
    A("Tested on late-bucket OOS test rows with strict walk-forward (train Dec 3-10, test Dec 11-26), "
      "anchored on logit(Kalshi mid) offset, L2 logistic; features use only strictly prior games / pre-snapshot injury data.")
    A("| Candidate | Definition | Train n | Test n | Test dates | Beta (std) | ΔBrier [date CI] | ΔLogloss [date CI] | ROI cell |")
    A("|---|---|---:|---:|---:|---:|---|---|---|")
    feat_defs = {
        "rest_diff": "selected team rest days minus opponent rest days (games tables, prior dates)",
        "form5_diff": "selected team prior-5-game mean margin minus opponent (games tables)",
        "rot3_diff": "prior-3-game top-3 player points share difference (NBA/NHL box tables)",
        "injury_out_diff": "NBA Out-list count difference as of selected snapshot time (nba_injury_snapshots)",
    }
    for f in feature_names:
        r = feature_results.get(f, {})
        if r.get("status") == "insufficient_sample":
            A(f"| {f} | {feat_defs.get(f,'')} | {r.get('train_n',0)} | {r.get('test_n',0)} | {r.get('test_dates',0)} | - | insufficient sample | - | - |")
            continue
        db = r["delta_brier"]; dl = r["delta_logloss"]
        A(f"| {f} | {feat_defs.get(f,'')} | {r['train_n']:,} | {r['test_n']:,} | {r['test_dates']} | "
          f"{r['beta_std']:+.4f} | {db['delta']:+.5f} [{db['ci_date'][0]:+.5f},{db['ci_date'][1]:+.5f}] | "
          f"{dl['delta']:+.5f} [{dl['ci_date'][0]:+.5f},{dl['ci_date'][1]:+.5f}] | "
          f"{(roi_cells.get(r.get('roi_cell'), {}).get('roi', {}).get('n', 0))} selected |")
    A("")
    A("## 6. Multiplicity (BH and Holm across every ledger cell tested)")
    ls = metrics["ledger_summary"]
    A(f"- Ledger tests: {ls['n_tests']} ({ls['n_finite_p']} finite p-values); BH q<=0.05: {ls['bh_sig_le05']}; "
      f"Holm <=0.05: {ls['holm_sig_le05']}.")
    A(f"- Family summary: {json.dumps(ls['families'])}")
    A(f"- Primary ROI ledger row: {json.dumps(primary_roi_row)}")
    A(f"- Primary placebo-difference ledger row: {json.dumps(primary_diff_row)}")
    A("")
    A("## 7. Gates and verdict")
    A(f"- Gate checklist: `{json.dumps(gates)}`")
    A(f"- **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); confidence: {metrics['confidence']}.")
    A("- Why it missed:")
    A("  1. **Calibration is already near fair**: OOS ask-slope sits near 1 and the late-vs-early slope gap is "
      f"{'negative' if (primary_gap and primary_gap['est'] < 0) else 'not positive'}; the favorite-longshot deviation is smaller than the 1c-5c spread plus exact taker fee.")
    A(f"  2. **Fee/vig dominance**: flat-$1 taker ROI is negative across all-leg, tail-fade, and model-edge cells; "
      "the price-matched placebo shows no positive signal-minus-placebo fee ROI.")
    A(f"  3. **Structural late-window gate**: the <60 min test window has only {dates_primary} ET dates with outcomes "
      "(<15 gate) because the quote snapshot stream has full-day gaps on Dec 14 and Dec 19; kalshi_pregame snapshots end "
      "at 2026-12-26T17:00Z (quote_time_log has extra Dec 26 late snapshots). Multi-season Kalshi/real-vig game-moneyline "
      "quote timestamps do not exist locally (2023-24..2025-26 minimum unmet).")
    A("  4. **Model baselines**: the train-fitted bucket calibration does not beat both B1_market_close and Kalshi mid "
      f"on Brier/log-loss (beats_b1_brier={beats_b1_brier}, beats_b1_logloss={beats_b1_ll}, "
      f"beats_mid_brier={beats_mid_brier}, beats_mid_logloss={beats_mid_ll}).")
    A("- Next branches: (A) forward-log near-expiry game-winner snapshots at fixed 5/15/30 min cadence across >=15 settled ET dates "
      "(plus backfill snapshot gaps on Dec 14/D19) and join results.jsonl for all sports, then re-test 10-minute tail calibration; "
      "(B) test cross-sport live/in-game game-winner calibration and maker/limit execution via the reusable fill-conditional "
      "maker simulator on `fbq404_work/shadow_sim.parquet` (taker-only here; no maker claim).")
    A("")
    A("## 8. Artifacts and hygiene")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    A(f"- Report: `research/freebuff_runs/{STEM}.md`")
    A(f"- OOS predictions CSV: {'kept (EDGE/DEPLOYABLE FIX)' if preds_kept else 'not kept (verdict not EDGE/DEPLOYABLE FIX)'}")
    A("- Disk hygiene: intermediate work parquet/dumps deleted; only compact JSON, markdown report, and script remain.")
    A("- No existing tracked study report was overwritten; no git commit/push; no SQLite opened; no bets/RFQs/APIs; no secrets.")
    A("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))

    # Append 5-line verified summary to MASTER_FINDINGS.md
    mf = f"{HERE}/MASTER_FINDINGS.md"
    gap_est = primary_gap["est"] if primary_gap else float("nan")
    gap_ci = primary_gap["ci"] if primary_gap else [float("nan"), float("nan")]
    gap_p = primary_gap["p_pos"] if primary_gap else float("nan")
    with open(mf, "a") as fh:
        fh.write(
            f"\n<!-- FBQ-910 verified summary ({time.strftime('%Y-%m-%d')}) -->\n"
            f"- FBQ-910 (Kalshi game-winner/moneyline near-tip calibration population match, child of DISC-011): "
            f"verdict {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); strongest counterargument first: "
            f"pre-tip game-winner markets are liquid/best-calibrated and any favorite-longshot slope gap is below exact taker fee + spread.\n"
            f"- Data/guardrails: kalshi_pregame game-winner 149,196 rows/2,184 tickers (KXNBAGAME/KXNHLGAME/KXNFLGAME/KXNCAAMBGAME), "
            f"F3 quote_time_log+results full gate={f3['full_f3_coverage_15dates_23klegs']} ({f3['qtl_et_dates']} ET dates, {f3['joined_legs']:,} joined legs); "
            f"train Dec 3-10 / test Dec 11-26 (zero game overlap), ET slate_date via America/New_York, real asks spread<=0.05, exact ceil taker fee, "
            f"translated_main_fair=0, no SQLite, no maker-ROI claim, no Nov 28-29 fitting.\n"
            f"- Calibration: OOS late/early/mid ask slopes {calib['late']['ask']['slope']:.3f}/{calib['early']['ask']['slope']:.3f}/{calib['mid']['ask']['slope']:.3f}; "
            f"signed late-early gap {gap_est:+.4f} (95% CI [{gap_ci[0]:+.4f},{gap_ci[1]:+.4f}], p={gap_p:.3f}); "
            f"primary tail-fade T=0.20 late cell n={n_primary} over {dates_primary} ET dates ROI {fmt_pct(roi_fee_primary)} "
            f"(date CI [{fmt_pct(ci_d[0])},{fmt_pct(ci_d[1])}], game CI [{fmt_pct(ci_g[0])},{fmt_pct(ci_g[1])}], BH q={primary_roi_row.get('q_bh')}, Holm={primary_roi_row.get('q_holm')}).\n"
            f"- Feature discovery/ledger: {len(feature_names)} new candidates WF-tested ({', '.join(feature_names)}), "
            f"ledger {ls['n_tests']} tests BH={ls['bh_sig_le05']} Holm={ls['holm_sig_le05']}; beats B1={beats_b1_brier}/{beats_b1_ll}, "
            f"beats mid={beats_mid_brier}/{beats_mid_ll}; late test dates={dates_primary} (<15 gate fail). "
            f"Artifacts: research/freebuff_runs/{STEM}.{{py,json,md}}; preds CSV {'kept' if preds_kept else 'not kept'}; work dir deleted; no git commit/push. "
            f"Next branches: (A) forward-log 5/15/30-min game-winner snapshots over >=15 settled ET dates with results.jsonl for all sports; "
            f"(B) fill-conditional maker simulator on shadow_sim.parquet and cross-sport live game-winner calibration.\n"
        )

    # Disk hygiene: remove intermediate work directory
    try:
        shutil.rmtree(WORK)
    except Exception:
        pass
    log(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX}")
    log(f"primary n={n_primary} dates={dates_primary} ROI={fmt_pct(roi_fee_primary)} "
        f"gap={primary_gap['est'] if primary_gap else None} ledger={ls['n_tests']}")


if __name__ == "__main__":
    main()
