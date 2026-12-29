#!/usr/bin/env python3
"""FBQ-764: Regime-aware online model averaging (market-prior anchor, change-point resets,
opportunity-residual arbitration, and two-sided fee-aware abstention).

Research only. Inputs are local and read-only. SQLite is opened only via URI
`file:...?mode=ro` (odds_hist.db only). No live wiring, no bets, no order APIs,
no credentials, no git commit/push. All outputs stay under research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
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
STEM = "fbq764_ml_online_expert_weights_regime_drift"
MD_PATH = OUT / f"{STEM}.md"
JSON_PATH = OUT / f"{STEM}.json"
PRED_PATH = OUT / f"{STEM}_preds.csv"
SCRIPT_PATH = OUT / f"{STEM}.py"
MASTER = OUT / "MASTER_FINDINGS.md"
FROZEN = OUT / "frozen_evaluator.py"
BLIND = OUT / "blind_recompute.py"
LEGS = OUT / "fs_parlay_legs.parquet"
NBA_BASE = OUT / "fs_nba_base.parquet"
BOX_PKL = OUT / "fbq491_work" / "box_all.pkl"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
ESPN_PBP = ROOT / "research/ideas/data_dig/clean/nba_espn_pbp_2026-10-21_2026-11-30.parquet"
SHADOW_SIM = OUT / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = OUT / "maker_fill_simulator.py"
ET = ZoneInfo("America/New_York")
SEED = 7642026
B = 2000
EPS = 1e-5
SMOKE = os.environ.get("FBQ764_SMOKE", "0") == "1"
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
MARKET_MAP = {"pts": "player_points", "reb": "player_rebounds",
              "ast": "player_assists", "tpm": "player_threes"}
NEW_FEATS = [
    "box_oreb_rate5", "box_three_share5", "box_ft_rate5", "box_tov_rate5",
    "box_pace5", "box_lineup_shock", "box_player_stat_resid",
    "box_min_trend", "box_player_min_drop",
    "pbp_rim_share5", "pbp_shot_dist5", "pbp_three_share5",
    "pbp_oreb_rate5", "pbp_pace_plays5",
    "odds_move_abs", "odds_move_velocity", "odds_close_disp", "odds_overround",
]
FEATURE_CANDIDATES = [
    "box_oreb_rate5", "box_lineup_shock", "box_player_stat_resid",
    "pbp_rim_share5", "pbp_shot_dist5", "odds_move_abs", "odds_move_velocity",
]


def log(msg: str) -> None:
    print(f"[FBQ-764 {time.time()-T0:6.1f}s] {msg}", flush=True)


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
    if isinstance(v, Path):
        return str(v)
    return v


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return " ".join([t for t in s.split() if t])


def fee_ceil(p, rate=0.07):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_safe(p, eps=EPS):
    return sp_logit(np.clip(np.asarray(p, float), eps, 1.0 - eps))


def softmax(z):
    z = np.asarray(z, float)
    z = z - np.max(z)
    e = np.exp(z)
    return e / np.sum(e)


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


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.minimum.accumulate((pv[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = adj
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


def boot_roi_zero(profit, cost, cluster, seed, b=None):
    b = B if b is None else b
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
    draws = np.empty(b)
    chunk = 200
    for st in range(0, b, chunk):
        m = min(chunk, b - st)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        den = c[idx].sum(1)
        draws[st:st + m] = np.where(den > 0, s[idx].sum(1) / np.maximum(den, 1e-12), np.nan)
    p_lo = (np.sum(draws <= 0) + 1) / (b + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (b + 1)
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


def trade_sim(d, pred, edge_min=0.01, ask_yes="yes_ask", ask_no="no_ask"):
    pred = np.asarray(pred, float)
    ya = d[ask_yes].to_numpy(float)
    na = d[ask_no].to_numpy(float)
    ea = pred - ya - fee_ceil(ya)
    eb = (1 - pred) - na - fee_ceil(na)
    choose = ea >= eb
    edge = np.maximum(ea, eb)
    mask = edge >= edge_min
    x = d.loc[mask]
    if not len(x):
        return {"trades": 0, "games": 0, "et_dates": 0, "roi": None, "ci_gid": None,
                "ci_date": None, "p_gid": None, "p_date": None, "mean_profit": None,
                "total_profit": 0.0, "total_stake": 0.0, "edge_threshold": edge_min,
                "fee": "ceil(0.07*p*(1-p)*100)/100", "price_source": "real asks, spread<=0.05"}
    ask = np.where(choose[mask], x[ask_yes].to_numpy(float), x[ask_no].to_numpy(float))
    hit = np.where(choose[mask], x.y.to_numpy(float), 1 - x.y.to_numpy(float))
    fee = fee_ceil(ask)
    profit = hit - ask - fee
    cost = ask + fee
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    bg = boot_roi_zero(profit, cost, x.gid.to_numpy(), SEED + 701)
    bd = boot_roi_zero(profit, cost, x.date.to_numpy(), SEED + 709)
    return {"trades": int(len(x)), "games": int(x.gid.nunique()),
            "et_dates": int(x.date.nunique()), "roi": roi, "roi_post_fee": roi,
            "mean_profit": float(profit.mean()), "total_profit": float(profit.sum()),
            "total_stake": float(cost.sum()),
            "ci_gid": bg["ci"], "ci_date": bd["ci"],
            "p_gid": bg.get("p"), "p_date": bd.get("p"),
            "edge_threshold": edge_min, "fee": "ceil(0.07*p*(1-p)*100)/100",
            "price_source": "real asks, spread<=0.05"}


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_historical():
    con = duckdb.connect()
    nba = con.execute(f"""
      SELECT CAST(gid AS VARCHAR) gid, CAST(date_et AS VARCHAR) date, CAST(season AS VARCHAR) season,
             'NBA' sport, CAST(stat AS VARCHAR) market, CAST(line AS DOUBLE) line,
             CAST(nv_over AS DOUBLE) p_market, CAST(over AS DOUBLE) y, CAST(actual AS DOUBLE) actual,
             CAST(lead_min AS DOUBLE) lead_min, CAST(nbooks_all AS DOUBLE) nbooks_all,
             CAST(max_span AS DOUBLE) max_span, CAST(po AS DOUBLE) po, CAST(pu AS DOUBLE) pu,
             CAST(po AS DOUBLE) yes_ask, CAST(pu AS DOUBLE) no_ask,
             CAST(pid AS VARCHAR) pid, CAST(team AS VARCHAR) team, CAST(player AS VARCHAR) player,
             CAST(min AS DOUBLE) min, CAST(rest_days AS DOUBLE) rest_days,
             CAST(b2b AS DOUBLE) b2b, CAST(travel_miles AS DOUBLE) travel_miles,
             CAST(tz_shift AS DOUBLE) tz_shift, CAST(altitude_visitor AS DOUBLE) altitude_visitor,
             CAST(pace_game AS DOUBLE) pace_game, CAST(min_mean AS DOUBLE) min_mean,
             CAST(mean_stat AS DOUBLE) mean_stat, CAST(sd_stat AS DOUBLE) sd_stat,
             CAST(starter_pf AS DOUBLE) starter_pf, CAST(posg_pf AS VARCHAR) posg_pf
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
             NULL::DOUBLE po, NULL::DOUBLE pu, CAST(ask AS DOUBLE) yes_ask, NULL::DOUBLE no_ask,
             CAST(NULL AS VARCHAR) pid, CAST(NULL AS VARCHAR) team, CAST(player_key AS VARCHAR) player,
             NULL::DOUBLE min, NULL::DOUBLE rest_days, NULL::DOUBLE b2b,
             NULL::DOUBLE travel_miles, NULL::DOUBLE tz_shift, NULL::DOUBLE altitude_visitor,
             NULL::DOUBLE pace_game, NULL::DOUBLE min_mean, NULL::DOUBLE mean_stat,
             NULL::DOUBLE sd_stat, NULL::DOUBLE starter_pf, NULL::DOUBLE posg_pf
      FROM read_parquet('{LEGS}')
      WHERE side='YES' AND hit IN (0,1) AND fair > 0.001 AND fair < 0.999
        AND ask > 0.001 AND ask < 0.999 AND line IS NOT NULL
        AND substr(CAST(date AS VARCHAR),6,5) NOT IN ('11-28','11-29')
        AND ((sport='NHL' AND market='player_points' AND price_source='book_contract')
          OR (sport='NCAAB' AND market IN ('total','spread','moneyline')
              AND price_source='book_game_contract'))
    """).df()
    con.close()
    nba["market_width"] = np.maximum((nba.po + nba.pu - 1.0).abs() / 2.0, 0.0)
    nba["spread_proxy"] = np.maximum(nba.po - nba.p_market, nba.pu - (1.0 - nba.p_market)).clip(lower=0)
    nba["nk"] = nba.player.map(norm_name)
    if len(other):
        other["market_width"] = other.market_width.clip(lower=0).fillna(0.0)
        other["spread_proxy"] = other.market_width
        other["nk"] = other.player.map(norm_name)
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
        "dnp_rows_in_metric_panel": int((pd.to_numeric(d.get("min"), errors="coerce").fillna(1) < 1).sum()),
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
        ne = c.execute("SELECT count(*) FROM events").fetchone()[0]
        c.close()
        odds_audit = {"opened_read_only": True, "prop_lines_rows": int(n), "events_rows": int(ne),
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
          minutes_to_tip, snapshot_ts_utc, team, player, injury_status, market_type,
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
    d["gid"] = d.gid.astype(str)
    d["p_market"] = ((d.yb + d.ya) / 2.0 + 1.0 - (d.nb + d.na) / 2.0) / 2.0
    d["mid_yes"] = (d.yb + d.ya) / 2.0
    d["market_width"] = ((d.spr_yes + d.spr_no) / 2.0).clip(lower=0)
    d["spread_proxy"] = np.maximum(d.spr_yes, d.spr_no).clip(lower=0)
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
    d["yes_bid"] = d.yb
    d["no_bid"] = d.nb
    d["y"] = d.y.astype(float)
    d["team"] = d.team.astype(str).replace({"None": "", "nan": ""})
    d["player"] = d.player.astype(str).replace({"None": "", "nan": ""})
    d["nk"] = d.player.map(lambda x: norm_name(x) if x else "")
    d["pid"] = ""
    d = d.sort_values(["date", "gid", "ticker"]).reset_index(drop=True)
    audit = {
        "rows": int(len(d)), "tickers": int(d.ticker.nunique()),
        "events": int(d.gid.nunique()), "et_dates": int(d.date.nunique()),
        "date_min": str(d.date.min()), "date_max": str(d.date.max()),
        "by_series": d.groupby("series").agg(rows=("ticker", "size"), dates=("date", "nunique"),
                                             tickers=("ticker", "nunique")).to_dict("index"),
        "spread_max": 0.05, "fee": "ceil(0.07*p*(1-p)*100)/100",
        "translated_main_fair_used": 0,
        "dnp_rule": "finalized binary results only; scalar/void/unknown excluded; injury Out/DNP excluded from ROI trades",
    }
    return d, audit

# ---------------------------------------------------------------------------
# New candidate features: box scores (rotation/opportunity), PBP (shot geometry), odds_hist
# ---------------------------------------------------------------------------
def build_box_features(hist):
    with open(BOX_PKL, "rb") as fh:
        box = pd.read_pickle(fh)
    box["gid"] = box.gid.astype(str)
    box["date_et"] = box.date_et.astype(str)
    box["pid"] = pd.to_numeric(box.pid, errors="coerce").astype("Int64")
    box["dnp"] = pd.to_numeric(box.dnp, errors="coerce").fillna(0).astype(int)
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fgm", "fta", "oreb", "dreb", "tov"]:
        box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0.0)
    box["eff_min"] = np.where(box.dnp == 1, 0.0, box["min"])
    # Team-game aggregates and opponent values.
    tg = box.groupby(["gid", "date_et", "team", "opp"], as_index=False).agg(
        pts=("pts", "sum"), oreb=("oreb", "sum"), dreb=("dreb", "sum"),
        fga=("fga", "sum"), fgm=("fgm", "sum"), tpa=("tpa", "sum"),
        tpm=("tpm", "sum"), fta=("fta", "sum"), tov=("tov", "sum"), ast=("ast", "sum"))
    opp = tg[["gid", "team", "pts", "dreb", "fga"]].rename(
        columns={"team": "opp", "pts": "opp_pts", "dreb": "opp_dreb", "fga": "opp_fga"})
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    tg["tot_pts"] = tg.pts + tg.opp_pts.fillna(tg.pts)
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    g = tg.groupby("team", sort=False)
    roll = {}
    for c in ["oreb", "opp_dreb", "fga", "fgm", "tpa", "fta", "tov", "ast"]:
        roll[c] = g[c].transform(lambda s: s.shift(1).rolling(5, min_periods=1).sum())
    tg["box_oreb_rate5"] = roll["oreb"] / (roll["oreb"] + roll["opp_dreb"]).replace(0, np.nan)
    tg["box_three_share5"] = roll["tpa"] / roll["fga"].replace(0, np.nan)
    tg["box_ft_rate5"] = roll["fta"] / roll["fga"].replace(0, np.nan)
    tg["box_tov_rate5"] = roll["tov"] / (roll["fga"] + 0.44 * roll["fta"] + roll["tov"]).replace(0, np.nan)
    tg["box_ast_rate5"] = roll["ast"] / roll["fgm"].replace(0, np.nan)
    tg["box_pace5"] = g["tot_pts"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    # Lineup shock: top-5 trailing-10-minute players whose last game was DNP or <50% of mean.
    pb = box[["gid", "date_et", "pid", "team", "eff_min"]].copy()
    shock_rows = []
    for team, sub in pb.groupby("team", sort=False):
        games = sub[["gid", "date_et"]].drop_duplicates().sort_values(["date_et", "gid"])
        grp = {k: v for k, v in sub.groupby("gid", sort=False)}
        hist_map = {}
        for gm in games.itertuples(index=False):
            means = {pid: float(np.mean(vals[-10:])) for pid, vals in hist_map.items() if len(vals) > 0}
            top5 = sorted(means.items(), key=lambda kv: kv[1], reverse=True)[:5]
            n_sh = 0
            for pid, m in top5:
                last = hist_map[pid][-1]
                if m > 0 and (last <= 0 or last < 0.5 * m):
                    n_sh += 1
            frac = n_sh / 5.0 if len(top5) >= 3 else 0.0
            shock_rows.append({"gid": gm.gid, "team": team, "date_et": gm.date_et,
                               "box_lineup_shock": frac, "box_top5_n": len(top5)})
            if gm.gid in grp:
                for r in grp[gm.gid].itertuples(index=False):
                    if pd.isna(r.pid):
                        continue
                    hist_map.setdefault(int(r.pid), []).append(float(r.eff_min))
    shock = pd.DataFrame(shock_rows)
    tg = tg.merge(shock, on=["gid", "team", "date_et"], how="left")
    tg["box_lineup_shock"] = tg["box_lineup_shock"].fillna(0.0)
    team_feat = tg[["team", "date_et", "box_oreb_rate5", "box_three_share5", "box_ft_rate5",
                    "box_tov_rate5", "box_ast_rate5", "box_pace5", "box_lineup_shock"]].copy()
    # Player trailing features (strictly prior games).
    pbox = box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    gp = pbox.groupby("pid", sort=False)
    for stat in ["pts", "reb", "ast", "tpm", "eff_min"]:
        pbox[f"p_{stat}_mean5"] = gp[stat].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        pbox[f"p_{stat}_sd5"] = gp[stat].transform(lambda s: s.shift(1).rolling(5, min_periods=2).std())
    pbox["p_min_mean10"] = gp["eff_min"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pbox["p_last_min"] = gp["eff_min"].shift(1)
    pbox["box_min_trend"] = pbox["p_eff_min_mean5"] / pbox["p_min_mean10"].replace(0, np.nan)
    pbox["box_player_min_drop"] = np.where(
        (pbox["p_min_mean10"] > 0) & (pbox["p_last_min"] < 0.5 * pbox["p_min_mean10"]), 1.0, 0.0)
    # Player name map: fs_nba_base pid->player plus 2026-27 box names.
    nm = hist[hist.sport.eq("NBA")][["pid", "nk"]].dropna().drop_duplicates("pid")
    nm["pid"] = pd.to_numeric(nm.pid, errors="coerce").astype("Int64")
    box27 = box[box.season_label.astype(str).eq("2026-27") & box.name.notna()][["pid", "name"]].dropna()
    box27["nk"] = box27.name.map(norm_name)
    nm = pd.concat([nm[["pid", "nk"]], box27[["pid", "nk"]]], ignore_index=True).drop_duplicates("pid")
    pbox = pbox.drop(columns=["nk"], errors="ignore").merge(nm, on="pid", how="left")
    # Keep one row per player-date.
    pfeat = pbox[["pid", "nk", "date_et", "box_min_trend", "box_player_min_drop",
                  "p_pts_mean5", "p_pts_sd5", "p_reb_mean5", "p_reb_sd5",
                  "p_ast_mean5", "p_ast_sd5", "p_tpm_mean5", "p_tpm_sd5",
                  "p_eff_min_mean5", "p_min_mean10"]].drop_duplicates(["pid", "date_et"])
    pfeat_nk = pfeat[pfeat.nk.notna()].drop_duplicates(["nk", "date_et"])
    audit = {
        "box_rows": int(len(box)), "team_games": int(len(tg)),
        "seasons": box.groupby("season_label").size().to_dict(),
        "date_min": str(box.date_et.min()), "date_max": str(box.date_et.max()),
        "shock_mean": float(tg.box_lineup_shock.mean()),
        "shock_nonzero_frac": float((tg.box_lineup_shock > 0).mean()),
        "player_feat_rows": int(len(pfeat)), "player_names_mapped": float(pfeat.nk.notna().mean()),
    }
    return team_feat, pfeat, pfeat_nk, audit


def parse_pbp_features():
    rows = []
    rim_keys = ["layup", "dunk", "tip-in", "tip shot", "alley oop", "alley-oop", "finger roll"]
    for kind, files, season in [("slim", sorted(glob.glob(SLIM_GLOB)), "2025-26"),
                                ("raw", sorted(glob.glob(RAW_GLOB)), "2026-27")]:
        for path in files:
            try:
                d = json.load(open(path))
            except Exception:
                continue
            if kind == "slim":
                gid = str(d.get("id", ""))
                date = d.get("date")
                tmap = {str(c["id"]): str(c.get("abbr")) for c in (d.get("competitors") or [])
                        if c.get("id") is not None and c.get("abbr")}
                plays = d.get("plays") or []
            else:
                hdr = d.get("header") or {}
                comp = (hdr.get("competitions") or [{}])[0]
                gid = str(hdr.get("id") or comp.get("id") or "")
                date = comp.get("date")
                tmap = {}
                for c in (comp.get("competitors") or []):
                    tm = c.get("team") or {}
                    if tm.get("id") is not None and tm.get("abbreviation"):
                        tmap[str(tm["id"])] = str(tm["abbreviation"])
                if not tmap:
                    for t in (d.get("boxscore") or {}).get("teams") or []:
                        tm = t.get("team") or {}
                        if tm.get("id") is not None and tm.get("abbreviation"):
                            tmap[str(tm["id"])] = str(tm["abbreviation"])
                plays = d.get("plays") or []
            if not gid or len(tmap) < 2 or not date:
                continue
            stats = {tid: {"oreb": 0, "dreb": 0, "fgm": 0, "fga": 0, "tpa": 0, "tpm": 0,
                           "fta": 0, "ast": 0, "plays": 0, "rim_fga": 0,
                           "dist_sum": 0.0, "dist_n": 0} for tid in tmap}
            for pl in plays:
                if kind == "slim":
                    tid = str(pl.get("tm", ""))
                    typ = str(pl.get("t", ""))
                    txt = str(pl.get("x", ""))
                    pat = 0
                else:
                    tid = str((pl.get("team") or {}).get("id", ""))
                    typ = str((pl.get("type") or {}).get("text", ""))
                    txt = str(pl.get("text", ""))
                    _pv = pd.to_numeric(pl.get("pointsAttempted", 0), errors="coerce")
                    pat = int(_pv) if pd.notna(_pv) else 0
                if tid not in stats:
                    continue
                s = stats[tid]
                if typ == "Offensive Rebound":
                    s["oreb"] += 1
                elif typ == "Defensive Rebound":
                    s["dreb"] += 1
                if typ.startswith("Free Throw"):
                    s["fta"] += 1
                made = " makes " in txt
                missed = " misses " in txt
                if made or missed:
                    s["fga"] += 1
                    if made:
                        s["fgm"] += 1
                    low = txt.lower()
                    is_three = (pat == 3) or ("three point" in low)
                    if is_three:
                        s["tpa"] += 1
                        if made:
                            s["tpm"] += 1
                    if any(k in low for k in rim_keys):
                        s["rim_fga"] += 1
                    m = re.search(r"(\d+)-foot", low)
                    if m:
                        dv = int(m.group(1))
                        if 0 <= dv <= 60:
                            s["dist_sum"] += dv
                            s["dist_n"] += 1
                if "assists" in txt.lower():
                    s["ast"] += 1
                if typ not in ("Substitution", "Timeout", "Full Timeout", "20 Second Timeout"):
                    s["plays"] += 1
            teams = list(tmap.values())
            for tid, ab in tmap.items():
                opp = teams[0] if teams[1] == ab else teams[1]
                other_tid = [k for k, v in tmap.items() if v == opp][0]
                own = stats[tid]
                oth = stats[other_tid]
                rows.append({"season": season, "gid": gid, "date_utc": str(date),
                             "team": ab, "opp": opp, "opp_dreb": oth["dreb"],
                             "opp_fga": oth["fga"], **own})
    tg = pd.DataFrame(rows)
    tg["date_utc"] = pd.to_datetime(tg["date_utc"], utc=True, errors="coerce")
    tg["date_et"] = tg["date_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    tg = tg.dropna(subset=["date_et"]).copy()
    tg = tg.sort_values(["season", "team", "date_et", "gid"]).reset_index(drop=True)
    g = tg.groupby(["season", "team"], sort=False)
    roll = {}
    for c in ["oreb", "opp_dreb", "fga", "tpa", "rim_fga", "dist_sum", "dist_n", "plays"]:
        roll[c] = g[c].transform(lambda s: s.shift(1).rolling(5, min_periods=1).sum())
    tg["pbp_oreb_rate5"] = roll["oreb"] / (roll["oreb"] + roll["opp_dreb"]).replace(0, np.nan)
    tg["pbp_three_share5"] = roll["tpa"] / roll["fga"].replace(0, np.nan)
    tg["pbp_rim_share5"] = roll["rim_fga"] / roll["fga"].replace(0, np.nan)
    tg["pbp_shot_dist5"] = roll["dist_sum"] / roll["dist_n"].replace(0, np.nan)
    tg["pbp_pace_plays5"] = roll["plays"] / 5.0
    fcols = ["team", "date_et", "pbp_oreb_rate5", "pbp_three_share5", "pbp_rim_share5",
             "pbp_shot_dist5", "pbp_pace_plays5"]
    feat = tg[fcols].copy()
    audit = {
        "team_games": int(len(tg)), "games": int(tg.gid.nunique()),
        "by_season": tg.groupby("season").size().to_dict(),
        "date_min": str(tg.date_et.min()), "date_max": str(tg.date_et.max()),
        "rim_share_mean": float(tg.pbp_rim_share5.mean()),
        "shot_dist_mean": float(tg.pbp_shot_dist5.mean()),
        "parse_note": "summary JSON plays; rolling prior-5 lagged features within season",
    }
    return feat, audit


def build_odds_features():
    c = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    query = """
        SELECT market, player, line, over_price, under_price, book,
               commence_time, snapshot_ts
        FROM prop_lines
        WHERE sport='basketball_nba'
          AND market IN ('player_points','player_assists','player_rebounds','player_threes')
          AND over_price IS NOT NULL AND under_price IS NOT NULL AND line IS NOT NULL
    """
    df = pd.read_sql_query(query, c)
    c.close()
    df["nk"] = df["player"].map(norm_name)
    df["comm"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["snap"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df = df[df.comm.notna() & df.snap.notna() & (df.snap <= df.comm)].copy()
    df["date_et"] = df["comm"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")

    def am2imp(p):
        p = np.asarray(p, float)
        dec = np.where(p > 0, p / 100.0 + 1.0,
                       np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
        return np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)

    io = am2imp(df["over_price"].to_numpy(float))
    iu = am2imp(df["under_price"].to_numpy(float))
    ok = (np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) &
          (iu > 0.01) & (iu < 0.99))
    df = df.loc[ok].copy()
    df["fair_over"] = io[ok] / (io[ok] + iu[ok])
    df["overround"] = io[ok] + iu[ok] - 1.0
    df = df.sort_values(["market", "nk", "date_et", "line", "book", "snap"])
    ab = df.groupby(["market", "nk", "date_et", "line", "book"], as_index=False).agg(
        open_fair=("fair_over", "first"), close_fair=("fair_over", "last"),
        first_snap=("snap", "first"), last_snap=("snap", "last"),
        n_snap=("snap", "size"), overround=("overround", "mean"))
    agg = ab.groupby(["market", "nk", "date_et", "line"], as_index=False).agg(
        open_fair=("open_fair", "mean"), close_fair=("close_fair", "mean"),
        n_books=("book", "nunique"), n_snap=("n_snap", "sum"),
        odds_close_disp=("close_fair", "std"), odds_overround=("overround", "mean"),
        first_snap=("first_snap", "min"), last_snap=("last_snap", "max"))
    agg["span_h"] = ((agg.last_snap - agg.first_snap).dt.total_seconds() / 3600.0).clip(lower=0.0)
    agg["odds_move_abs"] = (agg.close_fair - agg.open_fair).abs()
    agg["odds_move_signed"] = agg.close_fair - agg.open_fair
    agg["odds_move_velocity"] = agg.odds_move_abs / agg.span_h.clip(lower=0.25)
    agg = agg[agg.n_books >= 2].copy()
    agg = agg.rename(columns={"market": "odds_market"})
    audit = {
        "source": "data/odds_hist.db prop_lines read-only URI ?mode=ro",
        "raw_valid_rows": int(len(df)), "consensus_rows": int(len(agg)),
        "dates": int(agg.date_et.nunique()),
        "date_min": str(agg.date_et.min()), "date_max": str(agg.date_et.max()),
        "move_abs_mean": float(agg.odds_move_abs.mean()),
        "file_time_reason": "closing snapshot per book; real-vig devig fair; >=2 books; no writes",
    }
    return agg, audit


def attach_features(df, team_feat, pfeat, pfeat_nk, pbp_feat, odds_feat):
    d = df.copy()
    d["date_et"] = d.date.astype(str)
    d["team"] = d.get("team", "").astype(str).replace({"None": "", "nan": ""})
    d["nk"] = d.get("nk", "").astype(str)
    # Team features (box, PBP).
    d = d.merge(team_feat, on=["team", "date_et"], how="left")
    d = d.merge(pbp_feat, on=["team", "date_et"], how="left")
    # Player box features: use pid for historical NBA, normalized name for F3.
    pfeat_p = pfeat.copy()
    pfeat_p["pid_key"] = pfeat_p.pid.astype(str)
    pfeat_p = pfeat_p.drop(columns=["nk", "pid"])
    if "pid" in d.columns:
        d["pid_str"] = d.pid.astype(str).replace({"None": "", "nan": ""})
    else:
        d["pid_str"] = ""
    m_pid = d.pid_str.ne("") & d.sport.eq("NBA")
    if m_pid.any():
        tmp = d.loc[m_pid].merge(pfeat_p, left_on=["pid_str", "date_et"],
                                 right_on=["pid_key", "date_et"], how="left")
        d = pd.concat([tmp, d.loc[~m_pid]], ignore_index=True, sort=False)
    m_nk = d.nk.ne("") & d.sport.eq("NBA") & (d.get("box_min_trend").isna() if "box_min_trend" in d.columns else pd.Series(True, index=d.index))
    if m_nk.any():
        tmp = d.loc[m_nk].merge(pfeat_nk, on=["nk", "date_et"], how="left", suffixes=("", "_nk"))
        for c in ["box_min_trend", "box_player_min_drop", "p_pts_mean5", "p_pts_sd5", "p_reb_mean5",
                  "p_reb_sd5", "p_ast_mean5", "p_ast_sd5", "p_tpm_mean5", "p_tpm_sd5",
                  "p_eff_min_mean5", "p_min_mean10"]:
            if c + "_nk" in tmp.columns:
                if c in tmp.columns:
                    tmp[c] = pd.to_numeric(tmp[c], errors="coerce").fillna(pd.to_numeric(tmp[c + "_nk"], errors="coerce"))
                else:
                    tmp[c] = tmp[c + "_nk"]
                tmp = tmp.drop(columns=[c + "_nk"])
        d = pd.concat([tmp, d.loc[~m_nk]], ignore_index=True, sort=False)
    # Opportunity residual: trailing player mean stat minus current line, scaled by trailing sd.
    stat_col = {"pts": "p_pts", "reb": "p_reb", "ast": "p_ast", "tpm": "p_tpm"}
    mean_v = np.full(len(d), np.nan)
    sd_v = np.full(len(d), np.nan)
    for mk, pre in stat_col.items():
        mask = d.market.eq(mk).to_numpy()
        if mask.any():
            mc = pre + "_mean5"
            sc = pre + "_sd5"
            if mc in d.columns:
                mean_v[mask] = pd.to_numeric(d.loc[mask, mc], errors="coerce").to_numpy(float)
            if sc in d.columns:
                sd_v[mask] = pd.to_numeric(d.loc[mask, sc], errors="coerce").to_numpy(float)
    d["box_player_stat_resid"] = (mean_v - d.line.to_numpy(float)) / np.where(np.isfinite(sd_v) & (sd_v > 1e-6), sd_v, 1.0)
    # Odds_hist features (NBA historical only).
    d["odds_market"] = d.market.map(MARKET_MAP)
    o = odds_feat[["odds_market", "nk", "date_et", "line", "odds_move_abs", "odds_move_velocity",
                   "odds_move_signed", "odds_close_disp", "odds_overround", "open_fair", "close_fair",
                   "n_books"]].copy()
    d = d.merge(o, left_on=["odds_market", "nk", "date_et", "line"],
                right_on=["odds_market", "nk", "date_et", "line"], how="left", suffixes=("", "_od"))
    d["box_player_min_drop"] = pd.to_numeric(d.get("box_player_min_drop"), errors="coerce").fillna(0.0)
    d["box_lineup_shock"] = pd.to_numeric(d.get("box_lineup_shock"), errors="coerce").fillna(0.0)
    d["box_min_trend"] = pd.to_numeric(d.get("box_min_trend"), errors="coerce")
    return d


# ---------------------------------------------------------------------------
# Base models (same families as parent FBQ-721)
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


def ridge_design(train, test, clip_z=False):
    all_df = pd.concat([train, test], ignore_index=True)
    x = all_df[NUM_FEATURES].astype(float).replace([np.inf, -np.inf], np.nan)
    med = x.iloc[:len(train)].median().fillna(0.0)
    x = x.fillna(med)
    mu = x.iloc[:len(train)].mean()
    sd = x.iloc[:len(train)].std().replace(0, 1.0).fillna(1.0)
    sd = sd.where(sd > 1e-8, 1.0)
    z = ((x - mu) / sd).to_numpy(float)
    if clip_z:
        z = np.clip(z, -5.0, 5.0)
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
            r = minimize(_nb2_nll, np.array([0.0, 1.0, 0.0, 0.0, -1.0]),
                         args=(yc, line, lp, lz), method="L-BFGS-B", options={"maxiter": 120})
            th = r.x
            alpha = math.exp(np.clip(th[4], -8, 4))
            mu_tr = np.exp(np.clip(th[0] + th[1] * np.log1p(np.maximum(line, 0.0)) +
                                   th[2] * lp + th[3] * lz, -8, 8))
            line_te = te_np.line.to_numpy(float)[tem]
            mu_te = np.exp(np.clip(th[0] + th[1] * np.log1p(np.maximum(line_te, 0.0)) +
                                   th[2] * lp_te + th[3] * lz_te, -8, 8))
            npar = 1.0 / max(alpha, 1e-8)
            ptr[trm] = 1.0 - nbinom.cdf(np.floor(line), npar, 1.0 / (1.0 + alpha * mu_tr))
            pte[tem] = 1.0 - nbinom.cdf(np.floor(line_te), npar, 1.0 / (1.0 + alpha * mu_te))
            info[f"{g[0]}|{g[1]}"] = {"family": "NB2", "alpha": float(alpha),
                                      "mu_coef": [float(x) for x in th[:4]]}
        else:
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
    preds_tr["gbdt"], preds_te["gbdt"] = fit_gbdt(train, test)
    Xtr, Xte = ridge_design(train, test)
    ptr, pte, beta = fit_ridge_logit(Xtr, train.y.to_numpy(float), logit_safe(train.p_market),
                                     Xte, logit_safe(test.p_market), lam=100.0)
    preds_tr["ridge"], preds_te["ridge"] = ptr, pte
    ptr, pte, pinfo = fit_param(train, test)
    preds_tr["param"], preds_te["param"] = ptr, pte
    preds_tr = {k: preds_tr[k] for k in MODELS}
    preds_te = {k: preds_te[k] for k in MODELS}
    return preds_tr, preds_te, {"param_groups": pinfo, "ridge_beta_norm": float(np.linalg.norm(beta))}

# ---------------------------------------------------------------------------
# Online model averaging variants
# ---------------------------------------------------------------------------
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
        ll = y[m, None] * np.log(P[m]) + (1.0 - y[m, None]) * np.log(1.0 - P[m])
        S = gamma * S + np.mean(ll, axis=0)
    return np.clip(p_out, EPS, 1 - EPS), S, w_rows


def online_bma_var(preds, y, dates, gamma=0.95, tau=2.0, market_prior=0.0,
                   reset_alpha=0.0, shock_by_date=None, update_mode="settled_date",
                   state_s=None):
    names = list(preds.keys())
    k = len(names)
    P = np.column_stack([np.clip(np.asarray(preds[k0], float), EPS, 1 - EPS) for k0 in names])
    y = np.asarray(y, float)
    dates = np.asarray(dates).astype(str)
    S = np.zeros(k) if state_s is None else np.asarray(state_s, float).copy()
    prior_vec = np.zeros(k)
    if market_prior and "market" in names:
        prior_vec[names.index("market")] = float(market_prior)
    p_out = np.empty(len(y))
    w_rows = []
    for d in sorted(np.unique(dates)):
        idx = np.where(dates == d)[0]
        if shock_by_date is not None and shock_by_date.get(str(d), False) and reset_alpha > 0:
            S = (1.0 - reset_alpha) * S
        if update_mode == "leg":
            for i in idx:
                w = softmax(tau * (S + prior_vec))
                p_out[i] = float(P[i] @ w)
                yi = y[i]
                lli = yi * np.log(P[i]) + (1.0 - yi) * np.log(1.0 - P[i])
                S = gamma * S + lli
            w_end = softmax(tau * (S + prior_vec))
            w_rows.append({"date": str(d), "n": int(len(idx)),
                           "weights": {names[j]: float(w_end[j]) for j in range(k)}})
            continue
        w = softmax(tau * (S + prior_vec))
        p_out[idx] = P[idx] @ w
        w_rows.append({"date": str(d), "n": int(len(idx)),
                       "weights": {names[j]: float(w[j]) for j in range(k)}})
        settled = np.isfinite(y[idx])
        if settled.any():
            yi = y[idx][settled, None]
            Pi = P[idx][settled]
            ll = yi * np.log(Pi) + (1.0 - yi) * np.log(1.0 - Pi)
            S = gamma * S + np.mean(ll, axis=0)
    return np.clip(p_out, EPS, 1 - EPS), S, w_rows


def weights_summary(w_rows):
    if not w_rows:
        return {"mean_weights": {}, "last_date_weights": {}, "mean_shock_weight_market": None}
    names = list(w_rows[0]["weights"].keys())
    mean_w = {n: float(np.mean([r["weights"][n] for r in w_rows])) for n in names}
    return {"mean_weights": mean_w, "last_date_weights": w_rows[-1]["weights"],
            "last_date": w_rows[-1]["date"]}


def compute_date_shock(df, shock_thr=0.4, shock_frac=0.05, player_drop_thr=0.5):
    if "box_lineup_shock" not in df.columns:
        return {}, {}
    nba = df[df.sport.eq("NBA")].copy()
    if not len(nba):
        return {}, {}
    flag = ((pd.to_numeric(nba.box_lineup_shock, errors="coerce").fillna(0.0) >= shock_thr) |
            (pd.to_numeric(nba.get("box_player_min_drop"), errors="coerce").fillna(0.0) >= player_drop_thr)).astype(float)
    nba["_flag"] = flag
    agg = nba.groupby("date")["_flag"].agg(["mean", "sum"])
    out = {str(d): bool((row["sum"] >= 1) and (row["mean"] >= shock_frac)) for d, row in agg.iterrows()}
    stats = {"nba_dates": int(len(agg)), "shocked_dates": int(sum(out.values())),
             "shocked_date_frac": float(np.mean(list(out.values()))) if out else 0.0,
             "leg_shock_frac": float(flag.mean())}
    return out, stats


def tune_var_on_oos(preds, y, dates, shock_df, base_gamma, base_tau, grid, primary_only=False):
    best = None
    for g in grid:
        mp = g.get("market_prior", 0.0)
        sa = g.get("reset_alpha", 0.0)
        thr = g.get("shock_thr", 0.4)
        sfr = g.get("shock_frac", 0.05)
        sb = None
        if sa > 0:
            sb, _ = compute_date_shock(shock_df, thr, sfr)
        pp, _, _ = online_bma_var(preds, y, dates, base_gamma, base_tau, market_prior=mp,
                                  reset_alpha=sa, shock_by_date=sb)
        ll = logloss(y, pp)
        if best is None or ll < best[1]:
            best = (dict(g, gamma=base_gamma, tau=base_tau, logloss=ll), ll)
    return best[0]


# ---------------------------------------------------------------------------
# Feature discovery: incremental WF test of new candidates
# ---------------------------------------------------------------------------
def feature_increment_test(fold, train_df, test_df, feat, seed):
    tr = train_df.copy()
    te = test_df.copy()
    for x in (tr, te):
        x[feat] = pd.to_numeric(x[feat], errors="coerce") if feat in x.columns else np.nan
    cov_tr = float(np.isfinite(tr[feat].to_numpy(float)).mean())
    cov_te = float(np.isfinite(te[feat].to_numpy(float)).mean())
    if len(tr) < 200 or len(te) < 100 or cov_tr < 0.30 or cov_te < 0.20:
        return None, []
    ls = fit_line_stats(tr)
    tr = add_engineered(tr, ls)
    te = add_engineered(te, ls)
    ytr = tr.y.to_numpy(float)
    yte = te.y.to_numpy(float)
    Xtr0, Xte0 = ridge_design(tr, te, clip_z=True)
    _, base_te, _ = fit_ridge_logit(Xtr0, ytr, logit_safe(tr.p_market), Xte0, logit_safe(te.p_market), lam=100.0)
    a = tr[feat].to_numpy(float)
    b = te[feat].to_numpy(float)
    med = float(np.nanmedian(a))
    a = np.where(np.isfinite(a), a, med)
    b = np.where(np.isfinite(b), b, med)
    mu = float(np.mean(a))
    sd = float(np.std(a)) or 1.0
    a = np.clip((a - mu) / sd, -5, 5)
    b = np.clip((b - mu) / sd, -5, 5)
    Xtr1 = np.column_stack([Xtr0, a])
    Xte1 = np.column_stack([Xte0, b])
    _, cand_te, beta = fit_ridge_logit(Xtr1, ytr, logit_safe(tr.p_market), Xte1,
                                       logit_safe(te.p_market), lam=100.0)
    out = {"fold": fold, "feature": feat, "n_train": int(len(tr)), "n_test": int(len(te)),
           "coverage_train": cov_tr, "coverage_test": cov_te,
           "coefficient": float(beta[-1]), "brier_base": brier(yte, base_te),
           "brier_candidate": brier(yte, cand_te),
           "logloss_base": logloss(yte, base_te), "logloss_candidate": logloss(yte, cand_te)}
    tests = []
    for metric in ["brier", "logloss"]:
        t = compare(yte, cand_te, base_te, te.gid.to_numpy(), te.date.to_numpy(),
                    seed + 900 + abs(hash(feat)) % 500, f"{fold}:feat:{feat}", fold,
                    f"feat:{feat}", metric)
        out[f"d_{metric}"] = t["d"]
        out[f"ci_gid_{metric}"] = t["ci_gid"]
        out[f"ci_date_{metric}"] = t["ci_date"]
        out[f"p_{metric}"] = t["p_raw"]
        tests.append(t)
    return out, tests


def run_feature_discovery(hist, f3, seed):
    out = {}
    tests = []
    nba = hist[hist.sport.eq("NBA")].copy()
    f3n = f3[f3.sport.eq("NBA")].copy()
    fold_sets = [
        ("F1", nba[nba.season.eq("2023-24")], nba[nba.season.eq("2024-25")]),
        ("F2", nba[nba.season.isin(["2023-24", "2024-25"])], nba[nba.season.eq("2025-26")]),
        ("F3", nba, f3n),
    ]
    box_cands = ["box_oreb_rate5", "box_lineup_shock", "box_player_stat_resid"]
    odds_cands = ["odds_move_abs", "odds_move_velocity"]
    pbp_cands = ["pbp_rim_share5", "pbp_shot_dist5"]
    for fold, tr, te in fold_sets:
        for feat in box_cands + odds_cands:
            ev, ts = feature_increment_test(fold, tr, te, feat, seed)
            if ev is not None:
                out[f"{fold}_{feat}"] = ev
                tests.extend(ts)
    # PBP chronological split within 2025-26 plus prior-season -> F3.
    f2n = nba[nba.season.eq("2025-26")].copy()
    if len(f2n):
        dates = np.sort(f2n.date.unique())
        cut = dates[int(len(dates) * 0.6)]
        tr_pb = f2n[f2n.date < cut]
        te_pb = f2n[f2n.date >= cut]
        for feat in pbp_cands:
            ev, ts = feature_increment_test("PB1_2025_26_chrono", tr_pb, te_pb, feat, seed + 300)
            if ev is not None:
                out[f"PB1_{feat}"] = ev
                tests.extend(ts)
            ev, ts = feature_increment_test("PB2_2025_26_to_F3", f2n, f3n, feat, seed + 400)
            if ev is not None:
                out[f"PB2_{feat}"] = ev
                tests.extend(ts)
    return out, tests


# ---------------------------------------------------------------------------
# H3: opportunity-residual arbitration model
# ---------------------------------------------------------------------------
def arb_design(train, test):
    base_feats = ["market_width", "line_z", "logit_p", "logit_sq", "line_abs"]
    opp_feats = ["box_player_stat_resid", "box_min_trend", "box_lineup_shock",
                 "box_player_min_drop", "box_oreb_rate5", "box_three_share5",
                 "box_pace5", "box_tov_rate5", "pbp_rim_share5", "pbp_shot_dist5",
                 "pbp_three_share5", "pbp_oreb_rate5", "odds_move_abs",
                 "odds_move_velocity", "odds_close_disp", "lead_min"]
    all_df = pd.concat([train, test], ignore_index=True)
    cols = []
    for c in base_feats + opp_feats:
        if c in all_df.columns:
            cols.append(c)
    Xraw = all_df[cols].astype(float).replace([np.inf, -np.inf], np.nan)
    med = Xraw.iloc[:len(train)].median().fillna(0.0)
    Xraw = Xraw.fillna(med)
    mu = Xraw.iloc[:len(train)].mean()
    sd = Xraw.iloc[:len(train)].std().replace(0, 1.0).fillna(1.0)
    Z = ((Xraw - mu) / sd).to_numpy(float)
    # Core model-vs-market disagreement and interactions with opportunity signals.
    def col(name, default=0.0):
        if name in all_df.columns:
            v = pd.to_numeric(all_df[name], errors="coerce").fillna(default).to_numpy(float)
            return v
        return np.full(len(all_df), default)
    pm = np.clip(all_df.p_market.to_numpy(float), EPS, 1 - EPS)
    pb = np.clip(pd.to_numeric(all_df.get("p_base"), errors="coerce").fillna(pd.Series(pm)).to_numpy(float), EPS, 1 - EPS)
    edge = logit_safe(pb) - logit_safe(pm)
    inter_cols = ["box_player_stat_resid", "box_lineup_shock", "pbp_rim_share5", "odds_move_abs", "market_width"]
    parts = [np.ones(len(all_df)), edge, np.abs(edge)]
    names = ["intercept", "edge", "abs_edge"]
    for c in inter_cols:
        v = col(c, 0.0)
        parts.append(edge * v)
        names.append(f"edge_x_{c}")
    X = np.column_stack(parts + [Z]).astype(float)
    names = names + cols
    return X[:len(train)], X[len(train):], names, edge[:len(train)], edge[len(train):]


def fit_arb(train, test, seed, fold):
    tr = train.copy()
    te = test.copy()
    tr["p_base"] = 0.5 * tr["ridge_pred"] + 0.5 * tr["param_pred"]
    te["p_base"] = 0.5 * te["ridge_pred"] + 0.5 * te["param_pred"]
    ls = fit_line_stats(tr)
    tr = add_engineered(tr, ls)
    te = add_engineered(te, ls)
    Xtr, Xte, names, edge_tr, edge_te = arb_design(tr, te)
    ytr = tr.y.to_numpy(float)
    off_tr = logit_safe(tr.p_market)
    off_te = logit_safe(te.p_market)
    _, pte, beta = fit_ridge_logit(Xtr, ytr, off_tr, Xte, off_te, lam=50.0)
    ptr = expit(off_tr + Xtr @ beta)
    ptr = np.clip(ptr, EPS, 1 - EPS)
    pte = np.clip(pte, EPS, 1 - EPS)
    diag = {
        "fold": fold, "n_train": int(len(tr)), "n_test": int(len(te)),
        "missed_chance_train": int(((edge_tr > 0) & (ytr == 0)).sum()),
        "unlucky_conversion_train": int(((edge_tr < 0) & (ytr == 1)).sum()),
        "coef_top": {names[j]: float(beta[j]) for j in np.argsort(-np.abs(beta))[:10]},
    }
    return ptr, pte, diag

# ---------------------------------------------------------------------------
# H4: two-sided fee-aware abstention
# ---------------------------------------------------------------------------
def make_two_sided_panel(df, p_model, p_market=None):
    x = df.copy()
    x["p_model"] = np.asarray(p_model, float)
    x["p_market"] = np.asarray(p_market if p_market is not None else x.p_market.to_numpy(float), float)
    x["yes_ask"] = pd.to_numeric(x.get("yes_ask"), errors="coerce")
    x["no_ask"] = pd.to_numeric(x.get("no_ask"), errors="coerce")
    x = x[(x.yes_ask > 0) & (x.yes_ask < 1) & (x.no_ask > 0) & (x.no_ask < 1) &
          np.isfinite(x.p_model) & np.isfinite(x.y)].copy()
    if "min" in x.columns:
        x = x[pd.to_numeric(x["min"], errors="coerce").fillna(1) >= 1].copy()
    if "spread_proxy" in x.columns:
        x = x[pd.to_numeric(x.spread_proxy, errors="coerce").fillna(0) <= 0.05 + 1e-9].copy()
    if "injury_status" in x.columns:
        inj = x.injury_status.astype(str).str.strip().str.lower()
        x = x[~inj.isin(["out", "dnp"])].copy()
    x["cost_yes"] = x.yes_ask + fee_ceil(x.yes_ask)
    x["cost_no"] = x.no_ask + fee_ceil(x.no_ask)
    x["ev_yes"] = x.p_model - x.cost_yes
    x["ev_no"] = (1.0 - x.p_model) - x.cost_no
    x["choose_yes"] = x.ev_yes >= x.ev_no
    x["ev_max"] = np.maximum(x.ev_yes, x.ev_no)
    x["ask_chosen"] = np.where(x.choose_yes, x.yes_ask, x.no_ask)
    x["cost_chosen"] = x.ask_chosen + fee_ceil(x.ask_chosen)
    x["hit_chosen"] = np.where(x.choose_yes, x.y, 1.0 - x.y)
    x["profit_chosen"] = x.hit_chosen - x.cost_chosen
    return x.reset_index(drop=True)


def policy_eval(x, mask, name, seed):
    m = np.asarray(mask, bool)
    d = x.loc[m].copy()
    if not len(d):
        return {"policy": name, "trades": 0, "games": 0, "et_dates": 0,
                "total_profit": 0.0, "total_stake": 0.0, "roi": None,
                "ci_gid": None, "ci_date": None, "p_gid": None, "p_date": None}
    profit = d.profit_chosen.to_numpy(float)
    cost = d.cost_chosen.to_numpy(float)
    bg = boot_roi_zero(profit, cost, d.gid.to_numpy(), seed + 1)
    bd = boot_roi_zero(profit, cost, d.date.to_numpy(), seed + 2)
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    return {"policy": name, "trades": int(len(d)), "games": int(d.gid.nunique()),
            "et_dates": int(d.date.nunique()), "total_profit": float(profit.sum()),
            "total_stake": float(cost.sum()), "roi": roi, "roi_post_fee": roi,
            "ci_gid": bg["ci"], "ci_date": bd["ci"], "p_gid": bg.get("p"), "p_date": bd.get("p")}


def fit_gate_model(train_panel, seed):
    x = train_panel.copy()
    feats = ["ev_yes", "ev_no", "ev_max", "p_model", "p_market", "yes_ask", "no_ask",
             "ask_chosen", "market_width", "lead_min"]
    feats = [f for f in feats if f in x.columns]
    X = x[feats].astype(float).replace([np.inf, -np.inf], np.nan)
    med = X.median().fillna(0.0)
    X = X.fillna(med)
    mu = X.mean()
    sd = X.std().replace(0, 1.0).fillna(1.0)
    Z = ((X - mu) / sd).to_numpy(float)
    Xd = np.column_stack([np.ones(len(x)), Z])
    y = (x.profit_chosen.to_numpy(float) > 0).astype(float)
    lam = 10.0
    def fun(beta):
        z = Xd @ beta
        loss = float(np.mean(np.logaddexp(0.0, z) - y * z))
        pen = 0.5 * lam * float(np.dot(beta[1:], beta[1:])) / max(len(y), 1)
        gz = (expit(z) - y) / max(len(y), 1)
        grad = Xd.T @ gz
        grad[1:] += lam * beta[1:] / max(len(y), 1)
        return loss + pen, grad
    r = minimize(fun, np.zeros(Xd.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 200})
    return {"feats": feats, "med": med, "mu": mu, "sd": sd, "beta": r.x}


def apply_gate_model(model, panel):
    x = panel.copy()
    feats = model["feats"]
    X = x[feats].astype(float).replace([np.inf, -np.inf], np.nan).fillna(model["med"])
    Z = ((X - model["mu"]) / model["sd"]).to_numpy(float)
    if not np.isfinite(Z).all():
        Z = np.nan_to_num(Z, nan=0.0, posinf=0.0, neginf=0.0)
    Xd = np.column_stack([np.ones(len(x)), Z])
    return expit(Xd @ model["beta"])


def tune_threshold_by_profit(panel, p_model_col="p_model"):
    grid = [-0.05, 0.0, 0.02, 0.05, 0.08, 0.10, 0.15]
    best_thr, best_profit = 0.0, -1e18
    for thr in grid:
        mask = panel.ev_max.to_numpy(float) >= thr
        profit = float(panel.loc[mask, "profit_chosen"].sum()) if mask.any() else 0.0
        if profit > best_profit + 1e-12:
            best_profit, best_thr = profit, thr
    return best_thr, best_profit


def tune_gate_threshold(model, panel):
    grid = [0.30, 0.40, 0.50, 0.60]
    prob = apply_gate_model(model, panel)
    best_thr, best_profit = 0.5, -1e18
    for thr in grid:
        mask = prob >= thr
        profit = float(panel.loc[mask, "profit_chosen"].sum()) if mask.any() else 0.0
        if profit > best_profit + 1e-12:
            best_profit, best_thr = profit, thr
    return best_thr, best_profit


# ---------------------------------------------------------------------------
# Verification helpers
# ---------------------------------------------------------------------------
def run_frozen_verification(f3_pred_df, best_model="PRIMARY"):
    tmp_preds = OUT / "_fbq764_tmp_preds.csv"
    tmp_eval = OUT / "_fbq764_tmp_eval.json"
    tmp_claim = OUT / "_fbq764_tmp_claim.json"
    cols = ["ticker", "gid", "date", "outcome", "p_market", "p_model"]
    f3_pred_df[cols].to_csv(tmp_preds, index=False)
    frozen = {"ran": False}
    blind = {"ran": False}
    try:
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(tmp_preds),
               "--study-id", "FBQ-764", "--variant-id", f"F3_ALL_{best_model}",
               "--family", "fbq764_regime_bma", "--status", "discard",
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


def maker_audit():
    out = {"maker_claim_made": False, "shadow_sim_path": str(SHADOW_SIM),
           "note": "diagnostic only; no maker-priced ROI/EDGE claim made"}
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("fbq764_mfs", MAKER_SIM)
        mfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_sim_rows"] = int(len(s))
        if "date" in s.columns:
            out["shadow_sim_et_dates"] = int(pd.Series(s["date"]).nunique())
        elif "slate_date" in s.columns:
            out["shadow_sim_et_dates"] = int(pd.Series(s["slate_date"]).nunique())
        out["maker_claim_allowed_15_dates"] = bool(out.get("shadow_sim_et_dates", 0) >= 15)
    except Exception as e:
        out["error"] = str(e)
    return out

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def tune_var_grid(preds, y, dates, shock_df, gamma, tau, grid):
    shock_cache = {}
    best = None
    for g in grid:
        mp = float(g.get("market_prior", 0.0))
        sa = float(g.get("reset_alpha", 0.0))
        thr = float(g.get("shock_thr", 0.4))
        sfr = float(g.get("shock_frac", 0.05))
        sb = None
        if sa > 0:
            key = (thr, sfr)
            if key not in shock_cache:
                shock_cache[key] = compute_date_shock(shock_df, thr, sfr)[0]
            sb = shock_cache[key]
        pp, _, _ = online_bma_var(preds, y, dates, gamma, tau, market_prior=mp,
                                  reset_alpha=sa, shock_by_date=sb)
        ll = logloss(y, pp)
        if best is None or ll < best[1]:
            best = (dict(g, gamma=gamma, tau=tau, logloss=ll), ll)
    return best[0]


def path_segments(preds_list, y_list, dates_list, params, shock_maps):
    preds = {k: np.concatenate([np.asarray(p[k], float) for p in preds_list]) for k in MODELS}
    y = np.concatenate([np.asarray(v, float) for v in y_list])
    dates = np.concatenate([np.asarray(v).astype(str) for v in dates_list])
    shock = {}
    for sm in shock_maps:
        shock.update(sm or {})
    pp, S, w = online_bma_var(
        preds, y, dates, params.get("gamma", 0.95), params.get("tau", 2.0),
        market_prior=params.get("market_prior", 0.0),
        reset_alpha=params.get("reset_alpha", 0.0), shock_by_date=shock,
        update_mode=params.get("update_mode", "settled_date"))
    out = []
    st = 0
    for v in y_list:
        n = len(v)
        out.append(pp[st:st + n])
        st += n
    return out, S, w


def shock_map_for(df, params):
    if float(params.get("reset_alpha", 0.0)) <= 0:
        return {}
    return compute_date_shock(df, float(params.get("shock_thr", 0.4)),
                              float(params.get("shock_frac", 0.05)))[0]


def build_hist_roi_panel(df, pred):
    mask = df.sport.eq("NBA").to_numpy()
    if not mask.any():
        return pd.DataFrame()
    x = df.loc[mask].reset_index(drop=True)
    p = np.asarray(pred, float)[mask]
    return make_two_sided_panel(x, p)


def main():
    log("loading historical panel + F3 and auditing coverage")
    hist_raw, hist_audit = load_historical()
    cov = audit_coverage()
    f3_raw, f3_audit = build_f3()
    log(f"hist rows={len(hist_raw)} F3 rows={len(f3_raw)} F3 dates={f3_audit['et_dates']}")

    log("building new candidate features (box, PBP, odds_hist)")
    box_team, box_pfeat, box_pfeat_nk, box_audit = build_box_features(hist_raw)
    pbp_feat, pbp_audit = parse_pbp_features()
    odds_feat, odds_audit = build_odds_features()
    hist = attach_features(hist_raw, box_team, box_pfeat, box_pfeat_nk, pbp_feat, odds_feat)
    f3 = attach_features(f3_raw, box_team, box_pfeat, box_pfeat_nk, pbp_feat, odds_feat)
    log(f"features attached: hist={len(hist)} F3={len(f3)}")

    # Fold panels.
    f1_train = hist[hist.season.eq("2023-24")].reset_index(drop=True)
    f1_test = hist[hist.season.eq("2024-25")].reset_index(drop=True)
    f2_train = hist[hist.season.isin(["2023-24", "2024-25"])].reset_index(drop=True)
    f2_test = hist[hist.season.eq("2025-26")].reset_index(drop=True)
    all_hist = hist.reset_index(drop=True)

    # Feature discovery.
    log("feature discovery (WF new candidates)")
    feat_res, feat_tests = run_feature_discovery(hist, f3, SEED)
    log(f"feature discovery tests={len(feat_tests)}")

    # Base models.
    log("fitting F1 base models")
    f1_tr_pred, f1_te_pred, f1_info = fit_base_models(f1_train, f1_test)
    log("fitting F2 base models")
    f2_tr_pred, f2_te_pred, f2_info = fit_base_models(f2_train, f2_test)
    log("fitting F3 zero-refit base models")
    tr3_pred, f3_pred, f3_info = fit_base_models(all_hist, f3)

    y1 = f1_test.y.to_numpy(float)
    y2 = f2_test.y.to_numpy(float)
    y3 = f3.y.to_numpy(float)
    d1 = f1_test.date.to_numpy()
    d2 = f2_test.date.to_numpy()
    d3 = f3.date.to_numpy()
    market1 = f1_te_pred["market"]
    market2 = f2_te_pred["market"]
    market3 = f3_pred["market"]

    # Parent BMA (FBQ-721 replication).
    gamma_grid = [0.8, 0.9, 0.95, 0.99]
    tau_grid = [0.5, 1.0, 2.0, 4.0]
    default_gamma, default_tau = 0.95, 2.0
    best_f2p, best_f2p_ll = (default_gamma, default_tau), np.inf
    for g in gamma_grid:
        for t in tau_grid:
            pp, _, _ = online_bma(f1_te_pred, y1, d1, g, t)
            ll = logloss(y1, pp)
            if ll < best_f2p_ll:
                best_f2p_ll, best_f2p = ll, (g, t)
    tune_dates12 = np.concatenate([d1, d2])
    tune_y12 = np.concatenate([y1, y2])
    tune_preds12 = {k: np.concatenate([f1_te_pred[k], f2_te_pred[k]]) for k in MODELS}
    best_f3p, best_f3p_ll = (default_gamma, default_tau), np.inf
    for g in gamma_grid:
        for t in tau_grid:
            pp, _, _ = online_bma(tune_preds12, tune_y12, tune_dates12, g, t)
            ll = logloss(tune_y12, pp)
            if ll < best_f3p_ll:
                best_f3p_ll, best_f3p = ll, (g, t)
    f1_parent, _, w1_parent = online_bma(f1_te_pred, y1, d1, default_gamma, default_tau)
    p12, _, _ = online_bma(tune_preds12, tune_y12, tune_dates12, best_f2p[0], best_f2p[1])
    f2_parent = p12[len(y1):]
    tune_dates123 = np.concatenate([d1, d2, d3])
    tune_y123 = np.concatenate([y1, y2, y3])
    tune_preds123 = {k: np.concatenate([f1_te_pred[k], f2_te_pred[k], f3_pred[k]]) for k in MODELS}
    p123, _, _ = online_bma(tune_preds123, tune_y123, tune_dates123, best_f3p[0], best_f3p[1])
    f3_parent = p123[len(y1) + len(y2):]

    # H1: strong persistent market prior + settled-date updates.
    log("H1 strong market-prior paths")
    mp_grid = [0.0, 0.25, 0.5, 1.0, 2.0, 4.0]
    h1_f1_params = {"gamma": default_gamma, "tau": default_tau, "market_prior": 1.0,
                    "reset_alpha": 0.0, "update_mode": "settled_date"}
    f1_h1, _, w1_h1 = online_bma_var(f1_te_pred, y1, d1, **{k: h1_f1_params[k] for k in ["gamma", "tau"]},
                                     market_prior=h1_f1_params["market_prior"], reset_alpha=0.0)
    h1_f2_params = tune_var_grid(f1_te_pred, y1, d1, f1_test, best_f2p[0], best_f2p[1],
                                 [{"market_prior": m} for m in mp_grid])
    seg, _, w12_h1 = path_segments([f1_te_pred, f2_te_pred], [y1, y2], [d1, d2], h1_f2_params,
                                   [None, None])
    f2_h1 = seg[1]
    h1_f3_params = tune_var_grid(tune_preds12, tune_y12, tune_dates12, pd.concat([f1_test, f2_test], ignore_index=True),
                                 best_f3p[0], best_f3p[1], [{"market_prior": m} for m in mp_grid])
    seg, _, w123_h1 = path_segments([f1_te_pred, f2_te_pred, f3_pred], [y1, y2, y3], [d1, d2, d3],
                                    h1_f3_params, [None, None, None])
    f3_h1 = seg[2]
    # Update-only-after-settled counterfactual (leg-by-leg update).
    f1_h1_leg, _, _ = online_bma_var(f1_te_pred, y1, d1, default_gamma, default_tau,
                                     market_prior=1.0, update_mode="leg")

    # H2: change-point reset after lineup shocks.
    log("H2 change-point reset paths")
    h2_f1_params = {"gamma": default_gamma, "tau": default_tau, "market_prior": 0.0,
                    "reset_alpha": 1.0, "shock_thr": 0.4, "shock_frac": 0.05}
    sb1 = shock_map_for(f1_test, h2_f1_params)
    f1_h2, _, w1_h2 = online_bma_var(f1_te_pred, y1, d1, default_gamma, default_tau,
                                     market_prior=0.0, reset_alpha=h2_f1_params["reset_alpha"],
                                     shock_by_date=sb1)
    h2_grid = [{"reset_alpha": a, "shock_thr": t, "shock_frac": 0.05}
               for a in [0.0, 0.5, 1.0] for t in [0.2, 0.4, 0.6]]
    h2_f2_params = tune_var_grid(f1_te_pred, y1, d1, f1_test, best_f2p[0], best_f2p[1], h2_grid)
    maps12 = [shock_map_for(f1_test, h2_f2_params), shock_map_for(f2_test, h2_f2_params)]
    seg, _, w12_h2 = path_segments([f1_te_pred, f2_te_pred], [y1, y2], [d1, d2], h2_f2_params, maps12)
    f2_h2 = seg[1]
    h2_f3_params = tune_var_grid(tune_preds12, tune_y12, tune_dates12,
                                 pd.concat([f1_test, f2_test], ignore_index=True),
                                 best_f3p[0], best_f3p[1], h2_grid)
    maps123 = [shock_map_for(f1_test, h2_f3_params), shock_map_for(f2_test, h2_f3_params),
               shock_map_for(f3, h2_f3_params)]
    seg, _, w123_h2 = path_segments([f1_te_pred, f2_te_pred, f3_pred], [y1, y2, y3], [d1, d2, d3],
                                    h2_f3_params, maps123)
    f3_h2 = seg[2]
    shock_stats = {"F1_default": compute_date_shock(f1_test, h2_f1_params["shock_thr"], h2_f1_params["shock_frac"])[1],
                   "F2_tuned": compute_date_shock(f2_test, h2_f2_params.get("shock_thr", 0.4), h2_f2_params.get("shock_frac", 0.05))[1],
                   "F3_tuned": compute_date_shock(f3, h2_f3_params.get("shock_thr", 0.4), h2_f3_params.get("shock_frac", 0.05))[1]}

    # Primary combined H1+H2.
    log("combined primary H1+H2 paths")
    prim_f1_params = {"gamma": default_gamma, "tau": default_tau, "market_prior": 1.0,
                      "reset_alpha": 1.0, "shock_thr": 0.4, "shock_frac": 0.05}
    sb1p = shock_map_for(f1_test, prim_f1_params)
    f1_prim, _, w1_prim = online_bma_var(f1_te_pred, y1, d1, default_gamma, default_tau,
                                         market_prior=1.0, reset_alpha=1.0, shock_by_date=sb1p)
    prim_grid = [{"market_prior": m, "reset_alpha": a, "shock_thr": t, "shock_frac": 0.05}
                 for m in [0.0, 0.5, 1.0, 2.0] for a in [0.0, 0.5, 1.0] for t in [0.2, 0.4, 0.6]]
    prim_f2_params = tune_var_grid(f1_te_pred, y1, d1, f1_test, best_f2p[0], best_f2p[1], prim_grid)
    maps12p = [shock_map_for(f1_test, prim_f2_params), shock_map_for(f2_test, prim_f2_params)]
    seg, _, w12_prim = path_segments([f1_te_pred, f2_te_pred], [y1, y2], [d1, d2], prim_f2_params, maps12p)
    f2_prim = seg[1]
    prim_f3_params = tune_var_grid(tune_preds12, tune_y12, tune_dates12,
                                   pd.concat([f1_test, f2_test], ignore_index=True),
                                   best_f3p[0], best_f3p[1], prim_grid)
    maps123p = [shock_map_for(f1_test, prim_f3_params), shock_map_for(f2_test, prim_f3_params),
                shock_map_for(f3, prim_f3_params)]
    seg, _, w123_prim = path_segments([f1_te_pred, f2_te_pred, f3_pred], [y1, y2, y3], [d1, d2, d3],
                                      prim_f3_params, maps123p)
    f3_prim = seg[2]

    # H3 arbitration on opportunity residuals.
    log("H3 opportunity-residual arbitration")
    def with_base_cols(df, ptr, pte):
        tr = df[0].copy(); te = df[1].copy()
        tr["ridge_pred"] = ptr["ridge"]; tr["param_pred"] = ptr["param"]
        te["ridge_pred"] = pte["ridge"]; te["param_pred"] = pte["param"]
        return tr, te
    a1_tr, a1_te = with_base_cols((f1_train, f1_test), f1_tr_pred, f1_te_pred)
    _, f1_h3, h3_diag1 = fit_arb(a1_tr, a1_te, SEED + 501, "F1")
    a2_tr, a2_te = with_base_cols((f2_train, f2_test), f2_tr_pred, f2_te_pred)
    _, f2_h3, h3_diag2 = fit_arb(a2_tr, a2_te, SEED + 502, "F2")
    a3_tr, a3_te = with_base_cols((all_hist, f3), tr3_pred, f3_pred)
    _, f3_h3, h3_diag3 = fit_arb(a3_tr, a3_te, SEED + 503, "F3")
    h3_info = {"F1": h3_diag1, "F2": h3_diag2, "F3": h3_diag3}

    # Metrics and formal tests.
    fold_objs = {
        "F1": {"test": f1_test, "y": y1, "preds": {"parent_bma": f1_parent, "h1": f1_h1,
               "h2": f1_h2, "primary": f1_prim, "h3": f1_h3, "h1_leg_update": f1_h1_leg,
               "market": market1}},
        "F2": {"test": f2_test, "y": y2, "preds": {"parent_bma": f2_parent, "h1": f2_h1,
               "h2": f2_h2, "primary": f2_prim, "h3": f2_h3, "market": market2}},
        "F3": {"test": f3, "y": y3, "preds": {"parent_bma": f3_parent, "h1": f3_h1,
               "h2": f3_h2, "primary": f3_prim, "h3": f3_h3, "market": market3}},
    }
    metrics = {}
    for fold, obj in fold_objs.items():
        mm = {}
        for name, p in obj["preds"].items():
            mm[name] = {"brier": brier(obj["y"], p), "logloss": logloss(obj["y"], p),
                        "ece10": ece10(obj["y"], p), "n": int(len(obj["y"]))}
        metrics[fold] = {"n": int(len(obj["y"])), "models": mm}

    tests = []
    tseed = SEED + 1000
    for fold, obj in fold_objs.items():
        y = obj["y"]; gid = obj["test"].gid.to_numpy(); date = obj["test"].date.to_numpy()
        for cand in ["parent_bma", "h1", "h2", "primary", "h3"]:
            for base in ["parent_bma", "market"]:
                if cand == base:
                    continue
                for metric in ["brier", "logloss"]:
                    tseed += 37
                    t = compare(y, obj["preds"][cand], obj["preds"][base], gid, date,
                                tseed, f"{fold}:{cand}_vs_{base}", fold, f"{cand}_vs_{base}", metric)
                    tests.append(t)
    all_tests = tests + feat_tests
    pvals = [t.get("p_raw") for t in all_tests]
    qs = bh_adjust(pvals)
    hps = holm_adjust(pvals)
    for t, qv, hpv in zip(all_tests, qs, hps):
        t["q_bh_global"] = qv
        t["p_holm_global"] = hpv

    def get_test(fold, cand, base, metric):
        return next((t for t in tests if t["fold"] == fold and t["key"] == f"{fold}:{cand}_vs_{base}"
                     and t["metric"] == metric), None)

    def metric_pass(cand):
        detail = []
        ok_all = True
        for fold in ["F1", "F2"]:
            for base in ["parent_bma", "market"]:
                ok = False
                for metric in ["brier", "logloss"]:
                    t = get_test(fold, cand, base, metric)
                    if t is not None and t["d"] < 0 and t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05:
                        ok = True
                detail.append({"fold": fold, "baseline": base, "pass": bool(ok)})
                ok_all = ok_all and ok
        return bool(ok_all), detail

    metric_gates = {c: metric_pass(c) for c in ["h1", "h2", "primary", "h3"]}

    # ROI panels and fee-adjusted taker ROI.
    log("ROI panels (real asks, exact ceil fees, spread<=0.05, DNP excluded)")
    f1_roi_panel = build_hist_roi_panel(f1_test, f1_prim)
    f2_roi_panel = build_hist_roi_panel(f2_test, f2_prim)
    f3_roi_panel = make_two_sided_panel(f3, f3_prim)
    f1_roi_parent_panel = build_hist_roi_panel(f1_test, f1_parent)
    f2_roi_parent_panel = build_hist_roi_panel(f2_test, f2_parent)
    f3_roi_parent_panel = make_two_sided_panel(f3, f3_parent)
    roi_f1 = trade_sim(f1_roi_panel, f1_roi_panel.p_model, edge_min=0.01) if len(f1_roi_panel) else {"trades": 0}
    roi_f2 = trade_sim(f2_roi_panel, f2_roi_panel.p_model, edge_min=0.01) if len(f2_roi_panel) else {"trades": 0}
    roi_f3 = trade_sim(f3_roi_panel, f3_roi_panel.p_model, edge_min=0.01) if len(f3_roi_panel) else {"trades": 0}
    roi_primary = {"F1": roi_f1, "F2": roi_f2, "F3": roi_f3}
    roi_parent = {
        "F1": trade_sim(f1_roi_parent_panel, f1_roi_parent_panel.p_model, 0.01) if len(f1_roi_parent_panel) else {"trades": 0},
        "F2": trade_sim(f2_roi_parent_panel, f2_roi_parent_panel.p_model, 0.01) if len(f2_roi_parent_panel) else {"trades": 0},
        "F3": trade_sim(f3_roi_parent_panel, f3_roi_parent_panel.p_model, 0.01) if len(f3_roi_parent_panel) else {"trades": 0},
    }

    def roi_pass(r):
        if r.get("trades", 0) < 50 or r.get("roi") is None:
            return False
        cg = r.get("ci_gid") or [None, None]; cd = r.get("ci_date") or [None, None]
        return bool(r["roi"] > 0 and cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0)
    roi_gate_pass = bool(all(roi_pass(roi_primary[f]) for f in ["F1", "F2", "F3"]))

    # H4 two-sided abstention.
    log("H4 two-sided fee-aware abstention")
    f1_nba_mask = f1_test.sport.eq("NBA").to_numpy()
    f2_nba_mask = f2_test.sport.eq("NBA").to_numpy()
    f1_train_panel = make_two_sided_panel(f1_train.loc[f1_train.sport.eq("NBA")].reset_index(drop=True),
                                          (0.5 * (f1_tr_pred["ridge"] + f1_tr_pred["param"]))[f1_train.sport.eq("NBA").to_numpy()])
    f2_train_panel = make_two_sided_panel(f2_train.loc[f2_train.sport.eq("NBA")].reset_index(drop=True),
                                          (0.5 * (f2_tr_pred["ridge"] + f2_tr_pred["param"]))[f2_train.sport.eq("NBA").to_numpy()])
    f3_nba_panel = f3_roi_panel[f3_roi_panel.sport.eq("NBA")].reset_index(drop=True)
    prior_panels = {"F1": None, "F2": f1_roi_panel,
                    "F3": pd.concat([f1_roi_panel, f2_roi_panel], ignore_index=True)}
    train_gate_panels = {"F1": f1_train_panel, "F2": f2_train_panel,
                         "F3": pd.concat([f1_roi_panel, f2_roi_panel], ignore_index=True)}
    gate_models = {f: fit_gate_model(train_gate_panels[f], SEED + 800 + i)
                   for i, f in enumerate(["F1", "F2", "F3"])}
    abst = {}
    for fold, panel in [("F1", f1_roi_panel), ("F2", f2_roi_panel), ("F3", f3_roi_panel)]:
        if not len(panel):
            abst[fold] = {"error": "empty_panel"}
            continue
        prior = prior_panels[fold]
        if prior is not None and len(prior):
            thr, _ = tune_threshold_by_profit(prior)
            gthr, _ = tune_gate_threshold(gate_models[fold], prior)
        else:
            thr, gthr = 0.0, 0.5
        prob_gate = apply_gate_model(gate_models[fold], panel)
        pol = {
            "always_yes": policy_eval(panel, np.ones(len(panel), dtype=bool), "always_yes", SEED + 810),
            "always_max_ev": policy_eval(panel, np.ones(len(panel), dtype=bool), "always_max_ev", SEED + 820),
            "abstain_thr": policy_eval(panel, panel.ev_max.to_numpy(float) >= thr, f"abstain_thr_{thr}", SEED + 830),
            "gate_logit": policy_eval(panel, prob_gate >= gthr, f"gate_logit_{gthr}", SEED + 840),
        }
        # Paired per-leg loss reduction vs always_max_ev.
        d_profit = np.where(panel.ev_max.to_numpy(float) >= thr, panel.profit_chosen.to_numpy(float), 0.0) - panel.profit_chosen.to_numpy(float)
        bg = boot_delta(d_profit, panel.gid.to_numpy(), SEED + 850)
        bd = boot_delta(d_profit, panel.date.to_numpy(), SEED + 860)
        abst[fold] = {
            "n": int(len(panel)), "threshold": float(thr), "gate_threshold": float(gthr),
            "policies": pol,
            "loss_reduction_vs_always_max_ev": {
                "mean_diff": float(np.mean(d_profit)), "total_diff": float(np.sum(d_profit)),
                "ci_gid": bg["ci"], "ci_date": bd["ci"], "p_gid": bg.get("p"), "p_date": bd.get("p")},
        }
    # F3 gate policy restricted to NBA rows (same sport as gate training).
    if len(f3_nba_panel):
        thr_nba, _ = tune_threshold_by_profit(pd.concat([f1_roi_panel, f2_roi_panel], ignore_index=True))
        gthr_nba, _ = tune_gate_threshold(gate_models["F3"], pd.concat([f1_roi_panel, f2_roi_panel], ignore_index=True))
        prob_nba = apply_gate_model(gate_models["F3"], f3_nba_panel)
        abst["F3_NBA"] = {
            "n": int(len(f3_nba_panel)), "threshold": float(thr_nba), "gate_threshold": float(gthr_nba),
            "policies": {
                "always_yes": policy_eval(f3_nba_panel, np.ones(len(f3_nba_panel), dtype=bool), "always_yes", SEED + 870),
                "always_max_ev": policy_eval(f3_nba_panel, np.ones(len(f3_nba_panel), dtype=bool), "always_max_ev", SEED + 880),
                "abstain_thr": policy_eval(f3_nba_panel, f3_nba_panel.ev_max.to_numpy(float) >= thr_nba, f"abstain_thr_{thr_nba}", SEED + 890),
                "gate_logit": policy_eval(f3_nba_panel, prob_nba >= gthr_nba, f"gate_logit_{gthr_nba}", SEED + 900),
            },
        }

    # Gates.
    any_metric_pass = any(metric_gates[c][0] for c in ["h1", "h2", "primary", "h3"])
    edge = bool(metric_gates["primary"][0] and roi_gate_pass)
    deployable_fix = bool(any_metric_pass and not edge)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    coverage_gate = bool(cov["coverage_gate_15_dates_23k_legs_global"] and f3_audit["et_dates"] >= 15 and f3_audit["rows"] >= 23000)
    gates = {
        "verdict": verdict, "EDGE": bool(edge), "DEPLOYABLE_FIX": bool(deployable_fix),
        "NO_EDGE": bool(verdict == "NO EDGE"), "coverage_gate": coverage_gate,
        "metric_gates": {c: {"pass": metric_gates[c][0], "detail": metric_gates[c][1]}
                         for c in ["h1", "h2", "primary", "h3"]},
        "roi_gate_pass": bool(roi_gate_pass),
        "roi_primary": roi_primary,
        "any_metric_pass": bool(any_metric_pass),
        "promotion_note": "EDGE requires primary to beat parent BMA and market on Brier or log-loss in F1 and F2 with global BH q<=0.05 AND fee-adjusted real-ask ROI>0 with game/date 95% CI lower>0 and >=50 bets; DEPLOYABLE FIX requires significant predictive improvement without profitable ROI claim.",
    }

    # Maker diagnostic (no claim).
    maker_diag = maker_audit()

    # Verification on F3 primary predictions.
    preds_out = []
    for fold, obj in fold_objs.items():
        te = obj["test"]
        pf = pd.DataFrame({
            "fold": fold, "ticker": te.ticker.to_numpy() if "ticker" in te.columns else te.gid.to_numpy(),
            "gid": te.gid.to_numpy(), "date": te.date.to_numpy(), "sport": te.sport.to_numpy(),
            "market": te.market.to_numpy(), "outcome": obj["y"],
            "p_market": obj["preds"]["market"], "p_model": obj["preds"]["primary"],
            "p_parent_bma": obj["preds"]["parent_bma"],
        })
        preds_out.append(pf)
    preds_out = pd.concat(preds_out, ignore_index=True)
    preds_out.to_csv(PRED_PATH, index=False)

    verification = {"frozen": {"ran": False}, "blind": {"ran": False}}
    if not SMOKE:
        log("running frozen_evaluator + blind_recompute on F3 primary")
        f3_verify = pd.DataFrame({"ticker": f3.ticker.to_numpy(), "gid": f3.gid.to_numpy(),
                                  "date": f3.date.to_numpy(), "outcome": f3.y.to_numpy(float),
                                  "p_market": f3.p_market.to_numpy(float),
                                  "p_model": np.asarray(f3_prim, float)})
        verification = run_frozen_verification(f3_verify, "PRIMARY")
        log(f"frozen ran={verification['frozen'].get('ran')} rc={verification['frozen'].get('returncode')} "
            f"blind ran={verification['blind'].get('ran')} rc={verification['blind'].get('returncode')}")

    result = {
        "study": "FBQ-764", "stem": STEM,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "gates": gates,
        "hist_audit": hist_audit, "f3_audit": f3_audit, "coverage": cov,
        "feature_audits": {"box": box_audit, "pbp": pbp_audit, "odds_hist": odds_audit},
        "feature_discovery": {"results": feat_res, "tests": feat_tests},
        "parent_bma": {
            "params": {"F1_default": {"gamma": default_gamma, "tau": default_tau},
                       "F2_tuned_on_F1": {"gamma": best_f2p[0], "tau": best_f2p[1]},
                       "F3_tuned_on_F1_F2": {"gamma": best_f3p[0], "tau": best_f3p[1]}},
            "weights": {"F1": weights_summary(w1_parent)},
        },
        "hypotheses": {
            "h1": {"desc": "persistent strong market prior + updates only after settled dates",
                   "params": {"F1_default": h1_f1_params, "F2_tuned_on_F1": h1_f2_params,
                              "F3_tuned_on_F1_F2": h1_f3_params},
                   "weights": {"F1": weights_summary(w1_h1)},
                   "leg_update_F1_brier": brier(y1, f1_h1_leg),
                   "leg_update_F1_logloss": logloss(y1, f1_h1_leg)},
            "h2": {"desc": "change-point reset after prior-game lineup shocks",
                   "params": {"F1_default": h2_f1_params, "F2_tuned_on_F1": h2_f2_params,
                              "F3_tuned_on_F1_F2": h2_f3_params},
                   "shock_stats": shock_stats,
                   "weights": {"F1": weights_summary(w1_h2)}},
            "primary": {"desc": "combined H1 strong market prior + H2 change-point reset",
                        "params": {"F1_default": prim_f1_params, "F2_tuned_on_F1": prim_f2_params,
                                   "F3_tuned_on_F1_F2": prim_f3_params},
                        "weights": {"F1": weights_summary(w1_prim)}},
            "h3": {"desc": "opportunity-residual arbitration model on model-vs-market edge",
                   "diagnostics": h3_info},
            "h4": {"desc": "two-sided fee-aware abstention", "results": abst},
        },
        "metrics": metrics, "tests": tests,
        "feature_tests": feat_tests,
        "roi": {"primary": roi_primary, "parent_bma": roi_parent,
                "roi_gate_pass": bool(roi_gate_pass),
                "note": "taker real asks, exact ceil(7*p*(1-p))/100 fee, spread<=0.05, DNP excluded; F1/F2 NBA two-sided, F3 all sports"},
        "maker_diagnostic": maker_diag,
        "verification": verification,
        "artifacts": {"script": str(SCRIPT_PATH), "json": str(JSON_PATH),
                      "report": str(MD_PATH), "preds": str(PRED_PATH)},
        "compliance": {
            "read_only_sqlite": True, "translated_main_fair_used": 0,
            "et_slate_date_joins": True, "nov_28_29_excluded": True,
            "maker_claim_made": False, "no_bets": True, "no_api": True,
            "no_secrets": True, "no_git_push": True,
            "compact_preds_kept": "final required per-row OOS predictions only; temp verification files deleted",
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
    L.append("# FBQ-764: Regime-aware online model averaging")
    L.append("")
    L.append(f"**Date:** 2026-12-26  |  **Verdict:** **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("## 1. Objective")
    L.append("Test four conditional hypotheses separately: H1 persistent strong market prior + updates only after settled games; "
             "H2 change-point weight reset after lineup shocks; H3 opportunity-residual arbitration between model and market; "
             "H4 two-sided fee-aware abstention. New PBP/box/DuckDB candidates are walk-forward tested with BH/Holm.")
    L.append("")
    L.append("## 2. Data & Guardrails")
    ha, fa, cov = r["hist_audit"], r["f3_audit"], r["coverage"]
    L.append(f"- Historical rows={ha['rows']:,}; seasons={ha['seasons']}; sports={ha['sports']}; date range={ha['date_range']}. "
             "NBA `fs_nba_base.parquet` real-vig `nv_over`; NHL/NCAAB `fs_parlay_legs.parquet` real-vig "
             "`book_contract`/`book_game_contract`. `translated_main_fair` used=0; Nov 28-29 excluded; "
             f"F1/F2 gid overlap={ha['f1_f2_gid_overlap']}.")
    L.append(f"- F3 rows={fa['rows']:,}, tickers={fa['tickers']:,}, games={fa['events']:,}, ET dates={fa['et_dates']} "
             f"({fa['date_min']}..{fa['date_max']}), paired YES/NO Kalshi quotes, spread<=0.05, exact ceil fees. "
             f"Global settled coverage={cov['settled_tickers_any_series']:,} tickers / {cov['settled_et_dates_any_series']} ET dates; "
             f"coverage gate={cov['coverage_gate_15_dates_23k_legs_global']}.")
    L.append(f"- Guardrails: ET slate_date from game_start_utc via America/New_York; odds_hist read-only URI "
             f"(`{cov['odds_hist_audit']}`); no translated_main_fair; no maker-ROI claim; no live/API/secrets/bets.")
    L.append(f"- Feature audits: box={r['feature_audits']['box']}; pbp={r['feature_audits']['pbp']}; odds_hist={r['feature_audits']['odds_hist']}.")
    L.append("")
    L.append("## 3. Core OOS Metrics")
    L.append("Clustered B=2000 bootstrap by gid and ET date; negative delta = model beats benchmark.")
    L.append("")
    L.append("| Fold | Model | Brier | LogLoss | ECE |")
    L.append("|---|---|---|---|---|")
    for fold in ["F1", "F2", "F3"]:
        mm = r["metrics"][fold]["models"]
        for name in ["parent_bma", "h1", "h1_leg_update", "h2", "primary", "h3", "market"]:
            if name in mm:
                L.append(f"| {fold} | {name} | {fmt(mm[name]['brier'])} | {fmt(mm[name]['logloss'])} | {fmt(mm[name]['ece10'])} |")
    L.append("")
    L.append("### Formal comparisons (global BH/Holm over all model + feature tests)")
    L.append("| Fold | Comparison | Metric | Delta | CI_gid | CI_date | p_raw | BH q | Holm p |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for t in r["tests"]:
        L.append(f"| {t['fold']} | {t['family']} | {t['metric']} | {fmt(t['d'])} | {fmt_ci(t['ci_gid'])} | "
                 f"{fmt_ci(t['ci_date'])} | {fmt(t['p_raw'],4)} | {fmt(t.get('q_bh_global'),4)} | {fmt(t.get('p_holm_global'),4)} |")
    L.append("")
    L.append("## 4. Hypotheses & Parameters")
    for key in ["h1", "h2", "primary"]:
        h = r["hypotheses"][key]
        L.append(f"- **{key}**: {h['desc']}; params={h['params']}; weights={h['weights']}.")
    L.append(f"- **h1 leg-update counterfactual**: F1 Brier={fmt(r['hypotheses']['h1']['leg_update_F1_brier'])} "
             f"LogLoss={fmt(r['hypotheses']['h1']['leg_update_F1_logloss'])} (vs settled-date H1).")
    L.append(f"- **h2 shock stats**: {r['hypotheses']['h2']['shock_stats']}.")
    L.append(f"- **h3 diagnostics**: {r['hypotheses']['h3']['diagnostics']}.")
    L.append("")
    L.append("## 5. Fee-adjusted Taker ROI (real asks, exact ceil fees, spread<=0.05, DNP excluded)")
    for fold in ["F1", "F2", "F3"]:
        rp = r["roi"]["primary"][fold]
        rb = r["roi"]["parent_bma"][fold]
        L.append(f"- {fold} primary: trades={rp.get('trades')}, ROI={fmt(rp.get('roi'))}, "
                 f"CI_gid={fmt_ci(rp.get('ci_gid'))}, CI_date={fmt_ci(rp.get('ci_date'))}, total_profit={fmt(rp.get('total_profit'))}; "
                 f"parent BMA: trades={rb.get('trades')}, ROI={fmt(rb.get('roi'))}.")
    L.append(f"- ROI gate pass={r['roi']['roi_gate_pass']}; note: {r['roi']['note']}.")
    L.append("")
    L.append("## 6. H4 Two-Sided Abstention")
    for fold, a in r["hypotheses"]["h4"]["results"].items():
        if "policies" not in a:
            L.append(f"- {fold}: {a}")
            continue
        pol = a["policies"]
        L.append(f"- {fold} (n={a['n']}, thr={a['threshold']}, gate_thr={a['gate_threshold']}): "
                 f"always_yes trades={pol['always_yes']['trades']} profit={fmt(pol['always_yes']['total_profit'],4)} ROI={fmt(pol['always_yes']['roi'])}; "
                 f"always_max_ev trades={pol['always_max_ev']['trades']} profit={fmt(pol['always_max_ev']['total_profit'],4)} ROI={fmt(pol['always_max_ev']['roi'])}; "
                 f"abstain trades={pol['abstain_thr']['trades']} profit={fmt(pol['abstain_thr']['total_profit'],4)} ROI={fmt(pol['abstain_thr']['roi'])}; "
                 f"gate trades={pol['gate_logit']['trades']} profit={fmt(pol['gate_logit']['total_profit'],4)} ROI={fmt(pol['gate_logit']['roi'])}.")
        if "loss_reduction_vs_always_max_ev" in a:
            lr = a["loss_reduction_vs_always_max_ev"]
            L.append(f"- {fold} abstention loss-reduction vs always_max_ev: total={fmt(lr.get('total_diff'),4)} "
                     f"CI_gid={fmt_ci(lr.get('ci_gid'))} CI_date={fmt_ci(lr.get('ci_date'))}.")
    L.append("")
    L.append("## 7. New Candidate Feature Discovery (strict WF OOS, global BH/Holm)")
    ft = r["feature_tests"]
    if ft:
        L.append("| Fold/Feature | Test | Coef | dBrier | p_Brier | dLogLoss | p_LL | BH q | Holm p |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        agg = {}
        for t in ft:
            k = (t["fold"], t["family"].replace("feat:", ""))
            d = agg.setdefault(k, {"brier": None, "logloss": None, "q": None, "hp": None})
            d[t["metric"]] = t
            d["q"] = t.get("q_bh_global")
            d["hp"] = t.get("p_holm_global")
        for (fold, feat), d in agg.items():
            tb = d.get("brier") or {}; tl = d.get("logloss") or {}
            ev = r["feature_discovery"]["results"].get(f"{fold}_{feat}") or r["feature_discovery"]["results"].get(fold) or {}
            L.append(f"| {fold}/{feat} |  | {fmt(ev.get('coefficient'),4)} | {fmt(tb.get('d'))} | {fmt(tb.get('p_raw'),4)} | "
                     f"{fmt(tl.get('d'))} | {fmt(tl.get('p_raw'),4)} | {fmt(d.get('q'),4)} | {fmt(d.get('hp'),4)} |")
    L.append(f"- Feature tests={len(ft)}; model tests={len(r['tests'])}; global BH<=0.05="
             f"{int(sum(1 for t in r['tests'] + ft if (t.get('q_bh_global') or 1) <= 0.05))}; "
             f"global Holm<=0.05={int(sum(1 for t in r['tests'] + ft if (t.get('p_holm_global') or 1) <= 0.05))}.")
    L.append("")
    L.append("## 8. Strongest Counterargument & Gate Verdict")
    L.append("- **Counterargument tested head-on:** a persistent market prior and change-point resets may only shrink predictions toward "
             "Kalshi mid (the market baseline), while arbitration/abstention may fit outcome noise or reduce the sample to lucky few; "
             "the gate therefore requires beating BOTH parent BMA and market on clustered OOS Brier/log-loss in F1 and F2 with global "
             "BH q<=0.05 AND positive real-ask fee-adjusted ROI with both clustered CI lower bounds >0 and >=50 bets, plus all new "
             "feature candidates BH/Holm corrected.")
    L.append(f"- **Gate result:** verdict={g['verdict']}, EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, "
             f"metric_gates={ {k: v['pass'] for k, v in g['metric_gates'].items()} }, roi_gate_pass={g['roi_gate_pass']}, coverage_gate={g['coverage_gate']}.")
    L.append(f"- **Limitations:** PBP summaries cover 2025-26 and 2026-27 (not 2023-24/24-25), so PBP candidates are tested on "
             "chronological 2025-26 and 2025-26->F3; odds_hist ends 2026-10-21 and cannot cover F3; H3 uses smooth ridge+param base "
             "predictions for training arbitration; H4 two-sided panels cover NBA F1/F2 and all-sport F3; F3 zero-refit base models.")
    L.append("")
    L.append("## 9. Verification & Artifacts")
    fv = r["verification"].get("frozen", {})
    br = r["verification"].get("blind", {})
    L.append(f"- `frozen_evaluator.py`: ran={fv.get('ran')}, rc={fv.get('returncode')}.")
    L.append(f"- `blind_recompute.py`: ran={br.get('ran')}, rc={br.get('returncode')}, parsed={json.dumps(br.get('parsed'))[:400] if br.get('parsed') else None}.")
    L.append(f"- Maker diagnostic: {r['maker_diagnostic']}.")
    L.append(f"- Artifacts: `{STEM}.py`, `.json`, `.md`, `_preds.csv`; temp verification files deleted; "
             "read-only SQLite URI only; no intermediate dumps retained; no live wiring/API/secrets/bets; no git commit/push.")
    with open(MD_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(r):
    marker = "<!-- FBQ-764 verified summary -->"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    except Exception:
        txt = ""
    if marker in txt:
        log("MASTER_FINDINGS already contains FBQ-764 marker; skip append")
        return
    g = r["gates"]
    m = r["metrics"]
    lines = [marker,
             "## FBQ-764 verified summary (2026-12-26) — Regime-aware online model averaging",
             f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); primary=Brier/LL F1={fmt(m['F1']['models']['primary']['brier'])}/{fmt(m['F1']['models']['primary']['logloss'])} "
             f"F2={fmt(m['F2']['models']['primary']['brier'])}/{fmt(m['F2']['models']['primary']['logloss'])} "
             f"F3={fmt(m['F3']['models']['primary']['brier'])}/{fmt(m['F3']['models']['primary']['logloss'])}; "
             f"parent F1={fmt(m['F1']['models']['parent_bma']['brier'])}/{fmt(m['F1']['models']['parent_bma']['logloss'])} "
             f"F2={fmt(m['F2']['models']['parent_bma']['brier'])}/{fmt(m['F2']['models']['parent_bma']['logloss'])}.",
             f"2. **Hypothesis gates:** metric_pass h1={g['metric_gates']['h1']['pass']} h2={g['metric_gates']['h2']['pass']} primary={g['metric_gates']['primary']['pass']} h3={g['metric_gates']['h3']['pass']}; "
             f"ROI gate={g['roi_gate_pass']} (F1 trades={g['roi_primary']['F1'].get('trades')} ROI={fmt(g['roi_primary']['F1'].get('roi'))}; F2 trades={g['roi_primary']['F2'].get('trades')} ROI={fmt(g['roi_primary']['F2'].get('roi'))}; "
             f"F3 trades={g['roi_primary']['F3'].get('trades')} ROI={fmt(g['roi_primary']['F3'].get('roi'))}); H4 abstention results in JSON.",
             f"3. **Data/guardrails:** hist rows={r['hist_audit']['rows']:,}; F3 rows={r['f3_audit']['rows']:,}, ET dates={r['f3_audit']['et_dates']}; "
             f"global settled {r['coverage']['settled_tickers_any_series']:,} tickers/{r['coverage']['settled_et_dates_any_series']} dates coverage={r['coverage']['coverage_gate_15_dates_23k_legs_global']}; "
             "translated_main_fair used=0; ET slate dates; Nov28-29 excluded; exact ceil fees; spread<=0.05; no maker claim.",
             f"4. **Features/multiplicity:** new candidates {FEATURE_CANDIDATES}; feature tests={len(r['feature_tests'])}; model tests={len(r['tests'])}; "
             f"global BH<=0.05={int(sum(1 for t in r['tests'] + r['feature_tests'] if (t.get('q_bh_global') or 1) <= 0.05))}; "
             f"F2/F3 params: primary F2={r['hypotheses']['primary']['params']['F2_tuned_on_F1']} F3={r['hypotheses']['primary']['params']['F3_tuned_on_F1_F2']}.",
             f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv`; frozen_evaluator ran={r['verification'].get('frozen',{}).get('ran')}; "
             "read-only SQLite URI only; temp verification dumps deleted; no live wiring/bets/APIs/secrets; no git commit/push.",
             ""]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("MASTER_FINDINGS.md appended")


if __name__ == "__main__":
    main()
