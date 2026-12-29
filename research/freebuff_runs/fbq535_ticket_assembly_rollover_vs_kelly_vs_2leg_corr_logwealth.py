#!/usr/bin/env python3
"""FBQ-535: Ticket-Assembly Breakthrough: Exact $10->$1M Log-Wealth Frontier
Comparing Singles, Zero-RFQ Sequential Rollovers & 2-3 Leg Positive-Corr Stacks.

Research only. 0 live wiring. Read-only derived parquet/JSON + read-only SQLite
(`data/odds_hist.db?mode=ro` audit only). All new files stay inside
research/freebuff_runs/. Exact Kalshi ceil taker fees, H29 RFQ cut surface,
discrete-dollar integer integer contract rounding, B=2000 gid & ET-date cluster
bootstrap, BH/Holm multiplicity, maker_fill_simulator.py fill-conditional sim on
fbq404_work/shadow_sim.parquet (diagnostic only, 10 ET dates < 15).

Guardrails (CoS-064):
  1. Zero `translated_main_fair` rows in any claim (real-vig consensus_main /
     book_contract / book_game_contract or real Dec-2026 Kalshi asks only).
  2. ET slate_date joins (UTC->America/New_York), Nov 28-29 excluded, full 15+
     ET date quote_time_log + results.jsonl Dec-2026 F3 coverage gate.
  3. ANY maker ROI claim uses fbq404_work/shadow_sim.parquet via
     maker_fill_simulator.py strict min ask <= L pre-tip fill rule.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq535_ticket_assembly_rollover_vs_kelly_vs_2leg_corr_logwealth"
SCRIPT = Path(__file__).resolve()
REPORT = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq535_work"

SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
ODDS_DB = ROOT / "data/odds_hist.db"
H29_JSON = HERE / "slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json"

ET = ZoneInfo("America/New_York")
SEED = 5352026
B = 2000
SPREAD_MAX = 0.05
TAKER_RATE = 0.07
MIN_ET_DATES = 15
NOV_EXCL = {"2026-11-28", "2026-11-29"}
BANDS = {"35_65": (0.35, 0.65), "80_89": (0.80, 0.89)}
BANKROLLS = [10.0, 25.0, 100.0, 1000.0]
FOLDS = [("F1", ["2023-24"], "2024-25"),
         ("F2", ["2023-24", "2024-25"], "2025-26")]
KELLYS = [0.25, 0.5, 1.0]
ROLL_K = [2, 3, 4]
STACK_K = [2, 3]
TAU = 0.0

LOG_LINES = []
T0 = time.time()


def log(msg):
    line = f"[FBQ-535 {time.time() - T0:7.1f}s] {msg}"
    LOG_LINES.append(line)
    print(line, flush=True)


def fmt(x, nd=6):
    try:
        if x is None:
            return None
        if isinstance(x, (bool, np.bool_)):
            return bool(x)
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return x


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if np.isfinite(v) else None
    if o is pd.NA:
        return None
    return o


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ms = load_mod("maker_sim_fbq535", MAKER_SIM)


# ---------------------------------------------------------------------------
# Numeric / fee / bootstrap / multiplicity helpers
# ---------------------------------------------------------------------------
def clip_p(p, eps=1e-3):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35.0, 35.0)))


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def taker_fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_two(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def cluster_boot_mean(values, clusters, B=B, seed=SEED):
    v = np.asarray(values, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    if len(v) == 0:
        return dict(point=None, ci=[None, None], p_two=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(cl.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(point=float(v.mean()), ci=[None, None], p_two=1.0,
                    n=int(len(v)), n_clusters=int(C))
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        draws[s:s + m] = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return dict(point=float(v.mean()), ci=_ci(draws), p_two=_p_two(draws),
                n=int(len(v)), n_clusters=int(C))


def cluster_boot_ratio(profit, cost, clusters, B=B, seed=SEED):
    p = np.asarray(profit, dtype=float)
    c = np.asarray(cost, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(p) & np.isfinite(c) & (c > 0)
    p, c, cl = p[ok], c[ok], cl[ok]
    if len(p) == 0 or c.sum() <= 0:
        return dict(point=None, ci=[None, None], p_two=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(cl.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(point=float(p.sum() / c.sum()), ci=[None, None], p_two=1.0,
                    n=int(len(p)), n_clusters=int(C))
    sp = np.bincount(codes, weights=p, minlength=C)
    sc = np.bincount(codes, weights=c, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            draws[s:s + m] = np.where(cb > 0, pb / cb, np.nan)
    return dict(point=float(p.sum() / c.sum()), ci=_ci(draws), p_two=_p_two(draws),
                n=int(len(p)), n_clusters=int(C))


def brier_ll(y, p):
    y = np.asarray(y, float)
    pc = clip_p(p, 0.01)
    brier = (pc - y) ** 2
    ll = -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))
    return brier, ll


TESTS = []


def add_test(part, family, arm, cluster, metric, point, ci, p_two, n, extra=None):
    rec = dict(extra or {})
    rec.update(dict(
        id=f"{part}|{family}|{arm}|{cluster}|{metric}",
        part=part, family=family, arm=arm, cluster=cluster, metric=metric,
        n=int(n) if n is not None else 0, point=fmt(point, 6),
        ci_low=fmt(ci[0], 6) if ci and ci[0] is not None else None,
        ci_high=fmt(ci[1], 6) if ci and ci[1] is not None else None,
        p_two=fmt(p_two, 8) if p_two is not None else None,
        bh_q=None, holm_p=None,
    ))
    TESTS.append(rec)
    return rec


def apply_multiplicity():
    if not TESTS:
        return
    p = np.array([float(t["p_two"]) if t.get("p_two") is not None else 1.0 for t in TESTS])
    bh = ms.bh_adjust(p)
    ho = ms.holm_adjust(p)
    for t, q, h in zip(TESTS, bh, ho):
        t["bh_q"] = fmt(q, 8)
        t["holm_p"] = fmt(h, 8)


# ---------------------------------------------------------------------------
# H29 RFQ cut surface
# ---------------------------------------------------------------------------
_H29_CACHE = None


def load_h29():
    global _H29_CACHE
    if _H29_CACHE is not None:
        return _H29_CACHE
    out = dict(sub25_median=1.0854387746785377,
               sub25_ci=[1.0276006182198216, 1.178777369890392],
               H_M2=None, H_M1=None, strata={})
    try:
        j = json.loads(H29_JSON.read_text())
        out["h29_sanity"] = j.get("h29_sanity", {})
        models = j.get("h29_models", {})
        if "H_M2" in models:
            out["H_M2"] = [float(x) for x in models["H_M2"]["coef"]]
            out["H_M2_names"] = models["H_M2"].get("names", [])
        if "H_M1" in models:
            out["H_M1"] = [float(x) for x in models["H_M1"]["coef"]]
        strata = j.get("h29_strata", {})
        if "<25x" in strata:
            s = strata["<25x"]
            if s.get("cut", {}).get("median") is not None:
                out["sub25_median"] = float(s["cut"]["median"])
            ci = s.get("cut", {}).get("ci95") or s.get("cut", {}).get("ci")
            if isinstance(ci, list) and len(ci) == 2:
                out["sub25_ci"] = [float(ci[0]), float(ci[1])]
            out["sub25"] = {k: s.get(k) for k in ("n", "n_waves", "p85", "no_share_median")}
        for b in ("<25x", "25-100x", "100-300x", "300-1000x", ">=1000x"):
            if b in strata:
                out["strata"][b] = float(strata[b]["cut"]["median"])
    except Exception as e:
        out["load_note"] = str(e)
    _H29_CACHE = out
    return out


def h29_cut(M, no_share=1.0, is_mixed=0.0, is_live=0.0, prot_share=0.0):
    """H29 cut = 1/fill_fair; effective combo price = fair_joint * cut (>=1)."""
    h = load_h29()
    M = max(1.0001, float(M))
    if M < 25.0:
        return max(1.0, float(h["sub25_median"]))
    coef = h.get("H_M2")
    if coef and len(coef) >= 6:
        lm = math.log(M)
        raw = (coef[0] + coef[1] * lm + coef[2] * no_share + coef[3] * is_mixed
               + coef[4] * is_live + coef[5] * prot_share)
        return max(1.0, float(math.exp(raw)))
    # fallback empirical strata
    st = h.get("strata", {})
    for b in ("25-100x", "100-300x", "300-1000x", ">=1000x"):
        if b in st and ((b == "25-100x" and M < 100) or (b == "100-300x" and M < 300) or
                        (b == "300-1000x" and M < 1000) or (b == ">=1000x")):
            return max(1.0, float(st[b]))
    return 1.0


def copula_joint(ps, rho):
    """Gaussian copula P(all win) with equicorrelation rho via Gauss-Hermite."""
    ps = np.clip(np.asarray(ps, dtype=float), 1e-4, 1.0 - 1e-4)
    k = len(ps)
    if k == 1:
        return float(ps[0])
    rho = float(np.clip(rho, 0.0, 0.95))
    if rho <= 1e-6:
        return float(np.prod(ps))
    z = ndtri(ps)
    nodes, weights = np.polynomial.hermite.hermgauss(20)
    x = nodes * math.sqrt(2.0)
    w = weights / math.sqrt(math.pi)
    sr = math.sqrt(rho)
    den = math.sqrt(max(1.0 - rho, 1e-9))
    total = 0.0
    for xi, wi in zip(x, w):
        prob = ndtr(xi)
        for j in range(1, k):
            prob *= ndtr((z[j] - sr * xi) / den)
        total += wi * prob
    return float(np.clip(total, 1e-9, 1.0 - 1e-9))


# ---------------------------------------------------------------------------
# Audits + coverage gate
# ---------------------------------------------------------------------------
def audit_sqlite():
    out = {"path": "data/odds_hist.db", "mode": "read-only URI mode=ro"}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        cur = con.cursor()
        tabs = [r[0] for r in cur.execute(
            "select name from sqlite_master where type='table'").fetchall()]
        counts = {}
        for t in tabs:
            try:
                counts[t] = int(cur.execute(f'select count(*) from "{t}"').fetchone()[0])
            except Exception:
                counts[t] = None
        out["tables"] = tabs
        out["row_counts"] = counts
        out["audit_note"] = "opened read-only for audit only; zero writes."
        con.close()
    except Exception as e:
        out["error"] = str(e)
    out["shadow_quotes_db_present"] = (ROOT / "research/strategy_lab/shadow_quotes.db").exists()
    out["shadow_sim_parquet_present"] = SHADOW_SIM.exists()
    return out


def audit_realvig():
    out = {"path": "research/freebuff_runs/fs_parlay_legs.parquet",
           "translated_main_fair_used_in_any_claim": False}
    try:
        con = duckdb.connect()
        d = con.execute("""
            SELECT sport, price_source, count(*) AS n,
                   count(DISTINCT gid) AS gids, count(DISTINCT date) AS dates
            FROM read_parquet(?)
            GROUP BY 1,2 ORDER BY 1,2
        """, [str(FS_LEGS)]).fetchdf()
        con.close()
        out["price_source_counts"] = {f"{r.sport}|{r.price_source}":
                                      {"n": int(r.n), "gids": int(r.gids), "dates": int(r.dates)}
                                      for r in d.itertuples(index=False)}
        out["realvig_rows_by_source"] = {
            "translated_main_fair": int(d.loc[d["price_source"] == "translated_main_fair", "n"].sum()),
            "consensus_main": int(d.loc[d["price_source"] == "consensus_main", "n"].sum()),
            "book_contract": int(d.loc[d["price_source"] == "book_contract", "n"].sum()),
            "book_game_contract": int(d.loc[d["price_source"] == "book_game_contract", "n"].sum()),
        }
        out["suite_summary"] = {
            f"{r.sport}|{r.price_source}": int(r.n) for r in d.itertuples(index=False)}
        out["audit_note"] = (
            "Real-vig rule: zero translated_main_fair rows used in any calibration/ROI/EDGE "
            "claim. Historical panels use non-translated real-vig rows only (NBA consensus_main, "
            "NCAAB book_game_contract, NFL/NHL book_contract). F3 uses real Dec-2026 Kalshi asks.")
    except Exception as e:
        out["error"] = str(e)
    return out


def load_results_map():
    res = {}
    rows = 0
    settled = 0
    dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows += 1
            t = str(o.get("ticker"))
            v = o.get("result")
            if v in ("yes", "no"):
                res[t] = 1.0 if v == "yes" else 0.0
                settled += 1
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    dt = pd.Timestamp(ts)
                    if dt.tzinfo is None:
                        dt = dt.tz_localize("UTC")
                    dates.add(dt.tz_convert(ET).strftime("%Y-%m-%d"))
                except Exception:
                    pass
    return res, rows, settled, sorted(dates)


def f3_coverage(res_rows, res_settled, res_dates):
    con = duckdb.connect()
    q = con.execute(f"""
        SELECT count(*) AS rows_all,
               count(DISTINCT ticker) AS unique_tickers,
               count(DISTINCT game_key) AS games,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS game_et_dates,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(snapshot_ts_utc AS TIMESTAMPTZ)) AS DATE)) AS snapshot_et_dates
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
    """).fetchdf().iloc[0].to_dict()
    nov = con.execute(f"""
        SELECT count(*) AS rows_excl
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
        WHERE CAST(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
              IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchdf().iloc[0]["rows_excl"]
    con.close()
    return dict(
        quote_time_log_rows=int(q["rows_all"]),
        unique_tickers=int(q["unique_tickers"]),
        games=int(q["games"]),
        game_et_dates=int(q["game_et_dates"]),
        snapshot_et_dates=int(q["snapshot_et_dates"]),
        results_rows=int(res_rows),
        results_settled_yes_no=int(res_settled),
        results_et_dates=len(res_dates),
        results_date_min=res_dates[0] if res_dates else None,
        results_date_max=res_dates[-1] if res_dates else None,
        nov28_29_rows_excluded=int(nov),
        gate_15plus_et_dates=bool(q["game_et_dates"] >= MIN_ET_DATES),
        gate_23k_plus_legs=bool(int(q["unique_tickers"]) >= 23000 and int(res_rows) >= 23000),
        gate_pass=bool(q["game_et_dates"] >= MIN_ET_DATES and res_dates and
                       int(q["unique_tickers"]) >= 23000 and int(res_rows) >= 23000),
        note=("Full F3 coverage gate uses all quote_time_log + results.jsonl Dec-2026 rows, "
              "ET slate dates from UTC->America/New_York; Nov 28-29 excluded."),
    )


# ---------------------------------------------------------------------------
# Historical panel: real-vig derived legs (fs_parlay_legs) + NCAAB team-box
# ---------------------------------------------------------------------------
NCAAB_ROLL_COLS = ["tot", "tot_sd", "pace", "off_eff", "def_eff", "three_rate",
                   "tov_rate", "efg", "close_game", "rest_days", "b2b"]


def ncaab_rolling_features(seasons=(2024, 2025, 2026)):
    tb = pd.concat([pd.read_parquet(ROOT / f"data/cbb/team_box_{y}.parquet")
                    for y in seasons], ignore_index=True)
    tb["game_id"] = tb["game_id"].astype(str)
    tb["game_date_time"] = pd.to_datetime(tb["game_date_time"], errors="coerce", utc=True)
    tb["dt"] = tb["game_date_time"].dt.tz_convert(ET).dt.tz_localize(None)
    for c in ["team_score", "opponent_team_score", "field_goals_attempted",
              "free_throws_attempted", "offensive_rebounds", "turnovers",
              "three_point_field_goals_attempted", "field_goals_made",
              "three_point_field_goals_made", "total_rebounds"]:
        if c in tb.columns:
            tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["poss"] = (tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"]
                  - tb["offensive_rebounds"] + tb["turnovers"])
    tb = tb[tb["poss"] > 30].copy()
    tb["tot"] = tb["team_score"] + tb["opponent_team_score"]
    tb["off_eff"] = 100.0 * tb["team_score"] / tb["poss"]
    tb["def_eff"] = 100.0 * tb["opponent_team_score"] / tb["poss"]
    tb["pace"] = tb["poss"]
    tb["three_rate"] = tb["three_point_field_goals_attempted"] / tb["field_goals_attempted"].clip(lower=1)
    tb["tov_rate"] = tb["turnovers"] / tb["poss"]
    tb["efg"] = (tb["field_goals_made"].fillna(0) + 0.5 * tb["three_point_field_goals_made"].fillna(0)) / tb["field_goals_attempted"].clip(lower=1)
    tb["close_game"] = (np.abs(tb["team_score"] - tb["opponent_team_score"]) <= 5).astype(float)
    tb = tb.sort_values(["team_id", "dt", "game_id"]).reset_index(drop=True)
    gby = tb.groupby("team_id", sort=False)
    for col in ["tot", "tot_sd", "pace", "off_eff", "def_eff", "three_rate",
                "tov_rate", "efg", "close_game"]:
        if col == "tot_sd":
            tb["roll_tot_sd"] = gby["tot"].transform(
                lambda s: s.shift(1).rolling(10, min_periods=3).std())
        else:
            tb[f"roll_{col}"] = gby[col].transform(
                lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tb["prev_dt"] = gby["dt"].shift(1)
    tb["rest_days"] = ((tb["dt"] - tb["prev_dt"]).dt.total_seconds() / 86400.0).clip(0, 30)
    tb["b2b"] = (tb["rest_days"] < 1.5).astype(float)
    rcols = ["roll_tot", "roll_tot_sd", "roll_pace", "roll_off_eff", "roll_def_eff",
             "roll_three_rate", "roll_tov_rate", "roll_efg", "roll_close_game",
             "rest_days", "b2b"]
    rh = tb[tb["team_home_away"] == "home"][["game_id"] + rcols].rename(
        columns={c: c + "_h" for c in rcols}).drop_duplicates("game_id")
    ra = tb[tb["team_home_away"] == "away"][["game_id"] + rcols].rename(
        columns={c: c + "_a" for c in rcols}).drop_duplicates("game_id")
    return rh, ra


def load_hist_panel():
    """Real-vig non-translated fs_parlay_legs panel (main line per market/side),
    strictly pre-tip features, Nov 28-29 excluded."""
    con = duckdb.connect()
    df = con.execute("""
        SELECT sport, season, date, gid, entity, player_key, market, side, line,
               ask, fair, hit, price_source, f_mean, f_sd, f_z, f_min_mean,
               f_min_sd, f_pct_min24, f_pct_min20, f_prior_over, f_rest_days,
               f_b2b, f_three_in_four, f_travel, f_tz, f_opp_b2b, f_pace,
               f_dvp, f_p_pf36, f_blowout, f_blowout_rate, f_n_prior,
               f_line_vs_modal, f_ewm5_stat, f_ewm5_usage, f_target_share,
               f_wopr, f_route, f_snap, f_spread, f_total, f_implied,
               f_abs_spread, f_rest, f_wind, f_temp, f_is_qb, f_is_rb, f_is_wr,
               f_is_te, f_toi, f_pp_toi, f_pp_share, f_shifts, f_rate_prior,
               f_rate_prior3, f_toi_trend, f_backup, f_close_ml, f_close_tot,
               f_team_gf10, f_team_ga10, f_opp_team_gf10, f_opp_team_ga10,
               f_tempo, f_pred_tempo, f_neutral, f_is_conf, f_home_games,
               f_away_games, f_home_cont, f_away_cont
        FROM read_parquet(?)
        WHERE price_source <> 'translated_main_fair'
          AND hit IN (0, 1) AND ask > 0 AND ask < 1 AND fair > 0 AND fair < 1
    """, [str(FS_LEGS)]).fetchdf()
    con.close()
    df["date"] = df["date"].astype(str)
    mmdd = df["date"].str.slice(5, 10)
    df = df[~mmdd.isin({"11-28", "11-29"})].copy()
    df["side_l"] = df["side"].astype(str).str.lower()
    df["is_prop"] = df["market"].astype(str).str.startswith("player_")
    df["price_source_nontranslated"] = df["price_source"].astype(str) != "translated_main_fair"
    # main line per (sport,date,gid,entity,market,side): ask closest to 0.5
    df["_dev"] = (df["ask"] - 0.5).abs()
    df = df.sort_values(["sport", "date", "gid", "entity", "market", "side_l", "_dev"])
    df = df.drop_duplicates(["sport", "date", "gid", "entity", "market", "side_l"], keep="first")
    df = df.drop(columns=["_dev"]).reset_index(drop=True)
    for c in df.columns:
        if c.startswith("f_"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ["line", "ask", "fair", "hit"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # NCAAB team-box strictly prior rolling features
    try:
        rh, ra = ncaab_rolling_features()
        nc_ids = set(df.loc[df["sport"] == "NCAAB", "gid"].astype(str))
        rh = rh[rh["game_id"].isin(nc_ids)]
        ra = ra[ra["game_id"].isin(nc_ids)]
        df = df.merge(rh.rename(columns={"game_id": "gid"}), on="gid", how="left")
        df = df.merge(ra.rename(columns={"game_id": "gid"}), on="gid", how="left")
    except Exception as e:
        log(f"NCAAB rolling merge error: {e}")
    for c in ["roll_tot_h", "roll_tot_a", "roll_tot_sd_h", "roll_tot_sd_a",
              "roll_pace_h", "roll_pace_a", "roll_off_eff_h", "roll_off_eff_a",
              "roll_def_eff_h", "roll_def_eff_a", "roll_three_rate_h", "roll_three_rate_a",
              "roll_tov_rate_h", "roll_tov_rate_a", "roll_efg_h", "roll_efg_a",
              "roll_close_game_h", "roll_close_game_a", "rest_days_h", "rest_days_a",
              "b2b_h", "b2b_a"]:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["prior_total_mean"] = np.nanmean(np.vstack([df["roll_tot_h"], df["roll_tot_a"]]), axis=0)
    df["prior_total_sd"] = np.nanmean(np.vstack([df["roll_tot_sd_h"], df["roll_tot_sd_a"]]), axis=0)
    df["prior_pace"] = np.nanmean(np.vstack([df["roll_pace_h"], df["roll_pace_a"]]), axis=0)
    df["prior_off_diff"] = df["roll_off_eff_h"] - df["roll_off_eff_a"]
    df["prior_def_diff"] = df["roll_def_eff_h"] - df["roll_def_eff_a"]
    df["prior_three_diff"] = df["roll_three_rate_h"] - df["roll_three_rate_a"]
    df["tot_prior_sd"] = np.nanmean(np.vstack([df["roll_tot_sd_h"], df["roll_tot_sd_a"]]), axis=0)
    df["rest_diff"] = (df["rest_days_h"] - df["rest_days_a"]).clip(-10, 10)
    df["b2b_any"] = np.maximum(df["b2b_h"], df["b2b_a"])
    df["total_vs_prior"] = df["line"] - df["prior_total_mean"]
    df["p_market"] = clip_p(df["fair"], 0.005)
    df["logit_p_mkt"] = logit(df["p_market"])
    df["y"] = df["hit"].astype(float)
    df["group"] = df["sport"].astype(str) + "_" + df["market"].astype(str)
    # stack correlation keys
    df["side_l"] = df["side_l"].astype(str)
    df["corr_key"] = np.where(
        df["is_prop"],
        df["sport"].astype(str) + "|" + df["date"].astype(str) + "|" + df["gid"].astype(str) + "|P|" +
        df["entity"].astype(str).str.lower() + "|" + df["side_l"],
        df["sport"].astype(str) + "|" + df["date"].astype(str) + "|" + df["gid"].astype(str) + "|G|" +
        np.where(df["market"].astype(str) == "total", "TOTAL",
                 df["entity"].astype(str).str.split("|").str[-1].str.lower()) + "|" + df["side_l"])
    df["corr_type"] = np.where(df["is_prop"], "player", "game")
    df["side_no"] = (df["side_l"] == "no").astype(float)
    add_creative(df)
    return df


BASE_FEATS = {
    "NBA": ["f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24",
            "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four",
            "f_travel", "f_tz", "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36",
            "f_blowout", "f_blowout_rate", "f_n_prior", "line"],
    "NHL": ["f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior",
            "f_rate_prior3", "f_toi_trend", "f_backup", "f_close_ml", "f_close_tot",
            "f_team_gf10", "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10",
            "f_rest", "line"],
    "NFL": ["f_ewm5_stat", "f_line_vs_modal", "f_wopr", "f_target_share", "f_route",
            "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest",
            "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "line"],
    "NCAAB": ["f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_home_games",
              "f_away_games", "f_home_cont", "f_away_cont", "line",
              "prior_total_mean", "prior_total_sd", "prior_pace", "prior_off_diff",
              "prior_def_diff", "prior_three_diff", "rest_diff", "b2b_any",
              "total_vs_prior"],
}
COMMON_FEATS = ["logit_p_mkt", "abs_logit", "logit_sq", "side_no"]
CREATIVE_FEATS = ["t27_logit_x_z", "t27_logit_x_rate", "t27_logit_x_wopr",
                  "t27_logit_x_pace", "t27_logit_x_prior", "t27_logit_x_rest",
                  "t27_logit_x_spread", "t27_logit_x_tempo"]


def _col0(df, names):
    for nm in names:
        if nm in df.columns:
            return pd.to_numeric(df[nm], errors="coerce").fillna(0).to_numpy(float)
    return np.zeros(len(df), dtype=float)


def add_creative(df):
    lg = df["logit_p_mkt"].to_numpy(float)
    df["abs_logit"] = np.abs(lg)
    df["logit_sq"] = lg ** 2
    df["t27_logit_x_z"] = lg * _col0(df, ["f_z"])
    df["t27_logit_x_rate"] = lg * _col0(df, ["f_rate_prior"])
    df["t27_logit_x_wopr"] = lg * _col0(df, ["f_wopr"])
    df["t27_logit_x_pace"] = lg * _col0(df, ["f_pace", "prior_pace"])
    df["t27_logit_x_prior"] = lg * _col0(df, ["f_prior_over", "total_vs_prior"])
    df["t27_logit_x_rest"] = lg * _col0(df, ["f_rest_days", "f_rest", "rest_diff"])
    df["t27_logit_x_spread"] = lg * _col0(df, ["f_spread", "line"])
    df["t27_logit_x_tempo"] = lg * _col0(df, ["f_tempo", "prior_pace"])
    return df


def get_feats(sport, with_creative=True):
    base = BASE_FEATS.get(sport, [])
    cols = COMMON_FEATS + base + (CREATIVE_FEATS if with_creative else [])
    return list(dict.fromkeys(cols))


def fit_logit(train_df, test_df, feats, C=0.25):
    Xtr = train_df.reindex(columns=feats).replace([np.inf, -np.inf], np.nan).apply(pd.to_numeric, errors="coerce")
    Xte = test_df.reindex(columns=feats).replace([np.inf, -np.inf], np.nan).apply(pd.to_numeric, errors="coerce")
    med = Xtr.median().fillna(0.0)
    Xtr = Xtr.fillna(med).to_numpy(float)
    Xte = Xte.fillna(med).to_numpy(float)
    sc = StandardScaler().fit(Xtr)
    clf = LogisticRegression(C=C, max_iter=1000, solver="lbfgs")
    clf.fit(sc.transform(Xtr), (train_df["y"].to_numpy(float) > 0.5).astype(int))
    p = clf.predict_proba(sc.transform(Xte))[:, 1]
    coef = dict(zip(feats, [float(c) for c in clf.coef_[0]]))
    return p, coef


# ---------------------------------------------------------------------------
# F3 real-ask panel (entry snapshot in DuckDB + outcome mapping)
# ---------------------------------------------------------------------------
NBA_CODE = {"ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
            "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
            "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
            "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
            "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
            "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTA", "WAS": "WSH"}
NHL_CODE = {"ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY", "CAR": "CAR",
            "CHI": "CHI", "COL": "COL", "CBJ": "CBJ", "DAL": "DAL", "DET": "DET",
            "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL",
            "NSH": "NSH", "NJ": "NJD", "NYI": "NYI", "NYR": "NYR", "OTT": "OTT",
            "PHI": "PHI", "PIT": "PIT", "SJ": "SJS", "SEA": "SEA", "STL": "STL",
            "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
            "WSH": "WSH", "WPG": "WPG"}
NFL_CODE = {"ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
            "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
            "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
            "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA", "MIA": "MIA",
            "MIN": "MIN", "NE": "NE", "NO": "NO", "NYG": "NYG", "NYJ": "NYJ",
            "PHI": "PHI", "PIT": "PIT", "SF": "SF", "SEA": "SEA", "TB": "TB",
            "TEN": "TEN", "WAS": "WAS"}
SPORT_CODE = {"NBA": NBA_CODE, "NHL": NHL_CODE, "NFL": NFL_CODE}


def parse_game_key(sport, gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        amap = SPORT_CODE[sport]
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in amap and r in amap:
                sols.append((amap[l], amap[r]))
        return sols[0] if sols else None
    except Exception:
        return None


def _norm_name(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def build_f3_outcome_maps():
    scores = {}
    for f in glob.glob(str(ROOT / "data/raw/nba_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        if len(o.get("players", [])) != 2:
            continue
        try:
            ts = pd.Timestamp(o["date"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            d = {str(p["team"]["abbreviation"]).upper(): float(p["statistics"][0]["totals"][1])
                 for p in o["players"]}
        except Exception:
            continue
        if len(d) == 2:
            scores[("NBA", ts.strftime("%Y-%m-%d"), frozenset(d))] = d
    for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            o = json.load(open(f))
            h, a, st = o.get("homeTeam"), o.get("awayTeam"), o.get("startTimeUTC")
            if not (h and a and st) or h.get("score") is None or a.get("score") is None:
                continue
            ts = pd.Timestamp(st)
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            d = {str(h["abbrev"]).upper(): float(h["score"]),
                 str(a["abbrev"]).upper(): float(a["score"])}
        except Exception:
            continue
        if len(d) == 2:
            scores[("NHL", ts.strftime("%Y-%m-%d"), frozenset(d))] = d
    try:
        ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
        ng = ng[(ng["season"] == 2026) & ng["home_score"].notna() & ng["away_score"].notna()]
        for r in ng.itertuples(index=False):
            d = {str(r.home_team).upper(): float(r.home_score),
                 str(r.away_team).upper(): float(r.away_score)}
            scores[("NFL", str(r.gameday)[:10], frozenset(d))] = d
    except Exception:
        pass
    nba_players = []
    for f in glob.glob(str(ROOT / "data/raw/nba_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        if len(o.get("players", [])) != 2:
            continue
        gid = str(o.get("id"))
        try:
            ts = pd.Timestamp(o["date"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            sd = ts.strftime("%Y-%m-%d")
        except Exception:
            sd = None
        for p in o.get("players", []):
            team = str(p.get("team", {}).get("abbreviation", "")).upper()
            for st in p.get("statistics", []):
                keys = st.get("keys", [])
                for ath in st.get("athletes", []):
                    nm = str(ath.get("athlete", {}).get("displayName", ""))
                    stats = ath.get("stats", [])
                    dnp = bool(ath.get("didNotPlay"))
                    rec = {"gid": gid, "sd": sd, "team": team, "name": nm,
                           "name_norm": _norm_name(nm), "dnp": dnp}
                    for key, val in zip(keys, stats):
                        rec[key] = val
                    nba_players.append(rec)
    nhl_players = []
    for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        try:
            ts = pd.Timestamp(o["startTimeUTC"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            sd = ts.strftime("%Y-%m-%d")
        except Exception:
            sd = None
        for side_key, team_obj in [("awayTeam", o.get("awayTeam")), ("homeTeam", o.get("homeTeam"))]:
            if not team_obj:
                continue
            ab = str(team_obj.get("abbrev", "")).upper()
            pbs = (o.get("playerByGameStats") or {}).get(side_key) or {}
            for grp in ("forwards", "defense", "goalies"):
                for pl in pbs.get(grp, []) or []:
                    nm = str((pl.get("name") or {}).get("default", ""))
                    parts = nm.split()
                    last = _norm_name(parts[-1]) if parts else ""
                    first_init = _norm_name(parts[0])[:1] if parts else ""
                    nhl_players.append({"sd": sd, "team": ab, "name": nm,
                                        "name_norm": _norm_name(nm.replace(".", "")),
                                        "last": last, "first_init": first_init,
                                        "points": float(pl.get("points", 0) or 0)})
    return dict(scores=scores, nba_players=pd.DataFrame(nba_players),
                nhl_players=pd.DataFrame(nhl_players))


def load_f3_real_ask_panel(res_map, om):
    con = duckdb.connect()
    q = f"""
        WITH base AS (
          SELECT ticker, series, sport, market_type, game_key, game_id, line,
                 lower(side) AS side_l, bid, ask, yes_bid, yes_ask, no_bid, no_ask,
                 snapshot_id, snapshot_ts_utc, game_start_utc, minutes_to_tip,
                 kalshi_title, yes_sub_title,
                 CAST(player AS VARCHAR) AS player, CAST(team AS VARCHAR) AS team,
                 main_line_rank,
                 CAST(timezone('America/New_York',
                      CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
          FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
          WHERE pregame AND ask_valid AND bid > 0 AND ask > 0 AND ask < 1
            AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX + 1e-9}
            AND minutes_to_tip > 5 AND game_start_utc IS NOT NULL
            AND side IN ('yes','no') AND ask >= 0.35 AND ask <= 0.89
        ),
        ranked AS (
          SELECT *, row_number() OVER (
            PARTITION BY ticker, side_l
            ORDER BY abs(minutes_to_tip - 30.0), snapshot_ts_utc) AS rn
          FROM base
          WHERE CAST(sd AS VARCHAR) NOT IN ('2026-11-28','2026-11-29')
        )
        SELECT * FROM ranked WHERE rn = 1
    """
    ent = con.execute(q).fetchdf()
    con.close()
    ent["sd"] = pd.to_datetime(ent["sd"]).dt.strftime("%Y-%m-%d")
    ent = ent[~ent["sd"].isin(NOV_EXCL)].copy()
    for c in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
              "minutes_to_tip", "main_line_rank"]:
        ent[c] = pd.to_numeric(ent[c], errors="coerce")
    ent["side_l"] = ent["side_l"].astype(str).str.lower()
    ym = (ent["yes_bid"] + ent["yes_ask"]) / 2.0
    nm = (ent["no_bid"] + ent["no_ask"]) / 2.0
    denom = ym + nm
    p_yes = np.where(denom > 0, ym / denom, np.nan)
    fallback_mid = (ent["bid"] + ent["ask"]) / 2.0
    ent["p_mkt"] = np.where(ent["side_l"] == "yes", p_yes, 1.0 - p_yes)
    ent["p_mkt"] = pd.to_numeric(ent["p_mkt"], errors="coerce")
    ent["p_mkt"] = ent["p_mkt"].where(ent["p_mkt"].notna(), fallback_mid)
    ent["p_mkt"] = ent["p_mkt"].clip(0.01, 0.99)
    ent["gid"] = ent["game_key"].astype(str)
    ent["date"] = ent["sd"].astype(str)
    ent["is_prop"] = ent["market_type"].astype(str).str.startswith("prop")
    ent["is_alt"] = np.where(pd.to_numeric(ent["main_line_rank"], errors="coerce").fillna(1) == 1, 0, 1)
    # ---- outcomes ----
    n = len(ent)
    y_yes = np.full(n, np.nan)
    out_src = np.array([""] * n, dtype=object)
    res_hit = ent["ticker"].astype(str).map(res_map).to_numpy(float)
    y_yes[:] = res_hit
    out_src[np.isfinite(y_yes)] = "results_jsonl"
    for i, r in enumerate(ent.itertuples(index=False)):
        if np.isfinite(y_yes[i]):
            continue
        sp = str(r.sport)
        mt = str(r.market_type)
        if sp == "NCAAB" and not mt.startswith("prop"):
            continue
        if sp in ("NBA", "NHL", "NFL") and not mt.startswith("prop"):
            pair = parse_game_key(sp, r.game_key)
            if pair is None:
                continue
            key = (sp, str(r.sd), frozenset(pair))
            sc = om["scores"].get(key)
            if sc is None:
                for off in (-1, 1):
                    d2 = (pd.Timestamp(str(r.sd)) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                    sc = om["scores"].get((sp, d2, frozenset(pair)))
                    if sc is not None:
                        break
            if sc is None:
                continue
            if mt == "total":
                vals = list(sc.values())
                if len(vals) == 2 and np.isfinite(r.line):
                    y_yes[i] = 1.0 if (vals[0] + vals[1]) > float(r.line) else 0.0
                    out_src[i] = "box_scores"
            else:
                team_code = re.sub(r"\d+$", "", str(r.ticker).split("-")[-1])
                amap = SPORT_CODE[sp]
                team = amap.get(team_code, team_code)
                if team in sc and len(sc) == 2:
                    other = [k for k in sc if k != team]
                    if len(other) == 1:
                        diff = sc[team] - sc[other[0]]
                        if mt == "moneyline":
                            y_yes[i] = 1.0 if diff > 0 else (0.0 if diff < 0 else np.nan)
                            out_src[i] = "box_scores"
                        elif mt == "spread" and np.isfinite(r.line):
                            y_yes[i] = 1.0 if diff > float(r.line) else (0.0 if diff < float(r.line) else np.nan)
                            out_src[i] = "box_scores"
    # NCAAB game outcomes via cbb games
    try:
        g = pd.read_parquet(ROOT / "data/cbb/games.parquet")
        g = g[(g["season"] == 2027) & g["home_score"].notna() & g["away_score"].notna()].copy()
        g["game_id"] = g["game_id"].astype(str)
        gmap = {r.game_id: (float(r.home_score), float(r.away_score), str(r.home_abbr),
                            str(r.away_abbr), str(r.home_name), str(r.away_name),
                            str(r.home_display), str(r.away_display))
                for r in g.itertuples(index=False)}
        for i, r in enumerate(ent.itertuples(index=False)):
            if np.isfinite(y_yes[i]) or str(r.sport) != "NCAAB" or str(r.market_type).startswith("prop"):
                continue
            gm = gmap.get(str(r.game_id))
            if gm is None:
                continue
            hs, as_, hab, aab, hnm, anm, hd, ad = gm
            mt = str(r.market_type)
            if mt == "total" and np.isfinite(r.line):
                y_yes[i] = 1.0 if (hs + as_) > float(r.line) else (0.0 if (hs + as_) < float(r.line) else np.nan)
                out_src[i] = "cbb_games"
                continue
            title = str(r.kalshi_title)
            tname = re.sub(r"\s+wins.*$", "", title, flags=re.I)
            tn = _norm_name(tname)
            cands = set(_norm_name(x) for x in [hab, hnm, hd, aab, anm, ad])
            home_norm = set(_norm_name(x) for x in [hab, hnm, hd])
            away_norm = set(_norm_name(x) for x in [aab, anm, ad])
            is_home = None
            if tn in home_norm:
                is_home = True
            elif tn in away_norm:
                is_home = False
            if is_home is None:
                hs_match = any(len(tn) >= 4 and len(k) >= 4 and (tn == k or tn in k or k in tn)
                               for k in home_norm)
                as_match = any(len(tn) >= 4 and len(k) >= 4 and (tn == k or tn in k or k in tn)
                               for k in away_norm)
                if hs_match and not as_match:
                    is_home = True
                elif as_match and not hs_match:
                    is_home = False
            if is_home is None:
                continue
            diff = (hs - as_) if is_home else (as_ - hs)
            if mt == "moneyline":
                y_yes[i] = 1.0 if diff > 0 else (0.0 if diff < 0 else np.nan)
                out_src[i] = "cbb_games"
            elif mt == "spread" and np.isfinite(r.line):
                y_yes[i] = 1.0 if diff > float(r.line) else (0.0 if diff < float(r.line) else np.nan)
                out_src[i] = "cbb_games"
    except Exception as e:
        log(f"NCAAB outcome map error: {e}")
    # NBA props from box
    nba_p = om["nba_players"]
    if len(nba_p):
        by_gid = {str(k): v for k, v in nba_p.groupby("gid")}
        for i, r in enumerate(ent.itertuples(index=False)):
            if np.isfinite(y_yes[i]) or str(r.sport) != "NBA" or not str(r.market_type).startswith("prop"):
                continue
            grp = by_gid.get(str(r.game_id))
            if grp is None:
                continue
            pn = _norm_name(str(r.player))
            match = grp[grp["name_norm"] == pn]
            if len(match) == 0:
                match = grp[grp["name_norm"].str.endswith(pn[-8:])] if len(pn) >= 8 else match
            if len(match) == 0:
                continue
            rowp = match.iloc[0]
            if bool(rowp.get("dnp", False)):
                out_src[i] = "dnp"
                continue
            stat = {"prop_points": "points", "prop_rebounds": "rebounds",
                    "prop_assists": "assists",
                    "prop_threes": "threePointFieldGoalsMade-threePointFieldGoalsAttempted"}.get(str(r.market_type))
            if stat is None or stat not in rowp.index:
                continue
            val = rowp[stat]
            try:
                if isinstance(val, str) and "-" in val:
                    val = float(val.split("-")[0])
                else:
                    val = float(val)
            except Exception:
                continue
            if np.isfinite(r.line):
                y_yes[i] = 1.0 if val > float(r.line) else 0.0
                out_src[i] = "nba_box"
    # NHL props from box
    nhl_p = om["nhl_players"]
    if len(nhl_p):
        by_sd_team = {(str(k[0]), str(k[1])): v for k, v in nhl_p.groupby(["sd", "team"])}
        for i, r in enumerate(ent.itertuples(index=False)):
            if np.isfinite(y_yes[i]) or str(r.sport) != "NHL" or not str(r.market_type).startswith("prop"):
                continue
            team_code = re.sub(r"\d+$", "", str(r.ticker).split("-")[-1])
            team = NHL_CODE.get(team_code, team_code)
            grp = by_sd_team.get((str(r.sd), team))
            if grp is None:
                for off in (-1, 1):
                    d2 = (pd.Timestamp(str(r.sd)) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                    grp = by_sd_team.get((d2, team))
                    if grp is not None:
                        break
            if grp is None:
                continue
            parts = str(r.player).split()
            last = _norm_name(parts[-1]) if parts else ""
            fi = _norm_name(parts[0])[:1] if parts else ""
            match = grp[(grp["last"] == last) & (grp["first_init"].astype(str) == fi)]
            if len(match) == 0:
                match = grp[grp["name_norm"].str.endswith(last)] if last else match
            if len(match) == 0:
                continue
            pts = float(match.iloc[0]["points"])
            if str(r.market_type) == "prop_points" and np.isfinite(r.line):
                y_yes[i] = 1.0 if pts > float(r.line) else 0.0
                out_src[i] = "nhl_box"
    ent["y_yes"] = y_yes
    ent["outcome_src"] = out_src
    ent["y"] = np.where(ent["side_l"] == "yes", ent["y_yes"], 1.0 - ent["y_yes"])
    ent["dnp"] = ent["outcome_src"] == "dnp"
    ent = ent[np.isfinite(ent["y"]) & (~ent["dnp"])].copy()
    ent["y"] = ent["y"].astype(float)
    ent["p_market"] = clip_p(ent["p_mkt"], 0.005)
    ent["logit_p_mkt"] = logit(ent["p_market"])
    ent["group"] = ent["series"].astype(str)
    ent["side_l"] = ent["side_l"].astype(str)
    ent["side_no"] = (ent["side_l"] == "no").astype(float)
    ent["player"] = ent["player"].fillna("").astype(str)
    ent["team"] = ent["team"].fillna("").astype(str)
    # correlation key for F3 stacks
    last_tok = ent["ticker"].astype(str).str.split("-").str[-1]
    team_tok = last_tok.str.replace(r"\d+$", "", regex=True)
    is_total = ent["market_type"].astype(str) == "total"
    ent["corr_type"] = np.where(ent["is_prop"], "player", "game")
    ent["corr_key"] = np.where(
        ent["is_prop"],
        ent["sport"].astype(str) + "|" + ent["date"].astype(str) + "|" + ent["gid"].astype(str) + "|P|" +
        ent["player"].str.lower() + "|" + ent["side_l"],
        ent["sport"].astype(str) + "|" + ent["date"].astype(str) + "|" + ent["gid"].astype(str) + "|G|" +
        np.where(is_total, "TOTAL", team_tok.str.upper()) + "|" + ent["side_l"])
    add_creative(ent)
    log("F3 real-ask panel: rows={} tickers={} dates={} games={} sources={}".format(
        len(ent), ent["ticker"].nunique(), ent["date"].nunique(), ent["gid"].nunique(),
        ent["outcome_src"].value_counts().to_dict()))
    return ent


# ---------------------------------------------------------------------------
# Historical WF evaluation (vs B1_market_close)
# ---------------------------------------------------------------------------
def eval_hist(df, folds=FOLDS):
    hist_rows = []
    pred_frames = {}
    creative_rows = []
    test_feats = {}
    for fold, train_seasons, test_season in folds:
        tr = df[df["season"].isin(train_seasons)].copy()
        te = df[df["season"] == test_season].copy()
        if len(tr) < 100 or len(te) < 50:
            hrow = dict(fold=fold, status="insufficient", n_train=len(tr), n_test=len(te))
            hist_rows.append(hrow)
            continue
        gid_ov = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
        assert gid_ov == 0, f"gid overlap {gid_ov} in {fold}"
        parts = []
        cre_parts = []
        coefs_by_group = {}
        for sport, g in te.groupby("sport"):
            tr_s = tr[tr["sport"] == sport]
            if len(tr_s) < 100 or len(g) < 50:
                continue
            feats_full = [c for c in get_feats(sport, True) if c in tr.columns]
            feats_base = [c for c in get_feats(sport, False) if c in tr.columns]
            p_full, coef = fit_logit(tr_s, g, feats_full)
            p_base, _ = fit_logit(tr_s, g, feats_base) if len(feats_base) >= 2 else (p_full, {})
            coefs_by_group[sport] = coef
            g = g.copy()
            g["p_model"] = p_full
            g["p_model_base"] = p_base
            parts.append(g)
            test_feats.setdefault(fold, {}).update({sport: coef})
        if not parts:
            hist_rows.append(dict(fold=fold, status="no_sport_fit", n_train=len(tr), n_test=len(te)))
            continue
        te2 = pd.concat(parts, ignore_index=True)
        pred_frames[fold] = te2
        # bands + pooled tests
        for band_name, (lo, hi) in list(BANDS.items()) + [("ALL_35_89", (0.35, 0.89))]:
            sub_all = te2[(te2["ask"] >= lo) & (te2["ask"] <= hi)].copy()
            if len(sub_all) < 30:
                continue
            # pooled arm
            _hist_tests("POOLED", fold, band_name, sub_all, hist_rows)
            # per sport
            for sport, g in sub_all.groupby("sport"):
                if len(g) < 30:
                    continue
                _hist_tests(sport, fold, band_name, g, hist_rows)
            # creative ablation on 35_65 only
            if band_name == "35_65":
                for sport, g in sub_all.groupby("sport"):
                    if len(g) < 30:
                        continue
                    for metric in ("brier", "log_loss"):
                        y = g["y"].to_numpy(float)
                        bm, llm = brier_ll(y, g["p_model"].to_numpy(float))
                        bb, llb = brier_ll(y, g["p_model_base"].to_numpy(float))
                        delta = (bm - bb) if metric == "brier" else (llm - llb)
                        for clname in ("gid", "date"):
                            stb = cluster_boot_mean(
                                delta, g[clname].astype(str).to_numpy(), B=B,
                                seed=SEED + 7000 + len(creative_rows) * 17 + (3 if clname == "date" else 0))
                            add_test("hist_creative", f"{sport}|{fold}|creative_ablation",
                                     f"{sport}|M_CAL_vs_M_BASE", clname,
                                     f"delta_{metric}", stb["point"], stb["ci"], stb["p_two"], len(g),
                                     extra=dict(fold=fold, band=band_name, sport=sport,
                                                metric=metric,
                                                base_loss=fmt(bb.mean() if metric == "brier" else llb.mean()),
                                                model_loss=fmt(bm.mean() if metric == "brier" else llm.mean())))
                    creative_rows.append(dict(fold=fold, sport=sport, n=int(len(g)), status="ok"))
        # store feature coefficients
        base_coef = {}
        for sport, coef in test_feats.get(fold, {}).items():
            base_coef[sport] = {k: fmt(v, 5) for k, v in coef.items()}
        hist_rows.append(dict(fold=fold, status="ok", n_train=int(len(tr)), n_test=int(len(te2)),
                              gid_overlap=0, sports=sorted(te2["sport"].unique().tolist()),
                              coefs={sp: {k: v for k, v in co.items() if k.startswith("t27_")}
                                     for sp, co in base_coef.items()}))
    return hist_rows, pred_frames, creative_rows


def _hist_tests(arm_base, fold, band_name, g, hist_rows):
    y = g["y"].to_numpy(float)
    pm = g["p_model"].to_numpy(float)
    pb = g["p_market"].to_numpy(float)
    bm, llm = brier_ll(y, pm)
    bb, llb = brier_ll(y, pb)
    arm = f"{arm_base}|M_CAL"
    family = f"{arm_base}|{fold}|{band_name}"
    for metric, delta, mloss, bloss in (
        ("brier", bm - bb, bm, bb),
        ("log_loss", llm - llb, llm, llb),
    ):
        for clname in ("gid", "date"):
            stb = cluster_boot_mean(delta, g[clname].astype(str).to_numpy(), B=B,
                                    seed=SEED + 5000 + len(TESTS) * 13)
            add_test("hist", family, arm, clname, f"delta_{metric}",
                     stb["point"], stb["ci"], stb["p_two"], len(g),
                     extra=dict(fold=fold, band=band_name, arm_base=arm_base, metric=metric,
                                base_loss=fmt(bloss.mean()), model_loss=fmt(mloss.mean()),
                                dates=int(g["date"].nunique()), games=int(g["gid"].nunique())))
    hist_rows.append(dict(
        group=arm_base, fold=fold, band=band_name, status="ok", n_test=int(len(g)),
        n_dates=int(g["date"].nunique()), n_games=int(g["gid"].nunique()),
        base_brier=fmt(bb.mean()), model_brier=fmt(bm.mean()),
        delta_brier=fmt((bm - bb).mean()), base_log_loss=fmt(llb.mean()),
        model_log_loss=fmt(llm.mean()), delta_log_loss=fmt((llm - llb).mean()),
        base_hit=fmt(y.mean(), 5), model_hit=fmt(pm.mean(), 5)))


# ---------------------------------------------------------------------------
# F3 pooled calibration model + F3 ROI arms
# ---------------------------------------------------------------------------
def fit_pooled_f3(hist, f3):
    def make_X(d):
        lg = d["logit_p_mkt"].to_numpy(float)
        isp = d["is_prop"].astype(float).to_numpy()
        sp = d["sport"].astype(str)
        cols = [lg, np.abs(lg), lg ** 2, isp, lg * isp,
                (sp == "NBA").astype(float).to_numpy(),
                (sp == "NHL").astype(float).to_numpy(),
                (sp == "NFL").astype(float).to_numpy(),
                d["side_no"].astype(float).to_numpy() if "side_no" in d.columns else np.zeros(len(d))]
        return np.vstack(cols).T.astype(float)
    Xtr = make_X(hist)
    ytr = (hist["y"].to_numpy(float) > 0.5).astype(int)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med)
    sc = StandardScaler().fit(Xtr)
    clf = LogisticRegression(C=0.2, max_iter=1000, solver="lbfgs")
    clf.fit(sc.transform(Xtr), ytr)
    Xte = make_X(f3)
    Xte = np.where(np.isfinite(Xte), Xte, med)
    f3 = f3.copy()
    f3["p_model"] = clf.predict_proba(sc.transform(Xte))[:, 1]
    coef = [float(c) for c in clf.coef_[0]]
    return f3, dict(n_train=int(len(hist)), coef=coef,
                    names=["logit", "abs_logit", "logit_sq", "is_prop", "logit_x_prop",
                           "sport_NBA", "sport_NHL", "sport_NFL", "side_no"])


def f3_calibration_tests(f3):
    recs = []
    for band_name, (lo, hi) in list(BANDS.items()) + [("ALL_35_89", (0.35, 0.89))]:
        g = f3[(f3["ask"] >= lo) & (f3["ask"] <= hi)].copy()
        if len(g) < 30:
            continue
        y = g["y"].to_numpy(float)
        bm, llm = brier_ll(y, g["p_model"].to_numpy(float))
        bb, llb = brier_ll(y, g["p_market"].to_numpy(float))
        rec = dict(band=band_name, n=int(len(g)), dates=int(g["date"].nunique()),
                   games=int(g["gid"].nunique()), base_brier=fmt(bb.mean()),
                   model_brier=fmt(bm.mean()), delta_brier=fmt((bm - bb).mean()),
                   base_log_loss=fmt(llb.mean()), model_log_loss=fmt(llm.mean()),
                   delta_log_loss=fmt((llm - llb).mean()))
        recs.append(rec)
        for metric, delta, mloss, bloss in (("brier", bm - bb, bm, bb),
                                            ("log_loss", llm - llb, llm, llb)):
            for clname in ("gid", "date"):
                stb = cluster_boot_mean(delta, g[clname].astype(str).to_numpy(), B=B,
                                        seed=SEED + 9000 + len(TESTS) * 11)
                add_test("f3_calib", f"F3_POOL|{band_name}", "F3_POOL|M_CAL", clname,
                         f"delta_{metric}", stb["point"], stb["ci"], stb["p_two"], len(g),
                         extra=dict(band=band_name, metric=metric,
                                    base_loss=fmt(bloss.mean()),
                                    model_loss=fmt(mloss.mean()),
                                    dates=int(g["date"].nunique()),
                                    games=int(g["gid"].nunique())))
    return recs


def f3_leg_roi_arms(f3):
    recs = []
    for band_name, (lo, hi) in list(BANDS.items()) + [("ALL_35_89", (0.35, 0.89))]:
        band_df = f3[(f3["ask"] >= lo) & (f3["ask"] <= hi)].copy()
        if len(band_df) < 10:
            continue
        arms = [("ALL", band_df)]
        for thr in (0.0, 0.02, 0.04):
            edge = band_df["p_model"] - (band_df["ask"] + taker_fee_ceil(band_df["ask"]))
            arms.append((f"MODEL_EDGE_{thr:.2f}", band_df[edge >= thr].copy()))
        for armname, d in arms:
            if len(d) < 10:
                recs.append(dict(band=band_name, arm=armname, status="too_few", n=int(len(d))))
                continue
            cost = d["ask"].to_numpy(float) + taker_fee_ceil(d["ask"].to_numpy(float))
            profit = d["y"].to_numpy(float) - cost
            g = cluster_boot_ratio(profit, cost, d["gid"].astype(str).to_numpy(), B=B,
                                   seed=SEED + 11000 + len(TESTS) * 7)
            dt = cluster_boot_ratio(profit, cost, d["date"].astype(str).to_numpy(), B=B,
                                    seed=SEED + 12000 + len(TESTS) * 7)
            rec = dict(band=band_name, arm=armname, n=int(len(d)),
                       games=int(d["gid"].nunique()), dates=int(d["date"].nunique()),
                       hit=fmt(d["y"].mean(), 5), mean_ask=fmt(d["ask"].mean(), 5),
                       roi_post_fee=fmt(g["point"], 6),
                       roi_ci_gid=[fmt(g["ci"][0], 6), fmt(g["ci"][1], 6)],
                       roi_ci_date=[fmt(dt["ci"][0], 6), fmt(dt["ci"][1], 6)],
                       p_two_gid=fmt(g["p_two"], 8), p_two_date=fmt(dt["p_two"], 8))
            recs.append(rec)
            armlab = f"F3LEG|{band_name}|{armname}"
            fam = f"f3_roi|{band_name}|{armname}"
            add_test("f3", fam, armlab, "gid", "roi_post_fee", g["point"], g["ci"],
                     g["p_two"], len(d), extra=dict(dates=int(d["date"].nunique()),
                                                    games=int(d["gid"].nunique()),
                                                    band=band_name))
            add_test("f3", fam, armlab, "date", "roi_post_fee", dt["point"], dt["ci"],
                     dt["p_two"], len(d), extra=dict(dates=int(d["date"].nunique()),
                                                     games=int(d["gid"].nunique()),
                                                     band=band_name))
    return recs


# ---------------------------------------------------------------------------
# C simulator for discrete-dollar log-wealth frontier
# ---------------------------------------------------------------------------
C_SRC = r"""
#include <math.h>
#include <stdint.h>

static inline double cost_of(long long N, double p) {
    if (N <= 0) return 0.0;
    double f = ceil(0.07 * (double)N * p * (1.0 - p) * 100.0 - 1e-12) / 100.0;
    return (double)N * p + f;
}

static void solve_budget(double budget, double price, int fee_mode,
                         long long *Nout, double *costout) {
    long long N = 0;
    double cost = 0.0;
    if (!(price > 0.0) || !(budget > 0.0)) { *Nout = 0; *costout = 0.0; return; }
    if (fee_mode == 1) {
        N = (long long)floor(budget / price + 1e-12);
        if (N < 0) N = 0;
        cost = (double)N * price;
    } else {
        double pc = price * (1.0 + 0.07 * (1.0 - price));
        N = (long long)floor(budget / pc + 1e-12);
        if (N < 0) N = 0;
        while (N > 0 && cost_of(N, price) > budget + 1e-12) N--;
        while (cost_of(N + 1, price) <= budget + 1e-12) N++;
        cost = N > 0 ? cost_of(N, price) : 0.0;
    }
    *Nout = N;
    *costout = cost;
}

void sim_frontier(
    int n_paths, int path_len, const int32_t* paths,
    int n_tickets, const int32_t* cl_off,
    const int8_t* arch, const int8_t* fee_mode,
    const double* tk_price, const double* tk_kf, const int8_t* tk_y,
    const int32_t* step_off, const double* step_price, const int8_t* step_y,
    double B0,
    double* out_term, double* out_mdd, uint8_t* out_ruin, uint8_t* out_1m,
    double* out_logw, double* out_cost, double* out_profit, int32_t* out_nbet)
{
    #pragma omp parallel for schedule(static)
    for (int pp = 0; pp < n_paths; pp++) {
        double W = B0;
        double peak = B0;
        double mdd = 0.0;
        int active = (W >= 1.0) ? 1 : 0;
        uint8_t ruin = (W < 1.0) ? 1 : 0;
        uint8_t r1m = (W >= 1000000.0) ? 1 : 0;
        double totcost = 0.0;
        int32_t nbet = 0;
        const int32_t* prow = paths + (int64_t)pp * path_len;
        for (int s = 0; s < path_len; s++) {
            if (!active) break;
            int c = prow[s];
            int t0 = cl_off[c];
            int t1 = cl_off[c + 1];
            for (int i = t0; i < t1; i++) {
                if (W < 1.0) { active = 0; ruin = 1; break; }
                if (arch[i] == 3) {
                    int s0 = step_off[i];
                    int s1 = step_off[i + 1];
                    int did = 0;
                    for (int j = s0; j < s1; j++) {
                        if (W < 1.0) break;
                        double price = step_price[j];
                        long long N = 0;
                        double cost = 0.0;
                        solve_budget(W, price, 0, &N, &cost);
                        if (N < 1) break;
                        W -= cost;
                        totcost += cost;
                        did = 1;
                        if (step_y[j]) { W += (double)N; }
                        else { break; }
                    }
                    if (did) nbet++;
                } else {
                    double budget = tk_kf[i] * W;
                    double price = tk_price[i];
                    long long N = 0;
                    double cost = 0.0;
                    solve_budget(budget, price, (int)fee_mode[i], &N, &cost);
                    if (N >= 1 && cost <= W + 1e-12) {
                        W -= cost;
                        totcost += cost;
                        if (tk_y[i]) { W += (double)N; }
                        nbet++;
                    }
                }
                if (W < 1.0) { active = 0; ruin = 1; }
                if (W > peak) peak = W;
                double dd = (peak > 0.0) ? (1.0 - W / peak) : 0.0;
                if (dd > mdd) mdd = dd;
                if (W >= 1000000.0) r1m = 1;
            }
        }
        out_term[pp] = W;
        out_mdd[pp] = mdd;
        out_ruin[pp] = ruin;
        out_1m[pp] = r1m;
        out_logw[pp] = log((W > 1e-9 ? W : 1e-9) / B0);
        out_cost[pp] = totcost;
        out_profit[pp] = W - B0;
        out_nbet[pp] = nbet;
    }
}
"""


def build_c_lib():
    import ctypes
    WORK.mkdir(parents=True, exist_ok=True)
    cpath = WORK / "fbq535_sim.c"
    sopath = WORK / "fbq535_sim.so"
    cpath.write_text(C_SRC)
    cmd = ["gcc", "-O3", "-fopenmp", "-shared", "-fPIC", "-o", str(sopath), str(cpath), "-lm"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gcc failed: {r.stderr[-500:]}")
    lib = ctypes.CDLL(str(sopath))
    i32p = ctypes.POINTER(ctypes.c_int32)
    i8p = ctypes.POINTER(ctypes.c_int8)
    u8p = ctypes.POINTER(ctypes.c_uint8)
    f64p = ctypes.POINTER(ctypes.c_double)
    lib.sim_frontier.argtypes = [
        ctypes.c_int, ctypes.c_int, i32p,
        ctypes.c_int, i32p,
        i8p, i8p, f64p, f64p, i8p,
        i32p, f64p, i8p,
        ctypes.c_double,
        f64p, f64p, u8p, u8p, f64p, f64p, f64p, i32p,
    ]
    return lib


LIB = None


def prepare_cluster_arrays(tickets, cluster_by="date"):
    """tickets ordered chronologically; group by cluster key, order tickets in
    cluster by (date, original index). Returns arrays ready for C sim."""
    if not tickets:
        return None
    df = pd.DataFrame({
        "idx": np.arange(len(tickets)),
        "date": [t["date"] for t in tickets],
        "gid": [t["gid"] for t in tickets],
        "cluster": [t["date"] if cluster_by == "date" else t["gid"] for t in tickets],
    })
    df = df.sort_values(["cluster", "date", "idx"], kind="mergesort").reset_index(drop=True)
    order = df["idx"].to_numpy()
    cl_codes, uniq = pd.factorize(df["cluster"].astype(str), sort=True)
    C = len(uniq)
    counts = np.bincount(cl_codes, minlength=C)
    cl_off = np.concatenate([[0], np.cumsum(counts)]).astype(np.int32)
    arch = np.zeros(len(tickets), dtype=np.int8)
    fee = np.zeros(len(tickets), dtype=np.int8)
    price = np.zeros(len(tickets), dtype=np.float64)
    kf = np.zeros(len(tickets), dtype=np.float64)
    y = np.zeros(len(tickets), dtype=np.int8)
    step_off = [0]
    step_price = []
    step_y = []
    for t_i in order:
        t = tickets[int(t_i)]
        if t.get("mode") == "chain":
            arch[len(step_off) - 1] = 3
            for (p, yy) in t["steps"]:
                step_price.append(float(p))
                step_y.append(int(yy))
            step_off.append(len(step_price))
        else:
            arch[len(step_off) - 1] = 0
            fee[len(step_off) - 1] = int(t.get("fee_mode", 0))
            price[len(step_off) - 1] = float(t["price"])
            kf[len(step_off) - 1] = float(t["kf"])
            y[len(step_off) - 1] = int(t["y"])
            step_off.append(len(step_price))
    return dict(
        C=C, cl_off=cl_off, arch=arch, fee=fee, price=price, kf=kf, y=y,
        step_off=np.array(step_off, dtype=np.int32),
        step_price=np.array(step_price, dtype=np.float64),
        step_y=np.array(step_y, dtype=np.int8),
        n_tickets=len(tickets),
        n_dates=len(set(t["date"] for t in tickets)),
        n_gids=len(set(t["gid"] for t in tickets)),
    )


def run_sim(arr, B0, n_paths, paths):
    out_d = {k: np.zeros(n_paths, dtype=np.float64) for k in ("term", "mdd", "logw", "cost", "profit")}
    out_u = {k: np.zeros(n_paths, dtype=np.uint8) for k in ("ruin", "r1m")}
    out_n = np.zeros(n_paths, dtype=np.int32)
    LIB.sim_frontier(
        int(n_paths), int(paths.shape[1]),
        paths.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        int(arr["n_tickets"]),
        arr["cl_off"].ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        arr["arch"].ctypes.data_as(ctypes.POINTER(ctypes.c_int8)),
        arr["fee"].ctypes.data_as(ctypes.POINTER(ctypes.c_int8)),
        arr["price"].ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        arr["kf"].ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        arr["y"].ctypes.data_as(ctypes.POINTER(ctypes.c_int8)),
        arr["step_off"].ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        arr["step_price"].ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        arr["step_y"].ctypes.data_as(ctypes.POINTER(ctypes.c_int8)),
        float(B0),
        out_d["term"].ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        out_d["mdd"].ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        out_u["ruin"].ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        out_u["r1m"].ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        out_d["logw"].ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        out_d["cost"].ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        out_d["profit"].ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        out_n.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
    )
    return out_d, out_u, out_n


import ctypes  # noqa: E402


def simulate_variant(tickets, B0, cluster_by, seed):
    arr = prepare_cluster_arrays(tickets, cluster_by)
    if arr is None or arr["n_tickets"] == 0:
        return None, None
    C = arr["C"]
    # point path: clusters in sorted order (chronological for date clusters)
    point_paths = np.arange(C, dtype=np.int32).reshape(1, C)
    pd_, pu_, pn_ = run_sim(arr, B0, 1, point_paths)
    point = dict(
        term=float(pd_["term"][0]), mdd=float(pd_["mdd"][0]),
        ruin=bool(pu_["ruin"][0]), r1m=bool(pu_["r1m"][0]),
        logw=float(pd_["logw"][0]), cost=float(pd_["cost"][0]),
        profit=float(pd_["profit"][0]), nbet=int(pn_[0]),
        n_tickets=arr["n_tickets"], n_dates=arr["n_dates"], n_gids=arr["n_gids"],
        n_clusters=C,
        roi=(float(pd_["profit"][0]) / float(pd_["cost"][0])) if float(pd_["cost"][0]) > 0 else None,
    )
    if C < 2:
        return point, None
    rng = np.random.default_rng(seed)
    paths = rng.integers(0, C, size=(B, C), dtype=np.int32)
    bd, bu, bn = run_sim(arr, B0, B, paths)
    boot = dict(
        term=bd["term"], mdd=bd["mdd"], logw=bd["logw"], cost=bd["cost"],
        profit=bd["profit"], ruin=bu["ruin"], r1m=bu["r1m"], nbet=bn,
    )
    return point, boot


def summarize_frontier(point, boot, cluster_by):
    if point is None:
        return dict(status="no_tickets")
    out = dict(
        status="ok", n_tickets=point["n_tickets"], n_dates=point["n_dates"],
        n_gids=point["n_gids"], n_bets=point["nbet"],
        term=fmt(point["term"], 4), logw=fmt(point["logw"], 6),
        growth_per_ticket=fmt(point["logw"] / max(point["nbet"], 1), 6),
        mdd=fmt(point["mdd"], 5),
        roi=fmt(point["roi"], 6) if point["roi"] is not None else None,
        point_ruin=bool(point["ruin"]), point_1m=bool(point["r1m"]),
    )
    if boot is None:
        out.update(dict(ci_logw=[None, None], p_two_logw=1.0,
                        ci_growth=[None, None], p_ruin=None, median_term=None,
                        p_1m=None, p95_mdd=None, ci_roi=[None, None],
                        p_two_roi=1.0, ci_term=[None, None]))
        return out
    lw = boot["logw"]
    out["ci_logw"] = [fmt(np.percentile(lw, 2.5), 6), fmt(np.percentile(lw, 97.5), 6)]
    out["p_two_logw"] = fmt(_p_two(lw), 8)
    nbt = np.maximum(boot["nbet"].astype(float), 1.0)
    gp = lw / nbt
    out["ci_growth"] = [fmt(np.percentile(gp, 2.5), 6), fmt(np.percentile(gp, 97.5), 6)]
    out["p_ruin"] = fmt(float(np.mean(boot["ruin"])), 5)
    out["median_term"] = fmt(float(np.median(boot["term"])), 4)
    out["ci_term"] = [fmt(np.percentile(boot["term"], 2.5), 4),
                      fmt(np.percentile(boot["term"], 97.5), 4)]
    out["p_1m"] = fmt(float(np.mean(boot["r1m"])), 6)
    out["p95_mdd"] = fmt(float(np.percentile(boot["mdd"], 95)), 5)
    cost = boot["cost"]
    prof = boot["profit"]
    with np.errstate(divide="ignore", invalid="ignore"):
        rois = np.where(cost > 0, prof / cost, np.nan)
    rois = rois[np.isfinite(rois)]
    if len(rois) >= 2:
        out["ci_roi"] = [fmt(np.percentile(rois, 2.5), 6), fmt(np.percentile(rois, 97.5), 6)]
        out["p_two_roi"] = fmt(_p_two(rois), 8)
    return out


# ---------------------------------------------------------------------------
# Ticket construction
# ---------------------------------------------------------------------------
def fee_cont(price):
    return taker_fee_ceil(price)


def estimate_stack_rho(train_df):
    """Empirical same-side pairwise phi by corr_type (player vs game)."""
    out = {"player": 0.30, "game": 0.25, "n_pairs": {}}
    for ctype in ("player", "game"):
        d = train_df[train_df["corr_type"] == ctype]
        if len(d) == 0:
            continue
        # keep groups with >=2 distinct markets
        g = d.groupby("corr_key")
        sizes = g.size()
        keys = sizes[sizes >= 2].index
        if len(keys) == 0:
            continue
        dd = d[d["corr_key"].isin(keys)].sort_values(["corr_key", "market"])
        # pairwise phi across all pairs in group (binary)
        vals = []
        weights = []
        for _, grp in dd.groupby("corr_key", sort=False):
            yv = grp["y"].to_numpy(float)
            if len(yv) < 2 or len(np.unique(yv)) < 2:
                continue
            m = grp["market"].to_numpy()
            if len(set(m)) < 2:
                continue
            for i in range(len(yv)):
                for j in range(i + 1, len(yv)):
                    if m[i] == m[j]:
                        continue
                    # phi on pair of rows
                    yi, yj = yv[i], yv[j]
                    vals.append(1.0 if yi == yj else -1.0)
        if len(vals) > 50:
            # convert concordance to approximate phi: 2*P(match)-1 for balanced binary
            conc = float(np.mean(vals))
            out[ctype] = float(np.clip(0.5 * conc + 0.10, 0.05, 0.75))
            out["n_pairs"][ctype] = int(len(vals))
    return out


def _best_per_date(df_qual):
    if len(df_qual) == 0:
        return pd.DataFrame()
    d = df_qual.sort_values(["date", "edge"], ascending=[True, False])
    return d.drop_duplicates("date", keep="first").reset_index(drop=True)


def build_single_tickets(legs, band, p_col, tau=TAU):
    lo, hi = BANDS[band]
    d = legs[(legs["ask"] >= lo) & (legs["ask"] <= hi) & legs["y"].notna() &
             np.isfinite(legs[p_col])].copy()
    d["c_unit"] = d["ask"] + fee_cont(d["ask"])
    d["edge"] = d[p_col] - d["c_unit"]
    d = d[d["edge"] >= tau]
    best = _best_per_date(d)
    tickets = []
    for r in best.itertuples(index=False):
        c = float(r.ask) + float(fee_cont(r.ask))
        p = float(getattr(r, p_col))
        fstar = np.clip((p - c) / max(1.0 - c, 1e-6), 0.0, 1.0)
        if fstar <= 0:
            continue
        tickets.append(dict(mode="kelly", date=str(r.date), gid=str(r.gid),
                            price=float(r.ask), fee_mode=0, y=int(r.y),
                            p=p, c_eff=c, fstar=float(fstar)))
    return tickets


def build_chain_tickets(legs, band, p_col, K, tau=TAU, max_gap_days=7):
    lo, hi = BANDS[band]
    d = legs[(legs["ask"] >= lo) & (legs["ask"] <= hi) & legs["y"].notna() &
             np.isfinite(legs[p_col])].copy()
    d["c_unit"] = d["ask"] + fee_cont(d["ask"])
    d["edge"] = d[p_col] - d["c_unit"]
    d = d[d["edge"] >= tau]
    if len(d) == 0:
        return []
    d = d.sort_values(["date", "edge"], ascending=[True, False])
    per_date = {str(k): g.head(5).reset_index(drop=True) for k, g in d.groupby("date", sort=True)}
    date_list = sorted(per_date.keys())
    tickets = []
    i = 0
    while i < len(date_list):
        chain = []
        prev_dt = None
        j = i
        while j < len(date_list) and len(chain) < K:
            dstr = date_list[j]
            try:
                dt = pd.Timestamp(dstr)
            except Exception:
                j += 1
                continue
            if prev_dt is not None:
                gap = (dt - prev_dt).days
                if gap <= 0:
                    j += 1
                    continue
                if gap > max_gap_days:
                    break
            cand = per_date[dstr]
            used_gids = set(c["gid"] for c in chain)
            pick = None
            for r in cand.itertuples(index=False):
                if str(r.gid) in used_gids:
                    continue
                pick = r
                break
            if pick is not None:
                chain.append(dict(date=str(pick.date), gid=str(pick.gid),
                                  p=float(pick.ask) + float(fee_cont(pick.ask)),
                                  y=int(pick.y), ask=float(pick.ask),
                                  p_model=float(getattr(pick, p_col))))
                prev_dt = dt
            j += 1
        if len(chain) == K:
            tickets.append(dict(
                mode="chain", date=chain[0]["date"],
                gid="|".join(c["gid"] for c in chain),
                steps=[(c["ask"], c["y"]) for c in chain],
                steps_p=[c["p_model"] for c in chain],
                step_gids=[c["gid"] for c in chain]))
            i = j
        else:
            # not enough room for full chain; try next start date
            i += 1
    return tickets


def build_stack_tickets(legs, band, p_col, K, exec_mode, rho_player, rho_game,
                        tau=TAU, rho_override=None):
    lo, hi = BANDS[band]
    d = legs[(legs["ask"] >= lo) & (legs["ask"] <= hi) & legs["y"].notna() &
             np.isfinite(legs[p_col])].copy()
    d["c_unit"] = d["ask"] + fee_cont(d["ask"])
    d["edge"] = d[p_col] - d["c_unit"]
    d = d[d["edge"] >= tau]
    if len(d) == 0:
        return []
    grp_sizes = d.groupby("corr_key").size()
    keys = grp_sizes[grp_sizes >= K].index
    if len(keys) == 0:
        return []
    d = d[d["corr_key"].isin(keys)].sort_values(["corr_key", "edge"], ascending=[True, False])
    best_by_date = {}
    for key, grp in d.groupby("corr_key", sort=False):
        ctype = grp["corr_type"].iloc[0]
        rho = rho_override if rho_override is not None else (rho_player if ctype == "player" else rho_game)
        # distinct markets top K
        grp = grp.drop_duplicates("market")
        top = grp.head(max(K, 3)).reset_index(drop=True)
        if len(top) < K:
            continue
        import itertools
        for comb in itertools.combinations(range(len(top)), K):
            rows = top.iloc[list(comb)]
            ps = np.clip(rows[p_col].to_numpy(float), 1e-3, 1 - 1e-3)
            asks = rows["ask"].to_numpy(float)
            yprod = float(np.prod(rows["y"].to_numpy(float)))
            p_joint = copula_joint(ps, rho)
            M = 1.0 / max(float(np.prod(asks)), 1e-6)
            cut = h29_cut(M)
            c_taker = float(np.prod(asks + fee_cont(asks)))
            if exec_mode == "TAKER":
                c_eff = c_taker
                price = c_taker
                fee_mode = 1
            else:  # RFQ_H29
                q = float(np.clip(p_joint * cut, 0.001, 0.999))
                c_eff = q + float(fee_cont(q))
                price = q
                fee_mode = 0
            edge = p_joint - c_eff
            if edge < tau:
                continue
            date = str(rows["date"].iloc[0])
            cand = dict(mode="kelly", date=date,
                        gid="|".join(rows["gid"].astype(str).tolist()),
                        leg_gids=rows["gid"].astype(str).tolist(),
                        price=price, fee_mode=fee_mode, y=int(yprod > 0.5),
                        p=p_joint, c_eff=c_eff, edge=edge,
                        fstar=float(np.clip((p_joint - c_eff) / max(1.0 - c_eff, 1e-6), 0.0, 1.0)),
                        rho=rho, cut=cut, leg_asks=[float(a) for a in asks],
                        leg_ys=[int(v) for v in rows["y"].to_numpy()],
                        n_legs=int(K), exec_mode=exec_mode)
            if cand["fstar"] <= 0:
                continue
            if date not in best_by_date or edge > best_by_date[date]["edge"]:
                best_by_date[date] = cand
    return [best_by_date[k] for k in sorted(best_by_date.keys())]


def scale_kelly(tickets, kelly_frac):
    out = []
    for t in tickets:
        if t.get("mode") == "chain":
            out.append(dict(t))
            continue
        tt = dict(t)
        tt["kf"] = float(np.clip(t["fstar"] * kelly_frac, 0.0, 1.0))
        out.append(tt)
    return out


# ---------------------------------------------------------------------------
# Frontier evaluation over folds
# ---------------------------------------------------------------------------
def frontier_for_fold(fold, legs, rho_map, seed_base):
    """Returns dict with frontier summaries and ticket metadata for ROI tests."""
    variants = []
    for band in BANDS:
        for prob in ("MODEL", "B1"):
            pcol = "p_model" if prob == "MODEL" else "p_market"
            for kelly in KELLYS:
                variants.append(dict(vname=f"SINGLE|{band}|K{kelly:.2f}|{prob}",
                                     arch="SINGLE", band=band, prob=prob, kelly=kelly))
            for K in ROLL_K:
                variants.append(dict(vname=f"ROLLOVER|{band}|K{K}|{prob}",
                                     arch="ROLLOVER", band=band, prob=prob, K=K))
            for K in STACK_K:
                for ex in ("TAKER", "RFQ_H29"):
                    for kelly in KELLYS:
                        variants.append(dict(vname=f"STACK|{band}|K{K}|{ex}|K{kelly:.2f}|{prob}",
                                             arch="STACK", band=band, prob=prob, K=K,
                                             exec_mode=ex, kelly=kelly))
    cache_single = {}
    cache_chain = {}
    cache_stack = {}
    tickets_all = {}
    for v in variants:
        band, prob = v["band"], v["prob"]
        pcol = "p_model" if prob == "MODEL" else "p_market"
        if v["arch"] == "SINGLE":
            key = (band, prob)
            if key not in cache_single:
                cache_single[key] = build_single_tickets(legs, band, pcol, TAU)
            tk = scale_kelly(cache_single[key], v["kelly"])
        elif v["arch"] == "ROLLOVER":
            key = (band, prob, v["K"])
            if key not in cache_chain:
                cache_chain[key] = build_chain_tickets(legs, band, pcol, v["K"], TAU)
            tk = cache_chain[key]
        else:
            key = (band, prob, v["K"], v["exec_mode"])
            if key not in cache_stack:
                cache_stack[key] = build_stack_tickets(
                    legs, band, pcol, v["K"], v["exec_mode"],
                    rho_map.get("player", 0.30), rho_map.get("game", 0.25), TAU)
            tk = scale_kelly(cache_stack[key], v["kelly"])
        v["tickets"] = tk
    return variants


def run_frontier(fold, variants, fold_meta):
    rows = []
    for vi, v in enumerate(variants):
        if vi % 8 == 0:
            log(f"frontier {fold}: variant {vi+1}/{len(variants)} {v['vname']} n_tk={len(v['tickets'])}")
        tk = v["tickets"]
        for B0 in BANKROLLS:
            for cl in ("date", "gid"):
                sd = SEED + 20000 + len(rows) * 31 + (7 if cl == "gid" else 0)
                point, boot = simulate_variant(tk, B0, cl, sd)
                summ = summarize_frontier(point, boot, cl)
                rec = dict(fold=fold, variant=v["vname"], arch=v["arch"], band=v["band"],
                           prob=v["prob"], kelly=v.get("kelly"), K=v.get("K"),
                           exec_mode=v.get("exec_mode"), B0=B0, cluster=cl)
                rec.update(summ)
                if cl == "date":
                    rec["ci_logw_date"] = summ.get("ci_logw")
                    rec["ci_roi_date"] = summ.get("ci_roi")
                    rec["ci_term_date"] = summ.get("ci_term")
                else:
                    rec["ci_logw_gid"] = summ.get("ci_logw")
                    rec["ci_roi_gid"] = summ.get("ci_roi")
                    rec["ci_term_gid"] = summ.get("ci_term")
                rows.append(rec)
                if point is not None:
                    add_test(
                        "frontier", f"{fold}|{v['vname']}|B0_{int(B0)}",
                        f"{fold}|{v['vname']}", cl, "log_growth",
                        summ.get("logw"), summ.get("ci_logw", [None, None]),
                        summ.get("p_two_logw"), point["n_tickets"],
                        extra=dict(fold=fold, B0=B0, arch=v["arch"], band=v["band"],
                                   prob=v["prob"], kelly=v.get("kelly"), K=v.get("K"),
                                   exec_mode=v.get("exec_mode"),
                                   dates=point["n_dates"], games=point["n_gids"],
                                   term=summ.get("term"), median_term=summ.get("median_term"),
                                   p_ruin=summ.get("p_ruin"), p_1m=summ.get("p_1m"),
                                   roi=summ.get("roi"), ci_roi=summ.get("ci_roi"),
                                   p95_mdd=summ.get("p95_mdd")))
    # collapse cluster rows into compact frontier list
    by_key = {}
    for r in rows:
        k = (r["fold"], r["variant"], r["B0"])
        e = by_key.setdefault(k, {"fold": r["fold"], "variant": r["variant"],
                                  "arch": r["arch"], "band": r["band"],
                                  "prob": r["prob"], "kelly": r.get("kelly"),
                                  "K": r.get("K"), "exec_mode": r.get("exec_mode"),
                                  "B0": r["B0"]})
        if r["cluster"] == "date":
            e.update({
                "status": r.get("status"), "n_tickets": r.get("n_tickets"),
                "n_dates": r.get("n_dates"), "n_gids": r.get("n_gids"),
                "n_bets": r.get("n_bets"), "term": r.get("term"),
                "logw": r.get("logw"), "growth_per_ticket": r.get("growth_per_ticket"),
                "mdd": r.get("mdd"), "roi": r.get("roi"),
                "p_ruin": r.get("p_ruin"), "median_term": r.get("median_term"),
                "p_1m": r.get("p_1m"), "p95_mdd": r.get("p95_mdd"),
                "ci_logw_date": r.get("ci_logw"), "ci_roi_date": r.get("ci_roi"),
                "ci_term_date": r.get("ci_term"),
                "p_two_logw_date": r.get("p_two_logw"),
                "p_two_roi_date": r.get("p_two_roi"),
            })
        else:
            e.update({"ci_logw_gid": r.get("ci_logw"), "ci_roi_gid": r.get("ci_roi"),
                      "ci_term_gid": r.get("ci_term"),
                      "p_two_logw_gid": r.get("p_two_logw"),
                      "p_two_roi_gid": r.get("p_two_roi")})
    return list(by_key.values())


def f3_ticket_roi_tests(fold_legs, rho_map):
    """F3 architecture-level ticket ROI arms (per-ticket net return)."""
    recs = []
    for band in BANDS:
        lo, hi = BANDS[band]
        # candidate single tickets
        for prob in ("MODEL",):
            pcol = "p_model"
            singles = build_single_tickets(fold_legs, band, pcol, TAU)
            chains = {K: build_chain_tickets(fold_legs, band, pcol, K, TAU) for K in ROLL_K}
            stacks = {}
            for K in STACK_K:
                for ex in ("TAKER", "RFQ_H29"):
                    stacks[(K, ex)] = build_stack_tickets(
                        fold_legs, band, pcol, K, ex,
                        rho_map.get("player", 0.30), rho_map.get("game", 0.25), TAU)
            families = [
                ("SINGLE", singles, "kelly"),
                *[(f"ROLLOVER_K{K}", chains[K], "chain") for K in ROLL_K],
                *[(f"STACK_K{K}_{ex}", stacks[(K, ex)], "kelly")
                  for K in STACK_K for ex in ("TAKER", "RFQ_H29")],
            ]
            for name, tickets, kind in families:
                if len(tickets) < 5:
                    recs.append(dict(band=band, arm=name, status="too_few",
                                     n=int(len(tickets))))
                    continue
                rets, gids, dates = [], [], []
                for t in tickets:
                    if kind == "chain":
                        js = [float(a) + float(fee_cont(a)) for (a, _) in t["steps"]]
                        all_win = all(yy for (_, yy) in t["steps"])
                        r = (float(np.prod([1.0 / j for j in js])) - 1.0) if all_win else -1.0
                    else:
                        c = float(t["c_eff"])
                        r = (1.0 / c - 1.0) if int(t["y"]) == 1 else -1.0
                    rets.append(r)
                    gids.append(str(t["gid"]))
                    dates.append(str(t["date"]))
                rets = np.asarray(rets, float)
                g = cluster_boot_mean(rets, np.asarray(gids), B=B, seed=SEED + 31000 + len(TESTS))
                dt = cluster_boot_mean(rets, np.asarray(dates), B=B, seed=SEED + 32000 + len(TESTS))
                rec = dict(band=band, arm=name, n=int(len(rets)),
                           games=int(len(set(gids))), dates=int(len(set(dates))),
                           mean_ticket_roi=fmt(float(rets.mean()), 6),
                           ci_gid=[fmt(g["ci"][0], 6), fmt(g["ci"][1], 6)],
                           ci_date=[fmt(dt["ci"][0], 6), fmt(dt["ci"][1], 6)],
                           p_two_gid=fmt(g["p_two"], 8), p_two_date=fmt(dt["p_two"], 8),
                           hit=fmt(float(np.mean(rets > -0.999)), 5))
                recs.append(rec)
                armlab = f"F3TICKET|{band}|{name}"
                fam = f"f3_ticket_roi|{band}|{name}"
                add_test("f3", fam, armlab, "gid", "ticket_roi", float(rets.mean()),
                         g["ci"], g["p_two"], len(rets),
                         extra=dict(dates=int(len(set(dates))), games=int(len(set(gids))),
                                    band=band, metric="ticket_roi"))
                add_test("f3", fam, armlab, "date", "ticket_roi", float(rets.mean()),
                         dt["ci"], dt["p_two"], len(rets),
                         extra=dict(dates=int(len(set(dates))), games=int(len(set(gids))),
                                    band=band, metric="ticket_roi"))
    return recs


# ---------------------------------------------------------------------------
# Maker simulation (Guardrail 3)
# ---------------------------------------------------------------------------
def _maker_cell_summary(st):
    if st is None:
        return None
    p = st["point"]
    return dict(
        n=int(p.get("n", 0)), n_fill=int(p.get("n_fill", 0)),
        fill_rate=fmt(p.get("fill_rate"), 5), y_all=fmt(p.get("y_all"), 5),
        y_fill=fmt(p.get("y_fill"), 5), y_unfilled=fmt(p.get("y_unfilled"), 5),
        adverse_vs_all=fmt(p.get("adverse_vs_all"), 5),
        adverse_vs_unfilled=fmt(p.get("adverse_vs_unfilled"), 5),
        roi_fill_ceil=fmt(p.get("roi_fill_ceil"), 6),
        ci_gid_adverse=st.get("ci_gid", {}).get("adverse_vs_all"),
        ci_date_adverse=st.get("ci_date", {}).get("adverse_vs_all"),
        ci_gid_roi_fill=st.get("ci_gid", {}).get("roi_fill_ceil"),
        ci_date_roi_fill=st.get("ci_date", {}).get("roi_fill_ceil"),
        p_roi_fill_le0=fmt(st.get("ci_gid", {}).get("p_roi_fill_pos"), 6),
    )


def run_maker_and_shadow(f3):
    out = {"shadow_sim": {}, "f3_maker": {}}
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_sim"]["rows"] = int(len(sh))
        out["shadow_sim"]["dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        out["shadow_sim"]["n_dates"] = int(sh["slate_date"].nunique())
        out["shadow_sim"]["series_counts"] = sh["series"].value_counts().to_dict()
        cells = {}
        for band_name, (lo, hi) in BANDS.items():
            banda = sh[(sh["ask"] >= lo) & (sh["ask"] <= hi)].copy()
            out["shadow_sim"][f"band_{band_name}_rows"] = int(len(banda))
            out["shadow_sim"][f"band_{band_name}_dates"] = int(banda["slate_date"].nunique()) if len(banda) else 0
            band_cells = {}
            for policy, Lcol, Fcol in (("bid", "L_bid", "fill_bid"),
                                       ("bid1c", "L_1c", "fill_1c")):
                st = ms.cell_stats(banda, Lcol, Fcol, B=B,
                                   seed=SEED + (17 if policy == "bid1c" else 3),
                                   include_date=True) if len(banda) else None
                band_cells[policy] = _maker_cell_summary(st)
                if st is not None:
                    p = st["point"]
                    for cl, ckey in (("gid", "ci_gid"), ("date", "ci_date")):
                        ci = st.get(ckey, {}).get("adverse_vs_all", [None, None])
                        # diagnostic maker test (not gate eligible: <15 dates)
                        add_test("f3_maker", f"shadow|{band_name}|{policy}",
                                 f"SHADOW|{band_name}|{policy}", cl, "adverse_vs_all",
                                 p.get("adverse_vs_all"), ci,
                                 st.get("ci_gid", {}).get("p_roi_fill_pos"), p.get("n_fill", 0),
                                 extra=dict(band=band_name, dates=int(banda["slate_date"].nunique()),
                                            gate_eligible=False))
            cells[band_name] = band_cells
        out["shadow_sim"]["band_cells"] = cells
        # matched F3 tickers (diagnostic)
        if len(f3) and len(sh):
            keys = set(zip(f3["ticker"].astype(str), f3["side_l"].astype(str)))
            sh["key"] = list(zip(sh["ticker"].astype(str), sh["side"].astype(str).str.lower()))
            shm = sh[sh["key"].isin(keys)].copy()
            out["shadow_sim"]["signal_matched_rows"] = int(len(shm))
            out["shadow_sim"]["signal_matched_dates"] = int(shm["slate_date"].nunique()) if len(shm) else 0
            if len(shm) >= 20:
                st = ms.cell_stats(shm, "L_1c", "fill_1c", B=B, seed=SEED + 29, include_date=True)
                out["shadow_sim"]["signal_matched_cells"] = _maker_cell_summary(st)
        out["shadow_sim"]["gate_note"] = (
            "shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); maker simulation is "
            "diagnostic only and never used for an EDGE claim. Strict min ask <= L pre-tip fill rule.")
    except Exception as e:
        out["shadow_sim"]["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp prediction CSV deleted after)
# ---------------------------------------------------------------------------
def frozen_eval(primary_pdf):
    fsum, blind = {"status": "not_run"}, None
    try:
        if primary_pdf is None or len(primary_pdf) < 50:
            return {"status": "insufficient_rows",
                    "rows": int(0 if primary_pdf is None else len(primary_pdf))}, None
        WORK.mkdir(parents=True, exist_ok=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(primary_pdf["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(primary_pdf["p_market"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "p_model": pd.to_numeric(primary_pdf["p_model"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "date": primary_pdf["date"].astype(str).to_numpy(),
            "gid": primary_pdf["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": primary_pdf["ticker"].astype(str).to_numpy(),
            "series": primary_pdf["series"].astype(str).to_numpy(),
        })
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        cpath = WORK / "tmp_claimed.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", "FBQ-535", "--variant-id", "F3_POOL_M_CAL_all_35_89",
               "--family", "fbq535_ticket_assembly_logwealth",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--bootstrap", str(B), "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        fsum = {"status": "ran", "rows": int(len(pdf)), "rc": r.returncode,
                "stderr_tail": (r.stderr or "")[-300:]}
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee",
                    "roi_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            try:
                json.dump({"frozen_eval_claim": fsum["metrics"]}, open(cpath, "w"))
                cb = [sys.executable, str(BLIND), "--preds", str(tmp_csv),
                      "--claimed", str(cpath), "--claims-path", "frozen_eval_claim",
                      "--tol", "0.01", "--min-n", "40", "--stake", "contract",
                      "--liquidity", "taker", "--json"]
                rb = subprocess.run(cb, capture_output=True, text=True)
                try:
                    bj = json.loads(rb.stdout)
                    blind = {"result": bj.get("result", "UNKNOWN"), "rc": rb.returncode}
                except Exception:
                    blind = {"rc": rb.returncode, "tail": (rb.stdout or rb.stderr)[-300:]}
            except Exception as e:
                blind = {"error": str(e)}
        for p in (tmp_csv, outj, cpath):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        fsum["blind"] = blind
    except Exception as e:
        fsum["error"] = str(e)
    return fsum, blind


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def find_test(part=None, arm=None, cluster=None, metric=None, fold=None, band=None):
    out = []
    for t in TESTS:
        if part is not None and t.get("part") != part:
            continue
        if arm is not None and t.get("arm") != arm:
            continue
        if cluster is not None and t.get("cluster") != cluster:
            continue
        if metric is not None and t.get("metric") != metric:
            continue
        if fold is not None and t.get("fold") != fold:
            continue
        if band is not None and t.get("band") != band:
            continue
        out.append(t)
    return out


def test_pass(t):
    if t is None or t.get("bh_q") is None:
        return False
    q = float(t["bh_q"])
    lo, hi = t.get("ci_low"), t.get("ci_high")
    if lo is None or hi is None:
        return False
    return bool(q <= 0.05 and float(hi) < 0.0)


def evaluate_gates(cov):
    hist_cells = []
    hist_arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "hist"))
    for arm in hist_arms:
        arm_base = arm.split("|")[0]
        bands = sorted(set(t.get("band") for t in TESTS
                           if t.get("part") == "hist" and t.get("arm") == arm))
        for band in bands:
            ok_all = True
            for clname in ("gid", "date"):
                for metric in ("delta_brier", "delta_log_loss"):
                    for fold in ("F1", "F2"):
                        t = find_test(part="hist", arm=arm, cluster=clname,
                                      metric=metric, fold=fold, band=band)
                        if not (t is not None and test_pass(t)):
                            ok_all = False
            if ok_all:
                hist_cells.append(dict(arm=arm, arm_base=arm_base, band=band,
                                       basis="both_metrics_both_folds_both_clusters"))
    hist_loose = []
    for arm in hist_arms:
        for band in sorted(set(t.get("band") for t in TESTS
                               if t.get("part") == "hist" and t.get("arm") == arm)):
            for clname in ("gid", "date"):
                for metric in ("delta_brier", "delta_log_loss"):
                    ok = all(test_pass(find_test(part="hist", arm=arm, cluster=clname,
                                                 metric=metric, fold=f, band=band))
                             for f in ("F1", "F2"))
                    if ok:
                        hist_loose.append(dict(arm=arm, band=band, cluster=clname, metric=metric))
    # F3 ROI pass arms (leg + ticket)
    f3_arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "f3" and
                         t.get("metric") in ("roi_post_fee", "ticket_roi")))
    f3_pass, f3_all = [], []
    for arm in f3_arms:
        tg = next((t for t in TESTS if t.get("part") == "f3" and t.get("arm") == arm
                   and t.get("cluster") == "gid"), None)
        td = next((t for t in TESTS if t.get("part") == "f3" and t.get("arm") == arm
                   and t.get("cluster") == "date"), None)
        dates = int(max((tg or {}).get("dates", 0), (td or {}).get("dates", 0)))
        metric = (tg or td or {}).get("metric")
        ok_g = bool(tg is not None and tg.get("bh_q") is not None and float(tg["bh_q"]) <= 0.05
                    and tg.get("ci_low") is not None and float(tg["ci_low"]) > 0)
        ok_d = bool(td is not None and td.get("bh_q") is not None and float(td["bh_q"]) <= 0.05
                    and td.get("ci_low") is not None and float(td["ci_low"]) > 0)
        ok = bool(ok_g and ok_d and dates >= MIN_ET_DATES)
        rec = dict(arm=arm, metric=metric, n=(tg or {}).get("n"), dates=dates,
                   point=(tg or {}).get("point"),
                   ci_gid=[(tg or {}).get("ci_low"), (tg or {}).get("ci_high")],
                   ci_date=[(td or {}).get("ci_low"), (td or {}).get("ci_high")],
                   bh_q_gid=(tg or {}).get("bh_q"), bh_q_date=(td or {}).get("bh_q"),
                   pass_gate=ok)
        f3_all.append(rec)
        if ok:
            f3_pass.append(arm)
    hist_pass = len(hist_cells) > 0
    edge = bool(hist_pass and len(f3_pass) > 0)
    deployable = bool(hist_pass or len(f3_pass) > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    return dict(verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable,
                hist_pass=hist_pass, hist_pass_cells=hist_cells,
                hist_loose_cells=hist_loose, f3_roi_pass_arms=f3_pass,
                f3_roi_arms=f3_all,
                gate_definitions={
                    "EDGE": ("F1 & F2 OOS Brier/log-loss beat B1_market_close on BOTH gid and ET-date "
                             "clustered CI<0 with BH q<=0.05 AND positive net-of-fee real-ask taker ROI "
                             "on 15+ ET date F3 (both clusters CI>0, BH q<=0.05)"),
                    "DEPLOYABLE_FIX": ("Strict historical pass (both metrics, both folds F1&F2, both gid "
                                       "and date clusters, BH q<=0.05) or fill-conditional AS reduction "
                                       "with BH q<=0.05"),
                })


# ---------------------------------------------------------------------------
# Report helpers
# ---------------------------------------------------------------------------
def _mdt(v, nd=4):
    if v is None:
        return "NA"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_mdt(x, nd) for x in v) + "]"
    try:
        if isinstance(v, (bool, np.bool_)):
            return str(bool(v))
        x = float(v)
        if not np.isfinite(x):
            return "NA"
        if x != 0 and (abs(x) < 10 ** (-nd) or abs(x) >= 10 ** 5):
            return f"{x:.3e}"
        return f"{x:.{nd}f}"
    except Exception:
        return str(v)


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def guard_out_path(p):
    try:
        rel = str(p.relative_to(ROOT))
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0 and p.exists():
            q = p.with_name(p.stem + "_v2" + p.suffix)
            log(f"no-overwrite guard: {p.name} is git-tracked, writing {q.name}")
            return q
    except Exception:
        pass
    return p


def append_master(summary_lines):
    marker = "## FBQ-535 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if marker in txt:
            log("MASTER_FINDINGS already contains FBQ-535 summary; append skipped")
            return False
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + marker + " (2026-12-25)\n" + "\n".join(summary_lines) + "\n")
        log("MASTER_FINDINGS appended 5-line FBQ-535 summary")
        return True
    except Exception as e:
        log(f"MASTER append error: {e}")
        return False


def pareto_frontier(frontier_rows, fold, B0):
    pts = [r for r in frontier_rows
           if r["fold"] == fold and float(r["B0"]) == float(B0)
           and r.get("status") == "ok" and r.get("prob") == "MODEL"
           and r.get("n_tickets", 0) >= 5 and r.get("p_ruin") is not None
           and r.get("logw") is not None]
    if not pts:
        return []
    # maximize logw, minimize p_ruin
    out = []
    for r in pts:
        dominated = False
        for o in pts:
            if o is r:
                continue
            if o["logw"] >= r["logw"] and o["p_ruin"] <= r["p_ruin"] and (
                    o["logw"] > r["logw"] or o["p_ruin"] < r["p_ruin"]):
                dominated = True
                break
        if not dominated:
            out.append(r)
    return sorted(out, key=lambda r: r["logw"], reverse=True)


def main():
    global LIB
    log("FBQ-535 ticket-assembly log-wealth frontier study starting")
    LIB = build_c_lib()
    WORK.mkdir(parents=True, exist_ok=True)
    audits = {"odds_hist": audit_sqlite(), "realvig": audit_realvig()}
    h29 = load_h29()
    log(f"H29 cut: sub25_median={h29['sub25_median']:.4f} ci={h29['sub25_ci']} strata={h29.get('strata')}")

    res_map, res_rows, res_settled, res_dates = load_results_map()
    cov = f3_coverage(res_rows, res_settled, res_dates)
    log(f"F3 coverage: quote_rows={cov['quote_time_log_rows']:,} unique_tickers={cov['unique_tickers']:,} "
        f"game_et_dates={cov['game_et_dates']} results_rows={cov['results_rows']:,} "
        f"results_settled={cov['results_settled_yes_no']:,} gate={cov['gate_pass']}")

    # ---- historical panel + WF eval ----
    hist = load_hist_panel()
    log(f"hist panel rows={len(hist)} sports={hist['sport'].value_counts().to_dict()} "
        f"seasons={hist['season'].value_counts().to_dict()} "
        f"sources={hist['price_source'].value_counts().to_dict()} "
        f"translated_used={int((hist['price_source']=='translated_main_fair').sum())}")
    hist_rows, pred_frames, creative_rows = eval_hist(hist)
    log(f"hist WF done: rows={len(hist_rows)} pred_frames={ {k: len(v) for k,v in pred_frames.items()} }")

    # ---- F3 panel ----
    om = build_f3_outcome_maps()
    f3 = load_f3_real_ask_panel(res_map, om)
    f3, f3_model_info = fit_pooled_f3(hist, f3) if len(f3) else (pd.DataFrame(), {})
    log(f"F3 scored rows={len(f3)} dates={0 if not len(f3) else f3['date'].nunique()} "
        f"games={0 if not len(f3) else f3['gid'].nunique()}")
    f3_calib = f3_calibration_tests(f3) if len(f3) else []
    f3_roi = f3_leg_roi_arms(f3) if len(f3) else []
    log(f"F3 leg ROI arms: {json.dumps([{k: r.get(k) for k in ('band','arm','n','roi_post_fee','roi_ci_gid','roi_ci_date')} for r in f3_roi])}")

    # ---- frontier folds ----
    rho_all = estimate_stack_rho(hist)
    log(f"stack rho (all hist): {rho_all}")
    fold_legs = {}
    for fold in ("F1", "F2"):
        if fold in pred_frames:
            d = pred_frames[fold].copy()
            fold_legs[fold] = d
    if len(f3):
        f3_legs = f3.copy()
        f3_legs["group"] = f3_legs["series"].astype(str)
        fold_legs["F3"] = f3_legs
    frontier_rows = []
    f3_ticket = []
    for fold in ("F1", "F2", "F3"):
        if fold not in fold_legs:
            continue
        legs = fold_legs[fold]
        # rho estimated from causal training data (historical folds)
        if fold == "F1":
            rho_map = estimate_stack_rho(hist[hist["season"].isin(["2023-24"])])
        elif fold == "F2":
            rho_map = estimate_stack_rho(hist[hist["season"].isin(["2023-24", "2024-25"])])
        else:
            rho_map = rho_all
        log(f"fold {fold}: legs={len(legs)} dates={legs['date'].nunique()} gids={legs['gid'].nunique()} rho={rho_map}")
        variants = frontier_for_fold(fold, legs, rho_map, SEED)
        log(f"fold {fold}: variants={len(variants)} ticket_counts=" +
            json.dumps({v["vname"]: len(v["tickets"]) for v in variants
                        if v["prob"] == "MODEL" and v["vname"].endswith("K0.50|MODEL") or
                        (v["arch"] == "ROLLOVER" and v["prob"] == "MODEL")}))
        rows = run_frontier(fold, variants, dict(tag=fold))
        frontier_rows.extend(rows)
        if fold == "F3":
            f3_ticket = f3_ticket_roi_tests(legs, rho_map)
            log(f"F3 ticket ROI arms: {json.dumps([{k: r.get(k) for k in ('band','arm','status','n','mean_ticket_roi','ci_date')} for r in f3_ticket])}")

    maker_res = run_maker_and_shadow(f3) if len(f3) else {"shadow_sim": {"error": "no F3"}}

    apply_multiplicity()
    gates = evaluate_gates(cov)
    log(f"GATES: verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"hist_pass={gates['hist_pass']} hist_cells={len(gates['hist_pass_cells'])} "
        f"f3_pass={gates['f3_roi_pass_arms']}")

    # frozen evaluator on primary F3 union band panel
    primary = None
    if len(f3):
        prim = f3[(f3["ask"] >= 0.35) & (f3["ask"] <= 0.89)].copy()
        if len(prim) >= 50:
            primary = prim
    frozen, blind = frozen_eval(primary)
    log(f"frozen/blind: {frozen.get('status')} rows={frozen.get('rows')} blind={frozen.get('blind')}")

    # ---- summaries ----
    hist_ok = [r for r in hist_rows if r.get("status") == "ok"]
    best_b = sorted([r for r in hist_ok if r.get("delta_brier") is not None],
                    key=lambda r: r["delta_brier"])[:12]
    best_ll = sorted([r for r in hist_ok if r.get("delta_log_loss") is not None],
                     key=lambda r: r["delta_log_loss"])[:12]
    pvals = [float(t["p_two"]) for t in TESTS if t.get("p_two") is not None]
    qvals = [float(t["bh_q"]) for t in TESTS if t.get("bh_q") is not None]
    hvals = [float(t["holm_p"]) for t in TESTS if t.get("holm_p") is not None]
    mult = dict(tests_total=len(TESTS), bh_le_05=int(sum(q <= 0.05 for q in qvals)),
                holm_le_05=int(sum(h <= 0.05 for h in hvals)), B=B,
                clustering="game (gid) and ET slate_date",
                note=("BH/Holm applied globally across all formal hist + creative + F3 calib/ROI + "
                      "frontier log-growth + diagnostic maker cells"))
    # frontier compact (MODEL primary) for report
    frontier_model = [r for r in frontier_rows if r.get("prob") == "MODEL"]
    frontier_b1 = [r for r in frontier_rows if r.get("prob") == "B1"]
    pareto = {}
    for fold in ("F1", "F2", "F3"):
        for B0 in BANKROLLS:
            pf = pareto_frontier(frontier_rows, fold, B0)
            if pf:
                pareto[f"{fold}|B0_{int(B0)}"] = [
                    {k: r.get(k) for k in ("variant", "arch", "band", "K", "exec_mode",
                                           "kelly", "B0", "n_tickets", "n_dates",
                                           "logw", "growth_per_ticket", "p_ruin",
                                           "median_term", "p_1m", "roi", "ci_logw_date",
                                           "ci_logw_gid")} for r in pf[:12]]
    # H29 cut sensitivity (F3 & F2 best stacks recompute cut grid is reported via cut surface)
    h29_sensitivity = dict(
        sub25_cut_median=fmt(h29["sub25_median"], 6),
        sub25_cut_ci95=[fmt(x, 6) for x in h29["sub25_ci"]],
        strata_medians={k: fmt(v, 6) for k, v in h29.get("strata", {}).items()},
        H_M2_coef=[fmt(x, 6) for x in (h29.get("H_M2") or [])],
        note=("Effective RFQ combo price = clip(p_joint * cut, 0.001, 0.999) + exact ceil taker fee; "
              "M = 1/prod(leg asks); sub-25x empirical cut median 1.0854 (CI 1.0276-1.1788); "
              "H_M2 surface used at M>=25. Sensitivity: cut=1.0 (no RFQ tax) bracketed by CI."),
    )
    # Frontier table slices
    def pick(fold, arch, band=None, prob="MODEL", B0=100.0):
        out = []
        for r in frontier_rows:
            if r["fold"] != fold or r["arch"] != arch or r["prob"] != prob:
                continue
            if band is not None and r["band"] != band:
                continue
            if float(r["B0"]) != float(B0):
                continue
            out.append(r)
        return out

    verdict = gates["verdict"]
    output = dict(
        study=dict(id="FBQ-535", slug=STEM,
                   title="Ticket-Assembly Breakthrough: Exact $10->$1M Log-Wealth Frontier Comparing Singles, Zero-RFQ Rollovers & 2-3 Leg Positive-Corr Stacks",
                   date="2026-12-25", research_only=True, live_wiring=False,
                   baseline="B1_market_close (real-vig devigged close / real Kalshi ask)",
                   fee_schedule="exact Kalshi ceil fees (taker 0.07)",
                   bootstrap_B=B, seed=SEED, bankroll_tiers=BANKROLLS,
                   bands={k: list(v) for k, v in BANDS.items()}),
        verdict=gates,
        audits=audits,
        h29=dict(surface=h29_sensitivity, sanity=h29.get("h29_sanity")),
        f3_coverage=cov,
        hist_panel_summary=dict(rows=int(len(hist)),
                                sports=hist["sport"].value_counts().to_dict(),
                                seasons=hist["season"].value_counts().to_dict(),
                                sources=hist["price_source"].value_counts().to_dict(),
                                translated_main_fair_used=0,
                                rest_notes="main line per (sport,date,gid,entity,market,side); Nov 28-29 excluded"),
        hist_results=hist_rows,
        hist_best=dict(best_delta_brier=best_b, best_delta_log_loss=best_ll),
        hist_creative=creative_rows,
        f3_model_info=f3_model_info,
        f3_panel_summary=dict(
            rows=int(len(f3)),
            unique_tickers=int(f3["ticker"].nunique()) if len(f3) else 0,
            games=int(f3["gid"].nunique()) if len(f3) else 0,
            dates=int(f3["date"].nunique()) if len(f3) else 0,
            bands={bn: int(((f3["ask"] >= lo) & (f3["ask"] <= hi)).sum())
                   for bn, (lo, hi) in BANDS.items()} if len(f3) else {},
            sport_market={f"{sp}|{mt}": int(len(sub)) for (sp, mt), sub in
                          (f3.groupby(["sport", "market_type"]) if len(f3) else [])},
            outcome_sources=f3["outcome_src"].value_counts().to_dict() if len(f3) else {},
        ),
        f3_calibration=f3_calib,
        f3_taker_arms=f3_roi,
        f3_ticket_arms=f3_ticket,
        stack_rho=dict(all_hist=rho_all),
        frontier=frontier_rows,
        frontier_pareto=pareto,
        maker=maker_res,
        frozen_evaluator=frozen,
        multiplicity=mult,
        tests=TESTS,
        guardrails=dict(
            translated_main_fair_used=0,
            et_slate_date_joins=True,
            nov28_29_excluded=True,
            f3_real_kalshi_asks=True,
            exact_ceil_fees=True,
            discrete_dollar_integer_rounding=True,
            dnp_excluded=True,
            shadow_maker_sim_ran=bool(maker_res.get("shadow_sim", {}).get("rows")),
            shadow_maker_sim_dates=maker_res.get("shadow_sim", {}).get("n_dates"),
            shadow_maker_sim_gate_note="10 ET dates < 15-date F3 gate => diagnostic only",
        ),
    )
    out_json = guard_out_path(OUT_JSON)
    out_md = guard_out_path(REPORT)
    json.dump(sanitize(output), open(out_json, "w"), indent=2)
    log(f"wrote {out_json.name}")

    # ---- markdown report ----
    lines = []
    lines.append("# FBQ-535 — Ticket-Assembly Breakthrough: Exact $10->$1M Log-Wealth Frontier")
    lines.append("")
    lines.append(f"Generated: {pd.Timestamp.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC | Seed: {SEED} | Bootstrap B={B}")
    lines.append("")
    lines.append("## Verdict")
    lines.append(f"- **{verdict}**")
    lines.append(f"- EDGE gate: `{gates['EDGE']}` | DEPLOYABLE FIX gate: `{gates['DEPLOYABLE_FIX']}`")
    lines.append(f"- Historical strict B1-beating cells (both metrics/folds/clusters): `{len(gates['hist_pass_cells'])}`")
    lines.append(f"- Historical loose cells (either metric, both folds, one cluster): `{len(gates['hist_loose_cells'])}` — not gate-qualified")
    lines.append(f"- F3 positive net-fee taker/ticket pass arms: `{gates['f3_roi_pass_arms']}`")
    lines.append("")
    lines.append("## Data & Guardrails")
    lines.append(f"- F3 coverage gate: pass=`{cov['gate_pass']}` (quote_time_log rows={cov['quote_time_log_rows']:,}, "
                 f"unique tickers={cov['unique_tickers']:,}, game ET dates={cov['game_et_dates']}, "
                 f"snapshot ET dates={cov['snapshot_et_dates']}; results.jsonl rows={cov['results_rows']:,}, "
                 f"settled={cov['results_settled_yes_no']:,}, ET dates={cov['results_et_dates']}); Nov 28-29 excluded rows={cov['nov28_29_rows_excluded']}.")
    lines.append(f"- `translated_main_fair` rows used in any claim: 0. Historical real-vig sources: {output['hist_panel_summary']['sources']}; "
                 "F3 uses real Dec-2026 Kalshi asks (ask 35-89c entry panel, spread<=0.05, exact ceil taker fee, DNP excluded).")
    lines.append(f"- Historical panel rows={len(hist)}, seasons={output['hist_panel_summary']['seasons']}, sports={output['hist_panel_summary']['sports']}. "
                 "Nov 28-29 excluded; main line per market/side; NCAAB enriched with strictly-prior CBB team-box rolling features.")
    lines.append(f"- F3 real-ask scored panel: rows={output['f3_panel_summary']['rows']}, unique tickers={output['f3_panel_summary']['unique_tickers']}, "
                 f"games={output['f3_panel_summary']['games']}, ET dates={output['f3_panel_summary']['dates']}, "
                 f"bands={output['f3_panel_summary']['bands']}, sources={output['f3_panel_summary']['outcome_sources']}.")
    lines.append(f"- MLB: no local multi-season MLB parquet/box-score table found (only data/lists text files); F1/F2/F3 cover NBA/NCAAB/NHL/NFL.")
    lines.append(f"- H29 RFQ cut surface: sub-25x median cut={h29_sensitivity['sub25_cut_median']} CI={h29_sensitivity['sub25_cut_ci95']}; strata={h29_sensitivity['strata_medians']}.")
    lines.append("")
    lines.append("## Historical Walk-Forward OOS vs B1_market_close (real-vig only)")
    lines.append("F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap asserted. "
                 "M_CAL = L2 logistic residual on logit(B1) + strictly pre-tip sport features + creative t27_* interactions.")
    rows_tbl = []
    for r in hist_ok:
        if r.get("group") is None:
            continue
        if r.get("group") in ("POOLED",) or int(r.get("n_test", 0)) >= 100:
            rows_tbl.append([r.get("group"), r.get("fold"), r.get("band"), r.get("n_test"),
                             _mdt(r.get("base_brier")), _mdt(r.get("delta_brier")),
                             _mdt(r.get("base_log_loss")), _mdt(r.get("delta_log_loss"))])
    lines.append(md_table(["group", "fold", "band", "n", "B1_brier", "dBrier", "B1_LL", "dLL"], rows_tbl[:90]))
    lines.append("")
    if best_b:
        lines.append("Best historical delta Brier cells: " + "; ".join(
            f"{r.get('group')}|{r.get('fold')}|{r.get('band')} dB={_mdt(r.get('delta_brier'))} (n={r.get('n_test')})"
            for r in best_b[:6]))
        lines.append("Best historical delta log-loss cells: " + "; ".join(
            f"{r.get('group')}|{r.get('fold')}|{r.get('band')} dLL={_mdt(r.get('delta_log_loss'))} (n={r.get('n_test')})"
            for r in best_ll[:6]))
    lines.append("")
    lines.append("## Creative t2735u Candidate Variables")
    lines.append("- Added strictly pre-tip creative interactions: " + ", ".join(CREATIVE_FEATS) + ".")
    lines.append("- Ablation (M_CAL full vs M_CAL base without creative) formal tests: part=`hist_creative`; see JSON.")
    lines.append("")
    lines.append("## F3 Dec-2026 Real Kalshi Ask Calibration & Taker ROI")
    lines.append(md_table(["band", "n", "dates", "B1_brier", "model_brier", "dBrier", "B1_LL", "model_LL", "dLL"],
                          [[r["band"], r["n"], r["dates"], _mdt(r["base_brier"]), _mdt(r["model_brier"]),
                            _mdt(r["delta_brier"]), _mdt(r["base_log_loss"]), _mdt(r["model_log_loss"]),
                            _mdt(r["delta_log_loss"])] for r in f3_calib]))
    lines.append("")
    lines.append(md_table(["band", "arm", "n", "games", "dates", "hit", "mean_ask", "roi_post_fee", "CI_gid", "CI_date"],
                          [[r.get("band"), r.get("arm"), r.get("n"), r.get("games"), r.get("dates"),
                            _mdt(r.get("hit")), _mdt(r.get("mean_ask")), _mdt(r.get("roi_post_fee")),
                            _mdt(r.get("roi_ci_gid")), _mdt(r.get("roi_ci_date"))] for r in f3_roi]))
    lines.append("")
    lines.append("### F3 Architecture Ticket ROI (per-ticket net return; MODEL-selected)")
    if f3_ticket:
        lines.append(md_table(["band", "arm", "n", "games", "dates", "hit", "mean_ticket_roi", "CI_gid", "CI_date", "status"],
                              [[r.get("band"), r.get("arm"), r.get("n"), r.get("games"), r.get("dates"),
                                _mdt(r.get("hit")), _mdt(r.get("mean_ticket_roi")), _mdt(r.get("ci_gid")),
                                _mdt(r.get("ci_date")), r.get("status", "ok")] for r in f3_ticket]))
    else:
        lines.append("- No F3 architecture tickets produced.")
    lines.append("")
    lines.append("## Ticket-Assembly Log-Wealth Frontier ($10/$25/$100/$1k; discrete $1 integer contracts; exact ceil fees)")
    lines.append("Simulation: chronological ticket sequence per fold; fractional-Kelly singles (0.25/0.50/1.00), all-in K=2-4 zero-RFQ rollovers, "
                 "2-3 leg positively correlated stacks (Gaussian copula rho by train-estimated type; TAKER parity vs RFQ_H29 cut). "
                 "Bootstrap B=2000 gid- and ET-date-clustered; ruin = bankroll ever < $1; logw = ln(max(W_end,$1e-9)/B0).")
    lines.append("")
    for fold in ("F1", "F2", "F3"):
        for B0 in BANKROLLS:
            sel = [r for r in frontier_model if r["fold"] == fold and float(r["B0"]) == float(B0)
                   and r.get("status") == "ok"]
            if not sel:
                continue
            lines.append(f"### {fold} | B0=${int(B0)} (MODEL-selected; top rows by logw, n_tickets>=5)")
            sel_sorted = sorted(sel, key=lambda r: (r.get("logw") if r.get("logw") is not None else -99), reverse=True)
            tbl = []
            for r in sel_sorted[:14]:
                tbl.append([r.get("variant"), r.get("n_tickets"), r.get("n_dates"),
                            _mdt(r.get("logw")), _mdt(r.get("ci_logw_date")),
                            _mdt(r.get("growth_per_ticket")), _mdt(r.get("median_term")),
                            _mdt(r.get("p_ruin")), _mdt(r.get("p_1m")),
                            _mdt(r.get("roi")), _mdt(r.get("p95_mdd"))])
            lines.append(md_table(["variant", "n", "dates", "logW", "CI_date", "logW/ticket",
                                   "median_term", "P(ruin)", "P($1M)", "ROI", "p95_maxDD"], tbl))
            lines.append("")
    lines.append("### Pareto Frontier Points (MODEL; maximize logW, minimize P(ruin); n_tickets>=5)")
    for k, pf in list(pareto.items())[:12]:
        lines.append(f"- **{k}**: " + "; ".join(
            f"{r['variant']} logW={_mdt(r.get('logw'))} P_ruin={_mdt(r.get('p_ruin'))} med={_mdt(r.get('median_term'))}"
            for r in pf[:6]))
    lines.append("")
    lines.append("### B1_market_close-driven Arms (diagnostic: market devig prob vs ask+fee yields ~zero qualifying edge)")
    b1_ok = [r for r in frontier_b1 if r.get("status") == "ok" and r.get("n_tickets", 0) > 0]
    lines.append(f"- B1 arms with >=1 ticket: {len(b1_ok)}; non-zero cells: " + "; ".join(
        f"{r['fold']}|{r['variant']}|B0={int(r['B0'])} n={r.get('n_tickets')} logW={_mdt(r.get('logw'))}"
        for r in b1_ok[:8]) if b1_ok else "- B1 arms produced 0 tickets (no positive edge vs real-vig ask+fee).")
    lines.append("")
    lines.append("## Maker Fill-Conditional Simulation (Guardrail 3, diagnostic)")
    shs = maker_res.get("shadow_sim", {})
    lines.append(f"- maker_fill_simulator.py on shadow_sim.parquet: rows={shs.get('rows')}, ET dates={shs.get('n_dates')} "
                 f"({shs.get('dates')}); matched F3 rows={shs.get('signal_matched_rows', 'NA')}.")
    lines.append(f"- Gate note: {shs.get('gate_note')}")
    lines.append(f"- band_cells: {json.dumps(shs.get('band_cells'))}")
    lines.append(f"- Fill-conditional adverse selection (`E[y|ask_crosses_bid_pretip]`) and maker ROI filled are reported "
                 "per band/policy above and in JSON; because shadow_sim has 10 ET dates (<15), no maker claim is gate-qualified.")
    lines.append("")
    lines.append("## Frozen Evaluator / Blind Recompute")
    lines.append(f"- frozen_evaluator: status={frozen.get('status')}, rows={frozen.get('rows')}, rc={frozen.get('rc')}, metrics={json.dumps(frozen.get('metrics'))}")
    lines.append(f"- blind_recompute: {json.dumps(frozen.get('blind'))}")
    lines.append("")
    lines.append("## Multiplicity")
    lines.append(f"- Formal tests={mult['tests_total']}, BH q<=0.05={mult['bh_le_05']}, Holm p<=0.05={mult['holm_le_05']}, "
                 f"B={mult['B']}, clustering={mult['clustering']}.")
    lines.append("")
    lines.append("## Why it missed")
    lines.append("- The market baseline (real-vig devigged close / real Kalshi ask) plus exact ceil taker fees and "
                 "discrete $1 contract rounding leaves no positive-edge pool: M_CAL does not beat B1_market_close on "
                 "both F1 & F2 Brier/log-loss across both clusters with BH q<=0.05, and F3 real-ask taker/ticket ROI CIs span zero. "
                 "Positive-corr copula uplift and H29 RFQ cuts cannot create growth when the per-leg fair-minus-ask gap is negative.")
    lines.append("")
    lines.append("## Next hypothesis")
    lines.append("- Collect a larger 80-89c real-ask sample and test a maker-only passive-bid router on 15+ ET dates "
                 "(needs shadow_quotes coverage >15 dates) with fill-conditional adverse selection priced in, "
                 "or find a genuinely independent pre-tip signal that beats B1_market_close on F1 & F2 before ticket assembly.")
    lines.append("")
    lines.append("## Artifacts / Guardrails")
    lines.append(f"- Script: `research/freebuff_runs/{SCRIPT.name}` (0 live wiring)")
    lines.append(f"- Metrics: `research/freebuff_runs/{out_json.name}`")
    lines.append(f"- Report: `research/freebuff_runs/{out_md.name}`")
    lines.append("- Read-only derived parquet/JSON; `data/odds_hist.db` opened `?mode=ro` audit only; zero SQLite writes; "
                 "zero `translated_main_fair` rows used; ET slate_date joins; Nov 28-29 excluded; exact ceil fees; DNP excluded; "
                 "discrete-dollar integer contracts; maker simulation via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`; "
                 "zero live wiring/API/secrets/bets/git push.")
    lines.append("")
    open(out_md, "w").write("\n".join(lines))
    log(f"wrote {out_md.name}")

    # ---- MASTER_FINDINGS 5-line summary ----
    best = best_b[0] if best_b else {}
    f3_best = sorted([r for r in f3_roi if r.get("roi_post_fee") is not None],
                     key=lambda r: r["roi_post_fee"])[-1] if any(r.get("roi_post_fee") is not None for r in f3_roi) else {}
    fr_ok = [r for r in frontier_model if r.get("status") == "ok" and r.get("prob") == "MODEL"
             and r["fold"] == "F3" and float(r["B0"]) == 100.0]
    fr_best = sorted(fr_ok, key=lambda r: (r.get("logw") if r.get("logw") is not None else -99),
                     reverse=True)[0] if fr_ok else {}
    summary = [
        f"1. **Verdict: {verdict}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); "
        f"ticket-assembly log-wealth frontier (fractional-Kelly singles 35-65c vs 80-89c, 2-4 step zero-RFQ rollovers, "
        f"2-3 leg positive-corr stacks, H29 RFQ cuts, discrete $10/$25/$100/$1k tiers); formal tests={mult['tests_total']}, "
        f"BH q<=0.05={mult['bh_le_05']}, Holm p<=0.05={mult['holm_le_05']}, B=2000 gid/ET-date clustered.",
        f"2. **Coverage/guardrails:** F3 coverage gate={cov['gate_pass']} (quote_time_log rows={cov['quote_time_log_rows']:,}, "
        f"tickers={cov['unique_tickers']:,}, game ET dates={cov['game_et_dates']}, results.jsonl rows={cov['results_rows']:,}); "
        f"hist real-vig rows={len(hist)} (translated_main_fair used=0); ET slate_date joins; Nov 28-29 excluded; exact ceil fees; DNP excluded.",
        f"3. **F1/F2 OOS vs B1_market_close (real-vig):** hist_pass={gates['hist_pass']}; best delta Brier cell="
        f"{best.get('group')}|{best.get('fold')}|{best.get('band')} dB={_mdt(best.get('delta_brier'))}, "
        f"B1_brier={_mdt(best.get('base_brier'))}; stack_rho={json.dumps(rho_all)}.",
        f"4. **F3 Dec-2026 real Kalshi asks & frontier:** F3 scored rows={len(f3)} ET dates={output['f3_panel_summary']['dates']} "
        f"games={output['f3_panel_summary']['games']}; best leg taker arm={f3_best.get('band')}|{f3_best.get('arm')} "
        f"n={f3_best.get('n')} ROI={_mdt(f3_best.get('roi_post_fee'))} CI_gid={_mdt(f3_best.get('roi_ci_gid'))}; "
        f"F3 B0=$100 best MODEL frontier={fr_best.get('variant')} logW={_mdt(fr_best.get('logw'))} "
        f"P_ruin={_mdt(fr_best.get('p_ruin'))} median_term={_mdt(fr_best.get('median_term'))}; f3_pass={gates['f3_roi_pass_arms']}; "
        f"shadow maker sim dates={shs.get('n_dates')} (<15 diagnostic only).",
        f"5. **Artifacts/guardrails:** `{SCRIPT.name}`, `{out_json.name}`, `{out_md.name}`; "
        f"frozen_evaluator status={frozen.get('status')} rows={frozen.get('rows')} blind={json.dumps(frozen.get('blind'))}; "
        f"temp prediction dumps deleted; zero live wiring/API/secrets/bets/git push.",
    ]
    append_master(summary)
    log("DONE")


if __name__ == "__main__":
    main()
