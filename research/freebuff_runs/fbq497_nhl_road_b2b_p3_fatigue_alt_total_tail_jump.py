#!/usr/bin/env python3
"""FBQ-497: NHL Road B2B + 3-in-4 Third-Period / Empty-Net Collapse:
Alt-Total OVER (6.5+/7.5+) and Favorite -1.5/-2.5 Alt-Spread Tail Pricing.

Research only. Read-only derived parquet/pickle/JSON inputs; odds_hist.db is
opened read-only (?mode=ro) for a market inventory audit only. Maker sim uses
fbq404_work/shadow_sim.parquet via maker_fill_simulator.py (raw shadow_quotes.db
is NOT touched). No DB writes, no live wiring, no bets/APIs/secrets, no git push.
All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  G1: zero translated_main_fair / synthetic fair==ask rows. F1/F2 use real
      closing market lines (close_tot/close_p_over, close_p_ml and closing
      puck-line close_p_pl_fav from research/nhl_factors/games_analysis.pkl);
      F3 uses real Kalshi asks (spread<=0.05, exact ceil 0.07 taker fee).
  G2: ET slate_date from UTC -> America/New_York everywhere (NBA/NHL/NFL joins,
      F3 game dates); full Dec-2026 quote_time_log + results.jsonl coverage gate
      (15+ ET dates, 23k+ legs); Nov 28-29 excluded.
  G3: maker ROI only through maker_fill_simulator.py fill-conditional sim on
      fbq404_work/shadow_sim.parquet (strict min ask <= L pre-tip).
"""
from __future__ import annotations

import collections
import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-497"
STEM = "fbq497_nhl_road_b2b_p3_fatigue_alt_total_tail_jump"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq497_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 4972026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}

GAMES_ANALYSIS = ROOT / "research/nhl_factors/games_analysis.pkl"
TEAM_GAMES = ROOT / "data/projection_cache/nhl_situ/team_games.pkl"
NHL_BOX_DIR = ROOT / "data/raw/nhl_box"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
FS_NHL_DATASET = HERE / "fs_nhl_dataset.parquet"

NHL_CODE = {
    "ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY", "CAR": "CAR",
    "CHI": "CHI", "COL": "COL", "CBJ": "CBJ", "DAL": "DAL", "DET": "DET",
    "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL",
    "NSH": "NSH", "NJ": "NJD", "NYI": "NYI", "NYR": "NYR", "OTT": "OTT",
    "PHI": "PHI", "PIT": "PIT", "SJ": "SJS", "SEA": "SEA", "STL": "STL",
    "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
    "WSH": "WSH", "WPG": "WPG",
}
TITLE_TO_ABBR = {
    "Anaheim": "ANA", "Boston": "BOS", "Buffalo": "BUF", "Calgary": "CGY",
    "Carolina": "CAR", "Chicago": "CHI", "Colorado": "COL",
    "Columbus": "CBJ", "Dallas": "DAL", "Detroit": "DET",
    "Edmonton": "EDM", "Florida": "FLA", "Los Angeles": "LAK",
    "Minnesota": "MIN", "Montreal": "MTL", "Nashville": "NSH",
    "New Jersey": "NJD", "New York I": "NYI", "New York R": "NYR",
    "Ottawa": "OTT", "Philadelphia": "PHI", "Pittsburgh": "PIT",
    "San Jose": "SJS", "Seattle": "SEA", "St. Louis": "STL",
    "Tampa Bay": "TBL", "Toronto": "TOR", "Utah": "UTA",
    "Vancouver": "VAN", "Vegas": "VGK", "Washington": "WSH",
    "Winnipeg": "WPG",
}

TRAIN_RUNGS_TOTAL = np.array([4.5, 5.5, 6.5, 7.5, 8.5])
CORE_RUNGS_TOTAL = np.array([6.5, 7.5])
TRAIN_RUNGS_SPREAD = np.array([0.5, 1.5, 2.5])
CORE_RUNGS_SPREAD = np.array([1.5, 2.5])

# Feature lists (all strictly pre-tip).
FEATURES_CORE = [
    "road_b2b", "road_backup", "home_rested", "home_pace", "road_pace",
    "pace_comb", "road_tot_sd", "game_tot_sd", "rest_diff", "road_3in4",
    "road_games7", "road_b2b_x_backup", "road_b2b_x_home_rested",
    "road_b2b_x_home_pace", "road_backup_x_home_pace",
    "home_rested_x_home_pace", "trap3", "trap4_pace", "road_b2b_x_tot_sd",
    "trap3_x_tot_sd", "road_b2b_x_road_en_ga", "home_rested_x_home_en_gf",
]
FEATURES_EN = [
    "road_en_ga10", "road_pull10", "road_trail2_rate", "road_lead2_rate",
    "home_en_gf10", "home_lead2_rate", "road_save_pct10", "road_sh_pct10",
    "road_pp_against10", "home_pp_for10", "road_close_rate10",
    "road_blowout_rate10", "road_gf10", "home_gf10",
]
FEATURES_TRAP = [
    "road_b2b", "road_backup", "home_rested", "home_pace", "road_pace",
    "road_b2b_x_backup", "road_b2b_x_home_rested", "road_b2b_x_home_pace",
    "road_backup_x_home_pace", "home_rested_x_home_pace", "trap3", "trap4_pace",
]
FEATURES_CREATIVE = list(dict.fromkeys(FEATURES_TRAP + FEATURES_CORE + FEATURES_EN))
SPECS = [
    dict(name="CALIB_ONLY", feats=[], tail=False, l2=2.0),
    dict(name="ROAD_B2B", feats=["road_b2b"], tail=False, l2=2.0),
    dict(name="B2B_BACKUP_REST", feats=[
        "road_b2b", "road_backup", "home_rested",
        "road_b2b_x_backup", "road_b2b_x_home_rested"], tail=False, l2=2.0),
    dict(name="B2B_HOME_PACE", feats=[
        "road_b2b", "home_pace", "road_b2b_x_home_pace",
        "home_rested_x_home_pace"], tail=False, l2=2.0),
    dict(name="PACE_ENVIRONMENT", feats=[
        "pace_comb", "game_tot_sd", "road_pace", "home_pace"], tail=False, l2=2.0),
    dict(name="FATIGUE_TRAP", feats=FEATURES_TRAP, tail=False, l2=3.0),
    dict(name="FATIGUE_TRAP_TAIL", feats=FEATURES_TRAP, tail=True, l2=3.0),
    dict(name="CREATIVE_T2735U", feats=FEATURES_CREATIVE, tail=False, l2=5.0),
]
PRIMARY_SPEC = "FATIGUE_TRAP"

TESTS: list[dict] = []
_SEED_COUNTER = [0]


def next_seed():
    _SEED_COUNTER[0] += 1
    return SEED + 1000 * _SEED_COUNTER[0] + 17


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{100.0*v:.{nd}f}%" if pct else f"{v:.{nd}f}"
    except Exception:
        return "-"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fnum(ci[0], nd, pct)}, {fnum(ci[1], nd, pct)}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if c is None else str(c) for c in r) + " |")
    return "\n".join(out)


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def utc_to_et_date(raw):
    if raw is None:
        return None
    try:
        dt = pd.to_datetime(raw, utc=True, errors="coerce")
        if pd.isna(dt):
            return None
        return dt.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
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


class ClusterBoot:
    """Deterministic cluster bootstrap with optional cached cluster weights."""
    def __init__(self, B=B_BOOT):
        self.B = int(B)
        self.rng = np.random.default_rng(SEED)
        self.cache = {}

    def _codes(self, clusters):
        cl = np.asarray([str(x) for x in clusters])
        uniq, codes = np.unique(cl, return_inverse=True)
        return codes.astype(np.int64), len(uniq)

    def _weights(self, codes, C, key=None):
        if key is not None and key in self.cache:
            return self.cache[key]
        idx = self.rng.integers(0, C, size=(self.B, C), dtype=np.int32)
        if key is not None:
            self.cache[key] = idx
        return idx

    def mean(self, vals, clusters, key=None, fresh=False):
        v = np.asarray(vals, float)
        codes, C = self._codes(clusters)
        if C < 2 or len(v) == 0:
            m = float(np.mean(v)) if len(v) else None
            return dict(estimate=m, ci=[m, m] if m is not None else [None, None],
                        p_two=None, p_pos=None, n_clusters=C)
        S = np.bincount(codes, weights=v, minlength=C)
        N = np.bincount(codes, minlength=C).astype(float)
        idx = self._weights(codes, C, None if fresh else key)
        den = N[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            st = np.where(den > 0, S[idx].sum(1) / den, np.nan)
        st = st[np.isfinite(st)]
        if len(st) < 2:
            m = float(v.mean())
            return dict(estimate=m, ci=[m, m], p_two=None, p_pos=None, n_clusters=C)
        ci = [float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))]
        p_le0 = (float(np.sum(st <= 0.0)) + 1.0) / (len(st) + 1.0)
        p_ge0 = (float(np.sum(st >= 0.0)) + 1.0) / (len(st) + 1.0)
        p_two = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
        return dict(estimate=float(v.mean()), ci=ci, p_two=p_two, p_pos=float(p_le0),
                    n_clusters=C)

    def ratio(self, num, denom, clusters, key=None):
        n = np.asarray(num, float); d = np.asarray(denom, float)
        codes, C = self._codes(clusters)
        if C < 2 or len(n) == 0:
            return dict(estimate=None, ci=[None, None], p_two=None, p_pos=None,
                        n_clusters=C)
        S = np.bincount(codes, weights=n, minlength=C)
        Q = np.bincount(codes, weights=d, minlength=C)
        idx = self._weights(codes, C, key)
        with np.errstate(divide="ignore", invalid="ignore"):
            st = np.where(Q[idx].sum(1) > 0, S[idx].sum(1) / Q[idx].sum(1), np.nan)
        st = st[np.isfinite(st)]
        if len(st) < 2:
            return dict(estimate=None, ci=[None, None], p_two=None, p_pos=None,
                        n_clusters=C)
        ci = [float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))]
        p_le0 = (float(np.sum(st <= 0.0)) + 1.0) / (len(st) + 1.0)
        p_ge0 = (float(np.sum(st >= 0.0)) + 1.0) / (len(st) + 1.0)
        p_two = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
        est = float(n.sum() / d.sum()) if d.sum() > 0 else None
        return dict(estimate=est, ci=ci, p_two=p_two, p_pos=float(p_le0),
                    n_clusters=C)

    def mean_delta(self, delta, clusters, key=None, fresh=False):
        return self.mean(delta, clusters, key=key, fresh=fresh)


BOOT = ClusterBoot()


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


# ---------------------------------------------------------------------------
# Read-only audit of odds_hist.db (no game lines expected; prop markets only)
# ---------------------------------------------------------------------------
def audit_odds_hist():
    out = dict(source="data/odds_hist.db (read-only URI ?mode=ro)",
               note="Inventory only; no translated_main_fair or synthetic fair==ask rows used.")
    try:
        con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        cur = con.cursor()
        tables = [r[0] for r in cur.execute(
            "select name from sqlite_master where type='table'").fetchall()]
        mk = cur.execute(
            "select sport, market, count(*) n, min(commence_time), max(commence_time) "
            "from prop_lines group by 1,2 order by 3 desc").fetchall()
        con.close()
        out["tables"] = tables
        out["prop_markets"] = [dict(sport=a, market=b, rows=int(c), dmin=d, dmax=e)
                               for a, b, c, d, e in mk]
        out["has_game_total_or_spread_rows"] = any(
            ("total" in str(r[1]).lower() or "spread" in str(r[1]).lower())
            for r in out["prop_markets"])
    except Exception as e:
        out["error"] = str(e)
    out["game_line_closing_source"] = (
        "research/nhl_factors/games_analysis.pkl close_tot/close_p_over/close_p_ml/"
        "close_p_pl_fav/close_pl_fav_home (real closing market lines, no synthetic rows)")
    return out


# ---------------------------------------------------------------------------
# NHL box parsing (2026-27 season) + combined team-game log + rolling features
# ---------------------------------------------------------------------------
def _toi_seconds(s):
    try:
        parts = str(s).split(":")
        return float(parts[0]) * 60.0 + float(parts[1])
    except Exception:
        return 0.0


def parse_nhl_box_games():
    rows = []
    games = []
    for f in sorted(glob.glob(str(NHL_BOX_DIR / "*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        gid = str(o.get("id"))
        start = o.get("startTimeUTC")
        ts = pd.to_datetime(start, utc=True, errors="coerce")
        et_date = ts.tz_convert(ET).strftime("%Y-%m-%d") if pd.notna(ts) else None
        if not et_date:
            continue
        h = o.get("homeTeam", {})
        a = o.get("awayTeam", {})
        if h.get("score") is None or a.get("score") is None:
            continue
        games.append(dict(gid=gid, game_date_utc_slice=str(o.get("gameDate"))[:10],
                          date_et=et_date, start_dt=ts, home_team=str(h.get("abbrev")).upper(),
                          away_team=str(a.get("abbrev")).upper(),
                          home_score=float(h.get("score", 0)),
                          away_score=float(a.get("score", 0)),
                          home_sog=float(h.get("sog", np.nan)),
                          away_sog=float(a.get("sog", np.nan))))
        stats = {}
        for side, tkey in (("homeTeam", "home"), ("awayTeam", "away")):
            side_d = (o.get("playerByGameStats") or {}).get(side, {})
            sk = list(side_d.get("forwards", [])) + list(side_d.get("defense", []))
            ppg = sum(float(p.get("powerPlayGoals", 0) or 0) for p in sk)
            hits = sum(float(p.get("hits", 0) or 0) for p in sk)
            blk = sum(float(p.get("blockedShots", 0) or 0) for p in sk)
            pim = sum(float(p.get("pim", 0) or 0) for p in sk)
            gs = side_d.get("goalies", [])
            starter = None
            if gs:
                st = [g for g in gs if g.get("starter") is True]
                pick = st[0] if st else max(gs, key=lambda g: _toi_seconds(g.get("toi")))
                starter = pick.get("playerId")
            stats[side] = dict(ppg=ppg, hits=hits, blk=blk, pim=pim, goalie=starter)
        for side, team, opp, is_home, sc, osc, sogf, soga in [
            ("homeTeam", str(h.get("abbrev")).upper(), str(a.get("abbrev")).upper(), True,
             float(h.get("score", 0)), float(a.get("score", 0)),
             float(h.get("sog", np.nan)), float(a.get("sog", np.nan))),
            ("awayTeam", str(a.get("abbrev")).upper(), str(h.get("abbrev")).upper(), False,
             float(a.get("score", 0)), float(h.get("score", 0)),
             float(a.get("sog", np.nan)), float(h.get("sog", np.nan))),
        ]:
            other = "awayTeam" if is_home else "homeTeam"
            st = stats[side]
            rows.append(dict(
                gid=gid, season_label="2026-27", date_et=et_date, start_dt=ts,
                team=team, opp=opp, home=is_home, gf=sc, ga=osc,
                sog_f=sogf, sog_a=soga, ppg_for=st["ppg"], ppg_against=stats[other]["ppg"],
                pens=st["pim"], hits=st["hits"], blocks=st["blk"],
                goalie=st["goalie"], goalie_sa=soga,
                en_gf=np.nan, en_ga=np.nan, pull_secs=np.nan,
                lead2=np.nan, trail2=np.nan, ot=np.nan, so=np.nan, source="box"))
    tg = pd.DataFrame(rows)
    bg = pd.DataFrame(games)
    return tg, bg


def build_team_log():
    log("building combined 2023-24..2026-27 NHL team-game log (team_games + box) ...")
    tg = pd.read_pickle(TEAM_GAMES)
    tg["gid"] = tg["gid"].astype(str)
    keep = ["gid", "season", "date", "start", "team", "opp", "home", "gf", "ga",
            "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "blocks_made",
            "goalie", "goalie_sa", "en_gf", "en_ga", "pull_secs", "lead2", "trail2",
            "ot", "so"]
    for c in keep:
        if c not in tg.columns:
            tg[c] = np.nan
    tg = tg[keep].copy()
    tg["blocks"] = tg["blocks_made"]
    tg["season_label"] = pd.to_numeric(tg["season"], errors="coerce").map(SEASON_MAP)
    ts = pd.to_datetime(tg["start"], utc=True, errors="coerce")
    tg["start_dt"] = ts
    tg["date_et"] = ts.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    tg["source"] = "team_games"
    tg = tg.drop(columns=["season", "date", "start", "blocks_made"], errors="ignore")

    box_tg, box_g = parse_nhl_box_games()
    # Validate box vs team_games on overlap before preferring box rows.
    if len(box_g):
        ts_tg = tg[tg["home"].astype(bool)].copy()
        ov = box_g.merge(ts_tg[["gid", "team", "gf", "ga"]], on="gid", how="inner",
                         suffixes=("_box", "_tg"))
        if len(ov):
            hov = ov[ov["team"] == ov["home_team"]]
            if len(hov):
                same = (hov["gf"] == hov["home_score"]).mean()
                log(f"box/team_games overlap={len(hov)} home_score_agree={same:.4f}")
    box_gids = set(box_tg["gid"].unique())
    tg = tg[~tg["gid"].isin(box_gids)].copy()
    team_log = pd.concat([tg, box_tg], ignore_index=True)
    team_log["home"] = team_log["home"].astype(bool)
    for c in ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits",
              "blocks", "goalie", "goalie_sa", "en_gf", "en_ga", "pull_secs",
              "lead2", "trail2", "ot", "so"]:
        team_log[c] = pd.to_numeric(team_log[c], errors="coerce")
    for c in ["lead2", "trail2", "ot", "so"]:
        team_log[c] = np.where(team_log[c].notna(), team_log[c].astype(float), np.nan)
    team_log = team_log.dropna(subset=["gid", "team", "date_et", "start_dt"]).copy()
    team_log = team_log.sort_values(["team", "start_dt", "gid"]).reset_index(drop=True)
    log(f"team log rows={len(team_log):,} games={team_log['gid'].nunique():,} "
        f"seasons={team_log['season_label'].value_counts().to_dict()}")
    return team_log, box_g


ROLL_KEYS = [
    "n_prior", "rest_days", "b2b", "three_in_four", "games_last7",
    "pace_10", "shots_f_10", "shots_a_10", "shot_vol_10", "gf_10", "ga_10",
    "sh_pct_10", "sv_pct_10", "pdo_10", "ppg_for_10", "ppg_against_10",
    "hits_10", "blocks_10", "en_gf_10", "en_ga_10", "pull_secs_10",
    "lead2_rate_10", "trail2_rate_10", "ot_rate_10", "close_rate_10",
    "blowout_rate_10", "total_mean_10", "total_sd_10", "margin_mean_10",
    "margin_sd_10", "backup", "goalie_b2b", "g_workload", "goalie_prior_share",
]


def compute_rolling(team_log):
    log("computing strictly-prior rolling/schedule/goalie features ...")
    tb = team_log.copy()
    n = len(tb)
    out = {k: np.full(n, np.nan) for k in ROLL_KEYS}
    cols = ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "hits", "blocks",
            "en_gf", "en_ga", "pull_secs", "lead2", "trail2", "ot", "so", "goalie",
            "goalie_sa"]
    arr = {c: pd.to_numeric(tb[c], errors="coerce").to_numpy(float) for c in cols}
    date_ord = pd.to_datetime(tb["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    for team, idx in tb.groupby("team", sort=False).indices.items():
        idx = np.asarray(idx)
        pid_counts = collections.Counter()
        prior = 0
        last_pid = None
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - 10):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(prior)
            dcur = date_ord[ii]
            dprev = date_ord[idx[pos - 1]] if pos > 0 else np.nan
            if np.isfinite(dcur) and np.isfinite(dprev):
                rest = float(min(7.0, max(0.0, dcur - dprev)))
            else:
                rest = 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1.0 else 0.0
            if pos >= 2 and np.isfinite(dcur) and (dcur - date_ord[idx[pos - 2]]) <= 3:
                out["three_in_four"][ii] = 1.0
            else:
                out["three_in_four"][ii] = 0.0
            out["games_last7"][ii] = float(np.sum((dcur - date_ord[sl]) <= 7)) if cnt else 0.0

            def wmean(x):
                if cnt == 0:
                    return np.nan
                v = x[sl]
                v = v[np.isfinite(v)]
                return float(v.mean()) if len(v) else np.nan

            def wsum(x):
                if cnt == 0:
                    return np.nan
                v = x[sl]
                v = v[np.isfinite(v)]
                return float(v.sum()) if len(v) else np.nan

            def wstd(x):
                if cnt == 0:
                    return np.nan
                v = x[sl]
                v = v[np.isfinite(v)]
                return float(v.std(ddof=0)) if len(v) >= 2 else np.nan

            gf = arr["gf"]; ga = arr["ga"]; sf = arr["sog_f"]; sa = arr["sog_a"]
            pace = sf + sa
            tot = gf + ga
            mar = gf - ga
            out["pace_10"][ii] = wmean(pace)
            out["shots_f_10"][ii] = wmean(sf)
            out["shots_a_10"][ii] = wmean(sa)
            out["shot_vol_10"][ii] = wstd(sf)
            out["gf_10"][ii] = wmean(gf)
            out["ga_10"][ii] = wmean(ga)
            sgf = wsum(gf); ssf = wsum(sf); sga = wsum(ga); ssa = wsum(sa)
            if sgf is not None and np.isfinite(sgf) and ssf and np.isfinite(ssf) and ssf > 0:
                sh = float(np.clip(sgf / ssf, 0.0, 1.0))
                out["sh_pct_10"][ii] = sh
            else:
                sh = np.nan
            if sga is not None and np.isfinite(sga) and ssa and np.isfinite(ssa) and ssa > 0:
                sv = float(np.clip(1.0 - sga / ssa, 0.0, 1.0))
                out["sv_pct_10"][ii] = sv
            else:
                sv = np.nan
            if np.isfinite(sh) and np.isfinite(sv):
                out["pdo_10"][ii] = sh + sv
            out["ppg_for_10"][ii] = wmean(arr["ppg_for"])
            out["ppg_against_10"][ii] = wmean(arr["ppg_against"])
            out["hits_10"][ii] = wmean(arr["hits"])
            out["blocks_10"][ii] = wmean(arr["blocks"])
            out["en_gf_10"][ii] = wmean(arr["en_gf"])
            out["en_ga_10"][ii] = wmean(arr["en_ga"])
            out["pull_secs_10"][ii] = wmean(arr["pull_secs"])
            out["lead2_rate_10"][ii] = wmean(arr["lead2"])
            out["trail2_rate_10"][ii] = wmean(arr["trail2"])
            otso = np.fmax(np.nan_to_num(arr["ot"], nan=0.0),
                           np.nan_to_num(arr["so"], nan=0.0))
            otso = np.where(np.isfinite(arr["ot"]) | np.isfinite(arr["so"]), otso, np.nan)
            out["ot_rate_10"][ii] = wmean(otso)
            out["close_rate_10"][ii] = wmean((np.abs(mar) <= 1).astype(float))
            out["blowout_rate_10"][ii] = wmean((np.abs(mar) >= 3).astype(float))
            out["total_mean_10"][ii] = wmean(tot)
            out["total_sd_10"][ii] = wstd(tot)
            out["margin_mean_10"][ii] = wmean(mar)
            out["margin_sd_10"][ii] = wstd(mar)

            pid = arr["goalie"][ii]
            pid_ok = np.isfinite(pid)
            pid_int = int(pid) if pid_ok else None
            if prior >= 5 and pid_ok:
                share = pid_counts.get(pid_int, 0) / float(prior)
                out["goalie_prior_share"][ii] = share
                out["backup"][ii] = 1.0 if share < 0.4 else 0.0
            else:
                out["goalie_prior_share"][ii] = (pid_counts.get(pid_int, 0) / float(prior)
                                                 if (prior > 0 and pid_ok) else np.nan)
                out["backup"][ii] = 0.0
            out["goalie_b2b"][ii] = (1.0 if (rest <= 1.0 and pid_ok and last_pid is not None
                                              and pid_int == last_pid) else 0.0)
            wl = 0.0
            if pid_ok:
                for jpos in range(prior):
                    jj = idx[jpos]
                    if (np.isfinite(arr["goalie"][jj]) and int(arr["goalie"][jj]) == pid_int
                            and (dcur - date_ord[jj]) <= 7):
                        v = arr["goalie_sa"][jj]
                        if np.isfinite(v):
                            wl += float(v)
            out["g_workload"][ii] = wl
            if pid_ok:
                pid_counts[pid_int] += 1
            prior += 1
            last_pid = pid_int
    for k in ROLL_KEYS:
        tb[k] = out[k]
    return tb


def build_game_features(team_log):
    tb = compute_rolling(team_log)
    h = tb[tb["home"].astype(bool)].copy()
    a = tb[~tb["home"].astype(bool)].copy()
    hcols = ["gid", "season_label", "date_et", "team", "opp", "gf", "ga"] + ROLL_KEYS
    hh = h[hcols].rename(columns={
        "team": "home_team", "opp": "home_opp_check", "gf": "home_score",
        "ga": "away_goals_check"} | {k: k + "_h" for k in ROLL_KEYS})
    acols = ["gid", "team", "gf"] + ROLL_KEYS
    aa = a[acols].rename(columns={
        "team": "away_team", "gf": "away_score"} | {k: k + "_a" for k in ROLL_KEYS})
    gm = hh.merge(aa, on="gid", how="inner")
    gm["home"] = True
    return gm


def add_derived_features(gm):
    gf = gm.copy()
    g = lambda c: pd.to_numeric(gf.get(c, np.nan), errors="coerce").to_numpy(float)
    nanf = lambda x: np.where(np.isfinite(x), x, np.nan)
    gf["road_b2b"] = nanf(g("b2b_a"))
    gf["road_backup"] = nanf(g("backup_a"))
    gf["road_rest"] = nanf(g("rest_days_a"))
    gf["home_rest"] = nanf(g("rest_days_h"))
    gf["home_b2b"] = nanf(g("b2b_h"))
    gf["home_backup"] = nanf(g("backup_h"))
    gf["home_rested"] = (g("rest_days_h") >= 3).astype(float)
    gf["road_3in4"] = nanf(g("three_in_four_a"))
    gf["road_games7"] = nanf(g("games_last7_a"))
    gf["home_pace"] = nanf(g("pace_10_h"))
    gf["road_pace"] = nanf(g("pace_10_a"))
    gf["pace_comb"] = 0.5 * (gf["home_pace"].to_numpy(float) + gf["road_pace"].to_numpy(float))
    gf["road_tot_sd"] = nanf(g("total_sd_10_a"))
    gf["game_tot_sd"] = 0.5 * (g("total_sd_10_h") + g("total_sd_10_a"))
    gf["rest_diff"] = g("rest_days_h") - g("rest_days_a")
    gf["road_en_ga10"] = nanf(g("en_ga_10_a"))
    gf["road_pull10"] = nanf(g("pull_secs_10_a"))
    gf["road_trail2_rate"] = nanf(g("trail2_rate_10_a"))
    gf["road_lead2_rate"] = nanf(g("lead2_rate_10_a"))
    gf["home_en_gf10"] = nanf(g("en_gf_10_h"))
    gf["home_lead2_rate"] = nanf(g("lead2_rate_10_h"))
    gf["road_save_pct10"] = nanf(g("sv_pct_10_a"))
    gf["road_sh_pct10"] = nanf(g("sh_pct_10_a"))
    gf["road_pp_against10"] = nanf(g("ppg_against_10_a"))
    gf["home_pp_for10"] = nanf(g("ppg_for_10_h"))
    gf["road_close_rate10"] = nanf(g("close_rate_10_a"))
    gf["road_blowout_rate10"] = nanf(g("blowout_rate_10_a"))
    gf["road_gf10"] = nanf(g("gf_10_a"))
    gf["home_gf10"] = nanf(g("gf_10_h"))
    b2b = gf["road_b2b"].to_numpy(float)
    bk = gf["road_backup"].to_numpy(float)
    hr = gf["home_rested"].to_numpy(float)
    hp = gf["home_pace"].to_numpy(float)
    rp = gf["road_pace"].to_numpy(float)
    tsd = gf["road_tot_sd"].to_numpy(float)
    ren = gf["road_en_ga10"].to_numpy(float)
    hen = gf["home_en_gf10"].to_numpy(float)
    gf["road_b2b_x_backup"] = b2b * bk
    gf["road_b2b_x_home_rested"] = b2b * hr
    gf["road_b2b_x_home_pace"] = b2b * hp
    gf["road_backup_x_home_pace"] = bk * hp
    gf["home_rested_x_home_pace"] = hr * hp
    trap3 = b2b * bk * hr
    gf["trap3"] = trap3
    gf["trap4_pace"] = trap3 * hp
    gf["road_b2b_x_tot_sd"] = b2b * tsd
    gf["trap3_x_tot_sd"] = trap3 * tsd
    gf["road_b2b_x_road_en_ga"] = b2b * ren
    gf["home_rested_x_home_en_gf"] = hr * hen
    return gf


def build_hist_games(game_feat):
    log("merging historical closing lines/outcomes from games_analysis.pkl ...")
    ga = pd.read_pickle(GAMES_ANALYSIS)
    ga["gid"] = ga["gid"].astype(str)
    ga = ga[ga["season"].isin([2023, 2024, 2025])].copy()
    ga["season_label"] = pd.to_numeric(ga["season"], errors="coerce").map(SEASON_MAP)
    ga["total_out"] = pd.to_numeric(ga["gf_h_fin"], errors="coerce") + pd.to_numeric(
        ga["ga_h_fin"], errors="coerce")
    ga["margin_out"] = pd.to_numeric(ga["gf_h_fin"], errors="coerce") - pd.to_numeric(
        ga["ga_h_fin"], errors="coerce")
    cols = ["gid", "season_label", "total_out", "margin_out", "close_tot", "close_p_over",
            "close_p_ml", "close_p_pl_fav", "close_pl_fav_home", "close_d_pl_fav",
            "close_d_pl_dog"]
    cols = [c for c in cols if c in ga.columns]
    hist = ga[cols].merge(game_feat, on=["gid", "season_label"], how="inner")
    # Outcome cross-check vs team_games scores carried in game_feat.
    if len(hist):
        ok = ((hist["total_out"] == hist["home_score"].to_numpy(float)
               + hist["away_score"].to_numpy(float))).mean()
        log(f"hist games={len(hist):,} team_games_score_match={ok:.4f} "
            f"seasons={hist['season_label'].value_counts().to_dict()}")
    hist = add_derived_features(hist)
    hist["date"] = hist["date_et"].astype(str)
    hist["gid"] = hist["gid"].astype(str)
    return hist


# ---------------------------------------------------------------------------
# B1_market_close anchor distributions (real closing market lines)
# ---------------------------------------------------------------------------
def fit_b1_total(df):
    d = df[np.isfinite(pd.to_numeric(df["total_out"], errors="coerce"))
           & np.isfinite(pd.to_numeric(df["close_tot"], errors="coerce"))
           & np.isfinite(pd.to_numeric(df["close_p_over"], errors="coerce"))].copy()
    y = d["total_out"].to_numpy(float)
    L0 = d["close_tot"].to_numpy(float)
    p0 = np.clip(d["close_p_over"].to_numpy(float), 0.02, 0.98)

    def nll(th):
        sig = math.exp(float(th[0]))
        nu = 2.0 + math.exp(float(th[1]))
        mu = L0 + sig * tdist.ppf(p0, nu)
        z = (y - mu) / sig
        try:
            return float(-np.sum(tdist.logpdf(z, nu) - math.log(sig)))
        except Exception:
            return 1e12

    best = None
    for x0 in ([math.log(2.3), math.log(4.0)], [math.log(1.8), math.log(8.0)]):
        try:
            res = minimize(nll, x0, method="L-BFGS-B",
                           bounds=[(math.log(0.5), math.log(8.0)),
                                   (math.log(0.05), math.log(18.0))])
            if best is None or res.fun < best.fun:
                best = res
        except Exception:
            continue
    sig = math.exp(float(best.x[0]))
    nu = 2.0 + math.exp(float(best.x[1]))
    return dict(sigma=sig, nu=nu, n=int(len(d)),
                nll=float(best.fun), converged=bool(best.success))


def b1_total_params(gdf, b1):
    """Return per-game market-implied location mu so P(T>close_tot)=close_p_over."""
    L0 = pd.to_numeric(gdf["close_tot"], errors="coerce").to_numpy(float)
    p0 = np.clip(pd.to_numeric(gdf["close_p_over"], errors="coerce").to_numpy(float),
                 0.02, 0.98)
    sig = float(b1["sigma"]); nu = float(b1["nu"])
    return L0 + sig * tdist.ppf(p0, nu), sig, nu


def p_b1_total(lines, mu, sig, nu):
    L = np.asarray(lines, float); mu = np.asarray(mu, float)
    sig = np.broadcast_to(np.asarray(sig, float), L.shape)
    return tdist.sf((L - mu) / sig, nu)


def spread_anchor(p_win, p_pl, nu):
    """Solve location/scale of favorite margin Student-t matching P(M>0), P(M>1.5)."""
    pw = np.clip(np.asarray(p_win, float), 0.02, 0.98)
    pp = np.clip(np.asarray(p_pl, float), 0.005, 0.97)
    a = tdist.ppf(1.0 - pw, nu)
    b = tdist.ppf(1.0 - pp, nu)
    diff = b - a
    ok = diff > 1e-5
    sig = np.where(ok, 1.5 / np.where(ok, diff, 1.0), np.nan)
    mu = -a * sig
    return mu, sig, ok


def b1_spread_fit(df):
    pml = pd.to_numeric(df["close_p_ml"], errors="coerce").to_numpy(float)
    home_fav = (pml >= 0.5).astype(float)
    plain = pd.to_numeric(df["close_p_pl_fav"], errors="coerce").to_numpy(float)
    plhome = pd.to_numeric(df["close_pl_fav_home"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(df["margin_out"], errors="coerce").to_numpy(float)
    fav_mar = np.where(home_fav > 0.5, y, -y)
    p_win = np.where(home_fav > 0.5, pml, 1.0 - pml)
    ok = (np.isfinite(pml) & np.isfinite(plain) & np.isfinite(plhome)
          & np.isfinite(fav_mar) & (plhome == home_fav)
          & (np.abs(pml - 0.5) > 1e-6) & (plain < p_win - 1e-4))
    nu_grid = np.array([2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 16.0, 20.0,
                        30.0, 50.0, 80.0])
    best = None
    for nu in nu_grid:
        mu, sig, ok2 = spread_anchor(p_win[ok], plain[ok], nu)
        if ok2.sum() < 50:
            continue
        yy = fav_mar[ok][ok2]
        m2 = mu[ok2]; s2 = sig[ok2]
        z = (yy - m2) / s2
        try:
            nll = float(-np.sum(tdist.logpdf(z, nu) - np.log(s2)))
        except Exception:
            continue
        if best is None or nll < best[0]:
            best = (nll, float(nu), int(ok2.sum()))
    if best is None:
        return dict(nu=6.0, n=0, n_filtered=int(ok.sum()), nll=None)
    return dict(nu=best[1], n=best[2], n_filtered=int(ok.sum()), nll=best[0],
                favorite_rule="close_p_ml>=0.5; close_pl_fav_home must agree; close_p_pl_fav<close_p_win")


def p_b1_spread(lines, mu, sig, nu):
    L = np.asarray(lines, float); mu = np.asarray(mu, float)
    sig = np.broadcast_to(np.asarray(sig, float), L.shape)
    return tdist.sf((L - mu) / sig, nu)


# ---------------------------------------------------------------------------
# Logistic offset (residual logit) model helpers
# ---------------------------------------------------------------------------
def sigmoid(z):
    return expit(np.asarray(z, float))


def fit_scaler(df, cols):
    cols = list(cols)
    if not cols:
        return dict(cols=[], med=np.array([]), mean=np.array([]), sd=np.array([]))
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(cols=cols, med=med, mean=mean, sd=sd)


def apply_scaler(df, scaler):
    if not scaler["cols"]:
        return np.zeros((len(df), 0), dtype=float)
    cols = scaler["cols"]
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    return (X - scaler["mean"][None, :]) / scaler["sd"][None, :]


def fit_design(df, feats, tail=False):
    sc = fit_scaler(df, feats)
    des = dict(scaler=sc, tail=bool(tail), feats=list(feats))
    if tail:
        r = pd.to_numeric(df["rung_rel"], errors="coerce").to_numpy(float)
        r = r[np.isfinite(r)]
        des["rung_mean"] = float(r.mean()) if len(r) else 0.0
        des["rung_sd"] = float(r.std()) if len(r) > 0 and r.std() > 1e-8 else 1.0
    return des


def apply_design(df, des):
    Z = apply_scaler(df, des["scaler"])
    if des["tail"]:
        if Z.shape[1] == 0:
            return Z
        r = pd.to_numeric(df["rung_rel"], errors="coerce").to_numpy(float)
        r = np.where(np.isfinite(r), r, des["rung_mean"])
        r = (r - des["rung_mean"]) / des["rung_sd"]
        Z = np.column_stack([Z, Z * r[:, None]])
    return Z


def logistic_offset_fit(X, offset, y, l2=2.0):
    X = np.asarray(X, float); offset = np.asarray(offset, float)
    y = np.asarray(y, float)
    n, p = X.shape
    Z = np.column_stack([np.ones(n), X])
    pen = np.full(p + 1, float(l2)); pen[0] = 0.0
    pen = pen + 1e-6
    beta = np.zeros(p + 1)

    def obj(b):
        p_hat = np.clip(sigmoid(offset + Z @ b), 1e-9, 1 - 1e-9)
        nll = -np.sum(y * np.log(p_hat) + (1 - y) * np.log(1 - p_hat))
        return float(nll + 0.5 * float(l2) * np.sum(b[1:] ** 2))

    for _ in range(80):
        pr = sigmoid(offset + Z @ beta)
        w = np.clip(pr * (1.0 - pr), 1e-6, None)
        grad = Z.T @ (pr - y) + pen * beta
        H = (Z * w[:, None]).T @ Z + np.diag(pen)
        try:
            step = np.linalg.solve(H, grad)
        except Exception:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        if not np.all(np.isfinite(step)):
            break
        # Backtracking line search.
        cur = obj(beta)
        alpha = 1.0
        ok = False
        for _ls in range(25):
            cand = beta - alpha * step
            if obj(cand) <= cur + 1e-12:
                beta = cand; ok = True; break
            alpha *= 0.5
        if not ok or np.max(np.abs(alpha * step)) < 1e-7:
            break
    return beta


def logistic_offset_predict(X, offset, beta):
    X = np.asarray(X, float); offset = np.asarray(offset, float)
    n = len(offset)
    Z = np.column_stack([np.ones(n), X]) if X.shape[1] > 0 else np.ones((n, 1))
    return sigmoid(offset + Z @ np.asarray(beta, float))


def prep_hist_total(df):
    d = df.copy()
    d["total_out"] = pd.to_numeric(d["total_out"], errors="coerce")
    d["close_tot"] = pd.to_numeric(d["close_tot"], errors="coerce")
    d["close_p_over"] = pd.to_numeric(d["close_p_over"], errors="coerce")
    d = d[np.isfinite(d["total_out"]) & np.isfinite(d["close_tot"])
          & np.isfinite(d["close_p_over"])].copy()
    d["date"] = d["date_et"].astype(str)
    d["gid"] = d["gid"].astype(str)
    return d


def prep_hist_spread(df):
    d = df.copy()
    pml = pd.to_numeric(d["close_p_ml"], errors="coerce").to_numpy(float)
    plain = pd.to_numeric(d["close_p_pl_fav"], errors="coerce").to_numpy(float)
    plhome = pd.to_numeric(d["close_pl_fav_home"], errors="coerce").to_numpy(float)
    mar = pd.to_numeric(d["margin_out"], errors="coerce").to_numpy(float)
    home_fav = (pml >= 0.5)
    p_win = np.where(home_fav, pml, 1.0 - pml)
    fav_mar = np.where(home_fav, mar, -mar)
    ok = (np.isfinite(pml) & np.isfinite(plain) & np.isfinite(plhome)
          & np.isfinite(mar) & (plhome == home_fav.astype(float))
          & (np.abs(pml - 0.5) > 1e-6) & (plain < p_win - 1e-4))
    d = d[ok].copy()
    d["home_fav"] = home_fav[ok].astype(float)
    d["fav_margin"] = fav_mar[ok]
    d["p_fav_win"] = p_win[ok]
    d["p_fav_pl15"] = plain[ok]
    d["fav_team"] = np.where(d["home_fav"].to_numpy(float) > 0.5,
                              d["home_team"].astype(str), d["away_team"].astype(str))
    d["date"] = d["date_et"].astype(str)
    d["gid"] = d["gid"].astype(str)
    return d


def expand_total(df, lines, b1):
    lines = np.asarray(lines, float)
    n = len(df); nl = len(lines)
    idx = np.repeat(np.arange(n), nl)
    L = np.tile(lines, n)
    mu, sig, nu = b1_total_params(df, b1)
    mu_r = np.asarray(mu, float)[idx]
    p = np.clip(tdist.sf((L - mu_r) / sig, nu), 1e-6, 1.0 - 1e-6)
    out = df.iloc[idx].copy()
    out["line"] = L
    out["y"] = (out["total_out"].to_numpy(float) > L).astype(float)
    out["p_b1"] = p
    out["offset"] = logit(p)
    out["rung_rel"] = L - out["close_tot"].to_numpy(float)
    return out


def expand_spread(df, lines, b1):
    lines = np.asarray(lines, float)
    n = len(df); nl = len(lines)
    idx = np.repeat(np.arange(n), nl)
    L = np.tile(lines, n)
    nu = float(b1["nu"])
    mu, sig, ok = spread_anchor(df["p_fav_win"].to_numpy(float),
                                df["p_fav_pl15"].to_numpy(float), nu)
    mu_r = np.asarray(mu, float)[idx]
    sig_r = np.asarray(sig, float)[idx]
    p = np.clip(tdist.sf((L - mu_r) / sig_r, nu), 1e-6, 1.0 - 1e-6)
    out = df.iloc[idx].copy()
    out["line"] = L
    out["y"] = (out["fav_margin"].to_numpy(float) > L).astype(float)
    out["p_b1"] = p
    out["offset"] = logit(p)
    out["rung_rel"] = L - 1.5
    return out


def band_masks(p_base):
    p = np.asarray(p_base, float)
    return [("all", np.ones(len(p), dtype=bool)),
            ("le35", p <= 0.35),
            ("b35_65", (p > 0.35) & (p <= 0.65))]


def add_score_tests(part, family, spec_name, market, fold, z, p_model, p_base,
                    baseline, boot_key_prefix, min_n=MIN_CELL_N):
    out = []
    lm = {"brier": (np.asarray(p_model, float) - z["y"].to_numpy(float)) ** 2,
          "logloss": _ll(p_model, z["y"].to_numpy(float))}
    lb = {"brier": (np.asarray(p_base, float) - z["y"].to_numpy(float)) ** 2,
          "logloss": _ll(p_base, z["y"].to_numpy(float))}
    masks = band_masks(p_base)
    gidv = z["gid"].astype(str).to_numpy()
    datev = z["date"].astype(str).to_numpy()
    for metric in ("brier", "logloss"):
        for band, mask in masks:
            mask = np.asarray(mask, bool) & np.isfinite(lm[metric]) & np.isfinite(lb[metric])
            if mask.sum() < min_n:
                continue
            dv = (lm[metric] - lb[metric])[mask]
            for cl_name, clv_full in (("gid", gidv), ("date", datev)):
                clv = clv_full[mask]
                bd = BOOT.mean_delta(dv, clv,
                                     key=(part, boot_key_prefix, band, cl_name, market, fold))
                rec = dict(
                    id=f"{part}|{spec_name}|{market}|{fold}|{metric}|{band}|{cl_name}",
                    part=part, family=family, kind="score", sport="NHL",
                    group=spec_name, market=market, fold=fold, metric=metric,
                    band=band, cluster=cl_name, baseline=baseline,
                    n=int(mask.sum()), n_games=int(pd.Series(gidv[mask]).nunique()),
                    n_dates=int(pd.Series(datev[mask]).nunique()),
                    delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                    base_loss=float(np.mean(lb[metric][mask])),
                    model_loss=float(np.mean(lm[metric][mask])), status="ok")
                TESTS.append(rec); out.append(rec)
    return out


def summarize_regimes(hist_all, pace_thr):
    total_df = prep_hist_total(hist_all)
    spread_df = prep_hist_spread(hist_all)
    regs = [
        ("all", np.ones(len(total_df), dtype=bool)),
        ("road_b2b", total_df["road_b2b"].to_numpy(float) == 1),
        ("road_b2b_backup", (total_df["road_b2b"].to_numpy(float) == 1)
         & (total_df["road_backup"].to_numpy(float) == 1)),
        ("road_b2b_home_rested", (total_df["road_b2b"].to_numpy(float) == 1)
         & (total_df["home_rested"].to_numpy(float) == 1)),
        ("fatigue_trap", total_df["trap3"].to_numpy(float) == 1),
        ("fatigue_trap_pace", (total_df["trap3"].to_numpy(float) == 1)
         & (total_df["home_pace"].to_numpy(float) >= pace_thr)),
        ("road_b2b_high_pace", (total_df["road_b2b"].to_numpy(float) == 1)
         & (total_df["home_pace"].to_numpy(float) >= pace_thr)),
    ]
    rows = []
    for name, m in regs:
        d = total_df.loc[m]
        if len(d) == 0:
            continue
        ds = spread_df[spread_df["gid"].isin(set(d["gid"]))] if len(spread_df) else spread_df
        rows.append(dict(
            regime=name, n_games=int(len(d)),
            mean_total=float(d["total_out"].mean()),
            p_over_65=float((d["total_out"] > 6.5).mean()),
            p_over_75=float((d["total_out"] > 7.5).mean()),
            mean_margin_abs=float(d["margin_out"].abs().mean()),
            p_fav_cover15=(float((ds["fav_margin"] > 1.5).mean()) if len(ds) else None),
            p_fav_cover25=(float((ds["fav_margin"] > 2.5).mean()) if len(ds) else None),
            n_spread_games=int(len(ds)),
            mean_en_ga10=float(pd.to_numeric(d["road_en_ga10"], errors="coerce").mean()),
            mean_home_pace=float(pd.to_numeric(d["home_pace"], errors="coerce").mean()),
        ))
    return rows


def run_hist_models(hist):
    log("=== Historical F1/F2 walk-forward models vs B1_market_close ===")
    hist_total = prep_hist_total(hist)
    hist_spread = prep_hist_spread(hist)
    log(f"hist valid: total={len(hist_total):,} spread={len(hist_spread):,}")
    hist_summaries = []
    final_models = {}
    for market, df_m, train_lines, core_lines, expand_fn, fit_fn in [
        ("total", hist_total, TRAIN_RUNGS_TOTAL, CORE_RUNGS_TOTAL, expand_total, fit_b1_total),
        ("spread", hist_spread, TRAIN_RUNGS_SPREAD, CORE_RUNGS_SPREAD, expand_spread, b1_spread_fit),
    ]:
        for fold in FOLDS:
            fname = fold["name"]
            tr = df_m[df_m["season_label"].isin(fold["train"])].copy()
            te = df_m[df_m["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  skip {market} {fname}: train={len(tr)} test={len(te)}")
                continue
            b1 = fit_fn(tr)
            ztr = expand_fn(tr, train_lines, b1)
            zte = expand_fn(te, core_lines, b1)
            p_base = zte["p_b1"].to_numpy(float)
            log(f"  {market} {fname}: train_g={len(tr)} test_g={len(te)} "
                f"b1={{{', '.join(f'{k}={v:.4f}' if isinstance(v, float) else f'{k}={v}' for k, v in b1.items() if k in ('sigma','nu','n'))}}} "
                f"test_rows={len(zte)}")
            for spec in SPECS:
                feats = spec["feats"]
                des = fit_design(ztr, feats, tail=spec["tail"])
                Xtr = apply_design(ztr, des)
                beta = logistic_offset_fit(Xtr, ztr["offset"].to_numpy(float),
                                           ztr["y"].to_numpy(float), l2=spec["l2"])
                Xte = apply_design(zte, des)
                p_model = logistic_offset_predict(Xte, zte["offset"].to_numpy(float), beta)
                add_score_tests("hist", f"hist_{market}", spec["name"], market, fname,
                                zte, p_model, p_base, "B1_MARKET_CLOSE",
                                boot_key_prefix=f"hist_{market}_{fname}")
                hist_summaries.append(dict(
                    market=market, fold=fname, spec=spec["name"],
                    n_train_games=int(len(tr)), n_train_rows=int(len(ztr)),
                    n_test_games=int(len(te)), n_test_rows=int(len(zte)),
                    baseline="B1_MARKET_CLOSE", b1_sigma=b1.get("sigma"), b1_nu=b1.get("nu"),
                    base_brier=float(np.mean((p_base - zte["y"].to_numpy(float)) ** 2)),
                    model_brier=float(np.mean((p_model - zte["y"].to_numpy(float)) ** 2)),
                    base_ll=float(np.mean(_ll(p_base, zte["y"].to_numpy(float)))),
                    model_ll=float(np.mean(_ll(p_model, zte["y"].to_numpy(float)))),
                    mean_p_base=float(np.mean(p_base)), mean_p_model=float(np.mean(p_model)),
                    hit_rate=float(zte["y"].mean())))
        # Final fit on all historical seasons for F3 application.
        b1_full = fit_fn(df_m)
        ztr_full = expand_fn(df_m, train_lines, b1_full)
        spec_store = {}
        for spec in SPECS:
            des = fit_design(ztr_full, spec["feats"], tail=spec["tail"])
            Xtr = apply_design(ztr_full, des)
            beta = logistic_offset_fit(Xtr, ztr_full["offset"].to_numpy(float),
                                       ztr_full["y"].to_numpy(float), l2=spec["l2"])
            spec_store[spec["name"]] = dict(design=des, beta=beta)
        final_models[market] = dict(b1=b1_full, specs=spec_store, n_games=int(len(df_m)))
        log(f"  final {market} fit: n_games={len(df_m)} b1={{{', '.join(f'{k}={v:.4f}' if isinstance(v, float) else f'{k}={v}' for k, v in b1_full.items() if k in ('sigma','nu','n'))}}}")
    return hist_summaries, final_models


def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    d = utc_to_et_date(ts)
                    if d:
                        res_dates.add(d)
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def load_f3_panel():
    log("scanning quote_time_log + results.jsonl (full F3 coverage + NHL series) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    try:
        con.execute("PRAGMA memory_limit='2GB'")
        con.execute("PRAGMA threads=1")
    except Exception:
        pass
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
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]),
                            unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; "
              "ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded."))
    log(f"coverage legs={cov_all['legs']:,} dates={cov_all['et_dates']} "
        f"results={n_res:,}/{len(res_dates)} dates gate={full_gate}")
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, pregame, ask_valid,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60),
                                      minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD','KXNHLGAME')
              AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title,
               max(yes_sub_title) sub, max(line) line, max(game_key) gk,
               max(sd) sd, max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN yes_bid END) yb,
               max(CASE WHEN side='yes' THEN yes_ask END) ya,
               max(CASE WHEN side='no' THEN no_bid END) nb,
               max(CASE WHEN side='no' THEN no_ask END) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = pd.to_datetime(qdf["sd"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["line", "yb", "ya", "nb", "na"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf = qdf[~qdf["sd"].isin(NOV_EXCL)].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1)
              & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["gk"] = qdf["gk"].astype(str)
    qdf = qdf.sort_values(["series", "gk", "line", "ticker"]).reset_index(drop=True)
    cov_by_series = {}
    for s in ["KXNHLTOTAL", "KXNHLSPREAD", "KXNHLGAME"]:
        z = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(
            settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()) if len(z) else 0,
            games=int(z["gk"].nunique()) if len(z) else 0,
            et_dates=int(z["sd"].nunique()) if len(z) else 0,
            date_min=str(z["sd"].min()) if len(z) else None,
            date_max=str(z["sd"].max()) if len(z) else None,
            results_jsonl_settled_tickers=int(sum(1 for k in res_map if k.startswith(s + "-"))))
    log(f"NHL quote panel rows={len(qdf):,} games={qdf['gk'].nunique()} "
        f"dates={qdf['sd'].nunique()} {cov_by_series}")
    return qdf, coverage, cov_by_series, res_map


def parse_game_key(gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in NHL_CODE and r in NHL_CODE:
                sols.append((NHL_CODE[l], NHL_CODE[r]))
        if sols:
            return sols[0]
    except Exception:
        pass
    return None


def _team_from_spread_ticker(ticker, title):
    try:
        suf = str(ticker).split("-")[-1]
        code = re.sub(r"\d+$", "", suf)
        if code in NHL_CODE:
            return NHL_CODE[code]
    except Exception:
        pass
    tname = str(title).split(" wins by over")[0].strip()
    return TITLE_TO_ABBR.get(tname)


def _team_from_game_ticker(ticker):
    try:
        code = str(ticker).split("-")[-1]
        if code in NHL_CODE:
            return NHL_CODE[code]
    except Exception:
        pass
    return None


def build_f3_games(qdf, box_g, game_feat):
    log("mapping F3 Kalshi games -> box games (ET slate_date + team pair) ...")
    b = box_g.copy()
    b["gid"] = b["gid"].astype(str)
    b["date_et"] = b["date_et"].astype(str)
    idx = {}
    for r in b.itertuples(index=False):
        idx.setdefault((str(r.date_et), frozenset({str(r.home_team), str(r.away_team)})), r.gid)
    gks = qdf.groupby("gk").agg(sd=("sd", "first")).reset_index()
    rows = []
    n_unmapped = 0
    date_offsets = collections.Counter()
    for r in gks.itertuples(index=False):
        pair = parse_game_key(r.gk)
        if pair is None:
            n_unmapped += 1; continue
        pair_set = frozenset(pair)
        sd = str(r.sd)
        gid = idx.get((sd, pair_set))
        off_used = 0
        if gid is None:
            for off in (-1, 1):
                try:
                    sd2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                    gid = idx.get((sd2, pair_set))
                except Exception:
                    gid = None
                if gid is not None:
                    off_used = off; break
        if gid is None:
            n_unmapped += 1; continue
        date_offsets[off_used] += 1
        rows.append(dict(gk=r.gk, sd=sd, gid=gid))
    mp = pd.DataFrame(rows)
    if not len(mp):
        return pd.DataFrame(), dict(n_gks=int(len(gks)), n_mapped=0, n_unmapped=n_unmapped)
    bg = b.rename(columns={"date_et": "box_date_et"})
    fg = mp.merge(bg, on="gid", how="left")
    fg = fg.rename(columns={"sd": "date_et"})
    # F3 game features (strictly pre-tip from combined team log).
    fcols = [c for c in game_feat.columns if c not in ("home_score", "away_score", "date_et",
                                                       "season_label")]
    gf = game_feat.copy()
    gf["gid"] = gf["gid"].astype(str)
    fg["gid"] = fg["gid"].astype(str)
    fg = fg.merge(gf[fcols], on="gid", how="left", suffixes=("", "_gf"))
    # Market main total per game.
    qt = qdf[qdf["series"] == "KXNHLTOTAL"].copy()
    qt["dev"] = (qt["mid_yes"] - 0.5).abs()
    qt = qt.sort_values(["gk", "dev", "line", "ticker"], kind="mergesort")
    mt = qt.groupby("gk", sort=True).first().reset_index()[ ["gk", "line", "mid_yes", "ticker"] ]
    mt = mt.rename(columns={"line": "main_total", "mid_yes": "main_total_mid"})
    fg = fg.merge(mt, on="gk", how="left")
    n_rungs = qt.groupby("gk")["ticker"].nunique().rename("n_total_rungs").reset_index()
    fg = fg.merge(n_rungs, on="gk", how="left")
    # Moneyline mids per game (team abbreviation from ticker suffix).
    qg = qdf[qdf["series"] == "KXNHLGAME"].copy()
    qg["team_abbr"] = [_team_from_game_ticker(t) for t in qg["ticker"]]
    qg = qg[qg["team_abbr"].notna()].copy()
    ml_rows = []
    for gk, z in qg.groupby("gk"):
        pair = parse_game_key(gk)
        if pair is None:
            continue
        d = dict(gk=gk)
        for r in z.itertuples(index=False):
            ta = str(r.team_abbr)
            if ta in pair:
                d["ml_mid_" + ta] = float(r.mid_yes)
        ml_rows.append(d)
    if ml_rows:
        ml = pd.DataFrame(ml_rows)
        fg = fg.merge(ml, on="gk", how="left")
    # Spread mids by team+line.
    qs = qdf[qdf["series"] == "KXNHLSPREAD"].copy()
    qs["team_abbr"] = [_team_from_spread_ticker(t, ti) for t, ti in
                        zip(qs["ticker"], qs["title"])]
    qs = qs[qs["team_abbr"].notna()].copy()
    # Map team spread 1.5/2.5 mids.
    sp_rows = []
    for gk, z in qs.groupby("gk"):
        d = dict(gk=gk)
        for r in z.itertuples(index=False):
            line = float(r.line)
            if line in (1.5, 2.5):
                key = f"sp_mid_{r.team_abbr}_{str(line).replace('.', '')}"
                d[key] = float(r.mid_yes)
        sp_rows.append(d)
    if sp_rows:
        sp = pd.DataFrame(sp_rows)
        fg = fg.merge(sp, on="gk", how="left")
    # Determine favorite from ML mid when both teams available, else 1.5 spread mid.
    def pick_ml(r):
        ht = str(r.home_team); at = str(r.away_team)
        ph = float(pd.to_numeric(pd.Series([getattr(r, "ml_mid_" + ht, np.nan)]),
                                 errors="coerce").iloc[0])
        pa = float(pd.to_numeric(pd.Series([getattr(r, "ml_mid_" + at, np.nan)]),
                                 errors="coerce").iloc[0])
        if np.isfinite(ph) and np.isfinite(pa):
            if ph >= pa:
                return ht, float(ph), float(pa), "moneyline"
            return at, float(pa), float(ph), "moneyline"
        p15h = float(pd.to_numeric(pd.Series([getattr(r, f"sp_mid_{ht}_15", np.nan)]),
                                   errors="coerce").iloc[0])
        p15a = float(pd.to_numeric(pd.Series([getattr(r, f"sp_mid_{at}_15", np.nan)]),
                                   errors="coerce").iloc[0])
        if np.isfinite(p15h) and np.isfinite(p15a):
            if p15h >= p15a:
                return ht, np.nan, np.nan, "spread15"
            return at, np.nan, np.nan, "spread15"
        return None, np.nan, np.nan, "none"
    favs = [pick_ml(r) for r in fg.itertuples(index=False)]
    fg["fav_team"] = [x[0] for x in favs]
    fg["fav_source"] = [x[3] for x in favs]
    fg["p_fav_win"] = [x[1] if np.isfinite(x[1]) else np.nan for x in favs]
    # If ML missing use spread 1.5 mid as win proxy; mark source.
    for i, r in enumerate(fg.itertuples(index=False)):
        fav = r.fav_team
        if fav is None:
            continue
        if not np.isfinite(fg.at[i, "p_fav_win"]):
            p15 = getattr(r, f"sp_mid_{fav}_15", np.nan)
            fg.at[i, "p_fav_win"] = pd.to_numeric(pd.Series([p15]), errors="coerce").iloc[0]
        ppl = getattr(r, f"sp_mid_{fav}_15", np.nan)
        fg.at[i, "p_fav_pl15"] = pd.to_numeric(pd.Series([ppl]), errors="coerce").iloc[0]
    # Outcomes for favorite margin.
    is_home_fav = (fg["fav_team"].astype(str) == fg["home_team"].astype(str))
    fg["home_fav"] = is_home_fav.astype(float)
    fg["fav_margin"] = np.where(is_home_fav, fg["home_score"] - fg["away_score"],
                                 fg["away_score"] - fg["home_score"])
    fg["total_out"] = fg["home_score"] + fg["away_score"]
    fg["margin_out"] = fg["home_score"] - fg["away_score"]
    stats = dict(n_gks=int(len(gks)), n_mapped=int(len(fg)), n_unmapped=int(n_unmapped),
                 date_offsets={str(k): int(v) for k, v in date_offsets.items()},
                 fav_source=fg["fav_source"].value_counts().to_dict(),
                 main_total_missing=int(fg["main_total"].isna().sum()),
                 fav_missing=int(fg["fav_team"].isna().sum()),
                 p_fav_pl15_missing=int(pd.to_numeric(fg["p_fav_pl15"], errors="coerce").isna().sum()))
    log(f"F3 mapping: {stats}")
    return fg, stats


def apply_f3_models(fg, qdf, final_models):
    log("applying historical market-anchor + residual-logit models to F3 legs ...")
    # --- Total legs (all lines >= 6.5 kept; core 6.5/7.5 formal).
    qt = qdf[qdf["series"] == "KXNHLTOTAL"].copy()
    qt["line"] = pd.to_numeric(qt["line"], errors="coerce")
    qt = qt[qt["line"] >= 6.5].copy()
    tcols = ["gk", "gid", "date_et", "home_team", "away_team", "total_out", "main_total",
             "main_total_mid", "fav_margin", "fav_team"] + [
        c for c in FEATURES_CREATIVE if c in fg.columns]
    tg = fg[tcols].copy()
    tot_rows = qt.merge(tg, on="gk", how="inner")
    # Market-anchor probabilities via final total B1.
    b1t = final_models["total"]["b1"]
    sig_t = float(b1t["sigma"]); nu_t = float(b1t["nu"])
    L0 = pd.to_numeric(tot_rows["main_total"], errors="coerce").to_numpy(float)
    m0 = np.clip(pd.to_numeric(tot_rows["main_total_mid"], errors="coerce").to_numpy(float),
                 0.02, 0.98)
    mu_t = L0 + sig_t * tdist.ppf(m0, nu_t)
    Lleg = pd.to_numeric(tot_rows["line"], errors="coerce").to_numpy(float)
    p_b1 = np.clip(tdist.sf((Lleg - mu_t) / sig_t, nu_t), 1e-6, 1 - 1e-6)
    tot_rows["p_b1_anchor"] = p_b1
    tot_rows["offset"] = logit(p_b1)
    tot_rows["rung_rel"] = Lleg - L0
    tot_rows["y_yes"] = (pd.to_numeric(tot_rows["total_out"], errors="coerce").to_numpy(float) > Lleg).astype(float)
    tot_rows["market_type"] = "total"
    tot_rows["market_subset"] = np.where(np.isin(Lleg, CORE_RUNGS_TOTAL), "tot_core", "tot_ge65")
    tot_rows["is_core"] = np.isin(Lleg, CORE_RUNGS_TOTAL)
    for spec in SPECS:
        st = final_models["total"]["specs"][spec["name"]]
        X = apply_design(tot_rows, st["design"])
        tot_rows["p_" + spec["name"]] = logistic_offset_predict(
            X, tot_rows["offset"].to_numpy(float), st["beta"])
    tot_rows["gid"] = tot_rows["gid"].astype(str)
    tot_rows["date"] = tot_rows["date_et"].astype(str)

    # --- Favorite alt-spread legs (1.5 and 2.5).
    qs = qdf[qdf["series"] == "KXNHLSPREAD"].copy()
    qs["line"] = pd.to_numeric(qs["line"], errors="coerce")
    qs["team_abbr"] = [_team_from_spread_ticker(t, ti) for t, ti in
                        zip(qs["ticker"], qs["title"])]
    qs = qs[qs["line"].isin(CORE_RUNGS_SPREAD)].copy()
    scols = ["gk", "gid", "date_et", "home_team", "away_team", "fav_team", "home_fav",
             "fav_margin", "p_fav_win", "p_fav_pl15"] + [
        c for c in FEATURES_CREATIVE if c in fg.columns]
    sg = fg[scols].copy()
    spr = qs.merge(sg, on="gk", how="inner")
    spr = spr[spr["team_abbr"].astype(str) == spr["fav_team"].astype(str)].copy()
    nu_s = float(final_models["spread"]["b1"]["nu"])
    mu_s, sig_s, ok_s = spread_anchor(
        pd.to_numeric(spr["p_fav_win"], errors="coerce").to_numpy(float),
        pd.to_numeric(spr["p_fav_pl15"], errors="coerce").to_numpy(float), nu_s)
    Lsp = pd.to_numeric(spr["line"], errors="coerce").to_numpy(float)
    p_b1s = np.clip(tdist.sf((Lsp - mu_s) / sig_s, nu_s), 1e-6, 1 - 1e-6)
    spr["p_b1_anchor"] = p_b1s
    spr["offset"] = logit(p_b1s)
    spr["rung_rel"] = Lsp - 1.5
    spr["y_yes"] = (pd.to_numeric(spr["fav_margin"], errors="coerce").to_numpy(float) > Lsp).astype(float)
    spr["market_type"] = "spread"
    spr["market_subset"] = "spread_core"
    spr["is_core"] = True
    for spec in SPECS:
        st = final_models["spread"]["specs"][spec["name"]]
        X = apply_design(spr, st["design"])
        spr["p_" + spec["name"]] = logistic_offset_predict(
            X, spr["offset"].to_numpy(float), st["beta"])
    spr["gid"] = spr["gid"].astype(str)
    spr["date"] = spr["date_et"].astype(str)
    spr["tot_core"] = False
    tot_rows["spread_core"] = False
    tot_rows["tot_ge65"] = True
    tot_rows["tot_core"] = tot_rows["is_core"]
    spr["tot_ge65"] = False
    spr["tot_core"] = False
    spr["spread_core"] = True
    common = [c for c in tot_rows.columns if c in spr.columns]
    legs = pd.concat([tot_rows[common], spr[common]], ignore_index=True)
    # Game-level regime flags (from fg) merged by gid.
    reg_cols = ["gid", "road_b2b", "road_backup", "home_rested", "home_pace", "trap3",
                "trap4_pace", "road_rest", "home_rest", "road_pace"]
    reg_cols = [c for c in reg_cols if c in fg.columns]
    legs = legs.drop(columns=[c for c in reg_cols if c != "gid" and c in legs.columns],
                     errors="ignore")
    legs = legs.merge(fg[reg_cols], on="gid", how="left", suffixes=("", "_g"))
    log(f"F3 leg panel: total_rows={len(tot_rows):,} total_core_rows={int(tot_rows['is_core'].sum()):,} "
        f"spread_rows={len(spr):,} combined_legs={len(legs):,} "
        f"games={legs['gid'].nunique()} dates={legs['date'].nunique()}")
    return legs, tot_rows, spr, ok_s


def run_f3_scoring(legs):
    log("=== F3 real-ask score tests (vs real Kalshi ask, clustered) ===")
    f3_summaries = []
    for market in ("total", "spread"):
        z = legs[legs["market_type"] == market].copy()
        if not len(z):
            continue
        z["y"] = pd.to_numeric(z["y_yes"], errors="coerce")
        z["gid"] = z["gid"].astype(str)
        z["date"] = z["date"].astype(str)
        p_base_ask = pd.to_numeric(z["ya"], errors="coerce").to_numpy(float)
        for spec in SPECS:
            p_model = pd.to_numeric(z["p_" + spec["name"]], errors="coerce").to_numpy(float)
            add_score_tests("f3", f"f3_score_{market}", spec["name"], market, "F3",
                            z, p_model, p_base_ask, "REAL_KALSHI_ASK",
                            boot_key_prefix=f"f3_{market}")
            yv = z["y_yes"].to_numpy(float)
            f3_summaries.append(dict(
                market=market, spec=spec["name"], fold="F3",
                n_legs=int(len(z)), n_games=int(z["gid"].nunique()),
                n_dates=int(z["date"].nunique()),
                mean_ask=float(np.mean(p_base_ask)),
                mean_mid=float(pd.to_numeric(z["mid_yes"], errors="coerce").mean()),
                mean_p_b1=float(pd.to_numeric(z["p_b1_anchor"], errors="coerce").mean()),
                mean_p_model=float(np.mean(p_model)), outcome_yes_rate=float(np.mean(yv)),
                brier_vs_ask=float(np.mean((p_model - yv) ** 2)) if False else float(
                    np.mean((p_model - yv) ** 2)),
                ll_vs_ask=float(np.mean(_ll(p_model, yv))),
                ask_brier=float(np.mean((p_base_ask - yv) ** 2)),
                ask_ll=float(np.mean(_ll(p_base_ask, yv))),
                p_b1_brier=float(np.mean((pd.to_numeric(z["p_b1_anchor"], errors="coerce").to_numpy(float) - yv) ** 2)),
                p_b1_ll=float(np.mean(_ll(pd.to_numeric(z["p_b1_anchor"], errors="coerce").to_numpy(float), yv))),
            ))
    log(f"  F3 scoring tests done; tests total={len(TESTS)}")
    return f3_summaries


def trade_table(sub, policy, pcol="p_" + PRIMARY_SPEC, edge_min=0.01):
    if sub is None or len(sub) < MIN_CELL_N:
        return None
    d = sub.copy()
    p = pd.to_numeric(d[pcol], errors="coerce").to_numpy(float)
    ya = pd.to_numeric(d["ya"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(d["na"], errors="coerce").to_numpy(float)
    yv = pd.to_numeric(d["y_yes"], errors="coerce").to_numpy(float)
    if policy == "yes":
        d["trade_side"] = "yes"; d["price"] = ya; d["won"] = (yv > 0.5)
        d["model_p"] = p
    elif policy == "no":
        d["trade_side"] = "no"; d["price"] = na; d["won"] = (yv < 0.5)
        d["model_p"] = 1.0 - p
    else:
        ey = p - ya - kalshi_fee(ya, TAKER)
        en = (1.0 - p) - na - kalshi_fee(na, TAKER)
        choose_yes = ey >= en
        best = np.where(choose_yes, ey, en)
        keep = best > edge_min
        if int(keep.sum()) < MIN_CELL_N:
            return None
        d = d.loc[keep].copy()
        cy = choose_yes[keep]
        d["trade_side"] = np.where(cy, "yes", "no")
        d["price"] = np.where(cy, ya[keep], na[keep])
        d["won"] = np.where(cy, (yv[keep] > 0.5), (yv[keep] < 0.5))
        d["model_p"] = np.where(cy, p[keep], 1.0 - p[keep])
    d["price"] = pd.to_numeric(d["price"], errors="coerce")
    d = d[(d["price"] > 0) & (d["price"] < 1) & d["price"].notna()].copy()
    if len(d) < MIN_CELL_N:
        return None
    keep_cols = [c for c in ["ticker", "gid", "date", "gk", "series", "market_type",
                             "line", "trade_side", "price", "won", "model_p", "ya", "na",
                             "mid_yes", "p_b1_anchor", "y_yes", "fav_team"]
                 if c in d.columns]
    return d[keep_cols].reset_index(drop=True)


def add_taker_tests(trades, arm_label, regime, subset, policy, spec_name):
    if trades is None or len(trades) < MIN_CELL_N:
        return []
    price = trades["price"].to_numpy(float)
    won = trades["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    out = []
    for cl_name, clv in (("gid", trades["gid"].astype(str).to_numpy()),
                         ("date", trades["date"].astype(str).to_numpy())):
        br = BOOT.ratio(profit, cost, clv, key=None)
        rec = dict(id=f"ROI|{arm_label}|taker|{cl_name}", part="f3", kind="roi",
                   family="f3_roi", arm=arm_label, regime=regime, subset=subset,
                   policy=policy, spec=spec_name, series="KXNHLTOTAL_KXNHLSPREAD",
                   fold="F3", liquidity="taker", cluster=cl_name,
                   n=int(len(trades)), n_games=int(trades["gid"].nunique()),
                   n_dates=int(trades["date"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], profit_sum=float(profit.sum()),
                   cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def run_f3_roi(legs, pace_thr):
    log("=== F3 real-ask taker ROI arms (exact ceil 0.07 fee; spread<=0.05) ===")
    rg = legs.copy()
    def boolcol(c):
        return pd.to_numeric(rg.get(c, np.nan), errors="coerce").fillna(0).to_numpy(float) > 0.5
    b2b = boolcol("road_b2b"); bk = boolcol("road_backup")
    hr = boolcol("home_rested"); trap = boolcol("trap3")
    hp = pd.to_numeric(rg.get("home_pace", np.nan), errors="coerce").to_numpy(float)
    regime_defs = [
        ("all", np.ones(len(rg), dtype=bool)),
        ("road_b2b", b2b),
        ("road_b2b_backup", b2b & bk),
        ("road_b2b_home_rested", b2b & hr),
        ("fatigue_trap", trap),
        ("fatigue_trap_pace", trap & (hp >= pace_thr)),
        ("road_b2b_high_pace", b2b & (hp >= pace_thr)),
    ]
    subset_defs = [
        ("tot_core", boolcol("tot_core")),
        ("tot_ge65", boolcol("tot_ge65")),
        ("spread_core", boolcol("spread_core")),
        ("combined_core", boolcol("tot_core") | boolcol("spread_core")),
    ]
    arm_rows = []
    arm_trades = []
    n_skipped = 0
    for rname, rmask in regime_defs:
        for sname, smask in subset_defs:
            mask = np.asarray(rmask, bool) & np.asarray(smask, bool)
            sub = rg.loc[mask].copy()
            if len(sub) < MIN_CELL_N:
                arm_rows.append(dict(arm=f"{rname}|{sname}|skipped", regime=rname,
                                     subset=sname, policy="-", n=int(len(sub)),
                                     status="skipped_n<30"))
                n_skipped += 1
                continue
            for policy in ("yes", "no", "edge"):
                tr = trade_table(sub, policy)
                arm_label = f"{rname}|{sname}|{policy}"
                if tr is None:
                    arm_rows.append(dict(arm=arm_label, regime=rname, subset=sname,
                                         policy=policy, n=int(len(sub)), status="skipped_edge_n<30"))
                    n_skipped += 1
                    continue
                tests = add_taker_tests(tr, arm_label, rname, sname, policy, PRIMARY_SPEC)
                arm_trades.append(dict(label=arm_label, trades=tr, regime=rname,
                                       subset=sname, policy=policy))
                g = [t for t in tests if t["cluster"] == "gid"]
                d = [t for t in tests if t["cluster"] == "date"]
                mmix = tr["market_type"].value_counts().to_dict() if "market_type" in tr.columns else {}
                arm_rows.append(dict(
                    arm=arm_label, regime=rname, subset=sname, policy=policy,
                    spec=PRIMARY_SPEC, n=tests[0]["n"], n_games=tests[0]["n_games"],
                    n_dates=tests[0]["n_dates"], avg_price=tests[0]["avg_price"],
                    hit_rate=tests[0]["hit_rate"], roi=tests[0]["roi"],
                    ci_gid=g[0]["ci"] if g else None, ci_date=d[0]["ci"] if d else None,
                    p_gid=g[0]["p_value"] if g else None, p_date=d[0]["p_value"] if d else None,
                    market_mix={str(k): int(v) for k, v in mmix.items()}, status="ok"))
    log(f"  ROI arms={len(arm_trades)} skipped={n_skipped} tests_total={len(TESTS)}")
    return arm_rows, arm_trades


def run_maker_sim(arm_trades):
    log("=== maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator) ===")
    out = dict(arms=[], matched_arms=0, shadow_rows=0, shadow_dates=0,
               shadow_series={}, generic_cell=None,
               note="raw shadow_quotes.db not touched; shadow_sim.parquet only")
    if not SHADOW_SIM.exists():
        out["error"] = "shadow_sim_missing"
        return out
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        out["error"] = str(e)
        log(f"  maker sim load failed: {e}")
        return out
    out["shadow_rows"] = int(len(sh))
    out["shadow_dates"] = int(sh["slate_date"].nunique()) if "slate_date" in sh else 0
    if "series" in sh.columns:
        out["shadow_series"] = {str(k): int(v) for k, v in
                                sh["series"].value_counts().to_dict().items()}
    if "sport" in sh.columns:
        out["shadow_sport_dates"] = {
            str(k): int(v) for k, v in
            sh.groupby("sport")["slate_date"].nunique().to_dict().items()}
    # Generic fill-conditional summary on the shadow cache (context only).
    try:
        st = ms.cell_stats(sh, "L_bid", "fill_bid", B=B_BOOT, seed=next_seed(), include_date=True)
        if st is not None:
            pt = st["point"]
            out["generic_cell"] = dict(
                limit_col="L_bid", fill_col="fill_bid",
                n=pt.get("n"), n_fill=pt.get("n_fill"),
                fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                roi_fill_ceil=pt.get("roi_fill_ceil"),
                roi_uncond_ceil=pt.get("roi_uncond_ceil"),
                ci_gid=st.get("ci_gid", {}).get("roi_fill_ceil"),
                ci_date=st.get("ci_date", {}).get("roi_fill_ceil"),
                p_pos_gid=st.get("ci_gid", {}).get("p_roi_fill_pos"),
                p_pos_date=st.get("ci_date", {}).get("p_roi_fill_pos"))
    except Exception as e:
        out["generic_error"] = str(e)
    # Merge each arm trade table with shadow rows (expect zero NHL total/spread overlap).
    sm_cols = ["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c",
               "fill_1c", "ask"]
    sm = sh[[c for c in sm_cols if c in sh.columns]].copy()
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        tr2 = tr.copy()
        tr2["side"] = tr2["trade_side"]
        m = tr2.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        n_match = int(len(m))
        rec = dict(arm=arm["label"], n_trades=int(len(tr)), n_matched=n_match,
                   cov=float(n_match / max(len(tr), 1)))
        if n_match >= MIN_CELL_N:
            out["matched_arms"] += 1
            try:
                m["hit"] = m["won"].astype(float)
                m["gid"] = m["gid_t"].astype(str) if "gid_t" in m.columns else m["gid"].astype(str)
                m["slate_date"] = m["slate_date"].astype(str)
                for lim_col, fill_col, tag in (("L_bid", "fill_bid", "bid"),
                                               ("L_1c", "fill_1c", "bid1c")):
                    st = ms.cell_stats(m, lim_col, fill_col, B=B_BOOT, seed=next_seed(),
                                       include_date=True)
                    if st is None:
                        continue
                    pt = st["point"]
                    for cl_name in ("gid", "date"):
                        bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                        p_pos = bg.get("p_roi_fill_pos")
                        p_two = float(min(1.0, 2 * p_pos)) if p_pos is not None else None
                        rec_t = dict(
                            id=f"MAKER|{arm['label']}|{tag}|{cl_name}", part="f3",
                            kind="maker", family="f3_maker", arm=arm["label"],
                            regime=arm["regime"], subset=arm["subset"], policy=arm["policy"],
                            fold="F3", liquidity="maker", variant=tag, cluster=cl_name,
                            n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                            n_games=int(pt.get("n_games", 0) or 0),
                            n_dates=int(pt.get("n_dates", 0) or 0),
                            fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                            y_fill=pt.get("y_fill"),
                            adverse_vs_all=pt.get("adverse_vs_all"),
                            roi_uncond=pt.get("roi_uncond_ceil"),
                            roi_fill=pt.get("roi_fill_ceil"),
                            roi=pt.get("roi_fill_ceil"),
                            ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                            n_clusters=bg.get("n_clusters"), status="ok")
                        TESTS.append(rec_t)
            except Exception as e:
                rec["error"] = str(e)
        out["arms"].append(rec)
    out["arm_overlap_total"] = int(sum(a.get("n_matched", 0) for a in out["arms"]))
    log(f"  maker shadow_rows={out['shadow_rows']} dates={out['shadow_dates']} "
        f"matched_arms={out['matched_arms']} overlap_total={out['arm_overlap_total']}")
    return out


def run_frozen_eval(legs):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = dict(preds_rows=0, variant="F3_NHL_CORE_TOTAL_SPREAD_" + PRIMARY_SPEC,
                guidance="F3 mapped real Kalshi core legs (totals 6.5/7.5 + fav spread 1.5/2.5); "
                         "p_market=real yes ask; p_model=PRIMARY_SPEC residual-logit; taker fee")
    blind_summary = None
    tmp_csv = WORK / "tmp_fbq497_preds_F3.csv"
    outj = WORK / "tmp_fbq497_eval_F3.json"
    cpath = WORK / "tmp_fbq497_claimed.json"
    pcol = "p_" + PRIMARY_SPEC
    try:
        z = legs[(legs["tot_core"].astype(bool)) | (legs["spread_core"].astype(bool))].copy()
        z[pcol] = pd.to_numeric(z[pcol], errors="coerce")
        z["ya"] = pd.to_numeric(z["ya"], errors="coerce")
        z = z[np.isfinite(z[pcol]) & np.isfinite(z["ya"])
              & np.isfinite(pd.to_numeric(z["y_yes"], errors="coerce"))].copy()
        if len(z) < 50:
            fsum["error"] = "insufficient_rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y_yes"], errors="coerce").astype(int).to_numpy(),
            "p_market": z["ya"].to_numpy(float),
            "p_model": z[pcol].to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq497_nhl_road_b2b_tail", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "ece_10bin", "roi_pre_fee",
                    "roi_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists() and fsum.get("metrics"):
            claimed = {k: fsum["metrics"].get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:],
                    "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq497_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, cpath):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value"))
                  for t in TESTS], float)
    qbh = bh_adjust(p); qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = bh_adjust(p[idx])
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS); n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                         and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates(f3_cov):
    def sig_improve(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2")
                 and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_MARKET_CLOSE" and sig_improve(t)]
    key = lambda t: (t.get("group"), t.get("market"), t.get("metric"),
                     t.get("band"), t.get("cluster"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched = sorted(f1_keys & f2_keys)
    # Stricter both-metrics and both-clusters summary.
    hist_pass_both = [t for t in hist_pass]
    matched_both_metrics = sorted({(g, m, c) for g, m, met, b, c in matched
                                   if (g, m, "brier", b, c) in matched
                                   and (g, m, "logloss", b, c) in matched})
    matched_both_clusters = sorted({(g, m, met, b) for g, m, met, b, c in matched
                                    if (g, m, met, b, "gid") in matched
                                    and (g, m, met, b, "date") in matched})
    # F3 taker ROI pass: positive net-of-fee ROI, CI lower>0 in both clusters, BH q<=0.05.
    roi_pass = [t for t in TESTS if t.get("kind") == "roi" and t.get("fold") == "F3"
                and t.get("roi") is not None and t["roi"] > 0 and t.get("ci")
                and t["ci"][0] is not None and t["ci"][0] > 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    arms_g = {t["arm"] for t in roi_pass if t.get("cluster") == "gid"}
    arms_d = {t["arm"] for t in roi_pass if t.get("cluster") == "date"}
    roi_pass_both = sorted(arms_g & arms_d)
    # Maker pass (fill-conditional ROI, both clusters, q<=0.05).
    maker_pass = [t for t in TESTS if t.get("kind") == "maker" and t.get("fold") == "F3"
                  and t.get("roi_fill") is not None and t["roi_fill"] > 0 and t.get("ci")
                  and t["ci"][0] is not None and t["ci"][0] > 0
                  and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    mg = {(t["arm"], t.get("variant")) for t in maker_pass if t.get("cluster") == "gid"}
    md = {(t["arm"], t.get("variant")) for t in maker_pass if t.get("cluster") == "date"}
    maker_pass_both = sorted(mg & md)
    as_tests = [t for t in TESTS if t.get("kind") == "as_reduction"]
    as_pass = [t for t in as_tests if t.get("delta") is not None and t.get("ci")
               and t["ci"][0] is not None and t["ci"][0] > 0
               and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    f3_gate = bool(f3_cov.get("full_f3_coverage_gate"))
    hist_matched = len(matched) > 0
    edge = bool(f3_gate and hist_matched and (len(roi_pass_both) > 0 or len(maker_pass_both) > 0))
    deployable = bool(hist_matched or len(as_pass) > 0)
    return dict(
        EDGE=edge, DEPLOYABLE_FIX=deployable,
        f3_full_coverage_gate=f3_gate,
        hist_pass_F1=len(f1_keys) > 0, hist_pass_F2=len(f2_keys) > 0,
        hist_pass_matched=hist_matched,
        n_hist_pass_tests=int(len(hist_pass)),
        n_matched_hist_cells=int(len(matched)),
        matched_hist_specs=[list(x) for x in matched[:60]],
        n_matched_both_metrics=int(len(matched_both_metrics)),
        n_matched_both_clusters=int(len(matched_both_clusters)),
        f3_roi_pass_both=bool(len(roi_pass_both) > 0),
        n_f3_roi_pass_arms=int(len(roi_pass_both)),
        f3_roi_pass_arms=roi_pass_both,
        maker_pass_both=bool(len(maker_pass_both) > 0),
        n_maker_pass_arms=int(len(maker_pass_both)),
        as_reduction_pass=bool(len(as_pass) > 0),
        n_as_pass=int(len(as_pass)), n_as_tests=int(len(as_tests)),
        n_f3_roi_pass_gid_only=int(len(arms_g)),
        n_f3_roi_pass_date_only=int(len(arms_d)),
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_market_close "
              "(clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or "
              "fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (clustered 95% CI >0, "
              "BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 OOS improvement vs "
              "B1_market_close OR fill-conditional |Delta_AS| reduction with BH q<=0.05. "
              "Beating a Gaussian strawman (B1_cont) or tautological bust-reduction never qualifies."))


def write_report(r):
    g = r["gates"]; cov = r["f3_coverage"]; mult = r["multiplicity"]
    L = []
    L.append(f"# FBQ-497: NHL Road B2B + 3-in-4 Third-Period Collapse — Alt-Total OVER & Favorite -1.5/-2.5 Tail Pricing")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_full_coverage_gate']}")
    L.append(f"- **Gates detail:** hist matched={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; pass tests={g['n_hist_pass_tests']}); "
             f"F3 taker both-cluster pass={g['f3_roi_pass_both']} (arms={g['n_f3_roi_pass_arms']}); "
             f"maker pass={g['maker_pass_both']} (arms={g['n_maker_pass_arms']}); |Delta_AS| pass={g['as_reduction_pass']} (n={g['n_as_pass']})")
    L.append(f"- **Multiplicity:** tests={mult['n_tests']} (with p={mult['n_with_p']}); BH<=0.05={mult['n_bh_0_05']}; Holm<=0.05={mult['n_holm_0_05']}; family BH<=0.05={mult['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled dates={cov['results_jsonl']['unique_settled_dates']}; "
             f"NHL panel KXNHLTOTAL/KXNHLSPREAD games={r['f3_mapping']['n_mapped']}, dates={r['f3_legs_summary']['dates']}; ET slate dates, Nov 28-29 excluded; real Kalshi asks only; spread<=0.05; exact ceil taker fee; DNP excluded.")
    L.append(f"- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical B1_market_close uses real closing total/ML/puck-line lines from games_analysis.pkl; "
             f"maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (rows={r['maker'].get('shadow_rows')}, dates={r['maker'].get('shadow_dates')}, matched arms={r['maker'].get('matched_arms')}); "
             f"raw shadow_quotes.db not touched; read-only SQLite ?mode=ro audit only; no live/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append(f"- Inputs: `research/nhl_factors/games_analysis.pkl` (closing totals/ML/puck line + outcomes 2023-24..2025-26), "
             f"`data/projection_cache/nhl_situ/team_games.pkl` + `data/raw/nhl_box/*.json` (2026-27 season game log, ET slate_date), "
             f"`fs_nhl_dataset.parquet` (validation), `data/odds_hist.db` (read-only inventory), `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap (train/test seasons disjoint).")
    L.append(f"- Real-vig audit: {json.dumps(r['realvig_audit'])[:900]}")
    L.append(f"- B1_market_close anchors: total={json.dumps(r['b1_params']['total'])}; spread={json.dumps(r['b1_params']['spread'])}")
    L.append(f"- Causal feature groups: core={len(FEATURES_CORE)}, trap={len(FEATURES_TRAP)}, en/history={len(FEATURES_EN)}, creative_t2735u={len(FEATURES_CREATIVE)} (all strictly pre-tip rolling/schedule/goalie features; historical EN/pull/trail2 unavailable in Dec-2026 box files -> train-median imputed).")
    L.append(f"- t2735u creative variables: {json.dumps(r['t2735u_features'])}")
    L.append("- Data limitation: local sources have final scores + empty-net/pull-sec indicators historically, but no period-by-period goal splits or 2026-27 EN/pull data; the 3rd-period/empty-net mechanism is tested via right-tail totals, favorite margin tails and pre-tip schedule/goalie/pace/EN-rolling proxies.")
    L.append("")
    L.append("## 2. Historical Road-B2B Descriptive Summary (2023-24..2025-26)")
    rows = []
    for s in r["hist_b2b_summary"]:
        rows.append([s["regime"], s["n_games"], fnum(s["mean_total"], 3),
                     fnum(s["p_over_65"], 4, pct=True), fnum(s["p_over_75"], 4, pct=True),
                     fnum(s["mean_margin_abs"], 3), fnum(s.get("p_fav_cover15"), 4, pct=True),
                     fnum(s.get("p_fav_cover25"), 4, pct=True), fnum(s.get("mean_home_pace"), 2),
                     fnum(s.get("mean_en_ga10"), 4)])
    L.append(md_table(["regime", "games", "mean_total", "P(over6.5)", "P(over7.5)", "mean_|margin|", "P(fav-1.5)", "P(fav-2.5)", "home_pace", "road_en_ga10"], rows))
    L.append("")
    L.append("## 3. Historical OOS F1/F2 Summaries (alt rungs vs B1_market_close)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["market"], s["fold"], s["spec"], s["n_train_games"], s["n_test_games"],
                     fnum(s["base_brier"], 5), fnum(s["model_brier"], 5),
                     fnum(s["base_ll"], 5), fnum(s["model_ll"], 5),
                     fnum(s["mean_p_base"], 3), fnum(s["mean_p_model"], 3)])
    L.append(md_table(["market", "fold", "spec", "n_train", "n_test", "base_brier", "model_brier", "base_ll", "model_ll", "mean_p_b1", "mean_p_model"], rows))
    L.append(f"- Matched F1&F2 hist cells passing vs B1_market_close (BH q<=0.05): {g['n_matched_hist_cells']}; both metrics={g['n_matched_both_metrics']}; both clusters={g['n_matched_both_clusters']}")
    if g["matched_hist_specs"]:
        L.append("- Matched cells: " + json.dumps(g["matched_hist_specs"][:20]))
    sig = [t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
           and t.get("baseline") == "B1_MARKET_CLOSE" and t.get("delta") is not None
           and t["delta"] < 0 and t.get("ci") and t["ci"][1] is not None and t["ci"][1] < 0
           and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    L.append(f"- Significant improving hist tests (any cell, BH q<=0.05, CI upper<0): {len(sig)}")
    for t in sig[:15]:
        L.append(f"  - {t['id']}: delta={fnum(t['delta'],5)} CI={ci_str(t['ci'],5)} q_BH={fnum(t['q_bh'],4)}")
    L.append("")
    L.append("## 4. F3 Dec-2026 Real Kalshi Panel (ET slate_date, real asks)")
    L.append(f"- Coverage by series: {json.dumps(cov.get('by_series', {}))}")
    L.append(f"- Mapping: {json.dumps(r['f3_mapping'])}")
    L.append(f"- Legs: {json.dumps(r['f3_legs_summary'])}")
    rows = []
    for s in r["f3_summaries"]:
        if s["spec"] not in (PRIMARY_SPEC, "CALIB_ONLY"):
            continue
        rows.append([s["market"], s["spec"], s["n_legs"], s["n_games"], s["n_dates"],
                     fnum(s["mean_ask"], 3), fnum(s["mean_mid"], 3), fnum(s["mean_p_b1"], 3),
                     fnum(s["mean_p_model"], 3), fnum(s["outcome_yes_rate"], 3),
                     fnum(s["ask_brier"], 5), fnum(s["brier_vs_ask"], 5),
                     fnum(s["ask_ll"], 5), fnum(s["ll_vs_ask"], 5)])
    L.append(md_table(["market", "spec", "legs", "games", "dates", "ask", "mid", "p_b1", "p_model", "yes_rate", "ask_brier", "model_brier", "ask_ll", "model_ll"], rows))
    L.append("")
    L.append("## 5. F3 Real-Ask Taker ROI Arms (exact ceil 0.07 fee; spread<=0.05)")
    qlook = {}
    for t in r["tests"]:
        if t.get("kind") == "roi":
            qlook[(t.get("arm"), t.get("cluster"))] = (t.get("q_bh"), t.get("q_bh_family"))
    ok_arms = [a for a in r["f3_arm_summary"] if a.get("status") == "ok"]
    ok_arms.sort(key=lambda a: -(a.get("roi") if a.get("roi") is not None else -9))
    rows = []
    for a in ok_arms[:30]:
        qg, _ = qlook.get((a["arm"], "gid"), (None, None))
        rows.append([a["arm"], a["n"], a["n_games"], a["n_dates"],
                     fnum(a["avg_price"], 3), fnum(a["hit_rate"], 3),
                     fnum(a["roi"], 4, pct=True), ci_str(a["ci_gid"], 4, pct=True),
                     ci_str(a["ci_date"], 4, pct=True), fnum(qg, 4)])
    L.append(md_table(["arm", "n", "games", "dates", "avg_price", "hit", "ROI", "CI_gid", "CI_date", "q_BH_gid"], rows))
    L.append(f"- F3 taker pass arms (both clusters, BH q<=0.05): {g['f3_roi_pass_arms']}")
    L.append("")
    L.append("## 6. Maker Fill-Conditional Sim & Frozen Verification")
    mk = r["maker"]
    L.append(f"- shadow_sim: rows={mk.get('shadow_rows')}, dates={mk.get('shadow_dates')}, series={json.dumps(mk.get('shadow_series', {}))}")
    L.append(f"- Generic shadow cell (context only): {json.dumps(mk.get('generic_cell'))[:900]}")
    L.append(f"- Arm overlap: matched arms={mk.get('matched_arms')}, total matched rows={mk.get('arm_overlap_total')} (NHL total/spread series absent from shadow cache -> no maker ROI claim).")
    L.append(f"- Frozen evaluator: variant={r['frozen_evaluator'].get('variant')}, rows={r['frozen_evaluator'].get('preds_rows')}, metrics={json.dumps(r['frozen_evaluator'].get('metrics'))}")
    L.append(f"- Blind recompute: {json.dumps(r['blind_recompute'])[:1200]}")
    L.append("")
    L.append("## 7. Verdict, Mechanism & Limitations")
    L.append(f"- **{r['verdict']}**: {r['why_it_missed']}")
    L.append(f"- Next hypothesis: {r['next_hypothesis']}")
    L.append(f"- Limitations: {json.dumps(r['limitations'])}")
    L.append(f"- Artifacts: script `research/freebuff_runs/{STEM}.py`, JSON `research/freebuff_runs/{STEM}.json`, MD `research/freebuff_runs/{STEM}.md`; temp prediction dumps deleted; no SQLite writes/live wiring/API/secrets/bets/git push.")
    return "\n".join(L)


def git_tracked(path):
    try:
        rel = str(path.relative_to(ROOT))
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel],
                           cwd=str(ROOT), capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def append_master_summary(r):
    if not MASTER.exists():
        log("MASTER_FINDINGS.md missing; skip append")
        return False
    try:
        txt = MASTER.read_text(encoding="utf-8")
    except Exception:
        txt = ""
    if "FBQ-497 verified summary" in txt:
        log("FBQ-497 summary already in MASTER_FINDINGS; skip duplicate append")
        return False
    g = r["gates"]; cov = r["f3_coverage"]; mult = r["multiplicity"]
    best_roi = None
    for a in r["f3_arm_summary"]:
        if a.get("status") == "ok" and a.get("roi") is not None:
            if best_roi is None or a["roi"] > best_roi.get("roi", -9):
                best_roi = a
    lines = [
        "",
        "## FBQ-497 verified summary (2026-12-24)",
        f"1. **FBQ-497 NHL road B2B + 3-in-4 third-period/empty-net alt-total OVER (6.5+/7.5+) & favorite -1.5/-2.5 tail pricing: verdict={r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal tests={mult['n_tests']}, BH q<=0.05={mult['n_bh_0_05']}, Holm={mult['n_holm_0_05']}; B={B_BOOT} gid/ET-date clustered bootstrap).",
        f"2. **Historical F1/F2 OOS vs B1_market_close (real closing total/ML/puck-line lines, zero translated_main_fair):** hist valid total={r['hist_n']['total']:,}, spread={r['hist_n']['spread']:,} games across 2023-24..2025-26; matched F1&F2 cells passing Brier/logloss (BH q<=0.05)={g['n_matched_hist_cells']} (both metrics={g['n_matched_both_metrics']}, both clusters={g['n_matched_both_clusters']}); hist pass tests={g['n_hist_pass_tests']}.",
        f"3. **F3 Dec-2026 real Kalshi asks (ET slate_date, spread<=0.05, exact ceil 0.07 fee):** full coverage gate={g['f3_full_coverage_gate']} (legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}, results rows={cov['results_jsonl']['n_rows']:,}); NHL F3 games mapped={r['f3_mapping']['n_mapped']}/{r['f3_mapping']['n_gks']} over {r['f3_legs_summary']['dates']} ET dates; taker pass arms (both clusters)={g['n_f3_roi_pass_arms']}; best arm={(best_roi or {}).get('arm')} ROI={fnum((best_roi or {}).get('roi'),4,pct=True)} CI_gid={ci_str((best_roi or {}).get('ci_gid'),4,pct=True)} CI_date={ci_str((best_roi or {}).get('ci_date'),4,pct=True)}.",
        f"4. **Guardrails/maker:** zero translated_main_fair/synthetic fair==ask rows; real closing lines / real Kalshi asks only; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows={r['maker'].get('shadow_rows')}, dates={r['maker'].get('shadow_dates')}, matched arms={r['maker'].get('matched_arms')}, overlap rows={r['maker'].get('arm_overlap_total')} -> no maker ROI claim); frozen_evaluator+blind_recompute run on primary F3 rows={r['frozen_evaluator'].get('preds_rows')} with temp prediction dumps deleted; no SQLite writes/live wiring/API/secrets/bets/git push.",
        f"5. **Artifacts:** script `research/freebuff_runs/{STEM}.py`, JSON `research/freebuff_runs/{STEM}.json`, MD `research/freebuff_runs/{STEM}.md`, this 5-line append; ET UTC->America/New_York joins, Nov 28-29 excluded; frozen status={r['frozen_evaluator'].get('metrics', {}).get('n') is not None}; primary spec={PRIMARY_SPEC}.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")
    return True


def main():
    for p in (OUT_JSON, OUT_MD):
        if git_tracked(p):
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {p}")
    log(f"{STUDY} start; target outputs untracked")
    realvig = audit_odds_hist()
    log(f"odds_hist audit markets={len(realvig.get('prop_markets', []))} has_game_lines={realvig.get('has_game_total_or_spread_rows')}")
    team_log, box_g = build_team_log()
    game_feat_raw = build_game_features(team_log)
    hist = build_hist_games(game_feat_raw)
    hist_total = prep_hist_total(hist)
    hist_spread = prep_hist_spread(hist)
    hist_n = dict(total=int(len(hist_total)), spread=int(len(hist_spread)), all=int(len(hist)))
    pace_thr = float(np.nanpercentile(hist_total["home_pace"].to_numpy(float), 67))
    log(f"home_pace p67 threshold={pace_thr:.3f}; hist_n={hist_n}")
    hist_b2b_summary = summarize_regimes(hist, pace_thr)
    hist_summaries, final_models = run_hist_models(hist)
    log(f"hist summaries={len(hist_summaries)} tests={len(TESTS)}")

    game_feat = add_derived_features(game_feat_raw)
    qdf, coverage, cov_by_series, res_map = load_f3_panel()
    coverage["by_series"] = cov_by_series
    fg, f3_map = build_f3_games(qdf, box_g, game_feat)
    legs, tot_rows, spr, ok_s = apply_f3_models(fg, qdf, final_models)
    f3_legs_summary = dict(
        n_total_core=int(tot_rows["is_core"].sum()), n_total_ge65=int(len(tot_rows)),
        n_spread_core=int(len(spr)), n_combined_core=int(tot_rows["is_core"].sum() + len(spr)),
        games=int(legs["gid"].nunique()), dates=int(legs["date"].nunique()),
        date_min=str(legs["date"].min()), date_max=str(legs["date"].max()),
        core_totals_by_line={str(k): int(v) for k, v in
                             tot_rows[tot_rows["is_core"]]["line"].value_counts().sort_index().to_dict().items()},
        spread_by_line={str(k): int(v) for k, v in spr["line"].value_counts().sort_index().to_dict().items()},
        outcome_yes_rate_total_core=float(tot_rows.loc[tot_rows["is_core"], "y_yes"].mean()),
        outcome_yes_rate_spread_core=float(spr["y_yes"].mean()),
        dnp_excluded=0,
        note="All mapped F3 games are finalized box games; no DNP legs for game total/spread markets.")
    f3_summaries = run_f3_scoring(legs)
    f3_arm_summary, arm_trades = run_f3_roi(legs, pace_thr)
    maker = run_maker_sim(arm_trades)
    frozen, blind = run_frozen_eval(legs)

    mult = apply_multiplicity()
    gates = compute_gates(coverage)
    if gates["EDGE"]:
        verdict = "EDGE"
    elif gates["DEPLOYABLE_FIX"]:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # Best hist and best F3 ROI arm summaries for narrative.
    sig_hist = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                and t.get("baseline") == "B1_MARKET_CLOSE" and t.get("delta") is not None
                and t["delta"] < 0 and t.get("ci") and t["ci"][1] is not None
                and t["ci"][1] < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    ok_arms = [a for a in f3_arm_summary if a.get("status") == "ok"]
    ok_arms.sort(key=lambda a: -(a.get("roi") if a.get("roi") is not None else -9))
    best_arm = ok_arms[0] if ok_arms else None
    roi_pass_note = (f"taker both-cluster pass arms={gates['f3_roi_pass_arms']}")
    if gates["EDGE"]:
        why = (f"EDGE gate met: matched F1&F2 Brier/logloss improvement vs B1_market_close "
               f"({gates['n_matched_hist_cells']} cells) AND F3 real-ask net-of-fee ROI pass "
               f"({roi_pass_note}).")
    elif gates["DEPLOYABLE_FIX"]:
        why = (f"DEPLOYABLE FIX gate met via matched F1&F2 Brier/logloss improvement vs "
               f"B1_market_close ({gates['n_matched_hist_cells']} cells, BH q<=0.05); "
               f"EDGE=False because F3 real-ask net-of-fee ROI did not pass both clusters "
               f"({roi_pass_note}; best arm={best_arm['arm'] if best_arm else None} "
               f"ROI={best_arm['roi'] if best_arm else None}).")
    else:
        why = (f"No matched F1&F2 Brier/logloss cell beat B1_market_close with clustered CI "
               f"upper<0 and BH q<=0.05 (hist pass tests={len(sig_hist)}, matched cells=0); "
               f"F3 real-ask taker arms did not pass both clusters with ROI CI>0 and BH q<=0.05 "
               f"({roi_pass_note}; best arm={best_arm['arm'] if best_arm else None} "
               f"ROI={best_arm['roi'] if best_arm else None}); maker overlap zero for NHL "
               f"total/spread shadow rows; |Delta_AS| reduction not available.")
    next_hyp = ("Test period-level (P3) goals and empty-net events directly with a local NHL PBP/period table "
                "and 2026-27 EN/pull tracking, and test the same road-B2B x backup-goalie x rested-high-pace-home "
                "interaction on live 2H/P3 derivative markets where the third-period mechanism is observable.")
    limitations = [
        "No period-by-period scoring or 2026-27 empty-net/pull-sec rows locally: third-period surge is inferred from final totals/margins and pre-tip schedule/goalie/pace + historical EN rolling proxies; EN features are train-median imputed in F3.",
        "Historical alt-line closing probabilities are not quoted directly; B1_market_close is a Student-t market-anchor distribution matching real closing total/over and ML/puck-line probabilities, calibrated on train seasons only.",
        "games_analysis close_pl_fav_home disagrees with ML favorite on ~2.5% of historical games; those rows are excluded from spread tests rather than mis-specified.",
        "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows, so fill-conditional maker ROI and |Delta_AS| cannot be tested for this study's F3 markets.",
        "F3 NHL total/spread outcomes come from official box JSONs (results.jsonl has no settled KXNHLTOTAL/KXNHLSPREAD tickers); mapping validated on ET slate_date + team pair and box score agreement.",
    ]
    t2735u = dict(
        feature_groups=dict(core=FEATURES_CORE, trap=FEATURES_TRAP, en_history=FEATURES_EN,
                            creative_t2735u=FEATURES_CREATIVE),
        specs={s["name"]: dict(features=s["feats"], tail=bool(s["tail"]), l2=s["l2"])
               for s in SPECS},
        primary_spec=PRIMARY_SPEC,
        note="Creative variables interact road B2B, backup goalie, rested high-pace home opponent, historical EN-against/pull/trail2 and total dispersion; all pre-tip and fold-scaled.")
    b1_params = dict(
        total={k: v for k, v in final_models["total"]["b1"].items() if k in ("sigma", "nu", "n", "nll", "converged")},
        spread={k: v for k, v in final_models["spread"]["b1"].items() if k in ("nu", "n", "n_filtered", "nll")},
        note="total: Student-t anchor matching close_p_over at close_tot; spread: Student-t anchor matching close_p_ml win prob and close_p_pl_fav -1.5 cover prob.")
    roi_summary = dict(
        total_target_legs=int(f3_legs_summary["n_combined_core"]),
        n_arms_tested=len(ok_arms), best_arm=best_arm,
        pass_arms_both=gates["f3_roi_pass_arms"],
        n_pass_arms=int(gates["n_f3_roi_pass_arms"]))
    result = dict(
        study=STUDY, spec=STEM, seed=SEED, B=B_BOOT, verdict=verdict,
        gates=gates, multiplicity=mult, f3_coverage=coverage,
        f3_series_coverage=cov_by_series, realvig_audit=realvig,
        hist_n=hist_n, home_pace_p67=pace_thr,
        hist_b2b_summary=hist_b2b_summary, hist_summaries=hist_summaries,
        b1_params=b1_params, f3_mapping=f3_map, f3_legs_summary=f3_legs_summary,
        f3_summaries=f3_summaries, f3_arm_summary=f3_arm_summary,
        roi_summary=roi_summary, maker=maker,
        frozen_evaluator=frozen, blind_recompute=blind,
        t2735u_features=t2735u,
        hist_significant_tests=[
            dict(id=t["id"], delta=t["delta"], ci=t["ci"], q_bh=t["q_bh"])
            for t in sig_hist[:40]],
        tests=TESTS,
        why_it_missed=why, next_hypothesis=next_hyp,
        limitations=limitations,
        artifacts=dict(script=str(Path(__file__).resolve()), json=str(OUT_JSON),
                       md=str(OUT_MD), master_findings=str(MASTER)),
        runtime_sec=float(time.time() - T0))
    result = sanitize(result)
    OUT_JSON.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    OUT_MD.write_text(write_report(result), encoding="utf-8")
    append_master_summary(result)
    # Disk hygiene: delete any temp prediction dumps and work files.
    for pat in (r"tmp_*\.csv", r"tmp_*\.json", r"*_preds.csv", r"*_predictions.csv"):
        for fp in WORK.glob(pat):
            try:
                fp.unlink()
            except Exception:
                pass
    try:
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception:
        pass
    log(f"DONE verdict={result['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"tests={mult['n_tests']} BH={mult['n_bh_0_05']} runtime={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()






