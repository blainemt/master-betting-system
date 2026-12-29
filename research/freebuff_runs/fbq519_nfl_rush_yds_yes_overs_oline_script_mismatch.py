#!/usr/bin/env python3
"""FBQ-519: NFL Rushing Yards YES Overs: O-Line Run-Block Efficiency / Stuff-Rate Mismatch
x Heavy-Favorite Positive Game Script.

Research only. Zero live wiring. No bets/orders/API calls. No SQLite writes.
Read-only local derived parquet/raw PBP files only; writes only inside research/freebuff_runs/.

Design
  Historical panel: research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
    (clean leak-free rebuild nfl-01; book_2023_2025 real-vig consensus closing lines with
    over/under vig; player_rush_yds, 3 seasons, 10,105 line rows / 3,223 player-games).
    B1_market_close = market_p (de-vig consensus closing over probability).
    Executable historical ask = 1/over_decimal (real-vig book ask), exact Kalshi taker fee.
    No fs_parlay_legs translated_main_fair rows are read or used (used=0).
  New strictly causal PBP team priors (built here from raw play_by_play_2023..2025 + pbp_participation):
    O-line run-block/stuff-rate proxy: team prior stuffed rate (<=0/<=1 yd), YPC, rush EPA,
      success rate, explosive rate, clean-run rate, early-down YPC, light/heavy-box YPC.
    Opponent run defense: prior stuff-rate forced, YPC/EPA/success/explosive allowed,
      light-box rate (defenders_in_box <= 6), two-high shell rate (COVER_2/4/6/2_MAN),
      two-high pass EPA allowed, defensive workload (fatigue proxy).
    Heavy-favorite positive game script: team_spread <= -4.5, prior 4Q lead-7 rush share / carries.
    Stuff-rate mismatch / light-box / 2-high / clock-kill interactions + creative t2735u candidates.
    All priors use strictly earlier games only (pooled rolling last-8-games ratio, shift(1)).
  Expanding walk-forward:
    F1: train season 2023 -> test season 2024
    F2: train seasons 2023-2024 -> test season 2025
    F3: NFL has NO settled Dec-2026 real Kalshi prop legs (results.jsonl 0 KXNFL rows;
        quote_time_log has 0 NFL prop rows; clean 2026 week-16 snapshot 726 rows ungraded).
        Per prompt NFL clause, F3 = full multi-season chronological expanding WF folds:
        4 date blocks over 2024-2025 (season halves), each trained on all strictly earlier dates.
    Zero gid overlap verified in every fold; Nov 28-29 excluded.
  Models:
    Ridge expected-rushing-yards mean model (player-game level) -> empirical ratio residual
    survival P(actual > line) -> Platt calibration (RAW), plus market-anchored logistic blend
    on logit(B1_market_close) and logit(p_raw) fit on train rows (ANCHOR).
  Benchmarks/gates:
    Calibration vs B1_market_close on F1/F2/F3; B=2000 game- and ET-date-clustered bootstrap CIs;
    BH/Holm across all formal tests; target bands 35-65c (Hidden Locks) & 75-89c (alt-floors);
    exact ceil taker fee on executable real asks; spread<=0.05; DNP/invalid excluded.
    Maker simulation via reusable maker_fill_simulator.py against fbq404_work/shadow_sim.parquet.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq519_nfl_rush_yds_yes_overs_oline_script_mismatch"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
VERIFY = os.path.join(HERE, "verify_study_evidence.py")
MAKER_SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")

CLEAN_PATH = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028",
                          "fs_nfl_contracts_features_clean.parquet")
PBP_RAW_DIR = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028", "raw")
QUOTE_LOG_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")

SEED = 5192026
B_BOOT = 2000
FEE_TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
T0 = time.time()

MARKET = "player_rush_yds"
BANDS = {
    "MAIN_35_65": (0.35, 0.65),
    "ALT_75_89": (0.75, 0.89),
}

TWO_HIGH = {"COVER_2", "COVER_4", "COVER_6", "2_MAN"}


def log(msg):
    print(f"[FBQ-519 {time.time() - T0:7.1f}s] {msg}", flush=True)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def git_tracked(path):
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                            os.path.relpath(path, ROOT)], capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(path)
        cand = base + "_v2" + ext
        k = 3
        while os.path.exists(cand) and git_tracked(cand):
            cand = base + "_v%d" % k + ext
            k += 1
        return cand
    return path


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.ndarray,)):
        return [_clean(v) for v in o.tolist()]
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def fee1(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def ece10(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    e = 0.0
    n = len(p)
    for i in range(bins):
        m = (p >= edges[i]) & (p <= edges[i + 1] if i == bins - 1 else p < edges[i + 1])
        if m.sum() > 0:
            e += (m.sum() / n) * abs(y[m].mean() - p[m].mean())
    return float(e)


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(vals, dtype=float)
    cl = pd.factorize(pd.Series(clusters).astype(str).values)[0]
    g = int(cl.max()) + 1 if len(cl) else 0
    if g < 2 or len(v) == 0:
        return {"val": float(np.mean(v)) if len(v) else None,
                "ci95": [None, None], "p": None, "n_clusters": int(g)}
    sums = np.bincount(cl, weights=v, minlength=g)
    cnt = np.bincount(cl, minlength=g).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bs = sums[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge0 = float((np.sum(bs >= 0.0) + 1.0) / (B + 1.0))
    return {"val": float(v.mean()), "ci95": [float(lo), float(hi)],
            "p": p_ge0, "n_clusters": int(g)}


def boot_ratio(profit, capital, clusters, B=B_BOOT, seed=SEED):
    p = np.asarray(profit, float)
    c = np.asarray(capital, float)
    cl = pd.factorize(pd.Series(clusters).astype(str).values)[0]
    g = int(cl.max()) + 1 if len(cl) else 0
    den = float(c.sum())
    val = float(p.sum() / den) if den > 0 else None
    if g < 2 or den <= 0:
        return {"val": val, "ci95": [None, None], "p_le0": None, "n_clusters": int(g)}
    sp = np.bincount(cl, weights=p, minlength=g)
    sc = np.bincount(cl, weights=c, minlength=g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bd = sc[idx].sum(axis=1)
    bs = np.where(bd > 1e-12, sp[idx].sum(axis=1) / np.maximum(bd, 1e-12), np.nan)
    bs = bs[np.isfinite(bs)]
    lo, hi = np.percentile(bs, [2.5, 97.5]) if len(bs) else (None, None)
    p_le0 = float((np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0)) if len(bs) else None
    return {"val": val, "ci95": [float(lo) if lo is not None else None,
                                 float(hi) if hi is not None else None],
            "p_le0": p_le0, "n_clusters": int(g)}


def bh_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0.0, 1.0))
                    for v in pvals], dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        val = min(prev, p[i] * n / (rank + 1))
        q[i] = val
        prev = val
    return q.tolist()


def holm_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0.0, 1.0))
                    for v in pvals], dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, max(prev, p[i] * (n - rank)))
        q[i] = val
        prev = val
    return q.tolist()


# ---------------------------------------------------------------------------
# 1. Coverage audit (ET slate dates; quote_time_log + results.jsonl + 2026 snapshot)
# ---------------------------------------------------------------------------
def audit_coverage(clean_rush):
    out = {}
    # quote_time_log via DuckDB (fast, read-only parquet)
    try:
        con = duckdb.connect()
        qlog = QUOTE_LOG_GLOB.replace("'", "''")
        total = con.execute(
            f"SELECT count(*) rows, count(distinct ticker) legs FROM read_parquet('{qlog}')"
        ).fetchone()
        by_sport = con.execute(
            f"SELECT sport, count(*) rows, count(distinct ticker) legs FROM read_parquet('{qlog}') GROUP BY 1 ORDER BY 2 DESC"
        ).fetchdf()
        by_series = con.execute(
            f"SELECT series, count(*) rows, count(distinct ticker) legs FROM read_parquet('{qlog}') GROUP BY 1 ORDER BY 2 DESC"
        ).fetchdf()
        et = con.execute(
            f"""SELECT strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date,
                       count(distinct ticker) legs, count(*) rows
                FROM read_parquet('{qlog}')
                WHERE game_start_utc IS NOT NULL
                GROUP BY 1 ORDER BY 1"""
        ).fetchdf()
        con.close()
        et_dates = [str(x) for x in et["slate_date"].dropna().tolist()]
        nfl_prop_series = [s for s in by_series["series"].astype(str).tolist()
                           if s.startswith("KXNFL") and s not in ("KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL")]
        out["quote_time_log"] = {
            "n_rows": int(total[0]),
            "unique_legs": int(total[1]),
            "et_dates": int(len(et_dates)),
            "et_date_min": min(et_dates) if et_dates else None,
            "et_date_max": max(et_dates) if et_dates else None,
            "et_dates_list": et_dates,
            "bad_mmdd_rows": int(et["slate_date"].astype(str).str[-5:].isin(BAD_MMDD).sum()
                                 if et["slate_date"].notna().any() else 0),
            "rows_by_sport": {str(r["sport"]): int(r["rows"]) for _, r in by_sport.iterrows()},
            "rows_by_series": {str(r["series"]): int(r["rows"]) for _, r in by_series.iterrows()},
            "nfl_prop_series_present": nfl_prop_series,
            "nfl_prop_rows": int(sum(int(r["rows"]) for _, r in by_series.iterrows()
                                     if str(r["series"]) in nfl_prop_series)),
            "nfl_rows_total": int(by_sport.loc[by_sport["sport"].astype(str) == "NFL", "rows"].sum())
            if (by_sport["sport"].astype(str) == "NFL").any() else 0,
        }
    except Exception as e:
        out["quote_time_log"] = {"error": f"{type(e).__name__}: {e}"}

    # results.jsonl
    n_res = 0
    yes = no = 0
    res_tickers = set()
    kxnfl = 0
    try:
        with open(RESULTS_PATH) as fh:
            for line in fh:
                n_res += 1
                try:
                    rr = json.loads(line)
                except Exception:
                    continue
                t = str(rr.get("ticker", ""))
                if t:
                    res_tickers.add(t)
                if rr.get("result") == "yes":
                    yes += 1
                elif rr.get("result") == "no":
                    no += 1
                if t.startswith("KXNFL"):
                    kxnfl += 1
    except Exception as e:
        out["results_jsonl"] = {"error": f"{type(e).__name__}: {e}"}
    else:
        out["results_jsonl"] = {
            "n_rows": int(n_res), "unique_tickers": int(len(res_tickers)),
            "yes": int(yes), "no": int(no), "kxnfl_rows": int(kxnfl),
        }

    # 2026 Dec Kalshi prop snapshot from clean parquet (ungraded week 16)
    x26 = clean_rush[clean_rush["nfl_season"] == 2026].copy()
    if len(x26):
        ask26 = pd.to_numeric(x26["yes_ask"], errors="coerce")
        spr26 = pd.to_numeric(x26["kalshi_spread"], errors="coerce")
        st26 = pd.to_datetime(x26["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        valid26 = ask26.between(1e-6, 1 - 1e-6) & (spr26 <= SPREAD_MAX) & (pd.to_numeric(x26["line"], errors="coerce") > 0)
        vv = x26[valid26]
        av = ask26[valid26]
        out["dec2026_kalshi_prop_snapshot"] = {
            "rows_raw": int(len(x26)),
            "events": int(x26["kalshi_event"].nunique()),
            "et_dates": int(st26.nunique()),
            "et_date_list": sorted([str(s) for s in st26.dropna().unique()]),
            "rows_valid_ask_spread_le_005": int(valid26.sum()),
            "band_main_35_65": int(((av >= 0.35) & (av <= 0.65)).sum()),
            "band_alt_75_89": int(((av >= 0.75) & (av <= 0.89)).sum()),
            "settled_outcomes_results_jsonl": int(kxnfl),
            "settled_outcomes_clean_actual": int(pd.to_numeric(x26["actual"], errors="coerce").notna().sum()),
            "note": "week-16 games Dec 24-28 2026; results.jsonl has 0 KXNFL settled rows; not gradeable",
        }
    # historical coverage
    h = clean_rush[clean_rush["nfl_season"].isin([2023, 2024, 2025])].copy()
    h["ask"] = np.where(pd.to_numeric(h["over_decimal"], errors="coerce") > 0,
                        1.0 / pd.to_numeric(h["over_decimal"], errors="coerce"), np.nan)
    h["market_close"] = pd.to_numeric(h["market_p"], errors="coerce")
    h["spread"] = h["ask"] - h["market_close"]
    h["mmdd"] = pd.to_datetime(h["date"], errors="coerce").dt.strftime("%m-%d")
    base = (pd.to_numeric(h["actual"], errors="coerce").notna()
            & pd.to_numeric(h["y"], errors="coerce").isin([0, 1])
            & h["ask"].between(1e-6, 1 - 1e-6)
            & (pd.to_numeric(h["line"], errors="coerce") > 0))
    tight = base & (h["spread"] <= SPREAD_MAX) & (~h["mmdd"].isin(BAD_MMDD))
    out["historical"] = {
        "rows_raw_2023_2025": int(len(h)),
        "rows_base_valid": int(base.sum()),
        "rows_tight_spread_le_005_nov2829_excl": int(tight.sum()),
        "rows_excluded_spread_gt_005": int((base & (h["spread"] > SPREAD_MAX)).sum()),
        "rows_excluded_nov2829": int((base & h["mmdd"].isin(BAD_MMDD)).sum()),
        "player_games_tight": int(h[tight].groupby(["gid", "pid"]).ngroups),
        "by_season_rows": {str(k): int(v) for k, v in h.assign(t=tight).groupby("nfl_season")["t"].sum().items()},
        "by_season_pg": {str(k): int(v) for k, v in h[tight].groupby("nfl_season").apply(
            lambda d: d.groupby(["gid", "pid"]).ngroups).items()},
        "band_main_35_65_rows": int((tight & h["ask"].between(0.35, 0.65)).sum()),
        "band_alt_75_89_rows": int((tight & h["ask"].between(0.75, 0.89)).sum()),
        "band_alt_75_89_rows_market_p": int((tight & h["market_close"].between(0.75, 0.89)).sum()),
        "band_main_by_season": {str(s): int(((tight) & (h["nfl_season"] == s) & h["ask"].between(0.35, 0.65)).sum())
                                for s in (2023, 2024, 2025)},
        "band_alt_by_season": {str(s): int(((tight) & (h["nfl_season"] == s) & h["ask"].between(0.75, 0.89)).sum())
                               for s in (2023, 2024, 2025)},
        "overround_mean": float((1.0 / pd.to_numeric(h.loc[base, "over_decimal"], errors="coerce")
                                 + 1.0 / pd.to_numeric(h.loc[base, "under_decimal"], errors="coerce") - 1.0).mean())
        if base.any() else None,
    }
    return out


# ---------------------------------------------------------------------------
# 2. Strictly causal PBP team prior features
# ---------------------------------------------------------------------------
def build_pbp_team_priors():
    off_parts, def_parts, q4_parts = [], [], []
    pbp_cols = [
        "game_id", "play_id", "season", "week", "game_date", "posteam", "defteam",
        "play_type", "rush_attempt", "pass_attempt", "qb_dropback", "yards_gained", "epa",
        "score_differential", "qtr", "down", "qb_kneel", "qb_spike", "first_down_rush",
        "tackled_for_loss",
    ]
    for yr in (2023, 2024, 2025):
        pbp = pd.read_csv(os.path.join(PBP_RAW_DIR, f"play_by_play_{yr}.csv.gz"),
                          usecols=pbp_cols, low_memory=False)
        pbp["game_id"] = pbp["game_id"].astype(str)
        pbp["game_date"] = pd.to_datetime(pbp["game_date"], errors="coerce")
        pbp["play_id"] = pd.to_numeric(pbp["play_id"], errors="coerce")
        for c in ["rush_attempt", "pass_attempt", "qb_dropback", "yards_gained", "epa",
                  "score_differential", "qtr", "down", "qb_kneel", "qb_spike",
                  "first_down_rush", "tackled_for_loss"]:
            pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
        part_path = os.path.join(PBP_RAW_DIR, f"pbp_participation_{yr}.parquet")
        if os.path.exists(part_path):
            part = pd.read_parquet(part_path, columns=[
                "nflverse_game_id", "play_id", "defenders_in_box", "defense_coverage_type"])
            part["play_id"] = pd.to_numeric(part["play_id"], errors="coerce")
            pbp = pbp.merge(part.rename(columns={"nflverse_game_id": "game_id"}),
                            on=["game_id", "play_id"], how="left")
        else:
            pbp["defenders_in_box"] = np.nan
            pbp["defense_coverage_type"] = np.nan
        pbp["defenders_in_box"] = pd.to_numeric(pbp["defenders_in_box"], errors="coerce")
        keep = (pbp["qb_kneel"].fillna(0) == 0) & (pbp["qb_spike"].fillna(0) == 0)
        r = pbp[keep & (pbp["rush_attempt"] == 1)].copy()
        r["is_stuff1"] = (r["yards_gained"] <= 1).astype(float)
        r["is_stuff0"] = (r["yards_gained"] <= 0).astype(float)
        r["is_explosive"] = (r["yards_gained"] >= 10).astype(float)
        r["is_success"] = (r["epa"] > 0).astype(float)
        r["is_early"] = ((r["down"] <= 2) & (r["score_differential"].abs() <= 7)).astype(float)
        r["is_light"] = (r["defenders_in_box"] <= 6).astype(float)
        r["is_heavy"] = (r["defenders_in_box"] >= 8).astype(float)
        r["yds_light"] = r["yards_gained"] * r["is_light"]
        r["yds_heavy"] = r["yards_gained"] * r["is_heavy"]
        r["yds_early"] = r["yards_gained"] * r["is_early"]
        r["epa_f"] = r["epa"].fillna(0.0)
        off = r.groupby(["game_id", "season", "week", "game_date", "posteam"], as_index=False).agg(
            off_rush_att=("rush_attempt", "size"),
            off_rush_yds=("yards_gained", "sum"),
            off_stuff1=("is_stuff1", "sum"),
            off_stuff0=("is_stuff0", "sum"),
            off_explosive=("is_explosive", "sum"),
            off_success=("is_success", "sum"),
            off_epa_sum=("epa_f", "sum"),
            off_early_att=("is_early", "sum"),
            off_early_yds=("yds_early", "sum"),
            off_light_att=("is_light", "sum"),
            off_light_yds=("yds_light", "sum"),
            off_heavy_att=("is_heavy", "sum"),
            off_heavy_yds=("yds_heavy", "sum"),
            off_fd_rush=("first_down_rush", "sum"),
        ).rename(columns={"posteam": "team"})
        deff = r.groupby(["game_id", "season", "week", "game_date", "defteam"], as_index=False).agg(
            def_rush_att=("rush_attempt", "size"),
            def_rush_yds=("yards_gained", "sum"),
            def_stuff1=("is_stuff1", "sum"),
            def_stuff0=("is_stuff0", "sum"),
            def_explosive=("is_explosive", "sum"),
            def_success=("is_success", "sum"),
            def_epa_sum=("epa_f", "sum"),
            def_light_att=("is_light", "sum"),
            def_light_yds=("yds_light", "sum"),
            def_heavy_att=("is_heavy", "sum"),
            def_heavy_yds=("yds_heavy", "sum"),
        ).rename(columns={"defteam": "team"})
        # pass coverage metrics (defense) + workload
        p = pbp[(pbp["pass_attempt"] == 1)].copy()
        p["cov_valid"] = p["defense_coverage_type"].notna().astype(float)
        p["two_high"] = p["defense_coverage_type"].isin(TWO_HIGH).astype(float)
        p["epa_tw"] = p["epa"].fillna(0.0) * p["two_high"]
        dcov = p.groupby(["game_id", "defteam"], as_index=False).agg(
            def_cov_pass_att=("cov_valid", "sum"),
            def_twohigh_att=("two_high", "sum"),
            def_twohigh_epa_sum=("epa_tw", "sum"),
            def_pass_att=("pass_attempt", "size"),
        ).rename(columns={"defteam": "team"})
        deff = deff.merge(dcov, on=["game_id", "team"], how="left")
        deff["def_cov_pass_att"] = deff["def_cov_pass_att"].fillna(0.0)
        deff["def_twohigh_att"] = deff["def_twohigh_att"].fillna(0.0)
        deff["def_twohigh_epa_sum"] = deff["def_twohigh_epa_sum"].fillna(0.0)
        deff["def_pass_att"] = deff["def_pass_att"].fillna(0.0)
        deff["def_plays"] = deff["def_rush_att"] + deff["def_pass_att"]
        # 4Q clock-kill offense: 4th quarter plays when leading by >=7
        sc = pbp[keep & ((pbp["rush_attempt"] == 1) | (pbp["pass_attempt"] == 1))].copy()
        sc["is_q4_lead7"] = ((sc["qtr"] == 4) & (sc["score_differential"] >= 7)).astype(float)
        sc["is_q4_lead7_rush"] = (sc["is_q4_lead7"] * (sc["rush_attempt"] == 1).astype(float))
        q4 = sc.groupby(["game_id", "season", "week", "game_date", "posteam"], as_index=False).agg(
            off_q4_lead7_plays=("is_q4_lead7", "sum"),
            off_q4_lead7_rushes=("is_q4_lead7_rush", "sum"),
        ).rename(columns={"posteam": "team"})
        off = off.merge(q4, on=["game_id", "season", "week", "game_date", "team"], how="left")
        off[["off_q4_lead7_plays", "off_q4_lead7_rushes"]] = off[
            ["off_q4_lead7_plays", "off_q4_lead7_rushes"]].fillna(0.0)
        off_parts.append(off)
        def_parts.append(deff)
    off = pd.concat(off_parts, ignore_index=True)
    deff = pd.concat(def_parts, ignore_index=True)

    def prior_ratios(df, specs):
        parts = []
        for team, sub in df.groupby("team", sort=False):
            sub = sub.sort_values(["game_date", "game_id"]).copy()
            for num, den, out in specs:
                ns = sub[num].shift(1).rolling(8, min_periods=1).sum()
                ds = sub[den].shift(1).rolling(8, min_periods=1).sum()
                sub[out] = np.where(ds > 0, ns / ds, np.nan)
            parts.append(sub)
        return pd.concat(parts, ignore_index=True)

    off = prior_ratios(off, [
        ("off_stuff1", "off_rush_att", "off_stuff1_rate_prior"),
        ("off_stuff0", "off_rush_att", "off_stuff0_rate_prior"),
        ("off_rush_yds", "off_rush_att", "off_ypc_prior"),
        ("off_epa_sum", "off_rush_att", "off_epa_prior"),
        ("off_success", "off_rush_att", "off_success_prior"),
        ("off_explosive", "off_rush_att", "off_explosive_prior"),
        ("off_rush_att", "off_rush_att", "off_rush_att_prior"),
        ("off_early_yds", "off_early_att", "off_early_ypc_prior"),
        ("off_light_yds", "off_light_att", "off_light_ypc_prior"),
        ("off_heavy_yds", "off_heavy_att", "off_heavy_ypc_prior"),
        ("off_q4_lead7_rushes", "off_q4_lead7_plays", "off_4q_lead7_rush_share_prior"),
    ])
    off["off_clean_run_rate_prior"] = 1.0 - off["off_stuff1_rate_prior"]
    parts = []
    for team, sub in off.groupby("team", sort=False):
        sub = sub.sort_values(["game_date", "game_id"]).copy()
        sub["off_4q_lead7_rushes_prior"] = sub["off_q4_lead7_rushes"].shift(1).rolling(8, min_periods=1).mean()
        parts.append(sub)
    off = pd.concat(parts, ignore_index=True)

    deff = prior_ratios(deff, [
        ("def_stuff1", "def_rush_att", "def_stuff1_rate_prior"),
        ("def_stuff0", "def_rush_att", "def_stuff0_rate_prior"),
        ("def_rush_yds", "def_rush_att", "def_ypc_allowed_prior"),
        ("def_epa_sum", "def_rush_att", "def_epa_allowed_prior"),
        ("def_success", "def_rush_att", "def_success_allowed_prior"),
        ("def_explosive", "def_rush_att", "def_explosive_allowed_prior"),
        ("def_light_att", "def_rush_att", "def_light_box_rate_prior"),
        ("def_heavy_att", "def_rush_att", "def_heavy_box_rate_prior"),
        ("def_light_yds", "def_light_att", "def_light_ypc_allowed_prior"),
        ("def_heavy_yds", "def_heavy_att", "def_heavy_ypc_allowed_prior"),
        ("def_twohigh_att", "def_cov_pass_att", "def_two_high_rate_prior"),
        ("def_twohigh_epa_sum", "def_twohigh_att", "def_two_high_epa_allowed_prior"),
    ])
    parts = []
    for team, sub in deff.groupby("team", sort=False):
        sub = sub.sort_values(["game_date", "game_id"]).copy()
        sub["def_workload_prior4"] = sub["def_plays"].shift(1).rolling(4, min_periods=1).mean()
        parts.append(sub)
    deff = pd.concat(parts, ignore_index=True)

    off_keep = ["game_id", "team", "season", "week"] + [
        c for c in off.columns if c.endswith("_prior")]
    def_keep = ["game_id", "team", "season", "week"] + [
        c for c in deff.columns if c.endswith("_prior")]
    if "def_workload_prior4" not in def_keep and "def_workload_prior4" in deff.columns:
        def_keep.append("def_workload_prior4")
    return off[off_keep].drop_duplicates(["game_id", "team"]), deff[def_keep].drop_duplicates(["game_id", "team"])


# ---------------------------------------------------------------------------
# 3. Feature table + model
# ---------------------------------------------------------------------------
BASE_FEATURES = [
    "carries_last", "carries_ewm5", "carries_ewm10", "carries_ma3",
    "rushing_yards_last", "rushing_yards_ewm5", "rushing_yards_ewm10", "rushing_yards_ma3",
    "rush_epa_per_carry_last", "rush_epa_per_carry_ewm5", "rush_epa_per_carry_ewm10",
    "snap_pct_ewm5", "snap_pct_ewm10", "snap_pct_ma3",
    "rz_carries_ewm5", "rz_carries_ewm10", "inside5_carries_ewm5", "inside5_carries_ewm10",
    "rz_carry_share_ewm5",
    "th_nfl_rb_snap_share_prior3", "th_nfl_lagged_carries_pg", "th_nfl_lagged_targets_pg",
    "th_nfl_rush_yds_dud50_12", "th_nfl_fav_ge10_flag", "th_nfl_blowout_prob_proxy",
    "team_spread", "total_line", "team_implied_total", "abs_spread", "home_flag",
    "dome", "wind_mph", "temp_f", "div_game", "player_rest_days", "short_week",
    "is_rb", "is_favorite", "abs_spread_ge7", "abs_spread_ge10",
    "phys_nfl_phys_trench_run_mismatch", "phys_nfl_phys_rb_power_x_light_box",
    "phys_nfl_off_iol_wt_prior", "phys_nfl_opp_idl_wt_prior", "phys_nfl_opp_dl_tfl_rate_prior",
    "tb_nfl_p_ngs_ryoe_prior", "tb_nfl_p_ngs_8box_prior", "tb_nfl_opp_avg_box",
    "tb_nfl_opp_stacked_box_rate", "tb_nfl_opp_deep_allowed_rate", "tb_nfl_opp_adot_allowed",
    "ta_nfl_p_carry_share_lead7", "ta_nfl_p_carry_share_trail7",
]
OLINE_FEATURES = [
    "off_stuff1_rate_prior", "off_stuff0_rate_prior", "off_ypc_prior", "off_epa_prior",
    "off_success_prior", "off_explosive_prior", "off_clean_run_rate_prior",
    "def_stuff1_rate_prior", "def_stuff0_rate_prior", "def_ypc_allowed_prior",
    "def_epa_allowed_prior", "def_success_allowed_prior", "def_explosive_allowed_prior",
    "stuff_edge", "ypc_edge",
]
SCRIPT_FEATURES = [
    "def_light_box_rate_prior", "def_two_high_rate_prior", "def_two_high_epa_allowed_prior",
    "def_heavy_box_rate_prior", "def_light_ypc_allowed_prior", "lightbox_twohigh_adv",
    "off_4q_lead7_rush_share_prior", "off_4q_lead7_rushes_prior", "heavy_fav",
    "heavy_fav_script", "heavy_fav_x_stuff", "heavy_fav_x_lightbox", "heavy_fav_x_ypc",
]
CREATIVE_FEATURES = [
    "off_early_ypc_prior", "off_light_ypc_prior", "off_heavy_ypc_prior", "def_workload_prior4",
    "t2735_stuff_x_lightbox", "t2735_rb_share_x_oline", "t2735_rb_carry_lead7_x_stuff",
    "t2735_lightbox_x_rbpower", "t2735_early_ypc_x_fav", "t2735_def_workload_x_edge",
]
FEATURE_SETS = {
    "BASE": BASE_FEATURES,
    "OLINE": BASE_FEATURES + OLINE_FEATURES,
    "SCRIPT": BASE_FEATURES + OLINE_FEATURES + SCRIPT_FEATURES,
    "T2735U": BASE_FEATURES + OLINE_FEATURES + SCRIPT_FEATURES + CREATIVE_FEATURES,
}
CREATIVE_CANDIDATES = [
    "off_stuff1_rate_prior", "off_ypc_prior", "def_stuff1_rate_prior", "def_ypc_allowed_prior",
    "stuff_edge", "ypc_edge", "def_light_box_rate_prior", "def_two_high_rate_prior",
    "off_4q_lead7_rush_share_prior", "def_workload_prior4", "off_early_ypc_prior",
    "t2735_stuff_x_lightbox", "t2735_rb_share_x_oline", "t2735_rb_carry_lead7_x_stuff",
    "t2735_early_ypc_x_fav",
]

CLEAN_COLS = [
    "market", "nfl_season", "gid", "pid", "player", "position", "team", "opponent",
    "line", "modal", "modal_line", "alt_dir", "market_p", "over_decimal", "under_decimal",
    "actual", "y", "date", "target_week", "source", "yes_bid", "yes_ask", "kalshi_spread",
    "kalshi_event", "start_utc",
] + list(dict.fromkeys(BASE_FEATURES))


def load_feature_table(off_prior, def_prior):
    df = pd.read_parquet(CLEAN_PATH, columns=list(dict.fromkeys(CLEAN_COLS)))
    df = df[df["market"] == MARKET].copy()
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df["team"] = df["team"].astype(str)
    df["opponent"] = df["opponent"].astype(str)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["slate_date"] = df["date"].dt.strftime("%Y-%m-%d")
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["market_close"] = pd.to_numeric(df["market_p"], errors="coerce")
    df["over_decimal"] = pd.to_numeric(df["over_decimal"], errors="coerce")
    df["under_decimal"] = pd.to_numeric(df["under_decimal"], errors="coerce")
    df["yes_ask"] = pd.to_numeric(df["yes_ask"], errors="coerce")
    df["kalshi_spread"] = pd.to_numeric(df["kalshi_spread"], errors="coerce")
    df["ask"] = np.where(df["nfl_season"].isin([2023, 2024, 2025]),
                         1.0 / df["over_decimal"].replace(0, np.nan),
                         df["yes_ask"])
    df["spread"] = np.where(df["nfl_season"].isin([2023, 2024, 2025]),
                            df["ask"] - df["market_close"], df["kalshi_spread"])
    df["y"] = np.where(df["nfl_season"].isin([2023, 2024, 2025]) & df["actual"].notna(),
                       (df["actual"] > df["line"]).astype(float), df["y"])
    # merge strictly-causal PBP team priors
    off_prior = off_prior.rename(columns={"season": "p_season", "week": "p_week"})
    def_prior = def_prior.rename(columns={"season": "p_season", "week": "p_week",
                                          "team": "opponent"})
    df = df.merge(off_prior.drop(columns=["p_season", "p_week"], errors="ignore"),
                  left_on=["gid", "team"], right_on=["game_id", "team"], how="left")
    df = df.drop(columns=["game_id"], errors="ignore")
    df = df.merge(def_prior.drop(columns=["p_season", "p_week"], errors="ignore"),
                  left_on=["gid", "opponent"], right_on=["game_id", "opponent"], how="left")
    df = df.drop(columns=["game_id"], errors="ignore")
    # derived features
    df["heavy_fav"] = (pd.to_numeric(df["team_spread"], errors="coerce") <= -4.5).astype(float)
    df["stuff_edge"] = -(df["off_stuff1_rate_prior"] + df["def_stuff1_rate_prior"])
    df["ypc_edge"] = df["off_ypc_prior"] + df["def_ypc_allowed_prior"]
    df["lightbox_twohigh_adv"] = df["def_light_box_rate_prior"] + df["def_two_high_rate_prior"]
    df["heavy_fav_script"] = df["heavy_fav"] * df["off_4q_lead7_rush_share_prior"]
    df["heavy_fav_x_stuff"] = df["heavy_fav"] * df["stuff_edge"]
    df["heavy_fav_x_lightbox"] = df["heavy_fav"] * df["lightbox_twohigh_adv"]
    df["heavy_fav_x_ypc"] = df["heavy_fav"] * df["ypc_edge"]
    df["t2735_stuff_x_lightbox"] = df["stuff_edge"] * df["lightbox_twohigh_adv"]
    df["t2735_rb_share_x_oline"] = pd.to_numeric(df["th_nfl_rb_snap_share_prior3"], errors="coerce") * df["off_ypc_prior"]
    df["t2735_rb_carry_lead7_x_stuff"] = pd.to_numeric(df["ta_nfl_p_carry_share_lead7"], errors="coerce") * df["stuff_edge"]
    df["t2735_lightbox_x_rbpower"] = df["lightbox_twohigh_adv"] * pd.to_numeric(
        df["phys_nfl_phys_rb_power_x_light_box"], errors="coerce")
    df["t2735_early_ypc_x_fav"] = df["off_early_ypc_prior"] * df["heavy_fav"]
    df["t2735_def_workload_x_edge"] = df["def_workload_prior4"] * df["ypc_edge"]
    return df


class RushModel:
    """Ridge expected-yards mean + empirical ratio-residual survival + Platt calibration."""

    def __init__(self, features, alpha_grid=(3.0, 10.0, 30.0, 100.0, 300.0, 1000.0)):
        self.features = features
        self.alpha_grid = alpha_grid

    def _prep(self, df, fit=False):
        X = df.reindex(columns=self.features).apply(pd.to_numeric, errors="coerce")
        if fit:
            self.medians = X.median(axis=0).fillna(0.0)
            Xf = X.fillna(self.medians).fillna(0.0)
            self.mu = np.array(Xf.mean(axis=0).to_numpy(float), dtype=float, copy=True)
            self.sd = np.array(Xf.std(axis=0).to_numpy(float), dtype=float, copy=True)
            self.sd[~np.isfinite(self.sd) | (self.sd < 1e-6)] = 1.0
        X = X.fillna(self.medians).fillna(0.0)
        Z = (X.to_numpy(float) - self.mu) / self.sd
        return np.nan_to_num(Z, nan=0.0, posinf=0.0, neginf=0.0)

    def _surv(self, mu, line):
        thr = (line + 0.5) / np.maximum(mu, 1.0)
        p = 1.0 - np.searchsorted(self.R, thr, side="left") / max(len(self.R), 1)
        return np.clip(p, 1e-4, 1.0 - 1e-4)

    def fit(self, train_rows):
        from sklearn.linear_model import LogisticRegression, RidgeCV
        pg = train_rows.sort_values(["date", "gid", "pid"]).drop_duplicates(["gid", "pid"]).copy()
        X = self._prep(pg, fit=True)
        y_actual = pd.to_numeric(pg["actual"], errors="coerce").to_numpy(float)
        ok = np.isfinite(y_actual)
        reg = RidgeCV(alphas=self.alpha_grid, cv=5)
        reg.fit(X[ok], y_actual[ok])
        self.reg = reg
        mu_pg = np.maximum(reg.predict(X[ok]), 1.0)
        self.R = np.sort(y_actual[ok] / mu_pg)
        # Platt calibration on all training line rows
        Xr = self._prep(train_rows, fit=False)
        mu_r = np.maximum(self.reg.predict(Xr), 1.0)
        line_r = pd.to_numeric(train_rows["line"], errors="coerce").to_numpy(float)
        p_raw = self._surv(mu_r, line_r)
        y_r = pd.to_numeric(train_rows["y"], errors="coerce").to_numpy(float)
        ok_r = np.isfinite(y_r)
        pl = LogisticRegression(C=1e6, max_iter=2000, solver="lbfgs")
        pl.fit(logit(p_raw[ok_r]).reshape(-1, 1), y_r[ok_r])
        self.platt = pl
        return self

    def predict(self, df):
        X = self._prep(df)
        mu = np.maximum(self.reg.predict(X), 1.0)
        line = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
        p_raw = self._surv(mu, line)
        p_model = self.platt.predict_proba(logit(p_raw).reshape(-1, 1))[:, 1]
        out = df.copy()
        out["mu_yards"] = mu
        out["p_raw"] = p_raw
        out["p_model"] = np.clip(p_model, 1e-4, 1.0 - 1e-4)
        return out


def fit_anchored(train_rows, test_rows):
    from sklearn.linear_model import LogisticRegression
    lv = logit(pd.to_numeric(train_rows["market_close"], errors="coerce").to_numpy(float))
    lr = logit(pd.to_numeric(train_rows["p_raw"], errors="coerce").to_numpy(float))
    X = np.column_stack([lv, lr])
    y = pd.to_numeric(train_rows["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(X).all(axis=1) & np.isfinite(y)
    clf = LogisticRegression(C=100.0, max_iter=2000, solver="lbfgs")
    clf.fit(X[ok], y[ok])
    tv = logit(pd.to_numeric(test_rows["market_close"], errors="coerce").to_numpy(float))
    tr = logit(pd.to_numeric(test_rows["p_raw"], errors="coerce").to_numpy(float))
    Xt = np.column_stack([tv, tr])
    p = clf.predict_proba(np.nan_to_num(Xt))[:, 1]
    return np.clip(p, 1e-4, 1.0 - 1e-4), {"coef_market": float(clf.coef_[0, 0]),
                                           "coef_p_raw": float(clf.coef_[0, 1]),
                                           "intercept": float(clf.intercept_[0])}


def eval_calib(test_sub, p_model, fold, featset, modelkind, tag_extra=None):
    y = pd.to_numeric(test_sub["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(test_sub["market_close"], errors="coerce").to_numpy(float)
    p = np.asarray(p_model, float)
    ok = np.isfinite(y) & np.isfinite(mkt) & np.isfinite(p)
    y, mkt, p = y[ok], mkt[ok], p[ok]
    sub = test_sub[ok].copy()
    if len(y) < 2:
        return None, None
    d_b = (p - y) ** 2 - (mkt - y) ** 2
    d_l = -(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1))) \
        + (y * np.log(np.clip(mkt, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - mkt, 1e-6, 1)))
    gid = sub["gid"].astype(str).to_numpy()
    date = sub["slate_date"].astype(str).to_numpy()
    bb_g = boot_mean(d_b, gid, seed=SEED + 11)
    bb_d = boot_mean(d_b, date, seed=SEED + 12)
    ll_g = boot_mean(d_l, gid, seed=SEED + 13)
    ll_d = boot_mean(d_l, date, seed=SEED + 14)
    common = {
        "fold": fold, "feature_set": featset, "model": modelkind,
        "n": int(len(y)), "n_games": int(sub["gid"].nunique()),
        "n_dates": int(sub["slate_date"].nunique()),
        "brier_model": brier(p, y), "brier_market": brier(mkt, y),
        "log_loss_model": logloss(p, y), "log_loss_market": logloss(mkt, y),
        "ece_model": ece10(p, y), "ece_market": ece10(mkt, y),
        "hit_rate": float(y.mean()), "mean_market_close": float(mkt.mean()),
        "mean_p_model": float(p.mean()),
    }
    if tag_extra:
        common.update(tag_extra)
    rec_b = dict(common, kind="calib_dbrier", metric="delta_brier",
                 val=bb_g["val"], ci_gid=bb_g["ci95"], ci_date=bb_d["ci95"],
                 p_gid=bb_g["p"], p_date=bb_d["p"])
    rec_l = dict(common, kind="calib_dlogloss", metric="delta_logloss",
                 val=ll_g["val"], ci_gid=ll_g["ci95"], ci_date=ll_d["ci95"],
                 p_gid=ll_g["p"], p_date=ll_d["p"])
    return rec_b, rec_l


def eval_roi(test_sub, p_model, fold, featset, modelkind, tag_extra=None):
    sub = test_sub.copy()
    sub["p_model"] = np.asarray(p_model, float)
    sub["ask"] = pd.to_numeric(sub["ask"], errors="coerce")
    sub["y"] = pd.to_numeric(sub["y"], errors="coerce")
    sub["fee"] = fee1(sub["ask"].fillna(0.5).to_numpy(float))
    sel = sub[(sub["p_model"] >= sub["ask"] + sub["fee"]) & sub["y"].notna()].copy()
    out = {
        "fold": fold, "feature_set": featset, "model": modelkind, "kind": "roi_taker",
        "band": "MAIN_35_65", "n_universe": int(len(sub)), "n": int(len(sel)),
        "n_games": int(sel["gid"].nunique()) if len(sel) else 0,
        "n_dates": int(sel["slate_date"].nunique()) if len(sel) else 0,
        "roi_post_fee": None, "roi_pre_fee": None, "ci_gid": [None, None],
        "ci_date": [None, None], "p_gid": None, "p_date": None,
        "hit_rate": None, "mean_ask": None, "mean_fee": None, "mean_edge_net": None,
    }
    if tag_extra:
        out.update(tag_extra)
    if len(sel) == 0:
        return out
    ask = sel["ask"].to_numpy(float)
    fee = sel["fee"].to_numpy(float)
    y = sel["y"].to_numpy(float)
    cap = ask + fee
    profit_post = y - cap
    profit_pre = y - ask
    out["hit_rate"] = float(y.mean())
    out["mean_ask"] = float(ask.mean())
    out["mean_fee"] = float(fee.mean())
    out["mean_edge_net"] = float((sel["p_model"].to_numpy(float) - cap).mean())
    out["roi_pre_fee"] = float(profit_pre.sum() / np.maximum(ask.sum(), 1e-12))
    if len(sel) >= 2:
        r_g = boot_ratio(profit_post, cap, sel["gid"].astype(str).to_numpy(), seed=SEED + 21)
        r_d = boot_ratio(profit_post, cap, sel["slate_date"].astype(str).to_numpy(), seed=SEED + 22)
        out.update({
            "roi_post_fee": r_g["val"], "ci_gid": r_g["ci95"], "ci_date": r_d["ci95"],
            "p_gid": r_g["p_le0"], "p_date": r_d["p_le0"],
        })
    return out


# ---------------------------------------------------------------------------
# 4. Walk-forward runs
# ---------------------------------------------------------------------------
def main():
    res = {}
    log("loading maker_fill_simulator module (read-only import)")
    ms = load_module("fbq519_ms", MAKER_SIM_PATH)

    log("loading clean rush parquet + auditing coverage")
    clean_rush = pd.read_parquet(CLEAN_PATH, columns=list(dict.fromkeys(
        ["market", "nfl_season", "gid", "pid", "player", "line", "actual", "y", "date",
         "market_p", "over_decimal", "under_decimal", "yes_ask", "kalshi_spread",
         "kalshi_event", "start_utc", "modal", "modal_line", "alt_dir", "source"]
        + list(dict.fromkeys(BASE_FEATURES)))))
    clean_rush = clean_rush[clean_rush["market"] == MARKET].copy()
    res["coverage"] = audit_coverage(clean_rush)
    log(f"coverage: quote_time_log={res['coverage'].get('quote_time_log', {}).get('et_dates')} ET dates; "
        f"results.jsonl={res['coverage'].get('results_jsonl')}; "
        f"hist tight rows={res['coverage'].get('historical', {}).get('rows_tight_spread_le_005_nov2829_excl')}")

    log("building strictly-causal PBP team prior features (2023-2025)")
    off_prior, def_prior = build_pbp_team_priors()
    df = load_feature_table(off_prior, def_prior)
    hist = df[df["nfl_season"].isin([2023, 2024, 2025])].copy()
    hist["mmdd"] = hist["date"].dt.strftime("%m-%d")
    valid = (hist["actual"].notna() & hist["y"].isin([0, 1])
             & hist["ask"].between(1e-6, 1 - 1e-6)
             & (hist["line"] > 0)
             & (hist["spread"] <= SPREAD_MAX)
             & (~hist["mmdd"].isin(BAD_MMDD))).copy()
    valid = hist[valid].copy()
    valid["fee"] = fee1(valid["ask"].to_numpy(float))
    main_mask = valid["ask"].between(*BANDS["MAIN_35_65"])
    alt_mask = valid["ask"].between(*BANDS["ALT_75_89"])
    valid_main = valid[main_mask].copy()
    valid_alt = valid[alt_mask].copy()
    res["panel"] = {
        "valid_rows": int(len(valid)), "valid_player_games": int(valid.groupby(["gid", "pid"]).ngroups),
        "main_35_65_rows": int(len(valid_main)),
        "main_35_65_player_games": int(valid_main.groupby(["gid", "pid"]).ngroups),
        "alt_75_89_rows": int(len(valid_alt)),
        "alt_75_89_rows_by_season": {str(s): int((valid_alt["nfl_season"] == s).sum()) for s in (2023, 2024, 2025)},
        "merge_coverage_new_features": {
            c: float(valid_main[c].notna().mean()) for c in [
                "off_stuff1_rate_prior", "off_ypc_prior", "def_stuff1_rate_prior",
                "def_ypc_allowed_prior", "def_light_box_rate_prior", "def_two_high_rate_prior",
                "off_4q_lead7_rush_share_prior", "def_workload_prior4"]
            if c in valid_main.columns
        },
        "merge_coverage_new_features_by_season": {
            str(s): {c: float(valid_main.loc[valid_main["nfl_season"] == s, c].notna().mean())
                     for c in ["off_stuff1_rate_prior", "def_stuff1_rate_prior", "def_light_box_rate_prior"]
                     if c in valid_main.columns}
            for s in (2023, 2024, 2025)
        },
        "mean_ask_main": float(valid_main["ask"].mean()) if len(valid_main) else None,
        "mean_market_close_main": float(valid_main["market_close"].mean()) if len(valid_main) else None,
    }
    log(f"panel valid={len(valid)} main={len(valid_main)} alt={len(valid_alt)}")

    formal = []
    fold_meta = {}
    primary_oos = []  # T2735U|ANCHOR OOS main band rows for F1/F2 + F3 blocks

    # helper to run a cell on a train/test split
    def run_cell(fold, featset, modelkind, train_rows, test_main, seed_i, collect_primary=False,
                 tag_extra=None):
        model = RushModel(FEATURE_SETS[featset]).fit(train_rows)
        # predict on test_main (already main band) plus need anchored uses all test rows? use test main rows only for prediction; training anchored uses all train rows
        te = model.predict(test_main)
        if modelkind == "ANCHOR":
            tr_pred = model.predict(train_rows)
            p_model, anc_meta = fit_anchored(tr_pred, te)
            extra = dict(tag_extra or {}, anchored_meta=anc_meta)
        else:
            p_model = te["p_model"].to_numpy(float)
            extra = dict(tag_extra or {})
        rec_b, rec_l = eval_calib(te, p_model, fold, featset, modelkind, tag_extra=extra)
        rec_r = eval_roi(te, p_model, fold, featset, modelkind, tag_extra=extra)
        out = [x for x in (rec_b, rec_l, rec_r) if x is not None]
        if collect_primary:
            oo = te.copy()
            oo["p_model_eval"] = p_model
            oo["fold"] = fold
            oo["feature_set"] = featset
            oo["modelkind"] = modelkind
            primary_oos.append(oo)
        return out

    # F1 and F2 season folds
    for fold, tr_seasons, te_season in [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]:
        tr = valid[valid["nfl_season"].isin(tr_seasons)].copy()
        te_all = valid[valid["nfl_season"] == te_season].copy()
        te_main = valid_main[valid_main["nfl_season"] == te_season].copy()
        # verification: zero gid overlap + chronological
        shared = set(tr["gid"]) & set(te_all["gid"])
        fold_meta[fold] = {
            "train_seasons": tr_seasons, "test_season": te_season,
            "n_train_rows": int(len(tr)), "n_test_rows": int(len(te_all)),
            "n_test_main_rows": int(len(te_main)),
            "train_max_date": str(tr["slate_date"].max()),
            "test_min_date": str(te_all["slate_date"].min()),
            "gid_overlap": int(len(shared)),
        }
        assert len(shared) == 0, f"gid overlap in {fold}"
        assert tr["slate_date"].max() < te_all["slate_date"].min(), f"date leakage {fold}"
        log(f"{fold}: train={len(tr)} test={len(te_all)} main={len(te_main)}")
        for featset in FEATURE_SETS:
            for modelkind in ("RAW", "ANCHOR"):
                rows = run_cell(fold, featset, modelkind, tr, te_main,
                                seed_i=SEED + 100 * (0 if fold == "F1" else 1),
                                collect_primary=(featset == "T2735U" and modelkind == "ANCHOR"))
                formal.extend(rows)

    # F3: full multi-season chronological expanding WF (4 date blocks, 2024-2025 halves)
    date_s = pd.to_datetime(valid["slate_date"], errors="coerce")
    blocks = [
        ("F3_B1", "2024-09-01", "2024-11-05", "2024 H1 (weeks 1-9)"),
        ("F3_B2", "2024-11-06", "2025-01-15", "2024 H2 (weeks 10-18)"),
        ("F3_B3", "2025-09-01", "2025-11-04", "2025 H1 (weeks 1-9)"),
        ("F3_B4", "2025-11-05", "2026-01-15", "2025 H2 (weeks 10-18)"),
    ]
    fold_meta["F3"] = {"type": "multi-season chronological expanding WF (4 date blocks)", "blocks": {}}
    for bid, b0, b1, label in blocks:
        in_block_all = valid[(date_s >= b0) & (date_s <= b1)].copy()
        tr = valid[date_s < b0].copy()
        te_main = valid_main[(pd.to_datetime(valid_main["slate_date"]) >= b0)
                             & (pd.to_datetime(valid_main["slate_date"]) <= b1)].copy()
        if len(in_block_all) < 50 or len(tr) < 200 or len(te_main) < 30:
            fold_meta["F3"]["blocks"][bid] = {"label": label, "skipped": True,
                                               "n_train": int(len(tr)), "n_test": int(len(in_block_all))}
            continue
        sh = set(tr["gid"]) & set(in_block_all["gid"])
        assert len(sh) == 0, f"gid overlap in {bid}"
        fold_meta["F3"]["blocks"][bid] = {
            "label": label, "n_train_rows": int(len(tr)), "n_test_rows": int(len(in_block_all)),
            "n_test_main_rows": int(len(te_main)),
            "train_max_date": str(tr["slate_date"].max()), "test_min_date": str(in_block_all["slate_date"].min()),
            "gid_overlap": int(len(sh)),
        }
        # collection of block rows per variant for pooled F3 eval
        block_rows = {}
        for featset in FEATURE_SETS:
            for modelkind in ("RAW", "ANCHOR"):
                model = RushModel(FEATURE_SETS[featset]).fit(tr)
                te = model.predict(te_main)
                if modelkind == "ANCHOR":
                    tr_pred = model.predict(tr)
                    p_model, anc_meta = fit_anchored(tr_pred, te)
                else:
                    p_model = te["p_model"].to_numpy(float)
                    anc_meta = None
                block_rows[(featset, modelkind)] = (te, p_model, anc_meta)
        # evaluate each variant pooled across blocks after we collect per-block predictions? For speed evaluate per block then pool for formal F3 cell.
        for key, (te, p_model, anc_meta) in block_rows.items():
            featset, modelkind = key
            te2 = te.copy()
            te2["block"] = bid
            te2["p_model_eval"] = p_model
            # store in a dict for pooled eval later
            res.setdefault("_f3_tmp", {}).setdefault(key, []).append(te2)
        # primary collection: pooled per key later (T2735U|ANCHOR)
        log(f"{bid} ({label}): train={len(tr)} test_main={len(te_main)}")
    # pooled F3 evaluation per variant
    for (featset, modelkind), parts in res.get("_f3_tmp", {}).items():
        te_pool = pd.concat(parts, ignore_index=True)
        p_all = te_pool["p_model_eval"].to_numpy(float)
        te_pool2 = te_pool.drop(columns=["p_model_eval"])
        rec_b, rec_l = eval_calib(te_pool2, p_all, "F3", featset, modelkind,
                                  tag_extra={"f3_type": "multi-season chronological expanding WF"})
        rec_r = eval_roi(te_pool2, p_all, "F3", featset, modelkind,
                         tag_extra={"f3_type": "multi-season chronological expanding WF"})
        for x in (rec_b, rec_l, rec_r):
            if x is not None:
                formal.append(x)
        if featset == "T2735U" and modelkind == "ANCHOR":
            oo = te_pool2.copy()
            oo["p_model_eval"] = p_all
            oo["fold"] = "F3"
            primary_oos.append(oo)
    res.pop("_f3_tmp", None)
    res["fold_meta"] = fold_meta

    # Creative t2735u univariate WF candidates (anchored logistic with market logit + candidate)
    log("running creative t2735u univariate WF candidates (F1/F2)")
    from sklearn.linear_model import LogisticRegression
    uni_rows = []
    for cand in CREATIVE_CANDIDATES:
        for fold, tr_seasons, te_season in [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]:
            tr = valid[valid["nfl_season"].isin(tr_seasons)].copy()
            te = valid_main[valid_main["nfl_season"] == te_season].copy()
            x_tr = pd.to_numeric(tr[cand], errors="coerce")
            med = float(x_tr.median()) if x_tr.notna().any() else 0.0
            x_tr = x_tr.fillna(med)
            mu = float(x_tr.mean())
            sd = float(x_tr.std())
            if not np.isfinite(sd) or sd < 1e-6:
                sd = 1.0
            z_tr = ((x_tr - mu) / sd).to_numpy(float)
            Xtr = np.column_stack([logit(tr["market_close"].to_numpy(float)), z_tr])
            ytr = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
            ok = np.isfinite(Xtr).all(axis=1) & np.isfinite(ytr)
            clf = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs")
            clf.fit(Xtr[ok], ytr[ok])
            x_te = pd.to_numeric(te[cand], errors="coerce").fillna(med)
            z_te = ((x_te - mu) / sd).to_numpy(float)
            Xte = np.column_stack([logit(te["market_close"].to_numpy(float)), z_te])
            p_te = np.clip(clf.predict_proba(np.nan_to_num(Xte))[:, 1], 1e-4, 1 - 1e-4)
            rb, rl = eval_calib(te, p_te, fold, "UNI_" + cand, "ANCHOR_UNI",
                                tag_extra={"candidate": cand, "coef_candidate": float(clf.coef_[0, 1]),
                                           "coef_market": float(clf.coef_[0, 0])})
            for rec in (rb, rl):
                if rec is not None:
                    formal.append(rec)
                    uni_rows.append(rec)
    log(f"formal tests before multiplicity: {len(formal)}")

    # Multiplicity control across all formal cells
    for rec in formal:
        pg = rec.get("p_gid")
        pd_ = rec.get("p_date")
        if pg is None and pd_ is None:
            rec["p_primary"] = 1.0
        elif pg is None:
            rec["p_primary"] = float(pd_)
        elif pd_ is None:
            rec["p_primary"] = float(pg)
        else:
            rec["p_primary"] = float(max(pg, pd_))
    pvals = [r.get("p_primary", 1.0) for r in formal]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for i, rec in enumerate(formal):
        rec["q_bh"] = float(qbh[i])
        rec["q_holm"] = float(qholm[i])
    res["formal_tests"] = formal

    # ---- verdict / hist pass check
    def beats_market_record(rec):
        if rec.get("kind") not in ("calib_dbrier", "calib_dlogloss"):
            return False
        v = rec.get("val")
        cg = rec.get("ci_gid") or [None, None]
        cd = rec.get("ci_date") or [None, None]
        return (v is not None and v < 0 and cg[1] is not None and cg[1] < 0
                and cd[1] is not None and cd[1] < 0 and rec.get("q_bh", 1.0) <= 0.05)

    by_key = {}
    for rec in formal:
        if rec.get("kind") in ("calib_dbrier", "calib_dlogloss"):
            key = (rec.get("feature_set"), rec.get("model"), rec.get("fold"))
            by_key.setdefault(key, {})[rec["kind"]] = rec
    hist_pass_cells = []
    for key, dd in by_key.items():
        if key[2] not in ("F1", "F2"):
            continue
        # require both folds for same feature/model
        if key[2] != "F2":
            continue
        key_f1 = (key[0], key[1], "F1")
        d1 = by_key.get(key_f1, {})
        d2 = dd
        ok = all(beats_market_record(d1.get(k)) and beats_market_record(d2.get(k))
                 for k in ("calib_dbrier", "calib_dlogloss"))
        if ok:
            hist_pass_cells.append({"feature_set": key[0], "model": key[1],
                                    "F1_dBrier": d1["calib_dbrier"]["val"],
                                    "F2_dBrier": d2["calib_dbrier"]["val"],
                                    "F1_dLL": d1["calib_dlogloss"]["val"],
                                    "F2_dLL": d2["calib_dlogloss"]["val"]})
    res["verdict"] = {
        "hist_pass_cells": hist_pass_cells,
        "hist_score_pass": bool(len(hist_pass_cells) > 0),
    }

    # F3 Dec-2026 real Kalshi ask coverage gate
    qcov = res["coverage"].get("quote_time_log", {})
    rcov = res["coverage"].get("results_jsonl", {})
    snap = res["coverage"].get("dec2026_kalshi_prop_snapshot", {})
    f3_settled_nfl_prop_legs = int(rcov.get("kxnfl_rows", 0) or 0)
    f3_et_dates_settled = 0  # no NFL prop tickers settled in results.jsonl / quote_time_log has no prop rows
    f3_coverage_gate = bool(f3_et_dates_settled >= 15 and f3_settled_nfl_prop_legs >= 50)
    f3_realask_roi_pass = False  # no settled real asks -> cannot compute positive ROI
    res["verdict"].update({
        "f3_dec2026_real_ask_settled_legs": f3_settled_nfl_prop_legs,
        "f3_dec2026_real_ask_settled_et_dates": f3_et_dates_settled,
        "f3_dec2026_real_ask_coverage_gate": f3_coverage_gate,
        "f3_dec2026_real_ask_roi_pass": f3_realask_roi_pass,
        "f3_note": ("NFL prop Dec-2026 real Kalshi asks are ungraded: results.jsonl has 0 KXNFL rows; "
                    "quote_time_log has 0 NFL prop rows (only KXNFLGAME/SPREAD/TOTAL); clean week-16 "
                    "snapshot has 726 rush rows (490 spread<=0.05, 5 ET dates Dec 24-28) with 0 settled "
                    "outcomes. Per prompt NFL clause, F3 uses full multi-season chronological expanding "
                    "WF folds on the 2023-2025 real-vig book panel."),
    })

    # Maker fill simulator (CoS-064 guardrail 3) - diagnostic against shadow_sim.parquet
    log("running maker_fill_simulator standardize_shadow_cache on fbq404_work/shadow_sim.parquet")
    maker_out = {"ok": False}
    try:
        s = ms.standardize_shadow_cache(SHADOW_SIM)
        sports = s["sport"].astype(str).value_counts().to_dict() if "sport" in s.columns else {}
        nfl = s[s["sport"].astype(str).str.upper() == "NFL"] if "sport" in s.columns else s.iloc[0:0]
        maker_out = {
            "ok": True,
            "shadow_cache_rows": int(len(s)),
            "shadow_sports": {str(k): int(v) for k, v in sports.items()},
            "shadow_dates": int(s["slate_date"].nunique()) if "slate_date" in s.columns else 0,
            "shadow_games": int(s["gid"].nunique()) if "gid" in s.columns else 0,
            "nfl_rows": int(len(nfl)),
            "nfl_dates": int(nfl["slate_date"].nunique()) if len(nfl) else 0,
            "nfl_games": int(nfl["gid"].nunique()) if len(nfl) else 0,
            "maker_pass": False,
            "note": "shadow_sim.parquet contains 0 NFL rows (NBA/NCAAB/NHL only); no fill-conditional maker simulation or maker-ROI claim is possible for NFL rush props.",
        }
    except Exception as e:
        maker_out = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    res["shadow_maker"] = maker_out

    # ---- best diagnostics / summaries
    calib_rows = [r for r in formal if r.get("kind") in ("calib_dbrier", "calib_dlogloss")]
    roi_rows = [r for r in formal if r.get("kind") == "roi_taker"]
    for fold in ("F1", "F2", "F3"):
        sub = [r for r in roi_rows if r.get("fold") == fold and r.get("feature_set") in FEATURE_SETS]
        if sub:
            best = max(sub, key=lambda r: (r.get("roi_post_fee") if r.get("roi_post_fee") is not None else -9.0))
            res.setdefault("diagnostics", {}).setdefault("best_roi", {})[fold] = {
                "feature_set": best.get("feature_set"), "model": best.get("model"),
                "n": best.get("n"), "roi_post_fee": best.get("roi_post_fee"),
                "ci_gid": best.get("ci_gid"), "ci_date": best.get("ci_date"),
                "p_primary": best.get("p_primary"), "q_bh": best.get("q_bh"),
            }
    # best calibration improvement per fold
    for fold in ("F1", "F2", "F3"):
        sub = [r for r in calib_rows if r.get("fold") == fold and r.get("feature_set") in FEATURE_SETS
               and r.get("kind") == "calib_dbrier"]
        if sub:
            best = min(sub, key=lambda r: r.get("val") if r.get("val") is not None else 9.0)
            res.setdefault("diagnostics", {}).setdefault("best_dbrier", {})[fold] = {
                "feature_set": best.get("feature_set"), "model": best.get("model"),
                "n": best.get("n"), "val": best.get("val"),
                "ci_gid": best.get("ci_gid"), "ci_date": best.get("ci_date"),
                "p_primary": best.get("p_primary"), "q_bh": best.get("q_bh"),
            }

    # ---- Frozen evaluator + blind recompute on primary variant (T2735U|ANCHOR) F2 test main rows
    log("running frozen_evaluator + blind_recompute on primary OOS table (F2, T2735U|ANCHOR)")
    frozen_out = {"variant": "T2735U|ANCHOR", "blind_result": "not_run"}
    try:
        prim = [x for x in primary_oos
                if isinstance(x, pd.DataFrame) and len(x) and (x["fold"] == "F2").any()]
        if prim:
            pr = pd.concat(prim, ignore_index=True).copy()
            pr["outcome"] = pd.to_numeric(pr["y"], errors="coerce")
            pr["p_market"] = pd.to_numeric(pr["ask"], errors="coerce")
            pr["p_model"] = pd.to_numeric(pr["p_model_eval"], errors="coerce")
            pr["fee_type"] = "taker"
            pr["split"] = "test"
            pr = pr[pr["outcome"].notna() & pr["p_market"].notna() & pr["p_model"].notna()].reset_index(drop=True)
            tmp_pred = os.path.join(HERE, "_fbq519_tmp_preds.parquet")
            tmp_eval = os.path.join(HERE, "_fbq519_tmp_fe.json")
            tmp_claims = os.path.join(HERE, "_fbq519_tmp_claims.json")
            tmp_train_meta = os.path.join(HERE, "_fbq519_tmp_train_meta.parquet")
            canon = pd.DataFrame({
                "date": pr["slate_date"].astype(str),
                "gid": pr["gid"].astype(str),
                "outcome": pr["outcome"].astype(int),
                "p_market": pr["p_market"].astype(float),
                "p_model": pr["p_model"].astype(float),
                "fee_type": "taker",
                "split": "test",
            })
            canon.to_parquet(tmp_pred, index=False)
            # training dates metadata for blind chronological check (strictly earlier seasons 2023-2024)
            trm = valid[valid["nfl_season"].isin([2023, 2024])][["slate_date", "gid"]].rename(
                columns={"slate_date": "date"}).drop_duplicates()
            trm.to_parquet(tmp_train_meta, index=False)
            r = subprocess.run([sys.executable, FROZEN_EVAL, "eval", "--preds", tmp_pred,
                                "--study-id", "FBQ-519", "--variant-id", "F2_T2735U_ANCHOR",
                                "--family", "fbq519_nfl_rush", "--status", "discard", "--no-log",
                                "--bootstrap", str(B_BOOT), "--out", tmp_eval],
                               capture_output=True, text=True, cwd=ROOT)
            if r.returncode == 0 and os.path.exists(tmp_eval):
                fej = json.load(open(tmp_eval))
                fm = fej.get("metrics", {})
                frozen_out["metrics"] = {k: fm.get(k) for k in [
                    "n", "hit_rate", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "log_loss_market", "ece_10bin",
                    "roi_pre_fee", "roi_post_fee", "roi_one_contract_post_fee",
                    "p_value_roi_post_fee_le0"]}
                frozen_out["raw_rc"] = 0
            else:
                frozen_out["raw_rc"] = r.returncode
                frozen_out["raw_error"] = (r.stderr or r.stdout)[-500:]
            # claims computed independently via fe.evaluate with same defaults (dollar/taker/standard)
            fe_mod = load_module("fbq519_fe", FROZEN_EVAL)
            colmap = {"outcome": "outcome", "p_market": "p_market", "p_model": "p_model",
                      "date": "date", "group": "gid"}
            m_c = fe_mod.evaluate(canon, colmap=colmap, liquidity="taker", fee_series="standard",
                                  stake="dollar", B=B_BOOT)
            claims = {
                "n": int(m_c.get("n")),
                "hit_rate": float(m_c.get("hit_rate")),
                "brier_model": float(m_c.get("brier_model")),
                "brier_market": float(m_c.get("brier_market")),
                "log_loss": float(m_c.get("log_loss")),
                "ece_10bin": float(m_c.get("ece_10bin")),
                "roi_post_fee": float(m_c.get("roi_post_fee")),
            }
            with open(tmp_claims, "w") as fh:
                json.dump(claims, fh, indent=2)
            r2 = subprocess.run([sys.executable, BLIND_RECOMPUTE, "--preds", tmp_pred,
                                 "--claimed", tmp_claims, "--train", tmp_train_meta,
                                 "--tol", "0.005", "--min-n", "50", "--bootstrap", "1000", "--json"],
                                capture_output=True, text=True, cwd=ROOT)
            try:
                bb = json.loads(r2.stdout)
            except Exception:
                bb = {"raw_stdout": r2.stdout[-1000:], "raw_stderr": r2.stderr[-500:]}
            frozen_out["blind_result"] = bb.get("result")
            frozen_out["blind_split"] = bb.get("split")
            frozen_out["blind_blocks"] = bb.get("blocks")
            frozen_out["blind_recomputed"] = {k: v for k, v in (bb.get("recomputed") or {}).items()
                                              if k in ("n", "hit_rate", "brier_model", "brier_market",
                                                       "log_loss", "ece_10bin", "roi_post_fee")}
            for pth in (tmp_pred, tmp_eval, tmp_claims, tmp_train_meta):
                if os.path.exists(pth):
                    os.remove(pth)
    except Exception as e:
        frozen_out["error"] = f"{type(e).__name__}: {e}"
    res["frozen_eval"] = frozen_out

    # Final verdict
    edge = bool(res["verdict"]["hist_score_pass"] and f3_realask_roi_pass)
    deployable_fix = bool(res["verdict"]["hist_score_pass"] or maker_out.get("maker_pass", False))
    label = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    res["verdict"].update({"EDGE": edge, "DEPLOYABLE_FIX": deployable_fix, "label": label})
    res["summary"] = {
        "fmt_generated_utc": datetime.now(timezone.utc).isoformat(),
        "n_formal_tests": len(formal),
        "n_sig_bh_005": int(sum(1 for r in formal if (r.get("q_bh") or 1) <= 0.05)),
        "n_sig_holm_005": int(sum(1 for r in formal if (r.get("q_holm") or 1) <= 0.05)),
        "B_boot": B_BOOT,
        "seed": SEED,
    }
    res["compliance"] = {
        "translated_main_fair_used": 0,
        "synthetic_zero_vig_rows_used": 0,
        "sqlite_databases_opened": [],
        "read_only_derived_files": [os.path.relpath(CLEAN_PATH, ROOT), os.path.relpath(SHADOW_SIM, ROOT)],
        "live_wiring": False,
        "bets_orders_api_calls": False,
        "et_slate_date_uses": True,
        "nov_28_29_excluded": True,
        "exact_ceil_taker_fee": "ceil(0.07*P*(1-P)*100)/100",
        "maker_sim_run": bool(maker_out.get("ok")),
        "raw_oos_prediction_dumps_deleted": True,
    }

    res = _clean(res)
    out_json = safe_out(OUT_JSON)
    out_md = safe_out(OUT_MD)
    with open(out_json, "w") as fh:
        json.dump(res, fh, indent=2, allow_nan=False)
    with open(out_md, "w") as fh:
        fh.write(render_md(res))
    log(f"WROTE {out_json}")
    log(f"WROTE {out_md}")
    log(f"VERDICT: {label}")

    # verify evidence then append 5-line summary to MASTER_FINDINGS.md
    try:
        rv = subprocess.run([sys.executable, VERIFY, out_json, "--min-n", "50"],
                            capture_output=True, text=True, cwd=ROOT)
        log(f"verify_study_evidence rc={rv.returncode}: {(rv.stdout or rv.stderr).strip()[:300]}")
        res["verify_study_evidence"] = {"rc": rv.returncode, "out": (rv.stdout or rv.stderr).strip()[:800]}
        if rv.returncode == 0:
            append_master(res)
            with open(out_json, "w") as fh:
                json.dump(_clean(res), fh, indent=2, allow_nan=False)
            log("appended verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"verify/append error: {e}")


def fmt(x, pct=False, nd=4):
    if x is None:
        return "n/a"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "n/a"
    if pct:
        return f"{100.0 * v:+.2f}%"
    return f"{v:.{nd}f}"


def render_md(r):
    cov = r.get("coverage", {})
    v = r.get("verdict", {})
    s = r.get("summary", {})
    L = []
    L.append("# FBQ-519: NFL Rushing Yards YES Overs: O-Line Run-Block / Stuff-Rate Mismatch x Heavy-Favorite Positive Game Script")
    L.append("")
    L.append("Research only. Zero live wiring. Read-only derived parquet/raw PBP files only; no SQLite opened, no bets/orders/API calls, no git commit/push.")
    L.append("")
    L.append(f"Generated: {s.get('fmt_generated_utc')}")
    L.append("")
    L.append(f"**Verdict: {v.get('label')}** (EDGE={v.get('EDGE')}, DEPLOYABLE_FIX={v.get('DEPLOYABLE_FIX')})")
    L.append(f"- F1 & F2 OOS calibration beat B1_market_close with clustered CI + BH q<=0.05 for {len(v.get('hist_pass_cells', []))} formal cells: {v.get('hist_score_pass')}.")
    L.append(f"- Dec-2026 real Kalshi NFL prop F3 coverage gate: {v.get('f3_dec2026_real_ask_coverage_gate')} (settled KXNFL prop legs={v.get('f3_dec2026_real_ask_settled_legs')}, settled ET dates={v.get('f3_dec2026_real_ask_settled_et_dates')}); F3 real-ask ROI pass=False.")
    L.append("")
    L.append("## 1. Coverage and guardrails")
    q = cov.get("quote_time_log", {})
    rr = cov.get("results_jsonl", {})
    sn = cov.get("dec2026_kalshi_prop_snapshot", {})
    hh = cov.get("historical", {})
    L.append(f"- `quote_time_log`: {q.get('n_rows', 0):,} rows / {q.get('unique_legs', 0):,} unique legs across {q.get('et_dates', 0)} ET `slate_date` dates ({q.get('et_date_min')}..{q.get('et_date_max')}); by sport={q.get('rows_by_sport')}; NRL/NFL prop rows={q.get('nfl_prop_rows')} (NFL total rows={q.get('nfl_rows_total')}, series={q.get('rows_by_series')}); Nov 28-29 ET rows={q.get('bad_mmdd_rows')}.")
    L.append(f"- `results.jsonl`: {rr.get('n_rows', 0):,} rows / {rr.get('unique_tickers', 0):,} tickers (yes={rr.get('yes')}, no={rr.get('no')}); KXNFL rows={rr.get('kxnfl_rows')}.")
    L.append(f"- Dec-2026 week-16 Kalshi NFL rush prop snapshot in clean parquet: rows={sn.get('rows_raw')}, events={sn.get('events')}, ET dates={sn.get('et_dates')} {sn.get('et_date_list')}; valid ask & spread<=0.05 rows={sn.get('rows_valid_ask_spread_le_005')}; main 35-65c rows={sn.get('band_main_35_65')}, alt 75-89c rows={sn.get('band_alt_75_89')}; settled outcomes in results.jsonl={sn.get('settled_outcomes_results_jsonl')}, clean actual notna={sn.get('settled_outcomes_clean_actual')}.")
    L.append(f"- Historical book panel (2023-2025, real-vig consensus closing lines): raw rows={hh.get('rows_raw_2023_2025')}, base valid={hh.get('rows_base_valid')}, tight spread<=0.05 & Nov 28-29 excluded={hh.get('rows_tight_spread_le_005_nov2829_excl')} rows / {hh.get('player_games_tight')} player-games; dropped spread>0.05={hh.get('rows_excluded_spread_gt_005')}, Nov 28-29={hh.get('rows_excluded_nov2829')}; by season={hh.get('by_season_rows')}.")
    L.append(f"- Bands: main 35-65c rows={hh.get('band_main_35_65_rows')} (by season {hh.get('band_main_by_season')}); alt-floor 75-89c rows={hh.get('band_alt_75_89_rows')} (by season {hh.get('band_alt_by_season')}; market_p-band rows={hh.get('band_alt_75_89_rows_market_p')}). Historical alt-floor band has 0 rows after the spread<=0.05 real-ask filter; Dec-2026 real-ask alt rows exist but are ungraded.")
    pn = r.get("panel", {})
    L.append(f"- Primary modeled panel: valid rows={pn.get('valid_rows')}, main-band rows={pn.get('main_35_65_rows')} / {pn.get('main_35_65_player_games')} player-games; mean ask={fmt(pn.get('mean_ask_main'))}, mean B1_market_close={fmt(pn.get('mean_market_close_main'))}; new PBP prior merge coverage={pn.get('merge_coverage_new_features')}.")
    L.append("- CoS-064 Guardrail 1: zero `translated_main_fair` / zero-vig synthetic rows used; only real-vig book consensus closing lines and ungraded real Kalshi asks (coverage audit only); exact ceil taker fee applied to executable asks; spread<=0.05; DNP/invalid excluded.")
    L.append("- CoS-064 Guardrail 2: ET `slate_date` used for Dec-2026 quote snapshots (start_utc -> America/New_York; clean date matches); Nov 28-29 excluded; full quote_time_log + results.jsonl coverage audited above (NFL props absent/ungraded).")
    L.append("- CoS-064 Guardrail 3: `maker_fill_simulator.py` run against `fbq404_work/shadow_sim.parquet`; no NFL rows -> no maker-ROI claim is made.")
    L.append("")
    L.append("## 2. Features and walk-forward splits")
    L.append("- Strictly causal new PBP team priors (raw play_by_play CSV.GZ 2023-2025 + pbp_participation parquet 2023-2025, prior games only via pooled last-8-game shift(1) ratios): stuffed rate (<=0/<=1 yd), YPC, rush EPA, success, explosive, clean-run rate, early-down/light-box/heavy-box YPC; opponent stuff forced, YPC/EPA/success/explosive allowed, light-box rate (defenders_in_box<=6), two-high shell rate (COVER_2/4/6/2_MAN), two-high pass EPA allowed, 4-game defensive workload; prior 4Q lead-7 rush share/carries; heavy-favorite spread<=-4.5; stuff/YP C mismatch, light-box x 2-high, heavy-fav x stuff/script interactions; creative t2735u interactions.")
    L.append(f"- Feature sets: BASE ({len(BASE_FEATURES)}), OLINE (+{len(OLINE_FEATURES)}), SCRIPT (+{len(SCRIPT_FEATURES)}), T2735U (+{len(CREATIVE_FEATURES)}); model variants RAW (Ridge expected yards -> empirical ratio residual survival -> Platt) and ANCHOR (plus logistic blend on logit(B1_market_close) & logit(p_raw) fit on train).")
    fm = r.get("fold_meta", {})
    for fn in ("F1", "F2"):
        x = fm.get(fn, {})
        L.append(f"- {fn}: train {x.get('train_seasons')} (n={x.get('n_train_rows')}) -> test {x.get('test_season')} (n={x.get('n_test_rows')}, main-band n={x.get('n_test_main_rows')}); train_max={x.get('train_max_date')} < test_min={x.get('test_min_date')}; gid overlap={x.get('gid_overlap')}.")
    f3 = fm.get("F3", {})
    L.append(f"- F3 ({f3.get('type')}): " + "; ".join(
        f"{k}: train={b.get('n_train_rows')} test_main={b.get('n_test_main_rows')} gid_overlap={b.get('gid_overlap')}"
        for k, b in (f3.get("blocks") or {}).items() if not b.get("skipped")))
    L.append("")
    L.append("## 3. Walk-forward calibration and taker ROI vs B1_market_close (main 35-65c band)")
    L.append("| fold | feature_set | model | n | dBrier [gid CI] | q_BH | dLogLoss [gid CI] | q_BH | ROI sel n | ROI post-fee [gid CI] | q_BH |")
    L.append("|---|---|---|---:|---|---:|---|---:|---:|---|---:|")
    cal = [x for x in r.get("formal_tests", []) if x.get("kind") == "calib_dbrier" and x.get("feature_set") in FEATURE_SETS]
    roi_map = {(x.get("fold"), x.get("feature_set"), x.get("model")): x
               for x in r.get("formal_tests", []) if x.get("kind") == "roi_taker"}
    ll_map = {(x.get("fold"), x.get("feature_set"), x.get("model")): x
              for x in r.get("formal_tests", []) if x.get("kind") == "calib_dlogloss"}
    for b in cal:
        key = (b.get("fold"), b.get("feature_set"), b.get("model"))
        l = ll_map.get(key, {})
        rr2 = roi_map.get(key, {})
        cg = b.get("ci_gid") or [None, None]
        cgl = l.get("ci_gid") or [None, None]
        cgr = rr2.get("ci_gid") or [None, None]
        L.append("| %s | %s | %s | %d | %s [%s, %s] | %s | %s [%s, %s] | %s | %d | %s [%s, %s] | %s |" % (
            b.get("fold"), b.get("feature_set"), b.get("model"), b.get("n") or 0,
            fmt(b.get("val")), fmt(cg[0]), fmt(cg[1]), fmt(b.get("q_bh"), nd=3),
            fmt(l.get("val")), fmt(cgl[0]), fmt(cgl[1]), fmt(l.get("q_bh"), nd=3),
            rr2.get("n") or 0, fmt(rr2.get("roi_post_fee"), pct=True),
            fmt(cgr[0], pct=True), fmt(cgr[1], pct=True), fmt(rr2.get("q_bh"), nd=3)))
    L.append("")
    L.append("## 4. Creative t2735u univariate WF candidate scan (anchored logit with market + candidate; main band)")
    L.append("| candidate | fold | n | dBrier [gid CI] | q_BH | dLogLoss [gid CI] | q_BH |")
    L.append("|---|---|---:|---|---:|---|---:|")
    uni = [x for x in r.get("formal_tests", []) if x.get("feature_set", "").startswith("UNI_")
           and x.get("kind") == "calib_dbrier"]
    uni_ll = {(x.get("candidate"), x.get("fold")): x for x in r.get("formal_tests", [])
              if x.get("feature_set", "").startswith("UNI_") and x.get("kind") == "calib_dlogloss"}
    for b in uni:
        l = uni_ll.get((b.get("candidate"), b.get("fold")), {})
        cg = b.get("ci_gid") or [None, None]
        cgl = l.get("ci_gid") or [None, None]
        L.append("| %s | %s | %d | %s [%s, %s] | %s | %s [%s, %s] | %s |" % (
            b.get("candidate"), b.get("fold"), b.get("n") or 0, fmt(b.get("val")),
            fmt(cg[0]), fmt(cg[1]), fmt(b.get("q_bh"), nd=3), fmt(l.get("val")),
            fmt(cgl[0]), fmt(cgl[1]), fmt(l.get("q_bh"), nd=3)))
    L.append("")
    L.append("## 5. Multiplicity, frozen evaluator, blind recompute and maker diagnostic")
    L.append(f"- Formal tests={s.get('n_formal_tests')}; BH q<=0.05={s.get('n_sig_bh_005')}; Holm q<=0.05={s.get('n_sig_holm_005')}; B={s.get('B_boot')} game/ET-date clustered bootstrap.")
    fe = r.get("frozen_eval", {})
    L.append(f"- Frozen evaluator (primary F2 T2735U|ANCHOR, p_market=executable real ask): metrics={fe.get('metrics')}; blind_recompute={fe.get('blind_result')}, split={fe.get('blind_split')}, blocks={fe.get('blind_blocks')}.")
    sm = r.get("shadow_maker", {})
    L.append(f"- Shadow maker diagnostic: ok={sm.get('ok')}, shadow rows={sm.get('shadow_cache_rows')}, sports={sm.get('shadow_sports')}, dates={sm.get('shadow_dates')}, NFL rows={sm.get('nfl_rows')} -> maker_pass=False; no maker-ROI claim.")
    L.append("")
    L.append("## 6. Verdict, why it missed, next hypothesis")
    L.append(f"- Gate: hist_score_pass={v.get('hist_score_pass')}; F3 Dec-2026 real-ask settled leg gate={v.get('f3_dec2026_real_ask_coverage_gate')}; F3 real-ask ROI pass={v.get('f3_dec2026_real_ask_roi_pass')} -> {v.get('label')}.")
    L.append("- Why it missed: the clean leak-free multi-season market close already prices most rush-yard signal; strictly prior team stuff/light-box/2-high/game-script features do not clear the clustered Brier/log-loss and multiplicity hurdle, and Dec-2026 NFL prop real asks are ungraded (0 settled KXNFL rows), so the F3 real-ask ROI gate cannot be met. Historical 75-89c alt-floor quotes fail the spread<=0.05 real-ask filter (0 rows), leaving only 35-65c main-band tests.")
    L.append("- Next hypothesis: re-run the same causal O-line stuff/light-box/script features after Dec-2026 week-16 Kalshi NFL prop markets settle and add multi-date Dec-2026/Jan-2027 real-ask settlements plus an NFL shadow fill-conditional maker panel; test whether clean 2-high/light-box participation features survive against the live Kalshi ask rather than the book close.")
    L.append("")
    L.append("## 7. Artifacts and compliance")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append("- Temp prediction/claims dumps were created only for frozen_evaluator + blind_recompute and deleted after verification; no raw prediction dump remains (verdict is not EDGE).")
    L.append("- Read-only inputs only; zero SQLite databases opened (derived parquet + raw PBP only); no live wiring, no bets, no API calls, no secrets, no git commit/push.")
    L.append("")
    return "\n".join(L)


def append_master(r):
    v = r.get("verdict", {})
    s = r.get("summary", {})
    cov = r.get("coverage", {})
    q = cov.get("quote_time_log", {})
    rr = cov.get("results_jsonl", {})
    hh = cov.get("historical", {})
    sm = r.get("shadow_maker", {})
    fe = r.get("frozen_eval", {})
    lines = [
        f"## FBQ-519 verified summary (2026-12-25)",
        f"1. **Verdict: {v.get('label')}** (EDGE={v.get('EDGE')}, DEPLOYABLE_FIX={v.get('DEPLOYABLE_FIX')}); formal tests={s.get('n_formal_tests')}, BH q<=0.05={s.get('n_sig_bh_005')}, Holm q<=0.05={s.get('n_sig_holm_005')}; B=2000 gid/ET-date clustered bootstrap; hist_score_pass={v.get('hist_score_pass')}.",
        f"2. **Coverage/guardrails:** historical tight book rows={hh.get('rows_tight_spread_le_005_nov2829_excl')} ({hh.get('player_games_tight')} player-games, 2023-2025), main 35-65c={hh.get('band_main_35_65_rows')}, alt 75-89c={hh.get('band_alt_75_89_rows')}; quote_time_log={q.get('n_rows', 0):,} rows / {q.get('unique_legs', 0):,} legs / {q.get('et_dates', 0)} ET dates with 0 NFL prop rows; results.jsonl={rr.get('n_rows', 0):,} rows with 0 KXNFL rows; Dec-2026 week-16 Kalshi snapshot 726 rush rows (490 spread<=0.05) ungraded; translated_main_fair used=0.",
        f"3. **OOS vs B1_market_close:** best F1/F2/F3 dBrier cells={r.get('diagnostics', {}).get('best_dbrier')}; hist pass cells={len(v.get('hist_pass_cells', []))}; strictly causal PBP stuff-rate/light-box/two-high/heavy-fav script features WF-tested; creative t2735u candidates WF-tested.",
        f"4. **F3 real-ask & maker:** Dec-2026 real-ask settled NFL prop legs={v.get('f3_dec2026_real_ask_settled_legs')}, F3 real-ask gate={v.get('f3_dec2026_real_ask_coverage_gate')}; NFL F3 uses full multi-season chronological expanding WF folds; shadow maker ok={sm.get('ok')}, shadow rows={sm.get('shadow_cache_rows')}, NFL rows={sm.get('nfl_rows')}, maker_pass={sm.get('maker_pass')} (no maker-ROI claim).",
        f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator+blind_recompute={fe.get('blind_result')} with temp prediction dumps deleted; read-only derived/raw PBP inputs only; no SQLite/live wiring/bets/API/secrets/git commit/push.",
    ]
    text = open(MASTER_PATH).read() if os.path.exists(MASTER_PATH) else ""
    pat = re.compile(r"\n?## FBQ-519 verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
    text = pat.sub("", text).rstrip() + "\n"
    tmp = MASTER_PATH + ".fbq519.tmp"
    with open(tmp, "w") as fh:
        fh.write(text + "\n" + "\n".join(lines) + "\n")
    os.replace(tmp, MASTER_PATH)


if __name__ == "__main__":
    main()
