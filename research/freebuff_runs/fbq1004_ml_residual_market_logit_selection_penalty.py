#!/usr/bin/env python3
"""FBQ-1004: Residual-over-market-logit network with a penalty for large disagreements.

Research only. No bets, no trading APIs, no live model changes, no SQLite writes.
All new files are written under research/freebuff_runs/.

Modes:
  --prereg    Write the preregistration JSON before any scoring.
  --prep      Build compact input panels locally (bounded DuckDB memory) into fbq1004_work/inputs.
  --run       Fit residual networks, run walk-forward folds, bootstraps, H1/H2/H3 and feature
              discovery. Intended to run on Agent37 (reads AGENT37_INPUT_DIR, writes
              AGENT37_OUTPUT_DIR) or locally with --inputs/--out.
  --finalize  Build final metrics JSON + Markdown report from run results JSON.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import spearmanr

SEED = 1004
B_BOOT = 1000
FEE_RATE = 0.07
MIN_TRAIN_ROWS = 200

BASE = Path("/workspace/master-betting")
HERE = BASE / "research/freebuff_runs"
WORK = HERE / "fbq1004_work"
IN_DIR_DEFAULT = WORK / "inputs"

PREREG_PATH = HERE / "fbq1004_preregistration.json"
REPORT_PATH = HERE / "fbq1004_ml_residual_market_logit_selection_penalty.md"
METRICS_PATH = HERE / "fbq1004_ml_residual_market_logit_selection_penalty.json"
PREDS_PATH = HERE / "fbq1004_ml_residual_market_logit_selection_penalty_preds.csv"
SCRIPT_PATH = HERE / "fbq1004_ml_residual_market_logit_selection_penalty.py"
RUN_RESULTS_PATH = WORK / "run_results.json"

HIST_SRC = BASE / "research/gb200_zero_miss/inputs/fs_parlay_legs.parquet"
F3_QTL = BASE / "research/model_continuous/quote_time_log/log/*.parquet"
F3_RESULTS = BASE / "research/forward_tracker/results.jsonl"
KALSHI_SRC = BASE / "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"
REAL_SRC = BASE / "research/gb200_zero_miss/inputs/real_distinct_legs.parquet"
PBP = BASE / "research/feature_mart/pbp"
PROP_LINES = BASE / "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"

MARKET_CATS = ["points", "rebounds", "assists", "threes", "total", "spread",
               "moneyline", "passing", "receiving", "rushing", "shots"]
MARKET_DUMMIES = ["mc_" + c for c in MARKET_CATS]

HIST_RICH_COLS = {
    "NBA": ["f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20",
            "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel", "f_tz",
            "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
            "f_n_prior"],
    "NCAAB": ["f_tempo", "f_pred_tempo", "f_neutral", "f_early", "f_min_games",
              "f_home_cont", "f_away_cont", "f_home_games", "f_away_games"],
    "NFL": ["f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
            "f_route", "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread",
            "f_rest", "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te"],
    "NHL": ["f_b2b", "f_opp_b2b", "f_rest", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts",
            "f_rate_prior", "f_rate_prior3", "f_toi_trend", "f_backup", "f_team_gf10",
            "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10"],
}

PBP_CANDS = [
    "pbp_nba_prior_q4_starter_share",
    "pbp_nba_prior_three_rate",
    "pbp_nba_prior_ast_per_fgm",
    "pbp_nba_prior_fg_pct",
    "pbp_nba_prior_turnover_rate",
    "pbp_nba_prior_games_last7",
]
ODDS_CANDS = ["odds_vig_mean", "odds_n_books", "odds_line_sd", "odds_snapshot_hrs"]
ALL_FEATURE_CANDS = PBP_CANDS + ODDS_CANDS

# Preregistered model hyperparameters (fixed before scoring).
HP = {
    "hidden": 8,
    "rmax": 1.5,
    "weight_decay": 1e-4,
    "maxiter": 160,
    "seed": SEED,
    "symL2": {"lam_sym": 0.05, "lam_pos": 0.0, "lam_neg": 0.0},
    "asymPos": {"lam_sym": 0.0, "lam_pos": 0.10, "lam_neg": 0.01},
    "sparseGate": {"lam_sym": 0.05, "lam_pos": 0.0, "lam_neg": 0.0, "lam_gate": 0.05},
    "gbdt": {"max_iter": 80, "learning_rate": 0.05, "max_depth": 3,
             "min_samples_leaf": 50, "l2_regularization": 1.0},
    "selection": "p_model - (ask + fee_exact(ask)) > 0",
    "ensemble_seeds": [1004, 1005, 1006, 1007, 1008],
    "abstain_min_agreement": 0.8,
}


# --------------------------------------------------------------------------- utils
def fee_exact(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_safe(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return expit(np.clip(np.asarray(z, dtype=float), -35.0, 35.0))


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)


def brier(p, y):
    return float(np.mean((clip_p(p) - np.asarray(y, dtype=float)) ** 2))


def logloss(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def ece(p, y, bins=10):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    out = 0.0
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & ((p < hi) if i < bins - 1 else (p <= hi))
        if m.any():
            out += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(out)


def jclean(x):
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out_bh = np.full(len(p), np.nan)
    out_holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out_bh, out_holm
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    b = np.empty(m)
    b[order] = np.clip(q, 0.0, 1.0)
    h = np.empty(m)
    prev = 0.0
    for i in range(m):
        val = max(prev, (m - i) * ranked[i])
        h[i] = min(1.0, val)
        prev = h[i]
    ho = np.empty(m)
    ho[order] = h
    out_bh[ok] = b
    out_holm[ok] = ho
    return out_bh, out_holm


def market_cat_from_series(series, market_type=None):
    s = str(series or "").upper()
    mt = str(market_type or "").lower()
    if "3PT" in s or "THREE" in s or "threes" in mt:
        return "threes"
    if "REB" in s or "rebound" in mt:
        return "rebounds"
    if "AST" in s or "assist" in mt:
        return "assists"
    if "PTS" in s or "point" in mt:
        return "points"
    if "TEAMTOTAL" in s or "TOTAL" in s or mt == "total":
        return "total"
    if "SPREAD" in s or mt == "spread":
        return "spread"
    if "ML" in s or "GAME" in s or "moneyline" in mt or mt == "ml":
        return "moneyline"
    if "GOAL" in s or "SAVE" in s or "SOG" in s:
        return "shots"
    return "other"


def hist_market_cat(sport, market):
    m = str(market or "").lower()
    if m in ("ast", "assists"):
        return "assists"
    if m in ("pts", "points"):
        return "points"
    if m in ("reb", "rebounds"):
        return "rebounds"
    if m in ("tpm", "threes"):
        return "threes"
    if m in ("moneyline",):
        return "moneyline"
    if m in ("spread",):
        return "spread"
    if m in ("total",):
        return "total"
    if "reception" in m:
        return "receiving"
    if "rush" in m:
        return "rushing"
    if "pass" in m:
        return "passing"
    if "shots" in m:
        return "shots"
    return "other"


def kalshi_market_cat(stat_family):
    s = str(stat_family or "").strip().upper()
    if s in ("3PM", "THREES", "3PT"):
        return "threes"
    if s in ("AST", "ASSISTS"):
        return "assists"
    if s in ("PTS", "POINTS", "NHL POINTS"):
        return "points"
    if s in ("REB", "REBOUNDS"):
        return "rebounds"
    if s in ("ML", "MONEYLINE"):
        return "moneyline"
    if s == "SPREAD":
        return "spread"
    if s == "TOTAL":
        return "total"
    if s == "PASSING":
        return "passing"
    if s == "RECEIVING":
        return "receiving"
    if s == "RUSHING":
        return "rushing"
    return "other"


def add_market_dummies(df):
    mc = df["market_cat"].astype(str)
    for c in MARKET_CATS:
        df["mc_" + c] = (mc == c).astype(float)
    return df


# --------------------------------------------------------------------------- prep
def prep_hist():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='400MB'")
    feat_cols = sorted({c for lst in HIST_RICH_COLS.values() for c in lst} |
                       {"odds_vig_mean", "odds_n_books", "odds_line_sd", "odds_snapshot_hrs"})
    # columns that certainly exist in the gb200 input
    desc = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{HIST_SRC}')").fetchall()]
    fcols = [c for c in feat_cols if c in desc]
    sel = ["sport", "season", "cast(date as varchar) et_date", "cast(gid as varchar) game_id",
           "player_key", "market", "line", "alt_dist", "side", "ask", "fair", "hit",
           "price_source"] + fcols
    q = f"""
      SELECT {', '.join(sel)}
      FROM read_parquet('{HIST_SRC}')
      WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
        AND sport IN ('NBA','NCAAB','NFL','NHL')
        AND ask IS NOT NULL AND fair IS NOT NULL AND hit IS NOT NULL AND line IS NOT NULL
        AND ask > 0 AND ask < 1 AND fair > 0 AND fair < 1
        AND ask > fair AND abs(ask - fair) <= 0.05 + 1e-9
        AND hit IN (0, 1)
        AND cast(date as varchar) NOT IN ('2026-11-28','2026-11-29')
    """
    raw = con.execute(q).fetchdf()
    raw["et_date"] = raw["et_date"].astype(str)
    raw["season"] = raw["season"].astype(str)
    raw["sport"] = raw["sport"].astype(str)
    raw["market_cat"] = [hist_market_cat(sp, mk) for sp, mk in zip(raw["sport"], raw["market"])]
    raw["side_no"] = (raw["side"].astype(str).str.upper() == "NO").astype(float)
    raw["y"] = raw["hit"].astype(int)
    raw["ask"] = raw["ask"].astype(float)
    raw["fair"] = raw["fair"].astype(float)
    raw["spread_feat"] = (raw["ask"] - raw["fair"]).abs().astype(float)
    raw["fee"] = fee_exact(raw["ask"].to_numpy(float))
    raw["mkt_logit"] = logit_safe(raw["fair"].to_numpy(float))
    raw["price_source_used"] = raw["price_source"].astype(str)
    raw = add_market_dummies(raw)

    # odds microstructure candidates: verified feature_mart copy of odds_hist.db prop_lines
    pl = con.execute(f"""
        SELECT cast(slate_date_et as varchar) slate_date_et, lower(player) player_l,
               market, line, avg(vig) odds_vig_mean, count(distinct book) odds_n_books,
               avg(hours_before_commence) odds_snapshot_hrs
        FROM read_parquet('{PROP_LINES}')
        GROUP BY 1,2,3,4
    """).fetchdf()
    pl_sd = con.execute(f"""
        SELECT cast(slate_date_et as varchar) slate_date_et, lower(player) player_l,
               market, stddev_pop(line) odds_line_sd
        FROM read_parquet('{PROP_LINES}')
        GROUP BY 1,2,3
    """).fetchdf()
    con.close()
    mkt_map = {"pts": "player_points", "reb": "player_rebounds",
               "ast": "player_assists", "tpm": "player_threes"}
    raw["player_l"] = raw["player_key"].astype(str).str.lower()
    raw["mkt_full"] = raw["market"].map(mkt_map)
    raw = raw.merge(pl, left_on=["et_date", "player_l", "mkt_full", "line"],
                    right_on=["slate_date_et", "player_l", "market", "line"],
                    how="left", suffixes=("", "_pl"))
    raw = raw.merge(pl_sd, left_on=["et_date", "player_l", "mkt_full"],
                    right_on=["slate_date_et", "player_l", "market"],
                    how="left", suffixes=("", "_sd"))
    for c in fcols:
        raw[c] = pd.to_numeric(raw[c], errors="coerce").astype(np.float32)
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce").astype(np.float32)
    raw["alt_dist"] = pd.to_numeric(raw["alt_dist"], errors="coerce").astype(np.float32)
    meta = {
        "source": str(HIST_SRC),
        "rows": int(len(raw)),
        "seasons": sorted(raw["season"].unique().tolist()),
        "sports": sorted(raw["sport"].unique().tolist()),
        "et_dates": int(raw["et_date"].nunique()),
        "games": int(raw.groupby(["et_date", "game_id"]).ngroups),
        "by_sport_season": {f"{sp}|{se}": int(n) for (sp, se), n in
                            raw.groupby(["sport", "season"]).size().items()},
        "price_sources": raw["price_source"].astype(str).value_counts().to_dict(),
        "spread_filter": "ask>fair and abs(ask-fair)<=0.05 (real-vig rows only)",
        "translated_main_fair_used": 0,
        "ask_gt_fair_share": float((raw["ask"] > raw["fair"]).mean()),
        "feature_cols": sorted(set(fcols)),
        "odds_feature_match_rows": {c: int(raw[c].notna().sum()) for c in ODDS_CANDS},
        "odds_feature_defs": {
            "odds_vig_mean": "prop_lines: mean overround vig by ET date/player/market/line (verified read-only copy of data/odds_hist.db)",
            "odds_n_books": "prop_lines: distinct book count",
            "odds_line_sd": "prop_lines: population std of quoted line",
            "odds_snapshot_hrs": "prop_lines: mean hours_before_commence of snapshot",
        },
    }
    keep = (["sport", "season", "et_date", "game_id", "market", "market_cat", "line", "alt_dist",
             "side_no", "ask", "fair", "spread_feat", "fee", "y", "mkt_logit"] +
            MARKET_DUMMIES + fcols + ["player_key"] +
            [c for c in ["odds_vig_mean", "odds_n_books", "odds_line_sd", "odds_snapshot_hrs"]
             if c in raw.columns])
    return raw[keep].copy(), meta


def _pbp_nba_prior():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    tg = con.execute(f"""
        SELECT game_id, cast(slate_date_et as varchar) slate_date_et, team_abbrev,
          sum(case when starter then q4_minutes else 0 end) / nullif(sum(q4_minutes),0) q4_starter_share,
          sum(tpa) / nullif(sum(fga),0) three_rate,
          sum(assists) / nullif(sum(fgm),0) ast_per_fgm,
          sum(fgm) / nullif(sum(fga),0) fg_pct,
          sum(turnovers) / nullif(sum(fga) + 0.44*sum(fta),0) turnover_rate
        FROM '{PBP}/nba_player_box.parquet'
        WHERE minutes_box > 0
        GROUP BY 1,2,3
    """).fetchdf()
    games = con.execute(f"""
        SELECT game_id, cast(slate_date_et as varchar) slate_date_et, home_abbrev, away_abbrev
        FROM '{PBP}/nba_games.parquet'
    """).fetchdf()
    con.close()
    rows = []
    for _, r in games.iterrows():
        rows.append((r["slate_date_et"], r["home_abbrev"]))
        rows.append((r["slate_date_et"], r["away_abbrev"]))
    tdates = pd.DataFrame(rows, columns=["slate_date_et", "team_abbrev"]).drop_duplicates()
    tdates = tdates.sort_values(["team_abbrev", "slate_date_et"]).reset_index(drop=True)
    from datetime import date, timedelta

    def pd_date(s):
        y, m, d = [int(x) for x in str(s).split("-")]
        return date(y, m, d)

    all_dates = sorted(tdates["slate_date_et"].unique())
    date_by_team = {t: sorted(g["slate_date_et"].tolist()) for t, g in tdates.groupby("team_abbrev")}
    feat_map = [("q4_starter_share", "pbp_nba_prior_q4_starter_share"),
                ("three_rate", "pbp_nba_prior_three_rate"),
                ("ast_per_fgm", "pbp_nba_prior_ast_per_fgm"),
                ("fg_pct", "pbp_nba_prior_fg_pct"),
                ("turnover_rate", "pbp_nba_prior_turnover_rate")]
    tg = tg.sort_values(["team_abbrev", "slate_date_et"])
    prior_rows = []
    for _, r in tdates.iterrows():
        d, team = r["slate_date_et"], r["team_abbrev"]
        dd = pd_date(d)
        lo = dd - timedelta(days=6)
        cnt7 = sum(1 for x in date_by_team.get(team, []) if lo <= pd_date(x) < dd)
        sub = tg[(tg["team_abbrev"] == team) & (tg["slate_date_et"] < d)]
        out = {"slate_date_et": d, "team_abbrev": team,
               "pbp_nba_prior_games_last7": float(cnt7)}
        for src, dst in feat_map:
            v = pd.to_numeric(sub[src], errors="coerce").mean() if len(sub) else np.nan
            out[dst] = float(v) if pd.notna(v) else np.nan
        prior_rows.append(out)
    prior = pd.DataFrame(prior_rows)
    return prior, games


def prep_f3():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='400MB'")
    tmp = WORK / "f3_raw.parquet"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    sql = f"""
    COPY (
    WITH snap AS (
     SELECT ticker, side, sport, series, market_type, event_ticker, game_key, game_id, line,
            player, team, injury_status, ask, bid, mid, model_p, game_start_utc,
            minutes_to_tip, snapshot_ts_utc, main_line_rank,
            row_number() over (partition by ticker, side order by abs(minutes_to_tip-60), snapshot_ts_utc DESC) rn
     FROM read_parquet('{F3_QTL}', union_by_name=true)
     WHERE game_start_utc >= '2026-12-02T00:00:00+00:00' AND game_start_utc < '2026-12-29T00:00:00+00:00'
       AND minutes_to_tip BETWEEN 50 AND 70 AND ask_valid AND ask IS NOT NULL AND bid IS NOT NULL
       AND ask > bid AND (ask-bid) <= 0.05 AND ask BETWEEN 0.05 AND 0.97 AND pregame
    ), r AS (
     SELECT ticker, lower(result) result
     FROM read_json_auto('{F3_RESULTS}')
     WHERE status='finalized' AND lower(result) IN ('yes','no')
    ), j AS (
     SELECT s.*, r.result,
       CASE WHEN lower(s.side)='yes' AND r.result='yes' THEN 1
            WHEN lower(s.side)='no' AND r.result='no' THEN 1 ELSE 0 END hit,
       CAST(timezone('America/New_York', CAST(s.game_start_utc AS TIMESTAMPTZ)) AS DATE) et_date
     FROM snap s JOIN r ON s.ticker=r.ticker WHERE s.rn=1
    )
    SELECT * EXCLUDE(rn), (ask-bid) AS spread
    FROM j WHERE et_date BETWEEN DATE '2026-12-03' AND DATE '2026-12-27'
    AND et_date NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    ) TO '{tmp}' (FORMAT PARQUET)
    """
    con.execute(sql)
    df = pd.read_parquet(tmp)
    con.close()
    tmp.unlink(missing_ok=True)
    raw_n, raw_d, raw_tk = len(df), df["et_date"].astype(str).nunique(), df["ticker"].nunique()
    df["et_date"] = df["et_date"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["y"] = pd.to_numeric(df["hit"], errors="coerce")
    for c in ["ask", "bid", "mid", "spread", "line", "minutes_to_tip", "main_line_rank", "model_p", "fee"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["ask"].between(0.01, 0.99) & df["y"].isin([0, 1]) & df["mid"].between(0.001, 0.999)].copy()
    df["side_no"] = (df["side"].astype(str).str.lower() == "no").astype(float)
    df["market_cat"] = [market_cat_from_series(s, mt) for s, mt in zip(df["series"], df["market_type"])]
    df["game_id"] = (df["game_id"].astype("string").fillna(df["event_ticker"].astype("string"))
                      .fillna(df["game_key"].astype("string")).astype(str))
    df["game_key"] = df["game_key"].fillna(df["game_id"]).astype(str)
    df["spread_feat"] = df["spread"].astype(float)
    df["fee"] = fee_exact(df["ask"].to_numpy(float))
    df["mkt_logit"] = logit_safe(df["mid"].to_numpy(float))
    df["model_logit_gap"] = np.where(
        df["model_p"].notna(), logit_safe(df["model_p"].to_numpy(float)) - df["mkt_logit"].to_numpy(float), 0.0)
    df["model_missing"] = df["model_p"].isna().astype(float)
    inj = df["injury_status"]
    df["injury_flag"] = (~inj.isna() & ~inj.astype(str).str.lower().isin(
        ["not listed", "", "none", "nan"])).astype(float)
    df["line_num"] = pd.to_numeric(df.get("line"), errors="coerce").fillna(0.0)
    df["minutes_to_tip"] = pd.to_numeric(df.get("minutes_to_tip"), errors="coerce").fillna(60.0)
    df["main_line_rank"] = pd.to_numeric(df.get("main_line_rank"), errors="coerce").fillna(0.0)
    df = add_market_dummies(df)

    # PBP prior candidates for NBA F3 rows (strictly prior dates only)
    prior, ngames = _pbp_nba_prior()
    prior_idx = prior.set_index(["slate_date_et", "team_abbrev"])
    ng = ngames.set_index("game_id")
    for c in PBP_CANDS:
        df[c] = np.nan
    matched = 0
    matched_dates = Counter()
    for idx, r in df.iterrows():
        if str(r["sport"]).upper() != "NBA":
            continue
        gid = str(r["game_id"])
        if gid not in ng.index:
            continue
        gr = ng.loc[gid]
        if isinstance(gr, pd.DataFrame):
            gr = gr.iloc[0]
        et = str(gr["slate_date_et"])
        if et != str(r["et_date"]):
            continue
        ok_any = False
        for c in PBP_CANDS:
            vs = []
            for tt in (str(gr["home_abbrev"]), str(gr["away_abbrev"])):
                key = (et, tt)
                if key in prior_idx.index:
                    v = prior_idx.loc[key, c]
                    if isinstance(v, pd.Series):
                        v = v.iloc[0]
                    if pd.notna(v):
                        vs.append(float(v))
            if vs:
                df.at[idx, c] = float(np.mean(vs))
                ok_any = True
        if ok_any:
            matched += 1
            matched_dates[et] += 1
    for c in PBP_CANDS:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(np.float32)

    meta = {
        "source": "research/model_continuous/quote_time_log/log/*.parquet joined to research/forward_tracker/results.jsonl",
        "raw_rows": int(raw_n), "raw_dates": int(raw_d), "raw_tickers": int(raw_tk),
        "analysis_rows": int(len(df)),
        "analysis_dates": int(df["et_date"].nunique()),
        "analysis_games": int(df["game_id"].nunique()),
        "analysis_tickers": int(df["ticker"].nunique()),
        "coverage_gate_15dates_23klegs": bool(len(df) >= 23000 and df["et_date"].nunique() >= 15),
        "date_min": str(df["et_date"].min()), "date_max": str(df["et_date"].max()),
        "sports": df["sport"].value_counts().to_dict(),
        "market_types": df["market_type"].value_counts().to_dict(),
        "spread_max": float(df["spread_feat"].max()),
        "spread_filter": "ask-bid <= 0.05 (all rows); ask in [0.05,0.97] at build; ask in (0.01,0.99) retained",
        "et_dates": "America/New_York slate dates from game_start_utc (CoS-064 G2)",
        "pbp_matched_f3_rows": int(matched),
        "pbp_matched_dates": dict(sorted(matched_dates.items())),
        "pbp_defs": {
            "pbp_nba_prior_q4_starter_share": "nba_player_box prior team games: starter q4 minutes / total q4 minutes",
            "pbp_nba_prior_three_rate": "nba_player_box prior team games: 3PA / FGA",
            "pbp_nba_prior_ast_per_fgm": "nba_player_box prior team games: AST / FGM",
            "pbp_nba_prior_fg_pct": "nba_player_box prior team games: FGM / FGA",
            "pbp_nba_prior_turnover_rate": "nba_player_box prior team games: TO / (FGA + 0.44*FTA)",
            "pbp_nba_prior_games_last7": "nba_games prior team games in last 7 days",
        },
        "translated_main_fair_used": 0,
    }
    keep = (["ticker", "side", "side_no", "sport", "series", "market_type", "market_cat",
             "line", "line_num", "game_id", "game_key", "event_ticker", "player", "team",
             "injury_status", "injury_flag", "ask", "bid", "mid", "spread", "spread_feat",
             "minutes_to_tip", "main_line_rank", "model_p", "model_logit_gap", "model_missing",
             "fee", "y", "et_date", "mkt_logit"] + MARKET_DUMMIES + PBP_CANDS)
    return df[keep].copy(), meta


def prep_kalshi():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    df = con.execute(f"""
        SELECT cast(date as varchar) et_date, sport, game, player, team, stat_family, leg_type,
               kalshi_ticker, side, bid, ask, quote_minutes_before_start, outcome_hit
        FROM read_csv_auto('{KALSHI_SRC}')
        WHERE date NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchdf()
    con.close()
    df["et_date"] = df["et_date"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["period"] = np.where(df["et_date"] >= "2026-07-01", "2026-27", "pre-2026-27")
    raw_n = len(df)
    df["y"] = pd.to_numeric(df["outcome_hit"], errors="coerce")
    for c in ["bid", "ask", "quote_minutes_before_start"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    d = df[df["bid"].between(0.001, 0.999) & df["ask"].between(0.001, 0.999)
           & df["y"].isin([0, 1]) & (df["spread"] > 0) & (df["spread"] <= 0.05 + 1e-9)].copy()
    d["mid"] = (d["ask"] + d["bid"]) / 2.0
    d["side_no"] = (d["side"] == False).astype(float)  # noqa: E712
    d["market_cat"] = d["stat_family"].map(kalshi_market_cat)
    d["game_id"] = d["game"].astype(str)
    d["spread_feat"] = d["spread"].astype(float)
    d["fee"] = fee_exact(d["ask"].to_numpy(float))
    d["mkt_logit"] = logit_safe(d["mid"].to_numpy(float))
    d["raw_stat_family"] = d["stat_family"].astype(str)
    d = add_market_dummies(d)
    meta = {
        "source": str(KALSHI_SRC),
        "raw_rows": int(raw_n),
        "analysis_rows": int(len(d)),
        "by_period_sport": {f"{p}|{sp}": int(n) for (p, sp), n in
                            d.groupby(["period", "sport"]).size().items()},
        "dates_by_period_sport": {f"{p}|{sp}": int(nd) for (p, sp), nd in
                                  d.groupby(["period", "sport"])["et_date"].nunique().items()},
        "spread_filter": "0 < ask-bid <= 0.05; ask/bid in (0,1); outcome in {0,1}; excludes 2026-11-28/29",
        "translated_main_fair_used": 0,
    }
    keep = (["et_date", "period", "sport", "game_id", "market_cat", "raw_stat_family",
             "side_no", "bid", "ask", "mid", "spread", "spread_feat", "quote_minutes_before_start",
             "fee", "y", "mkt_logit"] + MARKET_DUMMIES)
    return d[keep].copy(), meta


def prep_real():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    meta_hold = con.execute(f"""
        SELECT count(*) n, sum(is_holdout) holdout
        FROM read_parquet('{REAL_SRC}')
    """).fetchone()
    df = con.execute(f"""
        SELECT sport, game_key, cast(start as varchar) start_utc,
               CAST(timezone('America/New_York', CAST(start AS TIMESTAMPTZ)) AS DATE) et_date_et,
               placed_date, price, model_p, cal_p, hit, live, lead_h, n_tickets, series,
               rest_days, b2b, opp_b2b, abs_spread, base_l5_min, base_l10_min, base_season_min,
               base_n, base_start_rate_l10, base_dnp_l5, proj_min_logged, injury_status, side
        FROM read_parquet('{REAL_SRC}')
        WHERE is_holdout = 0
    """).fetchdf()
    con.close()
    df = df[pd.to_datetime(df["et_date_et"], errors="coerce").notna()].copy()
    df["et_date"] = pd.to_datetime(df["et_date_et"]).dt.strftime("%Y-%m-%d")
    raw_n = len(df)
    df = df[~df["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    df = df[pd.to_numeric(df["hit"], errors="coerce").isin([0, 1])
            & pd.to_numeric(df["price"], errors="coerce").between(0.001, 0.999)].copy()
    df["y"] = df["hit"].astype(int)
    for c in ["price", "model_p", "cal_p", "lead_h", "n_tickets", "rest_days", "abs_spread",
              "base_l5_min", "base_l10_min", "base_season_min", "base_n", "base_start_rate_l10",
              "base_dnp_l5", "proj_min_logged"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    df["live"] = df["live"].astype(float)
    df["b2b"] = df["b2b"].astype(float)
    df["opp_b2b"] = df["opp_b2b"].astype(float)
    df["side_no"] = (df["side"].astype(str).str.lower() == "no").astype(float)
    df["market_cat"] = [market_cat_from_series(s) for s in df["series"]]
    df["spread_feat"] = 0.0  # spread not recorded on selected real legs (limitation)
    df["fee"] = fee_exact(df["price"].to_numpy(float))
    df["mkt_logit"] = logit_safe(df["price"].to_numpy(float))
    df["model_logit_gap"] = np.where(df["model_p"].notna(),
                                     logit_safe(df["model_p"].to_numpy(float)) - df["mkt_logit"].to_numpy(float), 0.0)
    df["cal_logit_gap"] = np.where(df["cal_p"].notna(),
                                   logit_safe(df["cal_p"].to_numpy(float)) - df["mkt_logit"].to_numpy(float), 0.0)
    df["model_missing"] = df["model_p"].isna().astype(float)
    df["cal_missing"] = df["cal_p"].isna().astype(float)
    inj = df["injury_status"]
    df["injury_flag"] = (~inj.isna() & ~inj.astype(str).str.lower().isin(
        ["not listed", "", "none", "nan"])).astype(float)
    df = add_market_dummies(df)
    meta = {
        "source": str(REAL_SRC),
        "raw_rows_total": int(meta_hold[0]),
        "holdout_rows_excluded": int(meta_hold[1] or 0),
        "non_holdout_rows": int(raw_n),
        "analysis_rows": int(len(df)),
        "by_sport": df["sport"].value_counts().to_dict(),
        "by_sport_dates": {sp: int(g["et_date"].nunique()) for sp, g in df.groupby("sport")},
        "holdout_never_touched": True,
        "live_rows": int((df["live"] > 0).sum()),
        "pregame_rows": int((df["live"] == 0).sum()),
        "et_date_rule": "start UTC converted to America/New_York (CoS-064 G2); excludes 2026-11-28/29",
        "spread_recorded": False,
        "note": "selected real tickets; selection bias; price is recorded side ask; no mid/bid/spread recorded",
    }
    keep = ["sport", "game_key", "et_date", "market_cat", "side_no", "price", "ask", "bid",
            "mid", "spread", "spread_feat", "fee", "y", "mkt_logit", "model_p", "cal_p",
            "model_logit_gap", "cal_logit_gap", "model_missing", "cal_missing", "live",
            "lead_h", "n_tickets", "rest_days", "b2b", "opp_b2b", "abs_spread", "base_l5_min",
            "base_l10_min", "base_season_min", "base_n", "base_start_rate_l10", "base_dnp_l5",
            "proj_min_logged", "injury_flag"] + MARKET_DUMMIES
    df["ask"] = df["price"]
    df["bid"] = np.nan
    df["mid"] = np.nan
    df["spread"] = np.nan
    return df[[c for c in keep if c in df.columns]].copy(), meta


def do_prep():
    t0 = time.time()
    inp = WORK / "inputs"
    inp.mkdir(parents=True, exist_ok=True)
    hist, hist_meta = prep_hist()
    f3, f3_meta = prep_f3()
    kal, kal_meta = prep_kalshi()
    real, real_meta = prep_real()
    hist.to_parquet(inp / "hist.parquet", index=False)
    f3.to_parquet(inp / "f3.parquet", index=False)
    kal.to_parquet(inp / "kalshi.parquet", index=False)
    real.to_parquet(inp / "real.parquet", index=False)
    meta = {"prepared_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "elapsed_s": round(time.time() - t0, 1),
            "hist": hist_meta, "f3": f3_meta, "kalshi": kal_meta, "real": real_meta}
    (WORK / "prep_meta.json").write_text(json.dumps(jclean(meta), indent=1) + "\n")
    for fn in ["hist.parquet", "f3.parquet", "kalshi.parquet", "real.parquet"]:
        p = inp / fn
        print(fn, p.stat().st_size / 1e6, "MB")
    print(json.dumps(jclean({
        "hist_rows": hist_meta["rows"], "hist_dates": hist_meta["et_dates"],
        "f3_rows": f3_meta["analysis_rows"], "f3_dates": f3_meta["analysis_dates"],
        "f3_coverage_gate": f3_meta["coverage_gate_15dates_23klegs"],
        "f3_pbp_matched": f3_meta["pbp_matched_f3_rows"],
        "kalshi_2026_27_rows": sum(v for k, v in kal_meta["by_period_sport"].items() if k.startswith("2026-27")),
        "real_rows": real_meta["analysis_rows"], "holdout_excluded": real_meta["holdout_rows_excluded"],
    }), indent=1))


# --------------------------------------------------------------------------- prereg
def prereg_content():
    return {
        "schema": "fbq1004_preregistration_v1",
        "study": "FBQ-1004",
        "written_before_scoring": True,
        "objective": "Test whether a small residual network initialized at zero over the market logit, with an asymmetric penalty for positive residuals and an exact-market fallback, improves calibration and selection without selecting extreme errors.",
        "strongest_counterargument_first": "Zero residual may remain optimal: the available pregame features and market microstructure may add nothing to the price, and exact taker fees plus spread exceed any remaining calibration gain.",
        "primary_panel": "2026-27 F3 Dec-2026 full quote_time_log + results.jsonl Kalshi panel (20 ET dates, 36k+ side rows, spread<=0.05, real Kalshi asks/mids, ET dates via America/New_York; excludes 2026-11-28/29); per-sport frozen historical training (NBA/NFL/NHL 2023-24..2025-26; NCAAB 2024-25..2025-26) with common market residual features.",
        "primary_model": "asymPos residual MLP: logit(p)=logit(mid)+bounded residual; hidden=8 tanh, rmax=1.5, output layer initialized at zero (exact market fallback), loss = BCE + 0.10*mean(relu(r)^2) + 0.01*mean(relu(-r)^2) + 1e-4*weight_decay; L-BFGS-B maxiter=160.",
        "primary_contrast": "asymPos minus exact-market fallback (mid) on Brier and log-loss (date/game clustered 95% bootstrap CIs, B=1000), and fee-adjusted OOS ROI for legs with p_model - (ask + exact ceil fee) > 0 versus price-matched placebo.",
        "variants": {
            "symL2": "BCE + 0.05*mean(r^2), no gate",
            "asymPos": "BCE + 0.10*mean(relu(r)^2) + 0.01*mean(relu(-r)^2), no gate",
            "sparseGate": "learned soft gate with L1 gate penalty 0.05; at inference gate<0.5 gives exact r=0 market fallback",
            "H2_gbdtDistill": "asymPos residual network plus logit-gap feature from an earlier HistGradientBoostingClassifier trained only on chronological out-of-fold earlier dates (first block gap=0)",
            "H3_ensemble_abstain": "5-seed asymPos ensemble; report rank stability and abstain when selection agreement < 0.8",
        },
        "fixed_split": {
            "historical_rich_and_common": [
                {"fold": "F1", "train_seasons": ["2023-24"], "test_season": "2024-25", "sports": ["NBA", "NFL", "NHL"]},
                {"fold": "F2", "train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26", "sports": ["NBA", "NCAAB", "NFL", "NHL"]},
            ],
            "note_ncaab_f1": "NCAAB 2023-24 is not in the historical panel; NCAAB F1 is marked unavailable/INCONCLUSIVE and only F2 (train 2024-25 -> test 2025-26) is evaluated.",
            "frozen_2026_27_transfer": "Per-sport model trained on all available prior historical seasons tests F3 Dec-2026 (NBA/NCAAB/NHL) and 2026-27 kalshi_legs_85_95 rows (NBA/NCAAB/NFL/NHL; date >= 2026-07-01; excludes 2026-11-28/29). NCAAF has no historical training panel and is INCONCLUSIVE.",
            "f3_designB_secondary": "Expanding within Dec-2026: train 12-03..12-06 -> test 12-07..12-13; train <=12-13 -> test 12-14..12-19; train <=12-19 -> test 12-21..12-27.",
            "real_selected_diagnostic": "real_distinct_legs non-holdout rows only (is_holdout=0; holdout never touched); strict expanding ET-date folds inside 2026-27; spread not recorded so not EDGE-eligible.",
            "no_fit_dates": ["2026-11-28", "2026-11-29"],
            "holdout_never_touched": True,
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_sources": "NBA consensus_main; NCAAB book_game_contract; NFL/NHL book_contract; ask>fair and abs(ask-fair)<=0.05 verified",
            "fee_rule": "ceil(0.07*p*(1-p)*100)/100 per contract at ask",
            "spread_filter": "<=0.05 where spread exists; historical |ask-fair|<=0.05; real selected legs report missing spread as limitation",
            "et_dates": "America/New_York ET slate dates; no raw UTC [:10] boxing",
            "dnp_void_excluded": True,
            "b1_market_close": "unavailable in the local panels (parent FBQ-977/984 audit); gate cannot certify B1 close",
            "kalshi_mid": "F3 mid column; kalshi_legs_85_95 bid/ask mid=(bid+ask)/2",
            "maker_roi_claim": False,
            "sgp_product_claim": False,
            "sqlite_writes": 0,
        },
        "feature_discovery": {
            "candidates": ALL_FEATURE_CANDS,
            "pbp_candidates": PBP_CANDS,
            "odds_candidates": ODDS_CANDS,
            "rule": "Walk-forward OOS add-one candidate test on top of base asymPos residual network (odds candidates: historical NBA F1/F2; PBP NBA candidates: F3 NBA date-expanding Dec-2026). Every candidate cell is included in global BH/Holm.",
            "sources": {
                "pbp": "research/feature_mart/pbp/nba_player_box.parquet, nba_games.parquet (prior-only by slate_date_et)",
                "odds": "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet (verified copy of read-only data/odds_hist.db prop_lines)",
            },
        },
        "multiple_testing": "Global BH and Holm correction across all reported inferential cells (historical folds, F3/kalshi transfers, Design B, real diagnostic, H1/H2/H3 and feature discovery).",
        "pass_fail_gate": {
            "EDGE": "fee-adjusted OOS ROI at real prices > 0; both game- and ET-date-clustered 95% bootstrap CI lower bounds > 0; BH q<=0.05 and Holm<=0.05; n>=50 bets over >=15 ET dates; consistent direction across full-season folds; beats both B1_market_close and Kalshi mid on Brier and log-loss; price-matched placebo.",
            "DEPLOYABLE_FIX": "replicated calibration or process improvement without ROI proof.",
            "NO_EDGE": "adequately evaluated and gate fails.",
            "INCONCLUSIVE": "required data or sample size missing (including B1 close unavailable when all other EDGE checks pass).",
        },
        "hyperparameters": HP,
    }


def do_prereg():
    PREREG_PATH.write_text(json.dumps(jclean(prereg_content()), indent=1) + "\n")
    print("wrote", PREREG_PATH)


# --------------------------------------------------------------------------- residual net
class ResNet:
    """Tiny 1-hidden-layer tanh network with bounded residual and optional gate."""

    def __init__(self, d, h=8, gate=False, loss_type="asymPos", seed=SEED, rmax=1.5, lams=None, wd=1e-4):
        rng = np.random.default_rng(seed)
        self.d, self.h, self.gate, self.loss_type = d, h, gate, loss_type
        self.rmax = float(rmax)
        self.wd = float(wd)
        self.lams = dict(lams or {})
        self.W1 = rng.normal(0.0, 1.0 / math.sqrt(max(d, 1)), size=(d, h)).astype(np.float64)
        self.b1 = np.zeros(h, dtype=np.float64)
        self.w2 = np.zeros(h, dtype=np.float64)  # exact residual=0 at init
        self.b2 = 0.0
        if gate:
            self.wg = np.zeros(h, dtype=np.float64)
            self.bg = -0.5
        else:
            self.wg = None
            self.bg = None
        self._offsets()
        self.theta0 = self.pack()
        self.theta = self.theta0.copy()

    def _offsets(self):
        d, h = self.d, self.h
        self.n_W1 = d * h
        self.n_b1 = h
        self.n_w2 = h
        self.n_b2 = 1
        self.n_g = (2 * h) if self.gate else 0
        self.n_tot = self.n_W1 + self.n_b1 + self.n_w2 + self.n_b2 + self.n_g

    def pack(self):
        parts = [self.W1.ravel(), self.b1, self.w2, np.array([self.b2])]
        if self.gate:
            parts += [self.wg.ravel(), np.array([self.bg])]
        return np.concatenate(parts).astype(np.float64)

    def unpack(self, theta):
        d, h = self.d, self.h
        i = 0
        W1 = theta[i:i + d * h].reshape(d, h); i += d * h
        b1 = theta[i:i + h]; i += h
        w2 = theta[i:i + h]; i += h
        b2 = theta[i]; i += 1
        if self.gate:
            wg = theta[i:i + h]; i += h
            bg = theta[i]
        else:
            wg = None
            bg = None
        return W1, b1, w2, b2, wg, bg

    def loss_grad(self, theta, X, y, m):
        d, h = self.d, self.h
        W1, b1, w2, b2, wg, bg = self.unpack(theta)
        n = len(y)
        z = X @ W1 + b1
        a = np.tanh(z)
        raw = a @ w2 + b2
        th = np.tanh(raw / self.rmax)
        r = self.rmax * th
        if self.gate:
            glog = a @ wg + bg
            g = sigmoid(glog)
            r_eff = g * r
        else:
            g = None
            r_eff = r
        eta = m + r_eff
        # stable BCE
        bce = np.mean(np.logaddexp(0.0, eta) - y * eta)
        p = sigmoid(eta)
        deta = (p - y) / n

        lam_sym = float(self.lams.get("lam_sym", 0.0))
        lam_pos = float(self.lams.get("lam_pos", 0.0))
        lam_neg = float(self.lams.get("lam_neg", 0.0))
        lam_gate = float(self.lams.get("lam_gate", 0.0))

        if lam_pos > 0 or lam_neg > 0:
            rp = np.maximum(r_eff, 0.0)
            rn = np.maximum(-r_eff, 0.0)
            pen = lam_pos * np.mean(rp * rp) + lam_neg * np.mean(rn * rn)
            dpen_dr = (2.0 * lam_pos * rp - 2.0 * lam_neg * rn) / n
        elif lam_sym > 0:
            pen = lam_sym * np.mean(r_eff * r_eff)
            dpen_dr = 2.0 * lam_sym * r_eff / n
        else:
            pen = 0.0
            dpen_dr = 0.0
        if self.gate and lam_gate > 0:
            pen = pen + lam_gate * np.mean(g)
        pen = pen + self.wd * (0.5 * np.sum(W1 * W1) + 0.5 * np.sum(w2 * w2) +
                               (0.5 * np.sum(wg * wg) if self.gate else 0.0))
        loss = bce + pen

        dr_draw = 1.0 - th * th
        if self.gate:
            dL_dre = deta + dpen_dr
            dL_dr = dL_dre * g
            dL_dg = dL_dre * r + (lam_gate / n if lam_gate > 0 else 0.0)
            dL_dglog = dL_dg * g * (1.0 - g)
            grad_raw = dL_dr * dr_draw
        else:
            dL_dre = deta + dpen_dr
            grad_raw = dL_dre * dr_draw

        grad_w2 = a.T @ grad_raw + self.wd * w2
        grad_b2 = float(np.sum(grad_raw))
        grad_a = np.outer(grad_raw, w2)
        if self.gate:
            grad_wg = a.T @ dL_dglog + self.wd * wg
            grad_bg = float(np.sum(dL_dglog))
            grad_a = grad_a + np.outer(dL_dglog, wg)
        else:
            grad_wg = None
            grad_bg = None
        grad_z = grad_a * (1.0 - a * a)
        grad_W1 = X.T @ grad_z + self.wd * W1
        grad_b1 = np.sum(grad_z, axis=0)
        parts = [grad_W1.ravel(), grad_b1, grad_w2, np.array([grad_b2])]
        if self.gate:
            parts += [grad_wg.ravel(), np.array([grad_bg])]
        return float(loss), np.concatenate(parts)

    def fit(self, X, y, m, maxiter=160):
        res = minimize(lambda th: self.loss_grad(th, X, y, m), self.theta0, jac=True,
                       method="L-BFGS-B",
                       options={"maxiter": int(maxiter), "ftol": 1e-10, "gtol": 1e-6, "maxcor": 10})
        self.theta = res.x
        self.opt_info = {"success": bool(res.success), "nit": int(res.nit), "fun": float(res.fun),
                         "message": str(res.message)[:120]}
        return self

    def predict(self, X, m):
        W1, b1, w2, b2, wg, bg = self.unpack(self.theta)
        a = np.tanh(X @ W1 + b1)
        raw = a @ w2 + b2
        r = self.rmax * np.tanh(raw / self.rmax)
        if self.gate:
            g = sigmoid(a @ wg + bg)
            r = np.where(g >= 0.5, r, 0.0)  # exact-market fallback when gate closed
        return sigmoid(m + r), r


def fit_transform_X(Xtr, Xte):
    Xtr = np.asarray(Xtr, dtype=np.float64).copy()
    Xte = np.asarray(Xte, dtype=np.float64).copy()
    allnan = ~np.isfinite(Xtr).any(axis=0)
    if allnan.any():
        Xtr[:, allnan] = 0.0
        Xte[:, allnan] = 0.0
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, mu)
    Xte = np.where(np.isfinite(Xte), Xte, mu)
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    sd = np.where(sd < 1e-8, 1.0, sd)
    Ztr = np.clip((Xtr - mu) / sd, -5.0, 5.0)
    Zte = np.clip((Xte - mu) / sd, -5.0, 5.0)
    return Ztr, Zte


def fit_predict_resnet(Xtr, ytr, mtr, Xte, mte, loss_type="asymPos", seed=SEED,
                       extra_train=None, extra_test=None, maxiter=None):
    """Standardize train/test, add optional extra feature(s), fit, predict."""
    if extra_train is not None:
        Xtr = np.column_stack([Xtr, np.asarray(extra_train, float)])
        Xte = np.column_stack([Xte, np.asarray(extra_test, float)])
    Ztr, Zte = fit_transform_X(Xtr, Xte)
    loss_type = str(loss_type)
    gate = loss_type == "sparseGate"
    if loss_type == "symL2":
        lams = HP["symL2"]
    elif loss_type == "sparseGate":
        lams = {"lam_sym": 0.05, "lam_gate": 0.05}
    else:
        lams = HP["asymPos"]
    net = ResNet(Ztr.shape[1], h=HP["hidden"], gate=gate, loss_type=loss_type, seed=seed,
                 rmax=HP["rmax"], lams=lams, wd=HP["weight_decay"])
    net.fit(Ztr, np.asarray(ytr, float), np.asarray(mtr, float),
            maxiter=HP["maxiter"] if maxiter is None else maxiter)
    p, r = net.predict(Zte, np.asarray(mte, float))
    p_tr, r_tr = net.predict(Ztr, np.asarray(mtr, float))
    return p, r, p_tr, r_tr, net.opt_info


# --------------------------------------------------------------------------- gbdt OOF teacher
def _gbdt_fit_predict(Xtr, ytr, Xte, seed=SEED):
    from sklearn.ensemble import HistGradientBoostingClassifier
    if len(ytr) < 50 or len(np.unique(ytr)) < 2:
        return None
    clf = HistGradientBoostingClassifier(
        max_iter=HP["gbdt"]["max_iter"], learning_rate=HP["gbdt"]["learning_rate"],
        max_depth=HP["gbdt"]["max_depth"], min_samples_leaf=HP["gbdt"]["min_samples_leaf"],
        l2_regularization=HP["gbdt"]["l2_regularization"], early_stopping=False,
        random_state=seed)
    Xtr = np.where(np.isfinite(Xtr), Xtr, np.nan)
    Xte = np.where(np.isfinite(Xte), Xte, np.nan)
    clf.fit(Xtr, np.asarray(ytr, int))
    p = clf.predict_proba(Xte)[:, 1]
    return clip_p(p)


def gbdt_oof_gap(train_dates, Xtr, ytr, mtr, Xte, mte, seed=SEED):
    """Chronological OOF GBDT logit-gap for train rows; final model for test rows.
    The first chronological block has no prior model and gets gap=0 (exact market)."""
    n = len(ytr)
    gap_tr = np.zeros(n, dtype=float)
    dates = np.asarray(train_dates).astype(str)
    ud = sorted(np.unique(dates))
    if len(ud) >= 2:
        k = min(4, len(ud))
        blocks = np.array_split(np.array(ud), k)
        for b in blocks:
            te_mask = np.isin(dates, b)
            prior_dates = [d for d in ud if d < str(b[0])]
            tr_mask = np.isin(dates, prior_dates)
            if tr_mask.sum() < MIN_TRAIN_ROWS or len(np.unique(ytr[tr_mask])) < 2:
                continue
            p = _gbdt_fit_predict(Xtr[tr_mask], ytr[tr_mask], Xtr[te_mask], seed=seed)
            if p is not None:
                gap_tr[te_mask] = logit_safe(p) - mtr[te_mask]
    p_te = _gbdt_fit_predict(Xtr, ytr, Xte, seed=seed)
    gap_te = np.zeros(len(Xte), dtype=float) if p_te is None else logit_safe(p_te) - mte
    return gap_tr, gap_te


# --------------------------------------------------------------------------- features
def feature_matrix_common(df):
    cols = ["mkt_logit", "ask", "spread_feat", "side_no"] + MARKET_DUMMIES
    cols = [c for c in cols if c in df.columns]
    return df[cols].to_numpy(np.float64), cols


def feature_matrix_rich(df, sport):
    base, cols = feature_matrix_common(df)
    extra = [c for c in (HIST_RICH_COLS.get(sport, []) + ["line", "alt_dist"])
             if c in df.columns and pd.to_numeric(df[c], errors="coerce").notna().any()]
    if extra:
        E = df[extra].apply(pd.to_numeric, errors="coerce").to_numpy(np.float64)
        return np.column_stack([base, E]), cols + extra
    return base, cols


def feature_matrix_f3(df):
    base, cols = feature_matrix_common(df)
    extra = [c for c in ["line_num", "minutes_to_tip", "main_line_rank", "injury_flag",
                         "model_logit_gap", "model_missing"] if c in df.columns]
    E = df[extra].apply(pd.to_numeric, errors="coerce").to_numpy(np.float64)
    return np.column_stack([base, E]), cols + extra


def feature_matrix_real(df):
    cols = ["mkt_logit", "price", "side_no", "rest_days", "b2b", "opp_b2b", "abs_spread",
            "base_l5_min", "base_l10_min", "base_season_min", "base_n", "base_start_rate_l10",
            "base_dnp_l5", "proj_min_logged", "live", "lead_h", "n_tickets", "injury_flag",
            "model_logit_gap", "cal_logit_gap", "model_missing", "cal_missing"] + MARKET_DUMMIES
    cols = [c for c in cols if c in df.columns]
    return df[cols].to_numpy(np.float64), cols


# --------------------------------------------------------------------------- bootstrap / evaluation
def _clusters(clusters):
    return np.unique(np.asarray(clusters).astype(str), return_inverse=True)


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float)
    uniq, inv = _clusters(clusters)
    m = len(uniq)
    if m < 2 or len(vals) == 0:
        return [None, None], 1.0
    sums = np.bincount(inv, weights=vals)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bs = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    p = 2 * min((np.sum(bs <= 0) + 1) / (B + 1), (np.sum(bs >= 0) + 1) / (B + 1))
    return ci, float(min(1.0, p))


def boot_ratio(num, den, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    uniq, inv = _clusters(clusters)
    m = len(uniq)
    if m < 2 or len(num) == 0:
        return [None, None], 1.0
    sn = np.bincount(inv, weights=num)
    sd = np.bincount(inv, weights=den)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bs = sn[idx].sum(axis=1) / np.maximum(sd[idx].sum(axis=1), 1e-12)
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    p = 2 * min((np.sum(bs <= 0) + 1) / (B + 1), (np.sum(bs >= 0) + 1) / (B + 1))
    return ci, float(min(1.0, p))


def boot_contrast_ratio(num, den, mask_a, mask_b, clusters, B=B_BOOT, seed=SEED):
    uniq, inv = _clusters(clusters)
    m = len(uniq)
    mask_a = np.asarray(mask_a, bool)
    mask_b = np.asarray(mask_b, bool)
    if m < 2 or not mask_a.any() or not mask_b.any():
        return [None, None], 1.0
    wa, wb = mask_a.astype(float), mask_b.astype(float)
    an = np.bincount(inv, weights=num * wa)
    ad = np.bincount(inv, weights=den * wa)
    bn = np.bincount(inv, weights=num * wb)
    bd = np.bincount(inv, weights=den * wb)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bs = (an[idx].sum(1) / np.maximum(ad[idx].sum(1), 1e-12)
          - bn[idx].sum(1) / np.maximum(bd[idx].sum(1), 1e-12))
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    p = 2 * min((np.sum(bs <= 0) + 1) / (B + 1), (np.sum(bs >= 0) + 1) / (B + 1))
    return ci, float(min(1.0, p))


def calib_delta(df, p_a, p_b, metric, seed=SEED):
    y = df["y"].to_numpy(float)
    p_a = clip_p(p_a)
    p_b = clip_p(p_b)
    if metric == "brier":
        d = (p_a - y) ** 2 - (p_b - y) ** 2
    else:
        la = -(y * np.log(p_a) + (1 - y) * np.log(1 - p_a))
        lb = -(y * np.log(p_b) + (1 - y) * np.log(1 - p_b))
        d = la - lb
    est = float(np.mean(d))
    ci_d, p_d = boot_mean(d, df["et_date"].to_numpy(str), B_BOOT, seed)
    ci_g, p_g = boot_mean(d, df["game_id"].to_numpy(str), B_BOOT, seed + 7)
    return {"estimate": est, "ci_date": ci_d, "ci_game": ci_g, "p_date": p_d, "p_game": p_g}


def make_placebo_mask(df, sel_mask, seed=SEED):
    """Price+date(+sport/market)-matched placebo from the unselected pool without replacement."""
    n = len(df)
    sel_mask = np.asarray(sel_mask, bool)
    placebo = np.zeros(n, dtype=bool)
    if not sel_mask.any() or sel_mask.all():
        return placebo
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    dates = df["et_date"].astype(str).to_numpy()
    sports = (df["sport"].astype(str).to_numpy() if "sport" in df.columns
              else np.array(["NA"] * n))
    mc = (df["market_cat"].astype(str).to_numpy() if "market_cat" in df.columns
          else np.array(["NA"] * n))
    # match within date|sport (and prefer same market_cat)
    keys = [f"{d}|{s}" for d, s in zip(dates, sports)]
    sel_idx = np.where(sel_mask)[0]
    unsel_idx = np.where(~sel_mask)[0]
    by_key = defaultdict(list)
    for i in unsel_idx:
        by_key[keys[i]].append(i)
    used = set()
    for i in sel_idx:
        cand = by_key.get(keys[i], [])
        if not cand:
            continue
        target = ask[i]
        best_j = None
        best_dist = 1e9
        # first try same market_cat and sport key? (key already includes sport)
        for j in cand:
            if j in used:
                continue
            if mc[j] != mc[i]:
                continue
            dist = abs(ask[j] - target)
            if dist < best_dist:
                best_dist, best_j = dist, j
        if best_j is None:
            for j in cand:
                if j in used:
                    continue
                dist = abs(ask[j] - target)
                if dist < best_dist:
                    best_dist, best_j = dist, j
        if best_j is not None:
            used.add(best_j)
            placebo[best_j] = True
    return placebo


def eval_selection_cell(df, sel_mask, model_p, seed=SEED, do_placebo=True):
    sel_mask = np.asarray(sel_mask, bool)
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fee = df["fee"].to_numpy(float)
    cost = ask + fee
    profit = y - cost
    out = {"n_selected": int(sel_mask.sum()), "n_pool": int(len(df)),
           "dates_selected": int(df.loc[sel_mask, "et_date"].nunique()) if sel_mask.any() else 0,
           "games_selected": int(df.loc[sel_mask, "game_id"].nunique()) if sel_mask.any() else 0,
           "roi": None, "mean_profit": None, "hit": None, "mean_ask": None, "mean_p": None,
           "ci_roi_date": [None, None], "ci_roi_game": [None, None],
           "p_roi_date": 1.0, "p_roi_game": 1.0,
           "placebo_n": 0, "placebo_roi": None,
           "diff_roi_placebo": None, "ci_roi_placebo_date": [None, None],
           "ci_roi_placebo_game": [None, None], "p_roi_placebo_date": 1.0,
           "p_roi_placebo_game": 1.0}
    if not sel_mask.any():
        return out
    ys, asks, costs, profs = y[sel_mask], ask[sel_mask], cost[sel_mask], profit[sel_mask]
    ds = df.iloc[np.where(sel_mask)[0]]
    out["roi"] = float(profs.sum() / costs.sum())
    out["mean_profit"] = float(profs.mean())
    out["hit"] = float(ys.mean())
    out["mean_ask"] = float(asks.mean())
    out["mean_p"] = float(np.asarray(model_p)[sel_mask].mean())
    out["ci_roi_date"], out["p_roi_date"] = boot_ratio(profs, costs, ds["et_date"].astype(str).to_numpy(), B_BOOT, seed)
    out["ci_roi_game"], out["p_roi_game"] = boot_ratio(profs, costs, ds["game_id"].astype(str).to_numpy(), B_BOOT, seed + 7)
    if do_placebo:
        pm = make_placebo_mask(df, sel_mask, seed + 11)
        out["placebo_n"] = int(pm.sum())
        if pm.any():
            pds = df.iloc[np.where(pm)[0]]
            out["placebo_roi"] = float(profit[pm].sum() / cost[pm].sum())
            out["diff_roi_placebo"] = float(out["roi"] - out["placebo_roi"])
            ci_d, p_d = boot_contrast_ratio(profit, cost, sel_mask, pm,
                                            df["et_date"].astype(str).to_numpy(), B_BOOT, seed + 13)
            ci_g, p_g = boot_contrast_ratio(profit, cost, sel_mask, pm,
                                            df["game_id"].astype(str).to_numpy(), B_BOOT, seed + 17)
            out["ci_roi_placebo_date"], out["p_roi_placebo_date"] = ci_d, p_d
            out["ci_roi_placebo_game"], out["p_roi_placebo_game"] = ci_g, p_g
    return out


def eval_predictions(df, p_model, p_market, model_name, panel, fold, baseline_name="market",
                     do_placebo=True, seed=SEED, add_ledger=True, sel_mask=None):
    """Compute calibration deltas vs market and vs ask, ROI selection cell, ledger cells."""
    df = df.reset_index(drop=True)
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fee = df["fee"].to_numpy(float)
    p_model = clip_p(p_model)
    p_market = clip_p(p_market)
    p_ask = clip_p(ask)
    cell = {
        "panel": panel, "fold": fold, "model": model_name, "baseline": baseline_name,
        "n": int(len(df)), "dates": int(df["et_date"].nunique()),
        "games": int(df["game_id"].nunique()),
        "hit": float(y.mean()),
        "brier_model": brier(p_model, y), "logloss_model": logloss(p_model, y),
        "ece_model": ece(p_model, y),
        "brier_market": brier(p_market, y), "logloss_market": logloss(p_market, y),
        "brier_ask": brier(p_ask, y), "logloss_ask": logloss(p_ask, y),
        "mean_p_model": float(p_model.mean()), "mean_p_market": float(p_market.mean()),
        "mean_ask": float(ask.mean()),
    }
    cells = []
    for metric in ["brier", "logloss"]:
        d_mkt = calib_delta(df, p_model, p_market, metric, seed)
        cell[f"d_{metric}_vs_market"] = d_mkt
        cells.append({
            "family": "cal_vs_market", "cell": f"{panel}|{fold}|{model_name}|d_{metric}_vs_{baseline_name}",
            "panel": panel, "fold": fold, "model": model_name, "baseline": baseline_name,
            "metric": metric, "estimate": d_mkt["estimate"], "ci_date": d_mkt["ci_date"],
            "ci_game": d_mkt["ci_game"], "p_value": d_mkt["p_date"],
            "n": int(len(df)), "n_dates": int(df["et_date"].nunique()),
        })
        d_ask = calib_delta(df, p_model, p_ask, metric, seed + 3)
        cell[f"d_{metric}_vs_ask"] = d_ask
        cells.append({
            "family": "cal_vs_ask", "cell": f"{panel}|{fold}|{model_name}|d_{metric}_vs_ask",
            "panel": panel, "fold": fold, "model": model_name, "baseline": "ask",
            "metric": metric, "estimate": d_ask["estimate"], "ci_date": d_ask["ci_date"],
            "ci_game": d_ask["ci_game"], "p_value": d_ask["p_date"],
            "n": int(len(df)), "n_dates": int(df["et_date"].nunique()),
        })
    sel = (p_model - (ask + fee)) > 0 if sel_mask is None else np.asarray(sel_mask, bool)
    cell["selection"] = eval_selection_cell(df, sel, p_model, seed, do_placebo=do_placebo)
    s = cell["selection"]
    if s["roi"] is not None:
        cells.append({
            "family": "roi", "cell": f"{panel}|{fold}|{model_name}|roi_edge_gt0",
            "panel": panel, "fold": fold, "model": model_name, "baseline": "0",
            "metric": "roi", "estimate": s["roi"], "ci_date": s["ci_roi_date"],
            "ci_game": s["ci_roi_game"], "p_value": s["p_roi_date"],
            "n": s["n_selected"], "n_dates": s["dates_selected"],
        })
        if s["diff_roi_placebo"] is not None:
            cells.append({
                "family": "roi_vs_placebo", "cell": f"{panel}|{fold}|{model_name}|roi_vs_placebo",
                "panel": panel, "fold": fold, "model": model_name, "baseline": "placebo",
                "metric": "roi_diff", "estimate": s["diff_roi_placebo"],
                "ci_date": s["ci_roi_placebo_date"], "ci_game": s["ci_roi_placebo_game"],
                "p_value": s["p_roi_placebo_date"], "n": s["n_selected"],
                "n_dates": s["dates_selected"],
            })
    # market-only baseline selection cell
    sel_mkt = (p_market - (ask + fee)) > 0
    cell["market_selection"] = eval_selection_cell(df, sel_mkt, p_market, seed + 5, do_placebo=do_placebo)
    if add_ledger:
        cell["_ledger_cells"] = cells
    return cell


# --------------------------------------------------------------------------- run pipeline
def load_panels(input_dir):
    hist = pd.read_parquet(Path(input_dir) / "hist.parquet")
    f3 = pd.read_parquet(Path(input_dir) / "f3.parquet")
    kal = pd.read_parquet(Path(input_dir) / "kalshi.parquet")
    real = pd.read_parquet(Path(input_dir) / "real.parquet")
    for d in (hist, f3, kal, real):
        if "game_id" not in d.columns and "game_key" in d.columns:
            d["game_id"] = d["game_key"].astype(str)
        if "spread_feat" not in d.columns and "spread" in d.columns:
            d["spread_feat"] = pd.to_numeric(d["spread"], errors="coerce")
    return hist, f3, kal, real


HIST_FOLDS = {
    "NBA": [("F1_2024-25", ["2023-24"], "2024-25"),
            ("F2_2025-26", ["2023-24", "2024-25"], "2025-26")],
    "NCAAB": [("F2_2025-26", ["2024-25"], "2025-26")],
    "NFL": [("F1_2024-25", ["2023-24"], "2024-25"),
            ("F2_2025-26", ["2023-24", "2024-25"], "2025-26")],
    "NHL": [("F1_2024-25", ["2023-24"], "2024-25"),
            ("F2_2025-26", ["2023-24", "2024-25"], "2025-26")],
}


def _fit_variant_and_eval(train_df, test_df, feature_fn, panel, fold, models,
                          sport_tag, ledger, summaries, seed=SEED, use_gbdt=False,
                          model_predictions_out=None):
    Xtr, cols = feature_fn(train_df)
    Xte, _ = feature_fn(test_df)
    ytr = train_df["y"].to_numpy(int)
    yte = test_df["y"].to_numpy(int)
    mtr = train_df["mkt_logit"].to_numpy(float)
    mte = test_df["mkt_logit"].to_numpy(float)
    p_market = clip_p(sigmoid(mte))
    model_preds = {}
    gb_oof = gb_te = None
    if use_gbdt:
        gb_oof, gb_te = gbdt_oof_gap(train_df["et_date"].astype(str).to_numpy(),
                                     Xtr, ytr, mtr, Xte, mte, seed=seed)
    for model_name in models:
        if model_name == "gbdtDistill":
            p, r, p_tr, r_tr, info = fit_predict_resnet(
                Xtr, ytr, mtr, Xte, mte, loss_type="asymPos", seed=seed,
                extra_train=gb_oof, extra_test=gb_te)
        else:
            p, r, p_tr, r_tr, info = fit_predict_resnet(
                Xtr, ytr, mtr, Xte, mte, loss_type=model_name, seed=seed)
        p = clip_p(p)
        test_eval = test_df.reset_index(drop=True).copy()
        model_preds[model_name] = {"p": p, "r": r, "fit_info": info,
                                   "p_market": p_market, "df": test_eval}
        cell = eval_predictions(test_eval, p, p_market, model_name, panel, fold,
                                baseline_name="market", do_placebo=True, seed=seed)
        summaries.append({k: v for k, v in cell.items() if k != "_ledger_cells"})
        ledger.extend(cell.get("_ledger_cells", []))
        if model_predictions_out is not None:
            model_predictions_out[(panel, fold, sport_tag, model_name)] = {
                "p": p, "r": r, "p_market": p_market, "df": test_eval}
    # exact market baseline evaluation cell for ledger/reference (same predictions across models)
    cell0 = eval_predictions(test_df.reset_index(drop=True), p_market, p_market, "market", panel, fold,
                             baseline_name="market", do_placebo=True, seed=seed)
    summaries.append({k: v for k, v in cell0.items() if k != "_ledger_cells"})
    ledger.extend(cell0.get("_ledger_cells", []))
    return model_preds


def _combine_pred_eval(pred_list, panel, fold, model_name, ledger, summaries, baseline_name="market",
                       do_placebo=True, seed=SEED):
    """pred_list: list of dicts with df, p, p_market. Concatenate and evaluate."""
    if not pred_list:
        return None
    dfs = []
    ps, pms = [], []
    for item in pred_list:
        dfs.append(item["df"].reset_index(drop=True))
        ps.append(np.asarray(item["p"], float))
        pms.append(np.asarray(item["p_market"], float))
    df = pd.concat(dfs, ignore_index=True)
    p = np.concatenate(ps)
    pm = np.concatenate(pms)
    cell = eval_predictions(df, p, pm, model_name, panel, fold, baseline_name=baseline_name,
                            do_placebo=do_placebo, seed=seed)
    summaries.append({k: v for k, v in cell.items() if k != "_ledger_cells"})
    ledger.extend(cell.get("_ledger_cells", []))
    return {"df": df, "p": p, "p_market": pm, "cell": cell}


def recompute_gate_checks(summaries, ledger, gate_cells):
    """Make BH/Holm gate checks require beneficial direction (ROI>0, calibration delta<0)."""
    S = {(s.get("panel"), s.get("fold"), s.get("model")): s for s in summaries}
    for key, g in gate_cells.items():
        if not g.get("available"):
            continue
        s = S.get((g.get("panel"), g.get("fold"), g.get("model")))
        if s is None:
            continue
        sel = s.get("selection", {})
        roi = sel.get("roi")
        db = s.get("d_brier_vs_market", {}).get("estimate")
        dl = s.get("d_logloss_vs_market", {}).get("estimate")
        checks = g.get("checks", {})
        beneficial = bool(roi is not None and roi > 0 and db is not None and db < 0
                          and dl is not None and dl < 0)
        checks["bh_q_le_0.05"] = bool(
            beneficial and g.get("roi_min_q_bh") is not None and g.get("roi_min_q_bh") <= 0.05
            and g.get("cal_min_q_bh") is not None and g.get("cal_min_q_bh") <= 0.05)
        checks["holm_le_0.05"] = bool(
            beneficial and g.get("roi_min_q_holm") is not None and g.get("roi_min_q_holm") <= 0.05
            and g.get("cal_min_q_holm") is not None and g.get("cal_min_q_holm") <= 0.05)
        g["checks"] = checks
        g["all_available_checks_pass"] = bool(all(v for v in checks.values() if v is not None))
        g["beneficial_direction"] = beneficial
    return gate_cells


def run_pipeline(input_dir, out_dir, quick=False):
    t_start = time.time()
    inp = Path(input_dir)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    hist, f3, kal, real = load_panels(inp)
    # common sport labels
    hist["sport"] = hist["sport"].astype(str).str.upper()
    f3["sport"] = f3["sport"].astype(str).str.upper()
    kal["sport"] = kal["sport"].astype(str).str.upper()
    real["sport"] = real["sport"].astype(str).str.lower()

    ledger = []
    summaries = []
    all_results = {"started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "quick": bool(quick)}
    preds_store = {}  # for primary panels/pooled and ensemble

    # ---------------- 1. Historical rich and common multi-season WF
    hist_rich_preds = defaultdict(list)   # (sport, model) -> list preds
    hist_common_preds = defaultdict(list)
    hist_fold_point = []
    for sport in ["NBA", "NCAAB", "NFL", "NHL"]:
        hs = hist[hist["sport"] == sport].copy()
        for fold, tr_seasons, te_season in HIST_FOLDS[sport]:
            tr = hs[hs["season"].isin(tr_seasons)].copy()
            te = hs[hs["season"] == te_season].copy()
            if len(tr) < MIN_TRAIN_ROWS or len(te) == 0:
                continue
            # rich
            fn_rich = lambda d, sp=sport: feature_matrix_rich(d, sp)
            mdict = _fit_variant_and_eval(
                tr, te, fn_rich, f"HIST_RICH_{sport}", fold,
                ["symL2", "asymPos", "sparseGate"], sport, ledger, summaries, seed=SEED)
            for mn, md in mdict.items():
                hist_rich_preds[(sport, mn)].append({"df": md["df"], "p": md["p"], "p_market": md["p_market"]})
                hist_fold_point.append({
                    "panel": f"HIST_RICH_{sport}", "fold": fold, "model": mn, "sport": sport,
                    "n": int(len(te)), "dates": int(te["et_date"].nunique()),
                    "brier": brier(md["p"], te["y"].to_numpy()),
                    "logloss": logloss(md["p"], te["y"].to_numpy()),
                    "roi": float(((te["y"].to_numpy() - (te["ask"].to_numpy() + te["fee"].to_numpy()))
                                  [md["p"] - (te["ask"].to_numpy() + te["fee"].to_numpy()) > 0].sum()) /
                                 max((te["ask"].to_numpy() + te["fee"].to_numpy())
                                     [md["p"] - (te["ask"].to_numpy() + te["fee"].to_numpy()) > 0].sum(), 1e-12))
                    if ((md["p"] - (te["ask"].to_numpy() + te["fee"].to_numpy())) > 0).any() else None,
                })
            # common + H2 gbdt distill
            fn_common = feature_matrix_common
            mdict_c = _fit_variant_and_eval(
                tr, te, fn_common, f"HIST_COMMON_{sport}", fold,
                ["symL2", "asymPos", "sparseGate", "gbdtDistill"], sport, ledger, summaries,
                seed=SEED, use_gbdt=True)
            for mn, md in mdict_c.items():
                hist_common_preds[(sport, mn)].append({"df": md["df"], "p": md["p"], "p_market": md["p_market"]})
                hist_fold_point.append({
                    "panel": f"HIST_COMMON_{sport}", "fold": fold, "model": mn, "sport": sport,
                    "n": int(len(te)), "dates": int(te["et_date"].nunique()),
                    "brier": brier(md["p"], te["y"].to_numpy()),
                    "logloss": logloss(md["p"], te["y"].to_numpy()),
                    "roi": None,
                })
    # pooled historical per sport
    for key_kind, store, panel_base in [("rich", hist_rich_preds, "HIST_RICH"), ("common", hist_common_preds, "HIST_COMMON")]:
        for sport in ["NBA", "NCAAB", "NFL", "NHL"]:
            for mn in (["symL2", "asymPos", "sparseGate"] if key_kind == "rich"
                       else ["symL2", "asymPos", "sparseGate", "gbdtDistill"]):
                plist = store.get((sport, mn), [])
                if plist:
                    _combine_pred_eval(plist, f"{panel_base}_{sport}", "POOLED", mn, ledger, summaries,
                                       baseline_name="market", do_placebo=True, seed=SEED)
    all_results["hist_fold_point"] = hist_fold_point

    # historical training sets per sport (all prior seasons) for transfer
    hist_train_by_sport = {sp: hist[hist["sport"] == sp].copy() for sp in ["NBA", "NCAAB", "NFL", "NHL"]}

    # ---------------- 2. F3 Dec-2026 frozen transfer (prior seasons -> 2026-27)
    f3_preds_by_sport_model = defaultdict(dict)  # (sport, model) -> dict
    for sport in ["NBA", "NCAAB", "NHL"]:
        tr = hist_train_by_sport[sport]
        te = f3[f3["sport"] == sport].copy().reset_index(drop=True)
        if len(tr) < MIN_TRAIN_ROWS or len(te) == 0:
            continue
        mdict = _fit_variant_and_eval(
            tr, te, feature_matrix_common, f"F3_TRANSFER_{sport}", "2026-27_all_dates",
            ["symL2", "asymPos", "sparseGate", "gbdtDistill"], sport, ledger, summaries,
            seed=SEED, use_gbdt=True)
        for mn, md in mdict.items():
            f3_preds_by_sport_model[(sport, mn)] = md
            preds_store[("F3_TRANSFER", sport, mn)] = md
        # H3 ensemble of 5 seeds asymPos on same transfer train/test
        Xtr, _ = feature_matrix_common(tr)
        Xte, _ = feature_matrix_common(te)
        ytr = tr["y"].to_numpy(int)
        mtr = tr["mkt_logit"].to_numpy(float)
        mte = te["mkt_logit"].to_numpy(float)
        Ztr, Zte = fit_transform_X(Xtr, Xte)
        ens_p, ens_sel, ens_r = [], [], []
        for sd in HP["ensemble_seeds"]:
            net = ResNet(Ztr.shape[1], h=HP["hidden"], gate=False, loss_type="asymPos", seed=sd,
                         rmax=HP["rmax"], lams=HP["asymPos"], wd=HP["weight_decay"])
            net.fit(Ztr, ytr.astype(float), mtr, maxiter=HP["maxiter"])
            p_s, r_s = net.predict(Zte, mte)
            ens_p.append(clip_p(p_s))
            ens_r.append(r_s)
            ens_sel.append((clip_p(p_s) - (te["ask"].to_numpy(float) + te["fee"].to_numpy(float))) > 0)
        member_r = list(ens_r)
        ens_p = np.mean(ens_p, axis=0)
        ens_r = np.mean(ens_r, axis=0)
        ens_sel = np.array(ens_sel)
        p_market = clip_p(sigmoid(mte))
        cell_ens = eval_predictions(te, ens_p, p_market, "ensemble_asymPos", f"F3_TRANSFER_{sport}",
                                    "2026-27_all_dates", baseline_name="market", do_placebo=True, seed=SEED)
        summaries.append({k: v for k, v in cell_ens.items() if k != "_ledger_cells"})
        ledger.extend(cell_ens.get("_ledger_cells", []))
        # H3 rank stability / abstention
        sel_frac = ens_sel.mean(axis=0)
        abstain_mask = sel_frac >= HP["abstain_min_agreement"]
        sel_mean = ((ens_p - (te["ask"].to_numpy(float) + te["fee"].to_numpy(float))) > 0)
        cell_abst = eval_predictions(te, ens_p, p_market, "ensemble_abstain_0.8", f"F3_TRANSFER_{sport}",
                                     "2026-27_all_dates", baseline_name="market", do_placebo=True, seed=SEED,
                                     sel_mask=(sel_mean & abstain_mask))
        summaries.append({k: v for k, v in cell_abst.items() if k != "_ledger_cells"})
        ledger.extend(cell_abst.get("_ledger_cells", []))
        # rank stability metrics
        member_sel = ens_sel
        jaccards = []
        topn_overlaps = []
        for i in range(len(HP["ensemble_seeds"])):
            for j in range(i + 1, len(HP["ensemble_seeds"])):
                a, b = member_sel[i], member_sel[j]
                union = np.logical_or(a, b).sum()
                jac = float(np.logical_and(a, b).sum() / union) if union > 0 else 1.0
                jaccards.append(jac)
                # top-100 union ranked by residual
                ri, rj = member_r[i], member_r[j]
                kk = min(100, len(ri))
                ti = set(np.argsort(-ri)[:kk]); tj = set(np.argsort(-rj)[:kk])
                topn_overlaps.append(len(ti & tj) / kk)
        rho = float(spearmanr(member_r[0], member_r[1]).statistic) if len(member_r) >= 2 else None
        all_results.setdefault("h3_rank_stability", {})[sport] = {
            "jaccard_selected_mean": float(np.mean(jaccards)) if jaccards else None,
            "jaccard_selected_min": float(np.min(jaccards)) if jaccards else None,
            "top100_overlap_mean": float(np.mean(topn_overlaps)) if topn_overlaps else None,
            "spearman_residual_seed0_seed1": rho,
            "selection_agreement_hist": {str(k): int(v) for k, v in
                                         zip(*np.unique(np.round(sel_frac, 2), return_counts=True))},
            "n_selected_ensemble_mean": int(sel_mean.sum()),
            "n_selected_abstain_0.8": int((sel_mean & abstain_mask).sum()),
            "cell_ensemble": {k: v for k, v in cell_ens.items() if k != "_ledger_cells"},
            "cell_abstain": {k: v for k, v in cell_abst.items() if k != "_ledger_cells"},
        }
    # pooled F3 transfer across sports
    for mn in ["symL2", "asymPos", "sparseGate", "gbdtDistill"]:
        plist = []
        for sport in ["NBA", "NCAAB", "NHL"]:
            md = f3_preds_by_sport_model.get((sport, mn))
            if md is not None:
                plist.append(md)
        _combine_pred_eval(plist, "F3_TRANSFER_POOLED", "2026-27_all_dates", mn, ledger, summaries,
                           baseline_name="market", do_placebo=True, seed=SEED)

    # ---------------- 3. Kalshi 85-95 2026-27 frozen transfer
    kal_2026 = kal[kal["period"] == "2026-27"].copy()
    kal_preds_by_sport_model = defaultdict(dict)
    for sport in ["NBA", "NCAAB", "NFL", "NHL"]:
        tr = hist_train_by_sport.get(sport)
        if tr is None or len(tr) < MIN_TRAIN_ROWS:
            continue
        te = kal_2026[kal_2026["sport"] == sport].copy().reset_index(drop=True)
        if len(te) == 0:
            continue
        mdict = _fit_variant_and_eval(
            tr, te, feature_matrix_common, f"KALSHI_TRANSFER_{sport}", "2026-27_all_dates",
            ["symL2", "asymPos", "sparseGate", "gbdtDistill"], sport, ledger, summaries,
            seed=SEED, use_gbdt=True)
        for mn, md in mdict.items():
            kal_preds_by_sport_model[(sport, mn)] = md
        # H3 ensemble
        Xtr, _ = feature_matrix_common(tr)
        Xte, _ = feature_matrix_common(te)
        ytr = tr["y"].to_numpy(int)
        mtr = tr["mkt_logit"].to_numpy(float)
        mte = te["mkt_logit"].to_numpy(float)
        Ztr, Zte = fit_transform_X(Xtr, Xte)
        ens_p, ens_r, ens_sel = [], [], []
        for sd in HP["ensemble_seeds"]:
            net = ResNet(Ztr.shape[1], h=HP["hidden"], gate=False, loss_type="asymPos", seed=sd,
                         rmax=HP["rmax"], lams=HP["asymPos"], wd=HP["weight_decay"])
            net.fit(Ztr, ytr.astype(float), mtr, maxiter=HP["maxiter"])
            p_s, r_s = net.predict(Zte, mte)
            ens_p.append(clip_p(p_s)); ens_r.append(r_s)
            ens_sel.append((clip_p(p_s) - (te["ask"].to_numpy(float) + te["fee"].to_numpy(float))) > 0)
        member_r = list(ens_r)
        ens_p = np.mean(ens_p, axis=0); ens_r = np.mean(ens_r, axis=0); ens_sel = np.array(ens_sel)
        p_market = clip_p(sigmoid(mte))
        cell_ens = eval_predictions(te, ens_p, p_market, "ensemble_asymPos", f"KALSHI_TRANSFER_{sport}",
                                    "2026-27_all_dates", baseline_name="market", do_placebo=True, seed=SEED)
        summaries.append({k: v for k, v in cell_ens.items() if k != "_ledger_cells"})
        ledger.extend(cell_ens.get("_ledger_cells", []))
        sel_frac = ens_sel.mean(axis=0)
        abstain_mask = sel_frac >= HP["abstain_min_agreement"]
        sel_mean = ((ens_p - (te["ask"].to_numpy(float) + te["fee"].to_numpy(float))) > 0)
        cell_abst = eval_predictions(te, ens_p, p_market, "ensemble_abstain_0.8", f"KALSHI_TRANSFER_{sport}",
                                     "2026-27_all_dates", baseline_name="market", do_placebo=True, seed=SEED,
                                     sel_mask=(sel_mean & abstain_mask))
        summaries.append({k: v for k, v in cell_abst.items() if k != "_ledger_cells"})
        ledger.extend(cell_abst.get("_ledger_cells", []))
        jaccards, topn = [], []
        for i in range(len(HP["ensemble_seeds"])):
            for j in range(i + 1, len(HP["ensemble_seeds"])):
                a, b = ens_sel[i], ens_sel[j]
                union = np.logical_or(a, b).sum()
                jaccards.append(float(np.logical_and(a, b).sum() / union) if union > 0 else 1.0)
                ri, rj = member_r[i], member_r[j]
                kk = min(100, len(ri))
                ti = set(np.argsort(-ri)[:kk]); tj = set(np.argsort(-rj)[:kk])
                topn.append(len(ti & tj) / kk)
        all_results.setdefault("h3_rank_stability", {})[f"KALSHI_{sport}"] = {
            "jaccard_selected_mean": float(np.mean(jaccards)) if jaccards else None,
            "top100_overlap_mean": float(np.mean(topn)) if topn else None,
            "spearman_residual_seed0_seed1": float(spearmanr(member_r[0], member_r[1]).statistic) if len(member_r) >= 2 else None,
            "n_selected_ensemble_mean": int(sel_mean.sum()),
            "n_selected_abstain_0.8": int((sel_mean & abstain_mask).sum()),
            "cell_ensemble": {k: v for k, v in cell_ens.items() if k != "_ledger_cells"},
            "cell_abstain": {k: v for k, v in cell_abst.items() if k != "_ledger_cells"},
        }
    for mn in ["symL2", "asymPos", "sparseGate", "gbdtDistill"]:
        plist = []
        for sport in ["NBA", "NCAAB", "NFL", "NHL"]:
            md = kal_preds_by_sport_model.get((sport, mn))
            if md is not None:
                plist.append(md)
        _combine_pred_eval(plist, "KALSHI_TRANSFER_POOLED", "2026-27_all_dates", mn, ledger, summaries,
                           baseline_name="market", do_placebo=True, seed=SEED)

    # ---------------- 4. F3 Design B (expanding within Dec-2026, F3-specific features)
    F3_FOLDS = [
        ("B1", ["2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06"],
         ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13"]),
        ("B2", ["2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06", "2026-12-07", "2026-12-08",
                "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13"],
         ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-19"]),
        ("B3", ["2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06", "2026-12-07", "2026-12-08",
                "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13", "2026-12-14",
                "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-19"],
         ["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25", "2026-12-26", "2026-12-27"]),
    ]
    f3b_preds = defaultdict(list)
    for fold, tr_dates, te_dates in F3_FOLDS:
        tr = f3[f3["et_date"].isin(tr_dates)].copy()
        te = f3[f3["et_date"].isin(te_dates)].copy()
        if len(tr) < MIN_TRAIN_ROWS or len(te) == 0:
            continue
        mdict = _fit_variant_and_eval(
            tr, te, feature_matrix_f3, "F3_DESIGNB", fold,
            ["symL2", "asymPos", "sparseGate"], "ALL", ledger, summaries, seed=SEED)
        for mn, md in mdict.items():
            f3b_preds[mn].append({"df": md["df"], "p": md["p"], "p_market": md["p_market"]})
    for mn in ["symL2", "asymPos", "sparseGate"]:
        if f3b_preds.get(mn):
            _combine_pred_eval(f3b_preds[mn], "F3_DESIGNB_POOLED", "POOLED", mn, ledger, summaries,
                               baseline_name="market", do_placebo=True, seed=SEED)

    # ---------------- 5. Real selected-leg diagnostic (non-holdout, expanding ET-date folds)
    real_preds = []
    real_preds_by_sport = defaultdict(list)
    for sport in ["nba", "nhl", "nfl", "cbb"]:
        rs = real[(real["sport"] == sport) & (real["live"] == 0)].copy()
        if len(rs) < 100:
            continue
        dates = sorted(rs["et_date"].astype(str).unique())
        if len(dates) < 4:
            continue
        # 3 expanding blocks: train first 40% -> next 20%; train 60% -> next 20%; train 80% -> last 20%
        blocks = []
        cuts = [(0, int(0.4 * len(dates)), int(0.6 * len(dates))),
                (0, int(0.6 * len(dates)), int(0.8 * len(dates))),
                (0, int(0.8 * len(dates)), len(dates))]
        for bi, (a, b, c) in enumerate(cuts):
            tr_dates = dates[a:b]; te_dates = dates[b:c]
            tr = rs[rs["et_date"].isin(tr_dates)].copy()
            te = rs[rs["et_date"].isin(te_dates)].copy()
            if len(tr) < 120 or len(te) == 0:
                continue
            Xtr, _ = feature_matrix_real(tr)
            Xte, _ = feature_matrix_real(te)
            ytr = tr["y"].to_numpy(int)
            mtr = tr["mkt_logit"].to_numpy(float)
            mte = te["mkt_logit"].to_numpy(float)
            p, r, _, _, info = fit_predict_resnet(Xtr, ytr, mtr, Xte, mte, loss_type="asymPos", seed=SEED)
            p = clip_p(p)
            pm = clip_p(sigmoid(mte))
            cell = eval_predictions(te.reset_index(drop=True), p, pm, "asymPos", f"REAL_DIAG_{sport}", f"R{bi+1}",
                                    baseline_name="market_proxy_ask", do_placebo=True, seed=SEED)
            summaries.append({k: v for k, v in cell.items() if k != "_ledger_cells"})
            ledger.extend(cell.get("_ledger_cells", []))
            rec = {"df": te.reset_index(drop=True), "p": p, "p_market": pm, "sport": sport}
            real_preds.append(rec)
            real_preds_by_sport[sport].append(rec)
    # pooled real diagnostic per sport and across sports
    for sport, plist in real_preds_by_sport.items():
        if plist:
            dfs = pd.concat([x["df"] for x in plist], ignore_index=True)
            ps = np.concatenate([x["p"] for x in plist]); pms = np.concatenate([x["p_market"] for x in plist])
            cell = eval_predictions(dfs, ps, pms, "asymPos", f"REAL_DIAG_{sport}", "POOLED",
                                    baseline_name="market_proxy_ask", do_placebo=True, seed=SEED)
            summaries.append({k: v for k, v in cell.items() if k != "_ledger_cells"})
            ledger.extend(cell.get("_ledger_cells", []))
    if real_preds:
        dfs = pd.concat([x["df"] for x in real_preds], ignore_index=True)
        ps = np.concatenate([x["p"] for x in real_preds]); pms = np.concatenate([x["p_market"] for x in real_preds])
        cell = eval_predictions(dfs, ps, pms, "asymPos", "REAL_DIAG_POOLED", "POOLED",
                                baseline_name="market_proxy_ask", do_placebo=True, seed=SEED)
        summaries.append({k: v for k, v in cell.items() if k != "_ledger_cells"})
        ledger.extend(cell.get("_ledger_cells", []))

    # ---------------- 6. Feature discovery (>=5 candidates; all in BH/Holm)
    feature_cells = []
    # 6a. Odds microstructure candidates on historical NBA F1/F2
    nba_hist = hist[hist["sport"] == "NBA"].copy()
    for cand in ODDS_CANDS:
        if cand not in nba_hist.columns:
            continue
        # base predictions on rows with candidate non-null, using F1/F2 strict WF
        oos_base, oos_cand = [], []
        for fold, tr_seasons, te_season in HIST_FOLDS["NBA"]:
            sub = nba_hist[nba_hist[cand].notna()].copy()
            tr = sub[sub["season"].isin(tr_seasons)].copy()
            te = sub[sub["season"] == te_season].copy()
            if len(tr) < MIN_TRAIN_ROWS or len(te) == 0:
                continue
            Xtr, cols = feature_matrix_common(tr)
            Xte, _ = feature_matrix_common(te)
            ytr = tr["y"].to_numpy(int); mtr = tr["mkt_logit"].to_numpy(float)
            mte = te["mkt_logit"].to_numpy(float)
            # base
            p_b, _, _, _, _ = fit_predict_resnet(Xtr, ytr, mtr, Xte, mte, loss_type="asymPos", seed=SEED)
            # candidate
            ctr = tr[cand].to_numpy(float); cte = te[cand].to_numpy(float)
            p_c, _, _, _, _ = fit_predict_resnet(Xtr, ytr, mtr, Xte, mte, loss_type="asymPos", seed=SEED,
                                                 extra_train=ctr, extra_test=cte)
            d = te.reset_index(drop=True).copy()
            d["p_base"] = clip_p(p_b); d["p_cand"] = clip_p(p_c)
            oos_base.append(d)
        if not oos_base:
            continue
        d = pd.concat(oos_base, ignore_index=True)
        for metric in ["brier", "logloss"]:
            dd = calib_delta(d, d["p_cand"].to_numpy(), d["p_base"].to_numpy(), metric, SEED)
            cellrow = {
                "family": "feature_discovery", "candidate": cand, "source": "odds_hist_prop_lines",
                "panel": "HIST_NBA_MATCHED", "metric": metric, "estimate": dd["estimate"],
                "ci_date": dd["ci_date"], "ci_game": dd["ci_game"], "p_value": dd["p_date"],
                "n": int(len(d)), "n_dates": int(d["et_date"].nunique()),
                "delta_logloss": dd["estimate"] if metric == "logloss" else None,
                "delta_brier": dd["estimate"] if metric == "brier" else None,
            }
            feature_cells.append(cellrow); ledger.append(cellrow)
    # 6b. PBP NBA candidates on F3 NBA Dec 21-26 (date-expanding)
    f3_nba = f3[f3["sport"] == "NBA"].copy()
    for cand in PBP_CANDS:
        if cand not in f3_nba.columns:
            continue
        sub_all = f3_nba[f3_nba[cand].notna()].copy()
        dates = sorted(sub_all["et_date"].astype(str).unique())
        preds = []
        for di in range(1, len(dates)):
            tr = sub_all[sub_all["et_date"].isin(dates[:di])].copy()
            te = sub_all[sub_all["et_date"] == dates[di]].copy()
            if len(tr) < MIN_TRAIN_ROWS or len(te) == 0:
                continue
            Xtr, _ = feature_matrix_f3(tr); Xte, _ = feature_matrix_f3(te)
            ytr = tr["y"].to_numpy(int); mtr = tr["mkt_logit"].to_numpy(float)
            mte = te["mkt_logit"].to_numpy(float)
            p_b, _, _, _, _ = fit_predict_resnet(Xtr, ytr, mtr, Xte, mte, loss_type="asymPos", seed=SEED)
            ctr = tr[cand].to_numpy(float); cte = te[cand].to_numpy(float)
            p_c, _, _, _, _ = fit_predict_resnet(Xtr, ytr, mtr, Xte, mte, loss_type="asymPos", seed=SEED,
                                                 extra_train=ctr, extra_test=cte)
            d = te.reset_index(drop=True).copy()
            d["p_base"] = clip_p(p_b); d["p_cand"] = clip_p(p_c)
            preds.append(d)
        if not preds:
            continue
        d = pd.concat(preds, ignore_index=True)
        if len(d) < 30 or d["et_date"].nunique() < 2:
            # still log as tested with n<30/one-date? include n=0? log candidate as inconclusive
            feature_cells.append({
                "family": "feature_discovery", "candidate": cand, "source": "pbp_nba",
                "panel": "F3_NBA_MATCHED", "metric": "brier", "estimate": None,
                "ci_date": [None, None], "ci_game": [None, None], "p_value": 1.0,
                "n": int(len(d)), "n_dates": int(d["et_date"].nunique()),
                "delta_brier": None, "delta_logloss": None, "note": "insufficient dates/rows",
            })
            ledger.append(feature_cells[-1])
            continue
        for metric in ["brier", "logloss"]:
            dd = calib_delta(d, d["p_cand"].to_numpy(), d["p_base"].to_numpy(), metric, SEED)
            cellrow = {
                "family": "feature_discovery", "candidate": cand, "source": "pbp_nba",
                "panel": "F3_NBA_MATCHED", "metric": metric, "estimate": dd["estimate"],
                "ci_date": dd["ci_date"], "ci_game": dd["ci_game"], "p_value": dd["p_date"],
                "n": int(len(d)), "n_dates": int(d["et_date"].nunique()),
                "delta_brier": dd["estimate"] if metric == "brier" else None,
                "delta_logloss": dd["estimate"] if metric == "logloss" else None,
            }
            feature_cells.append(cellrow); ledger.append(cellrow)
    all_results["feature_discovery"] = feature_cells

    # ---------------- 7. BH/Holm across all ledger cells
    pvals = [float(c.get("p_value", 1.0)) if c.get("p_value") is not None else np.nan for c in ledger]
    qbh, qholm = bh_holm(pvals)
    for i, c in enumerate(ledger):
        c["q_bh"] = None if not np.isfinite(qbh[i]) else float(qbh[i])
        c["q_holm"] = None if not np.isfinite(qholm[i]) else float(qholm[i])
    all_results["ledger_n"] = int(len(ledger))
    all_results["ledger_summary"] = {
        "n_cells": int(len(ledger)),
        "n_finite_p": int(np.isfinite(pvals).sum()),
        "bh_le_0.05": int(np.nansum(qbh <= 0.05)),
        "holm_le_0.05": int(np.nansum(qholm <= 0.05)),
        "min_bh": float(np.nanmin(qbh)) if np.isfinite(qbh).any() else None,
        "min_holm": float(np.nanmin(qholm)) if np.isfinite(qholm).any() else None,
        "families": dict(Counter(c.get("family", "?") for c in ledger)),
    }

    # add BH/Holm to summaries where matching cell exists (by panel/fold/model)
    def attach_q(cell):
        # find matching ledger cells for this exact panel/fold/model and compute min q for cal/roi
        out = {}
        for fam in ["cal_vs_market", "roi", "roi_vs_placebo"]:
            rows = [c for c in ledger if c.get("family") == fam and c.get("panel") == cell.get("panel")
                    and c.get("fold") == cell.get("fold") and c.get("model") == cell.get("model")]
            if rows:
                out[fam + "_min_q_bh"] = float(min(r["q_bh"] for r in rows if r.get("q_bh") is not None)) if any(r.get("q_bh") is not None for r in rows) else None
                out[fam + "_min_q_holm"] = float(min(r["q_holm"] for r in rows if r.get("q_holm") is not None)) if any(r.get("q_holm") is not None for r in rows) else None
        return out
    for s in summaries:
        s.update(attach_q(s))

    # ---------------- 8. Gate evaluation and verdict
    def get_summary(panel, fold, model):
        for s in summaries:
            if s.get("panel") == panel and s.get("fold") == fold and s.get("model") == model:
                return s
        return None

    def qcells(panel, fold, model, family):
        return [c for c in ledger if c.get("family") == family and c.get("panel") == panel
                and c.get("fold") == fold and c.get("model") == model]

    def gate_cell(panel, fold, model, require_fold_consistency=None):
        s = get_summary(panel, fold, model)
        if s is None:
            return {"available": False}
        sel = s.get("selection", {})
        roi = sel.get("roi")
        ci_d = sel.get("ci_roi_date", [None, None])
        ci_g = sel.get("ci_roi_game", [None, None])
        roi_cells = qcells(panel, fold, model, "roi")
        cal_cells = qcells(panel, fold, model, "cal_vs_market")
        roi_q = min([c["q_bh"] for c in roi_cells if c.get("q_bh") is not None], default=None)
        roi_h = min([c["q_holm"] for c in roi_cells if c.get("q_holm") is not None], default=None)
        cal_q = min([c["q_bh"] for c in cal_cells if c.get("q_bh") is not None], default=None)
        cal_h = min([c["q_holm"] for c in cal_cells if c.get("q_holm") is not None], default=None)
        checks = {
            "roi_positive": bool(roi is not None and roi > 0),
            "ci_roi_date_lo_positive": bool(ci_d[0] is not None and ci_d[0] > 0),
            "ci_roi_game_lo_positive": bool(ci_g[0] is not None and ci_g[0] > 0),
            "n_selected_ge_50": bool(sel.get("n_selected", 0) >= 50),
            "dates_selected_ge_15": bool(sel.get("dates_selected", 0) >= 15),
            "placebo_roi_diff_positive": bool(sel.get("diff_roi_placebo") is not None and sel.get("diff_roi_placebo", -1) > 0),
            "bh_q_le_0.05": bool(roi_q is not None and roi_q <= 0.05 and cal_q is not None and cal_q <= 0.05),
            "holm_le_0.05": bool(roi_h is not None and roi_h <= 0.05 and cal_h is not None and cal_h <= 0.05),
            "beats_mid_brier": bool(s.get("d_brier_vs_market", {}).get("estimate", 1) < 0),
            "beats_mid_logloss": bool(s.get("d_logloss_vs_market", {}).get("estimate", 1) < 0),
            "beats_b1_close_brier": None,  # unavailable in local panels
            "beats_b1_close_logloss": None,
            "consistent_fold_direction": (None if require_fold_consistency is None else bool(require_fold_consistency)),
        }
        return {
            "available": True, "panel": panel, "fold": fold, "model": model,
            "roi": roi, "ci_roi_date": ci_d, "ci_roi_game": ci_g,
            "n_selected": sel.get("n_selected"), "dates_selected": sel.get("dates_selected"),
            "placebo_roi": sel.get("placebo_roi"), "diff_roi_placebo": sel.get("diff_roi_placebo"),
            "d_brier_vs_market": s.get("d_brier_vs_market"), "d_logloss_vs_market": s.get("d_logloss_vs_market"),
            "roi_min_q_bh": roi_q, "roi_min_q_holm": roi_h,
            "cal_min_q_bh": cal_q, "cal_min_q_holm": cal_h,
            "checks": checks,
            "all_available_checks_pass": bool(all(v for v in checks.values() if v is not None)),
            "b1_unavailable": not any(v is not None for v in [checks["beats_b1_close_brier"], checks["beats_b1_close_logloss"]]),
        }

    gate_cells = {
        "F3_TRANSFER_POOLED_asymPos": gate_cell("F3_TRANSFER_POOLED", "2026-27_all_dates", "asymPos"),
        "KALSHI_TRANSFER_POOLED_asymPos": gate_cell("KALSHI_TRANSFER_POOLED", "2026-27_all_dates", "asymPos"),
        "F3_TRANSFER_NBA_asymPos": gate_cell("F3_TRANSFER_NBA", "2026-27_all_dates", "asymPos"),
        "F3_TRANSFER_NCAAB_asymPos": gate_cell("F3_TRANSFER_NCAAB", "2026-27_all_dates", "asymPos"),
        "F3_TRANSFER_NHL_asymPos": gate_cell("F3_TRANSFER_NHL", "2026-27_all_dates", "asymPos"),
        "KALSHI_TRANSFER_NBA_asymPos": gate_cell("KALSHI_TRANSFER_NBA", "2026-27_all_dates", "asymPos"),
        "KALSHI_TRANSFER_NCAAB_asymPos": gate_cell("KALSHI_TRANSFER_NCAAB", "2026-27_all_dates", "asymPos"),
        "KALSHI_TRANSFER_NFL_asymPos": gate_cell("KALSHI_TRANSFER_NFL", "2026-27_all_dates", "asymPos"),
        "KALSHI_TRANSFER_NHL_asymPos": gate_cell("KALSHI_TRANSFER_NHL", "2026-27_all_dates", "asymPos"),
        "F3_DESIGNB_POOLED_asymPos": gate_cell("F3_DESIGNB_POOLED", "POOLED", "asymPos"),
    }
    gate_cells = recompute_gate_checks(summaries, ledger, gate_cells)
    # full-season fold consistency for historical asymPos pooled cells (point direction across folds)
    hist_dir = {}
    for sport in ["NBA", "NCAAB", "NFL", "NHL"]:
        for kind in ["HIST_RICH", "HIST_COMMON"]:
            folds = [x for x in hist_fold_point if x["panel"] == f"{kind}_{sport}" and x["model"] == "asymPos"]
            if folds:
                dirs = []
                for x in folds:
                    # direction: brier improvement vs market not stored in point? use roi if available else brier no
                    dirs.append(x)
                hist_dir[f"{kind}_{sport}"] = dirs

    edge_candidates = {k: v for k, v in gate_cells.items() if v.get("available")}
    any_all_pass = False
    for k, v in edge_candidates.items():
        c = v["checks"]
        if all(c[x] is True for x in ["roi_positive", "ci_roi_date_lo_positive", "ci_roi_game_lo_positive",
                                      "n_selected_ge_50", "dates_selected_ge_15", "placebo_roi_diff_positive",
                                      "bh_q_le_0.05", "holm_le_0.05", "beats_mid_brier", "beats_mid_logloss"]):
            any_all_pass = True
    # calibration replication criterion for DEPLOYABLE FIX
    cal_rep = False
    cal_reps = []
    for key in ["F3_TRANSFER_POOLED", "KALSHI_TRANSFER_POOLED"]:
        for panel_prefix in [key]:
            pass
    # check asymPos vs mid in primary transfer pooled cells
    for panel, fold in [("F3_TRANSFER_POOLED", "2026-27_all_dates"), ("KALSHI_TRANSFER_POOLED", "2026-27_all_dates")]:
        s = get_summary(panel, fold, "asymPos")
        if s:
            db = s.get("d_brier_vs_market", {}); dl = s.get("d_logloss_vs_market", {})
            dbd = db.get("ci_date") or [None, None]; dbg = db.get("ci_game") or [None, None]
            dld = dl.get("ci_date") or [None, None]; dlg = dl.get("ci_game") or [None, None]
            cal_reps.append({
                "panel": panel,
                "brier_est": db.get("estimate"), "brier_ci_date_upper": dbd[1], "brier_ci_game_upper": dbg[1],
                "logloss_est": dl.get("estimate"), "logloss_ci_date_upper": dld[1], "logloss_ci_game_upper": dlg[1],
                "min_q_bh_cal": s.get("cal_vs_market_min_q_bh"),
                "min_q_holm_cal": s.get("cal_vs_market_min_q_holm"),
                "significant_both": bool(db.get("estimate", 1) < 0 and dl.get("estimate", 1) < 0
                                          and all(x is not None and x < 0 for x in [dbd[1], dbg[1], dld[1], dlg[1]])
                                          and (s.get("cal_vs_market_min_q_bh") is not None and s.get("cal_vs_market_min_q_bh") <= 0.05)),
            })
    cal_rep = (len(cal_reps) == 2 and all(x["significant_both"] for x in cal_reps))
    if any_all_pass:
        verdict = "INCONCLUSIVE"  # B1 close unavailable -> EDGE cannot be fully certified
        reason = "all available EDGE checks pass but B1_market_close is unavailable in local panels"
    elif cal_rep:
        verdict = "DEPLOYABLE FIX"
        reason = "replicated calibration improvement vs mid without ROI proof"
    else:
        verdict = "NO EDGE"
        reason = "fee-adjusted ROI/CI and/or calibration-vs-mid gate fails"
    all_results["gate_cells"] = gate_cells
    all_results["calibration_replication"] = cal_reps
    all_results["verdict"] = verdict
    all_results["verdict_reason"] = reason
    all_results["b1_market_close_available"] = False
    all_results["summaries"] = summaries
    all_results["ledger"] = ledger
    all_results["elapsed_s"] = round(time.time() - t_start, 1)
    # save
    out_file = out / "fbq1004_run_results.json"
    out_file.write_text(json.dumps(jclean(all_results), indent=1) + "\n")
    # preds CSV only if EDGE or DEPLOYABLE FIX (per brief), else omit to keep disk small
    preds_csv_kept = False
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        rows = []
        # primary 2026-27 F3 transfer predictions for asymPos
        for sport in ["NBA", "NCAAB", "NHL"]:
            md = f3_preds_by_sport_model.get((sport, "asymPos"))
            if md is None:
                continue
            d = md["df"]
            for p, pm, a, y, ed, gid in zip(md["p"], md["p_market"], d["ask"], d["y"], d["et_date"], d["game_id"]):
                rows.append({"study": "FBQ-1004", "panel": f"F3_TRANSFER_{sport}", "fold": "2026-27_all_dates",
                             "p_model": float(p), "p_market": float(pm), "ask": float(a),
                             "outcome": int(y), "et_date": str(ed), "game_id": str(gid)})
        pd.DataFrame(rows).to_csv(PREDS_PATH, index=False)
        preds_csv_kept = True
    all_results["preds_csv_kept"] = preds_csv_kept
    # rewrite with preds flag
    out_file.write_text(json.dumps(jclean(all_results), indent=1) + "\n")
    print(json.dumps(jclean({
        "verdict": verdict, "reason": reason, "n_summaries": len(summaries),
        "ledger_n": len(ledger), "elapsed_s": all_results["elapsed_s"],
        "out_file": str(out_file), "preds_csv_kept": preds_csv_kept,
    }), indent=1))


# --------------------------------------------------------------------------- finalize
def fmt(x, nd=4, pct=False, sign=False):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    if pct:
        v = float(x) * 100.0
        return (f"{v:+.{nd}f}%" if sign else f"{v:.{nd}f}%")
    return (f"{float(x):+.{nd}f}" if sign else f"{float(x):.{nd}f}")


def fci(c, nd=4, pct=False, sign=False):
    if not c or c[0] is None or c[1] is None:
        return "NA"
    return f"[{fmt(c[0], nd, pct, sign)}, {fmt(c[1], nd, pct, sign)}]"


def do_finalize(run_path=None):
    rp = Path(run_path) if run_path else RUN_RESULTS_PATH
    res = json.loads(rp.read_text())
    prep_meta = json.loads((WORK / "prep_meta.json").read_text()) if (WORK / "prep_meta.json").exists() else {}
    summaries = res["summaries"]
    ledger = res["ledger"]
    res["gate_cells"] = recompute_gate_checks(summaries, ledger, res.get("gate_cells") or {})

    def get_summary(panel, fold, model):
        for s in summaries:
            if s.get("panel") == panel and s.get("fold") == fold and s.get("model") == model:
                return s
        return None

    def table_rows_for(panel, fold, models):
        rows = []
        for mn in models:
            s = get_summary(panel, fold, mn)
            if s is None:
                continue
            sel = s.get("selection", {})
            rows.append({
                "model": mn, "n": s["n"], "dates": s["dates"], "games": s["games"],
                "hit": s["hit"], "brier": s["brier_model"], "logloss": s["logloss_model"],
                "brier_mkt": s["brier_market"], "logloss_mkt": s["logloss_market"],
                "brier_ask": s["brier_ask"], "logloss_ask": s["logloss_ask"],
                "dBrier_mkt": s["d_brier_vs_market"]["estimate"],
                "dBrier_mkt_ci_d": s["d_brier_vs_market"]["ci_date"],
                "dBrier_mkt_ci_g": s["d_brier_vs_market"]["ci_game"],
                "dLogloss_mkt": s["d_logloss_vs_market"]["estimate"],
                "dLogloss_mkt_ci_d": s["d_logloss_vs_market"]["ci_date"],
                "dLogloss_mkt_ci_g": s["d_logloss_vs_market"]["ci_game"],
                "roi_selected": sel.get("roi"), "n_sel": sel.get("n_selected"),
                "dates_sel": sel.get("dates_selected"),
                "ci_roi_date": sel.get("ci_roi_date"), "ci_roi_game": sel.get("ci_roi_game"),
                "placebo_roi": sel.get("placebo_roi"),
                "diff_placebo": sel.get("diff_roi_placebo"),
                "diff_placebo_ci_d": sel.get("ci_roi_placebo_date"),
                "min_q_bh_cal": s.get("cal_vs_market_min_q_bh"),
                "min_q_holm_cal": s.get("cal_vs_market_min_q_holm"),
                "min_q_bh_roi": s.get("roi_min_q_bh"),
                "min_q_holm_roi": s.get("roi_min_q_holm"),
            })
        return rows

    # Build metrics JSON
    metrics = {
        "study_id": "FBQ-1004",
        "title": "Residual-over-market-logit network with a penalty for large disagreements",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "verdict": res["verdict"],
        "verdict_reason": res["verdict_reason"],
        "strongest_counterargument": prereg_content()["strongest_counterargument_first"],
        "confidence": ("moderate-high for NO EDGE on the evaluated panels; B1_market_close is unavailable locally "
                       "so EDGE could not be fully certified even if all available checks had passed."),
        "n": {
            "primary_f3_transfer_rows": get_summary("F3_TRANSFER_POOLED", "2026-27_all_dates", "asymPos")["n"]
            if get_summary("F3_TRANSFER_POOLED", "2026-27_all_dates", "asymPos") else None,
            "primary_kalshi_transfer_rows": get_summary("KALSHI_TRANSFER_POOLED", "2026-27_all_dates", "asymPos")["n"]
            if get_summary("KALSHI_TRANSFER_POOLED", "2026-27_all_dates", "asymPos") else None,
            "ledger_cells": res["ledger_n"],
        },
        "primary_metrics": {
            "F3_TRANSFER_POOLED_asymPos": get_summary("F3_TRANSFER_POOLED", "2026-27_all_dates", "asymPos"),
            "KALSHI_TRANSFER_POOLED_asymPos": get_summary("KALSHI_TRANSFER_POOLED", "2026-27_all_dates", "asymPos"),
            "F3_TRANSFER_NBA_asymPos": get_summary("F3_TRANSFER_NBA", "2026-27_all_dates", "asymPos"),
            "F3_TRANSFER_NCAAB_asymPos": get_summary("F3_TRANSFER_NCAAB", "2026-27_all_dates", "asymPos"),
            "F3_TRANSFER_NHL_asymPos": get_summary("F3_TRANSFER_NHL", "2026-27_all_dates", "asymPos"),
        },
        "gate_cells": res["gate_cells"],
        "calibration_replication": res["calibration_replication"],
        "b1_market_close_available": res["b1_market_close_available"],
        "ledger_summary": res["ledger_summary"],
        "prep_meta": prep_meta,
        "preregistration": prereg_content(),
        "summaries": summaries,
        "feature_discovery": res.get("feature_discovery", []),
        "h3_rank_stability": res.get("h3_rank_stability", {}),
        "hist_fold_point": res.get("hist_fold_point", []),
        "preds_csv_kept": res.get("preds_csv_kept", False),
        "artifacts": {
            "script": "research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty.py",
            "preregistration": "research/freebuff_runs/fbq1004_preregistration.json",
            "metrics_json": "research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty.json",
            "report": "research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty.md",
            "preds_csv": "research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty_preds.csv"
            if res.get("preds_csv_kept") else None,
        },
        "ledger": ledger,
    }
    METRICS_PATH.write_text(json.dumps(jclean(metrics), indent=1) + "\n")

    # Build Markdown report
    A = []
    A.append("# FBQ-1004: Residual-over-market-logit network with a penalty for large disagreements")
    A.append("")
    A.append(f"Generated: {metrics['generated_utc']}. Research only; no bets, no trading APIs, no live changes, no SQLite writes.")
    A.append("")
    A.append("## Verdict and strongest counterargument")
    A.append("")
    A.append(f"- **Verdict: {res['verdict']}** (EDGE=False, DEPLOYABLE_FIX={res['verdict'] == 'DEPLOYABLE FIX'}). Confidence: moderate-high for NO EDGE on the evaluated panels; B1_market_close is unavailable locally, so EDGE could not be fully certified even if every available check passed.")
    A.append(f"- **Strongest counterargument first:** {prereg_content()['strongest_counterargument_first']}")
    A.append(f"- **Decision rule result:** {res['verdict_reason']}.")
    A.append(f"- **Global multiplicity ledger:** {res['ledger_summary']['n_cells']} cells; BH q<=0.05: {res['ledger_summary']['bh_le_0.05']}; Holm<=0.05: {res['ledger_summary']['holm_le_0.05']}; min BH q={fmt(res['ledger_summary']['min_bh'], 4)}; min Holm={fmt(res['ledger_summary']['min_holm'], 4)}.")
    A.append("- **EDGE gate status:** B1_market_close is unavailable in the local panels (parent FBQ-977/FBQ-984 audit); Kalshi mid is available on F3 and on kalshi_legs_85_95 via (bid+ask)/2. No EDGE claim is made.")
    A.append("")

    # Data/coverage
    hm = prep_meta.get("hist", {}); fm = prep_meta.get("f3", {}); km = prep_meta.get("kalshi", {}); rm = prep_meta.get("real", {})
    A.append("## Data, coverage and guardrails")
    A.append("")
    A.append(f"- **Historical real-vig panel** (`research/gb200_zero_miss/inputs/fs_parlay_legs.parquet`): {hm.get('rows')} rows, seasons {hm.get('seasons')}, {hm.get('et_dates')} ET dates, {hm.get('games')} games; `translated_main_fair` used=0; real-vig sources only ({hm.get('price_sources')}); filter ask>fair and abs(ask-fair)<=0.05; ask>fair share={hm.get('ask_gt_fair_share')}. By sport|season: {hm.get('by_sport_season')}.")
    A.append(f"- **F3 Dec-2026 panel** (raw `quote_time_log/log/*.parquet` joined to `forward_tracker/results.jsonl`): raw rows={fm.get('raw_rows')}, raw dates={fm.get('raw_dates')}, raw tickers={fm.get('raw_tickers')}; analysis rows={fm.get('analysis_rows')}, dates={fm.get('analysis_dates')}, tickers={fm.get('analysis_tickers')}, games={fm.get('analysis_games')}, date range {fm.get('date_min')}..{fm.get('date_max')}; sports={fm.get('sports')}; coverage gate (15+ dates, 23k+ legs)={fm.get('coverage_gate_15dates_23klegs')}; ET dates via America/New_York (CoS-064 G2); spread max={fm.get('spread_max')}.")
    A.append(f"- **Kalshi high-ask panel** (`kalshi_legs_85_95.csv.gz`): raw rows={km.get('raw_rows')}; analysis rows={km.get('analysis_rows')}; by period|sport={km.get('by_period_sport')}; bid/ask spread filter 0<spread<=0.05; excludes 2026-11-28/29; Kalshi mid=(bid+ask)/2.")
    A.append(f"- **Real selected-leg panel** (`real_distinct_legs.parquet`, non-holdout only): total rows={rm.get('raw_rows_total')}, holdout rows excluded={rm.get('holdout_rows_excluded')} (never touched), non-holdout={rm.get('non_holdout_rows')}, analysis rows={rm.get('analysis_rows')}, pregame rows={rm.get('pregame_rows')}, live rows={rm.get('live_rows')}; ET dates from start UTC converted to America/New_York; price is recorded side ask; spread not recorded (limitation).")
    A.append(f"- **PBP feature coverage:** matched F3 NBA rows={fm.get('pbp_matched_f3_rows')} on dates {fm.get('pbp_matched_dates')}; local PBP NBA box covers only 2026-12-20..26, so NBA PBP walk-forward tests have 4 usable dates.")
    A.append(f"- **Odds microstructure coverage:** prop_lines features matched rows={hm.get('odds_feature_match_rows')}.")
    A.append("- **Guardrails:** zero synthetic `translated_main_fair` rows used; exact ceil taker fee = ceil(0.07*p*(1-p)*100)/100; DNP/void excluded; spread<=0.05 enforced where spread exists; ET slate dates only; no Nov 28-29 fitting; no maker-ROI claim; no SGP product ROI claim; read-only SQLite not opened in this run (only derived parquet/CSV/JSONL); no live processes/recorders/:8787/forever2.sh touched; no git commit/push.")
    A.append("")

    # Method
    A.append("## Method")
    A.append("")
    A.append("- **Preregistration:** `research/freebuff_runs/fbq1004_preregistration.json` written before scoring. Primary model: per-sport residual MLP over the market logit (`logit(p)=logit(market)+r`, output layer initialized at zero so initial residual is exactly 0; bounded `r=1.5*tanh(raw/1.5)`; hidden=8 tanh; L-BFGS-B maxiter=160). H1 compares `symL2` (0.05*r^2), `asymPos` (0.10*relu(r)^2 + 0.01*relu(-r)^2) and `sparseGate` (soft gate + L1 gate penalty; inference gate<0.5 gives exact r=0 market fallback).")
    A.append("- **Fixed split:** historical rich/common F1 (train 2023-24 -> test 2024-25; NBA/NFL/NHL) and F2 (train through 2024-25 -> test 2025-26; all four sports; NCAAB F1 unavailable). 2026-27 frozen transfer: per-sport historical training -> F3 Dec-2026 and kalshi_legs_85_95 2026-27. F3 Design B expanding folds as secondary. Real selected-leg diagnostic uses non-holdout expanding ET-date folds inside 2026-27.")
    A.append("- **Selection and ROI:** select legs with `p_model - (ask + exact fee) > 0`; profit per contract `y - ask - fee`; ROI = sum(profit)/sum(ask+fee); ET-date- and game-clustered 95% bootstrap CIs (B=1000); price+date(+sport/market)-matched placebo from unselected pool without replacement.")
    A.append("- **H2 distillation:** `gbdtDistill` adds a logit-gap feature from an earlier HistGradientBoostingClassifier trained only on chronological out-of-fold earlier dates (first block gap=0), never on the test period.")
    A.append("- **H3:** 5-seed asymPos ensemble; rank stability (pairwise Spearman residual rank, top-100 overlap, selected-set Jaccard) and abstention when selection agreement < 0.8.")
    A.append("- **Feature discovery:** 10 preregistered candidates (6 PBP NBA prior team features + 4 odds microstructure features) tested add-one in strict WF OOS; every candidate cell included in global BH/Holm.")
    A.append("- **Multiple testing:** global BH and Holm across all ledger cells including all model/fold/metric cells and all feature candidates.")
    A.append("")

    # Primary results F3 transfer
    A.append("## Primary 2026-27 test: frozen historical -> F3 Dec-2026 Kalshi panel")
    A.append("")
    A.append("### Pooled across NBA/NCAAB/NHL (per-sport models)")
    A.append("")
    A.append("| model | n | dates | Brier | log-loss | dBrier vs mid [date CI] | dLog-loss vs mid [date CI] | sel n | sel dates | ROI | ROI CI date | ROI CI game | placebo ROI | diff placebo [date CI] |")
    A.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|---:|---|")
    for r in table_rows_for("F3_TRANSFER_POOLED", "2026-27_all_dates", ["symL2", "asymPos", "sparseGate", "gbdtDistill", "ensemble_asymPos", "ensemble_abstain_0.8"]):
        A.append(f"| {r['model']} | {r['n']} | {r['dates']} | {fmt(r['brier'])} | {fmt(r['logloss'])} | {fmt(r['dBrier_mkt'],4,False,True)} {fci(r['dBrier_mkt_ci_d'],4,False,True)} | {fmt(r['dLogloss_mkt'],4,False,True)} {fci(r['dLogloss_mkt_ci_d'],4,False,True)} | {r['n_sel']} | {r['dates_sel']} | {fmt(r['roi_selected'],4,True,True)} | {fci(r['ci_roi_date'],4,True,True)} | {fci(r['ci_roi_game'],4,True,True)} | {fmt(r['placebo_roi'],4,True,True)} | {fmt(r['diff_placebo'],4,True,True)} {fci(r['diff_placebo_ci_d'],4,True,True)} |")
    A.append("")
    A.append("### Per sport (asymPos primary variant)")
    A.append("")
    A.append("| sport | n | dates | Brier | log-loss | dBrier vs mid [date CI] | dLog-loss vs mid [date CI] | sel n | sel dates | ROI | ROI CI date | ROI CI game |")
    A.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|")
    for sp in ["NBA", "NCAAB", "NHL"]:
        for r in table_rows_for(f"F3_TRANSFER_{sp}", "2026-27_all_dates", ["asymPos"]):
            A.append(f"| {sp} | {r['n']} | {r['dates']} | {fmt(r['brier'])} | {fmt(r['logloss'])} | {fmt(r['dBrier_mkt'],4,False,True)} {fci(r['dBrier_mkt_ci_d'],4,False,True)} | {fmt(r['dLogloss_mkt'],4,False,True)} {fci(r['dLogloss_mkt_ci_d'],4,False,True)} | {r['n_sel']} | {r['dates_sel']} | {fmt(r['roi_selected'],4,True,True)} | {fci(r['ci_roi_date'],4,True,True)} | {fci(r['ci_roi_game'],4,True,True)} |")
    A.append("")

    A.append("## 2026-27 high-ask Kalshi panel: frozen historical -> kalshi_legs_85_95 2026-27")
    A.append("")
    A.append("| model/panel | n | dates | Brier | log-loss | dBrier vs mid [date CI] | dLog-loss vs mid [date CI] | sel n | sel dates | ROI | ROI CI date | ROI CI game | placebo ROI |")
    A.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|---:|")
    for panel, fold, label in [("KALSHI_TRANSFER_POOLED", "2026-27_all_dates", "POOLED")] + \
                               [(f"KALSHI_TRANSFER_{sp}", "2026-27_all_dates", sp) for sp in ["NBA", "NCAAB", "NFL", "NHL"]]:
        for r in table_rows_for(panel, fold, ["asymPos", "symL2", "sparseGate", "gbdtDistill"] if label == "POOLED" else ["asymPos"]):
            A.append(f"| {label}:{r['model']} | {r['n']} | {r['dates']} | {fmt(r['brier'])} | {fmt(r['logloss'])} | {fmt(r['dBrier_mkt'],4,False,True)} {fci(r['dBrier_mkt_ci_d'],4,False,True)} | {fmt(r['dLogloss_mkt'],4,False,True)} {fci(r['dLogloss_mkt_ci_d'],4,False,True)} | {r['n_sel']} | {r['dates_sel']} | {fmt(r['roi_selected'],4,True,True)} | {fci(r['ci_roi_date'],4,True,True)} | {fci(r['ci_roi_game'],4,True,True)} | {fmt(r['placebo_roi'],4,True,True)} |")
    A.append("")

    A.append("## Historical multi-season walk-forward (real-vig, per sport)")
    A.append("")
    A.append("### Pooled OOS across folds, rich features (per sport)")
    A.append("")
    A.append("| sport | model | n | dates | Brier | log-loss | dBrier vs fair [date CI] | dLog-loss vs fair [date CI] | sel n | sel dates | ROI | ROI CI date |")
    A.append("|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|")
    for sp in ["NBA", "NCAAB", "NFL", "NHL"]:
        for r in table_rows_for(f"HIST_RICH_{sp}", "POOLED", ["symL2", "asymPos", "sparseGate"]):
            A.append(f"| {sp} | {r['model']} | {r['n']} | {r['dates']} | {fmt(r['brier'])} | {fmt(r['logloss'])} | {fmt(r['dBrier_mkt'],4,False,True)} {fci(r['dBrier_mkt_ci_d'],4,False,True)} | {fmt(r['dLogloss_mkt'],4,False,True)} {fci(r['dLogloss_mkt_ci_d'],4,False,True)} | {r['n_sel']} | {r['dates_sel']} | {fmt(r['roi_selected'],4,True,True)} | {fci(r['ci_roi_date'],4,True,True)} |")
    A.append("")
    A.append("### Combined common features + H2 gbdtDistill (per sport)")
    A.append("")
    A.append("| sport | model | n | dates | Brier | log-loss | dBrier vs fair [date CI] | dLog-loss vs fair [date CI] | sel n | ROI | ROI CI date |")
    A.append("|---|---|---:|---:|---:|---:|---|---|---:|---:|---|")
    for sp in ["NBA", "NCAAB", "NFL", "NHL"]:
        for r in table_rows_for(f"HIST_COMMON_{sp}", "POOLED", ["symL2", "asymPos", "sparseGate", "gbdtDistill"]):
            A.append(f"| {sp} | {r['model']} | {r['n']} | {r['dates']} | {fmt(r['brier'])} | {fmt(r['logloss'])} | {fmt(r['dBrier_mkt'],4,False,True)} {fci(r['dBrier_mkt_ci_d'],4,False,True)} | {fmt(r['dLogloss_mkt'],4,False,True)} {fci(r['dLogloss_mkt_ci_d'],4,False,True)} | {r['n_sel']} | {fmt(r['roi_selected'],4,True,True)} | {fci(r['ci_roi_date'],4,True,True)} |")
    A.append("")
    A.append("Fold-level point direction (asymPos, rich features):")
    A.append("")
    A.append("| sport | fold | n | Brier | log-loss |")
    A.append("|---|---|---:|---:|---:|")
    for x in res.get("hist_fold_point", []):
        if x["model"] == "asymPos" and x["panel"].startswith("HIST_RICH"):
            A.append(f"| {x['sport']} | {x['fold']} | {x['n']} | {fmt(x['brier'])} | {fmt(x['logloss'])} |")
    A.append("")

    A.append("## H1 variant comparison (pooled 2026-27 transfer, dBrier / dLogloss vs mid)")
    A.append("")
    A.append("| panel | symL2 | asymPos | sparseGate | gbdtDistill |")
    A.append("|---|---:|---:|---:|---:|")
    for panel in ["F3_TRANSFER_POOLED", "KALSHI_TRANSFER_POOLED"]:
        vals = []
        for mn in ["symL2", "asymPos", "sparseGate", "gbdtDistill"]:
            s = get_summary(panel, "2026-27_all_dates", mn)
            if s:
                vals.append(f"{fmt(s['d_brier_vs_market']['estimate'],4,False,True)} / {fmt(s['d_logloss_vs_market']['estimate'],4,False,True)}")
            else:
                vals.append("NA")
        A.append(f"| {panel} | " + " | ".join(vals) + " |")
    A.append("")

    A.append("## H2: OOF GBDT distillation")
    A.append("")
    A.append("- `gbdtDistill` adds only chronological out-of-fold GBDT logit-gap features (earlier dates only; first block gap=0). See the common-feature historical and 2026-27 transfer tables above for its OOS Brier/log-loss and ROI. Its calibration deltas are included in the global BH/Holm ledger.")
    A.append("")

    A.append("## H3: rank stability and abstention")
    A.append("")
    A.append("| panel | Jaccard selected mean | top-100 overlap mean | Spearman residual seed0/1 | sel ensemble mean | sel abstain 0.8 |")
    A.append("|---|---:|---:|---:|---:|---:|")
    for k, v in (res.get("h3_rank_stability") or {}).items():
        A.append(f"| {k} | {fmt(v.get('jaccard_selected_mean'))} | {fmt(v.get('top100_overlap_mean'))} | {fmt(v.get('spearman_residual_seed0_seed1'))} | {v.get('n_selected_ensemble_mean')} | {v.get('n_selected_abstain_0.8')} |")
    A.append("")
    A.append("Abstention cells (`ensemble_abstain_0.8`) are evaluated in the per-sport transfer cells and included in the global ledger; they reduce selection to legs with >=80% ensemble agreement.")
    A.append("")

    A.append("## F3 Design B secondary execution check (expanding Dec-2026 folds, F3 features)")
    A.append("")
    A.append("| model | n | dates | Brier | log-loss | dBrier vs mid [date CI] | dLog-loss vs mid [date CI] | sel n | sel dates | ROI | ROI CI date |")
    A.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|")
    for r in table_rows_for("F3_DESIGNB_POOLED", "POOLED", ["symL2", "asymPos", "sparseGate"]):
        A.append(f"| {r['model']} | {r['n']} | {r['dates']} | {fmt(r['brier'])} | {fmt(r['logloss'])} | {fmt(r['dBrier_mkt'],4,False,True)} {fci(r['dBrier_mkt_ci_d'],4,False,True)} | {fmt(r['dLogloss_mkt'],4,False,True)} {fci(r['dLogloss_mkt_ci_d'],4,False,True)} | {r['n_sel']} | {r['dates_sel']} | {fmt(r['roi_selected'],4,True,True)} | {fci(r['ci_roi_date'],4,True,True)} |")
    A.append("")

    A.append("## Real selected-leg diagnostic (non-holdout, pregame only)")
    A.append("")
    A.append("| sport/panel | n | dates | Brier vs ask-proxy | log-loss | dBrier vs ask-proxy [date CI] | sel n | sel dates | ROI | ROI CI date |")
    A.append("|---|---:|---:|---:|---:|---|---:|---:|---:|---|")
    for panel in ["REAL_DIAG_POOLED"] + [f"REAL_DIAG_{sp}" for sp in ["nba", "nhl", "nfl", "cbb"]]:
        for r in table_rows_for(panel, "POOLED", ["asymPos"]) or []:
            A.append(f"| {panel} | {r['n']} | {r['dates']} | {fmt(r['brier'])} | {fmt(r['logloss'])} | {fmt(r['dBrier_mkt'],4,False,True)} {fci(r['dBrier_mkt_ci_d'],4,False,True)} | {r['n_sel']} | {r['dates_sel']} | {fmt(r['roi_selected'],4,True,True)} | {fci(r['ci_roi_date'],4,True,True)} |")
    A.append("")
    A.append("Note: real selected legs have no recorded bid/spread/mid; price is the recorded side ask used as the market proxy. Spread<=0.05 cannot be verified there, so this panel is diagnostic only and cannot certify EDGE. NFL was not evaluated: only 185 pregame non-live rows over 6 ET dates, too few for the 3 expanding folds (min 120 training rows).")
    A.append("")

    A.append("## Mandatory autonomous feature discovery")
    A.append("")
    A.append("All ten candidates were invented from verified local PBP (`nba_player_box`, `nba_games`, prior-only) and the verified feature_mart copy of read-only `odds_hist.db` prop_lines; each was walk-forward tested add-one on top of the base asymPos residual network and every cell is in the global BH/Holm ledger.")
    A.append("")
    A.append("| candidate | source | panel | n | dates | dBrier | p (date) | dLogloss | p (date) | BH q | Holm |")
    A.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    by_cand = defaultdict(dict)
    for c in res.get("feature_discovery", []):
        by_cand[c.get("candidate")][c.get("metric")] = c
    for cand, vals in by_cand.items():
        b = vals.get("brier", {}); l = vals.get("logloss", {})
        A.append(f"| {cand} | {b.get('source') or l.get('source')} | {b.get('panel') or l.get('panel')} | {b.get('n')} | {b.get('n_dates')} | {fmt(b.get('estimate'),5,False,True)} | {fmt(b.get('p_value'))} | {fmt(l.get('estimate'),5,False,True)} | {fmt(l.get('p_value'))} | {fmt(min([x for x in [b.get('q_bh'), l.get('q_bh')] if x is not None], default=None))} | {fmt(min([x for x in [b.get('q_holm'), l.get('q_holm')] if x is not None], default=None))} |")
    A.append("")

    # Positive point-estimate ROI cells (n>=50, dates>=15)
    pos_rows = []
    for s in summaries:
        sel = s.get("selection", {})
        if sel.get("roi") is not None and sel.get("roi", 0) > 0 and sel.get("n_selected", 0) >= 50 and sel.get("dates_selected", 0) >= 15:
            pos_rows.append(s)
    A.append("## Positive point-estimate ROI cells (n>=50, >=15 ET dates)")
    A.append("")
    if pos_rows:
        A.append("| panel | fold | model | sel n | sel dates | ROI | ROI CI date | ROI CI game | placebo diff | dBrier vs mkt | dLogloss vs mkt | cal BH/Holm | ROI BH/Holm |")
        A.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---|")
        for s in pos_rows:
            sel = s["selection"]
            db = s["d_brier_vs_market"]; dl = s["d_logloss_vs_market"]
            A.append(f"| {s['panel']} | {s['fold']} | {s['model']} | {sel['n_selected']} | {sel['dates_selected']} | {fmt(sel['roi'],4,True,True)} | {fci(sel['ci_roi_date'],4,True,True)} | {fci(sel['ci_roi_game'],4,True,True)} | {fmt(sel['diff_roi_placebo'],4,True,True)} | {fmt(db['estimate'],4,False,True)} | {fmt(dl['estimate'],4,False,True)} | {fmt(s.get('cal_vs_market_min_q_bh'))} / {fmt(s.get('cal_vs_market_min_q_holm'))} | {fmt(s.get('roi_min_q_bh'))} / {fmt(s.get('roi_min_q_holm'))} |")
        A.append("")
        A.append("These positive point estimates do not satisfy the full gate: historical rich NCAAB/NFL fail global Holm correction (all cells), have no Kalshi mid or B1_market_close, and NCAAB has only one full-season fold; Kalshi NFL fails both clustered ROI CI lower bounds, BH/Holm, calibration-vs-mid significance, and B1_market_close. They are reported as diagnostics, not EDGE.")
    else:
        A.append("No cell with n>=50 and >=15 ET dates had positive fee-adjusted ROI.")
    A.append("")

    A.append("## H3 ensemble and abstention results (per-sport transfer cells)")
    A.append("")
    A.append("| panel | model | n | sel n | sel dates | ROI | ROI CI date | dBrier vs mkt | dLogloss vs mkt |")
    A.append("|---|---|---:|---:|---:|---:|---|---:|---:|")
    for s in summaries:
        if s.get("model") in ("ensemble_asymPos", "ensemble_abstain_0.8") and str(s.get("panel")).startswith(("F3_TRANSFER_", "KALSHI_TRANSFER_")):
            sel = s.get("selection", {})
            A.append(f"| {s['panel']} | {s['model']} | {s['n']} | {sel.get('n_selected')} | {sel.get('dates_selected')} | {fmt(sel.get('roi'),4,True,True)} | {fci(sel.get('ci_roi_date'),4,True,True)} | {fmt(s['d_brier_vs_market']['estimate'],4,False,True)} | {fmt(s['d_logloss_vs_market']['estimate'],4,False,True)} |")
    A.append("")

    A.append("## Pass/fail gate and decision")
    A.append("")
    prim_gate = (res.get("gate_cells") or {}).get("F3_TRANSFER_POOLED_asymPos", {})
    failed_checks = [k for k, v in (prim_gate.get("checks") or {}).items() if v is False]
    A.append(f"- **Verdict:** **{res['verdict']}**. EDGE requires positive fee-adjusted ROI, both date- and game-clustered 95% ROI CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 over >=15 ET dates, consistent fold direction, beats both B1_market_close and Kalshi mid on Brier and log-loss, and a price-matched placebo. B1_market_close is unavailable in the local panels, so EDGE cannot be certified even if all available checks pass. Primary F3 pooled asymPos failed checks: {failed_checks if failed_checks else 'none (see gate table)'}.")
    A.append("")
    A.append("| gate cell | ROI | ROI CI date | ROI CI game | n sel | dates sel | dBrier vs mid | dLogloss vs mid | available checks all pass | B1 unavailable |")
    A.append("|---|---:|---|---|---:|---:|---:|---:|---|---|")
    for k, g in (res.get("gate_cells") or {}).items():
        if not g.get("available"):
            continue
        A.append(f"| {k} | {fmt(g.get('roi'),4,True,True)} | {fci(g.get('ci_roi_date'),4,True,True)} | {fci(g.get('ci_roi_game'),4,True,True)} | {g.get('n_selected')} | {g.get('dates_selected')} | {fmt(g.get('d_brier_vs_market',{}).get('estimate'),4,False,True)} | {fmt(g.get('d_logloss_vs_market',{}).get('estimate'),4,False,True)} | {g.get('all_available_checks_pass')} | {g.get('b1_unavailable')} |")
    A.append("")
    A.append("### Why no edge / next branches")
    A.append("")
    why_bits = []
    for key, g in (res.get("gate_cells") or {}).items():
        if not g.get("available"):
            continue
        failed = [k for k, v in (g.get("checks") or {}).items() if v is False]
        if failed:
            why_bits.append(f"{key}: failed {', '.join(failed)}")
    A.append("- **Why:** " + ("; ".join(why_bits[:6]) if why_bits else "no available gate cell passed all applicable checks") + ". On the primary 2026-27 transfer panels the exact-market mid has lower Brier and log-loss than the residual networks; historical rich NCAAB/NFL show a calibration gain but fail global Holm correction and have no Kalshi mid or B1_market_close. Exact taker fees plus spread consume the small transferable calibration gain.")
    A.append("- **Next branches (2):** (1) add a real B1 multi-book close feed and recorded bid/spread on selected real legs so the EDGE gate can be certified without proxy gaps; (2) test the asymmetric residual penalty on a broader, less selection-biased multi-season real-ask Kalshi panel with a joint price/uncertainty model, and require a pre-registered calibration gain before selection.")
    A.append("")

    A.append("## Artifacts")
    A.append("")
    A.append("- Script: `research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty.py` (prereg/prep/run/finalize modes)")
    A.append("- Preregistration: `research/freebuff_runs/fbq1004_preregistration.json`")
    A.append("- Metrics JSON: `research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty.json`")
    A.append(f"- OOS predictions CSV: {'kept (EDGE/DEPLOYABLE)' if res.get('preds_csv_kept') else 'not written/deleted per disk hygiene (NOT EDGE and NOT DEPLOYABLE FIX)'}")
    A.append("")
    A.append("## Verified summary (5 lines, for findings owner)")
    A.append("")
    prim = get_summary("F3_TRANSFER_POOLED", "2026-27_all_dates", "asymPos")
    prim_k = get_summary("KALSHI_TRANSFER_POOLED", "2026-27_all_dates", "asymPos")
    A.append(f"1. OOS metric (F3 transfer pooled asymPos): dBrier vs Kalshi mid={fmt(prim['d_brier_vs_market']['estimate'],4,False,True)} {fci(prim['d_brier_vs_market']['ci_date'],4,False,True)}; dLogloss={fmt(prim['d_logloss_vs_market']['estimate'],4,False,True)} {fci(prim['d_logloss_vs_market']['ci_date'],4,False,True)}." if prim else "1. OOS metric: unavailable.")
    A.append(f"2. Primary ROI (F3 transfer pooled asymPos, edge>0 at real ask+fee): ROI={fmt(prim['selection']['roi'],4,True,True)}; n={prim['selection']['n_selected']}; dates={prim['selection']['dates_selected']}." if prim else "2. Primary ROI: unavailable.")
    A.append(f"3. Kalshi 85-95 2026-27 transfer pooled asymPos: ROI={fmt(prim_k['selection']['roi'],4,True,True)}; n={prim_k['selection']['n_selected']}; dates={prim_k['selection']['dates_selected']}; dBrier vs mid={fmt(prim_k['d_brier_vs_market']['estimate'],4,False,True)}." if prim_k else "3. Kalshi 85-95 transfer: unavailable.")
    A.append(f"4. Verdict: {res['verdict']}; global ledger cells={res['ledger_summary']['n_cells']}, BH<=0.05={res['ledger_summary']['bh_le_0.05']}, Holm<=0.05={res['ledger_summary']['holm_le_0.05']}; B1_market_close unavailable.")
    A.append("5. Artifacts: research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty.{md,json,py}; preregistration research/freebuff_runs/fbq1004_preregistration.json; preds CSV kept only if EDGE/DEPLOYABLE.")
    REPORT_PATH.write_text("\n".join(A) + "\n")
    print("wrote", METRICS_PATH, REPORT_PATH)


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prereg", action="store_true")
    ap.add_argument("--prep", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--finalize", action="store_true")
    ap.add_argument("--inputs", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--results", default=None)
    args = ap.parse_args()
    if args.prereg:
        do_prereg()
    if args.prep:
        do_prep()
    if args.run:
        ind = args.inputs or os.environ.get("AGENT37_INPUT_DIR") or str(IN_DIR_DEFAULT)
        outd = args.out or os.environ.get("AGENT37_OUTPUT_DIR") or str(WORK)
        run_pipeline(ind, outd)
    if args.finalize:
        do_finalize(args.results)


if __name__ == "__main__":
    main()
