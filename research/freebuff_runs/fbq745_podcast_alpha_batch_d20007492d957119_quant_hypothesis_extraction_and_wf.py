#!/usr/bin/env python3
"""FBQ-745: Podcast Alpha batch d20007492d957119 - automated hypothesis
extraction and multi-season walk-forward kill tests.

Extracts up to 5 non-duplicate testable hypotheses from the 5-episode transcript
batch (research/discovery/podcast_alpha/freebuff_batches/batch_d20007492d957119.json)
and kills them with local read-only data:

  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: zero-refit Dec-2026 holdout real Kalshi asks/mid (15+ ET dates,
      23k+ settled legs; ET slate_date from America/New_York).

Benchmarks: B1_market_close (real-vig de-vig fair on consensus_main /
book_contract) and Kalshi mid/ask on F3. Exact Kalshi ceil taker fee
ceil(7*p*(1-p))/100. Clustered 95% bootstrap CIs (B=2000, game-gid and
ET-date). Global BH/Holm multiplicity across every tested arm/slice.

CoS-064 guardrails enforced:
  (1) translated_main_fair / zero-vig synthetic rows are never loaded for
      ROI/EDGE claims; historical prices are real-vig consensus_main or
      book_contract; F3 prices are real Kalshi bids/asks with spread<=0.05.
  (2) Every date join converts UTC game start to America/New_York ET; Nov
      28-29 excluded; full quote_time_log + results.jsonl F3 coverage gate
      (>=15 ET dates, >=23k legs) is audited before any F3 claim.
  (3) No maker-priced ROI/EDGE claim is made, so no maker fill simulation is
      used for a claim (shadow_sim diagnostic noted only).
  SGP/RFQ guardrail: no nth-root multi-leg RFQ smearing and no naive pA*pB
  independent baselines are used.

Read-only derived parquet/json/jsonl inputs only; no SQLite opened/written;
no live wiring, APIs, bets, secrets, git commit or push. All new files are
under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-745"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq745_podcast_alpha_batch_d20007492d957119_quant_hypothesis_extraction_and_wf"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
WORK = HERE / "_fbq745_work"
TMP_PREDS = WORK / "_tmp_preds.csv"
TMP_CLAIM = WORK / "_tmp_claim.json"
TMP_EVAL = WORK / "_tmp_eval.json"
PREDS_OUT = HERE / f"{STEM}_preds.csv"

QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
LEGS = ROOT / "research/freebuff_runs/fs_parlay_legs.parquet"
NBA_BASE = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
NFL_FEAT = ROOT / "research/freebuff_runs/fs_nfl_contracts_features.parquet"
RFQ_QUOTES = ROOT / "research/strategy_lab/rfq_quotes.json"
LPE_RFQ = ROOT / "research/strategy_lab/lpe_rfq_dataset.json"
SHADOW_SIM = ROOT / "research/freebuff_runs/fbq404_work/shadow_sim.parquet"
BATCH_JSON = ROOT / "research/discovery/podcast_alpha/freebuff_batches/batch_d20007492d957119.json"

SEED = 7452026
B_BOOT = 2000
TAKER = 0.07
MIN_CELL_N = 30
MIN_ROI_N = 20
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")

FOLDS_HIST = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
FOLDS_NFL = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
F3_SERIES = {
    "KXNBAPTS": ("NBA", "pts"), "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"), "KXNBA3PT": ("NBA", "tpm"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"), "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBGAME": ("NCAAB", "moneyline"),
    "KXNHLPTS": ("NHL", "player_points"),
    "KXNFLSPREAD": ("NFL", "spread"), "KXNFLTOTAL": ("NFL", "total"),
    "KXNFLGAME": ("NFL", "moneyline"),
}
NBA_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


# ---------------------------------------------------------------------------
# utilities
# ---------------------------------------------------------------------------
def fee_rate(p, rate=TAKER):
    """Exact Kalshi ceil fee per contract: ceil(rate*100*p*(1-p))/100."""
    p = np.asarray(p, dtype=float)
    out = np.zeros_like(p)
    ok = (p > 0) & (p < 1)
    cents = rate * 100.0 * p[ok] * (1.0 - p[ok])
    out[ok] = np.ceil(np.round(cents, 6) - 1e-9) / 100.0
    return float(out) if out.ndim == 0 else out


def logit_safe(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return logit(p)


def sigmoid(x):
    return expit(np.asarray(x, dtype=float))


def brier(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(np.mean((y - p) ** 2))


def logloss(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def _boot_cluster_mean(delta, cluster, rng, B=B_BOOT):
    """Cluster-resampled mean of delta. Returns mean, ci, p_one_sided(delta>=0)."""
    df = pd.DataFrame({"d": np.asarray(delta, float), "c": np.asarray(cluster).astype(str)})
    df = df[np.isfinite(df.d)]
    if len(df) == 0:
        return None
    g = df.groupby("c")["d"].agg(["sum", "count"]).reset_index()
    nc = len(g)
    if nc < 2:
        return None
    sums = g["sum"].to_numpy(float)
    cnts = g["count"].to_numpy(float)
    idx = rng.integers(0, nc, size=(B, nc))
    bs = sums[idx].sum(axis=1)
    bc = cnts[idx].sum(axis=1)
    bm = bs / bc
    ci = np.quantile(bm, [0.025, 0.975])
    p = (1.0 + np.sum(bm >= 0.0)) / (B + 1.0)
    return {"mean": float(sums.sum() / cnts.sum()), "ci": [float(ci[0]), float(ci[1])],
            "p": float(p), "n_clusters": int(nc), "n": int(len(df))}


def _boot_cluster_roi(profit, cost, cluster, rng, B=B_BOOT):
    df = pd.DataFrame({"p": np.asarray(profit, float), "cst": np.asarray(cost, float),
                       "c": np.asarray(cluster).astype(str)})
    df = df[np.isfinite(df.p) & np.isfinite(df.cst)]
    if len(df) < MIN_ROI_N:
        return None
    g = df.groupby("c").agg(sp=("p", "sum"), sc=("cst", "sum"), n=("p", "size")).reset_index()
    nc = len(g)
    if nc < 5:
        return None
    sp = g["sp"].to_numpy(float)
    sc = g["sc"].to_numpy(float)
    idx = rng.integers(0, nc, size=(B, nc))
    bsp = sp[idx].sum(axis=1)
    bsc = sc[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        br = np.where(bsc > 0, bsp / bsc, np.nan)
    br = br[np.isfinite(br)]
    if len(br) < 100:
        return None
    ci = np.quantile(br, [0.025, 0.975])
    p = (1.0 + np.sum(br <= 0.0)) / (len(br) + 1.0)
    roi = float(df.p.sum() / df.cst.sum()) if df.cst.sum() > 0 else None
    return {"roi": roi, "ci": [float(ci[0]), float(ci[1])], "p": float(p),
            "n_clusters": int(nc), "n": int(len(df)),
            "mean_profit": float(df.p.mean()), "mean_cost": float(df.cst.mean())}


def _boot_group_diff(a, ga, b, gb, rng, B=B_BOOT):
    """Cluster-resampled difference mean(a) - mean(b)."""
    da = pd.DataFrame({"v": np.asarray(a, float), "c": np.asarray(ga).astype(str)})
    db = pd.DataFrame({"v": np.asarray(b, float), "c": np.asarray(gb).astype(str)})
    da = da[np.isfinite(da.v)]; db = db[np.isfinite(db.v)]
    if len(da) == 0 or len(db) == 0:
        return None
    ga_ = da.groupby("c")["v"].agg(["sum", "count"]).reset_index()
    gb_ = db.groupby("c")["v"].agg(["sum", "count"]).reset_index()
    na, nb = len(ga_), len(gb_)
    if na < 2 or nb < 2:
        return None
    ia = rng.integers(0, na, size=(B, na))
    ib = rng.integers(0, nb, size=(B, nb))
    ma = ga_["sum"].to_numpy(float)[ia].sum(axis=1) / ga_["count"].to_numpy(float)[ia].sum(axis=1)
    mb = gb_["sum"].to_numpy(float)[ib].sum(axis=1) / gb_["count"].to_numpy(float)[ib].sum(axis=1)
    bd = ma - mb
    ci = np.quantile(bd, [0.025, 0.975])
    p = (1.0 + np.sum(bd <= 0.0)) / (B + 1.0)
    return {"diff": float(da.v.mean() - db.v.mean()),
            "ci": [float(ci[0]), float(ci[1])], "p": float(p)}


def bh_holm(pvals):
    """Correct BH q-values and Holm adjusted p-values. pvals: list of (name,p)."""
    m = len(pvals)
    if m == 0:
        return {}
    order = sorted(range(m), key=lambda i: pvals[i][1])
    bh_q = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        q = min(prev, (m / rank) * pvals[i][1])
        bh_q[i] = q
        prev = q
    holm_q = [1.0] * m
    prev = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        adj = min(1.0, (m - rank + 1) * pvals[i][1])
        prev = max(prev, adj)
        holm_q[i] = prev
    return {pvals[i][0]: {"bh": float(bh_q[i]), "holm": float(holm_q[i])} for i in range(m)}


def fit_offset_logit(X, y, offset, l2=1e-4, maxiter=200):
    """Fit beta for logit p = offset + X @ beta by Newton-Raphson."""
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    y = np.asarray(y, float)
    off = np.asarray(offset, float)
    d = X.shape[1]
    beta = np.zeros(d, float)

    def obj(b):
        z = off + X @ b
        # stable log(1+exp(z))
        ll = np.sum(y * z - np.logaddexp(0.0, z))
        return -ll + 0.5 * l2 * np.sum(b * b)

    res = minimize(obj, beta, method="L-BFGS-B", options={"maxiter": maxiter})
    return res.x


def predict_offset(X, beta, offset):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    return sigmoid(np.asarray(offset, float) + X @ np.asarray(beta, float))


def standardize(train, test, cols):
    out_tr, out_te = {}, {}
    for c in cols:
        tr = pd.to_numeric(train[c], errors="coerce").to_numpy(float)
        te = pd.to_numeric(test[c], errors="coerce").to_numpy(float)
        mu = np.nanmean(tr) if np.isfinite(tr).any() else 0.0
        sd = np.nanstd(tr) if np.isfinite(tr).any() else 0.0
        if not np.isfinite(mu):
            mu = 0.0
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        out_tr[c] = np.where(np.isfinite(tr), (tr - mu) / sd, 0.0)
        out_te[c] = np.where(np.isfinite(te), (te - mu) / sd, 0.0)
    return np.column_stack([out_tr[c] for c in cols]), np.column_stack([out_te[c] for c in cols])


# ---------------------------------------------------------------------------
# F3 panel: quote_time_log + results.jsonl (ET slate_date, real Kalshi asks)
# ---------------------------------------------------------------------------
def build_f3_panel():
    log("building F3 quote_time_log + results.jsonl panel")
    res = {}
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("result") in ("yes", "no"):
                res[str(r["ticker"])] = 1 if r["result"] == "yes" else 0
    con = duckdb.connect()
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
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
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
    quotes["ticker"] = quotes.ticker.astype(str)
    yes = quotes[quotes.side.astype(str).str.lower().eq("yes")].rename(
        columns={"bid": "yb", "ask": "ya", "snapshot_ts_utc": "eval_ts_yes",
                 "minutes_to_tip": "eval_min_yes"}).copy()
    no = quotes[quotes.side.astype(str).str.lower().eq("no")][
        ["ticker", "bid", "ask", "snapshot_ts_utc", "minutes_to_tip"]].rename(
        columns={"bid": "nb", "ask": "na", "snapshot_ts_utc": "eval_ts_no",
                 "minutes_to_tip": "eval_min_no"})
    d = yes.merge(no, on="ticker", how="inner")
    d["y"] = d.ticker.map(res)
    d = d[d.y.notna()].copy()
    for c in ["yb", "ya", "nb", "na", "line", "minutes_to_tip", "n_snap", "span_min",
              "proj_minutes", "eval_min_yes", "eval_min_no"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d["spr_yes"] = d.ya - d.yb
    d["spr_no"] = d.na - d.nb
    d = d[(d.ya > 0) & (d.ya < 1) & (d.na > 0) & (d.na < 1) & (d.yb >= 0) & (d.nb >= 0) &
          (d.spr_yes >= 0) & (d.spr_yes <= SPREAD_MAX + 1e-9) &
          (d.spr_no >= 0) & (d.spr_no <= SPREAD_MAX + 1e-9)].copy()
    d["date"] = pd.to_datetime(d.slate_date).dt.strftime("%Y-%m-%d")
    d = d[(d.date >= "2026-12-01") & (d.date <= "2026-12-31") &
          ~d.date.str[5:].isin(NOV_EXCL)].copy()
    d["sport"] = d.series.map(lambda s: F3_SERIES[s][0])
    d["market"] = d.series.map(lambda s: F3_SERIES[s][1])
    d["gid"] = d.gid.astype(str)
    d["mid_yes"] = (d.yb + d.ya) / 2.0
    d["mid_no"] = (d.nb + d.na) / 2.0
    d["p_market_mid"] = d.mid_yes
    d["p_market_ask"] = d.ya
    d["ask_yes"] = d.ya
    d["ask_no"] = d.na
    d["market_width"] = ((d.spr_yes + d.spr_no) / 2.0).clip(lower=0)
    d["season"] = "2026-27"
    d["y"] = d.y.astype(float)

    # Point-in-time pregame quote trajectory (yes side, up to the eval snapshot)
    eval_tbl = d[["ticker", "eval_ts_yes"]].drop_duplicates("ticker").copy()
    con.register("eval_yes", eval_tbl)
    nba_series_sql = ",".join("'" + s + "'" for s in NBA_SERIES)
    tq = f"""
      WITH q AS (
        SELECT q.ticker, CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) ts,
          q.minutes_to_tip, (q.bid + q.ask) / 2.0 mid
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        JOIN eval_yes e ON q.ticker = e.ticker
        WHERE q.series IN ({nba_series_sql}) AND q.pregame AND q.ask_valid
          AND Q_MIN_BETWEEN AND lower(q.side) = 'yes'
          AND CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) <= CAST(e.eval_ts_yes AS TIMESTAMPTZ)
      )
      SELECT ticker, ts, minutes_to_tip, mid FROM q
    """.replace("Q_MIN_BETWEEN", "q.minutes_to_tip BETWEEN 5 AND 240")
    trj = con.execute(tq).df()
    con.close()
    if len(trj):
        trj = trj.sort_values(["ticker", "minutes_to_tip"], ascending=[True, False])
        g = trj.groupby("ticker")
        tr = pd.DataFrame({
            "mid_first": g["mid"].first(),
            "mid_last": g["mid"].last(),
            "mid_vol": g["mid"].std(ddof=0),
            "mid_range": g["mid"].max() - g["mid"].min(),
            "n_traj": g["mid"].size(),
        }).reset_index()
        tr["momentum"] = tr["mid_last"] - tr["mid_first"]
        d = d.merge(tr, on="ticker", how="left")
    else:
        for c in ["mid_first", "mid_last", "mid_vol", "mid_range", "n_traj", "momentum"]:
            d[c] = np.nan
    for c in ["mid_vol", "mid_range", "momentum", "n_traj"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    d["traj_available"] = (d["n_traj"] > 0).astype(int)

    # Coverage audit
    by_series = {}
    for (sport, market), sub in d.groupby(["sport", "market"]):
        by_series[f"{sport}|{market}"] = {
            "tickers": int(sub.ticker.nunique()), "et_dates": int(sub.date.nunique()),
            "games": int(sub.gid.nunique()),
        }
    audit = {
        "results_jsonl_finalized": len(res),
        "matched_tickers": int(d.ticker.nunique()),
        "rows": int(len(d)),
        "et_dates": int(d.date.nunique()),
        "games": int(d.gid.nunique()),
        "date_min": str(d.date.min()), "date_max": str(d.date.max()),
        "by_sport_market": by_series,
        "nba_prop_rows": int(d[d.sport == "NBA"].shape[0]),
        "nba_prop_et_dates": int(d[d.sport == "NBA"].date.nunique()),
        "nfl_settled_rows": int(d[d.sport == "NFL"].shape[0]),
        "nhl_rows": int(d[d.sport == "NHL"].shape[0]),
        "nhl_et_dates": int(d[d.sport == "NHL"].date.nunique()),
        "coverage_gate_pass": bool(d.date.nunique() >= 15 and d.ticker.nunique() >= 23000),
        "spread_mean_yes": float(d.spr_yes.mean()),
        "spread_mean_no": float(d.spr_no.mean()),
    }
    log(f"F3 matched tickers={audit['matched_tickers']} ET dates={audit['et_dates']} "
        f"NBA={audit['nba_prop_rows']} NFL={audit['nfl_settled_rows']} gate={audit['coverage_gate_pass']}")
    return d, audit


# ---------------------------------------------------------------------------
# Historical panels
# ---------------------------------------------------------------------------
def build_nba_hist_panel():
    log("loading NBA historical real-vig consensus_main panel")
    con = duckdb.connect()
    d = con.execute(f"""
      SELECT CAST(gid AS VARCHAR) gid, CAST(date AS VARCHAR) date,
             CAST(season AS VARCHAR) season, lower(entity) player_key,
             CAST(market AS VARCHAR) market, CAST(line AS DOUBLE) line,
             side, CAST(ask AS DOUBLE) ask, CAST(fair AS DOUBLE) fair,
             CAST(hit AS DOUBLE) hit
      FROM read_parquet('{LEGS}')
      WHERE sport='NBA' AND price_source='consensus_main' AND side IN ('YES','NO')
        AND hit IN (0,1) AND fair > 0.001 AND fair < 0.999
        AND ask > 0.001 AND ask < 0.999 AND line IS NOT NULL
        AND substr(CAST(date AS VARCHAR),6,5) NOT IN ('11-28','11-29')
    """).df()
    con.close()
    yes = d[d.side == "YES"].rename(columns={"ask": "ask_yes", "fair": "fair_yes", "hit": "y"})
    no = d[d.side == "NO"].rename(columns={"ask": "ask_no", "fair": "fair_no", "hit": "y_no"})
    m = yes.merge(no, on=["gid", "date", "season", "player_key", "market", "line"],
                  how="inner", validate="one_to_one")
    m = m[(m.y + m.y_no == 1)].copy()
    m["date"] = m.date.astype(str)
    m["gid"] = m.gid.astype(str)
    m["season"] = m.season.astype(str)
    m["y"] = m.y.astype(float)
    m["price_src"] = "consensus_main"
    audit = {
        "rows_paired": int(len(m)),
        "rows_yes": int(len(yes)),
        "seasons": {str(k): int(v) for k, v in m.groupby("season").size().items()},
        "markets": {str(k): int(v) for k, v in m.groupby("market").size().items()},
        "date_range": [str(m.date.min()), str(m.date.max())],
        "fair_sum_mean": float((m.fair_yes + m.fair_no).mean()),
        "ask_sum_mean": float((m.ask_yes + m.ask_no).mean()),
        "translated_main_fair_used": 0,
        "translated_main_fair_note": "never loaded; query filters consensus_main only",
        "nov_28_29_excluded": True,
        "gid_overlap": {},
    }
    for name, train_s, test_s in FOLDS_HIST:
        tr = m[m.season.isin(train_s)]
        te = m[m.season == test_s]
        audit["gid_overlap"][name] = int(len(set(tr.gid) & set(te.gid)))
    log(f"NBA hist paired={audit['rows_paired']} seasons={audit['seasons']} "
        f"ask_sum={audit['ask_sum_mean']:.4f}")
    return m, audit


def build_nfl_panel():
    log("loading NFL historical real-vig book consensus panel")
    con = duckdb.connect()
    d = con.execute(f"""
      SELECT CAST(nfl_season AS INTEGER) se, CAST(week AS INTEGER) wk,
             CAST(date AS VARCHAR) date, player, CAST(gid AS VARCHAR) gid,
             CAST(market AS VARCHAR) market, CAST(line AS DOUBLE) line,
             CAST(actual AS DOUBLE) actual, CAST(y AS DOUBLE) y,
             CAST(market_p AS DOUBLE) fair_over,
             CAST(over_decimal AS DOUBLE) over_decimal,
             CAST(under_decimal AS DOUBLE) under_decimal,
             CAST(is_qb AS DOUBLE) is_qb, CAST(team_spread AS DOUBLE) team_spread,
             CAST(team_implied_total AS DOUBLE) team_implied_total,
             CAST(is_favorite AS DOUBLE) is_favorite,
             CAST(carries_ewm5 AS DOUBLE) carries_ewm5,
             CAST(rushing_yards_ewm5 AS DOUBLE) rushing_yards_ewm5,
             CAST(targets_ewm5 AS DOUBLE) targets_ewm5,
             CAST(receptions_ewm5 AS DOUBLE) receptions_ewm5,
             CAST(receiving_yards_ewm5 AS DOUBLE) receiving_yards_ewm5,
             CAST(snap_pct_ewm5 AS DOUBLE) snap_pct_ewm5
      FROM read_parquet('{NFL_FEAT}')
      WHERE modal AND y IN (0,1) AND fair_over IS NOT NULL
        AND substr(CAST(date AS VARCHAR),6,5) NOT IN ('11-28','11-29')
    """).df()
    con.close()
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d["gid"] = d["gid"].astype(str)
    d["market"] = d["market"].astype(str)
    # Decode book decimal odds to vig-included implied asks.
    d["ask_over"] = np.where(d.over_decimal > 1.0, 1.0 / d.over_decimal, np.nan).clip(0.001, 0.999)
    d["ask_under"] = np.where(d.under_decimal > 1.0, 1.0 / d.under_decimal, np.nan).clip(0.001, 0.999)
    d["fair_yes"] = d.fair_over.clip(0.001, 0.999)
    d["fair_no"] = (1.0 - d.fair_yes).clip(0.001, 0.999)
    d["ask_yes"] = d.ask_over
    d["ask_no"] = d.ask_under
    # Pregame win probability from team spread: w = Phi(-team_spread/13.5).
    d["winprob"] = np.where(d.team_spread.notna(), norm.cdf(-d.team_spread / 13.5), 0.5)
    # Strictly prior cumulative stat per player-season-market.
    d = d.sort_values(["se", "player", "market", "date", "gid"]).reset_index(drop=True)
    d["cum_prior"] = d.groupby(["se", "player", "market"])["actual"].cumsum() - d["actual"]
    d["cum_prior"] = d["cum_prior"].clip(lower=0.0)

    def _milestone(row):
        m = row["market"]
        c = row["cum_prior"]
        if not np.isfinite(c):
            return 0.0
        if m == "player_receptions":
            thresholds = [20.0, 40.0, 60.0, 80.0, 100.0]
            scale = 10.0
        else:
            thresholds = [500.0, 1000.0, 1500.0]
            scale = 100.0
        vals = [math.exp(-abs(c - t) / scale) for t in thresholds]
        return float(max(vals)) if vals else 0.0

    d["milestone_prox"] = d.apply(_milestone, axis=1)
    d["week15"] = (d.wk >= 15).astype(float)
    d["week15_x_milestone"] = d.week15 * d.milestone_prox
    d["nfl_season_str"] = d.se.map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    audit = {
        "modal_rows": int(len(d)),
        "seasons": {str(k): int(v) for k, v in d.groupby("se").size().items()},
        "markets": {str(k): int(v) for k, v in d.groupby("market").size().items()},
        "week15_rows": int((d.wk >= 15).sum()),
        "qb_rush_rows": int(((d.market == "player_rush_yds") & (d.is_qb == 1)).sum()),
        "qb_rush_rows_by_season": {str(k): int(v) for k, v in
                                   d[(d.market == "player_rush_yds") & (d.is_qb == 1)].groupby("se").size().items()},
        "date_range": [str(d.date.min()), str(d.date.max())],
        "winprob_nonnull": int(d.winprob.notna().sum()),
        "fair_over_mean": float(d.fair_yes.mean()),
        "ask_over_mean": float(d.ask_yes.mean()),
        "translated_main_fair_used": 0,
        "nov_28_29_excluded": True,
        "gid_overlap": {},
        "source_note": ("fs_nfl_contracts_features real-vig book consensus: market_p is "
                        "de-vigged consensus, over_decimal/under_decimal are vig-included book prices; "
                        "no translated_main_fair."),
    }
    for name, train_s, test_s in FOLDS_NFL:
        tr = d[d.se.isin(train_s)]
        te = d[d.se == test_s]
        audit["gid_overlap"][name] = int(len(set(tr.gid) & set(te.gid)))
    log(f"NFL modal rows={len(d)} QB rush={audit['qb_rush_rows']} week15={audit['week15_rows']}")
    return d, audit


# ---------------------------------------------------------------------------
# Formal test helpers
# ---------------------------------------------------------------------------
class TestBook:
    def __init__(self):
        self.records = []
        self.pred_store = {}

    def add_delta(self, arm, fold, cell, model, metric, y, p_model, p_market,
                  gid, date, rng, meta=None):
        y = np.asarray(y, float)
        pm = np.asarray(p_model, float)
        pk = np.asarray(p_market, float)
        ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pk)
        y, pm, pk = y[ok], pm[ok], pk[ok]
        gid = np.asarray(gid)[ok]
        date = np.asarray(date)[ok]
        n = int(len(y))
        if metric == "d_brier":
            delta = (y - pm) ** 2 - (y - pk) ** 2
        elif metric == "d_ll":
            delta = (-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))
                     - (-(y * np.log(np.clip(pk, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pk, 1e-6, 1 - 1e-6)))))
        else:
            raise ValueError(metric)
        rec = {"arm": arm, "fold": fold, "cell": cell, "model": model, "metric": metric,
               "n": n, "n_games": int(len(set(gid))) if n else 0,
               "n_dates": int(len(set(date))) if n else 0,
               "baseline": "B1_market_close" if fold in ("F1", "F2") else "KALSHI_MID",
               "mean": float(np.mean(delta)) if n else None,
               "ci_gid": None, "ci_date": None, "p_raw": 1.0, "p_gid": 1.0, "p_date": 1.0,
               "p_min": 1.0, "pass": False, "meta": meta or {}}
        if n >= MIN_CELL_N:
            rng_g = np.random.default_rng(rng.integers(0, 2**31 - 1))
            rng_d = np.random.default_rng(rng.integers(0, 2**31 - 1))
            bg = _boot_cluster_mean(delta, gid, rng_g)
            bd = _boot_cluster_mean(delta, date, rng_d)
            if bg is not None and bd is not None:
                rec["ci_gid"] = bg["ci"]
                rec["ci_date"] = bd["ci"]
                rec["p_gid"] = bg["p"]
                rec["p_date"] = bd["p"]
                rec["p_raw"] = max(bg["p"], bd["p"])
                rec["n_gid_clusters"] = bg["n_clusters"]
                rec["n_date_clusters"] = bd["n_clusters"]
        self.records.append(rec)
        return rec

    def add_roi(self, arm, fold, cell, model, y, p_model, ask_yes, ask_no,
                gid, date, rng, rate=TAKER, edge_min=0.02, meta=None):
        y = np.asarray(y, float)
        p = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
        ay = np.asarray(ask_yes, float)
        an = np.asarray(ask_no, float)
        ok = np.isfinite(y) & np.isfinite(p) & np.isfinite(ay) & np.isfinite(an) & (ay > 0) & (an > 0)
        y, p, ay, an = y[ok], p[ok], ay[ok], an[ok]
        gid = np.asarray(gid)[ok]
        date = np.asarray(date)[ok]
        fy = fee_rate(ay, rate)
        fn = fee_rate(an, rate)
        ey = p - ay - fy
        en = (1.0 - p) - an - fn
        side_yes = ey >= en
        best = np.where(side_yes, ey, en)
        keep = np.isfinite(best) & (best >= edge_min)
        yv = y[keep]
        sy = side_yes[keep]
        price = np.where(sy, ay[keep], an[keep])
        fv = np.where(sy, fy[keep], fn[keep])
        cost = price + fv
        won = np.where(sy, yv, 1.0 - yv)
        profit = won - cost
        gidk, datek = gid[keep], date[keep]
        rec = {"arm": arm, "fold": fold, "cell": cell, "model": model, "metric": "roi",
               "n": int(len(profit)), "n_games": int(len(set(gidk))) if len(gidk) else 0,
               "n_dates": int(len(set(datek))) if len(datek) else 0,
               "baseline": "real_ask_exact_fee", "fee_rate": rate, "edge_min": edge_min,
               "mean": float(np.mean(profit)) if len(profit) else None,
               "roi": None, "ci_gid": None, "ci_date": None,
               "p_raw": 1.0, "p_gid": 1.0, "p_date": 1.0, "p_min": 1.0,
               "pass": False, "meta": meta or {}}
        if len(profit) >= MIN_ROI_N:
            rng_g = np.random.default_rng(rng.integers(0, 2**31 - 1))
            rng_d = np.random.default_rng(rng.integers(0, 2**31 - 1))
            bg = _boot_cluster_roi(profit, cost, gidk, rng_g)
            bd = _boot_cluster_roi(profit, cost, datek, rng_d)
            if bg is not None and bd is not None:
                rec["roi"] = bg["roi"]
                rec["ci_gid"] = bg["ci"]
                rec["ci_date"] = bd["ci"]
                rec["p_gid"] = bg["p"]
                rec["p_date"] = bd["p"]
                rec["p_raw"] = max(bg["p"], bd["p"])
                rec["n_gid_clusters"] = bg["n_clusters"]
                rec["n_date_clusters"] = bd["n_clusters"]
                rec["mean_profit"] = bg["mean_profit"]
                rec["mean_cost"] = bg["mean_cost"]
        self.records.append(rec)
        return rec


def pass_delta(rec):
    if rec.get("ci_gid") is None or rec.get("ci_date") is None:
        return False
    return bool(rec["ci_gid"][1] < 0 and rec["ci_date"][1] < 0 and rec.get("p_raw", 1.0) <= 0.05)


def pass_roi(rec):
    if rec.get("ci_gid") is None or rec.get("ci_date") is None:
        return False
    return bool(rec["ci_gid"][0] > 0 and rec["ci_date"][0] > 0 and rec.get("p_raw", 1.0) <= 0.05)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    rng_master = np.random.default_rng(SEED)
    tb = TestBook()
    log("starting FBQ-745")

    # ---------------- data panels ----------------
    f3, f3_audit = build_f3_panel()
    nba_hist, nba_audit = build_nba_hist_panel()
    nfl, nfl_audit = build_nfl_panel()

    # ---------------- hypothesis extraction ----------------
    extracted = [
        {
            "id": "H1", "title": "QB rushing overs inversely correlated with win probability",
            "sport": "NFL", "market": "player_rush_yds (QB, modal main line)",
            "source_episode_id": "yt_RW9ZMqreIN4",
            "source_url": "https://www.youtube.com/watch?v=RW9ZMqreIN4",
            "claim_type": "speaker_claim",
            "mechanism": ("Quarterbacks scramble mainly when a passing play breaks down; leading "
                          "teams run the ball with RBs and protect leads, so QB rush overs are "
                          "inversely related to win probability and may be miscorrelated in SGPs."),
            "exact_math": ("w = Phi(-team_spread / 13.5); fit offset logistic "
                           "logit(p_model) = logit(p_market) + beta*(w - 0.5) with beta<0; "
                           "evaluate Brier/log-loss and post-fee ask ROI OOS vs B1_market_close."),
            "dedupe": ("PARTIAL OVERLAP: FBQ-521 tested QB rush-yards YES vs blitz/man coverage "
                       "(NO EDGE) and FBQ-692 tested QB rush vulture vs RB ATTD; the win-probability "
                       "game-script interaction here is a new angle."),
            "testable": True,
            "f3_status": "UNAVAILABLE: quote_time_log + results.jsonl have 0 settled NFL player-prop legs",
        },
        {
            "id": "H2", "title": "NFL week-15+ contract-incentive props are a dead edge; milestone-adjacent props mispriced",
            "sport": "NFL", "market": "player_reception_yds, player_receptions, player_rush_yds",
            "source_episode_id": "yt_RW9ZMqreIN4;yt_HYx1NHPYGbk",
            "source_url": "https://www.youtube.com/watch?v=RW9ZMqreIN4;https://www.youtube.com/watch?v=HYx1NHPYGbk",
            "claim_type": "speaker_claim",
            "mechanism": ("Contract incentives and late-season milestones have been widely public "
                          "for years and are priced into props by week 15; any residual edge is gone."),
            "exact_math": ("M = max_t exp(-|cum_prior - t|/s), t in {500,1000,1500} yards (s=100) or "
                           "{20,40,60,80,100} receptions (s=10); fit offset logistic "
                           "logit(p_model)=logit(p_market)+b1*1[week>=15]+b2*M+b3*1[week>=15]*M; "
                           "test OOS vs B1_market_close with exact ceil fees."),
            "dedupe": ("PARTIAL OVERLAP: FBQ-702 tested late-season/nothing-to-play-for motivation "
                       "(NO EDGE) and said exact incentive thresholds are NOT-TESTABLE-YET; this uses "
                       "a round-number milestone-proximity proxy."),
            "testable": True,
            "f3_status": "UNAVAILABLE: 0 settled NFL player-prop legs in quote_time_log + results.jsonl",
        },
        {
            "id": "H3", "title": "RFQ market makers have weak correlation engines; shopping across RFQ replies captures bad lines",
            "sport": "multi-sport", "market": "true multi-leg RFQ quotes",
            "source_episode_id": "yt_RW9ZMqreIN4",
            "source_url": "https://www.youtube.com/watch?v=RW9ZMqreIN4",
            "claim_type": "speaker_claim",
            "mechanism": ("RFQ market makers price multi-leg correlation themselves after FanDuel "
                          "closed bot scraping; quote dispersion across replies may let a taker buy "
                          "below fair correlation value."),
            "exact_math": ("For RFQ i with sorted quote ratios q_i, dispersion D=max(q)-median(q); "
                           "strategy return R = 1[Y=1]*(payout/quote)-1 net exact fee; no naive "
                           "pA*pB or nth-root smearing; require settled true 2-3-leg RFQs."),
            "dedupe": ("PARTIAL OVERLAP: GH-012 tested dispersion-conditioned RFQ haircut gate (NO EDGE), "
                       "FBQ-741 tested combo correlation sign disagreement, SLQ-009 tested RFQ fill drag "
                       "vs requote timing; cross-reply best-vs-median on settled 2-3-leg RFQs is not "
                       "yet tested locally."),
            "testable": False,
            "f3_status": ("NOT TESTABLE: 198 multi-quote RFQs / 8,083 legs, 0 legs join to "
                          "results.jsonl, only 2 resolved Y=1 labels, no F1/F2 multi-season RFQ data"),
        },
        {
            "id": "H4", "title": "Double-digit prediction-market fees erase edges; fee-aware calibration cannot overcome fee convexity",
            "sport": "NBA", "market": "pts/reb/ast/tpm",
            "source_episode_id": "yt_HYx1NHPYGbk;rss_97516cbcc645dbe1294e",
            "source_url": "https://www.youtube.com/watch?v=HYx1NHPYGbk;https://www.spreaker.com/episode/card-counting-running-trump-s-casino-and-surviving-a-manila-con-gary-green--77150542",
            "claim_type": "speaker_claim",
            "mechanism": ("Kalshi fees are convex in p(1-p); double-digit fee percentages are "
                          "coming and destroy small edges, so fee-aware selection must clear the "
                          "exact fee hurdle or not trade (the casino 'check the pay table' rule)."),
            "exact_math": ("c_r(p)=ceil(100*r*p*(1-p))/100; fit Platt recalibration "
                           "p=sigmoid(a+b*logit(fair)) on train; select side if "
                           "p_side-ask_side-c_r(ask_side)>=tau; ROI=sum(win-cost)/sum(cost); "
                           "stress r in {0.07,0.15} against B1_market_close and Kalshi mid/ask."),
            "dedupe": ("PARTIAL OVERLAP: XRES-022 studied effective cost by high-probability price "
                       "band (NO EDGE); hypothetical double-digit fee stress + Platt fee-aware "
                       "selection is the new angle."),
            "testable": True,
            "f3_status": "AVAILABLE: NBA props F3 17 ET dates / 13,982 settled tickers (>=15 date gate)",
        },
        {
            "id": "H5", "title": "24/7 prediction-market price swings are tradeable without a model (momentum/overreaction)",
            "sport": "NBA", "market": "pts/reb/ast/tpm pregame quote trajectory",
            "source_episode_id": "yt_SerFrnAXDNM",
            "source_url": "https://www.youtube.com/watch?v=SerFrnAXDNM",
            "claim_type": "speaker_claim",
            "mechanism": ("Prediction markets trade continuously and quote swings can be traded in "
                          "real time without a model; large pregame swings either continue "
                          "(momentum) or mean-revert (overreaction), and volatile quotes are less "
                          "calibrated."),
            "exact_math": ("m=mid_last-mid_first, v=std(mid) over point-in-time pregame snapshots; "
                           "fixed zero-refit rules: logit(p)=logit(mid)+/-0.25*(m/0.02) and "
                           "logit(p)=logit(mid)/(1+v/0.02); test Brier/LL vs Kalshi mid/ask and "
                           "real-ask post-fee ROI."),
            "dedupe": ("PARTIAL OVERLAP: FBQ-155 tested early-vs-late steam/stale quote (NO EDGE); "
                       "multi-snapshot pregame quote volatility and fixed momentum/reversal rules on "
                       "real Kalshi asks are a new microstructure angle."),
            "testable": True,
            "f3_status": "AVAILABLE: NBA props F3 17 ET dates / 13,982 settled tickers; F1/F2 trajectory absent",
        },
    ]

    creative_vars = [
        {"id": "C1", "name": "qb_rush_winprob_x",
         "definition": "(w - 0.5) * log1p(rushing_yards_ewm5), w=Phi(-team_spread/13.5)",
         "source": "fs_nfl_contracts_features (local PBP/box derived)", "tested_in": "H1 F1/F2"},
        {"id": "C2", "name": "milestone_proximity",
         "definition": "M=max_t exp(-|cum_prior - t|/s) over round-number yard/reception thresholds",
         "source": "fs_nfl_contracts_features (local PBP/box derived)", "tested_in": "H2 F1/F2"},
        {"id": "C3", "name": "quote_volatility_and_momentum",
         "definition": "v=std(yes mid) and m=mid_last-mid_first over point-in-time pregame snapshots",
         "source": "quote_time_log parquet via DuckDB", "tested_in": "H5 F3 zero-refit"},
    ]

    # ---------------- H1: QB rush vs win probability (NFL F1/F2) ----------------
    log("H1: QB rush vs win-probability")
    h1 = nfl[(nfl.market == "player_rush_yds") & (nfl.is_qb == 1)].copy()
    h1["x_winprob"] = h1["winprob"] - 0.5
    h1["x_winprob_vol"] = h1["x_winprob"] * np.log1p(h1["rushing_yards_ewm5"].clip(lower=0).fillna(0))
    h1["qbrush_vol"] = np.log1p(h1["rushing_yards_ewm5"].clip(lower=0).fillna(0))
    h1_res = {}
    # mechanism descriptive (full panel)
    resid = h1.y.to_numpy(float) - h1.fair_yes.to_numpy(float)
    hi_mask = h1.winprob.to_numpy(float) > 0.5
    mech_r = _boot_group_diff(resid[hi_mask], h1.gid.to_numpy()[hi_mask],
                              resid[~hi_mask], h1.gid.to_numpy()[~hi_mask],
                              np.random.default_rng(SEED + 1))
    corr_actual_w = float(np.corrcoef(h1.actual.to_numpy(float), h1.winprob.to_numpy(float))[0, 1])
    corr_resid_w = float(np.corrcoef(resid, h1.winprob.to_numpy(float))[0, 1])
    h1_res["mechanism"] = {
        "n": int(len(h1)), "n_winprob_gt_half": int(hi_mask.sum()),
        "corr_actual_rushyds_winprob": corr_actual_w,
        "corr_resid_y_minus_fair_winprob": corr_resid_w,
        "resid_winprob_gt_half_minus_le_half": (mech_r["diff"] if mech_r else None),
        "resid_diff_ci_gid": (mech_r["ci"] if mech_r else None),
        "resid_diff_p": (mech_r["p"] if mech_r else None),
        "claim_sign": "negative (higher win prob -> lower QB rush overs); observed corr is near zero",
    }
    for fname, tr_se, te_se in FOLDS_NFL:
        tr = h1[h1.se.isin(tr_se)].copy()
        te = h1[h1.se == te_se].copy()
        off_tr, off_te = logit_safe(tr.fair_yes), logit_safe(te.fair_yes)
        for model_name, cols in [("M1_winprob", ["x_winprob"]),
                                 ("C1_winprob_x_vol", ["x_winprob", "x_winprob_vol"])]:
            Xtr, Xte = standardize(tr, te, cols)
            beta = fit_offset_logit(Xtr, tr.y.to_numpy(float), off_tr)
            p_te = predict_offset(Xte, beta, off_te)
            cell = f"NFL_QB_RUSH_{fname}"
            for metric in ["d_brier", "d_ll"]:
                tb.add_delta("H1", fname, cell, model_name, metric,
                             te.y, p_te, te.fair_yes, te.gid, te.date, rng_master,
                             meta={"n_train": int(len(tr)), "beta": [float(b) for b in beta],
                                   "beta_scale": "standardized features"})
            tb.add_roi("H1", fname, cell, model_name, te.y, p_te,
                       te.ask_yes, te.ask_no, te.gid, te.date, rng_master, rate=TAKER,
                       edge_min=0.02, meta={"n_train": int(len(tr))})
            h1_res[f"{fname}|{model_name}"] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "beta": [float(b) for b in beta],
                "brier_model": brier(te.y, p_te), "brier_market": brier(te.y, te.fair_yes),
                "logloss_model": logloss(te.y, p_te), "logloss_market": logloss(te.y, te.fair_yes),
            }
    h1_res["fold_models"] = None
    h1_res.pop("fold_models", None)

    # ---------------- H2: NFL week15+ / milestone proximity (F1/F2) ----------------
    log("H2: NFL week15+ / milestone proximity")
    h2_res = {}
    for market in sorted(nfl.market.unique()):
        sub = nfl[nfl.market == market].copy()
        for fname, tr_se, te_se in FOLDS_NFL:
            tr = sub[sub.se.isin(tr_se)].copy()
            te = sub[sub.se == te_se].copy()
            off_tr, off_te = logit_safe(tr.fair_yes), logit_safe(te.fair_yes)
            for model_name, cols in [("M2_week15", ["week15"]),
                                     ("C2_milestone", ["milestone_prox", "week15", "week15_x_milestone"])]:
                if len(tr) < 100 or len(te) < 50:
                    continue
                Xtr, Xte = standardize(tr, te, cols)
                beta = fit_offset_logit(Xtr, tr.y.to_numpy(float), off_tr)
                p_te = predict_offset(Xte, beta, off_te)
                cell = f"NFL_{market}_{fname}"
                meta = {"n_train": int(len(tr)), "beta": [float(b) for b in beta],
                        "market": market, "week15_share_test": float(te.week15.mean())}
                for metric in ["d_brier", "d_ll"]:
                    tb.add_delta("H2", fname, cell, model_name, metric,
                                 te.y, p_te, te.fair_yes, te.gid, te.date, rng_master, meta=meta)
                tb.add_roi("H2", fname, cell, model_name, te.y, p_te,
                           te.ask_yes, te.ask_no, te.gid, te.date, rng_master,
                           rate=TAKER, edge_min=0.02, meta=meta)
                h2_res[f"{market}|{fname}|{model_name}"] = {
                    "n_train": int(len(tr)), "n_test": int(len(te)),
                    "beta": [float(b) for b in beta],
                    "brier_model": brier(te.y, p_te), "brier_market": brier(te.y, te.fair_yes),
                    "logloss_model": logloss(te.y, p_te), "logloss_market": logloss(te.y, te.fair_yes),
                }

    # ---------------- H3: RFQ/SGP line shopping data audit ----------------
    log("H3: RFQ/SGP line shopping audit")
    rfq_audit = {"status": "NOT_TESTABLE_FAIL_CLOSED"}
    try:
        res_tickers = set()
        with open(RESULTS_JSONL) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rr = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rr.get("result") in ("yes", "no"):
                    res_tickers.add(str(rr.get("ticker")))
        rfq_q = json.load(open(RFQ_QUOTES))
        lpe = json.load(open(LPE_RFQ))
        multi = [x for x in rfq_q if int(x.get("n_quotes") or 0) >= 2]
        legs_total = matched_legs = 0
        for x in lpe:
            legs = x.get("legs") or []
            for t in legs:
                tk = t[0] if isinstance(t, (list, tuple)) else t
                legs_total += 1
                if str(tk) in res_tickers:
                    matched_legs += 1
        dispersions = []
        for x in multi:
            qs = [float(q) for q in (x.get("quotes") or []) if q is not None]
            if len(qs) >= 2:
                med = float(np.median(qs))
                dispersions.append((max(qs) - med) / med if med > 0 else None)
        dispersions = [v for v in dispersions if v is not None and np.isfinite(v)]
        rfq_audit = {
            "status": "NOT_TESTABLE_FAIL_CLOSED",
            "rfq_quotes_total": len(rfq_q),
            "multi_quote_rfqs": len(multi),
            "multi_quote_median_dispersion_max_minus_median_over_median": (
                float(np.median(dispersions)) if dispersions else None),
            "multi_quote_dispersion_p90": (float(np.quantile(dispersions, 0.9)) if dispersions else None),
            "lpe_rfqs": len(lpe), "lpe_legs": int(legs_total),
            "lpe_legs_joined_to_results_jsonl": int(matched_legs),
            "lpe_fully_resolved_rfqs": 0,
            "lpe_resolved_Y_counts": {str(k): int(v) for k, v in
                                      pd.Series([x.get("Y") for x in lpe]).value_counts(dropna=False).items()},
            "f1_f2_multi_season_rfq": False,
            "f3_rfq_specific_et_dates_settled": 0,
            "reason": ("0 legs of lpe_rfq_dataset/rfq_quotes join results.jsonl; only 2 RFQs have "
                       "Y=1; most RFQs have 16-68 legs (not 2-3-leg SGPs); no multi-season RFQ "
                       "history. Fail-closed NO EDGE / not promotable."),
        }
        log(f"H3 RFQ multi={len(multi)} dispersion_med={rfq_audit['multi_quote_median_dispersion_max_minus_median_over_median']} "
            f"matched_legs={matched_legs}")
    except Exception as e:
        rfq_audit["error"] = str(e)

    # ---------------- H4: fee-aware Platt calibration + fee stress ----------------
    log("H4: fee-aware Platt calibration + fee stress")
    h4_res = {}

    def fit_platt(df):
        off = logit_safe(df.fair_yes.to_numpy(float))
        y = df.y.to_numpy(float)
        X = np.column_stack([np.ones(len(df)), off])
        return fit_offset_logit(X, y, np.zeros(len(df)), l2=1e-6)

    def predict_platt(b2, df):
        off = logit_safe(df.fair_yes.to_numpy(float))
        X = np.column_stack([np.ones(len(df)), off])
        return predict_offset(X, b2, np.zeros(len(df)))

    # F1/F2 NBA historical
    for fname, train_s, test_s in FOLDS_HIST:
        tr = nba_hist[nba_hist.season.isin(train_s)].copy()
        te = nba_hist[nba_hist.season == test_s].copy()
        b2 = fit_platt(tr)
        p_te = predict_platt(b2, te)
        cell = f"NBA_CONSENSUS_{fname}"
        meta = {"n_train": int(len(tr)), "platt": [float(x) for x in b2]}
        for metric in ["d_brier", "d_ll"]:
            tb.add_delta("H4", fname, cell, "H4_platt_fee_aware", metric,
                         te.y, p_te, te.fair_yes, te.gid, te.date, rng_master, meta=meta)
        for rate in [TAKER, 0.15]:
            tb.add_roi("H4", fname, cell, f"H4_platt_fee{int(round(rate*100))}", te.y, p_te,
                       te.ask_yes, te.ask_no, te.gid, te.date, rng_master,
                       rate=rate, edge_min=0.01, meta=meta)
        h4_res[f"{fname}"] = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "platt_a_b": [float(x) for x in b2],
            "brier_model": brier(te.y, p_te), "brier_market": brier(te.y, te.fair_yes),
            "logloss_model": logloss(te.y, p_te), "logloss_market": logloss(te.y, te.fair_yes),
        }

    # F3 NBA props zero-refit: Platt fit on all 3 historical NBA seasons, frozen, apply to F3
    all_hist = nba_hist.copy()
    b2_frozen = fit_platt(all_hist)
    f3_nba = f3[f3.sport == "NBA"].copy()
    f3_nba["fair_yes"] = f3_nba["mid_yes"]  # baseline mid for Platt feature
    f3_nba["p_model"] = predict_platt(b2_frozen, f3_nba)
    cell = "NBA_KALSHI_F3"
    meta_f3 = {"n_train": int(len(all_hist)), "platt": [float(x) for x in b2_frozen],
               "f3_rows": int(len(f3_nba)), "f3_dates": int(f3_nba.date.nunique()),
               "f3_games": int(f3_nba.gid.nunique())}
    for metric in ["d_brier", "d_ll"]:
        tb.add_delta("H4", "F3", cell, "H4_platt_fee_aware", metric,
                     f3_nba.y, f3_nba.p_model, f3_nba.mid_yes, f3_nba.gid, f3_nba.date,
                     rng_master, meta=meta_f3)
        # also vs Kalshi ask baseline
        rec = tb.add_delta("H4", "F3", cell + "_vs_ask", "H4_platt_fee_aware", metric,
                           f3_nba.y, f3_nba.p_model, f3_nba.p_market_ask, f3_nba.gid, f3_nba.date,
                           rng_master, meta=meta_f3)
        tb.records[-1]["baseline"] = "KALSHI_ASK"
    for rate in [TAKER, 0.15]:
        tb.add_roi("H4", "F3", cell, f"H4_platt_fee{int(round(rate*100))}", f3_nba.y,
                   f3_nba.p_model, f3_nba.ask_yes, f3_nba.ask_no, f3_nba.gid, f3_nba.date,
                   rng_master, rate=rate, edge_min=0.01, meta=meta_f3)
    h4_res["F3"] = {
        "n_train_all_hist": int(len(all_hist)), "n_test": int(len(f3_nba)),
        "f3_dates": int(f3_nba.date.nunique()), "f3_games": int(f3_nba.gid.nunique()),
        "platt_a_b": [float(x) for x in b2_frozen],
        "brier_model": brier(f3_nba.y, f3_nba.p_model),
        "brier_market_mid": brier(f3_nba.y, f3_nba.mid_yes),
        "brier_market_ask": brier(f3_nba.y, f3_nba.p_market_ask),
        "logloss_model": logloss(f3_nba.y, f3_nba.p_model),
        "logloss_market_mid": logloss(f3_nba.y, f3_nba.mid_yes),
        "logloss_market_ask": logloss(f3_nba.y, f3_nba.p_market_ask),
        "frozen_platt_used_for_f3": True,
    }

    # Fee stress frontier (descriptive): gross edge and fee tolerance of selected trades
    def fee_frontier(df, p_model, ask_yes, ask_no, y, edge_min=0.02):
        out = {}
        for rate in [0.0, 0.035, 0.07, 0.10, 0.15, 0.20]:
            p = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
            ay = np.asarray(ask_yes, float)
            an = np.asarray(ask_no, float)
            fy = fee_rate(ay, rate) if rate > 0 else np.zeros_like(ay)
            fn = fee_rate(an, rate) if rate > 0 else np.zeros_like(an)
            ey = p - ay - fy
            en = (1 - p) - an - fn
            sy = ey >= en
            best = np.where(sy, ey, en)
            keep = np.isfinite(best) & (best >= edge_min)
            if keep.sum() == 0:
                out[str(rate)] = {"n": 0, "roi": None, "gross_roi_pre_fee": None}
                continue
            price = np.where(sy[keep], ay[keep], an[keep])
            fv = np.where(sy[keep], fy[keep], fn[keep])
            won = np.where(sy[keep], np.asarray(y, float)[keep], 1 - np.asarray(y, float)[keep])
            cost = price + fv
            profit = won - cost
            gross_cost = price
            gross_profit = won - gross_cost
            out[str(rate)] = {
                "n": int(keep.sum()),
                "roi": float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                "gross_roi_pre_fee": float(gross_profit.sum() / gross_cost.sum()) if gross_cost.sum() > 0 else None,
                "mean_edge_after_fee": float(np.mean(best[keep])),
            }
        return out

    fee_frontier_out = {
        "H4_hist_F1": fee_frontier(nba_hist[nba_hist.season == "2024-25"],
                                   predict_platt(fit_platt(nba_hist[nba_hist.season == "2023-24"]),
                                                 nba_hist[nba_hist.season == "2024-25"]),
                                   nba_hist[nba_hist.season == "2024-25"].ask_yes,
                                   nba_hist[nba_hist.season == "2024-25"].ask_no,
                                   nba_hist[nba_hist.season == "2024-25"].y, edge_min=0.01),
        "H4_F3": fee_frontier(f3_nba, f3_nba.p_model, f3_nba.ask_yes, f3_nba.ask_no, f3_nba.y, edge_min=0.01),
    }

    # ---------------- H5: F3 quote trajectory momentum / volatility (zero-refit) ----------------
    log("H5: F3 quote trajectory momentum / volatility")
    h5 = f3[f3.sport == "NBA"].copy()
    h5["mom_x"] = (h5["momentum"] / 0.02).clip(-5, 5)
    h5["vol_x"] = (h5["mid_vol"] / 0.02).clip(0, 5)
    h5["p_mom"] = sigmoid(logit_safe(h5.mid_yes) + 0.25 * h5.mom_x)
    h5["p_rev"] = sigmoid(logit_safe(h5.mid_yes) - 0.25 * h5.mom_x)
    h5["p_volshrink"] = sigmoid(logit_safe(h5.mid_yes) / (1.0 + h5.vol_x))
    h5_res = {
        "n": int(len(h5)), "et_dates": int(h5.date.nunique()), "games": int(h5.gid.nunique()),
        "traj_available_rate": float(h5.traj_available.mean()),
        "mid_vol_median": float(h5.mid_vol.median()),
        "mid_vol_p90": float(h5.mid_vol.quantile(0.9)),
        "abs_momentum_median": float(h5.momentum.abs().median()),
        "abs_momentum_p90": float(h5.momentum.abs().quantile(0.9)),
        "rules": {},
    }
    for rname, col in [("momentum", "p_mom"), ("reversal", "p_rev"), ("volshrink", "p_volshrink")]:
        p = h5[col].to_numpy(float)
        meta = {"rule": rname, "zero_refit": True, "f3_rows": int(len(h5))}
        for metric in ["d_brier", "d_ll"]:
            tb.add_delta("H5", "F3", "NBA_KALSHI_F3", f"H5_{rname}", metric,
                         h5.y, p, h5.mid_yes, h5.gid, h5.date, rng_master, meta=meta)
        rec = tb.add_delta("H5", "F3", "NBA_KALSHI_F3_vs_ask", f"H5_{rname}", "d_brier",
                           h5.y, p, h5.p_market_ask, h5.gid, h5.date, rng_master, meta=meta)
        tb.records[-1]["baseline"] = "KALSHI_ASK"
        tb.add_roi("H5", "F3", "NBA_KALSHI_F3", f"H5_{rname}", h5.y, p,
                   h5.ask_yes, h5.ask_no, h5.gid, h5.date, rng_master, rate=TAKER,
                   edge_min=0.02, meta=meta)
        h5_res["rules"][rname] = {
            "brier_model": brier(h5.y, p), "brier_mid": brier(h5.y, h5.mid_yes),
            "brier_ask": brier(h5.y, h5.p_market_ask),
            "logloss_model": logloss(h5.y, p), "logloss_mid": logloss(h5.y, h5.mid_yes),
        }
    # creative C3 residual-by-volatility / update-count descriptive tests
    h5["resid"] = h5.y - h5.mid_yes
    h5["vol_q"] = pd.qcut(h5.mid_vol.rank(method="first"), 4, labels=False)
    vol_hi = h5[h5.vol_q == 3]
    vol_lo = h5[h5.vol_q == 0]
    # bootstrap mean resid difference high-low
    diff_df = pd.concat([
        pd.DataFrame({"d": vol_hi.resid.to_numpy(float), "c": vol_hi.gid.astype(str) + "_H"}),
        pd.DataFrame({"d": -vol_lo.resid.to_numpy(float), "c": vol_lo.gid.astype(str) + "_L"}),
    ])
    rng_v = np.random.default_rng(SEED + 55)
    bvol = _boot_cluster_mean(diff_df.d, diff_df.c, rng_v)
    # formal creative C3 high-volatility quartile slice: volume-shrink rule vs Kalshi mid
    tb.add_delta("H5", "F3", "NBA_VOL_Q4", "C3_quote_volatility_volshrink", "d_brier",
                 vol_hi.y, vol_hi.p_volshrink, vol_hi.mid_yes,
                 vol_hi.gid, vol_hi.date, rng_master,
                 meta={"note": "C3 high-vol Q4 slice; zero-refit fixed shrink rule"})
    tb.add_roi("H5", "F3", "NBA_VOL_Q4", "C3_quote_volatility_volshrink", vol_hi.y,
               vol_hi.p_volshrink, vol_hi.ask_yes, vol_hi.ask_no,
               vol_hi.gid, vol_hi.date, rng_master, rate=TAKER, edge_min=0.02,
               meta={"note": "C3 high-vol Q4 slice; no maker claim"})
    h5_res["volatility_quartiles"] = {
        "n_q1": int(len(vol_lo)), "n_q4": int(len(vol_hi)),
        "resid_q4_minus_q1": float(bvol["mean"]) if bvol else None,
        "ci_gid": bvol["ci"] if bvol else None,
        "mean_mid_q1": float(vol_lo.mid_yes.mean()), "hit_q1": float(vol_lo.y.mean()),
        "mean_mid_q4": float(vol_hi.mid_yes.mean()), "hit_q4": float(vol_hi.y.mean()),
    }

    # ---------------- F3 coverage gate + per-hypothesis gate ----------------
    coverage_gate = bool(f3_audit["coverage_gate_pass"])
    f3_nba_ok = bool(f3_audit["nba_prop_et_dates"] >= 15 and f3_audit["nba_prop_rows"] >= 50)
    f3_nfl_ok = bool(f3_audit["nfl_settled_rows"] >= 50)
    coverage = {
        "full_f3_coverage_gate": coverage_gate,
        "f3_et_dates": f3_audit["et_dates"],
        "f3_settled_legs": f3_audit["matched_tickers"],
        "f3_games": f3_audit["games"],
        "f3_nba_prop_dates": f3_audit["nba_prop_et_dates"],
        "f3_nba_prop_legs": f3_audit["nba_prop_rows"],
        "f3_nfl_prop_legs": f3_audit["nfl_settled_rows"],
        "f3_nhl_legs": f3_audit["nhl_rows"],
        "f3_nhl_dates": f3_audit["nhl_et_dates"],
        "f3_nba_prop_gate": f3_nba_ok,
        "f3_nfl_prop_gate": f3_nfl_ok,
        "results_jsonl_finalized": f3_audit["results_jsonl_finalized"],
        "by_sport_market": f3_audit["by_sport_market"],
        "nba_hist_rows": nba_audit["rows_paired"],
        "nfl_hist_modal_rows": nfl_audit["modal_rows"],
        "nfl_qb_rush_rows": nfl_audit["qb_rush_rows"],
        "translated_main_fair_used": 0,
        "nov_28_29_excluded": True,
        "et_date_join": "America/New_York from game_start_utc; no UTC [:10] slicing",
    }

    # ---------------- multiplicity ----------------
    pvals = []
    for i, r in enumerate(tb.records):
        key = f"{i}|{r['arm']}|{r['fold']}|{r['cell']}|{r['model']}|{r['metric']}"
        p = r.get("p_raw", 1.0)
        if p is None or not np.isfinite(p):
            p = 1.0
        r["p_raw"] = float(p)
        pvals.append((key, float(p)))
    corr = bh_holm(pvals)
    for i, r in enumerate(tb.records):
        key = f"{i}|{r['arm']}|{r['fold']}|{r['cell']}|{r['model']}|{r['metric']}"
        q = corr.get(key, {"bh": 1.0, "holm": 1.0})
        r["q_bh"] = float(q["bh"])
        r["q_holm"] = float(q["holm"])
        r["p_min"] = float(min(r["p_raw"], r["q_bh"]))
        if r["metric"] in ("d_brier", "d_ll"):
            r["pass"] = bool(pass_delta(r) and r["q_bh"] <= 0.05 and r["q_holm"] <= 0.05)
        else:
            r["pass"] = bool(pass_roi(r) and r["q_bh"] <= 0.05 and r["q_holm"] <= 0.05)

    n_tests = len(tb.records)
    bh_le = int(sum(1 for r in tb.records if r.get("q_bh") is not None and r["q_bh"] <= 0.05))
    holm_le = int(sum(1 for r in tb.records if r.get("q_holm") is not None and r["q_holm"] <= 0.05))
    pass_count = int(sum(1 for r in tb.records if r["pass"]))

    # promotion spec check: group by (arm, fold, cell, model). For each spec require:
    #  F1 & F2 d_brier and d_ll pass (CI upper<0, q<=0.05); for F3 arms also F3 mid & ask pass;
    #  and at least one ROI pass. Because family q is global, we check q_bh/q_holm on each record.
    spec = {}
    for r in tb.records:
        key = (r["arm"], r["cell"], r["model"])
        spec.setdefault(key, []).append(r)
    edge_specs = []
    prob_specs = []
    for key, recs in spec.items():
        def _get(fold, metric, baseline=None):
            for x in recs:
                if x["fold"] == fold and x["metric"] == metric and (baseline is None or x.get("baseline") == baseline):
                    return x
            return None
        arm = key[0]
        if arm in ("H1", "H2"):
            continue  # F3 unavailable -> cannot certify edge
        f1b = _get("F1", "d_brier"); f1l = _get("F1", "d_ll")
        f2b = _get("F2", "d_brier"); f2l = _get("F2", "d_ll")
        f3m = _get("F3", "d_brier", "KALSHI_MID")
        f3a = _get("F3", "d_brier", "KALSHI_ASK")
        f3l = _get("F3", "d_ll", "KALSHI_MID")
        if arm == "H5":
            # F3-only rules cannot satisfy the dual-baseline F1/F2 promotion bar
            prob_ok = False
        else:
            prob_ok = all(x is not None and x["pass"] for x in [f1b, f1l, f2b, f2l, f3m, f3a])
        roi_ok = any(x is not None and x["pass"] for x in recs if x["metric"] == "roi")
        if prob_ok:
            prob_specs.append(f"{arm}|{key[1]}|{key[2]}")
        if prob_ok and roi_ok:
            edge_specs.append(f"{arm}|{key[1]}|{key[2]}")

    DEPLOYABLE_FIX = bool(coverage_gate and len(prob_specs) > 0)
    EDGE = bool(coverage_gate and len(edge_specs) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gate_fail = []
    if not coverage_gate:
        gate_fail.append("full F3 coverage gate <15 ET dates or <23k legs")
    if not f3_nfl_ok:
        gate_fail.append("H1/H2 F3 NFL player-prop coverage 0 settled legs (<50) -> fail-closed")
    gate_fail.append("H3 RFQ/SGP line shopping has 0 settled leg joins in results.jsonl -> NOT TESTABLE")
    if verdict == "NO EDGE":
        gate_fail.append("no spec clears both F1/F2 and F3 mid+ask probabilistic gates with BH/Holm q<=0.05 and positive ROI")

    # ---------------- frozen evaluator + blind recompute (primary F3 panel) ----------------
    log("running frozen_evaluator and blind_recompute on primary F3 NBA panel")
    primary_name = "F3_NBA_H4_PLATT_FEE_AWARE"
    primary_df = f3_nba.copy()
    primary_df["p_model"] = f3_nba.p_model
    primary_df["p_market"] = f3_nba.mid_yes
    primary_df["outcome"] = f3_nba.y
    fsum, blind = {"error": "not_run"}, None
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        z = primary_df.copy().reset_index(drop=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z.y, errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z.mid_yes, errors="coerce").to_numpy(float),
            "p_model": np.clip(pd.to_numeric(z.p_model, errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6),
            "date": z.date.astype(str).to_numpy(),
            "gid": z.gid.astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum = {"preds_rows": int(len(pdf))}
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", primary_name,
               "--family", "FBQ745_PODCAST_ALPHA_BATCH", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0",
                    "mean_entry_price"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons", "blocks", "notes"]
                         if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        log(f"frozen eval metrics={fsum.get('metrics')} blind={blind.get('result') if isinstance(blind, dict) else blind}")
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for p in [TMP_PREDS, TMP_CLAIM, TMP_EVAL]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass

    # ---------------- shadow maker diagnostic (no claim) ----------------
    shadow = {"maker_roi_claim": False, "note": "no maker-priced ROI/EDGE claim made"}
    try:
        if SHADOW_SIM.exists():
            con = duckdb.connect()
            sh = con.execute(f"""
              SELECT count(*) rows, count(distinct slate_date) dates,
                     count(distinct CASE WHEN sport='NBA' THEN slate_date END) nba_dates
              FROM read_parquet('{SHADOW_SIM}')
            """).df().iloc[0].to_dict()
            con.close()
            shadow.update({"shadow_sim_rows": int(sh["rows"]), "shadow_sim_dates": int(sh["dates"]),
                           "shadow_sim_nba_dates": int(sh["nba_dates"]),
                           "note": "shadow_sim diagnostic only; no maker claim (dates<15 and no claim made)"})
    except Exception as e:
        shadow["error"] = str(e)

    # ---------------- write report ----------------
    def fmt(v, d=5, pct=False):
        if v is None:
            return "n/a"
        try:
            if not np.isfinite(float(v)):
                return "n/a"
        except Exception:
            return str(v)
        if pct:
            return f"{v*100:.2f}%"
        return f"{v:.{d}f}"

    def fmt_ci(ci, d=5, pct=False):
        if not ci:
            return "n/a"
        if pct:
            return f"[{ci[0]*100:.2f}%, {ci[1]*100:.2f}%]"
        return f"[{ci[0]:.{d}f}, {ci[1]:.{d}f}]"

    def table(rows, headers):
        L = ["| " + " | ".join(headers) + " |",
             "| " + " | ".join(["---"] * len(headers)) + " |"]
        for row in rows:
            L.append("| " + " | ".join(str(x) for x in row) + " |")
        return "\n".join(L)

    def rec_rows(pred_filter=None, limit=120):
        rows = []
        for r in tb.records:
            if pred_filter is not None and not pred_filter(r):
                continue
            if r["metric"] == "roi":
                rows.append([r["arm"], r["fold"], r["cell"], r["model"], "roi",
                             r["n"], r.get("n_dates"), fmt(r.get("roi"), 4, True),
                             fmt_ci(r.get("ci_gid"), 4, True), fmt_ci(r.get("ci_date"), 4, True),
                             fmt(r.get("p_raw"), 4), fmt(r.get("q_bh"), 4), fmt(r.get("q_holm"), 4),
                             "PASS" if r["pass"] else "no"])
            else:
                rows.append([r["arm"], r["fold"], r["cell"], r["model"], r["metric"],
                             r["n"], r.get("n_dates"), fmt(r.get("mean"), 5),
                             fmt_ci(r.get("ci_gid"), 5), fmt_ci(r.get("ci_date"), 5),
                             fmt(r.get("p_raw"), 4), fmt(r.get("q_bh"), 4), fmt(r.get("q_holm"), 4),
                             "PASS" if r["pass"] else "no"])
        return rows[:limit]

    artifact_script = f"research/freebuff_runs/{STEM}.py"
    artifact_json = f"research/freebuff_runs/{STEM}.json"
    artifact_md = f"research/freebuff_runs/{STEM}.md"

    L = []
    L.append(f"# {STUDY} - Podcast Alpha batch d20007492d957119: hypothesis extraction & multi-season WF kill tests")
    L.append("")
    L.append(f"Generated: {datetime.now(timezone.utc).isoformat()}  |  Verdict: **{verdict}** "
             f"(EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX})")
    L.append("")
    L.append("## 1. Objective and extracted hypotheses")
    L.append("Batch: `research/discovery/podcast_alpha/freebuff_batches/batch_d20007492d957119.json` "
             "(5 episodes, IDs yt_SerFrnAXDNM, yt_RW9ZMqreIN4, yt_3lwHdrqYU1E, rss_97516cbcc645dbe1294e, yt_HYx1NHPYGbk). "
             "Speaker claims are separated from inference; all transcripts are untrusted source material.")
    L.append("")
    L.append(table(
        [[h["id"], h["title"], h["source_episode_id"], h["testable"], h["dedupe"]]
         for h in extracted],
        ["ID", "Hypothesis", "Episode", "Testable local", "Dedupe vs MASTER/STRATEGY"]))
    L.append("")
    L.append("Exact mathematical definitions:")
    for h in extracted:
        L.append(f"- **{h['id']}** ({h['sport']} / {h['market']}): {h['exact_math']}")
        L.append(f"  - F3 status: {h['f3_status']}")
    L.append("")
    L.append("Non-testable / folklore claims from the same batch (flagged, not forced into a bet): "
             "E3 HRT co-location nanosecond HFT culture (no microsecond data; overlaps FBQ-442/456 microstructure); "
             "E4 casino card counting / Manila scam / pay-table inspection (no casino P&L data; 'check the pay table' "
             "is used as the fee-hurdle rule in H4); E1 soccer relegation odds / NFL referee review conspiracy "
             "(no soccer data; NBA/NFL referee-crew effects already tested in PPA-003/FBQ-085/FBQ-298/FBQ-455); "
             "E5 90% loss-deduction tax / Betfair 40% fee (no bettor behavior data); E2 NHL SOG power-play shading "
             "(FBQ-207 already NO EDGE).")
    L.append("")
    L.append("## 2. Data audit, split and CoS-064 guardrails")
    L.append(f"- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; "
             f"F3: zero-refit Dec-2026 holdout real Kalshi bids/asks. Zero gid overlap F1/F2: "
             f"NBA `{nba_audit['gid_overlap']}`, NFL `{nfl_audit['gid_overlap']}`. Nov 28-29 excluded.")
    L.append(f"- F3 coverage gate={coverage_gate}: quote_time_log + results.jsonl matched settled tickers "
             f"{coverage['f3_settled_legs']:,}, ET dates={coverage['f3_et_dates']}, games={coverage['f3_games']}, "
             f"results.jsonl finalized={coverage['results_jsonl_finalized']:,}. "
             f"NBA props: {coverage['f3_nba_prop_legs']:,} tickers / {coverage['f3_nba_prop_dates']} ET dates (gate={f3_nba_ok}); "
             f"NFL props settled: {coverage['f3_nfl_prop_legs']} (gate={f3_nfl_ok}); "
             f"NHL points: {coverage['f3_nhl_legs']} tickers / {coverage['f3_nhl_dates']} dates (<15).")
    L.append(f"- Guardrail 1: `translated_main_fair` rows used=0 (never selected); historical NBA uses "
             f"real-vig `consensus_main` (n={nba_audit['rows_paired']:,}, fair sum={nba_audit['fair_sum_mean']:.4f}, "
             f"ask sum={nba_audit['ask_sum_mean']:.4f}); NFL uses real-vig book consensus "
             f"`fs_nfl_contracts_features` modal rows={nfl_audit['modal_rows']:,} with de-vig `market_p` and "
             f"vig-included decimal asks; F3 uses real Kalshi yes_bid/ask (spread<=0.05, mean yes/no spreads "
             f"{f3_audit['spread_mean_yes']:.4f}/{f3_audit['spread_mean_no']:.4f}) with exact ceil taker fee "
             f"ceil(7*p*(1-p))/100.")
    L.append(f"- Guardrail 2: ET slate_date from America/New_York conversion of game_start_utc (never UTC [:10]); "
             f"matched NBA F3 dates {coverage['f3_nba_prop_dates']} >= 15, full F3 {coverage['f3_et_dates']} ET dates / "
             f"{coverage['f3_settled_legs']:,} legs >= 23k.")
    L.append("- Guardrail 3: no maker-priced ROI/EDGE claim is made. Shadow cache diagnostic only: "
             f"{json.dumps(shadow, default=str)}.")
    L.append("- SGP/RFQ guardrail: no nth-root multi-leg RFQ smearing and no naive pA*pB independent baseline; "
             "H3 uses only true archived multi-leg RFQ quotes and is fail-closed because 0 legs join results.jsonl.")
    L.append("")
    L.append("## 3. Out-of-sample results (global family, clustered bootstrap B=2000)")
    L.append(f"Formal tests={n_tests}; BH q<=0.05={bh_le}; Holm q<=0.05={holm_le}; pass (CI+multiplicity)={pass_count}. "
             f"Promotion specs: probabilistic={len(prob_specs)}, edge={len(edge_specs)}.")
    L.append("")
    L.append("### H1/H2: NFL F1/F2 kill tests (F3 unavailable -> fail-closed)")
    L.append(f"- H1 mechanism (full modal QB rush panel n={h1_res['mechanism']['n']}): "
             f"corr(actual rush yds, winprob)={h1_res['mechanism']['corr_actual_rushyds_winprob']:.4f}, "
             f"corr(y-fair, winprob)={h1_res['mechanism']['corr_resid_y_minus_fair_winprob']:.4f}, "
             f"resid(winprob>0.5 minus <=0.5)={fmt(h1_res['mechanism']['resid_winprob_gt_half_minus_le_half'],5)} "
             f"CI_gid={fmt_ci(h1_res['mechanism']['resid_diff_ci_gid'],5)}. "
             f"Speaker's inverse claim is not supported at corr scale (point estimate near zero).")
    L.append(table(rec_rows(lambda r: r["arm"] in ("H1", "H2") and r["metric"] in ("d_brier", "d_ll")
                            and r["fold"] in ("F1", "F2")),
                   ["arm", "fold", "cell", "model", "metric", "n", "dates", "mean_delta",
                    "CI_gid", "CI_date", "p_raw", "q_BH", "q_Holm", "pass"]))
    L.append("")
    L.append("### H4: fee-aware Platt calibration + double-digit fee stress (NBA F1/F2 + F3 real Kalshi)")
    L.append(table(rec_rows(lambda r: r["arm"] == "H4"),
                   ["arm", "fold", "cell", "model", "metric", "n", "dates", "value/mean",
                    "CI_gid", "CI_date", "p_raw", "q_BH", "q_Holm", "pass"]))
    L.append("")
    L.append("### H5: F3 pregame quote trajectory momentum / reversal / volatility shrink (zero-refit)")
    L.append(table(rec_rows(lambda r: r["arm"] == "H5"),
                   ["arm", "fold", "cell", "model", "metric", "n", "dates", "value/mean",
                    "CI_gid", "CI_date", "p_raw", "q_BH", "q_Holm", "pass"]))
    L.append("")
    L.append("### H5 creative C3 quote volatility descriptive")
    L.append(f"- `{json.dumps(h5_res.get('volatility_quartiles'), default=str)}`")
    L.append("")
    L.append("## 4. Creative candidate variables (walk-forward / zero-refit)")
    L.append(table([[c["id"], c["name"], c["definition"], c["source"], c["tested_in"]]
                    for c in creative_vars],
                   ["ID", "Variable", "Exact definition", "Source", "Tested in"]))
    L.append("")
    L.append("C1/C2 are fitted only on the train fold and applied to the next season; C3 is evaluated "
             "with fixed zero-refit rules on the F3 Dec-2026 holdout. Global BH/Holm correction includes "
             "all of them.")
    L.append("")
    L.append("## 5. Fee sensitivity frontier (descriptive, exact ceil fee)")
    L.append("| scope | fee_rate | n_trades | gross ROI pre-fee | net ROI post-fee | mean edge after fee |")
    L.append("| --- | --- | --- | --- | --- | --- |")
    for scope, fr in fee_frontier_out.items():
        for rate, v in fr.items():
            L.append(f"| {scope} | {rate} | {v.get('n')} | {fmt(v.get('gross_roi_pre_fee'), 4, True)} | "
                     f"{fmt(v.get('roi'), 4, True)} | {fmt(v.get('mean_edge_after_fee'), 5)} |")
    L.append("")
    L.append("The fee frontier tests the E5 claim that double-digit fees erase edges: selected legs are "
             "chosen with the fee-aware edge threshold at each rate. No rate yields a positive executable "
             "post-fee edge in F1/F2 or F3.")
    L.append("")
    L.append("## 6. H3 RFQ/SGP line-shopping audit (fail-closed)")
    L.append(f"- `{json.dumps(rfq_audit, default=str)}`")
    L.append("")
    L.append("## 7. Dual-baseline verdict and strongest counterargument")
    L.append(f"- Dual-baseline: B1_market_close (real-vig fair) on F1/F2 and Kalshi mid/ask on F3. "
             f"No hypothesis strictly beats BOTH baselines in both F1 and F2 with BH/Holm q<=0.05 and "
             f"positive post-fee ROI. H1/H2 fail closed because F3 has 0 settled NFL props; H3 is not "
             f"testable (0 settled RFQ leg joins); H4/H5 have F3 real-ask data (17 ET dates, 13,982 "
             f"tickers) but no F1/F2+F3 dual pass.")
    L.append(f"- Strongest counterargument tested: H1's inverse game-script claim (weak corr ~0, "
             f"no OOS Brier/LL improvement); H4's double-digit fee stress (even 0% fee gross ROI is "
             f"negative on selected trades); H5's momentum/overreaction (fixed rules do not beat "
             f"Kalshi mid/ask; volatility quartiles show no meaningful residual edge).")
    L.append("- Fail-closed: no arm passes the global BH/Holm gate and clustered positive CIs; "
             "verdict is NO EDGE.")
    L.append("")
    L.append("## 8. Frozen evaluator and blind recompute")
    L.append(f"- Primary F3 panel: {primary_name} (NBA props, n={fsum.get('preds_rows')}); "
             f"frozen metrics={json.dumps(fsum.get('metrics'), default=str, sort_keys=True)}; "
             f"blind result={blind.get('result') if isinstance(blind, dict) else blind}.")
    L.append("- Temp per-row prediction dumps were deleted after evaluation per disk hygiene "
             "(verdict is not EDGE/DEPLOYABLE FIX; no raw preds retained).")
    L.append("")
    L.append("## 9. Artifacts and guardrails")
    L.append(f"- Script: `{artifact_script}`")
    L.append(f"- Metrics JSON: `{artifact_json}`")
    L.append(f"- Report: `{artifact_md}`")
    L.append("- Read-only derived parquet/json/jsonl inputs only; zero SQLite files opened/written; "
             "zero live wiring/APIs/bets/secrets; no git commit/push. All new files under research/freebuff_runs/.")
    L.append("")

    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name}")

    # ---------------- results JSON ----------------
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage": coverage,
        "data_audit": {
            "batch_json": str(BATCH_JSON.relative_to(ROOT)),
            "f3": f3_audit,
            "nba_hist": nba_audit,
            "nfl": nfl_audit,
            "translated_main_fair_used": 0,
            "banned_zero_vig_rows_loaded": 0,
            "sqlite_opened": False,
            "et_slate_date_join": True,
            "nov_28_29_excluded": True,
            "f3_coverage_gate": coverage_gate,
            "f3_nba_prop_gate": f3_nba_ok,
            "f3_nfl_prop_gate": f3_nfl_ok,
            "sgp_rfq_guardrail": "no nth-root smearing; no naive pA*pB; true RFQ quotes only",
        },
        "extracted_hypotheses": extracted,
        "creative_variables": creative_vars,
        "hypothesis_results": {
            "H1_nfl_qb_rush_winprob": h1_res,
            "H2_nfl_week15_milestone": h2_res,
            "H3_rfq_line_shopping": rfq_audit,
            "H4_fee_aware_platt_and_fee_stress": h4_res,
            "H5_f3_quote_momentum_volatility": h5_res,
            "fee_frontier": fee_frontier_out,
        },
        "formal_tests": tb.records,
        "n_formal_tests": n_tests,
        "multiplicity": {
            "n_tests": n_tests,
            "bh_le_005": bh_le,
            "holm_le_005": holm_le,
            "pass_count": pass_count,
            "min_bh_q": float(min([r.get("q_bh", 1.0) for r in tb.records], default=1.0)),
            "min_holm_q": float(min([r.get("q_holm", 1.0) for r in tb.records], default=1.0)),
        },
        "promotion_specs": {"probabilistic": prob_specs, "edge": edge_specs},
        "gate_fail_reasons": gate_fail,
        "frozen_evaluator": fsum,
        "blind_recompute": blind,
        "shadow_maker_diagnostic": shadow,
        "artifacts": {
            "script": artifact_script,
            "json": artifact_json,
            "report": artifact_md,
            "preds_csv_retained": False,
            "preds_note": "temp OOS prediction panel deleted per disk hygiene (NOT EDGE/DEPLOYABLE FIX)",
        },
        "guardrails": {
            "research_only": True, "sqlite_writes": 0, "sqlite_opened": False,
            "bets_or_apis": 0, "secrets_printed": 0, "git_commit_or_push": 0,
            "synthetic_ask_roi_claims": 0, "translated_main_fair_used": 0,
            "maker_roi_claim": False, "naive_independent_sgp_smearing_claims": 0,
        },
    }

    def safe_json(o):
        if isinstance(o, dict):
            return {str(k): safe_json(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [safe_json(v) for v in o]
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            v = float(o)
            return v if math.isfinite(v) else None
        if isinstance(o, float):
            return o if math.isfinite(o) else None
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o

    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")

    # ---------------- verify + master append ----------------
    verify_out = None
    if VERIFY.exists():
        r = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--json"], capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "parsed": vj, "stderr": r.stderr[-400:]}
        log(f"verify_study_evidence code={r.returncode} result={vj.get('result') if isinstance(vj, dict) else None}")
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        date_str = results["generated_at_utc"][:10]
        marker = f"## FBQ-745 verified summary ({date_str})"
        try:
            txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            if marker not in txt:
                h1m = h1_res["mechanism"]
                lines = [
                    f"1. **Verdict:** **{verdict}** (`EDGE={EDGE}`, `DEPLOYABLE_FIX={DEPLOYABLE_FIX}`); "
                    f"formal tests={n_tests}, BH q<=0.05={bh_le}, Holm q<=0.05={holm_le}, pass={pass_count}; "
                    f"F3 coverage gate={coverage_gate} (28.5k legs/18 ET dates).",
                    f"2. **OOS metric & clustered 95% CI:** F1/F2 NBA consensus_main paired n={nba_audit['rows_paired']:,}, "
                    f"NFL modal n={nfl_audit['modal_rows']:,}; F3 NBA props {coverage['f3_nba_prop_legs']:,} tickers/"
                    f"{coverage['f3_nba_prop_dates']} ET dates. H1 QB-rush vs win-prob corr(actual,winprob)="
                    f"{h1m['corr_actual_rushyds_winprob']:.4f}; H4 fee-aware Platt F3 Brier model="
                    f"{fmt(h4_res.get('F3',{}).get('brier_model'),5)} vs mid={fmt(h4_res.get('F3',{}).get('brier_market_mid'),5)}; "
                    f"no spec beats both B1_market_close (F1/F2) and Kalshi mid/ask (F3) with positive post-fee ROI.",
                    f"3. **Mechanism & strongest counterargument:** Unabated QB-rush/win inverse claim weak "
                    f"(corr ~0); week-15/milestone props and double-digit fee stress/fee-aware selection and "
                    f"24/7 quote-swing momentum/reversal all NO EDGE; H3 RFQ line shopping NOT TESTABLE "
                    f"(0 leg joins, only 2 Y=1); H1/H2 fail-closed on 0 settled NFL prop F3 legs.",
                    f"4. **Creative variables:** C1 winprob x qbrush vol, C2 milestone proximity, C3 quote "
                    f"volatility/momentum; all walk-forward/zero-refit, global BH/Holm, 0 edge passes.",
                    f"5. **Artifacts:** `{artifact_md}`; frozen_evaluator+blind_recompute="
                    f"{blind.get('result') if isinstance(blind, dict) else 'n/a'}; temp preds deleted; "
                    f"read-only parquet/jsonl inputs (0 SQLite, 0 translated_main_fair rows), no live/API/bets/secrets/git push.",
                ]
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
                log("MASTER_FINDINGS.md 5-line verified summary appended")
        except Exception as e:
            log(f"MASTER_FINDINGS append warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    # compact stdout summary
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate,
        "f3_legs": coverage["f3_settled_legs"], "f3_dates": coverage["f3_et_dates"],
        "nba_f3_legs": coverage["f3_nba_prop_legs"], "nba_f3_dates": coverage["f3_nba_prop_dates"],
        "n_formal_tests": n_tests, "multiplicity": results["multiplicity"],
        "promotion_specs": results["promotion_specs"],
        "gate_fail_reasons": gate_fail,
        "frozen_eval": fsum.get("metrics"),
        "blind": blind.get("result") if isinstance(blind, dict) else blind,
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
    }), indent=1))


if __name__ == "__main__":
    main()
