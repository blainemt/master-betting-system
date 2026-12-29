#!/usr/bin/env python3
"""FBQ-619: Leak-free prior-game NCAAB PBP process aggregates + full Dec-2026 F3 join.

Research only. Read-only on all inputs; writes only inside research/freebuff_runs/.
No live wiring, no bets, no trading APIs, no credential reads, no SQLite writes.
No git commit/push.

Design
------
1. Build strictly-prior expanding-window team PBP profiles from the Nov-2026 ESPN
   NCAAB PBP parquet (shift(1) by ET slate_date, empirical-Bayes shrinkage K=5):
     prior_1h_pace, prior_early_foul_rate, prior_late_clock_shot_rate,
     prior_lead_volatility, prior_oreb_rate, prior_ft_foul_game_rate.
2. Rebuild the Dec-2026 F3 NCAAB real-Kalshi panel directly from quote_time_log
   (all snapshots) + results.jsonl, with ET slate_date (UTC -> America/New_York),
   last pregame snapshot per ticker/side, spread <= 0.05, settled outcomes.
3. Map every leg to ET slate_date team IDs (Nov ESPN games for Nov legs; game_key
   team pairs from quote_time_log for F3 legs) and attach prior-game profiles.
4. Invent creative t2735u PBP variables: 3PA-variance mismatch, press-vs-turnover
   vulnerability, bench-depth foul-resilience, late-clock pace interaction,
   OREB-pressure mismatch, early-foul/FT interaction.
5. Fit residual-over-market-logit (market logit offset) + date-CV Beta
   calibration per market family. Evaluate vs BOTH B1_market_close (real Kalshi
   closing ask) AND Kalshi mid OOS, with gid and ET-date clustered bootstrap 95%
   CIs and BH/Holm multiplicity across all formal tests.
6. Verdict rules: EDGE = dual baseline beat (BH q<=0.05) + positive post-fee F3
   taker ROI (CI > 0); DEPLOYABLE FIX = dual baseline Brier/LL beat (BH q<=0.05);
   otherwise NO EDGE.
"""
from __future__ import annotations

import glob
import json
import math
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-619"
STEM = "fbq619_ncaab_pregame_pbp_f3"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent

PBP_PATH = ROOT / "research/ideas/data_dig/clean/ncaab_espn_pbp_2026-11-01_2026-11-28.parquet"
GAMES_PATH = ROOT / "research/ideas/data_dig/clean/ncaab_espn_games_2026-11-01_2026-11-28.parquet"
LEGS_PATH = HERE / "ncaab_legs.parquet"
SLQ_PATH = HERE / "slq037_pools.parquet"
PRICES_NOV = ROOT / "research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet"
QUOTE_LOG_DIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
F3_AUDIT_CACHE = HERE / "fbq404_work/f3_audit.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"

OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.parquet"
WORK = HERE / "fbq619_work"
WORK.mkdir(parents=True, exist_ok=True)

SEED = 6192026
B_BOOT = 2000
K_SHRINK = 5.0
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
TRAIN_N_DATES = 14
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"2026-11-28", "2026-11-29"}
SERIES = {"KXNCAAMBGAME": "GAME", "KXNCAAMBSPREAD": "SPREAD", "KXNCAAMBTOTAL": "TOTAL"}
FAMILIES = ["GAME", "SPREAD", "TOTAL"]
BANDS = {"35_65": (0.35, 0.65), "80_plus": (0.80, 1.0)}
SPECS = ["M0_CAL", "BASE6", "T2735U", "FULL"]
BASE6 = ["1h_pace", "early_foul_rate", "late_clock_shot_rate",
         "lead_volatility", "oreb_rate", "ft_foul_game_rate"]

_SEED_CTR = [0]
TESTS = []


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def sanitize(o):
    import datetime as _dt
    if isinstance(o, (pd.Timestamp, _dt.datetime, _dt.date)):
        return str(o)
    if isinstance(o, np.ndarray):
        return [sanitize(v) for v in o.tolist()]
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def kalshi_fee_vec(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.clip(ranked, 0.0, 1.0)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def holm_adjust(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_boot_delta(delta, clusters, B=B_BOOT, seed=0):
    delta = np.asarray(delta, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    ncl = len(uniq)
    if len(delta) == 0 or ncl < 2:
        return dict(point=float(np.mean(delta)) if len(delta) else None,
                    ci=[None, None], p_two=None, n_clusters=int(ncl))
    sums = np.bincount(codes, weights=delta, minlength=ncl)
    cnts = np.bincount(codes, minlength=ncl).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    boot = sums[idx].sum(1) / cnts[idx].sum(1)
    p_lo = (np.sum(boot <= 0.0) + 1.0) / (B + 1.0)
    p_hi = (np.sum(boot >= 0.0) + 1.0) / (B + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return dict(point=float(delta.mean()),
                ci=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                p_two=p_two, n_clusters=int(ncl))


def cluster_boot_roi(profit, cost, clusters, B=B_BOOT, seed=0):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    ncl = len(uniq)
    if len(profit) == 0 or ncl < 2 or cost.sum() <= 0:
        return dict(point=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                    ci=[None, None], p_pos=None, p_two=None, n_clusters=int(ncl))
    sp = np.bincount(codes, weights=profit, minlength=ncl)
    sc = np.bincount(codes, weights=cost, minlength=ncl)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    den = sc[idx].sum(1)
    boot = np.where(den > 0, sp[idx].sum(1) / den, np.nan)
    boot = boot[np.isfinite(boot)]
    point = float(profit.sum() / cost.sum())
    if len(boot) < 2:
        return dict(point=point, ci=[None, None], p_pos=None, p_two=None, n_clusters=int(ncl))
    p_pos = float((np.sum(boot <= 0.0) + 1.0) / (len(boot) + 1.0))
    p_hi = float((np.sum(boot >= 0.0) + 1.0) / (len(boot) + 1.0))
    return dict(point=point,
                ci=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                p_pos=p_pos, p_two=float(min(1.0, 2.0 * min(p_pos, p_hi))),
                n_clusters=int(ncl))


# ---------------------------------------------------------------------------
# Team name mapping (Kalshi yes_sub_title -> Nov ESPN team_id)
# ---------------------------------------------------------------------------
ALIASES = {
    "central connecticut st": "central connecticut",
    "grambling st": "grambling",
    "nicholls st": "nicholls",
    "appalachian st": "app state",
    "san jose st": "san jose state",
    "miami fl": "miami",
    "louisiana monroe": "ul monroe",
    "southeastern louisiana": "se louisiana",
    "southern university": "southern",
    "tennessee martin": "ut martin",
    "iu indy": "iu indianapolis",
    "university at albany": "ualbany",
    "new orleans": "lsu new orleans",
    "the apprentice school": "apprentice school",
    "wheaton college ma": "wheaton ma",
    "college of the ozarks": "ozarks mo",
    "york college ny": "york ny",
    "university of the southwest": "southwest",
    "grace university": "grace ca",
    "army": "army",
}


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s))
                   if not unicodedata.combining(c))


def norm_name(s):
    s = strip_accents(s).lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_variants(s):
    n = norm_name(s)
    vs = [n]
    vs.append(re.sub(r"\bst\b", "state", n))
    vs.append(re.sub(r"\bstate\b", "st", n))
    if n in ALIASES:
        a = ALIASES[n]
        vs.append(a)
        vs.append(re.sub(r"\bst\b", "state", a))
    # drop common leading/trailing words
    for drop in ["the ", "university of ", "university "]:
        if n.startswith(drop):
            vs.append(n[len(drop):].strip())
    return [v for v in dict.fromkeys(vs) if v]


class TeamMatcher:
    def __init__(self, games_df):
        self.teams = {}
        for _, r in games_df.iterrows():
            for tid, ab, nm in [(r.home_id, r.home_abbr, r.home_name),
                                (r.away_id, r.away_abbr, r.away_name)]:
                if pd.isna(tid):
                    continue
                tid = str(tid)
                self.teams.setdefault(tid, {"ab": str(ab), "nm": str(nm)})
        self._cache = {}

    def match(self, name):
        if name is None or (isinstance(name, float) and pd.isna(name)):
            return None
        key = str(name)
        if key in self._cache:
            return self._cache[key]
        vs = name_variants(key)
        vtoks_list = [v.split() for v in vs]
        best = (0.0, None)
        for tid, v in self.teams.items():
            ntoks = norm_name(v["nm"]).split()
            ab = norm_name(v["ab"])
            if ab and ab in vs:
                self._cache[key] = tid
                return tid
            for vt in vtoks_list:
                if not vt:
                    continue
                if ntoks[:len(vt)] == vt:
                    self._cache[key] = tid
                    return tid
            # fuzzy fallback against full name prefix of same token length
            for v, vt in zip(vs, vtoks_list):
                if not vt:
                    continue
                cand = " ".join(ntoks[:min(len(ntoks), max(len(vt), 2))])
                sc = SequenceMatcher(None, v, cand).ratio()
                if sc > best[0]:
                    best = (sc, tid)
        out = best[1] if best[0] >= 0.90 else None
        self._cache[key] = out
        return out


# ---------------------------------------------------------------------------
# PBP team-game stats + strictly-prior expanding profiles
# ---------------------------------------------------------------------------
STAT_DEFAULTS = {
    "1h_pace": 3.0,
    "early_foul_rate": 2.0,
    "late_clock_shot_rate": 0.18,
    "lead_volatility": 8.0,
    "oreb_rate": 0.30,
    "ft_foul_game_rate": 18.0,
    "3pa_rate": 0.35,
    "3pa_rate_var": 0.01,
    "tov_pg": 12.0,
    "steal_pg": 6.0,
    "subs_pg": 20.0,
    "foul_pg": 17.0,
    "fta_pg": 20.0,
    "foul_depth": 0.45,
    "bench_res": 9.0,
    "repeat_foul_share": 0.40,
}


def build_pbp_profiles(games, pbp_path):
    con = duckdb.connect()
    log("aggregating PBP game/team process stats ...")
    pbp_p = str(pbp_path)
    game_1h = con.execute(f"""
        SELECT game_id,
               count(*) FILTER (WHERE period = 1) AS n_events_1h,
               stddev_pop(CASE WHEN period = 1
                               THEN CAST(home_score AS DOUBLE) - CAST(away_score AS DOUBLE)
                               END) AS lead_vol
        FROM read_parquet('{pbp_p}')
        GROUP BY game_id
    """).fetchdf()
    team_ev = con.execute(f"""
        SELECT game_id, CAST(team_id AS VARCHAR) AS team_id,
               sum(CASE WHEN is_foul AND period = 1 AND clock_secs >= 600 THEN 1 ELSE 0 END) AS early_fouls,
               sum(CASE WHEN shooting_play AND type_text <> 'MadeFreeThrow'
                         AND period IN (1,2) AND clock_secs <= 300 THEN 1 ELSE 0 END) AS late_shots,
               sum(CASE WHEN shooting_play AND type_text <> 'MadeFreeThrow'
                         AND period IN (1,2) THEN 1 ELSE 0 END) AS shots,
               sum(CASE WHEN shooting_play AND type_text <> 'MadeFreeThrow'
                         AND period IN (1,2) AND score_value = 3 THEN 1 ELSE 0 END) AS tpa,
               sum(CASE WHEN type_text = 'Offensive Rebound' THEN 1 ELSE 0 END) AS oreb,
               sum(CASE WHEN type_text = 'Defensive Rebound' THEN 1 ELSE 0 END) AS dreb,
               sum(CASE WHEN type_text = 'MadeFreeThrow' THEN 1 ELSE 0 END) AS fta,
               sum(CASE WHEN is_foul THEN 1 ELSE 0 END) AS fouls,
               sum(CASE WHEN type_text = 'Lost Ball Turnover' THEN 1 ELSE 0 END) AS tov,
               sum(CASE WHEN type_text = 'Steal' THEN 1 ELSE 0 END) AS steals,
               sum(CASE WHEN type_text = 'Substitution' THEN 1 ELSE 0 END) AS subs
        FROM read_parquet('{pbp_p}')
        WHERE team_id IS NOT NULL
        GROUP BY 1,2
    """).fetchdf()
    fouls_raw = con.execute(f"""
        SELECT game_id, CAST(team_id AS VARCHAR) AS team_id, text
        FROM read_parquet('{pbp_p}')
        WHERE is_foul AND team_id IS NOT NULL
    """).fetchdf()
    con.close()

    # Parse foul player names for bench/foul-depth resilience.
    txt = fouls_raw["text"].astype(str)
    player = (txt.str.replace(r"^Technical Foul on ", "", regex=True)
                 .str.replace(r"^Foul on ", "", regex=True)
                 .str.strip()
                 .str.rstrip("."))
    fouls_raw["player"] = player
    fp = (fouls_raw.groupby(["game_id", "team_id", "player"], sort=False)
          .size().rename("pf").reset_index())
    fg = fp.groupby(["game_id", "team_id"], sort=False)["pf"].agg(
        distinct_foulers="size", max_player_fouls="max", parsed_fouls="sum").reset_index()
    rep = (fp[fp["pf"] >= 2].groupby(["game_id", "team_id"], sort=False)["pf"]
           .sum().rename("repeat_fouls").reset_index())
    fg = fg.merge(rep, on=["game_id", "team_id"], how="left")
    fg["repeat_fouls"] = fg["repeat_fouls"].fillna(0.0)
    fg["repeat_foul_share"] = np.where(fg["parsed_fouls"] > 0,
                                       fg["repeat_fouls"] / fg["parsed_fouls"], np.nan)
    fg["foul_depth"] = np.where(fg["parsed_fouls"] > 0,
                                fg["distinct_foulers"] / fg["parsed_fouls"], np.nan)

    g = games.copy()
    g["game_id"] = g["game_id"].astype(str)
    g["home_id"] = g["home_id"].astype(str)
    g["away_id"] = g["away_id"].astype(str)
    g["sd"] = (pd.to_datetime(g["date_utc"], utc=True)
               .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    game_1h["game_id"] = game_1h["game_id"].astype(str)
    team_ev["game_id"] = team_ev["game_id"].astype(str)
    fg["game_id"] = fg["game_id"].astype(str)

    # Build long table game x team (home + away) and merge team events.
    home = pd.DataFrame({
        "game_id": g["game_id"], "team_id": g["home_id"], "opp_id": g["away_id"],
        "is_home": 1, "sd": g["sd"],
    })
    away = pd.DataFrame({
        "game_id": g["game_id"], "team_id": g["away_id"], "opp_id": g["home_id"],
        "is_home": 0, "sd": g["sd"],
    })
    tg = pd.concat([home, away], ignore_index=True).drop_duplicates(["game_id", "team_id"])
    tg = tg.merge(team_ev, on=["game_id", "team_id"], how="left")
    tg = tg.merge(game_1h, on="game_id", how="left")
    tg = tg.merge(fg[["game_id", "team_id", "distinct_foulers", "max_player_fouls",
                      "repeat_foul_share", "foul_depth"]],
                  on=["game_id", "team_id"], how="left")
    # opponent defensive rebounds
    od = team_ev[["game_id", "team_id", "dreb"]].rename(
        columns={"team_id": "opp_id", "dreb": "opp_dreb"})
    tg = tg.merge(od, on=["game_id", "opp_id"], how="left")
    for c in ["early_fouls", "late_shots", "shots", "tpa", "oreb", "dreb", "fta",
              "fouls", "tov", "steals", "subs", "n_events_1h", "lead_vol",
              "opp_dreb", "distinct_foulers", "max_player_fouls",
              "repeat_foul_share", "foul_depth"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    # only completed PBP games with actual team events
    tg = tg[tg["shots"].notna() | tg["fouls"].notna()].copy()
    tg["pace_1h"] = tg["n_events_1h"] / 20.0  # PBP events per minute in 1H
    tg["late_clock_shot_rate"] = np.where(tg["shots"] > 0, tg["late_shots"] / tg["shots"], np.nan)
    tg["oreb_rate"] = np.where((tg["oreb"] + tg["opp_dreb"]) > 0,
                               tg["oreb"] / (tg["oreb"] + tg["opp_dreb"]), np.nan)
    tg["3pa_rate"] = np.where(tg["shots"] > 0, tg["tpa"] / tg["shots"], np.nan)
    tg["ft_foul_game_rate"] = (tg["fta"].fillna(0) + tg["fouls"].fillna(0)) / 2.0
    tg["bench_res"] = tg["foul_depth"] * tg["subs"]
    raw = pd.DataFrame({
        "team_id": tg["team_id"], "date": tg["sd"],
        "1h_pace": tg["pace_1h"],
        "early_foul_rate": tg["early_fouls"],
        "late_clock_shot_rate": tg["late_clock_shot_rate"],
        "lead_volatility": tg["lead_vol"],
        "oreb_rate": tg["oreb_rate"],
        "ft_foul_game_rate": tg["ft_foul_game_rate"],
        "3pa_rate": tg["3pa_rate"],
        "3pa_rate_var": tg["3pa_rate"],
        "tov_pg": tg["tov"], "steal_pg": tg["steals"], "subs_pg": tg["subs"],
        "foul_pg": tg["fouls"], "fta_pg": tg["fta"],
        "foul_depth": tg["foul_depth"], "bench_res": tg["bench_res"],
        "repeat_foul_share": tg["repeat_foul_share"],
    })
    # Exclude Nov 28-29 and keep only dates with PBP data.
    raw = raw[~raw["date"].isin(NOV_EXCL)].copy()
    raw = raw[raw["date"].notna()].copy()
    # Team-date aggregation (rare same-day two games -> mean).
    agg_cols = [c for c in raw.columns if c not in ("team_id", "date")]
    td = (raw.groupby(["team_id", "date"], sort=False)[agg_cols]
          .mean().reset_index())
    td["date"] = td["date"].astype(str)
    dates = sorted(td["date"].unique().tolist())
    all_teams = sorted(td["team_id"].unique().tolist())
    stats = ["1h_pace", "early_foul_rate", "late_clock_shot_rate", "lead_volatility",
             "oreb_rate", "ft_foul_game_rate", "3pa_rate", "3pa_rate_var",
             "tov_pg", "steal_pg", "subs_pg", "foul_pg", "fta_pg",
             "foul_depth", "bench_res", "repeat_foul_share"]
    # State: per-team sums, sumsq, count; league sums, sumsq, count.
    team_state = {}
    league = {s: [0.0, 0.0, 0] for s in stats}  # sum, sumsq, count
    profiles_by_date = {}
    league_by_date = {}

    def mk_profile(tid, d, league_mean, league_var):
        prof = {}
        ts = team_state.get(tid)
        n = int(ts["count"]) if ts else 0
        for s in stats:
            lg_m = league_mean[s]
            if ts and n > 0:
                m = ts[s + "_sum"] / n
            else:
                m = lg_m
            shrunk = (n * m + K_SHRINK * lg_m) / (n + K_SHRINK)
            prof[s] = shrunk
        # 3PA variance across prior games (empirical-Bayes shrunk)
        if ts and n >= 2:
            m = ts["3pa_rate_var_sum"] / n
            var = max(0.0, ts["3pa_rate_var_sum_sq"] / n - m * m)
        else:
            var = league_var.get("3pa_rate_var", STAT_DEFAULTS["3pa_rate_var"])
        prof["3pa_rate_var"] = (n * var + K_SHRINK * league_var.get("3pa_rate_var",
                                 STAT_DEFAULTS["3pa_rate_var"])) / (n + K_SHRINK)
        prof["n_prior"] = n
        prof["date"] = d
        return prof

    by_date = {d: g for d, g in td.groupby("date", sort=False)}
    for d in dates:
        lg_mean = {}
        lg_var = {}
        for s in stats:
            lsum, lsq, lcnt = league[s]
            if lcnt > 0:
                lg_mean[s] = lsum / lcnt
                lg_var[s] = max(0.0, lsq / lcnt - (lsum / lcnt) ** 2)
            else:
                lg_mean[s] = STAT_DEFAULTS.get(s, 0.0)
                lg_var[s] = STAT_DEFAULTS.get(s + "_var", 0.01)
        league_by_date[d] = lg_mean
        # assign profiles for all teams before date (strictly prior)
        for tid in all_teams:
            profiles_by_date[(tid, d)] = mk_profile(tid, d, lg_mean, lg_var)
        # update team and league state with rows on date d
        day = by_date.get(d)
        if day is not None and len(day):
            for _, r in day.iterrows():
                tid = r["team_id"]
                ts = team_state.setdefault(tid, {"count": 0})
                ts["count"] = int(ts.get("count", 0)) + 1
                for s in stats:
                    v = r[s]
                    if pd.isna(v):
                        v = 0.0
                    v = float(v)
                    ts[s + "_sum"] = float(ts.get(s + "_sum", 0.0)) + v
                    ts[s + "_sum_sq"] = float(ts.get(s + "_sum_sq", 0.0)) + v * v
            for s in stats:
                vals = day[s].dropna().astype(float).to_numpy()
                if len(vals):
                    league[s][0] += float(vals.sum())
                    league[s][1] += float((vals ** 2).sum())
                    league[s][2] += int(len(vals))
    # final profile after last Nov date (for Dec F3)
    lg_mean_final = {}
    lg_var_final = {}
    for s in stats:
        lsum, lsq, lcnt = league[s]
        if lcnt > 0:
            lg_mean_final[s] = lsum / lcnt
            lg_var_final[s] = max(0.0, lsq / lcnt - (lsum / lcnt) ** 2)
        else:
            lg_mean_final[s] = STAT_DEFAULTS.get(s, 0.0)
            lg_var_final[s] = STAT_DEFAULTS.get(s + "_var", 0.01)
    profile_final = {}
    for tid in all_teams:
        profile_final[tid] = mk_profile(tid, "FINAL", lg_mean_final, lg_var_final)
    league_final = mk_profile("__LEAGUE__", "FINAL", lg_mean_final, lg_var_final)
    league_final["n_prior"] = 0
    audit = dict(
        pbp_rows=int(con_nrows(pbp_path)),
        pbp_games=int(game_1h["game_id"].nunique()),
        team_date_rows=int(len(td)),
        teams=int(len(all_teams)),
        pbp_et_dates=dates,
        n_pbp_et_dates=int(len(dates)),
        excluded_dates=sorted(list(NOV_EXCL)),
        stats=stats,
        k_shrink=K_SHRINK,
    )
    return profiles_by_date, league_by_date, profile_final, league_final, audit


def con_nrows(path):
    con = duckdb.connect()
    n = con.execute(f"SELECT count(*) FROM read_parquet('{str(path)}')").fetchone()[0]
    con.close()
    return int(n)


# ---------------------------------------------------------------------------
# Feature builder
# ---------------------------------------------------------------------------
def make_features(ps, po, family):
    """ps/po = subject/opponent profile dicts (for TOTAL, pair profiles)."""
    out = {}
    for b in BASE6:
        out["base_avg_" + b] = 0.5 * (ps[b] + po[b])
        out["base_diff_" + b] = ps[b] - po[b]
    out["t1_3pa_var_avg"] = 0.5 * (ps["3pa_rate_var"] + po["3pa_rate_var"])
    out["t1_3pa_var_mismatch"] = ps["3pa_rate_var"] - po["3pa_rate_var"]
    out["t1_3pa_var_mismatch_abs"] = abs(ps["3pa_rate_var"] - po["3pa_rate_var"])
    out["t2_press_vs_tov"] = (ps["steal_pg"] * po["tov_pg"]
                              - po["steal_pg"] * ps["tov_pg"])
    out["t2_press_vs_tov_avg"] = 0.5 * (ps["steal_pg"] * po["tov_pg"]
                                        + po["steal_pg"] * ps["tov_pg"])
    out["t3_bench_foul_resilience"] = ps["bench_res"] - po["bench_res"]
    out["t3_bench_foul_resilience_abs"] = abs(ps["bench_res"] - po["bench_res"])
    out["t4_late_pace_interaction"] = (ps["1h_pace"] * ps["late_clock_shot_rate"]
                                       - po["1h_pace"] * po["late_clock_shot_rate"])
    out["t4_late_pace_avg"] = 0.5 * (ps["1h_pace"] * ps["late_clock_shot_rate"]
                                     + po["1h_pace"] * po["late_clock_shot_rate"])
    out["t5_oreb_press_mismatch"] = (ps["oreb_rate"] * po["tov_pg"]
                                     - po["oreb_rate"] * ps["tov_pg"])
    out["t5_oreb_press_avg"] = 0.5 * (ps["oreb_rate"] * po["tov_pg"]
                                      + po["oreb_rate"] * ps["tov_pg"])
    out["t6_early_ft_interaction"] = (ps["early_foul_rate"] * ps["ft_foul_game_rate"]
                                      - po["early_foul_rate"] * po["ft_foul_game_rate"])
    out["t6_early_ft_avg"] = 0.5 * (ps["early_foul_rate"] * ps["ft_foul_game_rate"]
                                    + po["early_foul_rate"] * po["ft_foul_game_rate"])
    if family in ("GAME", "SPREAD"):
        cols = ["base_diff_" + b for b in BASE6] + ["base_avg_" + b for b in BASE6]
        cols += ["t1_3pa_var_mismatch", "t2_press_vs_tov",
                 "t3_bench_foul_resilience", "t4_late_pace_interaction",
                 "t5_oreb_press_mismatch", "t6_early_ft_interaction"]
    else:
        cols = ["base_avg_" + b for b in BASE6]
        cols += ["t1_3pa_var_avg", "t1_3pa_var_mismatch_abs",
                 "t2_press_vs_tov_avg", "t3_bench_foul_resilience_abs",
                 "t4_late_pace_avg", "t5_oreb_press_avg", "t6_early_ft_avg"]
    feat_cols = list(dict.fromkeys(cols))
    return {k: out.get(k, np.nan) for k in feat_cols}, feat_cols


def spec_cols(spec, family, all_cols):
    if spec == "M0_CAL":
        return []
    base = [c for c in all_cols if c.startswith("base_")]
    creative = [c for c in all_cols if c.startswith("t")]
    if spec == "BASE6":
        return base
    if spec == "T2735U":
        return creative
    return base + creative


# ---------------------------------------------------------------------------
# Model fitting: residual-over-market-logit + Beta calibration
# ---------------------------------------------------------------------------
def _fit_residual(X, y, offset, lam=0.01, maxiter=250):
    n, k = X.shape
    if k == 0:
        Xa = np.ones((n, 1))
    else:
        Xa = np.column_stack([np.ones(n), X])

    def obj(w):
        eta = offset + Xa @ w
        p = expit(eta)
        loss = float(np.mean(np.logaddexp(0.0, eta) - y * eta))
        pen = 0.5 * lam * float(np.sum(w[1:] ** 2))
        grad = Xa.T @ (p - y) / max(n, 1)
        grad[1:] += lam * w[1:]
        return loss + pen, grad

    w0 = np.zeros(Xa.shape[1])
    res = minimize(obj, w0, jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "ftol": 1e-10})
    if not res.success and not np.all(np.isfinite(res.x)):
        res = minimize(obj, w0, jac=True, method="BFGS", options={"maxiter": maxiter})
    return res.x


def _fit_beta(p, y, lam=1e-6):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    F = np.column_stack([np.ones(len(p)), np.log(p), -np.log(1 - p)])
    yy = np.asarray(y, float)

    def obj(w):
        eta = F @ w
        loss = float(np.mean(np.logaddexp(0.0, eta) - yy * eta))
        pen = 0.5 * lam * float(np.sum(w[1:] ** 2))
        grad = F.T @ (expit(eta) - yy) / max(len(p), 1)
        grad[1:] += lam * w[1:]
        return loss + pen, grad

    res = minimize(obj, np.array([0.0, 1.0, 1.0]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 250, "ftol": 1e-12})
    return res.x


def _apply_beta(p, wb):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    eta = wb[0] + wb[1] * np.log(p) + wb[2] * (-np.log(1 - p))
    return np.clip(expit(np.clip(eta, -30, 30)), 1e-4, 1 - 1e-4)


def fit_predict_residual_beta(train_df, test_df, feat_cols, anchor_col="p_mid",
                              beta=True, seed=SEED):
    """Fit residual logistic on train (offset=logit(anchor)) + date-CV beta cal."""
    y = pd.to_numeric(train_df["y"], errors="coerce").to_numpy(float)
    anchor = np.clip(pd.to_numeric(train_df[anchor_col], errors="coerce").to_numpy(float),
                     1e-4, 1 - 1e-4)
    offset = logit(anchor)
    n = len(train_df)
    if n < 50 or len(np.unique(y)) < 2:
        p_const = float(np.clip(np.nanmean(y), 1e-4, 1 - 1e-4))
        return np.full(len(test_df), p_const), None
    # matrix prep with NaN imputation from train column means
    if feat_cols:
        Xtr = train_df[feat_cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        col_mean = np.nanmean(Xtr, axis=0)
        col_mean = np.where(np.isfinite(col_mean), col_mean, 0.0)
        Xtr = np.where(np.isfinite(Xtr), Xtr, col_mean)
        mu = Xtr.mean(axis=0)
        sd = Xtr.std(axis=0)
        sd = np.where(sd > 1e-9, sd, 1.0)
        Xtr_s = (Xtr - mu) / sd
        Xte = test_df[feat_cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        Xte = np.where(np.isfinite(Xte), Xte, col_mean)
        Xte = Xte[np.isfinite(Xte).all(axis=1)] if False else Xte
        Xte_s = (Xte - mu) / sd
    else:
        Xtr_s = np.empty((n, 0))
        Xte_s = np.empty((len(test_df), 0))
        mu = sd = col_mean = np.array([])
    # date-grouped 5-fold CV for OOF beta calibration
    wb = np.array([0.0, 1.0, 1.0])
    if beta:
        dates = sorted(train_df["date"].astype(str).unique().tolist())
        nfold = min(5, len(dates))
        if nfold >= 2:
            fold_map = {d: i % nfold for i, d in enumerate(dates)}
            fold = train_df["date"].astype(str).map(fold_map).to_numpy()
            oof = np.full(n, np.nan)
            for f in range(nfold):
                va = fold == f
                tr = ~va
                if va.sum() == 0 or tr.sum() < 30 or len(np.unique(y[tr])) < 2:
                    continue
                Xtr2 = Xtr_s[tr]
                w2 = _fit_residual(Xtr2, y[tr], offset[tr])
                if Xtr2.shape[1] == 0:
                    eta = offset[va] + w2[0]
                else:
                    eta = offset[va] + w2[0] + Xtr_s[va] @ w2[1:]
                oof[va] = expit(np.clip(eta, -30, 30))
            ok = np.isfinite(oof) & np.isfinite(y)
            if ok.sum() >= 50 and len(np.unique(y[ok])) >= 2:
                wb = _fit_beta(oof[ok], y[ok])
    w = _fit_residual(Xtr_s, y, offset)
    if Xtr_s.shape[1] == 0:
        eta_te = logit(np.clip(pd.to_numeric(test_df[anchor_col], errors="coerce").to_numpy(float),
                               1e-4, 1 - 1e-4)) + w[0]
    else:
        eta_te = logit(np.clip(pd.to_numeric(test_df[anchor_col], errors="coerce").to_numpy(float),
                               1e-4, 1 - 1e-4)) + w[0] + Xte_s @ w[1:]
    p_raw = np.clip(expit(np.clip(eta_te, -30, 30)), 1e-4, 1 - 1e-4)
    p_out = _apply_beta(p_raw, wb) if beta else p_raw
    return p_out, dict(w=w.tolist() if hasattr(w, "tolist") else None,
                       beta=wb.tolist() if hasattr(wb, "tolist") else None)


# ---------------------------------------------------------------------------
# Nov legs + F3 panel builders
# ---------------------------------------------------------------------------
def build_nov_legs(games, matcher):
    log("building Nov legs with ET slate_date + Kalshi ask/mid + team IDs ...")
    con = duckdb.connect()
    legs = con.execute(f"""
        SELECT split, family, CAST(game_id AS VARCHAR) AS game_id, ticker,
               date_str AS old_date, side, p, a, y, ya, na, p_yes,
               strike, is_main, line_type
        FROM read_parquet('{str(LEGS_PATH)}')
        WHERE split = 'NOV'
    """).fetchdf()
    kp = con.execute(f"""
        SELECT ticker, yes_sub_title, floor_strike, game_id
        FROM read_parquet('{str(PRICES_NOV)}')
        WHERE horizon = 'last' AND tier = 'live' AND series LIKE 'KXNCAAMB%'
        QUALIFY row_number() OVER (PARTITION BY ticker ORDER BY ticker) = 1
    """).fetchdf()
    con.close()
    kp["ticker"] = kp["ticker"].astype(str)
    legs = legs.merge(kp[["ticker", "yes_sub_title"]], on="ticker", how="left")
    legs["game_id"] = legs["game_id"].astype(str)
    gmap = games.copy()
    gmap["game_id"] = gmap["game_id"].astype(str)
    gmap["home_id"] = gmap["home_id"].astype(str)
    gmap["away_id"] = gmap["away_id"].astype(str)
    gmap["et_date"] = (pd.to_datetime(gmap["date_utc"], utc=True)
                       .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    gkeep = gmap[["game_id", "et_date", "home_id", "away_id", "home_name", "away_name",
                  "home_abbr", "away_abbr"]].drop_duplicates("game_id")
    legs = legs.merge(gkeep, on="game_id", how="left")
    legs["date"] = legs["et_date"]
    et_mismatch = int((legs["old_date"].astype(str) != legs["date"].astype(str)).sum())
    rows_before = len(legs)
    legs = legs[legs["date"].notna() & (~legs["date"].isin(NOV_EXCL))].copy()
    for c in ["a", "y", "p", "ya", "na"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs = legs[legs["y"].isin([0, 1]) & (legs["a"] > 0) & (legs["a"] < 1)].copy()
    # side mid from yes/no asks
    mid_yes = (legs["ya"] + (1.0 - legs["na"])) / 2.0
    mid_no = (legs["na"] + (1.0 - legs["ya"])) / 2.0
    legs["mid_raw"] = np.where(legs["side"].astype(str) == "YES", mid_yes, mid_no)
    legs["ask"] = legs["a"].astype(float)
    legs["p_b1"] = legs["a"].astype(float)
    legs["p_mid"] = np.clip(legs["mid_raw"].astype(float), 0.01, 0.99)
    bad_mid = int((~np.isfinite(legs["p_mid"])).sum())
    legs = legs[np.isfinite(legs["p_mid"])].copy()
    # team names from yes_sub_title
    def name_from_sub(row):
        if row["family"] == "TOTAL":
            return None
        s = str(row["yes_sub_title"])
        if row["family"] == "SPREAD":
            return s.split(" wins by over")[0].strip()
        return s.strip()

    legs["ticker_team_name"] = legs.apply(name_from_sub, axis=1)
    # map within-game teams (more reliable)
    cmap = {}
    for tn in legs["ticker_team_name"].dropna().unique():
        cmap[tn] = matcher.match(tn)
    legs["ticker_team_id"] = legs["ticker_team_name"].map(cmap)

    def pick_tid(row):
        ta = row["ticker_team_id"]
        if ta is not None and not pd.isna(ta):
            if str(ta) == str(row["home_id"]) or str(ta) == str(row["away_id"]):
                return str(ta)
        # fallback: match within game names/abbr
        nm = row["ticker_team_name"]
        if nm is None or (isinstance(nm, float) and pd.isna(nm)):
            return None
        vs = name_variants(nm)
        best = (0.0, None)
        for tid, ab, fn in [(row["home_id"], row["home_abbr"], row["home_name"]),
                            (row["away_id"], row["away_abbr"], row["away_name"])]:
            abn = norm_name(ab)
            fnn = norm_name(fn)
            sc = 0.0
            for v in vs:
                if abn == v:
                    sc = 1.0
                elif fnn.split()[:len(v.split())] == v.split():
                    sc = max(sc, 0.95)
                else:
                    sc = max(sc, SequenceMatcher(None, v, fnn).ratio())
            if sc > best[0]:
                best = (sc, str(tid))
        return best[1] if best[0] >= 0.80 else None

    legs["tid_a"] = legs.apply(pick_tid, axis=1)
    legs["home_id_s"] = legs["home_id"].astype(str)
    legs["away_id_s"] = legs["away_id"].astype(str)
    # subject/opponent for outcome orientation
    subj = []
    opp = []
    t1 = []
    t2 = []
    for _, r in legs.iterrows():
        fam = r["family"]
        if fam == "TOTAL":
            subj.append(r["home_id_s"]); opp.append(r["away_id_s"])
            t1.append(r["home_id_s"]); t2.append(r["away_id_s"])
        else:
            ta = r["tid_a"]
            if ta is None or pd.isna(ta):
                subj.append(None); opp.append(None); t1.append(None); t2.append(None)
                continue
            ta = str(ta)
            other = r["away_id_s"] if ta == r["home_id_s"] else r["home_id_s"]
            if str(r["side"]).upper() == "YES":
                subj.append(ta); opp.append(other)
            else:
                subj.append(other); opp.append(ta)
            t1.append(ta); t2.append(other)
    legs["subject_id"] = subj
    legs["opp_id"] = opp
    legs["team1_id"] = t1
    legs["team2_id"] = t2
    legs["family"] = legs["family"].astype(str)
    legs["ticker"] = legs["ticker"].astype(str)
    legs["gid"] = legs["game_id"].astype(str)
    audit = dict(
        rows_raw=int(rows_before),
        rows_et_kept=int(len(legs)),
        excluded_nov28_29=int(rows_before - len(legs)),
        old_date_vs_et_mismatch=int(et_mismatch),
        missing_mid=int(bad_mid),
        family_counts=legs["family"].value_counts().to_dict(),
        date_min=str(legs["date"].min()), date_max=str(legs["date"].max()),
        n_dates=int(legs["date"].nunique()),
        n_games=int(legs["gid"].nunique()),
        team_map_missing=int(legs["subject_id"].isna().sum()),
        a_equals_side_ask=float(np.mean(np.where(legs["side"].astype(str) == "YES",
                                                  np.abs(legs["a"] - legs["ya"]) < 1e-6,
                                                  np.abs(legs["a"] - legs["na"]) < 1e-6))),
    )
    return legs, audit


def build_f3_panel(games, matcher):
    log("rebuilding full Dec-2026 F3 NCAAB real-Kalshi panel from quote_time_log + results.jsonl ...")
    files = sorted(glob.glob(str(QUOTE_LOG_DIR / "snap_*.parquet")))
    farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(DISTINCT ticker) legs,
               count(DISTINCT game_key) games,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    cov_ncaab = con.execute(f"""
        SELECT count(*) rows, count(DISTINCT ticker) legs,
               count(DISTINCT game_key) games,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
        WHERE sport='NCAAB'
    """).df().iloc[0].to_dict()
    # game_key -> team pair from GAME/SPREAD titles
    gp = con.execute(f"""
        SELECT DISTINCT game_key AS gk, series, yes_sub_title
        FROM read_parquet({farr}, union_by_name=True)
        WHERE sport='NCAAB' AND pregame
          AND series IN ('KXNCAAMBGAME','KXNCAAMBSPREAD')
    """).df()
    # F3 NCAAB panel: last pregame snapshot per ticker/side, spread<=0.05
    panel = con.execute(f"""
        WITH b AS (
            SELECT ticker, series, sport, game_key AS gid, game_start_utc,
                   snapshot_ts_utc, minutes_to_tip, side,
                   CAST(bid AS DOUBLE) AS bid, CAST(ask AS DOUBLE) AS ask,
                   CAST(yes_bid AS DOUBLE) AS yes_bid, CAST(yes_ask AS DOUBLE) AS yes_ask,
                   CAST(no_bid AS DOUBLE) AS no_bid, CAST(no_ask AS DOUBLE) AS no_ask,
                   CASE WHEN series='KXNCAAMBGAME' THEN 0.0 ELSE CAST(line AS DOUBLE) END AS line,
                   ask_valid, pregame, yes_sub_title, kalshi_title, game_id, model_p,
                   CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
            FROM read_parquet({farr}, union_by_name=True)
            WHERE sport='NCAAB'
              AND series IN ('KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL')
              AND pregame AND ask_valid AND side IN ('yes','no')
              AND game_start_utc IS NOT NULL
              AND (series='KXNCAAMBGAME' OR line IS NOT NULL)
        ),
        c AS (
            SELECT *, (ask-bid) AS spread, (yes_ask-yes_bid) AS ysp,
                   row_number() OVER (PARTITION BY ticker, side
                                      ORDER BY snapshot_ts_utc DESC) AS rn
            FROM b
            WHERE ask > 0 AND ask < 1 AND bid > 0
              AND (ask-bid) BETWEEN 0 AND 0.05
              AND (yes_ask-yes_bid) BETWEEN 0 AND 0.05
        )
        SELECT ticker, series, gid, sd, game_start_utc, snapshot_ts_utc,
               minutes_to_tip, side, bid, ask, yes_bid, yes_ask, no_bid, no_ask,
               line, yes_sub_title, kalshi_title, game_id, model_p, spread
        FROM c WHERE rn = 1
    """).df()
    con.close()
    # results.jsonl
    res_map = {}
    n_res = 0
    ncaab_res = 0
    ncaab_res_dates = set()
    for line in open(RESULTS_PATH, "r", encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        n_res += 1
        r = o.get("result")
        if r in ("yes", "no"):
            t = str(o.get("ticker"))
            res_map[t] = r
            if t.startswith("KXNCAAMB"):
                ncaab_res += 1
                ts = o.get("settled") or o.get("fetched_at")
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
                    ncaab_res_dates.add(dt.astimezone(ET).strftime("%Y-%m-%d"))
                except Exception:
                    pass
    panel["result"] = panel["ticker"].astype(str).map(res_map)
    panel["y"] = np.where(panel["result"].astype(str) == panel["side"].astype(str), 1.0, 0.0)
    n_before_outcome = len(panel)
    panel = panel[panel["result"].isin(["yes", "no"])].copy()
    panel["family"] = panel["series"].map(SERIES)
    panel["date"] = panel["sd"].astype(str)
    panel = panel[~panel["date"].isin(NOV_EXCL)].copy()
    panel["gid"] = panel["gid"].astype(str)
    panel["ticker"] = panel["ticker"].astype(str)
    panel["ask"] = pd.to_numeric(panel["ask"], errors="coerce")
    panel["bid"] = pd.to_numeric(panel["bid"], errors="coerce")
    panel["mid"] = (panel["ask"] + panel["bid"]) / 2.0
    panel["p_b1"] = panel["ask"].astype(float)
    panel["p_mid"] = np.clip(panel["mid"].astype(float), 0.01, 0.99)
    # game_key team pairs
    gp["teamname"] = np.where(gp["series"] == "KXNCAAMBSPREAD",
                              gp["yes_sub_title"].astype(str).str.split(" wins by over").str[0],
                              gp["yes_sub_title"].astype(str))
    pairs = {}
    for gk, g in gp.groupby("gk", sort=False):
        names = sorted(set(g["teamname"].dropna().astype(str)))
        pairs[str(gk)] = names
    # map team names -> Nov ESPN team_id
    all_names = set()
    for v in pairs.values():
        all_names.update(v)
    name_map = {nm: matcher.match(nm) for nm in all_names}
    # map row team_a / pair
    def team_a_from_row(row):
        fam = row["family"]
        s = str(row["yes_sub_title"])
        if fam == "GAME":
            return s.strip()
        if fam == "SPREAD":
            return s.split(" wins by over")[0].strip()
        return None

    panel["team_a_name"] = panel.apply(team_a_from_row, axis=1)
    pair_names = panel["gid"].map(pairs)
    panel["pair_ok"] = pair_names.apply(lambda x: isinstance(x, list) and len(x) == 2)

    def resolve_pair(row):
        pn = row["_pair"]
        if not isinstance(pn, list) or len(pn) != 2:
            return (None, None, None, None)
        n1, n2 = pn[0], pn[1]
        t1, t2 = name_map.get(n1), name_map.get(n2)
        if row["family"] == "TOTAL":
            return (t1, t2, n1, n2)
        an = row["team_a_name"]
        if an is None:
            return (None, None, None, None)
        # identify which pair name matches team_a_name
        if norm_name(an) == norm_name(n1):
            other = n2
        elif norm_name(an) == norm_name(n2):
            other = n1
        else:
            # fuzzy pick
            s1 = SequenceMatcher(None, norm_name(an), norm_name(n1)).ratio()
            s2 = SequenceMatcher(None, norm_name(an), norm_name(n2)).ratio()
            other = n2 if s1 >= s2 else n1
            if s1 >= s2:
                return (t1, t2, an, other)
            return (t2, t1, an, other)
        ta = name_map.get(an)
        # prefer within-pair tid if name mismatch
        if ta is None:
            ta = t1 if norm_name(an) == norm_name(n1) or norm_name(n1).startswith(norm_name(an)) else t2
        to = name_map.get(other)
        if to is None:
            to = t2 if ta == t1 else t1
        return (ta, to, an, other)

    panel["_pair"] = pair_names
    resolved = panel.apply(resolve_pair, axis=1, result_type="expand")
    resolved.columns = ["ta_id", "to_id", "ta_name", "to_name"]
    panel = pd.concat([panel, resolved], axis=1)
    # subject/opponent orientation
    is_yes = panel["side"].astype(str).str.lower() == "yes"
    panel["subject_id"] = np.where(is_yes, panel["ta_id"], panel["to_id"])
    panel["opp_id"] = np.where(is_yes, panel["to_id"], panel["ta_id"])
    # for TOTAL: ta_id/to_id are pair teams (sym), set team1/team2
    panel["team1_id"] = panel["ta_id"]
    panel["team2_id"] = panel["to_id"]
    audit = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]),
                            unique_games=int(cov_all["games"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"]),
                            ncaab_rows=int(cov_ncaab["rows"]),
                            ncaab_unique_legs=int(cov_ncaab["legs"]),
                            ncaab_games=int(cov_ncaab["games"]),
                            ncaab_et_dates=int(cov_ncaab["et_dates"]),
                            ncaab_date_min=str(cov_ncaab["d0"]),
                            ncaab_date_max=str(cov_ncaab["d1"])),
        results_jsonl=dict(rows_parsed=int(n_res), settled_yesno=len(res_map),
                           ncaab_settled_tickers=int(ncaab_res),
                           ncaab_settled_et_dates=int(len(ncaab_res_dates))),
        coverage_gate=bool(int(cov_ncaab["et_dates"]) >= 15
                          and int(cov_ncaab["legs"]) >= 23000
                          and len(ncaab_res_dates) >= 15),
        panel_rows_before_outcome=int(n_before_outcome),
        panel_rows_settled=int(len(panel)),
        panel_rows_dropped_no_outcome=int(n_before_outcome - len(panel)),
        panel_games=int(panel["gid"].nunique()),
        panel_dates=int(panel["date"].nunique()),
        panel_date_min=str(panel["date"].min()) if len(panel) else None,
        panel_date_max=str(panel["date"].max()) if len(panel) else None,
        family_counts=panel["family"].value_counts().to_dict(),
        spread_max=float(panel["spread"].max()) if len(panel) else None,
        pair_ok_frac=float(panel["pair_ok"].mean()) if len(panel) else None,
        team_a_mapped_frac=float(panel["ta_id"].notna().mean()) if len(panel) else None,
        team_o_mapped_frac=float(panel["to_id"].notna().mean()) if len(panel) else None,
    )
    return panel, audit, name_map, pairs


# ---------------------------------------------------------------------------
# Attach profiles + feature matrix
# ---------------------------------------------------------------------------
def attach_features(df, profiles_by_date, league_by_date, profile_final, league_final,
                    is_f3=False):
    rows = []
    for _, r in df.iterrows():
        fam = r["family"]
        d = str(r["date"])
        s_id = r["subject_id"]
        o_id = r["opp_id"]
        if is_f3:
            p_s = profile_final.get(str(s_id), league_final) if s_id is not None and not pd.isna(s_id) else league_final
            p_o = profile_final.get(str(o_id), league_final) if o_id is not None and not pd.isna(o_id) else league_final
        else:
            if s_id is not None and not pd.isna(s_id) and (str(s_id), d) in profiles_by_date:
                p_s = profiles_by_date[(str(s_id), d)]
            else:
                p_s = league_by_date.get(d, league_final)
            if o_id is not None and not pd.isna(o_id) and (str(o_id), d) in profiles_by_date:
                p_o = profiles_by_date[(str(o_id), d)]
            else:
                p_o = league_by_date.get(d, league_final)
        feats, cols = make_features(p_s, p_o, fam)
        rec = {"_feat_cols": cols,
               "_n_prior_subj": p_s.get("n_prior", 0),
               "_n_prior_opp": p_o.get("n_prior", 0)}
        rec.update(feats)
        rows.append(rec)
    fd = pd.DataFrame(rows)
    out = pd.concat([df.reset_index(drop=True), fd.reset_index(drop=True)], axis=1)
    return out


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------
def add_score_tests(split_name, df, p_cols, formal):
    for fam in FAMILIES:
        for bname, (lo, hi) in BANDS.items():
            sub_all = df[(df["family"] == fam) & (df["ask"] >= lo) & (df["ask"] < hi)]
            if len(sub_all) < MIN_CELL_N:
                continue
            y = sub_all["y"].to_numpy(float)
            ask = sub_all["ask"].to_numpy(float)
            mid = sub_all["p_mid"].to_numpy(float)
            for spec in SPECS:
                if spec not in p_cols:
                    continue
                pm = sub_all[p_cols[spec]].to_numpy(float)
                for base_name, pb in [("B1_market_close", ask), ("Kalshi_mid", mid)]:
                    for metric in ("brier", "logloss"):
                        if metric == "brier":
                            lm = (pm - y) ** 2
                            lb = (pb - y) ** 2
                        else:
                            lm = logloss_vec(y, pm)
                            lb = logloss_vec(y, pb)
                        delta = lm - lb
                        for cl_name, cl_col in [("gid", "gid"), ("date", "date")]:
                            bd = cluster_boot_delta(delta, sub_all[cl_col].astype(str).to_numpy(),
                                                    B=B_BOOT, seed=next_seed())
                            rec = dict(
                                id=f"{split_name}|{fam}|{bname}|{spec}|{base_name}|{metric}|{cl_name}",
                                kind="score", split=split_name, family=fam, band=bname,
                                spec=spec, baseline=base_name, metric=metric,
                                cluster=cl_name, n=int(len(sub_all)),
                                n_games=int(sub_all["gid"].nunique()),
                                n_dates=int(sub_all["date"].nunique()),
                                point=bd["point"], ci=bd["ci"], p_value=bd["p_two"],
                                n_clusters=bd["n_clusters"], status="ok")
                            formal.append(rec)
    return formal


def add_roi_tests(df, p_cols, formal, roi_reports):
    for fam in FAMILIES:
        for bname, (lo, hi) in BANDS.items():
            sub_all = df[(df["family"] == fam) & (df["ask"] >= lo) & (df["ask"] < hi)].copy()
            if len(sub_all) == 0:
                continue
            y = sub_all["y"].to_numpy(float)
            ask = sub_all["ask"].to_numpy(float)
            fee = kalshi_fee_vec(ask)
            cost = ask + fee
            for spec in SPECS:
                pcol = p_cols.get(spec)
                if pcol is None:
                    continue
                pm = sub_all[pcol].to_numpy(float)
                edge = pm - ask - fee
                sel = edge > 0
                n_sel = int(sel.sum())
                rec_pt = dict(family=fam, band=bname, spec=spec, n=int(n_sel),
                              n_games=int(sub_all.loc[sel, "gid"].nunique()) if n_sel else 0,
                              n_dates=int(sub_all.loc[sel, "date"].nunique()) if n_sel else 0,
                              mean_edge=float(edge[sel].mean()) if n_sel else None)
                if n_sel == 0:
                    rec_pt["status"] = "no_selected"
                    roi_reports.append(rec_pt)
                    continue
                if n_sel < MIN_CELL_N:
                    rec_pt["status"] = "too_few"
                    roi_reports.append(rec_pt)
                    continue
                profit = (y - ask - fee)[sel]
                cost_sel = cost[sel]
                for cl_name, cl_col in [("gid", "gid"), ("date", "date")]:
                    br = cluster_boot_roi(profit, cost_sel,
                                          sub_all.loc[sel, cl_col].astype(str).to_numpy(),
                                          B=B_BOOT, seed=next_seed())
                    test = dict(
                        id=f"ROI|{fam}|{bname}|{spec}|{cl_name}",
                        kind="roi", split="F3", family=fam, band=bname, spec=spec,
                        baseline="real_Kalshi_ask", metric="roi_post_fee",
                        cluster=cl_name, n=n_sel,
                        n_games=int(sub_all.loc[sel, "gid"].nunique()),
                        n_dates=int(sub_all.loc[sel, "date"].nunique()),
                        point=br["point"], ci=br["ci"], p_value=br["p_two"],
                        p_pos=br["p_pos"], n_clusters=br["n_clusters"], status="ok")
                    formal.append(test)
                    rec_pt[cl_name] = dict(point=br["point"], ci=br["ci"],
                                           p_pos=br["p_pos"], p_two=br["p_two"])
                rec_pt["status"] = "ok"
                roi_reports.append(rec_pt)
    return formal, roi_reports


def apply_multiplicity(formal):
    pvals = [t.get("p_value") for t in formal]
    qbh = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for t, qb, qo in zip(formal, qbh, qh):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qo) else float(qo)
        if t["kind"] == "score":
            t["pass_bh"] = bool(
                t.get("point") is not None and t["point"] < 0
                and t.get("ci") and t["ci"][1] is not None and t["ci"][1] < 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
            t["pass_holm"] = bool(t["pass_bh"] and t.get("q_holm") is not None
                                  and t["q_holm"] <= 0.05)
        else:
            t["pass_bh"] = bool(
                t.get("point") is not None and t["point"] > 0
                and t.get("ci") and t["ci"][0] is not None and t["ci"][0] > 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
            t["pass_holm"] = bool(t["pass_bh"] and t.get("q_holm") is not None
                                  and t["q_holm"] <= 0.05)
    return formal


def summarize_metrics(df, p_cols):
    rows = []
    for split in df["split"].unique():
        for fam in FAMILIES:
            for bname, (lo, hi) in BANDS.items():
                sub = df[(df["split"] == split) & (df["family"] == fam)
                         & (df["ask"] >= lo) & (df["ask"] < hi)]
                if len(sub) == 0:
                    continue
                y = sub["y"].to_numpy(float)
                ask = sub["ask"].to_numpy(float)
                mid = sub["p_mid"].to_numpy(float)
                rec = dict(split=split, family=fam, band=bname, n=int(len(sub)),
                           n_games=int(sub["gid"].nunique()),
                           n_dates=int(sub["date"].nunique()),
                           hit=float(y.mean()), mean_ask=float(ask.mean()),
                           mean_mid=float(mid.mean()),
                           brier_ask=float(np.mean((ask - y) ** 2)),
                           brier_mid=float(np.mean((mid - y) ** 2)),
                           ll_ask=float(np.mean(logloss_vec(y, ask))),
                           ll_mid=float(np.mean(logloss_vec(y, mid))))
                for spec in SPECS + ["EXISTING_MODEL"]:
                    col = p_cols.get(spec)
                    if col is None:
                        if spec == "EXISTING_MODEL" and "p_existing" in sub.columns:
                            pp = pd.to_numeric(sub["p_existing"], errors="coerce").to_numpy(float)
                            ok = np.isfinite(pp)
                            if ok.sum() > 0:
                                rec["existing_brier"] = float(np.mean((pp[ok] - y[ok]) ** 2))
                            continue
                        continue
                    pp = sub[col].to_numpy(float)
                    rec[f"{spec}_brier"] = float(np.mean((pp - y) ** 2))
                    rec[f"{spec}_ll"] = float(np.mean(logloss_vec(y, pp)))
                    rec[f"{spec}_mean_p"] = float(pp.mean())
                rows.append(rec)
    return rows


# ---------------------------------------------------------------------------
# Maker diagnostic (Guardrail 3; diagnostic-only because shadow dates < 15)
# ---------------------------------------------------------------------------
def run_maker_diag(f3_full):
    out = dict(shadow_path=str(SHADOW_SIM.relative_to(ROOT)),
               diagnostic_only=True, arms=[])
    if not SHADOW_SIM.exists():
        out["error"] = "shadow_sim_missing"
        return out
    try:
        spec = __import__("importlib.util").util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = __import__("importlib.util").util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        sh = sh[(sh["sport"] == "NCAAB") & (sh["spread"] <= SPREAD_MAX + 1e-9)].copy()
        sh = sh[~sh["slate_date"].astype(str).isin(list(NOV_EXCL))].copy()
        sh["slate_date"] = sh["slate_date"].astype(str)
        out["ncaab_rows"] = int(len(sh))
        out["ncaab_dates"] = sorted(sh["slate_date"].unique().tolist())
        out["ncaab_series"] = sh["series"].value_counts().to_dict()
        out["diagnostic_only"] = bool(len(out["ncaab_dates"]) < 15)
        f3m = f3_full[["ticker", "side", "p_full", "family"]].copy()
        m = sh.merge(f3m, on=["ticker", "side"], how="inner")
        out["matched_rows"] = int(len(m))
        if len(m) == 0:
            return out
        m = m[m["family"].isin(FAMILIES)].copy()
        out["matched_family"] = m["family"].value_counts().to_dict()
        for fam in FAMILIES:
            for bname, (lo, hi) in BANDS.items():
                sub = m[(m["family"] == fam) & (m["ask"] >= lo) & (m["ask"] < hi)].copy()
                if len(sub) < MIN_CELL_N:
                    continue
                fee_bid = kalshi_fee_vec(sub["L_bid"].to_numpy(float), MAKER)
                sub["edge_L"] = sub["p_full"].to_numpy(float) - sub["L_bid"].to_numpy(float) - fee_bid
                sel = sub[sub["edge_L"] > 0].copy()
                use_sel = len(sel) >= MIN_CELL_N
                diag_df = sel if use_sel else sub
                if len(diag_df) < MIN_CELL_N:
                    out["arms"].append(dict(family=fam, band=bname, n=int(len(sel)),
                                            n_all=int(len(sub)),
                                            status="too_few_rows"))
                    continue
                for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"),
                                               ("L_1c", "fill_1c", "bid1c")]:
                    try:
                        st = ms.cell_stats(diag_df, lim_col, fill_col, B=1000,
                                           seed=next_seed(), include_date=True)
                        if st is None:
                            continue
                        pt = st["point"]
                        out["arms"].append(dict(
                            family=fam, band=bname, variant=tag,
                            selection=("model_edge_L_gt_0" if use_sel else "all_rows_diagnostic"),
                            n=int(pt.get("n", len(diag_df))),
                            n_all=int(len(sub)),
                            n_fill=int(pt.get("n_fill", 0)),
                            fill_rate=pt.get("fill_rate"),
                            y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
                            adverse_vs_all=pt.get("adverse_vs_all"),
                            roi_fill=pt.get("roi_fill_ceil"),
                            roi_ci_gid=st.get("ci_gid", {}).get("roi_fill_ceil"),
                            roi_ci_date=st.get("ci_date", {}).get("roi_fill_ceil"),
                            status="ok"))
                    except Exception as e:
                        out["arms"].append(dict(family=fam, band=bname, variant=tag,
                                                error=str(e)[:200]))
        out["note"] = ("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                       "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid/bid+1c; "
                       "shadow NCAAB ET dates=10 (<15) => diagnostic-only, no maker ROI/EDGE claim.")
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading games + team matcher ...")
    con = duckdb.connect()
    games = con.execute(f"""
        SELECT league, CAST(game_id AS VARCHAR) AS game_id, date_utc, board_date,
               name, status, completed,
               CAST(home_id AS VARCHAR) AS home_id, home_abbr, home_name,
               CAST(away_id AS VARCHAR) AS away_id, away_abbr, away_name,
               home_score, away_score, neutral, venue, pbp_available
        FROM read_parquet('{str(GAMES_PATH)}')
    """).fetchdf()
    con.close()
    games["date_utc"] = games["date_utc"].astype(str)
    matcher = TeamMatcher(games)

    # 1) PBP prior profiles
    profiles_by_date, league_by_date, profile_final, league_final, pbp_audit = \
        build_pbp_profiles(games, PBP_PATH)
    log(f"PBP profiles built: games={pbp_audit['pbp_games']} dates={pbp_audit['n_pbp_et_dates']} "
        f"team_date_rows={pbp_audit['team_date_rows']}")

    # 2) Nov legs
    nov, nov_audit = build_nov_legs(games, matcher)
    nov = attach_features(nov, profiles_by_date, league_by_date,
                          profile_final, league_final, is_f3=False)
    nov["p_existing"] = pd.to_numeric(nov["p"], errors="coerce")
    nov["split"] = "NOV"
    log(f"Nov legs: rows={len(nov)} dates={nov['date'].nunique()} games={nov['gid'].nunique()} "
        f"family={nov_audit['family_counts']}")

    # 3) F3 panel
    f3, f3_audit, f3_names, f3_pairs = build_f3_panel(games, matcher)
    f3 = attach_features(f3, profiles_by_date, league_by_date,
                         profile_final, league_final, is_f3=True)
    f3["p_existing"] = pd.to_numeric(f3["model_p"], errors="coerce")
    f3["split"] = "F3"
    profile_cov = dict(
        nov_subj_prior_positive=float((pd.to_numeric(nov["_n_prior_subj"], errors="coerce") > 0).mean()),
        nov_opp_prior_positive=float((pd.to_numeric(nov["_n_prior_opp"], errors="coerce") > 0).mean()),
        nov_subj_prior_median=float(pd.to_numeric(nov["_n_prior_subj"], errors="coerce").median()),
        f3_subj_prior_positive=float((pd.to_numeric(f3["_n_prior_subj"], errors="coerce") > 0).mean()),
        f3_opp_prior_positive=float((pd.to_numeric(f3["_n_prior_opp"], errors="coerce") > 0).mean()),
        f3_subj_prior_median=float(pd.to_numeric(f3["_n_prior_subj"], errors="coerce").median()),
        f3_subj_prior_zero=int((pd.to_numeric(f3["_n_prior_subj"], errors="coerce") == 0).sum()),
        f3_opp_prior_zero=int((pd.to_numeric(f3["_n_prior_opp"], errors="coerce") == 0).sum()),
    )
    log(f"F3 panel: rows={len(f3)} dates={f3['date'].nunique()} games={f3['gid'].nunique()} "
        f"family={f3_audit['family_counts']} coverage_gate={f3_audit['coverage_gate']} "
        f"prior>0 subj={profile_cov['f3_subj_prior_positive']:.3f}")

    # feature columns per family
    fam_cols = {}
    for fam in FAMILIES:
        _, cols = make_features(profile_final.get("__NONE__", league_final),
                                league_final, fam)
        fam_cols[fam] = cols
    all_feat_cols = sorted(set().union(*[set(v) for v in fam_cols.values()]))

    # 4) Fixed chronological split for Nov (ET dates)
    dates = sorted(nov["date"].astype(str).unique().tolist())
    train_dates = dates[:TRAIN_N_DATES]
    oos_dates = dates[TRAIN_N_DATES:]
    nov_train = nov[nov["date"].isin(train_dates)].copy()
    nov_oos = nov[nov["date"].isin(oos_dates)].copy()
    log(f"Nov split: train_dates={len(train_dates)} ({train_dates[0]}..{train_dates[-1]}) "
        f"n={len(nov_train)}; oos_dates={len(oos_dates)} ({oos_dates[0]}..{oos_dates[-1]}) "
        f"n={len(nov_oos)}")

    # 5) Fit models per split/family/spec
    predictions = {}
    fit_audit = []
    for split_name, tr_df, te_df in [("NOV_OOS", nov_train, nov_oos),
                                     ("F3", nov, f3)]:
        for fam in FAMILIES:
            tr = tr_df[tr_df["family"] == fam].copy()
            te = te_df[te_df["family"] == fam].copy()
            if len(te) == 0:
                continue
            cols = fam_cols[fam]
            for spec in SPECS:
                use_cols = spec_cols(spec, fam, cols)
                if spec == "BASE6" and not use_cols:
                    continue
                if spec == "T2735U" and not use_cols:
                    continue
                if len(tr) < 50 or len(te) == 0:
                    continue
                try:
                    pm, pinfo = fit_predict_residual_beta(tr, te, use_cols,
                                                          anchor_col="p_mid",
                                                          beta=True, seed=SEED)
                except Exception as e:
                    log(f"  fit fail {split_name}|{fam}|{spec}: {e}")
                    continue
                colname = f"p_{split_name}_{fam}_{spec}"
                te[colname] = pm
                # store back into combined df via index mapping
                te_df.loc[te.index, colname] = pm
                fit_audit.append(dict(split=split_name, family=fam, spec=spec,
                                      n_train=int(len(tr)), n_test=int(len(te)),
                                      n_features=int(len(use_cols)),
                                      beta=pinfo.get("beta") if pinfo else None,
                                      w_norm=(float(np.linalg.norm(pinfo.get("w", [])))
                                              if pinfo and pinfo.get("w") is not None else None),
                                      p_mean=float(np.mean(pm)),
                                      p_min=float(np.min(pm)), p_max=float(np.max(pm))))
                log(f"  fit {split_name}|{fam}|{spec} n_train={len(tr)} n_test={len(te)} feats={len(use_cols)} mean_p={np.mean(pm):.4f}")

    # identify prediction columns per split/family
    p_cols_map = {}
    for split_name in ["NOV_OOS", "F3"]:
        p_cols_map[split_name] = {}
        for spec in SPECS:
            # use a generic column name list per family? We'll build per family inside tests
            pass

    # Attach combined prediction columns per row: p_MODEL_<spec> by family split
    # Simpler: build eval frames with p_MODEL_<spec> columns.
    def build_eval_frame(base_df, split_name):
        out = base_df.copy()
        for spec in SPECS:
            out[f"p_MODEL_{spec}"] = np.nan
        for fam in FAMILIES:
            mask_f = out["family"] == fam
            for spec in SPECS:
                cname = f"p_{split_name}_{fam}_{spec}"
                if cname in out.columns:
                    out.loc[mask_f, f"p_MODEL_{spec}"] = out.loc[mask_f, cname].to_numpy()
        return out

    nov_oos_eval = build_eval_frame(nov_oos, "NOV_OOS")
    f3_eval = build_eval_frame(f3, "F3")
    # Also attach FULL predictions into f3 for preds/maker
    f3_eval["p_full"] = f3_eval["p_MODEL_FULL"]
    f3_eval["p_b1"] = f3_eval["p_b1"]
    f3_eval["p_mid"] = f3_eval["p_mid"]
    f3_eval["outcome"] = f3_eval["y"]
    nov_oos_eval["p_full"] = nov_oos_eval["p_MODEL_FULL"]
    nov_oos_eval["outcome"] = nov_oos_eval["y"]
    combined_eval = pd.concat([nov_oos_eval, f3_eval], ignore_index=True, sort=False)

    # 6) Tests
    formal = []
    for split_name, ev in [("NOV_OOS", nov_oos_eval), ("F3", f3_eval)]:
        pc = {spec: f"p_MODEL_{spec}" for spec in SPECS
              if ev[f"p_MODEL_{spec}"].notna().any()}
        add_score_tests(split_name, ev, pc, formal)
    roi_reports = []
    pc_f3 = {spec: f"p_MODEL_{spec}" for spec in SPECS
             if f3_eval[f"p_MODEL_{spec}"].notna().any()}
    add_roi_tests(f3_eval, pc_f3, formal, roi_reports)
    apply_multiplicity(formal)
    log(f"formal tests={len(formal)} score={sum(t['kind']=='score' for t in formal)} "
        f"roi={sum(t['kind']=='roi' for t in formal)}")

    # 7) Summaries / gates
    metric_rows = summarize_metrics(combined_eval, {spec: f"p_MODEL_{spec}" for spec in SPECS})
    score_tests = [t for t in formal if t["kind"] == "score"]
    roi_tests = [t for t in formal if t["kind"] == "roi"]

    # dual baseline cell aggregation: (split, family, band, spec, metric)
    cell = defaultdict(dict)
    for t in score_tests:
        key = (t["split"], t["family"], t["band"], t["spec"], t["metric"])
        cell[key][(t["baseline"], t["cluster"])] = t
    dual_cells = []
    for key, dct in cell.items():
        needed = [(b, c) for b in ("B1_market_close", "Kalshi_mid") for c in ("gid", "date")]
        if all((b, c) in dct for b, c in needed):
            ok = all(dct[(b, c)].get("pass_bh", False) for b, c in needed)
            ok_holm = all(dct[(b, c)].get("pass_holm", False) for b, c in needed)
            if ok or ok_holm:
                dual_cells.append(dict(split=key[0], family=key[1], band=key[2],
                                       spec=key[3], metric=key[4], pass_bh=ok,
                                       pass_holm=ok_holm,
                                       points={f"{b}|{c}": dct[(b, c)]["point"]
                                               for b, c in needed}))
    dual_strict_both_metrics = []
    # group by split,family,band,spec
    cell_dual = defaultdict(set)
    for dc in dual_cells:
        if dc["pass_bh"]:
            cell_dual[(dc["split"], dc["family"], dc["band"], dc["spec"])].add(dc["metric"])
    for k, metrics in cell_dual.items():
        if {"brier", "logloss"} <= metrics:
            dual_strict_both_metrics.append(k)
    # intersection across NOV_OOS and F3 for deployable/edge
    nov_keys = {(f, b, s) for (sp, f, b, s) in cell_dual if sp == "NOV_OOS"
                and {"brier", "logloss"} <= cell_dual[(sp, f, b, s)]}
    f3_keys = {(f, b, s) for (sp, f, b, s) in cell_dual if sp == "F3"
               and {"brier", "logloss"} <= cell_dual[(sp, f, b, s)]}
    both_keys = sorted(nov_keys & f3_keys)
    # any metric dual beat
    nov_any = {(f, b, s) for (sp, f, b, s), m in cell_dual.items() if sp == "NOV_OOS"}
    f3_any = {(f, b, s) for (sp, f, b, s), m in cell_dual.items() if sp == "F3"}
    both_any = sorted(nov_any & f3_any)
    # ROI pass combos
    roi_pass = []
    roi_by_key = defaultdict(dict)
    for t in roi_tests:
        roi_by_key[(t["family"], t["band"], t["spec"])][t["cluster"]] = t
    for key, dct in roi_by_key.items():
        if "gid" in dct and "date" in dct:
            g, dd = dct["gid"], dct["date"]
            ci_ok = (g.get("ci") and g["ci"][0] is not None and g["ci"][0] > 0
                     and dd.get("ci") and dd["ci"][0] is not None and dd["ci"][0] > 0)
            q_ok = (g.get("q_bh") is not None and g["q_bh"] <= 0.05)
            roi_pass.append(dict(family=key[0], band=key[1], spec=key[2],
                                 ci_positive=bool(ci_ok), q_bh_ok=bool(q_ok),
                                 roi_gid=g.get("point"), ci_gid=g.get("ci"),
                                 roi_date=dd.get("point"), ci_date=dd.get("ci")))
    edge_roi = [r for r in roi_pass if r["ci_positive"]]
    # Verdict (strict: dual baseline both metrics on both splits + positive F3 ROI)
    edge = bool(len(both_keys) > 0 and len(edge_roi) > 0
                and any((f, b, s) in both_keys for f, b, s, in
                        [(r["family"], r["band"], r["spec"]) for r in edge_roi]))
    deployable = bool(len(both_keys) > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # 8) Maker diagnostic
    maker_diag = run_maker_diag(f3_eval)

    # 9) Guardrail audits
    guard = {}
    try:
        con = duckdb.connect()
        fs_audit = con.execute(f"""
            SELECT price_source, count(*) AS n
            FROM read_parquet('{str(FS_PARLAY)}')
            WHERE sport='NCAAB' GROUP BY 1
        """).df().to_dict("records")
        conv = con.execute("""
            SELECT count(*) AS rows, count(DISTINCT ticker) AS legs,
                   count(DISTINCT game_key) AS games,
                   count(DISTINCT CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
                   min(CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d0,
                   max(CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d1
            FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=True)
        """).df().iloc[0].to_dict()
        slq = con.execute(f"""
            SELECT season, count(*) AS n, count(DISTINCT gid) AS g,
                   count(DISTINCT date) AS d, count(DISTINCT price_source) AS ps
            FROM read_parquet('{str(SLQ_PATH)}')
            WHERE sport='NCAAB' GROUP BY 1 ORDER BY 1
        """).df().to_dict("records")
        slq_dec = con.execute(f"""
            SELECT count(*) n, count(DISTINCT gid) g, count(DISTINCT date) d,
                   avg(fair - ask) fair_minus_ask
            FROM read_parquet('{str(SLQ_PATH)}')
            WHERE sport='NCAAB' AND season='2026-27-Dec'
        """).df().iloc[0].to_dict()
        con.close()
        guard["fs_parlay_ncaab_price_source"] = fs_audit
        guard["translated_main_fair_used"] = 0
        guard["translated_main_fair_ncaab_rows"] = int(sum(
            r["n"] for r in fs_audit if str(r["price_source"]) == "translated_main_fair"))
        guard["quote_time_log_all_sports"] = {k: sanitize(v) for k, v in conv.items()}
        guard["slq037_ncaab"] = slq
        guard["slq037_ncaab_dec"] = {k: sanitize(v) for k, v in slq_dec.items()}
    except Exception as e:
        guard["audit_error"] = str(e)[:300]
    try:
        c = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        ev_ncaab = c.execute("SELECT count(*) FROM events WHERE sport LIKE '%ncaab%' OR sport LIKE '%college%'").fetchone()[0]
        ev_sports = c.execute("SELECT sport, count(*) FROM events GROUP BY 1").fetchall()
        c.close()
        guard["odds_hist_ncaab_events"] = int(ev_ncaab)
        guard["odds_hist_sports"] = {str(k): int(v) for k, v in ev_sports}
        guard["odds_hist_open_mode"] = "file:data/odds_hist.db?mode=ro"
    except Exception as e:
        guard["odds_hist_audit_error"] = str(e)[:300]
    guard["et_slate_date_joins"] = dict(
        nov_old_date_vs_et_mismatch=nov_audit["old_date_vs_et_mismatch"],
        nov_excluded_nov28_29=nov_audit["excluded_nov28_29"],
        f3_slate_date_source="game_start_utc -> America/New_York",
        pbp_slate_date_source="date_utc -> America/New_York",
        nov28_29_excluded=True,
    )
    guard["f3_coverage_gate"] = f3_audit["coverage_gate"]
    guard["f3_required_dates"] = 15
    guard["f3_required_legs"] = 23000
    guard["f3_full_coverage"] = f3_audit["quote_time_log"]
    guard["f3_results"] = f3_audit["results_jsonl"]
    guard["synthetic_ask_rows_used"] = 0
    guard["real_kalshi_asks_only"] = True
    guard["maker_diagnostic"] = maker_diag

    # 10) Frozen evaluator + blind recompute on primary F3 predictions (temp files deleted)
    frozen = dict(variant="F3_FULL_all_legs_taker", preds_rows=0)
    blind = None
    try:
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf = pd.DataFrame({
            "outcome": f3_eval["y"].astype(int).to_numpy(),
            "p_market": f3_eval["ask"].astype(float).to_numpy(),
            "p_model": f3_eval["p_MODEL_FULL"].astype(float).to_numpy(),
            "date": f3_eval["date"].astype(str).to_numpy(),
            "gid": f3_eval["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3_eval["ticker"].astype(str).to_numpy(),
            "side": f3_eval["side"].astype(str).to_numpy(),
            "family": f3_eval["family"].astype(str).to_numpy(),
        })
        pdf.to_csv(tmp_csv, index=False)
        frozen["preds_rows"] = int(len(pdf))
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", frozen["variant"],
               "--family", STEM, "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "ece_10bin",
                    "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            frozen["metrics"] = {k: sanitize(met.get(k)) for k in keep if met.get(k) is not None}
        else:
            frozen["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists() and frozen.get("metrics"):
            claimed = {k: frozen["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if frozen["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-500:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-500:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        frozen["error"] = str(e)[:400]
    log(f"frozen_evaluator + blind_recompute done: {frozen.get('metrics')} / {blind}")

    # 11) Save per-row OOS predictions (primary FULL model)
    preds = combined_eval.copy()
    pcols = ["split", "family", "gid", "ticker", "side", "date", "ask", "p_mid",
             "p_MODEL_FULL", "y"]
    if "p_existing" in preds.columns:
        pcols.append("p_existing")
    preds = preds[pcols].copy()
    preds = preds.rename(columns={"p_MODEL_FULL": "p_model", "ask": "p_market",
                                  "y": "outcome", "p_mid": "mid"})
    preds["outcome"] = preds["outcome"].astype(int)
    preds["p_market"] = preds["p_market"].astype(float)
    preds["p_model"] = preds["p_model"].astype(float)
    preds.to_parquet(OUT_PREDS, index=False)
    log(f"saved preds rows={len(preds)} -> {OUT_PREDS.name}")

    # 12) Metrics JSON + MD
    metrics = dict(
        study=STUDY, seed=SEED, verdict=verdict,
        EDGE=bool(edge), DEPLOYABLE_FIX=bool(deployable),
        gates=dict(
            dual_breif_ll_both_splits=[list(x) for x in both_keys],
            dual_any_metric_both_splits=[list(x) for x in both_any],
            dual_nov_oos=[list(x) for x in sorted(nov_any)],
            dual_f3=[list(x) for x in sorted(f3_any)],
            dual_score_cells=dual_cells,
            roi_positive_cells=edge_roi,
            roi_all_cells=roi_pass,
            deployable_fix=bool(deployable), edge=bool(edge),
            rule=("EDGE = dual baseline beat (both baselines, both clusters, BH q<=0.05, "
                  "Brier+logloss on NOV_OOS and F3) + positive post-fee F3 taker ROI "
                  "(both cluster CIs > 0); DEPLOYABLE FIX = dual baseline Brier/LL beat "
                  "(BH q<=0.05) on both splits; else NO EDGE."),
        ),
        data=dict(
            pbp=pbp_audit, nov_legs=nov_audit, f3=f3_audit,
            profile_coverage=profile_cov,
            nov_split=dict(train_dates=train_dates, oos_dates=oos_dates,
                           n_train=int(len(nov_train)), n_oos=int(len(nov_oos))),
            n_formal_tests=len(formal),
            n_score_tests=len(score_tests), n_roi_tests=len(roi_tests),
        ),
        guardrails=guard,
        maker_diagnostic=maker_diag,
        frozen_evaluator=frozen, blind_recompute=blind,
        metrics_summary=metric_rows,
        fit_audit=fit_audit,
        tests=formal,
        roi_reports=roi_reports,
        artifacts=dict(script=str((HERE / f"{STEM}.py").relative_to(ROOT)),
                       json=str(OUT_JSON.relative_to(ROOT)),
                       md=str(OUT_MD.relative_to(ROOT)),
                       preds=str(OUT_PREDS.relative_to(ROOT))),
    )
    OUT_JSON.write_text(json.dumps(sanitize(metrics), indent=2))
    log(f"saved JSON -> {OUT_JSON.name}")

    # compact markdown report
    L = []
    L.append(f"# FBQ-619: Leak-free prior-game NCAAB PBP process aggregates + full Dec-2026 F3 join\n")
    L.append(f"**Verdict: {verdict}** (EDGE={bool(edge)}, DEPLOYABLE_FIX={bool(deployable)}; "
             f"formal tests={len(formal)}, score={len(score_tests)}, roi={len(roi_tests)}; "
             f"B={B_BOOT} gid+ET-date clustered).\n")
    L.append("## Hypothesis & mechanics")
    L.append("Strictly prior-game expanding-window NCAAB team PBP profiles (shift(1) by ET "
             "slate_date, empirical-Bayes shrinkage K=5) joined by ET date/team IDs to Nov-2026 "
             "Kalshi legs and the full Dec-2026 F3 real-Kalshi panel (quote_time_log + results.jsonl). "
             "Residual-over-market-logit (market logit offset) + date-CV Beta calibration tested "
             "against BOTH B1_market_close (real Kalshi last-pregame ask) and Kalshi mid OOS.\n")
    L.append("## Data & coverage")
    L.append(f"- PBP: rows={pbp_audit['pbp_rows']:,}; games={pbp_audit['pbp_games']:,}; "
             f"ET dates={pbp_audit['n_pbp_et_dates']} ({pbp_audit['pbp_et_dates'][0]}.."
             f"{pbp_audit['pbp_et_dates'][-1]}); team-date rows={pbp_audit['team_date_rows']:,}; "
             f"teams={pbp_audit['teams']}.")
    L.append(f"- Nov legs: rows={nov_audit['rows_et_kept']:,} (excluded Nov 28-29={nov_audit['excluded_nov28_29']}), "
             f"ET dates={nov_audit['n_dates']} ({nov_audit['date_min']}..{nov_audit['date_max']}), "
             f"games={nov_audit['n_games']:,}; old-date vs ET mismatches={nov_audit['old_date_vs_et_mismatch']} "
             f"(ET recomputed from UTC). Split: train {train_dates[0]}..{train_dates[-1]} n={len(nov_train):,}; "
             f"OOS {oos_dates[0]}..{oos_dates[-1]} n={len(nov_oos):,}.")
    L.append(f"- F3 coverage gate={f3_audit['coverage_gate']}: quote_time_log NCAAB legs="
             f"{f3_audit['quote_time_log']['ncaab_unique_legs']:,}, ET dates="
             f"{f3_audit['quote_time_log']['ncaab_et_dates']} (all-sport legs="
             f"{f3_audit['quote_time_log']['unique_legs']:,}); results.jsonl rows={f3_audit['results_jsonl']['rows_parsed']:,}, "
             f"NCAAB settled tickers={f3_audit['results_jsonl']['ncaab_settled_tickers']:,}, "
             f"settled ET dates={f3_audit['results_jsonl']['ncaab_settled_et_dates']}.")
    L.append(f"- F3 NCAAB panel (quote_time_log + results.jsonl, last pregame snapshot, spread<=0.05, ET date): "
             f"rows={f3_audit['panel_rows_settled']:,}, games={f3_audit['panel_games']:,}, "
             f"ET dates={f3_audit['panel_dates']} ({f3_audit['panel_date_min']}..{f3_audit['panel_date_max']}), "
             f"families={f3_audit['family_counts']}, pair map ok={f3_audit['pair_ok_frac']:.4f}, "
             f"team_a mapped={f3_audit['team_a_mapped_frac']:.4f}.")
    L.append("- Guardrail 1: real Kalshi asks only; synthetic translated_main_fair rows used=0 "
             f"(fs_parlay_legs NCAAB sources={guard.get('fs_parlay_ncaab_price_source')}). "
             f"slq037 NCAAB Dec rows={guard.get('slq037_ncaab_dec',{}).get('n')} across "
             f"{guard.get('slq037_ncaab_dec',{}).get('d')} dates; fair-ask mean="
             f"{guard.get('slq037_ncaab_dec',{}).get('fair_minus_ask')}.")
    L.append(f"- Guardrail 2: ET slate_date from UTC->America/New_York, Nov 28-29 excluded; "
             f"odds_hist NCAAB events={guard.get('odds_hist_ncaab_events')} (NCAAB absent; B1 = real Kalshi closing ask).")
    L.append("- Guardrail 3: maker diagnostic only (shadow NCAAB ET dates="
             f"{len(maker_diag.get('ncaab_dates', []))} < 15); no maker ROI/EDGE claim.\n")
    L.append("## Features (strictly prior, shift(1) by ET slate_date, EB K=5)")
    L.append("- Base6: `prior_1h_pace` (1H PBP events/min), `prior_early_foul_rate` (team fouls "
             "first 10 min of 1H), `prior_late_clock_shot_rate` (share of team shots in final 5 min "
             "of each half), `prior_lead_volatility` (std of 1H score margin), `prior_oreb_rate` "
             "(OREB/(OREB+opp DREB)), `prior_ft_foul_game_rate` ((FTA+fouls)/2 per prior game).")
    L.append("- t2735u creative: 3PA-variance mismatch, press-vs-turnover vulnerability "
             "(`steal*opp_tov - opp_steal*tov`), bench-depth foul-resilience "
             "(`foul_depth*subs`), late-clock pace interaction, OREB-pressure mismatch, "
             "early-foul/FT interaction. Totals use symmetric averages/abs mismatches.")
    L.append("- Models: residual logistic on `logit(p_mid)` offset (L2=0.01) + 5-fold date-CV "
             "Beta calibration, fitted per family. Specs: M0_CAL, BASE6, T2735U, FULL.\n")
    L.append("## Summary metrics (primary FULL model vs baselines)")
    L.append("| split | family | band | n | hit | mean_ask | mean_mid | FULL_brier | ask_brier | mid_brier | FULL_ll | ask_ll | mid_ll |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in metric_rows:
        if "FULL_brier" not in r:
            continue
        L.append(f"| {r['split']} | {r['family']} | {r['band']} | {r['n']} | {r['hit']:.4f} | "
                 f"{r['mean_ask']:.4f} | {r['mean_mid']:.4f} | {r['FULL_brier']:.6f} | "
                 f"{r['brier_ask']:.6f} | {r['brier_mid']:.6f} | {r['FULL_ll']:.6f} | "
                 f"{r['ll_ask']:.6f} | {r['ll_mid']:.6f} |")
    L.append("\n## Score tests (clustered 95% CI, BH q)")
    L.append(f"- Formal score tests={len(score_tests)}; pass BH q<=0.05 (cell-level)={sum(1 for t in score_tests if t.get('pass_bh'))}; "
             f"HOLM={sum(1 for t in score_tests if t.get('pass_holm'))}.")
    if dual_cells:
        L.append("- Dual-baseline cells with any pass:")
        for dc in dual_cells[:30]:
            L.append(f"  - {dc}")
    else:
        L.append("- No (split, family, band, spec, metric) cell beat BOTH baselines on both clusters with BH q<=0.05.")
    L.append("- Key cell points (FULL, per cluster):")
    shown = 0
    for t in score_tests:
        if t["spec"] == "FULL" and t["cluster"] == "gid":
            L.append(f"  - {t['split']} {t['family']} {t['band']} vs {t['baseline']} {t['metric']}: "
                     f"delta={t['point']:.6f}, CI={t['ci']}, q_bh={t['q_bh']}, n={t['n']}")
            shown += 1
            if shown >= 48:
                break
    L.append("\n## F3 taker ROI (real Kalshi asks, edge=p_model-ask-exact_ceil_fee>0)")
    for r in roi_reports:
        if r.get("status") == "ok":
            L.append(f"- {r['family']} {r['band']} {r['spec']}: n_sel={r['n']}, mean_edge={r['mean_edge']:.4f}, "
                     f"ROI gid={r.get('gid',{}).get('point')} CI={r.get('gid',{}).get('ci')}, "
                     f"ROI date={r.get('date',{}).get('point')} CI={r.get('date',{}).get('ci')}")
    if not any(r.get("status") == "ok" for r in roi_reports):
        L.append("- No spec/family/band had >=20 selected legs; no ROI test.")
    L.append("\n## Maker diagnostic (Guardrail 3; diagnostic only)")
    L.append(f"- shadow_sim NCAAB rows={maker_diag.get('ncaab_rows')}, ET dates={len(maker_diag.get('ncaab_dates', []))} "
             f"(<15 -> diagnostic-only), matched={maker_diag.get('matched_rows')}, arms={len(maker_diag.get('arms', []))}.")
    L.append("\n## Frozen evaluator / blind recompute")
    L.append(f"- frozen_evaluator rows={frozen.get('preds_rows')}, variant={frozen.get('variant')}, "
             f"metrics={json.dumps(frozen.get('metrics', {}))}")
    L.append(f"- blind_recompute={json.dumps(blind) if blind is not None else None}")
    L.append("\n## Verdict & limits")
    if verdict == "NO EDGE":
        roi_txt = (f" Positive post-fee F3 taker ROI cells (n>=20): {len(edge_roi)} "
                   f"({[(r['family'], r['band'], r['spec'], round(r['roi_gid'], 4)) for r in edge_roi]}) "
                   if edge_roi else " Positive post-fee F3 taker ROI cells (n>=20): 0.")
        L.append("No spec/family/band beat BOTH B1_market_close and Kalshi mid on both clusters "
                 "with BH q<=0.05 on both NOV OOS and F3." + roi_txt +
                 " No PBP process feature set is deployable.")
    else:
        L.append(f"Verdict {verdict}; see gates JSON for exact cells and CIs. Strict guardrails applied.")
    L.append("- Limits: NCAAB is absent from odds_hist.db, so B1_market_close is the real Kalshi "
             "last-pregame ask; Nov PBP prior profiles rely on low game counts early (EB shrinkage); "
             "Dec F3 uses Nov-only prior profiles (no Dec PBP); F3 panel cells may include "
             "complementary legs within a game, handled by gid clustering.")
    L.append("\n## Artifacts & reproducibility")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; JSON: `{metrics['artifacts']['json']}`; "
             f"MD: `{metrics['artifacts']['md']}`; preds: `{metrics['artifacts']['preds']}`.")
    L.append("- All UTC timestamps converted to America/New_York ET before joins; Nov 28-29 excluded; "
             "real Kalshi asks only; no SQLite writes; no live processes/APIs/bets/secrets; temp "
             "frozen-evaluator files deleted.")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"saved MD -> {OUT_MD.name}; verdict={verdict}")
    # compact stdout summary
    print(json.dumps(sanitize(dict(
        verdict=verdict, EDGE=bool(edge), DEPLOYABLE_FIX=bool(deployable),
        formal_tests=len(formal), score_tests=len(score_tests), roi_tests=len(roi_tests),
        score_pass_bh=sum(1 for t in score_tests if t.get("pass_bh")),
        dual_cells=len(dual_cells), both_keys=both_keys,
        roi_positive=[r for r in edge_roi],
        f3_rows=f3_audit["panel_rows_settled"], f3_dates=f3_audit["panel_dates"],
        nov_oos_rows=int(len(nov_oos)),
    )), indent=2))


if __name__ == "__main__":
    main()
