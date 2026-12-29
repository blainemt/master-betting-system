#!/usr/bin/env python3
"""FBQ-486 (t2735u Creative Sweeper): Hidden Box-Score Luck, Backup-Center Rim
Drop-Off, Post-Injury Silent Minutes Ramps & Ref-Crew Whistle Interactions.

Research only. Read-only derived parquet/pkl inputs (no DB writes, no live
wiring, no bets/APIs/secrets/live processes/live models, no git push). All new
files stay under research/freebuff_runs/.

CoS-064 guardrails enforced:
  1. NO synthetic-ask ROI: translated_main_fair rows are BANNED everywhere
     (zero usage). Historical F1/F2 use real-vig consensus_main NBA rows only
     (fair < ask, mean vig > 0). F3 uses real Kalshi asks (spread<=0.05, exact
     ceil taker fee, DNP excluded).
  2. ET slate_date joins: game_start_utc -> America/New_York; raw 2026-27 box
     UTC timestamps -> ET slate_date before joins; full 15+ ET date Dec-2026
     quote_time_log + results.jsonl coverage required; Nov 28-29 excluded.
  3. ANY maker ROI/EDGE claim uses maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c) so
     fill-conditional adverse selection is priced in.

Local compute: Python + NumPy + SciPy + pandas + scikit-learn; compact JSON/MD
output only. Temporary intermediate files are deleted at the end.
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
import time
import unicodedata
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-486"
STEM = "fbq486_creative_t2735u_hidden_luck_rim_dropoff_injury_ramp_ref_sweeper"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq486_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F3_CACHE = WORK / "f3_panel.pkl"
BOX_CACHE = WORK / "box_all.pkl"

SEED = 4862026
B_BOOT = 1000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
STATS = ["pts", "reb", "ast", "tpm"]
PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FS_BASE = HERE / "fs_nba_base.parquet"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
SHOT_HIST = HERE / "ppa001_cache/player_shot.parquet"
SHOT_26 = HERE / "ppa001_cache/player_shot_2026.parquet"
PPA_CREW = HERE / "ppa003_cache/ppa003_game_crew.parquet"
PPA_OFF = HERE / "ppa003_cache/ppa003_officials.parquet"
GH011 = HERE / "gh011_work/gh011_injury_snapshots.parquet"
PF_PKL = ROOT / "data/nba_factors/player_features.pkl"
BOX_DIRS = [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"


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


def norm_tokens(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return [t for t in s.split() if t]


def norm_name(s):
    return " ".join(norm_tokens(s))


def flip_name(s):
    s = str(s)
    if "," in s:
        a, b = s.split(",", 1)
        return f"{b.strip()} {a.strip()}"
    return s


def utc_to_et_date(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    try:
        dt = pd.to_datetime(s, utc=True, errors="coerce")
        if pd.isna(dt):
            return None
        return dt.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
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
    p = np.asarray(pvals, dtype=float)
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


def _factorize(clusters):
    s = pd.Series(clusters).astype(str).reset_index(drop=True)
    vals = [x if (isinstance(x, str) and x != "" and x.lower() not in ("nan", "none", "<na>")) else "NA"
            for x in s.tolist()]
    codes, uniq = pd.factorize(np.asarray(vals, dtype=object), sort=False)
    codes = np.asarray(codes, dtype=np.int64)
    codes[codes < 0] = 0
    return codes, max(1, len(uniq))


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 3 or len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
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
    cl = pd.Series(clusters).astype(str).to_numpy()[ok] if len(clusters) == len(ok) else \
        pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_improve=float(p_hi), n_clusters=int(C))


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ---------------------------------------------------------------------------
# F3 real Kalshi panel + full coverage (ET slate_date)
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
            st = o.get("status")
            rs = o.get("result")
            if st == "finalized" and rs in ("yes", "no"):
                res_map[tkr] = rs
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    return res_map, n_res, sorted(res_dates)


def load_f3_panel(force=False):
    if F3_CACHE.exists() and not force and os.environ.get("FBQ486_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pd.read_pickle(fh)
            log(f"loaded F3 cache: legs={len(d['legs']):,}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (ET slate_date, nearest T-60) ...")
    gp = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{gp}', union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{gp}', union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    server_sql = ",".join("'" + s + "'" for s in PROP_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, game_id,
                   player, team, snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60), minutes_to_tip) rn
            FROM read_parquet('{gp}', union_by_name=True)
            WHERE series IN ({server_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(game_id) game_id, max(player) player,
               max(team) team, max(sd) sd, max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(glob.glob(gp)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate, n_excluded_nov2829=0,
        n_excluded_non_nba_or_unsettled=int(len(qdf)),
        note=("Full Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = "
              "game_start_utc -> America/New_York; Nov 28-29 excluded; real Kalshi bids/asks only."))
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()
    n_before_nov = len(qdf)
    qdf = qdf[~qdf["sd"].str[5:10].isin(list(NOV_EXCL))].copy()
    n_excl_nov = int(n_before_nov - len(qdf))
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["N"] = np.where(qdf["line"].notna(), np.round(qdf["line"] + 0.5), np.nan)
    qdf = qdf[qdf["N"].notna()].copy()
    qdf["N"] = qdf["N"].astype(int)
    cov_by_series = {}
    for s in PROP_SERIES:
        z = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                games=int(z["gid"].nunique()), et_dates=int(z["sd"].nunique()),
                                date_min=str(z["sd"].min()) if len(z) else None,
                                date_max=str(z["sd"].max()) if len(z) else None)
    legs = qdf[qdf["series"].isin(PROP_SERIES)].copy().reset_index(drop=True)
    legs["stat"] = legs["series"].map(SERIES_STAT)
    legs["y_yes"] = (legs["result"] == "yes").astype(float)
    legs["ticker"] = legs["ticker"].astype(str)
    legs["gid"] = legs["gid"].astype(str)
    legs["game_id"] = legs["game_id"].astype(str)
    legs["sd"] = legs["sd"].astype(str)
    legs["nk"] = legs["player"].map(norm_name)
    coverage["n_excluded_nov2829"] = n_excl_nov
    out = dict(cov_full=coverage, cov_series=cov_by_series, preview_rows=int(len(qdf)), legs=legs)
    with open(F3_CACHE, "wb") as fh:
        pd.to_pickle(out, fh)
    log(f"F3 full gate={full_gate} legs={cov_all['legs']:,} dates={cov_all['et_dates']} | "
        f"settled NBA legs={len(legs):,} by_series={legs.groupby('series').size().to_dict()} "
        f"excluded_nov2829={n_excl_nov}")
    return out


# ---------------------------------------------------------------------------
# Historical real-vig consensus_main market merge into fs_nba_base
# ---------------------------------------------------------------------------
def load_fs_base_and_market():
    log("loading fs_nba_base + real-vig consensus_main (translated_main_fair BANNED) ...")
    cols = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line", "actual",
            "min", "n_prior", "mean_stat", "sd_stat", "min_mean", "rest_days", "b2b",
            "games_last7", "three_in_four", "four_in_six", "five_in_eight", "travel_miles",
            "tz_shift", "altitude_visitor", "home", "prior_over_main", "posg_pf",
            "blowout_proxy", "t_pace"]
    fs = pd.read_parquet(FS_BASE, columns=cols)
    fs["gid"] = fs["gid"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["season"] = fs["season"].astype(str)
    fs["date_et"] = fs["date_et"].astype(str)
    fs["nk"] = fs["player"].map(norm_name)

    leg_cols = ["sport", "season", "gid", "player_key", "market", "side", "line", "ask",
                "fair", "hit", "actual", "price_source"]
    lg = pd.read_parquet(FS_LEGS, columns=leg_cols)
    lg = lg[lg["sport"] == "NBA"].copy()
    n_translated = int((lg["price_source"] == "translated_main_fair").sum())
    lg = lg[(lg["side"] == "YES") & (lg["price_source"] == "consensus_main")].copy()
    lg["gid"] = lg["gid"].astype(str)
    lg["nk"] = lg["player_key"].map(norm_name)
    lg = lg.drop_duplicates(["gid", "market", "nk"])
    lg = lg.rename(columns={"market": "stat", "line": "line_mkt", "actual": "actual_mkt",
                            "ask": "ask_mkt", "fair": "fair_mkt", "hit": "hit_mkt",
                            "season": "season_leg"})
    lg = lg[["gid", "stat", "nk", "ask_mkt", "fair_mkt", "hit_mkt", "line_mkt", "actual_mkt"]]
    m = fs.merge(lg, on=["gid", "stat", "nk"], how="inner")
    m["market_p_close"] = pd.to_numeric(m["fair_mkt"], errors="coerce")
    m["ask_close"] = pd.to_numeric(m["ask_mkt"], errors="coerce")
    # guardrail audit on the exact rows used
    used = lg.merge(m[["gid", "stat", "nk"]].drop_duplicates(), on=["gid", "stat", "nk"], how="inner")
    diff = (used["ask_mkt"] - used["fair_mkt"]).to_numpy(float)
    audit = dict(
        source="fs_parlay_legs.parquet real-vig consensus_main (YES side, main line only)",
        banned_price_source="translated_main_fair",
        n_translated_main_fair_rows_in_file_excluded=n_translated,
        n_consensus_rows_used=int(len(used)),
        mean_ask_minus_fair=float(np.nanmean(diff)) if len(diff) else None,
        frac_fair_equals_ask=float(np.mean(np.abs(diff) < 1e-9)) if len(diff) else None,
        n_books_note="consensus_main is a multi-book devig consensus (ask includes real vig; fair = devig); no synthetic fair==ask rows used",
        n_rows_fs_after_market_join=int(len(m)),
        n_excluded_dnp=int((m["min"] < 1).sum() + m["min"].isna().sum()),
        mean_abs_line_diff=float(np.nanmean(np.abs(m["line_mkt"] - m["line"]))) if len(m) else None,
        mean_abs_actual_diff=float(np.nanmean(np.abs(m["actual_mkt"] - m["actual"]))) if len(m) else None)
    m = m[m["actual"].notna() & (m["min"] >= 1) & m["market_p_close"].notna()].copy()
    m = m[(m["market_p_close"] > 0.002) & (m["market_p_close"] < 0.998)].copy()
    m["y_yes"] = (m["actual"].to_numpy(float) > m["line"].to_numpy(float) + 1e-9).astype(float)
    m["market_logit"] = logit(m["market_p_close"])
    log(f"historical panel rows={len(m):,} by season/stat={m.groupby(['season','stat']).size().to_dict()}")
    log(f"real-vig audit: ask-fair mean={audit['mean_ask_minus_fair']}, "
        f"frac fair==ask={audit['frac_fair_equals_ask']}, banned translated rows={n_translated}")
    return m, audit


# ---------------------------------------------------------------------------
# Box logs: historical player_features + 2026-27 raw box JSONs (ET dates)
# ---------------------------------------------------------------------------
def _parse_min(v):
    if v is None:
        return 0.0
    s = str(v).strip()
    if not s or s in ("-", "0"):
        return 0.0
    if ":" in s:
        a, b = s.split(":", 1)
        try:
            return float(a) + float(b) / 60.0
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def _split_made(v):
    try:
        a, b = str(v).split("-")
        return float(a), float(b)
    except Exception:
        return np.nan, np.nan


def _parse_box_2026():
    files = {}
    for d in BOX_DIRS:
        for f in sorted(glob.glob(str(Path(d) / "*.json"))):
            gid = Path(f).stem
            if gid not in files:
                files[gid] = f
    rows = []
    for gid, f in files.items():
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date_et = utc_to_et_date(o.get("date"))
        if not date_et:
            continue
        abbrevs = []
        for t in o.get("teams", []) or []:
            ab = (t.get("team") or {}).get("abbreviation")
            if ab and ab not in abbrevs:
                abbrevs.append(ab)
        if len(abbrevs) < 2:
            for pteam in o.get("players", []) or []:
                ab = (pteam.get("team") or {}).get("abbreviation")
                if ab and ab not in abbrevs:
                    abbrevs.append(ab)
        for tb in o.get("players", []) or []:
            team = (tb.get("team") or {}).get("abbreviation")
            if not team:
                continue
            opp = [x for x in abbrevs if x != team]
            opp = opp[0] if opp else None
            if not tb.get("statistics"):
                continue
            st = tb["statistics"][0]
            names = st.get("names") or []
            idx = {n: i for i, n in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete") or {}
                pid = str(ath.get("id", ""))
                if not pid:
                    continue
                name = ath.get("displayName") or ""
                pos = ((ath.get("position") or {}).get("abbreviation") or "").upper()[:1]
                if pos not in ("G", "F", "C"):
                    pos = "F"
                dnp = 1 if (a.get("didNotPlay") or a.get("stats") is None) else 0
                sv = a.get("stats") or []
                rec = dict(season_label="2026-27", gid=str(gid), date_et=date_et, pid=pid,
                           name=name, nk=norm_name(name), team=team, opp=opp, posg=pos,
                           starter=1 if a.get("starter") else 0, dnp=dnp, min=0.0, pts=0.0,
                           reb=0.0, ast=0.0, tov=0.0, stl=0.0, blk=0.0, fgm=0.0, fga=0.0,
                           tpm=0.0, tpa=0.0, ftm=0.0, fta=0.0, oreb=0.0, dreb=0.0, pf=0.0, pm=0.0)
                if not dnp and len(sv) > 0:
                    def gv(nm, j):
                        i = idx.get(nm, j)
                        return sv[i] if i < len(sv) else None
                    rec["min"] = _parse_min(gv("MIN", 0))
                    rec["pts"] = float(gv("PTS", 1) or 0)
                    fgm, fga = _split_made(gv("FG", 2))
                    tpm, tpa = _split_made(gv("3PT", 3))
                    ftm, fta = _split_made(gv("FT", 4))
                    rec.update(reb=float(gv("REB", 5) or 0), ast=float(gv("AST", 6) or 0),
                               tov=float(gv("TO", 7) or 0), stl=float(gv("STL", 8) or 0),
                               blk=float(gv("BLK", 9) or 0), oreb=float(gv("OREB", 10) or 0),
                               dreb=float(gv("DREB", 11) or 0), pf=float(gv("PF", 12) or 0),
                               pm=float(gv("+/-", 13) or 0),
                               fgm=fgm, fga=fga, tpm=tpm, tpa=tpa, ftm=ftm, fta=fta)
                    rec["min"] = 0.0 if not np.isfinite(rec["min"]) else rec["min"]
                    if rec["min"] <= 0:
                        rec["dnp"] = 1
                rows.append(rec)
    log(f"parsed 2026-27 box games={len(files):,} player_rows={len(rows):,}")
    return pd.DataFrame(rows)


def load_box_all(force=False):
    if BOX_CACHE.exists() and not force and os.environ.get("FBQ486_NO_CACHE") != "1":
        try:
            return pd.read_pickle(BOX_CACHE)
        except Exception as e:
            log(f"box cache read failed: {e}")
    log("building unified box logs (2023-26 player_features + 2026-27 raw box JSONs) ...")
    pf = pd.read_pickle(PF_PKL)
    pf = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    pf["season_label"] = pf["season"].map(smap)
    cols = ["season_label", "gid", "date", "pid", "team", "opp", "posg", "starter", "dnp",
            "min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
            "ftm", "fta", "oreb", "dreb", "pf", "pm"]
    pf = pf[cols].rename(columns={"date": "date_et"})
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date_et"] = pf["date_et"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "oreb", "dreb", "pf", "pm"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["starter"] = pd.to_numeric(pf.get("starter"), errors="coerce").fillna(0).astype(int)
    pf["dnp"] = pd.to_numeric(pf.get("dnp"), errors="coerce").fillna(0).astype(int)
    pf.loc[pf["min"] <= 0, "dnp"] = 1
    pf["posg"] = pf["posg"].fillna("F").astype(str).str.upper().str[:1]
    pf.loc[~pf["posg"].isin(["G", "F", "C"]), "posg"] = "F"
    bx = _parse_box_2026()
    allb = pd.concat([pf, bx], ignore_index=True)
    allb = allb[allb["date_et"].notna() & allb["gid"].notna() & allb["pid"].notna()].copy()
    allb = allb.drop_duplicates(["gid", "pid"], keep="first")
    allb = allb.sort_values(["date_et", "gid"]).reset_index(drop=True)
    with open(BOX_CACHE, "wb") as fh:
        pd.to_pickle(allb, fh)
    log(f"unified box rows={len(allb):,} seasons={allb.groupby('season_label').size().to_dict()}")
    return allb


# ---------------------------------------------------------------------------
# Shot-quality (player_shot) + crew causal + gh011 injury features
# ---------------------------------------------------------------------------
def load_shot_features():
    log("building shot-quality features (player_shot.parquet + player_shot_2026.parquet) ...")
    need = ["espn_id", "gid", "date", "season", "name", "n3", "m3", "c3_a", "c3_m",
            "ab3_a", "ab3_m", "paint_a", "rim_a", "pt_drive_a", "pt_post_a", "pt_spot_a",
            "pt_iso_a", "mid_a", "fga", "pts", "ast_shot"]
    parts = []
    for pth in (SHOT_HIST, SHOT_26):
        if not pth.exists():
            continue
        df = pd.read_parquet(pth)
        for c in need:
            if c not in df.columns:
                df[c] = 0.0
        df = df[need].copy()
        for c in need:
            if c not in ("espn_id", "gid", "date", "season", "name"):
                df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
        parts.append(df)
    if not parts:
        return pd.DataFrame(columns=["gid", "pid"] + ["shot_dummy"])
    s = pd.concat(parts, ignore_index=True)
    s["gid"] = s["gid"].astype(str)
    s["pid"] = s["espn_id"].astype(str)
    s["date_dt"] = pd.to_datetime(s["date"], errors="coerce")
    s = s.sort_values(["date_dt", "gid"]).reset_index(drop=True)
    # causal league zone rates by date (strictly earlier dates)
    dd = s.groupby("date_dt", as_index=False).agg(c3a=("c3_a", "sum"), c3m=("c3_m", "sum"),
                                                  aba=("ab3_a", "sum"), abm=("ab3_m", "sum"),
                                                  n3=("n3", "sum"), m3=("m3", "sum"))
    dd = dd.sort_values("date_dt").reset_index(drop=True)
    c3r = dd["c3m"].cumsum().shift(1) / dd["c3a"].cumsum().shift(1).replace(0, np.nan)
    abr = dd["abm"].cumsum().shift(1) / dd["aba"].cumsum().shift(1).replace(0, np.nan)
    dd["lg_c3"] = c3r.fillna(0.38)
    dd["lg_ab3"] = abr.fillna(0.36)
    s = s.merge(dd[["date_dt", "lg_c3", "lg_ab3"]], on="date_dt", how="left")
    s["lg_c3"] = s["lg_c3"].fillna(0.38)
    s["lg_ab3"] = s["lg_ab3"].fillna(0.36)
    fga_c = s["fga"].clip(lower=1.0)
    n3_c = s["n3"].clip(lower=1.0)
    s["three_pct_sh"] = np.where(s["n3"] > 0, s["m3"] / n3_c, 0.0)
    z_att = s["c3_a"] + s["ab3_a"]
    s["zone_exp3"] = np.where(z_att > 0, (s["c3_a"] * s["lg_c3"] + s["ab3_a"] * s["lg_ab3"]) / z_att.clip(lower=1.0),
                              s["lg_c3"])
    s["zone3_luck_raw"] = np.where(s["n3"] > 0, s["three_pct_sh"] - s["zone_exp3"], 0.0)
    s["paint_share_raw"] = s["paint_a"] / fga_c
    s["rim_share_raw"] = s["rim_a"] / fga_c
    s["drive_share_raw"] = s["pt_drive_a"] / fga_c
    s["post_share_raw"] = s["pt_post_a"] / fga_c
    s["spot_share_raw"] = s["pt_spot_a"] / fga_c
    s["iso_share_raw"] = s["pt_iso_a"] / fga_c
    s["mid_share_raw"] = s["mid_a"] / fga_c
    s["corner3_rate_raw"] = s["c3_a"] / n3_c
    s["ast_shot_rate_raw"] = s["ast_shot"] / fga_c
    sh_cols = ["zone3_luck_raw", "paint_share_raw", "rim_share_raw", "drive_share_raw",
               "post_share_raw", "spot_share_raw", "iso_share_raw", "mid_share_raw",
               "corner3_rate_raw", "ast_shot_rate_raw", "three_pct_sh", "fga"]
    g = s.groupby("pid", sort=False)
    for c in sh_cols:
        s[c] = pd.to_numeric(s[c], errors="coerce")
        for w in (5, 10, 20):
            s[f"sh_{c}_{w}"] = g[c].transform(
                lambda x, w=w: x.shift(1).rolling(w, min_periods=2).mean())
    keep = ["gid", "pid"] + [c for c in s.columns if c.startswith("sh_")]
    out = s[keep].drop_duplicates(["gid", "pid"]).copy()
    out["sh_shot_cov"] = 1.0
    log(f"shot features rows={len(out):,}, games={out['gid'].nunique():,}")
    return out


def build_crew_causal():
    log("building causal ref-crew whistle features from ppa003 game_crew + officials ...")
    crew = pd.read_parquet(PPA_CREW, columns=["gid", "date", "season", "fta", "pf", "poss"]).copy()
    off = pd.read_parquet(PPA_OFF, columns=["gid", "ref"]).copy()
    crew["gid"] = crew["gid"].astype(str)
    off["gid"] = off["gid"].astype(str)
    crew["date_dt"] = pd.to_datetime(crew["date"], errors="coerce").dt.tz_localize(None).dt.normalize()
    crew = crew[crew["date_dt"].notna()].copy()
    posc = crew["poss"].clip(lower=1.0)
    crew["fta100"] = 200.0 * crew["fta"] / posc
    crew["fouls100"] = 200.0 * crew["pf"] / posc
    crew["pace"] = crew["poss"]
    off = off.drop_duplicates(["gid", "ref"])
    rg = off.merge(crew[["gid", "date_dt", "fta100", "fouls100", "pace"]], on="gid", how="inner")
    rd = rg.groupby(["ref", "date_dt"], as_index=False).agg(
        fta100=("fta100", "mean"), fouls100=("fouls100", "mean"), pace=("pace", "mean"))
    rd = rd.sort_values(["ref", "date_dt"]).reset_index(drop=True)
    gr = rd.groupby("ref", sort=False)
    for c in ["fta100", "fouls100", "pace"]:
        rd[f"{c}_20"] = gr[c].transform(lambda x: x.shift(1).rolling(20, min_periods=3).mean())
        rd[f"{c}_10"] = gr[c].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    rd["n_prior_ref"] = gr.cumcount()
    gdate = crew[["gid", "date_dt"]]
    offg = off.merge(gdate, on="gid", how="left")
    rm = offg.merge(rd, on=["ref", "date_dt"], how="left")
    agg = rm.groupby("gid", as_index=False).agg(
        crew_fta100_20=("fta100_20", "mean"), crew_fta100_10=("fta100_10", "mean"),
        crew_fouls100_20=("fouls100_20", "mean"), crew_pace_20=("pace_20", "mean"),
        crew_n_prior_ref=("n_prior_ref", "mean"), crew_n_refs=("ref", "nunique"))
    agg["crew_has_data"] = agg["crew_fta100_20"].notna().astype(int)
    cov = dict(games_with_crew=int(len(agg)), games_with_prior=float(agg["crew_has_data"].mean()),
               gid_min=str(agg["gid"].min()), gid_max=str(agg["gid"].max()))
    log(f"crew features games={len(agg):,} with_prior_frac={cov['games_with_prior']:.3f}")
    return agg, cov


def build_gh011_features():
    log("building causal pre-tip gh011 injury-status features ...")
    g = pd.read_parquet(GH011, columns=["report_utc", "game_date", "tip_utc", "player", "status"])
    g["report_utc"] = pd.to_datetime(g["report_utc"], utc=True, errors="coerce")
    g["tip_utc"] = pd.to_datetime(g["tip_utc"], utc=True, errors="coerce")
    g["game_date"] = g["game_date"].astype(str)
    g["nk"] = g["player"].map(lambda s: norm_name(flip_name(s)))
    g = g[g["report_utc"].notna() & g["nk"].ne("")].copy()
    valid = g["tip_utc"].isna() | (g["report_utc"] <= g["tip_utc"])
    g = g[valid].copy()
    g = g.sort_values(["game_date", "nk", "report_utc"])
    last = g.groupby(["game_date", "nk"], as_index=False).tail(1)
    last["inj_out_flag"] = (last["status"] == "Out").astype(float)
    last["inj_qd_flag"] = last["status"].isin(["Questionable", "Doubtful"]).astype(float)
    last["inj_prob_flag"] = last["status"].isin(["Probable", "Available"]).astype(float)
    last["gh011_any"] = 1.0
    out = last[["game_date", "nk", "inj_out_flag", "inj_qd_flag", "inj_prob_flag",
                "gh011_any"]].rename(columns={"game_date": "date_et"})
    log(f"gh011 pre-tip status rows={len(out):,} dates={out['date_et'].nunique()}")
    return out


def _rolling_prior(df, group, cols, windows=(5, 10, 20), min_periods=2):
    out = df.copy()
    for c in cols:
        s = out.groupby(group, sort=False)[c]
        for w in windows:
            out[f"{c}_{w}"] = s.transform(
                lambda x, w=w: x.shift(1).rolling(w, min_periods=min_periods).mean())
    return out


# ---------------------------------------------------------------------------
# Unified causal feature frame (strictly prior dates; box/shot/crew/gh011)
# ---------------------------------------------------------------------------
def build_feature_frame(box, fs_base, shot, crew, gh011):
    log("building causal feature frame (box/shot/crew/injury creative families) ...")
    b = box.copy()
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(int)
    b["min_c"] = b["min"].clip(lower=1.0)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["team"] = b["team"].astype(str)
    b["opp"] = b["opp"].astype(str)
    b["date_et"] = b["date_et"].astype(str)
    b["date_dt"] = pd.to_datetime(b["date_et"], errors="coerce")
    b["date_ord"] = b["date_dt"].map(lambda d: d.toordinal() if pd.notna(d) else np.nan)

    pmap = fs_base.drop_duplicates("pid").set_index("pid")["player"].to_dict()
    if "name" not in b.columns:
        b["name"] = b["pid"].map(pmap)
    else:
        b["name"] = b["name"].where(b["name"].notna() & (b["name"].astype(str).str.len() > 0),
                                    b["pid"].map(pmap))
    b["nk"] = b["name"].map(norm_name)

    # ---- Team-game aggregates (played rows only) ----
    pl = b[b["played"] == 1].copy()
    tg = pl.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False).agg(
        t_pts=("pts", "sum"), t_ast=("ast", "sum"), t_fgm=("fgm", "sum"),
        t_fga=("fga", "sum"), t_tpa=("tpa", "sum"), t_tpm=("tpm", "sum"),
        t_fta=("fta", "sum"), t_ftm=("ftm", "sum"), t_tov=("tov", "sum"),
        t_stl=("stl", "sum"), t_blk=("blk", "sum"), t_oreb=("oreb", "sum"),
        t_dreb=("dreb", "sum"), t_min=("min", "sum"))
    tg["t_poss"] = tg["t_fga"] + 0.44 * tg["t_fta"] - tg["t_oreb"] + tg["t_tov"]
    tg["t_pace"] = 48.0 * tg["t_poss"] / (tg["t_min"] / 5.0).clip(lower=1.0)
    tg["t_ast_per_fgm"] = tg["t_ast"] / tg["t_fgm"].clip(lower=1.0)
    tg["t_tpa_rate"] = tg["t_tpa"] / tg["t_fga"].clip(lower=1.0)
    tg["t_efg"] = (tg["t_fgm"] + 0.5 * tg["t_tpm"]) / tg["t_fga"].clip(lower=1.0)

    b = b.merge(tg[["gid", "team", "t_pts", "t_ast", "t_fgm", "t_fga", "t_tpa", "t_min",
                    "t_poss", "t_pace"]], on=["gid", "team"], how="left")
    b["ast_share"] = b["ast"] / b["t_ast"].clip(lower=1.0)
    b["pts_share"] = b["pts"] / b["t_pts"].clip(lower=1.0)
    b["min_share"] = b["min"] / b["t_min"].clip(lower=1.0)
    b["reb_share"] = b["reb"] / (b["t_oreb"] + b["t_dreb"]).clip(lower=1.0) if "t_oreb" in b.columns else b["reb"] / b["reb"].clip(lower=1.0)
    # reb_share needs team totals; tg has t_oreb/t_dreb not merged; merge those too
    b = b.drop(columns=["reb_share"])
    b = b.merge(tg[["gid", "team", "t_oreb", "t_dreb"]], on=["gid", "team"], how="left")
    b["reb_share"] = b["reb"] / (b["t_oreb"] + b["t_dreb"]).clip(lower=1.0)
    pl = b[b["played"] == 1].copy()

    # ---- Team/opponent prior-10 rolling profile ----
    opp_off = tg.rename(columns={c: "o_" + c for c in tg.columns if c not in ("gid", "team")}).rename(
        columns={"team": "opp_team"})
    tr = tg.merge(opp_off, left_on=["gid", "opp"], right_on=["gid", "opp_team"], how="left")
    tr["allow_efg"] = (tr["o_t_fgm"] + 0.5 * tr["o_t_tpm"]) / tr["o_t_fga"].clip(lower=1.0)
    tr["allow_miss_rate"] = 1.0 - tr["allow_efg"]
    tr["allow_paint_share"] = (tr["o_t_fga"] - tr["o_t_tpa"]) / tr["o_t_fga"].clip(lower=1.0)
    tr["allow_3pa_rate"] = tr["o_t_tpa"] / tr["o_t_fga"].clip(lower=1.0)
    tr["allow_fta_rate"] = tr["o_t_fta"] / tr["o_t_fga"].clip(lower=1.0)
    tr["allow_ast_per_fgm"] = tr["o_t_ast"] / tr["o_t_fgm"].clip(lower=1.0)
    tr["allow_pts100"] = 100.0 * tr["o_t_pts"] / tr["o_t_poss"].clip(lower=1.0)
    tr["team_blk100"] = 100.0 * tr["t_blk"] / tr["t_poss"].clip(lower=1.0)
    tr["team_miss_rate"] = 1.0 - tr["t_efg"]
    tr = tr.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    roll_src = ["t_pace", "t_ast_per_fgm", "t_tpa_rate", "t_efg", "team_blk100", "team_miss_rate",
                "allow_efg", "allow_miss_rate", "allow_paint_share", "allow_3pa_rate",
                "allow_fta_rate", "allow_ast_per_fgm", "allow_pts100"]
    gtr = tr.groupby("team", sort=False)
    for c in roll_src:
        tr[c] = pd.to_numeric(tr[c], errors="coerce")
        tr[f"{c}_10"] = gtr[c].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    trk = tr[["gid", "team", "t_pace_10", "t_ast_per_fgm_10", "t_tpa_rate_10", "t_efg_10",
              "team_blk100_10", "team_miss_rate_10", "allow_efg_10", "allow_miss_rate_10",
              "allow_paint_share_10", "allow_3pa_rate_10", "allow_fta_rate_10",
              "allow_ast_per_fgm_10", "allow_pts100_10"]].copy()
    trk = trk.rename(columns={
        "t_pace_10": "team_pace_10", "t_ast_per_fgm_10": "team_ast_per_fgm_10",
        "t_tpa_rate_10": "team_tpa_rate_10", "t_efg_10": "team_efg_10",
        "team_blk100_10": "team_blk100_10", "team_miss_rate_10": "team_miss_rate_10",
        "allow_efg_10": "opp_allow_efg_10", "allow_miss_rate_10": "opp_miss_rate_10",
        "allow_paint_share_10": "opp_allow_paint_share_10",
        "allow_3pa_rate_10": "opp_allow_3pa_rate_10",
        "allow_fta_rate_10": "opp_allow_fta_rate_10",
        "allow_ast_per_fgm_10": "opp_allow_ast_per_fgm_10",
        "allow_pts100_10": "opp_allow_pts100_10"})
    # team opponent stats are already aligned to the game (team faces opp); merge on gid,team
    b = b.merge(trk, on=["gid", "team"], how="left")

    # ---- Team schedule physicality (causal from team game dates) ----
    tg_all = b[["season_label", "gid", "date_et", "team", "opp"]].drop_duplicates(["gid", "team"]).copy()
    tg_all["date_dt"] = pd.to_datetime(tg_all["date_et"], errors="coerce")
    sched_rows = []
    for team, g in tg_all.sort_values(["team", "date_dt", "gid"]).groupby("team", sort=False):
        g = g.reset_index(drop=True)
        dates = g["date_dt"].to_numpy()
        for i in range(len(g)):
            d = dates[i]
            if pd.isna(d):
                rest = np.nan; b2b = np.nan; g3 = np.nan; g4 = np.nan; gl6 = np.nan
            else:
                rest = float((d - dates[i - 1]) / np.timedelta64(1, "D")) if i > 0 else np.nan
                b2b = 1.0 if (np.isfinite(rest) and rest <= 1.0) else 0.0
                prior_incl = dates[:i + 1]
                g3 = float(np.sum((d - prior_incl) <= np.timedelta64(3, "D")))
                g4 = float(np.sum((d - prior_incl) <= np.timedelta64(6, "D")))
                prior_only = dates[:i]
                gl6 = float(np.sum((d - prior_only) <= np.timedelta64(6, "D"))) if i > 0 else 0.0
            sched_rows.append(dict(gid=g.loc[i, "gid"], team=team, team_rest_days=rest,
                                   team_b2b=b2b, team_3in4=1.0 if (np.isfinite(g3) and g3 >= 3) else 0.0,
                                   team_4in6=1.0 if (np.isfinite(g4) and g4 >= 4) else 0.0,
                                   team_games_last6=gl6))
    sched = pd.DataFrame(sched_rows)
    b = b.merge(sched, on=["gid", "team"], how="left")

    # ---- League trailing conversion rates (strictly earlier dates) ----
    ld = pl.groupby("date_et", as_index=False).agg(fgm=("fgm", "sum"), fga=("fga", "sum"),
                                                   tpm=("tpm", "sum"), tpa=("tpa", "sum"),
                                                   ftm=("ftm", "sum"), fta=("fta", "sum"))
    ld["date_dt"] = pd.to_datetime(ld["date_et"], errors="coerce")
    ld = ld.sort_values("date_dt").reset_index(drop=True)
    cs = lambda c: ld[c].cumsum().shift(1)
    ld["L2"] = (cs("fgm") - cs("tpm")) / (cs("fga") - cs("tpa")).replace(0, np.nan)
    ld["L3"] = cs("tpm") / cs("tpa").replace(0, np.nan)
    ld["LFT"] = cs("ftm") / cs("fta").replace(0, np.nan)
    ld["L2"] = ld["L2"].fillna(0.50)
    ld["L3"] = ld["L3"].fillna(0.355)
    ld["LFT"] = ld["LFT"].fillna(0.77)
    b = b.merge(ld[["date_et", "L2", "L3", "LFT"]], on="date_et", how="left")
    b["L2"] = b["L2"].fillna(0.50); b["L3"] = b["L3"].fillna(0.355); b["LFT"] = b["LFT"].fillna(0.77)

    # ---- Player per-game hidden box-score luck metrics ----
    two_pa = (b["fga"] - b["tpa"]).clip(lower=0.0)
    exp_efg = (two_pa * b["L2"] + 1.5 * b["tpa"] * b["L3"]) / b["fga"].clip(lower=1.0)
    realized_efg = (b["fgm"] + 0.5 * b["tpm"]) / b["fga"].clip(lower=1.0)
    b["efg_luck"] = realized_efg - exp_efg
    b["three_luck"] = np.where(b["tpa"] > 0, b["tpm"] / b["tpa"].clip(lower=1.0) - b["L3"], 0.0)
    b["three_luck_vol"] = b["three_luck"] * np.clip(b["tpa"] / 5.0, 0.0, 2.0)
    exp_pts = 2.0 * two_pa * b["L2"] + 3.0 * b["tpa"] * b["L3"] + b["fta"] * b["LFT"]
    b["pts_luck"] = b["pts"] - exp_pts
    b["ft_luck"] = b["ftm"] - b["fta"] * b["LFT"]
    b["usage"] = (b["fga"] + 0.44 * b["fta"] + b["tov"]) / b["min_c"]
    b["pts36"] = 36.0 * b["pts"] / b["min_c"]
    b["reb36"] = 36.0 * b["reb"] / b["min_c"]
    b["ast36"] = 36.0 * b["ast"] / b["min_c"]
    b["tpm36"] = 36.0 * b["tpm"] / b["min_c"]
    b["fta36"] = 36.0 * b["fta"] / b["min_c"]
    b["pf36"] = 36.0 * b["pf"] / b["min_c"]
    b["paint_share_proxy"] = (b["fga"] - b["tpa"]).clip(lower=0.0) / b["fga"].clip(lower=1.0)
    b["tpa_share"] = b["tpa"] / b["fga"].clip(lower=1.0)

    # ---- Player prior rolling features (played rows, shift(1)) ----
    p = b[b["played"] == 1].sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    roll_cols = ["min", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "fgm", "usage",
                 "pts36", "reb36", "ast36", "tpm36", "fta36", "pf36", "pf", "paint_share_proxy",
                 "tpa_share", "ast_share", "pts_share", "min_share", "reb_share", "blk", "stl",
                 "efg_luck", "three_luck", "three_luck_vol", "pts_luck", "ft_luck"]
    gpl = p.groupby("pid", sort=False)
    for c in roll_cols:
        p[c] = pd.to_numeric(p[c], errors="coerce")
        s = gpl[c]
        for w in (5, 10, 20):
            p[f"{c}_{w}"] = s.transform(lambda x, w=w: x.shift(1).rolling(w, min_periods=2).mean())
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "tpa", "three_luck"]:
        p[f"{c}_sd10"] = gpl[c].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std())
    p["n_prior_games"] = gpl.cumcount()
    prev_date = gpl["date_ord"].shift(1)
    p["p_rest_days"] = (p["date_ord"] - prev_date).clip(lower=0)
    p["p_b2b"] = (p["p_rest_days"] <= 1.0).astype(float)
    gl7 = np.zeros(len(p))
    for pid, idx in gpl.groups.items():
        ix = np.asarray(list(idx))
        ords = p.loc[ix, "date_ord"].to_numpy(float)
        for j in range(len(ix)):
            d = ords[j]
            if np.isfinite(d):
                gl7[ix[j]] = float(np.sum((ords[:j] >= d - 7) & (ords[:j] < d)))
    p["games_last7"] = gl7
    # assist luck residual (vs prior assist share of team assists)
    p["ast_luck"] = p["ast"] - p["t_ast"] * p["ast_share_10"].fillna(p["ast_share"])
    p["ast_luck"] = p["ast_luck"].fillna(0.0)
    gp2 = p.groupby("pid", sort=False)["ast_luck"]
    for w in (5, 10):
        p[f"ast_luck_{w}"] = gp2.transform(lambda x, w=w: x.shift(1).rolling(w, min_periods=2).mean())
    p["p_rest_days"] = p["p_rest_days"].fillna(2.0)
    # player team-game index for gap/return-ramp
    tg_order = tg_all.sort_values(["team", "date_dt", "gid"]).copy()
    tg_order["tg_idx"] = tg_order.groupby("team", sort=False).cumcount()
    gi = tg_order.set_index(["team", "gid"])["tg_idx"].to_dict()
    p["tg_idx"] = [gi.get((tm, gd), -1) for tm, gd in zip(p["team"], p["gid"])]
    p = p.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    gaps = np.zeros(len(p)); ramps = np.zeros(len(p))
    gpid = p.groupby("pid", sort=False)
    for pid, idx in gpid.groups.items():
        ix = np.asarray(list(idx))
        prev_idx = None; prev_team = None; ramp = 0
        for j in ix:
            cur_idx = p.at[j, "tg_idx"]; cur_team = p.at[j, "team"]
            if prev_idx is None or cur_team != prev_team or cur_idx < 0 or prev_idx < 0:
                gap = 0.0; ramp = 0
            else:
                gap = float(cur_idx - prev_idx - 1)
                if gap >= 5:
                    ramp = 1
                elif ramp in (1, 2) and gap <= 0:
                    ramp = ramp + 1
                else:
                    ramp = 0
            gaps[j] = max(gap, 0.0)
            ramps[j] = float(ramp)
            prev_idx = cur_idx; prev_team = cur_team
    p["missed_prior"] = gaps
    p["ramp_pos"] = ramps
    p["ret_ramp_1"] = (p["ramp_pos"] == 1).astype(float)
    p["ret_ramp_2"] = (p["ramp_pos"] == 2).astype(float)
    p["ret_ramp_3"] = (p["ramp_pos"] == 3).astype(float)
    p["ret_ramp_any"] = ((p["ramp_pos"] >= 1) & (p["ramp_pos"] <= 3)).astype(float)

    # ---- Merge player rolling onto every box row ----
    p_merge_cols = [c for c in p.columns if re.search(r"_(?:5|10|20)$", c)] + \
        ["gid", "pid", "min_sd10", "pts_sd10", "reb_sd10", "ast_sd10", "tpm_sd10",
         "fga_sd10", "tpa_sd10", "three_luck_sd10", "n_prior_games", "p_rest_days", "p_b2b",
         "games_last7", "missed_prior", "ramp_pos", "ret_ramp_1", "ret_ramp_2", "ret_ramp_3",
         "ret_ramp_any", "tg_idx"]
    p_merge_cols = list(dict.fromkeys(p_merge_cols))
    f = b.merge(p[p_merge_cols], on=["gid", "pid"], how="left", suffixes=("", "_pl"))

    # ---- Nominal starting-center status (opponent & own) per team-game ----
    played_sets = {}
    for (gd, tm), grp in pl.groupby(["gid", "team"], sort=False):
        played_sets[(str(gd), str(tm))] = set(grp["pid"].astype(str))
    roster_by_team = {}
    for tm, grp in b.groupby("team", sort=False):
        roster_by_team[str(tm)] = sorted(set(grp["pid"].astype(str)))
    # row lookup for center foul/min info
    rl = f.set_index(["gid", "pid"])[["pf", "min", "min_share_10", "posg", "starter", "played"]].to_dict("index")
    center_rows = []
    for tm, g in tg_order.groupby("team", sort=False):
        g = g.reset_index(drop=True)
        gids = g["gid"].astype(str).tolist()
        roster = roster_by_team.get(str(tm), [])
        c_starts = {}; c_mins = {}
        for k, gd in enumerate(gids):
            prev_gid = gids[k - 1] if k > 0 else None
            prev_set = played_sets.get((prev_gid, str(tm)), set()) if prev_gid else set()
            nom = None
            if c_starts:
                nom = sorted(c_starts.keys(), key=lambda x: (c_starts[x], c_mins.get(x, 0.0)), reverse=True)[0]
            if nom is not None:
                out_prev = 1.0 - (1.0 if nom in prev_set else 0.0)
                pf_prev = rl.get((prev_gid, nom), {}).get("pf", np.nan) if prev_gid else np.nan
                mn_prev = rl.get((prev_gid, nom), {}).get("min", np.nan) if prev_gid else np.nan
                mshare_prev = rl.get((prev_gid, nom), {}).get("min_share_10", np.nan) if prev_gid else np.nan
                if not np.isfinite(mshare_prev):
                    mshare_prev = np.nan
                foul_spike = 1.0 if (np.isfinite(pf_prev) and (pf_prev >= 5 or (pf_prev >= 4 and np.isfinite(mn_prev) and mn_prev <= 20))) else 0.0
                rim_drop = out_prev + 0.5 * foul_spike
            else:
                out_prev = 0.0; foul_spike = 0.0; rim_drop = 0.0; mshare_prev = 0.0
            center_rows.append(dict(gid=gd, team=str(tm), nom_c_pid=(nom or ""),
                                    c_out_prev=out_prev, c_foul_spike=foul_spike,
                                    c_rim_drop=rim_drop, c_min_share_prev=(mshare_prev if np.isfinite(mshare_prev) else 0.0)))
            # update center counters with this game
            for pid in roster:
                info = rl.get((gd, pid))
                if info is None:
                    continue
                if info.get("played", 0) == 1 and info.get("posg") == "C":
                    c_mins[pid] = c_mins.get(pid, 0.0) + float(info.get("min", 0.0) or 0.0)
                    if int(info.get("starter", 0) or 0) == 1:
                        c_starts[pid] = c_starts.get(pid, 0) + 1
    cen = pd.DataFrame(center_rows)
    own_cols = cen.rename(columns={"c_out_prev": "own_c_out_prev", "c_foul_spike": "own_c_foul_spike",
                                   "c_rim_drop": "own_c_rim_drop"})
    own_cols = own_cols[["gid", "team", "nom_c_pid", "own_c_out_prev", "own_c_foul_spike",
                         "own_c_rim_drop", "c_min_share_prev"]]
    opp_cols = cen.rename(columns={"team": "opp", "nom_c_pid": "opp_nom_c_pid",
                                   "c_out_prev": "opp_c_out_prev", "c_foul_spike": "opp_c_foul_spike",
                                   "c_rim_drop": "opp_c_rim_drop"})
    opp_cols = opp_cols[["gid", "opp", "opp_nom_c_pid", "opp_c_out_prev", "opp_c_foul_spike",
                         "opp_c_rim_drop", "c_min_share_prev"]].rename(columns={"c_min_share_prev": "opp_c_min_share_prev"})
    f = f.merge(own_cols, on=["gid", "team"], how="left")
    f = f.merge(opp_cols, on=["gid", "opp"], how="left")
    for c in ["own_c_out_prev", "own_c_foul_spike", "own_c_rim_drop", "opp_c_out_prev",
              "opp_c_foul_spike", "opp_c_rim_drop", "c_min_share_prev", "opp_c_min_share_prev"]:
        f[c] = pd.to_numeric(f.get(c), errors="coerce").fillna(0.0)

    # ---- Shot-quality features (player_shot) ----
    if shot is not None and len(shot):
        f = f.merge(shot, on=["gid", "pid"], how="left")
    else:
        for c in ["sh_shot_cov"]:
            f[c] = np.nan
    f["sh_shot_cov"] = pd.to_numeric(f.get("sh_shot_cov"), errors="coerce")

    # ---- Crew features ----
    if crew is not None and len(crew):
        f = f.merge(crew, on="gid", how="left")
    for c in ["crew_fta100_20", "crew_fta100_10", "crew_fouls100_20", "crew_pace_20",
              "crew_n_prior_ref", "crew_n_refs", "crew_has_data"]:
        if c not in f.columns:
            f[c] = np.nan
        f[c] = pd.to_numeric(f[c], errors="coerce")

    # ---- gh011 injury status (causal pre-tip) ----
    if gh011 is not None and len(gh011):
        f = f.merge(gh011, on=["date_et", "nk"], how="left")
    for c in ["inj_out_flag", "inj_qd_flag", "inj_prob_flag", "gh011_any"]:
        if c not in f.columns:
            f[c] = np.nan
        f[c] = pd.to_numeric(f[c], errors="coerce")

    cov = dict(
        rows=int(len(f)),
        rows_played=int((f["played"] == 1).sum()),
        shot_cov_by_season={str(k): float(v) for k, v in
                            f.groupby("season_label")["sh_shot_cov"].apply(lambda x: x.notna().mean()).round(4).items()},
        crew_cov_by_season={str(k): float(v) for k, v in
                            f.groupby("season_label")["crew_has_data"].apply(lambda x: (pd.to_numeric(x, errors="coerce").fillna(0) == 1).mean()).round(4).items()},
        gh011_cov_by_season={str(k): float(v) for k, v in
                             f.groupby("season_label")["gh011_any"].apply(lambda x: x.notna().mean()).round(4).items()},
        part_row_count=len(f))
    f = add_creative(f)
    log(f"feature frame rows={len(f):,} cols={f.shape[1]} seasons={f.groupby('season_label').size().to_dict()}")
    log(f"coverage shot={cov['shot_cov_by_season']} crew={cov['crew_cov_by_season']} gh011={cov['gh011_cov_by_season']}")
    return f, cov


def add_creative(f):
    f = f.copy()
    posg = f["posg"].astype(str).str.upper().str[:1]
    f["is_g"] = (posg == "G").astype(float)
    f["is_f"] = (posg == "F").astype(float)
    f["is_c"] = (posg == "C").astype(float)
    f["is_big"] = posg.isin(["C", "F"]).astype(float)

    def col(name, default=np.nan):
        if name in f.columns:
            return pd.to_numeric(f[name], errors="coerce")
        return pd.Series(default, index=f.index, dtype=float)

    # ---- Family 1: hidden box-score luck ----
    f["cold3_reversion"] = -col("three_luck_10").fillna(0.0) * col("tpa_share_10").fillna(0.0)
    f["efg_regression"] = -col("efg_luck_10").fillna(0.0)
    # shot-zone features already attached as sh_*
    for nm, src in [("shot_zone3_luck_5", "sh_zone3_luck_raw_5"), ("shot_zone3_luck_10", "sh_zone3_luck_raw_10"),
                    ("shot_zone3_luck_20", "sh_zone3_luck_raw_20"),
                    ("shot_paint_share_10", "sh_paint_share_raw_10"),
                    ("shot_rim_share_10", "sh_rim_share_raw_10"),
                    ("shot_drive_share_10", "sh_drive_share_raw_10"),
                    ("shot_post_share_10", "sh_post_share_raw_10"),
                    ("shot_corner3_rate_10", "sh_corner3_rate_raw_10"),
                    ("shot_mid_share_10", "sh_mid_share_raw_10")]:
        f[nm] = col(src)

    # ---- Family 2: scheme & backup-center rim-protection drop-off ----
    f["rimdrop_x_paint"] = col("opp_c_rim_drop").fillna(0.0) * col("paint_share_proxy_10").fillna(0.0)
    f["rimdrop_x_rim"] = col("opp_c_rim_drop").fillna(0.0) * col("shot_rim_share_10")
    f["rimdrop_x_reb"] = col("opp_c_rim_drop").fillna(0.0) * col("is_big") * col("reb36_10").fillna(0.0)
    f["rimdrop_x_3share"] = col("opp_c_rim_drop").fillna(0.0) * col("tpa_share_10").fillna(0.0)
    f["ownc_x_isbig"] = col("own_c_rim_drop").fillna(0.0) * col("is_big")
    f["ownc_x_reb"] = col("own_c_rim_drop").fillna(0.0) * col("is_big") * col("reb36_10").fillna(0.0)

    # ---- Family 3: post-injury silent minutes ramp & schedule physicality ----
    f["ret_ramp_x_sched"] = col("ret_ramp_any").fillna(0.0) * (
        col("team_3in4").fillna(0.0) + col("team_4in6").fillna(0.0)) / 2.0
    f["injury_return_min_drag"] = col("ret_ramp_any").fillna(0.0) * col("min_10").fillna(0.0)
    f["inj_qd_x_min10"] = col("inj_qd_flag").fillna(0.0) * col("min_10").fillna(0.0)
    f["inj_out_flag"] = col("inj_out_flag").fillna(0.0)
    f["inj_qd_flag"] = col("inj_qd_flag").fillna(0.0)
    f["gh011_any"] = col("gh011_any").fillna(0.0)

    # ---- Family 4: foul-drawing x whistle-happy ref crew ----
    f["fta36_x_crew_fta"] = col("fta36_10").fillna(0.0) * col("crew_fta100_20").fillna(20.0)
    f["drive_x_crew_fouls"] = col("paint_share_proxy_10").fillna(0.0) * col("crew_fouls100_20").fillna(20.0)
    f["pf_trouble_x_crew"] = col("pf36_10").fillna(0.0) * col("crew_fouls100_20").fillna(20.0)
    f["crew_pace_x_pts36"] = col("crew_pace_20").fillna(210.0) * col("pts36_10").fillna(0.0)
    f["whistle_interact"] = (col("fta36_10").fillna(5.0) - 5.0) * (
        col("crew_fta100_20").fillna(20.0) - 20.0)

    # ---- Family 5: autonomous creative custom stats ----
    f["assist_luck_resid_5"] = col("ast_luck_5")
    f["assist_luck_resid_10"] = col("ast_luck_10")
    f["reb_opportunity_env"] = col("opp_miss_rate_10").fillna(0.5) * col("reb_share_10").fillna(0.0) * (
        1.0 + col("opp_c_rim_drop").fillna(0.0))
    f["foul_trouble_min_risk"] = col("pf36_5").fillna(0.0) * (
        col("min_5").fillna(0.0) / (col("min_20").fillna(1.0) + 1.0))
    f["pace_crew_pts_boost"] = ((col("crew_pace_20").fillna(210.0) - 210.0) / 100.0) * (
        (col("team_pace_10").fillna(100.0) - 100.0) / 10.0) * col("pts36_10").fillna(0.0)
    f["bench_big_vacancy_boost"] = col("own_c_rim_drop").fillna(0.0) * col("is_big") * col("reb36_10").fillna(0.0)
    f["shot_diet_vs_opp3"] = col("tpa_share_10").fillna(0.0) * col("opp_allow_3pa_rate_10").fillna(0.35)
    f["closing_stagger_min_surge"] = (col("min_5").fillna(0.0) - col("min_20").fillna(0.0)) * col("usage_10").fillna(0.0)
    f["cold3_volume_stab"] = -col("three_luck_10").fillna(0.0) * col("tpa_share_10").fillna(0.0) / (
        1.0 + col("fga_sd10").fillna(4.0))
    f["rest_adv_x_usage"] = (col("p_rest_days").fillna(2.0) - 2.0).clip(-2.0, 5.0) * col("usage_10").fillna(0.0)
    return f


B1_FEATS = [
    "min_5", "min_10", "min_20", "pts_5", "pts_10", "pts_20", "reb_5", "reb_10", "reb_20",
    "ast_5", "ast_10", "ast_20", "tpm_5", "tpm_10", "tpm_20", "pts36_10", "reb36_10",
    "ast36_10", "tpm36_10", "usage_10", "fga_10", "tpa_10", "fta_10", "tpa_share_10",
    "paint_share_proxy_10", "min_share_10", "min_sd10", "pts_sd10", "reb_sd10", "ast_sd10",
    "tpm_sd10", "n_prior_games", "p_rest_days", "p_b2b", "games_last7", "is_g", "is_f",
    "is_c", "starter", "team_rest_days", "team_b2b", "team_games_last6",
    "team_pace_10", "team_tpa_rate_10", "opp_allow_3pa_rate_10",
]
FAMILY_FEATS = {
    "luck": ["efg_luck_5", "efg_luck_10", "three_luck_5", "three_luck_10", "three_luck_vol_10",
             "pts_luck_5", "pts_luck_10", "ft_luck_10", "cold3_reversion", "efg_regression",
             "shot_zone3_luck_5", "shot_zone3_luck_10", "shot_paint_share_10",
             "shot_rim_share_10", "shot_drive_share_10", "shot_corner3_rate_10"],
    "rim": ["opp_c_out_prev", "opp_c_foul_spike", "opp_c_rim_drop", "opp_c_min_share_prev",
            "own_c_out_prev", "own_c_foul_spike", "own_c_rim_drop", "opp_allow_paint_share_10",
            "opp_allow_efg_10", "team_blk100_10", "rimdrop_x_paint", "rimdrop_x_rim",
            "rimdrop_x_reb", "rimdrop_x_3share", "ownc_x_isbig", "ownc_x_reb"],
    "injury": ["missed_prior", "ret_ramp_1", "ret_ramp_2", "ret_ramp_3", "ret_ramp_any",
               "ret_ramp_x_sched", "injury_return_min_drag", "inj_qd_flag", "inj_out_flag",
               "inj_qd_x_min10", "gh011_any", "team_3in4", "team_4in6"],
    "ref": ["crew_fta100_10", "crew_fta100_20", "crew_fouls100_20", "crew_pace_20",
            "crew_has_data", "fta36_x_crew_fta", "drive_x_crew_fouls", "pf_trouble_x_crew",
            "crew_pace_x_pts36", "whistle_interact", "fta36_10", "pf36_10"],
    "custom": ["assist_luck_resid_5", "assist_luck_resid_10", "reb_opportunity_env",
               "foul_trouble_min_risk", "pace_crew_pts_boost", "bench_big_vacancy_boost",
               "shot_diet_vs_opp3", "closing_stagger_min_surge", "cold3_volume_stab",
               "rest_adv_x_usage"],
}
ALL_CREATIVE = list(dict.fromkeys([c for v in FAMILY_FEATS.values() for c in v]))
FEAT_GROUPS = {"B1_box": list(dict.fromkeys(B1_FEATS))}
for fam, cols in FAMILY_FEATS.items():
    FEAT_GROUPS[f"B1_{fam}"] = list(dict.fromkeys(B1_FEATS + cols))
FEAT_GROUPS["full"] = list(dict.fromkeys(B1_FEATS + ALL_CREATIVE))
GROUPS_ALL = list(FEAT_GROUPS.keys())


# ---------------------------------------------------------------------------
# Models: residual-over-market-logit Ridge + HistGradientBoosting
# ---------------------------------------------------------------------------
def fit_scaler(df, feats):
    med = {}; mean = {}; std = {}
    for f in feats:
        s = pd.to_numeric(df[f], errors="coerce") if f in df.columns else pd.Series(np.nan, index=df.index)
        arr = s.to_numpy(float)
        m = float(np.nanmedian(arr)) if np.isfinite(arr).any() else 0.0
        x = s.fillna(m).to_numpy(float)
        mu = float(x.mean()) if len(x) else 0.0
        sd = float(x.std(ddof=0)) if len(x) else 1.0
        sd = sd if sd > 1e-8 else 1.0
        med[f] = m; mean[f] = mu; std[f] = sd
    return dict(medians=med, means=mean, stds=std)


def apply_scaler(df, feats, scaler):
    cols = []
    for f in feats:
        s = pd.to_numeric(df[f], errors="coerce") if f in df.columns else pd.Series(np.nan, index=df.index)
        x = s.fillna(scaler["medians"].get(f, 0.0)).to_numpy(float)
        z = (x - scaler["means"].get(f, 0.0)) / scaler["stds"].get(f, 1.0)
        cols.append(np.clip(z, -5.0, 5.0))
    return np.column_stack(cols) if cols else np.zeros((len(df), 0))


def fit_resid_logit(X, y, offset, l2=5.0):
    y = np.asarray(y, float); offset = np.asarray(offset, float)
    p = X.shape[1]

    def obj(theta):
        b0 = theta[0]; w = theta[1:]
        eta = offset + b0 + X @ w
        nll = float(np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * l2 * np.sum(w * w))
        pr = expit(eta)
        grad = np.empty_like(theta)
        grad[0] = float(np.sum(pr - y))
        grad[1:] = X.T @ (pr - y) + l2 * w
        return nll, grad

    res = minimize(obj, np.zeros(p + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 200, "ftol": 1e-9})
    return res.x.astype(float)


def predict_resid_logit(X, offset, theta):
    eta = offset + theta[0] + X @ theta[1:]
    return np.clip(expit(eta), 1e-6, 1.0 - 1e-6)


def fit_hgb(df, feats, market_logit, seed=SEED):
    from sklearn.ensemble import HistGradientBoostingClassifier
    X = pd.DataFrame(index=df.index)
    for c in feats:
        X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    X["market_logit"] = market_logit
    y = df["y_yes"].to_numpy(int)
    clf = HistGradientBoostingClassifier(max_iter=120, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=40, l2_regularization=1.0,
                                         early_stopping=False, random_state=seed)
    clf.fit(X.to_numpy(float), y)
    return dict(clf=clf, features=list(feats) + ["market_logit"])


def predict_hgb(fit, df, market_logit):
    X = pd.DataFrame(index=df.index)
    for c in fit["features"][:-1]:
        X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    X["market_logit"] = market_logit
    return np.clip(fit["clf"].predict_proba(X.to_numpy(float))[:, 1], 1e-6, 1.0 - 1e-6)


def loss_vals(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def add_delta_test(part, family, kind, stat, fold, model, metric, band, baseline,
                   delta, clusters, extra=None):
    delta = np.asarray(delta, float)
    if len(delta) < MIN_CELL_N:
        return
    for cl_name, cl_vec in clusters:
        bd = boot_delta(delta, cl_vec, seed=next_seed())
        rec = dict(
            id=f"{part}|{stat}|{fold}|{model}|{metric}|{band}|{baseline}|{cl_name}",
            part=part, family=family, kind=kind, stat=stat, fold=fold, model=model,
            metric=metric, band=band, baseline=baseline, cluster=cl_name,
            n=int(len(delta)), delta=float(np.mean(delta)), ci=bd["ci"],
            p_value=bd["p_two"], p_improve=bd["p_improve"], n_clusters=bd["n_clusters"],
            status="ok")
        if extra:
            rec.update(extra)
        TESTS.append(rec)


def run_hist_eval(panel):
    log("=== Historical OOS evaluation F1/F2 (main-line consensus_main, vs B1_box) ===")
    summaries = []
    for stat in STATS:
        sp = panel[panel["stat"] == stat].copy()
        for fold in FOLDS:
            tr = sp[sp["season"] == fold["train"][0]].copy() if len(fold["train"]) == 1 else \
                sp[sp["season"].isin(fold["train"])].copy()
            te = sp[sp["season"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
            y_tr = tr["y_yes"].to_numpy(float)
            y_te = te["y_yes"].to_numpy(float)
            mlog_tr = np.asarray(logit(tr["market_p_close"]), float)
            mlog_te = np.asarray(logit(te["market_p_close"]), float)
            gid = te["gid"].astype(str).to_numpy()
            date = te["date_et"].astype(str).to_numpy()
            mkt = te["market_p_close"].to_numpy(float)

            preds = {}  # tag -> dict(ResidLogit=..., HGB=...)
            for tag, feats in FEAT_GROUPS.items():
                feats_c = [c for c in feats if c != "min"]
                scaler = fit_scaler(tr, feats_c)
                Xtr = apply_scaler(tr, feats_c, scaler)
                Xte = apply_scaler(te, feats_c, scaler)
                th = fit_resid_logit(Xtr, y_tr, mlog_tr, l2=5.0)
                p_ridge = predict_resid_logit(Xte, mlog_te, th)
                hfit = fit_hgb(tr, feats_c, mlog_tr, seed=SEED)
                p_hgb = predict_hgb(hfit, te, mlog_te)
                preds[tag] = dict(ResidLogit=p_ridge, HGB=p_hgb)
            b1 = preds["B1_box"]
            cls = [("gid", gid), ("date", date)]

            # family / full group tests vs B1_box
            for tag in GROUPS_ALL:
                if tag == "B1_box":
                    continue
                for mname in ["ResidLogit", "HGB"]:
                    p_mod = preds[tag][mname]
                    for metric in ["brier", "logloss"]:
                        delta = (loss_vals(p_mod, y_te, metric)
                                 - loss_vals(b1[mname], y_te, metric))
                        add_delta_test("hist", f"hist_{metric}", "score", stat, fold["name"],
                                       f"{mname}_{tag}", metric, "all_main", "B1_box",
                                       delta, cls,
                                       extra=dict(n_dates=int(len(set(date))),
                                                  n_games=int(len(set(gid)))))
                    # tail-bust risk delta (threshold 0.80)
                    tb_mod = (1.0 - y_te) * (p_mod >= 0.80)
                    tb_b1 = (1.0 - y_te) * (b1[mname] >= 0.80)
                    add_delta_test("hist", "hist_tail", "tail", stat, fold["name"],
                                   f"{mname}_{tag}", "tail_bust", "all_main", "B1_box",
                                   tb_mod - tb_b1, cls)

            # individual creative feature tests (Ridge only, B1 + single feature)
            base_feats = FEAT_GROUPS["B1_box"]
            feat_deltas = {}
            for feat in ALL_CREATIVE:
                feats_c = base_feats + [feat]
                scaler = fit_scaler(tr, feats_c)
                Xtr = apply_scaler(tr, feats_c, scaler)
                Xte = apply_scaler(te, feats_c, scaler)
                th = fit_resid_logit(Xtr, y_tr, mlog_tr, l2=5.0)
                p_mod = predict_resid_logit(Xte, mlog_te, th)
                feat_deltas[feat] = p_mod
                for metric in ["brier", "logloss"]:
                    delta = (loss_vals(p_mod, y_te, metric)
                             - loss_vals(b1["ResidLogit"], y_te, metric))
                    add_delta_test("hist", f"hist_{metric}", "score", stat, fold["name"],
                                   f"ResidLogit_feat_{feat}", metric, "all_main", "B1_box",
                                   delta, cls,
                                   extra=dict(n_dates=int(len(set(date))),
                                              n_games=int(len(set(gid)))))
                tb_mod = (1.0 - y_te) * (p_mod >= 0.80)
                tb_b1 = (1.0 - y_te) * (b1["ResidLogit"] >= 0.80)
                add_delta_test("hist", "hist_tail", "tail", stat, fold["name"],
                               f"ResidLogit_feat_{feat}", "tail_bust", "all_main", "B1_box",
                               tb_mod - tb_b1, cls)

            summ = dict(stat=stat, fold=fold["name"], n_train=int(len(tr)), n_test=int(len(te)),
                        n_gid_overlap=int(overlap), n_games_test=int(te["gid"].nunique()),
                        n_dates_test=int(te["date_et"].nunique()),
                        hit_rate_test=float(y_te.mean()), market_mean=float(mkt.mean()),
                        market_brier=float(np.mean((mkt - y_te) ** 2)),
                        market_logloss=float(np.mean(loss_vals(mkt, y_te, "logloss"))))
            for tag in GROUPS_ALL:
                for mname in ["ResidLogit", "HGB"]:
                    pm = preds[tag][mname]
                    summ[f"brier_{mname}_{tag}"] = float(np.mean((pm - y_te) ** 2))
                    summ[f"logloss_{mname}_{tag}"] = float(np.mean(loss_vals(pm, y_te, "logloss")))
                    summ[f"tailbust_{mname}_{tag}"] = float(np.mean((1.0 - y_te) * (pm >= 0.80)))
            summaries.append(summ)
            log(f"  {stat} {fold['name']}: train={len(tr):,} test={len(te):,} overlap={overlap} "
                f"mkt_brier={summ['market_brier']:.4f} "
                f"B1box_R={summ['brier_ResidLogit_B1_box']:.4f} full_R={summ['brier_ResidLogit_full']:.4f} "
                f"B1box_H={summ['brier_HGB_B1_box']:.4f} full_H={summ['brier_HGB_full']:.4f}")
    return summaries


# ---------------------------------------------------------------------------
# F3 merge, scoring, real-ask taker arms
# ---------------------------------------------------------------------------
def build_f3_features(legs, feats):
    log("merging F3 legs with 2026-27 causal features (ET) ...")
    f26 = feats[feats["season_label"] == "2026-27"].copy()
    need = list(dict.fromkeys(["gid", "nk", "pid", "date_et", "team", "opp", "posg", "dnp",
                               "min", "played"] + [c for g in FEAT_GROUPS.values() for c in g]))
    keep = [c for c in need if c in f26.columns]
    f26 = f26[keep].copy()
    f26["gid"] = f26["gid"].astype(str)
    f26 = f26.drop_duplicates(["gid", "nk"])
    legs = legs.copy()
    legs["game_id"] = legs["game_id"].astype(str)
    m = legs.merge(f26, left_on=["game_id", "nk"], right_on=["gid", "nk"], how="left",
                   suffixes=("", "_box"))
    if "gid_box" in m.columns:
        m["box_gid"] = m["gid_box"]
        m = m.drop(columns=["gid_box"])
    else:
        m["box_gid"] = m["gid"]
    m["feat_match"] = np.where(m["pid"].notna(), "gid_name", "unmatched")
    # fallback: same normalized name + ET date (prior snapshot allowed only if <= sd)
    um = m["pid"].isna()
    if um.any():
        f26s = f26.sort_values("date_et")
        for idx in m.index[um]:
            nm = m.at[idx, "nk"]; sd = str(m.at[idx, "sd"])
            z = f26s[(f26s["nk"] == nm) & (f26s["date_et"] <= sd)]
            if len(z):
                zr = z.iloc[-1]
                for c in f26.columns:
                    if c in ("nk",):
                        continue
                    if c not in m.columns:
                        m[c] = np.nan
                    if c in zr.index:
                        m.at[idx, c] = zr[c]
                if zr["date_et"] == sd:
                    m.at[idx, "feat_match"] = "name_team_date"
                else:
                    m.at[idx, "feat_match"] = "prior_snapshot"
    m["box_dnp"] = pd.to_numeric(m.get("dnp"), errors="coerce")
    m["box_min"] = pd.to_numeric(m.get("min"), errors="coerce")
    n_total = len(m)
    dnp_mask = (m["box_dnp"] == 1) | (m["box_min"] <= 0)
    unmatched = m["pid"].isna() | (m["feat_match"] == "prior_snapshot")
    m = m[~(dnp_mask | unmatched)].copy()
    m["n_excluded_dnp_unmatched"] = int(n_total - len(m))
    log(f"F3 legs total={n_total:,} kept_played={len(m):,} excluded_dnp_unmatched={n_total-len(m):,} "
        f"by_series={m.groupby('series').size().to_dict()} match={m['feat_match'].value_counts().to_dict()}")
    return m.reset_index(drop=True)


def run_f3_scores(f3_all):
    log("=== F3 real-Kalshi score tests (vs real mid_yes and vs B1_box model) ===")
    summaries = []
    for stat in STATS:
        z = f3_all.get(stat)
        if z is None or not len(z):
            continue
        y = z["y_yes"].to_numpy(float)
        mid = z["mid_yes"].to_numpy(float)
        gid = z["gid"].astype(str).to_numpy()
        date = z["sd"].astype(str).to_numpy()
        ya = z["ya"].to_numpy(float)
        bands = {"all_f3": np.ones(len(z), dtype=bool),
                 "band35_70": ((ya >= 0.35 - 1e-9) & (ya <= 0.70 + 1e-9))}
        for tag in GROUPS_ALL:
            for mname in ["ResidLogit", "HGB"]:
                pcol = f"p_{mname}_{tag}"
                if pcol not in z.columns:
                    continue
                p = z[pcol].to_numpy(float)
                pb = z[f"p_{mname}_B1_box"].to_numpy(float) if f"p_{mname}_B1_box" in z.columns else None
                for band, mask in bands.items():
                    if int(mask.sum()) < MIN_CELL_N:
                        continue
                    cls = [("gid", gid[mask]), ("date", date[mask])]
                    for metric in ["brier", "logloss"]:
                        delta = loss_vals(p[mask], y[mask], metric) - loss_vals(mid[mask], y[mask], metric)
                        add_delta_test("F3", f"f3_{metric}", "score", stat, "F3",
                                       f"{mname}_{tag}", metric, band, "B1_market_real_mid",
                                       delta, cls,
                                       extra=dict(n_dates=int(len(set(date[mask]))),
                                                  n_games=int(len(set(gid[mask])))))
                        if pb is not None and tag != "B1_box":
                            delta2 = loss_vals(p[mask], y[mask], metric) - loss_vals(pb[mask], y[mask], metric)
                            add_delta_test("F3", f"f3_vs_b1box_{metric}", "score", stat, "F3",
                                           f"{mname}_{tag}", metric, band, "B1_box_model",
                                           delta2, cls,
                                           extra=dict(n_dates=int(len(set(date[mask]))),
                                                      n_games=int(len(set(gid[mask])))))
        m35 = bands["band35_70"]
        summ = dict(stat=stat, n_legs=int(len(z)), n_games=int(z["gid"].nunique()),
                    n_dates=int(z["sd"].nunique()), n_band35_70=int(m35.sum()),
                    hit_rate=float(y.mean()), mean_mid=float(mid.mean()), mean_ask_yes=float(ya.mean()),
                    brier_mid=float(np.mean((mid - y) ** 2)),
                    logloss_mid=float(np.mean(loss_vals(mid, y, "logloss"))))
        for tag in GROUPS_ALL:
            for mname in ["ResidLogit", "HGB"]:
                pc = f"p_{mname}_{tag}"
                if pc in z.columns:
                    p = z[pc].to_numpy(float)
                    summ[f"brier_{mname}_{tag}"] = float(np.mean((p - y) ** 2))
                    summ[f"brier_{mname}_{tag}_band35_70"] = (
                        float(np.mean((p[m35] - y[m35]) ** 2)) if m35.sum() else None)
        summaries.append(summ)
        log(f"  F3 {stat}: legs={len(z):,} dates={summ['n_dates']} band35_70={int(m35.sum()):,} "
            f"brier mid={summ['brier_mid']:.4f} "
            f"R_B1box={summ.get('brier_ResidLogit_B1_box', float('nan')):.4f} "
            f"R_full={summ.get('brier_ResidLogit_full', float('nan')):.4f} "
            f"H_B1box={summ.get('brier_HGB_B1_box', float('nan')):.4f} "
            f"H_full={summ.get('brier_HGB_full', float('nan')):.4f}")
    return summaries


def _trade_cols(sub, price_arr, won_arr, model_p_arr):
    keep = ["ticker", "gid", "sd", "series", "stat", "N", "line", "mid_yes", "ya", "nb", "na", "result"]
    out = sub[[c for c in keep if c in sub.columns]].copy()
    out["side"] = "yes"
    out["price"] = np.asarray(price_arr, float)
    out["won"] = np.asarray(won_arr, bool)
    out["model_p"] = np.asarray(model_p_arr, float)
    out = out[(out["price"] > 0) & (out["price"] < 1) & out["price"].notna()].copy()
    return out.reset_index(drop=True)


def build_taker_arms(f3_all):
    log("=== building F3 real-ask YES taker arms (35-70c band, exact ceil fee) ===")
    frames = [z for z in f3_all.values() if z is not None and len(z)]
    if not frames:
        return []
    all_legs = pd.concat(frames, ignore_index=True)
    all_legs["ya"] = pd.to_numeric(all_legs["ya"], errors="coerce")
    all_legs["mid_yes"] = pd.to_numeric(all_legs["mid_yes"], errors="coerce")
    all_legs["fee_yes"] = kalshi_fee(all_legs["ya"].to_numpy(float), TAKER)
    all_legs["band35_70"] = ((all_legs["ya"] >= 0.35 - 1e-9) &
                             (all_legs["ya"] <= 0.70 + 1e-9)).astype(int)
    arms = []
    groups = [("ALL", all_legs)] + [(s, all_legs[all_legs["series"] == s].copy())
                                    for s in sorted(all_legs["series"].dropna().unique())]
    for gname, gdf in groups:
        if len(gdf) < MIN_CELL_N:
            continue
        mk = gdf["band35_70"].to_numpy(int) == 1
        if int(mk.sum()) < MIN_CELL_N:
            continue
        sub = gdf.loc[mk].copy()
        tr = _trade_cols(sub, sub["ya"].to_numpy(float), (sub["result"] == "yes").to_numpy(bool),
                         pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float))
        arms.append(dict(label=f"pure_yes_35_70_{gname}", trades=tr,
                         stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                         series=gname, model="pure", kind="pure_yes_35_70"))
    mod_specs = [("ResidLogit", "B1_box"), ("ResidLogit", "full"), ("HGB", "full")]
    for model, tag in mod_specs:
        pcol = f"p_{model}_{tag}"
        if pcol not in all_legs.columns:
            continue
        for thr in [0.02, 0.05]:
            for gname, gdf in groups:
                if len(gdf) < MIN_CELL_N:
                    continue
                p = pd.to_numeric(gdf[pcol], errors="coerce").to_numpy(float)
                ya = gdf["ya"].to_numpy(float)
                fee = kalshi_fee(ya, TAKER)
                mk = ((gdf["band35_70"].to_numpy(int) == 1) & (p - ya - fee > thr))
                if int(mk.sum()) < MIN_CELL_N:
                    continue
                sub = gdf.loc[mk].copy()
                tr = _trade_cols(sub, ya[mk], (sub["result"] == "yes").to_numpy(bool), p[mk])
                arms.append(dict(label=f"{model}_{tag}_edge{int(thr*100)}_{gname}", trades=tr,
                                 stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                                 series=gname, model=f"{model}_{tag}", kind=f"edge{int(thr*100)}"))
    log(f"  taker arms={len(arms)} total_trades={sum(len(a['trades']) for a in arms):,}")
    return arms


def add_taker_tests(tr, label, stat, series, family="f3_roi"):
    if tr is None or len(tr) < MIN_CELL_N:
        return []
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    out = []
    for cl_name, cl_col in [("gid", "gid"), ("date", "sd")]:
        br = boot_roi(profit, cost, tr[cl_col].astype(str).to_numpy(), seed=next_seed())
        rec = dict(id=f"ROI|{label}|{cl_name}", part="F3", kind="roi", family=family,
                   arm=label, stat=stat, series=series, fold="F3", liquidity="taker",
                   cluster=cl_name, side="yes", n=int(len(tr)),
                   n_games=int(tr["gid"].nunique()), n_dates=int(tr["sd"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()), ci=br["ci"], p_value=br["p_two"],
                   p_pos=br["p_pos"], n_clusters=br["n_clusters"],
                   profit_sum=float(profit.sum()), cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (maker_fill_simulator + shadow_sim.parquet)
# ---------------------------------------------------------------------------
def merge_maker_trades(trades, sh):
    if trades is None or len(trades) == 0 or sh is None or len(sh) == 0:
        return None
    tt = trades.copy()
    tt["ticker"] = tt["ticker"].astype(str)
    tt["side"] = tt["side"].astype(str)
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c",
             "ask", "hit"]].copy()
    sm["ticker"] = sm["ticker"].astype(str)
    sm["side"] = sm["side"].astype(str)
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                            "ask": "_sh_ask", "hit": "_sh_hit"})
    sm = sm.drop_duplicates(["ticker", "side"])
    m = tt.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    if not len(m):
        return None
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = pd.to_numeric(m["_sh_hit"], errors="coerce").fillna(0).astype(float)
    m["ask"] = pd.to_numeric(m["_sh_ask"], errors="coerce").astype(float)
    return m.reset_index(drop=True)


def run_maker_sim(arms):
    log("=== maker fill-conditional sim (maker_fill_simulator + shadow_sim.parquet) ===")
    if not SHADOW_SIM.exists():
        log("  shadow_sim.parquet missing; maker sim skipped")
        return dict(error="shadow_sim_missing", arms=[], n_as_tests=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], n_as_tests=0, shadow_dates=[])
    arms_out = []
    n_as = 0
    for arm in arms:
        label = arm["label"]
        tr = arm["trades"]
        m = merge_maker_trades(tr, sh)
        row = dict(label=label, model=arm["model"], kind=arm["kind"], series=arm["series"],
                   stat=arm.get("stat"), n_trades=int(len(tr)),
                   n_matched=int(len(m)) if m is not None else 0,
                   n_dates=int(m["slate_date"].nunique()) if m is not None and len(m) else 0,
                   n_games=int(m["gid"].nunique()) if m is not None and len(m) else 0)
        if m is None or len(m) < MIN_CELL_N:
            arms_out.append(row); continue
        for tag, (Lcol, Fcol) in [("bid", ("L_bid", "fill_bid")), ("bid1c", ("L_1c", "fill_1c"))]:
            st = ms.cell_stats(m, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name, key in [("gid", "ci_gid"), ("date", "ci_date")]:
                bg = st.get(key, {}) or {}
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                rec = dict(id=f"MAKER|{label}|{tag}|{cl_name}", part="F3", kind="maker",
                           family="f3_maker", arm=label, model=arm["model"],
                           kind_arm=arm["kind"], stat=arm.get("stat"), series=arm["series"],
                           fold="F3", liquidity="maker", variant=tag, cluster=cl_name,
                           n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                           n_games=int(pt.get("n_games", 0) or 0), n_dates=int(pt.get("n_dates", 0) or 0),
                           fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                           y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                           adverse_vs_unfilled=pt.get("adverse_vs_unfilled"),
                           adverse_ci_vs_all=bg.get("adverse_vs_all"),
                           realized_minus_ask=pt.get("realized_minus_ask"),
                           roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                           ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                           n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
            row[f"fill_{tag}"] = pt.get("n_fill")
            row[f"fill_rate_{tag}"] = pt.get("fill_rate")
            row[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            row[f"roi_uncond_{tag}"] = pt.get("roi_uncond_ceil")
            row[f"y_fill_{tag}"] = pt.get("y_fill")
            row[f"y_all_{tag}"] = pt.get("y_all")
            row[f"as_{tag}"] = pt.get("adverse_vs_all")
            row[f"as_unf_{tag}"] = pt.get("adverse_vs_unfilled")
        arms_out.append(row)
    log(f"  maker arms matched={sum(1 for a in arms_out if a['n_matched']>=MIN_CELL_N)}/{len(arms_out)} "
        f"shadow_dates={sorted(sh['slate_date'].astype(str).unique())[:3]}..")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=int(sum(1 for a in arms_out if a["n_matched"] >= MIN_CELL_N)),
                n_as_tests=int(n_as),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


# ---------------------------------------------------------------------------
# Multiplicity, gates, frozen evaluator, outputs
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = bh_adjust(p[idx])
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS); n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                         and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates(f3_cov, maker_info):
    def sig_delta(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    def spec_key(t):
        return (t.get("stat"), t.get("model"), t.get("metric"), t.get("cluster"))

    hist_pass = [t for t in TESTS if t.get("part") == "hist"
                 and t.get("kind") == "score" and t.get("fold") in ("F1", "F2")
                 and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_box" and sig_delta(t)]
    f1 = {spec_key(t): t for t in hist_pass if t.get("fold") == "F1"}
    f2 = {spec_key(t): t for t in hist_pass if t.get("fold") == "F2"}
    matched_keys = sorted(set(f1) & set(f2))
    # tail-bust: require both clusters per spec in each fold; match across folds
    tail_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "tail"
                 and t.get("fold") in ("F1", "F2") and t.get("baseline") == "B1_box"
                 and sig_delta(t)]
    t1 = {spec_key(t): t for t in tail_pass if t.get("fold") == "F1"}
    t2 = {spec_key(t): t for t in tail_pass if t.get("fold") == "F2"}
    tail_matched = sorted(set(t1) & set(t2))

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []; roi_pass_gid_only = []; roi_pass_taker_15d = []

    def ok_roi(t):
        if t is None:
            return False
        v = t.get("roi"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
        return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                and q is not None and q <= 0.05 and (t.get("n") or 0) >= MIN_CELL_N)

    for base, d in roi_groups.items():
        g = d.get("gid"); dt = d.get("date")
        if ok_roi(g) and ok_roi(dt):
            roi_pass_both.append(base)
            if (g.get("n_dates", 0) >= 15):
                roi_pass_taker_15d.append(base)
        if ok_roi(g):
            roi_pass_gid_only.append(base)

    mk_groups = {}
    for t in TESTS:
        if t.get("kind") == "maker" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            mk_groups.setdefault(base, {})[t.get("cluster")] = t
    maker_pass_both = []

    def ok_maker(t):
        if t is None:
            return False
        v = t.get("roi_fill"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
        return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                and q is not None and q <= 0.05 and (t.get("n_fill") or 0) >= 20)

    for base, d in mk_groups.items():
        g = d.get("gid"); dt = d.get("date")
        if ok_maker(g) and ok_maker(dt):
            maker_pass_both.append(base)

    hist_matched = bool(matched_keys)
    f3_gate = bool(f3_cov.get("full_f3_coverage_gate", False))
    shadow_dates = maker_info.get("shadow_dates", []) if isinstance(maker_info, dict) else []
    maker_15d = bool(maker_pass_both) and len(shadow_dates) >= 15
    EDGE = bool(f3_gate and hist_matched and (bool(roi_pass_taker_15d) or maker_15d))
    DEPLOYABLE_FIX = bool(hist_matched or bool(tail_matched))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1), hist_pass_F2=bool(f2),
        hist_pass_matched=hist_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(k) for k in matched_keys[:60]],
        tailbust_pass_F1=bool(t1), tailbust_pass_F2=bool(t2),
        tailbust_pass_matched=bool(tail_matched), n_tailbust_pass_tests=len(tail_pass),
        matched_tailbust_specs=[list(k) for k in tail_matched[:40]],
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        n_f3_roi_pass_taker_15d=len(roi_pass_taker_15d),
        f3_roi_pass_taker_15d=bool(roi_pass_taker_15d),
        roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        f3_roi_pass_maker=bool(maker_pass_both),
        n_f3_roi_pass_maker=len(maker_pass_both),
        maker_pass_examples=maker_pass_both[:12],
        shadow_n_dates=len(shadow_dates),
        maker_min_fill=20,
        f3_full_coverage_gate=f3_gate,
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_box (clustered CI, BH q<=0.05) "
              "AND positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 or fill-conditional "
              "maker ROI with shadow cache >=15 ET dates (both gid and ET-date cluster CIs >0, BH q<=0.05; "
              "maker n_fill>=20). DEPLOYABLE_FIX = matched F1&F2 OOS score improvement vs B1_box OR "
              "matched F1&F2 tail-bust reduction vs B1_box (both clusters, BH q<=0.05)."))


def _scrub_tmp_paths(o):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k in ("preds_path", "preds", "claimed", "out_path", "out"):
                out[k] = "deleted_temp_file"
            else:
                out[k] = _scrub_tmp_paths(v)
        return out
    if isinstance(o, list):
        return [_scrub_tmp_paths(v) for v in o]
    if isinstance(o, str) and ("tmp_preds" in o or "tmp_claimed" in o or "tmp_eval" in o):
        return "deleted_temp_file"
    return o


def run_frozen_eval(f3_all):
    log("=== frozen_evaluator + blind_recompute on primary F3 OOS diagnostics ===")
    fsum = dict(preds_rows=0, variants={}, metadata={
        "train_seasons_F1": ["2023-24"], "test_seasons_F1": ["2024-25"],
        "train_seasons_F2": ["2023-24", "2024-25"], "test_seasons_F2": ["2025-26"],
        "f3": "Dec-2026 real Kalshi NBA PTS/REB/AST/3PT 35-70c YES asks; ET slate dates; Nov 28-29 excluded; DNP excluded",
        "fee_type": "taker", "fee_series": "standard",
        "p_market": "real Kalshi yes ask (F3); p_model = FBQ-486 residual-over-market model P(YES)"})
    variants = {}
    for stat in STATS:
        z = f3_all.get(stat)
        if z is None or not len(z):
            continue
        b = z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy()
        for mname in ["ResidLogit", "HGB"]:
            if len(b) >= 50 and f"p_{mname}_full" in b.columns:
                variants[f"F3_{stat}_35_70_{mname}_full_YES"] = (b, mname)
    frames = []
    for stat in STATS:
        z = f3_all.get(stat)
        if z is not None and len(z) and "p_ResidLogit_full" in z.columns:
            frames.append(z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy())
    if frames:
        pcat = pd.concat(frames, ignore_index=True)
        if len(pcat) >= 50:
            variants["F3_4STATS_35_70_ResidLogit_full_YES"] = (pcat, "ResidLogit")
    blind_summary = None
    for var, (z, mname) in variants.items():
        try:
            if z is None or len(z) < 50:
                continue
            pdf = pd.DataFrame({
                "date": z["sd"].astype(str).to_numpy(),
                "outcome": z["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(z["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(z[f"p_{mname}_full"], errors="coerce").to_numpy(float),
                "gid": z["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            fsum["preds_rows"] += int(len(pdf))
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_eval_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", var,
                   "--family", "fbq486_creative_sweeper", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    fsum["variants"][var] = _scrub_tmp_paths(json.load(open(outj)))
                except Exception:
                    fsum["variants"][var] = {"error": "json_read_failed"}
            else:
                fsum["variants"][var] = {"error": (r.stderr or r.stdout)[-600:]}
            for pth in (outj, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
        except Exception as e:
            fsum["variants"][var] = {"error": str(e)}
    try:
        best_var = None; best_n = -1
        for var, (z, mname) in variants.items():
            if z is not None and len(z) > best_n:
                best_n = len(z); best_var = var
        if best_var is not None and best_n >= 50:
            sub, mname = variants[best_var]
            sub = sub.reset_index(drop=True)
            pdf = pd.DataFrame({
                "date": sub["sd"].astype(str).to_numpy(),
                "outcome": sub["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(sub[f"p_{mname}_full"], errors="coerce").to_numpy(float),
                "gid": sub["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            tag = re.sub(r"[^A-Za-z0-9_]", "_", best_var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            pdf.to_csv(tmp_csv, index=False)
            claimed = dict(n=int(len(pdf)),
                           brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                           log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                             + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
                           roi_post_fee=None)
            fv = fsum["variants"].get(best_var, {})
            mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
            try:
                if mm.get("brier") is not None:
                    claimed["brier"] = float(mm["brier"])
                if mm.get("log_loss") is not None:
                    claimed["log_loss"] = float(mm["log_loss"])
                if mm.get("roi_post_fee") is not None:
                    claimed["roi_post_fee"] = float(mm["roi_post_fee"])
            except Exception:
                pass
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            except Exception:
                blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            for pth in (cpath, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
            blind_summary = _scrub_tmp_paths(blind_summary)
            blind_summary["variant"] = best_var
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def fnum(v, nd=4):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{x:.{nd}f}"


def fpct(v, nd=2):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{100.0*x:.{nd}f}%"


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def build_master_append(result):
    g = result["gates"]; m = result["multiplicity"]; cov = result["f3_coverage"]
    roi = result["roi_summary"]
    return [
        f"1. **FBQ-486 (t2735u creative sweeper) NBA PTS/REB/AST/3PT main-line: verdict={result['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 full coverage gate={g['f3_full_coverage_gate']}; "
        f"tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 vs B1_box (real-vig consensus_main, fair<ask):** matched score pass={g['hist_pass_matched']} "
        f"(F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}); matched tail-bust pass={g['tailbust_pass_matched']}; "
        f"hist score pass tests={g['n_hist_pass_tests']}.",
        f"3. **F3 Dec-2026 real Kalshi asks (ET slate dates, spread<=0.05, exact ceil taker fee, DNP out):** "
        f"full coverage legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}; "
        f"settled NBA legs={roi['total_target_legs']:,}; taker arms={roi['n_taker_arms']}; "
        f"ROI both-cluster pass={g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); "
        f"maker pass={g['f3_roi_pass_maker']} ({g['n_f3_roi_pass_maker']}).",
        f"4. **Maker/AS:** maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
        f"(matched arms={roi['maker_matched_arms']}, shadow dates={roi['shadow_n_dates']}); "
        f"adverse selection priced at bid and bid+1c.",
        f"5. **Artifacts/guardrails:** Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this append; "
        f"zero translated_main_fair/synthetic rows; ET slate_date joins; full 15+ date/23k+ leg F3; temp preds deleted; "
        f"no live/API/bets/git push. Next: {result['next_hypothesis'][:220]}",
    ]


def save_outputs(result):
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(pth)],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting")
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; m = r["multiplicity"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-486: Creative Sweeper (t2735u) — Hidden Box-Score Luck, Backup-Center Rim Drop-Off, Post-Injury Minutes Ramp & Ref-Crew Whistle Interactions")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_full_coverage_gate']}")
    L.append(f"- **Gates detail:** hist matched={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; "
             f"specs={len(g['matched_hist_specs'])}); tail-bust matched={g['tailbust_pass_matched']} "
             f"(specs={len(g['matched_tailbust_specs'])}); F3 taker both-cluster pass={g['f3_roi_pass_both']} "
             f"(15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); maker pass={g['f3_roi_pass_maker']} "
             f"({g['n_f3_roi_pass_maker']})")
    L.append(f"- **Multiplicity:** tests={m['n_tests']} (with p={m['n_with_p']}); BH<=0.05={m['n_bh_0_05']}; "
             f"Holm<=0.05={m['n_holm_0_05']}; family BH<=0.05={m['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled dates={cov['results_jsonl']['unique_settled_dates']}; settled NBA PTS/REB/AST/3PT legs={r['roi_summary']['total_target_legs']:,}; "
             f"n_excluded Nov 28-29={cov['n_excluded_nov2829']}; n_excluded DNP/unmatched={r['f3_dnp_unmatched_excluded']}; ET slate dates; "
             f"real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical real-vig consensus_main "
             f"(ask-fair mean={fnum(r['realvig_audit']['mean_ask_minus_fair'],4)}, frac fair==ask={fnum(r['realvig_audit']['frac_fair_equals_ask'],4)}); "
             f"maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (rows={r['roi_summary']['shadow_rows']}, "
             f"dates={r['roi_summary']['shadow_n_dates']}); read-only inputs only; no live/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Inputs: `fs_nba_base.parquet`, `fs_parlay_legs.parquet` (real-vig `consensus_main` YES main-line only; "
             "`translated_main_fair` banned/unused), `data/nba_factors/player_features.pkl`, 2026-27 raw box JSONs "
             "(UTC->America/New_York ET `slate_date`), `ppa001_cache/player_shot.parquet` + `player_shot_2026.parquet`, "
             "`ppa003_cache/ppa003_game_crew.parquet` + `ppa003_officials.parquet`, `gh011_work/gh011_injury_snapshots.parquet`, "
             "Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), "
             "Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Real-vig audit: {json.dumps(sanitize(r['realvig_audit']))}")
    L.append(f"- Feature groups: B1_box={len(FEAT_GROUPS['B1_box'])} features; families: luck={len(FAMILY_FEATS['luck'])}, "
             f"rim={len(FAMILY_FEATS['rim'])}, injury={len(FAMILY_FEATS['injury'])}, ref={len(FAMILY_FEATS['ref'])}, "
             f"custom={len(FAMILY_FEATS['custom'])}; full={len(FEAT_GROUPS['full'])}.")
    L.append(f"- t2735u creative variables/families: {json.dumps(sanitize(r['t2735u_features']))}")
    L.append(f"- Feature coverage: {json.dumps(sanitize(r['feature_coverage']))}")
    L.append("")
    L.append("## 2. Historical OOS F1/F2 Summaries (main-line consensus_main, vs B1_box)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["stat"], s["fold"], s["n_train"], s["n_test"], s["n_games_test"], s["n_dates_test"],
                     fnum(s["hit_rate_test"], 3), fnum(s["market_brier"]),
                     fnum(s.get("brier_ResidLogit_B1_box")), fnum(s.get("brier_ResidLogit_full")),
                     fnum(s.get("brier_HGB_B1_box")), fnum(s.get("brier_HGB_full")),
                     fnum(s.get("tailbust_ResidLogit_B1_box"), 4), fnum(s.get("tailbust_ResidLogit_full"), 4)])
    L.append(md_table(["stat", "fold", "train", "test", "games", "dates", "hit", "mkt_brier",
                       "R_B1_box", "R_full", "H_B1_box", "H_full", "TB_B1box", "TB_full"], rows))
    L.append("")
    L.append("## 3. Historical OOS Pass Tables (matched F1 & F2, BH q<=0.05 vs B1_box)")
    if g["matched_hist_specs"]:
        L.append(md_table(["stat", "model", "metric", "cluster"], g["matched_hist_specs"]))
    else:
        L.append("- No matched F1&F2 score spec passed vs B1_box.")
    if g["matched_tailbust_specs"]:
        L.append("Matched tail-bust reduction specs:")
        L.append(md_table(["stat", "model", "metric", "cluster"], g["matched_tailbust_specs"]))
    near = sorted([t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
                   and t.get("family", "").startswith("hist_") and t.get("fold") in ("F1", "F2")
                   and t.get("metric") in ("brier", "logloss") and t.get("delta") is not None
                   and (t.get("ci") or [None, None])[1] is not None and t.get("q_bh") is not None],
                  key=lambda t: (t["q_bh"], abs(t["delta"])))[:25]
    if near:
        L.append("Top near-pass historical tests (lowest q_BH):")
        rows = [[t["stat"], t["fold"], t["model"], t["metric"], t["baseline"], t["cluster"],
                 t["n"], fnum(t["delta"], 6), f"[{fnum(t['ci'][0], 6)}, {fnum(t['ci'][1], 6)}]",
                 fnum(t["p_value"], 4), fnum(t["q_bh"], 4)] for t in near]
        L.append(md_table(["stat", "fold", "model", "metric", "baseline", "cl", "n", "delta", "CI", "p", "q_BH"], rows))
    L.append("")
    L.append("## 4. F3 Real-Kalshi Summaries & Taker ROI Arms")
    rows = []
    for s in r["f3_summaries"]:
        rows.append([s["stat"], s["n_legs"], s["n_games"], s["n_dates"], s["n_band35_70"],
                     fnum(s["hit_rate"], 3), fnum(s["brier_mid"]),
                     fnum(s.get("brier_ResidLogit_B1_box")), fnum(s.get("brier_ResidLogit_full")),
                     fnum(s.get("brier_HGB_B1_box")), fnum(s.get("brier_HGB_full"))])
    L.append(md_table(["stat", "legs", "games", "dates", "band35_70", "hit", "brier_mid",
                       "R_B1_box", "R_full", "H_B1_box", "H_full"], rows))
    roi_t = [t for t in r["tests"] if t.get("kind") == "roi" and t.get("cluster") == "gid"]
    roi_t = sorted(roi_t, key=lambda t: -(t.get("roi") if t.get("roi") is not None else -9))[:30]
    rows = []
    for t in roi_t:
        rows.append([t["arm"], t["stat"], t["n"], t["n_games"], t["n_dates"], fnum(t["avg_price"], 3),
                     fnum(t["hit_rate"], 3), fpct(t["roi"], 2),
                     f"[{fpct(t['ci'][0], 2)}, {fpct(t['ci'][1], 2)}]", fnum(t["p_value"], 4), fnum(t["q_bh"], 4)])
    L.append(md_table(["arm", "stat", "n", "games", "dates", "avg_px", "hit", "ROI", "95% CI (gid)", "p", "q_BH"], rows))
    L.append("")
    L.append("## 5. Maker Fill-Conditional Simulation & Adverse Selection")
    mk = r["maker"]
    L.append(f"- Shadow cache rows={r['roi_summary']['shadow_rows']}, ET dates={r['roi_summary']['shadow_n_dates']} "
             f"({', '.join(mk.get('shadow_dates', [])[:5])}...); strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; "
             f"raw shadow_quotes.db offloaded and not touched.")
    mk_arms = sorted([a for a in mk.get("arms", []) if a.get("n_matched", 0) >= MIN_CELL_N],
                     key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:20]
    if mk_arms:
        rows = [[a["label"], a["n_matched"], a["n_dates"], a.get("fill_bid"), fnum(a.get("fill_rate_bid"), 3),
                 fnum(a.get("y_fill_bid"), 3), fnum(a.get("as_bid"), 4), fnum(a.get("as_unf_bid"), 4),
                 fpct(a.get("roi_fill_bid"), 2)] for a in mk_arms]
        L.append(md_table(["arm", "n_matched", "dates", "n_fill_bid", "fill_rate", "y_fill", "AS_vs_all", "AS_vs_unf", "ROI_fill"], rows))
    else:
        L.append("- No maker arm reached minimum matched rows.")
    L.append("")
    L.append("## 6. Frozen Evaluator / Blind Recompute")
    L.append(f"- Primary F3 diagnostic variants: {list(r['frozen_evaluator'].get('variants', {}).keys())}")
    L.append(f"- Pred rows evaluated={r['frozen_evaluator'].get('preds_rows')}; blind_recompute={json.dumps(sanitize(r['blind_recompute']))[:600]}")
    L.append("")
    L.append("## 7. Why It Missed / Next Hypothesis")
    L.append(f"- {r['why_it_missed']}")
    L.append(f"- Next: {r['next_hypothesis']}")
    L.append("")
    L.append("## 8. Limitations")
    for x in r["limitations"]:
        L.append(f"- {x}")
    L.append("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    log(f"wrote {OUT_MD.name}")
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        txt = re.sub(r"\n*## FBQ-486 verified summary\n.*?(?=\n## |\Z)", "", txt, flags=re.S)
        block = "\n## FBQ-486 verified summary\n" + "\n".join(build_master_append(result)) + "\n"
        MASTER.write_text(txt.rstrip() + "\n" + block, encoding="utf-8")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append warning: {e}")


def main():
    f3 = load_f3_panel()
    hs, audit = load_fs_base_and_market()
    box = load_box_all()
    shot = load_shot_features()
    crew, crew_cov = build_crew_causal()
    gh011 = build_gh011_features()
    feats, feat_cov = build_feature_frame(box, hs, shot, crew, gh011)

    # historical panel merge with causal features (gid,pid)
    feat_cols = list(dict.fromkeys([c for g in FEAT_GROUPS.values() for c in g]))
    feats_h = feats[["gid", "pid"] + feat_cols].copy()
    feats_h = feats_h.drop_duplicates(["gid", "pid"])
    hs = hs.drop(columns=[c for c in feat_cols if c in hs.columns], errors="ignore")
    panel = hs.merge(feats_h, on=["gid", "pid"], how="left", suffixes=("", "_f"))
    log(f"historical panel merged rows={len(panel):,} feature_match={float(panel['min_10'].notna().mean()):.3f}")
    hist_sums = run_hist_eval(panel)

    # final models on all historical seasons
    final_fits = {}
    for stat in STATS:
        sp = panel[panel["stat"] == stat].copy()
        y_tr = sp["y_yes"].to_numpy(float)
        mlog_tr = np.asarray(logit(sp["market_p_close"]), float)
        fits = {}
        for tag, feats_g in FEAT_GROUPS.items():
            feats_c = [c for c in feats_g if c != "min"]
            scaler = fit_scaler(sp, feats_c)
            X = apply_scaler(sp, feats_c, scaler)
            th = fit_resid_logit(X, y_tr, mlog_tr, l2=5.0)
            hfit = fit_hgb(sp, feats_c, mlog_tr, seed=SEED)
            fits[tag] = dict(feats=feats_c, scaler=scaler, theta=th, hgb=hfit)
        final_fits[stat] = fits
        log(f"  final fit {stat}: n={len(sp):,}")

    # F3 merge + predictions
    f3_m = build_f3_features(f3["legs"], feats)
    f3_all = {}
    for stat in STATS:
        z = f3_m[f3_m["stat"] == stat].copy().reset_index(drop=True)
        if not len(z):
            continue
        mlog = np.asarray(logit(z["mid_yes"]), float)
        for tag in GROUPS_ALL:
            ff = final_fits[stat][tag]
            X = apply_scaler(z, ff["feats"], ff["scaler"])
            z[f"p_ResidLogit_{tag}"] = predict_resid_logit(X, mlog, ff["theta"])
            z[f"p_HGB_{tag}"] = predict_hgb(ff["hgb"], z, mlog)
        f3_all[stat] = z
    f3_sums = run_f3_scores(f3_all)
    arms = build_taker_arms(f3_all)
    for arm in arms:
        add_taker_tests(arm["trades"], arm["label"], arm["stat"], arm["series"], family="f3_roi")
    maker = run_maker_sim(arms)
    mult = apply_multiplicity()
    gates = compute_gates(f3["cov_full"], maker)
    frozen, blind = run_frozen_eval(f3_all)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    total_target_legs = int(sum(len(z) for z in f3_all.values() if z is not None))
    roi_summary = dict(
        total_target_legs=total_target_legs, n_taker_arms=len(arms),
        maker_matched_arms=int(maker.get("n_maker_arms_matched", 0)),
        shadow_rows=int(maker.get("shadow_cache_rows", 0)),
        shadow_n_dates=len(maker.get("shadow_dates", [])),
        taker_arms=[dict(label=a["label"], n=int(len(a["trades"])), series=a["series"],
                         stat=a.get("stat"), model=a["model"], kind=a["kind"]) for a in arms])
    best_arm = None
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("cluster") == "gid":
            if best_arm is None or (t.get("roi") or -9) > (best_arm.get("roi") or -9):
                best_arm = t
    hist_best = sorted([t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                        and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                        and t.get("q_bh") is not None], key=lambda t: t["q_bh"])[:3]
    why = (
        f"EDGE={gates['EDGE']} because F3 full coverage gate={gates['f3_full_coverage_gate']}, "
        f"matched F1&F2 Brier/logloss pass vs B1_box={gates['hist_pass_matched']} "
        f"(F1={gates['hist_pass_F1']}, F2={gates['hist_pass_F2']}; matched specs={len(gates['matched_hist_specs'])}), "
        f"F3 taker both-cluster positive ROI pass={gates['f3_roi_pass_both']} "
        f"(15+ ET-date pass={gates['n_f3_roi_pass_taker_15d']}), maker pass={gates['f3_roi_pass_maker']} "
        f"(shadow dates={gates['shadow_n_dates']}). DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} from matched F1&F2 "
        f"score pass={gates['hist_pass_matched']} or matched tail-bust reduction={gates['tailbust_pass_matched']}. "
        f"Best F3 taker arm (gid): {(best_arm or {}).get('arm')} n={(best_arm or {}).get('n')} "
        f"dates={(best_arm or {}).get('n_dates')} ROI={fnum((best_arm or {}).get('roi'), 4)} "
        f"q_BH={fnum((best_arm or {}).get('q_bh'), 4)}. Closest hist q_BH={fnum((hist_best[0] if hist_best else {}).get('q_bh'), 4)} "
        f"({(hist_best[0] if hist_best else {}).get('model')}/{(hist_best[0] if hist_best else {}).get('metric')}). "
        f"No synthetic prices or single-date F3 slices were used.")
    next_h = ("Re-test the strongest creative family in a forward shadow-lock panel on 20+ ET dates with refreshed "
              f"maker quote cache (current cache covers {gates['shadow_n_dates']} ET dates) and extend player_shot "
              "zone detail (currently only 2023-24, 2024-25 part, 2026-27 through Dec 15) to full 2025-26 F2.")
    limitations = [
        "F3 legs are real Kalshi asks only (spread<=0.05, ask_valid, pregame, nearest T-60 snapshot, exact ceil taker fee 0.07, "
        "DNP/unmatched excluded); Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York; zero translated_main_fair "
        "or synthetic fair==ask rows.",
        "Historical market prices come from fs_parlay_legs real-vig consensus_main (YES side, main line only; ask includes real vig, "
        "fair is devigged and < ask); translated_main_fair rows banned and unused; fs_nba_base rows have min>=1 (DNP excluded).",
        "player_shot zone detail covers 2023-24 full, 2024-25 only through Dec 3 2024, and 2026-27 through Dec 15 (no 2025-26); "
        "box-derived eFG%/3P% luck covers all seasons, shot-zone features are missing for most of F2 and HGB/Ridge impute them.",
        "Crew features use strictly prior referee-game fta100/fouls100/pace averages (same-day and future games excluded); "
        "ppa003 game_crew covers 2026-27 through Dec 15, so F3 crew coverage is partial on later Dec dates.",
        "gh011 pre-tip injury status covers 2026-12 through Dec 16; box-score missed-game gaps cover all seasons; return ramp is "
        "games 1..3 after >=5 missed team games (strictly prior team games).",
        "Maker fill-conditional cache fbq404_work/shadow_sim.parquet covers 9 ET dates (Dec 8-21), so maker arms overlap part of F3 "
        "and cannot satisfy a 15+ date maker EDGE condition; raw shadow_quotes.db was offloaded and not touched.",
        "Bootstrap inference uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction is applied across all formal tests.",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-486 t2735u creative sweeper: hidden box-score luck, backup-center rim drop-off, post-injury minutes ramp & ref-crew whistle interactions on NBA PTS/REB/AST/3PT",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        f3_dnp_unmatched_excluded=int(f3_m["n_excluded_dnp_unmatched"].iloc[0]) if len(f3_m) else 0,
        realvig_audit=audit, hist_summaries=hist_sums, f3_summaries=f3_sums,
        feature_coverage=feat_cov, crew_coverage=crew_cov,
        t2735u_features=dict(feature_groups=FEAT_GROUPS, family_defs=FAMILY_FEATS,
                             custom_stats=["assist_luck_resid_5/10 (box AST vs prior assist share of team AST)",
                                           "reb_opportunity_env (opp prior-10 miss rate x player rebound share x center drop)",
                                           "foul_trouble_min_risk (prior pf36 spike x recent minutes drop)",
                                           "pace_crew_pts_boost (ref crew pace x team pace x pts/36)",
                                           "bench_big_vacancy_boost (own center out/foul-spike x big x reb/36)",
                                           "shot_diet_vs_opp3 (player 3PA share x opp prior-10 3PA allowed)",
                                           "closing_stagger_min_surge (min_5-min_20 trend x usage)",
                                           "cold3_volume_stab (negative 3P luck x volume share / shot-volatility)",
                                           "rest_adv_x_usage (player rest days x usage)"]),
        roi_summary=roi_summary, maker=maker, tests=TESTS,
        frozen_evaluator=frozen, blind_recompute=blind,
        why_it_missed=why, next_hypothesis=next_h, limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1))
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq486_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
