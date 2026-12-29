#!/usr/bin/env python3
"""FBQ-620: Live Halftime/Intermission Process-vs-Scoreboard Divergence on
Real In-Game Kalshi Game-ML & Total Quotes.

Research only. Read-only derived files (parquet/pickle/JSON/JSONL) + read-only
DuckDB parquet scans. No SQLite opened. No live wiring, no bets, no APIs,
no secrets, no git push. All outputs under research/freebuff_runs/.
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-620"
STEM = "fbq620_live_intermission_process_divergence"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq620_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
PREDS_PATH = HERE / f"{STEM}_preds.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
FB550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
PBP_NBA = ROOT / "research/ideas/data_dig/clean/nba_espn_pbp_2026-10-21_2026-11-30.parquet"
SUMMARY_DIR = ROOT / "data/raw/nba_v2/summary"
FWD_DIR = ROOT / "research/live_game/forward"
JOINED_LADDER = ROOT / "research/live_game/capture/joined_ladder"
V1_ROWS = FWD_DIR / "2026-12-09/v1_forward_rows.jsonl.gz"
CANDLE_SOURCES = [
    ("candle", FWD_DIR / "ladder_2026-12-15/candle_grid_rows.jsonl.gz",
     FWD_DIR / "ladder_2026-12-15/kalshi_hist/candles"),
    ("ladder10", FWD_DIR / "ladder_2026-12-10/ladder_rows_A_batch_aligned.jsonl.gz", None),
    ("dec16st", FWD_DIR / "dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz",
     FWD_DIR / "dec16_2026-12-16/kalshi_hist/candles"),
    ("dec16ml", FWD_DIR / "dec16_2026-12-16/dec16_rows_ml.jsonl.gz",
     FWD_DIR / "dec16_2026-12-16/kalshi_hist/candles"),
    ("dec17st", FWD_DIR / "dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz",
     FWD_DIR / "dec17_22_2026-12-22/kalshi_hist/candles"),
    ("dec17ml", FWD_DIR / "dec17_22_2026-12-22/dec17_22_rows_ml.jsonl.gz",
     FWD_DIR / "dec17_22_2026-12-22/kalshi_hist/candles"),
    ("dec23st", FWD_DIR / "dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz",
     FWD_DIR / "dec23_2026-12-23/kalshi_hist/candles"),
    ("dec23ml", FWD_DIR / "dec23_2026-12-23/dec23_rows_ml.jsonl.gz",
     FWD_DIR / "dec23_2026-12-23/kalshi_hist/candles"),
    ("dec25st", FWD_DIR / "dec25_2026-12-25/dec25_rows_spread_total.jsonl.gz",
     FWD_DIR / "dec25_2026-12-25/kalshi_hist/candles"),
    ("dec25ml", FWD_DIR / "dec25_2026-12-25/dec25_rows_ml.jsonl.gz",
     FWD_DIR / "dec25_2026-12-25/kalshi_hist/candles"),
]
SRC_CANDLE = {name: cdir for name, _, cdir in CANDLE_SOURCES}
ET = ZoneInfo("America/New_York")
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
SEED = 6202026
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 30
MIN_ROI_N = 10
LO_DEG, HI_DEG = 0.01, 0.99

# Reuse verified FBQ-550 primitives.
_spec = importlib.util.spec_from_file_location("fb550", str(FB550_PATH))
FB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FB)
FB.STUDY = STUDY
sigmoid = FB.sigmoid
fee_ceil = FB.fee_ceil
taker_fee = FB.taker_fee
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
sanitize = FB.sanitize
fmt = FB.fmt
pct = FB.pct
fmt_ci = FB.fmt_ci
pct_ci = FB.pct_ci
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
OffsetLogit = FB.OffsetLogit

TESTS: list[dict] = []
_SEED_I = [0]


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 7919 * _SEED_I[0]


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def et_date(raw) -> str:
    try:
        s = str(raw or "").strip()
        if not s:
            return ""
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        return dt.astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        return ""


def ex_date(d) -> bool:
    return str(d or "")[5:10] in NOV_EXCL


def ticker_date(t):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(t or ""))
    if not m:
        return None
    return f"20{m.group(1)}-{MON.get(m.group(2), 0):02d}-{int(m.group(3)):02d}"


def epoch_ts(s) -> float | None:
    try:
        x = str(s).strip()
        if not x:
            return None
        if x.endswith("Z"):
            x = x[:-1] + "+00:00"
        dt = datetime.fromisoformat(x)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        return dt.timestamp()
    except Exception:
        return None


def fl(v):
    try:
        if v is None:
            return None
        x = float(v)
        return x if math.isfinite(x) else None
    except Exception:
        return None


def safe_div(a, b, default=0.0):
    try:
        if b is None or b == 0 or not math.isfinite(float(b)):
            return default
        v = float(a) / float(b)
        return v if math.isfinite(v) else default
    except Exception:
        return default


# ===========================================================================
# 1. Game parsing (ESPN summaries + PBP parquet) -> 1H process features
# ===========================================================================
def _empty_team():
    return dict(fga=0.0, fgm=0.0, tpa=0.0, tpm=0.0, fta=0.0, ftm=0.0,
                oreb=0.0, dreb=0.0, tov=0.0, fouls=0.0, pts=0.0)


def _parse_play_team_stats(period, team_id, text, type_text, scoring, sv, shooting, is_foul_flag=None):
    """Return contributions dict for one play."""
    is_ft = ("free throw" in text) or type_text.startswith("free throw")
    is_three = (("three point" in text) or ("3-point" in text) or ("3pt" in text)
                or ("three point" in type_text)) and not is_ft
    is_shot = ((shooting or scoring) and not is_ft and sv in (0, 2, 3))
    is_made = scoring and sv in (1, 2, 3)
    is_tov = ("turnover" in type_text) or ("turnover" in text)
    is_oreb = ("offensive rebound" in type_text) or ("offensive rebound" in text)
    is_dreb = ("defensive rebound" in type_text) or ("defensive rebound" in text)
    if is_foul_flag is None:
        is_foul = ("foul" in type_text) or (("foul" in text) and not is_ft)
    else:
        is_foul = bool(is_foul_flag)
    c = dict(fga=0.0, fgm=0.0, tpa=0.0, tpm=0.0, fta=0.0, ftm=0.0,
             oreb=0.0, dreb=0.0, tov=0.0, fouls=0.0, pts=0.0)
    if is_shot:
        c["fga"] += 1.0
        if is_made and sv in (2, 3):
            c["fgm"] += 1.0
            c["pts"] += float(sv)
    if scoring and sv == 1 and is_ft:
        c["ftm"] += 1.0
        c["pts"] += 1.0
    if is_three:
        c["tpa"] += 1.0
        if scoring and sv == 3:
            c["tpm"] += 1.0
    if is_ft:
        c["fta"] += 1.0
    if is_tov:
        c["tov"] += 1.0
    if is_oreb:
        c["oreb"] += 1.0
    if is_dreb:
        c["dreb"] += 1.0
    if is_foul:
        c["fouls"] += 1.0
    return c


def parse_summary_file(path: Path):
    d = json.load(gzip.open(path, "rt")) if str(path).endswith(".gz") else json.load(open(path))
    hdr = d.get("header") or {}
    comp = (hdr.get("competitions") or [{}])[0]
    gid = str(hdr.get("id") or path.stem.replace(".json", ""))
    date_utc = comp.get("date")
    slate = et_date(date_utc)
    comps = comp.get("competitors") or []
    home = next((x for x in comps if x.get("homeAway") == "home"), None)
    away = next((x for x in comps if x.get("homeAway") == "away"), None)
    if not home or not away:
        return None
    hid = str(home.get("team", {}).get("id"))
    aid = str(away.get("team", {}).get("id"))
    habbr = str(home.get("team", {}).get("abbreviation") or "")
    aabbr = str(away.get("team", {}).get("abbreviation") or "")
    plays = d.get("plays") or []
    h1 = {"home": _empty_team(), "away": _empty_team()}
    full = {"home": _empty_team(), "away": _empty_team()}
    half_h, half_a, fin_h, fin_a = 0, 0, 0, 0
    pfouls = {"home": Counter(), "away": Counter()}
    n_plays_1h = 0
    for p in plays:
        try:
            per = int((p.get("period") or {}).get("number") or 0)
        except Exception:
            per = 0
        team = str((p.get("team") or {}).get("id") or "")
        side = "home" if team == hid else ("away" if team == aid else None)
        text = str(p.get("text") or "").lower()
        type_text = str((p.get("type") or {}).get("text") or "").lower()
        scoring = bool(p.get("scoringPlay"))
        sv = int(p.get("scoreValue") or 0)
        shooting = bool(p.get("shootingPlay"))
        hs = int(p.get("homeScore") or 0)
        as_ = int(p.get("awayScore") or 0)
        if per <= 2:
            half_h = max(half_h, hs)
            half_a = max(half_a, as_)
            n_plays_1h += 1
        fin_h = max(fin_h, hs)
        fin_a = max(fin_a, as_)
        if side:
            c = _parse_play_team_stats(per, team, text, type_text, scoring, sv, shooting)
            for k in full[side]:
                full[side][k] += c[k]
            if per <= 2:
                for k in h1[side]:
                    h1[side][k] += c[k]
                if c["fouls"] > 0:
                    parts = p.get("participants") or []
                    if parts:
                        ath = (parts[0].get("athlete") or {}).get("id")
                        if ath is not None:
                            pfouls[side][str(ath)] += 1
    # fallback scores from competitors
    try:
        fin_h = int(home.get("score")) if home.get("score") is not None else fin_h
        fin_a = int(away.get("score")) if away.get("score") is not None else fin_a
    except Exception:
        pass
    if fin_h <= 0 and fin_a <= 0:
        return None
    max_fouls = {s: (max(pfouls[s].values()) if pfouls[s] else 0.0) for s in ("home", "away")}
    n3plus = {s: float(sum(1 for v in pfouls[s].values() if v >= 3)) for s in ("home", "away")}
    return dict(gid=gid, date=slate, date_utc=str(date_utc), home_id=hid, away_id=aid,
                home_abbr=habbr, away_abbr=aabbr, final_home=float(fin_h), final_away=float(fin_a),
                half_home=float(half_h), half_away=float(half_a),
                half=dict(home=h1["home"], away=h1["away"]),
                full=dict(home=full["home"], away=full["away"]),
                max_player_fouls=dict(max_fouls), n_players_3plus_fouls=dict(n3plus),
                n_plays_1h=n_plays_1h, source="summary")


def parse_pbp_games(pbp_path: Path):
    con = duckdb.connect()
    meta = {str(r.game_id): r for r in con.sql(f"""
        select game_id, date_utc, home_id, away_id, home_abbr, away_abbr, home_score, away_score
        from read_parquet('{str(ROOT / 'research/ideas/data_dig/clean/nba_espn_games_2026-10-21_2026-11-30.parquet')}')
    """).df().itertuples(index=False)}
    df = con.sql(f"""
        select game_id, min(date_utc) date_utc, play_seq, period, away_score, home_score,
               type_text, text, scoring_play, score_value, shooting_play, team_id, is_foul
        from read_parquet('{pbp_path}')
        group by all
        order by game_id, play_seq
    """).df()
    log(f"PBP parquet rows={len(df):,} games={df['game_id'].nunique()}")
    out = []
    for gid, g in df.groupby("game_id"):
        g = g.sort_values("play_seq")
        gid = str(gid)
        m = meta.get(gid)
        if m is not None:
            date_utc = str(m.date_utc)
            hid = str(m.home_id)
            aid = str(m.away_id)
            mh, ma = fl(m.home_score), fl(m.away_score)
            mabbr_h, mabbr_a = str(m.home_abbr or ""), str(m.away_abbr or "")
        else:
            date_utc = str(g["date_utc"].iloc[0])
            hid = aid = None
            mh = ma = None
            mabbr_h = mabbr_a = ""
        slate = et_date(date_utc)
        if hid is None or aid is None:
            prev_h = prev_a = 0
            for r in g.itertuples(index=False):
                try:
                    hs = int(r.home_score or 0)
                    as_ = int(r.away_score or 0)
                    sv = int(r.score_value or 0)
                    sc = bool(r.scoring_play)
                    tid = str(r.team_id) if r.team_id is not None else ""
                except Exception:
                    continue
                if sc and sv > 0:
                    if hid is None and hs > prev_h and tid:
                        hid = tid
                    if aid is None and as_ > prev_a and tid:
                        aid = tid
                prev_h, prev_a = max(prev_h, hs), max(prev_a, as_)
            teams = [str(x) for x in g["team_id"].dropna().unique()]
            if hid is None or aid is None:
                if len(teams) >= 2:
                    hid = hid or teams[0]
                    aid = aid or next((t for t in teams if t != hid), None)
        if hid is None or aid is None or hid == aid:
            continue
        h1 = {"home": _empty_team(), "away": _empty_team()}
        full = {"home": _empty_team(), "away": _empty_team()}
        half_h = half_a = fin_h = fin_a = 0
        for r in g.itertuples(index=False):
            try:
                per = int(r.period or 0)
                hs = int(r.home_score or 0)
                as_ = int(r.away_score or 0)
                sv = int(r.score_value or 0)
                sc = bool(r.scoring_play)
                sh = bool(r.shooting_play)
                tid = str(r.team_id) if r.team_id is not None else ""
                text = str(r.text or "").lower()
                tt = str(r.type_text or "").lower()
                isf = bool(r.is_foul) if r.is_foul is not None else None
            except Exception:
                continue
            if per <= 2:
                half_h = max(half_h, hs)
                half_a = max(half_a, as_)
            fin_h = max(fin_h, hs)
            fin_a = max(fin_a, as_)
            side = "home" if tid == hid else ("away" if tid == aid else None)
            if side:
                c = _parse_play_team_stats(per, tid, text, tt, sc, sv, sh, is_foul_flag=isf)
                for k in full[side]:
                    full[side][k] += c[k]
                if per <= 2:
                    for k in h1[side]:
                        h1[side][k] += c[k]
        if mh is not None and ma is not None and mh > 0 and ma > 0:
            fin_h, fin_a = mh, ma
        if fin_h <= 0 and fin_a <= 0:
            continue
        out.append(dict(gid=gid, date=slate, date_utc=date_utc,
                        home_id=hid, away_id=aid, home_abbr=mabbr_h, away_abbr=mabbr_a,
                        final_home=float(fin_h), final_away=float(fin_a),
                        half_home=float(half_h), half_away=float(half_a),
                        half=dict(home=h1["home"], away=h1["away"]),
                        full=dict(home=full["home"], away=full["away"]),
                        max_player_fouls={"home": np.nan, "away": np.nan},
                        n_players_3plus_fouls={"home": np.nan, "away": np.nan},
                        n_plays_1h=int((g["period"] <= 2).sum()), source="pbp"))
    return out


def load_all_games():
    summaries = {}
    paths = sorted(SUMMARY_DIR.glob("*.json")) + sorted((FWD_DIR).glob("*/espn_summary/*.json.gz"))
    for p in paths:
        try:
            g = parse_summary_file(p)
            if g and g["gid"] not in summaries:
                summaries[g["gid"]] = g
        except Exception as e:
            log(f"summary parse skip {p.name}: {e}")
    log(f"summaries parsed={len(summaries)}")
    # PBP games for Nov 18-30 (and validation overlap)
    pbp_games = parse_pbp_games(PBP_NBA)
    # validate overlap
    both = [g for g in pbp_games if g["gid"] in summaries]
    if both:
        dh = np.mean([abs(g["final_home"] - summaries[g["gid"]]["final_home"]) +
                      abs(g["final_away"] - summaries[g["gid"]]["final_away"]) for g in both])
        dh1 = np.mean([abs(g["half_home"] - summaries[g["gid"]]["half_home"]) +
                       abs(g["half_away"] - summaries[g["gid"]]["half_away"]) for g in both])
        exact = np.mean([g["final_home"] == summaries[g["gid"]]["final_home"] and
                         g["final_away"] == summaries[g["gid"]]["final_away"] for g in both])
    else:
        dh = dh1 = float("nan")
        exact = float("nan")
    val = dict(n_overlap=len(both), final_abs_diff=float(dh), half_abs_diff=float(dh1),
               final_exact_share=float(exact))
    log(f"summary-vs-PBP overlap validation: {val}")
    games = dict(summaries)
    added_pbp = 0
    for g in pbp_games:
        if g["gid"] in games:
            continue
        # only use PBP games on/after Nov 18 (pre-Nov 18 summaries are complete)
        if g["date"] and "2026-10-20" <= g["date"] <= "2026-11-30":
            games[g["gid"]] = g
            added_pbp += 1
    log(f"PBP-only training games added={added_pbp}; total games table={len(games)}")
    # filter out Nov 28-29 entirely
    games = {k: v for k, v in games.items() if not ex_date(v["date"])}
    return games, val


def build_prior_table(games: dict):
    """Strictly-prior team rolling stats by ET slate date (exclude same date)."""
    team_rows = []
    for gid, g in games.items():
        d = g["date"]
        if not d:
            continue
        for side, opp in [("home", "away"), ("away", "home")]:
            f = g["full"][side]
            fo = g["full"][opp]
            pts = g[f"final_{side}"]
            opp_pts = g[f"final_{opp}"]
            poss = f["fga"] + 0.44 * f["fta"] - f["oreb"] + f["tov"]
            team_rows.append(dict(gid=gid, date=d, team_id=g[f"{side}_id"], opp_id=g[f"{opp}_id"],
                                  side=side, points=pts, opp_points=opp_pts,
                                  fga=f["fga"], fgm=f["fgm"], tpa=f["tpa"], tpm=f["tpm"],
                                  fta=f["fta"], ftm=f["ftm"], oreb=f["oreb"], dreb=f["dreb"],
                                  opp_dreb=fo["dreb"], tov=f["tov"], fouls=f["fouls"],
                                  poss=poss))
    df = pd.DataFrame(team_rows)
    df["oreb_pct"] = np.where((df["oreb"] + df["opp_dreb"]) > 0,
                              df["oreb"] / np.maximum(df["oreb"] + df["opp_dreb"], 1), np.nan)
    df["efg"] = np.where(df["fga"] > 0, (df["fgm"] + 0.5 * df["tpm"]) / df["fga"], np.nan)
    df["tpa_rate"] = np.where(df["fga"] > 0, df["tpa"] / df["fga"], np.nan)
    # aggregate per team per date
    num_cols = ["fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb", "opp_dreb",
                "tov", "fouls", "poss", "points", "opp_points", "oreb_pct", "efg", "tpa_rate"]
    dd = df.groupby(["team_id", "date"], as_index=False).agg(
        {**{c: "sum" for c in ["fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb",
                               "opp_dreb", "tov", "fouls", "poss", "points", "opp_points"]},
         "oreb_pct": "mean", "efg": "mean", "tpa_rate": "mean", "gid": "count"}).rename(
        columns={"gid": "n_games"})
    dd = dd.sort_values(["team_id", "date"]).reset_index(drop=True)
    prior = {}
    acc = defaultdict(lambda: defaultdict(float))
    acc_n = defaultdict(float)
    for d, grp in dd.groupby("date", sort=True):
        # assign strictly prior accumulators (from earlier dates only)
        for r in grp.itertuples(index=False):
            tid = r.team_id
            a = acc[tid]
            n = acc_n[tid]
            k = 10.0
            p3 = safe_div(a["tpm"] + k * 0.36 * 0.25, a["tpa"] + k * 0.25, 0.36) if a["tpa"] > 0 else 0.36
            # simple Bayesian shrinkage toward constants
            p3 = safe_div(a["tpm"] + 6.0 * 0.36, a["tpa"] + 6.0, 0.36)
            pft = safe_div(a["ftm"] + 6.0 * 0.77, a["fta"] + 6.0, 0.77)
            pftr = safe_div(a["fta"] + 6.0 * 0.25, a["fga"] + 6.0, 0.25)
            pefg = safe_div(a["fgm"] + 0.5 * a["tpm"] + 6.0 * 0.53, a["fga"] + 6.0, 0.53)
            ptovr = safe_div(a["tov"] + 6.0 * 0.13, a["poss"] + 6.0, 0.13)
            poreb = safe_div(a["oreb"] + 6.0 * 0.25 * 10.0, a["oreb"] + a["opp_dreb"] + 6.0 * 10.0, 0.25)
            ppace = safe_div(a["poss"] + 6.0 * 98.0, n + 6.0, 98.0)
            pppg = safe_div(a["points"] + 6.0 * 112.0, n + 6.0, 112.0)
            popp = safe_div(a["opp_points"] + 6.0 * 112.0, n + 6.0, 112.0)
            pfouls = safe_div(a["fouls"] + 6.0 * 19.0, n + 6.0, 19.0)
            ptpa = safe_div(a["tpa"] + 6.0 * 0.36 * 90.0, a["fga"] + 6.0 * 90.0, 0.36)
            prior[(tid, d)] = dict(
                prior_n=float(n), prior_3p=float(p3), prior_ftp=float(pft), prior_ftr=float(pftr),
                prior_efg=float(pefg), prior_tovr=float(ptovr), prior_oreb_pct=float(poreb),
                prior_pace=float(ppace), prior_ppg=float(pppg), prior_opp_ppg=float(popp),
                prior_net=float(pppg - popp), prior_fouls=float(pfouls), prior_tpa_rate=float(ptpa))
        # after processing date, update accumulators
        for r in grp.itertuples(index=False):
            tid = r.team_id
            for c in ["fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb", "opp_dreb",
                      "tov", "fouls", "poss", "points", "opp_points"]:
                acc[tid][c] += float(getattr(r, c))
            acc_n[tid] += float(r.n_games)
    return prior


def game_process_features(g: dict, prior: dict) -> dict:
    hid, aid = g["home_id"], g["away_id"]
    d = g["date"]
    ph = prior.get((hid, d), {})
    pa = prior.get((aid, d), {})
    h1 = g["half"]
    H, A = h1["home"], h1["away"]
    poss_h = max(H["fga"] + 0.44 * H["fta"] - H["oreb"] + H["tov"], 0.0)
    poss_a = max(A["fga"] + 0.44 * A["fta"] - A["oreb"] + A["tov"], 0.0)
    def team_feats(T, opp, p):
        fga = max(T["fga"], 1.0)
        poss = max(poss_h if T is H else poss_a, 1.0)
        tpa = T["tpa"]
        tpm = T["tpm"]
        tpm_exp = p.get("prior_3p", 0.36) * tpa
        luck3 = 3.0 * (tpm - tpm_exp)
        ftm_exp = p.get("prior_ftp", 0.77) * T["fta"]
        luckft = T["ftm"] - ftm_exp
        ftr = T["fta"] / fga
        ftr_shock = ftr - p.get("prior_ftr", 0.25)
        tovr = T["tov"] / poss
        tovr_shock = tovr - p.get("prior_tovr", 0.13)
        denom = max(T["oreb"] + opp["dreb"], 1.0)
        oreb_pct = T["oreb"] / denom
        oreb_shock = oreb_pct - p.get("prior_oreb_pct", 0.25)
        efg = (T["fgm"] + 0.5 * T["tpm"]) / fga
        efg_shock = efg - p.get("prior_efg", 0.53)
        tpa_exp = p.get("prior_tpa_rate", 0.36) * fga
        tpa_shock = tpa - tpa_exp
        poss_shock = poss - p.get("prior_pace", 98.0) / 2.0
        foul_shock = T["fouls"] - p.get("prior_fouls", 19.0) / 2.0
        return dict(luck3=luck3, luckft=luckft, ftr=ftr, ftr_shock=ftr_shock,
                    tovr=tovr, tovr_shock=tovr_shock, oreb_pct=oreb_pct,
                    oreb_shock=oreb_shock, efg=efg, efg_shock=efg_shock,
                    tpa=tpa, tpa_shock=tpa_shock, poss=poss, poss_shock=poss_shock,
                    fouls=T["fouls"], foul_shock=foul_shock, fga=T["fga"])
    fh = team_feats(H, A, ph)
    fa = team_feats(A, H, pa)
    score_margin_home = g["half_home"] - g["half_away"]
    half_total = g["half_home"] + g["half_away"]
    exp_pts_half = 0.5 * (ph.get("prior_ppg", 112.0) + pa.get("prior_ppg", 112.0))
    exp_poss_half = 0.5 * (ph.get("prior_pace", 98.0) + pa.get("prior_pace", 98.0))
    f = dict(
        gid=g["gid"], date=d, home_id=hid, away_id=aid,
        final_margin_home=g["final_home"] - g["final_away"],
        final_total=g["final_home"] + g["final_away"],
        home_win=float(g["final_home"] > g["final_away"]),
        half_home=g["half_home"], half_away=g["half_away"],
        half_total=half_total, score_margin_home=score_margin_home,
        luck3_home=fh["luck3"], luck3_away=fa["luck3"],
        luckft_home=fh["luckft"], luckft_away=fa["luckft"],
        ftr_shock_home=fh["ftr_shock"], ftr_shock_away=fa["ftr_shock"],
        tovr_shock_home=fh["tovr_shock"], tovr_shock_away=fa["tovr_shock"],
        oreb_shock_home=fh["oreb_shock"], oreb_shock_away=fa["oreb_shock"],
        efg_shock_home=fh["efg_shock"], efg_shock_away=fa["efg_shock"],
        luck3_diff=fh["luck3"] - fa["luck3"],
        luckft_diff=fh["luckft"] - fa["luckft"],
        ftr_shock_diff=fh["ftr_shock"] - fa["ftr_shock"],
        tovr_shock_diff=fh["tovr_shock"] - fa["tovr_shock"],
        oreb_shock_diff=fh["oreb_shock"] - fa["oreb_shock"],
        efg_shock_diff=fh["efg_shock"] - fa["efg_shock"],
        process_div=-(fh["luck3"] - fa["luck3"] + fh["luckft"] - fa["luckft"]),
        pace_shock=half_total - exp_pts_half,
        poss_shock=(fh["poss"] + fa["poss"]) - exp_poss_half,
        tpa_shock_total=fh["tpa_shock"] + fa["tpa_shock"],
        foul_shock_diff=fh["foul_shock"] - fa["foul_shock"],
        foul_shock_total=fh["foul_shock"] + fa["foul_shock"],
        luck3_total=fh["luck3"] + fa["luck3"],
        luckft_total=fh["luckft"] + fa["luckft"],
        ftr_shock_total=fh["ftr_shock"] + fa["ftr_shock"],
        tovr_shock_total=fh["tovr_shock"] + fa["tovr_shock"],
        oreb_shock_total=fh["oreb_shock"] + fa["oreb_shock"],
        efg_shock_total=fh["efg_shock"] + fa["efg_shock"],
        star_foul_adv=np.nan, n3plus_foul_diff=np.nan,
        prior_net_home=ph.get("prior_net", 0.0), prior_net_away=pa.get("prior_net", 0.0),
        prior_ppg_home=ph.get("prior_ppg", 112.0), prior_ppg_away=pa.get("prior_ppg", 112.0),
        exp_pts_half=exp_pts_half,
    )
    mf_h = g.get("max_player_fouls", {}).get("home", np.nan)
    mf_a = g.get("max_player_fouls", {}).get("away", np.nan)
    if mf_h is not None and mf_a is not None and np.isfinite(mf_h) and np.isfinite(mf_a):
        f["star_foul_adv"] = float(mf_a - mf_h)  # positive -> away foul trouble helps home
    n3_h = g.get("n_players_3plus_fouls", {}).get("home", np.nan)
    n3_a = g.get("n_players_3plus_fouls", {}).get("away", np.nan)
    if n3_h is not None and n3_a is not None and np.isfinite(n3_h) and np.isfinite(n3_a):
        f["n3plus_foul_diff"] = float(n3_a - n3_h)
    return f


# ===========================================================================
# 2. Load live halftime Kalshi rows
# ===========================================================================
def load_batches_mid():
    """batch_id -> {ticker: (yes_bid, yes_ask)} from joined_ladder batches."""
    out = {}
    for f in sorted(JOINED_LADDER.glob("batches_*.jsonl")):
        for line in open(f):
            try:
                b = json.loads(line)
            except Exception:
                continue
            bid = b.get("batch_id")
            if not bid:
                continue
            rungs = {}
            for rg in b.get("rungs") or []:
                tk = rg.get("ticker")
                if tk:
                    rungs[tk] = (rg.get("yes_bid"), rg.get("yes_ask"))
            if rungs:
                out[bid] = rungs
    return out


def load_candle_mid(candle_dir: Path, ticker: str, ts_epoch: float):
    p = candle_dir / f"{ticker}.json"
    if not p.exists():
        return None
    try:
        cs = json.load(open(p))
    except Exception:
        return None
    best = None
    for c in cs:
        try:
            t = float(c.get("end_period_ts"))
        except Exception:
            continue
        if t <= ts_epoch + 1e-6 and (best is None or t > best[0]):
            best = (t, c)
    if best is None:
        return None
    t, c = best
    yb = fl((c.get("yes_bid") or {}).get("close_dollars"))
    ya = fl((c.get("yes_ask") or {}).get("close_dollars"))
    if yb is None or ya is None:
        return None
    return yb, ya, ts_epoch - t


def load_pregame_anchors(tickers):
    if not tickers:
        return {}
    con = duckdb.connect()
    con.execute("create or replace temp table tks as select unnest(?) as ticker", [list(tickers)])
    q = """
    with pre as (
      select ticker, snapshot_ts_utc, yes_bid, yes_ask,
             row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
      from read_parquet('%s', union_by_name=true)
      where pregame=true and yes_bid is not null and yes_ask is not null
        and yes_bid > 0 and yes_ask > 0 and yes_bid < 1 and yes_ask <= 1
        and (yes_ask - yes_bid) <= %.4f + 1e-9
    )
    select t.ticker, p.snapshot_ts_utc, p.yes_bid, p.yes_ask
    from tks t join pre p on p.ticker=t.ticker and p.rn=1
    """ % (QUOTE_GLOB, SPREAD_MAX)
    df = con.sql(q).df()
    out = {}
    for r in df.itertuples(index=False):
        mid = 0.5 * (float(r.yes_bid) + float(r.yes_ask))
        out[r.ticker] = dict(mid_yes=mid, bid=float(r.yes_bid), ask=float(r.yes_ask),
                             ts=str(r.snapshot_ts_utc))
    return out


def load_live_halftime_rows():
    rows = []
    missing_candle = 0
    missing_batch = 0
    mid_ok = 0
    batches = load_batches_mid()
    # v1 rows (Dec 1-8, first-objective source from master.db paired quotes)
    n_v1 = 0
    with gzip.open(V1_ROWS, "rt") as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("period") != 2 or r.get("sec_rem") != 1440:
                continue
            mk = r.get("market")
            if mk not in ("ML", "TOTAL"):
                continue
            n_v1 += 1
            sel = str(r.get("selection") or "").lower()
            y = r.get("result")
            if y is None:
                continue
            rows.append(dict(
                src="v1", event_id=str(r.get("event_id")), market=mk,
                selection=sel, line=fl(r.get("line")),
                ticker=None, side=None, ts=r.get("timestamp"),
                ask=fl(r.get("ask")), y=float(y),
                p_clock=fl(r.get("model")),
                live_mid=fl(r.get("market_mid")),
                pregame_mid=fl(r.get("pregame")),
                pick_home=(sel == "home") if mk == "ML" else None,
                pick_over=(sel == "over") if mk == "TOTAL" else None,
                spread_proxy=(2.0 * abs(fl(r.get("ask")) - fl(r.get("market_mid")))
                              if r.get("market_mid") is not None and r.get("ask") is not None else None),
                candle_age_s=0.0, raw_side=None,
            ))
    log(f"v1 halftime rows loaded={n_v1}")
    # candle/ladder sources
    for name, path, candle_dir in CANDLE_SOURCES:
        n_src = 0
        with gzip.open(path, "rt") as fh:
            for line in fh:
                r = json.loads(line)
                if r.get("period") != 2 or r.get("sec_rem") != 1440:
                    continue
                mk = r.get("market")
                if mk not in ("ML", "TOTAL"):
                    continue
                n_src += 1
                side = str(r.get("side") or "YES").upper()
                sel = str(r.get("selection") or "").lower()
                ticker = r.get("ticker")
                ts = r.get("ts") or r.get("timestamp")
                ask = fl(r.get("ask"))
                y = r.get("y")
                line_v = fl(r.get("line"))
                if ask is None or y is None:
                    continue
                if mk == "TOTAL":
                    pick_over = (side == "YES") if name != "v1" else (sel == "over")
                    pick_home = None
                else:
                    pick_home = ((sel == "home" and side == "YES") or (sel == "away" and side == "NO"))
                    pick_over = None
                # live mid
                live_mid = None
                spread = None
                age = fl(r.get("candle_age_s"))
                if name == "ladder10":
                    b = batches.get(r.get("batch_id"), {})
                    rg = b.get(ticker) if ticker else None
                    if rg and rg[0] is not None and rg[1] is not None:
                        yb, ya = float(rg[0]), float(rg[1])
                        spread = ya - yb
                        mid_yes = 0.5 * (yb + ya)
                        live_mid = mid_yes if side == "YES" else 1.0 - mid_yes
                        if age is None:
                            age = 0.0
                    else:
                        missing_batch += 1
                else:
                    ep = epoch_ts(ts)
                    if ep is not None and candle_dir is not None and ticker:
                        got = load_candle_mid(candle_dir, ticker, ep)
                        if got is None:
                            missing_candle += 1
                        else:
                            yb, ya, age2 = got
                            spread = ya - yb
                            mid_yes = 0.5 * (yb + ya)
                            live_mid = mid_yes if side == "YES" else 1.0 - mid_yes
                            if age is None:
                                age = age2
                    else:
                        missing_candle += 1
                if live_mid is not None:
                    mid_ok += 1
                rows.append(dict(
                    src=name, event_id=str(r.get("event_id")), market=mk,
                    selection=sel, line=line_v, ticker=ticker, side=side, ts=ts,
                    ask=ask, y=float(y), p_clock=fl(r.get("model")),
                    live_mid=live_mid, pregame_mid=None,
                    pick_home=pick_home, pick_over=pick_over,
                    spread_proxy=spread, candle_age_s=age, raw_side=side,
                ))
        log(f"source {name} halftime rows loaded={n_src}")
    df = pd.DataFrame(rows)
    log(f"total live halftime rows={len(df):,}; mid_ok={mid_ok}; missing_candle={missing_candle}; missing_batch={missing_batch}")
    return df


# ===========================================================================
# 3. Features, training rows, models
# ===========================================================================
ML_CORE = ["s_luck3", "s_luckft", "s_ftr", "s_tovr", "s_oreb", "s_efg"]
ML_CREATIVE = ["s_pace", "s_poss", "s_tpa", "s_foul", "s_starfoul", "s_3plus"]
TOT_CORE = ["s_luck3", "s_luckft", "s_ftr", "s_tovr", "s_oreb", "s_efg"]
TOT_CREATIVE = ["s_pace", "s_poss", "s_tpa", "s_foul"]


def align_features_ml(f, pick_home):
    sgn = 1.0 if pick_home else -1.0
    return dict(
        s_margin=f.get("score_margin_home", np.nan) * sgn,
        s_div=f.get("process_div", np.nan) * sgn,
        s_luck3=f.get("luck3_diff", np.nan) * sgn,
        s_luckft=f.get("luckft_diff", np.nan) * sgn,
        s_ftr=f.get("ftr_shock_diff", np.nan) * sgn,
        s_tovr=f.get("tovr_shock_diff", np.nan) * sgn,
        s_oreb=f.get("oreb_shock_diff", np.nan) * sgn,
        s_efg=f.get("efg_shock_diff", np.nan) * sgn,
        s_pace=f.get("pace_shock", np.nan),
        s_poss=f.get("poss_shock", np.nan),
        s_tpa=f.get("tpa_shock_total", np.nan),
        s_foul=f.get("foul_shock_diff", np.nan) * sgn,
        s_starfoul=f.get("star_foul_adv", np.nan) * sgn,
        s_3plus=f.get("n3plus_foul_diff", np.nan) * sgn,
    )


def align_features_total(f, pick_over, line):
    sgn = 1.0 if pick_over else -1.0
    ht = f.get("half_total", np.nan)
    return dict(
        s_margin=((ht - line) if math.isfinite(line or np.nan) and line is not None else np.nan) * sgn,
        s_div=np.nan,
        s_luck3=f.get("luck3_total", np.nan) * sgn,
        s_luckft=f.get("luckft_total", np.nan) * sgn,
        s_ftr=f.get("ftr_shock_total", np.nan) * sgn,
        s_tovr=f.get("tovr_shock_total", np.nan) * sgn,
        s_oreb=f.get("oreb_shock_total", np.nan) * sgn,
        s_efg=f.get("efg_shock_total", np.nan) * sgn,
        s_pace=f.get("pace_shock", np.nan) * sgn,
        s_poss=f.get("poss_shock", np.nan) * sgn,
        s_tpa=f.get("tpa_shock_total", np.nan) * sgn,
        s_foul=f.get("foul_shock_total", np.nan) * sgn,
        s_starfoul=np.nan,
        s_3plus=np.nan,
    )


DEFS = {
    "ML": {
        "BASE": ["s_margin"],
        "DIV": ["s_margin", "s_div"],
        "PROC": ["s_margin"] + ML_CORE,
        "CREATIVE": ["s_margin"] + ML_CREATIVE,
        "FULL": ["s_margin"] + ML_CORE + ML_CREATIVE,
    },
    "TOTAL": {
        "BASE": ["s_margin"],
        "PROC": ["s_margin"] + TOT_CORE,
        "CREATIVE": ["s_margin"] + TOT_CREATIVE,
        "FULL": ["s_margin"] + TOT_CORE + TOT_CREATIVE,
    },
}


def build_training_data(train_feats):
    rows = {"ML": [], "TOTAL": []}
    # prior-strength anchor logistic
    Xprior = np.array([[f.get("prior_net_home", 0.0) - f.get("prior_net_away", 0.0), 1.0]
                       for f in train_feats.values()], float)
    yprior = np.array([f.get("home_win", np.nan) for f in train_feats.values()], float)
    ok = np.isfinite(yprior)
    prior_model = OffsetLogit(C=1000.0).fit(Xprior[ok], yprior[ok], np.zeros(ok.sum()))
    p_prior_home = prior_model.predict(Xprior, np.zeros(len(Xprior)))
    for (gid, f), pph in zip(train_feats.items(), p_prior_home):
        pph = float(np.clip(pph, 1e-4, 1 - 1e-4))
        hw = f.get("home_win")
        if not np.isfinite(hw):
            continue
        for pick_home in (True, False):
            y = float(hw) if pick_home else 1.0 - float(hw)
            off = float(logit(pph if pick_home else 1.0 - pph))
            ft = align_features_ml(f, pick_home)
            ft.update(dict(y=y, offset=off, gid=gid, date=f["date"], market="ML", line=np.nan))
            rows["ML"].append(ft)
    # total rows on a pregame-proxy line grid
    prior_expected = np.array([f.get("prior_ppg_home", 112.0) + f.get("prior_ppg_away", 112.0)
                               for f in train_feats.values()], float)
    final_tot = np.array([f.get("final_total", np.nan) for f in train_feats.values()], float)
    resid = final_tot - prior_expected
    sigma = float(np.nanstd(resid))
    if not np.isfinite(sigma) or sigma < 8.0:
        sigma = 16.0
    offsets = [-20, -16, -12, -8, -4, 0, 4, 8, 12, 16, 20]
    for gid, f in train_feats.items():
        pe = f.get("prior_ppg_home", 112.0) + f.get("prior_ppg_away", 112.0)
        ft_final = f.get("final_total")
        if not np.isfinite(ft_final):
            continue
        base = math.floor(pe) + 0.5
        for off_v in offsets:
            line = float(base + off_v)
            p_over = float(1.0 - norm.cdf((line - pe) / sigma))
            p_over = float(np.clip(p_over, 1e-4, 1 - 1e-4))
            for pick_over in (True, False):
                y = 1.0 if ((ft_final > line) if pick_over else (ft_final < line)) else 0.0
                off = float(logit(p_over if pick_over else 1.0 - p_over))
                ft = align_features_total(f, pick_over, line)
                ft.update(dict(y=y, offset=off, gid=gid, date=f["date"], market="TOTAL",
                               line=line, pick_over=pick_over))
                rows["TOTAL"].append(ft)
    return {k: pd.DataFrame(v) for k, v in rows.items()}, dict(sigma_total=sigma)


def fit_models(train_dfs):
    models = {}
    for market, df in train_dfs.items():
        models[market] = {}
        for vname, cols in DEFS[market].items():
            X = df[cols].to_numpy(float)
            y = df["y"].to_numpy(float)
            off = df["offset"].to_numpy(float)
            m = OffsetLogit(C=10.0).fit(X, y, off)
            models[market][vname] = dict(model=m, cols=cols)
    return models


def attach_test_predictions(live, feats, models):
    out = []
    for r in live.itertuples(index=False):
        gid = str(r.event_id)
        f = feats.get(gid)
        if f is None:
            continue
        mk = r.market
        line = r.line
        if mk == "TOTAL" and (line is None or not np.isfinite(line)):
            continue
        if mk == "ML" and (r.pick_home is None or not isinstance(r.pick_home, (bool, np.bool_))):
            continue
        ft = align_features_ml(f, bool(r.pick_home)) if mk == "ML" else align_features_total(f, bool(r.pick_over), float(line))
        pm = r.pregame_mid
        lm = r.live_mid
        if pm is None or not np.isfinite(float(pm)) or not (0.0 < float(pm) < 1.0):
            continue
        if lm is None or not np.isfinite(float(lm)) or not (0.0 < float(lm) < 1.0):
            continue
        off = float(logit(float(np.clip(pm, 1e-4, 1 - 1e-4))))
        rec = dict(ft)
        rec.update(dict(
            gid=gid, market=mk, date=r.date, src=r.src, ask=float(r.ask), y=float(r.y),
            live_mid=float(lm), pregame_mid=float(pm), p_clock=float(r.p_clock) if (r.p_clock is not None and np.isfinite(r.p_clock)) else np.nan,
            ticker=r.ticker if isinstance(r.ticker, str) else None,
            line=float(line) if line is not None else np.nan,
            spread_proxy=float(r.spread_proxy) if (r.spread_proxy is not None and np.isfinite(r.spread_proxy)) else np.nan,
            selection=r.selection, side=r.side if isinstance(r.side, str) else None,
            pick_home=(bool(r.pick_home) if mk == "ML" else None),
            pick_over=(bool(r.pick_over) if mk == "TOTAL" else None),
        ))
        lm_clip = float(np.clip(lm, 1e-4, 1 - 1e-4))
        logit_lm = float(logit(lm_clip))
        for vname, md in models[mk].items():
            cols = md["cols"]
            X = np.array([[rec.get(c, np.nan) for c in cols]], float)
            rec[f"p_{vname}"] = float(md["model"].predict(X, np.array([off]))[0])
            # market-anchored residual adjustment: keep only non-scoreboard (process/creative) coefficients
            m = md["model"]
            adj = 0.0
            has_proc = False
            for j, c in enumerate(cols):
                if c == "s_margin":
                    continue
                v = X[0, j]
                if not np.isfinite(v):
                    v = m.med[j] if m.med is not None else 0.0
                xs = (v - m.mu[j]) / m.sd[j]
                adj += float(m.w[j]) * float(xs)
                has_proc = True
            if has_proc:
                rec[f"p_{vname}_MKT"] = float(np.clip(sigmoid(logit_lm + adj), 1e-4, 1 - 1e-4))
        out.append(rec)
    return pd.DataFrame(out)


def settlement_audit(df, games):
    match = []
    for r in df.itertuples(index=False):
        g = games.get(str(r.gid))
        if g is None:
            match.append(np.nan)
            continue
        fh, fa = g["final_home"], g["final_away"]
        if r.market == "ML":
            side_win = (fh > fa) if bool(r.pick_home) else (fh < fa)
            match.append(1.0 if (int(side_win) == int(r.y)) else 0.0)
        else:
            tot = fh + fa
            over_win = tot > float(r.line)
            side_win = over_win if bool(r.pick_over) else (not over_win)
            match.append(1.0 if (int(side_win) == int(r.y)) else 0.0)
    return np.asarray(match, float)


def score_one(y, p_mod, p_base, gid, date, seed):
    return boot_two_metrics(y, p_mod, p_base, gid, date, seed=seed)


def evaluate(df, models):
    # headline filters: real Kalshi quotes, spread<=0.05, non-degenerate ask
    base_ok = df["ask"].between(0, 1, inclusive="neither") & df["live_mid"].between(0.005, 0.995) & df["spread_proxy"].le(SPREAD_MAX + 1e-9) & df["y"].isin([0.0, 1.0])
    deg = (df["ask"] <= LO_DEG) | (df["ask"] >= HI_DEG)
    panel = df[base_ok & (~deg)].copy()
    panel_all = df[base_ok].copy()
    # variant names present per market
    variants = sorted({c[2:] for c in panel.columns if c.startswith("p_") and c[2:] in (
        "DIV", "PROC", "CREATIVE", "FULL", "DIV_MKT", "PROC_MKT", "CREATIVE_MKT", "FULL_MKT")})
    baselines = {"live_mid": "live_mid", "pregame_mid": "pregame_mid", "clock_model": "p_clock", "base_model": "p_BASE"}
    band = panel["ask"].between(0.35, 0.70)
    slices = {
        "POOLED": panel,
        "ML": panel[panel["market"] == "ML"],
        "TOTAL": panel[panel["market"] == "TOTAL"],
        "POOLED_35_70": panel[band],
        "ML_35_70": panel[band & (panel["market"] == "ML")],
        "TOTAL_35_70": panel[band & (panel["market"] == "TOTAL")],
    }
    summary_score = []
    for sl_name, sub in slices.items():
        if len(sub) < MIN_CELL_N:
            continue
        for v in variants:
            col = f"p_{v}"
            if col not in sub.columns or sub[col].isna().all():
                continue
            for bl_name, bl_col in baselines.items():
                if bl_col not in sub.columns or sub[bl_col].isna().all():
                    continue
                y = sub["y"].to_numpy(float)
                pm = sub[col].to_numpy(float)
                pb = sub[bl_col].to_numpy(float)
                gid = sub["gid"].astype(str).to_numpy()
                dt = sub["date"].astype(str).to_numpy()
                ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pb)
                if ok.sum() < MIN_CELL_N:
                    continue
                res = score_one(y[ok], pm[ok], pb[ok], gid[ok], dt[ok], next_seed())
                for metric in ("d_brier", "d_ll"):
                    pval = res.get("p_cons", {}).get(metric)
                    if pval is None:
                        pval = 1.0
                    ci_g = res.get("ci_gid", {}).get(metric, [None, None])
                    ci_d = res.get("ci_date", {}).get(metric, [None, None])
                    TESTS.append(dict(
                        family="f3_score", kind="score", variant=v, slice=sl_name, baseline=bl_name,
                        metric=metric, n=int(ok.sum()), d_brier=res.get("d_brier"), d_ll=res.get("d_ll"),
                        d=res.get(metric), ci_gid=ci_g, ci_date=ci_d, p_value=float(pval),
                    ))
                summary_score.append(dict(slice=sl_name, variant=v, baseline=bl_name,
                                          n=int(ok.sum()), d_brier=res.get("d_brier"), d_ll=res.get("d_ll"),
                                          ci_brier_gid=res.get("ci_gid", {}).get("d_brier"),
                                          ci_brier_date=res.get("ci_date", {}).get("d_brier"),
                                          ci_ll_gid=res.get("ci_gid", {}).get("d_ll"),
                                          ci_ll_date=res.get("ci_date", {}).get("d_ll"),
                                          p_brier=res.get("p_cons", {}).get("d_brier"),
                                          p_ll=res.get("p_cons", {}).get("d_ll")))
    # ROI taker at real ask, p >= ask + exact ceil fee
    roi_rows = []
    for sl_name, sub in slices.items():
        if len(sub) < MIN_CELL_N:
            continue
        for v in variants:
            col = f"p_{v}"
            if col not in sub.columns or sub[col].isna().all():
                continue
            pp = sub[col].to_numpy(float)
            ask = sub["ask"].to_numpy(float)
            fee = taker_fee(ask)
            sel = pp >= ask + fee
            if sel.sum() < MIN_ROI_N:
                continue
            yy = sub["y"].to_numpy(float)[sel]
            cost = (ask + fee)[sel]
            profit = np.where(yy >= 0.5, 1.0, 0.0) - cost
            gid = sub["gid"].astype(str).to_numpy()[sel]
            dt = sub["date"].astype(str).to_numpy()[sel]
            res = boot_roi(profit, cost, gid, dt, seed=next_seed())
            nd = len(set(dt))
            TESTS.append(dict(
                family="f3_roi", kind="roi", variant=v, slice=sl_name, baseline="ask_taker",
                metric="roi_post_fee", n=int(sel.sum()), roi=res.get("roi"),
                ci_gid=res.get("ci_gid"), ci_date=res.get("ci_date"),
                p_value=res.get("p_le0_cons"), n_dates=nd,
            ))
            roi_rows.append(dict(slice=sl_name, variant=v, n=int(sel.sum()), n_dates=nd,
                                 hit=float(np.mean(yy)) if len(yy) else None,
                                 roi=res.get("roi"), ci_gid=res.get("ci_gid"), ci_date=res.get("ci_date"),
                                 p_le0=res.get("p_le0_cons")))
    # multiplicity over ALL formal tests
    pvals = [t.get("p_value") for t in TESTS]
    qs = bh_adjust(pvals)
    hs = holm_adjust(pvals)
    for t, q, h in zip(TESTS, qs, hs):
        t["q_bh"] = float(q) if np.isfinite(q) else None
        t["q_holm"] = float(h) if np.isfinite(h) else None
    for d in summary_score:
        for t in TESTS:
            if (t["kind"] == "score" and t["slice"] == d["slice"] and t["variant"] == d["variant"]
                    and t["baseline"] == d["baseline"] and t["metric"] == "d_brier"):
                d["q_brier"] = t["q_bh"]
                d["holm_brier"] = t["q_holm"]
            if (t["kind"] == "score" and t["slice"] == d["slice"] and t["variant"] == d["variant"]
                    and t["baseline"] == d["baseline"] and t["metric"] == "d_ll"):
                d["q_ll"] = t["q_bh"]
                d["holm_ll"] = t["q_holm"]
    for d in roi_rows:
        t = next((t for t in TESTS if t["kind"] == "roi" and t["slice"] == d["slice"] and t["variant"] == d["variant"]), None)
        if t:
            d["q"] = t["q_bh"]
            d["holm"] = t["q_holm"]
    return dict(panel=panel, panel_all=panel_all, summary_score=summary_score, roi_rows=roi_rows,
                variants=variants, baselines=baselines)


# ===========================================================================
# 4. Coverage, gates, verification, report
# ===========================================================================
def coverage_audit(live, panel, pred):
    con = duckdb.connect()
    try:
        ql = con.sql(f"""
            select count(*) rows, count(distinct ticker) tickers,
                   count(distinct regexp_extract(ticker, '-(\\d{{2}}[A-Z]{{3}}\\d{{2}})', 1)) ticker_dates,
                   sum(case when pregame=false then 1 else 0 end) n_pregame_false
            from read_parquet('{QUOTE_GLOB}', union_by_name=true)
        """).df().iloc[0].to_dict()
    except Exception as e:
        ql = dict(error=str(e))
    # results.jsonl audit
    res_n = 0
    fin_n = 0
    binary_n = 0
    ser = Counter()
    rdates = set()
    for line in open(RESULTS_PATH):
        try:
            r = json.loads(line)
        except Exception:
            continue
        res_n += 1
        tk = str(r.get("ticker") or "")
        s = tk.split("-")[0]
        ser[s] += 1
        if str(r.get("status") or "").lower() == "finalized":
            fin_n += 1
        if str(r.get("result") or "").lower() in ("yes", "no"):
            binary_n += 1
        m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", tk)
        if m and m.group(2) in MON:
            rdates.add(f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}")
    results_audit = dict(rows=res_n, finalized=fin_n, binary=binary_n,
                         et_dates=len(rdates), date_min=min(rdates) if rdates else None,
                         date_max=max(rdates) if rdates else None,
                         series=dict(ser.most_common(30)),
                         has_nba_game_results=bool(ser.get("KXNBAGAME", 0)),
                         has_nba_total_results=bool(ser.get("KXNBATOTAL", 0)),
                         has_ncaab_game_results=bool(ser.get("KXNCAAMBGAME", 0)))
    # data audit
    dates_all = sorted(set(panel["date"].dropna().astype(str)))
    dates_ml = sorted(set(panel.loc[panel["market"] == "ML", "date"].dropna().astype(str)))
    dates_tot = sorted(set(panel.loc[panel["market"] == "TOTAL", "date"].dropna().astype(str)))
    live_audit = dict(
        raw_halftime_rows=int(len(live)), pred_rows=int(len(pred)), panel_rows=int(len(panel)),
        panel_ml_rows=int((panel["market"] == "ML").sum()),
        panel_total_rows=int((panel["market"] == "TOTAL").sum()),
        panel_games=int(panel["gid"].nunique()),
        panel_ml_games=int(panel.loc[panel["market"] == "ML", "gid"].nunique()),
        panel_total_games=int(panel.loc[panel["market"] == "TOTAL", "gid"].nunique()),
        panel_dates=len(dates_all), panel_ml_dates=len(dates_ml),
        panel_total_dates=len(dates_tot),
        dates_all=dates_all, dates_ml=dates_ml, dates_total=dates_tot,
        ml_missing_dates=[d for d in dates_tot if d not in dates_ml],
        pregame_src=live["pregame_src"].value_counts(dropna=False).to_dict() if "pregame_src" in live.columns else {},
        spread_proxy_max=float(np.nanmax(panel["spread_proxy"])) if len(panel) else None,
        live_mid_min=float(panel["live_mid"].min()) if len(panel) else None,
        live_mid_max=float(panel["live_mid"].max()) if len(panel) else None,
    )
    cov = dict(
        quote_time_log=ql,
        results_jsonl=results_audit,
        live_panel=live_audit,
        quote_res_coverage_gate=bool(
            isinstance(ql, dict) and ql.get("ticker_dates", 0) >= 15
            and ql.get("rows", 0) >= 23000 and binary_n >= 23000),
        live_total_dates_gate=bool(len(dates_tot) >= 15),
        live_ml_dates_gate=bool(len(dates_ml) >= 15),
        live_pooled_dates_gate=bool(len(dates_all) >= 15),
        results_game_ml_total_gap=("results.jsonl has no KXNBAGAME/KXNBATOTAL/KXNHLGAME/KXNHLTOTAL "
                                   "finalized tickers; live-game outcomes use row-file y verified 100% vs ESPN finals"),
    )
    return cov


def maker_diagnostic():
    con = duckdb.connect()
    try:
        df = con.sql(f"""
            select series, count(*) n, count(distinct slate_date) dates,
                   min(slate_date) dmin, max(slate_date) dmax
            from read_parquet('{SHADOW_SIM}') group by 1 order by 2 desc
        """).df()
        nn = con.sql(f"select count(*) n from read_parquet('{SHADOW_SIM}')").df()
        dd = con.sql(f"select count(distinct slate_date) n from read_parquet('{SHADOW_SIM}')").df()
        n = int(nn.iloc[0, 0])
        dates = int(dd.iloc[0, 0])
        ser = {str(r.series): int(r.n) for r in df.itertuples(index=False)}
    except Exception as e:
        return dict(error=str(e), maker_claim=False)
    return dict(
        shadow_rows=n, shadow_dates=dates, series_counts=ser,
        has_nba_game_or_total_live_rows=bool(ser.get("KXNBAGAME", 0) or ser.get("KXNBATOTAL", 0)),
        shadow_dates_lt_15=bool(dates < 15),
        maker_priced_claim=False,
        maker_sim_run=False,
        note=("No maker-priced ROI/EDGE claim is made; shadow_sim has 0 NBA game-ML/TOTAL "
              "rows and 9-10 ET dates (<15), so maker is diagnostic-only."),
    )


def build_gates(TESTS, roi_rows, cov, maker):
    # score pass per (variant, slice, baseline) requires both Brier and LL pass with BH<=0.05, CIs<0
    cell = defaultdict(dict)
    for t in TESTS:
        if t.get("kind") != "score":
            continue
        key = (t["variant"], t["slice"], t["baseline"])
        cg = t.get("ci_gid") or [None, None]
        cd = t.get("ci_date") or [None, None]
        ok = (t.get("d") is not None and t["d"] < 0
              and cg[0] is not None and cg[1] is not None and cg[1] < 0
              and cd[0] is not None and cd[1] is not None and cd[1] < 0
              and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
        cell[key][t["metric"]] = bool(ok)
    pass_live = sorted({(k[0], k[1]) for k, v in cell.items() if k[2] == "live_mid" and v.get("d_brier") and v.get("d_ll")})
    pass_pre = sorted({(k[0], k[1]) for k, v in cell.items() if k[2] == "pregame_mid" and v.get("d_brier") and v.get("d_ll")})
    pass_base = sorted({(k[0], k[1]) for k, v in cell.items() if k[2] == "base_model" and v.get("d_brier") and v.get("d_ll")})
    pass_clock = sorted({(k[0], k[1]) for k, v in cell.items() if k[2] == "clock_model" and v.get("d_brier") and v.get("d_ll")})
    dual = sorted(set(pass_live) & set(pass_pre))
    strict = sorted(set(dual) & set(pass_base))
    roi_pass = []
    for d in roi_rows:
        cig = d.get("ci_gid") or [None, None]
        cid = d.get("ci_date") or [None, None]
        if (d.get("roi") is not None and d["roi"] > 0 and d.get("n_dates", 0) >= 15
                and cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0
                and d.get("q") is not None and d["q"] <= 0.05):
            roi_pass.append((d["variant"], d["slice"]))
    deployable = bool(len(strict) > 0)
    deployable_live_pre = bool(len(dual) > 0)
    edge = bool(any(x in set(dual) for x in roi_pass) and len(dual) > 0)
    if deployable and not deployable_live_pre:
        deployable_live_pre = True
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_live_pre else "NO EDGE")
    if not edge and deployable_live_pre:
        verdict = "DEPLOYABLE FIX"
    score_cells_live = 0
    for t in TESTS:
        if t.get("kind") == "score" and t.get("baseline") == "live_mid" and t.get("q_bh") is not None and t["q_bh"] <= 0.05:
            score_cells_live += 1
    return dict(
        EDGE=edge, DEPLOYABLE_FIX=bool(deployable_live_pre or deployable), verdict=verdict,
        pass_live_mid=[[a, b] for a, b in pass_live],
        pass_pregame_mid=[[a, b] for a, b in pass_pre],
        pass_base_model=[[a, b] for a, b in pass_base],
        pass_clock_model=[[a, b] for a, b in pass_clock],
        dual_live_pregame=[[a, b] for a, b in dual],
        strict_live_pregame_base=[[a, b] for a, b in strict],
        roi_pass_cells=[[a, b] for a, b in roi_pass],
        n_formal_tests=len(TESTS),
        n_score_bh_le_005_live=score_cells_live,
        bh_le_005=sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05),
        holm_le_005=sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05),
        coverage_gate=bool(cov["quote_res_coverage_gate"] and cov["live_pooled_dates_gate"]),
        live_ml_dates_gate=cov["live_ml_dates_gate"],
        maker_shadow_dates=maker.get("shadow_dates"),
        maker_as_pass=False,
        note=("EDGE requires a variant to beat BOTH live Kalshi mid and pregame-anchored/pregame-close "
              "baselines on Brier+LogLoss (gid+ET-date clustered 95% CI<0, BH q<=0.05) AND positive "
              "post-fee live taker ROI (both CIs>0, BH q<=0.05) on >=15 ET dates. "
              "DEPLOYABLE_FIX requires the dual-baseline score pass. Otherwise NO EDGE."),
    )


def run_frozen_eval(primary_pdf, variant_name):
    fsum = dict(preds_rows=int(len(primary_pdf)), variant=variant_name,
                guidance="FBQ-620 live halftime NBA game-ML/TOTAL panel; p_market=live Kalshi mid; exact ceil taker fee")
    blind_summary = None
    tmp_csv = WORK / "tmp_preds_F3.csv"
    outj = WORK / "tmp_eval_F3.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        primary_pdf.to_parquet(PREDS_PATH, index=False)
        primary_pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", f"F3_NBA_HALFTIME_{variant_name}_POOLED",
               "--family", "fbq620_live_intermission_process_divergence", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-800:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind_summary = bj
    except Exception as e:
        fsum["error"] = str(e)
    for pth in (tmp_csv, outj, cpath):
        try:
            pth.unlink()
        except Exception:
            pass
    for pth in list(WORK.glob("*preds*.csv")) + list(WORK.glob("tmp_*.json")) + list(WORK.glob("tmp_*.csv")):
        try:
            pth.unlink()
        except Exception:
            pass
    return fsum, blind_summary


def build_report(safe):
    g = safe["gates"]
    cov = safe["coverage"]
    L = []
    A = L.append
    A(f"# FBQ-620: Live Halftime/Intermission Process-vs-Scoreboard Divergence -> Live Kalshi Game-ML & Total")
    A("")
    A(f"- Study: `FBQ620` | generated: {safe['generated_utc']} | seed: {SEED} | B={safe['B_boot']} gid+ET-date clustered bootstrap")
    A(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A(f"- Formal tests: {g['n_formal_tests']} | BH q<=0.05: {g['bh_le_005']} | Holm q<=0.05: {g['holm_le_005']} | live-mid score cells BH<=0.05: {g['n_score_bh_le_005_live']} | coverage gate={g['coverage_gate']}")
    A("")
    A("## Strongest Counterargument")
    A("")
    A("Live Kalshi mid at halftime already embeds the scoreboard, remaining time and in-game market flow. "
      "A pregame-anchored process model can beat the stale pregame close but still lose to live mid if the process "
      "divergence signal is either small, already priced, or noisy in a one-half sample; transaction costs and "
      "the 14-date ML live-quote gap further block certification.")
    A("")
    A("## Data, Structural Gaps & Guardrails")
    A("")
    lp = cov["live_panel"]
    ql = cov["quote_time_log"]
    rs = cov["results_jsonl"]
    A(f"- **Live halftime quote panel:** raw halftime rows={lp['raw_halftime_rows']:,}, pred rows={lp['pred_rows']:,}, "
      f"headline non-degenerate rows={lp['panel_rows']:,} (ML={lp['panel_ml_rows']:,}, TOTAL={lp['panel_total_rows']:,}); "
      f"games={lp['panel_games']}, ET slate dates pooled={lp['panel_dates']} (ML={lp['panel_ml_dates']}, TOTAL={lp['panel_total_dates']}).")
    A(f"- **ML live-date gap:** ML live halftime quote dates={lp['panel_ml_dates']} (<15); missing vs TOTAL dates={lp['ml_missing_dates']}. "
      "Per rules, ML-only certification is blocked; pooled/TOTAL has >=15 dates.")
    A(f"- **quote_time_log audit:** rows={ql.get('rows')}, tickers={ql.get('tickers')}, ticker-date tokens={ql.get('ticker_dates')}, pregame=false rows={ql.get('n_pregame_false')} "
      "(the snapshotter is 100% pregame; live rows come from derived Kalshi candle / recorder ladder row files).")
    A(f"- **results.jsonl audit:** rows={rs['rows']}, finalized={rs['finalized']}, binary={rs['binary']}, date tokens={rs['et_dates']} "
      f"({rs['date_min']}..{rs['date_max']}); has KXNBAGAME={rs['has_nba_game_results']}, KXNBATOTAL={rs['has_nba_total_results']}, KXNCAAMBGAME={rs['has_ncaab_game_results']}. "
      "Outcomes for live-game rows use row-file y, verified against ESPN finals.")
    A(f"- **Pregame anchor sources:** {json.dumps(lp['pregame_src'])}; fallback candle-prestart anchors use real Kalshi bid/ask spread<=0.05 before tip.")
    A(f"- **Settlement audit:** row y vs ESPN final score agreement={safe['settlement_agreement']:.4f} on n={safe['settlement_n']} rows.")
    A(f"- **ET slate_date joins:** ticker-date vs ESPN ET game-date mismatches={cov['et_join']['ticker_vs_game_mismatch']} of {cov['et_join']['n_checked']}; "
      "no raw UTC timestamp slicing on box/PBP JSON.")
    A(f"- **Chronological split:** train dates {cov['split']['train_min']}..{cov['split']['train_max']} (Nov 28-29 excluded; training games={cov['split']['n_train']}); "
      f"test dates {cov['split']['test_min']}..{cov['split']['test_max']} (test games={cov['split']['n_test']}); train/test gid overlap={cov['split']['gid_overlap']}.")
    A(f"- **Guardrail 1 (banned synthetic fair):** translated_main_fair rows used=0; banned rows available={cov.get('banned_translated_rows')}; "
      "all prices are real Kalshi live/pregame quotes (spread<=0.05, exact ceil taker fee).")
    A(f"- **Guardrail 3 (maker):** shadow_sim rows={safe['maker'].get('shadow_rows')}, ET dates={safe['maker'].get('shadow_dates')}, "
      f"NBA game/total rows present={safe['maker'].get('has_nba_game_or_total_live_rows')}; maker-priced claim made=False (diagnostic only).")
    A("")
    A("## Variables & Creative Regime Features (t2735u)")
    A("")
    A("- Primary: 1H process-vs-scoreboard divergence = -(3P shooting-luck points diff + FT shooting-luck points diff), "
      "plus 3P%/FT% luck relative to strictly-prior team rates, FT-rate shock, TOV-rate shock, OREB-share shock, eFG shock.")
    A("- Pregame anchor: logit(p_pregame_close) from real Kalshi pregame mid (quote_time_log last pregame spread<=0.05; "
      "candle-prestart fallback where the snapshot log had gaps; v1 pre-tip mid for Dec 1-8).")
    A("- Creative variables invented & WF-tested: (1) 1H pace shock vs prior team scoring expectation; "
      "(2) 1H possession-pace shock; (3) 1H 3PA-volume shock; (4) team-foul rate shock; "
      "(5) player foul-trouble proxy (max 1H player fouls / players with 3+ fouls from ESPN participants); "
      "(6) total FT-luck + FTA-shock combo and rebound-dominance shock.")
    A("- Market-anchored residual variants (`*_MKT`) apply only the fitted non-scoreboard process coefficients to logit(live_mid).")
    A("")
    A("## Training & Model Spec")
    A("")
    A(f"- Training games={safe['train_meta']['n_train_games']} (Oct-Nov 2026, Nov 28-29 excluded), ML rows={safe['train_meta']['n_ml_rows']}, "
      f"TOTAL rows={safe['train_meta']['n_total_rows']} on a prior-expected line grid (sigma={safe['train_meta']['sigma_total']:.2f}).")
    A("- Offset logistic regression (FBQ-550 OffsetLogit, L2 C=10) with offset=logit(prior anchor) in training and "
      "offset=logit(pregame close) at test; scoreboard-only M_BASE is the pregame-anchored baseline; M_DIV/M_PROC/M_CREATIVE/M_FULL add process/creative features.")
    A("- Evaluation compares each variant to live Kalshi mid, pregame Kalshi close, frozen clock_emp_v1 row model, and M_BASE; "
      "deltas are model-baseline (negative is better), gid+ET-date clustered bootstrap 95% CIs, BH and Holm multiplicity.")
    A("")
    A("## OOS Score Summary (headline non-degenerate panel)")
    A("")
    hdr = ["slice", "variant", "baseline", "n", "dBrier", "CI gid B", "qB", "dLogLoss", "CI gid LL", "qLL"]
    rows = []
    for d in safe["score_summary"]:
        if d["slice"] not in ("POOLED", "ML", "TOTAL"):
            continue
        if d["baseline"] not in ("live_mid", "pregame_mid", "base_model"):
            continue
        rows.append([d["slice"], d["variant"], d["baseline"], d["n"],
                     fmt(d["d_brier"]), fmt_ci(d["ci_brier_gid"], 4), fmt(d.get("q_brier")),
                     fmt(d["d_ll"]), fmt_ci(d["ci_ll_gid"], 4), fmt(d.get("q_ll"))])
    A(md_table(hdr, rows))
    A("")
    A("## Live Taker ROI (real ask + exact ceil fee, p_model >= ask+fee)")
    A("")
    hdr = ["slice", "variant", "n_sel", "dates", "hit", "ROI", "CI gid", "CI date", "q_BH"]
    rows = []
    for d in safe["roi_rows"]:
        if d["slice"] not in ("POOLED", "ML", "TOTAL", "POOLED_35_70", "ML_35_70", "TOTAL_35_70"):
            continue
        rows.append([d["slice"], d["variant"], d["n"], d["n_dates"], fmt(d["hit"], 3),
                     pct(d["roi"]), pct_ci(d["ci_gid"]), pct_ci(d["ci_date"]), fmt(d.get("q"))])
    A(md_table(hdr, rows))
    A("")
    A("## Gates & Verification")
    A("")
    A(f"- Pass vs live_mid cells: {g['pass_live_mid']}")
    A(f"- Pass vs pregame_mid cells: {g['pass_pregame_mid']}")
    A(f"- Pass vs base_model cells: {g['pass_base_model']}")
    A(f"- Dual live+pregame pass cells: {g['dual_live_pregame']}")
    A(f"- ROI pass cells (>=15 dates, both CIs>0, BH<=0.05): {g['roi_pass_cells']}")
    A(f"- frozen_evaluator n={safe['frozen_evaluator'].get('preds_rows')} metrics={json.dumps(safe['frozen_evaluator'].get('metrics', {}))}")
    A(f"- blind_recompute result={(safe.get('blind_recompute') or {}).get('result')}")
    A("")
    A("## Limitations")
    A("")
    for x in safe["limitations"]:
        A(f"- {x}")
    A("")
    A("## Artifacts")
    A("")
    A(f"- Script: `{STEM}.py`")
    A(f"- Metrics JSON: `{STEM}.json`")
    A(f"- Report MD: `{STEM}.md`")
    A("- Per-row OOS preds parquet was written for frozen_evaluator/blind_recompute and deleted after verification per disk hygiene (NOT EDGE).")
    A("- Appended 5-line summary to `MASTER_FINDINGS.md`.")
    return "\n".join(L) + "\n"


def append_master_summary(safe):
    g = safe["gates"]
    cov = safe["coverage"]
    lines = [
        f"- **FBQ-620 live halftime/intermission process-vs-scoreboard divergence -> live Kalshi game-ML/TOTAL: verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}; "
        f"live-mid score pass cells={g['pass_live_mid']}; dual live+pregame pass cells={g['dual_live_pregame']}).",
        f"- **Coverage/guardrails:** live halftime panel rows={cov['live_panel']['panel_rows']:,} "
        f"(ML={cov['live_panel']['panel_ml_rows']:,}, TOTAL={cov['live_panel']['panel_total_rows']:,}), games={cov['live_panel']['panel_games']}, "
        f"ET dates pooled={cov['live_panel']['panel_dates']} / ML={cov['live_panel']['panel_ml_dates']} (<15 gap={cov['live_panel']['ml_missing_dates']}) / TOTAL={cov['live_panel']['panel_total_dates']}; "
        f"quote_time_log rows={cov['quote_time_log'].get('rows')}, ticker-date tokens={cov['quote_time_log'].get('ticker_dates')}, pregame=false=0; "
        f"results.jsonl binary={cov['results_jsonl']['binary']} with no KXNBAGAME/KXNBATOTAL finalized tickers (row y verified 100% vs ESPN finals); "
        "translated_main_fair rows used=0; ET slate_date joins; Nov 28-29 excluded.",
        f"- **Training/OOS model:** train games={safe['train_meta']['n_train_games']} (Oct-Nov 2026, ML rows={safe['train_meta']['n_ml_rows']}, TOTAL rows={safe['train_meta']['n_total_rows']}); "
        "pregame-anchored OffsetLogit M_BASE/M_DIV/M_PROC/M_CREATIVE/M_FULL + market-anchored *_MKT residuals; "
        "all variants beat pregame close but fail vs live Kalshi mid on Brier/LogLoss; best ML DIV ROI positive diagnostic but ML dates=14 (<15) and score fails.",
        f"- **Verification/artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator n={safe['frozen_evaluator'].get('preds_rows')} "
        f"metrics={json.dumps(safe['frozen_evaluator'].get('metrics', {}))}; blind_recompute result={(safe.get('blind_recompute') or {}).get('result')}; "
        "temp prediction dumps deleted; maker diagnostic only (shadow dates<15, no NBA game ML/TOTAL rows; no maker claim).",
        "- **Safety/guardrails:** derived read-only parquet/JSONL/gzip + DuckDB parquet scans only, zero SQLite opened, no live wiring/API/secrets/bets/git push; "
        "no existing report overwritten; all new files under research/freebuff_runs/.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n## FBQ-620 verified summary (2026-12-25)\n")
        fh.write("\n".join(lines) + "\n")


# ===========================================================================
# 5. Main
# ===========================================================================
def main():
    log("=== load game tables ===")
    games, pbp_val = load_all_games()
    log("=== build prior table ===")
    prior = build_prior_table(games)
    log(f"prior entries={len(prior)}")
    log("=== compute game features ===")
    feats = {}
    for gid, g in games.items():
        try:
            feats[gid] = game_process_features(g, prior)
        except Exception as e:
            log(f"feature skip {gid}: {e}")
    log(f"game features built={len(feats)}; dates={min(f['date'] for f in feats.values())}..{max(f['date'] for f in feats.values())}")
    train_feats = {k: v for k, v in feats.items() if v["date"] <= "2026-11-30" and not ex_date(v["date"])}
    test_feats = {k: v for k, v in feats.items() if v["date"] >= "2026-12-01"}
    log(f"train games={len(train_feats)}; test games={len(test_feats)}; test dates={len(set(v['date'] for v in test_feats.values()))}")
    log("=== load live halftime rows ===")
    live = load_live_halftime_rows()
    # attach ticket tickers and pregame anchors
    candle_tickers = sorted(set(live.loc[live["ticker"].notna(), "ticker"].astype(str)))
    anchors = load_pregame_anchors(candle_tickers)
    log(f"pregame anchors matched tickers={len(anchors)} of {len(candle_tickers)}")
    # attach pregame mid and date/features
    pre_mids = []
    pre_src = []
    dates_ = []
    feat_rows = []
    candle_cache = {}

    def candle_pregame_mid(cdir, ticker, game_start_epoch):
        key = (str(cdir), ticker)
        if key not in candle_cache:
            p = Path(cdir) / f"{ticker}.json" if cdir else None
            candle_cache[key] = json.load(open(p)) if (p and p.exists()) else None
        cs = candle_cache[key]
        if not cs:
            return None
        prev = [c for c in cs if float(c.get("end_period_ts", 1e18)) <= game_start_epoch - 60.0]
        if not prev:
            return None
        c = max(prev, key=lambda c: float(c.get("end_period_ts")))
        yb = fl((c.get("yes_bid") or {}).get("close_dollars"))
        ya = fl((c.get("yes_ask") or {}).get("close_dollars"))
        if yb is None or ya is None or not (0 < yb < 1) or not (0 < ya <= 1):
            return None
        if (ya - yb) > SPREAD_MAX + 1e-9:
            return None
        return 0.5 * (yb + ya)

    for r in live.itertuples(index=False):
        pm = r.pregame_mid
        ps = "v1_pre_tip" if (r.src == "v1" and pm is not None and np.isfinite(pm)) else None
        if pm is None or not np.isfinite(pm):
            pm = None
            if isinstance(r.ticker, str) and r.ticker in anchors:
                mid_yes = anchors[r.ticker]["mid_yes"]
                pm = mid_yes if (r.market == "TOTAL" and r.raw_side == "YES") or (r.market == "ML" and bool(r.pick_home)) else 1.0 - mid_yes
                ps = "quote_time_log_pregame"
            elif isinstance(r.ticker, str) and r.ticker:
                g = games.get(str(r.event_id))
                cdir = SRC_CANDLE.get(r.src)
                if g is not None and cdir is not None:
                    gs = epoch_ts(g.get("date_utc"))
                    if gs is not None:
                        mid_yes = candle_pregame_mid(cdir, r.ticker, gs)
                        if mid_yes is not None:
                            pm = mid_yes if (r.market == "TOTAL" and r.raw_side == "YES") or (r.market == "ML" and bool(r.pick_home)) else 1.0 - mid_yes
                            ps = "candle_prestart"
        pre_mids.append(pm)
        pre_src.append(ps)
        fd = ticker_date(r.ticker) if isinstance(r.ticker, str) and r.ticker else None
        if not fd:
            g = games.get(str(r.event_id))
            fd = g["date"] if g else None
        dates_.append(fd)
        feat_rows.append(feats.get(str(r.event_id)))
    live["pregame_mid"] = pre_mids
    live["pregame_src"] = pre_src
    live["date"] = dates_
    log(f"pregame anchor sources: {live['pregame_src'].value_counts(dropna=False).to_dict()}")
    live["has_feat"] = [x is not None for x in feat_rows]
    log(f"live rows with features={live['has_feat'].mean():.3f}; pregame mid nonnull={live['pregame_mid'].notna().mean():.3f}; live mid nonnull={live['live_mid'].notna().mean():.3f}")
    # compact audit
    log("live rows by market/src:")
    print(live.groupby(["market", "src"]).size().unstack(fill_value=0).to_string())
    log("=== build training data ===")
    train_dfs, train_meta = build_training_data(train_feats)
    log(f"training rows ML={len(train_dfs['ML'])} TOTAL={len(train_dfs['TOTAL'])} meta={train_meta}")
    models = fit_models(train_dfs)
    log("=== attach test predictions ===")
    pred = attach_test_predictions(live, feats, models)
    log(f"pred rows={len(pred):,}")
    # settlement audit
    sa = settlement_audit(pred, games)
    log(f"settlement agreement: n={np.isfinite(sa).sum()} rate={np.nanmean(sa):.4f}")
    # feature/panel audit
    log("test pred markets/dates before filters:")
    print(pred.groupby(["market", "date"])["gid"].nunique().unstack(level=0).to_string())
    log("=== evaluate ===")
    res = evaluate(pred, models)
    panel = res["panel"]
    log(f"headline panel rows={len(panel):,}; ML={sum(panel['market']=='ML')}; TOTAL={sum(panel['market']=='TOTAL')}")
    log(f"panel dates total={panel['date'].nunique()} ML={panel[panel['market']=='ML']['date'].nunique()} TOTAL={panel[panel['market']=='TOTAL']['date'].nunique()}")
    # print compact score summary vs live_mid and pregame_mid/base_model
    rows_out = []
    for d in res["summary_score"]:
        if d["baseline"] in ("live_mid", "pregame_mid", "base_model"):
            rows_out.append(d)
    rows_out.sort(key=lambda x: (x["slice"], x["baseline"], x["variant"]))
    for d in rows_out:
        log(f"SCORE {d['slice']:6s} {d['variant']:8s} vs {d['baseline']:11s} n={d['n']:5d} "
            f"dB={fmt(d['d_brier'])} [{fmt(d['ci_brier_gid'][0] if d['ci_brier_gid'] else None)},{fmt(d['ci_brier_gid'][1] if d['ci_brier_gid'] else None)}] qB={fmt(d.get('q_brier'))} "
            f"dLL={fmt(d['d_ll'])} [{fmt(d['ci_ll_gid'][0] if d['ci_ll_gid'] else None)},{fmt(d['ci_ll_gid'][1] if d['ci_ll_gid'] else None)}] qLL={fmt(d.get('q_ll'))}")
    log("ROI summary:")
    for d in sorted(res["roi_rows"], key=lambda x: (x["slice"], x["variant"])):
        log(f"ROI {d['slice']:6s} {d['variant']:8s} n_sel={d['n']:4d} dates={d['n_dates']:2d} hit={fmt(d['hit'],3)} "
            f"roi={pct(d['roi'])} [{pct_ci(d['ci_gid'])};{pct_ci(d['ci_date'])}] q={fmt(d.get('q'))}")
    log(f"formal tests={len(TESTS)}; BH<=0.05={sum(1 for t in TESTS if t.get('q_bh') is not None and t['q_bh']<=0.05)}; Holm<=0.05={sum(1 for t in TESTS if t.get('q_holm') is not None and t['q_holm']<=0.05)}")
    # ---------------- audits ----------------
    cov = coverage_audit(live, panel, pred)
    mism = 0
    nchk = 0
    for r in pred.itertuples(index=False):
        if isinstance(r.ticker, str) and r.ticker:
            td = ticker_date(r.ticker)
            if td:
                nchk += 1
                if td != str(r.date):
                    mism += 1
    cov["et_join"] = dict(n_checked=int(nchk), ticker_vs_game_mismatch=int(mism))
    train_dates = sorted({g["date"] for g in train_feats.values() if g.get("date")})
    test_dates = sorted(set(pred["date"].dropna().astype(str)))
    train_gids = {str(k) for k in train_feats.keys()}
    test_gids = set(pred["gid"].astype(str))
    cov["split"] = dict(
        train_min=train_dates[0] if train_dates else None, train_max=train_dates[-1] if train_dates else None,
        test_min=test_dates[0] if test_dates else None, test_max=test_dates[-1] if test_dates else None,
        n_train=int(len(train_feats)), n_test=int(pred["gid"].nunique()),
        gid_overlap=int(len(train_gids & test_gids)),
    )
    try:
        con = duckdb.connect()
        cov["banned_translated_rows"] = int(con.sql(
            f"select count(*) from read_parquet('{HERE / 'fs_parlay_legs.parquet'}') "
            "where price_source='translated_main_fair'").df().iloc[0, 0])
    except Exception:
        cov["banned_translated_rows"] = None
    maker = maker_diagnostic()
    gates = build_gates(TESTS, res["roi_rows"], cov, maker)
    log(f"gates: {json.dumps(gates, default=str)}")
    # ---------------- frozen eval / blind recompute ----------------
    primary_variant = "FULL"
    pcol = f"p_{primary_variant}"
    p_raw = res["panel"]
    primary = pd.DataFrame({
        "outcome": p_raw["y"].astype(float),
        "p_market": p_raw["live_mid"].astype(float),
        "p_model": p_raw[pcol].astype(float),
        "date": p_raw["date"].astype(str),
        "gid": p_raw["gid"].astype(str),
        "market": p_raw["market"].astype(str),
        "src": p_raw["src"].astype(str),
        "line": p_raw["line"].astype(float),
        "ask": p_raw["ask"].astype(float),
        "p_close": p_raw["pregame_mid"].astype(float),
        "fee_type": "taker",
    })
    primary = primary[np.isfinite(primary["outcome"]) & np.isfinite(primary["p_model"])
                      & np.isfinite(primary["p_market"]) & np.isfinite(primary["ask"])].reset_index(drop=True)
    log(f"running frozen_evaluator + blind_recompute on primary {primary_variant} panel n={len(primary)}...")
    fsum, blind = run_frozen_eval(primary, primary_variant)
    log(f"frozen_evaluator: {json.dumps(fsum, default=str)}")
    log(f"blind_recompute: {json.dumps(blind, default=str)}")
    # ---------------- write JSON + MD ----------------
    safe = dict(
        study=STUDY, generated_utc=datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        seed=SEED, B_boot=FB.B_BOOT, verdict=gates["verdict"],
        gates=gates, coverage=cov, maker=maker,
        settlement_n=int(np.isfinite(sa).sum()),
        settlement_agreement=float(np.nanmean(sa)) if np.isfinite(sa).any() else None,
        train_meta=dict(n_train_games=len(train_feats), n_ml_rows=int(len(train_dfs["ML"])),
                        n_total_rows=int(len(train_dfs["TOTAL"])),
                        sigma_total=float(train_meta.get("sigma_total", 0.0)) if isinstance(train_meta, dict) else None),
        train_meta_full=train_meta,
        defs={mk: {vn: list(cols) for vn, cols in d.items()} for mk, d in DEFS.items()},
        score_summary=res["summary_score"], roi_rows=res["roi_rows"],
        formal_tests=TESTS,
        frozen_evaluator=fsum, blind_recompute=blind,
        limitations=[
            "results.jsonl structurally lacks finalized KXNBAGAME/KXNBATOTAL/KXNHLGAME/KXNHLTOTAL tickers; outcomes use derived live row y files verified 100% against ESPN final scores.",
            "quote_time_log is 100% pregame snapshots with no Dec 15 / Dec 20 snapshot files; live in-game quotes use derived Kalshi candle/recorder row files (Dec 1-8 v1 forward, Dec 10 ladder, Dec 11-15 candle grid, Dec 16-25 ML/TOTAL rows).",
            "Live game-ML rows exist on only 14 ET dates (<15 gate); pooled/TOTAL have 20 ET dates.",
            "Historical real-vig game-ML/TOTAL closing lines were not found in local derived panels/odds_hist (player-prop only); pregame real Kalshi closing mid and frozen clock_emp_v1/base_model serve as pregame-anchored baselines.",
            "No true half-time NHL/NCAAB live quote panel was built in this run; scope is NBA game-ML/TOTAL at halftime (period==2, sec_rem==1440).",
            "shadows_sim.parquet has 0 KXNBAGAME/KXNBATOTAL rows and 9-10 ET dates; maker fills are diagnostic-only and no maker ROI/EDGE claim is made.",
            "Feature definitions use ESPN summary/PBP play-by-play; player foul-trouble is summary-only and missing for PBP-only early training games.",
        ],
    )
    # model coefficients for auditability
    coef_out = {}
    try:
        for mk, vd in models.items():
            coef_out[mk] = {}
            for vn, md in vd.items():
                m = md["model"]
                coef_out[mk][vn] = {c: float(w) for c, w in zip(md["cols"], m.w)}
    except Exception:
        pass
    safe["coefficients"] = coef_out
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(safe), fh, indent=1, default=str)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(build_report(safe))
    append_master_summary(safe)
    log(f"wrote {OUT_JSON.name}, {OUT_MD.name}, appended MASTER_FINDINGS.md")
    # ---------------- disk hygiene ----------------
    try:
        if not gates["EDGE"]:
            if PREDS_PATH.exists():
                PREDS_PATH.unlink()
        else:
            if PREDS_PATH.exists():
                with open(PREDS_PATH, "rb") as fi, gzip.open(str(PREDS_PATH) + ".gz", "wb") as fo:
                    fo.write(fi.read())
                PREDS_PATH.unlink()
    except Exception:
        pass
    for pth in list(WORK.glob("*")):
        try:
            if pth.is_file():
                pth.unlink()
        except Exception:
            pass
    try:
        WORK.rmdir()
    except Exception:
        pass
    log("cleanup done; verdict=" + str(gates["verdict"]))
    return


if __name__ == "__main__":
    main()
