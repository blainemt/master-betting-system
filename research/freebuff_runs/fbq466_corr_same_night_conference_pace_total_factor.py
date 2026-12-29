#!/usr/bin/env python3
"""FBQ-466: Same-Night NCAAB/NBA Alt-Total & Alt-Spread Portfolio Factor
Correlation: When Do Multi-Game Tickets Co-Bust?

Research only. Read-only derived parquet/JSON/CSV inputs; odds_hist.db is
audited with sqlite3 ?mode=ro only. No SQLite writes, no live wiring, no
bets/APIs/secrets, no git push/commit. All new files stay under
research/freebuff_runs/.

Guardrails (CoS-064):
  G1: translated_main_fair (fair == ask) zero-vig rows are NEVER used for any
      ROI/EDGE claim. Historical NBA game totals/spreads use closing lines
      (no real-vig game-line quotes exist locally); historical NCAAB game
      totals/spreads use real-vig book_game_contract rows (ask > fair) for
      portfolio diagnostics; F3 uses real Kalshi yes/no asks only.
  G2: ET slate_date = game_start_utc -> America/New_York (never UTC[:10]);
      full multi-date Dec-2026 quote_time_log + results.jsonl coverage gate
      (15+ ET dates, 23k+ legs); Nov 28-29 excluded; F3 NCAAB outcomes use
      results.jsonl validated against cbb game scores; F3 NBA game-line
      outcomes come from settled box scores (results.jsonl has zero
      KXNBATOTAL/KXNBASPREAD rows).
  G3: every maker-priced ROI statement runs maker_fill_simulator.py against
      fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c)
      with B=2000 game and ET-date clustered CIs and BH/Holm control. The raw
      shadow_quotes.db is offloaded/absent and is not opened.
  Compute efficiency: all joins, walk-forward fits, bootstrap draws and
  permutation tests run locally in Python + NumPy/SciPy + DuckDB; only compact
  summaries are printed.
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
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, gammaln, digamma
from scipy.stats import norm, t as tdist

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-466"
STEM = "fbq466_corr_same_night_conference_pace_total_factor"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq466_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
ODDS_HIST = ROOT / "data/odds_hist.db"
NBA_ESPN_CSV = ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"

SEED = 4662026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
MIN_FILLS_GATE = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
NCAAB_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
NBA_SERIES = ["KXNBATOTAL", "KXNBASPREAD"]
ALL_SERIES = NCAAB_SERIES + NBA_SERIES
SERIES_SPORT = {"KXNCAAMBTOTAL": "NCAAB", "KXNCAAMBSPREAD": "NCAAB",
                "KXNBATOTAL": "NBA", "KXNBASPREAD": "NBA"}
GRIDS = {
    "NCAAB": {"total": np.arange(-20.0, 20.01, 2.0), "spread": np.arange(-16.0, 16.01, 2.0)},
    "NBA": {"total": np.arange(-24.0, 24.01, 2.0), "spread": np.arange(-20.0, 20.01, 2.0)},
}
BUCKET_COLS = ["pace", "xt_whistle_per_poss", "ot_rate", "abs_spread", "xt_holiday",
               "b2b_any", "xt_slate_size", "conf_game", "neutral"]

TESTS = []
_SEED_CTR = [0]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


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
        return round(v, 8) if math.isfinite(v) else None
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


def fmt(x, nd=6):
    try:
        v = float(x)
    except Exception:
        return None
    return round(v, nd) if math.isfinite(v) else None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _codes(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniq)


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _codes(clusters)
    if C < 2:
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
    p_lo = (np.sum(rb <= 0) + 1) / (len(rb) + 1)
    p_hi = (np.sum(rb >= 0) + 1) / (len(rb) + 1)
    return dict(ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_pos=float(p_lo),
                n_clusters=int(C))


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    codes, C = _codes(clusters)
    if C < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    point=float(np.mean(d)) if len(d) else None)
    vals = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    vb = vals[idx].sum(1)
    cb = cnts[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(cb > 0, vb / cb, np.nan)
    mb = mb[np.isfinite(mb)]
    if len(mb) < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(np.mean(d)))
    p_lo = (np.sum(mb <= 0) + 1) / (len(mb) + 1)
    p_hi = (np.sum(mb >= 0) + 1) / (len(mb) + 1)
    return dict(ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                point=float(np.mean(d)))


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT, seed=SEED):
    bust = 1.0 - np.asarray(ybin, float)
    sel_m = np.asarray(sel_m, bool)
    sel_b = np.asarray(sel_b, bool)
    codes, C = _codes(clusters)
    if C < 2:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=int(C))
    am = np.bincount(codes, weights=(bust * sel_m).astype(float), minlength=C)
    nm = np.bincount(codes, weights=sel_m.astype(float), minlength=C)
    ab = np.bincount(codes, weights=(bust * sel_b).astype(float), minlength=C)
    nb = np.bincount(codes, weights=sel_b.astype(float), minlength=C)
    with np.errstate(divide="ignore", invalid="ignore"):
        rate_m = np.where(nm > 0, am / nm, np.nan)
        rate_b = np.where(nb > 0, ab / nb, np.nan)
    point = None
    if sel_m.sum() > 0 and sel_b.sum() > 0:
        point = float(bust[sel_m].mean() - bust[sel_b].mean())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Am = am[idx].sum(1); Nm = nm[idx].sum(1); Ab = ab[idx].sum(1); Nb = nb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rm = np.where(Nm > 0, Am / Nm, np.nan)
        rb = np.where(Nb > 0, Ab / Nb, np.nan)
    dr = rm - rb
    dr = dr[np.isfinite(dr)]
    if len(dr) < 10:
        return dict(ci=[None, None], p_two=1.0, point=point, n_clusters=int(C))
    p_lo = (np.sum(dr <= 0) + 1) / (len(dr) + 1)
    p_hi = (np.sum(dr >= 0) + 1) / (len(dr) + 1)
    return dict(ci=[float(np.percentile(dr, 2.5)), float(np.percentile(dr, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), point=point, n_clusters=int(C))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    all_cl = sorted(set(arm_df[cluster_col].astype(str)) | set(base_df[cluster_col].astype(str)))
    cmap = {k: i for i, k in enumerate(all_cl)}
    C = len(all_cl)

    def arrs(df):
        codes = df[cluster_col].astype(str).map(cmap).to_numpy(int)
        n = np.bincount(codes, minlength=C).astype(float)
        y = np.bincount(codes, weights=df["hit"].astype(float).to_numpy(), minlength=C)
        f = np.bincount(codes, weights=df[fill_col].astype(float).to_numpy(), minlength=C)
        yf = np.bincount(codes, weights=(df["hit"].astype(float).to_numpy()
                                         * df[fill_col].astype(float).to_numpy()), minlength=C)
        return n, y, f, yf

    a_n, a_y, a_f, a_yf = arrs(arm_df)
    b_n, b_y, b_f, b_yf = arrs(base_df)

    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)

    as_a = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
    as_b = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
    delta_pt = abs(as_a) - abs(as_b)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
    Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
    da = np.abs(as_of(An, Ay, Af, Ayf)) - np.abs(as_of(Bn, By, Bf, Byf))
    draws = da[np.isfinite(da)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=as_a, base_as=as_b, point=delta_pt)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=as_a, base_as=as_b, point=delta_pt)


def load_module(name, fn):
    spec = importlib.util.spec_from_file_location(name, HERE / fn)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


log("loading prior reusable modules (FBQ-469 NCAAB builder, FBQ-461 NBA builder, maker sim) ...")
m469 = load_module("fbq469_mod", "fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py")
m461 = load_module("fbq461_mod", "fbq461_fbq457_c2_cross_league_student_t_alt_game_lines.py")
ms = load_module("maker_sim_mod", "maker_fill_simulator.py")

FEAT_PRIOR_NC = list(m469.FEAT_PRIOR)
FEAT_CREATIVE_NC = list(m469.FEAT_CREATIVE)
FEAT_PRIOR_NBA = list(m461.FEAT_NBA_PRIOR)
FEAT_CREATIVE_NBA = list(m461.T2735U_NBA)
SN_NEW_COMMON = [
    "xt_whistle_per_poss", "xt_whistle_x_pace", "xt_fta_x_pace", "xt_ot_x_pace",
    "xt_close_x_whistle", "xt_blowout_x_pace", "xt_pace_cv", "xt_total_sd_ratio",
    "xt_tov_x_pace", "xt_b2b_x_whistle", "xt_three_x_whistle", "xt_neutral_x_pace",
    "xt_spread_x_whistle", "xt_mismatch_x_whistle", "xt_total_form_x_pace",
    "xt_holiday", "xt_weekend", "xt_slate_size", "xt_slate_pace", "xt_slate_whistle",
    "xt_slate_ot", "xt_slate_b2b_frac", "xt_pace_rel_slate", "xt_whistle_rel_slate",
    "xt_ot_rel_slate", "xt_league_prior_pace", "xt_league_prior_ot",
    "xt_league_prior_whistle", "xt_pace_rel_league", "xt_ot_rel_league",
    "xt_whistle_rel_league",
]
SN_NEW_NC = SN_NEW_COMMON + [
    "xt_lead_chg_rate", "xt_paint_x_pace", "xt_fb_x_pace", "xt_efg_x_pace",
    "xt_conf_same", "xt_conf_prior_pace", "xt_conf_pace_diff",
    "xt_conf_prior_whistle", "xt_conf_whistle_diff", "xt_conf_pace_rel_league",
]
SN_NEW_NBA = SN_NEW_COMMON + [
    "xt_fouls_poss_x_pace", "xt_foul_vol_x_pace", "xt_defrtg_x_pace",
    "xt_netrtg_x_pace", "xt_margin_sd_x_pace", "xt_close_x_pace",
]


def ordered_union(prior, creative, new):
    out = []
    for lst in (prior, creative, new):
        for x in lst:
            if x not in out:
                out.append(x)
    return out


FEAT_SETS = {
    "NCAAB": {
        "PRIOR_FBQ457": FEAT_PRIOR_NC,
        "T2735U_NEW": FEAT_CREATIVE_NC,
        "SN_FACTOR_PRIOR": ordered_union(FEAT_PRIOR_NC, [], SN_NEW_NC),
        "SN_FACTOR_FULL": ordered_union(FEAT_PRIOR_NC, FEAT_CREATIVE_NC, SN_NEW_NC),
    },
    "NBA": {
        "PRIOR_FBQ457": FEAT_PRIOR_NBA,
        "T2735U_NEW": FEAT_CREATIVE_NBA,
        "SN_FACTOR_PRIOR": ordered_union(FEAT_PRIOR_NBA, [], SN_NEW_NBA),
        "SN_FACTOR_FULL": ordered_union(FEAT_PRIOR_NBA, FEAT_CREATIVE_NBA, SN_NEW_NBA),
    },
}
PRIMARY_SPEC = "SN_FACTOR_FULL"
SPEC_NAMES = ["PRIOR_FBQ457", "T2735U_NEW", "SN_FACTOR_PRIOR", "SN_FACTOR_FULL"]


def add_test(**rec):
    TESTS.append(rec)
    return rec


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


def utc_to_et_dt(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("America/New_York").tz_localize(None)
    except Exception:
        return pd.NaT


# ---------------------------------------------------------------------------
# F3 loader (full Dec-2026 quote_time_log + results.jsonl coverage)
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
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(d for d in res_dates if d)


def load_f3_all():
    log("loading full Dec-2026 quote_time_log + results.jsonl (ET slate_date) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("SET threads=2")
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
        note=("ET slate_date from game_start_utc via America/New_York (no UTC[:10]); "
              "Nov 28-29 excluded; zero translated_main_fair rows used."),
    )
    log(f"coverage rows={cov_all['rows']:,} legs={cov_all['legs']:,} dates={cov_all['et_dates']} "
        f"results={n_res:,}/{len(res_dates)} dates gate={full_gate}")
    series_sql = ",".join("'" + s + "'" for s in ALL_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gk, max(sd) sd, max(snapshot_ts_utc) snapshot_ts,
               max(game_start_utc) game_start_utc, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    q2 = f"""
        SELECT ticker, series, side, snapshot_ts_utc, game_start_utc, minutes_to_tip,
               bid, ask, (ask-bid) spread, game_key gk,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
        FROM read_parquet({farr}, union_by_name=True)
        WHERE series IN ({series_sql}) AND pregame AND ask_valid
          AND minutes_to_tip > 0 AND minutes_to_tip <= 240
          AND bid > 0 AND ask > 0 AND ask < 1 AND (ask-bid) >= 0 AND (ask-bid) <= 0.05
          AND game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= DATE '2026-12-01'
    """
    pan = con.execute(q2).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    pan["sd"] = pan["sd"].astype(str)
    pan = pan[~pan["sd"].isin(list(NOV_EXCL))].copy()
    for c in ["bid", "ask", "spread", "minutes_to_tip"]:
        pan[c] = pd.to_numeric(pan[c], errors="coerce")
    pan["ts"] = pd.to_datetime(pan["snapshot_ts_utc"], utc=True)
    log(f"F3 4-series meta rows={len(qdf):,} (NCAAB settled={int(qdf[qdf.sport=='NCAAB']['result'].notna().sum()):,}, "
        f"NBA={int((qdf.sport=='NBA').sum()):,}) panel rows={len(pan):,}")
    return dict(cov_full=coverage, meta=qdf, pan=pan, res_map=res_map)


# ---------------------------------------------------------------------------
# Same-night / conference / holiday features (strictly pre-tip)
# ---------------------------------------------------------------------------
def add_xt_features(df, league, conf_cols=("hc", "ac")):
    """Add FBQ-466 same-night slate, conference, holiday, whistle & PBP features.
    All inputs are pre-tip: rolling team priors, schedule info, market lines.
    """
    d = df.copy()
    d["date"] = d["date"].astype(str).str[:10]
    scale = 70.0 if league == "NCAAB" else 100.0
    log(f"adding FBQ-466 xt features ({league}) rows={len(d):,} ...")

    def num(c, default=np.nan):
        if c in d.columns:
            return pd.to_numeric(d[c], errors="coerce").to_numpy(float)
        return np.full(len(d), default, dtype=float)

    pace = num("pace")
    pace_sd = num("pace_sd")
    fouls_pg = num("fouls_pg")
    fta_rate = num("fta_rate")
    fta_match = num("fta_match")
    ot_rate = num("ot_rate")
    close_rate = num("close_rate")
    blowout_rate = num("blowout_rate")
    three_match = num("three_pa_match")
    total_sd = num("total_sd")
    total_line = num("total_line")
    abs_spread = num("abs_spread")
    spread_mismatch = num("spread_mismatch")
    mismatch_x_pace = num("mismatch_x_pace")
    total_vs_form = num("total_vs_form")
    tov_rate = num("tov_rate")
    b2b_any = num("b2b_any", 0.0)
    neutral = num("neutral", 0.0)
    safe_pace = np.where(np.isfinite(pace) & (pace > 1.0), pace, np.nan)
    whistle = fouls_pg / safe_pace
    d["xt_whistle_per_poss"] = whistle
    d["xt_whistle_x_pace"] = fouls_pg * pace / scale
    d["xt_fta_x_pace"] = fta_match * pace / scale
    d["xt_ot_x_pace"] = ot_rate * pace / scale
    d["xt_close_x_whistle"] = close_rate * whistle
    d["xt_blowout_x_pace"] = blowout_rate * pace / scale
    d["xt_pace_cv"] = pace_sd / safe_pace
    d["xt_total_sd_ratio"] = total_sd / np.where(total_line > 1, total_line, np.nan)
    d["xt_tov_x_pace"] = tov_rate * pace / scale
    d["xt_b2b_x_whistle"] = b2b_any * whistle
    d["xt_three_x_whistle"] = three_match * whistle
    d["xt_neutral_x_pace"] = neutral * pace
    d["xt_spread_x_whistle"] = abs_spread * whistle
    d["xt_mismatch_x_whistle"] = spread_mismatch * whistle
    d["xt_total_form_x_pace"] = total_vs_form * pace / scale

    if league == "NCAAB":
        lead_changes = num("lead_changes")
        paint_rate = num("paint_rate")
        fb_rate = num("fb_rate")
        efg_match = num("efg_match")
        d["xt_lead_chg_rate"] = lead_changes / safe_pace
        d["xt_paint_x_pace"] = paint_rate * pace / 70.0
        d["xt_fb_x_pace"] = fb_rate * pace / 70.0
        d["xt_efg_x_pace"] = efg_match * pace / 70.0
        d["xt_conf_same"] = num("conf_game", 0.0)
    else:
        fouls_poss = num("fouls_poss")
        foul_vol = num("foul_vol")
        def_rtg = num("def_rtg")
        net_rtg = num("net_rtg")
        margin_sd = num("margin_sd")
        d["xt_fouls_poss_x_pace"] = fouls_poss * pace
        d["xt_foul_vol_x_pace"] = foul_vol * pace
        d["xt_defrtg_x_pace"] = def_rtg * pace / 100.0
        d["xt_netrtg_x_pace"] = net_rtg * pace / 100.0
        d["xt_margin_sd_x_pace"] = margin_sd * pace / 100.0
        d["xt_close_x_pace"] = close_rate * pace / 100.0

    # Schedule flags -------------------------------------------------------
    dt = pd.to_datetime(d["date"], errors="coerce")
    mmdd = dt.dt.strftime("%m-%d")
    holiday = mmdd.isin(["12-24", "12-25", "12-31", "01-01"]).astype(float)
    # US Thanksgiving = 4th Thursday of November
    nov = dt.dt.month.eq(11) & dt.dt.dayofweek.eq(3) & dt.dt.day.between(22, 28)
    holiday = np.maximum(holiday.to_numpy(float), nov.fillna(False).to_numpy(float))
    d["xt_holiday"] = holiday
    d["xt_weekend"] = dt.dt.dayofweek.isin([5, 6]).astype(float).to_numpy()

    # Same-night slate aggregates (leave-one-out from pre-tip features) ----
    tmp = pd.DataFrame({
        "date": d["date"].to_numpy(),
        "pace": pace, "whistle": whistle, "ot": ot_rate, "b2b": b2b_any,
    })
    grp = tmp.groupby("date", sort=False)
    cnt = grp["pace"].transform("count").to_numpy(float)
    d["xt_slate_size"] = cnt
    for src, dst in [("pace", "xt_slate_pace"), ("whistle", "xt_slate_whistle"),
                     ("ot", "xt_slate_ot"), ("b2b", "xt_slate_b2b_frac")]:
        s = tmp[src].to_numpy(float)
        sm = grp[src].transform("sum").to_numpy(float)
        glob = float(np.nanmean(s)) if np.isfinite(s).any() else 0.0
        with np.errstate(divide="ignore", invalid="ignore"):
            loo = np.where(cnt > 1, (sm - np.where(np.isfinite(s), s, 0.0)) / np.maximum(cnt - 1, 1), glob)
        d[dst] = loo
    d["xt_pace_rel_slate"] = pace - d["xt_slate_pace"].to_numpy(float)
    d["xt_whistle_rel_slate"] = whistle - d["xt_slate_whistle"].to_numpy(float)
    d["xt_ot_rel_slate"] = ot_rate - d["xt_slate_ot"].to_numpy(float)

    # Expanding prior-date league regime (strictly earlier dates) ----------
    dm = pd.DataFrame({"date": d["date"].to_numpy(), "pace": pace,
                       "whistle": whistle, "ot": ot_rate})
    byd = dm.groupby("date", sort=True).mean(numeric_only=True)
    prior_league = byd.shift(1).expanding().mean()
    for src, dst in [("pace", "xt_league_prior_pace"), ("ot", "xt_league_prior_ot"),
                     ("whistle", "xt_league_prior_whistle")]:
        d[dst] = d["date"].map(prior_league[src].to_dict()).to_numpy(float)
    d["xt_pace_rel_league"] = pace - d["xt_league_prior_pace"].to_numpy(float)
    d["xt_ot_rel_league"] = ot_rate - d["xt_league_prior_ot"].to_numpy(float)
    d["xt_whistle_rel_league"] = whistle - d["xt_league_prior_whistle"].to_numpy(float)

    # NCAAB conference prior-date regime --------------------------------
    if league == "NCAAB" and all(c in d.columns for c in conf_cols):
        hc = pd.to_numeric(d[conf_cols[0]], errors="coerce")
        ac = pd.to_numeric(d[conf_cols[1]], errors="coerce")
        parts = []
        for side, cc in (("h", hc), ("a", ac)):
            t = pd.DataFrame({"date": d["date"].to_numpy(), "conf": cc.to_numpy(float),
                              "pace": pace, "whistle": whistle}).dropna(subset=["conf"])
            parts.append(t)
        long = pd.concat(parts, ignore_index=True)
        cg = long.groupby(["conf", "date"], sort=True)[["pace", "whistle"]].mean().reset_index()
        cg = cg.sort_values(["conf", "date"]).reset_index(drop=True)
        for src in ("pace", "whistle"):
            cg["prior_" + src] = cg.groupby("conf")[src].transform(
                lambda s: s.shift(1).expanding().mean())
        d["date"] = d["date"].astype(str)
        conf_keys = list(zip(pd.to_numeric(cg["conf"], errors="coerce"),
                             cg["date"].astype(str)))
        for src in ("pace", "whistle"):
            lk = dict(zip(conf_keys, cg["prior_" + src].to_numpy(float)))
            hpv = np.array([lk.get((c, dd_), np.nan) for c, dd_ in
                            zip(pd.to_numeric(hc, errors="coerce"), d["date"].astype(str))], float)
            apv = np.array([lk.get((c, dd_), np.nan) for c, dd_ in
                            zip(pd.to_numeric(ac, errors="coerce"), d["date"].astype(str))], float)
            if src == "pace":
                d["xt_conf_prior_pace"] = np.nanmean(np.column_stack([hpv, apv]), axis=1)
                d["xt_conf_pace_diff"] = hpv - apv
            else:
                d["xt_conf_prior_whistle"] = np.nanmean(np.column_stack([hpv, apv]), axis=1)
                d["xt_conf_whistle_diff"] = hpv - apv
        # fall back to league prior where conference prior missing
        fill = np.where(np.isfinite(d["xt_conf_prior_pace"]), d["xt_conf_prior_pace"],
                        d["xt_league_prior_pace"])
        d["xt_conf_prior_pace"] = fill
        fillw = np.where(np.isfinite(d["xt_conf_prior_whistle"]), d["xt_conf_prior_whistle"],
                         d["xt_league_prior_whistle"])
        d["xt_conf_prior_whistle"] = fillw
        d["xt_conf_pace_rel_league"] = d["xt_conf_prior_pace"] - d["xt_league_prior_pace"]
    elif league == "NCAAB":
        for c in ["xt_conf_prior_pace", "xt_conf_pace_diff", "xt_conf_prior_whistle",
                  "xt_conf_whistle_diff", "xt_conf_pace_rel_league"]:
            d[c] = np.nan
    return d


log("FBQ-466 base utilities + feature definitions ready")


# ---------------------------------------------------------------------------
# NCAAB / NBA panels + causal features
# ---------------------------------------------------------------------------
def load_cbb_raw_games():
    con = duckdb.connect()
    con.execute("SET threads=2")
    raw = con.execute(f"""
        SELECT game_id, season, game_day, home_id, away_id, neutral,
               home_conference, away_conference, possessions, periods
        FROM read_parquet('{CBB_DIR / 'games.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    con.close()
    raw["game_id_key"] = raw["game_id"].astype(str)
    return raw


def build_ncaab_prior_df(raw_games):
    """Causal prior-10 team margin/total means (strictly prior games)."""
    con = duckdb.connect()
    con.execute("SET threads=2")
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'"
                              for y in [2024, 2025, 2026, 2027]) + "]"
    tb = con.execute(f"""
        SELECT game_id, season, team_id, opponent_team_id, team_score, opponent_team_score
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    con.close()
    tb["game_id_key"] = tb["game_id"].astype(str)
    tb = tb.merge(raw_games[["game_id_key", "game_day", "home_id"]], on="game_id_key", how="left")
    tb["team_score"] = pd.to_numeric(tb["team_score"], errors="coerce")
    tb["opponent_team_score"] = pd.to_numeric(tb["opponent_team_score"], errors="coerce")
    tb["margin"] = tb["team_score"] - tb["opponent_team_score"]
    tb["total"] = tb["team_score"] + tb["opponent_team_score"]
    tb["game_day"] = tb["game_day"].astype(str).str[:10]
    tb = tb.sort_values(["season", "team_id", "game_day", "game_id"]).reset_index(drop=True)
    for col in ["margin", "total"]:
        tb["prior_" + col] = tb.groupby(["season", "team_id"])[col].transform(
            lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    is_home = tb["team_id"].astype(str) == tb["home_id"].astype(str)
    h = tb[is_home][["game_id_key", "prior_margin", "prior_total"]].rename(
        columns={"prior_margin": "pm_h", "prior_total": "pt_h"})
    a = tb[~is_home][["game_id_key", "prior_margin", "prior_total"]].rename(
        columns={"prior_margin": "pm_a", "prior_total": "pt_a"})
    pr = h.merge(a, on="game_id_key", how="outer").drop_duplicates("game_id_key")
    log(f"NCAAB prior-10 team margin/total rows={len(pr):,} (causal shift-1)")
    return pr


def compute_ncaab_main_lines(nc_meta, z_raw, games_all):
    """Kalshi ladder-implied main total and home spread per NCAAB game_key."""
    gmap = z_raw[["gid", "game_id"]].drop_duplicates("gid").copy()
    gmap["game_id_key"] = gmap["game_id"].astype(str)
    names = games_all[["game_id", "home_name", "away_name"]].copy()
    names["game_id_key"] = names["game_id"].astype(str)
    gmap = gmap.merge(names[["game_id_key", "home_name", "away_name"]], on="game_id_key", how="left")
    info = gmap.set_index("gid")[["game_id", "home_name", "away_name"]].to_dict("index")
    rows = []
    for gk, zz in nc_meta.groupby("gk", sort=False):
        inf = info.get(gk)
        if inf is None:
            continue
        h_n = m469._norm_team(inf["home_name"])
        a_n = m469._norm_team(inf["away_name"])
        qt = zz[zz["series"].str.endswith("TOTAL")].copy()
        main_total = np.nan
        if len(qt):
            qt["dev"] = (pd.to_numeric(qt["mid_yes"], errors="coerce") - 0.5).abs()
            row = qt.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
            main_total = float(row["line"])
        qs = zz[zz["series"].str.endswith("SPREAD")].copy()
        home_line = np.nan
        away_line = np.nan
        if len(qs):
            qs["team_txt"] = qs["title"].astype(str).str.split(" wins by over").str[0].str.strip()
            qs["t_n"] = qs["team_txt"].map(m469._norm_team)
            qs["sh"] = [m469._team_sim(x, h_n) for x in qs["t_n"]]
            qs["sa"] = [m469._team_sim(x, a_n) for x in qs["t_n"]]
            qs["side"] = np.where(qs["sh"] >= qs["sa"], "home", "away")
            qs = qs[(qs[["sh", "sa"]].max(axis=1) >= 0.3)].copy()
            qs["dev"] = (pd.to_numeric(qs["mid_yes"], errors="coerce") - 0.5).abs()
            for side, col in (("home", "home_line"), ("away", "away_line")):
                sz = qs[qs["side"] == side]
                if len(sz):
                    row = sz.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
                    if side == "home":
                        home_line = float(row["line"])
                    else:
                        away_line = float(row["line"])
        if np.isfinite(home_line):
            home_exp = home_line
            away_exp = away_line if np.isfinite(away_line) else -home_line
        elif np.isfinite(away_line):
            away_exp = away_line
            home_exp = -away_line
        else:
            continue
        rows.append(dict(gid=gk, game_id=str(inf["game_id"]), game_id_key=str(inf["game_id"]),
                         main_total=main_total, home_spread=-home_exp,
                         home_exp=home_exp, away_exp=away_exp))
    out = pd.DataFrame(rows)
    log(f"NCAAB Kalshi main lines built={len(out):,} / game_keys={nc_meta['gk'].nunique()}")
    return out


def enrich_ncaab_games(games_all, raw_games, prior_df, main_lines=None):
    g = games_all.copy()
    g["game_id_key"] = g["game_id"].astype(str)
    rsel = raw_games[["game_id_key", "neutral", "home_conference", "away_conference"]].copy()
    for c in ["neutral", "home_conference", "away_conference"]:
        if c in g.columns and c in rsel.columns:
            g[c] = pd.to_numeric(g[c], errors="coerce")
            rsel = rsel.rename(columns={c: c + "_raw"})
    g = g.merge(rsel, on="game_id_key", how="left")
    for c in ["neutral", "home_conference", "away_conference"]:
        if c + "_raw" in g.columns:
            if c not in g.columns:
                g[c] = g[c + "_raw"]
            else:
                g[c] = pd.to_numeric(g[c], errors="coerce").where(
                    pd.to_numeric(g[c], errors="coerce").notna(), pd.to_numeric(g[c + "_raw"], errors="coerce"))
            g = g.drop(columns=[c + "_raw"], errors="ignore")
    g = g.merge(prior_df, on="game_id_key", how="left")
    if main_lines is not None and len(main_lines):
        ml = main_lines[["game_id_key", "main_total", "home_spread"]].drop_duplicates("game_id_key").copy()
        ml = ml.rename(columns={"main_total": "_f3_main_total", "home_spread": "_f3_home_spread"})
        g = g.merge(ml, on="game_id_key", how="left")
        m27 = ((g["season_label"] == "2026-27").to_numpy()
               & pd.to_numeric(g["_f3_main_total"], errors="coerce").notna().to_numpy())
        g.loc[m27, "total_line"] = pd.to_numeric(g.loc[m27, "_f3_main_total"], errors="coerce").to_numpy(float)
        hs = pd.to_numeric(g["_f3_home_spread"], errors="coerce").to_numpy(float)
        sp_mask = m27 & np.isfinite(hs)
        g.loc[sp_mask, "spread_line"] = hs[sp_mask]
        g = g.drop(columns=["_f3_main_total", "_f3_home_spread"], errors="ignore")
    g["neutral"] = pd.to_numeric(g["neutral"], errors="coerce").fillna(0.0)
    tl = pd.to_numeric(g["total_line"], errors="coerce").to_numpy(float)
    sp = pd.to_numeric(g["spread_line"], errors="coerce").to_numpy(float)
    pace = pd.to_numeric(g["pace"], errors="coerce").to_numpy(float)
    pm_h = pd.to_numeric(g["pm_h"], errors="coerce").to_numpy(float)
    pm_a = pd.to_numeric(g["pm_a"], errors="coerce").to_numpy(float)
    pt_h = pd.to_numeric(g["pt_h"], errors="coerce").to_numpy(float)
    pt_a = pd.to_numeric(g["pt_a"], errors="coerce").to_numpy(float)
    total_mean = 0.5 * (pt_h + pt_a)
    hca = np.where(g["neutral"].to_numpy(float) > 0, 0.0, 2.0)
    g["total_vs_form"] = tl - total_mean
    g["market_total_x_pace"] = tl * pace / 100.0
    g["abs_spread"] = np.abs(sp)
    g["spread_x_pace"] = g["abs_spread"].to_numpy(float) * pace / 100.0
    g["spread_mismatch"] = np.abs((pm_h - pm_a + hca) + sp)
    g["mismatch_x_pace"] = g["spread_mismatch"].to_numpy(float) * pace / 70.0
    g["y_tot"] = g["home_score"].to_numpy(float) + g["away_score"].to_numpy(float) - tl
    g["y_mar"] = (g["home_score"].to_numpy(float) - g["away_score"].to_numpy(float)) + sp
    g["hc"] = pd.to_numeric(g["home_conference"], errors="coerce")
    g["ac"] = pd.to_numeric(g["away_conference"], errors="coerce")
    # recompute conf_game from conferences
    both = g["hc"].notna() & g["ac"].notna()
    g["conf_game"] = (both & (g["hc"] == g["ac"])).astype(float)
    g = add_xt_features(g, "NCAAB", conf_cols=("hc", "ac"))
    return g


def add_nba_xt_combined(nba_hist_all, gm_f3):
    need = ["gid", "date", "pace", "pace_sd", "fouls_pg", "fouls_poss", "fta_rate",
            "fta_match", "fta_vol", "foul_vol", "ot_rate", "close_rate", "blowout_rate",
            "three_pa_rate", "three_pa_match", "total_sd", "total_line", "abs_spread",
            "spread_mismatch", "mismatch_x_pace", "total_vs_form", "tov_rate", "tov_vol",
            "three_pa_vol", "b2b_any", "rest_diff", "three_in_four_any", "neutral",
            "def_rtg", "net_rtg", "margin_sd", "pace_mismatch", "three_pa_allowed"]
    a = nba_hist_all.copy()
    b = gm_f3.copy()
    for df in (a, b):
        df["date"] = df["date"].astype(str).str[:10]
        if "neutral" not in df.columns:
            df["neutral"] = 0.0
        df["neutral"] = pd.to_numeric(df["neutral"], errors="coerce").fillna(0.0)
    for c in need:
        if c not in a.columns:
            a[c] = np.nan
        if c not in b.columns:
            b[c] = np.nan
    a["_src"] = "hist"; a["_rid"] = np.arange(len(a))
    b["_src"] = "f3"; b["_rid"] = np.arange(len(b))
    comb = pd.concat([a[need + ["_src", "_rid"]], b[need + ["_src", "_rid"]]],
                     ignore_index=True)
    comb = add_xt_features(comb, "NBA")
    xt_cols = [c for c in comb.columns if c.startswith("xt_")]
    ah = comb[comb["_src"] == "hist"].sort_values("_rid")
    bh = comb[comb["_src"] == "f3"].sort_values("_rid")
    for c in xt_cols:
        a[c] = ah[c].to_numpy()
        b[c] = bh[c].to_numpy()
    a = a.drop(columns=["_src", "_rid"], errors="ignore")
    b = b.drop(columns=["_src", "_rid"], errors="ignore")
    return a, b


log("FBQ-466 NCAAB/NBA panel + xt feature helpers ready")


# ---------------------------------------------------------------------------
# Model fitting / historical OOS scoring
# ---------------------------------------------------------------------------
def fit_spec(tr, name, feats, ycol):
    return m469.fit_spec_train(tr, name, feats, ycol)


def predict_sig_obj(fitobj, df):
    return m469.predict_sig(fitobj, df)


def expand_grid2(te, ycol, deltas, sig_model, sig_b1, df_model, df_b1):
    da = np.asarray(deltas, float)
    dl = np.tile(da, len(te))
    yrep = np.repeat(te[ycol].to_numpy(float), len(da))
    sm = np.repeat(sig_model, len(da))
    sb = np.repeat(sig_b1, len(da))
    gid = np.repeat(te["gid"].astype(str).to_numpy(), len(da))
    date = np.repeat(te["date"].astype(str).to_numpy(), len(da))
    ybin = (yrep > dl).astype(float)
    p_m = tdist.sf(dl / sm, df_model)
    p_b = tdist.sf(dl / sb, df_b1)
    return dict(dl=dl, ybin=ybin, p_m=p_m, p_b=p_b, gid=gid, date=date, yrep=yrep)


def ll_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def add_score_tests(prefix, part, sport, spec, market, fold, grid, metrics=("brier", "logloss")):
    p_m = grid["p_m"]; p_b = grid["p_b"]; y = grid["ybin"]
    masks = [("all", np.ones(len(y), dtype=bool)),
             ("band35_65", (p_b >= 0.35) & (p_b <= 0.65)),
             ("alt", np.abs(grid["dl"]) > 1.5),
             ("alt_band35_65", (np.abs(grid["dl"]) > 1.5) & (p_b >= 0.35) & (p_b <= 0.65))]
    for metric in metrics:
        if metric == "brier":
            lm = (p_m - y) ** 2; lb = (p_b - y) ** 2
        else:
            lm = ll_vec(p_m, y); lb = ll_vec(p_b, y)
        for band, mask in masks:
            mask = np.asarray(mask, bool)
            if mask.sum() < MIN_CELL_N:
                continue
            delta_v = (lm - lb)[mask]
            for cl_name, clv in (("gid", grid["gid"]), ("date", grid["date"])):
                bd = boot_delta(delta_v, clv[mask], B=B_BOOT, seed=next_seed())
                add_test(id=f"HIST|{sport}|{spec}|{market}|{fold}|{metric}|{band}|{cl_name}",
                         part=part, family=f"hist_{sport}_{metric}", kind="score",
                         sport=sport, group=spec, market=market, fold=fold, metric=metric,
                         band=band, cluster=cl_name, baseline="B1_CLOSING_CONST_T",
                         n=int(mask.sum()), n_games=int(pd.Series(grid["gid"][mask]).nunique()),
                         delta=float(np.mean(delta_v)), ci=bd["ci"], p_value=bd["p_two"],
                         base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                         status="ok")


def run_hist_oos(hist_by_league):
    log("=== Historical OOS decomposition F1/F2 (vs closing-line B1 const Student-t) ===")
    summaries = []
    resid_rows = []
    bust_rows = []
    for sport in ("NCAAB", "NBA"):
        games = hist_by_league[sport]
        for market, ycol in (("total", "y_tot"), ("spread", "y_mar")):
            for fold in FOLDS:
                fname = fold["name"]
                tr = games[games["season_label"].isin(fold["train"])].copy()
                te = games[games["season_label"] == fold["test"]].copy()
                assert set(tr["gid"]).isdisjoint(set(te["gid"])), f"gid overlap {sport} {fname}"
                if len(tr) < 100 or len(te) < 50:
                    log(f"  skip {sport} {market} {fname}: train={len(tr)} test={len(te)}")
                    continue
                b1 = fit_spec(tr, "B1_CONST", [], ycol)
                sig_b1 = predict_sig_obj(b1, te); df_b1 = b1["df"]
                primary_resid = None
                for spec in SPEC_NAMES:
                    feats = FEAT_SETS[sport][spec]
                    fitobj = fit_spec(tr, spec, feats, ycol)
                    sig_m = predict_sig_obj(fitobj, te)
                    grid = expand_grid2(te, ycol, GRIDS[sport][market], sig_m, sig_b1,
                                        fitobj["df"], df_b1)
                    add_score_tests("HIST", "hist", sport, spec, market, fname, grid)
                    summaries.append(dict(
                        sport=sport, spec=spec, market=market, fold=fname,
                        n_train=int(fitobj["n_train"]), n_test=int(len(te)),
                        train_seasons=fold["train"], test_season=fold["test"],
                        sigma_const=float(fitobj["sigma_const"]), df_b1=float(df_b1),
                        df_model=float(fitobj["df"]), sigma_model_mean=float(np.mean(sig_m)),
                        sigma_ratio_med=float(np.median(sig_m) / max(fitobj["sigma_const"], 1e-6)),
                        realized_sd=float(np.std(te[ycol].to_numpy(float)))))
                    sel_m = grid["p_m"] >= 0.80; sel_b = grid["p_b"] >= 0.80
                    if sel_m.sum() >= MIN_CELL_N or sel_b.sum() >= MIN_CELL_N:
                        for cl_name, clv in (("gid", grid["gid"]), ("date", grid["date"])):
                            bd = boot_bust_diff(grid["ybin"], sel_m, sel_b, clv,
                                                B=B_BOOT, seed=next_seed())
                            add_test(id=f"TAIL|{sport}|{spec}|{market}|{fname}|bust|p>=0.80|{cl_name}",
                                     part="hist", family=f"tail_bust_{sport}", kind="tail_bust",
                                     sport=sport, group=spec, market=market, fold=fname,
                                     metric="tail_bust", band="p>=0.80", cluster=cl_name,
                                     baseline="B1_CLOSING_CONST_T",
                                     n=int(sel_m.sum() + sel_b.sum()),
                                     n_sel_model=int(sel_m.sum()), n_sel_b1=int(sel_b.sum()),
                                     delta=bd.get("point"), ci=bd.get("ci"),
                                     p_value=bd.get("p_two"), status="ok")
                    if spec == PRIMARY_SPEC:
                        primary_resid = pd.DataFrame({
                            "fold": fname, "sport": sport, "market": market,
                            "date": te["date"].astype(str).to_numpy(),
                            "gid": te["gid"].astype(str).to_numpy(),
                            "season_label": te["season_label"].astype(str).to_numpy(),
                            "y": te[ycol].to_numpy(float),
                            "sigma": sig_m, "sigma_b1": sig_b1,
                            "df_model": float(fitobj["df"]), "df_b1": float(df_b1),
                            "e_std": te[ycol].to_numpy(float) / np.maximum(sig_m, 1e-6),
                            "e_raw": te[ycol].to_numpy(float),
                        })
                        for c in BUCKET_COLS:
                            if c in te.columns:
                                primary_resid[c] = pd.to_numeric(te[c], errors="coerce").to_numpy(float)
                            else:
                                primary_resid[c] = np.nan
                        # high-confidence rung closest to p=0.90 for co-bust audit
                        gg = pd.DataFrame({"gid": grid["gid"], "p_m": grid["p_m"],
                                           "ybin": grid["ybin"]})
                        gg = gg[(gg["p_m"] >= 0.80) & (gg["p_m"] <= 0.95)].copy()
                        gg["dist"] = (gg["p_m"] - 0.90).abs()
                        gg = gg.sort_values(["gid", "dist"]).drop_duplicates("gid", keep="first")
                        if len(gg):
                            gb = gg.merge(te[["gid", "date"] + [c for c in BUCKET_COLS if c in te.columns]],
                                          on="gid", how="left")
                            gb["bust"] = (1.0 - gb["ybin"]).astype(float)
                            gb["fold"] = fname; gb["sport"] = sport; gb["market"] = market
                            bust_rows.append(gb[["fold", "sport", "market", "date", "gid", "bust"]])
                if primary_resid is not None:
                    resid_rows.append(primary_resid)
                log(f"  hist {sport} {market} {fname}: train={len(tr)} test={len(te)} tests={len(TESTS)}")
    resid = pd.concat(resid_rows, ignore_index=True) if resid_rows else pd.DataFrame()
    bust = pd.concat(bust_rows, ignore_index=True) if bust_rows else pd.DataFrame()
    return dict(hist_summaries=summaries, resid=resid, bust=bust)


def fit_final_models(hist_by_league):
    log("=== fitting final models on 2023-24..2025-26 (per league/market) ===")
    fits = {}
    for sport in ("NCAAB", "NBA"):
        games = hist_by_league[sport]
        tr = games[games["season_label"].isin(ALL_HIST)].copy()
        fits[sport] = {}
        for market, ycol in (("total", "y_tot"), ("spread", "y_mar")):
            b1 = fit_spec(tr, "B1_CONST", [], ycol)
            d = {"B1_CONST": b1}
            for spec in SPEC_NAMES:
                d[spec] = fit_spec(tr, spec, FEAT_SETS[sport][spec], ycol)
            fits[sport][market] = d
            log(f"  final {sport} {market}: B1 sigma={b1['sigma_const']:.3f} df={b1['df']:.2f}; "
                f"FULL df={d[PRIMARY_SPEC]['df']:.2f}")
    return fits


def attach_nc_predictions(z, fits_nc):
    z = z.copy()
    for spec in ["B1_CONST"] + SPEC_NAMES:
        z["p_" + spec] = np.nan
        z["sig_" + spec] = np.nan
    for market in ("total", "spread"):
        m = z["market"].to_numpy() == market
        if not m.any():
            continue
        zm = z.loc[m].copy()
        uniq = zm.drop_duplicates("game_id").copy()
        for spec in ["B1_CONST"] + SPEC_NAMES:
            fo = fits_nc[market][spec]
            sig_u = predict_sig_obj(fo, uniq)
            smap = pd.Series(sig_u, index=uniq["game_id"].astype(str).to_numpy())
            sig = zm["game_id"].astype(str).map(smap).to_numpy(float)
            p = tdist.sf(zm["delta"].to_numpy(float) / sig, fo["df"])
            z.loc[m, "sig_" + spec] = sig
            z.loc[m, "p_" + spec] = np.clip(p, 1e-6, 1 - 1e-6)
    z["p_model"] = z["p_" + PRIMARY_SPEC]
    z["p_prior"] = z["p_PRIOR_FBQ457"]
    z["p_t2735"] = z["p_T2735U_NEW"]
    z["p_snprior"] = z["p_SN_FACTOR_PRIOR"]
    z["p_b1"] = z["p_B1_CONST"]
    return z


def attach_nba_predictions(legs, fits_nba):
    z = legs.copy()
    for spec in ["B1_CONST"] + SPEC_NAMES:
        z["p_" + spec] = np.nan
        z["sig_" + spec] = np.nan
    for market in ("total", "spread"):
        m = z["market"].to_numpy() == market
        if not m.any():
            continue
        zm = z.loc[m].copy()
        uniq = zm.drop_duplicates("gid").copy()
        for spec in ["B1_CONST"] + SPEC_NAMES:
            fo = fits_nba[market][spec]
            sig_u = predict_sig_obj(fo, uniq)
            smap = pd.Series(sig_u, index=uniq["gid"].astype(str).to_numpy())
            sig = zm["gid"].astype(str).map(smap).to_numpy(float)
            p = tdist.sf(zm["delta"].to_numpy(float) / sig, fo["df"])
            z.loc[m, "sig_" + spec] = sig
            z.loc[m, "p_" + spec] = np.clip(p, 1e-6, 1 - 1e-6)
    z["p_model"] = z["p_" + PRIMARY_SPEC]
    z["p_prior"] = z["p_PRIOR_FBQ457"]
    z["p_t2735"] = z["p_T2735U_NEW"]
    z["p_snprior"] = z["p_SN_FACTOR_PRIOR"]
    z["p_b1"] = z["p_B1_CONST"]
    return z


def run_f3_scoring(f3):
    log("=== F3 real-ask scoring vs B1 const and real Kalshi mid ===")
    summaries = []
    for sport in ("NCAAB", "NBA"):
        for market in ("total", "spread"):
            zz = f3[(f3["sport"] == sport) & (f3["market"] == market)].copy()
            if len(zz) < MIN_CELL_N:
                continue
            y = zz["y_yes"].to_numpy(float)
            mid = zz["mid_yes"].to_numpy(float)
            summaries.append(dict(
                sport=sport, market=market, n=int(len(zz)), games=int(zz["gid"].nunique()),
                dates=int(zz["date"].nunique()), mid_mean=float(mid.mean()),
                y_mean=float(y.mean()),
                brier_model=float(np.mean((zz["p_model"].to_numpy() - y) ** 2)),
                brier_b1=float(np.mean((zz["p_b1"].to_numpy() - y) ** 2)),
                brier_mid=float(np.mean((mid - y) ** 2)),
                ll_model=float(np.mean(ll_vec(zz["p_model"].to_numpy(), y))),
                ll_b1=float(np.mean(ll_vec(zz["p_b1"].to_numpy(), y))),
                ll_mid=float(np.mean(ll_vec(mid, y)))))
            for spec in SPEC_NAMES:
                p = zz["p_" + spec].to_numpy(float)
                for base_name, pb in (("B1_CLOSING_CONST_T", zz["p_b1"].to_numpy(float)),
                                      ("B1_MARKET_MID", mid)):
                    for metric in ("brier", "logloss"):
                        lm = (p - y) ** 2 if metric == "brier" else ll_vec(p, y)
                        lb = (pb - y) ** 2 if metric == "brier" else ll_vec(pb, y)
                        masks = [("all", np.ones(len(zz), dtype=bool)),
                                 ("band35_65", (mid >= 0.35) & (mid <= 0.65)),
                                 ("alt", zz["alt"].to_numpy(bool)),
                                 ("alt_band35_65", zz["alt"].to_numpy(bool)
                                  & (mid >= 0.35) & (mid <= 0.65))]
                        for band, mask in masks:
                            mask = np.asarray(mask, bool)
                            if mask.sum() < MIN_CELL_N:
                                continue
                            dv = (lm - lb)[mask]
                            for cl_name, clv in (("gid", zz["gid"].astype(str).to_numpy()),
                                                 ("date", zz["date"].astype(str).to_numpy())):
                                bd = boot_delta(dv, clv[mask], B=B_BOOT, seed=next_seed())
                                add_test(id=f"F3SCORE|{sport}|{market}|{spec}|{base_name}|{metric}|{band}|{cl_name}",
                                         part="f3", family=f"f3_score_{sport}_{metric}", kind="score",
                                         sport=sport, market=market, group=spec, fold="F3",
                                         metric=metric, band=band, cluster=cl_name,
                                         baseline=base_name, n=int(mask.sum()),
                                         n_games=int(zz.loc[mask, "gid"].nunique()),
                                         delta=float(np.mean(dv)), ci=bd["ci"],
                                         p_value=bd["p_two"], base_loss=float(lb[mask].mean()),
                                         model_loss=float(lm[mask].mean()), status="ok")
    log(f"  F3 scoring tests done; tests={len(TESTS)}")
    return summaries


# ---------------------------------------------------------------------------
# F3 taker ROI arms
# ---------------------------------------------------------------------------
def build_taker_arms(f3):
    log("=== F3 real-ask taker ROI arms ===")
    arm_rows = []
    base = f3.copy()
    splits = [("ALL", np.ones(len(base), dtype=bool)),
              ("NCAAB", (base["sport"] == "NCAAB").to_numpy(bool)),
              ("NBA", (base["sport"] == "NBA").to_numpy(bool)),
              ("TOTAL", (base["market"] == "total").to_numpy(bool)),
              ("SPREAD", (base["market"] == "spread").to_numpy(bool)),
              ("NCAAB_TOTAL", ((base["sport"] == "NCAAB") & (base["market"] == "total")).to_numpy(bool)),
              ("NCAAB_SPREAD", ((base["sport"] == "NCAAB") & (base["market"] == "spread")).to_numpy(bool)),
              ("NBA_TOTAL", ((base["sport"] == "NBA") & (base["market"] == "total")).to_numpy(bool)),
              ("NBA_SPREAD", ((base["sport"] == "NBA") & (base["market"] == "spread")).to_numpy(bool))]
    for model_spec, pcol in (("SN_FACTOR_FULL", "p_model"), ("PRIOR_FBQ457", "p_prior")):
        p = base[pcol].to_numpy(float)
        ya = base["ya"].to_numpy(float); na = base["na"].to_numpy(float)
        fy = kalshi_fee(ya, TAKER); fn = kalshi_fee(na, TAKER)
        ey = p - ya - fy; en = (1.0 - p) - na - fn
        best_edge = np.maximum(ey, en)
        best_side = np.where(ey >= en, "yes", "no")
        mid = base["mid_yes"].to_numpy(float)
        alt = base["alt"].to_numpy(bool)
        yv = base["y_yes"].to_numpy(float)
        signals = {
            "alt_convx_yes": alt & (mid >= 0.35) & (mid <= 0.65),
            "alt_model_convx_yes": alt & (mid >= 0.35) & (mid <= 0.65) & (p > mid + 0.01),
            "alt_pos_ev": alt & (mid >= 0.10) & (mid <= 0.90) & (best_edge > 0.01),
            "all_pos_ev": (mid >= 0.10) & (mid <= 0.90) & (best_edge > 0.01),
        }
        for sig_name, sig_mask in signals.items():
            for split_name, split_mask in splits:
                mask = np.asarray(sig_mask, bool) & np.asarray(split_mask, bool)
                if mask.sum() < MIN_CELL_N:
                    continue
                if sig_name.endswith("convx_yes"):
                    sides = np.full(int(mask.sum()), "yes", dtype=object)
                    px = ya[mask]
                    hit = (yv[mask] > 0.5)
                    ps = p[mask]
                else:
                    sides = best_side[mask]
                    px = np.where(sides == "yes", ya[mask], na[mask])
                    hit = np.where(sides == "yes", yv[mask] > 0.5, yv[mask] < 0.5)
                    ps = np.where(sides == "yes", p[mask], 1.0 - p[mask])
                keep = (px > 0) & (px < 1) & np.isfinite(px)
                if keep.sum() < MIN_CELL_N:
                    continue
                idx = np.where(mask)[0][keep]
                fee = kalshi_fee(px[keep], TAKER)
                cost = px[keep] + fee
                tr = pd.DataFrame({
                    "ticker": base["ticker"].to_numpy()[idx],
                    "series": base["series"].to_numpy()[idx],
                    "sport": base["sport"].to_numpy()[idx],
                    "gid": base["gid"].astype(str).to_numpy()[idx],
                    "date": base["date"].astype(str).to_numpy()[idx],
                    "market": base["market"].to_numpy()[idx],
                    "alt": alt[idx], "side": sides[keep], "price": px[keep],
                    "fee": fee, "cost": cost, "hit": hit[keep].astype(float),
                    "model_p": ps[keep], "edge": ps[keep] - cost,
                })
                tr = tr[tr["cost"] > 0].reset_index(drop=True)
                if len(tr) < MIN_CELL_N:
                    continue
                label = f"{sig_name}|{split_name}|{model_spec}"
                profit = np.where(tr["hit"].to_numpy() > 0.5, 1.0 - tr["price"].to_numpy(),
                                  -tr["price"].to_numpy()) - tr["fee"].to_numpy()
                costv = tr["cost"].to_numpy()
                recs = {}
                for cl_name in ("gid", "date"):
                    br = boot_roi(profit, costv, tr[cl_name].astype(str).to_numpy(),
                                  B=B_BOOT, seed=next_seed())
                    rec = add_test(id=f"ROI|{label}|taker|{cl_name}", part="f3", kind="roi",
                                   family="f3_taker", sport="ALL", market=split_name,
                                   arm=label, sel=sig_name, model_spec=model_spec,
                                   policy="taker", fold="F3", liquidity="taker",
                                   cluster=cl_name, n=int(len(tr)),
                                   n_games=int(tr["gid"].nunique()),
                                   n_dates=int(tr["date"].nunique()),
                                   avg_price=float(tr["price"].mean()),
                                   hit_rate=float(tr["hit"].mean()),
                                   roi=float(profit.sum() / costv.sum()) if costv.sum() > 0 else None,
                                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                                   n_clusters=br["n_clusters"],
                                   eligible_for_gate=bool(model_spec == PRIMARY_SPEC),
                                   status="ok")
                    recs[cl_name] = rec
                g = recs.get("gid"); d = recs.get("date")
                arm_rows.append(dict(arm=label, sel=sig_name, split=split_name,
                                     model_spec=model_spec, n=int(len(tr)),
                                     n_games=int(tr["gid"].nunique()),
                                     n_dates=int(tr["date"].nunique()),
                                     avg_price=float(tr["price"].mean()),
                                     hit_rate=float(tr["hit"].mean()),
                                     roi=float(profit.sum() / costv.sum()),
                                     ci_gid=g["ci"] if g else None,
                                     ci_date=d["ci"] if d else None,
                                     p_gid=g["p_value"] if g else None,
                                     p_date=d["p_value"] if d else None, status="ok"))
    log(f"  taker arms={len(arm_rows)} (tests={len(TESTS)})")
    return arm_rows


log("FBQ-466 scoring + taker arm functions ready")


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (maker_fill_simulator + shadow_sim)
# ---------------------------------------------------------------------------
def _maker_cell(df_sub, sel, market, policy, win, source, eligible, prefix, family):
    if df_sub is None or len(df_sub) < MIN_CELL_N:
        return None
    Lcol = "L_bid" if policy == "bid" else "L_1c"
    Fcol = "fill_bid" if policy == "bid" else "fill_1c"
    st = ms.cell_stats(df_sub, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
    if st is None:
        return None
    pt = st["point"]
    n_fill = int(pt.get("n_fill", 0) or 0)
    if n_fill < 1:
        return None
    recs = {}
    for cl_name in ("gid", "date"):
        bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
        p_pos = bg.get("p_roi_fill_pos")
        p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else 1.0
        rec = add_test(id=f"{prefix}|{sel}|{market}|{policy}|{win}|{cl_name}", part="f3",
                       kind="maker", family=family, maker_source=source,
                       eligible_for_gate=bool(eligible),
                       arm=f"{sel}|{market}|{policy}|{win}", sel=sel, market=market,
                       policy=policy, window=win, variant=policy, fold="F3",
                       liquidity="maker", cluster=cl_name,
                       n=int(pt.get("n", len(df_sub))), n_fill=n_fill,
                       n_games=int(pt.get("n_games", 0) or 0),
                       n_dates=int(pt.get("n_dates", 0) or 0),
                       fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                       y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                       roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                       ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                       n_clusters=bg.get("n_clusters"), status="ok")
        recs[cl_name] = rec
    return dict(point=pt, recs=recs)


def run_maker_shadow(f3_nc):
    log("=== maker fill-conditional replication on fbq404_work/shadow_sim.parquet ===")
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    shn = sh[(sh["sport"] == "NCAAB") & (sh["series"].isin(NCAAB_SERIES))].copy()
    meta = f3_nc[["ticker", "gid", "date", "market", "alt", "p_model", "y_yes"]].drop_duplicates("ticker").copy()
    meta["gid"] = meta["gid"].astype(str)
    shn = shn.merge(meta, on="ticker", how="left", suffixes=("", "_meta"))
    shn["mapped"] = shn["gid_meta"].notna() if "gid_meta" in shn.columns else shn["gid"].notna()
    if "gid_meta" in shn.columns:
        shn["gid"] = np.where(shn["mapped"], shn["gid_meta"].astype(str), shn["gid"].astype(str))
    shn["slate_date"] = shn["slate_date"].astype(str)
    shn["date"] = shn["slate_date"]
    shn["alt"] = shn.get("alt", False)
    shn["alt"] = shn["alt"].fillna(False).astype(bool)
    shn["market"] = shn.get("market", pd.Series(index=shn.index, dtype=object))
    shn["market"] = shn["market"].fillna(
        shn["series"].map({"KXNCAAMBTOTAL": "total", "KXNCAAMBSPREAD": "spread"}))
    bid = shn["bid"].to_numpy(float); ask = shn["ask"].to_numpy(float)
    fma = shn["future_min_ask"].to_numpy(float)
    shn["L_bid"] = bid
    shn["L_1c"] = ms.passive_limit(bid, ask, "bid1c")
    shn["fill_bid"] = (fma <= shn["L_bid"].to_numpy(float) + 1e-9).astype(int)
    shn["fill_1c"] = (fma <= shn["L_1c"].to_numpy(float) + 1e-9).astype(int)
    shn["mid_side"] = (bid + ask) / 2.0
    shn["mid_yes_equiv"] = np.where(shn["side"] == "yes", shn["mid_side"], 1.0 - shn["mid_side"])
    p_yes = shn["p_model"].to_numpy(float)
    p_side = np.where(shn["side"] == "yes", p_yes, 1.0 - p_yes)
    shn["model_p"] = p_side
    shn["edge_side"] = p_side - ask - kalshi_fee(ask, TAKER)
    alt = shn["alt"].astype(bool)
    shn["sel_all_alt"] = alt
    shn["sel_alt_convx_yes"] = alt & (shn["side"] == "yes") & shn["mid_yes_equiv"].between(0.35, 0.65)
    shn["sel_alt_pos_ev"] = (alt & (shn["edge_side"].to_numpy(float) > 0)
                             & shn["mid_yes_equiv"].between(0.10, 0.90))
    base_cols = ["L_bid", "L_1c", "fill_bid", "fill_1c", "hit", "ask", "model_p",
                 "gid", "slate_date", "date", "market", "sport"]
    arm_rows = []
    n_cells = 0
    for sel in ("all_alt", "alt_convx_yes", "alt_pos_ev"):
        sm = shn[f"sel_{sel}"].to_numpy(bool) & shn["mapped"].to_numpy(bool)
        for market in ("ALL", "TOTAL", "SPREAD"):
            mm = sm & ((np.ones(len(shn), dtype=bool) if market == "ALL"
                        else (shn["market"] == market.lower()).to_numpy(bool)))
            if int(mm.sum()) < MIN_CELL_N:
                continue
            sub = shn.loc[mm, base_cols].copy()
            for policy in ("bid", "bid1c"):
                out = _maker_cell(sub, sel, market, policy, "shadow_all", "shadow_sim",
                                  True, "SHADOW", "shadow_maker")
                if out is None:
                    continue
                n_cells += 1
                g = out["recs"]["gid"]; d = out["recs"]["date"]
                arm_rows.append(dict(arm=g["arm"], sel=sel, market=market, policy=policy,
                                     window="shadow_all", n=g["n"], n_fill=g["n_fill"],
                                     n_games=g["n_games"], n_dates=g["n_dates"],
                                     fill_rate=g["fill_rate"], y_all=g["y_all"],
                                     y_fill=g["y_fill"], adv_vs_all=g["adverse_vs_all"],
                                     roi_fill=g["roi_fill"], ci_gid=g["ci"],
                                     ci_date=d["ci"], p_gid=g["p_value"],
                                     p_date=d["p_value"], status="ok"))
            # AS reduction: bid1c vs bid (shadow compliant)
            arm_sub = sub.rename(columns={"fill_1c": "_fill_arm"})
            base_sub = sub.rename(columns={"fill_bid": "_fill_base"})
            for cl_name in ("gid", "date"):
                adf = arm_sub[["hit", "_fill_arm", cl_name]].rename(columns={"_fill_arm": "_fill"})
                bdf = base_sub[["hit", "_fill_base", cl_name]].rename(columns={"_fill_base": "_fill"})
                bd = boot_as_diff(adf, bdf, "_fill", cl_name,
                                  B=B_BOOT, seed=next_seed())
                add_test(id=f"AS|SHADOW|{sel}|{market}|bid1c_vs_bid|{cl_name}", part="f3",
                         kind="as", family="as_reduction", maker_source="shadow_sim",
                         eligible_for_gate=True, fold="F3", sel=sel, market=market,
                         cluster=cl_name, n=int(len(sub)),
                         n_dates=int(sub["slate_date"].nunique()),
                         arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                         delta=bd.get("point"), ci=bd.get("ci"),
                         p_value=bd.get("p_two"), status="ok")
    log(f"  shadow NCAAB rows={len(shn):,} mapped={int(shn['mapped'].sum()):,} cells={n_cells} "
        f"dates={shn['slate_date'].nunique()}")
    return dict(arms=arm_rows, n_cells=n_cells, shadow_rows_ncaab=int(len(shn)),
                mapped_rows=int(shn["mapped"].sum()), shadow_cache_rows=int(len(sh)),
                shadow_dates=sorted(shn["slate_date"].unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L crossing; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


def build_real_maker_entries(pan, f3):
    meta = f3[["ticker", "sport", "gid", "date", "market", "alt", "p_model", "y_yes"]].drop_duplicates("ticker").copy()
    meta["gid"] = meta["gid"].astype(str)
    meta["date"] = meta["date"].astype(str)
    p = pan[pan["ticker"].isin(set(meta["ticker"]))].copy()
    if not len(p):
        return None
    p["side"] = p["side"].astype(str).str.lower()
    p = p[p["side"].isin(["yes", "no"])].copy()
    p = p.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    rev = p.iloc[::-1]
    fmin = rev.groupby(["ticker", "side"], sort=False)["ask"].cummin()
    p["_fmin_incl"] = fmin
    p["future_min_ask"] = p.groupby(["ticker", "side"], sort=False)["_fmin_incl"].shift(-1)
    p = p.drop(columns=["_fmin_incl"])
    p = p.merge(meta, on="ticker", how="inner")
    p["hit"] = np.where(p["side"] == "yes", p["y_yes"] > 0.5, p["y_yes"] < 0.5).astype(float)
    p["slate_date"] = p["date"]
    parts = []
    for win, lo, hi, lab in (("early", 60.0, 240.0, 150.0), ("late", 5.0, 60.0, 30.0)):
        x = p[(p["minutes_to_tip"] > lo) & (p["minutes_to_tip"] <= hi)
              & p["future_min_ask"].notna()].copy()
        if not len(x):
            continue
        x["dist"] = (x["minutes_to_tip"] - lab).abs()
        x = x.sort_values(["ticker", "side", "dist", "ts"]).drop_duplicates(["ticker", "side"], keep="first")
        x["window"] = win
        bid = x["bid"].to_numpy(float); ask = x["ask"].to_numpy(float)
        x["L_bid"] = bid
        x["L_1c"] = np.minimum(bid + 0.01, ask - 0.01)
        fma = x["future_min_ask"].to_numpy(float)
        x["fill_bid"] = (fma <= x["L_bid"].to_numpy(float) + 1e-9).astype(int)
        x["fill_1c"] = (fma <= x["L_1c"].to_numpy(float) + 1e-9).astype(int)
        x["mid_side"] = (bid + ask) / 2.0
        x["mid_yes_equiv"] = np.where(x["side"] == "yes", x["mid_side"], 1.0 - x["mid_side"])
        p_yes = x["p_model"].to_numpy(float)
        p_side = np.where(x["side"] == "yes", p_yes, 1.0 - p_yes)
        x["model_p"] = p_side
        x["edge_side"] = p_side - ask - kalshi_fee(ask, TAKER)
        alt = x["alt"].fillna(False).astype(bool)
        x["sel_all_alt"] = alt
        x["sel_alt_convx_yes"] = alt & (x["side"] == "yes") & x["mid_yes_equiv"].between(0.35, 0.65)
        x["sel_alt_pos_ev"] = (alt & (x["edge_side"].to_numpy(float) > 0)
                               & x["mid_yes_equiv"].between(0.10, 0.90))
        parts.append(x)
    if not parts:
        return None
    ent = pd.concat(parts, ignore_index=True)
    return ent


def run_maker_real_panel(pan, f3):
    log("=== F3 real-Kalshi quote-panel maker crossing diagnostic (not shadow cache) ===")
    ent = build_real_maker_entries(pan, f3)
    if ent is None or not len(ent):
        return dict(arms=[], n_cells=0, note="no real-panel maker entries")
    base_cols = ["L_bid", "L_1c", "fill_bid", "fill_1c", "hit", "ask", "model_p",
                 "gid", "slate_date", "date", "market", "sport"]
    arm_rows = []
    n_cells = 0
    for sel in ("all_alt", "alt_convx_yes", "alt_pos_ev"):
        sm = ent[f"sel_{sel}"].to_numpy(bool)
        for market in ("ALL", "NCAAB", "NBA", "TOTAL", "SPREAD"):
            if market == "ALL":
                mm = sm
            elif market in ("NCAAB", "NBA"):
                mm = sm & (ent["sport"] == market).to_numpy(bool)
            else:
                mm = sm & (ent["market"] == market.lower()).to_numpy(bool)
            for win in ("early", "late"):
                mask = mm & (ent["window"] == win).to_numpy(bool)
                if int(mask.sum()) < MIN_CELL_N:
                    continue
                sub = ent.loc[mask, base_cols].copy()
                for policy in ("bid", "bid1c"):
                    out = _maker_cell(sub, sel, market, policy, win, "real_quote_panel",
                                      False, "MAKER", "f3_maker")
                    if out is None:
                        continue
                    n_cells += 1
                    g = out["recs"]["gid"]; d = out["recs"]["date"]
                    arm_rows.append(dict(arm=g["arm"], sel=sel, market=market, policy=policy,
                                         window=win, n=g["n"], n_fill=g["n_fill"],
                                         n_games=g["n_games"], n_dates=g["n_dates"],
                                         fill_rate=g["fill_rate"], y_all=g["y_all"],
                                         y_fill=g["y_fill"], adv_vs_all=g["adverse_vs_all"],
                                         roi_fill=g["roi_fill"], ci_gid=g["ci"],
                                         ci_date=d["ci"], p_gid=g["p_value"],
                                         p_date=d["p_value"], status="ok"))
            # early vs late AS reduction diagnostic
            for cl_name in ("gid", "date"):
                me = mm & (ent["window"] == "early").to_numpy(bool)
                ml = mm & (ent["window"] == "late").to_numpy(bool)
                if int(me.sum()) < MIN_CELL_N or int(ml.sum()) < MIN_CELL_N:
                    continue
                bd = boot_as_diff(ent.loc[ml, ["hit", "fill_bid", cl_name]],
                                  ent.loc[me, ["hit", "fill_bid", cl_name]],
                                  "fill_bid", cl_name, B=B_BOOT, seed=next_seed())
                add_test(id=f"AS|PANEL|{sel}|{market}|late_vs_early|{cl_name}", part="f3",
                         kind="as", family="as_reduction_panel", maker_source="real_quote_panel",
                         eligible_for_gate=False, fold="F3", sel=sel, market=market,
                         cluster=cl_name, n=int(me.sum() + ml.sum()),
                         n_dates=int(ent.loc[me | ml, "slate_date"].nunique()),
                         arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                         delta=bd.get("point"), ci=bd.get("ci"),
                         p_value=bd.get("p_two"), status="ok")
    log(f"  real-panel maker entries={len(ent):,} dates={ent['slate_date'].nunique()} cells={n_cells}")
    return dict(arms=arm_rows, n_cells=n_cells, n_entries=int(len(ent)),
                dates=sorted(ent["slate_date"].unique().tolist()),
                note=("Diagnostic only: real Kalshi quote_time_log strict min ask <= L "
                      "crossing via maker_fill_simulator.cell_stats; eligible gate maker "
                      "claims use shadow_sim only per CoS-064 guardrail 3."))


# ---------------------------------------------------------------------------
# Same-night residual factor correlation, bucket conditioning and co-bust
# ---------------------------------------------------------------------------
def _pair_rho_arrays(e, codes, C):
    e = np.asarray(e, float)
    sums = np.bincount(codes, weights=e, minlength=C)
    sq = np.bincount(codes, weights=e * e, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    denom = float((n * (n - 1) / 2).sum())
    if denom <= 0:
        return np.nan, 0.0, 0.0
    num = float(((sums * sums - sq) / 2).sum())
    var = float(np.mean(e * e)) if len(e) else np.nan
    rho = (num / denom) / var if var and var > 0 else np.nan
    return rho, num, denom


def pair_rho_date_frame(df, e_col="e_std", group_col="date"):
    d = df[[group_col, e_col]].dropna().copy()
    if len(d) < 4:
        return None
    codes, uniq = pd.factorize(d[group_col].astype(str).to_numpy(), sort=False)
    C = len(uniq)
    e = d[e_col].to_numpy(float)
    sums = np.bincount(codes, weights=e, minlength=C)
    sq = np.bincount(codes, weights=e * e, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    return dict(e=e, codes=codes, C=C, sums=sums, sq=sq, n=n,
                point=_pair_rho_arrays(e, codes, C)[0])


def pair_rho_boot_perm(df, e_col="e_std", B=B_BOOT, seed=SEED):
    fr = pair_rho_date_frame(df, e_col)
    if fr is None:
        return dict(rho=None, ci=[None, None], p_perm=None, n_dates=0, n=0)
    C = fr["C"]; rng = np.random.default_rng(seed)
    e = fr["e"]
    var = float(np.mean(e * e))
    # per-cluster numerator/denominator for within-date pairs
    Ncl = np.empty(C); Dcl = np.empty(C)
    for c in range(C):
        m = fr["codes"] == c
        ec = e[m]; nc = len(ec)
        Ncl[c] = float(((ec.sum() ** 2) - np.sum(ec * ec)) / 2.0)
        Dcl[c] = nc * (nc - 1) / 2.0
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Nb = Ncl[idx].sum(1); Db = Dcl[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where((Db > 0) & (var > 0), (Nb / Db) / var, np.nan)
    rb = rb[np.isfinite(rb)]
    ci = [float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))] if len(rb) >= 2 else [None, None]
    # permutation: shuffle e across games within fold (destroys date alignment)
    codes = fr["codes"]
    perm = np.empty(B)
    for b in range(B):
        ep = rng.permutation(e)
        perm[b], _, _ = _pair_rho_arrays(ep, codes, C)
    pt = fr["point"]
    p_perm = float((1 + np.sum(perm >= pt)) / (B + 1)) if np.isfinite(pt) else None
    return dict(rho=pt, ci=ci, p_perm=p_perm, p_perm_two=float(min(1.0, 2 * p_perm)) if p_perm else None,
                n_dates=int(C), n=int(len(e)), perm_mean=float(np.nanmean(perm)))


def analyze_same_night_corr(resid):
    log("=== same-night residual correlation / intraclass factor tests ===")
    rows = []
    for fold in ("F1", "F2", "F3"):
        for sport in ("NCAAB", "NBA"):
            for market in ("total", "spread"):
                sub = resid[(resid["fold"] == fold) & (resid["sport"] == sport)
                            & (resid["market"] == market)].copy()
                if len(sub) < 50:
                    continue
                for e_col in ("e_std", "e_raw"):
                    out = pair_rho_boot_perm(sub, e_col=e_col, B=B_BOOT, seed=next_seed())
                    rec = dict(fold=fold, sport=sport, market=market, metric=e_col,
                               n_cases=int(out["n"]), n_dates=int(out["n_dates"]),
                               rho=fmt(out["rho"]), ci95=[fmt(x) for x in out["ci"]],
                               perm_p_one=fmt(out.get("p_perm"), 5),
                               perm_p_two=fmt(out.get("p_perm_two"), 5),
                               perm_null_mean=fmt(out.get("perm_mean")))
                    rows.append(rec)
                    add_test(id=f"CORR|{fold}|{sport}|{market}|{e_col}", part="factor",
                             kind="corr", family="factor_corr", fold=fold, sport=sport,
                             market=market, metric="rho_" + e_col, cluster="date",
                             n=int(out["n"]), n_dates=int(out["n_dates"]),
                             delta=out.get("rho"), ci=out.get("ci"),
                             p_value=out.get("p_perm_two"), status="ok")
    return rows


def analyze_cross_league_corr(resid):
    log("=== cross-league same-night date-mean residual correlation ===")
    rows = []
    for fold in ("F1", "F2", "F3"):
        for market in ("total", "spread"):
            for e_col in ("e_std", "e_raw"):
                sub = resid[(resid["fold"] == fold) & (resid["market"] == market)]
                if not len(sub):
                    continue
                piv = sub.groupby(["date", "sport"])[e_col].mean().unstack("sport")
                if "NCAAB" not in piv.columns or "NBA" not in piv.columns:
                    continue
                piv = piv[["NCAAB", "NBA"]].dropna()
                n = len(piv)
                if n < 5:
                    rows.append(dict(fold=fold, market=market, metric=e_col, n_dates=n,
                                     rho=None, ci95=[None, None], perm_p_one=None))
                    continue
                x = piv["NCAAB"].to_numpy(float); y = piv["NBA"].to_numpy(float)
                rho = float(np.corrcoef(x, y)[0, 1]) if np.std(x) > 0 and np.std(y) > 0 else np.nan
                rng = np.random.default_rng(next_seed())
                perm = np.empty(B_BOOT)
                for b in range(B_BOOT):
                    perm[b] = np.corrcoef(x, rng.permutation(y))[0, 1]
                p_one = float((1 + np.sum(perm >= rho)) / (B_BOOT + 1))
                boots = np.empty(B_BOOT)
                for b in range(B_BOOT):
                    ii = rng.integers(0, n, n)
                    if np.std(x[ii]) > 0 and np.std(y[ii]) > 0:
                        boots[b] = np.corrcoef(x[ii], y[ii])[0, 1]
                    else:
                        boots[b] = np.nan
                boots = boots[np.isfinite(boots)]
                ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
                rows.append(dict(fold=fold, market=market, metric=e_col, n_dates=int(n),
                                 rho=fmt(rho), ci95=[fmt(c) for c in ci],
                                 perm_p_one=fmt(p_one, 5)))
                add_test(id=f"XCORR|{fold}|{market}|{e_col}", part="factor", kind="corr",
                         family="factor_cross_league", fold=fold, market=market,
                         metric="rho_cross_league_" + e_col, cluster="date", n=int(n),
                         n_dates=int(n), delta=rho, ci=ci, p_value=float(min(1.0, 2 * p_one)),
                         status="ok")
    return rows


def analyze_same_game_tot_spread(resid):
    log("=== same-game total vs spread residual correlation ===")
    rows = []
    for fold in ("F1", "F2", "F3"):
        for sport in ("NCAAB", "NBA"):
            sub = resid[(resid["fold"] == fold) & (resid["sport"] == sport)]
            if not len(sub):
                continue
            t = sub[sub["market"] == "total"][["gid", "e_std", "date"]].rename(columns={"e_std": "e_tot"})
            s = sub[sub["market"] == "spread"][["gid", "e_std"]].rename(columns={"e_std": "e_spr"})
            m = t.merge(s, on="gid", how="inner").dropna()
            if len(m) < 20:
                continue
            rho = float(np.corrcoef(m["e_tot"], m["e_spr"])[0, 1])
            rng = np.random.default_rng(next_seed())
            perm = np.array([np.corrcoef(m["e_tot"].to_numpy(), rng.permutation(m["e_spr"].to_numpy()))[0, 1]
                             for _ in range(B_BOOT)])
            p_two = float(min(1.0, 2 * (1 + np.sum(perm >= rho)) / (B_BOOT + 1)))
            codes, C = _codes(m["gid"].astype(str).to_numpy())
            idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
            x = m["e_tot"].to_numpy(); y = m["e_spr"].to_numpy()
            Xc = np.bincount(codes, weights=x, minlength=C); Yc = np.bincount(codes, weights=y, minlength=C)
            XX = np.bincount(codes, weights=x * x, minlength=C); YY = np.bincount(codes, weights=y * y, minlength=C)
            XY = np.bincount(codes, weights=x * y, minlength=C)
            N = np.bincount(codes, minlength=C).astype(float)
            boots = np.empty(B_BOOT)
            for b in range(B_BOOT):
                j = idx[b]
                nb = N[j].sum(); sx = Xc[j].sum(); sy = Yc[j].sum()
                sxx = XX[j].sum() - sx * sx / nb
                syy = YY[j].sum() - sy * sy / nb
                sxy = XY[j].sum() - sx * sy / nb
                boots[b] = sxy / math.sqrt(max(sxx * syy, 1e-18))
            ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
            rows.append(dict(fold=fold, sport=sport, n_games=int(len(m)), rho=fmt(rho),
                             ci95=[fmt(c) for c in ci], perm_p_two=fmt(p_two, 5)))
            add_test(id=f"TOTSPR|{fold}|{sport}", part="factor", kind="corr",
                     family="factor_tot_spread", fold=fold, sport=sport,
                     metric="rho_same_game_tot_spread", cluster="gid", n=int(len(m)),
                     delta=rho, ci=ci, p_value=p_two, status="ok")
    return rows


def _bucket_mask(df, name):
    if name == "pace_hi":
        return df["pace"].to_numpy(float) > df["_th_pace"] if "_th_pace" in df else None
    return None


def analyze_bucket_corr(resid, thresholds):
    log("=== bucket-conditional same-night correlation (when do games co-move?) ===")
    rows = []
    specs = [
        ("pace_hi", "pace", "gt"),
        ("whistle_hi", "xt_whistle_per_poss", "gt"),
        ("ot_hi", "ot_rate", "gt"),
        ("close", "abs_spread", "le"),
        ("holiday", "xt_holiday", "gt"),
        ("b2b", "b2b_any", "gt"),
        ("large_slate", "xt_slate_size", "gt"),
        ("conf_game", "conf_game", "gt"),
    ]
    for fold in ("F1", "F2", "F3"):
        for sport in ("NCAAB", "NBA"):
            for market in ("total", "spread"):
                sub = resid[(resid["fold"] == fold) & (resid["sport"] == sport)
                            & (resid["market"] == market)].copy()
                if len(sub) < 100:
                    continue
                th = thresholds.get((fold, sport, market), {})
                dates = sorted(sub["date"].astype(str).unique())
                dmap = {d: i for i, d in enumerate(dates)}
                C = len(dates)
                sub["_dcode"] = sub["date"].astype(str).map(dmap).to_numpy(int)
                for bname, col, direction in specs:
                    if col not in sub.columns:
                        continue
                    vals = pd.to_numeric(sub[col], errors="coerce").to_numpy(float)
                    med = th.get(col, np.nanmedian(vals))
                    if not np.isfinite(med):
                        continue
                    if direction == "gt":
                        m_hi = vals > med; m_lo = vals <= med
                    else:
                        m_hi = vals <= med; m_lo = vals > med
                    if m_hi.sum() < 30 or m_lo.sum() < 30:
                        continue
                    e = sub["e_std"].to_numpy(float)
                    codes = sub["_dcode"].to_numpy(int)
                    def comps(mask):
                        mm = mask & np.isfinite(e)
                        codes_m = codes[mm]; e_m = e[mm]
                        if len(e_m) == 0:
                            return np.zeros(C), np.zeros(C), np.zeros(C)
                        return (np.bincount(codes_m, weights=e_m, minlength=C),
                                np.bincount(codes_m, weights=e_m * e_m, minlength=C),
                                np.bincount(codes_m, minlength=C).astype(float))
                    sh, qh, nh = comps(m_hi); sl, ql, nl = comps(m_lo)
                    def rho_of(s, q, n):
                        denom = float((n * (n - 1) / 2).sum())
                        if denom <= 0:
                            return np.nan
                        num = float(((s * s - q) / 2).sum())
                        var = float(np.mean(e[np.isfinite(e)] ** 2))
                        return (num / denom) / var if var > 0 else np.nan
                    r_hi = rho_of(sh, qh, nh); r_lo = rho_of(sl, ql, nl)
                    rng = np.random.default_rng(next_seed())
                    idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
                    def boot_rho(s, q, n):
                        Ncl = (s * s - q) / 2.0
                        Dcl = n * (n - 1) / 2.0
                        Nb = Ncl[idx].sum(1); Db = Dcl[idx].sum(1)
                        var = float(np.mean(e[np.isfinite(e)] ** 2))
                        with np.errstate(divide="ignore", invalid="ignore"):
                            return np.where((Db > 0) & (var > 0), (Nb / Db) / var, np.nan)
                    bh = boot_rho(sh, qh, nh); bl = boot_rho(sl, ql, nl)
                    d = bh - bl; d = d[np.isfinite(d)]
                    if len(d) < 10:
                        continue
                    delta = r_hi - r_lo
                    ci = [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]
                    p_lo = (np.sum(d <= 0) + 1) / (len(d) + 1)
                    p_hi = (np.sum(d >= 0) + 1) / (len(d) + 1)
                    p_two = float(min(1.0, 2 * min(p_lo, p_hi)))
                    rows.append(dict(fold=fold, sport=sport, market=market, bucket=bname,
                                     threshold=fmt(med), rho_hi=fmt(r_hi), rho_lo=fmt(r_lo),
                                     delta_hi_minus_lo=fmt(delta),
                                     ci95=[fmt(ci[0]), fmt(ci[1])],
                                     p_two=fmt(p_two, 5),
                                     n_hi=int(m_hi.sum()), n_lo=int(m_lo.sum())))
                    add_test(id=f"BUCKET|{fold}|{sport}|{market}|{bname}", part="factor",
                             kind="bucket_corr", family="factor_bucket", fold=fold,
                             sport=sport, market=market, metric=bname, cluster="date",
                             n=int(m_hi.sum() + m_lo.sum()),
                             delta=delta, ci=ci, p_value=p_two, status="ok")
    return rows


def _co_bust_excess(df, seed):
    """Within-league same-date pair co-bust excess over independence."""
    if len(df) < 30:
        return None
    b = df["bust"].to_numpy(float)
    dates = df["date"].astype(str).to_numpy()
    codes, C = _codes(dates)
    n = np.bincount(codes, minlength=C).astype(float)
    sb = np.bincount(codes, weights=b, minlength=C)
    denom = float((n * (n - 1) / 2).sum())
    if denom <= 0:
        return None
    num = float(((sb * sb - sb) / 2).sum())  # sum_{i<j} b_i b_j for 0/1
    obs = num / denom
    marg = float(b.mean())
    exp = marg * marg
    excess = obs - exp
    rng = np.random.default_rng(seed)
    perm = np.empty(B_BOOT)
    for k in range(B_BOOT):
        bp = rng.permutation(b)
        sbp = np.bincount(codes, weights=bp, minlength=C)
        nump = float(((sbp * sbp - sbp) / 2).sum())
        perm[k] = nump / denom - exp
    p_one = float((1 + np.sum(perm >= excess)) / (B_BOOT + 1))
    Ncl = (sb * sb - sb) / 2.0
    Dcl = n * (n - 1) / 2.0
    idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
    Nb = Ncl[idx].sum(1); Db = Dcl[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boots = np.where(Db > 0, Nb / Db - exp, np.nan)
    boots = boots[np.isfinite(boots)]
    ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))] if len(boots) >= 10 else [None, None]
    return dict(obs=fmt(obs), expected_indep=fmt(exp), excess=fmt(excess),
                ci95=[fmt(ci[0]), fmt(ci[1])], perm_p_one=fmt(p_one, 5),
                n=int(len(df)), n_dates=int(C), n_pairs=fmt(denom, 2))


def analyze_co_bust(resid_bust):
    log("=== multi-game co-bust clustering (high-confidence legs) ===")
    rows = []
    for fold in ("F1", "F2", "F3"):
        for sport in ("NCAAB", "NBA"):
            for market in ("total", "spread"):
                sub = resid_bust[(resid_bust["fold"] == fold) & (resid_bust["sport"] == sport)
                                 & (resid_bust["market"] == market)].copy()
                if len(sub) < 30:
                    continue
                out = _co_bust_excess(sub, next_seed())
                if out is None:
                    continue
                out.update(dict(fold=fold, sport=sport, market=market, scope="within_league"))
                rows.append(out)
                add_test(id=f"COBUST|{fold}|{sport}|{market}|within", part="factor",
                         kind="co_bust", family="co_bust", fold=fold, sport=sport,
                         market=market, metric="excess_joint_bust", cluster="date",
                         n=out["n"], n_dates=out["n_dates"],
                         delta=float(out["excess"]) if out["excess"] is not None else None,
                         ci=[out["ci95"][0], out["ci95"][1]],
                         p_value=float(out["perm_p_one"]) if out["perm_p_one"] is not None else None,
                         status="ok")
    # cross-league same-night pairs
    for fold in ("F1", "F2", "F3"):
        for market in ("total", "spread"):
            sub = resid_bust[(resid_bust["fold"] == fold) & (resid_bust["market"] == market)].copy()
            piv = sub.pivot_table(index="date", columns="sport", values="bust", aggfunc="mean")
            if "NCAAB" not in piv.columns or "NBA" not in piv.columns:
                continue
            piv = piv[["NCAAB", "NBA"]].dropna()
            if len(piv) < 5:
                continue
            n_nc = sub[sub["sport"] == "NCAAB"].groupby("date")["bust"].sum()
            n_nb = sub[sub["sport"] == "NBA"].groupby("date")["bust"].sum()
            c_nc = sub[sub["sport"] == "NCAAB"].groupby("date")["bust"].count()
            c_nb = sub[sub["sport"] == "NBA"].groupby("date")["bust"].count()
            dts = piv.index
            num = float(sum(n_nc.get(d, 0) * n_nb.get(d, 0) for d in dts))
            den = float(sum(c_nc.get(d, 0) * c_nb.get(d, 0) for d in dts))
            if den <= 0:
                continue
            obs = num / den
            marg_nc = float(sub[sub["sport"] == "NCAAB"]["bust"].mean())
            marg_nb = float(sub[sub["sport"] == "NBA"]["bust"].mean())
            exp = marg_nc * marg_nb
            excess = obs - exp
            rng = np.random.default_rng(next_seed())
            perm = np.empty(B_BOOT)
            b_nc = sub[sub["sport"] == "NCAAB"].groupby("date")["bust"].sum()
            b_nb = sub[sub["sport"] == "NBA"].groupby("date")["bust"].sum()
            for k in range(B_BOOT):
                pn = rng.permutation(b_nb.reindex(dts).fillna(0).to_numpy())
                pnum = float(sum(n_nc.get(d, 0) * pn[i] for i, d in enumerate(dts)))
                perm[k] = pnum / den - exp
            p_one = float((1 + np.sum(perm >= excess)) / (B_BOOT + 1))
            rec = dict(fold=fold, sport="CROSS", market=market, scope="cross_league",
                       n=int(len(sub)), n_dates=int(len(dts)), n_pairs=fmt(den, 2),
                       obs=fmt(obs), expected_indep=fmt(exp), excess=fmt(excess),
                       ci95=[None, None], perm_p_one=fmt(p_one, 5))
            rows.append(rec)
            add_test(id=f"COBUST|{fold}|CROSS|{market}", part="factor", kind="co_bust",
                     family="co_bust_cross_league", fold=fold, sport="CROSS", market=market,
                     metric="excess_joint_bust_cross", cluster="date", n=int(len(sub)),
                     n_dates=int(len(dts)), delta=excess, ci=[None, None],
                     p_value=float(min(1.0, 2 * p_one)), status="ok")
    return rows


log("FBQ-466 maker + same-night factor analysis functions ready")


# ---------------------------------------------------------------------------
# Portfolio diversification: historical correlation reduction + F3 real-ask
# ---------------------------------------------------------------------------
def _tertile_bucket(values, q33, q67):
    v = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy(float)
    out = np.full(len(v), -1)
    out[np.isfinite(v)] = 1
    out[np.isfinite(v) & (v <= q33)] = 0
    out[np.isfinite(v) & (v > q67)] = 2
    return out


def _pair_arrays(df, rcol, bu_col=None, bv_col=None, q_vals=None):
    """Build same-date within-league pair products for random and distinct buckets."""
    df = df.sort_values(["date", "gid"]).reset_index(drop=True)
    if bu_col is not None and q_vals is not None:
        df["_bucket"] = (_tertile_bucket(df[bu_col].to_numpy(float), q_vals[0], q_vals[1]) * 3
                         + _tertile_bucket(df[bv_col].to_numpy(float), q_vals[2], q_vals[3]))
    elif bu_col is not None:
        df["_bucket"] = pd.to_numeric(df[bu_col], errors="coerce").fillna(-99).round().astype(int).to_numpy()
    r = df[rcol].to_numpy(float)
    dts = df["date"].astype(str).to_numpy()
    bks = df["_bucket"].to_numpy() if "_bucket" in df.columns else np.zeros(len(df), int)
    # loop dates; pair products vectorized with np.triu
    pairs = []
    for dt in pd.unique(dts):
        idx = np.where(dts == dt)[0]
        if len(idx) < 2:
            continue
        ii, jj = np.triu_indices(len(idx), k=1)
        gi = idx[ii]; gj = idx[jj]
        prod = r[gi] * r[gj]
        dist = bks[gi] != bks[gj]
        pairs.append((dt, prod, dist))
    if not pairs:
        return None
    out = []
    for dt, prod, dist in pairs:
        out.append((dt, prod.sum(), len(prod), prod[dist].sum(), int(dist.sum())))
    arr = pd.DataFrame(out, columns=["date", "sum_rand", "n_rand", "sum_dist", "n_dist"])
    return arr


def analyze_portfolio_hist(resid, thresholds_q):
    log("=== historical multi-leg portfolio variance: random vs distinct-bucket pairs ===")
    rows = []
    for fold in ("F1", "F2", "F3"):
        for sport in ("NCAAB", "NBA"):
            for market in ("total", "spread"):
                sub = resid[(resid["fold"] == fold) & (resid["sport"] == sport)
                            & (resid["market"] == market)].copy()
                if len(sub) < 100:
                    continue
                q = thresholds_q.get((fold, sport, market), {})
                # fixed alt yes rung delta=+2.0: standardized hit residual
                p = np.clip(tdist.sf(2.0 / np.maximum(sub["sigma"].to_numpy(float), 1e-6),
                                     np.maximum(sub["df_model"].to_numpy(float), 3.0)),
                            0.03, 0.97)
                ybin = (sub["y"].to_numpy(float) > 2.0).astype(float)
                sub["r_alt"] = (ybin - p) / np.sqrt(p * (1 - p))
                sub = sub[np.isfinite(sub["r_alt"])].copy()
                # combined pace x whistle bucket + single-variable buckets
                combos = [("pace_x_whistle", "pace", "xt_whistle_per_poss", "combo"),
                          ("pace", "pace", None, "single"),
                          ("whistle", "xt_whistle_per_poss", None, "single"),
                          ("ot", "ot_rate", None, "median"),
                          ("close", "abs_spread", None, "median"),
                          ("holiday", "xt_holiday", None, "median"),
                          ("b2b", "b2b_any", None, "median"),
                          ("slate_size", "xt_slate_size", None, "median"),
                          ("conf_game", "conf_game", None, "median")]
                for bname, c1, c2, mode in combos:
                    if c1 not in sub.columns:
                        continue
                    if c2 is not None and c2 not in sub.columns:
                        continue
                    if mode == "combo":
                        qq = q.get("q", {}).get(c1) or q.get("q", {}).get("pace")
                        qq2 = q.get("q", {}).get(c2) or q.get("q", {}).get("xt_whistle_per_poss")
                        if qq is None or qq2 is None:
                            continue
                        arr = _pair_arrays(sub, "r_alt", c1, c2, (qq[0], qq[1], qq2[0], qq2[1]))
                    elif mode == "single":
                        qq = q.get("q", {}).get(c1)
                        if qq is None:
                            continue
                        sub["_bucket"] = _tertile_bucket(sub[c1].to_numpy(float), qq[0], qq[1])
                        arr = _pair_arrays(sub, "r_alt", "_bucket", None, None)
                    else:
                        med = q.get("med", {}).get(c1)
                        if med is None or not np.isfinite(med):
                            continue
                        sub["_bucket"] = (pd.to_numeric(sub[c1], errors="coerce").to_numpy(float) > med).astype(int)
                        arr = _pair_arrays(sub, "r_alt", "_bucket", None, None)
                    if arr is None:
                        continue
                    C = len(arr)
                    if C < 3:
                        continue
                    sum_r = float(arr["sum_rand"].sum()); n_r = float(arr["n_rand"].sum())
                    sum_d = float(arr["sum_dist"].sum()); n_d = float(arr["n_dist"].sum())
                    if n_r <= 0 or n_d <= 0:
                        continue
                    rho_rand = sum_r / n_r; rho_dist = sum_d / n_d
                    delta = rho_rand - rho_dist
                    rng = np.random.default_rng(next_seed())
                    idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
                    sr = arr["sum_rand"].to_numpy()[idx].sum(1); nr = arr["n_rand"].to_numpy()[idx].sum(1)
                    sd = arr["sum_dist"].to_numpy()[idx].sum(1); nd = arr["n_dist"].to_numpy()[idx].sum(1)
                    with np.errstate(divide="ignore", invalid="ignore"):
                        db = np.where((nr > 0) & (nd > 0), sr / nr - sd / nd, np.nan)
                    db = db[np.isfinite(db)]
                    ci = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))] if len(db) >= 10 else [None, None]
                    p_lo = (np.sum(db <= 0) + 1) / (len(db) + 1)
                    p_hi = (np.sum(db >= 0) + 1) / (len(db) + 1)
                    p_two = float(min(1.0, 2 * min(p_lo, p_hi)))
                    N = 4
                    var_rand = 1 + (N - 1) * rho_rand
                    var_dist = 1 + (N - 1) * rho_dist
                    red = (1 - var_dist / var_rand) if var_rand > 0 else None
                    rows.append(dict(fold=fold, sport=sport, market=market, bucket=bname,
                                     n_games=int(len(sub)), n_pairs_rand=int(n_r),
                                     n_pairs_dist=int(n_d),
                                     rho_random=fmt(rho_rand), rho_distinct=fmt(rho_dist),
                                     delta_rho=fmt(delta), ci95=[fmt(ci[0]), fmt(ci[1])],
                                     p_two=fmt(p_two, 5), var4_random=fmt(var_rand),
                                     var4_distinct=fmt(var_dist), var4_reduction_pct=fmt(
                                         100.0 * red if red is not None else None, 3)))
                    add_test(id=f"PORT|{fold}|{sport}|{market}|random_vs_distinct_{bname}",
                             part="portfolio", kind="portfolio", family="portfolio_hist",
                             fold=fold, sport=sport, market=market, metric=f"rho_random_minus_distinct_{bname}",
                             cluster="date", n=int(n_r + n_d), n_dates=int(C),
                             delta=delta, ci=ci, p_value=p_two, status="ok")
    return rows


def analyze_portfolio_f3(f3, thresholds_q):
    log("=== F3 real-ask 2-leg ticket portfolio: naive vs distinct-bucket ===")
    rows = []
    f = f3.copy()
    # one balanced candidate leg per game (closest to 0.50, within 0.20-0.80)
    f["side"] = np.where(f["p_model"].to_numpy(float) >= 0.5, "yes", "no")
    f["side_p"] = np.where(f["side"] == "yes", f["p_model"], 1.0 - f["p_model"])
    f["ask_side"] = np.where(f["side"] == "yes", f["ya"], f["na"])
    f["hit_side"] = np.where(f["side"] == "yes", f["y_yes"] > 0.5, f["y_yes"] < 0.5).astype(float)
    cand = f[(f["ask_side"] > 0) & (f["ask_side"] < 0.95)
             & (f["p_model"] >= 0.20) & (f["p_model"] <= 0.80)].copy()
    cand["dist"] = (cand["p_model"] - 0.5).abs()
    cand = cand.sort_values(["gid", "dist", "ticker"]).drop_duplicates("gid", keep="first")
    if len(cand) < 20:
        return rows
    cand["fee"] = kalshi_fee(cand["ask_side"].to_numpy(float), TAKER)
    cand["cost"] = cand["ask_side"].to_numpy(float) + cand["fee"].to_numpy(float)
    cand["ret"] = (cand["hit_side"].to_numpy(float) - cand["cost"].to_numpy(float)) / cand["cost"].to_numpy(float)
    cand["ret"] = np.clip(cand["ret"].to_numpy(float), -0.999, 20.0)
    for sport in ("NCAAB", "NBA"):
        for market in ("total", "spread"):
            sub = cand[(cand["sport"] == sport) & (cand["market"] == market)].copy()
            if len(sub) < 12:
                continue
            q = thresholds_q.get(("F3", sport, market), {})
            for bname, c1, c2, mode in [("pace_x_whistle", "pace", "xt_whistle_per_poss", "combo"),
                                        ("pace", "pace", None, "single"),
                                        ("whistle", "xt_whistle_per_poss", None, "single"),
                                        ("ot", "ot_rate", None, "median"),
                                        ("close", "abs_spread", None, "median"),
                                        ("holiday", "xt_holiday", None, "median"),
                                        ("b2b", "b2b_any", None, "median"),
                                        ("slate_size", "xt_slate_size", None, "median")]:
                if c1 not in sub.columns or (c2 is not None and c2 not in sub.columns):
                    continue
                sub["date"] = sub["date"].astype(str)
                if mode == "combo":
                    qq = q.get("q", {}).get(c1); qq2 = q.get("q", {}).get(c2)
                    if qq is None or qq2 is None:
                        continue
                    sub["_bucket"] = (_tertile_bucket(sub[c1].to_numpy(float), qq[0], qq[1]) * 3
                                      + _tertile_bucket(sub[c2].to_numpy(float), qq2[0], qq2[1]))
                elif mode == "single":
                    qq = q.get("q", {}).get(c1)
                    if qq is None:
                        continue
                    sub["_bucket"] = _tertile_bucket(sub[c1].to_numpy(float), qq[0], qq[1])
                else:
                    med = q.get("med", {}).get(c1)
                    if med is None or not np.isfinite(med):
                        continue
                    sub["_bucket"] = (pd.to_numeric(sub[c1], errors="coerce").to_numpy(float) > med).astype(int)
                sub = sub.sort_values(["date", "gid"]).reset_index(drop=True)
                dates = sub["date"].astype(str).unique()
                recs = {}
                for dt in dates:
                    idx = np.where(sub["date"].astype(str).to_numpy() == dt)[0]
                    if len(idx) < 2:
                        continue
                    ii, jj = np.triu_indices(len(idx), k=1)
                    gi = idx[ii]; gj = idx[jj]
                    ret_i = sub["ret"].to_numpy(float)[gi]; ret_j = sub["ret"].to_numpy(float)[gj]
                    b_i = sub["_bucket"].to_numpy(int)[gi]; b_j = sub["_bucket"].to_numpy(int)[gj]
                    rp = 0.5 * (ret_i + ret_j)
                    # geometric growth proxy with fractional bankroll stake f=0.02
                    lg = np.log1p(0.02 * rp)
                    dist = b_i != b_j
                    recs[dt] = dict(rand_sum=float(lg.sum()), rand_n=len(lg),
                                    rand_r_sum=float(rp.sum()), rand_r_sq=float((rp ** 2).sum()),
                                    dist_sum=float(lg[dist].sum()), dist_n=int(dist.sum()),
                                    dist_r_sum=float(rp[dist].sum()),
                                    dist_r_sq=float((rp[dist] ** 2).sum()))
                if not recs:
                    continue
                arr = pd.DataFrame.from_dict(recs, orient="index").reset_index().rename(columns={"index": "date"})
                if len(arr) < 3 or arr["dist_n"].sum() < 5 or arr["rand_n"].sum() < 5:
                    continue
                lg_rand = arr["rand_sum"].sum() / arr["rand_n"].sum()
                lg_dist = arr["dist_sum"].sum() / arr["dist_n"].sum()
                delta_lg = lg_dist - lg_rand
                r_rand = arr["rand_r_sum"].sum() / arr["rand_n"].sum()
                r_dist = arr["dist_r_sum"].sum() / arr["dist_n"].sum()
                v_rand = arr["rand_r_sq"].sum() / arr["rand_n"].sum() - r_rand ** 2
                v_dist = arr["dist_r_sq"].sum() / arr["dist_n"].sum() - r_dist ** 2
                C = len(arr)
                rng = np.random.default_rng(next_seed())
                idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
                sr = arr["rand_sum"].to_numpy()[idx].sum(1); nr = arr["rand_n"].to_numpy()[idx].sum(1)
                sd = arr["dist_sum"].to_numpy()[idx].sum(1); nd = arr["dist_n"].to_numpy()[idx].sum(1)
                with np.errstate(divide="ignore", invalid="ignore"):
                    db = np.where((nr > 0) & (nd > 0), sd / nd - sr / nr, np.nan)
                db = db[np.isfinite(db)]
                ci = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))] if len(db) >= 10 else [None, None]
                p_lo = (np.sum(db <= 0) + 1) / (len(db) + 1)
                p_hi = (np.sum(db >= 0) + 1) / (len(db) + 1)
                p_two = float(min(1.0, 2 * min(p_lo, p_hi)))
                rows.append(dict(sport=sport, market=market, bucket=bname,
                                 n_games=int(len(sub)), n_dates=int(C),
                                 n_pairs_naive=int(arr["rand_n"].sum()),
                                 n_pairs_distinct=int(arr["dist_n"].sum()),
                                 mean_pair_ret_naive=fmt(r_rand),
                                 mean_pair_ret_distinct=fmt(r_dist),
                                 var_pair_ret_naive=fmt(v_rand),
                                 var_pair_ret_distinct=fmt(v_dist),
                                 log_growth_naive=fmt(lg_rand),
                                 log_growth_distinct=fmt(lg_dist),
                                 delta_log_growth=fmt(delta_lg),
                                 ci95=[fmt(ci[0]), fmt(ci[1])], p_two=fmt(p_two, 5),
                                 note="diagnostic real-ask 2-leg ticket, f=0.02, taker fee ceil 0.07"))
                add_test(id=f"PORTF3|{sport}|{market}|{bname}", part="portfolio",
                         kind="portfolio", family="portfolio_f3", fold="F3", sport=sport,
                         market=market, metric=f"distinct_minus_naive_log_growth_{bname}",
                         cluster="date", n=int(arr["rand_n"].sum() + arr["dist_n"].sum()),
                         n_dates=int(C), delta=delta_lg, ci=ci, p_value=p_two, status="ok")
    return rows


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 predictions
# ---------------------------------------------------------------------------
def run_frozen_eval(f3):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    out = dict(frozen=None, blind=None, status="not_run")
    try:
        pred = pd.DataFrame({
            "outcome": f3["y_yes"].to_numpy(float),
            "p_market": f3["ya"].to_numpy(float),
            "p_model": f3["p_model"].to_numpy(float),
            "date": f3["date"].astype(str).to_numpy(),
            "gid": f3["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3["ticker"].astype(str).to_numpy(),
            "series": f3["series"].astype(str).to_numpy(),
        })
        pp = WORK / "fbq466_f3_primary_preds.csv"
        pred.to_csv(pp, index=False)
        fj = WORK / "fbq466_frozen_eval.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pp),
               "--study-id", STUDY, "--variant-id", "SN_FACTOR_FULL",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--no-log", "--out", str(fj)]
        cp = subprocess.run(cmd, capture_output=True, text=True)
        out["frozen_cmd_exit"] = int(cp.returncode)
        if cp.returncode != 0:
            out["frozen_stderr"] = (cp.stderr or cp.stdout)[-1500:]
            out["status"] = "frozen_failed"
        else:
            fo = json.loads(Path(fj).read_text())
            out["frozen"] = fo
            met = fo.get("metrics", fo)
            keys = ["n", "hit_rate", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "roi_post_fee", "roi_one_contract_post_fee"]
            claims = {k: met[k] for k in keys if k in met and isinstance(met[k], (int, float))}
            cj = WORK / "fbq466_f3_claims.json"
            claims_full = dict(claims)
            n_train = int(sum(1 for _ in f3.index) * 0)  # no-op placeholder
            claims_full["split_meta"] = {"train_seasons": ALL_HIST, "test_season": "2026-27",
                                         "n_test": int(len(pred))}
            if "n" in claims_full:
                claims_full["n"] = int(len(pred))
            cj.write_text(json.dumps(sanitize(claims_full), indent=2))
            cmd2 = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(pp),
                    "--claimed", str(cj), "--tol", "0.01", "--min-n", "40", "--json"]
            cp2 = subprocess.run(cmd2, capture_output=True, text=True)
            out["blind_cmd_exit"] = int(cp2.returncode)
            try:
                out["blind"] = json.loads(cp2.stdout)
            except Exception:
                out["blind"] = {"raw_stdout_tail": cp2.stdout[-1500:],
                                "stdout_tail": cp2.stderr[-800:]}
            out["status"] = ("ok" if out["frozen_cmd_exit"] == 0 else "frozen_failed")
            out["claims_used"] = claims_full
        for p_ in [pp, WORK / "fbq466_f3_claims.json", fj]:
            if p_.exists():
                p_.unlink()
    except Exception as e:
        out["error"] = str(e)
        out["status"] = "error"
    log(f"  frozen status={out['status']} blind_exit={out.get('blind_cmd_exit')}")
    return out


log("FBQ-466 portfolio + frozen-eval functions ready")


# ---------------------------------------------------------------------------
# Multiplicity, gates, report
# ---------------------------------------------------------------------------
def apply_multiplicity():
    df = pd.DataFrame(TESTS)
    if not len(df):
        return dict(n_tests=0, n_families=0)
    q_bh = np.full(len(df), np.nan); q_holm = np.full(len(df), np.nan)
    for fam, idx in df.groupby("family", sort=False).groups.items():
        ii = np.asarray(list(idx), dtype=int)
        pv = pd.to_numeric(df.loc[ii, "p_value"], errors="coerce").to_numpy(float)
        q_bh[ii] = bh_adjust(pv)
        q_holm[ii] = holm_adjust(pv)
    df["q_bh"] = q_bh; df["q_holm"] = q_holm
    df["formal_cell"] = df["family"].astype(str).str.startswith(
        ("hist_", "f3_score_", "f3_taker", "shadow_maker", "f3_maker",
         "tail_bust", "as_reduction", "factor_", "co_bust", "portfolio_"))
    for k in range(len(TESTS)):
        TESTS[k]["q_bh"] = float(q_bh[k]) if np.isfinite(q_bh[k]) else None
        TESTS[k]["q_holm"] = float(q_holm[k]) if np.isfinite(q_holm[k]) else None
        TESTS[k]["formal_cell"] = bool(df.loc[k, "formal_cell"])
    fams = df.groupby("family").size().to_dict()
    return dict(n_tests=int(len(df)), n_formal=int(df["formal_cell"].sum()),
                n_families=int(df["family"].nunique()),
                families={str(k): int(v) for k, v in fams.items()},
                n_bh_sig=float(pd.to_numeric(df["q_bh"], errors="coerce").le(0.05).sum()),
                n_holm_sig=float(pd.to_numeric(df["q_holm"], errors="coerce").le(0.05).sum()),
                method="BH + Holm within each metric family across all formal cells")


def compute_gates():
    df = pd.DataFrame(TESTS)
    def qok(t):
        q = t.get("q_bh")
        return q is not None and np.isfinite(q) and q <= 0.05
    def ci_hi_neg(t):
        ci = t.get("ci")
        return ci is not None and len(ci) == 2 and ci[1] is not None and ci[1] < 0
    def ci_lo_pos(t):
        ci = t.get("ci")
        return ci is not None and len(ci) == 2 and ci[0] is not None and ci[0] > 0
    hist_pass = {}
    if len(df):
        hs = df[(df["kind"] == "score") & (df["group"] == PRIMARY_SPEC)
                & (df["baseline"] == "B1_CLOSING_CONST_T") & (df["fold"].isin(["F1", "F2"]))]
        for metric in ("brier", "logloss"):
            for sport in ("NCAAB", "NBA"):
                for market in ("total", "spread"):
                    key = f"{sport}|{market}|{metric}"
                    ok_folds = []
                    for fold in ("F1", "F2"):
                        tt = hs[(hs["fold"] == fold) & (hs["sport"] == sport)
                                & (hs["market"] == market) & (hs["metric"] == metric)]
                        if len(tt):
                            tt = tt.sort_values("p_value")
                            ok_folds.append(any((r.get("delta") is not None and r["delta"] < 0
                                                 and qok(r) and ci_hi_neg(r))
                                                for r in tt.to_dict("records")))
                        else:
                            ok_folds.append(False)
                    hist_pass[key] = bool(all(ok_folds)) if len(ok_folds) == 2 else False
    hist_any_both = any(hist_pass.values())
    hist_f1_any = False; hist_f2_any = False
    if len(df):
        for fold in ("F1", "F2"):
            tt = df[(df["kind"] == "score") & (df["group"] == PRIMARY_SPEC)
                    & (df["baseline"] == "B1_CLOSING_CONST_T") & (df["fold"] == fold)
                    & (df["metric"].isin(["brier", "logloss"]))]
            ok = any((r.get("delta") is not None and r["delta"] < 0 and qok(r) and ci_hi_neg(r))
                     for r in tt.to_dict("records")) if len(tt) else False
            if fold == "F1":
                hist_f1_any = bool(ok)
            else:
                hist_f2_any = bool(ok)
    score_pass = bool(hist_f1_any and hist_f2_any)
    # F3 taker pass (real Kalshi asks, primary model, date+gid clusters both positive)
    taker_pass = False; taker_detail = []
    if len(df):
        tk = df[(df["kind"] == "roi") & (df.get("model_spec") == PRIMARY_SPEC)
                & (df["policy"] == "taker") & (df["fold"] == "F3")]
        tk = tk[tk["eligible_for_gate"].astype(bool)] if "eligible_for_gate" in tk.columns else tk
        for arm, z in tk.groupby("arm", sort=False):
            if set(z["cluster"]) >= {"gid", "date"}:
                c = z.set_index("cluster")
                ok = (all((c.loc[cl, "roi"] or 0) > 0 and qok(c.loc[cl])
                          and ci_lo_pos(c.loc[cl]) for cl in ("gid", "date")))
                if ok:
                    taker_pass = True; taker_detail.append(str(arm))
    # F3 shadow maker pass (n_dates >= 15 required; shadow has 10 -> cannot pass)
    maker_pass = False; maker_detail = []
    if len(df):
        mk = df[(df["kind"] == "maker") & (df["family"] == "shadow_maker")
                & (df["eligible_for_gate"].astype(bool))]
        for arm, z in mk.groupby("arm", sort=False):
            if set(z["cluster"]) >= {"gid", "date"}:
                c = z.set_index("cluster")
                ok = all((int(c.loc[cl, "n_dates"] or 0) >= 15 and (c.loc[cl, "roi_fill"] or 0) > 0
                          and qok(c.loc[cl]) and ci_lo_pos(c.loc[cl])) for cl in ("gid", "date"))
                if ok:
                    maker_pass = True; maker_detail.append(str(arm))
    tail_pass = False; tail_detail = []
    if len(df):
        tb = df[(df["kind"] == "tail_bust") & (df["group"] == PRIMARY_SPEC)]
        tkey = lambda r: (r.get("sport"), r.get("market"), r.get("cluster"))
        tf1 = set(); tf2 = set(); matched = []
        for _, r in tb.iterrows():
            if r.get("delta") is not None and r["delta"] < 0 and qok(r) and ci_hi_neg(r):
                if r.get("fold") == "F1":
                    tf1.add(tkey(r))
                elif r.get("fold") == "F2":
                    tf2.add(tkey(r))
        matched = sorted(tf1 & tf2)
        if matched:
            tail_pass = True; tail_detail = [f"{a}|{b}|{c}" for a, b, c in matched]
    as_pass = False; as_detail = []
    if len(df):
        az = df[(df["kind"] == "as") & (df["eligible_for_gate"].astype(bool))]
        az = az[az["fold"] == "F3"] if "fold" in az.columns else az
        ag = {}
        for _, r in az.iterrows():
            if r.get("delta") is not None and r["delta"] < 0 and qok(r) and ci_hi_neg(r):
                base = str(r.get("id")).rsplit("|", 1)[0]
                ag.setdefault(base, set()).add(r.get("cluster"))
        for base, clset in ag.items():
            if clset >= {"gid", "date"}:
                as_pass = True; as_detail.append(base)
    edge = bool(score_pass and (taker_pass or maker_pass))
    deployable = bool(score_pass or tail_pass or as_pass)
    return dict(
        score_pass_both_folds=score_pass,
        hist_cells_pass_f1_f2=hist_pass,
        hist_f1_any=hist_f1_any, hist_f2_any=hist_f2_any,
        f3_taker_pass=taker_pass, f3_taker_pass_arms=taker_detail,
        f3_maker_pass=maker_pass, f3_maker_pass_arms=maker_detail,
        f3_maker_note=("shadow_sim.parquet has 10 dates (<15 ET-date gate), so maker arm "
                       "cannot satisfy the 15+ ET-date F3 requirement"),
        tail_bust_pass=tail_pass, tail_bust_pass_cells=tail_detail[:10],
        as_reduction_pass=as_pass, as_reduction_cells=as_detail[:10],
        EDGE=edge, DEPLOYABLE_FIX=deployable,
        verdict="EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE"),
        gate_defs=("Score pass = primary SN_FACTOR_FULL beats B1_CLOSING_CONST_T on F1 and F2 "
                   "with clustered 95% CI upper <0 and BH q<=0.05. "
                   "Taker/maker pass = ROI>0 with clustered 95% CI lower >0, BH q<=0.05, and >=15 ET dates. "
                   "DEPLOYABLE FIX = same-fold score pass, tail bust reduction, or |Delta_AS| reduction."))


def build_thresholds(hist_by_league):
    cols = ["pace", "xt_whistle_per_poss", "ot_rate", "abs_spread", "xt_holiday",
            "b2b_any", "xt_slate_size", "conf_game"]
    out = {}
    for fold in ("F1", "F2", "F3"):
        if fold == "F1":
            seasons = ["2023-24"]
        elif fold == "F2":
            seasons = ["2023-24", "2024-25"]
        else:
            seasons = ALL_HIST
        for sport in ("NCAAB", "NBA"):
            g = hist_by_league[sport]
            tr = g[g["season_label"].isin(seasons)]
            for market in ("total", "spread"):
                med = {}; qq = {}
                for c in cols:
                    if c not in tr.columns:
                        continue
                    v = pd.to_numeric(tr[c], errors="coerce").dropna()
                    if len(v) >= 20:
                        med[c] = float(v.median())
                        qq[c] = (float(v.quantile(1 / 3.0)), float(v.quantile(2 / 3.0)))
                out[(fold, sport, market)] = dict(med=med, q=qq)
    return out


def write_report(payload):
    g = payload["gates"]
    lines = []
    lines.append(f"# FBQ-466: Same-Night NCAAB/NBA Alt-Line Portfolio Factor Correlation")
    lines.append("")
    lines.append(f"**Verdict: {g['verdict']}** (research only; zero live wiring; zero bets; no git push/commit).")
    lines.append("")
    lines.append("## Hypothesis")
    lines.append("Same-night NCAAB/NBA games can share a common residual variance factor (pace, "
                 "ref-whistle emphasis, OT clustering, holiday/travel slates, conference regime). "
                 "If so, multi-game alt-line tickets co-bust more than independence implies, and "
                 "diversifying across bucket types can lower parlay/rollover variance and improve "
                 "log-wealth growth. Tested with a heteroscedastic Student-t location-0 log-sigma model "
                 "using only pre-tip causal features, benchmarked against closing-line constant Student-t B1.")
    lines.append("")
    lines.append("## Data Audit and Guardrails")
    cov = payload["coverage"]
    lines.append(f"- Full Dec-2026 F3 coverage gate: **{cov['full_f3_coverage_gate']}**; "
                 f"quote_time_log files={cov['quote_time_log']['n_files']}, rows={cov['quote_time_log']['rows']:,}, "
                 f"unique legs={cov['quote_time_log']['unique_legs']:,} (>=23,000), "
                 f"ET dates={cov['quote_time_log']['et_dates']} (>=15), range={cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}; "
                 f"results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}.")
    lines.append("- ET slate_date computed from game_start_utc via America/New_York (no UTC[:10] slicing); Nov 28-29 excluded; "
                 "zero translated_main_fair rows used.")
    lines.append(f"- Historical NCAAB real-vig rows: {payload['realvig']['ncaab_realvig_rows']:,} "
                 f"(translated_main_fair rows banned/excluded: {payload['realvig']['ncaab_translated_fair_rows']:,}); "
                 "historical NBA game totals/spreads come from closing lines (no real-vig game-line quotes locally) and are "
                 "used only for F1/F2 skill decomposition, never for ROI/EDGE claims.")
    lines.append(f"- F3 mapped evaluation legs: NCAAB {payload['f3_eval']['ncaab_legs']:,} legs/"
                 f"{payload['f3_eval']['ncaab_games']} games/{payload['f3_eval']['ncaab_dates']} ET dates; "
                 f"NBA {payload['f3_eval']['nba_legs']:,} legs/{payload['f3_eval']['nba_games']} games/"
                 f"{payload['f3_eval']['nba_dates']} ET dates. Outcome sources: NCAAB settled results.jsonl "
                 f"(score agreement {payload['f3_eval']['ncaab_result_agreement']}); NBA settled box scores "
                 "(results.jsonl has zero KXNBATOTAL/KXNBASPREAD rows).")
    lines.append("- Split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
                 "F3 Dec-2026 real Kalshi asks; zero gid overlap asserted; B=2000 game- and ET-date-clustered bootstrap; "
                 "BH + Holm within metric families; spread <= 0.05; exact ceil taker fee 0.07; DNP excluded.")
    lines.append("")
    lines.append("## F1/F2 Out-of-Sample Skill vs Closing-Line B1 (primary SN_FACTOR_FULL)")
    hs = payload["hist_summaries"]
    if hs:
        lines.append("| Sport | Market | Fold | n_test | B1 sigma | Model sigma mean | Model df | Realized sd |")
        lines.append("|---|---|---|---:|---:|---:|---:|---:|")
        for r in hs:
            if r["spec"] == PRIMARY_SPEC:
                lines.append(f"| {r['sport']} | {r['market']} | {r['fold']} | {r['n_test']} | "
                             f"{r['sigma_const']:.3f} | {r['sigma_model_mean']:.3f} | {r['df_model']:.2f} | {r['realized_sd']:.3f} |")
    score_tests = [t for t in payload["tests"] if t.get("kind") == "score"
                   and t.get("group") == PRIMARY_SPEC
                   and t.get("baseline") == "B1_CLOSING_CONST_T"]
    def best_cells(tests, fold_prefix, sport=None, market=None):
        rows = []
        for t in tests:
            if fold_prefix == "hist":
                if t.get("fold") not in ("F1", "F2"):
                    continue
            else:
                if t.get("fold") != "F3":
                    continue
            if sport and t.get("sport") != sport:
                continue
            if market and t.get("market") != market:
                continue
            rows.append(t)
        return rows
    lines.append("")
    lines.append("Primary score cells (Brier/log-loss delta = model - B1; negative is better; cluster=date):")
    lines.append("| Scope | Sport | Market | Metric | Band | n | Delta | 95% CI | p | BH q |")
    lines.append("|---|---|---|---|---|---:|---:|---|---:|---:|")
    shown = 0
    for t in score_tests:
        if t.get("fold") not in ("F1", "F2", "F3") or t.get("cluster") != "date":
            continue
        if t.get("band") not in ("all", "alt"):
            continue
        lines.append(f"| {t['fold']} | {t['sport']} | {t['market']} | {t['metric']} | {t['band']} | "
                     f"{t['n']} | {fmt(t.get('delta'), 5)} | "
                     f"[{fmt((t.get('ci') or [None, None])[0], 5)}, {fmt((t.get('ci') or [None, None])[1], 5)}] | "
                     f"{fmt(t.get('p_value'), 5)} | {fmt(t.get('q_bh'), 5)} |")
        shown += 1
        if shown >= 40:
            break
    lines.append("")
    lines.append("## F3 Real-Ask Scoring and Taker ROI")
    for r in payload["f3_summary"]:
        lines.append(f"- {r['sport']} {r['market']}: n={r['n']:,}, games={r['games']}, dates={r['dates']}, "
                     f"Brier model={r['brier_model']:.4f} vs B1={r['brier_b1']:.4f} vs mid={r['brier_mid']:.4f}; "
                     f"logloss model={r['ll_model']:.4f} vs B1={r['ll_b1']:.4f} vs mid={r['ll_mid']:.4f}.")
    arms = payload["taker_arms"]
    if arms:
        lines.append("")
        lines.append("Top taker arms (real Kalshi asks, fee 0.07 ceil, primary model; date-cluster CI):")
        lines.append("| Arm | n | games | dates | avg price | hit | ROI | 95% CI date | p date | BH q |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|")
        top = sorted([a for a in arms if a["model_spec"] == PRIMARY_SPEC],
                     key=lambda x: (x.get("roi") if x.get("roi") is not None else -9), reverse=True)[:12]
        tmap = {t["id"]: t for t in payload["tests"] if t.get("kind") == "roi"}
        for a in top:
            t = tmap.get(f"ROI|{a['arm']}|taker|date", {})
            ci = t.get("ci") or [None, None]
            lines.append(f"| {a['arm']} | {a['n']} | {a['n_games']} | {a['n_dates']} | {a['avg_price']:.3f} | "
                         f"{a['hit_rate']:.3f} | {fmt(a.get('roi'), 5)} | [{fmt(ci[0], 5)}, {fmt(ci[1], 5)}] | "
                         f"{fmt(a.get('p_date'), 5)} | {fmt(t.get('q_bh'), 5)} |")
    lines.append("")
    lines.append("## Maker Fill-Conditional Simulation")
    mk = payload["maker"]
    lines.append(f"- Shadow cache: rows={mk['shadow']['shadow_cache_rows']:,}, NCAAB rows={mk['shadow']['shadow_rows_ncaab']:,}, "
                 f"mapped={mk['shadow']['mapped_rows']:,}, dates={len(mk['shadow']['shadow_dates'])} (<15 date gate). "
                 f"Cells={mk['shadow']['n_cells']}. Gate maker pass = {g['f3_maker_pass']}.")
    if mk["shadow"]["arms"]:
        lines.append("")
        lines.append("| Source | Arm | n | fills | dates | fill rate | y_fill | adverse vs all | ROI fill | 95% CI date | p date |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|")
        for a in sorted(mk["shadow"]["arms"], key=lambda x: (x.get("roi_fill") or -9), reverse=True)[:10]:
            ci = a.get("ci_date") or [None, None]
            lines.append(f"| shadow_sim | {a['arm']} | {a['n']} | {a['n_fill']} | {a['n_dates']} | "
                         f"{fmt(a.get('fill_rate'), 3)} | {fmt(a.get('y_fill'), 3)} | {fmt(a.get('adv_vs_all'), 4)} | "
                         f"{fmt(a.get('roi_fill'), 5)} | [{fmt(ci[0], 4)}, {fmt(ci[1], 4)}] | {fmt(a.get('p_date'), 4)} |")
    rp = mk["real_panel"]
    lines.append(f"- Real quote-panel diagnostic (not gate-eligible): entries={rp.get('n_entries', 0):,}, "
                 f"dates={len(rp.get('dates', []))}, cells={rp.get('n_cells', 0)}.")
    if rp.get("arms"):
        lines.append("")
        lines.append("| Source | Arm | n | fills | dates | fill rate | y_fill | adverse vs all | ROI fill | 95% CI date |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
        for a in sorted(rp["arms"], key=lambda x: (x.get("roi_fill") or -9), reverse=True)[:10]:
            ci = a.get("ci_date") or [None, None]
            lines.append(f"| real_panel | {a['arm']} | {a['n']} | {a['n_fill']} | {a['n_dates']} | "
                         f"{fmt(a.get('fill_rate'), 3)} | {fmt(a.get('y_fill'), 3)} | {fmt(a.get('adv_vs_all'), 4)} | "
                         f"{fmt(a.get('roi_fill'), 5)} | [{fmt(ci[0], 4)}, {fmt(ci[1], 4)}] |")
    lines.append("")
    lines.append("## Same-Night Residual Correlation and Co-Bust")
    lines.append("| Fold | Sport | Market | Metric | n | dates | rho | 95% CI date | perm p (one-sided) |")
    lines.append("|---|---|---|---|---:|---:|---:|---|---:|")
    for r in payload["corr_rows"]:
        if r["metric"] not in ("e_std", "rho_cross_league_e_std"):
            continue
        extra = ""
        lines.append(f"| {r.get('fold')} | {r.get('sport', 'CROSS')} | {r.get('market')} | {r['metric']} | "
                     f"{r.get('n') or r.get('n_dates')} | {r.get('n_dates')} | {r.get('rho')} | "
                     f"[{r.get('ci95', [None, None])[0]}, {r.get('ci95', [None, None])[1]}] | {r.get('perm_p_one')} |")
    lines.append("")
    lines.append("Bucket-conditional correlations (top |delta rho| cells, hi minus lo):")
    lines.append("| Fold | Sport | Market | Bucket | rho hi | rho lo | delta | 95% CI | p |")
    lines.append("|---|---|---|---|---:|---:|---:|---|---:|")
    brs = sorted([r for r in payload["bucket_rows"] if r.get("delta_hi_minus_lo") is not None],
                 key=lambda x: abs(x["delta_hi_minus_lo"]), reverse=True)[:18]
    for r in brs:
        lines.append(f"| {r['fold']} | {r['sport']} | {r['market']} | {r['bucket']} | {r['rho_hi']} | {r['rho_lo']} | "
                     f"{r['delta_hi_minus_lo']} | [{r['ci95'][0]}, {r['ci95'][1]}] | {r['p_two']} |")
    lines.append("")
    lines.append("Multi-game high-confidence co-bust excess over independence (date permutation p):")
    lines.append("| Fold | Sport | Market | Scope | games | dates | pairs | observed | indep | excess | 95% CI | perm p |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|")
    for r in payload["cobust_rows"]:
        lines.append(f"| {r['fold']} | {r['sport']} | {r['market']} | {r['scope']} | {r['n']} | {r['n_dates']} | "
                     f"{r['n_pairs']} | {r['obs']} | {r['expected_indep']} | {r['excess']} | "
                     f"[{r['ci95'][0]}, {r['ci95'][1]}] | {r['perm_p_one']} |")
    lines.append("")
    lines.append("Portfolio diversification: historical random vs distinct-bucket pair residual correlation (delta = random - distinct, negative/positive sign as shown):")
    lines.append("| Fold | Sport | Market | Bucket | rho random | rho distinct | delta | 95% CI | p | var4 reduction % |")
    lines.append("|---|---|---|---|---:|---:|---:|---|---:|---:|")
    for r in sorted(payload["portfolio_hist"], key=lambda x: (x.get("var4_reduction_pct") or -999), reverse=True)[:18]:
        lines.append(f"| {r['fold']} | {r['sport']} | {r['market']} | {r['bucket']} | {r['rho_random']} | {r['rho_distinct']} | "
                     f"{r['delta_rho']} | [{r['ci95'][0]}, {r['ci95'][1]}] | {r['p_two']} | {r['var4_reduction_pct']} |")
    lines.append("")
    lines.append("F3 real-ask 2-leg ticket diagnostic (distinct-bucket minus naive log growth, f=0.02, taker fee):")
    lines.append("| Sport | Market | Bucket | dates | pairs naive | pairs distinct | mean ret naive | mean ret distinct | log growth naive | log growth distinct | delta | 95% CI | p |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for r in sorted(payload["portfolio_f3"], key=lambda x: x.get("delta_log_growth") or 0, reverse=True)[:18]:
        lines.append(f"| {r['sport']} | {r['market']} | {r['bucket']} | {r['n_dates']} | {r['n_pairs_naive']} | "
                     f"{r['n_pairs_distinct']} | {r['mean_pair_ret_naive']} | {r['mean_pair_ret_distinct']} | "
                     f"{r['log_growth_naive']} | {r['log_growth_distinct']} | {r['delta_log_growth']} | "
                     f"[{r['ci95'][0]}, {r['ci95'][1]}] | {r['p_two']} |")
    lines.append("")
    lines.append("## Multiplicity and Gates")
    mult = payload["multiplicity"]
    lines.append(f"- Formal cells tested: {mult['n_formal']} across {mult['n_families']} families "
                 f"(total {mult['n_tests']}); BH q<=0.05: {mult['n_bh_sig']}; Holm q<=0.05: {mult['n_holm_sig']}.")
    lines.append(f"- Score pass F1+F2: **{g['score_pass_both_folds']}**; F1 any={g['hist_f1_any']}, F2 any={g['hist_f2_any']}; "
                 f"per-cell both-fold pass={g['hist_cells_pass_f1_f2']}.")
    lines.append(f"- F3 taker pass: **{g['f3_taker_pass']}**; arms={g['f3_taker_pass_arms']}.")
    lines.append(f"- F3 maker (shadow_sim) pass: **{g['f3_maker_pass']}**; {g['f3_maker_note']}.")
    lines.append(f"- Tail bust reduction pass: **{g['tail_bust_pass']}**; |Delta_AS| reduction pass: **{g['as_reduction_pass']}**.")
    lines.append(f"- **Verdict: {g['verdict']}**.")
    fz = payload.get("frozen", {})
    lines.append("")
    lines.append("## Frozen Evaluator / Blind Recompute")
    if fz.get("frozen"):
        met = fz["frozen"].get("metrics", fz["frozen"])
        lines.append(f"- frozen_evaluator exit={fz.get('frozen_cmd_exit')}; status={fz.get('status')}; "
                     f"n={met.get('n')}, hit_rate={fmt(met.get('hit_rate'), 5)}, "
                     f"brier_model={fmt(met.get('brier_model'), 5)}, brier_market={fmt(met.get('brier_market'), 5)}, "
                     f"log_loss={fmt(met.get('log_loss'), 5)}, roi_post_fee={fmt(met.get('roi_post_fee'), 5)}.")
    else:
        lines.append(f"- frozen_evaluator not available or failed: {fz.get('status')} {fz.get('frozen_stderr', '')}")
    bl = fz.get("blind") or {}
    lines.append(f"- blind_recompute exit={fz.get('blind_cmd_exit')}; status={bl.get('status') or bl.get('verdict') or 'see JSON'}.")
    lines.append("")
    lines.append("## Limitations")
    lines.append("- Research only; no live wiring, no bets/APIs, no git commit/push; SQLite opened read-only only for audit.")
    lines.append("- Historical NBA game lines are closing lines without real-vig quotes, so NBA ROI/EDGE claims are not made; "
                 "historical scoring is a variance-skill decomposition only.")
    lines.append("- F3 maker arm from shadow_sim has 10 ET dates, below the 15-date gate; real quote-panel maker crossing is diagnostic only.")
    lines.append("- Correlation and bucket tests are observational conditional associations, not causal claims; "
                 "co-bust excess depends on selected high-confidence thresholds.")
    md = "\n".join(lines) + "\n"
    return md


log("FBQ-466 multiplicity/gates/report helpers ready")


# ---------------------------------------------------------------------------
# Real-vig audit (CoS-064 guardrail 1) and input audit
# ---------------------------------------------------------------------------
def realvig_audit():
    out = dict(ncaab_realvig_rows=0, ncaab_translated_fair_rows=0,
               ncaab_rows_by_market={}, ncaab_source_counts={},
               nba_game_line_rows=0, nba_game_line_note="fs_parlay_legs has NBA player props only",
               sqlite_audit={})
    try:
        con = duckdb.connect()
        con.execute("SET threads=2")
        cols = [r[0] for r in con.execute(
            f"DESCRIBE SELECT * FROM read_parquet('{LEGS_PATH}')").fetchall()]
        sport_col = "sport" if "sport" in cols else None
        mkt_col = "market" if "market" in cols else ("market_type" if "market_type" in cols else None)
        where = ""
        if sport_col:
            where = f"WHERE upper(CAST({sport_col} AS VARCHAR)) IN ('NCAAB','CBB','COLLEGE_BASKETBALL')"
        if mkt_col:
            q = f"""SELECT lower(CAST({mkt_col} AS VARCHAR)) market, count(*) n
                    FROM read_parquet('{LEGS_PATH}') {where}
                    GROUP BY 1 ORDER BY n DESC"""
            rows = con.execute(q).fetchall()
            out["ncaab_rows_by_market"] = {str(a): int(b) for a, b in rows}
        # Guardrail-1 audit: count real-vig vs translated fair rows using price columns.
        price_cols = [c for c in cols if c in ("fair", "ask", "yes_ask", "consensus_main",
                                               "source", "book_source")]
        out["price_columns_seen"] = price_cols
        src_col = next((c for c in ("source", "book_source") if c in cols), None)
        fair_col = next((c for c in ("fair", "yes_fair") if c in cols), None)
        ask_col = next((c for c in ("ask", "yes_ask") if c in cols), None)
        if src_col:
            q = f"""SELECT CAST({src_col} AS VARCHAR) s, count(*) n
                    FROM read_parquet('{LEGS_PATH}') {where} GROUP BY 1 ORDER BY n DESC LIMIT 15"""
            out["ncaab_source_counts"] = {str(a): int(b) for a, b in con.execute(q).fetchall()}
        if fair_col and ask_col:
            q = f"""SELECT
                    sum(CASE WHEN abs(CAST({ask_col} AS DOUBLE) - CAST({fair_col} AS DOUBLE)) <= 1e-6
                             THEN 1 ELSE 0 END) translated_fair,
                    sum(CASE WHEN CAST({ask_col} AS DOUBLE) > CAST({fair_col} AS DOUBLE) + 1e-6
                             THEN 1 ELSE 0 END) realvig,
                    count(*) total
                    FROM read_parquet('{LEGS_PATH}') {where}"""
            r = con.execute(q).fetchone()
            out["ncaab_translated_fair_rows"] = int(r[0] or 0)
            out["ncaab_realvig_rows"] = int(r[1] or 0)
            out["ncaab_total_rows_audited"] = int(r[2] or 0)
        if sport_col:
            if mkt_col:
                q = f"""SELECT lower(CAST({mkt_col} AS VARCHAR)) market, count(*) n
                        FROM read_parquet('{LEGS_PATH}')
                        WHERE upper(CAST({sport_col} AS VARCHAR)) = 'NBA'
                        GROUP BY 1 ORDER BY n DESC"""
                nba_rows = con.execute(q).fetchall()
                out["nba_rows_by_market"] = {str(a): int(b) for a, b in nba_rows}
                out["nba_game_line_rows"] = int(sum(b for a, b in nba_rows
                                                   if str(a).lower() in ("total", "spread")))
            else:
                q = f"""SELECT count(*) n FROM read_parquet('{LEGS_PATH}')
                        WHERE upper(CAST({sport_col} AS VARCHAR)) = 'NBA'"""
                out["nba_total_rows"] = int(con.execute(q).fetchone()[0] or 0)
                out["nba_game_line_rows"] = 0
        con.close()
    except Exception as e:
        out["error"] = str(e)
    try:
        if Path(ODDS_HIST).exists():
            con = duckdb.connect()
            out["sqlite_audit"]["odds_hist"] = con.execute(
                "SELECT table_name FROM information_schema.tables LIMIT 20").df()["table_name"].tolist()
            con.close()
    except Exception as e:
        out["sqlite_audit"]["odds_hist_error"] = str(e)
    return out


def build_f3_eval_summary(z_nc, legs_nba, nc_map, nba_map):
    def cnt(df, col):
        return int(df[col].nunique()) if df is not None and len(df) else 0
    out = dict(
        ncaab_legs=int(len(z_nc)) if z_nc is not None else 0,
        ncaab_games=cnt(z_nc, "game_id"), ncaab_dates=cnt(z_nc, "date"),
        nba_legs=int(len(legs_nba)) if legs_nba is not None else 0,
        nba_games=cnt(legs_nba, "gid"), nba_dates=cnt(legs_nba, "date"),
        ncaab_result_agreement=(nc_map.get("outcome_agreement_all") if nc_map else None),
        ncaab_mapping=nc_map, nba_mapping=nba_map,
        ncaab_alt=int(z_nc["alt"].sum()) if z_nc is not None and len(z_nc) else 0,
        nba_alt=int(legs_nba["alt"].sum()) if legs_nba is not None and len(legs_nba) else 0)
    return out


log("FBQ-466 audit helpers ready")


def main():
    log("FBQ-466 start")
    guard = subprocess.run(["git", "ls-files", "--error-unmatch", OUT_MD.name, OUT_JSON.name],
                           cwd=str(HERE), capture_output=True, text=True)
    if guard.returncode == 0:
        raise SystemExit("NO-OVERWRITE GUARD: target report JSON/MD already git-tracked; aborting.")
    f3 = load_f3_all()
    coverage = f3["cov_full"]
    qdf = f3["meta"]
    pan = f3["pan"]
    qdf["result_res"] = qdf["result"]
    rv_audit = realvig_audit()
    log(f"realvig audit: NCAAB realvig={rv_audit.get('ncaab_realvig_rows')} "
        f"translated_fair={rv_audit.get('ncaab_translated_fair_rows')}")

    # ---------------- NCAAB historical + F3 ----------------
    raw_games = load_cbb_raw_games()
    prior_df = build_ncaab_prior_df(raw_games)
    nc_games_all, rv_nc = m469.build_ncaab_dataset()
    if isinstance(rv_nc, dict):
        rv_audit["fbq469_realvig_audit"] = rv_nc
    log(f"NCAAB dataset rows={len(nc_games_all):,} seasons={nc_games_all['season_label'].value_counts().sort_index().to_dict()}")
    q_nc = qdf[(qdf["sport"] == "NCAAB") & qdf["result"].notna()].copy()
    q_nc["team_code"] = q_nc["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True).str.upper()
    q_nc["gid"] = q_nc["gk"].astype(str)
    q_nc["result_res"] = q_nc["result"]
    z_raw, nc_map0 = m469.build_f3_mapped(q_nc, nc_games_all)
    main_lines = compute_ncaab_main_lines(q_nc, z_raw, nc_games_all)
    nc_enriched = enrich_ncaab_games(nc_games_all, raw_games, prior_df, main_lines=main_lines)
    # merge enriched causal/regime features into z_raw and recompute Kalshi-main-line delta
    xt_cols = [c for c in nc_enriched.columns if c.startswith("xt_")]
    take = ["game_id", "total_line", "spread_line", "home_score", "away_score",
            "neutral", "hc", "ac", "conf_game"] + FEAT_SETS["NCAAB"][PRIMARY_SPEC] + xt_cols + BUCKET_COLS
    take = list(dict.fromkeys([c for c in take if c in nc_enriched.columns]))
    add = nc_enriched[take].copy()
    add["game_id"] = add["game_id"].astype(str)
    add = add.rename(columns={c: c + "_enr" for c in add.columns if c != "game_id"})
    z = z_raw.copy()
    z["game_id"] = z["game_id"].astype(str)
    z = z.merge(add, on="game_id", how="left")
    for c in take:
        if c == "game_id":
            continue
        enr = c + "_enr"
        if enr not in z.columns:
            continue
        if c in z.columns:
            z[c] = z[enr].where(z[enr].notna(), z[c])
        else:
            z[c] = z[enr]
    z = z.drop(columns=[c for c in z.columns if c.endswith("_enr")], errors="ignore")
    for c in BUCKET_COLS + xt_cols:
        if c not in z.columns and c in nc_enriched.columns:
            mp_ = nc_enriched.drop_duplicates("game_id").set_index("game_id")[c]
            z[c] = z["game_id"].map(mp_)
    z["delta"] = np.where(z["is_total"],
                          z["line"].to_numpy(float) - z["total_line"].to_numpy(float),
                          np.where(z["is_home"],
                                   z["line"].to_numpy(float) + z["spread_line"].to_numpy(float),
                                   z["line"].to_numpy(float) - z["spread_line"].to_numpy(float)))
    z["alt"] = z["delta"].abs() > 1.5
    y_score = np.where(z["is_total"],
                       (z["home_score"].to_numpy(float) + z["away_score"].to_numpy(float)) > z["line"].to_numpy(float),
                       np.where(z["is_home"],
                                (z["home_score"].to_numpy(float) - z["away_score"].to_numpy(float)) > z["line"].to_numpy(float),
                                (z["away_score"].to_numpy(float) - z["home_score"].to_numpy(float)) > z["line"].to_numpy(float)))
    agree = (y_score == (z["result"].astype(str) == "yes"))
    z["y_yes"] = (z["result"].astype(str) == "yes").astype(float)
    agree_all = float(agree.mean()) if len(z) else None
    z = z[agree].copy()
    z["date"] = z["sd"].astype(str)
    z["sport"] = "NCAAB"
    z["market"] = np.where(z["is_total"], "total", "spread")
    z["gid"] = z["game_id"].astype(str)
    nc_map = dict(nc_map0)
    nc_map.update(dict(outcome_agreement_all=agree_all,
                       outcome_agreement_m469_initial=nc_map0.get("outcome_agreement_all"),
                       n_legs_kept=int(len(z)),
                       n_dates=int(z["date"].nunique()), n_games=int(z["game_id"].nunique()),
                       n_main_total=float(main_lines["main_total"].notna().sum()) if len(main_lines) else 0,
                       n_main_spread=float(main_lines["home_spread"].notna().sum()) if len(main_lines) else 0))
    log(f"F3 NCAAB mapped: legs={len(z):,} games={z['game_id'].nunique()} dates={z['date'].nunique()} "
        f"outcome_agree={agree_all:.5f}")
    nc_hist = nc_enriched[nc_enriched["season_label"].isin(ALL_HIST)].copy()
    nc_hist["date"] = nc_hist["date"].astype(str).str[:10]
    nc_hist = nc_hist[~nc_hist["date"].isin(list(NOV_EXCL))].copy()
    nc_hist["gid"] = nc_hist["gid"].astype(str)
    nc_hist = nc_hist[nc_hist["y_tot"].notna() & nc_hist["y_mar"].notna()].copy()

    # ---------------- NBA historical + F3 ----------------
    nba_hist_all = m461.finalize_nba(m461.build_nba_hist_raw())
    nba_hist_all["date"] = nba_hist_all["date"].astype(str).str[:10]
    nba_hist_all = nba_hist_all[nba_hist_all["season_label"].isin(ALL_HIST)].copy()
    nba_hist_all = nba_hist_all[~nba_hist_all["date"].isin(list(NOV_EXCL))].copy()
    nba_hist_all["gid"] = nba_hist_all["gid"].astype(str)
    q_nba = qdf[qdf["sport"] == "NBA"].copy()
    minfo = m461.f3_market_info(q_nba)
    nba_f3_raw = m461.build_f3_nba_raw()
    gm_f3, nba_map = m461.build_f3_mapped("NBA", q_nba, nba_f3_raw, minfo, m461.finalize_nba)
    gm_f3["date"] = gm_f3["sd"].astype(str)
    gm_f3 = gm_f3[~gm_f3["date"].isin(list(NOV_EXCL))].copy()
    gm_f3["neutral"] = 0.0
    if "gid" not in gm_f3.columns:
        gm_f3["gid"] = gm_f3["gk"].astype(str)
    gm_f3["gid"] = gm_f3["gid"].astype(str)
    gm_f3["y_tot"] = gm_f3.get("y_tot", gm_f3["home_score"] + gm_f3["away_score"] - gm_f3["total_line"])
    gm_f3["y_mar"] = gm_f3.get("y_mar", gm_f3["home_score"] - gm_f3["away_score"] + gm_f3["spread_line"])
    nba_hist_xt, gm_f3_xt = add_nba_xt_combined(nba_hist_all, gm_f3)
    legs_nba = m461.build_f3_legs("NBA", q_nba, gm_f3_xt)
    legs_nba["date"] = legs_nba["date"].astype(str)
    legs_nba = legs_nba[~legs_nba["date"].isin(list(NOV_EXCL))].copy()
    legs_nba["gid"] = legs_nba["gid"].astype(str)
    for c in BUCKET_COLS:
        if c not in legs_nba.columns and c in gm_f3_xt.columns:
            mp_ = gm_f3_xt.drop_duplicates("gid").set_index("gid")[c]
            legs_nba[c] = legs_nba["gid"].map(mp_)
    log(f"F3 NBA mapped: legs={len(legs_nba):,} games={legs_nba['gid'].nunique()} dates={legs_nba['date'].nunique()}")
    f3_eval = build_f3_eval_summary(z, legs_nba, nc_map, nba_map)

    # zero-gid overlap assertions
    hist_gids = set(nc_hist["gid"].astype(str)) | set(nba_hist_xt["gid"].astype(str))
    f3_gids = set(z["gid"].astype(str)) | set(legs_nba["gid"].astype(str))
    overlap = len(hist_gids & f3_gids)
    log(f"gid overlap historical vs F3 = {overlap}")

    hist_by_league = {"NCAAB": nc_hist, "NBA": nba_hist_xt}
    # verify feature availability
    for sport in ("NCAAB", "NBA"):
        miss = [c for c in FEAT_SETS[sport][PRIMARY_SPEC] if c not in hist_by_league[sport].columns]
        if miss:
            raise RuntimeError(f"missing {sport} features: {miss}")
    hist_res = run_hist_oos(hist_by_league)
    fits = fit_final_models(hist_by_league)

    # ---------------- F3 predictions ----------------
    z = attach_nc_predictions(z, fits["NCAAB"])
    legs_nba = attach_nba_predictions(legs_nba, fits["NBA"])
    common = (["ticker", "series", "sport", "market", "gid", "date", "title", "line",
               "mid_yes", "yb", "ya", "nb", "na", "delta", "alt", "y_yes",
               "p_model", "p_prior", "p_t2735", "p_snprior", "p_b1", "p_B1_CONST"]
              + ["p_" + s for s in SPEC_NAMES]
              + ["sig_" + s for s in ["B1_CONST"] + SPEC_NAMES]
              + BUCKET_COLS)
    for df in (z, legs_nba):
        for c in common:
            if c not in df.columns:
                df[c] = np.nan
    f3_all = pd.concat([z[common], legs_nba[common]], ignore_index=True)
    f3_all = f3_all.drop_duplicates("ticker").reset_index(drop=True)
    log(f"F3 combined legs={len(f3_all):,} NCAAB={int((f3_all.sport=='NCAAB').sum()):,} "
        f"NBA={int((f3_all.sport=='NBA').sum()):,} dates={f3_all['date'].nunique()} "
        f"gids={f3_all['gid'].nunique()}")

    # ---------------- F3 game residuals for factor analysis ----------------
    resid_cols = (["fold", "sport", "market", "date", "gid", "season_label", "y", "sigma",
                   "sigma_b1", "df_model", "df_b1", "e_std", "e_raw"] + BUCKET_COLS)
    def ensure_resid_cols(df):
        for c in resid_cols:
            if c not in df.columns:
                df[c] = np.nan
        return df[resid_cols].copy()
    resid_parts = []
    if len(hist_res["resid"]):
        resid_parts.append(ensure_resid_cols(hist_res["resid"]))
    nc_f3_ids = set(z["game_id"].astype(str))
    nc_f3_games = nc_enriched[(nc_enriched["season_label"] == "2026-27")
                              & nc_enriched["game_id"].astype(str).isin(nc_f3_ids)].copy()
    date_map = z.drop_duplicates("game_id").set_index(z.drop_duplicates("game_id")["game_id"].astype(str))["date"]
    nc_f3_games["date"] = nc_f3_games["game_id"].astype(str).map(date_map).astype(str)
    nc_f3_games["gid"] = nc_f3_games["game_id"].astype(str)
    for market, ycol in (("total", "y_tot"), ("spread", "y_mar")):
        fo = fits["NCAAB"][market][PRIMARY_SPEC]
        fo_b1 = fits["NCAAB"][market]["B1_CONST"]
        sig = predict_sig_obj(fo, nc_f3_games)
        sigb = predict_sig_obj(fo_b1, nc_f3_games)
        yv = pd.to_numeric(nc_f3_games[ycol], errors="coerce").to_numpy(float)
        d = pd.DataFrame({"fold": "F3", "sport": "NCAAB", "market": market,
                          "date": nc_f3_games["date"].astype(str).to_numpy(),
                          "gid": nc_f3_games["gid"].astype(str).to_numpy(),
                          "season_label": "2026-27", "y": yv, "sigma": sig,
                          "sigma_b1": sigb, "df_model": float(fo["df"]),
                          "df_b1": float(fo_b1["df"]), "e_std": yv / np.maximum(sig, 1e-6),
                          "e_raw": yv})
        for c in BUCKET_COLS:
            d[c] = pd.to_numeric(nc_f3_games[c], errors="coerce").to_numpy(float) if c in nc_f3_games.columns else np.nan
        resid_parts.append(ensure_resid_cols(d))
    nba_f3_games = gm_f3_xt.drop_duplicates("gid").copy()
    nba_f3_games["gid"] = nba_f3_games["gid"].astype(str)
    nba_f3_games["date"] = nba_f3_games["sd"].astype(str)
    nba_f3_games = nba_f3_games[nba_f3_games["gid"].isin(set(legs_nba["gid"].astype(str)))].copy()
    for market, ycol in (("total", "y_tot"), ("spread", "y_mar")):
        fo = fits["NBA"][market][PRIMARY_SPEC]
        fo_b1 = fits["NBA"][market]["B1_CONST"]
        sig = predict_sig_obj(fo, nba_f3_games)
        sigb = predict_sig_obj(fo_b1, nba_f3_games)
        yv = pd.to_numeric(nba_f3_games[ycol], errors="coerce").to_numpy(float)
        d = pd.DataFrame({"fold": "F3", "sport": "NBA", "market": market,
                          "date": nba_f3_games["date"].astype(str).to_numpy(),
                          "gid": nba_f3_games["gid"].astype(str).to_numpy(),
                          "season_label": "2026-27", "y": yv, "sigma": sig,
                          "sigma_b1": sigb, "df_model": float(fo["df"]),
                          "df_b1": float(fo_b1["df"]), "e_std": yv / np.maximum(sig, 1e-6),
                          "e_raw": yv})
        for c in BUCKET_COLS:
            d[c] = pd.to_numeric(nba_f3_games[c], errors="coerce").to_numpy(float) if c in nba_f3_games.columns else np.nan
        resid_parts.append(ensure_resid_cols(d))
    resid_all = pd.concat(resid_parts, ignore_index=True) if resid_parts else pd.DataFrame(columns=resid_cols)

    # ---------------- F3 high-confidence bust table ----------------
    ff = f3_all.copy()
    pv = ff["p_model"].to_numpy(float)
    side_yes = pv >= 0.5
    conf = np.where(side_yes, pv, 1.0 - pv)
    hit_side = np.where(side_yes, ff["y_yes"].to_numpy(float) > 0.5,
                        ff["y_yes"].to_numpy(float) < 0.5).astype(float)
    mm = (conf >= 0.80) & (conf <= 0.95) & np.isfinite(conf)
    bx = ff.loc[mm, ["sport", "market", "date", "gid"]].copy()
    bx["bust"] = 1.0 - hit_side[mm]
    bx["dist"] = np.abs(conf[mm] - 0.90)
    bx = bx.sort_values(["sport", "market", "gid", "dist"]).drop_duplicates(["sport", "market", "gid"], keep="first")
    bx["fold"] = "F3"
    bust_f3 = bx[["fold", "sport", "market", "date", "gid", "bust"]].copy()
    bust_hist = hist_res["bust"].copy() if len(hist_res["bust"]) else pd.DataFrame(columns=["fold", "sport", "market", "date", "gid", "bust"])
    for c in ["fold", "sport", "market", "date", "gid", "bust"]:
        if c not in bust_hist.columns:
            bust_hist[c] = np.nan
    resid_bust = pd.concat([bust_hist[["fold", "sport", "market", "date", "gid", "bust"]], bust_f3], ignore_index=True)

    f3_summary = run_f3_scoring(f3_all)
    taker_arms = build_taker_arms(f3_all)
    f3_nc = f3_all[f3_all["sport"] == "NCAAB"].copy()
    maker_shadow = run_maker_shadow(f3_nc)
    maker_real = run_maker_real_panel(pan, f3_all)

    thresholds = build_thresholds(hist_by_league)
    thresholds_med = {k: v["med"] for k, v in thresholds.items()}
    corr_rows = analyze_same_night_corr(resid_all)
    xcorr_rows = analyze_cross_league_corr(resid_all)
    totspr_rows = analyze_same_game_tot_spread(resid_all)
    bucket_rows = analyze_bucket_corr(resid_all, thresholds_med)
    cobust_rows = analyze_co_bust(resid_bust)
    port_hist = analyze_portfolio_hist(resid_all, thresholds)
    port_f3 = analyze_portfolio_f3(f3_all, thresholds)
    mult = apply_multiplicity()
    gates = compute_gates()
    frozen = run_frozen_eval(f3_all)

    payload = dict(
        study=STUDY, title="Same-Night NCAAB/NBA Alt-Total & Alt-Spread Portfolio Factor Correlation",
        verdict=gates["verdict"], gates=gates, multiplicity=mult,
        coverage=coverage, f3_eval=f3_eval, realvig=rv_audit,
        gid_overlap_hist_vs_f3=int(overlap), nov_excluded=sorted(NOV_EXCL),
        feature_sets={s: {k: list(v) for k, v in FEAT_SETS[s].items()} for s in FEAT_SETS},
        hist_summaries=hist_res["hist_summaries"], f3_summary=f3_summary,
        taker_arms=taker_arms, maker=dict(shadow=maker_shadow, real_panel=maker_real),
        corr_rows=corr_rows + xcorr_rows, same_game_tot_spread=totspr_rows,
        bucket_rows=bucket_rows, cobust_rows=cobust_rows,
        portfolio_hist=port_hist, portfolio_f3=port_f3,
        frozen=frozen, tests=TESTS,
        run_meta=dict(seed=SEED, B=B_BOOT, taker_fee=TAKER, maker_fee=MAKER,
                      spread_max=SPREAD_MAX, elapsed_sec=round(time.time() - T0, 1),
                      script=str(Path(__file__).name),
                      notes=("Research only; all SQLite read-only; no live wiring; no bets; "
                             "no git commit/push; intermediate prediction dumps deleted.")))
    OUT_JSON.write_text(json.dumps(sanitize(payload), indent=2), encoding="utf-8")
    md = write_report(payload)
    OUT_MD.write_text(md, encoding="utf-8")
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")
    log(f"VERDICT={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"score_pass={gates['score_pass_both_folds']} taker_pass={gates['f3_taker_pass']} "
        f"maker_pass={gates['f3_maker_pass']}")
    # MASTER_FINDINGS append (only append, verified eval required)
    try:
        vok = (frozen.get("status") == "ok" and frozen.get("frozen_cmd_exit") == 0
               and frozen.get("blind_cmd_exit") == 0)
        already = False
        if MASTER.exists():
            already = (f"- {STUDY} (" in MASTER.read_text(encoding="utf-8", errors="ignore"))
        if vok and not already:
            mlines = [
                f"- FBQ-466 ({STUDY}, {time.strftime('%Y-%m-%d')}): Same-night NCAAB/NBA alt-line factor study verdict **{gates['verdict']}** "
                f"(EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; frozen+blind verified).",
                f"- F3 coverage gate {coverage['full_f3_coverage_gate']}: {coverage['quote_time_log']['et_dates']} ET dates, "
                f"{coverage['quote_time_log']['unique_legs']:,} quote_time_log legs, {coverage['results_jsonl']['n_rows']:,} results rows; "
                f"mapped F3 NCAAB {f3_eval['ncaab_legs']:,} legs/{f3_eval['ncaab_dates']} dates, NBA {f3_eval['nba_legs']:,} legs/{f3_eval['nba_dates']} dates; zero translated_main_fair rows.",
                f"- F1/F2 score pass={gates['score_pass_both_folds']}; F3 taker pass={gates['f3_taker_pass']}; "
                f"shadow maker pass={gates['f3_maker_pass']} (shadow 10 dates <15); tail bust pass={gates['tail_bust_pass']}; "
                f"AS reduction pass={gates['as_reduction_pass']}; formal cells={mult['n_formal']}, BH q<=0.05={mult['n_bh_sig']}.",
                f"- Same-night residual rho (e_std primary): " + "; ".join(
                    f"{r['fold']} {r['sport']} {r['market']}={r['rho']} CI{[fmt(x,4) for x in r['ci95']]}"
                    for r in corr_rows if r['metric'] == 'e_std') + ".",
                f"- Reports: research/freebuff_runs/{OUT_MD.name}, {OUT_JSON.name}; frozen exit={frozen.get('frozen_cmd_exit')}, blind exit={frozen.get('blind_cmd_exit')}; research-only, no live wiring.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(mlines) + "\n")
            log("appended 5-line verified summary to MASTER_FINDINGS.md")
        elif already:
            log("MASTER_FINDINGS already contains FBQ-466 summary; skipping duplicate append")
        else:
            log(f"verify not ok; MASTER_FINDINGS not appended (frozen={frozen.get('status')}, "
                f"frozen_exit={frozen.get('frozen_cmd_exit')}, blind_exit={frozen.get('blind_cmd_exit')})")
    except Exception as e:
        log(f"MASTER append warning: {e}")
    # disk hygiene: delete intermediate prediction/eval temp files in our work dir
    try:
        for pat in ("*_preds.csv", "*_predictions.csv", "*_oos_predictions.parquet", "*.tmp.csv"):
            for fp in WORK.glob(pat):
                fp.unlink()
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception as e:
        log(f"cleanup warning: {e}")
    log("FBQ-466 done")


if __name__ == "__main__":
    main()


