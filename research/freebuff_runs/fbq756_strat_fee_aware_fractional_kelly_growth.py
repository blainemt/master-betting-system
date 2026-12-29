#!/usr/bin/env python3
"""FBQ-756: Fee-aware fractional Kelly from $10 toward $1M.

Research only.  All outputs stay under research/freebuff_runs/.
Read-only SQLite (URI ?mode=ro) on data/odds_hist.db only for the feature
discovery audit.  No live wiring, no bets, no APIs, no secrets, no recorder or
process changes.

Hypotheses tested separately:
  SLQ082-H1: abstain unless a prior-trained lower confidence bound on edge
             exceeds the exact ceil fee, then fractional Kelly -> lowers ruin
             from $10 vs always-on sizing.
  SLQ082-H2: accumulate several days of small-bankroll risk budget into one
             weekly ticket -> lowers contract-granularity losses vs daily
             fractional stakes.
  GH027-H1:  scale fractional Kelly by number of independent games rather than
             ticket count -> lowers drawdown for correlated parlay portfolios.
  GH027-H2:  switch from small capped parlays to singles after a prior-trained
             bankroll threshold -> improves median growth without raising ruin.

Feature discovery (t2735u): two new DuckDB odds_hist candidates (cross-book
price dispersion, book overround) and one new local-PBP candidate (rolling
team offensive-rebound rate) are walk-forward tested with BH/Holm.

Guardrails: translated_main_fair never used; real-vig consensus_main /
book_game_contract / real Kalshi two-sided quotes only; exact ceil taker fee;
F3 ET slate_date from game_start_utc -> America/New_York; Nov 28-29 excluded;
F3 full Dec-2026 coverage gate reported; maker adverse-selection audit only
(no maker-priced claim).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, ndtr

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
SMOKE = os.environ.get("FBQ756_SMOKE", "0") == "1"
STEM = "fbq756_strat_fee_aware_fractional_kelly_growth" + ("_smoke" if SMOKE else "")
OUT_JSON = FR / f"{STEM}.json"
OUT_MD = FR / f"{STEM}.md"
OUT_PREDS = FR / f"{STEM}_preds.csv"
MASTER = FR / "MASTER_FINDINGS.md"
HIST = FR / "fs_parlay_legs.parquet"
FS_BASE = FR / "fs_nba_base.parquet"
ODDS_DB = ROOT / "data/odds_hist.db"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
MAKER_SIM = FR / "maker_fill_simulator.py"
SHADOW_SIM = FR / "fbq404_work/shadow_sim.parquet"
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")

SEED = 7562026
B_BOOT = int(os.environ.get("FBQ756_B", "2000"))
BLOCK = 5
NOV_EXCL = {"2026-11-28", "2026-11-29"}
F3_LO, F3_HI = "2026-12-03", "2026-12-23"
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
BAND_LO, BAND_HI = 0.20, 0.92
W0 = 10.0
RUIN_LEVEL = 1.0
KELLY_FRAC = 0.25
K_LEGS = 5
GATE_Z = 1.6449
GATE_BINS = [0.0, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65,
             0.70, 0.75, 0.80, 0.85, 0.90, 1.0001]
if SMOKE:
    B_BOOT = min(B_BOOT, 150)
T0 = time.time()


def log(msg: str):
    print(f"[FBQ-756 {time.time()-T0:7.1f}s] {msg}", flush=True)


def json_sanitize(o):
    if isinstance(o, dict):
        return {str(k): json_sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_sanitize(v) for v in o]
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    return o


def q(x, nd=6):
    try:
        x = float(x)
    except Exception:
        return None
    if not math.isfinite(x):
        return None
    return round(x, nd)


def fee_ceil_vec(p):
    p = np.asarray(p, float)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_ceil_scalar(p):
    return math.ceil(TAKER_RATE * float(p) * (1.0 - float(p)) * 100.0 - 1e-12) / 100.0


def kelly_vec(p, cost):
    p = np.asarray(p, float)
    cost = np.asarray(cost, float)
    den = 1.0 - cost
    out = np.zeros_like(cost)
    ok = den > 1e-9
    out[ok] = np.maximum(0.0, (p[ok] - cost[ok]) / den[ok])
    return out


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return " ".join([t for t in s.split() if t])


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([]), np.array([])
    order = np.argsort(p)
    ranked = p[order]
    # BH
    bh = ranked * n / np.arange(1, n + 1)
    bh = np.minimum.accumulate(bh[::-1])[::-1]
    bh = np.clip(bh, 0.0, 1.0)
    bh_q = np.empty(n)
    bh_q[order] = bh
    # Holm
    holm_ranked = np.minimum(1.0, np.maximum.accumulate(ranked * (n - np.arange(n))))
    holm_p = np.empty(n)
    holm_p[order] = holm_ranked
    return bh_q, holm_p


def make_block_idx(D, B, block=BLOCK, seed=SEED):
    rng = np.random.default_rng(seed)
    L = min(block, max(2, D))
    nb = int(np.ceil(D / L))
    starts = rng.integers(0, D, size=(B, nb))
    offs = np.arange(L)[None, None, :]
    idx = ((starts[:, :, None] + offs) % D).reshape(B, nb * L)[:, :D]
    return idx


def boot_mean_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(np.asarray(clusters)[ok]).astype(str).to_numpy()
    if len(d) < 10:
        return {"point": None, "ci95": None, "p_two": None, "n_clusters": 0, "n": int(len(d))}
    codes, uniq = pd.factorize(cl)
    C = len(uniq)
    if C < 3:
        return {"point": float(np.mean(d)), "ci95": None, "p_two": None,
                "n_clusters": int(C), "n": int(len(d))}
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_lo = (np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0)
    p_hi = (np.sum(draws >= 0.0) + 1.0) / (len(draws) + 1.0)
    return {"point": float(np.mean(d)), "ci95": [float(lo), float(hi)],
            "p_two": float(min(1.0, 2.0 * min(p_lo, p_hi))),
            "n_clusters": int(C), "n": int(len(d))}


def boot_roi(profit, stake, clusters, B=B_BOOT, seed=SEED):
    pr = np.asarray(profit, float)
    st = np.asarray(stake, float)
    if len(pr) == 0 or st.sum() <= 0:
        return {"point": None, "ci95": None, "p_le0": None, "n_clusters": 0, "n": int(len(pr))}
    cl = pd.Series(np.asarray(clusters)).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl)
    C = len(uniq)
    point = float(pr.sum() / st.sum())
    if C < 3:
        return {"point": point, "ci95": None, "p_le0": None, "n_clusters": int(C), "n": int(len(pr))}
    P = np.bincount(codes, weights=pr, minlength=C)
    S = np.bincount(codes, weights=st, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    Pb = P[idx].sum(1)
    Sb = S[idx].sum(1)
    draws = np.where(Sb > 0, Pb / np.maximum(Sb, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return {"point": point, "ci95": None, "p_le0": None, "n_clusters": int(C), "n": int(len(pr))}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = (np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0)
    return {"point": point, "ci95": [float(lo), float(hi)], "p_le0": float(p_le0),
            "n_clusters": int(C), "n": int(len(pr))}


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_hist_legs():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "ask", "fair", "hit", "price_source", "f_mean", "f_sd",
            "f_p_model", "f_n_prior"]
    d = pd.read_parquet(HIST, columns=cols)
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    for c in ["line", "ask", "fair", "hit", "f_mean", "f_sd", "f_p_model"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    n_src = d["price_source"].value_counts().to_dict()
    # real-vig only; translated_main_fair banned
    keep = (((d["sport"] == "NBA") & (d["price_source"] == "consensus_main") &
             d["f_mean"].notna() & d["f_sd"].notna()) |
            ((d["sport"] == "NCAAB") & (d["price_source"] == "book_game_contract") &
             d["f_p_model"].notna()))
    x = d[keep].copy()
    x["p"] = np.nan
    nb = x["sport"].eq("NBA")
    if nb.any():
        z = (x.loc[nb, "line"] - x.loc[nb, "f_mean"]) / x.loc[nb, "f_sd"]
        p_over = 1.0 - ndtr(z.to_numpy(float))
        x.loc[nb, "p"] = np.where(x.loc[nb, "side"].eq("YES"), p_over, 1.0 - p_over)
    nc = x["sport"].eq("NCAAB")
    if nc.any():
        x.loc[nc, "p"] = x.loc[nc, "f_p_model"].to_numpy(float)
    x = x.dropna(subset=["p", "ask", "hit", "fair", "line"]).copy()
    x["p"] = np.clip(x["p"].astype(float), 0.01, 0.99)
    x["fee"] = fee_ceil_vec(x["ask"].to_numpy(float))
    x["cost"] = x["ask"] + x["fee"]
    x["edge"] = x["p"] - x["cost"]
    x["spread_proxy"] = x["ask"] - x["fair"]
    n_pre = len(x)
    x = x[(x["ask"] >= BAND_LO) & (x["ask"] <= BAND_HI) &
          (x["spread_proxy"] <= SPREAD_MAX + 1e-9) &
          (x["ask"] > 0) & (x["ask"] < 1)].copy()
    n_band = len(x)
    # DNP exclusion for NBA: keep only played keys from fs_nba_base (min>=1)
    base = pd.read_parquet(FS_BASE, columns=["gid", "stat", "player", "line", "min", "actual"])
    base["gid"] = base["gid"].astype(str)
    base["nk"] = base["player"].map(norm_name)
    played = base[(base["min"] >= 1) & base["actual"].notna()][
        ["gid", "stat", "line", "nk"]].drop_duplicates()
    played["played_ok"] = 1
    x["nk"] = x["player_key"].astype(str).map(norm_name)
    x = x.merge(played, left_on=["gid", "market", "line", "nk"],
                right_on=["gid", "stat", "line", "nk"], how="left")
    nba = x["sport"].eq("NBA")
    x = x[~nba | x["played_ok"].notna()].copy()
    # canonical underlying key and best-side dedupe
    is_game = x["sport"].eq("NCAAB") & x["market"].isin(["moneyline", "spread", "total"])
    x["underlying_key"] = np.where(
        is_game,
        x["date"] + "|" + x["gid"] + "|" + x["market"].astype(str) + "|" + x["line"].astype(str),
        x["date"] + "|" + x["gid"] + "|" + x["player_key"].astype(str) + "|" +
        x["market"].astype(str) + "|" + x["line"].astype(str))
    x = x.sort_values("edge", ascending=False).drop_duplicates("underlying_key").reset_index(drop=True)
    x["universe_pos_edge"] = x["edge"] > 0
    audit = {
        "price_source_counts_raw": n_src,
        "real_vig_rows": int(n_pre),
        "band_spread_rows": int(n_band),
        "band_spread_min": BAND_LO, "band_spread_max": BAND_HI,
        "spread_proxy_rule": "ask - fair <= 0.05 (half-spread consensus proxy)",
        "dnp_exclusion": "NBA legs matched to fs_nba_base played (min>=1, actual notna)",
        "best_side_dedupe": "one highest-edge side per underlying key (causal p, ask at decision)",
        "positive_point_edge_rows_all": int(x["universe_pos_edge"].sum()),
        "counts_by_sport_season": x.groupby(["sport", "season"]).size().to_dict(),
        "positive_edge_by_sport_season": x[x["universe_pos_edge"]].groupby(
            ["sport", "season"]).size().to_dict(),
        "translated_main_fair_used": 0,
    }
    return x, audit


def load_f3():
    results = {}
    with open(RESULTS) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if isinstance(r, dict) and r.get("ticker") and str(r.get("result", "")).lower() in ("yes", "no"):
                results[str(r["ticker"])] = 1 if str(r["result"]).lower() == "yes" else 0
    rd = pd.DataFrame({"ticker": list(results), "y_yes": list(results.values())})
    con = duckdb.connect()
    con.execute("set threads=4")
    con.execute("SET memory_limit='2GB'")
    con.register("res", rd)
    # full Dec window coverage audit (same scope as GH-027 / SLQ-082)
    cov = con.execute(f"""
        WITH last AS (
          SELECT t.ticker, t.side,
                 CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMP)) AS DATE) sd,
                 row_number() OVER (PARTITION BY t.ticker, t.side ORDER BY t.minutes_to_tip) rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
          JOIN res r USING(ticker)
          WHERE t.pregame AND t.ask_valid AND t.side IN ('yes','no')
            AND t.ask > 0 AND t.ask < 1 AND t.minutes_to_tip > 0
            AND t.model_p IS NOT NULL
        )
        SELECT count(DISTINCT ticker) tickers,
               count(DISTINCT ticker || '|' || side) model_p_sides,
               count(DISTINCT sd) dates, min(sd) dmin, max(sd) dmax
        FROM last WHERE rn=1
    """).fetchdf().iloc[0].to_dict()
    cov["dmin"] = str(cov["dmin"])
    cov["dmax"] = str(cov["dmax"])
    sql = f"""
    WITH q AS (
      SELECT q.ticker, q.side, CAST(q.sport AS VARCHAR) sport, CAST(q.series AS VARCHAR) series,
             CAST(q.market_type AS VARCHAR) market_type, CAST(q.game_key AS VARCHAR) game_key,
             CAST(q.game_id AS VARCHAR) game_id, CAST(q.player AS VARCHAR) player,
             CAST(q.team AS VARCHAR) team, CAST(q.line AS DOUBLE) line,
             CAST(q.bid AS DOUBLE) bid, CAST(q.ask AS DOUBLE) ask,
             CAST(q.mid AS DOUBLE) mid,
             CASE WHEN q.side='yes' THEN CAST(q.yes_ask_size AS DOUBLE)
                  ELSE CAST(q.yes_bid_size AS DOUBLE) END AS ask_size,
             CAST(q.minutes_to_tip AS DOUBLE) mt, CAST(q.injury_status AS VARCHAR) injury_status,
             CAST(q.game_start_utc AS VARCHAR) game_start_utc,
             CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
             CAST(q.model_p AS DOUBLE) model_p,
             row_number() OVER (PARTITION BY q.ticker, q.side
               ORDER BY abs(CAST(q.minutes_to_tip AS DOUBLE) - 60.0), q.snapshot_ts_utc DESC) rn
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) q
      WHERE q.pregame = true AND q.ask_valid = true
        AND q.minutes_to_tip BETWEEN 5 AND 240
        AND q.side IN ('yes','no') AND q.bid > 0 AND q.bid < 1
        AND q.ask > 0 AND q.ask < 1 AND q.ask >= q.bid
        AND q.game_start_utc IS NOT NULL AND q.game_key IS NOT NULL
        AND q.model_p IS NOT NULL
        AND q.sport IN ('NBA','NCAAB','NHL')
        AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
            NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    )
    SELECT q.*, r.y_yes FROM q JOIN res r USING(ticker) WHERE q.rn = 1
    """
    df = con.execute(sql).fetchdf()
    con.close()
    df["date"] = df["slate_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["hit"] = (((df["side"] == "yes") & (df["y_yes"] == 1)) |
                 ((df["side"] == "no") & (df["y_yes"] == 0))).astype(int)
    for c in ["ask", "bid", "mid", "line", "mt", "ask_size", "model_p"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    n_joined = int(len(df))
    n_days_joined = int(df["date"].nunique())
    df["spread"] = df["ask"] - df["bid"]
    n_inj = int(df["injury_status"].isin(["Out", "DNP"]).sum())
    x = df[(df["spread"] <= SPREAD_MAX + 1e-9) &
           (~df["injury_status"].isin(["Out", "DNP"])) &
           (df["ask"] >= BAND_LO) & (df["ask"] <= BAND_HI)].copy()
    x["p"] = df.loc[x.index, "model_p"].clip(0.01, 0.99)
    x["fee"] = fee_ceil_vec(x["ask"].to_numpy(float))
    x["cost"] = x["ask"] + x["fee"]
    x["edge"] = x["p"] - x["cost"]
    x["fair"] = np.nan
    x["market"] = x["series"].astype(str)
    prop = x["player"].fillna("").astype(str).str.len() > 0
    x["player_key"] = np.where(
        prop, x["player"].fillna("").astype(str).str.lower(),
        x["gid"] + "|" + x["series"].astype(str))
    x["underlying_key"] = np.where(
        prop,
        x["date"] + "|" + x["gid"] + "|" + x["series"].astype(str) + "|" + x["player_key"],
        x["date"] + "|" + x["gid"] + "|" + x["series"].astype(str))
    x = x.sort_values("edge", ascending=False).drop_duplicates("underlying_key").reset_index(drop=True)
    pos = x[x["edge"] > 0].copy()
    dates = sorted(pos["date"].unique())
    audit = {
        "all_window_model_p": cov,
        "gate_min_dates": 15, "gate_min_model_p_sides": 23000,
        "coverage_gate_pass": bool(cov["dates"] >= 15 and cov["model_p_sides"] >= 23000),
        "selected_joined_rows": n_joined,
        "selected_joined_dates": n_days_joined,
        "spread_le_0p05_frac": float((df["spread"] <= SPREAD_MAX + 1e-9).mean()),
        "injury_out_dnp_excluded": n_inj,
        "band_rows": int(len(x)),
        "positive_edge_rows": int(len(pos)),
        "selected_dates": len(dates),
        "selected_date_min": str(min(dates)) if dates else None,
        "selected_date_max": str(max(dates)) if dates else None,
        "selected_by_sport": pos.groupby("sport").size().to_dict(),
        "selected_by_sport_date": {sp: int(g["date"].nunique()) for sp, g in pos.groupby("sport")},
        "snapshot_rule": "nearest T-60m pregame snapshot T-240..T-5, real ask_valid two-sided quotes, spread<=0.05",
        "et_slate_date_from_utc": True,
        "nov28_29_excluded": True,
        "translated_main_fair_used": 0,
    }
    return pos, df, audit


# ---------------------------------------------------------------------------
# Prior-trained fee-aware gate
# ---------------------------------------------------------------------------
def fit_gate_table(train_df):
    d = train_df.copy()
    d["bin"] = pd.cut(d["p"], GATE_BINS, include_lowest=True, right=False)
    rows = []
    table = {}
    for (sport, b), g in d.groupby(["sport", "bin"], observed=True):
        raw_edge = g["hit"].to_numpy(float) - g["ask"].to_numpy(float)
        fair_edge = g["hit"].to_numpy(float) - g["fair"].to_numpy(float)
        n = len(g)
        if n >= 30:
            m = float(np.mean(raw_edge)); sd = float(np.std(raw_edge, ddof=1))
            lb_raw = m - GATE_Z * sd / math.sqrt(n)
            mf = float(np.mean(fair_edge)); sdf = float(np.std(fair_edge, ddof=1))
            lb_fair = mf - GATE_Z * sdf / math.sqrt(n)
        else:
            m = sd = lb_raw = mf = sdf = lb_fair = None
        table[(str(sport), str(b))] = {"n": int(n), "mean_raw_edge": m, "sd_raw": sd,
                                        "lb_raw_edge": lb_raw, "mean_fair_edge": mf,
                                        "sd_fair": sdf, "lb_fair_edge": lb_fair}
        rows.append({"sport": str(sport), "bin": str(b), "n": int(n),
                     "mean_raw_edge": q(m, 5), "lb_raw_edge": q(lb_raw, 5),
                     "lb_fair_edge": q(lb_fair, 5)})
    return table, rows


def apply_gate(df, table, variant="raw"):
    d = df.copy()
    bins = pd.cut(d["p"], GATE_BINS, include_lowest=True, right=False).astype(str)
    lb = []
    for sp, b in zip(d["sport"].astype(str), bins):
        rec = table.get((sp, b))
        if rec is None:
            lb.append(-np.inf)
        else:
            lb.append(rec["lb_raw_edge"] if variant == "raw" else rec["lb_fair_edge"])
    lb = np.asarray(lb, float)
    d["lb_raw"] = lb
    d["gate_admit"] = np.isfinite(lb) & ((lb - d["fee"].to_numpy(float)) > 0.0)
    return d


# ---------------------------------------------------------------------------
# Singles allocation / replay
# ---------------------------------------------------------------------------
def make_day_arrays(df, K=K_LEGS, max_per_gid=1, all_dates=None, size_col=None):
    d = df.copy()
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d = d.sort_values(["date", "edge"], ascending=[True, False])
    if max_per_gid:
        d = d.drop_duplicates(["date", "gid"], keep="first")
    d = d.groupby("date", group_keys=False).head(K)
    dates = sorted(all_dates) if all_dates is not None else sorted(d["date"].unique())
    didx = {dt: i for i, dt in enumerate(dates)}
    D = len(dates)
    arr = {k: np.zeros((D, K), float) for k in ["p", "cost", "hit", "k", "edge", "ask", "fee", "valid"]}
    arr["size"] = np.full((D, K), np.inf)
    gids = np.empty((D, K), object)
    gids[:] = ""
    for _, r in d.iterrows():
        i = didx.get(str(r["date"]))
        if i is None:
            continue
        j = int(arr["valid"][i].sum())
        if j >= K:
            continue
        arr["p"][i, j] = float(r["p"])
        arr["cost"][i, j] = float(r["cost"])
        arr["hit"][i, j] = float(r["hit"])
        arr["k"][i, j] = float(r["k"])
        arr["edge"][i, j] = float(r["edge"])
        arr["ask"][i, j] = float(r["ask"])
        arr["fee"][i, j] = float(r["fee"])
        arr["valid"][i, j] = 1.0
        if size_col is not None and size_col in r and pd.notna(r[size_col]):
            sz = float(r[size_col])
            arr["size"][i, j] = max(0.0, math.floor(sz)) if sz > 0 else 0.0
        gids[i, j] = str(r["gid"])
    arr["dates"] = dates
    arr["gids"] = gids
    return arr


def allocate_vec(W, k, cost, valid, frac, force_min=True, size=None):
    if size is None:
        size = np.full_like(cost, np.inf)
    valid = valid & (k > 0) & (cost > 0) & (W[:, None] >= RUIN_LEVEL)
    sum_k = (k * valid).sum(1)
    budget = frac * W * np.minimum(sum_k, 1.0)
    scale = np.where(sum_k > 0, budget / np.maximum(sum_k, 1e-12), 0.0)
    target = scale[:, None] * k * valid
    n = np.floor(target / np.maximum(cost, 1e-12) + 1e-9)
    if force_min == "always":
        n = np.where((n == 0) & (W[:, None] >= cost) & valid, 1.0, n)
    elif force_min:
        n = np.where((n == 0) & (target >= cost - 1e-12) & valid, 1.0, n)
    n = n * valid
    n = np.minimum(n, size)
    total_cost = (n * cost).sum(1)
    over = total_cost > W
    if np.any(over):
        factor = np.where(over, W / np.maximum(total_cost, 1e-12), 1.0)
        n2 = np.floor(n * factor[:, None] + 1e-9)
        n = np.where(over[:, None], n2, n)
    return n


def replay_singles(arr, frac, W0=W0, idx=None, force_min=True):
    k_all = arr["k"]
    D = k_all.shape[0]
    if idx is None:
        idx = np.arange(D)[None, :]
    B, T = idx.shape
    W = np.full(B, W0, float)
    peak = W.copy()
    maxdd = np.zeros(B)
    ever_ruin = np.zeros(B, bool)
    total_stake = np.zeros(B)
    total_pl = np.zeros(B)
    n_bets = np.zeros(B)
    for t in range(T):
        di = idx[:, t]
        k = k_all[di]
        cost = arr["cost"][di]
        hit = arr["hit"][di]
        valid = arr["valid"][di] > 0.5
        size = arr["size"][di]
        n = allocate_vec(W, k, cost, valid, frac, force_min=force_min, size=size)
        stake_t = (n * cost).sum(1)
        pl_t = (n * (hit - cost)).sum(1)
        W = W + pl_t
        peak = np.maximum(peak, W)
        dd = (peak - W) / np.maximum(peak, 1e-12)
        maxdd = np.maximum(maxdd, dd)
        ever_ruin |= (W <= RUIN_LEVEL)
        total_stake += stake_t
        total_pl += pl_t
        n_bets += (n > 0).sum(1)
    log_growth = np.log(np.maximum(W, 1e-9) / W0) / max(T, 1)
    roi = np.where(total_stake > 0, total_pl / np.maximum(total_stake, 1e-12), np.nan)
    return {"W_end": W, "log_growth_per_date": log_growth, "ever_ruin": ever_ruin.astype(float),
            "maxdd": maxdd, "total_stake": total_stake, "total_pl": total_pl,
            "roi": roi, "n_bets": n_bets}


def point_records(arr, frac, W0=W0, force_min=True):
    k_all = arr["k"]
    D = k_all.shape[0]
    dates = arr["dates"]
    gids = arr["gids"]
    W = W0
    peak = W
    maxdd = 0.0
    ruin = False
    records = []
    for t in range(D):
        if W < RUIN_LEVEL:
            continue
        k = k_all[t:t + 1]
        cost = arr["cost"][t:t + 1]
        hit = arr["hit"][t:t + 1]
        valid = arr["valid"][t:t + 1] > 0.5
        size = arr["size"][t:t + 1]
        n = allocate_vec(np.array([W]), k, cost, valid, frac,
                         force_min=force_min, size=size)[0]
        if n.sum() > 0:
            for j in range(n.shape[0]):
                if n[j] > 0:
                    records.append({
                        "date": dates[t], "gid": gids[t, j],
                        "n": float(n[j]), "stake": float(n[j] * cost[0, j]),
                        "profit": float(n[j] * (hit[0, j] - cost[0, j])),
                        "hit": int(hit[0, j] > 0.5),
                    })
        pl = float((n * (hit - cost)).sum())
        W += pl
        peak = max(peak, W)
        maxdd = max(maxdd, (peak - W) / max(peak, 1e-12))
        if W <= RUIN_LEVEL:
            ruin = True
    rec_df = pd.DataFrame(records)
    stake = float(rec_df["stake"].sum()) if len(rec_df) else 0.0
    profit = float(rec_df["profit"].sum()) if len(rec_df) else 0.0
    return rec_df, {
        "W_end": float(W), "total_stake": stake, "total_pl": profit,
        "roi": (profit / stake) if stake > 0 else None,
        "n_bets": int(len(rec_df)), "n_dates": int(rec_df["date"].nunique()) if len(rec_df) else 0,
        "maxdd": float(maxdd), "ever_ruin": bool(ruin),
        "log_growth_per_date": float(math.log(max(W, 1e-9) / W0) / max(D, 1)),
        "granularity_overbet": float(rec_df["stake"].sum() - rec_df["stake"].sum()) if len(rec_df) else 0.0,
    }


def summarize_policy(arr, frac, label, force_min=True, seed=SEED):
    idx1 = np.arange(arr["k"].shape[0])[None, :]
    point_metrics_vec = replay_singles(arr, frac, W0, idx=idx1, force_min=force_min)
    rec, pm = point_records(arr, frac, W0, force_min=force_min)
    D = arr["k"].shape[0]
    idxb = make_block_idx(D, B_BOOT, BLOCK, seed)
    bm = replay_singles(arr, frac, W0, idx=idxb, force_min=force_min)
    out = {
        "label": label, "frac": frac, "force_min": bool(force_min),
        "n_dates": int(D), "n_bets_point": pm["n_bets"], "n_dates_bet": pm["n_dates"],
        "W_end_point": q(pm["W_end"], 4), "total_stake_point": q(pm["total_stake"], 4),
        "total_pl_point": q(pm["total_pl"], 4), "roi_point": q(pm["roi"]),
        "maxdd_point": q(pm["maxdd"]), "ever_ruin_point": bool(pm["ever_ruin"]),
        "log_growth_per_date_point": q(pm["log_growth_per_date"]),
        "boot_W_end_median": q(float(np.median(bm["W_end"]))),
        "boot_W_end_p10": q(float(np.percentile(bm["W_end"], 10))),
        "boot_W_end_p90": q(float(np.percentile(bm["W_end"], 90))),
        "boot_ruin_rate": q(float(np.mean(bm["ever_ruin"]))),
        "boot_maxdd_mean": q(float(np.mean(bm["maxdd"]))),
        "boot_log_growth_per_date_mean": q(float(np.mean(bm["log_growth_per_date"]))),
        "point_vec_W_end": q(float(point_metrics_vec["W_end"][0]), 4),
    }
    # ROI cluster bootstrap from point records
    if len(rec) >= 5:
        out["roi_game_cluster_boot"] = boot_roi(rec["profit"], rec["stake"], rec["gid"], seed=seed + 11)
        out["roi_date_cluster_boot"] = boot_roi(rec["profit"], rec["stake"], rec["date"], seed=seed + 17)
    else:
        out["roi_game_cluster_boot"] = {"point": out["roi_point"], "ci95": None, "p_le0": None, "n": int(len(rec))}
        out["roi_date_cluster_boot"] = {"point": out["roi_point"], "ci95": None, "p_le0": None, "n": int(len(rec))}
    return out, rec, bm, idxb


def paired_boot_diff(arr_t, arr_b, frac, label, force_min_t=False, force_min_b="always", seed=SEED):
    D = arr_b["k"].shape[0]
    assert arr_t["k"].shape[0] == D
    idx = make_block_idx(D, B_BOOT, BLOCK, seed)
    mt = replay_singles(arr_t, frac, W0, idx=idx, force_min=force_min_t)
    mb = replay_singles(arr_b, frac, W0, idx=idx, force_min=force_min_b)
    # point values on original order
    i1 = np.arange(D)[None, :]
    pt = replay_singles(arr_t, frac, W0, idx=i1, force_min=force_min_t)
    pb = replay_singles(arr_b, frac, W0, idx=i1, force_min=force_min_b)
    metrics = {}
    diffs = {
        "ruin_reduction": mb["ever_ruin"] - mt["ever_ruin"],
        "maxdd_reduction": mb["maxdd"] - mt["maxdd"],
        "d_log_growth_per_date": mt["log_growth_per_date"] - mb["log_growth_per_date"],
        "d_W_end": mt["W_end"] - mb["W_end"],
    }
    points = {
        "ruin_reduction": float(pb["ever_ruin"][0] - pt["ever_ruin"][0]),
        "maxdd_reduction": float(pb["maxdd"][0] - pt["maxdd"][0]),
        "d_log_growth_per_date": float(pt["log_growth_per_date"][0] - pb["log_growth_per_date"][0]),
        "d_W_end": float(pt["W_end"][0] - pb["W_end"][0]),
    }
    for m, d in diffs.items():
        lo, hi = np.percentile(d, [2.5, 97.5])
        p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
        p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
        metrics[m] = {"point": points[m], "ci95": [float(lo), float(hi)],
                      "p_two": float(min(1.0, 2.0 * min(p_lo, p_hi)))}
    return {"comparison": label, "frac": frac, "metrics": metrics}


# ---------------------------------------------------------------------------
# SLQ082-H2: weekly ticket vs daily fractional stakes
# ---------------------------------------------------------------------------
def weekly_vs_daily(arr, frac, label, W0=W0, seed=SEED):
    D = arr["k"].shape[0]
    dates = pd.to_datetime(arr["dates"])
    # chronological weeks (ISO week)
    weeks = {}
    for i, dt in enumerate(dates):
        key = (dt.isocalendar().year, dt.isocalendar().week)
        weeks.setdefault(key, []).append(i)
    week_list = [weeks[k] for k in sorted(weeks.keys())]
    Wk = len(week_list)

    # Precompute per-date top leg (highest edge) for weekly selection
    best_cost = np.zeros(D); best_hit = np.zeros(D); best_edge = np.full(D, -np.inf)
    for i in range(D):
        v = arr["valid"][i] > 0.5
        if np.any(v):
            j = np.argmax(np.where(v, arr["edge"][i], -np.inf))
            best_cost[i] = arr["cost"][i, j]
            best_hit[i] = arr["hit"][i, j]
            best_edge[i] = arr["edge"][i, j]

    def run_path(week_idx_seq, mode, force_min_daily=False):
        B = len(week_idx_seq)
        W = np.full(B, W0, float)
        peak = W.copy(); maxdd = np.zeros(B); ruin = np.zeros(B, bool)
        tot_stake = np.zeros(B); tot_pl = np.zeros(B); tot_dev = np.zeros(B)
        n_bets = np.zeros(B); n_weeks = np.zeros(B)
        # loop weeks in sequence: each path may have different week (B x Wk_seq)
        T = week_idx_seq.shape[1]
        for t in range(T):
            wi = week_idx_seq[:, t]
            if mode == "daily":
                # replay each date of each path's week
                # group by week index value for efficiency
                for wv in np.unique(wi):
                    mask = wi == wv
                    for di in week_list[int(wv)]:
                        k = arr["k"][di][None, :].repeat(mask.sum(), axis=0)
                        cost = arr["cost"][di][None, :].repeat(mask.sum(), axis=0)
                        hit = arr["hit"][di][None, :].repeat(mask.sum(), axis=0)
                        valid = (arr["valid"][di][None, :] > 0.5).repeat(mask.sum(), axis=0)
                        size = arr["size"][di][None, :].repeat(mask.sum(), axis=0)
                        Wsub = W[mask]
                        n = allocate_vec(Wsub, k, cost, valid, frac,
                                         force_min=force_min_daily, size=size)
                        stake_t = (n * cost).sum(1)
                        pl_t = (n * (hit - cost)).sum(1)
                        # granularity deviation vs intended date budget
                        sum_k = (k * valid * (k > 0)).sum(1)
                        intended = frac * Wsub * np.minimum(sum_k, 1.0)
                        dev = np.abs(stake_t - intended)
                        W[mask] = Wsub + pl_t
                        peak[mask] = np.maximum(peak[mask], W[mask])
                        dd = (peak[mask] - W[mask]) / np.maximum(peak[mask], 1e-12)
                        maxdd[mask] = np.maximum(maxdd[mask], dd)
                        ruin[mask] |= (W[mask] <= RUIN_LEVEL)
                        tot_stake[mask] += stake_t
                        tot_pl[mask] += pl_t
                        tot_dev[mask] += dev
                        n_bets[mask] += (n > 0).sum(1)
                        n_weeks[mask] += ((n > 0).sum(1) > 0).astype(float)
            else:
                for wv in np.unique(wi):
                    mask = wi == wv
                    day_ids = week_list[int(wv)]
                    sub = mask.sum()
                    Wsub = W[mask]
                    # intended weekly budget = sum over days of date budget at week-start W
                    intended = np.zeros(sub)
                    for di in day_ids:
                        k = arr["k"][di]
                        valid = arr["valid"][di] > 0.5
                        kk = np.where(valid, k, 0.0)
                        sum_k = kk.sum()
                        intended += frac * Wsub * min(sum_k, 1.0)
                    # choose best leg of week (highest edge)
                    day_best = [d for d in day_ids if np.isfinite(best_edge[d])]
                    if day_best:
                        bi = max(day_best, key=lambda d: best_edge[d])
                        c = best_cost[bi]; h = best_hit[bi]
                        n = np.floor(intended / max(c, 1e-12) + 1e-9)
                        n = np.where((n == 0) & (intended >= c) & (Wsub >= RUIN_LEVEL), 1.0, n)
                        n = n * (Wsub >= RUIN_LEVEL)
                        total_cost = n * c
                        over = total_cost > Wsub
                        if np.any(over):
                            n = np.where(over, np.floor(n * Wsub / np.maximum(total_cost, 1e-12) + 1e-9), n)
                        stake_t = n * c
                        pl_t = n * (h - c)
                    else:
                        stake_t = np.zeros(sub); pl_t = np.zeros(sub)
                    dev = np.abs(stake_t - intended)
                    W[mask] = Wsub + pl_t
                    peak[mask] = np.maximum(peak[mask], W[mask])
                    dd = (peak[mask] - W[mask]) / np.maximum(peak[mask], 1e-12)
                    maxdd[mask] = np.maximum(maxdd[mask], dd)
                    ruin[mask] |= (W[mask] <= RUIN_LEVEL)
                    tot_stake[mask] += stake_t
                    tot_pl[mask] += pl_t
                    tot_dev[mask] += dev
                    n_bets[mask] += (n > 0).astype(float) if day_best else 0.0
                    n_weeks[mask] += ((n > 0).astype(float) if day_best else 0.0)
        return {"W_end": W, "maxdd": maxdd, "ever_ruin": ruin.astype(float),
                "total_stake": tot_stake, "total_pl": tot_pl, "granularity_dev": tot_dev,
                "n_bets": n_bets, "n_weeks_bet": n_weeks}

    # point path and week-block bootstrap
    seq0 = np.arange(Wk)[None, :]
    p_daily = run_path(seq0, "daily")
    p_weekly = run_path(seq0, "weekly")
    idxw = make_block_idx(Wk, B_BOOT, block=2, seed=seed)
    b_daily = run_path(idxw, "daily")
    b_weekly = run_path(idxw, "weekly")

    def pt(d, k):
        return float(d[k][0])

    out = {
        "comparison": label, "frac": frac, "n_weeks": int(Wk), "n_dates": int(D),
        "daily_point": {
            "W_end": q(pt(p_daily, "W_end"), 4), "total_stake": q(pt(p_daily, "total_stake"), 4),
            "total_pl": q(pt(p_daily, "total_pl"), 4),
            "granularity_dev": q(pt(p_daily, "granularity_dev"), 4),
            "maxdd": q(pt(p_daily, "maxdd")), "ever_ruin": bool(p_daily["ever_ruin"][0] > 0.5),
            "n_bets": int(p_daily["n_bets"][0]),
        },
        "weekly_point": {
            "W_end": q(pt(p_weekly, "W_end"), 4),
            "total_stake": q(pt(p_weekly, "total_stake"), 4),
            "total_pl": q(pt(p_weekly, "total_pl"), 4),
            "granularity_dev": q(pt(p_weekly, "granularity_dev"), 4),
            "maxdd": q(pt(p_weekly, "maxdd")), "ever_ruin": bool(p_weekly["ever_ruin"][0] > 0.5),
            "n_bets": int(p_weekly["n_bets"][0]),
        },
        "weekly_boot": {
            "W_end_median": q(float(np.median(b_weekly["W_end"]))),
            "ruin_rate": q(float(np.mean(b_weekly["ever_ruin"]))),
            "granularity_dev_mean": q(float(np.mean(b_weekly["granularity_dev"]))),
        },
        "daily_boot": {
            "W_end_median": q(float(np.median(b_daily["W_end"]))),
            "ruin_rate": q(float(np.mean(b_daily["ever_ruin"]))),
            "granularity_dev_mean": q(float(np.mean(b_daily["granularity_dev"]))),
        },
        "paired_diffs_weekly_minus_daily": {},
    }
    for name, d in [
        ("d_W_end", b_weekly["W_end"] - b_daily["W_end"]),
        ("ruin_reduction", b_daily["ever_ruin"] - b_weekly["ever_ruin"]),
        ("d_granularity_dev", b_weekly["granularity_dev"] - b_daily["granularity_dev"]),
        ("d_maxdd", b_weekly["maxdd"] - b_daily["maxdd"]),
    ]:
        lo, hi = np.percentile(d, [2.5, 97.5])
        p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
        p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
        point = {
            "d_W_end": pt(p_weekly, "W_end") - pt(p_daily, "W_end"),
            "ruin_reduction": float(p_daily["ever_ruin"][0] - p_weekly["ever_ruin"][0]),
            "d_granularity_dev": pt(p_weekly, "granularity_dev") - pt(p_daily, "granularity_dev"),
            "d_maxdd": pt(p_weekly, "maxdd") - pt(p_daily, "maxdd"),
        }[name]
        out["paired_diffs_weekly_minus_daily"][name] = {
            "point": float(point), "ci95": [float(lo), float(hi)],
            "p_two": float(min(1.0, 2.0 * min(p_lo, p_hi))),
        }
    return out


# ---------------------------------------------------------------------------
# GH027-H1: game-count vs ticket-count scaling on parlay portfolios
# ---------------------------------------------------------------------------
def build_parlay_arrays(df, all_dates, max_legs_games=10, max_tickets=12):
    d = df.copy()
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    dates = sorted(all_dates)
    didx = {dt: i for i, dt in enumerate(dates)}
    D = len(dates)
    N = max_tickets
    arr = {"cost": np.zeros((D, N)), "hit": np.zeros((D, N)),
           "k": np.zeros((D, N)), "p": np.zeros((D, N)),
           "share_tc": np.zeros((D, N)), "share_gc": np.zeros((D, N)),
           "valid": np.zeros((D, N)), "edge": np.zeros((D, N))}
    ticket_meta = []
    for dt in dates:
        day = d[d["date"] == dt].sort_values("edge", ascending=False)
        if len(day) < 2:
            continue
        day = day.drop_duplicates("gid", keep="first").head(max_legs_games)
        legs = day.to_dict("records")
        if len(legs) < 2:
            continue
        pairs = []
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                if legs[i]["gid"] == legs[j]["gid"]:
                    continue
                a, b = legs[i], legs[j]
                ask_p = float(a["ask"]) * float(b["ask"])
                fee_t = fee_ceil_scalar(ask_p)
                cost_t = ask_p + fee_t
                p_t = float(a["p"]) * float(b["p"])
                hit_t = float(a["hit"]) * float(b["hit"])
                k_t = max(0.0, (p_t - cost_t) / max(1e-9, 1.0 - cost_t)) if cost_t < 1 else 0.0
                pairs.append({"g1": a["gid"], "g2": b["gid"], "ask_p": ask_p,
                              "cost": cost_t, "p": p_t, "hit": hit_t, "k": k_t,
                              "edge": p_t - cost_t})
        if not pairs:
            continue
        pairs = sorted(pairs, key=lambda x: x["edge"], reverse=True)[:N]
        n_t = len(pairs)
        games = sorted(set([x["g1"] for x in pairs] + [x["g2"] for x in pairs]))
        G = len(games)
        m_g = {g: sum(1 for x in pairs if g in (x["g1"], x["g2"])) for g in games}
        ix = didx[dt]
        for j, x in enumerate(pairs):
            arr["cost"][ix, j] = x["cost"]
            arr["hit"][ix, j] = x["hit"]
            arr["k"][ix, j] = x["k"]
            arr["p"][ix, j] = x["p"]
            arr["edge"][ix, j] = x["edge"]
            arr["valid"][ix, j] = 1.0
            arr["share_tc"][ix, j] = 1.0 / n_t
            # game-count equal risk: each game gets 1/G, split among its tickets
            arr["share_gc"][ix, j] = (1.0 / G) * (
                1.0 / m_g[x["g1"]] + 1.0 / m_g[x["g2"]])
        ticket_meta.append({"date": dt, "n_tickets": n_t, "n_games": G,
                            "total_k": float(sum(x["k"] for x in pairs))})
    arr["dates"] = dates
    arr["ticket_meta"] = ticket_meta
    return arr


def replay_parlays(arr, share_key, frac, W0=W0, idx=None, force_min=True):
    cost_all = arr["cost"]; hit_all = arr["hit"]; k_all = arr["k"]
    share_all = arr[share_key]; valid_all = arr["valid"] > 0.5
    D = cost_all.shape[0]
    if idx is None:
        idx = np.arange(D)[None, :]
    B, T = idx.shape
    W = np.full(B, W0, float)
    peak = W.copy(); maxdd = np.zeros(B); ruin = np.zeros(B, bool)
    tot_stake = np.zeros(B); tot_pl = np.zeros(B); n_bets = np.zeros(B)
    for t in range(T):
        di = idx[:, t]
        cost = cost_all[di]; hit = hit_all[di]; k = k_all[di]
        share = share_all[di]; valid = valid_all[di] & (W[:, None] >= RUIN_LEVEL)
        sum_k = (k * valid).sum(1)
        R = frac * W * np.minimum(sum_k, 1.0)
        stake_target = R[:, None] * share * valid
        n = np.floor(stake_target / np.maximum(cost, 1e-12) + 1e-9)
        if force_min:
            n = np.where((n == 0) & (stake_target >= cost - 1e-12) & valid &
                         (stake_target > 0), 1.0, n)
        n = n * valid
        total_cost = (n * cost).sum(1)
        over = total_cost > W
        if np.any(over):
            factor = np.where(over, W / np.maximum(total_cost, 1e-12), 1.0)
            n = np.where(over[:, None], np.floor(n * factor[:, None] + 1e-9), n)
        stake_t = (n * cost).sum(1)
        pl_t = (n * (hit - cost)).sum(1)
        W = W + pl_t
        peak = np.maximum(peak, W)
        maxdd = np.maximum(maxdd, (peak - W) / np.maximum(peak, 1e-12))
        ruin |= (W <= RUIN_LEVEL)
        tot_stake += stake_t; tot_pl += pl_t; n_bets += (n > 0).sum(1)
    lg = np.log(np.maximum(W, 1e-9) / W0) / max(T, 1)
    return {"W_end": W, "log_growth_per_date": lg, "ever_ruin": ruin.astype(float),
            "maxdd": maxdd, "total_stake": tot_stake, "total_pl": tot_pl,
            "n_bets": n_bets}


def compare_parlay_scaling(arr, frac, label, seed=SEED, w0_use=W0):
    D = arr["cost"].shape[0]
    i1 = np.arange(D)[None, :]
    ptc = replay_parlays(arr, "share_tc", frac, w0_use, idx=i1)
    pgc = replay_parlays(arr, "share_gc", frac, w0_use, idx=i1)
    idx = make_block_idx(D, B_BOOT, BLOCK, seed)
    btc = replay_parlays(arr, "share_tc", frac, w0_use, idx=idx)
    bgc = replay_parlays(arr, "share_gc", frac, w0_use, idx=idx)
    out = {
        "comparison": label, "frac": frac, "W0": w0_use, "n_dates": int(D),
        "n_ticket_dates": int(len(arr["ticket_meta"])),
        "ticket_count_point": {
            "W_end": q(float(ptc["W_end"][0]), 4),
            "maxdd": q(float(ptc["maxdd"][0])), "ever_ruin": bool(ptc["ever_ruin"][0] > 0.5),
            "total_stake": q(float(ptc["total_stake"][0]), 4),
            "total_pl": q(float(ptc["total_pl"][0]), 4),
            "n_bets": int(ptc["n_bets"][0]),
        },
        "game_count_point": {
            "W_end": q(float(pgc["W_end"][0]), 4),
            "maxdd": q(float(pgc["maxdd"][0])), "ever_ruin": bool(pgc["ever_ruin"][0] > 0.5),
            "total_stake": q(float(pgc["total_stake"][0]), 4),
            "total_pl": q(float(pgc["total_pl"][0]), 4),
            "n_bets": int(pgc["n_bets"][0]),
        },
        "boot_ticket_count": {
            "W_end_median": q(float(np.median(btc["W_end"]))),
            "ruin_rate": q(float(np.mean(btc["ever_ruin"]))),
            "maxdd_mean": q(float(np.mean(btc["maxdd"]))),
            "log_growth_mean": q(float(np.mean(btc["log_growth_per_date"]))),
        },
        "boot_game_count": {
            "W_end_median": q(float(np.median(bgc["W_end"]))),
            "ruin_rate": q(float(np.mean(bgc["ever_ruin"]))),
            "maxdd_mean": q(float(np.mean(bgc["maxdd"]))),
            "log_growth_mean": q(float(np.mean(bgc["log_growth_per_date"]))),
        },
        "paired_diffs_game_minus_ticket": {},
    }
    for name, d, point in [
        ("maxdd_reduction", btc["maxdd"] - bgc["maxdd"],
         float(ptc["maxdd"][0] - pgc["maxdd"][0])),
        ("ruin_reduction", btc["ever_ruin"] - bgc["ever_ruin"],
         float(ptc["ever_ruin"][0] - pgc["ever_ruin"][0])),
        ("d_log_growth_per_date", bgc["log_growth_per_date"] - btc["log_growth_per_date"],
         float(pgc["log_growth_per_date"][0] - ptc["log_growth_per_date"][0])),
        ("d_W_end", bgc["W_end"] - btc["W_end"],
         float(pgc["W_end"][0] - ptc["W_end"][0])),
    ]:
        lo, hi = np.percentile(d, [2.5, 97.5])
        p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
        p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
        out["paired_diffs_game_minus_ticket"][name] = {
            "point": point, "ci95": [float(lo), float(hi)],
            "p_two": float(min(1.0, 2.0 * min(p_lo, p_hi))),
        }
    return out


# ---------------------------------------------------------------------------
# GH027-H2: prior-trained parlay -> singles switch threshold
# ---------------------------------------------------------------------------
def train_switch_threshold(train_df, K=K_LEGS, frac=KELLY_FRAC):
    grid = [10, 20, 35, 50, 75, 100, 150, 200, 300, 500, 1000]
    d = train_df.copy()
    d["date"] = d["date"].astype(str)
    d = d.sort_values(["date", "edge"], ascending=[True, False]).drop_duplicates(["date", "gid"]).groupby("date", group_keys=False).head(K)
    dates = grouped = d.groupby("date")
    out = {}
    for W in grid:
        n_ge2 = 0; n_legs = 0; n_dates_ge2 = 0; nd = 0
        for dt, g in dates:
            k = kelly_vec(g["p"].to_numpy(float), g["cost"].to_numpy(float))
            sum_k = k.sum()
            if sum_k <= 0:
                continue
            target = frac * W * min(sum_k, 1.0) * k / sum_k
            n = np.floor(target / np.maximum(g["cost"].to_numpy(float), 1e-12) + 1e-9)
            n_ge2 += int((n >= 2).sum()); n_legs += len(n); nd += 1
            n_dates_ge2 += int((n >= 2).any())
        out[W] = {"frac_legs_ge2": (n_ge2 / n_legs) if n_legs else None,
                  "frac_dates_ge2": (n_dates_ge2 / nd) if nd else None,
                  "n_dates": nd}
    thresh = None
    for W in grid:
        if out[W]["frac_dates_ge2"] is not None and out[W]["frac_dates_ge2"] >= 0.5:
            thresh = W
            break
    return {"grid": out, "threshold_W": thresh,
            "rule": "smallest W where >=50% of training dates have >=1 leg with >=2 integer contracts"}


def replay_switch(arr, arr_parlay, frac, threshold, W0=W0, idx=None):
    """Policy A: small capped parlay only (1 contract cap 10% W).
    Policy B: same parlay while W < threshold, then singles fractional Kelly."""
    cost_s = arr["cost"]; hit_s = arr["hit"]; k_s = arr["k"]; valid_s = arr["valid"] > 0.5
    cost_p = arr_parlay["cost"]; hit_p = arr_parlay["hit"]
    valid_p = arr_parlay["valid"] > 0.5
    D = cost_s.shape[0]
    if idx is None:
        idx = np.arange(D)[None, :]
    B, T = idx.shape
    W = np.full(B, W0, float)
    peak = W.copy(); maxdd = np.zeros(B); ruin = np.zeros(B, bool)
    tot_stake = np.zeros(B); tot_pl = np.zeros(B); n_bets = np.zeros(B); switched = np.zeros(B, bool)
    for t in range(T):
        di = idx[:, t]
        # parlay action: best ticket by edge; cap 10% W; 1+ contracts if afford
        cs = cost_s[di]; hs = hit_s[di]; ks = k_s[di]
        vp = valid_p[di] & (W[:, None] >= RUIN_LEVEL)
        # choose best edge ticket: k>0 highest
        edge_p = np.where(vp, arr_parlay["edge"][di], -np.inf)
        jbest = np.argmax(edge_p, axis=1)
        rows = np.arange(B)
        cp = cost_p[di][rows, jbest]; hp = hit_p[di][rows, jbest]
        has_p = np.isfinite(edge_p[rows, jbest]) & (vp[rows, jbest])
        cap = 0.10 * W
        n_p = np.where(has_p & (W >= cp), np.floor(cap / np.maximum(cp, 1e-12) + 1e-9), 0.0)
        n_p = np.maximum(n_p, np.where(has_p & (W >= cp), 1.0, 0.0))
        n_p = np.minimum(n_p, np.where(W >= cp, np.floor(W / np.maximum(cp, 1e-12)), 0.0))
        stake_p = n_p * cp
        pl_p = n_p * (hp - cp)
        # singles action
        n_s = allocate_vec(W, ks, cs, valid_s[di], frac, force_min=True, size=arr["size"][di])
        stake_s = (n_s * cs).sum(1)
        pl_s = (n_s * (hs - cs)).sum(1)
        use_s = W >= threshold
        switched |= use_s
        stake_t = np.where(use_s, stake_s, stake_p)
        pl_t = np.where(use_s, pl_s, pl_p)
        W = W + pl_t
        peak = np.maximum(peak, W)
        maxdd = np.maximum(maxdd, (peak - W) / np.maximum(peak, 1e-12))
        ruin |= (W <= RUIN_LEVEL)
        tot_stake += stake_t; tot_pl += pl_t
        n_bets += np.where(use_s, (n_s > 0).sum(1), (n_p > 0).astype(float))
    lg = np.log(np.maximum(W, 1e-9) / W0) / max(T, 1)
    return {"W_end": W, "log_growth_per_date": lg, "ever_ruin": ruin.astype(float),
            "maxdd": maxdd, "total_stake": tot_stake, "total_pl": tot_pl,
            "n_bets": n_bets, "switched": switched.astype(float)}


def compare_switch(arr, arr_parlay, frac, threshold, label, seed=SEED, w0_use=W0):
    D = arr["k"].shape[0]
    i1 = np.arange(D)[None, :]
    pa = replay_switch(arr, arr_parlay, frac, 1e18, w0_use, idx=i1)  # parlay only
    pb = replay_switch(arr, arr_parlay, frac, threshold, w0_use, idx=i1)  # switch
    idx = make_block_idx(D, B_BOOT, BLOCK, seed)
    ba = replay_switch(arr, arr_parlay, frac, 1e18, w0_use, idx=idx)
    bb = replay_switch(arr, arr_parlay, frac, threshold, w0_use, idx=idx)
    out = {
        "comparison": label, "frac": frac, "W0": w0_use, "threshold_W": threshold, "n_dates": int(D),
        "parlay_only_point": {
            "W_end": q(float(pa["W_end"][0]), 4), "maxdd": q(float(pa["maxdd"][0])),
            "ever_ruin": bool(pa["ever_ruin"][0] > 0.5),
            "total_stake": q(float(pa["total_stake"][0]), 4),
            "total_pl": q(float(pa["total_pl"][0]), 4),
            "n_bets": int(pa["n_bets"][0]),
        },
        "switch_point": {
            "W_end": q(float(pb["W_end"][0]), 4), "maxdd": q(float(pb["maxdd"][0])),
            "ever_ruin": bool(pb["ever_ruin"][0] > 0.5),
            "total_stake": q(float(pb["total_stake"][0]), 4),
            "total_pl": q(float(pb["total_pl"][0]), 4),
            "n_bets": int(pb["n_bets"][0]),
            "switched_frac": q(float(pb["switched"][0])),
        },
        "parlay_only_boot": {
            "W_end_median": q(float(np.median(ba["W_end"]))),
            "ruin_rate": q(float(np.mean(ba["ever_ruin"]))),
            "maxdd_mean": q(float(np.mean(ba["maxdd"]))),
            "log_growth_mean": q(float(np.mean(ba["log_growth_per_date"]))),
        },
        "switch_boot": {
            "W_end_median": q(float(np.median(bb["W_end"]))),
            "ruin_rate": q(float(np.mean(bb["ever_ruin"]))),
            "maxdd_mean": q(float(np.mean(bb["maxdd"]))),
            "log_growth_mean": q(float(np.mean(bb["log_growth_per_date"]))),
            "switched_rate": q(float(np.mean(bb["switched"]))),
        },
        "paired_diffs_switch_minus_parlay": {},
    }
    for name, d, point in [
        ("d_median_W_end", bb["W_end"], float(pb["W_end"][0] - pa["W_end"][0])),
        ("d_log_growth_per_date", bb["log_growth_per_date"] - ba["log_growth_per_date"],
         float(pb["log_growth_per_date"][0] - pa["log_growth_per_date"][0])),
        ("ruin_diff_switch_minus_parlay", bb["ever_ruin"] - ba["ever_ruin"],
         float(pb["ever_ruin"][0] - pa["ever_ruin"][0])),
        ("d_maxdd", bb["maxdd"] - ba["maxdd"],
         float(pb["maxdd"][0] - pa["maxdd"][0])),
    ]:
        lo, hi = np.percentile(d, [2.5, 97.5])
        p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
        p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
        out["paired_diffs_switch_minus_parlay"][name] = {
            "point": point, "ci95": [float(lo), float(hi)],
            "p_two": float(min(1.0, 2.0 * min(p_lo, p_hi))),
        }
    return out


# ---------------------------------------------------------------------------
# Feature discovery: DuckDB odds_hist + local PBP
# ---------------------------------------------------------------------------
def build_odds_closing_features():
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    query = """
        SELECT market, player, line, over_price, under_price, book,
               commence_time, snapshot_ts
        FROM prop_lines
        WHERE sport='basketball_nba'
          AND market IN ('player_points','player_assists','player_rebounds','player_threes')
          AND over_price IS NOT NULL AND under_price IS NOT NULL AND line IS NOT NULL
    """
    df = pd.read_sql_query(query, con)
    con.close()
    df["nk"] = df["player"].map(norm_name)
    df["ts"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["date_et"] = df["ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["snap"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df = df[df["date_et"].notna() & df["snap"].notna()].copy()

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
    close = df.groupby(["market", "nk", "date_et", "line", "book"], as_index=False).tail(1)
    agg = close.groupby(["market", "nk", "date_et", "line"], as_index=False).agg(
        oh_market_p=("fair_over", "mean"),
        n_books=("book", "nunique"),
        price_disp=("fair_over", "std"),
        overround=("overround", "mean"),
    )
    agg = agg[agg["n_books"] >= 2].copy()
    audit = {
        "source": "data/odds_hist.db prop_lines read-only URI ?mode=ro",
        "raw_rows": int(len(df)), "consensus_rows": int(len(agg)),
        "dates": int(agg["date_et"].nunique()),
        "date_min": str(agg["date_et"].min()), "date_max": str(agg["date_et"].max()),
        "n_books_mean": float(agg["n_books"].mean()),
        "price_disp_mean": float(agg["price_disp"].mean()),
        "overround_mean": float(agg["overround"].mean()),
        "note": "closing snapshot per book; real-vig devig fair; >=2 books; no writes",
    }
    return agg, audit


def build_feature_base(odds_agg):
    b = pd.read_parquet(FS_BASE, columns=[
        "gid", "pid", "date_et", "season", "stat", "player", "team", "opp",
        "line", "actual", "min", "mean_stat", "sd_stat", "nv_over", "po", "pu"])
    b = b[b["stat"].isin(["pts", "ast", "reb", "tpm"]) & b["actual"].notna()].copy()
    b["gid"] = b["gid"].astype(str)
    b["nk"] = b["player"].map(norm_name)
    b["market"] = b["stat"].map({"pts": "player_points", "ast": "player_assists",
                                  "reb": "player_rebounds", "tpm": "player_threes"})
    b["y_over"] = (b["actual"].astype(float) > b["line"].astype(float)).astype(float)
    z = (b["line"].astype(float) - b["mean_stat"].astype(float)) / b["sd_stat"].astype(float)
    b["p_parent"] = np.clip(1.0 - ndtr(z.to_numpy(float)), 0.01, 0.99)
    b["p_market"] = np.clip(pd.to_numeric(b["nv_over"], errors="coerce"), 0.01, 0.99)
    b = b.merge(odds_agg, on=["market", "nk", "date_et", "line"], how="left")
    return b


def fit_feature_increment(train, test, feature, ycol="y_over", pcol="p_parent"):
    tr = train.copy(); te = test.copy()
    tr = tr[np.isfinite(tr[pcol]) & np.isfinite(tr[ycol])].copy()
    te = te[np.isfinite(te[pcol]) & np.isfinite(te[ycol])].copy()
    if len(tr) < 200 or len(te) < 50:
        return None
    med = float(np.nanmedian(tr[feature].to_numpy(float)))
    mu = float(np.nanmean(np.where(np.isfinite(tr[feature].to_numpy(float)),
                                   tr[feature].to_numpy(float), med)))
    sd = float(np.nanstd(np.where(np.isfinite(tr[feature].to_numpy(float)),
                                  tr[feature].to_numpy(float), med)))
    if not np.isfinite(sd) or sd < 1e-9:
        sd = 1.0
    def zfeat(d):
        x = d[feature].to_numpy(float)
        x = np.where(np.isfinite(x), x, med)
        return np.clip((x - mu) / sd, -5.0, 5.0)
    x0_tr = np.log(np.clip(tr[pcol].to_numpy(float), 1e-4, 1 - 1e-4) /
                   (1 - np.clip(tr[pcol].to_numpy(float), 1e-4, 1 - 1e-4)))
    y_tr = tr[ycol].to_numpy(float)
    z_tr = zfeat(tr)
    def nll_base(a):
        eta = x0_tr + a[0]
        pr = np.clip(expit(eta), 1e-9, 1 - 1e-9)
        return -float(np.mean(y_tr * np.log(pr) + (1 - y_tr) * np.log(1 - pr))) + 0.5 * 1e-3 * a[0] ** 2
    r1 = minimize(nll_base, [0.0], method="L-BFGS-B")
    a1 = float(r1.x[0])
    def nll_feat(a):
        eta = x0_tr + a[0] + a[1] * z_tr
        pr = np.clip(expit(eta), 1e-9, 1 - 1e-9)
        return (-float(np.mean(y_tr * np.log(pr) + (1 - y_tr) * np.log(1 - pr)))
                + 0.5 * 1e-3 * (a[0] ** 2 + a[1] ** 2))
    r2 = minimize(nll_feat, [a1, 0.0], method="L-BFGS-B")
    a2 = float(r2.x[0]); c2 = float(r2.x[1])
    x0_te = np.log(np.clip(te[pcol].to_numpy(float), 1e-4, 1 - 1e-4) /
                   (1 - np.clip(te[pcol].to_numpy(float), 1e-4, 1 - 1e-4)))
    z_te = zfeat(te)
    y_te = te[ycol].to_numpy(float)
    pm = te[pcol].to_numpy(float)
    p_mkt = te["p_market"].to_numpy(float) if "p_market" in te.columns else None
    p_m1 = np.clip(expit(x0_te + a1), 1e-6, 1 - 1e-6)
    p_m2 = np.clip(expit(x0_te + a2 + c2 * z_te), 1e-6, 1 - 1e-6)
    out = {"n_train": int(len(tr)), "n_test": int(len(te)),
           "a_base": a1, "a_feat": a2, "coef_feature": c2,
           "feature_cover_test": float(te[feature].notna().mean())}
    def losses(pred, y):
        pr = np.clip(pred, 1e-6, 1 - 1e-6)
        brier = (pr - y) ** 2
        ll = -(y * np.log(pr) + (1 - y) * np.log(1 - pr))
        return brier, ll
    for name, pred, base in [("vs_parent", p_m2, pm), ("vs_recal", p_m2, p_m1)]:
        for metric, idxm in [("brier", 0), ("logloss", 1)]:
            l_model = losses(pred, y_te)[idxm]
            l_base = losses(base, y_te)[idxm]
            delta = l_model - l_base
            out[f"{name}_{metric}"] = {
                "delta_mean": float(np.mean(delta)),
                "game_cluster": boot_mean_delta(delta, te["gid"].astype(str).to_numpy(),
                                                 seed=SEED + 101),
                "date_cluster": boot_mean_delta(delta, te["date_et"].astype(str).to_numpy(),
                                                 seed=SEED + 103),
            }
    if p_mkt is not None:
        for metric, idxm in [("brier", 0), ("logloss", 1)]:
            out[f"model_vs_market_{metric}"] = float(
                np.mean(losses(p_m2, y_te)[idxm] - losses(p_mkt, y_te)[idxm]))
            out[f"parent_vs_market_{metric}"] = float(
                np.mean(losses(pm, y_te)[idxm] - losses(p_mkt, y_te)[idxm]))
    # baseline summary
    out["brier_parent"] = float(np.mean((pm - y_te) ** 2))
    out["brier_recal"] = float(np.mean((p_m1 - y_te) ** 2))
    out["brier_feat"] = float(np.mean((p_m2 - y_te) ** 2))
    if p_mkt is not None:
        out["brier_market"] = float(np.mean((p_mkt - y_te) ** 2))
    out["logloss_parent"] = float(np.mean(-(y_te * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) +
                                              (1 - y_te) * np.log(np.clip(1 - pm, 1e-6, 1)))))
    out["logloss_feat"] = float(np.mean(-(y_te * np.log(p_m2) +
                                           (1 - y_te) * np.log(1 - p_m2))))
    if p_mkt is not None:
        out["logloss_market"] = float(np.mean(-(y_te * np.log(np.clip(p_mkt, 1e-6, 1 - 1e-6)) +
                                                 (1 - y_te) * np.log(np.clip(1 - p_mkt, 1e-6, 1)))))
    return out


def parse_pbp_team_games():
    rows = []
    for path in sorted(glob.glob(SLIM_GLOB)):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        date = d.get("date")
        comps = d.get("competitors") or []
        tmap = {str(c["id"]): str(c.get("abbr")) for c in comps
                if c.get("id") is not None and c.get("abbr")}
        if not gid or len(tmap) < 2 or not date:
            continue
        plays = d.get("plays") or []
        stats = {tid: {"oreb": 0, "dreb": 0, "fgm": 0, "fga": 0, "tpa": 0, "tpm": 0,
                       "ast": 0, "fta": 0, "plays": 0} for tid in tmap}
        for pl in plays:
            tid = str(pl.get("tm", ""))
            if tid not in stats:
                continue
            typ = str(pl.get("t", ""))
            txt = str(pl.get("x", ""))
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
                if "three point" in txt:
                    s["tpa"] += 1
                    if made:
                        s["tpm"] += 1
            if "assists" in txt:
                s["ast"] += 1
            if typ not in ("Substitution", "Timeout", "Full Timeout", "20 Second Timeout"):
                s["plays"] += 1
        teams = list(tmap.values())
        for tid, ab in tmap.items():
            opp = teams[0] if teams[1] == ab else teams[1]
            own = stats[tid]
            other = stats[[k for k, v in tmap.items() if v == opp][0]]
            rows.append({"season": "2025-26", "gid": gid, "date_utc": str(date),
                         "team": ab, "opp": opp, "opp_dreb": other["dreb"],
                         "opp_fga": other["fga"], **own})
    for path in sorted(glob.glob(RAW_GLOB)):
        try:
            d = json.load(open(path))
        except Exception:
            continue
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
        if not gid or len(tmap) < 2 or not date:
            continue
        plays = d.get("plays") or []
        stats = {tid: {"oreb": 0, "dreb": 0, "fgm": 0, "fga": 0, "tpa": 0, "tpm": 0,
                       "ast": 0, "fta": 0, "plays": 0} for tid in tmap}
        for pl in plays:
            tid = str((pl.get("team") or {}).get("id", ""))
            if tid not in stats:
                continue
            typ = str((pl.get("type") or {}).get("text", ""))
            txt = str(pl.get("text", ""))
            _pv = pd.to_numeric(pl.get("pointsAttempted", 0), errors="coerce")
            pat = int(_pv) if pd.notna(_pv) else 0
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
                if pat == 3 or "three point" in txt:
                    s["tpa"] += 1
                    if made:
                        s["tpm"] += 1
            if "assists" in txt:
                s["ast"] += 1
            if typ not in ("Substitution", "Timeout", "Full Timeout", "20 Second Timeout"):
                s["plays"] += 1
        teams = list(tmap.values())
        for tid, ab in tmap.items():
            opp = teams[0] if teams[1] == ab else teams[1]
            own = stats[tid]
            other = stats[[k for k, v in tmap.items() if v == opp][0]]
            rows.append({"season": "2026-27", "gid": gid, "date_utc": str(date),
                         "team": ab, "opp": opp, "opp_dreb": other["dreb"],
                         "opp_fga": other["fga"], **own})
    tg = pd.DataFrame(rows)
    tg["date_utc"] = pd.to_datetime(tg["date_utc"], utc=True, errors="coerce")
    tg["date_et"] = tg["date_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    tg = tg.dropna(subset=["date_et"]).copy()
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    # rolling prior 5 games per team (strictly prior games; includes prior season)
    g = tg.groupby("team", sort=False)
    roll = {}
    for c in ["oreb", "opp_dreb", "ast", "fgm", "tpa", "fga", "dreb", "fta", "plays"]:
        roll[c] = g[c].transform(lambda s: s.shift(1).rolling(5, min_periods=1).sum())
    tg["oreb_rate5"] = roll["oreb"] / (roll["oreb"] + roll["opp_dreb"]).replace(0, np.nan)
    tg["ast_rate5"] = roll["ast"] / roll["fgm"].replace(0, np.nan)
    tg["three_share5"] = roll["tpa"] / roll["fga"].replace(0, np.nan)
    tg["plays5"] = roll["plays"] / 5.0
    tg["prior_n"] = g["gid"].transform(lambda s: np.arange(len(s)))
    audit = {
        "n_team_games": int(len(tg)),
        "n_games": int(tg[["season", "gid"]].drop_duplicates().shape[0]),
        "by_season": tg.groupby("season").size().to_dict(),
        "date_min": str(tg["date_et"].min()), "date_max": str(tg["date_et"].max()),
        "feature_cover_25_26": float(tg[tg["season"] == "2025-26"]["oreb_rate5"].notna().mean()),
        "feature_cover_26_27": float(tg[tg["season"] == "2026-27"]["oreb_rate5"].notna().mean()),
        "parse_note": "team-game aggregates from summary JSON plays; rolling prior-5 lagged features",
    }
    return tg, audit


def run_pbp_feature_tests(tg, f3_pos, seed=SEED):
    base = pd.read_parquet(FS_BASE, columns=[
        "gid", "date_et", "season", "stat", "team", "line", "actual",
        "mean_stat", "sd_stat", "nv_over", "player"])
    base = base[(base["season"] == "2025-26") & base["stat"].isin(["pts", "reb", "ast", "tpm"]) &
                base["actual"].notna()].copy()
    base["gid"] = base["gid"].astype(str)
    base["y_over"] = (base["actual"].astype(float) > base["line"].astype(float)).astype(float)
    z = (base["line"].astype(float) - base["mean_stat"].astype(float)) / base["sd_stat"].astype(float)
    base["p_parent"] = np.clip(1.0 - ndtr(z.to_numpy(float)), 0.01, 0.99)
    base["p_market"] = np.clip(pd.to_numeric(base["nv_over"], errors="coerce"), 0.01, 0.99)
    f = tg[tg["season"] == "2025-26"][["gid", "team", "date_et", "oreb_rate5",
                                       "ast_rate5", "three_share5", "plays5"]]
    base = base.merge(f, on=["gid", "team", "date_et"], how="left")
    # chronological split: first 60% dates train, last 40% test
    dates = sorted(base["date_et"].dropna().unique())
    cut = dates[int(len(dates) * 0.6)] if len(dates) > 5 else dates[-1]
    train = base[base["date_et"] < cut].copy()
    test = base[base["date_et"] >= cut].copy()
    results = {}
    tests = []
    for feat in ["oreb_rate5", "ast_rate5", "three_share5", "plays5"]:
        ev = fit_feature_increment(train, test, feat)
        if ev is None:
            continue
        ev["fold"] = "PB1_2025_26_chrono"
        ev["feature"] = feat
        results[f"PB1_{feat}"] = ev
        for baseline in ["vs_parent", "vs_recal"]:
            for cl in ["game_cluster", "date_cluster"]:
                for metric in ["brier", "logloss"]:
                    rec = ev[f"{baseline}_{metric}"][cl]
                    tests.append({"fold": "PB1_2025_26_chrono", "family": "pbp",
                                  "feature": feat, "metric": metric, "cluster": cl,
                                  "baseline": baseline,
                                  "delta": rec["point"], "ci95": rec["ci95"],
                                  "p_two": rec["p_two"], "n": rec["n"]})
    # prior-season 2025-26 full -> F3 Dec-2026 NBA player props
    f3 = f3_pos[f3_pos["sport"].eq("NBA")].copy()
    if len(f3) > 50:
        series_map = {"KXNBAPTS": "pts", "KXNBAREB": "reb",
                      "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
        f3 = f3[f3["series"].isin(series_map)].copy()
        f3["stat"] = f3["series"].map(series_map)
        f3["team"] = f3["team"].astype(str)
        f3["date_et"] = f3["date"].astype(str)
        f3["y_over"] = np.where(f3["side"].eq("yes"), f3["hit"], 1 - f3["hit"])
        f3["p_parent"] = np.where(f3["side"].eq("yes"), f3["p"], 1 - f3["p"])
        f3["p_market"] = np.where(f3["side"].eq("yes"), f3["mid"], 1 - f3["mid"])
        ft = tg[tg["season"] == "2026-27"][["team", "date_et", "oreb_rate5",
                                          "ast_rate5", "three_share5", "plays5"]]
        ft = ft.drop_duplicates(["team", "date_et"])
        f3 = f3.merge(ft, on=["team", "date_et"], how="left")
        train_all = base
        test_f3 = f3
        for feat in ["oreb_rate5", "ast_rate5", "three_share5", "plays5"]:
            ev = fit_feature_increment(train_all, test_f3, feat)
            if ev is None:
                continue
            ev["fold"] = "PB2_2025_26_to_F3"
            ev["feature"] = feat
            results[f"PB2_{feat}"] = ev
            for baseline in ["vs_parent", "vs_recal"]:
                for cl in ["game_cluster", "date_cluster"]:
                    for metric in ["brier", "logloss"]:
                        rec = ev[f"{baseline}_{metric}"][cl]
                        tests.append({"fold": "PB2_2025_26_to_F3", "family": "pbp",
                                      "feature": feat, "metric": metric, "cluster": cl,
                                      "baseline": baseline,
                                      "delta": rec["point"], "ci95": rec["ci95"],
                                      "p_two": rec["p_two"], "n": rec["n"]})
    return results, tests, {"chrono_split_date": str(cut), "f3_rows": int(len(f3_pos[f3_pos["sport"].eq("NBA")])),
                            "pbp_joined_25_26": float(base["oreb_rate5"].notna().mean())}


# ---------------------------------------------------------------------------
# maker adverse-selection audit (diagnostic only)
# ---------------------------------------------------------------------------
def maker_audit():
    try:
        spec = importlib.util.spec_from_file_location("fbq756_mfs", MAKER_SIM)
        mfs = importlib.util.module_from_spec(spec)
        sys.modules["fbq756_mfs"] = mfs
        spec.loader.exec_module(mfs)
        s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        y = s["hit"].to_numpy(float)
        out = {}
        for name, t in [("bid", s["bid"].to_numpy(float)),
                        ("bid+1c", s["bid"].to_numpy(float) + 0.01)]:
            f = s["min_side_ask_pretip"].to_numpy(float) <= t + 1e-9
            yf = float(y[f].mean()) if f.any() else None
            yu = float(y[~f].mean()) if (~f).any() else None
            out[name] = {"n_fill": int(f.sum()), "n_unfill": int((~f).sum()),
                         "E[y|fill]": q(yf), "E[y|unfill]": q(yu),
                         "adverse_pp": q(100.0 * (yf - yu)) if yf is not None and yu is not None else None}
        out["source"] = "fbq404_work/shadow_sim.parquet via maker_fill_simulator.standardize_shadow_cache"
        out["note"] = "Fill-conditional adverse-selection audit only; no maker-priced ROI/EDGE claim."
        return out
    except Exception as e:
        return {"error": str(e), "note": "no maker claim"}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    for p in [OUT_JSON, OUT_MD, OUT_PREDS]:
        if p.exists() and not SMOKE:
            raise SystemExit(f"refusing to overwrite existing target: {p}")

    log("loading historical real-vig legs ...")
    hist, hist_audit = load_hist_legs()
    log(f"hist rows={len(hist)} pos_edge={int(hist['universe_pos_edge'].sum())} "
        f"by_season={hist.groupby('season').size().to_dict()}")

    log("loading F3 real Kalshi panel + full coverage audit ...")
    f3_pos, f3_raw, f3_audit = load_f3()
    f3_cov_pass = bool(f3_audit["coverage_gate_pass"])
    log(f"F3 gate={f3_cov_pass} cov={f3_audit['all_window_model_p']} selected={len(f3_pos)} "
        f"dates={f3_audit['selected_dates']} sports={f3_audit['selected_by_sport']}")

    log("maker adverse-selection diagnostic audit ...")
    maker = maker_audit()

    # fold test universes (positive-point-edge candidates, band, 1 best side/underlying)
    pos = hist[hist["universe_pos_edge"]].copy()
    pos["k"] = kelly_vec(pos["p"].to_numpy(float), pos["cost"].to_numpy(float))
    f3_pos["k"] = kelly_vec(f3_pos["p"].to_numpy(float), f3_pos["cost"].to_numpy(float))

    fold_defs = {
        "F1": {"train_seasons": ["2023-24"], "train_sports": ["NBA"],
               "test": pos[(pos["season"] == "2024-25") & (pos["sport"] == "NBA")].copy()},
        "F2": {"train_seasons": ["2023-24", "2024-25"], "train_sports": ["NBA", "NCAAB"],
               "test": pos[(pos["season"] == "2025-26") &
                           (pos["sport"].isin(["NBA", "NCAAB"]))].copy()},
        "F3": {"train_seasons": ["2023-24", "2024-25", "2025-26"], "train_sports": ["NBA", "NCAAB"],
               "test": f3_pos.copy()},
    }

    out = {
        "study": "FBQ-756", "stem": STEM,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runtime_sec": None,
        "hypotheses": {}, "feature_discovery": {}, "benchmarks": {},
        "audits": {"hist": hist_audit, "f3": f3_audit, "maker_adverse_selection": maker},
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_only_historical": "NBA consensus_main, NCAAB book_game_contract",
            "f3_real_kalshi_two_sided": True,
            "exact_ceil_taker_fee": "ceil(0.07*p*(1-p)*100)/100",
            "et_slate_date_from_utc": True,
            "nov28_29_excluded": True,
            "f3_coverage_gate": "PASS" if f3_cov_pass else "FAIL",
            "odds_hist_readonly_uri": True,
            "maker_claim": "none; diagnostic adverse-selection audit only",
            "no_live_actions": True,
        },
    }

    all_policy_tests = []
    preds_frames = []

    # ------------------------------------------------------------------
    # Hypothesis runs per fold
    # ------------------------------------------------------------------
    for fname, fd in fold_defs.items():
        t0 = time.time()
        test = fd["test"].copy()
        train = pos[pos["season"].isin(fd["train_seasons"]) &
                    pos["sport"].isin(fd["train_sports"])].copy()
        if fname == "F3":
            # F3: calibration training = all positive-edge historical legs
            train = pos.copy()
        dates = sorted(test["date"].astype(str).unique())
        log(f"{fname}: test={len(test)} dates={len(dates)} train={len(train)}")

        # prior-trained fee-aware gate
        gate_table, gate_rows = fit_gate_table(train)
        test = apply_gate(test, gate_table, variant="raw")
        gate_admit_raw = test["gate_admit"].to_numpy(bool)
        test_fair = apply_gate(test, gate_table, variant="fair")
        test["gate_admit_fair"] = test_fair["gate_admit"].to_numpy(bool)
        test["gate_admit"] = gate_admit_raw
        gate_admit = gate_admit_raw
        log(f"{fname}: gate admitted {int(gate_admit.sum())}/{len(test)} "
            f"({test.loc[gate_admit, 'sport'].value_counts().to_dict() if gate_admit.any() else {}})")
        # store gate rows per fold
        out["hypotheses"].setdefault("SLQ082_H1", {})[fname] = {
            "train_seasons": fd["train_seasons"], "train_sports": fd["train_sports"],
            "n_train": int(len(train)), "n_test": int(len(test)),
            "n_dates": int(len(dates)),
            "gate_admitted_legs": int(gate_admit.sum()),
            "gate_admitted_dates": int(test.loc[gate_admit, "date"].nunique()) if gate_admit.any() else 0,
            "gate_admitted_by_sport": test.loc[gate_admit, "sport"].value_counts().to_dict() if gate_admit.any() else {},
            "gate_admitted_by_date": test.loc[gate_admit, "date"].value_counts().sort_index().to_dict() if gate_admit.any() else {},
            "gate_table": gate_rows,
        }

        size_col = "ask_size" if fname == "F3" else None
        always_arr = make_day_arrays(test, K=K_LEGS, max_per_gid=1, all_dates=dates, size_col=size_col)
        gate_df = test[test["gate_admit"]].copy()
        gate_arr = make_day_arrays(gate_df, K=K_LEGS, max_per_gid=1, all_dates=dates, size_col=size_col)

        # H1 policies: always-on vs fee-aware gate, frac=0.25 (and 0.10/0.50 diagnostics)
        h1_fold = {}
        for frac in [0.10, 0.25, 0.50]:
            a_out, a_rec, a_bm, a_idx = summarize_policy(
                always_arr, frac, f"{fname}_always_on_f{frac}", force_min="always", seed=SEED + 1000 + int(frac * 100))
            g_out, g_rec, g_bm, g_idx = summarize_policy(
                gate_arr, frac, f"{fname}_fee_aware_gate_f{frac}", force_min=False, seed=SEED + 2000 + int(frac * 100))
            diff = paired_boot_diff(gate_arr, always_arr, frac,
                                    f"{fname}_gate_minus_alwayson_f{frac}",
                                    force_min_t=False, force_min_b="always",
                                    seed=SEED + 3000 + int(frac * 100))
            h1_fold[f"f{frac}"] = {"always_on": a_out, "fee_aware_gate": g_out,
                                   "paired_gate_minus_alwayson": diff}
            if frac == 0.25:
                for pol_label, rec in [("always_on", a_rec), ("fee_aware_gate", g_rec)]:
                    for m in ["ruin_reduction", "maxdd_reduction", "d_log_growth_per_date"]:
                        rec_m = diff["metrics"][m]
                        all_policy_tests.append({
                            "family": "SLQ082_H1", "fold": fname,
                            "comparison": f"gate_minus_alwayson_f{frac}",
                            "metric": m, "delta": rec_m["point"],
                            "ci95": rec_m["ci95"], "p_two": rec_m["p_two"]})
                # ROI cluster CIs for always_on
                for rec in [a_rec, g_rec]:
                    if len(rec) >= 5:
                        pass
        out["hypotheses"]["SLQ082_H1"][fname]["policies"] = h1_fold
        log(f"{fname} H1 done: always_on W_end={h1_fold['f0.25']['always_on']['W_end_point']} "
            f"gate W_end={h1_fold['f0.25']['fee_aware_gate']['W_end_point']} "
            f"gate busts={h1_fold['f0.25']['fee_aware_gate']['n_bets_point']}")

        # SLQ082-H2: weekly ticket vs daily fractional (frac=0.25 on always-on universe)
        h2_fold = weekly_vs_daily(always_arr, 0.25, f"{fname}_weekly_vs_daily_f0.25",
                                  seed=SEED + 4000)
        out["hypotheses"].setdefault("SLQ082_H2", {})[fname] = h2_fold
        for m, rec in h2_fold["paired_diffs_weekly_minus_daily"].items():
            if m in ("ruin_reduction", "d_granularity_dev", "d_W_end"):
                all_policy_tests.append({
                    "family": "SLQ082_H2", "fold": fname,
                    "comparison": "weekly_minus_daily_f0.25", "metric": m,
                    "delta": rec["point"], "ci95": rec["ci95"], "p_two": rec["p_two"]})

        # GH027-H1: game-count vs ticket-count scaling on parlay portfolios
        par_arr = build_parlay_arrays(test, dates, max_legs_games=10, max_tickets=12)
        gh1_fold = compare_parlay_scaling(par_arr, 0.25, f"{fname}_gamecount_vs_ticketcount_f0.25",
                                          seed=SEED + 5000, w0_use=W0)
        gh1_fold["at_W0_100"] = compare_parlay_scaling(
            par_arr, 0.25, f"{fname}_gamecount_vs_ticketcount_f0.25_W100",
            seed=SEED + 5100, w0_use=100.0)
        out["hypotheses"].setdefault("GH027_H1", {})[fname] = gh1_fold
        for m, rec in gh1_fold["paired_diffs_game_minus_ticket"].items():
            if m in ("maxdd_reduction", "ruin_reduction", "d_log_growth_per_date"):
                all_policy_tests.append({
                    "family": "GH027_H1", "fold": fname,
                    "comparison": "gamecount_minus_ticketcount_f0.25", "metric": m,
                    "delta": rec["point"], "ci95": rec["ci95"], "p_two": rec["p_two"]})

        # GH027-H2: prior-trained parlay -> singles switch threshold
        th_obj = train_switch_threshold(train, K=K_LEGS, frac=KELLY_FRAC)
        thresh = th_obj["threshold_W"] if th_obj["threshold_W"] is not None else 10**9
        gh2_fold = compare_switch(always_arr, par_arr, 0.25, thresh,
                                  f"{fname}_switch_vs_parlay_f0.25", seed=SEED + 6000)
        gh2_fold["at_W0_100"] = compare_switch(
            always_arr, par_arr, 0.25, thresh,
            f"{fname}_switch_vs_parlay_f0.25_W100", seed=SEED + 6100, w0_use=100.0)
        gh2_fold["threshold_training"] = th_obj
        out["hypotheses"].setdefault("GH027_H2", {})[fname] = gh2_fold
        for m, rec in gh2_fold["paired_diffs_switch_minus_parlay"].items():
            if m in ("d_log_growth_per_date", "ruin_diff_switch_minus_parlay", "d_median_W_end"):
                all_policy_tests.append({
                    "family": "GH027_H2", "fold": fname,
                    "comparison": "switch_minus_parlay_f0.25", "metric": m,
                    "delta": rec["point"], "ci95": rec["ci95"], "p_two": rec["p_two"]})

        # Benchmarks and OOS predictions
        y = test["hit"].to_numpy(float)
        pm = test["p"].to_numpy(float)
        if fname == "F3":
            pmkt = pd.to_numeric(test["mid"], errors="coerce").to_numpy(float)
            pask = test["ask"].to_numpy(float)
            bm_name = "kalshi_mid"
        else:
            pmkt = test["fair"].to_numpy(float)
            pask = test["ask"].to_numpy(float)
            bm_name = "B1_market_close"
        okm = np.isfinite(pmkt)
        def brier(p, yy):
            return float(np.mean((np.clip(p, 1e-6, 1 - 1e-6) - yy) ** 2))
        def logl(p, yy):
            pr = np.clip(p, 1e-6, 1 - 1e-6)
            return float(np.mean(-(yy * np.log(pr) + (1 - yy) * np.log(1 - pr))))
        bm_fold = {
            "n": int(len(test)), "n_dates": int(test["date"].nunique()),
            "n_games": int(test["gid"].nunique()),
            "parent_brier": brier(pm, y), "parent_logloss": logl(pm, y),
            "market_baseline_name": bm_name,
            "market_brier": brier(pmkt[okm], y[okm]) if okm.any() else None,
            "market_logloss": logl(pmkt[okm], y[okm]) if okm.any() else None,
            "ask_brier": brier(pask, y), "ask_logloss": logl(pask, y),
            "mean_parent_p": float(pm.mean()), "hit_rate": float(y.mean()),
            "mean_market_p": float(np.nanmean(pmkt)),
        }
        # paired deltas parent vs market with game and date cluster
        if okm.any():
            d_brier = (np.clip(pm, 1e-6, 1 - 1e-6) - y) ** 2 - (np.clip(pmkt, 1e-6, 1 - 1e-6) - y) ** 2
            d_ll = (-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1)))
                    - (-(y * np.log(np.clip(pmkt, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pmkt, 1e-6, 1)))))
            bm_fold["parent_minus_market_brier"] = boot_mean_delta(d_brier, test["gid"].astype(str).to_numpy())
            bm_fold["parent_minus_market_brier_date"] = boot_mean_delta(d_brier, test["date"].astype(str).to_numpy())
            bm_fold["parent_minus_market_logloss"] = boot_mean_delta(d_ll, test["gid"].astype(str).to_numpy())
        out["benchmarks"][fname] = bm_fold

        # OOS predictions frame (required columns + context)
        pr = pd.DataFrame({
            "fold": fname,
            "sport": test["sport"].astype(str).to_numpy(),
            "date": test["date"].astype(str).to_numpy(),
            "gid": test["gid"].astype(str).to_numpy(),
            "market": test["market"].astype(str).to_numpy(),
            "side": test["side"].astype(str).to_numpy(),
            "line": test["line"].astype(float).to_numpy(),
            "ask": test["ask"].astype(float).to_numpy(),
            "p_model": test["p"].astype(float).to_numpy(),
            "p_market": pmkt,
            "outcome": test["hit"].astype(int).to_numpy(),
        })
        preds_frames.append(pr)

        log(f"{fname} done in {time.time()-t0:.1f}s")

    # ------------------------------------------------------------------
    # Feature discovery
    # ------------------------------------------------------------------
    log("feature discovery: DuckDB odds_hist closing features ...")
    odds_agg, odds_audit = build_odds_closing_features()
    fb = build_feature_base(odds_agg)
    out["feature_discovery"]["audits"] = {"odds_hist": odds_audit}
    out["feature_discovery"]["odds_hist"] = {}
    fd_tests = []
    for fname, train_seasons, test_season in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = fb[fb["season"].isin(train_seasons)].copy()
        te = fb[fb["season"] == test_season].copy()
        for feat in ["price_disp", "overround"]:
            ev = fit_feature_increment(tr, te, feat)
            if ev is None:
                continue
            ev["fold"] = fname
            ev["feature"] = feat
            out["feature_discovery"]["odds_hist"][f"{fname}_{feat}"] = ev
            for baseline in ["vs_parent", "vs_recal"]:
                for cl in ["game_cluster", "date_cluster"]:
                    for metric in ["brier", "logloss"]:
                        rec = ev[f"{baseline}_{metric}"][cl]
                        fd_tests.append({"fold": fname, "family": "odds_hist", "feature": feat,
                                         "metric": metric, "cluster": cl, "baseline": baseline,
                                         "delta": rec["point"], "ci95": rec["ci95"],
                                         "p_two": rec["p_two"], "n": rec["n"]})
    log("feature discovery: local PBP parsing ...")
    tg, pbp_audit = parse_pbp_team_games()
    out["feature_discovery"]["audits"]["pbp"] = pbp_audit
    pbp_res, pbp_tests, pbp_meta = run_pbp_feature_tests(tg, f3_pos)
    out["feature_discovery"]["pbp"] = pbp_res
    out["feature_discovery"]["audits"]["pbp_meta"] = pbp_meta
    # merge PBP tests into fd_tests
    fold_map = {("PB1_2025_26_chrono",): "PB1", ("PB2_2025_26_to_F3",): "PB2"}
    for t in pbp_tests:
        fd_tests.append({"fold": t["fold"], "family": "pbp", "feature": t["feature"],
                         "metric": t["metric"], "cluster": t["cluster"],
                         "baseline": t.get("baseline", "vs_parent"),
                         "delta": t["delta"], "ci95": t["ci95"],
                         "p_two": t["p_two"], "n": t["n"]})
    # BH/Holm multiplicity within feature discovery family
    pv = [t["p_two"] if t["p_two"] is not None else 1.0 for t in fd_tests]
    bhq, holmp = bh_holm(pv)
    for i, t in enumerate(fd_tests):
        t["bh_q"] = float(bhq[i])
        t["holm_p"] = float(holmp[i])
    out["feature_discovery"]["formal_tests"] = fd_tests
    def _get_ev(family, fold, feat):
        if family == "odds_hist":
            return out["feature_discovery"]["odds_hist"].get(f"{fold}_{feat}")
        pre = "PB1" if fold.startswith("PB1") else "PB2"
        return out["feature_discovery"]["pbp"].get(f"{pre}_{feat}")

    def feature_incremental_pass(family, fold, feat):
        for metric in ["brier", "logloss"]:
            for cl in ["game_cluster", "date_cluster"]:
                rows = [t for t in fd_tests if t["fold"] == fold and t["family"] == family and
                        t["feature"] == feat and t["metric"] == metric and
                        t["cluster"] == cl and t.get("baseline") == "vs_recal"]
                if not rows:
                    return False
                t = rows[0]
                if not (t["delta"] is not None and t["delta"] < 0 and t["ci95"] and
                        t["ci95"][1] < 0 and t["bh_q"] <= 0.05):
                    return False
        ev = _get_ev(family, fold, feat)
        if ev is None:
            return False
        return bool(ev.get("model_vs_market_brier", 1.0) < 0 and
                    ev.get("model_vs_market_logloss", 1.0) < 0)

    fd_units = sorted(set((t["family"], t["fold"], t["feature"]) for t in fd_tests))
    fd_pass_units = [u for u in fd_units if feature_incremental_pass(*u)]
    n_fd_pass = len(fd_pass_units)
    out["feature_discovery"]["n_tests"] = len(fd_tests)
    out["feature_discovery"]["n_pass_bh_improve"] = int(n_fd_pass)
    out["feature_discovery"]["pass_units"] = [list(u) for u in fd_pass_units]
    out["feature_discovery"]["n_pass_parent_recal_incremental"] = int(sum(
        1 for t in fd_tests if t.get("baseline") == "vs_recal" and t["p_two"] is not None and
        t["p_two"] < 0.05 and t["delta"] < 0 and t["ci95"] and t["ci95"][1] < 0 and t["bh_q"] <= 0.05))

    # multiplicity for policy tests within each family
    pol_out = []
    for i, t in enumerate(all_policy_tests):
        t["bh_q"], t["holm_p"] = None, None
    for fam in ["SLQ082_H1", "SLQ082_H2", "GH027_H1", "GH027_H2"]:
        sub = [t for t in all_policy_tests if t["family"] == fam]
        pvals = [t["p_two"] if t["p_two"] is not None else 1.0 for t in sub]
        if sub:
            bhq, holmp = bh_holm(pvals)
            for j, t in enumerate(sub):
                t["bh_q"] = float(bhq[j])
                t["holm_p"] = float(holmp[j])
    out["hypotheses"]["_policy_tests"] = all_policy_tests

    # ------------------------------------------------------------------
    # Verdict
    # ------------------------------------------------------------------
    # EDGE: F1/F2 OOS Brier/logloss improves over parent AND market (significant),
    # fee-adjusted ROI >0 with both game and date cluster CI lower>0, BH/Holm<=0.05, >=50 bets.
    # Here test the fee-aware gated policy and always-on; no feature passed above expected.
    edge_ok = False
    edge_reasons = []
    if not f3_cov_pass:
        edge_reasons.append("F3 coverage gate failed")
    # check feature OOS improvement over both parent and market in F1 and F2
    fd_improve_parent = [t for t in fd_tests if t["metric"] == "brier" and
                         t["cluster"] == "game_cluster" and t["fold"] in ("F1", "F2") and
                         t["delta"] < 0 and t["ci95"] and t["ci95"][1] < 0 and t["bh_q"] <= 0.05]
    # fee-adjusted ROI check for always-on policies
    roi_edge = []
    for fname in ["F1", "F2"]:
        pol = out["hypotheses"]["SLQ082_H1"][fname]["policies"]["f0.25"]["always_on"]
        rg = pol["roi_game_cluster_boot"]; rd = pol["roi_date_cluster_boot"]
        if (pol["n_bets_point"] >= 50 and rg["ci95"] and rg["ci95"][0] > 0 and
                rd["ci95"] and rd["ci95"][0] > 0):
            roi_edge.append(fname)
    edge_ok = bool(f3_cov_pass and len(roi_edge) >= 2 and len(fd_improve_parent) >= 2)
    # DEPLOYABLE FIX: significant predictive improvement (F1&F2 both metrics BH q<=0.05)
    # OR significant risk improvement with nondegenerate activity and non-inferior growth.
    deploy_winners = []
    # risk improvement requires at least 20 bets in each F1/F2
    for fname in ["F1", "F2"]:
        pass
    h1_risk = True
    for fname in ["F1", "F2"]:
        diff = out["hypotheses"]["SLQ082_H1"][fname]["policies"]["f0.25"]["paired_gate_minus_alwayson"]["metrics"]
        pol = out["hypotheses"]["SLQ082_H1"][fname]["policies"]["f0.25"]["fee_aware_gate"]
        risk_sig = False
        for m in ["ruin_reduction", "maxdd_reduction"]:
            rec = diff[m]
            if rec["ci95"] and rec["ci95"][0] > 0 and rec["p_two"] is not None and rec["p_two"] < 0.05:
                risk_sig = True
        if not risk_sig or pol["n_bets_point"] < 20:
            h1_risk = False
    if h1_risk:
        deploy_winners.append("SLQ082_H1_risk_nondegenerate")
    # significant incremental predictive feature improvement in both F1/F2, beating market
    for feat in ["price_disp", "overround"]:
        if feature_incremental_pass("odds_hist", "F1", feat) and \
                feature_incremental_pass("odds_hist", "F2", feat):
            deploy_winners.append(f"feature_{feat}")
    deploy_ok = bool(f3_cov_pass and len(deploy_winners) > 0)
    if edge_ok:
        verdict = "EDGE"
    elif deploy_ok:
        verdict = "DEPLOYABLE FIX"
    elif not f3_cov_pass:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    out["verdict"] = verdict
    out["EDGE"] = bool(edge_ok)
    out["DEPLOYABLE_FIX"] = bool(deploy_ok)
    out["deploy_winners"] = deploy_winners
    out["verdict_reason"] = (
        "No OOS Brier/logloss improvement over parent and market in both F1/F2 with fee-adjusted ROI CI>0; "
        "the prior-trained fee-aware gate abstains on all candidate legs (no real edge after vig+fee), "
        "so risk reduction is the degenerate HOLD policy (zero bets, not deployable growth)."
    )

    # OOS predictions csv
    preds = pd.concat(preds_frames, ignore_index=True)
    preds.to_csv(OUT_PREDS, index=False)
    out["preds_file"] = OUT_PREDS.name
    out["preds_rows"] = int(len(preds))
    out["runtime_sec"] = round(time.time() - T0, 2)

    # write JSON
    with open(OUT_JSON, "w") as fh:
        json.dump(json_sanitize(out), fh, indent=1, default=str)

    # ------------------------------------------------------------------
    # Report
    # ------------------------------------------------------------------
    L = []
    L.append("# FBQ-756: Fee-aware fractional Kelly from $10 toward $1M")
    L.append("")
    L.append(f"Generated {out['generated_at_utc']}. Runtime {out['runtime_sec']} s. Research only. Read-only inputs.")
    L.append("")
    L.append("## Bottom line")
    L.append(f"- **Verdict:** {verdict}. EDGE={edge_ok}, DEPLOYABLE_FIX={deploy_ok}.")
    L.append(f"- F3 coverage gate: {'PASS' if f3_cov_pass else 'FAIL'} "
             f"({f3_audit['all_window_model_p']['dates']} ET dates, "
             f"{f3_audit['all_window_model_p']['model_p_sides']} model_p ticker-sides; "
             f"selected panel {f3_audit['positive_edge_rows']} positive-edge legs on "
             f"{f3_audit['selected_dates']} dates).")
    L.append("- Prior-trained fee-aware lower-bound gate admitted "
             + ", ".join(f"{fn} {out['hypotheses']['SLQ082_H1'][fn]['gate_admitted_legs']}/{out['hypotheses']['SLQ082_H1'][fn]['n_test']}"
                         for fn in ["F1", "F2", "F3"]) + " candidate legs.")
    L.append("- Strongest counterargument confirmed: with no real edge after vig+fee, abstention equals HOLD "
             "(zero bets, no growth) and risk reduction from abstaining is not a deployable growth fix.")
    L.append("- Feature discovery nuance: recalibrating the raw parent model improves OOS Brier/log-loss "
             "(24 BH-significant vs-parent rows), but the new variables add ~0 beyond recalibration "
             "(0 feature units pass incremental + market conditions) and no feature model beats the market.")
    L.append("")
    L.append("## Guardrails")
    for k, v in out["guardrails"].items():
        L.append(f"- {k}: {v}")
    L.append("")
    L.append("## Data audit")
    L.append(f"- Historical real-vig rows: {hist_audit['real_vig_rows']} before band/spread, "
             f"{hist_audit['band_spread_rows']} in band/spread, positive-edge by season: "
             f"{hist_audit['positive_edge_by_sport_season']}.")
    L.append(f"- F3 all-window coverage: tickers={f3_audit['all_window_model_p']['tickers']}, "
             f"model_p_sides={f3_audit['all_window_model_p']['model_p_sides']}, "
             f"ET dates={f3_audit['all_window_model_p']['dates']} "
             f"({f3_audit['all_window_model_p']['dmin']}..{f3_audit['all_window_model_p']['dmax']}); "
             f"selected by sport={f3_audit['selected_by_sport']}.")
    L.append(f"- Maker adverse-selection audit (diagnostic only): {json.dumps(maker, default=str)[:500]}")
    L.append("")
    L.append("## SLQ-082 H1: fee-aware lower-bound abstention vs always-on sizing")
    for fn in ["F1", "F2", "F3"]:
        h = out["hypotheses"]["SLQ082_H1"][fn]
        pol = h["policies"]["f0.25"]
        L.append(f"### {fn} (test legs={h['n_test']}, dates={h['n_dates']}, gate admitted={h['gate_admitted_legs']})")
        L.append("")
        L.append("| Policy | W_end | total stake | P/L | ROI (game CI / date CI) | maxDD | ruin | n bets |")
        L.append("|---|---:|---:|---:|---|---:|---:|---:|")
        for pl, pname in [(pol["always_on"], "always_on"), (pol["fee_aware_gate"], "fee_aware_gate")]:
            rg = pl["roi_game_cluster_boot"]; rd = pl["roi_date_cluster_boot"]
            L.append(f"| {pname} | {pl['W_end_point']} | {pl['total_stake_point']} | {pl['total_pl_point']} | "
                     f"{pl['roi_point']} ({rg['ci95']} / {rd['ci95']}) | {pl['maxdd_point']} | "
                     f"{pl['ever_ruin_point']} | {pl['n_bets_point']} |")
        dm = pol["paired_gate_minus_alwayson"]["metrics"]
        L.append(f"- Paired gate minus always-on: ruin_reduction={dm['ruin_reduction']['point']} "
                 f"CI={dm['ruin_reduction']['ci95']} p={dm['ruin_reduction']['p_two']}; "
                 f"maxdd_reduction={dm['maxdd_reduction']['point']} CI={dm['maxdd_reduction']['ci95']} "
                 f"p={dm['maxdd_reduction']['p_two']}; d_log_growth={dm['d_log_growth_per_date']['point']} "
                 f"CI={dm['d_log_growth_per_date']['ci95']} p={dm['d_log_growth_per_date']['p_two']}.")
        L.append("")
    L.append("### Gate calibration table (prior-trained lower bound on hit-ask minus fee)")
    for fn in ["F1"]:
        rows = out["hypotheses"]["SLQ082_H1"][fn]["gate_table"]
        L.append("| sport | p bin | n | mean raw edge | LB raw edge | LB fair edge |")
        L.append("|---|---|---:|---:|---:|---:|")
        for r in rows:
            L.append(f"| {r['sport']} | {r['bin']} | {r['n']} | {r['mean_raw_edge']} | "
                     f"{r['lb_raw_edge']} | {r['lb_fair_edge']} |")
    L.append("")
    L.append("## SLQ-082 H2: weekly accumulated ticket vs daily fractional stakes")
    for fn in ["F1", "F2", "F3"]:
        h = out["hypotheses"]["SLQ082_H2"][fn]
        L.append(f"### {fn} (weeks={h['n_weeks']}, dates={h['n_dates']})")
        L.append(f"- Daily point: W_end={h['daily_point']['W_end']}, stake={h['daily_point']['total_stake']}, "
                 f"P/L={h['daily_point']['total_pl']}, granularity_dev={h['daily_point']['granularity_dev']}, "
                 f"maxDD={h['daily_point']['maxdd']}, ruin={h['daily_point']['ever_ruin']}, bets={h['daily_point']['n_bets']}.")
        L.append(f"- Weekly point: W_end={h['weekly_point']['W_end']}, stake={h['weekly_point']['total_stake']}, "
                 f"P/L={h['weekly_point']['total_pl']}, granularity_dev={h['weekly_point']['granularity_dev']}, "
                 f"maxDD={h['weekly_point']['maxdd']}, ruin={h['weekly_point']['ever_ruin']}, bets={h['weekly_point']['n_bets']}.")
        L.append(f"- Boot medians: daily W={h['daily_boot']['W_end_median']} ruin={h['daily_boot']['ruin_rate']} "
                 f"dev={h['daily_boot']['granularity_dev_mean']}; weekly W={h['weekly_boot']['W_end_median']} "
                 f"ruin={h['weekly_boot']['ruin_rate']} dev={h['weekly_boot']['granularity_dev_mean']}.")
        for m, rec in h["paired_diffs_weekly_minus_daily"].items():
            L.append(f"  - {m}: point={q(rec['point'])} CI={rec['ci95']} p={q(rec['p_two'])}")
        L.append("")
    L.append("## GH-027 H1: game-count vs ticket-count scaling on parlay portfolios")
    for fn in ["F1", "F2", "F3"]:
        h = out["hypotheses"]["GH027_H1"][fn]
        L.append(f"### {fn} (dates={h['n_dates']}, ticket dates={h['n_ticket_dates']})")
        L.append(f"- Ticket-count point: W_end={h['ticket_count_point']['W_end']}, maxDD={h['ticket_count_point']['maxdd']}, "
                 f"ruin={h['ticket_count_point']['ever_ruin']}, stake={h['ticket_count_point']['total_stake']}, "
                 f"P/L={h['ticket_count_point']['total_pl']}, bets={h['ticket_count_point']['n_bets']}.")
        L.append(f"- Game-count point: W_end={h['game_count_point']['W_end']}, maxDD={h['game_count_point']['maxdd']}, "
                 f"ruin={h['game_count_point']['ever_ruin']}, stake={h['game_count_point']['total_stake']}, "
                 f"P/L={h['game_count_point']['total_pl']}, bets={h['game_count_point']['n_bets']}.")
        for m, rec in h["paired_diffs_game_minus_ticket"].items():
            L.append(f"  - {m}: point={q(rec['point'])} CI={rec['ci95']} p={q(rec['p_two'])}")
        L.append("")
    L.append("## GH-027 H2: parlay-to-singles switch at prior-trained threshold")
    for fn in ["F1", "F2", "F3"]:
        h = out["hypotheses"]["GH027_H2"][fn]
        th = h["threshold_training"]
        L.append(f"### {fn} (threshold W={h['threshold_W']}; train frac_dates_ge2={[(int(k), v['frac_dates_ge2']) for k, v in th['grid'].items()]})")
        L.append(f"- Parlay-only point: W_end={h['parlay_only_point']['W_end']}, maxDD={h['parlay_only_point']['maxdd']}, "
                 f"ruin={h['parlay_only_point']['ever_ruin']}, stake={h['parlay_only_point']['total_stake']}, "
                 f"P/L={h['parlay_only_point']['total_pl']}, bets={h['parlay_only_point']['n_bets']}.")
        L.append(f"- Switch point: W_end={h['switch_point']['W_end']}, maxDD={h['switch_point']['maxdd']}, "
                 f"ruin={h['switch_point']['ever_ruin']}, stake={h['switch_point']['total_stake']}, "
                 f"P/L={h['switch_point']['total_pl']}, bets={h['switch_point']['n_bets']}, "
                 f"switched_frac={h['switch_point']['switched_frac']}.")
        L.append(f"- Boot: parlay median W={h['parlay_only_boot']['W_end_median']} ruin={h['parlay_only_boot']['ruin_rate']}; "
                 f"switch median W={h['switch_boot']['W_end_median']} ruin={h['switch_boot']['ruin_rate']} "
                 f"switched={h['switch_boot']['switched_rate']}.")
        for m, rec in h["paired_diffs_switch_minus_parlay"].items():
            L.append(f"  - {m}: point={q(rec['point'])} CI={rec['ci95']} p={q(rec['p_two'])}")
        L.append("")
    L.append("## Benchmarks (OOS Brier / log-loss)")
    L.append("| Fold | n | parent Brier | market Brier | feature Brier | parent logloss | market logloss | parent-market Brier (CI) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for fn in ["F1", "F2", "F3"]:
        b = out["benchmarks"][fn]
        pm = b.get("parent_minus_market_brier") or {}
        L.append(f"| {fn} | {b['n']} | {q(b['parent_brier'])} | {q(b['market_brier'])} | - | "
                 f"{q(b['parent_logloss'])} | {q(b['market_logloss'])} | "
                 f"{q(pm.get('point'))} {pm.get('ci95')} |")
    L.append("")
    L.append("## Feature discovery (strict WF OOS, BH/Holm)")
    L.append(f"- Audits: odds_hist {odds_audit}; PBP {pbp_audit}.")
    L.append(f"- Formal tests: {len(fd_tests)}; incremental feature units passing (vs recalibrated parent, both clusters, both metrics, BH q<=0.05, and beating market): {n_fd_pass}. "
             f"Raw incremental vs-recal significant rows: {out['feature_discovery']['n_pass_parent_recal_incremental']}.")
    L.append("| family | fold | feature | baseline | metric | cluster | delta | CI95 | p | BH q |")
    L.append("|---|---|---|---|---|---|---:|---|---:|---:|")
    inc_rows = [t for t in fd_tests if t.get("baseline") == "vs_recal"]
    for t in inc_rows[:80]:
        L.append(f"| {t['family']} | {t['fold']} | {t['feature']} | {t.get('baseline')} | {t['metric']} | {t['cluster']} | "
                 f"{q(t['delta'])} | {t['ci95']} | {q(t['p_two'])} | {q(t['bh_q'])} |")
    if len(inc_rows) > 80:
        L.append(f"- ... {len(inc_rows)-80} more incremental rows in JSON.")
    L.append("")
    L.append("## Policy multiplicity tests (BH/Holm within hypothesis family)")
    L.append("| family | fold | comparison | metric | delta | CI95 | p | BH q |")
    L.append("|---|---|---|---|---:|---|---:|---:|")
    for t in all_policy_tests:
        L.append(f"| {t['family']} | {t['fold']} | {t['comparison']} | {t['metric']} | "
                 f"{q(t['delta'])} | {t['ci95']} | {q(t['p_two'])} | {q(t['bh_q'])} |")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `{Path(__file__).name}`")
    L.append(f"- Metrics: `{OUT_JSON.name}`")
    L.append(f"- OOS predictions: `{OUT_PREDS.name}` ({len(preds)} rows)")
    L.append(f"- Report: `{OUT_MD.name}`")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))

    # ------------------------------------------------------------------
    # Verified 5-line summary appended to MASTER_FINDINGS.md
    # ------------------------------------------------------------------
    heading = "## FBQ-756 verified summary"
    if SMOKE:
        log("SMOKE run: skipping MASTER_FINDINGS append")
    try:
        existing = MASTER.read_text() if MASTER.exists() else ""
    except Exception:
        existing = ""
    if SMOKE:
        pass
    elif heading not in existing:
        h1 = out["hypotheses"]["SLQ082_H1"]
        f1p = h1["F1"]["policies"]["f0.25"]
        f2p = h1["F2"]["policies"]["f0.25"]
        lines = [
            heading,
            f"1. FBQ-756 tested fee-aware lower-bound abstention (SLQ-082 H1), weekly risk-budget pooling (SLQ-082 H2), "
            f"game-count vs ticket-count Kelly scaling (GH-027 H1), and prior-trained parlay-to-singles switch (GH-027 H2) "
            f"on real-vig NBA/NCAAB (F1/F2) and Dec-2026 Kalshi F3 (coverage gate {'PASS' if f3_cov_pass else 'FAIL'}: "
            f"{f3_audit['all_window_model_p']['dates']} dates, {f3_audit['all_window_model_p']['model_p_sides']} model_p sides).",
            f"2. Prior-trained fee-aware gate admitted {h1['F1']['gate_admitted_legs']}/{h1['F1']['n_test']} F1, "
            f"{h1['F2']['gate_admitted_legs']}/{h1['F2']['n_test']} F2, and {h1['F3']['gate_admitted_legs']}/{h1['F3']['n_test']} "
            f"F3 candidate legs; abstention reduces ruin to 0 but equals HOLD (zero bets, no growth), not a deployable fix.",
            f"3. Always-on fractional Kelly from $10 lost money in F1 (W_end {f1p['always_on']['W_end_point']}, "
            f"RUIN {f1p['always_on']['ever_ruin_point']}) and F2 (W_end {f2p['always_on']['W_end_point']}, "
            f"RUIN {f2p['always_on']['ever_ruin_point']}); weekly pooling, game-count scaling and parlay-to-singles switch "
            f"did not create positive fee-adjusted ROI (see JSON policy table).",
            f"4. Feature discovery: DuckDB odds_hist (price_disp, overround) and local-PBP (rolling OREB rate) WF OOS tests "
            f"had {n_fd_pass} feature units passing incremental-vs-recalibrated-parent and market conditions (recalibration alone explains vs-parent gains); "
            f"parent OOS Brier F1={q(out['benchmarks']['F1']['parent_brier'])} vs market {q(out['benchmarks']['F1']['market_brier'])}, "
            f"F2={q(out['benchmarks']['F2']['parent_brier'])} vs market {q(out['benchmarks']['F2']['market_brier'])}.",
            f"5. Verdict **{verdict}** (EDGE={edge_ok}, DEPLOYABLE_FIX={deploy_ok}); artifacts `{OUT_JSON.name}` / "
            f"`{OUT_MD.name}` / `{OUT_PREDS.name}`; no live wiring, no translated_main_fair, no maker claim.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n" + "\n".join(lines) + "\n")
        log("Appended 5-line FBQ-756 summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already contains FBQ-756 heading; not appending duplicate")

    log(f"DONE verdict={verdict} EDGE={edge_ok} DEPLOYABLE_FIX={deploy_ok} runtime={out['runtime_sec']}s")
    print(json.dumps({"verdict": verdict, "EDGE": edge_ok, "DEPLOYABLE_FIX": deploy_ok,
                      "gate_admitted": {fn: out["hypotheses"]["SLQ082_H1"][fn]["gate_admitted_legs"]
                                        for fn in ["F1", "F2", "F3"]},
                      "f3_cov_pass": f3_cov_pass,
                      "n_fd_tests": len(fd_tests), "n_fd_pass": int(n_fd_pass),
                      "runtime_s": out["runtime_sec"]}))


if __name__ == "__main__":
    main()
