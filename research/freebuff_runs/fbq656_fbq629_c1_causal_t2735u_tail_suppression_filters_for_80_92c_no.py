#!/usr/bin/env python3
"""FBQ-656 / FBQ-629 Child #1: Can Causal t2735u Tail-Suppression Filters
Rescue 80-92c STD NO on Unbiased Dataset B & F3?

Research only. Zero live wiring. Reads local parquet/JSONL/DuckDB read-only.
Writes only under research/freebuff_runs/. All heavy compute in local
NumPy/SciPy/pandas/DuckDB; compact JSON/MD output only.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import time
import unicodedata
import warnings
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-656"
STEM = "fbq656_fbq629_c1_causal_t2735u_tail_suppression_filters_for_80_92c_no"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq656_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

FS_LEGS = HERE / "fs_parlay_legs.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NHL_D = HERE / "fs_nhl_dataset.parquet"
FS_NHL_C = HERE / "fs_nhl_contracts_features.parquet"
FS_NFL_D = HERE / "fs_nfl_dataset.parquet"
FS_NFL_C = HERE / "fs_nfl_contracts_features.parquet"
FS_NCAAB = HERE / "fs_ncaab_features.parquet"
FS_NCAAB_G = HERE / "fs_gbdt_ncaab_games_features.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
RESULTS_SV = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
PF_PKL = ROOT / "data/nba_factors/player_features.pkl"
BOX_DIRS = [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
SUM_DIRS = [ROOT / "data/raw/nba_v2/summary", ROOT / "data/nba_factors/summary_slim"]

H29_CUT = 1.0854
B_BOOT = 2000
SEED = 656629
ET = "America/New_York"
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 30

CANON = ["abs_spread", "blowout_risk", "fatigue", "injury_ramp", "min_decline",
         "min_vol", "usage", "line_z", "prior_under", "pace_slow", "paint_def",
         "shot_paint", "pull_leading"]
GROUPS = {
    "BLOWOUT_SPREAD": ["blowout_risk", "abs_spread", "pull_leading"],
    "FATIGUE_ROAD": ["fatigue"],
    "INJURY_RAMP": ["injury_ramp", "min_decline"],
    "OPP_SLOW_PAINT": ["pace_slow", "paint_def"],
    "T2735U_CREATIVE": ["min_vol", "usage", "line_z", "prior_under", "shot_paint", "min_decline"],
    "COMPOSITE_ALL": CANON,
}
ARM_NAMES = list(GROUPS.keys()) + ["U_" + c for c in CANON]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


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
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


def fee_ceil(p):
    if not (math.isfinite(p) and 0 < p < 1):
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_ceil_arr(p):
    p = np.asarray(p, float)
    out = np.zeros_like(p)
    m = np.isfinite(p) & (p > 0) & (p < 1)
    out[m] = np.ceil(7.0 * p[m] * (1.0 - p[m]) - 1e-12) / 100.0
    return out


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, float), -40, 40)))


def norm_name(s):
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def utc_to_et_date(raw):
    if raw is None:
        return None
    try:
        ts = pd.Timestamp(raw)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        return ts.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def wilson_lo(k, n, z=1.959963984540054):
    if n <= 0:
        return float("nan")
    p = k / n
    den = 1 + z * z / n
    cen = p + z * z / (2 * n)
    rad = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return (cen - rad) / den


def _cluster_boot_sums(vals, codes, B=B_BOOT, seed=SEED):
    codes = np.asarray(codes, int)
    C = int(codes.max()) + 1 if len(codes) else 0
    s = np.bincount(codes, weights=np.asarray(vals, float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    return s[idx].sum(axis=1), C


def boot_rate(y, gid, date, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    out = {"n": int(len(y)), "rate": float(y.mean()) if len(y) else None}
    for nm, raw in [("gid", gid), ("date", date)]:
        cl = pd.factorize(pd.Series(raw).astype(str), sort=False)
        codes, C = np.asarray(cl[0], int), len(cl[1])
        if C < 2:
            out[f"{nm}_ci"] = [out["rate"], out["rate"]]
            continue
        rng = np.random.default_rng(seed + 11 + len(nm))
        s = np.bincount(codes, weights=y, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        idx = rng.integers(0, C, size=(B, C))
        draws = s[idx].sum(1) / np.maximum(cnt[idx].sum(1), 1e-9)
        out[f"{nm}_ci"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    return out


def boot_delta_loss(y, p_mod, p_mkt, gid, date, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    p_mod = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    p_mkt = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    bm = (y - p_mod) ** 2
    bk = (y - p_mkt) ** 2
    lm = -(y * np.log(p_mod) + (1 - y) * np.log(1 - p_mod))
    lk = -(y * np.log(p_mkt) + (1 - y) * np.log(1 - p_mkt))
    out = {"n": int(len(y)), "brier_mod": float(bm.mean()), "brier_mkt": float(bk.mean()),
           "brier_delta": float((bm - bk).mean()), "ll_mod": float(lm.mean()),
           "ll_mkt": float(lk.mean()), "ll_delta": float((lm - lk).mean())}
    for nm, raw in [("gid", gid), ("date", date)]:
        cl = pd.factorize(pd.Series(raw).astype(str), sort=False)
        codes, C = np.asarray(cl[0], int), len(cl[1])
        if C < 2:
            out[f"p_{nm}_brier"] = 0.5
            out[f"p_{nm}_ll"] = 0.5
            out[f"{nm}_brier_ci"] = [out["brier_delta"]] * 2
            out[f"{nm}_ll_ci"] = [out["ll_delta"]] * 2
            continue
        for tag, diff, sd in [("brier", bm - bk, seed + 3), ("ll", lm - lk, seed + 5)]:
            rng = np.random.default_rng(sd + len(nm) * 7)
            s = np.bincount(codes, weights=diff, minlength=C)
            cnt = np.bincount(codes, minlength=C).astype(float)
            idx = rng.integers(0, C, size=(B, C))
            draws = s[idx].sum(1) / np.maximum(cnt[idx].sum(1), 1e-9)
            out[f"{nm}_{tag}_ci"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
            out[f"p_{nm}_{tag}"] = float((np.sum(draws >= 0) + 1) / (B + 1))
    out["p_brier"] = float(max(out["p_gid_brier"], out["p_date_brier"]))
    out["p_ll"] = float(max(out["p_gid_ll"], out["p_date_ll"]))
    return out


def boot_roi(profit, cost, gid, date, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else float("nan")
    out = {"n": int(len(profit)), "roi": roi, "total_profit": float(profit.sum()),
           "total_cost": float(cost.sum())}
    for nm, raw in [("gid", gid), ("date", date)]:
        cl = pd.factorize(pd.Series(raw).astype(str), sort=False)
        codes, C = np.asarray(cl[0], int), len(cl[1])
        if C < 2:
            out[f"{nm}_roi_ci"] = [roi, roi]
            out[f"p_{nm}_roi"] = 0.5
            continue
        rng = np.random.default_rng(seed + 31 + len(nm))
        ps = np.bincount(codes, weights=profit, minlength=C)
        cs = np.bincount(codes, weights=cost, minlength=C)
        idx = rng.integers(0, C, size=(B, C))
        pb = ps[idx].sum(1)
        cb = cs[idx].sum(1)
        draws = pb / np.maximum(cb, 1e-12)
        out[f"{nm}_roi_ci"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        out[f"p_{nm}_roi"] = float((np.sum(draws <= 0) + 1) / (B + 1))
    out["p_roi"] = float(max(out["p_gid_roi"], out["p_date_roi"]))
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0, 1)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.full(n, np.nan)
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


def add_test(tests, **kw):
    kw.setdefault("family", "")
    kw.setdefault("hypothesis", "")
    kw.setdefault("metric", "")
    kw.setdefault("direction", "+")
    kw.setdefault("n", None)
    kw.setdefault("extra", {})
    tests.append(kw)
    return kw


# ---------------- loaders ----------------

def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    dates = set()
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
            if v in ("yes", "no"):
                res[tk] = v
                counts[v] += 1
            elif v == "scalar":
                counts["scalar"] += 1
            else:
                counts["other"] += 1
            ts = r.get("settled") or r.get("fetched_at")
            d = utc_to_et_date(ts)
            if d:
                dates.add(d)
    return res, counts, sorted(dates)


def load_f3_panel(con, res_map):
    log("loading F3 quote_time_log nearest-T60 panel (ET slate_date) ...")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno", rd)
    q = f"""
    WITH base AS (
      SELECT t.*, r.result,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res_yesno r USING(ticker)
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
        AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
            BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
            NOT IN ('11-28','11-29')
    ),
    snap AS (
      SELECT DISTINCT game_key, upper(sport) AS sport, snapshot_id, snapshot_ts_utc, minutes_to_tip,
             row_number() OVER (PARTITION BY game_key, upper(sport)
                 ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) AS rn
      FROM base WHERE minutes_to_tip BETWEEN 5 AND 240
    ),
    picks AS (SELECT game_key, sport, snapshot_id, snapshot_ts_utc FROM snap WHERE rn=1)
    SELECT t.ticker, t.side, upper(t.sport) AS sport, t.series, t.line, t.player, t.team,
           t.game_key, t.game_id, t.snapshot_id, t.snapshot_ts_utc, t.minutes_to_tip,
           t.bid, t.ask, 0.5*(t.bid+t.ask) AS mid, t.model_p, t.yes_p_raw,
           t.main_line_rank, t.proj_minutes, t.injury_status, t.game_start_utc,
           t.sd, t.result
    FROM base t JOIN picks p ON t.game_key=p.game_key AND upper(t.sport)=p.sport
       AND t.snapshot_id=p.snapshot_id AND t.snapshot_ts_utc=p.snapshot_ts_utc
    WHERE t.side IN ('yes','no') AND t.minutes_to_tip>0
    """
    df = con.execute(q).fetchdf()
    if not len(df):
        return df
    df["side"] = df["side"].str.lower()
    df["sport"] = df["sport"].str.upper()
    df["y"] = (df["result"].str.lower() == df["side"].str.lower()).astype(float)
    for c in ["line", "bid", "ask", "mid", "model_p", "yes_p_raw", "minutes_to_tip", "proj_minutes"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    df["date"] = df["sd"].astype(str).str[:10]
    df["gid"] = df["game_key"].astype(str)
    df["game_id"] = df["game_id"].astype(str)
    df["series"] = df["series"].astype(str)
    df["is_prot"] = df["series"].str.upper().str.contains("PROT")
    # game context: main spread/threshold from spread series same snapshot
    sp = df[df["series"].str.upper().str.contains("SPREAD")].copy()
    if len(sp):
        sp["mid_yes"] = sp["mid"]
        sp["is_main_like"] = (sp["mid_yes"] - 0.5).abs() <= 0.18
        gctx = sp.groupby(["game_key", "sport", "snapshot_id"])["line"].agg(
            game_spread_med="median", game_spread_max="max").reset_index()
        gctx["game_abs_spread"] = gctx["game_spread_med"].abs()
        df = df.merge(gctx[["game_key", "sport", "snapshot_id", "game_abs_spread"]],
                      on=["game_key", "sport", "snapshot_id"], how="left")
    else:
        df["game_abs_spread"] = np.nan
    df = df.dropna(subset=["ask", "bid", "line"]).reset_index(drop=True)
    return df


def load_dataset_b(con, res_map):
    log("loading Dataset B forward_tracker (ET slate_date) ...")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_b", rd)
    q = f"""
    WITH raw AS (
      SELECT *, lower(sport) AS sport_l, lower(side) AS side_l,
             row_number() OVER (PARTITION BY ticker, lower(side)
                 ORDER BY coalesce(model_generated, logged_at) DESC) AS rn
      FROM read_json_auto('{FT_LOG}', sample_size=2000)
      WHERE lower(side) IN ('yes','no')
        AND ask IS NOT NULL AND bid IS NOT NULL AND cal_p IS NOT NULL AND model_p IS NOT NULL
        AND TRY_CAST(ask AS DOUBLE)>0 AND TRY_CAST(ask AS DOUBLE)<1
        AND TRY_CAST(bid AS DOUBLE)>0 AND TRY_CAST(cal_p AS DOUBLE)>0 AND TRY_CAST(cal_p AS DOUBLE)<1
        AND TRY_CAST(model_p AS DOUBLE)>0 AND TRY_CAST(model_p AS DOUBLE)<1
    )
    SELECT r.ticker, r.side_l AS side, upper(r.sport_l) AS sport, r.market, r.player, r.team,
           r.game_id, r.teams, r.tip, r.event, r.ticker AS ticker_raw, TRY_CAST(r.threshold AS DOUBLE) AS line,
           TRY_CAST(r.bid AS DOUBLE) AS bid, TRY_CAST(r.ask AS DOUBLE) AS ask,
           0.5*(TRY_CAST(r.bid AS DOUBLE)+TRY_CAST(r.ask AS DOUBLE)) AS mid,
           TRY_CAST(r.cal_p AS DOUBLE) AS cal_p, TRY_CAST(r.model_p AS DOUBLE) AS model_p,
           r.injury, TRY_CAST(r.proj_min AS DOUBLE) AS proj_min,
           timezone('America/New_York', CAST(r.tip AS TIMESTAMPTZ))::DATE AS sd,
           res_b.result
    FROM raw r JOIN res_b USING(ticker)
    WHERE r.rn=1
    """
    df = con.execute(q).fetchdf()
    if not len(df):
        return df
    df["sport"] = df["sport"].replace({"CBB": "NCAAB", "NCAA": "NCAAB"})
    df["series"] = df["ticker"].astype(str).str.split("-").str[0]
    df["is_prot"] = df["series"].str.upper().str.contains("PROT")
    df["y"] = (df["result"].str.lower() == df["side"].str.lower()).astype(float)
    df["date"] = df["sd"].astype(str).str[:10]
    df["gid"] = df["game_id"].astype(str)
    df["game_id"] = df["game_id"].astype(str)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    df["date"] = df["date"].astype(str)
    df = df[~df["date"].str[5:10].isin(list(NOV_EXCL))].copy()
    # game spread context from same game's spread rows
    sp = df[df["series"].str.upper().str.contains("SPREAD")].copy()
    if len(sp):
        gctx = sp.groupby(["game_id"])["line"].agg(game_spread_med="median", game_spread_max="max").reset_index()
        gctx["game_abs_spread"] = gctx["game_spread_med"].abs()
        df = df.merge(gctx[["game_id", "game_abs_spread"]], on="game_id", how="left")
    else:
        df["game_abs_spread"] = np.nan
    return df.reset_index(drop=True)


def load_hist_panel(con):
    log("loading historical real-vig panels (translated_main_fair banned) ...")
    q = f"""
    SELECT leg_id, sport, season, date, gid, entity, player_key, market, side, line,
           ask, fair, hit, alt_dist, price_source, actual,
           f_mean, f_sd, f_z, f_min_mean, f_min_sd, f_pct_min24, f_pct_min20, f_prior_over,
           f_rest_days, f_b2b, f_three_in_four, f_travel, f_tz, f_opp_b2b, f_pace, f_dvp,
           f_blowout, f_blowout_rate, f_n_prior, f_ewm5_stat, f_ewm5_usage, f_target_share,
           f_wopr, f_route, f_snap, f_spread, f_total, f_implied, f_abs_spread, f_rest,
           f_wind, f_temp, f_is_qb, f_is_rb, f_is_wr, f_is_te, f_toi, f_pp_toi, f_pp_share,
           f_shifts, f_rate_prior, f_rate_prior3, f_toi_trend, f_backup, f_close_ml,
           f_close_tot, f_team_gf10, f_team_ga10, f_opp_team_gf10, f_opp_team_ga10,
           f_tempo, f_pred_tempo
    FROM read_parquet('{FS_LEGS}')
    WHERE side='NO' AND price_source IN ('consensus_main','book_contract','book_game_contract')
      AND fair IS NOT NULL AND ask IS NOT NULL AND hit IS NOT NULL
      AND abs(fair-ask)>1e-9
      AND strftime(CAST(date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["sport"] = df["sport"].astype(str).str.upper()
    df["y"] = pd.to_numeric(df["hit"], errors="coerce")
    for c in ["ask", "fair", "line", "actual"] + [x for x in df.columns if x.startswith("f_")]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["y"].isin([0.0, 1.0])].reset_index(drop=True)
    # NBA enrich with fs_nba_base pid + player_features causal cols
    nba = df[df["sport"] == "NBA"].copy()
    if len(nba):
        base = con.execute(f"""
        SELECT gid, player, pid, market, line, stretch, dvp_stat, t_pace, blowout_proxy,
               blowout_sens, rest_days, b2b, three_in_four, travel_miles, tz_shift,
               opp_rest_days, opp_b2b, opp_three_in_four, home, p_pf36, tpa_share
        FROM read_parquet('{FS_NBA}')
        """).fetchdf() if False else None
        bk = con.execute(f"""
        SELECT gid, pid, lower(player) AS pname, market AS bmarket, line AS bline,
               dvp_stat, t_pace AS b_t_pace, blowout_proxy, blowout_sens, rest_days AS b_rest,
               b2b AS b_b2b, three_in_four AS b_three4, travel_miles, tz_shift,
               opp_rest_days, opp_b2b, home
        FROM read_parquet('{FS_NBA}')
        """).fetchdf()
        bk["gid"] = bk["gid"].astype(str)
        bk["bmarket"] = bk["bmarket"].map({"player_points": "pts", "player_rebounds": "reb",
                                           "player_assists": "ast", "player_threes": "tpm"}).fillna(bk["bmarket"])
        nba["pname"] = nba["entity"].map(norm_name)
        nba = nba.merge(bk, left_on=["gid", "pname", "market", "line"],
                        right_on=["gid", "pname", "bmarket", "bline"], how="left")
        # join player_features by gid+pid
        pf = pd.read_pickle(PF_PKL)
        pfcols = ["gid", "pid", "missed_before", "first_back", "games_since_return",
                  "min_ewm10", "prev_min", "t_pull_when_leading", "t_pull_when_trailing",
                  "t_garbage_game", "t_blowout_game", "t_rot10", "t_bench_share",
                  "blowout_sens", "blowout_proxy", "t_pace", "t_def_rtg", "t_opp3pa_rate",
                  "t_blk_rate", "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm",
                  "rest_days", "b2b", "three_in_four", "travel_miles", "tz_shift",
                  "opp_rest_days", "opp_b2b", "opp_three_in_four", "home",
                  "min", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "tov", "p_pf36"] if False else None
        pf = pf[[c for c in pf.columns if c in [
            "gid", "pid", "missed_before", "first_back", "games_since_return", "min_ewm10",
            "prev_min", "t_pull_when_leading", "t_pull_when_trailing", "t_garbage_game",
            "t_blowout_game", "t_rot10", "t_bench_share", "blowout_sens", "t_pace",
            "t_def_rtg", "t_opp3pa_rate", "t_blk_rate", "dvp_posg_pts", "dvp_posg_reb",
            "dvp_posg_ast", "dvp_posg_tpm", "rest_days", "b2b", "three_in_four",
            "travel_miles", "tz_shift", "opp_rest_days", "opp_b2b", "opp_three_in_four", "home",
            "p_pf36", "p_tpa_share", "ot_opp3pa_rate", "ot_blk_rate"]]].copy()
        pf["gid"] = pf["gid"].astype(str)
        pf["pid"] = pf["pid"].astype(str)
        pf = pf.rename(columns={c: "pf_" + c for c in pf.columns if c not in ("gid", "pid")})
        nba["pid"] = nba["pid"].astype(str)
        nba = nba.merge(pf, on=["gid", "pid"], how="left")
        # keep only NBA columns in a dict
        df = pd.concat([df[df["sport"] != "NBA"], nba.drop(columns=["bmarket", "bline"], errors="ignore")],
                       ignore_index=True, sort=False)
    # NHL enrich with fs_nhl_dataset by gid + name + date
    nhl = df[df["sport"] == "NHL"].copy()
    if len(nhl):
        nh = con.execute(f"""
        SELECT gid, lower(player) AS pname, market AS nmarket, line AS nline,
               toi_prior, pp_share_prior, pp_unit_share_prior,
               toi_trend, pp_share_trend, point_rate60_prior3, rest, b2b, three_in_four,
               backup, close_p_ml AS close_ml, close_tot, team_gf10, team_ga10, opp_team_gf10,
               opp_team_ga10, opp_b2b, opp_three_in_four, block_rate, pull_secs, pdo10,
               sh10, shot_minus_goal, opp_block_rate
        FROM read_parquet('{FS_NHL_C}')
        """).fetchdf()
        nh["gid"] = nh["gid"].astype(str)
        nh["pname"] = nh["pname"].map(norm_name)
        nh = nh.drop_duplicates(["gid", "pname", "nmarket", "nline"], keep="last")
        nh = nh.rename(columns={c: "nh_" + c for c in nh.columns if c not in ("gid", "pname", "nmarket", "nline")})
        nhl["pname"] = nhl["entity"].map(norm_name)
        nhl["nmarket"] = nhl["market"].astype(str)
        nhl["nline"] = pd.to_numeric(nhl["line"], errors="coerce")
        nhl = nhl.merge(nh, on=["gid", "pname", "nmarket", "nline"], how="left")
        df = pd.concat([df[df["sport"] != "NHL"], nhl], ignore_index=True, sort=False)
    # NFL enrich with fs_nfl_dataset by gid + player name + date
    nfl = df[df["sport"] == "NFL"].copy()
    if len(nfl):
        nf = con.execute(f"""
        SELECT gid, player_name, date, team_spread, total_line, team_rest, short_week,
               abs_spread, wind_mph, temp_f, route_proxy, target_share, wopr,
               targets_ewm5, carries_ewm5, receiving_yards_ewm5, rushing_yards_ewm5, snap_pct_ewm5
        FROM read_parquet('{FS_NFL_D}')
        """).fetchdf()
        nf["gid"] = nf["gid"].astype(str)
        nf["date"] = nf["date"].astype(str).str[:10]
        nf["pname"] = nf["player_name"].map(norm_name)
        nf = nf.rename(columns={c: "nf_" + c for c in nf.columns if c not in ("gid", "pname", "date")})
        nfl["pname"] = nfl["entity"].map(norm_name)
        nfl = nfl.merge(nf, left_on=["gid", "pname", "date"], right_on=["gid", "pname", "date"], how="left")
        df = pd.concat([df[df["sport"] != "NFL"], nfl], ignore_index=True, sort=False)
    # NCAAB enrich with game features by gid
    ncb = df[df["sport"] == "NCAAB"].copy()
    if len(ncb):
        ng = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) AS gid, home_net, away_net, net_diff, pace_avg,
               home_rest, away_rest, home_b2b, away_b2b, early, neutral,
               home_def, away_def
        FROM read_parquet('{FS_NCAAB_G}')
        """).fetchdf()
        ng["gid"] = ng["gid"].astype(str)
        ng = ng.drop_duplicates("gid")
        ncb = ncb.merge(ng, on="gid", how="left")
        df = pd.concat([df[df["sport"] != "NCAAB"], ncb], ignore_index=True, sort=False)
    return df


# ---------------- canonical features for historical ----------------

def zfill(s, v):
    return pd.to_numeric(s, errors="coerce").fillna(v)


def canonical_hist(df):
    d = df.copy()
    n = len(d)
    sport = d["sport"].astype(str).str.upper().to_numpy()
    def col(name):
        if name in d.columns:
            return pd.to_numeric(d[name], errors="coerce")
        return pd.Series(np.nan, index=d.index, dtype=float)
    # base pieces
    rest = col("f_rest_days")
    rest = rest.fillna(col("f_rest")).fillna(col("b_rest")).fillna(col("nh_rest")).fillna(col("pf_rest_days")).fillna(col("nf_team_rest"))
    b2b = col("f_b2b").fillna(col("b_b2b")).fillna(col("pf_b2b")).fillna(col("nh_b2b")).fillna(col("nf_short_week"))
    three4 = col("f_three_in_four").fillna(col("b_three4")).fillna(col("pf_three_in_four")).fillna(col("nh_three_in_four"))
    tz = col("f_tz").abs().fillna(col("tz_shift").abs()).fillna(col("pf_tz_shift").abs())
    travel = col("f_travel").fillna(col("travel_miles")).fillna(col("pf_travel_miles"))
    home = col("home").fillna(col("pf_home"))
    road = (1.0 - home).clip(0, 1)
    # NCAAB has home_b2b/away_b2b but side unknown; use max
    ncb_b2b = np.maximum(col("home_b2b").fillna(0), col("away_b2b").fillna(0))
    ncb_rest = np.minimum(col("home_rest").fillna(99), col("away_rest").fillna(99))
    b2b = b2b.fillna(ncb_b2b.where(pd.Series(sport == "NCAAB", index=d.index)))
    rest = rest.fillna(ncb_rest.where(pd.Series(sport == "NCAAB", index=d.index)))
    road = road.where(pd.Series(sport != "NHL", index=d.index), 0.0)
    early = col("early").fillna(0)
    d["fatigue"] = ((rest <= 1).astype(float) + b2b.fillna(0) + three4.fillna(0)
                    + 0.5 * road.fillna(0) + early)
    # abs spread
    asp = col("f_abs_spread").abs().fillna(col("f_spread").abs()).fillna(col("nf_abs_spread").abs()).fillna(col("nf_team_spread").abs())
    asp = asp.fillna(col("blowout_proxy").abs())
    nhl_asp = ((col("nh_close_ml") - 0.5).abs() * 2).fillna(
        (col("nh_team_gf10") - col("nh_team_ga10")).abs() / 10.0)
    asp = asp.fillna(nhl_asp.where(pd.Series(sport == "NHL", index=d.index)))
    is_spread = d["market"].astype(str).str.lower().eq("spread")
    ncb_asp = np.where(is_spread, col("line").abs(), col("net_diff").abs() * 3.0)
    ncb_asp = pd.Series(ncb_asp, index=d.index)
    asp = asp.where(~pd.Series(sport == "NCAAB", index=d.index), ncb_asp.fillna(col("line").abs()))
    asp = asp.fillna(col("game_abs_spread"))
    asp = asp.where(~is_spread, col("line").abs())
    d["abs_spread"] = asp
    # blowout risk / pull leading
    bo = col("f_blowout_rate").fillna(col("f_blowout")).fillna(col("blowout_proxy") / 15.0)
    nhl_bo = (col("nh_close_ml") - 0.5).abs() * 2 + (col("nh_team_gf10") - col("nh_team_ga10")).abs() / 10.0
    bo = bo.where(pd.Series(sport != "NHL", index=d.index), nhl_bo)
    ncb_bo = col("net_diff").abs() / 10.0
    bo = bo.where(pd.Series(sport != "NCAAB", index=d.index), ncb_bo.fillna(asp / 12.0))
    bo = bo.fillna(asp / 12.0)
    d["blowout_risk"] = bo
    pull = col("pf_t_garbage_game").fillna(col("f_blowout_rate") * 0.5)
    pull = pull.fillna(bo.where(pd.Series(sport == "NHL", index=d.index)))
    pull = pull.fillna(bo.where(pd.Series(sport == "NCAAB", index=d.index)))
    pull = pull.fillna(asp / 20.0)
    d["pull_leading"] = pull
    # injury ramp from player_features / NHL trends / rest
    nr = pd.Series(0.0, index=d.index)
    pf_ramp = (col("pf_missed_before") >= 5) & (
        (col("pf_first_back") == 1) | (col("pf_games_since_return") <= 3))
    nr = nr.mask(pf_ramp.notna() & pd.Series(sport == "NBA", index=d.index), pf_ramp.astype(float))
    nhl_ramp = (col("nh_toi_trend") < -0.08) | (col("nh_pp_share_trend") < -0.04) | (col("nh_backup") == 1)
    nr = nr.mask((pd.Series(sport == "NHL", index=d.index)) & nhl_ramp.notna(), nhl_ramp.astype(float))
    d["injury_ramp"] = nr
    # minute decline / volatility / usage / shot paint
    nba_decline = col("pf_prev_min") - col("pf_min_ewm10")
    nhl_decline = -(col("nh_toi_trend")).fillna(-col("f_toi_trend"))
    d["min_decline"] = nba_decline.fillna(nhl_decline.where(pd.Series(sport == "NHL", index=d.index)))
    min_vol = col("f_min_sd").abs()
    min_vol = min_vol.fillna(col("nh_pdo10").sub(1).abs() + col("nh_sh10").sub(1).abs())
    d["min_vol"] = min_vol
    usage = col("f_ewm5_usage") / 10.0
    nhl_usage = col("nh_point_rate60_prior3") * col("nh_toi_prior") / 60.0
    usage = usage.where(pd.Series(sport != "NHL", index=d.index), nhl_usage)
    usage = usage.where(pd.Series(sport != "NFL", index=d.index), col("f_target_share") * 100.0)
    d["usage"] = usage
    # line z / prior under
    fmean = col("f_mean"); fsd = col("f_sd")
    nhl_mu = col("nh_point_rate60_prior3") * col("nh_toi_prior") / 60.0
    nhl_sd = np.sqrt(np.maximum(nhl_mu.fillna(0) * 1.5, 0.05))
    mu = fmean.fillna(nhl_mu)
    sd = fsd.fillna(nhl_sd)
    lz = np.where(sd.abs() > 1e-6, (col("line") - mu) / sd, np.nan)
    d["line_z"] = lz
    pu = 1.0 - col("f_prior_over")
    pu = pu.fillna(pd.Series(norm.cdf(np.where(sd.abs() > 1e-6, (col("line") - mu) / sd, 0.0)), index=d.index))
    d["prior_under"] = pu
    # pace slow
    pace = col("f_pace")
    pace = pace.fillna(col("f_tempo")).fillna(col("nf_total_line"))
    pace = pace.where(pd.Series(sport != "NHL", index=d.index),
                      col("nh_close_tot").fillna(col("nh_team_gf10") + col("nh_team_ga10")))
    pace = pace.where(pd.Series(sport != "NCAAB", index=d.index), col("pace_avg"))
    d["pace_slow"] = -pace
    # paint defense (high = opponent concedes 3PA / blocks shots = paint-packing)
    pd_ = -col("dvp_stat")
    pd_ = pd_.fillna(-col("f_dvp"))
    nba_pd = col("pf_ot_opp3pa_rate") + 100.0 * col("pf_ot_blk_rate")
    pd_ = pd_.where(pd.Series(sport != "NBA", index=d.index), nba_pd)
    nhl_pd = -col("nh_opp_team_ga10") + col("nh_opp_block_rate").fillna(0) * 10
    pd_ = pd_.where(pd.Series(sport != "NHL", index=d.index), nhl_pd)
    ncb_pd = -0.5 * (col("home_def") + col("away_def"))
    pd_ = pd_.where(pd.Series(sport != "NCAAB", index=d.index), ncb_pd)
    d["paint_def"] = pd_
    # shot paint
    sp = 1.0 - col("pf_p_tpa_share")
    sp = sp.where(pd.Series(sport != "NHL", index=d.index), -col("nh_pp_share_prior"))
    d["shot_paint"] = sp
    for c in CANON:
        if c not in d.columns:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


# ---------------- NBA box features for F3/B ----------------

def _parse_min(v):
    if v is None:
        return 0.0
    s = str(v).strip()
    if not s or s in ("-", "0"):
        return 0.0
    if ":" in s:
        a, b = s.split(":", 1)
        try:
            return float(a) + float(b) / 60.0
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def _split_made(v):
    try:
        a, b = str(v).split("-")
        return float(a), float(b)
    except Exception:
        return np.nan, np.nan


def build_nba_box():
    cache = WORK / "nba_box_feat.parquet"
    if cache.exists():
        try:
            return pd.read_parquet(cache)
        except Exception:
            pass
    log("building unified NBA box logs (player_features + 2026-27 raw boxes) ...")
    pf = pd.read_pickle(PF_PKL)
    pf = pf[pf["season"].isin([2023, 2024, 2025, 2026])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
    pf["season_label"] = pf["season"].map(smap)
    # player name map from fs_nba_base + raw box
    con = duckdb.connect()
    nm = con.execute(f"SELECT DISTINCT pid, player FROM read_parquet('{FS_NBA}') WHERE pid IS NOT NULL AND player IS NOT NULL").fetchdf()
    con.close()
    pid2name = {str(r.pid): r.player for r in nm.itertuples(index=False)}
    cols = ["gid", "pid", "team", "opp", "posg", "starter", "dnp", "min", "pts", "reb", "ast",
            "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "pf", "pm",
            "date", "season_label", "home"]
    for c in cols:
        if c not in pf.columns:
            pf[c] = np.nan
    pf = pf[cols].rename(columns={"date": "date_et"})
    pf["name"] = pf["pid"].astype(str).map(pid2name)
    # raw box files 2026-27
    files = {}
    for d in BOX_DIRS:
        for f in sorted(glob.glob(str(Path(d) / "*.json"))):
            gid = Path(f).stem
            if gid not in files:
                files[gid] = f
    rows = []
    for gid, f in files.items():
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date_et = utc_to_et_date(o.get("date"))
        if not date_et:
            continue
        abbrevs = []
        for t in o.get("teams", []) or []:
            ab = (t.get("team") or {}).get("abbreviation")
            if ab and ab not in abbrevs:
                abbrevs.append(ab)
        if len(abbrevs) < 2:
            for pteam in o.get("players", []) or []:
                ab = (pteam.get("team") or {}).get("abbreviation")
                if ab and ab not in abbrevs:
                    abbrevs.append(ab)
        home_ab = None
        try:
            comps = (o.get("header", {}) or {}).get("competitions", [{}])[0].get("competitors", []) or o.get("competitors", []) or []
            for c in comps:
                if c.get("homeAway") == "home":
                    home_ab = (c.get("team") or {}).get("abbreviation")
                elif home_ab is None and c.get("isHome"):
                    home_ab = (c.get("team") or {}).get("abbreviation")
        except Exception:
            pass
        for tb in o.get("players", []) or []:
            team = (tb.get("team") or {}).get("abbreviation")
            if not team:
                continue
            opp = [x for x in abbrevs if x != team]
            opp = opp[0] if opp else None
            if not tb.get("statistics"):
                continue
            st = tb["statistics"][0]
            names = st.get("names") or []
            idx = {n: i for i, n in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete") or {}
                pid = str(ath.get("id", ""))
                name = ath.get("displayName") or ""
                if not pid or not name:
                    continue
                pos = ((ath.get("position") or {}).get("abbreviation") or "").upper()[:1]
                if pos not in ("G", "F", "C"):
                    pos = "F"
                dnp = 1 if (a.get("didNotPlay") or a.get("stats") is None) else 0
                sv = a.get("stats") or []
                rec = dict(gid=str(gid), pid=pid, team=team, opp=opp, posg=pos,
                           starter=1 if a.get("starter") else 0, dnp=dnp, min=0.0, pts=0.0,
                           reb=0.0, ast=0.0, tov=0.0, stl=0.0, blk=0.0, fgm=0.0, fga=0.0,
                           tpm=0.0, tpa=0.0, ftm=0.0, fta=0.0, oreb=0.0, dreb=0.0, pf=0.0, pm=0.0,
                           date_et=date_et, season_label="2026-27", name=name,
                           home=(1.0 if (home_ab is not None and team == home_ab) else (0.0 if home_ab else np.nan)))
                if not dnp and len(sv) > 0:
                    def gv(nm_, j):
                        i = idx.get(nm_, j)
                        return sv[i] if i < len(sv) else None
                    rec["min"] = _parse_min(gv("MIN", 0))
                    rec["pts"] = float(gv("PTS", 1) or 0)
                    fgm, fga = _split_made(gv("FG", 2))
                    tpm, tpa = _split_made(gv("3PT", 3))
                    ftm, fta = _split_made(gv("FT", 4))
                    rec.update(reb=float(gv("REB", 5) or 0), ast=float(gv("AST", 6) or 0),
                               tov=float(gv("TO", 7) or 0), stl=float(gv("STL", 8) or 0),
                               blk=float(gv("BLK", 9) or 0), oreb=float(gv("OREB", 10) or 0),
                               dreb=float(gv("DREB", 11) or 0), pf=float(gv("PF", 12) or 0),
                               pm=float(gv("+/-", 13) or 0), fgm=fgm, fga=fga, tpm=tpm,
                               tpa=tpa, ftm=ftm, fta=fta)
                    rec["min"] = 0.0 if not np.isfinite(rec["min"]) else rec["min"]
                    if rec["min"] <= 0:
                        rec["dnp"] = 1
                rows.append(rec)
    bx = pd.DataFrame(rows) if rows else pd.DataFrame(columns=pf.columns)
    allb = pd.concat([pf, bx], ignore_index=True, sort=False)
    for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "oreb", "dreb", "pf", "pm", "home"]:
        allb[c] = pd.to_numeric(allb[c], errors="coerce").fillna(0.0)
    allb["dnp"] = pd.to_numeric(allb["dnp"], errors="coerce").fillna(0).astype(int)
    allb.loc[allb["min"] <= 0, "dnp"] = 1
    allb["gid"] = allb["gid"].astype(str)
    allb["pid"] = allb["pid"].astype(str)
    allb["team"] = allb["team"].astype(str)
    allb["opp"] = allb["opp"].astype(str)
    allb["date_et"] = allb["date_et"].astype(str).str[:10]
    allb["nk"] = allb["name"].map(norm_name)
    allb = allb[(allb["date_et"].notna()) & (allb["gid"].notna()) & (allb["nk"].astype(str).str.len() > 0)].copy()
    allb = allb.drop_duplicates(["gid", "pid"], keep="first")
    allb = allb.sort_values(["date_et", "gid"]).reset_index(drop=True)
    # team-game aggregates
    pl = allb[(allb["dnp"] == 0) & (allb["min"] > 0)].copy()
    pl["min_c"] = pl["min"].clip(lower=1.0)
    pl["usage_raw"] = (pl["fga"] + 0.44 * pl["fta"] + pl["tov"]) / pl["min_c"]
    pl["paint_share"] = (pl["fga"] - pl["tpa"]).clip(lower=0) / pl["fga"].clip(lower=1.0)
    tg = pl.groupby(["gid", "date_et", "team", "opp"], as_index=False).agg(
        t_pts=("pts", "sum"), t_fgm=("fgm", "sum"), t_fga=("fga", "sum"), t_tpm=("tpm", "sum"),
        t_tpa=("tpa", "sum"), t_fta=("fta", "sum"), t_tov=("tov", "sum"), t_oreb=("oreb", "sum"),
        t_dreb=("dreb", "sum"), t_blk=("blk", "sum"), t_min=("min", "sum"), t_usage=("usage_raw", "sum"))
    tg["t_poss"] = tg["t_fga"] + 0.44 * tg["t_fta"] - tg["t_oreb"] + tg["t_tov"]
    tg["t_pace"] = 48.0 * tg["t_poss"] / (tg["t_min"] / 5.0).clip(lower=1.0)
    tg["t_paint_share"] = (tg["t_fga"] - tg["t_tpa"]).clip(lower=0) / tg["t_fga"].clip(lower=1.0)
    tg["t_tpa_rate"] = tg["t_tpa"] / tg["t_fga"].clip(lower=1.0)
    tg["t_blk_rate"] = tg["t_blk"] / tg["t_poss"].clip(lower=1.0)
    tg["t_pts100"] = 100.0 * tg["t_pts"] / tg["t_poss"].clip(lower=1.0)
    # merge opponent score for margin
    opp = tg[["gid", "team", "t_pts", "t_poss"]].rename(columns={"team": "opp", "t_pts": "o_pts", "t_poss": "o_poss"})
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    tg["margin"] = tg["t_pts"] - tg["o_pts"]
    tg["abs_margin"] = tg["margin"].abs()
    tg["blowout_game"] = (tg["abs_margin"] >= 15).astype(float)
    tg["def_rtg"] = 100.0 * tg["o_pts"] / tg["t_poss"].clip(lower=1.0)
    tg["home"] = allb.groupby(["gid", "team"])["home"].first().reset_index()["home"] if False else np.nan
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    # team rolling prior 10
    tr = tg.copy()
    opp2 = tr[["gid", "team", "t_pace", "t_tpa_rate", "t_paint_share", "t_blk_rate", "def_rtg", "abs_margin", "blowout_game"]].rename(
        columns={"team": "opp", "t_pace": "opp_pace", "t_tpa_rate": "opp_allow_3pa_rate",
                 "t_paint_share": "opp_allow_paint_share", "t_blk_rate": "opp_block_rate",
                 "def_rtg": "opp_def_rtg", "abs_margin": "opp_abs_margin", "blowout_game": "opp_blowout_game"})
    tr = tr.merge(opp2, on=["gid", "opp"], how="left")
    tr = tr.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    gtr = tr.groupby("team", sort=False)
    tr["t_def_allow_3pa"] = pd.to_numeric(tr["opp_allow_3pa_rate"], errors="coerce")
    tr["t_def_allow_paint"] = pd.to_numeric(tr["opp_allow_paint_share"], errors="coerce")
    roll_cols = ["t_pace", "t_pts100", "def_rtg", "abs_margin", "blowout_game", "t_oreb",
                 "t_tpa_rate", "t_paint_share", "opp_allow_3pa_rate", "opp_allow_paint_share",
                 "opp_block_rate", "opp_def_rtg", "opp_pace", "t_def_allow_3pa", "t_def_allow_paint"]
    for c in roll_cols:
        if c not in tr.columns:
            tr[c] = 0.0
        tr[c] = pd.to_numeric(tr[c], errors="coerce")
        tr[c + "_10"] = gtr[c].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    oppd = tr[["gid", "team", "t_def_allow_3pa_10", "t_def_allow_paint_10"]].rename(
        columns={"team": "opp", "t_def_allow_3pa_10": "opp_def_allow_3pa_10",
                 "t_def_allow_paint_10": "opp_def_allow_paint_10"})
    tr = tr.merge(oppd, on=["gid", "opp"], how="left")
    trk = tr[["gid", "team", "t_pace_10", "t_pts100_10", "def_rtg_10", "abs_margin_10",
              "blowout_game_10", "opp_allow_3pa_rate_10", "opp_allow_paint_share_10",
              "opp_block_rate_10", "opp_def_rtg_10", "opp_pace_10",
              "opp_def_allow_3pa_10", "opp_def_allow_paint_10"]].copy()
    trk = trk.rename(columns={"t_pace_10": "team_pace_10", "def_rtg_10": "team_def_rtg_10",
                              "abs_margin_10": "team_abs_margin_10", "blowout_game_10": "team_blowout_rate_10",
                              "t_pts100_10": "team_pts100_10"})
    # team schedule (prior dates)
    sched_rows = []
    tg_all = allb[["gid", "date_et", "team", "opp"]].drop_duplicates(["gid", "team"]).copy()
    tg_all["date_dt"] = pd.to_datetime(tg_all["date_et"], errors="coerce")
    for team, g in tg_all.sort_values(["team", "date_dt", "gid"]).groupby("team", sort=False):
        g = g.reset_index(drop=True)
        dates = g["date_dt"].to_numpy()
        for i in range(len(g)):
            d = dates[i]
            rest = float((d - dates[i - 1]) / np.timedelta64(1, "D")) if i > 0 and pd.notna(dates[i - 1]) and pd.notna(d) else np.nan
            prior = dates[:i]
            g3 = float(np.sum((d - prior) <= np.timedelta64(3, "D"))) if i > 0 and pd.notna(d) else np.nan
            gl7 = float(np.sum((d - prior) < np.timedelta64(7, "D"))) if i > 0 and pd.notna(d) else np.nan
            sched_rows.append(dict(gid=g.loc[i, "gid"], team=team, team_rest_days=rest,
                                   team_b2b=1.0 if (np.isfinite(rest) and rest <= 1.0) else 0.0,
                                   team_three_in_four=1.0 if (np.isfinite(g3) and g3 >= 3) else 0.0,
                                   team_games_last7=gl7))
    sched = pd.DataFrame(sched_rows)
    # PBP summary garbage share 2026-27 if files exist
    pbp_rows = []
    seen = set()
    for d_ in SUM_DIRS:
        for f in sorted(glob.glob(str(Path(d_) / "*.json"))):
            gid = Path(f).stem
            if gid in seen:
                continue
            seen.add(gid)
            try:
                o = json.load(open(f, encoding="utf-8"))
            except Exception:
                continue
            date_et = utc_to_et_date(o.get("date"))
            if not date_et or date_et < "2026-09-01":
                continue
            plays = o.get("plays") or []
            if not plays:
                continue
            team_map = {}
            for c in o.get("competitors", []) or []:
                if c.get("id") and c.get("abbr"):
                    team_map[str(c["id"])] = c["abbr"]
            if not team_map:
                try:
                    for c in (o.get("header", {}) or {}).get("competitions", [{}])[0].get("competitors", []) or []:
                        cid = c.get("id"); ab = (c.get("team") or {}).get("abbreviation")
                        if cid and ab:
                            team_map[str(cid)] = ab
                except Exception:
                    pass
            garb = {ab: 0 for ab in team_map.values()}
            tot = {ab: 0 for ab in team_map.values()}
            for x in plays:
                if "period" in x and isinstance(x["period"], dict):
                    pnum = int((x["period"] or {}).get("number") or 1)
                    h = x.get("homeScore", 0); a = x.get("awayScore", 0)
                    tid = (x.get("team") or {}).get("id")
                else:
                    pnum = int(x.get("p") or 1); h = x.get("h", 0); a = x.get("a", 0); tid = x.get("tm")
                ab = team_map.get(str(tid))
                if not ab:
                    continue
                tot[ab] += 1
                try:
                    hh = int(h); aa = int(a)
                    if pnum >= 4 and abs(hh - aa) >= 15:
                        garb[ab] += 1
                except Exception:
                    pass
            for ab in tot:
                pbp_rows.append(dict(gid=gid, team=ab, pbp_garbage_share=garb[ab] / max(1, tot[ab]), date_et=date_et))
    pbp = pd.DataFrame(pbp_rows)
    if len(pbp):
        pbp = pbp.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
        pbp["pbp_garbage_share_prior10"] = pbp.groupby("team")["pbp_garbage_share"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
        pbp_k = pbp.drop_duplicates(["gid", "team"])[["gid", "team", "pbp_garbage_share_prior10"]]
    else:
        pbp_k = pd.DataFrame(columns=["gid", "team", "pbp_garbage_share_prior10"])
    # player prior rolling features
    p = allb[(allb["dnp"] == 0) & (allb["min"] > 0)].sort_values(["pid", "date_et", "gid"]).copy()
    p["min_c"] = p["min"].clip(lower=1.0)
    p["usage"] = (p["fga"] + 0.44 * p["fta"] + p["tov"]) / p["min_c"]
    p["paint_share"] = (p["fga"] - p["tpa"]).clip(lower=0) / p["fga"].clip(lower=1.0)
    p["pts36"] = 36.0 * p["pts"] / p["min_c"]
    gp = p.groupby("pid", sort=False)
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "tov", "usage", "paint_share"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
        for w in (5, 10, 20):
            p[f"{c}_m{w}"] = gp[c].transform(lambda x, w=w: x.shift(1).rolling(w, min_periods=2).mean())
    for c in ["pts", "reb", "ast", "tpm", "min"]:
        p[f"{c}_sd10"] = gp[c].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std())
    p["n_prior_games"] = gp.cumcount()
    p["date_ord"] = pd.to_datetime(p["date_et"], errors="coerce").map(lambda d: d.toordinal() if pd.notna(d) else np.nan)
    p["p_rest_days"] = (p["date_ord"] - gp["date_ord"].shift(1)).clip(lower=0)
    p["p_b2b"] = (p["p_rest_days"] <= 1.0).astype(float)
    # team game index & missed/ramp
    tg_order = tg_all.sort_values(["team", "date_dt", "gid"]).copy()
    tg_order["tg_idx"] = tg_order.groupby("team", sort=False).cumcount()
    gi = tg_order.set_index(["team", "gid"])["tg_idx"].to_dict()
    p["tg_idx"] = [gi.get((tm, gd), -1) for tm, gd in zip(p["team"], p["gid"])]
    p = p.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    gaps = np.zeros(len(p)); ramps = np.zeros(len(p))
    for pid, idx in p.groupby("pid", sort=False).groups.items():
        ix = np.asarray(list(idx))
        prev_idx = None; prev_team = None; ramp = 0
        for j in ix:
            ci = p.at[j, "tg_idx"]; ct = p.at[j, "team"]
            if prev_idx is None or ct != prev_team or ci < 0 or prev_idx < 0:
                gap = 0.0; ramp = 0
            else:
                gap = float(ci - prev_idx - 1)
                if gap >= 5:
                    ramp = 1
                elif ramp in (1, 2) and gap <= 0:
                    ramp += 1
                else:
                    ramp = 0
            gaps[j] = max(gap, 0.0); ramps[j] = float(ramp)
            prev_idx = ci; prev_team = ct
    p["missed_prior"] = gaps
    p["ramp_pos"] = ramps
    p["first_back"] = (p["ramp_pos"] == 1).astype(float)
    p["games_since_return_ramp"] = np.where((p["ramp_pos"] >= 1) & (p["ramp_pos"] <= 3), p["ramp_pos"], 0)
    p["min_trend"] = p["min_m5"] - p["min_m20"]
    p["min_vol"] = p["min_sd10"]
    p["min_decline"] = -p["min_trend"]
    p["usage_prior"] = p["usage_m10"]
    p["paint_prior"] = p["paint_share_m10"]
    # merge team features into player rows
    p = p.merge(trk, on=["gid", "team"], how="left")
    p = p.merge(pbp_k, on=["gid", "team"], how="left")
    p = p.merge(sched, on=["gid", "team"], how="left")
    # final stat prior mean/sd columns for each stat
    for st in ["pts", "reb", "ast", "tpm"]:
        p[f"prior_mean_{st}"] = p[f"{st}_m20"].fillna(p[f"{st}_m5"])
        p[f"prior_sd_{st}"] = p[f"{st}_sd10"].fillna(np.sqrt(np.maximum(p[f"prior_mean_{st}"], 0.1) * 1.5))
    p["player_nk"] = p["nk"]
    out = p[["gid", "pid", "date_et", "player_nk", "team", "opp", "min", "min_m10", "min_sd10",
             "min_trend", "min_decline", "min_vol", "usage_prior", "paint_prior", "n_prior_games",
             "p_rest_days", "p_b2b", "missed_prior", "first_back", "games_since_return_ramp",
             "prior_mean_pts", "prior_sd_pts", "prior_mean_reb", "prior_sd_reb",
             "prior_mean_ast", "prior_sd_ast", "prior_mean_tpm", "prior_sd_tpm",
             "team_pace_10", "team_pts100_10", "team_def_rtg_10", "team_abs_margin_10",
             "team_blowout_rate_10", "opp_allow_3pa_rate_10", "opp_allow_paint_share_10",
             "opp_block_rate_10", "opp_def_rtg_10", "opp_pace_10",
             "opp_def_allow_3pa_10", "opp_def_allow_paint_10", "pbp_garbage_share_prior10",
             "team_rest_days", "team_b2b", "team_three_in_four", "team_games_last7", "home"]].copy()
    out["date_et"] = out["date_et"].astype(str)
    out = out.sort_values(["player_nk", "date_et", "gid"]).reset_index(drop=True)
    WORK.mkdir(parents=True, exist_ok=True)
    out.to_parquet(cache, index=False)
    log(f"NBA box features rows={len(out):,}, players={out['player_nk'].nunique():,}, max_date={out['date_et'].max()}")
    return out


def attach_nba_features(legs, box_feat):
    """Attach prior NBA box/team features to NO legs (NBA player props) by player_nk + date asof."""
    if not len(legs):
        return legs
    d = legs.copy()
    d["player_nk"] = d["player"].map(norm_name)
    d["date_dt"] = pd.to_datetime(d["date"], errors="coerce")
    series_map = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
    market_map = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
    if "market" in d.columns:
        d["stat"] = d["market"].astype(str).str.lower().map(market_map).fillna(d["series"].map(series_map))
    else:
        d["stat"] = d["series"].map(series_map)
    bf = box_feat.copy()
    bf["date_dt"] = pd.to_datetime(bf["date_et"], errors="coerce")
    bf = bf.drop(columns=["gid", "team", "opp", "pid"], errors="ignore").drop_duplicates(["player_nk", "date_dt"], keep="last")
    bf = bf.sort_values("date_dt").reset_index(drop=True)
    d = d.sort_values("date_dt").reset_index(drop=True)
    out = pd.merge_asof(d, bf, on="date_dt", by="player_nk", direction="backward", allow_exact_matches=True)
    stat = out.get("stat", pd.Series("pts", index=out.index)).astype(str)
    pm = np.full(len(out), np.nan, dtype=float)
    ps = np.full(len(out), np.nan, dtype=float)
    for st in ("pts", "reb", "ast", "tpm"):
        mm = (stat == st).to_numpy()
        if "prior_mean_" + st in out.columns:
            pm[mm] = pd.to_numeric(out.loc[mm, "prior_mean_" + st], errors="coerce").to_numpy(float)
            ps[mm] = pd.to_numeric(out.loc[mm, "prior_sd_" + st], errors="coerce").to_numpy(float)
    ps = np.where(np.isfinite(ps) & (ps > 0.05), ps, np.sqrt(np.maximum(np.nan_to_num(pm, nan=0.0), 0.1) * 1.5))
    line = pd.to_numeric(out.get("line"), errors="coerce").to_numpy(float)
    out["prior_mean"] = pm
    out["prior_sd"] = ps
    z = np.where(np.isfinite(ps) & (ps > 1e-6), (line - pm) / ps, np.nan)
    out["line_z"] = z
    out["prior_under"] = np.where(np.isfinite(z), norm.cdf(np.nan_to_num(z, nan=0.0)), np.nan)
    out["abs_spread"] = pd.to_numeric(out.get("game_abs_spread", np.nan), errors="coerce") if "game_abs_spread" in out.columns else pd.Series(np.nan, index=out.index)
    out["abs_spread"] = out["abs_spread"].fillna(pd.to_numeric(out.get("team_abs_margin_10", np.nan), errors="coerce") if "team_abs_margin_10" in out.columns else np.nan)
    br = pd.to_numeric(out.get("team_blowout_rate_10", np.nan), errors="coerce") if "team_blowout_rate_10" in out.columns else pd.Series(np.nan, index=out.index)
    out["blowout_risk"] = br.fillna(0.2)
    pmn = pd.to_numeric(out.get("proj_minutes", np.nan), errors="coerce") if "proj_minutes" in out.columns else pd.Series(np.nan, index=out.index)
    if "proj_min" in out.columns:
        pmn = pmn.fillna(pd.to_numeric(out["proj_min"], errors="coerce"))
    out["proj_min"] = pmn
    rest = pd.to_numeric(out.get("team_rest_days", np.nan), errors="coerce") if "team_rest_days" in out.columns else pd.Series(np.nan, index=out.index)
    b2b = pd.to_numeric(out.get("team_b2b", np.nan), errors="coerce") if "team_b2b" in out.columns else pd.Series(np.nan, index=out.index)
    t34 = pd.to_numeric(out.get("team_three_in_four", np.nan), errors="coerce") if "team_three_in_four" in out.columns else pd.Series(np.nan, index=out.index)
    homev = pd.to_numeric(out.get("home", np.nan), errors="coerce") if "home" in out.columns else pd.Series(np.nan, index=out.index)
    out["fatigue"] = ((rest <= 1).astype(float) + b2b.fillna(0) + t34.fillna(0)
                      + 0.5 * (1.0 - homev).clip(0, 1).fillna(0))
    missed = pd.to_numeric(out.get("missed_prior", 0), errors="coerce").fillna(0) if "missed_prior" in out.columns else pd.Series(0.0, index=out.index)
    ramp = pd.to_numeric(out.get("games_since_return_ramp", 0), errors="coerce").fillna(0) if "games_since_return_ramp" in out.columns else pd.Series(0.0, index=out.index)
    inj_box = ((missed >= 5) & (ramp > 0) & (ramp <= 3)).astype(float)
    minm10 = pd.to_numeric(out.get("min_m10", np.nan), errors="coerce") if "min_m10" in out.columns else pd.Series(np.nan, index=out.index)
    proj_gap = pmn - minm10
    inj_proj = (pmn.notna() & (proj_gap < -4.0)).astype(float)
    out["injury_ramp"] = np.maximum(inj_box, inj_proj)
    out["min_decline"] = pd.to_numeric(out.get("min_decline", np.nan), errors="coerce") if "min_decline" in out.columns else np.nan
    out["min_vol"] = pd.to_numeric(out.get("min_vol", np.nan), errors="coerce") if "min_vol" in out.columns else np.nan
    out["usage"] = pd.to_numeric(out.get("usage_prior", np.nan), errors="coerce") if "usage_prior" in out.columns else np.nan
    opp_pace = pd.to_numeric(out.get("opp_pace_10", np.nan), errors="coerce") if "opp_pace_10" in out.columns else pd.Series(np.nan, index=out.index)
    team_pace = pd.to_numeric(out.get("team_pace_10", np.nan), errors="coerce") if "team_pace_10" in out.columns else pd.Series(np.nan, index=out.index)
    out["pace_slow"] = (-opp_pace).fillna(-team_pace)
    a3 = pd.to_numeric(out.get("opp_def_allow_3pa_10", np.nan), errors="coerce") if "opp_def_allow_3pa_10" in out.columns else pd.Series(np.nan, index=out.index)
    if a3.isna().all() and "opp_allow_3pa_rate_10" in out.columns:
        a3 = pd.to_numeric(out.get("opp_allow_3pa_rate_10", np.nan), errors="coerce")
    blk = pd.to_numeric(out.get("opp_block_rate_10", np.nan), errors="coerce") if "opp_block_rate_10" in out.columns else pd.Series(np.nan, index=out.index)
    out["paint_def"] = 100.0 * a3 + 100.0 * blk
    out["shot_paint"] = pd.to_numeric(out.get("paint_prior", np.nan), errors="coerce") if "paint_prior" in out.columns else pd.Series(np.nan, index=out.index)
    garb = pd.to_numeric(out.get("pbp_garbage_share_prior10", np.nan), errors="coerce") if "pbp_garbage_share_prior10" in out.columns else pd.Series(np.nan, index=out.index)
    out["pull_leading"] = garb.fillna(br * 0.5).fillna(0.2)
    for c in CANON:
        if c not in out.columns:
            out[c] = np.nan
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def attach_nhl_features(legs):
    if not len(legs):
        return legs
    con = duckdb.connect()
    nh = con.execute(f"""
    SELECT gid, pid, name, date, y_points, toi_prior, pp_share_prior, pp_unit_share_prior,
           toi_trend, pp_share_trend, point_rate60_prior3, rest, b2b, three_in_four,
           backup, close_p_ml AS close_ml, close_tot, team_gf10, team_ga10, opp_team_gf10,
           opp_team_ga10, opp_b2b, opp_three_in_four, block_rate, pull_secs, pdo10,
           sh10, shot_minus_goal, opp_block_rate
    FROM read_parquet('{FS_NHL_D}')
    ORDER BY name, date
    """).fetchdf()
    try:
        p2n = con.execute(f"SELECT DISTINCT pid, player FROM read_parquet('{FS_NHL_C}')").fetchdf()
        pmap = {str(r.pid): r.player for r in p2n.itertuples(index=False)}
    except Exception:
        pmap = {}
    con.close()
    try:
        nmap = json.load(open(ROOT / "data/raw/nhl_names.json", encoding="utf-8"))
        for k, v in nmap.items():
            if v and str(k) not in pmap:
                pmap[str(k)] = v
    except Exception:
        pass
    pid2full = {str(r.pid): pmap.get(str(r.pid), r.name) for r in nh[["pid", "name"]].drop_duplicates().itertuples(index=False)}
    nh["full_name"] = nh["pid"].astype(str).map(pid2full).fillna(nh["name"])
    nh["name_nk"] = nh["full_name"].map(norm_name)
    nh["date_dt"] = pd.to_datetime(nh["date"].astype(str).str[:10], errors="coerce")
    # causal prior points mean/sd shift(1) expanding/rolling per player
    nh = nh.sort_values(["name_nk", "date_dt", "gid"]).reset_index(drop=True)
    nh["y_points"] = pd.to_numeric(nh["y_points"], errors="coerce")
    g = nh.groupby("name_nk", sort=False)["y_points"]
    nh["prior_mean_pts"] = g.transform(lambda x: x.shift(1).expanding(min_periods=2).mean())
    nh["prior_mean_pts"] = nh["prior_mean_pts"].fillna(nh.groupby("name_nk")["y_points"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean()))
    nh["prior_sd_pts"] = g.transform(lambda x: x.shift(1).expanding(min_periods=3).std())
    nh["prior_sd_pts"] = nh["prior_sd_pts"].fillna(np.sqrt(np.maximum(nh["prior_mean_pts"], 0.1) * 1.5))
    d = legs.copy()
    d["player_nk"] = d["player"].map(norm_name) if "player" in d.columns else ""
    d["date_dt"] = pd.to_datetime(d["date"], errors="coerce")
    keep = ["name_nk", "date_dt", "toi_prior", "pp_share_prior", "pp_unit_share_prior", "toi_trend",
            "pp_share_trend", "point_rate60_prior3", "rest", "b2b", "three_in_four", "backup",
            "close_ml", "close_tot", "team_gf10", "team_ga10", "opp_team_gf10", "opp_team_ga10",
            "opp_b2b", "opp_three_in_four", "block_rate", "pull_secs", "pdo10", "sh10",
            "shot_minus_goal", "opp_block_rate", "prior_mean_pts", "prior_sd_pts"]
    nh2 = nh[keep].sort_values("date_dt").drop_duplicates(["name_nk", "date_dt"], keep="last").reset_index(drop=True)
    d = d.sort_values("date_dt").reset_index(drop=True)
    out = pd.merge_asof(d, nh2.drop(columns=["name_nk"]), on="date_dt", by=None,
                        direction="backward", allow_exact_matches=True) if False else None
    # merge_asof needs player identity matching -> use slow-safe grouped merge only on unique nk keys
    parts = []
    nk_to_idx = {}
    for i, nk in enumerate(d["player_nk"].astype(str).values):
        nk_to_idx.setdefault(nk, []).append(i)
    nh_by = {str(k): v.sort_values("date_dt") for k, v in nh2.groupby("name_nk", sort=False)}
    out_rows = [None] * len(d)
    for nk, idxs in nk_to_idx.items():
        gg = d.iloc[idxs].sort_values("date_dt")
        sub = nh_by.get(nk)
        if sub is None:
            m = gg.copy()
        else:
            m = pd.merge_asof(gg, sub.drop(columns=["name_nk"]), on="date_dt",
                              direction="backward", allow_exact_matches=True)
        for j, ii in enumerate(idxs):
            out_rows[ii] = m.iloc[j]
    out = pd.DataFrame(out_rows).reset_index(drop=True) if out_rows else d.iloc[0:0].copy()
    log(f"  NHL attach: full-name map size={len(pid2full)}, matched prior rows={out['prior_mean_pts'].notna().mean():.3f} of {len(out)}")
    for c in ["prior_mean_pts", "prior_sd_pts", "toi_prior", "pp_share_prior", "toi_trend",
              "pp_share_trend", "point_rate60_prior3", "rest", "b2b", "three_in_four",
              "backup", "close_ml", "close_tot", "team_gf10", "team_ga10", "opp_team_gf10",
              "opp_team_ga10", "opp_b2b", "opp_three_in_four", "block_rate", "pull_secs",
              "pdo10", "sh10", "shot_minus_goal", "opp_block_rate"]:
        if c not in out.columns:
            out[c] = np.nan
        out[c] = pd.to_numeric(out[c], errors="coerce")
    log(f"  NHL attach: matched prior rows={out['prior_mean_pts'].notna().mean():.3f} of {len(out)}")
    line = pd.to_numeric(out.get("line"), errors="coerce") if "line" in out.columns else pd.Series(np.nan, index=out.index)
    mu = pd.to_numeric(out.get("prior_mean_pts"), errors="coerce")
    sd = pd.to_numeric(out.get("prior_sd_pts"), errors="coerce")
    sd = sd.fillna(np.sqrt(np.maximum(mu.fillna(0), 0.1) * 1.5))
    z = np.where(sd.abs() > 1e-6, (line - mu) / sd, np.nan)
    out["line_z"] = z
    out["prior_under"] = np.where(np.isfinite(z), norm.cdf(np.nan_to_num(z, 0)), np.nan)
    cml = pd.to_numeric(out.get("close_ml", np.nan), errors="coerce")
    gf = pd.to_numeric(out.get("team_gf10", np.nan), errors="coerce")
    ga = pd.to_numeric(out.get("team_ga10", np.nan), errors="coerce")
    out["abs_spread"] = ((cml - 0.5).abs() * 2).fillna((gf - ga).abs() / 10.0).fillna(0.4)
    out["blowout_risk"] = out["abs_spread"] + (gf - ga).abs() / 10.0
    out["fatigue"] = ((pd.to_numeric(out.get("rest", np.nan), errors="coerce") <= 1).astype(float)
                      + pd.to_numeric(out.get("b2b", np.nan), errors="coerce").fillna(0)
                      + pd.to_numeric(out.get("three_in_four", np.nan), errors="coerce").fillna(0))
    out["injury_ramp"] = (((pd.to_numeric(out.get("toi_trend", np.nan), errors="coerce") < -0.08)
                           | (pd.to_numeric(out.get("pp_share_trend", np.nan), errors="coerce") < -0.04)
                           | (pd.to_numeric(out.get("backup", np.nan), errors="coerce") == 1))).astype(float)
    out["min_decline"] = -pd.to_numeric(out.get("toi_trend", np.nan), errors="coerce")
    out["min_vol"] = (pd.to_numeric(out.get("pdo10", np.nan), errors="coerce") - 1).abs() + (pd.to_numeric(out.get("sh10", np.nan), errors="coerce") - 1).abs()
    out["usage"] = pd.to_numeric(out.get("point_rate60_prior3", np.nan), errors="coerce") * pd.to_numeric(out.get("toi_prior", np.nan), errors="coerce") / 60.0
    ct = pd.to_numeric(out.get("close_tot", np.nan), errors="coerce")
    out["pace_slow"] = (-ct).fillna(-(gf + ga))
    out["paint_def"] = (-pd.to_numeric(out.get("opp_team_ga10", np.nan), errors="coerce")
                        + 10.0 * pd.to_numeric(out.get("opp_block_rate", np.nan), errors="coerce").fillna(0))
    out["shot_paint"] = -pd.to_numeric(out.get("pp_share_prior", np.nan), errors="coerce")
    out["pull_leading"] = out["blowout_risk"]
    for c in CANON:
        if c not in out.columns:
            out[c] = np.nan
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def attach_ncaab_features(legs):
    if not len(legs):
        return legs
    con = duckdb.connect()
    ng = con.execute(f"""
    SELECT CAST(game_id AS VARCHAR) AS gid, home_net, away_net, net_diff, pace_avg,
           home_rest, away_rest, home_b2b, away_b2b, early, neutral,
           home_def, away_def
    FROM read_parquet('{FS_NCAAB_G}')
    """).fetchdf()
    nf = con.execute(f"""
    SELECT CAST(game_id AS VARCHAR) AS gid, date, home_abbr, away_abbr, home_name, away_name,
           tempo, possessions, home_score, away_score, season
    FROM read_parquet('{FS_NCAAB}')
    """).fetchdf()
    con.close()
    ng["gid"] = ng["gid"].astype(str)
    ng = ng.drop_duplicates("gid")
    nf["gid"] = nf["gid"].astype(str)
    nf["date"] = pd.to_datetime(nf["date"], errors="coerce")
    nf = nf.drop_duplicates("gid")
    d = legs.copy()
    d["_jid"] = (d["game_id"].astype(str) if "game_id" in d.columns else d["gid"].astype(str))
    d = d.merge(ng.rename(columns={"gid": "_jid"}), on="_jid", how="left")
    d = d.merge(nf[["gid", "date", "home_abbr", "away_abbr", "tempo", "possessions", "season"]].rename(columns={"gid": "_jid"}),
                on="_jid", how="left", suffixes=("", "_nf"))
    # game spread/abs spread context
    line = pd.to_numeric(d.get("line"), errors="coerce")
    is_spread = d["series"].astype(str).str.upper().str.contains("SPREAD") if "series" in d.columns else d.get("market", "").astype(str).str.lower().eq("spread")
    d["abs_spread"] = np.where(is_spread, line.abs(), np.abs(pd.to_numeric(d.get("net_diff", np.nan), errors="coerce")) * 3.0)
    d["abs_spread"] = d["abs_spread"].fillna(pd.to_numeric(d.get("game_abs_spread", np.nan), errors="coerce"))
    d["blowout_risk"] = pd.to_numeric(d.get("net_diff", np.nan), errors="coerce").abs() / 10.0
    rest = np.minimum(pd.to_numeric(d.get("home_rest", np.nan), errors="coerce"), pd.to_numeric(d.get("away_rest", np.nan), errors="coerce"))
    b2b = np.maximum(pd.to_numeric(d.get("home_b2b", np.nan), errors="coerce").fillna(0), pd.to_numeric(d.get("away_b2b", np.nan), errors="coerce").fillna(0))
    d["fatigue"] = (rest <= 1).astype(float) + b2b + pd.to_numeric(d.get("early", np.nan), errors="coerce").fillna(0)
    d["injury_ramp"] = np.nan
    d["min_decline"] = np.nan
    d["min_vol"] = pd.to_numeric(d.get("early", np.nan), errors="coerce")
    d["usage"] = np.nan
    d["pace_slow"] = -pd.to_numeric(d.get("pace_avg", np.nan), errors="coerce")
    def_avg = (pd.to_numeric(d.get("home_def", np.nan), errors="coerce") if "home_def" in d.columns else pd.Series(np.nan, index=d.index))
    d["paint_def"] = -0.5 * (pd.to_numeric(d.get("home_def", np.nan), errors="coerce")
                              + pd.to_numeric(d.get("away_def", np.nan), errors="coerce"))
    d["shot_paint"] = np.nan
    d["pull_leading"] = d["blowout_risk"]
    d["line_z"] = line
    d["prior_under"] = np.nan
    for c in CANON:
        if c not in d.columns:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def attach_generic_game_features(legs):
    """For NFL/NBA game/spread/total markets in F3: line/abs_spread from own leg or game ctx."""
    if not len(legs):
        return legs
    d = legs.copy()
    line = pd.to_numeric(d.get("line"), errors="coerce")
    ser = d.get("series", pd.Series("", index=d.index)).astype(str).str.upper()
    is_sp = ser.str.contains("SPREAD")
    is_tot = ser.str.contains("TOTAL")
    d["abs_spread"] = pd.to_numeric(d.get("game_abs_spread", np.nan), errors="coerce")
    d["abs_spread"] = d["abs_spread"].fillna(pd.Series(np.where(is_sp, line.abs(), np.nan), index=d.index))
    d["blowout_risk"] = d["abs_spread"] / 10.0
    d["fatigue"] = np.nan
    d["injury_ramp"] = np.nan
    d["min_decline"] = np.nan
    d["min_vol"] = np.nan
    d["usage"] = np.nan
    d["line_z"] = line
    d["prior_under"] = np.nan
    d["pace_slow"] = np.where(is_tot, -line, np.nan)
    d["paint_def"] = np.nan
    d["shot_paint"] = np.nan
    d["pull_leading"] = d["blowout_risk"]
    for c in CANON:
        if c not in d.columns:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


# ---------------- rule fitting & application ----------------

def scan_rule(df, feat, base_mask, min_sel, ask_col="ask"):
    x = pd.to_numeric(df[feat], errors="coerce").to_numpy(float)
    y = df["y"].to_numpy(float)
    ask = pd.to_numeric(df[ask_col], errors="coerce").to_numpy(float)
    cost = ask + fee_ceil_arr(ask)
    base = np.asarray(base_mask, bool) & np.isfinite(x) & np.isfinite(y) & np.isfinite(ask)
    nb = int(base.sum())
    if nb < max(20, 2 * min_sel):
        return None
    max_sel = max(min_sel + 1, int(0.60 * nb))
    qs = np.unique(np.nanquantile(x[base], np.linspace(0.05, 0.95, 37)))
    best = None
    for side in ("ge", "le"):
        for t in qs:
            sel = base & ((x >= t) if side == "ge" else (x <= t))
            n = int(sel.sum())
            if n < min_sel or n > max_sel:
                continue
            roi = float((y[sel] - cost[sel]).sum() / max(cost[sel].sum(), 1e-9))
            hit = float(y[sel].mean())
            obj = roi
            if best is None or obj > best["obj"]:
                best = dict(feature=feat, side=side, threshold=float(t), n=n, roi=roi,
                            hit=hit, obj=float(obj))
    return best


def fit_sport_rules(train_df, sport):
    """Fit univariate + composite filter rules strictly on train NO rows."""
    base_mask = (train_df["ask"].to_numpy(float) >= 0.65)
    if int(base_mask.sum()) < 300:
        base_mask = np.ones(len(train_df), bool)
    base_n = int(base_mask.sum()) if base_mask.any() else len(train_df)
    min_sel = max(20, min(80, int(0.06 * base_n)))
    rules = {"sport": sport, "n_train": int(len(train_df)),
             "n_base": base_n, "ask65_used": bool((train_df["ask"] >= 0.65).sum() >= 300),
             "min_sel": int(min_sel), "uni": {}, "groups": {}, "signs": {}}
    # univariate rules and signs
    for c in CANON:
        if c not in train_df.columns:
            continue
        cov = train_df[c].notna().mean()
        if cov < 0.05:
            continue
        r = scan_rule(train_df, c, base_mask, min_sel)
        if r is None:
            continue
        rules["uni"][c] = r
        rules["signs"][c] = 1.0 if r["side"] == "ge" else -1.0
    # train stats for composites
    stats = {}
    for c in CANON:
        x = pd.to_numeric(train_df[c], errors="coerce")
        mu = float(x.mean()) if x.notna().any() else 0.0
        sd = float(x.std()) if x.notna().any() else 1.0
        if not np.isfinite(mu):
            mu = 0.0
        if not np.isfinite(sd) or sd <= 1e-9:
            sd = 1.0
        stats[c] = (mu, sd)
    rules["stats"] = stats
    # composite score helper on train
    def comp_score(df, feats):
        sc = np.zeros(len(df), dtype=float)
        for c in feats:
            if c not in df.columns or c not in rules["signs"]:
                continue
            x = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
            mu, sd = stats[c]
            z = np.where(np.isfinite(x), (x - mu) / sd, 0.0)
            sc += z * rules["signs"][c]
        return sc
    for gname, feats in GROUPS.items():
        use_feats = [c for c in feats if c in rules["signs"]]
        if not use_feats:
            continue
        sc = comp_score(train_df, use_feats)
        tr_tmp = train_df.copy()
        tr_tmp["_comp"] = sc
        r = scan_rule(tr_tmp, "_comp", base_mask, min_sel)
        if r is not None:
            rules["groups"][gname] = {"features": use_feats, **r}
    return rules


def apply_rules(df, rules):
    """Return dict arm -> bool mask for rows in df (all rows, mask indicates selected)."""
    out = {}
    base = np.ones(len(df), bool)
    for c, r in rules.get("uni", {}).items():
        x = pd.to_numeric(df[c], errors="coerce").to_numpy(float) if c in df.columns else np.full(len(df), np.nan)
        sel = np.isfinite(x) & ((x >= r["threshold"]) if r["side"] == "ge" else (x <= r["threshold"]))
        out["U_" + c] = sel & base
    stats = rules.get("stats", {})
    signs = rules.get("signs", {})
    for gname, r in rules.get("groups", {}).items():
        sc = np.zeros(len(df), float)
        for c in r["features"]:
            if c not in df.columns or c not in signs:
                continue
            x = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
            mu, sd = stats.get(c, (0.0, 1.0))
            sc += np.where(np.isfinite(x), (x - mu) / sd, 0.0) * signs[c]
        sel = ((sc >= r["threshold"]) if r["side"] == "ge" else (sc <= r["threshold"]))
        out[gname] = sel & base
    for a in ARM_NAMES:
        out.setdefault(a, np.zeros(len(df), bool))
    return out


# ---------------- model fitting & evaluation ----------------

def fit_logit_model(train_df, feats):
    y = train_df["y"].to_numpy(float)
    df = train_df.copy()
    X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    with np.errstate(all="ignore"):
        med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    X = np.where(np.isfinite(X), X, med)
    mu = X.mean(axis=0); sd = X.std(axis=0); sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = np.clip((X - mu) / sd, -8, 8)
    if len(np.unique(y)) < 2 or len(y) < 30:
        return {"const": float(np.clip(y.mean() if len(y) else 0.5, 0.01, 0.99)),
                "mu": mu, "sd": sd, "med": med, "feats": feats, "coef": None, "intercept": None}
    clf = LogisticRegression(C=0.1, max_iter=2000, solver="lbfgs")
    clf.fit(Xs, y)
    return {"mu": mu, "sd": sd, "med": med, "feats": feats,
            "coef": clf.coef_[0].tolist(), "intercept": float(clf.intercept_[0])}


def predict_logit_model(model, df):
    if model.get("coef") is None:
        return np.full(len(df), model["const"], float)
    feats = model["feats"]
    X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float) if len(df) else np.zeros((0, len(feats)))
    X = np.where(np.isfinite(X), X, model["med"])
    Xs = np.clip((X - model["mu"]) / model["sd"], -8, 8)
    z = model["intercept"] + Xs @ np.asarray(model["coef"], float)
    return sigmoid(z)


def cell_stats(df, ask_col="ask", y_col="y", seed=SEED, gid_col="gid", date_col="date"):
    n = len(df)
    if n == 0:
        return {"n": 0}
    y = df[y_col].to_numpy(float)
    ask = pd.to_numeric(df[ask_col], errors="coerce").to_numpy(float)
    cost = ask + fee_ceil_arr(ask)
    profit = y - cost
    out = {"n": int(n), "games": int(df[gid_col].astype(str).nunique()),
           "dates": int(df[date_col].astype(str).nunique()),
           "date_min": str(df[date_col].astype(str).min()),
           "date_max": str(df[date_col].astype(str).max()),
           "mean_ask": float(np.nanmean(ask)) if n else None,
           "hit": float(y.mean()), "hits": int(y.sum()), "wilson_lo": wilson_lo(y.sum(), n)}
    br = boot_roi(profit, cost, df[gid_col].values, df[date_col].values, seed=seed + 3)
    hr = boot_rate(y, df[gid_col].values, df[date_col].values, seed=seed + 7)
    out.update({"roi_ceil": br["roi"], "roi_gid_ci": br["gid_roi_ci"],
                "roi_date_ci": br["date_roi_ci"], "p_roi_gid": br["p_gid_roi"],
                "p_roi_date": br["p_date_roi"], "p_roi": br["p_roi"],
                "total_profit": br["total_profit"], "total_cost": br["total_cost"],
                "hit_gid_ci": hr.get("gid_ci"), "hit_date_ci": hr.get("date_ci")})
    # LODO
    lh, lr = [], []
    for dte in sorted(df[date_col].astype(str).unique()):
        m = df[date_col].astype(str).values != dte
        if m.sum() == 0:
            continue
        lh.append(float(y[m].mean()))
        lr.append(float(profit[m].sum() / cost[m].sum()) if cost[m].sum() > 0 else np.nan)
    out["lodo_min_hit"] = float(min(lh)) if lh else None
    out["lodo_min_roi"] = float(min(lr)) if lr else None
    out["lodo_dates"] = len(lh)
    return out


def make_pool_eval(pool_name, df, rules_by_sport, model_by_sport, tests, out_store):
    """Evaluate base and filter arms on 80-92 NO cells for a pool (F3 / Dataset B)."""
    res = {}
    sub = df[(df["side"] == "no") & (~df["is_prot"]) &
             (df["ask"] >= 0.80) & (df["ask"] < 0.92)].copy()
    if not len(sub):
        return res
    # apply rules per sport
    sel_all = {a: np.zeros(len(sub), bool) for a in ARM_NAMES}
    for sport in sorted(sub["sport"].unique()):
        m = sub["sport"].values == sport
        rules = rules_by_sport.get(sport)
        if rules is None:
            continue
        masks = apply_rules(sub[m], rules)
        for a in ARM_NAMES:
            sel_all[a][m] = masks.get(a, np.zeros(m.sum(), bool))
    for sport in ["ALL"] + sorted(sub["sport"].unique()):
        ss = sub if sport == "ALL" else sub[sub["sport"] == sport]
        if len(ss) == 0:
            continue
        key = f"{pool_name}|{sport}|STD|NO_80_92"
        base_ev = cell_stats(ss, seed=SEED + len(key))
        res[key] = {"base": base_ev, "arms": {}}
        # model predictions (fit per sport; for ALL use rows of each sport's model)
        if "p_model" not in ss.columns:
            ss = ss.copy()
            ss["p_model"] = np.nan
        pmod = pd.to_numeric(ss.get("p_model"), errors="coerce").to_numpy(float)
        p_mkt = pd.to_numeric(ss.get("mid"), errors="coerce").to_numpy(float)
        okm = np.isfinite(pmod) & np.isfinite(p_mkt)
        if okm.sum() >= MIN_CELL_N:
            for metric, dkey in [("brier", "brier_delta"), ("ll", "ll_delta")]:
                ev = boot_delta_loss(ss["y"].values[okm], pmod[okm], p_mkt[okm],
                                     ss["gid"].values[okm], ss["date"].values[okm],
                                     seed=SEED + 700 + len(key) + len(metric))
                delta = ev[dkey]
                ci_g = ev[f"gid_{metric}_ci"]; ci_d = ev[f"date_{metric}_ci"]
                p = ev[f"p_{metric}"]
                res[key][f"model_{metric}"] = {"n": int(okm.sum()), "delta": delta,
                                               "ci_gid": ci_g, "ci_date": ci_d, "p_raw": p}
                add_test(tests, id=f"{pool_name}|{sport}|NO_80_92|MODEL_FULL|{metric}_vs_mid",
                         family=f"{pool_name}_score_vs_mid", hypothesis="model beats Kalshi mid on 80-92 NO",
                         metric=metric, delta=delta, direction="-", ci_gid=ci_g, ci_date=ci_d,
                         p_raw=p, n=int(okm.sum()),
                         extra={"pool": pool_name, "sport": sport, "cell": "NO_80_92",
                                "baseline": "kalshi_mid", "dates": int(ss["date"].nunique()),
                                "dates_ge_15": bool(ss["date"].nunique() >= 15)})
        for a in ARM_NAMES:
            mask = sel_all[a][sub["sport"].values == sport] if sport != "ALL" else sel_all[a]
            if sport == "ALL":
                mask_ss = sel_all[a]
            else:
                mask_ss = sel_all[a][sub["sport"].values == sport]
            ssa = ss[mask_ss] if len(mask_ss) == len(ss) else ss.iloc[0:0]
            if len(ssa) < 5:
                res[key]["arms"][a] = {"n": int(len(ssa))}
                continue
            ev = cell_stats(ssa, seed=SEED + 900 + len(key) + len(a))
            arm_rec = {"n": int(len(ssa)), "dates": int(ssa["date"].nunique()),
                       "games": int(ssa["gid"].nunique()), "mean_ask": ev["mean_ask"],
                       "hit": ev["hit"], "roi_ceil": ev["roi_ceil"],
                       "roi_gid_ci": ev["roi_gid_ci"], "roi_date_ci": ev["roi_date_ci"],
                       "p_roi": ev["p_roi"], "wilson_lo": ev["wilson_lo"]}
            # arm Brier/LL vs mid if model available
            pa = pd.to_numeric(ssa.get("p_model"), errors="coerce").to_numpy(float) if "p_model" in ssa.columns else np.array([])
            ma = pd.to_numeric(ssa.get("mid"), errors="coerce").to_numpy(float)
            oka = np.isfinite(pa) & np.isfinite(ma)
            if oka.sum() >= MIN_CELL_N:
                for metric in ("brier", "ll"):
                    e2 = boot_delta_loss(ssa["y"].values[oka], pa[oka], ma[oka],
                                         ssa["gid"].values[oka], ssa["date"].values[oka],
                                         seed=SEED + 1200 + len(key) + len(a) + len(metric))
                    d = e2["brier_delta"] if metric == "brier" else e2["ll_delta"]
                    arm_rec[f"model_{metric}_delta"] = d
                    arm_rec[f"model_{metric}_ci_date"] = e2[f"date_{metric}_ci"]
                    add_test(tests, id=f"{pool_name}|{sport}|NO_80_92|ARM_{a}|{metric}_vs_mid",
                             family=f"{pool_name}_score_vs_mid", hypothesis=f"{a} filter model beats Kalshi mid",
                             metric=metric, delta=d, direction="-",
                             ci_gid=e2[f"gid_{metric}_ci"], ci_date=e2[f"date_{metric}_ci"],
                             p_raw=e2[f"p_{metric}"], n=int(oka.sum()),
                             extra={"pool": pool_name, "sport": sport, "cell": "NO_80_92",
                                    "arm": a, "baseline": "kalshi_mid",
                                    "dates": int(ssa["date"].nunique())})
            res[key]["arms"][a] = arm_rec
            if len(ssa) >= MIN_CELL_N:
                add_test(tests, id=f"{pool_name}|{sport}|NO_80_92|ARM_{a}|roi_ceil",
                         family=f"{pool_name}_roi_high_ask_no",
                         hypothesis=f"{a} causal filter positive net-of-fee ROI on 80-92c NO",
                         metric="roi_ceil", delta=ev["roi_ceil"], direction="+",
                         ci_gid=ev["roi_gid_ci"], ci_date=ev["roi_date_ci"],
                         p_raw=ev["p_roi"], n=int(len(ssa)),
                         extra={"pool": pool_name, "sport": sport, "cell": "NO_80_92",
                                "arm": a, "mean_ask": ev["mean_ask"], "hit": ev["hit"],
                                "dates": int(ssa["date"].nunique()),
                                "games": int(ssa["gid"].nunique()),
                                "dates_ge_15": bool(ssa["date"].nunique() >= 15)})
    out_store[pool_name] = res
    return res


def historical_eval(hist, tests, out):
    log("fitting historical F1/F2 filter thresholds (strictly train folds) ...")
    hist_out = {}
    rules_folds = {}
    models_folds = {}
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        sd = hist[hist["sport"] == sport].copy()
        if not len(sd):
            continue
        hist_out[sport] = {"rows": int(len(sd)), "folds": {}}
        rules_folds[sport] = {}
        models_folds[sport] = {}
        for fname, tr_seasons, te_season in folds:
            train = sd[sd["season"].isin(tr_seasons)].copy()
            test = sd[sd["season"] == te_season].copy()
            if len(train) < 100 or len(test) < 100:
                hist_out[sport]["folds"][fname] = {"n_train": int(len(train)), "n_test": int(len(test)),
                                                   "status": "insufficient"}
                continue
            rules = fit_sport_rules(train, sport)
            rules_folds[sport][fname] = rules
            # fit logit model on train NO rows (ask>=0.65 if enough)
            feats = ["logit_fair"] + [c for c in CANON if c in train.columns and train[c].notna().mean() >= 0.10]
            tr_model = train.copy()
            tr_model["logit_fair"] = logit(tr_model["fair"])
            if (tr_model["ask"] >= 0.65).sum() >= 300:
                tr_model = tr_model[tr_model["ask"] >= 0.65].copy()
            model = fit_logit_model(tr_model, feats)
            models_folds[sport][fname] = model
            test = test.copy()
            test["logit_fair"] = logit(test["fair"])
            test["p_model"] = predict_logit_model(model, test)
            test["p_mkt"] = np.clip(test["fair"].astype(float).to_numpy(float), 1e-6, 1 - 1e-6)
            test["game_abs_spread"] = test.get("game_abs_spread", np.nan)
            fout = {"n_train": int(len(train)), "n_test": int(len(test)),
                    "n_model_train": int(len(tr_model)),
                    "rules_n_uni": int(len(rules["uni"])), "rules_n_groups": int(len(rules["groups"])),
                    "eval": {}}
            # cells
            cells = [("ALL_NO", np.ones(len(test), bool)),
                     ("NO_65_92", ((test["ask"] >= 0.65) & (test["ask"] < 0.92)).to_numpy()),
                     ("NO_80_92", ((test["ask"] >= 0.80) & (test["ask"] < 0.92)).to_numpy())]
            masks = apply_rules(test, rules)
            for cname, mask in cells:
                sub = test[mask]
                if len(sub) < 5:
                    fout["eval"][cname] = {"n": int(len(sub))}
                    continue
                ce = cell_stats(sub, seed=SEED + len(sport) * 17 + len(fname) * 7 + len(cname))
                ce["dates_ge_15"] = bool(sub["date"].nunique() >= 15)
                fout["eval"][cname] = {"base": ce, "arms": {}}
                # model vs B1 fair Brier/LL
                for metric, dkey in [("brier", "brier_delta"), ("ll", "ll_delta")]:
                    ev = boot_delta_loss(sub["y"].values, sub["p_model"].values, sub["p_mkt"].values,
                                         sub["gid"].values, sub["date"].values,
                                         seed=SEED + 2000 + len(sport) + len(fname) + len(cname) + len(metric))
                    delta = ev[dkey]
                    fout["eval"][cname][f"model_{metric}"] = {
                        "n": int(len(sub)), "delta": delta, "ci_gid": ev[f"gid_{metric}_ci"],
                        "ci_date": ev[f"date_{metric}_ci"], "p_raw": ev[f"p_{metric}"]}
                    add_test(tests, id=f"HIST|{sport}|{fname}|MODEL|{cname}|{metric}_vs_B1",
                             family="hist_f1f2_score_vs_B1", hypothesis="model beats B1_market_close OOS",
                             metric=metric, delta=delta, direction="-",
                             ci_gid=ev[f"gid_{metric}_ci"], ci_date=ev[f"date_{metric}_ci"],
                             p_raw=ev[f"p_{metric}"], n=int(len(sub)),
                             extra={"sport": sport, "fold": fname, "cell": cname,
                                    "baseline": "B1_market_close", "kalshi_mid_available": False})
                # filter arms ROI on high-ask cells
                if cname in ("NO_65_92", "NO_80_92"):
                    for a in ARM_NAMES:
                        msk = masks.get(a)
                        if msk is None:
                            continue
                        ssa = test[mask & msk]
                        if len(ssa) < 5:
                            continue
                        ev = cell_stats(ssa, seed=SEED + 2500 + len(sport) + len(a) + len(cname))
                        fout["eval"][cname]["arms"][a] = {
                            "n": int(len(ssa)), "dates": int(ssa["date"].nunique()),
                            "mean_ask": ev["mean_ask"], "hit": ev["hit"],
                            "roi_ceil": ev["roi_ceil"], "roi_date_ci": ev["roi_date_ci"],
                            "roi_gid_ci": ev["roi_gid_ci"], "p_roi": ev["p_roi"]}
                        if len(ssa) >= MIN_CELL_N:
                            add_test(tests, id=f"HIST|{sport}|{fname}|{cname}|ARM_{a}|roi_ceil",
                                     family="hist_f1f2_filter_roi",
                                     hypothesis=f"{a} filter positive net-of-fee ROI OOS",
                                     metric="roi_ceil", delta=ev["roi_ceil"], direction="+",
                                     ci_gid=ev["roi_gid_ci"], ci_date=ev["roi_date_ci"],
                                     p_raw=ev["p_roi"], n=int(len(ssa)),
                                     extra={"sport": sport, "fold": fname, "cell": cname,
                                            "arm": a, "baseline": "B1_market_close",
                                            "kalshi_mid_available": False,
                                            "mean_ask": ev["mean_ask"], "hit": ev["hit"]})
            hist_out[sport]["folds"][fname] = fout
            log(f"  hist {sport} {fname}: n_train={len(train)} n_test={len(test)} "
                f"NO_80_92 n={fout['eval'].get('NO_80_92', {}).get('base', {}).get('n', 0)}")
        # NHL/NFL/NCAAB note
        hist_out[sport]["kalshi_mid_available_f1f2"] = False
        hist_out[sport]["kalshi_mid_note"] = "Historical consensus/book legs carry close fair only; Kalshi mid absent from F1/F2."
    out["historical_f1f2"] = hist_out
    return rules_folds, models_folds


# ---------------- maker simulation ----------------

def run_maker_sim(f3_no, sel_masks, tests, out):
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM_PY))
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        out["maker_sim"] = {"error": str(e)}
        return
    sh["ticker"] = sh["ticker"].astype(str)
    sh["side"] = sh["side"].astype(str).str.lower()
    dates = sorted(sh["slate_date"].astype(str).unique().tolist()) if "slate_date" in sh.columns else []
    info = {"rows": int(len(sh)), "dates": len(dates),
            "date_min": dates[0] if dates else None, "date_max": dates[-1] if dates else None,
            "diagnostic_only_lt15_dates": bool(len(dates) < 15), "cells": {}}
    base = f3_no.copy()
    base["ticker"] = base["ticker"].astype(str)
    sh2 = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c",
              "ask", "hit", "model_p"]].drop_duplicates(["ticker", "side"]).rename(columns={
        "gid": "sh_gid", "ask": "sh_ask", "hit": "sh_hit", "model_p": "sh_model_p"})
    m0 = base.merge(sh2, on=["ticker", "side"], how="inner")
    if not len(m0):
        out["maker_sim"] = info
        return
    m0["gid"] = m0["sh_gid"].astype(str)
    m0["slate_date"] = m0["slate_date"].astype(str)
    m0["ask"] = pd.to_numeric(m0["sh_ask"], errors="coerce")
    m0["hit"] = pd.to_numeric(m0["sh_hit"], errors="coerce")
    # align masks by ticker+side
    key_map = {(r.ticker, r.side): i for i, r in enumerate(base.itertuples(index=False))}
    m0["_base_idx"] = [key_map.get((t, s), -1) for t, s in zip(m0["ticker"], m0["side"])]
    arm_list = ["BASE"] + ARM_NAMES
    for a in arm_list:
        if a == "BASE":
            mm = m0
        else:
            msk = sel_masks.get(a)
            if msk is None:
                continue
            mm = m0[[(i >= 0 and bool(msk[i])) for i in m0["_base_idx"]]]
        if len(mm) < 20:
            info["cells"][a] = {"n_matched": int(len(mm)), "note": "insufficient matched"}
            continue
        cell = {"n_matched": int(len(mm)), "n_dates": int(mm["slate_date"].nunique()),
                "n_gids": int(mm["gid"].nunique())}
        for tag, (Lc, Fc) in [("L_bid", ("L_bid", "fill_bid")), ("L_1c", ("L_1c", "fill_1c"))]:
            try:
                st = ms.cell_stats(mm, Lc, Fc, B=B_BOOT, seed=SEED + 11 + len(a) + len(tag), include_date=True)
                pt = st.get("point", {}) or {}
                cid = (st.get("ci_date", {}) or {})
                cig = (st.get("ci_gid", {}) or {})
                cell[tag] = {"n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                             "y_fill": pt.get("y_fill"), "y_all": pt.get("y_all"),
                             "adverse_vs_all": pt.get("adverse_vs_all"),
                             "roi_fill_ceil": pt.get("roi_fill_ceil"),
                             "roi_uncond_ceil": pt.get("roi_uncond_ceil"),
                             "ci_date": cid.get("roi_fill_ceil"),
                             "ci_gid": cig.get("roi_fill_ceil"),
                             "p_roi_fill_pos": cid.get("p_roi_fill_pos")}
                roi = pt.get("roi_fill_ceil"); pv = cid.get("p_roi_fill_pos")
                if roi is not None and pv is not None:
                    add_test(tests, id=f"MAKER|{a}|{tag}|roi_fill_ceil",
                             family="maker_adverse_selection",
                             hypothesis="fill-conditional maker ROI > 0 (diagnostic only <15 shadow dates)",
                             metric="roi_fill_ceil", delta=float(roi), direction="+",
                             ci_gid=cig.get("roi_fill_ceil") if isinstance(cig.get("roi_fill_ceil"), list) else None,
                             ci_date=list(cid["roi_fill_ceil"]) if isinstance(cid.get("roi_fill_ceil"), (list, tuple)) else None,
                             p_raw=float(pv), n=int(pt.get("n") or len(mm)),
                             extra={"arm": a, "variant": tag, "n_fill": pt.get("n_fill"),
                                    "fill_rate": pt.get("fill_rate"), "y_fill": pt.get("y_fill"),
                                    "adverse_vs_all": pt.get("adverse_vs_all"),
                                    "diagnostic_only_lt15_dates": bool(len(dates) < 15)})
            except Exception as e:
                cell[tag] = {"error": str(e)}
        info["cells"][a] = cell
    out["maker_sim"] = info


# ---------------- RFQ combo / copula test ----------------

def rfq_combo_test(pool_df, pool_name, tests, out):
    """2-leg cross-game same-sport combos from 80-92c NO filtered legs."""
    res = {}
    sub = pool_df[(pool_df["side"] == "no") & (~pool_df["is_prot"]) &
                  (pool_df["ask"] >= 0.80) & (pool_df["ask"] < 0.92)].copy()
    if len(sub) < 50:
        return
    # empirical RFQ cut from real_kalshi_combos leg_grades (if combo ask/prod fields exist)
    emp_cuts = []
    try:
        with open(COMBOS) as fh:
            n_seen = 0
            for line in fh:
                if not line.strip():
                    continue
                r = json.loads(line)
                if r.get("row_type") != "leg_grades":
                    continue
                n_seen += 1
                if n_seen > 2000:
                    break
                legs = r.get("legs") or []
                if len(legs) < 2:
                    continue
                asks = []
                for l in legs:
                    a = l.get("side_ask") if l.get("side_ask") is not None else l.get("ask")
                    try:
                        a = float(a)
                        if 0 < a < 1:
                            asks.append(a)
                    except Exception:
                        pass
                cask = r.get("combo_ask") or r.get("ask") or r.get("price")
                try:
                    cask = float(cask) if cask is not None else None
                except Exception:
                    cask = None
                if cask and len(asks) == len(legs) and len(asks) >= 2:
                    prod = float(np.prod(asks))
                    if prod > 0:
                        emp_cuts.append(cask / (prod ** (1.0 / len(asks))))
                for l in legs:
                    pass
    except Exception:
        pass
    emp_cut = float(np.median(emp_cuts)) if len(emp_cuts) >= 10 else None
    for sport in sorted(sub["sport"].unique()):
        ss = sub[sub["sport"] == sport]
        combos = []
        for dte, g in ss.groupby("date"):
            g = g.sort_values("p_model" if "p_model" in g.columns else "ask", ascending=False)
            rows = list(g.itertuples(index=False))
            used = set()
            for i in range(len(rows)):
                if i in used:
                    continue
                a = rows[i]
                for j in range(i + 1, len(rows)):
                    if j in used:
                        continue
                    b = rows[j]
                    if str(a.gid) == str(b.gid):
                        continue
                    used.add(i); used.add(j)
                    ask = np.array([float(a.ask), float(b.ask)], float)
                    price = min(0.999, float(np.prod(ask) * (H29_CUT ** 1)))
                    cost = price + fee_ceil(price)
                    y = float(a.y == 1 and b.y == 1)
                    combos.append({"date": dte, "gid": str(a.gid) + "|" + str(b.gid),
                                   "price": price, "cost": cost, "profit": y - cost, "y": y})
                    break
        if len(combos) >= 30:
            cdf = pd.DataFrame(combos)
            r = boot_roi(cdf["profit"].values, cdf["cost"].values, cdf["gid"].values, cdf["date"].values,
                         seed=SEED + 400 + len(sport), B=B_BOOT)
            res[sport] = {"n_combos": int(len(cdf)), "dates": int(cdf["date"].nunique()),
                          "hit_rate": float(cdf["y"].mean()), "mean_cost": float(cdf["cost"].mean()),
                          "roi": r["roi"], "roi_gid_ci": r["gid_roi_ci"],
                          "roi_date_ci": r["date_roi_ci"], "p_roi": r["p_roi"],
                          "h29_cut": H29_CUT, "empirical_cut": emp_cut}
            add_test(tests, id=f"RFQ|{pool_name}|{sport}|2LEG_H29|roi_ceil", family="f3_rfq_combo",
                     hypothesis="positive H29-cut 2-leg combo ceil ROI",
                     metric="roi_ceil", delta=r["roi"], direction="+",
                     ci_gid=r["gid_roi_ci"], ci_date=r["date_roi_ci"], p_raw=r["p_roi"],
                     n=int(len(cdf)), extra={"pool": pool_name, "sport": sport,
                                             "dates": int(cdf["date"].nunique()),
                                             "h29_cut": H29_CUT, "empirical_cut": emp_cut})
    out.setdefault("rfq_combos", {})[pool_name] = {"empirical_cut_n": len(emp_cuts),
                                                   "empirical_cut": emp_cut, "cells": res}


# ---------------- frozen evaluator ----------------

def run_frozen_eval(pred_df):
    if pred_df is None or len(pred_df) < 50:
        return {"ran": False, "reason": "primary slice <50"}
    WORK.mkdir(parents=True, exist_ok=True)
    pfile = WORK / "fbq656_primary_preds.csv"
    pdf = pd.DataFrame({
        "date": pred_df["date"].astype(str).to_numpy(),
        "outcome": pred_df["y"].astype(float).to_numpy(),
        "p_market": pd.to_numeric(pred_df["mid"], errors="coerce").to_numpy(float),
        "p_model": pd.to_numeric(pred_df["p_model"], errors="coerce").to_numpy(float),
        "gid": pred_df["gid"].astype(str).to_numpy(),
        "split": "f3", "fee_type": "taker", "fee_series": "standard"})
    pdf = pdf.dropna(subset=["p_market", "p_model", "outcome"])
    pdf.to_csv(pfile, index=False)
    res = {"ran": True, "primary_slice": "NBA|STD|no|0.80-0.92 causal filter arm nearest T-60 F3",
           "n": int(len(pdf)), "dates": int(pdf["date"].nunique())}
    ev_json = WORK / "fbq656_frozen_eval_out.json"
    cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(pfile),
           "--study-id", STUDY, "--variant-id", "F3_NBA_NO_80_92_FILTER",
           "--family", "fbq656", "--status", "discard", "--liquidity", "taker",
           "--fee-series", "standard", "--no-log", "--out", str(ev_json)]
    try:
        rr = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        res["frozen_eval_returncode"] = rr.returncode
        if rr.returncode != 0:
            res["error_tail"] = (rr.stderr or rr.stdout or "")[-400:]
    except Exception as e:
        res["frozen_eval_err"] = str(e)
    fe_metrics = None
    if ev_json.exists():
        try:
            evd = json.loads(ev_json.read_text())
            fe_metrics = evd.get("metrics", evd)
            res["frozen_eval_summary"] = {k: fe_metrics.get(k) for k in
                                          ("n", "hit_rate", "brier", "log_loss", "brier_market",
                                           "brier_skill_vs_market", "roi_post_fee",
                                           "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                           "date_min", "date_max")}
        except Exception as e:
            res["frozen_eval_read_err"] = str(e)
    if fe_metrics:
        claimed = {k: fe_metrics.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee", "hit_rate")
                   if fe_metrics.get(k) is not None}
        cpath = WORK / "fbq656_claimed.json"
        json.dump(claimed, open(cpath, "w"))
        bcmd = ["python3", str(BLIND), "--preds", str(pfile), "--claimed", str(cpath),
                "--tol", "0.01", "--min-n", "40", "--json"]
        try:
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            res["blind_returncode"] = br.returncode
            try:
                bo = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {}
                res["blind_summary"] = {"result": bo.get("result"),
                                        "blocks": bo.get("blocks", []),
                                        "edge_notes": bo.get("edge_notes", []),
                                        "n_recomputed": (bo.get("recomputed") or {}).get("n")}
            except Exception:
                res["blind_parse"] = "non-json"
        except Exception as e:
            res["blind_err"] = str(e)
        try:
            cpath.unlink(missing_ok=True)
        except Exception:
            pass
    for pth in (pfile, ev_json):
        try:
            pth.unlink(missing_ok=True)
        except Exception:
            pass
    return res


def append_master_summary(summary_line):
    text = MASTER.read_text() if MASTER.exists() else ""
    header = summary_line.strip().splitlines()[0]
    lines = text.splitlines()
    out = []; i = 0
    while i < len(lines):
        if lines[i].strip() == header:
            i += 1
            while i < len(lines) and not lines[i].startswith("## "):
                i += 1
            continue
        out.append(lines[i]); i += 1
    new = "\n".join(out).rstrip() + "\n\n" + summary_line.rstrip() + "\n"
    MASTER.write_text(new)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    log("starting FBQ-656")
    # no-overwrite guard
    for p in [OUT_JSON, OUT_MD, HERE / (STEM + ".py")]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p)],
                           capture_output=True, text=True)
        if r.returncode == 0 and p != (HERE / (STEM + ".py")):
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")
    con = duckdb.connect()
    con.execute("set threads=2"); con.execute("set memory_limit='3GB'")
    res_map, res_counts, res_dates = load_results_map()
    log(f"results map: {res_counts}, settled ET dates={len(res_dates)}")
    # F3 coverage audit
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno", rd)
    cov = con.execute(f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) legs, count(DISTINCT t.ticker) tickers,
           count(DISTINCT t.game_key) games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t JOIN res_yesno r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid AND t.bid>0 AND t.ask>0 AND t.ask<1
      AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05 AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d') NOT IN ('11-28','11-29')
    """).fetchdf().to_dict("records")[0]
    gate15 = bool(cov["dates"] >= 15 and cov["legs"] >= 23000)
    log(f"F3 coverage: {cov} gate={gate15}")
    scalar_info = {"results_scalar_rows": res_counts.get("scalar", 0)}
    try:
        sv = [json.loads(l) for l in open(RESULTS_SV) if l.strip()]
        scalar_info["results_scalar_sv_rows"] = len(sv)
    except Exception as e:
        scalar_info["err"] = str(e)

    f3_all = load_f3_panel(con, res_map)
    log(f"F3 nearest-T60 rows={len(f3_all):,}, dates={f3_all['date'].nunique()}, games={f3_all['gid'].nunique()}")
    db = load_dataset_b(con, res_map)
    log(f"Dataset B rows={len(db):,}, dates={db['date'].nunique()}, sports={db['sport'].value_counts().to_dict()}")
    # family names map for Dataset B markets
    db["series"] = db["ticker"].astype(str).str.split("-").str[0]
    db["market_l"] = db["market"].astype(str).str.lower()
    log("loading historical panels ...")
    hist = load_hist_panel(con)
    hist = canonical_hist(hist)
    log(f"hist NO rows={len(hist):,}, sports={hist['sport'].value_counts().to_dict()}")

    # NBA box features + attach to F3/Dataset B NBA props
    box = build_nba_box()
    def prep_pool(df, pool_name):
        d = df.copy()
        d["line"] = pd.to_numeric(d["line"], errors="coerce")
        mkt = d["market"].astype(str).str.lower() if "market" in d.columns else pd.Series("", index=d.index)
        nba_mask = (d["sport"].eq("NBA") & d["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])) | (
            d["sport"].eq("NBA") & mkt.isin(["player_points", "player_rebounds", "player_assists", "player_threes"]))
        nhl_mask = d["sport"].eq("NHL") & (d["series"].eq("KXNHLPTS") | mkt.eq("player_points"))
        nc_mask = d["sport"].eq("NCAAB") & (
            d["series"].str.contains("SPREAD|TOTAL|MBGAME", case=False, regex=True) |
            mkt.isin(["spread", "total", "moneyline"]))
        parts = []
        if nba_mask.any():
            parts.append(attach_nba_features(d[nba_mask].copy(), box))
        if nhl_mask.any():
            parts.append(attach_nhl_features(d[nhl_mask].copy()))
        if nc_mask.any():
            parts.append(attach_ncaab_features(d[nc_mask].copy()))
        rest = d[~(nba_mask | nhl_mask | nc_mask)].copy()
        if len(rest):
            rest = attach_generic_game_features(rest)
            parts.append(rest)
        outd = pd.concat(parts, ignore_index=True, sort=False)
        outd["is_prot"] = outd["is_prot"].fillna(False).astype(bool)
        outd["side"] = outd["side"].astype(str).str.lower()
        cov_d = {}
        for sp_, g_ in outd.groupby("sport"):
            cov_d[sp_] = {c: round(float(g_[c].notna().mean()), 3) for c in ["usage", "abs_spread", "blowout_risk", "fatigue", "min_decline", "line_z", "prior_under", "pace_slow", "paint_def", "shot_paint", "pull_leading"]}
        log(f"{pool_name} feature coverage: {cov_d}")
        return outd

    # prepare only the target NO 80-92c slices for features/modeling
    f3_full_rows = int(len(f3_all))
    f3_full_no = int(((f3_all["side"] == "no") & (~f3_all["is_prot"])).sum())
    db_full_no = int(((db["side"] == "no") & (~db["is_prot"])).sum())
    f3_pre = f3_all[(f3_all["side"] == "no") & (~f3_all["is_prot"]) & (f3_all["ask"] >= 0.80) & (f3_all["ask"] < 0.92)].copy()
    db_pre = db[(db["side"] == "no") & (~db["is_prot"]) & (db["ask"] >= 0.80) & (db["ask"] < 0.92)].copy()
    f3_pre["_is_f3"] = 1
    f3 = prep_pool(f3_pre, "F3")
    dbp = prep_pool(db_pre, "DATASET_B")
    f3_no = f3[(f3["side"] == "no") & (~f3["is_prot"])].copy()
    db_no = dbp[(dbp["side"] == "no") & (~dbp["is_prot"])].copy()
    # add market-era state for cells
    tests = []
    out = {"study": STUDY, "generated_utc": pd.Timestamp.utcnow().isoformat(),
           "rules": {"research_only": True, "sqlite_ro_read_only": True,
                     "ban_translated_main_fair": True, "et_slate_date": True,
                     "exact_fee_formula": "ceil(7*p*(1-p))/100",
                     "h29_cut": H29_CUT, "bootstrap_B": B_BOOT, "cluster": "gid and ET-date",
                     "f3_coverage_gate": gate15},
           "coverage_audit": {"f3_quote_time_log": cov, "results_counts": res_counts,
                              "scalar_dnp": scalar_info,
                              "dataset_b_rows": int(len(db)),
                              "dataset_b_no_rows": db_full_no,
                              "f3_nearest_t60_rows": f3_full_rows,
                              "f3_no_rows": f3_full_no,
                              "f3_no_80_92_rows": int(len(f3_no)),
                              "dataset_b_no_80_92_rows": int(len(db_no)),
                              "hist_no_rows": int(len(hist))},
           "hist_real_vig_audit": {
               "banned_price_source": "translated_main_fair",
               "n_banned_rows_excluded": int(con.execute(f"SELECT count(*) FROM read_parquet('{FS_LEGS}') WHERE price_source='translated_main_fair'").fetchone()[0]),
               "hist_rows_used": int(len(hist)),
               "by_source": {str(k): int(v) for k, v in hist.groupby('price_source').size().items()} if "price_source" in hist.columns else {},
               "frac_fair_eq_ask_used": float((hist["ask"] - hist["fair"]).abs().lt(1e-9).mean()) if len(hist) else None,
               "mean_ask_minus_fair": float((hist["ask"] - hist["fair"]).mean()) if len(hist) else None}}

    # historical F1/F2
    rules_folds, models_folds = historical_eval(hist, tests, out)
    log("historical F1/F2 done")

    # Fit primary (F2 train) rules per sport for blind F3 / Dataset B
    rules_by_sport = {}
    model_by_sport = {}
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        rr = rules_folds.get(sport, {}).get("F2")
        if rr is not None:
            rules_by_sport[sport] = rr
        mm = models_folds.get(sport, {}).get("F2")
        if mm is not None:
            model_by_sport[sport] = mm
    out["filter_rules_f2_train"] = rules_by_sport
    # attach model predictions to F3 and B per sport
    for df in (f3_no, db_no):
        df["p_model"] = np.nan
        for sport, mm in model_by_sport.items():
            m = df["sport"].values == sport
            if not m.any():
                continue
            tmp = df[m].copy()
            tmp["logit_fair"] = logit(tmp["mid"] if "mid" in tmp.columns else tmp["ask"])
            # add missing canonical columns
            for f in mm["feats"]:
                if f not in tmp.columns:
                    tmp[f] = np.nan
            df.loc[m, "p_model"] = predict_logit_model(mm, tmp)
        # fallback logistic from market mid only if no model
        miss = ~np.isfinite(df["p_model"].to_numpy(float))
        if miss.any():
            df.loc[miss, "p_model"] = np.clip(df.loc[miss, "mid"].to_numpy(float), 1e-4, 1 - 1e-4)

    # evaluate F3 and Dataset B
    log("evaluating F3 & Dataset B filter arms ...")
    make_pool_eval("F3", f3_no, rules_by_sport, model_by_sport, tests, out.setdefault("pool_eval", {}))
    make_pool_eval("DATASET_B", db_no, rules_by_sport, model_by_sport, tests, out["pool_eval"])
    log("pool eval done")

    # apply masks to F3 NO for maker sim & frozen eval
    f3_target_80_92 = f3_no[(f3_no["ask"] >= 0.80) & (f3_no["ask"] < 0.92)].copy()
    sel_all = {a: np.zeros(len(f3_target_80_92), bool) for a in ARM_NAMES}
    for sport in sorted(f3_target_80_92["sport"].unique()):
        m = f3_target_80_92["sport"].values == sport
        rr = rules_by_sport.get(sport)
        if rr is None:
            continue
        mm = apply_rules(f3_target_80_92[m], rr)
        for a in ARM_NAMES:
            sel_all[a][m] = mm.get(a, np.zeros(m.sum(), bool))
    run_maker_sim(f3_target_80_92, sel_all, tests, out)
    log("maker sim done")

    # RFQ 2-leg combo test on F3 and Dataset B (base and best arm)
    rfq_combo_test(f3_no, "F3", tests, out)
    rfq_combo_test(db_no, "DATASET_B", tests, out)
    log("RFQ combo tests done")

    # primary F3 filtered slice for frozen evaluator: NBA filter arm with largest n among composite arms
    nba_target = f3_target_80_92[f3_target_80_92["sport"] == "NBA"].copy()
    primary = None
    if len(nba_target):
        masks = apply_rules(nba_target, rules_by_sport.get("NBA", {"uni": {}, "groups": {}}))
        best_a = None; best_n = -1; fallback_a = None; fallback_n = -1
        for a in ["COMPOSITE_ALL", "T2735U_CREATIVE", "BLOWOUT_SPREAD", "FATIGUE_ROAD", "INJURY_RAMP", "OPP_SLOW_PAINT"]:
            msk = masks.get(a, np.zeros(len(nba_target), bool))
            nn = int(msk.sum())
            if nn > fallback_n:
                fallback_n = nn; fallback_a = a
            if 50 <= nn <= int(0.75 * len(nba_target)) and nn > best_n:
                best_n = nn; best_a = a
        if best_a is None and fallback_n >= 50:
            best_a = fallback_a; best_n = fallback_n
        if best_a is not None and best_n >= 50:
            primary = nba_target[masks[best_a]].copy()
            out["frozen_evaluator_arm"] = best_a
            out["frozen_evaluator_n"] = int(best_n)
    fe = run_frozen_eval(primary)
    out["frozen_evaluator"] = fe
    log(f"frozen evaluator ran={fe.get('ran')} rc={fe.get('frozen_eval_returncode')}")

    # multiplicity
    valid = [t for t in tests if t.get("p_raw") is not None and math.isfinite(float(t["p_raw"]))]
    ps = [float(t["p_raw"]) for t in valid]
    qb = bh_adjust(ps) if ps else np.array([])
    qh = holm_adjust(ps) if ps else np.array([])
    for t, b, h in zip(valid, qb, qh):
        t["q_bh"] = float(b); t["q_holm"] = float(h)
        d = t.get("delta"); ci_d = t.get("ci_date")
        good = True
        if d is not None and t.get("direction") == "-":
            good = d < 0 and (ci_d is None or (isinstance(ci_d, list) and len(ci_d) == 2 and ci_d[1] < 0))
        elif d is not None and t.get("direction") == "+":
            good = d > 0 and (ci_d is None or (isinstance(ci_d, list) and len(ci_d) == 2 and ci_d[0] > 0))
        diag = bool((t.get("extra") or {}).get("diagnostic_only_lt15_dates", False))
        t["diagnostic_only"] = diag
        t["pass_bh"] = bool((not diag) and b <= 0.05 and good)
        t["pass_holm"] = bool((not diag) and h <= 0.05 and good)
    out["formal_tests"] = tests
    out["multiplicity"] = {"n_tests": len(tests), "n_tested": len(valid),
                           "n_pass_bh": sum(1 for t in valid if t["pass_bh"]),
                           "n_pass_holm": sum(1 for t in valid if t["pass_holm"]),
                           "families": sorted(set(t.get("family", "") for t in tests))}

    # gates
    hist_dual_ok = False
    f3_roi_pass = any(t.get("family") == "f3_roi_high_ask_no" and t.get("pass_bh") for t in valid)
    f3_score_pass = any(t.get("family") == "F3_score_vs_mid" and t.get("pass_bh") for t in valid)
    b_roi_pass = any(t.get("family") == "DATASET_B_roi_high_ask_no" and t.get("pass_bh") for t in valid)
    b_score_pass = any(t.get("family") == "DATASET_B_score_vs_mid" and t.get("pass_bh") for t in valid)
    # count how many F3/B sport-band cells have 15+ dates
    f3_15 = any((t.get("family") == "F3_roi_high_ask_no") and t.get("extra", {}).get("dates_ge_15") for t in valid)
    reasons = [
        "F1/F2 historical panels lack Kalshi bid/ask mid (only B1_market_close close fair), so strict dual-baseline (B1_market_close AND Kalshi mid) cannot pass on F1/F2 (same structural rule as FBQ-629).",
        f"F3 ROI pass (BH q<=0.05, direction+CI): {f3_roi_pass}; F3 model-vs-mid score pass: {f3_score_pass}; Dataset B ROI pass: {b_roi_pass}; Dataset B score pass: {b_score_pass}.",
        "Dataset B and F3 filter arms are evaluated blind with F2-train thresholds; observed pass counts are in formal_tests/multiplicity.",
    ]
    gates = {"EDGE": bool(hist_dual_ok and f3_roi_pass and f3_15),
             "DEPLOYABLE_FIX": bool(hist_dual_ok and (f3_score_pass or b_score_pass)),
             "NO_EDGE": not bool(hist_dual_ok and f3_roi_pass and f3_15),
             "verdict": "NO EDGE" if not bool(hist_dual_ok and f3_roi_pass and f3_15) else "EDGE",
             "reasons": reasons,
             "hist_dual_baseline_pass": hist_dual_ok,
             "kalshi_mid_available_f1f2": False,
             "f3_roi_pass_bh": bool(f3_roi_pass),
             "f3_score_pass_vs_mid_bh": bool(f3_score_pass),
             "dataset_b_roi_pass_bh": bool(b_roi_pass),
             "dataset_b_score_pass_vs_mid_bh": bool(b_score_pass)}
    if not gates["NO_EDGE"]:
        gates["verdict"] = "EDGE"
    elif gates["DEPLOYABLE_FIX"]:
        gates["verdict"] = "DEPLOYABLE FIX"
    out["gates"] = gates
    log(f"GATES: {gates['verdict']} | n_tests={len(tests)} pass_bh={out['multiplicity']['n_pass_bh']}")

    clean = sanitize(out)
    OUT_JSON.write_text(json.dumps(clean, indent=2, allow_nan=False))
    log(f"wrote {OUT_JSON}")
    md = build_markdown(clean)
    OUT_MD.write_text(md)
    log(f"wrote {OUT_MD}")

    # 5-line summary append
    summary = build_master_summary(clean)
    append_master_summary(summary)
    log("appended MASTER_FINDINGS summary")
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("done")


def pct(v, nd=2):
    try:
        return f"{100*float(v):+.{nd}f}%"
    except Exception:
        return "n/a"


def build_markdown(o):
    g = o.get("gates", {})
    lines = []
    lines.append("# FBQ-656 — FBQ-629 Child #1: Causal t2735u Tail-Suppression Filters for 80-92c STD NO")
    lines.append("")
    lines.append(f"**Verdict: {g.get('verdict')}**")
    lines.append("")
    lines.append("Research-only offline study. Zero live wiring. All bootstrap CIs are B=2000 gid- and ET-date-clustered; formal tests have BH and Holm multiplicity correction across all cells.")
    lines.append("")
    lines.append("## 1. Coverage & guardrails")
    cov = o.get("coverage_audit", {})
    f3c = cov.get("f3_quote_time_log", {})
    lines.append(f"- F3 quote_time_log + results.jsonl Dec-2026 real Kalshi bids/asks (spread<=0.05, pregame valid): **{f3c.get('legs'):,} ticker-sides**, {f3c.get('tickers'):,} tickers, {f3c.get('games'):,} games, **{f3c.get('dates')} ET dates** ({f3c.get('date_min')}..{f3c.get('date_max')}). Gate >=15 dates & >=23k legs: **{o.get('rules',{}).get('f3_coverage_gate')}**.")
    lines.append(f"- F3 nearest-T60 panel rows={cov.get('f3_nearest_t60_rows'):,}, F3 NO rows={cov.get('f3_no_rows'):,}; Dataset B dedup rows={cov.get('dataset_b_rows'):,}; historical real-vig NO rows={cov.get('hist_no_rows'):,}.")
    lines.append(f"- DNP/scalar excluded: results scalar={cov.get('scalar_dnp',{}).get('results_scalar_rows')}, results_scalar_sv={cov.get('scalar_dnp',{}).get('results_scalar_sv_rows')}.")
    ha = o.get("hist_real_vig_audit", {})
    lines.append(f"- Real-vig audit: banned `translated_main_fair` rows excluded from file={ha.get('n_banned_rows_excluded'):,}; used rows={ha.get('hist_rows_used'):,}; frac fair==ask used={ha.get('frac_fair_eq_ask_used'):.4f}; mean ask-fair={ha.get('mean_ask_minus_fair'):.4f}. ET slate_date joins; Nov 28-29 excluded; exact ceil taker fee `ceil(7*p*(1-p))/100`.")
    lines.append("")
    lines.append("## 2. Historical F1/F2 OOS vs B1_market_close (Kalshi mid unavailable historically)")
    lines.append("| Sport | Fold | Cell | n | Dates | Base hit | Base ROI | Model Brier delta | Model LL delta | p_Brier | p_LL |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for sport, sd in o.get("historical_f1f2", {}).items():
        for fold, fd in sd.get("folds", {}).items():
            for cname, ce in (fd.get("eval") or {}).items():
                b = ce.get("base") or {}
                bm = ce.get("model_brier") or {}
                bl = ce.get("model_ll") or {}
                lines.append(f"| {sport} | {fold} | {cname} | {b.get('n','')} | {b.get('dates','')} | {pct(b.get('hit')) if b.get('hit') is not None else 'na'} | {pct(b.get('roi_ceil')) if b.get('roi_ceil') is not None else 'na'} | {bm.get('delta', float('nan')):+.5f} | {bl.get('delta', float('nan')):+.5f} | {bm.get('p_raw', float('nan')):.4f} | {bl.get('p_raw', float('nan')):.4f} |")
    lines.append("")
    lines.append("F1/F2 historical `consensus_main`/`book_contract` legs carry close fair only; Kalshi mid is absent, so the strict dual-baseline gate (B1 AND Kalshi mid) cannot pass on F1/F2 (same structural rule as FBQ-629).")
    lines.append("")
    lines.append("## 3. Blind Dataset B (forward_tracker) 80-92c NO filter arms")
    lines.append("| Sport | Cell | Arm | n | Dates | Mean ask | Hit | ROI [date CI] | Brier d | LL d |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|---:|---:|")
    dbp = (o.get("pool_eval") or {}).get("DATASET_B", {})
    shown = 0
    for key, kv in dbp.items():
        parts = key.split("|")
        sport = parts[1]
        base = kv.get("base") or {}
        lines.append(f"| {sport} | NO_80_92 | BASE | {base.get('n','')} | {base.get('dates','')} | {base.get('mean_ask',0):.4f} | {pct(base.get('hit'))} | {pct(base.get('roi_ceil'))} [{pct((base.get('roi_date_ci') or [None,None])[0])}, {pct((base.get('roi_date_ci') or [None,None])[1])}] |  |  |")
        for a, av in (kv.get("arms") or {}).items():
            if av.get("n", 0) < MIN_CELL_N:
                continue
            if shown > 60:
                continue
            ci = av.get("roi_date_ci") or [None, None]
            mb = av.get('model_brier_delta'); ml = av.get('model_ll_delta')
            mbs = 'na' if mb is None else f'{mb:+.5f}'
            mls = 'na' if ml is None else f'{ml:+.5f}'
            lines.append(f"| {sport} | NO_80_92 | {a} | {av.get('n','')} | {av.get('dates','')} | {av.get('mean_ask',0):.4f} | {pct(av.get('hit'))} | {pct(av.get('roi_ceil'))} [{pct(ci[0])}, {pct(ci[1])}] | {mbs} | {mls} |")
            shown += 1
    lines.append("")
    lines.append("## 4. Blind F3 (Dec-2026 real Kalshi) 80-92c NO filter arms")
    lines.append("| Sport | Cell | Arm | n | Dates | Mean ask | Hit | ROI [date CI] | Brier d | LL d |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|---:|---:|")
    f3p = (o.get("pool_eval") or {}).get("F3", {})
    shown = 0
    for key, kv in f3p.items():
        parts = key.split("|")
        sport = parts[1]
        base = kv.get("base") or {}
        lines.append(f"| {sport} | NO_80_92 | BASE | {base.get('n','')} | {base.get('dates','')} | {base.get('mean_ask',0):.4f} | {pct(base.get('hit'))} | {pct(base.get('roi_ceil'))} [{pct((base.get('roi_date_ci') or [None,None])[0])}, {pct((base.get('roi_date_ci') or [None,None])[1])}] |  |  |")
        for a, av in (kv.get("arms") or {}).items():
            if av.get("n", 0) < MIN_CELL_N:
                continue
            if shown > 60:
                continue
            ci = av.get("roi_date_ci") or [None, None]
            mb = av.get('model_brier_delta'); ml = av.get('model_ll_delta')
            mbs = 'na' if mb is None else f'{mb:+.5f}'
            mls = 'na' if ml is None else f'{ml:+.5f}'
            lines.append(f"| {sport} | NO_80_92 | {a} | {av.get('n','')} | {av.get('dates','')} | {av.get('mean_ask',0):.4f} | {pct(av.get('hit'))} | {pct(av.get('roi_ceil'))} [{pct(ci[0])}, {pct(ci[1])}] | {mbs} | {mls} |")
            shown += 1
    lines.append("")
    lines.append("### 4b. Top nominal F3 arms (n>=30; not BH-significant)")
    lines.append("| Sport | Arm | n | Dates | Hit | ROI [date CI] | p_roi |")
    lines.append("|---|---|---:|---:|---:|---|---:|")
    nom_rows = []
    for key, kv in f3p.items():
        sp = key.split("|")[1] if "|" in key else key
        for a, av in (kv.get("arms") or {}).items():
            if (av or {}).get("n", 0) >= 30 and av.get("roi_ceil") is not None:
                nom_rows.append((float(av["roi_ceil"]), sp, a, av))
    nom_rows.sort(key=lambda x: x[0], reverse=True)
    for roi_, sp, a, av in nom_rows[:10]:
        ci = av.get("roi_date_ci") or [None, None]
        lines.append(f"| {sp} | {a} | {av.get('n','')} | {av.get('dates','')} | {pct(av.get('hit'))} | {pct(roi_)} [{pct(ci[0])}, {pct(ci[1])}] | {float(av.get('p_roi', 1.0)):.4f} |")
    lines.append("")
    lines.append("## 5. Maker fill-conditional simulation (diagnostic; shadow cache <15 dates)")
    ms = o.get("maker_sim", {})
    lines.append(f"- Shadow cache rows={ms.get('rows')}, dates={ms.get('dates')} ({ms.get('date_min')}..{ms.get('date_max')}); diagnostic_only_lt15_dates={ms.get('diagnostic_only_lt15_dates')}.")
    for a, cell in (ms.get("cells") or {}).items():
        if not isinstance(cell, dict):
            continue
        parts = [f"n_matched={cell.get('n_matched')}", f"n_dates={cell.get('n_dates')}"]
        for tag in ("L_bid", "L_1c"):
            x = cell.get(tag) or {}
            if x and "error" not in x:
                parts.append(f"{tag}: n_fill={x.get('n_fill')}, fill_rate={x.get('fill_rate')}, y_fill={x.get('y_fill')}, AS={x.get('adverse_vs_all')}, roi_fill={x.get('roi_fill_ceil')}, ci_date={x.get('ci_date')}")
        lines.append(f"- {a}: " + "; ".join(parts))
    lines.append("")
    lines.append("## 6. RFQ 2-leg combos & empirical cut")
    rfq = o.get("rfq_combos", {})
    for pool, pv in rfq.items():
        lines.append(f"- {pool}: empirical_cut_n={pv.get('empirical_cut_n')}, empirical_cut={pv.get('empirical_cut')}; H29 cut={H29_CUT}.")
        for sport, cv in (pv.get("cells") or {}).items():
            lines.append(f"  - {sport}: n_combos={cv.get('n_combos')}, dates={cv.get('dates')}, hit={cv.get('hit_rate'):.3f}, ROI={pct(cv.get('roi'))}, date CI={cv.get('roi_date_ci')}.")
    lines.append("")
    lines.append("## 7. Multiplicity & gates")
    mult = o.get("multiplicity", {})
    lines.append(f"- Formal tests: {mult.get('n_tests')} total; tested={mult.get('n_tested')}; pass BH q<=0.05 with direction+CI: {mult.get('n_pass_bh')} (diagnostic-only maker cells with <15 shadow dates are excluded from pass flags); pass Holm: {mult.get('n_pass_holm')}.")
    lines.append(f"- Families: {mult.get('families')}.")
    lines.append(f"- Verdict: **{g.get('verdict')}**")
    for r in g.get("reasons", []):
        lines.append(f"  - {r}")
    lines.append("")
    lines.append("## 8. Frozen evaluator / blind recompute")
    fe = o.get("frozen_evaluator", {})
    lines.append(f"- Primary F3 slice: {fe.get('primary_slice')}, n={fe.get('n')}, dates={fe.get('dates')}; arm={o.get('frozen_evaluator_arm')}, arm_n={o.get('frozen_evaluator_n')}. frozen_evaluator ran={fe.get('ran')} rc={fe.get('frozen_eval_returncode')}; blind_recompute rc={fe.get('blind_returncode')}; blind result={fe.get('blind_summary',{}).get('result') if isinstance(fe.get('blind_summary'), dict) else None}; edge_notes={fe.get('blind_summary',{}).get('edge_notes') if isinstance(fe.get('blind_summary'), dict) else None}. Temp predictions deleted; compact JSON/MD/script remain.")
    lines.append("")
    lines.append("## 9. Files")
    lines.append(f"- `research/freebuff_runs/{STEM}.py`")
    lines.append(f"- `research/freebuff_runs/{STEM}.json`")
    lines.append(f"- `research/freebuff_runs/{STEM}.md`")
    return "\n".join(lines) + "\n"


def build_master_summary(o):
    g = o.get("gates", {})
    mult = o.get("multiplicity", {})
    cov = o.get("coverage_audit", {})
    f3c = cov.get("f3_quote_time_log", {})
    f3p_ = (o.get("pool_eval") or {}).get("F3") or {}
    f3_base_roi = (((f3p_.get("F3|ALL|STD|NO_80_92") or {}).get("base") or {}).get("roi_ceil"))
    nom = []
    for key_, kv_ in f3p_.items():
        sp_ = key_.split("|")[1] if "|" in key_ else key_
        for a_, av_ in (kv_.get("arms") or {}).items():
            if (av_ or {}).get("n", 0) >= 30 and av_.get("roi_ceil") is not None:
                nom.append((float(av_["roi_ceil"]), sp_, a_, int(av_["n"]), av_.get("roi_date_ci")))
    nom.sort(reverse=True)
    if nom:
        tr_ = nom[0]
        ci_ = tr_[4] or [None, None]
        top_txt = (f"top nominal F3 arm {tr_[1]} {tr_[2]} n={tr_[3]} ROI={pct(tr_[0])} "
                   f"(date CI [{pct(ci_[0])}, {pct(ci_[1])}]); ")
    else:
        top_txt = ""
    return (
        f"## {STUDY} verified summary (2026-12-25)\n"
        f"1. **Verdict: {g.get('verdict')}** (EDGE={g.get('EDGE')}, DEPLOYABLE_FIX={g.get('DEPLOYABLE_FIX')}); causal t2735u tail-suppression filters for 80-92c STD NO on unbiased Dataset B & F3; formal tests={mult.get('n_tests')}, BH<=0.05={mult.get('n_pass_bh')}, Holm<=0.05={mult.get('n_pass_holm')}; B=2000 gid/ET-date clustered bootstrap.\n"
        f"2. **Coverage/guardrails:** F3 quote_time_log+results Dec-2026 ET dates={f3c.get('dates')}, legs={f3c.get('legs')}, gate>=15d/23k={o.get('rules',{}).get('f3_coverage_gate')}; translated_main_fair rows used=0 (banned rows={o.get('hist_real_vig_audit',{}).get('n_banned_rows_excluded')}); ET slate_date joins, Nov 28-29/DNP excluded, exact ceil taker fees, H29 1.0854 RFQ cut; maker sim via maker_fill_simulator.py on shadow_sim.parquet (diagnostic only, <15 dates); no synthetic-ask ROI claims.\n"
        f"3. **F1/F2 vs B1:** historical panels lack Kalshi mid, so strict dual-baseline (B1_market_close AND Kalshi mid) cannot pass on F1/F2; filter thresholds fitted strictly on F1/F2 train folds (real-vig consensus_main/book_contract), F2 OOS + blind F3/Dataset B evaluated.\n"
        f"4. **F3/Dataset B 80-92c NO results:** F3 ROI pass (BH q<=0.05)={g.get('f3_roi_pass_bh')}, F3 score-vs-mid pass={g.get('f3_score_pass_vs_mid_bh')}; Dataset B ROI pass={g.get('dataset_b_roi_pass_bh')}, Dataset B score pass={g.get('dataset_b_score_pass_vs_mid_bh')}; F3 base ROI={pct(f3_base_roi)}, {top_txt}fails BH multiplicity; details in JSON/markdown.\n"
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this append; frozen_evaluator arm={o.get('frozen_evaluator_arm')} n={o.get('frozen_evaluator_n')} + blind_recompute={o.get('frozen_evaluator',{}).get('blind_summary',{}).get('result') if isinstance(o.get('frozen_evaluator',{}).get('blind_summary'), dict) else 'n/a'}; temp pred dumps deleted; zero live wiring/API/secrets/bets/git push."
    )


if __name__ == "__main__":
    main()
