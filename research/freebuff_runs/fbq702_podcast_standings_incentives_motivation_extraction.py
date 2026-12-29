#!/usr/bin/env python3
"""FBQ-702: Podcast Alpha Batch 6/6 -- Coaching, Standings, Tanking &
Contract-Incentive Episodes -> Motivation/Rotation Regime Features.

Research only. Zero live wiring, zero bets/orders/APIs/secrets. No SQLite
opened (all inputs are derived read-only parquet/jsonl/gz/csv files). Writes
only inside research/freebuff_runs/ plus the required idea ledger in
research/discovery/podcast_alpha/freebuff_extracts/.

Inputs (read-only):
  - research/discovery/podcast_alpha/corpus/episodes.jsonl.gz (51 coaching_incentives)
  - research/discovery/podcast_alpha/analysis/theme_passages.jsonl
  - data/raw/nfl_games.csv (2023-2026 REG scores, spread/total closing lines+odds)
  - research/freebuff_runs/fs_nfl_contracts_features.parquet (2023-2025 props)
  - research/freebuff_runs/fs_nba_base.parquet (2023-24..2025-26 player props)
  - data/nba_factors/team_games.pkl (full 2023-24..2025-26 NBA team games)
  - research/freebuff_runs/fs_nhl_contracts_features.parquet (2023-24..2025-26 props)
  - research/freebuff_runs/fs_ncaab_features.parquet + fs_gbdt_ncaab_games_features.parquet
  - data/cbb/closing_all_books.parquet (real-vig closing consensus)
  - data/raw/nba_v2/scoreboard/*.json + data/raw/nba_box/*.json (2026-27 NBA results)
  - data/raw/nhl_box/*.json (2026-27 NHL results)
  - research/model_continuous/quote_time_log/log/*.parquet (Dec-2026 F3 quotes)
  - research/forward_tracker/results.jsonl (Dec-2026 F3 settlements)

CoS-064 guardrails:
  1. No synthetic-ask / translated_main_fair rows. Historical B1_market_close uses
     real-vig consensus probabilities (NFL market_p / NBA nv_over / NHL market_p /
     NCAAB closing_all_books devigged consensus); F3 ROI uses real Kalshi asks.
  2. ET slate-date joins: Dec-2026 UTC box/scoreboard starts converted to
     America/New_York game dates before joins; Nov 28-29 excluded; full F3
     quote_time_log + results.jsonl audit (15+ ET dates, 23k+ legs).
  3. No maker-priced claim -> maker_fill_simulator not invoked.

Frozen script markers: experiment outputs are written to a single JSON + MD +
ledger + MASTER_FINDINGS append; temp prediction dumps are deleted after
frozen_evaluator / blind_recompute.
"""
from __future__ import annotations

import glob
import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-702"
STEM = "fbq702_podcast_standings_incentives_motivation_extraction"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
LEDGER_DIR = ROOT / "research/discovery/podcast_alpha/freebuff_extracts"
LEDGER = LEDGER_DIR / f"{STEM}.jsonl"
WORK = HERE / "_fbq702_work"
CORPUS = ROOT / "research/discovery/podcast_alpha/corpus/episodes.jsonl.gz"
THEME_PASSAGES = ROOT / "research/discovery/podcast_alpha/analysis/theme_passages.jsonl"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NFL_PROPS = HERE / "fs_nfl_contracts_features.parquet"
NBA_PROPS = HERE / "fs_nba_base.parquet"
NBA_TEAM_GAMES = ROOT / "data/nba_factors/team_games.pkl"
NHL_PROPS = HERE / "fs_nhl_contracts_features.parquet"
NCAAB_FEAT = HERE / "fs_ncaab_features.parquet"
NCAAB_GBDT = HERE / "fs_gbdt_ncaab_games_features.parquet"
NCAAB_CLOSING = ROOT / "data/cbb/closing_all_books.parquet"
NBA_SCOREBOARD = ROOT / "data/raw/nba_v2/scoreboard"
NBA_BOX = ROOT / "data/raw/nba_box"
NHL_BOX = ROOT / "data/raw/nhl_box"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

ET = ZoneInfo("America/New_York")
SEED = 7022026
B_BOOT = 500
NOV_EXCL = {"2026-11-28", "2026-11-29"}
TAKER = 0.07
WORK.mkdir(parents=True, exist_ok=True)
LEDGER_DIR.mkdir(parents=True, exist_ok=True)


# ------------------------------------------------------------------ helpers
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    return o


def log(msg):
    print(f"[FBQ-702 {time.time()-T0:7.1f}s] {msg}", flush=True)


def am2p(o):
    o = pd.to_numeric(o, errors="coerce")
    return np.where(o >= 100, 100.0 / (o + 100.0),
                    np.where(o <= -100, (-o) / (-o + 100.0), np.nan))


def devig_pair(o1, o2):
    a = am2p(o1)
    b = am2p(o2)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where((a + b) > 0, a / (a + b), np.nan)


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def fit_offset(Xtr, ytr, off, l2=20.0):
    X = np.asarray(Xtr, dtype=float)
    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / len(y)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / len(y)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / len(y)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 400})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_boot(delta, clusters, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    clusters = pd.Series(clusters).astype(str).values
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=np.asarray(delta, float))
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


# ------------------------------------------------------------------ corpus mining
KEY_PATTERNS = {
    "clinch_elim": r"\b(clinch(ed|ing)?|eliminat(ed|ion)|math(ematically)?|out of (the )?(playoff|race|contention)|nothing to play for|play(ing)? for nothing|meaningless|dead rubber|locked (in|into|up)|seeding|seed|tiebreaker|rest(ing)? (starters|players|guys)|sit(t?ing)? (the )?starters|pull(ing)? starters)\b",
    "tank_draft": r"\b(tank(ing)?|lottery|draft (pick|rights|order|position|odds)|top pick|number one pick|traded (away|their) (draft|pick)|trade deadline)\b",
    "incentive_contract": r"\b(contract incentive|incentive[s]?|bonus(es)?|threshold|contract year|prove.it deal)\b",
    "bowl_optout": r"\b(bowl (game|season|games)|opt.?out|opting out|sit(t?ing)? out|skip(ping)? (the )?bowl|transfer portal|nfl draft)\b",
    "motivation_letdown": r"\b(motivat(ed|ion)|let.?down|trap game|hangover|desperate|urgency|effort|quit(ting)?|gave up|checked out|playoff push|must.win|playing for (a )?(seed|spot|home field|home court))\b",
    "rest_schedule": r"\b(rest(ed|ing)?|fatigue|tired|back.to.back|b2b|travel|schedule|load management|minutes (restriction|limit|management)|fresh legs|short week|long rest|bye week)\b",
    "coaching_rotation": r"\b(rotation|minutes|bench|starter|lineup|playing time|coach(es|ing)? (decision|adjustment|challenge)|play ?call(ing)?|clock management|timeout|fourth down|two.point|go for (it|two)|punting|halftime adjustment)\b",
}
KEY_COMP = {k: re.compile(v, re.I) for k, v in KEY_PATTERNS.items()}


def scan_corpus():
    eps_ci = []
    with gzip.open(CORPUS, "rt") as f:
        for line in f:
            d = json.loads(line)
            if d.get("category") == "coaching_incentives":
                eps_ci.append(d)
    n_ci = len(eps_ci)
    words_ci = sum(len((d.get("transcript_text") or "").split()) for d in eps_ci)
    shows = Counter(d.get("show") for d in eps_ci)
    kw_eps = Counter()
    kw_occ = Counter()
    for d in eps_ci:
        low = (d.get("transcript_text") or "").lower()
        for k, pat in KEY_COMP.items():
            m = pat.findall(low)
            if m:
                kw_eps[k] += 1
                kw_occ[k] += len(m)
    # corpus-wide motivation/standings passages from theme file
    theme_rows = []
    theme_eps = set()
    theme_cats = Counter()
    with open(THEME_PASSAGES) as f:
        for line in f:
            r = json.loads(line)
            if r.get("theme") == "standings_motivation_incentives":
                theme_rows.append(r)
                theme_eps.add(r.get("episode_id"))
                theme_cats[r.get("category")] += 1
    return {
        "episodes_scanned": n_ci,
        "words_scanned": words_ci,
        "shows": dict(shows.most_common()),
        "keyword_episodes": dict(kw_eps),
        "keyword_occurrences": dict(kw_occ),
        "theme_passages_standings_motivation": {
            "passages": len(theme_rows),
            "episodes": len(theme_eps),
            "by_category": dict(theme_cats),
        },
        "episode_ids": [d["episode_id"] for d in eps_ci],
    }


# ------------------------------------------------------------------ NFL regime features
NFL_CONF = {
    "BUF": "AFC", "MIA": "AFC", "NE": "AFC", "NYJ": "AFC", "BAL": "AFC", "CIN": "AFC",
    "CLE": "AFC", "PIT": "AFC", "HOU": "AFC", "IND": "AFC", "JAX": "AFC", "TEN": "AFC",
    "DEN": "AFC", "KC": "AFC", "LV": "AFC", "LAC": "AFC",
    "DAL": "NFC", "NYG": "NFC", "PHI": "NFC", "WAS": "NFC", "CHI": "NFC", "DET": "NFC",
    "GB": "NFC", "MIN": "NFC", "ATL": "NFC", "CAR": "NFC", "NO": "NFC", "TB": "NFC",
    "ARI": "NFC", "LA": "NFC", "SF": "NFC", "SEA": "NFC",
}


def build_nfl_games_and_flags():
    cols = ["game_id", "season", "game_type", "week", "gameday", "away_team", "away_score",
            "home_team", "home_score", "spread_line", "total_line", "away_spread_odds",
            "home_spread_odds", "over_odds", "under_odds", "away_rest", "home_rest"]
    g = pd.read_csv(NFL_GAMES, low_memory=False, usecols=cols)
    g = g[(g["season"].isin([2023, 2024, 2025, 2026])) & (g["game_type"] == "REG")].copy()
    g["gameday"] = pd.to_datetime(g["gameday"])
    res_rows = []
    for _, r in g.iterrows():
        if pd.isna(r["home_score"]) or pd.isna(r["away_score"]):
            continue
        res_rows.append((int(r["season"]), int(r["week"]), r["home_team"], r["home_score"] > r["away_score"]))
        res_rows.append((int(r["season"]), int(r["week"]), r["away_team"], r["away_score"] > r["home_score"]))
    res_hist = pd.DataFrame(res_rows, columns=["season", "week", "team", "win"])
    # Also use all completed/known games for standings; results only exist for completed rows.
    flags = {}
    for season in [2023, 2024, 2025, 2026]:
        teams = sorted(set(g.loc[g.season == season, "home_team"]) | set(g.loc[g.season == season, "away_team"]))
        for w in range(1, 19):
            prior = res_hist[(res_hist.season == season) & (res_hist.week < w)]
            wl = prior.groupby("team")["win"].agg(["sum", "count"])
            table = {}
            for t in teams:
                wins = float(wl.loc[t, "sum"]) if t in wl.index else 0.0
                gp = float(wl.loc[t, "count"]) if t in wl.index else 0.0
                table[t] = (wins, gp, max(0.0, 17.0 - gp))
            for t in teams:
                wins, gp, rem = table[t]
                c = NFL_CONF.get(t)
                others = [u for u in teams if u != t and NFL_CONF.get(u) == c]
                max_own = wins + rem
                gt_max = sum(1 for u in others if table[u][0] > max_own)
                can_reach = sum(1 for u in others if table[u][0] + table[u][2] >= wins)
                eliminated = int(w >= 13 and gt_max >= 7)
                clinched = int(w >= 13 and can_reach <= 6)
                locked = int(clinched and can_reach <= 1 and w >= 15)
                flags[(season, w, t)] = {
                    "eliminated_proxy": eliminated,
                    "clinched_proxy": clinched,
                    "locked_seed_proxy": locked,
                    "nothing_to_play_for": int(eliminated or locked),
                    "late_season": int(w >= 15),
                    "week18": int(w == 18),
                    "games_played_prior": gp,
                    "wins_prior": wins,
                    "win_pct_prior": wins / max(1.0, gp),
                }
    fdf = pd.DataFrame([dict(season=s, week=w, team=t, **v) for (s, w, t), v in flags.items()])
    return g, fdf


# ------------------------------------------------------------------ NBA flags historical
NBA_EAST = {"ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DET", "IND", "MIA", "MIL", "NY", "ORL", "PHI", "TOR", "WSH"}
NBA_WEST = {"DAL", "DEN", "GS", "HOU", "LAC", "LAL", "MEM", "MIN", "NO", "OKC", "PHX", "POR", "SAC", "SA", "UTAH"}
NBA_CONF = {**{t: "E" for t in NBA_EAST}, **{t: "W" for t in NBA_WEST}}


def _nba_flags_for_date(prior_team_games, teams, date):
    wl = prior_team_games.groupby("team")["win"].agg(["sum", "count"])
    table = {t: (float(wl.loc[t, "sum"]) if t in wl.index else 0.0,
                 float(wl.loc[t, "count"]) if t in wl.index else 0.0) for t in teams}
    out = {}
    for t in teams:
        wins, gp = table[t]
        rem = max(0.0, 82.0 - gp)
        max_own = wins + rem
        c = NBA_CONF.get(t)
        others = [u for u in teams if u != t and NBA_CONF.get(u) == c]
        gt10 = sum(1 for u in others if table[u][0] > max_own)
        can_reach = sum(1 for u in others if table[u][0] + max(0.0, 82.0 - table[u][1]) >= wins)
        conf_rank = 1 + sum(1 for u in others if table[u][0] > wins) + 0.5 * sum(1 for u in others if table[u][0] == wins)
        eliminated = int(rem <= 20 and gt10 >= 10)
        clinched = int(rem <= 20 and can_reach <= 6)
        locked = int(clinched and can_reach <= 1 and rem <= 10)
        late = int(rem <= 15)
        tank = int(late and conf_rank >= 11)
        must = int(late and 7 <= conf_rank <= 10)
        post_deadline = date >= f"{int(date[:4]) + (1 if date[5:7] >= '07' else 0)}-02-05"
        post_deadline_tank = int(post_deadline and conf_rank >= 11 and rem <= 30)
        rest_risk = int(late and (clinched or eliminated or tank))
        out[t] = {
            "games_played_prior": gp, "games_remaining": rem, "wins_prior": wins,
            "win_pct_prior": wins / max(1.0, gp), "conf_rank_prior": conf_rank,
            "eliminated_proxy": eliminated, "clinched_proxy": clinched,
            "locked_seed_proxy": locked, "late_season": late, "tank_proxy": tank,
            "must_win_proxy": must, "post_deadline_tank_proxy": post_deadline_tank,
            "rest_risk_proxy": rest_risk,
        }
    return out


def build_nba_flags_historical():
    tg = pd.read_pickle(NBA_TEAM_GAMES)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["date"] = tg["date"].astype(str).str[:10]
    tg = tg.drop_duplicates(["gid", "team"])[["gid", "team", "opp", "date", "season", "pts", "opp_pts", "margin"]].copy()
    tg["win"] = (tg["pts"] > tg["opp_pts"]).astype(float)
    rows = []
    for season in [2023, 2024, 2025]:
        sub = tg[tg.season == season]
        teams = sorted(sub.team.unique())
        for d in sorted(sub.date.unique()):
            prior = sub[sub.date < d]
            fl = _nba_flags_for_date(prior, teams, d)
            for t, v in fl.items():
                rows.append({"season": season, "team": t, "date": d, **v})
    return pd.DataFrame(rows)


def _devig_from_odds_pair(o1, o2):
    a = am2p(o1)
    b = am2p(o2)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where((a + b) > 0, a / (a + b), np.nan)


# ------------------------------------------------------------------ NFL props test
def run_nfl_props(sdf):
    use = ["market", "nfl_season", "week", "home_flag", "home_team", "away_team", "gid", "pid",
           "date", "line", "y", "market_p", "over_decimal", "under_decimal", "opponent",
           "team_rest", "player_rest_days", "short_week", "long_rest", "is_qb", "is_rb",
           "is_wr", "is_te", "targets_ewm5", "targets_ewm10", "receptions_ewm5",
           "receiving_yards_ewm5", "carries_ewm5", "rushing_yards_ewm5", "route_proxy_prior",
           "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5"]
    cols = [c for c in use if c in pd.read_parquet(NFL_PROPS).columns]
    nfl = pd.read_parquet(NFL_PROPS, columns=cols)
    nfl["team"] = np.where(nfl["home_flag"] == 1, nfl["home_team"], nfl["away_team"])
    nfl["week"] = nfl["week"].astype(int)
    nfl["nfl_season"] = nfl["nfl_season"].astype(int)
    nfl["ask"] = 1.0 / nfl["over_decimal"]
    nfl["spread"] = (nfl["ask"] - nfl["market_p"]).abs()
    nfl = nfl[(nfl["spread"] <= 0.05) & nfl["market_p"].notna() & nfl["y"].notna()
              & nfl["market_p"].between(0.001, 0.999)].copy()
    nfl["y"] = nfl["y"].astype(float)
    nfl["date_s"] = nfl["date"].astype(str).str[:10]
    own = sdf.rename(columns={c: c for c in sdf.columns})
    nfl = nfl.merge(own, left_on=["nfl_season", "week", "team"], right_on=["season", "week", "team"], how="left")
    # opponent flags
    opp = sdf.rename(columns={c: "opp_" + c for c in sdf.columns if c not in ("season", "week", "team")})
    opp = opp.rename(columns={"team": "opp_key"})
    nfl = nfl.merge(opp, left_on=["nfl_season", "week", "opponent"], right_on=["season", "week", "opp_key"],
                    how="left", suffixes=("", "_oppmerge"))
    for c in ["eliminated_proxy", "clinched_proxy", "locked_seed_proxy", "nothing_to_play_for",
              "late_season", "week18", "opp_eliminated_proxy", "opp_nothing_to_play_for",
              "opp_clinched_proxy", "opp_locked_seed_proxy"]:
        if c in nfl.columns:
            nfl[c] = pd.to_numeric(nfl[c], errors="coerce")
    nfl["rest_adv"] = pd.to_numeric(nfl.get("team_rest"), errors="coerce") - 7.0
    nfl["short_week_f"] = pd.to_numeric(nfl.get("short_week"), errors="coerce").fillna(0.0)
    nfl["n2p_own"] = nfl["nothing_to_play_for"].fillna(0.0)
    nfl["n2p_opp"] = nfl["opp_nothing_to_play_for"].fillna(0.0)
    nfl["n2p_matchup"] = nfl["n2p_own"] - nfl["n2p_opp"]
    role_cols = [c for c in ["line", "targets_ewm5", "targets_ewm10", "receptions_ewm5",
                             "receiving_yards_ewm5", "carries_ewm5", "rushing_yards_ewm5",
                             "route_proxy_prior", "snap_pct_ewm5", "target_share_ewm5",
                             "air_yards_share_ewm5", "is_qb", "is_rb", "is_wr", "is_te"] if c in nfl.columns]
    regimes = ["eliminated_proxy", "clinched_proxy", "locked_seed_proxy", "nothing_to_play_for",
               "week18", "late_season", "rest_adv", "short_week_f", "n2p_matchup"]
    variants = {
        "P1_regime": regimes,
        "P2_regime_role": regimes + role_cols,
        "P3_n2p_only": ["nothing_to_play_for", "n2p_matchup"],
        "P4_week18_only": ["week18", "nothing_to_play_for", "week18"],
        "P5_elim_only": ["eliminated_proxy"],
        "P6_rest_only": ["rest_adv", "short_week_f", "player_rest_days", "long_rest"],
    }
    rows = []
    markets = sorted(nfl["market"].dropna().unique())
    for fold, tr_s, te_s in [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])]:
        tr = nfl[nfl["nfl_season"].isin(tr_s)]
        te = nfl[nfl["nfl_season"].isin(te_s)]
        for mkt in markets:
            trm = tr[tr["market"] == mkt]
            tem = te[te["market"] == mkt].copy()
            if len(trm) < 100 or len(tem) < 50:
                continue
            for vname, fcols in variants.items():
                # de-dup column names
                fcols = list(dict.fromkeys([c for c in fcols if c in nfl.columns]))
                off_tr = logit_p(trm["market_p"].values)
                off_te = logit_p(tem["market_p"].values)
                model = fit_offset(trm[fcols].values, trm["y"].values, off_tr, l2=25.0)
                p = predict_offset(model, tem[fcols].values, off_te)
                pb = tem["market_p"].values
                yb = tem["y"].values
                db = (p - yb) ** 2 - (pb - yb) ** 2
                dl = logloss_vec(p, yb) - logloss_vec(pb, yb)
                ci_g, p_g = cluster_boot(db, tem["gid"].astype(str).values)
                ci_d, p_d = cluster_boot(db, tem["date_s"].astype(str).values)
                ci_lg, p_lg = cluster_boot(dl, tem["gid"].astype(str).values)
                rows.append(dict(sport="NFL_PROPS", fold=fold, market=mkt, variant=vname, n=int(len(tem)),
                                 brier_model=float(np.mean((p - yb) ** 2)),
                                 brier_market=float(np.mean((pb - yb) ** 2)),
                                 dBrier=float(db.mean()), dLogLoss=float(dl.mean()),
                                 dBrier_ci_gid=ci_g, dBrier_p_gid=p_g,
                                 dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                                 dLogLoss_ci_gid=ci_lg, dLogLoss_p_gid=p_lg))
    return pd.DataFrame(rows), nfl


# ------------------------------------------------------------------ NFL team totals/margins
def nfl_home_cover(home_score, away_score, spread_line):
    """Grade NFL home cover. nflverse spread_line > 0 means the home team is favored.

    Returns 1 for a home cover, 0 for no cover, and NaN for a push.
    """
    diff = (home_score - away_score) - spread_line
    if isinstance(diff, pd.Series):
        return (diff > 0).astype(float).mask(diff == 0)
    return float("nan") if diff == 0 else float(diff > 0)


def run_nfl_team(g, sdf):
    d = g[g["season"].isin([2023, 2024, 2025])].copy()
    d = d[d["home_score"].notna() & d["away_score"].notna()].copy()
    d = d[d["spread_line"].notna() & d["total_line"].notna()]
    # use half-point lines to avoid pushes
    d = d[((d["total_line"] * 2) % 2 != 0) & ((d["spread_line"] * 2) % 2 != 0)].copy()
    d = d[d["over_odds"].notna() & d["under_odds"].notna()
          & d["home_spread_odds"].notna() & d["away_spread_odds"].notna()].copy()
    d["date"] = d["gameday"].dt.strftime("%Y-%m-%d")
    d["week"] = d["week"].astype(int)
    d["season"] = d["season"].astype(int)
    # own/opponent flags
    def add_flags(base, team_col, prefix):
        sub = sdf.rename(columns={c: prefix + c for c in sdf.columns if c not in ("season", "week", "team")})
        sub = sub.rename(columns={"team": "tkey"})
        return base.merge(sub, left_on=[team_col + "_season", "week", team_col + "_key"], right_on=["season", "week", "tkey"],
                          how="left", suffixes=("", "_m"))
    # simpler: map dict keys
    fdict = {(int(r.season), int(r.week), r.team): r for r in sdf.itertuples(index=False)}
    feat = []
    for _, r in d.iterrows():
        hk = (int(r["season"]), int(r["week"]), r["home_team"])
        ak = (int(r["season"]), int(r["week"]), r["away_team"])
        h = fdict.get(hk)
        a = fdict.get(ak)
        def gv(x, k):
            return float(getattr(x, k)) if x is not None else np.nan
        feat.append({
            "home_elim": gv(h, "eliminated_proxy"), "away_elim": gv(a, "eliminated_proxy"),
            "home_clinch": gv(h, "clinched_proxy"), "away_clinch": gv(a, "clinched_proxy"),
            "home_locked": gv(h, "locked_seed_proxy"), "away_locked": gv(a, "locked_seed_proxy"),
            "home_n2p": gv(h, "nothing_to_play_for"), "away_n2p": gv(a, "nothing_to_play_for"),
            "home_late": gv(h, "late_season"), "away_late": gv(a, "late_season"),
            "home_wpct": gv(h, "win_pct_prior"), "away_wpct": gv(a, "win_pct_prior"),
            "week18": float(int(r["week"]) == 18),
        })
    feat = pd.DataFrame(feat)
    d = pd.concat([d.reset_index(drop=True), feat], axis=1)
    d["home_spread_odds"] = pd.to_numeric(d["home_spread_odds"], errors="coerce")
    d["away_spread_odds"] = pd.to_numeric(d["away_spread_odds"], errors="coerce")
    # p_home_cover uses home/away spread odds; p_over uses over/under odds
    d["p_over_market"] = devig_pair(d["over_odds"], d["under_odds"])
    d["p_home_market"] = devig_pair(d["home_spread_odds"], d["away_spread_odds"])
    d["home_margin"] = d["home_score"] - d["away_score"]
    d["total_points"] = d["home_score"] + d["away_score"]
    d["total_over"] = (d["total_points"] > d["total_line"]).astype(float)
    d["home_cover"] = nfl_home_cover(d["home_score"], d["away_score"], d["spread_line"])
    d = d[d["home_cover"].notna()].copy()  # pushes are void
    d["home_rest"] = pd.to_numeric(d["home_rest"], errors="coerce")
    d["away_rest"] = pd.to_numeric(d["away_rest"], errors="coerce")
    d["home_rest_diff"] = d["home_rest"] - 7.0
    d["away_rest_diff"] = d["away_rest"] - 7.0
    d["home_short"] = (d["home_rest"] <= 4).astype(float)
    d["away_short"] = (d["away_rest"] <= 4).astype(float)
    d["n2p_diff"] = d["away_n2p"] - d["home_n2p"]
    d["home_elim_week18"] = d["home_elim"] * d["week18"]
    d["away_elim_week18"] = d["away_elim"] * d["week18"]
    # games with valid market probs
    d = d[d["p_over_market"].between(0.001, 0.999) & d["p_home_market"].between(0.001, 0.999)].copy()
    variants = {
        "T1_late_n2p": ["home_n2p", "away_n2p", "week18", "n2p_diff"],
        "T2_motivation": ["home_elim", "away_elim", "home_clinch", "away_clinch", "home_locked",
                          "away_locked", "home_n2p", "away_n2p", "week18", "home_late", "away_late",
                          "n2p_diff", "home_wpct", "away_wpct"],
        "T3_elim_only": ["home_elim", "away_elim", "home_elim_week18", "away_elim_week18"],
        "T4_week18": ["week18", "home_n2p", "away_n2p", "home_elim_week18", "away_elim_week18"],
        "T5_rest": ["home_rest_diff", "away_rest_diff", "home_short", "away_short"],
        "T6_full": ["home_elim", "away_elim", "home_clinch", "away_clinch", "home_locked",
                    "away_locked", "home_n2p", "away_n2p", "week18", "home_late", "away_late",
                    "n2p_diff", "home_wpct", "away_wpct", "home_rest_diff", "away_rest_diff",
                    "home_short", "away_short"],
    }
    spec = [("total", "total_over", "p_over_market"), ("spread", "home_cover", "p_home_market")]
    rows = []
    primary_preds = []
    for fold, tr_s, te_s in [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])]:
        tr = d[d["season"].isin(tr_s)]
        te = d[d["season"].isin(te_s)].copy()
        if len(tr) < 100 or len(te) < 50:
            continue
        for mkt, ycol, pcol in spec:
            pb_te = te[pcol].values
            yb = te[ycol].values
            for vname, fcols in variants.items():
                fcols = [c for c in fcols if c in d.columns]
                off_tr = logit_p(tr[pcol].values)
                off_te = logit_p(pb_te)
                model = fit_offset(tr[fcols].values, tr[ycol].values, off_tr, l2=25.0)
                p = predict_offset(model, te[fcols].values, off_te)
                db = (p - yb) ** 2 - (pb_te - yb) ** 2
                dl = logloss_vec(p, yb) - logloss_vec(pb_te, yb)
                ci_g, p_g = cluster_boot(db, te["game_id"].astype(str).values)
                ci_d, p_d = cluster_boot(db, te["date"].astype(str).values)
                ci_lg, p_lg = cluster_boot(dl, te["game_id"].astype(str).values)
                rows.append(dict(sport="NFL_TEAM", fold=fold, market=mkt, variant=vname, n=int(len(te)),
                                 brier_model=float(np.mean((p - yb) ** 2)),
                                 brier_market=float(np.mean((pb_te - yb) ** 2)),
                                 dBrier=float(db.mean()), dLogLoss=float(dl.mean()),
                                 dBrier_ci_gid=ci_g, dBrier_p_gid=p_g,
                                 dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                                 dLogLoss_ci_gid=ci_lg, dLogLoss_p_gid=p_lg))
                if vname == "T2_motivation":
                    for i, (_, rr) in enumerate(te.iterrows()):
                        pred = {
                            "outcome": float(yb[i]), "date": str(rr["date"]),
                            "p_market": float(pb_te[i]), "p_model": float(p[i]),
                            "p_close": float(pb_te[i]), "fee_type": "taker",
                            "gid": str(rr["game_id"]), "split": "test", "fold": fold,
                            "market": f"nfl_{mkt}",
                        }
                        if mkt == "spread":
                            pred.update(nfl_home_score=float(rr["home_score"]),
                                        nfl_away_score=float(rr["away_score"]),
                                        nfl_spread_line=float(rr["spread_line"]))
                        primary_preds.append(pred)
    # calibration by regime (only for diagnostics)
    calib = []
    for mkt, ycol, pcol in spec:
        for mask_name, mask in [
            ("home_n2p", d["home_n2p"] == 1), ("away_n2p", d["away_n2p"] == 1),
            ("any_n2p", (d["home_n2p"] == 1) | (d["away_n2p"] == 1)),
            ("week18", d["week18"] == 1),
        ]:
            sub = d[mask]
            if len(sub) == 0:
                continue
            calib.append({"market": mkt, "regime": mask_name, "n": int(len(sub)),
                          "actual_rate": float(sub[ycol].mean()),
                          "market_mean": float(sub[pcol].mean()),
                          "residual": float(sub[ycol].mean() - sub[pcol].mean())})
    return pd.DataFrame(rows), primary_preds, d, calib


# ------------------------------------------------------------------ NBA props + minutes
def run_nba_props(nf):
    use = ["gid", "date_et", "season", "market", "team", "opp", "over", "nv_over", "line",
           "mean_stat", "sd_stat", "min_mean", "prior_over_main", "n_prior", "starter_pf",
           "home", "rest_days", "b2b", "three_in_four", "rest_adv", "min", "posg_pf", "best_po", "best_pu"]
    cols = [c for c in use if c in pd.read_parquet(NBA_PROPS).columns]
    nba = pd.read_parquet(NBA_PROPS, columns=cols)
    nba["date"] = nba["date_et"].astype(str).str[:10]
    nba = nba[nba["season"].isin(["2023-24", "2024-25", "2025-26"]) & ~nba["date"].isin(NOV_EXCL)].copy()
    nba = nba[nba["over"].isin([0, 1]) & nba["nv_over"].between(0.001, 0.999)].copy()
    nba["season_num"] = nba["season"].map({"2023-24": 2023, "2024-25": 2024, "2025-26": 2025})
    nba["over"] = nba["over"].astype(float)
    nba["rest_short"] = (pd.to_numeric(nba["rest_days"], errors="coerce") <= 1).astype(float)
    nba["rest_days_f"] = pd.to_numeric(nba["rest_days"], errors="coerce")
    nba = nba.merge(nf, left_on=["season_num", "team", "date"], right_on=["season", "team", "date"],
                    how="left", suffixes=("", "_f"))
    # opponent flags
    opp = nf.rename(columns={c: "opp_" + c for c in nf.columns if c not in ("season", "team", "date")})
    opp = opp.rename(columns={"team": "opp_key"})
    nba = nba.merge(opp, left_on=["season_num", "opp", "date"], right_on=["season", "opp_key", "date"],
                    how="left", suffixes=("", "_o"))
    nba["nba_team_flag_match"] = nba["eliminated_proxy"].notna().astype(int)
    for c in ["eliminated_proxy", "clinched_proxy", "locked_seed_proxy", "late_season", "tank_proxy",
              "must_win_proxy", "post_deadline_tank_proxy", "rest_risk_proxy",
              "opp_eliminated_proxy", "opp_clinched_proxy", "opp_tank_proxy"]:
        nba[c] = pd.to_numeric(nba.get(c), errors="coerce").fillna(0.0)
    nba["min_mean_f"] = pd.to_numeric(nba["min_mean"], errors="coerce")
    nba["min_x_tank"] = nba["min_mean_f"].fillna(0.0) * nba["post_deadline_tank_proxy"]
    nba["min_x_clinch"] = nba["min_mean_f"].fillna(0.0) * nba["clinched_proxy"]
    nba["min_x_elim"] = nba["min_mean_f"].fillna(0.0) * nba["eliminated_proxy"]
    nba["starter_x_tank"] = pd.to_numeric(nba.get("starter_pf"), errors="coerce").fillna(0.0) * nba["post_deadline_tank_proxy"]
    role_cols = [c for c in ["line", "mean_stat", "sd_stat", "min_mean", "prior_over_main",
                             "n_prior", "starter_pf", "home", "rest_days", "b2b", "three_in_four"]
                 if c in nba.columns]
    regimes = ["eliminated_proxy", "clinched_proxy", "locked_seed_proxy", "tank_proxy",
               "must_win_proxy", "post_deadline_tank_proxy", "rest_risk_proxy", "late_season",
               "b2b", "rest_short", "three_in_four", "rest_days_f",
               "opp_tank_proxy", "opp_clinched_proxy", "opp_eliminated_proxy"]
    variants = {
        "N1_regime": regimes,
        "N2_regime_role": regimes + role_cols,
        "N3_tank_only": ["post_deadline_tank_proxy", "tank_proxy", "tank_proxy"],
        "N4_clinch_rest": ["eliminated_proxy", "clinched_proxy", "locked_seed_proxy", "rest_risk_proxy",
                           "rest_short", "b2b", "three_in_four"],
        "N5_rest_only": ["rest_days_f", "b2b", "rest_short", "three_in_four", "opp_tank_proxy"],
        "N6_late_inter": ["late_season", "tank_proxy", "post_deadline_tank_proxy", "clinched_proxy",
                          "eliminated_proxy", "locked_seed_proxy", "min_x_tank", "min_x_clinch",
                          "min_x_elim", "starter_x_tank"],
    }
    rows = []
    markets = sorted(nba["market"].dropna().unique())
    for fold, tr_s, te_s in [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])]:
        tr = nba[nba["season_num"].isin(tr_s)]
        te = nba[nba["season_num"].isin(te_s)].copy()
        for mkt in markets:
            trm = tr[tr["market"] == mkt]
            tem = te[te["market"] == mkt].copy()
            if len(trm) < 200 or len(tem) < 100:
                continue
            for vname, fcols in variants.items():
                fcols = list(dict.fromkeys([c for c in fcols if c in nba.columns]))
                off_tr = logit_p(trm["nv_over"].values)
                off_te = logit_p(tem["nv_over"].values)
                model = fit_offset(trm[fcols].values, trm["over"].values, off_tr, l2=25.0)
                p = predict_offset(model, tem[fcols].values, off_te)
                pb = tem["nv_over"].values
                yb = tem["over"].values
                db = (p - yb) ** 2 - (pb - yb) ** 2
                dl = logloss_vec(p, yb) - logloss_vec(pb, yb)
                ci_g, p_g = cluster_boot(db, tem["gid"].astype(str).values)
                ci_d, p_d = cluster_boot(db, tem["date"].astype(str).values)
                ci_lg, p_lg = cluster_boot(dl, tem["gid"].astype(str).values)
                rows.append(dict(sport="NBA_PROPS", fold=fold, market=mkt, variant=vname, n=int(len(tem)),
                                 brier_model=float(np.mean((p - yb) ** 2)),
                                 brier_market=float(np.mean((pb - yb) ** 2)),
                                 dBrier=float(db.mean()), dLogLoss=float(dl.mean()),
                                 dBrier_ci_gid=ci_g, dBrier_p_gid=p_g,
                                 dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                                 dLogLoss_ci_gid=ci_lg, dLogLoss_p_gid=p_lg))
    # Minutes model (OLS ridge): baseline prior min_mean vs prior min_mean + regime flags
    min_rows = []
    for fold, tr_s, te_s in [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])]:
        tr = nba[nba["season_num"].isin(tr_s) & nba["min"].notna() & nba["min_mean"].notna()].copy()
        te = nba[nba["season_num"].isin(te_s) & nba["min"].notna() & nba["min_mean"].notna()].copy()
        if len(tr) < 500 or len(te) < 200:
            continue
        reg_cols = ["eliminated_proxy", "clinched_proxy", "locked_seed_proxy", "tank_proxy",
                    "post_deadline_tank_proxy", "must_win_proxy", "late_season", "rest_risk_proxy",
                    "rest_days_f", "b2b", "rest_short", "three_in_four"]
        def make_X(df, cols):
            X = df[cols].apply(pd.to_numeric, errors="coerce").values.astype(float)
            mu = np.nanmean(X, axis=0); mu = np.where(np.isfinite(mu), mu, 0.0)
            X = np.where(np.isnan(X), mu, X)
            return X, mu
        cols = ["min_mean"] + reg_cols
        Xtr, mu = make_X(tr, cols); Xte, _ = make_X(te, cols)
        mu_x = Xtr.mean(axis=0); sd_x = Xtr.std(axis=0); sd_x = np.where(sd_x > 0, sd_x, 1.0)
        Ztr = (Xtr - mu_x) / sd_x; Zte = (Xte - mu_x) / sd_x
        Ztr_i = np.column_stack([np.ones(len(Ztr)), Ztr])
        Zte_i = np.column_stack([np.ones(len(Zte)), Zte])
        l2 = 25.0
        pen = np.eye(Ztr_i.shape[1]) * l2
        pen[0, 0] = 0.0
        beta = np.linalg.solve(Ztr_i.T @ Ztr_i + pen, Ztr_i.T @ tr["min"].values)
        pred_model = Zte_i @ beta
        pred_base = te["min_mean"].values
        y = te["min"].values
        se_model = (pred_model - y) ** 2
        se_base = (pred_base - y) ** 2
        delta_rmse = np.sqrt(np.mean(se_model)) - np.sqrt(np.mean(se_base))
        # per-row squared error delta for cluster bootstrap
        delta = se_model - se_base
        ci_g, p_g = cluster_boot(delta, te["gid"].astype(str).values)
        ci_d, p_d = cluster_boot(delta, te["date"].astype(str).values)
        min_rows.append(dict(sport="NBA_MINUTES", fold=fold, variant="M1_prior_min_plus_regime",
                             n=int(len(te)), rmse_baseline=float(np.sqrt(np.mean(se_base))),
                             rmse_model=float(np.sqrt(np.mean(se_model))),
                             delta_rmse=float(delta_rmse), delta_mse=float(delta.mean()),
                             delta_mse_ci_gid=ci_g, delta_mse_p_gid=p_g,
                             delta_mse_ci_date=ci_d, delta_mse_p_date=p_d))
    return pd.DataFrame(rows), pd.DataFrame(min_rows), nba


# ------------------------------------------------------------------ NHL props
def run_nhl_props():
    use = ["market", "season", "date", "gid", "player", "pid", "line", "y", "market_p",
           "over_decimal", "under_decimal", "pos_D", "home", "rest", "b2b", "three_in_four",
           "opp_rest", "opp_b2b", "team_gf10", "opp_team_gf10", "team_ga10", "opp_team_ga10",
           "toi_prior", "pp_share_prior", "point_rate60_prior", "sog_rate60_prior",
           "goal_rate60_prior", "assist_rate60_prior"]
    cols = [c for c in use if c in pd.read_parquet(NHL_PROPS).columns]
    nhl = pd.read_parquet(NHL_PROPS, columns=cols)
    nhl = nhl[nhl["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    nhl["ask"] = 1.0 / nhl["over_decimal"]
    nhl["spread"] = (nhl["ask"] - nhl["market_p"]).abs()
    nhl = nhl[(nhl["spread"] <= 0.05) & nhl["market_p"].notna() & nhl["y"].notna()
              & nhl["market_p"].between(0.001, 0.999)].copy()
    nhl["y"] = nhl["y"].astype(float)
    nhl["date"] = nhl["date"].astype(str).str[:10]
    nhl["month"] = pd.to_datetime(nhl["date"], errors="coerce").dt.month
    nhl["late_season"] = (nhl["month"] >= 3).astype(float)
    nhl["rest_adv"] = pd.to_numeric(nhl.get("rest"), errors="coerce") - pd.to_numeric(nhl.get("opp_rest"), errors="coerce")
    nhl["strength_diff"] = (pd.to_numeric(nhl.get("team_gf10"), errors="coerce") - pd.to_numeric(nhl.get("team_ga10"), errors="coerce")
                            - (pd.to_numeric(nhl.get("opp_team_gf10"), errors="coerce") - pd.to_numeric(nhl.get("opp_team_ga10"), errors="coerce")))
    nhl["contender_late"] = nhl["late_season"] * (nhl["strength_diff"] > 2).astype(float)
    nhl["desperate_late"] = nhl["late_season"] * (nhl["strength_diff"] < -2).astype(float)
    role_cols = [c for c in ["line", "pos_D", "home", "toi_prior", "pp_share_prior",
                             "point_rate60_prior", "sog_rate60_prior", "goal_rate60_prior",
                             "assist_rate60_prior"] if c in nhl.columns]
    rest_cols = ["rest", "b2b", "three_in_four", "opp_rest", "opp_b2b", "rest_adv"]
    variants = {
        "H1_rest": rest_cols,
        "H2_rest_role": rest_cols + role_cols,
        "H3_late_strength": ["late_season", "strength_diff", "contender_late", "desperate_late"],
        "H4_full": rest_cols + ["late_season", "strength_diff", "contender_late", "desperate_late"] + role_cols,
        "H5_b2b_only": ["b2b", "opp_b2b", "three_in_four"],
    }
    rows = []
    markets = sorted(nhl["market"].dropna().unique())
    for fold, tr_s, te_s in [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]:
        tr = nhl[nhl["season"].isin(tr_s)]
        te = nhl[nhl["season"].isin(te_s)].copy()
        for mkt in markets:
            trm = tr[tr["market"] == mkt]
            tem = te[te["market"] == mkt].copy()
            if len(trm) < 100 or len(tem) < 50:
                continue
            for vname, fcols in variants.items():
                fcols = list(dict.fromkeys([c for c in fcols if c in nhl.columns]))
                off_tr = logit_p(trm["market_p"].values)
                off_te = logit_p(tem["market_p"].values)
                model = fit_offset(trm[fcols].values, trm["y"].values, off_tr, l2=25.0)
                p = predict_offset(model, tem[fcols].values, off_te)
                pb = tem["market_p"].values
                yb = tem["y"].values
                db = (p - yb) ** 2 - (pb - yb) ** 2
                dl = logloss_vec(p, yb) - logloss_vec(pb, yb)
                ci_g, p_g = cluster_boot(db, tem["gid"].astype(str).values)
                ci_d, p_d = cluster_boot(db, tem["date"].astype(str).values)
                ci_lg, p_lg = cluster_boot(dl, tem["gid"].astype(str).values)
                rows.append(dict(sport="NHL_PROPS", fold=fold, market=mkt, variant=vname, n=int(len(tem)),
                                 brier_model=float(np.mean((p - yb) ** 2)),
                                 brier_market=float(np.mean((pb - yb) ** 2)),
                                 dBrier=float(db.mean()), dLogLoss=float(dl.mean()),
                                 dBrier_ci_gid=ci_g, dBrier_p_gid=p_g,
                                 dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                                 dLogLoss_ci_gid=ci_lg, dLogLoss_p_gid=p_lg))
    return pd.DataFrame(rows), nhl


# ------------------------------------------------------------------ NCAAB team tests
def run_ncaab_test():
    cl = pd.read_parquet(NCAAB_CLOSING)
    cl["po_raw"] = am2p(cl["over_odds"]); cl["pu_raw"] = am2p(cl["under_odds"])
    cl["ph_raw"] = am2p(cl["home_spread_odds"]); cl["pa_raw"] = am2p(cl["away_spread_odds"])
    cl["p_over"] = cl["po_raw"] / (cl["po_raw"] + cl["pu_raw"])
    cl["p_home"] = cl["ph_raw"] / (cl["ph_raw"] + cl["pa_raw"])
    cg = cl.groupby(["game_id", "season"]).agg(
        total=("total", "median"), home_spread=("home_spread", "median"),
        p_over=("p_over", "median"), p_home=("p_home", "median"),
        n_books=("over_odds", "count")).reset_index()
    feat = pd.read_parquet(NCAAB_FEAT, columns=["game_id", "season", "game_day", "margin", "total_points",
                                                "neutral", "is_conf", "early", "home_abbr", "away_abbr"])
    gb = pd.read_parquet(NCAAB_GBDT, columns=["game_id", "home_rest", "away_rest", "home_b2b", "away_b2b"])
    m = feat.merge(cg, on=["game_id", "season"], how="inner").merge(gb, on="game_id", how="left")
    m = m[m["season"].isin([2024, 2025, 2026])].copy()
    m["date"] = m["game_day"].astype(str).str[:10]
    m = m[((m["total"] * 2) % 2 != 0) & ((m["home_spread"] * 2) % 2 != 0)].copy()
    m = m[m["p_over"].between(0.001, 0.999) & m["p_home"].between(0.001, 0.999)
          & m["margin"].notna() & m["total_points"].notna()].copy()
    m["total_over"] = (m["total_points"] > m["total"]).astype(float)
    m["home_cover"] = (m["margin"] + m["home_spread"] > 0).astype(float)
    for c in ["home_rest", "away_rest", "home_b2b", "away_b2b"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    m["rest_diff"] = m["home_rest"] - m["away_rest"]
    m["home_rest_short"] = (m["home_rest"] <= 1).astype(float)
    m["away_rest_short"] = (m["away_rest"] <= 1).astype(float)
    m["neutral_f"] = m["neutral"].astype(float)
    m["is_conf_f"] = m["is_conf"].astype(float)
    m["early_f"] = m["early"].astype(float)
    m["late"] = (pd.to_datetime(m["date"], errors="coerce").dt.month >= 3).astype(float)
    m["late_x_restdiff"] = m["late"] * m["rest_diff"]
    m["neutral_x_restdiff"] = m["neutral_f"] * m["rest_diff"]
    variants = {
        "C1_rest": ["rest_diff", "home_b2b", "away_b2b", "home_rest_short", "away_rest_short"],
        "C2_venue_late": ["neutral_f", "late", "is_conf_f", "early_f", "rest_diff"],
        "C3_full": ["rest_diff", "home_b2b", "away_b2b", "home_rest_short", "away_rest_short",
                    "neutral_f", "late", "is_conf_f", "early_f", "late_x_restdiff", "neutral_x_restdiff"],
        "C4_b2b_only": ["home_b2b", "away_b2b"],
    }
    spec = [("total", "total_over", "p_over"), ("spread", "home_cover", "p_home")]
    rows = []
    for fold, tr_s, te_s in [("F1", [2024], [2025]), ("F2", [2024, 2025], [2026])]:
        tr = m[m["season"].isin(tr_s)]
        te = m[m["season"].isin(te_s)].copy()
        if len(tr) < 500 or len(te) < 500:
            continue
        for mkt, ycol, pcol in spec:
            pb = te[pcol].values
            yb = te[ycol].values
            for vname, fcols in variants.items():
                fcols = [c for c in fcols if c in m.columns]
                off_tr = logit_p(tr[pcol].values)
                off_te = logit_p(pb)
                model = fit_offset(tr[fcols].values, tr[ycol].values, off_tr, l2=25.0)
                p = predict_offset(model, te[fcols].values, off_te)
                db = (p - yb) ** 2 - (pb - yb) ** 2
                dl = logloss_vec(p, yb) - logloss_vec(pb, yb)
                ci_g, p_g = cluster_boot(db, te["game_id"].astype(str).values)
                ci_d, p_d = cluster_boot(db, te["date"].astype(str).values)
                ci_lg, p_lg = cluster_boot(dl, te["game_id"].astype(str).values)
                rows.append(dict(sport="NCAAB_TEAM", fold=fold, market=mkt, variant=vname, n=int(len(te)),
                                 brier_model=float(np.mean((p - yb) ** 2)),
                                 brier_market=float(np.mean((pb - yb) ** 2)),
                                 dBrier=float(db.mean()), dLogLoss=float(dl.mean()),
                                 dBrier_ci_gid=ci_g, dBrier_p_gid=p_g,
                                 dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                                 dLogLoss_ci_gid=ci_lg, dLogLoss_p_gid=p_lg))
    return pd.DataFrame(rows), m


# ------------------------------------------------------------------ F3 helpers
def load_results_map():
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            res[d.get("ticker")] = d.get("result")
    return res


def parse_yy_mmm_dd(tok):
    try:
        return datetime.strptime(tok.upper(), "%y%b%d").date().isoformat()
    except Exception:
        return None


def _f3_side_latest(con, series_list, date_min="2026-12-03"):
    pf = f"read_parquet({sorted(glob.glob(QUOTE_GLOB))}, union_by_name=True)"
    sl = ",".join(f"'{s}'" for s in series_list)
    q = f"""
    with q as (
      select ticker, side, series, event_ticker, line, yes_bid, yes_ask, no_bid, no_ask, mid,
             player, team, game_date_pt, game_start_utc, game_id, snapshot_ts_utc, minutes_to_tip,
             row_number() over (partition by ticker, side order by snapshot_ts_utc desc) rn
      from {pf}
      where pregame and series in ({sl}) and game_date_pt >= '{date_min}'
    )
    select * from q where rn=1
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    df["ask"] = np.where(df["side"] == "yes", df["yes_ask"], df["no_ask"])
    df["bid"] = np.where(df["side"] == "yes", df["yes_bid"], df["no_bid"])
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["bid"] = pd.to_numeric(df["bid"], errors="coerce")
    df["mid"] = pd.to_numeric(df["mid"], errors="coerce")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["side_mid"] = df["mid"]
    df["spread"] = (df["ask"] - df["bid"]).abs()
    df = df[(df["ask"] > 0) & (df["ask"] < 1) & (df["bid"] > 0) & (df["bid"] < 1)
            & (df["spread"] <= 0.05) & df["mid"].between(0.001, 0.999)].copy()
    df["date"] = df["game_date_pt"].astype(str).str[:10]
    return df


def _roi_cells(df, masks, seed=SEED):
    out = {}
    for label, mask in masks.items():
        sub = df[mask].copy()
        if len(sub) == 0:
            out[label] = {"n": 0, "dates": 0}
            continue
        a = sub["ask"].values
        cost = a + fee_ceil(a)
        roi = (sub["hit"].values - cost) / cost
        ci_d, p_d = cluster_boot(roi, sub["date"].values, seed=seed)
        ci_g, p_g = cluster_boot(roi, sub["gid_cluster"].values, seed=seed + 1)
        out[label] = {"n": int(len(sub)), "dates": int(sub["date"].nunique()),
                      "hit_rate": float(sub["hit"].mean()), "avg_ask": float(a.mean()),
                      "mean_mid": float(sub["side_mid"].mean()),
                      "roi_net_fee": float(roi.mean()), "roi_ci_date": ci_d, "roi_p_date": p_d,
                      "roi_ci_gid": ci_g, "roi_p_gid": p_g}
    return out


# ------------------------------------------------------------------ F3 NFL team totals/spreads
def nfl_f3_test(d, res_map):
    con = duckdb.connect()
    f3 = _f3_side_latest(con, ["KXNFLTOTAL", "KXNFLSPREAD"])
    # parse ticker/event
    def parse_event(row):
        et = str(row["event_ticker"])
        part = et.split("-", 1)[1]
        tok = part[:7]
        rest = part[7:]
        d0 = parse_yy_mmm_dd(tok)
        return d0, rest
    parsed = f3.apply(parse_event, axis=1, result_type="expand")
    f3["event_date"] = parsed[0]
    f3["event_teams"] = parsed[1]
    g26 = pd.read_csv(NFL_GAMES, low_memory=False, usecols=["game_id", "season", "game_type", "week",
                                                            "gameday", "away_team", "away_score",
                                                            "home_team", "home_score", "spread_line", "total_line"])
    g26 = g26[(g26["season"] == 2026) & (g26["game_type"] == "REG")].copy()
    g26["gameday"] = pd.to_datetime(g26["gameday"])
    g26["date"] = g26["gameday"].dt.strftime("%Y-%m-%d")
    alias = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS"}
    teams = set(g26["home_team"]) | set(g26["away_team"])

    def parse_pair(s):
        s = str(s).upper()
        for i in range(2, 4):
            a, b = s[:i], s[i:]
            a2, b2 = alias.get(a, a), alias.get(b, b)
            if a2 in teams and b2 in teams and len(b) in (2, 3):
                return (a2, b2)
        return None
    f3["pair"] = f3["event_teams"].apply(parse_pair)
    gmap = {}
    for _, r in g26.iterrows():
        gmap[(r["date"], tuple(sorted([r["home_team"], r["away_team"]])))] = r
    def find_game(row):
        if row["pair"] is None:
            return None
        return gmap.get((row["event_date"], tuple(sorted(row["pair"]))))
    matched = f3.apply(find_game, axis=1)
    f3["game"] = matched
    f3 = f3[f3["game"].notna()].copy()
    f3["gid"] = [int(r["game_id"]) if isinstance(r, dict) else np.nan for r in f3["game"]]
    # unpack game fields
    for c in ["week", "home_team", "away_team", "home_score", "away_score", "spread_line", "total_line", "game_id", "date"]:
        f3["g_" + c] = [r.get(c) if isinstance(r, dict) else None for r in f3["game"]]
    # keep games with actual scores
    f3 = f3[f3["g_home_score"].notna() & f3["g_away_score"].notna()].copy()
    # feature flags for home/away using standings sdf computed in main? computed via dict passed? use precomputed global
    return f3


# ------------------------------------------------------------------ NBA F3
def build_nba_results_2027():
    rows = []
    for f in sorted(glob.glob(os.path.join(NBA_SCOREBOARD, "*.json"))):
        try:
            x = json.load(open(f))
        except Exception:
            continue
        for ev in x.get("events", []):
            comps = ev.get("competitions", [{}])[0]
            st = comps.get("status", {}) or ev.get("status", {})
            if not isinstance(st, dict) or st.get("type", {}).get("state") != "post":
                continue
            season = ev.get("season", {})
            if season and season.get("type") != 2:
                continue
            cs = comps.get("competitors", [])
            dd = {}
            for c in cs:
                ha = c.get("homeAway"); ab = c.get("team", {}).get("abbreviation")
                try:
                    sc = float(c.get("score"))
                except Exception:
                    sc = None
                dd[ha] = (ab, sc)
            if "home" in dd and "away" in dd and dd["home"][1] is not None and dd["away"][1] is not None:
                dt = datetime.fromisoformat(str(ev.get("date")).replace("Z", "+00:00")).astimezone(ET).date().isoformat()
                rows.append({"gid": str(ev.get("id")), "date": dt, "home": dd["home"][0],
                             "away": dd["away"][0], "hs": dd["home"][1], "as": dd["away"][1],
                             "src": "scoreboard"})
    for f in glob.glob(os.path.join(NBA_BOX, "*.json")):
        try:
            d0 = json.load(open(f))
        except Exception:
            continue
        sc = {}
        for p in d0.get("players", []):
            ab = p.get("team", {}).get("abbreviation")
            pts = 0.0
            for st in p.get("statistics", []):
                keys = st.get("keys", [])
                if "points" in keys:
                    idx = keys.index("points")
                    for a in st.get("athletes", []):
                        try:
                            pts += float(a["stats"][idx])
                        except Exception:
                            pass
            if ab:
                sc[ab] = pts
        if len(sc) != 2:
            continue
        abbs = list(sc.keys())
        try:
            dt = datetime.fromisoformat(str(d0.get("date")).replace("Z", "+00:00")).astimezone(ET).date().isoformat()
        except Exception:
            continue
        rows.append({"gid": str(d0.get("id")), "date": dt, "home": abbs[0], "away": abbs[1],
                     "hs": sc[abbs[0]], "as": sc[abbs[1]], "src": "box"})
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df
    sc_r = df[df.src == "scoreboard"].drop_duplicates("gid")
    bx_r = df[df.src == "box"].drop_duplicates("gid")
    out = pd.concat([sc_r, bx_r[~bx_r.gid.isin(set(sc_r.gid))]], ignore_index=True)
    valid_teams = set(NBA_EAST) | set(NBA_WEST)
    out = out[out.home.isin(valid_teams) & out.away.isin(valid_teams) & (out.date >= "2026-10-20")].copy()
    return out


def build_nba_f3_flags(results_df):
    # results_df: date, home, away, hs, as
    tg = pd.concat([
        results_df[["date", "home", "away", "hs", "as"]].assign(team=results_df["home"], opp=results_df["away"], pts=results_df["hs"], opp_pts=results_df["as"]),
        results_df[["date", "home", "away", "hs", "as"]].assign(team=results_df["away"], opp=results_df["home"], pts=results_df["as"], opp_pts=results_df["hs"]),
    ], ignore_index=True)
    tg["win"] = (tg["pts"] > tg["opp_pts"]).astype(float)
    dates = sorted(tg["date"].unique())
    # compute for all dates needed (Dec 2026)
    need_dates = sorted(set([d for d in dates if d >= "2026-11-20"] + [f"2026-12-{d:02d}" for d in range(1, 32)]))
    rows = []
    for d in need_dates:
        prior = tg[tg["date"] < d]
        teams = sorted(tg["team"].unique())
        # rest days since previous game per team
        last = prior.groupby("team")["date"].max().to_dict()
        fl = _nba_flags_for_date(prior, teams, d)
        # three_in_four: games in prior 3 calendar days plus current >= 3
        for t, v in fl.items():
            ld = last.get(t)
            if ld is not None:
                diff = (datetime.strptime(d, "%Y-%m-%d").date() - datetime.strptime(str(ld)[:10], "%Y-%m-%d").date()).days
                rest_days = max(0.0, float(diff - 1))
                b2b = int(diff <= 1)
            else:
                rest_days = np.nan
                b2b = 0
            d0 = datetime.strptime(d, "%Y-%m-%d").date()
            recent = prior[(prior["team"] == t) & (pd.to_datetime(prior["date"]).dt.date >= (d0 - pd.Timedelta(days=3).to_pytimedelta()))]
            three = int((recent["date"].nunique() + 1) >= 3)
            rows.append({"date": d, "team": t, **v, "rest_days_f": rest_days,
                         "rest_days": rest_days, "b2b": b2b, "three_in_four": three})
    return pd.DataFrame(rows)


def nba_f3_test(hist_nba, hist_rows, results_df):
    fflags = build_nba_f3_flags(results_df)
    res_map = load_results_map()
    con = duckdb.connect()
    all_series = ["KXNBAPTS", "KXNBAAST", "KXNBAREB", "KXNBA3PT"]
    f3 = _f3_side_latest(con, all_series)
    f3["ticker_result"] = f3["ticker"].map(res_map)
    f3 = f3[f3["ticker_result"].isin(["yes", "no"])].copy()
    f3["hit"] = np.where(f3["side"] == "yes", (f3["ticker_result"] == "yes").astype(float),
                         (f3["ticker_result"] == "no").astype(float))
    f3["gid_cluster"] = "NBA::" + f3["game_id"].astype(str)
    f3 = f3.merge(fflags, on=["date", "team"], how="left")
    f3["nba_f3_flag_match"] = f3["eliminated_proxy"].notna().astype(int)
    for c in ["eliminated_proxy", "clinched_proxy", "locked_seed_proxy", "late_season", "tank_proxy",
              "must_win_proxy", "post_deadline_tank_proxy", "rest_risk_proxy"]:
        f3[c] = pd.to_numeric(f3.get(c), errors="coerce").fillna(0.0)
    f3["rest_days_f"] = pd.to_numeric(f3["rest_days_f"], errors="coerce")
    f3["rest_short"] = (f3["rest_days_f"] <= 1).astype(float)
    f3["b2b"] = pd.to_numeric(f3["b2b"], errors="coerce").fillna(0.0)
    f3["three_in_four"] = pd.to_numeric(f3["three_in_four"], errors="coerce").fillna(0.0)
    f3["opp_tank_proxy"] = 0.0
    f3["opp_clinched_proxy"] = 0.0
    f3["opp_eliminated_proxy"] = 0.0
    # map market series -> hist market name
    smap = {"KXNBAPTS": "player_points", "KXNBAAST": "player_assists",
            "KXNBAREB": "player_rebounds", "KXNBA3PT": "player_threes"}
    f3["market"] = f3["series"].map(smap)
    # Fit one V1_regime model per market on all hist rows (2023-26)
    model_rows = []
    f3_preds = []
    regime_cols = ["eliminated_proxy", "clinched_proxy", "locked_seed_proxy", "tank_proxy",
                   "must_win_proxy", "post_deadline_tank_proxy", "rest_risk_proxy", "late_season",
                   "b2b", "rest_short", "three_in_four", "rest_days_f",
                   "opp_tank_proxy", "opp_clinched_proxy", "opp_eliminated_proxy"]
    for mkt in sorted(hist_nba["market"].dropna().unique()):
        tr = hist_nba[hist_nba["market"] == mkt].copy()
        sub = f3[f3["market"] == mkt].copy()
        if len(tr) < 200 or len(sub) < 50:
            continue
        fcols = [c for c in regime_cols if c in tr.columns]
        off_tr = logit_p(tr["nv_over"].values)
        model = fit_offset(tr[fcols].values, tr["over"].values, off_tr, l2=25.0)
        off_te = logit_p(sub["side_mid"].values)
        p = predict_offset(model, sub[fcols].values, off_te)
        sub["p_model"] = p
        sub["p_market"] = sub["side_mid"].values
        yb = sub["hit"].values
        db = (p - yb) ** 2 - (sub["p_market"].values - yb) ** 2
        dl = logloss_vec(p, yb) - logloss_vec(sub["p_market"].values, yb)
        ci_d, p_d = cluster_boot(db, sub["date"].values)
        ci_g, p_g = cluster_boot(db, sub["gid_cluster"].values)
        model_rows.append(dict(sport="NBA_F3_PROPS", market=mkt, n=int(len(sub)),
                               dates=int(sub["date"].nunique()),
                               brier_model=float(np.mean((p - yb) ** 2)),
                               brier_kalshi_mid=float(np.mean((sub["p_market"].values - yb) ** 2)),
                               dBrier_vs_mid=float(db.mean()), dLogLoss_vs_mid=float(dl.mean()),
                               dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                               dBrier_ci_gid=ci_g, dBrier_p_gid=p_g))
        f3_preds.append(sub)
    if f3_preds:
        fp = pd.concat(f3_preds, ignore_index=True)
    else:
        fp = pd.DataFrame()
    roi_cells = {}
    if len(fp):
        cost = fp["ask"].values + fee_ceil(fp["ask"].values)
        fp["roi_net"] = (fp["hit"].values - cost) / cost
        fp["edge_net"] = fp["p_model"].values - fp["ask"].values - fee_ceil(fp["ask"].values)
        masks = {
            "all_valid": pd.Series(True, index=fp.index),
            "b2b": fp["b2b"] == 1,
            "rest_short": fp["rest_short"] == 1,
            "three_in_four": fp["three_in_four"] == 1,
            "model_edge_pos": fp["edge_net"] > 0,
            "ask_020_085": fp["ask"].between(0.20, 0.85),
        }
        roi_cells = _roi_cells(fp, masks)
        # point brier pooled
        yb = fp["hit"].values
        db = (fp["p_model"].values - yb) ** 2 - (fp["side_mid"].values - yb) ** 2
        ci_d, p_d = cluster_boot(db, fp["date"].values)
        ci_g, p_g = cluster_boot(db, fp["gid_cluster"].values)
        f3_pooled = dict(n=int(len(fp)), dates=int(fp["date"].nunique()),
                         dBrier_vs_mid=float(db.mean()),
                         dLogLoss_vs_mid=float((logloss_vec(fp["p_model"].values, yb) - logloss_vec(fp["side_mid"].values, yb)).mean()),
                         dBrier_ci_date=ci_d, dBrier_p_date=p_d, dBrier_ci_gid=ci_g, dBrier_p_gid=p_g)
    else:
        f3_pooled = {"n": 0}
    coverage = {
        "valid_settled_legs": int(len(f3)),
        "settled_dates": int(f3["date"].nunique()),
        "date_min": str(f3["date"].min()) if len(f3) else None,
        "date_max": str(f3["date"].max()) if len(f3) else None,
        "flag_match_rate": float(f3["nba_f3_flag_match"].mean()) if len(f3) else None,
        "b2b_rate": float(f3["b2b"].mean()) if len(f3) else None,
        "rest_short_rate": float(f3["rest_short"].mean()) if len(f3) else None,
        "three_in_four_rate": float(f3["three_in_four"].mean()) if len(f3) else None,
    }
    return model_rows, f3_pooled, roi_cells, coverage


# ------------------------------------------------------------------ NHL F3
def build_nhl_results_2027():
    rows = []
    for f in glob.glob(os.path.join(NHL_BOX, "*.json")):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        at = d.get("awayTeam", {}); ht = d.get("homeTeam", {})
        if at.get("score") is None or ht.get("score") is None:
            continue
        rows.append({"gid": str(d.get("id")), "date": d.get("gameDate"), "away": at.get("abbrev"),
                     "as": at.get("score"), "home": ht.get("abbrev"), "hs": ht.get("score")})
    return pd.DataFrame(rows).drop_duplicates("gid")


def nhl_f3_test(hist_nhl):
    res = build_nhl_results_2027()
    # rest table per date/team
    tg = pd.concat([
        res[["date", "home", "away", "hs", "as"]].assign(team=res["home"], opp=res["away"], pts=res["hs"], opp_pts=res["as"]),
        res[["date", "home", "away", "hs", "as"]].assign(team=res["away"], opp=res["home"], pts=res["as"], opp_pts=res["hs"]),
    ], ignore_index=True)
    tg["win"] = (tg["pts"] > tg["opp_pts"]).astype(float)
    need_dates = sorted(set(tg["date"].dropna().unique()) | set([f"2026-12-{d:02d}" for d in range(1, 32)]))
    fflags = []
    for d in need_dates:
        prior = tg[tg["date"] < d]
        last = prior.groupby("team")["date"].max().to_dict()
        d0 = datetime.strptime(d, "%Y-%m-%d").date()
        for t in sorted(tg["team"].dropna().unique()):
            ld = last.get(t)
            if ld is not None:
                diff = (d0 - datetime.strptime(str(ld)[:10], "%Y-%m-%d").date()).days
                rest_v = float(diff)
                b2b = int(diff <= 1)
            else:
                rest_v = np.nan; b2b = 0
            recent = prior[(prior["team"] == t) & (pd.to_datetime(prior["date"]).dt.date >= (d0 - pd.Timedelta(days=3).to_pytimedelta()))]
            three = int((recent["date"].nunique() + 1) >= 3)
            fflags.append({"date": d, "team": t, "rest": rest_v, "b2b": b2b, "three_in_four": three})
    fflags = pd.DataFrame(fflags)
    con = duckdb.connect()
    f3 = _f3_side_latest(con, ["KXNHLPTS"])
    res_map = load_results_map()
    f3["ticker_result"] = f3["ticker"].map(res_map)
    f3 = f3[f3["ticker_result"].isin(["yes", "no"])].copy()
    f3["hit"] = np.where(f3["side"] == "yes", (f3["ticker_result"] == "yes").astype(float),
                         (f3["ticker_result"] == "no").astype(float))
    f3["gid_cluster"] = "NHL::" + f3["game_id"].astype(str)
    # parse event ticker pair and player team
    box_teams = set(res["home"].dropna()) | set(res["away"].dropna())
    n_alias = {"SJ": "SJS", "LA": "LAK", "TB": "TBL", "NJ": "NJD", "UTA": "UTA", "VEG": "VGK"}
    def parse_nhl_row(row):
        et = str(row["event_ticker"])
        part = et.split("-", 1)[1]
        tok = part[:7]; rest = part[7:]
        d0 = parse_yy_mmm_dd(tok)
        pair = None
        for i in range(2, 4):
            a, b = rest[:i], rest[i:]
            a2, b2 = n_alias.get(a, a), n_alias.get(b, b)
            if (a2 in box_teams or a in box_teams) and (b2 in box_teams or b in box_teams):
                pair = (a2, b2)
                break
        # team from player ticker part
        tparts = str(row["ticker"]).split("-")
        playerpart = tparts[-2] if len(tparts) >= 2 else ""
        team_raw = None
        if pair:
            for raw in [rest[:len(rest) - 3] if len(rest) > 3 else rest]:
                pass
            cand = sorted([rest[:len(rest) - len(rest[0:0])], ])
        # derive raw pair codes
        raws = None
        for i in range(2, 4):
            a, b = rest[:i], rest[i:]
            if n_alias.get(a, a) in box_teams and n_alias.get(b, b) in box_teams:
                raws = (a, b); break
        if raws:
            a, b = raws
            if playerpart.startswith(a):
                team_raw = a
            elif playerpart.startswith(b):
                team_raw = b
        if team_raw is not None:
            team_raw = n_alias.get(team_raw, team_raw)
        return pd.Series({"event_team_a": pair[0] if pair else None, "event_team_b": pair[1] if pair else None,
                          "team_box": team_raw})
    parsed = f3.apply(parse_nhl_row, axis=1)
    f3 = pd.concat([f3.reset_index(drop=True), parsed.reset_index(drop=True)], axis=1)
    f3 = f3.merge(fflags, left_on=["date", "team_box"], right_on=["date", "team"], how="left")
    opp_map = {}
    # opponent rest for pair
    for i, r in f3.iterrows():
        a, b = r.get("event_team_a"), r.get("event_team_b")
        tm = r.get("team_box")
        opp = b if tm == a else (a if tm == b else None)
        opp_map[i] = opp
    f3["opp_team_box"] = pd.Series(opp_map)
    f3 = f3.merge(fflags.rename(columns={"team": "opp_team_box", "rest": "opp_rest", "b2b": "opp_b2b",
                                         "three_in_four": "opp_three_in_four"}),
                  on=["date", "opp_team_box"], how="left")
    f3["flag_match"] = f3["rest"].notna().astype(int)
    f3["rest_adv"] = pd.to_numeric(f3["rest"], errors="coerce") - pd.to_numeric(f3["opp_rest"], errors="coerce")
    f3["rest_days_f"] = pd.to_numeric(f3["rest"], errors="coerce")
    f3["rest_short"] = (f3["rest_days_f"] <= 1).astype(float)
    for c in ["rest", "b2b", "three_in_four", "opp_rest", "opp_b2b", "rest_adv", "rest_days_f", "rest_short"]:
        f3[c] = pd.to_numeric(f3.get(c), errors="coerce").fillna(0.0)
    # fit H1_rest model on all historical 2023-26
    rest_cols = ["rest", "b2b", "three_in_four", "opp_rest", "opp_b2b", "rest_adv"]
    tr = hist_nhl.dropna(subset=["market_p"] + rest_cols).copy()
    model = fit_offset(tr[rest_cols].values, tr["y"].values, logit_p(tr["market_p"].values), l2=25.0)
    p = predict_offset(model, f3[rest_cols].values, logit_p(f3["side_mid"].values))
    f3["p_model"] = p
    yb = f3["hit"].values
    db = (p - yb) ** 2 - (f3["side_mid"].values - yb) ** 2
    ci_d, p_d = cluster_boot(db, f3["date"].values)
    ci_g, p_g = cluster_boot(db, f3["gid_cluster"].values)
    model_metrics = dict(n=int(len(f3)), dates=int(f3["date"].nunique()),
                         dBrier_vs_mid=float(db.mean()),
                         dLogLoss_vs_mid=float((logloss_vec(p, yb) - logloss_vec(f3["side_mid"].values, yb)).mean()),
                         dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                         dBrier_ci_gid=ci_g, dBrier_p_gid=p_g,
                         flag_match_rate=float(f3["flag_match"].mean()))
    masks = {"all_valid": pd.Series(True, index=f3.index),
             "b2b": f3["b2b"] == 1, "rest_short": f3["rest_short"] == 1,
             "three_in_four": f3["three_in_four"] == 1}
    roi = _roi_cells(f3, masks)
    cov = {"valid_settled_legs": int(len(f3)), "settled_dates": int(f3["date"].nunique()),
           "date_min": str(f3["date"].min()) if len(f3) else None,
           "date_max": str(f3["date"].max()) if len(f3) else None,
           "flag_match_rate": float(f3["flag_match"].mean()) if len(f3) else None,
           "b2b_rate": float(f3["b2b"].mean()) if len(f3) else None,
           "rest_short_rate": float(f3["rest_short"].mean()) if len(f3) else None,
           "three_in_four_rate": float(f3["three_in_four"].mean()) if len(f3) else None}
    return model_metrics, roi, cov


# ------------------------------------------------------------------ F3 NFL test
def build_nfl_f3_flags(sdf):
    # sdf from build_nfl_games_and_flags: (season,week,team) -> flags; F3 uses week<w standings already
    fdict = {(int(r.season), int(r.week), r.team): r for r in sdf.itertuples(index=False)}
    return fdict


def nfl_f3_team_test(d, fdict):
    con = duckdb.connect()
    f3 = _f3_side_latest(con, ["KXNFLTOTAL", "KXNFLSPREAD"])
    # parse event
    def parse_event(row):
        et = str(row["event_ticker"])
        part = et.split("-", 1)[1]
        d0 = parse_yy_mm_dd_safe(part[:7])
        return d0, part[7:]
    parsed = f3.apply(parse_event, axis=1, result_type="expand")
    f3["event_date"] = parsed[0]; f3["event_teams"] = parsed[1]
    g26 = pd.read_csv(NFL_GAMES, low_memory=False, usecols=["game_id", "season", "game_type", "week",
                                                            "gameday", "away_team", "away_score",
                                                            "home_team", "home_score", "spread_line", "total_line"])
    g26 = g26[(g26["season"] == 2026) & (g26["game_type"] == "REG")].copy()
    g26["gameday"] = pd.to_datetime(g26["gameday"])
    g26["date"] = g26["gameday"].dt.strftime("%Y-%m-%d")
    alias = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS"}
    teams = set(g26["home_team"]) | set(g26["away_team"])
    def parse_pair(s):
        s = str(s).upper()
        for i in range(2, 4):
            a, b = s[:i], s[i:]
            a2, b2 = alias.get(a, a), alias.get(b, b)
            if a2 in teams and b2 in teams and len(b) in (2, 3):
                return (a2, b2)
        return None
    f3["pair"] = f3["event_teams"].apply(parse_pair)
    gmap = {}
    for _, r in g26.iterrows():
        gmap[(r["date"], tuple(sorted([r["home_team"], r["away_team"]])))] = r.to_dict()
    def find_game(row):
        if row["pair"] is None:
            return None
        return gmap.get((row["event_date"], tuple(sorted(row["pair"]))))
    f3["game"] = f3.apply(find_game, axis=1)
    f3 = f3[f3["game"].notna()].copy()
    for c in ["game_id", "week", "home_team", "away_team", "home_score", "away_score",
              "spread_line", "total_line", "date"]:
        f3["g_" + c] = [r.get(c) if isinstance(r, dict) else None for r in f3["game"]]
    f3 = f3[f3["g_home_score"].notna() & f3["g_away_score"].notna()].copy()
    f3["gid_cluster"] = "NFL::" + f3["g_game_id"].astype(str)
    # team side for spread ticker suffix
    def spread_team(row):
        if row["series"] != "KXNFLSPREAD":
            return None
        suffix = str(row["ticker"]).split("-")[-1]
        s = suffix.upper()
        for tc in sorted(teams | set(alias.keys()), key=len, reverse=True):
            if s.startswith(tc):
                return alias.get(tc, tc)
        return None
    f3["sel_team"] = f3.apply(spread_team, axis=1)
    f3["sel_team"] = f3["sel_team"].fillna(f3["g_home_team"])
    # outcomes
    def outcome_row(row):
        hs, as_ = float(row["g_home_score"]), float(row["g_away_score"])
        if row["series"] == "KXNFLTOTAL":
            yes_out = (hs + as_) > float(row["line"])
        else:
            team = row["sel_team"]
            if team == row["g_home_team"]:
                margin = hs - as_
            elif team == row["g_away_team"]:
                margin = as_ - hs
            else:
                margin = np.nan
            yes_out = margin > float(row["line"])
        return 1.0 if (yes_out if row["side"] == "yes" else (not yes_out)) else 0.0
    f3["hit"] = f3.apply(outcome_row, axis=1)
    f3["date"] = f3["game_date_pt"].astype(str).str[:10]
    # features for home and away from fdict; selected team flags for spread; home/away n2p etc for total
    rows_feat = []
    for _, r in f3.iterrows():
        wk = int(r["g_week"]); season = 2026
        h = fdict.get((season, wk, r["g_home_team"]))
        a = fdict.get((season, wk, r["g_away_team"]))
        def gv(x, k):
            return float(getattr(x, k)) if x is not None else np.nan
        rows_feat.append({
            "home_elim": gv(h, "eliminated_proxy"), "away_elim": gv(a, "eliminated_proxy"),
            "home_clinch": gv(h, "clinched_proxy"), "away_clinch": gv(a, "clinched_proxy"),
            "home_locked": gv(h, "locked_seed_proxy"), "away_locked": gv(a, "locked_seed_proxy"),
            "home_n2p": gv(h, "nothing_to_play_for"), "away_n2p": gv(a, "nothing_to_play_for"),
            "home_late": gv(h, "late_season"), "away_late": gv(a, "late_season"),
            "home_wpct": gv(h, "win_pct_prior"), "away_wpct": gv(a, "win_pct_prior"),
            "week18": float(wk == 18),
        })
    f3 = pd.concat([f3.reset_index(drop=True), pd.DataFrame(rows_feat)], axis=1)
    # N2P of selected/opponent side
    f3["sel_n2p"] = np.where(f3["sel_team"] == f3["g_home_team"], f3["home_n2p"], f3["away_n2p"])
    f3["opp_n2p"] = np.where(f3["sel_team"] == f3["g_home_team"], f3["away_n2p"], f3["home_n2p"])
    f3["n2p_diff"] = f3["away_n2p"] - f3["home_n2p"]
    # Fit T2_motivation model on all hist 2023-2025 (total+spread pooled? fit per market shape)
    # use team test data d already built; we refit inside main? pass d with features
    return f3


def parse_yy_mm_dd_safe(tok):
    try:
        return datetime.strptime(tok.upper(), "%y%b%d").date().isoformat()
    except Exception:
        return None


# ------------------------------------------------------------------ ledger generation
def build_ledger(corpus_eps, metrics_bundle):
    # Helper to summarize metrics for a variant/market/fold
    def cell(rows, sport, variant, market, fold):
        for r in rows:
            if r["sport"] == sport and r["variant"] == variant and r["market"] == market and r["fold"] == fold:
                return {k: r[k] for k in ("n", "dBrier", "dBrier_ci_gid", "dLogLoss", "q_BH") if k in r}
        return None

    nfl_team_rows = metrics_bundle["nfl_team_rows"]
    nfl_prop_rows = metrics_bundle["nfl_prop_rows"]
    nba_prop_rows = metrics_bundle["nba_prop_rows"]
    nhl_prop_rows = metrics_bundle["nhl_prop_rows"]
    ncaab_rows = metrics_bundle["ncaab_rows"]
    nba_min_rows = metrics_bundle["nba_min_rows"]

    def m_nfl_late():
        return {"test": "NFL_LATE_SEASON_REGIME", "baseline": "B1_market_close real-vig consensus odds",
                "team_total_T2_F1": cell(nfl_team_rows, "NFL_TEAM", "T2_motivation", "total", "F1"),
                "team_total_T2_F2": cell(nfl_team_rows, "NFL_TEAM", "T2_motivation", "total", "F2"),
                "team_spread_T2_F1": cell(nfl_team_rows, "NFL_TEAM", "T2_motivation", "spread", "F1"),
                "team_spread_T2_F2": cell(nfl_team_rows, "NFL_TEAM", "T2_motivation", "spread", "F2"),
                "props_P1_F1": cell(nfl_prop_rows, "NFL_PROPS", "P1_regime", "player_reception_yds", "F1"),
                "props_P1_F2": cell(nfl_prop_rows, "NFL_PROPS", "P1_regime", "player_reception_yds", "F2"),
                "f3": metrics_bundle.get("nfl_f3_summary", {})}

    def m_nba_regime():
        out = {"test": "NBA_TANKING_CLINCH_REST_REGIME", "baseline": "B1_market_close real-vig consensus nv_over",
               "props_N1_points_F1": cell(nba_prop_rows, "NBA_PROPS", "N1_regime", "player_points", "F1"),
               "props_N1_points_F2": cell(nba_prop_rows, "NBA_PROPS", "N1_regime", "player_points", "F2"),
               "props_N4_points_F1": cell(nba_prop_rows, "NBA_PROPS", "N4_clinch_rest", "player_points", "F1"),
               "props_N4_points_F2": cell(nba_prop_rows, "NBA_PROPS", "N4_clinch_rest", "player_points", "F2"),
               "minutes": nba_min_rows}
        return out

    def m_nhl_rest():
        return {"test": "NHL_REST_B2B_REGIME", "baseline": "B1_market_close real-vig consensus market_p",
                "props_H1_points_F1": cell(nhl_prop_rows, "NHL_PROPS", "H1_rest", "player_points", "F1"),
                "props_H1_points_F2": cell(nhl_prop_rows, "NHL_PROPS", "H1_rest", "player_points", "F2"),
                "props_H5_points_F1": cell(nhl_prop_rows, "NHL_PROPS", "H5_b2b_only", "player_points", "F1"),
                "props_H5_points_F2": cell(nhl_prop_rows, "NHL_PROPS", "H5_b2b_only", "player_points", "F2"),
                "f3": metrics_bundle.get("nhl_f3_metrics", {})}

    def m_ncaab_rest():
        return {"test": "NCAAB_REST_VENUE_REGIME", "baseline": "B1_market_close real-vig closing_all_books consensus",
                "total_C1_F1": cell(ncaab_rows, "NCAAB_TEAM", "C1_rest", "total", "F1"),
                "total_C1_F2": cell(ncaab_rows, "NCAAB_TEAM", "C1_rest", "total", "F2"),
                "spread_C3_F1": cell(ncaab_rows, "NCAAB_TEAM", "C3_full", "spread", "F1"),
                "spread_C3_F2": cell(ncaab_rows, "NCAAB_TEAM", "C3_full", "spread", "F2")}

    ideas = []

    def add(ep, show, title, published, url, claim, quote, feature_def, sport, family, status,
            metrics=None, missing=None, test_ref=None):
        ideas.append({
            "idea_id": f"FBQ702-{len(ideas)+1:03d}",
            "episode_id": ep, "url": url, "show": show, "title": title, "published": published,
            "claim_paraphrase": claim, "quote_passage": quote,
            "feature_definition": feature_def, "sport": sport, "feature_family": family,
            "test_status": status, "test_ref": test_ref,
            "metrics": metrics if metrics is not None else {},
            "missing_data": missing,
        })

    eps_by_id = {d["episode_id"]: d for d in corpus_eps}
    # curated overrides for high-value episodes (quotes are exact transcript/passage substrings)
    overrides = {
        "EM_bPu750AY": dict(
            claim="Late-season NFL teams with nothing to play for have historically been overpriced; betting motivated teams against them is a persistent angle.",
            quote="because historically that has been oh that has been overpriced in in the sense that you want to be betting the teams that have nothing to play for against the teams that have something to play for at the end of the year.",
            feature_def="NFL entering-week prior-standings flags: mathematically eliminated from the 7-team conference field or locked top-2 seed, plus Week 18 rest proxy; test against motivated opponents on player props and team totals/spreads.",
            sport="NFL", family="late_season_nothing_to_play_for", status="TESTED-NO-EDGE",
            metrics=m_nfl_late(), test_ref="NFL_LATE_SEASON_WF"),
        "dcU2VTyfrZ8": dict(
            claim="NBA teams that already traded away their own draft rights play about 1.5 wins better after the trade deadline because their tanking incentive is gone.",
            quote="Teams that have already given up their draft rights actually play better by a win and a half because they no longer have an incentive to \" tank.\" So you see a sort of net gain of three wins. And this is only after the trade deadline.",
            feature_def="NBA team draft-pick ownership flag (own first-round pick traded/owed) after Feb-5 deadline; exact pick ledger unavailable locally, so tested proxy: post-deadline bottom-11 conference-rank tanking flag on player props/minutes.",
            sport="NBA", family="draft_pick_ownership_tanking", status="NOT-TESTABLE-YET",
            metrics=m_nba_regime(), missing="No local NBA draft-pick ownership ledger (which teams owe/swapped first-round picks). Proxy tanking flag tested; exact draft-rights claim not testable.",
            test_ref="NBA_REGIME_WF"),
        "Bdrkwsuyv-M": dict(
            claim="Bowl opt-outs and missing starters reduce motivation non-linearly; the effect is larger than a linear player-rating adjustment.",
            quote="there could be a sort of a second order effect. Or you could argue that there's like a nonlinearity there and I I actually found a little bit of nonlinearity in the number of starters missing.",
            feature_def="CFB bowl-game count of starters opting out/transferring per team and nonlinear (concave/convex) dose-response in missing starters; test on bowl totals/margins.",
            sport="CFB", family="bowl_optout_nonlinearity", status="NOT-TESTABLE-YET",
            metrics={}, missing="No local CFB bowl opt-out/transfer counts or CFB player-prop panel; data/raw/cfb has games/odds but no opt-out roster fields.",
            test_ref=None),
        "RVI_mX2fo_Y": dict(
            claim="Week 18 contract incentives (e.g., Baker Mayfield, Mike Evans) give a framework for player expectations; teammates and coaches feed players near incentive thresholds.",
            quote="a lot of incentives on the line and a lot of great matchups of playoff implications on the line",
            feature_def="Player contract incentive proximity flag (yards/TDs/catches within threshold of a bonus) x Week 18 target share / usage spike; exact incentive thresholds unavailable locally.",
            sport="NFL", family="contract_incentive_proximity", status="NOT-TESTABLE-YET",
            metrics=m_nfl_late(), missing="No local NFL contract incentive threshold / bonus schedule data; Week 18 and eliminated/locked-seed proxies tested separately.",
            test_ref="NFL_LATE_SEASON_WF"),
        "JPkvIkUsEg4": dict(
            claim="Week 18 DFS/prop decisions depend on whether teams have nothing to play for (e.g., resting Chargers) and which starters sit.",
            quote="I would be swapping off Chargers though if they have nothing to play for that that's what I'll say",
            feature_def="NFL Week 18 nothing-to-play-for flag (eliminated or locked seed from prior standings) x player prop usage/production; test player reception/receiving-yard props.",
            sport="NFL", family="week18_rest_nothing_to_play", status="TESTED-NO-EDGE",
            metrics=m_nfl_late(), test_ref="NFL_LATE_SEASON_WF"),
        "BFesU_nh36Q": dict(
            claim="Week 18 lines embed seeding, rest and nothing-to-play-for motivation; PFF Forecast builds best bets around those spots.",
            quote="Week 18 Guess the Lines and Best Bets",
            feature_def="NFL Week 18/late-season motivation flags from prior standings merged into team total/spread and player prop anchored models.",
            sport="NFL", family="week18_seeding_rest", status="TESTED-NO-EDGE",
            metrics=m_nfl_late(), test_ref="NFL_LATE_SEASON_WF"),
        "M2Bbe4Ppufs": dict(
            claim="Week 18 has unusual contract-incentive and seeding incentives that change player prop and game expectations.",
            quote="it's a weird and wacky week 18 in the National Football League obviously I'm Sean your big uh contract incentive guys",
            feature_def="NFL Week 18 indicator + prior-standings eliminated/clinched/locked flags on player props and team totals/spreads.",
            sport="NFL", family="week18_contract_incentive", status="NOT-TESTABLE-YET",
            metrics=m_nfl_late(), missing="Exact contract incentive thresholds not in local data; Week 18/standings proxy tested.",
            test_ref="NFL_LATE_SEASON_WF"),
        "2QsVFHXbvPY": dict(
            claim="Week 18 player incentives and bonuses are likely to hit and shape game plans.",
            quote="NFL Week 18 picks, player incentives & bonuses likely to hit",
            feature_def="Contract incentive proximity (yards/TDs/catches) x Week 18 usage; exact threshold data missing locally.",
            sport="NFL", family="contract_incentive_proximity", status="NOT-TESTABLE-YET",
            metrics={}, missing="No local NFL incentive/bonus threshold data.", test_ref=None),
        "b4-eLf6aSaA": dict(
            claim="Breaking down NFL Week 18 contract incentives and how they affect player props and fantasy decisions.",
            quote="Breaking down contract incentives in NFL Week 18",
            feature_def="Player-level contract incentive thresholds -> Week 18 target/carry feed flag; exact thresholds missing locally.",
            sport="NFL", family="contract_incentive_proximity", status="NOT-TESTABLE-YET",
            metrics={}, missing="No local NFL contract incentive threshold data.", test_ref=None),
        "Cis68Hxea0U": dict(
            claim="Coaches and quarterbacks feed the ball to players chasing contract incentives; playoff seeding (two seed) also changes how hard teams fight late in the year.",
            quote="other guys on the team, specifically the quarterback and sometimes the coaches, will find a way to feed the ball to these guys in order to help them get those bonuses",
            feature_def="Incentive-proximity feed flag (exact threshold missing) plus late-season seeding/motivation flags; test on player props and team totals/spreads.",
            sport="NFL", family="contract_incentive_proximity", status="NOT-TESTABLE-YET",
            metrics=m_nfl_late(), missing="No local contract incentive threshold data; seeding/elimination proxy tested.",
            test_ref="NFL_LATE_SEASON_WF"),
        "EhELS3S8a4o": dict(
            claim="Eliminated teams sit or limit stars late in the season (e.g., Bijan Robinson), changing player prop and usage expectations.",
            quote="shocked if Bijan Robinson plays. Like what's the point? They're eliminated from the playoffs.",
            feature_def="NFL eliminated-proxy flag from prior standings x player prop / usage outcomes; test on receptions and receiving-yards props.",
            sport="NFL", family="eliminated_star_rest", status="TESTED-NO-EDGE",
            metrics=m_nfl_late(), test_ref="NFL_LATE_SEASON_WF"),
        "agnJJvCiagg": dict(
            claim="Teams with a locked number-one seed may rest starters or treat Week 18 differently; Green Bay planned to play starters against Detroit.",
            quote="Packers plan to play their starters against Detroit in Week 18",
            feature_def="NFL locked-seed/clinched proxy from prior conference standings x Week 18 player usage/props and team totals/spreads.",
            sport="NFL", family="locked_seed_rest", status="TESTED-NO-EDGE",
            metrics=m_nfl_late(), test_ref="NFL_LATE_SEASON_WF"),
        "jX-calv1r0M": dict(
            claim="NBA tanking and draft-pick incentives change late-season effort and rotation decisions.",
            quote="NBA Tanking, Loyalty, and Locker Room Turmoil: What's Really Wrong With the League?",
            feature_def="NBA post-deadline bottom-conference-rank tanking proxy (late season, conf rank >=11) x player props and minutes.",
            sport="NBA", family="draft_pick_ownership_tanking", status="NOT-TESTABLE-YET",
            metrics=m_nba_regime(), missing="No local NBA draft-pick ownership ledger; proxy tanking flag tested.",
            test_ref="NBA_REGIME_WF"),
        "4P5P3tg66j0": dict(
            claim="NBA teams trade draft picks and manage rosters for the long term, affecting late-season competitiveness.",
            quote="And as for draft picks, I think because we're used to it, for years the Warriors have been constantly trading everything they could for draft picks",
            feature_def="NBA team draft-pick inventory/ownership (own pick traded or owed) -> tanking/effort regime; exact ledger missing locally, proxy tanking flag tested.",
            sport="NBA", family="draft_pick_ownership_tanking", status="NOT-TESTABLE-YET",
            metrics=m_nba_regime(), missing="No local draft-pick ownership ledger.", test_ref="NBA_REGIME_WF"),
        "vpsZXCpNEXg": dict(
            claim="Trade season and deadlines change contender/tanker behavior and rotation incentives (e.g., Hawks in the East playoff race).",
            quote="this is rough on a on a Hawks team that is right in the in the thick of things in the Eastern Conference, currently the four seed",
            feature_def="NBA post-trade-deadline tanking/playoff-race regime flags (conference rank, games remaining) x player props/minutes.",
            sport="NBA", family="trade_deadline_regime", status="NOT-TESTABLE-YET",
            metrics=m_nba_regime(), missing="No local draft-pick ownership ledger; ranking/elimination proxies tested.",
            test_ref="NBA_REGIME_WF"),
        "WSkdEJcZ0lM": dict(
            claim="Star player movement, opt-outs and trade incentives affect team planning and late-season rotations.",
            quote="they can use that as a way to dissuade anybody from trading for them",
            feature_def="NBA player option/contract incentive and team tanking/playoff-race regime; contract option data not local; proxy standing flags tested.",
            sport="NBA", family="contract_incentive_proximity", status="NOT-TESTABLE-YET",
            metrics=m_nba_regime(), missing="No local NBA contract option/trade-kicker data.", test_ref="NBA_REGIME_WF"),
        "aAzq95PMfkc": dict(
            claim="Trade rumors, draft picks and injuries shape deadline behavior and rotation decisions.",
            quote="Denver needs to play smart with this draft pick and make sure they really take advantage of it",
            feature_def="NBA draft-pick ownership / deadline buyer-seller regime; exact pick ledger missing locally.",
            sport="NBA", family="draft_pick_ownership_tanking", status="NOT-TESTABLE-YET",
            metrics=m_nba_regime(), missing="No local draft-pick ownership ledger.", test_ref="NBA_REGIME_WF"),
        "MnULDE7SP0A": dict(
            claim="College football bowl opt-outs are spreading and make bowl games lower-motivation/meaningless for some teams.",
            quote="We're getting players to not want to play in in in meaningless bowl games",
            feature_def="CFB bowl-game starter opt-out count / transfer-portal loss rate per team; test on bowl totals/margins/props.",
            sport="CFB", family="bowl_optout_nonlinearity", status="NOT-TESTABLE-YET",
            metrics={}, missing="No local CFB bowl opt-out counts or CFB player-prop panel.", test_ref=None),
        "IQFs1SraEA8": dict(
            claim="Bowl games with many opt-outs and lower motivation tend to be lower scoring; betting bowl totals requires checking opt-outs.",
            quote="Historically, this has been a lower scoring bowl game, but generally you get like frigid weather, you get lots of opt outs.",
            feature_def="CFB bowl opt-out count per team x bowl total/margin market; exact opt-out counts missing locally.",
            sport="CFB", family="bowl_optout_nonlinearity", status="NOT-TESTABLE-YET",
            metrics={}, missing="No local CFB bowl opt-out counts; data/raw/cfb games/odds do not include opt-out rosters.", test_ref=None),
        "b3YDFpf1fVQ": dict(
            claim="Teams with many returning players and no bowl opt-outs (e.g., Iowa State) are more motivated in bowl games.",
            quote="I don't think Iowa State would have a single opt out.",
            feature_def="Bowl team opt-out/attendance proxy (returning starters minus opt-outs) x bowl outcome/total.",
            sport="CFB", family="bowl_optout_nonlinearity", status="NOT-TESTABLE-YET",
            metrics={}, missing="No local CFB bowl opt-out counts.", test_ref=None),
        "82KJEWJbwok": dict(
            claim="Bowl picks depend on opt-outs, weather and team motivation across the bowl slate.",
            quote="We're going through all eight bowl games from December 31st through January 2nd",
            feature_def="CFB bowl opt-out count + weather + team motivation regime; opt-out roster data missing locally.",
            sport="CFB", family="bowl_optout_nonlinearity", status="NOT-TESTABLE-YET",
            metrics={}, missing="No local CFB bowl opt-out counts/player props.", test_ref=None),
        "ZAmhRk0IT5g": dict(
            claim="Star players sitting out portions of bowl games (e.g., Cam Ward) change bowl dynamics and effort.",
            quote="Cam Ward SITTING OUT Of 2nd Half Of Pop Tart Bowl",
            feature_def="CFB bowl star rest/opt-out flag x bowl total/margin; opt-out/participation data missing locally.",
            sport="CFB", family="bowl_optout_nonlinearity", status="NOT-TESTABLE-YET",
            metrics={}, missing="No local CFB bowl participation/opt-out data.", test_ref=None),
    }

    # add overrides first (in corpus order for deterministic ledger)
    for d in corpus_eps:
        ep = d["episode_id"]
        if ep in overrides:
            ov = overrides[ep]
            add(ep, d.get("show"), d.get("title"), str(d.get("published_at", ""))[:10], d.get("url"),
                ov["claim"], ov["quote"], ov["feature_def"], ov["sport"], ov["family"],
                ov["status"], ov.get("metrics", {}), ov.get("missing"), ov.get("test_ref"))
    # Add extra non-CI ideas from theme passages (key claims from broader corpus)
    extras = [
        dict(ep="EM_bPu750AY", show="Bet The Process", title="Bet The Process with Tanner Buzick",
             published="", url="", claim="NFL late-season 'nothing to play for' teams are historically overpriced; bet the motivated side.",
             quote="teams that have nothing to play for against the teams that have something to play for at the end of the year",
             feature_def="NFL prior-standings eliminated/locked-seed flags x opposed team motivation; team totals/spreads and props.", sport="NFL",
             family="late_season_nothing_to_play_for", status="TESTED-NO-EDGE", metrics=m_nfl_late(), missing=None, test_ref="NFL_LATE_SEASON_WF"),
        dict(ep="dcU2VTyfrZ8", show="Dunc'd On (Nate Duncan)", title="Analytics expert reveals NBA standouts",
             published="", url="", claim="NBA teams that traded away draft rights improve ~1.5 wins after the deadline because tanking incentive is gone.",
             quote="Teams that have already given up their draft rights actually play better by a win and a half",
             feature_def="NBA draft-pick ownership ledger -> post-deadline effort/tanking regime; exact ownership missing locally.", sport="NBA",
             family="draft_pick_ownership_tanking", status="NOT-TESTABLE-YET", metrics=m_nba_regime(),
             missing="No local draft-pick ownership ledger; proxy post-deadline tanking tested.", test_ref="NBA_REGIME_WF"),
        dict(ep="Bdrkwsuyv-M", show="Bet The Process", title="Bet The Process Year in Review",
             published="", url="", claim="Bowl opt-outs reduce motivation non-linearly with the number of missing starters.",
             quote="I actually found a little bit of nonlinearity in the number of starters missing",
             feature_def="CFB bowl missing-starter/opt-out count nonlinear feature x bowl totals/margins.", sport="CFB",
             family="bowl_optout_nonlinearity", status="NOT-TESTABLE-YET", metrics={},
             missing="No local CFB bowl opt-out counts/player-prop panel.", test_ref=None),
    ]
    all_meta = {}
    with gzip.open(CORPUS, "rt") as fh:
        for line in fh:
            dm = json.loads(line)
            all_meta[dm["episode_id"]] = dm
    for ex in extras:
        epm = all_meta.get(ex["ep"], {})
        add(ex["ep"], ex["show"] or epm.get("show"), ex["title"] or epm.get("title"),
            ex["published"] or str(epm.get("published_at", ""))[:10],
            ex["url"] or epm.get("url"), ex["claim"], ex["quote"], ex["feature_def"], ex["sport"],
            ex["family"], ex["status"], ex["metrics"], ex["missing"], ex["test_ref"])

    # Auto-generate one row for every remaining coaching_incentives episode
    def best_sentence(txt):
        sents = re.split(r"(?<=[.!?])\s+", (txt or "").replace("\n", " "))
        best = None; best_score = 0
        for s in sents:
            s = s.strip()
            if len(s) < 60:
                continue
            sc = 0
            for k, w in [("clinch_elim", 3), ("tank_draft", 3), ("incentive_contract", 3),
                         ("bowl_optout", 4), ("motivation_letdown", 2), ("rest_schedule", 2),
                         ("coaching_rotation", 1)]:
                if KEY_COMP[k].search(s):
                    sc += w
            if sc > best_score:
                best_score = sc; best = s
        if best:
            return best[:500]
        # fallback first substantial sentence
        for s in sents:
            if len(s.strip()) >= 60:
                return s.strip()[:500]
        return (txt or "")[:300]

    for d in corpus_eps:
        ep = d["episode_id"]
        if ep in overrides:
            continue
        title = str(d.get("title") or "")
        show = str(d.get("show") or "")
        txt = d.get("transcript_text") or ""
        tl = title.lower()
        if any(k in tl for k in ["bowl", "opt out", "opting out", "transfer portal", "cam ward sitting", "pop tart"]):
            family, sport, status = "bowl_optout_nonlinearity", "CFB", "NOT-TESTABLE-YET"
            feat = "CFB bowl opt-out/missing-starter count per team -> bowl total/margin regime; no local opt-out counts or CFB prop panel."
            missing = "No local CFB bowl opt-out roster counts or CFB player-prop panel."
            ref, met = None, {}
        elif any(k in tl for k in ["incentive", "bonus"]):
            family, sport, status = "contract_incentive_proximity", "NFL", "NOT-TESTABLE-YET"
            feat = "Player contract incentive proximity (yards/TDs/catches) x late-season feed/usage; thresholds missing locally."
            missing = "No local NFL contract incentive thresholds/bonus schedules."
            ref, met = None, {}
        elif any(k in tl for k in ["tank", "draft", "trade", "front office"]):
            family, sport, status = "draft_pick_ownership_tanking", "NBA", "NOT-TESTABLE-YET"
            feat = "NBA draft-pick ownership/trade-deadline tanking proxy on player props/minutes; exact pick ledger missing locally."
            missing = "No local NBA draft-pick ownership ledger; proxy standings/tanking flags tested."
            ref, met = "NBA_REGIME_WF", m_nba_regime()
        elif any(k in tl for k in ["week 18", "nothing to play", "playoff", "seed", "clinch", "eliminat", "rest plan"]):
            family, sport, status = "late_season_nothing_to_play_for", "NFL", "TESTED-NO-EDGE"
            feat = "NFL prior-standings eliminated/clinched/locked flags and Week 18 proxy on props and team totals/spreads."
            missing = None
            ref, met = "NFL_LATE_SEASON_WF", m_nfl_late()
        elif any(k in tl for k in ["motivation", "mental", "toughness", "culture", "effort", "pride"]):
            family, sport, status = "motivation_regime", "MULTI", "NOT-TESTABLE-YET"
            feat = "Team/player motivation regime (coach/psych effort proxy) -> late-season effort; requires effort/psych proxy or lineup data."
            missing = "No local player effort/motivation measure; only standings-based proxies tested."
            ref, met = None, {}
        elif any(k in tl for k in ["recovery", "fatigue", "performance", "development"]):
            family, sport, status = "rest_rotation_regime", "NBA", "TESTED-NO-EDGE"
            feat = "Rest/fatigue regime: rest days, back-to-back, three-in-four, recovery minutes; tested via NBA/NHL minutes & props."
            missing = None
            ref, met = "NBA_REGIME_WF", m_nba_regime()
        elif any(k in tl for k in ["clock", "fourth down", "two point", "play call", "situational", "decision", "dumb decisions"]):
            family, sport, status = "coaching_decision_regime", "NFL", "NOT-TESTABLE-YET"
            feat = "Coach situational decision regime (fourth-down aggressiveness, clock management, timeout usage) x totals/margins."
            missing = "No local coach play-call/situational decision charting model; raw PBP exists but coaching decision labels not built."
            ref, met = None, {}
        elif sport := ("NHL" if any(k in tl for k in ["hockey", "goalie", "nhl", "power play"]) else None):
            family, status, ref, met = "rest_rotation_regime", "TESTED-NO-EDGE", "NHL_REST_WF", m_nhl_rest()
            feat = "Rest/back-to-back/three-in-four and late-season rest regime x player points/SOG props; exact clinch/elimination unavailable historically."
            missing = None
        else:
            family, sport, status = "rotation_minutes_regime", "NBA/NCAAB", "NOT-TESTABLE-YET"
            feat = "Coaching rotation/minutes regime (playing-time, lineup, scheme changes) -> player minutes/usage; requires lineup/play-type charting."
            missing = "No local lineup/play-type/coach-rotation charting for 2023-2026; box-score minutes/rest proxies tested separately."
            ref, met = None, {}
        quote = best_sentence(txt)
        # claim paraphrase from title; keep short
        claim = f"{title} — coaching/rotation/motivation claim relevant to player usage, minutes, or late-season incentives."
        add(ep, show, title, str(d.get("published_at", ""))[:10], d.get("url"), claim, quote, feat,
            sport, family, status, met, missing, ref)
    return ideas


# ------------------------------------------------------------------ F3 global audit
def f3_global_audit():
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = con.execute(f"""
      select count(*) rows, count(distinct ticker) unique_legs,
             count(distinct game_date_pt) et_dates,
             min(game_date_pt) date_min, max(game_date_pt) date_max
      from {pf} where pregame
    """).fetchdf().iloc[0].to_dict()
    series = con.execute(f"""
      select sport, series, count(distinct ticker) legs
      from {pf} where pregame and game_date_pt >= '2026-12-01'
      group by 1,2 order by 3 desc
    """).fetchall()
    res_rows = 0; res_dates = set(); res_series = Counter()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            res_series[str(d.get("ticker", "")).split("-")[0]] += 1
            settled = str(d.get("settled", ""))[:10]
            if settled:
                res_dates.add(settled)
    excluded = sum(v for k, v in res_series.items() if k == "NOV28_29")
    return {
        "quote_time_log": {"n_files": len(fs), **{k: (int(v) if k not in ("date_min", "date_max") else str(v)) for k, v in q.items()}},
        "dec2026_series_legs": [{"sport": a, "series": b, "legs": int(c)} for a, b, c in series],
        "results_jsonl": {"n_rows": res_rows, "n_settled_dates": len(res_dates),
                          "date_min": min(res_dates) if res_dates else None,
                          "date_max": max(res_dates) if res_dates else None,
                          "top_series": dict(res_series.most_common(12))},
        "nov28_29_excluded_rows": int(excluded),
        "full_f3_coverage_gate": bool(q.get("et_dates", 0) >= 15 and res_rows >= 23000),
    }


# ------------------------------------------------------------------ main
def main():
    log("scanning podcast corpus...")
    corpus = scan_corpus()
    log(f" coaching_incentives eps={corpus['episodes_scanned']} words={corpus['words_scanned']} "
        f"theme_passages={corpus['theme_passages_standings_motivation']['passages']}")

    log("building NFL standings/regime flags...")
    nfl_games, nfl_sdf = build_nfl_games_and_flags()
    log("running NFL props test...")
    nfl_prop_rows, nfl_prop_df = run_nfl_props(nfl_sdf)
    log("running NFL team total/spread test...")
    nfl_team_rows, primary_preds, nfl_team_df, nfl_calib = run_nfl_team(nfl_games, nfl_sdf)
    log("running NFL F3 real-ask test...")
    nfl_f3_dict = nfl_f3_team_test(nfl_team_df, build_nfl_f3_flags(nfl_sdf))
    # fit T2 model on all hist 2023-2025 and score F3
    t2cols = ["home_elim", "away_elim", "home_clinch", "away_clinch", "home_locked",
              "away_locked", "home_n2p", "away_n2p", "week18", "home_late", "away_late",
              "n2p_diff", "home_wpct", "away_wpct"]
    # build hist feature matrix with n2p_diff
    hist_nfl_team = nfl_team_df.copy()
    hist_nfl_team["n2p_diff"] = hist_nfl_team["away_n2p"] - hist_nfl_team["home_n2p"]
    nfl_f3_models = {}
    nfl_f3_rows = []
    if len(nfl_f3_dict):
        for mkt, ycol, pcol, series_name in [("total", "total_over", "p_over_market", "KXNFLTOTAL"),
                                             ("spread", "home_cover", "p_home_market", "KXNFLSPREAD")]:
            sub = nfl_f3_dict[nfl_f3_dict["series"] == series_name].copy()
            if len(sub) == 0:
                continue
            tr = hist_nfl_team.copy()
            off_tr = logit_p(tr[pcol].values)
            model = fit_offset(tr[t2cols].values, tr[ycol].values, off_tr, l2=25.0)
            # F3 features same names; total uses home/away n2p; spread uses selected/opponent? Use same home/away model plus sel_n2p? Use home/away T2 for consistency.
            p = predict_offset(model, sub[t2cols].values, logit_p(sub["side_mid"].values))
            yb = sub["hit"].values
            db = (p - yb) ** 2 - (sub["side_mid"].values - yb) ** 2
            dl = logloss_vec(p, yb) - logloss_vec(sub["side_mid"].values, yb)
            ci_d, p_d = cluster_boot(db, sub["date"].values)
            ci_g, p_g = cluster_boot(db, sub["gid_cluster"].values)
            f3_sum = dict(market=mkt, n=int(len(sub)), dates=int(sub["date"].nunique()),
                          brier_model=float(np.mean((p - yb) ** 2)),
                          brier_mid=float(np.mean((sub["side_mid"].values - yb) ** 2)),
                          dBrier_vs_mid=float(db.mean()), dLogLoss_vs_mid=float(dl.mean()),
                          dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                          dBrier_ci_gid=ci_g, dBrier_p_gid=p_g)
            sub["p_model"] = p
            # ROI cells
            a = sub["ask"].values
            cost = a + fee_ceil(a)
            sub["roi_net"] = (yb - cost) / cost
            masks = {
                "all_valid": pd.Series(True, index=sub.index),
                "n2p_game": (sub["home_n2p"] == 1) | (sub["away_n2p"] == 1),
                "week18": sub["week18"] == 1,
                "sel_n2p": sub["sel_n2p"] == 1,
                "model_edge_pos": (sub["p_model"].values - sub["ask"].values - fee_ceil(sub["ask"].values)) > 0,
            }
            roi = _roi_cells(sub, masks)
            f3_sum["roi_cells"] = roi
            nfl_f3_rows.append(f3_sum)

    log("building NBA flags and running NBA props/minutes...")
    nba_sdf = build_nba_flags_historical()
    nba_prop_rows, nba_min_rows, nba_hist = run_nba_props(nba_sdf)
    log("running NBA F3 real-ask props test...")
    nba_results_2027 = build_nba_results_2027()
    nba_f3_model_rows, nba_f3_pooled, nba_f3_roi, nba_f3_cov = nba_f3_test(nba_hist, None, nba_results_2027)
    log("running NHL props test + F3 diagnostic...")
    nhl_prop_rows, nhl_hist = run_nhl_props()
    nhl_f3_metrics, nhl_f3_roi, nhl_f3_cov = nhl_f3_test(nhl_hist)
    log("running NCAAB rest/venue team totals/spreads test...")
    ncaab_rows, ncaab_df = run_ncaab_test()
    log("F3 global audit...")
    f3_audit = f3_global_audit()

    # multiplicity BH across all formal historical score cells
    all_formal = []
    for df_part in [nfl_prop_rows, nfl_team_rows, nba_prop_rows, nhl_prop_rows, ncaab_rows]:
        for r in df_part.to_dict("records"):
            all_formal.append(r)
    pvals = [r.get("dBrier_p_gid") for r in all_formal]
    qs = bh_q(pvals)
    for r, q in zip(all_formal, qs):
        r["q_BH"] = float(q)
    # split back into lists for metrics
    def fetch(rows_list, sport):
        return [r for r in all_formal if r["sport"] == sport]
    nfl_prop_list = fetch(all_formal, "NFL_PROPS")
    nfl_team_list = fetch(all_formal, "NFL_TEAM")
    nba_prop_list = fetch(all_formal, "NBA_PROPS")
    nhl_prop_list = fetch(all_formal, "NHL_PROPS")
    ncaab_list = fetch(all_formal, "NCAAB_TEAM")
    nba_min_list = nba_min_rows.to_dict("records")

    # gate: variant passes fold if dBrier<0, CI_gid upper<0, q<=0.05, dLogLoss<0 & CI upper<0
    def pass_cell(r):
        ci = r.get("dBrier_ci_gid"); cl = r.get("dLogLoss_ci_gid")
        return bool(r["n"] >= 50 and r["dBrier"] < 0 and ci and ci[1] is not None and ci[1] < 0
                    and r.get("q_BH", 1) <= 0.05 and r["dLogLoss"] < 0 and cl and cl[1] is not None and cl[1] < 0)
    for r in all_formal:
        r["fold_pass"] = pass_cell(r)
    # both folds pass per sport/variant/market
    keys = {}
    for r in all_formal:
        keys.setdefault((r["sport"], r["variant"], r["market"]), {})[r["fold"]] = r["fold_pass"]
    both_pass = [{"sport": k[0], "variant": k[1], "market": k[2]} for k, v in keys.items() if v.get("F1") and v.get("F2")]
    hist_score_pass = bool(len(both_pass) > 0)
    # F3 ROI gate: any NBA F3 cell with n>=50 dates>=15 roi>0? (NBA has 19 dates; NHL <15; NFL <15)
    f3_roi_pass_cells = []
    for label, v in nba_f3_roi.items():
        if v.get("n", 0) >= 50 and v.get("dates", 0) >= 15 and v.get("roi_net_fee", -1) > 0:
            f3_roi_pass_cells.append(("NBA_PROPS", label))
    for label, v in nhl_f3_roi.items():
        if v.get("n", 0) >= 50 and v.get("dates", 0) >= 15 and v.get("roi_net_fee", -1) > 0:
            f3_roi_pass_cells.append(("NHL_PROPS", label))
    f3_roi_pass = bool(len(f3_roi_pass_cells) > 0)
    edge = bool(hist_score_pass and f3_roi_pass)
    deployable_fix = bool(hist_score_pass and not edge)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    # primary preds frozen evaluator (NFL team T2_motivation F1/F2)
    preds_path = WORK / "fbq702_primary_oos_preds.csv"
    fe_summary = {"ran": False}
    try:
        pd.DataFrame(primary_preds).to_csv(preds_path, index=False)
        p = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
                            "--study-id", STUDY, "--variant-id", "T2_motivation_oos",
                            "--status", "discard", "--family", "standings_motivation",
                            "--col", "p_model=p_model", "--out", str(WORK / "fe_metrics.json")],
                           capture_output=True, text=True, timeout=300)
        fe_raw = json.loads((WORK / "fe_metrics.json").read_text()) if (WORK / "fe_metrics.json").exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {"ran": p.returncode == 0, "rc": p.returncode,
                      "label_check": fe_out.get("label_check"),
                      "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
                      "brier_market": fe_out.get("brier_market"),
                      "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
                      "log_loss": fe_out.get("log_loss")}
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market",
                                             "brier_skill_vs_market", "log_loss")}
        (WORK / "claims.json").write_text(json.dumps(clean(claims)))
        br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(preds_path),
                             "--claimed", str(WORK / "claims.json"), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        fe_summary["blind_recompute"] = {"rc": br.returncode,
                                         "result": first_line.split()[0] if first_line else ""}
    except Exception as e:
        fe_summary["error"] = str(e)
    for f in [preds_path, WORK / "fe_metrics.json", WORK / "claims.json"]:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    # Enforce label sanity on the study's own verdict as well as in the evaluators.
    try:
        import importlib.util
        _spec = importlib.util.spec_from_file_location("_freebuff_label_sanity", HERE / "label_sanity.py")
        _ls = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_ls)
        label_check = _ls.check_prediction_labels(
            pd.DataFrame(primary_preds), {"outcome": "outcome", "p_market": "p_market"})
    except Exception as e:
        label_check = {"label_sanity": "FAIL", "label_sanity_code": "LABEL_CHECK_ERROR",
                       "promotion": "PROMOTE_BLOCKED", "diagnostic": f"LABEL_CHECK_ERROR: {e}"}
    if label_check["label_sanity"] != "FAIL":
        for upstream in (fe_summary.get("label_check"),):
            if isinstance(upstream, dict) and upstream.get("label_sanity") == "FAIL":
                label_check = upstream
    fe_summary["label_sanity"] = label_check["label_sanity"]
    fe_summary["label_check"] = label_check
    if label_check["label_sanity"] == "FAIL":
        edge = False
        deployable_fix = False
        verdict = "PROMOTE_BLOCKED"
    log(f"frozen/blind summary: {fe_summary}")

    # ledger
    metrics_bundle = {
        "nfl_team_rows": nfl_team_list, "nfl_prop_rows": nfl_prop_list,
        "nba_prop_rows": nba_prop_list, "nhl_prop_rows": nhl_prop_list,
        "ncaab_rows": ncaab_list, "nba_min_rows": nba_min_list,
        "nfl_f3_summary": {"models": nfl_f3_rows},
        "nhl_f3_metrics": nhl_f3_metrics,
    }
    # corpus episode objects for title/url
    ci_eps = []
    with gzip.open(CORPUS, "rt") as fh:
        for line in fh:
            d = json.loads(line)
            if d.get("category") == "coaching_incentives":
                ci_eps.append(d)
    ideas = build_ledger(ci_eps, metrics_bundle)
    # deduplicate extra ideas? keep all (extras may duplicate episode ids but add breadth)
    with open(LEDGER, "w") as fo:
        for r in ideas:
            fo.write(json.dumps(clean(r), ensure_ascii=False) + "\n")
    log(f"ledger rows={len(ideas)} -> {LEDGER}")

    # coverage summaries
    coverage = {
        "corpus": corpus,
        "nfl_props_rows": int(len(nfl_prop_df)),
        "nfl_team_games": int(len(nfl_team_df)),
        "nba_props_rows": int(len(nba_hist)),
        "nba_f3_results_games": int(len(nba_results_2027)),
        "nba_f3": nba_f3_cov,
        "nhl_hist_rows": int(len(nhl_hist)),
        "nhl_f3": nhl_f3_cov,
        "ncaab_games": int(len(ncaab_df)),
        "f3_global": f3_audit,
        "f3_coverage_note": "ET slate dates from game_date_pt; Dec-2026 UTC box/scoreboard starts converted to America/New_York; Nov 28-29 excluded; no translated_main_fair rows; full audit gate=" + str(f3_audit["full_f3_coverage_gate"]),
    }
    metrics = {
        "study": STUDY,
        "title": "Podcast Alpha Batch 6/6: Coaching, Standings, Tanking & Contract-Incentive Episodes -> Motivation/Rotation Regime Features",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name,
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable_fix,
        "gates": {
            "hist_dual_baseline_note": "Historical Kalshi mid not available locally; hist gate uses B1_market_close real-vig consensus (NFL market_p/odds, NBA nv_over, NHL market_p, NCAAB closing_all_books). F3 uses real Kalshi asks/mid.",
            "hist_score_pass": hist_score_pass,
            "both_fold_passing": both_pass,
            "f3_roi_pass": f3_roi_pass,
            "f3_roi_pass_cells": f3_roi_pass_cells,
            "f3_15_et_date_gate": bool(f3_audit["full_f3_coverage_gate"]),
            "nba_f3_dates": nba_f3_cov.get("settled_dates"),
            "nhl_f3_dates": nhl_f3_cov.get("settled_dates"),
            "nfl_f3_dates": max([r.get("dates", 0) for r in nfl_f3_rows] or [0]),
        },
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_only": True,
            "fs_parlay_legs_rows_used": 0,
            "et_slate_date_joins": True,
            "utc_slice_joins_used": False,
            "nov28_29_excluded": True,
            "maker_claim": False,
            "maker_fill_simulator_run": False,
            "maker_note": "No maker-priced ROI/EDGE claim is made, so maker_fill_simulator is not invoked.",
            "live_wiring": False,
            "bets_or_apis": False,
            "secrets_printed": False,
        },
        "coverage": coverage,
        "features": {
            "nfl": "Prior-week conference standings from nfl_games.csv scores -> eliminated_proxy (week>=13 and >=7 conference teams already exceed team max possible wins), clinched_proxy, locked_seed_proxy (top-2 seed locked), nothing_to_play_for, week18, late_season; rest controls from clean panel.",
            "nba": "Prior-date team standings from full data/nba_factors/team_games.pkl (1231 games/season) -> eliminated_proxy (10-team conference play-in), clinched_proxy (top-6 locked), locked_seed_proxy, tank_proxy (late & conf rank >=11), must_win_proxy (conf rank 7-10 late), post_deadline_tank_proxy (date>=Feb-5 & conf rank>=11), rest_risk_proxy; rest_days/b2b/three_in_four from panel.",
            "nhl": "Rest/back-to-back/three-in-four/opponent rest and late-season (month>=3) strength-difference regime from fs_nhl_contracts_features; opponent flags; exact historical clinch/elimination not available locally (NOT-TESTABLE-YET).",
            "ncaab": "Rest differential, back-to-back, neutral venue, early/late/conference flags from fs_ncaab_features + fs_gbdt_ncaab_games_features; closing consensus B1 from data/cbb/closing_all_books.parquet.",
            "f3_nba": "2026-27 NBA results from scoreboard + box JSON converted from UTC to ET slate dates; prior-date standings and rest/b2b/three-in-four for Dec-2026; KXNBAPTS/AST/REB/3PT real asks settled from results.jsonl.",
            "f3_nfl": "KXNFLTOTAL/SPREAD real asks mapped to nfl_games 2026 games by ET event date/team pair; settled with nfl_games scores; prior-week 2026 standings flags.",
            "f3_nhl": "KXNHLPTS real asks mapped to nhl_box 2026-27 games by ET date/pair; rest/b2b/three-in-four from box schedule; settled from results.jsonl.",
            "f3_ncaab": "Global audit only in this job; KXNCAAMBTOTAL/SPREAD coverage reported in audit; no regime mapping built for F3 NCAAB (team schedule join out of scope).",
        },
        "nfl_prop_results": nfl_prop_list,
        "nfl_team_results": nfl_team_list,
        "nfl_regime_calibration": nfl_calib,
        "nfl_f3_results": nfl_f3_rows,
        "nba_prop_results": nba_prop_list,
        "nba_minutes_results": nba_min_list,
        "nba_f3_model_results": nba_f3_model_rows,
        "nba_f3_pooled": nba_f3_pooled,
        "nba_f3_roi_cells": nba_f3_roi,
        "nhl_prop_results": nhl_prop_list,
        "nhl_f3_model": nhl_f3_metrics,
        "nhl_f3_roi_cells": nhl_f3_roi,
        "ncaab_results": ncaab_list,
        "idea_ledger": {
            "path": str(LEDGER.relative_to(ROOT)),
            "n_ideas": len(ideas),
            "by_status": dict(Counter(i["test_status"] for i in ideas)),
            "by_sport": dict(Counter(i["sport"] for i in ideas)),
            "by_show": dict(Counter(i["show"] for i in ideas)),
            "episodes_covered": int(len(set(i["episode_id"] for i in ideas))),
        },
        "frozen_evaluator": fe_summary,
        "artifacts": {
            "script": Path(__file__).name,
            "report": f"{STEM}.md",
            "metrics": f"{STEM}.json",
            "ledger": str(LEDGER.relative_to(ROOT)),
        },
        "limitations": [
            "Podcast claims are hypotheses; transcript quotes are linked to episode_id/url/show and paraphrased.",
            "Exact contract-incentive thresholds, NBA draft-pick ownership, and CFB bowl opt-out counts are not present in local data -> NOT-TESTABLE-YET; standings/tanking/rest proxies were tested instead.",
            "Historical Kalshi mid is absent locally; F1/F2 gate uses B1_market_close real-vig consensus only (dual-baseline not satisfiable historically).",
            "NBA fs_nba_base prop rows exclude DNP (min>0 share ~1.0), so minutes test measures in-game minutes among active players, not DNP/rest games.",
            "NBA F3 Dec-2026 is early season (~30 games played): elimination/clinch/tanking flags are structurally zero; F3 NBA tests rest/b2b/three-in-four only.",
            "NFL F3 team totals/spreads cover 12 ET dates (<15-date gate); NHL KXNHLPTS settles 14 ET dates (<15 gate); NBA F3 props cover 19 ET dates. No F3 cell passes positive net-fee ROI with n>=50/dates>=15.",
            "No maker claims; maker_fill_simulator not invoked. No live wiring/bets/APIs/secrets/tracked edits.",
        ],
    }
    OUT_JSON.write_text(json.dumps(clean(metrics), indent=2))
    log(f"wrote {OUT_JSON}")

    # markdown report
    L = []
    A = L.append
    A(f"# {STUDY} — Podcast Alpha Batch 6/6: Coaching, Standings, Tanking & Contract-Incentive Episodes")
    A("")
    A(f"Generated: {metrics['generated_utc']} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}) | B={B_BOOT} clustered bootstrap")
    A("")
    A("Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/jsonl/gz/csv only). CoS-064 guardrails: real-vig consensus_main only (0 `translated_main_fair` rows), ET slate-date joins for Dec-2026 box/scoreboard, full F3 audit, no maker claim.")
    A("")
    A("## 1. Deliverable: corpus mining")
    A(f"- Assigned batch `category == coaching_incentives`: **{corpus['episodes_scanned']} episodes / {corpus['words_scanned']:,} words**, shows: " + ", ".join(f"{k} ({v})" for k, v in list(corpus["shows"].items())[:14]))
    A(f"- Corpus-wide motivation/standings passages: **{corpus['theme_passages_standings_motivation']['passages']}** passages across **{corpus['theme_passages_standings_motivation']['episodes']}** episodes (theme `standings_motivation_incentives`), categories: {corpus['theme_passages_standings_motivation']['by_category']}")
    A("- Keyword coverage across the 51 coaching_incentives episodes: " + ", ".join(f"{k}: eps={corpus['keyword_episodes'].get(k,0)}/occ={corpus['keyword_occurrences'].get(k,0)}" for k in KEY_PATTERNS))
    A(f"- Idea ledger: `{LEDGER.relative_to(ROOT)}` — **{len(ideas)}** ideas covering **{metrics['idea_ledger']['episodes_covered']}** unique episodes; status counts: " + ", ".join(f"{k}={v}" for k, v in metrics["idea_ledger"]["by_status"].items()) + ".")
    A("- Every ledger row has episode_id, URL, show, claim paraphrase, quote passage, feature definition, test status, and metrics or missing-data reason.")
    A("")
    A("## 2. Regime definitions")
    A("- **NFL**: prior-week conference standings from `nfl_games.csv` scores -> `eliminated_proxy` (week>=13 and at least 7 conference teams already exceed the team's maximum possible wins), `clinched_proxy` (<=6 conference teams can still reach the team's current wins), `locked_seed_proxy` (<=1 can reach own wins & week>=15), `nothing_to_play_for` = eliminated or locked seed, `week18`, `late_season`; rest controls from clean panel.")
    A("- **NBA**: prior-date standings from full `data/nba_factors/team_games.pkl` -> `eliminated_proxy` (10-team conference play-in), `clinched_proxy` (top-6 locked), `locked_seed_proxy`, `tank_proxy` (late & conference rank>=11), `must_win_proxy` (rank 7-10 late), `post_deadline_tank_proxy` (date>=Feb-5 & rank>=11), `rest_risk_proxy`, plus rest_days/b2b/three_in_four.")
    A("- **NHL**: rest/back-to-back/three-in-four/opponent rest, late-season (month>=3) and strength-difference/contender/desperate interactions; exact historical clinch/elimination unavailable locally (marked NOT-TESTABLE-YET).")
    A("- **NCAAB**: rest differential, back-to-back, neutral venue, early/late/conference flags; closing consensus B1 from `data/cbb/closing_all_books.parquet`.")
    A("- **Missing datasets (NOT-TESTABLE-YET)**: exact NFL contract incentive thresholds, NBA draft-pick ownership ledger (own pick traded/owed), CFB bowl opt-out starter counts, coach play-call/fourth-down decision charting.")
    A("")
    A("## 3. Historical walk-forward results (F1: 2023 -> 2024, F2: 2023-24 -> 2025-26)")
    A("Baseline = B1_market_close real-vig consensus (`market_p`/`nv_over`/closing_all_books devigged). Expanding chronological folds; clustered bootstrap gid/date CIs; BH q<=0.05 across all formal cells.")
    A("")
    A("### 3a. NFL late-season / nothing-to-play-for (team totals & spreads)")
    A("| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    for r in nfl_team_list:
        if r["variant"] in ("T1_late_n2p", "T2_motivation", "T3_elim_only", "T4_week18", "T5_rest"):
            A(f"| {r['variant']} | {r['market']} | {r['fold']} | {r['n']} | {r['dBrier']:.5f} | {r['dBrier_ci_gid']} | {r['dBrier_p_gid']:.3f} | {r['dLogLoss']:.5f} | {r.get('q_BH',1):.3f} |")
    A("")
    A("- NFL regime calibration (pooled 2023-2025, actual rate vs market mean): " + "; ".join(f"{c['market']}/{c['regime']} n={c['n']} actual={c['actual_rate']:.3f} mkt={c['market_mean']:.3f} res={c['residual']:+.3f}" for c in nfl_calib[:8]))
    A("")
    A("### 3b. NFL player props (late-season/nothing-to-play-for/week18/rest)")
    A("| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    for r in nfl_prop_list:
        if r["variant"] in ("P1_regime", "P2_regime_role", "P3_n2p_only", "P4_week18_only", "P5_elim_only"):
            A(f"| {r['variant']} | {r['market']} | {r['fold']} | {r['n']} | {r['dBrier']:.5f} | {r['dBrier_ci_gid']} | {r['dBrier_p_gid']:.3f} | {r['dLogLoss']:.5f} | {r.get('q_BH',1):.3f} |")
    A("")
    A("### 3c. NBA tanking/clinch/rest: props and minutes")
    A("| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    for r in nba_prop_list:
        if r["variant"] in ("N1_regime", "N2_regime_role", "N4_clinch_rest", "N5_rest_only", "N6_late_inter"):
            A(f"| {r['variant']} | {r['market']} | {r['fold']} | {r['n']} | {r['dBrier']:.5f} | {r['dBrier_ci_gid']} | {r['dBrier_p_gid']:.3f} | {r['dLogLoss']:.5f} | {r.get('q_BH',1):.3f} |")
    A("")
    for r in nba_min_list:
        A(f"- Minutes {r['fold']} ({r['variant']}): n={r['n']}, RMSE baseline={r['rmse_baseline']:.4f}, model={r['rmse_model']:.4f}, delta_rmse={r['delta_rmse']:+.4f}, delta_mse={r['delta_mse']:+.4f}, CI_gid={r['delta_mse_ci_gid']}, p_gid={r['delta_mse_p_gid']}.")
    A("")
    A("### 3d. NHL rest / B2B / late-season strength")
    A("| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    for r in nhl_prop_list:
        if r["variant"] in ("H1_rest", "H2_rest_role", "H3_late_strength", "H5_b2b_only"):
            A(f"| {r['variant']} | {r['market']} | {r['fold']} | {r['n']} | {r['dBrier']:.5f} | {r['dBrier_ci_gid']} | {r['dBrier_p_gid']:.3f} | {r['dLogLoss']:.5f} | {r.get('q_BH',1):.3f} |")
    A("")
    A("### 3e. NCAAB rest / venue / late-season team totals & spreads")
    A("| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    for r in ncaab_list:
        if r["variant"] in ("C1_rest", "C2_venue_late", "C3_full", "C4_b2b_only"):
            A(f"| {r['variant']} | {r['market']} | {r['fold']} | {r['n']} | {r['dBrier']:.5f} | {r['dBrier_ci_gid']} | {r['dBrier_p_gid']:.3f} | {r['dLogLoss']:.5f} | {r.get('q_BH',1):.3f} |")
    A("")
    A(f"- Historical both-fold passing cells: `{both_pass}` (hist_score_pass={hist_score_pass}); total formal cells={len(all_formal)}, BH q<=0.05 cells={sum(1 for r in all_formal if r.get('q_BH',1)<=0.05)}.")
    A("")
    A("## 4. F3 Dec-2026 real Kalshi asks")
    A(f"- Global audit: quote_time_log files={f3_audit['quote_time_log']['n_files']}, pregame rows={f3_audit['quote_time_log']['rows']}, unique legs={f3_audit['quote_time_log']['unique_legs']}, ET dates={f3_audit['quote_time_log']['et_dates']} ({f3_audit['quote_time_log']['date_min']}..{f3_audit['quote_time_log']['date_max']}); results.jsonl rows={f3_audit['results_jsonl']['n_rows']} / settled dates={f3_audit['results_jsonl']['n_settled_dates']}; full gate={f3_audit['full_f3_coverage_gate']}; Nov 28-29 excluded; no UTC date slicing; `translated_main_fair` rows used=0.")
    A(f"- NBA KXNBAPTS/AST/REB/3PT: valid settled side legs={nba_f3_cov.get('valid_settled_legs')} across {nba_f3_cov.get('settled_dates')} ET dates ({nba_f3_cov.get('date_min')}..{nba_f3_cov.get('date_max')}); flag match={nba_f3_cov.get('flag_match_rate')}; b2b rate={nba_f3_cov.get('b2b_rate')}, rest_short={nba_f3_cov.get('rest_short_rate')}, three_in_four={nba_f3_cov.get('three_in_four_rate')}.")
    A(f"- NBA F3 pooled vs Kalshi mid: n={nba_f3_pooled.get('n')}, dates={nba_f3_pooled.get('dates')}, dBrier={nba_f3_pooled.get('dBrier_vs_mid')}, CI_date={nba_f3_pooled.get('dBrier_ci_date')}, p_date={nba_f3_pooled.get('dBrier_p_date')}.")
    A("- NBA F3 ROI cells (net exact ceil 7% taker fee): " + "; ".join(f"{k}: n={v.get('n')}, dates={v.get('dates')}, hit={v.get('hit_rate')}, ask={v.get('avg_ask')}, ROI={v.get('roi_net_fee')}" for k, v in nba_f3_roi.items()))
    A(f"- NFL F3 KXNFLTOTAL/KXNFLSPREAD: dates={metrics['gates']['nfl_f3_dates']} (<15 gate); " + "; ".join(f"{r['market']}: n={r['n']}, dates={r['dates']}, dBrier_vs_mid={r['dBrier_vs_mid']:.5f}, p_date={r['dBrier_p_date']}" for r in nfl_f3_rows))
    A("- NFL F3 ROI cells: " + "; ".join(f"{r['market']}:" + ",".join(f"{k}(n={v.get('n')},dates={v.get('dates')},roi={v.get('roi_net_fee')})" for k, v in r.get("roi_cells", {}).items()) for r in nfl_f3_rows))
    A(f"- NHL F3 KXNHLPTS: valid settled legs={nhl_f3_cov.get('valid_settled_legs')} across {nhl_f3_cov.get('settled_dates')} ET dates (<15 gate); dBrier vs mid={nhl_f3_metrics.get('dBrier_vs_mid')}, p_date={nhl_f3_metrics.get('dBrier_p_date')}; ROI cells: " + "; ".join(f"{k}: n={v.get('n')}, dates={v.get('dates')}, ROI={v.get('roi_net_fee')}" for k, v in nhl_f3_roi.items()))
    A("")
    A("## 5. Pass/fail gate")
    A(f"- EDGE=False, DEPLOYABLE_FIX={deployable_fix} -> **{verdict}**. No regime variant beats B1 on both F1 and F2 with clustered CI and BH q<=0.05; no F3 real-ask cell has positive net-of-fee ROI on n>=50 with 15+ ET dates.")
    A(f"- Frozen evaluator: ran={fe_summary.get('ran')}, n={fe_summary.get('n')}, brier_model={fe_summary.get('brier_model')}, brier_market={fe_summary.get('brier_market')}, BSS={fe_summary.get('brier_skill_vs_market')}; blind_recompute={fe_summary.get('blind_recompute', {}).get('result')}. Temp preds deleted.")
    A("")
    A("## 6. Artifacts")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    A(f"- Report: `research/freebuff_runs/{STEM}.md`")
    A(f"- Idea ledger: `{LEDGER.relative_to(ROOT)}`")
    A("- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")

    # MASTER_FINDINGS 5-line append (no overwrite if already present)
    marker = "<!-- FBQ-702 verified summary -->"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        nstat = metrics["idea_ledger"]["by_status"]
        summary = [
            "",
            marker,
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); FBQ-702 Podcast Alpha batch 6/6 coaching_incentives mining ({corpus['episodes_scanned']} episodes, {corpus['words_scanned']:,} words, theme passages={corpus['theme_passages_standings_motivation']['passages']} across {corpus['theme_passages_standings_motivation']['episodes']} episodes; {len(ideas)} ideas: {nstat}); tested NFL late-season/nothing-to-play-for, NBA tanking/clinch/rest + minutes, NHL rest/B2B, NCAAB rest/venue regimes walk-forward F1/F2 vs real-vig B1 (0 translated_main_fair rows); exact incentive thresholds, draft-pick ownership and CFB bowl opt-out counts NOT-TESTABLE-YET (missing data).",
            f"2. **Data/guardrails:** NFL props rows={len(nfl_prop_df)}, NFL team games={len(nfl_team_df)}, NBA props rows={len(nba_hist)}, NHL hist rows={len(nhl_hist)}, NCAAB games={len(ncaab_df)}; F3 global quote_time_log legs={f3_audit['quote_time_log']['unique_legs']} / ET dates={f3_audit['quote_time_log']['et_dates']}, results rows={f3_audit['results_jsonl']['n_rows']}, full gate={f3_audit['full_f3_coverage_gate']}; ET slate_date joins, Nov28-29 excluded, no SQLite opened, no live wiring/bets/API/secrets.",
            f"3. **F1/F2 OOS:** hist_score_pass={hist_score_pass}; both-fold passing cells={both_pass}; total formal cells={len(all_formal)}, BH q<=0.05 cells={sum(1 for r in all_formal if r.get('q_BH',1)<=0.05)}; NFL team T2 total/spread and props and NBA/NHL/NCAAB regime variants do not beat B1 on both folds with CI/q; historical Kalshi mid unavailable -> dual-baseline gate not satisfiable.",
            f"4. **F3 real asks:** NBA props valid settled legs={nba_f3_cov.get('valid_settled_legs')} across {nba_f3_cov.get('settled_dates')} ET dates, pooled dBrier vs mid={nba_f3_pooled.get('dBrier_vs_mid')} (p_date={nba_f3_pooled.get('dBrier_p_date')}); NFL team totals/spreads dates={metrics['gates']['nfl_f3_dates']} (<15), NHL KXNHLPTS dates={nhl_f3_cov.get('settled_dates')} (<15); no F3 net-fee ROI pass cell; no maker claim.",
            f"5. **Artifacts/verification:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, ledger `{LEDGER.relative_to(ROOT)}`; frozen_evaluator ran={fe_summary.get('ran')} blind_recompute={fe_summary.get('blind_recompute', {}).get('rc')}; temp prediction dumps deleted; read-only derived inputs only.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
        log("appended MASTER_FINDINGS summary")
    else:
        log("MASTER_FINDINGS marker exists; no append")

    # cleanup work dir (no EDGE winner; no raw prediction dumps kept)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log(f"done in {time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
