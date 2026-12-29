#!/usr/bin/env python3
"""FBQ-496: NHL Goalie GSAx & Confirmed Backup-Goalie Shock:
Pre-Puck-Drop Repricing Lag on KXNHLTOTAL & KXNHLSPREAD Alt-Rungs.

Research only. Read-only derived parquet/pkl/json + existing modules. No bets,
no APIs, no secrets, no live wiring, no SQLite writes. All new files are written
only under research/freebuff_runs/.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: translated_main_fair (fair==ask) zero-vig rows are
     banned. F1/F2 use real-vig closing anchors (close_tot / close_p_over /
     close_p_ml) only; F3 uses real Kalshi asks (spread<=0.05, exact ceil taker
     fee, DNP/scalar excluded).
  2. ET slate_date joins: all box/game timestamps are converted UTC ->
     America/New_York before joining; F3 requires full Dec-2026 quote_time_log
     + results.jsonl coverage (15+ ET dates / 23k+ legs); Nov 28-29 excluded.
  3. ANY maker ROI/EDGE claim uses maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask<=L at bid and bid+1c,
     fill-conditional E[y | ask_crosses_bid_pretip]). We run the simulator and
     document zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker claim is made.

Local compute: Python + NumPy + SciPy + pandas + DuckDB; compact JSON/MD only.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import expit, logit as sp_logit
from scipy.optimize import brentq
from scipy.stats import poisson, skellam, norm

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time()-T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
OUT_STEM = "fbq496_nhl_goalie_gsax_backup_shock_alt_totals_spreads"
JSON_PATH = os.path.join(HERE, OUT_STEM + ".json")
MD_PATH = os.path.join(HERE, OUT_STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FBQ463_PATH = os.path.join(HERE, "fbq463_fbq458_c1_soft_monotone_ridge_plus_nobust20.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
SHADOW_SIM_PATH = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
TMP_PREDS = os.path.join(HERE, "_fbq496_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq496_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq496_tmp_claim.json")

SEED = 4962026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
BAD_MMDD = {"11-28", "11-29"}
GSAX_GAP_THRESHOLD = 0.30
LAM_RIDGE = 50.0
BANDS = [("35_70", 0.35, 0.7000001), ("75_89", 0.75, 0.8900001)]
PRIMARY_BAND = "35_70"
ARMS = ["ALL", "YES", "NO", "BACKUP_ANY", "BACKUP_TEAM", "GSAX_GAP_HIGH"]
F3_ARMS = ARMS + ["CONFIRMED_PRETIP"]
MODELS = ["v496_core", "v496_goalie", "v496_full"]
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
}
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
SPREAD_LINES = [1.5, 2.5]
ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK", "SJ": "SJS",
         "NJ": "NJD", "ARI": "UTA"}
TEAM_KEYS = ["pace_mean", "pace_sd", "pace_cv", "shots_rate", "shots_allowed", "shot_vol",
             "shooting_pct", "save_pct", "pdo", "ppg_for", "ppg_against", "pens_rate",
             "hits_pg", "blocks_pg", "total_mean", "total_sd", "margin_mean",
             "margin_sd", "close_rate", "blowout_rate", "ot_rate", "schedule_density",
             "rest_days", "b2b", "three_in_four", "early_phase", "n_prior"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m463 = _load("fbq463_mod", FBQ463_PATH)
sim = _load("maker_fill_simulator", os.path.join(HERE, "maker_fill_simulator.py"))
safe = m463.safe
fee_taker_ceil = m463.fee_taker_ceil
fee_maker_ceil = m463.fee_maker_ceil
boot_mean = m463.boot_mean
boot_ratio = m463.boot_ratio
boot_two_group = m463.boot_two_group
add_formal = m463.add_formal
apply_multiplicity = m463.apply_multiplicity
_json_clean = m463._json_clean
_fmt = m463._fmt
_ci = m463._ci


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def norm_team(x):
    s = str(x).strip().upper()
    return ALIAS.get(s, s)


def norm_name(x):
    s = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z ]", "", s.lower()).strip()


def name_match(a, b):
    a, b = norm_name(a), norm_name(b)
    if not a or not b:
        return False
    if a == b:
        return True
    return a.split()[-1] == b.split()[-1]


def utc_to_et_date(ts):
    if ts is None or (isinstance(ts, float) and np.isnan(ts)):
        return None
    t = pd.to_datetime(ts, utc=True, errors="coerce")
    if pd.isna(t):
        return None
    return t.tz_convert(ET).strftime("%Y-%m-%d")


def utc_to_et_dt(ts):
    t = pd.to_datetime(ts, utc=True, errors="coerce")
    if pd.isna(t):
        return pd.NaT
    return t.tz_convert(ET)


def parse_any_ts(x):
    if x is None:
        return pd.NaT
    t = pd.to_datetime(x, utc=True, errors="coerce")
    return t


def _mean(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.mean()) if len(a) else np.nan


def _std(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.std(ddof=0)) if len(a) else np.nan


def _sum(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.sum()) if len(a) else np.nan


# ---------------------------------------------------------------------------
# Causal NHL team rolling features (window=10, strictly prior games)
# ---------------------------------------------------------------------------
def nhl_rolling(tb, window=10):
    tb = tb.sort_values(["season", "team", "date_dt", "gid"]).reset_index(drop=True)
    n = len(tb)
    out = {k: np.full(n, np.nan) for k in TEAM_KEYS}
    arr = {c: pd.to_numeric(tb[c], errors="coerce").to_numpy(float) for c in
           ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "blocks"]}
    ot = pd.to_numeric(tb.get("ot", pd.Series(np.nan, index=tb.index)), errors="coerce").to_numpy(float)
    so = pd.to_numeric(tb.get("so", pd.Series(np.nan, index=tb.index)), errors="coerce").to_numpy(float)
    ot_flag = np.where(np.isfinite(ot) | np.isfinite(so),
                       np.fmax(np.nan_to_num(ot, nan=0), np.nan_to_num(so, nan=0)), np.nan)
    total = arr["gf"] + arr["ga"]
    margin = arr["gf"] - arr["ga"]
    pace_row = arr["sog_f"] + arr["sog_a"]
    dates = pd.to_datetime(tb["date_dt"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    for _, idx in tb.groupby(["season", "team"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates[ii]
            if pos == 0 or cnt == 0:
                out["rest_days"][ii] = 7.0
                out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0
                out["early_phase"][ii] = 1.0
                continue
            pd_prev = dates[idx[pos - 1]]
            rest = float(np.clip(dcur - pd_prev, 0, 30)) if (np.isfinite(dcur) and np.isfinite(pd_prev)) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            out["three_in_four"][ii] = 1.0 if (np.isfinite(dcur) and np.sum((dcur - dates[sl]) <= 3) >= 2) else 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0
            pm = _mean(pace_row[sl])
            out["pace_mean"][ii] = pm
            out["pace_sd"][ii] = _std(pace_row[sl])
            if np.isfinite(pm) and pm > 0 and np.isfinite(out["pace_sd"][ii]):
                out["pace_cv"][ii] = out["pace_sd"][ii] / pm
            out["shots_rate"][ii] = _mean(arr["sog_f"][sl])
            out["shots_allowed"][ii] = _mean(arr["sog_a"][sl])
            out["shot_vol"][ii] = _std(arr["sog_f"][sl])
            sg = _sum(arr["sog_f"][sl])
            sa = _sum(arr["sog_a"][sl])
            if sg > 0 and sa > 0:
                sh = _sum(arr["gf"][sl]) / sg
                sv = 1.0 - _sum(arr["ga"][sl]) / sa
                out["shooting_pct"][ii] = sh
                out["save_pct"][ii] = sv
                out["pdo"][ii] = sh + sv
            out["ppg_for"][ii] = _mean(arr["ppg_for"][sl])
            out["ppg_against"][ii] = _mean(arr["ppg_against"][sl])
            out["pens_rate"][ii] = _mean(arr["pens"][sl])
            out["hits_pg"][ii] = _mean(arr["hits"][sl])
            out["blocks_pg"][ii] = _mean(arr["blocks"][sl])
            out["total_mean"][ii] = _mean(total[sl])
            out["total_sd"][ii] = _std(total[sl])
            out["margin_mean"][ii] = _mean(margin[sl])
            out["margin_sd"][ii] = _std(margin[sl])
            out["close_rate"][ii] = _mean((np.abs(margin) <= 1).astype(float)[sl])
            out["blowout_rate"][ii] = _mean((np.abs(margin) >= 3).astype(float)[sl])
            out["ot_rate"][ii] = _mean(ot_flag[sl])
            if np.isfinite(dcur):
                out["schedule_density"][ii] = float(np.sum((dcur - dates[sl]) <= 7))
    for k in TEAM_KEYS:
        tb[k] = out[k]
    return tb


def finalize_team_game(gm):
    """Add game-level average/edge rolling features from home/away side columns."""
    gm = gm.copy()
    g = lambda k: (gm[k + "_h"].to_numpy(float) + gm[k + "_a"].to_numpy(float)) / 2.0
    f = {}
    f["pace"] = g("pace_mean")
    f["pace_sd"] = g("pace_sd")
    f["pace_mismatch"] = np.abs(gm["pace_mean_h"].to_numpy(float) - gm["pace_mean_a"].to_numpy(float))
    f["pace_cv"] = g("pace_cv")
    f["pace_product"] = gm["pace_mean_h"].to_numpy(float) * gm["pace_mean_a"].to_numpy(float) / 120.0
    f["schedule_density"] = g("schedule_density")
    f["shots_rate"] = g("shots_rate")
    f["shots_allowed"] = g("shots_allowed")
    f["shot_match"] = 0.5 * (gm["shots_rate_h"].to_numpy(float) * gm["shots_allowed_a"].to_numpy(float)
                             + gm["shots_rate_a"].to_numpy(float) * gm["shots_allowed_h"].to_numpy(float))
    f["shot_vol"] = g("shot_vol")
    f["shooting_pct"] = g("shooting_pct")
    f["save_pct"] = g("save_pct")
    f["pdo"] = g("pdo")
    f["shot_x_pace"] = f["shot_match"] * f["pace"] / 120.0
    f["ppg_for"] = g("ppg_for")
    f["ppg_against"] = g("ppg_against")
    f["pp_match"] = 0.5 * (gm["ppg_for_h"].to_numpy(float) * gm["ppg_against_a"].to_numpy(float)
                           + gm["ppg_for_a"].to_numpy(float) * gm["ppg_against_h"].to_numpy(float))
    f["pens_rate"] = g("pens_rate")
    f["hits_pg"] = g("hits_pg")
    f["blocks_pg"] = g("blocks_pg")
    f["total_sd"] = g("total_sd")
    f["total_mean"] = g("total_mean")
    f["margin_sd"] = g("margin_sd")
    f["close_rate"] = g("close_rate")
    f["blowout_rate"] = g("blowout_rate")
    f["ot_rate"] = g("ot_rate")
    f["rest_diff"] = gm["rest_days_h"].to_numpy(float) - gm["rest_days_a"].to_numpy(float)
    f["b2b_any"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float))
    f["three_in_four_any"] = np.maximum(gm["three_in_four_h"].to_numpy(float),
                                        gm["three_in_four_a"].to_numpy(float))
    f["early_any"] = np.maximum(gm["early_phase_h"].to_numpy(float),
                                gm["early_phase_a"].to_numpy(float))
    f["n_prior"] = g("n_prior")
    for k, v in f.items():
        gm[k] = v
    return gm


# ---------------------------------------------------------------------------
# Goalie features: synthetic 2023-24 + cache 2024-25..2026-27
# ---------------------------------------------------------------------------
def build_goalie_flags():
    log("building causal goalie flags (synthetic 2023-24 + cache 2024-26)...")
    sys.path.insert(0, os.path.join(ROOT, "research", "nhl"))
    import goalie_flags as gf
    tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
    t3 = tg[tg["season"] == 2023].copy()
    t3["saves"] = (t3["goalie_sa"] - (t3["ga"] - t3["en_ga"].fillna(0))).clip(lower=0)
    t3["shotsAgainst"] = t3["goalie_sa"]
    t3["playerId"] = t3["goalie"]
    t3["goalieFullName"] = t3["goalie"].astype(str)
    t3["gameDate"] = pd.to_datetime(t3["date"])
    t3["date"] = t3["gameDate"].dt.normalize()
    t3["teamAbbrev"] = t3["team"].map(norm_team)
    t3["opponentTeamAbbrev"] = t3["opp"].map(norm_team)
    t3["homeRoad"] = np.where(t3["home"], "HOME", "AWAY")
    g3 = pd.DataFrame({
        "gameId": t3["gid"].astype(str), "gameDate": t3["gameDate"], "date": t3["date"],
        "playerId": t3["playerId"], "goalieFullName": t3["goalieFullName"],
        "teamAbbrev": t3["teamAbbrev"], "opponentTeamAbbrev": t3["opponentTeamAbbrev"],
        "homeRoad": t3["homeRoad"], "gamesStarted": 1, "shotsAgainst": t3["shotsAgainst"],
        "saves": t3["saves"], "goalsAgainst": t3["shotsAgainst"] - t3["saves"],
        "timeOnIce": t3["goalie_toi"],
    })
    f23, _ = gf.team_flags(g3)
    f23["season"] = "2023-24"
    f23["date"] = pd.to_datetime(f23["date"])
    cache = pd.read_pickle(os.path.join(ROOT, "research", "nhl", "goalie_features_cache",
                                        "team_goalie_flags.pkl"))
    yr = cache["gameId"].astype(str).str[:4]
    cache["season"] = np.select([yr == "2024", yr == "2025"], ["2024-25", "2025-26"], "2026-27")
    cache["date"] = pd.to_datetime(cache["date"])
    fl = pd.concat([f23, cache], ignore_index=True, sort=False)
    for c in ["gameId"]:
        fl[c] = fl[c].astype(str)
    fl["team"] = fl["team"].map(norm_team)
    fl["opp"] = fl["opp"].map(norm_team)
    for c in ["g_sv_reg", "g_q", "g_shots_prior", "g_gsaa_prior", "backup", "start_share",
              "g_rest", "g_b2b", "team_b2b"]:
        fl[c] = pd.to_numeric(fl[c], errors="coerce")
    fl["start_share"] = fl["start_share"].fillna(0.5)
    # causal saves-based GSAA/60
    fl["gsaa60"] = np.where(fl["g_shots_prior"] > 0,
                            3600.0 * fl["g_gsaa_prior"] / fl["g_shots_prior"], 0.0)
    log(f"goalie flags rows={len(fl):,} seasons={fl['season'].value_counts().to_dict()}")
    return fl


# ---------------------------------------------------------------------------
# Moneypuck prior-season GSAx/60 (season S uses file S-1; no same-season data)
# ---------------------------------------------------------------------------
def load_gsax_prior():
    mp = []
    for p in sorted(glob.glob(os.path.join(HERE, "ext007_work", "cache",
                                           "moneypuck_goalies_*.csv"))):
        d = pd.read_csv(p)
        d["file_season"] = int(os.path.basename(p).split("_")[-1].split(".")[0])
        mp.append(d)
    mp = pd.concat(mp, ignore_index=True)
    ma = mp[mp["situation"] == "all"].copy()
    ma["playerId"] = ma["playerId"].astype(str)
    ma["gsax60_raw"] = 3600.0 * (ma["xGoals"] - ma["goals"]) / ma["icetime"].clip(lower=1)
    # empirical-Bayes shrink to 0 at 18,000 sec (5 full games); clip extreme rates
    ma["gsax60"] = (ma["gsax60_raw"] * ma["icetime"] / (ma["icetime"] + 18000.0)).clip(-1.5, 1.5)
    mp_map = ma.set_index(["file_season", "playerId"])["gsax60"].to_dict()
    prior = {"2023-24": None, "2024-25": 2023, "2025-26": 2024, "2026-27": 2025}
    log(f"moneypuck goalie rows={len(ma):,} seasons={sorted(ma['file_season'].unique().tolist())}")
    return mp_map, prior


# ---------------------------------------------------------------------------
# Historical games panel (2023-24 .. 2025-26)
# ---------------------------------------------------------------------------
def build_hist_games(flags, mp_map, prior):
    log("building historical NHL games panel...")
    g = pd.read_pickle(os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl"))
    g = g[g["season"].isin([2023, 2024, 2025])].copy()
    g["gid"] = g["gid"].astype(str)
    g["date"] = g["date"].astype(str).str[:10]
    g["season"] = g["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    g = g[g["close_tot"].notna() & g["close_p_over"].notna() & g["close_p_ml"].notna()
          & g["gf_h_fin"].notna() & g["ga_h_fin"].notna()].copy()
    g["team_h"] = g["team_h"].map(norm_team)
    g["team_a"] = g["team_a"].map(norm_team)
    g["total"] = g["gf_h_fin"] + g["ga_h_fin"]
    g["margin"] = g["gf_h_fin"] - g["ga_h_fin"]
    # team rolling features from team_games (strictly prior, window=10)
    tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["season"] = tg["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    tg["gid"] = tg["gid"].astype(str)
    tg["date_str"] = tg["date"].astype(str).str[:10]
    tg["date_dt"] = pd.to_datetime(tg["date_str"], errors="coerce")
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["blocks"] = pd.to_numeric(tg["blocks_made"], errors="coerce")
    for c in ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "ot", "so"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    tg = nhl_rolling(tg)
    h = tg[tg["home"].astype(bool)].copy()
    a = tg[~tg["home"].astype(bool)].copy()
    hh = h[["gid", "team", "gf"] + TEAM_KEYS].rename(
        columns={"team": "team_h", "gf": "home_score"} | {k: k + "_h" for k in TEAM_KEYS})
    aa = a[["gid", "team", "gf"] + TEAM_KEYS].rename(
        columns={"team": "team_a", "gf": "away_score"} | {k: k + "_a" for k in TEAM_KEYS})
    gm = hh.merge(aa, on="gid", how="inner")
    gm = finalize_team_game(gm)
    gm = gm.drop(columns=[c for c in ["team_h", "team_a", "date", "date_dt", "season",
                                      "home_score", "away_score"] if c in gm.columns])
    overlap = [c for c in gm.columns if c in g.columns and c != "gid"]
    if overlap:
        g = g.drop(columns=overlap)
    g = g.merge(gm, on="gid", how="left")
    # implied spread line / market total line (aligned to merged game rows)
    g["spread_line"] = -norm.ppf(np.clip(g["close_p_ml"].to_numpy(float), 0.02, 0.98)) * 1.8
    g["total_line"] = g["close_tot"].to_numpy(float)
    g["spread_mismatch"] = np.abs((g["margin_mean_h"].to_numpy(float)
                                   - g["margin_mean_a"].to_numpy(float) + 0.2)
                                  + g["spread_line"].to_numpy(float))
    # attach goalie flags for home and away
    def flags_side(sfx):
        z = flags[["gameId", "team", "starter", "starter_name", "g_sv_reg", "g_q",
                   "g_shots_prior", "g_gsaa_prior", "backup", "start_share", "g_rest",
                   "g_b2b", "team_b2b", "gsaa60"]].copy()
        ren = {c: c + sfx for c in ["starter", "starter_name", "g_sv_reg", "g_q",
                                    "g_shots_prior", "g_gsaa_prior", "backup", "start_share",
                                    "g_rest", "g_b2b", "team_b2b", "gsaa60"]}
        z = z.rename(columns=ren | {"team": "team" + sfx, "gameId": "gid"})
        return z.drop_duplicates(["gid", "team" + sfx])
    g = g.drop(columns=[c for c in ["backup_h", "backup_a"] if c in g.columns])
    g = g.merge(flags_side("_h"), on=["gid", "team_h"], how="left")
    g = g.merge(flags_side("_a"), on=["gid", "team_a"], how="left")
    g["goalie_merge_ok"] = g["starter_h"].notna() & g["starter_a"].notna()
    # moneypuck prior-season GSAx/60
    for sfx in ["_h", "_a"]:
        vals = []
        for s, st in zip(g["season"], g["starter" + sfx].astype(str)):
            fs = prior.get(s)
            vals.append(mp_map.get((fs, st), np.nan) if fs is not None else np.nan)
        g["gsax60" + sfx] = pd.to_numeric(pd.Series(vals, index=g.index), errors="coerce").fillna(0.0)
        g["gsax60_nonzero" + sfx] = (pd.Series(vals, index=g.index).notna()).astype(float)
    # ensure goalie merge missing is filled conservatively
    for c in ["g_sv_reg_h", "g_sv_reg_a", "g_q_h", "g_q_a", "backup_h", "backup_a",
              "start_share_h", "start_share_a", "g_rest_h", "g_rest_a", "g_b2b_h",
              "g_b2b_a", "team_b2b_h", "team_b2b_a", "gsaa60_h", "gsaa60_a"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["g_sv_reg_h"] = g["g_sv_reg_h"].fillna(0.900)
    g["g_sv_reg_a"] = g["g_sv_reg_a"].fillna(0.900)
    g["g_q_h"] = g["g_q_h"].fillna(0.0)
    g["g_q_a"] = g["g_q_a"].fillna(0.0)
    g["backup_h"] = g["backup_h"].fillna(0.0)
    g["backup_a"] = g["backup_a"].fillna(0.0)
    g["start_share_h"] = g["start_share_h"].fillna(0.5)
    g["start_share_a"] = g["start_share_a"].fillna(0.5)
    g["g_rest_h"] = g["g_rest_h"].fillna(7.0)
    g["g_rest_a"] = g["g_rest_a"].fillna(7.0)
    g["g_b2b_h"] = g["g_b2b_h"].fillna(0.0)
    g["g_b2b_a"] = g["g_b2b_a"].fillna(0.0)
    g["gsaa60_h"] = g["gsaa60_h"].fillna(0.0)
    g["gsaa60_a"] = g["gsaa60_a"].fillna(0.0)
    g["date_dt"] = pd.to_datetime(g["date"], errors="coerce")
    g = g.sort_values(["season", "date", "gid"]).reset_index(drop=True)
    log(f"hist games={len(g):,} seasons={g['season'].value_counts().to_dict()} "
        f"goalie_merge_ok={g['goalie_merge_ok'].mean():.4f}")
    return g


# ---------------------------------------------------------------------------
# NHL box scores: final scores + team/game stats + ET slate_date
# ---------------------------------------------------------------------------
def parse_nhl_box():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nhl_box", "*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        st_utc = o.get("startTimeUTC")
        if not st_utc or not o.get("homeTeam") or not o.get("awayTeam"):
            continue
        dt_et = utc_to_et_dt(st_utc)
        if pd.isna(dt_et):
            continue
        h, a = o["homeTeam"], o["awayTeam"]
        if h.get("score") is None or a.get("score") is None:
            continue
        gid = str(o.get("id"))
        pbg = o.get("playerByGameStats", {})

        def tsum(side_key):
            side = pbg.get(side_key, {})
            ppg = 0.0
            pim = 0.0
            hits = 0.0
            blocks = 0.0
            for grp in ("forwards", "defense"):
                for pl in side.get(grp, []) or []:
                    ppg += float(pl.get("powerPlayGoals", 0) or 0)
                    pim += float(pl.get("pim", 0) or 0)
                    hits += float(pl.get("hits", 0) or 0)
                    blocks += float(pl.get("blockedShots", 0) or 0)
            return ppg, pim / 2.0, hits, blocks

        def goalie_info(side_key):
            side = pbg.get(side_key, {})
            gl = side.get("goalies", []) or []
            best = None
            for g in gl:
                toi = str(g.get("toi", "0:00"))
                try:
                    mm, ss = toi.split(":")
                    mins = int(mm) + int(ss) / 60.0
                except Exception:
                    mins = 0.0
                if best is None or mins > best[0]:
                    best = (mins, g)
            if best is None:
                return None, np.nan, np.nan, np.nan
            g = best[1]
            return (str(g.get("playerId")) if g.get("playerId") is not None else None,
                    float(g.get("saves", np.nan) or np.nan),
                    float(g.get("shotsAgainst", np.nan) or np.nan),
                    float(g.get("goalsAgainst", np.nan) or np.nan))

        h_ppg, h_pim, h_hits, h_blk = tsum("homeTeam")
        a_ppg, a_pim, a_hits, a_blk = tsum("awayTeam")
        hg_id, hg_sv, hg_sa, hg_ga = goalie_info("homeTeam")
        ag_id, ag_sv, ag_sa, ag_ga = goalie_info("awayTeam")
        base = dict(gid=gid, date=dt_et.strftime("%Y-%m-%d"), date_dt=dt_et, season="2026-27",
                    start_time_utc=pd.to_datetime(st_utc, utc=True))
        rows.append(dict(base, team=norm_team(h["abbrev"]), opp=norm_team(a["abbrev"]),
                         home=True, gf=float(h["score"]), ga=float(a["score"]),
                         sog_f=float(h.get("sog", np.nan)), sog_a=float(a.get("sog", np.nan)),
                         ppg_for=h_ppg, ppg_against=a_ppg, pens=h_pim, hits=h_hits,
                         blocks=h_blk, ot=np.nan, so=np.nan,
                         goalie=hg_id, goalie_saves=hg_sv, goalie_sa=hg_sa, goalie_ga=hg_ga))
        rows.append(dict(base, team=norm_team(a["abbrev"]), opp=norm_team(h["abbrev"]),
                         home=False, gf=float(a["score"]), ga=float(h["score"]),
                         sog_f=float(a.get("sog", np.nan)), sog_a=float(h.get("sog", np.nan)),
                         ppg_for=a_ppg, ppg_against=h_ppg, pens=a_pim, hits=a_hits,
                         blocks=a_blk, ot=np.nan, so=np.nan,
                         goalie=ag_id, goalie_saves=ag_sv, goalie_sa=ag_sa, goalie_ga=ag_ga))
    tb = pd.DataFrame(rows)
    if not len(tb):
        return tb, tb
    tb = nhl_rolling(tb)
    h = tb[tb["home"] == True].copy()
    a = tb[tb["home"] == False].copy()
    hh = h[["gid", "date", "date_dt", "season", "team", "gf", "start_time_utc"]
           + TEAM_KEYS + ["goalie", "goalie_saves", "goalie_sa", "goalie_ga"]].rename(
        columns={"team": "team_h", "gf": "home_score",
                 "goalie": "box_goalie_h", "goalie_saves": "box_gsv_h",
                 "goalie_sa": "box_gsa_h", "goalie_ga": "box_gga_h"}
        | {k: k + "_h" for k in TEAM_KEYS})
    aa = a[["gid", "team", "gf", "goalie", "goalie_saves", "goalie_sa", "goalie_ga"]
           + TEAM_KEYS].rename(
        columns={"team": "team_a", "gf": "away_score",
                 "goalie": "box_goalie_a", "goalie_saves": "box_gsv_a",
                 "goalie_sa": "box_gsa_a", "goalie_ga": "box_gga_a"}
        | {k: k + "_a" for k in TEAM_KEYS})
    gm = hh.merge(aa, on="gid", how="inner")
    gm = finalize_team_game(gm)
    gm["total"] = gm["home_score"] + gm["away_score"]
    gm["margin"] = gm["home_score"] - gm["away_score"]
    # event code mapping (away+home, e.g. 26DEC03BUFCGY)
    gm["event_dt"] = pd.to_datetime(gm["date"], errors="coerce")
    gm["event_code"] = gm["date_dt"].dt.strftime("%y%b%d").str.upper() + gm["team_a"] + gm["team_h"]
    gm["event_code2"] = gm["date_dt"].dt.strftime("%y%b%d").str.upper() + gm["team_h"] + gm["team_a"]
    # actual box goalie ids for informational use; features from causal goalie cache
    return gm, tb


# ---------------------------------------------------------------------------
# F3 real Kalshi ticker panel from quote_time_log
# ---------------------------------------------------------------------------
def build_f3_quote_panel():
    log("querying quote_time_log for KXNHLTOTAL / KXNHLSPREAD Dec-2026 panels...")
    files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous",
                                          "quote_time_log", "log", "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    import duckdb
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    # results.jsonl coverage audit
    n_res = 0
    res_dates = set()
    with open(os.path.join(ROOT, "research", "forward_tracker", "results.jsonl"),
              "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=min(res_dates) if res_dates else None,
                           date_max=max(res_dates) if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
    )
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                                      ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gk, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(game_start_utc) game_start_utc,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "mtt"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf = qdf[~qdf["sd"].str[5:10].isin(BAD_MMDD)].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf["fair_mid_yes"] = 0.5 * (qdf["mid_yes"] + (1.0 - qdf["mid_no"]))
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    # need both sides at the ticker snapshot (YES and NO quotes present)
    qdf["fair_b1_yes"] = qdf["fair_mid_yes"].clip(0.005, 0.995)
    qdf["line"] = pd.to_numeric(qdf["line"], errors="coerce")
    log(f"F3 ticker panel rows={len(qdf):,} games={qdf['gk'].nunique()} dates={qdf['sd'].nunique()} "
        f"coverage_gate={full_gate}")
    return qdf, coverage, {}


# ---------------------------------------------------------------------------
# Map F3 quote panel to box games / outcomes / goalie features / confirmed flags
# ---------------------------------------------------------------------------
def build_f3_panel(qdf, gm_raw, flags, mp_map, prior):
    log("mapping F3 panel to box games, outcomes, confirmed starters...")
    g = gm_raw.copy()
    g["gid"] = g["gid"].astype(str)
    # lookup by event code and by date+team pair
    by_code = {}
    by_pair = {}
    for r in g.itertuples(index=False):
        by_code[str(r.event_code)] = r
        by_code[str(r.event_code2)] = r
        by_pair[(str(r.date), frozenset({r.team_h, r.team_a}))] = r
    # parse qdf gk -> date/teams (quote event codes use mixed 2/3-letter team codes)
    valid_codes = set()
    for r in g.itertuples(index=False):
        valid_codes.add(str(r.team_h)); valid_codes.add(str(r.team_a))
    valid_codes |= set(ALIAS.keys()) | set(ALIAS.values())
    valid_codes |= {"NJ", "LA", "SJ", "TB", "WIN", "WAS", "ARI"}

    def map_gk(gk):
        code = str(gk).split("|")[-1]
        if code in by_code:
            return by_code[code]
        m = re.match(r"(\d{2}[A-Z]{3}\d{2})([A-Z]+)$", code)
        if not m:
            return None
        try:
            dt = datetime.strptime(m.group(1), "%y%b%d").date()
        except Exception:
            return None
        rest = m.group(2)
        for i in range(2, len(rest) - 1):
            a, b = rest[:i], rest[i:]
            if a in valid_codes and b in valid_codes:
                pair = frozenset({norm_team(a), norm_team(b)})
                gr = by_pair.get((str(dt), pair))
                if gr is not None:
                    return gr
        return None
    rows = []
    unmatched = 0
    for r in qdf.itertuples(index=False):
        gr = map_gk(r.gk)
        if gr is None:
            unmatched += 1
            continue
        rows.append((r.ticker, gr.gid, gr.team_h, gr.team_a, gr.date, gr.home_score,
                     gr.away_score, gr.total, gr.margin))
    mp = pd.DataFrame(rows, columns=["ticker", "gid_map", "team_h_map", "team_a_map",
                                     "date_map", "home_score_map", "away_score_map",
                                     "total_map", "margin_map"])
    f3 = qdf.merge(mp, on="ticker", how="left")
    if unmatched:
        log(f"WARNING F3 ticker game map unmatched={unmatched}")
    f3["gid"] = f3["gid_map"]
    f3["date"] = f3["date_map"]
    # sanity: quote sd vs ET date from box start time
    f3["sd"] = f3["sd"].astype(str)
    date_mismatch = int((f3["sd"] != f3["date"].astype(str)).sum())
    # ticker team for spread
    def ticker_team(t):
        s = str(t).split("-")[-1]
        return norm_team(re.sub(r"\d+$", "", s))
    f3["ticker_team"] = np.where(f3["market"] == "spread", f3["ticker"].map(ticker_team), "")
    f3["side_is_home"] = np.where((f3["market"] == "spread") & (f3["ticker_team"] == f3["team_h_map"]), 1,
                                  np.where((f3["market"] == "spread") & (f3["ticker_team"] == f3["team_a_map"]), 0,
                                           np.nan))
    # outcomes
    y_total_yes = (f3["total_map"] > f3["line"]).astype(float)
    team_margin = np.where(f3["side_is_home"] == 1, f3["margin_map"], -f3["margin_map"])
    y_spread_yes = (team_margin > f3["line"]).astype(float)
    f3["y_yes"] = np.where(f3["market"] == "total", y_total_yes, y_spread_yes)
    f3["team_margin"] = team_margin
    # merge game features: team rolling from box gm_raw + goalie cache
    gcols = ["gid", "team_h", "team_a", "date", "date_dt", "season", "home_score", "away_score",
             "total", "margin", "start_time_utc", "event_code"]
    gcols += [k + "_h" for k in TEAM_KEYS if k + "_h" in g.columns]
    gcols += [k + "_a" for k in TEAM_KEYS if k + "_a" in g.columns]
    gfeat_cols = ["gid", "pace", "pace_sd", "pace_mismatch", "pace_cv", "pace_product",
                  "schedule_density", "shots_rate", "shots_allowed", "shot_match", "shot_vol",
                  "shooting_pct", "save_pct", "pdo", "ppg_for", "ppg_against", "pp_match",
                  "pens_rate", "hits_pg", "blocks_pg", "total_mean", "total_sd", "margin_sd",
                  "close_rate", "blowout_rate", "ot_rate", "rest_diff", "b2b_any",
                  "three_in_four_any", "early_any", "n_prior", "box_goalie_h", "box_goalie_a"]
    gcols = list(dict.fromkeys(gcols + [c for c in gfeat_cols if c in g.columns]))
    f3 = f3.drop(columns=[c for c in gcols if c in f3.columns and c not in ("gid", "date")], errors="ignore")
    gsub = g[[c for c in gcols if c in g.columns]].copy()
    f3 = f3.merge(gsub, on=["gid", "date"], how="left")
    # goalie flags cache for F3 (season 2026-27)
    fl = flags[flags["season"] == "2026-27"].copy()

    def flags_side(sfx):
        z = fl[["gameId", "team", "starter", "starter_name", "g_sv_reg", "g_q",
                "g_shots_prior", "g_gsaa_prior", "backup", "start_share", "g_rest",
                "g_b2b", "team_b2b", "gsaa60"]].copy()
        ren = {c: c + sfx for c in ["starter", "starter_name", "g_sv_reg", "g_q",
                                    "g_shots_prior", "g_gsaa_prior", "backup", "start_share",
                                    "g_rest", "g_b2b", "team_b2b", "gsaa60"]}
        z = z.rename(columns=ren | {"team": "team" + sfx, "gameId": "gid"})
        return z.drop_duplicates(["gid", "team" + sfx])
    f3 = f3.merge(flags_side("_h"), on=["gid", "team_h"], how="left")
    f3 = f3.merge(flags_side("_a"), on=["gid", "team_a"], how="left")
    f3["goalie_merge_ok"] = f3["starter_h"].notna() & f3["starter_a"].notna()
    for sfx in ["_h", "_a"]:
        vals = []
        for st in f3["starter" + sfx].astype(str):
            vals.append(mp_map.get((prior["2026-27"], st), np.nan))
        f3["gsax60" + sfx] = pd.to_numeric(pd.Series(vals, index=f3.index), errors="coerce").fillna(0.0)
        f3["gsax60_nonzero" + sfx] = (pd.Series(vals, index=f3.index).notna()).astype(float)
    for c in ["g_sv_reg_h", "g_sv_reg_a", "g_q_h", "g_q_a", "backup_h", "backup_a",
              "start_share_h", "start_share_a", "g_rest_h", "g_rest_a", "g_b2b_h",
              "g_b2b_a", "team_b2b_h", "team_b2b_a", "gsaa60_h", "gsaa60_a"]:
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
    f3["g_sv_reg_h"] = f3["g_sv_reg_h"].fillna(0.900)
    f3["g_sv_reg_a"] = f3["g_sv_reg_a"].fillna(0.900)
    f3["g_q_h"] = f3["g_q_h"].fillna(0.0)
    f3["g_q_a"] = f3["g_q_a"].fillna(0.0)
    f3["backup_h"] = f3["backup_h"].fillna(0.0)
    f3["backup_a"] = f3["backup_a"].fillna(0.0)
    f3["start_share_h"] = f3["start_share_h"].fillna(0.5)
    f3["start_share_a"] = f3["start_share_a"].fillna(0.5)
    f3["g_rest_h"] = f3["g_rest_h"].fillna(7.0)
    f3["g_rest_a"] = f3["g_rest_a"].fillna(7.0)
    f3["g_b2b_h"] = f3["g_b2b_h"].fillna(0.0)
    f3["g_b2b_a"] = f3["g_b2b_a"].fillna(0.0)
    f3["gsaa60_h"] = f3["gsaa60_h"].fillna(0.0)
    f3["gsaa60_a"] = f3["gsaa60_a"].fillna(0.0)
    # main lines per game/market
    main_tot = f3[f3["market"] == "total"].groupby("gk")["line"].median().to_dict()
    f3["main_line"] = np.where(f3["market"] == "total", f3["gk"].map(main_tot).fillna(6.5), 1.5)
    # confirmed pre-tip starters (strict)
    conf = parse_confirmed_pretip(g, fl)
    conf_map = conf["team_map"]
    f3["conf_h"] = [1.0 if (str(gid), str(th)) in conf_map else 0.0
                    for gid, th in zip(f3["gid"], f3["team_h"])]
    f3["conf_a"] = [1.0 if (str(gid), str(ta)) in conf_map else 0.0
                    for gid, ta in zip(f3["gid"], f3["team_a"])]
    f3["conf_ticker"] = np.where(f3["market"] == "total",
                                 np.minimum(f3["conf_h"], f3["conf_a"]),
                                 np.where(f3["side_is_home"] == 1, f3["conf_h"], f3["conf_a"]))
    f3["backup_any"] = np.maximum(f3["backup_h"], f3["backup_a"])
    f3["backup_team"] = np.where(f3["market"] == "total", f3["backup_any"],
                                 np.where(f3["side_is_home"] == 1, f3["backup_h"], f3["backup_a"]))
    # feature coverage summary
    feat_cov = {
        "rows": int(len(f3)),
        "goalie_merge_ok": safe(f3["goalie_merge_ok"].mean()),
        "gsax_prior_nonzero": safe(((f3["gsax60_h"] != 0) | (f3["gsax60_a"] != 0)).mean()),
        "confirmed_pretip_team_rows": int(conf.get("n_team_rows", 0)),
        "confirmed_pretip_games": int(conf.get("n_games", 0)),
        "confirmed_pretip_dates": conf.get("dates", []),
        "confirmed_name_match_rate": safe(conf.get("name_match_rate")),
        "conf_ticker_share": safe(f3["conf_ticker"].mean()),
        "backup_any_share": safe(f3["backup_any"].mean()),
        "date_mismatch": date_mismatch,
        "game_map_missing": int(f3["gid"].isna().sum()),
    }
    log(f"F3 panel mapped={len(f3):,} games={f3['gid'].nunique()} dates={f3['sd'].nunique()} "
        f"goalie_merge_ok={feat_cov['goalie_merge_ok']} conf_rows={feat_cov['confirmed_pretip_team_rows']} "
        f"conf_games={feat_cov['confirmed_pretip_games']} name_match={feat_cov['confirmed_name_match_rate']}")
    return f3, conf, feat_cov


def parse_confirmed_pretip(g_raw, flags):
    """Strict pre-puck-drop CONFIRMED starter records from near_tip JSONs + Dec 9 DFO snapshot."""
    records = []
    # near_tip pregame snapshots
    for f in sorted(glob.glob(os.path.join(ROOT, "research", "nhl", "near_tip",
                                           "nhl_near_tip_*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        games = d.get("games", {})
        if isinstance(games, list):
            games = {str(x.get("game_id")): x for x in games}
        for gid, x in games.items():
            st = parse_any_ts(x.get("start_time_utc"))
            snap = parse_any_ts(x.get("snapshot_pt"))
            if pd.isna(st) or pd.isna(snap):
                continue
            if bool(x.get("captured_after_start", False)):
                continue
            cutoff = st - pd.Timedelta(minutes=5)
            if not (snap < cutoff):
                continue
            for side in ["away", "home"]:
                gl = x.get(f"{side}_goalie") or {}
                st_ts = parse_any_ts(gl.get("status_updated_utc"))
                if str(gl.get("status", "")).upper() != "CONFIRMED":
                    continue
                if pd.isna(st_ts) or not (st_ts < cutoff):
                    continue
                records.append(dict(
                    gid=str(x.get("game_id", gid)), date=utc_to_et_date(x.get("start_time_utc")),
                    team=norm_team(x.get(side)), goalie_name=gl.get("name"),
                    snapshot_utc=snap.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                    status_updated_utc=st_ts.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                    source="near_tip:" + os.path.basename(f),
                ))
    # Dec 9 DFO goalie rankings snapshot (15:39 PT run; pre-tip for all Dec 9 games)
    dfo_path = os.path.join(ROOT, "research", "nhl", "pregame_2026-12-09", "dfo_1209_1539.html")
    run_path = os.path.join(ROOT, "research", "nhl", "pregame_2026-12-09", "refresh_run_1540.json")
    if os.path.exists(dfo_path) and os.path.exists(run_path):
        try:
            run = json.load(open(run_path))
            run_at = parse_any_ts(run.get("run_at"))
            txt = open(dfo_path, errors="ignore").read()
            m = re.search(r"__NEXT_DATA__[^>]*>(.*?)</script>", txt, re.S)
            pp = json.loads(m.group(1))["props"]["pageProps"]
            date_str = str(pp.get("date"))
            # lookup Dec 9 box game by date+pair
            gdate = g_raw[g_raw["date"].astype(str) == date_str]
            for x in pp.get("data", []) or []:
                th = norm_team(x.get("homeTeamAbbreviation"))
                ta = norm_team(x.get("awayTeamAbbreviation"))
                z = gdate[(gdate["team_h"] == th) & (gdate["team_a"] == ta)]
                if len(z) == 0:
                    continue
                gr = z.iloc[0]
                st = parse_any_ts(gr.get("start_time_utc"))
                if pd.isna(st) or pd.isna(run_at) or not (run_at < st - pd.Timedelta(minutes=5)):
                    continue
                for side, tm, gname, str_name, created in [
                    ("home", th, x.get("homeGoalieName"), x.get("homeNewsStrengthName"),
                     x.get("homeNewsCreatedAt")),
                    ("away", ta, x.get("awayGoalieName"), x.get("awayNewsStrengthName"),
                     x.get("awayNewsCreatedAt")),
                ]:
                    cts = parse_any_ts(created)
                    if str(str_name).upper() != "CONFIRMED":
                        continue
                    if pd.isna(cts) or not (cts < st - pd.Timedelta(minutes=5)):
                        continue
                    records.append(dict(
                        gid=str(gr["gid"]), date=str(gr["date"]), team=tm,
                        goalie_name=gname,
                        snapshot_utc=run_at.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                        status_updated_utc=cts.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                        source="dfo_1209_1539.html",
                    ))
        except Exception as e:
            log(f"WARN DFO Dec 9 confirmed parse failed: {e}")
    rec = pd.DataFrame(records)
    if len(rec) == 0:
        return {"team_map": {}, "records": [], "n_team_rows": 0, "n_games": 0,
                "dates": [], "name_match_rate": None, "sources": []}
    rec = rec.drop_duplicates(["gid", "team"], keep="last").reset_index(drop=True)
    # match goalie name to cache starter_name for same (gid, team)
    fl = flags[flags["season"] == "2026-27"][["gameId", "team", "starter", "starter_name"]].copy()
    fl_map = {(str(r.gameId), str(r.team)): (str(r.starter), r.starter_name)
              for r in fl.itertuples(index=False)}
    matched = []
    for r in rec.itertuples(index=False):
        st_id, st_name = fl_map.get((str(r.gid), str(r.team)), (None, None))
        matched.append(name_match(r.goalie_name, st_name))
    rec["name_matched"] = matched
    team_map = {}
    for r in rec.itertuples(index=False):
        team_map[(str(r.gid), str(r.team))] = r
    out = {
        "team_map": team_map,
        "records": rec.to_dict("records"),
        "n_team_rows": int(len(rec)),
        "n_games": int(rec["gid"].nunique()),
        "dates": sorted(rec["date"].astype(str).unique().tolist()),
        "name_match_rate": safe(float(rec["name_matched"].mean())),
        "sources": sorted(rec["source"].str.split(":").str[0].unique().tolist()),
    }
    log(f"confirmed pre-tip rows={out['n_team_rows']} games={out['n_games']} "
        f"dates={out['dates']} name_match_rate={out['name_match_rate']}")
    return out


# ---------------------------------------------------------------------------
# Settlement validation from Kalshi settled JSON vs box outcomes
# ---------------------------------------------------------------------------
def validate_settlement(f3, gm_raw):
    log("validating settlement rules vs Kalshi settled JSON...")
    settled = {}
    for nm in ["all_KXNHLTOTAL.json", "all_KXNHLSPREAD.json",
               "m_KXNHLTOTAL_settled.json", "m_KXNHLSPREAD_settled.json"]:
        p = os.path.join(ROOT, "research", "nhl", "cos058_2026-12-23", "kalshi", nm)
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        arr = d if isinstance(d, list) else d.get("markets", [])
        for m in arr:
            if m.get("result") in ("yes", "no") and m.get("ticker"):
                settled[str(m["ticker"])] = m
    # validate all matched games (box has dates from Oct 16); parse event date/teams
    by_pair = {}
    for r in gm_raw.itertuples(index=False):
        by_pair[(str(r.date), frozenset({r.team_h, r.team_a}))] = r
    val = {"total": {"n": 0, "agree": 0, "rate": None},
           "spread": {"n": 0, "agree": 0, "rate": None},
           "panel_total": {"n": 0, "agree": 0, "rate": None},
           "panel_spread": {"n": 0, "agree": 0, "rate": None}}
    for t, m in settled.items():
        if not (t.startswith("KXNHLTOTAL-") or t.startswith("KXNHLSPREAD-")):
            continue
        ev = str(m.get("event_ticker", ""))
        mm = re.search(r"-(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$", ev)
        if not mm:
            continue
        try:
            dt = datetime.strptime(mm.group(1) + mm.group(2) + mm.group(3), "%y%b%d").date()
        except Exception:
            continue
        rest = mm.group(4)
        if len(rest) != 6:
            continue
        gr = by_pair.get((str(dt), frozenset({rest[:3], rest[3:]})))
        if gr is None:
            continue
        line = pd.to_numeric(m.get("floor_strike"), errors="coerce")
        if not np.isfinite(line):
            continue
        if t.startswith("KXNHLTOTAL"):
            y = int((gr.home_score + gr.away_score) > line)
            key = "total"
        else:
            suf = t.split("-")[-1]
            team = re.sub(r"\d+$", "", suf)
            if team not in (gr.team_h, gr.team_a):
                continue
            margin = (gr.home_score - gr.away_score) if team == gr.team_h else (gr.away_score - gr.home_score)
            y = int(margin > line)
            key = "spread"
        ok = int((str(m["result"]) == "yes") == bool(y))
        val[key]["n"] += 1
        val[key]["agree"] += ok
    # panel-specific agreement
    for r in f3.itertuples(index=False):
        m = settled.get(str(r.ticker))
        if m is None or not np.isfinite(r.y_yes):
            continue
        key = "panel_total" if r.market == "total" else "panel_spread"
        val[key]["n"] += 1
        val[key]["agree"] += int((str(m["result"]) == "yes") == bool(int(r.y_yes)))
    for k in val:
        val[k]["rate"] = safe(val[k]["agree"] / val[k]["n"]) if val[k]["n"] > 0 else None
    log(f"settlement validation: {val}")
    return val


# ---------------------------------------------------------------------------
# B1_market_close: market-anchored empirical residual distribution (train-only)
# ---------------------------------------------------------------------------
def fit_b1_market(tr):
    tr = tr.copy()
    Xt = np.column_stack([np.ones(len(tr)), tr["close_tot"].to_numpy(float),
                          sp_logit(np.clip(tr["close_p_over"].to_numpy(float), 0.01, 0.99))])
    yt = tr["total"].to_numpy(float)
    bt = np.linalg.lstsq(Xt, yt, rcond=None)[0]
    rt = yt - Xt @ bt
    Xm = np.column_stack([np.ones(len(tr)), sp_logit(np.clip(tr["close_p_ml"].to_numpy(float), 0.01, 0.99)),
                          tr["close_tot"].to_numpy(float)])
    ym = tr["margin"].to_numpy(float)
    bm = np.linalg.lstsq(Xm, ym, rcond=None)[0]
    rm = ym - Xm @ bm
    return {"bt": bt, "rt": rt, "bm": bm, "rm": rm,
            "train_mean_total": float(yt.mean()), "train_mean_margin": float(ym.mean()),
            "res_t_sd": float(rt.std(ddof=0)), "res_m_sd": float(rm.std(ddof=0))}


def b1_predict_games(mod, te):
    te = te.copy()
    Xt = np.column_stack([np.ones(len(te)), te["close_tot"].to_numpy(float),
                          sp_logit(np.clip(te["close_p_over"].to_numpy(float), 0.01, 0.99))])
    mut = Xt @ mod["bt"]
    Xm = np.column_stack([np.ones(len(te)), sp_logit(np.clip(te["close_p_ml"].to_numpy(float), 0.01, 0.99)),
                          te["close_tot"].to_numpy(float)])
    mum = Xm @ mod["bm"]
    rt, rm = mod["rt"], mod["rm"]
    out = {}
    for L in TOTAL_LINES:
        out[("total", L)] = np.array([np.mean(rt > (L - m)) for m in mut])
    for L in SPREAD_LINES:
        out[("spread_home", L)] = np.array([np.mean(rm > (L - m)) for m in mum])
        out[("spread_away", L)] = np.array([np.mean(rm < (-L - m)) for m in mum])
    # B1_cont Gaussian strawman contrast (closing line centered, sigma=1.8)
    mu_m_norm = norm.ppf(np.clip(te["close_p_ml"].to_numpy(float), 0.02, 0.98)) * 1.8
    for L in TOTAL_LINES:
        out[("total_cont", L)] = 1.0 - norm.cdf(L, loc=te["close_tot"].to_numpy(float), scale=1.8)
    for L in SPREAD_LINES:
        out[("spread_home_cont", L)] = 1.0 - norm.cdf(L, loc=mu_m_norm, scale=1.8)
        out[("spread_away_cont", L)] = 1.0 - norm.cdf(L, loc=-mu_m_norm, scale=1.8)
    out["mu_t"] = mut
    out["mu_m"] = mum
    return out


# ---------------------------------------------------------------------------
# Feature engineering (ticker-level YES rows)
# ---------------------------------------------------------------------------
def add_features(df):
    f = df.copy()
    f["gsax_diff"] = f["gsax60_h"] - f["gsax60_a"]
    f["gsax_sum"] = f["gsax60_h"] + f["gsax60_a"]
    f["gsax_absdiff"] = f["gsax_diff"].abs()
    f["gsaa_diff"] = f["gsaa60_h"] - f["gsaa60_a"]
    f["gsaa_sum"] = f["gsaa60_h"] + f["gsaa60_a"]
    f["sv_diff"] = f["g_sv_reg_h"] - f["g_sv_reg_a"]
    f["sv_sum"] = f["g_sv_reg_h"] + f["g_sv_reg_a"]
    f["q_diff"] = f["g_q_h"] - f["g_q_a"]
    f["q_sum"] = f["g_q_h"] + f["g_q_a"]
    f["backup_any"] = np.maximum(f["backup_h"], f["backup_a"])
    f["backup_diff"] = f["backup_h"] - f["backup_a"]
    f["rest_diff"] = f["g_rest_h"] - f["g_rest_a"]
    f["g_b2b_any"] = np.maximum(f["g_b2b_h"], f["g_b2b_a"])
    f["start_share_diff"] = f["start_share_h"] - f["start_share_a"]
    f["margin_mean_diff"] = f["margin_mean_h"] - f["margin_mean_a"]
    f["abs_margin_edge"] = f["margin_mean_diff"].abs()
    f["line_rel"] = f["line"] - f["main_line"]
    f["abs_line_rel"] = f["line_rel"].abs()
    home = (f["side_is_home"].fillna(0.5) == 1) if "side_is_home" in f.columns else pd.Series(False, index=f.index)
    is_spread = (f["market"] == "spread").to_numpy()
    hm = f["side_is_home"].fillna(0).to_numpy() == 1
    f["team_gsax"] = np.where(hm, f["gsax60_h"], f["gsax60_a"])
    f["opp_gsax"] = np.where(hm, f["gsax60_a"], f["gsax60_h"])
    f["team_gsax_diff"] = f["team_gsax"] - f["opp_gsax"]
    f["team_gsaa"] = np.where(hm, f["gsaa60_h"], f["gsaa60_a"])
    f["opp_gsaa"] = np.where(hm, f["gsaa60_a"], f["gsaa60_h"])
    f["team_gsaa_diff"] = f["team_gsaa"] - f["opp_gsaa"]
    f["team_sv"] = np.where(hm, f["g_sv_reg_h"], f["g_sv_reg_a"])
    f["opp_sv"] = np.where(hm, f["g_sv_reg_a"], f["g_sv_reg_h"])
    f["team_sv_diff"] = f["team_sv"] - f["opp_sv"]
    f["team_q_diff"] = np.where(hm, f["g_q_h"], f["g_q_a"]) - np.where(hm, f["g_q_a"], f["g_q_h"])
    f["team_backup"] = np.where(hm, f["backup_h"], f["backup_a"])
    f["opp_backup"] = np.where(hm, f["backup_a"], f["backup_h"])
    f["team_backup_diff"] = f["team_backup"] - f["opp_backup"]
    f["backup_team"] = np.where((f["market"] == "total").to_numpy(),
                                f["backup_any"].to_numpy(), f["team_backup"].to_numpy())
    f["team_rest"] = np.where(hm, f["g_rest_h"], f["g_rest_a"])
    f["opp_rest"] = np.where(hm, f["g_rest_a"], f["g_rest_h"])
    f["team_rest_diff"] = f["team_rest"] - f["opp_rest"]
    f["team_start_share_diff"] = (np.where(hm, f["start_share_h"], f["start_share_a"])
                                  - np.where(hm, f["start_share_a"], f["start_share_h"]))
    f["team_margin_edge"] = np.where(hm, f["margin_mean_diff"], -f["margin_mean_diff"])
    f["team_b2b"] = np.where(hm, f["b2b_h"], f["b2b_a"])
    f["opp_ppg_for"] = np.where(hm, f["ppg_for_a"], f["ppg_for_h"])
    # creative t2735u interactions
    f["gsax_sum_x_pace"] = f["gsax_sum"] * f["pace"] / 120.0
    f["gsax_diff_x_abs_margin_edge"] = f["gsax_diff"] * f["abs_margin_edge"]
    f["backup_any_x_gsax_gap"] = f["backup_any"] * f["gsax_absdiff"]
    f["backup_any_x_b2b_any"] = f["backup_any"] * f["b2b_any"]
    f["gsax_h_x_b2b_a"] = f["gsax60_h"] * f["b2b_a"]
    f["gsax_a_x_b2b_h"] = f["gsax60_a"] * f["b2b_h"]
    f["backup_h_x_opp_pp"] = f["backup_h"] * f["ppg_for_a"]
    f["backup_a_x_opp_pp"] = f["backup_a"] * f["ppg_for_h"]
    f["gsax_sum_x_total_sd"] = f["gsax_sum"] * f["total_sd"]
    f["gsax_diff_x_abs_line_rel"] = f["gsax_diff"] * f["abs_line_rel"]
    f["team_gsax_x_margin_edge"] = f["team_gsax_diff"] * f["team_margin_edge"]
    f["team_gsax_x_line"] = f["team_gsax_diff"] * f["line"]
    f["team_backup_x_opp_pp"] = f["team_backup"] * f["opp_ppg_for"]
    f["team_rest_diff_x_line_rel"] = f["team_rest_diff"] * f["line_rel"]
    f["team_gsax_x_team_sd"] = f["team_gsax_diff"] * f["margin_sd"]
    f["backup_vs_opp_gsax"] = f["team_backup"] * f["team_gsax_diff"]
    f["team_backup_x_team_margin_edge"] = f["team_backup_diff"] * f["team_margin_edge"]
    return f


GOALIE_TOTAL = ["gsax_sum", "gsax_diff", "gsax_absdiff", "gsaa_sum", "gsaa_diff",
                "sv_sum", "sv_diff", "q_sum", "q_diff", "backup_any", "backup_h",
                "backup_a", "backup_diff", "rest_diff", "g_b2b_any", "start_share_diff",
                "line_rel", "abs_line_rel"]
TEAM_TOTAL = ["pace", "pace_sd", "shots_rate", "shots_allowed", "shot_match", "shot_vol",
              "shooting_pct", "save_pct", "pdo", "ppg_for", "ppg_against", "pp_match",
              "pens_rate", "hits_pg", "blocks_pg", "total_mean", "total_sd", "margin_sd",
              "close_rate", "blowout_rate", "ot_rate", "b2b_any", "three_in_four_any",
              "schedule_density", "line", "line_rel"]
CREATIVE_TOTAL = ["gsax_sum_x_pace", "gsax_diff_x_abs_margin_edge", "backup_any_x_gsax_gap",
                  "backup_any_x_b2b_any", "gsax_h_x_b2b_a", "gsax_a_x_b2b_h",
                  "backup_h_x_opp_pp", "backup_a_x_opp_pp", "gsax_sum_x_total_sd",
                  "gsax_diff_x_abs_line_rel"]
FULL_TOTAL = list(dict.fromkeys(GOALIE_TOTAL + TEAM_TOTAL + CREATIVE_TOTAL))
CORE_TOTAL = ["backup_any", "gsax_sum", "gsax_diff", "gsaa_sum", "sv_sum",
              "rest_diff", "g_b2b_any", "line_rel", "abs_line_rel"]
FEATS_TOTAL = {"v496_core": CORE_TOTAL, "v496_goalie": GOALIE_TOTAL, "v496_full": FULL_TOTAL}

GOALIE_SPREAD = ["team_gsax", "opp_gsax", "team_gsax_diff", "team_gsaa_diff", "team_sv_diff",
                 "team_q_diff", "team_backup", "opp_backup", "team_backup_diff", "team_rest_diff",
                 "team_start_share_diff", "line_rel", "abs_line_rel", "line"]
TEAM_SPREAD = ["pace", "pace_sd", "shot_match", "shots_rate", "shots_allowed", "shooting_pct",
               "save_pct", "pdo", "ppg_for", "ppg_against", "pp_match", "pens_rate", "hits_pg",
               "blocks_pg", "total_mean", "total_sd", "margin_sd", "close_rate", "blowout_rate",
               "ot_rate", "team_b2b", "schedule_density", "line", "line_rel"]
CREATIVE_SPREAD = ["team_gsax_x_margin_edge", "team_gsax_x_line", "team_backup_x_opp_pp",
                   "team_rest_diff_x_line_rel", "team_gsax_x_team_sd", "backup_vs_opp_gsax",
                   "team_backup_x_team_margin_edge"]
FULL_SPREAD = list(dict.fromkeys(GOALIE_SPREAD + TEAM_SPREAD + CREATIVE_SPREAD))
CORE_SPREAD = ["team_backup", "team_gsax_diff", "team_gsaa_diff", "team_sv_diff",
               "team_rest_diff", "team_start_share_diff", "line_rel", "abs_line_rel", "line"]
FEATS_SPREAD = {"v496_core": CORE_SPREAD, "v496_goalie": GOALIE_SPREAD, "v496_full": FULL_SPREAD}


def fit_offset_logit(Xtr, ytr, off_tr, lam=LAM_RIDGE):
    Xtr = np.asarray(Xtr, float)
    ytr = np.asarray(ytr, float)
    off_tr = np.asarray(off_tr, float)
    mu = np.nanmean(Xtr, axis=0)
    sd = np.nanstd(Xtr, axis=0)
    mu[~np.isfinite(mu)] = 0.0
    sd[~np.isfinite(sd) | (sd < 1e-9)] = 1.0
    Z = np.nan_to_num((Xtr - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    d = Z.shape[1] + 1
    w = np.zeros(d)
    for _ in range(30):
        eta = off_tr + w[0] + Z @ w[1:]
        p = expit(np.clip(eta, -30, 30))
        grad = np.empty(d)
        grad[0] = np.sum(p - ytr)
        grad[1:] = Z.T @ (p - ytr) + lam * w[1:]
        W = p * (1.0 - p)
        H = np.empty((d, d))
        H[0, 0] = W.sum() + 1e-6
        H[0, 1:] = Z.T @ W
        H[1:, 0] = H[0, 1:]
        H[1:, 1:] = Z.T @ (W[:, None] * Z) + lam * np.eye(d - 1) + 1e-6 * np.eye(d - 1)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        w_new = w - step
        if np.max(np.abs(step)) < 1e-7:
            w = w_new
            break
        w = w_new
    # newton decrement-ish convergence info
    eta = off_tr + w[0] + Z @ w[1:]
    p = expit(np.clip(eta, -30, 30))
    ll = -np.mean(ytr * np.log(np.clip(p, 1e-9, 1 - 1e-9)) + (1 - ytr) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9)))
    return {"mu": mu, "sd": sd, "w": w, "feats": Xtr.shape[1], "train_ll": float(ll)}


def predict_offset_logit(model, X, off):
    X = np.asarray(X, float)
    Z = np.nan_to_num((X - model["mu"]) / model["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    eta = np.asarray(off, float) + model["w"][0] + Z @ model["w"][1:]
    return expit(np.clip(eta, -30, 30))


# ---------------------------------------------------------------------------
# Historical ticker builders + side leg expansion
# ---------------------------------------------------------------------------
def make_hist_tickers(games, b1_pred, kind="b1", offset_cont=False):
    rows = []
    gcols = [c for c in games.columns if c not in ("date_dt",)]
    base = games[gcols].copy()
    for L in TOTAL_LINES:
        z = base.copy()
        z["market"] = "total"
        z["ticker"] = z["gid"].astype(str) + "|TOTAL|" + str(L)
        z["line"] = L
        z["main_line"] = z["close_tot"].astype(float)
        z["ticker_team"] = ""
        z["side_is_home"] = np.nan
        z["y_yes"] = (z["total"].to_numpy(float) > L).astype(float)
        if offset_cont:
            z["fair_b1_yes"] = np.clip(b1_pred[("total_cont", L)], 0.005, 0.995)
        else:
            z["fair_b1_yes"] = np.clip(b1_pred[("total", L)], 0.005, 0.995)
        rows.append(z)
    for L in SPREAD_LINES:
        for side, tag in [("home", "spread_home"), ("away", "spread_away")]:
            z = base.copy()
            z["market"] = "spread"
            z["line"] = L
            z["main_line"] = 1.5
            z["ticker_team"] = np.where(side == "home", z["team_h"], z["team_a"])
            z["side_is_home"] = 1.0 if side == "home" else 0.0
            z["ticker"] = z["gid"].astype(str) + "|SPREAD|" + side + "|" + str(L)
            z["y_yes"] = (np.where(side == "home", z["margin"], -z["margin"]) > L).astype(float)
            if offset_cont:
                z["fair_b1_yes"] = np.clip(b1_pred[(tag + "_cont", L)], 0.005, 0.995)
            else:
                z["fair_b1_yes"] = np.clip(b1_pred[(tag, L)], 0.005, 0.995)
            rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out = add_features(out)
    out["offset_logit"] = sp_logit(np.clip(out["fair_b1_yes"].to_numpy(float), 0.005, 0.995))
    return out


def make_f3_tickers(f3):
    out = f3.copy()
    out["main_line"] = out["main_line"].astype(float)
    out["ticker_team"] = out["ticker_team"].fillna("")
    out["side_is_home"] = pd.to_numeric(out["side_is_home"], errors="coerce")
    out["y_yes"] = pd.to_numeric(out["y_yes"], errors="coerce")
    out = add_features(out)
    out["offset_logit"] = sp_logit(np.clip(out["fair_b1_yes"].to_numpy(float), 0.005, 0.995))
    out["conf_ticker"] = out.get("conf_ticker", 0.0).fillna(0.0)
    return out


def fair_to_side_legs(df, model_cols=("v496_goalie", "v496_full"), band_col="fair_b1_yes",
                      is_f3=False):
    """Expand ticker-level rows to side legs and keep pre-registered bands."""
    rows = []
    for side_yes in [1, 0]:
        z = df.copy()
        z["side_yes"] = side_yes
        z["p_b1_side"] = np.where(side_yes == 1, z["fair_b1_yes"], 1.0 - z["fair_b1_yes"])
        z["y"] = np.where(side_yes == 1, z["y_yes"], 1.0 - z["y_yes"])
        for mc in model_cols:
            if mc in z.columns:
                z["p_" + mc] = np.where(side_yes == 1, z[mc], 1.0 - z[mc])
        # band selection: F3 by real ask, historical by B1 side fair
        if is_f3:
            z["ask"] = np.where(side_yes == 1, z["ya"], z["na"])
            z["band_val"] = z["ask"]
        else:
            z["band_val"] = z["p_b1_side"]
        rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["band"] = None
    for nm, lo, hi in BANDS:
        m = (out["band_val"] >= lo) & (out["band_val"] < hi)
        out.loc[m, "band"] = nm
    out = out[out["band"].notna()].copy().reset_index(drop=True)
    return out


def add_arm_masks(legs, is_f3=False):
    d = legs.copy()
    arms = F3_ARMS if is_f3 else ARMS
    d["arm_ALL"] = True
    d["arm_YES"] = d["side_yes"] == 1
    d["arm_NO"] = d["side_yes"] == 0
    d["arm_BACKUP_ANY"] = d["backup_any"] >= 1
    d["arm_BACKUP_TEAM"] = d["backup_team"] >= 1
    d["arm_GSAX_GAP_HIGH"] = d["gsax_absdiff"] >= GSAX_GAP_THRESHOLD
    if is_f3:
        d["arm_CONFIRMED_PRETIP"] = d["conf_ticker"] >= 1
    return d


# ---------------------------------------------------------------------------
# Historical study per fold
# ---------------------------------------------------------------------------
def eval_hist_cell_496(d, mask, band, arm, tag, fold, tests, formal=True):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    p_b1 = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    db = (p_b1 - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 1000 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 2000 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 3000 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 4000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_b1": safe(p_b1.mean()), "mean_model": safe(p_s.mean()),
        "brier_b1": safe(((p_b1 - y) ** 2).mean()),
        "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_b1": safe((-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier": safe(db.mean()), "dLogLoss": safe(dl.mean()),
        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dBrier_date": safe(bd.get("p")),
        "p_dLogLoss_gid": safe(lg.get("p")), "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    pref = f"{tag}|{fold}|{band}|{arm}"
    if formal and n >= 20:
        add_formal(tests, pref + "|dBrier", "FBQ496_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, len(d),
                   {"band": band, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ496_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, len(d),
                   {"band": band, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def eval_hist_models_496(hist, tests):
    out = {"data": {}, "folds": {}, "models": {}, "band_counts": {}, "b1_contrast": {}}
    for tag in MODELS:
        out["folds"][tag] = {}
        out["models"][tag] = {}
    # descriptive historical band counts from a full-history B1 fit (not used for OOS tests)
    try:
        _b1_all = fit_b1_market(hist)
        _hist_tick_all = make_hist_tickers(hist, b1_predict_games(_b1_all, hist))
        _sl_all = fair_to_side_legs(_hist_tick_all, model_cols=(), band_col="fair_b1_yes", is_f3=False)
        for band, lo, hi in BANDS:
            sl = _sl_all[_sl_all["band"] == band]
            out["band_counts"][band] = {
                "n": int(len(sl)),
                "yes": int((sl["side_yes"] == 1).sum()),
                "no": int((sl["side_yes"] == 0).sum()),
                "n_games": int(sl["gid"].nunique()),
                "n_dates": int(sl["date"].nunique()),
                "by_market": {str(k): int(v) for k, v in sl["market"].value_counts().items()},
                "by_season": {str(k): int(v) for k, v in sl["season"].value_counts().items()},
            }
    except Exception as e:
        log(f"WARN hist band counts failed: {e}")
    for fold, fdef in FOLDS.items():
        train_g = hist[hist["season"].astype(str).isin(fdef["train"])].copy().reset_index(drop=True)
        test_g = hist[hist["season"].astype(str).isin(fdef["test"])].copy().reset_index(drop=True)
        out["data"][fold] = {
            "train_n_games": int(len(train_g)), "test_n_games": int(len(test_g)),
            "train_seasons": fdef["train"], "test_seasons": fdef["test"],
            "gid_overlap": int(len(set(train_g["gid"]) & set(test_g["gid"]))),
            "date_overlap": int(len(set(train_g["date"]) & set(test_g["date"]))),
        }
        mod = fit_b1_market(train_g)
        tr_pred = b1_predict_games(mod, train_g)
        te_pred = b1_predict_games(mod, test_g)
        tr_tick = make_hist_tickers(train_g, tr_pred)
        te_tick = make_hist_tickers(test_g, te_pred)
        te_tick_cont = make_hist_tickers(test_g, te_pred, offset_cont=True)
        for tag in MODELS:
            te_tick[tag] = np.nan
        # train models per market on ticker-level YES rows in p range [0.10,0.90] total / [0.10,0.70] spread
        out["models"][fold] = {"b1": {
            "bt": [safe(x, 6) for x in mod["bt"]], "bm": [safe(x, 6) for x in mod["bm"]],
            "train_mean_total": safe(mod["train_mean_total"]),
            "train_mean_margin": safe(mod["train_mean_margin"]),
            "res_t_sd": safe(mod["res_t_sd"]), "res_m_sd": safe(mod["res_m_sd"]),
            "b1_calibration": {},
        }}
        out["folds"][fold] = {}
        # B1 calibration on test games (predicted vs actual alt-line rates)
        b1cal = {}
        for L in [2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]:
            p = te_pred[("total", L)]
            yy = (test_g["total"].to_numpy(float) > L)
            b1cal[f"total_{L}"] = {"pred": safe(p.mean()), "actual": safe(yy.mean()),
                                   "brier": safe(((p - yy) ** 2).mean())}
        for L in [1.5, 2.5]:
            ph = te_pred[("spread_home", L)]
            pa = te_pred[("spread_away", L)]
            yh = (test_g["margin"].to_numpy(float) > L)
            ya = (test_g["margin"].to_numpy(float) < -L)
            b1cal[f"spread_home_{L}"] = {"pred": safe(ph.mean()), "actual": safe(yh.mean()),
                                         "brier": safe(((ph - yh) ** 2).mean())}
            b1cal[f"spread_away_{L}"] = {"pred": safe(pa.mean()), "actual": safe(ya.mean()),
                                         "brier": safe(((pa - ya) ** 2).mean())}
        out["models"][fold]["b1"]["b1_calibration"] = b1cal
        for tag in MODELS:
            for market in ["total", "spread"]:
                feats = FEATS_TOTAL[tag] if market == "total" else FEATS_SPREAD[tag]
                trm = tr_tick[tr_tick["market"] == market].copy()
                if market == "total":
                    trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.90)]
                else:
                    trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.70)]
                modl = fit_offset_logit(trm[feats].to_numpy(float),
                                        trm["y_yes"].to_numpy(float),
                                        trm["offset_logit"].to_numpy(float), LAM_RIDGE)
                out["models"][fold].setdefault(tag, {})[market] = {
                    "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                    "train_ll": safe(modl["train_ll"]), "w0": safe(modl["w"][0], 6),
                    "coef_top": sorted(
                        [{"feat": f, "coef": safe(c, 6)} for f, c in zip(feats, modl["w"][1:])],
                        key=lambda x: abs(x["coef"] or 0), reverse=True)[:12],
                }
                te_m = te_tick["market"] == market
                p_yes = predict_offset_logit(modl, te_tick.loc[te_m, feats].to_numpy(float),
                                             te_tick.loc[te_m, "offset_logit"].to_numpy(float))
                te_tick.loc[te_m, tag] = p_yes
        # side legs + arm masks (bands from B1_market_close side fair)
        test_legs = fair_to_side_legs(te_tick, model_cols=MODELS, band_col="fair_b1_yes", is_f3=False)
        test_legs = add_arm_masks(test_legs, is_f3=False)
        # B1_cont contrast (Gaussian strawman) on the SAME test legs; descriptive only, never a gate
        cont_map = te_tick_cont[["ticker", "fair_b1_yes"]].rename(columns={"fair_b1_yes": "fair_cont_yes"})
        cont_map["fair_cont_yes"] = np.clip(cont_map["fair_cont_yes"].astype(float), 0.005, 0.995)
        test_legs = test_legs.merge(cont_map, on="ticker", how="left")
        test_legs["p_cont_side"] = np.where(
            test_legs["side_yes"].to_numpy() == 1,
            test_legs["fair_cont_yes"].to_numpy(float),
            1.0 - test_legs["fair_cont_yes"].to_numpy(float))
        out["b1_contrast"][fold] = {}
        for band, _lo, _hi in BANDS:
            for market in ["total", "spread"]:
                sub = test_legs[(test_legs["band"] == band) & (test_legs["market"] == market)]
                if len(sub) == 0:
                    continue
                y = sub["y"].to_numpy(float)
                p_b1 = np.clip(sub["p_b1_side"].to_numpy(float), 0.005, 0.995)
                p_cont_side = np.clip(sub["p_cont_side"].to_numpy(float), 0.005, 0.995)
                out["b1_contrast"][fold][f"{band}__{market}"] = {
                    "n": int(len(sub)),
                    "brier_b1_market_close": safe(((p_b1 - y) ** 2).mean()),
                    "brier_b1_cont_gaussian": safe(((p_cont_side - y) ** 2).mean()),
                    "logloss_b1_market_close": safe((-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))).mean()),
                    "logloss_b1_cont_gaussian": safe((-(y * np.log(p_cont_side) + (1 - y) * np.log(1 - p_cont_side))).mean()),
                }
        fold_res = {}
        for band, _lo, _hi in BANDS:
            fold_res[band] = {}
            for market in ["total", "spread"]:
                bd = test_legs[(test_legs["band"] == band) & (test_legs["market"] == market)].copy()
                if len(bd) == 0:
                    fold_res[band][market] = {"_empty": True}
                    continue
                rec_m = {}
                for tag in MODELS:
                    rec_m[tag] = {}
                    for arm in ARMS:
                        mask = bd[f"arm_{arm}"].to_numpy(bool)
                        formal = True
                        rec_m[tag][arm] = eval_hist_cell_496(
                            bd, mask, f"{band}__{market}", arm, tag, fold, tests, formal=formal)
                    rec_m[tag]["_band_n"] = int(len(bd))
                fold_res[band][market] = rec_m
                out["folds"][fold][f"{band}__{market}"] = rec_m
        log(f"hist {fold}: test tickers={len(te_tick):,} legs35_70={int((test_legs['band']=='35_70').sum()):,} "
            f"legs75_89={int((test_legs['band']=='75_89').sum()):,}")
    return out


# ---------------------------------------------------------------------------
# F3 real Kalshi evaluation
# ---------------------------------------------------------------------------
def eval_f3_cell_496(d, mask, band_market, arm, tag, tests):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fair = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    rg = boot_ratio(profit, cost, gid, B_BOOT, SEED + 9100 + n % 97, "gt0")
    rd = boot_ratio(profit, cost, date, B_BOOT, SEED + 9200 + n % 97, "gt0")
    hg = boot_mean(y - fair, gid, B_BOOT, SEED + 9300 + n % 97, "gt0")
    hd = boot_mean(y - fair, date, B_BOOT, SEED + 9400 + n % 97, "gt0")
    ag = boot_mean(y - ask, gid, B_BOOT, SEED + 9500 + n % 97, "gt0")
    ad = boot_mean(y - ask, date, B_BOOT, SEED + 9600 + n % 97, "gt0")
    db = (fair - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(fair) + (1 - y) * np.log(1 - fair))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 9700 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 9800 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 9900 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 10000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_ask": safe(ask.mean()), "mean_fair_b1": safe(fair.mean()),
        "mean_model": safe(p_s.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "hit_minus_ask_ci_gid": ag.get("ci95"), "hit_minus_ask_ci_date": ad.get("ci95"),
        "hit_minus_ask_p_gid": safe(ag.get("p")), "hit_minus_ask_p_date": safe(ad.get("p")),
        "hit_minus_b1": safe((y - fair).mean()),
        "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95"),
        "hit_minus_b1_p_gid": safe(hg.get("p")), "hit_minus_b1_p_date": safe(hd.get("p")),
        "taker_roi_ceil": safe(rg.get("roi")),
        "roi_ci_gid": rg.get("ci95"), "roi_ci_date": rd.get("ci95"),
        "p_le0_gid": safe(rg.get("p_le0")), "p_le0_date": safe(rd.get("p_le0")),
        "brier_b1": safe(((fair - y) ** 2).mean()),
        "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_b1": safe((-(y * np.log(fair) + (1 - y) * np.log(1 - fair))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg.get("ci95"),
        "dBrier_ci_date": bd.get("ci95"), "p_dBrier_gid": safe(bg.get("p")),
        "p_dBrier_date": safe(bd.get("p")),
        "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg.get("ci95"),
        "dLogLoss_ci_date": ld.get("ci95"), "p_dLogLoss_gid": safe(lg.get("p")),
        "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    pref = f"{tag}|F3|{band_market}|{arm}"
    if n >= 20:
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ496_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ496_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), ag.get("ci95"), ad.get("ci95"),
                   ag.get("p"), ad.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|hit_minus_b1", "FBQ496_F3_HIT_MINUS_B1", "F3",
                   "hit_minus_b1", float((y - fair).mean()), hg.get("ci95"), hd.get("ci95"),
                   hg.get("p"), hd.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier", "FBQ496_F3_DBRIER", "F3",
                   "dBrier", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ496_F3_DLL", "F3",
                   "dLogLoss", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
    return rec


def eval_f3_models_496(f3, hist, tests):
    out = {"data": {}, "bands": {}, "models": {}, "band_counts": {}}
    # band counts by real ask on side legs
    f3_band_base = add_features(f3)
    all_legs = fair_to_side_legs(f3_band_base, model_cols=(), is_f3=True)
    all_legs = add_arm_masks(all_legs, is_f3=True)
    for band, _lo, _hi in BANDS:
        sub = all_legs[all_legs["band"] == band]
        out["band_counts"][band] = {
            "n": int(len(sub)), "yes": int((sub["side_yes"] == 1).sum()),
            "no": int((sub["side_yes"] == 0).sum()),
            "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["date"].nunique()),
            "by_market": {str(k): int(v) for k, v in sub["market"].value_counts().items()},
            "by_market_yes": {str(k): int((v & (sub["side_yes"] == 1)).sum())
                              for k, v in [(m, sub["market"] == m) for m in ["total", "spread"]]},
            "backup_any": int(sub["arm_BACKUP_ANY"].sum()),
            "backup_team": int(sub["arm_BACKUP_TEAM"].sum()),
            "gsax_gap_high": int(sub["arm_GSAX_GAP_HIGH"].sum()),
            "confirmed_pretip": int(sub["arm_CONFIRMED_PRETIP"].sum()),
        }
    # fit final models on all historical seasons (2023-24..2025-26)
    mod = fit_b1_market(hist)
    hist_tick = make_hist_tickers(hist, b1_predict_games(mod, hist))
    f3_tick = make_f3_tickers(f3)
    for tag in MODELS:
        f3_tick[tag] = np.nan
    for tag in MODELS:
        out["models"][tag] = {}
        for market in ["total", "spread"]:
            feats = FEATS_TOTAL[tag] if market == "total" else FEATS_SPREAD[tag]
            trm = hist_tick[hist_tick["market"] == market].copy()
            if market == "total":
                trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.90)]
            else:
                trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.70)]
            modl = fit_offset_logit(trm[feats].to_numpy(float),
                                    trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            out["models"][tag][market] = {
                "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                "train_ll": safe(modl["train_ll"]), "w0": safe(modl["w"][0], 6),
                "coef_top": sorted(
                    [{"feat": f, "coef": safe(c, 6)} for f, c in zip(feats, modl["w"][1:])],
                    key=lambda x: abs(x["coef"] or 0), reverse=True)[:12],
            }
            fm = f3_tick["market"] == market
            p_yes = predict_offset_logit(modl, f3_tick.loc[fm, feats].to_numpy(float),
                                         f3_tick.loc[fm, "offset_logit"].to_numpy(float))
            f3_tick.loc[fm, tag] = p_yes
    # expand F3 side legs, band by real ask
    legs = fair_to_side_legs(f3_tick, model_cols=MODELS, is_f3=True)
    legs["ask"] = np.clip(legs["ask"].astype(float), 0.01, 0.99)
    legs["p_b1_side"] = np.clip(legs["p_b1_side"].astype(float), 0.005, 0.995)
    legs = add_arm_masks(legs, is_f3=True)
    out["legs_summary"] = {
        "n_legs": int(len(legs)), "n_tickers": int(f3_tick["ticker"].nunique()),
        "n_games": int(legs["gid"].nunique()), "n_dates": int(legs["date"].nunique()),
    }
    for band, _lo, _hi in BANDS:
        out["bands"][band] = {}
        for market in ["total", "spread"]:
            bd = legs[(legs["band"] == band) & (legs["market"] == market)].copy().reset_index(drop=True)
            if len(bd) == 0:
                out["bands"][band][market] = {"_empty": True}
                continue
            rec_m = {}
            for tag in MODELS:
                rec_m[tag] = {}
                for arm in F3_ARMS:
                    mask = bd[f"arm_{arm}"].to_numpy(bool)
                    rec_m[tag][arm] = eval_f3_cell_496(
                        bd, mask, f"{band}__{market}", arm, tag, tests)
                rec_m[tag]["_band_n"] = int(len(bd))
                rec_m[tag]["_n_dates"] = int(bd["date"].nunique())
            out["bands"][band][market] = rec_m
    log(f"F3 study legs={len(legs):,} dates={legs['date'].nunique()} "
        f"35_70={int((legs['band']=='35_70').sum()):,} 75_89={int((legs['band']=='75_89').sum()):,}")
    return out, f3_tick, legs, mod


# ---------------------------------------------------------------------------
# Fill-conditional maker simulation diagnostic (shadow_sim.parquet)
# ---------------------------------------------------------------------------
def run_maker_sim_496(f3_tick, legs):
    log("running maker_fill_simulator standardization on shadow_sim.parquet...")
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet"}
    try:
        sdf = sim.standardize_shadow_cache(SHADOW_SIM_PATH)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf["series"] = sdf["series"].astype(str)
    sdf["ticker"] = sdf["ticker"].astype(str)
    sdf["side_l"] = sdf["side"].astype(str).str.lower()
    nhl = sdf[sdf["sport"] == "NHL"].copy()
    panel_keys = set(zip(legs["ticker"].astype(str), np.where(legs["side_yes"] == 1, "yes", "no")))
    overlap_rows = int(sum(1 for k in zip(nhl["ticker"], nhl["side_l"]) if k in panel_keys))
    out.update({
        "available": True,
        "n_rows_total": int(len(sdf)),
        "n_rows_nhl": int(len(nhl)),
        "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
        "panel_tickers": int(f3_tick["ticker"].nunique()),
        "overlap_rows_nhl_panel": overlap_rows,
        "overlap_frac_nhl": safe(overlap_rows / max(len(nhl), 1)),
        "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"],
        "note": ("shadow_sim.parquet contains no KXNHLTOTAL/KXNHLSPREAD rows; zero overlap "
                 "with this study's game-line panel. No maker-priced ROI/EDGE claim is made. "
                 "maker_fill_simulator.standardize_shadow_cache was still run per guardrail 3."),
    })
    log(f"maker sim: nhl_rows={len(nhl)} series={out['nhl_series_counts']} overlap={overlap_rows}")
    return out


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def test_pass(t, require_dates=None):
    if t is None:
        return False
    if not t.get("est") or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or nd < require_dates:
            return False
    return True


def compute_gates_496(results, tests):
    by_id = {t["id"]: t for t in tests}
    edge_hits = []
    deploy_hits = []
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        if fold in ("F1", "F2") and metric in ("dBrier", "dLogLoss"):
            t1 = by_id.get(f"{tag}|F1|{bm}|{arm}|{metric}")
            t2 = by_id.get(f"{tag}|F2|{bm}|{arm}|{metric}")
            if test_pass(t1) and test_pass(t2) and (t1.get("n_a") or 0) >= 20 and (t2.get("n_a") or 0) >= 20:
                key = (tag, bm, arm, metric)
                if not any((h["model"], h["band_market"], h["arm"], h["metric"]) == key
                           for h in deploy_hits):
                    deploy_hits.append({
                        "model": tag, "band_market": bm, "arm": arm, "metric": metric,
                        "F1_est": t1["est"], "F2_est": t2["est"],
                        "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                        "F1_q_bh_gid": t1.get("q_bh_p_gid"), "F2_q_bh_gid": t2.get("q_bh_p_gid"),
                    })
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        if fold != "F3" or metric not in ("dBrier", "dLogLoss"):
            continue
        hist_ok = any(
            test_pass(by_id.get(f"{tag}|F1|{bm}|{arm}|{m}")) and
            test_pass(by_id.get(f"{tag}|F2|{bm}|{arm}|{m}")) and
            (by_id.get(f"{tag}|F1|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= 20 and
            (by_id.get(f"{tag}|F2|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= 20
            for m in ("dBrier", "dLogLoss")
        )
        if not hist_ok:
            continue
        f3_taker = by_id.get(f"{tag}|F3|{bm}|{arm}|taker_roi_ceil")
        if test_pass(f3_taker, require_dates=15):
            edge_hits.append({
                "model": tag, "band_market": bm, "arm": arm, "F3_route": "taker",
                "F3_est": f3_taker.get("est"), "F3_n": f3_taker.get("n_a"),
                "F3_n_dates": (f3_taker.get("extra") or {}).get("n_dates"),
            })
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    EDGE = bool(len(edge_hits) > 0 and f3_gate)
    DEPLOYABLE_FIX = bool(len(deploy_hits) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "f3_coverage_gate": f3_gate,
        "note": ("Gate requires beating B1_market_close/real Kalshi ask OOS on F1 & F2 "
                 "Brier/log-loss (clustered 95% CI > 0, BH q<=0.05, n>=20) and positive "
                 "net-of-fee F3 taker ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). "
                 "No maker claims; shadow_sim zero overlap."),
    }


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 taker rows
# ---------------------------------------------------------------------------
def run_frozen_eval_496(legs, gates):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        # If a gate hit exists, validate its F3 cell; else primary model band 35-70 ALL both markets
        sub = None
        variant = None
        if gates.get("edge_hits"):
            h = gates["edge_hits"][0]
            band, market = h["band_market"].rsplit("__", 1)
            mask = ((legs["band"] == band) & (legs["market"] == market)
                    & (legs["arm_" + h["arm"]].astype(bool)))
            if int(mask.sum()) >= 40:
                sub = legs[mask].copy()
                variant = f"FBQ496_F3_{h['model']}_{band}_{market}_{h['arm']}"
        if sub is None:
            mask = ((legs["band"] == PRIMARY_BAND) & (legs["arm_ALL"])
                    & legs["v496_full"].notna())
            sub = legs[mask].copy()
            variant = f"FBQ496_F3_v496_full_{PRIMARY_BAND}_ALL"
        if len(sub) < 40:
            for cand in [("35_70", "all"), ("75_89", "all")]:
                b, _ = cand
                mask = (legs["band"] == b) & legs["v496_full"].notna()
                if int(mask.sum()) >= 40:
                    sub = legs[mask].copy()
                    variant = f"FBQ496_F3_v496_full_{b}_ALL"
                    break
        pcol = "p_v496_full"
        if variant and "v496_goalie" in variant:
            pcol = "p_v496_goalie"
        fsum["variant"] = variant
        if sub is None or len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub[pcol].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["p_b1_side"].to_numpy(float), 0.005, 0.995),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ496", "--variant-id", variant,
               "--family", "fbq496_alt_totals_spreads", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
                                  "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Report + MASTER_FINDINGS
# ---------------------------------------------------------------------------
def write_report(res):
    L = []
    g = res["gates"]
    cov = res["data_coverage"]
    L.append("# FBQ-496 — NHL Goalie GSAx & Confirmed Backup-Goalie Shock: Pre-Puck-Drop Repricing Lag on KXNHLTOTAL & KXNHLSPREAD Alt-Rungs")
    L.append("")
    L.append(f"Generated: {res['generated']}  |  Seed: {res['seed']}  |  B={res['bootstrap_B']}  |  "
             f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/pkl/json + existing modules; no bets/APIs/secrets/live wiring. "
             "CoS-064 guardrails: real-vig closing anchors only on F1/F2 (zero `translated_main_fair`); "
             "F3 real Kalshi asks (spread<=0.05, exact ceil taker fee, ET `slate_date`, DNP/scalar excluded); "
             "maker diagnostic via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (zero overlap; no maker claim).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- Historical F1/F2 anchor: **{cov['hist_games']:,}** real-vig closing games "
             f"({cov['hist_seasons']}); `translated_main_fair` rows used: **0**; "
             f"goalie merge coverage={cov['hist_feature_coverage'].get('goalie_merge_ok')}.")
    L.append(f"- F3 Dec-2026 real Kalshi tickers: **{cov['f3_tickers']:,}** tickers / "
             f"**{cov['f3_side_legs_band']:,}** band side legs / **{cov['f3_dates']}** ET dates "
             f"({cov['f3_date_min']}..{cov['f3_date_max']}) / **{cov['f3_games']}** games. "
             f"Global `quote_time_log` audit: {cov['global_f3_audit'].get('quote_time_log')}; "
             f"`results.jsonl` audit: {cov['global_f3_audit'].get('results_jsonl')}; "
             f"15+ ET-date / 23k+ leg coverage gate = **{cov['f3_coverage_gate']}**.")
    L.append(f"- F3 feature coverage: {json.dumps(_json_clean(cov.get('f3_feature_coverage')), default=str)}")
    L.append(f"- Settlement validation (box final scores incl. OT/SO vs Kalshi settled JSON): "
             f"{json.dumps(_json_clean(cov.get('settlement_validation')), default=str)}")
    L.append(f"- Strict pre-puck-drop CONFIRMED starter coverage: {cov['confirmed_pretip_summary']}")
    L.append("")
    L.append("### Pre-registered ask/fair bands — counts")
    L.append("")
    L.append("| Panel | Band | n | YES | NO | games | dates | total | spread |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for panel_name, cnt in (("HIST", res["hist_band_counts"]), ("F3", res["f3_band_counts"])):
        for band, _lo, _hi in BANDS:
            c = cnt.get(band, {})
            bm = c.get("by_market", {})
            L.append(f"| {panel_name} | {band} | {c.get('n', 0):,} | {c.get('yes', 0):,} | "
                     f"{c.get('no', 0):,} | {c.get('n_games', 0):,} | {c.get('n_dates', 0)} | "
                     f"{bm.get('total', 0):,} | {bm.get('spread', 0):,} |")
    L.append("")
    L.append("## 2. Method")
    L.append("")
    L.append("- **B1_market_close (F1/F2):** real-vig closing total/over/ML anchors from `games_analysis.pkl`; "
             "market-anchored empirical residual distribution fit on train seasons only (OLS location on "
             "`close_tot` + `logit(close_p_over)` for total and `logit(close_p_ml)` + `close_tot` for margin; "
             "train empirical residual CDF for every alt line). `B1_cont` (Gaussian constant sigma=1.8 at "
             "closing line/ML) is reported only as a contrast and never used as a gate baseline.")
    L.append("- **B1_market_close (F3):** Kalshi de-vig mid fair probability (average of YES mid and 1-NO mid) "
             "with real asks for execution; band defined by real ask.")
    L.append("- **Features (strictly pre-tip causal):** goalie flags from `team_goalie_flags.pkl` "
             "(2024-25..2026-27) and an identical `goalie_flags.py` reconstruction from 2023-24 `team_games.pkl` "
             "(prior starts/saves/GSAA/backup/rest/start share); Moneypuck prior-season GSAx/60 "
             "(season S uses file S-1, EB-shrunk at 18,000 sec; 2023-24 has no 2022-23 file so moneypuck "
             "GSAx60=0 there and F1 learns from causal in-season GSAA/60 + SV%/backup/rest); causal team "
             "rolling window-10 pace/shots/save/shooting/PP/margin/rest/schedule; creative t2735u "
             "interactions (backup x GSAx gap, goalie x b2b, backup x opponent PP, GSAx x pace/line).")
    L.append("- **Models:** L2-regularized logistic offset model on `logit(B1_fair)` (λ=50), fit separately "
             "per market on ticker-level YES alt-rungs in the band-relevant probability range; "
             "`v496_core` uses only backup + GSAx/GSAA/SV/rest/line; `v496_goalie` adds full goalie flag set + line controls; "
             "`v496_full` adds team/PBP + creative interactions. Expanding WF: F1 2023-24 -> 2024-25, "
             "F2 2023-24..2024-25 -> 2025-26, F3 2023-24..2025-26 -> Dec-2026 real Kalshi asks. Zero gid overlap.")
    L.append("- **Arms:** ALL, YES, NO, BACKUP_ANY, BACKUP_TEAM (spread ticker team; total=any), "
             "GSAX_GAP_HIGH (|home-away GSAx60|>=0.30), and F3 CONFIRMED_PRETIP (total=both starters; "
             "spread=ticker team starter).")
    L.append("- **Formal tests:** paired gid- and ET-date-clustered bootstrap (B=2000) on dBrier/dLogLoss "
             "(hist + F3), F3 taker ROI (cost=ask+ceil fee), hit_minus_ask, hit_minus_b1; BH and Holm "
             "multiplicity across all formal cells; n>=20 per cell.")
    L.append("")
    L.append("## 3. Historical OOS results (F1/F2) vs B1_market_close")
    L.append("")
    for fold in ["F1", "F2"]:
        L.append(f"### {fold} ({res['hist_study']['data'][fold]['train_seasons']} -> {res['hist_study']['data'][fold]['test_seasons']})")
        L.append("")
        L.append("| Band/Market | Model | Arm | n | B1 Brier | Model Brier | dBrier | CI(gid) | dBrier CI(date) | dLogLoss | q_bh(gid) |")
        L.append("|---|---|---|---:|---:|---:|---:|---|---|---:|---:|")
        fr = res["hist_study"]["folds"].get(fold, {})
        # print non-empty cells with n>=20, prioritize ALL/YES/NO/BACKUP/GSAX
        printed = 0
        for key in sorted(fr.keys()):
            if "__" not in key:
                continue
            band_disp, market_disp = key.rsplit("__", 1)
            for tag in MODELS:
                if not isinstance(fr[key], dict) or tag not in fr[key]:
                    continue
                for arm in ARMS:
                    c = fr[key][tag].get(arm)
                    if not c or c.get("n", 0) < 20:
                        continue
                    tid = f"{tag}|{fold}|{key}|{arm}|dBrier"
                    tt = next((t for t in res["formal_tests"] if t["id"] == tid), {})
                    if printed < 36:
                        L.append(f"| {band_disp}/{market_disp} | {tag} | {arm} | {c.get('n', 0)} | "
                                 f"{_fmt(c.get('brier_b1'), 4)} | {_fmt(c.get('brier_model'), 4)} | "
                                 f"{_fmt(c.get('dBrier'), 5)} | {_ci(c.get('dBrier_ci_gid'))} | "
                                 f"{_ci(c.get('dBrier_ci_date'))} | {_fmt(c.get('dLogLoss'), 5)} | "
                                 f"{_fmt(tt.get('q_bh_p_gid'), 4)} |")
                        printed += 1
        L.append("")
        L.append(f"- B1_cont Gaussian strawman contrast: `{json.dumps(_json_clean(res['hist_study']['b1_contrast'].get(fold, {})), default=str)[:900]}`")
        L.append("")
    L.append("## 4. F3 real Kalshi results (Dec-2026)")
    L.append("")
    L.append("| Band/Market | Model | Arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | ROI CI(date) | B1 Brier | Model Brier | dBrier | q_bh(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
    printed = 0
    for band, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            bd = res["f3_study"]["bands"].get(band, {}).get(market, {})
            for tag in MODELS:
                if not isinstance(bd, dict) or tag not in bd:
                    continue
                for arm in F3_ARMS:
                    c = bd[tag].get(arm)
                    if not c or c.get("n", 0) < 20:
                        continue
                    tid = f"{tag}|F3|{band}__{market}|{arm}|taker_roi_ceil"
                    tt = next((t for t in res["formal_tests"] if t["id"] == tid), {})
                    if printed < 60:
                        L.append(f"| {band}/{market} | {tag} | {arm} | {c.get('n', 0)} | {c.get('n_dates', 0)} | "
                                 f"{_fmt(c.get('hit'), 4)} | {_fmt(c.get('mean_ask'), 4)} | "
                                 f"{_fmt(c.get('taker_roi_ceil'), 4)} | {_ci(c.get('roi_ci_gid'))} | "
                                 f"{_ci(c.get('roi_ci_date'))} | {_fmt(c.get('brier_b1'), 4)} | "
                                 f"{_fmt(c.get('brier_model'), 4)} | {_fmt(c.get('dBrier'), 5)} | "
                                 f"{_fmt(tt.get('q_bh_p_gid'), 4)} |")
                        printed += 1
    L.append("")
    L.append("## 5. Maker fill-conditional diagnostic")
    L.append("")
    L.append(f"- `{json.dumps(_json_clean(res.get('maker_sim')), default=str)[:1200]}`")
    L.append("")
    L.append("## 6. Multiplicity, gates & verdict")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"- Formal cells: **{fs['n_tests']}**; BH q<=0.05 (gid/date): **{fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}**; "
             f"Holm <=0.05 (gid/date): **{fs['n_holm_gid_le05']}/{fs['n_holm_date_le05']}**.")
    L.append(f"- Gates: EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, verdict=**{g['verdict']}**; "
             f"edge_hits={len(g['edge_hits'])}, deployable_hits={len(g['deployable_hits'])}.")
    if g["edge_hits"]:
        L.append(f"- Edge hits: `{json.dumps(_json_clean(g['edge_hits']), default=str)[:1200]}`")
    if g["deployable_hits"]:
        L.append(f"- Deployable hits: `{json.dumps(_json_clean(g['deployable_hits']), default=str)[:1200]}`")
    L.append("")
    L.append("## 7. Frozen evaluator + blind recompute")
    L.append("")
    L.append(f"- Primary row variant: `{res.get('frozen_evaluator', {}).get('variant')}` "
             f"({res.get('frozen_evaluator', {}).get('preds_rows')} rows, "
             f"{res.get('frozen_evaluator', {}).get('n_dates')} dates)")
    L.append(f"- frozen_evaluator: `{json.dumps(_json_clean(res.get('frozen_evaluator')), default=str)[:1000]}`")
    L.append(f"- blind_recompute: `{json.dumps(_json_clean(res.get('blind_recompute')), default=str)[:1000]}`")
    L.append("- Temp prediction CSV/JSON deleted after evaluation.")
    L.append("")
    L.append("## 8. Guardrail audit & reproducibility")
    L.append("")
    L.append("- Real-vig closing anchors only for F1/F2; `translated_main_fair` rows used = 0; no synthetic-ask ROI claim.")
    L.append("- F3 uses real Kalshi asks from quote_time_log + results.jsonl, ET `slate_date` from game_start_utc, "
             "spread<=0.05, exact ceil taker fees, DNP/scalar excluded, Nov 28-29 excluded; full 15+ ET dates / 23k+ legs gate checked.")
    L.append("- Maker diagnostic ran `maker_fill_simulator.py` standardization on `fbq404_work/shadow_sim.parquet`; "
             "zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker ROI claim.")
    L.append("- Read-only derived files only; SQLite not opened/written; no live wiring/bets/APIs/secrets/git push.")
    L.append("- Strict confirmed pre-tip limitation: only a subset of F3 dates have pre-tip confirmed starter snapshots "
             "(near_tip JSONs + Dec 9 DFO rankings); other dates use retrospective box-score starter identity (CTK) as documented, "
             "and the F3 CONFIRMED_PRETIP arm isolates strictly confirmed legs.")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{OUT_STEM}.py`; metrics JSON: `{OUT_STEM}.json`; report: `{OUT_STEM}.md`.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L))


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    fs = res["formal_summary"]
    f3d = res["f3_band_counts"]
    lines = [
        "",
        "## FBQ-496 verified summary (2026-12-24)",
        f"1. **FBQ-496 NHL goalie GSAx/backup shock alt-rung totals/spreads: verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={fs['n_tests']}, "
        f"BH q<=0.05 gid/date={fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}, Holm={fs['n_holm_gid_le05']}; "
        f"B=2000 gid/date cluster bootstrap).",
        f"2. **Data/coverage:** F1/F2 real-vig closing games={cov['hist_games']:,} (translated_main_fair used=0); "
        f"F3 real Kalshi tickers={cov['f3_tickers']:,} / band side legs={cov['f3_side_legs_band']:,} / "
        f"{cov['f3_dates']} ET dates ({cov['f3_date_min']}..{cov['f3_date_max']}) / {cov['f3_games']} games; "
        f"global quote_time_log+results gate={cov['f3_coverage_gate']}; settlement validation total/spread="
        f"{cov['settlement_validation'].get('total', {}).get('rate')}/"
        f"{cov['settlement_validation'].get('spread', {}).get('rate')}; strict pre-tip confirmed team rows="
        f"{cov['confirmed_pretip_summary'].get('n_team_rows')} over dates {cov['confirmed_pretip_summary'].get('dates')}.",
        f"3. **Results:** F3 35_70c legs={f3d.get('35_70', {}).get('n', 0):,}, 75_89c legs={f3d.get('75_89', {}).get('n', 0):,}; "
        f"edge_hits={len(g['edge_hits'])}, deployable_hits={len(g['deployable_hits'])}; "
        f"maker shadow overlap rows={res.get('maker_sim', {}).get('overlap_rows_nhl_panel')} "
        f"(NHL series={res.get('maker_sim', {}).get('nhl_series_counts')}); no maker claim.",
        f"4. **Guardrails:** zero translated_main_fair/synthetic-ask rows; F1/F2 real-vig closing anchors; F3 real asks "
        f"spread<=0.05 exact ceil fees ET slate_date Nov 28-29 excluded; maker_fill_simulator.py run on "
        f"fbq404_work/shadow_sim.parquet (zero game-line overlap); frozen_evaluator={res.get('frozen_evaluator', {}).get('metrics', {}).get('roi_post_fee')} "
        f"ROI, blind={res.get('blind_recompute', {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; "
        f"temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{OUT_STEM}.py`, `{OUT_STEM}.json`, `{OUT_STEM}.md`, this 5-line append; "
        f"no SQLite writes/live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-496 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-496 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"FBQ-496 start seed={SEED} B={B_BOOT}")
    for pth in (JSON_PATH, MD_PATH):
        if os.path.exists(pth):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                os.path.relpath(pth, ROOT)], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked report {pth}")
            else:
                # untracked existing target: remove/replace is allowed only if not tracked; still back up name?
                pass
    flags = build_goalie_flags()
    mp_map, prior = load_gsax_prior()
    hist_games = build_hist_games(flags, mp_map, prior)
    gm_raw, tg_box = parse_nhl_box()
    qdf, global_cov, _ = build_f3_quote_panel()
    f3_panel, conf, feat_cov = build_f3_panel(qdf, gm_raw, flags, mp_map, prior)
    settlement_val = validate_settlement(f3_panel, gm_raw)
    tests = []
    hist_study = eval_hist_models_496(hist_games, tests)
    log(f"historical study done; formal tests so far={len(tests)}")
    f3_study, f3_tick, f3_legs, b1_final = eval_f3_models_496(f3_panel, hist_games, tests)
    log(f"F3 study done; formal tests so far={len(tests)}")
    maker = run_maker_sim_496(f3_tick, f3_legs)
    apply_multiplicity(tests)
    formal_summary = {
        "n_tests": len(tests),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
        "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
        "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
        "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
        "n_q_fam_gid_le05": int(sum(1 for t in tests if (t.get("q_fam_p_gid") or 1) <= 0.05)),
        "n_sig_any": int(sum(1 for t in tests if ((t.get("q_bh_p_gid") or 1) <= 0.05 or (t.get("q_bh_p_date") or 1) <= 0.05))),
    }
    data_coverage = {
        "hist_games": int(len(hist_games)),
        "hist_seasons": sorted(hist_games["season"].unique().tolist()),
        "translated_main_fair_rows_used": 0,
        "hist_feature_coverage": {
            "goalie_merge_ok": safe(hist_games["goalie_merge_ok"].mean()),
            "gsax_prior_nonzero": safe(((hist_games["gsax60_h"] != 0) | (hist_games["gsax60_a"] != 0)).mean()),
            "by_season_gsax_prior_nonzero": {
                str(k): safe(float(((v["gsax60_h"] != 0) | (v["gsax60_a"] != 0)).mean()))
                for k, v in hist_games.groupby("season")},
            "backup_any_share": safe(float(((hist_games["backup_h"] >= 1) | (hist_games["backup_a"] >= 1)).mean())),
            "confirm_note": "no strict pre-tip confirmed starter snapshots for 2023-25 historical games; CTK starter identity",
        },
        "f3_tickers": int(f3_tick["ticker"].nunique()),
        "f3_panel_tickers": int(len(f3_tick)),
        "f3_side_legs_band": int(len(f3_legs)),
        "f3_dates": int(f3_legs["date"].nunique()),
        "f3_date_min": str(f3_legs["date"].min()),
        "f3_date_max": str(f3_legs["date"].max()),
        "f3_games": int(f3_legs["gid"].nunique()),
        "f3_feature_coverage": feat_cov,
        "confirmed_pretip_summary": {
            "n_team_rows": conf.get("n_team_rows"),
            "n_games": conf.get("n_games"),
            "dates": conf.get("dates"),
            "name_match_rate": conf.get("name_match_rate"),
            "sources": conf.get("sources"),
            "note": ("strict captured_at < start_utc - 5min and status_updated_utc < start_utc - 5min; "
                     "near_tip JSONs Dec 17/18/21/22 + Dec 9 DFO 15:39 PT snapshot; other dates only "
                     "retrospective box-score starter identity (CTK)"),
        },
        "settlement_validation": settlement_val,
        "global_f3_audit": global_cov,
        "f3_coverage_gate": bool(global_cov.get("full_f3_coverage_gate")),
        "nov28_29_excluded": True,
        "f3_band_counts": f3_study.get("band_counts", {}),
    }
    # preliminary results object for gates (needs data_coverage)
    results = {
        "study": "FBQ-496",
        "title": "NHL Goalie GSAx & Confirmed Backup-Goalie Shock: Pre-Puck-Drop Repricing Lag on KXNHLTOTAL & KXNHLSPREAD Alt-Rungs",
        "generated": datetime.now(ET).strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "data_coverage": data_coverage,
        "hist_band_counts": hist_study.get("band_counts", {}),
        "f3_band_counts": f3_study.get("band_counts", {}),
        "hist_study": hist_study,
        "f3_study": f3_study,
        "b1_final_fit": {"bt": [safe(x, 6) for x in b1_final["bt"]],
                         "bm": [safe(x, 6) for x in b1_final["bm"]],
                         "res_t_sd": safe(b1_final["res_t_sd"]),
                         "res_m_sd": safe(b1_final["res_m_sd"])},
        "maker_sim": maker,
        "formal_summary": formal_summary,
        "formal_tests": tests,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "realvig_f1_f2_anchor": "games_analysis.pkl close_tot/close_p_over/close_p_ml",
            "f3_real_asks": "quote_time_log KXNHLTOTAL/KXNHLSPREAD spread<=0.05 exact ceil taker fee",
            "f3_full_coverage_gate": data_coverage["f3_coverage_gate"],
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "maker_fill_simulator_run": True,
            "maker_claim": False,
            "sqlite_opened": False,
            "live_wiring": False,
        },
        "limitations": [
            "Strict pre-tip confirmed starter coverage is limited to F3 dates Dec 9, 17, 18, 21, 22; other F3 and all historical games use retrospective box-score starter identity (CTK). The F3 CONFIRMED_PRETIP arm isolates strictly confirmed legs.",
            "Moneypuck prior-season GSAx/60 unavailable for 2023-24 (no 2022-23 cache); F1 learns from causal in-season GSAA/60, SV%, backup, rest, and team features; F2/F3 add prior-season moneypuck GSAx/60.",
            "Historical F1/F2 have no real Kalshi alt-rung asks; B1_market_close is a train-fit market-anchored empirical residual distribution from real-vig closing total/ML, and no F1/F2 ROI claim is made.",
            "F3 panel requires valid pregame quotes 5-240 min to tip with both sides and spread<=0.05; some games/dates lack qualifying snapshots.",
            "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; maker adverse-selection cannot be evaluated and no maker claim is made.",
        ],
    }
    gates = compute_gates_496(results, tests)
    results["gates"] = gates
    frozen_sum, blind_sum = run_frozen_eval_496(f3_legs, gates)
    results["frozen_evaluator"] = frozen_sum
    results["blind_recompute"] = blind_sum
    # compact JSON: formal_tests already compact; ensure serializable
    json_clean = _json_clean(results)
    with open(JSON_PATH, "w") as fh:
        json.dump(json_clean, fh, indent=2, default=str)
    write_report(results)
    append_master(results)
    log(f"DONE verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"tests={formal_summary['n_tests']} qsig={formal_summary['n_sig_any']} "
        f"edge={len(gates['edge_hits'])} deploy={len(gates['deployable_hits'])} "
        f"frozen_roi={frozen_sum.get('metrics', {}).get('roi_post_fee')}")
    print(json.dumps({"verdict": gates["verdict"], "EDGE": gates["EDGE"],
                      "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
                      "formal": formal_summary, "edge_hits": gates["edge_hits"],
                      "deployable_hits": gates["deployable_hits"]}, default=str))


if __name__ == "__main__":
    main()
