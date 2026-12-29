#!/usr/bin/env python3
"""FBQ-600: NCAAB Close-Spread (|spread|<=4.5) Free-Throw % Asymmetry:
Elite-FT Favorite Closing Out Foul-Game Covers & Alt-Overs.

Research only. Read-only derived parquet/JSON inputs (no SQLite opened).
Maker fill simulation uses fbq404_work/shadow_sim.parquet via
maker_fill_simulator.py (CoS-064 Guardrail 3). Zero live wiring, no bets,
no DB writes, no secrets, no git push. All new files stay under
research/freebuff_runs/. Intermediate work cache is deleted at the end.

Model (pre-registered):
  Universe: games with real-vig closing |spread| <= 4.5 (close games).
  Baseline B1_market_close: Student-t(0, sigma_b1, nu_b1) residual around the
    real-vig closing total/spread line, fitted on the training-fold close games.
  M_FT_SHIFT (primary): location shift of the B1 Student-t residual:
    y_i ~ t(mu_i, sigma_b1, nu_b1), mu_i = b0 + b1 * ft_gap_z_i,
    ft_gap = favorite 10-game shrunk FT% - underdog 10-game shrunk FT%
    (strictly pre-tip causal rolling priors z-scored on training fold only).
  M_FT_ASYM_MS (creative t2735u variant): B1-anchored location-scale t:
    mu_i = X_i b (ft_gap, gap10>=10pp, rotation FT gap, favorite close-game FTA,
    favorite opponent fouls drawn, avg FT%, FTA-rate gap),
    sigma_i = sigma_b1 * exp(W_i g) (|ft_gap|, close-game FTA exposure).
  Historical OOS pseudo-legs (close games only):
    total: alt-OVER offsets +4,+6,+8,+10,+12,+14 above the close total;
    spread: favorite alt-cover at -3.5 and -5.5 (favorite giving 3.5/5.5 pts).
  F3 Dec-2026: real Kalshi NCAAMB total/spread asks (spread<=0.05, exact ceil
    taker fee, DNP excluded, ET slate_date, Nov 28-29 excluded), mapped to CBB
    final games and filtered to close-spread games; total alt-OVER legs and
    favorite alt-cover -3.5/-5.5 legs. Benchmarked vs BOTH B1 and Kalshi mid.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import pickle
import re
import shutil
import subprocess
import time
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, expit
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-600"
STEM = "fbq600_ncaab_close_spread_ft_pct_gap_late_foul_game_cover"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq600_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
F3_CACHE = WORK / "f3_panel.pkl"

SEED = 6002026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
CLOSE_MAX = 4.5
FT_PRIOR_K = 20.0
FT_PRIOR_P = 0.72
RIDGE = 2.0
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
MODELS = ["M_FT_SHIFT", "M_FT_ASYM_MS"]
PRIMARY_MODEL = "M_FT_SHIFT"
F3_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
OFFSETS_TOTAL = np.array([4.0, 6.0, 8.0, 10.0, 12.0, 14.0])
ALT_SPREAD_LINES = np.array([3.5, 5.5])
FEATURE_COLS = ["ft_gap", "gap10", "rot_gap", "fav_close_fta", "fav_foul_drawn",
                "ft_avg", "fta_gap", "pace_avg", "abs_ft_gap", "close_fta_avg"]
SCALE_COLS = list(FEATURE_COLS)


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return "-"
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{100.0*v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0*ci[0]:+.{nd}f}%, {100.0*ci[1]:+.{nd}f}%]"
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
        np.add.at(N, (codes, bins), 1.0); np.add.at(S, (codes, bins), p)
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
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), point=float(point), n_clusters=int(C))


def ece_10bin(p, y):
    p = np.clip(np.asarray(p, float), 0, 1); y = np.asarray(y, float)
    bins = np.clip(np.floor(p * 10), 0, 9).astype(int)
    out = 0.0
    for b in range(10):
        m = bins == b
        if m.sum() > 0:
            out += abs(float(p[m].mean() - y[m].mean())) * float(m.sum()) / len(y)
    return out


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


TESTS = []
ECE_DIAG = []
_SEED_CTR = [0]


# ---------------------------------------------------------------------------
# F3 real Kalshi panel (quote_time_log + results.jsonl, ET slate_date)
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


def load_f3_panel(force=False):
    if F3_CACHE.exists() and not force and os.environ.get("FBQ600_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pickle.load(fh)
            log(f"loaded F3 cache rows={len(d['qdf']):,} dates={d['qdf']['sd'].nunique()}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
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
    out = dict(cov_full=coverage, cov_series=cov_series, qdf=qdf,
               n_no_res_dropped=int(n_no_res), n_excluded_nov=int(n_excluded_nov))
    with open(F3_CACHE, "wb") as fh:
        pickle.dump(out, fh)
    log(f"F3 NCAAB panel rows={len(qdf):,} dates={qdf['sd'].nunique()} series={cov_series}")
    return out


# ---------------------------------------------------------------------------
# Causal NCAAB close-spread dataset: pre-tip rolling team/player priors
# ---------------------------------------------------------------------------
ROLL_MEAN_COLS = ["ft_pct", "fta_rate", "fouls_poss", "pace", "rot10", "bench_share",
                  "top7_share", "nused", "close_rate", "close_fta_mean", "fta_per_game",
                  "opp_fouls_poss"]


def _rolling_team_priors(tb):
    """Strictly pre-tip rolling priors over each team's previous 10 games."""
    tb = tb.sort_values(["team_id", "start_utc", "game_id"]).reset_index(drop=True)
    n = len(tb)
    out = {c + "_roll": np.full(n, np.nan) for c in ROLL_MEAN_COLS}
    for extra in ["ft_shrunk_roll", "rot_ft_roll", "close_ft_roll", "starter_ft_roll"]:
        out[extra] = np.full(n, np.nan)
    vals = {c: tb[c].to_numpy(float) for c in
            ["ft_pct", "fta_rate", "fouls_poss", "pace", "rot10", "bench_share", "top7_share",
             "nused", "is_close", "fta", "opp_fouls_poss", "ftm", "top7_ftm", "top7_fta",
             "starter_ftm", "starter_fta"]}
    for _, idx in tb.groupby("team_id", sort=False).indices.items():
        idx = np.asarray(idx)
        for pos in range(1, len(idx)):
            i = idx[pos]
            lo = max(0, pos - 10)
            sl = idx[lo:pos]
            # general prior-10 means
            for c in ROLL_MEAN_COLS:
                key = "is_close" if c == "close_rate" else ("fta" if c == "fta_per_game" else
                       ("fta" if c == "close_fta_mean" else c))
                if c == "close_fta_mean":
                    m = vals["is_close"][sl] > 0.5
                    v = vals["fta"][sl][m]
                    out[c + "_roll"][i] = float(np.mean(v)) if len(v) else np.nan
                else:
                    v = vals[key][sl]
                    v = v[np.isfinite(v)]
                    out[c + "_roll"][i] = float(np.mean(v)) if len(v) else np.nan
            # shrunk overall FT%
            s_ftm = np.nansum(vals["ftm"][sl]); s_fta = np.nansum(vals["fta"][sl])
            out["ft_shrunk_roll"][i] = ((s_ftm + FT_PRIOR_K * FT_PRIOR_P) /
                                        (s_fta + FT_PRIOR_K)) if s_fta > 0 else np.nan
            # rotation (top-7 minute) FT%
            s_m = np.nansum(vals["top7_ftm"][sl]); s_a = np.nansum(vals["top7_fta"][sl])
            out["rot_ft_roll"][i] = ((s_m + FT_PRIOR_K * FT_PRIOR_P) /
                                     (s_a + FT_PRIOR_K)) if s_a > 0 else np.nan
            # starter FT%
            s_m = np.nansum(vals["starter_ftm"][sl]); s_a = np.nansum(vals["starter_fta"][sl])
            out["starter_ft_roll"][i] = ((s_m + FT_PRIOR_K * FT_PRIOR_P) /
                                         (s_a + FT_PRIOR_K)) if s_a > 0 else np.nan
            # close-game FT% (prior close games only; require >=2 close games)
            mc = vals["is_close"][sl] > 0.5
            if mc.sum() >= 2:
                s_m = np.nansum(vals["ftm"][sl][mc]); s_a = np.nansum(vals["fta"][sl][mc])
                out["close_ft_roll"][i] = ((s_m + FT_PRIOR_K * FT_PRIOR_P) /
                                           (s_a + FT_PRIOR_K)) if s_a > 0 else np.nan
    for k, v in out.items():
        tb[k] = v
    return tb


def build_ncaab_dataset():
    log("building causal NCAAB dataset (player-box rotation + team-box priors + closing lines) ...")
    con = duckdb.connect()
    pb_files = "[" + ",".join("'" + str(CBB_DIR / f"player_box_{y}.parquet") + "'" for y in [2024, 2025, 2026, 2027]) + "]"
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'" for y in [2024, 2025, 2026, 2027]) + "]"
    pbagg = con.execute(f"""
        WITH pb AS (
            SELECT game_id, team_id, minutes, fouls, points, starter,
                   free_throws_made AS ftm, free_throws_attempted AS fta,
                   ROW_NUMBER() OVER (PARTITION BY game_id, team_id ORDER BY minutes DESC) rn
            FROM read_parquet({pb_files}, union_by_name=True)
            WHERE season IN (2024, 2025, 2026, 2027)
              AND minutes IS NOT NULL AND minutes > 0
        )
        SELECT game_id, team_id, sum(minutes) AS tot_min,
               sum(CASE WHEN starter THEN minutes ELSE 0 END) AS starter_min,
               sum(CASE WHEN NOT starter THEN minutes ELSE 0 END) AS bench_min,
               count(CASE WHEN minutes >= 10 THEN 1 END) AS rot10,
               count(*) AS nused, sum(fouls) AS fouls, sum(points) AS points,
               sum(CASE WHEN NOT starter THEN points ELSE 0 END) AS bench_points,
               sum(CASE WHEN rn <= 7 THEN minutes ELSE 0 END) AS top7_min,
               sum(CASE WHEN rn <= 7 THEN ftm ELSE 0 END) AS top7_ftm,
               sum(CASE WHEN rn <= 7 THEN fta ELSE 0 END) AS top7_fta,
               sum(CASE WHEN starter THEN ftm ELSE 0 END) AS starter_ftm,
               sum(CASE WHEN starter THEN fta ELSE 0 END) AS starter_fta
        FROM pb GROUP BY game_id, team_id
    """).df()
    tb = con.execute(f"""
        SELECT game_id, season, team_id, opponent_team_id, team_score, opponent_team_score,
               field_goals_made AS fgm, field_goals_attempted AS fga,
               free_throws_made AS ftm, free_throws_attempted AS fta,
               offensive_rebounds AS oreb, defensive_rebounds AS dreb, assists AS ast,
               turnovers AS tov, fouls, steals, blocks
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT game_id, season, game_day, start_utc, home_id, away_id, home_abbr, away_abbr,
               home_name, away_name, home_score, away_score, possessions, periods, neutral
        FROM read_parquet('{CBB_DIR / 'games.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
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

    ov = _am2imp(cl["over_odds"].to_numpy(float))
    un = _am2imp(cl["under_odds"].to_numpy(float))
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
    tb = tb[tb["team_score"].notna() & tb["opponent_team_score"].notna()
            & tb["possessions"].notna()].copy()
    for c in ["team_score", "opponent_team_score", "fgm", "fga", "ftm", "fta", "oreb", "dreb", "ast",
              "tov", "fouls", "steals", "blocks", "possessions", "periods"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    # opponent fouls (fouls drawn) from the opposing team-row in the same game
    opp = tb[["game_id", "team_id", "fouls"]].rename(columns={"team_id": "opponent_team_id", "fouls": "opp_fouls"})
    tb = tb.merge(opp, on=["game_id", "opponent_team_id"], how="left")
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    with np.errstate(divide="ignore", invalid="ignore"):
        tb["fta_rate"] = np.where(tb["fga"] > 0, tb["fta"] / tb["fga"], np.nan)
        tb["ft_pct"] = np.where(tb["fta"] > 0, tb["ftm"] / tb["fta"], np.nan)
        tb["fouls_poss"] = np.where(tb["possessions"] > 0, tb["fouls"] / tb["possessions"], np.nan)
        tb["opp_fouls_poss"] = np.where(tb["possessions"] > 0, tb["opp_fouls"] / tb["possessions"], np.nan)
        tb["pace"] = tb["possessions"]
    tb["margin_team"] = tb["team_score"] - tb["opponent_team_score"]
    tb["is_close"] = (tb["margin_team"].abs() <= 8.0).astype(float)
    tb = tb.merge(pbagg.drop(columns=["fouls", "points"], errors="ignore"), on=["game_id", "team_id"], how="left")
    with np.errstate(divide="ignore", invalid="ignore"):
        tb["bench_share"] = np.where(tb["tot_min"] > 0, tb["bench_min"] / tb["tot_min"], np.nan)
        tb["top7_share"] = np.where(tb["tot_min"] > 0, tb["top7_min"] / tb["tot_min"], np.nan)
    tb = _rolling_team_priors(tb)
    keep_cols = ["season", "game_id", "team_id", "is_home", "ft_pct_roll", "fta_rate_roll",
                 "fouls_poss_roll", "pace_roll", "rot10_roll", "bench_share_roll", "top7_share_roll",
                 "nused_roll", "close_rate_roll", "close_fta_mean_roll", "fta_per_game_roll",
                 "opp_fouls_poss_roll", "ft_shrunk_roll", "rot_ft_roll", "starter_ft_roll",
                 "close_ft_roll"]
    tm = tb[keep_cols].copy()
    h = (tm[tm["is_home"] == 1].drop(columns=["is_home", "team_id"])
         .rename(columns={c: c + "_h" for c in tm.columns if c not in ("season", "game_id", "team_id", "is_home")}))
    a = (tm[tm["is_home"] == 0].drop(columns=["is_home", "team_id"])
         .rename(columns={c: c + "_a" for c in tm.columns if c not in ("season", "game_id", "team_id", "is_home")}))
    games["game_day"] = games["game_day"].astype(str).str[:10]
    games = games[games["home_score"].notna() & games["away_score"].notna()].copy()
    gm = games.merge(closing[["game_id", "season", "total_line", "spread_line", "n_books"]],
                     on=["game_id", "season"], how="left")
    gm = gm.merge(h, on=["season", "game_id"], how="left").merge(a, on=["season", "game_id"], how="left")
    gm = gm[(gm["total_line"].notna() & gm["spread_line"].notna()) | (gm["season"] == 2027)].copy()
    gm["season_label"] = gm["season"].map(INV_SEASON)
    gm["gid"] = gm["game_id"].astype(str)
    gm["date"] = [utc_to_et_date(su) if pd.notna(su) else str(gd)[:10]
                  for su, gd in zip(gm["start_utc"], gm["game_day"])]
    gm["abs_spread"] = np.abs(pd.to_numeric(gm["spread_line"], errors="coerce").to_numpy(float))
    gm["close45"] = (gm["abs_spread"] <= CLOSE_MAX).astype(float)
    gm["is_ot"] = (pd.to_numeric(gm["periods"], errors="coerce") > 2)
    sp = pd.to_numeric(gm["spread_line"], errors="coerce").to_numpy(float)
    gm["home_fav"] = (sp <= 0.0)
    hf = gm["home_fav"].to_numpy(bool)

    def pick(col):
        hv = gm[col + "_h"].to_numpy(float)
        av = gm[col + "_a"].to_numpy(float)
        return np.where(hf, hv, av), np.where(hf, av, hv)

    fav_ft, dog_ft = pick("ft_shrunk_roll")
    fav_rot, dog_rot = pick("rot_ft_roll")
    fav_close_ft, dog_close_ft = pick("close_ft_roll")
    fav_close_fta, dog_close_fta = pick("close_fta_mean_roll")
    fav_fta, dog_fta = pick("fta_rate_roll")
    fav_fd, dog_fd = pick("opp_fouls_poss_roll")
    fav_ff, dog_ff = pick("fouls_poss_roll")
    fav_pace, dog_pace = pick("pace_roll")
    fav_cr, dog_cr = pick("close_rate_roll")
    fav_start, dog_start = pick("starter_ft_roll")
    gm["fav_ft"] = fav_ft; gm["dog_ft"] = dog_ft
    gm["ft_gap"] = fav_ft - dog_ft
    gm["abs_ft_gap"] = np.abs(gm["ft_gap"])
    gm["gap10"] = (gm["ft_gap"] >= 0.10).astype(float)
    gm["ft_avg"] = 0.5 * (fav_ft + dog_ft)
    gm["rot_gap"] = fav_rot - dog_rot
    gm["close_ft_gap"] = fav_close_ft - dog_close_ft
    gm["fav_close_fta"] = fav_close_fta
    gm["close_fta_avg"] = 0.5 * (fav_close_fta + dog_close_fta)
    gm["fta_gap"] = fav_fta - dog_fta
    gm["fav_foul_drawn"] = fav_fd
    gm["fav_fouls_poss"] = fav_ff
    gm["pace_avg"] = 0.5 * (fav_pace + dog_pace)
    gm["close_rate_avg"] = 0.5 * (fav_cr + dog_cr)
    gm["fav_starter_ft"] = fav_start
    gm["dog_starter_ft"] = dog_start
    gm["ft_gap_x_close_fta"] = gm["ft_gap"] * gm["close_fta_avg"]
    # outcomes
    hs = pd.to_numeric(gm["home_score"], errors="coerce").to_numpy(float)
    as_ = pd.to_numeric(gm["away_score"], errors="coerce").to_numpy(float)
    total = hs + as_
    margin_home = hs - as_
    fav_margin = np.where(hf, margin_home, -margin_home)
    tl = pd.to_numeric(gm["total_line"], errors="coerce").to_numpy(float)
    gm["total"] = total
    gm["margin"] = margin_home
    gm["fav_margin"] = fav_margin
    gm["fav_exp_margin"] = np.abs(sp)
    gm["y_tot"] = total - tl
    gm["y_fav"] = fav_margin - np.abs(sp)
    gm["y_mar"] = margin_home + sp
    hist = gm[gm["season_label"].isin(ALL_HIST)]
    hist_c = hist[hist["close45"] > 0.5]
    log(f"NCAAB games rows={len(gm):,} hist={hist['season_label'].value_counts().to_dict()} "
        f"hist_close45={len(hist_c):,} close45_rate={float(hist['close45'].mean()):.4f} "
        f"ft_gap_mean={np.nanmean(hist_c['ft_gap']):.4f} gap10_rate={np.nanmean(hist_c['gap10']):.4f} "
        f"frac_vig_gt1={rv_audit['closing_lines_frac_vig_gt_1']}")
    return gm, rv_audit


# ---------------------------------------------------------------------------
# Feature scaling + B1 / FT-shift models
# ---------------------------------------------------------------------------
def fit_scaler(df):
    X = df[SCALE_COLS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0); sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd)


def design_mats(df, sc):
    X = df[SCALE_COLS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, sc["med"][None, :])
    Z = np.clip((X - sc["mean"][None, :]) / sc["sd"][None, :], -5.0, 5.0)
    z = {c: Z[:, i] for i, c in enumerate(SCALE_COLS)}
    gap10 = pd.to_numeric(df["gap10"], errors="coerce").fillna(0.0).to_numpy(float)
    one = np.ones(len(df))
    X1 = np.column_stack([one, z["ft_gap"]])
    X2 = np.column_stack([one, z["ft_gap"], gap10, z["rot_gap"], z["fav_close_fta"],
                          z["fav_foul_drawn"], z["ft_avg"], z["fta_gap"]])
    W2 = np.column_stack([z["abs_ft_gap"], z["close_fta_avg"]])
    return dict(X1=X1, X2=X2, W2=W2, z=z)


def _log_t_pdf(y, mu, sig, nu):
    z = (y - mu) / sig
    return (digamma((nu + 1.0) / 2.0) - digamma(nu / 2.0) - 0.5 * np.log(nu * math.pi)
            - np.log(sig) - 0.5 * (nu + 1.0) * np.log1p(z * z / nu))


def fit_b1_t(y, maxiter=200):
    y = np.asarray(y, float); y = y[np.isfinite(y)]; n = len(y)
    sd0 = float(np.std(y)); sd0 = sd0 if sd0 > 1e-6 else 1.0

    def obj(theta):
        b0, ldf = theta
        df = 2.0 + math.exp(np.clip(ldf, -3.0, 6.0)); sig = math.exp(b0)
        z = y / sig; z2 = z * z; den = df + z2
        nll = (np.sum(b0 + 0.5 * (df + 1.0) * np.log1p(z2 / df))
               + n * (digamma(df / 2.0) - digamma((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi)))
        dl = 1.0 - (df + 1.0) * z2 / den
        dd = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                    + 0.5 * np.log1p(z2 / df)
                    - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        return float(nll), np.array([np.sum(dl), dd * (df - 2.0)])

    res = minimize(obj, [math.log(sd0), math.log(6.0)], jac=True, method="L-BFGS-B",
                   bounds=[(math.log(0.05), math.log(150.0)), (-1.0, 4.0)],
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-4})
    return dict(sigma=float(math.exp(res.x[0])), df=float(2.0 + math.exp(res.x[1])),
                converged=bool(res.success), n=int(n))


def fit_models(y, df, b1, maxiter=250):
    sc = fit_scaler(df)
    mats = design_mats(df, sc)
    y = np.asarray(y, float)
    sig0, nu = float(b1["sigma"]), float(b1["df"])
    # M_FT_SHIFT: 2-parameter location shift anchored at B1 scale/df
    def obj_shift(b):
        mu = mats["X1"] @ b
        return float(-np.sum(_log_t_pdf(y, mu, sig0, nu)) + 0.5 * 1e-3 * np.sum(b[1:] ** 2))
    r1 = minimize(obj_shift, np.zeros(2), method="L-BFGS-B",
                  bounds=[(-5.0, 5.0), (-5.0, 5.0)],
                  options={"maxiter": maxiter, "ftol": 1e-10})
    # M_FT_ASYM_MS: location + feature-driven log-scale, anchored at B1 scale/df
    p = mats["X2"].shape[1]; q = mats["W2"].shape[1]

    def obj_ms(th):
        b = th[:p]; g = th[p:]
        mu = mats["X2"] @ b
        ls = np.clip(mats["W2"] @ g, -1.5, 1.5)
        sig = sig0 * np.exp(ls)
        return float(-np.sum(_log_t_pdf(y, mu, sig, nu))
                     + 0.5 * RIDGE * (np.sum(b[1:] ** 2) + np.sum(g ** 2)))
    x0 = np.zeros(p + q)
    r2 = minimize(obj_ms, x0, method="L-BFGS-B",
                  bounds=[(-5.0, 5.0)] * p + [(-2.0, 2.0)] * q,
                  options={"maxiter": maxiter, "ftol": 1e-9})
    models = {
        "M_FT_SHIFT": dict(kind="shift", b=r1.x, sig0=sig0, nu=nu, converged=bool(r1.success),
                           iters=int(r1.nit), nll=float(-obj_shift(r1.x))),
        "M_FT_ASYM_MS": dict(kind="ms", b=r2.x[:p], g=r2.x[p:], sig0=sig0, nu=nu,
                             converged=bool(r2.success), iters=int(r2.nit),
                             nll=float(-obj_ms(r2.x))),
    }
    return dict(b1=b1, scaler=sc, models=models)


def predict_model(mk, mod, mats, delta):
    delta = np.asarray(delta, float)
    if mod["kind"] == "shift":
        mu = mats["X1"] @ mod["b"]
        sig = np.full(len(delta), float(mod["sig0"]))
    else:
        mu = mats["X2"] @ mod["b"]
        sig = float(mod["sig0"]) * np.exp(np.clip(mats["W2"] @ mod["g"], -1.5, 1.5))
    return tdist.sf((delta - mu) / sig, mod["nu"])


def predict_b1(b1, delta):
    return tdist.sf(np.asarray(delta, float) / b1["sigma"], b1["df"])


# ---------------------------------------------------------------------------
# Historical OOS fold evaluation (close-spread games, alt pseudo-legs)
# ---------------------------------------------------------------------------
def add_hist_score_test(market, fold, model, res, n_games, n_rows, rung):
    rec = dict(id=f"HIST|NCAAB|{market}|{fold}|{model}|joint_Brier+LogLoss|B1_market_close",
               part="hist", family="hist_score_iut", kind="score", sport="NCAAB", market=market,
               fold=fold, model=model, metric="joint_Brier+LogLoss", band=rung,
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


def score_grid_vs_baseline(grid, p_model, p_base, baseline_name, B=B_BOOT):
    y = grid["ybin"]; p_b = p_base
    lm_b = (p_model - y) ** 2; lb_b = (p_b - y) ** 2
    lm_l = _ll(p_model, y); lb_l = _ll(p_b, y)
    db = lm_b - lb_b; dl_ = lm_l - lb_l
    bg = boot_delta(db, grid["gid"], B=B, seed=next_seed())
    bd = boot_delta(db, grid["date"], B=B, seed=next_seed())
    lg = boot_delta(dl_, grid["gid"], B=B, seed=next_seed())
    ld = boot_delta(dl_, grid["date"], B=B, seed=next_seed())
    p_joint = max(bg["p_two"], bd["p_two"], lg["p_two"], ld["p_two"])
    return dict(
        baseline=baseline_name,
        delta_brier=float(np.mean(db)), delta_logloss=float(np.mean(dl_)),
        brier_b=float(np.mean(lb_b)), brier_model=float(np.mean(lm_b)),
        ll_b=float(np.mean(lb_l)), ll_model=float(np.mean(lm_l)),
        ci_brier_gid=bg["ci"], ci_brier_date=bd["ci"],
        ci_ll_gid=lg["ci"], ci_ll_date=ld["ci"],
        p_brier_gid=bg["p_two"], p_brier_date=bd["p_two"],
        p_ll_gid=lg["p_two"], p_ll_date=ld["p_two"], p_value=float(p_joint))


def build_hist_legs(te, market, fit):
    """Build close-game alt pseudo-legs for one market fold."""
    sc = fit["scaler"]
    mats = design_mats(te, sc)
    n = len(te)
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    if market == "total":
        k = len(OFFSETS_TOTAL)
        delta = np.repeat(OFFSETS_TOTAL, n)[:, None] if False else None
        # tile per game: rows = game-major
        delta = np.tile(OFFSETS_TOTAL, n)
        cutoff = np.repeat(pd.to_numeric(te["total_line"], errors="coerce").to_numpy(float), k)
        total = np.repeat(pd.to_numeric(te["total"], errors="coerce").to_numpy(float), k)
        ybin = (total > cutoff + delta).astype(float)
        p_b1 = tdist.sf(delta / fit["b1"]["sigma"], fit["b1"]["df"])
        gid_r = np.repeat(gid, k); date_r = np.repeat(date, k)
        mats_r = {key: np.repeat(v, k, axis=0) for key, v in mats.items() if key != "z"}
        rung = "alt_over_+4..+14"
    else:
        k = len(ALT_SPREAD_LINES)
        delta = np.tile(ALT_SPREAD_LINES, n) - np.repeat(
            pd.to_numeric(te["abs_spread"], errors="coerce").to_numpy(float), k)
        favm = np.repeat(pd.to_numeric(te["fav_margin"], errors="coerce").to_numpy(float), k)
        line = np.tile(ALT_SPREAD_LINES, n)
        ybin = (favm > line).astype(float)
        p_b1 = tdist.sf(delta / fit["b1"]["sigma"], fit["b1"]["df"])
        gid_r = np.repeat(gid, k); date_r = np.repeat(date, k)
        mats_r = {key: np.repeat(v, k, axis=0) for key, v in mats.items() if key != "z"}
        rung = "fav_alt_-3.5_-5.5"
    grid = dict(ybin=ybin, p_b1=p_b1, gid=gid_r, date=date_r, delta=delta["delta"] if False else delta)
    out = {}
    for model in MODELS:
        p = predict_model(model, fit["models"][model], mats_r, delta)
        out[model] = p
    return grid, out


def run_hist_all(gm):
    log("=== historical expanding-WF F1/F2 (close-spread games only) ===")
    hist = gm[gm["season_label"].isin(ALL_HIST)].copy()
    hist = hist[hist["close45"] > 0.5].copy()
    hist = hist[hist["y_tot"].notna() & hist["y_fav"].notna()].copy()
    out_summaries = []
    params_by_fold = []
    ece_store = {m: {mk: [] for mk in MARKETS} for m in MODELS}
    for fold in FOLDS:
        fname = fold["name"]
        tr = hist[hist["season_label"].isin(fold["train"])].copy()
        te = hist[hist["season_label"] == fold["test"]].copy()
        assert len(set(tr["gid"]) & set(te["gid"])) == 0
        log(f"  fold {fname}: train={len(tr)} test={len(te)} seasons={fold['train']}->{fold['test']}")
        for market in MARKETS:
            ycol = "y_tot" if market == "total" else "y_fav"
            ytr = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
            ok = np.isfinite(ytr)
            trm = tr.loc[ok].copy(); ytr = ytr[ok]
            b1 = fit_b1_t(ytr)
            fit = fit_models(ytr, trm, b1)
            fit["b1"] = b1
            params_by_fold.append(dict(
                market=market, fold=fname, n_train=int(len(trm)),
                b1_sigma=b1["sigma"], b1_df=b1["df"],
                shift_b=[float(v) for v in fit["models"]["M_FT_SHIFT"]["b"]],
                ms_b=[float(v) for v in fit["models"]["M_FT_ASYM_MS"]["b"]],
                ms_g=[float(v) for v in fit["models"]["M_FT_ASYM_MS"]["g"]],
                shift_conv=fit["models"]["M_FT_SHIFT"]["converged"],
                ms_conv=fit["models"]["M_FT_ASYM_MS"]["converged"]))
            grid, preds = build_hist_legs(te, market, fit)
            for model in MODELS:
                p = preds[model]
                res = score_grid_vs_baseline(grid, p, grid["p_b1"], "B1_market_close")
                rec = add_hist_score_test(market, fname, model, res, int(te["gid"].nunique()),
                                          len(grid["ybin"]), "close_alt_grid")
                b = fit["models"][model]["b"]
                mu = (fit["models"][model] and (design_mats(te, fit["scaler"])["X1"] @ b if model == "M_FT_SHIFT"
                                                else design_mats(te, fit["scaler"])["X2"] @ b))
                out_summaries.append(dict(
                    market=market, fold=fname, model=model, n_test=int(len(te)),
                    n_legs=int(len(grid["ybin"])), n_train=int(len(trm)),
                    b1_sigma=b1["sigma"], b1_df=b1["df"],
                    mu_mean=float(np.mean(mu)), mu_sd=float(np.std(mu)),
                    delta_brier=rec["delta_brier"], delta_logloss=rec["delta_logloss"],
                    p_joint=rec["p_value"],
                    brier_ci_gid=rec["ci_brier_gid"], brier_ci_date=rec["ci_brier_date"],
                    ll_ci_gid=rec["ci_ll_gid"], ll_ci_date=rec["ci_ll_date"]))
                log(f"  NCAAB {market} {model} {fname}: n_games={len(te)} n_legs={len(grid['ybin'])} "
                    f"dBrier={rec['delta_brier']:+.5f} dLL={rec['delta_logloss']:+.5f} "
                    f"p_joint={rec['p_value']:.4f} mu_mean={mu.mean():+.4f} conv={fit['models'][model]['converged']}")
                # store for pooled ECE diagnostic
                ece_store[model][market].append(dict(
                    p_m=p, p_b=grid["p_b1"], y=grid["ybin"], gid=grid["gid"], date=grid["date"]))
    # pooled F1+F2 alt-tail ECE diagnostics (descriptive)
    for model in MODELS:
        for market in MARKETS:
            chunks = ece_store[model][market]
            if not chunks:
                continue
            cat = lambda key: np.concatenate([c[key] for c in chunks])
            g = dict(p_m=cat("p_m"), p_b=cat("p_b"), y=cat("y"), gid=cat("gid"), date=cat("date"))
            cell_name = ("alt-OVER +4..+14" if market == "total"
                         else "favorite alt cover -3.5/-5.5")
            if len(g["y"]) >= MIN_CELL_N:
                ece_m = float(ece_10bin(g["p_m"], g["y"]))
                ece_b = float(ece_10bin(g["p_b"], g["y"]))
                bd_g = boot_ece_diff(g["p_m"], g["p_b"], g["y"], g["gid"], seed=next_seed())
                bd_d = boot_ece_diff(g["p_m"], g["p_b"], g["y"], g["date"], seed=next_seed())
                ECE_DIAG.append(dict(market=market, model=model, fold="F1+F2", cell=cell_name,
                                     n=int(len(g["y"])), ece_model=ece_m, ece_b1=ece_b,
                                     delta=ece_m - ece_b, ci_gid=bd_g["ci"], ci_date=bd_d["ci"],
                                     p_value=max(bd_g["p_two"], bd_d["p_two"])))
                log(f"  ECE(diag) {market} {model}: n={len(g['y'])} dECE={ece_m-ece_b:+.5f} "
                    f"p={ECE_DIAG[-1]['p_value']:.4f}")
    return dict(hist_summaries=out_summaries, ece_diag=ECE_DIAG, params_by_fold=params_by_fold)


# ---------------------------------------------------------------------------
# F3 mapping (ET slate_date + fuzzy pair + Kalshi main lines)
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


def build_f3_ncaab(qdf_nc, gm_ncaab):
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
                                "home_score", "away_score", "total_line", "spread_line", "is_ot",
                                "close45", "fav_ft", "dog_ft", "ft_gap", "gap10", "abs_ft_gap",
                                "ft_avg", "rot_gap", "close_ft_gap", "fav_close_fta", "close_fta_avg",
                                "fta_gap", "fav_foul_drawn", "fav_fouls_poss", "pace_avg",
                                "close_rate_avg", "fav_starter_ft", "dog_starter_ft",
                                "ft_gap_x_close_fta"]))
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
            exp_side = exp_home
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
        sp_line = float(-exp_home)
        d = dict(ticker=r.ticker, series=r.series, sport="NCAAB", market=r.market, gk=gk,
                 gid=str(r.game_id), date=str(r.sd), title=str(r.title), line=float(r.line),
                 mid_yes=float(r.mid_yes), yb=float(r.yb), ya=float(r.ya), nb=float(r.nb), na=float(r.na),
                 away_side=bool(away_side), exp_side=float(exp_side),
                 is_fav=bool(exp_side > 0), delta=float(delta), alt=bool(abs(delta) > 1.5),
                 y_yes=float(y), home_score=float(r.home_score), away_score=float(r.away_score),
                 total_line=float(mt if r.market == "total" else (n_market_total.get(gk) if n_market_total.get(gk) is not None else np.nan)),
                 spread_line=sp_line, abs_spread=float(abs(exp_home)))
        for fc in ["close45", "fav_ft", "dog_ft", "ft_gap", "gap10", "abs_ft_gap", "ft_avg",
                   "rot_gap", "close_ft_gap", "fav_close_fta", "close_fta_avg", "fta_gap",
                   "fav_foul_drawn", "fav_fouls_poss", "pace_avg", "close_rate_avg",
                   "fav_starter_ft", "dog_starter_ft", "ft_gap_x_close_fta"]:
            if hasattr(r, fc):
                v = getattr(r, fc)
                d[fc] = float(v) if pd.notna(v) else np.nan
            else:
                d[fc] = np.nan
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
    mapping = dict(n_gks=int(qdf_nc["gk"].nunique()), n_games=int(legs["gk"].nunique()),
                   n_mapped=int(mp["game_id"].notna().sum()), match_score_min_kept=1.3,
                   outcome_agreement_all=agree_all, outcome_agreement_total=agree_tot,
                   outcome_agreement_spread=agree_spr, n_legs_kept=int(len(legs)),
                   n_dates=int(legs["date"].nunique()) if len(legs) else 0,
                   n_alt=int(legs["alt"].sum()) if len(legs) else 0,
                   n_close45=int((pd.to_numeric(legs["abs_spread"], errors="coerce") <= CLOSE_MAX).sum()) if len(legs) else 0)
    log(f"F3 NCAAB mapping: {mapping}")
    return legs, mapping


# ---------------------------------------------------------------------------
# F3 scoring, taker ROI, maker fill-conditional simulation
# ---------------------------------------------------------------------------
def score_f3_legs(legs, final_fits):
    out = legs.copy()
    for market in MARKETS:
        m = (out["market"] == market).to_numpy()
        if m.sum() == 0:
            continue
        sub = out.loc[m].copy()
        fit = final_fits[market]
        mats = design_mats(sub, fit["scaler"])
        dl = pd.to_numeric(sub["delta"], errors="coerce").to_numpy(float)
        b1 = fit["b1"]
        out.loc[m, "p_b1"] = predict_b1(b1, dl)
        out.loc[m, "p_mid"] = pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float)
        for model in MODELS:
            out.loc[m, f"p_{model}"] = predict_model(model, fit["models"][model], mats, dl)
    return out


def f3_scoring_diag(legs):
    out = {}
    close = legs[pd.to_numeric(legs["abs_spread"], errors="coerce") <= CLOSE_MAX].copy()
    for mk in MARKETS:
        sub = close[close["market"] == mk].copy()
        arm = sub["alt"].astype(bool).copy()
        if mk == "total":
            arm &= sub["delta"].to_numpy(float) > 1.5
        else:
            lines_d = pd.to_numeric(sub["line"], errors="coerce").to_numpy(float)
            arm &= sub["is_fav"].astype(bool) & np.isin(np.round(lines_d, 2),
                                                        np.round(ALT_SPREAD_LINES, 2))
        for pop, m in [("close_all", np.ones(len(sub), bool)), ("close_arm", arm.to_numpy(bool))]:
            s = sub.loc[m]
            if len(s) < MIN_CELL_N:
                continue
            y = s["y_yes"].to_numpy(float)
            pm_mid = np.clip(pd.to_numeric(s["mid_yes"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
            pb1 = np.clip(pd.to_numeric(s["p_b1"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
            rec = dict(n=int(len(s)), n_gk=int(s["gid"].nunique()), n_dates=int(s["date"].nunique()),
                       brier_mid=float(np.mean((pm_mid - y) ** 2)),
                       ll_mid=float(np.mean(_ll(pm_mid, y))),
                       brier_b1=float(np.mean((pb1 - y) ** 2)),
                       ll_b1=float(np.mean(_ll(pb1, y))))
            for model in MODELS:
                pm = np.clip(pd.to_numeric(s[f"p_{model}"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
                rec[f"brier_{model}"] = float(np.mean((pm - y) ** 2))
                rec[f"ll_{model}"] = float(np.mean(_ll(pm, y)))
                rec[f"delta_brier_vs_mid_{model}"] = float(np.mean((pm - y) ** 2 - (pm_mid - y) ** 2))
                rec[f"delta_ll_vs_mid_{model}"] = float(np.mean(_ll(pm, y) - _ll(pm_mid, y)))
                rec[f"delta_brier_vs_b1_{model}"] = float(np.mean((pm - y) ** 2 - (pb1 - y) ** 2))
                rec[f"delta_ll_vs_b1_{model}"] = float(np.mean(_ll(pm, y) - _ll(pb1, y)))
            out[f"{mk}|{pop}"] = rec
    return out


def f3_arm_subset(legs, market):
    close = legs[pd.to_numeric(legs["abs_spread"], errors="coerce") <= CLOSE_MAX].copy()
    sub = close[close["market"] == market].copy()
    alt = sub["alt"].astype(bool).to_numpy()
    if market == "total":
        mask = alt & (pd.to_numeric(sub["delta"], errors="coerce").to_numpy(float) > 1.5)
    else:
        lines = pd.to_numeric(sub["line"], errors="coerce").to_numpy(float)
        in_lines = np.isin(np.round(lines, 2), np.round(ALT_SPREAD_LINES, 2))
        mask = sub["is_fav"].astype(bool).to_numpy() & in_lines
    return sub.loc[mask].reset_index(drop=True)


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


def add_f3_roi_test(z, market, model, policy="edge_alt", edge_min=0.01):
    pcol = f"p_{model}"
    sel = (z["market"] == market).to_numpy()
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


def add_f3_score_test(legs, market, model):
    sub = f3_arm_subset(legs, market)
    pcol = f"p_{model}"
    label = f"F3_SCORE|NCAAB|{market}|{model}|vs_Kalshi_mid"
    if len(sub) < MIN_CELL_N:
        rec = dict(id=label, part="f3", family="f3_mid_score", kind="score", sport="NCAAB",
                   market=market, fold="F3", model=model, metric="joint_Brier+LogLoss",
                   band="close_alt", cluster="gid+date", baseline="Kalshi_mid", n=int(len(sub)),
                   n_games=int(sub["gid"].nunique()) if len(sub) else 0,
                   delta=None, delta_brier=None, delta_logloss=None,
                   ci_brier_gid=[None, None], ci_brier_date=[None, None],
                   ci_ll_gid=[None, None], ci_ll_date=[None, None],
                   p_value=1.0, status="skipped_n<30")
        TESTS.append(rec)
        return rec
    y = sub["y_yes"].to_numpy(float)
    pm = pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float)
    pmid = pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float)
    pb1 = pd.to_numeric(sub["p_b1"], errors="coerce").to_numpy(float)
    ok = np.isfinite(pm) & np.isfinite(pmid) & np.isfinite(y) & (pmid > 0) & (pmid < 1)
    sub = sub.loc[ok].copy(); y = y[ok]; pm = pm[ok]; pmid = pmid[ok]; pb1 = pb1[ok]
    if len(sub) < MIN_CELL_N:
        rec = dict(id=label, part="f3", family="f3_mid_score", kind="score", sport="NCAAB",
                   market=market, fold="F3", model=model, metric="joint_Brier+LogLoss",
                   band="close_alt", cluster="gid+date", baseline="Kalshi_mid", n=int(len(sub)),
                   n_games=int(sub["gid"].nunique()), delta=None, delta_brier=None, delta_logloss=None,
                   ci_brier_gid=[None, None], ci_brier_date=[None, None],
                   ci_ll_gid=[None, None], ci_ll_date=[None, None],
                   p_value=1.0, status="skipped_n<30")
        TESTS.append(rec)
        return rec
    grid = dict(ybin=y, gid=sub["gid"].astype(str).to_numpy(), date=sub["date"].astype(str).to_numpy())
    res_mid = score_grid_vs_baseline(grid, pm, pmid, "Kalshi_mid")
    res_b1 = score_grid_vs_baseline(grid, pm, pb1, "B1_market_close")
    rec = dict(id=label, part="f3", family="f3_mid_score", kind="score", sport="NCAAB",
               market=market, fold="F3", model=model, metric="joint_Brier+LogLoss",
               band="close_alt", cluster="gid+date", baseline="Kalshi_mid",
               n=int(len(sub)), n_games=int(sub["gid"].nunique()),
               n_dates=int(sub["date"].nunique()),
               delta=res_mid["delta_logloss"], delta_brier=res_mid["delta_brier"],
               delta_logloss=res_mid["delta_logloss"],
               ci_brier_gid=res_mid["ci_brier_gid"], ci_brier_date=res_mid["ci_brier_date"],
               ci_ll_gid=res_mid["ci_ll_gid"], ci_ll_date=res_mid["ci_ll_date"],
               p_value=res_mid["p_value"], status="ok",
               vs_b1_delta_brier=res_b1["delta_brier"], vs_b1_delta_logloss=res_b1["delta_logloss"],
               vs_b1_p_value=res_b1["p_value"])
    TESTS.append(rec)
    log(f"  {label}: n={len(sub)} gids={sub['gid'].nunique()} dates={sub['date'].nunique()} "
        f"dBrier_mid={res_mid['delta_brier']:+.5f} dLL_mid={res_mid['delta_logloss']:+.5f} "
        f"p_mid={res_mid['p_value']:.4f} | vs_B1 dBrier={res_b1['delta_brier']:+.5f} "
        f"dLL={res_b1['delta_logloss']:+.5f} p={res_b1['p_value']:.4f}")
    return rec


def run_maker_sim(arm_trades, B=B_BOOT):
    log("=== maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0, shadow_dates=[])
    arms_out = []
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
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            rec_arm[f"n_fill_{tag}"] = int(pt.get("n_fill", 0) or 0)
            rec_arm[f"fill_rate_{tag}"] = pt.get("fill_rate")
            rec_arm[f"roi_{tag}"] = pt.get("roi_post_fee")
            rec_arm[f"as_{tag}"] = pt.get("avg_adv_sel")
            for cl_name in ["gid", "date"]:
                bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                for key in ["roi_post_fee", "avg_adv_sel"]:
                    if key in bg:
                        rec_arm[f"{key}_{tag}_ci_{cl_name}"] = bg[key]
    dates = sorted(sh["slate_date"].astype(str).unique().tolist()) if "slate_date" in sh.columns else []
    ncaab = sh[sh["sport"] == "NCAAB"] if "sport" in sh.columns else sh.iloc[0:0]
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)), shadow_dates=dates,
                ncaab_shadow_rows=int(len(ncaab)),
                ncaab_series={str(k): int(v) for k, v in ncaab["series"].value_counts().items()}
                if len(ncaab) else {},
                maker_claim_allowed=bool(len(dates) >= 15),
                note=("Maker fill-conditional simulation uses FBQ-404 shadow_sim cache; "
                      "cache covers 10 ET dates (<15), so maker results are diagnostic only."))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 predictions)
# ---------------------------------------------------------------------------
def run_frozen_eval(z, pcol):
    log(f"=== frozen_evaluator + blind_recompute on primary F3 {PRIMARY_MODEL} model ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 all mapped close-spread real Kalshi NCAAB total/spread legs; p_market=real yes ask; taker fee")
    blind_summary = None
    try:
        if z is None or len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_yes"].astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["ya"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z[pcol], errors="coerce").to_numpy(float),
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
               "--study-id", STUDY, "--variant-id", "F3_NCAAB_CLOSE45_FT_SHIFT_YES_all",
               "--family", "fbq600_ft_asym_close", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NCAAB_CLOSE45_FT_SHIFT_YES_all"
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
# Multiplicity + gates + mechanism audit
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
        note=("BH/Holm across all formal cells (8 hist vs B1_market_close + 4 F3 vs Kalshi mid + "
              "4 F3 real-ask taker ROI); family-level BH also stored. ECE and F3-vs-B1 checks are descriptive."))


def compute_gates(maker, cov_full):
    hist_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("family") == "hist_score_iut"]
    hist_pass = [t for t in hist_tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05
                 and (t.get("delta_brier") is not None and t["delta_brier"] < 0)
                 and (t.get("delta_logloss") is not None and t["delta_logloss"] < 0)]
    key = lambda t: (t.get("market"), t.get("model"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)
    mid_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("family") == "f3_mid_score"]
    mid_pass = [t for t in mid_tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and (t.get("delta_brier") is not None and t["delta_brier"] < 0)
                and (t.get("delta_logloss") is not None and t["delta_logloss"] < 0)]
    mid_pass_keys = sorted({key(t) for t in mid_pass})
    matched_both = sorted(set(matched_hist) & set(mid_pass_keys))
    roi_tests = [t for t in TESTS if t.get("kind") == "roi"]
    roi_pass_both = []
    for t in roi_tests:
        cig = t.get("ci_gid") or [None, None]; cid = t.get("ci_date") or [None, None]
        q = t.get("q_bh"); r = t.get("roi")
        if (r is not None and r > 0 and q is not None and q <= 0.05
                and cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0):
            roi_pass_both.append(t["id"])
    hist_pass_matched = bool(matched_hist)
    both_pass = bool(matched_both)
    f3_cov_gate = bool(cov_full.get("full_f3_coverage_gate"))
    DEPLOYABLE_FIX = bool(hist_pass_matched and both_pass and f3_cov_gate)
    EDGE = bool(DEPLOYABLE_FIX and bool(roi_pass_both))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_pass_matched_vs_B1=hist_pass_matched,
        matched_hist_specs=[list(x) for x in matched_hist[:20]],
        f3_mid_pass=bool(mid_pass_keys), n_f3_mid_pass_tests=len(mid_pass),
        matched_both_baselines=both_pass,
        matched_both_specs=[list(x) for x in matched_both[:20]],
        f3_roi_pass_both=bool(roi_pass_both), n_f3_roi_pass_both=len(roi_pass_both),
        f3_roi_pass_examples=roi_pass_both[:12],
        f3_coverage_gate=f3_cov_gate,
        maker_shadow_dates=len(maker.get("shadow_dates", []) or []),
        maker_as_pass=False,
        kalshi_mid_hist_available=False,
        note=("Historical F1/F2 Kalshi mid is not available (no historical NCAAB Kalshi quote "
              "snapshots), so F1/F2 benchmark strictly vs real-vig B1_market_close; F3 benchmark "
              "strictly vs BOTH B1_market_close and real Kalshi mid. DEPLOYABLE_FIX requires matched "
              "F1&F2 B1 beat AND F3 Kalshi-mid beat with BH q<=0.05 (Pass 178: 0/4 vs Kalshi mid = "
              "NO EDGE). EDGE additionally requires positive post-fee real-ask F3 taker ROI with both "
              "gid and ET-date 95% CI >0 and BH q<=0.05. Maker shadow cache covers 10 ET dates (<15) "
              "so maker AS is diagnostic only."))


def mechanism_stats(hist_c):
    rows = []
    gap_hi = (pd.to_numeric(hist_c["ft_gap"], errors="coerce").to_numpy(float) >= 0.10).astype(int)
    fav_ft_med = float(np.nanmedian(pd.to_numeric(hist_c["fav_ft"], errors="coerce")))
    fav_ft_hi = (pd.to_numeric(hist_c["fav_ft"], errors="coerce").to_numpy(float) >= fav_ft_med).astype(int)
    for tag, split in [("ft_gap_ge_10pp", gap_hi), ("fav_ft_hi", fav_ft_hi)]:
        for hi in [0, 1]:
            s = hist_c.loc[split == hi]
            if len(s) < 20:
                continue
            yt = pd.to_numeric(s["y_tot"], errors="coerce").to_numpy(float)
            yf = pd.to_numeric(s["y_fav"], errors="coerce").to_numpy(float)
            fm = pd.to_numeric(s["fav_margin"], errors="coerce").to_numpy(float)
            rows.append(dict(split=tag, high=bool(hi), n=int(len(s)),
                             ft_gap_mean=float(np.nanmean(pd.to_numeric(s["ft_gap"], errors="coerce"))),
                             mean_tot_resid=float(np.nanmean(yt)),
                             sd_tot_resid=float(np.nanstd(yt)),
                             p_tot_ge6=float(np.nanmean(yt >= 6.0)),
                             p_tot_ge10=float(np.nanmean(yt >= 10.0)),
                             mean_fav_resid=float(np.nanmean(yf)),
                             p_fav_cover_3_5=float(np.nanmean(fm > 3.5)),
                             p_fav_cover_5_5=float(np.nanmean(fm > 5.5)),
                             ot_rate=float(s["is_ot"].mean())))
    return rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    fbq_env_ver = os.environ.get("FBQ600_NO_CACHE", "0")
    f3 = load_f3_panel()
    cov_full = f3["cov_full"]; cov_series = f3["cov_series"]; qdf = f3["qdf"]
    f3_excl = dict(nov_28_29=int(f3["n_excluded_nov"]), no_result=int(f3["n_no_res_dropped"]))
    gm, rv_audit = build_ncaab_dataset()
    hist = gm[gm["season_label"].isin(ALL_HIST)].copy()
    hist_c = hist[hist["close45"] > 0.5].copy()
    game_audit = dict(
        games_by_season={k: int(v) for k, v in hist["season_label"].value_counts().sort_index().items()},
        close45_games_by_season={k: int(v) for k, v in
                                 hist_c["season_label"].value_counts().sort_index().items()},
        f3_games_2026_27=int((gm["season_label"] == "2026-27").sum()),
        close45_rate_hist=float(hist["close45"].mean()),
        ft_gap_mean_hist_close=float(np.nanmean(hist_c["ft_gap"])),
        ft_gap_sd_hist_close=float(np.nanstd(hist_c["ft_gap"])),
        gap10_rate_hist_close=float(np.nanmean(hist_c["gap10"])),
        ft_avg_mean_hist_close=float(np.nanmean(hist_c["ft_avg"])),
        rot_gap_mean_hist_close=float(np.nanmean(hist_c["rot_gap"])),
        fav_close_fta_mean_hist=float(np.nanmean(hist_c["fav_close_fta"])),
        fav_foul_drawn_mean_hist=float(np.nanmean(hist_c["fav_foul_drawn"])),
        ot_rate_hist_close=float(hist_c["is_ot"].mean()),
        mechanism=mechanism_stats(hist_c),
    )

    hist_out = run_hist_all(gm)

    # Final models fit on ALL_HIST close-spread games for F3
    log("fitting final close-spread FT-asymmetry models on ALL_HIST for F3 ...")
    tr_all = hist_c[hist_c["y_tot"].notna() & hist_c["y_fav"].notna()].copy()
    final_fits = {}
    final_params = []
    for market in MARKETS:
        ycol = "y_tot" if market == "total" else "y_fav"
        ytr = pd.to_numeric(tr_all[ycol], errors="coerce").to_numpy(float)
        ok = np.isfinite(ytr)
        trm = tr_all.loc[ok].copy(); ytr = ytr[ok]
        b1 = fit_b1_t(ytr)
        fit = fit_models(ytr, trm, b1)
        fit["b1"] = b1
        final_fits[market] = fit
        for model in MODELS:
            mod = fit["models"][model]
            rec = dict(market=market, model=model, n_train=int(len(trm)),
                       b1_sigma=b1["sigma"], b1_df=b1["df"],
                       converged=mod.get("converged"), iters=mod.get("iters"), nll=mod.get("nll"),
                       b=[float(v) for v in np.asarray(mod["b"], float)])
            if "g" in mod:
                rec["g"] = [float(v) for v in np.asarray(mod["g"], float)]
            final_params.append(rec)
            log(f"  final {market} {model}: conv={mod.get('converged')} iters={mod.get('iters')} "
                f"b={np.round(mod['b'], 3).tolist()}"
                + (f" g={np.round(mod['g'], 3).tolist()}" if "g" in mod else ""))
    rv_audit["ncaab_audit"] = {k: v for k, v in rv_audit.items() if k != "ncaab_legs_price_source_rows"}

    # F3 mapping + scoring
    qdf_nc = qdf[qdf["market"].isin(MARKETS)].copy()
    legs, f3_mapping = build_f3_ncaab(qdf_nc, gm)
    legs = score_f3_legs(legs, final_fits) if len(legs) else legs
    f3_diag = f3_scoring_diag(legs) if len(legs) else {}
    legs_close = legs[pd.to_numeric(legs["abs_spread"], errors="coerce") <= CLOSE_MAX].copy() if len(legs) else legs

    # F3 formal cells: 4 score vs Kalshi mid + 4 real-ask taker ROI arms
    arm_trades = []
    arm_rows = []
    if len(legs):
        for market in MARKETS:
            for model in MODELS:
                rec_s = add_f3_score_test(legs, market, model)
                # ROI arm built on pre-filtered close arm subset
                sub = f3_arm_subset(legs, market)
                # tag arm subset into z for build_trades via its own indices
                if len(sub) >= MIN_CELL_N:
                    arm, rec = add_f3_roi_test(sub, market, model, policy="edge_alt", edge_min=0.01)
                    if arm is not None:
                        arm_trades.append(arm)
                    arm_rows.append(rec)
                else:
                    lab = f"F3_ROI|NCAAB|{market}|{model}|edge_alt"
                    rec = dict(id=lab, part="f3", family="f3_roi", kind="roi", sport="NCAAB",
                               market=market, fold="F3", liquidity="taker", arm=lab, model=model,
                               policy="edge_alt", n=0, n_games=0, n_dates=0, delta=None, roi=None,
                               ci_gid=[None, None], ci_date=[None, None], p_value=1.0,
                               status="skipped_n<30")
                    TESTS.append(rec); arm_rows.append(rec)
    maker = run_maker_sim(arm_trades) if arm_trades else dict(arms=[], shadow_cache_rows=0, shadow_dates=[])

    assert len(TESTS) <= 16, f"pre-registered test cap exceeded: {len(TESTS)}"
    mult = apply_multiplicity()
    gates = compute_gates(maker, cov_full)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    pcol_primary = f"p_{PRIMARY_MODEL}"
    frozen, blind = run_frozen_eval(legs_close, pcol_primary) if len(legs_close) else (dict(preds_rows=0), None)

    # Diagnostics for report
    score_tests = [t for t in TESTS if t.get("kind") == "score"]
    roi_tests = [t for t in TESTS if t.get("kind") == "roi" and t.get("roi") is not None]
    best_hist = sorted(score_tests, key=lambda t: (t.get("delta_brier") if t.get("delta_brier") is not None else 9))[:4]
    near_roi = sorted(roi_tests, key=lambda t: -(t.get("roi") or -9))[:5]
    if verdict == "NO EDGE":
        why = (
            "No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close AND F3 Kalshi-mid "
            "beat reached BH q<=0.05, and/or no positive post-fee real-ask F3 taker ROI passed both gid "
            "and ET-date 95% CIs >0 with BH q<=0.05. Nearest F3 taker arms="
            + json.dumps([dict(id=t["id"], n=t.get("n"), roi=round(t.get("roi", 0), 4),
                               ci_gid=t.get("ci_gid"), ci_date=t.get("ci_date"),
                               q_bh=t.get("q_bh")) for t in near_roi])
            + "; nearest hist cells="
            + json.dumps([dict(id=t["id"], delta_brier=round(t.get("delta_brier", 0), 5),
                               delta_logloss=round(t.get("delta_logloss", 0), 5),
                               p=t.get("p_value"), q=t.get("q_bh")) for t in best_hist])
            + ".")
    else:
        why = ("Gate(s) met; nearest F3 arms="
               + json.dumps([dict(id=t["id"], n=t.get("n"), roi=round(t.get("roi", 0), 4),
                                  q_bh=t.get("q_bh")) for t in near_roi]))
    next_hyp = (
        "Capture NCAAB play-by-play T-1:30 margin/foul/FT states so late intentional-foul exposure "
        "is observed rather than proxied by pre-tip rolling FT%; also collect 20+ ET dates of NCAAB "
        "Kalshi total/spread shadow fills to certify a maker arm.")
    limitations = (
        "No NCAAB play-by-play exists locally, so the final-90-second intentional-foul mechanism is "
        "proxied by strictly pre-tip causal 10-game rolling team/player-box FT% asymmetry and "
        "close-game prior exposure; historical close-spread alt legs are closing-line-centered "
        "pseudo-thresholds (-3.5/-5.5 favorite cover and +4..+14 alt-OVER) because no historical "
        "real alt NCAAB quotes exist. Historical Kalshi mid is unavailable, so F1/F2 are benchmarked "
        "vs real-vig B1_market_close only; F3 is benchmarked vs both B1 and real Kalshi mid with "
        "real asks / exact ceil fees. Maker shadow cache covers 10 ET dates (<15) and is diagnostic "
        "only. No live wiring.")
    result = dict(
        study=STUDY,
        spec=("FBQ-600: NCAAB close-spread (|spread|<=4.5) FT% asymmetry (elite-FT favorite closing "
              "out foul-game covers -3.5/-5.5 and alt-total OVER mass) vs B1_market_close & Kalshi mid"),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=cov_full, f3_series_coverage=cov_series, f3_excluded=f3_excl,
        f3_mapping=f3_mapping, f3_total_legs=int(len(legs)), f3_close45_legs=int(len(legs_close)),
        realvig_audit=rv_audit,
        data_audit=game_audit,
        hist_summaries=hist_out["hist_summaries"],
        ece_diag=hist_out["ece_diag"],
        fold_params=hist_out["params_by_fold"],
        final_params=final_params,
        f3_scoring_diag=f3_diag,
        f3_arm_summary=arm_rows,
        maker=maker,
        tests=TESTS,
        why_it_missed=why,
        next_hypothesis=next_hyp,
        limitations=limitations,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        artifacts=dict(script=str(HERE / f"{STEM}.py"), json=str(OUT_JSON), md=str(OUT_MD)),
        runtime_sec=float(time.time() - T0),
    )
    save_outputs(result)
    return result


# ---------------------------------------------------------------------------
# Outputs: JSON, Markdown report, MASTER_FINDINGS 5-line append
# ---------------------------------------------------------------------------
def save_outputs(r):
    r = sanitize(r)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(r, fh, indent=1)
    g = r["gates"]; m = r["multiplicity"]
    L = []
    L.append(f"# FBQ-600: NCAAB Close-Spread (|spread|<=4.5) Free-Throw % Asymmetry: Elite-FT Favorite Closing Out Foul-Game Covers & Alt-Overs")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_vs_B1={g['hist_pass_matched_vs_B1']} ({len(g['matched_hist_specs'])} specs); F3 vs Kalshi mid pass={g['f3_mid_pass']} ({g['n_f3_mid_pass_tests']} tests); matched both baselines={g['matched_both_baselines']}; F3 ROI both-cluster pass={g['f3_roi_pass_both']} ({g['n_f3_roi_pass_both']}); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic only)")
    L.append(f"- **Multiplicity:** formal tests={m['n_tests']} (with p={m['n_with_p']}); BH<=0.05={m['n_bh_0_05']}; Holm<=0.05={m['n_holm_0_05']}; family BH<=0.05={m['n_family_bh_0_05']}")
    fc = r["f3_coverage"]; ql = fc["quote_time_log"]; rj = fc["results_jsonl"]
    L.append(f"- **F3 coverage:** quote_time_log unique legs={ql['unique_legs']:,}, ET dates={ql['et_dates']} ({ql['date_min']}..{ql['date_max']}); results.jsonl rows={rj['n_rows']:,}, settled dates={rj['unique_settled_dates']}; mapped close-spread legs={r['f3_close45_legs']:,}; Nov 28-29 excluded (n={r['f3_excluded']['nov_28_29']}); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** fs_parlay_legs NCAAB price sources={r['realvig_audit'].get('price_source_counts')}; translated_main_fair rows used={r['realvig_audit'].get('ncaab_translated_main_fair_rows')}; SQLite opened=none; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows={r['maker'].get('shadow_cache_rows')} (shadow dates={r['maker'].get('shadow_dates')}); no live/API/secrets/bets/git commit/push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append(f"- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/player_box_*.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `fs_parlay_legs.parquet` (audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; no SQLite opened.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.")
    da = r["data_audit"]
    L.append(f"- Historical games: {da['games_by_season']}; close-spread (|spread|<=4.5) games: {da['close45_games_by_season']}; F3 2026-27 games={da['f3_games_2026_27']}; close45 rate hist={da['close45_rate_hist']:.4f}; mean FT% gap (fav-dog)={da['ft_gap_mean_hist_close']:.4f} (sd={da['ft_gap_sd_hist_close']:.4f}); >=10pp gap rate={da['gap10_rate_hist_close']:.4f}; OT rate close={da['ot_rate_hist_close']:.4f}.")
    L.append(f"- Real-vig audit: Historical F1/F2 use real-vig book closing lines from data/cbb/closing_lines.parquet (median over books, vig audited, frac vig>1={r['realvig_audit'].get('closing_lines_frac_vig_gt_1')}); banned translated_main_fair rows used=0; no SQLite opened.")
    L.append(f"- F3 outcome mapping: {json.dumps(r['f3_mapping'], sort_keys=True)}")
    L.append("")
    L.append("## 2. Pre-Registered FT-Asymmetry Equation & 16-Test Battery")
    L.append("- `B1_market_close`: constant symmetric Student-t residual around the real-vig closing line (`y_resid = t(0, sigma_b1, nu_b1)`), fit on training-fold close-spread games only; F3 market baseline is real Kalshi mid (score) / real Kalshi yes ask (taker ROI).")
    L.append("- `M_FT_SHIFT` (primary): `y_i ~ t(mu_i, sigma_b1, nu_b1)`, `mu_i = b0 + b1*ft_gap_z_i`, where `ft_gap = favorite 10-game shrunk FT% - underdog 10-game shrunk FT%` (strictly pre-tip causal rolling priors, z-scored on training fold only). `y_tot = total - close_total`; `y_fav = favorite_margin - |close_spread|`.")
    L.append("- `M_FT_ASYM_MS` (creative t2735u variant): B1-anchored location-scale t; `mu_i = Xb` with `[ft_gap, gap10>=10pp, rotation FT gap, favorite prior close-game FTA, favorite prior opponent fouls drawn, avg FT%, FTA-rate gap]`; `sigma_i = sigma_b1*exp(Wg)` with `[|ft_gap|, close-game FTA exposure]`; all causal pre-tip priors.")
    L.append("- Historical OOS close-game pseudo-legs: total alt-OVER offsets `+4,+6,+8,+10,+12,+14`; favorite alt-cover at `-3.5` and `-5.5` points. F3 arms: mapped close-spread real Kalshi total alt-OVER legs and favorite alt-cover `-3.5/-5.5` legs.")
    L.append("- 16 formal tests: 8 historical OOS joint Brier+LogLoss IUT vs B1_market_close (2 models x 2 markets x 2 folds), 4 F3 score tests vs Kalshi mid (2 models x 2 markets), 4 F3 real-ask taker ROI cells (2 models x 2 markets, edge>=0.01, exact ceil taker fee). BH/Holm across all 16.")
    L.append("")
    L.append("## 3. Final Model Parameters (fit 2023-24..2025-26 close-spread games)")
    rows = []
    for fp in r["final_params"]:
        bs = ",".join(fnum(v, 3) for v in fp.get("b", []))
        gs = ",".join(fnum(v, 3) for v in fp.get("g", [])) if fp.get("g") else "-"
        rows.append([fp["market"], fp["model"], fp["n_train"], fnum(fp["b1_sigma"], 2),
                     fnum(fp["b1_df"], 2), bs, gs, fnum(fp.get("nll"), 1)])
    L.append(md_table(["mkt", "model", "n_train", "B1_sig", "B1_df", "b (mu coefs)", "g (log-scale)", "nll"], rows))
    L.append("")
    L.append("## 4. Historical OOS Results vs B1_market_close (F1/F2, close-spread)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["market"], s["fold"], s["model"], s["n_test"], s["n_legs"],
                     fnum(s["delta_brier"], 5), ci_str(s["brier_ci_gid"], 5),
                     fnum(s["delta_logloss"], 5), ci_str(s["ll_ci_gid"], 5),
                     fnum(s["p_joint"], 4), fnum(s["mu_mean"], 4), fnum(s["mu_sd"], 4)])
    L.append(md_table(["mkt", "fold", "model", "n_games", "n_legs", "dBrier", "CI_Brier_gid", "dLogLoss", "CI_LL_gid", "p_joint", "mu_mean", "mu_sd"], rows))
    L.append("")
    L.append("## 5. Historical OOS Test Detail (clustered 95% CIs)")
    rows = []
    for t in r["tests"]:
        if t.get("kind") != "score" or t.get("family") != "hist_score_iut":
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
        rows.append([e["market"], e["model"], e["cell"], e["n"], fnum(e.get("ece_model"), 5),
                     fnum(e.get("ece_b1"), 5), fnum(e.get("delta"), 5), ci_str(e.get("ci_gid"), 5),
                     ci_str(e.get("ci_date"), 5), fnum(e.get("p_value"), 4)])
    L.append(md_table(["mkt", "model", "cell", "n", "ECE_m", "ECE_B1", "dECE", "CI_gid", "CI_date", "p"], rows) if rows else "_(no cells)_")
    L.append("")
    L.append("## 7. F3 Real-Ask Scoring Diagnostics (descriptive)")
    rows = []
    for k, s in sorted(r["f3_scoring_diag"].items()):
        rows.append([k, s["n"], s["n_gk"], s["n_dates"], fnum(s.get("brier_mid"), 5),
                     fnum(s.get("brier_M_FT_SHIFT"), 5), fnum(s.get("brier_M_FT_ASYM_MS"), 5),
                     fnum(s.get("delta_brier_vs_mid_M_FT_SHIFT"), 5),
                     fnum(s.get("delta_ll_vs_mid_M_FT_SHIFT"), 5),
                     fnum(s.get("delta_brier_vs_mid_M_FT_ASYM_MS"), 5),
                     fnum(s.get("delta_ll_vs_mid_M_FT_ASYM_MS"), 5)])
    L.append(md_table(["cell", "n", "gks", "dates", "Brier_mid", "Brier_SHIFT", "Brier_MS", "dBSHIFT_mid", "dLLSHIFT_mid", "dBMS_mid", "dLLMS_mid"], rows) if rows else "_(no cells)_")
    L.append("")
    L.append("## 8. F3 Formal Score Tests vs Kalshi mid (and descriptive vs B1)")
    rows = []
    for t in r["tests"]:
        if t.get("kind") != "score" or t.get("family") != "f3_mid_score":
            continue
        rows.append([t.get("market"), t.get("model"), t.get("n"), t.get("n_games"), t.get("n_dates"),
                     fnum(t.get("delta_brier"), 5), ci_str(t.get("ci_brier_gid"), 5),
                     fnum(t.get("delta_logloss"), 5), ci_str(t.get("ci_ll_gid"), 5),
                     fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4),
                     fnum(t.get("vs_b1_delta_brier"), 5), fnum(t.get("vs_b1_delta_logloss"), 5)])
    L.append(md_table(["mkt", "model", "n", "gks", "dates", "dBrier_mid", "CI_gid", "dLL_mid", "CI_LL_gid", "p_mid", "q_BH", "dBrier_B1", "dLL_B1"], rows) if rows else "_(no cells)_")
    L.append("")
    L.append("## 9. F3 Real-Ask Taker ROI (real Kalshi asks, exact ceil taker fee, spread<=0.05)")
    rows = []
    for t in r["tests"]:
        if t.get("kind") != "roi":
            continue
        rows.append([t.get("market"), t.get("model"), t.get("n"), t.get("n_games"), t.get("n_dates"),
                     fnum(t.get("avg_price"), 3), fnum(t.get("hit_rate"), 3), fnum(t.get("roi"), 4),
                     ci_str(t.get("ci_gid"), 4, True), ci_str(t.get("ci_date"), 4, True),
                     fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4), t.get("status")])
    L.append(md_table(["mkt", "model", "n", "gks", "dates", "avg_px", "hit", "ROI", "CI_gid", "CI_date", "p", "q_BH", "status"], rows) if rows else "_(no cells)_")
    L.append("")
    L.append("## 10. Maker Fill-Conditional Simulation (FBQ-404 shadow_sim via maker_fill_simulator)")
    mk = r["maker"]
    L.append(f"- Shadow cache rows={mk.get('shadow_cache_rows')}, NCAAB rows={mk.get('ncaab_shadow_rows')}, series={mk.get('ncaab_series')}, ET dates={len(mk.get('shadow_dates') or [])} ({mk.get('shadow_dates')}); maker claim allowed={mk.get('maker_claim_allowed')}.")
    rows = []
    for a in mk.get("arms", []):
        rows.append([a.get("arm"), a.get("n_trades"), a.get("n_matched"), fnum(a.get("cov"), 3),
                     a.get("status", "ok"), a.get("n_fill_bid"), fnum(a.get("fill_rate_bid"), 3),
                     fnum(a.get("roi_bid"), 4), fnum(a.get("as_bid"), 4),
                     a.get("n_fill_bid1c"), fnum(a.get("roi_bid1c"), 4), fnum(a.get("as_bid1c"), 4)])
    L.append(md_table(["arm", "n_trades", "n_match", "cov", "status", "n_fill_bid", "fill_rate", "roi_bid", "AS_bid", "n_fill_1c", "roi_1c", "AS_1c"], rows) if rows else "_(no matched arms)_")
    L.append(f"- Note: {mk.get('note', '')}")
    L.append("")
    L.append("## 11. Mechanism Audit (historical close-spread games, descriptive)")
    rows = []
    for s in r["data_audit"]["mechanism"]:
        rows.append([s["split"], s["high"], s["n"], fnum(s["ft_gap_mean"], 4),
                     fnum(s["mean_tot_resid"], 3), fnum(s["sd_tot_resid"], 3),
                     fnum(s["p_tot_ge6"], 4), fnum(s["p_tot_ge10"], 4),
                     fnum(s["mean_fav_resid"], 3), fnum(s["p_fav_cover_3_5"], 4),
                     fnum(s["p_fav_cover_5_5"], 4), fnum(s["ot_rate"], 4)])
    L.append(md_table(["split", "high", "n", "ft_gap_mean", "mean_tot_resid", "sd_tot", "P_tot>=+6", "P_tot>=+10", "mean_fav_resid", "P_fav>-3.5", "P_fav>-5.5", "OT"], rows))
    L.append("")
    L.append("## 12. Frozen Evaluator + Blind Recompute (primary F3 predictions)")
    fz = r.get("frozen_evaluator", {})
    L.append(f"- rows={fz.get('preds_rows')}, variant={fz.get('variant')}, metrics={json.dumps(fz.get('metrics', {}))}")
    L.append(f"- blind_recompute: {json.dumps(r.get('blind_recompute'))}")
    L.append("")
    L.append("## 13. Gates, Why & Next")
    L.append(f"- **Verdict:** `{r['verdict']}`.")
    L.append(f"- **Why:** {r['why_it_missed']}")
    L.append(f"- **Next hypothesis:** {r['next_hypothesis']}")
    L.append(f"- **Limitations:** {r['limitations']}")
    L.append(f"- **Artifacts:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md` (runtime {r['runtime_sec']:.1f}s).")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")

    # 5-line verified summary appended to MASTER_FINDINGS.md
    best_h = sorted([t for t in r["tests"] if t.get("family") == "hist_score_iut"],
                    key=lambda t: (t.get("delta_brier") if t.get("delta_brier") is not None else 9))[:2]
    best_r = sorted([t for t in r["tests"] if t.get("kind") == "roi" and t.get("roi") is not None],
                    key=lambda t: -(t.get("roi") or -9))[:2]
    summ = [
        f"## FBQ-600 verified summary (2026-12-25)",
        (f"1. **Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NCAAB close-spread "
         f"(|spread|<=4.5) pre-tip FT% asymmetry (favorite-minus-underdog 10-game shrunk FT% gap) -> favorite alt-cover "
         f"-3.5/-5.5 & alt-total OVER +4..+14; formal tests={m['n_tests']}, BH q<=0.05={m['n_bh_0_05']}, "
         f"Holm q<=0.05={m['n_holm_0_05']}; B=2000 gid/ET-date clustered; hist pass F1={g['hist_pass_F1']} "
         f"F2={g['hist_pass_F2']} matched_vs_B1={g['hist_pass_matched_vs_B1']}; F3 vs Kalshi mid pass={g['f3_mid_pass']} "
         f"matched_both={g['matched_both_baselines']}; F3 ROI both-cluster pass={g['f3_roi_pass_both']}."),
        (f"2. **Data/coverage:** historical games={da['games_by_season']} close45={da['close45_games_by_season']}, "
         f"real-vig close lines (translated_main_fair rows used={r['realvig_audit'].get('ncaab_translated_main_fair_rows')}); "
         f"mean fav-dog FT gap={fnum(da['ft_gap_mean_hist_close'],4)} sd={fnum(da['ft_gap_sd_hist_close'],4)} "
         f"gap>=10pp rate={fnum(da['gap10_rate_hist_close'],4)}; F3 quote_time_log {ql['et_dates']} ET dates/"
         f"{ql['unique_legs']:,} legs + results {rj['n_rows']:,} rows/{rj['unique_settled_dates']} dates, "
         f"mapped close45 legs={r['f3_close45_legs']:,}; Nov 28-29 excluded."),
        (f"3. **F1/F2 OOS vs B1_market_close:** best cells="
         + json.dumps([dict(id=t['id'], dBrier=t.get('delta_brier'), dLL=t.get('delta_logloss'),
                            p=t.get('p_value'), q=t.get('q_bh')) for t in best_h])
         + "; F3 vs Kalshi mid/B1 scores and real-ask taker arms="
         + json.dumps([dict(id=t['id'], n=t.get('n'), roi=t.get('roi'), ci_gid=t.get('ci_gid'),
                            ci_date=t.get('ci_date'), q=t.get('q_bh')) for t in best_r])
         + "."),
        (f"4. **Maker/frozen verification:** maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet "
         f"rows={mk.get('shadow_cache_rows')} NCAAB rows={mk.get('ncaab_shadow_rows')} dates={len(mk.get('shadow_dates') or [])} "
         f"(<15, diagnostic only); frozen_evaluator n={fz.get('preds_rows')} metrics={json.dumps(fz.get('metrics', {}))}; "
         f"blind_recompute={json.dumps(r.get('blind_recompute'))}; temp prediction dumps deleted."),
        (f"5. **Guardrails/artifacts:** zero translated_main_fair rows used; real-vig B1/F3 real Kalshi asks "
         f"(spread<=0.05, exact ceil taker fees, DNP excluded); ET slate_date joins; Nov 28-29 excluded; no SQLite opened; "
         f"zero live wiring/API/secrets/bets/git commit/push; artifacts `{STEM}.py/.json/.md`."),
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(summ) + "\n")
    log(f"outputs saved: {OUT_JSON.name}, {OUT_MD.name}; MASTER_FINDINGS appended; verdict={r['verdict']}")


if __name__ == "__main__":
    try:
        main()
    finally:
        # Disk hygiene: remove intermediate work cache and any temp prediction dumps
        try:
            for pth in WORK.glob("*preds*"):
                pth.unlink()
        except Exception:
            pass
        try:
            shutil.rmtree(WORK, ignore_errors=True)
        except Exception:
            pass
