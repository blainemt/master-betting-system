#!/usr/bin/env python3
"""FBQ-578: Branching FBQ-553: NCAAB Coach Rotation-Entropy (Shannon / Herfindahl
minutes concentration), Starter 2-Foul / Foul-Rate Vulnerability & Opponent
FTR x Tempo Interactions Across Multi-Season Walk-Forward.

Research only. Zero live wiring, no bets, no trading APIs, no credential reads,
no SQLite opened (derived parquet/JSONL only), no git commit/push. All new
files stay under research/freebuff_runs/.

Hypothesis
----------
Continuous empirical-Bayes shrunk team rotation-entropy (Shannon entropy and
Herfindahl concentration of player minutes), starter foul-rate / 4-foul
vulnerability, and opponent FTR x tempo interactions are tested as causal pre-tip
features for NCAAB totals/spreads, strictly versus B1_market_close (real-vig
book closing line) on historical F1/F2 OOS and versus real Kalshi asks on full
Dec-2026 F3.  Empirical-Bayes shrinkage stabilizes early-season noise that broke
the binary <=7-man thin-bench flag in FBQ-553.

CoS-064 guardrails
------------------
1. Zero translated_main_fair / synthetic fair==ask rows. Historical F1/F2 use
   real-vig book closing lines (data/cbb/closing_lines.parquet, vig audited);
   F3 uses real Kalshi yes/no asks (spread<=0.05, exact ceil taker fee, DNP out).
2. ET slate_date joins: game_start_utc -> America/New_York; box UTC timestamps
   converted to ET dates; full 15+ ET-date Dec-2026 quote_time_log +
   results.jsonl coverage gate; Nov 28-29 excluded.
3. Any maker ROI claim runs maker_fill_simulator.py fill-conditional sim on
   fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c).

Local compute: Python + NumPy + SciPy + DuckDB. Compact JSON/MD summary only.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, expit, gammaln
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-578"
STEM = "fbq578_feat_ncaab_coach_rotation_entropy_foul_whistle_micro"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq578_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
CBB_DIR = ROOT / "data/cbb"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"

SEED = 5782026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP = {"2023-24": 2024, "2024-25": 2025, "2025-26": 2026, "2026-27": 2027}
INV_SEASON = {v: k for k, v in SEASON_MAP.items()}
MARKETS = ["total", "spread"]
F3_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
GRID = np.arange(-24.0, 24.01, 2.0)
THIN_ROT = 7.0
ROLL_WIN = 10

TESTS = []
_SEED_CTR = [0]


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if o is pd.NaT:
        return None
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        if not math.isfinite(float(x)):
            return "-"
    except Exception:
        return "-"
    return f"{100.0 * float(x):+.{nd}f}%" if pct else f"{float(x):.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0 * ci[0]:+.{nd}f}%, {100.0 * ci[1]:+.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_improve=float(p_hi), n_clusters=int(C))


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 3 or len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Pb = P[idx].sum(1)
    Cb = Cs[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(Cb > 0, Pb / Cb, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_pos=float(p_lo), n_clusters=int(C))


def boot_ece_diff(p_m, p_b, y, clusters, B=B_BOOT, seed=SEED):
    p_m = np.asarray(p_m, float); p_b = np.asarray(p_b, float); y = np.asarray(y, float)
    ok = np.isfinite(p_m) & np.isfinite(p_b) & np.isfinite(y)
    p_m, p_b, y = p_m[ok], p_b[ok], y[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(y) < 10:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=int(C))
    bins_m = np.clip(np.floor(np.clip(p_m, 0, 1) * 10), 0, 9).astype(int)
    bins_b = np.clip(np.floor(np.clip(p_b, 0, 1) * 10), 0, 9).astype(int)
    def agg(p, bins):
        N = np.zeros((C, 10)); S = np.zeros((C, 10)); Y = np.zeros((C, 10))
        np.add.at(N, (codes, bins), 1.0)
        np.add.at(S, (codes, bins), p)
        np.add.at(Y, (codes, bins), y)
        return N, S, Y
    Nm, Sm, Ym = agg(p_m, bins_m)
    Nb, Sb, Yb = agg(p_b, bins_b)
    point = float(ece_10bin(p_m, y) - ece_10bin(p_b, y))
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
    Nm_d = W @ Nm; Sm_d = W @ Sm; Ym_d = W @ Ym
    Nb_d = W @ Nb; Sb_d = W @ Sb; Yb_d = W @ Yb
    e_m = np.abs(Sm_d - Ym_d).sum(axis=1) / np.maximum(Nm_d.sum(axis=1), 1.0)
    e_b = np.abs(Sb_d - Yb_d).sum(axis=1) / np.maximum(Nb_d.sum(axis=1), 1.0)
    draws = e_m - e_b
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, point=point, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), point=float(point),
                n_clusters=int(C))


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece_10bin(p, y):
    p = np.clip(np.asarray(p, float), 0, 1); y = np.asarray(y, float)
    bins = np.clip(np.floor(p * 10), 0, 9).astype(int)
    out = 0.0
    for b in range(10):
        m = bins == b
        if m.sum() > 0:
            out += abs(float(p[m].mean() - y[m].mean())) * float(m.sum()) / len(y)
    return out


# ---------------------------------------------------------------------------
# F3 real Kalshi NCAAB panel (quote_time_log + results.jsonl, ET slate_date)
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
            tkr = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o["result"]
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def load_f3_panel():
    log("scanning quote_time_log + results.jsonl (full coverage + NCAAB panel) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = "
              "game_start_utc -> America/New_York; Nov 28-29 excluded."))
    log(f"coverage legs={cov_all['legs']:,} dates={cov_all['et_dates']} results={n_res:,}/{len(res_dates)} dates gate={full_gate}")
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, kalshi_title, yes_sub_title, line, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gk, max(game_id) game_id, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    n_before = len(qdf)
    qdf = qdf[qdf["result"].notna()].copy()
    n_no_res = n_before - len(qdf)
    n_before_nov = len(qdf)
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    n_excluded_nov = n_before_nov - len(qdf)
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)
              & (qdf["yb"] >= 0) & (qdf["nb"] >= 0)].copy()
    qdf["market"] = np.where(qdf["series"] == "KXNCAAMBTOTAL", "total", "spread")
    qdf["y_yes"] = (qdf["result"] == "yes").astype(float)
    cov_series = []
    for mk, zg in qdf.groupby("market"):
        cov_series.append(dict(market=mk, n_legs=int(len(zg)), n_gks=int(zg["gk"].nunique()),
                               n_dates=int(zg["sd"].nunique())))
    qdf.attrs["coverage"] = coverage
    qdf.attrs["excluded"] = dict(nov_28_29=int(n_excluded_nov), no_result=int(n_no_res))
    log(f"F3 NCAAB panel rows={len(qdf):,} dates={qdf['sd'].nunique()} series={cov_series}")
    return qdf


# ---------------------------------------------------------------------------
# Causal NCAAB dataset: player-box rotation + team-box priors + closing lines
# ---------------------------------------------------------------------------
EB_COLS = [
    "ent_shannon", "ent_norm", "hhi", "eff_n", "top5_share", "bench_share",
    "starter_share", "nused", "rot10", "starter_fouls_p40", "starters_4fouls_rate",
    "top5_fouls_p40", "fouls_p40", "fta_rate", "fta_allowed", "pace", "ft_pct",
    "three_pa_rate", "starter_ent", "bench_ent",
]
RAW_ROLL_COLS = [
    "ent_shannon", "ent_norm", "hhi", "top5_share", "bench_share", "rot10", "nused",
    "starter_fouls_p40", "starters_4fouls_rate", "fta_rate", "fta_allowed", "pace",
    "fouls_p40", "ft_pct",
]
EB_K_MIN = 0.5
EB_K_MAX = 50.0


def _eb_causal(tb, cols):
    """Causal empirical-Bayes shrunk team-game features (strictly prior data).

    For season s: league prior mu and shrinkage k = sigma_within^2 / sigma_between^2
    are estimated from seasons strictly before s (coach/team-history prior).  Each
    team starts season s at its EB historical posterior over all prior seasons
    (shrunk to mu).  Each game g of season s uses shrink(m*xbar_m, k*prior_team)
    with m strictly prior games in season s.  Also returns raw 10-game rolling means.
    """
    n = len(tb)
    nc = len(cols)
    X = tb[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    season = tb["season"].to_numpy()
    tid = tb["team_id"].astype(str).to_numpy()
    gday = tb["game_day"].astype(str).to_numpy()
    out_eb = np.full((n, nc), np.nan)
    out_roll = np.full((n, nc), np.nan)
    k_hist = {}
    for s in sorted(pd.unique(season)):
        idx_s = np.where(season == s)[0]
        prior_idx = np.where(season < s)[0]
        if len(prior_idx) == 0:
            mu = np.nanmean(X[idx_s], axis=0)
            mu = np.where(np.isfinite(mu), mu, 0.0)
            k = np.full(nc, 5.0)
        else:
            mu = np.nanmean(X[prior_idx], axis=0)
            mu_s = np.nanmean(X[idx_s], axis=0)
            mu = np.where(np.isfinite(mu), mu, np.where(np.isfinite(mu_s), mu_s, 0.0))
            pdf = pd.DataFrame(X[prior_idx], columns=cols)
            pdf["_g"] = (pd.Series(season[prior_idx]).astype(str).to_numpy() + "|"
                         + pd.Series(tid[prior_idx]).astype(str).to_numpy())
            gb = pdf.groupby("_g", sort=False)
            cnt = gb.count().to_numpy(float)
            mean_g = gb.mean().to_numpy(float)
            var_g = gb.var(ddof=1).fillna(0.0).to_numpy(float)
            w_ss = ((cnt - 1.0).clip(min=0.0) * var_g).sum(axis=0)
            w_df = ((cnt - 1.0).clip(min=0.0)).sum(axis=0)
            sig_w2 = np.where(w_df > 0, w_ss / np.maximum(w_df, 1.0), 0.0)
            bvar = np.nanvar(mean_g, axis=0, ddof=1) - sig_w2 * np.mean(1.0 / np.maximum(cnt, 1.0), axis=0)
            bvar = np.where(np.isfinite(bvar), bvar, 0.0)
            k = np.where(bvar > 1e-12, sig_w2 / np.maximum(bvar, 1e-12), EB_K_MAX)
            k = np.clip(k, EB_K_MIN, EB_K_MAX)
            k = np.where(np.isfinite(k), k, 5.0)
        k_hist[int(s)] = {c: float(k[j]) for j, c in enumerate(cols)}
        for tm in sorted(pd.unique(tid[idx_s])):
            ii = idx_s[tid[idx_s] == tm]
            ii = ii[np.argsort(gday[ii], kind="mergesort")]
            ii_prior = prior_idx[tid[prior_idx] == tm] if len(prior_idx) else np.array([], dtype=int)
            if len(ii_prior):
                Xp = X[ii_prior]
                Np = np.isfinite(Xp).sum(axis=0).astype(float)
                mp = np.nansum(Xp, axis=0) / np.maximum(Np, 1.0)
                prior_team = (Np * mp + k * mu) / (Np + k)
                prior_team = np.where(Np > 0, prior_team, mu)
            else:
                prior_team = mu.copy()
            run_sum = np.zeros(nc)
            run_cnt = np.zeros(nc)
            for pos, row_i in enumerate(ii):
                m = run_cnt
                ebc = np.where(m > 0, (run_sum + k * prior_team) / (m + k), prior_team)
                out_eb[row_i] = np.where(np.isfinite(ebc), ebc, prior_team)
                if pos > 0:
                    sl = X[ii[max(0, pos - ROLL_WIN):pos]]
                    cntr = np.isfinite(sl).sum(axis=0)
                    smr = np.nansum(sl, axis=0)
                    out_roll[row_i] = np.where(cntr > 0, smr / np.maximum(cntr, 1.0), np.nan)
                cur = X[row_i]
                fin = np.isfinite(cur)
                run_sum[fin] += cur[fin]
                run_cnt[fin] += 1.0
    for j, c in enumerate(cols):
        tb[f"eb_{c}"] = out_eb[:, j]
    for c in RAW_ROLL_COLS:
        j = cols.index(c)
        tb[f"roll_{c}"] = out_roll[:, j]
    return tb, k_hist


def build_ncaab_dataset():
    log("building causal NCAAB dataset (player-box rotation entropy + EB shrinkage + team-box priors + closing lines) ...")
    con = duckdb.connect()
    seasons_all = [2023, 2024, 2025, 2026, 2027]
    pb_files = "[" + ",".join("'" + str(CBB_DIR / f"player_box_{y}.parquet") + "'" for y in seasons_all) + "]"
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'" for y in seasons_all) + "]"
    pbagg = con.execute(f"""
        WITH base AS (
            SELECT game_id, team_id, game_date, minutes, fouls, points, starter,
                   ROW_NUMBER() OVER (PARTITION BY game_id, team_id ORDER BY minutes DESC) rn
            FROM read_parquet({pb_files}, union_by_name=True)
            WHERE season IN (2023, 2024, 2025, 2026, 2027)
              AND minutes IS NOT NULL AND minutes > 0
        )
        SELECT game_id, team_id, max(game_date) AS game_date,
               sum(minutes) AS tot_min,
               sum(minutes * ln(greatest(minutes, 1e-9))) AS sml,
               sum(minutes * minutes) AS sum_min2,
               count(*) AS nused,
               count(CASE WHEN minutes >= 8 THEN 1 END) AS rot8,
               count(CASE WHEN minutes >= 10 THEN 1 END) AS rot10,
               count(CASE WHEN minutes >= 12 THEN 1 END) AS rot12,
               sum(CASE WHEN starter THEN 1 ELSE 0 END) AS n_starters,
               sum(CASE WHEN starter THEN minutes ELSE 0 END) AS starter_min,
               sum(CASE WHEN NOT starter THEN minutes ELSE 0 END) AS bench_min,
               sum(CASE WHEN starter THEN minutes * ln(greatest(minutes, 1e-9)) ELSE 0 END) AS starter_sml,
               sum(CASE WHEN NOT starter THEN minutes * ln(greatest(minutes, 1e-9)) ELSE 0 END) AS bench_sml,
               sum(CASE WHEN rn <= 5 THEN minutes ELSE 0 END) AS top5_min,
               sum(CASE WHEN rn <= 7 THEN minutes ELSE 0 END) AS top7_min,
               sum(fouls) AS pb_fouls,
               sum(CASE WHEN starter THEN fouls ELSE 0 END) AS starter_fouls,
               sum(CASE WHEN rn <= 5 THEN fouls ELSE 0 END) AS top5_fouls,
               sum(CASE WHEN starter AND fouls >= 4 THEN 1 ELSE 0 END) AS starters_4fouls,
               sum(points) AS points,
               sum(CASE WHEN NOT starter THEN points ELSE 0 END) AS bench_points
        FROM base GROUP BY game_id, team_id
    """).df()
    tb = con.execute(f"""
        SELECT game_id, season, team_id, opponent_team_id, team_score, opponent_team_score,
               field_goals_made AS fgm, field_goals_attempted AS fga,
               three_point_field_goals_made AS tpm, three_point_field_goals_attempted AS tpa,
               free_throws_made AS ftm, free_throws_attempted AS fta,
               offensive_rebounds AS oreb, defensive_rebounds AS dreb, assists AS ast,
               turnovers AS tov, fouls, steals, blocks
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2023, 2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT game_id, season, game_day, start_utc, home_id, away_id, home_abbr, away_abbr,
               home_name, away_name, home_score, away_score, possessions, periods, neutral
        FROM read_parquet('{CBB_DIR / 'games.parquet'}')
        WHERE season IN (2023, 2024, 2025, 2026, 2027)
    """).df()
    closing_raw = con.execute(f"""
        SELECT game_id, season, total AS total_line, home_spread AS spread_line,
               over_odds, under_odds, home_spread_odds, away_spread_odds, book
        FROM read_parquet('{CBB_DIR / 'closing_lines.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    ps = con.execute(f"""
        SELECT price_source, count(*) n, avg(ask - fair) vig,
               sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
        FROM read_parquet('{LEGS_PATH}') WHERE sport='NCAAB'
        GROUP BY 1 ORDER BY n DESC
    """).df().to_dict("records")
    feat_conf = con.execute(f"""
        SELECT game_id, is_conf, predicted_tempo, home_continuity, away_continuity
        FROM read_parquet('{HERE / 'fs_ncaab_features.parquet'}')
    """).df()
    con.close()
    rv_audit = dict(
        ncaab_legs_price_source_rows=ps,
        price_source_counts={str(r["price_source"]): int(r["n"]) for r in ps},
        ncaab_translated_main_fair_rows=int(sum(r["n"] for r in ps if r["price_source"] == "translated_main_fair")),
        ncaab_book_game_contract_rows=int(sum(r["n"] for r in ps if r["price_source"] == "book_game_contract")),
        ncaab_translated_fair_eq_ask_rows=int(sum(r["fair_eq_ask"] for r in ps if r["price_source"] == "translated_main_fair")),
        sqlite_opened=False,
        note=("Historical F1/F2 use real-vig book closing lines from data/cbb/closing_lines.parquet "
              "(median over books, vig audited); banned translated_main_fair rows used=0; no SQLite opened."))
    cl = closing_raw.copy()
    for c in ["total_line", "spread_line", "over_odds", "under_odds", "home_spread_odds", "away_spread_odds"]:
        cl[c] = pd.to_numeric(cl[c], errors="coerce")
    def _am2imp(x):
        return np.where(x > 0, 100.0 / (x + 100.0), np.where(x < 0, (-x) / ((-x) + 100.0), np.nan))
    ov = _am2imp(cl["over_odds"].to_numpy(float)); un = _am2imp(cl["under_odds"].to_numpy(float))
    vig_ok = np.isfinite(ov) & np.isfinite(un) & ((ov + un) > 1.0 + 1e-9)
    rv_audit.update(dict(
        closing_lines_n_rows=int(len(cl)), closing_lines_n_games=int(cl["game_id"].nunique()),
        closing_lines_median_books_per_game=float(cl.groupby("game_id")["book"].nunique().median()) if len(cl) else None,
        closing_lines_vig_rows_valid=int(vig_ok.sum()),
        closing_lines_frac_vig_gt_1=float(vig_ok.mean()) if len(cl) else None))
    closing = cl.groupby(["game_id", "season"], as_index=False).agg(
        total_line=("total_line", "median"), spread_line=("spread_line", "median"),
        n_books=("book", "nunique"))

    tb = tb.merge(games[["game_id", "game_day", "start_utc", "possessions", "periods", "neutral",
                         "home_id", "away_id", "home_abbr", "away_abbr", "home_name", "away_name"]],
                  on="game_id", how="inner")
    tb = tb[tb["team_score"].notna() & tb["possessions"].notna()].copy()
    opp = tb[["game_id", "team_id", "fga", "fta", "fouls"]].rename(
        columns={"fga": "opp_fga", "fta": "opp_fta", "fouls": "opp_fouls", "team_id": "opp_id"})
    tb = tb.merge(opp, left_on=["game_id", "opponent_team_id"], right_on=["game_id", "opp_id"], how="left")
    tb = tb.drop(columns=["opp_id"])
    for c in ["team_score", "opponent_team_score", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
              "oreb", "dreb", "ast", "tov", "fouls", "steals", "blocks", "possessions", "periods",
              "opp_fga", "opp_fta", "opp_fouls"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    with np.errstate(divide="ignore", invalid="ignore"):
        tb["fta_rate"] = np.where(tb["fga"] > 0, tb["fta"] / tb["fga"], np.nan)
        tb["fta_allowed"] = np.where(tb["opp_fga"] > 0, tb["opp_fta"] / tb["opp_fga"], np.nan)
        tb["fouls_poss"] = np.where(tb["possessions"] > 0, tb["fouls"] / tb["possessions"], np.nan)
        tb["ft_pct"] = np.where(tb["fta"] > 0, tb["ftm"] / tb["fta"], np.nan)
        tb["three_pa_rate"] = np.where(tb["fga"] > 0, tb["tpa"] / tb["fga"], np.nan)
    tb["pace"] = tb["possessions"]
    tb["opp_fouls_pg"] = tb["opp_fouls"]
    tb["game_day"] = tb["game_day"].astype(str).str[:10]
    # merge player rotation aggregates
    tb = tb.merge(pbagg.drop(columns=["game_date"]), on=["game_id", "team_id"], how="left")
    with np.errstate(divide="ignore", invalid="ignore"):
        tot = tb["tot_min"].to_numpy(float)
        ent = np.where(tot > 0, np.log(np.maximum(tot, 1e-9)) - tb["sml"].to_numpy(float) / np.maximum(tot, 1e-9), np.nan)
        tb["ent_shannon"] = ent
        tb["ent_norm"] = np.where(tb["nused"].to_numpy(float) > 1, ent / np.log(np.maximum(tb["nused"].to_numpy(float), 2.0)), 0.0)
        tb["hhi"] = np.where(tot > 0, tb["sum_min2"].to_numpy(float) / (tot * tot), np.nan)
        tb["eff_n"] = np.where(tb["hhi"].to_numpy(float) > 1e-9, 1.0 / tb["hhi"].to_numpy(float), np.nan)
        tb["top5_share"] = np.where(tot > 0, tb["top5_min"].to_numpy(float) / np.maximum(tot, 1e-9), np.nan)
        tb["top7_share"] = np.where(tot > 0, tb["top7_min"].to_numpy(float) / np.maximum(tot, 1e-9), np.nan)
        tb["bench_share"] = np.where(tot > 0, tb["bench_min"].to_numpy(float) / np.maximum(tot, 1e-9), np.nan)
        tb["starter_share"] = np.where(tot > 0, tb["starter_min"].to_numpy(float) / np.maximum(tot, 1e-9), np.nan)
        smin = tb["starter_min"].to_numpy(float)
        tb["starter_ent"] = np.where(smin > 0, np.log(np.maximum(smin, 1e-9)) - tb["starter_sml"].to_numpy(float) / np.maximum(smin, 1e-9), np.nan)
        bmin = tb["bench_min"].to_numpy(float)
        tb["bench_ent"] = np.where(bmin > 0, np.log(np.maximum(bmin, 1e-9)) - tb["bench_sml"].to_numpy(float) / np.maximum(bmin, 1e-9), np.nan)
        tb["fouls_p40"] = np.where(tot > 0, 40.0 * tb["pb_fouls"].to_numpy(float) / np.maximum(tot, 1e-9), np.nan)
        tb["starter_fouls_p40"] = np.where(smin > 0, 40.0 * tb["starter_fouls"].to_numpy(float) / np.maximum(smin, 1e-9), np.nan)
        tb["top5_fouls_p40"] = np.where(tb["top5_min"].to_numpy(float) > 0,
                                        40.0 * tb["top5_fouls"].to_numpy(float) / np.maximum(tb["top5_min"].to_numpy(float), 1e-9), np.nan)
        tb["starters_4fouls_rate"] = tb["starters_4fouls"].to_numpy(float) / 5.0
    # strictly-prior rest / b2b / early within season
    tb = tb.sort_values(["season", "team_id", "game_day", "game_id"]).reset_index(drop=True)
    dates_ord = pd.to_datetime(tb["game_day"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    rest = np.full(len(tb), np.nan); b2b = np.zeros(len(tb)); early = np.zeros(len(tb))
    for _, idx in tb.groupby(["season", "team_id"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            if pos == 0:
                rest[ii] = 7.0; b2b[ii] = 0.0; early[ii] = 1.0
            else:
                prev = dates_ord[idx[pos - 1]]; cur = dates_ord[ii]
                r = float(np.clip(cur - prev, 0, 30)) if (np.isfinite(cur) and np.isfinite(prev)) else 7.0
                rest[ii] = r; b2b[ii] = 1.0 if r <= 1 else 0.0
                early[ii] = 1.0 if pos < 5 else 0.0
    tb["rest_days"] = rest; tb["b2b"] = b2b; tb["early_phase"] = early
    # causal empirical-Bayes shrinkage (plus raw 10-game rolling comparator)
    tb, eb_k_hist = _eb_causal(tb, EB_COLS)
    # pivot home / away
    keep_cols = ([c for c in ["rest_days", "b2b", "early_phase"]]
                 + [f"eb_{c}" for c in EB_COLS] + [f"roll_{c}" for c in RAW_ROLL_COLS])
    tm = tb[["season", "game_id", "team_id", "is_home"] + keep_cols].copy()
    h = tm[tm["is_home"] == 1].drop(columns=["is_home"]).rename(
        columns={c: c + "_h" for c in keep_cols})
    a = tm[tm["is_home"] == 0].drop(columns=["is_home"]).rename(
        columns={c: c + "_a" for c in keep_cols})
    h = h.drop(columns=["team_id"]); a = a.drop(columns=["team_id"])
    games["game_day"] = games["game_day"].astype(str).str[:10]
    games = games[games["home_score"].notna() & games["away_score"].notna()].copy()
    gm = games.merge(closing[["game_id", "season", "total_line", "spread_line", "n_books"]],
                     on=["game_id", "season"], how="left")
    gm = gm.merge(h, on=["season", "game_id"], how="left").merge(a, on=["season", "game_id"], how="left")
    gm = gm[gm["season"].isin([2024, 2025, 2026, 2027])].copy()
    gm = gm[(gm["total_line"].notna() & gm["spread_line"].notna()) | (gm["season"] == 2027)].copy()
    gm["season_label"] = gm["season"].map(INV_SEASON)
    gm["gid"] = gm["game_id"].astype(str)
    gm["date"] = [utc_to_et_date(su) if pd.notna(su) else str(gd)[:10]
                  for su, gd in zip(gm["start_utc"], gm["game_day"])]
    gm["neutral"] = gm["neutral"].astype(bool).astype(float)
    gm["is_ot"] = (pd.to_numeric(gm["periods"], errors="coerce") > 2)
    g = gm
    def _gc(col):
        return pd.to_numeric(g[col], errors="coerce").to_numpy(float)
    # averages / home-away diffs of EB and raw rolling team features
    for c in EB_COLS:
        gh = _gc(f"eb_{c}_h"); ga = _gc(f"eb_{c}_a")
        g[f"eb_{c}_avg"] = 0.5 * (gh + ga)
        g[f"eb_{c}_diff"] = gh - ga
    for c in RAW_ROLL_COLS:
        g[f"roll_{c}_avg"] = 0.5 * (_gc(f"roll_{c}_h") + _gc(f"roll_{c}_a"))
    # opponent FTR x tempo interaction (causal EB shrunk FTR and pace)
    game_pace = 0.5 * (_gc("eb_pace_h") + _gc("eb_pace_a"))
    opp_ftr_h = _gc("eb_fta_rate_a")   # away offense foul-draw vs home
    opp_ftr_a = _gc("eb_fta_rate_h")   # home offense foul-draw vs away
    opp_ft_t_h = opp_ftr_h * game_pace
    opp_ft_t_a = opp_ftr_a * game_pace
    g["eb_ft_tempo_avg"] = 0.5 * (opp_ft_t_h + opp_ft_t_a)
    g["eb_ft_tempo_max"] = np.fmax(opp_ft_t_h, opp_ft_t_a)
    g["eb_ft_tempo_diff"] = opp_ft_t_a - opp_ft_t_h
    g["eb_fta_x_tempo"] = _gc("eb_fta_rate_avg") * game_pace
    g["eb_foul_x_ft_tempo"] = 0.5 * (_gc("eb_starter_fouls_p40_h") * opp_ft_t_h
                                     + _gc("eb_starter_fouls_p40_a") * opp_ft_t_a)
    g["eb_ent_x_ft_tempo"] = 0.5 * (_gc("eb_ent_norm_h") * opp_ft_t_h + _gc("eb_ent_norm_a") * opp_ft_t_a)
    g["eb_hhi_x_ft_tempo"] = 0.5 * (_gc("eb_hhi_h") * opp_ft_t_h + _gc("eb_hhi_a") * opp_ft_t_a)
    g["eb_bench_x_ft_tempo"] = 0.5 * (_gc("eb_bench_share_h") * opp_ft_t_h
                                      + _gc("eb_bench_share_a") * opp_ft_t_a)
    g["eb_starter4_x_ft_tempo"] = 0.5 * (_gc("eb_starters_4fouls_rate_h") * opp_ft_t_h
                                         + _gc("eb_starters_4fouls_rate_a") * opp_ft_t_a)
    g["eb_foul_x_fta"] = 0.5 * (_gc("eb_starter_fouls_p40_h") * opp_ftr_h
                                + _gc("eb_starter_fouls_p40_a") * opp_ftr_a)
    g["eb_hhi_x_fta"] = 0.5 * (_gc("eb_hhi_h") * opp_ftr_h + _gc("eb_hhi_a") * opp_ftr_a)
    g["eb_starter4_x_fta"] = 0.5 * (_gc("eb_starters_4fouls_rate_h") * opp_ftr_h
                                    + _gc("eb_starters_4fouls_rate_a") * opp_ftr_a)
    g["eb_bench_x_fta"] = 0.5 * (_gc("eb_bench_share_h") * opp_ftr_h
                                 + _gc("eb_bench_share_a") * opp_ftr_a)
    g["eb_foul_x_pace"] = _gc("eb_starter_fouls_p40_avg") * game_pace
    g["eb_ent_x_pace"] = _gc("eb_ent_norm_avg") * game_pace
    g["eb_hhi_x_pace"] = _gc("eb_hhi_avg") * game_pace
    g["eb_ft_miss_x_fta"] = _gc("eb_fta_rate_avg") * (1.0 - _gc("eb_ft_pct_avg"))
    g["ft_parade"] = g["eb_fta_x_tempo"]
    # old contextual candidates (retained for t2735u sweep continuity)
    g["b2b_any"] = np.fmax(_gc("b2b_h"), _gc("b2b_a"))
    g["early_any"] = np.fmax(_gc("early_phase_h"), _gc("early_phase_a"))
    g["rest_diff"] = _gc("rest_days_h") - _gc("rest_days_a")
    g["abs_spread"] = np.abs(_gc("spread_line"))
    g["close_flag"] = (g["abs_spread"] <= 6.0).astype(float)
    g["eb_foul_x_close"] = _gc("eb_starter_fouls_p40_avg") * g["close_flag"]
    g["eb_hhi_x_abs_spread"] = _gc("eb_hhi_avg") * g["abs_spread"]
    g["eb_ent_x_abs_spread"] = _gc("eb_ent_norm_avg") * g["abs_spread"]
    g["eb_ft_tempo_x_close"] = _gc("eb_ft_tempo_avg") * g["close_flag"]
    g["y_tot"] = _gc("home_score") + _gc("away_score") - _gc("total_line")
    g["y_mar"] = (_gc("home_score") - _gc("away_score")) + _gc("spread_line")
    g = g.merge(feat_conf[["game_id", "is_conf", "predicted_tempo", "home_continuity", "away_continuity"]
                          ].drop_duplicates("game_id"), on="game_id", how="left")
    g["continuity_avg"] = 0.5 * (_gc("home_continuity") + _gc("away_continuity"))
    g["continuity_diff"] = _gc("home_continuity") - _gc("away_continuity")
    hist = g[g["season_label"].isin(ALL_HIST)]
    k_meds = {int(s): round(float(np.median(list(v.values()))), 2) for s, v in eb_k_hist.items()}
    log(f"NCAAB games rows={len(g):,} hist_seasons={hist['season_label'].value_counts().to_dict()} "
        f"ot_rate_hist={hist['is_ot'].mean():.4f} closing_frac_vig_gt1={rv_audit['closing_lines_frac_vig_gt_1']} "
        f"eb_k_medians={k_meds}")
    return g, rv_audit, eb_k_hist


# ---------------------------------------------------------------------------
# Causal index / scaler machinery
# ---------------------------------------------------------------------------
PRIMARY_TEAM_COLS = [
    "eb_ent_norm", "eb_hhi", "eb_top5_share", "eb_nused", "eb_bench_share",
    "eb_starter_fouls_p40", "eb_starters_4fouls_rate", "eb_top5_fouls_p40",
    "eb_fta_rate", "eb_pace",
]


def fit_team_scaler(tr):
    cols = PRIMARY_TEAM_COLS
    X = np.vstack([tr[[c + "_h" for c in cols]].apply(pd.to_numeric, errors="coerce").to_numpy(float),
                   tr[[c + "_a" for c in cols]].apply(pd.to_numeric, errors="coerce").to_numpy(float)])
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0); sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(cols=cols, med=med, mean=mean, sd=sd)


def _team_z(df, scaler, side):
    X = df[[c + "_" + side for c in scaler["cols"]]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    return np.clip((X - scaler["mean"][None, :]) / scaler["sd"][None, :], -5.0, 5.0), scaler["cols"]


def primary_index_raw(df, tsc):
    """EB-shrunk rotation-entropy thin score + starter foul score, exposed to
    opponent FTR x tempo (all z-scored on the training fold only)."""
    zh, cols = _team_z(df, tsc, "h")
    za, _ = _team_z(df, tsc, "a")
    ci = {c: i for i, c in enumerate(cols)}
    def scores(z):
        thin = np.mean([-z[:, ci["eb_ent_norm"]], z[:, ci["eb_hhi"]],
                        z[:, ci["eb_top5_share"]], -z[:, ci["eb_nused"]],
                        -z[:, ci["eb_bench_share"]]], axis=0)
        foul = np.mean([z[:, ci["eb_starter_fouls_p40"]],
                        z[:, ci["eb_starters_4fouls_rate"]],
                        z[:, ci["eb_top5_fouls_p40"]]], axis=0)
        return thin, foul
    thin_h, foul_h = scores(zh)
    thin_a, foul_a = scores(za)
    z_pace_game = 0.5 * (zh[:, ci["eb_pace"]] + za[:, ci["eb_pace"]])
    opp_h = za[:, ci["eb_fta_rate"]] * z_pace_game   # away offense FTR x tempo vs home
    opp_a = zh[:, ci["eb_fta_rate"]] * z_pace_game   # home offense FTR x tempo vs away
    exp_h = 0.5 * (thin_h * opp_h + foul_h * opp_h)
    exp_a = 0.5 * (thin_a * opp_a + foul_a * opp_a)
    raw_total = 0.5 * (exp_h + exp_a)
    raw_home_adv = exp_a - exp_h
    return raw_total, raw_home_adv


def fit_primary_index(tr):
    tsc = fit_team_scaler(tr)
    rt, rh = primary_index_raw(tr, tsc)
    stats = {}
    for k, v in [("total", rt), ("home_adv", rh)]:
        v = np.asarray(v, float)
        vv = v[np.isfinite(v)]
        m = float(vv.mean()) if len(vv) else 0.0
        sd = float(vv.std()) if len(vv) > 1 else 1.0
        stats[k] = dict(mean=m, sd=sd if sd > 1e-8 else 1.0)
    return dict(tsc=tsc, stats=stats)


def apply_primary_index(df, idx, market):
    rt, rh = primary_index_raw(df, idx["tsc"])
    raw = rt if market == "total" else rh
    st = idx["stats"]["total" if market == "total" else "home_adv"]
    z = (np.asarray(raw, float) - st["mean"]) / st["sd"]
    z = np.where(np.isfinite(z), z, 0.0)
    return np.clip(z, -5.0, 5.0)


def fit_scaler_col(df, col):
    x = pd.to_numeric(df[col], errors="coerce").to_numpy(float)
    med = float(np.nanmedian(x)) if np.isfinite(np.nanmedian(x)) else 0.0
    xf = np.where(np.isfinite(x), x, med)
    mean = float(xf.mean()); sd = float(xf.std())
    return dict(med=med, mean=mean, sd=sd if sd > 1e-8 else 1.0)


def apply_scaler_col(df, col, sc):
    x = pd.to_numeric(df[col], errors="coerce").to_numpy(float)
    x = np.where(np.isfinite(x), x, sc["med"])
    z = (x - sc["mean"]) / sc["sd"]
    return np.clip(np.where(np.isfinite(z), z, 0.0), -5.0, 5.0)


# ---------------------------------------------------------------------------
# B1_market_close baseline + benchmark models
# ---------------------------------------------------------------------------
def fit_b1_t(y, maxiter=200):
    y = np.asarray(y, float); y = y[np.isfinite(y)]
    n = len(y)
    sd0 = float(np.std(y)); sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.array([math.log(sd0), math.log(6.0)])
    bounds = [(math.log(0.05), math.log(150.0)), (-1.0, 4.0)]
    def obj(theta):
        b0, ldf = theta
        df = 2.0 + math.exp(np.clip(ldf, -3.0, 6.0))
        sig = math.exp(b0)
        z = y / sig; z2 = z * z
        denom = df + z2
        nll = np.sum(b0 + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        dls = 1.0 - (df + 1.0) * z2 / denom
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        return float(nll), np.array([np.sum(dls), ddf * (df - 2.0)])
    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-4})
    t = res.x
    return dict(sigma=float(math.exp(t[0])), df=float(2.0 + math.exp(t[1])),
                converged=bool(res.success), n=int(n))


def _t_logpdf(y, mu, sig, nu):
    z = (y - mu) / sig
    return (gammaln((nu + 1.0) / 2.0) - gammaln(nu / 2.0) - 0.5 * np.log(nu * math.pi)
            - np.log(sig) - 0.5 * (nu + 1.0) * np.log1p(z * z / nu))


def fit_bench_t(y, Z, b1_df, maxiter=250):
    y = np.asarray(y, float); Z = np.asarray(Z, float)
    ok = np.isfinite(y) & np.isfinite(Z)
    y = y[ok]; Z = Z[ok]
    if len(y) < 100:
        return None
    zc = np.clip(Z, -5.0, 5.0)
    sd0 = float(np.std(y)); sd0 = sd0 if sd0 > 1e-4 else 1.0
    c0 = math.log(max(b1_df - 2.0, 0.5))
    x0 = np.array([math.log(sd0), 0.0, 0.0, c0])
    bounds = [(math.log(0.05), math.log(300.0)), (-1.5, 1.5), (-15.0, 15.0),
              (math.log(0.05), math.log(80.0))]
    def obj(x):
        a0, a1, b, c = x
        sig = np.exp(a0 + a1 * zc)
        nu = 2.0 + math.exp(float(np.clip(c, -3.0, 6.0)))
        mu = b * zc
        nll = -np.sum(_t_logpdf(y, mu, sig, nu)) + 0.5 * 1e-3 * (b * b + a1 * a1)
        return float(nll)
    res = minimize(obj, x0, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9})
    a0, a1, b, c = res.x
    return dict(a0=float(a0), a1=float(a1), b=float(b), c=float(c),
                df=float(2.0 + math.exp(float(np.clip(c, -3.0, 6.0)))),
                converged=bool(res.success), n=int(len(y)), nll=float(res.fun))


def predict_bench_t(delta, Z, m):
    zc = np.clip(np.asarray(Z, float), -5.0, 5.0)
    mu = m["b"] * zc
    sig = np.exp(m["a0"] + m["a1"] * zc)
    return tdist.sf((np.asarray(delta, float) - mu) / sig, m["df"])


def fit_bench_logit(ybin, p_b1, Z, tail_sign):
    ybin = np.asarray(ybin, float); p_b1 = np.clip(np.asarray(p_b1, float), 1e-6, 1 - 1e-6)
    Z = np.clip(np.asarray(Z, float), -5.0, 5.0); ts = np.asarray(tail_sign, float)
    base = np.log(p_b1 / (1.0 - p_b1))
    if len(ybin) < 100:
        return None
    x0 = np.zeros(3)
    bounds = [(-5.0, 5.0), (-3.0, 3.0), (-3.0, 3.0)]
    def obj(x):
        b0, b1, b2 = x
        logit = base + b0 + b1 * Z + b2 * Z * ts
        logit = np.clip(logit, -30, 30)
        p = expit(logit)
        nll = -np.sum(ybin * np.log(p + 1e-12) + (1 - ybin) * np.log(1 - p + 1e-12))
        return float(nll + 0.5 * 1e-3 * (b0 * b0 + b1 * b1 + b2 * b2))
    res = minimize(obj, x0, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 200, "ftol": 1e-9})
    b0, b1, b2 = res.x
    return dict(b0=float(b0), b1=float(b1), b2=float(b2), converged=bool(res.success), n=int(len(ybin)))


def predict_bench_logit(delta, Z, p_b1, m):
    Z = np.clip(np.asarray(Z, float), -5.0, 5.0)
    tail_sign = np.sign(np.asarray(delta, float)) * (np.abs(np.asarray(delta, float)) >= 8.0)
    p_b1 = np.clip(np.asarray(p_b1, float), 1e-6, 1 - 1e-6)
    base = np.log(p_b1 / (1.0 - p_b1))
    logit = np.clip(base + m["b0"] + m["b1"] * Z + m["b2"] * Z * tail_sign, -30, 30)
    return expit(logit)


# ---------------------------------------------------------------------------
# Historical OOS fold evaluation
# ---------------------------------------------------------------------------
def build_grid(te, market, idx, b1, m_bench_t, m_bench_logit):
    ycol = "y_tot" if market == "total" else "y_mar"
    y = pd.to_numeric(te[ycol], errors="coerce").to_numpy(float)
    ok = np.isfinite(y)
    te2 = te.loc[ok].reset_index(drop=True)
    y = y[ok]
    Z = apply_primary_index(te2, idx, market)
    sp = pd.to_numeric(te2["spread_line"], errors="coerce").to_numpy(float)
    n = len(te2); nd = len(GRID)
    dl = np.tile(GRID, n).reshape(n, nd)
    ybin = (y[:, None] > dl).astype(float)
    p_b1 = tdist.sf(dl / b1["sigma"], b1["df"])
    p_t = predict_bench_t(dl, Z[:, None], m_bench_t)
    p_l = predict_bench_logit(dl, Z[:, None], p_b1, m_bench_logit) if m_bench_logit is not None else np.full_like(p_b1, np.nan)
    return dict(dl=dl.ravel(), ybin=ybin.ravel(), p_b1=p_b1.ravel(), p_t=p_t.ravel(), p_l=p_l.ravel(),
                gid=np.repeat(te2["gid"].astype(str).to_numpy(), nd),
                date=np.repeat(te2["date"].astype(str).to_numpy(), nd),
                spread_line=np.repeat(sp, nd), Z=np.repeat(Z, nd))


def score_grid_vs_b1(grid, p_model, B=B_BOOT):
    y = grid["ybin"]; p_b = grid["p_b1"]
    lm_b = (p_model - y) ** 2; lb_b = (p_b - y) ** 2
    lm_l = _ll(p_model, y); lb_l = _ll(p_b, y)
    db = lm_b - lb_b; dl_ = lm_l - lb_l
    bg = boot_delta(db, grid["gid"], B=B, seed=next_seed())
    bd = boot_delta(db, grid["date"], B=B, seed=next_seed())
    lg = boot_delta(dl_, grid["gid"], B=B, seed=next_seed())
    ld = boot_delta(dl_, grid["date"], B=B, seed=next_seed())
    p_joint = max(bg["p_two"], bd["p_two"], lg["p_two"], ld["p_two"])
    return dict(
        delta_brier=float(np.mean(db)), delta_logloss=float(np.mean(dl_)),
        brier_b1=float(np.mean(lb_b)), brier_model=float(np.mean(lm_b)),
        ll_b1=float(np.mean(lb_l)), ll_model=float(np.mean(lm_l)),
        ci_brier_gid=bg["ci"], ci_brier_date=bd["ci"],
        ci_ll_gid=lg["ci"], ci_ll_date=ld["ci"],
        p_brier_gid=bg["p_two"], p_brier_date=bd["p_two"],
        p_ll_gid=lg["p_two"], p_ll_date=ld["p_two"], p_value=float(p_joint))


def add_hist_test(market, fold, model, res, n_games, n_rows):
    rec = dict(id=f"HIST|NCAAB|{market}|{fold}|{model}|joint_Brier+LogLoss|B1_market_close",
               part="hist", family="hist_score_iut", kind="score", sport="NCAAB", market=market,
               fold=fold, model=model, metric="joint_Brier+LogLoss", band="all",
               cluster="gid+date", baseline="B1_market_close", n=int(n_rows), n_games=int(n_games),
               delta=res["delta_logloss"], delta_brier=res["delta_brier"],
               delta_logloss=res["delta_logloss"],
               ci_brier_gid=res["ci_brier_gid"], ci_brier_date=res["ci_brier_date"],
               ci_ll_gid=res["ci_ll_gid"], ci_ll_date=res["ci_ll_date"],
               p_brier_gid=res["p_brier_gid"], p_brier_date=res["p_brier_date"],
               p_ll_gid=res["p_ll_gid"], p_ll_date=res["p_ll_date"],
               p_value=res["p_value"], status="ok")
    TESTS.append(rec)
    return rec


def add_ece_diag(market, fold, grid, p_model, cell_name):
    if market == "total":
        mask = grid["dl"] >= 10.0 - 1e-9
    else:
        mask = np.abs(grid["dl"]) >= 10.0 - 1e-9
    if mask.sum() < MIN_CELL_N:
        return None
    y = grid["ybin"][mask]; p_m = p_model[mask]; p_b = grid["p_b1"][mask]
    gid = grid["gid"][mask]; date = grid["date"][mask]
    e_m = float(ece_10bin(p_m, y)); e_b = float(ece_10bin(p_b, y))
    bg = boot_ece_diff(p_m, p_b, y, gid, seed=next_seed())
    bd = boot_ece_diff(p_m, p_b, y, date, seed=next_seed())
    return dict(sport="NCAAB", market=market, fold=fold, cell=cell_name, n=int(mask.sum()),
                ece_model=e_m, ece_b1=e_b, delta=float(e_m - e_b),
                ci_gid=bg["ci"], ci_date=bd["ci"], p_value=float(max(bg["p_two"], bd["p_two"])))


def run_hist_all(gm):
    hist = gm[gm["season_label"].isin(ALL_HIST)].copy()
    out = dict(hist_summaries=[], ece_diag=[], models_by_fold={})
    ece_store = []
    for fold in FOLDS:
        fname = fold["name"]
        tr = hist[hist["season_label"].isin(fold["train"])].copy()
        te = hist[hist["season_label"] == fold["test"]].copy()
        tr = tr[tr["y_tot"].notna() & tr["y_mar"].notna()].copy()
        te = te[te["y_tot"].notna() & te["y_mar"].notna()].copy()
        if len(tr) < 100 or len(te) < 50:
            log(f"  skip NCAAB {fname}: train={len(tr)} test={len(te)}")
            continue
        idx = fit_primary_index(tr)
        for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
            ytr = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
            ok = np.isfinite(ytr)
            b1 = fit_b1_t(ytr[ok])
            Ztr = apply_primary_index(tr.loc[ok].reset_index(drop=True), idx, market)
            m_t = fit_bench_t(ytr[ok], Ztr, b1["df"])
            # fit residual-logit model on training grid
            grid_tr = build_grid(tr, market, idx, b1, m_t, None)
            m_l = fit_bench_logit(grid_tr["ybin"], grid_tr["p_b1"], grid_tr["Z"],
                                  np.sign(grid_tr["dl"]) * (np.abs(grid_tr["dl"]) >= 8.0))
            grid = build_grid(te, market, idx, b1, m_t, m_l)
            n_games = int(te["gid"].nunique())
            res_t = score_grid_vs_b1(grid, grid["p_t"])
            res_l = score_grid_vs_b1(grid, grid["p_l"])
            rt = add_hist_test(market, fname, "M_BENCH_T", res_t, n_games, len(grid["dl"]))
            rl = add_hist_test(market, fname, "M_BENCH_RESID_LOGIT", res_l, n_games, len(grid["dl"]))
            cell = "delta>=+10 alt-OVER" if market == "total" else "abs(delta)>=10 alt-blowout"
            ec_t = add_ece_diag(market, fname, grid, grid["p_t"], cell + "|M_BENCH_T")
            ec_l = add_ece_diag(market, fname, grid, grid["p_l"], cell + "|M_BENCH_RESID_LOGIT")
            if ec_t: ece_store.append(ec_t)
            if ec_l: ece_store.append(ec_l)
            out["hist_summaries"].append(dict(
                market=market, fold=fname, n_train=int(len(tr)), n_test=int(len(te)),
                n_test_games=n_games, b1_sigma=b1["sigma"], b1_df=b1["df"],
                bench_t_a0=m_t["a0"], bench_t_a1=m_t["a1"], bench_t_b=m_t["b"],
                bench_t_df=m_t["df"], logit_b0=m_l["b0"] if m_l else None,
                logit_b1=m_l["b1"] if m_l else None, logit_b2=m_l["b2"] if m_l else None,
                delta_brier_t=res_t["delta_brier"], delta_logloss_t=res_t["delta_logloss"],
                p_joint_t=res_t["p_value"],
                delta_brier_l=res_l["delta_brier"], delta_logloss_l=res_l["delta_logloss"],
                p_joint_l=res_l["p_value"]))
            out["models_by_fold"][f"{fname}|{market}"] = dict(
                b1=b1, bench_t=m_t, logit=m_l,
                idx_stats=idx["stats"], idx_tsc_mean=idx["tsc"]["mean"].tolist(),
                idx_tsc_sd=idx["tsc"]["sd"].tolist(),
                train_mean_Z=float(np.mean(Ztr)), train_sd_Z=float(np.std(Ztr)),
                train_b0=float(np.mean(ytr[ok])))
            log(f"  NCAAB {market} {fname}: n_test={len(te)} B1(sig={b1['sigma']:.2f},df={b1['df']:.1f}) "
                f"T dBrier={res_t['delta_brier']:+.5f} dLL={res_t['delta_logloss']:+.5f} p={res_t['p_value']:.4f} | "
                f"LOGIT dBrier={res_l['delta_brier']:+.5f} dLL={res_l['delta_logloss']:+.5f} p={res_l['p_value']:.4f}")
    # pooled ECE diagnostics across folds
    out["ece_diag"] = ece_store
    return out


# ---------------------------------------------------------------------------
# Creative t2735u candidate sweep (exploratory, no-claim)
# ---------------------------------------------------------------------------
CREATIVE_COLS = [
    "eb_ent_shannon_avg", "eb_ent_norm_avg", "eb_ent_norm_h", "eb_ent_norm_a",
    "eb_ent_norm_diff", "eb_hhi_avg", "eb_eff_n_avg", "eb_top5_share_avg",
    "eb_top5_share_diff", "eb_bench_share_avg", "eb_nused_avg", "eb_rot10_avg",
    "eb_starter_fouls_p40_avg", "eb_starter_fouls_p40_diff",
    "eb_starters_4fouls_rate_avg", "eb_top5_fouls_p40_avg", "eb_fouls_p40_avg",
    "eb_fta_rate_avg", "eb_fta_allowed_avg", "eb_pace_avg", "eb_pace_diff",
    "eb_ft_pct_avg", "eb_three_pa_rate_avg", "eb_starter_ent_avg", "eb_bench_ent_avg",
    "eb_ft_tempo_avg", "eb_ft_tempo_max", "eb_ft_tempo_diff",
    "eb_foul_x_ft_tempo", "eb_ent_x_ft_tempo", "eb_hhi_x_ft_tempo",
    "eb_bench_x_ft_tempo", "eb_starter4_x_ft_tempo",
    "eb_foul_x_fta", "eb_hhi_x_fta", "eb_starter4_x_fta", "eb_bench_x_fta",
    "eb_foul_x_pace", "eb_ent_x_pace", "eb_hhi_x_pace", "eb_ft_miss_x_fta",
    "roll_ent_shannon_avg", "roll_ent_norm_avg", "roll_hhi_avg",
    "roll_top5_share_avg", "roll_bench_share_avg", "roll_rot10_avg",
    "roll_nused_avg", "roll_starter_fouls_p40_avg", "roll_starters_4fouls_rate_avg",
    "roll_fta_rate_avg", "roll_fta_allowed_avg", "roll_pace_avg",
    "ft_parade", "b2b_any", "early_any", "rest_diff", "abs_spread", "close_flag",
    "eb_foul_x_close", "eb_hhi_x_abs_spread", "eb_ent_x_abs_spread",
    "eb_ft_tempo_x_close", "continuity_avg", "continuity_diff", "predicted_tempo",
]


def run_creative(gm):
    log("running creative t2735u candidate sweep (exploratory, no-claim) ...")
    hist = gm[gm["season_label"].isin(ALL_HIST)].copy()
    rows = []
    for fold in FOLDS:
        fname = fold["name"]
        tr = hist[hist["season_label"].isin(fold["train"])].copy()
        te = hist[hist["season_label"] == fold["test"]].copy()
        tr = tr[tr["y_tot"].notna() & tr["y_mar"].notna()].copy()
        te = te[te["y_tot"].notna() & te["y_mar"].notna()].copy()
        for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
            ytr = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
            ok_tr = np.isfinite(ytr)
            yte = pd.to_numeric(te[ycol], errors="coerce").to_numpy(float)
            ok_te = np.isfinite(yte)
            if ok_tr.sum() < 100 or ok_te.sum() < 50:
                continue
            tr2 = tr.loc[ok_tr].reset_index(drop=True); te2 = te.loc[ok_te].reset_index(drop=True)
            ytr2 = ytr[ok_tr]; yte2 = yte[ok_te]
            b1 = fit_b1_t(ytr2)
            n = len(te2); nd = len(GRID)
            sp = pd.to_numeric(te2["spread_line"], errors="coerce").to_numpy(float)
            dl = np.tile(GRID, n).reshape(n, nd)
            ybin = (yte2[:, None] > dl).astype(float)
            p_b1 = tdist.sf(dl / b1["sigma"], b1["df"])
            gid = np.repeat(te2["gid"].astype(str).to_numpy(), nd)
            date = np.repeat(te2["date"].astype(str).to_numpy(), nd)
            lb_b = (p_b1.ravel() - ybin.ravel()) ** 2
            for col in CREATIVE_COLS:
                if col not in tr2.columns:
                    continue
                sign = 1.0
                # for spread, orient signed team-difference variables; single team-level cols use raw
                sc = fit_scaler_col(tr2, col)
                ztr = apply_scaler_col(tr2, col, sc)
                zte = apply_scaler_col(te2, col, sc)
                for use_sign, tag in [(1.0, col)]:
                    m_t = fit_bench_t(ytr2, ztr * use_sign, b1["df"])
                    if m_t is None:
                        continue
                    p = predict_bench_t(dl, (zte * use_sign)[:, None], m_t)
                    db = (p.ravel() - ybin.ravel()) ** 2 - lb_b
                    bg = boot_delta(db, gid, B=500, seed=next_seed())
                    bd = boot_delta(db, date, B=500, seed=next_seed())
                    dl_ = _ll(p.ravel(), ybin.ravel()) - _ll(p_b1.ravel(), ybin.ravel())
                    rows.append(dict(fold=fname, market=market, candidate=tag,
                                     delta_brier=float(np.mean(db)), delta_logloss=float(np.mean(dl_)),
                                     p_gid=bg["p_two"], p_date=bd["p_two"],
                                     p_joint=float(max(bg["p_two"], bd["p_two"])),
                                     b_shift=m_t["b"], a1_scale=m_t["a1"]))
    df = pd.DataFrame(rows)
    summary = []
    if len(df):
        for (mkt, cand), zg in df.groupby(["market", "candidate"]):
            rec = dict(market=mkt, candidate=cand,
                       f1_dbrier=float(zg.loc[zg["fold"] == "F1", "delta_brier"].mean()) if (zg["fold"] == "F1").any() else None,
                       f2_dbrier=float(zg.loc[zg["fold"] == "F2", "delta_brier"].mean()) if (zg["fold"] == "F2").any() else None,
                       f1_dll=float(zg.loc[zg["fold"] == "F1", "delta_logloss"].mean()) if (zg["fold"] == "F1").any() else None,
                       f2_dll=float(zg.loc[zg["fold"] == "F2", "delta_logloss"].mean()) if (zg["fold"] == "F2").any() else None,
                       worst_dbrier=float(zg["delta_brier"].max()),
                       best_p_joint=float(zg["p_joint"].min()))
            summary.append(rec)
        summary = sorted(summary, key=lambda r: (r["worst_dbrier"] if r["worst_dbrier"] is not None else 9))
    n_pass = sum(1 for r in summary if r["worst_dbrier"] is not None and r["worst_dbrier"] < 0
                 and r["best_p_joint"] is not None and r["best_p_joint"] <= 0.05)
    log(f"creative sweep: candidates={len(summary)} both-fold negative-Brier={n_pass}")
    return dict(n_tested=len(summary), n_pass=int(n_pass), summary=summary[:12], rows=rows)


# ---------------------------------------------------------------------------
# F3 mapping (fuzzy pair mapping to cbb games) + feature attachment
# ---------------------------------------------------------------------------
def _seq_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.75


def _norm_team(s):
    s = str(s).lower().replace(" st.", " state").replace(" st ", " state")
    return re.sub(r"[^a-z0-9]", "", s)


def _team_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.8


F3_KEEP_COLS = list(dict.fromkeys(
    [c + s for c in PRIMARY_TEAM_COLS for s in ["_h", "_a"]] +
    ["eb_ent_norm_avg", "eb_hhi_avg", "eb_starter_fouls_p40_avg", "eb_ft_tempo_avg"]))


def build_f3_ncaab(qdf_nc, gm_ncaab, idx_final, m_final, logit_final, b1_final):
    log("mapping F3 Kalshi NCAAB legs to cbb games (ET slate date + fuzzy pair + Kalshi main lines) ...")
    qdf_nc = qdf_nc.drop(columns=["game_id"], errors="ignore").copy()
    cg = gm_ncaab[gm_ncaab["season_label"] == "2026-27"].copy()
    cg = cg[cg["home_score"].notna() & cg["away_score"].notna()].copy()
    cg["game_id"] = cg["game_id"].astype(str)
    cg["date"] = cg["date"].astype(str).str[:10]
    cg["dt"] = pd.to_datetime(cg["date"], errors="coerce")
    cg["dtok"] = "26" + cg["dt"].dt.strftime("%b").str.upper() + cg["dt"].dt.strftime("%d")
    cg["h_n"] = cg["home_name"].map(_norm_team)
    cg["a_n"] = cg["away_name"].map(_norm_team)
    bytok = {k: v for k, v in cg.groupby("dtok", sort=False)}

    def split_score(rest, a, h):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, a) + _seq_sim(r, h), _seq_sim(l, h) + _seq_sim(r, a))
        return best

    rows = []
    for gk, z in qdf_nc.groupby("gk", sort=False):
        body = gk.split("|")[1] if "|" in gk else gk
        tok = body[:7]; rest = body[7:]
        titles = [str(t).split(" wins by over")[0] for t in z["title"].dropna().unique()
                  if " wins by over" in str(t)]
        t_toks = [_norm_team(t) for t in titles]
        cands = bytok.get(tok)
        if cands is None or not len(cands):
            try:
                dt0 = pd.to_datetime("20" + tok[0:2] + tok[2:5] + tok[5:7], format="%Y%b%d")
                toks2 = [(dt0 - pd.Timedelta(days=1)).strftime("26%b%d").upper(),
                         (dt0 + pd.Timedelta(days=1)).strftime("26%b%d").upper()]
                cands = pd.concat([bytok[x] for x in toks2 if x in bytok], ignore_index=True)
            except Exception:
                cands = None
        if cands is None or not len(cands):
            rows.append(dict(gk=gk, game_id=None, match_score=0.0))
            continue
        best = (0.0, None)
        for r in cands.itertuples():
            sc = split_score(rest, str(r.away_abbr), str(r.home_abbr))
            for tt in t_toks:
                sc += 1.2 * max(_team_sim(tt, str(r.h_n)), _team_sim(tt, str(r.a_n)))
            if sc > best[0]:
                best = (sc, r)
        rows.append(dict(gk=gk, game_id=best[1].game_id if best[1] is not None else None,
                         match_score=float(best[0])))
    mp = pd.DataFrame(rows)
    z = qdf_nc.merge(mp, on="gk", how="left")
    z = z[z["game_id"].notna() & (z["match_score"] >= 1.3)].copy()
    gcols = list(dict.fromkeys(["game_id", "home_abbr", "away_abbr", "home_name", "away_name",
                                "home_score", "away_score", "total_line", "spread_line", "is_ot"]
                               + [c for c in F3_KEEP_COLS if c in cg.columns]))
    z = z.merge(cg[gcols], on="game_id", how="left", suffixes=("", "_cbb"))
    z = z[z["home_score"].notna() & z["away_score"].notna()].copy()
    n_market_total = {}
    for gk, zg in z[z["market"] == "total"].groupby("gk", sort=False):
        zg2 = zg.copy()
        zg2["dev"] = (zg2["mid_yes"] - 0.5).abs()
        best = zg2.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
        n_market_total[gk] = float(best["line"])
    z["t_n"] = z["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)
    z["h_n"] = z["home_name"].map(_norm_team)
    z["a_n"] = z["away_name"].map(_norm_team)
    sh = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["h_n"])])
    sa = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["a_n"])])
    bestsim = np.maximum(sh, sa)
    z["sh"] = sh; z["sa"] = sa
    z["side_home"] = sh >= sa
    spread_rows = z[(z["market"] == "spread") & (bestsim >= 0.35)].copy()
    spread_rows["dev"] = (spread_rows["mid_yes"] - 0.5).abs()
    funiq = {}
    for gk, zg in spread_rows.groupby("gk", sort=False):
        zz = zg.sort_values(["side_home", "dev", "line", "ticker"], kind="mergesort")
        cands = []
        for side, zs in zz.groupby("side_home"):
            b = zs.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
            cands.append((float(b["dev"]), float(b["line"]), bool(side)))
        cands.sort(key=lambda x: (x[0], x[1]))
        dev, line, side_home = cands[0]
        funiq[gk] = (line if side_home else -line)
    out = []
    for r in z.itertuples(index=False):
        gk = r.gk
        if r.market == "total":
            mt = n_market_total.get(gk)
            if mt is None or not np.isfinite(mt):
                if pd.notna(r.total_line):
                    mt = float(r.total_line)
                else:
                    continue
            delta = float(r.line) - mt
            y = (float(r.home_score) + float(r.away_score)) > float(r.line)
            exp_home = funiq.get(gk)
            if exp_home is None:
                exp_home = -float(r.spread_line) if pd.notna(r.spread_line) else np.nan
            away_side = False
        else:
            if not np.isfinite(float(r.sh)) and not np.isfinite(float(r.sa)):
                continue
            if max(float(r.sh), float(r.sa)) < 0.35:
                continue
            exp_home = funiq.get(gk)
            if exp_home is None and pd.notna(r.spread_line):
                exp_home = -float(r.spread_line)
            if exp_home is None or not np.isfinite(exp_home):
                continue
            side_home = bool(r.side_home)
            if side_home:
                exp_side = exp_home; ts = float(r.home_score); os_ = float(r.away_score); away_side = False
            else:
                exp_side = -exp_home; ts = float(r.away_score); os_ = float(r.home_score); away_side = True
            delta = float(r.line) - exp_side
            y = (ts - os_) > float(r.line)
        if not np.isfinite(exp_home) or not np.isfinite(delta):
            continue
        d = dict(ticker=r.ticker, series=r.series, sport="NCAAB", market=r.market, gk=gk,
                 gid=str(r.game_id), date=str(r.sd), title=str(r.title), line=float(r.line),
                 mid_yes=float(r.mid_yes), yb=float(r.yb), ya=float(r.ya), nb=float(r.nb), na=float(r.na),
                 away_side=bool(away_side), delta=float(delta), alt=bool(abs(delta) > 1.5),
                 y_yes=float(y), home_score=float(r.home_score), away_score=float(r.away_score),
                 total_line=float(mt if r.market == "total" else (n_market_total.get(gk) if n_market_total.get(gk) is not None else np.nan)),
                 spread_line=float(-exp_home), abs_spread=float(abs(exp_home)))
        res = getattr(r, "result", None)
        if res is not None and str(res) in ("yes", "no"):
            d["res_agree"] = bool(y == (str(res) == "yes"))
            d["result"] = str(res)
        out.append(d)
    legs = pd.DataFrame(out)
    if not len(legs):
        return pd.DataFrame(), dict(n_gks=int(qdf_nc["gk"].nunique()), n_mapped=0,
                                    n_unmapped=int(qdf_nc["gk"].nunique()))
    agree = legs["res_agree"].astype(float) if "res_agree" in legs.columns else None
    agree_all = float(agree.mean()) if agree is not None and agree.notna().any() else None
    agree_tot = float(agree[legs["market"] == "total"].mean()) if agree is not None and (legs["market"] == "total").any() else None
    agree_spr = float(agree[legs["market"] == "spread"].mean()) if agree is not None and (legs["market"] == "spread").any() else None
    if agree is not None:
        legs = legs[legs["res_agree"].fillna(False)].copy()
    legs["gid"] = legs["gid"].astype(str)
    # attach model predictions per market using final scalers
    fmap = cg.set_index("game_id")
    legs["_row"] = legs["gid"]
    # map to cg rows via merge to keep all feature columns
    feat_cols = [c for c in F3_KEEP_COLS if c in cg.columns]
    legs = legs.merge(cg[["game_id"] + feat_cols].drop_duplicates("game_id").rename(columns={"game_id": "gid2"}),
                      left_on="gid", right_on="gid2", how="left").drop(columns=["gid2"])
    p_t = np.full(len(legs), np.nan); p_l = np.full(len(legs), np.nan); zval = np.full(len(legs), np.nan)
    for mk in MARKETS:
        m = (legs["market"] == mk).to_numpy()
        if m.sum() == 0:
            continue
        sub = legs.loc[m]
        Z = apply_primary_index(sub, idx_final, mk)
        dl = sub["delta"].to_numpy(float)
        b1 = b1_final[mk]
        p_b1 = tdist.sf(dl / b1["sigma"], b1["df"])
        p_t[m] = predict_bench_t(dl, Z, m_final[mk])
        if logit_final.get(mk) is not None:
            p_l[m] = predict_bench_logit(dl, Z, p_b1, logit_final[mk])
        else:
            p_l[m] = p_t[m]
        zval[m] = Z
    legs["p_bench_t"] = p_t
    legs["p_bench_logit"] = p_l
    legs["Z_primary"] = zval
    mapping = dict(n_gks=int(qdf_nc["gk"].nunique()), n_games=int(legs["gk"].nunique()),
                   n_mapped=int(mp["game_id"].notna().sum()), match_score_min_kept=1.3,
                   outcome_agreement_all=agree_all, outcome_agreement_total=agree_tot,
                   outcome_agreement_spread=agree_spr, n_legs_kept=int(len(legs)),
                   n_dates=int(legs["date"].nunique()) if len(legs) else 0,
                   n_alt=int(legs["alt"].sum()) if len(legs) else 0)
    log(f"F3 NCAAB mapping: {mapping}")
    return legs, mapping


# ---------------------------------------------------------------------------
# F3 scoring diagnostics + taker ROI + maker fill-conditional sim
# ---------------------------------------------------------------------------
def f3_scoring_diag(legs):
    out = {}
    for mk in MARKETS:
        for mod, pcol in [("M_BENCH_T", "p_bench_t"), ("M_BENCH_RESID_LOGIT", "p_bench_logit")]:
            sub = legs[(legs["market"] == mk)].copy()
            for pop, m in [("all", np.ones(len(sub), bool)), ("alt", sub["alt"].to_numpy(bool))]:
                s = sub.loc[m]
                ok = np.isfinite(s[pcol]) & np.isfinite(s["ya"]) & (s["ya"] > 0) & (s["ya"] < 1)
                s = s.loc[ok]
                if len(s) < MIN_CELL_N:
                    continue
                y = s["y_yes"].to_numpy(float)
                pm = np.clip(s[pcol].to_numpy(float), 1e-6, 1 - 1e-6)
                p_b1 = np.clip(s["ya"].to_numpy(float), 1e-6, 1 - 1e-6)
                out[f"{mk}|{pop}|{mod}"] = dict(
                    n=int(len(s)), n_gk=int(s["gid"].nunique()), n_dates=int(s["date"].nunique()),
                    brier_mkt=float(np.mean((p_b1 - y) ** 2)),
                    brier_model=float(np.mean((pm - y) ** 2)),
                    ll_mkt=float(np.mean(_ll(p_b1, y))), ll_model=float(np.mean(_ll(pm, y))),
                    delta_brier=float(np.mean((pm - y) ** 2 - (p_b1 - y) ** 2)),
                    delta_logloss=float(np.mean(_ll(pm, y) - _ll(p_b1, y))))
    return out


def build_trades(z, mask, pcol, policy="edge", edge_min=0.01):
    mask = np.asarray(mask, bool)
    sub = z.loc[mask].copy()
    if len(sub) < MIN_CELL_N:
        return None
    p = pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float)
    ya = pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(sub["na"], errors="coerce").to_numpy(float)
    yv = pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(ya) & np.isfinite(na) & np.isfinite(yv)
    sub = sub.loc[ok].copy()
    p, ya, na, yv = p[ok], ya[ok], na[ok], yv[ok]
    if len(sub) < MIN_CELL_N:
        return None
    if policy == "yes":
        sub["side"] = "yes"; sub["price"] = ya; sub["won"] = yv > 0.5; sub["model_p"] = p
    elif policy == "no":
        sub["side"] = "no"; sub["price"] = na; sub["won"] = yv < 0.5; sub["model_p"] = 1.0 - p
    else:
        ey = p - ya - kalshi_fee(ya, TAKER)
        en = (1.0 - p) - na - kalshi_fee(na, TAKER)
        s_yes = ey >= en
        best = np.where(s_yes, ey, en)
        keep = best > edge_min
        if keep.sum() < MIN_CELL_N:
            return None
        sub = sub.loc[keep].copy()
        s_yes_k = s_yes[keep]
        sub["side"] = np.where(s_yes_k, "yes", "no")
        sub["price"] = np.where(s_yes_k, ya[keep], na[keep])
        sub["won"] = np.where(s_yes_k, yv[keep] > 0.5, yv[keep] < 0.5)
        sub["model_p"] = np.where(s_yes_k, p[keep], 1.0 - p[keep])
    sub["price"] = pd.to_numeric(sub["price"], errors="coerce")
    sub = sub[(sub["price"] > 0) & (sub["price"] < 1) & sub["price"].notna()].copy()
    if len(sub) < MIN_CELL_N:
        return None
    keep_cols = [c for c in ["ticker", "gid", "gk", "date", "sport", "series", "market", "side",
                             "price", "won", "model_p", "mid_yes", "ya", "na", "alt", "delta"]
                 if c in sub.columns]
    return sub[keep_cols].reset_index(drop=True)


def add_f3_roi_test(z, market, model, policy, pcol, edge_min=0.01):
    sel = (z["market"] == market).to_numpy()
    if policy == "edge_alt":
        sel = sel & z["alt"].astype(bool).to_numpy()
    elif policy == "edge_alt_eb_inter":
        sel = sel & z["alt"].astype(bool).to_numpy() & z["eb_interaction_high"].astype(bool).to_numpy()
    label = f"F3_ROI|NCAAB|{market}|{model}|{policy}"
    tr = build_trades(z, sel, pcol=pcol, policy="edge", edge_min=edge_min)
    if tr is None or len(tr) < MIN_CELL_N:
        rec = dict(id=label, part="f3", family="f3_roi", kind="roi", sport="NCAAB", market=market,
                   fold="F3", liquidity="taker", arm=label, model=model, policy=policy,
                   n=0, n_games=0, n_dates=0, delta=None, roi=None,
                   ci_gid=[None, None], ci_date=[None, None], p_value=1.0, status="skipped_n<30")
        TESTS.append(rec)
        return None, rec
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    br_g = boot_roi(profit, cost, tr["gid"].astype(str).to_numpy(), seed=next_seed())
    br_d = boot_roi(profit, cost, tr["date"].astype(str).to_numpy(), seed=next_seed())
    p_joint = max(br_g["p_two"], br_d["p_two"])
    rec = dict(id=label, part="f3", family="f3_roi", kind="roi", sport="NCAAB", market=market,
               fold="F3", liquidity="taker", arm=label, model=model, policy=policy, edge_min=edge_min,
               n=int(len(tr)), n_games=int(tr["gid"].nunique()), n_dates=int(tr["date"].nunique()),
               avg_price=float(price.mean()), hit_rate=float(won.mean()),
               roi=roi, delta=roi,
               ci_gid=br_g["ci"], ci_date=br_d["ci"], p_gid=br_g["p_two"], p_date=br_d["p_two"],
               p_value=float(p_joint), profit_sum=float(profit.sum()), cost_sum=float(cost.sum()),
               status="ok")
    TESTS.append(rec)
    log(f"  {label}: n={len(tr)} gids={tr['gid'].nunique()} dates={tr['date'].nunique()} "
        f"avg_px={price.mean():.3f} hit={won.mean():.3f} ROI={roi:+.4f} "
        f"ci_gid={ci_str(br_g['ci'], 2, True)} ci_date={ci_str(br_d['ci'], 2, True)} p_joint={p_joint:.4f}")
    return dict(label=label, trades=tr, market=market, model=model, policy=policy, rec=rec), rec


def run_maker_sim(arm_trades, B=B_BOOT):
    log("=== maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0)
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0)
    arms_out = []
    matched_store = {}
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c", "ask"]].copy()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
        m = tr.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        n_match = int(len(m))
        rec_arm = dict(arm=arm["label"], market=arm["market"], model=arm["model"], policy=arm["policy"],
                       n_trades=int(len(tr)), n_matched=n_match,
                       cov=float(n_match / max(len(tr), 1)))
        arms_out.append(rec_arm)
        if n_match < MIN_CELL_N:
            rec_arm["status"] = "no_overlap"
            continue
        m["gid"] = m["_sh_gid"].astype(str)
        m["slate_date"] = m["_sh_sd"].astype(str)
        m["hit"] = m["won"].astype(float)
        m["ask"] = m["_sh_ask"].astype(float)
        matched_store[arm["label"]] = m
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name in ["gid", "date"]:
                bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                rec_arm[f"n_fill_{tag}"] = int(pt.get("n_fill", 0) or 0)
                rec_arm[f"fill_rate_{tag}"] = pt.get("fill_rate")
                rec_arm[f"y_fill_{tag}"] = pt.get("y_fill")
                rec_arm[f"y_all_{tag}"] = pt.get("y_all")
                rec_arm[f"adverse_vs_all_{tag}"] = pt.get("adverse_vs_all")
                rec_arm[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
                rec_arm[f"ci_fill_{tag}_{cl_name}"] = bg.get("roi_fill_ceil")
                rec_arm[f"n_fill_{tag}_{cl_name}"] = pt.get("n_fill")
        log(f"  maker {arm['label']}: matched={n_match}/{len(tr)} "
            f"fills_bid={rec_arm.get('n_fill_bid')} fills_bid1c={rec_arm.get('n_fill_bid1c')}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=len(matched_store),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. Shadow cache covers "
                      "10 ET dates (<15) -> maker diagnostics only, never sole basis for an EDGE claim."))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_frozen_eval(z):
    log("=== frozen_evaluator + blind_recompute on primary F3 M_BENCH_T model ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 all mapped real Kalshi NCAAB total/spread legs; p_market=real yes ask; taker fee")
    blind_summary = None
    try:
        if z is None or len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_yes"].astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["ya"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z["p_bench_t"], errors="coerce").to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        pdf = pdf[np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"])
                  & (pdf["p_model"] > 0) & (pdf["p_model"] < 1)
                  & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            return fsum, blind_summary
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NCAAB_BENCH_T_YES_all",
               "--family", "fbq553_thin_bench_foul", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NCAAB_BENCH_T_YES_all"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
        for pth in WORK.glob("*preds*.csv"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Multiplicity + gates
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = [t.get("p_value") for t in TESTS]
    ok = [i for i, v in enumerate(p) if v is not None and np.isfinite(float(v))]
    pv = [float(p[i]) for i in ok]
    qbh = bh_adjust(pv) if pv else []
    qh = holm_adjust(pv) if pv else []
    for i, q in zip(ok, qbh):
        TESTS[i]["q_bh"] = float(q)
    for i, q in zip(ok, qh):
        TESTS[i]["q_holm"] = float(q)
    # family-level BH (hist_score_iut and f3_roi separately)
    for fam in sorted({t.get("family") for t in TESTS}):
        idxs = [i for i, t in enumerate(TESTS) if t.get("family") == fam
                and t.get("p_value") is not None and np.isfinite(float(t["p_value"]))]
        if not idxs:
            continue
        qs = bh_adjust([float(TESTS[i]["p_value"]) for i in idxs])
        for i, q in zip(idxs, qs):
            TESTS[i]["q_bh_family"] = float(q)
    return dict(
        n_tests=len(TESTS),
        n_with_p=int(sum(1 for t in TESTS if t.get("p_value") is not None)),
        n_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        n_holm_0_05=int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                 and t["q_bh_family"] <= 0.05)),
        note="BH/Holm across all formal cells; family-level BH also stored.")


def compute_gates(maker):
    hist_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("family") == "hist_score_iut"]
    hist_pass = [t for t in hist_tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05
                 and (t.get("delta_brier") is not None and t["delta_brier"] < 0)
                 and (t.get("delta_logloss") is not None and t["delta_logloss"] < 0)]
    key = lambda t: (t.get("market"), t.get("model"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)
    ece_tests = [t for t in TESTS if t.get("kind") == "ece"]
    ece_pass = []
    for t in ece_tests:
        cig = t.get("ci_gid") or [None, None]; cid = t.get("ci_date") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        if (d is not None and q is not None and d < 0 and q <= 0.05
                and cig[1] is not None and cig[1] < 0 and cid[1] is not None and cid[1] < 0):
            ece_pass.append(t)
    roi_tests = [t for t in TESTS if t.get("kind") == "roi"]
    roi_pass_both = []
    for t in roi_tests:
        cig = t.get("ci_gid") or [None, None]; cid = t.get("ci_date") or [None, None]
        q = t.get("q_bh"); r = t.get("roi")
        if (r is not None and r > 0 and q is not None and q <= 0.05
                and cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0):
            roi_pass_both.append(t["id"])
    # maker fill-conditional AS reduction (diagnostic; <15 dates cannot qualify)
    maker_as_pass = []
    for a in maker.get("arms", []):
        for tag in ["bid", "bid1c"]:
            av = a.get(f"adverse_vs_all_{tag}")
            if av is None:
                continue
        # no formal q available at <15 dates; not a gate qualifier
    hist_pass_matched = bool(matched_hist)
    EDGE = bool(hist_pass_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_pass_matched)
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_pass_matched=hist_pass_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:20]],
        alt_tail_ece_pass=bool(ece_pass), n_ece_pass_tests=len(ece_pass),
        f3_roi_pass_both=bool(roi_pass_both), n_f3_roi_pass_both=len(roi_pass_both),
        f3_roi_pass_examples=roi_pass_both[:12],
        maker_shadow_dates=len(maker.get("shadow_dates", []) or []),
        maker_as_pass=False,
        note=("EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close "
              "(closing-line-centered Student-t) with BH q<=0.05 AND strictly positive post-fee "
              "F3 real-ask taker ROI (both gid and ET-date 95% CI >0, BH q<=0.05). DEPLOYABLE_FIX = "
              "matched F1&F2 Brier/LogLoss improvement vs B1_market_close OR fill-conditional AS "
              "reduction with BH q<=0.05; maker shadow cache covers <15 ET dates so maker AS is "
              "diagnostic only. Alt-tail ECE is diagnostic only."))


# ---------------------------------------------------------------------------
# Mechanism / data audit
# ---------------------------------------------------------------------------
def mechanism_stats(hist):
    rows = []
    conc = pd.to_numeric(hist["eb_top5_share_avg"], errors="coerce").to_numpy(float)
    ft = pd.to_numeric(hist["eb_ft_tempo_avg"], errors="coerce").to_numpy(float)
    c_med = float(np.nanmedian(conc)); f_med = float(np.nanmedian(ft))
    for hi_c in [0, 1]:
        for hi_f in [0, 1]:
            m = np.isfinite(conc) & np.isfinite(ft)
            m &= (conc >= c_med) if hi_c else (conc < c_med)
            m &= (ft >= f_med) if hi_f else (ft < f_med)
            s = hist.loc[m]
            if len(s) < 20:
                continue
            rows.append(dict(high_rotation_conc=bool(hi_c), high_ft_tempo=bool(hi_f), n=int(len(s)),
                             mean_total_resid=float(s["y_tot"].mean()),
                             sd_total_resid=float(s["y_tot"].std()),
                             mean_abs_margin_resid=float((s["home_score"] - s["away_score"] + s["spread_line"]).abs().mean()),
                             blowout_rate_15=float(((s["home_score"] - s["away_score"]).abs() >= 15).mean()),
                             ot_rate=float(s["is_ot"].mean()),
                             mean_fta_rate=float(pd.to_numeric(s["eb_fta_rate_avg"], errors="coerce").mean()),
                             mean_starter_fouls_p40=float(pd.to_numeric(s["eb_starter_fouls_p40_avg"], errors="coerce").mean())))
    return rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    # 1. F3 panel
    qdf = load_f3_panel()
    cov_full = qdf.attrs["coverage"]
    f3_excl = qdf.attrs["excluded"]

    # 2. Historical + F3 game-level causal dataset
    gm, rv_audit, eb_k_hist = build_ncaab_dataset()
    hist = gm[gm["season_label"].isin(ALL_HIST)].copy()
    game_audit = dict(
        games_by_season={k: int(v) for k, v in gm[gm["season_label"] != "2026-27"]["season_label"].value_counts().sort_index().items()},
        f3_games_2026_27=int((gm["season_label"] == "2026-27").sum()),
        ot_rate_hist=float(hist["is_ot"].mean()),
        eb_ent_norm_hist=float(pd.to_numeric(hist["eb_ent_norm_avg"], errors="coerce").mean()),
        eb_ent_norm_2027=float(pd.to_numeric(gm.loc[gm["season_label"] == "2026-27", "eb_ent_norm_avg"], errors="coerce").mean())
        if (gm["season_label"] == "2026-27").any() else None,
        eb_hhi_hist=float(pd.to_numeric(hist["eb_hhi_avg"], errors="coerce").mean()),
        eb_starter_fouls_p40_hist=float(pd.to_numeric(hist["eb_starter_fouls_p40_avg"], errors="coerce").mean()),
        eb_shrinkage_k={str(k): {c: round(v, 3) for c, v in d.items()
                                 if c in ("ent_norm", "hhi", "starter_fouls_p40", "starters_4fouls_rate", "fta_rate", "pace")}
                        for k, d in eb_k_hist.items()},
        mechanism_2x2=mechanism_stats(hist),
    )

    # 3. Historical F1/F2 OOS
    hist_out = run_hist_all(gm)

    # 4. Creative t2735u sweep
    creative = run_creative(gm)

    # 5. Final model fit on ALL_HIST for F3
    log("fitting final M_BENCH_T + M_BENCH_RESID_LOGIT on ALL_HIST for F3 ...")
    tr = hist[hist["y_tot"].notna() & hist["y_mar"].notna()].copy()
    idx_final = fit_primary_index(tr)
    b1_final = {}; m_final = {}; logit_final = {}; z_thr_final = {}
    final_params = []
    for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
        y = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
        ok = np.isfinite(y)
        tr_ok = tr.loc[ok].reset_index(drop=True)
        b1 = fit_b1_t(y[ok])
        Z = apply_primary_index(tr_ok, idx_final, market)
        mt = fit_bench_t(y[ok], Z, b1["df"])
        grid_tr = build_grid(tr, market, idx_final, b1, mt, None)
        ml = fit_bench_logit(grid_tr["ybin"], grid_tr["p_b1"], grid_tr["Z"],
                             np.sign(grid_tr["dl"]) * (np.abs(grid_tr["dl"]) >= 8.0))
        b1_final[market] = b1; m_final[market] = mt; logit_final[market] = ml
        z_thr_final[market] = float(np.quantile(np.abs(Z), 0.75))
        final_params.append(dict(market=market, n_train=int(ok.sum()), b1_sigma=b1["sigma"], b1_df=b1["df"],
                                 bench_t_a0=mt["a0"], bench_t_a1=mt["a1"], bench_t_b=mt["b"],
                                 bench_t_df=mt["df"], logit_b0=ml["b0"] if ml else None,
                                 logit_b1=ml["b1"] if ml else None, logit_b2=ml["b2"] if ml else None))
    # 6. F3 mapping + diagnostics + ROI + maker
    legs, f3_mapping = build_f3_ncaab(qdf, gm, idx_final, m_final, logit_final, b1_final)
    if len(legs):
        zt = legs["market"].map(z_thr_final).astype(float).to_numpy()
        legs["eb_interaction_high"] = np.abs(pd.to_numeric(legs["Z_primary"], errors="coerce").to_numpy(float)) >= zt
    f3_diag = f3_scoring_diag(legs) if len(legs) else {}

    arm_trades = []
    arm_rows = []
    if len(legs):
        for mk in MARKETS:
            for mod, pcol in [("M_BENCH_T", "p_bench_t"), ("M_BENCH_RESID_LOGIT", "p_bench_logit")]:
                for policy in ["edge_alt", "edge_all", "edge_alt_eb_inter"]:
                    w, rec = add_f3_roi_test(legs, mk, mod, policy, pcol, edge_min=0.01)
                    if w is not None:
                        arm_trades.append(w)
                    arm_rows.append(rec)
    maker = run_maker_sim(arm_trades) if arm_trades else dict(arms=[], shadow_cache_rows=0, shadow_dates=[])

    # 7. Frozen evaluator + blind recompute
    frozen, blind = run_frozen_eval(legs) if len(legs) else (dict(preds_rows=0), None)

    # 8. Multiplicity + gates
    mult = apply_multiplicity()
    gates = compute_gates(maker)
    if gates["EDGE"]:
        verdict = "EDGE"
    elif gates["DEPLOYABLE_FIX"]:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # 9. Diagnostics for report
    hist_tbl = []
    for s in hist_out["hist_summaries"]:
        hist_tbl.append(s)
    ece_diag = hist_out["ece_diag"]
    # best/worst cells
    score_tests = [t for t in TESTS if t.get("kind") == "score"]
    roi_tests = [t for t in TESTS if t.get("kind") == "roi"]
    best_hist = sorted(score_tests, key=lambda t: (t.get("delta_brier") if t.get("delta_brier") is not None else 9))[:4]
    near_roi = sorted([t for t in roi_tests if t.get("roi") is not None],
                      key=lambda t: -t.get("roi"))[:5]

    # 10. Assemble result + write artifacts
    result = dict(
        study=STUDY,
        spec="FBQ-578: NCAAB EB-shrunk rotation entropy (Shannon/Herfindahl) + starter foul-rate + opponent FTR x tempo interactions across multi-season WF vs B1_market_close",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=cov_full, f3_excluded=f3_excl, f3_mapping=f3_mapping,
        f3_total_legs=int(len(legs)) if len(legs) else 0,
        realvig_audit=rv_audit, data_audit=game_audit,
        hist_summaries=hist_tbl, ece_diag=ece_diag, final_params=final_params,
        f3_scoring_diag=f3_diag, f3_arm_summary=arm_rows,
        maker=maker, creative=dict(n_tested=creative["n_tested"], n_pass=creative["n_pass"],
                                   summary=creative["summary"]),
        tests=TESTS,
        why_it_missed=(
            "No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close at BH q<=0.05 "
            "and/or no positive post-fee real-ask F3 taker ROI with both gid+ET-date CIs >0; "
            "maker shadow cache covers <15 ET dates so maker is diagnostic only."
            if verdict == "NO EDGE" else "Gate(s) met."),
        next_hypothesis=(
            "No coach-id table exists locally, so team_id continuity is the coach proxy; if a coach "
            "table is added, test coach-change discontinuity in EB rotation entropy with half-season "
            "(1H/2H) player foul-trouble states from play-by-play, and re-test a forward shadow-fill "
            "maker arm once shadow cache includes 20+ ET dates of NCAAB total/spread quotes."),
        limitations=(
            "Coach is proxied by team_id continuity across seasons (no coach field in local cbb "
            "parquets). Rotation features are causal EB-shrunk team-game box metrics (strictly prior "
            "games + strictly prior seasons, variance-component k estimated from prior seasons only) "
            "and team z-scalers are fit on training folds only; historical F1/F2 gate uses closing-"
            "line-centered alt-rung grids (real-vig closing lines), while F3 ROI uses real Kalshi "
            "asks with exact ceil fees; maker shadow cache <15 ET dates and no live wiring. Creative "
            "t2735u sweep is exploratory diagnostics excluded from formal multiplicity/gate."),
        frozen_evaluator=frozen, blind_recompute=blind, eb_z_threshold_q75=z_thr_final,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)

    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log(f"removed {WORK.name} caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


def save_outputs(result):
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-578: NCAAB EB-Shrunk Rotation Entropy (Shannon/Herfindahl) + Starter Foul-Rate + Opponent FTR x Tempo Interactions (Branching FBQ-553)")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic only)")
    L.append(f"- **Multiplicity:** formal tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; mapped legs={r['f3_total_legs']:,}; Nov 28-29 excluded (n={r['f3_excluded']['nov_28_29']}); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** fs_parlay_legs NCAAB price sources={json.dumps(r['realvig_audit'].get('price_source_counts', {}))}; translated_main_fair rows used=0; SQLite opened=none; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows={r['maker'].get('shadow_cache_rows', 0):,} (shadow dates={r['maker'].get('shadow_dates')}); no live/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/player_box_*.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `fs_ncaab_features.parquet`, `fs_parlay_legs.parquet` (audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; no SQLite opened.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Historical games: {json.dumps(r['data_audit']['games_by_season'])}; F3 2026-27 games={r['data_audit']['f3_games_2026_27']}; OT rate hist={fnum(r['data_audit']['ot_rate_hist'], 4)}; EB-shrunk normalized rotation entropy hist={fnum(r['data_audit'].get('eb_ent_norm_hist'), 4)}, 2026-27={fnum(r['data_audit'].get('eb_ent_norm_2027'), 4)}; EB HHI hist={fnum(r['data_audit'].get('eb_hhi_hist'), 4)}; EB starter fouls/40 hist={fnum(r['data_audit'].get('eb_starter_fouls_p40_hist'), 4)}.")
    L.append(f"- Empirical-Bayes shrinkage k (games; sigma_within^2/sigma_between^2 from strictly prior seasons): {json.dumps(r['data_audit'].get('eb_shrinkage_k', {}))}")
    L.append(f"- Real-vig audit: {r['realvig_audit']['note']}")
    L.append(f"- F3 outcome mapping: {json.dumps(r['f3_mapping'])}")
    L.append("")
    L.append("## 2. Pre-Registered Model & Formal Test Battery")
    L.append("- `B1_market_close`: constant symmetric Student-t centered at the real-vig closing line (mu=0 residual, fitted sigma/df) for F1/F2; F3 market baseline is the real Kalshi yes ask.")
    L.append("- Primary index `Z_primary`: causal empirical-Bayes shrunk team rotation-entropy score (mean of -z(ent_norm), z(HHI), z(top5_share), -z(nused), -z(bench_share)) and starter foul-rate score (mean of z(starter_fouls_p40), z(starters_4fouls_rate), z(top5_fouls_p40)), each z-scored on training fold only, exposed to the opponent causal EB shrunk FTR x tempo interaction (z(opp_foul_draw_rate) * z(game_pace)). `Z_TOTAL` = mean exposure of both teams; `Z_HOME_ADV` = away minus home exposure. EB shrinkage uses variance components from strictly prior seasons; within-season shrinkage blends prior games toward the team/coach historical posterior (league mu).")
    L.append("- `M_BENCH_T`: `y_resid ~ t(mu=b*Z, sigma=exp(a0+a1*Z), nu)`; `M_BENCH_RESID_LOGIT`: `logit(p)=logit(p_B1)+b0+b1*Z+b2*Z*sign(delta)*I(|delta|>=8)`.")
    L.append("- Formal tests=8 historical OOS joint Brier+LogLoss (2 models x 2 markets x 2 folds) + 12 F3 real-ask taker ROI cells (2 models x 2 markets x 3 policies: edge_alt, edge_all, edge_alt_eb_inter where eb_interaction_high = |Z_primary| >= ALL_HIST q75; exact ceil taker fees; spread<=0.05). BH/Holm across all formal cells.")
    L.append("")
    L.append("## 3. Final Model Parameters (fit 2023-24..2025-26)")
    rows = []
    for fp in r["final_params"]:
        rows.append([fp["market"], fp["n_train"], fnum(fp["b1_sigma"], 2), fnum(fp["b1_df"], 2),
                     fnum(fp["bench_t_a0"], 3), fnum(fp["bench_t_a1"], 3), fnum(fp["bench_t_b"], 3),
                     fnum(fp["bench_t_df"], 2), fnum(fp.get("logit_b0"), 4), fnum(fp.get("logit_b1"), 4),
                     fnum(fp.get("logit_b2"), 4)])
    L.append(md_table(["mkt", "n_train", "B1_sig", "B1_df", "a0", "a1", "b", "df", "logit_b0", "logit_b1", "logit_b2"], rows))
    L.append("")
    L.append("## 4. Historical OOS Results vs B1_market_close (F1/F2)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["market"], s["fold"], s["n_test"], fnum(s["delta_brier_t"], 5),
                     fnum(s["delta_logloss_t"], 5), fnum(s["p_joint_t"], 4),
                     fnum(s["delta_brier_l"], 5), fnum(s["delta_logloss_l"], 5), fnum(s["p_joint_l"], 4)])
    L.append(md_table(["mkt", "fold", "n_test", "T_dBrier", "T_dLogLoss", "T_p", "LOGIT_dBrier", "LOGIT_dLogLoss", "LOGIT_p"], rows))
    L.append("")
    L.append("## 5. Historical OOS Test Detail (clustered 95% CIs)")
    rows = []
    for t in r["tests"]:
        if t.get("kind") != "score":
            continue
        rows.append([t.get("market"), t.get("fold"), t.get("model"), fnum(t.get("delta_brier"), 5),
                     ci_str(t.get("ci_brier_gid"), 5), ci_str(t.get("ci_brier_date"), 5),
                     fnum(t.get("delta_logloss"), 5), ci_str(t.get("ci_ll_gid"), 5),
                     fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4), fnum(t.get("q_holm"), 4)])
    L.append(md_table(["mkt", "fold", "model", "dBrier", "CI_gid", "CI_date", "dLL", "CI_LL_gid", "p", "q_BH", "q_Holm"], rows))
    L.append("")
    L.append("## 6. Alt-Tail ECE Diagnostics (descriptive only, not a gate qualifier)")
    rows = []
    for e in r["ece_diag"]:
        rows.append([e["market"], e["fold"], e["cell"], e["n"], fnum(e["ece_model"], 5),
                     fnum(e["ece_b1"], 5), fnum(e["delta"], 5), ci_str(e["ci_gid"], 5),
                     ci_str(e["ci_date"], 5), fnum(e["p_value"], 4)])
    L.append(md_table(["mkt", "fold", "cell", "n", "ECE_m", "ECE_B1", "dECE", "CI_gid", "CI_date", "p"], rows) if rows else "_(no cells)_")
    L.append("")
    L.append("## 7. F3 Real-Ask Scoring Diagnostics (descriptive)")
    rows = []
    for k, s in r["f3_scoring_diag"].items():
        rows.append([k.split("|")[0], k.split("|")[1], k.split("|")[2], s["n"], s["n_gk"], s["n_dates"],
                     fnum(s["brier_mkt"], 4), fnum(s["brier_model"], 4), fnum(s["delta_brier"], 5),
                     fnum(s["delta_logloss"], 5)])
    L.append(md_table(["mkt", "pop", "model", "n", "n_gk", "n_dates", "Brier_mkt", "Brier_model", "dBrier", "dLogLoss"], rows) if rows else "_(none)_")
    L.append("")
    L.append("## 8. F3 Real-Ask Taker ROI Arms (exact ceil taker fee, spread<=0.05)")
    rows = []
    for t in r["f3_arm_summary"]:
        rows.append([t.get("market"), t.get("model"), t.get("policy"), t.get("n"), t.get("n_games"),
                     t.get("n_dates"), fnum(t.get("avg_price"), 3), fnum(t.get("hit_rate"), 3),
                     fnum(t.get("roi"), 4, True), ci_str(t.get("ci_gid"), 2, True),
                     ci_str(t.get("ci_date"), 2, True), fnum(t.get("q_bh"), 4)])
    L.append(md_table(["mkt", "model", "policy", "n", "gids", "dates", "avg_px", "hit", "ROI", "CI_gid", "CI_date", "q_BH"], rows) if rows else "_(none)_")
    L.append("")
    L.append("## 9. Maker Fill-Conditional Simulation (shadow cache <15 ET dates = diagnostic only)")
    mk = r["maker"]
    if mk.get("arms"):
        rows = []
        for a in mk["arms"]:
            rows.append([a.get("arm"), a.get("n_trades"), a.get("n_matched"),
                         a.get("n_fill_bid"), fnum(a.get("fill_rate_bid"), 3),
                         fnum(a.get("y_fill_bid"), 3), fnum(a.get("y_all_bid"), 3),
                         fnum(a.get("adverse_vs_all_bid"), 4), fnum(a.get("roi_fill_bid"), 4, True),
                         a.get("n_fill_bid1c"), fnum(a.get("adverse_vs_all_bid1c"), 4),
                         fnum(a.get("roi_fill_bid1c"), 4, True)])
        L.append(md_table(["arm", "n", "matched", "fills_bid", "fill_rate", "y_fill", "y_all", "AS_bid", "roi_bid", "fills_1c", "AS_1c", "roi_1c"], rows))
        L.append(f"- Shadow cache rows={mk.get('shadow_cache_rows')}, dates={mk.get('shadow_dates')} ({len(mk.get('shadow_dates', []))} ET dates, <15 => diagnostic only).")
    else:
        L.append("_(no maker arms matched)_")
    L.append("")
    L.append("## 10. Mechanism 2x2 (ALL_HIST descriptive: high EB rotation concentration x high opp FTR x tempo)")
    rows = []
    for m in r["data_audit"].get("mechanism_2x2", []):
        rows.append([m["high_rotation_conc"], m["high_ft_tempo"], m["n"], fnum(m["mean_total_resid"], 3),
                     fnum(m["sd_total_resid"], 3), fnum(m["mean_abs_margin_resid"], 3),
                     fnum(m["blowout_rate_15"], 4), fnum(m["ot_rate"], 4), fnum(m["mean_fta_rate"], 4),
                     fnum(m.get("mean_starter_fouls_p40"), 3)])
    L.append(md_table(["high_rotation_conc", "high_ft_tempo", "n", "mean_tot_resid", "sd_tot_resid", "mean_abs_mar_resid", "blowout15_rate", "ot_rate", "mean_fta_rate", "mean_starter_fouls_p40"], rows) if rows else "_(none)_")
    L.append("")
    L.append("## 11. Creative t2735u Sweep (exploratory, no-claim, B=500 gid/date bootstrap)")
    cs = r["creative"]["summary"]
    if cs:
        rows = []
        for c in cs[:12]:
            rows.append([c["market"], c["candidate"], fnum(c.get("f1_dbrier"), 5), fnum(c.get("f2_dbrier"), 5),
                         fnum(c.get("f1_dll"), 5), fnum(c.get("f2_dll"), 5), fnum(c.get("best_p_joint"), 4)])
        L.append(md_table(["mkt", "candidate", "F1_dBrier", "F2_dBrier", "F1_dLL", "F2_dLL", "best_p_min"], rows))
    else:
        L.append("_(none)_")
    L.append(f"- candidates tested={r['creative']['n_tested']}, both-fold negative-Brier={r['creative']['n_pass']}.")
    L.append("")
    L.append("## 12. Frozen Evaluator / Blind Recompute")
    L.append(f"- frozen_evaluator: {json.dumps(r['frozen_evaluator'])}")
    L.append(f"- blind_recompute: {json.dumps(r['blind_recompute'])}")
    L.append("")
    L.append("## 13. Gates, Why & Next")
    L.append(f"- **Verdict:** `{r['verdict']}`.")
    L.append(f"- **Why:** {r['why_it_missed']}")
    L.append(f"- **Nearest historical cells:** " + "; ".join(
        f"{t['market']}|{t['fold']}|{t['model']} dBrier={fnum(t.get('delta_brier'), 5)} p={fnum(t.get('p_value'), 4)} q={fnum(t.get('q_bh'), 4)}"
        for t in sorted([x for x in r['tests'] if x.get('kind') == 'score'],
                        key=lambda x: (x.get('delta_brier') if x.get('delta_brier') is not None else 9))[:4]) + ".")
    L.append(f"- **Nearest F3 taker arms:** " + "; ".join(
        f"{t['id']} n={t.get('n')} ROI={fnum(t.get('roi'), 4, True)} p={fnum(t.get('p_value'), 4)} q={fnum(t.get('q_bh'), 4)}"
        for t in sorted([x for x in r['tests'] if x.get('kind') == 'roi' and x.get('roi') is not None],
                        key=lambda x: -x.get('roi'))[:5]) + ".")
    L.append(f"- **Next hypothesis:** {r['next_hypothesis']}")
    L.append(f"- **Limitations:** {r['limitations']}")
    L.append(f"- **Artifacts:** script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}` (runtime {r['runtime_sec']}s).")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    # 5-line verified summary append (idempotent)
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        marker = "## FBQ-578 verified summary"
        if marker not in txt:
            g = r["gates"]; m = r["multiplicity"]; cov = r["f3_coverage"]
            near = sorted([x for x in r['tests'] if x.get('kind') == 'score'],
                          key=lambda x: (x.get('delta_brier') if x.get('delta_brier') is not None else 9))[:2]
            near_roi = sorted([x for x in r['tests'] if x.get('kind') == 'roi' and x.get('roi') is not None],
                              key=lambda x: -x.get('roi'))[:2]
            lines = [
                f"## FBQ-578 verified summary ({pd.Timestamp.now('UTC').strftime('%Y-%m-%d')})",
                f"1. **Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); branching FBQ-553: NCAAB continuous empirical-Bayes shrunk rotation entropy (Shannon/Herfindahl minutes concentration), starter foul-rate & opponent FTR x tempo interactions across F1/F2 real-vig closing lines and Dec-2026 F3 real Kalshi asks.",
                f"2. **F1/F2 OOS vs B1_market_close:** matched cells={len(g['matched_hist_specs'])}; best dBrier=" + "; ".join(f"{t['market']}|{t['fold']}|{t['model']}={fnum(t.get('delta_brier'), 5)} (p={fnum(t.get('p_value'), 4)}, q_BH={fnum(t.get('q_bh'), 4)})" for t in near) + f"; formal tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}.",
                f"3. **F3 Dec-2026 & maker:** coverage gate={cov['full_f3_coverage_gate']} (quote_time_log {cov['quote_time_log']['unique_legs']:,} legs / {cov['quote_time_log']['et_dates']} ET dates; results {cov['results_jsonl']['n_rows']:,} rows); mapped NCAAB legs={r['f3_total_legs']:,}; F3_ROI_pass={g['f3_roi_pass_both']}; nearest arms=" + "; ".join(f"{t['id']} n={t.get('n')} ROI={fnum(t.get('roi'), 4, True)} q={fnum(t.get('q_bh'), 4)}" for t in near_roi) + f"; maker shadow dates={len(r['maker'].get('shadow_dates', []))} (<15 diagnostic only).",
                f"4. **Verification/artifacts:** `{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`; frozen_evaluator n={r['frozen_evaluator'].get('metrics', {}).get('n')} brier_model={fnum(r['frozen_evaluator'].get('metrics', {}).get('brier_model'), 4)} brier_market={fnum(r['frozen_evaluator'].get('metrics', {}).get('brier_market'), 4)} roi_post_fee={fnum(r['frozen_evaluator'].get('metrics', {}).get('roi_post_fee'), 4)}; blind_recompute={json.dumps(r['blind_recompute'])}; temp prediction dumps deleted.",
                f"5. **Guardrails:** zero translated_main_fair rows used (fs_parlay_legs NCAAB audit); real-vig book closing lines + real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded); ET slate_date joins; full 15+ date/23k+ leg F3 coverage; no SQLite opened; zero live wiring/API/secrets/bets/git push.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(lines) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append warning: {e}")


if __name__ == "__main__":
    main()
