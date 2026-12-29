#!/usr/bin/env python3
"""FBQ-581: Cross-Sport Equation Transfer (From FBQ-529/530 Dispersion):
NHL Coach Empty-Net Pull-Timing Survival/Hazard Model x Goalie GSAx Volatility
for Alt-Totals & Team Totals.

Research only. Zero live wiring, zero bets/API calls, no credential reads, no
SQLite opened at all (derived parquet/pkl/json/gz PBP cache only). All new files
stay under research/freebuff_runs/.

Model (causal, expanding walk-forward):
  * Empirical empty-net (EN) pull-timing survival/hazard function estimated from
    the read-only local NHL PBP cache (research/nightly_deep_2026-12-04/nhl_pbp_cache):
    traction states in P3 with T-3:00..T-0:30 remaining and trailing margin 1-2,
    situationCode digit 0 = goalie pulled, goal events by the leading team while
    the trailing team's goalie is pulled = EN goals. Pull probability, EN-goal
    hazard by trailing margin x time bucket and team/coach-proxy tendency
    (empirical-Bayes shrunk to league; coach id is absent from local schemas, so
    franchise team is the coach proxy as in FBQ-363, with available 2023-24 coach
    names audited).
  * 5v5+PP non-EN goal model: NB2 (negative-binomial) ridge regression for each
    team's non-empty-net goals (lam_t) with bivariate shared-Poisson coupling
    (lam3) on an 18x18 PMF grid -> Skellam/NB2-style joint goal distribution.
  * Empty-net jump: per-team q_t computed by coupling the base PMF's trailing
    margin probabilities P(trail by 1/2) with the empirical pull hazard x EN-goal
    hazard x shrunk team/coach-proxy tendency; jump magnitudes w1/w2 from actual
    historical EN counts; convolved over the base grid.
  * Goalie GSAx shrinkage and volatility: prior-season MoneyPuck GSAx/60
    empirical-Bayes shrunk (icetime/(icetime+18000), clipped) plus heavy-shrink
    variant (icetime+36000) and GSAx volatility (std of low/medium/high-danger
    xGoals-minus-goals per-60 rates); attached to both goalies.
  * Head-to-head residual models use offset logit(B1_market_close / F3 mid) and
    add hazard, GSAx-vol and t2735u creative features.

Benchmarks:
  * F1 (2023-24 -> 2024-25) & F2 (2023-24..2024-25 -> 2025-26): strictly
    B1_market_close = real-vig closing total/over/ML anchors from
    research/nhl_factors/games_analysis.pkl (shared FBQ-496 builder); zero
    translated_main_fair rows; zero synthetic fair==ask rows. Team-total lines
    are also built historically with a market-anchored empirical team-score
    residual baseline from close_tot/close_p_ml (no Kalshi team-total series
    exists in the Dec-2026 quote panel; noted as limitation).
  * F3 (Dec-2026, full 15+ ET slate_date quote_time_log + results.jsonl):
    real Kalshi KXNHLTOTAL / KXNHLSPREAD asks (spread<=0.05, exact ceil taker
    fee, DNP/scalar excluded), ET slate_date from game_start_utc, Nov 28-29
    excluded.
  * Maker diagnostic runs maker_fill_simulator.py against
    fbq404_work/shadow_sim.parquet (zero KXNHLTOTAL/KXNHLSPREAD overlap; no
    maker-priced ROI/EDGE claim is made).

Multiplicity / inference: B=2000 game- and ET-date-clustered bootstrap, BH and
Holm correction across all formal cells; n>=20 per formal cell.

Notes:
  * Reuses existing read-only shared helpers from FBQ-496 / FBQ-463 and the
    FBQ-558 data-builder (no edits to those files; no heavy output dumps).
  * Local compute only (Python + NumPy + SciPy + pandas + DuckDB); compact
    JSON/Markdown printed/saved.
"""
from __future__ import annotations

import glob
import gzip
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln, logit as sp_logit
from scipy.stats import poisson, nbinom

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time() - T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq581_eq_nhl_empty_net_hazard_survival_goalie_gsax_totals"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FBQ558_PATH = os.path.join(HERE, "fbq558_nhl_zero_inflated_poisson_skellam_shutout_alt_totals.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
PBP_DIR = os.path.join(ROOT, "research", "nightly_deep_2026-12-04", "nhl_pbp_cache")
MONEYPUCK_GLOB = os.path.join(HERE, "ext007_work", "cache", "moneypuck_goalies_*.csv")
TMP_PREDS = os.path.join(HERE, "_fbq581_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq581_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq581_tmp_claim.json")

STUDY = "FBQ-581"
SEED = 5812026
B_BOOT = int(os.environ.get("FBQ581_B", "2000"))
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
BAD_MMDD = {"11-28", "11-29"}
MIN_CELL = 20

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_YEAR = {"2023-24": 2023, "2024-25": 2024, "2025-26": 2025, "2026-27": 2026}
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
SPREAD_LINES = [1.5, 2.5]
TEAM_LINES = [1.5, 2.5, 3.5, 4.5, 5.5]
BANDS = [("35_70", 0.35, 0.7000001), ("75_89", 0.75, 0.8900001)]
PRIMARY_BAND = "35_70"
MODELS = ["v581_pmf", "v581_hazard", "v581_gsax", "v581_full"]
RESID_TAGS = ["v581_hazard", "v581_gsax", "v581_full"]
ARMS = ["ALL", "YES", "NO", "ELITE_GOALIE", "EN_HAZ_HIGH", "GSAX_VOL_HIGH", "EDGE_POS"]
GRID_N = 18
LAM_RIDGE = 5.0
NB2_L2 = 5.0
HAZ_K = 20.0
EN_WINDOW = (30.0, 180.0)  # T-0:30 .. T-3:00 remaining in P3


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m558 = _load("fbq558_mod", FBQ558_PATH)
m496 = m558.m496
sim = m558.sim
safe = m558.safe
fee_taker_ceil = m558.fee_taker_ceil
boot_mean = m558.boot_mean
boot_ratio = m558.boot_ratio
add_formal = m558.add_formal
apply_multiplicity = m558.apply_multiplicity
_json_clean = m558._json_clean
_fmt = m558._fmt
_ci = m558._ci
fit_offset_logit = m496.fit_offset_logit
predict_offset_logit = m496.predict_offset_logit

LAM_FEATS = m558.LAM_FEATS

# Feature sets: pmf raw structural; hazard residual; gsax-vol residual; full.
FEATURE_SETS = {
    "total": {
        "v581_hazard": ["f_pmf_edge", "en_haz_sum", "en_haz_team", "en_haz_opp",
                        "p_trail1_mean", "p_trail2_mean", "pull_mult_mean",
                        "en_mult_mean", "f_lam_total_gap", "f_lam_margin_abs",
                        "f_pace"],
        "v581_gsax": ["f_pmf_edge", "f_goalie_elite", "gsax_sum", "gsax_diff",
                      "gsax_absdiff", "gsax_heavy_sum", "gsax_vol_sum",
                      "gsax_vol_diff", "gsaa_sum", "sv_sum", "backup_any",
                      "gsax_sum_x_pace", "gsax_vol_x_close", "backup_x_gsax_vol"],
        "v581_full": ["f_pmf_edge", "en_haz_sum", "en_haz_team", "en_haz_opp",
                      "p_trail1_mean", "p_trail2_mean", "pull_mult_mean",
                      "en_mult_mean", "f_lam_total_gap", "f_lam_margin_abs",
                      "f_pace", "f_goalie_elite", "gsax_sum", "gsax_diff",
                      "gsax_absdiff", "gsax_heavy_sum", "gsax_vol_sum",
                      "gsax_vol_diff", "gsaa_sum", "sv_sum", "backup_any",
                      "gsax_sum_x_pace", "gsax_vol_x_close", "backup_x_gsax_vol",
                      "f_save_edge_sum", "f_ppg_edge_sum", "f_en_proxy",
                      "f_lam_margin_abs", "en_haz_sum_x_gsax"],
    },
    "spread": {
        "v581_hazard": ["f_pmf_edge", "en_haz_team", "en_haz_opp",
                        "p_trail1_team", "p_trail1_max", "p_trail2_mean",
                        "pull_mult_diff", "en_mult_diff", "f_lam_margin",
                        "f_lam_total_gap", "f_pace"],
        "v581_gsax": ["f_pmf_edge", "f_goalie_edge", "gsax_sum", "gsax_diff",
                      "gsax_heavy_diff", "gsax_vol_sum", "gsax_vol_diff",
                      "gsax_vol_team", "gsaa_diff", "sv_diff", "backup_diff",
                      "team_gsax_diff", "gsax_sum_x_pace", "gsax_vol_x_close",
                      "backup_x_gsax_vol"],
        "v581_full": ["f_pmf_edge", "en_haz_team", "en_haz_opp",
                      "p_trail1_team", "p_trail1_max", "p_trail2_mean",
                      "pull_mult_diff", "en_mult_diff", "f_lam_margin",
                      "f_lam_total_gap", "f_pace", "f_goalie_edge",
                      "gsax_sum", "gsax_diff", "gsax_heavy_diff",
                      "gsax_vol_sum", "gsax_vol_diff", "gsax_vol_team",
                      "gsaa_diff", "sv_diff", "backup_diff", "team_gsax_diff",
                      "gsax_sum_x_pace", "gsax_vol_x_close", "backup_x_gsax_vol",
                      "f_save_edge_team", "f_ppg_edge_team", "f_rest_diff",
                      "en_haz_sum_x_gsax"],
    },
    "team_total": {
        "v581_hazard": ["f_pmf_edge", "en_haz_team", "en_haz_opp",
                        "p_trail1_team", "p_trail1_max", "p_trail2_mean",
                        "pull_mult_diff", "en_mult_diff", "f_lam_margin",
                        "f_lam_total_gap", "f_pace"],
        "v581_gsax": ["f_pmf_edge", "f_goalie_edge", "gsax_sum", "gsax_diff",
                      "gsax_heavy_diff", "gsax_vol_sum", "gsax_vol_diff",
                      "gsax_vol_team", "gsaa_diff", "sv_diff", "backup_diff",
                      "team_gsax_diff", "gsax_sum_x_pace", "gsax_vol_x_close",
                      "backup_x_gsax_vol"],
        "v581_full": ["f_pmf_edge", "en_haz_team", "en_haz_opp",
                      "p_trail1_team", "p_trail1_max", "p_trail2_mean",
                      "pull_mult_diff", "en_mult_diff", "f_lam_margin",
                      "f_lam_total_gap", "f_pace", "f_goalie_edge",
                      "gsax_sum", "gsax_diff", "gsax_heavy_diff",
                      "gsax_vol_sum", "gsax_vol_diff", "gsax_vol_team",
                      "gsaa_diff", "sv_diff", "backup_diff", "team_gsax_diff",
                      "gsax_sum_x_pace", "gsax_vol_x_close", "backup_x_gsax_vol",
                      "f_save_edge_team", "f_ppg_edge_team", "f_rest_diff",
                      "en_haz_sum_x_gsax"],
    },
}


# ---------------------------------------------------------------------------
# Empirical PBP empty-net pull-timing survival/hazard extraction
# ---------------------------------------------------------------------------
def _parse_clock(t):
    try:
        s = str(t)
        if ":" in s:
            m, sec = s.split(":")
            return int(float(m)) * 60 + int(float(sec))
        return int(float(s))
    except Exception:
        return None


def _pbp_play_time(p):
    for k in ("timeInPeriod", "time"):
        if p.get(k) is not None:
            v = _parse_clock(p.get(k))
            if v is not None:
                return v
    return None


def parse_pbp_hazard():
    """Parse local PBP cache -> state-level trailing rows in P3 T-3:00..T-0:30.

    Returns (states, tg): states has one row per PBP play-state of the trailing
    team in the window (gid, season_year, date, team, margin, rem, bucket,
    pulled, en_goal); tg is the team-game trailing summary (any_pulled,
    en_goals, first_pull_rem, ...).
    """
    log("parsing local PBP cache for empirical empty-net pull-timing hazard ...")
    fs = sorted(glob.glob(os.path.join(PBP_DIR, "*.json.gz")))
    rows = []
    n_files = 0
    n_games = 0
    for f in fs:
        base = os.path.basename(f)
        yr = int(base[:4])
        if yr not in (2023, 2024, 2025, 2026):
            continue
        try:
            with gzip.open(f, "rt") as fh:
                d = json.load(fh)
        except Exception:
            continue
        n_files += 1
        gid = str(d.get("id") or base.split(".")[0])
        date = d.get("gameDate")
        if not date and d.get("startTimeUTC"):
            date = m496.utc_to_et_date(d.get("startTimeUTC"))
        if not date:
            continue
        ht = d.get("homeTeam") or {}
        at = d.get("awayTeam") or {}
        home_id = ht.get("id")
        away_id = at.get("id")
        h_abbr = m496.norm_team(ht.get("abbrev"))
        a_abbr = m496.norm_team(at.get("abbrev"))
        plays = d.get("plays") or []
        if not plays:
            continue
        def _key(x):
            per = int(x.get("period") or 0)
            t = _pbp_play_time(x) or 0
            so = int(x.get("sortOrder") or 0)
            return (per, t, so)
        plays = sorted(plays, key=_key)
        hs = 0
        as_ = 0
        any_state = False
        for p in plays:
            per = int(p.get("period") or 0)
            if per != 3:
                if p.get("homeScore") is not None and p.get("awayScore") is not None:
                    hs = int(p.get("homeScore"))
                    as_ = int(p.get("awayScore"))
                continue
            tsec = _pbp_play_time(p)
            if tsec is None:
                continue
            rem = 1200.0 - float(tsec)
            typ = str(p.get("type") or p.get("typeDescKey") or "")
            sc = str(p.get("situationCode") or "")
            pre_h, pre_a = hs, as_
            post_h = p.get("homeScore")
            post_a = p.get("awayScore")
            if post_h is None or post_a is None:
                post_h, post_a = pre_h, pre_a
            if EN_WINDOW[0] <= rem <= EN_WINDOW[1] and len(sc) == 4:
                diff = pre_h - pre_a
                trail = None
                trail_side = None
                margin = None
                lead_id = None
                if diff > 0:
                    trail_side, trail, margin, lead_id = "away", a_abbr, diff, home_id
                elif diff < 0:
                    trail_side, trail, margin, lead_id = "home", h_abbr, -diff, away_id
                if trail is not None and margin in (1, 2):
                    away_pulled = sc[0] == "0"
                    home_pulled = sc[3] == "0"
                    pulled = away_pulled if trail_side == "away" else home_pulled
                    owner = p.get("owner")
                    is_en = 1.0 if (typ == "goal" and pulled and owner is not None
                                     and lead_id is not None
                                     and str(owner) == str(lead_id)) else 0.0
                    bucket = int(min(4, max(0, (rem - EN_WINDOW[0]) // 30.0)))
                    rows.append((gid, yr, str(date), trail, int(margin), float(rem),
                                 bucket, int(bool(pulled)), float(is_en)))
                    any_state = True
            hs = int(post_h)
            as_ = int(post_a)
        if any_state:
            n_games += 1
    states = pd.DataFrame(rows, columns=["gid", "season_year", "date", "team",
                                         "margin", "rem", "bucket", "pulled", "en_goal"])
    if len(states) == 0:
        return states, states, {"n_files": n_files, "n_games": n_games}
    tg_rows = []
    for (gid, yr, date, team, margin), z in states.groupby(
            ["gid", "season_year", "date", "team", "margin"], sort=False):
        pulled_any = int(z["pulled"].max())
        fpr = np.nan
        zp = z[z["pulled"] == 1]
        if len(zp):
            fpr = float(zp["rem"].max())
        en_goals = float(z["en_goal"].sum())
        tg_rows.append(dict(gid=gid, season_year=int(yr), date=str(date), team=team,
                            margin=int(margin), n_states=int(len(z)),
                            pulled_states=int(z["pulled"].sum()),
                            any_pulled=pulled_any, first_pull_rem=fpr,
                            en_goals=en_goals, en_any=int(en_goals > 0)))
    tg = pd.DataFrame(tg_rows)
    diag = {
        "n_files": int(n_files), "n_games_with_window": int(n_games),
        "n_state_rows": int(len(states)), "n_teamgame_rows": int(len(tg)),
        "seasons": {str(k): int(v) for k, v in states["season_year"].value_counts().items()},
        "pull_rate_by_margin": {str(m): safe(float(tg.loc[tg["margin"] == m, "any_pulled"].mean()))
                                for m in (1, 2)},
        "en_rate_given_pull_by_margin": {
            str(m): safe(float(tg.loc[(tg["margin"] == m) & (tg["any_pulled"] == 1), "en_any"].mean()))
            for m in (1, 2)},
        "en_goals_total": float(tg["en_goals"].sum()),
        "pulled_state_share_by_margin_bucket": {},
    }
    for m in (1, 2):
        for b in range(5):
            z = states[(states["margin"] == m) & (states["bucket"] == b)]
            if len(z):
                diag["pulled_state_share_by_margin_bucket"][f"m{m}_b{b}"] = {
                    "n": int(len(z)), "pulled_share": safe(float(z["pulled"].mean())),
                    "en_goal_rate": safe(float(z["en_goal"].mean())),
                }
    log(f"PBP parsed: games_with_window={diag['n_games_with_window']} "
        f"states={diag['n_state_rows']} teamgames={diag['n_teamgame_rows']} "
        f"pull_rate={diag['pull_rate_by_margin']}")
    return states, tg, diag


def fit_hazard_params(states, tg, train_seasons):
    """Fit empirical league hazard + shrunk team/coach-proxy tendency on train seasons."""
    years = [SEASON_YEAR[s] for s in train_seasons if s in SEASON_YEAR]
    tg_tr = tg[tg["season_year"].isin(years)].copy()
    st_tr = states[states["season_year"].isin(years)].copy()
    if len(tg_tr) == 0:
        return {"lg_pull": {1: 0.6, 2: 0.75}, "lg_en_pull": {1: 0.45, 2: 0.45},
                "lg_pull_all": 0.6, "lg_en_all": 0.45,
                "team_mult": {}, "diag": {}}
    lg_pull = {m: float(tg_tr.loc[tg_tr["margin"] == m, "any_pulled"].mean())
               for m in (1, 2)}
    for m in (1, 2):
        if not np.isfinite(lg_pull[m]):
            lg_pull[m] = 0.6
    lg_en_pull = {}
    for m in (1, 2):
        z = tg_tr[(tg_tr["margin"] == m) & (tg_tr["any_pulled"] == 1)]
        lg_en_pull[m] = float(z["en_any"].mean()) if len(z) > 5 else 0.45
    lg_pull_all = float(tg_tr["any_pulled"].mean())
    zp = tg_tr[tg_tr["any_pulled"] == 1]
    lg_en_all = float(zp["en_any"].mean()) if len(zp) > 5 else 0.45
    team_mult = {}
    for tm, z in tg_tr.groupby("team"):
        n = len(z)
        sp = float(z["any_pulled"].sum())
        se = float(z["en_any"].sum())
        pr = (sp + HAZ_K * lg_pull_all) / (n + HAZ_K)
        er = (se + HAZ_K * lg_en_all) / (n + HAZ_K)
        pm = float(np.clip(pr / max(lg_pull_all, 1e-6), 0.4, 2.0))
        em = float(np.clip(er / max(lg_en_all, 1e-6), 0.4, 2.5))
        team_mult[str(tm)] = (pm, em)
    # onset/timing diagnostics by trailing margin and time bucket
    onset = {}
    for m in (1, 2):
        z = st_tr[st_tr["margin"] == m]
        onset[str(m)] = {
            "n_states": int(len(z)),
            "pulled_share": safe(float(z["pulled"].mean())) if len(z) else None,
            "en_goal_per_state": safe(float(z["en_goal"].mean())) if len(z) else None,
            "pulled_share_by_bucket": {
                str(b): safe(float(zz["pulled"].mean()))
                for b, zz in z.groupby("bucket") if len(zz) >= 20},
        }
    diag = {
        "train_seasons": list(train_seasons),
        "n_teamgames": int(len(tg_tr)), "n_states": int(len(st_tr)),
        "lg_pull": {str(k): safe(v) for k, v in lg_pull.items()},
        "lg_en_pull": {str(k): safe(v) for k, v in lg_en_pull.items()},
        "lg_pull_all": safe(lg_pull_all), "lg_en_all": safe(lg_en_all),
        "n_teams": int(len(team_mult)),
        "team_mult_pull_range": [safe(min(v[0] for v in team_mult.values())),
                                 safe(max(v[0] for v in team_mult.values()))],
        "team_mult_en_range": [safe(min(v[1] for v in team_mult.values())),
                               safe(max(v[1] for v in team_mult.values()))],
        "onset": onset,
    }
    return {"lg_pull": lg_pull, "lg_en_pull": lg_en_pull,
            "lg_pull_all": lg_pull_all, "lg_en_all": lg_en_all,
            "team_mult": team_mult, "diag": diag}


def build_team_mult_by_date(states, tg, league_diag, dates_all):
    """Causal per-ET-date shrunk team tendency for F3 (games strictly before date)."""
    out = {}
    tg_s = tg.sort_values("date")
    lg_pull_all = float(league_diag.get("lg_pull_all") or 0.6)
    lg_en_all = float(league_diag.get("lg_en_all") or 0.45)
    for d in sorted(set(str(x) for x in dates_all)):
        sub = tg_s[tg_s["date"] < d]
        mult = {}
        for tm, z in sub.groupby("team"):
            n = len(z)
            sp = float(z["any_pulled"].sum())
            se = float(z["en_any"].sum())
            pr = (sp + HAZ_K * lg_pull_all) / (n + HAZ_K)
            er = (se + HAZ_K * lg_en_all) / (n + HAZ_K)
            mult[str(tm)] = (float(np.clip(pr / max(lg_pull_all, 1e-6), 0.4, 2.0)),
                             float(np.clip(er / max(lg_en_all, 1e-6), 0.4, 2.5)))
        out[d] = mult
    return out


# ---------------------------------------------------------------------------
# Goalie prior GSAx shrinkage + volatility maps
# ---------------------------------------------------------------------------
def load_gsax_maps():
    """Return maps keyed (file_season, playerId) of gsax_vol, gsax_heavy, gsax_raw."""
    mp = []
    for p in sorted(glob.glob(MONEYPUCK_GLOB)):
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        d["file_season"] = int(os.path.basename(p).split("_")[-1].split(".")[0])
        mp.append(d)
    if not mp:
        return {}, {}, {}
    ma = pd.concat(mp, ignore_index=True)
    ma = ma[ma["situation"] == "all"].copy()
    ma["playerId"] = ma["playerId"].astype(str)
    ic = pd.to_numeric(ma.get("icetime", 1.0), errors="coerce").fillna(1.0).clip(lower=1.0)
    ma["gsax_raw"] = 3600.0 * (pd.to_numeric(ma["xGoals"], errors="coerce")
                               - pd.to_numeric(ma["goals"], errors="coerce")) / ic
    tiers = []
    for tier in ("lowDanger", "mediumDanger", "highDanger"):
        cx = tier + "xGoals"
        cg = tier + "Goals"
        if cx in ma.columns and cg in ma.columns:
            tiers.append((3600.0 * (pd.to_numeric(ma[cx], errors="coerce")
                                    - pd.to_numeric(ma[cg], errors="coerce")) / ic))
    if tiers:
        ma["gsax_vol"] = pd.concat(tiers, axis=1).std(axis=1, ddof=0)
    else:
        ma["gsax_vol"] = np.abs(ma["gsax_raw"])
    ma["gsax_vol"] = pd.to_numeric(ma["gsax_vol"], errors="coerce").fillna(0.0).clip(0.0, 5.0)
    ma["gsax_heavy"] = (ma["gsax_raw"] * ic / (ic + 36000.0)).clip(-1.5, 1.5)
    ma["gsax_raw"] = ma["gsax_raw"].clip(-3.0, 3.0)
    vol_map = ma.set_index(["file_season", "playerId"])["gsax_vol"].to_dict()
    hvy_map = ma.set_index(["file_season", "playerId"])["gsax_heavy"].to_dict()
    raw_map = ma.set_index(["file_season", "playerId"])["gsax_raw"].to_dict()
    log(f"gsax maps: goalie-seasons={len(ma)} seasons={sorted(ma['file_season'].unique().tolist())} "
        f"vol_mean={ma['gsax_vol'].mean():.3f}")
    return vol_map, hvy_map, raw_map


def attach_gsax_vol(df, prior, vol_map, hvy_map, raw_map):
    out = df.copy()
    for sfx in ("_h", "_a"):
        col = "starter" + sfx
        if col not in out.columns:
            out["gsax_vol" + sfx] = 0.0
            out["gsax_heavy" + sfx] = 0.0
            out["gsax_raw" + sfx] = 0.0
            continue
        ids = out[col].astype(str).tolist()
        seasons = out["season"].astype(str).tolist()
        vv, hh, rr = [], [], []
        for s, pid in zip(seasons, ids):
            fs = prior.get(s)
            key = (fs, pid) if fs is not None else None
            if key is None:
                vv.append(np.nan); hh.append(np.nan); rr.append(np.nan)
            else:
                vv.append(vol_map.get(key, np.nan))
                hh.append(hvy_map.get(key, np.nan))
                rr.append(raw_map.get(key, np.nan))
        out["gsax_vol" + sfx] = pd.to_numeric(pd.Series(vv, index=out.index), errors="coerce").fillna(0.0)
        out["gsax_heavy" + sfx] = pd.to_numeric(pd.Series(hh, index=out.index), errors="coerce").fillna(0.0)
        out["gsax_raw" + sfx] = pd.to_numeric(pd.Series(rr, index=out.index), errors="coerce").fillna(0.0)
    return out


# ---------------------------------------------------------------------------
# NB2 5v5+PP non-EN goal model + bivariate shared-Poisson coupling
# ---------------------------------------------------------------------------
def fit_nb2(Xtr, ytr, l2=NB2_L2, maxiter=250):
    Xtr = np.asarray(Xtr, float)
    y = np.asarray(ytr, float)
    mx = np.nanmean(Xtr, axis=0)
    sx = np.nanstd(Xtr, axis=0)
    mx[~np.isfinite(mx)] = 0.0
    sx[~np.isfinite(sx) | (sx < 1e-9)] = 1.0
    Z = np.column_stack([np.ones(len(Xtr)),
                         np.nan_to_num((Xtr - mx) / sx, nan=0.0, posinf=0.0, neginf=0.0)])

    def fit_pois():
        def obj(b):
            eta = np.clip(Z @ b, -6.0, 4.0)
            lam = np.exp(eta)
            nll = -np.sum(y * np.log(lam + 1e-12) - lam) + 0.5 * l2 * (b[1:] @ b[1:])
            g = Z.T @ (lam - y)
            g[1:] += l2 * b[1:]
            return nll, g
        b0 = np.zeros(Z.shape[1])
        b0[0] = math.log(max(float(np.nanmean(y)), 0.1))
        r = minimize(obj, b0, jac=True, method="L-BFGS-B",
                     options={"maxiter": 150, "maxfun": 300})
        return r.x

    b = fit_pois()
    lam0 = np.exp(np.clip(Z @ b, -6.0, 4.0))
    alpha = float(np.clip(np.mean(((y - lam0) ** 2 - lam0) / np.maximum(lam0 ** 2, 1e-6)),
                          0.01, 2.0))

    def obj_nb(b):
        eta = np.clip(Z @ b, -6.0, 4.0)
        lam = np.exp(eta)
        a = alpha
        ll = (gammaln(y + 1.0 / a) - gammaln(1.0 / a) - gammaln(y + 1.0)
              + (1.0 / a) * np.log(1.0 / (1.0 + a * lam))
              + y * np.log(a * lam / (1.0 + a * lam) + 1e-12))
        nll = -ll.sum() + 0.5 * l2 * (b[1:] @ b[1:])
        d = (y - lam) / (1.0 + a * lam)
        g = Z.T @ (-d)
        g[1:] += l2 * b[1:]
        return nll, g

    r = minimize(obj_nb, b, jac=True, method="L-BFGS-B",
                 options={"maxiter": maxiter, "maxfun": maxiter * 2})
    return {"mx": mx, "sx": sx, "beta": r.x, "alpha": alpha,
            "ok": bool(r.success), "nit": int(r.nit), "train_ll": float(r.fun)}


def pred_nb2(model, X):
    X = np.asarray(X, float)
    Z = np.column_stack([np.ones(len(X)),
                         np.nan_to_num((X - model["mx"]) / model["sx"],
                                       nan=0.0, posinf=0.0, neginf=0.0)])
    lam = np.exp(np.clip(Z @ model["beta"], -6.0, 4.0))
    return lam


def nb2_base_pmf(h, a, alpha, lam3, G=GRID_N):
    N = len(h)
    lamh = h["lam"].to_numpy(float)
    lama = a["lam"].to_numpy(float)
    lam3 = max(float(lam3), 1e-4)
    lh = np.maximum(lamh - lam3, 1e-4)
    la = np.maximum(lama - lam3, 1e-4)
    grid = np.arange(G)
    a = max(float(alpha), 1e-3)
    PX = nbinom.pmf(grid[None, :], n=1.0 / a, p=1.0 / (1.0 + a * lh[:, None]))
    PY = nbinom.pmf(grid[None, :], n=1.0 / a, p=1.0 / (1.0 + a * la[:, None]))
    BP = np.zeros((N, G, G))
    for k in range(G):
        pc = float(poisson.pmf(k, lam3))
        if pc <= 1e-15:
            continue
        BP[:, k:, k:] += pc * np.einsum("nh,na->nha", PX[:, :G - k], PY[:, :G - k])
    return BP


def add_en_jump(base, qh, qa, w1, w2, G=GRID_N):
    fin = np.zeros_like(base)
    eh = [(1.0 - qh), qh * w1, qh * w2]
    ea = [(1.0 - qa), qa * w1, qa * w2]
    for dh in range(3):
        for da in range(3):
            wt = (eh[dh] * ea[da])[:, None, None]
            fin[:, dh:, da:] += wt * base[:, :G - dh, :G - da]
    return fin


def pmf_line_probs_581(fin, lines_total, lines_spread, lines_team=()):
    ii, jj = np.meshgrid(np.arange(GRID_N), np.arange(GRID_N), indexing="ij")
    out = {}
    for L in lines_total:
        m = (ii + jj > L).astype(float)
        out[("total", L)] = np.einsum("nha,ha->n", fin, m)
    for L in lines_spread:
        mh = (ii - jj > L).astype(float)
        ma = (jj - ii > L).astype(float)
        out[("spread_home", L)] = np.einsum("nha,ha->n", fin, mh)
        out[("spread_away", L)] = np.einsum("nha,ha->n", fin, ma)
    for L in lines_team:
        mh = (ii > L).astype(float)
        ma = (jj > L).astype(float)
        out[("team_total_home", L)] = np.einsum("nha,ha->n", fin, mh)
        out[("team_total_away", L)] = np.einsum("nha,ha->n", fin, ma)
    return out


def fit_struct_581(train_games, haz):
    tr = m558.team_rows(train_games, has_target=True)
    y_ne = pd.to_numeric(tr["y_ne"], errors="coerce").to_numpy(float)
    ok = np.isfinite(y_ne)
    tr = tr.loc[ok].reset_index(drop=True)
    y_ne = y_ne[ok]
    nb = fit_nb2(tr[LAM_FEATS].to_numpy(float), y_ne, NB2_L2)
    lam = pred_nb2(nb, tr[LAM_FEATS].to_numpy(float))
    tr["lam"] = lam
    hh = tr[tr["home"] == 1].sort_values("gid")
    aa = tr[tr["home"] == 0].sort_values("gid")
    try:
        cov = float(np.cov(hh["y_ne"].to_numpy(float), aa["y_ne"].to_numpy(float))[0, 1])
    except Exception:
        cov = 0.0
    lam3 = float(np.clip(cov, 0.0, 0.5))
    en_vals = pd.to_numeric(tr["y_en"], errors="coerce").fillna(0).to_numpy(float)
    en_pos = en_vals[en_vals > 0]
    w1 = float(np.mean(en_pos == 1)) if len(en_pos) > 20 else 0.90
    w1 = float(np.clip(w1, 0.55, 0.98))
    coef = sorted([{"feat": f, "coef": safe(c, 6)}
                   for f, c in zip(LAM_FEATS, nb["beta"][1:])],
                  key=lambda x: abs(x["coef"] or 0), reverse=True)[:10]
    st = {"nb": nb, "alpha": nb["alpha"], "lam3": lam3, "w1": w1, "w2": 1.0 - w1,
          "n_train_team_rows": int(len(tr)), "lam_mean": float(lam.mean()),
          "nb_ok": nb["ok"], "nb_nit": nb["nit"], "coef": coef, "haz": haz,
          "q_scale": 1.0}
    # calibrate hazard EN jump scale on train seasons to observed EN occurrence rate
    try:
        h_c, a_c, _ = predict_struct_581(train_games, st)
        pred_mean = 0.5 * (float(h_c["q"].mean()) + float(a_c["q"].mean()))
        obs_rate = float((pd.to_numeric(tr["y_en"], errors="coerce").fillna(0).to_numpy(float) > 0).mean())
        if pred_mean > 1e-6 and obs_rate > 0:
            st["q_scale"] = float(np.clip(obs_rate / pred_mean, 0.5, 3.0))
        st["q_scale_train_pred_mean"] = pred_mean
        st["q_scale_train_obs_rate"] = obs_rate
    except Exception as e:
        st["q_scale_err"] = str(e)
    return st


def _team_mult_lookup(team_series, date_series, haz, team_mult_by_date=None):
    n = len(team_series)
    pm = np.ones(n)
    em = np.ones(n)
    static = haz.get("team_mult", {}) or {}
    for i, (t, d) in enumerate(zip(team_series.astype(str), date_series.astype(str))):
        m = None
        if team_mult_by_date is not None and d in team_mult_by_date:
            m = team_mult_by_date[d].get(t)
        if m is None:
            m = static.get(t)
        if m is not None:
            pm[i], em[i] = m
    return pm, em


def predict_struct_581(games, st, team_mult_by_date=None):
    tr = m558.team_rows(games, has_target=False)
    if "date" not in tr.columns:
        tr["date"] = ""
    lam = pred_nb2(st["nb"], tr[LAM_FEATS].to_numpy(float))
    tr["lam"] = lam
    h = tr[tr["home"] == 1].reset_index(drop=True)
    a = tr[tr["home"] == 0].reset_index(drop=True)
    # align away rows to home gid order
    a_idx = a.copy()
    a_idx["_gid"] = a_idx["gid"].astype(str)
    a_idx = a_idx.drop_duplicates("_gid").set_index("_gid")
    a = a_idx.reindex(h["gid"].astype(str)).reset_index(drop=True)
    a["gid"] = h["gid"].astype(str).to_numpy()
    if len(a) != len(h):
        a = tr[tr["home"] == 0].reset_index(drop=True)
    base = nb2_base_pmf(h, a, st["alpha"], st["lam3"])
    ii, jj = np.meshgrid(np.arange(GRID_N), np.arange(GRID_N), indexing="ij")
    mp = {}
    for m in (1, 2):
        mp[(m, "home")] = np.einsum("nha,ha->n", base, (jj - ii == m).astype(float))
        mp[(m, "away")] = np.einsum("nha,ha->n", base, (ii - jj == m).astype(float))
    haz = st["haz"]
    lg_pull = haz.get("lg_pull", {1: 0.6, 2: 0.75})
    lg_en = haz.get("lg_en_pull", {1: 0.45, 2: 0.45})
    pm_h, em_h = _team_mult_lookup(h["team"], h.get("date", pd.Series([""] * len(h))),
                                   haz, team_mult_by_date)
    pm_a, em_a = _team_mult_lookup(a["team"], a.get("date", pd.Series([""] * len(a))),
                                   haz, team_mult_by_date)
    q_home = np.zeros(len(h))
    q_away = np.zeros(len(a))
    for m in (1, 2):
        # home scores EN when away trails by m (away goalie pulled)
        p_pull_a = np.clip(lg_pull[m] * pm_a, 0.05, 0.98)
        p_en_a = np.clip(lg_en[m] * em_a, 0.02, 0.98)
        q_home += mp[(m, "away")] * p_pull_a * p_en_a
        # away scores EN when home trails by m (home goalie pulled)
        p_pull_h = np.clip(lg_pull[m] * pm_h, 0.05, 0.98)
        p_en_h = np.clip(lg_en[m] * em_h, 0.02, 0.98)
        q_away += mp[(m, "home")] * p_pull_h * p_en_h
    q_scale = float(st.get("q_scale", 1.0) or 1.0)
    q_home = np.clip(q_home * q_scale, 0.001, 0.60)
    q_away = np.clip(q_away * q_scale, 0.001, 0.60)
    fin = add_en_jump(base, q_home, q_away, st["w1"], st["w2"])
    h["q"] = q_home
    a["q"] = q_away
    for m in (1, 2):
        h[f"own_t{m}"] = mp[(m, "home")]
        h[f"opp_t{m}"] = mp[(m, "away")]
        a[f"own_t{m}"] = mp[(m, "away")]
        a[f"opp_t{m}"] = mp[(m, "home")]
    h["pull_mult"] = pm_h
    h["en_mult"] = em_h
    a["pull_mult"] = pm_a
    a["en_mult"] = em_a
    return h, a, fin


# ---------------------------------------------------------------------------
# Ticker-level feature engineering
# ---------------------------------------------------------------------------
def _num(df, c, default=np.nan):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce").to_numpy(float)
    return np.full(len(df), default, dtype=float)


def add_ticker_features_581(df):
    f = df.copy()
    fair = np.clip(_num(f, "fair_b1_yes", 0.5), 0.005, 0.995)
    # use m558 base feature builder for shared team/goalie columns
    try:
        f = m558.add_ticker_features(f)
    except Exception as e:
        log(f"warn m558.add_ticker_features fallback: {e}")
    pmf = np.clip(_num(f, "p_pmf_yes", 0.5), 0.005, 0.995)
    f["f_pmf_edge"] = sp_logit(pmf) - sp_logit(fair)
    lam_h = _num(f, "lam_h", 2.8)
    lam_a = _num(f, "lam_a", 2.8)
    q_h = _num(f, "q_h", 0.18)
    q_a = _num(f, "q_a", 0.18)
    close_tot = _num(f, "close_tot", 6.5)
    close_tot = np.where(np.isfinite(close_tot), close_tot, 6.5)
    is_total = (f["market"] == "total").to_numpy()
    home_side = pd.to_numeric(f.get("side_is_home", np.nan), errors="coerce").fillna(1.0).to_numpy(float) >= 0.5
    # hazard features
    f["en_haz_sum"] = q_h + q_a
    f["en_haz_team"] = np.where(is_total, q_h + q_a, np.where(home_side, q_h, q_a))
    f["en_haz_opp"] = np.where(is_total, 0.0, np.where(home_side, q_a, q_h))
    own1_h = _num(f, "own_t1_h", 0.10)
    own1_a = _num(f, "own_t1_a", 0.10)
    own2_h = _num(f, "own_t2_h", 0.06)
    own2_a = _num(f, "own_t2_a", 0.06)
    f["p_trail1_mean"] = 0.5 * (own1_h + own1_a)
    f["p_trail2_mean"] = 0.5 * (own2_h + own2_a)
    f["p_trail1_team"] = np.where(is_total, 0.5 * (own1_h + own1_a),
                                  np.where(home_side, own1_h, own1_a))
    f["p_trail1_max"] = np.maximum(own1_h, own1_a)
    pm_h = _num(f, "pull_mult_h", 1.0)
    pm_a = _num(f, "pull_mult_a", 1.0)
    em_h = _num(f, "en_mult_h", 1.0)
    em_a = _num(f, "en_mult_a", 1.0)
    f["pull_mult_mean"] = 0.5 * (pm_h + pm_a)
    f["en_mult_mean"] = 0.5 * (em_h + em_a)
    f["pull_mult_diff"] = pm_h - pm_a
    f["en_mult_diff"] = em_h - em_a
    f["f_lam_total_gap"] = (lam_h + lam_a) - close_tot
    f["f_lam_margin_abs"] = np.abs(lam_h - lam_a)
    f["f_lam_margin"] = np.where(is_total, 0.0,
                                 np.where(home_side, lam_h - lam_a, lam_a - lam_h))
    # goalie GSAx shrinkage + volatility
    gsx_h = _num(f, "gsax60_h", 0.0)
    gsx_a = _num(f, "gsax60_a", 0.0)
    gsx_sum = gsx_h + gsx_a
    gsx_diff = gsx_h - gsx_a
    gh_h = _num(f, "gsax_heavy_h", 0.0)
    gh_a = _num(f, "gsax_heavy_a", 0.0)
    gv_h = _num(f, "gsax_vol_h", 0.0)
    gv_a = _num(f, "gsax_vol_a", 0.0)
    f["gsax_sum"] = gsx_sum
    f["gsax_diff"] = gsx_diff
    f["gsax_absdiff"] = np.abs(gsx_diff)
    f["gsax_heavy_sum"] = gh_h + gh_a
    f["gsax_heavy_diff"] = gh_h - gh_a
    f["gsax_vol_sum"] = gv_h + gv_a
    f["gsax_vol_diff"] = np.abs(gv_h - gv_a)
    f["gsax_vol_team"] = np.where(is_total, 0.5 * (gv_h + gv_a),
                                  np.where(home_side, gv_h, gv_a))
    f["team_gsax_diff"] = np.where(home_side, gsx_diff, -gsx_diff)
    gsaa_h = _num(f, "gsaa60_h", 0.0)
    gsaa_a = _num(f, "gsaa60_a", 0.0)
    sv_h = _num(f, "g_sv_reg_h", 0.90)
    sv_a = _num(f, "g_sv_reg_a", 0.90)
    f["gsaa_sum"] = gsaa_h + gsaa_a
    f["gsaa_diff"] = gsaa_h - gsaa_a
    f["sv_sum"] = sv_h + sv_a
    f["sv_diff"] = sv_h - sv_a
    f["backup_any"] = np.maximum(_num(f, "backup_h", 0.0), _num(f, "backup_a", 0.0))
    f["backup_diff"] = _num(f, "backup_h", 0.0) - _num(f, "backup_a", 0.0)
    pace = 0.5 * (_num(f, "pace_mean_h", 60.0) + _num(f, "pace_mean_a", 60.0))
    close_h = _num(f, "close_rate_h", 0.30)
    close_a = _num(f, "close_rate_a", 0.30)
    close_t = np.where(is_total, 0.5 * (close_h + close_a),
                       np.where(home_side, close_h, close_a))
    f["gsax_sum_x_pace"] = f["gsax_sum"] * pace / 120.0
    f["gsax_vol_x_close"] = f["gsax_vol_sum"] * (close_t - 0.30)
    f["backup_x_gsax_vol"] = f["backup_any"] * f["gsax_vol_sum"]
    f["en_haz_sum_x_gsax"] = f["en_haz_sum"] * f["gsax_sum"]
    # main_line / line_rel if available
    if "main_line" not in f.columns:
        f["main_line"] = np.where(is_total, close_tot,
                                  np.where(f["market"] == "team_total", close_tot / 2.0, 6.5))
    line = _num(f, "line", 6.5)
    ml = pd.to_numeric(f["main_line"], errors="coerce")
    ml = ml.fillna(pd.Series(close_tot, index=f.index))
    f["line_rel"] = line - ml.to_numpy(float)
    f["abs_line_rel"] = np.abs(f["line_rel"])
    # keep pi_* harmless for m558 helper columns
    if "pi_h" not in f.columns:
        f["pi_h"] = 0.0
        f["pi_a"] = 0.0
    f["goalie_elite_flag"] = ((np.maximum(np.nan_to_num(sv_h, nan=0.9), np.nan_to_num(sv_a, nan=0.9)) >= 0.915)
                              | (np.maximum(np.nan_to_num(gsaa_h, nan=0.0), np.nan_to_num(gsaa_a, nan=0.0)) >= 1.0)).astype(float)
    f["en_haz_high_flag"] = (f["en_haz_sum"] >= 0.45).astype(float)
    f["gsax_vol_high_flag"] = (f["gsax_vol_sum"] >= 0.30).astype(float)
    f["logit_b1"] = sp_logit(fair)
    f["offset_logit"] = f["logit_b1"]
    return f


# ---------------------------------------------------------------------------
# Historical ticker builder (totals, alt-totals, spreads, team totals)
# ---------------------------------------------------------------------------
def fit_b1_market(tr):
    base = m496.fit_b1_market(tr)
    tr = tr.copy()
    yh = tr["gf_h_fin"].to_numpy(float)
    ya = tr["ga_h_fin"].to_numpy(float)
    X = np.column_stack([np.ones(len(tr)), tr["close_tot"].to_numpy(float),
                         sp_logit(np.clip(tr["close_p_over"].to_numpy(float), 0.01, 0.99)),
                         sp_logit(np.clip(tr["close_p_ml"].to_numpy(float), 0.01, 0.99))])
    bh = np.linalg.lstsq(X, yh, rcond=None)[0]
    rh = yh - X @ bh
    ba = np.linalg.lstsq(X, ya, rcond=None)[0]
    ra = ya - X @ ba
    base.update({"bth": bh, "rth": rh, "bta": ba, "rta": ra})
    return base


def b1_predict_games(mod, te):
    out = m496.b1_predict_games(mod, te)
    X = np.column_stack([np.ones(len(te)), te["close_tot"].to_numpy(float),
                         sp_logit(np.clip(te["close_p_over"].to_numpy(float), 0.01, 0.99)),
                         sp_logit(np.clip(te["close_p_ml"].to_numpy(float), 0.01, 0.99))])
    muh = X @ mod["bth"]
    mua = X @ mod["bta"]
    rth, rta = mod["rth"], mod["rta"]
    for L in TEAM_LINES:
        out[("team_total_home", L)] = np.array([np.mean(rth > (L - m)) for m in muh])
        out[("team_total_away", L)] = np.array([np.mean(rta > (L - m)) for m in mua])
    return out


def merge_haz_feats(df, h, a):
    hh = pd.DataFrame({
        "gid": h["gid"].astype(str).to_numpy(),
        "lam_h": h["lam"].to_numpy(float), "q_h": h["q"].to_numpy(float),
        "own_t1_h": h["own_t1"].to_numpy(float), "own_t2_h": h["own_t2"].to_numpy(float),
        "opp_t1_h": h["opp_t1"].to_numpy(float), "opp_t2_h": h["opp_t2"].to_numpy(float),
        "pull_mult_h": h["pull_mult"].to_numpy(float),
        "en_mult_h": h["en_mult"].to_numpy(float),
    })
    aa = pd.DataFrame({
        "gid": a["gid"].astype(str).to_numpy(),
        "lam_a": a["lam"].to_numpy(float), "q_a": a["q"].to_numpy(float),
        "own_t1_a": a["own_t1"].to_numpy(float), "own_t2_a": a["own_t2"].to_numpy(float),
        "opp_t1_a": a["opp_t1"].to_numpy(float), "opp_t2_a": a["opp_t2"].to_numpy(float),
        "pull_mult_a": a["pull_mult"].to_numpy(float),
        "en_mult_a": a["en_mult"].to_numpy(float),
    })
    out = df.drop(columns=[c for c in hh.columns.tolist() + aa.columns.tolist()
                           if c in df.columns and c != "gid"], errors="ignore")
    out = out.merge(hh, on="gid", how="left").merge(aa, on="gid", how="left")
    return out


def build_hist_tickers(games, b1_pred, h_df, a_df, fin):
    g = games.reset_index(drop=True).copy()
    g["gid"] = g["gid"].astype(str)
    prob = pmf_line_probs_581(fin, TOTAL_LINES, SPREAD_LINES, TEAM_LINES)
    keep = ["gid", "date", "season", "team_h", "team_a", "close_tot",
            "gsaa60_h", "gsaa60_a", "g_sv_reg_h", "g_sv_reg_a",
            "one_win_h", "one_win_a", "close_rate_h", "close_rate_a",
            "shut_for_h", "shut_for_a", "shooting_pct_h", "shooting_pct_a",
            "save_pct_h", "save_pct_a", "ppg_for_h", "ppg_for_a",
            "ppg_against_h", "ppg_against_a", "rest_days_h", "rest_days_a",
            "pace_mean_h", "pace_mean_a", "backup_h", "backup_a",
            "g_rest_h", "g_rest_a", "g_b2b_h", "g_b2b_a", "start_share_h",
            "start_share_a", "g_q_h", "g_q_a", "gsax60_h", "gsax60_a",
            "gsax_vol_h", "gsax_vol_a", "gsax_heavy_h", "gsax_heavy_a",
            "gsax_raw_h", "gsax_raw_a", "b2b_h", "b2b_a"]
    keep = [c for c in keep if c in g.columns]
    rows = []
    for L in TOTAL_LINES:
        z = g[keep].copy()
        z["market"] = "total"
        z["ticker"] = z["gid"] + "|TOTAL|" + str(L)
        z["line"] = L
        z["ticker_team"] = ""
        z["side_is_home"] = np.nan
        z["main_line"] = pd.to_numeric(g["close_tot"], errors="coerce")
        z["y_yes"] = (pd.to_numeric(g["gf_h_fin"], errors="coerce")
                      + pd.to_numeric(g["ga_h_fin"], errors="coerce") > L).to_numpy(float)
        z["fair_b1_yes"] = np.clip(b1_pred[("total", L)], 0.005, 0.995)
        z["p_pmf_yes"] = np.clip(prob[("total", L)], 0.005, 0.995)
        rows.append(z)
    for L in SPREAD_LINES:
        for side, tag in [("home", "spread_home"), ("away", "spread_away")]:
            z = g[keep].copy()
            z["market"] = "spread"
            z["line"] = L
            z["ticker_team"] = np.where(side == "home", z["team_h"], z["team_a"])
            z["side_is_home"] = 1.0 if side == "home" else 0.0
            z["ticker"] = z["gid"] + "|SPREAD|" + side + "|" + str(L)
            m = (pd.to_numeric(g["gf_h_fin"], errors="coerce")
                 - pd.to_numeric(g["ga_h_fin"], errors="coerce")).to_numpy(float)
            z["y_yes"] = (m > L).astype(float) if side == "home" else (-m > L).astype(float)
            z["fair_b1_yes"] = np.clip(b1_pred[(tag, L)], 0.005, 0.995)
            z["p_pmf_yes"] = np.clip(prob[(tag, L)], 0.005, 0.995)
            if "spread_line" in g.columns:
                z["main_line"] = pd.to_numeric(g["spread_line"], errors="coerce")
            else:
                z["main_line"] = pd.to_numeric(g["close_tot"], errors="coerce")
            rows.append(z)
    for L in TEAM_LINES:
        for side, tag in [("home", "team_total_home"), ("away", "team_total_away")]:
            z = g[keep].copy()
            z["market"] = "team_total"
            z["line"] = L
            z["ticker_team"] = np.where(side == "home", z["team_h"], z["team_a"])
            z["side_is_home"] = 1.0 if side == "home" else 0.0
            z["ticker"] = z["gid"] + "|TEAMTOTAL|" + side + "|" + str(L)
            scores = pd.to_numeric(g["gf_h_fin"] if side == "home" else g["ga_h_fin"], errors="coerce")
            z["y_yes"] = (scores > L).to_numpy(float)
            z["fair_b1_yes"] = np.clip(b1_pred[(tag, L)], 0.005, 0.995)
            z["p_pmf_yes"] = np.clip(prob[(tag, L)], 0.005, 0.995)
            z["main_line"] = pd.to_numeric(g["close_tot"], errors="coerce") / 2.0
            rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["gid"] = out["gid"].astype(str)
    out["date"] = out["date"].astype(str)
    if "pi_h" not in out.columns:
        out["pi_h"] = 0.0
        out["pi_a"] = 0.0
    out = merge_haz_feats(out, h_df, a_df)
    out = add_ticker_features_581(out)
    lam_h = _num(out, "lam_h", 2.8); lam_a = _num(out, "lam_a", 2.8)
    q_h = _num(out, "q_h", 0.18); q_a = _num(out, "q_a", 0.18)
    cl = np.where(np.isfinite(_num(out, "close_tot", 6.5)), _num(out, "close_tot", 6.5), 6.5)
    is_total = (out["market"] == "total").to_numpy()
    home_side = pd.to_numeric(out.get("side_is_home", np.nan), errors="coerce").fillna(1.0).to_numpy(float) >= 0.5
    out["en_haz_sum"] = q_h + q_a
    out["en_haz_team"] = np.where(is_total, q_h + q_a, np.where(home_side, q_h, q_a))
    out["en_haz_opp"] = np.where(is_total, 0.0, np.where(home_side, q_a, q_h))
    out["f_lam_total_gap"] = (lam_h + lam_a) - cl
    out["f_lam_margin_abs"] = np.abs(lam_h - lam_a)
    out["f_lam_margin"] = np.where(is_total, 0.0, np.where(home_side, lam_h - lam_a, lam_a - lam_h))
    own1_h = _num(out, "own_t1_h", 0.10); own1_a = _num(out, "own_t1_a", 0.10)
    own2_h = _num(out, "own_t2_h", 0.06); own2_a = _num(out, "own_t2_a", 0.06)
    out["p_trail1_mean"] = 0.5 * (own1_h + own1_a)
    out["p_trail2_mean"] = 0.5 * (own2_h + own2_a)
    out["p_trail1_team"] = np.where(is_total, 0.5 * (own1_h + own1_a),
                                     np.where(home_side, own1_h, own1_a))
    out["p_trail1_max"] = np.maximum(own1_h, own1_a)
    pm_h = _num(out, "pull_mult_h", 1.0); pm_a = _num(out, "pull_mult_a", 1.0)
    em_h = _num(out, "en_mult_h", 1.0); em_a = _num(out, "en_mult_a", 1.0)
    out["pull_mult_mean"] = 0.5 * (pm_h + pm_a)
    out["en_mult_mean"] = 0.5 * (em_h + em_a)
    out["pull_mult_diff"] = pm_h - pm_a
    out["en_mult_diff"] = em_h - em_a
    gv_h = _num(out, "gsax_vol_h", 0.0); gv_a = _num(out, "gsax_vol_a", 0.0)
    out["gsax_vol_sum"] = gv_h + gv_a
    out["gsax_vol_diff"] = np.abs(gv_h - gv_a)
    out["gsax_vol_team"] = np.where(is_total, 0.5 * (gv_h + gv_a), np.where(home_side, gv_h, gv_a))
    out["en_haz_high_flag"] = (out["en_haz_sum"] >= 0.45).astype(float)
    out["gsax_vol_high_flag"] = (out["gsax_vol_sum"] >= 0.30).astype(float)
    out["en_haz_sum_x_gsax"] = out["en_haz_sum"] * _num(out, "gsax_sum", 0.0)
    return out


def build_f3_tickers(f3_panel, f3_games, h, a, fin):
    lines_tot = sorted(pd.to_numeric(f3_panel.loc[f3_panel["market"] == "total", "line"],
                                     errors="coerce").dropna().unique().tolist())
    lines_spr = sorted(pd.to_numeric(f3_panel.loc[f3_panel["market"] == "spread", "line"],
                                     errors="coerce").dropna().unique().tolist())
    prob = pmf_line_probs_581(fin, lines_tot, lines_spr, ())
    gid_arr = h["gid"].astype(str).to_numpy()
    idx = {g: i for i, g in enumerate(gid_arr)}
    out = f3_panel.copy()
    out["gid"] = out["gid"].astype(str)
    pvals = np.full(len(out), np.nan)
    for r_i, (gid, mkt, line, sh) in enumerate(zip(out["gid"], out["market"],
                                                   out["line"], out["side_is_home"])):
        i = idx.get(gid)
        if i is None:
            continue
        if mkt == "total":
            arr = prob.get(("total", float(line)))
        else:
            key = "spread_home" if (pd.notna(sh) and float(sh) >= 0.5) else "spread_away"
            arr = prob.get((key, float(line)))
        if arr is not None:
            pvals[r_i] = arr[i]
    out["p_pmf_yes"] = np.clip(pvals, 0.005, 0.995)
    if "pi_h" not in out.columns:
        out["pi_h"] = 0.0
        out["pi_a"] = 0.0
    if "close_tot" not in out.columns:
        main_tot = f3_games.set_index("gid")["close_tot"].to_dict()
        out["close_tot"] = out["gid"].map(main_tot)
    out["date"] = out["date"].astype(str)
    out["ticker_team"] = out.get("ticker_team", pd.Series("", index=out.index)).fillna("")
    out["side_is_home"] = pd.to_numeric(out["side_is_home"], errors="coerce")
    out["main_line"] = pd.to_numeric(out.get("main_line", 6.5), errors="coerce")
    out = merge_haz_feats(out, h, a)
    out = add_ticker_features_581(out)
    lam_h = _num(out, "lam_h", 2.8); lam_a = _num(out, "lam_a", 2.8)
    q_h = _num(out, "q_h", 0.18); q_a = _num(out, "q_a", 0.18)
    cl = np.where(np.isfinite(_num(out, "close_tot", 6.5)), _num(out, "close_tot", 6.5), 6.5)
    is_total = (out["market"] == "total").to_numpy()
    home_side = pd.to_numeric(out.get("side_is_home", np.nan), errors="coerce").fillna(1.0).to_numpy(float) >= 0.5
    out["en_haz_sum"] = q_h + q_a
    out["en_haz_team"] = np.where(is_total, q_h + q_a, np.where(home_side, q_h, q_a))
    out["en_haz_opp"] = np.where(is_total, 0.0, np.where(home_side, q_a, q_h))
    out["f_lam_total_gap"] = (lam_h + lam_a) - cl
    out["f_lam_margin_abs"] = np.abs(lam_h - lam_a)
    out["f_lam_margin"] = np.where(is_total, 0.0, np.where(home_side, lam_h - lam_a, lam_a - lam_h))
    own1_h = _num(out, "own_t1_h", 0.10); own1_a = _num(out, "own_t1_a", 0.10)
    own2_h = _num(out, "own_t2_h", 0.06); own2_a = _num(out, "own_t2_a", 0.06)
    out["p_trail1_mean"] = 0.5 * (own1_h + own1_a)
    out["p_trail2_mean"] = 0.5 * (own2_h + own2_a)
    out["p_trail1_team"] = np.where(is_total, 0.5 * (own1_h + own1_a),
                                     np.where(home_side, own1_h, own1_a))
    out["p_trail1_max"] = np.maximum(own1_h, own1_a)
    pm_h = _num(out, "pull_mult_h", 1.0); pm_a = _num(out, "pull_mult_a", 1.0)
    em_h = _num(out, "en_mult_h", 1.0); em_a = _num(out, "en_mult_a", 1.0)
    out["pull_mult_mean"] = 0.5 * (pm_h + pm_a)
    out["en_mult_mean"] = 0.5 * (em_h + em_a)
    out["pull_mult_diff"] = pm_h - pm_a
    out["en_mult_diff"] = em_h - em_a
    gv_h = _num(out, "gsax_vol_h", 0.0); gv_a = _num(out, "gsax_vol_a", 0.0)
    out["gsax_vol_sum"] = gv_h + gv_a
    out["gsax_vol_diff"] = np.abs(gv_h - gv_a)
    out["gsax_vol_team"] = np.where(is_total, 0.5 * (gv_h + gv_a), np.where(home_side, gv_h, gv_a))
    out["en_haz_high_flag"] = (out["en_haz_sum"] >= 0.45).astype(float)
    out["gsax_vol_high_flag"] = (out["gsax_vol_sum"] >= 0.30).astype(float)
    out["en_haz_sum_x_gsax"] = out["en_haz_sum"] * _num(out, "gsax_sum", 0.0)
    return out


# ---------------------------------------------------------------------------
# Side leg expansion, arms, evaluation cells
# ---------------------------------------------------------------------------
def fair_to_side_legs(df, model_cols=MODELS, is_f3=False):
    rows = []
    for side_yes in [1, 0]:
        z = df.copy()
        z["side_yes"] = side_yes
        z["p_b1_side"] = np.where(side_yes == 1, z["fair_b1_yes"], 1.0 - z["fair_b1_yes"])
        z["y"] = np.where(side_yes == 1, z["y_yes"], 1.0 - z["y_yes"])
        for mc in model_cols:
            if mc in z.columns:
                z["p_" + mc] = np.where(side_yes == 1, z[mc], 1.0 - z[mc])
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


def add_arm_masks(legs):
    d = legs.copy()
    d["arm_ALL"] = True
    d["arm_YES"] = d["side_yes"] == 1
    d["arm_NO"] = d["side_yes"] == 0
    d["arm_ELITE_GOALIE"] = d.get("goalie_elite_flag", pd.Series(0.0, index=d.index)).fillna(0) > 0.5
    d["arm_EN_HAZ_HIGH"] = d.get("en_haz_high_flag", pd.Series(0.0, index=d.index)).fillna(0) > 0.5
    d["arm_GSAX_VOL_HIGH"] = d.get("gsax_vol_high_flag", pd.Series(0.0, index=d.index)).fillna(0) > 0.5
    return d


def eval_hist_cell_581(d, mask, bm, arm, tag, fold, tests, formal=True):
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
    pref = f"{tag}|{fold}|{bm}|{arm}"
    if formal and n >= MIN_CELL:
        add_formal(tests, pref + "|dBrier", "FBQ581_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ581_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def eval_f3_cell_581(d, mask, bm, arm, tag, tests):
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
    pref = f"{tag}|F3|{bm}|{arm}"
    if n >= MIN_CELL:
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ581_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ581_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), ag.get("ci95"), ad.get("ci95"),
                   ag.get("p"), ad.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|hit_minus_b1", "FBQ581_F3_HIT_MINUS_B1", "F3",
                   "hit_minus_b1", float((y - fair).mean()), hg.get("ci95"), hd.get("ci95"),
                   hg.get("p"), hd.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier", "FBQ581_F3_DBRIER", "F3",
                   "dBrier", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ581_F3_DLL", "F3",
                   "dLogLoss", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
    return rec


# ---------------------------------------------------------------------------
# Historical walk-forward study
# ---------------------------------------------------------------------------
def run_hist_study(hist, states, tg, tests):
    out = {"data": {}, "folds": {}, "models": {}, "band_counts": {}}
    oof_ticks = []
    for fold in FOLDS:
        fname = fold["name"]
        tr_g = hist[hist["season"].astype(str).isin(fold["train"])].copy().reset_index(drop=True)
        te_g = hist[hist["season"].astype(str).isin(fold["test"])].copy().reset_index(drop=True)
        gid_overlap = len(set(tr_g["gid"].astype(str)) & set(te_g["gid"].astype(str)))
        out["data"][fname] = {
            "train_seasons": fold["train"], "test_seasons": fold["test"],
            "train_n_games": int(len(tr_g)), "test_n_games": int(len(te_g)),
            "gid_overlap": int(gid_overlap),
        }
        log(f"hist {fname}: train={len(tr_g)} test={len(te_g)} gid_overlap={gid_overlap}")
        haz = fit_hazard_params(states, tg, fold["train"])
        b1 = fit_b1_market(tr_g)
        b1_tr = b1_predict_games(b1, tr_g)
        b1_te = b1_predict_games(b1, te_g)
        st = fit_struct_581(tr_g, haz)
        out["models"][fname] = {
            "b1": {"bt": [safe(x, 6) for x in b1["bt"]],
                   "bm": [safe(x, 6) for x in b1["bm"]],
                   "res_t_sd": safe(b1["res_t_sd"]), "res_m_sd": safe(b1["res_m_sd"])},
            "struct": {"w1": safe(st["w1"]), "w2": safe(st["w2"]),
                       "alpha": safe(st["alpha"]), "lam3": safe(st["lam3"]),
                       "n_train_team_rows": st["n_train_team_rows"],
                       "lam_mean": safe(st["lam_mean"]), "nb_ok": st["nb_ok"],
                       "nb_nit": st["nb_nit"], "coef": st["coef"],
                       "q_scale": safe(st.get("q_scale")),
                       "hazard": haz["diag"]},
        }
        h_tr, a_tr, fin_tr = predict_struct_581(tr_g, st)
        h_te, a_te, fin_te = predict_struct_581(te_g, st)
        tr_tick = build_hist_tickers(tr_g, b1_tr, h_tr, a_tr, fin_tr)
        te_tick = build_hist_tickers(te_g, b1_te, h_te, a_te, fin_te)
        for tag in MODELS:
            te_tick[tag] = np.nan
        for tag in RESID_TAGS:
            for market in ["total", "spread", "team_total"]:
                feats = FEATURE_SETS[market][tag]
                trm = tr_tick[tr_tick["market"] == market].copy()
                trm = trm[(trm["fair_b1_yes"] >= 0.05) & (trm["fair_b1_yes"] <= 0.95)]
                modl = fit_offset_logit(trm[feats].to_numpy(float),
                                        trm["y_yes"].to_numpy(float),
                                        trm["offset_logit"].to_numpy(float), LAM_RIDGE)
                out["models"][fname].setdefault(tag, {})[market] = {
                    "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                    "w0": safe(modl["w"][0], 6),
                    "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                        for f, c in zip(feats, modl["w"][1:])],
                                       key=lambda x: abs(x["coef"] or 0), reverse=True)[:10],
                }
                m_te = te_tick["market"] == market
                p = predict_offset_logit(modl,
                                         te_tick.loc[m_te, feats].to_numpy(float),
                                         te_tick.loc[m_te, "offset_logit"].to_numpy(float))
                te_tick.loc[m_te, tag] = np.clip(p, 0.005, 0.995)
        te_tick["v581_pmf"] = np.clip(te_tick["p_pmf_yes"].to_numpy(float), 0.005, 0.995)
        te_legs = fair_to_side_legs(te_tick, model_cols=MODELS, is_f3=False)
        te_legs = add_arm_masks(te_legs)
        log(f"hist {fname}: test tickers={len(te_tick):,} band legs={len(te_legs):,} "
            f"35_70={int((te_legs['band']=='35_70').sum()):,} "
            f"75_89={int((te_legs['band']=='75_89').sum()):,}")
        out["band_counts"][fname] = {}
        fold_res = {}
        for band, _lo, _hi in BANDS:
            out["band_counts"][fname][band] = {}
            for market in ["total", "spread", "team_total"]:
                bd = te_legs[(te_legs["band"] == band) & (te_legs["market"] == market)].copy().reset_index(drop=True)
                bm = f"{band}__{market}"
                out["band_counts"][fname][band][market] = {
                    "n": int(len(bd)), "yes": int((bd["side_yes"] == 1).sum()),
                    "no": int((bd["side_yes"] == 0).sum()),
                    "n_games": int(bd["gid"].nunique()), "n_dates": int(bd["date"].nunique()),
                }
                if len(bd) == 0:
                    fold_res[bm] = {"_empty": True}
                    continue
                rec_m = {}
                for tag in MODELS:
                    rec_m[tag] = {}
                    pcol = np.clip(bd["p_" + tag].to_numpy(float), 0.005, 0.995)
                    p_b1 = np.clip(bd["p_b1_side"].to_numpy(float), 0.005, 0.995)
                    for arm in ARMS:
                        if arm == "EDGE_POS":
                            mask = (pcol - p_b1) >= 0.02
                        else:
                            mask = bd["arm_" + arm].to_numpy(bool)
                        rec_m[tag][arm] = eval_hist_cell_581(
                            bd, mask, bm, arm, tag, fname, tests, formal=True)
                    rec_m[tag]["_band_n"] = int(len(bd))
                fold_res[bm] = rec_m
                out["folds"][fname] = fold_res
        keep_cols = ["gid", "date", "market", "line", "y_yes", "fair_b1_yes",
                     "p_pmf_yes", "offset_logit"]
        all_feats = []
        for mk in ["total", "spread", "team_total"]:
            all_feats += FEATURE_SETS[mk]["v581_full"]
        keep_cols += [c for c in list(dict.fromkeys(all_feats)) if c in te_tick.columns]
        keep_cols = list(dict.fromkeys(keep_cols))
        oof_ticks.append(te_tick[keep_cols].copy())
        out["models"][fname]["n_test_tickers"] = int(len(te_tick))
    oof = pd.concat(oof_ticks, ignore_index=True)
    log(f"hist OOF ticks for final F3 residual fit: {len(oof):,}")
    return out, oof


# ---------------------------------------------------------------------------
# F3 real Kalshi ask evaluation
# ---------------------------------------------------------------------------
def run_f3_study(data, states, tg, pbp_diag, oof_ticks, tests):
    f3_panel = data["f3"]
    f3g = data["f3g"]
    hist = data["hist"]
    out = {"data": {}, "bands": {}, "models": {}, "band_counts": {}}
    haz_final = fit_hazard_params(states, tg, ALL_HIST)
    st_final = fit_struct_581(hist, haz_final)
    dates_all = sorted(f3_panel["sd"].astype(str).unique().tolist())
    tmbd = build_team_mult_by_date(states, tg, haz_final["diag"], dates_all)
    h_f3, a_f3, fin_f3 = predict_struct_581(f3g, st_final, team_mult_by_date=tmbd)
    h_f3["gid"] = h_f3["gid"].astype(str)
    a_f3["gid"] = a_f3["gid"].astype(str)
    f3_tick = build_f3_tickers(f3_panel, f3g, h_f3, a_f3, fin_f3)
    out["final_struct"] = {
        "w1": safe(st_final["w1"]), "w2": safe(st_final["w2"]),
        "alpha": safe(st_final["alpha"]), "lam3": safe(st_final["lam3"]),
        "lam_mean": safe(st_final["lam_mean"]),
        "n_train_team_rows": st_final["n_train_team_rows"],
        "nb_ok": st_final["nb_ok"], "nb_nit": st_final["nb_nit"],
        "q_scale": safe(st_final.get("q_scale")),
        "coef": st_final["coef"],
        "hazard": haz_final["diag"],
        "hazard_diag": pbp_diag,
        "team_mult_dates": {str(d): len(v) for d, v in tmbd.items()},
    }
    for tag in RESID_TAGS:
        out["models"][tag] = {}
        for market in ["total", "spread"]:
            feats = FEATURE_SETS[market][tag]
            trm = oof_ticks[oof_ticks["market"] == market].copy()
            trm = trm[(trm["fair_b1_yes"] >= 0.05) & (trm["fair_b1_yes"] <= 0.95)]
            modl = fit_offset_logit(trm[feats].to_numpy(float),
                                    trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            out["models"][tag][market] = {
                "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                "w0": safe(modl["w"][0], 6),
                "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                    for f, c in zip(feats, modl["w"][1:])],
                                   key=lambda x: abs(x["coef"] or 0), reverse=True)[:10],
            }
            fm = f3_tick["market"] == market
            p = predict_offset_logit(modl,
                                     f3_tick.loc[fm, feats].to_numpy(float),
                                     f3_tick.loc[fm, "offset_logit"].to_numpy(float))
            f3_tick.loc[fm, tag] = np.clip(p, 0.005, 0.995)
    f3_tick["v581_pmf"] = np.clip(f3_tick["p_pmf_yes"].to_numpy(float), 0.005, 0.995)
    legs = fair_to_side_legs(f3_tick, model_cols=MODELS, is_f3=True)
    legs["ask"] = np.clip(legs["ask"].astype(float), 0.01, 0.99)
    legs["p_b1_side"] = np.clip(legs["p_b1_side"].astype(float), 0.005, 0.995)
    legs = add_arm_masks(legs)
    out["legs_summary"] = {
        "n_legs": int(len(legs)), "n_tickers": int(f3_tick["ticker"].nunique()),
        "n_games": int(legs["gid"].nunique()), "n_dates": int(legs["date"].nunique()),
    }
    for band, _lo, _hi in BANDS:
        out["band_counts"][band] = {}
        out["bands"][band] = {}
        for market in ["total", "spread"]:
            bd = legs[(legs["band"] == band) & (legs["market"] == market)].copy().reset_index(drop=True)
            bm = f"{band}__{market}"
            out["band_counts"][band][market] = {
                "n": int(len(bd)), "yes": int((bd["side_yes"] == 1).sum()),
                "no": int((bd["side_yes"] == 0).sum()),
                "n_games": int(bd["gid"].nunique()), "n_dates": int(bd["date"].nunique()),
            }
            if len(bd) == 0:
                out["bands"][band][market] = {"_empty": True}
                continue
            rec_m = {}
            for tag in MODELS:
                rec_m[tag] = {}
                pcol = np.clip(bd["p_" + tag].to_numpy(float), 0.005, 0.995)
                ask = np.clip(bd["ask"].to_numpy(float), 0.01, 0.99)
                for arm in ARMS:
                    if arm == "EDGE_POS":
                        mask = (pcol - ask) >= 0.02
                    else:
                        mask = bd["arm_" + arm].to_numpy(bool)
                    rec_m[tag][arm] = eval_f3_cell_581(bd, mask, bm, arm, tag, tests)
                rec_m[tag]["_band_n"] = int(len(bd))
                rec_m[tag]["_n_dates"] = int(bd["date"].nunique())
            out["bands"][band][market] = rec_m
    log(f"F3 study legs={len(legs):,} dates={legs['date'].nunique()} "
        f"35_70={int((legs['band']=='35_70').sum()):,} "
        f"75_89={int((legs['band']=='75_89').sum()):,}")
    out["band_counts_all"] = {}
    for band, _lo, _hi in BANDS:
        sl = legs[legs["band"] == band]
        out["band_counts_all"][band] = {
            "n": int(len(sl)), "yes": int((sl["side_yes"] == 1).sum()),
            "no": int((sl["side_yes"] == 0).sum()),
            "n_games": int(sl["gid"].nunique()), "n_dates": int(sl["date"].nunique()),
            "by_market": {str(k): int(v) for k, v in sl["market"].value_counts().items()},
        }
    return out, f3_tick, legs, st_final


# ---------------------------------------------------------------------------
# Maker fill-conditional diagnostic (shadow_sim.parquet via simulator module)
# ---------------------------------------------------------------------------
def run_maker_sim_581(f3_tick, legs):
    log("running maker_fill_simulator standardization on fbq404_work/shadow_sim.parquet...")
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet"}
    try:
        sdf = sim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf["series"] = sdf["series"].astype(str)
    sdf["ticker"] = sdf["ticker"].astype(str)
    sdf["side_l"] = sdf["side"].astype(str).str.lower()
    nhl = sdf[sdf["sport"] == "NHL"].copy()
    panel_keys = set(zip(legs["ticker"].astype(str),
                         np.where(legs["side_yes"] == 1, "yes", "no")))
    overlap_rows = int(sum(1 for k in zip(nhl["ticker"], nhl["side_l"]) if k in panel_keys))
    direct_overlap = int(sum(1 for k in zip(sdf["ticker"], sdf["side_l"])
                            if k[0].startswith("KXNHLTOTAL-") or k[0].startswith("KXNHLSPREAD-")))
    out.update({
        "available": True,
        "n_rows_total": int(len(sdf)),
        "n_rows_nhl": int(len(nhl)),
        "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
        "panel_tickers": int(f3_tick["ticker"].nunique()),
        "overlap_rows_nhl_panel": overlap_rows,
        "overlap_rows_kxnhl_game_series": direct_overlap,
        "overlap_frac_nhl": safe(overlap_rows / max(len(nhl), 1)),
        "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"],
        "maker_claim": False,
        "note": ("shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; zero overlap with "
                 "this study's game-line panel. Fill-conditional maker_fill_simulator was run "
                 "per CoS-064 Guardrail 3; no maker-priced ROI/EDGE claim is made."),
    })
    try:
        if "L_bid" in sdf.columns and "fill_bid" in sdf.columns:
            stg = sim.cell_stats(sdf, "L_bid", "fill_bid", B=B_BOOT, seed=SEED + 77, include_date=True)
            if stg is not None:
                pt = stg["point"]
                out["generic_shadow_cell"] = {
                    "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                    "fill_rate": pt.get("fill_rate"), "y_all": pt.get("y_all"),
                    "y_fill": pt.get("y_fill"), "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "roi_uncond_ceil": pt.get("roi_uncond_ceil"),
                    "p_roi_fill_pos_gid": stg.get("ci_gid", {}).get("p_roi_fill_pos"),
                }
    except Exception as e:
        out["generic_error"] = str(e)
    log(f"maker sim: nhl_rows={len(nhl)} series={out['nhl_series_counts']} "
        f"overlap={overlap_rows} kxnhl_direct={direct_overlap}")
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
        ex = t.get("extra") or {}
        nd = ex.get("n_dates")
        if nd is None or int(nd) < int(require_dates):
            return False
    return True


def compute_gates_581(results, tests):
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
            if (test_pass(t1) and test_pass(t2)
                    and (t1.get("n_a") or 0) >= MIN_CELL
                    and (t2.get("n_a") or 0) >= MIN_CELL):
                key = (tag, bm, arm, metric)
                if not any((h["model"], h["band_market"], h["arm"], h["metric"]) == key
                           for h in deploy_hits):
                    deploy_hits.append({
                        "model": tag, "band_market": bm, "arm": arm, "metric": metric,
                        "F1_est": t1["est"], "F2_est": t2["est"],
                        "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                        "F1_q_bh_gid": t1.get("q_bh_p_gid"),
                        "F2_q_bh_gid": t2.get("q_bh_p_gid"),
                    })
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        if fold != "F3" or metric not in ("dBrier", "dLogLoss"):
            continue
        hist_ok = any(
            test_pass(by_id.get(f"{tag}|F1|{bm}|{arm}|{m}"))
            and test_pass(by_id.get(f"{tag}|F2|{bm}|{arm}|{m}"))
            and (by_id.get(f"{tag}|F1|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= MIN_CELL
            and (by_id.get(f"{tag}|F2|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= MIN_CELL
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
                 "net-of-fee F3 real-ask taker ROI (15+ ET dates, clustered 95% CI > 0, "
                 "BH q<=0.05). Maker claims impossible: shadow_sim has zero KXNHLTOTAL/KXNHLSPREAD rows."),
    }


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 taker rows
# ---------------------------------------------------------------------------
def run_frozen_eval_581(legs, gates):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        sub = None
        variant = None
        pcol = "p_v581_full"
        if gates.get("edge_hits"):
            h = gates["edge_hits"][0]
            band, market = h["band_market"].rsplit("__", 1)
            bm = legs[(legs["band"] == band) & (legs["market"] == market)]
            pcol_h = "p_" + h["model"]
            if h["arm"] == "EDGE_POS":
                mask = (np.clip(bm[pcol_h].to_numpy(float), 0.005, 0.995)
                        - np.clip(bm["ask"].to_numpy(float), 0.01, 0.99)) >= 0.02
            else:
                mask = bm["arm_" + h["arm"]].to_numpy(bool)
            if int(mask.sum()) >= 40:
                sub = bm.loc[mask].copy()
                variant = f"FBQ581_F3_{h['model']}_{band}_{market}_{h['arm']}"
                pcol = pcol_h
        if sub is None:
            mask = ((legs["band"] == PRIMARY_BAND) & (legs["arm_ALL"])
                    & legs["v581_full"].notna())
            sub = legs[mask].copy()
            variant = f"FBQ581_F3_v581_full_{PRIMARY_BAND}_ALL"
        if len(sub) < 40:
            for b, _lo, _hi in BANDS:
                mask = (legs["band"] == b) & legs["v581_full"].notna()
                if int(mask.sum()) >= 40:
                    sub = legs[mask].copy()
                    variant = f"FBQ581_F3_v581_full_{b}_ALL"
                    break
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
               "--study-id", "FBQ581", "--variant-id", variant,
               "--family", "fbq581_nhl_en_hazard_totals", "--status", "discard",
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
    L.append("# FBQ-581 — Cross-Sport Equation Transfer: NHL Coach Empty-Net Pull-Timing Survival/Hazard Model x Goalie GSAx Volatility for Alt-Totals & Team Totals")
    L.append("")
    L.append(f"Generated: {res['generated']}  |  Seed: {res['seed']}  |  B={res['bootstrap_B']}  |  "
             f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/pkl/json/gz PBP cache + existing modules; no SQLite "
             "opened/written, no bets/APIs/secrets/live wiring. CoS-064 guardrails: real-vig closing anchors "
             "only on F1/F2 (zero `translated_main_fair`); F3 real Kalshi asks (spread<=0.05, exact ceil taker "
             "fee, ET `slate_date`, DNP/scalar excluded); maker diagnostic via `maker_fill_simulator.py` on "
             "`fbq404_work/shadow_sim.parquet` (zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker claim).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- Historical F1/F2 anchor: **{cov['hist_games']:,}** real-vig closing games "
             f"({cov['hist_seasons']}); `translated_main_fair` rows used: **0**; "
             f"actual EN goals merged from `team_games.pkl` (home EN mean={cov.get('hist_en_mean')}, "
             f"EN>0 rate={cov.get('hist_en_pos_rate')}).")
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
    L.append(f"- PBP empty-net hazard coverage: {json.dumps(_json_clean(res.get('pbp_hazard_diag')), default=str)[:1500]}")
    L.append("- Note: Kalshi Dec-2026 quote panel has only KXNHLTOTAL/KXNHLSPREAD/KXNHLGAME/KXNHLPTS (no team-total "
             "series). Team-total lines are evaluated on F1/F2 via a market-anchored empirical team-score residual "
             "baseline from close_tot/close_p_ml; F3 team-total real-ask cells are structurally unavailable.")
    L.append("")
    L.append("### Pre-registered ask/fair bands — counts")
    L.append("")
    L.append("| Panel | Band | n | YES | NO | games | dates | total | spread | team_total |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fold in ["F1", "F2"]:
        bc = res["hist_study"]["band_counts"].get(fold, {})
        for band, _lo, _hi in BANDS:
            row = bc.get(band, {})
            tot = row.get("total", {})
            spr = row.get("spread", {})
            ttm = row.get("team_total", {})
            L.append(f"| HIST-{fold} | {band} | {tot.get('n', 0) + spr.get('n', 0) + ttm.get('n', 0):,} | "
                     f"{tot.get('yes', 0) + spr.get('yes', 0) + ttm.get('yes', 0):,} | "
                     f"{tot.get('no', 0) + spr.get('no', 0) + ttm.get('no', 0):,} | "
                     f"{tot.get('n_games', 0):,} | {tot.get('n_dates', 0)} | "
                     f"{tot.get('n', 0):,} | {spr.get('n', 0):,} | {ttm.get('n', 0):,} |")
    for band, _lo, _hi in BANDS:
        row = res["f3_study"].get("band_counts", {}).get(band, {})
        tot = row.get("total", {}); spr = row.get("spread", {})
        L.append(f"| F3 | {band} | {tot.get('n', 0) + spr.get('n', 0):,} | "
                 f"{tot.get('yes', 0) + spr.get('yes', 0):,} | "
                 f"{tot.get('no', 0) + spr.get('no', 0):,} | "
                 f"{tot.get('n_games', 0):,} | {tot.get('n_dates', 0)} | "
                 f"{tot.get('n', 0):,} | {spr.get('n', 0):,} | 0 |")
    L.append("")
    L.append("## 2. Method")
    L.append("")
    L.append("- **Empirical empty-net pull-timing survival/hazard (FBQ-581):** parsed the read-only local "
             "NHL PBP cache (4,395 gz game files, 2023-24..2026-27) into trailing-team state rows in P3 "
             "with T-3:00..T-0:30 remaining and trailing margin 1-2. `situationCode` digit 0 = that side's "
             "goalie pulled; a goal by the leading team while the trailing team's goalie is pulled = empty-net "
             "goal. Estimated league pull probability P(pull in window | trail by m) and EN-goal probability "
             "P(EN | pulled, trail by m) by margin and time bucket, plus empirical-Bayes shrunk team tendency "
             "(pull multiplier and EN multiplier, k=20) as the coach proxy (coach id absent from local schemas; "
             "2023-24 team_games coach names only cover 666 early rows; FBQ-363 precedent).")
    L.append("- **5v5+PP non-EN goal model:** team non-empty-net goals `Y_t ~ NB2(lam_t, alpha)` fitted by "
             "ridge-regularized NB2 MLE on train-season team-game rows (l2=5.0); `lam_t` uses causal window-10 "
             "shots, shooting %, PP goals, opponent shots allowed, save %, PP against, opponent goalie "
             "SV%/quality/GSAA60/prior-season GSAx60, backup, rest/B2B, game pace, home, t2735u interactions. "
             "Joint home/away via a shared Poisson component `lambda3` (Cov=lam3) on an 18x18 PMF grid.")
    L.append("- **Empty-net jump coupling:** for each game the base NB2 PMF gives P(team trails by 1) and "
             "P(team trails by 2); q_team = sum_m P(trail by m) * [lg_pull(m) * team_pull_mult] * "
             "[lg_en_pull(m) * team_en_mult], clipped; jump w1/w2 estimated from historical actual EN counts; "
             "convolved over the base grid. F3 team tendency is causal per ET slate date (games strictly "
             "before the date).")
    L.append("- **Goalie GSAx shrinkage & volatility:** prior-season MoneyPuck GSAx/60 empirical-Bayes shrunk "
             "(icetime/(icetime+18000), clipped) plus heavy-shrink variant (icetime+36000) and GSAx volatility = "
             "std of low/medium/high-danger xGoals-minus-goals per-60 rates; attached to both starters.")
    L.append("- **B1_market_close (F1/F2):** real-vig closing total/over/ML anchors from "
             "`research/nhl_factors/games_analysis.pkl`; market-anchored empirical residual distribution fit on "
             "train seasons only (OLS location on `close_tot` + `logit(close_p_over)` for total and "
             "`logit(close_p_ml)` + `close_tot` for margin; train empirical residual CDF for every alt line; "
             "team-total lines use train OLS on close_tot/logit(close_p_over)/logit(close_p_ml) residuals). "
             "`B1_cont` Gaussian contrast is never a gate baseline.")
    L.append("- **B1_market_close (F3):** Kalshi de-vig mid fair probability (average of YES mid and "
             "1-NO mid) with real asks for execution; band defined by real ask.")
    L.append("- **Models tested head-to-head:** `v581_pmf` = raw NB2+hazard PMF probability; "
             "`v581_hazard` = offset logit(B1) + empirical hazard/trailing/tendency features; "
             "`v581_gsax` = offset logit(B1) + goalie GSAx shrinkage/volatility features; "
             "`v581_full` = offset logit(B1) + all hazard/GSAx/t2735u features (L2 ridge λ=50, fit separately "
             "per market on historical ticker YES rungs; F3 final residual models fit on historical OOF F1/F2 "
             "test tickers only).")
    L.append("- **Arms:** ALL, YES, NO, ELITE_GOALIE (max goalie prior SV%>=0.915 or GSAA60>=1.0), "
             "EN_HAZ_HIGH (q_h+q_a>=0.45), GSAX_VOL_HIGH (gsax_vol_h+gsax_vol_a>=0.30), EDGE_POS (model side "
             "prob - B1 fair / real ask >= 0.02).")
    L.append("- **Formal tests:** paired gid- and ET-date-clustered bootstrap (B=2000) on dBrier/dLogLoss "
             "(hist + F3), F3 taker ROI (cost=ask+ceil fee), hit_minus_ask, hit_minus_b1; BH and Holm "
             "multiplicity across all formal cells; n>=20 per cell.")
    L.append("")
    L.append("## 3. Structural / hazard model diagnostics")
    L.append("")
    for fold in ["F1", "F2"]:
        sm = res["hist_study"]["models"].get(fold, {}).get("struct", {})
        hz = sm.get("hazard", {})
        L.append(f"- **{fold} structural fit:** train_team_rows={sm.get('n_train_team_rows')}, "
                 f"lam_mean={sm.get('lam_mean')}, alpha={sm.get('alpha')}, lam3={sm.get('lam3')}, "
                 f"w1={sm.get('w1')}/w2={sm.get('w2')}, nb_ok={sm.get('nb_ok')} (nit={sm.get('nb_nit')}); "
                 f"top lam coef={sm.get('coef', [])[:5]}; hazard lg_pull={hz.get('lg_pull')}, "
                 f"lg_en_pull={hz.get('lg_en_pull')}, n_teamgames={hz.get('n_teamgames')}, "
                 f"team_mult_pull_range={hz.get('team_mult_pull_range')}.")
    fs = res["f3_study"].get("final_struct", {})
    L.append(f"- **F3 final structural fit (all 2023-25):** rows={fs.get('n_train_team_rows')}, "
             f"lam_mean={fs.get('lam_mean')}, alpha={fs.get('alpha')}, lam3={fs.get('lam3')}, "
             f"w1={fs.get('w1')}/w2={fs.get('w2')}, nb_ok={fs.get('nb_ok')}; "
             f"top lam coef={fs.get('coef', [])[:5]}; hazard_diag={json.dumps(_json_clean(fs.get('hazard_diag')), default=str)[:900]}.")
    L.append("")
    L.append("## 4. Historical OOS results (F1/F2) vs B1_market_close")
    L.append("")
    for fold in ["F1", "F2"]:
        L.append(f"### {fold} ({res['hist_study']['data'][fold]['train_seasons']} -> "
                 f"{res['hist_study']['data'][fold]['test_seasons']})")
        L.append("")
        L.append("| Band/Market | Model | Arm | n | B1 Brier | Model Brier | dBrier | dBrier CI(gid) | dBrier CI(date) | dLogLoss | q_bh(gid) |")
        L.append("|---|---|---|---:|---:|---:|---:|---|---|---:|---:|")
        fr = res["hist_study"]["folds"].get(fold, {})
        by_id_t = {t["id"]: t for t in res["formal_tests"]}
        printed = 0
        for bm in sorted(fr.keys()):
            for tag in MODELS:
                if tag not in fr[bm]:
                    continue
                for arm in ["ALL", "EDGE_POS", "ELITE_GOALIE", "EN_HAZ_HIGH", "GSAX_VOL_HIGH", "YES", "NO"]:
                    c = fr[bm][tag].get(arm, {})
                    if not c or not c.get("n"):
                        continue
                    tt = by_id_t.get(f"{tag}|{fold}|{bm}|{arm}|dBrier", {})
                    L.append(f"| {bm} | {tag} | {arm} | {c.get('n', 0):,} | "
                             f"{_fmt(c.get('brier_b1'), 5)} | {_fmt(c.get('brier_model'), 5)} | "
                             f"{_fmt(c.get('dBrier'), 5)} | {_ci(c.get('dBrier_ci_gid'))} | "
                             f"{_ci(c.get('dBrier_ci_date'))} | {_fmt(c.get('dLogLoss'), 5)} | "
                             f"{_fmt(tt.get('q_bh_p_gid'), 4)} |")
                    printed += 1
                    if printed >= 90:
                        break
                if printed >= 90:
                    break
            if printed >= 90:
                break
        if printed == 0:
            L.append("| - | - | - | 0 | - | - | - | - | - | - | - |")
        L.append("")
    L.append("## 5. F3 Dec-2026 real Kalshi ask results")
    L.append("")
    L.append("| Band/Market | Model | Arm | n | dates | ask mean | hit | taker ROI | ROI CI(gid) | ROI CI(date) | dBrier | dLogLoss | q_bh(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    by_id_t = {t["id"]: t for t in res["formal_tests"]}
    f3b = res["f3_study"]["bands"]
    printed = 0
    for band, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            bm = f"{band}__{market}"
            rec = (f3b.get(band, {}) or {}).get(market, {})
            if not rec or rec.get("_empty"):
                continue
            for tag in MODELS:
                if tag not in rec:
                    continue
                for arm in ["ALL", "EDGE_POS", "ELITE_GOALIE", "EN_HAZ_HIGH", "GSAX_VOL_HIGH", "YES", "NO"]:
                    c = rec[tag].get(arm, {})
                    if not c or not c.get("n"):
                        continue
                    tt = by_id_t.get(f"{tag}|F3|{bm}|{arm}|dBrier", {})
                    L.append(f"| {bm} | {tag} | {arm} | {c.get('n', 0):,} | {c.get('n_dates', 0)} | "
                             f"{_fmt(c.get('mean_ask'), 4)} | {_fmt(c.get('hit'), 4)} | "
                             f"{_fmt(c.get('taker_roi_ceil'), 4)} | {_ci(c.get('roi_ci_gid'))} | "
                             f"{_ci(c.get('roi_ci_date'))} | {_fmt(c.get('dBrier'), 5)} | "
                             f"{_fmt(c.get('dLogLoss'), 5)} | {_fmt(tt.get('q_bh_p_gid'), 4)} |")
                    printed += 1
                    if printed >= 90:
                        break
                if printed >= 90:
                    break
            if printed >= 90:
                break
        if printed >= 90:
            break
    if printed == 0:
        L.append("| - | - | - | 0 | - | - | - | - | - | - | - | - | - |")
    L.append("")
    L.append("### F3 band counts")
    L.append("")
    L.append(f"- `{json.dumps(_json_clean(res['f3_study'].get('band_counts_all', {})), default=str)[:1200]}`")
    L.append("")
    L.append("## 6. Maker fill-conditional diagnostic")
    L.append("")
    L.append(f"- `{json.dumps(_json_clean(res.get('maker_sim')), default=str)[:1500]}`")
    L.append("")
    L.append("## 7. Multiplicity, gates & verdict")
    L.append("")
    fsum = res["formal_summary"]
    L.append(f"- Formal cells: **{fsum['n_tests']}**; BH q<=0.05 (gid/date): "
             f"**{fsum['n_q_bh_gid_le05']}/{fsum['n_q_bh_date_le05']}**; "
             f"Holm <=0.05 (gid/date): **{fsum['n_holm_gid_le05']}/{fsum['n_holm_date_le05']}**.")
    L.append(f"- Gates: EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, "
             f"verdict=**{g['verdict']}**; edge_hits={len(g['edge_hits'])}, "
             f"deployable_hits={len(g['deployable_hits'])}.")
    if g["edge_hits"]:
        L.append(f"- Edge hits: `{json.dumps(_json_clean(g['edge_hits']), default=str)[:1200]}`")
    if g["deployable_hits"]:
        L.append(f"- Deployable hits: `{json.dumps(_json_clean(g['deployable_hits']), default=str)[:1200]}`")
    L.append("")
    L.append("## 8. Frozen evaluator + blind recompute")
    L.append("")
    L.append(f"- Primary row variant: `{res.get('frozen_evaluator', {}).get('variant')}` "
             f"({res.get('frozen_evaluator', {}).get('preds_rows')} rows, "
             f"{res.get('frozen_evaluator', {}).get('n_dates')} dates)")
    L.append(f"- frozen_evaluator: `{json.dumps(_json_clean(res.get('frozen_evaluator')), default=str)[:1000]}`")
    L.append(f"- blind_recompute: `{json.dumps(_json_clean(res.get('blind_recompute')), default=str)[:1000]}`")
    L.append("- Temp prediction CSV/JSON deleted after evaluation; no raw prediction dumps retained.")
    L.append("")
    L.append("## 9. Guardrail audit & reproducibility")
    L.append("")
    L.append("- Real-vig closing anchors only for F1/F2; `translated_main_fair` rows used = 0; "
             "no synthetic-ask ROI claim.")
    L.append("- F3 uses real Kalshi asks from quote_time_log + results.jsonl, ET `slate_date` from "
             "game_start_utc, spread<=0.05, exact ceil taker fees, DNP/scalar excluded, Nov 28-29 excluded; "
             "full 15+ ET dates / 23k+ legs gate checked.")
    L.append("- Maker diagnostic ran `maker_fill_simulator.py` standardization on "
             "`fbq404_work/shadow_sim.parquet`; zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker ROI claim.")
    L.append("- No SQLite database opened or written; read-only derived parquet/pkl/json/gz PBP cache only; "
             "no live wiring/bets/APIs/secrets/git push.")
    L.append("- Limitations: (1) local schemas have no coach id; franchise team is the coach proxy "
             "(team_games coach names cover only 666 early 2023-24 team-rows; FBQ-363 precedent). "
             "(2) F3 team-total real-ask cells are unavailable (no KXNHLTEAMTOTAL series in Dec-2026 quote panel); "
             "team totals are evaluated on F1/F2 only. (3) PBP window 30-180s excludes EN goals outside the "
             "window; historical EN targets come from team_games.pkl. (4) PBP cache 2026-27 covers through "
             "Dec 3; F3 team tendency is causal per slate date using games strictly before that date. "
             "(5) Historical F1/F2 have no real Kalshi alt-rung asks; B1_market_close is a train-fit "
             "market-anchored empirical residual distribution from real-vig closing total/ML, and no F1/F2 ROI "
             "claim is made.")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics JSON: `{STEM}.json`; "
             f"report: `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L))


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    fs = res["formal_summary"]
    f3c = res["f3_study"].get("band_counts_all", {})
    lines = [
        "",
        "## FBQ-581 verified summary (2026-12-25)",
        f"1. **FBQ-581 NHL coach empty-net pull-timing survival/hazard x goalie GSAx volatility model on KXNHLTOTAL/SPREAD (incl. hist team totals): verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={fs['n_tests']}, BH q<=0.05 gid/date={fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}, "
        f"Holm={fs['n_holm_gid_le05']}; B=2000 gid/date cluster bootstrap).",
        f"2. **Data/coverage:** F1/F2 real-vig closing games={cov['hist_games']:,} (translated_main_fair used=0); PBP empty-net hazard parsed games={res.get('pbp_hazard_diag', {}).get('n_games_with_window')} "
        f"(states={res.get('pbp_hazard_diag', {}).get('n_state_rows')}, teamgames={res.get('pbp_hazard_diag', {}).get('n_teamgame_rows')}); "
        f"F3 real Kalshi tickers={cov['f3_tickers']:,} / band side legs={cov['f3_side_legs_band']:,} / {cov['f3_dates']} ET dates "
        f"({cov['f3_date_min']}..{cov['f3_date_max']}) / {cov['f3_games']} games; global quote_time_log+results gate={cov['f3_coverage_gate']}; "
        f"settlement validation total/spread={cov['settlement_validation'].get('total', {}).get('rate')}/{cov['settlement_validation'].get('spread', {}).get('rate')}.",
        f"3. **Results:** F3 35_70c legs={f3c.get('35_70', {}).get('n', 0):,}, 75_89c legs={f3c.get('75_89', {}).get('n', 0):,}; "
        f"edge_hits={len(g['edge_hits'])}, deployable_hits={len(g['deployable_hits'])}; maker shadow overlap rows="
        f"{res.get('maker_sim', {}).get('overlap_rows_nhl_panel')} (NHL series={res.get('maker_sim', {}).get('nhl_series_counts')}); no maker claim.",
        f"4. **Guardrails:** zero translated_main_fair/synthetic-ask rows; F1/F2 real-vig closing anchors; F3 real asks spread<=0.05 exact ceil fees "
        f"ET slate_date Nov 28-29 excluded; maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet (zero game-line overlap); "
        f"frozen_evaluator={res.get('frozen_evaluator', {}).get('metrics', {}).get('roi_post_fee')} ROI, "
        f"blind={res.get('blind_recompute', {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; "
        f"no SQLite opened/written, no live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-581 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-581 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    results = {"study": STUDY, "stem": STEM,
               "generated": datetime.now(ET).isoformat(timespec="seconds"),
               "seed": SEED, "bootstrap_B": B_BOOT}
    tests = []
    log("building base data via shared read-only builder...")
    data = m558.build_all_data()
    hist = data["hist"]
    f3 = data["f3"]
    f3g = data["f3g"]
    hist["gid"] = hist["gid"].astype(str)
    f3["gid"] = f3["gid"].astype(str)
    f3g["gid"] = f3g["gid"].astype(str)
    # attach goalie GSAx volatility/shrinkage maps
    vol_map, hvy_map, raw_map = load_gsax_maps()
    hist = attach_gsax_vol(hist, data["prior"], vol_map, hvy_map, raw_map)
    f3 = attach_gsax_vol(f3, data["prior"], vol_map, hvy_map, raw_map)
    f3g = attach_gsax_vol(f3g, data["prior"], vol_map, hvy_map, raw_map)
    # empirical PBP hazard
    states, tg, pbp_diag = parse_pbp_hazard()
    results["pbp_hazard_diag"] = pbp_diag
    # coverage
    f3_any = f3
    hist_en = hist["en_h"].astype(float)
    cov = {
        "hist_games": int(len(hist)),
        "hist_seasons": sorted(hist["season"].astype(str).unique().tolist()),
        "hist_en_mean": safe(hist_en.mean()),
        "hist_en_pos_rate": safe((hist_en > 0).mean()),
        "f3_tickers": int(f3["ticker"].nunique()),
        "f3_side_legs_band": int(len(fair_to_side_legs(
            f3.assign(p_pmf_yes=f3["fair_b1_yes"], v581_pmf=f3["fair_b1_yes"],
                      v581_hazard=f3["fair_b1_yes"], v581_gsax=f3["fair_b1_yes"],
                      v581_full=f3["fair_b1_yes"]), is_f3=True))),
        "f3_dates": int(f3["sd"].nunique()),
        "f3_date_min": str(f3["sd"].min()),
        "f3_date_max": str(f3["sd"].max()),
        "f3_games": int(f3["gid"].nunique()),
        "global_f3_audit": data["global_cov"],
        "f3_coverage_gate": bool((data["global_cov"] or {}).get("full_f3_coverage_gate")),
        "f3_feature_coverage": data["feat_cov"],
        "settlement_validation": data["settlement_val"],
        "confirmed_pretip_summary": {
            "n_team_rows": data["conf"].get("n_team_rows"),
            "n_games": data["conf"].get("n_games"),
            "dates": data["conf"].get("dates", []),
            "name_match_rate": data["conf"].get("name_match_rate"),
        },
    }
    results["data_coverage"] = cov
    log(f"coverage: hist={cov['hist_games']} f3 tickers={cov['f3_tickers']} dates={cov['f3_dates']} "
        f"gate={cov['f3_coverage_gate']}")
    hist_study, oof_ticks = run_hist_study(hist, states, tg, tests)
    results["hist_study"] = hist_study
    f3_study, f3_tick, f3_legs, st_final = run_f3_study(
        {"f3": f3, "f3g": f3g, "hist": hist}, states, tg, pbp_diag, oof_ticks, tests)
    results["f3_study"] = f3_study
    results["t2735u_features"] = {
        "new_creative": ["en_haz_sum", "en_haz_team", "en_haz_opp", "p_trail1_mean",
                         "p_trail2_mean", "p_trail1_team", "pull_mult_mean",
                         "en_mult_mean", "gsax_vol_sum", "gsax_vol_diff",
                         "gsax_vol_team", "gsax_heavy_sum", "gsax_heavy_diff",
                         "en_haz_sum_x_gsax", "gsax_sum_x_pace", "gsax_vol_x_close",
                         "backup_x_gsax_vol"],
        "source": "local PBP cache situationCode/goal events + MoneyPuck danger-tier GSAx volatility",
    }
    results["maker_sim"] = run_maker_sim_581(f3_tick, f3_legs)
    apply_multiplicity(tests)
    formal_summary = {
        "n_tests": len(tests),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
        "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
        "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
        "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
        "n_q_fam_gid_le05": int(sum(1 for t in tests if (t.get("q_fam_p_gid") or 1) <= 0.05)),
        "n_sig_any": int(sum(1 for t in tests if ((t.get("q_bh_p_gid") or 1) <= 0.05
                                                  or (t.get("q_bh_p_date") or 1) <= 0.05))),
    }
    results["formal_summary"] = formal_summary
    results["formal_tests"] = tests
    results["guardrails"] = {
        "translated_main_fair_rows_used": 0,
        "realvig_hist_anchor": "games_analysis.pkl close_tot/close_p_over/close_p_ml",
        "f3_real_asks": "quote_time_log KXNHLTOTAL/KXNHLSPREAD spread<=0.05 exact ceil taker fee",
        "et_slate_date": True,
        "f3_coverage_gate": cov["f3_coverage_gate"],
        "maker_sim_run": True,
        "sqlite_opened": False,
    }
    results["limitations"] = [
        "Coach identity absent from local schemas; franchise team used as coach proxy (coach names only 666 early 2023-24 team-rows).",
        "No KXNHLTEAMTOTAL series in Dec-2026 quote panel; team totals evaluated on F1/F2 only.",
        "PBP EN window T-0:30..T-3:00; EN goals outside window not counted in hazard states; historical EN targets from team_games.pkl.",
        "PBP cache 2026-27 covers through Dec 3; F3 team tendency is causal per ET slate date.",
        "F1/F2 have no real Kalshi alt-rung asks; B1_market_close is a train-fit market-real-vig empirical residual model; no F1/F2 ROI claim.",
    ]
    gates = compute_gates_581(results, tests)
    results["gates"] = gates
    # compact summaries
    hist_top = []
    by_id = {t["id"]: t for t in tests}
    for fold in ["F1", "F2"]:
        for bm in sorted(hist_study.get("folds", {}).get(fold, {}).keys()):
            for tag in MODELS:
                c = hist_study["folds"][fold][bm].get(tag, {}).get("ALL", {})
                if c and c.get("n"):
                    tt = by_id.get(f"{tag}|{fold}|{bm}|ALL|dBrier", {})
                    hist_top.append({
                        "fold": fold, "band_market": bm, "model": tag,
                        "n": c.get("n"), "brier_b1": c.get("brier_b1"),
                        "brier_model": c.get("brier_model"),
                        "dBrier": c.get("dBrier"), "dLogLoss": c.get("dLogLoss"),
                        "q_bh_gid": tt.get("q_bh_p_gid"),
                    })
    results["hist_summaries"] = {"ALL_cells": hist_top[:90]}
    f3_top = []
    for band, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            rec = f3_study.get("bands", {}).get(band, {}).get(market, {})
            if not rec or rec.get("_empty"):
                continue
            for tag in MODELS:
                c = rec.get(tag, {}).get("ALL", {})
                if c and c.get("n"):
                    tt = by_id.get(f"{tag}|F3|{band}__{market}|ALL|taker_roi_ceil", {})
                    f3_top.append({
                        "band_market": f"{band}__{market}", "model": tag,
                        "n": c.get("n"), "n_dates": c.get("n_dates"),
                        "taker_roi_ceil": c.get("taker_roi_ceil"),
                        "dBrier": c.get("dBrier"), "dLogLoss": c.get("dLogLoss"),
                        "q_bh_gid": tt.get("q_bh_p_gid"),
                    })
    results["f3_summaries"] = {"ALL_cells": f3_top[:40]}
    frozen_sum, blind_sum = run_frozen_eval_581(f3_legs, gates)
    results["frozen_evaluator"] = frozen_sum
    results["blind_recompute"] = blind_sum
    results["runtime_sec"] = round(time.time() - T0, 1)
    # no-overwrite guard: target files must not be git-tracked
    for pth in (JSON_PATH, MD_PATH):
        try:
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                os.path.relpath(pth, ROOT)],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked {pth}")
        except FileNotFoundError:
            pass
    with open(JSON_PATH, "w") as fh:
        json.dump(_json_clean(results), fh, indent=2, default=str)
    write_report(results)
    append_master(results)
    log(f"DONE verdict={gates['verdict']} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} tests={formal_summary['n_tests']} "
        f"qsig={formal_summary['n_sig_any']} edge={len(gates['edge_hits'])} "
        f"deploy={len(gates['deployable_hits'])} "
        f"frozen_roi={frozen_sum.get('metrics', {}).get('roi_post_fee')}")
    print(json.dumps({"verdict": gates["verdict"], "EDGE": gates["EDGE"],
                      "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
                      "formal": formal_summary,
                      "edge_hits": gates["edge_hits"],
                      "deployable_hits": gates["deployable_hits"]}, default=str))


if __name__ == "__main__":
    main()
