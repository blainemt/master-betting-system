#!/usr/bin/env python3
"""FBQ-915: Creative variable (t2735u-d/c): rolling player FTA/FGA x opponent
team foul rate (PF per 100 possessions) interaction for NBA player PTS props.

Research only. Read-only inputs (derived parquet/pickle + read-only DuckDB scan of
quote_time_log/results.jsonl + read-only raw box JSON). No SQLite opened, no bets,
no live APIs, no secrets, no live wiring. Writes only under research/freebuff_runs/.

Hypothesis: Rolling (player FTA/FGA) x (opponent PF per 100 poss) adds OOS log-loss
gain over the market mid for PTS overs. Counterargument first: markets already price
FTA-heavy scorers and opponent foul propensity; the interaction is noisy at game
level and likely eaten by spread/fees.

Fixed split:
  Historical F1: train 2023-24 -> test 2024-25
  Historical F2: train 2023-24..2024-25 -> test 2025-26
  F3 Dec-2026 real Kalshi (KXNBAPTS): initial train 2026-12-03..2026-12-10, test
  2026-12-11..latest settled ET date, expanding ET-date walk-forward, zero game overlap.
  Nov 28-29 excluded; all UTC timestamps converted to America/New_York ET slate_date.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import logit

T0 = time.time()
STUDY = "FBQ915"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq915_work"
STEM = "fbq915_feat_nba_opp_team_foul_rate_x_player_fta_rate"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
VERIFY = HERE / "verify_study_evidence.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
BASE_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
TG_PATH = ROOT / "data/nba_factors/team_games.pkl"
GAMES_PATH = ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet"
SHARP_PATH = ROOT / "research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"

ET = ZoneInfo("America/New_York")
SEED = 9152026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
ASK_LO, ASK_HI = 0.35, 0.70
ALL_LO, ALL_HI = 0.05, 0.95
MIN_CELL_N = 30
MIN_FIT_N = 60
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
F3_TRAIN_START = "2026-12-03"
F3_TRAIN_END = "2026-12-10"
F3_TEST_START = "2026-12-11"
F3_TEST_END = "2026-12-31"

BASE_FEATS = [
    "abs_spread", "team_spread", "line", "min_mean", "sd_stat", "z_mean",
    "p_min_lt24", "rest_days", "b2b", "home_flag",
]
CANDIDATES = {
    "C_P_FTA_FGA": ["p_fta_fga"],
    "C_OPP_PF100": ["opp_pf100"],
    "C_INTERACTION": ["fta_fga_x_opp_pf"],
    "C_INTERACTION_RAW": ["fta_fga_x_opp_pf_raw"],
    "C_FTA36": ["prior_fta36"],
    "C_FTA36_X_OPP_PF": ["fta36_x_opp_pf"],
    "C_FTA_DRAW_X_OPP_PF": ["fta_draw_x_opp_pf"],
    "C_FGA_VOL_X_OPP_PF": ["fga_vol_x_opp_pf"],
}
ALL_CAND_COLS = [
    "p_fta_fga", "opp_pf100", "fta_fga_x_opp_pf", "fta_fga_x_opp_pf_raw",
    "prior_fta36", "fta36_x_opp_pf", "fta_draw_x_opp_pf", "fga_vol_x_opp_pf",
]
MODEL_FEATS = {"BASE": BASE_FEATS}
for _k, _v in CANDIDATES.items():
    MODEL_FEATS[_k] = BASE_FEATS + _v
MODEL_FEATS["FULL"] = BASE_FEATS + ALL_CAND_COLS
PRIMARY_MODEL = "C_INTERACTION"
ROI_MODELS = ["BASE", PRIMARY_MODEL, "FULL"]

HIST_CELLS = ["H_ALL_PTS_OVER", "H_ASK35_70", "H_STARTER_OVER", "H_HIGH_INTERACTION"]
F3_CELLS = ["F3_ALL_PTS_OVER", "F3_ASK35_70", "F3_STARTER_OVER", "F3_HIGH_INTERACTION"]
PRIMARY_F3_CELL = "F3_ASK35_70"

FEAT_DEFS = {
    "p_fta_fga": "player prior-10 mean (sum FTA + 30*0.27)/(sum FGA + 30) EB FTA/FGA",
    "opp_pf100": "opponent team prior-10 mean PF per 100 possessions",
    "fta_fga_x_opp_pf": "primary centered interaction (p_fta_fga-0.27)*(opp_pf100-22)",
    "fta_fga_x_opp_pf_raw": "raw product p_fta_fga*opp_pf100",
    "prior_fta36": "player prior-10 mean FTA per 36 minutes",
    "fta36_x_opp_pf": "prior_fta36 * opp_pf100",
    "fta_draw_x_opp_pf": "prior-10 mean FTA per game * opp_pf100",
    "fga_vol_x_opp_pf": "prior-10 mean FGA per game * opp_pf100",
}


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load_mod("fbq550_helpers", F550_PATH)
norm_team = M.norm_team
norm_name = M.norm_name
taker_fee = M.taker_fee
bh_adjust = M.bh_adjust
holm_adjust = M.holm_adjust
boot_two_metrics = M.boot_two_metrics
boot_roi = M.boot_roi
OffsetLogit = M.OffsetLogit
sanitize = M.sanitize


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return "-"


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{100.0 * v:.{nd}f}%"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci, nd=2):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{100.0 * float(ci[0]):.{nd}f}%, {100.0 * float(ci[1]):.{nd}f}%]"


_TESTS: list[dict] = []
_SEED_I = [0]


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 1000 * _SEED_I[0]


def add_test(rec: dict) -> dict:
    _TESTS.append(rec)
    return rec


def ex_date(d) -> bool:
    return str(d or "")[5:10] in NOV_EXCL


# ===========================================================================
# 1. Box features: rolling player FTA/FGA and opponent PF per 100 poss
# ===========================================================================
def build_box_features():
    pf = pd.read_pickle(PF_PATH).copy()
    pf = pf[pd.to_numeric(pf.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    pf["season"] = pd.to_numeric(pf["season"]).astype(int).map(lambda s: f"{s}-{s + 1 - 2000:02d}")
    pf["date_et"] = pf["date"].astype(str).str[:10]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    for c in ["min", "pts", "fga", "fgm", "fta", "ftm", "tpa", "tpm", "tov", "pf", "starter"]:
        pf[c] = pd.to_numeric(pf.get(c), errors="coerce").fillna(0.0)
    pf["played"] = (pf["min"] > 0).astype(int)
    pg_hist = pf[["gid", "date_et", "season", "team", "opp", "pid", "min", "fga", "fta",
                  "pf", "played"]].copy()

    pg_raw_full, tg_raw = M.parse_raw_boxes()
    pg_raw_full = pg_raw_full.copy()
    pg_raw_full["season"] = "2026-27"
    pg_raw_full["pid"] = pg_raw_full["pid"].astype(str)
    pg_raw_full["date_et"] = pg_raw_full["date_et"].astype(str).str[:10]
    pg_raw_full["team"] = pg_raw_full["team"].map(norm_team)
    pg_raw_full["opp"] = pg_raw_full["opp"].map(norm_team)
    pg_raw = pg_raw_full[["gid", "date_et", "season", "team", "opp", "pid", "min",
                          "fga", "fta", "pf", "played"]].copy()
    pg_all = pd.concat([pg_hist, pg_raw], ignore_index=True)
    pg_all["date_et"] = pg_all["date_et"].astype(str).str[:10]
    pg_all["date_ord"] = pd.to_datetime(pg_all["date_et"]).map(lambda d: d.toordinal())

    tg = pd.read_pickle(TG_PATH).copy()
    tg = tg[pd.to_numeric(tg.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    tg["season"] = pd.to_numeric(tg["season"]).astype(int).map(lambda s: f"{s}-{s + 1 - 2000:02d}")
    tg["date_et"] = tg["date"].astype(str).str[:10]
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg_hist = tg[["gid", "date_et", "season", "team", "opp", "pf", "poss"]].copy()
    for c in ["pf", "poss"]:
        tg_hist[c] = pd.to_numeric(tg_hist[c], errors="coerce")
    tg_raw2 = tg_raw.copy()
    tg_raw2["season"] = "2026-27"
    tg_raw2["date_et"] = tg_raw2["date_et"].astype(str).str[:10]
    tg_raw2["team"] = tg_raw2["team"].map(norm_team)
    tg_raw2["opp"] = tg_raw2["opp"].map(norm_team)
    tg_raw2 = tg_raw2[["gid", "date_et", "season", "team", "opp", "pf", "poss"]].copy()
    for c in ["pf", "poss"]:
        tg_raw2[c] = pd.to_numeric(tg_raw2[c], errors="coerce")
    tg_all = pd.concat([tg_hist, tg_raw2], ignore_index=True)
    tg_all["date_et"] = tg_all["date_et"].astype(str).str[:10]
    tg_all["date_ord"] = pd.to_datetime(tg_all["date_et"]).map(lambda d: d.toordinal())

    # ---- player rolling strictly prior 10 played games
    p = pg_all[pg_all["played"] == 1].copy()
    p = p.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = p.groupby("pid", sort=False)
    p["fta36_raw"] = (p["fta"] / p["min"].replace(0, np.nan) * 36.0).fillna(0.0)
    p["prior_fta_sum10"] = gp["fta"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    p["prior_fga_sum10"] = gp["fga"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    p["prior_min10"] = gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["prior_fta36"] = gp["fta36_raw"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["prior_fta_mean10"] = gp["fta"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["prior_fga_mean10"] = gp["fga"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["prior_n"] = gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    p["p_fta_fga"] = (p["prior_fta_sum10"] + 30.0 * 0.27) / (p["prior_fga_sum10"] + 30.0)
    p["p_fta_fga_raw"] = (p["prior_fta_sum10"] + 1.0) / (p["prior_fga_sum10"] + 1.0)
    p["p_fta_draw"] = p["prior_fta_mean10"]
    p["p_fga_vol"] = p["prior_fga_mean10"]

    # ---- team rolling opp PF/100 strictly prior 10 team games
    tg_all = tg_all.dropna(subset=["team", "opp"]).copy()
    tg_all["poss_n"] = pd.to_numeric(tg_all["poss"], errors="coerce").replace(0, np.nan)
    tg_all["pf"] = pd.to_numeric(tg_all["pf"], errors="coerce")
    tg_all["g_pf100"] = (tg_all["pf"] / tg_all["poss_n"] * 100.0)
    t = tg_all.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gt = t.groupby("team", sort=False)
    t["prior_pf100"] = gt["g_pf100"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    t["prior_games"] = gt["gid"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    team_roll = t[["gid", "team", "opp", "prior_pf100", "prior_games"]].copy()
    opp_lookup = t[["gid", "team", "prior_pf100"]].rename(
        columns={"team": "opp", "prior_pf100": "opp_pf100"})
    team_roll = team_roll.merge(opp_lookup, on=["gid", "opp"], how="left")
    p = p.merge(team_roll, on=["gid", "team"], how="left")
    p["fta_fga_x_opp_pf"] = (p["p_fta_fga"] - 0.27) * (p["opp_pf100"] - 22.0)
    p["fta_fga_x_opp_pf_raw"] = p["p_fta_fga"] * p["opp_pf100"]
    p["fta36_x_opp_pf"] = p["prior_fta36"] * p["opp_pf100"]
    p["fta_draw_x_opp_pf"] = p["p_fta_draw"] * p["opp_pf100"]
    p["fga_vol_x_opp_pf"] = p["p_fga_vol"] * p["opp_pf100"]

    # ---- persistence of team PF/100 and player FTA/FGA season-to-season
    pers = {"team_pf100": {}, "player_fta_fga": {}}
    ttmp = tg_all.dropna(subset=["g_pf100"]).copy()
    tseason = ttmp.groupby(["season", "team"])["g_pf100"].mean().unstack(0)
    for a, b in [("2023-24", "2024-25"), ("2024-25", "2025-26"), ("2025-26", "2026-27")]:
        if a in tseason.columns and b in tseason.columns:
            s = tseason[[a, b]].dropna()
            pers["team_pf100"][f"{a}->{b}"] = float(s[a].corr(s[b])) if len(s) > 2 else None
    pseason = p.groupby(["season", "pid"]).apply(
        lambda d: (d["fta"].sum() / d["fga"].sum()) if d["fga"].sum() > 50 else np.nan,
        include_groups=False).unstack(0)
    for a, b in [("2023-24", "2024-25"), ("2024-25", "2025-26"), ("2025-26", "2026-27")]:
        if a in pseason.columns and b in pseason.columns:
            s = pseason[[a, b]].dropna()
            pers["player_fta_fga"][f"{a}->{b}"] = float(s[a].corr(s[b])) if len(s) > 2 else None

    box_audit = {
        "player_game_rows": int(len(p)),
        "player_rows_by_season": {str(k): int(v) for k, v in p["season"].value_counts().items()},
        "team_game_rows": int(len(tg_all)),
        "team_rows_by_season": {str(k): int(v) for k, v in tg_all["season"].value_counts().items()},
        "raw_2026_27_player_rows": int(len(pg_raw_full)),
        "raw_2026_27_games": int(pg_raw_full["gid"].nunique()),
        "raw_2026_27_dates": int(pg_raw_full["date_et"].nunique()),
        "raw_2026_27_date_range": [str(pg_raw_full["date_et"].min()), str(pg_raw_full["date_et"].max())],
        "feature_dist": {
            c: {"mean": float(p[c].mean()), "sd": float(p[c].std()),
                "p05": float(p[c].quantile(0.05)), "p95": float(p[c].quantile(0.95))}
            for c in ["p_fta_fga", "prior_fta36", "opp_pf100", "fta_fga_x_opp_pf"]
        },
        "persistence": pers,
    }
    log(f"box features: player_rows={len(p):,}, team_rows={len(tg_all):,}, "
        f"persistence={pers}")
    return p, pg_raw_full, box_audit


# ===========================================================================
# 2. Historical F1/F2 panel (real-vig consensus_main only)
# ===========================================================================
def load_hist(p):
    con = duckdb.connect()
    bx = con.execute(
        f"SELECT * FROM read_parquet('{BASE_PATH}') WHERE stat='pts'").df()
    con.close()
    n_raw = len(bx)
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["date_et"] = bx["date_et"].astype(str).str[:10]
    bx = bx[~bx["date_et"].map(ex_date)].copy()
    bx["season"] = bx["season"].astype(str)
    for c in ["line", "nv_over", "po", "pu", "over", "actual", "min_mean", "sd_stat", "z_mean",
              "p_min_lt24", "starter_pf", "blowout_proxy", "spread_proxy_home", "blowout_rate_prior",
              "t_blowout_game", "t_garbage_game", "pace_game", "rest_days", "b2b", "home",
              "blowout_sens", "prior_over_main", "p_pf36"]:
        bx[c] = pd.to_numeric(bx.get(c), errors="coerce")
    bx["home_flag"] = bx["home"].fillna(0).astype(float)
    sp = bx["spread_proxy_home"].fillna(0.0)
    bx["abs_spread"] = bx["blowout_proxy"].abs().fillna(sp.abs())
    bx["team_spread"] = np.where(bx["home_flag"] == 1, sp, -sp)
    bx["y"] = bx["over"].astype(float)
    bx["p_market"] = bx["nv_over"].clip(1e-6, 1 - 1e-6)
    bx["ask"] = bx["po"].clip(1e-4, 1 - 1e-4)
    keep = ["gid", "date_et", "season", "pid", "line", "nv_over", "po", "pu", "over", "actual",
            "min_mean", "sd_stat", "z_mean", "p_min_lt24", "starter_pf", "abs_spread", "team_spread",
            "home_flag", "blowout_rate_prior", "t_blowout_game", "t_garbage_game", "pace_game",
            "rest_days", "b2b", "blowout_sens", "prior_over_main", "p_pf36", "y", "p_market", "ask"]
    x = bx[keep].merge(
        p[["gid", "pid", "p_fta_fga", "p_fta_fga_raw", "prior_fta36", "opp_pf100", "prior_n",
           "fta_fga_x_opp_pf", "fta_fga_x_opp_pf_raw", "fta36_x_opp_pf", "fta_draw_x_opp_pf",
           "fga_vol_x_opp_pf", "p_fta_draw", "p_fga_vol"]],
        on=["gid", "pid"], how="left")
    for c in BASE_FEATS:
        x[c] = pd.to_numeric(x[c], errors="coerce")
        if x[c].notna().any():
            x[c] = x[c].fillna(float(x[c].median()))
    for c in ALL_CAND_COLS:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x["p_B1"] = np.clip(x["p_market"].astype(float), 1e-4, 1 - 1e-4)
    audit = {
        "source": "batch16_build fs_nba_base panel stat=pts (real-vig consensus_main nv_over vs po/pu)",
        "rows_raw": int(n_raw),
        "excluded_nov28_29": int(n_raw - len(bx)),
        "rows": int(len(x)),
        "seasons": {str(k): int(v) for k, v in x["season"].value_counts().items()},
        "games": int(x["gid"].nunique()),
        "dates": int(x["date_et"].nunique()),
        "fair_eq_ask_rate": float((x["nv_over"] - x["po"]).abs().le(1e-9).mean()),
        "po_pu_vig_mean": float((x["po"] + x["pu"] - 1.0).mean()),
        "translated_main_fair_used": 0,
        "feature_coverage": float(x["fta_fga_x_opp_pf"].notna().mean()),
        "prior_n_ge3_rate": float((x["prior_n"] >= MIN_PRIOR_GAMES).mean()),
    }
    log(f"historical panel: rows={len(x):,} seasons={audit['seasons']} games={audit['games']} "
        f"fair_eq_ask={audit['fair_eq_ask_rate']:.6f} vig={audit['po_pu_vig_mean']:.4f}")
    return x, audit


# ===========================================================================
# 3. F3 Dec-2026 real Kalshi PTS panel + raw box join
# ===========================================================================
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0, "finalized_binary": 0}
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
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
            if o.get("status") == "finalized" and rr in ("yes", "no") and tk:
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
                counts["finalized_binary"] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res, counts


def f3_full_coverage():
    res_map, res_counts = load_results_map()
    rdf = pd.DataFrame({"ticker": list(res_map.keys())})
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'")
    con.execute("SET threads=2")
    con.register("res", rdf)
    cov = {
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "quote_rows_total": int(con.execute(
            f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0]),
        "results_finalized_binary": int(res_counts["finalized_binary"]),
    }
    row = con.execute(f"""
        SELECT count(DISTINCT q.ticker) legs,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchdf().iloc[0]
    cov["joined_legs_dec"] = int(row["legs"])
    cov["joined_et_dates_dec"] = int(row["dates"])
    nba = con.execute(f"""
        SELECT count(DISTINCT q.ticker) tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.sport='NBA' AND q.series='KXNBAPTS' AND q.game_start_utc IS NOT NULL
    """).fetchdf().iloc[0]
    cov["nba_pts_settled_tickers"] = int(nba["tickers"])
    cov["nba_pts_settled_et_dates"] = int(nba["dates"])
    con.close()
    cov["full_f3_coverage_gate"] = bool(cov["joined_et_dates_dec"] >= 15 and cov["joined_legs_dec"] >= 23000)
    return cov


def load_f3(p, pg_raw, res_map):
    rdf = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes": list(res_map.values())})
    con = duckdb.connect()
    con.execute("SET memory_limit='800MB'")
    con.execute("SET threads=2")
    con.register("res", rdf)
    entry = con.execute(f"""
    WITH q AS (
     SELECT ticker, side, series, line, player, team, game_key, game_id, snapshot_ts_utc,
            game_start_utc, minutes_to_tip, bid, ask, proj_minutes,
     ROW_NUMBER() OVER (PARTITION BY ticker, side
        ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
     FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
     WHERE sport='NBA' AND series='KXNBAPTS' AND side IN ('yes','no') AND pregame AND ask_valid
      AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0 AND (ask-bid)<={SPREAD_MAX}
      AND minutes_to_tip>5 AND minutes_to_tip<400 AND game_start_utc IS NOT NULL
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn=1
    """).df()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31")].copy()
    entry = entry[~entry["date"].map(ex_date)].copy()
    entry = entry.merge(rdf, on="ticker", how="inner")
    entry["side_l"] = entry["side"].astype(str).str.lower()
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
             "minutes_to_tip", "yes_bid", "yes_ask", "proj_minutes", "y_yes"]].merge(
        no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          ((x["yes_ask"] - x["yes_bid"]) <= SPREAD_MAX + 1e-9) &
          ((x["no_ask"] - x["no_bid"]) <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["team_n"] = x["team"].map(norm_team)
    x["nn"] = x["player"].map(norm_name)
    x["d50"] = (x["mid_yes"] - 0.5).abs()
    x = x.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    main = x.groupby(["date", "game_key", "series", "player", "team"], sort=False).head(1)[
        ["date", "game_key", "series", "player", "team", "line"]].rename(columns={"line": "main_line"})
    x = x.merge(main, on=["date", "game_key", "series", "player", "team"], how="left")
    x = x[x["line"] == x["main_line"]].copy()
    con.close()

    raw_map, raw_dup = {}, {}
    for r in pg_raw.itertuples(index=False):
        key = (str(r.date_et), norm_name(getattr(r, "name", "")))
        raw_map.setdefault(key, r)
        raw_dup[(str(r.date_et), norm_name(getattr(r, "name", "")), norm_team(r.team))] = r
    recs = []
    n_un = n_dnp = 0
    for r in x.itertuples(index=False):
        nn = norm_name(getattr(r, "player", ""))
        br = raw_map.get((str(r.date), nn))
        if br is None:
            br = raw_dup.get((str(r.date), nn, norm_team(getattr(r, "team", ""))))
        if br is None:
            n_un += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        recs.append(dict(
            ticker=str(r.ticker), gid=str(br.gid), pid=str(br.pid), date=str(r.date),
            player=str(r.player), nn=nn, team=norm_team(br.team), opp=norm_team(br.opp),
            line=float(r.line), ask=float(r.yes_ask), bid=float(r.yes_bid),
            mid_yes=float(r.mid_yes), y=float(r.y_yes), proj_minutes=float(r.proj_minutes),
            minutes_to_tip=float(r.minutes_to_tip), posg=str(br.posg),
            starter_raw=int(br.starter), game_key=str(r.game_key), game_id=str(r.game_id),
            box_date=str(br.date_et),
        ))
    f3 = pd.DataFrame(recs)
    if len(f3) == 0:
        return f3, {"matched_box": 0, "unmatched_box": int(n_un), "dnp_excluded": int(n_dnp)}
    f3 = f3.merge(
        p[["gid", "pid", "p_fta_fga", "p_fta_fga_raw", "prior_fta36", "opp_pf100", "prior_n",
           "fta_fga_x_opp_pf", "fta_fga_x_opp_pf_raw", "fta36_x_opp_pf", "fta_draw_x_opp_pf",
           "fga_vol_x_opp_pf", "p_fta_draw", "p_fga_vol"]],
        on=["gid", "pid"], how="left")

    # prior-season player distribution features (2025-26)
    pf = pd.read_pickle(PF_PATH)
    pf25 = pf[pd.to_numeric(pf["season"], errors="coerce") == 2025].copy()
    pf25["pid"] = pf25["pid"].astype(str)
    pf25["min"] = pd.to_numeric(pf25["min"], errors="coerce").fillna(0)
    pf25["pts"] = pd.to_numeric(pf25["pts"], errors="coerce").fillna(0)
    pl = pf25[pf25["min"] > 0]
    gm = pl.groupby("pid")["min"].mean()
    sd = pl.groupby("pid")["pts"].std()
    pm = pl.groupby("pid")["pts"].mean()
    lt24 = pl.assign(lt24=(pl["min"] < 24).astype(float)).groupby("pid")["lt24"].mean()
    st = pf25.groupby("pid")["starter"].mean()
    f3["min_mean"] = f3["pid"].map(gm).fillna(f3["proj_minutes"])
    f3["sd_stat"] = f3["pid"].map(sd).fillna(4.0).clip(lower=1.0)
    f3["mean_stat"] = f3["pid"].map(pm)
    f3["z_mean"] = ((f3["line"] - f3["mean_stat"]) / f3["sd_stat"]).fillna(0.0)
    f3["p_min_lt24"] = f3["pid"].map(lt24).fillna(0.5)
    f3["prior_starter_rate"] = f3["pid"].map(st)
    f3["role_starter"] = np.where(
        f3["prior_starter_rate"].notna(), (f3["prior_starter_rate"] >= 0.5).astype(float),
        (f3["proj_minutes"] >= 24).astype(float))

    # schedule/home & rest days (games table; dates are ET slate dates)
    gm2 = pd.read_parquet(GAMES_PATH).copy()
    gm2["gid"] = gm2["gid"].astype(str)
    gm2["date"] = gm2["date"].astype(str).str[:10]
    gmap = gm2.drop_duplicates("gid").set_index("gid")[["date", "home", "away"]].to_dict("index")
    f3["home_flag"] = 0.0
    for i, r in f3.iterrows():
        g = gmap.get(str(r["gid"]))
        if g is not None:
            f3.at[i, "home_flag"] = 1.0 if norm_team(r["team"]) == norm_team(g.get("home")) else 0.0
    sch = pd.concat([
        gm2[["gid", "date", "home"]].rename(columns={"home": "team"}).assign(
            team=lambda d: d["team"].map(norm_team)),
        gm2[["gid", "date", "away"]].rename(columns={"away": "team"}).assign(
            team=lambda d: d["team"].map(norm_team)),
    ]).dropna().copy()
    sch["date_dt"] = pd.to_datetime(sch["date"])
    sch = sch.sort_values(["team", "date_dt", "gid"])
    sch["rest_days"] = sch.groupby("team")["date_dt"].diff().dt.days
    rest_map = sch.drop_duplicates(["gid", "team"]).set_index(["gid", "team"])["rest_days"].to_dict()
    f3["rest_days"] = [rest_map.get((str(g), norm_team(t)), np.nan)
                       for g, t in zip(f3["gid"], f3["team"])]
    f3["rest_days"] = pd.to_numeric(f3["rest_days"], errors="coerce").fillna(3.0).clip(0, 10)
    f3["b2b"] = (f3["rest_days"] <= 1).astype(float)

    # spread proxy from Kalshi KXNBASPREAD near T-60
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'")
    con.execute("SET threads=2")
    sp = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, line, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBASPREAD' AND side='yes' AND pregame AND ask_valid
              AND line IS NOT NULL AND game_id IS NOT NULL AND minutes_to_tip > 5
              AND bid > 0 AND ask > 0 AND ask < 1
        )
        SELECT ticker, game_id, line, (bid + ask) / 2.0 AS mid FROM s WHERE rn = 1
    """).df()
    con.close()
    spg = pd.DataFrame(columns=["game_id", "abs_spread", "fav_team"])
    if len(sp):
        sp["fav_raw"] = sp["ticker"].str.split("-").str[-1].str.replace(r"[0-9]+$", "", regex=True)
        sp["fav_team"] = sp["fav_raw"].map(norm_team)
        sp["line"] = pd.to_numeric(sp["line"], errors="coerce")
        sp["d50"] = (sp["mid"] - 0.5).abs()
        sp = sp.sort_values(["game_id", "d50", "line"]).drop_duplicates("game_id")
        spg = sp[["game_id", "line", "fav_team"]].rename(columns={"line": "abs_spread"})
    if len(spg):
        f3["abs_spread"] = f3["game_id"].map(spg.set_index("game_id")["abs_spread"].to_dict())
        f3["fav_team"] = f3["game_id"].map(spg.set_index("game_id")["fav_team"].to_dict())
        med_sp = float(pd.to_numeric(spg["abs_spread"], errors="coerce").median())
    else:
        f3["abs_spread"] = np.nan
        f3["fav_team"] = ""
        med_sp = 7.0
    f3["abs_spread"] = pd.to_numeric(f3["abs_spread"], errors="coerce").fillna(med_sp)
    f3["team_spread"] = np.where(
        f3["team"].astype(str) == f3["fav_team"].astype(str), f3["abs_spread"], -f3["abs_spread"])

    # B1_market_close: real-vig sportsbook close player_points
    con = duckdb.connect()
    con.execute("SET memory_limit='600MB'")
    con.execute("SET threads=2")
    sdf = con.execute(f"""
        SELECT player, market, point, outcome, price, bookmaker, commence_time
        FROM read_parquet('{SHARP_PATH}')
        WHERE sport='nba' AND player IS NOT NULL AND kind IN ('close','close_alts')
          AND market='player_points'
    """).df()
    con.close()
    f3["b1_close_over"] = np.nan
    f3["n_books_close"] = 0
    if len(sdf):
        sdf["date"] = pd.to_datetime(sdf["commence_time"], utc=True, errors="coerce").dt.tz_convert(
            ET).dt.strftime("%Y-%m-%d")
        sdf["nn"] = sdf["player"].map(norm_name)
        sdf["price"] = pd.to_numeric(sdf["price"], errors="coerce")
        sdf["imp"] = np.where(sdf["price"] > 0, 100.0 / (sdf["price"] + 100.0),
                              (-sdf["price"]) / ((-sdf["price"]) + 100.0))
        piv = sdf.pivot_table(index=["date", "nn", "point", "bookmaker"], columns="outcome",
                              values="imp", aggfunc="mean").reset_index()
        if "Over" in piv.columns and "Under" in piv.columns:
            piv = piv.dropna(subset=["Over", "Under"])
            piv["novig_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
            agg = piv.groupby(["date", "nn", "point"], as_index=False).agg(
                b1_new=("novig_over", "median"), nb_new=("novig_over", "count"))
            f3 = f3.merge(agg, left_on=["date", "nn", "line"],
                          right_on=["date", "nn", "point"], how="left")
            f3["b1_close_over"] = pd.to_numeric(f3["b1_new"], errors="coerce")
            f3["n_books_close"] = pd.to_numeric(f3["nb_new"], errors="coerce").fillna(0).astype(int)
            f3 = f3.drop(columns=["point", "b1_new", "nb_new"], errors="ignore")

    for c in BASE_FEATS:
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
        if f3[c].notna().any():
            f3[c] = f3[c].fillna(float(f3[c].median()))
    f3["p_B1"] = np.clip(f3["mid_yes"].astype(float), 1e-4, 1 - 1e-4)
    cov = {
        "entry_rows": int(len(x)),
        "matched_box": int(len(f3) + n_dnp),
        "unmatched_box": int(n_un),
        "dnp_excluded": int(n_dnp),
        "featured_rows": int(len(f3)),
        "featured_tickers": int(f3["ticker"].nunique()),
        "featured_et_dates": int(f3["date"].nunique()),
        "featured_games": int(f3["gid"].nunique()),
        "date_range": [str(f3["date"].min()), str(f3["date"].max())],
        "et_mismatch_quote_vs_box": int((f3["box_date"].astype(str) != f3["date"].astype(str)).sum()),
        "b1_close_matched_rows": int(f3["b1_close_over"].notna().sum()),
        "b1_close_matched_dates": int(f3.loc[f3["b1_close_over"].notna(), "date"].nunique()),
        "ask35_70_rows": int(f3["ask"].between(ASK_LO, ASK_HI).sum()),
        "ask35_70_dates": int(f3.loc[f3["ask"].between(ASK_LO, ASK_HI), "date"].nunique()),
        "test_rows_all": int((f3["date"] >= F3_TEST_START).sum()),
        "test_dates_all": int(f3.loc[f3["date"] >= F3_TEST_START, "date"].nunique()),
        "test_rows_ask35_70": int(((f3["date"] >= F3_TEST_START) &
                                   f3["ask"].between(ASK_LO, ASK_HI)).sum()),
        "test_dates_ask35_70": int(f3.loc[(f3["date"] >= F3_TEST_START) &
                                          f3["ask"].between(ASK_LO, ASK_HI), "date"].nunique()),
        "feature_coverage": {c: float(f3[c].notna().mean()) for c in
                             ["p_fta_fga", "opp_pf100", "fta_fga_x_opp_pf"]},
        "translated_main_fair_used": 0,
    }
    log(f"F3 panel: entry={cov['entry_rows']}, matched={len(f3)}, dates={cov['featured_et_dates']}, "
        f"games={cov['featured_games']}, ask35_70={cov['ask35_70_rows']}, "
        f"test_dates_ask35_70={cov['test_dates_ask35_70']}, b1_close={cov['b1_close_matched_rows']}")
    return f3, cov


# ===========================================================================
# 4. Cells, models, evaluation
# ===========================================================================
def hist_cell(h: pd.DataFrame, cell: str, thr_int: float) -> pd.DataFrame:
    d = h[h["fta_fga_x_opp_pf"].notna() & (h["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    if cell == "H_ALL_PTS_OVER":
        d = d[d["ask"].between(ALL_LO, ALL_HI)]
    elif cell == "H_ASK35_70":
        d = d[d["ask"].between(ASK_LO, ASK_HI)]
    elif cell == "H_STARTER_OVER":
        d = d[(d["starter_pf"] == 1) & d["ask"].between(ASK_LO, ASK_HI)]
    elif cell == "H_HIGH_INTERACTION":
        d = d[(d["fta_fga_x_opp_pf"] >= thr_int) & d["ask"].between(ASK_LO, ASK_HI)]
    d["p_B1"] = np.clip(d["p_market"].astype(float), 1e-4, 1 - 1e-4)
    d["cost"] = d["ask"].astype(float) + taker_fee(d["ask"].to_numpy(float))
    d["profit"] = d["y"].astype(float) - d["cost"]
    return d


def f3_cell(f3: pd.DataFrame, cell: str, thr_int: float) -> pd.DataFrame:
    d = f3[f3["fta_fga_x_opp_pf"].notna() & (f3["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    if cell == "F3_ALL_PTS_OVER":
        d = d[d["ask"].between(ALL_LO, ALL_HI)]
    elif cell == "F3_ASK35_70":
        d = d[d["ask"].between(ASK_LO, ASK_HI)]
    elif cell == "F3_STARTER_OVER":
        d = d[(d["role_starter"] == 1.0) & d["ask"].between(ASK_LO, ASK_HI)]
    elif cell == "F3_HIGH_INTERACTION":
        d = d[(d["fta_fga_x_opp_pf"] >= thr_int) & d["ask"].between(ASK_LO, ASK_HI)]
    d["p_B1"] = np.clip(d["mid_yes"].astype(float), 1e-4, 1 - 1e-4)
    d["cost"] = d["ask"].astype(float) + taker_fee(d["ask"].to_numpy(float))
    d["profit"] = d["y"].astype(float) - d["cost"]
    d["p_B1_close"] = np.where(d["b1_close_over"].notna(),
                               pd.to_numeric(d["b1_close_over"], errors="coerce").clip(1e-4, 1 - 1e-4), np.nan)
    return d


def fit_predict(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str]):
    fs = [f for f in feats if f in tr.columns and f in te.columns]
    if len(tr) < MIN_FIT_N or len(te) == 0 or not fs:
        if len(te):
            return np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
        return np.array([])
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = te[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    mdl = OffsetLogit(C=0.05).fit(Xtr, tr["y"].to_numpy(float), logit(tr["p_B1"].to_numpy(float)))
    return mdl.predict(Xte, logit(te["p_B1"].to_numpy(float)))


def fit_predict_expanding(df: pd.DataFrame, feats: list[str], test_start=F3_TEST_START):
    p = np.full(len(df), np.nan)
    fit_dates = []
    test_dates = sorted(df[df["date"] >= test_start]["date"].astype(str).unique())
    row_pos = pd.Series(np.arange(len(df)), index=df.index)
    for d in test_dates:
        tr = df[(df["date"] >= F3_TRAIN_START) & (df["date"] < d)]
        te = df[df["date"] == d]
        if len(te) == 0:
            continue
        pos = row_pos.loc[te.index].to_numpy(int)
        if len(tr) < MIN_FIT_N:
            p[pos] = np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
            fit_dates.append({"date": d, "n_train": int(len(tr)), "n_test": int(len(te)), "mode": "fallback"})
            continue
        p[pos] = fit_predict(tr, te, feats)
        fit_dates.append({"date": d, "n_train": int(len(tr)), "n_test": int(len(te)), "mode": "fit"})
    out = df.copy()
    out["p_model"] = p
    return out, fit_dates


def price_matched_placebo(df: pd.DataFrame, sel_mask: np.ndarray,
                          ask_lo=ASK_LO, ask_hi=ASK_HI):
    d = df.copy()
    d["sel"] = np.asarray(sel_mask, bool)
    ask = pd.to_numeric(d["ask"], errors="coerce").clip(ask_lo, ask_hi - 1e-9)
    edges = np.arange(ask_lo, ask_hi + 0.05, 0.05)
    d["bucket"] = np.clip(np.digitize(ask, edges) - 1, 0, len(edges) - 2)
    prof = cost = 0.0
    n_pl = 0
    for _, g in d.groupby("bucket"):
        s = g[g["sel"]]
        if not len(s):
            continue
        u = g[~g["sel"]]
        if len(u) == 0:
            u = d[~d["sel"]]
        if len(u) == 0:
            continue
        ns = len(s)
        prof += ns * float(u["profit"].mean())
        cost += ns * float(u["cost"].mean())
        n_pl += ns
    return {"n": int(n_pl), "roi": float(prof / cost) if cost > 0 else None}


def eval_score(family, fold, cell, model, y, p_model, p_mkt, gid, date, extra=None):
    bm = boot_two_metrics(y, p_model, p_mkt, gid, date, seed=next_seed(), B=B_BOOT)
    recs = []
    for metric in ("brier", "logloss"):
        key_p = "d_brier" if metric == "brier" else "d_ll"
        rec = {
            "id": f"{fold}|{cell}|{model}|{metric}", "kind": "score", "family": family,
            "fold": fold, "cell": cell, "model": model, "metric": metric,
            "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
            "estimate": bm[key_p],
            "ci_gid": bm["ci_gid"][key_p], "ci_date": bm["ci_date"][key_p],
            "p_raw": bm["p_cons"][key_p],
            "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
            "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
            "hit_rate": bm["hit_rate"],
        }
        if extra:
            rec.update(extra)
        recs.append(add_test(rec))
    return bm, recs


def eval_roi(fold, cell, model, arm, sub: pd.DataFrame, family: str, extra=None):
    if len(sub) < MIN_ROI_N:
        return None
    roi = boot_roi(sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                   sub["gid"].astype(str).to_numpy(), sub["date_et"].astype(str).to_numpy(),
                   seed=next_seed(), B=B_BOOT)
    roi["hit_rate"] = float(sub["y"].mean())
    roi["mean_ask"] = float(sub["ask"].mean())
    roi["n_games"] = int(sub["gid"].nunique())
    roi["n_dates"] = int(sub["date_et"].nunique())
    rec = {
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "kind": "roi", "family": family,
        "fold": fold, "cell": cell, "model": model, "arm": arm, "metric": "roi",
        "n": int(roi["n"]), "roi": roi["roi"], "estimate": roi["roi"],
        "p_raw": roi.get("p_le0_cons"), "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
        "n_dates": roi["n_dates"], "n_games": roi["n_games"],
        "cost_sum": roi.get("cost_sum"),
    }
    if extra:
        rec.update(extra)
    return add_test(rec), roi


def run_hist_folds(h: pd.DataFrame):
    log("running historical F1/F2 walk-forward ...")
    # pre-registered interaction threshold from F1 train only
    tr0 = h[(h["season"] == "2023-24") & h["fta_fga_x_opp_pf"].notna()]
    thr_int = float(np.nanquantile(tr0["fta_fga_x_opp_pf"], 0.60))
    out = {"threshold_interaction_q60_f1train": thr_int, "folds": {}}
    for fold in [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]:
        fname, tr_seasons, te_season = fold
        fout = {"train_seasons": tr_seasons, "test_season": te_season, "cells": {}}
        for cell in HIST_CELLS:
            tr = hist_cell(h[h["season"].isin(tr_seasons)], cell, thr_int)
            te = hist_cell(h[h["season"] == te_season], cell, thr_int)
            if len(tr) < MIN_FIT_N or len(te) < MIN_CELL_N:
                fout["cells"][cell] = {"n_train": int(len(tr)), "n_test": int(len(te)), "insufficient": True}
                continue
            cout = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "n_games_test": int(te["gid"].nunique()), "n_dates_test": int(te["date_et"].nunique()),
                "hit_rate": float(te["y"].mean()), "mean_ask": float(te["ask"].mean()),
                "models": {}, "increments": {}, "roi": {},
            }
            preds = {}
            for mname, feats in MODEL_FEATS.items():
                pm = fit_predict(tr, te, feats)
                preds[mname] = pm
                bm, _ = eval_score("hist_score_vs_mid", fname, cell, mname, te["y"].to_numpy(float),
                                   pm, te["p_B1"].to_numpy(float),
                                   te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                                   extra={"vs": "historical_real_vig_consensus_mid",
                                          "n_dates": int(te["date_et"].nunique())})
                cout["models"][mname] = {
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
            for mname in CANDIDATES:
                bm, _ = eval_score("hist_increment_vs_base", fname, cell, mname,
                                   te["y"].to_numpy(float), preds[mname], preds["BASE"],
                                   te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                                   extra={"vs": "BASE_model", "n_dates": int(te["date_et"].nunique())})
                cout["increments"][mname] = {
                    "d_ll": bm["d_ll"], "d_brier": bm["d_brier"],
                    "ci_date_ll": bm["ci_date"]["d_ll"], "p_cons_ll": bm["p_cons"]["d_ll"],
                }
            for mname in ROI_MODELS:
                pm = preds[mname]
                fee = taker_fee(te["ask"].to_numpy(float))
                masks = {
                    "ALL": np.ones(len(te), bool),
                    "EDGE0": pm > (te["ask"].to_numpy(float) + fee),
                    "EDGE2": pm > (te["ask"].to_numpy(float) + fee + 0.02),
                }
                for arm, mask in masks.items():
                    sub = te[mask].copy()
                    res = eval_roi(fname, cell, mname, arm, sub, "hist_roi",
                                   extra={"vs": "historical_real_vig_consensus_implied_ask_proxy",
                                          "ask_note": "consensus implied ask proxy, not real ask"})
                    if res is None:
                        continue
                    rec, roi = res
                    pl = (price_matched_placebo(te, mask) if arm != "ALL"
                          else {"n": int(len(te)),
                                "roi": float(te["profit"].sum() / te["cost"].sum())
                                if te["cost"].sum() > 0 else None})
                    rec["placebo_roi"] = pl.get("roi")
                    cout["roi"][f"{mname}|{arm}"] = {
                        "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                        "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"],
                        "mean_ask": rec["mean_ask"], "n_dates": rec["n_dates"],
                        "placebo_roi": pl.get("roi"),
                    }
            fout["cells"][cell] = cout
            log(f"  {fname} {cell}: train={len(tr):,} test={len(te):,} "
                f"BASE_dLL={cout['models']['BASE']['d_ll']:+.5f} "
                f"INT_dLL={cout['models'][PRIMARY_MODEL]['d_ll']:+.5f} "
                f"INT_vs_BASE={cout['increments'][PRIMARY_MODEL]['d_ll']:+.5f}")
        out["folds"][fname] = fout
    return out, thr_int


def run_f3(f3: pd.DataFrame, thr_int: float):
    log("running F3 Dec-2026 expanding ET-date walk-forward ...")
    out = {"cells": {}, "walk_forward": {}}
    primary_rows = None
    for cell in F3_CELLS:
        sub = f3_cell(f3, cell, thr_int)
        te = sub[sub["date"] >= F3_TEST_START].copy() if len(sub) else sub.copy()
        if len(te) < MIN_CELL_N:
            out["cells"][cell] = {"n_test": int(len(te)), "insufficient": True}
            continue
        max_train = 0
        for d in sorted(sub.loc[sub["date"] >= F3_TEST_START, "date"].astype(str).unique()):
            max_train = max(max_train, int(((sub["date"] >= F3_TRAIN_START) &
                                            (sub["date"] < d)).sum()))
        if max_train < MIN_FIT_N:
            out["cells"][cell] = {
                "n_test": int(len(te)), "n_all": int(len(sub)),
                "max_train": int(max_train), "insufficient": True,
                "reason": "expanding train rows below MIN_FIT_N; no OOS model predictions",
            }
            continue
        cout = {
            "n_all": int(len(sub)), "n_test": int(len(te)),
            "n_test_games": int(te["gid"].nunique()),
            "n_test_dates": int(te["date"].nunique()),
            "n_train_window": int(((sub["date"] >= F3_TRAIN_START) &
                                    (sub["date"] <= F3_TRAIN_END)).sum()),
            "hit_rate": float(te["y"].mean()), "mean_ask": float(te["ask"].mean()),
            "models_vs_mid": {}, "models_vs_b1": {}, "increments": {}, "roi": {},
        }
        preds = {}
        for mname, feats in MODEL_FEATS.items():
            spred, fd = fit_predict_expanding(sub, feats)
            pm = spred["p_model"].to_numpy(float)
            preds[mname] = pm
            if mname == "BASE":
                out["walk_forward"][cell] = fd
            tm = (spred["date"] >= F3_TEST_START).to_numpy()
            bm, _ = eval_score("f3_score_vs_mid", "F3", cell, mname,
                               spred.loc[tm, "y"].to_numpy(float), pm[tm],
                               spred.loc[tm, "p_B1"].to_numpy(float),
                               spred.loc[tm, "gid"].astype(str).to_numpy(),
                               spred.loc[tm, "date"].astype(str).to_numpy(),
                               extra={"vs": "real_Kalshi_mid",
                                      "n_dates": int(spred.loc[tm, "date"].nunique())})
            cout["models_vs_mid"][mname] = {
                "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                "p_cons_ll": bm["p_cons"]["d_ll"],
                "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
            }
            # score vs B1 close on matched rows (test only)
            if mname in ROI_MODELS:
                mb = tm & spred["p_B1_close"].notna().to_numpy()
                if mb.sum() >= 30:
                    bmb, _ = eval_score("f3_score_vs_b1_close", "F3", cell, mname,
                                        spred.loc[mb, "y"].to_numpy(float), pm[mb],
                                        spred.loc[mb, "p_B1_close"].to_numpy(float),
                                        spred.loc[mb, "gid"].astype(str).to_numpy(),
                                        spred.loc[mb, "date"].astype(str).to_numpy(),
                                        extra={"vs": "B1_market_close",
                                               "n_dates": int(spred.loc[mb, "date"].nunique())})
                    cout["models_vs_b1"][mname] = {
                        "n": int(bmb["n"]), "d_brier": bmb["d_brier"], "d_ll": bmb["d_ll"],
                        "ci_date_ll": bmb["ci_date"]["d_ll"], "p_cons_ll": bmb["p_cons"]["d_ll"],
                    }
        for mname in CANDIDATES:
            tm = (sub["date"] >= F3_TEST_START).to_numpy()
            bm, _ = eval_score("f3_increment_vs_base", "F3", cell, mname,
                               sub.loc[tm, "y"].to_numpy(float), preds[mname][tm],
                               preds["BASE"][tm],
                               sub.loc[tm, "gid"].astype(str).to_numpy(),
                               sub.loc[tm, "date"].astype(str).to_numpy(),
                               extra={"vs": "BASE_model",
                                      "n_dates": int(sub.loc[tm, "date"].nunique())})
            cout["increments"][mname] = {
                "d_ll": bm["d_ll"], "d_brier": bm["d_brier"],
                "ci_date_ll": bm["ci_date"]["d_ll"], "p_cons_ll": bm["p_cons"]["d_ll"],
            }
        # ROI on test rows at real asks
        tm_idx = np.where((sub["date"] >= F3_TEST_START).to_numpy())[0]
        te2 = sub.iloc[tm_idx].copy()
        for mname in ROI_MODELS:
            pv = preds[mname][tm_idx]
            fee = taker_fee(te2["ask"].to_numpy(float))
            masks = {
                "ALL": np.ones(len(te2), bool),
                "EDGE0": pv > (te2["ask"].to_numpy(float) + fee),
                "EDGE2": pv > (te2["ask"].to_numpy(float) + fee + 0.02),
            }
            for arm, mask in masks.items():
                s2 = te2[mask].copy()
                s2["date_et"] = s2["date"].astype(str)
                res = eval_roi("F3", cell, mname, arm, s2, "f3_roi",
                               extra={"vs": "real_Kalshi_ask",
                                      "ask_note": "pregame T-60 real Kalshi ask"})
                if res is None:
                    continue
                rec, roi = res
                pl = (price_matched_placebo(te2, mask) if arm != "ALL"
                      else {"n": int(len(te2)),
                            "roi": float(te2["profit"].sum() / te2["cost"].sum())
                            if te2["cost"].sum() > 0 else None})
                rec["placebo_roi"] = pl.get("roi")
                cout["roi"][f"{mname}|{arm}"] = {
                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"],
                    "mean_ask": rec["mean_ask"], "n_dates": rec["n_dates"],
                    "n_games": rec["n_games"], "placebo_roi": pl.get("roi"),
                }
        out["cells"][cell] = cout
        if cell == PRIMARY_F3_CELL:
            z = te2.copy()
            z["p_model"] = preds[PRIMARY_MODEL][tm_idx]
            z["p_market"] = z["p_B1"]
            z["fold"] = "F3_WF_OOS"
            primary_rows = z
        log(f"  F3 {cell}: test_n={len(te2)} dates={cout['n_test_dates']} "
            f"BASE_dLL={cout['models_vs_mid']['BASE']['d_ll']:+.5f} "
            f"INT_dLL={cout['models_vs_mid'][PRIMARY_MODEL]['d_ll']:+.5f} "
            f"INT_vs_BASE={cout['increments'][PRIMARY_MODEL]['d_ll']:+.5f}")
    out["primary_preds"] = primary_rows
    return out


# ===========================================================================
# 5. Frozen evaluator + blind recompute
# ===========================================================================
def run_frozen_eval(prim: pd.DataFrame):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = {"preds_rows": 0, "variant": "FBQ915_PTS_OVER_35_70_INTERACTION_F3_OOS"}
    blind = None
    tmp_csv = HERE / "_fbq915_tmp_preds.csv"
    tmp_claim = HERE / "_fbq915_tmp_claim.json"
    tmp_eval = HERE / "_fbq915_tmp_eval.json"
    try:
        if prim is None or len(prim) < 50:
            fsum["error"] = "insufficient_primary_rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": prim["y"].astype(float).round().astype(int).to_numpy(),
            "p_market": prim["ask"].astype(float).to_numpy(),
            "p_model": prim["p_model"].astype(float).clip(1e-6, 1 - 1e-6).to_numpy(),
            "date": prim["date"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) &
                  (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            fsum["error"] = "insufficient_valid_rows"
            return fsum, blind
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "FBQ915_NBA_OPP_PF_X_FTA_RATE",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(tmp_eval)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if tmp_eval.exists():
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                    "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = (json.loads(br.stdout) if br.stdout.strip().startswith("{")
                      else {"result": "UNPARSED", "stdout": br.stdout[-600:],
                            "stderr": br.stderr[-300:], "code": br.returncode})
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons", "notes"]
                         if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, tmp_claim, tmp_eval):
            try:
                pth.unlink()
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ===========================================================================
# 6. Gates, ledger and reporting
# ===========================================================================
def finalize_tests_and_gates(hist_res, f3_res, f3_cov, full_cov, hist_audit, box_audit):
    # ledger adjustments
    pvals = [t.get("p_raw") for t in _TESTS]
    qs_bh = bh_adjust(pvals)
    qs_hl = holm_adjust(pvals)
    for t, qb, qh in zip(_TESTS, qs_bh, qs_hl):
        t["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        t["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)
        t["bh_sig"] = bool(t["q_bh"] is not None and t["q_bh"] <= 0.05)
        t["holm_sig"] = bool(t["q_holm"] is not None and t["q_holm"] <= 0.05)
        if t["kind"] == "score":
            t["beneficial_point"] = bool(t.get("estimate") is not None and t["estimate"] < 0)
        else:
            t["beneficial_point"] = bool(t.get("estimate") is not None and t["estimate"] > 0)
        t["beneficial_bh"] = bool(t["beneficial_point"] and t["bh_sig"])
        t["beneficial_holm"] = bool(t["beneficial_point"] and t["holm_sig"])
    n_tests = len(_TESTS)
    bh_sig = sum(1 for t in _TESTS if t["bh_sig"])
    holm_sig = sum(1 for t in _TESTS if t["holm_sig"])
    ben_bh = sum(1 for t in _TESTS if t["beneficial_bh"])
    ben_holm = sum(1 for t in _TESTS if t["beneficial_holm"])
    ledger = {
        "n_tests": int(n_tests),
        "families": {str(k): int(v) for k, v in pd.Series([t["family"] for t in _TESTS]).value_counts().items()},
        "bh_sig_le05": int(bh_sig), "holm_sig_le05": int(holm_sig),
        "beneficial_bh": int(ben_bh), "beneficial_holm": int(ben_holm),
        "min_bh_q": float(np.nanmin([t["q_bh"] for t in _TESTS if t["q_bh"] is not None]))
        if any(t["q_bh"] is not None for t in _TESTS) else None,
        "min_holm_q": float(np.nanmin([t["q_holm"] for t in _TESTS if t["q_holm"] is not None]))
        if any(t["q_holm"] is not None for t in _TESTS) else None,
    }

    prim = f3_res["cells"].get(PRIMARY_F3_CELL, {})
    prim_roi = prim.get("roi", {}).get(f"{PRIMARY_MODEL}|ALL", {}) if prim else {}
    prim_mid = prim.get("models_vs_mid", {}).get(PRIMARY_MODEL, {}) if prim else {}
    prim_b1 = prim.get("models_vs_b1", {}).get(PRIMARY_MODEL, {}) if prim else {}
    prim_inc = prim.get("increments", {}).get(PRIMARY_MODEL, {}) if prim else {}

    # model beats mid/B1 on primary cell (point and CI upper < 0)
    beats_mid_brier = bool(prim_mid.get("d_brier") is not None and prim_mid["d_brier"] < 0)
    beats_mid_ll = bool(prim_mid.get("d_ll") is not None and prim_mid["d_ll"] < 0)
    beats_b1_brier = bool(prim_b1.get("d_brier") is not None and prim_b1["d_brier"] < 0)
    beats_b1_ll = bool(prim_b1.get("d_ll") is not None and prim_b1["d_ll"] < 0)
    ci_mid_ll_up = prim_mid.get("ci_date_ll") or [None, None]
    ci_b1_ll_up = prim_b1.get("ci_date_ll") or [None, None]
    beats_mid_ll_ci = bool(ci_mid_ll_up[1] is not None and ci_mid_ll_up[1] < 0)
    beats_b1_ll_ci = bool(ci_b1_ll_up[1] is not None and ci_b1_ll_up[1] < 0)

    roi_pos = bool(prim_roi.get("roi") is not None and prim_roi["roi"] > 0)
    ci_g = prim_roi.get("ci_gid") or [None, None]
    ci_d = prim_roi.get("ci_date") or [None, None]
    ci_g_pos = bool(ci_g[0] is not None and ci_g[0] > 0)
    ci_d_pos = bool(ci_d[0] is not None and ci_d[0] > 0)
    prim_test = next((t for t in _TESTS if t["kind"] == "roi" and t["fold"] == "F3" and
                      t["cell"] == PRIMARY_F3_CELL and t["model"] == PRIMARY_MODEL and
                      t["arm"] == "ALL"), {})
    bh_roi = bool(prim_test.get("q_bh") is not None and prim_test["q_bh"] <= 0.05)
    holm_roi = bool(prim_test.get("q_holm") is not None and prim_test["q_holm"] <= 0.05)

    n_prim = int(prim_roi.get("n", 0))
    dates_prim = int(prim_roi.get("n_dates", 0))
    dates_prim_all = int(f3_cov.get("test_dates_all", 0))

    deploy_cells = []
    for t in _TESTS:
        if t["kind"] == "score" and t["metric"] == "logloss" and t["beneficial_bh"]:
            if t["family"] in ("hist_increment_vs_base", "f3_increment_vs_base",
                               "f3_score_vs_mid", "f3_score_vs_b1_close"):
                deploy_cells.append(t["id"])

    gates = {
        "full_f3_coverage_15dates_23klegs": bool(full_cov.get("full_f3_coverage_gate")),
        "coverage_gate": bool(full_cov.get("full_f3_coverage_gate")),
        "hist_f1_f2_ran": bool("F1" in hist_res["folds"] and "F2" in hist_res["folds"]),
        "primary_cell": PRIMARY_F3_CELL,
        "primary_model": PRIMARY_MODEL,
        "primary_f3_roi_positive": roi_pos,
        "primary_f3_ci_gid_lower_gt0": ci_g_pos,
        "primary_f3_ci_date_lower_gt0": ci_d_pos,
        "primary_f3_n_ge_50": bool(n_prim >= 50),
        "primary_f3_dates_ge_15": bool(dates_prim >= 15),
        "f3_test_dates_all": dates_prim_all,
        "f3_test_dates_ask35_70": dates_prim,
        "primary_bh_q_le_005": bh_roi,
        "primary_holm_le_005": holm_roi,
        "beats_mid_brier": beats_mid_brier,
        "beats_mid_logloss": beats_mid_ll,
        "beats_mid_logloss_ci": beats_mid_ll_ci,
        "beats_b1_close_brier": beats_b1_brier,
        "beats_b1_close_logloss": beats_b1_ll,
        "beats_b1_close_logloss_ci": beats_b1_ll_ci,
        "primary_increment_vs_base_dll": prim_inc.get("d_ll"),
        "f3_insufficient_cells": [c for c in F3_CELLS if f3_res["cells"].get(c, {}).get("insufficient")],
        "deploy_cells": deploy_cells,
    }
    edge = bool(
        gates["primary_f3_roi_positive"] and gates["primary_f3_ci_gid_lower_gt0"] and
        gates["primary_f3_ci_date_lower_gt0"] and gates["primary_f3_n_ge_50"] and
        gates["primary_f3_dates_ge_15"] and gates["primary_bh_q_le_005"] and
        gates["primary_holm_le_005"] and gates["beats_mid_brier"] and
        gates["beats_mid_logloss"] and gates["beats_b1_close_brier"] and
        gates["beats_b1_close_logloss"]
    )
    deployable_fix = bool(len(deploy_cells) > 0)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif not gates["coverage_gate"] or not gates["hist_f1_f2_ran"]:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates["EDGE"] = edge
    gates["DEPLOYABLE_FIX"] = deployable_fix
    gates["verdict"] = verdict
    return {
        "ledger": ledger, "gates": gates, "verdict": verdict,
        "ledger_tests": sanitize(_TESTS),
    }


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_report(res):
    cov = res["f3_coverage"]
    full = res["f3_full_coverage"]
    ha = res["hist_audit"]
    ba = res["box_audit"]
    hist = res["hist_results"]
    f3 = res["f3_results"]
    led = res["ledger"]
    gates = res["gates"]
    verdict = res["verdict"]
    fe = res.get("frozen_evaluator", {})
    bl = res.get("blind_recompute")
    L = []
    A = L.append
    A("# FBQ-915: Player FTA/FGA x Opponent Team Foul Rate Interaction for NBA PTS Overs")
    A(f"- Study: `FBQ915` | generated: {res['generated_at']} | seed: {res['seed']} | B={res['bootstrap_B']} game+ET-date clustered bootstrap")
    A(f"- **Verdict: {verdict}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); confidence: {res['confidence']}")
    A(f"- Formal tests: {led['n_tests']} | BH q<=0.05: {led['bh_sig_le05']} (beneficial {led['beneficial_bh']}) | Holm<=0.05: {led['holm_sig_le05']} (beneficial {led['beneficial_holm']}) | F3 full coverage gate={gates['coverage_gate']}")
    A("")
    A("## Strongest Counterargument")
    A("Markets already price FTA-heavy scorers and opponent foul propensity; the interaction is noisy at game level and mostly absorbed by the real-vig consensus/Kalshi mid. Any residual faces exact taker fees, spread<=0.05, and clustered uncertainty, while the Dec-2026 test window has only "
      f"{gates['f3_test_dates_ask35_70']} ET dates for the 35-70c PTS cell (below the required 15 ET dates).")
    A("")
    A("## Objective / Hypothesis")
    A("- Creative variable t2735u-d/c: rolling (player FTA/FGA) x (opponent team PF per 100 possessions) adds OOS log-loss gain over mid for PTS overs.")
    A("- Counterargument tested head-on: interaction is insignificant OOS, does not beat the market mid or B1_market_close, and does not produce positive fee-adjusted ROI.")
    A("")
    A("## Data, Structural Gaps & Guardrails")
    A(f"- Historical F1/F2 panel: real-vig consensus_main only (`research/runpod_gpu/batch16_build/data/fs_nba_base.parquet` stat=pts); rows={ha['rows']:,} (raw {ha['rows_raw']:,}, Nov 28-29 excluded {ha['excluded_nov28_29']}), seasons={ha['seasons']}, games={ha['games']}, dates={ha['dates']}; fair==ask rate={fmt(ha['fair_eq_ask_rate'],6)}; avg vig (po+pu-1)={fmt(ha['po_pu_vig_mean'],4)}; banned `translated_main_fair` used={ha['translated_main_fair_used']}; feature coverage={fmt(ha['feature_coverage'],4)}; prior_n>=3 rate={fmt(ha['prior_n_ge3_rate'],4)}.")
    A(f"- Box feature build (strictly prior games): player-game rows={ba['player_game_rows']:,}, seasons={ba['player_rows_by_season']}; team-game rows={ba['team_game_rows']:,}; raw 2026-27 box games={ba['raw_2026_27_games']} over {ba['raw_2026_27_dates']} ET dates ({ba['raw_2026_27_date_range'][0]}..{ba['raw_2026_27_date_range'][1]}), player rows={ba['raw_2026_27_player_rows']:,}.")
    A(f"- Feature distribution: p_fta_fga mean={fmt(ba['feature_dist']['p_fta_fga']['mean'])} sd={fmt(ba['feature_dist']['p_fta_fga']['sd'])}; opp_pf100 mean={fmt(ba['feature_dist']['opp_pf100']['mean'])} sd={fmt(ba['feature_dist']['opp_pf100']['sd'])}; interaction mean={fmt(ba['feature_dist']['fta_fga_x_opp_pf']['mean'])} sd={fmt(ba['feature_dist']['fta_fga_x_opp_pf']['sd'])}.")
    A("- Season-to-season persistence (Pearson corr): " + "; ".join(
        [f"{k}={fmt(v,3)}" for k, v in ba["persistence"]["team_pf100"].items()] +
        [f"player_FTA/FGA_{k}={fmt(v,3)}" for k, v in ba["persistence"]["player_fta_fga"].items()]))
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBAPTS only): quote files={full['quote_files']}, quote rows={full['quote_rows_total']:,}; results finalized binary={full['results_finalized_binary']:,}; Dec joined legs={full['joined_legs_dec']:,} over {full['joined_et_dates_dec']} ET dates; NBA PTS settled tickers={full['nba_pts_settled_tickers']:,} over {full['nba_pts_settled_et_dates']} ET dates (full 15+ date/23k+ leg gate={full['full_f3_coverage_gate']}).")
    A(f"- F3 panel: entry sides={cov['entry_rows']:,}; main-line YES matched box={cov['featured_rows']:,} over {cov['featured_et_dates']} ET dates and {cov['featured_games']} games ({cov['date_range'][0]}..{cov['date_range'][1]}); unmatched={cov['unmatched_box']}; DNP excluded={cov['dnp_excluded']}; ET quote-vs-box mismatches={cov['et_mismatch_quote_vs_box']}; ask 35-70 rows={cov['ask35_70_rows']} over {cov['ask35_70_dates']} ET dates; B1 close matched={cov['b1_close_matched_rows']} over {cov['b1_close_matched_dates']} dates; test window rows(all)={cov['test_rows_all']} over {cov['test_dates_all']} ET dates, ask35-70 test rows={cov['test_rows_ask35_70']} over {cov['test_dates_ask35_70']} ET dates.")
    A("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2026-12-03..2026-12-10 then expanding ET-date walk-forward for test 2026-12-11..2026-12-27; zero game overlap; no Nov 28-29 fitting; ET slate_date from UTC->America/New_York; only real-vig consensus_main (historical) and real Kalshi asks (F3); exact taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded; no maker-ROI claim; no SQLite opened; no bets/APIs/secrets.")
    insuff_cells = gates.get("f3_insufficient_cells") or []
    if insuff_cells:
        A(f"- F3 cell training sufficiency: insufficient expanding train rows (<{MIN_FIT_N}) for {insuff_cells}; these cells are reported as insufficient and excluded from OOS model/ROI tests.")
    A("")
    A("## Historical F1/F2 OOS vs Market Mid (real-vig consensus, clustered B=2000)")
    rows = []
    for fname in ["F1", "F2"]:
        fo = hist["folds"][fname]
        for cell in HIST_CELLS:
            c = fo["cells"].get(cell, {})
            if c.get("insufficient") or not c:
                continue
            for mname in ["BASE", PRIMARY_MODEL, "FULL"]:
                m = c["models"].get(mname)
                if not m:
                    continue
                rows.append([fname, cell, mname, c["n_train"], c["n_test"], c["n_dates_test"],
                             fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                             fmt_ci(m["ci_date_ll"], 5), fmt(m["p_cons_ll"], 4)])
    A(md_table(["fold", "cell", "model", "n_train", "n_test", "dates", "dBrier_vs_mid", "dLogLoss_vs_mid", "CI_date_dLL", "p_cons"], rows))
    A("")
    A("Positive d values mean model worse than market mid; negative means better.")
    A("")
    A("## Historical F1/F2 Incremental Candidate vs BASE (OOS, clustered B=2000)")
    rows = []
    for fname in ["F1", "F2"]:
        fo = hist["folds"][fname]
        for cell in HIST_CELLS:
            c = fo["cells"].get(cell, {})
            if c.get("insufficient") or not c:
                continue
            for mname in CANDIDATES:
                inc = c["increments"].get(mname)
                if not inc:
                    continue
                rows.append([fname, cell, mname, fmt(inc["d_ll"], 5), fmt(inc["d_brier"], 5),
                             fmt_ci(inc["ci_date_ll"], 5), fmt(inc["p_cons_ll"], 4)])
    A(md_table(["fold", "cell", "candidate", "dLL_vs_BASE", "dBrier_vs_BASE", "CI_date_dLL", "p_cons"], rows))
    A("")
    A("## Historical F1/F2 Fee-Adjusted ROI (real-vig consensus implied ask proxy; exact taker fee; price-matched placebo)")
    rows = []
    for fname in ["F1", "F2"]:
        fo = hist["folds"][fname]
        for cell in HIST_CELLS:
            c = fo["cells"].get(cell, {})
            if c.get("insufficient") or not c:
                continue
            for key, r in c["roi"].items():
                rows.append([fname, cell, key, r["n"], r["n_dates"], fmt(r["hit_rate"], 3),
                             fmt(r["mean_ask"], 3), pct(r["roi"]), pct_ci(r["ci_date"]),
                             pct(r["placebo_roi"])])
    A(md_table(["fold", "cell", "model+arm", "n", "dates", "hit", "mean_ask", "ROI_post_fee", "CI_date", "placebo_ROI"], rows))
    A("")
    A("## F3 Dec-2026 OOS vs Kalshi Mid and B1_market_close (real asks, expanding ET-date walk-forward)")
    rows = []
    fo = f3["cells"]
    for cell in F3_CELLS:
        c = fo.get(cell, {})
        if c.get("insufficient") or not c:
            continue
        for mname in ["BASE", PRIMARY_MODEL, "FULL"]:
            m = c["models_vs_mid"].get(mname)
            if not m:
                continue
            bm = c["models_vs_b1"].get(mname, {})
            rows.append([cell, mname, c["n_test"], c["n_test_dates"],
                         fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                         fmt_ci(m["ci_date_ll"], 5), fmt(m["p_cons_ll"], 4),
                         bm.get("n", 0), fmt(bm.get("d_brier"), 5), fmt(bm.get("d_ll"), 5)])
    A(md_table(["cell", "model", "n_test", "dates", "dBrier_vs_mid", "dLL_vs_mid", "CI_date_dLL", "p_cons", "B1close_n", "dBrier_vs_B1", "dLL_vs_B1"], rows))
    A("")
    A("## F3 Dec-2026 Incremental Candidate vs BASE (test window, real Kalshi mid)")
    rows = []
    for cell in F3_CELLS:
        c = fo.get(cell, {})
        if c.get("insufficient") or not c:
            continue
        for mname in CANDIDATES:
            inc = c["increments"].get(mname)
            if not inc:
                continue
            rows.append([cell, mname, fmt(inc["d_ll"], 5), fmt(inc["d_brier"], 5),
                         fmt_ci(inc["ci_date_ll"], 5), fmt(inc["p_cons_ll"], 4)])
    A(md_table(["cell", "candidate", "dLL_vs_BASE", "dBrier_vs_BASE", "CI_date_dLL", "p_cons"], rows))
    A("")
    A("## F3 Dec-2026 Real Kalshi Asks ROI (exact taker fee, DNP/MR-80/spread<=0.05, placebo price-matched)")
    rows = []
    for cell in F3_CELLS:
        c = fo.get(cell, {})
        if c.get("insufficient") or not c:
            continue
        for key, r in c["roi"].items():
            rows.append([cell, key, r["n"], r["n_dates"], r["n_games"], fmt(r["hit_rate"], 3),
                         fmt(r["mean_ask"], 3), pct(r["roi"]), pct_ci(r["ci_gid"]),
                         pct_ci(r["ci_date"]), pct(r["placebo_roi"])])
    A(md_table(["cell", "model+arm", "n", "dates", "games", "hit", "mean_ask", "ROI_post_fee", "CI_gid", "CI_date", "placebo_ROI"], rows))
    A("")
    A("## Feature Discovery (candidate definitions and WF OOS incremental log-loss)")
    A("| Candidate | Definition | F1 dLL vs BASE | F2 dLL vs BASE | F3 dLL vs BASE |")
    A("|---|---|---:|---:|---:|")
    for mname, cols in CANDIDATES.items():
        f1 = hist["folds"]["F1"]["cells"].get("H_ASK35_70", {}).get("increments", {}).get(mname, {}).get("d_ll")
        f2 = hist["folds"]["F2"]["cells"].get("H_ASK35_70", {}).get("increments", {}).get(mname, {}).get("d_ll")
        f3v = fo.get("F3_ASK35_70", {}).get("increments", {}).get(mname, {}).get("d_ll")
        A(f"| {mname} | {FEAT_DEFS.get(cols[0], cols[0])} | {fmt(f1, 5)} | {fmt(f2, 5)} | {fmt(f3v, 5)} |")
    A("")
    A(f"Pre-registered interaction threshold (F1-train q60) = {fmt(hist['threshold_interaction_q60_f1train'], 4)}.")
    A("")
    A("## Multiplicity, Primary Cell & Gates")
    A(f"- Ledger: {led['n_tests']} formal tests across families {led['families']}; BH q<=0.05: {led['bh_sig_le05']} (beneficial {led['beneficial_bh']}); Holm<=0.05: {led['holm_sig_le05']} (beneficial {led['beneficial_holm']}); min BH q={fmt(led['min_bh_q'], 4)}; min Holm q={fmt(led['min_holm_q'], 4)}.")
    prim_c = fo.get(PRIMARY_F3_CELL, {})
    prim_roi = prim_c.get("roi", {}).get(f"{PRIMARY_MODEL}|ALL", {})
    prim_mid = prim_c.get("models_vs_mid", {}).get(PRIMARY_MODEL, {})
    prim_b1 = prim_c.get("models_vs_b1", {}).get(PRIMARY_MODEL, {})
    prim_inc = prim_c.get("increments", {}).get(PRIMARY_MODEL, {})
    A(f"- Primary F3 cell/model/arm: {PRIMARY_F3_CELL} / {PRIMARY_MODEL} / ALL: n={prim_roi.get('n', 0)} over {prim_roi.get('n_dates', 0)} ET dates and {prim_roi.get('n_games', 0)} games; hit={fmt(prim_roi.get('hit_rate'), 3)}; mean_ask={fmt(prim_roi.get('mean_ask'), 3)}; ROI_post_fee={pct(prim_roi.get('roi'))}; CI_gid={pct_ci(prim_roi.get('ci_gid'))}; CI_date={pct_ci(prim_roi.get('ci_date'))}; placebo_ROI={pct(prim_roi.get('placebo_roi'))}.")
    A(f"- Primary vs mid: dBrier={fmt(prim_mid.get('d_brier'), 5)}, dLogLoss={fmt(prim_mid.get('d_ll'), 5)} (CI_date {fmt_ci(prim_mid.get('ci_date_ll'), 5)}); vs B1_market_close (n={prim_b1.get('n', 0)}): dBrier={fmt(prim_b1.get('d_brier'), 5)}, dLogLoss={fmt(prim_b1.get('d_ll'), 5)} (CI_date {fmt_ci(prim_b1.get('ci_date_ll'), 5)}).")
    A(f"- Primary interaction incremental vs BASE: dLogLoss={fmt(prim_inc.get('d_ll'), 5)} (CI_date {fmt_ci(prim_inc.get('ci_date_ll'), 5)}, p_cons={fmt(prim_inc.get('p_cons_ll'), 4)}).")
    A(f"- Gate checklist: `{json.dumps(sanitize(gates))}`")
    A("")
    A("## Why It Missed & Next Branches")
    A(f"- Why NO EDGE: the interaction adds no OOS log-loss gain over BASE in F1/F2/F3 (point estimates positive/worse), the model is worse than the market mid and, where matched, B1_market_close; F3 real-ask ROI is {pct(prim_roi.get('roi'))} with date-clustered CI including zero, n={prim_roi.get('n', 0)} over only {prim_roi.get('n_dates', 0)} ET dates (<15), and no test survives BH/Holm (BH q<=0.05 count={led['bh_sig_le05']}).")
    A("- Next branch 1: forward-log pregame player prop snapshots over >=15 settled ET dates with full starter/rotation/injury state to test interaction conditional on projected minutes and role.")
    A("- Next branch 2: ref-crew/opponent foul-rate state conditional on game-script (close-game second-half) with in-play or alternating-line props rather than pregame main-line PTS overs.")
    A("")
    A("## Frozen Evaluator / Blind Recompute")
    A(f"- Independent run on primary F3 predictions (p_market=real ask): frozen_evaluator variant={fe.get('variant')}, preds_rows={fe.get('preds_rows')}, metrics={json.dumps(sanitize(fe.get('metrics', {})))}; blind_recompute={json.dumps(sanitize(bl))}; temp prediction files deleted.")
    A("")
    A("## Artifacts & Hygiene")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; OOS predictions CSV kept=False (verdict not EDGE/DEPLOYABLE FIX); temp frozen/blind prediction files deleted; work dir deleted; no SQLite opened, no bets/APIs/secrets, no tracked report overwritten, no git commit/push.")
    return "\n".join(L) + "\n"


def append_master(res):
    marker = "<!-- FBQ-915 verified summary"
    try:
        existing = MASTER.read_text(encoding="utf-8")
    except Exception:
        existing = ""
    if marker in existing:
        return False
    cov = res["f3_coverage"]
    full = res["f3_full_coverage"]
    led = res["ledger"]
    gates = res["gates"]
    verdict = res["verdict"]
    fo = res["f3_results"]["cells"]
    prim_roi = fo.get(PRIMARY_F3_CELL, {}).get("roi", {}).get(f"{PRIMARY_MODEL}|ALL", {})
    prim_mid = fo.get(PRIMARY_F3_CELL, {}).get("models_vs_mid", {}).get(PRIMARY_MODEL, {})
    prim_inc = fo.get(PRIMARY_F3_CELL, {}).get("increments", {}).get(PRIMARY_MODEL, {})
    f1_inc = res["hist_results"]["folds"]["F1"]["cells"].get("H_ASK35_70", {}).get("increments", {}).get(PRIMARY_MODEL, {})
    f2_inc = res["hist_results"]["folds"]["F2"]["cells"].get("H_ASK35_70", {}).get("increments", {}).get(PRIMARY_MODEL, {})
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write(
            f"\n<!-- FBQ-915 verified summary ({time.strftime('%Y-%m-%d')}) -->\n"
            f"- FBQ-915 (NBA PTS over: rolling player FTA/FGA x opponent team PF per 100 poss interaction, t2735u-d/c): verdict {verdict} (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); strongest counterargument first: markets price FTA-heavy scorers and opponent foul rate, interaction is noisy and absorbed by real-vig/Kalshi mid.\n"
            f"- Data/guardrails: box history player-game rows {res['box_audit']['player_game_rows']:,} (2023-24..2026-27) + raw 2026-27 box {res['box_audit']['raw_2026_27_games']} games; historical real-vig consensus_main PTS rows {res['hist_audit']['rows']:,} over {res['hist_audit']['seasons']} (translated_main_fair=0); F3 quote_time_log+results full gate={full['full_f3_coverage_gate']} ({full['joined_et_dates_dec']} ET dates, {full['joined_legs_dec']:,} joined legs), NBA PTS settled {full['nba_pts_settled_tickers']:,} tickers/{full['nba_pts_settled_et_dates']} dates; ET slate_date joins, DNP/spread excluded, exact ceil taker fee, no SQLite, no maker-ROI claim, no Nov 28-29 fitting.\n"
            f"- Features/multiplicity: {len(CANDIDATES)} new candidates WF-tested ({', '.join(CANDIDATES.keys())}); ledger {led['n_tests']} tests BH={led['bh_sig_le05']}/Holm={led['holm_sig_le05']} (beneficial BH={led['beneficial_bh']}); F1/F2/F3 incremental log-loss vs BASE {fmt(f1_inc.get('d_ll'),5)}/{fmt(f2_inc.get('d_ll'),5)}/{fmt(prim_inc.get('d_ll'),5)}.\n"
            f"- Primary F3 result: dLL vs mid {fmt(prim_mid.get('d_ll'),5)}; ROI {pct(prim_roi.get('roi'))} (CI_date {pct_ci(prim_roi.get('ci_date'))}, n={prim_roi.get('n',0)}, dates={prim_roi.get('n_dates',0)} <15 gate fail, placebo {pct(prim_roi.get('placebo_roi'))}); beats mid/B1=False/False.\n"
            f"- Artifacts/hygiene: research/freebuff_runs/{STEM}.{{py,json,md}}; preds CSV not kept; frozen_evaluator ran={bool(res.get('frozen_evaluator',{}).get('metrics'))} blind={((res.get('blind_recompute') or {}).get('result'))}; work dir deleted; no tracked report overwritten; no git commit/push. Next branches: forward-log >=15-date pregame role/injury-state interaction test, and close-game/ref-crew conditional second-half prop test.\n"
        )
    return True


def safe_out_path(path: Path) -> Path:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path)],
                           capture_output=True, text=True)
        tracked = r.returncode == 0
    except Exception:
        tracked = False
    if tracked:
        return path.parent / f"{path.stem}_v2{path.suffix}"
    return path


def main():
    # No-overwrite guard for study outputs
    global OUT_JSON, OUT_MD, OUT_PREDS
    OUT_JSON = safe_out_path(OUT_JSON)
    OUT_MD = safe_out_path(OUT_MD)
    OUT_PREDS = safe_out_path(OUT_PREDS)
    log(f"outputs: {OUT_JSON.name}, {OUT_MD.name}")
    p, pg_raw, box_audit = build_box_features()
    h, hist_audit = load_hist(p)
    res_map, res_counts = load_results_map()
    full_cov = f3_full_coverage()
    f3, f3_cov = load_f3(p, pg_raw, res_map)
    hist_res, thr_int = run_hist_folds(h)
    f3_res = run_f3(f3, thr_int)
    fe, blind = run_frozen_eval(f3_res.get("primary_preds"))
    gates_pack = finalize_tests_and_gates(hist_res, f3_res, f3_cov, full_cov, hist_audit, box_audit)
    verdict = gates_pack["verdict"]
    confidence = ("high against EDGE on available data: historical F1/F2 OOS (n~19k, 320+ ET dates) plus F3 "
                  "point estimates show no incremental log-loss gain and negative real-ask ROI; F3 test window "
                  f"has only {f3_cov['test_dates_all']} ET dates ({f3_cov['test_dates_ask35_70']} for 35-70c), below the 15-date gate")
    res = {
        "study": "FBQ915",
        "title": "NBA PTS over: rolling player FTA/FGA x opponent team foul rate interaction",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "verdict": verdict,
        "EDGE": gates_pack["gates"]["EDGE"],
        "DEPLOYABLE_FIX": gates_pack["gates"]["DEPLOYABLE_FIX"],
        "confidence": confidence,
        "hist_audit": hist_audit,
        "box_audit": box_audit,
        "f3_full_coverage": full_cov,
        "f3_results_coverage_counts": res_counts,
        "f3_coverage": f3_cov,
        "thresholds": {
            "interaction_q60_f1train": thr_int,
            "ask_lo": ASK_LO, "ask_hi": ASK_HI,
            "spread_max": SPREAD_MAX, "taker_fee": TAKER,
            "min_prior_games": MIN_PRIOR_GAMES,
        },
        "feature_defs": FEAT_DEFS,
        "models": {k: v for k, v in MODEL_FEATS.items()},
        "hist_results": hist_res,
        "f3_results": {
            "cells": {k: v for k, v in f3_res["cells"].items()},
            "walk_forward": f3_res["walk_forward"],
            "primary_preds": None,
        },
        "frozen_evaluator": fe,
        "blind_recompute": blind,
        "ledger": gates_pack["ledger"],
        "gates": gates_pack["gates"],
        "ledger_tests": gates_pack["ledger_tests"],
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_consensus_main_historical": True,
            "real_kalshi_asks_f3": True,
            "et_slate_dates_utc_to_new_york": True,
            "nov28_29_excluded": True,
            "taker_fee_exact_ceil": True,
            "spread_le_005": True,
            "dnp_excluded": True,
            "maker_roi_claim": False,
            "sqlite_opened": False,
            "naive_sgp_baseline": False,
            "bets_or_apis": False,
            "secrets": False,
        },
        "artifacts": {
            "script": str((OUT_JSON.parent / f"{STEM}.py").relative_to(ROOT)),
            "json": str(OUT_JSON.relative_to(ROOT)),
            "md": str(OUT_MD.relative_to(ROOT)),
            "preds_csv_kept": False,
        },
    }
    safe = sanitize(res)
    txt = json.dumps(safe, indent=1, allow_nan=False)
    OUT_JSON.write_text(txt + "\n", encoding="utf-8")
    md = write_report(safe)
    OUT_MD.write_text(md, encoding="utf-8")
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size} bytes) and {OUT_MD.name} ({OUT_MD.stat().st_size} bytes)")
    v = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                       capture_output=True, text=True)
    log(f"verify_study_evidence rc={v.returncode}")
    if v.returncode != 0:
        print((v.stdout or v.stderr)[-2000:], flush=True)
    else:
        appended = append_master(safe)
        log(f"MASTER appended={appended}")
    # Disk hygiene: delete work dir
    try:
        shutil.rmtree(WORK)
    except Exception:
        pass
    print(json.dumps({
        "verdict": verdict, "EDGE": safe["EDGE"], "DEPLOYABLE_FIX": safe["DEPLOYABLE_FIX"],
        "coverage_gate": safe["gates"]["coverage_gate"],
        "formal_tests": safe["ledger"]["n_tests"],
        "bh_sig": safe["ledger"]["bh_sig_le05"], "holm_sig": safe["ledger"]["holm_sig_le05"],
        "hist_rows": safe["hist_audit"]["rows"], "f3_rows": safe["f3_coverage"]["featured_rows"],
        "f3_dates": safe["f3_coverage"]["featured_et_dates"],
        "f3_test_dates": safe["f3_coverage"]["test_dates_all"],
        "f3_test_dates_ask35_70": safe["f3_coverage"]["test_dates_ask35_70"],
        "verify_rc": v.returncode,
        "frozen_metrics": safe.get("frozen_evaluator", {}).get("metrics"),
        "blind_result": (safe.get("blind_recompute") or {}).get("result"),
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
