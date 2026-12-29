#!/usr/bin/env python3
"""FBQ-645: Structural Anatomy of Kalshi-vs-Sharp-Book Pricing Basis.

Research only. Zero live wiring. Reads local parquet/JSONL/DuckDB read-only
(SQLite only via file:...?mode=ro). Writes only under research/freebuff_runs/.

Design:
  * F1/F2 historical real-vig panels from fs_parlay_legs.parquet using ONLY
    consensus_main / book_contract / book_game_contract rows. translated_main_fair
    (fair == ask, zero-vig) is audited and used 0 times.
  * F3 Dec-2026 real-Kalshi panel from quote_time_log + results.jsonl with
    ET slate_date (America/New_York), spread <= 0.05, exact ceil taker fees,
    nearest-T-60 snapshot per game_key/sport, scalar/DNP excluded.
  * Basis decomposition: Kalshi_mid - Sharp_vig_free_fair. For F3 props the local
    sportsbook sharp prop consensus is absent after 2026-10-21, so the primary
    F3 price-free proxy is quote_time_log model_p (clearly disclosed, not a
    sportsbook quote). For NCAAB game total/spread/ML we also build a REAL
    sharp-book fair from data/cbb/closing_lines.parquet (DraftKings closing
    lines, de-vig for ML, Normal-implied for spread/total) and separately
    decompose Kalshi_mid - sharp_book_fair = (mid - model_p) + (model_p - sharp).
  * STD vs PROT: quote_time_log has no PROT series; real_kalshi_combos.jsonl
    leg_grades provides a descriptive ask-vs-model audit (no bid/mid) limited to
    a few Dec dates. Disclosed as descriptive only.
  * Head-to-head OOS benchmarks vs B1_market_close (F1/F2) and Kalshi mid / real
    ask (F3), clustered bootstrap B=2000 by gid and ET date, BH/Holm.
  * Maker fill-conditional diagnostic on shadow_sim.parquet via
    maker_fill_simulator.py (10 ET dates < 15 => no maker claim allowed).
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-645"
STEM = "fbq645_cal_kalshi_vs_sharp_basis_decomposition_all_sports"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq645_work"

LEGS = HERE / "fs_parlay_legs.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
RESULTS_SV = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
CBB_LINES = ROOT / "data/cbb/closing_lines.parquet"
CBB_GAMES = ROOT / "data/cbb/games.parquet"
KALSHI_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"

B_BOOT = 2000
SEED = 645001
MIN_N = 50
ET = "America/New_York"
NBA_STD_SERIES = ["KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST"]
REAL_PRICE_SOURCES = ("consensus_main", "book_contract", "book_game_contract")
REQUIRED_F3 = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS",
               "KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
               "KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME"]
PRICE_BANDS = [(0.0, 0.10, "0.00-0.10"), (0.10, 0.25, "0.10-0.25"),
               (0.25, 0.40, "0.25-0.40"), (0.40, 0.60, "0.40-0.60"),
               (0.60, 0.75, "0.60-0.75"), (0.75, 0.90, "0.75-0.90"),
               (0.90, 1.01, "0.90-1.00")]
FAV_BANDS = [(0.50, 0.60, "0.50-0.60"), (0.60, 0.70, "0.60-0.70"),
             (0.70, 0.80, "0.70-0.80"), (0.80, 0.90, "0.80-0.90"),
             (0.90, 1.01, "0.90-1.00")]
TIME_BINS = [15, 30, 45, 60, 90, 120, 210]
TIME_LABELS = ["15-30", "30-45", "45-60", "60-90", "90-120", "120-210"]
AGE_BINS = [-1e9, 5, 30, 120, 1e9]
AGE_LABELS = ["<5m", "5-30m", "30-120m", ">120m"]
SPREAD_BINS = [-1e-9, 0.011, 0.021, 0.031, 0.051]
SPREAD_LABELS = ["1c", "2c", "3c", "4-5c"]


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    return str(obj)


def fee_ceil(p):
    if not (math.isfinite(float(p)) and 0 < float(p) < 1):
        return 0.0
    return math.ceil(7.0 * float(p) * (1.0 - float(p)) - 1e-12) / 100.0


def fee_arr(p):
    return np.array([fee_ceil(x) for x in np.asarray(p, dtype=float)], dtype=float)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -40, 40)
    return 1.0 / (1.0 + np.exp(-x))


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


def _code_clusters(vals):
    codes, uniq = pd.factorize(pd.Series(vals).astype(str), sort=False)
    return np.asarray(codes, int), len(uniq)


def score_pair(y, p_mod, p_base, gid, date, seed=SEED, B=B_BOOT):
    y = np.asarray(y, float)
    p_mod = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    p_base = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    bm = (y - p_mod) ** 2
    bb = (y - p_base) ** 2
    lm = -(y * np.log(p_mod) + (1 - y) * np.log(1 - p_mod))
    lb = -(y * np.log(p_base) + (1 - y) * np.log(1 - p_base))
    bdiff = bm - bb
    ldiff = lm - lb
    out = {
        "n": int(len(y)),
        "n_games": int(pd.Series(gid).astype(str).nunique()),
        "n_dates": int(pd.Series(date).astype(str).nunique()),
        "brier_model": float(bm.mean()),
        "brier_base": float(bb.mean()),
        "ll_model": float(lm.mean()),
        "ll_base": float(lb.mean()),
        "delta_brier": float(bdiff.mean()),
        "delta_ll": float(ldiff.mean()),
    }
    for name, codes_raw, off in [("gid", gid, 11), ("date", date, 13)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_brier_{name}"] = [out["delta_brier"], out["delta_brier"]]
            out[f"ci_ll_{name}"] = [out["delta_ll"], out["delta_ll"]]
            out[f"p_brier_{name}"] = 0.5
            out[f"p_ll_{name}"] = 0.5
            continue
        sb = np.bincount(codes, weights=bdiff, minlength=C)
        sl = np.bincount(codes, weights=ldiff, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + off + len(y) % 97)
        idx = rng.integers(0, C, size=(B, C))
        den = np.maximum(cnt[idx].sum(1), 1e-12)
        db = sb[idx].sum(1) / den
        dl = sl[idx].sum(1) / den
        out[f"ci_brier_{name}"] = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))]
        out[f"ci_ll_{name}"] = [float(np.percentile(dl, 2.5)), float(np.percentile(dl, 97.5))]
        out[f"p_brier_{name}"] = float((np.sum(db >= 0) + 1) / (B + 1))
        out[f"p_ll_{name}"] = float((np.sum(dl >= 0) + 1) / (B + 1))
    out["p_brier"] = float(max(out["p_brier_gid"], out["p_brier_date"]))
    out["p_ll"] = float(max(out["p_ll_gid"], out["p_ll_date"]))
    out["beat_both_brier_ll"] = bool(out["delta_brier"] < 0 and out["delta_ll"] < 0)
    return out


def boot_roi(pnl, cost, gid, date, seed=SEED, B=B_BOOT):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    if len(pnl) == 0 or cost.sum() <= 0:
        return None
    roi = float(pnl.sum() / cost.sum())
    out = {
        "n": int(len(pnl)),
        "n_games": int(pd.Series(gid).astype(str).nunique()),
        "n_dates": int(pd.Series(date).astype(str).nunique()),
        "roi": roi,
        "mean_pnl": float(pnl.mean()),
        "total_pnl": float(pnl.sum()),
        "total_cost": float(cost.sum()),
    }
    for name, codes_raw, off in [("gid", gid, 31), ("date", date, 37)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_roi_{name}"] = [roi, roi]
            out[f"p_roi_{name}"] = 0.5
            continue
        sp = np.bincount(codes, weights=pnl, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + off + len(pnl) % 89)
        idx = rng.integers(0, C, size=(B, C))
        draws = sp[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12)
        out[f"ci_roi_{name}"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        out[f"p_roi_{name}"] = float((np.sum(draws <= 0) + 1) / (B + 1))
    out["p_roi"] = float(max(out["p_roi_gid"], out["p_roi_date"]))
    return out


def add_test(tests, **kw):
    kw.setdefault("family", "")
    kw.setdefault("hypothesis", "")
    kw.setdefault("metric", "")
    kw.setdefault("direction", "-")
    kw.setdefault("ci_gid", None)
    kw.setdefault("ci_date", None)
    kw.setdefault("p_raw", None)
    kw.setdefault("n", None)
    kw.setdefault("extra", {})
    tests.append(kw)
    return kw


def apply_multiplicity(tests):
    p = np.array([t.get("p_raw") if t.get("p_raw") is not None else np.nan for t in tests], dtype=float)
    qbh = bh_adjust(p)
    pholm = holm_adjust(p)
    for i, t in enumerate(tests):
        t["q_bh"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        t["p_holm"] = float(pholm[i]) if np.isfinite(pholm[i]) else None
        ok = (t.get("p_raw") is not None and np.isfinite(float(t["p_raw"])) and
              t.get("n") is not None and int(t["n"]) >= MIN_N)
        cg, cd = t.get("ci_gid"), t.get("ci_date")
        if t.get("direction") == "+":
            good = bool(cg is not None and cd is not None and cg[0] is not None and
                        cd[0] is not None and cg[0] > 0 and cd[0] > 0)
        else:
            good = bool(cg is not None and cd is not None and cg[1] is not None and
                        cd[1] is not None and cg[1] < 0 and cd[1] < 0)
        t["pass_bh"] = bool(ok and t["q_bh"] is not None and t["q_bh"] <= 0.05 and good)
        t["pass_holm"] = bool(ok and t["p_holm"] is not None and t["p_holm"] <= 0.05 and good)


def _p_to_str(x):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    return f"{v:.4g}"


def _fmt(x, nd=5):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    return f"{v:+.{nd}f}"


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    ticker_meta = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if not tk:
                continue
            v = str(r.get("result", "")).lower()
            ticker_meta[tk] = r
            if v in ("yes", "no"):
                res[tk] = v
                counts[v] += 1
            elif v == "scalar":
                counts["scalar"] += 1
            else:
                counts["other"] += 1
    return res, counts, ticker_meta


def audit_f3_coverage(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq645", rd)
    q = f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) AS legs,
           count(DISTINCT t.ticker) AS tickers,
           count(DISTINCT t.game_key) AS games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq645 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    """
    g = con.execute(q).fetchdf().to_dict("records")[0]
    q2 = f"""
    SELECT upper(t.sport) AS sport, count(DISTINCT t.ticker||'|'||t.side) AS legs,
           count(DISTINCT t.ticker) AS tickers,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS dates
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq645 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    GROUP BY 1 ORDER BY 1
    """
    bys = con.execute(q2).fetchdf().to_dict("records")
    return {"global": g, "by_sport": bys,
            "gate_15_dates_23k_legs": bool(g["dates"] >= 15 and g["legs"] >= 23000)}


def build_f3_panel(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq645", rd)
    q = f"""
    WITH base AS (
      SELECT t.*, r.result,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res_yesno_fbq645 r USING(ticker)
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
        AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
            BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
            NOT IN ('11-28','11-29')
    ),
    snap AS (
      SELECT DISTINCT game_key, upper(sport) AS sport, snapshot_id, snapshot_ts_utc,
             row_number() OVER (PARTITION BY game_key, upper(sport)
                 ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) AS rn
      FROM base
    ),
    picks AS (
      SELECT game_key, sport, snapshot_id, snapshot_ts_utc FROM snap WHERE rn=1
    ),
    snaprows AS (
      SELECT t.ticker, t.side, upper(t.sport) AS sport, t.series, t.line, t.player, t.team,
             t.game_key, t.game_id, t.event_ticker, t.snapshot_id, t.snapshot_ts_utc,
             t.minutes_to_tip, t.bid, t.ask, 0.5*(t.bid+t.ask) AS mid,
             t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
             t.yes_bid_size, t.yes_ask_size, t.volume, t.open_interest,
             t.model_p, t.model_p_raw, t.yes_p_raw, t.main_line_rank,
             t.model_age_min, t.model_obs_utc, t.model_source, t.model_version,
             t.kalshi_title, t.yes_sub_title,
             t.proj_minutes, t.injury_status, t.game_start_utc,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN picks p ON t.game_key=p.game_key AND upper(t.sport)=p.sport
                  AND t.snapshot_id=p.snapshot_id AND t.snapshot_ts_utc=p.snapshot_ts_utc
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0
    )
    SELECT sr.*, r.result
    FROM snaprows sr JOIN res_yesno_fbq645 r USING(ticker)
    """
    raw_n = con.execute(f"select count(*) from ({q}) t").fetchone()[0]
    df = con.execute(q).fetchdf()
    df = df.drop_duplicates(subset=["ticker", "side", "snapshot_id"]).reset_index(drop=True)
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["series"] = df["series"].astype(str)
    df["date"] = df["slate_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["y"] = (df["result"].astype(str).str.lower() == df["side"]).astype(float)
    for c in ["ask", "bid", "mid", "line", "model_p", "minutes_to_tip", "volume", "open_interest",
              "yes_bid", "yes_ask", "no_bid", "no_ask", "yes_bid_size", "yes_ask_size",
              "model_age_min", "main_line_rank"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    df["half_spread"] = 0.5 * df["spread"]
    df["ask_gap"] = df["ask"] - df["mid"]
    df["side_no"] = (df["side"] == "no").astype(float)
    df["logit_mid"] = logit(df["mid"])
    df["logit_model"] = logit(df["model_p"])
    df["raw_rows_before_dedup"] = int(raw_n)
    return df


def compute_ladder_slopes(f3):
    """Per-ticker ladder slopes of YES mid and YES model_p vs line."""
    d = f3[f3["side"] == "yes"].copy()
    d["line_f"] = pd.to_numeric(d["line"], errors="coerce")
    d["player"] = d["player"].fillna("").astype(str)
    d["series"] = d["series"].fillna("").astype(str)
    d = d.dropna(subset=["line_f"]).copy()
    keycols = ["snapshot_id", "game_key", "series", "player", "line_f"]
    d = d.drop_duplicates(keycols)
    d = d.sort_values(keycols)
    grp = d.groupby(["snapshot_id", "game_key", "series", "player"], sort=False)
    for col, outcol in [("mid", "slope_mid"), ("model_p", "slope_model")]:
        p_prev = grp[col].shift(1)
        p_next = grp[col].shift(-1)
        l_prev = grp["line_f"].shift(1)
        l_next = grp["line_f"].shift(-1)
        den = (l_next - l_prev).replace(0, np.nan)
        s_mid = (p_next - p_prev) / den
        den2 = (d["line_f"] - l_prev).replace(0, np.nan)
        s_f = (d[col] - p_prev) / den2
        den3 = (l_next - d["line_f"]).replace(0, np.nan)
        s_b = (p_next - d[col]) / den3
        d[outcol] = s_mid.fillna(s_f).fillna(s_b).clip(-1.0, 1.0)
    d["rung_slope_error"] = d["slope_mid"] - d["slope_model"]
    keep = keycols + ["slope_mid", "slope_model", "rung_slope_error"]
    return d[keep]


def historical_panel(con):
    tmf_n = int(con.execute(
        f"select count(*) from read_parquet('{LEGS}') where price_source='translated_main_fair'"
    ).fetchone()[0])
    q = f"""
    SELECT upper(sport) AS sport, season, date, gid, market, side, line, alt_dist,
           ask, fair, hit, price_source, f_p_model, f_p_market,
           f_line_vs_modal, f_close_ml, f_spread, f_total, f_implied
    FROM read_parquet('{LEGS}')
    WHERE price_source IN {tuple(REAL_PRICE_SOURCES)}
      AND ask>0 AND ask<1 AND fair>0 AND fair<1 AND hit IN (0,1)
    """
    df = con.execute(q).fetchdf()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["season"] = df["season"].astype(str)
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["side"] = df["side"].astype(str).str.upper()
    df["market"] = df["market"].astype(str)
    df["y"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    for c in ["ask", "fair", "f_p_model", "f_p_market", "line", "alt_dist",
              "f_line_vs_modal", "f_close_ml", "f_spread", "f_total", "f_implied"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["ask_gap"] = df["ask"] - df["fair"]
    df["logit_fair"] = logit(df["fair"])
    df["side_no"] = (df["side"] == "NO").astype(float)
    df["basis_market"] = df["fair"] - 0.5  # descriptive only
    df["price_band"] = pd.cut(df["fair"], [0, .1, .25, .4, .6, .75, .9, 1.01],
                              labels=[b[2] for b in PRICE_BANDS], include_lowest=True).astype(str)
    return df, tmf_n


# ---------------------------------------------------------------------------
# F3 real sharp-book fair for NCAAB game markets
# ---------------------------------------------------------------------------
def _impl_prob(ml):
    try:
        ml = float(ml)
    except Exception:
        return None
    if not math.isfinite(ml) or ml == 0:
        return None
    if ml > 0:
        return 100.0 / (ml + 100.0)
    return (-ml) / (-ml + 100.0)


def _parse_team_abbr(ticker, series):
    suffix = str(ticker).rsplit("-", 1)[-1].upper()
    if series == "KXNCAAMBSPREAD":
        return re.sub(r"\d+$", "", suffix)
    return suffix


def compute_sharp_fair(con, f3):
    """Return (sharp_ticker_df, sharp_side_df, metadata)."""
    info = {"available": False, "note": ""}
    try:
        lines = con.execute(f"""
            SELECT c.game_id, c.book, c.home_spread, c.away_spread,
                   c.home_ml, c.away_ml, c.total,
                   c.home_spread_odds, c.away_spread_odds, c.over_odds, c.under_odds,
                   g.home_abbr, g.away_abbr, g.home_name, g.away_name
            FROM read_parquet('{CBB_LINES}') c
            JOIN read_parquet('{CBB_GAMES}') g USING(game_id)
        """).fetchdf()
        lines["gid_int"] = pd.to_numeric(lines["game_id"], errors="coerce").astype("Int64")
        lines = lines.dropna(subset=["gid_int"]).drop_duplicates("gid_int")
        sig = con.execute(f"""
            SELECT stddev_samp((g.home_score-g.away_score)+c.home_spread) AS sd_margin,
                   stddev_samp((g.home_score+g.away_score)-c.total) AS sd_total,
                   avg((g.home_score-g.away_score)+c.home_spread) AS mean_margin_res,
                   avg((g.home_score+g.away_score)-c.total) AS mean_total_res,
                   count(*) AS n
            FROM read_parquet('{CBB_LINES}') c
            JOIN read_parquet('{CBB_GAMES}') g USING(game_id)
            WHERE g.final AND g.season < 2027 AND c.home_spread IS NOT NULL AND c.total IS NOT NULL
        """).fetchdf().to_dict("records")[0]
        sd_margin = float(sig["sd_margin"]) if sig["sd_margin"] and math.isfinite(float(sig["sd_margin"])) else 11.25
        sd_total = float(sig["sd_total"]) if sig["sd_total"] and math.isfinite(float(sig["sd_total"])) else 16.5
        info.update({"available": True, "sigma_margin": sd_margin, "sigma_total": sd_total,
                     "sigma_train_rows": int(sig["n"]),
                     "mean_margin_res": float(sig["mean_margin_res"]),
                     "mean_total_res": float(sig["mean_total_res"]),
                     "books": sorted([str(x) for x in lines["book"].dropna().unique()])[:10],
                     "lines_rows": int(len(lines))})
        t = f3[f3["side"] == "yes"].copy()
        t = t[t["sport"] == "NCAAB"].copy()
        t["gid_int"] = pd.to_numeric(t["game_id"], errors="coerce").astype("Int64")
        t = t.merge(lines[["gid_int", "book", "home_spread", "away_spread", "home_ml", "away_ml",
                           "total", "home_abbr", "away_abbr", "home_name", "away_name"]],
                    on="gid_int", how="left")
        matched = t["home_spread"].notna() | t["total"].notna()
        info["candidate_tickers"] = int(len(t))
        info["closing_line_matched_tickers"] = int(matched.sum())
        p_sharp = []
        for row in t.itertuples(index=False):
            p = np.nan
            try:
                if row.series == "KXNCAAMBGAME":
                    ph, pa = _impl_prob(row.home_ml), _impl_prob(row.away_ml)
                    if ph and pa:
                        p_home = ph / (ph + pa)
                        abbr = _parse_team_abbr(row.ticker, row.series)
                        hab = str(row.home_abbr).upper()
                        aab = str(row.away_abbr).upper()
                        if abbr == hab:
                            p = p_home
                        elif abbr == aab:
                            p = 1.0 - p_home
                        elif hab.startswith(abbr) or abbr.startswith(hab):
                            p = p_home
                        elif aab.startswith(abbr) or abbr.startswith(aab):
                            p = 1.0 - p_home
                elif row.series == "KXNCAAMBTOTAL":
                    if math.isfinite(float(row.total)) and math.isfinite(float(row.line)):
                        mu = float(row.total) + float(sig["mean_total_res"] or 0.0)
                        p = 1.0 - norm.cdf((float(row.line) - mu) / sd_total)
                elif row.series == "KXNCAAMBSPREAD":
                    if math.isfinite(float(row.home_spread)) and math.isfinite(float(row.line)):
                        abbr = _parse_team_abbr(row.ticker, row.series)
                        hab = str(row.home_abbr).upper()
                        aab = str(row.away_abbr).upper()
                        is_home = None
                        if abbr == hab or hab.startswith(abbr) or abbr.startswith(hab):
                            is_home = True
                        elif abbr == aab or aab.startswith(abbr) or abbr.startswith(aab):
                            is_home = False
                        if is_home is not None:
                            mu_margin = -float(row.home_spread) if is_home else float(row.home_spread)
                            mu_margin += float(sig["mean_margin_res"] or 0.0)
                            p = 1.0 - norm.cdf((float(row.line) - mu_margin) / sd_margin)
            except Exception:
                p = np.nan
            p_sharp.append(p)
        t["p_sharp_yes"] = np.asarray(p_sharp, dtype=float)
        t = t[np.isfinite(t["p_sharp_yes"])].copy()
        t["basis_sharp"] = t["mid"] - t["p_sharp_yes"]
        t["abs_basis_sharp"] = t["basis_sharp"].abs()
        t["basis_model"] = t["mid"] - t["model_p"]
        t["model_minus_sharp"] = t["model_p"] - t["p_sharp_yes"]
        t["basis_model_sharp"] = t["model_minus_sharp"]
        t["fav_sign"] = np.where(t["mid"] >= 0.5, 1.0, -1.0)
        t["basis_sharp_fav"] = t["basis_sharp"] * t["fav_sign"]
        t["basis_model_fav"] = t["basis_model"] * t["fav_sign"]
        t["residual_identity"] = t["basis_sharp"] - (t["basis_model"] + t["model_minus_sharp"])
        t["p_fav_mid"] = np.maximum(t["mid"], 1.0 - t["mid"])
        info["p_sharp_tickers"] = int(len(t))
        info["p_sharp_dates"] = int(t["date"].nunique())
        info["p_sharp_games"] = int(t["gid"].nunique())
        info["identity_max_abs_residual"] = float(np.nanmax(np.abs(t["residual_identity"]))) if len(t) else None
        info["by_series"] = {str(k): int(v) for k, v in t["series"].value_counts().items()}
        # side-level real sharp fair
        s = f3[f3["ticker"].isin(set(t["ticker"]))].copy()
        s = s.merge(t[["ticker", "p_sharp_yes"]], on="ticker", how="left")
        s["p_sharp_side"] = np.where(s["side"] == "yes", s["p_sharp_yes"], 1.0 - s["p_sharp_yes"])
        s["basis_sharp_side"] = s["mid"] - s["p_sharp_side"]
        s["abs_basis_sharp_side"] = s["basis_sharp_side"].abs()
        info["p_sharp_side_rows"] = int(len(s))
        return t, s, info
    except Exception as e:
        info["error"] = str(e)
        return pd.DataFrame(), pd.DataFrame(), info


# ---------------------------------------------------------------------------
# Summaries and decomposition
# ---------------------------------------------------------------------------
def _band(series, bands):
    out = np.full(len(series), "missing", dtype=object)
    x = pd.to_numeric(series, errors="coerce").to_numpy(float)
    for lo, hi, lab in bands:
        out[(x >= lo) & (x < hi)] = lab
    return out


def summarize_ticker_basis(df, group_col, basis_col="basis"):
    if df is None or len(df) == 0:
        return []
    d = df.copy()
    d["_basis"] = pd.to_numeric(d[basis_col], errors="coerce")
    d["_abs"] = d["_basis"].abs()
    d["_fav"] = d["_basis"] * np.where(d["mid"] >= 0.5, 1.0, -1.0)
    rows = []
    for key, g in d.groupby(group_col, dropna=False):
        y = g["y"].to_numpy(float) if "y" in g else np.array([])
        mid = g["mid"].to_numpy(float) if "mid" in g else np.array([])
        mp = g["model_p"].to_numpy(float) if "model_p" in g else np.array([])
        bm = (y - mid) ** 2 if len(y) else np.array([np.nan])
        bmod = (y - mp) ** 2 if len(y) else np.array([np.nan])
        rec = {
            str(group_col): str(key),
            "n": int(len(g)),
            "n_games": int(g["gid"].nunique()) if "gid" in g else None,
            "n_dates": int(g["date"].nunique()) if "date" in g else None,
            "mean_basis": float(np.nanmean(g["_basis"])) if np.isfinite(g["_basis"]).any() else None,
            "median_basis": float(np.nanmedian(g["_basis"])) if np.isfinite(g["_basis"]).any() else None,
            "mean_abs_basis": float(np.nanmean(g["_abs"])) if np.isfinite(g["_abs"]).any() else None,
            "mean_basis_fav": float(np.nanmean(g["_fav"])) if np.isfinite(g["_fav"]).any() else None,
            "brier_mid": float(np.nanmean(bm)),
            "brier_model": float(np.nanmean(bmod)),
            "delta_brier_mid_minus_model": float(np.nanmean(bm - bmod)),
        }
        for c in ["half_spread", "ask_gap", "rung_slope_error", "model_age_min", "minutes_to_tip"]:
            if c in g:
                v = pd.to_numeric(g[c], errors="coerce").to_numpy(float)
                rec["mean_" + c] = float(np.nanmean(v)) if np.isfinite(v).any() else None
        rows.append(rec)
    rows.sort(key=lambda r: -r["n"])
    return rows


def summarize_side_basis(df, group_col, basis_col="basis"):
    if df is None or len(df) == 0:
        return []
    d = df.copy()
    d["_basis"] = pd.to_numeric(d[basis_col], errors="coerce")
    d["_abs"] = d["_basis"].abs()
    d["_oriented"] = np.where(d["mid"] >= 0.5, d["_basis"], -d["_basis"])
    rows = []
    for key, g in d.groupby(group_col, dropna=False):
        rec = {
            str(group_col): str(key),
            "n": int(len(g)),
            "n_games": int(g["gid"].nunique()),
            "n_dates": int(g["date"].nunique()),
            "mean_basis": float(np.nanmean(g["_basis"])) if np.isfinite(g["_basis"]).any() else None,
            "mean_abs_basis": float(np.nanmean(g["_abs"])) if np.isfinite(g["_abs"]).any() else None,
            "mean_basis_fav_oriented": float(np.nanmean(g["_oriented"])) if np.isfinite(g["_oriented"]).any() else None,
            "mean_half_spread": float(np.nanmean(g["half_spread"])) if "half_spread" in g else None,
        }
        rows.append(rec)
    rows.sort(key=lambda r: -r["n"])
    return rows


def add_structural_buckets(f3, tickers):
    # ticker-level buckets
    tickers = tickers.copy()
    tickers["fav_price_band"] = _band(tickers["p_fav_mid"], FAV_BANDS)
    tickers["time_bucket"] = pd.cut(pd.to_numeric(tickers["minutes_to_tip"], errors="coerce"),
                                    TIME_BINS, labels=TIME_LABELS).astype(str)
    tickers["age_bucket"] = pd.cut(pd.to_numeric(tickers["model_age_min"], errors="coerce"),
                                   AGE_BINS, labels=AGE_LABELS).astype(str)
    tickers["spread_bucket"] = pd.cut(pd.to_numeric(tickers["spread"], errors="coerce"),
                                      SPREAD_BINS, labels=SPREAD_LABELS).astype(str)
    q = pd.to_numeric(tickers["yes_ask_size"], errors="coerce")
    pos = q[q > 0]
    if len(pos):
        q1, q2 = pos.quantile(1 / 3), pos.quantile(2 / 3)
        def depth(x):
            if not math.isfinite(float(x)) or float(x) <= 0:
                return "zero"
            if float(x) <= q1:
                return "thin"
            if float(x) <= q2:
                return "mid"
            return "deep"
        tickers["depth_bucket"] = [depth(x) for x in q]
        tickers["depth_q1"], tickers["depth_q2"] = float(q1), float(q2)
    else:
        tickers["depth_bucket"] = "missing"
        tickers["depth_q1"], tickers["depth_q2"] = None, None
    # side-level bands
    f3 = f3.copy()
    f3["price_band"] = _band(f3["mid"], PRICE_BANDS)
    f3["side_type"] = np.where(f3["mid"] >= 0.5, "favorite", "underdog")
    f3["time_bucket"] = pd.cut(pd.to_numeric(f3["minutes_to_tip"], errors="coerce"),
                               TIME_BINS, labels=TIME_LABELS).astype(str)
    return f3, tickers


def basis_regression(tickers):
    d = tickers.dropna(subset=["basis", "model_p", "mid"]).copy()
    if len(d) < 100:
        return {"n": int(len(d)), "error": "insufficient rows"}
    d["log_volume"] = np.log1p(pd.to_numeric(d["volume"], errors="coerce").fillna(0).clip(lower=0))
    d["log_oi"] = np.log1p(pd.to_numeric(d["open_interest"], errors="coerce").fillna(0).clip(lower=0))
    d["log_ask_size"] = np.log1p(pd.to_numeric(d["yes_ask_size"], errors="coerce").fillna(0).clip(lower=0))
    d["abs_slope_error"] = pd.to_numeric(d["rung_slope_error"], errors="coerce").abs()
    feats = ["half_spread", "ask_gap", "log_volume", "log_oi", "log_ask_size",
             "minutes_to_tip", "model_age_min", "abs_slope_error"]
    X = d[feats].to_numpy(float)
    y = d["basis_fav"].to_numpy(float)
    ok = np.isfinite(y)
    X, y = X[ok], y[ok]
    if len(y) < 100:
        return {"n": int(len(y)), "error": "insufficient finite rows"}
    imp = SimpleImputer(strategy="median")
    X = imp.fit_transform(X)
    sc = StandardScaler()
    Xs = sc.fit_transform(X)
    reg = LinearRegression().fit(Xs, y)
    coefs = {f: float(c) for f, c in zip(feats, reg.coef_)}
    corr = {}
    yabs = np.abs(d["basis"].to_numpy(float))[ok]
    # Pearson corr of abs(basis) with each raw component
    Xraw = imp.transform(d[feats].to_numpy(float)) if False else None
    base = d.iloc[np.where(ok)[0]].copy()
    for f in feats:
        v = pd.to_numeric(base[f], errors="coerce").to_numpy(float)
        m = np.isfinite(v) & np.isfinite(yabs)
        if m.sum() > 10 and np.std(v[m]) > 0 and np.std(yabs[m]) > 0:
            corr[f] = float(np.corrcoef(v[m], yabs[m])[0, 1])
        else:
            corr[f] = None
    return {"n": int(len(y)), "r2_basis_fav": float(reg.score(Xs, y)),
            "intercept": float(reg.intercept_), "standardized_coefs": coefs,
            "corr_abs_basis": corr,
            "note": "Descriptive in-sample anatomy, not an OOS claim."}


# ---------------------------------------------------------------------------
# Historical F1/F2 eval
# ---------------------------------------------------------------------------
def _hist_design(df, markets):
    num = np.column_stack([
        logit(df["fair"].to_numpy(float)),
        df["side_no"].to_numpy(float),
        df["ask_gap"].to_numpy(float),
        logit(df["fair"].to_numpy(float)) * df["side_no"].to_numpy(float),
    ])
    cols = [num]
    for m in markets:
        cols.append((df["market"].astype(str).to_numpy() == m).astype(float).reshape(-1, 1))
    return np.hstack(cols)


def _fit_logistic_predict(train, test, mode):
    markets = sorted(train["market"].astype(str).unique())[1:]
    if mode == "RECAL_FAIR":
        Xtr = _hist_design(train, markets)
        Xte = _hist_design(test, markets)
    elif mode == "BLEND_FP":
        tr = train[train["f_p_model"].notna() & train["f_p_model"].between(1e-6, 1 - 1e-6)].copy()
        te = test[test["f_p_model"].notna() & test["f_p_model"].between(1e-6, 1 - 1e-6)].copy()
        if len(tr) < MIN_N or len(te) < MIN_N:
            return None, te
        Xtr = np.hstack([_hist_design(tr, markets), logit(tr["f_p_model"].to_numpy(float)).reshape(-1, 1)])
        Xte = np.hstack([_hist_design(te, markets), logit(te["f_p_model"].to_numpy(float)).reshape(-1, 1)])
        train, test = tr, te
    else:
        raise ValueError(mode)
    imp = SimpleImputer(strategy="median")
    sc = StandardScaler()
    Xtr = sc.fit_transform(imp.fit_transform(Xtr))
    Xte = sc.transform(imp.transform(Xte))
    clf = LogisticRegression(C=0.5, max_iter=1000)
    clf.fit(Xtr, train["y"].to_numpy(int))
    return np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6), test


def eval_historical(hist, tests, out):
    sport_folds = {
        "NBA": [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])],
        "NHL": [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])],
        "NFL": [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])],
        "NCAAB": [("F1", [], ["2024-25"]), ("F2", ["2024-25"], ["2025-26"])],
    }
    result = {}
    for sp, df in hist.groupby("sport", sort=True):
        sp = str(sp)
        sec = {"n": int(len(df)), "seasons": sorted(df["season"].unique().tolist()),
               "price_sources": {str(k): int(v) for k, v in df["price_source"].value_counts().items()},
               "decomp_by_market_side": [], "vig_by_band": [], "by_season": [], "folds": {}}
        gcols = ["market", "side"]
        for (mkt, side), g in df.groupby(gcols):
            y = g["y"].to_numpy(float)
            fair = g["fair"].to_numpy(float)
            ask = g["ask"].to_numpy(float)
            sec["decomp_by_market_side"].append({
                "market": str(mkt), "side": str(side), "n": int(len(g)),
                "mean_ask": float(np.mean(ask)), "mean_fair": float(np.mean(fair)),
                "mean_hit": float(np.mean(y)),
                "mean_vig_ask_minus_fair": float(np.mean(ask - fair)),
                "median_vig": float(np.median(ask - fair)),
                "brier_fair": float(np.mean((y - fair) ** 2)),
                "brier_ask": float(np.mean((y - ask) ** 2)),
                "logloss_fair": float(np.mean(-(y * np.log(np.clip(fair, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - fair, 1e-6, 1 - 1e-6))))),
            })
        sec["decomp_by_market_side"].sort(key=lambda r: -r["n"])
        for (band,), g in df.groupby(["price_band"]):
            sec["vig_by_band"].append({
                "price_band": str(band), "n": int(len(g)),
                "mean_vig": float(np.mean(g["ask"] - g["fair"])),
                "mean_abs_vig": float(np.mean(np.abs(g["ask"] - g["fair"]))),
                "brier_fair": float(np.mean((g["y"] - g["fair"]) ** 2)),
            })
        for season, g in df.groupby("season"):
            sec["by_season"].append({
                "season": str(season), "n": int(len(g)),
                "mean_vig": float(np.mean(g["ask"] - g["fair"])),
                "brier_fair": float(np.mean((g["y"] - g["fair"]) ** 2)),
                "fair_hit_gap": float(np.mean(g["y"] - g["fair"])),
            })
        for fname, train_s, test_s in sport_folds.get(sp, []):
            tr = df[df["season"].isin(train_s)].copy()
            te = df[df["season"].isin(test_s)].copy()
            if len(tr) < MIN_N or len(te) < MIN_N:
                sec["folds"][fname] = {"available": False, "reason": "train or test season absent locally",
                                       "train_seasons": train_s, "test_seasons": test_s,
                                       "train_n": int(len(tr)), "test_n": int(len(te))}
                continue
            fold = {"available": True, "train_seasons": train_s, "test_seasons": test_s,
                    "train_n": int(len(tr)), "test_n": int(len(te)),
                    "test_games": int(te["gid"].nunique()), "test_dates": int(te["date"].nunique()),
                    "baseline_brier_fair": float(np.mean((te["y"] - te["fair"]) ** 2)),
                    "baseline_ll_fair": float(np.mean(-(te["y"] * np.log(np.clip(te["fair"], 1e-6, 1 - 1e-6)) + (1 - te["y"]) * np.log(np.clip(1 - te["fair"], 1e-6, 1 - 1e-6))))),
                    "baseline_brier_ask": float(np.mean((te["y"] - te["ask"]) ** 2)),
                    "models": {}}
            # RECAL_FAIR
            p, te2 = _fit_logistic_predict(tr, te, "RECAL_FAIR")
            if p is not None and len(te2) >= MIN_N:
                m = score_pair(te2["y"], p, te2["fair"], te2["gid"], te2["date"], seed=SEED + 100 + len(tests))
                fold["models"]["RECAL_FAIR"] = m
                add_test(tests, id=f"HIST|{sp}|{fname}|RECAL_FAIR|brier", family="hist_score",
                         hypothesis="RECAL_FAIR beats B1_market_close OOS Brier", metric="brier",
                         direction="-", n=m["n"], p_raw=m["p_brier"], ci_gid=m["ci_brier_gid"],
                         ci_date=m["ci_brier_date"], extra={"sport": sp, "fold": fname, "model": "RECAL_FAIR",
                                                             "delta_brier": m["delta_brier"]})
                add_test(tests, id=f"HIST|{sp}|{fname}|RECAL_FAIR|logloss", family="hist_score",
                         hypothesis="RECAL_FAIR beats B1_market_close OOS log-loss", metric="logloss",
                         direction="-", n=m["n"], p_raw=m["p_ll"], ci_gid=m["ci_ll_gid"],
                         ci_date=m["ci_ll_date"], extra={"sport": sp, "fold": fname, "model": "RECAL_FAIR",
                                                         "delta_ll": m["delta_ll"]})
            # MODEL_FP (NCAAB only locally)
            te_fp = te[te["f_p_model"].notna() & te["f_p_model"].between(1e-6, 1 - 1e-6)].copy()
            if len(te_fp) >= MIN_N:
                m = score_pair(te_fp["y"], te_fp["f_p_model"], te_fp["fair"], te_fp["gid"], te_fp["date"],
                               seed=SEED + 120 + len(tests))
                fold["models"]["MODEL_FP"] = m
                add_test(tests, id=f"HIST|{sp}|{fname}|MODEL_FP|brier", family="hist_score",
                         hypothesis="MODEL_FP beats B1_market_close OOS Brier", metric="brier",
                         direction="-", n=m["n"], p_raw=m["p_brier"], ci_gid=m["ci_brier_gid"],
                         ci_date=m["ci_brier_date"], extra={"sport": sp, "fold": fname, "model": "MODEL_FP",
                                                             "delta_brier": m["delta_brier"]})
                add_test(tests, id=f"HIST|{sp}|{fname}|MODEL_FP|logloss", family="hist_score",
                         hypothesis="MODEL_FP beats B1_market_close OOS log-loss", metric="logloss",
                         direction="-", n=m["n"], p_raw=m["p_ll"], ci_gid=m["ci_ll_gid"],
                         ci_date=m["ci_ll_date"], extra={"sport": sp, "fold": fname, "model": "MODEL_FP",
                                                         "delta_ll": m["delta_ll"]})
            # BLEND_FP (NCAAB only locally)
            p, te2 = _fit_logistic_predict(tr, te, "BLEND_FP")
            if p is not None and len(te2) >= MIN_N:
                m = score_pair(te2["y"], p, te2["fair"], te2["gid"], te2["date"], seed=SEED + 140 + len(tests))
                fold["models"]["BLEND_FP"] = m
                add_test(tests, id=f"HIST|{sp}|{fname}|BLEND_FP|brier", family="hist_score",
                         hypothesis="BLEND_FP beats B1_market_close OOS Brier", metric="brier",
                         direction="-", n=m["n"], p_raw=m["p_brier"], ci_gid=m["ci_brier_gid"],
                         ci_date=m["ci_brier_date"], extra={"sport": sp, "fold": fname, "model": "BLEND_FP",
                                                             "delta_brier": m["delta_brier"]})
                add_test(tests, id=f"HIST|{sp}|{fname}|BLEND_FP|logloss", family="hist_score",
                         hypothesis="BLEND_FP beats B1_market_close OOS log-loss", metric="logloss",
                         direction="-", n=m["n"], p_raw=m["p_ll"], ci_gid=m["ci_ll_gid"],
                         ci_date=m["ci_ll_date"], extra={"sport": sp, "fold": fname, "model": "BLEND_FP",
                                                         "delta_ll": m["delta_ll"]})
            sec["folds"][fname] = fold
        result[sp] = sec
    return result


# ---------------------------------------------------------------------------
# F3 WF models, score, ROI, decomposition
# ---------------------------------------------------------------------------
def _wf_features(df, include_model=True):
    cols = {}
    cols["logit_mid"] = logit(df["mid"].to_numpy(float))
    cols["mid_sq"] = cols["logit_mid"] ** 2
    cols["ask_gap"] = df["ask_gap"].to_numpy(float)
    cols["spread"] = df["spread"].to_numpy(float)
    cols["half_spread"] = df["half_spread"].to_numpy(float)
    cols["log_volume"] = np.log1p(pd.to_numeric(df["volume"], errors="coerce").fillna(0).clip(lower=0).to_numpy(float))
    cols["log_oi"] = np.log1p(pd.to_numeric(df["open_interest"], errors="coerce").fillna(0).clip(lower=0).to_numpy(float))
    cols["log_size"] = np.log1p(pd.to_numeric(df["yes_ask_size"], errors="coerce").fillna(0).clip(lower=0).to_numpy(float))
    cols["minutes_to_tip"] = pd.to_numeric(df["minutes_to_tip"], errors="coerce").to_numpy(float)
    cols["model_age"] = pd.to_numeric(df["model_age_min"], errors="coerce").to_numpy(float)
    cols["side_no"] = df["side_no"].to_numpy(float)
    if include_model:
        cols["logit_model"] = logit(df["model_p"].to_numpy(float))
    if "slope_err_abs" in df:
        cols["slope_err_abs"] = pd.to_numeric(df["slope_err_abs"], errors="coerce").to_numpy(float)
    return np.column_stack([cols[k] for k in cols]), list(cols.keys())


def wf_model_predictions(f3, feature_set, require_mp, model_name, C=0.3):
    dates = sorted(f3["date"].astype(str).unique())
    parts = []
    for i, dt in enumerate(dates):
        if i == 0:
            continue
        train = f3[f3["date"].astype(str) < dt].copy()
        test = f3[f3["date"].astype(str) == dt].copy()
        if require_mp:
            train = train[train["model_p"].notna() & train["model_p"].between(1e-6, 1 - 1e-6)]
            test = test[test["model_p"].notna() & test["model_p"].between(1e-6, 1 - 1e-6)]
        if len(train) < 100 or len(test) < 10:
            continue
        Xtr, names = _wf_features(train, include_model=True)
        Xte, _ = _wf_features(test, include_model=True)
        imp = SimpleImputer(strategy="median")
        sc = StandardScaler()
        Xtr = sc.fit_transform(imp.fit_transform(Xtr))
        Xte = sc.transform(imp.transform(Xte))
        clf = LogisticRegression(C=C, max_iter=1000)
        clf.fit(Xtr, train["y"].to_numpy(int))
        p = np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6)
        part = test.copy()
        part["p_model"] = p
        part["model_name"] = model_name
        parts.append(part[["ticker", "side", "date", "gid", "sport", "series", "y", "mid", "ask", "model_p", "p_model", "model_name"]])
    if not parts:
        return pd.DataFrame(), None
    return pd.concat(parts, ignore_index=True), None


def eval_f3(f3, tickers, sharp_ticker, sharp_side, sharp_info, tests, out):
    # attach ticker slope error to side panel
    slope_map = tickers[["ticker", "rung_slope_error", "slope_mid", "slope_model"]].drop_duplicates("ticker")
    f3 = f3.merge(slope_map, on="ticker", how="left")
    f3["slope_err_abs"] = pd.to_numeric(f3["rung_slope_error"], errors="coerce").abs()
    f3m = f3[f3["model_p"].notna() & f3["model_p"].between(1e-6, 1 - 1e-6) &
             f3["mid"].between(1e-6, 1 - 1e-6) & f3["ask"].between(1e-6, 1 - 1e-6)].copy()
    f3m["basis"] = f3m["mid"] - f3m["model_p"]

    # --- head-to-head model_p vs Kalshi mid/ask, overall + by sport/series ---
    h2h = {"MODEL_P": {}}
    for scope, sub in [("ALL", f3m)] + [(sp, g) for sp, g in f3m.groupby("sport")]:
        if len(sub) < MIN_N:
            continue
        m_mid = score_pair(sub["y"], sub["model_p"], sub["mid"], sub["gid"], sub["date"],
                           seed=SEED + 200 + len(tests))
        m_ask = score_pair(sub["y"], sub["model_p"], sub["ask"], sub["gid"], sub["date"],
                           seed=SEED + 220 + len(tests))
        h2h["MODEL_P"][scope] = {"n": int(len(sub)), "dates": int(sub["date"].nunique()),
                                 "vs_Kalshi_mid": m_mid, "vs_Kalshi_ask": m_ask}
        if scope != "ALL":
            for metric, key_p, ci_key, ll_key in [("brier", "p_brier", "ci_brier", "delta_brier"),
                                                  ("logloss", "p_ll", "ci_ll", "delta_ll")]:
                mm = m_mid
                add_test(tests, id=f"F3|{scope}|MODEL_P|Kalshi_mid|{metric}", family="f3_score",
                         hypothesis="MODEL_P beats Kalshi mid OOS", metric=metric, direction="-",
                         n=mm["n"], p_raw=mm[key_p], ci_gid=mm[ci_key + "_gid"], ci_date=mm[ci_key + "_date"],
                         extra={"sport": scope, "model": "MODEL_P", "baseline": "Kalshi_mid",
                                "delta_brier": mm["delta_brier"], "delta_ll": mm["delta_ll"]})
                add_test(tests, id=f"F3|{scope}|MODEL_P|Kalshi_ask|{metric}", family="f3_score",
                         hypothesis="MODEL_P beats Kalshi real ask OOS", metric=metric, direction="-",
                         n=m_ask["n"], p_raw=m_ask[key_p], ci_gid=m_ask[ci_key + "_gid"], ci_date=m_ask[ci_key + "_date"],
                         extra={"sport": scope, "model": "MODEL_P", "baseline": "Kalshi_ask",
                                "delta_brier": m_ask["delta_brier"], "delta_ll": m_ask["delta_ll"]})
    out["f3_head_to_head"] = h2h

    # --- WF models ---
    wf_res = {}
    wf_preds = {}
    for name, require_mp, C in [("WF_BLEND_MP_MID", True, 0.3), ("WF_CAL_MID", False, 0.2),
                                 ("WF_STRUCT_FIX", True, 0.2)]:
        if name == "WF_BLEND_MP_MID":
            # restricted to mid + model features
            parts = []
            dates = sorted(f3["date"].astype(str).unique())
            for i, dt in enumerate(dates):
                if i == 0:
                    continue
                train = f3[(f3["date"].astype(str) < dt) & f3["model_p"].notna() &
                           f3["model_p"].between(1e-6, 1 - 1e-6)].copy()
                test = f3[(f3["date"].astype(str) == dt) & f3["model_p"].notna() &
                          f3["model_p"].between(1e-6, 1 - 1e-6)].copy()
                if len(train) < 100 or len(test) < 10:
                    continue
                Xtr = np.column_stack([logit(train["mid"]), logit(train["model_p"]),
                                       train["side_no"].to_numpy(float)])
                Xte = np.column_stack([logit(test["mid"]), logit(test["model_p"]),
                                       test["side_no"].to_numpy(float)])
                imp = SimpleImputer(strategy="median")
                sc = StandardScaler()
                Xtr = sc.fit_transform(imp.fit_transform(Xtr))
                Xte = sc.transform(imp.transform(Xte))
                clf = LogisticRegression(C=C, max_iter=1000).fit(Xtr, train["y"].to_numpy(int))
                part = test[["ticker", "side", "date", "gid", "sport", "series", "y", "mid", "ask", "model_p"]].copy()
                part["p_model"] = np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6)
                part["model_name"] = name
                parts.append(part)
            wf_preds[name] = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        else:
            # generic WF using all structural features; feature set always includes model too but require_mp controls rows
            wf_preds[name], _ = wf_model_predictions(f3, None, require_mp, name, C=C)
        wf = wf_preds[name]
        if len(wf) == 0:
            wf_res[name] = {"available": False}
            continue
        rec = {"available": True, "n": int(len(wf)), "dates": int(wf["date"].nunique()),
               "overall": {}, "by_sport": {}}
        for bname, bcol in [("Kalshi_mid", "mid"), ("Kalshi_ask", "ask")]:
            m = score_pair(wf["y"], wf["p_model"], wf[bcol], wf["gid"], wf["date"],
                           seed=SEED + 240 + len(tests))
            rec["overall"][bname] = m
            for metric, key_p, ci_key in [("brier", "p_brier", "ci_brier"), ("logloss", "p_ll", "ci_ll")]:
                add_test(tests, id=f"F3|ALL|{name}|{bname}|{metric}", family="f3_score",
                         hypothesis=f"{name} beats {bname} OOS", metric=metric, direction="-",
                         n=m["n"], p_raw=m[key_p], ci_gid=m[ci_key + "_gid"], ci_date=m[ci_key + "_date"],
                         extra={"sport": "ALL", "model": name, "baseline": bname,
                                "delta_brier": m["delta_brier"], "delta_ll": m["delta_ll"]})
        for sp, g in wf.groupby("sport"):
            if len(g) < MIN_N:
                continue
            m_mid = score_pair(g["y"], g["p_model"], g["mid"], g["gid"], g["date"],
                               seed=SEED + 260 + len(tests))
            m_ask = score_pair(g["y"], g["p_model"], g["ask"], g["gid"], g["date"],
                               seed=SEED + 280 + len(tests))
            rec["by_sport"][sp] = {"n": int(len(g)), "vs_Kalshi_mid": m_mid, "vs_Kalshi_ask": m_ask}
            for bname, mm in [("Kalshi_mid", m_mid), ("Kalshi_ask", m_ask)]:
                for metric, key_p, ci_key in [("brier", "p_brier", "ci_brier"), ("logloss", "p_ll", "ci_ll")]:
                    add_test(tests, id=f"F3|{sp}|{name}|{bname}|{metric}", family="f3_score",
                             hypothesis=f"{name} beats {bname} OOS", metric=metric, direction="-",
                             n=mm["n"], p_raw=mm[key_p], ci_gid=mm[ci_key + "_gid"], ci_date=mm[ci_key + "_date"],
                             extra={"sport": sp, "model": name, "baseline": bname,
                                    "delta_brier": mm["delta_brier"], "delta_ll": mm["delta_ll"]})
        wf_res[name] = rec
    out["f3_wf_models"] = wf_res

    # --- taker ROI arms on real Kalshi asks (exact ceil fee) ---
    roi_arms = []
    fee = fee_arr(f3m["ask"].to_numpy(float))
    y_all = f3m["y"].to_numpy(float)
    ask_all = f3m["ask"].to_numpy(float)
    cost_all = ask_all + fee
    base_models = {"MODEL_P": f3m["model_p"].to_numpy(float)}
    orig_keys = f3m[["ticker", "side", "date", "gid"]].copy()
    for name, wf in wf_preds.items():
        if len(wf) == 0:
            continue
        b = wf[["ticker", "side", "date", "gid", "p_model"]].drop_duplicates(
            ["ticker", "side", "date", "gid"]).rename(columns={"p_model": "p_model_wf"})
        tmp = orig_keys.merge(b, on=["ticker", "side", "date", "gid"], how="left")
        base_models[name] = tmp["p_model_wf"].to_numpy(float)
    for mname, pvals in base_models.items():
        for margin in ([0.0, 0.02] if mname == "MODEL_P" else [0.0]):
            pvals = np.asarray(pvals, dtype=float)
            ok = np.isfinite(pvals) & np.isfinite(cost_all)
            mask = ok & (pvals > cost_all + margin)
            n_sel = int(mask.sum())
            if n_sel < MIN_N:
                roi_arms.append({"arm": f"{mname}|margin_{margin}", "n": n_sel,
                                 "n_dates": 0, "available": False, "reason": "n<MIN_N"})
                continue
            r = boot_roi(y_all[mask] - cost_all[mask], cost_all[mask],
                         f3m["gid"].to_numpy()[mask], f3m["date"].to_numpy()[mask],
                         seed=SEED + 300 + len(roi_arms) * 17)
            if r is None:
                continue
            rec = {"arm": f"{mname}|margin_{margin}", "model": mname, "margin": float(margin),
                   "n": r["n"], "n_games": r["n_games"], "n_dates": r["n_dates"],
                   "roi": r["roi"], "ci_roi_gid": r["ci_roi_gid"], "ci_roi_date": r["ci_roi_date"],
                   "p_roi": r["p_roi"], "total_cost": r["total_cost"], "total_pnl": r["total_pnl"],
                   "mean_selected_ask": float(np.mean(ask_all[mask])),
                   "mean_selected_model_p": float(np.mean(pvals[mask])) if np.isfinite(pvals[mask]).any() else None,
                   "hit_rate": float(np.mean(y_all[mask]))}
            roi_arms.append(rec)
            add_test(tests, id=f"F3_ROI|{mname}|m{margin}", family="f3_roi",
                     hypothesis=f"{mname} taker ask selection positive ROI", metric="roi", direction="+",
                     n=r["n"], p_raw=r["p_roi"], ci_gid=r["ci_roi_gid"], ci_date=r["ci_roi_date"],
                     extra={"dates": r["n_dates"], "roi": r["roi"]})
    out["f3_roi_arms"] = roi_arms

    # --- basis decomposition tables ---
    decomp = {
        "note": "basis = mid - model_p on YES-oriented ticker rows (model_p is the disclosed F3 price-free sharp proxy).",
        "by_series": summarize_ticker_basis(tickers, "series", "basis"),
        "by_sport": summarize_ticker_basis(tickers, "sport", "basis"),
        "by_favorite_price_band": summarize_ticker_basis(tickers, "fav_price_band", "basis"),
        "by_time_to_tip": summarize_ticker_basis(tickers, "time_bucket", "basis"),
        "by_age_bucket": summarize_ticker_basis(tickers, "age_bucket", "basis"),
        "by_spread_bucket": summarize_ticker_basis(tickers, "spread_bucket", "basis"),
        "by_depth_bucket": summarize_ticker_basis(tickers, "depth_bucket", "basis"),
        "by_side_price_band": summarize_side_basis(f3m, "price_band"),
        "by_favorite_underdog_side": summarize_side_basis(f3m, "side_type"),
    }
    # ticker-level add buckets already assigned before; ensure p_fav_mid
    decomp["basis_regression"] = basis_regression(tickers)
    out["f3_basis_decomposition"] = decomp

    # --- real sharp-book NCAAB subset ---
    if sharp_ticker is not None and len(sharp_ticker) > 0:
        sharp_rec = {
            "info": sharp_info,
            "by_series": summarize_ticker_basis(sharp_ticker, "series", "basis_sharp"),
            "by_favorite_price_band": summarize_ticker_basis(sharp_ticker, "fav_price_band", "basis_sharp"),
            "by_favorite_underdog": summarize_side_basis(sharp_side, "side_type", "basis_sharp_side") if len(sharp_side) else [],
            "identity": {
                "mean_mid_minus_sharp": float(np.nanmean(sharp_ticker["basis_sharp"])),
                "mean_mid_minus_model": float(np.nanmean(sharp_ticker["basis_model"])),
                "mean_model_minus_sharp": float(np.nanmean(sharp_ticker["model_minus_sharp"])),
                "check_sum": float(np.nanmean(sharp_ticker["basis_model"] + sharp_ticker["model_minus_sharp"])),
                "max_abs_residual": float(np.nanmax(np.abs(sharp_ticker["residual_identity"]))),
            },
            "scores": {},
        }
        # ticker-level scoring (yes outcome only) vs real sharp fair
        st = sharp_ticker.copy()
        if "y" in st:
            for mname, pcol, bcol in [
                ("mid_vs_real_sharp", "mid", "p_sharp_yes"),
                ("model_vs_real_sharp", "model_p", "p_sharp_yes"),
                ("mid_vs_model", "mid", "model_p"),
            ]:
                sub = st[st[pcol].notna() & st[bcol].notna() & st["y"].notna()]
                if len(sub) >= MIN_N:
                    mm = score_pair(sub["y"], sub[pcol], sub[bcol], sub["gid"], sub["date"],
                                    seed=SEED + 400 + len(tests))
                    sharp_rec["scores"][mname] = mm
                    for metric, key_p, ci_key in [("brier", "p_brier", "ci_brier"), ("logloss", "p_ll", "ci_ll")]:
                        add_test(tests, id=f"F3_SHARP|{mname}|{metric}", family="f3_real_sharp",
                                 hypothesis=f"{mname} OOS", metric=metric, direction="-",
                                 n=mm["n"], p_raw=mm[key_p], ci_gid=mm[ci_key + "_gid"],
                                 ci_date=mm[ci_key + "_date"],
                                 extra={"delta_brier": mm["delta_brier"], "delta_ll": mm["delta_ll"]})
            # per sport not needed; NCAAB only. Add moneyline/spread/total score vs sharp
            sharp_rec["scores_by_series"] = {}
            for ser, g in st.groupby("series"):
                if len(g) < MIN_N or g["y"].isna().all():
                    continue
                mm = score_pair(g["y"], g["mid"], g["p_sharp_yes"], g["gid"], g["date"],
                                seed=SEED + 420 + len(tests))
                sharp_rec["scores_by_series"][str(ser)] = {
                    "n": mm["n"], "brier_mid": mm["brier_model"], "brier_sharp": mm["brier_base"],
                    "delta_brier": mm["delta_brier"], "brier_mid_vs_sharp_ci": mm["ci_brier_gid"],
                    "p_brier": mm["p_brier"], "delta_ll": mm["delta_ll"], "p_ll": mm["p_ll"]}
        out["f3_real_sharp"] = sharp_rec
    else:
        out["f3_real_sharp"] = {"info": sharp_info, "available": False}


# ---------------------------------------------------------------------------
# STD vs PROT descriptive audit
# ---------------------------------------------------------------------------
def parse_combo_leg_grades():
    rows = [json.loads(l) for l in open(KALSHI_COMBOS) if l.strip()]
    legs = []
    for r in rows:
        if r.get("row_type") != "leg_grades":
            continue
        for l in r.get("legs", []):
            tick = str(l.get("market_ticker", ""))
            m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", tick)
            dt = None
            if m:
                try:
                    tt = time.strptime(m.group(1) + m.group(2) + m.group(3), "%y%b%d")
                    dt = f"{tt.tm_year:04d}-{tt.tm_mon:02d}-{tt.tm_mday:02d}"
                except Exception:
                    dt = None
            legs.append({
                "ref_id": r.get("ref_id"), "ticker": tick, "side": l.get("side"),
                "series": l.get("series"), "sport": l.get("sport_from_series") or l.get("sport"),
                "is_prot": bool("PROT" in str(l.get("series", "")).upper()),
                "side_ask": l.get("side_ask"), "model_p": l.get("model_p"),
                "date": dt,
            })
    df = pd.DataFrame(legs)
    if len(df):
        df["date"] = df["date"].astype(str)
        for c in ["side_ask", "model_p"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df["ask_minus_model"] = df["side_ask"] - df["model_p"]
        df = df.drop_duplicates(subset=["ref_id", "ticker", "side"])
    return df


def std_vs_prot_audit(df):
    out = {"available": bool(len(df) > 0), "note": (
        "real_kalshi_combos leg_grades have side_ask + model_p only (no bid/mid); "
        "quote_time_log has no PROT series. Ask-minus-model is descriptive only.")}
    if len(df) == 0:
        return out
    dec = df[df["date"] >= "2026-12-01"].copy()
    use = dec.dropna(subset=["model_p", "side_ask"])
    out["legs_all"] = int(len(df))
    out["unique_tickers_all"] = int(df["ticker"].nunique())
    out["legs_dec"] = int(len(dec))
    out["legs_dec_with_model_p"] = int(len(use))
    out["prot_legs_dec"] = int((dec["is_prot"]).sum())
    out["prot_legs_dec_with_model_p"] = int(use["is_prot"].sum())
    out["prot_dates_with_model_p"] = sorted(use[use["is_prot"]]["date"].dropna().unique().tolist())
    out["quote_time_log_prot_series_count"] = 0
    out["by_type"] = []
    for flag, g in use.groupby("is_prot"):
        out["by_type"].append({
            "type": "PROT" if flag else "STD", "n": int(len(g)),
            "n_dates": int(g["date"].nunique()),
            "n_series": int(g["series"].nunique()),
            "mean_side_ask": float(g["side_ask"].mean()),
            "mean_model_p": float(g["model_p"].mean()),
            "mean_ask_minus_model": float(g["ask_minus_model"].mean()),
            "median_ask_minus_model": float(g["ask_minus_model"].median()),
        })
    out["by_date_prot"] = []
    for dt, g in use[use["is_prot"]].groupby("date"):
        out["by_date_prot"].append({
            "date": str(dt), "n": int(len(g)), "n_series": int(g["series"].nunique()),
            "mean_ask_minus_model": float(g["ask_minus_model"].mean()),
        })
    out["dec23_same_day"] = []
    d23 = use[use["date"] == "2026-12-23"]
    for flag, g in d23.groupby("is_prot"):
        out["dec23_same_day"].append({
            "type": "PROT" if flag else "STD", "n": int(len(g)),
            "n_series": int(g["series"].nunique()),
            "mean_ask_minus_model": float(g["ask_minus_model"].mean()),
            "median_ask_minus_model": float(g["ask_minus_model"].median()),
        })
    return out


# ---------------------------------------------------------------------------
# Maker adverse-selection simulation (diagnostic only: 10 dates < 15)
# ---------------------------------------------------------------------------
def run_maker_sim():
    res = {"available": False}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq645", str(MAKER_SIM_PY))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        dates = sorted(sh["slate_date"].astype(str).unique().tolist())
        nba = sh[sh["series"].isin(NBA_STD_SERIES)].copy()
        arms = []
        for scope, frame in [("ALL", sh), ("NBA_PROPS", nba)]:
            for band_name, lo, hi in [("ALL", 0.0, 1.0), ("35_95", 0.35, 0.95),
                                      ("80_95", 0.80, 0.95), ("05_20", 0.05, 0.20)]:
                sub = frame[(frame["ask"] >= lo - 1e-9) & (frame["ask"] <= hi + 1e-9)].copy()
                if len(sub) < 30:
                    continue
                for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c", "L_1c", "fill_1c")]:
                    st = ms.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                                       seed=SEED + len(arms) * 23, include_date=True)
                    if st is None:
                        continue
                    pt = st.get("point", {})
                    bg = st.get("ci_gid", {}) or {}
                    bd = st.get("ci_date", {}) or {}
                    arms.append({
                        "arm": f"SHADOW|{scope}|{band_name}|{tag}",
                        "scope": scope, "band": band_name, "limit": tag,
                        "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                        "fill_rate": pt.get("fill_rate"),
                        "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                        "adverse_vs_all": pt.get("adverse_vs_all"),
                        "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                        "adverse_vs_all_ci_date": bd.get("adverse_vs_all"),
                        "roi_fill_ceil": pt.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_date": bd.get("roi_fill_ceil"),
                        "p_roi_fill_pos": bg.get("p_roi_fill_pos"),
                        "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                    })
        res = {
            "available": True,
            "shadow_cache_rows": int(len(sh)),
            "n_shadow_dates": len(dates),
            "shadow_dates": dates,
            "date_min": dates[0] if dates else None,
            "date_max": dates[-1] if dates else None,
            "nba_props_rows": int(len(nba)),
            "arms": arms,
            "maker_claim_allowed": False,
            "diagnostic_only_lt15_dates": len(dates) < 15,
            "note": ("shadow_sim.parquet covers 10 ET dates (<15); maker fill-conditional "
                     "adverse-selection results are diagnostic only and cannot certify a "
                     "maker ROI/EDGE claim."),
        }
    except Exception as e:
        res["error"] = str(e)
    return res


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp files only, deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(f3m):
    fsum = {"ran": False}
    blind = None
    try:
        WORK.mkdir(exist_ok=True)
        te = f3m[np.isfinite(f3m["y"]) & np.isfinite(f3m["model_p"]) &
                 np.isfinite(f3m["mid"]) & (f3m["model_p"] > 0) & (f3m["model_p"] < 1) &
                 (f3m["mid"] > 0) & (f3m["mid"] < 1)].copy()
        if len(te) < 50:
            fsum["reason"] = "primary slice <50"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": te["y"].astype(int).to_numpy(),
            "p_market": te["mid"].astype(float).to_numpy(),
            "p_model": te["model_p"].astype(float).to_numpy(),
            "date": te["date"].astype(str).to_numpy(),
            "gid": te["gid"].astype(str).to_numpy(),
            "split": "F3",
        })
        tmp_csv = WORK / "fbq645_f3_preds.csv"
        pdf.to_csv(tmp_csv, index=False)
        outj = WORK / "fbq645_frozen_eval.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "MODEL_P_VS_KALSHI_MID",
               "--family", "fbq645_basis", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj), "--bootstrap", str(B_BOOT)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        fsum = {"ran": True, "primary_slice": "F3 all modeled sides nearest-T60 vs Kalshi mid",
                "n": int(len(pdf)), "dates": int(te["date"].nunique()),
                "games": int(te["gid"].nunique()),
                "frozen_eval_returncode": int(r.returncode)}
        if outj.exists():
            raw = json.loads(outj.read_text())
            met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "log_loss", "brier_market", "brier_skill_vs_market",
                    "ece_10bin", "roi_post_fee", "roi_post_fee_boot95_cluster",
                    "p_value_roi_post_fee_le0", "hit_rate", "date_min", "date_max"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if met.get(k) is not None}
            cpath = WORK / "fbq645_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = [sys.executable, str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "code": br.returncode,
                    "stdout": br.stdout[-500:], "stderr": br.stderr[-300:]}
            except Exception:
                bj = {"result": "UNPARSED", "code": br.returncode}
            for k in list(bj.keys()):
                if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                    bj.pop(k, None)
            blind = bj
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        try:
            if WORK.exists():
                for p in WORK.iterdir():
                    try:
                        p.unlink()
                    except Exception:
                        pass
                WORK.rmdir()
        except Exception:
            pass
    log("  frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------
def build_markdown(o):
    g = o["gates"]
    cov = o["coverage"]
    f3c = cov["f3_quote_time_log"]["global"]
    f3p = o["f3_panel"]
    lines = []
    A = lines.append
    A(f"# {STUDY}: Structural Anatomy of Kalshi-vs-Sharp-Book Pricing Basis")
    A("")
    A(f"**Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
      f"strict dual-baseline F1/F2 pass={g['strict_f1f2_dual_baseline_certifiable']}; "
      f"NO_EDGE={g['NO_EDGE']}).")
    A("")
    A("## Summary")
    A("Decomposes `Kalshi_mid - Sharp_vig_free_fair` into series, price band, liquidity, "
      "time-to-tip, favorite/underdog, spread, latency and ladder-slope components, and "
      "benchmarks OOS walk-forward against `B1_market_close` (F1/F2) and Kalshi mid/real ask (F3).")
    A("The strict gate requires beating BOTH `B1_market_close` AND Kalshi mid on F1/F2 OOS. "
      "Local historical 2023-26 real-vig legs carry close fair only; Kalshi `quote_time_log` starts "
      "2026-12-03, so historical Kalshi mid is absent and the dual-baseline F1/F2 gate cannot be "
      "certified. This is a structural data limit, not a falsified model.")
    A("")
    A("## Coverage and mandatory guardrails")
    A(f"- F3 real Kalshi settled coverage: {f3c['legs']:,} ticker-sides, {f3c['tickers']:,} tickers, "
      f"{f3c['games']:,} games, {f3c['dates']} ET dates ({f3c['date_min']} to {f3c['date_max']}); "
      f"15+ dates / 23k+ legs gate = {cov['f3_quote_time_log']['gate_15_dates_23k_legs']}. "
      f"ET slate_date uses `America/New_York`; Nov 28-29 excluded.")
    A(f"- F3 nearest-T-60 panel (deduplicated ticker-side rows): {f3p['rows']:,} side rows, "
      f"{f3p['tickers']:,} tickers, {f3p['games']:,} games, {f3p['dates']} ET dates; "
      f"rows with model_p = {f3p['rows_with_model_p']:,}; spread <= 0.05; scalar/DNP excluded = "
      f"{cov['scalar_dnp'].get('results_scalar_rows')} scalar result rows.")
    A(f"- CoS-064 Guardrail 1: `translated_main_fair` audited = {cov['translated_main_fair_rows_audited']:,}; "
      f"used in any ROI/EDGE claim = 0. Historical real-vig rows only "
      f"({', '.join(f'{k}={v:,}' for k, v in o['historical_coverage'].items())}).")
    A(f"- CoS-064 Guardrail 3: maker simulation ran via `maker_fill_simulator.py` on "
      f"`research/freebuff_runs/fbq404_work/shadow_sim.parquet`; shadow dates = "
      f"{o['maker_sim'].get('n_shadow_dates')} (<15), so maker results are diagnostic only "
      f"(maker_claim_allowed=False).")
    A(f"- F3 sharp-book data audit: `data/odds_hist.db` read-only earliest/latest prop snapshot = "
      f"{o['data_limits']['odds_hist_max_prop_snapshot']}; no Dec-2026 sportsbook sharp prop "
      f"consensus. Raw shadow sqlite main files absent/offloaded; derived shadow parquet used. "
      f"F3 prop basis therefore uses the served price-free model probability `model_p` as a "
      f"disclosed proxy (not a sportsbook quote). NCAAB game total/spread/ML also uses a REAL "
      f"DraftKings closing-line fair from `data/cbb/closing_lines.parquet`.")
    A("")
    A("## F3 basis decomposition: Kalshi mid - model_p (YES-oriented tickers)")
    A("| series | n | dates | mean basis | mean |basis| | mean basis fav | Brier mid | Brier model | dBrier(mid-model) |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in o["f3_basis_decomposition"]["by_series"][:20]:
        A(f"| {r['series']} | {r['n']} | {r['n_dates']} | {_fmt(r.get('mean_basis'))} | "
          f"{_fmt(r.get('mean_abs_basis'))} | {_fmt(r.get('mean_basis_fav'))} | "
          f"{_p_to_str(r.get('brier_mid'))} | {_p_to_str(r.get('brier_model'))} | "
          f"{_fmt(r.get('delta_brier_mid_minus_model'))} |")
    A("")
    A("### Structural pockets (favorite price band, time-to-tip, liquidity depth, spread, age)")
    A("| pocket | n | mean basis | mean |basis| | mean basis fav |")
    A("|---|---:|---:|---:|---:|")
    for key, title in [("by_favorite_price_band", "fav_price_band"), ("by_time_to_tip", "time_to_tip"),
                       ("by_depth_bucket", "depth"), ("by_spread_bucket", "spread_bucket"),
                       ("by_age_bucket", "model_age")]:
        for r in o["f3_basis_decomposition"].get(key, [])[:12]:
            lab = r.get(title) or r.get("fav_price_band") or r.get("time_bucket") or r.get("depth_bucket") or r.get("spread_bucket") or r.get("age_bucket")
            A(f"| {key.replace('by_', '')}:{lab} | {r['n']} | {_fmt(r.get('mean_basis'))} | "
              f"{_fmt(r.get('mean_abs_basis'))} | {_fmt(r.get('mean_basis_fav'))} |")
    A("")
    A("### Side-level price band and favorite/underdog")
    A("| pocket | n | mean basis | mean |basis| | mean fav-oriented |")
    A("|---|---:|---:|---:|---:|")
    for key in ["by_side_price_band", "by_favorite_underdog_side"]:
        for r in o["f3_basis_decomposition"].get(key, [])[:12]:
            lab = r.get("price_band") or r.get("side_type")
            A(f"| {key.replace('by_', '')}:{lab} | {r['n']} | {_fmt(r.get('mean_basis'))} | "
              f"{_fmt(r.get('mean_abs_basis'))} | {_fmt(r.get('mean_basis_fav_oriented'))} |")
    A("")
    reg = o["f3_basis_decomposition"].get("basis_regression", {})
    A(f"### Descriptive component regression (favorite-oriented basis)")
    if reg.get("n"):
        A(f"n={reg['n']:,}, R2={_p_to_str(reg.get('r2_basis_fav'))}; standardized coefficients: " +
          ", ".join(f"{k}={_fmt(v, 4)}" for k, v in reg.get("standardized_coefs", {}).items()) + ".")
        A("Correlation with |basis|: " + ", ".join(
            f"{k}={_fmt(v, 3)}" for k, v in reg.get("corr_abs_basis", {}).items() if v is not None) + ".")
    else:
        A(str(reg))
    A("")
    A("## F3 real sharp-book subset (NCAAB game total/spread/ML, DraftKings closing lines)")
    rs = o.get("f3_real_sharp", {})
    rsi = rs.get("info", {})
    if rsi.get("available"):
        idt = rs.get("identity", {})
        A(f"Matched tickers: {rsi.get('p_sharp_tickers'):,} across {rsi.get('p_sharp_dates')} ET dates / "
          f"{rsi.get('p_sharp_games'):,} games; sigma_margin={_p_to_str(rsi.get('sigma_margin'))}, "
          f"sigma_total={_p_to_str(rsi.get('sigma_total'))}; books={rsi.get('books')}.")
        A(f"Identity: mean(mid-sharp)={_fmt(idt.get('mean_mid_minus_sharp'))} = "
          f"mean(mid-model)={_fmt(idt.get('mean_mid_minus_model'))} + "
          f"mean(model-sharp)={_fmt(idt.get('mean_model_minus_sharp'))}; max residual="
          f"{_p_to_str(idt.get('max_abs_residual'))}.")
        A("| cell | n | Brier mid | Brier sharp | dBrier(mid-sharp) | CI gid | pBrier | dLL | pLL |")
        A("|---|---:|---:|---:|---:|---|---:|---:|---:|")
        for nm, mm in rs.get("scores", {}).items():
            A(f"| {nm} | {mm['n']} | {_p_to_str(mm.get('brier_model'))} | {_p_to_str(mm.get('brier_base'))} | "
              f"{_fmt(mm.get('delta_brier'))} | {mm.get('ci_brier_gid')} | {_p_to_str(mm.get('p_brier'))} | "
              f"{_fmt(mm.get('delta_ll'))} | {_p_to_str(mm.get('p_ll'))} |")
        for ser, mm in rs.get("scores_by_series", {}).items():
            A(f"| series:{ser} (mid vs sharp) | {mm['n']} | {_p_to_str(mm.get('brier_mid'))} | "
              f"{_p_to_str(mm.get('brier_sharp'))} | {_fmt(mm.get('delta_brier'))} | "
              f"{mm.get('brier_mid_vs_sharp_ci')} | {_p_to_str(mm.get('p_brier'))} | "
              f"{_fmt(mm.get('delta_ll'))} | {_p_to_str(mm.get('p_ll'))} |")
    else:
        A(str(rsi))
    A("")
    A("## STD vs PROT audit")
    sp_aud = o.get("std_vs_prot", {})
    A(sp_aud.get("note", ""))
    if sp_aud.get("by_type"):
        A("| type | n | dates | series | mean ask | mean model_p | mean ask-model | median ask-model |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|")
        for r in sp_aud["by_type"]:
            A(f"| {r['type']} | {r['n']} | {r['n_dates']} | {r['n_series']} | {_p_to_str(r.get('mean_side_ask'))} | "
              f"{_p_to_str(r.get('mean_model_p'))} | {_fmt(r.get('mean_ask_minus_model'))} | "
              f"{_fmt(r.get('median_ask_minus_model'))} |")
        for r in sp_aud.get("dec23_same_day", []):
            A(f"| 2026-12-23 {r['type']} | {r['n']} | - | {r['n_series']} | - | - | "
              f"{_fmt(r.get('mean_ask_minus_model'))} | {_fmt(r.get('median_ask_minus_model'))} |")
    A("")
    A("## Historical F1/F2 real-vig benchmark vs B1_market_close")
    A("| sport | fold | model | n | Brier B1 | Brier model | dBrier | CI gid | pBrier | dLL | pLL |")
    A("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|")
    for sp, sec in o["historical"].items():
        for fname, fd in sec.get("folds", {}).items():
            if not fd.get("available"):
                continue
            for mname, mm in fd.get("models", {}).items():
                A(f"| {sp} | {fname} | {mname} | {mm['n']} | {_p_to_str(mm.get('brier_base'))} | "
                  f"{_p_to_str(mm.get('brier_model'))} | {_fmt(mm.get('delta_brier'))} | "
                  f"{mm.get('ci_brier_gid')} | {_p_to_str(mm.get('p_brier'))} | "
                  f"{_fmt(mm.get('delta_ll'))} | {_p_to_str(mm.get('p_ll'))} |")
    A("")
    A("Historical vig decomposition (`ask - fair`) by market/side is in the JSON; top rows:")
    A("| sport | market | side | n | mean ask-fair | Brier fair | Brier ask |")
    A("|---|---|---|---:|---:|---:|---:|")
    for sp, sec in o["historical"].items():
        for r in sec.get("decomp_by_market_side", [])[:3]:
            A(f"| {sp} | {r['market']} | {r['side']} | {r['n']} | {_fmt(r['mean_vig_ask_minus_fair'])} | "
              f"{_p_to_str(r['brier_fair'])} | {_p_to_str(r['brier_ask'])} |")
    A("")
    A("## F3 head-to-head OOS vs Kalshi mid and real ask")
    A("| model | scope | n | dates | dBrier vs mid | pBrier | dLL vs mid | pLL | dBrier vs ask | pBrier |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for mname, scopes in o.get("f3_head_to_head", {}).items():
        for scope, rec in scopes.items():
            mm = rec["vs_Kalshi_mid"]
            ma = rec["vs_Kalshi_ask"]
            A(f"| {mname} | {scope} | {rec['n']} | {rec['dates']} | {_fmt(mm.get('delta_brier'))} | "
              f"{_p_to_str(mm.get('p_brier'))} | {_fmt(mm.get('delta_ll'))} | {_p_to_str(mm.get('p_ll'))} | "
              f"{_fmt(ma.get('delta_brier'))} | {_p_to_str(ma.get('p_brier'))} |")
    for mname, rec in o.get("f3_wf_models", {}).items():
        if not rec.get("available"):
            continue
        for bname in ["Kalshi_mid", "Kalshi_ask"]:
            mm = rec["overall"][bname]
            A(f"| {mname} | ALL | {rec['n']} | {rec['dates']} | {_fmt(mm.get('delta_brier'))} | "
              f"{_p_to_str(mm.get('p_brier'))} | {_fmt(mm.get('delta_ll'))} | {_p_to_str(mm.get('p_ll'))} | - | - |")
        for sp, recs in rec.get("by_sport", {}).items():
            mm = recs["vs_Kalshi_mid"]
            ma = recs["vs_Kalshi_ask"]
            A(f"| {mname} | {sp} | {recs['n']} | - | {_fmt(mm.get('delta_brier'))} | "
              f"{_p_to_str(mm.get('p_brier'))} | {_fmt(mm.get('delta_ll'))} | {_p_to_str(mm.get('p_ll'))} | "
              f"{_fmt(ma.get('delta_brier'))} | {_p_to_str(ma.get('p_brier'))} |")
    A("")
    A("## F3 taker ROI on real Kalshi asks (exact ceil fees)")
    A("| arm | n | dates | ROI | CI gid | CI date | p_roi | mean ask | hit rate |")
    A("|---|---:|---:|---:|---|---|---:|---:|---:|")
    for r in o.get("f3_roi_arms", []):
        if not r.get("available", True):
            A(f"| {r['arm']} | {r['n']} | 0 | NA | NA | NA | NA | NA | NA |")
            continue
        A(f"| {r['arm']} | {r['n']} | {r['n_dates']} | {_fmt(r.get('roi'))} | {r.get('ci_roi_gid')} | "
          f"{r.get('ci_roi_date')} | {_p_to_str(r.get('p_roi'))} | {_p_to_str(r.get('mean_selected_ask'))} | "
          f"{_p_to_str(r.get('hit_rate'))} |")
    A("")
    A("## Maker diagnostics and reproducibility")
    mk = o.get("maker_sim", {})
    A(f"Maker sim: shadow rows={mk.get('shadow_cache_rows')}, dates={mk.get('n_shadow_dates')}, "
      f"maker_claim_allowed={mk.get('maker_claim_allowed')}; diagnostic only because <15 ET dates.")
    if mk.get("arms"):
        A("| arm | n | fill rate | y_fill | adverse_vs_all | ROI fill ceil | n_dates |")
        A("|---|---:|---:|---:|---:|---:|---:|")
        for a in mk["arms"][:12]:
            A(f"| {a['arm']} | {a['n']} | {_p_to_str(a.get('fill_rate'))} | {_p_to_str(a.get('y_fill'))} | "
              f"{_fmt(a.get('adverse_vs_all'))} | {_fmt(a.get('roi_fill_ceil'))} | {a.get('n_dates')} |")
    fe = o.get("frozen_evaluator", {})
    bl = o.get("blind_recompute") or {}
    A(f"frozen_evaluator ran={fe.get('ran')} n={fe.get('n')} rc={fe.get('frozen_eval_returncode')}; "
      f"metrics={json.dumps(sanitize(fe.get('metrics', {})))}; "
      f"blind_recompute result={(bl or {}).get('result')} (reproduction check only); temp pred dumps deleted.")
    A("")
    A("## Gates and limitations")
    for reason in g.get("reasons", []):
        A(f"- {reason}")
    A(f"- Formal multiplicity: tests={o['multiplicity']['n_tests']}, tested="
      f"{o['multiplicity']['n_tested']}, BH q<=0.05 passes={o['multiplicity']['n_pass_bh']}, "
      f"Holm passes={o['multiplicity']['n_pass_holm']}.")
    A(f"- F3 sharp-book caveat: real sharp fair is available only for NCAAB game markets; "
      f"prop-series decomposition uses the served price-free model probability proxy (`model_p`), "
      f"not a sportsbook quote, because Dec-2026 sportsbook prop consensus is absent locally.")
    A(f"- STD vs PROT caveat: quote_time_log has no PROT series; `real_kalshi_combos.jsonl` "
      f"leg_grades has ask/model fields but no bid/mid; PROT rows with model_p exist on only "
      f"{sp_aud.get('prot_dates_with_model_p', [])} in Dec-2026.")
    A("")
    A("## Artifacts")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Report: `research/freebuff_runs/{STEM}.md`")
    A(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"starting {STUDY}")
    for p in [OUT_JSON, OUT_MD, HERE / (STEM + ".py")]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")
    con = duckdb.connect()
    con.execute("set threads=2")
    con.execute("set memory_limit='2GB'")

    res_map, res_counts, ticker_meta = load_results_map()
    log(f"results map: {res_counts}")
    f3_cov = audit_f3_coverage(con, res_map)
    log(f"F3 coverage: {f3_cov['global']} gate={f3_cov['gate_15_dates_23k_legs']}")

    scalar_info = {"results_scalar_rows": res_counts.get("scalar", 0)}
    try:
        sv = [json.loads(l) for l in open(RESULTS_SV) if l.strip()]
        scalar_info["results_scalar_sv_rows"] = len(sv)
        scalar_info["dnp_confirmed"] = sum(
            1 for r in sv if "dnp" in json.dumps(r).lower() or "did not play" in json.dumps(r).lower())
    except Exception as e:
        scalar_info["err"] = str(e)

    # read-only odds_hist audit
    odds_audit = {}
    try:
        oc = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        odds_audit["events_max_commence"] = oc.execute("select max(commence_time) from events").fetchone()[0]
        odds_audit["prop_lines_max_snapshot"] = oc.execute("select max(snapshot_ts) from prop_lines").fetchone()[0]
        odds_audit["prop_lines_rows"] = oc.execute("select count(*) from prop_lines").fetchone()[0]
        oc.close()
    except Exception as e:
        odds_audit["error"] = str(e)

    # historical
    hist, tmf_n = historical_panel(con)
    hist_cov = {str(k): int(v) for k, v in hist["sport"].value_counts().items()}
    log(f"historical real-vig rows: {hist_cov}; translated_main_fair audited={tmf_n}")

    tests = []
    out = {
        "study_id": STUDY,
        "coverage": {
            "results_counts": res_counts,
            "scalar_dnp": scalar_info,
            "translated_main_fair_rows_audited": int(tmf_n),
            "translated_main_fair_rows_used": 0,
            "f3_quote_time_log": f3_cov,
        },
        "historical_coverage": hist_cov,
        "data_limits": {
            "odds_hist_max_prop_snapshot": odds_audit.get("prop_lines_max_snapshot"),
            "odds_hist_max_event_commence": odds_audit.get("events_max_commence"),
            "odds_hist_rows": odds_audit.get("prop_lines_rows"),
            "raw_shadow_quotes_db_exists": (ROOT / "research/strategy_lab/shadow_quotes.db").exists(),
            "raw_line_movement_shadow_db_exists": (ROOT / "research/line_movement/shadow_logger/shadow_quotes.db").exists(),
            "shadow_sim_used": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
        },
        "_f3_work": {},
    }
    out["historical"] = eval_historical(hist, tests, out)
    log("historical eval done")

    # F3 panel
    f3 = build_f3_panel(con, res_map)
    log(f"F3 panel raw dedup rows={len(f3)} (raw before dedup={f3['raw_rows_before_dedup'].iloc[0] if len(f3) else 0})")
    slopes = compute_ladder_slopes(f3)
    f3["line_f"] = pd.to_numeric(f3["line"], errors="coerce")
    f3["player"] = f3["player"].fillna("").astype(str)
    f3["series"] = f3["series"].fillna("").astype(str)

    # ticker-level (YES side), then attach per-ticker ladder slopes
    tickers = f3[f3["side"] == "yes"].drop_duplicates("ticker").copy()
    tickers = tickers[np.isfinite(tickers["mid"]) & np.isfinite(tickers["model_p"])].copy()
    tickers = tickers.merge(slopes, on=["snapshot_id", "game_key", "series", "player", "line_f"], how="left")
    tickers["basis"] = tickers["mid"] - tickers["model_p"]
    tickers["abs_basis"] = tickers["basis"].abs()
    tickers["fav_sign"] = np.where(tickers["mid"] >= 0.5, 1.0, -1.0)
    tickers["basis_fav"] = tickers["basis"] * tickers["fav_sign"]
    tickers["p_fav_mid"] = np.maximum(tickers["mid"], 1.0 - tickers["mid"])

    f3, tickers = add_structural_buckets(f3, tickers)

    sharp_ticker, sharp_side, sharp_info = compute_sharp_fair(con, f3)
    if len(sharp_ticker):
        sharp_ticker["fav_price_band"] = _band(sharp_ticker["p_fav_mid"], FAV_BANDS)
        sharp_ticker["time_bucket"] = pd.cut(pd.to_numeric(sharp_ticker["minutes_to_tip"], errors="coerce"),
                                             TIME_BINS, labels=TIME_LABELS).astype(str)
        sharp_ticker["depth_bucket"] = "NA"
        sharp_ticker["age_bucket"] = "NA"
    if len(sharp_side):
        sharp_side["side_type"] = np.where(sharp_side["mid"] >= 0.5, "favorite", "underdog")

    out["f3_panel"] = {
        "rows": int(len(f3)), "tickers": int(f3["ticker"].nunique()),
        "games": int(f3["gid"].nunique()), "dates": int(f3["date"].nunique()),
        "rows_with_model_p": int(f3["model_p"].notna().sum()),
        "tickers_with_model_p": int(len(tickers)),
        "series_count": int(f3["series"].nunique()),
        "by_sport": {str(k): int(v) for k, v in f3["sport"].value_counts().items()},
        "by_series": {str(k): int(v) for k, v in f3["series"].value_counts().items()},
        "date_list": sorted(f3["date"].unique().tolist()),
        "rung_slope_tickers": int(tickers["rung_slope_error"].notna().sum()),
    }
    log(f"F3 panel: rows={out['f3_panel']['rows']} tickers={out['f3_panel']['tickers']} "
        f"dates={out['f3_panel']['dates']} tickers_mp={out['f3_panel']['tickers_with_model_p']}")

    eval_f3(f3, tickers, sharp_ticker, sharp_side, sharp_info, tests, out)
    log("F3 eval done")

    combos = parse_combo_leg_grades()
    out["std_vs_prot"] = std_vs_prot_audit(combos)
    log("STD vs PROT audit done")

    maker = run_maker_sim()
    out["maker_sim"] = maker

    # primary F3 slice for frozen evaluator: all modeled side rows
    f3m = f3[f3["model_p"].notna() & f3["model_p"].between(1e-6, 1 - 1e-6) &
             f3["mid"].between(1e-6, 1 - 1e-6) & f3["ask"].between(1e-6, 1 - 1e-6)].copy()
    fe, blind = run_frozen_eval(f3m)
    out["frozen_evaluator"] = fe
    out["blind_recompute"] = blind

    apply_multiplicity(tests)
    out["formal_tests"] = tests
    valid = [t for t in tests if t.get("p_raw") is not None and np.isfinite(float(t["p_raw"]))]
    out["multiplicity"] = {
        "n_tests": len(tests), "n_tested": len(valid),
        "n_pass_bh": sum(1 for t in valid if t.get("pass_bh")),
        "n_pass_holm": sum(1 for t in valid if t.get("pass_holm")),
        "families": sorted(set(t.get("family", "") for t in tests)),
    }

    def hist_model_beats_b1(sp, fold, model):
        b = next((t for t in valid if t.get("id") == f"HIST|{sp}|{fold}|{model}|brier"), None)
        l = next((t for t in valid if t.get("id") == f"HIST|{sp}|{fold}|{model}|logloss"), None)
        return bool(b and l and b.get("pass_bh") and l.get("pass_bh"))

    hist_b1_pass = {}
    hist_b1_any = False
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fname, fd in out["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for mname in fd.get("models", {}):
                if mname in ("RECAL_FAIR", "MODEL_FP", "BLEND_FP") and hist_model_beats_b1(sp, fname, mname):
                    hist_b1_pass[f"{sp}|{fname}|{mname}"] = True
                    hist_b1_any = True

    f3_mid_pass = []
    for mname in ["MODEL_P"] + list(out.get("f3_wf_models", {}).keys()):
        b = next((t for t in valid if t.get("id") == f"F3|ALL|{mname}|Kalshi_mid|brier"), None)
        l = next((t for t in valid if t.get("id") == f"F3|ALL|{mname}|Kalshi_mid|logloss"), None)
        if b and l and b.get("pass_bh") and l.get("pass_bh"):
            f3_mid_pass.append(f"ALL|{mname}")
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        b = next((t for t in valid if t.get("id") == f"F3|{sp}|MODEL_P|Kalshi_mid|brier"), None)
        l = next((t for t in valid if t.get("id") == f"F3|{sp}|MODEL_P|Kalshi_mid|logloss"), None)
        if b and l and b.get("pass_bh") and l.get("pass_bh"):
            f3_mid_pass.append(f"{sp}|MODEL_P")

    f3_roi_pass = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh") and
                   (t.get("extra", {}).get("dates", 0) or 0) >= 15]
    f3_roi_pass_any_dates = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh")]

    # strict dual-baseline on F1/F2 requires historical Kalshi mid, which is absent locally
    hist_dual_ok = False
    strict_f1f2 = bool(hist_dual_ok and hist_b1_any)
    maker_as_pass = bool(maker.get("maker_claim_allowed") and
                         any(a.get("adverse_vs_all") is not None and a["adverse_vs_all"] > 0
                             for a in maker.get("arms", [])))
    edge = bool(strict_f1f2 and len(f3_roi_pass) > 0)
    deployable_fix = bool(strict_f1f2 and (len(f3_mid_pass) > 0 or maker_as_pass))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    gates = {
        "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix, "NO_EDGE": verdict == "NO EDGE",
        "verdict": verdict,
        "hist_kalshi_mid_available_f1f2": False,
        "strict_f1f2_dual_baseline_certifiable": hist_dual_ok,
        "hist_b1_beats_any_recal_bh": bool(hist_b1_any),
        "hist_b1_beats_cells": sorted(hist_b1_pass.keys()),
        "f3_score_beats_kalshi_mid_bh": f3_mid_pass,
        "f3_roi_pass_bh_ge15dates": len(f3_roi_pass),
        "f3_roi_pass_bh_any_dates": len(f3_roi_pass_any_dates),
        "maker_claim_allowed": bool(maker.get("maker_claim_allowed")),
        "maker_as_reduction_pass": maker_as_pass,
        "f3_coverage_gate": bool(f3_cov.get("gate_15_dates_23k_legs")),
        "reasons": [
            ("Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be certified: "
             "local historical 2023-26 real-vig legs carry close fair only; Kalshi quote_time_log starts "
             "2026-12-03. Same structural gap as prior FBQ studies."),
            (f"Against B1_market_close alone, historical models passing BH q<=0.05 on both Brier and "
             f"log-loss: {sorted(hist_b1_pass.keys()) if hist_b1_pass else 'none'}."),
            (f"F3 score pass vs Kalshi mid (BH q<=0.05 both Brier & log-loss): "
             f"{f3_mid_pass if f3_mid_pass else 'none'}; F3 taker ROI pass BH with 15+ ET dates: "
             f"{len(f3_roi_pass)}; any dates: {len(f3_roi_pass_any_dates)}."),
            (f"Maker fill-conditional simulation diagnostic only: shadow_sim covers "
             f"{maker.get('n_shadow_dates')} ET dates (<15), maker_claim_allowed="
             f"{maker.get('maker_claim_allowed')}."),
            ("F3 real sharp-book fair exists only for NCAAB game markets; prop-series basis uses the "
             "served price-free model_p proxy, disclosed as not a sportsbook quote."),
        ],
    }
    out["gates"] = gates
    # remove bulky temporary fields
    for k in list(out.keys()):
        if k.startswith("_"):
            out.pop(k, None)
    log(f"GATES: {verdict} | n_tests={len(tests)} pass_bh={out['multiplicity']['n_pass_bh']}")

    OUT_JSON.write_text(json.dumps(sanitize(out), indent=2))
    OUT_MD.write_text(build_markdown(out))
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")

    # verify evidence before appending MASTER summary
    ver = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                         capture_output=True, text=True, timeout=120)
    verify_summary = {"returncode": int(ver.returncode),
                      "stdout": ver.stdout[-1000:], "stderr": ver.stderr[-500:]}
    out["verify_study_evidence"] = verify_summary
    OUT_JSON.write_text(json.dumps(sanitize(out), indent=2))
    log(f"verify_study_evidence rc={ver.returncode}")

    # 5-line MASTER_FINDINGS summary (append only after PASS, guard against duplicate marker)
    marker = "<!-- FBQ-645 verified summary -->"
    if ver.returncode == 0:
        try:
            existing = MASTER.read_text()
        except Exception:
            existing = ""
        if marker not in existing:
            best_hist = None
            for sp, sec in out["historical"].items():
                for fname, fd in sec.get("folds", {}).items():
                    if not fd.get("available"):
                        continue
                    for mname, mm in fd.get("models", {}).items():
                        if best_hist is None or mm["delta_brier"] < best_hist[2]:
                            best_hist = (f"{sp}|{fname}|{mname}", mm["delta_brier"], mm["delta_ll"],
                                         mm["p_brier"], mm["p_ll"])
            best_f3 = None
            for scope, rec in out["f3_head_to_head"].get("MODEL_P", {}).items():
                mm = rec["vs_Kalshi_mid"]
                if best_f3 is None or mm["delta_brier"] < best_f3[2]:
                    best_f3 = (scope, mm["delta_brier"], mm["delta_ll"], mm["p_brier"], mm["p_ll"])
            bh = out["multiplicity"]["n_pass_bh"]
            hm = out["multiplicity"]["n_pass_holm"]
            summary = [
                marker,
                f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); basis decomposition "
                f"study across NBA/NHL/NFL/NCAAB F1/F2 real-vig and 19-date F3 Dec-2026 real Kalshi; strict "
                f"dual-baseline F1/F2 pass=False because historical Kalshi mid is absent locally; formal "
                f"tests={len(tests)}, BH<=0.05={bh}, Holm<=0.05={hm}.",
                f"2. **Coverage/guardrails:** F3 real Kalshi {f3c['legs']:,} legs / {f3c['tickers']:,} tickers / "
                f"{f3c['games']:,} games across {f3c['dates']} ET dates (gate15/23k="
                f"{f3_cov['gate_15_dates_23k_legs']}); T-60 dedup panel {out['f3_panel']['rows']:,} side rows; "
                f"translated_main_fair audited={tmf_n:,} used=0; scalar/DNP excluded="
                f"{scalar_info.get('results_scalar_rows')}; ET slate_date via America/New_York.",
                f"3. **Historical vs B1_market_close (best OOS cell):** "
                + (f"{best_hist[0]} dBrier={best_hist[1]:+.5f}, dLL={best_hist[2]:+.5f}, "
                   f"pBrier={best_hist[3]:.4f}, pLL={best_hist[4]:.4f}" if best_hist else "NA")
                + f"; historical models passing BH both metrics={sorted(hist_b1_pass.keys()) if hist_b1_pass else 'none'}; "
                  f"NCAAB F1 not estimable; NFL/NBA/NHL 2023-25 only (2020-22 closes absent locally).",
                (f"4. **F3 vs Kalshi mid (best MODEL_P cell):** "
                 f"{best_f3[0]} dBrier={best_f3[1]:+.5f}, dLL={best_f3[2]:+.5f}, pBrier={best_f3[3]:.4f}, "
                 f"pLL={best_f3[4]:.4f}; F3 mid BH pass={f3_mid_pass if f3_mid_pass else 'none'}; "
                 f"taker ROI arms={len(out['f3_roi_arms'])}, BH pass (15+ dates)={len(f3_roi_pass)}; "
                 f"NCAAB real sharp subset matched={sharp_info.get('p_sharp_tickers')} tickers; "
                 f"maker diagnostic only ({maker.get('n_shadow_dates')} dates <15)."
                 if best_f3 else
                 f"4. **F3 vs Kalshi mid:** no estimable cell; NCAAB real sharp matched="
                 f"{sharp_info.get('p_sharp_tickers')} tickers; maker diagnostic only "
                 f"({maker.get('n_shadow_dates')} dates <15)."),
                f"5. **Artifacts/guardrails:** `research/freebuff_runs/{STEM}.py/.json/.md`; B=2000 gid and "
                f"ET-date clustered bootstrap, exact ceil taker fees, H29 1.0854 RFQ cut N/A for singles; "
                f"frozen_evaluator ran={fe.get('ran')} n={fe.get('n')}; blind_recompute result="
                f"{(blind or {}).get('result')} (reproduction check only); intermediate pred dumps deleted; "
                f"read-only SQLite odds_hist.db ?mode=ro audit only; zero live wiring/bets/API/secrets/git push.",
            ]
            with open(MASTER, "a") as fh:
                fh.write("\n" + "\n".join(summary) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS already contains FBQ-645 summary; skipped append")
    else:
        log("verify_study_evidence FAILED; MASTER_FINDINGS append skipped")
    log("done")


if __name__ == "__main__":
    main()
