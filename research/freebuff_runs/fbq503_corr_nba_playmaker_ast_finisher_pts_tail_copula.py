#!/usr/bin/env python3
"""FBQ-503: NBA Playmaker-AST x Primary-Finisher-PTS/3PM Positive Tail Coupling
Across High-Pace vs Slow-Grind Regimes and Opponent Drop-Coverage.

Research only. Read-only derived inputs; odds_hist.db is opened with ?mode=ro;
maker fill simulation uses fbq404_work/shadow_sim.parquet via
maker_fill_simulator.py. No bets, no live APIs, no DB writes, no secrets, no
git push. All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  1. Zero translated_main_fair / synthetic fair==ask rows. Historical F1/F2
     market baseline uses real-vig consensus_main or odds_hist multi-book
     (>=2 books) devigged closing consensus. F3 uses real Kalshi asks
     (spread <= 0.05, exact ceil taker fee, DNP excluded).
  2. ET slate_date joins: game_start_utc -> America/New_York; box UTC -> ET;
     full 15+ ET-date Dec-2026 quote_time_log + results.jsonl coverage
     (23k+ legs); Nov 28-29 excluded.
  3. ANY maker ROI/EDGE claim uses maker_fill_simulator.py on
     fbq404_work/shadow_sim.parquet with strict min ask <= L at bid and bid+1c
     (fill-conditional adverse selection priced in).

Local compute: Python + NumPy + SciPy + DuckDB. Compact JSON/MD summary only.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, ndtr
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-503"
STEM = "fbq503_corr_nba_playmaker_ast_finisher_pts_tail_copula"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq503_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
ODDS_HIST = ROOT / "data/odds_hist.db"
COMBO_PATH = ROOT / "data/real_kalshi_combos.jsonl"
H29_JSON = HERE / "slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json"

SEED = 5032026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 30
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]

PROP_SERIES = ["KXNBAAST", "KXNBAPTS", "KXNBA3PT"]
SERIES_STAT = {"KXNBAAST": "ast", "KXNBAPTS": "pts", "KXNBA3PT": "tpm"}
STAT_SERIES = {v: k for k, v in SERIES_STAT.items()}
STATS = ["ast", "pts", "tpm"]

# Import reusable FBQ-491 helpers (definitions only; its main() is guarded).
sys.path.insert(0, str(HERE))
import fbq491_nba_hidden_lock_blitz_trap_short_roll_assists as F  # noqa: E402

F.WORK = WORK
F.BOX_CACHE = WORK / "box_all.pkl"
F.F3_CACHE = WORK / "f3_panel.pkl"
F.SEED = SEED
F.B_BOOT = B_BOOT
F.MIN_CELL_N = MIN_CELL_N
F.PROP_SERIES = PROP_SERIES
F.SHADOW_SIM = SHADOW_SIM
F.MAKER_SIM = str(MAKER_SIM)
F.MASTER = MASTER
TESTS = []
F.TESTS = TESTS

norm_name = F.norm_name
utc_to_et_date = F.utc_to_et_date
logit = F.logit
taker_fee = F.kalshi_fee


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    return F.sanitize(o)


def fmt(x, nd=4):
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return "-"


def pct(x, nd=2):
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{100.0 * v:+.{nd}f}%"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{100.0*ci[0]:+.1f}%, {100.0*ci[1]:+.1f}%]"


# ---------------------------------------------------------------------------
# LEARNED / ROLE FEATURE DEFINITIONS (t2735u creative candidates)
# ---------------------------------------------------------------------------
BASE_FEATS = list(F.FEAT_SETS["hist"])
MY_CREATIVE = [
    "is_pm", "is_fin_pts", "is_fin_tpm", "ast_role_gap", "pts_role_gap", "tpm_role_gap",
    "drop_cov_z", "pace_game_proxy", "drop_x_pace", "pm_x_drop", "finpts_x_drop",
    "fintpm_x_drop", "pm_x_pace", "fintpm_x_oppthree", "pm_x_oppast",
    "fin_pm_ratio", "team_ast_pts_cov10",
]
EXTRA_FEATS = ["team_pace_10", "opp_pace_10", "opp_allow_tpa_rate_10",
               "opp_allow_ast_per_fgm_10"]
ROLE_FEATS = list(dict.fromkeys(BASE_FEATS + EXTRA_FEATS + MY_CREATIVE))
FULL_FEATS = list(dict.fromkeys(
    BASE_FEATS + list(F.FEAT_SETS["blitz"]) + list(F.FEAT_SETS["pos"]) +
    list(F.FEAT_SETS["creative"]) + list(F.PBP_FEATS) + EXTRA_FEATS + MY_CREATIVE))
ALL_FEATS = FULL_FEATS
ROLE_FLAGS = ["is_pm", "is_fin_pts", "is_fin_tpm"]


def _feat_cols(df, feats):
    return [c for c in dict.fromkeys(feats) if c in df.columns]


# ---------------------------------------------------------------------------
# F3 real Kalshi panel + full coverage (ET slate_date, real bids/asks only)
# ---------------------------------------------------------------------------
def load_f3_raw(force=False):
    cache = WORK / "f3_legs.pkl"
    if cache.exists() and not force and os.environ.get("FBQ503_NO_CACHE") != "1":
        try:
            with open(cache, "rb") as fh:
                return pd.read_pickle(fh)
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (ET slate_date, nearest T-60) ...")
    gp = str(F.QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{gp}', union_by_name=True)
    """).df().iloc[0].to_dict()
    server_sql = ",".join("'" + s + "'" for s in PROP_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, game_id,
                   player, team, snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60), minutes_to_tip) rn
            FROM read_parquet('{gp}', union_by_name=True)
            WHERE series IN ({server_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(game_id) game_id, max(player) player,
               max(team) team, max(sd) sd, max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    res_map, n_res, res_dates = F.load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(glob.glob(gp)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        full_f3_coverage_gate=full_gate,
        note=("Full Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = "
              "game_start_utc -> America/New_York; Nov 28-29 excluded; real Kalshi bids/asks only."))
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()
    qdf = qdf[~qdf["sd"].str.slice(5, 10).isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["spread"] = qdf["sp_yes"]
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["N"] = np.where(qdf["line"].notna(), np.round(qdf["line"] + 0.5), np.nan)
    qdf = qdf[qdf["N"].notna()].copy()
    qdf["N"] = qdf["N"].astype(int)
    cov_by_series = {}
    for s in PROP_SERIES:
        z = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                games=int(z["gid"].nunique()), et_dates=int(z["sd"].nunique()),
                                date_min=str(z["sd"].min()) if len(z) else None,
                                date_max=str(z["sd"].max()) if len(z) else None)
    legs = qdf[qdf["series"].isin(PROP_SERIES)].copy().reset_index(drop=True)
    legs["stat"] = legs["series"].map(SERIES_STAT)
    legs["y_yes"] = (legs["result"] == "yes").astype(float)
    legs["ticker"] = legs["ticker"].astype(str)
    legs["gid"] = legs["gid"].astype(str)
    legs["game_id"] = legs["game_id"].astype(str)
    legs["sd"] = legs["sd"].astype(str)
    legs["nk"] = legs["player"].map(norm_name)
    coverage["settled_et_dates_dec"] = int(legs["sd"].nunique())
    coverage["settled_valid_ticker_sides_dec"] = int(len(qdf) * 2)
    coverage["by_series"] = cov_by_series
    out = dict(cov_full=coverage, cov_series=cov_by_series, legs=legs)
    with open(cache, "wb") as fh:
        pd.to_pickle(out, fh)
    log(f"F3 full gate={full_gate} legs={cov_all['legs']:,} dates={cov_all['et_dates']} | "
        f"settled AST/PTS/3PT legs={len(legs):,} by_series={legs.groupby('series').size().to_dict()}")
    return out


# ---------------------------------------------------------------------------
# Historical real-vig odds_hist alt-rung consensus (>=2 books, closing)
# ---------------------------------------------------------------------------
def am2imp(price):
    p = np.asarray(price, dtype=float)
    dec = np.where(p > 0, p / 100.0 + 1.0,
                   np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
    return np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)


def load_odds_alt_consensus():
    log("loading read-only odds_hist.db NBA AST/PTS/3PM alt-rung consensus (>=2 books) ...")
    s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    q = """
        SELECT market, player, line, over_price, under_price, book, commence_time, snapshot_ts
        FROM prop_lines
        WHERE sport='basketball_nba' AND market IN ('player_points','player_assists','player_threes')
    """
    df = pd.read_sql_query(q, s)
    s.close()
    df["ts"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["date_et"] = df["ts"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["snap_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df = df[df["date_et"].notna() & df["line"].notna()
            & df["over_price"].notna() & df["under_price"].notna()].copy()
    df["stat"] = df["market"].map({"player_points": "pts", "player_assists": "ast",
                                   "player_threes": "tpm"})
    df["nk"] = df["player"].map(norm_name)
    io = am2imp(df["over_price"].to_numpy(float))
    iu = am2imp(df["under_price"].to_numpy(float))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) & (iu > 0.01) & (iu < 0.99)
    df = df.loc[ok].copy()
    io = io[ok]; iu = iu[ok]
    df["fair_over"] = io / (io + iu)
    df["imp_over"] = io
    line2 = df["line"].to_numpy(float) * 2.0
    half_ok = (np.abs(line2 - np.round(line2)) < 1e-6) & ((np.round(line2).astype(int) % 2) == 1)
    df = df.loc[half_ok].copy()
    df["N"] = np.round(df["line"].to_numpy(float) + 0.5).astype(int)
    df = df.sort_values(["stat", "nk", "date_et", "line", "book", "snap_ts"])
    close_bl = df.groupby(["stat", "nk", "date_et", "line", "book"], as_index=False).tail(1)
    close = close_bl.groupby(["stat", "nk", "date_et", "line", "N"], as_index=False).agg(
        market_p_close=("fair_over", "mean"),
        imp_over_close=("imp_over", "mean"),
        n_books_close=("book", "nunique"))
    close = close[close["n_books_close"] >= 2].copy()
    log(f"odds_hist alt consensus rows={len(close):,} by_stat={close.groupby('stat').size().to_dict()}")
    audit = dict(
        source="data/odds_hist.db prop_lines (read-only URI ?mode=ro)",
        n_rows_raw=int(len(df)), n_books_distinct=int(df["book"].nunique()),
        consensus_rows=int(len(close)), n_books_min=2,
        by_stat={str(k): int(v) for k, v in close.groupby("stat").size().items()},
        frac_over_under_sum_gt_1=float((io + iu > 1.0).mean()) if len(io) else None,
        note=("per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged across "
              ">=2 books; zero translated_main_fair or synthetic fair==ask rows used."))
    return dict(close=close, audit=audit)


def load_fs_base():
    cols = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line", "actual",
            "min", "posg_pf", "n_prior", "mean_stat", "sd_stat", "min_mean", "rest_days", "b2b",
            "games_last7", "dvp_stat", "pace_game", "t_pace", "ot_pace", "t_net_rtg", "ot_net_rtg",
            "home", "prior_over_main"]
    fs = pd.read_parquet(F.FS_BASE, columns=cols)
    fs = fs[fs["stat"].isin(STATS) & fs["actual"].notna() & (fs["min"] >= 1)].copy()
    fs["gid"] = fs["gid"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["season"] = fs["season"].astype(str)
    fs["date_et"] = fs["date_et"].astype(str)
    fs["team"] = fs["team"].astype(str)
    fs["opp"] = fs["opp"].astype(str)
    fs["nk"] = fs["player"].map(norm_name)
    log(f"fs_nba_base rows={len(fs):,} by_season_stat={fs.groupby(['season','stat']).size().to_dict()}")
    return fs


# ---------------------------------------------------------------------------
# Causal roles from prior box only (no current-game participation lookahead)
# ---------------------------------------------------------------------------
def build_roles(box):
    log("building causal playmaker / primary-finisher roles from prior box ...")
    b = box.copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["team"] = b["team"].astype(str)
    b["date_et"] = b["date_et"].astype(str)
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(int)
    b["date_ord"] = pd.to_datetime(b["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    b = b[b["date_ord"].notna()].copy()
    pl = b[b["played"] == 1].sort_values(["pid", "date_ord", "gid"]).copy()
    g = pl.groupby("pid", sort=False)
    for c in ["ast", "pts", "tpm", "min"]:
        for w in (5, 10):
            pl[f"{c}_r{w}"] = g[c].transform(
                lambda x, w=w: x.shift(1).rolling(w, min_periods=2).mean())
    pl["n_prior"] = g.cumcount()
    left = b.sort_values(["date_ord", "gid", "pid"]).copy()
    right = pl[["pid", "date_ord", "ast_r10", "pts_r10", "tpm_r10", "min_r10", "n_prior"]].sort_values(
        ["date_ord", "pid"]).copy()
    m = pd.merge_asof(left.sort_values("date_ord"), right.sort_values("date_ord"),
                      on="date_ord", by="pid", direction="backward",
                      allow_exact_matches=False, suffixes=("", "_p"))
    rows = []
    for (gid, team), g2 in m.groupby(["gid", "team"], sort=False):
        cand = g2[g2["n_prior"].fillna(0) >= 2].copy()
        if len(cand) < 2:
            continue
        for c in ["ast_r10", "pts_r10", "tpm_r10", "min_r10"]:
            cand[c] = pd.to_numeric(cand[c], errors="coerce").fillna(0.0)
        pm = cand.sort_values(["ast_r10", "min_r10", "pid"], ascending=[False, False, True]).iloc[0]
        rest = cand[cand["pid"] != pm["pid"]]
        if len(rest) == 0:
            continue
        fp = rest.sort_values(["pts_r10", "min_r10", "pid"], ascending=[False, False, True]).iloc[0]
        ft = rest.sort_values(["tpm_r10", "min_r10", "pid"], ascending=[False, False, True]).iloc[0]
        rows.append(dict(
            gid=gid, team=team, date_et=pm["date_et"], season_label=pm["season_label"],
            pm_pid=pm["pid"], fin_pts_pid=fp["pid"], fin_tpm_pid=ft["pid"],
            pm_ast10_ctx=float(pm["ast_r10"]), fin_pts10_ctx=float(fp["pts_r10"]),
            fin_tpm10_ctx=float(ft["tpm_r10"])))
    roles = pd.DataFrame(rows)
    log(f"roles team-games={len(roles):,} by_season={roles.groupby('season_label').size().to_dict()}")
    return roles


def _causal_date_z(tg, cols):
    """Causal cross-sectional z by date (expanding prior dates)."""
    out = {}
    for c in cols:
        if c not in tg.columns:
            continue
        s = pd.to_numeric(tg[c], errors="coerce")
        if s.notna().mean() < 0.05:
            continue
        dd = tg.assign(_v=s).groupby("date_et")["_v"].agg(["mean", "std"]).sort_index()
        pm = dd["mean"].shift(1).expanding().mean()
        ps = dd["std"].shift(1).expanding().mean()
        mm = tg["date_et"].map(pm)
        ss = tg["date_et"].map(ps).replace(0, np.nan)
        out[c] = ((s - mm) / ss).fillna(0.0).to_numpy(float)
    return out


def build_feats_ext(fs):
    cache = WORK / "feats_ext.pkl"
    if cache.exists() and os.environ.get("FBQ503_NO_CACHE") != "1":
        try:
            d = pd.read_pickle(cache)
            log(f"loaded feats_ext cache rows={len(d['feats']):,}")
            return d
        except Exception as e:
            log(f"feats_ext cache read failed: {e}")
    box = F.load_box_all()
    if (WORK / "feats.pkl").exists() and os.environ.get("FBQ503_NO_CACHE") != "1":
        feats = pd.read_pickle(WORK / "feats.pkl")
    else:
        feats = F.build_feature_frame(box, fs)
        pd.to_pickle(feats, WORK / "feats.pkl")
    roles = build_roles(box)
    pbp_roll = F.build_pbp_roll()
    f = F.attach_pbp(feats, pbp_roll)
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    f["team"] = f["team"].astype(str)
    f["nk"] = f["nk"].astype(str)

    # ---- team-game level drop-coverage proxy + game pace + synergy ----
    tg = f.drop_duplicates(["gid", "team"]).copy()
    for c in ["opp_allow_tpa_rate_10", "opp_allow_ast_per_fgm_10",
              "pbp_three_allowed_rate_10", "pbp_ast_allowed_rate_10",
              "team_pace_10", "opp_pace_10"]:
        if c in tg.columns:
            tg[c] = pd.to_numeric(tg[c], errors="coerce")
    drop_src = [c for c in ["opp_allow_tpa_rate_10", "opp_allow_ast_per_fgm_10",
                            "pbp_three_allowed_rate_10", "pbp_ast_allowed_rate_10"]
                if c in tg.columns]
    zmap = _causal_date_z(tg, drop_src)
    if zmap:
        tg["drop_cov_z"] = np.mean([zmap[c] for c in drop_src if c in zmap], axis=0)
    else:
        tg["drop_cov_z"] = 0.0
    tp = pd.to_numeric(tg.get("team_pace_10"), errors="coerce")
    op = pd.to_numeric(tg.get("opp_pace_10"), errors="coerce")
    tg["pace_game_proxy"] = pd.concat([tp, op], axis=1).mean(axis=1)
    # team AST-PTS prior co-movement (t2735u creative candidate)
    b2 = box.copy()
    b2["played"] = ((b2["dnp"] == 0) & (b2["min"] > 0)).astype(int)
    pl2 = b2[b2["played"] == 1]
    tga = pl2.groupby(["gid", "team"], as_index=False).agg(t_ast=("ast", "sum"), t_pts=("pts", "sum"))
    tga = tga.merge(tg[["gid", "team", "date_et"]].drop_duplicates(["gid", "team"]),
                    on=["gid", "team"], how="left")
    tga = tga.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    gw = tga.groupby("team", sort=False)
    tga["_ap"] = tga["t_ast"] * tga["t_pts"]
    ea = gw["t_ast"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    ep = gw["t_pts"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    eap = gw["_ap"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    tga["team_ast_pts_cov10"] = (eap - ea * ep)
    tg = tg.merge(tga[["gid", "team", "team_ast_pts_cov10"]], on=["gid", "team"], how="left")
    f = f.merge(tg[["gid", "team", "drop_cov_z", "pace_game_proxy", "team_ast_pts_cov10"]],
                on=["gid", "team"], how="left")

    # ---- role context per team-game ----
    roles2 = roles.copy()
    roles2["gid"] = roles2["gid"].astype(str)
    roles2["team"] = roles2["team"].astype(str)
    f = f.merge(roles2[["gid", "team", "pm_pid", "fin_pts_pid", "fin_tpm_pid",
                        "pm_ast10_ctx", "fin_pts10_ctx", "fin_tpm10_ctx"]],
                on=["gid", "team"], how="left")
    f["is_pm"] = (f["pid"].astype(str) == f["pm_pid"].astype(str)).astype(float)
    f["is_fin_pts"] = (f["pid"].astype(str) == f["fin_pts_pid"].astype(str)).astype(float)
    f["is_fin_tpm"] = (f["pid"].astype(str) == f["fin_tpm_pid"].astype(str)).astype(float)
    for c in ["ast_10", "pts_10", "tpm_10", "min_10", "opp_allow_tpa_rate_10",
              "opp_allow_ast_per_fgm_10", "drop_cov_z", "pace_game_proxy",
              "pm_ast10_ctx", "fin_pts10_ctx", "fin_tpm10_ctx"]:
        if c in f.columns:
            f[c] = pd.to_numeric(f[c], errors="coerce")
    f["ast_role_gap"] = f["ast_10"].fillna(0) - f["pm_ast10_ctx"].fillna(f["ast_10"]).fillna(0)
    f["pts_role_gap"] = f["pts_10"].fillna(0) - f["fin_pts10_ctx"].fillna(f["pts_10"]).fillna(0)
    f["tpm_role_gap"] = f["tpm_10"].fillna(0) - f["fin_tpm10_ctx"].fillna(f["tpm_10"]).fillna(0)
    f["drop_x_pace"] = f["drop_cov_z"].fillna(0) * (f["pace_game_proxy"].fillna(f["pace_game_proxy"].median()) - 100.0)
    f["pm_x_drop"] = f["is_pm"] * f["drop_cov_z"].fillna(0)
    f["finpts_x_drop"] = f["is_fin_pts"] * f["drop_cov_z"].fillna(0)
    f["fintpm_x_drop"] = f["is_fin_tpm"] * f["drop_cov_z"].fillna(0)
    f["pm_x_pace"] = f["is_pm"] * (f["pace_game_proxy"].fillna(f["pace_game_proxy"].median()) - 100.0)
    f["fintpm_x_oppthree"] = f["is_fin_tpm"] * f["opp_allow_tpa_rate_10"].fillna(0)
    f["pm_x_oppast"] = f["is_pm"] * f["opp_allow_ast_per_fgm_10"].fillna(0)
    f["fin_pm_ratio"] = f["fin_pts10_ctx"].fillna(0) / pd.to_numeric(
        f["pm_ast10_ctx"], errors="coerce").fillna(1.0).clip(lower=1.0)
    log(f"feats_ext rows={len(f):,} cols={f.shape[1]} drop_src={drop_src}")
    out = dict(feats=f, roles=roles, box=box)
    with open(cache, "wb") as fh:
        pd.to_pickle(out, fh)
    return out


# ---------------------------------------------------------------------------
# Historical panels
# ---------------------------------------------------------------------------
def build_hist_alt_panel(fs, odds, feats_ext):
    log("building historical alt-rung panel (odds_hist real-vig consensus x fs_nba_base x causal features) ...")
    close = odds["close"].copy()
    fsx = fs.rename(columns={"line": "main_line"}).copy()
    m = fsx.merge(close, on=["stat", "nk", "date_et"], how="inner", suffixes=("", "_odd"))
    m["is_alt"] = (np.abs(m["line"].to_numpy(float) - m["main_line"].to_numpy(float)) > 1e-6)
    m = m[m["is_alt"]].copy()
    fk = ["gid", "pid"] + [c for c in ALL_FEATS if c in feats_ext.columns]
    ff = feats_ext[list(dict.fromkeys(fk))].drop_duplicates(["gid", "pid"]).copy()
    m = m.drop(columns=[c for c in ["posg_pf"] if c in m.columns], errors="ignore")
    m = m.merge(ff, on=["gid", "pid"], how="left", suffixes=("", "_f"))
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m["season_label"] = m["season"].astype(str)
    m["y_yes"] = (m["actual"].to_numpy(float) >= m["N"].to_numpy(int)).astype(float)
    m["market_logit"] = logit(m["market_p_close"])
    m = m[(m["market_p_close"] > 0.002) & (m["market_p_close"] < 0.998)
          & (m["N"] >= 1) & (m["N"] <= 70) & m["actual"].notna()].copy()
    m["band35_70"] = ((m["market_p_close"] >= 0.35 - 1e-9) &
                      (m["market_p_close"] <= 0.70 + 1e-9)).astype(int)
    log(f"hist alt panel rows={len(m):,} by season/stat={m.groupby(['season_label','stat']).size().to_dict()} "
        f"band35_70={m.groupby(['season_label','stat'])['band35_70'].sum().to_dict()}")
    return m


def build_hist_main_legs(fs, feats_ext):
    log("building historical real-vig consensus_main legs (AST/PTS/3PM YES) ...")
    cols = ["sport", "season", "date", "gid", "entity", "market", "side", "line", "ask", "fair",
            "hit", "price_source"]
    d = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    audit = {
        "total_rows": int(len(d)),
        "nba_rows": int((d["sport"] == "NBA").sum()),
        "nba_translated_main_fair_banned": int(((d["sport"] == "NBA") &
                                               (d["price_source"] == "translated_main_fair")).sum()),
        "nba_consensus_main_rows": int(((d["sport"] == "NBA") &
                                        (d["price_source"] == "consensus_main")).sum()),
    }
    n = d[(d["sport"] == "NBA") & (d["price_source"] == "consensus_main") &
          (d["side"].astype(str).str.upper() == "YES") & d["market"].isin(STATS)].copy()
    audit["fair_eq_ask_rate"] = float((pd.to_numeric(n["fair"], errors="coerce") ==
                                       pd.to_numeric(n["ask"], errors="coerce")).mean())
    n["gid"] = n["gid"].astype(str)
    n["nk"] = n["entity"].map(norm_name)
    n["date"] = n["date"].astype(str).str[:10]
    base = fs[["gid", "pid", "nk", "team", "stat", "date_et", "season"]].drop_duplicates(
        ["gid", "pid", "stat"]).copy()
    x = n.merge(base, left_on=["gid", "nk", "market"], right_on=["gid", "nk", "stat"],
                how="left", suffixes=("", "_b"))
    audit["base_join_match_rate"] = float(x["pid"].notna().mean())
    x = x[x["pid"].notna()].copy()
    x = x[~x["date"].str.slice(5, 10).isin(list(NOV_EXCL))].copy()
    x["y"] = pd.to_numeric(x["hit"], errors="coerce")
    x["line"] = pd.to_numeric(x["line"], errors="coerce")
    x["ask"] = pd.to_numeric(x["ask"], errors="coerce")
    x["fair"] = pd.to_numeric(x["fair"], errors="coerce")
    x = x[x["y"].notna() & x["line"].notna() & x["fair"].notna()].copy()
    # feature merge (includes role/drop/pace features)
    fk = ["gid", "pid"] + [c for c in ALL_FEATS if c in feats_ext.columns]
    ff = feats_ext[list(dict.fromkeys(fk))].drop_duplicates(["gid", "pid"]).copy()
    x = x.drop(columns=[c for c in ["posg_pf"] if c in x.columns], errors="ignore")
    x = x.merge(ff, on=["gid", "pid"], how="left", suffixes=("", "_f"))
    log(f"hist main consensus_main legs={len(x):,} by_market={x.groupby('market').size().to_dict()} "
        f"season={x.groupby('season').size().to_dict()} fair==ask={audit['fair_eq_ask_rate']:.6f}")
    return x, audit


def build_main_pairs(hm):
    out = {}
    for fin, flag, name in [("pts", "is_fin_pts", "pair_pts"), ("tpm", "is_fin_tpm", "pair_tpm")]:
        a = hm[(hm["market"] == "ast") & (pd.to_numeric(hm.get("is_pm"), errors="coerce") == 1)].copy()
        b = hm[(hm["market"] == fin) & (pd.to_numeric(hm.get(flag), errors="coerce") == 1)].copy()
        m = a.merge(b, on=["gid", "team"], suffixes=("_1", "_2"))
        if len(m) == 0:
            out[name] = m
            continue
        m["date"] = m["date_1"].astype(str)
        m["season"] = m["season_1"].astype(str)
        m["p1"] = pd.to_numeric(m["fair_1"], errors="coerce")
        m["p2"] = pd.to_numeric(m["fair_2"], errors="coerce")
        m["y1"] = pd.to_numeric(m["y_1"], errors="coerce")
        m["y2"] = pd.to_numeric(m["y_2"], errors="coerce")
        m = m[m[["p1", "p2", "y1", "y2"]].notna().all(axis=1)].copy()
        m["p_prod"] = np.clip(m["p1"] * m["p2"], 1e-6, 1 - 1e-6)
        m["y11"] = m["y1"] * m["y2"]
        for c in ["team_pace_10_1", "opp_pace_10_1", "pace_game_proxy_1", "drop_cov_z_1"]:
            if c in m.columns:
                m[c] = pd.to_numeric(m[c], errors="coerce")
        m["team_pace_10"] = m.get("team_pace_10_1", m.get("pace_game_proxy_1"))
        m["pace_game_proxy"] = m.get("pace_game_proxy_1", m.get("team_pace_10_1"))
        m["drop_cov_z"] = m.get("drop_cov_z_1", np.nan)
        out[name] = m.reset_index(drop=True)
        log(f"{name}: pairs={len(m):,} games={m['gid'].nunique()} seasons={m.groupby('season').size().to_dict()}")
    return out


# ---------------------------------------------------------------------------
# Models (residual logit over market + HGB)
# ---------------------------------------------------------------------------
MODEL_SPECS = [
    ("ResidLogit_role", "resid", "role"),
    ("ResidLogit_full", "resid", "full"),
    ("HGB_role", "hgb", "role"),
]
MODEL_FEATS = {"role": ROLE_FEATS, "full": FULL_FEATS}


def fit_stat_models(train, stat):
    tr = train.copy()
    y = tr["y_yes"].to_numpy(float)
    mlog = np.asarray(logit(tr["market_p_close"].to_numpy(float)), float)
    tr["_y"] = (y > 0.5).astype(int)
    out = {"stat": stat, "models": {}}
    for mname, kind, fgrp in MODEL_SPECS:
        feats = _feat_cols(tr, MODEL_FEATS[fgrp])
        scaler = F.fit_feature_scaler(tr, feats)
        X = F.apply_feature_scaler(tr, feats, scaler)
        if kind == "resid":
            theta = F.fit_resid_logit(X, y, mlog, l2=5.0)
            out["models"][mname] = dict(kind=kind, feats=feats, scaler=scaler, theta=theta)
        else:
            hf = F.fit_hgb(tr, feats, mlog)
            out["models"][mname] = dict(kind=kind, feats=feats, clf=hf["clf"])
    return out


def predict_stat_models(fit, df, market_col="market_p_close"):
    out = {}
    if fit is None or len(df) == 0:
        return out
    mkt = pd.to_numeric(df[market_col], errors="coerce").clip(1e-4, 1 - 1e-4).to_numpy(float)
    mlog = np.asarray(logit(mkt), float)
    tmp = df.copy(); tmp["_y"] = (pd.to_numeric(df.get("y_yes", 0), errors="coerce").fillna(0) > 0.5).astype(int)
    for mname, m in fit["models"].items():
        feats = _feat_cols(df, m["feats"])
        if m["kind"] == "resid":
            X = F.apply_feature_scaler(df, m["feats"], m["scaler"])
            out[f"p_{mname}"] = F.predict_resid_logit(X, mlog, m["theta"])
        else:
            X = pd.DataFrame(index=df.index)
            for c in m["feats"]:
                X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
            X["market_logit"] = mlog
            out[f"p_{mname}"] = np.clip(m["clf"].predict_proba(X.to_numpy(float))[:, 1], 1e-6, 1 - 1e-6)
    return out


def add_delta_test(part, family, kind, stat, fold, model, metric, band, baseline, delta, clusters, extra=None):
    F.add_delta_test(part, family, kind, stat, fold, model, metric, band, baseline,
                     delta, clusters, extra=extra)


def run_hist_alt_eval(panel):
    log("=== historical alt OOS F1/F2 eval vs B1_market_close ===")
    summaries = []
    final_fits = {}
    for fold in FOLDS:
        tr = panel[panel["season_label"].isin(fold["train"])].copy()
        te = panel[panel["season_label"] == fold["test"]].copy()
        for stat in STATS:
            trs = tr[tr["stat"] == stat].copy()
            tes = te[te["stat"] == stat].copy()
            if len(trs) < 50 or len(tes) < 30:
                continue
            fit = fit_stat_models(trs, stat)
            preds = predict_stat_models(fit, tes)
            for k, v in preds.items():
                tes[k] = v
            y = tes["y_yes"].to_numpy(float)
            mkt = pd.to_numeric(tes["market_p_close"], errors="coerce").to_numpy(float)
            gid = tes["gid"].astype(str).to_numpy()
            date = tes["date_et"].astype(str).to_numpy()
            # fold thresholds from training only
            tr_pace = pd.to_numeric(trs["pace_game_proxy"], errors="coerce")
            tr_drop = pd.to_numeric(trs["drop_cov_z"], errors="coerce")
            p_q67 = float(tr_pace.quantile(0.67)) if tr_pace.notna().any() else np.inf
            p_q33 = float(tr_pace.quantile(0.33)) if tr_pace.notna().any() else -np.inf
            d_q67 = float(tr_drop.quantile(0.67)) if tr_drop.notna().any() else np.inf
            d_q33 = float(tr_drop.quantile(0.33)) if tr_drop.notna().any() else -np.inf
            role_flag = {"ast": "is_pm", "pts": "is_fin_pts", "tpm": "is_fin_tpm"}[stat]
            role_mask = pd.to_numeric(tes.get(role_flag), errors="coerce").fillna(0).to_numpy() == 1
            tp = pd.to_numeric(tes["pace_game_proxy"], errors="coerce").to_numpy(float)
            dr = pd.to_numeric(tes["drop_cov_z"], errors="coerce").to_numpy(float)
            masks = {
                "all_alt": np.ones(len(tes), bool),
                "band35_70": ((mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)),
                "role": role_mask,
                "high_pace": tp >= p_q67,
                "slow_pace": tp <= p_q33,
                "high_drop": dr >= d_q67,
                "low_drop": dr <= d_q33,
            }
            for mname, _, _ in MODEL_SPECS:
                pcol = f"p_{mname}"
                if pcol not in tes.columns:
                    continue
                p = tes[pcol].to_numpy(float)
                for band, mask in masks.items():
                    if int(mask.sum()) < MIN_CELL_N:
                        continue
                    cls = [("gid", gid[mask]), ("date", date[mask])]
                    for metric in ["brier", "logloss"]:
                        delta = (F.loss_vals(p[mask], y[mask], metric)
                                 - F.loss_vals(mkt[mask], y[mask], metric))
                        add_delta_test("hist", f"hist_{metric}", "score", stat, fold["name"],
                                       mname, metric, band, "B1_market_close", delta, cls,
                                       extra=dict(n_dates=int(len(set(date[mask]))),
                                                  n_games=int(len(set(gid[mask])))))
            summ = dict(stat=stat, fold=fold["name"], n_train=int(len(trs)), n_test=int(len(tes)),
                        n_gid_overlap=int(len(set(trs["gid"]) & set(tes["gid"]))),
                        n_band35_70=int(masks["band35_70"].sum()),
                        n_role=int(masks["role"].sum()),
                        hit_rate=float(y.mean()), market_mean=float(mkt.mean()),
                        market_brier=float(np.mean((mkt - y) ** 2)),
                        market_logloss=float(np.mean(F.loss_vals(mkt, y, "logloss"))))
            for mname, _, _ in MODEL_SPECS:
                pc = f"p_{mname}"
                if pc in tes.columns:
                    pm = tes[pc].to_numpy(float)
                    summ[f"brier_{mname}"] = float(np.mean((pm - y) ** 2))
                    summ[f"logloss_{mname}"] = float(np.mean(F.loss_vals(pm, y, "logloss")))
                    summ[f"brier_{mname}_band35_70"] = (
                        float(np.mean((pm[masks["band35_70"]] - y[masks["band35_70"]]) ** 2))
                        if masks["band35_70"].sum() else None)
            summaries.append(summ)
            log(f"  {stat} {fold['name']}: train={len(trs):,} test={len(tes):,} "
                f"band35_70={int(masks['band35_70'].sum()):,} role={int(masks['role'].sum()):,} "
                f"mkt_brier={summ['market_brier']:.4f} ResRole={summ.get('brier_ResidLogit_role', float('nan')):.4f} "
                f"HGBrole={summ.get('brier_HGB_role', float('nan')):.4f}")
    for stat in STATS:
        sp = panel[panel["stat"] == stat].copy()
        if len(sp) >= 50:
            final_fits[stat] = fit_stat_models(sp, stat)
            log(f"  final fit {stat}: n={len(sp):,} models={list(final_fits[stat]['models'].keys())}")
    return summaries, final_fits


# ---------------------------------------------------------------------------
# Bivariate copula + empirical tail dependence
# ---------------------------------------------------------------------------
GLX, GLW = np.polynomial.legendre.leggauss(12)
INV_SQRT2PI = 1.0 / math.sqrt(2.0 * math.pi)


def _phi(x):
    return np.exp(-0.5 * x * x) * INV_SQRT2PI


def phi2_arr(a, b, rho):
    a = np.clip(np.asarray(a, float), -8.0, 8.0)
    b = np.clip(np.asarray(b, float), -8.0, 8.0)
    rho = float(np.clip(rho, -0.995, 0.995))
    s = math.sqrt(max(1.0 - rho * rho, 1e-9))
    lo = -8.5
    half = (a - lo) / 2.0
    mid = (a + lo) / 2.0
    t = mid[..., None] + half[..., None] * GLX
    w = half[..., None] * GLW
    z = (b[..., None] - rho * t) / s
    return np.sum(w * _phi(t) * ndtr(z), axis=-1)


def binary2_probs(p1, p2, f11):
    f11 = np.clip(f11, np.maximum(0.0, p1 + p2 - 1.0), np.minimum(p1, p2))
    P = np.empty((len(p1), 4), float)
    P[:, 3] = f11
    P[:, 2] = p1 - f11
    P[:, 1] = p2 - f11
    P[:, 0] = 1.0 - p1 - p2 + f11
    return np.clip(P, 1e-9, 1.0)


def gumbel_cdf(p1, p2, theta):
    u = np.clip(np.asarray(p1, float), 1e-4, 1.0 - 1e-4)
    v = np.clip(np.asarray(p2, float), 1e-4, 1.0 - 1e-4)
    l1 = -np.log(u); l2 = -np.log(v)
    th = float(theta)
    return np.exp(-((l1 ** th + l2 ** th) ** (1.0 / th)))


def fit_pair_copula(p1, p2, y1, y2):
    p1 = np.clip(np.asarray(p1, float), 1e-4, 1 - 1e-4)
    p2 = np.clip(np.asarray(p2, float), 1e-4, 1 - 1e-4)
    y1 = np.asarray(y1, int); y2 = np.asarray(y2, int)
    out = {"n": int(len(p1))}
    if len(p1) < 40:
        out["insufficient"] = True
        return out
    z1 = norm.ppf(p1); z2 = norm.ppf(p2)
    pat = y1 * 2 + y2

    def nll_g(rho):
        f = phi2_arr(z1, z2, rho)
        P = binary2_probs(p1, p2, f)
        return float(-np.sum(np.log(P[np.arange(len(p1)), pat])))

    rg = minimize_scalar(nll_g, bounds=(-0.9, 0.9), method="bounded")
    out["gauss"] = dict(rho=float(rg.x), nll=float(rg.fun))

    def nll_gum(theta):
        f = gumbel_cdf(p1, p2, theta)
        P = binary2_probs(p1, p2, f)
        return float(-np.sum(np.log(P[np.arange(len(p1)), pat])))

    ru = minimize_scalar(nll_gum, bounds=(1.0, 5.0), method="bounded")
    out["gumbel"] = dict(theta=float(ru.x), nll=float(ru.fun),
                         upper_tail_dep=float(2.0 - 2.0 ** (1.0 / max(ru.x, 1.0))))
    # constant multiplicative joint-lift model
    pprod = p1 * p2
    out["emplift"] = dict(alpha=float(np.clip(np.sum(y1 * y2) / max(np.sum(pprod), 1e-9), 0.5, 2.0)))
    return out


def predict_pair_copula(fit, p1, p2, model):
    p1 = np.clip(np.asarray(p1, float), 1e-4, 1 - 1e-4)
    p2 = np.clip(np.asarray(p2, float), 1e-4, 1 - 1e-4)
    if not fit or fit.get("insufficient"):
        return np.clip(p1 * p2, 1e-6, 1 - 1e-6)
    if model == "CopulaGauss":
        return np.clip(phi2_arr(norm.ppf(p1), norm.ppf(p2), fit["gauss"]["rho"]), 1e-6, 1 - 1e-6)
    if model == "CopulaGumbel":
        return np.clip(gumbel_cdf(p1, p2, fit["gumbel"]["theta"]), 1e-6, 1 - 1e-6)
    if model == "EmpLift":
        return np.clip(fit["emplift"]["alpha"] * p1 * p2, 1e-6, 1 - 1e-6)
    return np.clip(p1 * p2, 1e-6, 1 - 1e-6)


def _pair_point(df):
    n = len(df)
    if n == 0:
        return {}
    y1 = df["y1"].to_numpy(float); y2 = df["y2"].to_numpy(float); y11 = df["y11"].to_numpy(float)
    p11 = y11.mean(); m1 = y1.mean(); m2 = y2.mean()
    prod = m1 * m2
    n11 = float(np.sum((y1 == 1) & (y2 == 1)))
    n10 = float(np.sum((y1 == 1) & (y2 == 0)))
    n01 = float(np.sum((y1 == 0) & (y2 == 1)))
    n00 = float(np.sum((y1 == 0) & (y2 == 0)))
    den = math.sqrt(max((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00), 1e-9))
    phi = (n11 * n00 - n10 * n01) / den
    cond_12 = n11 / max(n11 + n10, 1.0)
    cond_02 = n01 / max(n01 + n00, 1.0)
    return dict(n=int(n), n_games=int(df["gid"].nunique()), n_dates=int(df["date"].nunique()),
                hit1=float(m1), hit2=float(m2), both=float(p11), prod_marginals=float(prod),
                lift=float(p11 / max(prod, 1e-9)) if prod > 0 else None,
                cond_p2_given_y1=float(cond_12), cond_p2_given_noty1=float(cond_02),
                cond_diff=float(cond_12 - cond_02), phi=float(phi),
                mean_mkt_prod=float(df["p_prod"].mean()),
                mkt_lift=float(p11 / max(df["p_prod"].mean(), 1e-9)))


def boot_pair_metric(df, cluster_col, kind, B=B_BOOT, seed=SEED):
    if len(df) < 10:
        return dict(point=None, ci=[None, None], p_two=1.0, n_clusters=0)
    codes, uniques = pd.factorize(df[cluster_col].astype(str), sort=False)
    C = len(uniques)
    if C < 3:
        return dict(point=None, ci=[None, None], p_two=1.0, n_clusters=int(C))
    y1 = df["y1"].to_numpy(float); y2 = df["y2"].to_numpy(float)
    n = np.bincount(codes, minlength=C).astype(float)
    s1 = np.bincount(codes, weights=y1, minlength=C)
    s2 = np.bincount(codes, weights=y2, minlength=C)
    s11 = np.bincount(codes, weights=y1 * y2, minlength=C)

    def metric_from(nn, a, b, ab):
        with np.errstate(divide="ignore", invalid="ignore"):
            m1 = a / nn; m2 = b / nn; p11 = ab / nn
            if kind == "lift_minus_1":
                return np.where((m1 > 0) & (m2 > 0), p11 / (m1 * m2) - 1.0, np.nan)
            if kind == "cond_diff":
                n11 = ab; n10 = a - ab; n01 = b - ab; n00 = nn - a - b + ab
                return np.where((n11 + n10 > 0) & (n01 + n00 > 0),
                                n11 / np.maximum(n11 + n10, 1e-9) - n01 / np.maximum(n01 + n00, 1e-9),
                                np.nan)
            if kind == "phi":
                n11 = ab; n10 = a - ab; n01 = b - ab; n00 = nn - a - b + ab
                den = np.sqrt(np.maximum((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00), 1e-9))
                return (n11 * n00 - n10 * n01) / den
        return np.full_like(nn, np.nan)

    point = float(metric_from(n.sum(), s1.sum(), s2.sum(), s11.sum()))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    draws = metric_from(n[idx].sum(1), s1[idx].sum(1), s2[idx].sum(1), s11[idx].sum(1))
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(point=point, ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1.0) / (len(draws) + 1.0)
    p_hi = (np.sum(draws >= 0) + 1.0) / (len(draws) + 1.0)
    return dict(point=point, ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))), n_clusters=int(C))


def pair_empirical_table(pairs, thresholds, label):
    out = {}
    for name, m in pairs.items():
        if m is None or len(m) == 0:
            continue
        tp = thresholds.get("pace_q67", np.inf); tq = thresholds.get("pace_q33", -np.inf)
        dq = thresholds.get("drop_q67", np.inf); dlo = thresholds.get("drop_q33", -np.inf)
        masks = {
            "ALL": np.ones(len(m), bool),
            "high_pace": pd.to_numeric(m.get("pace_game_proxy"), errors="coerce").to_numpy(float) >= tp,
            "slow_pace": pd.to_numeric(m.get("pace_game_proxy"), errors="coerce").to_numpy(float) <= tq,
            "high_drop": pd.to_numeric(m.get("drop_cov_z"), errors="coerce").to_numpy(float) >= dq,
            "low_drop": pd.to_numeric(m.get("drop_cov_z"), errors="coerce").to_numpy(float) <= dlo,
        }
        eo = {}
        for cname, mask in masks.items():
            sub = m[mask].copy()
            pt = _pair_point(sub)
            if not pt:
                continue
            for ki, kind in enumerate(["lift_minus_1", "cond_diff", "phi"]):
                for ci_, cl in enumerate(["gid", "date"]):
                    bs = boot_pair_metric(sub, cl, kind,
                                          seed=SEED + 100 + len(out) * 17 + ki * 13 + ci_)
                    pt[f"{kind}_{cl}"] = bs
            eo[cname] = pt
        out[name] = eo
        pt = eo.get("ALL", {})
        log(f"  empirical {label} {name}: n={pt.get('n')} hit1={fmt(pt.get('hit1'),3)} "
            f"hit2={fmt(pt.get('hit2'),3)} both={fmt(pt.get('both'),3)} "
            f"lift={fmt(pt.get('lift'),3)} cond_diff={fmt(pt.get('cond_diff'),4)} phi={fmt(pt.get('phi'),4)}")
    return out


def run_pair_copula(pairs, thresholds_all):
    log("=== pair copula OOS F1/F2 vs B1_market_close (product) ===")
    folds_out = {}
    final_fits = {}
    for name, m in pairs.items():
        if m is None or len(m) < 80:
            continue
        fo = {}
        for fold in FOLDS:
            tr = m[m["season"].isin(fold["train"])].copy()
            te = m[m["season"] == fold["test"]].copy()
            if len(tr) < 40 or len(te) < 30:
                continue
            tp67 = float(pd.to_numeric(tr["pace_game_proxy"], errors="coerce").quantile(0.67))
            tp33 = float(pd.to_numeric(tr["pace_game_proxy"], errors="coerce").quantile(0.33))
            dq67 = float(pd.to_numeric(tr["drop_cov_z"], errors="coerce").quantile(0.67))
            dq33 = float(pd.to_numeric(tr["drop_cov_z"], errors="coerce").quantile(0.33))
            cells = {
                "ALL": (np.ones(len(tr), bool), np.ones(len(te), bool)),
                "high_pace": (tr["pace_game_proxy"] >= tp67, te["pace_game_proxy"] >= tp67),
                "slow_pace": (tr["pace_game_proxy"] <= tp33, te["pace_game_proxy"] <= tp33),
                "high_drop": (tr["drop_cov_z"] >= dq67, te["drop_cov_z"] >= dq67),
                "low_drop": (tr["drop_cov_z"] <= dq33, te["drop_cov_z"] <= dq33),
            }
            ffo = {}
            for cname, (mtr, mte) in cells.items():
                mtr = np.asarray(mtr, bool); mte = np.asarray(mte, bool)
                trc = tr[mtr]; tec = te[mte]
                if len(trc) < 40 or len(tec) < MIN_CELL_N:
                    continue
                fit = fit_pair_copula(trc["p1"], trc["p2"], trc["y1"], trc["y2"])
                if fit.get("insufficient"):
                    continue
                y = tec["y11"].to_numpy(float)
                mkt = tec["p_prod"].to_numpy(float)
                gid = tec["gid"].astype(str).to_numpy(); date = tec["date"].astype(str).to_numpy()
                ce = {"n_train": int(len(trc)), "n_test": int(len(tec)), "fit": fit, "models": {}}
                for model in ["CopulaGauss", "CopulaGumbel", "EmpLift"]:
                    p = predict_pair_copula(fit, tec["p1"], tec["p2"], model)
                    st = {}
                    for metric in ["brier", "logloss"]:
                        dvec = F.loss_vals(p, y, metric) - F.loss_vals(mkt, y, metric)
                        bd_g = F.boot_delta(dvec, gid, seed=F.next_seed())
                        bd_d = F.boot_delta(dvec, date, seed=F.next_seed())
                        st[metric] = dict(delta=float(np.mean(dvec)), ci_gid=bd_g["ci"],
                                          ci_date=bd_d["ci"], p_gid=bd_g["p_two"], p_date=bd_d["p_two"])
                        add_delta_test("pair", f"pair_{metric}", "score", name, fold["name"],
                                       model, metric, cname, "B1_market_close", dvec,
                                       [("gid", gid), ("date", date)],
                                       extra=dict(n_dates=int(len(set(date))), n_games=int(len(set(gid))),
                                                  lift_ratio=float(np.mean(p) / max(np.mean(mkt), 1e-9))))
                    ce["models"][model] = st
                ffo[cname] = ce
            fo[fold["name"]] = ffo
            if "ALL" in ffo:
                g = ffo["ALL"]["models"].get("CopulaGauss", {}).get("brier", {})
                e = ffo["ALL"]["models"].get("EmpLift", {}).get("brier", {})
                log(f"  {name} {fold['name']}: n_test={ffo['ALL']['n_test']} "
                    f"Gauss dBrier={fmt(g.get('delta'))} EmpLift dBrier={fmt(e.get('delta'))}")
        folds_out[name] = fo
        # final fits on all history
        final_fits[name] = {}
        tp = pd.to_numeric(m["pace_game_proxy"], errors="coerce")
        dp = pd.to_numeric(m["drop_cov_z"], errors="coerce")
        tp67 = float(tp.quantile(0.67)); tp33 = float(tp.quantile(0.33))
        dq67 = float(dp.quantile(0.67)); dq33 = float(dp.quantile(0.33))
        cells_all = {
            "ALL": np.ones(len(m), bool),
            "high_pace": (tp >= tp67).to_numpy(),
            "slow_pace": (tp <= tp33).to_numpy(),
            "high_drop": (dp >= dq67).to_numpy(),
            "low_drop": (dp <= dq33).to_numpy(),
        }
        for cname, mask in cells_all.items():
            sub = m[mask]
            if len(sub) >= 40:
                final_fits[name][cname] = fit_pair_copula(sub["p1"], sub["p2"], sub["y1"], sub["y2"])
    return folds_out, final_fits


# ---------------------------------------------------------------------------
# F3 merge & pair construction
# ---------------------------------------------------------------------------
def build_f3_merged(legs, feats_ext):
    log("merging F3 legs with 2026-27 causal features (ET slate_date, game_id + normalized name) ...")
    f26 = feats_ext[feats_ext["season_label"] == "2026-27"].copy()
    keep = ["gid", "nk", "pid", "date_et", "team", "opp", "posg", "dnp", "min", "played"] + \
           [c for c in ALL_FEATS if c in f26.columns]
    keep = list(dict.fromkeys(keep))
    f26 = f26[keep].copy()
    f26["gid"] = f26["gid"].astype(str)
    f26["pid"] = f26["pid"].astype(str)
    legs = legs.copy()
    legs["game_id"] = legs["game_id"].astype(str)
    m = legs.merge(f26, left_on=["game_id", "nk"], right_on=["gid", "nk"], how="left",
                   suffixes=("", "_box"))
    if "gid_box" in m.columns:
        m["box_gid"] = m["gid_box"]
    else:
        m["box_gid"] = m["game_id"]
    m["feat_match"] = np.where(m["pid"].notna(), "game_id_name", "unmatched")
    # fallback: same name + team + ET date
    um = m["pid"].isna()
    if um.any():
        f26b = f26.drop_duplicates(["nk", "team", "date_et"]).copy()
        fb = m.loc[um, ["nk", "team", "sd"]].merge(
            f26b, left_on=["nk", "team", "sd"], right_on=["nk", "team", "date_et"], how="left")
        cols_fb = [c for c in f26b.columns if c not in ("nk", "team", "date_et")]
        idx_m = m.index[um]
        for c in cols_fb:
            if c not in m.columns:
                m[c] = np.nan
            if c not in ("gid",):
                m.loc[idx_m, c] = fb[c].to_numpy()
        filled = m.loc[idx_m, "pid"].notna().to_numpy()
        m.loc[idx_m[filled], "feat_match"] = "name_team_date"
    m["box_dnp"] = pd.to_numeric(m.get("dnp"), errors="coerce")
    m["box_min"] = pd.to_numeric(m.get("min"), errors="coerce")
    n_total = len(m)
    dnp_mask = (m["box_dnp"] == 1) | (m["box_min"] <= 0)
    unmatched = m["pid"].isna()
    m = m[~(dnp_mask | unmatched)].copy()
    if "team_box" in m.columns:
        m["team_b"] = m["team_box"].fillna(m.get("team"))
    else:
        m["team_b"] = m.get("team")
    log(f"F3 legs total={n_total:,} kept_played={len(m):,} excluded_dnp_unmatched={n_total-len(m):,} "
        f"by_series={m.groupby('series').size().to_dict()} match={m['feat_match'].value_counts().to_dict()}")
    return m.reset_index(drop=True)


def pick_f3_pair_legs(df, entity_flag, band_lo=0.01, band_hi=0.99):
    z = df.copy()
    z = z[(z["ya"] >= band_lo - 1e-9) & (z["ya"] <= band_hi + 1e-9)]
    if entity_flag is not None:
        z = z[pd.to_numeric(z.get(entity_flag), errors="coerce").fillna(0) == 1]
    z["_pick"] = np.abs(pd.to_numeric(z["ya"], errors="coerce") - 0.5)
    z = z.sort_values(["game_id", "team_b", "_pick"]).drop_duplicates(["game_id", "team_b"])
    return z


def build_f3_pairs(f3_m):
    out = {}
    for fin, flag, name in [("pts", "is_fin_pts", "pair_pts"), ("tpm", "is_fin_tpm", "pair_tpm")]:
        a = pick_f3_pair_legs(f3_m[f3_m["stat"] == "ast"], "is_pm")
        b = pick_f3_pair_legs(f3_m[f3_m["stat"] == fin], flag)
        m = a.merge(b, on=["game_id", "team_b"], suffixes=("_1", "_2"))
        if len(m) == 0:
            out[name] = m
            continue
        m["date"] = m["sd_1"].astype(str)
        m["p1"] = pd.to_numeric(m["mid_yes_1"], errors="coerce")
        m["p2"] = pd.to_numeric(m["mid_yes_2"], errors="coerce")
        m["y1"] = pd.to_numeric(m["y_yes_1"], errors="coerce")
        m["y2"] = pd.to_numeric(m["y_yes_2"], errors="coerce")
        m = m[m[["p1", "p2", "y1", "y2"]].notna().all(axis=1)].copy()
        m["p_prod"] = np.clip(m["p1"] * m["p2"], 1e-6, 1 - 1e-6)
        m["y11"] = m["y1"] * m["y2"]
        m["gid"] = m["gid_1"].astype(str)
        m["team_pace_10"] = m.get("team_pace_10_1")
        m["pace_game_proxy"] = m.get("pace_game_proxy_1")
        m["drop_cov_z"] = m.get("drop_cov_z_1")
        out[name] = m.reset_index(drop=True)
        log(f"F3 {name}: nearest-50c pairs={len(m):,} games={m['game_id'].nunique() if 'game_id' in m else m['gid'].nunique()} "
            f"dates={m['date'].nunique()} both_hit={fmt(m['y11'].mean(),3)}")
    return out


def run_f3_scores(f3_m, thresholds_all):
    log("=== F3 real-Kalshi probability scores vs B1_market_close (mid_yes) ===")
    summaries = []
    for stat in STATS:
        z = f3_m[f3_m["stat"] == stat].copy()
        if len(z) == 0:
            continue
        y = z["y_yes"].to_numpy(float)
        mid = pd.to_numeric(z["mid_yes"], errors="coerce").to_numpy(float)
        gid = z["gid"].astype(str).to_numpy()
        date = z["sd"].astype(str).to_numpy()
        ya = pd.to_numeric(z["ya"], errors="coerce").to_numpy(float)
        tp = pd.to_numeric(z.get("pace_game_proxy"), errors="coerce").to_numpy(float)
        dr = pd.to_numeric(z.get("drop_cov_z"), errors="coerce").to_numpy(float)
        flag = {"ast": "is_pm", "pts": "is_fin_pts", "tpm": "is_fin_tpm"}[stat]
        role = pd.to_numeric(z.get(flag), errors="coerce").fillna(0).to_numpy() == 1
        masks = {
            "all_f3": np.ones(len(z), bool),
            "band35_70": ((ya >= 0.35 - 1e-9) & (ya <= 0.70 + 1e-9)),
            "role": role,
            "high_pace": tp >= thresholds_all["pace_q67"],
            "slow_pace": tp <= thresholds_all["pace_q33"],
            "high_drop": dr >= thresholds_all["drop_q67"],
            "low_drop": dr <= thresholds_all["drop_q33"],
        }
        for mname, _, _ in MODEL_SPECS:
            pc = f"p_{mname}"
            if pc not in z.columns:
                continue
            p = z[pc].to_numpy(float)
            for band, mask in masks.items():
                if int(mask.sum()) < MIN_CELL_N:
                    continue
                cls = [("gid", gid[mask]), ("date", date[mask])]
                for metric in ["brier", "logloss"]:
                    delta = (F.loss_vals(p[mask], y[mask], metric)
                             - F.loss_vals(mid[mask], y[mask], metric))
                    add_delta_test("F3", f"f3_{metric}", "score", stat, "F3", mname, metric,
                                   band, "B1_market_close", delta, cls,
                                   extra=dict(n_dates=int(len(set(date[mask]))),
                                              n_games=int(len(set(gid[mask])))))
        summ = dict(stat=stat, n_legs=int(len(z)), n_games=int(z["gid"].nunique()),
                    n_dates=int(z["sd"].nunique()), n_band35_70=int(masks["band35_70"].sum()),
                    n_role=int(masks["role"].sum()), hit_rate=float(y.mean()),
                    mean_mid=float(mid.mean()), mean_ask=float(ya.mean()),
                    brier_mid=float(np.mean((mid - y) ** 2)),
                    logloss_mid=float(np.mean(F.loss_vals(mid, y, "logloss"))))
        for mname, _, _ in MODEL_SPECS:
            pc = f"p_{mname}"
            if pc in z.columns:
                p = z[pc].to_numpy(float)
                summ[f"brier_{mname}"] = float(np.mean((p - y) ** 2))
                summ[f"logloss_{mname}"] = float(np.mean(F.loss_vals(p, y, "logloss")))
        summaries.append(summ)
        log(f"  F3 {stat}: legs={len(z):,} dates={summ['n_dates']} band35_70={int(masks['band35_70'].sum()):,} "
            f"brier_mid={summ['brier_mid']:.4f} ResRole={summ.get('brier_ResidLogit_role', float('nan')):.4f}")
    return summaries


# ---------------------------------------------------------------------------
# F3 real-ask taker arms + ROI
# ---------------------------------------------------------------------------
def build_taker_arms(f3_m, thresholds_all):
    log("=== building F3 real-ask YES taker arms (exact ceil fee) ===")
    df = f3_m.copy()
    df["ya"] = pd.to_numeric(df["ya"], errors="coerce")
    df["mid_yes"] = pd.to_numeric(df["mid_yes"], errors="coerce")
    df["tp"] = pd.to_numeric(df.get("pace_game_proxy"), errors="coerce")
    df["dr"] = pd.to_numeric(df.get("drop_cov_z"), errors="coerce")
    arms = []

    def _arm(label, sub, stat, model, kind):
        keep = ["ticker", "gid", "sd", "series", "stat", "N", "line", "mid_yes", "ya", "nb", "na", "result"]
        tr = sub[[c for c in keep if c in sub.columns]].copy()
        tr["side"] = "yes"
        tr["price"] = pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float)
        tr["won"] = (sub["result"].astype(str) == "yes").to_numpy(bool)
        tr["model_p"] = pd.to_numeric(sub.get("p_MODEL", sub["mid_yes"]), errors="coerce").to_numpy(float)
        tr = tr[(tr["price"] > 0) & (tr["price"] < 1) & tr["price"].notna()].reset_index(drop=True)
        if len(tr) < MIN_CELL_N:
            return
        arms.append(dict(label=label, trades=tr, stat=stat, series=sub["series"].iloc[0] if len(sub) else "ALL",
                         model=model, kind=kind))

    bands = [("35_70", 0.35, 0.70), ("70_90", 0.70, 0.90), ("35_90", 0.35, 0.90)]
    for bname, lo, hi in bands:
        mk = (df["ya"] >= lo - 1e-9) & (df["ya"] <= hi + 1e-9)
        _arm(f"pure_yes_{bname}_ALL", df[mk], "ALL", "pure", f"pure_{bname}")
        for stat in STATS:
            s = df[mk & (df["stat"] == stat)]
            _arm(f"pure_yes_{bname}_{stat}", s, stat, "pure", f"pure_{bname}")
        # role + regime within 35-70 only
        if bname == "35_70":
            for stat, flag, rname in [("ast", "is_pm", "pm_ast"), ("pts", "is_fin_pts", "fin_pts"),
                                      ("tpm", "is_fin_tpm", "fin_tpm")]:
                fl = pd.to_numeric(df.get(flag), errors="coerce").fillna(0) == 1
                _arm(f"pure_yes_35_70_role_{rname}", df[mk & (df["stat"] == stat) & fl], stat, "pure", "role")
            for cname, cm in [("high_pace", df["tp"] >= thresholds_all["pace_q67"]),
                              ("slow_pace", df["tp"] <= thresholds_all["pace_q33"]),
                              ("high_drop", df["dr"] >= thresholds_all["drop_q67"]),
                              ("low_drop", df["dr"] <= thresholds_all["drop_q33"])]:
                _arm(f"pure_yes_35_70_{cname}", df[mk & cm], "ALL", "pure", cname)
    # model-edge arms on band 35-70 (all + role/regime)
    base35 = (df["ya"] >= 0.35 - 1e-9) & (df["ya"] <= 0.70 + 1e-9)
    fee = taker_fee(df["ya"].to_numpy(float), TAKER)
    for mname, _, _ in MODEL_SPECS:
        pc = f"p_{mname}"
        if pc not in df.columns:
            continue
        p = pd.to_numeric(df[pc], errors="coerce").to_numpy(float)
        edge = p - df["ya"].to_numpy(float) - fee
        for thr in [0.02, 0.05]:
            em = base35.to_numpy() & (edge > thr)
            _arm(f"{mname}_edge{int(thr*100)}_ALL", df[em], "ALL", mname, f"edge{int(thr*100)}")
            for stat in STATS:
                _arm(f"{mname}_edge{int(thr*100)}_{stat}", df[em & (df["stat"] == stat)], stat,
                     mname, f"edge{int(thr*100)}")
    log(f"  taker arms={len(arms)} total_trades={sum(len(a['trades']) for a in arms):,}")
    return arms


def add_taker_tests(arms):
    for arm in arms:
        tr = arm["trades"]
        if len(tr) < MIN_CELL_N:
            continue
        price = tr["price"].to_numpy(float)
        won = tr["won"].to_numpy(bool)
        fee = taker_fee(price, TAKER)
        profit = np.where(won, 1.0 - price, -price) - fee
        cost = price + fee
        for cl_name, cl_col in [("gid", "gid"), ("date", "sd")]:
            br = F.boot_roi(profit, cost, tr[cl_col].astype(str).to_numpy(), seed=F.next_seed())
            TESTS.append(dict(
                id=f"ROI|{arm['label']}|{cl_name}", part="F3", kind="roi", family="f3_roi",
                arm=arm["label"], stat=arm["stat"], series=arm["series"], fold="F3",
                liquidity="taker", model=arm["model"], kind_arm=arm["kind"], cluster=cl_name,
                side="yes", n=int(len(tr)), n_games=int(tr["gid"].nunique()),
                n_dates=int(tr["sd"].nunique()), avg_price=float(price.mean()),
                hit_rate=float(won.mean()), roi=float(profit.sum() / cost.sum()),
                delta=float(profit.sum() / cost.sum()), ci=br["ci"], p_value=br["p_two"],
                p_pos=br["p_pos"], n_clusters=br["n_clusters"],
                profit_sum=float(profit.sum()), cost_sum=float(cost.sum()), status="ok"))


# ---------------------------------------------------------------------------
# RFQ / H29 benchmark
# ---------------------------------------------------------------------------
def run_rfq_benchmark():
    rows = []
    with open(COMBO_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            rows.append(r)
    ratios = []
    nba_ratios = []
    for r in rows:
        if not (r.get("venue") == "Kalshi" or r.get("mode") == "mve_rfq" or r.get("tag") == "real:kalshi_combo"):
            continue
        pa = r.get("prod_ask"); yp = r.get("yes_price")
        try:
            pa = float(pa); yp = float(yp)
        except Exception:
            continue
        if not (pa > 0 and yp > 0):
            continue
        ratio = yp / pa
        ratios.append(ratio)
        txt = json.dumps(r)
        lf = r.get("legs_file")
        if lf and os.path.exists(os.path.join(str(ROOT), lf)):
            try:
                txt += open(os.path.join(str(ROOT), lf), "r", encoding="utf-8").read()[:6000]
            except Exception:
                pass
        if "KXNBA" in txt:
            nba_ratios.append(ratio)

    def stats(arr):
        if not arr:
            return {"n": 0}
        a = np.asarray(arr, float)
        return {"n": int(len(a)), "median": float(np.median(a)), "mean": float(np.mean(a)),
                "p25": float(np.percentile(a, 25)), "p75": float(np.percentile(a, 75)),
                "frac_gt_1": float(np.mean(a > 1.0))}
    out = {"total_kalshi_rows_scanned": int(len(rows)), "all_ratio": stats(ratios),
           "nba_ratio": stats(nba_ratios)}
    h29 = {}
    if H29_JSON.exists():
        try:
            hj = json.loads(H29_JSON.read_text())
            sub = (hj.get("h29_strata") or {}).get("<25x", {})
            surf = ((hj.get("h29_surface") or {}).get("H_M1") or {}).get("surface", [])
            h29 = {"sub25_cut_median": (sub.get("cut") or {}).get("median"),
                   "sub25_cut_ci95": (sub.get("cut") or {}).get("ci95"),
                   "sub25_fill_fair_median": (sub.get("fill_fair") or {}).get("median"),
                   "sub25_n": sub.get("n"),
                   "H_M1_surface_M25": next((p.get("cut") for p in surf if p.get("M") == 25), None),
                   "H_M1_surface_M50": next((p.get("cut") for p in surf if p.get("M") == 50), None),
                   "source": H29_JSON.name}
        except Exception as e:
            h29 = {"error": str(e)}
    log(f"RFQ benchmark: nba_ratio={out['nba_ratio']} h29_sub25={h29.get('sub25_cut_median')}")
    return out, h29


# ---------------------------------------------------------------------------
# Multiplicity / gates / frozen eval / report
# ---------------------------------------------------------------------------
def apply_multiplicity():
    F.TESTS = TESTS
    return F.apply_multiplicity()


def compute_gates(f3_cov, maker_info, h29, pair_meta):
    cov_gate = bool(f3_cov.get("full_f3_coverage_gate", False) and
                    f3_cov.get("settled_et_dates_dec", 0) >= 15 and
                    f3_cov.get("quote_time_log", {}).get("unique_legs", 0) >= 23000)
    def sig(t):
        if t is None:
            return False
        ci = t.get("ci") or [None, None]
        d = t.get("delta"); q = t.get("q_bh")
        return (d is not None and ci[1] is not None and d < 0 and ci[1] < 0
                and q is not None and q <= 0.05)

    prob_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("fold") in ("F1", "F2")
                  and t.get("metric") in ("brier", "logloss")
                  and str(t.get("baseline", "")).startswith("B1") and sig(t)]
    keyf = lambda t: (t.get("part"), t.get("stat"), t.get("model"), t.get("metric"),
                      t.get("band"), t.get("cluster"))
    f1 = {keyf(t): t for t in prob_tests if t.get("fold") == "F1"}
    f2 = {keyf(t): t for t in prob_tests if t.get("fold") == "F2"}
    matched = sorted(set(f1) & set(f2))
    pair_matched = [k for k in matched if k[0] == "pair" and k[2] in ("CopulaGauss", "CopulaGumbel", "EmpLift")]
    leg_matched = [k for k in matched if k[0] == "hist"]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass = []
    for base, d in roi_groups.items():
        def ok(t):
            if t is None:
                return False
            v = t.get("roi"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n") or 0) >= MIN_ROI_N
                    and (t.get("n_dates") or 0) >= 15)
        if ok(d.get("gid")) and ok(d.get("date")):
            roi_pass.append(base)

    mk_groups = {}
    for t in TESTS:
        if t.get("kind") == "maker" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            mk_groups.setdefault(base, {})[t.get("cluster")] = t
    maker_pass = []
    for base, d in mk_groups.items():
        def okm(t):
            if t is None:
                return False
            v = t.get("roi_fill"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n_fill") or 0) >= 20)
        if okm(d.get("gid")) and okm(d.get("date")):
            maker_pass.append(base)

    as_groups = {}
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            as_groups.setdefault(base, {})[t.get("cluster")] = t
    as_pass = [b for b, d in as_groups.items() if sig(d.get("gid")) and sig(d.get("date"))]

    shadow_dates = maker_info.get("shadow_dates", []) if isinstance(maker_info, dict) else []
    maker_15d = bool(maker_pass) and len(shadow_dates) >= 15
    prob_pass = bool(matched)
    h29_cut = h29.get("sub25_cut_median")
    pair_lift_pass = bool(pair_meta.get("lift_exceeds_h29"))
    EDGE = bool(cov_gate and prob_pass and (bool(roi_pass) or maker_15d))
    DEPLOYABLE_FIX = bool(prob_pass or bool(as_pass))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return dict(
        coverage_gate=cov_gate, EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        prob_pass=prob_pass, matched_specs=[list(k) for k in matched[:60]],
        pair_matched_specs=[list(k) for k in pair_matched[:30]],
        leg_matched_specs=[list(k) for k in leg_matched[:30]],
        n_prob_pass_tests=len(prob_tests),
        f3_roi_pass_15d=bool(roi_pass), n_f3_roi_pass_15d=len(roi_pass),
        roi_pass_examples=roi_pass[:15],
        f3_roi_pass_maker=bool(maker_pass), n_f3_roi_pass_maker=len(maker_pass),
        maker_pass_examples=maker_pass[:15], shadow_n_dates=len(shadow_dates),
        as_reduction_pass=bool(as_pass), n_as_pass=len(as_pass),
        as_pass_examples=as_pass[:12],
        h29_sub25_cut=h29_cut, pair_lift_exceeds_h29=pair_lift_pass,
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_market_close "
              "(clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker ROI on 15+ ET-date "
              "Dec-2026 F3 (both clusters, BH q<=0.05) or fill-conditional maker ROI with >=15 shadow "
              "ET dates. DEPLOYABLE_FIX = matched F1&F2 OOS improvement vs B1_market_close or "
              "fill-conditional |Delta_AS| reduction (both clusters, BH q<=0.05). Beating B1_cont "
              "alone never qualifies. Joint-combo tradability also requires copula lift above the "
              "H29 empirical RFQ cut."))


def run_frozen_eval(primary_rows, model_col="p_MODEL"):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    tmp_preds = WORK / "tmp_preds_503.csv"
    tmp_claim = WORK / "tmp_claim_503.json"
    tmp_eval = WORK / "tmp_eval_503.json"
    try:
        if primary_rows is None or len(primary_rows) < 40:
            return fsum, blind_summary
        z = primary_rows.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y_yes"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z[model_col], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": z["sd"].astype(str).to_numpy(),
            "gid": z["game_id"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        pdf = pdf.dropna(subset=["p_market", "p_model"])
        if len(pdf) < 40:
            return fsum, blind_summary
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_preds, index=False)
        cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_preds),
               "--study-id", STUDY, "--variant-id", "FBQ503_PRIMARY_F3_OOS",
               "--family", STEM, "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--stake", "contract", "--no-log", "--out", str(tmp_eval)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(tmp_eval):
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market"]
            fsum["variant"] = "FBQ503_PRIMARY_F3_OOS"
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model",
                                                           "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_preds), "--claimed", str(tmp_claim),
                    "--tol", "0.01", "--min-n", "50", "--liquidity", "taker",
                    "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                       "comparisons", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for p in (tmp_preds, tmp_claim, tmp_eval):
            try:
                os.unlink(p)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def write_report(res, verdict):
    L = []
    A = L.append
    cov = res["coverage"]
    g = res["gates"]; m = res["mult"]
    A("# FBQ-503: NBA Playmaker-AST x Primary-Finisher-PTS/3PM Positive Tail Coupling "
      "Across High-Pace vs Slow-Grind Regimes")
    A(f"Generated: {res['generated_at']} | Seed: {res['seed']} | B={res['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Summary Gates")
    A(f"- **Verdict:** `{verdict}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | "
      f"F3 coverage gate={g['coverage_gate']}")
    A(f"- **Gate detail:** matched F1&F2 OOS prob pass vs B1_market_close={g['prob_pass']} "
      f"(matched specs={len(g['matched_specs'])}, pair specs={len(g['pair_matched_specs'])}, "
      f"leg specs={len(g['leg_matched_specs'])}); F3 taker 15d ROI pass={g['f3_roi_pass_15d']} "
      f"(n={g['n_f3_roi_pass_15d']}); maker pass={g['f3_roi_pass_maker']} "
      f"(shadow dates={g['shadow_n_dates']}); |Delta_AS| reduction pass={g['as_reduction_pass']} (n={g['n_as_pass']}).")
    A(f"- **Multiplicity:** tests={m['n_tests']} (with p={m['n_with_p']}); BH<=0.05={m['n_bh_0_05']}; "
      f"Holm<=0.05={m['n_holm_0_05']}; family BH<=0.05={m['n_family_bh_0_05']}")
    A(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, "
      f"ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}.."
      f"{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, "
      f"settled dates={cov['results_jsonl']['unique_settled_dates']}; settled AST/PTS/3PT legs="
      f"{res['f3_total_legs']:,} over {res['f3_featured_dates']} ET dates; real Kalshi asks only; "
      f"spread<=0.05; exact ceil taker fee; DNP excluded.")
    A(f"- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical real-vig "
      f"consensus_main + odds_hist multi-book >=2 devig; maker sim via maker_fill_simulator.py on "
      f"fbq404_work/shadow_sim.parquet (rows={res['maker'].get('shadow_cache_rows',0)}, "
      f"dates={len(res['maker'].get('shadow_dates',[]))}); raw shadow_quotes.db not touched; "
      f"read-only SQLite ?mode=ro only; no live/API/secrets/bets/git push.")
    A("")
    A("## 1. Data & Fixed Split")
    A("- Inputs: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, `data/nba_factors/player_features.pkl`, "
      "2026-27 raw box JSONs (UTC->America/New_York ET), `data/odds_hist.db` (`?mode=ro`), Dec-2026 "
      "`quote_time_log` + `results.jsonl`, `data/nba_factors/summary_slim/*.json`, 2026-27 Oct-Nov PBP "
      "parquet, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`, `data/real_kalshi_combos.jsonl`.")
    A("- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 real Kalshi asks "
      "(ET slate dates), Nov 28-29 excluded, zero gid overlap.")
    A(f"- Historical real-vig audit (consensus_main): {res['main_audit']}")
    A(f"- Real-vig alt-rung audit (odds_hist): {res['alt_audit']}")
    A(f"- Roles (strictly prior-10 causal, no current-game participation lookahead): "
      f"playmaker = team max prior ast/g; primary finisher PTS = team max prior pts/g (excluding playmaker); "
      f"primary finisher 3PM = team max prior tpm/g (excluding playmaker). Role team-games="
      f"{res['role_meta']['n_team_games']:,}; by season={res['role_meta']['by_season']}.")
    A(f"- Opponent drop-coverage proxy (box/PBP causal prior-10 z composite; no tracking data): "
      f"columns={res['role_meta']['drop_src']}; game pace proxy = mean(team_pace_10, opp_pace_10).")
    A(f"- t2735u creative variables added: {res['t2735u_creative']}")
    A("- Empirical tail dependence: pair = (playmaker AST YES, primary finisher PTS/3PM YES) same team-game; "
      "P(both), lift vs marginal product, P(finisher YES | playmaker YES) - P(finisher YES | playmaker NO), "
      "phi; clustered B=2000 gid/date bootstrap.")
    A("")
    A("## 2. Empirical Tail Dependence (Historical Real-Vig Main-Line Pairs)")
    for name in ["pair_pts", "pair_tpm"]:
        tbl = res["pair_empirical_hist"].get(name, {})
        if not tbl:
            continue
        A(f"### {name}")
        rows = []
        for cell in ["ALL", "high_pace", "slow_pace", "high_drop", "low_drop"]:
            p = tbl.get(cell)
            if not p:
                continue
            rows.append([cell, p.get("n"), fmt(p.get("hit1"), 3), fmt(p.get("hit2"), 3),
                         fmt(p.get("both"), 3), fmt(p.get("prod_marginals"), 3),
                         fmt(p.get("lift"), 3), fmt(p.get("cond_diff"), 4),
                         fmt_ci((p.get("lift_minus_1_gid") or {}).get("ci")),
                         fmt_ci((p.get("cond_diff_gid") or {}).get("ci")),
                         fmt(p.get("phi"), 4)])
        A(md_table(["cell", "n", "hit1", "hit2", "both", "prod", "lift", "cond_diff",
                    "lift-1 CI_gid", "cond_diff CI_gid", "phi"], rows))
        A("")
    A("### F3 Dec-2026 Real-Ask Nearest-50c Pairs (playmaker AST x finisher PTS/3PM)")
    for name, tbl in res["pair_empirical_f3"].items():
        p = tbl.get("ALL")
        if not p:
            continue
        A(f"- **{name}:** n={p.get('n')} games={p.get('n_games')} dates={p.get('n_dates')}; "
          f"hit1={fmt(p.get('hit1'),3)} hit2={fmt(p.get('hit2'),3)} both={fmt(p.get('both'),3)} "
          f"prod_marg={fmt(p.get('prod_marginals'),3)} lift={fmt(p.get('lift'),3)} "
          f"cond_diff={fmt(p.get('cond_diff'),4)} CI_gid={fmt_ci((p.get('cond_diff_gid') or {}).get('ci'))} "
          f"phi={fmt(p.get('phi'),4)}; mean mid-product={fmt(p.get('mean_mkt_prod'),3)} "
          f"mkt_lift={fmt(p.get('mkt_lift'),3)}.")
    A("")
    A("## 3. Historical OOS F1/F2 vs B1_market_close")
    A("### Single-leg alt-rung models (real-vig odds_hist consensus)")
    rows = []
    for s in res["hist_alt_summaries"]:
        rows.append([s["stat"], s["fold"], s["n_train"], s["n_test"], s["n_band35_70"], s["n_role"],
                     fmt(s["hit_rate"], 3), fmt(s["market_brier"]),
                     fmt(s.get("brier_ResidLogit_role")), fmt(s.get("brier_ResidLogit_full")),
                     fmt(s.get("brier_HGB_role")), fmt(s.get("market_logloss")),
                     fmt(s.get("logloss_ResidLogit_role"))])
    A(md_table(["stat", "fold", "n_train", "n_test", "band35_70", "role", "hit", "mkt_brier",
                "ResRole", "ResFull", "HGBrole", "mkt_LL", "ResRole_LL"], rows))
    A("")
    near = sorted([t for t in res["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
                   and t.get("metric") in ("brier", "logloss") and t.get("q_bh") is not None],
                  key=lambda t: t["q_bh"])[:15]
    A("Top historical single-leg tests by q_BH:")
    rows = [[t.get("stat"), t.get("fold"), t.get("model"), t.get("metric"), t.get("band"),
             t.get("cluster"), t.get("n"), fmt(t.get("delta")), fmt_ci(t.get("ci")),
             fmt(t.get("p_value")), fmt(t.get("q_bh"))] for t in near]
    A(md_table(["stat", "fold", "model", "metric", "band", "cluster", "n", "delta", "CI", "p", "q_BH"], rows))
    A("")
    A("### Pair joint copula OOS F1/F2 vs B1_market_close product")
    rows = []
    for name, fo in res["pair_copula_folds"].items():
        for fold, cells in fo.items():
            for cell in ["ALL", "high_pace", "slow_pace", "high_drop", "low_drop"]:
                ce = cells.get(cell)
                if not ce:
                    continue
                for model in ["CopulaGauss", "CopulaGumbel", "EmpLift"]:
                    st = (ce.get("models") or {}).get(model) or {}
                    b = st.get("brier") or {}; l = st.get("logloss") or {}
                    rows.append([name, fold, cell, model, ce.get("n_train"), ce.get("n_test"),
                                 fmt(b.get("delta")), fmt_ci(b.get("ci_gid")),
                                 fmt(l.get("delta")), fmt_ci(l.get("ci_date"))])
    A(md_table(["pair", "fold", "cell", "model", "n_tr", "n_te", "dBrier", "Brier CI_gid",
                "dLL", "LL CI_date"], rows))
    A("")
    A(f"- Matched F1&F2 pass specs vs B1_market_close: {res['gates']['matched_specs'][:20]}")
    A(f"- Pair matched pass specs: {res['gates']['pair_matched_specs'][:20]}")
    A("")
    A("## 4. F3 Dec-2026 Real Kalshi (Real Asks, Exact Ceil Fees)")
    rows = []
    for s in res["f3_summaries"]:
        rows.append([s["stat"], s["n_legs"], s["n_games"], s["n_dates"], s["n_band35_70"], s["n_role"],
                     fmt(s["hit_rate"], 3), fmt(s["mean_ask"], 3), fmt(s["mean_mid"], 3),
                     fmt(s["brier_mid"]), fmt(s.get("brier_ResidLogit_role")),
                     fmt(s.get("brier_HGB_role"))])
    A(md_table(["stat", "legs", "games", "dates", "band35_70", "role", "hit", "ask", "mid",
                "brier_mid", "ResRole", "HGBrole"], rows))
    A("")
    A("### Single-leg real-ask taker arms (top 25 by gid ROI)")
    roi = sorted([t for t in res["tests"] if t.get("kind") == "roi" and t.get("cluster") == "gid"
                  and t.get("roi") is not None], key=lambda t: -t["roi"])[:25]
    rows = [[t["arm"], t["stat"], t["n"], t["n_games"], t["n_dates"], fmt(t["avg_price"], 3),
             fmt(t["hit_rate"], 3), pct(t["roi"]), pct_ci(t["ci"]), fmt(t["p_value"], 4),
             fmt(t["q_bh"], 4)] for t in roi]
    A(md_table(["arm", "stat", "n", "games", "dates", "avg_px", "hit", "ROI", "95% CI (gid)", "p", "q_BH"], rows))
    A("")
    A("### F3 pair joint copula vs B1_market_close product (real Kalshi mids)")
    rows = []
    for name, eo in res["f3_pair_eval"].items():
        for model in ["CopulaGauss", "CopulaGumbel", "EmpLift"]:
            st = (eo.get("models") or {}).get(model) or {}
            b = st.get("brier") or {}; l = st.get("logloss") or {}
            rows.append([name, eo.get("n"), model, fmt(eo.get("fit_rho"), 3),
                         fmt(eo.get("lift_model"), 3), fmt(b.get("delta")), fmt_ci(b.get("ci_gid")),
                         fmt(l.get("delta")), fmt_ci(l.get("ci_date"))])
    A(md_table(["pair", "n", "model", "rho/alpha", "lift_model", "dBrier", "Brier CI_gid",
                "dLL", "LL CI_date"], rows))
    A("")
    A("### RFQ / H29 Haircut Benchmark")
    rfq = res["rfq_benchmark"]; h29 = res["h29"]
    A(f"- Real Kalshi combo `yes_price/prod_ask`: all median={fmt((rfq.get('all_ratio') or {}).get('median'),3)} "
      f"(n={(rfq.get('all_ratio') or {}).get('n')}); NBA-leg median={fmt((rfq.get('nba_ratio') or {}).get('median'),3)} "
      f"(p25={fmt((rfq.get('nba_ratio') or {}).get('p25'),3)}, p75={fmt((rfq.get('nba_ratio') or {}).get('p75'),3)}, "
      f"n={(rfq.get('nba_ratio') or {}).get('n')}).")
    A(f"- H29 empirical RFQ cut (<25x): median={fmt(h29.get('sub25_cut_median'),4)} "
      f"CI95={h29.get('sub25_cut_ci95')}; H_M1 surface M=25 cut={fmt(h29.get('H_M1_surface_M25'),3)}, "
      f"M=50 cut={fmt(h29.get('H_M1_surface_M50'),3)}.")
    A(f"- Modeled F3 alt-rung pair lift vs product (mean model joint / mean market product): "
      f"{res['pair_meta'].get('f3_lifts')}; H29 sub25 cut={fmt(res['pair_meta'].get('h29_cut'),4)}; "
      f"lift_exceeds_h29={res['pair_meta'].get('lift_exceeds_h29')}.")
    A("")
    A("## 5. Maker Fill-Conditional Simulation & Adverse Selection")
    mk = res["maker"]
    A(f"- Shadow cache rows={mk.get('shadow_cache_rows',0)}, dates={len(mk.get('shadow_dates',[]))} "
      f"({', '.join(mk.get('shadow_dates',[])[:5])}...); strict min ask <= L at bid and bid+1c; maker fee "
      f"0.0175 ceil; raw shadow_quotes.db offloaded and not touched.")
    mk_arms = sorted([a for a in mk.get("arms", []) if a.get("n_matched", 0) >= MIN_CELL_N],
                     key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:20]
    if mk_arms:
        rows = [[a["label"], a["n_matched"], a["n_dates"], a.get("fill_bid"),
                 fmt(a.get("fill_rate_bid"), 3), fmt(a.get("y_fill_bid"), 3),
                 fmt(a.get("as_bid"), 4), pct(a.get("roi_fill_bid"), 2)] for a in mk_arms]
        A(md_table(["arm", "n_matched", "dates", "n_fill_bid", "fill_rate", "y_fill", "AS_bid", "ROI_fill"], rows))
    else:
        A("- No maker arm reached minimum matched rows.")
    A(f"- |Delta_AS| reduction pass={g['as_reduction_pass']} (n={g['n_as_pass']}); examples={g['as_pass_examples']}")
    A("")
    A("## 6. Frozen Evaluator / Blind Recompute")
    A(f"- Primary F3 panel: model={res['frozen_evaluator'].get('variant')}, rows={res['frozen_evaluator'].get('preds_rows')}, "
      f"metrics={res['frozen_evaluator'].get('metrics')}; blind_recompute={json.dumps(sanitize(res['blind_recompute']))[:600]}")
    A("")
    A("## 7. Why It Missed / Next Hypothesis")
    A(f"- {res['why_it_missed']}")
    A(f"- Next: {res['next_hypothesis']}")
    A("")
    A("## 8. Limitations")
    for x in res["limitations"]:
        A(f"- {x}")
    A("")
    A("## 9. Artifacts & Compliance")
    A(f"- Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, 5-line summary appended to `MASTER_FINDINGS.md`.")
    A(f"- Frozen evaluator on primary F3 panel: n={res['frozen_evaluator'].get('preds_rows',0)}, "
      f"metrics={res['frozen_evaluator'].get('metrics')}; blind_recompute="
      f"{(res.get('blind_recompute') or {}).get('result','-')}.")
    A("- zero translated_main_fair rows; read-only SQLite ?mode=ro only; ET slate_date joins; Nov 28-29 "
      "excluded; DNP excluded; temp prediction files deleted; no live wiring/bets/APIs/secrets/git push.")
    A("")
    return "\n".join(L)


def append_master_503(res, verdict):
    g = res["gates"]; m = res["mult"]; cov = res["coverage"]
    p1 = (res["pair_copula_folds"].get("pair_pts", {}).get("F1", {}).get("ALL") or {})
    p2 = (res["pair_copula_folds"].get("pair_pts", {}).get("F2", {}).get("ALL") or {})
    b1 = ((p1.get("models") or {}).get("CopulaGauss") or {}).get("brier") or {}
    b2 = ((p2.get("models") or {}).get("CopulaGauss") or {}).get("brier") or {}
    e1 = (res["pair_empirical_hist"].get("pair_pts") or {}).get("ALL") or {}
    e2 = (res["pair_empirical_hist"].get("pair_tpm") or {}).get("ALL") or {}
    best_roi = None
    for t in res["tests"]:
        if t.get("kind") == "roi" and t.get("cluster") == "gid":
            if best_roi is None or (t.get("roi") or -9) > (best_roi.get("roi") or -9):
                best_roi = t
    s1 = (f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); FBQ-503 NBA "
          f"playmaker-AST x primary-finisher PTS/3PM tail coupling; F3 coverage gate={g['coverage_gate']} "
          f"(Dec-2026 quote_time_log legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}; "
          f"settled AST/PTS/3PT legs={res['f3_total_legs']:,} over {res['f3_featured_dates']} ET dates); "
          f"formal tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}.")
    s2 = (f"2. **Empirical tail coupling (real-vig main-line pairs):** pair_pts n={e1.get('n',0)} "
          f"lift={fmt(e1.get('lift'),3)} cond_diff={fmt(e1.get('cond_diff'),4)} phi={fmt(e1.get('phi'),4)}; "
          f"pair_tpm n={e2.get('n',0)} lift={fmt(e2.get('lift'),3)} cond_diff={fmt(e2.get('cond_diff'),4)} "
          f"phi={fmt(e2.get('phi'),4)}; pace/drop strata in report.")
    s3 = (f"3. **OOS vs B1_market_close:** matched F1&F2 Brier/log-loss pass={g['prob_pass']} "
          f"(leg matched={len(g['leg_matched_specs'])}, pair matched={len(g['pair_matched_specs'])}); "
          f"F1 pair_pts CopulaGauss dBrier={fmt(b1.get('delta'))} CI_gid={fmt_ci(b1.get('ci_gid'))}; "
          f"F2 dBrier={fmt(b2.get('delta'))} CI_gid={fmt_ci(b2.get('ci_gid'))}.")
    s4 = (f"4. **F3 real-ask ROI + RFQ/H29 + maker sim:** F3 taker 15d pass={g['f3_roi_pass_15d']} "
          f"(n={g['n_f3_roi_pass_15d']}); best arm (gid)={(best_roi or {}).get('arm')} "
          f"n={(best_roi or {}).get('n')} dates={(best_roi or {}).get('n_dates')} "
          f"ROI={pct((best_roi or {}).get('roi'))} q_BH={fmt((best_roi or {}).get('q_bh'),4)}; "
          f"H29 <25x cut={fmt((res['h29'] or {}).get('sub25_cut_median'),4)} vs modeled F3 pair lifts "
          f"{res['pair_meta'].get('f3_lifts')}; shadow maker rows={res['maker'].get('shadow_nba_yes_rows',0):,} dates={g['shadow_n_dates']}.")
    s5 = (f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this append; "
          f"translated_main_fair used=0; real-vig consensus_main / odds_hist multi-book>=2 / real Kalshi asks; "
          f"ET slate_date joins; Nov 28-29 excluded; DNP excluded; shadow_sim maker sim; "
          f"frozen_evaluator+blind_recompute={((res.get('blind_recompute') or {}).get('result','-'))} with temp dumps deleted; "
          f"read-only SQLite ?mode=ro; no live wiring/API/secrets/bets/git push.")
    lines = [s1, s2, s3, s4, s5]
    marker = "## FBQ-503 verified summary"
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    mre = re.compile(r"\n*## FBQ-503 verified summary\n.*?(?=\n## |\Z)", re.S)
    txt = re.sub(mre, "", txt)
    block = "\n" + marker + "\n" + "\n".join(lines) + "\n"
    MASTER.write_text(txt.rstrip() + "\n" + block, encoding="utf-8")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    for pth in (OUT_MD, OUT_JSON):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSE: git-tracked target exists: {pth}")
    log("FBQ-503 pipeline start")
    f3_raw = load_f3_raw()
    odds = load_odds_alt_consensus()
    fs = load_fs_base()
    fdict = build_feats_ext(fs)
    feats_ext = fdict["feats"]
    roles = fdict["roles"]
    panel = build_hist_alt_panel(fs, odds, feats_ext)
    hm, main_audit = build_hist_main_legs(fs, feats_ext)
    pairs = build_main_pairs(hm)

    # global causal thresholds from all historical data (for F3 stratification)
    allpace = pd.to_numeric(panel.get("pace_game_proxy"), errors="coerce").dropna()
    alldrop = pd.to_numeric(panel.get("drop_cov_z"), errors="coerce").dropna()
    thresholds_all = dict(
        pace_q67=float(allpace.quantile(0.67)), pace_q33=float(allpace.quantile(0.33)),
        drop_q67=float(alldrop.quantile(0.67)), drop_q33=float(alldrop.quantile(0.33)))
    log(f"global causal thresholds: {thresholds_all}")

    # historical alt model eval + final fits
    hist_sums, final_fits = run_hist_alt_eval(panel)

    # empirical tail dependence historical
    pair_emp_hist = pair_empirical_table(pairs, thresholds_all, "hist")
    # empirical formal tests (historical full sample, gid/date clusters)
    for name, eo in pair_emp_hist.items():
        for cell in ["ALL", "high_pace", "slow_pace", "high_drop", "low_drop"]:
            p = eo.get(cell)
            if not p:
                continue
            for kind, field in [("lift_minus_1", "lift_minus_1"), ("cond_diff", "cond_diff")]:
                for cl in ["gid", "date"]:
                    bs = p.get(f"{field}_{cl}") or {}
                    if bs.get("point") is None:
                        continue
                    TESTS.append(dict(
                        id=f"EMP|{name}|HIST|{cell}|{field}|{cl}", part="emp", family="EMP",
                        kind="emp", stat=name, fold="HIST", model="empirical", metric=field,
                        band=cell, cluster=cl, n=int(p.get("n", 0)), delta=bs.get("point"),
                        ci=bs.get("ci"), p_value=bs.get("p_two"), n_clusters=bs.get("n_clusters"),
                        status="ok"))

    # pair copula OOS + final fits
    pair_folds, pair_final_fits = run_pair_copula(pairs, thresholds_all)

    # F3 merge + predictions
    f3_merged = build_f3_merged(f3_raw["legs"], feats_ext)
    f3_parts = {}
    for stat in STATS:
        z = f3_merged[f3_merged["stat"] == stat].copy().reset_index(drop=True)
        if len(z) == 0:
            continue
        preds = predict_stat_models(final_fits.get(stat), z, market_col="mid_yes")
        for k, v in preds.items():
            z[k] = v
        if "p_ResidLogit_role" in z.columns:
            z["p_MODEL"] = z["p_ResidLogit_role"]
        else:
            z["p_MODEL"] = pd.to_numeric(z["mid_yes"], errors="coerce")
        f3_parts[stat] = z
    f3_m = pd.concat([z for z in f3_parts.values()], ignore_index=True) if f3_parts else pd.DataFrame()
    log(f"F3 merged rows={len(f3_m):,} by_stat={f3_m.groupby('stat').size().to_dict() if len(f3_m) else {}}")

    f3_sums = run_f3_scores(f3_m, thresholds_all)

    # F3 pairs + copula eval
    f3_pairs = build_f3_pairs(f3_m)
    pair_emp_f3 = pair_empirical_table(f3_pairs, thresholds_all, "F3")
    f3_pair_eval = {}
    f3_lifts = {}
    for name, pm in f3_pairs.items():
        if pm is None or len(pm) < MIN_CELL_N:
            continue
        fits = pair_final_fits.get(name) or {}
        fit_all = fits.get("ALL") or {}
        y = pm["y11"].to_numpy(float)
        mkt = pm["p_prod"].to_numpy(float)
        gid = pm["gid"].astype(str).to_numpy(); date = pm["date"].astype(str).to_numpy()
        eo = {"n": int(len(pm)), "n_games": int(pm["game_id"].nunique()),
              "n_dates": int(pm["date"].nunique()),
              "fit_rho": (fit_all.get("gauss") or {}).get("rho") if fit_all else None,
              "fit_alpha": (fit_all.get("emplift") or {}).get("alpha") if fit_all else None,
              "models": {}}
        for model in ["CopulaGauss", "CopulaGumbel", "EmpLift"]:
            p = predict_pair_copula(fit_all, pm["p1"], pm["p2"], model) if fit_all else mkt
            st = {}
            for metric in ["brier", "logloss"]:
                dvec = F.loss_vals(p, y, metric) - F.loss_vals(mkt, y, metric)
                bd_g = F.boot_delta(dvec, gid, seed=F.next_seed())
                bd_d = F.boot_delta(dvec, date, seed=F.next_seed())
                st[metric] = dict(delta=float(np.mean(dvec)), ci_gid=bd_g["ci"],
                                  ci_date=bd_d["ci"], p_gid=bd_g["p_two"], p_date=bd_d["p_two"])
                add_delta_test("F3pair", f"f3pair_{metric}", "score", name, "F3", model, metric,
                               "nearest50_pair", "B1_market_close", dvec,
                               [("gid", gid), ("date", date)],
                               extra=dict(n_dates=int(len(set(date))), n_games=int(len(set(gid)))))
            eo["models"][model] = st
        eo["lift_model"] = float(np.mean(predict_pair_copula(fit_all, pm["p1"], pm["p2"], "CopulaGauss")) /
                                 max(np.mean(mkt), 1e-9)) if fit_all else None
        eo["lift_empirical"] = float(y.mean() / max(np.mean(pm["y1"]) * np.mean(pm["y2"]), 1e-9))
        eo["lift_vs_mkt_prod"] = float(y.mean() / max(np.mean(mkt), 1e-9))
        f3_pair_eval[name] = eo
        f3_lifts[name] = dict(lift_model=eo.get("lift_model"),
                              lift_empirical=eo.get("lift_empirical"),
                              lift_vs_mkt_prod=eo.get("lift_vs_mkt_prod"))

    # F3 taker arms + ROI tests
    arms = build_taker_arms(f3_m, thresholds_all)
    add_taker_tests(arms)

    # Maker fill-conditional sim on selected arms
    sel_labels = {"pure_yes_35_70_ALL", "pure_yes_35_70_ast", "pure_yes_35_70_pts",
                  "pure_yes_35_70_tpm", "pure_yes_35_70_high_pace", "pure_yes_35_70_slow_pace",
                  "pure_yes_35_70_high_drop", "pure_yes_35_70_low_drop",
                  "pure_yes_35_70_role_pm_ast", "pure_yes_35_70_role_fin_pts",
                  "pure_yes_35_70_role_fin_tpm",
                  "ResidLogit_role_edge2_ALL", "ResidLogit_role_edge5_ALL",
                  "HGB_role_edge2_ALL", "ResidLogit_full_edge2_ALL"}
    maker_arms = [a for a in arms if a["label"] in sel_labels]
    if not maker_arms:
        maker_arms = arms[:12]
    F.TESTS = TESTS
    F.PROP_SERIES = PROP_SERIES
    maker = F.run_maker_sim(maker_arms)
    try:
        _sh = pd.read_parquet(SHADOW_SIM)
        maker["shadow_nba_yes_rows"] = int(((_sh["sport"] == "NBA") & _sh["series"].isin(PROP_SERIES)).sum())
    except Exception:
        maker["shadow_nba_yes_rows"] = 0

    # multiplicity
    mult = apply_multiplicity()

    # H29 / RFQ
    rfq, h29 = run_rfq_benchmark()
    h29_cut = h29.get("sub25_cut_median")
    lifts = [v.get("lift_model") for v in f3_lifts.values() if v.get("lift_model") is not None]
    lift_max = max(lifts) if lifts else None
    pair_meta = dict(f3_lifts=f3_lifts, h29_cut=h29_cut,
                     lift_exceeds_h29=bool(h29_cut is not None and lift_max is not None and lift_max > h29_cut),
                     max_model_lift=lift_max)

    gates = compute_gates(f3_raw["cov_full"], maker, h29, pair_meta)
    verdict = gates["verdict"]

    # frozen evaluator on primary F3 panel (band 35-70 all stats, ResidLogit_role primary)
    f3p = f3_m.copy()
    f3p["p_B1"] = pd.to_numeric(f3p["mid_yes"], errors="coerce")
    f3p["p_MODEL"] = pd.to_numeric(f3p.get("p_ResidLogit_role", f3p["p_B1"]), errors="coerce")
    ya_p = pd.to_numeric(f3p["ya"], errors="coerce")
    primary_panel = f3p[(ya_p >= 0.35) & (ya_p <= 0.70)].dropna(subset=["p_MODEL", "p_B1"])
    frozen_sum, blind_sum = run_frozen_eval(primary_panel, "p_MODEL")

    # summaries
    f3_total_legs = int(len(f3_m))
    f3_featured_dates = int(f3_m["sd"].nunique()) if len(f3_m) else 0
    role_meta = dict(n_team_games=int(len(roles)),
                     by_season={str(k): int(v) for k, v in roles.groupby("season_label").size().items()},
                     drop_src=["opp_allow_tpa_rate_10", "opp_allow_ast_per_fgm_10",
                               "pbp_three_allowed_rate_10", "pbp_ast_allowed_rate_10"])
    best_arm = None
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("cluster") == "gid":
            if best_arm is None or (t.get("roi") or -9) > (best_arm.get("roi") or -9):
                best_arm = t
    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2") and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    why = (
        f"EDGE={gates['EDGE']} because F3 full coverage gate={gates['coverage_gate']}, "
        f"matched F1&F2 OOS Brier/logloss pass vs B1_market_close={gates['prob_pass']} "
        f"(matched specs={len(gates['matched_specs'])}, leg={len(gates['leg_matched_specs'])}, "
        f"pair={len(gates['pair_matched_specs'])}; BH<=0.05 hist tests={len(hist_pass)}), "
        f"F3 taker 15d positive ROI pass={gates['f3_roi_pass_15d']} (n={gates['n_f3_roi_pass_15d']}), "
        f"maker pass={gates['f3_roi_pass_maker']} (shadow dates={gates['shadow_n_dates']}). "
        f"Empirical tail coupling is positive but small: pair_pts lift={fmt((pair_emp_hist.get('pair_pts') or {}).get('ALL', {}).get('lift'), 3)}, "
        f"pair_tpm lift={fmt((pair_emp_hist.get('pair_tpm') or {}).get('ALL', {}).get('lift'), 3)}; "
        f"F3 modeled pair lifts {pair_meta['f3_lifts']} vs H29 <25x cut={fmt(h29_cut, 4)}; "
        f"lift_exceeds_h29={pair_meta['lift_exceeds_h29']}. Best F3 taker arm (gid): "
        f"{(best_arm or {}).get('arm')} n={(best_arm or {}).get('n')} dates={(best_arm or {}).get('n_dates')} "
        f"ROI={pct((best_arm or {}).get('roi'))} q_BH={fmt((best_arm or {}).get('q_bh'), 4)}.")
    next_h = ("Collect tracking-based drop-coverage and pick-and-roll handler/finisher tags (2026-27 Dec PBP) "
              "and re-test regime-conditional copula lift after H29 RFQ tax; extend maker shadow cache to "
              "15+ ET dates and 3PM/AST ladders before any forward maker claim.")
    limitations = [
        "F3 legs are real Kalshi asks only (spread<=0.05, ask_valid, pregame, nearest T-60 snapshot, exact ceil "
        "taker fee 0.07, DNP/unmatched excluded); Nov 28-29 excluded; ET slate_date = game_start_utc -> "
        "America/New_York; zero translated_main_fair or synthetic fair==ask rows.",
        "Historical alt-rung prices come from odds_hist.db multi-book (>=2 books) devigged closing consensus; "
        "historical main-line pair prices come from fs_parlay_legs consensus_main (real-vig, fair==ask rate 0). "
        "Historical real-vig prices are not executable Kalshi asks; F3 ROI uses real Kalshi asks only.",
        "No shot-location/tracking feed for drop coverage: opponent drop-coverage rate is a causal box/PBP proxy "
        "(allowed 3PA rate, allowed AST/FGM, PBP three/ast allowed rate). Playmaker/finisher roles use strictly "
        "prior trailing-10 box per-game rates (shift by date, DNP rows carry prior values via merge_asof).",
        "Joint alt-rung combo ROI is not claimed from synthetic/combo math: no real Kalshi combo quotes exist for "
        "these specific playmaker-finisher pairs on 15+ dates. Combo tradability is benchmarked against the "
        "empirical H29 <25x RFQ cut and real Kalshi combo yes/prod ratios only.",
        "Maker fill-conditional cache fbq404_work/shadow_sim.parquet covers 10 ET dates (Dec 8-21), so maker arms "
        "cannot satisfy a 15+ ET-date maker EDGE condition; raw shadow_quotes.db was offloaded and not touched.",
        "Bootstrap inference uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity "
        "correction is applied across all formal tests.",
    ]
    result = dict(
        study=STUDY,
        spec=("FBQ-503 NBA playmaker AST x primary-finisher PTS/3PM positive tail coupling across "
              "high-pace vs slow-grind and opponent drop-coverage regimes"),
        generated_at=datetime.now(ET).isoformat(), seed=SEED, bootstrap_B=B_BOOT,
        verdict=verdict, gates=gates, mult=mult, coverage=f3_raw["cov_full"],
        f3_total_legs=f3_total_legs, f3_featured_dates=f3_featured_dates,
        role_meta=role_meta,
        t2735u_creative=MY_CREATIVE,
        alt_audit=odds["audit"], main_audit=main_audit,
        hist_alt_summaries=hist_sums, f3_summaries=f3_sums,
        pair_empirical_hist=pair_emp_hist, pair_empirical_f3=pair_emp_f3,
        pair_copula_folds=pair_folds,
        f3_pair_eval=f3_pair_eval, pair_meta=pair_meta,
        rfq_benchmark=rfq, h29=h29, maker=maker,
        tests=TESTS, frozen_evaluator=frozen_sum, blind_recompute=blind_sum,
        why_it_missed=why, next_hypothesis=next_h, limitations=limitations,
        artifacts=dict(script=f"{STEM}.py", json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1))

    md = write_report(result, verdict)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {STEM}.md and {STEM}.json")
    vr = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
    if vr.returncode == 0:
        append_master_503(result, verdict)
    else:
        log("verify_study_evidence FAILED; not appended:")
        log((vr.stdout + "\n" + vr.stderr)[-2000:])
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq503_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"tests={len(TESTS)} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
