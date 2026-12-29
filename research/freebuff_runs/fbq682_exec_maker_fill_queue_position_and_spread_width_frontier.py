#!/usr/bin/env python3
"""FBQ-682: Maker-Fill Microstructure: Conditioning Bid / Bid+1c Posting on
Quoted Spread Width (1c vs 2c vs 3-5c) & Orderbook Depth Asymmetry.

Research only. Zero live wiring. Read-only inputs. All outputs under
research/freebuff_runs/. SQLite opened only with URI mode=ro (odds_hist audit);
raw shadow_quotes.db is NOT opened (offloaded by Backup Bot); fill-conditional
maker simulation uses maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
(diagnostic, 10 ET dates < 15) AND on the full 20-date Dec-2026 quote_time_log
settled panel (15+ ET dates gate).
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sqlite3
import subprocess
import sys
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-682"
STEM = "fbq682_exec_maker_fill_queue_position_and_spread_width_frontier"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq682_work"

LEGS = HERE / "fs_parlay_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NFL_DS = HERE / "fs_nfl_dataset.parquet"
NCAAB_GBDT = HERE / "fs_gbdt_ncaab_games_features.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
RESULTS_SV = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
ODDS_DB = ROOT / "data/odds_hist.db"

B_BOOT = 2000
SEED = 682001
MIN_N = 50
ET = "America/New_York"
F3_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS",
             "KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
             "KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME"]
REAL_PRICE_SOURCES = ("consensus_main", "book_contract", "book_game_contract")
NCAAB_GAMES = ("KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME")
NBA_SERIES = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT")
SPREAD_LABELS = [("1c", 0.0, 0.011), ("2c", 0.011, 0.021), ("3-5c", 0.021, 0.0501)]
DEPTH_LABELS = ["BID_HEAVY", "BALANCED", "ASK_HEAVY"]


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    return str(obj)


def fee_ceil(p):
    if not (math.isfinite(float(p)) and 0 < float(p) < 1):
        return 0.0
    return math.ceil(7.0 * float(p) * (1.0 - float(p)) - 1e-12) / 100.0


def taker_fee_arr(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee_arr(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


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
        # one-sided p for delta < 0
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
        try:
            n_ok = t.get("n") is not None and int(t["n"]) >= MIN_N
        except Exception:
            n_ok = False
        ok = (t.get("p_raw") is not None and np.isfinite(float(t["p_raw"])) and n_ok)
        cg, cd = t.get("ci_gid"), t.get("ci_date")
        if t.get("direction") == "+":
            good = bool(cg is not None and cd is not None and cg[0] is not None and
                        cd[0] is not None and cg[0] > 0 and cd[0] > 0)
        else:
            good = bool(cg is not None and cd is not None and cg[1] is not None and
                        cd[1] is not None and cg[1] < 0 and cd[1] < 0)
        t["pass_bh"] = bool(ok and t["q_bh"] is not None and t["q_bh"] <= 0.05 and good)
        t["pass_holm"] = bool(ok and t["p_holm"] is not None and t["p_holm"] <= 0.05 and good)


def spread_bucket(vals):
    v = np.asarray(vals, float)
    out = np.full(len(v), "NA", dtype=object)
    for name, lo, hi in SPREAD_LABELS:
        m = np.isfinite(v) & (v >= lo - 1e-9) & (v <= hi + 1e-9)
        out[m] = name
    return out


def depth_bucket(vals):
    v = np.asarray(vals, float)
    out = np.full(len(v), "NA", dtype=object)
    out[np.isfinite(v) & (v >= 0.20)] = "BID_HEAVY"
    out[np.isfinite(v) & (v <= -0.20)] = "ASK_HEAVY"
    out[np.isfinite(v) & (v > -0.20) & (v < 0.20)] = "BALANCED"
    return out


def add_depth_features(df):
    df = df.copy()
    for c in ["yes_bid_size", "yes_ask_size"]:
        df[c] = pd.to_numeric(df.get(c), errors="coerce")
    ybs = df["yes_bid_size"].to_numpy(float)
    yas = df["yes_ask_size"].to_numpy(float)
    tot = ybs + yas
    with np.errstate(divide="ignore", invalid="ignore"):
        imb = np.where(tot > 0, (ybs - yas) / tot, np.nan)
    df["depth_imb_yes"] = imb
    side_no = (df["side"].astype(str) == "no").to_numpy()
    own_bid = np.where(side_no, yas, ybs)
    own_ask = np.where(side_no, ybs, yas)
    df["own_bid_size"] = own_bid
    df["own_ask_size"] = own_ask
    df["log_own_bid_size"] = np.log1p(np.clip(np.where(np.isfinite(own_bid), own_bid, 0.0), 0, None))
    df["log_own_ask_size"] = np.log1p(np.clip(np.where(np.isfinite(own_ask), own_ask, 0.0), 0, None))
    df["log_tot_size"] = np.log1p(np.clip(np.where(np.isfinite(tot), tot, 0.0), 0, None))
    df["depth_bucket"] = depth_bucket(imb)
    return df


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    ticker_meta = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rv = r.get("result")
            if rv in ("yes", "no"):
                res[r["ticker"]] = rv
                counts[rv] += 1
                ticker_meta[r["ticker"]] = r
            elif rv not in (None, ""):
                counts["scalar"] += 1
            else:
                counts["other"] += 1
    return res, counts, ticker_meta


def audit_f3_coverage(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq682", rd)
    q = f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) AS legs,
           count(DISTINCT t.ticker) AS tickers,
           count(DISTINCT t.game_key) AS games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq682 r USING(ticker)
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
    SELECT upper(t.sport) AS sport, t.series,
           count(DISTINCT t.ticker||'|'||t.side) AS legs,
           count(DISTINCT t.ticker) AS tickers,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS dates
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq682 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    GROUP BY 1,2 ORDER BY legs DESC
    """
    by = con.execute(q2).fetchdf().to_dict("records")
    return {"global": g, "by_series": by,
            "gate_15_dates_23k_legs": bool(g["dates"] >= 15 and g["legs"] >= 23000)}


def build_f3_panel(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq682", rd)
    q = f"""
    WITH base AS (
      SELECT t.*, r.result,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res_yesno_fbq682 r USING(ticker)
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
    )
    SELECT t.ticker, t.side, upper(t.sport) AS sport, t.series, t.market_type,
           t.line, t.player, t.team, t.game_key, t.game_id, t.event_ticker,
           t.snapshot_id, t.snapshot_ts_utc, t.minutes_to_tip,
           t.bid, t.ask, 0.5*(t.bid+t.ask) AS mid,
           t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
           t.yes_bid_size, t.yes_ask_size, t.volume, t.open_interest,
           t.model_p, t.model_p_raw, t.yes_p_raw, t.main_line_rank,
           t.model_age_min, t.model_source, t.model_version,
           t.game_start_utc,
           timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date,
           r.result
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN picks p ON t.game_key=p.game_key AND upper(t.sport)=p.sport
                AND t.snapshot_id=p.snapshot_id AND t.snapshot_ts_utc=p.snapshot_ts_utc
    JOIN res_yesno_fbq682 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0
    """
    df = con.execute(q).fetchdf()
    df = df.drop_duplicates(subset=["ticker", "side", "snapshot_id"]).reset_index(drop=True)
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["series"] = df["series"].astype(str)
    df["market_type"] = df["market_type"].fillna("").astype(str)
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
    df["spread_bucket"] = spread_bucket(df["spread"])
    df = add_depth_features(df)
    df["alt_flag"] = np.where(
        df["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]) &
        (pd.to_numeric(df["main_line_rank"], errors="coerce") > 1), "ALT",
        np.where(df["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]), "MAIN", "OTHER"))
    return df


def historical_panel(con):
    tmf_n = int(con.execute(
        f"select count(*) from read_parquet('{LEGS}') where price_source='translated_main_fair'"
    ).fetchone()[0])
    cols = [
        "sport", "season", "date", "gid", "market", "side", "line", "alt_dist",
        "ask", "fair", "hit", "price_source",
        "f_p_model", "f_p_market", "f_mean", "f_sd", "f_z", "f_line_vs_modal",
        "f_alt_line", "f_prior_miss", "f_rest_days", "f_b2b", "f_three_in_four",
        "f_travel", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
        "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr", "f_route", "f_snap",
        "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest", "f_wind", "f_temp",
        "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior", "f_rate_prior3",
        "f_toi_trend", "f_backup", "f_close_ml", "f_close_tot", "f_team_gf10",
        "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10", "f_early", "f_min_games",
        "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_home_games",
        "f_away_games", "f_home_cont", "f_away_cont",
    ]
    avail = set(con.execute(f"DESCRIBE SELECT * FROM read_parquet('{LEGS}')").fetchdf()["column_name"])
    cols = [c for c in cols if c in avail]
    collist = ", ".join(cols)
    q = f"""
    SELECT {collist}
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
    for c in [c for c in df.columns if c.startswith("f_") or c in ("ask", "fair", "line", "alt_dist")]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["ask_gap"] = df["ask"] - df["fair"]
    df["eff_spread"] = 2.0 * df["ask_gap"]
    df["logit_fair"] = logit(df["fair"])
    df["side_no"] = (df["side"] == "NO").astype(float)
    df["row_id"] = np.arange(len(df))
    return df, tmf_n


def add_hist_pbp_features(con, hist):
    con.register("hist_base_fbq682", hist[["row_id", "gid", "sport", "market"]])
    feats = []
    try:
        q = f"""
        SELECT h.row_id,
               avg(b.pace_game) AS pbp_pace, avg(b.blowout_proxy) AS pbp_blowout,
               avg(b.rest_adv) AS pbp_rest_adv, avg(b.dvp_stat) AS pbp_dvp_stat,
               avg(b.p_min_lt24) AS pbp_p_min_lt24
        FROM hist_base_fbq682 h
        JOIN read_parquet('{NBA_BASE}') b ON h.gid = CAST(b.gid AS VARCHAR) AND h.market = b.stat
        WHERE h.sport = 'NBA'
        GROUP BY h.row_id
        """
        f = con.execute(q).fetchdf()
        feats.append(f)
    except Exception as e:
        log(f"NBA pbp features failed: {e}")
    try:
        q = f"""
        SELECT h.row_id,
               avg(d.pp_share) AS pbp_pp_share, avg(d.cur_toi) AS pbp_toi,
               avg(d.close_p_ml) AS pbp_close_ml, avg(d.rest) AS pbp_rest,
               avg(d.backup) AS pbp_backup
        FROM hist_base_fbq682 h
        JOIN read_parquet('{NHL_DS}') d ON h.gid = CAST(d.gid AS VARCHAR)
        WHERE h.sport = 'NHL'
        GROUP BY h.row_id
        """
        feats.append(con.execute(q).fetchdf())
    except Exception as e:
        log(f"NHL pbp features failed: {e}")
    try:
        q = f"""
        SELECT h.row_id,
               avg(d.team_spread) AS pbp_team_spread, avg(d.total_line) AS pbp_total_line,
               avg(d.wind_mph) AS pbp_wind, avg(d.temp_f) AS pbp_temp,
               avg(d.snap_pct) AS pbp_snap_pct, avg(d.target_share) AS pbp_target_share,
               avg(d.wopr) AS pbp_wopr
        FROM hist_base_fbq682 h
        JOIN read_parquet('{NFL_DS}') d ON h.gid = CAST(d.gid AS VARCHAR)
        WHERE h.sport = 'NFL'
        GROUP BY h.row_id
        """
        feats.append(con.execute(q).fetchdf())
    except Exception as e:
        log(f"NFL pbp features failed: {e}")
    try:
        q = f"""
        SELECT h.row_id,
               avg(g.net_diff) AS pbp_net_diff, avg(g.pace_avg) AS pbp_pace_avg,
               avg(g.rest_diff) AS pbp_rest_diff, avg(g.home_b2b) AS pbp_home_b2b,
               avg(g.early) AS pbp_early, avg(g.neutral) AS pbp_neutral
        FROM hist_base_fbq682 h
        JOIN read_parquet('{NCAAB_GBDT}') g ON h.gid = CAST(g.game_id AS VARCHAR)
        WHERE h.sport = 'NCAAB'
        GROUP BY h.row_id
        """
        feats.append(con.execute(q).fetchdf())
    except Exception as e:
        log(f"NCAAB pbp features failed: {e}")
    if feats:
        ff = pd.concat(feats, ignore_index=True)
        ff = ff.drop_duplicates("row_id")
        hist = hist.merge(ff, on="row_id", how="left")
    else:
        hist = hist.copy()
    pbp_cols = [c for c in hist.columns if c.startswith("pbp_")]
    for c in pbp_cols:
        hist[c] = pd.to_numeric(hist[c], errors="coerce")
    return hist, pbp_cols


# ---------------------------------------------------------------------------
# Historical F1/F2 eval
# ---------------------------------------------------------------------------
HIST_CAND = {
    "NBA": ["f_mean", "f_sd", "f_z", "f_rest_days", "f_b2b", "f_three_in_four",
            "f_travel", "f_dvp", "f_blowout", "f_prior_over", "f_pct_min24",
            "f_ewm5_stat", "f_ewm5_usage", "f_line_vs_modal",
            "pbp_pace", "pbp_blowout", "pbp_rest_adv", "pbp_dvp_stat", "pbp_p_min_lt24"],
    "NHL": ["f_mean", "f_sd", "f_z", "f_toi", "f_pp_share", "f_shifts", "f_backup",
            "f_close_ml", "f_team_gf10", "f_team_ga10", "f_rest_days", "f_prior_over",
            "f_ewm5_stat", "f_line_vs_modal",
            "pbp_pp_share", "pbp_toi", "pbp_close_ml", "pbp_rest", "pbp_backup"],
    "NFL": ["f_mean", "f_sd", "f_z", "f_target_share", "f_wopr", "f_route", "f_snap",
            "f_spread", "f_total", "f_implied", "f_rest_days", "f_wind", "f_temp",
            "f_prior_over", "f_ewm5_stat", "f_line_vs_modal",
            "pbp_team_spread", "pbp_total_line", "pbp_wind", "pbp_temp",
            "pbp_snap_pct", "pbp_target_share", "pbp_wopr"],
    "NCAAB": ["f_mean", "f_sd", "f_z", "f_pace", "f_tempo", "f_pred_tempo", "f_neutral",
              "f_early", "f_rest_days", "f_prior_over", "f_line_vs_modal",
              "pbp_net_diff", "pbp_pace_avg", "pbp_rest_diff", "pbp_home_b2b",
              "pbp_early", "pbp_neutral"],
}


def _hist_base_design(df, markets):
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


def _fit_hist_predict(train, test, mode, pbp_cols, cutpoints):
    markets = sorted(train["market"].astype(str).unique())[1:]
    if mode == "RECAL_FAIR":
        Xtr = _hist_base_design(train, markets)
        Xte = _hist_base_design(test, markets)
    elif mode == "SPREAD_COND":
        def design(df, cuts):
            base = _hist_base_design(df, markets)
            lf = logit(df["fair"].to_numpy(float))
            ef = df["eff_spread"].to_numpy(float)
            sn = df["side_no"].to_numpy(float)
            lo, hi = cuts
            b2 = np.where(np.isfinite(ef), (ef > lo).astype(float), 0.0)
            b3 = np.where(np.isfinite(ef), (ef > hi).astype(float), 0.0)
            extra = np.column_stack([
                ef, np.log1p(np.clip(ef, 0, None)), b2, b3,
                lf * b2, lf * b3, sn * b2, sn * b3,
            ])
            return np.hstack([base, extra])
        Xtr = design(train, cutpoints)
        Xte = design(test, cutpoints)
    elif mode == "PBP_CAND":
        cols = [c for c in pbp_cols if c in train.columns]
        def design_pbp(df):
            base = _hist_base_design(df, markets)
            extra = df[cols].to_numpy(float)
            extra[~np.isfinite(extra)] = np.nan
            return np.hstack([base, extra])
        Xtr = design_pbp(train)
        Xte = design_pbp(test)
    else:
        raise ValueError(mode)
    if mode == "PBP_CAND":
        imp = SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)
        sc = StandardScaler()
        Xtr = sc.fit_transform(imp.fit_transform(Xtr))
        Xte = sc.transform(imp.transform(Xte))
    else:
        imp = SimpleImputer(strategy="median")
        sc = StandardScaler()
        Xtr = sc.fit_transform(imp.fit_transform(Xtr))
        Xte = sc.transform(imp.transform(Xte))
    clf = LogisticRegression(C=0.5, max_iter=1000)
    clf.fit(Xtr, train["y"].to_numpy(int))
    return np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6)


def eval_historical(hist, pbp_cols, tests, out):
    sport_folds = {
        "NBA": [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])],
        "NHL": [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])],
        "NFL": [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])],
        "NCAAB": [("F1", [], ["2024-25"]), ("F2", ["2024-25"], ["2025-26"])],
    }
    result = {}
    for sp, df in hist.groupby("sport", sort=True):
        sp = str(sp)
        pbp_sp = [c for c in HIST_CAND.get(sp, []) if c in df.columns]
        sec = {
            "n": int(len(df)),
            "seasons": sorted(df["season"].unique().tolist()),
            "price_sources": {str(k): int(v) for k, v in df["price_source"].value_counts().items()},
            "pbp_candidate_cols": pbp_sp,
            "pbp_candidate_coverage": {c: float(np.isfinite(df[c]).mean()) for c in pbp_sp},
            "folds": {},
        }
        for fname, train_s, test_s in sport_folds.get(sp, []):
            tr = df[df["season"].isin(train_s)].copy()
            te = df[df["season"].isin(test_s)].copy()
            if len(tr) < MIN_N or len(te) < MIN_N:
                sec["folds"][fname] = {
                    "available": False, "reason": "train or test season absent locally",
                    "train_seasons": train_s, "test_seasons": test_s,
                    "train_n": int(len(tr)), "test_n": int(len(te)),
                }
                continue
            ef = tr["eff_spread"].to_numpy(float)
            ef = ef[np.isfinite(ef)]
            cuts = (float(np.quantile(ef, 1 / 3)), float(np.quantile(ef, 2 / 3))) if len(ef) else (0.0, 0.0)
            fold = {
                "available": True, "train_seasons": train_s, "test_seasons": test_s,
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "test_games": int(te["gid"].nunique()),
                "test_dates": int(te["date"].nunique()),
                "train_eff_spread_cutpoints": [cuts[0], cuts[1]],
                "baseline_brier_fair": float(np.mean((te["y"] - te["fair"]) ** 2)),
                "baseline_ll_fair": float(np.mean(
                    -(te["y"] * np.log(np.clip(te["fair"], 1e-6, 1 - 1e-6)) +
                      (1 - te["y"]) * np.log(np.clip(1 - te["fair"], 1e-6, 1 - 1e-6))))),
                "models": {}, "spread_bucket_scores": [],
            }
            for mode in ["RECAL_FAIR", "SPREAD_COND", "PBP_CAND"]:
                if mode == "PBP_CAND" and not pbp_sp:
                    continue
                try:
                    p = _fit_hist_predict(tr, te, mode, pbp_sp, cuts)
                except Exception as e:
                    fold["models"][mode] = {"error": str(e)}
                    continue
                m = score_pair(te["y"], p, te["fair"], te["gid"], te["date"],
                               seed=SEED + 100 + len(tests))
                fold["models"][mode] = m
                for metric, key_p, ci_key, ll_key in [
                    ("brier", "p_brier", "ci_brier", "delta_brier"),
                    ("logloss", "p_ll", "ci_ll", "delta_ll"),
                ]:
                    add_test(
                        tests, id=f"HIST|{sp}|{fname}|{mode}|{metric}", family="hist_score",
                        hypothesis=f"{mode} beats B1_market_close OOS {metric} ({sp} {fname})",
                        metric=metric, direction="-", n=m["n"], p_raw=m[key_p],
                        ci_gid=m[ci_key + "_gid"], ci_date=m[ci_key + "_date"],
                        extra={"sport": sp, "fold": fname, "model": mode,
                               "baseline": "B1_market_close", "delta_brier": m["delta_brier"],
                               "delta_ll": m["delta_ll"]},
                    )
                if mode == "RECAL_FAIR":
                    te2 = te.copy()
                    te2["p_model"] = p
                    te2["hist_spread_bucket"] = np.where(
                        te2["eff_spread"] <= cuts[0], "TIGHT",
                        np.where(te2["eff_spread"] <= cuts[1], "MID", "WIDE"))
                    for bname, g in te2.groupby("hist_spread_bucket"):
                        if len(g) < 30:
                            continue
                        mm = score_pair(g["y"], g["p_model"], g["fair"], g["gid"], g["date"],
                                        seed=SEED + 150 + len(tests))
                        fold["spread_bucket_scores"].append({
                            "bucket": str(bname), "n": mm["n"],
                            "brier_model": mm["brier_model"], "brier_fair": mm["brier_base"],
                            "delta_brier": mm["delta_brier"], "ci_brier_gid": mm["ci_brier_gid"],
                            "delta_ll": mm["delta_ll"], "p_brier": mm["p_brier"],
                            "p_ll": mm["p_ll"],
                        })
            sec["folds"][fname] = fold
        result[sp] = sec
    out["historical"] = result


# ---------------------------------------------------------------------------
# F3 eval: score, WF conditioning models, taker ROI
# ---------------------------------------------------------------------------
def _f3_features(df, kind):
    cols = {}
    lmid = logit(df["mid"].to_numpy(float))
    cols["logit_mid"] = lmid
    cols["side_no"] = df["side_no"].to_numpy(float)
    cols["spread"] = df["spread"].to_numpy(float)
    cols["half_spread"] = df["half_spread"].to_numpy(float)
    cols["ask_gap"] = df["ask_gap"].to_numpy(float)
    cols["depth_imb"] = pd.to_numeric(df["depth_imb_yes"], errors="coerce").fillna(0.0).to_numpy(float)
    cols["log_own_bid"] = df["log_own_bid_size"].to_numpy(float)
    cols["log_own_ask"] = df["log_own_ask_size"].to_numpy(float)
    cols["log_tot_size"] = df["log_tot_size"].to_numpy(float)
    cols["log_volume"] = np.log1p(pd.to_numeric(df.get("volume"), errors="coerce").fillna(0).clip(lower=0).to_numpy(float))
    cols["log_oi"] = np.log1p(pd.to_numeric(df.get("open_interest"), errors="coerce").fillna(0).clip(lower=0).to_numpy(float))
    cols["minutes_to_tip"] = pd.to_numeric(df["minutes_to_tip"], errors="coerce").to_numpy(float)
    cols["log_lines"] = np.log1p(pd.to_numeric(df.get("line"), errors="coerce").abs().fillna(0).to_numpy(float))
    if kind in ("MP_MID", "MICRO_COND"):
        p = pd.to_numeric(df["model_p"], errors="coerce").to_numpy(float)
        cols["logit_model"] = logit(np.clip(p, 1e-6, 1 - 1e-6))
        cols["model_minus_mid"] = np.clip(p, 0, 1) - df["mid"].to_numpy(float)
    if kind == "MICRO_COND":
        sb = df["spread_bucket"].astype(str).to_numpy()
        db = df["depth_bucket"].astype(str).to_numpy()
        b2 = (sb == "2c").astype(float)
        b3 = (sb == "3-5c").astype(float)
        dh = (db == "BID_HEAVY").astype(float)
        da = (db == "ASK_HEAVY").astype(float)
        lm = cols["logit_mid"]
        lmod = cols["logit_model"]
        cols["spread_2c"] = b2
        cols["spread_35c"] = b3
        cols["depth_bid_heavy"] = dh
        cols["depth_ask_heavy"] = da
        cols["mid_x_35c"] = lm * b3
        cols["mid_x_2c"] = lm * b2
        cols["model_x_35c"] = lmod * b3
        cols["model_x_2c"] = lmod * b2
        cols["mid_x_depth"] = lm * cols["depth_imb"]
        cols["model_x_depth"] = lmod * cols["depth_imb"]
        cols["alt_flag"] = (df["alt_flag"].astype(str).to_numpy() == "ALT").astype(float)
    keys = list(cols.keys())
    return np.column_stack([cols[k] for k in keys]), keys


def _wf_predict(f3, kind, require_mp, model_name, C=0.3):
    dates = sorted(f3["date"].astype(str).unique())
    parts = []
    for i, dt in enumerate(dates):
        if i == 0:
            continue
        train = f3[f3["date"].astype(str) < dt].copy()
        test = f3[f3["date"].astype(str) == dt].copy()
        if require_mp:
            train = train[train["model_p"].notna() & train["model_p"].between(1e-6, 1 - 1e-6) &
                          train["mid"].between(1e-6, 1 - 1e-6)]
            test = test[test["model_p"].notna() & test["model_p"].between(1e-6, 1 - 1e-6) &
                        test["mid"].between(1e-6, 1 - 1e-6)]
        if len(train) < 200 or len(test) < 20:
            continue
        Xtr, names = _f3_features(train, kind)
        Xte, _ = _f3_features(test, kind)
        imp = SimpleImputer(strategy="median")
        sc = StandardScaler()
        Xtr = sc.fit_transform(imp.fit_transform(Xtr))
        Xte = sc.transform(imp.transform(Xte))
        clf = LogisticRegression(C=C, max_iter=1000)
        clf.fit(Xtr, train["y"].to_numpy(int))
        p = np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6)
        part = test[[
            "ticker", "side", "date", "gid", "sport", "series", "market_type",
            "spread_bucket", "depth_bucket", "alt_flag", "y", "mid", "ask",
            "model_p", "bid", "spread", "depth_imb_yes",
        ]].copy()
        part["p_model"] = p
        part["model_name"] = model_name
        parts.append(part)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def eval_f3(f3, tickers, tests, out):
    # ---- head-to-head MODEL_P vs Kalshi mid/ask ----
    f3m = f3[f3["model_p"].notna() & f3["model_p"].between(1e-6, 1 - 1e-6) &
             f3["mid"].between(1e-6, 1 - 1e-6) & f3["ask"].between(1e-6, 1 - 1e-6)].copy()
    h2h = {"MODEL_P": {}}
    scopes = [("ALL", f3m), ("NBA", f3m[f3m["sport"] == "NBA"]),
              ("NHL", f3m[f3m["sport"] == "NHL"]),
              ("NCAAB", f3m[f3m["sport"] == "NCAAB"]),
              ("NCAAB_GAME", f3m[f3m["series"].isin(NCAAB_GAMES)]),
              ("NCAAB_ALT", f3m[(f3m["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) &
                                 (f3m["alt_flag"] == "ALT")]),
              ("NCAAB_MAIN", f3m[(f3m["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) &
                                  (f3m["alt_flag"] == "MAIN")])]
    for bname, lo, hi in [("ALL", 0.0, 1.0), ("1c", 0.0, 0.011), ("2c", 0.011, 0.021),
                           ("3-5c", 0.021, 0.0501)]:
        scopes.append((f"SPREAD_{bname}", f3m[(f3m["spread"] >= lo - 1e-9) & (f3m["spread"] <= hi + 1e-9)]))
    for scope, sub in scopes:
        if len(sub) < MIN_N:
            continue
        m_mid = score_pair(sub["y"], sub["model_p"], sub["mid"], sub["gid"], sub["date"],
                           seed=SEED + 200 + len(tests))
        m_ask = score_pair(sub["y"], sub["model_p"], sub["ask"], sub["gid"], sub["date"],
                           seed=SEED + 220 + len(tests))
        h2h["MODEL_P"][scope] = {
            "n": int(len(sub)), "dates": int(sub["date"].nunique()),
            "vs_Kalshi_mid": m_mid, "vs_Kalshi_ask": m_ask,
        }
        for metric, key_p, ci_key in [("brier", "p_brier", "ci_brier"),
                                      ("logloss", "p_ll", "ci_ll")]:
            add_test(
                tests, id=f"F3|{scope}|MODEL_P|Kalshi_mid|{metric}", family="f3_score",
                hypothesis=f"MODEL_P beats Kalshi mid OOS {metric} ({scope})",
                metric=metric, direction="-", n=m_mid["n"], p_raw=m_mid[key_p],
                ci_gid=m_mid[ci_key + "_gid"], ci_date=m_mid[ci_key + "_date"],
                extra={"scope": scope, "model": "MODEL_P", "baseline": "Kalshi_mid",
                       "delta_brier": m_mid["delta_brier"], "delta_ll": m_mid["delta_ll"]},
            )
    out["f3_head_to_head"] = h2h
    out["f3_modeled_panel"] = {
        "n": int(len(f3m)), "tickers": int(f3m["ticker"].nunique()),
        "games": int(f3m["gid"].nunique()), "dates": int(f3m["date"].nunique()),
        "by_spread_bucket": {str(k): int(v) for k, v in f3m["spread_bucket"].value_counts().items()},
        "by_depth_bucket": {str(k): int(v) for k, v in f3m["depth_bucket"].value_counts().items()},
    }

    # ---- WF models conditioned on microstructure ----
    wf_specs = [("WF_MID_RECAL", "MID", False, 0.2),
                ("WF_MP_MID", "MP_MID", True, 0.3),
                ("WF_MICRO_COND", "MICRO_COND", True, 0.2)]
    wf_res, wf_preds = {}, {}
    for name, kind, req_mp, C in wf_specs:
        wf = _wf_predict(f3, kind, req_mp, name, C=C)
        wf_preds[name] = wf
        if len(wf) == 0:
            wf_res[name] = {"available": False}
            continue
        rec = {"available": True, "n": int(len(wf)), "dates": int(wf["date"].nunique()),
               "overall": {}, "by_sport": {}, "by_spread": {}, "by_depth": {}, "by_alt": {}}
        subsets = [("overall", wf), ("ALL", wf)]
        for sp, g in wf.groupby("sport"):
            if len(g) >= MIN_N:
                rec["by_sport"][str(sp)] = None
        score_defs = [("ALL", wf)]
        for sp in ["NBA", "NHL", "NCAAB"]:
            g = wf[wf["sport"] == sp]
            if len(g) >= MIN_N:
                score_defs.append((f"{sp}", g))
        for bname, lo, hi in [("1c", 0.0, 0.011), ("2c", 0.011, 0.021), ("3-5c", 0.021, 0.0501)]:
            g = wf[(wf["spread"] >= lo - 1e-9) & (wf["spread"] <= hi + 1e-9)]
            if len(g) >= MIN_N:
                score_defs.append((f"SPREAD_{bname}", g))
        for dname in DEPTH_LABELS:
            g = wf[wf["depth_bucket"] == dname]
            if len(g) >= MIN_N:
                score_defs.append((f"DEPTH_{dname}", g))
        galt = wf[(wf["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) & (wf["alt_flag"] == "ALT")]
        if len(galt) >= MIN_N:
            score_defs.append(("NCAAB_ALT", galt))
        for scope, sub in score_defs:
            m = score_pair(sub["y"], sub["p_model"], sub["mid"], sub["gid"], sub["date"],
                           seed=SEED + 240 + len(tests))
            if scope == "ALL":
                rec["overall"]["Kalshi_mid"] = m
            elif scope.startswith("SPREAD_"):
                rec["by_spread"][scope.replace("SPREAD_", "")] = m
            elif scope.startswith("DEPTH_"):
                rec["by_depth"][scope.replace("DEPTH_", "")] = m
            elif scope == "NCAAB_ALT":
                rec["by_alt"][scope] = m
            else:
                rec["by_sport"][scope] = m
            if scope != "ALL":
                for metric, key_p, ci_key in [("brier", "p_brier", "ci_brier"),
                                              ("logloss", "p_ll", "ci_ll")]:
                    add_test(
                        tests, id=f"F3|{name}|{scope}|Kalshi_mid|{metric}", family="f3_score",
                        hypothesis=f"{name} beats Kalshi mid OOS {metric} ({scope})",
                        metric=metric, direction="-", n=m["n"], p_raw=m[key_p],
                        ci_gid=m[ci_key + "_gid"], ci_date=m[ci_key + "_date"],
                        extra={"scope": scope, "model": name, "baseline": "Kalshi_mid",
                               "delta_brier": m["delta_brier"], "delta_ll": m["delta_ll"]},
                    )
        m_all = rec["overall"]["Kalshi_mid"]
        for metric, key_p, ci_key in [("brier", "p_brier", "ci_brier"),
                                      ("logloss", "p_ll", "ci_ll")]:
            add_test(
                tests, id=f"F3|ALL|{name}|Kalshi_mid|{metric}", family="f3_score",
                hypothesis=f"{name} beats Kalshi mid OOS {metric} (ALL)",
                metric=metric, direction="-", n=m_all["n"], p_raw=m_all[key_p],
                ci_gid=m_all[ci_key + "_gid"], ci_date=m_all[ci_key + "_date"],
                extra={"scope": "ALL", "model": name, "baseline": "Kalshi_mid",
                       "delta_brier": m_all["delta_brier"], "delta_ll": m_all["delta_ll"]},
            )
        wf_res[name] = rec
    out["f3_wf_models"] = {k: v for k, v in wf_res.items()}
    out["f3_wf_models"].pop("ALL", None)

    # ---- Does microstructure conditioning help over WF_MP_MID? ----
    cond_rec = {"available": False}
    if len(wf_preds.get("WF_MICRO_COND", [])) and len(wf_preds.get("WF_MP_MID", [])):
        a = wf_preds["WF_MICRO_COND"]
        b = wf_preds["WF_MP_MID"]
        key = ["ticker", "side", "date"]
        mg = a.merge(b[key + ["p_model"]], on=key, suffixes=("_mc", "_mp"))
        mg = mg[mg["p_model_mc"].notna() & mg["p_model_mp"].notna()].copy()
        cond_rec = {"available": True, "n": int(len(mg)), "subsets": {}}
        sub_defs = [("ALL", mg)]
        for bname, lo, hi in SPREAD_LABELS:
            g = mg[(mg["spread"] >= lo - 1e-9) & (mg["spread"] <= hi + 1e-9)]
            if len(g) >= MIN_N:
                sub_defs.append((f"SPREAD_{bname}", g))
        for dname in DEPTH_LABELS:
            g = mg[mg["depth_bucket"] == dname]
            if len(g) >= MIN_N:
                sub_defs.append((f"DEPTH_{dname}", g))
        galt = mg[(mg["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) & (mg["alt_flag"] == "ALT")]
        if len(galt) >= MIN_N:
            sub_defs.append(("NCAAB_ALT", galt))
        for scope, sub in sub_defs:
            mm = score_pair(sub["y"], sub["p_model_mc"], sub["p_model_mp"],
                            sub["gid"], sub["date"], seed=SEED + 300 + len(tests))
            cond_rec["subsets"][scope] = mm
            for metric, key_p, ci_key in [("brier", "p_brier", "ci_brier"),
                                          ("logloss", "p_ll", "ci_ll")]:
                add_test(
                    tests, id=f"F3_COND|{scope}|MICRO_vs_MP_MID|{metric}", family="f3_cond",
                    hypothesis=f"WF_MICRO_COND beats WF_MP_MID OOS {metric} ({scope})",
                    metric=metric, direction="-", n=mm["n"], p_raw=mm[key_p],
                    ci_gid=mm[ci_key + "_gid"], ci_date=mm[ci_key + "_date"],
                    extra={"scope": scope, "model": "WF_MICRO_COND", "baseline": "WF_MP_MID",
                           "delta_brier": mm["delta_brier"], "delta_ll": mm["delta_ll"]},
                )
    out["f3_micro_conditioning"] = cond_rec

    # ---- F3 real-ask taker ROI arms (exact ceil taker fees) ----
    roi_arms = []
    fee_t = taker_fee_arr(f3["ask"].to_numpy(float))
    f3 = f3.copy()
    f3["taker_cost"] = f3["ask"].to_numpy(float) + fee_t
    f3["taker_pnl"] = f3["y"].to_numpy(float) - f3["taker_cost"].to_numpy(float)
    f3["model_edge"] = f3["model_p"] - f3["mid"]
    roi_scopes = [
        ("ALL", f3),
        ("NBA", f3[f3["sport"] == "NBA"]),
        ("NBA_PROPS", f3[f3["series"].isin(NBA_SERIES)]),
        ("NHL", f3[f3["sport"] == "NHL"]),
        ("NCAAB", f3[f3["sport"] == "NCAAB"]),
        ("NCAAB_GAME", f3[f3["series"].isin(NCAAB_GAMES)]),
        ("NCAAB_ALT", f3[(f3["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) &
                         (f3["alt_flag"] == "ALT")]),
        ("NCAAB_MAIN", f3[(f3["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) &
                          (f3["alt_flag"] == "MAIN")]),
    ]
    for scope, base in roi_scopes:
        for sb_name, lo, hi in [("ALLSPREAD", 0.0, 1.0)] + SPREAD_LABELS:
            sub = base[(base["spread"] >= lo - 1e-9) & (base["spread"] <= hi + 1e-9)].copy()
            if len(sub) < MIN_N:
                continue
            for sig_name, sig in [("ALL_SIDES", np.ones(len(sub), bool)),
                                   ("MODEL_EDGE", sub["model_edge"].to_numpy(float) >= 0.02)]:
                ss = sub[sig]
                if len(ss) < MIN_N:
                    continue
                br = boot_roi(ss["taker_pnl"].to_numpy(float), ss["taker_cost"].to_numpy(float),
                              ss["gid"].to_numpy(), ss["date"].to_numpy(),
                              seed=SEED + 400 + len(roi_arms) * 17)
                rec = {
                    "arm": f"TAKER|{scope}|{sb_name}|{sig_name}",
                    "scope": scope, "spread_bucket": sb_name, "signal": sig_name,
                    "n": int(len(ss)), "dates": int(ss["date"].nunique()),
                    "games": int(ss["gid"].nunique()),
                    "hit_rate": float(ss["y"].mean()), "mean_ask": float(ss["ask"].mean()),
                    "roi": br["roi"], "ci_roi_gid": br["ci_roi_gid"],
                    "ci_roi_date": br["ci_roi_date"], "p_roi": br["p_roi"],
                }
                roi_arms.append(rec)
                add_test(
                    tests, id=f"TAKER|{scope}|{sb_name}|{sig_name}", family="f3_roi",
                    hypothesis=f"taker ROI > 0 (exact ceil fees) {scope}/{sb_name}/{sig_name}",
                    metric="roi", direction="+", n=br["n"], p_raw=br["p_roi"],
                    ci_gid=br["ci_roi_gid"], ci_date=br["ci_roi_date"],
                    extra={"scope": scope, "spread_bucket": sb_name, "signal": sig_name,
                           "dates": rec["dates"], "games": rec["games"], "roi": br["roi"]},
                )
    out["f3_roi_arms"] = roi_arms
    out["_f3m_primary"] = f3m


# ---------------------------------------------------------------------------
# Maker fill simulation (full quote_time_log 20 ET dates + shadow diagnostic)
# ---------------------------------------------------------------------------
def _maker_extra_boot(sub, lim_col, fill_col, B=B_BOOT, seed=SEED):
    """Cluster bootstrap for adverse selection, fill ROI and net edge vs mid."""
    L = sub[lim_col].to_numpy(float)
    f = sub[fill_col].to_numpy(bool).astype(float)
    y = sub["hit"].to_numpy(float)
    mid = pd.to_numeric(sub["mid"], errors="coerce").to_numpy(float)
    fee_m = maker_fee_arr(L)
    cost = L + fee_m
    pnl_f = f * (y - cost)
    cost_f = f * cost
    edge_row = f * (y - mid - fee_m)
    ok_edge = f * np.isfinite(mid)
    adv_row_fill = f * y
    adv_row_all = y
    n_fill = float(f.sum())
    if n_fill <= 0:
        return {"n_fill": 0}
    point = {
        "adverse_vs_all": float(adv_row_fill.sum() / n_fill - y.mean()),
        "roi_fill_ceil": float(pnl_f.sum() / cost_f.sum()) if cost_f.sum() > 0 else None,
        "edge_vs_mid_fill": float(edge_row.sum() / ok_edge.sum()) if ok_edge.sum() > 0 else None,
    }
    out = {"point": point}
    for name, codes_raw, off in [("gid", sub["gid"].to_numpy(), 51),
                                  ("date", sub["slate_date"].to_numpy(), 57)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_{name}"] = {
                "adverse_vs_all": [point["adverse_vs_all"], point["adverse_vs_all"]],
                "roi_fill_ceil": [point["roi_fill_ceil"], point["roi_fill_ceil"]],
                "edge_vs_mid_fill": [point["edge_vs_mid_fill"], point["edge_vs_mid_fill"]],
                "p_adv_neg": 0.5, "p_roi_pos": 0.5, "p_edge_pos": 0.5,
            }
            continue
        vals = [
            np.ones(len(L)), f, y, adv_row_fill, pnl_f, cost_f, edge_row, ok_edge,
        ]
        M = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in vals]).T
        rng = np.random.default_rng(seed + off + len(L) % 83)
        idx = rng.integers(0, C, size=(B, C))
        S = np.empty((B, M.shape[1]), dtype=float)
        for k in range(M.shape[1]):
            S[:, k] = M[:, k][idx].sum(1)
        n = np.maximum(S[:, 0], 1e-12)
        nf = S[:, 1]
        ysum = S[:, 2]
        yf = S[:, 3]
        pnlf = S[:, 4]
        costf = S[:, 5]
        edges = S[:, 6]
        okedge = S[:, 7]
        with np.errstate(divide="ignore", invalid="ignore"):
            y_all = ysum / n
            y_fill = np.where(nf > 0, yf / nf, np.nan)
            adv = y_fill - y_all
            roi_f = np.where(costf > 0, pnlf / costf, np.nan)
            edge = np.where(okedge > 0, edges / okedge, np.nan)
        def _ci(a):
            a = a[np.isfinite(a)]
            if len(a) < 2:
                return [None, None]
            return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]
        def _p_ge0(a):
            a = a[np.isfinite(a)]
            return float((np.sum(a >= 0) + 1) / (len(a) + 1)) if len(a) else None
        def _p_le0(a):
            a = a[np.isfinite(a)]
            return float((np.sum(a <= 0) + 1) / (len(a) + 1)) if len(a) else None
        out[f"ci_{name}"] = {
            "adverse_vs_all": _ci(adv),
            "roi_fill_ceil": _ci(roi_f),
            "edge_vs_mid_fill": _ci(edge),
            "p_adv_neg": _p_ge0(adv),
            "p_roi_pos": _p_le0(roi_f),
            "p_edge_pos": _p_le0(edge),
        }
    cg, cd = out["ci_gid"], out["ci_date"]
    out["p_adv_neg"] = max([x for x in [cg.get("p_adv_neg"), cd.get("p_adv_neg")] if x is not None], default=None)
    out["p_roi_pos"] = max([x for x in [cg.get("p_roi_pos"), cd.get("p_roi_pos")] if x is not None], default=None)
    out["p_edge_pos"] = max([x for x in [cg.get("p_edge_pos"), cd.get("p_edge_pos")] if x is not None], default=None)
    return out


def run_maker_sim(mfs, tests, out):
    res = {"available": False}
    try:
        log("maker sim: loading full quote_time_log settled panel via maker_fill_simulator")
        quotes = mfs.load_quote_panel(QUOTE_GLOB, str(RESULTS_JL), F3_SERIES,
                                      spread_max=0.05, bad_mmdd=("11-28", "11-29"))
        if len(quotes) == 0:
            res["error"] = "empty quote panel"
            return res
        # merge depth sizes + main_line_rank by ticker+snapshot timestamp
        con = duckdb.connect()
        con.execute("set threads=2")
        qsz = f"""
        SELECT ticker, snapshot_ts_utc, yes_bid_size, yes_ask_size, main_line_rank
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE side='yes' AND pregame AND ask_valid AND bid>0 AND ask>0 AND ask<1
          AND (ask-bid)>=0 AND (ask-bid)<=0.05 AND minutes_to_tip>0
        """
        sz = con.execute(qsz).fetchdf()
        con.close()
        sz = sz.drop_duplicates(["ticker", "snapshot_ts_utc"]).copy()
        sz["snapshot_ts_utc"] = pd.to_datetime(sz["snapshot_ts_utc"], utc=True)
        for c in ["yes_bid_size", "yes_ask_size", "main_line_rank"]:
            sz[c] = pd.to_numeric(sz[c], errors="coerce")
        quotes = quotes.merge(sz, on=["ticker", "snapshot_ts_utc"], how="left")
        quotes = mfs.add_future_min_ask(quotes)
        entries = mfs.add_resting_orders(quotes, require_future=True)
        if len(entries) == 0:
            res["error"] = "no resting-order entries"
            return res
        entries["spread_bucket"] = spread_bucket(entries["spread"])
        entries = add_depth_features(entries)
        entries["alt_flag"] = np.where(
            entries["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]) &
            (pd.to_numeric(entries["main_line_rank"], errors="coerce") > 1), "ALT",
            np.where(entries["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]), "MAIN", "OTHER"))
        entries["mid"] = 0.5 * (entries["bid"] + entries["ask"])
        ndates = int(entries["slate_date"].nunique())
        log(f"maker sim: entries={len(entries)} dates={ndates} "
            f"tickers={entries['ticker'].nunique()}")

        scopes = [
            ("ALL", entries),
            ("NBA", entries[entries["sport"] == "NBA"]),
            ("NBA_PROPS", entries[entries["series"].isin(NBA_SERIES)]),
            ("NHL", entries[entries["sport"] == "NHL"]),
            ("NCAAB", entries[entries["sport"] == "NCAAB"]),
            ("NCAAB_GAME", entries[entries["series"].isin(NCAAB_GAMES)]),
            ("NCAAB_ALT", entries[(entries["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) &
                                  (entries["alt_flag"] == "ALT")]),
            ("NCAAB_MAIN", entries[(entries["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) &
                                   (entries["alt_flag"] == "MAIN")]),
        ]
        arms = []
        for scope, base in scopes:
            if len(base) == 0:
                continue
            for sb_name, lo, hi in SPREAD_LABELS:
                sub = base[(base["spread"] >= lo - 1e-9) & (base["spread"] <= hi + 1e-9)].copy()
                if len(sub) < MIN_N:
                    continue
                for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c", "L_1c", "fill_1c")]:
                    st = mfs.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                                        seed=SEED + len(arms) * 29, include_date=True)
                    if st is None:
                        continue
                    pt = st.get("point", {})
                    bg = st.get("ci_gid", {}) or {}
                    bd = st.get("ci_date", {}) or {}
                    extra = _maker_extra_boot(sub, lim_col, fill_col, B=B_BOOT,
                                              seed=SEED + 900 + len(arms) * 29)
                    ex_g = extra.get("ci_gid", {}) if isinstance(extra, dict) else {}
                    ex_d = extra.get("ci_date", {}) if isinstance(extra, dict) else {}
                    ex_pt = extra.get("point", {}) if isinstance(extra, dict) else {}
                    arm_name = f"MAKER|{scope}|{sb_name}|{tag}"
                    rec = {
                        "arm": arm_name, "scope": scope, "spread_bucket": sb_name, "limit": tag,
                        "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                        "n_dates": pt.get("n_dates"), "n_games": pt.get("n_games"),
                        "fill_rate": pt.get("fill_rate"),
                        "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                        "mean_ask": pt.get("mean_ask"),
                        "adverse_vs_all": pt.get("adverse_vs_all"),
                        "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                        "adverse_vs_all_ci_date": bd.get("adverse_vs_all"),
                        "roi_fill_ceil": pt.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_date": bd.get("roi_fill_ceil"),
                        "edge_vs_mid_fill": ex_pt.get("edge_vs_mid_fill"),
                        "edge_vs_mid_ci_gid": ex_g.get("edge_vs_mid_fill"),
                        "edge_vs_mid_ci_date": ex_d.get("edge_vs_mid_fill"),
                        "p_adv_neg": extra.get("p_adv_neg"),
                        "p_roi_pos": extra.get("p_roi_pos"),
                        "p_edge_pos": extra.get("p_edge_pos"),
                    }
                    arms.append(rec)
                    # formal tests: adverse selection < 0; ROI > 0; net edge vs mid > 0
                    add_test(
                        tests, id=f"{arm_name}|AS", family="maker_as",
                        hypothesis=f"fill adverse selection < 0 {scope}/{sb_name}/{tag}",
                        metric="adverse_vs_all", direction="-",
                        n=pt.get("n_fill"), p_raw=extra.get("p_adv_neg"),
                        ci_gid=ex_g.get("adverse_vs_all"), ci_date=ex_d.get("adverse_vs_all"),
                        extra={"scope": scope, "spread_bucket": sb_name, "limit": tag,
                               "dates": pt.get("n_dates"), "n_fill": pt.get("n_fill"),
                               "adverse_vs_all": pt.get("adverse_vs_all")},
                    )
                    add_test(
                        tests, id=f"{arm_name}|ROI", family="maker_roi",
                        hypothesis=f"fill-conditional maker ROI > 0 {scope}/{sb_name}/{tag}",
                        metric="roi_fill", direction="+",
                        n=pt.get("n_fill"), p_raw=extra.get("p_roi_pos"),
                        ci_gid=bg.get("roi_fill_ceil"), ci_date=bd.get("roi_fill_ceil"),
                        extra={"scope": scope, "spread_bucket": sb_name, "limit": tag,
                               "dates": pt.get("n_dates"), "roi_fill_ceil": pt.get("roi_fill_ceil")},
                    )
                    add_test(
                        tests, id=f"{arm_name}|MID", family="maker_edge",
                        hypothesis=f"fill-conditional net maker edge vs Kalshi mid > 0 {scope}/{sb_name}/{tag}",
                        metric="edge_vs_mid", direction="+",
                        n=pt.get("n_fill"), p_raw=extra.get("p_edge_pos"),
                        ci_gid=ex_g.get("edge_vs_mid_fill"), ci_date=ex_d.get("edge_vs_mid_fill"),
                        extra={"scope": scope, "spread_bucket": sb_name, "limit": tag,
                               "dates": pt.get("n_dates"), "edge_vs_mid_fill": ex_pt.get("edge_vs_mid_fill")},
                    )

        # depth asymmetry arms (ALL + NCAAB_ALT + NCAAB_GAME + NBA)
        depth_arms = []
        for scope, base in [("ALL", entries),
                            ("NCAAB_ALT", entries[(entries["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) &
                                                  (entries["alt_flag"] == "ALT")]),
                            ("NCAAB_GAME", entries[entries["series"].isin(NCAAB_GAMES)]),
                            ("NBA", entries[entries["sport"] == "NBA"])]:
            if len(base) == 0:
                continue
            for dname in DEPTH_LABELS:
                sub = base[base["depth_bucket"] == dname].copy()
                if len(sub) < MIN_N:
                    continue
                for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c", "L_1c", "fill_1c")]:
                    st = mfs.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                                        seed=SEED + 2000 + len(depth_arms) * 23, include_date=True)
                    if st is None:
                        continue
                    pt = st.get("point", {})
                    bg = st.get("ci_gid", {}) or {}
                    bd = st.get("ci_date", {}) or {}
                    extra = _maker_extra_boot(sub, lim_col, fill_col, B=B_BOOT,
                                              seed=SEED + 3000 + len(depth_arms) * 23)
                    ex_g = extra.get("ci_gid", {}) if isinstance(extra, dict) else {}
                    ex_d = extra.get("ci_date", {}) if isinstance(extra, dict) else {}
                    ex_pt = extra.get("point", {}) if isinstance(extra, dict) else {}
                    arm_name = f"MAKER_DEPTH|{scope}|{dname}|{tag}"
                    depth_arms.append({
                        "arm": arm_name, "scope": scope, "depth_bucket": dname, "limit": tag,
                        "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                        "n_dates": pt.get("n_dates"), "n_games": pt.get("n_games"),
                        "fill_rate": pt.get("fill_rate"),
                        "adverse_vs_all": pt.get("adverse_vs_all"),
                        "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                        "adverse_vs_all_ci_date": bd.get("adverse_vs_all"),
                        "roi_fill_ceil": pt.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_date": bd.get("roi_fill_ceil"),
                        "edge_vs_mid_fill": ex_pt.get("edge_vs_mid_fill"),
                        "edge_vs_mid_ci_gid": ex_g.get("edge_vs_mid_fill"),
                        "edge_vs_mid_ci_date": ex_d.get("edge_vs_mid_fill"),
                        "p_adv_neg": extra.get("p_adv_neg"),
                        "p_roi_pos": extra.get("p_roi_pos"),
                        "p_edge_pos": extra.get("p_edge_pos"),
                    })
                    add_test(
                        tests, id=f"{arm_name}|ROI", family="maker_roi",
                        hypothesis=f"fill-conditional maker ROI > 0 {scope}/{dname}/{tag}",
                        metric="roi_fill", direction="+",
                        n=pt.get("n_fill"), p_raw=extra.get("p_roi_pos"),
                        ci_gid=bg.get("roi_fill_ceil"), ci_date=bd.get("roi_fill_ceil"),
                        extra={"scope": scope, "depth_bucket": dname, "limit": tag,
                               "dates": pt.get("n_dates"), "roi_fill_ceil": pt.get("roi_fill_ceil")},
                    )

        # explicit tight-vs-wide difference at bid+1c for ALL and NCAAB_ALT
        spread_diff = []
        for scope, base in [("ALL", entries),
                            ("NCAAB_ALT", entries[(entries["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])) &
                                                  (entries["alt_flag"] == "ALT")]),
                            ("NCAAB_GAME", entries[entries["series"].isin(NCAAB_GAMES)]),
                            ("NBA", entries[entries["sport"] == "NBA"])]:
            if len(base) == 0:
                continue
            for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                           ("bid1c", "L_1c", "fill_1c")]:
                tight = base[base["spread"] <= 0.021 + 1e-9]
                wide = base[(base["spread"] > 0.021) & (base["spread"] <= 0.0501)]
                if len(tight) < MIN_N or len(wide) < MIN_N:
                    continue
                def _fill_roi_stats(sub):
                    L = sub[lim_col].to_numpy(float)
                    f = sub[fill_col].to_numpy(bool).astype(float)
                    y = sub["hit"].to_numpy(float)
                    fee = maker_fee_arr(L)
                    cost = (L + fee) * f
                    pnl = (y - L - fee) * f
                    return pnl, cost, f
                pt_p, pt_c, pt_f = _fill_roi_stats(tight)
                pw_p, pw_c, pw_f = _fill_roi_stats(wide)
                if pt_f.sum() < 20 or pw_f.sum() < 20:
                    continue
                roi_t = float(pt_p.sum() / pt_c.sum()) if pt_c.sum() > 0 else None
                roi_w = float(pw_p.sum() / pw_c.sum()) if pw_c.sum() > 0 else None
                # cluster bootstrap difference in fill ROI (wide - tight) on gid
                codes, C = _code_clusters(np.concatenate([
                    tight["gid"].astype(str).to_numpy(),
                    wide["gid"].astype(str).to_numpy()]))
                n1 = len(tight)
                p_all = np.concatenate([pt_p, pw_p])
                c_all = np.concatenate([pt_c, pw_c])
                w = np.concatenate([np.zeros(n1), np.ones(len(wide))])
                sp_ = np.bincount(codes, weights=p_all * w, minlength=C)
                sc_ = np.bincount(codes, weights=c_all * w, minlength=C)
                tp_ = np.bincount(codes, weights=p_all * (1 - w), minlength=C)
                tc_ = np.bincount(codes, weights=c_all * (1 - w), minlength=C)
                rng = np.random.default_rng(SEED + 5000 + len(spread_diff) * 31)
                idx = rng.integers(0, C, size=(B_BOOT, C))
                rw = sp_[idx].sum(1) / np.maximum(sc_[idx].sum(1), 1e-12)
                rt = tp_[idx].sum(1) / np.maximum(tc_[idx].sum(1), 1e-12)
                diff = rw - rt
                ci = [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))]
                p_pos = float((np.sum(diff <= 0) + 1) / (B_BOOT + 1))
                spread_diff.append({
                    "scope": scope, "limit": tag,
                    "n_tight": int(len(tight)), "n_wide": int(len(wide)),
                    "n_fill_tight": int(pt_f.sum()), "n_fill_wide": int(pw_f.sum()),
                    "roi_tight": roi_t, "roi_wide": roi_w,
                    "roi_diff_wide_minus_tight": (roi_w - roi_t) if (roi_w is not None and roi_t is not None) else None,
                    "ci_diff_gid": ci, "p_diff_pos": p_pos,
                })
                add_test(
                    tests, id=f"MAKER_SPREAD_DIFF|{scope}|{tag}", family="maker_spread_diff",
                    hypothesis=f"wide 3-5c fill ROI > tight 1-2c fill ROI {scope}/{tag}",
                    metric="roi_diff", direction="+",
                    n=int(len(tight) + len(wide)), p_raw=p_pos,
                    ci_gid=ci, ci_date=ci,
                    extra={"scope": scope, "limit": tag, "dates": int(entries["slate_date"].nunique())},
                )

        res = {
            "available": True,
            "source": "quote_time_log + results.jsonl settled (full 15+ ET date panel)",
            "panel_rows_all_snapshots": int(len(quotes)),
            "entry_rows": int(len(entries)),
            "n_unique_tickers": int(entries["ticker"].nunique()),
            "n_dates": ndates,
            "dates": sorted(entries["slate_date"].astype(str).unique().tolist()),
            "date_min": entries["slate_date"].min(),
            "date_max": entries["slate_date"].max(),
            "maker_claim_allowed": bool(ndates >= 15),
            "arms": arms,
            "depth_arms": depth_arms,
            "spread_diff": spread_diff,
        }
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"

    # ---- shadow_sim.parquet diagnostic (10 ET dates < 15) ----
    sh_res = {"available": False}
    try:
        sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        dates = sorted(sh["slate_date"].astype(str).unique().tolist())
        sh["spread_bucket"] = spread_bucket(sh["spread"])
        sh_arms = []
        for scope, base in [("ALL", sh), ("NBA", sh[sh["sport"] == "NBA"]),
                            ("NHL", sh[sh["sport"] == "NHL"]),
                            ("NCAAB", sh[sh["sport"] == "NCAAB"])]:
            if len(base) == 0:
                continue
            for sb_name, lo, hi in SPREAD_LABELS:
                sub = base[(base["spread"] >= lo - 1e-9) & (base["spread"] <= hi + 1e-9)].copy()
                if len(sub) < 30:
                    continue
                for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c", "L_1c", "fill_1c")]:
                    st = mfs.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                                        seed=SEED + 6000 + len(sh_arms) * 19, include_date=True)
                    if st is None:
                        continue
                    pt = st.get("point", {})
                    bg = st.get("ci_gid", {}) or {}
                    bd = st.get("ci_date", {}) or {}
                    sh_arms.append({
                        "arm": f"SHADOW|{scope}|{sb_name}|{tag}",
                        "scope": scope, "spread_bucket": sb_name, "limit": tag,
                        "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                        "fill_rate": pt.get("fill_rate"),
                        "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                        "adverse_vs_all": pt.get("adverse_vs_all"),
                        "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                        "adverse_vs_all_ci_date": bd.get("adverse_vs_all"),
                        "roi_fill_ceil": pt.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_date": bd.get("roi_fill_ceil"),
                        "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                    })
        sh_res = {
            "available": True,
            "source": "fbq404_work/shadow_sim.parquet via maker_fill_simulator.standardize_shadow_cache",
            "rows": int(len(sh)), "n_dates": len(dates), "dates": dates,
            "date_min": dates[0] if dates else None, "date_max": dates[-1] if dates else None,
            "arms": sh_arms,
            "maker_claim_allowed": False,
            "diagnostic_only_lt15_dates": len(dates) < 15,
            "note": "shadow_sim covers 10 ET dates (<15): diagnostic only, not claim-eligible.",
        }
    except Exception as e:
        sh_res["error"] = f"{type(e).__name__}: {e}"
    out["maker_sim"] = res
    out["maker_sim_shadow_diagnostic"] = sh_res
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
        tmp_csv = WORK / "fbq682_f3_preds.csv"
        pdf.to_csv(tmp_csv, index=False)
        outj = WORK / "fbq682_frozen_eval.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "MODEL_P_VS_KALSHI_MID",
               "--family", "fbq682_micro", "--status", "discard",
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
            cpath = WORK / "fbq682_claimed.json"
            with open(cpath, "w") as fh:
                json.dump(claimed, fh)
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
        fsum["error"] = f"{type(e).__name__}: {e}"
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
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------
def _fmt(x, nd=5, pct=False, plus=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{v*100:.2f}%"
    return (f"{v:+.{nd}f}" if plus else f"{v:.{nd}f}")


def _ci_str(ci, pct=False, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{ci[0]*100:.2f}%, {ci[1]*100:.2f}%]"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def build_markdown(o):
    g = o["gates"]
    cov = o["coverage"]
    f3c = cov["f3_quote_time_log"]["global"]
    f3p = o["f3_panel"]
    maker = o.get("maker_sim", {})
    shd = o.get("maker_sim_shadow_diagnostic", {})
    fe = o.get("frozen_evaluator", {})
    bl = o.get("blind_recompute") or {}
    mult = o.get("multiplicity", {})
    L = []
    A = L.append
    A(f"# {STUDY}: Maker-Fill Microstructure: Spread-Width & Orderbook-Depth Conditioning")
    A("")
    A(f"**Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
      f"strict dual-baseline F1/F2 pass={g['strict_f1f2_dual_baseline_certifiable']}; "
      f"maker claim allowed (15+ ET dates)={g['maker_claim_allowed']})")
    A("")
    A("## Summary")
    A(f"- Hypothesis: passive maker adverse selection (`Delta_AS`) concentrates in 1c-2c "
      f"tight-spread books, while 3c-5c wide books (especially NCAAB/NHL alt game-lines) "
      f"yield positive fill-conditional net maker ROI strictly vs Kalshi mid.")
    A(f"- Result: tight-spread vs wide-spread maker adverse selection and fill-conditional "
      f"ROI are reported by spread bucket, sport scope, limit style (bid / bid+1c), and "
      f"depth asymmetry bucket; no arm passes BH q<=0.05 with clustered CIs in the positive "
      f"direction unless listed in gates.")
    A("")
    A("## Coverage & Guardrails")
    A(f"- F3 real Kalshi settled coverage: {f3c['legs']:,} ticker-sides, {f3c['tickers']:,} "
      f"tickers, {f3c['games']:,} games, {f3c['dates']} ET slate dates "
      f"({f3c['date_min']}..{f3c['date_max']}); 15+ date / 23k+ leg gate="
      f"{cov['f3_quote_time_log']['gate_15_dates_23k_legs']}.")
    A(f"- F3 T-60 dedup side panel: {f3p['rows']:,} rows / {f3p['tickers']:,} tickers / "
      f"{f3p['games']:,} games / {f3p['dates']} ET dates; modeled rows={f3p['rows_with_model_p']:,}.")
    A(f"- ET slate_date via America/New_York from `game_start_utc`; Nov 28-29 excluded; "
      f"spread <= 0.05; exact ceil taker fees in ROI arms; DNP/scalar excluded "
      f"(results scalar rows audited={cov['scalar_dnp'].get('results_scalar_rows', 0)}).")
    A(f"- `translated_main_fair` (synthetic zero-vig) rows audited="
      f"{cov['translated_main_fair_rows_audited']:,}, used=0; historical F1/F2 use real-vig "
      f"sources only ({o['historical_coverage']}).")
    A(f"- Maker simulation: full quote_time_log settled panel via `maker_fill_simulator.py` "
      f"({maker.get('n_dates')} ET dates >= 15 => maker_claim_allowed={maker.get('maker_claim_allowed')}); "
      f"`shadow_sim.parquet` diagnostic ({shd.get('n_dates')} ET dates < 15, not claim-eligible).")
    A(f"- Raw `shadow_quotes.db` not opened (offloaded); read-only SQLite audit only on "
      f"`data/odds_hist.db` (`?mode=ro`); zero live wiring/bets/APIs/secrets.")
    A("")
    A("## Historical F1/F2 Walk-Forward vs B1_market_close")
    A("")
    A("| Sport | Fold | Model | n OOS | dBrier | CI gid | dBrier p | dLL | dLL p | Beat B1 |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|---|")
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        sec = o["historical"].get(sp, {})
        for fname, fd in sec.get("folds", {}).items():
            if not fd.get("available"):
                A(f"| {sp} | {fname} | NA (not estimable) | 0 | NA | NA | NA | NA | NA | NA |")
                continue
            for mname, m in fd.get("models", {}).items():
                if not isinstance(m, dict) or "delta_brier" not in m:
                    continue
                A(f"| {sp} | {fname} | {mname} | {m['n']:,} | "
                  f"{_fmt(m['delta_brier'], 5, plus=True)} | {_ci_str(m['ci_brier_gid'])} | "
                  f"{_fmt(m['p_brier'], 4)} | {_fmt(m['delta_ll'], 5, plus=True)} | "
                  f"{_fmt(m['p_ll'], 4)} | "
                  f"{'YES' if (m['delta_brier'] < 0 and m['delta_ll'] < 0) else 'NO'} |")
    A("")
    A(f"- Historical Kalshi mid is absent locally (quote_time_log starts 2026-12-03), so the "
      f"strict dual-baseline (BOTH B1_market_close AND Kalshi mid) cannot be certified on F1/F2. "
      f"Historical B1_market_close BH pass cells={g['hist_b1_beats_cells'] or 'none'}.")
    A("")
    A("## F3 Dec-2026 Score vs Kalshi Mid (real Kalshi quotes)")
    A("")
    A("| Model | Scope | n | Brier model | Brier mid | dBrier | CI gid | dLL | pBrier | pLL |")
    A("|---|---|---:|---:|---:|---:|---|---:|---:|---:|")
    for scope in ["ALL", "NBA", "NHL", "NCAAB", "NCAAB_GAME", "NCAAB_ALT", "NCAAB_MAIN",
                  "SPREAD_1c", "SPREAD_2c", "SPREAD_3-5c"]:
        rec = o["f3_head_to_head"].get("MODEL_P", {}).get(scope)
        if not rec:
            continue
        m = rec["vs_Kalshi_mid"]
        A(f"| MODEL_P | {scope} | {m['n']:,} | {_fmt(m['brier_model'])} | {_fmt(m['brier_base'])} | "
          f"{_fmt(m['delta_brier'], 5, plus=True)} | {_ci_str(m['ci_brier_gid'])} | "
          f"{_fmt(m['delta_ll'], 5, plus=True)} | {_fmt(m['p_brier'], 4)} | {_fmt(m['p_ll'], 4)} |")
    for mname in ["WF_MID_RECAL", "WF_MP_MID", "WF_MICRO_COND"]:
        rec = o.get("f3_wf_models", {}).get(mname, {})
        if not rec.get("available"):
            continue
        m = rec["overall"].get("Kalshi_mid")
        if m:
            A(f"| {mname} | ALL | {m['n']:,} | {_fmt(m['brier_model'])} | {_fmt(m['brier_base'])} | "
              f"{_fmt(m['delta_brier'], 5, plus=True)} | {_ci_str(m['ci_brier_gid'])} | "
              f"{_fmt(m['delta_ll'], 5, plus=True)} | {_fmt(m['p_brier'], 4)} | {_fmt(m['p_ll'], 4)} |")
        for sb in ["1c", "2c", "3-5c"]:
            m2 = rec.get("by_spread", {}).get(sb)
            if m2:
                A(f"| {mname} | SPREAD_{sb} | {m2['n']:,} | {_fmt(m2['brier_model'])} | "
                  f"{_fmt(m2['brier_base'])} | {_fmt(m2['delta_brier'], 5, plus=True)} | "
                  f"{_ci_str(m2['ci_brier_gid'])} | {_fmt(m2['delta_ll'], 5, plus=True)} | "
                  f"{_fmt(m2['p_brier'], 4)} | {_fmt(m2['p_ll'], 4)} |")
    A("")
    A(f"- F3 score cells beating Kalshi mid on BOTH Brier & log-loss with BH q<=0.05: "
      f"{g['f3_score_beats_kalshi_mid_bh'] or 'none'}.")
    A("")
    A("## F3 Real-Ask Taker ROI Arms (exact ceil taker fees)")
    A("")
    A("| Arm | n | dates | hit | mean ask | ROI | CI gid | CI date | p |")
    A("|---|---:|---:|---:|---:|---:|---|---|---:|")
    arms = o.get("f3_roi_arms", [])
    # show key arms (all spreads + spread-bucketed NCAAB/NHL/NBA) compactly
    for r in arms:
        if r["signal"] == "ALL_SIDES" and (r["spread_bucket"] != "ALLSPREAD"):
            A(f"| {r['arm']} | {r['n']:,} | {r['dates']} | {_fmt(r['hit_rate'], 4)} | "
              f"{_fmt(r['mean_ask'], 4)} | {_fmt(r['roi'], 4, pct=True)} | "
              f"{_ci_str(r['ci_roi_gid'], pct=True)} | {_ci_str(r['ci_roi_date'], pct=True)} | "
              f"{_fmt(r['p_roi'], 4)} |")
    A("")
    A(f"- F3 taker ROI arms passing BH q<=0.05 (CI>0, 15+ dates): "
      f"{g['f3_roi_pass_bh_ge15dates']}; any dates={g['f3_roi_pass_bh_any_dates']}.")
    A("")
    A("## Maker Fill-Conditional Simulation & Adverse Selection (full quote_time_log panel)")
    A("")
    A(f"- Panel: {maker.get('entry_rows', 0):,} resting-order entries, "
      f"{maker.get('n_unique_tickers', 0):,} tickers, {maker.get('n_dates', 0)} ET dates "
      f"({maker.get('date_min')}..{maker.get('date_max')}); strict fill rule "
      f"`min future ask <= L` strictly later pre-tip; maker fee ceil 0.0175 rate.")
    A("")
    A("| Arm | n | fill | fill rate | y_fill | Delta_AS | CI gid | fill ROI | ROI CI gid | ROI CI date | edge vs mid |")
    A("|---|---:|---:|---:|---:|---:|---|---:|---|---|---:|")
    for r in maker.get("arms", []):
        if r["scope"] in ("ALL", "NCAAB_GAME", "NCAAB_ALT", "NCAAB_MAIN", "NHL", "NBA_PROPS"):
            A(f"| {r['arm']} | {r['n']:,} | {r['n_fill']:,} | {_fmt(r['fill_rate'], 4)} | "
              f"{_fmt(r['y_fill'], 4)} | {_fmt(r['adverse_vs_all'], 5, plus=True)} | "
              f"{_ci_str(r['adverse_vs_all_ci_gid'])} | {_fmt(r['roi_fill_ceil'], 4, pct=True)} | "
              f"{_ci_str(r['roi_fill_ceil_ci_gid'], pct=True)} | "
              f"{_ci_str(r['roi_fill_ceil_ci_date'], pct=True)} | "
              f"{_fmt(r['edge_vs_mid_fill'], 5, plus=True)} |")
    A("")
    if maker.get("depth_arms"):
        A("### Depth Asymmetry Conditioning (bid-heavy vs balanced vs ask-heavy)")
        A("")
        A("| Arm | n | fill | fill rate | Delta_AS | ROI fill | ROI CI gid | edge vs mid |")
        A("|---|---:|---:|---:|---:|---:|---|---:|")
        for r in maker["depth_arms"]:
            A(f"| {r['arm']} | {r['n']:,} | {r['n_fill']:,} | {_fmt(r['fill_rate'], 4)} | "
              f"{_fmt(r['adverse_vs_all'], 5, plus=True)} | {_fmt(r['roi_fill_ceil'], 4, pct=True)} | "
              f"{_ci_str(r['roi_fill_ceil_ci_gid'], pct=True)} | {_fmt(r['edge_vs_mid_fill'], 5, plus=True)} |")
        A("")
    if maker.get("spread_diff"):
        A("### Wide (3-5c) vs Tight (1-2c) Fill-ROI Difference")
        A("")
        A("| Scope | Limit | n tight | n wide | fills t/w | ROI tight | ROI wide | diff | CI gid | p>0 |")
        A("|---|---|---:|---:|---|---:|---:|---:|---|---:|")
        for r in maker["spread_diff"]:
            A(f"| {r['scope']} | {r['limit']} | {r['n_tight']:,} | {r['n_wide']:,} | "
              f"{r['n_fill_tight']}/{r['n_fill_wide']} | {_fmt(r['roi_tight'], 4, pct=True)} | "
              f"{_fmt(r['roi_wide'], 4, pct=True)} | {_fmt(r['roi_diff_wide_minus_tight'], 4, pct=True)} | "
              f"{_ci_str(r['ci_diff_gid'], pct=True)} | {_fmt(r['p_diff_pos'], 4)} |")
        A("")
    A(f"- Maker arms passing BH q<=0.05 (AS<0 or ROI>0 or edge>0): "
      f"{g['maker_bh_pass_arms'] or 'none'}.")
    A("")
    A("### shadow_sim parquet diagnostic (10 ET dates < 15; not claim-eligible)")
    A("")
    A("| Arm | n | fill | fill rate | Delta_AS | CI gid | fill ROI | ROI CI gid |")
    A("|---|---:|---:|---:|---:|---|---:|---|")
    for r in shd.get("arms", []):
        A(f"| {r['arm']} | {r['n']:,} | {r['n_fill']:,} | {_fmt(r['fill_rate'], 4)} | "
          f"{_fmt(r['adverse_vs_all'], 5, plus=True)} | {_ci_str(r['adverse_vs_all_ci_gid'])} | "
          f"{_fmt(r['roi_fill_ceil'], 4, pct=True)} | {_ci_str(r['roi_fill_ceil_ci_gid'], pct=True)} |")
    A("")
    A("## Multiplicity, Verification & Gates")
    A(f"- Formal tests={mult.get('n_tests')}, tested={mult.get('n_tested')}, "
      f"BH q<=0.05={mult.get('n_pass_bh')}, Holm p<=0.05={mult.get('n_pass_holm')}.")
    A(f"- F3 real-ask taker ROI BH pass with 15+ ET dates: {g['f3_roi_pass_bh_ge15dates']}; "
      f"any dates: {g['f3_roi_pass_bh_any_dates']}.")
    A(f"- Maker claim allowed={g['maker_claim_allowed']}; maker BH pass arms: "
      f"{g['maker_bh_pass_arms'] or 'none'}.")
    A(f"- frozen_evaluator ran={fe.get('ran')} rc={fe.get('frozen_eval_returncode')} "
      f"n={fe.get('n')} metrics={json.dumps(sanitize(fe.get('metrics', {})), sort_keys=True)}.")
    A(f"- blind_recompute result={(bl or {}).get('result')} (numeric reproduction check only); "
      f"temp prediction dumps deleted.")
    A(f"- Reasons: " + "; ".join(g.get("reasons", [])))
    A("")
    A("## Artifacts & Limits")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics: `research/freebuff_runs/{STEM}.json`; "
      f"report: `research/freebuff_runs/{STEM}.md`; shared inputs read-only: "
      f"`research/freebuff_runs/maker_fill_simulator.py`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, "
      f"`research/freebuff_runs/fs_parlay_legs.parquet`.")
    A("- Limits: historical F1/F2 panels carry real-vig closing fair only (no historical Kalshi mid/bid/ask "
      "or quoted spread/depth), so historical spread-width conditioning uses a vig-based effective-spread "
      "proxy; F3 microstructure uses real Kalshi quoted spread and posted size. Maker fills are simulated "
      "with the strict pre-tip ask-crossing rule, not queue-position or partial-fill data. "
      "No live wiring, no bets, no trading API calls, no credential reads, no git push.")
    A("")
    return "\n".join(L)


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

    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM_PY))
    mfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mfs)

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

    odds_audit = {}
    try:
        oc = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        odds_audit["events_max_commence"] = oc.execute("select max(commence_time) from events").fetchone()[0]
        odds_audit["prop_lines_max_snapshot"] = oc.execute("select max(snapshot_ts) from prop_lines").fetchone()[0]
        odds_audit["prop_lines_rows"] = oc.execute("select count(*) from prop_lines").fetchone()[0]
        oc.close()
    except Exception as e:
        odds_audit["error"] = str(e)

    hist, tmf_n = historical_panel(con)
    hist, pbp_cols = add_hist_pbp_features(con, hist)
    hist_cov = {str(k): int(v) for k, v in hist["sport"].value_counts().items()}
    pbp_cov = {c: float(np.isfinite(hist[c]).mean()) for c in pbp_cols}
    log(f"historical real-vig rows: {hist_cov}; translated_main_fair audited={tmf_n}; "
        f"pbp cols={len(pbp_cols)}")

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
        "historical_pbp_feature_coverage": pbp_cov,
        "data_limits": {
            "odds_hist_max_prop_snapshot": odds_audit.get("prop_lines_max_snapshot"),
            "odds_hist_max_event_commence": odds_audit.get("events_max_commence"),
            "odds_hist_rows": odds_audit.get("prop_lines_rows"),
            "raw_shadow_quotes_db_exists": (ROOT / "research/strategy_lab/shadow_quotes.db").exists(),
            "raw_shadow_quotes_db_opened": False,
            "shadow_sim_used": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
        },
    }

    eval_historical(hist, pbp_cols, tests, out)
    log("historical eval done")

    f3 = build_f3_panel(con, res_map)
    f3["line_f"] = pd.to_numeric(f3["line"], errors="coerce")
    f3["player"] = f3["player"].fillna("").astype(str)
    f3["series"] = f3["series"].fillna("").astype(str)
    tickers = f3[f3["side"] == "yes"].drop_duplicates("ticker").copy()
    out["f3_panel"] = {
        "rows": int(len(f3)), "tickers": int(f3["ticker"].nunique()),
        "games": int(f3["gid"].nunique()), "dates": int(f3["date"].nunique()),
        "rows_with_model_p": int(f3["model_p"].notna().sum()),
        "tickers_with_model_p": int(tickers["model_p"].notna().sum()),
        "series_count": int(f3["series"].nunique()),
        "by_sport": {str(k): int(v) for k, v in f3["sport"].value_counts().items()},
        "by_series": {str(k): int(v) for k, v in f3["series"].value_counts().items()},
        "by_spread_bucket": {str(k): int(v) for k, v in f3["spread_bucket"].value_counts().items()},
        "by_depth_bucket": {str(k): int(v) for k, v in f3["depth_bucket"].value_counts().items()},
        "date_list": sorted(f3["date"].unique().tolist()),
        "alt_flag_counts": {str(k): int(v) for k, v in f3["alt_flag"].value_counts().items()},
    }
    log(f"F3 panel: rows={out['f3_panel']['rows']} tickers={out['f3_panel']['tickers']} "
        f"dates={out['f3_panel']['dates']} spread={out['f3_panel']['by_spread_bucket']}")

    eval_f3(f3, tickers, tests, out)
    f3m_primary = out.pop("_f3m_primary")
    log("F3 eval done")

    run_maker_sim(mfs, tests, out)
    log("maker sim done")

    fe, blind = run_frozen_eval(f3m_primary)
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
        "by_family_bh": {
            fam: sum(1 for t in valid if t.get("family") == fam and t.get("pass_bh"))
            for fam in sorted(set(t.get("family", "") for t in tests))
        },
    }

    def model_beats_b1(sp, fold, model):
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
                if mname in ("RECAL_FAIR", "SPREAD_COND", "PBP_CAND") and model_beats_b1(sp, fname, mname):
                    hist_b1_pass[f"{sp}|{fname}|{mname}"] = True
                    hist_b1_any = True

    f3_mid_pass = []
    for mname in ["MODEL_P", "WF_MID_RECAL", "WF_MP_MID", "WF_MICRO_COND"]:
        if mname == "MODEL_P":
            b = next((t for t in valid if t.get("id") == "F3|ALL|MODEL_P|Kalshi_mid|brier"), None)
            l = next((t for t in valid if t.get("id") == "F3|ALL|MODEL_P|Kalshi_mid|logloss"), None)
        else:
            b = next((t for t in valid if t.get("id") == f"F3|ALL|{mname}|Kalshi_mid|brier"), None)
            l = next((t for t in valid if t.get("id") == f"F3|ALL|{mname}|Kalshi_mid|logloss"), None)
        if b and l and b.get("pass_bh") and l.get("pass_bh"):
            f3_mid_pass.append(f"ALL|{mname}")
    for sp in ["NBA", "NHL", "NCAAB", "NCAAB_GAME", "NCAAB_ALT", "NCAAB_MAIN",
               "SPREAD_1c", "SPREAD_2c", "SPREAD_3-5c"]:
        b = next((t for t in valid if t.get("id") == f"F3|{sp}|MODEL_P|Kalshi_mid|brier"), None)
        l = next((t for t in valid if t.get("id") == f"F3|{sp}|MODEL_P|Kalshi_mid|logloss"), None)
        if b and l and b.get("pass_bh") and l.get("pass_bh"):
            f3_mid_pass.append(f"{sp}|MODEL_P")

    f3_roi_pass = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh") and
                   (t.get("extra", {}).get("dates", 0) or 0) >= 15]
    f3_roi_pass_any = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh")]

    maker = out.get("maker_sim", {})
    maker_bh_arms = sorted(set(
        t.get("id", "").rsplit("|", 1)[0] + "|" + t.get("id", "").rsplit("|", 1)[-1]
        for t in valid if t.get("family") in ("maker_as", "maker_roi", "maker_edge") and t.get("pass_bh")))
    maker_roi_pass_15 = [t for t in valid if t.get("family") in ("maker_roi", "maker_edge")
                         and t.get("pass_bh") and (t.get("extra", {}).get("dates", 0) or 0) >= 15]
    maker_as_pass = [t for t in valid if t.get("family") == "maker_as" and t.get("pass_bh")
                     and (t.get("extra", {}).get("dates", 0) or 0) >= 15]

    # strict dual-baseline on F1/F2 requires historical Kalshi mid, absent locally
    strict_f1f2 = False
    maker_claim_allowed = bool(maker.get("maker_claim_allowed"))
    edge = bool(strict_f1f2 and len(f3_roi_pass) > 0)
    deployable_fix = bool(strict_f1f2 and (
        len(f3_mid_pass) > 0 or len(maker_as_pass) > 0 or len(maker_roi_pass_15) > 0))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    gates = {
        "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix, "NO_EDGE": verdict == "NO EDGE",
        "verdict": verdict,
        "hist_kalshi_mid_available_f1f2": False,
        "strict_f1f2_dual_baseline_certifiable": strict_f1f2,
        "hist_b1_beats_any_recal_bh": bool(hist_b1_any),
        "hist_b1_beats_cells": sorted(hist_b1_pass.keys()),
        "f3_score_beats_kalshi_mid_bh": f3_mid_pass,
        "f3_roi_pass_bh_ge15dates": len(f3_roi_pass),
        "f3_roi_pass_bh_any_dates": len(f3_roi_pass_any),
        "maker_claim_allowed": maker_claim_allowed,
        "maker_bh_pass_arms": maker_bh_arms,
        "maker_roi_pass_bh_ge15dates": len(maker_roi_pass_15),
        "maker_as_pass_bh_ge15dates": len(maker_as_pass),
        "f3_coverage_gate": bool(f3_cov.get("gate_15_dates_23k_legs")),
        "reasons": [
            ("Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be "
             "certified: local historical 2023-26 real-vig legs carry close fair only; Kalshi "
             "quote_time_log starts 2026-12-03 (same structural gap as prior FBQ studies)."),
            (f"Against B1_market_close alone, historical models passing BH q<=0.05 on both "
             f"Brier and log-loss: {sorted(hist_b1_pass.keys()) if hist_b1_pass else 'none'}."),
            (f"F3 score pass vs Kalshi mid (BH q<=0.05 both Brier & log-loss): "
             f"{f3_mid_pass if f3_mid_pass else 'none'}; F3 taker ROI pass BH with 15+ ET dates: "
             f"{len(f3_roi_pass)}; any dates: {len(f3_roi_pass_any)}."),
            (f"Maker fill-conditional sim on full quote_time_log panel (dates="
             f"{maker.get('n_dates')}, claim_eligible={maker_claim_allowed}): maker BH pass arms="
             f"{maker_bh_arms if maker_bh_arms else 'none'}; ROI/edge pass BH with 15+ dates="
             f"{len(maker_roi_pass_15)}; AS<0 pass BH with 15+ dates={len(maker_as_pass)}."),
        ],
    }
    out["gates"] = gates
    log(f"gates: {gates['verdict']} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} "
        f"tests={len(tests)} BH={out['multiplicity']['n_pass_bh']}")

    OUT_JSON.write_text(json.dumps(sanitize(out), indent=2))
    OUT_MD.write_text(build_markdown(out))
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")

    ver = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                         capture_output=True, text=True, timeout=120)
    log(f"verify_study_evidence rc={ver.returncode}")
    if ver.returncode == 0:
        f3c = f3_cov["global"]
        shd = out.get("maker_sim_shadow_diagnostic", {})
        marker = "## FBQ-682 verified summary"
        text = MASTER.read_text() if MASTER.exists() else ""
        if marker not in text:
            best_hist = None
            for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
                for fname, fd in out["historical"].get(sp, {}).get("folds", {}).items():
                    if not fd.get("available"):
                        continue
                    for mn, m in fd.get("models", {}).items():
                        if isinstance(m, dict) and "delta_brier" in m:
                            key = (m["delta_brier"], m["delta_ll"])
                            if best_hist is None or key < best_hist[1]:
                                best_hist = (f"{sp}|{fname}|{mn}", key, m["p_brier"], m["p_ll"])
            # key maker summary for NCAAB_ALT 3-5c bid+1c and ALL 1c bid+1c
            def find_arm(arm_name):
                return next((a for a in maker.get("arms", []) if a["arm"] == arm_name), None)
            a_alt_w = find_arm("MAKER|NCAAB_ALT|3-5c|bid1c")
            a_tight = find_arm("MAKER|ALL|1c|bid1c")
            summary = [
                marker,
                (f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); "
                 f"maker-fill adverse selection (`Delta_AS`) and fill-conditional net maker ROI "
                 f"conditioned on quoted spread width (1c/2c/3-5c) and posted-depth asymmetry."),
                (f"2. **Coverage/guardrails:** F3 real Kalshi settled={f3c['legs']:,} legs / "
                 f"{f3c['tickers']:,} tickers / {f3c['games']:,} games across {f3c['dates']} ET dates "
                 f"(gate15/23k={gates['f3_coverage_gate']}); T-60 panel={out['f3_panel']['rows']:,} "
                 f"side rows; translated_main_fair audited={tmf_n:,} used=0; ET slate_date joins, "
                 f"spread<=0.05, exact ceil fees, DNP/scalar excluded."),
                (f"3. **Historical F1/F2 vs B1_market_close:** best OOS cell="
                 + (f"{best_hist[0]} dBrier={best_hist[1][0]:+.5f}, dLL={best_hist[1][1]:+.5f}, "
                    f"pBrier={best_hist[2]:.4f}, pLL={best_hist[3]:.4f}" if best_hist else "NA")
                 + f"; strict dual-baseline F1/F2 pass=False (historical Kalshi mid absent); "
                   f"formal tests={len(tests)}, BH<=0.05={out['multiplicity']['n_pass_bh']}, "
                   f"Holm<=0.05={out['multiplicity']['n_pass_holm']}."),
                (f"4. **Maker sim & F3:** full quote_time_log panel entries={maker.get('entry_rows', 0):,} "
                 f"across {maker.get('n_dates')} ET dates (claim_allowed={maker_claim_allowed}); "
                 f"shadow_sim diagnostic dates={shd.get('n_dates')} (<15 not claim-eligible); "
                 f"ALL 1c bid+1c Delta_AS={_fmt(a_tight.get('adverse_vs_all') if a_tight else None, 5, plus=True)} "
                 f"ROI={_fmt(a_tight.get('roi_fill_ceil') if a_tight else None, 4, pct=True)}; "
                 f"NCAAB_ALT 3-5c bid+1c Delta_AS="
                 f"{_fmt(a_alt_w.get('adverse_vs_all') if a_alt_w else None, 5, plus=True)} "
                 f"ROI={_fmt(a_alt_w.get('roi_fill_ceil') if a_alt_w else None, 4, pct=True)}; "
                 f"F3 taker ROI pass BH (15+ dates)={len(f3_roi_pass)}; maker workset BH pass="
                 f"{len(maker_bh_arms)}."),
                (f"5. **Verification/artifacts:** frozen_evaluator ran={fe.get('ran')} n={fe.get('n')}; "
                 f"blind_recompute={((blind or {}).get('result'))} (reproduction check only); "
                 f"`research/freebuff_runs/{STEM}.py/.json/.md`; intermediate pred dumps deleted; "
                 f"read-only odds_hist.db ?mode=ro audit only; zero SQLite writes/live wiring/bets/"
                 f"APIs/secrets/git push."),
            ]
            with open(MASTER, "a") as fh:
                fh.write("\n" + "\n".join(summary) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS already contains FBQ-682 summary; skipped append")
    else:
        log("verify_study_evidence FAILED; MASTER_FINDINGS append skipped")
        log((ver.stdout or "")[-600:])
    log("done")


if __name__ == "__main__":
    main()
