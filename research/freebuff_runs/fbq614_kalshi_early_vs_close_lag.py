#!/usr/bin/env python3
"""FBQ-614: Opening-vs-Closing Kalshi Pricing Lag Half-Life (T-12h/T-4h vs T-60m)
by Liquidity Tier; plus historical F1/F2 open-vs-close validation in odds_hist.db.

Research only. Read-only SQLite (URI mode=ro). No bets, no trading APIs, no live
wiring, no secrets, no git push. All outputs under research/freebuff_runs/.

CoS-064 guardrails:
  1. Zero translated_main_fair rows; F3 uses real Kalshi yes/no asks & mids.
     Historical validation uses real-vig odds_hist over/under prices only.
  2. ET slate_date from UTC game_start_utc via America/New_York; Nov 28-29 excluded;
     full 15+ ET-date quote_time_log + results.jsonl Dec-2026 F3 coverage gate.
  3. Any maker result uses maker_fill_simulator.py fill-conditional sim on
     fbq404_work/shadow_sim.parquet (10 ET dates < 15 => diagnostic only).
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import sqlite3
import subprocess
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-614"
STEM = "fbq614_kalshi_early_vs_close_lag"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq614_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = str(ROOT / "data/odds_hist.db")
SLQ037 = HERE / "slq037_pools.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

SEED = 6142026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
EDGE_MIN = 0.01
NOV_EXCL = ["2026-11-28", "2026-11-29"]
ET = ZoneInfo("America/New_York")
N_TRAIN_DATES = 7
F3_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
MARKETS = ["pts", "reb", "ast", "tpm"]
WINDOWS = [
    ("T12_6", 360.0, 720.0, 720.0),
    ("T6_2", 120.0, 360.0, 240.0),
    ("T2_30", 30.0, 120.0, 60.0),
    ("T30_0", 0.0, 30.0, 15.0),
]
WINDOW_NAMES = [w[0] for w in WINDOWS]
CLOSE_WINDOW = "T2_30"   # T-60m closing reference (study title)
PRIMARY_WINDOW = "T6_2"  # T-4h primary early entry
PRIMARY_MODEL = "MICRO_FULL"
TIERS = ["ALL", "spread:1c", "spread:2c", "spread:3-5c", "liq:TIGHT", "liq:MID", "liq:THIN"]
MODELS_MARKET = ["PROCESS_RAW", "FBQ399_PCAL", "PROCESS_CAL", "MICRO_FULL", "PROCESS_MICRO"]
MODELS_POOL = [
    "PROCESS_RAW", "FBQ399_PCAL", "PROCESS_CAL",
    "M_STALE", "M_XLINE", "M_SPREADW", "M_STEAM", "M_FLOW", "M_FREQ", "M_DEPTH",
    "MICRO_FULL", "PROCESS_MICRO",
]
MODEL_FEATS = {
    "PROCESS_CAL": ["model_logit_resid"],
    "M_STALE": ["log_stale"],
    "M_XLINE": ["xline_div_c"],
    "M_SPREADW": ["spread_widen_c"],
    "M_STEAM": ["steam_c"],
    "M_FLOW": ["flow_delta"],
    "M_FREQ": ["log_freq"],
    "M_DEPTH": ["log_depth"],
    "MICRO_FULL": ["log_stale", "spread_widen_c", "steam_c", "xline_div_c",
                   "flow_delta", "log_freq", "log_depth", "has_model"],
    "PROCESS_MICRO": ["log_stale", "spread_widen_c", "steam_c", "xline_div_c",
                      "flow_delta", "log_freq", "log_depth", "model_resid_c", "has_model"],
}
TESTS = []
_SEED_CTR = [0]
_LOG_LINES = []


def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    _LOG_LINES.append(line)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def norm_name(s):
    s = str(s).lower().replace(".", "").replace("-", " ").replace("'", "")
    s = re.sub(r"[^a-z ]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_team(x):
    return str(x).upper().strip()


def sigmoid(z):
    return expit(np.asarray(z, dtype=float))


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def maker_fee(price):
    return fee_ceil(price, MAKER)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    out = np.empty(m, dtype=float)
    out[order] = q_sorted
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    adj = np.minimum(1.0, ranked * (m - np.arange(m)))
    adj = np.maximum.accumulate(adj)
    out = np.empty(m, dtype=float)
    out[order] = adj
    return out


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
        if not math.isfinite(v):
            return None
        return v
    if isinstance(o, (np.ndarray,)):
        return sanitize(o.tolist())
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{xf:.{nd}f}"


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{100.0 * xf:.{nd}f}%"


def fmt_ci(ci, nd=4):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci, nd=2):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{pct(ci[0], nd)}, {pct(ci[1], nd)}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


# ------------------------------ clustered bootstrap -------------------------
def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _boot_idx(C, B, rng):
    return rng.integers(0, C, size=(B, C))


def _ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_m - br_k
    d_ll = ll_m - ll_k
    out = {
        "n": int(len(y)), "hit_rate": float(np.mean(y)),
        "mean_model": float(np.mean(pm)), "mean_market": float(np.mean(pk)),
        "brier_model": float(np.mean(br_m)), "brier_market": float(np.mean(br_k)),
        "d_brier": float(np.mean(d_br)), "logloss_model": float(np.mean(ll_m)),
        "logloss_market": float(np.mean(ll_k)), "d_ll": float(np.mean(d_ll)),
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            out[f"pw_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sums_br = np.bincount(codes, weights=d_br, minlength=C)
        sums_ll = np.bincount(codes, weights=d_ll, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = _boot_idx(C, B, rng)
        cb = cnts[idx].sum(axis=1)
        bb = sums_br[idx].sum(axis=1) / np.maximum(cb, 1)
        bl = sums_ll[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl >= 0.0) + 1.0) / (B + 1.0)),
        }
        out[f"pw_{tag}"] = {
            "d_brier": float((np.sum(bb <= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl <= 0.0) + 1.0) / (B + 1.0)),
        }
    out["p_cons"] = {}
    out["pw_cons"] = {}
    for met in ["d_brier", "d_ll"]:
        vals = [out[f"p_{tag}"][met] for tag in ["gid", "date"] if out[f"p_{tag}"][met] is not None]
        out["p_cons"][met] = float(max(vals)) if vals else None
        vals_w = [out[f"pw_{tag}"][met] for tag in ["gid", "date"] if out[f"pw_{tag}"][met] is not None]
        out["pw_cons"][met] = float(max(vals_w)) if vals_w else None
    return out


def boot_roi(profit, cost, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    out = {"n": int(len(profit)), "cost_sum": float(np.sum(cost)),
           "profit_sum": float(np.sum(profit)),
           "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = _boot_idx(C, B, rng)
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        rb = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals)) if vals else None
    return out


def boot_mean_ci(vals, gid, date, seed=0, B=B_BOOT):
    vals = np.asarray(vals, float)
    out = {"n": int(len(vals)), "mean": float(np.nanmean(vals)) if len(vals) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sm = np.bincount(codes, weights=np.where(np.isfinite(vals), vals, 0.0), minlength=C)
        ct = np.bincount(codes, weights=np.isfinite(vals).astype(float), minlength=C)
        rng = np.random.default_rng(seed + (53 if tag == "gid" else 59))
        idx = _boot_idx(C, B, rng)
        mb = sm[idx].sum(axis=1) / np.maximum(ct[idx].sum(axis=1), 1.0)
        out[f"ci_{tag}"] = _ci95(mb)
        out[f"p_le0_{tag}"] = float((np.sum(mb <= 0.0) + 1.0) / (B + 1.0))
    vals_le = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals_le)) if vals_le else None
    return out


class OffsetLogit:
    def __init__(self, C=1.0):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.w = None

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(w):
            z = offset + Xs @ w
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            grad = Xs.T @ (sigmoid(z) - y) + reg * w
            return loss, grad

        res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.w = np.asarray(res.x, float)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(sigmoid(offset + Xs @ self.w), 1e-4, 1.0 - 1e-4)


# ------------------------------ data loaders --------------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no"):
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res, counts


def load_slq037_f3():
    con = duckdb.connect()
    f3 = con.execute("""
        SELECT date, gid, player_key, market, side, line, ask, fair, p_cal, p_low, hit
        FROM read_parquet('{}')
        WHERE sport='NBA' AND season='2026-27-Dec' AND side='YES'
    """.format(str(SLQ037))).df()
    hist = con.execute("""
        SELECT sport, season, date, entity, market, side, line, ask, fair, hit
        FROM read_parquet('{}')
        WHERE sport IN ('NBA','NFL','NHL') AND side='YES'
          AND season <> '2026-27-Dec'
    """.format(str(SLQ037))).df()
    con.close()
    f3["date"] = f3["date"].astype(str).str[:10]
    f3["player_key"] = f3["player_key"].astype(str)
    f3 = f3.drop_duplicates(["date", "gid", "player_key", "market", "line"])
    hist["date"] = hist["date"].astype(str).str[:10]
    hist["nn"] = hist["entity"].map(norm_name)
    hist = hist.drop_duplicates(["sport", "date", "nn", "market", "line"])
    return f3, hist


def build_f3_snapshots(res_map):
    log("building F3 NBA real Kalshi pair-snapshot panel (DuckDB) ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    df_res = pd.DataFrame({"ticker": list(res_map.keys()),
                           "y": [res_map[k] for k in res_map.keys()]})
    con.register("res", df_res)
    q = """
    WITH raw AS (
      SELECT ticker, snapshot_id, snapshot_ts_utc, side, series, line, player, team,
             game_key, game_id, game_start_utc, minutes_to_tip, bid, ask,
             yes_bid_size, yes_ask_size, volume, open_interest, model_p, yes_p_raw
      FROM read_parquet('QUOTE_GLOB', union_by_name=True)
      WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
        AND side IN ('yes','no') AND pregame AND ask_valid AND minutes_to_tip > 0
    ),
    piv AS (
      SELECT ticker, snapshot_id,
        any_value(snapshot_ts_utc) ts, any_value(series) series, any_value(line) line,
        any_value(player) player, any_value(team) team, any_value(game_key) game_key,
        any_value(game_id) game_id, any_value(game_start_utc) game_start_utc,
        any_value(minutes_to_tip) mt,
        max(CASE WHEN side='yes' THEN bid END) yes_bid,
        max(CASE WHEN side='yes' THEN ask END) yes_ask,
        max(CASE WHEN side='yes' THEN yes_bid_size END) yes_bid_size,
        max(CASE WHEN side='yes' THEN yes_ask_size END) yes_ask_size,
        max(CASE WHEN side='no' THEN bid END) no_bid,
        max(CASE WHEN side='no' THEN ask END) no_ask,
        max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
        max(CASE WHEN side='yes' THEN yes_p_raw END) yes_p_raw,
        any_value(volume) volume, any_value(open_interest) oi
      FROM raw GROUP BY ticker, snapshot_id
    )
    SELECT p.*, r.y
    FROM piv p JOIN res r USING(ticker)
    WHERE p.yes_bid IS NOT NULL AND p.yes_ask IS NOT NULL
      AND p.no_bid IS NOT NULL AND p.no_ask IS NOT NULL
      AND p.yes_ask > p.yes_bid AND p.no_ask > p.no_bid
      AND (p.yes_ask - p.yes_bid) <= 0.0501 AND (p.no_ask - p.no_bid) <= 0.0501
      AND p.yes_ask < 1 AND p.no_ask < 1
    """.replace("QUOTE_GLOB", QUOTE_GLOB)
    d = con.execute(q).df()
    # Global coverage gate (all sports, all quote rows, ET date; Nov 28-29 excluded)
    cov = con.execute("""
        SELECT count(*) rows, count(distinct ticker) legs,
               count(distinct d) et_dates,
               count(distinct CASE WHEN d IN (DATE '2026-11-28', DATE '2026-11-29')
                              THEN d END) nov28_29_dates
        FROM (
            SELECT ticker, CAST(timezone('America/New_York',
                       CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) d
            FROM read_parquet('QUOTE_GLOB', union_by_name=True)
        ) z
    """.replace("QUOTE_GLOB", QUOTE_GLOB)).df().iloc[0].to_dict()
    con.close()
    d["ts"] = pd.to_datetime(d["ts"], utc=True)
    d["date"] = pd.to_datetime(d["game_start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    d["mt"] = pd.to_numeric(d["mt"], errors="coerce")
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "yes_bid_size", "yes_ask_size",
              "volume", "oi", "model_p_yes", "yes_p_raw", "y", "line"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[~d["date"].isin(NOV_EXCL)].copy()
    d = d[d["y"].isin([0.0, 1.0]) & d["date"].notna()].copy()
    d["ticker"] = d["ticker"].astype(str)
    d["gid"] = d["game_key"].astype(str)
    d["market"] = d["series"].map(SERIES_STAT)
    d["player_key"] = d["player"].map(norm_name)
    d = d.sort_values(["ticker", "ts"]).reset_index(drop=True)
    log(f"F3 pair snapshots={len(d):,}, tickers={d['ticker'].nunique():,}, "
        f"ET dates={d['date'].nunique()}, games={d['gid'].nunique()}")
    return d, cov


def add_microstructure(d):
    g = d.groupby("ticker", sort=False)
    d["mid"] = (d["yes_bid"] + d["yes_ask"]) / 2.0
    d["spread"] = d["yes_ask"] - d["yes_bid"]
    d["prev_ts"] = g["ts"].shift(1)
    d["prev_mid"] = g["mid"].shift(1)
    d["prev_bid"] = g["yes_bid"].shift(1)
    d["prev_ask"] = g["yes_ask"].shift(1)
    d["prev_vol"] = g["volume"].shift(1)
    d["prev_oi"] = g["oi"].shift(1)
    d["chg"] = (d["mid"].ne(d["prev_mid"]) | d["yes_bid"].ne(d["prev_bid"])
                | d["yes_ask"].ne(d["prev_ask"]))
    d["chg_ts"] = d["ts"].where(d["chg"])
    d["last_chg_ts"] = g["chg_ts"].ffill()
    d["mins_since_first"] = (d["ts"] - g["ts"].transform("first")).dt.total_seconds() / 60.0
    d["staleness_min"] = ((d["ts"] - d["last_chg_ts"]).dt.total_seconds() / 60.0).fillna(
        d["mins_since_first"])
    d["steam_1"] = d["mid"] - d["prev_mid"]
    d["steam_2"] = d["mid"] - g["mid"].shift(2)
    d["spread_widen"] = d["spread"] - g["spread"].transform(
        lambda x: x.shift(1).rolling(4, min_periods=1).min())
    d["depth"] = d["yes_bid_size"].fillna(0) + d["yes_ask_size"].fillna(0)
    d["log_depth"] = np.log1p(d["depth"])
    d["flow_delta"] = np.log1p(d["volume"].fillna(0)) - np.log1p(d["prev_vol"].fillna(0))
    d["oi_delta"] = np.log1p(d["oi"].fillna(0)) - np.log1p(d["prev_oi"].fillna(0))
    d["cum_changes"] = g["chg"].cumsum()
    d["hrs_since_first"] = d["mins_since_first"] / 60.0
    d["upd_freq"] = d["cum_changes"] / np.maximum(d["hrs_since_first"], 0.5)
    d["snap_rate"] = (g.cumcount() + 1) / np.maximum(d["hrs_since_first"], 0.5)
    key = ["snapshot_id", "game_key", "series", "player"]
    gm = d.groupby(key, sort=False)["mid"].transform("mean")
    cnt = d.groupby(key, sort=False)["mid"].transform("count")
    d["xline_div"] = np.where(cnt > 1, d["mid"] - gm, 0.0)
    d["xline_disp"] = d.groupby(key, sort=False)["mid"].transform("std").fillna(0.0)
    d["model_resid"] = d["model_p_yes"] - d["mid"]
    d["has_model"] = d["model_p_yes"].notna().astype(int)
    # model / micro feature transforms used by OffsetLogit
    d["log_stale"] = np.log1p(np.clip(d["staleness_min"], 0, None))
    d["spread_widen_c"] = np.clip(d["spread_widen"], -0.05, 0.05) * 100.0
    d["steam_c"] = np.clip(d["steam_2"], -0.20, 0.20) * 100.0
    d["xline_div_c"] = np.clip(d["xline_div"], -0.5, 0.5) * 100.0
    d["log_freq"] = np.log1p(np.clip(d["upd_freq"], 0, 20))
    p_m = np.clip(d["model_p_yes"].to_numpy(float), 1e-4, 1 - 1e-4)
    mid_c = np.clip(d["mid"].to_numpy(float), 1e-4, 1 - 1e-4)
    d["model_logit_resid"] = np.where(
        np.isfinite(p_m), logit(p_m) - logit(mid_c), np.nan)
    d["model_resid_c"] = np.where(
        np.isfinite(p_m), np.clip(p_m - mid_c, -0.5, 0.5) * 100.0, 0.0)
    return d


def prepare_f3_panel(d, slq_f3):
    log("building window representative panel (T-12h..6h, T-6h..2h, T-2h..30m, T-30m..0) ...")
    rows = []
    for name, lo, hi, target in WINDOWS:
        s = d[(d["mt"] >= lo) & (d["mt"] < hi)].copy()
        s["dd"] = (s["mt"] - target).abs()
        s = s.sort_values(["ticker", "dd", "ts"]).groupby("ticker").head(1).copy()
        s["window"] = name
        s["d50"] = (s["mid"] - 0.5).abs()
        mi = (s.sort_values(["date", "game_key", "series", "player", "d50", "line", "ticker"])
              .groupby(["date", "game_key", "series", "player"], sort=False).head(1).index)
        s["is_main"] = 0
        s.loc[mi, "is_main"] = 1
        rows.append(s)
    W = pd.concat(rows, ignore_index=True)
    # Closing reference: T-60m (T2_30 closest to 60); fallback last pre-tip snapshot.
    t60 = W[W["window"] == CLOSE_WINDOW][["ticker", "mt", "mid", "spread"]].rename(
        columns={"mt": "close_mt_t60", "mid": "mid_t60", "spread": "spread_t60"})
    last = (d.sort_values(["ticker", "mt"]).groupby("ticker").first().reset_index()
            [["ticker", "mt", "mid"]].rename(columns={"mt": "last_mt", "mid": "mid_last"}))
    close = last.merge(t60, on="ticker", how="left")
    close["mid_close"] = close["mid_t60"].where(close["mid_t60"].notna(), close["mid_last"])
    close["close_mt"] = close["close_mt_t60"].where(close["close_mt_t60"].notna(),
                                                    close["last_mt"])
    close["close_source"] = np.where(close["mid_t60"].notna(), "T60", "last_fallback")
    W = W.merge(close[["ticker", "mid_close", "close_mt", "close_source"]],
                on="ticker", how="left")
    # FBQ-399 F3 process probability p_cal (historical fit, no F3 outcome fitting)
    W["line"] = pd.to_numeric(W["line"], errors="coerce")
    sf = slq_f3[["date", "gid", "player_key", "market", "line", "p_cal", "p_low"]].copy()
    sf["line"] = pd.to_numeric(sf["line"], errors="coerce")
    n_before = len(W)
    W = W.merge(sf, on=["date", "gid", "player_key", "market", "line"], how="left")
    assert len(W) == n_before
    W["p_cal"] = pd.to_numeric(W["p_cal"], errors="coerce")
    W["p_low"] = pd.to_numeric(W["p_low"], errors="coerce")
    # chronological split: first 7 ET dates train, remaining strictly OOS
    all_dates = sorted(W["date"].unique().tolist())
    train_dates = all_dates[:N_TRAIN_DATES]
    oos_dates = all_dates[N_TRAIN_DATES:]
    if len(train_dates) < N_TRAIN_DATES or len(oos_dates) < 1:
        raise RuntimeError(f"insufficient dates: train={len(train_dates)} oos={len(oos_dates)}")
    assert max(train_dates) < min(oos_dates), "chronological split violation"
    # liquidity tiers (train-date median thresholds per window)
    W["spread_cent"] = np.rint(W["spread"] * 100.0).astype(int)
    W["spread_tier"] = np.where(W["spread_cent"] <= 1, "1c",
                          np.where(W["spread_cent"] == 2, "2c", "3-5c"))
    depth_thr, freq_thr = {}, {}
    for w in WINDOW_NAMES:
        tr = W[(W["window"] == w) & (W["date"].isin(train_dates))]
        depth_thr[w] = float(tr["log_depth"].median())
        freq_thr[w] = float(tr["log_freq"].median())
    W["depth_hi"] = (W["log_depth"] >= W["window"].map(depth_thr)).astype(int)
    W["freq_hi"] = (W["log_freq"] >= W["window"].map(freq_thr)).astype(int)
    W["liq_tier"] = np.where(
        (W["spread_tier"] == "1c") & (W["depth_hi"] == 1) & (W["freq_hi"] == 1), "TIGHT",
        np.where((W["spread_tier"] == "3-5c") |
                 ((W["depth_hi"] == 0) & (W["freq_hi"] == 0)), "THIN", "MID"))
    W["split"] = np.where(W["date"].isin(train_dates), "train", "oos")
    # audit
    cov = {
        "train_dates": train_dates, "oos_dates": oos_dates,
        "n_dates": len(all_dates),
        "n_rows_window": int(len(W)),
        "n_tickers": int(W["ticker"].nunique()),
        "by_window": {w: int((W["window"] == w).sum()) for w in WINDOW_NAMES},
        "split_rows": W.groupby(["window", "split"]).size().to_dict(),
        "model_p_cov_by_window": {w: float(W.loc[W["window"] == w, "has_model"].mean())
                                  for w in WINDOW_NAMES},
        "pcal_cov_by_window": {w: float(W.loc[W["window"] == w, "p_cal"].notna().mean())
                               for w in WINDOW_NAMES},
        "spread_tier_counts_oos": W[W["split"] == "oos"]["spread_tier"].value_counts().to_dict(),
        "liq_tier_counts_oos": W[W["split"] == "oos"]["liq_tier"].value_counts().to_dict(),
        "depth_thr_train": depth_thr, "freq_thr_train": freq_thr,
        "close_mt_median": float(W["close_mt"].median()),
        "close_source_T60_share": float((W["close_source"] == "T60").mean()),
        "translated_main_fair_rows_used": 0,
        "nov28_29_excluded": True,
        "dnp_scalar_excluded": True,
    }
    log(f"window panel rows={len(W):,}, dates={len(all_dates)} (train={len(train_dates)}, "
        f"OOS={len(oos_dates)}), tickers={W['ticker'].nunique():,}")
    return W, cov, train_dates, oos_dates


def tier_mask(df, tier):
    if tier == "ALL":
        return np.ones(len(df), dtype=bool)
    if tier.startswith("spread:"):
        return (df["spread_tier"] == tier.split(":", 1)[1]).to_numpy()
    if tier.startswith("liq:"):
        return (df["liq_tier"] == tier.split(":", 1)[1]).to_numpy()
    raise ValueError(tier)


def _logit(x):
    return logit(np.clip(np.asarray(x, float), 1e-4, 1.0 - 1e-4))


def fit_predict_scope(rs, scope, window):
    """Fit every model on train dates of this scope; predict all rows."""
    tr_mask = rs["split"].eq("train").to_numpy()
    n = len(rs)
    y = pd.to_numeric(rs["y"], errors="coerce").to_numpy(float)
    mid = np.clip(pd.to_numeric(rs["mid"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    offset = _logit(mid)
    preds = {}
    p_model = pd.to_numeric(rs["model_p_yes"], errors="coerce").to_numpy(float)
    preds["PROCESS_RAW"] = np.where(np.isfinite(p_model),
                                    np.clip(p_model, 1e-4, 1 - 1e-4), np.nan)
    p_cal = pd.to_numeric(rs["p_cal"], errors="coerce").to_numpy(float)
    preds["FBQ399_PCAL"] = np.where(np.isfinite(p_cal),
                                    np.clip(p_cal, 1e-4, 1 - 1e-4), np.nan)
    for model, feats in MODEL_FEATS.items():
        restrict = (model == "PROCESS_CAL")
        tr = rs.loc[tr_mask].copy()
        if restrict:
            tr = tr[tr["has_model"] == 1]
        if len(tr) < 50:
            preds[model] = np.full(n, np.nan)
            continue
        Xtr = tr[feats].to_numpy(float)
        # winsorize by train 1/99 pct, then OffsetLogit median-imputes missing
        qlo = np.nanpercentile(Xtr, 1.0, axis=0)
        qhi = np.nanpercentile(Xtr, 99.0, axis=0)
        Xtr = np.clip(Xtr, qlo[None, :], qhi[None, :])
        ytr = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
        ok_tr = np.isfinite(ytr)
        if ok_tr.sum() < 50:
            preds[model] = np.full(n, np.nan)
            continue
        mdl = OffsetLogit(C=1.0).fit(Xtr[ok_tr], ytr[ok_tr], offset[tr_mask][ok_tr] if not restrict
                                      else _logit(np.clip(tr.loc[ok_tr, "mid"].to_numpy(float), 1e-4, 1 - 1e-4)))
        Xall = rs[feats].to_numpy(float)
        Xall = np.clip(Xall, qlo[None, :], qhi[None, :])
        p_all = mdl.predict(Xall, offset)
        if restrict:
            hm = rs["has_model"].to_numpy() == 1
            p_all = np.where(hm, p_all, np.nan)
        preds[model] = p_all
    return preds


def build_trades_from_panel(sub, p_yes, edge_min=EDGE_MIN):
    if sub is None or len(sub) == 0:
        return None
    p = np.clip(np.asarray(p_yes, float), 1e-6, 1 - 1e-6)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return None
    sub = sub.loc[ok].reset_index(drop=True)
    p = p[ok]
    ya = pd.to_numeric(sub["yes_ask"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(sub["no_ask"], errors="coerce").to_numpy(float)
    yv = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    ey = p - ya - taker_fee(ya)
    en = (1.0 - p) - na - taker_fee(na)
    s_yes = ey >= en
    best = np.where(s_yes, ey, en)
    keep = np.isfinite(best) & (best > edge_min) & np.isfinite(yv)
    if keep.sum() == 0:
        return None
    tr = sub.loc[keep].copy()
    sy = s_yes[keep]
    tr["side"] = np.where(sy, "yes", "no")
    tr["price"] = np.where(sy, ya[keep], na[keep])
    tr["won"] = np.where(sy, yv[keep] > 0.5, yv[keep] < 0.5)
    tr["model_side_p"] = np.where(sy, p[keep], 1.0 - p[keep])
    tr["edge"] = np.where(sy, ey[keep], en[keep])
    mc = pd.to_numeric(tr["mid_close"], errors="coerce").to_numpy(float)
    tr["clv"] = np.where(sy, mc - tr["price"], (1.0 - mc) - tr["price"])
    tr = tr[(tr["price"] > 0) & (tr["price"] < 1)].reset_index(drop=True)
    return tr if len(tr) > 0 else None


def make_roi_record(label, tr, meta, seed):
    rec = dict(id=label, part="f3", kind="roi", family="f3_roi", **meta)
    if tr is None or len(tr) < MIN_CELL_N:
        rec.update(n=0 if tr is None else int(len(tr)), n_games=0, n_dates=0,
                   roi=None, price=None, ci_gid=[None, None], ci_date=[None, None],
                   p_value=1.0, status="skipped_n<30")
        return rec
    price = tr["price"].to_numpy(float)
    won = tr["won"].astype(bool).to_numpy()
    fee = taker_fee(price)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    res = boot_roi(profit, cost, tr["gid"].astype(str).to_numpy(),
                   tr["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    p_le = res.get("p_le0_cons")
    rec.update(
        n=int(len(tr)), n_games=int(tr["gid"].nunique()),
        n_dates=int(tr["date"].nunique()),
        hit_rate=float(won.mean()), avg_price=float(price.mean()),
        avg_clv=float(np.nanmean(tr["clv"].to_numpy(float))) if "clv" in tr else None,
        avg_edge=float(tr["edge"].mean()) if "edge" in tr else None,
        roi=roi, price=roi, ci_gid=res["ci_gid"], ci_date=res["ci_date"],
        p_value=float(p_le) if p_le is not None else 1.0,
        profit_sum=float(profit.sum()), cost_sum=float(cost.sum()),
        status="ok",
    )
    return rec


def evaluate_f3(W, train_dates, oos_dates):
    log("running F3 OOS early-vs-close scoring, ROI, CLV and decay tests ...")
    scores, roi_records, clv_records, decay_records = [], [], [], []
    primary_preds = None
    maker_arm_trades = {}
    for window in WINDOW_NAMES:
        t_w = time.time()
        dw = W[W["window"] == window].reset_index(drop=True)
        scope_results = {}
        for scope in ["POOLED"] + MARKETS:
            rs = dw if scope == "POOLED" else dw[dw["market"] == scope].reset_index(drop=True)
            preds = fit_predict_scope(rs, scope, window)
            scope_results[scope] = (rs, preds)
            models = MODELS_POOL if scope == "POOLED" else MODELS_MARKET
            oos_base = rs["split"].eq("oos").to_numpy()
            yv_all = pd.to_numeric(rs["y"], errors="coerce").to_numpy(float)
            mid_all = pd.to_numeric(rs["mid"], errors="coerce").to_numpy(float)
            clo_all = pd.to_numeric(rs["mid_close"], errors="coerce").to_numpy(float)
            close_ok = np.isfinite(clo_all)
            main_mask_all = rs["is_main"].to_numpy() == 1
            for model in models:
                p_all = preds[model]
                for pop in ["all_yes", "main_yes"]:
                    popmask = np.ones(len(rs), bool) if pop == "all_yes" else main_mask_all
                    m = (oos_base & popmask & np.isfinite(p_all) & np.isfinite(yv_all)
                         & np.isfinite(mid_all) & close_ok)
                    label = f"F3_SCORE|{window}|{scope}|{model}|{pop}"
                    rec = dict(id=label, part="f3", kind="score", family="f3_score",
                               window=window, market=scope, model=model, population=pop)
                    if (m.sum() < MIN_CELL_N or rs.loc[m, "gid"].nunique() < 2
                            or rs.loc[m, "date"].nunique() < 2):
                        rec.update(n=int(m.sum()), status="skipped_n<30_or_cluster")
                        scores.append(rec)
                        continue
                    yv_m = yv_all[m]
                    pm_m = p_all[m]
                    mid_m = mid_all[m]
                    clo_m = clo_all[m]
                    gid = rs.loc[m, "gid"].astype(str).to_numpy()
                    date = rs.loc[m, "date"].astype(str).to_numpy()
                    r_mid = boot_two_metrics(yv_m, pm_m, mid_m, gid, date,
                                             seed=next_seed(), B=B_BOOT)
                    r_clo = boot_two_metrics(yv_m, pm_m, clo_m, gid, date,
                                             seed=next_seed(), B=B_BOOT)
                    p_mid = max([r_mid["p_cons"]["d_brier"] or 1.0,
                                 r_mid["p_cons"]["d_ll"] or 1.0])
                    p_clo = max([r_clo["p_cons"]["d_brier"] or 1.0,
                                 r_clo["p_cons"]["d_ll"] or 1.0])
                    def _beats(r):
                        return bool(
                            r["d_brier"] < 0 and r["d_ll"] < 0 and
                            r["ci_gid"]["d_brier"][1] is not None and r["ci_gid"]["d_brier"][1] < 0 and
                            r["ci_date"]["d_brier"][1] is not None and r["ci_date"]["d_brier"][1] < 0 and
                            r["ci_gid"]["d_ll"][1] is not None and r["ci_gid"]["d_ll"][1] < 0 and
                            r["ci_date"]["d_ll"][1] is not None and r["ci_date"]["d_ll"][1] < 0)
                    rec.update(
                        n=int(m.sum()), n_games=int(rs.loc[m, "gid"].nunique()),
                        n_dates=int(rs.loc[m, "date"].nunique()),
                        brier_model=r_mid["brier_model"], brier_mid=r_mid["brier_market"],
                        ll_model=r_mid["logloss_model"], ll_mid=r_mid["logloss_market"],
                        d_brier_mid=r_mid["d_brier"], d_ll_mid=r_mid["d_ll"],
                        ci_gid_mid_brier=r_mid["ci_gid"]["d_brier"],
                        ci_date_mid_brier=r_mid["ci_date"]["d_brier"],
                        ci_gid_mid_ll=r_mid["ci_gid"]["d_ll"],
                        ci_date_mid_ll=r_mid["ci_date"]["d_ll"], p_mid=float(p_mid),
                        d_brier_close=r_clo["d_brier"], d_ll_close=r_clo["d_ll"],
                        ci_gid_close_brier=r_clo["ci_gid"]["d_brier"],
                        ci_date_close_brier=r_clo["ci_date"]["d_brier"],
                        ci_gid_close_ll=r_clo["ci_gid"]["d_ll"],
                        ci_date_close_ll=r_clo["ci_date"]["d_ll"], p_close=float(p_clo),
                        brier_close=r_clo["brier_market"], ll_close=r_clo["logloss_market"],
                        beats_mid=_beats(r_mid), beats_close=_beats(r_clo),
                        p_value=float(max(p_mid, p_clo)), status="ok",
                    )
                    scores.append(rec)
                    TESTS.append(rec)
            if scope == "POOLED" and window == PRIMARY_WINDOW:
                pdf = rs.copy()
                pdf["p_model"] = preds[PRIMARY_MODEL]
                pdf["p_market"] = pdf["yes_ask"]
                pdf["outcome"] = pdf["y"].astype(int)
                pdf["split_fold"] = "F3"
                primary_preds = pdf[pdf["split"] == "oos"].reset_index(drop=True)
        # ROI arms on OOS pooled rows
        rs, preds = scope_results["POOLED"]
        oos = rs["split"].eq("oos").to_numpy()
        base = rs.loc[oos].reset_index(drop=True)
        base_preds = {m: preds[m][oos] for m in MODELS_POOL}
        masks = {
            "all": np.ones(len(base), bool),
            "main_35_70": ((base["is_main"].to_numpy() == 1) &
                           base["yes_ask"].between(0.35, 0.70).to_numpy()),
        }
        for model in MODELS_POOL:
            pv = base_preds[model]
            for mask_name, mask in masks.items():
                sub = base.loc[mask].reset_index(drop=True)
                tr = build_trades_from_panel(sub, pv[mask], EDGE_MIN)
                label = f"F3_ROI|{window}|{model}|{mask_name}|edge01"
                rec = make_roi_record(label, tr, dict(window=window, market="POOLED",
                                      model=model, mask=mask_name, tier="ALL", policy="edge01"),
                                      next_seed())
                roi_records.append(rec)
                if rec["status"] == "ok":
                    TESTS.append(rec)
                if window == PRIMARY_WINDOW and model in ["PROCESS_CAL", "MICRO_FULL",
                                                          "PROCESS_MICRO", "FBQ399_PCAL"]:
                    maker_arm_trades[label] = tr
        # ROI by liquidity tier for primary models (main_35_70 mask)
        for model in ["PROCESS_CAL", "MICRO_FULL", "PROCESS_MICRO", "FBQ399_PCAL"]:
            pv = base_preds[model]
            for tier in TIERS[1:]:
                tm = tier_mask(base, tier) & masks["main_35_70"]
                sub = base.loc[tm].reset_index(drop=True)
                tr = build_trades_from_panel(sub, pv[tm], EDGE_MIN)
                label = f"F3_ROI_TIER|{window}|{model}|main_35_70|{tier}|edge01"
                rec = make_roi_record(label, tr, dict(window=window, market="POOLED",
                                      model=model, mask="main_35_70", tier=tier, policy="edge01"),
                                      next_seed())
                roi_records.append(rec)
                if rec["status"] == "ok":
                    TESTS.append(rec)
        # ROI sensitivity: zero-edge threshold for primary models
        for model in ["PROCESS_CAL", "MICRO_FULL", "PROCESS_MICRO", "FBQ399_PCAL"]:
            pv = base_preds[model]
            for mask_name, mask in masks.items():
                sub = base.loc[mask].reset_index(drop=True)
                tr = build_trades_from_panel(sub, pv[mask], 0.0)
                label = f"F3_ROI_SENS|{window}|{model}|{mask_name}|edge00"
                rec = make_roi_record(label, tr, dict(window=window, market="POOLED",
                                      model=model, mask=mask_name, tier="ALL", policy="edge00"),
                                      next_seed())
                roi_records.append(rec)
                if rec["status"] == "ok":
                    TESTS.append(rec)
        # CLV diagnostic by entry window and liquidity tier (ex-post, not tradable)
        for tier in TIERS:
            tm = tier_mask(base, tier)
            sub = base.loc[tm].reset_index(drop=True)
            ok = (sub["mid_close"].notna() & sub["yes_ask"].notna()
                  & sub["no_ask"].notna())
            sub = sub.loc[ok].reset_index(drop=True)
            if len(sub) < MIN_CELL_N:
                continue
            clv_yes = sub["mid_close"].to_numpy(float) - sub["yes_ask"].to_numpy(float)
            clv_no = (1.0 - sub["mid_close"].to_numpy(float)) - sub["no_ask"].to_numpy(float)
            clv_best = np.maximum(clv_yes, clv_no)
            bm = boot_mean_ci(clv_best, sub["gid"].astype(str),
                              sub["date"].astype(str), seed=next_seed(), B=B_BOOT)
            rec = dict(id=f"F3_CLV|{window}|{tier}", part="f3", kind="clv",
                       family="f3_clv", window=window, tier=tier,
                       n=int(len(sub)), n_games=int(sub["gid"].nunique()),
                       n_dates=int(sub["date"].nunique()),
                       clv_yes=float(np.mean(clv_yes)), clv_no=float(np.mean(clv_no)),
                       clv_best=float(np.mean(clv_best)),
                       ci_gid_best=bm["ci_gid"], ci_date_best=bm["ci_date"],
                       p_value=bm["p_le0_cons"], status="ok")
            clv_records.append(rec)
            TESTS.append(rec)
        log(f"  window {window} done in {time.time()-t_w:.1f}s")
    # Decay of Kalshi-mid Brier/LL from early windows to closing Kalshi mid (T-60m)
    for window in WINDOW_NAMES:
        dw = W[(W["window"] == window) & (W["split"] == "oos")].reset_index(drop=True)
        if len(dw) == 0:
            continue
        for tier in ["ALL", "spread:1c", "spread:2c", "spread:3-5c"]:
            tm = tier_mask(dw, tier)
            sub = dw.loc[tm].reset_index(drop=True)
            ok = (sub["y"].notna() & sub["mid"].notna() & sub["mid_close"].notna())
            sub = sub.loc[ok].reset_index(drop=True)
            if len(sub) < MIN_CELL_N:
                continue
            yv = sub["y"].to_numpy(float)
            mid = sub["mid"].to_numpy(float)
            clo = sub["mid_close"].to_numpy(float)
            gid = sub["gid"].astype(str).to_numpy()
            date = sub["date"].astype(str).to_numpy()
            r = boot_two_metrics(yv, mid, clo, gid, date, seed=next_seed(), B=B_BOOT)
            p_worse = max([r["pw_cons"]["d_brier"] or 1.0, r["pw_cons"]["d_ll"] or 1.0])
            rec = dict(id=f"F3_DECAY|{window}|{tier}", part="f3", kind="decay",
                       family="f3_decay", window=window, tier=tier,
                       n=int(len(sub)), n_games=int(sub["gid"].nunique()),
                       n_dates=int(sub["date"].nunique()),
                       brier_mid=r["brier_model"], brier_close=r["brier_market"],
                       ll_mid=r["logloss_model"], ll_close=r["logloss_market"],
                       d_brier=r["d_brier"], d_ll=r["d_ll"],
                       ci_gid_brier=r["ci_gid"]["d_brier"],
                       ci_date_brier=r["ci_date"]["d_brier"],
                       ci_gid_ll=r["ci_gid"]["d_ll"], ci_date_ll=r["ci_date"]["d_ll"],
                       p_value=float(p_worse), status="ok")
            decay_records.append(rec)
            TESTS.append(rec)
    return dict(scores=scores, roi=roi_records, clv=clv_records, decay=decay_records,
                primary_preds=primary_preds, maker_arm_trades=maker_arm_trades)


def compute_half_life(d, W, oos_dates):
    log("estimating Kalshi-mid pricing-lag half-life from all OOS snapshots ...")
    close = W[["ticker", "mid_close", "close_mt"]].drop_duplicates("ticker")
    dd = d[d["date"].isin(oos_dates)].merge(close[["ticker", "mid_close"]],
                                             on="ticker", how="inner")
    dd = dd[dd["mid_close"].notna()].copy()
    dd["abs_gap"] = (dd["mid"] - dd["mid_close"]).abs()
    dd["brier_gap"] = ((dd["mid"] - dd["y"]) ** 2
                        - (dd["mid_close"] - dd["y"]) ** 2)
    s = dd[(dd["mt"] > 60.0) & (dd["mt"] <= 720.0)].copy()
    bins = [60, 90, 120, 180, 240, 300, 360, 480, 600, 720]
    s["bin"] = pd.cut(s["mt"], bins=bins, right=True)
    tab = s.groupby("bin", observed=True).agg(
        n=("abs_gap", "size"), mean_mt=("mt", "mean"),
        abs_gap=("abs_gap", "mean"), brier_gap=("brier_gap", "mean"),
    ).reset_index()
    tab["bin_lo"] = tab["bin"].map(lambda x: float(x.left))
    tab["bin_hi"] = tab["bin"].map(lambda x: float(x.right))
    fits = {}
    for metric in ["abs_gap", "brier_gap"]:
        z = tab[(tab[metric] > 0) & tab["mean_mt"].notna()].copy()
        if len(z) >= 3:
            x = (z["mean_mt"].to_numpy(float) - 60.0) / 60.0
            yv = np.log(z[metric].to_numpy(float))
            slope, intercept = np.polyfit(x, yv, 1)
            yhat = intercept + slope * x
            ss_res = float(np.sum((yv - yhat) ** 2))
            ss_tot = float(np.sum((yv - yv.mean()) ** 2))
            r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else None
            hl = math.log(2.0) / slope if slope > 0 else None
            fits[metric] = dict(slope_per_hour=float(slope),
                                half_life_hours=hl, r2=r2, n_bins=int(len(z)))
        else:
            fits[metric] = dict(slope_per_hour=None, half_life_hours=None, r2=None,
                                n_bins=int(len(z)))
    # Two-point window-ratio check (W1 W2 vs T-60m close)
    piv = W[W["split"] == "oos"].pivot_table(index="ticker", columns="window",
                                               values="mid", aggfunc="first")
    mt_mean = W[W["split"] == "oos"].groupby("window")["mt"].mean().to_dict()
    close_mt = W[W["split"] == "oos"]["close_mt"].median()
    ratio_check = {}
    if {"T12_6", "T6_2"}.issubset(piv.columns):
        cm = close[["ticker", "mid_close"]].set_index("ticker")["mid_close"]
        z = piv.join(cm, how="inner").dropna(subset=["T12_6", "T6_2", "mid_close"])
        if len(z) >= MIN_CELL_N:
            m1 = float((z["T12_6"] - z["mid_close"]).abs().mean())
            m2 = float((z["T6_2"] - z["mid_close"]).abs().mean())
            dt_h = (float(mt_mean.get("T12_6", np.nan))
                    - float(mt_mean.get("T6_2", np.nan))) / 60.0
            hl2 = (dt_h * math.log(2.0) / math.log(m1 / m2)
                   if (m1 > 0 and m2 > 0 and m1 > m2 and dt_h > 0) else None)
            ratio_check = dict(n=int(len(z)), mae_T12_6=m1, mae_T6_2=m2,
                               dt_hours=dt_h, half_life_hours=hl2)
    tab_out = tab[['bin_lo', 'bin_hi', 'n', 'mean_mt', 'abs_gap', 'brier_gap']].to_dict("records")
    log(f"half-life fits: abs_gap={fmt(fits['abs_gap'].get('half_life_hours'),2)}h, "
        f"brier_gap={fmt(fits['brier_gap'].get('half_life_hours'),2)}h")
    return dict(table=tab_out, fits=fits, ratio_check=ratio_check,
                close_mt_median=float(close_mt) if np.isfinite(close_mt) else None)


def build_hist_validation(slq_hist):
    log("building historical F1/F2 open-vs-close validation from odds_hist.db (read-only) ...")
    con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    oh = pd.read_sql_query("""
        SELECT sport, event_id, commence_time, snapshot_ts, book, market, player,
               line, over_price, under_price
        FROM prop_lines
        WHERE sport IN ('basketball_nba','americanfootball_nfl','icehockey_nhl')
    """, con)
    con.close()
    oh["snap"] = pd.to_datetime(oh["snapshot_ts"], utc=True)
    oh["comm"] = pd.to_datetime(oh["commence_time"], utc=True)
    oh["mt"] = (oh["comm"] - oh["snap"]).dt.total_seconds() / 60.0
    oh = oh[(oh["mt"] >= 0)].copy()
    oh["date_et"] = oh["comm"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    oh = oh[~oh["date_et"].isin(NOV_EXCL)].copy()
    oh["nn"] = oh["player"].map(norm_name)
    oh["sp"] = oh["sport"].map({"basketball_nba": "NBA",
                                  "americanfootball_nfl": "NFL",
                                  "icehockey_nhl": "NHL"})
    oh["mkt"] = oh.apply(
        lambda r: {"player_points": "pts", "player_rebounds": "reb",
                   "player_assists": "ast", "player_threes": "tpm"}.get(r["market"], r["market"])
        if r["sp"] == "NBA" else r["market"], axis=1)
    xr = pd.to_numeric(oh["over_price"], errors="coerce").to_numpy(float)
    ur = pd.to_numeric(oh["under_price"], errors="coerce").to_numpy(float)
    do = np.where(xr > 0, 1.0 + xr / 100.0, 1.0 + 100.0 / np.abs(xr))
    du = np.where(ur > 0, 1.0 + ur / 100.0, 1.0 + 100.0 / np.abs(ur))
    oh["p_over"] = du / (do + du)
    oh["line"] = pd.to_numeric(oh["line"], errors="coerce")
    gkey = ["sp", "event_id", "book", "mkt", "nn"]
    agg = oh.groupby(gkey).agg(nts=("snapshot_ts", "nunique"), mt_min=("mt", "min"),
                               mt_max=("mt", "max")).reset_index()
    multi = agg[(agg["nts"] >= 2) & (agg["mt_max"] > 60.0) & (agg["mt_min"] <= 60.0)].copy()
    oh2 = oh.merge(multi[gkey + ["mt_max", "mt_min"]], on=gkey, how="inner")
    orows = oh2[np.isclose(oh2["mt"], oh2["mt_max"])].copy()
    crows = oh2[np.isclose(oh2["mt"], oh2["mt_min"])].copy()
    ckey = ["sp", "date_et", "event_id", "mkt", "nn", "line"]
    op = orows.groupby(ckey).agg(p_open=("p_over", "median"),
                                  disp_open=("p_over", "std"),
                                  nbo=("book", "nunique"),
                                  mt_open=("mt", "max")).reset_index()
    cl = crows.groupby(ckey).agg(p_close=("p_over", "median"),
                                  disp_close=("p_over", "std"),
                                  nbc=("book", "nunique"),
                                  mt_close=("mt", "min")).reset_index()
    same = op.merge(cl, on=ckey, how="inner")
    same["disp_open"] = same["disp_open"].fillna(0.0)
    same["disp_close"] = same["disp_close"].fillna(0.0)
    same["move_abs"] = (same["p_close"] - same["p_open"]).abs()
    # Main-line open vs close panel for line-movement + dispersion stats
    bkey = ["sp", "date_et", "event_id", "mkt", "nn"]
    op["d50"] = (op["p_open"] - 0.5).abs()
    cl["d50"] = (cl["p_close"] - 0.5).abs()
    opm = (op.sort_values(bkey + ["d50", "line"]).groupby(bkey, sort=False).head(1)
           .rename(columns={"line": "line_open"}).drop(columns=["d50"]))
    clm = (cl.sort_values(bkey + ["d50", "line"]).groupby(bkey, sort=False).head(1)
           .rename(columns={"line": "line_close"}).drop(columns=["d50"]))
    main = opm.merge(clm, on=bkey, how="inner")
    main["line_move"] = (main["line_close"] - main["line_open"]).abs()
    main["p_move_abs"] = (main["p_close"] - main["p_open"]).abs()
    main["season"] = np.where(main["date_et"] < "2024-07-01", "2023-24",
                        np.where(main["date_et"] < "2025-07-01", "2024-25", "2025-26"))
    # Join historical outcomes from slq037_pools (YES/over side)
    sh = slq_hist[["sport", "date", "nn", "market", "line", "hit"]].copy()
    sh["line"] = pd.to_numeric(sh["line"], errors="coerce")
    j = same.merge(sh, left_on=["sp", "date_et", "nn", "mkt", "line"],
                   right_on=["sport", "date", "nn", "market", "line"], how="inner")
    j["y"] = pd.to_numeric(j["hit"], errors="coerce")
    j = j[j["y"].isin([0.0, 1.0])].copy()
    j["season"] = np.where(j["date_et"] < "2024-07-01", "2023-24",
                     np.where(j["date_et"] < "2025-07-01", "2024-25", "2025-26"))
    # Movement stats by sport, season and open-book-count (thin/liquid)
    def _mov(z):
        return pd.Series({
            "n": len(z), "events": z["event_id"].nunique(),
            "line_move_rate": float((z["line_move"] > 0).mean()),
            "mean_abs_line_move": float(z["line_move"].mean()),
            "mean_abs_p_move": float(z["p_move_abs"].mean()),
            "median_abs_p_move": float(z["p_move_abs"].median()),
            "share_p_move_ge1c": float((z["p_move_abs"] >= 0.01).mean()),
            "share_p_move_ge15c": float((z["p_move_abs"] >= 0.015).mean()),
            "disp_open": float(z["disp_open"].mean()),
            "disp_close": float(z["disp_close"].mean()),
        })
    mov_by_sport = main.groupby("sp").apply(_mov).reset_index().to_dict("records")
    mov_by_season_sport = (main.groupby(["sp", "season"]).apply(_mov)
                           .reset_index().to_dict("records"))
    main["nbo_grp"] = pd.cut(main["nbo"], bins=[0, 2, 4, 20],
                              labels=["<=2", "3-4", "5+"])
    mov_by_books = (main.groupby("nbo_grp", observed=True).apply(_mov)
                    .reset_index().to_dict("records"))
    # Intermediate 3-snapshot movement capture (open ~mid ~close)
    tri = []
    g3 = agg[agg["nts"] == 3][["sp", "event_id", "book", "mkt", "nn"]].copy()
    if len(g3) > 0:
        oh3 = oh.merge(g3, on=["sp", "event_id", "book", "mkt", "nn"], how="inner")
        oh3 = oh3.sort_values(["sp", "event_id", "book", "mkt", "nn", "mt"])
        for key, z in oh3.groupby(["sp", "event_id", "book", "mkt", "nn"], sort=False):
            z = z.sort_values("mt")
            if len(z) < 3:
                continue
            p_cl = float(z.iloc[0]["p_over"])
            p_md = float(z.iloc[len(z) // 2]["p_over"])
            p_op = float(z.iloc[-1]["p_over"])
            mt_md = float(z.iloc[len(z) // 2]["mt"])
            mt_op = float(z.iloc[-1]["mt"])
            span = abs(p_cl - p_op)
            if span > 1e-6:
                tri.append(dict(mt_open=mt_op, mt_mid=mt_md,
                                frac_remaining_at_mid=abs(p_cl - p_md) / span,
                                capture_at_mid=1.0 - abs(p_cl - p_md) / span))
    tri_df = pd.DataFrame(tri)
    tri_summary = {}
    if len(tri_df) > 0:
        tri_summary = dict(n=int(len(tri_df)),
                           mt_open_median=float(tri_df["mt_open"].median()),
                           mt_mid_median=float(tri_df["mt_mid"].median()),
                           mean_capture_at_mid=float(tri_df["capture_at_mid"].mean()),
                           median_capture_at_mid=float(tri_df["capture_at_mid"].median()))
    # Formal F1/F2 open-vs-close tests vs B1_market_close (real-vig close)
    FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    hist_tests = []
    hist_models = []
    for fname, tr_seasons, te_season in FOLDS:
        tr = j[j["season"].isin(tr_seasons)].copy()
        te = j[j["season"] == te_season].copy()
        if len(te) < MIN_CELL_N:
            continue
        if len(tr) > 0:
            assert tr["date_et"].max() < te["date_et"].min(), "hist chronological violation"
        # Open-vs-close validation does not need training; evaluate F1/F2 test rows.
        groups = [("POOLED", te)] + [(sp, te[te["sp"] == sp]) for sp in ["NBA", "NFL", "NHL"]]
        for grp, t in groups:
            if len(t) < MIN_CELL_N:
                continue
            r = boot_two_metrics(t["y"].to_numpy(float), t["p_open"].to_numpy(float),
                                 t["p_close"].to_numpy(float), t["event_id"].astype(str).to_numpy(),
                                 t["date_et"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
            p_worse = max([r["pw_cons"]["d_brier"] or 1.0,
                           r["pw_cons"]["d_ll"] or 1.0])
            rec = dict(id=f"HIST_OPEN_VS_B1|{grp}|{fname}", part="hist", kind="validate",
                       family="hist_open_vs_close", fold=fname, sport=grp,
                       n=int(len(t)), n_games=int(t["event_id"].nunique()),
                       n_dates=int(t["date_et"].nunique()),
                       train_rows=int(len(tr)),
                       brier_open=r["brier_model"], brier_close=r["brier_market"],
                       ll_open=r["logloss_model"], ll_close=r["logloss_market"],
                       d_brier=r["d_brier"], d_ll=r["d_ll"],
                       ci_gid_brier=r["ci_gid"]["d_brier"],
                       ci_date_brier=r["ci_date"]["d_brier"],
                       ci_gid_ll=r["ci_gid"]["d_ll"], ci_date_ll=r["ci_date"]["d_ll"],
                       p_value=float(p_worse), status="ok")
            hist_tests.append(rec)
            TESTS.append(rec)
        # OPEN_CAL model requires early-open training rows; 2023-24 odds_hist has
        # only near-tip snapshots (no early open), so F1 model is skipped cleanly.
        if len(tr) < MIN_CELL_N:
            hist_models.append(dict(id=f"HIST_OPEN_CAL_VS_B1|POOLED|{fname}",
                                    part="hist", kind="model",
                                    family="hist_open_cal_vs_B1", fold=fname,
                                    sport="POOLED", n=int(len(te)), n_train=0,
                                    status="skipped_no_train_open_rows"))
            continue
        # OPEN_CAL model: recalibrate open real-vig line with open-time features
        def _hfeat(z):
            p_open = np.clip(z["p_open"].to_numpy(float), 1e-4, 1 - 1e-4)
            return np.column_stack([
                logit(p_open),
                z["disp_open"].to_numpy(float),
                np.log1p(z["nbo"].to_numpy(float)),
                np.log1p(np.clip(z["mt_open"].to_numpy(float), 0, None)),
            ])
        Xtr = _hfeat(tr)
        Xte = _hfeat(te)
        ytr = tr["y"].to_numpy(float)
        mdl = OffsetLogit(C=1.0).fit(Xtr, ytr, np.zeros(len(tr)))
        p_te = mdl.predict(Xte, np.zeros(len(te)))
        r = boot_two_metrics(te["y"].to_numpy(float), p_te,
                             te["p_close"].to_numpy(float),
                             te["event_id"].astype(str).to_numpy(),
                             te["date_et"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
        p_impr = max([r["p_cons"]["d_brier"] or 1.0, r["p_cons"]["d_ll"] or 1.0])
        rec = dict(id=f"HIST_OPEN_CAL_VS_B1|POOLED|{fname}", part="hist", kind="model",
                   family="hist_open_cal_vs_B1", fold=fname, sport="POOLED",
                   n=int(len(te)), n_train=int(len(tr)),
                   n_games=int(te["event_id"].nunique()),
                   n_dates=int(te["date_et"].nunique()),
                   brier_model=r["brier_model"], brier_close=r["brier_market"],
                   ll_model=r["logloss_model"], ll_close=r["logloss_market"],
                   d_brier=r["d_brier"], d_ll=r["d_ll"],
                   ci_gid_brier=r["ci_gid"]["d_brier"],
                   ci_date_brier=r["ci_date"]["d_brier"],
                   ci_gid_ll=r["ci_gid"]["d_ll"], ci_date_ll=r["ci_date"]["d_ll"],
                   beats_B1=bool(r["d_brier"] < 0 and r["d_ll"] < 0),
                   p_value=float(p_impr), status="ok")
        hist_models.append(rec)
        TESTS.append(rec)
    audit = {
        "odds_hist_rows_raw": int(len(oh)),
        "book_groups_multi_early_close": int(len(multi)),
        "same_line_open_close_keys": int(len(same)),
        "main_line_player_market_pairs": int(len(main)),
        "outcome_matched_rows": int(len(j)),
        "outcome_match_rate": float(len(j) / max(len(same), 1)),
        "by_sport_season_outcomes": j.groupby(["sp", "season"]).size().to_dict(),
        "by_sport_season_movement": {f"{r['sp']}|{r['season']}": r for r in mov_by_season_sport},
        "movement_by_sport": mov_by_sport,
        "movement_by_open_books": mov_by_books,
        "three_snapshot_capture": tri_summary,
        "translated_main_fair_rows_used": 0,
        "nov28_29_excluded": True,
        "sports": ["NBA", "NFL", "NHL"],
    }
    log(f"hist outcome rows={len(j):,}, same-line keys={len(same):,}, pairs={len(main):,}, "
        f"mean_abs_p_move={fmt(main['p_move_abs'].mean(),5)}, "
        f"line_move_rate={fmt((main['line_move'] > 0).mean(),4)}")
    return dict(hist_df=j, main_df=main, tests=hist_tests, models=hist_models, audit=audit)


def run_maker_sim(arm_trades, B=B_BOOT):
    log("=== maker fill-conditional sim (shadow_sim + maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0,
                    shadow_dates=[], diagnostic_only=True)
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0, shadow_dates=[])
    sh_nba = sh[(sh["sport"] == "NBA") &
                (sh["side"].astype(str).str.lower().isin(["yes", "no"]))].copy()
    sh_nba = sh_nba.drop_duplicates(["ticker", "side"])
    arms_out = []
    for label, tr in arm_trades.items():
        if tr is None or len(tr) < MIN_CELL_N:
            arms_out.append(dict(arm=label, n_trades=0 if tr is None else int(len(tr)),
                                 n_matched=0, status="skipped_n<30"))
            continue
        sm = sh_nba[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
                     "L_1c", "fill_1c", "ask"]].copy()
        sm["side"] = sm["side"].astype(str).str.lower()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                                "ask": "_sh_ask"})
        m = tr.copy()
        m["side"] = m["side"].astype(str).str.lower()
        m = m.merge(sm, on=["ticker", "side"], how="inner")
        n_match = int(len(m))
        rec = dict(arm=label, n_trades=int(len(tr)), n_matched=n_match,
                   cov=float(n_match / max(len(tr), 1)))
        arms_out.append(rec)
        if n_match < MIN_CELL_N:
            rec["status"] = "no_overlap"
            continue
        m["gid"] = m["_sh_gid"].astype(str)
        m["slate_date"] = m["_sh_sd"].astype(str)
        m["hit"] = m["won"].astype(float)
        m["ask"] = m["_sh_ask"].astype(float)
        m["model_p"] = m["model_side_p"].astype(float)
        rec["status"] = "ok"
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"),
                                       ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B, seed=next_seed(),
                               include_date=True)
            if st is None:
                continue
            pt = st["point"]
            rec[f"n_fill_{tag}"] = int(pt.get("n_fill", 0) or 0)
            rec[f"fill_rate_{tag}"] = pt.get("fill_rate")
            rec[f"y_fill_{tag}"] = pt.get("y_fill")
            rec[f"y_all_{tag}"] = pt.get("y_all")
            rec[f"adverse_vs_all_{tag}"] = pt.get("adverse_vs_all")
            rec[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            rec[f"ci_fill_{tag}_gid"] = st.get("ci_gid", {}).get("roi_fill_ceil")
            rec[f"ci_fill_{tag}_date"] = st.get("ci_date", {}).get("roi_fill_ceil")
    sdates = sorted(sh["slate_date"].astype(str).unique().tolist())
    log(f"  maker arms={len(arms_out)}, matched_ge30={sum(1 for a in arms_out if a.get('n_matched', 0) >= MIN_CELL_N)}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                shadow_nba_rows=int(len(sh_nba)),
                n_maker_arms_matched=sum(1 for a in arms_out
                                         if a.get("n_matched", 0) >= MIN_CELL_N),
                shadow_dates=sdates, diagnostic_only=bool(len(sdates) < 15),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. Shadow cache covers "
                      "10 ET dates (<15) -> diagnostic only, never sole basis for EDGE."))


def run_frozen_eval(primary_preds):
    log("=== frozen_evaluator + blind_recompute on primary OOS T-4h MICRO_FULL ===")
    fsum = dict(preds_rows=0, variant="F3_NBA_MICRO_FULL_T4h_oos",
                guidance=("OOS Dec-2026 NBA props at T-4h; p_model=MICRO_FULL; "
                          "p_market=real yes ask; p_close=T-60m mid; taker fee"))
    blind = None
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds.csv"
    outj = WORK / "tmp_eval.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        if primary_preds is None or len(primary_preds) < 20:
            fsum["error"] = "insufficient primary OOS rows"
            return fsum, blind
        pdf = primary_preds.copy()
        final = pd.DataFrame({
            "p_model": pd.to_numeric(pdf["p_model"], errors="coerce").astype(float),
            "p_market": pd.to_numeric(pdf["p_market"], errors="coerce").astype(float),
            "outcome": pd.to_numeric(pdf["outcome"], errors="coerce").astype(int),
            "date": pdf["date"].astype(str),
            "gid": pdf["gid"].astype(str),
            "ticker": pdf["ticker"].astype(str),
            "series": pdf["series"].astype(str),
            "market": pdf["market"].astype(str),
            "line": pd.to_numeric(pdf["line"], errors="coerce"),
            "window": pdf["window"].astype(str),
            "model": PRIMARY_MODEL,
            "mid_entry": pd.to_numeric(pdf["mid"], errors="coerce").astype(float),
            "p_close": pd.to_numeric(pdf["mid_close"], errors="coerce").astype(float),
            "yes_ask": pd.to_numeric(pdf["yes_ask"], errors="coerce").astype(float),
            "no_ask": pd.to_numeric(pdf["no_ask"], errors="coerce").astype(float),
            "is_main": pd.to_numeric(pdf["is_main"], errors="coerce").astype(int),
            "spread_tier": pdf["spread_tier"].astype(str),
            "liq_tier": pdf["liq_tier"].astype(str),
            "split": "F3",
        })
        final = final[np.isfinite(final["p_model"]) & np.isfinite(final["p_market"])
                      & final["outcome"].isin([0, 1])].reset_index(drop=True)
        final.to_parquet(OUT_PREDS, index=False)
        fsum["preds_rows"] = int(len(final))
        final.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq614_kalshi_early_vs_close_lag",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market",
                         "brier_skill_vs_market", "log_loss", "ece_10bin",
                         "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "20", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = (json.loads(br.stdout) if br.stdout.strip().startswith("{") else
                      {"result": "UNPARSED", "stdout": br.stdout[-800:],
                       "stderr": br.stderr[-400:], "code": br.returncode})
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq614_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind = bj
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, outj, cpath):
            try:
                pth.unlink()
            except Exception:
                pass
    log("  frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


def apply_multiplicity():
    pidx = [i for i, t in enumerate(TESTS) if t.get("p_value") is not None]
    pvals = np.array([TESTS[i]["p_value"] for i in pidx], dtype=float)
    if len(pvals):
        q = bh_adjust(pvals)
        h = holm_adjust(pvals)
        for i, qv, hv in zip(pidx, q, h):
            TESTS[i]["q_value"] = float(qv)
            TESTS[i]["holm_q"] = float(hv)
    return dict(
        n_formal_tests=int(len(TESTS)), n_pvalues=int(len(pvals)),
        bh_q_le_005=int(np.sum(q <= 0.05)) if len(pvals) else 0,
        holm_q_le_005=int(np.sum(h <= 0.05)) if len(pvals) else 0,
        min_p=float(np.min(pvals)) if len(pvals) else None,
        min_q=float(np.min(q)) if len(pvals) else None,
    )


def compute_gates(cov, f3_res, hist_res, maker, frozen_eval, blind):
    score_tests = [t for t in TESTS if t.get("family") == "f3_score" and t.get("status") == "ok"]
    roi_tests = [t for t in TESTS if t.get("family") == "f3_roi" and t.get("status") == "ok"]
    for t in score_tests:
        q = t.get("q_value", 1.0)
        t["pass_mid"] = bool(q <= 0.05 and t.get("beats_mid"))
        t["pass_close"] = bool(q <= 0.05 and t.get("beats_close"))
        t["pass_both_kalshi"] = bool(t["pass_mid"] and t["pass_close"])
    for t in roi_tests:
        cg = t.get("ci_gid") or [None, None]
        cd = t.get("ci_date") or [None, None]
        t["pass_roi"] = bool(t.get("q_value", 1.0) <= 0.05 and
                             (t.get("roi") is not None and t["roi"] > 0) and
                             cg[0] is not None and cg[0] > 0 and
                             cd[0] is not None and cd[0] > 0)
    hist_models = [t for t in TESTS if t.get("family") == "hist_open_cal_vs_B1"]
    for t in hist_models:
        cg1 = t.get("ci_gid_brier") or [None, None]
        cd1 = t.get("ci_date_brier") or [None, None]
        cg2 = t.get("ci_gid_ll") or [None, None]
        cd2 = t.get("ci_date_ll") or [None, None]
        t["pass_B1"] = bool(t.get("q_value", 1.0) <= 0.05 and
                             (t.get("d_brier") or 0) < 0 and (t.get("d_ll") or 0) < 0 and
                             all(c[1] is not None and c[1] < 0 for c in [cg1, cd1, cg2, cd2]))
    hist_open = [t for t in TESTS if t.get("family") == "hist_open_vs_close"]
    for t in hist_open:
        t["open_worse_sig"] = bool((t.get("q_value", 1.0) <= 0.05 and
                                     (t.get("d_brier") or 0) > 0 and
                                     (t.get("d_ll") or 0) > 0 and
                                     all((c[0] is not None and c[0] > 0) for c in
                                         [t.get("ci_gid_brier") or [None, None],
                                          t.get("ci_date_brier") or [None, None]])))
    n_pass_mid = sum(1 for t in score_tests if t["pass_mid"])
    n_pass_close = sum(1 for t in score_tests if t["pass_close"])
    n_pass_both = sum(1 for t in score_tests if t["pass_both_kalshi"])
    n_pass_roi = sum(1 for t in roi_tests if t["pass_roi"])
    hist_b1_pass = sum(1 for t in hist_models if t["pass_B1"])
    hist_open_worse = sum(1 for t in hist_open if t["open_worse_sig"])
    coverage_gate = bool(cov.get("et_dates", 0) >= 15 and cov.get("legs", 0) >= 23000)
    # F3 real-vig B1_market_close is not available locally (odds_hist ends pre-Dec-2026;
    # slq037 F3 prices are closing Kalshi, not real-vig book close).
    b1_f3_available = False
    strict_dual = bool(b1_f3_available and hist_b1_pass > 0 and
                       n_pass_both > 0 and n_pass_roi > 0)
    edge = bool(strict_dual)
    deployable = bool(strict_dual and (n_pass_both > 0))
    gates = dict(
        F3_coverage_gate=coverage_gate,
        hist_open_vs_B1_open_worse_sig_cells=int(hist_open_worse),
        hist_open_cal_beats_B1_cells=int(hist_b1_pass),
        F3_score_pass_mid=int(n_pass_mid),
        F3_score_pass_close=int(n_pass_close),
        F3_score_pass_both_kalshi=int(n_pass_both),
        F3_roi_pass_both_cluster=int(n_pass_roi),
        B1_market_close_F3_available=b1_f3_available,
        strict_dual_baseline_certified=strict_dual,
        kalshi_only_edge_signal=bool(n_pass_both > 0 and n_pass_roi > 0),
        kalshi_only_deployable_fix=bool(n_pass_mid > 0 or n_pass_close > 0),
        EDGE=edge, DEPLOYABLE_FIX=deployable,
        verdict="EDGE" if edge else "NO EDGE",
        maker_diagnostic_only=bool(maker.get("diagnostic_only", True)),
        frozen_eval_present=bool(frozen_eval.get("metrics")),
        blind_recompute_result=(blind or {}).get("result") if isinstance(blind, dict) else None,
    )
    return gates


def build_report(r):
    L = []
    g = r["gates"]
    L.append("# FBQ-614: Opening-vs-Closing Kalshi Pricing Lag Half-Life (T-12h/T-4h vs T-60m) by Liquidity Tier")
    L.append("")
    L.append(f"**Verdict: {r['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`). "
             f"Research only; read-only inputs; zero bets/API/secrets/live wiring. "
             f"seed={r['seed']}, B={r['B']} gid+ET-date clustered bootstrap, runtime={r['runtime_sec']:.1f}s.")
    L.append("")
    # 1 data
    cov, fcov, ha = r["f3_coverage"], r["f3_panel"], r["hist_validation"]["audit"]
    L.append("## 1. Data, fixed split & CoS-064 guardrails")
    L.append(f"- Global F3 quote_time_log Dec-2026 coverage: rows={cov.get('rows'):,}, unique legs={cov.get('legs'):,}, "
             f"ET dates={cov.get('et_dates')} (Nov 28-29 excluded; coverage gate={g['F3_coverage_gate']}); "
             f"results.jsonl counts={json.dumps(r['results_counts'])}.")
    L.append(f"- F3 featured NBA props window panel: tickers={fcov['n_tickers']:,}, rows={fcov['n_rows_window']:,}, "
             f"ET dates={fcov['n_dates']} (train first {N_TRAIN_DATES}={fcov['train_dates']}; "
             f"OOS={len(fcov['oos_dates'])} dates {fcov['oos_dates'][0]}..{fcov['oos_dates'][-1]}).")
    L.append(f"- Window rows={json.dumps(fcov['by_window'])}; model_p coverage={json.dumps({k: round(v,3) for k,v in fcov['model_p_cov_by_window'].items()})}; "
             f"FBQ399 p_cal coverage={json.dumps({k: round(v,3) for k,v in fcov['pcal_cov_by_window'].items()})}; "
             f"T60 close share={fmt(fcov['close_source_T60_share'],3)} (fallback last pre-tip snapshot).")
    L.append(f"- OOS liquidity tiers: spread={json.dumps(fcov['spread_tier_counts_oos'])}; composite={json.dumps(fcov['liq_tier_counts_oos'])}.")
    L.append(f"- Historical odds_hist real-vig panel: raw rows={ha['odds_hist_rows_raw']:,}; book-line groups with "
             f"early open (>T-60m) + close (<=T-60m)={ha['book_groups_multi_early_close']:,}; same-line open/close keys="
             f"{ha['same_line_open_close_keys']:,}; main-line player-market pairs={ha['main_line_player_market_pairs']:,}; "
             f"outcome-matched rows={ha['outcome_matched_rows']:,} ({pct(ha['outcome_match_rate'])}).")
    L.append(f"- Guardrails: translated_main_fair rows used=0; ET slate_date from UTC game_start_utc; Nov 28-29 excluded; "
             f"DNP/scalar/void results excluded; real Kalshi yes/no asks & mids only; exact ceil taker fee 0.07; spread<=0.05.")
    L.append("")
    # 2 decay / half-life
    hl = r["half_life"]
    L.append("## 2. Kalshi-mid Brier/LogLoss decay from open to T-60m and pricing-lag half-life")
    dec = [t for t in r["tests"] if t.get("family") == "f3_decay" and t.get("status") == "ok"]
    rows = []
    for t in dec:
        rows.append([t["window"], t["tier"], t["n"], fmt(t["brier_mid"], 5), fmt(t["brier_close"], 5),
                     fmt(t["ll_mid"], 5), fmt(t["ll_close"], 5), fmt(t["d_brier"], 5),
                     fmt(t["d_ll"], 5), fmt_ci(t["ci_gid_brier"], 5), fmt(t["q_value"], 4)])
    L.append(md_table(["window", "tier", "n", "Brier(mid)", "Brier(T60)", "LL(mid)", "LL(T60)",
                       "dBrier(mid-T60)", "dLL", "CI_gid_dBrier", "q_BH"], rows))
    fits = hl.get("fits", {})
    L.append("")
    L.append("- Half-life exponential fit (OOS snapshots, mt in (60,720] min, gap vs T-60m mid): "
             f"MAE_mid={fmt(fits.get('abs_gap',{}).get('half_life_hours'),2)}h "
             f"(slope={fmt(fits.get('abs_gap',{}).get('slope_per_hour'),4)}/h, R2={fmt(fits.get('abs_gap',{}).get('r2'),3)}); "
             f"Brier_gap={fmt(fits.get('brier_gap',{}).get('half_life_hours'),2)}h "
             f"(slope={fmt(fits.get('brier_gap',{}).get('slope_per_hour'),4)}/h, R2={fmt(fits.get('brier_gap',{}).get('r2'),3)}).")
    rc = hl.get("ratio_check", {})
    L.append(f"- Two-point window ratio check (T-12h..6h vs T-4h MAE vs T-60m): n={rc.get('n')}, "
             f"MAE_W1={fmt(rc.get('mae_T12_6'),5)}, MAE_W2={fmt(rc.get('mae_T6_2'),5)}, "
             f"dt={fmt(rc.get('dt_hours'),2)}h -> half_life={fmt(rc.get('half_life_hours'),2)}h.")
    L.append("")
    # 3 CLV
    L.append("## 3. CLV diagnostic by entry window & liquidity tier (OOS; ex-post, not tradable)")
    clv = [t for t in r["tests"] if t.get("family") == "f3_clv" and t.get("status") == "ok"]
    rows = []
    for t in clv:
        rows.append([t["window"], t["tier"], t["n"], fmt(100*t["clv_yes"], 2), fmt(100*t["clv_no"], 2),
                     fmt(100*t["clv_best"], 2), fmt_ci([c*100 if c is not None else None for c in t["ci_gid_best"]], 2),
                     fmt_ci([c*100 if c is not None else None for c in t["ci_date_best"]], 2),
                     fmt(t["q_value"], 4)])
    L.append(md_table(["window", "tier", "n", "CLV_yes(c)", "CLV_no(c)", "CLV_best(c)", "CI_gid(c)", "CI_date(c)", "q_BH"], rows))
    L.append("")
    # 4 F3 signals
    L.append("## 4. F3 OOS early-entry signals vs contemporaneous Kalshi mid AND closing Kalshi mid (T-60m)")
    L.append(f"- Formal tests={r['multiplicity']['n_formal_tests']}, p-values={r['multiplicity']['n_pvalues']}, "
             f"BH q<=0.05={r['multiplicity']['bh_q_le_005']}, Holm q<=0.05={r['multiplicity']['holm_q_le_005']}, "
             f"min_p={fmt(r['multiplicity']['min_p'],5)}, min_q={fmt(r['multiplicity']['min_q'],4)}.")
    st = [t for t in r["tests"] if t.get("family") == "f3_score" and t.get("status") == "ok"]
    st_sorted = sorted(st, key=lambda t: (t.get("q_value", 1), t.get("p_value", 1)))[:12]
    rows = []
    for t in st_sorted:
        rows.append([t["window"], t["market"], t["model"], t["population"], t["n"],
                     fmt(t["d_brier_mid"], 5), fmt(t["d_ll_mid"], 5),
                     fmt(t["d_brier_close"], 5), fmt(t["d_ll_close"], 5),
                     fmt(t.get("q_value"), 4), str(t.get("pass_both_kalshi", False))])
    L.append("Top F3 score cells by BH q:")
    L.append(md_table(["window", "market", "model", "pop", "n", "dBrier_mid", "dLL_mid", "dBrier_close",
                       "dLL_close", "q_BH", "pass_both_mid+close"], rows))
    L.append(f"- Score pass counts (q<=0.05 & both metrics CI<0): vs mid={g['F3_score_pass_mid']}, "
             f"vs close(Kalshi mid)={g['F3_score_pass_close']}, vs BOTH Kalshi mid+close={g['F3_score_pass_both_kalshi']}.")
    L.append("- Structural baseline limit: real-vig B1_market_close is unavailable for Dec-2026 F3 "
             f"(odds_hist ends pre-Dec-2026; slq037 F3 prices are closing Kalshi, not book close) -> B1_F3_available=False; "
             f"strict dual-baseline EDGE cannot be certified.")
    L.append("")
    # 5 ROI + maker
    L.append("## 5. F3 real-ask taker ROI (OOS, exact ceil fee) & maker fill-conditional diagnostic")
    ro = [t for t in r["tests"] if t.get("family") == "f3_roi" and t.get("status") == "ok"]
    ro_sorted = sorted(ro, key=lambda t: (t.get("q_value", 1), t.get("p_value", 1)))[:12]
    rows = []
    for t in ro_sorted:
        rows.append([t["id"].replace("|", " / "), t["n"], t["n_games"], t["n_dates"], pct(t.get("hit_rate")),
                     pct(t.get("roi")), pct_ci(t.get("ci_gid")), pct_ci(t.get("ci_date")),
                     fmt(t.get("avg_clv") and 100*t.get("avg_clv"), 2), fmt(t.get("q_value"), 4),
                     str(t.get("pass_roi", False))])
    L.append("Top F3 real-ask taker ROI arms by BH q:")
    L.append(md_table(["arm", "n", "games", "dates", "hit", "ROI_post_fee", "CI_gid", "CI_date",
                       "CLV(c)", "q_BH", "pass_roi"], rows))
    L.append(f"- ROI pass count (q<=0.05, ROI>0, both gid+date 95% CI>0)={g['F3_roi_pass_both_cluster']}.")
    # tier ROI primary model
    tier_rows = []
    for t in sorted([x for x in ro if x.get("family") == "f3_roi"
                     and x.get("id", "").startswith("F3_ROI_TIER")
                     and x.get("model") in [PRIMARY_MODEL, "PROCESS_MICRO"]],
                    key=lambda x: (x.get("model", ""), x["window"], x.get("tier", ""))):
        tier_rows.append([t.get("model"), t["window"], t["tier"], t["n"], pct(t.get("roi")),
                          pct_ci(t.get("ci_gid")), pct_ci(t.get("ci_date")), fmt(t.get("q_value"), 4)])
    if tier_rows:
        L.append("Primary/process model ROI by liquidity tier (main_35_70, edge01):")
        L.append(md_table(["model", "window", "tier", "n", "ROI_post_fee", "CI_gid", "CI_date", "q_BH"], tier_rows))
    mk = r["maker"]
    L.append(f"- Maker fill-conditional diagnostic: shadow_sim rows={mk.get('shadow_cache_rows')}, NBA rows={mk.get('shadow_nba_rows')}, "
             f"dates={len(mk.get('shadow_dates', []))} (<15 => diagnostic_only={mk.get('diagnostic_only')}); "
             f"arms matched>=30={mk.get('n_maker_arms_matched')}.")
    mrows = []
    for a in mk.get("arms", []):
        if a.get("status") == "ok":
            mrows.append([a["arm"].replace("|", " / "), a["n_trades"], a["n_matched"],
                          fmt(a.get("fill_rate_bid"), 3), fmt(a.get("y_fill_bid"), 3),
                          fmt(a.get("adverse_vs_all_bid"), 3), pct(a.get("roi_fill_bid")),
                          pct_ci(a.get("ci_fill_bid_gid")), pct_ci(a.get("ci_fill_bid_date")),
                          fmt(a.get("adverse_vs_all_bid1c"), 3), pct(a.get("roi_fill_bid1c"))])
    if mrows:
        L.append(md_table(["arm", "trades", "matched", "fill_bid", "y_fill_bid", "AS_bid",
                           "ROI_maker_bid", "CI_gid", "CI_date", "AS_bid1c", "ROI_maker_bid1c"], mrows))
    L.append("")
    # 6 historical
    L.append("## 6. Historical F1/F2 open-vs-close validation (odds_hist.db real-vig, ET slate_date)")
    L.append("Movement from opening book consensus to closing consensus:")
    rows = []
    for x in ha["movement_by_sport"]:
        rows.append([x["sp"], x["n"], x["events"], fmt(x["line_move_rate"], 3),
                     fmt(x["mean_abs_line_move"], 3), fmt(100*x["mean_abs_p_move"], 2),
                     fmt(100*x["median_abs_p_move"], 2), fmt(x["share_p_move_ge1c"], 3),
                     fmt(x["share_p_move_ge15c"], 3), fmt(x["disp_open"], 4), fmt(x["disp_close"], 4)])
    L.append(md_table(["sport", "pairs", "events", "line_move_rate", "abs_line_move", "mean_abs_p_move(c)",
                       "median_abs_p_move(c)", "share>=1c", "share>=1.5c", "disp_open", "disp_close"], rows))
    rows = []
    for x in ha["movement_by_open_books"]:
        rows.append([x["nbo_grp"], x["n"], fmt(100*x["mean_abs_p_move"], 2),
                     fmt(x["share_p_move_ge15c"], 3), fmt(x["disp_open"], 4), fmt(x["disp_close"], 4)])
    L.append("By number of books quoted at open (thin vs liquid):")
    L.append(md_table(["books_at_open", "pairs", "mean_abs_p_move(c)", "share>=1.5c", "disp_open", "disp_close"], rows))
    ts = ha.get("three_snapshot_capture", {})
    if ts:
        L.append(f"- 3-snapshot (open ~24h -> mid ~6h -> close ~10m) movement capture at mid: n={ts.get('n')}, "
                 f"mean_capture={pct(ts.get('mean_capture_at_mid'))}, median_capture={pct(ts.get('median_capture_at_mid'))}, "
                 f"mt_open_med={fmt(ts.get('mt_open_median'),0)}m, mt_mid_med={fmt(ts.get('mt_mid_median'),0)}m.")
    ht = [t for t in r["tests"] if t.get("family") == "hist_open_vs_close" and t.get("status") == "ok"]
    rows = []
    for t in ht:
        rows.append([t["fold"], t["sport"], t["n"], fmt(t["brier_open"], 5), fmt(t["brier_close"], 5),
                     fmt(t["d_brier"], 5), fmt(t["d_ll"], 5), fmt_ci(t["ci_gid_brier"], 5),
                     fmt(t["q_value"], 4), str(t.get("open_worse_sig"))])
    L.append("F1/F2 OOS OPEN real-vig consensus vs B1_market_close (closing real-vig consensus; positive d = open worse):")
    L.append(md_table(["fold", "group", "n", "Brier_open", "Brier_close(B1)", "dBrier", "dLL",
                       "CI_gid_dBrier", "q_BH", "open_worse_sig"], rows))
    hm = [t for t in r["tests"] if t.get("family") == "hist_open_cal_vs_B1" and t.get("status") == "ok"]
    rows = []
    for t in hm:
        rows.append([t["fold"], t["n"], fmt(t["brier_model"], 5), fmt(t["brier_close"], 5),
                     fmt(t["d_brier"], 5), fmt(t["d_ll"], 5), fmt(t["q_value"], 4), str(t.get("pass_B1"))])
    L.append("Historical OPEN_CAL (open real-vig + open-time dispersion/books/time) vs B1_market_close:")
    L.append(md_table(["fold", "n", "Brier_open_cal", "Brier_B1", "dBrier", "dLL", "q_BH", "pass_B1"], rows))
    L.append("")
    # 7 gates / why / next
    L.append("## 7. Gates, verdict & interpretation")
    L.append(f"- Gates: {json.dumps(sanitize(g))}.")
    L.append(f"- Verdict: **{r['verdict']}**. Kalshi-only pass flags: edge_signal={g['kalshi_only_edge_signal']}, "
             f"deployable_fix={g['kalshi_only_deployable_fix']}; strict dual-baseline gate is False because "
             f"real-vig B1_market_close is unavailable for Dec-2026 F3 (and historical OPEN_CAL does not beat B1).")
    L.append(f"- Why it missed: {r['why_it_missed']}")
    L.append(f"- Next hypothesis: {r['next_hypothesis']}")
    for lim in r["limitations"]:
        L.append(f"- Limit: {lim}")
    L.append("")
    # 8 artifacts
    fe = r.get("frozen_evaluator") or {}
    L.append("## 8. Artifacts, frozen verification & guardrails")
    L.append(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.parquet` (OOS T-4h primary model rows={fe.get('preds_rows')}); "
             f"MASTER_FINDINGS 5-line summary appended.")
    L.append(f"- frozen_evaluator: variant={fe.get('variant')}, metrics={json.dumps(sanitize(fe.get('metrics')))}.")
    L.append(f"- blind_recompute={json.dumps(sanitize(r.get('blind_recompute')))[:700]}.")
    L.append("- Guardrails: read-only SQLite URI mode=ro (odds_hist); no writes to any DB; no live wiring/bets/API/secrets; "
             "translated_main_fair used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; exact ceil fees; maker sim diagnostic-only; "
             "temp frozen/blind CSVs deleted; probe scripts removed; no git push.")
    L.append("")
    return "\n".join(L)


def append_master_summary(r):
    marker = "## FBQ-614 verified summary"
    try:
        existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    except Exception:
        existing = ""
    if marker in existing:
        log("MASTER_FINDINGS already contains FBQ-614 summary; skip duplicate append")
        return False
    g, hl = r["gates"], r["half_life"]
    fcov, ha = r["f3_panel"], r["hist_validation"]["audit"]
    fe = r.get("frozen_evaluator") or {}
    lines = [
        "",
        marker + " (2026-12-25)",
        f"1. **Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); F3 Kalshi-only pass flags: "
        f"mid={g['F3_score_pass_mid']}, close={g['F3_score_pass_close']}, both={g['F3_score_pass_both_kalshi']}, ROI={g['F3_roi_pass_both_cluster']}; "
        f"real-vig B1_market_close unavailable for Dec-2026 F3 -> strict dual-baseline gate=False; formal tests={r['multiplicity']['n_formal_tests']}, "
        f"BH<=0.05={r['multiplicity']['bh_q_le_005']}, Holm<=0.05={r['multiplicity']['holm_q_le_005']}; B=2000 gid+ET-date clustered.",
        f"2. **Data/coverage:** quote_time_log rows={r['f3_coverage'].get('rows'):,}, legs={r['f3_coverage'].get('legs'):,}, "
        f"ET dates={r['f3_coverage'].get('et_dates')} (gate={g['F3_coverage_gate']}); F3 featured NBA props tickers={fcov['n_tickers']:,} "
        f"dates={fcov['n_dates']} (train first 7 -> OOS {len(fcov['oos_dates'])} dates), window rows={fcov['n_rows_window']:,}; "
        f"odds_hist open/close same-line keys={ha['same_line_open_close_keys']:,}, outcome rows={ha['outcome_matched_rows']:,}; "
        f"translated_main_fair used=0, Nov28-29 excluded, DNP excluded.",
        f"3. **Lag half-life/decay:** OOS T-12h..6h vs T-60m Kalshi-mid MAE half-life={fmt(hl['fits'].get('abs_gap',{}).get('half_life_hours'),2)}h, "
        f"Brier-gap half-life={fmt(hl['fits'].get('brier_gap',{}).get('half_life_hours'),2)}h; "
        f"T-60m close share={fmt(fcov['close_source_T60_share'],3)}; historical open-vs-close mean|dP|={fmt(100*ha['movement_by_sport'][0]['mean_abs_p_move'],2)}c "
        f"(NBA {fmt(100*next((x['mean_abs_p_move'] for x in ha['movement_by_sport'] if x['sp']=='NBA'), np.nan),2)}c, "
        f"line_move_rate={fmt(ha['movement_by_sport'][0]['line_move_rate'],3)}), F1/F2 open-worse cells={g['hist_open_vs_B1_open_worse_sig_cells']}, "
        f"OPEN_CAL beats B1 cells={g['hist_open_cal_beats_B1_cells']}.",
        f"4. **F3 OOS signals/ROI/maker:** score pass mid={g['F3_score_pass_mid']}, close={g['F3_score_pass_close']}, both={g['F3_score_pass_both_kalshi']}; "
        f"real-ask taker ROI pass={g['F3_roi_pass_both_cluster']}; maker shadow dates={len((r.get('maker') or {}).get('shadow_dates',[]))} "
        f"(<15 diagnostic_only={g['maker_diagnostic_only']}), matched arms={(r.get('maker') or {}).get('n_maker_arms_matched')}; "
        f"frozen_evaluator n={fe.get('preds_rows')} metrics={json.dumps(sanitize(fe.get('metrics')))}; blind={(r.get('blind_recompute') or {}).get('result')}.",
        f"5. **Artifacts/guardrails:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.parquet`; "
        f"MASTER_FINDINGS appended; temp prediction CSVs/probe files deleted; read-only SQLite mode=ro; no live wiring/API/secrets/bets/writes; no git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return True


def main():
    log(f"{STUDY} start; B={B_BOOT}, seed={SEED}")
    WORK.mkdir(parents=True, exist_ok=True)
    res_map, res_counts = load_results_map()
    log(f"results map settled={len(res_map):,}, counts={res_counts}")
    slq_f3, slq_hist = load_slq037_f3()
    log(f"slq037 F3 YES={len(slq_f3):,} (p_cal cov={slq_f3['p_cal'].notna().mean():.3f}), "
        f"hist YES={len(slq_hist):,}")
    d, global_cov = build_f3_snapshots(res_map)
    d = add_microstructure(d)
    W, f3_cov, train_dates, oos_dates = prepare_f3_panel(d, slq_f3)
    f3_res = evaluate_f3(W, train_dates, oos_dates)
    half_life = compute_half_life(d, W, oos_dates)
    hist_res = build_hist_validation(slq_hist)
    maker = run_maker_sim(f3_res["maker_arm_trades"])
    frozen_eval, blind = run_frozen_eval(f3_res["primary_preds"])
    multiplicity = apply_multiplicity()
    gates = compute_gates(global_cov, f3_res, hist_res, maker, frozen_eval, blind)
    skipped = [t.get("id") for t in (f3_res["scores"] + f3_res["roi"])
               if t.get("status") != "ok"]
    why = (
        "F3 early signals did not show q<=0.05 OOS Brier+LogLoss improvement over BOTH contemporaneous "
        "and T-60m closing Kalshi mid and/or positive post-fee real-ask taker ROI with both gid+date CIs; "
        "historical real-vig opening lines are worse than B1 close (lag premise confirmed but not exploitable "
        "without real-vig B1 F3 baseline); maker shadow cache covers only 10 ET dates (<15)."
        if gates["verdict"] == "NO EDGE" else "Strict dual-baseline gate passed."
    )
    next_hyp = (
        "Capture live real-vig closing consensus (B1_market_close) for Dec-2026 F3 alongside quote_time_log "
        "and test whether thin-book early stale asks plus cross-book steam produce >=1.5c CLV before T-60m; "
        "target finer 5-10 minute snapshot cadence and injury-news timestamps for spread-widening signals."
    )
    limitations = [
        "Historical Kalshi mid does not exist in local allowed inputs; F3 uses real Kalshi mid/asks, "
        "historical validation uses real-vig odds_hist open/close; real-vig B1_market_close is unavailable for "
        "Dec-2026 F3, so strict both-baseline EDGE/DEPLOYABLE_FIX cannot be certified.",
        "F3 quote_time_log snapshots are ~30-minute cadence; T-60m close reference is the nearest snapshot to 60 "
        "minutes (mean ~52m), with fallback to last pre-tip snapshot for 0.8% of tickers.",
        "Served model_p coverage at early windows is ~77% at T-12h..6h and T-6h..2h (missing on several OOS dates); "
        "microstructure models include has_model; process-only models use available-row subsets.",
        "Maker shadow cache covers 10 ET dates (<15) so maker fill-conditional results are diagnostic only "
        "and never qualify EDGE/DEPLOYABLE_FIX.",
        "SLQ-037 F3 p_cal covers ~49-70% of window rows and only 15 dates (ends Dec 22); missing rows are excluded "
        "from FBQ399_PCAL arms.",
        "Historical 2023-24 odds_hist prop snapshots include only near-tip quotes (no early open >T-60m), so "
        "F1 open-vs-close validation is evaluated on the F1 test season (2024-25) and F1 OPEN_CAL model calibration "
        "is skipped cleanly (no 2023-24 early-open training rows); F2 OPEN_CAL trains on 2024-25 early opens.",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-614 opening-vs-closing Kalshi pricing lag half-life by liquidity tier + historical F1/F2 open-vs-close validation",
        seed=SEED, B=B_BOOT, verdict=gates["verdict"], gates=gates,
        multiplicity=multiplicity, f3_coverage=global_cov, results_counts=res_counts,
        f3_panel=f3_cov, half_life=half_life,
        hist_validation=dict(audit=hist_res["audit"], tests=hist_res["tests"],
                             models=hist_res["models"]),
        maker=maker, frozen_evaluator=frozen_eval, blind_recompute=blind,
        tests=TESTS, skipped_records_count=int(len(skipped)),
        skipped_records=[s for s in skipped if s is not None][:200],
        why_it_missed=why, next_hypothesis=next_hyp, limitations=limitations,
        artifacts={"script": f"{STEM}.py", "json": f"{STEM}.json",
                   "report": f"{STEM}.md", "preds_parquet": f"{STEM}_preds.parquet",
                   "master_findings_append": True},
        runtime_sec=float(time.time() - T0),
    )
    safe = sanitize(result)
    # JSON-safe records: convert tuple/dict keys from pandas groupby (stringified by sanitize)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe, fh, indent=1)
    report = build_report(safe)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(report)
    append_master_summary(safe)
    # disk hygiene: remove work temp files and empty work dir
    for pth in list(WORK.glob("*")):
        try:
            if pth.is_file():
                pth.unlink()
        except Exception:
            pass
    try:
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception:
        pass
    log(f"DONE verdict={safe['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} runtime={safe['runtime_sec']:.1f}s")
    print(json.dumps({"verdict": safe["verdict"], "gates": gates,
                      "multiplicity": multiplicity,
                      "f3_coverage_gate": gates["F3_coverage_gate"],
                      "half_life_hours": {k: v.get("half_life_hours") for k, v in half_life["fits"].items()}},
                     indent=1))


if __name__ == "__main__":
    main()
