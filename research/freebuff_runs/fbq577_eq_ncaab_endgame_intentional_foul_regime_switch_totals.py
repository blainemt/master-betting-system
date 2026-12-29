#!/usr/bin/env python3
"""FBQ-577: Two-Regime Endgame Intentional-Foul Jump Mixture (Skellam Margin +
T-2:00 Foul-Game Points) for NCAAB Alt-Totals & Alt-Spreads.

Research only. Read-only derived parquet/JSON inputs. No SQLite is opened.
Maker fill simulation uses fbq404_work/shadow_sim.parquet via
maker_fill_simulator.py (CoS-064 Guardrail 3). Zero live wiring, no bets,
no DB writes, no secrets, no git push. All new files stay under
research/freebuff_runs/.

Model (pre-registered):
  Base regime (B1_market_close comparator): constant symmetric Student-t
    centered at the real-vig closing line, y_resid = t(0, sigma_b1, nu_b1).
  M_FOUL_TMIX: 2-regime Student-t mixture
    f(y) = (1-w_i) t(y; 0, s0, nu0) + w_i t(y; mu_i, s1, nu1)
    total:  mu_i = j_i (points), j_i = 6 + 8*sigmoid(d0 + d1*FT_z + d2*Depth_z)
    spread: mu_i = -sign(spread_line_i) * 0.3 * j_i (favorite-directed)
  M_FOUL_SKELLAM (primary): Skellam margin + discrete +6..+14 foul jump
    spread: margin ~ (1-w) Skellam(e_i; tau0) + w Skellam(e_i+mu_i; tau1),
            e_i = -spread_line_i, lambda1 = max(e,0)+tau, lambda2 = max(-e,0)+tau
    total:  (1-w) t(y; 0, s0, nu0) + w * sum_{k=6..14} q_k(j_i) t(y-k; 0, s1, nu1)
            q_k(j) is a truncated Gaussian weight centered at j_i in [6,14]
  Shared regime weight w_i = sigmoid(G_i gamma), G = [1, close8, FT_z, Depth_z,
    close8*FT_z, close8*Depth_z, FTR_z, Pace_z], close8 = I(|spread| <= 8)
    as the pregame proxy for a 1-8 margin at T-2:00; FT% and bench depth
    (rot10) scale the jump; all features are causal 10-game priors z-scored
    on the training fold only.

CoS-064 guardrails: zero translated_main_fair rows; ET slate_date joins;
full 15+ date/23k+ leg Dec-2026 F3 coverage; exact ceil fees; spread<=0.05;
DNP excluded; maker fill-conditional simulation via maker_fill_simulator.py.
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
from scipy.special import digamma, expit, gammaln, ive
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-577"
STEM = "fbq577_eq_ncaab_endgame_intentional_foul_regime_switch_totals"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq577_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
F3_CACHE = WORK / "f3_panel.pkl"

SEED = 5772026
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
MODELS = ["M_FOUL_TMIX", "M_FOUL_SKELLAM"]
PRIMARY_MODEL = "M_FOUL_SKELLAM"
F3_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
GRID = np.arange(-24.0, 24.01, 2.0)
SCALE_COLS = ["ft_pct_avg", "rot10_avg", "bench_share_avg", "fta_rate_avg", "pace_avg", "fouls_poss_avg"]
FOUL_FEATURE_COLS = ["ft_pct_avg", "rot10_avg", "bench_share_avg", "fta_rate_avg", "pace_avg", "fouls_poss_avg"]
TEAM_ROLL_COLS = ["ft_pct", "fta_rate", "fouls_poss", "pace", "rot10", "bench_share", "top7_share", "nused"]
JGRID = np.arange(6, 15, dtype=float)
SK_K = 120
SK_KG = np.arange(-SK_K, SK_K + 1)
SK_KD = SK_KG.astype(float)
SK_KABS = np.abs(SK_KD)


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
    if F3_CACHE.exists() and not force and os.environ.get("FBQ577_NO_CACHE") != "1":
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
# Causal NCAAB dataset: player-box rotation + team-box rolling priors + closes
# ---------------------------------------------------------------------------
def build_ncaab_dataset():
    log("building causal NCAAB dataset (player-box rotation + team-box priors + closing lines) ...")
    con = duckdb.connect()
    pb_files = "[" + ",".join("'" + str(CBB_DIR / f"player_box_{y}.parquet") + "'" for y in [2024, 2025, 2026, 2027]) + "]"
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'" for y in [2024, 2025, 2026, 2027]) + "]"
    pbagg = con.execute(f"""
        WITH pb AS (
            SELECT game_id, team_id, game_date, minutes, fouls, points, starter,
                   ROW_NUMBER() OVER (PARTITION BY game_id, team_id ORDER BY minutes DESC) rn
            FROM read_parquet({pb_files}, union_by_name=True)
            WHERE season IN (2024, 2025, 2026, 2027)
              AND minutes IS NOT NULL AND minutes > 0
        )
        SELECT game_id, team_id, max(game_date) AS game_date,
               sum(minutes) AS tot_min,
               sum(CASE WHEN starter THEN minutes ELSE 0 END) AS starter_min,
               sum(CASE WHEN NOT starter THEN minutes ELSE 0 END) AS bench_min,
               count(CASE WHEN minutes >= 10 THEN 1 END) AS rot10,
               count(*) AS nused,
               sum(fouls) AS fouls,
               sum(CASE WHEN starter THEN fouls ELSE 0 END) AS starter_fouls,
               sum(points) AS points,
               sum(CASE WHEN NOT starter THEN points ELSE 0 END) AS bench_points,
               sum(CASE WHEN rn <= 7 THEN minutes ELSE 0 END) AS top7_min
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
    tb = tb[tb["team_score"].notna() & tb["possessions"].notna()].copy()
    for c in ["team_score", "opponent_team_score", "fgm", "fga", "ftm", "fta", "oreb", "dreb", "ast",
              "tov", "fouls", "steals", "blocks", "possessions", "periods"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    with np.errstate(divide="ignore", invalid="ignore"):
        tb["fta_rate"] = np.where(tb["fga"] > 0, tb["fta"] / tb["fga"], np.nan)
        tb["ft_pct"] = np.where(tb["fta"] > 0, tb["ftm"] / tb["fta"], np.nan)
        tb["fouls_poss"] = np.where(tb["possessions"] > 0, tb["fouls"] / tb["possessions"], np.nan)
        tb["pace"] = tb["possessions"]
    tb = tb.merge(pbagg.drop(columns=["game_date"], errors="ignore"), on=["game_id", "team_id"], how="left")
    with np.errstate(divide="ignore", invalid="ignore"):
        tb["bench_share"] = np.where(tb["tot_min"] > 0, tb["bench_min"] / tb["tot_min"], np.nan)
        tb["top7_share"] = np.where(tb["tot_min"] > 0, tb["top7_min"] / tb["tot_min"], np.nan)
    tb = tb.sort_values(["season", "team_id", "game_day", "game_id"]).reset_index(drop=True)
    X = tb[TEAM_ROLL_COLS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    out = np.full((len(tb), len(TEAM_ROLL_COLS)), np.nan)
    for _, idx in tb.groupby(["season", "team_id"], sort=False).indices.items():
        idx = np.asarray(idx); g = X[idx]
        for pos in range(1, len(idx)):
            sl = g[max(0, pos - 10):pos]
            cnt = np.isfinite(sl).sum(axis=0); sm = np.nansum(sl, axis=0)
            out[idx[pos]] = np.where(cnt > 0, sm / np.maximum(cnt, 1), np.nan)
    for j, c in enumerate(TEAM_ROLL_COLS):
        tb[c + "_roll"] = out[:, j]
    keep = ["season", "game_id", "team_id", "is_home"] + [c + "_roll" for c in TEAM_ROLL_COLS]
    tm = tb[keep].copy()
    h = (tm[tm["is_home"] == 1].drop(columns=["is_home", "team_id"])
         .rename(columns={c: c[:-5] + "_h" if c.endswith("_roll") else c + "_h"
                          for c in tm.columns if c not in ("season", "game_id", "team_id", "is_home")}))
    a = (tm[tm["is_home"] == 0].drop(columns=["is_home", "team_id"])
         .rename(columns={c: c[:-5] + "_a" if c.endswith("_roll") else c + "_a"
                          for c in tm.columns if c not in ("season", "game_id", "team_id", "is_home")}))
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
    gm["is_ot"] = (pd.to_numeric(gm["periods"], errors="coerce") > 2)
    gm["ft_pct_avg"] = 0.5 * (gm["ft_pct_h"].to_numpy(float) + gm["ft_pct_a"].to_numpy(float))
    gm["rot10_avg"] = 0.5 * (gm["rot10_h"].to_numpy(float) + gm["rot10_a"].to_numpy(float))
    gm["bench_share_avg"] = 0.5 * (gm["bench_share_h"].to_numpy(float) + gm["bench_share_a"].to_numpy(float))
    gm["fta_rate_avg"] = 0.5 * (gm["fta_rate_h"].to_numpy(float) + gm["fta_rate_a"].to_numpy(float))
    gm["fouls_poss_avg"] = 0.5 * (gm["fouls_poss_h"].to_numpy(float) + gm["fouls_poss_a"].to_numpy(float))
    gm["pace_avg"] = 0.5 * (gm["pace_h"].to_numpy(float) + gm["pace_a"].to_numpy(float))
    gm["abs_spread"] = np.abs(pd.to_numeric(gm["spread_line"], errors="coerce").to_numpy(float))
    gm["close8"] = (gm["abs_spread"] <= 8.0).astype(float)
    gm["total"] = pd.to_numeric(gm["home_score"], errors="coerce").to_numpy(float) + pd.to_numeric(gm["away_score"], errors="coerce").to_numpy(float)
    gm["margin"] = pd.to_numeric(gm["home_score"], errors="coerce").to_numpy(float) - pd.to_numeric(gm["away_score"], errors="coerce").to_numpy(float)
    gm["y_tot"] = gm["total"].to_numpy(float) - pd.to_numeric(gm["total_line"], errors="coerce").to_numpy(float)
    gm["y_mar"] = gm["margin"].to_numpy(float) + pd.to_numeric(gm["spread_line"], errors="coerce").to_numpy(float)
    hist = gm[gm["season_label"].isin(ALL_HIST)]
    log(f"NCAAB games rows={len(gm):,} hist={hist['season_label'].value_counts().to_dict()} "
        f"ot_rate_hist={float(hist['is_ot'].mean()):.4f} close8_rate={float(hist['close8'].mean()):.4f} "
        f"frac_vig_gt1={rv_audit['closing_lines_frac_vig_gt_1']}")
    return gm, rv_audit


# ---------------------------------------------------------------------------
# Feature scaler + design matrices (standardized on training fold only)
# ---------------------------------------------------------------------------
def fit_scaler(df):
    X = df[SCALE_COLS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0); sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd)


def make_design(df, sc):
    X = df[SCALE_COLS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, sc["med"][None, :])
    Z = np.clip((X - sc["mean"][None, :]) / sc["sd"][None, :], -5.0, 5.0)
    ft_z = Z[:, 0]; depth_z = Z[:, 1]; ftr_z = Z[:, 3]; pace_z = Z[:, 4]
    close8 = pd.to_numeric(df["close8"], errors="coerce").fillna(0.0).to_numpy(float)
    G = np.column_stack([np.ones(len(df)), close8, ft_z, depth_z,
                         close8 * ft_z, close8 * depth_z, ftr_z, pace_z])
    S = np.column_stack([np.ones(len(df)), ft_z, depth_z])
    return G, S


# ---------------------------------------------------------------------------
# Closed-form distributions: Student-t, Skellam, 2-regime foul-jump mixtures
# ---------------------------------------------------------------------------
def _log_t_pdf(y, mu, sig, nu):
    z = (y - mu) / sig
    return (gammaln((nu + 1.0) / 2.0) - gammaln(nu / 2.0) - 0.5 * np.log(nu * math.pi)
            - np.log(sig) - 0.5 * (nu + 1.0) * np.log1p(z * z / nu))


def fit_b1_t(y, maxiter=200):
    y = np.asarray(y, float); y = y[np.isfinite(y)]; n = len(y)
    sd0 = float(np.std(y)); sd0 = sd0 if sd0 > 1e-6 else 1.0

    def obj(theta):
        b0, ldf = theta
        df = 2.0 + math.exp(np.clip(ldf, -3.0, 6.0)); sig = math.exp(b0)
        z = y / sig; z2 = z * z; den = df + z2
        nll = (np.sum(b0 + 0.5 * (df + 1.0) * np.log1p(z2 / df))
               + n * (gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi)))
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


def skellam_logpmf(k, e, tau):
    """Skellam(lambda1, lambda2) with lambda1-lambda2=e, lambda1+lambda2=|e|+2*tau."""
    l1 = np.maximum(e, 0.0) + tau
    l2 = np.maximum(-e, 0.0) + tau
    r = np.sqrt(l1 * l2); x = 2.0 * r
    kk = np.asarray(k, float); v = np.abs(kk)
    return (-(np.sqrt(l1) - np.sqrt(l2)) ** 2 + 0.5 * kk * np.log(l1 / l2)
            + np.log(np.maximum(ive(v, x), 1e-300)))


def jump_weights(j):
    d = JGRID[None, :] - j[:, None]
    w = np.exp(-0.5 * (d / 1.5) ** 2)
    return w / w.sum(1, keepdims=True)


def _mk_bnds_t():
    return ([(math.log(3.0), math.log(60.0)), (math.log(0.05), math.log(98.0)),
             (math.log(3.0), math.log(60.0)), (math.log(0.05), math.log(98.0))]
            + [(-6.0, 6.0)] * 8 + [(-6.0, 6.0)] * 3)


def _unpack_t(x):
    return (math.exp(x[0]), 2.0 + math.exp(np.clip(x[1], -3.0, 6.0)),
            math.exp(x[2]), 2.0 + math.exp(np.clip(x[3], -3.0, 6.0)), x[4:12], x[12:15])


def _x0_t(b1):
    sd0, df0 = b1["sigma"], b1["df"]
    return np.array([math.log(sd0), math.log(max(df0 - 2.0, 0.1)),
                     math.log(sd0 * 1.3), math.log(max(df0 - 2.0, 0.1))]
                    + [-3.0] + [0.0] * 7 + [0.0] * 3)


def fit_tmix_total(y, G, S, b1, maxiter=300):
    def obj(x):
        sig0, nu0, sig1, nu1, g, d = _unpack_t(x)
        w = np.clip(expit(G @ g), 1e-7, 1 - 1e-7)
        j = 6.0 + 8.0 * expit(S @ d)
        ll = np.logaddexp(np.log(1.0 - w) + _log_t_pdf(y, 0.0, sig0, nu0),
                          np.log(w) + _log_t_pdf(y, j, sig1, nu1))
        return float(-np.sum(ll) + 0.5e-3 * (np.sum(g * g) + np.sum(d * d)))
    res = minimize(obj, _x0_t(b1), method="L-BFGS-B", bounds=_mk_bnds_t(),
                   options={"maxiter": maxiter, "ftol": 1e-10})
    sig0, nu0, sig1, nu1, g, d = _unpack_t(res.x)
    return dict(model="M_FOUL_TMIX", sig0=sig0, nu0=nu0, sig1=sig1, nu1=nu1,
                g=g, d=d, converged=bool(res.success), iters=int(res.nit), nll=float(res.fun))


def fit_tmix_spread(y, G, S, b1, spread_line, maxiter=300):
    sign = np.sign(-spread_line.astype(float))

    def obj(x):
        sig0, nu0, sig1, nu1, g, d = _unpack_t(x)
        w = np.clip(expit(G @ g), 1e-7, 1 - 1e-7)
        j = 6.0 + 8.0 * expit(S @ d)
        mu = sign * 0.3 * j
        ll = np.logaddexp(np.log(1.0 - w) + _log_t_pdf(y, 0.0, sig0, nu0),
                          np.log(w) + _log_t_pdf(y, mu, sig1, nu1))
        return float(-np.sum(ll) + 0.5e-3 * (np.sum(g * g) + np.sum(d * d)))
    res = minimize(obj, _x0_t(b1), method="L-BFGS-B", bounds=_mk_bnds_t(),
                   options={"maxiter": maxiter, "ftol": 1e-10})
    sig0, nu0, sig1, nu1, g, d = _unpack_t(res.x)
    return dict(model="M_FOUL_TMIX", sig0=sig0, nu0=nu0, sig1=sig1, nu1=nu1,
                g=g, d=d, converged=bool(res.success), iters=int(res.nit), nll=float(res.fun))


def fit_sk_total(y, G, S, b1, maxiter=300):
    def obj(x):
        sig0, nu0, sig1, nu1, g, d = _unpack_t(x)
        w = np.clip(expit(G @ g), 1e-7, 1 - 1e-7)
        j = 6.0 + 8.0 * expit(S @ d)
        jw = jump_weights(j)
        lp0 = _log_t_pdf(y, 0.0, sig0, nu0)
        lmat = _log_t_pdf(y[:, None] - JGRID[None, :], 0.0, sig1, nu1)
        lpj = np.log(jw) + lmat
        m = lpj.max(axis=1)
        lp1 = m + np.log(np.exp(lpj - m[:, None]).sum(axis=1))
        ll = np.logaddexp(np.log(1.0 - w) + lp0, np.log(w) + lp1)
        return float(-np.sum(ll) + 0.5e-3 * (np.sum(g * g) + np.sum(d * d)))
    res = minimize(obj, _x0_t(b1), method="L-BFGS-B", bounds=_mk_bnds_t(),
                   options={"maxiter": maxiter, "ftol": 1e-10})
    sig0, nu0, sig1, nu1, g, d = _unpack_t(res.x)
    return dict(model="M_FOUL_SKELLAM", sig0=sig0, nu0=nu0, sig1=sig1, nu1=nu1,
                g=g, d=d, converged=bool(res.success), iters=int(res.nit), nll=float(res.fun))


def fit_sk_spread(y_margin, e, G, S, maxiter=180):
    sign = np.sign(e)

    def obj(x):
        tau0, tau1 = math.exp(x[0]), math.exp(x[1])
        g = x[2:10]; d = x[10:13]
        w = np.clip(expit(G @ g), 1e-7, 1 - 1e-7)
        j = 6.0 + 8.0 * expit(S @ d)
        mu = sign * 0.3 * j
        lp0 = skellam_logpmf(y_margin, e, tau0)
        lp1 = skellam_logpmf(y_margin, e + mu, tau1)
        ll = np.logaddexp(np.log(1.0 - w) + lp0, np.log(w) + lp1)
        return float(-np.sum(ll) + 0.5e-3 * (np.sum(g * g) + np.sum(d * d)))
    x0 = np.array([math.log(49.0), math.log(120.0)] + [-3.0] + [0.0] * 7 + [0.0] * 3)
    bnds = ([(math.log(5.0), math.log(300.0)), (math.log(5.0), math.log(300.0))]
            + [(-6.0, 6.0)] * 8 + [(-6.0, 6.0)] * 3)
    res = minimize(obj, x0, method="L-BFGS-B", bounds=bnds,
                   options={"maxiter": maxiter, "ftol": 1e-10})
    return dict(model="M_FOUL_SKELLAM", tau0=math.exp(res.x[0]), tau1=math.exp(res.x[1]),
                g=res.x[2:10], d=res.x[10:13], converged=bool(res.success),
                iters=int(res.nit), nll=float(res.fun))


def sk_surv_grid(evec, tau, kmin):
    """Exact Skellam survival P(M >= kmin[i, j]) on integer support [-SK_K, SK_K]."""
    n, nd = kmin.shape
    l1 = np.maximum(evec, 0.0) + tau
    l2 = np.maximum(-evec, 0.0) + tau
    l1b = np.broadcast_to(l1[:, None], (n, len(SK_KG)))
    l2b = np.broadcast_to(l2[:, None], (n, len(SK_KG)))
    kk = np.broadcast_to(SK_KD[None, :], (n, len(SK_KG)))
    lp = (-(np.sqrt(l1b) - np.sqrt(l2b)) ** 2 + 0.5 * kk * np.log(l1b / l2b)
          + np.log(np.maximum(ive(SK_KABS[None, :], 2.0 * np.sqrt(l1b * l2b)), 1e-300)))
    pmf = np.exp(lp)
    Ssurv = np.cumsum(pmf[:, ::-1], axis=1)[:, ::-1]
    idxs = np.clip(kmin + SK_K, 0, len(SK_KG) - 1)
    out = Ssurv[np.arange(n)[:, None], idxs]
    return np.where(kmin < -SK_K, 1.0, np.where(kmin > SK_K, 0.0, out))


def predict_grid(market, model, m, G, S, spread_line, deltas):
    """Return (n, len(deltas)) probability P(y_resid > delta) for the mixture model."""
    n = len(G); nd = len(deltas)
    dl = np.tile(np.asarray(deltas, float), n).reshape(n, nd)
    w = expit(G @ m["g"])
    j = 6.0 + 8.0 * expit(S @ m["d"])
    if market == "total":
        base = tdist.sf(dl / m["sig0"], m["nu0"])
        if model == "M_FOUL_TMIX":
            p1 = tdist.sf((dl - j[:, None]) / m["sig1"], m["nu1"])
        else:
            jw = jump_weights(j)
            p1 = np.zeros((n, nd), float)
            for ki, k in enumerate(JGRID):
                p1 += jw[:, ki][:, None] * tdist.sf((dl - k) / m["sig1"], m["nu1"])
        return (1.0 - w)[:, None] * base + w[:, None] * p1
    sign = np.sign(-np.asarray(spread_line, float))
    mu = sign * 0.3 * j
    if model == "M_FOUL_TMIX":
        base = tdist.sf(dl / m["sig0"], m["nu0"])
        p1 = tdist.sf((dl - mu[:, None]) / m["sig1"], m["nu1"])
        return (1.0 - w)[:, None] * base + w[:, None] * p1
    e = -np.asarray(spread_line, float)
    kmin = (np.floor(dl + e[:, None]) + 1.0).astype(int)
    p0 = sk_surv_grid(e, m["tau0"], kmin)
    p1 = sk_surv_grid(e + mu, m["tau1"], kmin)
    return (1.0 - w)[:, None] * p0 + w[:, None] * p1


# ---------------------------------------------------------------------------
# Historical OOS fold evaluation vs B1_market_close
# ---------------------------------------------------------------------------
def fit_market_models(tr, market, maxiter_sk=180):
    ycol = "y_tot" if market == "total" else "y_mar"
    y = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
    b1 = fit_b1_t(y)
    sc = fit_scaler(tr)
    G, S = make_design(tr, sc)
    sp = pd.to_numeric(tr["spread_line"], errors="coerce").to_numpy(float)
    if market == "total":
        m_t = fit_tmix_total(y, G, S, b1)
        m_s = fit_sk_total(y, G, S, b1)
    else:
        m_t = fit_tmix_spread(y, G, S, b1, sp)
        m_s = fit_sk_spread(pd.to_numeric(tr["margin"], errors="coerce").to_numpy(float), -sp, G, S,
                            maxiter=maxiter_sk)
    return dict(b1=b1, scaler=sc, models={"M_FOUL_TMIX": m_t, "M_FOUL_SKELLAM": m_s})


def add_hist_score_test(market, fold, model, res, n_games, n_rows):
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


def add_ece_test(market, model, cell_name, g):
    y = g["y"]; p_m = g["p_m"]; p_b = g["p_b"]
    if len(y) < MIN_CELL_N:
        rec = dict(id=f"ECE|NCAAB|{market}|{model}|{cell_name}", part="hist", family="alt_tail_ece",
                   kind="ece", sport="NCAAB", market=market, model=model, fold="F1+F2",
                   metric="ece_10bin", band=cell_name, cluster="gid+date", baseline="B1_market_close",
                   n=int(len(y)), delta=None, ci_gid=[None, None], ci_date=[None, None],
                   p_value=1.0, status="skipped_n<30")
        TESTS.append(rec)
        return rec
    ece_m = float(ece_10bin(p_m, y)); ece_b = float(ece_10bin(p_b, y))
    bd_g = boot_ece_diff(p_m, p_b, y, g["gid"], seed=next_seed())
    bd_d = boot_ece_diff(p_m, p_b, y, g["date"], seed=next_seed())
    rec = dict(id=f"ECE|NCAAB|{market}|{model}|{cell_name}", part="hist", family="alt_tail_ece",
               kind="ece", sport="NCAAB", market=market, model=model, fold="F1+F2",
               metric="ece_10bin", band=cell_name, cluster="gid+date", baseline="B1_market_close",
               n=int(len(y)), ece_model=ece_m, ece_b1=ece_b, delta=float(ece_m - ece_b),
               ci_gid=bd_g["ci"], ci_date=bd_d["ci"], p_gid=bd_g["p_two"], p_date=bd_d["p_two"],
               p_value=float(max(bd_g["p_two"], bd_d["p_two"])), status="ok")
    TESTS.append(rec)
    return rec


def run_hist_all(gm):
    log("=== historical OOS 2-regime foul-jump mixtures vs B1_market_close (NCAAB F1/F2) ===")
    hist = gm[gm["season_label"].isin(ALL_HIST)].copy()
    hist_summaries = []
    params_by_fold = {}
    ece_store = {m: {mk: [] for mk in MARKETS} for m in MODELS}
    for fold in FOLDS:
        fname = fold["name"]
        tr = hist[hist["season_label"].isin(fold["train"])].copy()
        te = hist[hist["season_label"] == fold["test"]].copy()
        tr = tr[tr["y_tot"].notna() & tr["y_mar"].notna()].copy()
        te = te[te["y_tot"].notna() & te["y_mar"].notna()].copy()
        if len(tr) < 100 or len(te) < 50:
            log(f"  skip {fname}: train={len(tr)} test={len(te)}")
            continue
        for market in MARKETS:
            ycol = "y_tot" if market == "total" else "y_mar"
            fit = fit_market_models(tr, market)
            b1 = fit["b1"]; sc = fit["scaler"]
            Gte, Ste = make_design(te, sc)
            sp_te = pd.to_numeric(te["spread_line"], errors="coerce").to_numpy(float)
            yte = pd.to_numeric(te[ycol], errors="coerce").to_numpy(float)
            n = len(te); nd = len(GRID)
            dl = np.tile(GRID, n).reshape(n, nd)
            ybin = (yte[:, None] > dl).astype(float)
            p_b1 = tdist.sf(dl / b1["sigma"], b1["df"])
            grid = dict(dl=dl.ravel(), ybin=ybin.ravel(), p_b1=p_b1.ravel(),
                        gid=np.repeat(te["gid"].astype(str).to_numpy(), nd),
                        date=np.repeat(te["date"].astype(str).to_numpy(), nd),
                        spread_line=np.repeat(sp_te, nd))
            params_by_fold[f"{fname}|{market}"] = dict(
                n_train=int(len(tr)), n_test=int(len(te)), b1=b1,
                models={m: {k: (v.tolist() if isinstance(v, np.ndarray) else v)
                            for k, v in mod.items()} for m, mod in fit["models"].items()})
            for model in MODELS:
                mod = fit["models"][model]
                p = predict_grid(market, model, mod, Gte, Ste, sp_te, GRID)
                res = score_grid_vs_b1(grid, p.ravel())
                rec = add_hist_score_test(market, fname, model, res, int(te["gid"].nunique()),
                                          len(grid["dl"]))
                w = expit(Gte @ mod["g"]); j = 6.0 + 8.0 * expit(Ste @ mod["d"])
                hist_summaries.append(dict(
                    market=market, fold=fname, model=model, n_test=int(len(te)),
                    n_train=int(len(tr)), b1_sigma=b1["sigma"], b1_df=b1["df"],
                    w_mean=float(w.mean()), j_mean=float(j.mean()),
                    delta_brier=rec["delta_brier"], delta_logloss=rec["delta_logloss"],
                    p_joint=rec["p_value"],
                    brier_ci_gid=rec["ci_brier_gid"], brier_ci_date=rec["ci_brier_date"],
                    ll_ci_gid=rec["ci_ll_gid"], ll_ci_date=rec["ci_ll_date"]))
                mask = (grid["dl"] >= 10.0 - 1e-9) if market == "total" else (np.abs(grid["spread_line"]) <= 4.0 + 1e-9)
                ece_store[model][market].append(dict(
                    p_m=p.ravel()[mask], p_b=grid["p_b1"][mask], y=grid["ybin"][mask],
                    gid=grid["gid"][mask], date=grid["date"][mask]))
                log(f"  NCAAB {market} {model} {fname}: n_test={len(te)} "
                    f"dBrier={rec['delta_brier']:+.5f} dLL={rec['delta_logloss']:+.5f} "
                    f"p_joint={rec['p_value']:.4f} w={w.mean():.3f} j={j.mean():.2f} conv={mod['converged']}")
    ece_diag = []
    for model in MODELS:
        for market in MARKETS:
            chunks = ece_store[model][market]
            if not chunks:
                continue
            cat = lambda key: np.concatenate([c[key] for c in chunks])
            g = dict(p_m=cat("p_m"), p_b=cat("p_b"), y=cat("y"), gid=cat("gid"), date=cat("date"))
            cell_name = "delta>=+10 alt-OVER" if market == "total" else "abs(spread_line)<=4 close"
            rec = add_ece_test(market, model, cell_name, g)
            ece_diag.append(dict(market=market, model=model, fold="F1+F2", cell=cell_name,
                                 n=rec["n"], ece_model=rec.get("ece_model"),
                                 ece_b1=rec.get("ece_b1"), delta=rec.get("delta"),
                                 ci_gid=rec.get("ci_gid"), ci_date=rec.get("ci_date"),
                                 p_value=rec.get("p_value")))
            log(f"  ECE {market} {model} {cell_name}: n={rec['n']} dECE={fnum(rec.get('delta'),5)} "
                f"p={fnum(rec.get('p_value'),4)}")
    return dict(hist_summaries=hist_summaries, ece_diag=ece_diag, params_by_fold=params_by_fold)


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
                                "home_score", "away_score", "total_line", "spread_line", "is_ot"]
                               + [c for c in FOUL_FEATURE_COLS if c in cg.columns]))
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
        for fc in FOUL_FEATURE_COLS:
            if hasattr(r, fc):
                d[fc] = float(getattr(r, fc)) if pd.notna(getattr(r, fc)) else np.nan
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
    legs["close8"] = (pd.to_numeric(legs["spread_line"], errors="coerce").abs() <= 8.0).astype(float)
    mapping = dict(n_gks=int(qdf_nc["gk"].nunique()), n_games=int(legs["gk"].nunique()),
                   n_mapped=int(mp["game_id"].notna().sum()), match_score_min_kept=1.3,
                   outcome_agreement_all=agree_all, outcome_agreement_total=agree_tot,
                   outcome_agreement_spread=agree_spr, n_legs_kept=int(len(legs)),
                   n_dates=int(legs["date"].nunique()) if len(legs) else 0,
                   n_alt=int(legs["alt"].sum()) if len(legs) else 0)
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
        G, S = make_design(sub, fit["scaler"])
        sp = pd.to_numeric(sub["spread_line"], errors="coerce").to_numpy(float)
        dl = sub["delta"].to_numpy(float)
        b1 = fit["b1"]
        out.loc[m, "p_b1"] = tdist.sf(dl / b1["sigma"], b1["df"])
        for model in MODELS:
            mod = fit["models"][model]
            kmin = None
            if market == "spread" and model == "M_FOUL_SKELLAM":
                e = -sp
                kmin = (np.floor(dl + e) + 1.0).astype(int).reshape(-1, 1)
                w = expit(G @ mod["g"]); j = 6.0 + 8.0 * expit(S @ mod["d"])
                mu = np.sign(-sp) * 0.3 * j
                p0 = sk_surv_grid(e, mod["tau0"], kmin).ravel()
                p1 = sk_surv_grid(e + mu, mod["tau1"], kmin).ravel()
                p = (1.0 - w) * p0 + w * p1
            else:
                # direct scalar evaluation at each leg delta
                w = expit(G @ mod["g"]); j = 6.0 + 8.0 * expit(S @ mod["d"])
                if market == "total":
                    base = tdist.sf(dl / mod["sig0"], mod["nu0"])
                    if model == "M_FOUL_TMIX":
                        p1 = tdist.sf((dl - j) / mod["sig1"], mod["nu1"])
                    else:
                        jw = jump_weights(j)
                        p1 = np.zeros(len(dl), float)
                        for ki, k in enumerate(JGRID):
                            p1 += jw[:, ki] * tdist.sf((dl - k) / mod["sig1"], mod["nu1"])
                else:
                    mu = np.sign(-sp) * 0.3 * j
                    base = tdist.sf(dl / mod["sig0"], mod["nu0"])
                    p1 = tdist.sf((dl - mu) / mod["sig1"], mod["nu1"])
                p = (1.0 - w) * base + w * p1
            out.loc[m, f"p_{model}"] = p
    return out


def f3_scoring_diag(legs):
    out = {}
    for mk in MARKETS:
        sub = legs[legs["market"] == mk].copy()
        for mod in MODELS:
            pcol = f"p_{mod}"
            for pop, m in [("all", np.ones(len(sub), bool)), ("alt", sub["alt"].to_numpy(bool))]:
                s = sub.loc[m]
                ok = (np.isfinite(pd.to_numeric(s[pcol], errors="coerce")) & np.isfinite(s["ya"])
                      & (s["ya"] > 0) & (s["ya"] < 1))
                s = s.loc[ok]
                if len(s) < MIN_CELL_N:
                    continue
                y = s["y_yes"].to_numpy(float)
                pm = np.clip(pd.to_numeric(s[pcol], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
                p_mkt = np.clip(s["ya"].to_numpy(float), 1e-6, 1 - 1e-6)
                out[f"{mk}|{pop}|{mod}"] = dict(
                    n=int(len(s)), n_gk=int(s["gid"].nunique()), n_dates=int(s["date"].nunique()),
                    brier_mkt=float(np.mean((p_mkt - y) ** 2)),
                    brier_model=float(np.mean((pm - y) ** 2)),
                    ll_mkt=float(np.mean(_ll(p_mkt, y))), ll_model=float(np.mean(_ll(pm, y))),
                    delta_brier=float(np.mean((pm - y) ** 2 - (p_mkt - y) ** 2)),
                    delta_logloss=float(np.mean(_ll(pm, y) - _ll(p_mkt, y))))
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


def add_f3_roi_test(z, market, model, policy="edge_alt", edge_min=0.01):
    pcol = f"p_{model}"
    sel = (z["market"] == market).to_numpy()
    if policy == "edge_alt":
        sel = sel & z["alt"].astype(bool).to_numpy()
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
                rec_arm[f"p_pos_fill_{tag}_{cl_name}"] = bg.get("p_roi_fill_pos")
            p_pos_g = st.get("ci_gid", {}).get("p_roi_fill_pos")
            p_pos_d = st.get("ci_date", {}).get("p_roi_fill_pos")
            if p_pos_g is not None and p_pos_d is not None:
                rec_arm[f"p_maker_two_{tag}"] = float(min(1.0, 2.0 * min(p_pos_g, p_pos_d)))
        log(f"  maker {arm['label']}: matched={n_match}/{len(tr)} "
            f"fills_bid={rec_arm.get('n_fill_bid')} fills_bid1c={rec_arm.get('n_fill_bid1c')}")
    # family BH/Holm across maker cells (diagnostic family, shadow cache < 15 ET dates)
    mk_p = [a.get("p_maker_two_bid") for a in arms_out]
    ok_idx = [i for i, v in enumerate(mk_p) if v is not None and np.isfinite(v)]
    if ok_idx:
        qbh = bh_adjust([mk_p[i] for i in ok_idx])
        qhm = holm_adjust([mk_p[i] for i in ok_idx])
        for i, qb, qh in zip(ok_idx, qbh, qhm):
            arms_out[i]["q_maker_bh"] = float(qb)
            arms_out[i]["q_maker_holm"] = float(qh)
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=len(matched_store),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. Shadow cache covers "
                      "10 ET dates (<15) -> maker diagnostics only, never sole basis for EDGE/DEPLOYABLE."))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary model predictions on F3 legs)
# ---------------------------------------------------------------------------
def run_frozen_eval(z, pcol):
    log(f"=== frozen_evaluator + blind_recompute on primary F3 {PRIMARY_MODEL} model ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 all mapped real Kalshi NCAAB total/spread legs; p_market=real yes ask; taker fee")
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
               "--study-id", STUDY, "--variant-id", "F3_NCAAB_FOUL_MIX_SKELLAM_YES_all",
               "--family", "fbq577_foul_regime_mix", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NCAAB_FOUL_MIX_SKELLAM_YES_all"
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


def mechanism_stats(hist):
    rows = []
    close8 = hist["close8"].to_numpy(float)
    ft_med = float(pd.to_numeric(hist["ft_pct_avg"], errors="coerce").median())
    depth_med = float(pd.to_numeric(hist["rot10_avg"], errors="coerce").median())
    ft_hi = (pd.to_numeric(hist["ft_pct_avg"], errors="coerce").to_numpy(float) >= ft_med).astype(int)
    depth_hi = (pd.to_numeric(hist["rot10_avg"], errors="coerce").to_numpy(float) >= depth_med).astype(int)
    for tag, split in [("ft_pct_high", ft_hi), ("depth_high", depth_hi)]:
        for c8 in [0, 1]:
            for hi in [0, 1]:
                m = (close8 == c8) & (split == hi)
                s = hist.loc[m]
                if len(s) < 20:
                    continue
                yt = pd.to_numeric(s["y_tot"], errors="coerce").to_numpy(float)
                ym = pd.to_numeric(s["y_mar"], errors="coerce").to_numpy(float)
                rows.append(dict(split=tag, close8=bool(c8), high=bool(hi), n=int(len(s)),
                                 mean_tot_resid=float(np.nanmean(yt)), sd_tot_resid=float(np.nanstd(yt)),
                                 p_tot_ge10=float(np.nanmean(yt >= 10.0)),
                                 p_tot_ge14=float(np.nanmean(yt >= 14.0)),
                                 p_abs_mar_ge10=float(np.nanmean(np.abs(ym) >= 10.0)),
                                 ot_rate=float(s["is_ot"].mean())))
    return rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    f3 = load_f3_panel()
    cov_full = f3["cov_full"]; cov_series = f3["cov_series"]; qdf = f3["qdf"]
    f3_excl = dict(nov_28_29=int(f3["n_excluded_nov"]), no_result=int(f3["n_no_res_dropped"]))
    gm, rv_audit = build_ncaab_dataset()
    hist = gm[gm["season_label"].isin(ALL_HIST)].copy()
    game_audit = dict(
        games_by_season={k: int(v) for k, v in hist["season_label"].value_counts().sort_index().items()},
        f3_games_2026_27=int((gm["season_label"] == "2026-27").sum()),
        ot_rate_hist=float(hist["is_ot"].mean()),
        close8_rate_hist=float(hist["close8"].mean()),
        ft_pct_avg_mean_hist=float(pd.to_numeric(hist["ft_pct_avg"], errors="coerce").mean()),
        rot10_avg_mean_hist=float(pd.to_numeric(hist["rot10_avg"], errors="coerce").mean()),
        mechanism=mechanism_stats(hist),
    )

    hist_out = run_hist_all(gm)

    # Final models fit on ALL_HIST for F3
    log("fitting final 2-regime foul-jump mixtures on ALL_HIST for F3 ...")
    tr_all = hist[hist["y_tot"].notna() & hist["y_mar"].notna()].copy()
    final_fits = {}
    final_params = []
    for market in MARKETS:
        fit = fit_market_models(tr_all, market)
        final_fits[market] = fit
        b1 = fit["b1"]
        for model in MODELS:
            mod = fit["models"][model]
            rec = dict(market=market, model=model, n_train=int(len(tr_all)),
                       b1_sigma=b1["sigma"], b1_df=b1["df"],
                       converged=mod.get("converged"), iters=mod.get("iters"),
                       nll=mod.get("nll"))
            for k in ["sig0", "nu0", "sig1", "nu1", "tau0", "tau1"]:
                if k in mod:
                    rec[k] = float(mod[k])
            rec["g"] = [float(v) for v in np.asarray(mod["g"], float)]
            rec["d"] = [float(v) for v in np.asarray(mod["d"], float)]
            final_params.append(rec)
            log(f"  final {market} {model}: conv={mod.get('converged')} iters={mod.get('iters')} "
                f"g={np.round(mod['g'], 2).tolist()} d={np.round(mod['d'], 2).tolist()}")
        sc = fit["scaler"]
        final_fits[market]["scaler"] = sc
    rv_audit["ncaab_audit"] = {k: v for k, v in rv_audit.items() if k != "ncaab_legs_price_source_rows"}

    # F3 mapping + scoring
    qdf_nc = qdf[qdf["market"].isin(MARKETS)].copy()
    legs, f3_mapping = build_f3_ncaab(qdf_nc, gm)
    legs = score_f3_legs(legs, final_fits) if len(legs) else legs
    f3_diag = f3_scoring_diag(legs) if len(legs) else {}

    # F3 real-ask taker ROI arms (4 formal cells)
    arm_trades = []
    arm_rows = []
    if len(legs):
        for market in MARKETS:
            for model in MODELS:
                arm, rec = add_f3_roi_test(legs, market, model, policy="edge_alt", edge_min=0.01)
                if arm is not None:
                    arm_trades.append(arm)
                arm_rows.append(rec)
    maker = run_maker_sim(arm_trades) if arm_trades else dict(arms=[], shadow_cache_rows=0, shadow_dates=[])

    assert len(TESTS) <= 16, f"pre-registered test cap exceeded: {len(TESTS)}"
    mult = apply_multiplicity()
    gates = compute_gates(maker)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    pcol_primary = f"p_{PRIMARY_MODEL}"
    frozen, blind = run_frozen_eval(legs, pcol_primary) if len(legs) else (dict(preds_rows=0), None)

    # Diagnostics for report
    score_tests = [t for t in TESTS if t.get("kind") == "score"]
    roi_tests = [t for t in TESTS if t.get("kind") == "roi" and t.get("roi") is not None]
    best_hist = sorted(score_tests, key=lambda t: (t.get("delta_brier") if t.get("delta_brier") is not None else 9))[:4]
    near_roi = sorted(roi_tests, key=lambda t: -(t.get("roi") or -9))[:5]
    if verdict == "NO EDGE":
        why = (
            "No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close reached BH q<=0.05 "
            "and/or no positive post-fee real-ask F3 taker ROI passed both gid and ET-date 95% CIs >0 "
            "with BH q<=0.05. Maker shadow cache covers 10 ET dates (<15), so maker fill-conditional "
            "results are diagnostic only. Nearest F3 taker arms="
            + json.dumps([dict(id=t["id"], n=t.get("n"), roi=round(t.get("roi", 0), 4),
                               ci_gid=t.get("ci_gid"), ci_date=t.get("ci_date"),
                               q_bh=t.get("q_bh")) for t in near_roi])
            + ".")
    else:
        why = ("Gate(s) met; nearest F3 arms="
               + json.dumps([dict(id=t["id"], n=t.get("n"), roi=round(t.get("roi", 0), 4),
                                  q_bh=t.get("q_bh")) for t in near_roi])
               + "; global Holm q<=0.05 count=" + str(mult["n_holm_0_05"]) + ".")
    next_hyp = (
        "Capture NCAAB play-by-play T-2:00 margin/foul/FT states so regime membership can be observed "
        "instead of proxied by pregame close8, and run a forward shadow-fill maker arm once the shadow "
        "cache includes 20+ ET dates of NCAAB total/spread quotes.")
    limitations = (
        "Regime gate uses pregame causal 10-game rolling team-box/player-box priors (FT%, rotation depth, "
        "FTA rate, pace) z-scored on training folds only; T-2:00 margin 1-8 is proxied by the closing "
        "line |spread|<=8 because no NCAAB play-by-play data exists locally. Historical F1/F2 gate uses "
        "closing-line-centered alt-rung grids (real-vig closing lines), while F3 ROI uses real Kalshi asks "
        "with exact ceil fees; maker shadow cache covers 10 ET dates and is diagnostic only. No live wiring.")
    result = dict(
        study=STUDY,
        spec=("FBQ-577: two-regime endgame intentional-foul jump mixture (Skellam margin + T-2:00 "
              "foul-game +6..+14 pt jump scaled by FT% and bench depth) for NCAAB alt-totals & alt-spreads"),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=cov_full, f3_series_coverage=cov_series, f3_excluded=f3_excl,
        f3_mapping=f3_mapping, f3_total_legs=int(len(legs)) if len(legs) else 0,
        realvig_audit=rv_audit, data_audit=game_audit,
        hist_summaries=hist_out["hist_summaries"], ece_diag=hist_out["ece_diag"],
        fold_params=hist_out["params_by_fold"], final_params=final_params,
        f3_scoring_diag=f3_diag, f3_arm_summary=arm_rows,
        maker=maker, tests=TESTS,
        why_it_missed=why, next_hypothesis=next_hyp, limitations=limitations,
        frozen_evaluator=frozen, blind_recompute=blind,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq577_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


# ---------------------------------------------------------------------------
# Output writing
# ---------------------------------------------------------------------------
def save_outputs(result):
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-577: Two-Regime Endgame Intentional-Foul Jump Mixture (Skellam Margin + T-2:00 Foul-Game Points) for NCAAB Alt-Totals & Alt-Spreads")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); alt-tail ECE (diagnostic only) pass={g['alt_tail_ece_pass']} ({g['n_ece_pass_tests']} tests); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic only)")
    L.append(f"- **Multiplicity:** formal tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; mapped legs={r['f3_total_legs']:,}; Nov 28-29 excluded (n={r['f3_excluded']['nov_28_29']}); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** fs_parlay_legs NCAAB price sources={json.dumps(r['realvig_audit'].get('price_source_counts', {}))}; translated_main_fair rows used=0; SQLite opened=none; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows={r['maker'].get('shadow_cache_rows', 0):,} (shadow dates={r['maker'].get('shadow_dates')}); no live/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/player_box_*.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `fs_parlay_legs.parquet` (audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; no SQLite opened.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Historical games: {json.dumps(r['data_audit']['games_by_season'])}; F3 2026-27 games={r['data_audit']['f3_games_2026_27']}; OT rate hist={fnum(r['data_audit']['ot_rate_hist'], 4)}; close8 (|spread|<=8) rate hist={fnum(r['data_audit']['close8_rate_hist'], 4)}; mean FT%={fnum(r['data_audit']['ft_pct_avg_mean_hist'], 4)}; mean rotation (rot10)={fnum(r['data_audit']['rot10_avg_mean_hist'], 2)}.")
    L.append(f"- Real-vig audit: {r['realvig_audit']['note']}")
    L.append(f"- F3 outcome mapping: {json.dumps(r['f3_mapping'])}")
    L.append("")
    L.append("## 2. Pre-Registered Two-Regime Foul-Jump Equation & 16-Test Battery")
    L.append("- `B1_market_close`: constant symmetric Student-t centered at the real-vig closing line (`y_resid = t(0, sigma_b1, nu_b1)`); F3 market baseline is the real Kalshi yes ask.")
    L.append("- `M_FOUL_TMIX`: `f(y_i) = (1-w_i) t(y_i; 0, s0, nu0) + w_i t(y_i; mu_i, s1, nu1)`, with `j_i = 6 + 8*sigmoid(d0 + d1*FT_z + d2*Depth_z)` in [6,14] pts; total `mu_i = j_i`; spread `mu_i = -sign(spread_line_i)*0.3*j_i` (favorite-directed).")
    L.append("- `M_FOUL_SKELLAM` (primary): spread margin ~ `(1-w) Skellam(e_i; tau0) + w Skellam(e_i+mu_i; tau1)` with `e_i = -spread_line_i`, `lambda1 = max(e,0)+tau`, `lambda2 = max(-e,0)+tau`; total ~ `(1-w) t(y; 0, s0, nu0) + w*sum_{k=6..14} q_k(j_i) t(y-k; 0, s1, nu1)` with truncated Gaussian weights `q_k(j)` around `j_i`.")
    L.append("- Regime weight `w_i = sigmoid(G_i gamma)`, `G = [1, close8, FT_z, Depth_z, close8*FT_z, close8*Depth_z, FTR_z, Pace_z]`; `close8 = I(|spread_line|<=8)` is the pregame proxy for a 1-8 margin at T-2:00; FT% and bench depth (rot10) scale the jump; all causal 10-game priors are z-scored on the training fold only.")
    L.append("- 16 formal tests: 8 historical OOS joint Brier+LogLoss IUT (2 models x 2 markets x 2 folds), 4 pooled alt-tail ECE diagnostics (2 models x 2 markets), 4 F3 real-ask taker ROI cells (2 models x 2 markets, edge>=0.01 on alt legs, exact ceil taker fee). BH/Holm across all 16.")
    L.append("")
    L.append("## 3. Final Model Parameters (fit 2023-24..2025-26)")
    rows = []
    for fp in r["final_params"]:
        gs = ",".join(fnum(v, 2) for v in fp.get("g", []))
        ds = ",".join(fnum(v, 2) for v in fp.get("d", []))
        rows.append([fp["market"], fp["model"], fp["n_train"], fnum(fp["b1_sigma"], 2),
                     fnum(fp["b1_df"], 2), fnum(fp.get("sig0"), 2), fnum(fp.get("nu0"), 1),
                     fnum(fp.get("sig1"), 2), fnum(fp.get("nu1"), 1), fnum(fp.get("tau0"), 1),
                     fnum(fp.get("tau1"), 1), gs, ds])
    L.append(md_table(["mkt", "model", "n_train", "B1_sig", "B1_df", "s0", "nu0", "s1", "nu1", "tau0", "tau1", "gamma", "delta"], rows))
    L.append("")
    L.append("## 4. Historical OOS Results vs B1_market_close (F1/F2)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["market"], s["fold"], s["model"], s["n_test"],
                     fnum(s["delta_brier"], 5), ci_str(s["brier_ci_gid"], 5),
                     fnum(s["delta_logloss"], 5), ci_str(s["ll_ci_gid"], 5),
                     fnum(s["p_joint"], 4), fnum(s["w_mean"], 3), fnum(s["j_mean"], 2)])
    L.append(md_table(["mkt", "fold", "model", "n_test", "dBrier", "CI_Brier_gid", "dLogLoss", "CI_LL_gid", "p_joint", "w_mean", "j_mean"], rows))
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
        rows.append([e["market"], e["model"], e["cell"], e["n"], fnum(e.get("ece_model"), 5),
                     fnum(e.get("ece_b1"), 5), fnum(e.get("delta"), 5), ci_str(e.get("ci_gid"), 5),
                     ci_str(e.get("ci_date"), 5), fnum(e.get("p_value"), 4)])
    L.append(md_table(["mkt", "model", "cell", "n", "ECE_m", "ECE_B1", "dECE", "CI_gid", "CI_date", "p"], rows) if rows else "_(no cells)_")
    L.append("")
    L.append("## 7. F3 Real-Ask Scoring Diagnostics (descriptive)")
    rows = []
    for k, s in r["f3_scoring_diag"].items():
        parts = k.split("|")
        rows.append([parts[0], parts[1], parts[2], s["n"], s["n_gk"], s["n_dates"],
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
                     ci_str(t.get("ci_date"), 2, True), fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4)])
    L.append(md_table(["mkt", "model", "policy", "n", "gids", "dates", "avg_px", "hit", "ROI", "CI_gid", "CI_date", "p", "q_BH"], rows) if rows else "_(none)_")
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
    L.append("## 10. Mechanism 2x2 (ALL_HIST descriptive, close8 x FT%/depth split)")
    rows = []
    for m in r["data_audit"].get("mechanism", []):
        rows.append([m["split"], m["close8"], m["high"], m["n"], fnum(m["mean_tot_resid"], 3),
                     fnum(m["sd_tot_resid"], 3), fnum(m["p_tot_ge10"], 4), fnum(m["p_tot_ge14"], 4),
                     fnum(m["p_abs_mar_ge10"], 4), fnum(m["ot_rate"], 4)])
    L.append(md_table(["split", "close8", "high", "n", "mean_tot_resid", "sd_tot_resid", "P(tot>=+10)", "P(tot>=+14)", "P(|mar|>=10)", "ot_rate"], rows) if rows else "_(none)_")
    L.append("")
    L.append("## 11. Frozen Evaluator / Blind Recompute")
    L.append(f"- frozen_evaluator: {json.dumps(r['frozen_evaluator'])}")
    L.append(f"- blind_recompute: {json.dumps(r['blind_recompute'])}")
    L.append("")
    L.append("## 12. Gates, Why & Next")
    L.append(f"- **Verdict:** `{r['verdict']}`.")
    L.append(f"- **Why:** {r['why_it_missed']}")
    L.append("- **Nearest historical cells:** " + "; ".join(
        f"{t['market']}|{t['fold']}|{t['model']} dBrier={fnum(t.get('delta_brier'), 5)} p={fnum(t.get('p_value'), 4)} q={fnum(t.get('q_bh'), 4)}"
        for t in sorted([x for x in r["tests"] if x.get("kind") == "score"],
                        key=lambda x: (x.get("delta_brier") if x.get("delta_brier") is not None else 9))[:4]) + ".")
    L.append(f"- **Next hypothesis:** {r['next_hypothesis']}")
    L.append(f"- **Limitations:** {r['limitations']}")
    L.append(f"- **Artifacts:** script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}` (runtime {r['runtime_sec']}s).")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    # 5-line verified summary append (idempotent; verify first like FBQ-531)
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode != 0:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
            return
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        marker = "## FBQ-577 verified summary"
        if marker in txt:
            log("MASTER_FINDINGS already has FBQ-577 summary; not duplicating")
            return
        g = r["gates"]; m = r["multiplicity"]; cov = r["f3_coverage"]
        near = sorted([x for x in r["tests"] if x.get("kind") == "score"],
                      key=lambda x: (x.get("delta_brier") if x.get("delta_brier") is not None else 9))[:2]
        near_roi = sorted([x for x in r["tests"] if x.get("kind") == "roi" and x.get("roi") is not None],
                          key=lambda x: -(x.get("roi") if x.get("roi") is not None else -9))[:2]
        lines = [
            f"## FBQ-577 verified summary ({pd.Timestamp.utcnow().strftime('%Y-%m-%d')})",
            f"1. **Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); two-regime endgame intentional-foul jump mixture (Skellam margin + +6..+14 pt foul jump scaled by FT%/bench depth) vs B1_market_close across F1/F2 and Dec-2026 F3 real Kalshi asks.",
            f"2. **F1/F2 OOS vs B1_market_close:** matched cells={len(g['matched_hist_specs'])}; best dBrier=" + "; ".join(f"{t['market']}|{t['fold']}|{t['model']}={fnum(t.get('delta_brier'), 5)} (p={fnum(t.get('p_value'), 4)}, q_BH={fnum(t.get('q_bh'), 4)})" for t in near) + f"; formal tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}.",
            f"3. **F3 Dec-2026 & maker:** coverage gate={cov['full_f3_coverage_gate']} (quote_time_log {cov['quote_time_log']['unique_legs']:,} legs / {cov['quote_time_log']['et_dates']} ET dates; results {cov['results_jsonl']['n_rows']:,} rows); mapped NCAAB legs={r['f3_total_legs']:,}; F3_ROI_pass={g['f3_roi_pass_both']}; nearest arms=" + "; ".join(f"{t['id']} n={t.get('n')} ROI={fnum(t.get('roi'), 4, True)} q={fnum(t.get('q_bh'), 4)}" for t in near_roi) + f"; maker shadow dates={len(r['maker'].get('shadow_dates', []))} (<15 diagnostic only).",
            f"4. **Verification/artifacts:** `{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`; frozen_evaluator n={r['frozen_evaluator'].get('metrics', {}).get('n')} brier_model={fnum(r['frozen_evaluator'].get('metrics', {}).get('brier_model'), 4)} brier_market={fnum(r['frozen_evaluator'].get('metrics', {}).get('brier_market'), 4)} roi_post_fee={fnum(r['frozen_evaluator'].get('metrics', {}).get('roi_post_fee'), 4)}; blind_recompute={json.dumps(r['blind_recompute'])}; temp prediction dumps deleted.",
            f"5. **Guardrails:** zero translated_main_fair rows used (fs_parlay_legs NCAAB audit); real-vig book closing lines + real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded); ET slate_date joins; full 15+ date/23k+ leg F3 coverage; no SQLite opened; maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (B=2000 gid/date CIs); zero live wiring/API/secrets/bets/git push.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + "\n".join(lines) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append warning: {e}")


if __name__ == "__main__":
    main()
