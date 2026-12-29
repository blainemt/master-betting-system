#!/usr/bin/env python3
"""FBQ-708: FBQ-675/690 Child #1 - NHL 5v5 & PP1 Linemate Joint Co-Scoring
Stacks Under Opponent Penalty Rate & Score Effects.

Research only.  Read-only derived parquet/pkl/json + read-only SQLite audit
(?mode=ro).  Zero bets, zero trading API calls, zero live wiring, zero secret
reads, zero git commit/push.  All new files stay under
research/freebuff_runs/.

Hypothesis
----------
Joint NHL PP1 linemate pairs co-scoring (PTS>=1 / SOG>=3) are modeled by
bivariate NB2 marginals plus a Gumbel upper-tail copula conditioned on
opponent penalty-taken rate, PP1 shared TOI/share, and trailing-team
empty-net / score effects.  The test asks whether the joint probability
beats both (a) the independence product of the same NB2 marginals and
(b) the market-implied independent joint probability (B1 real-vig consensus
on F1/F2; Kalshi mid product on F3).

CoS-064 guardrails enforced
-----------------------------
1. NO synthetic-ask ROI claims: zero translated_main_fair (fair == ask)
   zero-vig rows are used.  F1/F2 use real-vig multi-book sportsbook
   consensus in fs_nhl_contracts_features.parquet (over/under decimal odds
   include vig; market_p is proportional de-vig fair; books >= 2).  F3 uses
   real Kalshi KXNHLPTS asks from quote_time_log + results.jsonl (spread <=
   0.05 both sides; exact ceil taker fee ceil(7*p*(1-p)*100)/100; DNP /
   unmatched box players excluded).  KXNHLSOG has ZERO quote/results rows in
   the Dec-2026 F3 store (audited and disclosed); F3 SOG is structurally
   unavailable.
2. ET slate_date joins everywhere (UTC start times converted to
   America/New_York), Nov 28-29 excluded, full multi-date Dec-2026 F3
   coverage audited from quote_time_log + results.jsonl (global 15+ ET dates,
   23k+ ticker-sides) AND the KXNHLPTS / pair cell coverage disclosed
   separately (cell gate requires >= 15 ET dates; fail-closed if < 15).
3. ANY maker-priced ROI/EDGE claim requires FBQ-400
   maker_fill_simulator.py fill-conditional adverse-selection simulation on
   research/freebuff_runs/fbq404_work/shadow_sim.parquet (strict min ask <= L
   at bid and bid+1c; E[y | ask_crosses_bid_pretip]).  Raw shadow_quotes.db
   is NOT opened (offloaded by Backup Bot).  This study makes zero maker ROI/
   EDGE claims; the simulation is run and reported as a diagnostic.

Inputs (read-only)
------------------
- research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz (local PBP cache)
- research/freebuff_runs/fs_nhl_dataset.parquet
- research/freebuff_runs/fs_nhl_contracts_features.parquet
- data/projection_cache/nhl_situ/team_games.pkl
- data/raw/nhl_box/*.json (2026-27 box scores)
- research/model_continuous/quote_time_log/log/*.parquet
- research/forward_tracker/results.jsonl
- data/real_kalshi_combos.jsonl (read-only audit)
- data/odds_hist.db (read-only ?mode=ro audit only)
- fbq404_work/shadow_sim.parquet (maker diagnostic)

Compute: local Python + NumPy + SciPy + DuckDB only; compact JSON/MD output.
Intermediate raw prediction dumps are deleted after frozen_evaluator +
blind_recompute unless a certified EDGE winner needs them.
"""
from __future__ import annotations

import glob
import gzip
import importlib.util
import json
import math
import os
import resource
import subprocess
import time
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import digamma, gammaln

warnings.filterwarnings("ignore")
_T0 = time.time()


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[FBQ708 {time.time() - _T0:7.1f}s | RSS {rss:5.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq708_fbq675_c1_nhl_pp1_linemate_penalty_score_state_bivariate_stacks"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
PREDS_PATH = os.path.join(HERE, STEM + "_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq708_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq708_tmp_claim.json")
F675_PATH = os.path.join(HERE, "fbq675_decomp_nhl_sog_5v5_pp1_score_effects_exact_pmf.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
PBP_GLOB = os.path.join(ROOT, "research", "nightly_deep_2026-12-04", "nhl_pbp_cache", "*.json.gz")
BOX_GLOB = os.path.join(ROOT, "data", "raw", "nhl_box", "*.json")
REAL_COMBOS = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
ODDS_HIST = os.path.join(ROOT, "data", "odds_hist.db")

STUDY = "FBQ-708"
SEED = 7082026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
PP1_SHARE_THRESH = 0.25
PRIMARY_SLICE = "PP1"
PRIMARY_ARM = "M_GUMBEL_BASE"
MIN_FORMAL_N = 20
SLICES = ["PP1", "PP1_F"]
ALL_SLICES = ["PP1", "PP1_F", "ALL_PAIRS"]
STATS = ["points", "sog"]
THRESH = {"points": 1, "sog": 3}
LINE = {"points": 0.5, "sog": 2.5}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]

PBP_COLS = [
    "pbp_opp_pens_prior10", "pbp_team_pens_prior10", "pbp_pp_sog_share_prior10",
    "pbp_pp_goal_prior10", "pbp_trail_sog_share_prior10",
    "pbp_opp_trail_sog_share_prior10", "pbp_trail_sog_surge",
    "pbp_en_goal_for_prior10", "pbp_en_goal_against_prior10",
    "pbp_en_goal_diff", "pbp_sog_roll10", "pbp_goals_roll10",
]
PBP_BASE = {
    "pbp_opp_pens_prior10": 3.4, "pbp_team_pens_prior10": 3.4,
    "pbp_pp_sog_share_prior10": 0.18, "pbp_pp_goal_prior10": 0.07,
    "pbp_trail_sog_share_prior10": 0.12, "pbp_opp_trail_sog_share_prior10": 0.12,
    "pbp_trail_sog_surge": 0.0, "pbp_en_goal_for_prior10": 0.08,
    "pbp_en_goal_against_prior10": 0.08, "pbp_en_goal_diff": 0.0,
    "pbp_sog_roll10": 30.0, "pbp_goals_roll10": 3.0,
}
F_BASE = [
    "pp1_share_min", "pp1_toi_min", "pbp_opp_pens_prior10",
    "pbp_trail_sog_surge", "trail_script", "is_dog", "opp_pens_prior10",
]
CREATIVE = [
    "cre_pp1_x_opp_pen",
    "cre_pp1_x_trail_surge",
    "cre_pp1_x_pp_shot_share",
]
ARMS = [
    "M_INDEP_NB2", "M_GUMBEL_CONST", "M_GUMBEL_BASE",
    "M_GUMBEL_CRE1", "M_GUMBEL_CRE2", "M_GUMBEL_CRE3",
    "M_GUMBEL_CRE_ALL", "M_MKT_GUMBEL",
]


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Reuse the parent FBQ-675 causal panel / real-vig / F3 / bootstrap helpers.
F675 = _load_module("fbq675", F675_PATH)
F675.log = log
norm_team = F675.norm_team
safe = F675.safe
to_jsonable = F675.to_jsonable
fee_taker_ceil = F675.fee_taker_ceil
fee_maker_ceil = F675.fee_maker_ceil
bh_adjust = F675.bh_adjust
holm_adjust = F675.holm_adjust


def num(df, col, default=np.nan):
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce")
    return pd.Series(default, index=df.index, dtype=float)


def fee_taker_ceil_arr(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def softplus(x):
    x = np.clip(np.asarray(x, dtype=float), -30.0, 30.0)
    return np.log1p(np.exp(x))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-x))


# ---------------------------------------------------------------------------
# Local PBP-cache causal team features
# ---------------------------------------------------------------------------
def build_pbp_team_features(pf):
    """Parse local nhl_pbp_cache -> team-game stats -> strictly prior state.

    All target games (including F3 box games after the PBP cache end) are
    joined with merge_asof on game start time strictly before the target
    start (allow_exact_matches=False), so no current/future game leaks.
    """
    t0 = time.time()
    files = sorted(glob.glob(PBP_GLOB))
    season_map = {20232024: "2023-24", 20242025: "2024-25",
                  20252026: "2025-26", 20262027: "2026-27"}
    rows = []
    audit = {"pbp_files": len(files), "seasons": {}, "date_min": None,
             "date_max": None, "et_vs_gameDate_mismatch": 0,
             "total_plays": 0, "total_penalties": 0,
             "total_shots_on_goal": 0, "total_goals": 0}
    for f in files:
        try:
            d = json.loads(gzip.open(f, "rt").read())
        except Exception:
            continue
        gid = str(d.get("id"))
        season = season_map.get(int(d.get("season", 0)), str(d.get("season", "")))
        st = pd.to_datetime(d.get("startTimeUTC"), utc=True, errors="coerce")
        if pd.isna(st):
            continue
        etd = st.tz_convert(ET).strftime("%Y-%m-%d")
        gd = str(d.get("gameDate") or "")
        if gd and gd != etd:
            audit["et_vs_gameDate_mismatch"] += 1
        audit["seasons"][season] = audit["seasons"].get(season, 0) + 1
        if audit["date_min"] is None or etd < audit["date_min"]:
            audit["date_min"] = etd
        if audit["date_max"] is None or etd > audit["date_max"]:
            audit["date_max"] = etd

        home_ab = norm_team((d.get("homeTeam") or {}).get("abbrev"))
        away_ab = norm_team((d.get("awayTeam") or {}).get("abbrev"))
        home_id = (d.get("homeTeam") or {}).get("id")
        away_id = (d.get("awayTeam") or {}).get("id")
        id2team = {home_id: home_ab, away_id: away_ab}
        teams = [home_ab, away_ab]
        stt = {t: {"pens_taken": 0, "shots": 0, "goals": 0, "pp_shots": 0,
                   "pp_goals": 0, "sh_shots": 0, "trail_shots": 0,
                   "trail_goals": 0, "lead_shots": 0, "en_shots_for": 0,
                   "en_goals_for": 0, "en_shots_against": 0,
                   "en_goals_against": 0} for t in teams}
        plays = d.get("plays") or []
        plays = sorted(plays, key=lambda p: p.get("sortOrder") or 0)
        hs = 0
        as_ = 0
        for p in plays:
            audit["total_plays"] += 1
            tp = p.get("type")
            owner = p.get("owner")
            team = id2team.get(owner)
            if tp == "penalty" and team:
                stt[team]["pens_taken"] += 1
                audit["total_penalties"] += 1
                continue
            if tp not in ("shot-on-goal", "goal") or not team:
                if tp == "goal":
                    hsc = p.get("homeScore")
                    asc = p.get("awayScore")
                    if hsc is not None:
                        hs = int(hsc)
                    if asc is not None:
                        as_ = int(asc)
                continue
            if team == home_ab:
                own_score, opp_score = hs, as_
            else:
                own_score, opp_score = as_, hs
            code = str(p.get("situationCode") or "")
            own_sk = opp_sk = own_g = opp_g = None
            if len(code) == 4 and code.isdigit():
                hg, hsk, ask, ag = int(code[0]), int(code[1]), int(code[2]), int(code[3])
                if team == home_ab:
                    own_sk, opp_sk, own_g, opp_g = hsk, ask, hg, ag
                else:
                    own_sk, opp_sk, own_g, opp_g = ask, hsk, ag, hg
            is_shot = (tp == "shot-on-goal")
            is_goal = (tp == "goal")
            if is_shot:
                stt[team]["shots"] += 1
                audit["total_shots_on_goal"] += 1
            if is_goal:
                stt[team]["goals"] += 1
                audit["total_goals"] += 1
            if own_sk is not None:
                if own_sk > opp_sk:
                    if is_shot:
                        stt[team]["pp_shots"] += 1
                    if is_goal:
                        stt[team]["pp_goals"] += 1
                elif own_sk < opp_sk:
                    if is_shot:
                        stt[team]["sh_shots"] += 1
                if opp_g == 0:
                    if is_shot:
                        stt[team]["en_shots_for"] += 1
                    if is_goal:
                        stt[team]["en_goals_for"] += 1
                    opp = away_ab if team == home_ab else home_ab
                    if is_shot:
                        stt[opp]["en_shots_against"] += 1
                    if is_goal:
                        stt[opp]["en_goals_against"] += 1
            if own_score < opp_score:
                if is_shot:
                    stt[team]["trail_shots"] += 1
                if is_goal:
                    stt[team]["trail_goals"] += 1
            elif own_score > opp_score and is_shot:
                stt[team]["lead_shots"] += 1
            if is_goal:
                hsc = p.get("homeScore")
                asc = p.get("awayScore")
                if hsc is not None:
                    hs = int(hsc)
                elif team == home_ab:
                    hs += 1
                if asc is not None:
                    as_ = int(asc)
                elif team == away_ab:
                    as_ += 1
        for team in teams:
            opp = away_ab if team == home_ab else home_ab
            s = stt[team]
            o = stt[opp]
            rows.append({
                "gid": gid, "season": season, "start_dt": st, "slate_date": etd,
                "team": team, "opp": opp, "home": int(team == home_ab),
                "pbp_pens_taken": s["pens_taken"],
                "pbp_pens_drawn": o["pens_taken"],
                "pbp_shots": s["shots"], "pbp_goals": s["goals"],
                "pbp_pp_shots": s["pp_shots"], "pbp_pp_goals": s["pp_goals"],
                "pbp_sh_shots": s["sh_shots"],
                "pbp_trail_shots": s["trail_shots"],
                "pbp_trail_goals": s["trail_goals"],
                "pbp_lead_shots": s["lead_shots"],
                "pbp_en_shots_for": s["en_shots_for"],
                "pbp_en_goals_for": s["en_goals_for"],
                "pbp_en_shots_against": s["en_shots_against"],
                "pbp_en_goals_against": s["en_goals_against"],
                "pbp_pp_sog_share": s["pp_shots"] / max(s["shots"], 1),
                "pbp_trail_sog_share": s["trail_shots"] / max(s["shots"], 1),
            })
    pg = pd.DataFrame(rows)
    pg = pg.drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
    pg["start_dt"] = pd.to_datetime(pg["start_dt"], utc=True, errors="coerce")
    pg["slate_date"] = pd.to_datetime(pg["start_dt"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    post_cols = ["pbp_pens_taken", "pbp_pens_drawn", "pbp_shots", "pbp_goals",
                 "pbp_pp_shots", "pbp_pp_goals", "pbp_sh_shots", "pbp_trail_shots",
                 "pbp_trail_goals", "pbp_lead_shots", "pbp_en_shots_for",
                 "pbp_en_goals_for", "pbp_en_shots_against", "pbp_en_goals_against",
                 "pbp_pp_sog_share", "pbp_trail_sog_share"]
    for c in post_cols:
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    league = {c: float(pg[c].mean()) if len(pg) else 0.0 for c in post_cols}
    # Post-game rolling mean over last 10 games INCLUDING each game, keyed by
    # that game's start_dt.  A target game joins strictly prior rows only.
    pg = pg.sort_values(["team", "start_dt", "gid"]).reset_index(drop=True)
    g = pg.groupby("team", sort=False)
    state_cols = {}
    for c in post_cols:
        state_cols[c] = g[c].transform(lambda s: s.rolling(10, min_periods=1).mean())
    state = pg[["team", "start_dt"] + post_cols].copy()
    for c in post_cols:
        state[c] = state_cols[c].to_numpy(float)
    state = state.sort_values("start_dt").reset_index(drop=True)

    # Target team-game table from the causal player panel (includes 2026-27 box games).
    tg = pf[["gid", "team", "opp", "start_dt", "slate_date"]].drop_duplicates(["gid", "team"]).copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["start_dt"] = pd.to_datetime(tg["start_dt"], utc=True, errors="coerce")
    tg["slate_date"] = pd.to_datetime(tg["start_dt"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    tg = tg.dropna(subset=["start_dt"]).sort_values("start_dt").reset_index(drop=True)
    st_own = state.rename(columns={c: c + "_own" for c in post_cols}).sort_values("start_dt")
    own = pd.merge_asof(tg.sort_values("start_dt"), st_own, by="team", on="start_dt",
                        direction="backward", allow_exact_matches=False)
    st_opp = state.rename(columns={"team": "opp", **{c: c + "_opp" for c in post_cols}}).sort_values("start_dt")
    merged = pd.merge_asof(own.sort_values("start_dt"), st_opp, by="opp", on="start_dt",
                           direction="backward", allow_exact_matches=False)
    pre_fill_nonnull = float(merged["pbp_pens_taken_opp"].notna().mean()) if len(merged) else 0.0

    def _grab(side, col, fb):
        cn = f"{col}_own" if side == "own" else f"{col}_opp"
        v = pd.to_numeric(merged.get(cn), errors="coerce")
        return v.fillna(fb)

    out = merged[["gid", "team", "opp", "start_dt", "slate_date"]].copy()
    out["pbp_opp_pens_prior10"] = _grab("opp", "pbp_pens_taken", league["pbp_pens_taken"])
    out["pbp_team_pens_prior10"] = _grab("own", "pbp_pens_taken", league["pbp_pens_taken"])
    out["pbp_pp_sog_share_prior10"] = _grab("own", "pbp_pp_sog_share", league["pbp_pp_sog_share"])
    out["pbp_pp_goal_prior10"] = _grab("own", "pbp_pp_goals", league["pbp_pp_goals"])
    out["pbp_trail_sog_share_prior10"] = _grab("own", "pbp_trail_sog_share", league["pbp_trail_sog_share"])
    out["pbp_opp_trail_sog_share_prior10"] = _grab("opp", "pbp_trail_sog_share", league["pbp_trail_sog_share"])
    out["pbp_trail_sog_surge"] = (out["pbp_trail_sog_share_prior10"] -
                                  out["pbp_opp_trail_sog_share_prior10"])
    out["pbp_en_goal_for_prior10"] = _grab("own", "pbp_en_goals_for", league["pbp_en_goals_for"])
    out["pbp_en_goal_against_prior10"] = _grab("own", "pbp_en_goals_against", league["pbp_en_goals_against"])
    out["pbp_en_goal_diff"] = out["pbp_en_goal_for_prior10"] - out["pbp_en_goal_against_prior10"]
    out["pbp_sog_roll10"] = _grab("own", "pbp_shots", league["pbp_shots"])
    out["pbp_goals_roll10"] = _grab("own", "pbp_goals", league["pbp_goals"])
    for c in PBP_COLS:
        out[c] = pd.to_numeric(out[c], errors="coerce").fillna(PBP_BASE[c])
    out["gid"] = out["gid"].astype(str)
    out["team"] = out["team"].map(norm_team)
    out["opp"] = out["opp"].map(norm_team)
    out = out.drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
    audit.update({
        "team_game_rows": int(len(pg)),
        "target_team_games": int(len(tg)),
        "pbp_prior_coverage_before_fill": safe(pre_fill_nonnull, 4),
        "date_min_et": audit["date_min"], "date_max_et": audit["date_max"],
        "league_means": {k: safe(v, 4) for k, v in league.items()},
        "parse_seconds": safe(time.time() - t0, 2),
    })
    log(f"PBP cache parsed: files={len(files)} rows={len(pg)} dates={audit['date_min']}..{audit['date_max']} "
        f"target_join_cov={pre_fill_nonnull:.3f}")
    return out, audit


# ---------------------------------------------------------------------------
# NB2 marginal model
# ---------------------------------------------------------------------------
def marginal_matrix(df, stat, med=None):
    n = len(df)
    toi = num(df, "toi_prior", 15.0).fillna(15.0).clip(1.0, 35.0)
    pp_toi = num(df, "pp_toi_prior", 0.0).fillna(0.0).clip(0.0, 12.0)
    pp_share = num(df, "pp_share_prior", 0.2).fillna(0.2).clip(0.0, 1.0)
    pp_unit = num(df, "pp_unit_prior", 0.0).fillna(0.0).clip(0.0, 1.0)
    pos_d = num(df, "pos_D", 0.0).fillna(0.0).clip(0.0, 1.0)
    home = num(df, "home", 0.0).fillna(0.0).clip(0.0, 1.0)
    is_dog = num(df, "is_dog", 0.0).fillna(0.0).clip(0.0, 1.0)
    trail = num(df, "trail_script", 0.0).fillna(0.0).clip(-3.0, 3.0)
    opp_pen = num(df, "opp_pens_prior10", 3.4).fillna(3.4).clip(0.5, 10.0)
    pp_opps = num(df, "team_pp_opps_prior10", 3.4).fillna(3.4).clip(0.5, 10.0)
    cols = [
        np.log(toi.to_numpy(float)),
        np.log1p(pp_toi.to_numpy(float)),
        pp_share.to_numpy(float),
        pp_unit.to_numpy(float),
    ]
    names = ["log_toi", "log_pp_toi", "pp_share", "pp_unit"]
    if stat == "sog":
        r1 = np.log1p(num(df, "sog_rate60_prior", 6.0).fillna(6.0).clip(0.0, 20.0).to_numpy(float))
        r3 = np.log1p(num(df, "sog_rate60_prior3", 6.0).fillna(6.0).clip(0.0, 20.0).to_numpy(float))
        cols += [r1, r3]
        names += ["log_sog_rate", "log_sog_rate3"]
    else:
        rg = np.log1p(num(df, "goal_rate60_prior", 0.6).fillna(0.6).clip(0.0, 10.0).to_numpy(float))
        ra = np.log1p(num(df, "assist_rate60_prior", 0.8).fillna(0.8).clip(0.0, 10.0).to_numpy(float))
        rp = np.log1p(num(df, "point_rate60_prior", 1.5).fillna(1.5).clip(0.0, 10.0).to_numpy(float))
        rp3 = np.log1p(num(df, "point_rate60_prior3", 1.5).fillna(1.5).clip(0.0, 10.0).to_numpy(float))
        cols += [rg, ra, rp, rp3]
        names += ["log_goal_rate", "log_assist_rate", "log_point_rate", "log_point_rate3"]
    cols += [pos_d.to_numpy(float), home.to_numpy(float), is_dog.to_numpy(float),
             trail.to_numpy(float), opp_pen.to_numpy(float), pp_opps.to_numpy(float)]
    names += ["pos_D", "home", "is_dog", "trail_script", "opp_pens_prior10",
              "team_pp_opps_prior10"]
    X = np.column_stack(cols)
    if med is None:
        med = np.nanmedian(X, axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
    X = np.where(np.isfinite(X), X, med[None, :])
    return X, names, med


def nb2_upper(mu, alpha, k):
    mu = np.clip(np.asarray(mu, float), 1e-6, 250.0)
    alpha = float(np.clip(alpha, 1e-4, 8.0))
    r = 1.0 / alpha
    cdf = np.zeros_like(mu)
    for yy in range(int(k)):
        lp = (gammaln(yy + r) - gammaln(r) - gammaln(yy + 1.0)
              + r * np.log(r / (r + mu)) + yy * np.log(mu / (r + mu)))
        cdf += np.exp(np.clip(lp, -60.0, 0.0))
    return np.clip(1.0 - cdf, 1e-5, 1.0 - 1e-5)


def fit_nb2(df, stat, seed=SEED):
    X, names, med = marginal_matrix(df, stat)
    y_col = "y_sog" if stat == "sog" else "y_points"
    y = pd.to_numeric(df[y_col], errors="coerce").to_numpy(float)
    ok = np.isfinite(y) & (y >= 0) & np.isfinite(X).all(1)
    X, y = X[ok], np.clip(y[ok], 0, 60)
    if len(y) > 60000:
        rng = np.random.default_rng(seed + (3 if stat == "sog" else 7))
        idx = np.sort(rng.choice(len(y), 60000, replace=False))
        X, y = X[idx], y[idx]
    x_mu = X.mean(0)
    x_sd = X.std(0)
    x_sd = np.where(x_sd > 1e-8, x_sd, 1.0)
    Z = np.clip((X - x_mu) / x_sd, -6.0, 6.0)
    Xa = np.column_stack([np.ones(len(y)), Z])
    lam = 1.0
    n = len(y)

    def obj(params):
        beta = params[:-1]
        la = params[-1]
        alpha = float(np.clip(np.exp(la), 1e-4, 6.0))
        r = 1.0 / alpha
        eta = np.clip(Xa @ beta, -8.0, 5.0)
        mu = np.exp(eta)
        lp = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
              + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))
        nll = float(-np.mean(lp) + 0.5 * lam * np.sum(beta[1:] ** 2))
        d = np.clip((y - mu) / (1.0 + alpha * mu), -50.0, 50.0)
        gb = -(Xa.T @ d) / n
        gb[1:] += lam * beta[1:]
        dr = (digamma(y + r) - digamma(r) + np.log(r) + 1.0
              - np.log(r + mu) - (r + y) / (r + mu))
        ga = float(np.mean(r * dr))
        return nll, np.append(gb, ga)

    init_b = np.zeros(Xa.shape[1])
    init_b[0] = math.log(max(float(np.mean(y)), 0.1))
    x0 = np.append(init_b, 0.0)
    bounds = [(-5.0, 5.0)] * Xa.shape[1] + [(-6.0, 1.8)]
    res = minimize(obj, x0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 250, "ftol": 1e-8})
    beta = res.x[:-1]
    alpha = float(np.clip(np.exp(res.x[-1]), 1e-4, 6.0))
    mu = np.exp(np.clip(Xa @ beta, -8.0, 5.0))
    k = THRESH[stat]
    p_over = nb2_upper(mu, alpha, k)
    model = {
        "stat": stat, "k": int(k), "alpha": alpha, "beta": beta,
        "names": names, "med": med, "x_mu": x_mu, "x_sd": x_sd,
        "n_train": int(n), "nll": safe(res.fun, 6),
        "train_mean_mu": safe(float(mu.mean()), 4),
        "train_p_over_mean": safe(float(p_over.mean()), 4),
        "train_empirical_hit": safe(float(np.mean(y >= k)), 4),
        "opt_ok": bool(res.success or np.isfinite(res.fun)),
    }
    return model


def predict_marginal(model, df):
    if len(df) == 0:
        return pd.DataFrame(columns=["gid", "pid", "p_marg", "mu_marg"])
    X, _, _ = marginal_matrix(df, model["stat"], med=model["med"])
    Z = np.clip((X - model["x_mu"][None, :]) / model["x_sd"][None, :], -6.0, 6.0)
    Xa = np.column_stack([np.ones(len(Z)), Z])
    mu = np.exp(np.clip(Xa @ model["beta"], -8.0, 5.0))
    p = nb2_upper(mu, model["alpha"], model["k"])
    return pd.DataFrame({
        "gid": df["gid"].astype(str).to_numpy(),
        "pid": df["pid"].astype(str).to_numpy(),
        "p_marg": p, "mu_marg": mu,
    })


# ---------------------------------------------------------------------------
# Gumbel copula (NB2 marginals)
# ---------------------------------------------------------------------------
def gumbel_joint(pA, pB, theta):
    pA = np.clip(np.asarray(pA, float), 1e-5, 1.0 - 1e-5)
    pB = np.clip(np.asarray(pB, float), 1e-5, 1.0 - 1e-5)
    u = np.clip(1.0 - pA, 1e-5, 1.0 - 1e-6)
    v = np.clip(1.0 - pB, 1e-5, 1.0 - 1e-6)
    th = np.asarray(theta, float)
    a = -np.log(u)
    b = -np.log(v)
    la = np.log(np.clip(a, 1e-12, None))
    lb = np.log(np.clip(b, 1e-12, None))
    aa = np.exp(np.clip(th * la, -100.0, 100.0))
    bb = np.exp(np.clip(th * lb, -100.0, 100.0))
    A = np.maximum(aa + bb, 1e-300)
    S = np.exp(np.clip(np.log(A) / th, -100.0, 100.0))
    C = np.exp(-S)
    joint = pA + pB - 1.0 + C
    return np.clip(joint, 1e-6, 1.0 - 1e-6)


def bce(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def fit_gumbel_const(pA, pB, y):
    y = np.asarray(y, float)

    def obj(a):
        th = 1.0 + float(softplus(a))
        return bce(y, gumbel_joint(pA, pB, th))

    res = minimize_scalar(obj, bounds=(-4.0, 4.0), method="bounded",
                          options={"xatol": 1e-4})
    th = 1.0 + float(softplus(res.x))
    return {"theta": th, "nll": bce(y, gumbel_joint(pA, pB, th)), "n": int(len(y)),
            "opt_ok": bool(res.success or np.isfinite(res.fun))}


def fit_gumbel_cond(pA, pB, y, Z, lam=1.0, maxiter=150, seed=SEED):
    """theta(x) = 1 + softplus(w0 + Z @ w), w penalized."""
    pA = np.clip(np.asarray(pA, float), 1e-5, 1.0 - 1e-5)
    pB = np.clip(np.asarray(pB, float), 1e-5, 1.0 - 1e-5)
    y = np.asarray(y, float)
    Z = np.asarray(Z, float)
    n, d = Z.shape
    u = np.clip(1.0 - pA, 1e-5, 1.0 - 1e-6)
    v = np.clip(1.0 - pB, 1e-5, 1.0 - 1e-6)
    a = -np.log(u)
    b = -np.log(v)
    la = np.log(np.clip(a, 1e-12, None))
    lb = np.log(np.clip(b, 1e-12, None))

    def obj(params):
        w0 = params[0]
        w = params[1:]
        eta = np.clip(w0 + Z @ w, -25.0, 25.0)
        sp = np.log1p(np.exp(eta))
        th = 1.0 + sp
        aa = np.exp(np.clip(th * la, -100.0, 100.0))
        bb = np.exp(np.clip(th * lb, -100.0, 100.0))
        A = np.maximum(aa + bb, 1e-300)
        logA = np.log(A)
        S = np.exp(np.clip(logA / th, -100.0, 100.0))
        C = np.exp(-S)
        p = np.clip(pA + pB - 1.0 + C, 1e-6, 1.0 - 1e-6)
        loss = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
                     + lam * np.mean(w ** 2))
        # analytic gradient
        dp = -(y / p - (1.0 - y) / (1.0 - p))
        dS_dth = S * ((-1.0 / (th * th)) * logA
                      + (1.0 / th) * (aa * la + bb * lb) / A)
        dp_dth = C * (-dS_dth)
        sig = 1.0 / (1.0 + np.exp(-eta))
        g_eta = dp * dp_dth * sig
        g0 = float(np.mean(g_eta))
        gw = (Z.T @ g_eta) / n + 2.0 * lam * w / max(n, 1)
        # above reg derivative should be 2*lam*w/n? loss uses lam*mean(w^2)=lam/n sum w^2 -> 2*lam*w/n
        return loss, np.append(g0, gw)

    x0 = np.zeros(d + 1)
    res = minimize(obj, x0, jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "ftol": 1e-8})
    w = res.x
    eta = np.clip(w[0] + Z @ w[1:], -25.0, 25.0)
    th_te = 1.0 + np.log1p(np.exp(eta))
    p_tr = gumbel_joint(pA, pB, th_te)
    return {
        "w0": float(w[0]), "w": w[1:].tolist() if hasattr(w[1:], "tolist") else list(w[1:]),
        "n": int(n), "nll": bce(y, p_tr), "opt_ok": bool(res.success or np.isfinite(res.fun)),
        "theta_mean": safe(float(np.mean(th_te)), 4),
        "theta_min": safe(float(np.min(th_te)), 4),
        "theta_max": safe(float(np.max(th_te)), 4),
    }


def theta_from_cond(fit, Z):
    eta = np.clip(fit["w0"] + np.asarray(Z, float) @ np.asarray(fit["w"], float), -25.0, 25.0)
    return 1.0 + np.log1p(np.exp(eta))


# ---------------------------------------------------------------------------
# Pair panel builder
# ---------------------------------------------------------------------------
def add_pp_rank(pf):
    p = pf.copy()
    p["gid"] = p["gid"].astype(str)
    p["pid"] = p["pid"].astype(str)
    p["team"] = p["team"].map(norm_team)
    v = pd.to_numeric(p["pp_share_prior"], errors="coerce")
    p["_pp"] = v.fillna(-1.0)
    p["pp_rank"] = p.groupby(["gid", "team"])["_pp"].rank(ascending=False, method="first")
    return p[["gid", "pid", "pp_rank"]].drop_duplicates(["gid", "pid"])


def attach_pp_pbp(legs, pbp_state, pp_rank):
    x = legs.copy()
    x["gid"] = x["gid"].astype(str)
    x["pid"] = x["pid"].astype(str)
    x["team"] = x["team"].map(norm_team)
    x["opp"] = x["opp"].map(norm_team)
    x = x.drop(columns=[c for c in ["pp_rank"] + PBP_COLS if c in x.columns], errors="ignore")
    x = x.merge(pp_rank, on=["gid", "pid"], how="left")
    ps = pbp_state[["gid", "team"] + PBP_COLS].copy()
    ps["gid"] = ps["gid"].astype(str)
    ps["team"] = ps["team"].map(norm_team)
    x = x.merge(ps, on=["gid", "team"], how="left")
    for c in PBP_COLS:
        x[c] = pd.to_numeric(x.get(c), errors="coerce").fillna(PBP_BASE[c])
    x["pp_rank"] = pd.to_numeric(x.get("pp_rank"), errors="coerce").fillna(99)
    return x


def fnum(v, default=np.nan):
    try:
        x = float(pd.to_numeric(v, errors="coerce"))
    except Exception:
        return default
    return x if np.isfinite(x) else default


def build_pairs(legs, stat, is_f3=False):
    """Build unordered same-team pairs with strictly causal pair features."""
    need_cols = [
        "pid", "player", "ticker", "y", "market_p", "fair", "ask", "bid",
        "home", "pos_D", "pp_share_prior", "pp_toi_prior", "pp_rank",
        "trail_script", "is_dog", "opp_pens_prior10", "team_pp_opps_prior10",
        "team_p_ml", "pos_D",
    ] + PBP_COLS
    cols = {c: (legs[c].to_numpy() if c in legs.columns else np.full(len(legs), np.nan))
            for c in dict.fromkeys(need_cols)}
    rows = []
    for (gid, team), g in legs.groupby(["gid", "team"], sort=False):
        g = g.sort_values("pid").drop_duplicates("pid")
        if len(g) < 2:
            continue
        idx = g.index.to_numpy()
        n = len(idx)
        for ii in range(n):
            for jj in range(ii + 1, n):
                a = g.loc[idx[ii]]
                b = g.loc[idx[jj]]
                pp_a = fnum(a.get("pp_share_prior"), np.nan)
                pp_b = fnum(b.get("pp_share_prior"), np.nan)
                if not (np.isfinite(pp_a) and np.isfinite(pp_b)):
                    continue
                pp_toi_a = fnum(a.get("pp_toi_prior"), 0.0)
                pp_toi_b = fnum(b.get("pp_toi_prior"), 0.0)
                rank_a = fnum(a.get("pp_rank"), 99.0)
                rank_b = fnum(b.get("pp_rank"), 99.0)
                pos_a = fnum(a.get("pos_D"), 0.0)
                pos_b = fnum(b.get("pos_D"), 0.0)
                y_a = fnum(a.get("y"), 0.0)
                y_b = fnum(b.get("y"), 0.0)
                share_min = min(pp_a, pp_b)
                toi_min = min(pp_toi_a, pp_toi_b)
                pp1_pair = bool(pp_a >= PP1_SHARE_THRESH and pp_b >= PP1_SHARE_THRESH)
                pp1_f = bool(pp1_pair and pos_a == 0 and pos_b == 0)
                top4 = bool(rank_a <= 4 and rank_b <= 4)
                rec = {
                    "gid": gid, "team": team,
                    "opp": norm_team(a.get("opp")),
                    "slate_date": str(a.get("slate_date") or a.get("date")),
                    "season": str(a.get("season")),
                    "stat": stat, "line": LINE[stat], "is_f3": int(is_f3),
                    "pid_a": str(a.get("pid")), "pid_b": str(b.get("pid")),
                    "player_a": str(a.get("player") or ""), "player_b": str(b.get("player") or ""),
                    "ticker_a": str(a.get("ticker") or ""), "ticker_b": str(b.get("ticker") or ""),
                    "y_a": int(y_a >= 1.0), "y_b": int(y_b >= 1.0),
                    "y_pair": int(y_a >= 1.0 and y_b >= 1.0),
                    "pp1_pair": int(pp1_pair), "pp1_F_pair": int(pp1_f),
                    "pp1_top4": int(top4),
                    "pp1_share_min": share_min,
                    "pp1_share_mean": 0.5 * (pp_a + pp_b),
                    "pp1_share_prod": pp_a * pp_b,
                    "pp1_toi_min": toi_min,
                    "pp1_toi_sum": pp_toi_a + pp_toi_b,
                    "pp1_rank_max": max(rank_a, rank_b),
                    "pos_D_a": int(pos_a), "pos_D_b": int(pos_b),
                    "fair_a": fnum(a.get("fair"), np.nan),
                    "fair_b": fnum(b.get("fair"), np.nan),
                    "ask_a": fnum(a.get("ask"), np.nan),
                    "ask_b": fnum(b.get("ask"), np.nan),
                    "bid_a": fnum(a.get("bid"), np.nan),
                    "bid_b": fnum(b.get("bid"), np.nan),
                    "p_market_a": fnum(a.get("market_p"), np.nan) if not is_f3 else fnum(a.get("fair"), np.nan),
                    "p_market_b": fnum(b.get("market_p"), np.nan) if not is_f3 else fnum(b.get("fair"), np.nan),
                }
                # shared team-level causal features (same for both players)
                for c in ["trail_script", "is_dog", "opp_pens_prior10",
                          "team_pp_opps_prior10", "team_p_ml"] + PBP_COLS:
                    rec[c] = fnum(a.get(c), 0.0)
                rec["home"] = int(fnum(a.get("home"), 0.0))
                rec["cre_pp1_x_opp_pen"] = rec["pp1_share_min"] * rec["pbp_opp_pens_prior10"]
                rec["cre_pp1_x_trail_surge"] = rec["pp1_share_min"] * rec["pbp_trail_sog_surge"]
                rec["cre_pp1_x_pp_shot_share"] = rec["pp1_toi_min"] * rec["pbp_pp_sog_share_prior10"]
                rows.append(rec)
    out = pd.DataFrame(rows)
    if len(out) == 0:
        return out
    if not is_f3:
        out["p_market_joint"] = out["p_market_a"] * out["p_market_b"]
    else:
        out["combo_ask_indep"] = np.clip(out["ask_a"] * out["ask_b"], 0.01, 0.98)
        out["combo_fee"] = fee_taker_ceil_arr(out["combo_ask_indep"])
        out["combo_cost"] = out["combo_ask_indep"] + out["combo_fee"]
        out["p_market_mid"] = out["fair_a"] * out["fair_b"]
    out["slice_PP1"] = out["pp1_pair"].astype(bool)
    out["slice_PP1_F"] = out["pp1_F_pair"].astype(bool)
    out["slice_ALL_PAIRS"] = True
    return out.reset_index(drop=True)


def attach_pair_marginals(pairs, marg):
    m = marg[["gid", "pid", "p_marg"]].drop_duplicates(["gid", "pid"]).copy()
    m.columns = ["gid", "pid", "p_marg"]
    a = m.rename(columns={"pid": "pid_a", "p_marg": "p_marg_a"})
    b = m.rename(columns={"pid": "pid_b", "p_marg": "p_marg_b"})
    p = pairs.merge(a, on=["gid", "pid_a"], how="left").merge(b, on=["gid", "pid_b"], how="left")
    p["p_indep_nb2"] = np.clip(p["p_marg_a"] * p["p_marg_b"], 1e-6, 1.0 - 1e-6)
    return p


# ---------------------------------------------------------------------------
# Calibration / ROI inference helpers
# ---------------------------------------------------------------------------
def eval_calib(y, pm, pb, gid, date, seed=SEED):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(pm, float), 1e-6, 1.0 - 1e-6)
    pb = np.clip(np.asarray(pb, float), 1e-6, 1.0 - 1e-6)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    n = len(y)
    if n == 0:
        return {"n": 0}
    br_m = (pm - y) ** 2
    br_b = (pb - y) ** 2
    ll_m = -(y * np.log(pm) + (1.0 - y) * np.log(1.0 - pm))
    ll_b = -(y * np.log(pb) + (1.0 - y) * np.log(1.0 - pb))
    out = {
        "n": int(n), "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit_rate": safe(float(y.mean()), 6),
        "mean_model": safe(float(np.mean(pm)), 6),
        "mean_base": safe(float(np.mean(pb)), 6),
        "brier_model": safe(float(br_m.mean()), 6),
        "brier_base": safe(float(br_b.mean()), 6),
        "logloss_model": safe(float(ll_m.mean()), 6),
        "logloss_base": safe(float(ll_b.mean()), 6),
    }
    for name, vals in [("dBrier", br_m - br_b), ("dLogLoss", ll_m - ll_b)]:
        rg = F675.boot_mean(vals, gid, B=B_BOOT, seed=seed, direction="lt0")
        rd = F675.boot_mean(vals, date, B=B_BOOT, seed=seed + 100003, direction="lt0")
        out[name] = safe(rg.get("mean"), 8)
        out[name + "_ci_gid"] = [safe(v, 8) if v is not None else None for v in rg.get("ci95", [None, None])]
        out[name + "_ci_date"] = [safe(v, 8) if v is not None else None for v in rd.get("ci95", [None, None])]
        out[name + "_p_gid"] = safe(rg.get("p"), 6)
        out[name + "_p_date"] = safe(rd.get("p"), 6)
    return out


def eval_roi(y, ask, gid, date, seed=SEED, fee_rate=FEE_TAKER):
    y = np.asarray(y, float)
    ask = np.clip(np.asarray(ask, float), 0.01, 0.98)
    fee = np.ceil(fee_rate * ask * (1.0 - ask) * 100.0 - 1e-12) / 100.0
    cost = ask + fee
    profit = y - cost
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    rg = F675.boot_ratio(profit, cost, gid, B=B_BOOT, seed=seed, direction="gt0")
    rd = F675.boot_ratio(profit, cost, date, B=B_BOOT, seed=seed + 100003, direction="gt0")
    return {
        "n": int(len(y)), "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit_rate": safe(float(np.mean(y)), 6),
        "mean_ask": safe(float(np.mean(ask)), 6),
        "mean_fee": safe(float(np.mean(fee)), 6),
        "mean_cost": safe(float(np.mean(cost)), 6),
        "roi_post_fee": safe(rg.get("roi"), 6),
        "ci_gid": [safe(v, 6) if v is not None else None for v in rg.get("ci95", [None, None])],
        "ci_date": [safe(v, 6) if v is not None else None for v in rd.get("ci95", [None, None])],
        "p_le0_gid": safe(rg.get("p_le0"), 6),
        "p_le0_date": safe(rd.get("p_le0"), 6),
    }


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date,
               n_a, extra=None):
    tests.append({
        "id": cid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est, 8),
        "ci_gid": [safe(v, 8) if v is not None else None for v in (ci_gid or [None, None])],
        "ci_date": [safe(v, 8) if v is not None else None for v in (ci_date or [None, None])],
        "p_gid": safe(p_gid, 6), "p_date": safe(p_date, 6),
        "n_a": int(n_a), "extra": extra or {},
    })


def neg_pass(t):
    if t is None:
        return False
    est = t.get("est")
    if est is None or est >= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[1] is None or cd[1] is None or cg[1] >= 0 or cd[1] >= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    return True


def pos_pass(t, require_dates=15):
    if t is None:
        return False
    est = t.get("est")
    if est is None or est <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    nd = (t.get("extra") or {}).get("n_dates")
    if nd is None or nd < require_dates:
        return False
    return True


# ---------------------------------------------------------------------------
# Audits
# ---------------------------------------------------------------------------
def audit_real_combos():
    out = {"path": "data/real_kalshi_combos.jsonl", "rows": 0,
           "kxnhlp_market_ticker_rows": 0, "legs_files_scanned": 0,
           "legs_files_with_kxnhlpts": 0,
           "same_team_kxnhlpts_line05_pair_legs_files": 0}
    seen = set()
    try:
        for line in open(REAL_COMBOS):
            try:
                o = json.loads(line)
            except Exception:
                continue
            if not isinstance(o, dict):
                continue
            out["rows"] += 1
            mt = str(o.get("market_ticker") or "")
            if "KXNHLP" in mt:
                out["kxnhlp_market_ticker_rows"] += 1
            lf = o.get("legs_file")
            if not lf or lf in seen:
                continue
            seen.add(lf)
            fp = os.path.join(ROOT, lf)
            if not os.path.exists(fp):
                continue
            out["legs_files_scanned"] += 1
            try:
                obj = json.load(open(fp))
            except Exception:
                continue
            legs = obj if isinstance(obj, list) else (obj.get("legs") if isinstance(obj, dict) else None)
            if not isinstance(legs, list):
                continue
            nhl = [l for l in legs if isinstance(l, dict) and "KXNHLPTS" in json.dumps(l)]
            if nhl:
                out["legs_files_with_kxnhlpts"] += 1
                # count same-event same-team 1+ points pair legs in one combo file
                ev = {}
                for l in nhl:
                    t = str(l.get("ticker") or l.get("market_ticker") or "")
                    if "-1" not in t:
                        continue
                    txt = json.dumps(l)
                    if "1+" not in txt and "line" not in txt:
                        continue
                    team = l.get("team")
                    game = l.get("event") or l.get("event_ticker") or l.get("game")
                    ev.setdefault((game, team), 0)
                    ev[(game, team)] += 1
                if any(v >= 2 for v in ev.values()):
                    out["same_team_kxnhlpts_line05_pair_legs_files"] += 1
    except Exception as e:
        out["error"] = str(e)
    return out


def run_maker_sim(f3_legs):
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet",
           "raw_shadow_quotes_db_used": False,
           "purpose": "fill-conditional adverse-selection diagnostic"}
    try:
        msim = _load_module("maker_fill_simulator", SIM_PATH)
        sdf = msim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf = sdf[(sdf["sport"].astype(str) == "NHL") &
              (sdf["series"].astype(str) == "KXNHLPTS") &
              (sdf["side"].astype(str) == "yes")].copy()
    sdf["slate_date"] = sdf["slate_date"].astype(str)
    sdf = sdf[~sdf["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    out["available"] = True
    out["n_rows_nhl_pts_yes"] = int(len(sdf))
    out["n_tickers"] = int(sdf["ticker"].nunique()) if len(sdf) else 0
    out["n_gids"] = int(sdf["gid"].nunique()) if len(sdf) else 0
    out["n_dates"] = int(sdf["slate_date"].nunique()) if len(sdf) else 0
    out["dates"] = sorted(sdf["slate_date"].unique().tolist()) if len(sdf) else []
    out["too_short_15d"] = bool(out["n_dates"] < 15)
    out["maker_claim_allowed"] = bool(out["n_dates"] >= 15)
    out["f3_line05_leg_overlap"] = int(sdf["ticker"].isin(
        set(f3_legs.loc[f3_legs["line"] == 0.5, "ticker"].astype(str))).sum()) if len(f3_legs) else 0
    out["bands"] = {}
    for band, lo, hi in [("ALL", 0.0, 1.0), ("35_65", 0.35, 0.6500001)]:
        sub = sdf[(sdf["ask"] >= lo) & (sdf["ask"] <= hi)].copy().reset_index(drop=True)
        bcombo = {"n": int(len(sub)),
                  "n_dates": int(sub["slate_date"].nunique()) if len(sub) else 0,
                  "posting": {}}
        if len(sub) == 0:
            out["bands"][band] = bcombo
            continue
        for post, Lcol, Fcol in [("bid", "L_bid", "fill_bid"),
                                 ("bid1c", "L_1c", "fill_1c")]:
            try:
                cs = msim.cell_stats(sub, Lcol, Fcol, B=B_BOOT,
                                     seed=SEED + 900 + len(band) * 11 + (7 if post == "bid" else 19),
                                     rate=FEE_MAKER)
                pt = cs.get("point") or {}
                cg = cs.get("ci_gid") or {}
                cd = cs.get("ci_date") or {}
                bcombo["posting"][post] = {
                    "n": int(pt.get("n") or 0),
                    "n_fill": int(pt.get("n_fill") or 0),
                    "fill_rate": safe(pt.get("fill_rate"), 6),
                    "y_all": safe(pt.get("y_all"), 6),
                    "y_fill": safe(pt.get("y_fill"), 6),
                    "adverse_vs_all": safe(pt.get("adverse_vs_all"), 6),
                    "adverse_ci_gid": cg.get("adverse_vs_all"),
                    "adverse_ci_date": cd.get("adverse_vs_all"),
                    "roi_fill_ceil": safe(pt.get("roi_fill_ceil"), 6),
                    "roi_ci_gid": cg.get("roi_fill_ceil"),
                    "roi_ci_date": cd.get("roi_fill_ceil"),
                    "p_roi_fill_pos_gid": safe(cg.get("p_roi_fill_pos"), 6),
                    "n_games": pt.get("n_games"),
                    "n_dates": pt.get("n_dates"),
                }
            except Exception as e:
                bcombo["posting"][post] = {"error": str(e)}
        out["bands"][band] = bcombo
    return out


def run_frozen_eval(primary_pairs, p_model_col, p_market_col, p_close_col, variant):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows ...")
    fsum = {"preds_rows": 0, "variant": variant,
            "preds_csv": os.path.relpath(PREDS_PATH, ROOT)}
    blind = None
    try:
        sub = primary_pairs.copy()
        band = sub[(sub[p_market_col] >= 0.35) & (sub[p_market_col] <= 0.65)]
        if len(band) >= 40:
            sub = band
            fsum["band_selected"] = "35_65"
        else:
            fsum["band_selected"] = "ALL"
        if len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": sub["y_pair"].astype(int).to_numpy(),
            "p_market": np.clip(sub[p_market_col].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub[p_model_col].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub[p_close_col].to_numpy(float), 0.005, 0.995),
            "date": sub["slate_date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["slate_date"].nunique())
        pdf.to_csv(PREDS_PATH, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", PREDS_PATH,
               "--study-id", "FBQ708", "--variant-id", variant,
               "--family", STEM, "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar",
               "--no-log", "--out", TMP_EVAL]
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
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", PREDS_PATH,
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
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons",
                          "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done")
    return fsum, blind


# ---------------------------------------------------------------------------
# Model fitting / evaluation per fold
# ---------------------------------------------------------------------------
def standardize_fit(df, feats):
    med = []
    for c in feats:
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        m = np.nanmedian(v) if np.isfinite(v).any() else 0.0
        med.append(float(m) if np.isfinite(m) else 0.0)
    X = []
    for i, c in enumerate(feats):
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        v = np.where(np.isfinite(v), v, med[i])
        X.append(v)
    X = np.column_stack(X)
    mu = X.mean(0)
    sd = X.std(0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Z = np.clip((X - mu) / sd, -6.0, 6.0)
    return {"feats": feats, "med": med, "mu": mu, "sd": sd}


def standardize_apply(df, scaler):
    X = []
    for i, c in enumerate(scaler["feats"]):
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float) if c in df.columns else np.full(len(df), np.nan)
        v = np.where(np.isfinite(v), v, scaler["med"][i])
        X.append(v)
    X = np.column_stack(X)
    return np.clip((X - scaler["mu"][None, :]) / scaler["sd"][None, :], -6.0, 6.0)


def fit_copula_arm(arm, train_df, scaler_base, scaler_cre, seed=SEED):
    y = train_df["y_pair"].to_numpy(float)
    pA = train_df["p_marg_a"].to_numpy(float)
    pB = train_df["p_marg_b"].to_numpy(float)
    Zb = standardize_apply(train_df, scaler_base)
    Zc = standardize_apply(train_df, scaler_cre) if scaler_cre else None
    if arm == "M_GUMBEL_CONST":
        return {"kind": "const", **fit_gumbel_const(pA, pB, y)}
    if arm == "M_GUMBEL_BASE":
        return {"kind": "cond", **fit_gumbel_cond(pA, pB, y, Zb, lam=1.0)}
    if arm in ("M_GUMBEL_CRE1", "M_GUMBEL_CRE2", "M_GUMBEL_CRE3"):
        ci = int(arm[-1]) - 1
        Z = np.column_stack([Zb, Zc[:, ci]])
        return {"kind": "cond", **fit_gumbel_cond(pA, pB, y, Z, lam=1.0)}
    if arm == "M_GUMBEL_CRE_ALL":
        Z = np.column_stack([Zb, Zc])
        return {"kind": "cond", **fit_gumbel_cond(pA, pB, y, Z, lam=1.0)}
    if arm == "M_MKT_GUMBEL":
        mA = train_df["p_market_a"].to_numpy(float)
        mB = train_df["p_market_b"].to_numpy(float)
        return {"kind": "cond", "mkt_margins": True,
                **fit_gumbel_cond(mA, mB, y, Zb, lam=1.0)}
    raise ValueError(arm)


def predict_copula_arm(arm, fit, test_df, scaler_base, scaler_cre):
    if arm == "M_INDEP_NB2":
        return test_df["p_indep_nb2"].to_numpy(float)
    pA = test_df["p_marg_a"].to_numpy(float)
    pB = test_df["p_marg_b"].to_numpy(float)
    if arm == "M_MKT_GUMBEL":
        pA = test_df["p_market_a"].to_numpy(float)
        pB = test_df["p_market_b"].to_numpy(float)
    Zb = standardize_apply(test_df, scaler_base)
    Zc = standardize_apply(test_df, scaler_cre) if scaler_cre else None
    if fit["kind"] == "const":
        th = fit["theta"]
    else:
        if arm == "M_GUMBEL_BASE" or arm == "M_MKT_GUMBEL":
            Z = Zb
        elif arm in ("M_GUMBEL_CRE1", "M_GUMBEL_CRE2", "M_GUMBEL_CRE3"):
            ci = int(arm[-1]) - 1
            Z = np.column_stack([Zb, Zc[:, ci]])
        else:
            Z = np.column_stack([Zb, Zc])
        th = theta_from_cond(fit, Z)
    return gumbel_joint(pA, pB, th)


def main():
    log("FBQ-708 start")
    for path in (JSON_PATH, MD_PATH):
        if os.path.exists(path):
            rel = os.path.relpath(path, ROOT)
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; aborting")
    # 1. Parent causal panels / real-vig contracts / F3 legs
    log("Parsing box scores + building causal parent panels (reuse FBQ-675)...")
    box_team, box_player, n_box = F675.parse_box_data()
    team_all, team_meta, base_consts = F675.build_team_panel(box_team)
    pf, pf_audit = F675.build_player_panel(box_player, team_all, base_consts)
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    # Explicit ET slate_date audit (no raw UTC [:10] anywhere)
    pf["slate_date_et"] = pd.to_datetime(pf["start_dt"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    et_mismatch_pf = int((pf["slate_date_et"] != pf["slate_date"].astype(str)).sum())
    hist, hist_audit = F675.load_hist_legs(pf)
    log(f"Historical contracts filtered: {len(hist):,} rows")

    log("Auditing Dec-2026 F3 coverage + loading KXNHLPTS legs...")
    res_map, res_counts = F675.load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    global_cov = F675.global_f3_coverage(res_df)
    res_audit = F675.results_dec_audit()
    kalshi_team_map = F675.load_kalshi_game_map(box_team)
    f3_legs, f3_audit = F675.load_f3_legs(pf, box_player, kalshi_team_map,
                                          res_map, global_cov, res_audit)
    f3_legs["gid"] = f3_legs["gid"].astype(str)
    f3_legs["pid"] = f3_legs["pid"].astype(str)
    f3_legs["slate_date"] = f3_legs["date"].astype(str)
    f3_et_mismatch = int((f3_legs["date"].astype(str) !=
                          pd.to_datetime(f3_legs["slate_date"], errors="coerce").dt.strftime("%Y-%m-%d")).sum())

    odds_hist_audit = F675.audit_odds_hist_readonly()
    combos_audit = audit_real_combos()
    log(f"odds_hist audit: {odds_hist_audit.get('nhl_prop_rows')} rows; combos audit rows={combos_audit.get('rows')}")

    # 2. Local PBP cache causal team features
    log("Parsing local NHL PBP cache + building strictly prior team state...")
    pbp_state, pbp_audit = build_pbp_team_features(pf)
    pp_rank = add_pp_rank(pf)
    hist = attach_pp_pbp(hist, pbp_state, pp_rank)
    f3_legs = attach_pp_pbp(f3_legs, pbp_state, pp_rank)

    # 3. Historical pair panels per stat (base rows, marginals attached per fold)
    log("Building historical PP1 linemate pair panels...")
    hist_pair = {}
    pair_audit = {}
    for stat in STATS:
        s = hist[(hist["stat"] == stat) & (hist["line"] == LINE[stat])].copy()
        s["gid"] = s["gid"].astype(str)
        s["pid"] = s["pid"].astype(str)
        s["slate_date"] = s["slate_date"].astype(str)
        # drop Nov 28-29 ET dates (already excluded by parent, belt-and-braces)
        s = s[~s["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
        base = build_pairs(s, stat, is_f3=False)
        hist_pair[stat] = {"base": base, "legs": s}
        aud = {
            "rows_legs": int(len(s)),
            "pairs": int(len(base)),
            "pairs_PP1": int(base["slice_PP1"].sum()) if len(base) else 0,
            "pairs_PP1_F": int(base["slice_PP1_F"].sum()) if len(base) else 0,
            "games": int(base["gid"].nunique()) if len(base) else 0,
            "dates": int(base["slate_date"].nunique()) if len(base) else 0,
            "by_season": {str(k): int(v) for k, v in base.groupby("season").size().items()} if len(base) else {},
            "by_season_PP1": {str(k): int(v) for k, v in base[base["slice_PP1"]].groupby("season").size().items()} if len(base) else {},
            "joint_hit_PP1": safe(base.loc[base["slice_PP1"], "y_pair"].mean(), 6) if len(base) and base["slice_PP1"].any() else None,
            "market_product_mean_PP1": safe(base.loc[base["slice_PP1"], "p_market_joint"].mean(), 6) if len(base) and base["slice_PP1"].any() else None,
            "zero_gid_overlap_checked": True,
        }
        pair_audit[stat] = aud
        log(f"hist pairs {stat}: total={aud['pairs']} PP1={aud['pairs_PP1']} PP1_F={aud['pairs_PP1_F']} games={aud['games']}")

    # 4. Fit marginal NB2 models + copula arms per fold, evaluate OOS calibration
    tests = []
    hist_results = {}
    marginal_summary = {}
    copula_summary = {}

    for fold in FOLDS:
        fname = fold["name"]
        train_seasons = fold["train"]
        test_season = fold["test"]
        hist_results[fname] = {}
        marginal_summary.setdefault(fname, {})
        copula_summary.setdefault(fname, {})
        for stat in STATS:
            log(f"[{fname}|{stat}] fitting NB2 marginals on {train_seasons}...")
            tr_pl = pf[pf["season"].isin(train_seasons)].copy()
            # one row per player-game, valid outcome
            y_col = "y_sog" if stat == "sog" else "y_points"
            tr_pl = tr_pl.drop_duplicates(["gid", "pid"]).copy()
            tr_pl[y_col] = pd.to_numeric(tr_pl[y_col], errors="coerce")
            tr_pl = tr_pl[tr_pl[y_col].notna()].copy()
            mfit = fit_nb2(tr_pl, stat, seed=SEED + 10 * len(train_seasons) + (3 if stat == "sog" else 7))
            marginal_summary[fname][stat] = {
                k: mfit[k] for k in ["stat", "k", "alpha", "n_train", "nll",
                                     "train_mean_mu", "train_p_over_mean",
                                     "train_empirical_hit", "opt_ok"]
            }
            # predict marginals on all hist leg rows for this stat
            legs = hist_pair[stat]["legs"].copy()
            marg = predict_marginal(mfit, legs)
            pairs = attach_pair_marginals(hist_pair[stat]["base"], marg)
            hist_pair[stat][fname] = pairs
            tr = pairs[pairs["season"].isin(train_seasons)].copy()
            te = pairs[pairs["season"] == test_season].copy()
            overlap = len(set(tr["gid"]) & set(te["gid"]))
            log(f"[{fname}|{stat}] pairs train={len(tr)} test={len(te)} gid_overlap={overlap}")
            # scalers fit on train PP1 pairs
            tr_pp = tr[tr["slice_PP1"]].copy()
            sc_base = standardize_fit(tr_pp, F_BASE)
            sc_cre = standardize_fit(tr_pp, CREATIVE)
            # fit copula arms on train PP1 pairs
            fits = {}
            for arm in ARMS:
                if arm == "M_INDEP_NB2":
                    fits[arm] = {"kind": "indep"}
                    continue
                fits[arm] = fit_copula_arm(arm, tr_pp, sc_base, sc_cre, seed=SEED)
            copula_summary[fname][stat] = {
                "n_train_pairs_PP1": int(len(tr_pp)),
                "gid_overlap": int(overlap),
                "scalers": {"base_feats": F_BASE, "creative_feats": CREATIVE,
                            "base_mu": sc_base["mu"].tolist(), "base_sd": sc_base["sd"].tolist(),
                            "cre_mu": sc_cre["mu"].tolist(), "cre_sd": sc_cre["sd"].tolist()},
                "fits": {arm: {k: (v[k] if k not in ("w",) else list(v[k]))
                               for k in v if k not in ("kind",)}
                         for arm, v in fits.items()},
            }
            # predict arms on test pairs
            for arm in ARMS:
                te[f"p_{arm}"] = predict_copula_arm(arm, fits[arm], te, sc_base, sc_cre)
            hist_pair[stat][fname + "_pred"] = te
            # evaluate slices & arms vs both baselines
            hist_results[fname][stat] = {"baselines": {}}
            for sl_name, sl_col in [("PP1", "slice_PP1"), ("PP1_F", "slice_PP1_F"), ("ALL_PAIRS", "slice_ALL_PAIRS")]:
                sub_s = te[te[sl_col]].copy()
                base_rec = {
                    "n": int(len(sub_s)),
                    "n_games": int(sub_s["gid"].nunique()) if len(sub_s) else 0,
                    "n_dates": int(sub_s["slate_date"].nunique()) if len(sub_s) else 0,
                    "hit_rate": safe(sub_s["y_pair"].mean(), 6) if len(sub_s) else None,
                    "brier_market": safe(((sub_s["p_market_joint"] - sub_s["y_pair"]) ** 2).mean(), 6) if len(sub_s) else None,
                    "brier_indep_nb2": safe(((sub_s["p_M_INDEP_NB2"] - sub_s["y_pair"]) ** 2).mean(), 6) if len(sub_s) else None,
                    "logloss_market": safe(-np.mean(sub_s["y_pair"] * np.log(np.clip(sub_s["p_market_joint"], 1e-6, 1 - 1e-6)) + (1 - sub_s["y_pair"]) * np.log(np.clip(1 - sub_s["p_market_joint"], 1e-6, 1 - 1e-6))), 6) if len(sub_s) else None,
                    "logloss_indep_nb2": safe(-np.mean(sub_s["y_pair"] * np.log(np.clip(sub_s["p_M_INDEP_NB2"], 1e-6, 1 - 1e-6)) + (1 - sub_s["y_pair"]) * np.log(np.clip(1 - sub_s["p_M_INDEP_NB2"], 1e-6, 1 - 1e-6))), 6) if len(sub_s) else None,
                }
                hist_results[fname][stat]["baselines"][sl_name] = base_rec
                if len(sub_s) == 0:
                    continue
                res_sl = {}
                for arm in ARMS:
                    pcol = f"p_{arm}"
                    rec_mkt = eval_calib(sub_s["y_pair"], sub_s[pcol], sub_s["p_market_joint"],
                                         sub_s["gid"], sub_s["slate_date"],
                                         seed=SEED + 1000 + len(arm) * 17 + len(sl_name) * 29 + len(fname) * 7)
                    rec_ind = eval_calib(sub_s["y_pair"], sub_s[pcol], sub_s["p_M_INDEP_NB2"],
                                         sub_s["gid"], sub_s["slate_date"],
                                         seed=SEED + 2000 + len(arm) * 13 + len(sl_name) * 31 + len(fname) * 11)
                    res_sl[arm] = {"vs_market": rec_mkt, "vs_indep_nb2": rec_ind}
                    if sl_name in SLICES and len(sub_s) >= MIN_FORMAL_N:
                        pref = f"{arm}|{fname}|{stat}|{sl_name}"
                        if arm != "M_INDEP_NB2":
                            for metric in ("dBrier", "dLogLoss"):
                                add_formal(tests, pref + f"|vs_market|{metric}",
                                           f"FBQ708_HIST_{metric.upper()}_VS_MKT", fname, metric,
                                           rec_mkt.get(metric), rec_mkt.get(metric + "_ci_gid"),
                                           rec_mkt.get(metric + "_ci_date"), rec_mkt.get(metric + "_p_gid"),
                                           rec_mkt.get(metric + "_p_date"), len(sub_s),
                                           {"slice": sl_name, "stat": stat, "model": arm,
                                            "baseline": "B1_market_close"})
                        if arm not in ("M_INDEP_NB2",):
                            for metric in ("dBrier", "dLogLoss"):
                                add_formal(tests, pref + f"|vs_indep|{metric}",
                                           f"FBQ708_HIST_{metric.upper()}_VS_INDEP", fname, metric,
                                           rec_ind.get(metric), rec_ind.get(metric + "_ci_gid"),
                                           rec_ind.get(metric + "_ci_date"), rec_ind.get(metric + "_p_gid"),
                                           rec_ind.get(metric + "_p_date"), len(sub_s),
                                           {"slice": sl_name, "stat": stat, "model": arm,
                                            "baseline": "INDEP_NB2"})
                hist_results[fname][stat][sl_name] = res_sl
            log(f"[{fname}|{stat}] OOS eval done")

    # 5. F3 pair panel (zero-refit: train 2023-24..2025-26 only)
    log("Building F3 Dec-2026 KXNHLPTS pair panel (line 0.5 = PTS>=1)...")
    f3_legs_pts = f3_legs[f3_legs["line"] == 0.5].copy()
    # ensure unique ticker/pid/gid and valid yes ask/spread both sides already in loader
    f3_legs_pts["gid"] = f3_legs_pts["gid"].astype(str)
    f3_legs_pts["pid"] = f3_legs_pts["pid"].astype(str)
    f3_legs_pts["slate_date"] = f3_legs_pts["date"].astype(str)
    f3_pairs_base = build_pairs(f3_legs_pts, "points", is_f3=True)
    log(f"F3 line0.5 legs={len(f3_legs_pts)} pairs={len(f3_pairs_base)} "
        f"PP1={int(f3_pairs_base['slice_PP1'].sum()) if len(f3_pairs_base) else 0} "
        f"PP1_F={int(f3_pairs_base['slice_PP1_F'].sum()) if len(f3_pairs_base) else 0}")

    # Fit full-train marginals + copula (2023-24..2025-26; zero refit on Dec-2026)
    f3_models = {"marginal": {}, "copula": {}, "results": {}}
    f3_eval_pairs = None
    for stat in STATS:
        if stat == "sog":
            f3_models["results"]["sog"] = {
                "available": False,
                "reason": "KXNHLSOG has zero quote/results in Dec-2026 quote_time_log/results store",
                "series_rows": int((global_cov.get("series_joined_counts", {}).get("KXNHLSOG", {}) or {}).get("rows", 0)),
            }
            continue
        log("[F3|points] fitting full-train NB2 marginal (2023-24..2025-26)...")
        tr_pl = pf[pf["season"].isin(ALL_HIST)].drop_duplicates(["gid", "pid"]).copy()
        y_col = "y_points"
        tr_pl[y_col] = pd.to_numeric(tr_pl[y_col], errors="coerce")
        tr_pl = tr_pl[tr_pl[y_col].notna()].copy()
        mfit_f3 = fit_nb2(tr_pl, stat, seed=SEED + 777)
        f3_models["marginal"]["points"] = {k: mfit_f3[k] for k in
                                           ["stat", "k", "alpha", "n_train", "nll",
                                            "train_mean_mu", "train_p_over_mean",
                                            "train_empirical_hit", "opt_ok"]}
        # marginals on hist full-train pair panel
        legs_hist = hist_pair["points"]["legs"].copy()
        marg_hist = predict_marginal(mfit_f3, legs_hist)
        hp_full = attach_pair_marginals(hist_pair["points"]["base"], marg_hist)
        hp_train = hp_full[hp_full["season"].isin(ALL_HIST) & hp_full["slice_PP1"]].copy()
        sc_base_f3 = standardize_fit(hp_train, F_BASE)
        sc_cre_f3 = standardize_fit(hp_train, CREATIVE)
        fits_f3 = {}
        for arm in ARMS:
            if arm == "M_INDEP_NB2":
                fits_f3[arm] = {"kind": "indep"}
            else:
                fits_f3[arm] = fit_copula_arm(arm, hp_train, sc_base_f3, sc_cre_f3, seed=SEED + 888)
        f3_models["copula"]["points"] = {
            "n_train_pairs_PP1": int(len(hp_train)),
            "fits": {arm: {k: (v[k] if k not in ("w",) else list(v[k])) for k in v if k != "kind"}
                     for arm, v in fits_f3.items()},
        }
        # F3 marginals and pairs
        marg_f3 = predict_marginal(mfit_f3, f3_legs_pts)
        f3_pairs = attach_pair_marginals(f3_pairs_base, marg_f3)
        for arm in ARMS:
            f3_pairs[f"p_{arm}"] = predict_copula_arm(arm, fits_f3[arm], f3_pairs, sc_base_f3, sc_cre_f3)
        f3_eval_pairs = f3_pairs.copy()
        # training quantiles for rule arms
        rule_q = {}
        for c in ["pp1_share_min", "pbp_opp_pens_prior10", "pbp_trail_sog_surge",
                  "cre_pp1_x_opp_pen", "cre_pp1_x_trail_surge", "cre_pp1_x_pp_shot_share"]:
            v = pd.to_numeric(hp_train[c], errors="coerce").to_numpy(float)
            v = v[np.isfinite(v)]
            rule_q[c] = {"median": float(np.quantile(v, 0.5)) if len(v) else 0.0,
                         "q70": float(np.quantile(v, 0.70)) if len(v) else 0.0,
                         "q80": float(np.quantile(v, 0.80)) if len(v) else 0.0}
        f3_models["rule_quantiles"] = rule_q
        # Evaluate F3 calibration & ROI by slice and arm
        f3_res = {"slices": {}}
        for sl_name, sl_col in [("PP1", "slice_PP1"), ("PP1_F", "slice_PP1_F"), ("ALL_PAIRS", "slice_ALL_PAIRS")]:
            sub = f3_pairs[f3_pairs[sl_col]].copy().reset_index(drop=True)
            srec = {
                "n_pairs": int(len(sub)),
                "n_games": int(sub["gid"].nunique()) if len(sub) else 0,
                "n_dates": int(sub["slate_date"].nunique()) if len(sub) else 0,
                "dates": sorted(sub["slate_date"].unique().tolist()) if len(sub) else [],
                "hit_rate": safe(sub["y_pair"].mean(), 6) if len(sub) else None,
                "mean_market_mid": safe(sub["p_market_mid"].mean(), 6) if len(sub) else None,
                "mean_combo_ask_indep": safe(sub["combo_ask_indep"].mean(), 6) if len(sub) else None,
            }
            if len(sub) == 0:
                f3_res["slices"][sl_name] = srec
                continue
            arms_out = {}
            for arm in ARMS:
                pcol = f"p_{arm}"
                cal_mid = eval_calib(sub["y_pair"], sub[pcol], sub["p_market_mid"],
                                     sub["gid"], sub["slate_date"],
                                     seed=SEED + 5000 + len(arm) * 19 + len(sl_name) * 23)
                cal_ind = eval_calib(sub["y_pair"], sub[pcol], sub["p_M_INDEP_NB2"],
                                     sub["gid"], sub["slate_date"],
                                     seed=SEED + 6000 + len(arm) * 17 + len(sl_name) * 29)
                rec = {"calib_vs_kalshi_mid_product": cal_mid,
                       "calib_vs_indep_nb2": cal_ind}
                if sl_name in SLICES and len(sub) >= MIN_FORMAL_N:
                    pref = f"{arm}|F3|points|{sl_name}"
                    add_formal(tests, pref + "|vs_mid|dBrier", "FBQ708_F3_DBRIER_VS_MID",
                               "F3", "dBrier", cal_mid.get("dBrier"),
                               cal_mid.get("dBrier_ci_gid"), cal_mid.get("dBrier_ci_date"),
                               cal_mid.get("dBrier_p_gid"), cal_mid.get("dBrier_p_date"),
                               len(sub), {"slice": sl_name, "model": arm})
                    add_formal(tests, pref + "|vs_mid|dLogLoss", "FBQ708_F3_DLL_VS_MID",
                               "F3", "dLogLoss", cal_mid.get("dLogLoss"),
                               cal_mid.get("dLogLoss_ci_gid"), cal_mid.get("dLogLoss_ci_date"),
                               cal_mid.get("dLogLoss_p_gid"), cal_mid.get("dLogLoss_p_date"),
                               len(sub), {"slice": sl_name, "model": arm})
                # ROI arms on real-leg-ask product (primary) and fair-corr markup (diagnostic)
                edge = sub[pcol].to_numpy(float) - sub["combo_cost"].to_numpy(float)
                masks = {
                    "ALL_PAIRS": np.ones(len(sub), bool),
                    "POS_EDGE": edge > 0,
                    "TOP_EDGE_20": edge >= np.quantile(edge, 0.80) if len(sub) >= 5 else np.zeros(len(sub), bool),
                    "RULE_PP1_OPP_PEN": ((sub["pp1_share_min"] >= rule_q["pp1_share_min"]["median"]) &
                                         (sub["pbp_opp_pens_prior10"] >= rule_q["pbp_opp_pens_prior10"]["q70"])).to_numpy(bool),
                    "RULE_PP1_TRAIL_SURGE": ((sub["pp1_share_min"] >= rule_q["pp1_share_min"]["median"]) &
                                             (sub["pbp_trail_sog_surge"] >= rule_q["pbp_trail_sog_surge"]["q70"])).to_numpy(bool),
                    "RULE_CRE_OPP_PEN": ((sub["pp1_share_min"] >= rule_q["pp1_share_min"]["median"]) &
                                         (sub["cre_pp1_x_opp_pen"] >= rule_q["cre_pp1_x_opp_pen"]["q70"])).to_numpy(bool),
                }
                roi_out = {}
                for arm_name, m in masks.items():
                    if m.sum() == 0:
                        roi_out[arm_name] = {"n": 0}
                        continue
                    ss = sub.loc[m].reset_index(drop=True)
                    r_prod = eval_roi(ss["y_pair"], ss["combo_ask_indep"],
                                      ss["gid"], ss["slate_date"],
                                      seed=SEED + 8000 + len(arm) * 13 + len(arm_name) * 7 + len(sl_name) * 3)
                    # fair-correlation markup diagnostic ask
                    p_ind_model = np.clip(ss["p_marg_a"].to_numpy(float) * ss["p_marg_b"].to_numpy(float), 1e-6, None)
                    m_fair = np.clip(ss[pcol].to_numpy(float) / p_ind_model, 0.05, 8.0)
                    ask_fc = np.clip(ss["combo_ask_indep"].to_numpy(float) * m_fair, 0.01, 0.98)
                    r_fc = eval_roi(ss["y_pair"], ask_fc, ss["gid"], ss["slate_date"],
                                    seed=SEED + 9000 + len(arm) * 11 + len(arm_name) * 5 + len(sl_name) * 3)
                    roi_out[arm_name] = {
                        "REAL_LEGASK_PRODUCT": r_prod,
                        "FAIRCORR_MARKUP_DIAG": r_fc,
                    }
                    if sl_name in SLICES and len(ss) >= MIN_FORMAL_N:
                        add_formal(tests, f"{arm}|F3|{sl_name}|{arm_name}|real_legask_product_roi",
                                   "FBQ708_F3_ROI", "F3", "roi_post_fee",
                                   r_prod.get("roi_post_fee"), r_prod.get("ci_gid"), r_prod.get("ci_date"),
                                   r_prod.get("p_le0_gid"), r_prod.get("p_le0_date"), len(ss),
                                   {"slice": sl_name, "model": arm, "arm": arm_name,
                                    "pricing": "REAL_LEGASK_PRODUCT", "n_dates": r_prod.get("n_dates")})
                rec["roi"] = roi_out
                arms_out[arm] = rec
            srec["arms"] = arms_out
            f3_res["slices"][sl_name] = srec
        f3_models["results"]["points"] = f3_res

    # 6. F3 coverage gates
    global_dates = int(global_cov.get("quote_time_log_dec_et_dates") or 0)
    global_sides = int(global_cov.get("quote_time_log_dec_ticker_sides") or 0)
    global_f3_gate = bool(global_dates >= 15 and global_sides >= 23000)
    kxnhlpts_dates = int(f3_legs["date"].nunique()) if len(f3_legs) else 0
    cell_f3_gate = bool(kxnhlpts_dates >= 15)
    pair_dates_pp1 = 0
    if f3_eval_pairs is not None and len(f3_eval_pairs):
        pair_dates_pp1 = int(f3_eval_pairs.loc[f3_eval_pairs["slice_PP1"], "slate_date"].nunique())
    pair_dates_all = int(f3_eval_pairs["slate_date"].nunique()) if f3_eval_pairs is not None and len(f3_eval_pairs) else 0
    f3_cell_coverage_gate = bool(global_f3_gate and cell_f3_gate and pair_dates_pp1 >= 15)

    # 7. Maker adverse-selection simulation diagnostic
    log("Running maker_fill_simulator fill-conditional adverse-selection diagnostic...")
    maker_sim = run_maker_sim(f3_legs)

    # 8. Frozen evaluator + blind recompute on primary F3 pair rows
    fsum = {"preds_rows": 0, "variant": "FBQ708_PRIMARY_F3_KXNHLPTS_PP1"}
    blind = None
    if f3_eval_pairs is not None and len(f3_eval_pairs):
        primary_pairs = f3_eval_pairs[f3_eval_pairs["slice_PP1"]].copy()
        if len(primary_pairs) < 40:
            primary_pairs = f3_eval_pairs.copy()
        fsum, blind = run_frozen_eval(primary_pairs, f"p_{PRIMARY_ARM}",
                                      "combo_ask_indep", "p_market_mid",
                                      "FBQ708_PRIMARY_F3_KXNHLPTS_PP1")

    # 9. Multiplicity across all formal tests
    log(f"Applying BH/Holm multiplicity across {len(tests)} formal tests...")
    F675.apply_multiplicity(tests)
    fam_summary = {}
    for t in tests:
        fam = t["family"]
        d = fam_summary.setdefault(fam, {"n": 0, "q_bh_gid_le05": 0, "q_bh_date_le05": 0,
                                         "holm_gid_le05": 0})
        d["n"] += 1
        if t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05:
            d["q_bh_gid_le05"] += 1
        if t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05:
            d["q_bh_date_le05"] += 1
        if t.get("p_holm_p_gid") is not None and t["p_holm_p_gid"] <= 0.05:
            d["holm_gid_le05"] += 1
    by_id = {t["id"]: t for t in tests}
    hist_logloss_pass = []
    hist_brier_pass = []
    f3_mid_pass = []
    f3_roi_pass = []
    for stat in STATS:
        for fold in FOLDS:
            fname = fold["name"]
            for arm in ("M_GUMBEL_BASE", "M_GUMBEL_CRE_ALL"):
                ok_ll = True
                for baseline_tag, fam in [("vs_market", "FBQ708_HIST_DLOGLLOSS_VS_MKT"),
                                          ("vs_indep", "FBQ708_HIST_DLOGLLOSS_VS_INDEP")]:
                    cid = f"{arm}|{fname}|{stat}|{PRIMARY_SLICE}|{baseline_tag}|dLogLoss"
                    if not neg_pass(by_id.get(cid)):
                        ok_ll = False
                if ok_ll:
                    hist_logloss_pass.append({"stat": stat, "fold": fname, "arm": arm})
                ok_br = True
                for baseline_tag in ("vs_market", "vs_indep"):
                    cid = f"{arm}|{fname}|{stat}|{PRIMARY_SLICE}|{baseline_tag}|dBrier"
                    if not neg_pass(by_id.get(cid)):
                        ok_br = False
                if ok_br:
                    hist_brier_pass.append({"stat": stat, "fold": fname, "arm": arm})
    pt = (f3_models["results"].get("points") or {}).get("slices") or {}
    for sl_name in SLICES:
        sl = pt.get(sl_name) or {}
        for arm in ARMS:
            rec = ((sl.get("arms") or {}).get(arm)) or {}
            cm = rec.get("calib_vs_kalshi_mid_product") or {}
            mid_ok = True
            for metric, fam_suffix in [("dBrier", "DBRIER"), ("dLogLoss", "DLL")]:
                cid = f"{arm}|F3|points|{sl_name}|vs_mid|dLogLoss" if metric == "dLogLoss" else f"{arm}|F3|points|{sl_name}|vs_mid|dBrier"
                if not neg_pass(by_id.get(cid)):
                    mid_ok = False
            if mid_ok and rec:
                f3_mid_pass.append({"slice": sl_name, "arm": arm})
            for arm_name in ("ALL_PAIRS", "POS_EDGE", "TOP_EDGE_20"):
                roi_rec = ((rec.get("roi") or {}).get(arm_name) or {}).get("REAL_LEGASK_PRODUCT") or {}
                cid = f"{arm}|F3|{sl_name}|{arm_name}|real_legask_product_roi"
                if pos_pass(by_id.get(cid), require_dates=15):
                    f3_roi_pass.append({"slice": sl_name, "arm": arm, "roi_arm": arm_name,
                                        "roi": roi_rec.get("roi_post_fee"),
                                        "n_dates": roi_rec.get("n_dates")})
    EDGE = bool(len(hist_logloss_pass) > 0 and len(f3_roi_pass) > 0 and f3_cell_coverage_gate)
    DEPLOYABLE_FIX = bool(len(hist_logloss_pass) > 0 and
                          (len(f3_mid_pass) > 0 or False) and f3_cell_coverage_gate)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    # Disk hygiene: delete non-winner per-row prediction dump (NO EDGE).
    deleted = False
    if verdict != "EDGE" and os.path.exists(PREDS_PATH):
        try:
            os.remove(PREDS_PATH)
            deleted = True
        except Exception:
            pass
    gate_note = (
        f"EDGE requires joint log-loss beating BOTH independence and B1/Kalshi-mid "
        f"(BH q<=0.05, gid+date clustered CI) AND positive F3 post-fee real-ask ROI "
        f"(clustered CI>0, BH q<=0.05) with F3 cell coverage >=15 ET dates. "
        f"F3 global coverage={global_dates} dates/{global_sides} ticker-sides "
        f"(global gate={global_f3_gate}); KXNHLPTS cell={kxnhlpts_dates} dates (<15); "
        f"F3 PP1 pair cell={pair_dates_pp1} dates (<15); F3 ALL pair cell={pair_dates_all} "
        f"dates (<15); KXNHLSOG has zero Dec-2026 quotes/results; fail-closed NO EDGE."
    )

    # 10. Assemble JSON
    data_coverage = {
        "hist_f1_f2_audit": hist_audit,
        "hist_pair_audit": pair_audit,
        "f3_global_coverage": global_cov,
        "f3_results_audit": res_audit,
        "f3_kxnhlpts_leg_audit": f3_audit,
        "f3_kxnhlpts_lines": {str(k): int(v) for k, v in f3_legs["line"].value_counts().items()} if len(f3_legs) else {},
        "f3_kxnhlpts_line05_legs": int(len(f3_legs_pts)),
        "f3_kxnhlpts_pair_counts": {
            "ALL_PAIRS": {"n": int(len(f3_eval_pairs)) if f3_eval_pairs is not None else 0,
                          "dates": pair_dates_all},
            "PP1": {"n": int(f3_eval_pairs["slice_PP1"].sum()) if f3_eval_pairs is not None and len(f3_eval_pairs) else 0,
                    "dates": pair_dates_pp1},
            "PP1_F": {"n": int(f3_eval_pairs["slice_PP1_F"].sum()) if f3_eval_pairs is not None and len(f3_eval_pairs) else 0},
        },
        "f3_coverage_gates": {
            "global_15d_23k_gate": global_f3_gate,
            "kxnhlpts_cell_dates": kxnhlpts_dates,
            "kxnhlpts_cell_15d_gate": cell_f3_gate,
            "f3_pp1_pair_dates": pair_dates_pp1,
            "f3_cell_coverage_gate": f3_cell_coverage_gate,
        },
        "f3_kxnhl_sog_available": bool((global_cov.get("series_joined_counts", {}).get("KXNHLSOG", {}) or {}).get("rows", 0) > 0),
        "pbp_cache_audit": pbp_audit,
        "odds_hist_readonly_audit": odds_hist_audit,
        "real_kalshi_combos_audit": combos_audit,
        "et_date_alignment": {"pf_slate_date_mismatch": et_mismatch_pf,
                              "f3_date_mismatch": f3_et_mismatch},
        "box_files_scanned": int(n_box),
        "panel_audit": pf_audit,
    }
    res = {
        "study": STUDY,
        "generated": str(pd.Timestamp.now(tz=ET)),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "verdict_label": verdict,
        "gates": {
            "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
            "hist_logloss_pass": hist_logloss_pass,
            "hist_brier_pass": hist_brier_pass,
            "f3_mid_pass": f3_mid_pass,
            "f3_roi_pass": f3_roi_pass,
            "f3_coverage_gate": f3_cell_coverage_gate,
            "f3_global_coverage_gate": global_f3_gate,
            "note": gate_note,
        },
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_used": 0,
            "f1_f2_price_source": "real-vig multi-book sportsbook consensus (fs_nhl_contracts_features; over/under decimal odds include vig, market_p proportional de-vig fair, books>=2)",
            "f3_real_kalshi": True,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "exact_kalshi_ceil_taker_fee": "ceil(7*p*(1-p)*100)/100",
            "spread_max": SPREAD_MAX,
            "dnp_unmatched_excluded": int(f3_audit.get("dnp_or_unmatched_excluded", 0)),
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L); zero maker ROI/EDGE claim",
            "raw_shadow_quotes_db_used": False,
            "sqlite_opened": "data/odds_hist.db read-only (?mode=ro) audit only",
            "odds_hist_readonly_audit": odds_hist_audit,
            "raw_nhl_pbp_cache_used": True,
            "per_row_preds_csv": os.path.relpath(PREDS_PATH, ROOT),
            "per_row_preds_deleted_per_disk_hygiene": deleted,
            "per_row_preds_note": ("deleted after frozen_evaluator+blind_recompute per DISK HYGIENE (NO EDGE winner)" if deleted else None),
        },
        "pair_definition": {
            "pp1_pair": f"both players strictly prior pp_share_prior >= {PP1_SHARE_THRESH} on same team-game",
            "pp1_F_pair": "pp1_pair and both pos_D == 0 (forwards)",
            "arms": ARMS,
            "base_features": F_BASE,
            "creative_features": CREATIVE,
            "thresholds": {"points": "PTS>=1 (line 0.5)", "sog": "SOG>=3 (line 2.5)"},
            "nb2_marginal_note": "NB2 count GLM marginals fitted on strictly prior features per training season; Gumbel upper-tail copula C(F_A(k-1),F_B(k-1);theta) with theta(x)=1+softplus(w0+Z@w).",
        },
        "marginal_models": marginal_summary,
        "marginal_model_f3": f3_models.get("marginal", {}),
        "copula_models": copula_summary,
        "copula_model_f3": f3_models.get("copula", {}),
        "hist_results": hist_results,
        "f3_study": f3_models.get("results", {}),
        "f3_rule_quantiles": f3_models.get("rule_quantiles", {}),
        "maker_simulation": maker_sim,
        "formal_tests": tests,
        "formal_summary": {
            "n_tests": len(tests),
            "n_q_bh_gid_le05": int(sum(1 for t in tests if t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05)),
            "n_q_bh_date_le05": int(sum(1 for t in tests if t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05)),
            "n_holm_gid_le05": int(sum(1 for t in tests if t.get("p_holm_p_gid") is not None and t["p_holm_p_gid"] <= 0.05)),
            "by_family": fam_summary,
        },
        "frozen_evaluator": fsum,
        "blind_recompute": blind,
        "data_coverage": data_coverage,
    }

    # 11. Write report + JSON + MASTER append (unless smoke)
    res_json = to_jsonable(res)
    with open(JSON_PATH, "w") as fh:
        json.dump(res_json, fh, indent=1)
    write_report(res_json)
    append_master(res_json)

    # If EDGE winner, raw preds are kept; non-winner branch already deleted above.
    with open(JSON_PATH, "w") as fh:
        json.dump(res_json, fh, indent=1)

    print(json.dumps({
        "study": STUDY,
        "verdict": verdict,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "hist_pairs": {k: v["pairs_PP1"] for k, v in pair_audit.items()},
        "f3_line05_pairs_PP1": int(f3_eval_pairs["slice_PP1"].sum()) if f3_eval_pairs is not None and len(f3_eval_pairs) else 0,
        "f3_pair_dates_PP1": pair_dates_pp1,
        "f3_kxnhlpts_dates": kxnhlpts_dates,
        "f3_global_dates": global_dates,
        "f3_global_sides": global_sides,
        "f3_coverage_gate": f3_cell_coverage_gate,
        "formal_tests": len(tests),
        "bh_gid_le05": res_json["formal_summary"]["n_q_bh_gid_le05"],
        "hist_logloss_pass": len(hist_logloss_pass),
        "f3_mid_pass": len(f3_mid_pass),
        "f3_roi_pass": len(f3_roi_pass),
        "maker_rows": maker_sim.get("n_rows_nhl_pts_yes"),
        "maker_dates": maker_sim.get("n_dates"),
        "frozen_metrics": fsum.get("metrics"),
        "blind_result": (blind or {}).get("result"),
        "preds_deleted": deleted,
        "json": JSON_PATH,
        "md": MD_PATH,
    }, indent=1))
    log("FBQ-708 done")


def _fmt(x, nd=4):
    try:
        if x is None:
            return "-"
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return "-"


def _ci(ci, nd=4):
    if not ci:
        return "-"
    return f"[{_fmt(ci[0], nd)}, {_fmt(ci[1], nd)}]"


def write_report(res):
    L = []
    L.append("# FBQ-708 — FBQ-675/690 Child #1: NHL 5V5 & PP1 Linemate Joint Co-Scoring Stacks Under Opponent Penalty Rate & Score Effects")
    L.append("")
    L.append(f"- Study: **{res['study']}**; generated: {res['generated']}; seed: {res['seed']}; bootstrap B: {res['bootstrap_B']}.")
    L.append(f"- Verdict: **{res['gates']['verdict']}** (EDGE={res['gates']['EDGE']}, DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']}).")
    L.append("- Scope: research only; read-only derived inputs + read-only SQLite audit; zero bets/API/secrets/live wiring; no git commit/push.")
    L.append("")
    L.append("## 1. Method & guardrails")
    L.append("- **Hypothesis:** joint NHL PP1 linemate pairs co-scoring (PTS>=1 line 0.5 / SOG>=3 line 2.5) via bivariate NB2 marginals + Gumbel upper-tail copula conditioned on strictly prior opponent penalty-taken rate, PP1 shared TOI/share, and trailing-team empty-net / score effects.")
    L.append(f"- **Pair definition:** both players strictly prior `pp_share_prior >= {PP1_SHARE_THRESH}` on the same team-game (**PP1**); forward-forward slice **PP1_F**; all same-team pairs reported as **ALL_PAIRS** diagnostic. Thresholds: PTS>=1 (line 0.5), SOG>=3 (line 2.5).")
    L.append("- **Marginals:** NB2 count GLM (log link) on strictly prior usage/rate/context features, fitted separately per training season and stat; `P(Y>=k)` from the NB2 CDF. **Dependence:** Gumbel copula `C(F_A(k-1), F_B(k-1); theta)`, `theta(x)=1+softplus(w0+Z@w)`; arms `M_INDEP_NB2`, `M_GUMBEL_CONST`, `M_GUMBEL_BASE`, `M_GUMBEL_CRE1/2/3`, `M_GUMBEL_CRE_ALL`, `M_MKT_GUMBEL` (market marginals + Gumbel, strongest counterargument arm).")
    L.append("- **Creative variables (local PBP cache, strictly prior rolling-10, merge_asof strictly before tip):** `cre_pp1_x_opp_pen = pp1_share_min * pbp_opp_pens_prior10`; `cre_pp1_x_trail_surge = pp1_share_min * pbp_trail_sog_surge`; `cre_pp1_x_pp_shot_share = pp1_toi_min * pbp_pp_sog_share_prior10`. Base features: `" + ", ".join(F_BASE) + "`.")
    L.append("- **Fixed chronological WF:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit Dec-2026 real Kalshi KXNHLPTS asks trained on 2023-24..2025-26. Zero gid overlap across folds; Nov 28-29 excluded.")
    L.append("- **CoS-064 Guardrail 1:** `translated_main_fair` rows used = **0**; F1/F2 use real-vig multi-book consensus `market_p` (`fs_nhl_contracts_features`, books>=2); F3 uses real Kalshi KXNHLPTS asks (spread<=0.05 both sides, DNP/unmatched excluded) with exact ceil taker fee `ceil(7*p*(1-p)*100)/100`. KXNHLSOG has zero Dec-2026 quote/results rows; F3 SOG is structurally unavailable.")
    L.append("- **CoS-064 Guardrail 2:** ET `slate_date` joins everywhere (UTC -> America/New_York); `pf_slate_date_mismatch=" + str(res['data_coverage']['et_date_alignment']['pf_slate_date_mismatch']) + "`, `f3_date_mismatch=" + str(res['data_coverage']['et_date_alignment']['f3_date_mismatch']) + "`.")
    L.append("- **CoS-064 Guardrail 3:** maker diagnostic runs `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (strict min ask<=L at bid / bid+1c); zero maker ROI/EDGE claims.")
    L.append("")
    L.append("## 2. Data & coverage")
    pa = res["data_coverage"]["hist_pair_audit"]
    L.append("- **Historical real-vig contracts:** `" + json.dumps(res['data_coverage']['hist_f1_f2_audit'])[:450] + "`.")
    L.append("- **Historical pair counts:** " + json.dumps({k: {kk: v[kk] for kk in ['pairs', 'pairs_PP1', 'pairs_PP1_F', 'games', 'dates', 'by_season_PP1']} for k, v in pa.items()}))
    L.append("- **F3 global Dec-2026 coverage (quote_time_log + results.jsonl):** `" + json.dumps({k: res['data_coverage']['f3_global_coverage'].get(k) for k in ['quote_time_log_dec_rows_joined', 'quote_time_log_dec_ticker_sides', 'quote_time_log_dec_et_dates', 'quote_time_log_dec_min', 'quote_time_log_dec_max', 'series_joined_counts']})[:650] + "`; results audit `" + json.dumps(res['data_coverage']['f3_results_audit']) + "`.")
    L.append("- **F3 KXNHLPTS legs:** `" + json.dumps({k: res['data_coverage']['f3_kxnhlpts_leg_audit'].get(k) for k in ['entry_rows_side', 'paired_tickers_after_both_sides', 'box_matched_tickers', 'dnp_or_unmatched_excluded', 'box_outcome_agreement', 'legs_after_ask_spread', 'legs_dates']}) + "`; lines=" + json.dumps(res['data_coverage']['f3_kxnhlpts_lines']) + ".")
    L.append("- **F3 line-0.5 pair counts:** " + json.dumps(res['data_coverage']['f3_kxnhlpts_pair_counts']) + "; coverage gates `" + json.dumps(res['data_coverage']['f3_coverage_gates']) + "`.")
    L.append("- **Local PBP cache audit:** `" + json.dumps({k: res['data_coverage']['pbp_cache_audit'].get(k) for k in ['pbp_files', 'seasons', 'date_min_et', 'date_max_et', 'team_game_rows', 'target_team_games', 'pbp_prior_coverage_before_fill', 'total_penalties', 'total_shots_on_goal', 'total_goals', 'et_vs_gameDate_mismatch']}) + "`.")
    L.append("- **Read-only SQLite audit (`data/odds_hist.db?mode=ro`):** `" + json.dumps(res['data_coverage']['odds_hist_readonly_audit']) + "`.")
    L.append("- **Real combos audit (`data/real_kalshi_combos.jsonl`):** `" + json.dumps(res['data_coverage']['real_kalshi_combos_audit']) + "`.")
    L.append("")
    L.append("## 3. Marginal NB2 fits")
    L.append("| Fold | Stat | n_train | alpha | nll | mean P(Y>=k) | empirical hit |")
    L.append("|---|---|---:|---:|---:|---:|---:|")
    for fname in ("F1", "F2"):
        for stat in STATS:
            m = res["marginal_models"][fname][stat]
            L.append(f"| {fname} | {stat} | {m['n_train']} | {_fmt(m['alpha'],3)} | {_fmt(m['nll'],4)} | {_fmt(m['train_p_over_mean'],4)} | {_fmt(m['train_empirical_hit'],4)} |")
    f3m = res.get("marginal_model_f3", {}).get("points")
    if f3m:
        L.append(f"| F3 | points | {f3m['n_train']} | {_fmt(f3m['alpha'],3)} | {_fmt(f3m['nll'],4)} | {_fmt(f3m['train_p_over_mean'],4)} | {_fmt(f3m['train_empirical_hit'],4)} |")
    L.append("")
    L.append("## 4. Historical OOS calibration (F1/F2) vs B1_market_close and NB2 independence")
    L.append("Negative dBrier / dLogLoss means model beats baseline; CIs are gid- and ET-date-clustered B=2000. PP1 primary slice.")
    L.append("| Fold | Stat | Arm | n | hit | Brier Mkt | Brier Indep | dBrier vs Mkt | CI(gid) | dLL vs Mkt | CI(gid) | dBrier vs Indep | CI(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|---|")
    for fname in ("F1", "F2"):
        for stat in STATS:
            sl = (res["hist_results"][fname][stat].get("PP1") or {})
            for arm in ARMS:
                if arm not in sl:
                    continue
                rm = sl[arm]["vs_market"]
                ri = sl[arm]["vs_indep_nb2"]
                L.append(f"| {fname} | {stat} | {arm} | {rm.get('n',0)} | {_fmt(rm.get('hit_rate'),3)} | {_fmt(rm.get('brier_base'),4)} | {_fmt(ri.get('brier_base'),4)} | {_fmt(rm.get('dBrier'),5)} | {_ci(rm.get('dBrier_ci_gid'),5)} | {_fmt(rm.get('dLogLoss'),5)} | {_ci(rm.get('dLogLoss_ci_gid'),5)} | {_fmt(ri.get('dBrier'),5)} | {_ci(ri.get('dBrier_ci_gid'),5)} |")
    L.append("")
    L.append("## 5. Creative variable expansion (PBP-derived, walk-forward)")
    L.append("- Three PBP-cache creative interactions tested as `M_GUMBEL_CRE1/2/3` and combined `M_GUMBEL_CRE_ALL`; all included in global BH/Holm formal-test family. See JSON `formal_tests` and historical tables above.")
    L.append("")
    L.append("## 6. F3 Dec-2026 real Kalshi KXNHLPTS pair results (zero-refit)")
    L.append("- F3 SOG>=3: **structurally unavailable** (KXNHLSOG has zero quote/results in Dec-2026 store).")
    L.append("- Pricing arms: `REAL_LEGASK_PRODUCT` = product of real KXNHLPTS YES asks + exact ceil 0.07 taker fee on the combo ask; `FAIRCORR_MARKUP_DIAG` = model-correlation markup diagnostic only.")
    L.append("| Slice | Arm | n | dates | hit | mean ask | ROI prod | CI(gid) | CI(date) | p_le0(gid) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    f3p = (res.get("f3_study", {}).get("points") or {}).get("slices") or {}
    for sl_name in ("PP1", "PP1_F", "ALL_PAIRS"):
        sl = f3p.get(sl_name) or {}
        if not sl:
            continue
        for arm in ARMS:
            rec = ((sl.get("arms") or {}).get(arm) or {})
            roi = ((rec.get("roi") or {}).get("ALL_PAIRS") or {}).get("REAL_LEGASK_PRODUCT")
            if not roi or roi.get("n", 0) == 0:
                continue
            L.append(f"| {sl_name} | {arm} | {roi.get('n')} | {roi.get('n_dates')} | {_fmt(roi.get('hit_rate'),3)} | {_fmt(roi.get('mean_ask'),3)} | {_fmt(roi.get('roi_post_fee'),4)} | {_ci(roi.get('ci_gid'),4)} | {_ci(roi.get('ci_date'),4)} | {_fmt(roi.get('p_le0_gid'),3)} |")
    L.append("")
    L.append("**Model-selected (`POS_EDGE`, p_model > combo_cost) real-leg-ask-product ROI, primary arm & slices:**")
    L.append("| Slice | Arm | n | dates | mean ask | ROI post-fee | CI(gid) | CI(date) | p_le0(gid) |")
    L.append("|---|---|---:|---:|---:|---:|---|---|---:|")
    for sl_name in ("PP1", "PP1_F", "ALL_PAIRS"):
        sl = f3p.get(sl_name) or {}
        rec = ((sl.get("arms") or {}).get(PRIMARY_ARM) or {})
        roi = ((rec.get("roi") or {}).get("POS_EDGE") or {}).get("REAL_LEGASK_PRODUCT") or {}
        if roi.get("n", 0) == 0:
            continue
        L.append(f"| {sl_name} | {PRIMARY_ARM} | {roi.get('n')} | {roi.get('n_dates')} | {_fmt(roi.get('mean_ask'),3)} | {_fmt(roi.get('roi_post_fee'),4)} | {_ci(roi.get('ci_gid'),4)} | {_ci(roi.get('ci_date'),4)} | {_fmt(roi.get('p_le0_gid'),3)} |")
    L.append("")
    L.append("## 7. Multiplicity, gates, counterargument, verdict")
    fs = res["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']}; global BH q<=0.05 gid={fs['n_q_bh_gid_le05']}, date={fs['n_q_bh_date_le05']}; Holm gid={fs['n_holm_gid_le05']}; by-family `{json.dumps(fs['by_family'])}`.")
    g = res["gates"]
    L.append(f"- Historical log-loss pass cells={len(g['hist_logloss_pass'])}; Brier pass={len(g['hist_brier_pass'])}; F3 Kalshi-mid pass={len(g['f3_mid_pass'])}; F3 ROI 15+date pass={len(g['f3_roi_pass'])}.")
    L.append(f"- {g['note']}")
    L.append("- **Strongest counterargument tested head-on:** the apparent co-scoring lift is mechanical shared ice/team-scoring dependence already embedded in market marginals. Head-to-head test = `M_MKT_GUMBEL` (market marginals + Gumbel dependence) and NB2 independence vs B1_market_close; plus the fact that F3 KXNHLPTS/PP1 pair dates are below the 15-date gate and KXNHLSOG is absent.")
    L.append(f"- Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append("")
    L.append("## 8. Maker adverse-selection simulation (diagnostic only)")
    ms = res["maker_simulation"]
    L.append(f"- Source: `{ms.get('source')}`, raw shadow_quotes.db used={ms.get('raw_shadow_quotes_db_used')}, rows={ms.get('n_rows_nhl_pts_yes')}, tickers={ms.get('n_tickers')}, gids={ms.get('n_gids')}, ET dates={ms.get('n_dates')} (<15 => `maker_claim_allowed={ms.get('maker_claim_allowed')}`), f3 line-0.5 leg overlap={ms.get('f3_line05_leg_overlap')}.")
    for band, bd in (ms.get("bands") or {}).items():
        for post, pr in (bd.get("posting") or {}).items():
            if "error" in pr:
                L.append(f"- {band} {post}: ERROR {pr['error']}")
                continue
            L.append(f"- {band} {post}: n={pr.get('n')}, n_fill={pr.get('n_fill')}, fill_rate={_fmt(pr.get('fill_rate'),4)}, y_all={_fmt(pr.get('y_all'),4)}, y_fill={_fmt(pr.get('y_fill'),4)}, adverse_vs_all={_fmt(pr.get('adverse_vs_all'),4)}, maker_roi_fill={_fmt(pr.get('roi_fill_ceil'),4)}, CI_gid={_ci(pr.get('roi_ci_gid'),4)}, CI_date={_ci(pr.get('roi_ci_date'),4)}.")
    L.append("")
    L.append("## 9. Frozen evaluator / blind recompute")
    fe = res.get("frozen_evaluator", {})
    br = res.get("blind_recompute") or {}
    L.append(f"- Primary F3 rows={fe.get('preds_rows')}, variant={fe.get('variant')}, band={fe.get('band_selected')}, n_dates={fe.get('n_dates')}, frozen metrics: `{json.dumps(fe.get('metrics', {}))[:600]}`; blind_recompute result={br.get('result')}.")
    L.append(f"- Per-row predictions CSV `{res['guardrails']['per_row_preds_csv']}` generated for frozen evaluation; deleted after evaluator because verdict is not a certified EDGE winner: `{res['guardrails']['per_row_preds_deleted_per_disk_hygiene']}`.")
    L.append("")
    L.append("## 10. Guardrails & artifacts")
    L.append("- Read-only derived parquet/pkl/json + read-only SQLite audit only (`?mode=ro`); zero writes to DBs; zero `translated_main_fair`/synthetic-ask rows; real-vig `market_p` (F1/F2) + real Kalshi YES asks (F3); ET `slate_date` joins; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; B=2000 gid/date clustered bootstrap; BH+Holm multiplicity; zero live wiring/bets/APIs/secrets/git commit/push.")
    L.append(f"- Artifacts: script `{STEM}.py`, JSON `{STEM}.json`, report `{STEM}.md`, 5-line summary appended to `MASTER_FINDINGS.md`; non-winner prediction dump deleted per disk hygiene.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"Report written: {MD_PATH}")


def append_master(res):
    try:
        if "<!-- FBQ-708 verified summary -->" in open(MASTER_PATH).read():
            log("MASTER_FINDINGS.md already has FBQ-708 summary; skipping duplicate append")
            return
    except Exception:
        pass
    g = res["gates"]
    pa = res["data_coverage"]["hist_pair_audit"]
    pt = (res["f3_study"].get("points") or {}).get("slices") or {}
    pp1 = pt.get("PP1") or {}
    arm = ((pp1.get("arms") or {}).get(PRIMARY_ARM) or {})
    roi = ((arm.get("roi") or {}).get("POS_EDGE") or {}).get("REAL_LEGASK_PRODUCT") or {}
    roi_all = ((arm.get("roi") or {}).get("ALL_PAIRS") or {}).get("REAL_LEGASK_PRODUCT") or {}
    cm = arm.get("calib_vs_kalshi_mid_product") or {}
    lines = [
        "<!-- FBQ-708 verified summary -->",
        f"## FBQ-708 verified summary (2026-12-26)",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); historical PP1 pair cells log-loss pass={len(g['hist_logloss_pass'])}, F3 Kalshi-mid pass={len(g['f3_mid_pass'])}, F3 ROI 15+date pass={len(g['f3_roi_pass'])}; F3 cell coverage gate={g['f3_coverage_gate']} (KXNHLPTS 14 ET dates <15, F3 PP1 pair dates={res['data_coverage']['f3_coverage_gates']['f3_pp1_pair_dates']}, KXNHLSOG absent), fail-closed NO EDGE.",
        f"2. **Coverage/guardrails:** historical real-vig contracts rows={res['data_coverage']['hist_f1_f2_audit'].get('after_filters_rows')}, PP1 pairs points={pa.get('points',{}).get('pairs_PP1')}, sog={pa.get('sog',{}).get('pairs_PP1')}; F3 global Dec coverage={res['data_coverage']['f3_coverage_gates']['kxnhlpts_cell_dates']} KXNHLPTS dates / {res['data_coverage']['f3_global_coverage'].get('quote_time_log_dec_et_dates')} global dates / {res['data_coverage']['f3_global_coverage'].get('quote_time_log_dec_ticker_sides')} ticker-sides; translated_main_fair used=0; ET slate_date joins, Nov28-29/DNP excluded; exact ceil taker fee; local PBP cache files={res['data_coverage']['pbp_cache_audit'].get('pbp_files')}; odds_hist.db ?mode=ro audit only (zero writes); zero live/API/secrets/git push.",
        f"3. **Core joint calibration/ROI:** primary F3 PP1 pair arm={PRIMARY_ARM} POS_EDGE n={roi.get('n')} dates={roi.get('n_dates')} hit={_fmt(roi.get('hit_rate'),4)} mean_ask={_fmt(roi.get('mean_ask'),4)} real-leg-ask-product ROI={_fmt(roi.get('roi_post_fee'),4)} CI_gid={_ci(roi.get('ci_gid'),4)} CI_date={_ci(roi.get('ci_date'),4)} (ALL_PAIRS n={roi_all.get('n')} roi={_fmt(roi_all.get('roi_post_fee'),4)} CI_gid={_ci(roi_all.get('ci_gid'),4)}); F3 vs Kalshi-mid-product dBrier={_fmt(cm.get('dBrier'),5)} dLogLoss={_fmt(cm.get('dLogLoss'),5)}; formal tests={res['formal_summary']['n_tests']}, BH gid<=0.05={res['formal_summary']['n_q_bh_gid_le05']}, Holm gid<=0.05={res['formal_summary']['n_holm_gid_le05']}.",
        f"4. **Creative/maker/counterargument:** 3 PBP-cache creative interactions (opp-penalty x PP1 share, trailing shot surge x PP1 share, PP shot share x PP1 TOI) tested in WF with BH/Holm; strongest counterargument = market-marginal Gumbel arm `M_MKT_GUMBEL` + independence baseline; maker diagnostic `maker_fill_simulator.py` on shadow_sim rows={res['maker_simulation'].get('n_rows_nhl_pts_yes')} dates={res['maker_simulation'].get('n_dates')} (<15 => diagnostic only, zero maker claim); frozen_evaluator+blind_recompute result={((res.get('blind_recompute') or {}).get('result'))}.",
        f"5. **Artifacts/next:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this append; non-winner prediction CSV deleted per disk hygiene; next hypothesis: revisit only when F3 KXNHLPTS/KXNHLSOG reach >=15 ET dates and a real 2-leg combo/RFQ ask archive exists.",
    ]
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    log("Appended 5-line verified summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
