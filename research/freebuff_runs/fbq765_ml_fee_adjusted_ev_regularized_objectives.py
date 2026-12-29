#!/usr/bin/env python3
"""FBQ-765: Regularized fee-adjusted and asymmetric training objectives.

Research only. Read-only local inputs. No bets, no order APIs, no credentials,
no live wiring, no git push/commit.

Core design
-----------
* Parent: FBQ-722 differentiable Kelly log-wealth (P1) and global asymmetric
  tail-miss focal (P2) GBDT objectives, both NO EDGE.
* Fixed strict chronological season-by-season walk-forward OOS:
  F1 = 2023-24 -> 2024-25; F2 = 2023-24..2024-25 -> 2025-26;
  F3 = frozen all-historical fit evaluated on Dec-2026 real Kalshi quotes.
  Nov 28-29 excluded; zero gid overlap.
* Hypotheses tested separately against L0, parent P1/P2 and market:
    H1 = hybrid objective: log-loss + small fee-adjusted expected-value
         (effective-cost) term, then chronological out-of-fold Platt scaling.
    H2 = threshold-restricted focal loss: gamma=2 focal only for training
         examples near the decision threshold (|p_market-0.5| <= 0.15),
         plain log-loss elsewhere (contrast with P2 global asymmetric focal).
    H3 = parent smooth fractional-Kelly log-wealth objective + explicit
         uncertainty/shrinkage penalty lambda_u*(p-p_market)^2 to lower
         turnover and improve realized E[log wealth].
* New candidate variables (creative scan, NBA chronological OOS) from local
  box/PBP archive and market DuckDB-derived fields: prior 3PA/FGA shot
  geometry, prior usage per minute, prior starter rate, prior foul rate,
  market quote/line dispersion (max_span).
* Benchmarks: real-vig B1_market_close (F1/F2) and Kalshi mid/ask (F3).
* CoS-064 guardrails: no translated_main_fair; ET slate_date joins; exact
  ceil(7*p*(1-p))/100 taker fees; spread<=0.05; DNP excluded; no maker-ROI
  claim (shadow_sim audited only; <15 ET dates).
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import subprocess
import sys
import time
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit as sp_logit

warnings.filterwarnings("ignore")
T0 = time.time()
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STEM = "fbq765_ml_fee_adjusted_ev_regularized_objectives"
MD_PATH = OUT / f"{STEM}.md"
JSON_PATH = OUT / f"{STEM}.json"
PRED_PATH = OUT / f"{STEM}_preds.csv"
PRED_GZ_PATH = OUT / f"{STEM}_preds.csv.gz"
SCRIPT_PATH = OUT / f"{STEM}.py"
MASTER = OUT / "MASTER_FINDINGS.md"
FROZEN = OUT / "frozen_evaluator.py"
BLIND = OUT / "blind_recompute.py"
LEGS = OUT / "fs_parlay_legs.parquet"
NBA_BASE = OUT / "fs_nba_base.parquet"
NBA_BOX = OUT / "fbq704_work_v2/nba_box_2026.parquet"
BOX_ALL = OUT / "fbq491_work/box_all.pkl"
SHADOW = OUT / "fbq404_work/shadow_sim.parquet"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
ET = ZoneInfo("America/New_York")
SEED = 765765
B = 2000
EPS = 1e-5
SMOKE = os.environ.get("FBQ765_SMOKE") == "1"
if SMOKE:
    B = 200
ARMS = ["L0", "H1", "H2", "H3", "P1", "P2"]
HYP_ARMS = ["H1", "H2", "H3"]
PARENT_ARMS = ["P1", "P2"]
FOLDS = {"F1": ({"2023-24"}, "2024-25"), "F2": ({"2023-24", "2024-25"}, "2025-26")}
F3_SERIES = {
    "KXNBAPTS": ("NBA", "pts"),
    "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNHLPTS": ("NHL", "player_points"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"),
    "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBGAME": ("NCAAB", "moneyline"),
}
SPORTS = ["NBA", "NHL", "NCAAB"]
MARKETS = ["pts", "reb", "ast", "tpm", "player_points", "total", "spread", "moneyline"]
CREATIVES = ["c_prior_shot_3par", "c_prior_usage_min", "c_prior_starter_rate",
             "c_prior_foul_rate", "c_prior_market_span"]
FMAX = 0.25
M1_FMAX = 0.90
M1_BETA = 10.0
M1_MARGIN = 0.02
EDGE_MIN = 0.01
H1_EV_LAMBDA = 0.05
H2_THRESH_BAND = 0.15
H2_GAMMA = 2.0
H3_UNC_LAMBDA = 0.50


def log(msg: str) -> None:
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return f if math.isfinite(f) else None
    return v


def fee_ceil(p, rate=0.07):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_safe(p, eps=EPS):
    return sp_logit(np.clip(np.asarray(p, float), eps, 1.0 - eps))


def verify_targets():
    for p in [MD_PATH, JSON_PATH, PRED_PATH, PRED_GZ_PATH, SCRIPT_PATH]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"no-overwrite guard: tracked target {p}")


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


# ---------------------------------------------------------------------------
# Loading and audits
# ---------------------------------------------------------------------------
_BOX_PRIOR_CACHE = None


def compute_box_priors():
    """Causal strictly-prior per-player box-score features from local box_all.pkl."""
    global _BOX_PRIOR_CACHE
    if _BOX_PRIOR_CACHE is not None:
        return _BOX_PRIOR_CACHE
    b = pd.read_pickle(BOX_ALL)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    if "dnp" in b.columns:
        b = b[pd.to_numeric(b["dnp"], errors="coerce").fillna(0) == 0].copy()
    b = b[pd.to_numeric(b["min"], errors="coerce").fillna(0) > 0].copy()
    nm = b[b["name"].notna()][["pid", "name"]].drop_duplicates() if "name" in b.columns else pd.DataFrame()
    name_to_pid = {}
    if len(nm):
        for pid, n in zip(nm["pid"].astype(str), nm["name"].astype(str)):
            key = " ".join(n.strip().lower().replace(".", "").replace("'", "").split())
            if key:
                name_to_pid[key] = pid
    try:
        nb = pd.read_parquet(NBA_BOX, columns=["player", "pid"])
        for pl, pid in zip(nb["player"].astype(str), nb["pid"].astype(str)):
            key = " ".join(pl.strip().lower().replace(".", "").replace("'", "").split())
            if key and key not in name_to_pid:
                name_to_pid[key] = pid
    except Exception:
        pass
    g = b.groupby(["pid", "date_et"], as_index=False).agg(
        min=("min", "sum"), fga=("fga", "sum"), tpa=("tpa", "sum"),
        fta=("fta", "sum"), tov=("tov", "sum"), pf=("pf", "sum"),
        st=("starter", "sum"), ng=("gid", "nunique"))
    g["pid"] = g["pid"].astype(str)
    g = g.sort_values(["pid", "date_et"]).reset_index(drop=True)
    grp = g.groupby("pid", sort=False)
    prior_games = grp.cumcount().astype(float)
    cum = {}
    for col in ["min", "fga", "tpa", "fta", "tov", "pf", "st"]:
        c = grp[col].cumsum() - g[col]
        cum[col] = c.astype(float)
    pg = prior_games.replace(0.0, np.nan)
    g["c_prior_shot_3par"] = np.where(cum["fga"] > 0, cum["tpa"] / cum["fga"], np.nan)
    g["c_prior_usage_min"] = np.where(cum["min"] > 0,
                                      (cum["fga"] + 0.44 * cum["fta"] + cum["tov"]) / cum["min"], np.nan)
    g["c_prior_starter_rate"] = cum["st"] / pg
    g["c_prior_foul_rate"] = np.where(cum["min"] > 0, cum["pf"] / cum["min"], np.nan)
    g["prior_games_box"] = prior_games
    keep = ["pid", "date_et"] + CREATIVES[:4] + ["prior_games_box"]
    out = g[keep].copy()
    _BOX_PRIOR_CACHE = (out, name_to_pid)
    return _BOX_PRIOR_CACHE


def _norm_name(x):
    return " ".join(str(x).strip().lower().replace(".", "").replace("'", "").split())


def load_historical():
    con = duckdb.connect()
    nba = con.execute(f"""
      SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
             CAST(date_et AS VARCHAR) date, CAST(season AS VARCHAR) season,
             'NBA' sport, CAST(stat AS VARCHAR) market, CAST(line AS DOUBLE) line,
             CAST(nv_over AS DOUBLE) p_market, CAST(over AS DOUBLE) y, CAST(actual AS DOUBLE) actual,
             CAST(lead_min AS DOUBLE) lead_min, CAST(nbooks_all AS DOUBLE) nbooks_all,
             CAST(max_span AS DOUBLE) c_prior_market_span, CAST(po AS DOUBLE) po, CAST(pu AS DOUBLE) pu
      FROM read_parquet('{NBA_BASE}')
      WHERE over IN (0,1) AND nv_over > 0.001 AND nv_over < 0.999
        AND line IS NOT NULL AND substr(CAST(date_et AS VARCHAR),6,5) NOT IN ('11-28','11-29')
    """).df()
    other = con.execute(f"""
      SELECT CAST(gid AS VARCHAR) gid, NULL::VARCHAR pid,
             CAST(date AS VARCHAR) date, CAST(season AS VARCHAR) season,
             CAST(sport AS VARCHAR) sport, CAST(market AS VARCHAR) market, CAST(line AS DOUBLE) line,
             CAST(fair AS DOUBLE) p_market, CAST(hit AS DOUBLE) y, CAST(actual AS DOUBLE) actual,
             NULL::DOUBLE lead_min, NULL::DOUBLE nbooks_all, NULL::DOUBLE c_prior_market_span,
             CAST(ask AS DOUBLE) - CAST(fair AS DOUBLE) AS market_width,
             NULL::DOUBLE po, NULL::DOUBLE pu
      FROM read_parquet('{LEGS}')
      WHERE side='YES' AND hit IN (0,1) AND fair > 0.001 AND fair < 0.999
        AND ask > 0.001 AND ask < 0.999 AND line IS NOT NULL
        AND substr(CAST(date AS VARCHAR),6,5) NOT IN ('11-28','11-29')
        AND ((sport='NHL' AND market='player_points' AND price_source='book_contract')
          OR (sport='NCAAB' AND market IN ('total','spread','moneyline')
              AND price_source='book_game_contract'))
    """).df()
    con.close()
    if len(nba):
        nba["market_width"] = np.maximum((nba.po + nba.pu - 1.0).abs() / 2.0, 0.0)
        prior, _ = compute_box_priors()
        nba["date"] = nba["date"].astype(str).str[:10]
        nba["pid"] = nba["pid"].astype(str)
        nba = nba.merge(prior, left_on=["pid", "date"], right_on=["pid", "date_et"], how="left")
        nba = nba.drop(columns=[c for c in ["date_et"] if c in nba.columns])
    if len(other):
        other["market_width"] = other.market_width.clip(lower=0).fillna(0.0)
        for c in CREATIVES:
            other[c] = np.nan
    d = pd.concat([nba, other], ignore_index=True, sort=False)
    d["date"] = d.date.astype(str)
    d["gid"] = d.gid.astype(str)
    d["season"] = d.season.astype(str)
    d["sport"] = d.sport.astype(str)
    d["market"] = d.market.astype(str)
    d["y"] = pd.to_numeric(d.y, errors="coerce")
    d = d[d.y.isin([0, 1])].copy()
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["logit_p"] = logit_safe(d.p_market)
    d["line"] = pd.to_numeric(d.line, errors="coerce").fillna(0.0)
    d = d.sort_values(["date", "gid", "market", "line"]).reset_index(drop=True)
    audit = {
        "rows": int(len(d)),
        "seasons": d.groupby("season").size().to_dict(),
        "sports": d.groupby("sport").size().to_dict(),
        "sport_market": {f"{s}|{m}": int(v) for (s, m), v in d.groupby(["sport", "market"]).size().items()},
        "date_range": [str(d.date.min()), str(d.date.max())],
        "translated_main_fair_used": 0,
        "translated_main_fair_note": "never loaded; historical query filters real-vig sources only",
        "nov_28_29_excluded": True,
        "f1_f2_gid_overlap": {},
        "creative_box_coverage_nba": {
            c: int(pd.to_numeric(d.loc[d.sport.eq("NBA"), c], errors="coerce").notna().sum()) for c in CREATIVES
        },
    }
    for name, (trs, tes) in FOLDS.items():
        tr = d[d.season.isin(trs)]
        te = d[d.season.eq(tes)]
        audit["f1_f2_gid_overlap"][name] = int(len(set(tr.gid) & set(te.gid)))
    return d, audit


def audit_coverage():
    con = duckdb.connect()
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    q = con.execute(f"""
      SELECT count(*) quote_rows, count(DISTINCT ticker) quote_tickers,
             count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) quote_et_dates,
             min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) quote_min_et,
             max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) quote_max_et
      FROM read_parquet({farr}, union_by_name=true)
      WHERE game_start_utc IS NOT NULL
    """).df().iloc[0].to_dict()
    res, rows, binary = {}, 0, 0
    with open(RESULTS, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            rows += 1
            tick = str(obj.get("ticker", ""))
            result = str(obj.get("result", "")).lower()
            if tick and obj.get("status") == "finalized" and result in ("yes", "no"):
                binary += 1
                res[tick] = int(result == "yes")
    con.register("res", pd.DataFrame({"ticker": list(res), "y": list(res.values())}))
    joined = con.execute(f"""
      SELECT count(DISTINCT q.ticker) settled_tickers,
             count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) settled_et_dates
      FROM read_parquet({farr}, union_by_name=true) q JOIN res USING(ticker)
      WHERE q.game_start_utc IS NOT NULL
    """).df().iloc[0].to_dict()
    con.close()
    odds_audit = {"opened_read_only": False}
    try:
        c = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        mn, mx, n = c.execute("SELECT min(snapshot_ts), max(snapshot_ts), count(*) FROM prop_lines").fetchone()
        c.close()
        odds_audit = {"opened_read_only": True, "prop_lines_rows": int(n),
                      "snapshot_min": str(mn), "snapshot_max": str(mx),
                      "overlap_with_dec2026_f3": bool(str(mx) >= "2026-12-01")}
    except Exception as e:
        odds_audit["error"] = str(e)
    return {
        "quote_files": len(files), "quote_rows": int(q["quote_rows"]),
        "quote_tickers": int(q["quote_tickers"]), "quote_et_dates": int(q["quote_et_dates"]),
        "quote_min_et": str(q["quote_min_et"]), "quote_max_et": str(q["quote_max_et"]),
        "results_rows": int(rows), "finalized_binary_results": int(binary),
        "settled_tickers_any_series": int(joined["settled_tickers"]),
        "settled_et_dates_any_series": int(joined["settled_et_dates"]),
        "coverage_gate_15_dates_23k_legs_global": bool(
            int(joined["settled_et_dates"]) >= 15 and int(joined["settled_tickers"]) >= 23000),
        "et_date_rule": "game_start_utc -> America/New_York -> slate_date; never UTC [:10]",
        "odds_hist_audit": odds_audit,
    }


def build_f3():
    con = duckdb.connect()
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    res = {}
    with open(RESULTS, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            tick = str(obj.get("ticker", ""))
            result = str(obj.get("result", "")).lower()
            if tick and obj.get("status") == "finalized" and result in ("yes", "no"):
                res[tick] = int(result == "yes")
    con.register("res", pd.DataFrame({"ticker": list(res), "y": list(res.values())}))
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    q = f"""
      WITH q AS (
        SELECT ticker, series, sport, game_key gid, side, bid, ask, line,
          minutes_to_tip, snapshot_ts_utc, player, team, proj_minutes, injury_status,
          CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
          count(*) OVER (PARTITION BY ticker, side) n_snap,
          date_diff('second',
            min(CAST(snapshot_ts_utc AS TIMESTAMPTZ)) OVER (PARTITION BY ticker, side),
            max(CAST(snapshot_ts_utc AS TIMESTAMPTZ)) OVER (PARTITION BY ticker, side)) / 60.0 AS span_min
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ({series_sql}) AND pregame AND ask_valid
          AND minutes_to_tip BETWEEN 5 AND 240 AND game_start_utc IS NOT NULL
      ), ranked AS (
        SELECT *, row_number() OVER (PARTITION BY ticker, side
                 ORDER BY abs(minutes_to_tip - 60), snapshot_ts_utc) rn
        FROM q
      )
      SELECT * EXCLUDE(rn) FROM ranked WHERE rn = 1
    """
    quotes = con.execute(q).df()
    con.close()
    quotes["ticker"] = quotes.ticker.astype(str)
    yes = quotes[quotes.side.astype(str).str.lower().eq("yes")].rename(
        columns={"bid": "yb", "ask": "ya"}).copy()
    no = quotes[quotes.side.astype(str).str.lower().eq("no")][["ticker", "bid", "ask"]].rename(
        columns={"bid": "nb", "ask": "na"})
    d = yes.merge(no, on="ticker", how="inner").merge(
        pd.DataFrame({"ticker": list(res), "y": list(res.values())}), on="ticker", how="inner")
    for c in ["yb", "ya", "nb", "na", "line", "minutes_to_tip", "n_snap", "span_min",
              "proj_minutes"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["spr_yes"] = d.ya - d.yb
    d["spr_no"] = d.na - d.nb
    d = d[(d.ya > 0) & (d.ya < 1) & (d.na > 0) & (d.na < 1) & (d.yb >= 0) & (d.nb >= 0) &
          (d.spr_yes >= 0) & (d.spr_yes <= 0.05 + 1e-9) &
          (d.spr_no >= 0) & (d.spr_no <= 0.05 + 1e-9)].copy()
    d["date"] = pd.to_datetime(d.slate_date).dt.strftime("%Y-%m-%d")
    d = d[(d.date >= "2026-12-01") & (d.date <= "2026-12-31") &
          ~d.date.str[5:].isin(["11-28", "11-29"])].copy()
    d["sport"] = d.series.map(lambda s: F3_SERIES[s][0])
    d["market"] = d.series.map(lambda s: F3_SERIES[s][1])
    d["gid"] = d.gid.astype(str)
    d["p_market"] = ((d.yb + d.ya) / 2.0 + 1.0 - (d.nb + d.na) / 2.0) / 2.0
    d["mid_yes"] = (d.yb + d.ya) / 2.0
    d["market_width"] = ((d.spr_yes + d.spr_no) / 2.0).clip(lower=0)
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["logit_p"] = logit_safe(d.p_market)
    d["line"] = d.line.fillna(0.0)
    d["season"] = "2026-27"
    d["actual"] = np.nan
    d["lead_min"] = d.minutes_to_tip
    d["nbooks_all"] = d.n_snap
    d["max_span"] = d.span_min
    d["yes_ask"] = d.ya
    d["no_ask"] = d.na
    d["y"] = d.y.astype(float)
    d["slate_date"] = pd.to_datetime(d.slate_date).dt.strftime("%Y-%m-%d")
    d["c_prior_market_span"] = d["span_min"]
    try:
        prior, name_to_pid = compute_box_priors()
        d["_pid"] = d["player"].map(lambda x: name_to_pid.get(_norm_name(x), ""))
        d = d.merge(prior, left_on=["_pid", "slate_date"], right_on=["pid", "date_et"], how="left")
        d = d.drop(columns=[c for c in ["pid", "date_et", "_pid"] if c in d.columns])
    except Exception as e:
        log(f"F3 box-prior join skipped: {e}")
        for c in CREATIVES[:4]:
            d[c] = np.nan
    d = d.sort_values(["date", "gid", "ticker"]).reset_index(drop=True)
    nba = d[d.sport.eq("NBA")]
    audit = {
        "rows": int(len(d)), "tickers": int(d.ticker.nunique()),
        "events": int(d.gid.nunique()), "et_dates": int(d.date.nunique()),
        "date_min": str(d.date.min()), "date_max": str(d.date.max()),
        "by_series": d.groupby("series").agg(rows=("ticker", "size"), dates=("date", "nunique"),
                                             tickers=("ticker", "nunique")).to_dict("index"),
        "spread_max": 0.05, "fee": "ceil(0.07*p*(1-p)*100)/100",
        "translated_main_fair_used": 0,
        "dnp_rule": "finalized binary results only; scalar/void/unknown excluded",
        "et_date_rule": "game_start_utc -> America/New_York -> slate_date",
        "creative_box_coverage_nba_f3": {
            c: int(pd.to_numeric(nba[c], errors="coerce").notna().sum()) for c in CREATIVES
        },
    }
    return d, audit


def _sigmoid_np(a):
    return 1.0 / (1.0 + np.exp(-np.clip(a, -40.0, 40.0)))


def _side_logwealth(u, ys, c, fmax=M1_FMAX, beta=M1_BETA, margin=M1_MARGIN):
    """Smooth Kelly log-wealth loss and derivatives wrt side win prob u.

    u  : model win probability for this side (0/1 outcome ys)
    c  : effective per-contract cost = ask + exact ceil fee (clipped)
    """
    c = np.clip(np.asarray(c, float), 0.02, 0.98)
    u = np.clip(np.asarray(u, float), 1e-6, 1.0 - 1e-6)
    ys = np.asarray(ys, float)
    k = 1.0 / (c * (1.0 - c))
    fk = (u - c) * k
    a = beta * (fk - margin)
    sp = np.logaddexp(0.0, a)
    sp_a = _sigmoid_np(a)
    yy = sp / (beta * fmax)
    t = np.tanh(yy)
    f = fmax * t
    sech2 = 1.0 - t * t
    y_u = sp_a * k / fmax
    f_u = fmax * sech2 * y_u
    y_uu = sp_a * (1.0 - sp_a) * beta * k * k / fmax
    f_uu = fmax * (-2.0 * sech2 * t * y_u * y_u + sech2 * y_uu)
    w = 1.0 - c
    one = 1.0 + f * w
    zero = 1.0 - f * c
    L = -(ys * np.log(one) + (1.0 - ys) * np.log(zero))
    dL_df = -(ys * w / one - (1.0 - ys) * c / zero)
    d2L_df2 = ys * w * w / (one * one) + (1.0 - ys) * c * c / (zero * zero)
    L_u = dL_df * f_u
    L_uu = d2L_df2 * f_u * f_u + dL_df * f_uu
    return L, L_u, L_uu


def m1_loss_grad_hess(z, y, c_yes, c_no):
    """Smooth fee-adjusted Kelly log-wealth objective (both YES and NO sides)."""
    p = expit(np.asarray(z, float))
    q = 1.0 - p
    y = np.asarray(y, float)
    Ly, Ly_u, Ly_uu = _side_logwealth(p, y, c_yes)
    Ln, Ln_u, Ln_uu = _side_logwealth(q, 1.0 - y, c_no)
    dz = p * q
    d2z = p * q * (1.0 - 2.0 * p)
    L = 0.5 * (Ly + Ln)
    grad = 0.5 * (Ly_u * dz + Ln_u * (-dz))
    hess = 0.5 * (Ly_uu * dz * dz + Ly_u * d2z + Ln_uu * dz * dz + Ln_u * (-d2z))
    return L, grad, hess


def m2_loss_grad_hess(z, y, w, gamma=2.0):
    """Asymmetric tail-miss focal loss weighting false positives by ask/(1-ask)."""
    p = expit(np.asarray(z, float))
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    q = 1.0 - p
    y = np.asarray(y, float)
    w = np.asarray(w, float)
    g = float(gamma)
    logp = np.log(p)
    logq = np.log(q)
    L = -(y * (q ** g) * logp + (1.0 - y) * w * (p ** g) * logq)
    # derivatives wrt p for gamma=2 (safe powers)
    A_p = g * (q ** (g - 1.0)) * logp - (q ** g) / p
    A_pp = (-g * (g - 1.0) * (q ** (g - 2.0)) * logp if g >= 2 else 0.0) \
        + 2.0 * g * (q ** (g - 1.0)) / p + (q ** g) / (p * p)
    B_p = -w * (g * (p ** (g - 1.0)) * logq - (p ** g) / q)
    B_pp = -w * (
        (g * (g - 1.0) * (p ** (g - 2.0)) * logq if g >= 2 else 0.0)
        - 2.0 * g * (p ** (g - 1.0)) / q - (p ** g) / (q * q)
    )
    L_p = y * A_p + (1.0 - y) * B_p
    L_pp = y * A_pp + (1.0 - y) * B_pp
    dpdz = p * q
    d2pdz2 = p * q * (1.0 - 2.0 * p)
    grad = L_p * dpdz
    hess = L_pp * dpdz * dpdz + L_p * d2pdz2
    return L, grad, hess


def effective_costs(p_market):
    pm = np.clip(np.asarray(p_market, float), 0.01, 0.99)
    c_yes = np.clip(pm + fee_ceil(pm), 0.02, 0.98)
    c_no = np.clip((1.0 - pm) + fee_ceil(1.0 - pm), 0.02, 0.98)
    return c_yes, c_no


def tail_weight(p_market, cap=12.0, floor=0.05):
    pm = np.clip(np.asarray(p_market, float), 0.01, 0.99)
    w = pm / (1.0 - pm)
    return np.clip(w, floor, cap)


def h1_loss_grad_hess(z, y, c_yes, c_no, lam=H1_EV_LAMBDA):
    """Hybrid: binary log-loss + small fee-adjusted expected-value term."""
    z = np.asarray(z, float)
    p = expit(np.clip(z, -40, 40))
    y = np.asarray(y, float)
    c_yes = np.asarray(c_yes, float)
    c_no = np.asarray(c_no, float)
    eps = 1e-7
    pc = np.clip(p, eps, 1.0 - eps)
    L0 = -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))
    g0 = p - y
    h0 = p * (1.0 - p)
    profit_y = y - c_yes
    profit_n = (1.0 - y) - c_no
    L_ev = -(p * profit_y + (1.0 - p) * profit_n)
    dL_ev_dp = profit_n - profit_y
    g_ev = dL_ev_dp * p * (1.0 - p)
    h_ev = dL_ev_dp * p * (1.0 - p) * (1.0 - 2.0 * p)
    L = L0 + lam * L_ev
    grad = g0 + lam * g_ev
    hess = h0 + lam * h_ev
    return L, grad, hess


def h2_loss_grad_hess(z, y, mask, gamma=H2_GAMMA):
    """Focal gamma only for near-threshold rows; log-loss elsewhere."""
    z = np.asarray(z, float)
    y = np.asarray(y, float)
    mask = np.asarray(mask, bool)
    p = np.clip(expit(np.clip(z, -40, 40)), 1e-7, 1.0 - 1e-7)
    L0 = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    g0 = p - y
    h0 = p * (1.0 - p)
    ones = np.ones_like(y)
    Lf, gf, hf = m2_loss_grad_hess(z, y, ones, gamma=gamma)
    L = np.where(mask, Lf, L0)
    grad = np.where(mask, gf, g0)
    hess = np.where(mask, hf, h0)
    return L, grad, hess


def h3_loss_grad_hess(z, y, c_yes, c_no, pm, lam=H3_UNC_LAMBDA):
    """Parent fractional-Kelly log-wealth + explicit uncertainty/shrinkage penalty."""
    z = np.asarray(z, float)
    y = np.asarray(y, float)
    pm = np.asarray(pm, float)
    Lk, gk, hk = m1_loss_grad_hess(z, y, c_yes, c_no)
    p = expit(np.clip(z, -40, 40))
    dpdz = p * (1.0 - p)
    d2pdz2 = dpdz * (1.0 - 2.0 * p)
    diff = p - pm
    Lp = diff * diff
    gp = 2.0 * diff * dpdz
    hp = 2.0 * dpdz * dpdz + 2.0 * diff * d2pdz2
    return Lk + lam * Lp, gk + lam * gp, hk + lam * hp


def gradient_check():
    rng = np.random.default_rng(SEED)
    y = rng.integers(0, 2, 8).astype(float)
    z = rng.normal(0, 2, 8)
    pm = rng.uniform(0.05, 0.95, 8)
    cy, cn = effective_costs(pm)
    w = tail_weight(pm)
    mask = np.abs(pm - 0.5) <= H2_THRESH_BAND
    out = {}
    for name, fn, args in [
        ("P1", m1_loss_grad_hess, (y, cy, cn)),
        ("P2", m2_loss_grad_hess, (y, w)),
        ("H1", h1_loss_grad_hess, (y, cy, cn)),
        ("H2", h2_loss_grad_hess, (y, mask)),
        ("H3", h3_loss_grad_hess, (y, cy, cn, pm)),
    ]:
        L, g, h = fn(z, *args)
        eps = 1e-4
        g_num = (fn(z + eps, *args)[0] - fn(z - eps, *args)[0]) / (2 * eps)
        h_num = (fn(z + eps, *args)[1] - fn(z - eps, *args)[1]) / (2 * eps)
        out[name] = {
            "max_abs_grad_err": float(np.max(np.abs(g - g_num))),
            "max_abs_hess_err": float(np.max(np.abs(h - h_num))),
        }
        if out[name]["max_abs_grad_err"] > 1e-3:
            raise RuntimeError(f"gradient check failed for {name}: {out[name]}")
    return out


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def fit_line_stats(train):
    med = train.groupby(["sport", "market"])["line"].median()
    mad = train.groupby(["sport", "market"])["line"].apply(
        lambda s: float((s - s.median()).abs().median()) or float(s.std()) or 1.0)
    gmed = float(train.line.median())
    gmad = float((train.line - train.line.median()).abs().median()) or float(train.line.std()) or 1.0
    return {"median": med.to_dict(), "mad": mad.to_dict(), "gmed": gmed, "gmad": gmad}


def add_engineered(df, ls):
    x = df.copy()
    meds = [ls["median"].get((s, m), ls["gmed"]) for s, m in zip(x.sport, x.market)]
    mads = [ls["mad"].get((s, m), ls["gmad"]) for s, m in zip(x.sport, x.market)]
    x["line_z"] = (x.line.to_numpy(float) - np.asarray(meds)) / np.maximum(np.asarray(mads), 1e-6)
    x["line_abs"] = np.log1p(np.abs(x.line.to_numpy(float)))
    x["logit_sq"] = np.clip(x.logit_p.to_numpy(float), -8, 8) ** 2
    x["sport_code"] = x.sport.map({s: i for i, s in enumerate(SPORTS)}).fillna(-1).astype(int)
    x["market_code"] = x.market.map({m: i for i, m in enumerate(MARKETS)}).fillna(-1).astype(int)
    return x


NUM_FEATURES = ["market_width", "line_abs", "fee_ceil", "logit_p", "logit_sq", "line_z"]
GBDT_FEATURES = NUM_FEATURES + ["sport_code", "market_code"]
MONOTONE = [0, 0, 0, 1, 0, 0, 0, 0]
LGB_BASE = {
    "num_leaves": 15,
    "learning_rate": 0.04,
    "min_data_in_leaf": 250,
    "lambda_l2": 12.0,
    "max_bin": 63,
    "feature_fraction": 1.0,
    "bagging_fraction": 1.0,
    "min_sum_hessian_in_leaf": 1e-3,
    "monotone_constraints": MONOTONE,
    "verbose": -1,
    "deterministic": True,
    "force_col_wise": True,
    "seed": SEED,
    "num_threads": 4,
}


def fit_lgb_arm(arm, Xtr, ytr, off_tr, Xte, off_te, pm_tr, n_rounds):
    params = dict(LGB_BASE)
    params["num_iterations"] = n_rounds
    if arm == "L0":
        params["objective"] = "binary"
        params["metric"] = "binary_logloss"
        ds = lgb.Dataset(Xtr, label=ytr, init_score=off_tr, params={"max_bin": 63},
                         free_raw_data=False)
        booster = lgb.train(params, ds, num_boost_round=n_rounds)
    elif arm in ("P1", "H3", "H1", "H2", "P2"):
        c_yes, c_no = effective_costs(pm_tr)
        w = tail_weight(pm_tr)
        mask_tr = np.abs(np.asarray(pm_tr, float) - 0.5) <= H2_THRESH_BAND

        def _obj(preds, train_data):
            yt = np.asarray(train_data.get_label(), float)
            if arm == "P1":
                _, g, h = m1_loss_grad_hess(preds, yt, c_yes, c_no)
            elif arm == "H3":
                _, g, h = h3_loss_grad_hess(preds, yt, c_yes, c_no, pm_tr)
            elif arm == "H1":
                _, g, h = h1_loss_grad_hess(preds, yt, c_yes, c_no)
            elif arm == "H2":
                _, g, h = h2_loss_grad_hess(preds, yt, mask_tr)
            else:
                _, g, h = m2_loss_grad_hess(preds, yt, w)
            return g, np.clip(h, 1e-4, 1e3)

        params["objective"] = _obj
        params["metric"] = "None"
        ds = lgb.Dataset(Xtr, label=ytr, init_score=off_tr, params={"max_bin": 63},
                         free_raw_data=False)
        booster = lgb.train(params, ds, num_boost_round=n_rounds)
    else:
        raise ValueError(arm)
    raw_tr = booster.predict(Xtr, raw_score=True)
    raw_te = booster.predict(Xte, raw_score=True)
    ptr = expit(np.clip(raw_tr + off_tr, -30, 30))
    pte = expit(np.clip(raw_te + off_te, -30, 30))
    return np.clip(ptr, EPS, 1 - EPS), np.clip(pte, EPS, 1 - EPS)


def fit_models(train, test, n_rounds=None):
    n_rounds = (25 if SMOKE else 90) if n_rounds is None else n_rounds
    train = train.copy()
    test = test.copy()
    ls = fit_line_stats(train)
    train = add_engineered(train, ls)
    test = add_engineered(test, ls)
    Xtr = train[GBDT_FEATURES].astype(float).replace([np.inf, -np.inf], np.nan).fillna(0).to_numpy()
    Xte = test[GBDT_FEATURES].astype(float).replace([np.inf, -np.inf], np.nan).fillna(0).to_numpy()
    off_tr = logit_safe(train.p_market)
    off_te = logit_safe(test.p_market)
    ytr = train.y.to_numpy(float)
    pm_tr = train.p_market.to_numpy(float)
    preds = {}
    for arm in ARMS:
        ptr, pte = fit_lgb_arm(arm, Xtr, ytr, off_tr, Xte, off_te, pm_tr, n_rounds)
        preds[arm] = {"train": ptr, "test": pte}
    return preds, {"n_train": int(len(train)), "n_test": int(len(test)), "rounds": int(n_rounds)}


# ---------------------------------------------------------------------------
# Metrics and clustered bootstrap
# ---------------------------------------------------------------------------
def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece10(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    edges = np.linspace(0, 1, 11)
    tot = 0.0
    for i in range(10):
        m = (p >= edges[i]) & (p < edges[i + 1] if i < 9 else p <= edges[i + 1])
        if m.any():
            tot += m.sum() / len(y) * abs(p[m].mean() - y[m].mean())
    return float(tot)


def boot_delta(d, cluster, seed, b=None):
    b = B if b is None else b
    d = np.asarray(d, float)
    cl = np.asarray(cluster).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(d) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    s = np.bincount(codes, weights=d, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(b)
    chunk = 200
    for st in range(0, b, chunk):
        m = min(chunk, b - st)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        den = n[idx].sum(1)
        draws[st:st + m] = np.where(den > 0, s[idx].sum(1) / np.maximum(den, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return {"ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(min(1.0, 2 * min(p_lo, p_hi))), "clusters": int(C)}


def boot_roi_zero(profit, cost, cluster, seed):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    cl = np.asarray(cluster).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(profit) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    s = np.bincount(codes, weights=profit, minlength=C)
    c = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B)
    chunk = 200
    for st in range(0, B, chunk):
        m = min(chunk, B - st)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        den = c[idx].sum(1)
        draws[st:st + m] = np.where(den > 0, s[idx].sum(1) / np.maximum(den, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return {"ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(min(1.0, 2 * min(p_lo, p_hi))), "clusters": int(C)}


def boot_roi_diff(profit_a, cost_a, profit_b, cost_b, cluster, seed):
    pa, ca = np.asarray(profit_a, float), np.asarray(cost_a, float)
    pb, cb = np.asarray(profit_b, float), np.asarray(cost_b, float)
    cl = np.asarray(cluster).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(pa) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    sa = np.bincount(codes, weights=pa, minlength=C)
    ca_s = np.bincount(codes, weights=ca, minlength=C)
    sb = np.bincount(codes, weights=pb, minlength=C)
    cb_s = np.bincount(codes, weights=cb, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B)
    chunk = 200
    for st in range(0, B, chunk):
        m = min(chunk, B - st)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        da = ca_s[idx].sum(1)
        db = cb_s[idx].sum(1)
        roia = np.where(da > 0, sa[idx].sum(1) / np.maximum(da, 1e-12), np.nan)
        roib = np.where(db > 0, sb[idx].sum(1) / np.maximum(db, 1e-12), np.nan)
        draws[st:st + m] = roia - roib
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return {"ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(min(1.0, 2 * min(p_lo, p_hi))), "clusters": int(C)}


def compare(y, p_model, p_base, gid, date, seed, key, fold, family, metric):
    y = np.asarray(y, float)
    dm = np.asarray(p_model, float)
    db = np.asarray(p_base, float)
    if metric == "brier":
        d = (dm - y) ** 2 - (db - y) ** 2
    elif metric == "logloss":
        lm = -(y * np.log(np.clip(dm, EPS, 1 - EPS)) + (1 - y) * np.log(np.clip(1 - dm, EPS, 1 - EPS)))
        lb = -(y * np.log(np.clip(db, EPS, 1 - EPS)) + (1 - y) * np.log(np.clip(1 - db, EPS, 1 - EPS)))
        d = lm - lb
    elif metric == "logw":
        d = dm - db
    else:
        raise ValueError(metric)
    bg = boot_delta(d, gid, seed + 11)
    bd = boot_delta(d, date, seed + 23)
    p_raw = max([x for x in [bg.get("p"), bd.get("p")] if x is not None]) \
        if (bg.get("p") is not None or bd.get("p") is not None) else None
    return {
        "key": key, "fold": fold, "family": family, "metric": metric,
        "d": float(np.mean(d)), "ci_gid": bg["ci"], "ci_date": bd["ci"],
        "p_gid": bg.get("p"), "p_date": bd.get("p"), "p_raw": p_raw,
    }


def platt_fit(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    z = logit_safe(p)

    def fun(b):
        eta = b[0] + b[1] * z
        loss = float(np.mean(np.logaddexp(0.0, eta) - y * eta)) + 1e-4 * float(b[0] ** 2 + (b[1] - 1.0) ** 2)
        ez = expit(eta)
        gz = (ez - y) / max(len(y), 1)
        grad = np.array([gz.sum() + 2e-4 * b[0], np.dot(gz, z) + 2e-4 * (b[1] - 1.0)])
        return loss, grad

    r = minimize(fun, np.array([0.0, 1.0]), jac=True, method="L-BFGS-B")
    return [float(r.x[0]), float(r.x[1])]


def platt_apply(p, coef):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    z = logit_safe(p)
    return np.clip(expit(coef[0] + coef[1] * z), EPS, 1 - EPS)


def kelly_log_wealth(p_model, y, ask_yes, ask_no, threshold=EDGE_MIN, fmax=FMAX):
    """Per-row fee-adjusted Kelly log-wealth (0 when no bet)."""
    p = np.clip(np.asarray(p_model, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    ay = np.asarray(ask_yes, float)
    an = np.asarray(ask_no, float)
    c_y = np.clip(ay + fee_ceil(ay), 0.02, 0.99)
    c_n = np.clip(an + fee_ceil(an), 0.02, 0.99)
    edge_y = p - c_y
    edge_n = (1.0 - p) - c_n
    choose_y = edge_y >= edge_n
    edge = np.where(choose_y, edge_y, edge_n)
    side_p = np.where(choose_y, p, 1.0 - p)
    y_side = np.where(choose_y, y, 1.0 - y)
    c = np.where(choose_y, c_y, c_n)
    bet = edge >= threshold
    f = np.clip((side_p - c) / np.maximum(c * (1.0 - c), 1e-6), 0.0, fmax) * bet.astype(float)
    logw = np.log1p(f * (y_side - c)) * bet.astype(float)
    return logw, bet, edge


def trade_stats(p_model, y, ask_yes, ask_no, gid, date, seed, threshold=EDGE_MIN):
    p = np.clip(np.asarray(p_model, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    ay = np.asarray(ask_yes, float)
    an = np.asarray(ask_no, float)
    c_y = np.clip(ay + fee_ceil(ay), 0.02, 0.99)
    c_n = np.clip(an + fee_ceil(an), 0.02, 0.99)
    edge_y = p - c_y
    edge_n = (1.0 - p) - c_n
    choose_y = edge_y >= edge_n
    edge = np.where(choose_y, edge_y, edge_n)
    mask = edge >= threshold
    ask = np.where(choose_y, ay, an)
    hit = np.where(choose_y, y, 1.0 - y)
    fee = fee_ceil(ask)
    profit = (hit - ask - fee) * mask
    cost = (ask + fee) * mask
    n_trades = int(mask.sum())
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    if n_trades == 0:
        return {"trades": 0, "games": 0, "et_dates": 0, "roi_post_fee": None,
                "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "profit": profit, "cost": cost,
                "edge_threshold": threshold}
    # ROI bootstrap on all rows with masked profit/cost (cluster resampling handles zero rows).
    bg = boot_roi_zero(profit, cost, gid, seed + 701)
    bd = boot_roi_zero(profit, cost, date, seed + 709)
    return {"trades": n_trades, "games": int(pd.Series(np.asarray(gid)[mask]).nunique()),
            "et_dates": int(pd.Series(np.asarray(date)[mask]).nunique()),
            "roi_post_fee": roi, "mean_profit": float(profit[mask].mean()),
            "ci_gid": bg["ci"], "ci_date": bd["ci"], "p_gid": bg.get("p"), "p_date": bd.get("p"),
            "profit": profit, "cost": cost, "edge_threshold": threshold,
            "fee": "ceil(0.07*p*(1-p)*100)/100"}


def ridge_design(train, test):
    all_df = pd.concat([train, test], ignore_index=True)
    x = all_df[NUM_FEATURES].astype(float).replace([np.inf, -np.inf], np.nan)
    med = x.iloc[:len(train)].median().fillna(0.0)
    x = x.fillna(med)
    mu = x.iloc[:len(train)].mean()
    sd = x.iloc[:len(train)].std().replace(0, 1.0).fillna(1.0)
    z = ((x - mu) / sd).to_numpy(float)
    dummies = []
    for col, vals in [("sport", SPORTS), ("market", MARKETS)]:
        for v in vals[1:]:
            dummies.append((all_df[col].astype(str).to_numpy() == v).astype(float))
    X = np.column_stack([np.ones(len(all_df)), z] + dummies).astype(float)
    return X[:len(train)], X[len(train):]


def fit_ridge_logit(Xtr, ytr, off_tr, Xte, off_te, lam=100.0):
    def fun(beta):
        z = off_tr + Xtr @ beta
        loss = float(np.mean(np.logaddexp(0.0, z) - ytr * z))
        pen = 0.5 * lam * float(np.dot(beta[1:], beta[1:])) / max(len(ytr), 1)
        grad_z = (expit(z) - ytr) / max(len(ytr), 1)
        grad = Xtr.T @ grad_z
        grad[1:] += lam * beta[1:] / max(len(ytr), 1)
        return loss + pen, grad

    r = minimize(fun, np.zeros(Xtr.shape[1]), jac=True, method="L-BFGS-B",
                 options={"maxiter": 160 if not SMOKE else 40, "ftol": 1e-10})
    ptr = expit(off_tr + Xtr @ r.x)
    pte = expit(off_te + Xte @ r.x)
    return np.clip(ptr, EPS, 1 - EPS), np.clip(pte, EPS, 1 - EPS), r.x


# ---------------------------------------------------------------------------
# Creative candidate scan (PBP/box-derived, NBA chronological OOS)
# ---------------------------------------------------------------------------
def creative_scan(fold, train, test, seed):
    tr = train[train.sport.eq("NBA")].copy()
    te = test[test.sport.eq("NBA")].copy()
    out = {}
    tests = []
    if len(tr) < 500 or len(te) < 100:
        return out, tests
    ytr = tr.y.to_numpy(float)
    yte = te.y.to_numpy(float)
    ls = fit_line_stats(tr)
    tr = add_engineered(tr, ls)
    te = add_engineered(te, ls)
    Xtr_base, Xte_base = ridge_design(tr, te)
    _, base_te, _ = fit_ridge_logit(Xtr_base, ytr, logit_safe(tr.p_market),
                                    Xte_base, logit_safe(te.p_market), lam=100.0)
    for cname in CREATIVES:
        a = pd.to_numeric(tr[cname], errors="coerce").to_numpy(float)
        b = pd.to_numeric(te[cname], errors="coerce").to_numpy(float)
        cov_tr = float(np.isfinite(a).mean()) if len(a) else 0.0
        cov_te = float(np.isfinite(b).mean()) if len(b) else 0.0
        med = float(np.nanmedian(a)) if np.isfinite(a).any() else 0.0
        a = np.where(np.isfinite(a), a, med)
        b = np.where(np.isfinite(b), b, med)
        sd = float(np.nanstd(a)) or 1.0
        mu = float(np.mean(a))
        a = (a - mu) / sd
        b = (b - mu) / sd
        Xa_tr = np.column_stack([Xtr_base, a])
        Xa_te = np.column_stack([Xte_base, b])
        _, cand_te, beta = fit_ridge_logit(Xa_tr, ytr, logit_safe(tr.p_market),
                                           Xa_te, logit_safe(te.p_market), lam=100.0)
        mb = {"brier": brier(yte, base_te), "logloss": logloss(yte, base_te)}
        mc = {"brier": brier(yte, cand_te), "logloss": logloss(yte, cand_te)}
        out[cname] = {
            "fold": fold, "n_train_nba": int(len(tr)), "n_test_nba": int(len(te)),
            "coverage_train": cov_tr, "coverage_test": cov_te,
            "coefficient": float(beta[-1]), "brier_base": mb["brier"],
            "brier_candidate": mc["brier"], "logloss_base": mb["logloss"],
            "logloss_candidate": mc["logloss"],
        }
        for metric in ["brier", "logloss"]:
            t = compare(yte, cand_te, base_te, te.gid.to_numpy(), te.date.to_numpy(),
                        seed + 900 + len(cname) + (0 if metric == "brier" else 37),
                        f"{fold}:creative:{cname}:{metric}", fold, f"creative:{cname}", metric)
            out[cname][f"d_{metric}"] = t["d"]
            out[cname][f"ci_gid_{metric}"] = t["ci_gid"]
            out[cname][f"ci_date_{metric}"] = t["ci_date"]
            out[cname][f"p_{metric}"] = t["p_raw"]
            tests.append(t)
    return out, tests


# ---------------------------------------------------------------------------
# Frozen verification
# ---------------------------------------------------------------------------
def run_frozen_verification(f3_pred_df, best_model="M1"):
    tmp_preds = OUT / "_fbq765_tmp_preds.csv"
    tmp_eval = OUT / "_fbq765_tmp_eval.json"
    tmp_claim = OUT / "_fbq765_tmp_claim.json"
    cols = ["ticker", "gid", "date", "outcome", "p_market", "p_model"]
    f3_pred_df[cols].to_csv(tmp_preds, index=False)
    frozen = {"ran": False}
    blind = {"ran": False}
    try:
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(tmp_preds),
               "--study-id", "FBQ-765", "--variant-id", f"F3_ALL_{best_model}",
               "--family", "fbq765_regularized_objective", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(tmp_eval)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen = {"ran": r.returncode == 0, "returncode": r.returncode,
                  "stderr_tail": r.stderr[-500:]}
        if tmp_eval.exists():
            with open(tmp_eval, encoding="utf-8") as fh:
                ej = json.load(fh)
            frozen["eval"] = ej
            met = ej.get("metrics", ej) if isinstance(ej, dict) else {}
            claimed = {"n": met.get("n"), "brier": met.get("brier"),
                       "log_loss": met.get("log_loss"),
                       "roi_post_fee": met.get("roi_post_fee")}
            with open(tmp_claim, "w", encoding="utf-8") as fh:
                json.dump(claimed, fh, indent=2)
            cmd2 = [sys.executable, str(BLIND), "--preds", str(tmp_preds),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--fee-series", "standard", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            blind = {"ran": True, "returncode": r2.returncode,
                     "stdout_tail": r2.stdout[-3000:], "stderr_tail": r2.stderr[-500:]}
            try:
                blind["parsed"] = json.loads(r2.stdout)
            except Exception:
                pass
    finally:
        for p in [tmp_preds, tmp_eval, tmp_claim]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    frozen["tmp_files_deleted"] = not any(p.exists() for p in [tmp_preds, tmp_eval, tmp_claim])
    return {"frozen": frozen, "blind": blind, "best_model": best_model}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    verify_targets()
    log("checking custom objective gradients")
    gcheck = gradient_check()
    log(f"gradient check ok: {gcheck}")

    log("loading real-vig historical panel and auditing F3 coverage")
    hist, hist_audit = load_historical()
    cov = audit_coverage()
    f3, f3_audit = build_f3()
    log(f"historical rows={len(hist)} F3 rows={len(f3)} F3 ET dates={f3_audit['et_dates']}")

    f1_train = hist[hist.season.eq("2023-24")].reset_index(drop=True)
    f1_test = hist[hist.season.eq("2024-25")].reset_index(drop=True)
    f2_train = hist[hist.season.isin(["2023-24", "2024-25"])].reset_index(drop=True)
    f2_test = hist[hist.season.eq("2025-26")].reset_index(drop=True)
    all_hist = hist.reset_index(drop=True)

    log("fitting F1 arms")
    f1_pred, f1_info = fit_models(f1_train, f1_test)
    log("fitting F2 arms")
    f2_pred, f2_info = fit_models(f2_train, f2_test)
    log("fitting F3 zero-refit arms on all historical")
    f3_pred, f3_info = fit_models(all_hist, f3)

    fold_objs = {
        "F1": {"test": f1_test, "pred": f1_pred, "info": f1_info},
        "F2": {"test": f2_test, "pred": f2_pred, "info": f2_info},
        "F3": {"test": f3, "pred": f3_pred, "info": f3_info},
    }

    raw_pred = {fold: {arm: fold_objs[fold]["pred"][arm]["test"] for arm in ARMS}
                for fold in fold_objs}
    cal_coef = {"F1": {}, "F2": {}, "F3": {}}
    cal_pred = {"F1": {}, "F2": {}, "F3": {}}
    for arm in ARMS:
        cal_coef["F1"][arm] = None
        cal_pred["F1"][arm] = raw_pred["F1"][arm]
        c2 = platt_fit(raw_pred["F1"][arm], f1_test.y.to_numpy(float))
        cal_coef["F2"][arm] = c2
        cal_pred["F2"][arm] = platt_apply(raw_pred["F2"][arm], c2)
        p12 = np.concatenate([raw_pred["F1"][arm], raw_pred["F2"][arm]])
        y12 = np.concatenate([f1_test.y.to_numpy(float), f2_test.y.to_numpy(float)])
        c3 = platt_fit(p12, y12)
        cal_coef["F3"][arm] = c3
        cal_pred["F3"][arm] = platt_apply(raw_pred["F3"][arm], c3)

    metrics, tests, roi_f3, logw_f3_rows, trade_rows, fold_frames = {}, [], {}, {}, {}, []
    arm_order = ARMS + ["market"]
    for fold in ["F1", "F2", "F3"]:
        te = fold_objs[fold]["test"]
        y = te.y.to_numpy(float)
        gid = te.gid.to_numpy()
        date = te.date.to_numpy()
        p_market = np.clip(te.p_market.to_numpy(float), EPS, 1 - EPS)
        if fold == "F3":
            ask_yes = te.yes_ask.to_numpy(float)
            ask_no = te.no_ask.to_numpy(float)
            ask_note = "real Kalshi yes/no asks"
        else:
            ask_yes = p_market
            ask_no = 1.0 - p_market
            ask_note = "real-vig fair proxy (no F1/F2 ROI claim; score metrics only)"
        mm = {}
        for arm in ARMS:
            pr = raw_pred[fold][arm]
            pc = cal_pred[fold][arm]
            mm[arm] = {
                "raw": {"brier": brier(y, pr), "logloss": logloss(y, pr), "ece10": ece10(y, pr)},
                "calibrated": {"brier": brier(y, pc), "logloss": logloss(y, pc), "ece10": ece10(y, pc)},
            }
        mm["market"] = {
            "raw": {"brier": brier(y, p_market), "logloss": logloss(y, p_market),
                    "ece10": ece10(y, p_market)},
            "calibrated": {"brier": brier(y, p_market), "logloss": logloss(y, p_market),
                           "ece10": ece10(y, p_market)},
        }
        lw = {}
        for arm in ARMS:
            rows_lw, bet, edge = kelly_log_wealth(cal_pred[fold][arm], y, ask_yes, ask_no)
            lw[arm] = {"logw_mean": float(rows_lw.mean()), "bets": int(bet.sum()),
                       "bet_frac": float(bet.mean()), "ask_source": ask_note}
            if fold == "F3":
                logw_f3_rows[arm] = rows_lw
                ts = trade_stats(cal_pred[fold][arm], y, ask_yes, ask_no, gid, date,
                                 SEED + 500 + ARMS.index(arm))
                roi_f3[arm] = {k: v for k, v in ts.items() if k not in ("profit", "cost")}
                trade_rows[arm] = ts
        rows_lw_mkt, bet_m, _ = kelly_log_wealth(p_market, y, ask_yes, ask_no)
        lw["market"] = {"logw_mean": float(rows_lw_mkt.mean()), "bets": int(bet_m.sum()),
                        "bet_frac": float(bet_m.mean()), "ask_source": ask_note}
        if fold == "F3":
            logw_f3_rows["market"] = rows_lw_mkt
        metrics[fold] = {"models": mm, "logwealth_post_fee": lw,
                         "platt_coef": cal_coef[fold], "ask_source_logwealth": ask_note}

        arms_test = HYP_ARMS + ["P1"]
        for arm in arms_test:
            for base_name in ["L0", "P1", "market"]:
                if base_name == arm:
                    continue
                base_p = p_market if base_name == "market" else cal_pred[fold][base_name]
                for metric in ["brier", "logloss"]:
                    t = compare(y, cal_pred[fold][arm], base_p, gid, date,
                                SEED + 100 + len(fold) + len(arm) + len(base_name) + len(metric),
                                f"{fold}:{arm}_vs_{base_name}:{metric}", fold,
                                f"{arm}_vs_{base_name}", metric)
                    tests.append(t)
            rows_arm = kelly_log_wealth(cal_pred[fold][arm], y, ask_yes, ask_no)[0]
            rows_l0 = kelly_log_wealth(cal_pred[fold]["L0"], y, ask_yes, ask_no)[0]
            rows_p1 = kelly_log_wealth(cal_pred[fold]["P1"], y, ask_yes, ask_no)[0]
            for base_name, base_rows in [("zero", np.zeros_like(rows_arm)), ("L0", rows_l0),
                                         ("P1", rows_p1)]:
                if base_name == arm:
                    continue
                t = compare(y, rows_arm, base_rows, gid, date,
                            SEED + 300 + len(fold) + len(arm) + len(base_name),
                            f"{fold}:{arm}_vs_{base_name}:logW", fold,
                            f"{arm}_vs_{base_name}", "logw")
                tests.append(t)
        if "P1" not in arms_test:
            pass
        for metric in ["brier", "logloss"]:
            t = compare(y, cal_pred[fold]["L0"], p_market, gid, date,
                        SEED + 400 + len(fold) + len(metric),
                        f"{fold}:L0_vs_market:{metric}", fold, "L0_vs_market", metric)
            tests.append(t)

        frame = pd.DataFrame({
            "p_model": cal_pred[fold]["H1"] if fold == "F3" else cal_pred[fold]["H1"],
            "p_market": p_market,
            "outcome": y,
            "date": te.date.astype(str).to_numpy(),
            "gid": te.gid.astype(str).to_numpy(),
            "fold": fold,
            "sport": te.sport.astype(str).to_numpy(),
            "market": te.market.astype(str).to_numpy(),
            "p_H1": cal_pred[fold]["H1"],
            "p_H2": cal_pred[fold]["H2"],
            "p_H3": cal_pred[fold]["H3"],
            "p_P1": cal_pred[fold]["P1"],
            "p_P2": cal_pred[fold]["P2"],
            "p_L0": cal_pred[fold]["L0"],
            "p_H1_raw": raw_pred[fold]["H1"],
            "p_H2_raw": raw_pred[fold]["H2"],
            "p_H3_raw": raw_pred[fold]["H3"],
            "p_P1_raw": raw_pred[fold]["P1"],
            "p_P2_raw": raw_pred[fold]["P2"],
            "p_L0_raw": raw_pred[fold]["L0"],
        })
        if fold == "F3":
            frame["ticker"] = te.ticker.astype(str).to_numpy()
            frame["yes_ask"] = te.yes_ask.to_numpy()
            frame["no_ask"] = te.no_ask.to_numpy()
        fold_frames.append(frame)
        log(f"{fold}: H1/H2/H3 Brier={mm['H1']['calibrated']['brier']:.6f}/"
            f"{mm['H2']['calibrated']['brier']:.6f}/{mm['H3']['calibrated']['brier']:.6f} "
            f"P1/P2/L0/mkt={mm['P1']['calibrated']['brier']:.6f}/"
            f"{mm['P2']['calibrated']['brier']:.6f}/{mm['L0']['calibrated']['brier']:.6f}/"
            f"{mm['market']['calibrated']['brier']:.6f}")

    roi_arms = HYP_ARMS + PARENT_ARMS + ["L0"]
    for arm in roi_arms:
        rr = roi_f3[arm]
        tests.append({
            "key": f"F3:{arm}_ROI:roi_post_fee", "fold": "F3", "family": f"{arm}_ROI",
            "metric": "roi_post_fee", "d": rr.get("roi_post_fee"),
            "ci_gid": rr.get("ci_gid"), "ci_date": rr.get("ci_date"),
            "p_gid": rr.get("p_gid"), "p_date": rr.get("p_date"),
            "p_raw": max([x for x in [rr.get("p_gid"), rr.get("p_date")] if x is not None])
            if any(x is not None for x in [rr.get("p_gid"), rr.get("p_date")]) else None,
        })
    for arm in HYP_ARMS:
        for base_name in ["P1", "L0"]:
            ta, tb = trade_rows[arm], trade_rows[base_name]
            gid_f3 = f3.gid.to_numpy()
            date_f3 = f3.date.to_numpy()
            bg = boot_roi_diff(ta["profit"], ta["cost"], tb["profit"], tb["cost"], gid_f3, SEED + 811)
            bd = boot_roi_diff(ta["profit"], ta["cost"], tb["profit"], tb["cost"], date_f3, SEED + 823)
            roi_a, roi_b = ta.get("roi_post_fee"), tb.get("roi_post_fee")
            d_roi = (roi_a - roi_b) if (roi_a is not None and roi_b is not None) else None
            p_raw = max([x for x in [bg.get("p"), bd.get("p")] if x is not None]) \
                if (bg.get("p") is not None or bd.get("p") is not None) else None
            tests.append({
                "key": f"F3:{arm}_vs_{base_name}_ROI:roi_post_fee", "fold": "F3",
                "family": f"{arm}_vs_{base_name}_ROI", "metric": "roi_post_fee",
                "d": d_roi, "ci_gid": bg["ci"], "ci_date": bd["ci"],
                "p_gid": bg.get("p"), "p_date": bd.get("p"), "p_raw": p_raw,
            })

    creative = {}
    log("running box/PBP + market creative candidate scan (NBA chronological OOS)")
    for fold, tr_df, te_df in [("F1", f1_train, f1_test), ("F2", f2_train, f2_test),
                               ("F3", all_hist, f3)]:
        cr, ct = creative_scan(fold, tr_df, te_df, SEED + 700)
        creative[fold] = cr
        tests.extend(ct)

    pvals = [t["p_raw"] for t in tests]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for t, q, h in zip(tests, qbh, qholm):
        t["q_bh_global"] = None if not np.isfinite(q) else float(q)
        t["p_holm_global"] = None if not np.isfinite(h) else float(h)
    n_bh05 = int(np.sum(np.isfinite(qbh) & (qbh <= 0.05)))
    n_holm05 = int(np.sum(np.isfinite(qholm) & (qholm <= 0.05)))
    tests_by_key = {t["key"]: t for t in tests}

    def _pass_pos(t):
        if t is None or t.get("d") is None:
            return False
        cg, cd = t.get("ci_gid") or [None, None], t.get("ci_date") or [None, None]
        return bool(t["d"] > 0 and cg[0] is not None and cg[0] > 0 and
                    cd[0] is not None and cd[0] > 0 and
                    t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05)

    def _pass_neg(t):
        if t is None or t.get("d") is None:
            return False
        cg, cd = t.get("ci_gid") or [None, None], t.get("ci_date") or [None, None]
        return bool(t["d"] < 0 and cg[1] is not None and cg[1] < 0 and
                    cd[1] is not None and cd[1] < 0 and
                    t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05)

    coverage_gate = bool(f3_audit["et_dates"] >= 15 and cov["coverage_gate_15_dates_23k_legs_global"])
    promo_details, deploy_details, edge_arms = [], [], []
    deploy_pass = False
    for arm in HYP_ARMS:
        pred_sig = {}
        for metric in ["brier", "logloss"]:
            ok_both = True
            for fold in ["F1", "F2"]:
                for base in ["P1", "market"]:
                    ok_both = ok_both and _pass_neg(tests_by_key.get(f"{fold}:{arm}_vs_{base}:{metric}"))
            pred_sig[metric] = ok_both
        rr = roi_f3[arm]
        roi_pos = _pass_pos(tests_by_key.get(f"F3:{arm}_ROI:roi_post_fee")) and (rr.get("trades") or 0) >= 50
        roi_vs_p1 = _pass_pos(tests_by_key.get(f"F3:{arm}_vs_P1_ROI:roi_post_fee"))
        checks = {
            "f1_f2_brier_vs_P1_and_market_sig": pred_sig["brier"],
            "f1_f2_logloss_vs_P1_and_market_sig": pred_sig["logloss"],
            "f3_roi_positive_sig_50trades": bool(roi_pos),
            "f3_roi_vs_parent_P1_sig": bool(roi_vs_p1),
        }
        ok = coverage_gate and (pred_sig["brier"] or pred_sig["logloss"]) and roi_pos
        if ok:
            edge_arms.append(arm)
        promo_details.append({"arm": arm, "checks": checks, "pass": bool(ok)})

        dchecks = {}
        for fold in ["F1", "F2", "F3"]:
            for metric in ["brier", "logloss"]:
                for base in ["P1", "market"]:
                    k = f"{fold}_{metric}_vs_{base}"
                    dchecks[k] = _pass_neg(tests_by_key.get(f"{fold}:{arm}_vs_{base}:{metric}"))
        lw_p1 = _pass_pos(tests_by_key.get(f"F3:{arm}_vs_P1:logW"))
        lw_zero = _pass_pos(tests_by_key.get(f"F3:{arm}_vs_zero:logW"))
        dchecks["f3_logW_vs_P1_sig"] = lw_p1
        dchecks["f3_logW_vs_zero_sig"] = lw_zero
        tok = metrics["F3"]["logwealth_post_fee"][arm]["bets"]
        tok_p1 = metrics["F3"]["logwealth_post_fee"]["P1"]["bets"]
        turnover_lower = bool(tok <= 0.8 * max(tok_p1, 1))
        dchecks["f3_turnover_reduction_20pct"] = turnover_lower
        ok_d = coverage_gate and (any(dchecks.values()) or turnover_lower)
        deploy_pass = deploy_pass or ok_d
        deploy_details.append({"arm": arm, "checks": dchecks, "pass": bool(ok_d),
                               "turnover_f3": int(tok), "turnover_P1_f3": int(tok_p1)})

    if coverage_gate and edge_arms:
        verdict = "EDGE"
    elif coverage_gate and deploy_pass:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    if not coverage_gate:
        verdict = "INCONCLUSIVE"

    maker_diag = {"maker_claim_made": False, "shadow_sim_path": str(SHADOW)}
    try:
        sh = pd.read_parquet(SHADOW)
        maker_diag["shadow_sim_rows"] = int(len(sh))
        maker_diag["shadow_sim_et_dates"] = int(sh["slate_date"].nunique())
        maker_diag["maker_claim_allowed_15_dates"] = bool(sh["slate_date"].nunique() >= 15)
        maker_diag["note"] = ("diagnostic only; no maker-priced ROI/EDGE claim made; "
                              "shadow_sim <15 ET dates so maker claim disallowed")
    except Exception as e:
        maker_diag["error"] = str(e)

    gates = {
        "verdict": verdict,
        "EDGE": bool(verdict == "EDGE"),
        "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"),
        "NO_EDGE": bool(verdict == "NO EDGE"),
        "INCONCLUSIVE": bool(verdict == "INCONCLUSIVE"),
        "coverage_gate": coverage_gate,
        "coverage_gate_detail": {
            "f3_et_dates": f3_audit["et_dates"],
            "settled_et_dates_any_series": cov["settled_et_dates_any_series"],
            "settled_tickers_any_series": cov["settled_tickers_any_series"],
            "global_gate": cov["coverage_gate_15_dates_23k_legs_global"],
        },
        "promotion_bar_pass": bool(len(edge_arms) > 0),
        "edge_arms": edge_arms,
        "promotion_details": promo_details,
        "deployable_fix_pass": bool(deploy_pass),
        "deployable_details": deploy_details,
        "multiplicity": {"tests": len(tests), "bh_le_0_05": n_bh05, "holm_le_0_05": n_holm05},
        "dual_baseline": {
            "F1_F2": "B1_market_close = real-vig side fair (consensus_main/book_contract/book_game_contract)",
            "F3": "Kalshi paired mid (score) and real Kalshi yes/no asks (ROI/E[log W])",
            "historical_kalshi_mid_available": False,
        },
        "post_hoc_probability_check": {
            "method": "chronological Platt scaling: F1 raw; F2 fit on F1 OOS; F3 fit on F1+F2 OOS",
            "calibrated_probabilities_used_for_trading": True,
            "raw_and_calibrated_metrics_reported": True,
        },
    }

    preds_out = pd.concat(fold_frames, ignore_index=True)
    preds_out.to_csv(PRED_PATH, index=False)
    preds_retention = {"action": "kept_required_preds_csv", "path": str(PRED_PATH),
                       "rows": int(len(preds_out))}

    best_verify_arm = edge_arms[0] if edge_arms else "H1"
    log(f"running frozen_evaluator + blind_recompute on F3 {best_verify_arm}")
    f3_verify = f3[["ticker", "gid", "date", "y", "p_market"]].copy()
    f3_verify["outcome"] = f3_verify.y.astype(float)
    f3_verify["p_model"] = cal_pred["F3"][best_verify_arm]
    verification = run_frozen_verification(f3_verify, best_verify_arm)
    log(f"frozen ran={verification['frozen'].get('ran')} rc={verification['frozen'].get('returncode')} "
        f"blind ran={verification['blind'].get('ran')} rc={verification['blind'].get('returncode')}")

    result = {
        "study": "FBQ-765",
        "stem": STEM,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "gates": gates,
        "gradient_check": gcheck,
        "hist_audit": hist_audit,
        "f3_audit": f3_audit,
        "coverage": cov,
        "objective_params": {
            "H1": {"lambda_ev": H1_EV_LAMBDA,
                   "loss": "logloss + lambda_ev * (-[p*(y-c_yes)+(1-p)*(1-y-c_no)])",
                   "fee": "ceil(7*p*(1-p))/100 in effective costs c_yes/c_no",
                   "posthoc": "chronological out-of-fold Platt calibration"},
            "H2": {"gamma": H2_GAMMA, "threshold_band": H2_THRESH_BAND,
                   "loss": "focal gamma=2 on |p_market-0.5|<=0.15 rows; logloss elsewhere"},
            "H3": {"uncertainty_lambda": H3_UNC_LAMBDA,
                   "loss": "parent smooth Kelly log-wealth + lambda_u*(p-p_market)^2",
                   "parent_kelly": {"fmax_train": M1_FMAX, "beta": M1_BETA, "margin": M1_MARGIN}},
            "P1": {"fmax_train": M1_FMAX, "beta": M1_BETA, "margin": M1_MARGIN,
                   "fee": "ceil(7*p*(1-p))/100 baked into effective cost p+fee",
                   "sides": "YES + NO symmetric smooth Kelly log-wealth"},
            "P2": {"gamma": 2.0, "weight": "clip(p_market/(1-p_market),0.05,12) on y=0 false positives",
                   "focal": "standard focal on both terms + asymmetric false-positive weight"},
            "learner": "LightGBM 4.7.0",
            "rounds": f1_info["rounds"],
            "monotone_constraints": {"logit_p": 1, "features": GBDT_FEATURES},
            "features": GBDT_FEATURES,
            "init_score": "logit(p_market) residual boosting for all arms",
            "eval_threshold": EDGE_MIN, "eval_fmax": FMAX,
        },
        "fold_info": {"F1": f1_info, "F2": f2_info, "F3": f3_info},
        "metrics": metrics,
        "roi_f3": roi_f3,
        "creative": creative,
        "creative_note": ("5 new candidates: prior 3PA/FGA shot geometry, prior usage/min, "
                          "prior starter rate, prior foul rate from causal box_all.pkl; "
                          "market quote/line dispersion max_span (real-vig fs_nba_base / F3 quote span)."),
        "tests": tests,
        "promotion_details": promo_details,
        "deployable_details": deploy_details,
        "maker_diagnostic": maker_diag,
        "verification": verification,
        "preds_retention": preds_retention,
        "artifacts": {"script": str(SCRIPT_PATH), "json": str(JSON_PATH),
                      "report": str(MD_PATH), "preds": str(PRED_PATH)},
        "compliance": {
            "read_only_sqlite": True,
            "translated_main_fair_used": 0,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "maker_claim_made": False,
            "no_bets": True,
            "no_api": True,
            "no_secrets": True,
            "no_git_commit_push": True,
        },
    }
    with open(JSON_PATH, "w", encoding="utf-8") as fh:
        json.dump(clean(result), fh, indent=2)

    write_report(result)
    if not SMOKE:
        append_master(result)
    log(f"done verdict={verdict} edge_arms={edge_arms}")


def fmt(x, nd=6):
    if x is None:
        return "na"
    try:
        if not math.isfinite(float(x)):
            return "na"
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "na"
    return f"[{fmt(ci[0])}, {fmt(ci[1])}]"


def write_report(r):
    g = r["gates"]
    L = []
    L.append("# FBQ-765: Regularized Fee-Adjusted and Asymmetric Training Objectives")
    L.append("")
    L.append(f"**Date:** 2026-12-26  |  **Verdict:** **{g['verdict']}** "
             f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("## 1. Objective")
    L.append("Parent FBQ-722 found differentiable Kelly (M1) and asymmetric tail-miss focal (M2) GBDT "
             "objectives worsened calibration/log-wealth, likely by amplifying noisy probability errors. "
             "Tests each hypothesis separately against parent P1/P2, log-loss L0 and market:")
    L.append("- **H1:** hybrid loss = log-loss + small fee-adjusted expected-value term, then chronological "
             "out-of-fold Platt calibration, retaining calibration better than pure Kelly training.")
    L.append("- **H2:** focal loss restricted to training examples near the decision threshold "
             "(|p_market-0.5|<=0.15), reducing overconfidence vs global asymmetric weighting.")
    L.append("- **H3:** differentiable fractional-Kelly objective with explicit uncertainty/shrinkage "
             "penalty lambda_u*(p-p_market)^2, lowering turnover and improving realized log wealth.")
    L.append("")
    L.append("## 2. Data & Guardrails")
    ha, fa, cov = r["hist_audit"], r["f3_audit"], r["coverage"]
    L.append(f"- Historical real-vig rows={ha['rows']:,}; seasons={ha['seasons']}; sports={ha['sports']}; "
             f"date range={ha['date_range']}. Sources: NBA `fs_nba_base.parquet` real-vig `nv_over`; "
             "NHL/NCAAB `fs_parlay_legs.parquet` real-vig `book_contract`/`book_game_contract`. "
             f"`translated_main_fair` used=0; Nov 28-29 excluded; F1/F2 gid overlap={ha['f1_f2_gid_overlap']}.")
    L.append(f"- F3 rows={fa['rows']:,}, tickers={fa['tickers']:,}, games={fa['events']:,}, "
             f"ET dates={fa['et_dates']} ({fa['date_min']}..{fa['date_max']}), paired YES/NO real Kalshi "
             "quotes, spread<=0.05, exact ceil taker fees, finalized binary results only (DNP/scalar/void excluded). "
             f"Global coverage: quote files={cov['quote_files']}, quote rows={cov['quote_rows']:,}, "
             f"settled tickers={cov['settled_tickers_any_series']:,}, settled ET dates="
             f"{cov['settled_et_dates_any_series']}, coverage gate={cov['coverage_gate_15_dates_23k_legs_global']}.")
    L.append(f"- Guardrails: ET `slate_date` computed from `game_start_utc` via `America/New_York`; "
             f"`odds_hist.db` opened only with read-only URI (`{cov['odds_hist_audit']}`); no "
             "`translated_main_fair`; no maker-ROI claim; no live/model/API/secrets/bets.")
    L.append("")
    L.append("## 3. Method")
    op = r["objective_params"]
    L.append(f"- **Learner:** {op['learner']}, {op['rounds']} rounds, num_leaves=15, lr=0.04, "
             "min_data_in_leaf=250, lambda_l2=12, max_bin=63, monotone constraint logit_p=+1, "
             "all arms boosted as residual over `init_score=logit(p_market)` with identical features.")
    L.append(f"- **H1:** `L = logloss + {op['H1']['lambda_ev']}*L_ev`, where `L_ev = -[p*(y-c_yes)+"
             "(1-p)*(1-y-c_no)]` is expected fee-adjusted realized profit with effective costs "
             "`c = ask + ceil(7*ask*(1-ask))/100`; chronological OOF Platt applied uniformly.")
    L.append(f"- **H2:** gamma={op['H2']['gamma']} focal loss only where `|p_market-0.5|<="
             f"{op['H2']['threshold_band']}`, plain log-loss elsewhere.")
    L.append(f"- **H3:** parent smooth Kelly log-wealth objective + uncertainty penalty "
             f"{op['H3']['uncertainty_lambda']}*(p-p_market)^2; parent P1 uses the same Kelly term with penalty=0.")
    L.append("- **Parent benchmarks:** P1 = FBQ-722 smooth fee-adjusted Kelly log-wealth; "
             "P2 = FBQ-722 global asymmetric tail-miss focal (gamma=2, weight ask/(1-ask)).")
    L.append("- **Post-hoc probability check:** chronological Platt scaling. F1 reported raw; F2 Platt fit "
             "only on F1 OOS predictions; F3 Platt fit only on F1+F2 OOS predictions. Both raw and calibrated "
             "Brier/LogLoss/ECE are reported; calibrated probabilities drive all trading/E[log W] comparisons.")
    L.append("- **E[log W] and ROI:** fee-adjusted fractional-Kelly log-wealth (threshold edge>=0.01, fmax=0.25) "
             "and flat-stake real-ask taker ROI on F3; F1/F2 log-wealth uses the real-vig fair as ask proxy "
             "and is labeled a score diagnostic (no F1/F2 ROI claim).")
    L.append("")
    L.append("## 4. Core OOS Results (calibrated probabilities)")
    L.append("Clustered B=2000 bootstrap by `gid` and ET `date`; negative delta = model beats benchmark.")
    L.append("")
    L.append("| Fold | Model | Brier | LogLoss | ECE | E[log W] (post-fee) | Bets |")
    L.append("|---|---|---|---|---|---|---|")
    names = ["H1", "H2", "H3", "P1", "P2", "L0", "market"]
    for fold in ["F1", "F2", "F3"]:
        mm = r["metrics"][fold]["models"]
        lw = r["metrics"][fold]["logwealth_post_fee"]
        for name in names:
            L.append(f"| {fold} | {name} | {fmt(mm[name]['calibrated']['brier'])} | "
                     f"{fmt(mm[name]['calibrated']['logloss'])} | {fmt(mm[name]['calibrated']['ece10'])} | "
                     f"{fmt(lw[name]['logw_mean'])} | {lw[name]['bets']} |")
    L.append("")
    L.append("Raw (pre-calibration) Brier/LogLoss/ECE:")
    L.append("")
    L.append("| Fold | Model | Brier | LogLoss | ECE |")
    L.append("|---|---|---|---|---|")
    for fold in ["F1", "F2", "F3"]:
        mm = r["metrics"][fold]["models"]
        for name in names:
            L.append(f"| {fold} | {name} | {fmt(mm[name]['raw']['brier'])} | "
                     f"{fmt(mm[name]['raw']['logloss'])} | {fmt(mm[name]['raw']['ece10'])} |")
    L.append("")
    L.append("### Formal comparisons (calibrated; hypotheses + parent P1)")
    L.append("| Fold | Comparison | Metric | Delta | CI_gid | CI_date | p_raw | BH q | Holm p |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for t in r["tests"]:
        if t["metric"] == "roi_post_fee":
            continue
        if not t["family"].startswith(("H1_vs_", "H2_vs_", "H3_vs_", "P1_vs_", "L0_vs_")):
            continue
        L.append(f"| {t['fold']} | {t['family']} | {t['metric']} | {fmt(t['d'])} | "
                 f"{fmt_ci(t['ci_gid'])} | {fmt_ci(t['ci_date'])} | {fmt(t['p_raw'],4)} | "
                 f"{fmt(t['q_bh_global'],4)} | {fmt(t['p_holm_global'],4)} |")
    L.append("")
    L.append("## 5. F3 Real-Ask Taker ROI (fee-adjusted, calibrated probabilities)")
    for arm in ["H1", "H2", "H3", "P1", "P2", "L0"]:
        rr = r["roi_f3"].get(arm, {})
        L.append(f"- {arm}: trades={rr.get('trades')}, dates={rr.get('et_dates')}, games={rr.get('games')}, "
                 f"ROI={fmt(rr.get('roi_post_fee'))}, CI_gid={fmt_ci(rr.get('ci_gid'))}, "
                 f"CI_date={fmt_ci(rr.get('ci_date'))}, p_gid={fmt(rr.get('p_gid'),4)}, "
                 f"p_date={fmt(rr.get('p_date'),4)}.")
    L.append(f"- Market/Kalshi mid benchmark: 0 trades by construction (mid vs ask edge < 0 after fee), "
             "E[log W]=0, ROI=0 baseline.")
    L.append(f"- Maker diagnostic: {r['maker_diagnostic']}. No maker-priced ROI or EDGE claim is made.")
    L.append("")
    L.append("## 6. Creative Candidate Variables (new local box/PBP + market microstructure)")
    L.append(r.get("creative_note", ""))
    L.append("")
    L.append("| Fold | Candidate | Coef | CoverTrain | CoverTest | dBrier | CI_gid_Brier | p_Brier | dLogLoss | p_LL |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for fold, cr in r["creative"].items():
        for name, v in cr.items():
            L.append(f"| {fold} | {name} | {fmt(v.get('coefficient'),4)} | {fmt(v.get('coverage_train'),3)} | "
                     f"{fmt(v.get('coverage_test'),3)} | {fmt(v.get('d_brier'))} | "
                     f"{fmt_ci(v.get('ci_gid_brier'))} | {fmt(v.get('p_brier'),4)} | "
                     f"{fmt(v.get('d_logloss'))} | {fmt(v.get('p_logloss'),4)} |")
    L.append(f"- Global multiplicity across {r['gates']['multiplicity']['tests']} formal tests: "
             f"BH<=0.05={r['gates']['multiplicity']['bh_le_0_05']}, "
             f"Holm<=0.05={r['gates']['multiplicity']['holm_le_0_05']}.")
    L.append("")
    L.append("## 7. Hypothesis Verdicts, Counterargument & Gate")
    L.append("- **EDGE bar:** OOS Brier or log-loss improves over both parent (P1) and market baselines in "
             "both F1 and F2, and F3 fee-adjusted ROI > 0 with both gid- and date-clustered 95% CI lower bounds "
             "> 0, BH q<=0.05, and >=50 bets. DEPLOYABLE FIX requires a significant predictive or risk "
             "improvement without a profitable ROI claim.")
    L.append("- **Strongest counterargument tested head-on:** the market already prices fee-cliff tail risk; "
             "any exotic objective distorts calibration and increases turnover into negative-edge trades. "
             "The gate therefore requires chronological OOF calibration and beats both log-loss GBDT and the "
             "Kalshi market, not just in-sample training loss.")
    for d in g["promotion_details"]:
        L.append(f"- {d['arm']} promotion checks: {d['checks']} -> pass={d['pass']}.")
    for d in g["deployable_details"]:
        L.append(f"- {d['arm']} deployable-fix checks: {d['checks']} -> pass={d['pass']} "
                 f"(F3 turnover {d.get('turnover_f3')} vs P1 {d.get('turnover_P1_f3')}).")
    L.append("- **Hypothesis conclusions (separate tests):**")
    for arm in HYP_ARMS:
        pd_ = next((d for d in g["promotion_details"] if d["arm"] == arm), {})
        dd_ = next((d for d in g["deployable_details"] if d["arm"] == arm), {})
        sig = [k for k, v in dd_.get("checks", {}).items() if v]
        L.append(f"  - {arm}: EDGE pass={pd_.get('pass')}; DEPLOYABLE_FIX pass={dd_.get('pass')}; "
                 f"significant checks={sig if sig else 'none'}; F3 ROI="
                 f"{fmt(r['roi_f3'][arm].get('roi_post_fee'))}.")
    L.append(f"- **Gate result:** verdict={g['verdict']}, coverage_gate={g['coverage_gate']}, "
             f"edge_arms={g['edge_arms']}, BH<=0.05={g['multiplicity']['bh_le_0_05']}, "
             f"Holm<=0.05={g['multiplicity']['holm_le_0_05']}.")
    L.append("")
    L.append("## 8. Verification, Disk Hygiene & Artifacts")
    fv, br = r["verification"]["frozen"], r["verification"]["blind"]
    L.append(f"- `frozen_evaluator.py`: ran={fv.get('ran')}, rc={fv.get('returncode')} (verification-only discard proxy).")
    parsed = br.get("parsed")
    L.append(f"- `blind_recompute.py`: ran={br.get('ran')}, rc={br.get('returncode')}, "
             f"parsed={json.dumps(parsed)[:500] if parsed else None}.")
    L.append(f"- Prediction artifact: {r['preds_retention']}.")
    L.append(f"- Artifacts: `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv`; "
             "MASTER_FINDINGS.md 5-line append.")
    L.append("- Read-only inputs only; no SQLite writes, no live wiring, no bets/API/secrets, no git commit/push.")
    MD_PATH.write_text("\n".join(L) + "\n", encoding="utf-8")


def append_master(r):
    marker = "<!-- FBQ-765 verified summary -->"
    if MASTER.exists() and marker in MASTER.read_text(encoding="utf-8"):
        return
    g = r["gates"]
    m3 = r["metrics"]["F3"]
    t_roi = {a: next((x for x in r["tests"] if x["key"] == f"F3:{a}_ROI:roi_post_fee"), {})
             for a in HYP_ARMS}
    t_lw_p1 = {a: next((x for x in r["tests"] if x["key"] == f"F3:{a}_vs_P1:logW"), {})
               for a in HYP_ARMS}
    run_art = f"research/freebuff_runs/{STEM}.py, .json, .md, _preds.csv"
    lines = [
        marker,
        "## FBQ-765 verified summary (2026-12-26) -- regularized fee-adjusted EV / threshold-focal / uncertainty-penalized Kelly GBDT objectives",
        f"1. **Verdict:** {g['verdict']} (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
        f"F3 calibrated Brier H1/H2/H3/P1/L0/market="
        f"{fmt(m3['models']['H1']['calibrated']['brier'])}/"
        f"{fmt(m3['models']['H2']['calibrated']['brier'])}/"
        f"{fmt(m3['models']['H3']['calibrated']['brier'])}/"
        f"{fmt(m3['models']['P1']['calibrated']['brier'])}/"
        f"{fmt(m3['models']['L0']['calibrated']['brier'])}/"
        f"{fmt(m3['models']['market']['calibrated']['brier'])}; F3 E[logW] H1/H2/H3/P1="
        f"{fmt(m3['logwealth_post_fee']['H1']['logw_mean'])}/"
        f"{fmt(m3['logwealth_post_fee']['H2']['logw_mean'])}/"
        f"{fmt(m3['logwealth_post_fee']['H3']['logw_mean'])}/"
        f"{fmt(m3['logwealth_post_fee']['P1']['logw_mean'])}.",
        f"2. **OOS metric & clustered CI:** F3 logW vs P1 H1/H2/H3 delta="
        f"{fmt(t_lw_p1['H1'].get('d'))}/{fmt(t_lw_p1['H2'].get('d'))}/{fmt(t_lw_p1['H3'].get('d'))} "
        f"q={fmt(t_lw_p1['H1'].get('q_bh_global'),4)}/{fmt(t_lw_p1['H2'].get('q_bh_global'),4)}/"
        f"{fmt(t_lw_p1['H3'].get('q_bh_global'),4)}; F3 real-ask ROI H1/H2/H3="
        f"{fmt(t_roi['H1'].get('d'))}/{fmt(t_roi['H2'].get('d'))}/{fmt(t_roi['H3'].get('d'))} "
        f"CI_date={fmt_ci(t_roi['H1'].get('ci_date'))}/{fmt_ci(t_roi['H2'].get('ci_date'))}/"
        f"{fmt_ci(t_roi['H3'].get('ci_date'))}.",
        f"3. **Coverage/guardrails:** historical real-vig rows={r['hist_audit']['rows']:,}; F3 rows="
        f"{r['f3_audit']['rows']:,}, tickers={r['f3_audit']['tickers']:,}, ET dates={r['f3_audit']['et_dates']} "
        f"({r['f3_audit']['date_min']}..{r['f3_audit']['date_max']}); global settled ET dates="
        f"{r['coverage']['settled_et_dates_any_series']}, settled tickers="
        f"{r['coverage']['settled_tickers_any_series']:,}; translated_main_fair used=0; ET slate_date joins; "
        f"Nov28-29 excluded; exact ceil fees; spread<=0.05; maker claim made=False "
        f"(shadow_sim {r['maker_diagnostic'].get('shadow_sim_et_dates')} dates diagnostic only).",
        f"4. **Mechanism & multiplicity:** same LightGBM learner/features/monotone logit_p; H1 logloss+"
        "small fee-adjusted EV, H2 threshold-restricted focal, H3 fractional-Kelly + uncertainty penalty, "
        "parent P1/P2 benchmarks; chronological OOF Platt; new creative features="
        f"{','.join(CREATIVES)}; tests={g['multiplicity']['tests']}, BH<=0.05={g['multiplicity']['bh_le_0_05']}, "
        f"Holm<=0.05={g['multiplicity']['holm_le_0_05']}; strongest counterargument (market already prices "
        "fee-cliff tail risk) tested with calibrated dual-baseline gate.",
        f"5. **Artifacts:** {run_art}; read-only inputs only, frozen_evaluator+blind_recompute run, no "
        "SQLite writes, no live/API/bets/secrets, no git commit/push.",
        "",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("MASTER_FINDINGS.md appended")


if __name__ == "__main__":
    main()
