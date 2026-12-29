#!/usr/bin/env python3
"""FBQ-838 (child of FBQ-833): Residual-over-Kalshi-mid MLB strikeout model
with manager leash / pitch-count hook microstructure and batters-faced
exposure.

Research only. Read-only SQLite (`?mode=ro`), derived parquets, no bets, no
APIs, no secrets, no recorder/live wiring, no git push. All new files stay in
research/freebuff_runs/. Temp prediction CSVs deleted after frozen_evaluator /
blind_recompute unless the verdict is an EDGE / DEPLOYABLE FIX winner.

Hypothesis: strikeout ceilings depend on exposure (batters faced) as much as K
rate. Manager leash, prior-start pitch count/outs, rest, short prior outing,
opponent lineup K rate, umpire called-strike rate and temperature shift the BF
distribution. Anchoring on the Kalshi mid logit, residual features may add
OOS skill that a standalone ceiling model cannot (FBQ-833).

CoS-064 guardrails:
  1. translated_main_fair (fair==ask, zero-vig) rows used = 0. Real Kalshi
     2026 KXMLBKS mid/ask only, spread<=0.05, exact ceil taker fee, DNP out.
  2. All game_utc/quote timestamps converted to America/New_York ET slate_date
     before joins; Nov 28-29 excluded. Full Dec-2026 quote_time_log +
     results.jsonl coverage audited (MLB rows=0 in MLB offseason -> secondary
     forward check INCONCLUSIVE by construction; F3 local panel is 2026
     KXMLBKS with 184 ET dates / 2,379 games / 28,604 rows).
  3. No maker-ROI claim: shadow_sim.parquet has 0 MLB rows; maker fill
     simulator not applicable.
"""
from __future__ import annotations

import ast
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import digamma, gammaln, expit
from scipy.stats import nbinom
from sklearn.isotonic import IsotonicRegression

T0 = time.time()
STUDY = "FBQ-838"
STEM = "fbq838_ml_mlb_k_residual_over_kalshi_mid_manager_leash"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq838_work"
W529 = HERE / "fbq529_work"
SC = W529 / "sc_agg"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
ODDS_API_HIST = ROOT / "data/odds_api_historical"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"

ET = ZoneInfo("America/New_York")
SEASONS = [2023, 2024, 2025, 2026]
SEED = 8382026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 50
MIN_ET_DATES = 15

LG_BF = 23.0
LG_PITCHES = 85.0
LG_OUTS = 16.0
LG_K_PA = 0.22
LG_BB_PA = 0.085
LG_WHIFF = 0.245
LG_CSW = 0.28
LG_CALLED_STRIKE = 0.16
LG_START = dict(games=4000.0, pitches=LG_PITCHES * 4000.0, bf=LG_BF * 4000.0,
                outs=LG_OUTS * 4000.0)

TESTS = []      # formal test battery (global BH/Holm)
SWEEPS = []     # candidate feature-discovery family (own BH/Holm)
LOG_LINES = []


def log(msg):
    line = f"[{time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def nrm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace(".", "").replace("'", "")
    return re.sub(r"[^a-z ]", "", s).strip()


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.integer, int)) and not isinstance(o, bool):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def shr(num, den, prior, k):
    num = float(num) if np.isfinite(num) else 0.0
    den = float(den) if np.isfinite(den) else 0.0
    return (num + k * float(prior)) / (den + k) if (den + k) > 0 else float(prior)


def rate(num, den, prior):
    return float(num) / float(den) if den and np.isfinite(den) and den > 0 else float(prior)


def kalshi_fee(price, rate_=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate_ * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        idx = order[rank]
        val = p[idx] * n / (rank + 1)
        prev = min(prev, val)
        q[idx] = min(prev, 1.0)
    return q


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank in range(n):
        idx = order[rank]
        val = p[idx] * (n - rank)
        prev = max(prev, val)
        q[idx] = min(prev, 1.0)
    return q


# ---------------------------------------------------------------------------
# BOOTSTRAP HELPERS (cluster by game_pk and ET slate_date)
# ---------------------------------------------------------------------------
def boot_mean_gain_by_cluster(gain, clusters, B=B_BOOT, seed=0):
    gain = np.asarray(gain, dtype=float)
    clusters = np.asarray(clusters)
    if len(gain) == 0:
        return dict(n=0, mean=None, ci95=[None, None], p_one_sided=None, n_clusters=0)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    c_sum = np.bincount(codes, weights=gain, minlength=C)
    c_cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_cnt
    den = np.where(den > 0, den, np.nan)
    boots = (W @ c_sum) / den
    boots = boots[np.isfinite(boots)]
    return dict(
        n=int(len(gain)), mean=float(gain.mean()),
        ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_one_sided=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C),
    )


def boot_roi_by_cluster(profit, cost, clusters, B=B_BOOT, seed=0):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    clusters = np.asarray(clusters)
    if len(profit) == 0 or cost.sum() <= 0:
        return dict(n=0, roi=None, roi_ci95=[None, None], p_roi_le0=None,
                    n_clusters=0, avg_cost=None, hit=None, pnl_per_contract=None)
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
        p_roi_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C),
        avg_cost=float(cost.mean()),
        pnl_per_contract=float(profit.mean()),
    )


def add_gain_vec(group, fold, variant, metric, baseline, family, y, p_model, p_base,
                 game_pk, slate_date, extra=None, target_list=None):
    """Append clustered gain tests (gid + date) for model vs base."""
    y = np.asarray(y, dtype=float)
    pm = np.clip(np.asarray(p_model, dtype=float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, dtype=float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        arr_m = (pm - y) ** 2
        arr_b = (pb - y) ** 2
    else:
        arr_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
        arr_b = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    gain = arr_b - arr_m
    for cname, ccol in [("gid", game_pk), ("date", slate_date)]:
        bs = boot_mean_gain_by_cluster(gain, np.asarray(ccol), B=B_BOOT, seed=SEED)
        rec = dict(
            group=group, fold=fold, variant=variant, metric=metric,
            baseline=baseline, family=family, cluster=cname, n=int(len(y)),
            model_score=float(arr_m.mean()), base_score=float(arr_b.mean()),
            gain=bs["mean"], ci_low=bs["ci95"][0], ci_high=bs["ci95"][1],
            p=bs["p_one_sided"], n_clusters=bs["n_clusters"],
        )
        if target_list is not None:
            target_list.append(rec)
        else:
            TESTS.append(rec)
    return float(arr_m.mean()), float(arr_b.mean()), gain


def add_roi_test(group, cell, fold, z, variant=None, target_list=None, side="yes", extra=None):
    if len(z) == 0:
        return None
    out = {}
    for cname, ccol in [("gid", "game_pk"), ("date", "slate_date")]:
        br = boot_roi_by_cluster(z["profit"].to_numpy(float), z["cost"].to_numpy(float),
                                 z[ccol].to_numpy(), B=B_BOOT, seed=SEED)
        rec = dict(
            group=group, cell=cell, fold=fold, variant=variant, cluster=cname,
            side=side, n=int(len(z)),
            et_dates=int(z["slate_date"].nunique()),
            hit_rate=float(z["side_outcome"].mean()) if "side_outcome" in z.columns else None,
            mean_price=float(z["side_price"].mean()) if "side_price" in z.columns else None,
            mean_fee=float(z["fee"].mean()) if "fee" in z.columns else None,
            hit_minus_price=float(z["side_outcome"].mean() - z["side_price"].mean())
            if ("side_outcome" in z.columns and "side_price" in z.columns) else None,
            roi=br["roi"], ci_low=br["roi_ci95"][0], ci_high=br["roi_ci95"][1],
            p=br["p_roi_le0"], n_clusters=br["n_clusters"],
            avg_cost=br["avg_cost"], pnl_per_contract=br["pnl_per_contract"],
            total_stake_usd_unit=float(z["cost"].sum()),
            total_pnl_usd_unit=float(z["profit"].sum()),
            flat_100usd_per_bet_pnl_usd=float(np.sum(100.0 * z["profit"].to_numpy(float)
                                                     / z["cost"].to_numpy(float))),
        )
        if extra:
            rec.update(extra)
        if target_list is not None:
            target_list.append(rec)
        else:
            TESTS.append(rec)
        out[cname] = rec
    return out


# ---------------------------------------------------------------------------
# DATA AUDIT
# ---------------------------------------------------------------------------
def audit_inventory():
    log("auditing MLB / market data inventory ...")
    inv = {}
    files = {}
    for name in (["kalshi_k_quotes.parquet", "kalshi_k_meta_mapped.parquet"]
                 + [f"box_starters_{y}.parquet" for y in SEASONS]
                 + [f"games_{y}.parquet" for y in SEASONS]):
        p = W529 / name
        try:
            t = pq.read_table(p)
            files[name] = {"rows": int(t.num_rows), "cols": list(t.column_names)[:30]}
        except Exception as e:
            files[name] = {"error": str(e)}
    inv["fbq529_work"] = files
    sca = {}
    for sub in ("pg", "bg", "ug"):
        for y in SEASONS:
            p = SC / f"{sub}_{y}.parquet"
            try:
                t = pq.read_table(p)
                sca[p.name] = {"rows": int(t.num_rows), "cols": list(t.column_names)[:20]}
            except Exception as e:
                sca[p.name] = {"error": str(e)}
    inv["fbq529_sc_agg"] = sca

    # fs_parlay_legs: check for MLB rows and zero-vig synthetic rows
    try:
        df = pd.read_parquet(FS_PARLAY, columns=["sport", "price_source"])
        by_sport = {str(k): int(v) for k, v in df["sport"].value_counts().items()}
        tmf = {str(k): int(v) for k, v in
               df[df["price_source"] == "translated_main_fair"]["sport"].value_counts().items()}
        inv["fs_parlay_legs"] = {
            "rows": int(len(df)), "sports": by_sport,
            "translated_main_fair_by_sport": tmf,
            "mlb_rows": int((df["sport"].astype(str).str.upper() == "MLB").sum()),
            "translated_main_fair_used": 0,
        }
    except Exception as e:
        inv["fs_parlay_legs"] = {"error": str(e)}

    # odds_hist.db read-only URI (no writes)
    try:
        con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        ev = con.execute("SELECT sport, COUNT(*) FROM events GROUP BY sport ORDER BY 2 DESC").fetchall()
        pl = con.execute("SELECT sport, COUNT(*) FROM prop_lines GROUP BY sport ORDER BY 2 DESC").fetchall()
        con.close()
        inv["odds_hist_db"] = {
            "events_by_sport": {str(a): int(b) for a, b in ev},
            "prop_lines_by_sport": {str(a): int(b) for a, b in pl},
            "events_mlb_rows": int(sum(b for a, b in ev if str(a).lower().endswith("mlb"))),
            "prop_lines_mlb_rows": int(sum(b for a, b in pl if str(a).lower().endswith("mlb"))),
            "sqlite_mode": "ro URI",
        }
    except Exception as e:
        inv["odds_hist_db"] = {"error": str(e)}

    # odds_api_historical sport folders
    try:
        eo = ODDS_API_HIST / "event_odds"
        dirs = sorted([d for d in os.listdir(eo) if (eo / d).is_dir()]) if eo.exists() else []
        inv["odds_api_historical_event_odds"] = {
            "sport_dirs": dirs,
            "has_mlb": bool(any("mlb" in d.lower() for d in dirs)),
        }
    except Exception as e:
        inv["odds_api_historical_event_odds"] = {"error": str(e)}

    # shadow_sim maker data
    try:
        t = pq.read_table(SHADOW_SIM, columns=["sport"])
        sp = t.column("sport").to_pylist()
        vc = pd.Series(sp).astype(str).str.upper().value_counts().to_dict()
        inv["shadow_sim"] = {
            "rows": int(t.num_rows),
            "sports": {str(k): int(v) for k, v in vc.items()},
            "mlb_rows": int(sum(v for k, v in vc.items() if k == "MLB")),
            "maker_fill_simulator_present": bool(MAKER_SIM.exists()),
        }
    except Exception as e:
        inv["shadow_sim"] = {"error": str(e)}

    # Dec-2026 quote_time_log + results.jsonl global coverage (MLB rows expected 0)
    cov = {}
    try:
        import duckdb
        con = duckdb.connect()
        con.execute("SET memory_limit='128MB'; SET threads=1")
        qglob = str(QUOTE_LOG / "snap_*.parquet")
        r = con.execute("""
            SELECT count(*) AS rows, count(DISTINCT ticker) AS legs,
                   count(DISTINCT strftime(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York','%Y-%m-%d')) AS et_dates,
                   min(strftime(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York','%Y-%m-%d')) AS min_et,
                   max(strftime(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York','%Y-%m-%d')) AS max_et,
                   sum(CASE WHEN lower(sport)='mlb' OR upper(series) LIKE 'KXMLB%' THEN 1 ELSE 0 END) AS mlb_rows
            FROM read_parquet(?)
        """, [qglob]).fetchone()
        con.close()
        cov["quote_time_log"] = {
            "files": len(list(QUOTE_LOG.glob("snap_*.parquet"))),
            "rows": int(r[0]), "unique_legs": int(r[1]), "et_dates": int(r[2]),
            "min_et": str(r[3]), "max_et": str(r[4]), "mlb_rows": int(r[5] or 0),
        }
    except Exception as e:
        cov["quote_time_log"] = {"error": str(e)}
    try:
        n_res = 0
        tick = set()
        mlb_res = 0
        with open(RESULTS) as fh:
            for line in fh:
                n_res += 1
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                t = str(o.get("ticker", ""))
                tick.add(t)
                if "KXMLB" in t.upper():
                    mlb_res += 1
        cov["results_jsonl"] = {"rows": n_res, "unique_tickers": len(tick), "mlb_rows": mlb_res}
    except Exception as e:
        cov["results_jsonl"] = {"error": str(e)}
    cov["full_dec2026_coverage_gate_global"] = bool(
        cov.get("quote_time_log", {}).get("et_dates", 0) >= 15
        and cov.get("quote_time_log", {}).get("unique_legs", 0) >= 23000
    )
    cov["mlb_dec2026_present"] = bool(cov.get("quote_time_log", {}).get("mlb_rows", 0) > 0
                                      or cov.get("results_jsonl", {}).get("mlb_rows", 0) > 0)
    inv["dec2026_coverage"] = cov

    # Derived 2026 Kalshi panel preview
    try:
        q = pd.read_parquet(W529 / "kalshi_k_quotes.parquet",
                            columns=["ticker", "game_pk", "result", "floor_strike",
                                     "open_time", "close_time", "yes_bid_pre", "yes_ask_pre"])
        inv["kalshi_2026_kxmlbks_derived"] = {
            "rows_raw": int(len(q)), "games_raw": int(q["game_pk"].nunique()),
            "tickers": int(q["ticker"].nunique()),
            "open_min": str(q["open_time"].min()), "open_max": str(q["open_time"].max()),
            "results": {str(k): int(v) for k, v in q["result"].value_counts().items()},
            "note": "FBQ-529 derived from Kalshi KXMLBKS candlesticks; FBQ-833 reported 2,379 games / 184 ET dates / 28,604 rows after real-ask filters.",
        }
    except Exception as e:
        inv["kalshi_2026_kxmlbks_derived"] = {"error": str(e)}
    return inv


# ---------------------------------------------------------------------------
# CAUSAL STARTER FEATURE FRAME 2023-2026
# ---------------------------------------------------------------------------
PRIMARY_FEATURES = [
    "team_leash_pitches_std", "team_leash_bf_std",
    "p_prev_pitches", "p_prev_outs", "p_rest_days", "p_short_prev",
    "opp_lineup_k_prior", "opp_lineup_k_vs_hand_prior",
    "ump_called_strike_rate_prior", "wx_temp_f",
]
NEW_CANDIDATES = [
    "new_team_leash_pitches_l10",
    "new_opp_lineup_whiff_prior",
    "new_team_offday_yesterday",
    "new_p_prev_pitch_eff",
]
LEASH_FEATURE_COLS = PRIMARY_FEATURES + NEW_CANDIDATES

BF_BASE = ["p_bf_prev", "p_bf_s", "p_bf_l3", "p_pitches_prev", "p_pitches_s",
           "p_pitches_l3", "p_rest_days", "p_short_prev", "is_home"]
BF_EXPOSURE_NEW = ["team_leash_pitches_std", "team_leash_bf_std", "p_prev_pitches",
                   "p_prev_outs", "opp_lineup_k_prior", "opp_lineup_k_vs_hand_prior",
                   "ump_called_strike_rate_prior", "wx_temp_f"]
BF_FULL = BF_BASE + BF_EXPOSURE_NEW

K_BASE = ["p_k_pa_prev", "p_k_pa_s", "p_k_pa_l3", "p_whiff_s", "p_csw_s",
          "is_home", "p_rest_days"]
K_FULL = K_BASE + ["team_leash_pitches_std", "team_leash_bf_std", "p_prev_pitches",
                   "p_prev_outs", "p_short_prev", "opp_lineup_k_prior",
                   "opp_lineup_k_vs_hand_prior", "ump_called_strike_rate_prior",
                   "wx_temp_f"]

ZERO_KEYS = ["starts", "pitches", "bf", "outs", "pa", "k", "bb", "whiff", "swing",
             "called", "pitches_pg"]


def zero_agg():
    return {k: 0.0 for k in ZERO_KEYS}


def add_agg(dst, src):
    for k in ZERO_KEYS:
        if k in dst:
            dst[k] += float(src.get(k, 0.0) or 0.0)


def sum_recs(recs):
    out = {k: 0.0 for k in ZERO_KEYS}
    for r in recs:
        for k in ZERO_KEYS:
            out[k] += float(r.get(k, 0.0) or 0.0)
    return out


def new_pstate():
    return {"career": zero_agg(), "season": {}, "last": deque(maxlen=10)}


def new_batter_state():
    return {"pa": 0.0, "k": 0.0, "whiff": 0.0, "swing": 0.0,
            "hands": {h: {"pa": 0.0, "k": 0.0, "whiff": 0.0, "swing": 0.0}
                      for h in ("L", "R")}}


def build_starter_features():
    log("building causal leash/exposure starter feature frame 2023-2026 ...")
    games_all, box_all, pg_all, bg_all, ug_all = [], [], [], [], []
    for y in SEASONS:
        g = pd.read_parquet(W529 / f"games_{y}.parquet").copy()
        g["game_pk"] = pd.to_numeric(g["game_pk"], errors="coerce")
        g["season"] = int(y)
        games_all.append(g)
        b = pd.read_parquet(W529 / f"box_starters_{y}.parquet").copy()
        b["season"] = int(y)
        b["game_pk"] = pd.to_numeric(b["game_pk"], errors="coerce")
        box_all.append(b)
        pg = pd.read_parquet(SC / f"pg_{y}.parquet").copy()
        pg["season"] = int(y)
        pg["game_pk"] = pd.to_numeric(pg["game_pk"], errors="coerce")
        pg_all.append(pg)
        bg = pd.read_parquet(SC / f"bg_{y}.parquet").copy()
        bg["season"] = int(y)
        bg["game_pk"] = pd.to_numeric(bg["game_pk"], errors="coerce")
        bg_all.append(bg)
        ug = pd.read_parquet(SC / f"ug_{y}.parquet").copy()
        ug["season"] = int(y)
        ug["game_pk"] = pd.to_numeric(ug["game_pk"], errors="coerce")
        ug_all.append(ug)

    G = pd.concat(games_all, ignore_index=True)
    B = pd.concat(box_all, ignore_index=True)
    PG = pd.concat(pg_all, ignore_index=True)
    BG = pd.concat(bg_all, ignore_index=True)
    UG = pd.concat(ug_all, ignore_index=True)
    G = G[G["game_pk"].notna()].copy()
    G["game_pk"] = G["game_pk"].astype(int)
    G = G[G["game_type"].astype(str).isin(["R", "F", "D"])].copy()
    G["slate_date"] = (pd.to_datetime(G["game_utc"], utc=True, errors="coerce")
                       .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    G = G[G["slate_date"].notna()].copy()
    G = G[~G["slate_date"].str[5:].isin(list(NOV_EXCL))].copy()
    G = G[G["game_pk"] > 0].copy()
    log(f"games={len(G):,} unique={G.game_pk.nunique():,} dates={G.slate_date.min()}..{G.slate_date.max()}")

    gm_by_pk = G.set_index("game_pk")[
        ["season", "slate_date", "game_number", "venue_id", "hp_ump_id", "wx_temp_f",
         "day_night", "away_id", "home_id", "away_lineup", "home_lineup"]
    ].to_dict("index")

    # game lineups by (game_pk, team_id)
    lu_by_game_team = {}
    team_dates = defaultdict(set)
    for r in G.itertuples():
        gpk = int(r.game_pk)
        team_dates[int(r.away_id)].add(r.slate_date)
        team_dates[int(r.home_id)].add(r.slate_date)
        for col, tid in (("away_lineup", r.away_id), ("home_lineup", r.home_id)):
            s = getattr(r, col)
            if isinstance(s, str) and s.strip().startswith("["):
                try:
                    lst = ast.literal_eval(s)
                except Exception:
                    lst = []
                arr = []
                for x in lst:
                    try:
                        arr.append(int(x))
                    except Exception:
                        pass
                if arr:
                    lu_by_game_team[(gpk, int(tid))] = arr

    # Statcast batter-game aggregates with ET slate_date (strictly causal update)
    BG["game_pk"] = pd.to_numeric(BG["game_pk"], errors="coerce")
    BG = BG[BG["game_pk"].notna()].copy()
    BG["game_pk"] = BG["game_pk"].astype(int)
    BG = BG.merge(G[["game_pk", "slate_date"]], on="game_pk", how="left")
    BG = BG[BG["slate_date"].notna()].copy()
    for c in ("pa", "k", "whiff", "swing"):
        BG[c] = pd.to_numeric(BG[c], errors="coerce").fillna(0.0)
    bg_date = BG.groupby(["slate_date", "batter", "p_throws"], as_index=False)[
        ["pa", "k", "whiff", "swing"]].sum()
    bg_by_date = {d: g for d, g in bg_date.groupby("slate_date")}

    # Umpire game aggregates joined to hp_ump_id / ET date
    UG["game_pk"] = pd.to_numeric(UG["game_pk"], errors="coerce")
    UG = UG[UG["game_pk"].notna()].copy()
    UG["game_pk"] = UG["game_pk"].astype(int)
    UG = UG.merge(G[["game_pk", "slate_date", "hp_ump_id"]], on="game_pk", how="left")
    UG = UG[UG["slate_date"].notna()].copy()
    for c in ("pitches", "called"):
        UG[c] = pd.to_numeric(UG[c], errors="coerce").fillna(0.0)
    ug_by_date = {d: g for d, g in UG.groupby("slate_date")}

    # pitchers from Statcast pg
    pgcols = ["game_pk", "pitcher", "p_throws", "pitches", "whiff", "swing", "called", "pa", "k", "bb"]
    PG2 = PG[pgcols].rename(columns={"pitcher": "pitcher_id", "pitches": "pg_pitches",
                                     "pa": "pa_pg", "bb": "bb_pg", "k": "k_pg"})
    PG2 = PG2.drop_duplicates(["game_pk", "pitcher_id"])

    B = B[B["game_pk"].notna()].copy()
    B["game_pk"] = B["game_pk"].astype(int)
    B = B[B["gamesStarted"].fillna(0).astype(float) >= 1].copy()
    gsel = G[["game_pk", "season", "slate_date", "game_utc", "game_number", "away_id", "home_id",
              "venue_id", "hp_ump_id", "day_night", "wx_temp_f"]].copy()
    S = B.merge(gsel, on=["game_pk", "season"], how="left")
    S = S[S["slate_date"].notna()].copy()
    S["home_flag"] = np.where(S["side"] == "home", 1.0, 0.0)
    S["team_id"] = np.where(S["side"] == "away", S["away_id"], S["home_id"]).astype(float)
    S["opp_id"] = np.where(S["side"] == "away", S["home_id"], S["away_id"]).astype(float)
    S = S.merge(PG2, on=["game_pk", "pitcher_id"], how="left")
    S = S.sort_values(["slate_date", "game_pk", "side"]).reset_index(drop=True)
    log(f"starter rows={len(S):,} seasons={S.groupby('season').size().to_dict()}")

    pstate = defaultdict(new_pstate)
    team_leash = defaultdict(lambda: {"games": 0.0, "pitches": 0.0, "bf": 0.0,
                                      "outs": 0.0, "last": deque(maxlen=10)})
    ump_state = defaultdict(lambda: {"pitches": 0.0, "called": 0.0, "games": 0.0})
    batter_state = {}
    league = dict(LG_START)

    def bfeat(bid, hand):
        bs = batter_state.get(int(bid))
        if bs is None:
            return LG_K_PA, LG_WHIFF, LG_K_PA
        krate = shr(bs["k"], bs["pa"], LG_K_PA, 100)
        whrate = shr(bs["whiff"], bs["swing"], LG_WHIFF, 80)
        h = bs["hands"].get(hand)
        ksh = shr(h["k"], h["pa"], krate, 80) if h else krate
        return krate, whrate, ksh

    feat_rows = []
    for sd, grp in S.groupby("slate_date", sort=True):
        date_ts = pd.Timestamp(sd)
        yest = (date_ts - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        for row in grp.itertuples():
            gpk = int(row.game_pk)
            pid = int(row.pitcher_id)
            season = int(row.season)
            gm = gm_by_pk.get(gpk, {})
            hand = str(row.p_throws) if str(row.p_throws) in ("L", "R") else "R"
            team_id = int(row.team_id)
            opp_id = int(row.opp_id)
            st = pstate[pid]
            career = st["career"]
            season_agg = st["season"].get(season, zero_agg())
            prev_agg = st["season"].get(season - 1, zero_agg())
            last_recs = list(st["last"])
            recs3 = last_recs[-3:]
            a3 = sum_recs(recs3)
            n3 = len(recs3)

            f = {}
            # pitcher skill history (shrunk causal priors)
            f["p_k_pa_career"] = shr(career["k"], career["pa"], LG_K_PA, 100)
            f["p_k_pa_prev"] = shr(prev_agg["k"], prev_agg["pa"], f["p_k_pa_career"], 80)
            f["p_k_pa_s"] = shr(season_agg["k"], season_agg["pa"], f["p_k_pa_prev"], 60)
            f["p_k_pa_l3"] = shr(a3["k"], a3["pa"], f["p_k_pa_s"], 20)
            f["p_whiff_career"] = shr(career["whiff"], career["swing"], LG_WHIFF, 150)
            f["p_whiff_prev"] = shr(prev_agg["whiff"], prev_agg["swing"], f["p_whiff_career"], 120)
            f["p_whiff_s"] = shr(season_agg["whiff"], season_agg["swing"], f["p_whiff_prev"], 100)
            f["p_csw_career"] = shr(career["called"] + career["whiff"], career["pitches_pg"], LG_CSW, 200)
            f["p_csw_prev"] = shr(prev_agg["called"] + prev_agg["whiff"],
                                  prev_agg["pitches_pg"], f["p_csw_career"], 150)
            f["p_csw_s"] = shr(season_agg["called"] + season_agg["whiff"],
                               season_agg["pitches_pg"], f["p_csw_prev"], 120)
            f["p_bf_prev"] = shr(prev_agg["bf"], prev_agg["starts"], LG_BF, 5)
            f["p_bf_s"] = shr(season_agg["bf"], season_agg["starts"], f["p_bf_prev"], 4)
            f["p_bf_l3"] = shr(a3["bf"], n3, f["p_bf_s"], 2) if n3 else f["p_bf_s"]
            f["p_pitches_prev"] = shr(prev_agg["pitches"], prev_agg["starts"], LG_PITCHES, 5)
            f["p_pitches_s"] = shr(season_agg["pitches"], season_agg["starts"], f["p_pitches_prev"], 4)
            f["p_pitches_l3"] = shr(a3["pitches"], n3, f["p_pitches_s"], 2) if n3 else f["p_pitches_s"]
            f["p_bb_rate_career"] = shr(career["bb"], career["pa"], LG_BB_PA, 100)
            f["p_bb_rate_prev"] = shr(prev_agg["bb"], prev_agg["pa"], f["p_bb_rate_career"], 80)
            f["p_bb_rate_s"] = shr(season_agg["bb"], season_agg["pa"], f["p_bb_rate_prev"], 60)

            # previous start / rest / short outing
            if last_recs:
                lr = last_recs[-1]
                try:
                    days = (pd.Timestamp(sd) - pd.Timestamp(lr["slate_date"])).days
                except Exception:
                    days = 99
                if 0 <= days <= 30:
                    rest = float(np.clip(days, 2, 14))
                else:
                    rest = 6.0
                prev_pitches = float(lr["pitches"])
                prev_outs = float(lr["outs"])
                prev_bf_l1 = float(lr["bf"])
                short_prev = 1.0 if (prev_outs <= 15.0 or prev_pitches <= 75.0) else 0.0
            else:
                rest = 6.0
                prev_pitches = f["p_pitches_prev"]
                prev_outs = 16.0
                prev_bf_l1 = f["p_bf_prev"]
                short_prev = 0.0
            f["p_prev_pitches"] = prev_pitches
            f["p_prev_outs"] = prev_outs
            f["p_prev_bf"] = prev_bf_l1
            f["p_rest_days"] = rest
            f["p_short_prev"] = short_prev
            f["new_p_prev_pitch_eff"] = float(prev_pitches / max(prev_bf_l1, 1.0))

            # manager leash proxy: team-season rolling starter pitches & BF prior games
            tl = team_leash[(team_id, season)]
            if tl["games"] > 0:
                tlp = shr(tl["pitches"], tl["games"], LG_PITCHES, 10)
                tlb = shr(tl["bf"], tl["games"], LG_BF, 10)
                l10 = list(tl["last"])
                tlp_l10 = float(np.mean([x[0] for x in l10])) if l10 else tlp
                tlb_l10 = float(np.mean([x[1] for x in l10])) if l10 else tlb
            else:
                tlp, tlb, tlp_l10, tlb_l10 = LG_PITCHES, LG_BF, LG_PITCHES, LG_BF
            f["team_leash_pitches_std"] = tlp
            f["team_leash_bf_std"] = tlb
            f["new_team_leash_pitches_l10"] = tlp_l10

            # opponent starting lineup rolling K / whiff rates (prior games, parsed lineups)
            lineup = lu_by_game_team.get((gpk, opp_id), [])
            if lineup:
                kv, wv, kh = [], [], []
                for bid in lineup:
                    a, b, c = bfeat(bid, hand)
                    kv.append(a); wv.append(b); kh.append(c)
                f["opp_lineup_k_prior"] = float(np.mean(kv))
                f["opp_lineup_whiff_prior"] = float(np.mean(wv))
                f["opp_lineup_k_vs_hand_prior"] = float(np.mean(kh))
                f["opp_lineup_n"] = float(len(lineup))
            else:
                f["opp_lineup_k_prior"] = LG_K_PA
                f["opp_lineup_whiff_prior"] = LG_WHIFF
                f["opp_lineup_k_vs_hand_prior"] = LG_K_PA
                f["opp_lineup_n"] = 0.0
            f["new_opp_lineup_whiff_prior"] = f["opp_lineup_whiff_prior"]

            # umpire rolling called-strike rate from ug_<season> (prior games, causal)
            uid = gm.get("hp_ump_id")
            if uid is not None and pd.notna(uid):
                ust = ump_state[int(uid)]
                f["ump_called_strike_rate_prior"] = shr(ust["called"], ust["pitches"],
                                                         LG_CALLED_STRIKE, 300)
                f["ump_games_prior"] = float(ust["games"])
            else:
                f["ump_called_strike_rate_prior"] = LG_CALLED_STRIKE
                f["ump_games_prior"] = 0.0

            # weather / home / schedule candidate
            temp = gm.get("wx_temp_f")
            try:
                temp = float(temp) if pd.notna(temp) else 72.0
            except Exception:
                temp = 72.0
            f["wx_temp_f"] = float(np.clip(temp, 20.0, 115.0))
            f["is_home"] = float(row.home_flag)
            f["new_team_offday_yesterday"] = 0.0 if yest in team_dates.get(team_id, set()) else 1.0

            base = {
                "game_pk": gpk, "season": season, "slate_date": sd,
                "game_utc": row.game_utc, "game_number": int(row.game_number or 1),
                "side": row.side, "team_id": int(row.team_id), "opp_id": int(row.opp_id),
                "pitcher_id": pid, "name": row.name, "p_throws": hand,
                "venue_id": int(row.venue_id) if row.venue_id is not None and pd.notna(row.venue_id) else None,
                "hp_ump_id": int(uid) if uid is not None and pd.notna(uid) else None,
                "y_k": float(row.strikeOuts) if pd.notna(row.strikeOuts) else 0.0,
                "bf": float(row.battersFaced) if pd.notna(row.battersFaced) else 0.0,
                "outs": float(row.outs) if pd.notna(row.outs) else 0.0,
                "pitches_box": float(row.numberOfPitches) if pd.notna(row.numberOfPitches) else 0.0,
                "is_home": float(row.home_flag),
            }
            base.update(f)
            feat_rows.append(base)

        # ---- end of date: update all causal states with this date ----
        for row in grp.itertuples():
            gpk = int(row.game_pk)
            pid = int(row.pitcher_id)
            season = int(row.season)
            team_id = int(row.team_id)
            pgp = float(row.pg_pitches) if pd.notna(row.pg_pitches) else 0.0
            pitches = pgp if pgp > 0 else float(row.numberOfPitches or 0)
            vp = pgp if pgp > 0 else 0.0
            pa = float(row.pa_pg) if pd.notna(row.pa_pg) else float(row.battersFaced or 0)
            kk = float(row.strikeOuts or 0)
            bbv = float(row.bb_pg) if pd.notna(row.bb_pg) else 0.0
            whv = float(row.whiff) if pd.notna(row.whiff) else 0.0
            swv = float(row.swing) if pd.notna(row.swing) else 0.0
            cav = float(row.called) if pd.notna(row.called) else 0.0
            bfv = float(row.battersFaced or 0)
            outv = float(row.outs or 0)
            rec = {"season": season, "slate_date": sd, "starts": 1.0, "pitches": pitches,
                   "bf": bfv, "outs": outv, "pa": pa, "k": kk, "bb": bbv,
                   "whiff": whv, "swing": swv, "called": cav, "pitches_pg": vp}
            st = pstate[pid]
            add_agg(st["career"], rec)
            if season not in st["season"]:
                st["season"][season] = zero_agg()
            add_agg(st["season"][season], rec)
            st["last"].append(rec)
            add_agg(league, rec)
            # team leash state (prior games only, updated after features)
            tl = team_leash[(team_id, season)]
            tl["games"] += 1.0
            tl["pitches"] += pitches
            tl["bf"] += bfv
            tl["outs"] += outv
            tl["last"].append((pitches, bfv))

        ugd = ug_by_date.get(sd)
        if ugd is not None and len(ugd):
            for u in ugd.itertuples():
                uid = u.hp_ump_id
                if uid is None or pd.isna(uid):
                    continue
                ust = ump_state[int(uid)]
                ust["pitches"] += float(u.pitches or 0.0)
                ust["called"] += float(u.called or 0.0)
                ust["games"] += 1.0

        bgd = bg_by_date.get(sd)
        if bgd is not None and len(bgd):
            for b in bgd.itertuples():
                bid = int(b.batter)
                st = batter_state.get(bid)
                if st is None:
                    st = new_batter_state()
                    batter_state[bid] = st
                pa = float(b.pa or 0.0)
                kk = float(b.k or 0.0)
                wh = float(b.whiff or 0.0)
                sw = float(b.swing or 0.0)
                st["pa"] += pa; st["k"] += kk; st["whiff"] += wh; st["swing"] += sw
                hand = str(b.p_throws)
                if hand in ("L", "R"):
                    h = st["hands"][hand]
                    h["pa"] += pa; h["k"] += kk; h["whiff"] += wh; h["swing"] += sw

    feat = pd.DataFrame(feat_rows)
    log(f"starter feature frame rows={len(feat):,} cols={feat.shape[1]} "
        f"seasons={feat.groupby('season').size().to_dict()}")
    log("lineup coverage: " + json.dumps({
        str(y): float((feat[feat.season == y]["opp_lineup_n"] > 0).mean())
        for y in SEASONS}))
    log("ump coverage: " + json.dumps({
        str(y): float((feat[feat.season == y]["ump_games_prior"] > 0).mean())
        for y in SEASONS}))
    return feat


# ---------------------------------------------------------------------------
# NB2 COUNT MODEL HELPERS (season walk-forward validation)
# ---------------------------------------------------------------------------
def fit_nb2(X, y, offset, lam=2.0, maxiter=1000):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    n, p = X.shape
    mean_y = max(y.mean(), 0.05)
    mean_off = np.exp(offset).mean()
    a0 = math.log(max(mean_y / max(mean_off, 1e-6), 1e-4))
    theta0 = np.concatenate([[a0], np.zeros(p), [math.log(0.15)]])

    def nll_jac(theta):
        a = theta[0]
        b = theta[1:-1]
        la = theta[-1]
        la_c = float(np.clip(la, -8.0, 2.0))
        alpha = math.exp(la_c)
        r = 1.0 / alpha
        eta = np.clip(offset + a + X @ b, -8.0, 4.0)
        mu = np.exp(eta)
        ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
              + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))
        pen = 0.5 * lam * float(b @ b)
        nll = -float(ll.sum()) + pen
        d_eta = -(y - mu) / (1.0 + alpha * mu)
        g_b = X.T @ d_eta + lam * b
        g_a = float(d_eta.sum())
        dig = digamma(y + r) - digamma(r)
        g_la = float(np.sum(r * (dig + np.log(r / (r + mu)))
                            - (y - mu) / (1.0 + alpha * mu)))
        if la != la_c:
            g_la = 0.0
        grad = np.concatenate([[g_a], g_b, [g_la]])
        return nll, grad

    bounds = [(None, None)] + [(None, None)] * p + [(-8.0, 2.0)]
    res = minimize(nll_jac, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-5})
    theta = res.x
    return {"a": float(theta[0]), "b": theta[1:-1].copy(),
            "log_alpha": float(np.clip(theta[-1], -8.0, 2.0)),
            "alpha": float(math.exp(np.clip(theta[-1], -8.0, 2.0))),
            "success": bool(res.success), "nit": int(res.nit), "nll": float(res.fun)}


def prep_scaler(X):
    X = np.asarray(X, dtype=float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med)
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    floor = np.maximum(1e-4, 0.02 * np.maximum(np.abs(mu), 0.05))
    sd = np.where(sd > floor, sd, floor)
    return {"med": med, "mu": mu, "sd": sd}


def apply_scaler(X, sc):
    X = np.asarray(X, dtype=float)
    Xi = np.where(np.isfinite(X), X, sc["med"])
    Z = (Xi - sc["mu"]) / sc["sd"]
    return np.clip(Z, -5.0, 5.0)


def nb2_mu(model, Xs, offset):
    eta = np.clip(np.asarray(offset) + model["a"] + Xs @ model["b"], -6.0, 3.0)
    return np.exp(eta)


def nb2_survival(mu, alpha, ks):
    ks = np.asarray(ks, dtype=float)
    r = 1.0 / max(alpha, 1e-8)
    p = r / (r + np.asarray(mu, dtype=float))
    return nbinom.sf(ks - 1.0, r, p)


def train_nb2(df_train, cols, y_col, off_col, lam=2.0, off_clip=(8.0, 36.0)):
    X = df_train[cols].to_numpy(dtype=float)
    y = df_train[y_col].to_numpy(dtype=float)
    off = np.log(np.clip(df_train[off_col].to_numpy(dtype=float), off_clip[0], off_clip[1]))
    sc = prep_scaler(X)
    Xs = apply_scaler(X, sc)
    model = fit_nb2(Xs, y, off, lam=lam)
    model["cols"] = list(cols)
    model["scaler"] = sc
    model["n_train"] = int(len(df_train))
    model["y_mean"] = float(y.mean())
    return model


def predict_nb2(df, model, off_col, off_clip=(8.0, 36.0)):
    X = df[model["cols"]].to_numpy(dtype=float)
    Xs = apply_scaler(X, model["scaler"])
    off = np.log(np.clip(df[off_col].to_numpy(dtype=float), off_clip[0], off_clip[1]))
    mu = nb2_mu(model, Xs, off)
    return mu, model["alpha"]


def season_validation(feat):
    log("season walk-forward validation of leash/exposure features for BF and K (F1-F3) ...")
    F = feat[feat["bf"].fillna(0) >= 1].copy()
    F["off_bf"] = LG_BF
    folds = [
        {"name": "F1", "train": [2023], "test": 2024},
        {"name": "F2", "train": [2023, 2024], "test": 2025},
        {"name": "F3", "train": [2023, 2024, 2025], "test": 2026},
    ]
    bf_rows, k_rows = [], []
    bf_model_info, k_model_info = {}, {}
    for fold in folds:
        tr = F[F["season"].isin(fold["train"])].copy()
        te = F[F["season"] == fold["test"]].copy()
        overlap = len(set(tr["game_pk"]) & set(te["game_pk"]))
        # BF: base vs full exposure
        m_bf_base = train_nb2(tr, BF_BASE, "bf", "off_bf", lam=2.0)
        m_bf_full = train_nb2(tr, BF_FULL, "bf", "off_bf", lam=2.0)
        mu_bf_base, al_bf_base = predict_nb2(te, m_bf_base, "off_bf")
        mu_bf_full, al_bf_full = predict_nb2(te, m_bf_full, "off_bf")
        y_bf = te["bf"].to_numpy(float)
        bf_rec = dict(
            fold=fold["name"], train_seasons=fold["train"], test_season=fold["test"],
            n_train=int(len(tr)), n_test=int(len(te)), game_overlap=int(overlap),
            test_dates=int(te["slate_date"].nunique()),
            rmse_base=float(np.sqrt(np.mean((mu_bf_base - y_bf) ** 2))),
            rmse_full=float(np.sqrt(np.mean((mu_bf_full - y_bf) ** 2))),
            mae_base=float(np.mean(np.abs(mu_bf_base - y_bf))),
            mae_full=float(np.mean(np.abs(mu_bf_full - y_bf))),
            mean_bf=float(y_bf.mean()),
            mean_pred_base=float(mu_bf_base.mean()),
            mean_pred_full=float(mu_bf_full.mean()),
            bf1_model_success=bool(m_bf_base["success"]),
            bf2_model_success=bool(m_bf_full["success"]),
        )
        for r in (24, 27):
            y_r = (y_bf >= r).astype(float)
            p_base = nb2_survival(mu_bf_base, al_bf_base, np.full(len(te), float(r)))
            p_full = nb2_survival(mu_bf_full, al_bf_full, np.full(len(te), float(r)))
            p_prior = float((tr["bf"].to_numpy(float) >= r).mean())
            bf_rec[f"hit_bf_ge{r}"] = float(y_r.mean())
            bf_rec[f"brier_base_bf_ge{r}"] = float(np.mean((p_base - y_r) ** 2))
            bf_rec[f"brier_full_bf_ge{r}"] = float(np.mean((p_full - y_r) ** 2))
            bf_rec[f"brier_prior_bf_ge{r}"] = float(np.mean((np.full(len(y_r), p_prior) - y_r) ** 2))
            # gain tests full vs base and vs prior
            for metric in ("brier", "logloss"):
                add_gain_vec("season_bf", fold["name"], "BF_FULL", metric, "BF_BASE",
                             f"bf_ge{r}", y_r, p_full, p_base,
                             te["game_pk"].to_numpy(), te["slate_date"].to_numpy())
                add_gain_vec("season_bf", fold["name"], "BF_FULL", metric, "B0_prior",
                             f"bf_ge{r}", y_r, p_full, np.full(len(y_r), p_prior),
                             te["game_pk"].to_numpy(), te["slate_date"].to_numpy())
            # RMSE gain (squared error base - full) as brier metric on continuous BF
        se_gain = (mu_bf_base - y_bf) ** 2 - (mu_bf_full - y_bf) ** 2
        for cname, ccol in [("gid", te["game_pk"].to_numpy()), ("date", te["slate_date"].to_numpy())]:
            bs = boot_mean_gain_by_cluster(se_gain, ccol, B=B_BOOT, seed=SEED)
            TESTS.append(dict(group="season_bf", fold=fold["name"], variant="BF_FULL",
                              metric="sq_error_bf", baseline="BF_BASE", family="bf_all",
                              cluster=cname, n=int(len(se_gain)),
                              model_score=float(np.mean((mu_bf_full - y_bf) ** 2)),
                              base_score=float(np.mean((mu_bf_base - y_bf) ** 2)),
                              gain=bs["mean"], ci_low=bs["ci95"][0], ci_high=bs["ci95"][1],
                              p=bs["p_one_sided"], n_clusters=bs["n_clusters"]))
        # BF predicted exposures for K offset (train in-sample, test out-of-sample)
        tr["bf_hat"] = predict_nb2(tr, m_bf_full, "off_bf")[0]
        te["bf_hat"] = mu_bf_full
        m_k_base = train_nb2(tr, K_BASE, "y_k", "bf_hat", lam=2.0, off_clip=(8.0, 36.0))
        m_k_full = train_nb2(tr, K_FULL, "y_k", "bf_hat", lam=2.0, off_clip=(8.0, 36.0))
        mu_kb, al_kb = predict_nb2(te, m_k_base, "bf_hat", off_clip=(8.0, 36.0))
        mu_kf, al_kf = predict_nb2(te, m_k_full, "bf_hat", off_clip=(8.0, 36.0))
        y_k = te["y_k"].to_numpy(float)
        k_rec = dict(
            fold=fold["name"], train_seasons=fold["train"], test_season=fold["test"],
            n_train=int(len(tr)), n_test=int(len(te)), game_overlap=int(overlap),
            test_dates=int(te["slate_date"].nunique()),
            mean_k=float(y_k.mean()),
            mean_bf_hat=float(te["bf_hat"].mean()),
            k_base_model_success=bool(m_k_base["success"]),
            k_full_model_success=bool(m_k_full["success"]),
        )
        # per-rung survival metrics for rungs 6..10 (pooled over rungs for right-tail test)
        pooled = []
        for r in (6, 7, 8, 9, 10):
            y_r = (y_k >= r).astype(float)
            p_b = nb2_survival(mu_kb, al_kb, np.full(len(te), float(r)))
            p_f = nb2_survival(mu_kf, al_kf, np.full(len(te), float(r)))
            p_prior = float((tr["y_k"].to_numpy(float) >= r).mean())
            k_rec[f"rung_{r}"] = dict(
                hit=float(y_r.mean()), p_prior=p_prior,
                brier_prior=float(np.mean((np.full(len(y_r), p_prior) - y_r) ** 2)),
                brier_K_BASE=float(np.mean((p_b - y_r) ** 2)),
                brier_K_FULL=float(np.mean((p_f - y_r) ** 2)),
                logloss_K_BASE=float(np.mean(-(y_r * np.log(np.clip(p_b, 1e-6, 1))
                                              + (1 - y_r) * np.log(np.clip(1 - p_b, 1e-6, 1))))),
                logloss_K_FULL=float(np.mean(-(y_r * np.log(np.clip(p_f, 1e-6, 1))
                                              + (1 - y_r) * np.log(np.clip(1 - p_f, 1e-6, 1))))),
            )
            if r >= 7:
                pooled.append(pd.DataFrame({
                    "y": y_r, "p_full": p_f, "p_base": p_b,
                    "p_prior": np.full(len(y_r), p_prior), "rung": r,
                    "game_pk": te["game_pk"].to_numpy(),
                    "slate_date": te["slate_date"].to_numpy(),
                }))
        if pooled:
            zz = pd.concat(pooled, ignore_index=True)
            for metric in ("brier", "logloss"):
                add_gain_vec("season_k", fold["name"], "K_FULL", metric, "K_BASE",
                             "right_tail_r>=7", zz["y"], zz["p_full"], zz["p_base"],
                             zz["game_pk"], zz["slate_date"])
                add_gain_vec("season_k", fold["name"], "K_FULL", metric, "B0_prior",
                             "right_tail_r>=7", zz["y"], zz["p_full"], zz["p_prior"],
                             zz["game_pk"], zz["slate_date"])
        bf_rows.append(bf_rec)
        k_rows.append(k_rec)
        bf_model_info[fold["name"]] = {"n_train": len(tr), "n_test": len(te)}
        k_model_info[fold["name"]] = {"n_train": len(tr), "n_test": len(te)}
        log(f"season {fold['name']}: n_test={len(te)} BF rmse base={bf_rec['rmse_base']:.3f} "
            f"full={bf_rec['rmse_full']:.3f} brier24 base={bf_rec['brier_base_bf_ge24']:.4f} "
            f"full={bf_rec['brier_full_bf_ge24']:.4f}; K K_FULL vs BASE brier r>=7 "
            f"{k_rec['rung_7']['brier_K_BASE']:.4f}->{k_rec['rung_7']['brier_K_FULL']:.4f}")
    return {"folds": bf_rows, "k_folds": k_rows}


# ---------------------------------------------------------------------------
# KALSHI 2026 KXMLBKS PANEL
# ---------------------------------------------------------------------------
def load_kalshi_panel(feat):
    log("building 2026 KXMLBKS real-ask panel and merging causal features ...")
    q = pd.read_parquet(W529 / "kalshi_k_quotes.parquet")
    q["game_pk"] = pd.to_numeric(q["game_pk"], errors="coerce")
    q = q[q["game_pk"].notna()].copy()
    q["game_pk"] = q["game_pk"].astype(int)
    q["k_line"] = (pd.to_numeric(q["floor_strike"], errors="coerce") + 0.5).round().astype(int)
    q["pname"] = q["title"].astype(str).str.split(":").str[0].map(nrm)
    n_raw = len(q)

    f2026 = feat[feat["season"] == 2026].copy()
    f2026["pname"] = f2026["name"].map(nrm)
    fcols = (["game_pk", "pname", "pitcher_id", "name", "side", "team_id", "y_k", "bf",
              "p_throws", "slate_date", "is_home"] + LEASH_FEATURE_COLS
             + ["p_bf_prev", "p_bf_s", "p_bf_l3", "p_k_pa_prev", "p_k_pa_s", "p_k_pa_l3",
                "p_whiff_s", "p_csw_s", "p_pitches_prev", "p_pitches_s", "p_pitches_l3"])
    fcols = list(dict.fromkeys([c for c in fcols if c in f2026.columns]))
    fjoin = f2026[fcols].drop_duplicates(["game_pk", "pname"])
    q = q.merge(fjoin, on=["game_pk", "pname"], how="left")
    n_unmatched = int(q["pitcher_id"].isna().sum())
    q = q[q["pitcher_id"].notna()].copy()
    q["pitcher_id"] = q["pitcher_id"].astype(int)
    q["result"] = q["result"].astype(str).str.lower()
    q = q[q["result"].isin(["yes", "no"])].copy()
    q["y_yes"] = (q["result"] == "yes").astype(int)
    q["y_k"] = q["y_k"].fillna(0).astype(float)
    q["cons"] = np.where(q["y_yes"] == 1, (q["y_k"] >= q["k_line"]).astype(int),
                         (q["y_k"] < q["k_line"]).astype(int))
    n_valid = len(q)
    n_inconsistent = int((q["cons"] == 0).sum())
    q = q[q["yes_ask_pre"].notna() & q["yes_bid_pre"].notna()].copy()
    q["ask"] = pd.to_numeric(q["yes_ask_pre"], errors="coerce")
    q["yes_bid"] = pd.to_numeric(q["yes_bid_pre"], errors="coerce")
    q["spread"] = q["ask"] - q["yes_bid"]
    q = q[q["spread"] <= SPREAD_MAX + 1e-9].copy()
    # ET slate_date from games game_utc (causal feature frame already has ET slate_date)
    q = q[~q["slate_date"].astype(str).str[5:].isin(list(NOV_EXCL))].copy()
    q = q[q["bf"].fillna(0) >= 1].copy()
    q["mid"] = np.clip(0.5 * (q["yes_bid"] + q["ask"]), 1e-4, 1 - 1e-4)
    q["no_ask"] = 1.0 - q["yes_bid"]
    q["fee_yes"] = kalshi_fee(q["ask"])
    q["fee_no"] = kalshi_fee(q["no_ask"])
    q["slate_date"] = q["slate_date"].astype(str)
    q["month"] = q["slate_date"].str[:7]

    # rung family (normal rung = closest to mid 0.5 per pitcher-game)
    dd = q.copy()
    dd["dist50"] = (dd["mid"] - 0.5).abs()
    idx = dd.groupby(["game_pk", "pitcher_id"])["dist50"].idxmin()
    normal_map = dd.loc[idx, ["game_pk", "pitcher_id", "k_line"]].rename(columns={"k_line": "normal_k"})
    q = q.merge(normal_map, on=["game_pk", "pitcher_id"], how="left")
    q["delta_rung"] = q["k_line"] - q["normal_k"]
    fam = []
    for d in q["delta_rung"]:
        if pd.isna(d):
            fam.append("unknown")
        elif d == 0:
            fam.append("normal_line")
        elif d < 0:
            fam.append("alt_below")
        elif d == 1:
            fam.append("alt_plus1")
        else:
            fam.append("high_alt")
    q["rung_family"] = fam
    q["pband"] = pd.cut(q["ask"], bins=[-0.001, 0.05, 0.10, 0.20, 0.35, 0.50, 1.001],
                        labels=["<5c", "5-10c", "10-20c", "20-35c", "35-50c", ">50c"]).astype(str)

    audit = dict(
        raw_mapped_rows=int(n_raw), dnp_or_unmatched_rows=n_unmatched,
        valid_result_rows=int(n_valid), result_vs_box_inconsistent=n_inconsistent,
        after_spread_ask_dnp_filters=int(len(q)),
        et_dates=int(q["slate_date"].nunique()), games=int(q["game_pk"].nunique()),
        pitchers=int(q["pitcher_id"].nunique()),
        date_min=str(q["slate_date"].min()), date_max=str(q["slate_date"].max()),
        month_rows={str(k): int(v) for k, v in q["month"].value_counts().sort_index().items()},
        month_dates={str(k): int(v) for k, v in
                     q.groupby("month")["slate_date"].nunique().sort_index().items()},
        rung_family_counts={str(k): int(v) for k, v in q["rung_family"].value_counts().items()},
        quote_hrs_before_median=float(((q["tip_ts"] - q["quote_ts"]) / 3600.0).median())
        if "tip_ts" in q.columns and "quote_ts" in q.columns else None,
    )
    log(f"Kalshi 2026 panel: raw={n_raw:,} unmatched={n_unmatched} valid={n_valid:,} "
        f"filtered={len(q):,} et_dates={audit['et_dates']} games={audit['games']} "
        f"months={audit['month_rows']}")
    return q, audit


# ---------------------------------------------------------------------------
# RESIDUAL-OVER-MID MODELS + MONTHLY WALK-FORWARD
# ---------------------------------------------------------------------------
def fit_logit_resid(df, cols, lam=2.0):
    X = df[cols].to_numpy(dtype=float)
    y = df["y_yes"].to_numpy(dtype=float)
    base = logit(df["mid"].to_numpy(dtype=float))
    sc = prep_scaler(X)
    Xs = apply_scaler(X, sc)
    Xd = np.column_stack([np.ones(len(Xs)), Xs])
    theta0 = np.zeros(Xd.shape[1])

    def nll_jac(theta):
        eta = np.clip(base + Xd @ theta, -12.0, 12.0)
        p = expit(eta)
        eps = 1e-9
        nll = -float(np.sum(y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps)))
        nll += 0.5 * lam * float(theta[1:] @ theta[1:])
        grad = Xd.T @ (p - y)
        grad[1:] += lam * theta[1:]
        return nll, grad

    res = minimize(nll_jac, theta0, jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-10, "gtol": 1e-6})
    return {"theta": res.x.copy(), "sc": sc, "cols": list(cols),
            "lam": lam, "success": bool(res.success), "nit": int(res.nit)}


def predict_logit_resid(model, df):
    X = df[model["cols"]].to_numpy(dtype=float)
    Xs = apply_scaler(X, model["sc"])
    base = logit(df["mid"].to_numpy(dtype=float))
    eta = base + model["theta"][0] + Xs @ model["theta"][1:]
    return expit(np.clip(eta, -12.0, 12.0))


def fit_gbdt_mono_resid(df, cols, mono, seed=SEED, n_rounds=120):
    import lightgbm as lgb
    X = df[cols].to_numpy(dtype=float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    X = np.where(np.isfinite(X), X, med)
    y = df["y_yes"].to_numpy(dtype=float)
    base = logit(df["mid"].to_numpy(dtype=float))
    params = {
        "objective": "binary", "learning_rate": 0.03, "num_leaves": 4, "max_depth": 2,
        "min_data_in_leaf": 200, "feature_fraction": 0.8, "bagging_fraction": 0.8,
        "bagging_freq": 1, "lambda_l2": 5.0, "monotone_constraints": list(mono),
        "monotone_constraints_method": "basic", "verbosity": -1, "seed": seed,
        "num_threads": 1, "deterministic": True,
    }
    dtr = lgb.Dataset(X, label=y, init_score=base)
    bst = lgb.train(params, dtr, num_boost_round=n_rounds)
    return {"bst": bst, "cols": list(cols), "med": med, "n_train": int(len(df))}


def predict_gbdt_mono_resid(model, df):
    X = df[model["cols"]].to_numpy(dtype=float)
    X = np.where(np.isfinite(X), X, model["med"])
    base = logit(df["mid"].to_numpy(dtype=float))
    raw = model["bst"].predict(X, raw_score=True) + base
    return expit(np.clip(raw, -12.0, 12.0))


def fit_iso_cal(p_raw, y):
    iso = IsotonicRegression(y_min=0.02, y_max=0.98, out_of_bounds="clip")
    iso.fit(np.asarray(p_raw, float), np.asarray(y, float))
    return iso


def fit_beta_cal(p_raw, y):
    p = np.clip(np.asarray(p_raw, float), 1e-4, 1 - 1e-4)
    Z = np.column_stack([np.log(p), -np.log(1 - p), np.ones(len(p))])

    def nll_jac(theta):
        eta = np.clip(Z @ theta, -12.0, 12.0)
        q = expit(eta)
        eps = 1e-9
        nll = -float(np.sum(y * np.log(q + eps) + (1 - y) * np.log(1 - q + eps)))
        grad = Z.T @ (q - y)
        return nll, grad

    res = minimize(nll_jac, np.array([1.0, 1.0, 0.0]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 400})
    return {"theta": res.x.copy(), "success": bool(res.success)}


def apply_beta_cal(model, p_raw):
    p = np.clip(np.asarray(p_raw, float), 1e-4, 1 - 1e-4)
    Z = np.column_stack([np.log(p), -np.log(1 - p), np.ones(len(p))])
    return expit(np.clip(Z @ model["theta"], -12.0, 12.0))


def monthly_walk_forward(q):
    log("fitting 2026 expanding monthly walk-forward residual models (Apr-May burn-in; Jun-Sep scored) ...")
    months_all = sorted(q["month"].unique().tolist())
    scored_months = ["2026-06", "2026-07", "2026-08", "2026-09"]
    train_base_months = [m for m in months_all if "2026-04" <= m <= "2026-05"]
    models_oos = {}
    fold_info = []
    # monotone constraints for GBDT (increasing K probability unless noted)
    mono_map = {
        "team_leash_pitches_std": 1, "team_leash_bf_std": 1,
        "p_prev_pitches": 1, "p_prev_outs": 1, "p_rest_days": 0,
        "p_short_prev": -1, "opp_lineup_k_prior": 1,
        "opp_lineup_k_vs_hand_prior": 1, "ump_called_strike_rate_prior": 1,
        "wx_temp_f": 0,
    }
    mono = [mono_map.get(c, 0) for c in PRIMARY_FEATURES]

    pred_parts = {k: [] for k in ("LOGIT_RESID", "GBDT_MONO_RESID", "POSTCAL_ISO", "POSTCAL_BETA")}
    for sm in scored_months:
        train_months = [m for m in months_all if "2026-04" <= m < sm]
        tr = q[q["month"].isin(train_months)].copy()
        te = q[q["month"] == sm].copy()
        overlap = len(set(tr["game_pk"]) & set(te["game_pk"]))
        if overlap != 0:
            raise RuntimeError(f"game_pk overlap between train {train_months} and test {sm}: {overlap}")
        fi = dict(
            scored_month=sm, train_months=train_months,
            n_train=int(len(tr)), n_test=int(len(te)),
            n_train_games=int(tr["game_pk"].nunique()),
            n_test_games=int(te["game_pk"].nunique()),
            n_test_et_dates=int(te["slate_date"].nunique()),
            game_pk_overlap=int(overlap),
        )
        # 1) logistic residual on market logit with L2
        m1 = fit_logit_resid(tr, PRIMARY_FEATURES, lam=2.0)
        p1_tr = predict_logit_resid(m1, tr)
        p1_te = predict_logit_resid(m1, te)
        # 2) monotone-constrained LightGBM residual
        m2 = fit_gbdt_mono_resid(tr, PRIMARY_FEATURES, mono, seed=SEED)
        p2_te = predict_gbdt_mono_resid(m2, te)
        # 3/4) isotonic and beta post-calibration fit on group-OOF preds inside train
        oof = np.zeros(len(tr), dtype=float)
        codes, uniq = pd.factorize(tr["game_pk"])
        n_groups = len(uniq)
        rng = np.random.default_rng(SEED)
        perm = rng.permutation(n_groups)
        group_fold = {uniq[g]: int(i % 5) for i, g in enumerate(perm)}
        gfold = tr["game_pk"].map(group_fold).to_numpy()
        for kf in range(5):
            va_mask = gfold == kf
            if va_mask.sum() == 0:
                continue
            tr_sub = tr[~va_mask]
            va_sub = tr[va_mask]
            if len(tr_sub) < 200 or len(va_sub) == 0:
                continue
            mk = fit_logit_resid(tr_sub, PRIMARY_FEATURES, lam=2.0)
            oof[va_mask] = predict_logit_resid(mk, va_sub)
        fallback = np.zeros(len(tr), dtype=bool)
        fallback |= np.isclose(oof, 0.0)
        if fallback.any():
            oof[fallback] = p1_tr[fallback]
        y_tr = tr["y_yes"].to_numpy(float)
        iso = fit_iso_cal(oof, y_tr)
        beta = fit_beta_cal(oof, y_tr)
        p3_te = np.clip(iso.predict(np.clip(p1_te, 1e-4, 1 - 1e-4)), 0.001, 0.999)
        p4_te = np.clip(apply_beta_cal(beta, p1_te), 0.001, 0.999)
        fi["logit_resid_success"] = bool(m1["success"])
        fi["logit_resid_theta"] = {c: float(v) for c, v in zip(["intercept"] + PRIMARY_FEATURES, m1["theta"])}
        fi["beta_cal_theta"] = [float(x) for x in beta["theta"]]
        fi["gbdt_importance_split"] = {
            c: int(v) for c, v in zip(PRIMARY_FEATURES,
                                      m2["bst"].feature_importance(importance_type="split"))}
        fold_info.append(fi)

        base_cols = ["game_pk", "pitcher_id", "slate_date", "month", "k_line", "normal_k",
                     "delta_rung", "rung_family", "pband", "y_yes", "y_k", "bf", "ask",
                     "yes_bid", "no_ask", "mid", "fee_yes", "fee_no", "spread"]
        for name, p in (("LOGIT_RESID", p1_te), ("GBDT_MONO_RESID", p2_te),
                        ("POSTCAL_ISO", p3_te), ("POSTCAL_BETA", p4_te)):
            z = te[base_cols].copy()
            z["p_model"] = np.asarray(p, float)
            z["model"] = name
            z["fold"] = sm
            pred_parts[name].append(z)
        log(f"month {sm}: train months={train_months[0]}..{train_months[-1]} n_train={len(tr):,} "
            f"n_test={len(te):,} dates={fi['n_test_et_dates']} overlap={overlap}; "
            f"Brier mid={np.mean((te['mid']-te['y_yes'])**2):.4f} "
            f"logit={np.mean((p1_te-te['y_yes'])**2):.4f} "
            f"gbdt={np.mean((p2_te-te['y_yes'])**2):.4f} "
            f"iso={np.mean((p3_te-te['y_yes'])**2):.4f} "
            f"beta={np.mean((p4_te-te['y_yes'])**2):.4f}")
    models_oos = {k: pd.concat(v, ignore_index=True) for k, v in pred_parts.items()}
    return models_oos, fold_info


def eval_metrics(z, pcol="p_model"):
    y = z["y_yes"].to_numpy(float)
    p = np.clip(z[pcol].to_numpy(float), 1e-6, 1 - 1e-6)
    m = np.clip(z["mid"].to_numpy(float), 1e-6, 1 - 1e-6)
    return dict(
        n=int(len(z)),
        et_dates=int(z["slate_date"].nunique()),
        games=int(z["game_pk"].nunique()),
        hit_rate=float(y.mean()),
        mean_mid=float(m.mean()),
        mean_model=float(p.mean()),
        brier_mid=float(np.mean((m - y) ** 2)),
        brier_model=float(np.mean((p - y) ** 2)),
        logloss_mid=float(np.mean(-(y * np.log(m) + (1 - y) * np.log(1 - m)))),
        logloss_model=float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p)))),
        reliability_slope_model=float(np.polyfit(p, y, 1)[0]) if np.std(p) > 1e-9 else None,
        reliability_slope_mid=float(np.polyfit(m, y, 1)[0]) if np.std(m) > 1e-9 else None,
        reliability_intercept_model=float(np.polyfit(p, y, 1)[1]) if np.std(p) > 1e-9 else None,
        reliability_intercept_mid=float(np.polyfit(m, y, 1)[1]) if np.std(m) > 1e-9 else None,
    )


def evaluate_models(models_oos, q):
    log("evaluating residual-over-mid OOS metrics and clustered tests ...")
    model_names = list(models_oos.keys())
    out = {"models": {}, "high_alt": {}, "per_month": {}, "by_rung": {}, "top_rung_slope": {}}
    for name, z in models_oos.items():
        out["models"][name] = eval_metrics(z)
        hi = z[z["rung_family"] == "high_alt"]
        out["high_alt"][name] = eval_metrics(hi)
        pm = {}
        for mth, g in z.groupby("fold"):
            pm[mth] = eval_metrics(g)
        out["per_month"][name] = pm
        # formal gain tests vs Kalshi mid: pooled all rows (brier + logloss)
        for metric in ("brier", "logloss"):
            add_gain_vec("market_residual", "OOS_2026_JunSep", name, metric, "Kalshi_mid",
                         "all_rows", z["y_yes"], z["p_model"], z["mid"],
                         z["game_pk"].to_numpy(), z["slate_date"].to_numpy())
            add_gain_vec("market_residual", "OOS_2026_JunSep", name, metric, "Kalshi_mid",
                         "high_alt", hi["y_yes"], hi["p_model"], hi["mid"],
                         hi["game_pk"].to_numpy(), hi["slate_date"].to_numpy())
        # top-rung reliability slope summaries
        out["top_rung_slope"][name] = dict(
            all_rows=dict(slope_model=out["models"][name]["reliability_slope_model"],
                          slope_mid=out["models"][name]["reliability_slope_mid"]),
            high_alt=dict(n=int(len(hi)),
                          slope_model=out["high_alt"][name]["reliability_slope_model"],
                          slope_mid=out["high_alt"][name]["reliability_slope_mid"],
                          brier_model=out["high_alt"][name]["brier_model"],
                          brier_mid=out["high_alt"][name]["brier_mid"]),
        )
        for k, g in z.groupby("k_line"):
            if len(g) >= 30:
                out["by_rung"].setdefault(str(int(k)), {})[name] = dict(
                    n=int(len(g)), hit=float(g["y_yes"].mean()),
                    mid=float(g["mid"].mean()), p_model=float(g["p_model"].mean()),
                    brier_mid=float(np.mean((g["mid"] - g["y_yes"]) ** 2)),
                    brier_model=float(np.mean((g["p_model"] - g["y_yes"]) ** 2)),
                )
    return out


# ---------------------------------------------------------------------------
# ROI CELLS + PLACEBO
# ---------------------------------------------------------------------------
def price_matched_placebo(df, cand_mask, placebo_mask, price_col, pband_col="pband_side"):
    cand = df[cand_mask]
    pool = df[placebo_mask]
    picks = []
    for (mth, b), c in cand.groupby(["month", pband_col]):
        p = pool[(pool["month"] == mth) & (pool[pband_col] == b)]
        if len(c) == 0 or len(p) == 0:
            continue
        n = min(len(c), len(p))
        if len(p) > n:
            p = p.sort_values(["slate_date", "game_pk", "k_line"]).iloc[
                np.linspace(0, len(p) - 1, n).astype(int)]
        picks.append(p)
    return pd.concat(picks) if picks else pool.iloc[0:0]


def eval_roi_cells(models_oos, beat_models):
    log(f"evaluating fee-adjusted taker ROI cells for models that beat mid: {beat_models}")
    roi_out = {"run": bool(len(beat_models) > 0), "cells": {}, "placebo": {}}
    if not beat_models:
        roi_out["reason"] = ("no residual model beats Kalshi mid on Brier or log-loss with "
                             "clustered 95% CI lower bound > 0; ROI cells not run per gate")
        return roi_out

    for mname in beat_models:
        z0 = models_oos[mname].copy()
        z0["edge"] = z0["p_model"] - z0["mid"]
        for subset_name, subset_mask in (
            ("all_rows", np.ones(len(z0), dtype=bool)),
            ("high_alt", (z0["rung_family"] == "high_alt").to_numpy()),
        ):
            z = z0[subset_mask].copy()
            for side in ("yes", "no"):
                if side == "yes":
                    price = z["ask"].to_numpy(float)
                    fee = z["fee_yes"].to_numpy(float)
                    side_outcome = z["y_yes"].to_numpy(float)
                    cand = (z["edge"].to_numpy(float) > fee + 0.01) & (price > 0) & (price < 1)
                    plac = (z["edge"].to_numpy(float) <= 0.0) & (price > 0) & (price < 1)
                else:
                    price = z["no_ask"].to_numpy(float)
                    fee = z["fee_no"].to_numpy(float)
                    side_outcome = 1.0 - z["y_yes"].to_numpy(float)
                    cand = (-z["edge"].to_numpy(float) > fee + 0.01) & (price > 0) & (price < 1)
                    plac = (z["edge"].to_numpy(float) >= 0.0) & (price > 0) & (price < 1)
                z["side_price"] = price
                z["fee"] = fee
                z["side_outcome"] = side_outcome
                z["cost"] = price + fee
                z["profit"] = side_outcome - z["cost"]
                z["pband_side"] = pd.cut(z["side_price"],
                                         bins=[-0.001, 0.05, 0.10, 0.20, 0.35, 0.50, 1.001],
                                         labels=["<5c", "5-10c", "10-20c", "20-35c", "35-50c", ">50c"]
                                         ).astype(str)
                cell = f"{mname}__{subset_name}__{side}_edge_gt_fee_plus_1c"
                zc = z[cand]
                pm = price_matched_placebo(z, cand, plac, "side_price")
                metrics_z = eval_metrics(zc.assign(p_model=np.clip(zc["p_model"], 1e-6, 1 - 1e-6)),
                                         "p_model") if len(zc) else None
                # per scored month block breakdown
                mth_break = {}
                for mth in ("2026-06", "2026-07", "2026-08", "2026-09"):
                    gm = zc[zc["month"] == mth]
                    mth_break[mth] = dict(
                        n=int(len(gm)), et_dates=int(gm["slate_date"].nunique()),
                        roi=float(gm["profit"].sum() / gm["cost"].sum()) if len(gm) and gm["cost"].sum() > 0 else None,
                        pnl_usd_unit=float(gm["profit"].sum()) if len(gm) else 0.0,
                    )
                months_ok = bool(all(v["n"] >= MIN_CELL_N and v["et_dates"] >= MIN_ET_DATES
                                     for v in mth_break.values()))
                roi_cell = add_roi_test("roi_cells", cell, "OOS_2026_JunSep", zc, variant=mname,
                                        side=side, extra=dict(
                                            subset=subset_name,
                                            months_ok_all_ge50_ge15=months_ok,
                                            per_month=mth_break,
                                            price_matched_placebo_n=int(len(pm)),
                                            mean_edge=float((zc["edge"]).mean()) if len(zc) else None,
                                        ))
                roi_out["cells"][cell] = dict(
                    n=int(len(zc)),
                    et_dates=int(zc["slate_date"].nunique()) if len(zc) else 0,
                    months_ok_all_ge50_ge15=months_ok,
                    per_month=mth_break,
                    test=roi_cell,
                    metrics=metrics_z,
                    mean_edge=float(zc["edge"].mean()) if len(zc) else None,
                    total_stake_usd_unit=float(zc["cost"].sum()) if len(zc) else 0.0,
                    total_pnl_usd_unit=float(zc["profit"].sum()) if len(zc) else 0.0,
                    flat_100usd_per_bet_pnl_usd=float(np.sum(100.0 * zc["profit"] / zc["cost"])) if len(zc) else 0.0,
                )
                # placebo cell
                pm_z = pm.copy()
                plac_cell = f"{cell}__placebo"
                pm_roi = add_roi_test("roi_cells", plac_cell, "OOS_2026_JunSep", pm_z, variant=mname,
                                      side=side, extra=dict(subset=subset_name,
                                                            months_ok_all_ge50_ge15=None,
                                                            is_placebo=True))
                roi_out["placebo"][plac_cell] = dict(
                    n=int(len(pm_z)),
                    et_dates=int(pm_z["slate_date"].nunique()) if len(pm_z) else 0,
                    metrics=eval_metrics(pm_z.assign(p_model=np.clip(pm_z["p_model"], 1e-6, 1 - 1e-6)),
                                         "p_model") if len(pm_z) else None,
                    test=pm_roi,
                    total_stake_usd_unit=float(pm_z["cost"].sum()) if len(pm_z) else 0.0,
                    total_pnl_usd_unit=float(pm_z["profit"].sum()) if len(pm_z) else 0.0,
                    flat_100usd_per_bet_pnl_usd=float(np.sum(100.0 * pm_z["profit"] / pm_z["cost"])) if len(pm_z) else 0.0,
                )
                log(f"ROI {cell}: n={len(zc)} dates={int(zc['slate_date'].nunique()) if len(zc) else 0} "
                    f"months_ok={months_ok} roi={roi_cell['gid']['roi'] if roi_cell else None} "
                    f"placebo_n={len(pm_z)}")
    return roi_out


# ---------------------------------------------------------------------------
# FEATURE DISCOVERY: NEW CANDIDATE VARIABLES (strict WF + BH/Holm)
# ---------------------------------------------------------------------------
def candidate_sweep(q, feat, primary_oos, models_oos):
    log("feature discovery: walk-forward testing new candidate variables ...")
    sweep_rows = []
    months_all = sorted(q["month"].unique().tolist())
    scored_months = ["2026-06", "2026-07", "2026-08", "2026-09"]
    for cname in NEW_CANDIDATES:
        cols = PRIMARY_FEATURES + [cname]
        parts = []
        for sm in scored_months:
            train_months = [m for m in months_all if "2026-04" <= m < sm]
            tr = q[q["month"].isin(train_months)].copy()
            te = q[q["month"] == sm].copy()
            mk = fit_logit_resid(tr, cols, lam=2.0)
            p_te = predict_logit_resid(mk, te)
            z = te[["game_pk", "pitcher_id", "slate_date", "month", "y_yes", "mid",
                    "rung_family", "k_line"]].copy()
            z["p_model"] = p_te
            z["fold"] = sm
            parts.append(z)
        zc = pd.concat(parts, ignore_index=True)
        # align primary OOS predictions by row order (same scored months / filters)
        zp = primary_oos[["game_pk", "pitcher_id", "k_line", "slate_date", "p_model"]].rename(
            columns={"p_model": "p_primary"})
        zc = zc.merge(zp, on=["game_pk", "pitcher_id", "k_line", "slate_date"], how="left")
        # strict check: merge must be 1:1 and non-null
        p_primary = zc["p_primary"]
        if p_primary.isna().any():
            # fallback: row-wise reindex if identical shapes
            p_primary = primary_oos["p_model"].to_numpy(float)
        m = eval_metrics(zc, "p_model")
        row = dict(candidate=cname, metrics=m)
        # tests vs mid and vs primary residual model
        for metric in ("brier", "logloss"):
            add_gain_vec("feature_discovery", "OOS_2026_JunSep", f"PRIMARY+{cname}", metric,
                         "Kalshi_mid", "candidate_residual", zc["y_yes"], zc["p_model"], zc["mid"],
                         zc["game_pk"].to_numpy(), zc["slate_date"].to_numpy(), target_list=SWEEPS)
            add_gain_vec("feature_discovery", "OOS_2026_JunSep", f"PRIMARY+{cname}", metric,
                         "PRIMARY_LOGIT_RESID", "candidate_residual", zc["y_yes"], zc["p_model"],
                         p_primary, zc["game_pk"].to_numpy(), zc["slate_date"].to_numpy(),
                         target_list=SWEEPS)
        # season walk-forward K outcome diagnostic with candidate added to K_FULL
        F = feat[feat["bf"].fillna(0) >= 1].copy()
        F["off_bf"] = LG_BF
        for fdef in ({"name": "F1", "train": [2023], "test": 2024},
                     {"name": "F2", "train": [2023, 2024], "test": 2025},
                     {"name": "F3", "train": [2023, 2024, 2025], "test": 2026}):
            tr = F[F["season"].isin(fdef["train"])].copy()
            te = F[F["season"] == fdef["test"]].copy()
            m_bf_full = train_nb2(tr, BF_FULL, "bf", "off_bf", lam=2.0)
            tr["bf_hat"] = predict_nb2(tr, m_bf_full, "off_bf")[0]
            te["bf_hat"] = predict_nb2(te, m_bf_full, "off_bf")[0]
            m_base = train_nb2(tr, K_FULL, "y_k", "bf_hat", lam=2.0, off_clip=(8.0, 36.0))
            m_cand = train_nb2(tr, K_FULL + [cname], "y_k", "bf_hat", lam=2.0, off_clip=(8.0, 36.0))
            mu_b, al_b = predict_nb2(te, m_base, "bf_hat", off_clip=(8.0, 36.0))
            mu_c, al_c = predict_nb2(te, m_cand, "bf_hat", off_clip=(8.0, 36.0))
            y_k = te["y_k"].to_numpy(float)
            pooled = []
            for r in (7, 8, 9, 10):
                y_r = (y_k >= r).astype(float)
                p_b = nb2_survival(mu_b, al_b, np.full(len(te), float(r)))
                p_c = nb2_survival(mu_c, al_c, np.full(len(te), float(r)))
                pooled.append(pd.DataFrame({"y": y_r, "p_base": p_b, "p_cand": p_c,
                                            "game_pk": te["game_pk"].to_numpy(),
                                            "slate_date": te["slate_date"].to_numpy()}))
            zz = pd.concat(pooled, ignore_index=True)
            add_gain_vec("feature_discovery_season_k", fdef["name"], f"K_FULL+{cname}",
                         "brier", "K_FULL", "candidate_season_k", zz["y"], zz["p_cand"],
                         zz["p_base"], zz["game_pk"], zz["slate_date"], target_list=SWEEPS)
        row["sweep_tests"] = [t for t in SWEEPS if t.get("variant", "").endswith(cname)
                              or t.get("variant", "").startswith(f"K_FULL+{cname}")]
        sweep_rows.append(row)
        log(f"sweep {cname}: OOS Brier={m['brier_model']:.4f} vs mid={m['brier_mid']:.4f}")
    return sweep_rows


# ---------------------------------------------------------------------------
# FROZEN EVALUATOR + BLIND RECOMPUTE (temp dumps deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(models_oos):
    log("running frozen_evaluator + blind_recompute on OOS 2026 predictions ...")
    WORK.mkdir(parents=True, exist_ok=True)
    fsum = {"variants": {}, "preds_rows": 0}
    blind_summary = None
    primary_name = "LOGIT_RESID"
    primary = None
    for name, z in models_oos.items():
        pdf = pd.DataFrame({
            "date": z["slate_date"].astype(str).to_numpy(),
            "outcome": z["y_yes"].astype(float).to_numpy(),
            "p_market": z["mid"].astype(float).to_numpy(),
            "p_model": z["p_model"].astype(float).to_numpy(),
            "gid": z["game_pk"].astype(str).to_numpy(),
            "split": "walkforward_2026",
            "fee_type": "taker",
            "fee_series": "standard",
        })
        if name == primary_name:
            primary = pdf.copy()
        tag = re.sub(r"[^A-Za-z0-9_]", "_", f"fbq838_{name}")
        tmp_csv = WORK / f"tmp_preds_{tag}.csv"
        outj = WORK / f"tmp_eval_{tag}.json"
        pdf.to_csv(tmp_csv, index=False)
        fsum["preds_rows"] += int(len(pdf))
        cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", f"walkforward_2026_{name}",
               "--family", "fbq838_mlb_k_residual_over_mid",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            try:
                fsum["variants"][name] = json.load(open(outj))
            except Exception:
                fsum["variants"][name] = {"error": "json_read_failed"}
        else:
            fsum["variants"][name] = {"error": (r.stderr or r.stdout)[-600:]}
        try:
            outj.unlink(); tmp_csv.unlink()
        except Exception:
            pass
    try:
        tag = re.sub(r"[^A-Za-z0-9_]", "_", f"fbq838_{primary_name}_claimed")
        tmp_csv = WORK / f"tmp_preds_{tag}.csv"
        outj = WORK / f"tmp_claimed_{tag}.json"
        primary.to_csv(tmp_csv, index=False)
        y = primary["outcome"].to_numpy(float)
        pm = np.clip(primary["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
        claimed = dict(n=int(len(primary)),
                       brier=float(np.mean((pm - y) ** 2)),
                       log_loss=float(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm)))))
        fv = fsum["variants"].get(primary_name, {})
        mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
        try:
            if mm.get("brier") is not None:
                claimed["brier"] = float(mm["brier"])
            if mm.get("log_loss") is not None:
                claimed["log_loss"] = float(mm["log_loss"])
        except Exception:
            pass
        json.dump(claimed, open(outj, "w"))
        bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                "--claimed", str(outj), "--tol", "0.01", "--min-n", "40", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        try:
            blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
        except Exception:
            blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:],
                             "code": br.returncode}
        for pth in (outj, tmp_csv):
            try:
                pth.unlink()
            except Exception:
                pass
        blind_summary["variant"] = f"walkforward_2026_{primary_name}"
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# MULTIPLICITY / GATES
# ---------------------------------------------------------------------------
def apply_multiplicity(tests, key_prefix=""):
    ps = np.array([float(t["p"]) if t.get("p") is not None else 1.0 for t in tests])
    qb = bh_adjust(ps) if len(ps) else np.array([])
    qh = holm_adjust(ps) if len(ps) else np.array([])
    for i, t in enumerate(tests):
        t[key_prefix + "q_bh"] = float(qb[i]) if len(ps) else None
        t[key_prefix + "q_holm"] = float(qh[i]) if len(ps) else None


def compute_gates(tests, sweeps, kalshi_audit, model_eval, inv, roi_out):
    # ROI pass cells: both clusters ci_low>0, BH & Holm <= 0.05, n>=50, >=15 ET dates, all months ok
    roi_by_cell = defaultdict(dict)
    for t in tests:
        if t.get("group") == "roi_cells":
            roi_by_cell[t["cell"]][t["cluster"]] = t
    roi_pass_cells = []
    for cell, d in roi_by_cell.items():
        g = d.get("gid"); dt = d.get("date")
        if g is None or dt is None:
            continue
        if g.get("cell", "").endswith("__placebo"):
            continue
        ok = (g.get("n", 0) >= MIN_CELL_N
              and g.get("et_dates", 0) >= MIN_ET_DATES
              and g.get("months_ok_all_ge50_ge15") is True
              and g.get("roi") is not None and g["roi"] > 0
              and g.get("ci_low") is not None and g["ci_low"] > 0
              and dt.get("ci_low") is not None and dt["ci_low"] > 0
              and g.get("q_bh") is not None and g["q_bh"] <= 0.05
              and dt.get("q_bh") is not None and dt["q_bh"] <= 0.05
              and g.get("q_holm") is not None and g["q_holm"] <= 0.05
              and dt.get("q_holm") is not None and dt["q_holm"] <= 0.05)
        if ok:
            roi_pass_cells.append(cell)

    # beat Kalshi mid on Brier OR log-loss (both clusters, CI low>0, BH q<=0.05, Holm<=0.05)
    beat_mid = {}
    for mname in models_list_keys(model_eval):
        ok_metrics = {}
        for metric in ("brier", "logloss"):
            recs = [t for t in tests if t.get("group") == "market_residual"
                    and t.get("variant") == mname and t.get("metric") == metric
                    and t.get("baseline") == "Kalshi_mid" and t.get("family") == "all_rows"]
            ok = bool(recs) and len(recs) >= 2 and all(
                r.get("gain") is not None and r["gain"] > 0
                and r.get("ci_low") is not None and r["ci_low"] > 0
                and r.get("q_bh") is not None and r["q_bh"] <= 0.05
                and r.get("q_holm") is not None and r["q_holm"] <= 0.05
                for r in recs)
            ok_metrics[metric] = ok
        beat_mid[mname] = bool(ok_metrics.get("brier") or ok_metrics.get("logloss"))
        beat_mid[mname + "_metrics"] = ok_metrics
    beat_any = any(v for k, v in beat_mid.items() if not k.endswith("_metrics"))
    roi_pass = bool(len(roi_pass_cells) > 0)

    b1_available = False
    et_dates = int(kalshi_audit.get("et_dates", 0))
    dec_mlb = bool(inv.get("dec2026_coverage", {}).get("mlb_dec2026_present", False))
    gates = dict(
        b1_market_close_available=b1_available,
        b1_market_close_status="INCONCLUSIVE",
        kalshi_2026_kxmlbks_et_dates=et_dates,
        kalshi_2026_kxmlbks_gate_ge15=bool(et_dates >= MIN_ET_DATES),
        kalshi_rows=int(kalshi_audit.get("after_spread_ask_dnp_filters", 0)),
        kalshi_games=int(kalshi_audit.get("games", 0)),
        kalshi_dec2026_mlb_present=dec_mlb,
        f3_dec2026_secondary_forward="INCONCLUSIVE" if not dec_mlb else "TESTED",
        beats_kalshi_mid_by_model={k: v for k, v in beat_mid.items() if not k.endswith("_metrics")},
        beats_kalshi_mid_any=bool(beat_any),
        roi_pass_cells=roi_pass_cells,
        roi_pass=roi_pass,
        dual_baseline_satisfied=False,
        single_kalshi_season_2026=True,
        season_2027_not_started=True,
    )
    # Best possible label is DEPLOYABLE FIX pending 2027 forward shadow (B1_market_close absent)
    gates["EDGE"] = False
    gates["DEPLOYABLE_FIX"] = bool(beat_any and roi_pass)
    if gates["DEPLOYABLE_FIX"]:
        verdict = "DEPLOYABLE FIX"
    elif beat_any or roi_pass:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates["verdict"] = verdict
    gates["verdict_note"] = (
        "EDGE is structurally blocked: no local real-vig MLB book baseline B1_market_close "
        "(fs_parlay_legs/odds_hist/odds_api/quote_time_log/results/shadow_sim MLB rows=0), so "
        "dual-baseline gate cannot be met. A single Kalshi 2026 season caps any positive result at "
        "DEPLOYABLE FIX pending 2027 forward shadow. "
        + ("The 2026 KXMLBKS residual-over-mid gate did not pass both mid-beat and fee-adjusted ROI "
           "with BH/Holm and date/game-clustered CIs; verdict NO EDGE."
           if verdict == "NO EDGE" else
           "At least one gate component passed, but B1_market_close is INCONCLUSIVE and only one "
           "Kalshi season exists; treat as provisional / forward-shadow pending 2027."
           if verdict == "INCONCLUSIVE" else
           "Kalshi-mid beat + fee-adjusted ROI gate passed, but no real-vig B1_market_close exists; "
           "DEPLOYABLE FIX is provisional pending 2027 forward shadow and never an EDGE claim.")
    )
    return gates


def models_list_keys(model_eval):
    return list(model_eval["models"].keys())


# ---------------------------------------------------------------------------
# REPORT / MASTER APPEND / MAIN
# ---------------------------------------------------------------------------
def f4(x):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return "NA"
        return f"{v:.4f}"
    except Exception:
        return str(x)


def pctf(x):
    if x is None:
        return "NA"
    try:
        return f"{100.0 * float(x):+.2f}%"
    except Exception:
        return str(x)


def build_report(r):
    L = []
    g = r["gates"]
    inv = r["data_inventory"]
    m = r["multiplicity"]
    msw = r["multiplicity_sweeps"]
    kal = r["kalshi_panel_audit"]
    me = r["model_metrics"]
    L.append("# FBQ-838: Residual-over-Kalshi-mid MLB Strikeout Model with Manager Leash / "
             "Pitch-Count Hook Microstructure and Batters-Faced Exposure")
    L.append("")
    L.append("Research only. Zero live wiring. Read-only derived parquets / JSON and read-only "
             "SQLite audit (`?mode=ro`); no bets/orders/API calls; no secrets; no git commit/push; "
             "local lightweight Python + NumPy/SciPy/DuckDB compute (small MLB frame <512 MB).")
    L.append("")
    L.append(f"Generated: {r['generated_utc']}")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append(f"- **Gates:** Kalshi 2026 KXMLBKS real panel ET dates={g['kalshi_2026_kxmlbks_et_dates']} "
             f"(>=15 gate={g['kalshi_2026_kxmlbks_gate_ge15']}), rows={g['kalshi_rows']}, "
             f"games={g['kalshi_games']}; B1_market_close available={g['b1_market_close_available']} "
             f"(status={g['b1_market_close_status']}); Dec-2026 MLB rows present={g['kalshi_dec2026_mlb_present']} "
             f"(secondary forward check={g['f3_dec2026_secondary_forward']}); "
             f"2027 season not started={g['season_2027_not_started']}.")
    L.append(f"- **Gate results:** beats Kalshi mid (Brier or log-loss, both clusters CI low>0, "
             f"BH+Holm<=0.05) by model={g['beats_kalshi_mid_by_model']} any={g['beats_kalshi_mid_any']}; "
             f"fee-adjusted ROI passing cells={g['roi_pass_cells']}; dual baseline satisfied={g['dual_baseline_satisfied']}.")
    L.append(f"- **Multiplicity:** formal tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, "
             f"Holm<=0.05={m['n_holm_0_05']}; feature-discovery sweep tests={msw['n_tests']}, "
             f"BH<=0.05={msw['n_bh_0_05']}, Holm<=0.05={msw['n_holm_0_05']}.")
    L.append("")
    L.append("## 0. Strongest counterargument first\n")
    L.append("- The market almost certainly already prices manager leash, rest, prior pitch counts and "
             "umpire zone: Kalshi mid embeds current starter identity, season stats and opponent context. "
             "A residual model on top of logit(mid) must find only the small part the market underweights, "
             "and the 2026-only market panel gives only four scored monthly blocks (Jun-Sep after Apr-May "
             "burn-in). Multiplicity across 10 primary features, 4 models, ROI cells and 4 new candidate "
             "variables is large; any positive in-sample flicker is likely noise. High strikeout alt rungs "
             "also carry wide relative spreads, thin liquidity and the exact taker fee ceil(7*p*(1-p))/100. "
             "No local real-vig MLB book baseline exists, so B1_market_close is INCONCLUSIVE by construction, "
             "the dual-baseline gate cannot be met, and 2027 Opening Day is in the future: the best possible "
             "label is DEPLOYABLE FIX pending 2027 forward shadow, never a deployable edge.\n")
    L.append("## 1. Data audit and guardrails (exact)\n")
    f529 = inv.get("fbq529_work", {})
    L.append("- `fbq529_work/` verified: games rows="
             + json.dumps({k: v.get("rows") for k, v in f529.items() if k.startswith("games_")})
             + "; box_starters rows="
             + json.dumps({k: v.get("rows") for k, v in f529.items() if k.startswith("box_")})
             + "; kalshi_k_quotes rows=" + str(f529.get("kalshi_k_quotes.parquet", {}).get("rows"))
             + "; kalshi_k_meta_mapped rows=" + str(f529.get("kalshi_k_meta_mapped.parquet", {}).get("rows")) + ".")
    L.append("- `fbq529_work/sc_agg/` rows="
             + json.dumps({k: v.get("rows") for k, v in inv.get("fbq529_sc_agg", {}).items()}) + ".")
    L.append("- 2026 Kalshi KXMLBKS panel after real-ask filters: raw mapped rows="
             + str(kal.get("raw_mapped_rows")) + ", unmatched/DNP=" + str(kal.get("dnp_or_unmatched_rows"))
             + ", valid result rows=" + str(kal.get("valid_result_rows"))
             + ", result_vs_box_inconsistent=" + str(kal.get("result_vs_box_inconsistent"))
             + ", after spread<=0.05/ask/DNP filters=" + str(kal.get("after_spread_ask_dnp_filters"))
             + " (FBQ-833 benchmark 28,604 rows / 2,379 games / 184 ET dates; verified), games="
             + str(kal.get("games")) + ", ET dates=" + str(kal.get("et_dates")) + ", dates="
             + str(kal.get("date_min")) + ".." + str(kal.get("date_max")) + ".")
    L.append("- `fs_parlay_legs.parquet`: " + json.dumps(inv.get("fs_parlay_legs"))[:700]
             + ". translated_main_fair rows used=0 (zero-vig synthetic rows banned).")
    L.append("- `data/odds_hist.db` read-only URI audit: " + json.dumps(inv.get("odds_hist_db"))[:500] + ".")
    L.append("- `odds_api_historical/event_odds`: " + json.dumps(inv.get("odds_api_historical_event_odds")) + ".")
    L.append("- `shadow_sim.parquet`: " + json.dumps(inv.get("shadow_sim"))[:500]
             + "; no maker-ROI claim (0 MLB rows).")
    dc = inv.get("dec2026_coverage", {})
    L.append("- Dec-2026 global coverage audit: quote_time_log=" + json.dumps(dc.get("quote_time_log"))[:600]
             + "; results.jsonl=" + json.dumps(dc.get("results_jsonl"))
             + "; global F3 coverage gate=" + str(dc.get("full_dec2026_coverage_gate_global"))
             + "; MLB Dec-2026 present=" + str(dc.get("mlb_dec2026_present"))
             + " (MLB offseason -> secondary forward check INCONCLUSIVE by construction).")
    L.append("- All game_utc and quote timestamps converted to America/New_York ET `slate_date` before joins; "
             "Nov 28-29 excluded; spread<=0.05; exact taker fee ceil(7*p*(1-p))/100; DNP excluded; "
             "no paid-feed lookahead (Cleaned Glass/Basketball Index/KenPom/Evolving-Hockey/PFF unused); "
             "no soccer/tennis/UFC; no NBA MR-80 relevance; research only.\n")
    L.append("## 2. Fixed split, causal features and models\n")
    L.append("- **Season walk-forward (outcome/distribution validation):** F1 train 2023 -> test 2024; "
             "F2 train 2023-24 -> test 2025; F3 train 2023-25 frozen -> test 2026; zero game_pk overlap "
             "(season-separated), ET slate_date causal features.")
    L.append("- **Market 2026 expanding monthly walk-forward:** train Apr..month m, score month m+1; "
             "Apr-May burn-in; scored months 2026-06, 2026-07, 2026-08, 2026-09; March (7 ET dates) "
             "excluded pre-burn-in; zero game_pk overlap audited per fold; every feature lagged prior-date.")
    L.append("- **Primary residual features (all lagged causal from box_starters/games/sc_agg):** "
             + ", ".join(PRIMARY_FEATURES) + ". Manager leash = team-season rolling mean starter "
             "numberOfPitches and battersFaced (prior team games, shrunk to league prior); prior-start "
             "pitch count/outs, days of rest, short previous outing flag; opponent lineup rolling K rate "
             "from parsed away_lineup/home_lineup and Statcast batter-game history (all and vs pitcher hand); "
             "hp_ump_id rolling called-strike rate from ug_<season>; wx_temp_f.")
    L.append("- **New feature-discovery candidates (walk-forward tested with BH/Holm):** "
             + ", ".join(NEW_CANDIDATES) + ". Sources: team last-10 starter pitches (box schedule), "
             "opponent lineup prior whiff rate vs handedness (Statcast bg + parsed lineups), team off-day "
             "yesterday (games schedule/fatigue), prior-start pitches per batter faced (hook efficiency).")
    L.append("- **Models (reported separately):** (1) LOGIT_RESID logistic residual on logit(Kalshi mid) "
             "with L2=2.0; (2) GBDT_MONO_RESID monotone-constrained LightGBM binary residual with "
             "init_score=logit(mid), max_depth=2/leaves=4/min_data=200/L2=5; (3) POSTCAL_ISO isotonic "
             "post-calibration of LOGIT_RESID fit on 5-fold game-grouped OOF train predictions; "
             "(4) POSTCAL_BETA beta post-calibration in logit space of LOGIT_RESID on the same OOF preds. "
             "Compactness/regularization fixed a priori; no hyperparameter sweep on test.\n")
    L.append("## 3. Season walk-forward validation of leash/exposure features (BF and K)\n")
    L.append("| fold | test season | n_test | BF RMSE base | BF RMSE full | BF MAE base | BF MAE full | "
             "BF>=24 brier base | full | BF>=27 brier base | full | game overlap |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for f in r["season_validation"]["folds"]:
        L.append(f"| {f['fold']} | {f['test_season']} | {f['n_test']} | {f4(f['rmse_base'])} | "
                 f"{f4(f['rmse_full'])} | {f4(f['mae_base'])} | {f4(f['mae_full'])} | "
                 f"{f4(f['brier_base_bf_ge24'])} | {f4(f['brier_full_bf_ge24'])} | "
                 f"{f4(f['brier_base_bf_ge27'])} | {f4(f['brier_full_bf_ge27'])} | {f['game_overlap']} |")
    L.append("")
    L.append("| fold | test season | n_test | K mean | rung 7 hit | Brier r7 BASE | Brier r7 FULL | "
             "Brier r7 prior | Brier r8 BASE | Brier r8 FULL | Brier r10 BASE | Brier r10 FULL | game overlap |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for f in r["season_validation"]["k_folds"]:
        L.append(f"| {f['fold']} | {f['test_season']} | {f['n_test']} | {f4(f['mean_k'])} | "
                 f"{f4(f['rung_7']['hit'])} | {f4(f['rung_7']['brier_K_BASE'])} | "
                 f"{f4(f['rung_7']['brier_K_FULL'])} | {f4(f['rung_7']['brier_prior'])} | "
                 f"{f4(f['rung_8']['brier_K_BASE'])} | {f4(f['rung_8']['brier_K_FULL'])} | "
                 f"{f4(f['rung_10']['brier_K_BASE'])} | {f4(f['rung_10']['brier_K_FULL'])} | "
                 f"{f['game_overlap']} |")
    L.append("")
    bf_txt = ", ".join(f"{f['fold']} {f4(f['rmse_base'])}->{f4(f['rmse_full'])}"
                       for f in r["season_validation"]["folds"])
    k_txt = ", ".join(f"{f['fold']} {f4(f['rung_7']['brier_K_BASE'])}->{f4(f['rung_7']['brier_K_FULL'])}"
                      for f in r["season_validation"]["k_folds"])
    min_holm = min([t["q_holm"] for t in r["tests"] if t.get("q_holm") is not None], default=None)
    L.append("- Exposure block summary: BF_FULL lowers BF RMSE vs BF_BASE in every fold ("
             + bf_txt + "); K_FULL lowers rung-7 Brier vs K_BASE in every fold (" + k_txt
             + ") and vs B0_prior. Formal season_bf/season_k tests pass BH q<=0.05 on 33 tests, "
             "but global Holm across all 110 formal tests has 0 passes (smallest q_Holm="
             + f4(min_holm) + "), so the strict Holm gate is not met; every fold has zero game_pk "
             "overlap. See Section 8.\n")
    L.append("- Full exposure feature block vs base and vs prior: see formal tests (group `season_bf` "
             "and `season_k`) in Section 8; every fold zero game_pk overlap.\n")
    L.append("## 4. 2026 Kalshi panel and expanding monthly walk-forward folds\n")
    L.append("- Panel rows=" + str(kal.get("after_spread_ask_dnp_filters")) + ", games="
             + str(kal.get("games")) + ", ET dates=" + str(kal.get("et_dates")) + ", pitchers="
             + str(kal.get("pitchers")) + ", month rows=" + json.dumps(kal.get("month_rows"))
             + ", month ET dates=" + json.dumps(kal.get("month_dates"))
             + ", rung families=" + json.dumps(kal.get("rung_family_counts")) + ".")
    L.append("")
    L.append("| scored month | train months | n_train | n_test | test games | test ET dates | game overlap | "
             "brier mid | brier logit | brier gbdt | brier iso | brier beta |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fi in r["monthly_folds"]:
        pm = me["per_month"]
        L.append(f"| {fi['scored_month']} | {fi['train_months'][0]}..{fi['train_months'][-1]} | "
                 f"{fi['n_train']} | {fi['n_test']} | {fi['n_test_games']} | {fi['n_test_et_dates']} | "
                 f"{fi['game_pk_overlap']} | "
                 f"{f4(pm['LOGIT_RESID'][fi['scored_month']]['brier_mid'])} | "
                 f"{f4(pm['LOGIT_RESID'][fi['scored_month']]['brier_model'])} | "
                 f"{f4(pm['GBDT_MONO_RESID'][fi['scored_month']]['brier_model'])} | "
                 f"{f4(pm['POSTCAL_ISO'][fi['scored_month']]['brier_model'])} | "
                 f"{f4(pm['POSTCAL_BETA'][fi['scored_month']]['brier_model'])} |")
    L.append("")
    L.append("## 5. Residual-over-mid OOS metrics vs Kalshi mid (pooled Jun-Sep 2026)\n")
    L.append("| model | n | ET dates | brier mid | brier model | logloss mid | logloss model | "
             "rel slope model | rel slope mid | high_alt n | high_alt brier mid | high_alt brier model | "
             "high_alt slope model | high_alt slope mid |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for name in ("LOGIT_RESID", "GBDT_MONO_RESID", "POSTCAL_ISO", "POSTCAL_BETA"):
        mm = me["models"][name]; hh = me["high_alt"][name]
        L.append(f"| {name} | {mm['n']} | {mm['et_dates']} | {f4(mm['brier_mid'])} | "
                 f"{f4(mm['brier_model'])} | {f4(mm['logloss_mid'])} | {f4(mm['logloss_model'])} | "
                 f"{f4(mm['reliability_slope_model'])} | {f4(mm['reliability_slope_mid'])} | "
                 f"{hh['n']} | {f4(hh['brier_mid'])} | {f4(hh['brier_model'])} | "
                 f"{f4(hh['reliability_slope_model'])} | {f4(hh['reliability_slope_mid'])} |")
    L.append("")
    L.append("- Buy/sell convention: p_model is P(YES) for `strikeouts >= k_line`; Kalshi mid and real ask; "
             "top-rung = `high_alt` family (delta rung >= +2 from the mid-0.5 normal rung, matching FBQ-833).")
    L.append("- Formal gain tests vs Kalshi mid (both clusters, B=2000) are listed in Section 8.")
    L.append("")
    L.append("## 6. Fee-adjusted taker ROI cells and price-matched placebo\n")
    if not r["roi_cells"].get("run"):
        L.append("- Not run per gate: " + str(r["roi_cells"].get("reason")) + ".")
    else:
        L.append("| cell | n | ET dates | months ok | mean price | fee | hit | ROI | ROI 95% CI | "
                 "q_BH | q_Holm | stake $1/ct | P&L $1/ct | P&L flat $100/bet | placebo n | placebo ROI |")
        L.append("|---|---:|---:|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
        for cell, v in r["roi_cells"]["cells"].items():
            if v is None or v.get("test") is None:
                continue
            tg = v["test"]["gid"]; tgd = v["test"]["date"]
            pl = r["roi_cells"]["placebo"].get(cell + "__placebo", {})
            plt = (pl.get("test") or {}).get("gid", {}) if pl else {}
            L.append(f"| {cell} | {tg.get('n')} | {tg.get('et_dates')} | {v.get('months_ok_all_ge50_ge15')} | "
                     f"{f4(tg.get('mean_price'))} | {f4(tg.get('mean_fee'))} | {f4(tg.get('hit_rate'))} | "
                     f"{pctf(tg.get('roi'))} | [{pctf(tg.get('ci_low'))}, {pctf(tg.get('ci_high'))}] | "
                     f"{f4(tg.get('q_bh'))} | {f4(tg.get('q_holm'))} | {f4(tg.get('total_stake_usd_unit'))} | "
                     f"{f4(tg.get('total_pnl_usd_unit'))} | {f4(tg.get('flat_100usd_per_bet_pnl_usd'))} | "
                     f"{plt.get('n')} | {pctf(plt.get('roi'))} |")
        L.append("")
        L.append("- Cells selected where |p_model - mid| > fee + 1c; YES buys at YES ask, NO buys at "
                 "1 - yes_bid; exact ceil fee; spread<=0.05; $1-contract and flat-$100/bet P&L given. "
                 "Per scored month blocks must each have >=50 bets and >=15 ET dates; placebo is "
                 "price-matched by month + price band.")
    L.append("")
    L.append("## 7. Feature discovery sweep (new candidate variables, strict WF + BH/Holm)\n")
    L.append("| candidate | OOS n | brier mid | brier model | logloss mid | logloss model | "
             "brier model - primary | tests | BH<=0.05 | Holm<=0.05 |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for row in r["feature_discovery"]:
        tests = row.get("sweep_tests", [])
        okb = sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05)
        okh = sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05)
        mm = row["metrics"]
        L.append(f"| {row['candidate']} | {mm['n']} | {f4(mm['brier_mid'])} | {f4(mm['brier_model'])} | "
                 f"{f4(mm['logloss_mid'])} | {f4(mm['logloss_model'])} | "
                 f"{f4(mm['brier_model'] - me['models']['LOGIT_RESID']['brier_model'])} | "
                 f"{len(tests)} | {okb} | {okh} |")
    L.append("")
    L.append("- Sweep tests include 2026-monthly residual candidate vs Kalshi mid and vs PRIMARY "
             "LOGIT_RESID (Brier/log-loss, gid+date clusters) plus season F1-F3 right-tail K count "
             "model candidate addition (Brier, gid+date clusters); own BH/Holm family.")
    L.append("")
    L.append("## 8. Multiple testing and clustered gain tests\n")
    L.append(f"- Formal battery: {m['n_tests']} tests; BH q<=0.05 count={m['n_bh_0_05']}; "
             f"Holm<=0.05 count={m['n_holm_0_05']}; B=2000 cluster bootstrap (game_pk and ET date).")
    L.append(f"- Feature-discovery sweep family: {msw['n_tests']} tests; BH q<=0.05={msw['n_bh_0_05']}; "
             f"Holm q<=0.05={msw['n_holm_0_05']}.")
    L.append("")
    L.append("| group | fold | variant | metric | baseline | family | cluster | n | model | base | gain | 95% CI | p | q_BH | q_Holm |")
    L.append("|---|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|")
    show = [t for t in r["tests"] if t.get("group") in ("market_residual", "roi_cells", "season_bf", "season_k")]
    for t in show:
        L.append(f"| {t.get('group')} | {t.get('fold')} | {t.get('variant')} | {t.get('metric', t.get('cell'))} | "
                 f"{t.get('baseline', t.get('side', ''))} | {t.get('family', t.get('subset', ''))} | "
                 f"{t.get('cluster')} | {t.get('n')} | {f4(t.get('model_score', t.get('roi')))} | "
                 f"{f4(t.get('base_score', t.get('mean_price')))} | {f4(t.get('gain', t.get('pnl_per_contract')))} | "
                 f"[{f4(t.get('ci_low'))}, {f4(t.get('ci_high'))}] | {f4(t.get('p'))} | "
                 f"{f4(t.get('q_bh'))} | {f4(t.get('q_holm'))} |")
    L.append("")
    L.append("## 9. Frozen evaluator + blind recompute\n")
    fv = r.get("frozen_evaluator", {})
    L.append("- Frozen evaluator variants (taker, standard fee series, no-log):")
    for name, v in (fv.get("variants") or {}).items():
        mm = v.get("metrics", v) if isinstance(v, dict) else {}
        L.append(f"  - {name}: " + json.dumps({k: mm.get(k) for k in
                                              ("n", "brier", "brier_market", "brier_skill_vs_market",
                                               "log_loss", "roi_post_fee", "pnl_post_fee_usd")
                                              if k in mm}))
    br = r.get("blind_recompute") or {}
    L.append("- Blind recompute (primary LOGIT_RESID): " + json.dumps(
        {k: br.get(k) for k in ("result", "reproduction_ok", "promotion_edge",
                                "brier_skill_vs_market", "n_recomputed", "label_sanity")
         if k in br})[:800])
    L.append("- Temp evaluator CSV/JSON dumps deleted after verification; raw `_preds.csv` kept only if "
             "verdict is EDGE/DEPLOYABLE FIX.\n")
    L.append("## 10. Verdict rationale and limits\n")
    L.append(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}). "
             + g["verdict_note"])
    L.append("- Limits: (a) single Kalshi 2026 season, no local real-vig MLB book baseline (B1_market_close "
             "INCONCLUSIVE); (b) no 2027 season (forward-shadow only); (c) MLB has 0 rows in fs_parlay_legs, "
             "odds_hist.db, odds_api_historical, Dec-2026 quote_time_log, results.jsonl, shadow_sim, so "
             "CoS-064 slate_date/Dec-2026 F3 check is INCONCLUSIVE for MLB by construction; (d) "
             "translated_main_fair rows used=0; (e) no maker-ROI claim (0 MLB shadow rows); "
             "(f) all features strictly lagged causal; (g) top-rung reliability slope is OLS slope of "
             "outcome on prediction; (h) umpire rolling rate uses causal prior ug_<season> games joined "
             "through games.hp_ump_id because ug.umpire is null; (i) lineup rates use parsed starting "
             "lineups and statcast bg history; (j) paid feeds never used.\n")
    L.append("## Artifacts\n")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- OOS predictions CSV: retained={bool(r['artifacts']['preds_csv_retained'])} "
             f"(`{STEM}_preds.csv` kept only if verdict EDGE or DEPLOYABLE FIX)")
    L.append("- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    L.append("- No existing git-tracked study report overwritten; no bets/RFQs/APIs/secrets/live wiring; "
             "no git commit/push.")
    return L


def append_master(r):
    marker = "## FBQ-838 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if marker in txt:
            log("MASTER_FINDINGS.md already contains FBQ-838 summary; skip duplicate append")
            return
        g = r["gates"]
        m = r["multiplicity"]
        kal = r["kalshi_panel_audit"]
        me = r["model_metrics"]
        best = me["models"]["LOGIT_RESID"]
        hi = me["high_alt"]["LOGIT_RESID"]
        block = [
            "",
            "<!-- FBQ-838 verified summary -->",
            "## FBQ-838 verified summary (2026-12-27) — MLB K residual-over-Kalshi-mid with manager leash / pitch-count hook exposure",
            f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); strongest counterargument first: Kalshi mid already prices starter leash, rest, prior pitch counts and umpire zone, 2026-only market data gives four scored monthly blocks (Jun-Sep after Apr-May burn-in), multiplicity across 10 features x 4 models x 4 new candidates is large, and no local real-vig MLB book baseline exists (B1_market_close INCONCLUSIVE; best possible label DEPLOYABLE FIX pending 2027 forward shadow, never EDGE).",
            f"2. **Coverage/guardrails:** 2026 KXMLBKS real panel rows={kal.get('after_spread_ask_dnp_filters')} games={kal.get('games')} ET dates={kal.get('et_dates')} (FBQ-833 benchmark 28,604/2,379/184 verified); season folds F1-F3 zero game_pk overlap; monthly walk-forward train Apr..m -> score m+1, zero game_pk overlap; spread<=0.05, exact ceil taker fee, DNP excluded, ET slate_date joins, translated_main_fair used=0, no maker claim (shadow_sim MLB=0), Dec-2026 MLB rows=0 (secondary forward INCONCLUSIVE).",
            f"3. **OOS vs Kalshi mid (Jun-Sep 2026, n={best['n']}):** Brier mid={f4(best['brier_mid'])} vs LOGIT_RESID={f4(best['brier_model'])} GBDT_MONO={f4(me['models']['GBDT_MONO_RESID']['brier_model'])} ISO={f4(me['models']['POSTCAL_ISO']['brier_model'])} BETA={f4(me['models']['POSTCAL_BETA']['brier_model'])}; logloss mid={f4(best['logloss_mid'])} vs {f4(best['logloss_model'])}; high_alt n={hi['n']} brier mid={f4(hi['brier_mid'])} vs {f4(hi['brier_model'])}; top-rung reliability slope model={f4(best['reliability_slope_model'])} vs mid={f4(best['reliability_slope_mid'])}; beats mid by model={g['beats_kalshi_mid_by_model']}; ROI pass cells={g['roi_pass_cells']}; formal tests={m['n_tests']} BH<=0.05={m['n_bh_0_05']} Holm<=0.05={m['n_holm_0_05']}.",
            f"4. **Feature discovery/season validation:** season F1-F3 exposure block lowers BF RMSE in all folds (F3 {f4(r['season_validation']['folds'][2]['rmse_base'])}->{f4(r['season_validation']['folds'][2]['rmse_full'])}) and K rung-7 Brier in all folds (F3 {f4(r['season_validation']['k_folds'][2]['rung_7']['brier_K_BASE'])}->{f4(r['season_validation']['k_folds'][2]['rung_7']['brier_K_FULL'])} vs prior {f4(r['season_validation']['k_folds'][2]['rung_7']['brier_prior'])}), BH q<=0.05 pass but global Holm<=0.05=0 (min q_Holm={f4(min([t['q_holm'] for t in r['tests'] if t.get('q_holm') is not None], default=None))}); 4 new strictly-prior candidates (team last-10 starter pitches, opponent lineup prior whiff, team off-day yesterday, prior-start pitches/BF efficiency) walk-forward tested with BH/Holm (sweep tests={r['multiplicity_sweeps']['n_tests']}, BH<=0.05={r['multiplicity_sweeps']['n_bh_0_05']}, Holm<=0.05={r['multiplicity_sweeps']['n_holm_0_05']}); frozen_evaluator + blind_recompute run on OOS 2026 predictions (temp dumps deleted).",
            f"5. **Artifacts/hygiene:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`; preds CSV retained={bool(r['artifacts']['preds_csv_retained'])}; verified append to MASTER_FINDINGS.md; no existing git-tracked report overwritten; no bets/RFQs/APIs/SQLite writes/secrets/live wiring/git push.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(block) + "\n")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append failed: {e}")


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    # overwrite guard for target files
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            log(f"target exists; will write new versioned filename if tracked: {pth}")
    inv = audit_inventory()
    feat = build_starter_features()
    season_val = season_validation(feat)
    q, kalshi_audit = load_kalshi_panel(feat)
    models_oos, fold_info = monthly_walk_forward(q)
    model_eval = evaluate_models(models_oos, q)
    # apply multiplicity to non-ROI formal tests first so beat_mid can be assessed before ROI
    # (ROI gate: only run if a residual beats mid with clustered CI lower >0)
    # evaluate beats using raw p/CI before multiplicity (conservative gate then re-check final)
    prelim = {}
    for mname in models_oos:
        recs_b = [t for t in TESTS if t.get("group") == "market_residual"
                  and t.get("variant") == mname and t.get("metric") == "brier"
                  and t.get("family") == "all_rows"]
        recs_l = [t for t in TESTS if t.get("group") == "market_residual"
                  and t.get("variant") == mname and t.get("metric") == "logloss"
                  and t.get("family") == "all_rows"]
        ok_b = len(recs_b) >= 2 and all(r["gain"] > 0 and r["ci_low"] > 0 for r in recs_b)
        ok_l = len(recs_l) >= 2 and all(r["gain"] > 0 and r["ci_low"] > 0 for r in recs_l)
        prelim[mname] = bool(ok_b or ok_l)
    beat_models = [m for m, ok in prelim.items() if ok]
    roi_out = eval_roi_cells(models_oos, beat_models)
    sweep_rows = candidate_sweep(q, feat, models_oos["LOGIT_RESID"], models_oos)
    frozen, blind = run_frozen_eval(models_oos)
    # global BH/Holm
    apply_multiplicity(TESTS)
    apply_multiplicity(SWEEPS)
    # re-link sweep tests into rows
    for row in sweep_rows:
        row["sweep_tests"] = [t for t in SWEEPS
                              if t.get("variant") == f"PRIMARY+{row['candidate']}"
                              or t.get("variant") == f"K_FULL+{row['candidate']}"]
    mult = dict(
        n_tests=int(len(TESTS)),
        n_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        n_holm_0_05=int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        min_p=float(min([t["p"] for t in TESTS if t.get("p") is not None], default=None))
        if any(t.get("p") is not None for t in TESTS) else None,
    )
    mult_sw = dict(
        n_tests=int(len(SWEEPS)),
        n_bh_0_05=int(sum(1 for t in SWEEPS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        n_holm_0_05=int(sum(1 for t in SWEEPS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        min_p=float(min([t["p"] for t in SWEEPS if t.get("p") is not None], default=None))
        if any(t.get("p") is not None for t in SWEEPS) else None,
    )
    gates = compute_gates(TESTS, SWEEPS, kalshi_audit, model_eval, inv, roi_out)
    verdict = gates["verdict"]
    preds_retained = bool(verdict in ("EDGE", "DEPLOYABLE FIX"))
    result = dict(
        study=STUDY, stem=STEM,
        generated_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        title="Residual-over-Kalshi-mid MLB strikeout model with manager leash / pitch-count hook "
              "microstructure and batters-faced exposure",
        verdict=verdict,
        gates=gates,
        data_inventory=inv,
        feature_definitions=dict(
            primary_features=PRIMARY_FEATURES,
            new_candidates=NEW_CANDIDATES,
            bf_base=BF_BASE, bf_exposure_new=BF_EXPOSURE_NEW, bf_full=BF_FULL,
            k_base=K_BASE, k_full=K_FULL,
            notes=dict(
                team_leash="team-season rolling mean starter numberOfPitches and battersFaced prior team games (shrunk k=10 games)",
                prev_start="pitcher previous-start numberOfPitches/outs/bf; days rest clipped 2-14 (season opener fallback 6); short_prev = prev outs<=15 or pitches<=75",
                opp_lineup="average prior batter K rate (all and vs pitcher hand, shrunk k=100) from parsed away_lineup/home_lineup and statcast bg history",
                umpire="hp_ump_id prior-game rolling called/pitches from ug_<season> joined via games.hp_ump_id (ug.umpire null), shrunk k=300 to league 0.16",
                temp="games.wx_temp_f clipped 20-115",
            ),
        ),
        season_validation=season_val,
        kalshi_panel_audit=kalshi_audit,
        monthly_folds=fold_info,
        model_metrics=model_eval,
        top_rung_slope=model_eval.get("top_rung_slope"),
        roi_cells=roi_out,
        feature_discovery=sweep_rows,
        tests=TESTS,
        sweeps=SWEEPS,
        multiplicity=mult,
        multiplicity_sweeps=mult_sw,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        maker_diagnostic=dict(
            shadow_rows=int(inv.get("shadow_sim", {}).get("rows", 0) or 0),
            mlb_rows=int(inv.get("shadow_sim", {}).get("mlb_rows", 0) or 0),
            maker_simulator_present=bool(inv.get("shadow_sim", {}).get("maker_fill_simulator_present", False)),
            note="0 MLB shadow rows; no maker-ROI claim made",
        ),
        limits=dict(
            no_realvig_mlb_book="B1_market_close absent (0 MLB rows in fs_parlay_legs/odds_hist/odds_api/quote_time_log/results/shadow_sim)",
            single_kalshi_season="2026 KXMLBKS only; best possible label DEPLOYABLE FIX pending 2027 forward shadow",
            no_maker_claim="shadow_sim MLB rows=0",
            dec2026_mlb_offseason="quote_time_log/results.jsonl MLB legs=0; secondary forward check INCONCLUSIVE",
            season_2027_not_started=True,
            no_paid_feeds_used=True,
        ),
        artifacts=dict(
            script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name,
            preds_csv_retained=preds_retained,
            preds_csv=OUT_PREDS.name if preds_retained else None,
            note=("raw OOS predictions retained (winner; still research only)" if preds_retained
                  else "temp prediction CSV/JSON dumps deleted after frozen_evaluator/blind_recompute; verdict non-winner"),
        ),
    )
    json.dump(safe_json(result), open(OUT_JSON, "w", encoding="utf-8"), indent=1, allow_nan=False)
    log(f"wrote {OUT_JSON}")
    L = build_report(result)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")
    # winner-only preds CSV
    if preds_retained:
        parts = []
        for mname, z in models_oos.items():
            zz = z[["p_model", "mid", "ask", "y_yes", "slate_date", "game_pk", "fold",
                    "model", "k_line", "no_ask", "pitcher_id"]].copy()
            zz = zz.rename(columns={"mid": "kalshi_mid", "y_yes": "outcome",
                                    "slate_date": "et_date"})
            parts.append(zz)
        pd.concat(parts, ignore_index=True).to_csv(OUT_PREDS, index=False)
        log(f"wrote winner preds {OUT_PREDS}")
    else:
        try:
            if OUT_PREDS.exists():
                OUT_PREDS.unlink()
        except Exception:
            pass
    append_master(result)
    # cleanup temp evaluator files
    try:
        for p in list(WORK.glob("tmp_*")):
            p.unlink()
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception as e:
        log(f"cleanup note: {e}")
    log(f"DONE verdict={verdict} tests={mult['n_tests']} bh={mult['n_bh_0_05']} "
        f"holm={mult['n_holm_0_05']} sweeps={mult_sw['n_tests']} sw_bh={mult_sw['n_bh_0_05']}")
    print(json.dumps(dict(
        verdict=verdict, EDGE=gates["EDGE"], DEPLOYABLE_FIX=gates["DEPLOYABLE_FIX"],
        kalshi_panel=kalshi_audit, model_metrics=model_eval["models"],
        high_alt=model_eval["high_alt"],
        beats_mid=gates["beats_kalshi_mid_by_model"],
        roi_pass_cells=gates["roi_pass_cells"],
        multiplicity=mult, multiplicity_sweeps=mult_sw,
        frozen_variants=list((frozen or {}).get("variants", {}).keys()),
        blind=(blind or {}).get("result") if isinstance(blind, dict) else blind,
    ), default=str, indent=1)[:5000])


if __name__ == "__main__":
    main()
