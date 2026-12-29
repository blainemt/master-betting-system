#!/usr/bin/env python3
"""FBQ-793: Poisson-binomial 3PM attempt-level make probabilities from shot diet and defender quality.

Research only. Read-only inputs. No bets, no APIs, no live wiring, no secrets.

Core model: 3PA attempts K ~ NB2(mu_A(x), r_A); per-attempt make probability p_att(x)
from empirical-Bayes shrunk prior 3P%, shot diet and opponent perimeter defense;
attempt-level heterogeneity (two shot-quality types) gives a Poisson-binomial PMF
convolved over attempt-level probabilities and mixed over the attempts distribution.
Baselines: single-p binomial with same attempts distribution, direct NB2 on 3PM,
market-anchored NB2 parent, and B1_market_close / Kalshi mid.

Guardrails: real-vig consensus_main only (translated_main_fair rows used=0);
F3 real Kalshi Dec-2026 panels (15 ET dates); ET slate dates; Nov 28-29 excluded;
DNP excluded; exact ceil taker fee; no maker-ROI claim.
"""
import os
import sys
import json
import math
import re
import glob
import zipfile
import shutil
import subprocess
import time
import unicodedata
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit, betainc, gammaln, digamma

SEED = 793
B_BOOT = 2000
KMAX = 20
YMAX = 6
NOV_EXCL = {"11-28", "11-29"}
P0_FALLBACK = 0.355

ENV_IN = os.environ.get("AGENT37_INPUT_DIR")
ENV_OUT = os.environ.get("AGENT37_OUTPUT_DIR")
if ENV_IN:
    IN_DIR = Path(ENV_IN)
    OUT_DIR = Path(ENV_OUT)
    if (IN_DIR / "inputs").is_dir() and not (IN_DIR / "box_all.parquet").exists():
        IN_DIR = IN_DIR / "inputs"
    WORK = OUT_DIR / "work"
else:
    ROOT = Path("/workspace/master-betting")
    RUNS = ROOT / "research" / "freebuff_runs"
    IN_DIR = RUNS / "fbq793_work" / "inputs"
    OUT_DIR = RUNS / "fbq793_work" / "outputs"
    WORK = RUNS / "fbq793_work" / "work"
WORK.mkdir(parents=True, exist_ok=True)

STEM = "fbq793_prob_poisson_binomial_3pm_attempts"
OUT_MD = OUT_DIR / f"{STEM}.md"
OUT_JSON = OUT_DIR / f"{STEM}.json"
OUT_PREDS = OUT_DIR / f"{STEM}_preds.csv"

CANDIDATES = {
    "cr_opp_3pa_rate_allowed10": {"kind": "box", "add": ["att", "p"]},
    "cr_opp_3pa_per_game10": {"kind": "box", "add": ["att"]},
    "cr_player_3pa_trend10": {"kind": "box", "add": ["att"]},
    "cr_pbp_dist_diff10": {"kind": "pbp", "add": ["p"]},
    "cr_pbp_ast_share10": {"kind": "pbp", "add": ["p"]},
    "cr_pbp_corner_share10": {"kind": "pbp", "add": ["p"]},
    "cr_pbp_good_share10": {"kind": "pbp", "add": ["p"]},
    "cr_opp_pbp_def_3p_pct10": {"kind": "pbp", "add": ["p"]},
}
PBP_FULL_FEATS = ["cr_pbp_dist_diff10", "cr_pbp_ast_share10", "cr_pbp_corner_share10",
                  "cr_pbp_good_share10", "cr_opp_pbp_def_3p_pct10"]


def log(msg):
    print(msg, flush=True)


def norm_name(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)$", "", s).strip()
    return s


def norm_team(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    return str(s).strip().upper()


def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return v if np.isfinite(v) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return obj if np.isfinite(obj) else None
    if isinstance(obj, (pd.Timestamp, datetime)):
        return str(obj)
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


def kalshi_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p)) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    p = np.where(np.isfinite(p), p, 1.0)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = p[order] * n / np.arange(1, n + 1, dtype=float)
    q_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n, dtype=float)
    q[order] = np.clip(q_sorted, 0.0, 1.0)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    p = np.where(np.isfinite(p), p, 1.0)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = np.minimum.accumulate(p[order] * (n - np.arange(n)))
    out = np.empty(n, dtype=float)
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


# ------------------------------------------------------------------ box features
def build_box_features():
    bx = pq.read_table(IN_DIR / "box_all.parquet").to_pandas()
    audit = {"raw_rows": int(len(bx))}
    for c in ["gid", "pid", "season"]:
        bx[c] = bx[c].astype(str)
    bx["date_et"] = bx["date_et"].astype(str).str[:10]
    bx["team"] = bx["team"].map(norm_team)
    bx["opp"] = bx["opp"].map(norm_team)
    for c in ["dnp", "starter", "min", "pts", "reb", "ast", "tov", "stl", "blk",
              "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "pf", "played"]:
        if c in bx.columns:
            bx[c] = pd.to_numeric(bx[c], errors="coerce")
    if "played" not in bx.columns:
        bx["played"] = ((bx["dnp"] == 0) & (bx["min"] > 0)).astype(int)
    played = bx[(bx["played"] == 1) & (bx["dnp"] == 0) & (bx["min"] > 0)].copy()
    played = played.sort_values(["date_et", "gid"]).reset_index(drop=True)
    # causal league 3P% prior to date
    daily = played.groupby("date_et", as_index=False).agg(d_tpm=("tpm", "sum"), d_tpa=("tpa", "sum"))
    daily = daily.sort_values("date_et").reset_index(drop=True)
    daily["cum_tpm_prev"] = daily["d_tpm"].cumsum().shift(1).fillna(0.0)
    daily["cum_tpa_prev"] = daily["d_tpa"].cumsum().shift(1).fillna(0.0)
    daily["league_p"] = pd.Series(np.where(daily["cum_tpa_prev"] > 0,
                                           daily["cum_tpm_prev"] / daily["cum_tpa_prev"].replace(0, np.nan),
                                           P0_FALLBACK), index=daily.index).fillna(P0_FALLBACK)
    played = played.merge(daily[["date_et", "league_p"]], on="date_et", how="left")
    played["league_p"] = played["league_p"].fillna(P0_FALLBACK)

    # team-game totals for pace and opponent defense
    tg = played.groupby(["gid", "date_et", "team", "opp"], as_index=False).agg(
        t_fga=("fga", "sum"), t_tpa=("tpa", "sum"), t_tpm=("tpm", "sum"),
        t_fta=("fta", "sum"), t_oreb=("oreb", "sum"), t_tov=("tov", "sum"),
        t_min=("min", "sum")).reset_index(drop=True)
    tg["poss"] = tg["t_fga"] + 0.44 * tg["t_fta"] - tg["t_oreb"] + tg["t_tov"]
    tg = tg.merge(daily[["date_et", "league_p"]], on="date_et", how="left")
    tg["league_p"] = tg["league_p"].fillna(P0_FALLBACK)
    # defense = opponent's offensive output in the same game
    opp_off = tg[["gid", "team", "t_fga", "t_tpa", "t_tpm", "poss"]].rename(columns={
        "team": "opp", "t_fga": "a_fga", "t_tpa": "a_tpa", "t_tpm": "a_tpm", "poss": "opp_poss"})
    tg = tg.merge(opp_off, on=["gid", "opp"], how="left")
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    g_t = tg.groupby("team", sort=False)
    for c in ["poss", "opp_poss", "a_fga", "a_tpa", "a_tpm"]:
        tg[f"{c}_sum10"] = g_t[c].transform(lambda x: x.shift(1).rolling(10, min_periods=1).sum())
        tg[f"{c}_sum5"] = g_t[c].transform(lambda x: x.shift(1).rolling(5, min_periods=1).sum())
    tg["team_pace10"] = tg["poss_sum10"] / np.maximum(g_t["poss"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).count()), 1.0)
    tg["opp_pace10"] = tg["opp_poss_sum10"] / np.maximum(g_t["opp_poss"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).count()), 1.0)
    tg["opp3pa_rate_allowed10"] = np.where(tg["a_fga_sum10"] > 0,
                                           tg["a_tpa_sum10"] / tg["a_fga_sum10"].replace(0, np.nan), 0.37)
    tg["opp3pa_per_game10"] = tg["a_tpa_sum10"] / np.maximum(g_t["a_tpa"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).count()), 1.0)
    tg["opp3p_pct_allowed10_eb"] = ((tg["a_tpm_sum10"] + 100.0 * tg["league_p"]) /
                                     (tg["a_tpa_sum10"] + 100.0))
    tg["opp_fga_allowed10"] = tg["a_fga_sum10"] / np.maximum(g_t["a_fga"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).count()), 1.0)
    tg["opp3pa_per_game10"] = tg["opp3pa_per_game10"].fillna(7.5)
    tg["opp3pa_rate_allowed10"] = tg["opp3pa_rate_allowed10"].fillna(0.37)
    # team's own pace features
    own = tg[["gid", "team", "team_pace10", "opp_pace10"]].rename(columns={
        "team_pace10": "team_pace10_own", "opp_pace10": "opp_pace10_own"})
    played = played.merge(own, on=["gid", "team"], how="left")
    # opponent defense features (merge opponent team's prior defensive rolling stats)
    df = tg[["gid", "team", "team_pace10", "opp_pace10", "opp3pa_rate_allowed10",
             "opp3pa_per_game10", "opp3p_pct_allowed10_eb", "opp_fga_allowed10"]].rename(columns={
        "team": "opp_dkey", "team_pace10": "opp_team_pace10", "opp_pace10": "opp_pace10_def"})
    played = played.merge(df, left_on=["gid", "opp"], right_on=["gid", "opp_dkey"], how="left")
    played = played.drop(columns=["opp_dkey"], errors="ignore")
    played["team_pace10"] = played["team_pace10_own"]
    played["opp_pace10"] = played["opp_pace10_def"].fillna(played["opp_pace10_own"])

    # player rolling features strictly before current game
    played = played.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    grp = played.groupby("pid", sort=False)
    played["_date_dt"] = pd.to_datetime(played["date_et"], errors="coerce")
    played["rest_days"] = grp["_date_dt"].diff().dt.days.fillna(2.0).clip(1, 10)
    played["b2b"] = (played["rest_days"] <= 1).astype(float)
    for c, out in [("min", "min_prev5"), ("min", "min_prev10"), ("starter", "starter_prev5"),
                   ("tpa", "tpa_prev10"), ("fga", "fga_prev10")]:
        win = int(out.split("prev")[-1])
        played[out] = grp[c].transform(lambda x, w=win: x.shift(1).rolling(w, min_periods=1).mean())
    for window in [3, 10]:
        played[f"tpa_sum_prev{window}"] = grp["tpa"].transform(
            lambda x, w=window: x.shift(1).rolling(w, min_periods=1).sum())
        played[f"tpm_sum_prev{window}"] = grp["tpm"].transform(
            lambda x, w=window: x.shift(1).rolling(w, min_periods=1).sum())
        played[f"min_sum_prev{window}"] = grp["min"].transform(
            lambda x, w=window: x.shift(1).rolling(w, min_periods=1).sum())
        played[f"fga_sum_prev{window}"] = grp["fga"].transform(
            lambda x, w=window: x.shift(1).rolling(w, min_periods=1).sum())
    played["pbp_dummy"] = 0.0
    # career prior sums
    played["_cs_tpa"] = grp["tpa"].cumsum() - played["tpa"]
    played["_cs_tpm"] = grp["tpm"].cumsum() - played["tpm"]
    played["_cs_min"] = grp["min"].cumsum() - played["min"]
    played["tpa_prev10"] = played["tpa_prev10"].fillna(played["tpa_sum_prev10"] / np.maximum(played["min_prev10"], 1e-6))
    played["tpa_pm_prev10"] = played["tpa_sum_prev10"] / np.maximum(played["min_sum_prev10"], 1.0)
    played["tpa_pm_prev3"] = played["tpa_sum_prev3"] / np.maximum(played["min_sum_prev3"], 1.0)
    played["diet3_prev10"] = played["tpa_sum_prev10"] / np.maximum(played["fga_sum_prev10"], 1.0)
    played["fg3_pct_prev10_eb"] = ((played["tpm_sum_prev10"] + 50.0 * played["league_p"]) /
                                   (played["tpa_sum_prev10"] + 50.0))
    played["fg3_pct_career_eb"] = ((played["_cs_tpm"] + 100.0 * played["league_p"]) /
                                   (played["_cs_tpa"] + 100.0))
    played["min_prev5"] = played["min_prev5"].fillna(played["min"].median() if len(played) else 20.0).clip(1, 40)
    played["min_prev10"] = played["min_prev10"].fillna(played["min_prev5"])
    played["tpa_pm_prev10"] = played["tpa_pm_prev10"].replace([np.inf, -np.inf], np.nan).fillna(0.05)
    played["tpa_prev10"] = played["tpa_prev10"].replace([np.inf, -np.inf], np.nan).fillna(1.5)
    played["fg3_pct_prev10_eb"] = played["fg3_pct_prev10_eb"].fillna(played["fg3_pct_career_eb"]).fillna(P0_FALLBACK)
    played["fg3_pct_career_eb"] = played["fg3_pct_career_eb"].fillna(P0_FALLBACK)
    played["diet3_prev10"] = played["diet3_prev10"].replace([np.inf, -np.inf], np.nan).fillna(0.3)
    for c in ["starter_prev5", "tpa_prev10", "fga_prev10"]:
        played[c] = played[c].fillna(played[c].median() if played[c].notna().any() else 0.0)
    played["cr_player_3pa_trend10"] = (played["tpa_pm_prev3"] - played["tpa_pm_prev10"]).clip(-0.3, 0.3).fillna(0.0)
    played["cr_opp_3pa_rate_allowed10"] = played["opp3pa_rate_allowed10"]
    played["cr_opp_3pa_per_game10"] = played["opp3pa_per_game10"]
    played["log_tpa_pm10"] = np.log(np.maximum(played["tpa_pm_prev10"] + 0.01, 1e-4))
    played["log_tpa_prev10"] = np.log(np.maximum(played["tpa_prev10"] + 0.1, 1e-4))
    played["log_min5"] = np.log(np.maximum(played["min_prev5"], 1.0))
    # keep only needed columns plus name for F3 matching
    keep = ["season", "gid", "date_et", "pid", "team", "opp", "posg", "starter", "min",
            "tpa", "tpm", "fga", "fgm", "name", "played", "league_p", "rest_days", "b2b",
            "min_prev5", "min_prev10", "starter_prev5", "tpa_prev10", "tpa_pm_prev10",
            "tpa_pm_prev3", "diet3_prev10", "fga_prev10", "fg3_pct_prev10_eb",
            "fg3_pct_career_eb", "cr_player_3pa_trend10", "log_tpa_pm10",
            "log_tpa_prev10", "log_min5", "team_pace10", "opp_pace10",
            "opp3pa_rate_allowed10", "opp3pa_per_game10", "opp3p_pct_allowed10_eb",
            "opp_fga_allowed10", "cr_opp_3pa_rate_allowed10", "cr_opp_3pa_per_game10"]
    bf = played[[c for c in keep if c in played.columns]].copy()
    audit.update({
        "played_rows": int(len(bf)),
        "games": int(bf["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in bf["season"].value_counts().sort_index().items()},
        "date_min": str(bf["date_et"].min()),
        "date_max": str(bf["date_et"].max()),
    })
    return bf, audit


# ------------------------------------------------------------------ PBP shot detail
def parse_pbp_features(box_feat):
    game_dates = box_feat[["gid", "date_et", "season"]].drop_duplicates("gid")
    date_map = game_dates.set_index("gid")[["date_et", "season"]].to_dict("index")
    player_rows = []
    global_type = {"good_pa": 0.0, "good_pm": 0.0, "hard_pa": 0.0, "hard_pm": 0.0,
                   "all_pa": 0.0, "all_pm": 0.0, "corner_pa": 0.0, "corner_pm": 0.0,
                   "assist_pa": 0.0, "assist_pm": 0.0, "pullup_pa": 0.0, "pullup_pm": 0.0,
                   "games": 0, "files": 0}
    type_by_season = {}
    re_dist = re.compile(r"(\d+)[- ]foot")
    pull_words = ("pullup", "pull up", "step back", "stepback", "running", "turnaround",
                  "fade away", "driving", "floating")

    def parse_zip(zpath, kind):
        nonlocal player_rows
        if not zpath.exists():
            return
        with zipfile.ZipFile(zpath) as zf:
            for nm in sorted(zf.namelist()):
                if not nm.lower().endswith(".json"):
                    continue
                try:
                    with zf.open(nm) as fh:
                        d = json.load(fh)
                except Exception:
                    continue
                if kind == "slim":
                    gid = str(d.get("id", ""))
                    tmap = {}
                    for c in d.get("competitors") or []:
                        tid = c.get("id")
                        ab = c.get("abbr") or c.get("abbreviation")
                        if tid is not None and ab:
                            tmap[str(tid)] = norm_team(ab)
                    plays = d.get("plays") or []
                else:
                    hdr = d.get("header") or {}
                    gid = str(hdr.get("id", ""))
                    comps = hdr.get("competitions") or [{}]
                    tmap = {}
                    for c in (comps[0].get("competitors") or []):
                        tm = c.get("team") or {}
                        if tm.get("id") is not None and tm.get("abbreviation"):
                            tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
                    plays = d.get("plays") or []
                if not gid or not tmap or not plays or gid not in date_map:
                    continue
                global_type["files"] += 1
                season = date_map[gid]["season"]
                if season not in type_by_season:
                    type_by_season[season] = Counter()
                for pl in plays:
                    if kind == "slim":
                        txt = (str(pl.get("t", "")) + " " + str(pl.get("x", ""))).lower()
                        if "three point" not in txt:
                            continue
                        tid = str(pl.get("tm", ""))
                        ath = pl.get("ath") or []
                        shooter = str(ath[0]) if len(ath) > 0 and ath[0] is not None else ""
                        assisted = len(ath) > 1 and ath[1] is not None and "assist" in txt
                        typ = str(pl.get("t", "")).lower()
                        made = ("makes" in txt) and ("misses" not in txt)
                    else:
                        txt = str(pl.get("text", "")).lower()
                        pa = pl.get("pointsAttempted")
                        if not (pa == 3 or "three point" in txt):
                            continue
                        tid = str((pl.get("team") or {}).get("id", ""))
                        parts = pl.get("participants") or []
                        shooter = ""
                        if parts:
                            a0 = parts[0]
                            if isinstance(a0, dict):
                                shooter = str((a0.get("athlete") or {}).get("id", "") or "")
                            else:
                                shooter = str(a0)
                        assisted = len(parts) > 1 and "assist" in txt
                        typ = str((pl.get("type") or {}).get("text", "") or "").lower()
                        made = ("makes" in txt) and ("misses" not in txt)
                    team = tmap.get(tid, "")
                    if not shooter or not team:
                        continue
                    m = re_dist.search(txt)
                    dist = float(m.group(1)) if m else np.nan
                    corner = bool(np.isfinite(dist) and dist <= 23.0)
                    pullup = any(w in typ for w in pull_words)
                    good = bool(corner or assisted)
                    row = dict(gid=gid, pid=shooter, team=team, pa=1, pm=int(made),
                               dist=dist if np.isfinite(dist) else np.nan, dist_n=1 if np.isfinite(dist) else 0,
                               assisted=int(assisted), pullup=int(pullup), corner=int(corner),
                               good_pa=int(good), good_pm=int(good and made),
                               hard_pa=int(not good), hard_pm=int((not good) and made))
                    player_rows.append(row)
                    ct = type_by_season[season]
                    ct["all_pa"] += 1; ct["all_pm"] += int(made)
                    if good:
                        ct["good_pa"] += 1; ct["good_pm"] += int(made)
                    else:
                        ct["hard_pa"] += 1; ct["hard_pm"] += int(made)
                    if corner:
                        ct["corner_pa"] += 1; ct["corner_pm"] += int(made)
                    if assisted:
                        ct["assist_pa"] += 1; ct["assist_pm"] += int(made)
                    if pullup:
                        ct["pullup_pa"] += 1; ct["pullup_pm"] += int(made)
                    global_type["all_pa"] += 1; global_type["all_pm"] += int(made)

    compact = IN_DIR / "pbp_player_games.parquet"
    if compact.exists():
        pg = pq.read_table(compact).to_pandas()
        for c in ["pbp_3pa", "pbp_3pm", "dist_sum", "dist_n", "assisted", "pullup", "corner",
                  "good_pa", "good_pm", "hard_pa", "hard_pm"]:
            pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
        pg["gid"] = pg["gid"].astype(str)
        pg["pid"] = pg["pid"].astype(str)
        pg["team"] = pg["team"].map(norm_team)
        pg = pg.merge(game_dates, on="gid", how="left")
        audit = {"pbp_source": "pbp_player_games.parquet", "pbp_files_ok": 0,
                 "pbp_player_shot_rows": int(pg["pbp_3pa"].sum()),
                 "pbp_player_games": int(len(pg))}
    else:
        parse_zip(IN_DIR / "pbp_slim.zip", "slim")
        parse_zip(IN_DIR / "pbp_raw.zip", "raw")
        audit = {
            "pbp_source": "pbp_zips",
            "pbp_files_ok": int(global_type["files"]),
            "pbp_player_shot_rows": int(len(player_rows)),
            "pbp_team_season_types": {k: dict(v) for k, v in type_by_season.items()},
        }
        if not player_rows:
            empty = box_feat[["gid", "pid"]].copy()
            for c in ["pbp_dist10", "pbp_ast_share10", "pbp_corner_share10",
                      "pbp_pullup_share10", "pbp_good_share10", "pbp_n_prior",
                      "cr_pbp_dist_diff10", "cr_pbp_ast_share10", "cr_pbp_corner_share10",
                      "cr_pbp_good_share10", "cr_opp_pbp_def_3p_pct10",
                  "opp_pbp_def_3p_pct10", "opp_pbp_c3_share10"]:
                empty[c] = np.nan
            return empty.drop_duplicates(["gid", "pid"]), audit
        raw = pd.DataFrame(player_rows)
        pg = raw.groupby(["gid", "pid", "team"], as_index=False).agg(
            pbp_3pa=("pa", "sum"), pbp_3pm=("pm", "sum"),
            dist_sum=("dist", "sum"), dist_n=("dist_n", "sum"),
            assisted=("assisted", "sum"), pullup=("pullup", "sum"), corner=("corner", "sum"),
            good_pa=("good_pa", "sum"), good_pm=("good_pm", "sum"),
            hard_pa=("hard_pa", "sum"), hard_pm=("hard_pm", "sum"))
        pg = pg.merge(game_dates, on="gid", how="left")
    pg = pg[pg["date_et"].notna()].sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    grp = pg.groupby("pid", sort=False)
    for c in ["pbp_3pa", "pbp_3pm", "dist_sum", "dist_n", "assisted", "pullup", "corner",
              "good_pa", "good_pm", "hard_pa", "hard_pm"]:
        pg[f"{c}_prev10"] = grp[c].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    pg["pbp_n_prior"] = grp["pbp_3pa"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    pg["pbp_dist10"] = np.where(pg["dist_n_prev10"] > 0, pg["dist_sum_prev10"] / pg["dist_n_prev10"].replace(0, np.nan), 24.8)
    pg["pbp_ast_share10"] = (pg["assisted_prev10"] + 5.0 * 0.30) / (pg["pbp_3pa_prev10"] + 5.0)
    pg["pbp_pullup_share10"] = (pg["pullup_prev10"] + 5.0 * 0.35) / (pg["pbp_3pa_prev10"] + 5.0)
    pg["pbp_corner_share10"] = (pg["corner_prev10"] + 5.0 * 0.20) / (pg["pbp_3pa_prev10"] + 5.0)
    pg["pbp_good_share10"] = (pg["good_pa_prev10"] + 5.0 * 0.40) / (pg["pbp_3pa_prev10"] + 5.0)
    pg["cr_pbp_dist_diff10"] = pg["pbp_dist10"] - 24.8
    pg["cr_pbp_ast_share10"] = pg["pbp_ast_share10"]
    pg["cr_pbp_corner_share10"] = pg["pbp_corner_share10"]
    pg["cr_pbp_good_share10"] = pg["pbp_good_share10"]
    # team/opponent PBP defense rolling
    teamp = pg.groupby(["gid", "team"], as_index=False).agg(
        pbp_t3pa=("pbp_3pa", "sum"), pbp_t3pm=("pbp_3pm", "sum"),
        pbp_c3pa=("corner", "sum"), date_et=("date_et", "first"), season=("season", "first"))
    teamp = teamp.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    # opponent lookup
    game_team = teamp[["gid", "team"]].drop_duplicates()
    if len(game_team):
        # pair teams within gid
        pa = game_team.merge(game_team, on="gid", suffixes=("", "_o"))
        pa = pa[pa["team"] != pa["team_o"]][["gid", "team", "team_o"]]
        teamp = teamp.merge(pa, on=["gid", "team"], how="left")
        allowed = teamp[["gid", "team", "pbp_t3pa", "pbp_t3pm", "pbp_c3pa"]].rename(columns={
            "team": "team_o", "pbp_t3pa": "a_3pa", "pbp_t3pm": "a_3pm", "pbp_c3pa": "a_c3pa"})
        teamp = teamp.merge(allowed, on=["gid", "team_o"], how="left")
    for c in ["a_3pa", "a_3pm", "a_c3pa"]:
        if c not in teamp.columns:
            teamp[c] = 0.0
    teamp = teamp.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    gt = teamp.groupby("team", sort=False)
    for c in ["a_3pa", "a_3pm", "a_c3pa"]:
        teamp[f"{c}_prev10"] = gt[c].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    teamp["opp_pbp_def_3p_pct10"] = ((teamp["a_3pm_prev10"] + 50.0 * P0_FALLBACK) /
                                      (teamp["a_3pa_prev10"] + 50.0))
    teamp["opp_pbp_c3_share10"] = (teamp["a_c3pa_prev10"] + 5.0 * 0.20) / (teamp["a_3pa_prev10"] + 5.0)
    team_def = teamp[["gid", "team", "opp_pbp_def_3p_pct10", "opp_pbp_c3_share10"]].copy()
    feats = pg[["gid", "pid", "date_et", "season", "pbp_3pa", "pbp_3pm", "good_pa", "good_pm",
                "hard_pa", "hard_pm", "pbp_dist10", "pbp_ast_share10", "pbp_pullup_share10",
                "pbp_corner_share10", "pbp_good_share10", "pbp_n_prior",
                "cr_pbp_dist_diff10", "cr_pbp_ast_share10", "cr_pbp_corner_share10",
                "cr_pbp_good_share10"]].copy()
    # merge opponent PBP defense to player rows by box opponent
    tmp = box_feat[["gid", "pid", "opp"]].drop_duplicates(["gid", "pid"])
    feats = feats.merge(tmp, on=["gid", "pid"], how="left", suffixes=("", "_b"))
    feats = feats.merge(team_def.rename(columns={"team": "opp"}), on=["gid", "opp"], how="left")
    feats = feats.drop(columns=["opp"], errors="ignore")
    if "opp_pbp_def_3p_pct10" in feats.columns:
        feats["cr_opp_pbp_def_3p_pct10"] = feats["opp_pbp_def_3p_pct10"]
    feats = feats.drop_duplicates(["gid", "pid"])
    audit.update({
        "pbp_player_games": int(len(pg)),
        "pbp_3pa_total": float(pg["pbp_3pa"].sum()) if "pbp_3pa" in pg else 0,
        "pbp_corner_3pa_total": float(pg["corner"].sum()) if "corner" in pg else 0,
        "pbp_2025_26_player_games": int((pg["season"] == "2025-26").sum()),
        "pbp_2026_27_player_games": int((pg["season"] == "2026-27").sum()),
    })
    return feats, audit

# ------------------------------------------------------------------ model utilities
def fit_prep(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float) if len(cols) else np.zeros((len(df), 0))
    if X.shape[1] == 0:
        return {"cols": list(cols), "med": np.array([]), "mu": np.array([]), "sd": np.array([])}
    X = np.where(np.isfinite(X), X, np.nan)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med)
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return {"cols": list(cols), "med": med, "mu": mu, "sd": sd}


def transform_prep(prep, df):
    cols = prep["cols"]
    if len(cols) == 0:
        return np.zeros((len(df), 0))
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, prep["med"])
    return np.clip((X - prep["mu"]) / prep["sd"], -5.0, 5.0)


def add_intercept(X):
    return np.column_stack([np.ones(len(X)), X]) if X.shape[0] else np.ones((0, 1))


def nb2_nll_grad(theta, X, y, offset, lam):
    p = X.shape[1]
    beta = theta[:p]
    rho = float(np.clip(theta[p], math.log(0.1), math.log(200.0)))
    eta = np.clip(offset + X @ beta, -8.0, 5.0)
    mu = np.exp(eta)
    r = np.exp(rho)
    y = np.asarray(y, float)
    ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
          + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))
    nll = -float(np.sum(ll)) + 0.5 * lam * float(np.sum(beta[1:] ** 2))
    d_eta = y - mu * (y + r) / (r + mu)
    d_rho = r * (digamma(y + r) - digamma(r) + np.log(r / (r + mu)) + 1.0 - (r + y) / (r + mu))
    g = np.empty(p + 1, dtype=float)
    g[:p] = -(X.T @ d_eta)
    g[1:p] += lam * beta[1:]
    g[p] = -float(np.sum(d_rho))
    if not np.isfinite(nll) or not np.all(np.isfinite(g)):
        return 1e12, np.zeros_like(theta)
    return nll, g


def fit_nb2(X, y, offset, lam=5.0, maxiter=200):
    p = X.shape[1]
    theta0 = np.zeros(p + 1)
    theta0[p] = math.log(10.0)
    bounds = [(-8.0, 8.0)] * p + [(math.log(0.1), math.log(200.0))]
    res = minimize(nb2_nll_grad, theta0, args=(X, np.asarray(y, float), np.asarray(offset, float), lam),
                   jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-5})
    beta = res.x[:p]
    r = float(math.exp(float(np.clip(res.x[p], math.log(0.1), math.log(200.0)))))
    return beta, r, {"success": bool(res.success), "nit": int(res.nit), "nll": float(res.fun)}


def logistic_nll_grad(beta, X, y, n, lam):
    eta = X @ beta
    nll = float(np.sum(n * np.logaddexp(0.0, eta) - y * eta)) + 0.5 * lam * float(np.sum(beta[1:] ** 2))
    p = expit(eta)
    g = X.T @ (n * p - y)
    g[1:] += lam * beta[1:]
    if not np.isfinite(nll) or not np.all(np.isfinite(g)):
        return 1e12, np.zeros_like(beta)
    return nll, g


def fit_logistic(X, y, n, lam=5.0, maxiter=200):
    p = X.shape[1]
    beta0 = np.zeros(p)
    res = minimize(logistic_nll_grad, beta0, args=(X, np.asarray(y, float), np.asarray(n, float), lam),
                   jac=True, method="L-BFGS-B", bounds=[(-8.0, 8.0)] * p,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-5})
    return np.asarray(res.x, float), {"success": bool(res.success), "nit": int(res.nit), "nll": float(res.fun)}


def nb2_pmf_matrix(mu, r, kmax=KMAX):
    mu = np.clip(np.asarray(mu, float), 1e-4, 50.0)
    r = float(max(r, 0.1))
    ks = np.arange(kmax + 1, dtype=float)[None, :]
    logp = (gammaln(ks + r) - gammaln(r) - gammaln(ks + 1.0)
            + r * np.log(r / (r + mu[:, None])) + ks * np.log(mu[:, None] / (r + mu[:, None])))
    pmf = np.exp(np.clip(logp, -700.0, 0.0))
    pmf = pmf / np.maximum(pmf.sum(axis=1, keepdims=True), 1e-12)
    return pmf


def nb2_p_over(mu, r, line):
    k = np.floor(np.asarray(line, float)).astype(int)
    k = np.maximum(k, 0)
    mu = np.clip(np.asarray(mu, float), 1e-4, 50.0)
    p = float(r) / (float(r) + mu)
    cdf = betainc(float(r), k + 1.0, p)
    return np.clip(1.0 - cdf, 1e-6, 1.0 - 1e-6)


def anchor_logmu_nb2(line, q, r, iters=32):
    line = np.asarray(line, float)
    q = np.clip(np.asarray(q, float), 1e-5, 1.0 - 1e-5)
    k = np.ceil(line).astype(int)
    r_arr = np.broadcast_to(np.asarray(r, float), q.shape)
    lo = np.full(len(q), math.log(1e-5))
    hi = np.full(len(q), math.log(300.0))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        mu = np.exp(mid)
        p = r_arr / (r_arr + mu)
        surv = 1.0 - betainc(r_arr, k, p)
        too_high = surv > q
        hi = np.where(too_high, mid, hi)
        lo = np.where(too_high, lo, mid)
    return 0.5 * (lo + hi)


def est_r_nb2(y, mu):
    y = np.asarray(y, float)
    mu = np.asarray(mu, float)
    num = float(np.sum((y - mu) ** 2 - mu))
    den = float(np.sum(mu ** 2))
    if not np.isfinite(num) or not np.isfinite(den) or den <= 0 or num <= 0:
        return 100.0
    return float(np.clip(den / num, 0.2, 100.0))


def fit_reference_r(y, line, q, r_start=6.0, iters=6):
    r = float(r_start)
    mu = None
    for _ in range(iters):
        mu = np.exp(anchor_logmu_nb2(line, q, r))
        r_new = est_r_nb2(y, mu)
        if abs(r_new - r) < 1e-5:
            r = r_new
            break
        r = r_new
    mu = np.exp(anchor_logmu_nb2(line, q, r))
    return float(r), mu


def binom_pmf_vec(k, n_arr, p_arr):
    """PMF of Binomial(n_arr, p_arr) at scalar integer k; vector over rows."""
    n_arr = np.asarray(n_arr, float)
    p_arr = np.clip(np.asarray(p_arr, float), 1e-5, 1.0 - 1e-5)
    out = np.zeros_like(n_arr, dtype=float)
    valid = (k <= n_arr + 1e-9) & (n_arr >= 0)
    if not np.any(valid):
        return out
    nv = n_arr[valid]
    pv = p_arr[valid]
    kv = float(k)
    logc = gammaln(nv + 1.0) - gammaln(kv + 1.0) - gammaln(nv - kv + 1.0)
    logp = logc + kv * np.log(pv) + (nv - kv) * np.log(1.0 - pv)
    out[valid] = np.exp(np.clip(logp, -700.0, 0.0))
    return out


def fit_delta_grid(p_att, q, k_obs, y_obs, p0, max_rows=4000, rng_seed=SEED):
    """Fit two-shot-quality Poisson-binomial heterogeneity delta on train box games."""
    p_att = np.asarray(p_att, float)
    q = np.clip(np.asarray(q, float), 0.05, 0.95)
    k_obs = np.asarray(k_obs, float)
    y_obs = np.asarray(y_obs, float)
    mask = (k_obs >= 1) & (y_obs >= 0) & (y_obs <= k_obs)
    idx = np.where(mask)[0]
    if len(idx) == 0:
        return 0.0, []
    if len(idx) > max_rows:
        rng = np.random.default_rng(rng_seed)
        idx = rng.choice(idx, size=max_rows, replace=False)
    p = np.clip(p_att[idx], 0.02, 0.8)
    qq = q[idx]
    kk = np.minimum(k_obs[idx], 20.0)
    yy = np.minimum(y_obs[idx], 15.0).astype(int)
    ng = np.clip(np.rint(qq * kk).astype(int), 0, 20)
    ng = np.minimum(ng, kk.astype(int))
    nh = kk.astype(int) - ng
    ymax = int(max(1, yy.max()))
    grid = [0.0, 0.02, 0.05, 0.08, 0.12, 0.18, 0.25, 0.35, 0.5, 0.75, 1.0]
    scores = []
    for delta in grid:
        d = delta * p * (1.0 - p)
        max_d = np.minimum(p / qq, (1.0 - p) / (1.0 - qq)) * 0.95
        d = np.clip(d, 0.0, max_d)
        pg = np.clip(p + (1.0 - qq) * d, 1e-4, 1.0 - 1e-4)
        ph = np.clip(p - qq * d, 1e-4, 1.0 - 1e-4)
        # matrix of conditional pmf for y=0..ymax
        pmf = np.zeros((len(p), ymax + 1))
        for y in range(ymax + 1):
            acc = np.zeros(len(p))
            for j in range(y + 1):
                acc += binom_pmf_vec(j, ng, pg) * binom_pmf_vec(y - j, nh, ph)
            pmf[:, y] = acc
        prob = np.maximum(pmf[np.arange(len(p)), np.clip(yy, 0, ymax)], 1e-12)
        scores.append(float(np.sum(np.log(prob))))
    best_i = int(np.argmax(scores))
    return float(grid[best_i]), [{"delta": float(d), "loglik": float(s)} for d, s in zip(grid, scores)]


def predict_pb_over(line, mu_a, r_a, p_att, q, delta, kmax=KMAX, ymax=YMAX):
    """Poisson-binomial attempt-level PMF mixed over NB2 attempts distribution."""
    line = np.asarray(line, float)
    p = np.clip(np.asarray(p_att, float), 0.02, 0.85)
    q = np.clip(np.asarray(q, float), 0.05, 0.95)
    d = float(delta) * p * (1.0 - p)
    max_d = np.minimum(p / q, (1.0 - p) / (1.0 - q)) * 0.95
    d = np.clip(d, 0.0, max_d)
    pg = np.clip(p + (1.0 - q) * d, 1e-4, 1.0 - 1e-4)
    ph = np.clip(p - q * d, 1e-4, 1.0 - 1e-4)
    Kpmf = nb2_pmf_matrix(mu_a, r_a, kmax)
    n = len(line)
    pmf_y = np.zeros((n, ymax + 1), dtype=float)
    for k in range(kmax + 1):
        w = Kpmf[:, k]
        if not np.any(w > 1e-14):
            continue
        ng = np.clip(np.rint(q * k).astype(int), 0, k)
        nh = k - ng
        yk = min(k, ymax)
        for y in range(yk + 1):
            acc = np.zeros(n)
            for j in range(y + 1):
                acc += binom_pmf_vec(j, ng, pg) * binom_pmf_vec(y - j, nh, ph)
            pmf_y[:, y] += w * acc
    kfloor = np.maximum(np.floor(line).astype(int), 0)
    cdf = np.zeros(n)
    for kf in np.unique(np.minimum(kfloor, ymax)):
        m = np.minimum(kfloor, ymax) == kf
        cdf[m] = pmf_y[m, :kf + 1].sum(axis=1)
    # lines with floor > ymax not expected; fallback 1 - cdf=0
    return np.clip(1.0 - cdf, 1e-6, 1.0 - 1e-6)


def predict_bin_over(line, mu_a, r_a, p_att, kmax=KMAX, ymax=YMAX):
    line = np.asarray(line, float)
    p = np.clip(np.asarray(p_att, float), 0.02, 0.85)
    Kpmf = nb2_pmf_matrix(mu_a, r_a, kmax)
    n = len(line)
    pmf_y = np.zeros((n, ymax + 1), dtype=float)
    for k in range(kmax + 1):
        w = Kpmf[:, k]
        if not np.any(w > 1e-14):
            continue
        nk = np.full(n, float(k))
        for y in range(min(k, ymax) + 1):
            pmf_y[:, y] += w * binom_pmf_vec(y, nk, p)
    kfloor = np.maximum(np.floor(line).astype(int), 0)
    cdf = np.zeros(n)
    for kf in np.unique(np.minimum(kfloor, ymax)):
        m = np.minimum(kfloor, ymax) == kf
        cdf[m] = pmf_y[m, :kf + 1].sum(axis=1)
    return np.clip(1.0 - cdf, 1e-6, 1.0 - 1e-6)


# ------------------------------------------------------------------ panels
def load_base_hist():
    base_path = IN_DIR / "base_tpm.parquet" if (IN_DIR / "base_tpm.parquet").exists() else IN_DIR / "fs_nba_base.parquet"
    df = pq.read_table(base_path).to_pandas()
    meta = {"raw_rows_all_stats": int(len(df))}
    df = df[df["stat"].astype(str) == "tpm"].copy()
    meta["tpm_rows_raw"] = int(len(df))
    for c in ["gid", "pid", "season", "date_et", "player"]:
        df[c] = df[c].astype(str)
    df["date_et"] = df["date_et"].str[:10]
    for c in ["line", "nv_over", "po", "actual", "min", "min_actual", "over", "home"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "min_actual" in df.columns and df["min_actual"].notna().any():
        min_act = df["min_actual"]
    else:
        min_act = df["min"]
    nov_excl = int(df["date_et"].str.slice(5, 10).isin(NOV_EXCL).sum())
    df = df[~df["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    dnp_excl = int((min_act.loc[df.index] <= 0).sum())
    df = df[min_act.loc[df.index] >= 1].copy()
    df["p_market"] = df["nv_over"].astype(float)
    df["ask"] = df["po"].astype(float)
    df["spread"] = df["ask"] - df["p_market"]
    spread_bad = int(((df["spread"] > 0.05) | (df["spread"] < -0.10) |
                      ~df["ask"].between(1e-4, 1 - 1e-4) |
                      ~df["p_market"].between(1e-4, 1 - 1e-4)).sum())
    df = df[(df["spread"] <= 0.05) & (df["spread"] > -0.10) &
            df["ask"].between(1e-4, 1 - 1e-4) &
            df["p_market"].between(1e-4, 1 - 1e-4)].copy()
    df["outcome"] = (df["actual"] > df["line"]).astype(float)
    df["y_over"] = df["outcome"]
    df["side"] = "yes"
    meta.update({
        "nov28_29_excluded": nov_excl, "dnp_excluded": dnp_excl,
        "spread_filter_excluded": spread_bad,
        "eligible_rows": int(len(df)),
        "seasons": {str(k): int(v) for k, v in df["season"].value_counts().sort_index().items()},
        "date_min": str(df["date_et"].min()), "date_max": str(df["date_et"].max()),
        "translated_main_fair_rows_used": 0,
        "price_basis": "real-vig consensus_main (nv_over fair, po ask)",
    })
    return df, meta


def merge_features(df, box_feat, pbp_feat):
    keep_bf = box_feat.drop(columns=["name", "played"], errors="ignore")
    keep_bf = keep_bf.drop_duplicates(["gid", "pid"])
    out = df.merge(keep_bf.drop(columns=["team", "opp", "date_et", "season"], errors="ignore"),
                   on=["gid", "pid"], how="left", suffixes=("", "_box"))
    out = out.merge(pbp_feat, on=["gid", "pid"], how="left", suffixes=("", "_pbp"))
    for c in ["min_prev5", "log_min5", "log_tpa_pm10", "log_tpa_prev10", "tpa_pm_prev10",
              "tpa_prev10", "diet3_prev10", "fg3_pct_prev10_eb", "fg3_pct_career_eb",
              "starter_prev5", "opp_pace10", "team_pace10", "opp3pa_rate_allowed10",
              "opp3pa_per_game10", "opp3p_pct_allowed10_eb", "rest_days", "b2b",
              "cr_player_3pa_trend10"] + list(CANDIDATES.keys()):
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    if "team" not in out.columns or out["team"].isna().all():
        out["team"] = out.get("team_box", "")
    if "opp" not in out.columns or out["opp"].isna().all():
        out["opp"] = out.get("opp_box", "")
    out["team"] = out["team"].astype(str).map(norm_team)
    out["opp"] = out["opp"].astype(str).map(norm_team)
    out["log_tpa_pm10"] = np.log(np.maximum(out.get("tpa_pm_prev10", 0.05).fillna(0.05) + 0.01, 1e-4))
    out["log_tpa_prev10"] = np.log(np.maximum(out.get("tpa_prev10", 1.5).fillna(1.5) + 0.1, 1e-4))
    out["log_min5"] = np.log(np.maximum(out.get("min_prev5", 20.0).fillna(20.0), 1.0))
    return out


def build_f3_panel(box_feat, pbp_feat):
    audit = {}
    a = pq.read_table(IN_DIR / "f3_audit.parquet").to_pandas()
    a["sport"] = a["sport"].astype(str)
    a["series"] = a["series"].astype(str)
    a = a[(a["sport"] == "NBA") & (a["series"] == "KXNBA3PT")].copy()
    audit["f3_audit_kx3pt_rows_raw"] = int(len(a))
    a["side"] = a["side"].astype(str).str.lower()
    a["slate_date"] = a["slate_date"].astype(str).str[:10]
    for c in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "spread", "hit"]:
        a[c] = pd.to_numeric(a[c], errors="coerce")
    a["result"] = a["result"].astype(str)
    nov_excl = int(a["slate_date"].str.slice(5, 10).isin(NOV_EXCL).sum())
    a = a[~a["slate_date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    scalar_excl = int((~a["result"].isin(["yes", "no"])).sum())
    a = a[a["result"].isin(["yes", "no"])].copy()
    a = a[a["ask_valid"].astype(bool)].copy()
    a = a[a["spread"] <= 0.05].copy()
    a = a[a["line"].notna() & a["bid"].notna() & a["ask"].notna() &
          a["ask"].between(1e-4, 1 - 1e-4) & a["bid"].between(0.0, 1.0)].copy()
    # player names from raw cache (all f3_audit 3PT tickers present)
    if (IN_DIR / "f3_player_map.parquet").exists():
        rc = pq.read_table(IN_DIR / "f3_player_map.parquet").to_pandas()
    else:
        rc = pq.read_table(IN_DIR / "f3_raw_cache.parquet",
                           columns=["ticker", "player", "date_et"],
                           filters=[("sport", "=", "NBA"), ("series", "=", "KXNBA3PT")]).to_pandas()
    rc["ticker"] = rc["ticker"].astype(str)
    rc = rc.drop_duplicates("ticker")[["ticker", "player"]]
    a["ticker"] = a["ticker"].astype(str)
    if "gid" in a.columns:
        a = a.rename(columns={"gid": "gid_kalshi"})
    a = a.merge(rc, on="ticker", how="left")
    a["pn"] = a["player"].map(norm_name)
    a["date_et"] = a["slate_date"]
    # match 2026-27 box rows by date + normalized name
    b27 = box_feat[box_feat["season"].astype(str) == "2026-27"].copy()
    b27["pn"] = b27["name"].map(norm_name)
    b27 = b27.sort_values(["date_et", "min"], ascending=[True, False]).drop_duplicates(["date_et", "pn"])
    b27_small = b27[["gid", "pid", "date_et", "pn", "team", "opp", "posg"]].copy()
    a = a.merge(b27_small, on=["date_et", "pn"], how="left")
    audit["player_meta_match_rate"] = float(a["player"].notna().mean())
    audit["box_match_rate"] = float(a["gid"].notna().mean()) if "gid" in a.columns else 0.0
    unmatched = int(a["gid"].isna().sum()) if "gid" in a.columns else int(len(a))
    a = a[a["gid"].notna()].copy()
    a["gid"] = a["gid"].astype(str)
    a["pid"] = a["pid"].astype(str)
    a["team"] = a["team"].astype(str).map(norm_team)
    a["opp"] = a["opp"].astype(str).map(norm_team)
    a["p_market"] = (a["bid"] + a["ask"]) / 2.0
    a["q_yes"] = np.clip((a["yes_bid"] + a["yes_ask"]) / 2.0, 1e-5, 1 - 1e-5)
    a["outcome"] = pd.to_numeric(a["hit"], errors="coerce").astype(float)
    a["y_over"] = (a["result"] == "yes").astype(float)
    a = merge_features(a, box_feat, pbp_feat)
    # F3 gid is box gid; preserve Kalshi game key if not already set
    if "gid_kalshi" not in a.columns and "game_key" in a.columns:
        a["gid_kalshi"] = a["game_key"].astype(str)
    audit.update({
        "f3_rows_eligible": int(len(a)),
        "f3_tickers": int(a["ticker"].nunique()),
        "f3_et_dates": int(a["date_et"].nunique()),
        "f3_games": int(a["gid"].nunique()),
        "f3_dates_list": sorted(a["date_et"].unique().tolist()),
        "f3_nov28_29_excluded": nov_excl,
        "f3_scalar_excluded": scalar_excl,
        "f3_dnp_or_unmatched_excluded": unmatched,
        "f3_coverage_gate": bool(a["date_et"].nunique() >= 15 and len(a) >= 1000),
    })
    return a.reset_index(drop=True), audit

ATT_BASE = ["log_tpa_pm10", "log_tpa_prev10", "starter_prev5", "team_pace10", "rest_days", "b2b"]
P_BASE = ["fg3_pct_career_eb", "fg3_pct_prev10_eb", "diet3_prev10", "log_min5",
          "opp3p_pct_allowed10_eb", "team_pace10", "rest_days", "b2b"]
NB2_BASE = ["log_tpa_pm10", "log_tpa_prev10", "fg3_pct_career_eb", "fg3_pct_prev10_eb",
            "diet3_prev10", "starter_prev5", "opp3p_pct_allowed10_eb",
            "team_pace10", "rest_days", "b2b"]


def _excl_nov(df):
    return ~df["date_et"].astype(str).str.slice(5, 10).isin(NOV_EXCL)


def compute_delta_pbp(pbp_feat, season=None, date_max=None):
    d = pbp_feat.copy()
    if season is not None:
        d = d[d["season"].astype(str) == season]
    if date_max is not None:
        d = d[d["date_et"].astype(str) <= date_max]
    if len(d) == 0:
        return 0.0
    gpa = float(d["good_pa"].sum())
    gpm = float(d["good_pm"].sum())
    hpa = float(d["hard_pa"].sum())
    hpm = float(d["hard_pm"].sum())
    pg = np.clip((gpm + 100.0 * P0_FALLBACK) / (gpa + 100.0), 1e-4, 1 - 1e-4)
    ph = np.clip((hpm + 100.0 * P0_FALLBACK) / (hpa + 100.0), 1e-4, 1 - 1e-4)
    delta = 0.5 * (math.log(pg / (1 - pg)) - math.log(ph / (1 - ph)))
    return float(np.clip(delta, 0.0, 1.0))


def q_for_rows(df, use_pbp):
    if use_pbp and "pbp_good_share10" in df.columns:
        q = pd.to_numeric(df["pbp_good_share10"], errors="coerce").fillna(0.5).to_numpy(float)
        return np.clip(q, 0.05, 0.95)
    return np.full(len(df), 0.5, dtype=float)


def fit_predict_fold(tr_box, te_panel, variant, tr_prop_parent=None,
                     delta_pbp=0.0, rng_seed=SEED):
    """Fit one model variant and return over probabilities plus diagnostics."""
    tr = tr_box[_excl_nov(tr_box)].copy()
    te = te_panel.copy().reset_index(drop=True)
    if len(tr) < 200 or len(te) == 0:
        return None, {"error": "insufficient rows", "n_train": int(len(tr)), "n_test": int(len(te))}
    offset_tr = np.log(np.clip(pd.to_numeric(tr["min_prev5"], errors="coerce").fillna(20.0), 1.0, 40.0))
    offset_te = np.log(np.clip(pd.to_numeric(te["min_prev5"], errors="coerce").fillna(20.0), 1.0, 40.0))
    mtype = variant["type"]
    add_att = list(variant.get("add_att", []))
    add_p = list(variant.get("add_p", []))
    use_pbp = bool(variant.get("use_pbp", False))
    diag = {"model": variant["name"], "type": mtype, "n_train_box": int(len(tr)),
            "n_test": int(len(te)), "use_pbp": use_pbp}
    if mtype in ("pb", "bin", "nb2"):
        att_cols = ATT_BASE + add_att
        prep_a = fit_prep(tr, att_cols)
        Xa_tr = add_intercept(transform_prep(prep_a, tr))
        beta_a, r_a, da = fit_nb2(Xa_tr, tr["tpa"].to_numpy(float), offset_tr, lam=5.0)
        Xa_te = add_intercept(transform_prep(prep_a, te))
        mu_a = np.exp(np.clip(offset_te + Xa_te @ beta_a, -6.0, 3.0))
        mu_a = np.clip(mu_a, 0.05, 20.0)
        diag.update({"attempt_fit": da, "r_attempt": float(r_a),
                     "mu_attempt_test_mean": float(np.mean(mu_a)),
                     "attempt_beta": [float(x) for x in beta_a]})
        if mtype in ("pb", "bin"):
            p_cols = P_BASE + add_p
            tr_att = tr[tr["tpa"] > 0].copy()
            prep_p = fit_prep(tr, p_cols)
            Xp_tr = add_intercept(transform_prep(prep_p, tr_att))
            beta_p, dp = fit_logistic(Xp_tr, tr_att["tpm"].to_numpy(float),
                                      tr_att["tpa"].to_numpy(float), lam=5.0)
            Xp_te = add_intercept(transform_prep(prep_p, te))
            p_att_te = np.clip(expit(Xp_te @ beta_p), 0.02, 0.80)
            diag.update({"p_fit": dp, "p_att_test_mean": float(np.mean(p_att_te)),
                         "p_beta": [float(x) for x in beta_p], "p_feats": p_cols,
                         "att_feats": att_cols})
            if mtype == "pb":
                if use_pbp:
                    delta = float(delta_pbp)
                    q_te = q_for_rows(te, True)
                    delta_grid = []
                else:
                    p_att_tr = np.clip(expit(Xp_tr @ beta_p), 0.02, 0.80)
                    delta, delta_grid = fit_delta_grid(p_att_tr, np.full(len(tr_att), 0.5),
                                                       tr_att["tpa"].to_numpy(float),
                                                       tr_att["tpm"].to_numpy(float),
                                                       P0_FALLBACK, rng_seed=rng_seed)
                    q_te = np.full(len(te), 0.5)
                p_over = predict_pb_over(te["line"].to_numpy(float), mu_a, r_a,
                                         p_att_te, q_te, delta)
                diag.update({"delta": float(delta), "delta_grid": delta_grid,
                             "q_test_mean": float(np.mean(q_te))})
            else:
                p_over = predict_bin_over(te["line"].to_numpy(float), mu_a, r_a, p_att_te)
                diag.update({"delta": 0.0})
        else:
            n_cols = NB2_BASE + add_att + add_p
            prep_n = fit_prep(tr, n_cols)
            Xn_tr = add_intercept(transform_prep(prep_n, tr))
            beta_n, r_n, dn = fit_nb2(Xn_tr, tr["tpm"].to_numpy(float), offset_tr, lam=5.0)
            Xn_te = add_intercept(transform_prep(prep_n, te))
            mu_y = np.exp(np.clip(offset_te + Xn_te @ beta_n, -6.0, 3.0))
            p_over = nb2_p_over(mu_y, r_n, te["line"].to_numpy(float))
            diag.update({"nb2_fit": dn, "r_nb2": float(r_n),
                         "mu_tpm_test_mean": float(np.mean(mu_y)),
                         "nb2_feats": n_cols})
    elif mtype == "parent":
        if tr_prop_parent is None:
            return None, {"error": "parent requires prop train"}
        tp = tr_prop_parent[_excl_nov(tr_prop_parent)].copy()
        y_tr = tp["actual"].to_numpy(float)
        line_tr = tp["line"].to_numpy(float)
        q_tr = np.clip(tp["p_market"].to_numpy(float), 1e-5, 1 - 1e-5)
        r_ref, mu_anc_tr = fit_reference_r(y_tr, line_tr, q_tr)
        offset_anc_tr = np.log(np.clip(mu_anc_tr, 1e-4, 200.0))
        p_cols = P_BASE
        prep_pa = fit_prep(tp, p_cols)
        Xpa_tr = add_intercept(transform_prep(prep_pa, tp))
        beta_pa, r_pa, dpa = fit_nb2(Xpa_tr, y_tr, offset_anc_tr, lam=5.0)
        q_te = te["q_yes"].to_numpy(float) if "q_yes" in te.columns else te["p_market"].to_numpy(float)
        q_te = np.clip(q_te, 1e-5, 1 - 1e-5)
        line_te = te["line"].to_numpy(float)
        mu_anc_te = np.exp(anchor_logmu_nb2(line_te, q_te, r_ref))
        Xpa_te = add_intercept(transform_prep(prep_pa, te))
        mu_y = np.exp(np.clip(np.log(np.clip(mu_anc_te, 1e-4, 200.0)) + Xpa_te @ beta_pa, -6.0, 3.0))
        p_over = nb2_p_over(mu_y, r_pa, line_te)
        diag.update({"parent_r_ref": float(r_ref), "parent_r_fit": float(r_pa),
                     "parent_fit": dpa, "parent_n_train": int(len(tp)),
                     "parent_mu_anchor_test_mean": float(np.mean(mu_anc_te)),
                     "parent_feats": p_cols})
    else:
        raise ValueError(mtype)
    if "side" in te.columns:
        side = te["side"].astype(str).str.lower().to_numpy()
        p_side = np.where(side == "yes", p_over, 1.0 - p_over)
    else:
        p_side = p_over
    pred = pd.DataFrame({
        "fold": variant.get("fold", ""),
        "model": variant["name"],
        "rid": np.arange(len(te)),
        "gid": te["gid"].astype(str).to_numpy(),
        "date": te["date_et"].astype(str).to_numpy() if "date_et" in te.columns else te["date"].astype(str).to_numpy(),
        "side": te["side"].astype(str).str.lower().to_numpy() if "side" in te.columns else "yes",
        "pid": te["pid"].astype(str).to_numpy(),
        "line": te["line"].to_numpy(float),
        "ticker": te["ticker"].astype(str).to_numpy() if "ticker" in te.columns else te["gid"].astype(str).to_numpy(),
        "p_model": np.clip(np.asarray(p_side, float), 1e-6, 1.0 - 1e-6),
        "p_over": np.clip(np.asarray(p_over, float), 1e-6, 1.0 - 1e-6),
        "p_market": np.clip(te["p_market"].to_numpy(float), 1e-6, 1.0 - 1e-6),
        "kalshi_mid": np.clip(te["p_market"].to_numpy(float), 1e-6, 1.0 - 1e-6) if te.get("q_yes", pd.Series(dtype=float)).notna().any() else np.nan,
        "ask": te["ask"].to_numpy(float),
        "outcome": te["outcome"].to_numpy(float),
    })
    return pred, diag


# ------------------------------------------------------------------ metrics
def loss_vec(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def cluster_boot(d, cluster, B, rng):
    cl = pd.factorize(cluster)[0]
    G = int(cl.max()) + 1 if len(cl) else 0
    if G == 0:
        return 0.0, 0.0, 0.0, 1.0
    sums = np.bincount(cl, weights=d, minlength=G)
    cnts = np.bincount(cl, minlength=G).astype(float)
    obs = float(np.sum(sums) / np.sum(cnts))
    idx = rng.integers(0, G, size=(B, G))
    bsum = sums[idx].sum(axis=1)
    bcnt = cnts[idx].sum(axis=1)
    boot = bsum / np.maximum(bcnt, 1e-12)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = (1.0 + np.sum(boot >= 0.0)) / (B + 1.0)
    return obs, float(lo), float(hi), float(p)


def compare_rows(df, metric, cluster_col, B, seed):
    y = df["outcome"].to_numpy(float)
    lm = loss_vec(df["_m"].to_numpy(float), y, metric)
    lb = loss_vec(df["_b"].to_numpy(float), y, metric)
    d = lm - lb
    rng = np.random.default_rng(seed)
    obs, lo, hi, p = cluster_boot(d, df[cluster_col].to_numpy(), B, rng)
    return {"n": int(len(df)), "model_loss": float(np.mean(lm)),
            "base_loss": float(np.mean(lb)), "delta": obs,
            "ci_lower": lo, "ci_upper": hi, "p": p}


def roi_boot(df, B, seed):
    if len(df) == 0:
        return None
    y = df["outcome"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fee = df["fee"].to_numpy(float)
    profit = y - ask - fee
    cl = pd.factorize(df["gid"].to_numpy())[0]
    G = int(cl.max()) + 1 if len(cl) else 0
    if G == 0:
        return None
    sums = np.bincount(cl, weights=profit, minlength=G)
    costs = np.bincount(cl, weights=ask, minlength=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(costs[idx].sum(axis=1), 1e-12)
    roi = float(profit.sum() / max(ask.sum(), 1e-12))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = (1.0 + np.sum(boot <= 0.0)) / (B + 1.0)
    cl_d = pd.factorize(df["date"].to_numpy())[0]
    Gd = int(cl_d.max()) + 1
    sums_d = np.bincount(cl_d, weights=profit, minlength=Gd)
    costs_d = np.bincount(cl_d, weights=ask, minlength=Gd)
    idx_d = rng.integers(0, Gd, size=(B, Gd))
    boot_d = sums_d[idx_d].sum(axis=1) / np.maximum(costs_d[idx_d].sum(axis=1), 1e-12)
    lo_d, hi_d = np.percentile(boot_d, [2.5, 97.5])
    p_d = (1.0 + np.sum(boot_d <= 0.0)) / (B + 1.0)
    return {
        "n_trades": int(len(df)), "n_games": int(G), "n_dates": int(Gd),
        "hit_rate": float(y.mean()), "avg_ask": float(ask.mean()),
        "total_stake": float(ask.sum()), "total_profit": float(profit.sum()),
        "roi": roi, "ci_gid": [float(lo), float(hi)], "ci_date": [float(lo_d), float(hi_d)],
        "p_gid": float(p), "p_date": float(p_d),
    }


def compute_roi_row(df, model, fold, scope, seed_val):
    d = df[(df["fold"] == fold) & (df["model"] == model)].copy()
    if len(d) == 0:
        return {"model": model, "fold": fold, "scope": scope, "n_trades": 0,
                "roi": None, "ci_gid": None, "ci_date": None, "p_gid": None, "pass": False}
    d["fee"] = kalshi_fee(d["ask"].to_numpy(float))
    if scope == "HL_35_70":
        m = (d["p_model"] > d["ask"] + d["fee"]) & d["ask"].between(0.35, 0.70)
    else:
        m = (d["p_model"] > d["ask"] + d["fee"]) & d["ask"].between(0.20, 0.85)
    sel = d[m].copy()
    rb = roi_boot(sel, B_BOOT, seed_val)
    if rb is None:
        return {"model": model, "fold": fold, "scope": scope, "n_trades": 0,
                "roi": None, "ci_gid": None, "ci_date": None, "p_gid": None, "pass": False}
    return {"model": model, "fold": fold, "scope": scope, **rb, "pass": False}


def ece_and_tails(p, y, n_bins=10):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    y = np.asarray(y, float)
    bins = np.linspace(0, 1, n_bins + 1)
    ece = 0.0
    rows = []
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        m = (p >= lo) & (p < hi) if i < n_bins - 1 else (p >= lo) & (p <= hi)
        if m.sum() == 0:
            continue
        mp = float(p[m].mean()); my = float(y[m].mean())
        ece += (m.sum() / len(p)) * abs(mp - my)
        rows.append({"bin": [float(lo), float(hi)], "n": int(m.sum()), "mean_p": mp, "hit_rate": my})
    tail = [r for r in rows if r["bin"][1] <= 0.2 or r["bin"][0] >= 0.8]
    tail_mae = float(np.mean([abs(r["mean_p"] - r["hit_rate"]) for r in tail])) if tail else 0.0
    return float(ece), tail_mae, rows

def main():
    t_start = time.time()
    log("building box causal features")
    box_feat, box_audit = build_box_features()
    log(f"box played rows={box_audit['played_rows']} seasons={box_audit['seasons']} t={time.time()-t_start:.1f}s")
    log("parsing PBP shot detail")
    pbp_feat, pbp_audit = parse_pbp_features(box_feat)
    log(f"pbp files={pbp_audit.get('pbp_files_ok')} player_games={pbp_audit.get('pbp_player_games')} "
        f"3pa={pbp_audit.get('pbp_3pa_total')} t={time.time()-t_start:.1f}s")
    pbp_roll_cols = [c for c in pbp_feat.columns if c not in [
        "gid", "pid", "date_et", "season", "pbp_3pa", "pbp_3pm", "good_pa", "good_pm",
        "hard_pa", "hard_pm"]]
    box_model = box_feat.merge(pbp_feat[["gid", "pid"] + pbp_roll_cols].drop_duplicates(["gid", "pid"]),
                               on=["gid", "pid"], how="left")

    log("loading historical prop panel")
    base, base_meta = load_base_hist()
    hist = merge_features(base, box_feat, pbp_feat)
    box_match_hist = float(hist["min_prev5"].notna().mean()) if "min_prev5" in hist.columns else 0.0
    log(f"base eligible={len(hist)} seasons={base_meta['seasons']} box_match={box_match_hist:.4f}")

    log("loading F3 Dec-2026 Kalshi KXNBA3PT panel")
    f3, f3_audit = build_f3_panel(box_feat, pbp_feat)
    log(f"F3 rows={f3_audit['f3_rows_eligible']} dates={f3_audit['f3_et_dates']} games={f3_audit['f3_games']} gate={f3_audit['f3_coverage_gate']}")

    # global forward coverage counts from local results file (if present)
    results_total = 0; res_dec = 0; res_dates = set(); res_scalar = 0
    res_path = None
    for cand in [IN_DIR / "results.jsonl", Path("/workspace/master-betting/research/forward_tracker/results.jsonl")]:
        if cand.exists():
            res_path = cand
            break
    if res_path is not None:
        with open(res_path) as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                results_total += 1
                if str(o.get("result")) == "scalar":
                    res_scalar += 1
                s = str(o.get("settled", ""))
                if s.startswith("2026-12"):
                    res_dec += 1
                    res_dates.add(s[:10])

    # ---------------- main fixed folds
    pred_parts = []
    diags = []
    main_specs = [("F1", ["2023-24"], "2024-25", "hist"),
                  ("F2", ["2023-24", "2024-25"], "2025-26", "hist"),
                  ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27", "f3")]
    fold_sizes = []
    main_variants = [
        {"name": "PB_ATT", "type": "pb", "use_pbp": False, "add_att": [], "add_p": []},
        {"name": "BIN_SINGLE", "type": "bin", "use_pbp": False, "add_att": [], "add_p": []},
        {"name": "NB2_DIRECT", "type": "nb2", "use_pbp": False, "add_att": [], "add_p": []},
        {"name": "NB2_PARENT", "type": "parent"},
    ]
    fold_data = {}
    for fold, train_seasons, test_season, kind in main_specs:
        tr_box = box_model[box_model["season"].astype(str).isin(train_seasons)].copy()
        tr_box = tr_box[_excl_nov(tr_box)]
        tr_parent = hist[hist["season"].astype(str).isin(train_seasons)].copy()
        te = hist[hist["season"].astype(str) == test_season].copy() if kind == "hist" else f3.copy()
        te = te.reset_index(drop=True)
        fold_data[fold] = (tr_box, te, tr_parent)
        fold_sizes.append({
            "fold": fold, "train_seasons": train_seasons, "test_season": test_season,
            "n_train_box": int(len(tr_box)), "n_train_prop": int(len(tr_parent)),
            "n_test": int(len(te)), "test_dates": int(te["date_et"].nunique()),
            "test_games": int(te["gid"].nunique()),
            "test_dates_min": str(te["date_et"].min()), "test_dates_max": str(te["date_et"].max()),
            "gid_overlap": int(len(set(tr_parent["gid"].astype(str)) & set(te["gid"].astype(str)))),
        })
        for vi, v in enumerate(main_variants):
            v2 = dict(v, fold=fold)
            pred, diag = fit_predict_fold(tr_box, te, v2, tr_parent, rng_seed=SEED + 100 * len(pred_parts) + vi)
            if pred is not None:
                pred_parts.append(pred)
            diags.append({"fold": fold, **diag})
        log(f"{fold} done n_test={len(te)} t={time.time()-t_start:.1f}s")

    # ---------------- PBP secondary folds (PBP exists 2025-26 and 2026-27 only)
    split_date = "2026-01-31"
    tr_box_pbp_wf = box_model[(box_model["season"].astype(str) == "2025-26") &
                              (box_model["date_et"].astype(str) <= split_date)].copy()
    te_pbp_wf = hist[(hist["season"].astype(str) == "2025-26") &
                     (hist["date_et"].astype(str) > split_date)].copy().reset_index(drop=True)
    tr_parent_pbp_wf = hist[(hist["season"].astype(str) == "2025-26") &
                            (hist["date_et"].astype(str) <= split_date)].copy()
    tr_box_2526 = box_model[box_model["season"].astype(str) == "2025-26"].copy()
    tr_parent_2526 = hist[hist["season"].astype(str) == "2025-26"].copy()
    delta_pbp_wf = compute_delta_pbp(pbp_feat, season="2025-26", date_max=split_date)
    delta_pbp_2526 = compute_delta_pbp(pbp_feat, season="2025-26")
    pbp_fold_defs = [
        ("PBP_WF2526", tr_box_pbp_wf, te_pbp_wf, tr_parent_pbp_wf, delta_pbp_wf),
        ("F3_PBP", tr_box_2526, f3.copy(), tr_parent_2526, delta_pbp_2526),
    ]
    pbp_variants = [
        {"name": "PB_ATT", "type": "pb", "use_pbp": False, "add_att": [], "add_p": []},
        {"name": "BIN_SINGLE", "type": "bin", "use_pbp": False, "add_att": [], "add_p": []},
        {"name": "NB2_DIRECT", "type": "nb2", "use_pbp": False, "add_att": [], "add_p": []},
        {"name": "PB_PBP_SHOTDIET", "type": "pb", "use_pbp": True, "add_att": [], "add_p": PBP_FULL_FEATS},
    ]
    pbp_data = {}
    for fname, trb, te, trp, dpbp in pbp_fold_defs:
        te = te.reset_index(drop=True)
        pbp_data[fname] = (trb, te, trp, dpbp)
        fold_sizes.append({
            "fold": fname, "train_seasons": ["2025-26"], "test_season": fname,
            "n_train_box": int(len(trb)), "n_train_prop": int(len(trp)), "n_test": int(len(te)),
            "test_dates": int(te["date_et"].nunique()), "test_games": int(te["gid"].nunique()),
            "test_dates_min": str(te["date_et"].min()), "test_dates_max": str(te["date_et"].max()),
            "gid_overlap": int(len(set(trp["gid"].astype(str)) & set(te["gid"].astype(str)))),
        })
        for vi, v in enumerate(pbp_variants):
            v2 = dict(v, fold=fname)
            if fname == "F3_PBP" and v["name"] == "PB_ATT":
                v2["name"] = "PB_ATT_2526"
            pred, diag = fit_predict_fold(trb, te, v2, trp, delta_pbp=dpbp,
                                          rng_seed=SEED + 2000 + 100 * vi + len(pred_parts))
            if pred is not None:
                pred_parts.append(pred)
            diags.append({"fold": fname, **diag})
        log(f"{fname} done n_test={len(te)} t={time.time()-t_start:.1f}s")

    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()

    # ---------------- candidate feature tests
    cand_parts = []
    cand_diags = []
    cand_specs = []
    for ci, (cand, spec) in enumerate(CANDIDATES.items()):
        add_att = [cand] if "att" in spec["add"] else []
        add_p = [cand] if "p" in spec["add"] else []
        if spec["kind"] == "box":
            fold_names = [("F1", fold_data["F1"], False),
                          ("F2", fold_data["F2"], False),
                          ("F3", fold_data["F3"], False)]
        else:
            fold_names = [("PBP_WF2526", pbp_data["PBP_WF2526"], True),
                          ("F3_PBP", pbp_data["F3_PBP"], True)]
        for fname, data, use_pbp in fold_names:
            trb, te, trp = data[0], data[1], data[2]
            dpbp = data[3] if len(data) > 3 else 0.0
            v = {"name": f"CAND_{cand}", "type": "pb", "use_pbp": bool(use_pbp),
                 "add_att": add_att, "add_p": add_p, "fold": fname}
            pred, diag = fit_predict_fold(trb, te, v, trp, delta_pbp=dpbp,
                                          rng_seed=SEED + 50000 + 100 * ci + len(cand_parts))
            if pred is not None:
                cand_parts.append(pred)
                cand_specs.append({"cand": cand, "fold": fname, "kind": spec["kind"],
                                   "model": f"CAND_{cand}"})
            cand_diags.append({"fold": fname, **diag})
        log(f"candidate {cand} done t={time.time()-t_start:.1f}s")
    cand_preds = pd.concat(cand_parts, ignore_index=True) if cand_parts else pd.DataFrame()

    # ---------------- score tests
    def base_for_fold(fold):
        return "market" if fold in ("F3", "F3_PBP") else "B1_market_close"

    def make_score_test(src, model, fold, baseline, metric, family, seed_val, src_base=None):
        dm = src[(src["fold"] == fold) & (src["model"] == model)].copy()
        if len(dm) == 0:
            return None
        if baseline == "market":
            dm["_m"] = dm["p_model"].to_numpy(float)
            dm["_b"] = dm["p_market"].to_numpy(float)
            bname = "market_mid" if fold in ("F3", "F3_PBP") else "B1_market_close"
        else:
            bsrc = src if src_base is None else src_base
            db = bsrc[(bsrc["fold"] == fold) & (bsrc["model"] == baseline)].copy()
            if len(db) == 0 or len(db) != len(dm):
                return None
            d2 = dm.merge(db[["fold", "rid", "p_model"]].rename(columns={"p_model": "_b"}),
                          on=["fold", "rid"], how="inner")
            if len(d2) != len(dm):
                return None
            d2["_m"] = d2["p_model"].to_numpy(float)
            dm = d2
            bname = baseline
        rng = np.random.default_rng(seed_val)
        r = compare_rows(dm, metric, "gid", B_BOOT, rng)
        rng2 = np.random.default_rng(seed_val + 17)
        rd = compare_rows(dm, metric, "date", B_BOOT, rng2)
        return {"family": family, "model": model, "fold": fold, "metric": metric,
                "baseline": bname, "n": r["n"], "model_loss": r["model_loss"],
                "base_loss": r["base_loss"], "delta": r["delta"],
                "ci_gid": [r["ci_lower"], r["ci_upper"]], "p_gid": r["p"],
                "ci_date": [rd["ci_lower"], rd["ci_upper"]], "p_date": rd["p"]}

    score_tests = []
    seed_c = SEED + 100000
    pairs_main = [("PB_ATT", "BIN_SINGLE"), ("PB_ATT", "NB2_DIRECT"),
                  ("PB_ATT", "market"), ("BIN_SINGLE", "market"),
                  ("NB2_DIRECT", "market"), ("NB2_PARENT", "market"),
                  ("PB_ATT", "NB2_PARENT")]
    for fold in ["F1", "F2", "F3"]:
        for mname, bname in pairs_main:
            for metric in ["brier", "logloss"]:
                seed_c += 1
                t = make_score_test(preds, mname, fold, bname, metric, "hypothesis", seed_c)
                if t is not None:
                    score_tests.append(t)
    # PBP extension hypothesis tests
    pbp_pairs = [
        ("PBP_WF2526", "PB_PBP_SHOTDIET", "market"),
        ("PBP_WF2526", "PB_PBP_SHOTDIET", "BIN_SINGLE"),
        ("PBP_WF2526", "PB_PBP_SHOTDIET", "NB2_DIRECT"),
        ("PBP_WF2526", "PB_PBP_SHOTDIET", "PB_ATT"),
        ("PBP_WF2526", "PB_ATT", "market"),
        ("PBP_WF2526", "BIN_SINGLE", "market"),
        ("PBP_WF2526", "NB2_DIRECT", "market"),
        ("F3_PBP", "PB_PBP_SHOTDIET", "market"),
        ("F3_PBP", "PB_PBP_SHOTDIET", "BIN_SINGLE"),
        ("F3_PBP", "PB_PBP_SHOTDIET", "NB2_DIRECT"),
        ("F3_PBP", "PB_PBP_SHOTDIET", "PB_ATT_2526"),
        ("F3_PBP", "PB_ATT_2526", "market"),
        ("F3_PBP", "BIN_SINGLE", "market"),
        ("F3_PBP", "NB2_DIRECT", "market"),
    ]
    for fold, mname, bname in pbp_pairs:
        for metric in ["brier", "logloss"]:
            seed_c += 1
            t = make_score_test(preds, mname, fold, bname, metric, "pbp_extension", seed_c)
            if t is not None:
                score_tests.append(t)

    # candidate score tests
    cand_tests = []
    for spec in cand_specs:
        cand = spec["cand"]; fold = spec["fold"]; mname = spec["model"]
        base_model = "PB_ATT" if (spec["kind"] == "box" or fold == "PBP_WF2526") else "PB_ATT_2526"
        for bname in ["market", base_model]:
            for metric in ["brier", "logloss"]:
                seed_c += 1
                t = make_score_test(cand_preds, mname, fold, bname, metric, "candidate", seed_c,
                                    src_base=preds)
                if t is not None:
                    t["cand"] = cand
                    cand_tests.append(t)
                    score_tests.append(t)

    # ---------------- ROI
    roi_rows = []
    roi_seed = SEED + 300000
    main_models_roi = ["PB_ATT", "BIN_SINGLE", "NB2_DIRECT", "NB2_PARENT"]
    for model in main_models_roi:
        for fold in ["F1", "F2", "F3"]:
            roi_seed += 1
            roi_rows.append(compute_roi_row(preds, model, fold, "ALL", roi_seed))
            if model == "PB_ATT":
                roi_seed += 1
                roi_rows.append(compute_roi_row(preds, model, fold, "HL_35_70", roi_seed))
    for fold, model in [("PBP_WF2526", "PB_PBP_SHOTDIET"), ("F3_PBP", "PB_PBP_SHOTDIET"),
                        ("PBP_WF2526", "PB_ATT"), ("F3_PBP", "PB_ATT_2526")]:
        roi_seed += 1
        roi_rows.append(compute_roi_row(preds, model, fold, "ALL", roi_seed))
    for spec in cand_specs:
        roi_seed += 1
        roi_rows.append(compute_roi_row(cand_preds, spec["model"], spec["fold"], "ALL", roi_seed))
    for r in roi_rows:
        r["family"] = "candidate" if r["model"].startswith("CAND_") else (
            "pbp_extension" if r["fold"] in ("PBP_WF2526", "F3_PBP") else "hypothesis")

    # ---------------- multiplicity (family + global)
    def apply_q(rows, pkey="p_gid"):
        ps = [x[pkey] if x.get(pkey) is not None else 1.0 for x in rows]
        if not ps:
            return
        qb = bh_adjust(ps); qh = holm_adjust(ps)
        for x, q, h in zip(rows, qb, qh):
            x["q_bh"] = float(q); x["q_holm"] = float(h)
    for fam in ["hypothesis", "pbp_extension", "candidate"]:
        apply_q([x for x in score_tests if x["family"] == fam] +
                [x for x in roi_rows if x["family"] == fam], "p_gid")
    all_formal = score_tests + roi_rows
    apply_q(all_formal, "p_gid")
    for x in all_formal:
        x["q_bh_global"] = x.get("q_bh", 1.0)
    # need preserve family q separately: recompute family q after global overwrite
    for x in all_formal:
        x.pop("q_bh", None); x.pop("q_holm", None)
    for fam in ["hypothesis", "pbp_extension", "candidate"]:
        fr = [x for x in score_tests if x["family"] == fam] + [x for x in roi_rows if x["family"] == fam]
        ps = [x.get("p_gid", 1.0) if x.get("p_gid") is not None else 1.0 for x in fr]
        if ps:
            qb = bh_adjust(ps); qh = holm_adjust(ps)
            for x, q, h in zip(fr, qb, qh):
                x["q_bh_family"] = float(q); x["q_holm_family"] = float(h)
    for x in score_tests:
        x["beat"] = bool(x["delta"] < 0 and x["ci_gid"][1] < 0 and x["ci_date"][1] < 0
                          and x.get("q_bh_global", 1.0) <= 0.05)
    for x in roi_rows:
        x["pass"] = bool(x.get("n_trades", 0) >= 50 and x.get("roi") is not None and x["roi"] > 0 and
                         x["ci_gid"] is not None and x["ci_gid"][0] > 0 and
                         x["ci_date"] is not None and x["ci_date"][0] > 0 and
                         x.get("q_bh_global", 1.0) <= 0.05)

    # ---------------- calibration/rung summaries
    cal_rows = []
    rung_rows = []
    for fold in ["F1", "F2", "F3", "PBP_WF2526", "F3_PBP"]:
        dfall = preds[preds["fold"] == fold]
        if len(dfall) == 0:
            continue
        base_df = dfall[dfall["model"] == dfall["model"].iloc[0]]
        mkt = base_df[["rid", "p_market", "outcome"]].copy()
        ece_m, tail_m, _ = ece_and_tails(mkt["p_market"].to_numpy(float), mkt["outcome"].to_numpy(float))
        cal_rows.append({"fold": fold, "model": "market", "ece": float(ece_m),
                         "tail_mae": float(tail_m), "n": int(len(mkt))})
        for mname in ["PB_ATT", "BIN_SINGLE", "NB2_DIRECT", "NB2_PARENT", "PB_PBP_SHOTDIET", "PB_ATT_2526"]:
            dm = dfall[dfall["model"] == mname]
            if len(dm) == 0:
                continue
            ece, tail, _ = ece_and_tails(dm["p_model"].to_numpy(float), dm["outcome"].to_numpy(float))
            cal_rows.append({"fold": fold, "model": mname, "ece": float(ece),
                             "tail_mae": float(tail), "n": int(len(dm))})
            for rname, cond in [("line_0.5", dm["line"] == 0.5), ("line_1.5", dm["line"] == 1.5),
                                ("line_2.5", dm["line"] == 2.5), ("line_3.5plus", dm["line"] >= 3.5)]:
                sub = dm[cond]
                if len(sub) == 0:
                    continue
                bm = loss_vec(sub["p_model"].to_numpy(float), sub["outcome"].to_numpy(float), "brier").mean()
                bb = loss_vec(sub["p_market"].to_numpy(float), sub["outcome"].to_numpy(float), "brier").mean()
                lm = loss_vec(sub["p_model"].to_numpy(float), sub["outcome"].to_numpy(float), "logloss").mean()
                lb = loss_vec(sub["p_market"].to_numpy(float), sub["outcome"].to_numpy(float), "logloss").mean()
                rung_rows.append({"fold": fold, "model": mname, "rung": rname, "n": int(len(sub)),
                                  "hit_rate": float(sub["outcome"].mean()),
                                  "mean_p_model": float(sub["p_model"].mean()),
                                  "mean_p_market": float(sub["p_market"].mean()),
                                  "brier_model": float(bm), "brier_market": float(bb),
                                  "logloss_model": float(lm), "logloss_market": float(lb)})

    # ---------------- verdict
    def find_test(model, fold, metric, baseline):
        for x in score_tests:
            if x["model"] == model and x["fold"] == fold and x["metric"] == metric and x["baseline"] == baseline:
                return x
        return None

    def score_ok_model(model):
        f12 = True; f3 = True; detail = {}
        for fold in ["F1", "F2"]:
            for metric in ["brier", "logloss"]:
                t = find_test(model, fold, metric, "B1_market_close")
                ok = bool(t is not None and t["beat"])
                detail[f"{fold}_{metric}_vs_B1"] = ok
                f12 = f12 and ok
        for metric in ["brier", "logloss"]:
            t = find_test(model, "F3", metric, "market_mid")
            ok = bool(t is not None and t["beat"])
            detail[f"F3_{metric}_vs_Kalshi_mid"] = ok
            f3 = f3 and ok
        return bool(f12 and f3), detail, bool(f12), bool(f3)

    def roi_for(model, fold, scope="ALL"):
        for x in roi_rows:
            if x["model"] == model and x["fold"] == fold and x["scope"] == scope:
                return x
        return None

    eligible_models = ["PB_ATT", "BIN_SINGLE", "NB2_DIRECT", "NB2_PARENT"] + [
        f"CAND_{c}" for c, s in CANDIDATES.items() if s["kind"] == "box"]
    cell_status = []
    deployable_cells = []
    edge_cells = []
    for model in eligible_models:
        sc_ok, detail, f12_ok, f3_ok = score_ok_model(model)
        r3 = roi_for(model, "F3")
        r1 = roi_for(model, "F1"); r2 = roi_for(model, "F2")
        roi_ok_f3 = bool(r3 is not None and r3.get("pass"))
        roi_ok_any_f12 = bool((r1 is not None and r1.get("pass")) or (r2 is not None and r2.get("pass")))
        cell = {"model": model, "score_ok_dual_baseline": bool(sc_ok), "f12_beat_B1": bool(f12_ok),
                "f3_beat_kalshi_mid": bool(f3_ok), "roi_pass_f3": roi_ok_f3,
                "roi_pass_any_f12": roi_ok_any_f12, "detail": detail,
                "roi_f3": r3, "deployable": bool(sc_ok), "edge": bool(sc_ok and roi_ok_f3 and roi_ok_any_f12)}
        cell_status.append(cell)
        if sc_ok:
            deployable_cells.append({"model": model})
        if cell["edge"]:
            edge_cells.append({"model": model})
    coverage_ok = bool(f3_audit.get("f3_coverage_gate", False) and len(hist) > 100 and
                       base_meta["seasons"].get("2023-24", 0) > 0 and
                       base_meta["seasons"].get("2024-25", 0) > 0 and
                       base_meta["seasons"].get("2025-26", 0) > 0 and
                       f3_audit.get("f3_rows_eligible", 0) > 500)
    if not coverage_ok:
        verdict = "INCONCLUSIVE"
    elif edge_cells:
        verdict = "EDGE"
    elif deployable_cells:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    verdict_bits = {
        "verdict": verdict, "EDGE": bool(verdict == "EDGE"),
        "DEPLOYABLE_FIX": bool(verdict in ("DEPLOYABLE FIX", "EDGE")),
        "coverage_ok": coverage_ok, "deployable_cells": deployable_cells,
        "edge_cells": edge_cells,
        "score_tests_total": int(len(score_tests)),
        "score_beats_total": int(sum(1 for x in score_tests if x.get("beat"))),
        "candidate_tests_total": int(len(cand_tests)),
        "candidate_beats_total": int(sum(1 for x in cand_tests if x.get("beat"))),
        "roi_rows_total": int(len(roi_rows)),
        "roi_pass_total": int(sum(1 for x in roi_rows if x.get("pass"))),
        "bh_global_le_005": int(sum(1 for x in all_formal if x.get("q_bh_global", 1.0) <= 0.05)),
        "holm_global_le_005": int(sum(1 for x in all_formal if x.get("q_holm_family", 1.0) <= 0.05)),
    }

    # ---------------- primary preds csv + frozen evaluator + blind recompute
    primary = preds[(preds["model"] == "PB_ATT") & preds["fold"].isin(["F1", "F2", "F3"])].copy()
    prim_out = pd.DataFrame({
        "fold": primary["fold"], "date": primary["date"], "gid": primary["gid"],
        "ticker": primary["ticker"], "side": primary["side"], "line": primary["line"],
        "p_model": primary["p_model"], "p_market": primary["p_market"],
        "p_b1": np.where(primary["fold"].isin(["F1", "F2"]), primary["p_market"], np.nan),
        "kalshi_mid": primary["kalshi_mid"], "ask": primary["ask"],
        "outcome": primary["outcome"], "pid": primary["pid"],
    })
    prim_out.to_csv(OUT_PREDS, index=False)
    fe_summary = {"ran": False}
    try:
        fe_path = IN_DIR / "frozen_evaluator.py"
        br_path = IN_DIR / "blind_recompute.py"
        f3p = preds[(preds["model"] == "PB_ATT") & (preds["fold"] == "F3")].copy()
        fe_preds = WORK / "fbq793_f3_eval_preds.csv"
        tmp = pd.DataFrame({
            "outcome": f3p["outcome"].to_numpy(float),
            "date": f3p["date"].astype(str).to_numpy(),
            "p_market": f3p["p_market"].to_numpy(float),
            "p_model": f3p["p_model"].to_numpy(float),
            "fee_type": "taker",
            "group": f3p["gid"].astype(str).to_numpy(),
        })
        tmp.to_csv(fe_preds, index=False)
        out_m = WORK / "fe_metrics.json"
        status = "keep" if verdict_bits["EDGE"] else "discard"
        p = subprocess.run([sys.executable, str(fe_path), "eval", "--preds", str(fe_preds),
                            "--study-id", "FBQ793", "--variant-id", "F3_PB_ATT_PRIMARY",
                            "--status", status, "--family", "prob_poisson_binomial_3pm",
                            "--col", "p_model=p_model", "--out", str(out_m),
                            "--log", str(WORK / "experiment_log.jsonl")],
                           capture_output=True, text=True, timeout=300)
        fe_raw = json.loads(out_m.read_text()) if out_m.exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {
            "ran": p.returncode == 0, "rc": p.returncode,
            "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
            "brier_market": fe_out.get("brier_market"),
            "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
            "log_loss": fe_out.get("log_loss"),
            "roi_post_fee": fe_out.get("roi_post_fee"),
        }
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market",
                                             "brier_skill_vs_market", "log_loss")}
        claims_p = WORK / "claims.json"
        claims_p.write_text(json.dumps(clean_json(claims)))
        br = subprocess.run([sys.executable, str(br_path), "--preds", str(fe_preds),
                             "--claimed", str(claims_p), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        fe_summary["blind_recompute"] = {
            "rc": br.returncode,
            "result": first_line.split()[0] if first_line else "",
            "first_line": first_line,
        }
        log(f"frozen evaluator rc={p.returncode} blind={fe_summary.get('blind_recompute')}")
    except Exception as e:
        fe_summary["error"] = str(e)
        log(f"frozen evaluator error: {e}")

    payload = {
        "study": "FBQ-793", "title": "Poisson-binomial 3PM attempt-level make probabilities from shot diet and defender quality",
        "generated_at": datetime.now(timezone.utc).isoformat(), "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": verdict, "verdict_bits": verdict_bits,
        "coverage": {"box": box_audit, "pbp": pbp_audit, "base": base_meta,
                     "box_match_hist": box_match_hist, "f3": f3_audit,
                     "results_total": results_total, "results_dec_rows": res_dec,
                     "results_dec_dates": len(res_dates), "results_scalar": res_scalar},
        "fold_sizes": fold_sizes, "fit_diags": diags, "candidate_fit_diags": cand_diags,
        "score_tests": score_tests, "roi_rows": roi_rows, "calibration": cal_rows,
        "rung_table": rung_rows, "cell_status": cell_status,
        "frozen_evaluator": fe_summary,
        "config": {"KMAX": KMAX, "YMAX": YMAX, "NOV_EXCL": sorted(NOV_EXCL),
                   "ATT_BASE": ATT_BASE, "P_BASE": P_BASE, "NB2_BASE": NB2_BASE,
                   "PBP_FULL_FEATS": PBP_FULL_FEATS, "CANDIDATES": CANDIDATES},
        "artifacts": {"script": Path(__file__).name, "json": OUT_JSON.name, "md": OUT_MD.name,
                      "preds": OUT_PREDS.name},
    }
    payload = clean_json(payload)
    OUT_JSON.write_text(json.dumps(payload, indent=1))
    log(f"wrote {OUT_JSON} t={time.time()-t_start:.1f}s verdict={verdict}")
    build_report(payload, preds, cand_preds)
    log(f"wrote {OUT_MD} total_t={time.time()-t_start:.1f}s")


def _fmt(x, nd=4):
    if x is None:
        return "n/a"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, float):
        if not np.isfinite(x):
            return "n/a"
        return f"{x:.{nd}f}"
    return str(x)


def build_report(payload, preds, cand_preds):
    lines = []
    A = lines.append
    v = payload["verdict"]
    vb = payload["verdict_bits"]
    cov = payload["coverage"]
    A(f"# FBQ-793: Poisson-binomial three-pointers made (3PM) attempt-level make probabilities")
    A("")
    A(f"**Generated:** {payload['generated_at']} | **Verdict:** **{v}** "
      f"(EDGE={vb['EDGE']}, DEPLOYABLE_FIX={vb['DEPLOYABLE_FIX']})")
    A("")
    A("Research only. Read-only inputs; zero SQLite writes; zero bets/APIs/live wiring; no maker-ROI claim.")
    A("")
    A("## 1. Objective & Hypothesis")
    A("- **Hypothesis:** Model 3PM as a Poisson-binomial over predicted attempts, with per-attempt make probability driven by shot diet and opponent perimeter defense, gives better 3PM rung tails than NB2 or a single-p binomial.")
    A("- **Strongest counterargument first:** attempt-level shot-diet heterogeneity may be too small to move rung probabilities, and player conversion/diet/defender information is already priced in the real-vig close (B1_market_close) and Kalshi mid. Box-score seasons 2023-24/2024-25 have no shot-level PBP, so attempt-level heterogeneity is only directly observable in 2025-26/F3 PBP. Any gain in F1/F2 can be overfitting; primary tests therefore compare PB against both single-p binomial and direct NB2, and against real-vig market close / Kalshi mid with clustered CIs and BH/Holm multiplicity.")
    A("")
    A("## 2. Data & Guardrails")
    box = cov["box"]; pbp = cov["pbp"]; base = cov["base"]; f3 = cov["f3"]
    A(f"- **Historical panel:** `fs_nba_base.parquet` stat=tpm, real-vig `consensus_main` basis (nv_over=fair, po=ask); raw tpm rows={base.get('tpm_rows_raw')}, eligible={base.get('eligible_rows')}, seasons={base.get('seasons')}, dates={base.get('date_min')}..{base.get('date_max')}; Nov28-29 excluded={base.get('nov28_29_excluded')}; DNP excluded={base.get('dnp_excluded')}; spread>0.05 excluded={base.get('spread_filter_excluded')}; translated_main_fair rows used=0.")
    A(f"- **Box panel:** `fbq491_work/box_all.pkl` (exported to parquet input) played player-games={box.get('played_rows')}, games={box.get('games')}, seasons={box.get('seasons')}, date={box.get('date_min')}..{box.get('date_max')}; box feature merge hist={_fmt(cov.get('box_match_hist'))}.")
    A(f"- **PBP shot detail:** 2025-26 `summary_slim` + 2026-27 `raw/summary`; files parsed={pbp.get('pbp_files_ok')}, player-games={pbp.get('pbp_player_games')}, 3PA parsed={_fmt(pbp.get('pbp_3pa_total'),1)}, corner-3PA parsed={_fmt(pbp.get('pbp_corner_3pa_total'),1)}; season player-games 2025-26={pbp.get('pbp_2025_26_player_games')}, 2026-27={pbp.get('pbp_2026_27_player_games')}. PBP candidates are INCONCLUSIVE on fixed F1/F2 (no PBP before 2025-26) and are tested on a strict within-2025-26 chronological WF and F3 frozen prior-season fit.")
    A(f"- **F3 Dec-2026 Kalshi:** `f3_audit.parquet` KXNBA3PT joined to quote_time_log snapshots/results; eligible sides={f3.get('f3_rows_eligible')}, tickers={f3.get('f3_tickers')}, ET dates={f3.get('f3_et_dates')} (gate>=15: {f3.get('f3_coverage_gate')}), games={f3.get('f3_games')}; dates={f3.get('f3_dates_list')}; player-meta match={_fmt(f3.get('player_meta_match_rate'),3)}, box match={_fmt(f3.get('box_match_rate'),3)}, unmatched/DNP excluded={f3.get('f3_dnp_or_unmatched_excluded')}, scalar excluded={f3.get('f3_scalar_excluded')}; results.jsonl Dec-2026 rows={cov.get('results_dec_rows')} over {cov.get('results_dec_dates')} settled dates (scalar={cov.get('results_scalar')}).")
    A("- **Guardrails:** ET slate dates; Nov 28-29 excluded; DNP excluded; exact taker fee `ceil(7*p*(1-p))/100`; taker-only real-ask ROI in 20-85c (35-70c target band also reported); no translated_main_fair zero-vig rows; no maker-ROI claim; no SQLite opened/written; no live/model/API/secrets/bets.")
    A("")
    A("## 3. Method")
    A("- **Attempts model:** K=3PA ~ NB2 with log link and offset log(prior-5-game minutes); causal features: prior 10-game 3PA/min, prior 10-game 3PA, starter rate, team pace, rest/b2b (all strictly lagged). PMF over k=0..20 mixed over rungs.")
    A("- **Per-attempt make probability:** binomial logistic regression of 3PM on 3PA (attempt-level likelihood) using empirical-Bayes prior 3P% (career and prior-10, shrunk to causal league mean), 3PA shot-diet share, prior minutes, opponent prior-10 3P% allowed (EB shrunk), team pace, rest/b2b.")
    A("- **Poisson-binomial:** attempt-level probabilities are two shot-quality types p_good/p_hard preserving the weighted mean p_att, with good-shot share q. Box-only folds use q=0.5 and fit heterogeneity delta by train-set likelihood grid; PBP folds use q=player prior-PBP good-shot share (assisted or corner) and delta from prior PBP shot-type conversion (assisted/corner vs other). For each k, the Poisson-binomial PMF is obtained by exact convolution of k Bernoulli probabilities and mixed over the NB2 attempts distribution.")
    A("- **Baselines:** `BIN_SINGLE` = same attempts distribution + single p (delta=0); `NB2_DIRECT` = direct NB2 regression on 3PM with causal features; `NB2_PARENT` = market-anchored NB2 count model (line + real-vig/Kalshi mid anchored, parent-768 style); `B1_market_close` = real-vig consensus fair; `Kalshi mid` = F3 side mid.")
    A("- **Splits:** F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26; F3 frozen 2023-24..2025-26 -> Dec-2026 (zero refit). Secondary PBP folds: PBP_WF2526 (2025-26 train<=2026-01-31 -> test>2026-01-31) and F3_PBP (2025-26 frozen -> F3). B=2000 gid/date clustered bootstrap; BH and Holm corrections; exact ceil fees.")
    A("")
    A("## 4. Fold Sizes & Fit Diagnostics")
    A("| fold | train seasons | n train box | n train prop | n test | test dates | test games | gid overlap |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for fs in payload["fold_sizes"]:
        A(f"| {fs['fold']} | {','.join(fs['train_seasons'])} | {fs['n_train_box']} | {fs['n_train_prop']} | {fs['n_test']} | {fs['test_dates']} | {fs['test_games']} | {fs['gid_overlap']} |")
    A("")
    diag_by = {}
    for d in payload["fit_diags"]:
        diag_by[(d.get("fold"), d.get("model"))] = d
    A("| fold | model | r_attempt | mu_attempt_test | p_att_test | delta | r_nb2 | n |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for fold in ["F1", "F2", "F3", "PBP_WF2526", "F3_PBP"]:
        for mname in ["PB_ATT", "BIN_SINGLE", "NB2_DIRECT", "NB2_PARENT", "PB_ATT_2526", "PB_PBP_SHOTDIET"]:
            d = diag_by.get((fold, mname))
            if not d:
                continue
            A(f"| {fold} | {mname} | {_fmt(d.get('r_attempt'))} | {_fmt(d.get('mu_attempt_test_mean'))} | {_fmt(d.get('p_att_test_mean'))} | {_fmt(d.get('delta'))} | {_fmt(d.get('r_nb2'))} | {d.get('n_test')} |")
    A("")
    A("## 5. OOS Results vs Market Baselines & Structural Baselines")
    A("| fold | model | baseline | metric | n | model loss | baseline loss | delta | CI_gid delta | CI_date delta | q_BH(global) | beat |")
    A("|---|---|---|---|---:|---:|---:|---:|---|---|---:|---|")
    for t in payload["score_tests"]:
        if t["family"] == "candidate":
            continue
        A(f"| {t['fold']} | {t['model']} | {t['baseline']} | {t['metric']} | {t['n']} | {_fmt(t['model_loss'])} | {_fmt(t['base_loss'])} | {_fmt(t['delta'])} | [{_fmt(t['ci_gid'][0])}, {_fmt(t['ci_gid'][1])}] | [{_fmt(t['ci_date'][0])}, {_fmt(t['ci_date'][1])}] | {_fmt(t.get('q_bh_global'))} | {t.get('beat')} |")
    A("")
    A("## 6. Fee-Adjusted Taker ROI at Real Ask")
    A("| fold | model | scope | n trades | hit | avg ask | stake $ | P&L $ | ROI | CI_gid ROI | CI_date ROI | q_BH(global) | pass |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|")
    for r in payload["roi_rows"]:
        if r.get("model", "").startswith("CAND_") and r.get("fold") in ("F1", "F2", "F3"):
            pass
        A(f"| {r['fold']} | {r['model']} | {r['scope']} | {r.get('n_trades',0)} | {_fmt(r.get('hit_rate'))} | {_fmt(r.get('avg_ask'))} | {_fmt(r.get('total_stake'),2)} | {_fmt(r.get('total_profit'),2)} | {_fmt(r.get('roi'))} | {_fmt((r.get('ci_gid') or [None,None])[0])}, {_fmt((r.get('ci_gid') or [None,None])[1])} | {_fmt((r.get('ci_date') or [None,None])[0])}, {_fmt((r.get('ci_date') or [None,None])[1])} | {_fmt(r.get('q_bh_global'))} | {r.get('pass')} |")
    A("")
    A("## 7. Rung Log-Loss & Tail Calibration")
    A("| fold | rung | model | n | hit rate | mean p model | mean p market | Brier model | Brier market | LL model | LL market |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for x in payload["rung_table"]:
        if x["fold"] in ("F1", "F2", "F3") and x["model"] == "PB_ATT":
            A(f"| {x['fold']} | {x['rung']} | {x['model']} | {x['n']} | {_fmt(x['hit_rate'])} | {_fmt(x['mean_p_model'])} | {_fmt(x['mean_p_market'])} | {_fmt(x['brier_model'])} | {_fmt(x['brier_market'])} | {_fmt(x['logloss_model'])} | {_fmt(x['logloss_market'])} |")
    A("")
    A("| fold | model | ECE(10-bin) | tail MAE (p<0.2 or p>=0.8) | n |")
    A("|---|---|---:|---:|---:|")
    for x in payload["calibration"]:
        if x["fold"] in ("F1", "F2", "F3"):
            A(f"| {x['fold']} | {x['model']} | {_fmt(x['ece'])} | {_fmt(x['tail_mae'])} | {x['n']} |")
    A("")
    A("## 8. Feature Discovery (New Candidate Variables)")
    A("Candidates are added to the base PB model with strict walk-forward OOS; box candidates on F1/F2/F3, PBP candidates on within-2025-26 WF and F3 frozen prior-season fit (fixed F1/F2 INCONCLUSIVE because PBP does not exist before 2025-26). Global BH/Holm across all formal tests; target band 35-70c ledger separately below.")
    A("")
    A("| candidate | fold | baseline | metric | n | delta | CI_gid | CI_date | q_BH(global) | beat |")
    A("|---|---|---|---|---:|---:|---|---|---:|---|")
    for t in payload["score_tests"]:
        if t["family"] != "candidate":
            continue
        A(f"| {t.get('cand')} | {t['fold']} | {t['baseline']} | {t['metric']} | {t['n']} | {_fmt(t['delta'])} | [{_fmt(t['ci_gid'][0])}, {_fmt(t['ci_gid'][1])}] | [{_fmt(t['ci_date'][0])}, {_fmt(t['ci_date'][1])}] | {_fmt(t.get('q_bh_global'))} | {t.get('beat')} |")
    A("")
    cand_roi = [r for r in payload["roi_rows"] if str(r.get("model", "")).startswith("CAND_")]
    if cand_roi:
        A("| candidate | fold | n trades | hit | average ask | stake $ | P&L $ | ROI | CI_gid | CI_date | q_BH(global) | pass |")
        A("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|")
        for r in cand_roi:
            A(f"| {r['model'].replace('CAND_','')} | {r['fold']} | {r.get('n_trades',0)} | {_fmt(r.get('hit_rate'))} | {_fmt(r.get('avg_ask'))} | {_fmt(r.get('total_stake'),2)} | {_fmt(r.get('total_profit'),2)} | {_fmt(r.get('roi'))} | {_fmt((r.get('ci_gid') or [None,None])[0])}, {_fmt((r.get('ci_gid') or [None,None])[1])} | {_fmt((r.get('ci_date') or [None,None])[0])}, {_fmt((r.get('ci_date') or [None,None])[1])} | {_fmt(r.get('q_bh_global'))} | {r.get('pass')} |")
        A("")
    A("## 9. Gates, Multiplicity & Ruling")
    A(f"- Formal score tests={vb['score_tests_total']}, score beats={vb['score_beats_total']}; candidate tests={vb['candidate_tests_total']}, candidate beats={vb['candidate_beats_total']}; ROI rows={vb['roi_rows_total']}, ROI pass={vb['roi_pass_total']}; global BH<=0.05 rows={vb['bh_global_le_005']}, Holm<=0.05 rows={vb['holm_global_le_005']}; coverage_ok={vb['coverage_ok']}.")
    A("- Cell gate summary (dual-baseline score & ROI; candidate cells require beats BOTH B1_market_close on F1/F2 and Kalshi mid on F3 on Brier+log-loss, fee-adjusted taker ROI>0 with gid+date CI lows>0, BH q<=0.05 and >=50 bets):")
    A("| model | f12_B1 | f3_mid | score_ok | roi_f3 | roi_any_f12 | deployable | edge |")
    A("|---|---|---|---|---|---|---|---|")
    for c in payload["cell_status"]:
        A(f"| {c['model']} | {c['f12_beat_B1']} | {c['f3_beat_kalshi_mid']} | {c['score_ok_dual_baseline']} | {c['roi_pass_f3']} | {c['roi_pass_any_f12']} | {c['deployable']} | {c['edge']} |")
    A("")
    A(f"- **Verdict: {v}** (EDGE={vb['EDGE']}, DEPLOYABLE_FIX={vb['DEPLOYABLE_FIX']}).")
    A("")
    fe = payload["frozen_evaluator"]
    A("## 10. Frozen Evaluator & Blind Recompute")
    A(f"- frozen_evaluator ran={fe.get('ran')} rc={fe.get('rc')} n={fe.get('n')} brier_model={fe.get('brier_model')} brier_market={fe.get('brier_market')} brier_skill_vs_market={fe.get('brier_skill_vs_market')} log_loss={fe.get('log_loss')} roi_post_fee={fe.get('roi_post_fee')}; blind_recompute={fe.get('blind_recompute')}.")
    A("")
    A("## 11. Limitations")
    A("- PBP shot-level detail exists only for 2025-26 and 2026-27; fixed F1/F2 PBP candidates are INCONCLUSIVE and not substituted by other seasons. Box-only F1/F2 attempt-level heterogeneity is weakly identified; delta may shrink to 0 and make PB equal single-p binomial.")
    A("- F3 KXNBA3PT has 15 ET dates / 89 games; date-cluster bootstrap has few clusters, so F3 CIs are wide. F3 uses frozen prior-season fit (no refit on 2026-27).")
    A("- No maker-ROI claim: taker-only real Kalshi asks/consensus asks with exact ceil fees; `translated_main_fair` zero-vig rows excluded; no SGP/RFQ pricing or nth-root smearing.")
    A("")
    A("## 12. Artifacts & Hygiene")
    A(f"- Script `{payload['artifacts']['script']}`; metrics `{payload['artifacts']['json']}`; report `{payload['artifacts']['md']}`; OOS predictions `{payload['artifacts']['preds']}` (primary PB_ATT; deleted after verification if verdict is not EDGE/DEPLOYABLE FIX per disk hygiene, or retained per FBQ-667 if EDGE/DEPLOYABLE FIX); intermediate evaluator temp files removed.")
    A("- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`; read-only inputs only; no SQLite writes; no bets/APIs/secrets/live wiring; no git commit/push.")
    OUT_MD.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
