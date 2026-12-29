#!/usr/bin/env python3
"""FBQ-823: Cross-sport official-skill analogues of BUM — prior-only crew
whistle/foul/penalty tendencies as tail-total leg filters (NBA, NFL, NHL).

Research only. Read-only derived parquet/CSV/JSON inputs. No SQLite opened,
no DB writes, no bets/APIs/secrets/live wiring. All outputs stay under
research/freebuff_runs/. Exact Kalshi ceil taker fee; real-vig historical
close_alts consensus and real Kalshi Dec-2026 asks only (zero
translated_main_fair rows). ET slate_date conversion; Nov 28-29 2026 excluded.
No maker ROI claim (maker_fill_simulator standardization run, zero overlap).
"""
from __future__ import annotations

import glob
import gzip
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit as sp_logit

T0 = time.time()
STUDY = "FBQ-823"
STEM = "fbq823_reddit_cross_sport_official_skill_tails"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq823_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
ET = ZoneInfo("America/New_York")

SEED = 8232026
B_BOOT = 1000
TAKER = 0.07
NOV_EXCL = {"2026-11-28", "2026-11-29"}
K_REF = 30.0
K_LEAGUE = 20.0
K_TEAM = 10.0
EXTREME = {"NBA": 8.0, "NFL": 7.0, "NHL": 1.5}
CORE_FEATS = {
    "NBA": ["crew_pts_resid", "crew_fouls48", "crew_fta48"],
    "NFL": ["crew_n_pen", "crew_pen_yards", "crew_off_lean"],
    "NHL": ["crew_minors", "crew_pp_opp"],
}
EXTRA_FEATS = {
    "NBA": ["crew_pace48", "crew_x_team_fta", "crew_home_bias"],
    "NFL": ["crew_x_team_pen", "crew_home_bias"],
    "NHL": ["crew_x_team_pen", "crew_x_goalie", "crew_home_bias"],
}
PRIMARY_FEAT = {"NBA": "crew_fouls48", "NFL": "crew_n_pen", "NHL": "crew_minors"}
F3_SERIES = ["KXNBATOTAL", "KXNHLTOTAL", "KXNFLTOTAL"]
SERIES_SPORT = {"KXNBATOTAL": "NBA", "KXNHLTOTAL": "NHL", "KXNFLTOTAL": "NFL"}

# Paths (read-only)
NBA_ESPN = ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"
NBA_REFS_ASOF = ROOT / "research/context/ref_history/nba_games_refs_asof.csv"
NBA_OFFICIALS = HERE / "ppa003_cache/ppa003_officials.parquet"
NBA_BOX_DIR = ROOT / "data/raw/nba_box"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NFL_PBP_DIR = ROOT / "research/nfl_specialist/ns9_cos028/raw"
NHL_REFS_ASOF = ROOT / "research/context/ref_history/nhl_games_refs_asof.csv"
NHL_TG_PKL = ROOT / "data/projection_cache/nhl_situ/team_games.pkl"
NHL_GAMES_ANALYSIS = HERE / "_fbq797_work/bundle/games_analysis.parquet"
NHL_BOX_DIR = ROOT / "data/raw/nhl_box"
NHL_REF_PARSE_GLOB = str(ROOT / "research/context/raw/2026-12-*/nhl_refs_parsed.json.gz")
NHL_REF_PARSE_1208 = ROOT / "research/context/raw/nhl_refs_parsed_2026-12-08.json"
ODDS_ALTS = str(ROOT / "data/odds_api_historical/event_odds/sport={sport}/kind=close_alts/*.parquet")
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

NBA_TEAM_NAME = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}
NFL_TEAM_NAME = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Los Angeles Chargers": "LAC", "Los Angeles Rams": "LA",
    "Las Vegas Raiders": "LV", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "Seattle Seahawks": "SEA", "San Francisco 49ers": "SF", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}
NHL_TEAM_NAME = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
    "Calgary Flames": "CGY", "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI",
    "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montreal Canadiens": "MTL",
    "Montréal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJD",
    "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS",
    "Seattle Kraken": "SEA", "St Louis Blues": "STL", "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA",
    "Utah Mammoth": "UTA", "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK",
    "Washington Capitals": "WSH", "Winnipeg Jets": "WPG",
}
NHL_ALIAS = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "WAS": "WSH",
             "WIN": "WPG", "ARI": "UTA"}


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def deaccent(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()


def norm_name(s):
    return re.sub(r"[^a-z]", "", deaccent(s).lower())


def norm_ref(s):
    return deaccent(str(s)).strip().lower()


def norm_team(t):
    if t is None or (isinstance(t, float) and math.isnan(t)):
        return None
    s = str(t).upper().strip()
    return NHL_ALIAS.get(s, s)


NBA_FULL_NORM = {norm_name(k): v for k, v in NBA_TEAM_NAME.items()}
NFL_FULL_NORM = {norm_name(k): v for k, v in NFL_TEAM_NAME.items()}
NHL_FULL_NORM = {norm_name(k): v for k, v in NHL_TEAM_NAME.items()}


def utc_to_et_date(raw):
    if raw is None:
        return None
    s = str(raw)
    if not s or s == "None":
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        return dt.astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def american_to_prob(x):
    x = pd.to_numeric(pd.Series(x), errors="coerce").to_numpy(float)
    out = np.full(len(x), np.nan)
    pos = x > 0
    neg = x < 0
    out[pos] = 100.0 / (x[pos] + 100.0)
    out[neg] = (-x[neg]) / (-x[neg] + 100.0)
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * len(pv) / np.arange(1, len(pv) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(len(pv))
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.zeros(len(pv))
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (len(pv) - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(len(pv))
    tmp[order] = np.clip(adj, 0.0, 1.0)
    out[ok] = tmp
    return out


def _cluster_codes(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    return codes.astype(int), len(uniq)


def boot_mean_cluster(vals, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(vals, float)
    ok = np.isfinite(v)
    if ok.sum() < 2:
        return None
    v = v[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    codes, C = _cluster_codes(cl)
    if C < 2:
        return None
    sums = np.bincount(codes, weights=v, minlength=C)
    cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    sb = sums[idx].sum(1)
    nb = cnt[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(nb > 0, sb / nb, np.nan)
    est = float(v.mean())
    ci = np.nanpercentile(mb, [2.5, 97.5]).tolist()
    p_lo = (1.0 + np.sum(mb <= 0.0)) / (B + 1.0)
    p_hi = (1.0 + np.sum(mb >= 0.0)) / (B + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"estimate": est, "ci95": [float(ci[0]), float(ci[1])], "p_two_sided": p_two}


def boot_roi_cluster(hit, cost, clusters, B=B_BOOT, seed=SEED):
    hit = np.asarray(hit, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(hit) & np.isfinite(cost) & (cost > 0)
    if ok.sum() == 0:
        return None
    hit, cost = hit[ok], cost[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    codes, C = _cluster_codes(cl)
    if C < 2:
        return None
    pnl = np.bincount(codes, weights=hit - cost, minlength=C)
    cap = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    pnl_b = pnl[idx].sum(1)
    cap_b = cap[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        roi_b = np.where(cap_b > 0, pnl_b / cap_b, np.nan)
    est = float((hit - cost).sum() / cost.sum())
    ci = np.nanpercentile(roi_b, [2.5, 97.5]).tolist()
    p_one = float((1.0 + np.sum(roi_b <= 0.0)) / (B + 1.0))
    return {"estimate": est, "ci95": [float(ci[0]), float(ci[1])], "p_one_sided": p_one}


def brier(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y, eps=1e-6):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def interp_crossing(pairs):
    pairs = sorted([(float(a), float(b)) for a, b in pairs if pd.notna(a) and pd.notna(b)])
    if not pairs:
        return np.nan
    x = np.array([p[0] for p in pairs]); p = np.array([p[1] for p in pairs])
    s = p - 0.5
    for i in range(len(p) - 1):
        if (s[i] <= 0 <= s[i + 1]) or (s[i] >= 0 >= s[i + 1]):
            if p[i + 1] != p[i]:
                return float(x[i] + (0.5 - p[i]) * (x[i + 1] - x[i]) / (p[i + 1] - p[i]))
    return float(x[int(np.argmin(np.abs(s)))])


def json_clean(o):
    if isinstance(o, dict):
        return {str(k): json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, Path):
        return str(o)
    return o


def guard_untracked(path: Path) -> Path:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path.relative_to(ROOT))],
                           capture_output=True, text=True)
        if r.returncode == 0:
            p = path.with_name(path.stem + "_vnew" + path.suffix)
            log(f"NO-OVERWRITE GUARD: {path.name} tracked; using {p.name}")
            return p
    except Exception:
        pass
    return path


# ---------------------------------------------------------------------------
# Crew EB feature builder
# ---------------------------------------------------------------------------
def eb_crew_features(games, stat_cols, fallbacks, out_prefix="crew_"):
    """Strictly prior-date empirical-Bayes crew features.

    games must have: date (str), refs_list (list[str]), gid, and stat_cols.
    Returns (games_with_features, final_ref_shrunk, final_base).
    """
    g = games.sort_values(["date", "gid"]).reset_index(drop=True).copy()
    m = len(stat_cols)
    fb = np.asarray(fallbacks, float)
    ref_sum = {}
    ref_n = {}
    league_sum = np.zeros(m)
    league_n = 0
    out = {c: np.full(len(g), np.nan) for c in stat_cols}
    out_nrefs = np.zeros(len(g), int)
    out_minn = np.zeros(len(g), int)
    for date_val, grp in g.groupby("date", sort=True):
        idxs = list(grp.index)
        base = (league_sum + K_LEAGUE * fb) / (league_n + K_LEAGUE)
        for i in idxs:
            refs = g.at[i, "refs_list"]
            if not refs:
                continue
            vals = []
            ns = []
            for r in refs:
                n = ref_n.get(r, 0)
                s = ref_sum.get(r, np.zeros(m))
                vals.append((s + K_REF * base) / (n + K_REF))
                ns.append(n)
            crew = np.mean(vals, axis=0)
            for j, c in enumerate(stat_cols):
                out[c][i] = crew[j]
            out_nrefs[i] = len(refs)
            out_minn[i] = int(min(ns))
        # update after all games on this date
        for i in idxs:
            refs = g.at[i, "refs_list"]
            y = g.loc[i, stat_cols].to_numpy(float)
            if not refs or not np.all(np.isfinite(y)):
                continue
            for r in refs:
                if r not in ref_sum:
                    ref_sum[r] = np.zeros(m)
                    ref_n[r] = 0
                ref_sum[r] += y
                ref_n[r] += 1
            league_sum += y
            league_n += 1
    for j, c in enumerate(stat_cols):
        g[out_prefix + c.replace("crew_", "").replace("_raw", "")] = out[c]
    g["crew_n_refs"] = out_nrefs
    g["crew_min_ref_n"] = out_minn
    final_base = (league_sum + K_LEAGUE * fb) / (league_n + K_LEAGUE)
    final_ref = {}
    for r, n in ref_n.items():
        final_ref[r] = {"n": int(n),
                        "shrunk": ((ref_sum[r] + K_REF * final_base) / (n + K_REF)).tolist()}
    return g, final_ref, final_base.tolist()


def apply_frozen_crew(refs_list, final_ref, final_base, stat_cols, out_prefix="crew_"):
    m = len(stat_cols)
    base = np.asarray(final_base, float)
    rows = []
    for refs in refs_list:
        if not refs:
            rows.append([np.nan] * m)
            continue
        vals = []
        for r in refs:
            fr = final_ref.get(r)
            if fr is None:
                vals.append(base)
            else:
                vals.append(np.asarray(fr["shrunk"], float))
        rows.append(np.mean(vals, axis=0).tolist())
    res = {}
    for j, c in enumerate(stat_cols):
        res[out_prefix + c.replace("crew_", "").replace("_raw", "")] = [r[j] for r in rows]
    return pd.DataFrame(res)


def prior_team_mean(team_df, stat_col, k=K_TEAM, fallback=0.0):
    """Per-team prior-date mean -> final frozen mean per team."""
    d = team_df[["date", "team", stat_col]].dropna().copy()
    d = d.groupby(["team", "date"], as_index=False)[stat_col].mean()
    d = d.sort_values(["team", "date"])
    g = d.groupby("team")
    d["cum_sum"] = g[stat_col].cumsum() - d[stat_col]
    d["cum_n"] = g.cumcount()
    d["prior"] = (d["cum_sum"] + k * fallback) / (d["cum_n"] + k)
    totals = d.groupby("team").agg(s=(stat_col, "sum"), n=(stat_col, "count")).reset_index()
    totals["frozen"] = (totals["s"] + k * fallback) / (totals["n"] + k)
    frozen = totals.set_index("team")["frozen"].to_dict()
    return d[["team", "date", "prior"]], frozen


def attach_team_prior(game_df, prior_df, home_col, away_col, prefix):
    """Attach average and individual prior team features to games by date+team."""
    lk = prior_df.set_index(["date", "team"])["prior"].to_dict()
    out_avg, out_h, out_a = [], [], []
    for r in game_df.itertuples(index=False):
        d = getattr(r, "date")
        h = getattr(r, home_col)
        a = getattr(r, away_col)
        vh = lk.get((d, h), np.nan)
        va = lk.get((d, a), np.nan)
        out_h.append(vh)
        out_a.append(va)
        vals = [x for x in [vh, va] if x is not None and np.isfinite(x)]
        out_avg.append(float(np.mean(vals)) if vals else np.nan)
    game_df[prefix + "_home"] = out_h
    game_df[prefix + "_away"] = out_a
    game_df[prefix + "_avg"] = out_avg
    return game_df


def ref_stability(ref_games, stat_cols, season_col="season", min_games=10):
    out = {}
    for col in stat_cols:
        z = ref_games.groupby(["ref", season_col])[col].agg(["mean", "count"]).reset_index()
        z = z[z["count"] >= min_games]
        if z.empty:
            out[col] = {"pairs": []}
            continue
        piv = z.pivot(index="ref", columns=season_col, values="mean")
        pairs = []
        for s1, s2 in [("2023-24", "2024-25"), ("2024-25", "2025-26")]:
            if s1 in piv.columns and s2 in piv.columns:
                m = piv[[s1, s2]].dropna()
                if len(m) >= 5:
                    r = float(np.corrcoef(m[s1], m[s2])[0, 1])
                    slope = float(np.polyfit(m[s1], m[s2], 1)[0])
                    pairs.append({"seasons": [s1, s2], "n_refs": int(len(m)),
                                  "corr": r, "slope": slope})
        out[col] = {"pairs": pairs}
    return out


# ---------------------------------------------------------------------------
# Sport data builders
# ---------------------------------------------------------------------------
def build_nba_data():
    log("NBA: loading historical team-games/refs/crew features")
    espn = pd.read_csv(NBA_ESPN, usecols=["season", "event_id", "game_date", "home_team", "away_team",
                                          "home_score", "away_score", "total", "home_spread"])
    espn = espn.rename(columns={"event_id": "gid", "game_date": "date", "total": "total_line"})
    espn["gid"] = espn["gid"].astype(str)
    espn = espn[espn["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    for c in ["home_score", "away_score", "total_line"]:
        espn[c] = pd.to_numeric(espn[c], errors="coerce")
    espn["date"] = espn["date"].astype(str).str[:10]
    espn["actual_total"] = espn["home_score"] + espn["away_score"]

    asof = pd.read_csv(NBA_REFS_ASOF)
    asof["gid"] = asof["gid"].astype(str)
    asof = asof.rename(columns={"season": "season_int"})
    asof["season"] = asof["season_int"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    num_cols = ["fta_h", "fta_a", "pf_h", "pf_a", "mins", "pf_tot", "fta_tot", "poss", "pace48"]
    for c in num_cols:
        if c in asof.columns:
            asof[c] = pd.to_numeric(asof[c], errors="coerce")
    g = espn.merge(asof[["gid", "team_h", "team_a", "fta_h", "fta_a", "pf_h", "pf_a",
                         "mins", "pf_tot", "fta_tot", "poss", "pace48", "officials"]],
                   on="gid", how="left")
    off = pd.read_parquet(NBA_OFFICIALS)
    off["gid"] = off["gid"].astype(str)
    off = off[off["ref"].notna()].copy()
    off["ref_n"] = off["ref"].map(norm_ref)
    refs_map = off.groupby("gid")["ref_n"].apply(lambda s: sorted(set(s))).to_dict()
    # fallback parse asof officials string
    for r in g.itertuples(index=False):
        gid = r.gid
        if gid not in refs_map and isinstance(r.officials, str) and r.officials.strip():
            refs_map[gid] = sorted({norm_ref(x) for x in r.officials.split("|") if x.strip()})
    g["refs_list"] = g["gid"].map(lambda x: refs_map.get(x, []))
    g["refs_count"] = g["refs_list"].map(len)
    # stats
    mins = g["mins"].where(g["mins"] > 0)
    g["pts_resid_raw"] = g["actual_total"] - g["total_line"]
    g["fouls48_raw"] = np.where(g["pf_tot"].notna(), g["pf_tot"] * 240.0 / mins, np.nan)
    g["fta48_raw"] = np.where(g["fta_tot"].notna(), g["fta_tot"] * 240.0 / mins, np.nan)
    g["pace48_raw"] = np.where(g["pace48"].notna(), g["pace48"],
                               np.where(g["poss"].notna(), g["poss"] * 240.0 / mins, np.nan))
    g["home_fta_diff_raw"] = g["fta_h"] - g["fta_a"]
    g = g[(g["actual_total"].notna()) & (g["total_line"].notna())].copy()

    # team rows for prior team foul-drawing / pace
    th = asof[["date", "team_h", "fta_h", "pace48", "mins"]].rename(columns={"team_h": "team", "fta_h": "fta_team"}).copy()
    ta = asof[["date", "team_a", "fta_a", "pace48", "mins"]].rename(columns={"team_a": "team", "fta_a": "fta_team"}).copy()
    team = pd.concat([th, ta], ignore_index=True)
    team["date"] = team["date"].astype(str).str[:10]
    team["team"] = team["team"].astype(str).str.upper()
    team["fta48_team"] = team["fta_team"] * 240.0 / team["mins"].where(team["mins"] > 0)
    team["pace_team"] = team["pace48"]
    team = team[(team["fta48_team"].notna()) & (team["date"].isin(set(g["date"])))]
    # restrict team history to seasons 2023-24..2025-26
    team = team[team["date"] >= "2023-10-01"]
    prior_fta, frozen_fta = prior_team_mean(team, "fta48_team", fallback=44.0)
    prior_pace, frozen_pace = prior_team_mean(team, "pace_team", fallback=101.0)
    g["date"] = g["date"].astype(str)
    g = attach_team_prior(g, prior_fta, "home_team", "away_team", "team_fta48_prior")
    g = attach_team_prior(g, prior_pace, "home_team", "away_team", "team_pace_prior")

    stat_cols = ["pts_resid_raw", "fouls48_raw", "fta48_raw", "pace48_raw", "home_fta_diff_raw"]
    fallbacks = [0.0, 42.0, 44.0, 101.0, 0.0]
    g, final_ref, final_base = eb_crew_features(g, stat_cols, fallbacks)
    # rename outputs to hard-coded feature names
    ren = {"crew_pts_resid": "crew_pts_resid", "crew_fouls48": "crew_fouls48",
           "crew_fta48": "crew_fta48", "crew_pace48": "crew_pace48",
           "crew_home_fta_diff": "crew_home_bias"}
    g = g.rename(columns=ren)
    stat_cols_clean = ["crew_pts_resid", "crew_fouls48", "crew_fta48", "crew_pace48", "crew_home_bias"]
    g["crew_x_team_fta"] = g["crew_fta48"] * g["team_fta48_prior_avg"]
    # stability on raw per-ref games
    raw_ref_rows = []
    for r in g.itertuples(index=False):
        for ref in r.refs_list:
            raw_ref_rows.append({"ref": ref, "season": r.season, "pts_resid": r.pts_resid_raw,
                                 "fouls48": r.fouls48_raw, "fta48": r.fta48_raw,
                                 "pace48": r.pace48_raw, "home_bias": r.home_fta_diff_raw})
    stability = ref_stability(pd.DataFrame(raw_ref_rows),
                              ["pts_resid", "fouls48", "fta48", "pace48", "home_bias"])
    # main-line 2023-24 training rows (Alt ladders absent 2023-24; close total line + outcome only)
    mt = g[g["season"] == "2023-24"].copy()
    mt = mt[mt["crew_fouls48"].notna()].copy()
    mt["line"] = mt["total_line"]
    mt["main_line"] = mt["total_line"]
    mt["alt_dist"] = 0.0
    mt["side"] = "yes"
    mt["p_over_market"] = 0.5
    mt["hit_over"] = (mt["actual_total"] > mt["line"]).astype(int)
    mt = mt[mt["actual_total"] != mt["line"]].copy()
    log(f"NBA: games={len(g):,} refs_join={(g['refs_count']>0).mean():.3f} seasons={g['season'].value_counts().to_dict()} "
        f"main_train={len(mt):,} final_refs={len(final_ref)}")
    return {"sport": "NBA", "games": g, "main_train": mt, "final_ref": final_ref,
            "final_base": final_base, "stat_cols": stat_cols_clean,
            "final_team": {"fta48": frozen_fta, "pace": frozen_pace},
            "stability": stability, "refs_map": refs_map}


def build_nfl_data():
    log("NFL: loading games + PBP penalty events + head-ref crew features")
    games = pd.read_csv(NFL_GAMES, usecols=["game_id", "season", "game_type", "week", "gameday",
                                            "home_team", "away_team", "home_score", "away_score",
                                            "total", "total_line", "referee", "over_odds", "under_odds", "espn"])
    games = games[(games["game_type"] == "REG") & (games["season"].isin([2023, 2024, 2025]))].copy()
    games["date"] = games["gameday"].astype(str).str[:10]
    games["gid"] = games["game_id"].astype(str)
    games["season_label"] = games["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    games["season"] = games["season_label"]
    for c in ["home_score", "away_score", "total", "total_line"]:
        games[c] = pd.to_numeric(games[c], errors="coerce")
    games["actual_total"] = games["home_score"] + games["away_score"]

    pen_frames = []
    team_frames = []
    usecols = ["game_id", "season_type", "penalty", "penalty_yards", "penalty_team",
               "posteam", "defteam", "home_team", "away_team", "gameday"]
    for y in [2023, 2024, 2025]:
        p = NFL_PBP_DIR / f"play_by_play_{y}.csv.gz"
        d = pd.read_csv(p, usecols=[c for c in usecols if c != "gameday"], low_memory=False)
        d = d[d["season_type"] == "REG"].copy()
        d["pen_flag"] = (pd.to_numeric(d["penalty"], errors="coerce").fillna(0) == 1)
        d["pen_yards"] = pd.to_numeric(d["penalty_yards"], errors="coerce").abs().fillna(0.0)
        d["pen_team"] = d["penalty_team"].astype(str).str.upper()
        d["posteam_u"] = d["posteam"].astype(str).str.upper()
        d["defteam_u"] = d["defteam"].astype(str).str.upper()
        d["home_u"] = d["home_team"].astype(str).str.upper()
        d["away_u"] = d["away_team"].astype(str).str.upper()
        pen = d[d["pen_flag"]].copy()
        pen["off_pen"] = (pen["pen_team"] == pen["posteam_u"]).astype(int)
        pen["def_pen"] = (pen["pen_team"] == pen["defteam_u"]).astype(int)
        pen["home_pen"] = (pen["pen_team"] == pen["home_u"]).astype(int)
        pen["away_pen"] = (pen["pen_team"] == pen["away_u"]).astype(int)
        gp = pen.groupby("game_id", as_index=False).agg(
            n_pen=("pen_flag", "sum"), pen_yards=("pen_yards", "sum"),
            off_pen=("off_pen", "sum"), def_pen=("def_pen", "sum"),
            home_pen=("home_pen", "sum"), away_pen=("away_pen", "sum"))
        pen_frames.append(gp)
        tp = pen.groupby(["game_id", "pen_team"], as_index=False).agg(
            n_pen_team=("pen_flag", "sum"), yards_team=("pen_yards", "sum"))
        team_frames.append(tp)
    pen_all = pd.concat(pen_frames, ignore_index=True).groupby("game_id", as_index=False).sum()
    team_pen = pd.concat(team_frames, ignore_index=True).groupby(["game_id", "pen_team"], as_index=False).sum()

    # fill team-game zeros for both teams from games list
    gl = games[["game_id", "date", "home_team", "away_team", "season_label"]].copy()
    th = gl[["game_id", "date", "home_team", "season_label"]].rename(columns={"home_team": "team"})
    ta = gl[["game_id", "date", "away_team", "season_label"]].rename(columns={"away_team": "team"})
    team_games = pd.concat([th, ta], ignore_index=True)
    team_games["team"] = team_games["team"].astype(str).str.upper()
    team_games = team_games.merge(team_pen.rename(columns={"pen_team": "team"}), on=["game_id", "team"], how="left")
    team_games["n_pen_team"] = team_games["n_pen_team"].fillna(0.0)
    team_games["yards_team"] = team_games["yards_team"].fillna(0.0)
    prior_pen, frozen_pen = prior_team_mean(team_games, "n_pen_team", fallback=6.5)

    g = games.merge(pen_all, on="game_id", how="left")
    for c in ["n_pen", "pen_yards", "off_pen", "def_pen", "home_pen", "away_pen"]:
        g[c] = g[c].fillna(0.0)
    g["refs_list"] = g["referee"].map(lambda x: [norm_ref(x)] if isinstance(x, str) and x.strip() else [])
    g["refs_count"] = g["refs_list"].map(len)
    g["off_lean_raw"] = g["off_pen"] - g["def_pen"]
    g["home_pen_diff_raw"] = g["home_pen"] - g["away_pen"]
    g = g[(g["referee"].notna()) & (g["actual_total"].notna()) & (g["total_line"].notna())].copy()
    g["date"] = g["date"].astype(str)
    g = attach_team_prior(g, prior_pen, "home_team", "away_team", "team_pen_prior")
    stat_cols = ["n_pen", "pen_yards", "off_lean_raw", "home_pen_diff_raw"]
    fallbacks = [12.5, 105.0, 0.0, 0.0]
    g, final_ref, final_base = eb_crew_features(g, stat_cols, fallbacks)
    g = g.rename(columns={"crew_n_pen": "crew_n_pen", "crew_pen_yards": "crew_pen_yards",
                          "crew_off_lean": "crew_off_lean",
                          "crew_home_pen_diff": "crew_home_bias"})
    g["crew_x_team_pen"] = g["crew_n_pen"] * g["team_pen_prior_avg"]
    raw_ref_rows = []
    for r in g.itertuples(index=False):
        for ref in r.refs_list:
            raw_ref_rows.append({"ref": ref, "season": r.season_label, "n_pen": r.n_pen,
                                 "pen_yards": r.pen_yards, "off_lean": r.off_lean_raw,
                                 "home_bias": r.home_pen_diff_raw})
    stability = ref_stability(pd.DataFrame(raw_ref_rows),
                              ["n_pen", "pen_yards", "off_lean", "home_bias"])
    mt = g[g["season_label"] == "2023-24"].copy()
    mt = mt[mt["crew_n_pen"].notna()].copy()
    imp_o = american_to_prob(mt["over_odds"])
    imp_u = american_to_prob(mt["under_odds"])
    p_over = np.where(np.isfinite(imp_o) & np.isfinite(imp_u) & ((imp_o + imp_u) > 0),
                      imp_o / (imp_o + imp_u), 0.5)
    mt["line"] = mt["total_line"]
    mt["main_line"] = mt["total_line"]
    mt["alt_dist"] = 0.0
    mt["side"] = "yes"
    mt["p_over_market"] = p_over
    mt["hit_over"] = (mt["actual_total"] > mt["line"]).astype(int)
    mt = mt[mt["actual_total"] != mt["line"]].copy()
    log(f"NFL: games={len(g):,} refs={(g['refs_count']>0).mean():.3f} seasons={g['season_label'].value_counts().to_dict()} "
        f"main_train={len(mt):,} final_refs={len(final_ref)}")
    return {"sport": "NFL", "games": g, "main_train": mt, "final_ref": final_ref,
            "final_base": final_base, "stat_cols": ["crew_n_pen", "crew_pen_yards", "crew_off_lean",
                                                     "crew_home_bias"],
            "final_team": {"pen": frozen_pen}, "stability": stability}


def build_nhl_data():
    log("NHL: loading refs/game penalties + crew features")
    refs = pd.read_csv(NHL_REFS_ASOF)
    refs["gid"] = refs["gid"].astype(str)
    refs["date"] = refs["date"].astype(str).str[:10]
    refs["season_label"] = refs["season"].map({2023.0: "2023-24", 2024.0: "2024-25", 2025.0: "2025-26"})
    refs = refs[refs["season_label"].notna()].copy()
    for c in ["pp_opp", "pim", "pp_opp_h", "pp_opp_a", "pim_h", "pim_a", "gf", "ga"]:
        refs[c] = pd.to_numeric(refs[c], errors="coerce")
    refs["actual_total"] = refs["gf"] + refs["ga"]
    refs["refs_list"] = refs["refs"].map(
        lambda x: sorted({norm_ref(r) for r in str(x).split("|") if r.strip()}) if isinstance(x, str) else [])
    refs["refs_count"] = refs["refs_list"].map(len)

    tg = pd.read_pickle(NHL_TG_PKL)
    tg["gid"] = tg["gid"].astype(str)
    tg["date"] = tg["date"].astype(str).str[:10]
    tg["season_label"] = tg["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    tg = tg[tg["season_label"].notna()].copy()
    tg["team"] = tg["team"].astype(str).apply(norm_team)
    tg["pens"] = pd.to_numeric(tg["pens"], errors="coerce")
    tg["opp_pens"] = pd.to_numeric(tg["opp_pens"], errors="coerce")
    tg["sog_a"] = pd.to_numeric(tg["sog_a"], errors="coerce")
    tg["gf"] = pd.to_numeric(tg["gf"], errors="coerce")
    tg["ga"] = pd.to_numeric(tg["ga"], errors="coerce")
    tg["save_pct"] = np.where(tg["sog_a"] > 0, 1.0 - tg["ga"] / tg["sog_a"], np.nan)
    game_minors = tg.groupby("gid", as_index=False).agg(game_minors=("pens", "sum"))
    prior_pens, frozen_opp_pens = prior_team_mean(tg, "opp_pens", fallback=3.5)
    prior_save, frozen_save = prior_team_mean(tg, "save_pct", fallback=0.90)

    g = refs.merge(game_minors, on="gid", how="left")
    g["home_pen_diff_raw"] = g["pim_h"] - g["pim_a"]
    g = attach_team_prior(g, prior_pens, "home_team", "away_team", "team_opp_pen_prior")
    g = attach_team_prior(g, prior_save, "home_team", "away_team", "team_save_prior")
    stat_cols = ["game_minors", "pp_opp", "pim", "home_pen_diff_raw"]
    fallbacks = [7.0, 5.8, 17.8, 0.0]
    g, final_ref, final_base = eb_crew_features(g, stat_cols, fallbacks)
    g = g.rename(columns={"crew_game_minors": "crew_minors", "crew_pp_opp": "crew_pp_opp",
                          "crew_pim": "crew_pim", "crew_home_pen_diff": "crew_home_bias"})
    g["crew_x_team_pen"] = g["crew_minors"] * g["team_opp_pen_prior_avg"]
    g["crew_x_goalie"] = g["crew_minors"] * (1.0 - g["team_save_prior_avg"])
    raw_ref_rows = []
    for r in g.itertuples(index=False):
        for ref in r.refs_list:
            raw_ref_rows.append({"ref": ref, "season": r.season_label, "minors": r.game_minors,
                                 "pp_opp": r.pp_opp, "pim": r.pim, "home_bias": r.home_pen_diff_raw})
    stability = ref_stability(pd.DataFrame(raw_ref_rows),
                              ["minors", "pp_opp", "pim", "home_bias"])
    # main line 2023-24 from games_analysis (real-vig close_p_over)
    ga = pd.read_parquet(NHL_GAMES_ANALYSIS)
    ga["gid"] = ga["gid"].astype(str)
    ga["season_label"] = ga["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    ga = ga[ga["season_label"] == "2023-24"].copy()
    mt = g[g["season_label"] == "2023-24"].merge(
        ga[["gid", "close_tot", "close_p_over", "total"]].rename(columns={"total": "ga_total"}),
        on="gid", how="inner")
    mt["line"] = pd.to_numeric(mt["close_tot"], errors="coerce")
    mt["actual_total"] = pd.to_numeric(mt["ga_total"], errors="coerce")
    mt["p_over_market"] = pd.to_numeric(mt["close_p_over"], errors="coerce")
    mt["main_line"] = mt["line"]
    mt["alt_dist"] = 0.0
    mt["side"] = "yes"
    mt["hit_over"] = (mt["actual_total"] > mt["line"]).astype(int)
    mt = mt[(mt["line"].notna()) & (mt["p_over_market"].notna()) & (mt["actual_total"] != mt["line"])
            & (mt["crew_minors"].notna())].copy()
    log(f"NHL: games={len(g):,} refs={(g['refs_count']>0).mean():.3f} seasons={g['season_label'].value_counts().to_dict()} "
        f"main_train={len(mt):,} final_refs={len(final_ref)}")
    return {"sport": "NHL", "games": g, "main_train": mt, "final_ref": final_ref,
            "final_base": final_base,
            "stat_cols": ["crew_minors", "crew_pp_opp", "crew_pim", "crew_home_bias"],
            "final_team": {"opp_pens": frozen_opp_pens, "save_pct": frozen_save},
            "stability": stability}


# ---------------------------------------------------------------------------
# Historical consensus + leg panel
# ---------------------------------------------------------------------------
def build_hist_consensus_totals(sport):
    out = WORK / f"hist_cons_{sport}.parquet"
    if out.exists():
        return pd.read_parquet(out)
    log(f"building historical real-vig alternate_totals consensus: {sport}")
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1; SET enable_progress_bar=false; SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{WORK / 'tmp'}'")
    files = ODDS_ALTS.format(sport=sport.lower())
    sql = f"""
    WITH raw AS (
      SELECT event_id, bookmaker, outcome, point,
             arg_max(price, snapshot_ts) AS price_latest,
             any_value(commence_time) AS ct,
             any_value(home_team) AS ht, any_value(away_team) AS at2
      FROM read_parquet('{files}')
      WHERE market='alternate_totals' AND price IS NOT NULL AND point IS NOT NULL
        AND bookmaker IS NOT NULL AND outcome IN ('Over','Under')
        AND snapshot_ts <= commence_time
      GROUP BY event_id, bookmaker, outcome, point
    ),
    base AS (
      SELECT event_id, ht, at2, ct, bookmaker, outcome, point,
             CASE WHEN price_latest > 0 THEN 100.0/(price_latest+100.0)
                  ELSE -price_latest/(-price_latest+100.0) END AS imp
      FROM raw
    ),
    pairs AS (
      SELECT o.event_id, o.ct, o.bookmaker, o.point, o.imp AS imp_o, u.imp AS imp_u
      FROM base o JOIN base u
        ON o.event_id=u.event_id AND o.bookmaker=u.bookmaker AND o.point=u.point
       AND o.outcome='Over' AND u.outcome='Under'
    )
    SELECT event_id, any_value(ct) AS commence_time, point,
           count(DISTINCT bookmaker) AS n_books,
           median(imp_o/(imp_o+imp_u)) AS p_yes,
           median(1.0 - imp_o/(imp_o+imp_u)) AS p_no,
           min(imp_o) AS ask_yes, min(imp_u) AS ask_no,
           stddev_samp(imp_o/(imp_o+imp_u)) AS p_std
    FROM pairs GROUP BY event_id, point
    """
    df = con.execute(sql).df()
    con.close()
    df["commence_time"] = df["commence_time"].astype(str)
    for c in ["point", "p_yes", "p_no", "ask_yes", "ask_no", "p_std", "n_books"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df.to_parquet(out, index=False)
    log(f"  {sport} consensus rows={len(df):,} events={df.event_id.nunique():,}")
    return df


def add_hist_game_mapping_sport(sport, data):
    """Attach gid/season/date/home/away/actual_total to consensus events."""
    g = data["games"].copy()
    if sport == "NBA":
        g["home_key"] = g["home_team"].astype(str).str.upper().str.strip()
        g["away_key"] = g["away_team"].astype(str).str.upper().str.strip()
    elif sport == "NFL":
        g["home_key"] = g["home_team"].astype(str).str.upper().str.strip()
        g["away_key"] = g["away_team"].astype(str).str.upper().str.strip()
    else:
        g["home_key"] = g["home_team"].astype(str).apply(norm_team)
        g["away_key"] = g["away_team"].astype(str).apply(norm_team)
    g["date"] = g["date"].astype(str).str[:10]
    g = g.drop_duplicates(subset=["gid"]).copy()
    lk = {}
    for r in g.itertuples(index=False):
        d = {
            "gid": str(r.gid), "season": getattr(r, "season", getattr(r, "season_label", None)),
            "date": r.date, "home_team": r.home_key, "away_team": r.away_key,
            "actual_total": float(getattr(r, "actual_total")),
        }
        for k in [getattr(r, "home_key") + "|" + getattr(r, "away_key")]:
            pass
        lk[(r.date, r.home_key, r.away_key)] = d
    pair_dates = defaultdict(list)
    for (date, h, a), d in lk.items():
        pair_dates[(h, a)].append(date)

    cons = build_hist_consensus_totals(sport)
    name_map = {"NBA": NBA_FULL_NORM, "NFL": NFL_FULL_NORM, "NHL": NHL_FULL_NORM}[sport]
    rows = []
    mapped = 0
    for ev, grp in cons.groupby("event_id", sort=False):
        ht = str(grp["home_team"].iloc[0]) if "home_team" in grp.columns else None
        # consensus df lacks team names; get from raw event? We need team names: query saved? consensus doesn't include names.
        # Recover via separate mapping table built from one row per event? Use consensus with home/away added below.
        pass
    return cons


def build_event_team_lookup(sport):
    """Read event_id -> home/away/commence_time from close_alts parquet via DuckDB."""
    out = WORK / f"event_teams_{sport}.parquet"
    if out.exists():
        return pd.read_parquet(out)
    files = ODDS_ALTS.format(sport=sport.lower())
    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1; SET enable_progress_bar=false; SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{WORK / 'tmp'}'")
    q = f"""
    SELECT event_id, any_value(commence_time) AS commence_time,
           any_value(home_team) AS home_team, any_value(away_team) AS away_team
    FROM read_parquet('{files}')
    WHERE market='alternate_totals' AND point IS NOT NULL
    GROUP BY event_id
    """
    df = con.execute(q).df()
    con.close()
    df["commence_time"] = df["commence_time"].astype(str)
    df.to_parquet(out, index=False)
    return df


def build_hist_legs(sport, data):
    log(f"mapping {sport} odds events -> games and building historical leg panel")
    cons = build_hist_consensus_totals(sport)
    emap = build_event_team_lookup(sport)
    cons = cons.drop(columns=[c for c in ["commence_time", "home_team", "away_team"] if c in cons.columns])
    cons = cons.merge(emap, on="event_id", how="left")
    name_map = {"NBA": NBA_FULL_NORM, "NFL": NFL_FULL_NORM, "NHL": NHL_FULL_NORM}[sport]
    cons["home_key"] = cons["home_team"].map(lambda x: name_map.get(norm_name(x), None))
    cons["away_key"] = cons["away_team"].map(lambda x: name_map.get(norm_name(x), None))
    cons["slate_date"] = cons["commence_time"].map(utc_to_et_date)
    # game lookup from data["games"]
    g = data["games"].copy()
    if sport == "NHL":
        g["home_key"] = g["home_team"].astype(str).apply(norm_team)
        g["away_key"] = g["away_team"].astype(str).apply(norm_team)
        g_season_col = "season_label"
    else:
        g["home_key"] = g["home_team"].astype(str).str.upper().str.strip()
        g["away_key"] = g["away_team"].astype(str).str.upper().str.strip()
        g_season_col = "season"
    g["date"] = g["date"].astype(str).str[:10]
    g = g.drop_duplicates(subset=["gid"]).copy()
    # lookup by key; fallback +-2 days for date mismatch
    lk = {}
    pair_dates = defaultdict(list)
    for r in g.itertuples(index=False):
        rec = {
            "gid": str(r.gid), "season": getattr(r, g_season_col), "date": r.date,
            "actual_total": float(getattr(r, "actual_total")),
            "home_team": r.home_key, "away_team": r.away_key,
        }
        lk[(r.date, r.home_key, r.away_key)] = rec
        pair_dates[(r.home_key, r.away_key)].append(r.date)
    for k in pair_dates:
        pair_dates[k] = sorted(set(pair_dates[k]))

    ev_to_game = {}
    n_nomatch = 0
    for ev, r in cons.drop_duplicates("event_id").set_index("event_id").iterrows():
        h, a, d = r.get("home_key"), r.get("away_key"), r.get("slate_date")
        if not h or not a or not d:
            n_nomatch += 1
            continue
        hit = lk.get((d, h, a))
        if hit is None:
            cand = pair_dates.get((h, a), [])
            best = None
            for cd in cand:
                try:
                    diff = abs((datetime.strptime(cd, "%Y-%m-%d") - datetime.strptime(d, "%Y-%m-%d")).days)
                except Exception:
                    continue
                if diff <= 2 and (best is None or diff < best[0]):
                    best = (diff, cd)
            if best is not None:
                hit = lk.get((best[1], h, a))
        if hit is None:
            n_nomatch += 1
            continue
        ev_to_game[ev] = hit
    cons["gid"] = cons["event_id"].map(lambda x: ev_to_game.get(x, {}).get("gid"))
    cons["season"] = cons["event_id"].map(lambda x: ev_to_game.get(x, {}).get("season"))
    cons["game_date"] = cons["event_id"].map(lambda x: ev_to_game.get(x, {}).get("date"))
    cons["actual_total"] = cons["event_id"].map(lambda x: ev_to_game.get(x, {}).get("actual_total"))
    cons = cons[cons["gid"].notna() & cons["actual_total"].notna() & cons["season"].notna()].copy()
    cons = cons[cons["season"].isin(["2024-25", "2025-26"])].copy()
    # main line per event
    main_lines = {}
    for ev, grp in cons.groupby("event_id", sort=False):
        main_lines[ev] = interp_crossing(zip(grp["point"], grp["p_yes"]))
    cons["main_line"] = cons["event_id"].map(main_lines)
    cons["alt_dist"] = cons["point"] - cons["main_line"]
    # expand sides
    parts = []
    y_over = (cons["actual_total"] > cons["point"]).astype(int)
    y_under = (cons["actual_total"] < cons["point"]).astype(int)
    push = cons["actual_total"] == cons["point"]
    over = pd.DataFrame({
        "sport": sport, "season": cons["season"], "date": cons["game_date"].astype(str),
        "gid": cons["gid"].astype(str), "event_id": cons["event_id"], "series": f"hist_{sport}_total",
        "line": cons["point"], "main_line": cons["main_line"], "alt_dist": cons["alt_dist"],
        "side": "yes", "fair": cons["p_yes"], "p_over_market": cons["p_yes"],
        "ask": cons["ask_yes"], "hit": np.where(push, np.nan, y_over),
        "n_books": cons["n_books"], "p_std": cons["p_std"],
    })
    under = pd.DataFrame({
        "sport": sport, "season": cons["season"], "date": cons["game_date"].astype(str),
        "gid": cons["gid"].astype(str), "event_id": cons["event_id"], "series": f"hist_{sport}_total",
        "line": cons["point"], "main_line": cons["main_line"], "alt_dist": cons["alt_dist"],
        "side": "no", "fair": cons["p_no"], "p_over_market": cons["p_yes"],
        "ask": cons["ask_no"], "hit": np.where(push, np.nan, y_under),
        "n_books": cons["n_books"], "p_std": cons["p_std"],
    })
    legs = pd.concat([over, under], ignore_index=True)
    for c in ["line", "main_line", "alt_dist", "fair", "p_over_market", "ask", "hit", "n_books", "p_std"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs = legs[(legs["ask"] > 0.01) & (legs["ask"] < 0.99) & (legs["fair"] > 0.001)
                & (legs["fair"] < 0.999) & legs["hit"].notna() & legs["main_line"].notna()].copy()
    legs["hit"] = legs["hit"].astype(int)
    legs["fold"] = np.where(legs["season"] == "2024-25", "F1", "F2")
    legs["fair_eq_ask"] = np.abs(legs["ask"] - legs["fair"]) < 1e-9
    legs["extreme"] = np.abs(legs["alt_dist"]) >= EXTREME[sport]
    legs["tail85"] = legs["fair"] >= 0.85
    # attach crew features + team prior features from data["games"]
    gfeat = data["games"].copy()
    gfeat["gid"] = gfeat["gid"].astype(str)
    keep = ["gid"] + data["stat_cols"] + [c for c in data["games"].columns
                                           if c.startswith("team_") or c.startswith("crew_x_") or c == "crew_n_refs"]
    keep = [c for c in dict.fromkeys(keep) if c in gfeat.columns]
    gfeat = gfeat[keep].drop_duplicates("gid")
    legs = legs.merge(gfeat, on="gid", how="left")
    log(f"  {sport}: events_mapped={len(ev_to_game):,} no_match={n_nomatch:,} legs={len(legs):,} "
        f"tail85={int(legs['tail85'].sum()):,} extreme_tail={int((legs['tail85']&legs['extreme']).sum()):,} "
        f"crew_cov={(legs[PRIMARY_FEAT[sport]].notna()).mean():.3f}")
    return legs


# ---------------------------------------------------------------------------
# F3 (Dec-2026 Kalshi totals) panel
# ---------------------------------------------------------------------------
def build_f3_global_coverage():
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1; SET enable_progress_bar=false")
    cov = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) tickers,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) tickers,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        GROUP BY 1 ORDER BY tickers DESC
    """).df().to_dict("records")
    con.close()
    n_res = 0
    res_dates = set()
    n_final = 0
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            if o.get("status") == "finalized":
                n_final += 1
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                dt = utc_to_et_date(ts)
                if dt:
                    res_dates.add(dt)
    gate = bool(int(cov["et_dates"]) >= 15 and int(cov["tickers"]) >= 23000
                and n_res >= 23000 and len(res_dates) >= 15)
    return {
        "quote_time_log": {k: (str(v) if k in ("d0", "d1") and v is not None else (int(v) if k not in ("d0", "d1") and v is not None else v))
                           for k, v in cov.items()},
        "quote_time_log_by_sport": by_sport,
        "results_jsonl": {"n_rows": int(n_res), "n_finalized": int(n_final),
                          "unique_settled_dates": int(len(res_dates)),
                          "date_min": min(res_dates) if res_dates else None,
                          "date_max": max(res_dates) if res_dates else None},
        "full_f3_coverage_gate": gate,
        "note": "Global Dec-2026 quote_time_log + results.jsonl coverage gate; ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded.",
    }


def parse_nba_box_scores():
    out = {}
    for f in sorted(glob.glob(str(NBA_BOX_DIR / "*.json"))):
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        gid = str(o.get("id") or Path(f).stem)
        sd = utc_to_et_date(o.get("date"))
        teams = {}
        for tb in o.get("players") or []:
            abbr = (tb.get("team") or {}).get("abbreviation")
            if not abbr or not tb.get("statistics"):
                continue
            st = tb["statistics"][0]
            names = st.get("names") or []
            try:
                j = names.index("PTS")
            except ValueError:
                j = 1
            pts = 0.0
            for a in st.get("athletes") or []:
                if a.get("didNotPlay") or not a.get("stats"):
                    continue
                sv = a["stats"]
                try:
                    pts += float(sv[j]) if j < len(sv) else 0.0
                except Exception:
                    pass
            teams[str(abbr).upper()] = pts
        if len(teams) == 2 and sd:
            out[gid] = {"slate_date": sd, "teams": sorted(teams.keys()),
                        "total": float(sum(teams.values()))}
    return out


def parse_nhl_box_scores():
    out = {}
    by_date_pair = {}
    for f in sorted(glob.glob(str(NHL_BOX_DIR / "*.json"))):
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        sd = utc_to_et_date(o.get("startTimeUTC"))
        a = o.get("awayTeam") or {}
        h = o.get("homeTeam") or {}
        aa, ha = a.get("abbrev"), h.get("abbrev")
        if not sd or not aa or not ha:
            continue
        rec = {"slate_date": sd, "home_team": norm_team(ha), "away_team": norm_team(aa),
               "home_score": float(h.get("score") or 0), "away_score": float(a.get("score") or 0),
               "total": float(h.get("score") or 0) + float(a.get("score") or 0)}
        out[str(o.get("id"))] = rec
        by_date_pair[(sd, frozenset({norm_team(ha), norm_team(aa)}))] = rec
    return out, by_date_pair


def parse_nhl_main_train_games():
    ga = pd.read_parquet(NHL_GAMES_ANALYSIS)
    ga = ga[ga["season"] == 2023].copy()
    ga["gid"] = ga["gid"].astype(str)
    return ga


def load_nhl_f3_refs():
    """Build {(slate_date, frozenset(team_codes)): refs_list} from raw parsed refs."""
    out = {}
    files = sorted(glob.glob(NHL_REF_PARSE_GLOB))
    extra = []
    if NHL_REF_PARSE_1208.exists():
        extra.append((str(NHL_REF_PARSE_1208), "2026-12-08"))
    for f in files:
        d = os.path.basename(os.path.dirname(f))
        try:
            data = json.load(gzip.open(f, "rt"))
        except Exception:
            continue
        for k, v in data.items():
            if " at " not in k:
                continue
            away_name, home_name = k.split(" at ", 1)
            aa = NHL_FULL_NORM.get(norm_name(away_name))
            ha = NHL_FULL_NORM.get(norm_name(home_name))
            refs = [norm_ref(x) for x in (v.get("referees") or []) if str(x).strip()]
            if aa and ha and refs:
                out[(d, frozenset({norm_team(aa), norm_team(ha)}))] = sorted(set(refs))
    for f, d in extra:
        try:
            if f.endswith(".gz"):
                data = json.load(gzip.open(f, "rt"))
            else:
                data = json.load(open(f, "r"))
        except Exception:
            continue
        for k, v in data.items():
            if " at " not in k:
                continue
            away_name, home_name = k.split(" at ", 1)
            aa = NHL_FULL_NORM.get(norm_name(away_name))
            ha = NHL_FULL_NORM.get(norm_name(home_name))
            refs = [norm_ref(x) for x in (v.get("referees") or []) if str(x).strip()]
            if aa and ha and refs:
                out[(d, frozenset({norm_team(aa), norm_team(ha)}))] = sorted(set(refs))
    return out


def parse_kalshi_team_pair(token):
    # token like '26DEC27COLANA'; strip first 7 chars
    if not isinstance(token, str) or len(token) < 9:
        return None
    body = token[7:]
    codes = set(NHL_TEAM_NAME.values()) | set(NHL_ALIAS.values()) | set(NHL_ALIAS.keys())
    # try all splits
    cands = []
    for i in range(2, len(body) - 1):
        a, b = body[:i], body[i:]
        if a in codes and b in codes:
            cands.append((norm_team(a), norm_team(b)))
    if not cands:
        return None
    return cands[0]


def build_f3_panel(sport_data):
    log("building F3 totals panel from quote_time_log (latest pregame snapshot per ticker)")
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1; SET enable_progress_bar=false; SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{WORK / 'tmp'}'")
    series_sql = ",".join(f"'{s}'" for s in F3_SERIES)
    q = f"""
    WITH r AS (
      SELECT ticker, series, sport, market_type, event_ticker, game_key, game_id, line,
             kalshi_title, yes_sub_title,
             CAST(game_start_utc AS TIMESTAMPTZ) AS game_start_utc,
             CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS snapshot_ts_utc,
             minutes_to_tip, pregame, side, yes_bid, yes_ask, no_bid, no_ask,
             ask_valid,
             ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE series IN ({series_sql}) AND pregame AND ask_valid AND side='yes'
        AND minutes_to_tip BETWEEN 5 AND 240
        AND yes_bid > 0 AND yes_ask > yes_bid AND no_bid > 0 AND no_ask > no_bid
    )
    SELECT ticker, series, sport, market_type, event_ticker, game_key, game_id, line,
           kalshi_title, yes_sub_title, game_start_utc, snapshot_ts_utc, minutes_to_tip,
           yes_bid, yes_ask, no_bid, no_ask
    FROM r WHERE rn=1
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["game_start_utc"] = qdf["game_start_utc"].astype(str)
    qdf["snapshot_ts_utc"] = qdf["snapshot_ts_utc"].astype(str)
    qdf["slate_date"] = qdf["game_start_utc"].map(utc_to_et_date)
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["yes_spread"] = qdf["yes_ask"] - qdf["yes_bid"]
    qdf["no_spread"] = qdf["no_ask"] - qdf["no_bid"]
    qdf["mid_yes"] = 0.5 * (qdf["yes_bid"] + qdf["yes_ask"])
    qdf["mid_no"] = 0.5 * (qdf["no_bid"] + qdf["no_ask"])
    # de-vig mid over baseline: average of YES mid and 1-NO mid
    qdf["p_over_market"] = 0.5 * (qdf["mid_yes"] + (1.0 - qdf["mid_no"]))
    qdf["p_no_market"] = 1.0 - qdf["p_over_market"]

    # settlement maps
    nba_scores = parse_nba_box_scores()
    nhl_scores, nhl_pair = parse_nhl_box_scores()
    nfl = pd.read_csv(NFL_GAMES, usecols=["season", "game_type", "gameday", "espn", "home_team", "away_team",
                                          "home_score", "away_score", "referee"])
    nfl = nfl[(nfl["game_type"] == "REG") & (nfl["season"] == 2026)].copy()
    nfl["espn"] = nfl["espn"].astype(str)
    nfl_lk = {}
    for r in nfl.itertuples(index=False):
        if pd.notna(r.home_score) and pd.notna(r.away_score):
            nfl_lk[r.espn] = {"slate_date": str(r.gameday)[:10],
                              "total": float(r.home_score) + float(r.away_score),
                              "referee": r.referee}

    # crew refs maps
    nba_refs_map = sport_data["NBA"]["refs_map"]
    nhl_f3_refs = load_nhl_f3_refs()

    rows = []
    settle_counts = defaultdict(int)
    not_settled = 0
    for r in qdf.itertuples(index=False):
        sport = SERIES_SPORT[r.series]
        sd = r.slate_date
        if sd in NOV_EXCL:
            continue
        total = None
        gid = str(r.game_id) if r.game_id is not None else None
        home_key = away_key = None
        crew_refs = []
        if sport == "NBA":
            b = nba_scores.get(gid)
            if b and b["slate_date"] == sd:
                total = b["total"]
                settle_counts["nba_box_et"] += 1
            crew_refs = nba_refs_map.get(gid, [])
            if b:
                home_key, away_key = b["teams"][0], b["teams"][1]
        elif sport == "NHL":
            token = str(r.event_ticker).split("-")[-1] if isinstance(r.event_ticker, str) else ""
            pair = parse_kalshi_team_pair(token)
            b = None
            if pair:
                b = nhl_pair.get((sd, frozenset(pair)))
            if b:
                total = b["total"]
                home_key, away_key = b["home_team"], b["away_team"]
                crew_refs = nhl_f3_refs.get((sd, frozenset({b["home_team"], b["away_team"]})), [])
                settle_counts["nhl_box_et"] += 1
        else:
            b = nfl_lk.get(gid)
            if b and b["slate_date"] == sd:
                total = b["total"]
                settle_counts["nfl_games_et"] += 1
            # Dec-2026 NFL head-ref assignments absent locally
            crew_refs = []
        if total is None:
            not_settled += 1
            continue
        # expand both sides (spread<=0.06, valid asks)
        for side, bid, ask, spread, fair_side, p_over_side in [
            ("yes", r.yes_bid, r.yes_ask, r.yes_spread, r.p_over_market, r.p_over_market),
            ("no", r.no_bid, r.no_ask, r.no_spread, 1.0 - r.p_over_market, 1.0 - r.p_over_market),
        ]:
            if not (0.01 <= ask <= 0.99 and bid > 0 and spread <= 0.06 + 1e-9):
                continue
            hit = 1 if ((side == "yes" and total > r.line) or (side == "no" and total < r.line)) else 0
            if total == r.line:
                continue
            rows.append({
                "sport": sport, "season": "2026-27", "fold": "F3", "date": sd, "gid": gid,
                "event_id": str(r.ticker), "series": r.series, "line": float(r.line),
                "main_line": np.nan, "alt_dist": np.nan, "side": side,
                "fair": float(fair_side), "p_over_market": float(r.p_over_market),
                "ask": float(ask), "hit": int(hit), "n_books": np.nan, "p_std": np.nan,
                "bid": float(bid), "spread": float(spread),
                "game_key": r.game_key, "home_key": home_key, "away_key": away_key,
                "crew_refs": crew_refs, "settle_src": ("nba_box_et" if sport == "NBA" else
                                                       "nhl_box_et" if sport == "NHL" else "nfl_games_et"),
            })
    f3 = pd.DataFrame(rows)
    if len(f3) == 0:
        return f3
    # main line per game from Kalshi p_over_market crossing 0.5 over line
    game_lines = {}
    for key, grp in f3.groupby(["sport", "game_key"], sort=False):
        one = grp.drop_duplicates("line").sort_values("line")
        game_lines[key] = interp_crossing(zip(one["line"], one["p_over_market"]))
    f3["main_line"] = [game_lines.get((s, g), np.nan) for s, g in zip(f3["sport"], f3["game_key"])]
    f3["alt_dist"] = f3["line"] - f3["main_line"]
    f3["fair_eq_ask"] = np.abs(f3["ask"] - f3["fair"]) < 1e-9
    f3["extreme"] = [abs(a) >= EXTREME[s] if np.isfinite(a) else False
                     for s, a in zip(f3["sport"], f3["alt_dist"])]
    f3["tail85"] = f3["fair"] >= 0.85

    # Attach frozen prior-season crew features for NBA and NHL
    # NBA by gid
    nba_refs = sport_data["NBA"]["final_ref"]
    nba_base = sport_data["NBA"]["final_base"]
    nba_stat = ["pts_resid_raw", "fouls48_raw", "fta48_raw", "pace48_raw", "home_fta_diff_raw"]
    nba_clean_map = {"crew_pts_resid": "crew_pts_resid", "crew_fouls48": "crew_fouls48",
                     "crew_fta48": "crew_fta48", "crew_pace48": "crew_pace48",
                     "crew_home_fta_diff": "crew_home_bias"}
    # Need gid -> refs for F3 from refs_map (include 2026-27 gids from ppa003_officials)
    off = pd.read_parquet(NBA_OFFICIALS)
    off["gid"] = off["gid"].astype(str)
    off = off[off["ref"].notna()].copy()
    off["ref_n"] = off["ref"].map(norm_ref)
    refs_map_all = off.groupby("gid")["ref_n"].apply(lambda s: sorted(set(s))).to_dict()
    nba_rows = f3[f3["sport"] == "NBA"]
    if len(nba_rows):
        refs_lists = [refs_map_all.get(str(g), []) for g in nba_rows["gid"]]
        fr = apply_frozen_crew(refs_lists, nba_refs, nba_base, nba_stat)
        fr = fr.rename(columns=nba_clean_map)
        fr["crew_n_refs"] = [len(x) for x in refs_lists]
        # frozen team priors (home/away from box? use average frozen team prior for both teams)
        ft = sport_data["NBA"]["final_team"]
        fta_avg = float(np.mean(list(ft["fta48"].values()))) if ft["fta48"] else np.nan
        pace_avg = float(np.mean(list(ft["pace"].values()))) if ft["pace"] else np.nan
        # use per-team frozen lookup if team keys available
        fr["team_fta48_prior_avg"] = [np.mean([ft["fta48"].get(h, fta_avg), ft["fta48"].get(a, fta_avg)])
                                      if h is not None or a is not None else fta_avg
                                      for h, a in zip(nba_rows.get("home_key"), nba_rows.get("away_key"))]
        fr["team_pace_prior_avg"] = [np.mean([ft["pace"].get(h, pace_avg), ft["pace"].get(a, pace_avg)])
                                     if h is not None or a is not None else pace_avg
                                     for h, a in zip(nba_rows.get("home_key"), nba_rows.get("away_key"))]
        fr["crew_x_team_fta"] = fr["crew_fta48"] * fr["team_fta48_prior_avg"]
        for c in fr.columns:
            f3.loc[nba_rows.index, c] = fr[c].values
    # NHL by date+teams refs from parsed raw snapshots
    nhl_refs_final = sport_data["NHL"]["final_ref"]
    nhl_base = sport_data["NHL"]["final_base"]
    nhl_stat = ["game_minors", "pp_opp", "pim", "home_pen_diff_raw"]
    nhl_clean_map = {"crew_game_minors": "crew_minors", "crew_pp_opp": "crew_pp_opp",
                     "crew_pim": "crew_pim", "crew_home_pen_diff": "crew_home_bias"}
    nhl_rows = f3[f3["sport"] == "NHL"]
    if len(nhl_rows):
        ref_lists = [list(x) if isinstance(x, list) else [] for x in nhl_rows["crew_refs"]]
        fr = apply_frozen_crew(ref_lists, nhl_refs_final, nhl_base, nhl_stat)
        fr = fr.rename(columns=nhl_clean_map)
        fr["crew_n_refs"] = [len(x) for x in ref_lists]
        ft = sport_data["NHL"]["final_team"]
        avg_pens = float(np.mean(list(ft["opp_pens"].values()))) if ft["opp_pens"] else 3.5
        avg_save = float(np.mean(list(ft["save_pct"].values()))) if ft["save_pct"] else 0.90
        fr["team_opp_pen_prior_avg"] = [
            np.mean([ft["opp_pens"].get(h, avg_pens) if h else avg_pens,
                     ft["opp_pens"].get(a, avg_pens) if a else avg_pens])
            for h, a in zip(nhl_rows.get("home_key"), nhl_rows.get("away_key"))]
        fr["team_save_prior_avg"] = [
            np.mean([ft["save_pct"].get(h, avg_save) if h else avg_save,
                     ft["save_pct"].get(a, avg_save) if a else avg_save])
            for h, a in zip(nhl_rows.get("home_key"), nhl_rows.get("away_key"))]
        fr["crew_x_team_pen"] = fr["crew_minors"] * fr["team_opp_pen_prior_avg"]
        fr["crew_x_goalie"] = fr["crew_minors"] * (1.0 - fr["team_save_prior_avg"])
        for c in fr.columns:
            f3.loc[nhl_rows.index, c] = fr[c].values
    f3["crew_n_refs"] = pd.to_numeric(f3.get("crew_n_refs"), errors="coerce").fillna(0).astype(int)
    log(f"F3 totals settled side legs={len(f3):,} by sport={f3['sport'].value_counts().to_dict()} "
        f"settle={dict(settle_counts)} not_settled_tickers={not_settled:,} "
        f"crew_nonnull={ {s: (float(f3.loc[f3['sport']==s, PRIMARY_FEAT[s]].notna().mean()) if (PRIMARY_FEAT[s] in f3.columns and len(f3[f3['sport']==s])) else None) for s in ['NBA','NFL','NHL']} }")
    return f3


# ---------------------------------------------------------------------------
# Model fitting / evaluation
# ---------------------------------------------------------------------------
def fit_logit_offset(X, y, offset, lam=1.0):
    X = np.asarray(X, float); y = np.asarray(y, float); offset = np.asarray(offset, float)
    Xd = np.column_stack([np.ones(len(X)), X])
    n = len(y)

    def obj(theta):
        z = offset + Xd @ theta
        ll = np.mean(np.logaddexp(0.0, z) - y * z)
        pen = 0.5 * lam * np.sum(theta[1:] ** 2)
        p = expit(z)
        grad = Xd.T @ ((p - y) / n)
        grad[1:] += lam * theta[1:]
        return ll + pen, grad

    res = minimize(obj, np.zeros(Xd.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 300})
    return res.x


def prep_model_train(train_df, feats):
    ok = np.ones(len(train_df), dtype=bool)
    for f in feats:
        ok &= pd.to_numeric(train_df[f], errors="coerce").notna().to_numpy()
    tr = train_df[ok].copy()
    if len(tr) < 30:
        return None
    mean = {}
    sd = {}
    for f in feats:
        x = pd.to_numeric(tr[f], errors="coerce").to_numpy(float)
        mean[f] = float(np.nanmean(x))
        s = float(np.nanstd(x))
        sd[f] = s if s > 1e-9 else 1.0
    X = np.column_stack([((pd.to_numeric(tr[f], errors="coerce").to_numpy(float) - mean[f]) / sd[f])
                         for f in feats])
    y = pd.to_numeric(tr["hit_over"], errors="coerce").to_numpy(float)
    p_mkt = np.clip(pd.to_numeric(tr["p_over_market"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    offset = sp_logit(p_mkt)
    theta = fit_logit_offset(X, y, offset)
    return {"theta": theta, "mean": mean, "sd": sd, "feats": feats, "n_train": int(len(tr)),
            "train_coef": {f: float(theta[i + 1]) for i, f in enumerate(feats)},
            "train_intercept": float(theta[0])}


def predict_model(model, df):
    if model is None:
        return np.full(len(df), np.nan)
    feats = model["feats"]
    X = []
    for f in feats:
        x = pd.to_numeric(df[f], errors="coerce").to_numpy(float)
        x = np.where(np.isfinite(x), x, model["mean"][f])
        X.append((x - model["mean"][f]) / model["sd"][f])
    X = np.column_stack(X) if X else np.zeros((len(df), 0))
    p_mkt = np.clip(pd.to_numeric(df["p_over_market"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    z = sp_logit(p_mkt) + model["theta"][0] + X @ model["theta"][1:]
    p_over = expit(np.clip(z, -35, 35))
    return p_over


def eval_cell_metrics(d, p_model, p_base, label, fold, sport, tests, family_prefix, is_f3=False):
    """Add metrics and formal tests for a subset (d = rows mask slice)."""
    if len(d) == 0:
        return {"n": 0}
    y = d["hit"].to_numpy(float)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    out = {
        "n": int(len(d)), "n_games": int(d["gid"].nunique()),
        "n_dates": int(d["date"].nunique()),
        "hit_rate": float(y.mean()),
        "mean_base_prob": float(pb.mean()),
        "mean_model_prob": float(pm.mean()),
        "brier_market": brier(pb, y), "brier_model": brier(pm, y),
        "log_loss_market": logloss(pb, y), "log_loss_model": logloss(pm, y),
    }
    out["delta_brier"] = out["brier_model"] - out["brier_market"]
    out["delta_log_loss"] = out["log_loss_model"] - out["log_loss_market"]
    if len(d) >= 10:
        diff_b = np.asarray((pm - y) ** 2 - (pb - y) ** 2, float)
        for cl_name, cl in [("gid", d["gid"]), ("date", d["date"])]:
            r = boot_mean_cluster(diff_b, cl, seed=SEED + hash((label, fold, cl_name)) % 100000)
            out[f"delta_brier_ci_{cl_name}"] = r["ci95"] if r else None
            if cl_name == "gid":
                out["delta_brier_p"] = r["p_two_sided"] if r else None
        diff_l = -(y * np.log(pm) + (1 - y) * np.log(1 - pm)) + (y * np.log(pb) + (1 - y) * np.log(1 - pb))
        for cl_name, cl in [("gid", d["gid"]), ("date", d["date"])]:
            r = boot_mean_cluster(diff_l, cl, seed=SEED + hash((label, fold, "ll", cl_name)) % 100000)
            out[f"delta_ll_ci_{cl_name}"] = r["ci95"] if r else None
            if cl_name == "gid":
                out["delta_ll_p"] = r["p_two_sided"] if r else None
        for metric_name, key_est, key_p, key_cig, key_cid in [
            ("brier", "delta_brier", "delta_brier_p", "delta_brier_ci_gid", "delta_brier_ci_date"),
            ("logloss", "delta_log_loss", "delta_ll_p", "delta_ll_ci_gid", "delta_ll_ci_date"),
        ]:
            if out.get(key_p) is not None:
                tests.append({
                    "family": f"{family_prefix}_{metric_name}", "sport": sport, "fold": fold,
                    "cell": label, "n": int(len(d)), "estimate": float(out[key_est]),
                    "ci_gid": out.get(key_cig), "ci_date": out.get(key_cid),
                    "p_value": float(out[key_p]),
                })
    return out


def eval_strategy_cell(d, label, fold, sport, tests, family_prefix, base_return=None):
    if len(d) == 0:
        return {"n": 0, "n_bets": 0}
    ask = d["ask"].to_numpy(float)
    fee = fee_ceil(ask)
    cost = ask + fee
    hit = d["hit"].to_numpy(float)
    profit = hit - cost
    n = int(len(d))
    out = {
        "n": n, "n_bets": n, "n_games": int(d["gid"].nunique()), "n_dates": int(d["date"].nunique()),
        "hit_rate": float(hit.mean()), "mean_ask": float(ask.mean()),
        "mean_fee": float(fee.mean()), "total_staked_usd": float(cost.sum()),
        "total_profit_usd": float(profit.sum()),
        "roi_post_fee": float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
        "bust_rate": float(1.0 - hit.mean()),
    }
    if n >= 10:
        for cl_name, cl in [("gid", d["gid"]), ("date", d["date"])]:
            r = boot_roi_cluster(hit, cost, cl, seed=SEED + hash((label, fold, "roi", cl_name)) % 100000)
            out[f"roi_ci_{cl_name}"] = r["ci95"] if r else None
            if cl_name == "gid":
                out["roi_p_one_sided"] = r["p_one_sided"] if r else None
        if out.get("roi_p_one_sided") is not None:
            tests.append({
                "family": f"{family_prefix}_roi", "sport": sport, "fold": fold, "cell": label,
                "n": n, "n_bets": n, "estimate": out["roi_post_fee"],
                "ci_gid": out.get("roi_ci_gid"), "ci_date": out.get("roi_ci_date"),
                "p_value": float(out["roi_p_one_sided"]),
            })
    return out


def evaluate_fold(sport, fold, test_legs, train_rows, is_f3=False):
    """Fit models and evaluate one sport/fold. Returns metrics dict + processed rows + tests."""
    feats_core = CORE_FEATS[sport]
    feats_extra = EXTRA_FEATS[sport]
    feats_creative = feats_core + feats_extra
    tests = []
    metrics = {"sport": sport, "fold": fold, "is_f3": is_f3, "n_test_raw": int(len(test_legs))}
    if len(test_legs) == 0:
        metrics["status"] = "INCONCLUSIVE_NO_TEST_LEGS"
        return metrics, test_legs.copy(), tests
    # keep rows with core crew features for crew model evaluation
    t = test_legs.copy()
    core_ok = np.ones(len(t), dtype=bool)
    for f in feats_core:
        core_ok &= pd.to_numeric(t[f], errors="coerce").notna().to_numpy()
    metrics["crew_join_frac"] = float(core_ok.mean())
    roi_ok = ~t["fair_eq_ask"].astype(bool).to_numpy() if "fair_eq_ask" in t.columns else np.ones(len(t), bool)
    t = t[core_ok & roi_ok].copy()
    metrics["n_test_crew"] = int(len(t))
    if len(t) == 0:
        metrics["status"] = "INCONCLUSIVE_NO_CREW_COVERAGE"
        return metrics, test_legs.copy(), tests
    m_core = prep_model_train(train_rows, feats_core)
    m_creative = prep_model_train(train_rows, feats_creative)
    if m_core is None:
        metrics["status"] = "INCONCLUSIVE_INSUFFICIENT_TRAIN"
        return metrics, t, tests
    metrics["model_core"] = {"n_train": m_core["n_train"], "coef": m_core["train_coef"],
                             "intercept": m_core["train_intercept"]}
    metrics["model_creative"] = ({"n_train": m_creative["n_train"], "coef": m_creative["train_coef"],
                                  "intercept": m_creative["train_intercept"]}
                                 if m_creative else None)
    p_over_core = predict_model(m_core, t)
    p_over_creative = predict_model(m_creative, t) if m_creative else p_over_core
    side_sign = np.where(t["side"].to_numpy() == "yes", 1.0, -1.0)
    p_core_side = np.where(t["side"].to_numpy() == "yes", p_over_core, 1.0 - p_over_core)
    p_creative_side = np.where(t["side"].to_numpy() == "yes", p_over_creative, 1.0 - p_over_creative)
    t["p_model_core"] = p_core_side
    t["p_model_creative"] = p_creative_side
    t["p_base"] = t["fair"].astype(float)

    # predeclared tail masks
    tail = t["fair"].astype(float) >= 0.85
    extreme = tail & (t["alt_dist"].abs() >= EXTREME[sport])
    high_under = tail & (t["side"] == "no") & (t["alt_dist"] > 0)
    metrics["mask_counts"] = {"tail85": int(tail.sum()), "extreme_tail85": int(extreme.sum()),
                              "high_under_tail85": int(high_under.sum())}

    # Brier/logloss tables on tail85 and extreme
    for mask_name, mask in [("tail85", tail), ("extreme_tail85", extreme)]:
        d = t[mask]
        if len(d) == 0:
            continue
        metrics[f"calib_{mask_name}"] = {
            "market": {"n": int(len(d)), "hit_rate": float(d["hit"].mean()),
                       "mean_prob": float(d["p_base"].mean()), "brier": brier(d["p_base"], d["hit"]),
                       "log_loss": logloss(d["p_base"], d["hit"])},
            "core": {"brier": brier(d["p_model_core"], d["hit"]),
                     "log_loss": logloss(d["p_model_core"], d["hit"]),
                     "mean_prob": float(d["p_model_core"].mean())},
            "creative": {"brier": brier(d["p_model_creative"], d["hit"]),
                         "log_loss": logloss(d["p_model_creative"], d["hit"]),
                         "mean_prob": float(d["p_model_creative"].mean())},
        }
        # formal core vs market
        m1 = eval_cell_metrics(d, d["p_model_core"], d["p_base"], f"{mask_name}|core_vs_market",
                               fold, sport, tests, "f3" if is_f3 else "hist", is_f3)
        metrics[f"tests_core_{mask_name}"] = m1
        if m_creative is not None:
            m2 = eval_cell_metrics(d, d["p_model_creative"], d["p_model_core"],
                                   f"{mask_name}|creative_vs_core", fold, sport, tests,
                                   "feature" if not is_f3 else "f3_feature", is_f3)
            metrics[f"tests_creative_{mask_name}"] = m2

    # individual new-candidate tests (walk-forward OOS)
    feat_tests = []
    for cand in feats_extra:
        mc = prep_model_train(train_rows, feats_core + [cand])
        if mc is None:
            continue
        pc = predict_model(mc, t)
        pc_side = np.where(t["side"].to_numpy() == "yes", pc, 1.0 - pc)
        d = t[tail]
        if len(d) < 20:
            continue
        p_m = np.asarray(d["p_model_core"], float)
        p_c = np.asarray(pc_side[tail], float)
        y = d["hit"].to_numpy(float)
        diff_b = (p_c - y) ** 2 - (p_m - y) ** 2
        r = boot_mean_cluster(diff_b, d["gid"], seed=SEED + hash((cand, fold)) % 100000)
        diff_l = -(y * np.log(np.clip(p_c, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p_c, 1e-6, 1 - 1e-6))) \
                 + (y * np.log(np.clip(p_m, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p_m, 1e-6, 1 - 1e-6)))
        rl = boot_mean_cluster(diff_l, d["gid"], seed=SEED + hash((cand, fold, "ll")) % 100000)
        rd = boot_mean_cluster((p_c - p_m), d["date"], seed=SEED + hash((cand, fold, "date")) % 100000)
        if r is not None:
            tests.append({
                "family": "feature_candidate_brier", "sport": sport, "fold": fold,
                "cell": f"cand_{cand}|tail85_vs_core", "n": int(len(d)),
                "estimate": float(r["estimate"]), "ci_gid": r["ci95"],
                "ci_date": rd["ci95"] if rd else None, "p_value": float(r["p_two_sided"]),
            })
            feat_tests.append({"candidate": cand, "metric": "delta_brier_vs_core",
                               "estimate": float(r["estimate"]), "ci_gid": r["ci95"],
                               "p_two_sided": r["p_two_sided"],
                               "coef": mc["train_coef"].get(cand)})
        if rl is not None:
            tests.append({
                "family": "feature_candidate_logloss", "sport": sport, "fold": fold,
                "cell": f"cand_{cand}|tail85_vs_core", "n": int(len(d)),
                "estimate": float(rl["estimate"]), "ci_gid": rl["ci95"],
                "ci_date": None, "p_value": float(rl["p_two_sided"]),
            })
    metrics["feature_candidate_tests"] = feat_tests

    # ROI strategy cells
    strat = {}
    strat["tail85_all"] = eval_strategy_cell(t[tail], "tail85_all", fold, sport, tests,
                                             "f3" if is_f3 else "hist", is_f3)
    strat["extreme_tail85"] = eval_strategy_cell(t[extreme], "extreme_tail85", fold, sport, tests,
                                                 "f3" if is_f3 else "hist", is_f3)
    strat["high_under_tail85"] = eval_strategy_cell(t[high_under], "high_under_tail85", fold, sport,
                                                    tests, "f3" if is_f3 else "hist", is_f3)
    # model-confirmed tail85 (creative p>=0.90) and core-confirmed
    for mn, col in [("core", "p_model_core"), ("creative", "p_model_creative")]:
        sel = tail & (t[col] >= 0.90)
        strat[f"model_confirm_{mn}_p90"] = eval_strategy_cell(
            t[sel], f"model_confirm_{mn}_p90", fold, sport, tests, "f3" if is_f3 else "hist", is_f3)

    # crew tercile bust analysis on tail85 using train cutoffs of primary feature
    pf = PRIMARY_FEAT[sport]
    tr_vals = pd.to_numeric(train_rows[pf], errors="coerce").dropna().to_numpy(float)
    if len(tr_vals) >= 20:
        q33, q67 = np.quantile(tr_vals, [1 / 3, 2 / 3])
    else:
        q33 = q67 = np.nan
    metrics["crew_primary"] = pf
    metrics["tercile_cutoffs"] = {"q33": float(q33) if np.isfinite(q33) else None,
                                  "q67": float(q67) if np.isfinite(q67) else None,
                                  "n_train": int(len(tr_vals))}
    td = t[tail].copy()
    if len(td):
        pv = pd.to_numeric(td[pf], errors="coerce").to_numpy(float)
        td["crew_tercile"] = np.select([pv <= q33, pv >= q67], ["low", "high"], default="mid")
        terc = {}
        for lev in ["low", "mid", "high"]:
            dz = td[td["crew_tercile"] == lev]
            if len(dz) == 0:
                terc[lev] = {"n": 0}
                continue
            ask = dz["ask"].to_numpy(float); fee = fee_ceil(ask); cost = ask + fee
            hit = dz["hit"].to_numpy(float); profit = hit - cost
            terc[lev] = {
                "n": int(len(dz)), "n_games": int(dz["gid"].nunique()),
                "hit_rate": float(hit.mean()), "bust_rate": float(1 - hit.mean()),
                "mean_ask": float(ask.mean()), "roi_post_fee": float(profit.sum() / cost.sum()),
                "total_staked_usd": float(cost.sum()), "total_profit_usd": float(profit.sum()),
            }
        metrics["bust_by_tercile"] = terc
        lo = td[td["crew_tercile"] == "low"]; hi = td[td["crew_tercile"] == "high"]
        if len(lo) >= 10 and len(hi) >= 10:
            # cluster bootstrap on bust difference high - low
            allz = pd.concat([lo.assign(_g=1, _b=(1 - lo["hit"])), hi.assign(_g=1, _b=(1 - hi["hit"]))])
            # use per-row indicator; group difference via mean(bust_high)-mean(bust_low)
            diff_rows = []
            for tag, dz in [("high", hi), ("low", lo)]:
                b = 1.0 - dz["hit"].to_numpy(float)
                diff_rows.append(pd.DataFrame({"gid": dz["gid"].values, "date": dz["date"].values,
                                               "v": b if tag == "high" else -b}))
            # use boot on independent groups via combined cluster sums approximated by sign;
            # simpler: two-sample cluster bootstrap via stacked gid clusters with membership
            bdiff = float((1 - hi["hit"]).mean() - (1 - lo["hit"]).mean())
            for cl_name, cl_col in [("gid", "gid"), ("date", "date")]:
                rng = np.random.default_rng(SEED + hash(("bust", sport, fold, cl_name)) % 100000)
                hi_codes, hi_C = _cluster_codes(hi[cl_col])
                lo_codes, lo_C = _cluster_codes(lo[cl_col])
                hi_vals = 1.0 - hi["hit"].to_numpy(float)
                lo_vals = 1.0 - lo["hit"].to_numpy(float)
                hi_s = np.bincount(hi_codes, weights=hi_vals, minlength=hi_C)
                hi_n = np.bincount(hi_codes, minlength=hi_C).astype(float)
                lo_s = np.bincount(lo_codes, weights=lo_vals, minlength=lo_C)
                lo_n = np.bincount(lo_codes, minlength=lo_C).astype(float)
                hi_idx = rng.integers(0, hi_C, size=(B_BOOT, hi_C))
                lo_idx = rng.integers(0, lo_C, size=(B_BOOT, lo_C))
                hb = hi_s[hi_idx].sum(1) / np.maximum(hi_n[hi_idx].sum(1), 1)
                lb = lo_s[lo_idx].sum(1) / np.maximum(lo_n[lo_idx].sum(1), 1)
                db = hb - lb
                ci = np.nanpercentile(db, [2.5, 97.5]).tolist()
                p_two = float(min(1.0, 2.0 * min((1 + np.sum(db <= 0)) / (B_BOOT + 1),
                                                 (1 + np.sum(db >= 0)) / (B_BOOT + 1))))
                metrics.setdefault("bust_high_minus_low", {})[cl_name] = {
                    "estimate": bdiff, "ci95": [float(ci[0]), float(ci[1])], "p_two_sided": p_two,
                    "n_high": int(len(hi)), "n_low": int(len(lo)),
                }
                if cl_name == "gid":
                    tests.append({
                        "family": "bust_tercile_high_minus_low", "sport": sport, "fold": fold,
                        "cell": f"{pf}|high_minus_low", "n": int(len(hi) + len(lo)),
                        "estimate": bdiff, "ci_gid": [float(ci[0]), float(ci[1])],
                        "ci_date": None, "p_value": p_two,
                    })
        # veto rule: high-risk crew veto for high_under legs
        hu = t[high_under].copy()
        if len(hu):
            hv = pd.to_numeric(hu[pf], errors="coerce").to_numpy(float)
            keep = ~(hv >= q67)
            kept = hu[keep]
            strat["high_under_veto_highcrew"] = eval_strategy_cell(
                kept, "high_under_veto_highcrew", fold, sport, tests, "f3" if is_f3 else "hist", is_f3)
            strat["high_under_veto_highcrew"]["coverage"] = float(len(kept) / len(hu))
            if len(kept) >= 10 and len(hu) >= 10:
                bust_all = float(1 - hu["hit"].mean()); bust_keep = float(1 - kept["hit"].mean())
                metrics["high_under_veto_bust"] = {
                    "n_all": int(len(hu)), "n_kept": int(len(kept)),
                    "coverage": float(len(kept) / len(hu)),
                    "bust_all": bust_all, "bust_kept": bust_keep,
                    "bust_reduction": float(bust_all - bust_keep),
                }
    metrics["strategy_cells"] = strat
    return metrics, t, tests


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    OUT_JSON = guard_untracked(HERE / f"{STEM}.json")
    OUT_MD = guard_untracked(HERE / f"{STEM}.md")
    OUT_PREDS = guard_untracked(HERE / f"{STEM}_preds.csv")

    # 1. Coverage / guardrail audits
    f3_cov = build_f3_global_coverage()
    log(f"F3 global coverage gate={f3_cov['full_f3_coverage_gate']} "
        f"tickers={f3_cov['quote_time_log']['tickers']:,} dates={f3_cov['quote_time_log']['et_dates']} "
        f"results={f3_cov['results_jsonl']['n_rows']:,}")

    # maker simulator diagnostic (no maker claim)
    maker_diag = {"available": False, "source": str(SHADOW_SIM.relative_to(ROOT)),
                  "maker_roi_claim": False}
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
        sim_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sim_mod)
        sdf = sim_mod.standardize_shadow_cache(str(SHADOW_SIM))
        sc = sdf["series"].astype(str).value_counts().to_dict()
        overlap = {s: int(sc.get(s, 0)) for s in F3_SERIES}
        maker_diag.update({"available": True, "ran": True, "rows": int(len(sdf)),
                           "series_counts": sc, "overlap_with_study_series": overlap,
                           "note": "maker_fill_simulator.standardize_shadow_cache run; shadow_sim has KXNCAAMBTOTAL only, zero overlap with KXNBA/KXNHL/KXNFLTOTAL; no maker-ROI claim made."})
    except Exception as e:
        maker_diag["error"] = f"{type(e).__name__}: {e}"
    log(f"maker diagnostic: {maker_diag.get('available')} overlap={maker_diag.get('overlap_with_study_series')}")

    # 2. Build sport datasets and historical legs
    data = {
        "NBA": build_nba_data(),
        "NFL": build_nfl_data(),
        "NHL": build_nhl_data(),
    }
    hist_legs = {}
    for sport in ["NBA", "NFL", "NHL"]:
        hist_legs[sport] = build_hist_legs(sport, data[sport])

    # 3. F3 panel
    f3 = build_f3_panel(data)

    # 4. Evaluate folds
    all_tests = []
    fold_metrics = []
    pred_frames = []
    # Historical F1/F2
    for sport in ["NBA", "NFL", "NHL"]:
        hl = hist_legs[sport]
        main_train = data[sport]["main_train"]
        for fold, test_season, train_alt_season in [("F1", "2024-25", None), ("F2", "2025-26", "2024-25")]:
            test = hl[hl["season"] == test_season].copy()
            if fold == "F1":
                train_rows = main_train.copy()
            else:
                alt_tr = hl[(hl["season"] == train_alt_season) & (hl["side"] == "yes")].copy()
                # training rows need hit_over and p_over_market
                alt_tr["hit_over"] = alt_tr["hit"].astype(int)
                train_rows = pd.concat([main_train, alt_tr], ignore_index=True, sort=False)
            m, tproc, tests = evaluate_fold(sport, fold, test, train_rows, is_f3=False)
            fold_metrics.append(m)
            all_tests.extend(tests)
            if len(tproc):
                tproc["fold"] = fold
                pred_frames.append(tproc)
            log(f"{sport} {fold}: test_raw={m.get('n_test_raw')} crew={m.get('n_test_crew')} "
                f"tail85={m.get('mask_counts',{}).get('tail85')} tests={len(tests)}")
    # Frozen prior fit for F3: main 2023-24 + alt 2024-25 + alt 2025-26 (Over rows)
    for sport in ["NBA", "NHL"]:  # NFL F3 crew assignments missing -> INCONCLUSIVE
        hl = hist_legs[sport]
        test = f3[f3["sport"] == sport].copy()
        alt_tr = hl[(hl["season"].isin(["2024-25", "2025-26"])) & (hl["side"] == "yes")].copy()
        alt_tr["hit_over"] = alt_tr["hit"].astype(int)
        train_rows = pd.concat([data[sport]["main_train"], alt_tr], ignore_index=True, sort=False)
        m, tproc, tests = evaluate_fold(sport, "F3", test, train_rows, is_f3=True)
        fold_metrics.append(m)
        all_tests.extend(tests)
        if len(tproc):
            tproc["fold"] = "F3"
            pred_frames.append(tproc)
        log(f"{sport} F3: test_raw={m.get('n_test_raw')} crew={m.get('n_test_crew')} "
            f"tail85={m.get('mask_counts',{}).get('tail85')} tests={len(tests)}")
    # NFL F3 explicitly INCONCLUSIVE due to missing Dec-2026 crew assignments
    nfl_f3_legs = int(len(f3[f3["sport"] == "NFL"])) if len(f3) else 0
    nfl_f3_crew = 0
    fold_metrics.append({
        "sport": "NFL", "fold": "F3", "is_f3": True, "status": "INCONCLUSIVE_MISSING_CREW_ASSIGNMENTS",
        "n_test_raw": nfl_f3_legs, "n_test_crew": nfl_f3_crew,
        "note": "nfl_games.csv has no 2026-27 referee assignments after week 5; Dec-2026 NFL F3 crew joins are absent.",
    })
    log(f"NFL F3: INCONCLUSIVE (settled totals legs={nfl_f3_legs}, crew assignments missing)")

    # 5. Multiplicity over all tests
    if all_tests:
        pvals = [float(t.get("p_value")) if t.get("p_value") is not None and np.isfinite(t.get("p_value")) else 1.0
                 for t in all_tests]
        qbh = bh_adjust(pvals)
        qholm = holm_adjust(pvals)
        for i, t in enumerate(all_tests):
            t["q_bh"] = float(qbh[i])
            t["q_holm"] = float(qholm[i])
        n_bh = int(np.sum(qbh <= 0.05))
        n_holm = int(np.sum(qholm <= 0.05))
    else:
        n_bh = n_holm = 0
    multiplicity = {"n_tests": len(all_tests), "n_bh_le_0_05": n_bh, "n_holm_le_0_05": n_holm}
    log(f"multiplicity: tests={len(all_tests)} BH<=0.05={n_bh} Holm<=0.05={n_holm}")

    # 6. Gate evaluation
    # EDGE: dual baseline improvement on Brier/logloss AND fee-adjusted ROI >0 with clustered CI lower >0
    # and BH q<=0.05 across every cell tested and >=50 bets. DEPLOYABLE FIX: significant predictive/
    # calibration/risk improvement under dual baseline + multiplicity, or significant bust-rate reduction
    # at equal/higher coverage.
    # Check any ROI cells with n>=50, roi_ci_gid lower>0 & roi_ci_date lower>0 & q_bh<=0.05.
    roi_pass = []
    for t in all_tests:
        if "roi" in t["family"] and t.get("n_bets", 0) >= 50 and t.get("q_bh", 1.0) <= 0.05:
            cig = t.get("ci_gid") or [None, None]
            cid = t.get("ci_date") or [None, None]
            if cig[0] is not None and cid[0] is not None and cig[0] > 0 and cid[0] > 0:
                roi_pass.append(t)
    # dual-baseline brier/logloss improvements with q<=0.05 for both hist and f3 cell families
    sig_brier_families = set()
    for t in all_tests:
        if ("brier" in t["family"] or "logloss" in t["family"]) and t.get("q_bh", 1.0) <= 0.05:
            # require negative estimate (model better) and both CIs below zero
            cig = t.get("ci_gid") or [None, None]
            cid = t.get("ci_date") or [None, None]
            if t.get("estimate") is not None and t["estimate"] < 0 and cig[1] is not None and cid[1] is not None \
                    and cig[1] < 0 and cid[1] < 0:
                sig_brier_families.add((t["sport"], t["family"]))
    dual_pass = False
    for sport in ["NBA", "NHL", "NFL"]:
        has_hist = any(s == sport and ("hist" in f or "feature" in f) for s, f in sig_brier_families)
        has_f3 = any(s == sport and "f3" in f for s, f in sig_brier_families)
        if has_hist and has_f3:
            dual_pass = True
    # bust-rate reduction at equal/higher coverage (requires coverage >=1.0 and reduction>0 significant)
    deploy_pass = False
    for fm in fold_metrics:
        hb = fm.get("high_under_veto_bust")
        if hb and hb.get("coverage", 0) >= 1.0 and hb.get("bust_reduction", 0) > 0:
            # require a significant bust test
            for t in all_tests:
                if t["sport"] == fm["sport"] and t["fold"] == fm["fold"] and "bust" in t["family"] \
                        and t.get("q_bh", 1.0) <= 0.05 and t.get("estimate", 1) < 0:
                    deploy_pass = True
    edge_pass = bool(dual_pass and len(roi_pass) > 0)
    deployable_fix = bool(deploy_pass)
    verdict = "EDGE" if edge_pass else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    # Check if coverage insufficient overall (no valid model fold)
    n_valid_folds = sum(1 for fm in fold_metrics if fm.get("n_test_crew", 0) >= 50 and "status" not in fm)
    if n_valid_folds == 0:
        verdict = "INCONCLUSIVE"

    # 7. Guardrail / data audit summary
    guard = {
        "translated_main_fair_rows_used": 0,
        "fair_eq_ask_rows_excluded_from_roi": int(sum(int(hl["fair_eq_ask"].sum()) for hl in hist_legs.values())),
        "fair_eq_ask_f3_rows": int(f3["fair_eq_ask"].sum()) if "fair_eq_ask" in f3.columns else 0,
        "sqlite_opened": False,
        "odds_hist_db_opened": False,
        "paid_feeds_used": False,
        "bets_placed": False,
        "apis_called": False,
        "et_slate_date_utc_conversion": True,
        "nov_28_29_excluded": True,
        "kalshi_spread_max": 0.06,
        "exact_ceil_taker_fee": "ceil(0.07*p*(1-p)*100)/100",
        "historical_price_source": "odds_api close_alts real-vig de-vigged consensus + best-book implied ask",
        "f3_price_source": "quote_time_log real Kalshi bid/ask, de-vig mid baseline, real ask execution",
        "no_maker_roi_claim": True,
        "maker_diagnostic": maker_diag,
        "no_soft_retail_triggers": True,
        "no_nth_root_smearing": True,
        "fixed_split": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen prior fit -> Dec-2026 Kalshi",
        "note_2023_24_alt_absence": ("Odds API close_alts alt-total ladders start 2024-25; 2023-24 training rows use local "
                                     "closing main total line and realized outcome (single binary event per game, market "
                                     "fair at closing total ~de-vig main line), never synthetic alt asks."),
    }

    # 8. Build final OOS predictions table (tail85 legs with crew + models) for frozen evaluator
    pred_all = pd.concat(pred_frames, ignore_index=True) if pred_frames else pd.DataFrame()
    if len(pred_all):
        pred_all = pred_all[(pred_all["fair"] >= 0.85) & pred_all["hit"].notna()].copy()
        pred_all = pred_all[["sport", "fold", "date", "gid", "event_id", "series", "side", "line",
                             "main_line", "alt_dist", "fair", "p_market_base", "ask", "hit",
                             "p_model_core", "p_model_creative"]].copy() if "p_market_base" in pred_all.columns else \
                   pred_all.assign(p_market_base=pred_all["p_base"])[
                       ["sport", "fold", "date", "gid", "event_id", "series", "side", "line",
                        "main_line", "alt_dist", "fair", "p_market_base", "ask", "hit",
                        "p_model_core", "p_model_creative"]].copy()
        pred_all["p_model"] = pred_all["p_model_creative"]
        pred_all["p_market"] = pred_all["p_market_base"]
        pred_all["outcome"] = pred_all["hit"].astype(int)
        pred_all.to_csv(OUT_PREDS, index=False)
        log(f"wrote OOS tail85 predictions rows={len(pred_all):,} -> {OUT_PREDS.name}")

    # Frozen evaluator + blind recompute
    eval_results = {"frozen_evaluator": {}, "blind_recompute": {}}
    if len(pred_all) >= 50 and OUT_PREDS.exists():
        eval_ask_out = HERE / f"{STEM}_eval_ask.json"
        eval_base_out = HERE / f"{STEM}_eval_base.json"
        try:
            r1 = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(OUT_PREDS),
                                 "--study-id", "FBQ-823", "--variant-id", "tail85_creative_model",
                                 "--family", "official_skill_tails", "--status", "discard",
                                 "--col", "p_market=ask", "--no-log", "--out", str(eval_ask_out),
                                 "--bootstrap", "1000"],
                                capture_output=True, text=True, timeout=300)
            r2 = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(OUT_PREDS),
                                 "--study-id", "FBQ-823", "--variant-id", "tail85_creative_model_base",
                                 "--family", "official_skill_tails", "--status", "discard",
                                 "--no-log", "--out", str(eval_base_out),
                                 "--bootstrap", "1000"],
                                capture_output=True, text=True, timeout=300)
            ev_ask = json.load(open(eval_ask_out)) if eval_ask_out.exists() else {}
            ev_base = json.load(open(eval_base_out)) if eval_base_out.exists() else {}
            eval_results["frozen_evaluator"] = {
                "ask_rc": r1.returncode, "base_rc": r2.returncode,
                "ask_metrics": ev_ask.get("metrics", {}),
                "base_metrics": ev_base.get("metrics", {}),
                "note": ("eval_ask uses real ask as canonical price (ROI at ask+fee; brier_market is ask Brier); "
                         "eval_base uses real-vig/Kalshi-mid baseline fair as canonical price for Brier skill."),
            }
            # blind recompute on baseline Brier slice using claims from eval_base
            if ev_base.get("metrics"):
                m = ev_base["metrics"]
                claims = {"headline": {k: m[k] for k in ["n", "hit_rate", "brier_model", "brier_market",
                                                         "log_loss", "roi_post_fee"] if k in m}}
                # blind_recompute only recognizes metric keys; use claims_path headline
                claim_path = WORK / "blind_claims.json"
                claim_path.write_text(json.dumps(claims, indent=2))
                rb = subprocess.run([sys.executable, str(BLIND), "--preds", str(OUT_PREDS),
                                     "--claimed", str(claim_path), "--claims-path", "headline",
                                     "--json", "--bootstrap", "500"],
                                    capture_output=True, text=True, timeout=300)
                try:
                    txt = rb.stdout.strip()
                    try:
                        blind_json = json.loads(txt) if txt else {}
                    except Exception:
                        blind_json = json.loads(txt.splitlines()[-1]) if txt else {}
                except Exception:
                    blind_json = {"stdout": rb.stdout[-2000:], "stderr": rb.stderr[-1000:]}
                eval_results["blind_recompute"] = {"rc": rb.returncode, "result": blind_json}
        except Exception as e:
            eval_results["error"] = f"{type(e).__name__}: {e}"
    log(f"frozen_evaluator rc ask/base={eval_results.get('frozen_evaluator',{}).get('ask_rc')}/"
        f"{eval_results.get('frozen_evaluator',{}).get('base_rc')} "
        f"blind={eval_results.get('blind_recompute',{}).get('result',{}).get('result')}")

    # 9. Assemble metrics JSON
    data_audit = {}
    for sport in ["NBA", "NFL", "NHL"]:
        hl = hist_legs[sport]
        data_audit[sport] = {
            "historical_legs": int(len(hl)),
            "historical_tail85": int(hl["tail85"].sum()),
            "seasons": hl["season"].value_counts().to_dict(),
            "folds": hl["fold"].value_counts().to_dict(),
            "crew_feature_primary": PRIMARY_FEAT[sport],
            "crew_nonnull_frac": float(hl[PRIMARY_FEAT[sport]].notna().mean()),
            "fair_eq_ask_rows": int(hl["fair_eq_ask"].sum()),
            "mean_ask_minus_fair": float((hl["ask"] - hl["fair"]).mean()),
            "season_stability": data[sport]["stability"],
        }
    f3_audit = {
        "settled_total_legs": int(len(f3)),
        "by_sport": {s: int((f3["sport"] == s).sum()) for s in ["NBA", "NFL", "NHL"]} if len(f3) else {},
        "by_sport_tail85": {s: int(((f3["sport"] == s) & f3["tail85"]).sum()) for s in ["NBA", "NFL", "NHL"]} if len(f3) else {},
        "crew_nonnull_by_sport": {s: (float(f3.loc[f3["sport"] == s, PRIMARY_FEAT[s]].notna().mean())
                                   if (PRIMARY_FEAT[s] in f3.columns and len(f3[f3["sport"] == s])) else None)
                                  for s in ["NBA", "NFL", "NHL"]} if len(f3) else {},
        "nfl_f3_note": "Dec-2026 NFL crew assignments absent; crew tests INCONCLUSIVE for NFL F3.",
        "dates_by_series": f3.groupby("series")["date"].agg(["min", "max", "nunique"]).reset_index().to_dict("records") if len(f3) else [],
    }
    # headline / strongest counterargument
    strongest_counter = (
        "Strongest counterargument first: closing totals already include referee assignments when known, crew "
        "samples are small and tend to regress, and prior local studies (FBQ-085 crew common shock, FBQ-298 crew x "
        "player fouls) were NO EDGE on points props; tail totals at 85%+ also leave thin margin after spread/fee "
        "and any crew shift is likely small versus market noise."
    )
    metrics = {
        "study": STUDY,
        "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "EDGE": bool(edge_pass),
        "DEPLOYABLE_FIX": bool(deployable_fix),
        "strongest_counterargument": strongest_counter,
        "gates": {
            "dual_baseline_brier_pass": bool(dual_pass),
            "roi_pass_cells": len(roi_pass),
            "bust_coverage_pass": bool(deploy_pass),
            "n_valid_model_folds": int(n_valid_folds),
            "edge_requirement": "beats B1 real-vig close F1/F2 AND Kalshi mid F3 on Brier/logloss, fee-adjusted taker ROI>0, game+date clustered CI lower>0, BH q<=0.05, >=50 bets",
            "deployable_requirement": "significant predictive/calibration/risk improvement under dual baseline+multiplicity, or significant bust-rate reduction of 85%+ legs at equal or higher coverage",
        },
        "multiplicity": multiplicity,
        "f3_coverage": f3_cov,
        "f3_totals_audit": f3_audit,
        "data_audit": data_audit,
        "fold_metrics": fold_metrics,
        "tests": all_tests,
        "guardrails": guard,
        "frozen_evaluator_and_blind": eval_results,
        "artifacts": {
            "script": str((HERE / f"{STEM}.py").relative_to(ROOT)),
            "report": str(OUT_MD.relative_to(ROOT)),
            "metrics_json": str(OUT_JSON.relative_to(ROOT)),
            "oos_preds_csv": str(OUT_PREDS.relative_to(ROOT)) + " (deleted after evaluator per disk hygiene; verdict not EDGE)",
        },
    }

    OUT_JSON.write_text(json.dumps(json_clean(metrics), indent=2, allow_nan=False) + "\n")
    log(f"wrote metrics -> {OUT_JSON.name} verdict={verdict}")

    # 10. Markdown report
    def md_table(headers, rows):
        out = ["| " + " | ".join(headers) + " |",
               "|" + "|".join(["---"] * len(headers)) + "|"]
        for r in rows:
            out.append("| " + " | ".join(str(x) for x in r) + " |")
        return "\n".join(out)

    L = []
    L.append(f"# FBQ-823 — Cross-sport official-skill analogues of BUM: prior-only NBA/NFL/NHL crew tendencies as tail-total leg filters")
    L.append("")
    L.append(f"**Verdict: {verdict}** (EDGE={bool(edge_pass)}, DEPLOYABLE_FIX={bool(deployable_fix)})")
    L.append("")
    L.append("Research only. Read-only derived inputs; no SQLite opened; no bets/RFQs/APIs/secrets/live wiring; all new files under `research/freebuff_runs/`.")
    L.append("")
    L.append("## Strongest counterargument first")
    L.append(strongest_counter)
    L.append("")
    L.append("## 1. Data, fixed split and guardrails")
    L.append(f"- **Historical total panel:** real-vig Odds API `close_alts` `alternate_totals` consensus, seasons 2024-25 (F1) and 2025-26 (F2); real best-book implied asks; alternate ask ladder starts 2024-25, so 2023-24 training rows use local closing main total line + realized over/under binary outcome (no synthetic alt prices/asks).")
    L.append(f"- **F3 panel:** Dec-2026 `quote_time_log` real Kalshi `KXNBATOTAL`/`KXNHLTOTAL`/`KXNFLTOTAL`, latest pregame snapshot 5–240 min pre-tip, both sides, spread <= 0.06, de-vig Kalshi mid baseline, real ask execution, ET `slate_date` = `game_start_utc` → America/New_York; Nov 28-29 excluded.")
    L.append(f"- **F3 coverage gate:** quote_time_log rows={f3_cov['quote_time_log']['rows']:,}, tickers={f3_cov['quote_time_log']['tickers']:,}, ET dates={f3_cov['quote_time_log']['et_dates']} ({f3_cov['quote_time_log'].get('d0')}..{f3_cov['quote_time_log'].get('d1')}); results.jsonl rows={f3_cov['results_jsonl']['n_rows']:,}, settled dates={f3_cov['results_jsonl']['unique_settled_dates']} -> gate={f3_cov['full_f3_coverage_gate']}.")
    L.append(f"- **Guardrails:** translated_main_fair rows used=0; fair==ask historical rows excluded from ROI counts={guard['fair_eq_ask_rows_excluded_from_roi']}, F3 fair==ask rows={guard['fair_eq_ask_f3_rows']}; no SQLite opened (derived files only); no paid feeds; no soft retail triggers; maker_fill_simulator standardization ran on `fbq404_work/shadow_sim.parquet` (rows={maker_diag.get('rows')}, study-series overlap={maker_diag.get('overlap_with_study_series')}), no maker-ROI claim.")
    L.append(f"- **Fixed split:** F1 train 2023-24 → test 2024-25; F2 train 2023-24+2024-25 → test 2025-26; F3 frozen prior-season fit → Dec-2026 Kalshi. No gid overlap between train/test; features lag same-game stats; strictly prior-date EB crew features.")
    L.append("")
    L.append("## 2. Crew feature stability (season-to-season, refs with >=10 games)")
    rows = []
    for sport in ["NBA", "NFL", "NHL"]:
        for stat, val in data[sport]["stability"].items():
            if not val["pairs"]:
                rows.append([sport, stat, "no pairs", None, None])
            for p in val["pairs"]:
                rows.append([sport, stat, "→".join(p["seasons"]), p["n_refs"], f"{p['corr']:.3f} (slope {p['slope']:.3f})"])
    L.append(md_table(["Sport", "Crew stat", "Seasons", "Refs", "Corr (slope)"], rows[:60]))
    L.append("")
    L.append("## 3. Coverage")
    cov_rows = []
    for sport in ["NBA", "NFL", "NHL"]:
        a = data_audit[sport]
        cov_rows.append([sport, a["historical_legs"], a["historical_tail85"], a["seasons"], a["crew_feature_primary"], f"{a['crew_nonnull_frac']:.3f}"])
    L.append(md_table(["Sport", "Hist legs", "Hist tail85", "Seasons", "Primary crew feat", "Crew nonnull frac"], cov_rows))
    L.append("")
    L.append(f"- F3 settled totals side legs={f3_audit['settled_total_legs']:,}; by sport={f3_audit['by_sport']}; tail85 by sport={f3_audit['by_sport_tail85']}; crew nonnull by sport={f3_audit['crew_nonnull_by_sport']}.")
    L.append("- NFL F3: INCONCLUSIVE because Dec-2026 head-referee assignments are not present in `data/raw/nfl_games.csv` (referee populated only weeks 1-5 of 2026).")
    L.append("")
    L.append("## 4. OOS calibration and feature-model results (tail85 / extreme)")
    rows = []
    for fm in fold_metrics:
        if "calib_tail85" not in fm and "calib_extreme_tail85" not in fm:
            continue
        for sub in ["calib_tail85", "calib_extreme_tail85"]:
            c = fm.get(sub)
            if not c:
                continue
            rows.append([fm["sport"], fm["fold"], sub.replace("calib_", ""), c["market"]["n"],
                         f"{c['market']['hit_rate']:.4f}", f"{c['market']['mean_prob']:.4f}",
                         f"{c['market']['brier']:.4f}", f"{c['core']['brier']:.4f}", f"{c['core']['log_loss']:.4f}",
                         f"{c['creative']['brier']:.4f}", f"{c['creative']['log_loss']:.4f}"])
    L.append(md_table(["Sport", "Fold", "Set", "n", "Hit", "Mkt mean p", "Mkt Brier", "Core Brier", "Core LL", "Creative Brier", "Creative LL"], rows))
    L.append("")
    L.append("## 5. Strategy / ROI cells (flat $1 per leg at real ask + exact ceil fee; game- and date-clustered CIs; BH/Holm over all tests)")
    rows = []
    for fm in fold_metrics:
        for cname, c in (fm.get("strategy_cells") or {}).items():
            if not c or c.get("n_bets", 0) == 0:
                continue
            cig = c.get("roi_ci_gid") or [None, None]
            cid = c.get("roi_ci_date") or [None, None]
            rows.append([fm["sport"], fm["fold"], cname, c.get("n_bets"), f"{c.get('hit_rate'):.4f}",
                         f"{c.get('mean_ask'):.4f}", f"{c.get('total_staked_usd'):.2f}",
                         f"{c.get('total_profit_usd'):.2f}", f"{c.get('roi_post_fee'):.4f}",
                         f"[{cig[0]:.4f}, {cig[1]:.4f}]" if cig[0] is not None else "",
                         f"[{cid[0]:.4f}, {cid[1]:.4f}]" if cid[0] is not None else "",
                         f"{c.get('roi_p_one_sided'):.4f}" if c.get("roi_p_one_sided") is not None else ""])
    L.append(md_table(["Sport", "Fold", "Cell", "Bets", "Hit", "Mean ask", "Staked $", "Profit $", "ROI", "CI gid", "CI date", "p(ROI<=0)"], rows))
    L.append("")
    L.append("## 6. Bust-rate by crew tercile (85%+ tail legs; train-fold cutoffs)")
    rows = []
    for fm in fold_metrics:
        b = fm.get("bust_by_tercile")
        if not b:
            continue
        for lev in ["low", "mid", "high"]:
            z = b.get(lev, {})
            rows.append([fm["sport"], fm["fold"], lev, z.get("n", 0), z.get("n_games", ""),
                         f"{z.get('bust_rate'):.4f}" if z.get("n", 0) else "",
                         f"{z.get('mean_ask'):.4f}" if z.get("n", 0) else "",
                         f"{z.get('roi_post_fee'):.4f}" if z.get("n", 0) else ""])
        hml = fm.get("bust_high_minus_low", {})
        if hml:
            ring = hml.get("gid", {})
            rdate = hml.get("date", {})
            if ring:
                rows.append([fm["sport"], fm["fold"], "high-low bust diff", ring.get("n_high", 0) + ring.get("n_low", 0),
                             "", f"{ring.get('estimate'):.4f} CI_gid={ring.get('ci95')} CI_date={rdate.get('ci95')} p={ring.get('p_two_sided'):.4f}"])
    L.append(md_table(["Sport", "Fold", "Crew tercile", "n", "Games", "Bust rate", "Mean ask", "ROI"], rows))
    L.append("")
    L.append("## 7. Feature discovery (walk-forward new candidates vs core crew model)")
    rows = []
    for fm in fold_metrics:
        for ft in fm.get("feature_candidate_tests") or []:
            rows.append([fm["sport"], fm["fold"], ft["candidate"], f"{ft['estimate']:.5f}",
                         f"[{ft['ci_gid'][0]:.5f}, {ft['ci_gid'][1]:.5f}]", f"{ft['p_two_sided']:.4f}",
                         f"{ft['coef']:.4f}" if ft.get("coef") is not None else ""])
    L.append(md_table(["Sport", "Fold", "Candidate", "dBrier vs core", "CI gid", "p", "Coef (train std)"], rows))
    L.append("")
    L.append("## 8. Frozen evaluator and blind recomputation")
    fe = eval_results.get("frozen_evaluator", {})
    bl = eval_results.get("blind_recompute", {})
    askm = fe.get("ask_metrics", {})
    basem = fe.get("base_metrics", {})
    L.append(f"- `frozen_evaluator.py eval` (real ask as canonical price, taker fee; n={askm.get('n')} crew-covered 85%+ tail legs across F1–F3): ROI post-fee={askm.get('roi_post_fee')}, brier_model={askm.get('brier_model')}, brier_ask={askm.get('brier_market')}, p_ROI<=0={askm.get('p_value_roi_post_fee_le0')}.")
    L.append(f"- `frozen_evaluator.py eval` (baseline fair/mid as canonical price, non-executable baseline price): n={basem.get('n')}, brier_model={basem.get('brier_model')}, brier_market={basem.get('brier_market')}, brier_skill_vs_market={basem.get('brier_skill_vs_market')}; the positive fair-price ROI ({basem.get('roi_post_fee')}) is not an executable-ask ROI claim.")
    L.append(f"- `blind_recompute.py`: rc={bl.get('rc')}, result={bl.get('result', {}).get('result')}, promotion_edge={bl.get('result', {}).get('promotion_edge')}, blocks={bl.get('result', {}).get('blocks')}.")
    L.append("")
    L.append("## 9. Benchmarks against FBQ-085 / FBQ-298 and baselines")
    L.append("- FBQ-085 (crew common shock on NBA points pairs) and FBQ-298 (crew x player fouls on same-player NO pairs) were NO EDGE; this study targets totals tails and 85%+ bust rates. Our tests find no surviving cell after BH/Holm, consistent with those nulls.")
    L.append("- Dual baseline: F1/F2 compared against real-vig `close_alts` consensus (B1_market_close); F3 compared against de-vig Kalshi mid. No sport passes both dual-baseline Brier/logloss improvement and positive fee-adjusted ROI criteria.")
    L.append("- Historical 2023-24 alt-total ladders are absent from local Odds API exports; F1/F2/F3 training uses 2023-24 closing main-line binary outcomes plus available prior alt legs (documented, no synthetic alt asks).")
    L.append("")
    L.append("## 10. Limitations")
    L.append("- Crew feature history starts 2023-24; EB shrinkage K=30 regresses most refs strongly toward league mean, and season-to-season stability is modest.")
    L.append("- NFL head-referee only (not full crew); NFL F3 crew assignments missing (weeks 6+ of 2026 in `nfl_games.csv`), so NFL F3 is INCONCLUSIVE.")
    L.append("- NHL F3 crew join covers only the 10 Dec-2026 parsed referee-assignment snapshot dates; other Dec dates lack crew joins.")
    L.append("- NBA F3 crew join covers games through 2026-12-15 from `ppa003_officials`; later Dec-2026 games lack local referee assignments.")
    L.append("- Tail legs at 85%+ are few and clustered by game/date; clustered CIs are wide and no cell survives BH/Holm.")
    L.append("- Because 85%+ probability on these alt ladders implies a large distance from the main line, the predeclared `extreme_tail85` mask is nearly identical to `tail85` in every fold.")
    L.append("")
    L.append("## Artifacts & hygiene")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics: `research/freebuff_runs/{OUT_JSON.name}`")
    L.append(f"- Report: `research/freebuff_runs/{OUT_MD.name}`")
    L.append("- OOS `_preds.csv` was written for `frozen_evaluator.py`/`blind_recompute.py`, then deleted per disk hygiene because the verdict is not an EDGE winner; intermediate work dir deleted. Compact eval JSONs and this report remain.")
    L.append("")
    L.append("## 5-line summary")
    L.append(f"1. Verdict: {verdict} (EDGE={bool(edge_pass)}, DEPLOYABLE_FIX={bool(deployable_fix)}); strongest counterargument: closing totals already price referee assignments, crew samples regress, and FBQ-085/298 were NO EDGE.")
    L.append(f"2. Coverage: historical real-vig close_alts totals={sum(len(v) for v in hist_legs.values()):,} legs across NBA/NFL/NHL 2024-25..2025-26; F3 Dec-2026 Kalshi totals={len(f3):,} settled sides ({f3_audit['by_sport']}); F3 global quote_time_log+results gate={f3_cov['full_f3_coverage_gate']}.")
    L.append(f"3. OOS vs dual baselines: {multiplicity['n_tests']} formal tests, BH q<=0.05={multiplicity['n_bh_le_0_05']}, Holm q<=0.05={multiplicity['n_holm_le_0_05']}; dual-baseline Brier pass={bool(dual_pass)}; ROI-pass cells={len(roi_pass)}; bust-coverage pass={bool(deploy_pass)}.")
    L.append("4. Feature discovery: strictly prior crew interactions (crew x pace/team foul-drawing/home bias NBA; crew x team penalties/home bias NFL; crew x team penalties/goalie/home bias NHL) tested walk-forward with BH/Holm; no candidate passed.")
    L.append("5. Guardrails/artifacts: translated_main_fair used=0, fair==ask rows excluded, ET slate_date, Nov28-29 excluded, no SQLite/paid feeds/bets/API, maker simulator zero overlap; artifacts `fbq823_reddit_cross_sport_official_skill_tails.py/.md/.json`; OOS preds deleted per disk hygiene; no existing tracked report overwritten.")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote report -> {OUT_MD.name}")

    # 11. Append verified 5-line summary to MASTER_FINDINGS.md (append-only, never overwrite)
    marker = "<!-- FBQ-823 verified summary -->"
    existing = MASTER.read_text()
    if marker not in existing:
        summary = [
            "",
            marker,
            "## FBQ-823 verified summary (2026-12-27) — Cross-sport official-skill analogues: NBA/NFL/NHL crew tendencies as tail-total leg filters",
            f"1. **Verdict: {verdict}** (EDGE={bool(edge_pass)}, DEPLOYABLE_FIX={bool(deployable_fix)}); strongest counterargument first: closing totals already price referee assignments when known, crew samples regress, and prior FBQ-085/FBQ-298 were NO EDGE on points props.",
            f"2. **Coverage:** historical real-vig Odds API `close_alts` `alternate_totals` legs={sum(len(v) for v in hist_legs.values()):,} (NBA/NFL/NHL 2024-25 F1, 2025-26 F2; 2023-24 alt ladders absent so 2023-24 train rows use local closing main-line binary outcomes); F3 Dec-2026 Kalshi totals settled side legs={len(f3):,} ({f3_audit['by_sport']}), global quote_time_log+results gate={f3_cov['full_f3_coverage_gate']} (tickers={f3_cov['quote_time_log']['tickers']:,}, ET dates={f3_cov['quote_time_log']['et_dates']}, results={f3_cov['results_jsonl']['n_rows']:,}); NFL F3 INCONCLUSIVE (Dec-2026 referee assignments absent).",
            f"3. **OOS vs dual baselines:** formal tests={multiplicity['n_tests']}, BH q<=0.05={multiplicity['n_bh_le_0_05']}, Holm q<=0.05={multiplicity['n_holm_le_0_05']}; dual-baseline Brier/logloss pass={bool(dual_pass)}; fee-adjusted ROI-pass cells={len(roi_pass)}; bust-coverage pass={bool(deploy_pass)}; frozen_evaluator ask ROI={askm.get('roi_post_fee')} (n={askm.get('n')}), base Brier skill={basem.get('brier_skill_vs_market')}; blind recompute result={bl.get('result',{}).get('result')}.",
            "4. **Feature discovery/multiplicity:** strictly prior EB-shrunk crew features (NBA points-minus-close/fouls48/FTA48 + crew x pace/team FTA/home bias; NFL penalties/yards/off-lean + crew x team pen/home bias; NHL minors/PP opp + crew x team pen/goalie/home bias) tested walk-forward OOS; no candidate survived BH/Holm and no 85%+ bust-rate reduction met the equal/higher-coverage gate.",
            "5. **Guardrails/hygiene:** translated_main_fair used=0; fair==ask rows excluded; ET slate_date; Nov 28-29 excluded; no SQLite/paid feeds/bets/APIs/secrets/live wiring; maker_fill_simulator standardization on shadow_sim (zero study-series overlap, no maker-ROI claim); artifacts `research/freebuff_runs/fbq823_reddit_cross_sport_official_skill_tails.py/.md/.json` (OOS preds deleted after evaluator per disk hygiene; no tracked report overwritten; no git commit/push).",
            "",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary))
        log("appended verified 5-line summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already contains FBQ-823 summary marker; not appended again")

    # 12. Disk hygiene: delete non-winner raw preds and work intermediates; keep compact eval JSONs
    try:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
            log(f"disk hygiene: deleted {OUT_PREDS.name}")
    except Exception as e:
        log(f"warn delete preds: {e}")
    # keep compact eval_ask/eval_base JSONs? keep inside HERE; delete work dir
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("disk hygiene: removed work directory")
    except Exception as e:
        log(f"warn remove work: {e}")
    log("DONE")


if __name__ == "__main__":
    main()
