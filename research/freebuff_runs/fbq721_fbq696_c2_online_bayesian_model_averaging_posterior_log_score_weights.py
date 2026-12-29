#!/usr/bin/env python3
"""FBQ-721: Causal online Bayesian Model Averaging across sport x stat regimes.

Research only. All inputs are local and read-only. SQLite is not needed for the
core study; odds_hist.db is audited only via a read-only URI. No live wiring,
no bets, no order APIs, no credentials, no git commit/push.

Core design
-----------
* Historical F1/F2: NBA player props from fs_nba_base.parquet (real-vig
  nv_over) plus NHL player_points and NCAAB total/spread/moneyline from
  fs_parlay_legs.parquet using real-vig sources ONLY. translated_main_fair is
  never loaded. F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26;
  Nov 28-29 excluded; zero gid overlap.
* F3: Dec-2026 real Kalshi asks from quote_time_log/log/*.parquet, settled
  binary outcomes from research/forward_tracker/results.jsonl, ET slate_date
  from game_start_utc converted to America/New_York, paired YES/NO quotes with
  both spreads <= 0.05, exact ceil(7*p*(1-p))/100 taker fees.
* Four base families: GBDT residual over market logit, ridge-logit residual,
  NB2/parametric count-and-team model, and market prior. Online BMA uses
  exponentially tilted posterior log-score weights updated date-by-date using
  only outcomes from strictly earlier dates. Hyperparameters are tuned on
  strictly earlier OOS folds only.
* Benchmarks: equal-weight, prior-OOS simplex-ridge, B1_market_close / Kalshi
  mid. Clustered bootstrap B=2000 by gid and ET date, BH + Holm global
  multiplicity correction, real-ask taker ROI, three quote-derived creative
  candidates, frozen evaluator + blind recompute verification.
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
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln, logit as sp_logit
from scipy.stats import nbinom
from sklearn.ensemble import HistGradientBoostingRegressor

warnings.filterwarnings("ignore")
T0 = time.time()
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STEM = "fbq721_fbq696_c2_online_bayesian_model_averaging_posterior_log_score_weights"
MD_PATH = OUT / f"{STEM}.md"
JSON_PATH = OUT / f"{STEM}.json"
PRED_PATH = OUT / f"{STEM}_preds.csv"
SCRIPT_PATH = OUT / f"{STEM}.py"
MASTER = OUT / "MASTER_FINDINGS.md"
FROZEN = OUT / "frozen_evaluator.py"
BLIND = OUT / "blind_recompute.py"
LEGS = OUT / "fs_parlay_legs.parquet"
NBA_BASE = OUT / "fs_nba_base.parquet"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
ET = ZoneInfo("America/New_York")
SEED = 721696
B = 2000
EPS = 1e-5
SMOKE = os.environ.get("FBQ721_SMOKE") == "1"
if SMOKE:
    B = 200
MODELS = ["gbdt", "ridge", "param", "market"]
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
COUNT_MARKETS = {("NBA", "pts"), ("NBA", "reb"), ("NBA", "ast"), ("NBA", "tpm"),
                 ("NHL", "player_points")}
CREATIVES = ["c_late_quote", "c_quote_depth", "c_quote_window"]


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
    for p in [MD_PATH, JSON_PATH, PRED_PATH, SCRIPT_PATH]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"no-overwrite guard: tracked target {p}")
    if MD_PATH.exists() or JSON_PATH.exists():
        # Existing untracked output from a prior run of this same study is safe to update.
        pass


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
def load_historical():
    con = duckdb.connect()
    nba = con.execute(f"""
      SELECT CAST(gid AS VARCHAR) gid, CAST(date_et AS VARCHAR) date, CAST(season AS VARCHAR) season,
             'NBA' sport, CAST(stat AS VARCHAR) market, CAST(line AS DOUBLE) line,
             CAST(nv_over AS DOUBLE) p_market, CAST(over AS DOUBLE) y, CAST(actual AS DOUBLE) actual,
             CAST(lead_min AS DOUBLE) lead_min, CAST(nbooks_all AS DOUBLE) nbooks_all,
             CAST(max_span AS DOUBLE) max_span, CAST(po AS DOUBLE) po, CAST(pu AS DOUBLE) pu
      FROM read_parquet('{NBA_BASE}')
      WHERE over IN (0,1) AND nv_over > 0.001 AND nv_over < 0.999
        AND line IS NOT NULL AND substr(CAST(date_et AS VARCHAR),6,5) NOT IN ('11-28','11-29')
    """).df()
    other = con.execute(f"""
      SELECT CAST(gid AS VARCHAR) gid, CAST(date AS VARCHAR) date, CAST(season AS VARCHAR) season,
             CAST(sport AS VARCHAR) sport, CAST(market AS VARCHAR) market, CAST(line AS DOUBLE) line,
             CAST(fair AS DOUBLE) p_market, CAST(hit AS DOUBLE) y, CAST(actual AS DOUBLE) actual,
             NULL::DOUBLE lead_min, NULL::DOUBLE nbooks_all, NULL::DOUBLE max_span,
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
        nba["c_late_quote"] = 1.0 / (1.0 + nba.lead_min.clip(lower=0))
        nba["c_quote_depth"] = np.log1p(nba.nbooks_all.clip(lower=0))
        nba["c_quote_window"] = np.log1p(nba.max_span.clip(lower=0))
    if len(other):
        # fs_parlay ask is the offered price and fair is the real-vig close.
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
        "sport_market": d.groupby(["sport", "market"]).size().to_dict(),
        "date_range": [str(d.date.min()), str(d.date.max())],
        "translated_main_fair_used": 0,
        "translated_main_fair_note": "never loaded; historical query filters real-vig sources only",
        "nov_28_29_excluded": True,
        "f1_f2_gid_overlap": {},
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
    out = {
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
    return out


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
          minutes_to_tip, snapshot_ts_utc,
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
    yes = quotes[quotes.side.astype(str).str.lower().eq("yes")].rename(columns={"bid": "yb", "ask": "ya"}).copy()
    no = quotes[quotes.side.astype(str).str.lower().eq("no")][["ticker", "bid", "ask"]].rename(
        columns={"bid": "nb", "ask": "na"})
    d = yes.merge(no, on="ticker", how="inner").merge(
        pd.DataFrame({"ticker": list(res), "y": list(res.values())}), on="ticker", how="inner")
    for c in ["yb", "ya", "nb", "na", "line", "minutes_to_tip", "n_snap", "span_min"]:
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
    d = d.rename(columns={"gid": "gid"})
    d["gid"] = d.gid.astype(str)
    d["p_market"] = ((d.yb + d.ya) / 2.0 + 1.0 - (d.nb + d.na) / 2.0) / 2.0
    d["mid_yes"] = (d.yb + d.ya) / 2.0
    d["market_width"] = ((d.spr_yes + d.spr_no) / 2.0).clip(lower=0)
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["logit_p"] = logit_safe(d.p_market)
    d["line"] = d.line.fillna(0.0)
    d["c_late_quote"] = 1.0 / (1.0 + d.minutes_to_tip.clip(lower=0))
    d["c_quote_depth"] = np.log1p(d.n_snap.clip(lower=0))
    d["c_quote_window"] = np.log1p(d.span_min.clip(lower=0))
    d["season"] = "2026-27"
    d["actual"] = np.nan
    d["lead_min"] = d.minutes_to_tip
    d["nbooks_all"] = d.n_snap
    d["max_span"] = d.span_min
    d["yes_ask"] = d.ya
    d["no_ask"] = d.na
    d["y"] = d.y.astype(float)
    d = d.sort_values(["date", "gid", "ticker"]).reset_index(drop=True)
    audit = {
        "rows": int(len(d)), "tickers": int(d.ticker.nunique()),
        "events": int(d.gid.nunique()), "et_dates": int(d.date.nunique()),
        "date_min": str(d.date.min()), "date_max": str(d.date.max()),
        "by_series": d.groupby("series").agg(rows=("ticker", "size"), dates=("date", "nunique"),
                                             tickers=("ticker", "nunique")).to_dict("index"),
        "spread_max": 0.05, "fee": "ceil(0.07*p*(1-p)*100)/100",
        "translated_main_fair_used": 0,
        "dnp_rule": "finalized binary results only; scalar/void/unknown excluded",
    }
    return d, audit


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
                 options={"maxiter": 250, "ftol": 1e-10})
    ptr = expit(off_tr + Xtr @ r.x)
    pte = expit(off_te + Xte @ r.x)
    return np.clip(ptr, EPS, 1 - EPS), np.clip(pte, EPS, 1 - EPS), r.x


def fit_gbdt(train, test):
    Xtr = train[GBDT_FEATURES].astype(float).replace([np.inf, -np.inf], np.nan).fillna(0).to_numpy()
    Xte = test[GBDT_FEATURES].astype(float).replace([np.inf, -np.inf], np.nan).fillna(0).to_numpy()
    off_tr = logit_safe(train.p_market)
    off_te = logit_safe(test.p_market)
    ysm = np.clip(train.y.to_numpy(float), 0.02, 0.98)
    target = logit_safe(ysm) - off_tr
    m = HistGradientBoostingRegressor(
        max_iter=60 if SMOKE else 90, learning_rate=0.04, max_leaf_nodes=15,
        min_samples_leaf=250, l2_regularization=12.0, max_bins=63,
        early_stopping=False, random_state=SEED)
    m.fit(Xtr, target)
    ptr = expit(off_tr + m.predict(Xtr))
    pte = expit(off_te + m.predict(Xte))
    return np.clip(ptr, EPS, 1 - EPS), np.clip(pte, EPS, 1 - EPS)


def _nb2_nll(theta, y, line, logit_p, line_z):
    alpha = math.exp(np.clip(theta[4], -8, 4))
    mu = np.exp(np.clip(theta[0] + theta[1] * np.log1p(np.maximum(line, 0.0)) +
                        theta[2] * logit_p + theta[3] * line_z, -8, 8))
    n = 1.0 / max(alpha, 1e-8)
    p = 1.0 / (1.0 + alpha * mu)
    ll = (gammaln(y + n) - gammaln(n) - gammaln(y + 1.0) +
          n * np.log(np.clip(p, 1e-12, 1.0)) + y * np.log(np.clip(1.0 - p, 1e-12, 1.0)))
    return -float(np.mean(ll))


def fit_param(train, test):
    """NB2 for count player props; regularized Platt/line parametric for team markets."""
    ptr = np.clip(train.p_market.to_numpy(float), EPS, 1 - EPS).copy()
    pte = np.clip(test.p_market.to_numpy(float), EPS, 1 - EPS).copy()
    info = {}
    groups = sorted(set(zip(train.sport, train.market)) | set(zip(test.sport, test.market)))
    tr_np = train.reset_index(drop=True)
    te_np = test.reset_index(drop=True)
    for g in groups:
        trm = (tr_np.sport.to_numpy() == g[0]) & (tr_np.market.to_numpy() == g[1])
        tem = (te_np.sport.to_numpy() == g[0]) & (te_np.market.to_numpy() == g[1])
        if not tem.any():
            continue
        y = tr_np.y.to_numpy(float)[trm]
        if trm.sum() < 100:
            info[f"{g[0]}|{g[1]}"] = "fallback_market_insufficient_train"
            continue
        lp = logit_safe(tr_np.p_market.to_numpy(float)[trm])
        lp_te = logit_safe(te_np.p_market.to_numpy(float)[tem])
        lz = tr_np.line_z.to_numpy(float)[trm]
        lz_te = te_np.line_z.to_numpy(float)[tem]
        if g in COUNT_MARKETS and np.isfinite(tr_np.actual.to_numpy(float)[trm]).mean() > 0.95:
            yc = np.maximum(tr_np.actual.to_numpy(float)[trm], 0.0)
            line = tr_np.line.to_numpy(float)[trm]
            # Initial mean from line and market logit.
            th0 = np.array([0.0, 1.0, 0.0, 0.0, -1.0])
            r = minimize(_nb2_nll, th0, args=(yc, line, lp, lz), method="L-BFGS-B",
                         options={"maxiter": 120})
            th = r.x
            alpha = math.exp(np.clip(th[4], -8, 4))
            mu_tr = np.exp(np.clip(th[0] + th[1] * np.log1p(np.maximum(line, 0.0)) +
                                   th[2] * lp + th[3] * lz, -8, 8))
            line_te = te_np.line.to_numpy(float)[tem]
            mu_te = np.exp(np.clip(th[0] + th[1] * np.log1p(np.maximum(line_te, 0.0)) +
                                   th[2] * lp_te + th[3] * lz_te, -8, 8))
            npar = 1.0 / max(alpha, 1e-8)
            par_tr = 1.0 / (1.0 + alpha * mu_tr)
            par_te = 1.0 / (1.0 + alpha * mu_te)
            ptr[trm] = 1.0 - nbinom.cdf(np.floor(line), npar, par_tr)
            pte[tem] = 1.0 - nbinom.cdf(np.floor(line_te), npar, par_te)
            info[f"{g[0]}|{g[1]}"] = {"family": "NB2", "alpha": float(alpha),
                                      "mu_coef": [float(x) for x in th[:4]]}
        else:
            # Parametric logistic calibration with line curvature (team markets
            # and any count group lacking actual values).
            def fun(beta):
                z = beta[0] + beta[1] * lp + beta[2] * lz
                loss = float(np.mean(np.logaddexp(0.0, z) - y * z))
                pen = 0.5 * 5.0 * float(np.dot(beta, beta)) / max(len(y), 1)
                gz = (expit(z) - y) / max(len(y), 1)
                grad = np.array([gz.sum(), np.dot(gz, lp), np.dot(gz, lz)])
                grad += 5.0 * beta / max(len(y), 1)
                return loss + pen, grad
            r = minimize(fun, np.array([0.0, 1.0, 0.0]), jac=True, method="L-BFGS-B")
            b = r.x
            ptr[trm] = expit(b[0] + b[1] * lp + b[2] * lz)
            pte[tem] = expit(b[0] + b[1] * lp_te + b[2] * lz_te)
            info[f"{g[0]}|{g[1]}"] = {"family": "Platt_line", "coef": [float(x) for x in b]}
    return np.clip(ptr, EPS, 1 - EPS), np.clip(pte, EPS, 1 - EPS), info


def fit_base_models(train, test):
    train = train.copy()
    test = test.copy()
    ls = fit_line_stats(train)
    train = add_engineered(train, ls)
    test = add_engineered(test, ls)
    preds_tr = {"market": np.clip(train.p_market.to_numpy(float), EPS, 1 - EPS)}
    preds_te = {"market": np.clip(test.p_market.to_numpy(float), EPS, 1 - EPS)}
    # GBDT
    preds_tr["gbdt"], preds_te["gbdt"] = fit_gbdt(train, test)
    # Ridge-logit residual
    Xtr, Xte = ridge_design(train, test)
    ptr, pte, beta = fit_ridge_logit(Xtr, train.y.to_numpy(float), logit_safe(train.p_market),
                                     Xte, logit_safe(test.p_market), lam=100.0)
    preds_tr["ridge"], preds_te["ridge"] = ptr, pte
    # NB2 / parametric
    ptr, pte, pinfo = fit_param(train, test)
    preds_tr["param"], preds_te["param"] = ptr, pte
    # Sorting to fixed model order.
    preds_tr = {k: preds_tr[k] for k in MODELS}
    preds_te = {k: preds_te[k] for k in MODELS}
    return preds_tr, preds_te, {"param_groups": pinfo, "ridge_beta_norm": float(np.linalg.norm(beta))}


# ---------------------------------------------------------------------------
# BMA and simplex ensembles
# ---------------------------------------------------------------------------
def softmax(z):
    z = np.asarray(z, float)
    z = z - np.max(z)
    e = np.exp(z)
    return e / np.sum(e)


def online_bma(preds, y, dates, gamma=0.95, tau=2.0, state_s=None):
    names = list(preds.keys())
    P = np.column_stack([np.clip(np.asarray(preds[k], float), EPS, 1 - EPS) for k in names])
    y = np.asarray(y, float)
    dates = np.asarray(dates).astype(str)
    S = np.zeros(len(names)) if state_s is None else np.asarray(state_s, float).copy()
    p_out = np.empty(len(y))
    w_rows = []
    for d in sorted(np.unique(dates)):
        m = dates == d
        w = softmax(tau * S)
        p_out[m] = P[m] @ w
        w_rows.append({"date": str(d), "n": int(m.sum()),
                       "weights": {names[i]: float(w[i]) for i in range(len(names))}})
        # Update only after scoring date d.
        ll = y[m, None] * np.log(P[m]) + (1.0 - y[m, None]) * np.log(1.0 - P[m])
        S = gamma * S + np.mean(ll, axis=0)
    return np.clip(p_out, EPS, 1 - EPS), S, w_rows


def fit_simplex(preds, y, ridge=0.01):
    names = list(preds.keys())
    P = np.column_stack([np.clip(np.asarray(preds[k], float), EPS, 1 - EPS) for k in names])
    y = np.asarray(y, float)
    k = len(names)
    init = np.ones(k) / k

    def fun(w):
        p = np.clip(P @ w, EPS, 1 - EPS)
        loss = -float(np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
        return loss + ridge * float(np.dot(w, w))

    cons = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
    bounds = [(0.0, 1.0)] * k
    r = minimize(fun, init, method="SLSQP", bounds=bounds, constraints=cons,
                 options={"maxiter": 300, "ftol": 1e-10})
    w = r.x if r.success and np.all(np.isfinite(r.x)) else init
    w = np.clip(w, 0, None)
    if w.sum() <= 0:
        w = init
    w = w / w.sum()
    return {names[i]: float(w[i]) for i in range(k)}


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
    p_lo = (np.sum(draws <= 0) + 1) / (b + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (b + 1)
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
    p_lo = (np.sum(draws <= 0) + 1) / (B + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (B + 1)
    return {"ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(min(1.0, 2 * min(p_lo, p_hi))), "clusters": int(C)}


def compare(y, p_model, p_base, gid, date, seed, key, fold, family, metric):
    y = np.asarray(y, float)
    dm = np.asarray(p_model, float)
    db = np.asarray(p_base, float)
    if metric == "brier":
        d = (dm - y) ** 2 - (db - y) ** 2
    else:
        lm = -(y * np.log(np.clip(dm, EPS, 1 - EPS)) + (1 - y) * np.log(np.clip(1 - dm, EPS, 1 - EPS)))
        lb = -(y * np.log(np.clip(db, EPS, 1 - EPS)) + (1 - y) * np.log(np.clip(1 - db, EPS, 1 - EPS)))
        d = lm - lb
    bg = boot_delta(d, gid, seed + 11)
    bd = boot_delta(d, date, seed + 23)
    p_raw = max([x for x in [bg.get("p"), bd.get("p")] if x is not None]) if (bg.get("p") is not None or bd.get("p") is not None) else None
    return {
        "key": key, "fold": fold, "family": family, "metric": metric,
        "d": float(np.mean(d)), "ci_gid": bg["ci"], "ci_date": bd["ci"],
        "p_gid": bg.get("p"), "p_date": bd.get("p"), "p_raw": p_raw,
    }


def trade_sim(d, pred, edge_min=0.01):
    pred = np.asarray(pred, float)
    ea = pred - d.yes_ask.to_numpy(float) - fee_ceil(d.yes_ask.to_numpy(float))
    eb = (1 - pred) - d.no_ask.to_numpy(float) - fee_ceil(d.no_ask.to_numpy(float))
    choose = ea >= eb
    edge = np.maximum(ea, eb)
    mask = edge >= edge_min
    x = d.loc[mask]
    if not len(x):
        return {"trades": 0, "et_dates": 0, "roi": None, "ci_gid": None, "ci_date": None,
                "p_gid": None, "p_date": None}
    ask = np.where(choose[mask], x.yes_ask.to_numpy(float), x.no_ask.to_numpy(float))
    hit = np.where(choose[mask], x.y.to_numpy(float), 1 - x.y.to_numpy(float))
    fee = fee_ceil(ask)
    profit = hit - ask - fee
    cost = ask + fee
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    bg = boot_roi_zero(profit, cost, x.gid.to_numpy(), SEED + 701)
    bd = boot_roi_zero(profit, cost, x.date.to_numpy(), SEED + 709)
    return {"trades": int(len(x)), "games": int(x.gid.nunique()),
            "et_dates": int(x.date.nunique()), "roi_post_fee": roi,
            "mean_profit": float(profit.mean()), "ci_gid": bg["ci"], "ci_date": bd["ci"],
            "p_gid": bg.get("p"), "p_date": bd.get("p"),
            "edge_threshold": edge_min, "fee": "ceil(0.07*p*(1-p)*100)/100",
            "price_source": "real Kalshi yes/no asks, spread<=0.05"}


# ---------------------------------------------------------------------------
# Creative candidate scan (NBA quote-derived, portable F1/F2/F3)
# ---------------------------------------------------------------------------
def creative_scan(fold, train, test, seed):
    tr = train[train.sport.eq("NBA")].copy()
    te = test[test.sport.eq("NBA")].copy()
    out = {}
    if len(tr) < 500 or len(te) < 100:
        return out, []
    ytr = tr.y.to_numpy(float)
    yte = te.y.to_numpy(float)
    ls = fit_line_stats(tr)
    tr = add_engineered(tr, ls)
    te = add_engineered(te, ls)
    Xtr_base, Xte_base = ridge_design(tr, te)
    _, base_te, _ = fit_ridge_logit(Xtr_base, ytr, logit_safe(tr.p_market),
                                    Xte_base, logit_safe(te.p_market), lam=100.0)
    _, base_tr, _ = fit_ridge_logit(Xtr_base, ytr, logit_safe(tr.p_market),
                                    Xtr_base, logit_safe(tr.p_market), lam=100.0)
    tests = []
    for cname in CREATIVES:
        a = pd.to_numeric(tr[cname], errors="coerce").to_numpy(float)
        b = pd.to_numeric(te[cname], errors="coerce").to_numpy(float)
        med = float(np.nanmedian(a)) if np.isfinite(a).any() else 0.0
        a = np.where(np.isfinite(a), a, med)
        b = np.where(np.isfinite(b), b, med)
        sd = float(np.nanstd(a)) or 1.0
        a = (a - float(np.mean(a))) / sd
        b = (b - float(np.mean(a))) / sd
        Xa_tr = np.column_stack([Xtr_base, a])
        Xa_te = np.column_stack([Xte_base, b])
        _, cand_te, beta = fit_ridge_logit(Xa_tr, ytr, logit_safe(tr.p_market),
                                           Xa_te, logit_safe(te.p_market), lam=100.0)
        mb = {"brier": brier(yte, base_te), "logloss": logloss(yte, base_te)}
        mc = {"brier": brier(yte, cand_te), "logloss": logloss(yte, cand_te)}
        out[cname] = {"fold": fold, "n_train_nba": int(len(tr)), "n_test_nba": int(len(te)),
                      "coefficient": float(beta[-1]), "brier_base": mb["brier"],
                      "brier_candidate": mc["brier"], "logloss_base": mb["logloss"],
                      "logloss_candidate": mc["logloss"]}
        for metric in ["brier", "logloss"]:
            t = compare(yte, cand_te, base_te, te.gid.to_numpy(), te.date.to_numpy(),
                        seed + 900 + len(cname), f"{fold}:creative:{cname}", fold,
                        f"creative:{cname}", metric)
            out[cname][f"d_{metric}"] = t["d"]
            out[cname][f"ci_gid_{metric}"] = t["ci_gid"]
            out[cname][f"ci_date_{metric}"] = t["ci_date"]
            out[cname][f"p_{metric}"] = t["p_raw"]
            tests.append(t)
    return out, tests


# ---------------------------------------------------------------------------
# Frozen verification
# ---------------------------------------------------------------------------
def run_frozen_verification(f3_pred_df, best_model="BMA"):
    tmp_preds = OUT / "_fbq721_tmp_preds.csv"
    tmp_eval = OUT / "_fbq721_tmp_eval.json"
    tmp_claim = OUT / "_fbq721_tmp_claim.json"
    cols = ["ticker", "gid", "date", "outcome", "p_market", "p_model"]
    f3_pred_df[cols].to_csv(tmp_preds, index=False)
    frozen = {"ran": False}
    blind = {"ran": False}
    try:
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(tmp_preds),
               "--study-id", "FBQ-721", "--variant-id", f"F3_ALL_{best_model}",
               "--family", "fbq721_online_bma", "--status", "discard",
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
    log("loading real-vig historical panel and auditing coverage")
    hist, hist_audit = load_historical()
    cov = audit_coverage()
    f3, f3_audit = build_f3()
    log(f"historical rows={len(hist)} F3 rows={len(f3)} F3 dates={f3_audit['et_dates']}")

    # Fold panels
    f1_train = hist[hist.season.eq("2023-24")].reset_index(drop=True)
    f1_test = hist[hist.season.eq("2024-25")].reset_index(drop=True)
    f2_train = hist[hist.season.isin(["2023-24", "2024-25"])].reset_index(drop=True)
    f2_test = hist[hist.season.eq("2025-26")].reset_index(drop=True)
    all_hist = hist.reset_index(drop=True)

    # Fit base models for F1 and F2, and zero-refit F3 on all historical.
    log("fitting F1 base models")
    f1_tr_pred, f1_te_pred, f1_info = fit_base_models(f1_train, f1_test)
    log("fitting F2 base models")
    f2_tr_pred, f2_te_pred, f2_info = fit_base_models(f2_train, f2_test)
    log("fitting F3 zero-refit base models on all historical data")
    tr3, f3_pred, f3_info = fit_base_models(all_hist, f3)

    # Tuning and final BMA paths.
    gamma_grid = [0.8, 0.9, 0.95, 0.99]
    tau_grid = [0.5, 1.0, 2.0, 4.0]
    default_gamma, default_tau = 0.95, 2.0
    # Tune for F2 strictly on F1 OOS.
    best_f2, best_f2_ll = (default_gamma, default_tau), np.inf
    for g in gamma_grid:
        for t in tau_grid:
            pp, _, _ = online_bma(f1_te_pred, f1_test.y.to_numpy(), f1_test.date.to_numpy(), g, t)
            ll = logloss(f1_test.y.to_numpy(), pp)
            if ll < best_f2_ll:
                best_f2_ll, best_f2 = ll, (g, t)
    # Tune for F3 strictly on F1+F2 OOS.
    tune_dates = np.concatenate([f1_test.date.to_numpy(), f2_test.date.to_numpy()])
    tune_y = np.concatenate([f1_test.y.to_numpy(), f2_test.y.to_numpy()])
    tune_preds = {k: np.concatenate([f1_te_pred[k], f2_te_pred[k]]) for k in MODELS}
    best_f3, best_f3_ll = (default_gamma, default_tau), np.inf
    for g in gamma_grid:
        for t in tau_grid:
            pp, _, _ = online_bma(tune_preds, tune_y, tune_dates, g, t)
            ll = logloss(tune_y, pp)
            if ll < best_f3_ll:
                best_f3_ll, best_f3 = ll, (g, t)
    log(f"BMA tuning: F1 default={default_gamma, default_tau}; F2<-F1 {best_f2}; F3<-F1+F2 {best_f3}")

    # F1 BMA with default, starting equal.
    f1_bma, s1, w1 = online_bma(f1_te_pred, f1_test.y.to_numpy(), f1_test.date.to_numpy(),
                               default_gamma, default_tau)
    # F2 BMA with F2-selected params, state carried through F1 then F2.
    cat12_dates = np.concatenate([f1_test.date.to_numpy(), f2_test.date.to_numpy()])
    cat12_y = np.concatenate([f1_test.y.to_numpy(), f2_test.y.to_numpy()])
    cat12_preds = {k: np.concatenate([f1_te_pred[k], f2_te_pred[k]]) for k in MODELS}
    p12, s12, w12 = online_bma(cat12_preds, cat12_y, cat12_dates, best_f2[0], best_f2[1])
    f2_bma = p12[len(f1_test):]
    # F3 BMA with F3-selected params, state carried through F1+F2 then F3.
    cat123_dates = np.concatenate([f1_test.date.to_numpy(), f2_test.date.to_numpy(), f3.date.to_numpy()])
    cat123_y = np.concatenate([f1_test.y.to_numpy(), f2_test.y.to_numpy(), f3.y.to_numpy()])
    cat123_preds = {k: np.concatenate([f1_te_pred[k], f2_te_pred[k], f3_pred[k]]) for k in MODELS}
    p123, s123, w123 = online_bma(cat123_preds, cat123_y, cat123_dates, best_f3[0], best_f3[1])
    f3_bma = p123[len(f1_test) + len(f2_test):]

    # Equal and simplex-ridge benchmarks.
    folds = {
        "F1": {"test": f1_test, "base": f1_te_pred, "bma": f1_bma,
               "train_pred": f1_tr_pred, "train_y": f1_train.y.to_numpy()},
        "F2": {"test": f2_test, "base": f2_te_pred, "bma": f2_bma,
               "train_pred": f1_te_pred, "train_y": f1_test.y.to_numpy()},
        "F3": {"test": f3, "base": f3_pred, "bma": f3_bma,
               "train_pred": {k: np.concatenate([f1_te_pred[k], f2_te_pred[k]]) for k in MODELS},
               "train_y": np.concatenate([f1_test.y.to_numpy(), f2_test.y.to_numpy()])},
    }
    base_model_info = {"F1": f1_info, "F2": f2_info, "F3": f3_info}
    metrics = {}
    tests = []
    fold_frames = []
    weights_summary = {}
    for fold, obj in folds.items():
        te = obj["test"]
        y = te.y.to_numpy(float)
        base = obj["base"]
        equal = np.mean(np.column_stack([base[k] for k in MODELS]), axis=1)
        sw = fit_simplex(obj["train_pred"], obj["train_y"])
        simplex = np.column_stack([base[k] for k in MODELS]) @ np.array([sw[k] for k in MODELS])
        bma = obj["bma"]
        p_all = {"BMA": bma, "equal": equal, "simplex": simplex, "market": base["market"],
                 **{k: base[k] for k in MODELS}}
        mm = {}
        for name, p in p_all.items():
            mm[name] = {"brier": brier(y, p), "logloss": logloss(y, p), "ece10": ece10(y, p)}
        metrics[fold] = {"models": mm, "simplex_weights": sw,
                         "bma_params": ({k: float(v) for k, v in zip(["gamma", "tau"], (default_gamma, default_tau))}
                                        if fold == "F1" else
                                        {k: float(v) for k, v in zip(["gamma", "tau"], (best_f2 if fold == "F2" else best_f3))})}
        # Formal comparisons: BMA vs market/equal/simplex, Brier + logloss.
        for comp, pbase in [("market", base["market"]), ("equal", equal), ("simplex", simplex)]:
            for metric in ["brier", "logloss"]:
                t = compare(y, bma, pbase, te.gid.to_numpy(), te.date.to_numpy(),
                            SEED + 100 + int(fold[-1]) + len(comp) + len(metric),
                            f"{fold}:BMA_vs_{comp}", fold, f"BMA_vs_{comp}", metric)
                tests.append(t)
        # Date-level BMA weights summary.
        n1d = int(f1_test.date.nunique())
        n2d = int(f2_test.date.nunique())
        wrows = w1 if fold == "F1" else (w12[n1d:] if fold == "F2" else w123[n1d + n2d:])
        weight_series = {k: [w["weights"][k] for w in wrows] for k in MODELS}
        weights_summary[fold] = {
            "dates": len(wrows),
            "mean_weights": {k: float(np.mean(v)) for k, v in weight_series.items()},
            "last_date_weights": wrows[-1]["weights"] if wrows else None,
            "last_dates": wrows[-3:],
        }
        frame = pd.DataFrame({
            "p_model": bma, "p_market": base["market"], "outcome": y,
            "date": te.date.astype(str).to_numpy(), "gid": te.gid.astype(str).to_numpy(),
            "fold": fold, "sport": te.sport.astype(str).to_numpy(),
            "market": te.market.astype(str).to_numpy(),
            "p_equal": equal, "p_simplex": simplex,
            "p_gbdt": base["gbdt"], "p_ridge": base["ridge"], "p_param": base["param"],
        })
        if fold == "F3":
            frame["ticker"] = te.ticker.astype(str).to_numpy()
            frame["yes_ask"] = te.yes_ask.to_numpy()
            frame["no_ask"] = te.no_ask.to_numpy()
        fold_frames.append(frame)
        log(f"{fold} metrics BMA brier={mm['BMA']['brier']:.6f} ll={mm['BMA']['logloss']:.6f}")

    # F3 taker ROI on real Kalshi asks (BMA and market prior).
    f3_obj = folds["F3"]
    roi_bma = trade_sim(f3, f3_bma)
    roi_market = trade_sim(f3, f3_pred["market"])
    roi_equal = trade_sim(f3, folds["F3"]["base"]["market"] * 0 + np.mean(
        np.column_stack([folds["F3"]["base"][k] for k in MODELS]), axis=1))
    # Add formal ROI tests for BMA.
    for cl_name, pcl in [("gid", "p_gid"), ("date", "p_date")]:
        tests.append({
            "key": f"F3:BMA_ROI_{cl_name}", "fold": "F3", "family": "BMA_ROI",
            "metric": "roi_post_fee", "d": roi_bma.get("roi_post_fee"),
            "ci_gid": roi_bma.get("ci_gid"), "ci_date": roi_bma.get("ci_date"),
            "p_gid": roi_bma.get("p_gid"), "p_date": roi_bma.get("p_date"),
            "p_raw": roi_bma.get(pcl),
        })

    # Creative candidate scan.
    creative = {}
    log("running creative candidate scan")
    for fold, tr_df, te_df in [("F1", f1_train, f1_test), ("F2", f2_train, f2_test),
                               ("F3", all_hist, f3)]:
        cr, ct = creative_scan(fold, tr_df, te_df, SEED + 700)
        creative[fold] = cr
        tests.extend(ct)

    # Multiplicity correction globally.
    pvals = [t["p_raw"] for t in tests]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for t, q, h in zip(tests, qbh, qholm):
        t["q_bh_global"] = None if not np.isfinite(q) else float(q)
        t["p_holm_global"] = None if not np.isfinite(h) else float(h)
    n_bh05 = int(np.sum(np.isfinite(qbh) & (qbh <= 0.05)))
    n_holm05 = int(np.sum(np.isfinite(qholm) & (qholm <= 0.05)))
    tests_by_key = {t["key"]: t for t in tests}

    # Promotion gates: all six BMA-vs benchmarks (market/equal/simplex) on
    # Brier and logloss must be negative with CI upper < 0 and BH q <= 0.05.
    promo_keys = []
    for fold in ["F1", "F2", "F3"]:
        for comp in ["market", "equal", "simplex"]:
            for metric in ["brier", "logloss"]:
                promo_keys.append(f"{fold}:BMA_vs_{comp}:{metric}" if False else
                                  f"{fold}:BMA_vs_{comp}")
    # Build exact test lookups for the promotion bar.
    promo_details = []
    promo_pass = True
    for fold in ["F1", "F2", "F3"]:
        for comp in ["market", "equal", "simplex"]:
            for metric in ["brier", "logloss"]:
                t = next((x for x in tests if x["fold"] == fold and x["family"] == f"BMA_vs_{comp}"
                          and x["metric"] == metric), None)
                if t is None:
                    promo_pass = False
                    promo_details.append({"fold": fold, "comparison": comp, "metric": metric,
                                          "pass": False, "reason": "missing"})
                    continue
                ci = t["ci_gid"] + t["ci_date"] if (t["ci_gid"][0] is not None and t["ci_date"][0] is not None) else None
                ok = (t["d"] is not None and t["d"] < 0 and t["q_bh_global"] is not None and
                      t["q_bh_global"] <= 0.05 and t["ci_gid"][1] is not None and t["ci_gid"][1] < 0
                      and t["ci_date"][1] is not None and t["ci_date"][1] < 0)
                promo_pass = promo_pass and bool(ok)
                promo_details.append({"fold": fold, "comparison": comp, "metric": metric,
                                      "d": t["d"], "ci_gid": t["ci_gid"], "ci_date": t["ci_date"],
                                      "q_bh": t["q_bh_global"], "pass": bool(ok)})
    coverage_gate = bool(f3_audit["et_dates"] >= 15 and f3_audit["tickers"] >= 23000)
    # Maker claim not used. Still run read-only maker simulator diagnostic only
    # if available and shadow_sim has enough dates; otherwise record not claimed.
    maker_diag = {"maker_claim_made": False, "shadow_sim_path": str(OUT / "fbq404_work/shadow_sim.parquet")}
    try:
        sh = pd.read_parquet(OUT / "fbq404_work/shadow_sim.parquet")
        maker_diag["shadow_sim_rows"] = int(len(sh))
        maker_diag["shadow_sim_et_dates"] = int(sh["slate_date"].nunique())
        maker_diag["maker_claim_allowed_15_dates"] = bool(sh["slate_date"].nunique() >= 15)
        maker_diag["note"] = "diagnostic only; no maker-priced ROI/EDGE claim made"
    except Exception as e:
        maker_diag["error"] = str(e)

    if not coverage_gate or not promo_pass:
        verdict = "NO EDGE"
    elif promo_pass and coverage_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "INCONCLUSIVE"
    gates = {
        "verdict": verdict,
        "EDGE": bool(verdict == "EDGE"),
        "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"),
        "NO_EDGE": bool(verdict == "NO EDGE"),
        "coverage_gate": coverage_gate,
        "promotion_bar_pass": bool(promo_pass),
        "promotion_details": promo_details,
        "multiplicity": {"tests": len(tests), "bh_le_0_05": n_bh05, "holm_le_0_05": n_holm05},
        "dual_baseline": {
            "F1_F2": "B1_market_close = real-vig side fair (consensus_main/book_contract/book_game_contract)",
            "F3": "Kalshi paired mid (score) and real Kalshi yes/no asks (ROI)",
            "historical_kalshi_mid_available": False,
        },
    }

    # Final prediction table.
    preds_out = pd.concat(fold_frames, ignore_index=True)
    preds_out.to_csv(PRED_PATH, index=False)

    # Frozen + blind verification on F3 BMA predictions.
    log("running frozen_evaluator + blind_recompute on F3 BMA")
    f3_verify = folds["F3"]["test"][["ticker", "gid", "date", "y", "p_market"]].copy()
    f3_verify["outcome"] = f3_verify.y.astype(float)
    f3_verify["p_model"] = f3_bma
    verification = run_frozen_verification(f3_verify, "BMA")
    log(f"frozen ran={verification['frozen'].get('ran')} rc={verification['frozen'].get('returncode')} "
        f"blind ran={verification['blind'].get('ran')} rc={verification['blind'].get('returncode')}")

    result = {
        "study": "FBQ-721",
        "stem": STEM,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "gates": gates,
        "hist_audit": hist_audit,
        "f3_audit": f3_audit,
        "coverage": cov,
        "bma": {"default_params_F1": {"gamma": default_gamma, "tau": default_tau},
                "F2_params_tuned_on_F1": {"gamma": best_f2[0], "tau": best_f2[1], "F1_logloss": best_f2_ll},
                "F3_params_tuned_on_F1_F2": {"gamma": best_f3[0], "tau": best_f3[1], "F1_F2_logloss": best_f3_ll},
                "weights": weights_summary},
        "base_model_info": base_model_info,
        "metrics": metrics,
        "roi_f3": {"BMA": roi_bma, "market": roi_market, "equal": roi_equal},
        "creative": creative,
        "tests": tests,
        "maker_diagnostic": maker_diag,
        "verification": verification,
        "artifacts": {"script": str(SCRIPT_PATH), "json": str(JSON_PATH),
                      "report": str(MD_PATH), "preds": str(PRED_PATH)},
        "compliance": {
            "read_only_sqlite": True, "translated_main_fair_used": 0,
            "et_slate_date_joins": True, "nov_28_29_excluded": True,
            "maker_claim_made": False, "no_bets": True, "no_api": True,
            "no_secrets": True, "no_git_push": True,
            "compact_preds_kept": "final required per-row OOS predictions only; no intermediate variant dumps",
        },
    }
    with open(JSON_PATH, "w", encoding="utf-8") as fh:
        json.dump(clean(result), fh, indent=2)

    write_report(result)
    if not SMOKE:
        append_master(result)
    log(f"done verdict={verdict}")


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
    L.append("# FBQ-721: Causal Online Bayesian Model Averaging Across Sport x Stat Regimes")
    L.append("")
    L.append(f"**Date:** 2026-12-26  |  **Verdict:** **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("## 1. Objective")
    L.append("Test whether strictly causal, exponentially tilted posterior log-score weights over four diverse base families "
             "(GBDT residual, ridge-logit residual, NB2/parametric, and market prior) adapt better than static equal/simplex "
             "ensembles and the market baseline across F1/F2 historical real-vig folds and F3 Dec-2026 real Kalshi asks.")
    L.append("")
    L.append("## 2. Data & Guardrails")
    ha, fa, cov = r["hist_audit"], r["f3_audit"], r["coverage"]
    L.append(f"- Historical rows={ha['rows']:,}; seasons={ha['seasons']}; sports={ha['sports']}; "
             f"date range={ha['date_range']}. Sources: NBA `fs_nba_base.parquet` real-vig `nv_over`; NHL/NCAAB "
             "`fs_parlay_legs.parquet` real-vig `book_contract`/`book_game_contract`. "
             f"`translated_main_fair` used=0; Nov 28-29 excluded; F1/F2 gid overlap={ha['f1_f2_gid_overlap']}.")
    L.append(f"- F3 rows={fa['rows']:,}, tickers={fa['tickers']:,}, games={fa['events']:,}, ET dates={fa['et_dates']} "
             f"({fa['date_min']}..{fa['date_max']}), paired YES/NO real Kalshi quotes, spread<=0.05, exact ceil taker fees. "
             f"Global coverage: quote files={cov['quote_files']}, quote rows={cov['quote_rows']:,}, "
             f"settled quote tickers={cov['settled_tickers_any_series']:,}, settled ET dates={cov['settled_et_dates_any_series']}, "
             f"coverage gate (>=15 ET dates and >=23k legs)={cov['coverage_gate_15_dates_23k_legs_global']}.")
    L.append(f"- Guardrails: ET `slate_date` computed from `game_start_utc` via `America/New_York`; "
             f"`odds_hist.db` opened only with read-only URI (`{cov['odds_hist_audit']}`); no `translated_main_fair`; "
             "no maker-ROI claim (maker simulation is diagnostic only); no live/model/API/secrets/bets.")
    L.append("")
    L.append("## 3. Method")
    L.append("- **Base families:** (1) GBDT residual over market logit (`HistGradientBoostingRegressor`); "
             "(2) ridge-logit residual with L2=100; (3) NB2 count model for NBA/NHL player props and regularized "
             "Platt-line parametric model for NCAAB team markets where actual magnitudes are absent; (4) market prior. "
             "All fit only on prior seasons; F3 is zero-refit on all historical seasons.")
    bm = r["bma"]
    L.append(f"- **Causal online BMA:** weights `w_t = softmax(tau * S_t)` where `S_t = gamma*S_(t-1) + mean_date log p_k(y)` "
             f"updates only after scoring each date. F1 fixed default={bm['default_params_F1']}; "
             f"F2 tuned on F1 OOS={bm['F2_params_tuned_on_F1']}; F3 tuned on F1+F2 OOS={bm['F3_params_tuned_on_F1_F2']}.")
    for fold in ["F1", "F2", "F3"]:
        w = r["bma"]["weights"][fold]
        L.append(f"- {fold} mean BMA weights={w['mean_weights']}; last date weights={w['last_date_weights']}.")
    L.append("")
    L.append("## 4. Core OOS Results")
    L.append("Clustered B=2000 bootstrap by `gid` and ET `date`; negative delta = model beats benchmark.")
    L.append("")
    L.append("| Fold | Model | Brier | LogLoss | ECE |")
    L.append("|---|---|---|---|---|")
    for fold in ["F1", "F2", "F3"]:
        mm = r["metrics"][fold]["models"]
        for name in ["BMA", "equal", "simplex", "market", "gbdt", "ridge", "param"]:
            L.append(f"| {fold} | {name} | {fmt(mm[name]['brier'])} | {fmt(mm[name]['logloss'])} | {fmt(mm[name]['ece10'])} |")
    L.append("")
    L.append("### Formal BMA comparisons")
    L.append("| Fold | Comparison | Metric | Delta | CI_gid | CI_date | p_raw | BH q | Holm p |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for t in r["tests"]:
        if t["family"].startswith("BMA_vs_"):
            L.append(f"| {t['fold']} | {t['family']} | {t['metric']} | {fmt(t['d'])} | {fmt_ci(t['ci_gid'])} | "
                     f"{fmt_ci(t['ci_date'])} | {fmt(t['p_raw'],4)} | {fmt(t['q_bh_global'],4)} | {fmt(t['p_holm_global'],4)} |")
    L.append("")
    L.append("## 5. F3 Real-Ask Taker ROI (fee-adjusted)")
    for name, rr in r["roi_f3"].items():
        L.append(f"- {name}: trades={rr.get('trades')}, dates={rr.get('et_dates')}, ROI={fmt(rr.get('roi_post_fee'))}, "
                 f"CI_gid={fmt_ci(rr.get('ci_gid'))}, CI_date={fmt_ci(rr.get('ci_date'))}, p_gid={fmt(rr.get('p_gid'),4)}, "
                 f"p_date={fmt(rr.get('p_date'),4)}.")
    L.append(f"- Maker diagnostic: {r['maker_diagnostic']}. No maker-priced ROI or EDGE claim is made.")
    L.append("")
    L.append("## 6. Creative Candidate Variables (NBA quote-derived, chronological OOS)")
    L.append("| Fold | Candidate | Coef | dBrier | p_Brier | dLogLoss | p_LL |")
    L.append("|---|---|---|---|---|---|---|")
    for fold, cr in r["creative"].items():
        for name, v in cr.items():
            L.append(f"| {fold} | {name} | {fmt(v.get('coefficient'),4)} | {fmt(v.get('d_brier'))} | "
                     f"{fmt(v.get('p_brier'),4)} | {fmt(v.get('d_logloss'))} | {fmt(v.get('p_logloss'),4)} |")
    L.append(f"- Global multiplicity across {r['gates']['multiplicity']['tests']} formal tests: "
             f"BH<=0.05 count={r['gates']['multiplicity']['bh_le_0_05']}, Holm<=0.05 count={r['gates']['multiplicity']['holm_le_0_05']}.")
    L.append("")
    L.append("## 7. Strongest Counterargument & Gate Verdict")
    L.append("- **Counterargument tested head-on:** a market-anchored ensemble can only beat Kalshi mid by taking "
             "real quote risk or by fitting noise; if BMA mostly puts weight on the market prior, its apparent gain "
             "over equal/simplex is just removing weak base families, not creating edge over the market. The promotion "
             "bar therefore requires BMA to beat equal, simplex, AND market/Kalshi mid on both clustered OOS Brier and "
             "log-loss with global BH q<=0.05 across all three folds.")
    L.append(f"- **Gate result:** verdict={g['verdict']}, promotion_bar_pass={g['promotion_bar_pass']}, "
             f"coverage_gate={g['coverage_gate']}, BH<=0.05={g['multiplicity']['bh_le_0_05']}, "
             f"Holm<=0.05={g['multiplicity']['holm_le_0_05']}.")
    failed = [d for d in g["promotion_details"] if not d["pass"]]
    L.append(f"- Promotion comparisons failed: {len(failed)} of {len(g['promotion_details'])} "
             "(listed in JSON `gates.promotion_details`).")
    L.append("- **Limitations:** F3 historical head-to-head against Kalshi mid is only available on F3 because "
             "`quote_time_log` starts 2026-12-03; F1/F2 compare against real-vig B1_market_close only. NFL has no "
             "finalized binary F3 results in the local results file. The parametric family uses NB2 for count props and "
             "Platt-line calibration for NCAAB team markets because historical NCAAB actual magnitudes are absent.")
    L.append("")
    L.append("## 8. Verification & Artifacts")
    fv, br = r["verification"]["frozen"], r["verification"]["blind"]
    L.append(f"- `frozen_evaluator.py`: ran={fv.get('ran')}, rc={fv.get('returncode')}, status=discard (verification-only proxy).")
    parsed = br.get("parsed")
    L.append(f"- `blind_recompute.py`: ran={br.get('ran')}, rc={br.get('returncode')}, parsed={json.dumps(parsed)[:500] if parsed else None}.")
    L.append(f"- Temp verification dumps deleted={fv.get('tmp_files_deleted')}; only final required per-row predictions remain.")
    L.append(f"- Artifacts: `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv`; MASTER_FINDINGS.md 5-line append.")
    L.append("- Read-only inputs only; no SQLite writes, no live wiring, no bets/API/secrets, no git commit/push.")
    MD_PATH.write_text("\n".join(L) + "\n", encoding="utf-8")


def append_master(r):
    marker = "<!-- FBQ-721 verified summary -->"
    if MASTER.exists() and marker in MASTER.read_text(encoding="utf-8"):
        return
    g = r["gates"]
    mm = r["metrics"]
    f3m = r["metrics"]["F3"]["models"]["BMA"]
    f1m = r["metrics"]["F1"]["models"]["BMA"]
    f2m = r["metrics"]["F2"]["models"]["BMA"]
    roi = r["roi_f3"]["BMA"]
    t_f3_mkt_b = next((x for x in r["tests"] if x["key"] == "F3:BMA_vs_market" and x["metric"] == "brier"), {})
    t_f3_mkt_l = next((x for x in r["tests"] if x["key"] == "F3:BMA_vs_market" and x["metric"] == "logloss"), {})
    lines = [
        marker,
        "## FBQ-721 verified summary (2026-12-26) — FBQ-696 Child #2: Causal Online BMA",
        f"1. **Verdict: {g['verdict']}** | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | "
        f"promotion_bar_pass={g['promotion_bar_pass']} | coverage_gate={g['coverage_gate']} | "
        f"F1 Brier/LL={fmt(f1m['brier'])}/{fmt(f1m['logloss'])}; F2={fmt(f2m['brier'])}/{fmt(f2m['logloss'])}; "
        f"F3={fmt(f3m['brier'])}/{fmt(f3m['logloss'])}.",
        f"2. **OOS metric & clustered 95% CI:** F3 BMA vs Kalshi mid dBrier={fmt(t_f3_mkt_b.get('d'))} "
        f"CI_gid={fmt_ci(t_f3_mkt_b.get('ci_gid'))} q_BH={fmt(t_f3_mkt_b.get('q_bh_global'),4)}; "
        f"dLogLoss={fmt(t_f3_mkt_l.get('d'))} CI_gid={fmt_ci(t_f3_mkt_l.get('ci_gid'))} "
        f"q_BH={fmt(t_f3_mkt_l.get('q_bh_global'),4)}; F3 real-ask BMA trades={roi.get('trades')} "
        f"ROI={fmt(roi.get('roi_post_fee'))} CI_date={fmt_ci(roi.get('ci_date'))}.",
        f"3. **Coverage/guardrails:** historical rows={r['hist_audit']['rows']:,}; F3 rows={r['f3_audit']['rows']:,}, "
        f"tickers={r['f3_audit']['tickers']:,}, ET dates={r['f3_audit']['et_dates']} "
        f"({r['f3_audit']['date_min']}..{r['f3_audit']['date_max']}); global coverage settled tickers="
        f"{r['coverage']['settled_tickers_any_series']:,}, ET dates={r['coverage']['settled_et_dates_any_series']}; "
        f"translated_main_fair used=0; ET slate_date joins; Nov28-29 excluded; exact ceil fees; spread<=0.05; "
        f"maker claim made={r['maker_diagnostic']['maker_claim_made']} (shadow_sim dates="
        f"{r['maker_diagnostic'].get('shadow_sim_et_dates')}).",
        f"4. **Mechanism & multiplicity:** causal date-by-date posterior log-score weights over GBDT/ridge/NB2-param/market; "
        f"F2 params={r['bma']['F2_params_tuned_on_F1']}; F3 params={r['bma']['F3_params_tuned_on_F1_F2']}; "
        f"tests={g['multiplicity']['tests']}, BH<=0.05={g['multiplicity']['bh_le_0_05']}, "
        f"Holm<=0.05={g['multiplicity']['holm_le_0_05']}; creative variables tested="
        f"{','.join(CREATIVES)}; strongest counterargument (BMA only deweights weak families and cannot beat market) "
        "tested head-on with the strict all-benchmark gate.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv`; "
        "read-only SQLite URI audit only, no intermediate dumps kept, no live/API/bets/secrets, no git commit/push.",
        "",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("MASTER_FINDINGS.md appended")


if __name__ == "__main__":
    main()
